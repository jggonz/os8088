#!/usr/bin/env python3
"""Host unit tests for VoxelCopter (SPEC.md 146).

Checks:
  1. build32.fix_486 rewrites bswapl for non-stack registers; check_386 refuses bswap/
     cmpxchg/nopl; check_no_x87 refuses fld/fadd.
  2. Built build/voxel32.bin and unwrapped build/megak/apps/voxelcop.o88
     pass strict pure-386 and no-x87 checks.
  3. Host C test harness exercising vxc_libc, vxc_world (4 missions, mipmaps,
     helipads, determinism), vxc_sim (physics, objectives, bench), joystick
     mapping, and C reference voxel/sky renderer across all 3 detail tiers.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
APP = os.path.join(ROOT, "apps", "voxelcop")
sys.path.insert(0, APP)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build32  # noqa: E402
import os88pkg  # noqa: E402

fails = []


def ok(cond, msg):
    print("  %s  %s" % ("ok  " if cond else "FAIL", msg))
    if not cond:
        fails.append(msg)


def test_build32_gates():
    # fix_486 rewrites bswapl for general registers, with an explicit stack refusal
    regs = ["%eax", "%ebx", "%ecx", "%edx", "%esi", "%edi", "%ebp"]
    for r in regs:
        src = "\tbswapl %s\n" % r
        out, n = build32.fix_486(src)
        ok(n == 1 and "bswap" not in out.lower(), "fix_486 rewrites bswapl %s" % r)

    try:
        build32.fix_486("\tbswapl %esp\n")
    except SystemExit:
        ok(True, "stack-pointer rewrite refused")
    else:
        ok(False, "stack-pointer rewrite refused")

    # A failed compiler or disassembler is not a successful negative test.
    with tempfile.TemporaryDirectory() as td:
        for name, insn, gate, expected in [
            ("bswap", "bswap %eax", build32.check_386, "486+ opcode"),
            ("cmpxchg", "cmpxchg %ebx, %eax", build32.check_386, "486+ opcode"),
            ("xadd", "xadd %ebx, %eax", build32.check_386, "486+ opcode"),
            ("nopl", "nopl (%eax)", build32.check_386, "486+ opcode"),
            ("x87", "flds (%eax)\n\tfadds (%ebx)", build32.check_no_x87, "x87 code"),
        ]:
            obj = os.path.join(td, name + ".o")
            subprocess.run(["clang", "-target", "i386-elf", "-x", "assembler",
                            "-c", "-", "-o", obj], input=".text\n\t" + insn + "\n",
                           text=True, check=True)
            try:
                gate([obj])
            except SystemExit as err:
                ok(expected in str(err), "%s refuses %s (%s)" % (gate.__name__, name, err))
            else:
                ok(False, "%s accepted %s" % (gate.__name__, name))


def test_built_artifacts():
    o88 = os.path.join(ROOT, "build", "megak", "apps", "voxelcop.o88")
    v32 = os.path.join(ROOT, "build", "voxel32.bin")
    objdir = os.path.join(ROOT, "build", "voxel32-obj")
    with open(o88, "rb") as f:
        raw = f.read()
    with open(v32, "rb") as f:
        engine = f.read()
    img = os88pkg.image_unwrap(raw)
    ok(len(img) > 0, "VOXELCOP.O88 unwraps cleanly (%d bytes)" % len(img))
    ok(engine.startswith(b"DM32") and engine in raw,
       "the package contains the exact DM32 engine")
    objs = [os.path.join(objdir, os.path.splitext(f)[0] + ".o")
            for f in build32.C_SRCS + build32.ASM_SRCS]
    build32.check_386(objs)
    build32.check_no_x87(objs)
    ok(True, "all %d objects pass check_386 + check_no_x87" % len(objs))


def test_host_c():
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "t_voxelcop_host")
        srcs = [
            os.path.join(HERE, "t_voxelcop_host.c"),
            os.path.join(APP, "vxc_libc.c"),
            os.path.join(APP, "vxc_world.c"),
            os.path.join(APP, "vxc_sim.c"),
            os.path.join(APP, "vxc_render.c"),
        ]
        cmd = ["clang", "-O2", "-Wall", "-Wextra", "-DVXC_HOST_TEST",
               "-fno-builtin", "-I", APP] + srcs + ["-o", exe]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            ok(False, "host compile failed:\n" + r.stderr)
            return
        r2 = subprocess.run([exe], capture_output=True, text=True)
        ok(r2.returncode == 0 and "PASS" in r2.stdout,
           "t_voxelcop_host execution: %s%s" % (r2.stdout.strip(), r2.stderr.strip()))


def main():
    print("t_voxelcop: host unit tests")
    test_build32_gates()
    test_built_artifacts()
    test_host_c()
    if fails:
        print("FAIL (%d)" % len(fails))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
