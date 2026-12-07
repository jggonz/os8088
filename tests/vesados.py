#!/usr/bin/env python3
"""vesados - a DOS program run on the WHOLE MACHINE from the VESA desktop
comes home to it (SPEC.md 120.13, 96.40, 96.49; VIDEO-COMPLETE-PLAN S0, D9).

    make && make vesatest build/DOSHELLO.COM && python3 tests/vesados.py

The full-machine handoff writes the same image a hibernate does (hbm_wrimg)
and was never fenced on a VESA desktop, so nobody knew whether it was safe.
This drives it: DOSHELLO.COM from a DOS window on QEMU's 1024x768x16
desktop - first in the OS (the console's TEXT80 bracket, SPEC.md 96.2, which
comes back through vid_setmode's VESA arm), then Run on the whole machine.

  0. premise: the desktop is VESA, 1024x768;
  1. in the OS: READY on the text page, then home on the VESA desktop with
     the DOS window at DST_RAN;
  2. on the whole machine: READY under kern_dos with MORE memory than the
     in-OS run had (tests/hmadosret.py's proof the trip happened);
  3. home: [vid_kind] 4 at 1024x768, the DOS window back with DST_RAN and
     DOSHELLO's exit code 42, vesa_row loaded and clean, the gfx lock free;
  4. ...BY THE LIVE ROUTE (the BDA mailbox untouched, hmadosret's test), and
     a 1024x768 screendump whose menu bar is painted.
  B. THE REBOOT ROUTE (SPEC.md 96.49: a program that crashes, or a machine
     switched off with one running, comes home by a cold boot and Resume):
     0-2 again, then the power is cut under kern_dos and C: booted -
  5. RESUMED, not refused: [hb_resumes] 1 and no `Hibernation:` toast;
  6. ...on the VESA desktop at 1024x768 with the DOS window back.

The fixture: tests/vesahiber.py's fixed disk (kernel, HIBER.DRV, CTRL.DRV,
VESA.DRV, the vesatest SYSTEM.CFG) booted from C:, and a B: holding DOS.O88
and DOSHELLO.COM. QEMU 9 for the resume stub (SPEC.md 87.5); QEMU by
necessity, as every VESA row (SPEC.md 120.9).

RED, verified (tests/suite.py's row says how). On the tree BEFORE SPEC.md
120.13 arm A PASSES - the live route never compares the pointer's head, so
the trip itself was always safe - and B5 fails: the image's head named
[vid_kind] 4, the boot compares it while still VID_VGA, `Hibernation: other
build`, and the session behind the DOS program is deleted. With the wake's
step 4v answering "refused" whatever the card says, 3 and 6 fail: home on
the VGA, [vid_kind] 0 at 640x480.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import dosmap      # noqa: E402
import os88build   # noqa: E402
import os88geom    # noqa: E402
import os88qemu    # noqa: E402
import os88sym     # noqa: E402
import hmadosret   # noqa: E402
import vesahiber   # noqa: E402
import vidxms      # noqa: E402
import xmcheck     # noqa: E402

S = os88sym.linear
DST_RAN = 2
# the VESA desktop's size: QEMU's 1024x768x16, or under $OS88_MEGA Bochs's
# largest VBE mode, 800x600x16 (docs/BOCHS.md) - kern_mega's arm (fix-mega F4)
W, H = (800, 600) if os88qemu.MEGA else (1024, 768)


def writer(q, port):
    """Guest memory WRITES: QEMU's GDB stub (hmadosret.Gdb), or under
    $OS88_MEGA the Bochs's own (the server's machine: os88megabochs `write`)
    - a linear address either way."""
    if os88qemu.MEGA:
        return q.srv.m
    return hmadosret.Gdb(port)
KDB = 0x4F0
PROG = "DOSHELLO.COM"
u16 = vesahiber.u16


def fixture(tmp):
    hd = vesahiber.hd_image(tmp)
    blank = os.path.join(tmp, "blank.img")
    with open(blank, "wb") as f:
        f.write(bytes(1474560))
    b = os.path.join(tmp, "dos.img")
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", b, "--size",
                    "1440", vesahiber.bpath("kdos/DOS.O88"),
                    vesahiber.bpath(PROG)], check=True, capture_output=True)
    return hd, blank, b


def boot(tmp, fx, port=None):
    hd, blank, b = fx
    extra = ["-drive", "file=%s,format=raw,if=ide,index=0,media=disk" % hd]
    if port:
        extra += ["-gdb", "tcp:127.0.0.1:%d" % port]
    q = vidxms.Q(tmp, blank, b, 16, extra)
    xmcheck.wait_desktop(q.sock, "vesados")
    return q


def premise(q):
    ok = os88qemu.acted(q, lambda: q.read(S("vid_kind"), 1)[0] == 4,
                        secs=60, what="the VESA desktop")
    os88qemu.ui_done(q, S, cap=1.0)
    if not ok or u16(q.read(S("vid_cw"), 2)) != W:
        sys.exit("vesados: the desktop is not VESA %dx%d - the row's "
                 "premise (0)" % (W, H))
    print("   ok    0. the VESA desktop, %dx%d" % (W, H))


def dos_home(q, dm):
    try:
        titles = [w.title for w in os88geom.windows(q, S)]
        p = dosmap.instance(q)
        return ("DOS" in titles and not q.read(S("sch_lock"), 1)[0]
                and q.read(os88qemu.lin(p, dm["dos_state"]), 1)[0] == DST_RAN)
    except Exception:                               # noqa: BLE001
        return False


def to_kern_dos(q, gdb, dm, want, label):
    """Steps 1 and 2: DOSHELLO in the OS, then Run on the whole machine, up
    to READY under kern_dos. Returns (the mailbox before, kb) or None"""
    ui = hmadosret.qui(q)
    win = ui.open_drive("B")
    idx = [n for n, _t in ui.listing(win)].index(PROG)
    # (the two entries fit: no scroll, so the row is the index - os88ui's
    # scroll_to walks on MartyPC's cycle counter)
    ui.mo.dblclick(*ui.row_xy(win, idx))

    def shown():
        t = hmadosret.text_page(q) if q.read(0x449, 1)[0] in (2, 3, 7) else ""
        if "READY" in t:
            return t
        try:
            return hmadosret.console(q, dm)
        except RuntimeError:                        # no DOS window yet
            return ""
    if not os88qemu.acted(q, lambda: "READY" in shown(), secs=60,
                          what="the in-OS run's READY"):
        sys.exit("vesados: the in-OS run never printed READY: %r"
                 % shown().strip()[-160:])
    kb_in = hmadosret.topmem(shown())
    xmcheck.qmp(q.sock, "sendkey x")
    back = os88qemu.acted(q, lambda: q.read(S("vid_kind"), 1)[0] == 4
                          and dos_home(q, dm), secs=30,
                          what="the in-OS run's end")
    want(back, "%s1. in the OS: READY, then home on the VESA desktop with "
         "DST_RAN (%d KB)" % (label, kb_in))
    if not back:
        return None
    if os88qemu.MEGA:
        # ON kern_mega EVERY LAUNCH IS THE WHOLE MACHINE (SPEC.md 96.40.9):
        # the run above was kern_dos with the OS PARKED above 1MB, and it
        # came home through mega_dwake - there is no second, larger run to
        # ask for (the Memory page's radio is one line there), and no
        # image on a disk for a power cut to resume. The park's own record
        # is the proof the trip happened: the KB it held
        ikb = u16(q.read(S("mega_dikb"), 2))
        want(ikb > 0, "%s2. ...and that run WAS the whole machine: kern_dos "
             "with %d KB of the OS parked above 1MB ([mega_dikb])"
             % (label, ikb))
        return "mega" if ikb else None
    os88qemu.ui_done(q, S, cap=1.0)
    pseg = dosmap.instance(q)
    gdb.write(os88qemu.lin(pseg, dm["dos_exit"]), bytes([0]))
    gdb.write(os88qemu.lin(pseg, dm["dos_state"]), bytes([0]))
    gdb.write(os88qemu.lin(pseg, dm["dos_keepc"]), bytes([1, 0]))
    mb0 = q.read(KDB, 8)
    ui.mo.click(*dosmap.centre(q, pseg, dm, "dos_rrect"))

    def under_kd():
        if q.read(0x449, 1)[0] not in (2, 3, 7):
            return False
        t = hmadosret.text_page(q)
        return "READY" in t and hmadosret.topmem(t) > kb_in
    kd = os88qemu.acted(q, under_kd, secs=180, what="the run under kern_dos")
    want(kd, "%s2. on the whole machine: READY under kern_dos with %d KB "
         "against the OS's %d" % (label, hmadosret.topmem(
             hmadosret.text_page(q)), kb_in))
    return (mb0, kb_in) if kd else None


def vesa_back(q, tmp, want, what):
    kind = q.read(S("vid_kind"), 1)[0]
    cw = u16(q.read(S("vid_cw"), 2))
    r = vesahiber.row(q)
    w, h, white = vesahiber.glass(q, os.path.join(tmp, "d.ppm"))
    ok = (kind == 4 and cw == W and r["seg"] and r["err"] == 0
          and (w, h) == (W, H) and white > 0.5)
    want(ok, "%s: [vid_kind] %d at %d wide, vesa_row %04X err %d; the glass "
         "%dx%d, menu bar %d%% white" % (what, kind, cw, r["seg"], r["err"],
                                         w, h, white * 100))


def main():
    os.chdir(ROOT)
    for n in vesahiber.NEED + ("kdos/DOS.O88", PROG):
        if not os.path.exists(vesahiber.bpath(n)):
            sys.exit("vesados: no %s - run `make`, `make vesatest` and "
                     "`make build/%s`" % (vesahiber.bpath(n), PROG))
    if not os88qemu.MEGA and not os88build.qemu9():
        sys.exit("vesados: needs QEMU 9 (tools/setup-qemu9.sh): QEMU 8 "
                 "aborts in the resume stub (SPEC.md 87.5)")
    fails = []

    def want(cond, what):
        print("   %s  %s" % ("ok  " if cond else "FAIL", what), flush=True)
        if not cond:
            fails.append(what)

    dm = dosmap.package()
    print("A: the whole machine from the VESA desktop, home by the live route")
    with tempfile.TemporaryDirectory(dir=os88build.at("build")) as tmp:
        fx = fixture(tmp)
        port = hmadosret.free_port()
        q = boot(tmp, fx, port)
        try:
            premise(q)
            got = to_kern_dos(q, writer(q, port), dm, want, "A")
            if got == "mega":                       # (the trip was A1's)
                p = dosmap.instance(q)
                code = q.read(os88qemu.lin(p, dm["dos_exit"]), 1)[0]
                want(code == 42, "A3. home with the DOS window back and "
                     "DOSHELLO's exit code %d" % code)
                vesa_back(q, tmp, want, "A3. ...on the VESA desktop")
                got = None
            if got:
                mb0, _kb = got
                xmcheck.qmp(q.sock, "sendkey x")    # exit with 42
                back = os88qemu.acted(q, lambda: dos_home(q, dm), secs=240,
                                      what="the session to come back")
                if back:
                    os88qemu.ui_done(q, S, cap=1.0)
                p = dosmap.instance(q) if back else 0
                code = q.read(os88qemu.lin(p, dm["dos_exit"]), 1)[0] if p else -1
                want(back and code == 42, "A3. home with the DOS window back "
                     "and DOSHELLO's exit code %d" % code)
                vesa_back(q, tmp, want, "A3. ...on the VESA desktop")
                mb1 = q.read(KDB, 8)
                want(mb1 == mb0, "A4. ...by the LIVE route: the mailbox %s, "
                     "was %s" % (mb1.hex(), mb0.hex()))
        finally:
            q.close()

    if os88qemu.MEGA:
        print("B: not on kern_mega - the park is in memory above 1MB, not "
              "an image on a disk (SPEC.md 96.40.9)")
        if fails:
            sys.exit("vesados: %d failed" % len(fails))
        print("vesados: ok")
        return
    print("B: the power cut under kern_dos, home by a cold boot and Resume")
    with tempfile.TemporaryDirectory(dir=os88build.at("build")) as tmp:
        fx = fixture(tmp)
        port = hmadosret.free_port()
        q = boot(tmp, fx, port)
        try:
            premise(q)
            got = to_kern_dos(q, writer(q, port), dm, want, "B")
        finally:
            q.close()                               # the power cut
        if got:
            q = boot(tmp, fx)
            try:
                ok = os88qemu.acted(
                    q, lambda: u16(q.read(S("hb_resumes"), 2)) == 1,
                    secs=120, what="[hb_resumes] to reach 1")
                if ok:
                    os88qemu.ui_done(q, S, cap=2.0)
                toast = hmadosret.qui(q).toast()[0]
                want(ok and "Hibernation" not in toast,
                     "B5. C: booted and RESUMED the session: [hb_resumes] %d, "
                     "toast %r" % (u16(q.read(S("hb_resumes"), 2)), toast))
                if ok:
                    titles = [w.title for w in os88geom.windows(q, S)]
                    want("DOS" in titles, "B6. the DOS window is back: %s"
                         % titles)
                    vesa_back(q, tmp, want, "B6. ...on the VESA desktop")
            finally:
                q.close()

    if fails:
        sys.exit("vesados: %d failed" % len(fails))
    print("vesados: ok")


if __name__ == "__main__":
    main()
