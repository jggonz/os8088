#!/usr/bin/env python3
"""cpbakwide - the WIDE Backup page on a VGA desktop (SPEC.md 31.17.5).

    make && python3 tests/cpbakwide.py [--mega] [--sys IMG] [--shots DIR]

tests/cpbackup.py drives the compact page on MartyPC; this drives the page
CPWIDE.DRV draws itself, on QEMU's 640x480 VGA (the shipped wide face; nothing
here is a time), kern_big's build/os8088.img or with --mega kern_mega's
build/mega.img, with a blank 1.44MB floppy in B: and every result read on the
host. `--sys build/vesa.img` runs it on the 1024x768 VESA desktop, where the
wide window is 760 wide and the words wrap at 75 characters (not a row).

  1. the list selects Backup and the page is the wide one (a 618 or 762
     wide frame). Its two buttons are found on the glass, as the 18-row
     edges at x = CPWB_TX - 4 (their y depends on how the words wrapped),
     and a press at each opens the dialog - a hosted page has none there;
  2. Back Up... opens the Save form on SETTINGS.CFG; Enter on B: writes
     B:\\SETTINGS.CFG, a SYSTEM.CFG by its signature and generation;
  3. Restore... on B:\\JUNK.CFG says 'Not a settings backup';
  4. ONE DRIVE: the backup floppy goes into A: (QEMU's `change`); Restore...
     reads it there, finds no KERNEL.SYS and HOLDS it - the toast, and the
     status line under the button turns into a BLUE bar: the hold is the
     dialog's answer, so cp_bk_done's CWV_BAK is what draws it;
  5. the system disk back in A:, Restore... writes the held copy with no
     dialog: A:\\SYSTEM.CFG is the backup byte for byte and the machine
     restarts to the desktop.

VERIFIED TO FAIL: with cp_bk_done's `call far [CPWFP]` (CWV_BAK) taken out, leg 4's
status line stays black on white.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests")]
os.chdir(ROOT)
MEGA = "--mega" in sys.argv
if MEGA:                                # kern_mega's map (fat32.py's lines)
    os.environ["OS88_BUILD"] = os.path.join(ROOT, "build", "megak")
import os88sym                                                # noqa: E402
if MEGA:
    os88sym.default_defines("KERN_BIG", "KERN_MEGA")
import heapmap                                                # noqa: E402
import hmacold                                                # noqa: E402
import os88qemu                                               # noqa: E402
import shot                                                   # noqa: E402
import os88geom as geom                                       # noqa: E402

SHOTS = None
if "--shots" in sys.argv:
    SHOTS = sys.argv[sys.argv.index("--shots") + 1]
    os.makedirs(SHOTS, exist_ok=True)
S = os88sym.linear
E = os88sym.equates()
CP_IBAK = E["CP_IBAK"]
SIG = b"O88CFG\0\0"
TI = 4                                  # a selector's table bit: the LDT

# kernel/cpwide.inc's list (tests/cpwide.py's mirror) and the page's buttons,
# window-relative at 616x408: cpw_bak.inc's layout of its words at 57
# characters, Back Up... under two paragraphs, Restore... under two more
CPW_LT0, CPW_HH, CPW_HG, CPW_RH, CPW_GG, CPW_LW = 4, 13, 3, 20, 6, 120
LAY = [("head",), 0, 1, 9, 8, CP_IBAK, ("head",), 2, 3, 4, ("head",), 5, 6, 7]
BTN_X = 133                     # a button's left edge from the frame's:
BTN_W, BTN_H = 104, 18          # the content box is 1 in, then cpw_bak.inc's
                                # CPWB_TX - 4, CPWB_BW and CPWB_BH
SYSIMG = None
if "--sys" in sys.argv:
    SYSIMG = sys.argv[sys.argv.index("--sys") + 1]
SWAP = 3.0                              # guest seconds after a `change`:
                                        # os8088 sees a swap once the motor
                                        # has stopped (SPEC.md 18.9.1)
fails = []


def check(name, ok, got=""):
    print("  %-58s %s" % (name, "ok" if ok else "FAIL %s" % (got,)))
    sys.stdout.flush()
    if not ok:
        fails.append(name)


class Q(heapmap.Qmp):
    """heapmap's monitor, read through kern_mega's descriptors when it has
    them (tests/fat32.py's MQH), with the key and segment reads os88ui asks"""
    _gdt = _ldt = None

    def __init__(self, sock):
        heapmap.Qmp.__init__(self, sock)
        self.sock = sock

    def _tables(self):
        import re
        while self._gdt is None:
            txt = self.hmp("info registers")
            g = re.search(r"^GDT=\s*([0-9a-f]+)\s+([0-9a-f]+)", txt, re.M)
            l = re.search(r"^LDT=([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)",
                          txt, re.M)
            c = re.search(r"\bCR0=([0-9a-f]+)", txt)
            if g and l and c and int(c.group(1), 16) & 1 \
                    and int(l.group(1), 16) & 0xFFFC:   # protected mode:
                # not a real-mode window of a BIOS call's (SPEC.md 9.7.2)
                self._gdt = (int(g.group(1), 16), int(g.group(2), 16))
                self._ldt = (int(l.group(2), 16), int(l.group(3), 16))
            else:
                time.sleep(0.1)
        return self._gdt, self._ldt

    def selector(self, seg):
        """(base,) of an LDT selector on kern_mega, else None: what
        os88marty.seg_snap asks a machine (tools/os88megacommon.py's
        MegaMixin has the same), so a listing claim reads through its
        descriptor and not as a paragraph"""
        if not (MEGA and seg & TI):
            return None
        (_gb, _gl), (lb, ll) = self._tables()
        if (seg & 0xFFF8) + 7 > ll:
            return None
        d = self.read(lb + (seg & 0xFFF8), 8)
        return (d[2] | d[3] << 8 | d[4] << 16 | d[7] << 24,)

    def sel_base(self, seg):
        """the descriptor's base, or None: os88qemu.seg_snap resolves a
        heap word through `lin` only on a handle that carries this"""
        d = self.selector(seg)
        return d[0] if d else None

    def lin(self, seg, off=0):
        d = self.selector(seg)
        return (d[0] if d else (seg & 0xFFFF) << 4) + off

    def readseg(self, seg, off, n):
        return self.read(self.lin(seg, off), n)

    def key(self, k):
        self.hmp("sendkey " + {"ArrowDown": "down", "ArrowUp": "up",
                               "Enter": "ret", "Backspace": "backspace",
                               "Escape": "esc"}.get(k, k.lower()))
        os88qemu.ui_done(self, S, cap=2.0)

    def close(self):
        pass


def gsleep(q, secs):
    """`secs` of the GUEST's time: the swap is seen by its clock"""
    os88qemu.acted(q, lambda: False, secs=secs, what="a disk swap to settle")


def mtype(img, name):
    r = subprocess.run(["mtype", "-i", img, "::" + name], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def main():
    tmp = tempfile.mkdtemp(dir=os.path.join(ROOT, "build"))
    try:
        return run(tmp)
    finally:
        shutil.rmtree(tmp, True)


def run(tmp):
    blank = os.path.join(tmp, "blank.img")
    with open(blank, "wb") as f:
        f.truncate(1474560)
    subprocess.run(["mformat", "-i", blank, "-f", "1440", "::"], check=True)
    junk = os.path.join(tmp, "junk")
    open(junk, "wb").write(SIG + b"\x03\0" + b"\xff" * 40)
    subprocess.run(["mcopy", "-i", blank, junk, "::JUNK.CFG"], check=True)
    sock, _ = os88qemu.launch_test(
        tmp, sysimg=SYSIMG or ("build/mega.img" if MEGA
                               else "build/os8088.img"),
        apps=blank)
    sysimg, bimg = os.path.join(tmp, "sys.img"), os.path.join(tmp, "apps.img")
    q = Q(sock)
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)
    hmp = lambda *c: [q.hmp(x) for x in c]                  # noqa: E731
    if not os88qemu.kernel_up(q, S):
        raise SystemExit("cpbakwide: no desktop")
    os88qemu.ui_done(q, S, cap=2.0)

    def click(x, y):
        os88qemu.mouse_click(q, S, hmp, x, y)
        os88qemu.ui_done(q, S, cap=2.0)

    class QUI(hmacold.QUI):
        def still(self, frames=0.05):
            os88qemu.ui_done(self.m, self.sym, cap=2.0)
            return self

        def _ui_done(self, what="", **kw):
            return os88qemu.ui_done(self.m, self.sym, cap=2.0)

    ui = QUI(q, mouse=hmacold.QMouse(q), sym=S, verbose=False)
    ui.mo.click = lambda x, y, **kw: click(x, y)

    def dump(name):
        ppm = os.path.join(tmp, name + ".ppm")
        q.hmp('screendump "%s"' % ppm)
        w, h, pix = shot.read_ppm(ppm)
        if SHOTS:
            shot.png(os.path.join(SHOTS, name + ".png"), w, h, pix)
        return w, h, pix

    def buttons(win):
        """[(x, y)] window-relative centres of the page's buttons: the
        black runs BTN_H rows long down the column of their left edges"""
        w, _h, pix = dump("find")
        x, out, run = win[0] + BTN_X, [], 0
        for y in range(win[1], win[1] + win[3] + 1):
            k = (y * w + x) * 3
            if y < win[1] + win[3] and not any(pix[k:k + 3]):
                run += 1
                continue
            if run == BTN_H:
                out.append((BTN_X + BTN_W // 2, y - win[1] - BTN_H // 2))
            run = 0
        return out

    def blue(win):
        """pixels of the status line's rows (under Restore...) that are
        blue, not white or black"""
        w, _h, pix = dump("note")
        n, top = 0, win[1] + BTN_RES[1] + BTN_H // 2 + 5
        for y in range(top, top + 8):
            for x in range(win[0] + BTN_X + 4, win[0] + win[2] - 16):
                r, g, b = pix[(y * w + x) * 3:(y * w + x) * 3 + 3]
                n += b > 100 and r < 60 and g < 60
        return n

    def cp_win():
        title = S("cp_ttl") - (geom.KERNEL_SEG << 4)
        wins = q.read(S("wm_wins"), geom.MAX_WIN * geom.WIN_SIZE)
        u = lambda b, i: b[i] | b[i + 1] << 8               # noqa: E731
        for i in range(geom.MAX_WIN):
            b = i * geom.WIN_SIZE
            if u(wins, b + geom.W_FLAGS) & 3 == 3 \
                    and u(wins, b + geom.W_TITLE) == title:
                return (u(wins, b + geom.W_X), u(wins, b + geom.W_Y),
                        u(wins, b + geom.W_W), u(wins, b + geom.W_H))
        return None

    def tops(hide):
        out, y, first = {}, CPW_LT0, True
        for e in LAY:
            if isinstance(e, tuple):
                y += (0 if first else CPW_GG) + CPW_HH + CPW_HG
                first = False
            elif e < 8 and hide & (1 << e):
                continue
            else:
                out[e] = y
                y += CPW_RH
        return out

    def open_backup():
        ui.menu_pick("Apple", "Control Panel")
        os88qemu.acted(q, lambda: cp_win() is not None, secs=20,
                       what="the Control Panel")
        os88qemu.ui_done(q, S, cap=2.0)
        win = cp_win()
        ox, oy = win[0] + 1, win[1] + geom.TITLE_H + 1
        t = tops(q.read(S("cp_hide"), 1)[0])
        click(ox + CPW_LW // 2, oy + t[CP_IBAK] + CPW_RH // 2)
        os88qemu.acted(q, lambda: q.read(S("cp_sel"), 1)[0] == CP_IBAK,
                       secs=10, what="the Backup page")
        return win

    def press(win, at):
        click(win[0] + at[0], win[1] + at[1])

    def to_drive(w, d):
        for _ in range(8):
            blk = int.from_bytes(q.read(S("fdlg_blk"), 2), "little")
            if q.read((geom.KERNEL_SEG << 4) + blk + geom.FS_DRV, 1)[0] == d:
                return
            ui.chooser_button(ui.CH_DRIVE, w)
        raise SystemExit("cpbakwide: the chooser never reached drive %d" % d)

    def pick(name, w):
        def listed():           # the listing's count lands before its names
            try:
                return name in [r[0] for r in ui.listing(w)]
            except Exception:                           # noqa: BLE001
                return False
        os88qemu.acted(q, listed, secs=15, what="%s listed" % name)
        idx, _ = ui.entry(name, w)
        x, y = ui.row_xy(w, idx)
        click(x, y)
        at = (geom.KERNEL_SEG << 4) + ui._word("fdlg_blk") + geom.FS_SEL
        os88qemu.acted(q, lambda: int.from_bytes(q.read(at, 2), "little")
                       == idx, secs=10, what="select " + name)

    print("== the wide Backup page (%s) ==" % ("kern_mega" if MEGA
                                                else "kern_big"))
    # --- 1, 2: the wide page, Back Up -----------------------------------
    win = open_backup()
    check("the list selects Backup (cp_sel %d)" % CP_IBAK,
          q.read(S("cp_sel"), 1)[0] == CP_IBAK)
    check("...on the WIDE face (a 618x408 or 762x520 frame)",
          win[2:] in ((618, 408), (762, 520)), "got %dx%d" % win[2:])
    dump("01-backup-page")
    found = buttons(win)
    check("two buttons on the page", len(found) == 2, repr(found))
    if len(found) != 2:
        raise SystemExit("cpbakwide: FAIL - no buttons to press")
    global BTN_BAK, BTN_RES
    BTN_BAK, BTN_RES = found
    press(win, BTN_BAK)
    w = ui.chooser()
    name = bytes(q.read(S("fdlg_name"), 13)).split(b"\0")[0]
    check("Back Up... opens the Save form on SETTINGS.CFG",
          w.title.startswith("Save") and name == b"SETTINGS.CFG",
          "(%r, %r)" % (w.title, name))
    to_drive(w, 1)
    q.key("Enter")
    ui.chooser_gone()
    t = ui.wait_toast(says="backed up")
    dump("02-backed-up")
    os88qemu.acted(q, lambda: mtype(bimg, "SETTINGS.CFG") is not None,
                   secs=5, what="B:\\SETTINGS.CFG on the host")
    bak = mtype(bimg, "SETTINGS.CFG")
    check("B:\\SETTINGS.CFG is a SYSTEM.CFG",
          bak is not None and bak[:8] == SIG
          and struct.unpack_from("<H", bak, 8)[0] == 3, repr((t, bak and bak[:10])))
    base = blue(win)
    check("the status line is the caption, black on white", base == 0,
          "%d blue" % base)

    # --- 3: a file that is not a backup ---------------------------------
    press(win, BTN_RES)
    w = ui.chooser()
    check("Restore... opens the Open form", w.title.startswith("Open"),
          repr(w.title))
    to_drive(w, 1)
    pick("JUNK.CFG", w)
    q.key("Enter")
    ui.chooser_gone()
    t = ui.wait_toast(says="not a settings")
    check("JUNK.CFG is 'Not a settings backup'", True, t)

    # --- 4: one drive: the backup floppy in A:, held ---------------------
    hold = os.path.join(tmp, "hold.img")
    shutil.copyfile(bimg, hold)
    q.hmp('change floppy0 "%s" raw' % hold)
    gsleep(q, SWAP)
    press(win, BTN_RES)
    w = ui.chooser()
    to_drive(w, 0)
    pick("SETTINGS.CFG", w)
    q.key("Enter")
    ui.chooser_gone()
    t = ui.wait_toast(says="system disk")
    os88qemu.ui_done(q, S, cap=2.0)
    n = blue(win)
    dump("03-held")
    check("no system disk in A:: HELD, 'Insert the system disk'", True, t)
    check("...and the wide status line turns blue (CWV_BAK)", n > 500,
          "%d blue pixels" % n)

    # --- 5: the system disk back: the held copy written, a restart ------
    q.hmp('change floppy0 "%s" raw' % sysimg)
    gsleep(q, SWAP)
    press(win, BTN_RES)
    ok = os88qemu.acted(q, lambda: mtype(sysimg, "SYSTEM.CFG") == bak,
                        secs=30, what="A:\\SYSTEM.CFG = the backup")
    check("Restore... wrote the held backup over A:\\SYSTEM.CFG", ok,
          "toast %r" % (ui.toast(),))
    # the restart: the panel is gone - nothing here closes it, and a restart
    # is the only way it goes - and the new kernel is up (its splash is too
    # quick under QEMU to be caught, and [ticks] is .bss, which survives)
    q._gdt = q._ldt = None
    gone = os88qemu.acted(q, lambda: cp_win() is None, secs=60,
                          what="the restart to take the panel away")
    q._gdt = q._ldt = None
    check("...and the machine restarts to the desktop",
          bool(gone) and bool(os88qemu.kernel_up(q, S)))
    dump("04-restarted")
    q.hmp("quit")
    if fails:
        print("cpbakwide: FAIL (%d): %s" % (len(fails), ", ".join(fails)))
        return 1
    print("cpbakwide: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
