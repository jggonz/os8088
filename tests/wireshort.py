#!/usr/bin/env python3
"""THE SHORTCUT QUESTION (SPEC.md 92.17), end to end on a hard disk.

    make wireshorttest && python3 tests/wireshort.py [--shots DIR]
                                                     [--video cga|herc]

After an Add to Disk puts a PROGRAM on a HARD DISK, The Wire asks `Do you want
a shortcut on your desktop?`, and Yes is OSAPI_DESK_ITEM's link (SPEC.md
26.9.6). The question is in the package's cold module, read into its bss at
the first wake. This machine BOOTS ITS HARD DISK (`make test TESTHD=`,
tests/brkeep.py's shape): build/wireshort.img carries the system,
thewiretest's SYSTEM.CFG and WIRE.CFG, and THEWIRE.O88 in SYSTEM/, where the
desktop zone launches it from. B: is this run's copy of thewiredata.img. The
host serves a three-record catalog on 8092 (tests/thewire.py's server): HELLO,
a program; VIDS, a WK_MEDIA archive with no program in it (a video, 92.16.9's
shape); and RACK, a WK_MEDIA PLAIN record - a program filed as media, which
is what MIDIRack and WaveRack are on the live site.

  1  THE MODULE IS IN: [wr_ovlok] = 1 once the catalog has arrived, and the
     catalog arriving at all is the module's WIRE.CFG walk naming 10.0.2.2.
  2  A FLOPPY DOES NOT ASK: HELLO added to B: - the chain ends, no window
     opens in the next two guest seconds and the question's record
     ([wr_screc]) was never composed.
  3  A VIDEO DOES NOT ASK: VIDS added to C: (a hard disk), the same -
     refused for having no program in it.
  4  A PROGRAM ON A HARD DISK ASKS: HELLO added to C: - the alert opens,
     Enter answers Yes (its default button, SPEC.md 75.3) and the alert goes.
  5  THE LINK: a desktop row of kind 1 on C:'s volume whose path is the
     HELLO.O88 the chooser saved, captioned `Hello`, and only ONE such row -
     and still one after the same program is installed AGAIN and Yes is
     answered again (the remove-then-add, 92.17).
  5c A MEDIA PROGRAM ASKS, AND NO IS NO: RACK added to C: asks too - its kind
     is WK_MEDIA and its file an .O88 - and Esc leaves the desktop with the
     links it had and none naming RACK.O88.
  6  AFTER A RESET: SYSTEM.CFG on C:, read on the host by a FAT reader that is
     not the guest's, carries the row; the machine is reset (QMP
     `system_reset`), boots C: again, and the row is back on the desktop out
     of that file - in the cell the reflow gave it, on the glass.
  7  ...AND IT OPENS: a double-click on that cell opens HELLO.

BREAK IT ON PURPOSE (docs/WRITING-TESTS.md 1): make wr_scask's `jz wr_scq` a
`jmp wr_scq` and 2 fails (a floppy asks); drop the `call OSAPI_DESK_ITEM` add
out of wr_scans and 5 fails (no row); drop the remove before it and 5's
second half fails (two rows); take the WAH_PROGRAM test out of wr_scq
and 3 fails; refuse WK_MEDIA records in wr_scq and 5c fails. QEMU by name: MartyPC has no NIC.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)
import dispcp                                              # noqa: E402
import os88build                                           # noqa: E402
import os88fixture                                         # noqa: E402
import os88geom                                            # noqa: E402
import os88qemu                                            # noqa: E402
import os88wire                                            # noqa: E402
import thewire as TW                                       # noqa: E402

S = TW.S
u16 = TW.u16
WS_DONE, WS_FAIL = TW.WS_DONE, TW.WS_FAIL
VOL_B, VOL_C = 1, 2                     # volume indexes: A:, B:, then C:
DESK_SC0 = 9                            # the first link zone (tests/deskitem.py)
SC_REC = 128                            # a link row (kernel/desksc.inc)
SC_MAX = 15                             # kernel/desk.inc's SC_MAX
HD = "build/wireshort.img"
HERCSEG = 0xB800                        # tests/win16sol.py's: outside the
                                        # heap, the VGA's own text page
DATA = "build/thewiredata.img"
DI_SIZE = 128                           # OSAPI_DI_SIZE: [wr_screc]
FIXTURE = {
    "date": "20261208",
    "entries": [
        {"stem": "HELLO", "title": "Hello", "kind": 0, "tier": 0,
         "files": ["hello.o88"],
         "description": "The smallest os8088 package."},
        {"stem": "VIDS", "title": "A video", "kind": "media", "tier": 0,
         "archive": {"file": "VIDS.WPK"},
         "description": "A clip, which is not a program."},
        {"stem": "RACK", "title": "A rack", "kind": "media", "tier": 0,
         "files": ["rack.o88"],
         "description": "A program filed as media, as MIDIRack is."},
    ],
}
HELLO_ROW, VIDS_ROW, RACK_ROW = 0, 1, 2

fails = []


def say(*a):
    print("wireshort:", *a, flush=True)


def no(msg):
    fails.append(msg)
    say("FAIL: " + msg)


def cstr(b):
    return bytes(b).split(b"\0")[0].decode("latin-1")


def fat_file(img, name83):
    """A ROOT file of the hard disk's first partition, read on the host
    (tests/ftpkeep.py's reader): the guest is not asked what it wrote."""
    d = open(img, "rb").read()
    lba0 = struct.unpack_from("<I", d, 446 + 8)[0]
    b = d[lba0 * 512:]
    bps, spc, rsv, nfat, nroot = struct.unpack_from("<HBHBH", b, 11)
    fatsz = struct.unpack_from("<H", b, 22)[0]
    rootoff = (rsv + nfat * fatsz) * bps
    dataoff = rootoff + nroot * 32
    fat = b[rsv * bps:(rsv + fatsz) * bps]
    for i in range(nroot):
        e = b[rootoff + i * 32:rootoff + i * 32 + 32]
        if e[0] == 0:
            break
        if e[0] == 0xE5 or e[11] & 0x08 or e[:11] != name83:
            continue
        clus = struct.unpack_from("<H", e, 26)[0]
        size = struct.unpack_from("<I", e, 28)[0]
        out = bytearray()
        while 2 <= clus < 0xFFF8 and len(out) < size:
            o = dataoff + (clus - 2) * spc * bps
            out += b[o:o + spc * bps]
            clus = struct.unpack_from("<H", fat, clus * 2)[0]
        return bytes(out[:size])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", metavar="DIR", default=None)
    ap.add_argument("--video", choices=("vga", "cga", "herc"), default="vga",
                    help="a private VIDEO= kernel tree (tools/os88build.py) "
                         "for the screenshots of the other adapters; "
                         "Hercules is QEMU's forced renderer at HERCSEG, "
                         "read back by tools/hercshot.py")
    a = ap.parse_args()
    if a.video == "vga":
        os88fixture.need(HD, DATA, "build/hello.o88")
        hd = os88qemu.scratch(HD, "wireshort.img")
        dat = os88qemu.scratch(DATA, "wsdata.img")
    else:
        knobs = (("VIDEO=herc", "HERCSEG=0x%X" % HERCSEG)
                 if a.video == "herc" else ("VIDEO=cga",))
        t = os88build.tree(*knobs, targets=(
            "wireshort.img", "thewiredata.img", "hello.o88")).apply()
        hd = os88qemu.scratch(t.img("wireshort.img"), "wireshort.img")
        dat = os88qemu.scratch(t.img("thewiredata.img"), "wsdata.img")
    blank = os.path.join(os88qemu.RUNDIR, "wsblank.img")
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", blank,
                    "--size", "1440"], check=True, capture_output=True)
    off = TW.bss_offsets()
    for k in ("wr_screc", "wr_ovlok"):
        if k not in off:
            sys.exit("wireshort: %s is not in thewire.asm's bss block" % k)
    img = u16(open(os88build.at("build/thewire.bin"), "rb").read(10), 8)

    # --- the catalog ---------------------------------------------------------
    tmp = tempfile.mkdtemp()
    pkgdir = os.path.join(tmp, "pkg")
    os.makedirs(pkgdir)
    hello = open(os88build.at("build/hello.o88"), "rb").read()
    open(os.path.join(pkgdir, "hello.o88"), "wb").write(hello)
    open(os.path.join(pkgdir, "rack.o88"), "wb").write(hello)
    vsrc = os.path.join(tmp, "vids")
    os.makedirs(os.path.join(vsrc, "CGA"))
    open(os.path.join(vsrc, "CGA", "00-VIDS.TXT"), "wb").write(
        b"CGA DEMO VIDEOS\r\n")
    open(os.path.join(vsrc, "CGA", "01-CLIP.V88"), "wb").write(
        bytes(range(256)) * 16)
    vwpk = os88wire.archive(vsrc, home="VIDEOS")
    open(os.path.join(pkgdir, "VIDS.WPK"), "wb").write(vwpk)
    cat = os88wire.pack(json.loads(json.dumps(FIXTURE)), pkgdir,
                        os.path.join(tmp, "nopic"))
    srv = TW.Server({"/wire/catalog.bin": bytes(cat),
                     "/wire/pkg/HELLO.O88": hello,
                     "/wire/pkg/RACK.O88": hello,
                     "/wire/pkg/VIDS.WPK": vwpk})
    srv.start()

    inst = os88qemu.make_test("ETHER=1", "TESTIMG=" + blank,
                              "TESTAPPS=" + dat, "TESTHD=" + hd)
    TW.SOCK = inst.sock
    m = TW.Qemu(inst.sock)
    mo = TW.Mouse()

    def shot(tag):
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
            out = os.path.join(a.shots, tag + ".png")
            if a.video == "herc":
                subprocess.run(["python3", "tools/hercshot.py", inst.sock,
                                "0x%X" % (HERCSEG << 4), out], check=True)
            else:
                subprocess.run(["python3", "tools/shot.py", inst.sock, out],
                               check=True)

    def zones():
        """The link rows the desktop holds: (cell, row bytes) for each."""
        seg = u16(m.read(S("sc_seg"), 2))
        if not seg:
            return []
        n = min(m.read(S("sc_nrows"), 1)[0], SC_MAX)
        z = m.read(S("desk_zslot") + DESK_SC0, SC_MAX)
        rows = m.read(os88qemu.lin(seg), SC_REC * SC_MAX)
        return [(z[i], rows[i * SC_REC:(i + 1) * SC_REC]) for i in range(n)
                if rows[i * SC_REC] != 0xFF and rows[i * SC_REC + 2] == 1]

    def launch():
        os88qemu.acted(m, lambda: u16(m.read(S("desk_svc_seg"), 2)) != 0,
                       secs=40, what="[desk_svc_seg]", poll=0.5)
        wins = dispcp.win_list(m, S)
        zx, zy = dispcp.drive_xy(m, S, TW.svc_ordinal(m))
        mo.dblclick(zx, zy)
        os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(wins),
                       secs=15, what="the Wire's window", poll=0.25)
        w2 = dispcp.win_list(m, S)
        if len(w2) <= len(wins):
            shot("00-zone")
            sys.exit("wireshort: the Wire zone opened no window")
        return w2[-1]

    try:
        ww = launch()

        def wseg():
            return u16(m.read(S("wm_wins") + ww * dispcp.WIN_SIZE
                              + TW.W_SEG, 2))

        def b(name, n=1):
            return m.readseg(wseg(), img + off[name], n)

        def w(name):
            return u16(b(name, 2))

        # --- 1: the module, and the catalog its WIRE.CFG walk named ---------
        os88qemu.acted(m, lambda: (w("wr_n") and b("wr_job")[0] == 0
                                   and b("wr_state")[0] in (WS_DONE, WS_FAIL))
                       or b("wr_state")[0] == WS_FAIL,
                       secs=40, what="the catalog", poll=0.5)
        say("wr_ovlok = %d, wr_n = %d, wr_state = %d"
            % (b("wr_ovlok")[0], w("wr_n"), b("wr_state")[0]))
        shot("01-catalog")
        if b("wr_ovlok")[0] != 1:
            no("[wr_ovlok] is %d: the cold module was not read into the bss "
               "at the first wake" % b("wr_ovlok")[0])
        if w("wr_n") != len(FIXTURE["entries"]):
            m.quit()
            sys.exit("wireshort: wr_n = %d - the catalog never arrived, so "
                     "WIRE.CFG (the module's walk) did not name this server"
                     % w("wr_n"))
        ox, oy = w("wr_ox"), w("wr_oy")     # the content's origin, as
                                            # wr_geom banked it

        def rect(name):
            return [u16(m.readseg(wseg(), img + off[name] + i * 2, 2))
                    for i in range(4)]

        def press(name):
            r = rect(name)
            mo.click((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)

        def settled():
            return os88qemu.acted(
                m, lambda: (b("wr_state")[0] in (0, WS_DONE, WS_FAIL)
                            and b("wr_job")[0] == 0),
                secs=40, what="no transfer in flight", poll=0.5)

        def pick(row):
            mo.click(ox + 40, oy + 19 + row * 16 + 8)
            os88qemu.acted(m, lambda: w("wr_sel") == row, secs=4,
                           what="[wr_sel] = %d" % row, poll=0.1)
            os88qemu.ui_done(m, S, cap=1.0)
            settled()

        def chooser_slot():
            ptr = u16(m.read(S("fdlg_win"), 2))
            if ptr in (0, 0xFFFF):
                return None
            return (ptr + (os88geom.KERNEL_SEG << 4) - S("wm_wins")) \
                // dispcp.WIN_SIZE

        def chooser_drv():
            blk = u16(m.read(S("fdlg_blk"), 2))
            return m.read((os88geom.KERNEL_SEG << 4) + blk
                          + os88geom.FS_DRV, 1)[0]

        def chooser_btn(slot, k):
            x, y, wd = dispcp.win_rect(m, S, slot)[:3]
            cx, cy = x + 1, y + TW.TITLE_H + 1
            rgt = cx + (wd - 2 - os88geom.FM_CHCOLW) - 1
            return (rgt + 5 + os88geom.FM_BTN_W // 2,
                    cy + 2 + 20 * k + os88geom.FM_BTN_H // 2)

        def add_to(tag, vol):
            """Add to Disk..., walk the Save chooser to `vol`, Save, and wait
            for the chain to end. Answers the window count BEFORE Add to
            Disk was pressed: a small file's chain can end and put up its
            question before a count taken after the chooser closes, which
            then never sees a window open (and the unanswered alert blocks
            the next Add)."""
            settled()
            n0 = len(dispcp.win_list(m, S))
            press("wr_rb")
            if os88qemu.acted(m, lambda: chooser_slot() is not None,
                              secs=10, what="the Save chooser", poll=0.25):
                os88qemu.ui_done(m, S, cap=1.0)
            slot = chooser_slot()
            if slot is None:
                no("%s: Add to Disk... put up no Save chooser" % tag)
                return None
            for _ in range(dispcp.DVOL_MAX):
                was = chooser_drv()
                if was == vol:
                    break
                mo.click(*chooser_btn(slot, TW.CH_DRIVE))
                if os88qemu.acted(m, lambda: chooser_drv() != was, secs=6,
                                  what="the chooser's FS_DRV", poll=0.2):
                    os88qemu.ui_done(m, S, cap=0.5)
            if chooser_drv() != vol:
                no("%s: the Save chooser would not walk to volume %d"
                   % (tag, vol))
                return None
            shot(tag + "-save")
            nasked = len(srv.asked)
            mo.click(*chooser_btn(slot, TW.CH_SAVE))
            os88qemu.acted(m, lambda: chooser_slot() is None
                           and u16(m.read(S("fdlg_win"), 2)) == 0,
                           secs=10, what="the Save chooser closing",
                           poll=0.25)
            os88qemu.acted(m, lambda: len(srv.asked) > nasked
                           or b("wr_job")[0] != 0, secs=2.0,
                           what="the Add chain to start", poll=0.1)
            os88qemu.acted(m, lambda: b("wr_job")[0] == 0
                           and b("wr_state")[0] in (WS_DONE, WS_FAIL),
                           secs=120, what="the Add chain", poll=0.5)
            say("%s: wr_state = %d after the chain" % (tag, b("wr_state")[0]))
            if b("wr_state")[0] == WS_FAIL:
                no("%s: the Add chain failed" % tag)
            return n0

        def asks(n0, secs=2.0):
            """Did a window open after the chain? Waited for on the guest's
            clock - a question is put up by the chain's last wake, so two
            seconds is far past it."""
            return os88qemu.acted(
                m, lambda: len(dispcp.win_list(m, S)) > n0, secs=secs,
                what="a question", poll=0.2)

        # --- 2: a floppy does not ask ---------------------------------------
        pick(HELLO_ROW)
        n0 = add_to("02-floppy", VOL_B)
        if n0 is not None:
            if asks(n0):
                shot("02-floppy-asked")
                no("an install to B:, a FLOPPY, put up a window - the "
                   "shortcut question is a hard disk's alone")
            if any(b("wr_screc", DI_SIZE)):
                no("[wr_screc] was composed for an install to a floppy")
            shot("02-floppy-done")

        # --- 3: a video does not ask ----------------------------------------
        pick(VIDS_ROW)
        n0 = add_to("03-video", VOL_C)
        if n0 is not None:
            if asks(n0):
                shot("03-video-asked")
                no("an install of a WK_MEDIA record to C: asked - a video "
                   "is not a program")
            if any(b("wr_screc", DI_SIZE)):
                no("[wr_screc] was composed for a WK_MEDIA record")

        # --- 4: a program on a hard disk asks -------------------------------
        before = len(zones())
        pick(HELLO_ROW)
        n0 = add_to("04-hdd", VOL_C)
        if n0 is None or not asks(n0, secs=6.0):
            shot("04-hdd-noask")
            no("an install of HELLO to C:, a HARD DISK, asked nothing")
        else:
            os88qemu.ui_done(m, S, cap=1.0)
            shot("04-question")
            r = b("wr_screc", DI_SIZE)
            say("the question's record: vol %d, kind %d, path %r, caption %r"
                % (r[0], r[2], cstr(r[4:49]), cstr(r[49:62])))
            m.key("ret")                    # Yes, the default button
            os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) == n0,
                           secs=6, what="the question to go", poll=0.2)
            if len(dispcp.win_list(m, S)) != n0:
                no("Enter did not answer the question")

        # --- 5: the link ----------------------------------------------------
        def hello_rows():
            return [(c, r) for c, r in zones()
                    if cstr(r[4:49]).upper().endswith("HELLO.O88")]
        os88qemu.acted(m, lambda: len(hello_rows()) > 0, secs=30,
                       what="the HELLO link", poll=0.5)
        hr = hello_rows()
        for c, r in hr:
            say("link: cell %d, vol %d, path %r, caption %r"
                % (c, r[0], cstr(r[4:49]), cstr(r[49:62])))
        if len(hr) != 1:
            no("%d desktop links name HELLO.O88 after Yes, and there must be "
               "exactly one" % len(hr))
        else:
            c, r = hr[0]
            if r[0] != VOL_C:
                no("the link names volume %d and HELLO went to C: (%d)"
                   % (r[0], VOL_C))
            if cstr(r[49:62]) != "Hello":
                no("the link's caption is %r and the record's title is "
                   "'Hello'" % cstr(r[49:62]))
            if c == 0xFF:
                no("the link has no cell on the desktop")
        if len(zones()) != before + 1:
            no("the desktop had %d links and has %d after one Yes"
               % (before, len(zones())))
        os88qemu.ui_done(m, S, cap=1.0)
        shot("05-shortcut")

        # --- 5b: installed AGAIN, Yes again: still ONE link -----------------
        # The chooser opens where it was left, so this is the same file, and
        # the Save asks no overwrite question (SPEC.md 38): the remove-then-add
        # in wr_scans is what keeps the desktop from growing a second icon
        n0 = add_to("05b-again", VOL_C)
        if n0 is None or not asks(n0, secs=6.0):
            no("installing HELLO to C: a second time asked nothing")
        else:
            m.key("ret")
            os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) == n0,
                           secs=6, what="the question to go", poll=0.2)
            os88qemu.pace(m, 2.0)            # ...and CTRL.DRV's two saves
            hr = hello_rows()
            say("after a second Yes: %d HELLO link(s)" % len(hr))
            if len(hr) != 1:
                no("a program installed twice with Yes twice has %d links"
                   % len(hr))
            if len(zones()) != before + 1:
                no("the desktop has %d links after the second Yes and had %d "
                   "before the first" % (len(zones()), before))

        # --- 5c: a program filed as MEDIA asks too, and Esc is No ----------
        def rack_rows():
            return [r for _, r in zones()
                    if cstr(r[4:49]).upper().endswith("RACK.O88")]
        links = len(zones())
        pick(RACK_ROW)
        n0 = add_to("05c-media", VOL_C)
        if n0 is None or not asks(n0, secs=6.0):
            shot("05c-media-noask")
            no("RACK, a WK_MEDIA PLAIN record - a program - added to C: "
               "asked nothing")
        else:
            m.key("esc")
            os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) == n0,
                           secs=6, what="the question to go", poll=0.2)
            if len(dispcp.win_list(m, S)) != n0:
                no("Esc did not dismiss the question")
            os88qemu.pace(m, 2.0)
            say("05c: %d links after Esc (%d before), %d naming RACK.O88"
                % (len(zones()), links, len(rack_rows())))
            if len(zones()) != links or rack_rows():
                no("Esc to the question changed the desktop: %d links, "
                   "%d before, %d naming RACK.O88"
                   % (len(zones()), links, len(rack_rows())))

        # --- 6: SYSTEM.CFG, then a reset ------------------------------------
        os88qemu.pace(m, 1.0)
        cfg = fat_file(hd, b"SYSTEM  CFG") or b""
        if not (cfg[-4:-2] == b"SC" and b"HELLO.O88" in cfg):
            no("SYSTEM.CFG on C: (%d bytes) carries no link to HELLO.O88"
               % len(cfg))
        else:
            say("SYSTEM.CFG on C: carries the link (%d bytes)" % len(cfg))
        m.hmp("system_reset")
        os88qemu.pace(m, 3.0)
        os88qemu.acted(m, lambda: u16(m.read(S("desk_svc_seg"), 2)) != 0,
                       secs=60, what="the desktop after the reset", poll=0.5)
        os88qemu.acted(m, lambda: len(hello_rows()) > 0, secs=30,
                       what="the HELLO link after the reset", poll=0.5)
        hr = hello_rows()
        if len(hr) != 1 or hr[0][0] == 0xFF:
            no("after the reset the desktop holds %d HELLO links (cells %r)"
               % (len(hr), [c for c, _ in hr]))
        else:
            say("after the reset: the link is in cell %d" % hr[0][0])
        os88qemu.ui_done(m, S, cap=2.0)
        shot("06-after-reset")

        # --- 7: ...and it opens what it names --------------------------------
        if len(hr) == 1 and hr[0][0] != 0xFF:
            rows = u16(m.read(S("desk_rows"), 2))
            col, r = divmod(hr[0][0], rows)
            x = (u16(m.read(S("vid_desk_zx"), 2)) - col * os88geom.DESK_PX
                 + os88geom.DESK_CW // 2)
            y = 32 + r * u16(m.read(S("desk_zstep"), 2)) \
                + u16(m.read(S("desk_zh1"), 2)) // 2
            wins = dispcp.win_list(m, S)
            mo.dblclick(x, y)
            os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(wins),
                           secs=20, what="HELLO's window", poll=0.25)
            w2 = dispcp.win_list(m, S)
            t = TW.win_title(m, w2[-1]) if len(w2) > len(wins) else None
            say("the link opened %r" % t)
            if t is None:
                no("a double-click on the link opened no window")
            elif "Hello" not in t:
                no("the link opened %r and not HELLO" % t)
            os88qemu.ui_done(m, S, cap=1.0)
            shot("07-opened")
    finally:
        m.quit()

    if fails:
        say("FAIL (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    say("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
