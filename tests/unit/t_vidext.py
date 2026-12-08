#!/usr/bin/env python3
"""The external renderer hook's inventory (SPEC.md 120.3.1).

Every planar drawing body in the kernel dispatches on [vid_mono] (or on
[vid_planes]), and on a packed display every one of those bodies must either
hand the work to VESA.DRV or refuse it on purpose. This row keeps the list
honest in three ways:

  1. the DISPATCH SITES are a registry, tests/vidext.txt: one line per
     `cmp byte [vid_mono], 0` / `mov r8, [vid_mono]` / `cmp byte [vid_planes],
     1` in the kernel, by file and count, each hooked or exempt with a reason.
     A new site fails `make` until it is written down - a new planar body
     that forgot its VIDEXT would otherwise program the VGA's ports on a
     packed mode and draw nothing anyone can diagnose;
  2. every selector kernel/vxabi.inc names is EMITTED exactly once in the
     kernel (`VIDEXT n`, `VIDEXTC n, exit`, `VIDEXTM n, mono`, `VXGO n`,
     `VXCALL n`), so
     the driver's table and the kernel's hooks cannot drift;
  3. the driver's jump table has one body per selector and none of them is
     the refusal stub, so a selector the driver stopped answering is a build
     failure and not a blank area on the glass.

Host-side, no emulator, part of the fast tier.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from harness import check, done                           # noqa: E402

REG = os.path.join(ROOT, "tests", "vidext.txt")
SITE = re.compile(r"^\s*(cmp byte \[vid_mono\], 0|mov [a-d][lh], \[vid_mono\]"
                  r"|cmp byte \[vid_planes\], 1)(\s|$)")
HOOK = re.compile(r"^\s*(VIDEXT|VIDEXTC|VIDEXTF|VIDEXTM|VIDEXTR|VXGO|VXCALL)\s+(\S+)")
SEL = re.compile(r"^(VX_[A-Z0-9]+)\s+equ\s+(\d+)")


def code(line):
    return line.split(";", 1)[0]


def main():
    # --- 1. the dispatch sites, by file, against the registry -------------
    reg = {}
    for line in open(REG):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        f, n, status = line.split(None, 2)
        reg[f] = (int(n), status)
    found = {}
    for f in sorted(os.listdir(os.path.join(ROOT, "kernel"))):
        if not f.endswith(".inc"):
            continue
        n = 0
        with open(os.path.join(ROOT, "kernel", f), errors="replace") as fh:
            for line in fh:
                if SITE.match(code(line)):
                    n += 1
        if n:
            found[f] = n
    for f, n in sorted(found.items()):
        want = reg.get(f)
        check(want is not None and want[0] == n,
              "%s: %d dispatch site(s) on [vid_mono]/[vid_planes], registered"
              % (f, n),
              "a NEW planar dispatch is a body VESA.DRV does not draw: hook it "
              "(VIDEXT/VIDEXTC/VIDEXTR) or write it into tests/vidext.txt with "
              "the reason it needs no hook - registered %r"
              % (want,))
    for f in reg:
        check(f in found, "%s: the registry's file still has sites" % f,
              "a registry row for a file with no site left is stale: delete it")

    # --- 2. every selector emitted exactly once in the kernel --------------
    sels = {}
    for line in open(os.path.join(ROOT, "kernel", "vxabi.inc")):
        m = SEL.match(line)
        if m and m.group(1) not in ("VX_NSEL", "VX_CONT", "VX_SELM"):
            sels[m.group(1)] = int(m.group(2))
    nsel = None
    for line in open(os.path.join(ROOT, "kernel", "vxabi.inc")):
        m = re.match(r"^VX_NSEL\s+equ\s+(\d+)", line)
        if m:
            nsel = int(m.group(1))
    check(nsel is not None and len(sels) == nsel and
          sorted(sels.values()) == list(range(nsel)),
          "vxabi.inc: VX_NSEL selectors, numbered 0..%s" % (nsel,),
          "the selectors index the driver's jump table")
    emitted = {s: 0 for s in sels}
    # A MODULE IMAGE that issues a selector a kernel body already owns, with
    # that body's register contract unchanged, is a second CALLER of the one
    # driver body, not a second body - so it is listed here with its reason
    # and held to exactly that: the selector must still have its one kernel
    # hook, and the image may issue nothing else.
    REUSE = {"wallmod.inc": ("VX_BLIT4", "VX_BLITD"),  # WALL.DRV lays a VESA
    #   row with gfx_blit4's own selector and block (SPEC.md 136.6), and a
    #   16bpp row in the file's palette with OSAPI_GFX_BLITD's (120.25): no
    #   VX_ABI_VER move
             "fsx.inc": ("VX_LEAVE",)}  # kern_mega's real-mode bracket's
    #   drop (fsx_rdownf, `.mega`): vid_cga_equip's VX_LEAVE, sent once more
    #   before the hook goes to vx_null, because the bracket's mode sets
    #   reach vid_cga_equip with no driver behind it (SPEC.md 120.28.2)
    reused = {}
    for f in sorted(os.listdir(os.path.join(ROOT, "kernel"))):
        if not f.endswith(".inc"):
            continue
        if f in REUSE:
            with open(os.path.join(ROOT, "kernel", f), errors="replace") as fh:
                for line in fh:
                    m = re.match(r"^\s*(?:\w+\s+)?db\s+(VX_[A-Z0-9]+)"
                                 r"(?:\s*\|\s*VX_CONT)?\s*$", code(line))
                    if m or HOOK.match(code(line)):
                        sel = m.group(1) if m else \
                            HOOK.match(code(line)).group(2).rstrip(",")
                        reused.setdefault(f, []).append(sel)
            for sel in reused.get(f, []):
                check(sel in REUSE[f],
                      "%s issues only the selectors it is listed for (%s)"
                      % (f, sel),
                      "a module may reuse a kernel body's selector and "
                      "contract; a NEW selector is an ABI change "
                      "(vxabi.inc's VX_ABI_VER)")
            continue
        with open(os.path.join(ROOT, "kernel", f), errors="replace") as fh:
            for line in fh:
                c = code(line)
                m = HOOK.match(c)
                if m and m.group(1) != "VIDEXTR":
                    emitted[m.group(2).rstrip(",")] = \
                        emitted.get(m.group(2).rstrip(","), 0) + 1
                    continue
                m = re.match(r"^\s*(?:\w+\s+)?db\s+(VX_[A-Z0-9]+)"
                             r"(?:\s*\|\s*VX_CONT)?\s*$", c)
                if m:
                    emitted[m.group(1)] = emitted.get(m.group(1), 0) + 1
    for s in sorted(sels, key=sels.get):
        check(emitted.get(s, 0) == 1,
              "%s is hooked exactly once in the kernel (%d)" % (s, emitted.get(s, 0)),
              "a selector with no hook is a driver body nothing reaches; one "
              "with two is two bodies claiming one register contract")

    # --- 3. the driver answers every selector with a body -----------------
    drv = open(os.path.join(ROOT, "drivers", "vesa", "vesa.asm"),
               errors="replace").read()
    # (a %ifndef PKG_MEGA round a row: kern_mega's image stops before VX_BK,
    # which only kern_big and kern_emu send - vxabi.inc; rows counted are
    # the shipped arm's)
    m = re.search(r"^vx_jt:\n((?:\s*(?:dw\s+\S+|%(?:ifn?def|endif)).*\n)+)",
                  drv, re.M)
    rows = re.findall(r"^\s*dw\s+(\S+)", m.group(1), re.M) if m else []
    check(len(rows) == nsel, "vesa.asm: vx_jt has VX_NSEL (%s) rows (%d)"
          % (nsel, len(rows)), "the kernel's selector would index past it")
    check(rows and all(r != "vxp_refuse" for r in rows),
          "vesa.asm: no selector is answered by the refusal stub",
          "a refused primitive is a blank area on the glass: either give it "
          "a body or take its hook out and register the site as exempt - "
          "%r" % ([r for r in rows if r == "vxp_refuse"],))
    done("t_vidext")


if __name__ == "__main__":
    main()
