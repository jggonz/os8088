#!/usr/bin/env python3
"""
build32.py - Compile upstream doomgeneric + apps/doom 32-bit backend into DOOM32.BIN.

Uses clang -target i386-none-elf (pure 386 integer ISA: -m32 -march=i386
-mno-80387 -mno-sse -mno-mmx -ffreestanding -fno-builtin -fno-pie) and
links the ELF32-i386 object files into a flat DM32 binary via tools/elf32flat.py.

-mno-80387, not -msoft-float: clang's -msoft-float on i386 still emits x87
instructions inline (M_SetVariable, G_CheckDemoStatus, V_DrawMouseSpeedBox),
which fault on a 386SX or 486SX with an empty socket. With -mno-80387 every
float operation is a call into apps/doom/os88float.c, which uses the
coprocessor only when the kernel reported one (SPEC.md 141.3.1).
check_no_x87() refuses a link whose objects still hold an x87 opcode.

-march=i386 does not keep LLVM to the 386: its x86 backend takes BSWAP (a
486 instruction) as always there, and folds sha1.c's byte shuffle into it -
a #UD on a real 386 (SPEC.md 141.3). So every file is compiled to assembly,
fix_486() writes each `bswapl %reg` as the 386's three rotates (flags kept),
and check_386() refuses a link that still holds a 486-or-later opcode.
"""
import argparse
import concurrent.futures
import os
import subprocess
import sys

DOOM_SRCS = [
    "dummy.c", "am_map.c", "doomdef.c", "doomstat.c", "dstrings.c",
    "d_event.c", "d_items.c", "d_iwad.c", "d_loop.c", "d_main.c",
    "d_mode.c", "d_net.c", "f_finale.c", "f_wipe.c", "g_game.c",
    "hu_lib.c", "hu_stuff.c", "info.c", "i_cdmus.c", "i_endoom.c",
    "i_joystick.c", "i_scale.c", "i_sound.c", "i_system.c", "i_timer.c",
    "memio.c", "m_argv.c", "m_bbox.c", "m_cheat.c", "m_config.c",
    "m_controls.c", "m_fixed.c", "m_menu.c", "m_misc.c", "m_random.c",
    "p_ceilng.c", "p_doors.c", "p_enemy.c", "p_floor.c", "p_inter.c",
    "p_lights.c", "p_map.c", "p_maputl.c", "p_mobj.c", "p_plats.c",
    "p_pspr.c", "p_saveg.c", "p_setup.c", "p_sight.c", "p_spec.c",
    "p_switch.c", "p_telept.c", "p_tick.c", "p_user.c", "r_bsp.c",
    "r_data.c", "r_draw.c", "r_main.c", "r_plane.c", "r_segs.c",
    "r_sky.c", "r_things.c", "sha1.c", "sounds.c", "statdump.c",
    "st_lib.c", "st_stuff.c", "s_sound.c", "tables.c", "v_video.c",
    "wi_stuff.c", "w_checksum.c", "w_file.c", "w_main.c", "w_wad.c",
    "z_zone.c", "w_file_stdc.c", "i_input.c", "i_video.c", "doomgeneric.c",
]

LOCAL_SRCS = [
    "os88libc.c",
    "os88float.c",
    "dg_os88.c",
    "os88snd.c",        # effects: the stream's mixer (SPEC.md 141.6.2)
    "os88mus.c",        # music: MUS on the FM chip (SPEC.md 141.6.3)
]

# x87 mnemonics llvm's disassembler prints; any of these outside
# os88float.c's guarded helpers means the compiler emitted coprocessor code
X87_OPS = ("fld", "fst", "fild", "fist", "fadd", "fsub", "fmul", "fdiv",
           "fcom", "fucom", "fchs", "fabs", "fsqrt", "frndint", "fxch",
           "fnstcw", "fldcw", "fnstsw", "fninit", "fwait", "wait")


# 486-and-later integer opcodes a 386 raises #UD on (objdump's spelling, so
# with the operand-size suffix: "bswapl"). ud2 is left out: it is the trap
# clang writes for __builtin_trap, and a #UD is what it is for. A plain nop
# (90, or 66 90) is the 386's and prints as "nop"
I486_OPS = ("bswap", "cmpxchg", "xadd", "invd", "wbinvd", "invlpg", "cpuid",
            "rdtsc", "rdmsr", "wrmsr", "cmov", "rsm", "sysenter", "sysexit",
            "nopl", "nopw")             # 0F 1F: the P6's long NOP

# the 386 spelling of bswap: the low word's bytes, the halves, the low word's
# bytes again. ROR writes CF and OF, which BSWAP leaves alone - and the
# compiler may keep a compare's flags across a bswap - so they are kept
_BSWAP_386 = "\tpushfl\n\trorw\t$8, %{w}\n\trorl\t$16, %{r}\n\trorw\t$8, %{w}\n\tpopfl"


def fix_486(asm):
    """Rewrite every `bswapl %reg` in clang's assembly as 386 code. Returns
    (text, count)."""
    out, n = [], 0
    for line in asm.splitlines(True):
        t = line.split()
        if len(t) == 2 and t[0] == "bswapl" and t[1].startswith("%e"):
            r = t[1][1:]
            out.append(_BSWAP_386.format(r=r, w=r[1:]) + "\n")
            n += 1
        else:
            out.append(line)
    return "".join(out), n


def check_386(objs):
    """Fail the build if an object holds an opcode a 386 does not have."""
    for obj in objs:
        r = subprocess.run(["objdump", "-d", "--no-show-raw-insn", obj],
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit("build32: objdump could not read %s - the 386 check "
                     "needs it" % obj)
        for line in r.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].endswith(":") and \
                    parts[1].startswith(I486_OPS):
                sys.exit("build32: %s holds a 486+ opcode (%s) - DOOM32.BIN "
                         "must run on a 386 (SPEC.md 141.3)"
                         % (obj, line.strip()))


def check_no_x87(objs):
    """Fail the build if an object other than os88float.o holds x87 code."""
    for obj in objs:
        if os.path.basename(obj) == "os88float.o":
            continue
        r = subprocess.run(["objdump", "-d", "--no-show-raw-insn", obj],
                           capture_output=True, text=True)
        if r.returncode != 0:
            continue                    # no objdump: the check is advisory
        for line in r.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].endswith(":") and \
                    parts[1].startswith(X87_OPS):
                sys.exit("build32: %s holds x87 code (%s) - DOOM32.BIN must "
                         "run without a coprocessor (SPEC.md 141.3.1)"
                         % (obj, line.strip()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="Path to doomgeneric/ directory")
    ap.add_argument("--app", required=True, help="Path to apps/doom/ directory")
    ap.add_argument("--objdir", required=True, help="Directory for .o files")
    ap.add_argument("-o", "--output", required=True, help="Output DOOM32.BIN path")
    ap.add_argument("--map", help="Optional symbol map output")
    ap.add_argument("--cc", default="clang", help="Clang compiler binary")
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
        "-DCMAP256",
        # i_sound.c's sound and music modules: DG_sound_module and
        # DG_music_module are os88snd.c's and os88mus.c's (SPEC.md 141.6);
        # libc/SDL_mixer.h is the empty header its include wants
        "-DFEATURE_SOUND",
        "-DDOOMGENERIC_RESX=320",
        "-DDOOMGENERIC_RESY=200",
        "-DNORMALUNIX",
        "-Wno-everything",
        "-I", os.path.join(args.app, "libc"),
        "-I", args.app,
        "-I", args.src,
    ]

    jobs = []
    objs = []
    # the flags live in this file: a change to it rebuilds every object
    flags_mtime = os.path.getmtime(os.path.abspath(__file__))
    for name in DOOM_SRCS:
        src = os.path.join(args.src, name)
        obj = os.path.join(args.objdir, name[:-2] + ".o")
        objs.append(obj)
        if (not os.path.exists(obj)
                or os.path.getmtime(obj) < max(os.path.getmtime(src), flags_mtime)):
            jobs.append((src, obj, False))

    hdr_mtime = max(
        os.path.getmtime(os.path.join(args.app, "os88doom.h")),
        *(os.path.getmtime(os.path.join(root, f))
          for root, _, files in os.walk(os.path.join(args.app, "libc"))
          for f in files),
    )
    for name in LOCAL_SRCS:
        src = os.path.join(args.app, name)
        obj = os.path.join(args.objdir, name[:-2] + ".o")
        objs.append(obj)
        if (not os.path.exists(obj)
                or os.path.getmtime(obj) < max(os.path.getmtime(src), hdr_mtime,
                                               flags_mtime)):
            jobs.append((src, obj, True))

    def compile_one(item):
        src, obj, strict = item
        cmd = list(cflags)
        if strict:
            cmd = [c for c in cmd if c != "-Wno-everything"]
            cmd += ["-Wall", "-Wextra", "-Wno-unused-parameter"]
        asm = obj[:-2] + ".s"
        r = subprocess.run(cmd + ["-S", src, "-o", asm],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return src, r.returncode, r.stdout, r.stderr
        with open(asm) as f:
            text, n = fix_486(f.read())
        if n:
            with open(asm, "w") as f:
                f.write(text)
        # -march=i386 here too: the assembler pads alignment with the
        # CPU's own NOPs, and its default CPU's are 0F 1F (P6 and later)
        a = subprocess.run([args.cc, "-target", "i386-none-elf", "-m32",
                            "-march=i386", "-c", asm, "-o", obj],
                           capture_output=True, text=True)
        return src, a.returncode, r.stdout + a.stdout, r.stderr + a.stderr

    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
            for src, rc, out, err in ex.map(compile_one, jobs):
                if out:
                    sys.stdout.write(out)
                if err:
                    sys.stderr.write(err)
                if rc != 0:
                    sys.exit(f"build32: failed compiling {src}")

    check_no_x87(objs)
    check_386(objs)

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(args.app)))
    linker = os.path.join(repo_root, "tools", "elf32flat.py")
    lcmd = [
        sys.executable, linker,
        "--base", "0x1000",
        "--entry", "os88_doom_main",
        "-o", args.output,
    ]
    if args.map:
        lcmd += ["--map", args.map]
    lcmd += objs
    r = subprocess.run(lcmd)
    if r.returncode != 0:
        sys.exit(r.returncode)


if __name__ == "__main__":
    main()
