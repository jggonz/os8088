#!/usr/bin/env python3
"""
build32.py - Compile VoxelCopter 32-bit engine into VOXEL32.BIN.

Pure 386 integer ISA:
  - -target i386-none-elf -m32 -march=i386 -mno-80387 -mno-sse -mno-mmx
  - Compiles every C file to assembly (-S), runs fix_486() to rewrite any
    bswapl emitted by LLVM into flag-preserving 386 rotates, then assembles
    with -march=i386 so alignment padding never uses P6 0F 1F long NOPs.
  - check_386() rejects any 486-or-later opcode in EVERY object file.
  - check_no_x87() rejects any x87 opcode in EVERY object file (VoxelCopter
    uses zero floating point anywhere).
  - Links via tools/elf32flat.py into a DM32 flat binary at base 0x1000.
"""
import argparse
import concurrent.futures
import os
import subprocess
import sys

C_SRCS = [
    "vxc_libc.c",
    "vxc_world.c",
    "vxc_sim.c",
    "vxc_render.c",
    "vxc_audio.c",
    "vxc_main.c",
]

ASM_SRCS = [
    "vxc_asm.S",
]

X87_OPS = (
    "fld", "fst", "fild", "fist", "fadd", "fsub", "fmul", "fdiv",
    "fcom", "fucom", "fchs", "fabs", "fsqrt", "frndint", "fxch",
    "fnstcw", "fldcw", "fnstsw", "fninit", "fwait", "wait",
)

I486_OPS = (
    "bswap", "cmpxchg", "xadd", "invd", "wbinvd", "invlpg", "cpuid",
    "rdtsc", "rdmsr", "wrmsr", "cmov", "rsm", "sysenter", "sysexit",
    "nopl", "nopw",
)

_BSWAP_386 = "\tpushfl\n\trorw\t$8, %{w}\n\trorl\t$16, %{r}\n\trorw\t$8, %{w}\n\tpopfl"


def fix_486(asm):
    """Rewrite every `bswapl %reg` in clang's assembly as 386 code.
    Returns (text, count)."""
    out, n = [], 0
    for line in asm.splitlines(True):
        t = line.split()
        if len(t) == 2 and t[0] == "bswapl" and t[1].startswith("%e"):
            r = t[1][1:]
            if r == "esp":
                raise SystemExit("build32: cannot use the stack to rewrite bswapl %esp")
            out.append(_BSWAP_386.format(r=r, w=r[1:]) + "\n")
            n += 1
        else:
            out.append(line)
    return "".join(out), n


def check_386(objs):
    """Fail the build if any object holds a 486+ opcode."""
    for obj in objs:
        r = subprocess.run(["objdump", "-d", "--no-show-raw-insn", obj],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(
                "build32: objdump could not read %s - 386 check needs it" % obj
            )
        for line in r.stdout.splitlines():
            parts = line.split()
            if (len(parts) >= 2 and parts[0].endswith(":")
                    and parts[1].startswith(I486_OPS)):
                raise SystemExit(
                    "build32: %s holds a 486+ opcode (%s) - VOXEL32.BIN must "
                    "run on a 386 (SPEC.md 41.1, 146)" % (obj, line.strip())
                )


def check_no_x87(objs):
    """Fail the build if any object holds an x87 opcode."""
    for obj in objs:
        r = subprocess.run(["objdump", "-d", "--no-show-raw-insn", obj],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(
                "build32: objdump could not read %s - x87 check needs it" % obj
            )
        for line in r.stdout.splitlines():
            parts = line.split()
            if (len(parts) >= 2 and parts[0].endswith(":")
                    and parts[1].startswith(X87_OPS)):
                raise SystemExit(
                    "build32: %s holds x87 code (%s) - VOXEL32.BIN must be "
                    "pure integer (SPEC.md 41.1, 146)" % (obj, line.strip())
                )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, help="Path to apps/voxelcop/ directory")
    ap.add_argument("--objdir", required=True, help="Directory for .o/.s files")
    ap.add_argument("-o", "--output", required=True, help="Output voxel32.bin path")
    ap.add_argument("--map", help="Optional symbol map output")
    ap.add_argument("--cc", default="clang", help="Clang compiler binary")
    ap.add_argument("--define", action="append", default=[], help="Extra -D define")
    args = ap.parse_args()

    os.makedirs(args.objdir, exist_ok=True)

    cflags = [
        args.cc,
        "-target", "i386-none-elf",
        "-m32", "-march=i386", "-mno-80387", "-mno-sse", "-mno-mmx",
        "-O2",
        "-ffreestanding", "-nostdinc", "-fno-builtin",
        "-fno-pie", "-fno-pic", "-fno-stack-protector",
        "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
        "-fomit-frame-pointer",
        "-Wall", "-Wextra", "-Wno-unused-parameter",
        "-I", os.path.join(args.app, "libc"),
        "-I", args.app,
    ]
    for d in args.define:
        cflags.append("-D" + d)

    flags_mtime = os.path.getmtime(os.path.abspath(__file__))
    hdr_files = [
        os.path.join(args.app, f)
        for f in os.listdir(args.app)
        if f.endswith(".h")
    ]
    hdr_files.extend(os.path.join(args.app, "libc", f)
                     for f in os.listdir(os.path.join(args.app, "libc"))
                     if f.endswith(".h"))
    hdr_mtime = max((os.path.getmtime(p) for p in hdr_files), default=0.0)

    jobs = []
    objs = []

    for name in C_SRCS:
        src = os.path.join(args.app, name)
        obj = os.path.join(args.objdir, os.path.splitext(name)[0] + ".o")
        objs.append(obj)
        need = (
            not os.path.exists(obj)
            or os.path.getmtime(obj) < max(os.path.getmtime(src), hdr_mtime, flags_mtime)
        )
        if need:
            jobs.append(("c", src, obj))

    for name in ASM_SRCS:
        src = os.path.join(args.app, name)
        obj = os.path.join(args.objdir, os.path.splitext(name)[0] + ".o")
        objs.append(obj)
        need = (
            not os.path.exists(obj)
            or os.path.getmtime(obj) < max(os.path.getmtime(src), flags_mtime)
        )
        if need:
            jobs.append(("s", src, obj))

    def compile_one(item):
        kind, src, obj = item
        if kind == "c":
            asm = obj[:-2] + ".s"
            r = subprocess.run(cflags + ["-S", src, "-o", asm],
                               capture_output=True, text=True)
            if r.returncode != 0:
                return src, r.returncode, r.stdout, r.stderr
            with open(asm, "r", encoding="utf-8") as f:
                text, n = fix_486(f.read())
            if n:
                with open(asm, "w", encoding="utf-8") as f:
                    f.write(text)
            a = subprocess.run(
                [args.cc, "-target", "i386-none-elf", "-m32",
                 "-march=i386", "-c", asm, "-o", obj],
                capture_output=True, text=True,
            )
            return src, a.returncode, r.stdout + a.stdout, r.stderr + a.stderr
        else:
            acmd = [
                args.cc, "-target", "i386-none-elf", "-m32",
                "-march=i386", "-I", args.app,
            ]
            for d in args.define:
                acmd.append("-D" + d)
            acmd += ["-c", src, "-o", obj]
            a = subprocess.run(acmd, capture_output=True, text=True)
            return src, a.returncode, a.stdout, a.stderr

    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
            for src, rc, out, err in ex.map(compile_one, jobs):
                if out:
                    sys.stdout.write(out)
                if err:
                    sys.stderr.write(err)
                if rc != 0:
                    raise SystemExit(f"build32: failed compiling {src}")

    check_no_x87(objs)
    check_386(objs)

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(args.app)))
    linker = os.path.join(repo_root, "tools", "elf32flat.py")
    lcmd = [
        sys.executable, linker,
        "--base", "0x1000",
        "--entry", "vxc_main",
        "-o", args.output,
    ]
    if args.map:
        lcmd += ["--map", args.map]
    lcmd += objs
    r = subprocess.run(lcmd)
    if r.returncode != 0:
        raise SystemExit(r.returncode)


if __name__ == "__main__":
    main()
