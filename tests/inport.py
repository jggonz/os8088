#!/usr/bin/env python3
"""inport - INPORT.DRV on 86Box's Microsoft InPort card (SPEC.md 9.18).

    make && make mega && python3 tests/inport.py [LEG ...] [--shots DIR]

One boot a leg, each of a shipped system disk whose SYSTEM.CFG wants the
driver (bit 5), with 86Box's `msbus` model as the machine's ONLY mouse:

  xt2    an IBM XT, the card on IRQ 2
  xt5    the same on IRQ 5, past a line that did not answer
  at2    a 286, where the card's IRQ 2 is IRQ 9 at int 71h
  none   the XT with a SERIAL mouse and no InPort: refused with DRVE_HW,
         nothing hooked, and the serial mouse works
  mega   kern_mega (build/mega.img) on a 286: attached in real
         mode before the switch, serving in protected mode after it

A leg that attaches must find the line the card is on; move the pointer by
EXACTLY the counts sent, both ways on both axes (Y down is positive); show a
left and a right press and their releases; drag a menu open and off; and, unloaded by
a restart, give the vector back to the ROM.

Seen red: ip_isr with the X and Y reads swapped sends the pointer to a corner
("pointer stuck"), and ip_lines without its 5 fails xt5 with DRVE_HW.

Needs a built 86Box (python3 tools/os88box.py build).
"""
import argparse
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88box                                                # noqa: E402
from os88fat import Fat12                                     # noqa: E402

B = os.path.join(ROOT, "build")
CARD = "Microsoft Bus Mouse (InPort)"
DRVE_HW = 5
#       profile, the card's jumper (None: no card), the IRQ it must be found on
LEGS = {"xt2": ("xt640", 2, 2), "xt5": ("xt640", 5, 5),
        "at2": ("at286-port", 2, 9), "none": ("xt640", None, None),
        "mega": ("at286-port", 2, 9)}


# an AT's first boot stops in its BIOS setup
PROMPTS = (("F1", "f1"), ("EXIT FOR BOOT", "return"))


def image(src, tmp):
    """SRC with a SYSTEM.CFG wanting the driver (and mega in its name, by which
    os88box picks the kernel's map)."""
    img = os.path.join(tmp, src)
    shutil.copyfile(os.path.join(B, src), img)
    vol = Fat12(img)
    if vol.find("SYSTEM.CFG")[2] is not None:
        vol.delete("SYSTEM.CFG")
    cfg = os.path.join(tmp, "system.cfg")
    with open(cfg, "wb") as f:          # INPORT.DRV's bit 5 (SPEC.md 9.18.1)
        f.write(b"O88CFG\0\0\x03\0DW\x01\x02\x20\0\0\0")
    vol.add(cfg, "SYSTEM.CFG")
    vol.save()
    return img


def leg(name, tmp, shots):
    vm, jumper, irq = LEGS[name]
    mega = name == "mega"
    at = irq == 9
    img = image("mega.img" if mega else "os8088.img" if at
                else "os8088-360.img", tmp)
    cfgs = [("Floppy and CD-ROM drives", "fdd_02_fn", None)]
    if jumper:
        cfgs += [("Input devices", "mouse_type", "msbus"),
                 (CARD, "base", "023c"), (CARD, "irq", str(jumper))]
    bad = []

    def check(ok, what):
        print("inport: %s: %s %s" % (name, "ok  " if ok else "FAIL", what))
        if not ok:
            bad.append("%s: %s" % (name, what))

    with os88box.launch(vm, name="inport-" + name, a=img, cfgs=cfgs,
                        hold=True, fresh=True, temp=True, turbo=True) as bx:
        bx.kernel_up(prompts=PROMPTS)
        row = lambda: bx.memr(bx.sym("inp_row"), 16)
        seg, err = int.from_bytes(row()[2:4], "little"), row()[14]
        if jumper is None:
            check(seg == 0 and err == DRVE_HW,
                  "refused: segment %04X, reason %d" % (seg, err))
        else:
            check(seg != 0, "loaded (segment %04X, reason %d)" % (seg, err))
            if not seg:
                return bad
            vec = (irq + 8 if irq < 8 else irq + 0x68) * 4
            there = int.from_bytes(bx.memr(vec + 2, 2), "little")
            check(there < 0xA000, "IRQ %d's vector is a driver's (%04X)" %
                  (irq, there))
        if mega:
            check(bx.word("k_dsel") != 0x60, "the kernel is in protected mode")

        def settle():
            bx.cmd("step 150")
            return bx.pointer()
        bx.mouse(3, 0)                  # wins the pointer contest
        bx.cmd("step 400")
        bx.to(200, 100)
        for dx, dy in ((40, 0), (-25, 0), (0, 30), (0, -17), (60, 25)):
            x, y = settle()
            bx.mouse(dx, dy)
            got = settle()
            check(got == (x + dx, y + dy), "moved %+d,%+d: %r -> %r" %
                  (dx, dy, (x, y), got))
        for b in (1, 2):
            bx.to(300, 150)
            bx.mouse(0, 0, b)
            settle()
            down = bx.byte("mouse_btn") & 3
            bx.mouse(0, 0, 0)
            settle()
            up = bx.byte("mouse_btn") & 3
            check((down, up) == (b, 0), "button %d: %d down, %d up" %
                  (b, down, up))
            bx.tap("esc")               # a right press may have opened a menu
        if shots:
            bx.cmd("step 1000")
            bx.shot(os.path.join(shots, "inport-%s.png" % name))
        # a drag down the front program's menu and off it: the tracker spins in the UI
        # task, and only the interrupt moves the pointer under it
        bx.to(60, 9)                    # Locator, or Control after a refusal
        bx.mouse(0, 0, 1)
        bx.cmd("step 1500")
        check(bx.byte("menu_dropd") != 0, "a press on the bar dropped a menu")
        if shots:
            bx.shot(os.path.join(shots, "inport-%s-menu.png" % name))
        bx.to(320, 180, buttons=1)
        bx.mouse(0, 0, 0)
        bx.cmd("step 1500")
        check(bx.byte("menu_dropd") == 0, "released off it, it closed")
        if jumper is None:
            return bad
        # the restart's own unload (drv_unload -> DETACH): the vector goes back
        bx.cmd("memw 0x%X 02" % bx.sym("ui_rebootq"))   # UI_RBQ_NOFLUSH
        bx.wait_mem(bx.sym("inp_row") + 2, b"\0\0", 10000)
        now = int.from_bytes(bx.memr(vec + 2, 2), "little")
        check(row()[2:4] == b"\0\0" and now >= 0xA000,
              "unloaded at a restart: the vector is the ROM's (%04X)" % now)
        return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("legs", nargs="*", default=[])
    ap.add_argument("--shots")
    a = ap.parse_args()
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        for name in a.legs or LEGS:
            bad += leg(name, tmp, a.shots)
    for b in bad:
        print("inport: FAIL " + b)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
