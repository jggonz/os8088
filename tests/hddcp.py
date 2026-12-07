#!/usr/bin/env python3
"""The hard-disk driver's Control Panel page, and the two windows behind it
(the Format tool's, and the INSTALL.O88 wizard its Install button starts).

SPEC.md 51.3: no driver row is wanted by default, so the Hard Drive row has
to be TICKED once before its page exists at all (SPEC.md 31.9 - the item list
is the static rows plus one per loaded driver that publishes DSV_CPNAME).

Every coordinate here is the module's OWN constant rather than an estimate.
A first pass guessed the Drivers page's row pitch, clicked the same row
twice, and reported that the driver would not load.

  python3 hddcp.py [system.img] [out.bin]

**BOTH ARGUMENTS DEFAULT**, and that is what makes this a registered row
rather than a tool somebody remembers to run: `tests/suite.py` invoked it with
none and every soak run of it died on `sys.argv[1]` before the emulator
started. A row whose arguments only exist in a docstring is a row that does not
run.

It ASSERTS as well as captures, for the same reason. Everything it already
notices - no Control Panel, a driver that will not tick in, a window that does
not open - was a printed `!!` and an exit code of 0, so the row passed while
reporting the failure it exists to find.

It also gates SPEC.md 52.6.1: **the tick is the mount**. dsk_vtab is read
either side of the Drivers-page click and a volume must have appeared, with
no click on Mount anywhere - the same sequence this file already drove, now
asserting the thing that used to need a second button.
"""
import sys, struct
sys.path.insert(0, "tools")
import os88marty as M
from os88mouse import Mouse

IMG = sys.argv[1] if len(sys.argv) > 1 else "build/os8088-360.img"
# ...WITH THE HARD DISK ANSWERED OFF (tests/hdoff.py): SPEC.md 51.3.2 loads
# HDD.DRV at boot on this machine, and this row's subject is the TICK - "the
# tick is the mount" - so it starts from the state a user reaches by unticking
import hdoff                                                # noqa: E402
IMG = hdoff.image(IMG)
OUT = sys.argv[2] if len(sys.argv) > 2 else "build/hddcp.bin"
bad = []                                # what to fail on at the end
MACHINE = "os8088_xt_hdd"
from os88geom import WIN_SIZE, MAX_WIN   # NOT a local copy: this one
                                        # moved 28 -> 30 with SPEC.md
                                        # 13.8.2's W_ONDRAG, and a stale
                                        # stride decodes window 1 as
                                        # garbage and reads it as unused

CP_I0Y, CP_IROWH = 6, 14           # ctrl.inc: the item list
CP_DIVX, CP_RX = 88, 96            # ...the divider, and the pane's left edge
CP_DBY1, CP_DROWH = 20, 26         # ...the Drivers page's hit bands
CP_IDRV = 2                        # SPEC.md 31.3
HDP_BY, HDP_BH = 98, 16            # cppage.inc: the Disks page's button row
HDP_B0X, HDP_BW0 = 2, 64           # ...Format, which OPENS the partition tool
HDP_B2X, HDP_BW2 = 74, 64          # ...Install, the MIDDLE of the three
HDP_F0X, HDP_FW = 12, 46           # cppage.inc: the cylinders field
HDP_EY, HDP_FH = 63, 11            # ...and the C/H/S editor's row
HDP_DY, HDP_DX, HDP_DW = 78, 146, 72   # ...and Detect (SPEC.md 52.13.5.2)
HDD_FLAGS, HDD_CYL = 2, 4          # hddabi.inc: a device row's flags, cylinders
                                   #    (SPEC.md 52.4)
DRVR_SZ, DRVR_SEG = 16, 2          # driver.inc: 0 = not loaded
HDD_ROW = 1                        # drv_tab row 1 is the hard disk
DVOL_MAX, DV_SIZE, DVK_FREE = 8, 16, 0xFF       # disk.inc: dsk_vtab's rows


def wins(m):
    b = m.read(m.sym("wm_wins"), WIN_SIZE * MAX_WIN)
    return [(i,) + tuple(struct.unpack_from("<H", b[i*WIN_SIZE:], o)[0]
                         for o in (2, 4, 6, 8))
            for i in range(MAX_WIN)
            if struct.unpack_from("<H", b[i*WIN_SIZE:], 0)[0] & 2]


def quiet(m, s=12.0):
    try:
        M.settle(m, limit=s)
    except M.MartyError:
        pass


def hdd_seg(m):
    return int.from_bytes(
        m.read(m.sym("drv_tab") + HDD_ROW * DRVR_SZ + DRVR_SEG, 2), "little")


def nvol(m):
    """Live rows of dsk_vtab - a mount adds one (SPEC.md 18.7)."""
    b = m.read(m.sym("dsk_vtab"), DVOL_MAX * DV_SIZE)
    return sum(1 for i in range(DVOL_MAX) if b[i * DV_SIZE] != DVK_FREE)


shots = []
with M.launch(IMG, apps="build/apps360.img", machine=MACHINE) as m:
    M.settle(m)
    mo = Mouse(marty=m)

    # the COMPACT face: every coordinate here is its, and kern_mega's
    # port boots mega.img (CPWIDE.DRV) on Bochs' VGA, where the panel
    # would open WIDE (SPEC.md 135.2, 135.13, tests/cpface.py)
    import cpface
    cpface.compact(m, m.sym)
    mo.menu(8, 8, 8, 40)                        # chip menu -> Control Panel
    quiet(m)
    cp = [w for w in wins(m) if w[3] >= 280 and w[4] >= 100]
    if not cp:
        sys.exit("no Control Panel")
    cp = cp[0]
    x0, y0 = cp[1] + 1, cp[2] + 18
    print(f"  panel={cp}  hdd seg before = {hdd_seg(m):#06x}")

    def item(n):
        mo.click(x0 + 40, y0 + CP_I0Y + n * CP_IROWH + 7)
        quiet(m)

    def grab(w, tag):
        m.pause()
        W, H, px = m.fbuf()
        buf = bytes(px[(y * W + x) * 3]
                    for y in range(w[2], min(w[2] + w[4], H))
                    for x in range(w[1], min(w[1] + w[3], W)))
        shots.append((tag, w[3], w[4], buf))
        m.run()
        print(f"  {tag}: {w[3]}x{w[4]}")

    item(CP_IDRV)                               # the Drivers page
    grab(cp, "drivers")
    # ...and the hard-disk row's band. The bands start at CP_DBY1 and are one
    # CP_DROWH each; cp_drv_click divides rather than laddering, so the middle
    # of the band is the safe aim.
    vol0 = nvol(m)                              # ...before the tick, because
                                                # the tick is what mounts now
    mo.click(x0 + CP_RX + 40, y0 + CP_DBY1 + HDD_ROW * CP_DROWH + CP_DROWH // 2)
    quiet(m, 30.0)                              # a mount is a floppy read's
                                                # worth of hard-disk reads
    seg = hdd_seg(m)
    print(f"  hdd seg after tick = {seg:#06x}")
    grab(cp, "drivers_ticked")
    if not seg:
        bad.append("the driver did not tick in - the Disks page cannot exist")
        print("  !! " + bad[-1])

    # SPEC.md 52.6.1: THE TICK MOUNTS. No click on Mount has happened yet and
    # this machine's VHD carries one FAT partition, so a volume must have
    # appeared - and dsk_vtab is the instrument rather than the desktop,
    # because an icon is a repaint away and a table row is not.
    vol1 = nvol(m)
    print(f"  dsk_vtab live rows: {vol0} -> {vol1}")
    if seg and vol1 <= vol0:
        bad.append("the tick did not mount the disk (SPEC.md 52.6.1)")
        print("  !! " + bad[-1])

    # The driver's page is appended after the static rows (SPEC.md 31.9), so
    # it is the row past the last one. cp_nst is the static count.
    nst = m.read(m.sym("cp_nst"), 1)[0]
    print(f"  cp_nst={nst}, so the driver's page is list ordinal {nst}")
    cpface.select(m, mo, m.sym, x0, y0, nst, "hddcp")   # scrolled to (31.1.5)
    quiet(m)
    grab(cp, "disks")

    # --- SPEC.md 52.13.5.1: the C/H/S fields take TYPED digits -------------
    # The row is read out of the driver's own segment (hd_devs, row 0's
    # HDD_CYL), so this is memory rather than a picture. A click on the
    # cylinders field selects it, the first digit REPLACES and the rest
    # append, Backspace drops one, and a digit past the ceiling (1,024 on
    # this BIOS row) is refused. Then a fresh number is typed over it, and
    # DETECT (52.13.5.2) must put the probe's count back and clear the
    # set-by-hand bit - which is what keeps it out of SYSTEM.CFG.
    import os88drvsym
    import os88geom as geom
    dsyms = os88drvsym.symbols("hdd.bin")

    # ON kern_mega THE ROW'S SEGMENT IS A SELECTOR (KERN-MEGA-MEMORY-PLAN
    # MC7.4), and SEG << 4 reads unrelated memory: mega-hddcp read 14374 for
    # every value, the probe's included, and failed the typing it never saw.
    # hdext and hdtake read it through m.lin there; so does this.
    def hd_devs():
        seg = hdd_seg(m)
        base = (m.lin(seg, 0) if getattr(m, "bochs", False)
                else geom.drv_base(seg))
        return base + dsyms["hd_devs"]

    def cyl():
        return struct.unpack("<H", m.read(hd_devs() + HDD_CYL, 2))[0]

    def flags():
        return m.read(hd_devs() + HDD_FLAGS, 1)[0]

    def keys(*names):
        for k in names:
            m.key(k)
            quiet(m, 4.0)

    was = cyl()
    mo.click(x0 + CP_RX + HDP_F0X + HDP_FW // 2, y0 + HDP_EY + HDP_FH // 2)
    quiet(m)
    seen = []
    keys("Digit3", "Digit0", "Digit0")
    seen.append(cyl())                          # 300: replaced, then appended
    keys("Backspace")
    seen.append(cyl())                          # 30
    keys("Digit9", "Digit9")
    seen.append(cyl())                          # 309: the 9th digit refused
    keys("ArrowRight", "ArrowLeft")             # another key: starts afresh
    keys("Digit5", "Digit1", "Digit2")
    seen.append(cyl())                          # 512
    keys("Backspace", "Backspace", "Backspace")
    seen.append(cyl())                          # 0: EMPTIED, and it stays so
    keys("Digit7")
    seen.append(cyl())                          # 7, not the old number's 57
    hand = flags() & 2
    grab(cp, "disks_typed")                     # 'Set by hand', Detect live
    mo.click(x0 + CP_RX + HDP_DX + HDP_DW // 2, y0 + HDP_DY + 8)
    quiet(m)
    seen.append(cyl())                          # Detect: the probe's again
    grab(cp, "disks_detected")                  # 'As detected', Detect grey
    print(f"  typed cylinders, then Detect: {seen} (probe {was}), "
          f"set-by-hand bit {hand >> 1} -> {(flags() & 2) >> 1}")
    if seen != [300, 30, 309, 512, 0, 7, was]:
        bad.append(f"typing into the cylinders field, then Detect, gave "
                   f"{seen}, want [300, 30, 309, 512, 0, 7, {was}] (SPEC.md "
                   f"52.13.5.1, 52.13.5.2)")
        print("  !! " + bad[-1])
    if not hand or flags() & 2:
        bad.append("the set-by-hand bit was not set by typing and cleared "
                   "by Detect (SPEC.md 52.13.5.2)")
        print("  !! " + bad[-1])

    # --- and the two WINDOWS behind it -------------------------------------
    # Format and Install both just OPEN a window - Format the tool's own,
    # Install the INSTALL.O88 wizard's (SPEC.md 52.10.4.4), a POSTED launch
    # off the boot volume, so it is waited for rather than settled on.
    # Neither writes to the disk until a button inside is clicked, and none
    # is.
    def pane_click(px, py):
        mo.click(x0 + CP_RX + px, y0 + py)
        quiet(m, 20.0)                          # the tool is a floppy read

    def newwin(known):
        return next((w for w in wins(m) if w[0] not in known), None)

    for tag, bx, bw in (("tool", HDP_B0X, HDP_BW0),
                        ("installer", HDP_B2X, HDP_BW2)):
        known = {w[0] for w in wins(m)}
        pane_click(bx + bw // 2, HDP_BY + HDP_BH // 2)
        try:
            M.until(m, lambda _: newwin(known) is not None,
                    f"the {tag} window", limit=60.0)
            quiet(m)
        except M.MartyError:
            pass
        w = newwin(known)
        if w is None:
            bad.append(f"{tag} did not open")
            print(f"  !! {bad[-1]}")
            continue
        print(f"  {tag} window = {w}")
        grab(w, tag)
        mo.click(w[1] + 8, w[2] + 9)            # its close box
        quiet(m)
        # the Control Panel is behind now; one click RAISES it and is not
        # dispatched (SPEC.md 13: W_ONCLICK fires on the frontmost alone)
        mo.click(x0 + 40, y0 + 4)
        quiet(m)

with open(OUT, "wb") as f:
    f.write(struct.pack("<H", len(shots)))
    for tag, W, H, px in shots:
        t = tag.encode()
        f.write(struct.pack("<BHHI", len(t), W, H, len(px)) + t + px)
print(f"wrote {OUT}: {len(shots)} captures")
if len(shots) != 7:
    bad.append(f"{len(shots)} capture(s), not 7")
if bad:
    sys.exit("hddcp FAILED: " + "; ".join(bad))
print("hddcp: all seven surfaces drew")
