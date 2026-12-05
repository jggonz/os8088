#!/usr/bin/env python3
"""kern_mega on an 8088: real mode, the refusal toast, and a desktop that WORKS.

    make mega && python3 tests/mega8088.py [--build DIR]

kern_mega is a shipped kernel (CLAUDE.md), and on an 8086/8088 it stays in
REAL MODE: mega_enter refuses, the bar says "No PM: 8086-class CPU", and the
rest of the session is the real-mode arm of every site kern_mega shares with
protected mode. Nothing in this tree ran that arm. Every kern_mega row boots
Bochs or 86Box - a 386 and a 286 - so a 286-only opcode in a path real mode
also takes (`push imm`, an immediate shift, `lsl`) assembled, shipped and
hung the machine at boot: on an 8088, 68h is JS and 0Fh is POP CS
(docs/plans/completed/msp3/fix8088.md, kern_mega size pass 3). This row is the
8088 that was missing - MartyPC's VGA XT, which is the one emulator here with
an 8088 in it.

What it drives, each step confirmed off guest state:

  1. a desktop: os88ui's `up` ([desk_rows], [menu_nbar], [spl_live] = 0,
     the tick moving) - and if it never comes, the CS:IP the machine is
     sitting at, named, rather than a bare timeout
  2. [mega_on] = 0 and [ss:mega_pm] = 0 - REAL MODE - and the toast
  3. a PACKAGE: CALC from the apps disk (B:), every callback through
     wm_pkgcall's MEGA_PCALL (D3)
  4. a FILE: A:/README.TXT opens Note Pad, and [np_len] is the whole file
  5. the wide Control Panel: CTRL.DRV and CPWIDE.DRV in (their KGO_PAIR
     hops, D2), the Keyboard page, Spanish picked - KEYBOARD.DRV loaded and
     [klm_layout] = 2 - and Semicolon arriving in the page's sample as CP850
     enie (A4h), which is the keyboard ISR's real-mode path end to end
  6. the Wallpaper page: the gallery LISTS (the packed-file read into a
     granule-normalised claim offset, fix8088's dskw_norm), card 1 picked
     and Applied - WALL.DRV loaded and its tile named
  7. the Control Panel closed: the settings write, and the machine still
     answering (the tick moves)

THE RED ARM (docs/WRITING-TESTS.md 1): D2 put back - `push word KERNEL_SEG`
in b3_kgo, the .boot3 hop every boot driver's call takes - in a private
build, and this row fails at step 1 naming the hang and where it sits.
`--build DIR` points the row at that tree (DIR/mega.img, DIR/megaapps.img,
DIR/megak/).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "unit"))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("OS88_DEFINES", "KERN_MEGA")
import os88build                                              # noqa: E402

MACHINE = "os8088_xt_vga_144"    # the 8088 with a VGA: kern_mega's desktop is
                                 # VGA-first, and a 1.44MB A: carries mega.img
TOAST = "No PM: 8086-class CPU"
ENIE = b"\xa4"                   # CP850 n-tilde: Spanish's Semicolon key
BIOS_SEG = 0xF000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="build",
                    help="the tree holding mega.img, megaapps.img, megak/")
    a = ap.parse_args()
    bdir = a.build
    if bdir == "build":
        img, apps = "build/mega.img", "build/megaapps.img"
        os88build.use_build("build/megak")
    else:                        # a private tree: the red arm's
        img = os.path.join(bdir, "mega.img")
        apps = os.path.join(bdir, "megaapps.img")
        os.environ["OS88_BUILD"] = os.path.join(bdir, "megak")
    import os88geom
    import os88marty as M
    import os88sym
    import os88ui
    import wallui
    from harness import check, done

    eq = os88sym.equates()
    syms = os88sym.syms()
    sect = os88sym.sections()

    def where(cs, ip):
        """Name a CS:IP: the kernel symbol at or below it, or the region."""
        segs = {os88geom.KERNEL_SEG: "KERNEL_SEG"}
        if "COLD_SEG" in eq:
            segs[eq["COLD_SEG"]] = "COLD_SEG"
        if cs in segs:
            want = ".text" if segs[cs] == "KERNEL_SEG" else ".cold"
            best = None
            for n, o in syms.items():
                if sect.get(n) == want and o <= ip and "." not in n \
                        and (best is None or o > best[1]):
                    best = (n, o)
            return "%s, %s+%d" % (segs[cs], best[0], ip - best[1]) if best \
                else segs[cs]
        if cs >= BIOS_SEG:
            return "the BIOS ROM"
        return "OUTSIDE the kernel (no KERNEL_SEG, COLD_SEG or ROM code)"

    def hung(m, step, err):
        """The machine stopped short of STEP: sample where it is, five times
        a guest second apart, and say it in one sentence."""
        seen = []
        try:
            t0 = M._ktick(m)
            for _ in range(5):
                r = m.regs()
                cs, ip = r["cs"], r["ip"]
                seen.append("%04X:%04X (%s)" % (cs, ip, where(cs, ip)))
                M.pace(m, 1.0)
            ticked = M._ktick(m) != t0
        except Exception as e:                       # noqa: BLE001
            seen.append("(could not sample: %s)" % e)
            ticked = None
        sys.stdout.write(
            "FAIL: kern_mega on the 8088 HUNG at %s - CS:IP %s; the kernel's "
            "tick %s. (%s)\n"
            % (step, "; ".join(dict.fromkeys(seen)),
               {True: "still moves", False: "has STOPPED",
                None: "could not be read"}[ticked],
               str(err).splitlines()[0] if str(err) else type(err).__name__))
        sys.exit(1)

    def mod(m, name):
        return int.from_bytes(
            m.read(m.sym("mod_tab") + 4 * eq[name], 2), "little")

    print("  kern_mega on MartyPC's 8088 (%s), %s + %s" % (MACHINE, img, apps))
    with M.launch(img, apps=apps, machine=MACHINE, boot=False) as m:
        m.run()
        ui = os88ui.UI(m)
        try:
            ui.up(limit=120.0)
        except Exception as e:                       # noqa: BLE001
            hung(m, "the boot, before any desktop", e)
        M.no_saver(m)
        b = lambda s: m.read(ui.sym(s), 1)[0]        # noqa: E731

        # 2. real mode, and the bar says why
        check(b("mega_on") == 0, "[mega_on] = 0: kern_mega stayed in REAL "
              "mode on the 8088", got=b("mega_on"), want=0)
        check(b("mega_pm") == 0, "[ss:mega_pm] = 0 too (.cold's flag)",
              got=b("mega_pm"), want=0)
        t, up = ui.toast()
        if TOAST not in (t or ""):
            try:
                t = ui.wait_toast(says=TOAST, limit=20.0)
            except Exception:                        # noqa: BLE001
                pass
        check(TOAST in (t or ""), "the bar says %r" % TOAST, got=t)

        # 3. a package, over wm_pkgcall's MEGA_PCALL
        try:
            w = ui.path("B:/APPS/CALC.O88")
        except Exception as e:                       # noqa: BLE001
            hung(m, "opening CALC.O88 (a package's callbacks)", e)
        check("Calc" in w.title, "CALC opened", got=w.title)

        # 4. a file
        try:
            w = ui.path("A:/README.TXT")
        except Exception as e:                       # noqa: BLE001
            hung(m, "opening A:/README.TXT", e)
        check(w.title == "Note Pad", "README.TXT opened Note Pad",
              got=w.title)
        # ...and READ it: np_len is the file, LF-folded, which a window with
        # a title and an empty note does not have (tests/lzfile.py's check)
        rec = m.read(ui.sym("wm_wins") + w.i * os88geom.WIN_SIZE,
                     os88geom.WIN_SIZE)
        pseg = int.from_bytes(rec[os88geom.W_SEG:os88geom.W_SEG + 2], "little")
        npl = os88sym._parse_map(os.path.join(bdir, "notepad.map"))[0]["np_len"]
        want = os.path.getsize(os.path.join(os.path.dirname(__file__), "..",
                                            "readme.txt"))
        np_len = lambda: int.from_bytes(m.readseg(pseg, npl, 2), "little")  # noqa: E731
        try:
            ui._wait(lambda: np_len() == want, "Note Pad to hold README.TXT",
                     os88ui.T_WINDOW)
        except Exception:                            # noqa: BLE001
            pass
        check(np_len() == want, "Note Pad holds all of README.TXT: a file "
              "read (and unpacked) through the file API",
              got=np_len(), want=want)

        # 5. the wide Control Panel's Keyboard page
        try:
            ui.menu_pick("Apple", "Control Panel")
            cp = ui.wait_window("Control Panel")
            M.ui_done(m)
        except Exception as e:                       # noqa: BLE001
            hung(m, "opening the Control Panel (CTRL.DRV's KGO_PAIR hop)", e)
        check(mod(m, "MOD_CTRL") != 0, "CTRL.DRV is loaded")
        check(mod(m, "MOD_CPW") != 0, "CPWIDE.DRV is loaded: the WIDE panel",
              why="the Keyboard and Wallpaper clicks below are the wide "
                  "panel's geometry")
        tops = wallui._wide_tops(b("cp_hide"))   # the wide list's rows

        def page(rec, what):
            cp = ui.wait_window("Control Panel")
            ui.mo.click(cp.x + 1 + 60,
                        cp.y + os88geom.TITLE_H + 1 + tops[rec] + 10, settle=0)
            try:
                ui._wait(lambda: b("cp_sel") == rec, what, os88ui.T_NAV)
                M.ui_done(m)
            except Exception as e:                   # noqa: BLE001
                hung(m, what, e)

        page(eq["CP_IKEY"], "the Keyboard page")
        HX = eq["CPW_PX"] - eq["CP_DIVX"] - 1
        HY = eq["CPW_HDRH"]
        cp = ui.wait_window("Control Panel")
        ui.mo.click(cp.x + 1 + HX + eq["CP_RX"] + eq["CP_PLX"] + 20,
                    cp.y + os88geom.TITLE_H + 1 + HY + eq["CPQ_R0Y"]
                    + 2 * eq["CPQ_ROWH"] + 6, settle=0)   # Spanish (Spain)

        def layout():
            seg = int.from_bytes(m.read(ui.sym("mod_r_keyboard"), 2), "little")
            return m.readseg(seg, syms["klm_layout"], 1)[0] if seg else None
        try:
            ui._wait(lambda: layout() == 2,
                     "KEYBOARD.DRV loaded with layout 2", os88ui.T_WINDOW)
            M.ui_done(m)
        except Exception as e:                       # noqa: BLE001
            hung(m, "picking Spanish (KEYBOARD.DRV, its kgo hop)", e)
        check(layout() == 2, "Spanish (Spain) is active: [klm_layout] = 2",
              got=layout(), want=2)

        def sample():
            fp = ui.sym("CPFP") + eq["CPE_PAINT"] * 4 + 2
            seg = int.from_bytes(m.read(fp, 2), "little")
            n = m.readseg(seg, syms["cp_key_len"], 1)[0]
            return bytes(m.readseg(seg, syms["cp_key_text"], n)) if n else b""
        before = sample()
        try:
            ui.press("Semicolon", need=True)
            ui._wait(lambda: sample().endswith(ENIE),
                     "the enie in the sample", os88ui.T_NAV)
        except Exception as e:                       # noqa: BLE001
            hung(m, "typing Semicolon into the Keyboard page", e)
        check(sample().endswith(ENIE) and sample() != before,
              "Semicolon reached the sample as CP850 enie: the 8088's "
              "keyboard ISR fed the BIOS ring, and KEYBOARD.DRV translated it",
              got=sample(), want=before + ENIE)

        # 6. the Wallpaper page, a card, Apply
        page(eq["CP_IWAL"], "the Wallpaper page")
        cp = ui.wait_window("Control Panel")
        L = eq["CPW_PX"] + 8
        ui.mo.click(cp.x + 1 + L + 5 + 72 + 34,
                    cp.y + os88geom.TITLE_H + 1 + 68 + 32, settle=0)  # card 1
        M.ui_done(m)
        cw = cp.w - 2
        sty = 375 if cw < 700 else 487
        ui.mo.click(cp.x + 1 + cw - 9 - 83 + 40,
                    cp.y + os88geom.TITLE_H + 1 + sty - 28 + 9, settle=0)
        try:
            ui._wait(lambda: mod(m, "MOD_WALL") != 0, "WALL.DRV to load",
                     os88ui.T_WINDOW)
            M.ui_done(m)
        except Exception as e:                       # noqa: BLE001
            hung(m, "Apply on the Wallpaper page (WALL.DRV)", e)
        ws = mod(m, "MOD_WALL")
        rows = int.from_bytes(m.readseg(ws, syms["wl_ch"], 2), "little") \
            if ws else 0
        name = bytes(m.readseg(ws, syms["wl_name"], 8)).split(b"\0")[0] \
            if ws else b""
        check(ws != 0 and rows > 0 and name,
              "a wallpaper is applied: WALL.DRV holds a tile (the gallery "
              "listed, so the packed .WAL read worked)",
              got=(hex(ws), rows, name))

        # 7. close: the settings write, and the machine answers after it
        try:
            ui.close(ui.wait_window("Control Panel"))
            M.ui_done(m)
        except Exception as e:                       # noqa: BLE001
            hung(m, "closing the Control Panel (the settings write)", e)
        t0 = M._ktick(m)
        M.pace(m, 1.0)
        check(M._ktick(m) != t0, "the tick still moves after the close")
        check(b("mega_on") == 0, "...and the machine is still in real mode",
              got=b("mega_on"), want=0)
    done("mega8088")


if __name__ == "__main__":
    main()
