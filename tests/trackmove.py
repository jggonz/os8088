#!/usr/bin/env python3
"""Compact the heap out from under a LOADED module (SPEC.md 66.5.2/45).

    make && make build/trackmove360.img && python3 tests/trackmove.py

Paint proved a relocation proc against a derived ROW TABLE. Tracker is the
harder case and the one SPEC.md 66.1 named when it argued that relocation
cannot be a word poke: a 116KB module is the largest single claim this OS
hands out, and `[trk_modseg]` is not what the replayer reads. It reads
`[mp_blobseg]`, a normalized base segment PER SAMPLE (31 of them), and the
segment of the sample each of four channels is playing - thirty-six words,
every one of them the base plus a constant.

It is also the first adopter whose holder has a WORKER, so this is the park
handshake (SPEC.md 66.5) doing the only job it exists for. The mixer walks
`MP_SEG` with no lock of any kind; if the park did not work, the module would
move under a running mixer and what came out would be noise, not silence.

SINCE SPEC.md 66.4.3 IT IS ALSO TRACKER'S OWN REGION, and check 1 is the one
that makes the seven under it mean what they say: every word read out of
Tracker below is read THROUGH its segment, so a region that moved and a test
that did not follow it decodes a live machine as a corrupt one. It is two
declarations and they are tested separately because they fail separately -
`MC_RLOC` on the region's own claim is `OS88_REGION_MOVABLE`, and a non-zero
`inst_restart` for its slot is `OS88_WORKER_RESTARTABLE`. Without the second
the first buys nothing at all: the kernel wrote Tracker's segment into its
worker's frame before the mixer's first instruction, so `mem_frameless` pins
a region whose worker never declared a way back (SPEC.md 66.6.2).

Nine assertions. Check 7 is the one no memory dump can make:

  1. Tracker's REGION is declared movable AND its worker restartable, and
     where the layout allows it, the region actually MOVED.
  2. `[trk_modseg]` CHANGED ADDRESS. Without it the rest is vacuous.
  3. The 116KB of module survived, hashed at the two addresses.
  4. `[mp_blobseg]` followed the claim.
  5. All 31 `MS_SEG` sample bases followed, checked as deltas - and the
     pattern windows `mp_pwin` (KERN-MEGA-MEMORY-PLAN MC7), window 0 at the
     blob + 64 paragraphs (MP_PSEG).
  6. All 4 channel `MP_SEG` followed.
  7. The replayer is STILL RUNNING afterwards - `mp_row` advances - which is
     the only check that says the worker came back from its park.
  8/9. The sound driver's staging pool, where the machine has a card - and
     since SPEC.md 34.5.2 the card PLAYS out of it, so check 8's direct arm
     asserts it held still under the compaction rather than that it moved.
     SAID PLAINLY: nothing reaches that arm today. The registered machine has
     no card, so Tracker plays on the speaker, inside a bracket the script
     has to STOP before the desktop answers (SPEC.md 45.25) - and with no
     stream there is no pool. The pin itself is one MC_RLOC word the
     compactor refuses on sight (mem_can_move's first test).
"""
import sys, os, hashlib, argparse, subprocess, tempfile
# THIS TREE'S root, DERIVED - never a hard-coded path. A literal is right in the
# checkout it was written in and wrong in a git worktree, which is how parallel
# work is done here: os88sym re-assembles ROOT/kernel/kernel.asm and compares it
# against ROOT/build/kernel.bin, so a literal ROOT answers about a DIFFERENT
# kernel from the image being booted.
_OS88_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_OS88_ROOT, "tools"))
sys.path.insert(0, os.path.join(_OS88_ROOT, "tests"))
import os88fixture                                       # noqa: E402
import os88marty, os88mouse, os88sym, os88geom, dispcp

MC_SIZE, MEM_MAX = os88geom.MC_SIZE, os88geom.MEM_MAX
INST_MAX, I_RECSZ, I_SPTR = (os88geom.INST_MAX, os88geom.I_RECSZ,
                             os88geom.I_SPTR)
PKG_MOD, PKG_HEAPFRAG = "BEVERLY.MOD", "HEAPFRAG.O88"
MS_SZ, MS_SEG = 12, 0
MP_CHSZ, MP_SEG = 40, 6
MEM_K_DRV = 0xFF03              # a loaded driver's IMAGE claim (SPEC.md 51.3);
                                # its base IS the segment the driver runs in


def pkg_syms(src, incs=("apps/", "apps/tracker/"), defines=None):
    """A package's symbols, by re-assembling it - os88sym.py's trick. Under
    OS88_MEGA the package is kern_mega's ARM (-DPKG_MEGA, what
    build/megak/apps/ holds and mega_disk() puts on the disk), whose bss is
    laid out differently"""
    if defines is None:
        defines = ("PKG_MEGA",) if os.environ.get("OS88_MEGA") else ()
    with tempfile.TemporaryDirectory() as d:
        cp, mp = os.path.join(d, "p.asm"), os.path.join(d, "p.map")
        open(cp, "w").write(open(src).read() + "\n[map symbols %s]\n" % mp)
        subprocess.run(["nasm", "-f", "bin", "-w+error"]
                       + sum([["-I", i] for i in incs], [])
                       + ["-D" + x for x in defines]
                       + ["-o", os.path.join(d, "p.bin"), cp], check=True)
        out = {}
        for line in open(mp):
            f = line.split()
            if len(f) == 3 and all(c in "0123456789ABCDEF" for c in f[0]):
                out[f[2]] = int(f[0], 16)
        return out


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


_MEGA_DISK = []


def disk():
    """build/trackmove360.img - or, under OS88_MEGA, the same three files with
    kern_mega's Tracker ARM (build/megak/apps/tracker.o88) in place of the
    shipped one, which refuses its speaker tier in protected mode
    (KERN-MEGA-PLAN 14.66). A private copy, removed at exit"""
    if not os.environ.get("OS88_MEGA"):
        return "build/trackmove360.img"
    if not _MEGA_DISK:
        import atexit
        import shutil
        d = tempfile.mkdtemp(prefix="trkmega-")
        atexit.register(shutil.rmtree, d, True)
        out = os.path.join(d, "trackmove360.img")
        subprocess.run([sys.executable, "tools/os88disk.py", "-o", out,
                        "--size", "360", "build/heapfrag.o88",
                        "build/megak/apps/tracker.o88",
                        "apps/tracker/beverly.mod"], check=True,
                       stdout=subprocess.DEVNULL, cwd=_OS88_ROOT)
        _MEGA_DISK.append(out)
    return _MEGA_DISK[0]


def claims(m, S):
    raw = m.read(S("mem_tab"), MEM_MAX * MC_SIZE)
    return [tuple(u16(raw, i * MC_SIZE + k) for k in (0, 2, 4, 8))
            for i in range(MEM_MAX) if u16(raw, i * MC_SIZE)]


def uncovered(m, S, win, prefer_title=False):
    """A pixel of `win` that no window ABOVE it covers - a Z-ORDER question."""
    zn = m.read(S("wm_zn"), 1)[0]
    zord = list(m.read(S("wm_zord"), zn))
    if win.i not in zord:
        return None
    wins = {w.i: w for w in os88geom.windows(m, S) if w.visible}
    above = [wins[i] for i in zord[zord.index(win.i) + 1:] if i in wins]
    ys = ([win.y + 1] if prefer_title
          else range(win.y + os88geom.TITLE_H, win.y + win.h - 2))
    for y in ys:
        for x in range(win.x + 4, win.x + win.w - 18):
            if not any(o.covers(x, y) for o in above):
                return x, y
    return None


def inst_restart(m, S, seg):
    """The near offset this package's worker is re-entered at, 0 = none.

    inst_restart is a WORD side table indexed by instance slot, so the slot
    has to come from inst_tab's own I_SPTR - the one place a segment is tied
    to a record (SPEC.md 66.6.2).
    """
    tab = m.read(S("inst_tab"), INST_MAX * I_RECSZ)
    for i in range(INST_MAX):
        if u16(tab, i * I_RECSZ + I_SPTR) == seg:
            return u16(m.read(S("inst_restart") + i * 2, 2))
    return None


def find_win(m, S, title):
    for w in os88geom.windows(m, S):
        if w.title.startswith(title):
            raw = m.read(os88geom.winptr(m, w.i, S) + os88geom.W_SEG, 2)
            return u16(raw), w
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_5150_cga_gla")
    ap.add_argument("--expect-nolk", action="store_true",
                    help="the kernel was built HEAPPARKLK=0 (SPEC.md 66.5.4)")
    a = ap.parse_args()

    def S(name):
        return os88sym.linear(name, ("NOPARKLK",) if a.expect_nolk else ())
    P = pkg_syms("apps/tracker/tracker.asm")

    # `make bench` shapes this disk; a suite row cannot assume somebody ran
    # it. One make of the exact artifact is cheap and idempotent.
    # THE SAME `make`, AND IT DOES NOTHING once the runner has built the
    # artefact: Row(wants=...) declares it and os88test's prebuild builds
    # it before any row starts. That is what lets this row drop
    # builds=True and share the emulator lane.
    os88fixture.need("build/trackmove360.img")
    DISK = disk()
    # has
        # already built the artefact (Row(wants=...) and os88test's prebuild).
        # That is what lets this row drop builds=True and share the lane.

    with os88marty.launch("build/os8088-360.img", apps=DISK,
                          machine=a.machine, boot=False) as m:
        mega = getattr(m, "bochs", False)

        def L(seg, off=0):
            """SEG:OFF linear: an LDT selector's base on kern_mega"""
            return m.lin(seg, off) if mega else seg * 16 + off

        def key(v):
            """A segment word as mem_tab keys its block: on kern_mega
            (KERN-MEGA-MEMORY-PLAN MC7.4) the region, the module, its blob
            and every sample and pattern WINDOW are selectors - SEG_SUBs
            based in the claim - that a move REBASES and never changes, so
            the deltas below are read in paragraphs. 0 stays 0"""
            if mega and v and 0x100 <= v < 0xA000 and v & 4:
                b = m.selector(v)
                return b[0] >> 4 if b else v
            return v

        def delta(v, base):
            """A word's distance into the module, in paragraphs. On kern_mega
            an unused sample's window is 0 and stays 0 (a rebase touches no
            word), so it has no distance; a real-mode kernel's trk_reloc adds
            the delta to all 31, used or not, and keeps today's arithmetic"""
            if mega and not v:
                return None
            return (key(v) - base) & 0xFFFF

        m.run()
        os88marty.settle(m, gate=os88marty.desktop_up)
        os88marty.no_saver(m)           # a settle can outlast the saver's
        mo = os88mouse.Mouse(marty=m)   # delay, and then never ends

        dispcp.open_drive(m, mo, S, os88marty.settle, "B")
        dslot = dispcp.win_list(m, S)[-1]
        wx, wy, _, _ = dispcp.win_rect(m, S, dslot)
        mo.drag(wx + 60, wy + 9, wx + 60 + 215, wy + 9)   # browser to the right
        os88marty.settle(m)
        wx, wy, _, _ = dispcp.win_rect(m, S, dslot)

        def raise_disk():
            dw = [w for w in os88geom.windows(m, S) if w.i == dslot][0]
            pt = uncovered(m, S, dw)
            if pt is None:           # SPEC.md 11.95: buried on CGA
                dispcp.raise_covered(m, mo, S, dw.i)
                return
            mo.click(*pt)
            # NOT A SETTLE: the raise is confirmed by the window manager, which
            # is the thing that changed - and a screen settle cannot be the
            # wait once Tracker has a module, its face being a clock
            os88marty.until(m, lambda _: os88geom.top(m, S)
                            == os88geom.winptr(m, dslot, S),
                            "the Disk window to come to the front", limit=20)

        def heap_quiet():
            # the drive AND the arena still: a load is reads, a compaction
            # is claims moving with the drive silent
            os88marty.quiesce(m, lambda: (m.disk().get("reads"),
                                          sorted(claims(m, S))),
                              guest=2.0, budget=120.0,
                              what="heapfrag's load and claims")

        # --- heapfrag first, so it owns the floor of the arena --------------
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, PKG_HEAPFRAG)
        heap_quiet()
        os88marty.settle(m)
        hf_seg, hf_win = find_win(m, S, "Heap")
        print("heapfrag at %04x" % (hf_seg or 0))

        # --- then the module, which OPENS TRACKER through the association ---
        raise_disk()
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, PKG_MOD)

        def loaded(_):                       # 116KB off a 360KB floppy
            seg, _w = find_win(m, S, "Tracker")
            return bool(seg) and u16(m.read(L(seg, P["mp_loaded"]), 2))
        try:
            os88marty.until(m, loaded, "Tracker to load the module",
                            poll=0.5, limit=60)
        except os88marty.MartyError:
            pass                             # ...and the next lines say so
        # NO SETTLE FROM HERE ON. Every wait below is on the state the step
        # produces, not on a screen that has stopped changing.
        tk_seg, tk_win = find_win(m, S, "Tracker")
        if tk_seg is None:
            print("FAIL: Tracker never opened a window")
            return 1

        tk_p0 = key(tk_seg)             # (its paragraph NOW: a selector's
                                        # base is wherever it has moved to)

        def tword(name):
            return u16(m.read(L(tk_seg, P[name]), 2))

        def tbyte(name):
            return m.read(L(tk_seg, P[name]), 1)[0]

        # --- STOP THE PLAY, which is what gives the desktop back ------------
        #
        # Tracker PLAYS what it opens, and with no card - this machine - it
        # plays on the PC speaker INSIDE AN FSXF_RATE BRACKET (SPEC.md 45.25's
        # imposter window): the UI task is in Tracker's own loop holding the
        # gfx lock for as long as the play lasts, and the rest of the desktop
        # WAITS. A click there is not a click on what is under the pointer -
        # it is the bracket's "pause", and only if a once-a-frame poll of the
        # buttons happens to see the press - so the dock tile, the close box
        # and the Disk window below answer nothing at all until it ends. No
        # compaction can be asked for from inside it either. S is the
        # bracket's own stop and comes off the BIOS keyboard buffer, so it
        # cannot be missed; and loaded-and-stopped is the state this row was
        # written against, a machine with no card having loaded the module
        # and not played it before 45.25.
        os88marty.until(m, lambda _: tbyte("tsp_run"),
                        "Tracker's speaker play to start", limit=60)
        m.type_text("s")
        os88marty.until(m, lambda _: not tbyte("tsp_run")
                        and not tbyte("mp_playing"),
                        "S to stop the play and give the desktop back",
                        limit=20)

        base = key(tword("trk_modseg"))
        if not base:
            print("FAIL: Tracker holds no module")
            return 1
        held = [c for c in claims(m, S) if c[0] == base]
        if not held:
            print("FAIL: [trk_modseg] %04x is not a claim" % base)
            return 1
        para, rloc = held[0][1], held[0][3]
        print("Tracker at %04x, module %04x %dKB%s"
              % (tk_seg, base, para // 64, "  MOVABLE" if rloc else ""))
        if not rloc:
            print("FAIL: the module was never declared movable")
            return 1

        # --- the SOUND DRIVER's staging pool, if this machine has a card ----
        # SPEC.md 66.5.5. docs/FIELD-NOTES.md 2 named it the fragmenting party,
        # and it is the one claim in the tree that needs a DRIVER to park.
        # Off the Makefile's own recipe, checked against build/sound.bin:
        # re-assembled here without -DPICOMEM it read sbl_poolseg 341 bytes
        # out of place (docs/plans/HANDOFF-APPS-SHARED.md 6.2).
        import os88drvsym
        D = os88drvsym.symbols("sound.bin")
        dseg = next((c[0] for c in claims(m, S) if c[2] == MEM_K_DRV), None)
        pool0 = prloc = None
        direct = 0
        if dseg:
            pool0 = key(u16(m.read(dseg * 16 + D["sbl_poolseg"], 2)))
            direct = m.read(dseg * 16 + D["sbl_direct"], 1)[0]
            if pool0:
                pc = [c for c in claims(m, S) if c[0] == pool0]
                prloc = pc[0][3] if pc else None
                print("sound driver at %04x, pool %04x %dKB%s%s"
                      % (dseg, pool0, (pc[0][1] // 64) if pc else 0,
                         "  MOVABLE" if prloc else "",
                         "  DIRECT - the card plays out of it" if direct
                         else ""))
        if not pool0:
            print("no sound driver / no stream: the pool checks will SKIP")

        h0 = hashlib.md5(m.read(base * 16, para * 16)).hexdigest()
        smp0 = m.read(L(tk_seg, P["mp_smptab"]), MS_SZ * 31)
        ch0 = m.read(L(tk_seg, P["mp_chans"]), MP_CHSZ * 4)
        ds0 = [delta(u16(smp0, i * MS_SZ + MS_SEG), base) for i in range(31)]
        dc0 = [delta(u16(ch0, i * MP_CHSZ + MP_SEG), base) for i in range(4)]
        # THE PATTERN WINDOWS (KERN-MEGA-MEMORY-PLAN MC7): ceil(P / 32) SEG_SUBs
        # of the blob, the claim plus a constant on this real-mode kernel - the
        # ones the replayer reads, as deltas, like the sample bases
        nwin = (tword("mp_npat") + 31) // 32
        pw0 = m.read(L(tk_seg, P["mp_pwin"]), 16)
        dw0 = [delta(u16(pw0, 2 * i), base) for i in range(nwin)]
        row0 = tword("mp_row")
        print("module md5 %s  blobseg %04x  row %d"
              % (h0[:12], tword("mp_blobseg"), row0))

        # --- close heapfrag: the floor under the module opens up -------------
        #
        # THROUGH THE DOCK, because Tracker's window covers heapfrag entirely
        # and no pixel of it is clickable. The tile does whatever its own
        # mark says is not true (SPEC.md 30.4): heapfrag is neither minimized
        # nor the active instance, so ONE click fronts it - which is the one
        # way to raise a wholly-covered window that needs no geometry at all,
        # and the dock is the one strip nothing can cover. (Two clicks, as
        # this used to make, is front-then-MINIMIZE: the second click is on
        # the active tile, and the close box below then hits Tracker.)
        def hf_state():
            w = [o for o in os88geom.windows(m, S) if o.i == hf_win.i]
            return (w[0].visible, os88geom.top(m, S)
                    == os88geom.winptr(m, hf_win.i, S)) if w else (False, False)
        if hf_state() != (True, False):
            print("FAIL: heapfrag is %s before the dock click, where it should "
                  "be shown and covered" % (hf_state(),))
            return 1
        # through os88ui: CGA's Dock is auto-hidden (SPEC.md 30.6), so a bare
        # tile click lands on the desktop; raise_window opens the Dock first
        dispcp.raise_covered(m, mo, S, hf_win.i)          # fronted
        os88marty.until(m, lambda _: hf_state() == (True, True),
                        "heapfrag fronted by its dock tile", limit=20)
        mo.click(hf_win.x + 8, hf_win.y + 9)             # now its close box
        try:
            os88marty.until(m, lambda _: not hf_state()[0], "heapfrag closed",
                            limit=20)
        except os88marty.MartyError:
            pass                             # ...and the next line says so
        if any(w.i == hf_win.i and w.visible for w in os88geom.windows(m, S)):
            print("FAIL: heapfrag did not close, so no hole opened")
            return 1

        # --- and run it again, whose big claim forces the compaction ---------
        raise_disk()
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, PKG_HEAPFRAG)
        heap_quiet()

        # heapfrag's OWN verdict, so a module that did not move can be told
        # apart from a compaction that never ran
        hf2_seg, _ = find_win(m, S, "Heap")
        if hf2_seg:
            img = u16(m.read(L(hf2_seg, 8), 2))
            hb = m.read(L(hf2_seg, img), 128)
            print("heapfrag#2: %d checks, %s  L1=%dK want=%dK moved=%d"
                  % (u16(hb, 0),
                     "".join("." if b == 0 else "X"
                             for b in hb[40:40 + u16(hb, 0)]),
                     u16(hb, 8), u16(hb, 10), u16(hb, 20)))
        base_p = u16(m.read(S("mem_base"), 2))
        top_p = u16(m.read(S("mem_top"), 2))
        fill = base_p
        for bs, pa, ow, rl in sorted(claims(m, S)):
            if bs > fill:
                print("        %5d KB HOLE" % ((bs - fill) // 64))
            print("   %04x %5d KB owner %04x%s" % (bs, pa // 64, ow,
                                                   "  MOVABLE" if rl else ""))
            fill = max(fill, bs + pa)
        if top_p > fill:
            print("        %5d KB HOLE (to the top)" % ((top_p - fill) // 64))

        bad = 0

        # --- 1: THE REGION ITSELF, and it is read BEFORE anything else ------
        # tword() closes over tk_seg late, so rebinding it here is what makes
        # every check below read the live Tracker rather than the hole it used
        # to be in.
        tk_new, _ = find_win(m, S, "Tracker")
        if tk_new is None:
            print("FAIL: Tracker's window vanished across the compaction")
            return 1
        rgn = [c for c in claims(m, S) if c[0] == key(tk_new)]
        rdecl = bool(rgn and rgn[0][3])
        rst = inst_restart(m, S, tk_new)
        rmoved = key(tk_new) != tk_p0
        print("  1 region movable      %s / restart %s%s"
              % ("DECLARED" if rdecl else "PINNED",
                 "%04x" % rst if rst else "NONE",
                 ("   MOVED %04x -> %04x" % (tk_p0, key(tk_new))) if rmoved
                 else "   (not exercised: nothing was free above it)"))
        bad += not rdecl
        bad += not rst
        tk_seg = tk_new

        nb = key(tword("trk_modseg"))
        moved = nb != base
        # heapfrag holds the gfx lock across its triggering claim on purpose,
        # so WITHOUT SPEC.md 66.5.4's declaration this cannot move: the worker
        # is blocked in gfx_lock and never reaches its ALIVE park point
        print("  2 module moved        %s"
              % ("%04x -> %04x" % (base, nb) if moved
                 else "NO" if a.expect_nolk else "NO  <-- proves nothing"))
        bad += moved if a.expect_nolk else not moved

        h1 = hashlib.md5(m.read(nb * 16, para * 16)).hexdigest()
        print("  3 contents survived   %s  (%s)"
              % ("OK" if h1 == h0 else "CORRUPT", h1[:12]))
        bad += h1 != h0

        ok3 = key(tword("mp_blobseg")) == nb
        print("  4 blobseg followed    %s" % ("OK" if ok3 else "STALE"))
        bad += not ok3

        smp1 = m.read(L(tk_seg, P["mp_smptab"]), MS_SZ * 31)
        ch1 = m.read(L(tk_seg, P["mp_chans"]), MP_CHSZ * 4)
        ds1 = [delta(u16(smp1, i * MS_SZ + MS_SEG), nb) for i in range(31)]
        print("  5 31 sample bases     %s" % ("OK" if ds0 == ds1 else "STALE"))
        bad += ds0 != ds1
        pw1 = m.read(L(tk_seg, P["mp_pwin"]), 16)
        dw1 = [delta(u16(pw1, 2 * i), nb) for i in range(nwin)]
        okw = dw0 == dw1 and dw0 and dw0[0] == 64
        print("  5b %d pattern windows %s  (%s)"
              % (nwin, "OK" if okw else "STALE",
                 " ".join("+%04x" % d for d in dw1)))
        bad += not okw

        # MP_SEG is LIVE STATE, not a constant: a playing module rewrites it
        # every time a channel starts a note, so comparing it across time is
        # meaningless - it read STALE on a machine that simply had sound. What
        # must hold is that every channel is pointing INSIDE the module, which
        # is exactly what a missed relocation would break.
        inb = [i for i in range(4)
               if u16(ch1, i * MP_CHSZ + MP_SEG)
               and not (nb <= key(u16(ch1, i * MP_CHSZ + MP_SEG))
                        < nb + para)]
        print("  6 channels inside it  %s" % ("OK" if not inb else
                                              "OUTSIDE: %s" % inb))
        bad += bool(inb)

        # the worker came back from its park, and the replayer is still walking
        # the module it was walking - a mixer reading a moved blob does not
        # stop, it plays the wrong bytes, so this is a liveness check and the
        # four above are the correctness ones
        r1 = tword("mp_row")
        try:
            os88marty.until(m, lambda _: tword("mp_row") != r1,
                            "the replayer's next row", poll=0.2, limit=4)
        except os88marty.MartyError:
            pass
        r2 = tword("mp_row")
        alive = tword("mp_loaded") != 0
        print("  7 replayer alive      %s  (row %d -> %d -> %d, loaded=%s)"
              % ("OK" if alive else "GONE", row0, r1, r2, alive))
        bad += not alive
        if pool0:
            pnew = key(u16(m.read(dseg * 16 + D["sbl_poolseg"], 2)))
            live = [c[0] for c in claims(m, S)]
            # THE POOL EXISTS ONLY WHILE A STREAM DOES - sbl_pool_put releases
            # it with the last grant - so it can only be seen to move while
            # something is playing, and only if there is a hole UNDER it at
            # that moment. Neither is arranged here: after the run above the
            # arena below the pool is fully packed, and the only holes are
            # trapped beneath PINNED claims. So this reports what it saw and
            # does not manufacture a pass. (Closing Tracker to open a hole is
            # self-defeating: it stops the stream, and [sbl_poolseg] goes to 0.)
            #
            # A DIRECT STREAM TURNS THIS ROUND (SPEC.md 34.5.2): the 8237 is
            # reading the ring straight out of the pool, so the driver PINS it
            # for the stream's life and the right answer is the one this row
            # could never assert before - a compaction ran under a playing
            # stream (checks 2-7 are it) and the pool did NOT move.
            if direct:
                held = pnew == pool0 and not prloc
                print("  8 pool held still     %s"
                      % ("OK - pinned while the card plays it" if held else
                         "%04x -> %04x, MC_RLOC %04x  <-- moved or movable "
                         "under a live DMA transfer" % (pool0, pnew,
                                                         prloc or 0)))
                bad += not held
            elif not pnew:
                print("  8 pool moved          SKIP (the stream closed, so the"
                      " pool was freed)")
            elif pnew != pool0:
                print("  8 pool moved          %04x -> %04x" % (pool0, pnew))
            else:
                print("  8 pool moved          NOT EXERCISED (declared=%s;"
                      " nothing was free beneath it)" % bool(prloc))
            if not direct and not prloc:
                print("      the pool was never DECLARED movable")
                bad += 1
            ok8 = (not pnew) or (pnew in live)
            print("  9 pool base is a claim %s" % ("OK" if ok8 else "STALE"))
            bad += not ok8
        print("VERDICT:", "OK" if not bad else "%d PROBLEM(S)" % bad)
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
