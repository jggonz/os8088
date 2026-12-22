#!/usr/bin/env python3
"""
Compile chocolate_duke3D + os8088 32-bit runtime with strict 386 / soft-float
guards and link the objects into a flat DM32 binary (DUKE32.BIN) via
tools/elf32flat.py.

Constraints enforced on every compiled object (SPEC.md 141.1, 144.2):
  - Pure 80386 ISA (no 486+ opcodes like bswap/cmpxchg/xadd/cpuid/rdtsc,
    no P6 multi-byte NOPs 0F 1F); any compiler-emitted bswapl is rewritten to
    pure 386 rorw/roll sequence before assembly.
  - Pure soft-float (-mno-80387 -msoft-float); every object except os88float.o
    must contain zero x87 opcodes (bytes D8..DF / WAIT) so 386SX machines
    without a 387 never take #NM or execute unguarded x87 instructions.
"""

import argparse
import concurrent.futures
import os
import re
import subprocess
import sys


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ELF32FLAT = os.path.join(REPO_ROOT, "tools", "elf32flat.py")

ENGINE_SRCS = [
    "cache.c",
    "draw.c",
    "dummy_multi.c",
    "engine.c",
    "filesystem.c",
    "fixedPoint_math.c",
    "network.c",
    "tiles.c",
]

GAME_SRCS = [
    "actors.c",
    "animlib.c",
    "config.c",
    "console.c",
    "control.c",
    "cvar_defs.c",
    "cvars.c",
    "game.c",
    "gamedef.c",
    "global.c",
    "keyboard.c",
    "menues.c",
    "player.c",
    "premap.c",
    "rts.c",
    "scriplib.c",
    "sector.c",
    "sounds.c",
]

AUDIOLIB_SRCS = [
    "pitch.c",
    "nodpmi.c",
    "gmtimbre.c",
]

LOCAL_SRCS = [
    "os88libc.c",
    "os88float.c",
    "os88_display.c",
    "os88snd.c",
    "os88mus.c",
]

BASE_CFLAGS = [
    "-target", "i386-pc-none-elf",
    "-m32",
    "-march=i386",
    "-mno-mmx", "-mno-sse", "-mno-sse2",
    "-mno-80387", "-msoft-float",
    "-ffreestanding", "-nostdinc", "-fno-builtin",
    "-fno-pic", "-fno-pie",
    "-fno-stack-protector",
    "-fno-asynchronous-unwind-tables",
    "-fno-unwind-tables",
    "-fomit-frame-pointer",
    "-fcommon",
    "-DPLATFORM_UNIX=1",
    "-DUSE_SDL=1",
    "-DUSER_DUMMY_NETWORK=1",
    "-DLITTLE_ENDIAN=1234",
    "-DBIG_ENDIAN=4321",
    "-DBYTE_ORDER=1234",
]

REG16 = {
    "eax": "ax", "ecx": "cx", "edx": "dx", "ebx": "bx",
    "esp": "sp", "ebp": "bp", "esi": "si", "edi": "di",
}
BSWAP_RE = re.compile(r"^\s*bswapl\s+%(e[a-z]{2})\s*$")


def fix_486(asm_text):
    """Rewrite 486+ bswapl emitted by LLVM despite -march=i386 into pure 386."""
    out = []
    for line in asm_text.splitlines():
        m = BSWAP_RE.match(line)
        if m:
            r32 = m.group(1)
            r16 = REG16[r32]
            out.append("\tpushfl")             # ROR writes CF/OF, BSWAP does not
            out.append(f"\trorw\t$8, %{r16}")
            out.append(f"\troll\t$16, %{r32}")
            out.append(f"\trorw\t$8, %{r16}")
            out.append("\tpopfl")
        else:
            out.append(line)
    return "\n".join(out) + "\n"


FORBIDDEN_486_MNEM = {
    "bswap", "bswapl", "bswapw",
    "cmpxchg", "cmpxchgb", "cmpxchgw", "cmpxchgl", "cmpxchg8b",
    "xadd", "xaddb", "xaddw", "xaddl",
    "invd", "wbinvd", "invlpg", "cpuid", "rdtsc", "rdmsr", "wrmsr",
    "rsm", "rdpmc", "ud2", "ud2a", "ud2b",
    "cmova", "cmovae", "cmovb", "cmovbe", "cmovc", "cmove", "cmovg",
    "cmovge", "cmovl", "cmovle", "cmovna", "cmovnae", "cmovnb", "cmovnbe",
    "cmovnc", "cmovne", "cmovng", "cmovnge", "cmovnl", "cmovnle", "cmovno",
    "cmovnp", "cmovns", "cmovnz", "cmovo", "cmovp", "cmovpe", "cmovpo",
    "cmovs", "cmovz", "sysenter", "sysexit",
}

HEX_BYTES_RE = re.compile(r"^\s*[0-9a-fA-F]+:\s+((?:[0-9a-fA-F]{2}\s)+)\s*(.*)$")


_ONE_LINE = None


def _one_line_args():
    """What makes this host's objdump print one line an instruction. GNU's
    needs --insn-width; LLVM's (a Mac's /usr/bin/objdump) never wraps, and
    refuses the option."""
    global _ONE_LINE
    if _ONE_LINE is None:
        ver = subprocess.run(["objdump", "--version"], capture_output=True,
                             text=True, check=True).stdout
        _ONE_LINE = [] if "LLVM" in ver else ["--insn-width=16"]
    return _ONE_LINE


def check_object(obj_path, allow_x87):
    """Verify object file contains only valid 386 instructions (and no x87 if !allow_x87)."""
    res = subprocess.run(
        # --insn-width=16: one line an instruction (x86's longest is 15
        # bytes). At objdump's default of 7 a long one WRAPS, and the
        # continuation line's first byte - an immediate's, say DA - was read
        # as an x87 opcode (`addl $0xffffda00,0x8(%edi)` in game_actors.o)
        ["objdump", "-d", *_one_line_args(), obj_path],
        capture_output=True, text=True, check=True,
    )
    bad = []
    for line in res.stdout.splitlines():
        m = HEX_BYTES_RE.match(line)
        if not m:
            continue
        raw = m.group(1).strip().split()
        rest = m.group(2).strip()
        mnem = rest.split()[0].lower() if rest else ""
        if not mnem:
            continue            # a wrapped line's tail: no instruction starts here
        if mnem in FORBIDDEN_486_MNEM:
            bad.append(f"486+ instruction '{mnem}': {line.strip()}")
            continue
        # Skip legacy/segment/size prefixes to inspect the actual opcode byte(s).
        idx = 0
        while idx < len(raw) and raw[idx].lower() in ("26", "2e", "36", "3e", "64", "65", "66", "67", "f0", "f2", "f3"):
            idx += 1
        if idx + 1 < len(raw) and raw[idx].lower() == "0f":
            op2 = raw[idx + 1].lower()
            if op2 in ("1f", "0d", "31", "a2", "b0", "b1", "c0", "c1") or (0xC8 <= int(op2, 16) <= 0xCF):
                bad.append(f"non-386 0F {op2} opcode: {line.strip()}")
        if not allow_x87 and idx < len(raw):
            op = int(raw[idx], 16)
            if (0xD8 <= op <= 0xDF) or op == 0x9B:
                bad.append(f"x87 instruction in soft-float obj: {line.strip()}")
    if bad:
        raise RuntimeError(f"{obj_path}: disallowed instructions:\n  " + "\n  ".join(bad[:12]))


def latest_mtime(paths):
    mt = 0.0
    for p in paths:
        if os.path.exists(p):
            t = os.path.getmtime(p)
            if t > mt:
                mt = t
    return mt


def collect_deps(app_dir):
    deps = [__file__]
    for root, _, files in os.walk(app_dir):
        for fn in files:
            if fn.endswith(".h"):
                deps.append(os.path.join(root, fn))
    return latest_mtime(deps)


def compile_one(job):
    src_path, asm_path, obj_path, extra_cflags, opt_flag, allow_x87, header_mtime = job
    if (os.path.exists(obj_path)
            and os.path.getmtime(obj_path) >= max(os.path.getmtime(src_path), header_mtime)):
        check_object(obj_path, allow_x87=allow_x87)
        return obj_path, False

    cmd_s = ["clang"] + BASE_CFLAGS + [opt_flag] + extra_cflags + ["-S", src_path, "-o", asm_path]
    r = subprocess.run(cmd_s, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"clang -S failed on {src_path}:\n{r.stderr}")

    with open(asm_path, "r") as f:
        asm_text = f.read()
    fixed = fix_486(asm_text)
    with open(asm_path, "w") as f:
        f.write(fixed)

    cmd_c = ["clang", "-target", "i386-pc-none-elf", "-march=i386", "-c", asm_path, "-o", obj_path]
    r = subprocess.run(cmd_c, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"clang -c failed on {asm_path}:\n{r.stderr}")

    check_object(obj_path, allow_x87=allow_x87)
    return obj_path, True


def main():
    ap = argparse.ArgumentParser(description="Build Duke3D flat 32-bit binary for os8088 kern_mega.")
    ap.add_argument("--src", required=True, help="chocolate_duke3D source root")
    ap.add_argument("--app", required=True, help="apps/duke3d directory")
    ap.add_argument("--objdir", required=True, help="Object output directory")
    ap.add_argument("-o", "--output", required=True, help="Output flat binary (duke32.bin)")
    ap.add_argument("--map", required=True, help="Output linker map path")
    ap.add_argument("-j", "--jobs", type=int, default=min(8, os.cpu_count() or 4))
    args = ap.parse_args()

    src_root = os.path.abspath(args.src)
    app_dir = os.path.abspath(args.app)
    objdir = os.path.abspath(args.objdir)
    os.makedirs(objdir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)

    inc_flags = [
        "-I", app_dir,
        "-I", os.path.join(app_dir, "libc"),
        "-I", os.path.join(src_root, "Engine", "src"),
        "-I", os.path.join(src_root, "Game", "src"),
        "-I", os.path.join(src_root, "Game", "src", "audiolib"),
    ]
    upstream_warn_flags = [
        "-Wno-everything",
    ]
    local_warn_flags = [
        "-Wall", "-Wextra", "-Werror",
    ]

    header_mtime = collect_deps(app_dir)
    jobs = []

    def add_job(tag, src_path, extra_flags, opt_flag="-O2", allow_x87=False):
        stem = f"{tag}_{os.path.splitext(os.path.basename(src_path))[0]}"
        asm_path = os.path.join(objdir, f"{stem}.s")
        obj_path = os.path.join(objdir, f"{stem}.o")
        jobs.append((src_path, asm_path, obj_path, inc_flags + extra_flags, opt_flag, allow_x87, header_mtime))
        return obj_path

    objs = []
    for name in LOCAL_SRCS:
        # os88float.c contains runtime-gated x87 helpers; keep pure 386 check enabled.
        allow_x87 = (name == "os88float.c")
        objs.append(add_job("os88", os.path.join(app_dir, name), local_warn_flags, "-O2", allow_x87=allow_x87))

    for name in ENGINE_SRCS:
        objs.append(add_job("eng", os.path.join(src_root, "Engine", "src", name), upstream_warn_flags))

    for name in GAME_SRCS:
        extra = list(upstream_warn_flags)
        if name == "game.c":
            extra.append("-Dmain=duke_main")
        # Upstream Game/src/Makefile.am requires -O0 on premap.c to avoid new-game crash.
        opt = "-O0" if name == "premap.c" else "-O2"
        objs.append(add_job("game", os.path.join(src_root, "Game", "src", name), extra, opt_flag=opt))

    for name in AUDIOLIB_SRCS:
        objs.append(add_job("aud", os.path.join(src_root, "Game", "src", "audiolib", name), upstream_warn_flags))

    rebuilt = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futs = [pool.submit(compile_one, j) for j in jobs]
        for fut in concurrent.futures.as_completed(futs):
            _, did = fut.result()
            if did:
                rebuilt += 1

    print(f"build32: {len(objs)} objects ready ({rebuilt} compiled)")
    link_cmd = [
        sys.executable, ELF32FLAT,
        "--base", "0x1000",
        "--entry", "os88_duke_main",
        "--map", args.map,
        "-o", args.output,
    ] + objs
    r = subprocess.run(link_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        sys.exit(r.returncode)
    if r.stdout:
        sys.stdout.write(r.stdout)


if __name__ == "__main__":
    main()
