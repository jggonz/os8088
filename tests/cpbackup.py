#!/usr/bin/env python3
"""Does the Control Panel's Backup page carry SYSTEM.CFG to a floppy and back?
   (SPEC.md 31.17)

    make && python3 tests/cpbackup.py [--shots DIR]

One machine, a system disk in A: and a blank floppy in B:, driven the way a
hand does it - the page's two buttons, the Standard File dialog's Save and
Open forms - and every result checked from OUTSIDE the guest (os88flush), so a
writer and a reader that agree on the same wrong bytes cannot pass:

  1. BACK UP. Back Up... opens the Save form seeded with SETTINGS.CFG; Drive
     to B: and Enter. B:\\SETTINGS.CFG is then an ordinary (not hidden) file,
     a SYSTEM.CFG by its signature, generation, records and terminator - and
     its 'SM' record says Pre-emptive, the setting live when it was made.
  2. REFUSE. Restore... on a file that is not a backup (JUNK.CFG, put on B:
     by the host) says 'Not a settings backup', holds nothing and does not
     restart.
  3. RESTORE, TWO DRIVES. Cooperative is picked and the panel closed, so the
     system disk's SYSTEM.CFG says Cooperative. Restore... from B: writes the
     backup over it byte for byte and restarts - the panel's flush skipped,
     or it would have written Cooperative straight back - and the machine
     comes up Pre-emptive.
  4. RESTORE, ONE DRIVE. Cooperative again; then the BACKUP floppy goes into
     A:, where a one-drive machine has it. Restore... reads and checks it,
     finds no KERNEL.SYS in A: and HOLDS it: 'Insert the system disk' and the
     page's note line. The system disk back in A:, Restore... again writes
     the held copy with no second dialog and restarts Pre-emptive.

VERIFIED TO FAIL: with `mov al, 1` before cp_bk_sys's ui_reboot_post made
`xor al, al` (a flushing restart) leg 3 comes up Cooperative - its panel owes
the Cooperative it has just re-picked, which is the case the flag is for; with cp_bk_valid
answering CF = 0 for everything leg 2 restarts; with the sc_m_ser call taken
out of cp_bk_done's Back Up the shortcuts' trailer is lost (a desktop with no
shortcut still passes - the trailer check here is structural).
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import os88flush                                            # noqa: E402
import os88geom as geom                                     # noqa: E402
import os88marty                                            # noqa: E402
import os88sym                                              # noqa: E402
import os88ui                                               # noqa: E402
import dispcp                                               # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--sys", default=os.environ.get("OS88_SYSIMG",
                                                "build/os8088-360.img"))
ap.add_argument("--machine", default=os88marty.machine("os8088_5150_cga"))
ap.add_argument("--shots", default=None,
                help="write PNGs of the page and its answers here")
args = ap.parse_args()

E = os88sym.equates()
CP_IBAK = E["CP_IBAK"]
CPB_BTY, CPB_BTH, CPB_BTW = E["CPB_BTY"], E["CPB_BTH"], E["CPB_BTW"]
CPB_B0X, CPB_B1X = E["CPB_B0X"], E["CPB_B1X"]
CP_RX, TITLE_H = 96, geom.TITLE_H
SIG = b"O88CFG\0\0"
fails = []


def check(name, cond, note=""):
    print("  [%s] %s %s" % ("PASS" if cond else "FAIL", name, note))
    if not cond:
        fails.append(name)


def records(b):
    """{key: (ver, data)} of a SYSTEM.CFG, or None if its container is bad."""
    if len(b) < 12 or b[:8] != SIG or struct.unpack_from("<H", b, 8)[0] != 3:
        return None
    out, i = {}, 10
    while i + 2 <= len(b):
        k = struct.unpack_from("<H", b, i)[0]
        if k == 0:
            return out
        if i + 4 > len(b) or i + 4 + b[i + 3] > len(b):
            return None
        out[b[i:i + 2].decode("latin-1")] = (b[i + 2], b[i + 4:i + 4 + b[i + 3]])
        i += 4 + b[i + 3]
    return None


def blank(path, junk=None):
    with open(path, "wb") as f:
        f.write(b"\0" * 368640)
    subprocess.run(["mformat", "-i", path, "-f", "360", "::"], check=True)
    if junk:
        j = path + ".junk"
        with open(j, "wb") as f:
            f.write(junk)
        subprocess.run(["mcopy", "-i", path, j, "::JUNK.CFG"], check=True)
        os.unlink(j)


tmp = tempfile.mkdtemp(prefix="cpbak")
bdisk = os.path.join(tmp, "backup.img")
blank(bdisk, junk=b"O88CFG\0\0\x03\0" + b"\xff" * 40)   # signature, no records
if args.shots:
    os.makedirs(args.shots, exist_ok=True)


def shot(ui, name):
    if not args.shots:
        return
    ui.still()
    W, H, px = ui.m.fbuf()
    import shot as shotlib
    shotlib.png(os.path.join(args.shots, name + ".png"), W, H, px)


def pane(ui):
    wx, wy = dispcp._cp_win(ui.m, ui.sym)
    return wx + 1 + CP_RX, wy + TITLE_H + 1


def button(ui, x0):
    px, py = pane(ui)
    ui.mo.click(px + x0 + CPB_BTW // 2, py + CPB_BTY + CPB_BTH // 2, settle=0)


def sched(ui, coop):
    """The Scheduler page's radio, the way a hand picks it, and the close
    that writes SYSTEM.CFG."""
    dispcp.open_panel(ui.m, ui.mo, ui.sym, None, page=0)
    px, py = pane(ui)
    ui.mo.click(px + 4 + 6, py + 26 + coop * 20 + 6, settle=0)
    ui._wait(lambda: ui._byte("sch_coop") == coop, "the scheduler mode",
             os88ui.T_NAV)
    dispcp.close_panel(ui.m, ui.mo, ui.sym, None)


def to_drive(ui, w, drive):
    for _ in range(8):
        if ui.m.read((geom.KERNEL_SEG << 4) + ui._word("fdlg_blk")
                     + geom.FS_DRV, 1)[0] == drive:
            return
        ui.chooser_button(ui.CH_DRIVE, w)
        os88marty.ui_done(ui.m)
    raise RuntimeError("the chooser never reached drive %d" % drive)


def restarted(ui):
    """Wait out a restart: the resident title's first byte, spoiled before
    the click, comes back when the new kernel is loaded (.bss survives a warm
    boot and cannot say so), then the boot gate on state."""
    ui._wait(lambda: ui.m.read(ui.sym("cp_ttl"), 1)[0] == ord("C"),
             "the kernel to be reloaded by the restart", 90.0)
    os88marty.kernel_up(ui.m)


def swapped(m):
    """An XT drive has no change line: os8088 notices a swap once the motor
    has stopped, 2.03 GUEST seconds (SPEC.md 18.9.1). Three, then run on."""
    m.advance(cycles=3 * 4772727)
    m.run()


def spoil(ui):
    ui.m.write(ui.sym("cp_ttl"), b"X")


with os88ui.boot(args.sys, apps=bdisk, machine=args.machine,
                 quick=True) as ui:
    m = ui.m
    fl = os88flush.Flush(marty=m)
    print("== the Backup page (%s, %s) ==" % (args.sys, args.machine))

    # --- 1: Back Up ---------------------------------------------------------
    dispcp.open_panel(m, ui.mo, ui.sym, None, page=CP_IBAK)
    shot(ui, "backup-page")
    button(ui, CPB_B0X)
    w = ui.chooser()
    ebuf = bytes(m.read(ui.sym("fdlg_name"), 13)).split(b"\0")[0]
    check("Back Up... opens the Save form on SETTINGS.CFG",
          w.title.startswith("Save") and ebuf == b"SETTINGS.CFG",
          "(%r, %r)" % (w.title, ebuf))
    to_drive(ui, w, 1)
    shot(ui, "backup-save-dialog")
    ui.chooser_save("SETTINGS.CFG")
    txt = ui.wait_toast(says="backed up")
    shot(ui, "backup-done")
    vol = fl.volume(1)
    ent = (vol.find("SETTINGS.CFG") or [None])[0]
    bak = vol.read("SETTINGS.CFG") if ent else b""
    rec = records(bak)
    check("B:\\SETTINGS.CFG is a SYSTEM.CFG", rec is not None,
          "(%d bytes)" % len(bak))
    check("...an ordinary file, not hidden or system",
          ent is not None and not ent.is_system, "(%r)" % (ent,))
    check("...whose 'SM' says Pre-emptive", rec and rec.get("SM", (0, b"?"))[1]
          == b"\0", "(%r)" % (rec and rec.get("SM"),))

    # --- 2: a file that is not a backup is refused --------------------------
    button(ui, CPB_B1X)
    w = ui.chooser()
    to_drive(ui, w, 1)
    ui.chooser_select("JUNK.CFG", w)
    m.key("Enter")
    ui.chooser_gone()
    txt = ui.wait_toast(says="not a settings")
    check("JUNK.CFG is 'Not a settings backup'", True, "(%r)" % txt)
    check("...and no restart is owed", ui._byte("ui_rebootq") == 0)
    dispcp.close_panel(m, ui.mo, ui.sym, None)

    # --- 3: restore from B:, two drives -------------------------------------
    sched(ui, 1)
    sysc = fl.volume(0).read("SYSTEM.CFG")
    check("the system disk now says Cooperative",
          (records(sysc) or {}).get("SM", (0, b"?"))[1] == b"\1")
    # ...and a change OWED in this panel session, as a user's would be: off
    # and back on, so [cp_wdirty] = 1 with Cooperative live. A restart that
    # flushed would write it over the restored file (SPEC.md 31.17.3 step 5)
    dispcp.open_panel(m, ui.mo, ui.sym, None, page=0)
    for coop in (0, 1):
        px, py = pane(ui)
        ui.mo.click(px + 4 + 6, py + 26 + coop * 20 + 6, settle=0)
        ui._wait(lambda: ui._byte("sch_coop") == coop, "the scheduler mode",
                 os88ui.T_NAV)
    check("...and the panel owes a write of it", ui._byte("cp_wdirty") == 1)
    dispcp.open_panel(m, ui.mo, ui.sym, None, page=CP_IBAK)
    button(ui, CPB_B1X)
    w = ui.chooser()
    to_drive(ui, w, 1)
    ui.chooser_select("SETTINGS.CFG", w)
    shot(ui, "restore-open-dialog")
    spoil(ui)
    m.key("Enter")
    restarted(ui)
    check("restored from B: and restarted Pre-emptive",
          ui._byte("sch_coop") == 0, "(sch_coop %d)" % ui._byte("sch_coop"))
    check("A:\\SYSTEM.CFG is the backup, byte for byte",
          fl.volume(0).read("SYSTEM.CFG") == bak)

    # --- 4: one drive: the backup in A:, held, then the system disk ---------
    sched(ui, 1)
    sysimg = os.path.join(tmp, "sys-live.img")
    bakimg = os.path.join(tmp, "bak-live.img")
    m.pause()
    m.flush(0, sysimg)
    m.flush(1, bakimg)
    m.mount(0, bakimg)              # the backup floppy into A:
    swapped(m)
    dispcp.open_panel(m, ui.mo, ui.sym, None, page=CP_IBAK)
    button(ui, CPB_B1X)
    w = ui.chooser()
    to_drive(ui, w, 0)
    ui.chooser_select("SETTINGS.CFG", w)
    m.key("Enter")
    ui.chooser_gone()
    txt = ui.wait_toast(says="system disk")
    shot(ui, "restore-held")
    check("no system disk in A:: the backup is HELD", True, "(%r)" % txt)
    check("...and nothing restarts yet", ui._byte("ui_rebootq") == 0)
    m.pause()
    m.mount(0, sysimg)              # the system disk back
    swapped(m)
    spoil(ui)
    button(ui, CPB_B1X)             # no dialog: the held copy is written
    restarted(ui)
    check("the held backup restored and restarted Pre-emptive",
          ui._byte("sch_coop") == 0, "(sch_coop %d)" % ui._byte("sch_coop"))
    check("A:\\SYSTEM.CFG is the backup, byte for byte",
          fl.volume(0).read("SYSTEM.CFG") == bak)

shutil.rmtree(tmp, ignore_errors=True)
print()
if fails:
    print("FAILURES:")
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("all pass")
