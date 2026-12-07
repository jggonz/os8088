#!/usr/bin/env python3
"""
elf32flat.py - Minimal zero-dependency ELF32-i386 flat-binary linker for os8088.

Links ELF32 little-endian i386 relocatable object files (.o) produced by
`clang -target i386-none-elf -m32 -march=i386 -ffreestanding -fno-pie` into a
flat binary loaded at `--base` (default 0x1000) in kern_mega's 32-bit flat
segment (SPEC.md 141.1), prefixed with a 32-byte DM32 header:

    +0x00  4s  b'DM32'
    +0x04  I   entry_eip    (flat address of --entry symbol)
    +0x08  I   bss_start    (flat address where BSS begins = base + file_size)
    +0x0C  I   bss_end      (flat address where BSS ends, 16-byte aligned)
    +0x10  I   file_size    (total bytes in output binary)
    +0x14  I   base_addr    (load address in flat segment, default 0x1000)
    +0x18  2I  reserved (0)

Supports SHT_PROGBITS, SHT_NOBITS, SHN_COMMON, STB_LOCAL/GLOBAL/WEAK,
R_386_NONE (0), R_386_32 (1), R_386_PC32 (2).
"""
import argparse
import os
import struct
import sys

ELF_MAGIC = b"\x7fELF"
ELFCLASS32 = 1
ELFDATA2LSB = 1
ET_REL = 1
EM_386 = 3

SHT_NULL = 0
SHT_PROGBITS = 1
SHT_SYMTAB = 2
SHT_STRTAB = 3
SHT_NOBITS = 8
SHT_REL = 9

SHF_WRITE = 0x1
SHF_ALLOC = 0x2
SHF_EXECINSTR = 0x4

SHN_UNDEF = 0
SHN_ABS = 0xFFF1
SHN_COMMON = 0xFFF2

STB_LOCAL = 0
STB_GLOBAL = 1
STB_WEAK = 2

STT_SECTION = 3

R_386_NONE = 0
R_386_32 = 1
R_386_PC32 = 2

HDR_SIZE = 32


def align_up(v, a):
    if a <= 1:
        return v
    return (v + a - 1) & ~(a - 1)


def read_cstr(buf, off):
    end = buf.find(b"\x00", off)
    if end < 0:
        end = len(buf)
    return buf[off:end].decode("ascii", errors="replace")


class ObjFile:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        d = self.data
        if len(d) < 52 or d[:4] != ELF_MAGIC:
            raise ValueError(f"{path}: not an ELF file")
        if d[4] != ELFCLASS32 or d[5] != ELFDATA2LSB:
            raise ValueError(f"{path}: not ELF32 little-endian")
        e_type, e_machine, _, _, _, e_shoff, _, _, _, _, e_shentsize, e_shnum, e_shstrndx = (
            struct.unpack_from("<HHIIIIIHHHHHH", d, 16)
        )
        if e_type != ET_REL or e_machine != EM_386:
            raise ValueError(f"{path}: expected ET_REL EM_386, got type={e_type} mach={e_machine}")

        self.shdrs = []
        for i in range(e_shnum):
            off = e_shoff + i * e_shentsize
            sh = struct.unpack_from("<IIIIIIIIII", d, off)
            self.shdrs.append({
                "idx": i,
                "name_off": sh[0],
                "type": sh[1],
                "flags": sh[2],
                "addr": sh[3],
                "offset": sh[4],
                "size": sh[5],
                "link": sh[6],
                "info": sh[7],
                "addralign": max(1, sh[8]),
                "entsize": sh[9],
            })

        shstr = self.shdrs[e_shstrndx]
        shstr_buf = d[shstr["offset"]:shstr["offset"] + shstr["size"]]
        for sh in self.shdrs:
            sh["name"] = read_cstr(shstr_buf, sh["name_off"])

        # Parse symbol table
        self.syms = []
        self.symtab_idx = None
        for sh in self.shdrs:
            if sh["type"] == SHT_SYMTAB:
                self.symtab_idx = sh["idx"]
                strsh = self.shdrs[sh["link"]]
                strbuf = d[strsh["offset"]:strsh["offset"] + strsh["size"]]
                n = sh["size"] // 16
                for i in range(n):
                    st_name, st_value, st_size, st_info, st_other, st_shndx = (
                        struct.unpack_from("<IIIBBH", d, sh["offset"] + i * 16)
                    )
                    self.syms.append({
                        "idx": i,
                        "name": read_cstr(strbuf, st_name),
                        "value": st_value,
                        "size": st_size,
                        "bind": st_info >> 4,
                        "type": st_info & 0xF,
                        "shndx": st_shndx,
                    })
                break


def link(obj_paths, base_addr, entry_name, out_path, map_path=None):
    objs = [ObjFile(p) for p in obj_paths]

    # Classify ALLOC sections into: text (EXEC), rodata (not WRITE), data (WRITE PROGBITS), bss (NOBITS)
    buckets = {"text": [], "rodata": [], "data": [], "bss": []}
    for oi, obj in enumerate(objs):
        for sh in obj.shdrs:
            if not (sh["flags"] & SHF_ALLOC) or sh["size"] == 0:
                continue
            if sh["type"] == SHT_NOBITS:
                buckets["bss"].append((oi, sh["idx"], sh))
            elif sh["flags"] & SHF_EXECINSTR:
                buckets["text"].append((oi, sh["idx"], sh))
            elif sh["flags"] & SHF_WRITE:
                buckets["data"].append((oi, sh["idx"], sh))
            else:
                buckets["rodata"].append((oi, sh["idx"], sh))

    # Place PROGBITS sections starting at base_addr + HDR_SIZE
    sec_vaddr = {}
    cur = base_addr + HDR_SIZE
    prog_chunks = []

    for bucket_name in ("text", "rodata", "data"):
        for oi, si, sh in buckets[bucket_name]:
            cur = align_up(cur, sh["addralign"])
            sec_vaddr[(oi, si)] = cur
            chunk = objs[oi].data[sh["offset"]:sh["offset"] + sh["size"]]
            prog_chunks.append((cur, chunk))
            cur += sh["size"]

    # Pad PROGBITS to 16-byte alignment before BSS
    bss_start = align_up(cur, 16)
    file_size = bss_start - base_addr

    # Place SHT_NOBITS (.bss)
    bss_cur = bss_start
    for oi, si, sh in buckets["bss"]:
        bss_cur = align_up(bss_cur, sh["addralign"])
        sec_vaddr[(oi, si)] = bss_cur
        bss_cur += sh["size"]

    # Collect global/weak/common definitions
    globals_def = {}  # name -> (vaddr, bind, obj_idx)
    commons = {}      # name -> (size, align)

    for oi, obj in enumerate(objs):
        for sym in obj.syms:
            if sym["bind"] not in (STB_GLOBAL, STB_WEAK):
                continue
            name = sym["name"]
            shndx = sym["shndx"]
            if shndx == SHN_UNDEF:
                continue
            if shndx == SHN_COMMON:
                prev_sz, prev_al = commons.get(name, (0, 1))
                commons[name] = (max(prev_sz, sym["size"]), max(prev_al, max(1, sym["value"])))
                continue
            if shndx == SHN_ABS:
                vaddr = sym["value"]
            else:
                if (oi, shndx) not in sec_vaddr:
                    # Zero-sized section defined symbol
                    vaddr = bss_start
                else:
                    vaddr = sec_vaddr[(oi, shndx)] + sym["value"]
            if name in globals_def:
                old_v, old_bind, old_oi = globals_def[name]
                if old_bind == STB_GLOBAL and sym["bind"] == STB_GLOBAL:
                    raise ValueError(
                        f"duplicate symbol '{name}' in {objs[old_oi].path} and {obj.path}"
                    )
                if old_bind == STB_WEAK and sym["bind"] == STB_GLOBAL:
                    globals_def[name] = (vaddr, sym["bind"], oi)
            else:
                globals_def[name] = (vaddr, sym["bind"], oi)

    # Allocate COMMON symbols not satisfied by a strong definition
    for name in sorted(commons):
        if name in globals_def:
            continue
        sz, al = commons[name]
        bss_cur = align_up(bss_cur, al)
        globals_def[name] = (bss_cur, STB_GLOBAL, -1)
        bss_cur += sz

    bss_end = align_up(bss_cur, 16)

    if entry_name not in globals_def:
        raise ValueError(f"entry symbol '{entry_name}' not found")
    entry_eip = globals_def[entry_name][0]

    # Build output image buffer
    img = bytearray(file_size)
    struct.pack_into(
        "<4sIIIIIII",
        img,
        0,
        b"DM32",
        entry_eip,
        bss_start,
        bss_end,
        file_size,
        base_addr,
        0,
        0,
    )
    for vaddr, chunk in prog_chunks:
        off = vaddr - base_addr
        img[off:off + len(chunk)] = chunk

    # Apply SHT_REL relocations
    undefs = set()
    for oi, obj in enumerate(objs):
        for sh in obj.shdrs:
            if sh["type"] != SHT_REL:
                continue
            target_si = sh["info"]
            if (oi, target_si) not in sec_vaddr:
                # Relocation against non-ALLOC section (e.g. .eh_frame, debug) -> skip
                continue
            target_base = sec_vaddr[(oi, target_si)]
            nrel = sh["size"] // 8
            for ri in range(nrel):
                r_offset, r_info = struct.unpack_from("<II", obj.data, sh["offset"] + ri * 8)
                r_sym = r_info >> 8
                r_type = r_info & 0xFF
                if r_type == R_386_NONE:
                    continue
                sym = obj.syms[r_sym]
                if r_sym == 0:
                    S = 0
                elif sym["bind"] == STB_LOCAL:
                    if sym["shndx"] == SHN_ABS:
                        S = sym["value"]
                    elif (oi, sym["shndx"]) in sec_vaddr:
                        S = sec_vaddr[(oi, sym["shndx"])] + sym["value"]
                    else:
                        raise ValueError(
                            f"{obj.path}: local sym '{sym['name']}' in unplaced section {sym['shndx']}"
                        )
                else:
                    name = sym["name"]
                    if name in globals_def:
                        S = globals_def[name][0]
                    elif sym["bind"] == STB_WEAK:
                        S = 0
                    else:
                        undefs.add((name, obj.path))
                        continue

                P = target_base + r_offset
                img_off = P - base_addr
                if img_off < 0 or img_off + 4 > file_size:
                    raise ValueError(f"{obj.path}: relocation at {P:#x} outside image")
                (A,) = struct.unpack_from("<I", img, img_off)
                if r_type == R_386_32:
                    val = (S + A) & 0xFFFFFFFF
                elif r_type == R_386_PC32:
                    val = (S + A - P) & 0xFFFFFFFF
                else:
                    raise ValueError(f"{obj.path}: unsupported i386 reloc type {r_type}")
                struct.pack_into("<I", img, img_off, val)

    if undefs:
        lines = [f"  {name} (referenced by {path})" for name, path in sorted(undefs)]
        raise ValueError("undefined symbols:\n" + "\n".join(lines))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(img)

    if map_path:
        os.makedirs(os.path.dirname(os.path.abspath(map_path)), exist_ok=True)
        with open(map_path, "w") as f:
            f.write(f"# DM32 base={base_addr:#x} entry={entry_eip:#x} file={file_size} bss={bss_start:#x}..{bss_end:#x}\n")
            for name, (vaddr, bind, _) in sorted(globals_def.items(), key=lambda kv: (kv[1][0], kv[0])):
                f.write(f"{vaddr:08x} {name}\n")

    print(
        f"elf32flat: {out_path} base=0x{base_addr:x} entry=0x{entry_eip:x} "
        f"image={file_size} bss={bss_end - bss_start} total={bss_end - base_addr}"
    )


def main():
    ap = argparse.ArgumentParser(description="Link ELF32-i386 .o files into a flat DM32 binary.")
    ap.add_argument("objs", nargs="+", help="Input ELF32-i386 .o files")
    ap.add_argument("-o", "--output", required=True, help="Output flat binary path")
    ap.add_argument("--base", type=lambda s: int(s, 0), default=0x1000, help="Flat load address (default 0x1000)")
    ap.add_argument("--entry", default="os88_doom_main", help="Entry symbol name")
    ap.add_argument("--map", help="Optional output symbol map path")
    args = ap.parse_args()
    try:
        link(args.objs, args.base, args.entry, args.output, args.map)
    except ValueError as e:
        print(f"elf32flat: error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
