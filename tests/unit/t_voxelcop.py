#!/usr/bin/env python3
"""Host unit tests for VoxelCopter (SPEC.md 146).

Checks:
  1. build32.fix_486 rewrites bswapl for every GPR; check_386 refuses bswap/
     cmpxchg/nopl; check_no_x87 refuses fld/fadd.
  2. Built build/voxel32.bin and unwrapped build/megak/apps/voxelcop.o88
     (when present) pass strict pure-386 and no-x87 checks.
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
    # fix_486 rewrites bswapl for all 8 GPRs
    regs = ["%eax", "%ebx", "%ecx", "%edx", "%esi", "%edi", "%ebp", "%esp"]
    for r in regs:
        src = "\tbswapl %s\n" % r
        out, n = build32.fix_486(src)
        ok(n == 1 and "bswap" not in out.lower(), "fix_486 rewrites bswapl %s" % r)

    # check_386 rejects 486+ / P6 opcodes
    with tempfile.TemporaryDirectory() as td:
        for name, asm_text in [
            ("bswap", ".text\n\tbswap %eax\n"),
            ("cmpxchg", ".text\n\tcmpxchg %ebx, %eax\n"),
            ("xadd", ".text\n\txadd %ebx, %eax\n"),
        ]:
            s = os.path.join(td, name + ".S")
            o = os.path.join(td, name + ".o")
            with open(s, "w") as f:
                f.write(asm_text)
            r = subprocess.run(["clang", "-target", "i386-elf", "-c", s, "-o", o],
                               capture_output=True, text=True)
            if r.returncode == 0:
                bad = False
                try:
                    build32.check_386(o)
                except SystemExit:
                    bad = True
                ok(bad, "check_386 refuses %s" % name)

        # check_no_x87 rejects x87 opcodes
        s = os.path.join(td, "x87.S")
        o = os.path.join(td, "x87.o")
        with open(s, "w") as f:
            f.write(".text\n\tflds (%eax)\n\tfadds (%ebx)\n")
        r = subprocess.run(["clang", "-target", "i386-elf", "-c", s, "-o", o],
                           capture_output=True, text=True)
        if r.returncode == 0:
            bad = False
            try:
                build32.check_no_x87(o)
            except SystemExit:
                bad = True
            ok(bad, "check_no_x87 refuses fld/fadd")


def test_built_artifacts():
    o88 = os.path.join(ROOT, "build", "megak", "apps", "voxelcop.o88")
    v32 = os.path.join(ROOT, "build", "voxel32.bin")
    objdir = os.path.join(ROOT, "build", "voxel32-obj")
    if not (os.path.isfile(o88) and os.path.isfile(v32)):
        print("  skip  artifacts not built yet (build/megak/apps/voxelcop.o88)")
        return
    raw = open(o88, "rb").read()
    img = os88pkg.image_unwrap(raw)
    ok(len(img) > 0, "VOXELCOP.O88 unwraps cleanly (%d bytes)" % len(img))
    ok(os.path.getsize(v32) > 50000, "voxel32.bin size valid (%d bytes)" % os.path.getsize(v32))
    if os.path.isdir(objdir):
        objs = [os.path.join(objdir, f) for f in os.listdir(objdir) if f.endswith(".o")]
        ok(len(objs) >= 6, "voxel32-obj has %d object(s)" % len(objs))
        build32.check_386(objs)
        build32.check_no_x87(objs)
        ok(True, "all voxel32 objects pass check_386 + check_no_x87")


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
