#!/usr/bin/env python3
"""t_doomfloat.py - DOOM32.BIN runs on a 386 with or without a 387 (SPEC.md
141.3, 141.3.1). Three host checks:

1. apps/doom/os88float.c's INTEGER path against the host's IEEE-754 hardware
   (tests/unit/t_doomfloat.c: every libcall clang's -mno-80387 emits, in
   both widths, plus atof and %f), built for the host with clang.
2. build32.fix_486 writes `bswapl %reg` as the 386's rotates for every
   register, and what it writes assembles for i386 with no 486 opcode in it.
3. build32.check_386 refuses an object that still holds BSWAP or a long NOP
   (the deliberate failure: the gate is what stands between LLVM's
   "BSWAP is always there" and a #UD on a real 386), and passes the fixed one.

Needs clang (the DOOM build's own compiler) and objdump.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "apps", "doom"))
import build32  # noqa: E402

fails = []


def check(ok, what):
    if not ok:
        fails.append(what)
        print("FAIL:", what)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("t_doomfloat: %s failed:\n%s%s" % (" ".join(cmd), r.stdout, r.stderr))
    return r.stdout


def gate_refuses(obj):
    try:
        build32.check_386([obj])
    except SystemExit as e:
        return str(e)
    return None


with tempfile.TemporaryDirectory() as tmp:
    # 1. the integer path against the host's IEEE hardware
    fobj = os.path.join(tmp, "of.o")
    exe = os.path.join(tmp, "tdf")
    run(["clang", "-O2", "-fno-builtin", "-Datof=os88_atof", "-Dfloor=os88_floor",
         "-Dceil=os88_ceil", "-Dfabs=os88_fabs", "-c",
         os.path.join(ROOT, "apps/doom/os88float.c"), "-o", fobj])
    run(["clang", "-O2", os.path.join(ROOT, "tests/unit/t_doomfloat.c"), fobj,
         "-o", exe, "-lm"])
    r = subprocess.run([exe], capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    check(r.returncode == 0, "os88float.c disagrees with IEEE-754 (t_doomfloat.c)")

    # 2. the rewrite, every register
    regs = ["eax", "ebx", "ecx", "edx", "esi", "edi", "ebp"]
    src = "".join("\tbswapl\t%%%s\n" % r for r in regs) + "\tretl\n"
    fixed, n = build32.fix_486(src)
    check(n == len(regs), "fix_486 rewrote %d of %d bswaps" % (n, len(regs)))
    check("bswap" not in fixed, "fix_486 left a bswap behind")
    for r in regs:
        check(("rorw\t$8, %%%s" % r[1:]) in fixed and ("rorl\t$16, %%%s" % r) in fixed,
              "fix_486's rotates for %%%s" % r)
    check(fixed.count("pushfl") == len(regs) and fixed.count("popfl") == len(regs),
          "fix_486 keeps the flags around every rewrite")

    def assemble(text, name):
        s = os.path.join(tmp, name + ".s")
        o = os.path.join(tmp, name + ".o")
        with open(s, "w") as f:
            f.write("\t.text\n\t.p2align 4\nf_%s:\n" % name + text)
        run(["clang", "-target", "i386-none-elf", "-m32", "-march=i386", "-c", s, "-o", o])
        return o

    # 3. the gate: refuses the 486 opcodes, passes their 386 spelling
    bad = assemble(src, "bswap")
    check(gate_refuses(bad) is not None, "check_386 passed an object holding BSWAP")
    longnop = assemble("\tnopl\t(%eax)\n\tretl\n", "longnop")
    check(gate_refuses(longnop) is not None, "check_386 passed a long NOP (0F 1F)")
    good = assemble(fixed, "fixed")
    why = gate_refuses(good)
    check(why is None, "check_386 refused fix_486's output: %s" % why)

if fails:
    sys.exit("t_doomfloat: %d failure(s)" % len(fails))
print("t_doomfloat: ok (soft-float vs IEEE, bswap rewrite, 386 opcode gate)")
