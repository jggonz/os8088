#!/usr/bin/env python3
"""
build32.py - Compile upstream doomgeneric + apps/doom 32-bit backend into DOOM32.BIN.

Uses clang -target i386-none-elf (pure 386 integer ISA: -m32 -march=i386
-msoft-float -mno-sse -mno-mmx -ffreestanding -fno-builtin -fno-pie) and
links the ELF32-i386 object files into a flat DM32 binary via tools/elf32flat.py.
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
    "dg_os88.c",
]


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
        "-m32", "-march=i386", "-msoft-float", "-mno-sse", "-mno-mmx",
        "-O2",
        "-ffreestanding", "-nostdinc", "-fno-builtin",
        "-fno-pie", "-fno-pic", "-fno-stack-protector",
        "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
        "-DCMAP256",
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
    for name in DOOM_SRCS:
        src = os.path.join(args.src, name)
        obj = os.path.join(args.objdir, name[:-2] + ".o")
        objs.append(obj)
        if not os.path.exists(obj) or os.path.getmtime(obj) < os.path.getmtime(src):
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
                or os.path.getmtime(obj) < max(os.path.getmtime(src), hdr_mtime)):
            jobs.append((src, obj, True))

    def compile_one(item):
        src, obj, strict = item
        cmd = list(cflags)
        if strict:
            cmd = [c for c in cmd if c != "-Wno-everything"]
            cmd += ["-Wall", "-Wextra", "-Wno-unused-parameter"]
        cmd += ["-c", src, "-o", obj]
        r = subprocess.run(cmd, capture_output=True, text=True)
        return src, r.returncode, r.stdout, r.stderr

    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
            for src, rc, out, err in ex.map(compile_one, jobs):
                if out:
                    sys.stdout.write(out)
                if err:
                    sys.stderr.write(err)
                if rc != 0:
                    sys.exit(f"build32: failed compiling {src}")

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
