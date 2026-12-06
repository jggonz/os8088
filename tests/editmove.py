#!/usr/bin/env python3
"""Compact the heap out from under a live app that is holding a big claim
(SPEC.md 66.5.7 / 66.5.8 / 66.5.9).

    make && make build/editmove360.img
    python3 tests/editmove.py --app notepad     # 66.5.7, two claims one proc
    python3 tests/editmove.py --app fractal     # 66.5.7, one word
    python3 tests/editmove.py --app artful      # 66.5.7, two claims one proc
    make build/mppmove360.img
    python3 tests/editmove.py --app modplug     # 66.5.8, 36 words
    make build/zmove360.img                     # needs `inform`
    python3 tests/editmove.py --app frotz       # 66.5.9, and a live PC

tests/paintmove.py proves the hardest relocation proc in the tree - 110 row
segments and a delta. These three prove the OTHER end of the range, and the
thing worth proving about them is not the arithmetic (one or two words each)
but that the claim MOVES AT ALL: every one is behind a worker, and a worker
that has not parked pins everything its instance owns.

So `claim moved` is the load-bearing check and this script says so rather than
passing: NO means the run measured nothing.

WHAT THE A/B FOUND (SPEC.md 66.5.7.2) is why --nolk is not an inverted
assertion. All three were written on 66.5.3's premise - a drawing worker sits
in the gfx lock exactly when a compaction wants it, so without
OSAPI_MEM_PARKSAFE the claims never move - and with HEAPPARKLK=0 they move
anyway. Their workers SLEEP, so they reach OSAPI_TASK_ALIVE inside INST_PARKW
on their own; Tracker's, which feeds a ring under the lock, does not. The
declarations are kept as a widening and the reasoning was corrected.
--expect-nomove (HEAPPARK=0, no park at all) is the build where they really
cannot move, and that one IS asserted.

The sequence is paintmove.py's, for its reason. Claims are first fit from the
BOTTOM, so an app launched into an empty arena sits on the floor with no hole
under it and compaction correctly leaves it alone. heapfrag goes first, the
app lands above it, heapfrag dies to open the floor, and heapfrag again forces
the compaction.

TWO CLAIMS, ONE PROC is the other thing under test here (66.5.7): Note Pad and
ArtfulType declare the same proc for a document and an undo arena, and the
kernel picks between them by the base in BX. A proc that fixed the wrong word
would leave one of the two stale, so both are checked by address AND by
content.
"""
import sys, os, re, hashlib, argparse, subprocess, tempfile
# THIS TREE'S root, DERIVED - never a hard-coded path. A literal is right in the
# checkout it was written in and wrong in a git worktree, which is how parallel
# work is done here: os88sym re-assembles ROOT/kernel/kernel.asm and compares it
# against ROOT/build/kernel.bin, so a literal ROOT answers about a DIFFERENT
# kernel from the image being booted.
_OS88_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_OS88_ROOT, "tools"))
sys.path.insert(0, os.path.join(_OS88_ROOT, "tests"))
import os88fixture                                       # noqa: E402
import os88marty, os88mouse, os88sym, os88geom, os88ui, dispcp

MC_SIZE, MEM_MAX = os88geom.MC_SIZE, os88geom.MEM_MAX

# WHAT TO DOUBLE-CLICK, BY NAME. It was a row INDEX per app and a comment
# saying the listing is sorted (SPEC.md 19.4) - which is true and is exactly
# why an index rots: any file added to one of these disks renumbers every
# entry after it, and a stale index launches whatever sorted into that slot
# with no diagnostic anywhere. dispcp.open_named asks the guest.
PKG = {"artful": "ARTFUL.O88", "fractal": "FRACTAL.O88",
       "heapfrag": "HEAPFRAG.O88", "notepad": "NOTEPAD.O88"}
PKG_MPP = {"heapfrag": "HEAPFRAG.O88", "modplug": "MODPLUG.O88"}
# ...and for Frotz the app's file is THE STORY: it owns .Z5 (SPEC.md 54), so
# one double-click opens the app AND loads the file. Opening FROTZ.O88 itself
# gives a running app that holds no claim at all, which reads as "declared
# nothing movable" and is really "there is no story in it".
PKG_Z   = {"frotz": "ZOPS.Z5", "heapfrag": "HEAPFRAG.O88"}

APPS = {
    # title prefix, source, includes, and the base words the proc must fix
    # ("extra" are more words the steps below read, and are not checked).
    "notepad": dict(title="Note Pad", src="apps/notepad/notepad.asm",
                    incs=("apps/",), words=["np_dseg", "np_useg"],
                    extra=["np_len", "np_uopen"]),
    "fractal": dict(title="Fractal", src="apps/fractal/fractal.asm",
                    incs=("apps/",), words=["fr_cseg"], extra=["fr_pass"]),
    "artful":  dict(title="ArtfulType", src="apps/artful/artful.asm",
                    incs=("apps/", "apps/artful/"),
                    words=["at_dseg", "at_aseg"]),
    "modplug": dict(title="ModPlug", src="apps/modplug/modplug.asm",
                    incs=("apps/", "apps/modplug/"),
                    words=["mpp_modseg"],
                    img="build/mppmove360.img", rows=PKG_MPP),
    # ...and the window is titled after the STORY, not the app: Frotz calls
    # OSAPI_WM_TITLE when one is loaded (SPEC.md 11.92), so matching "Frotz"
    # finds nothing on exactly the runs that worked
    "frotz":   dict(title="ZOPS", src="apps/frotz/frotz.asm",
                    incs=("apps/", "apps/frotz/"),
                    words=["zf_sseg", "zf_stkseg", "zw_sbseg",
                           "zi_savseg", "zi_scrseg"],
                    extra=["zf_pcseg", "zf_sdelta", "zi_undoseg",
                           "zf_err", "zf_dead", "zx_badop"],
                    img="build/zmove360.img", rows=PKG_Z),
}


def pkg_syms(src, incs, probes=()):
    """A package's symbols, by re-assembling it - paintmove.py's trick.

    These offsets are `equ os88_image_end + N` behind macros, so they are
    neither greppable nor stable against an edit, and a wrong one reads a
    plausible word out of the middle of another variable - which reports the
    kernel as broken.

    `probes` is for Frotz, whose bss is `%define zf_x (os88_image_end + N)`
    rather than a label - a %define is a MACRO and nasm's map cannot see one,
    so each wanted name is pinned into the map with an equ that expands it.
    """
    extra = "".join("__p_%s equ %s\n" % (n, n) for n in probes)
    with tempfile.TemporaryDirectory() as d:
        cp, mp = os.path.join(d, "p.asm"), os.path.join(d, "p.map")
        open(cp, "w").write(open(src).read() + "\n" + extra
                            + "\n[map symbols %s]\n" % mp)
        subprocess.run(["nasm", "-f", "bin", "-w+error"]
                       + sum([["-I", i] for i in incs], [])
                       + ["-o", os.path.join(d, "p.bin"), cp], check=True)
        out = {}
        for line in open(mp):
            f = line.split()
            if len(f) == 3 and all(c in "0123456789ABCDEF" for c in f[0]):
                nm = f[2]
                out[nm[4:] if nm.startswith("__p_") else nm] = int(f[0], 16)
        return out


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


def claims(m, S):
    raw = m.read(S("mem_tab"), MEM_MAX * MC_SIZE)
    return [tuple(u16(raw, i * MC_SIZE + k) for k in (0, 2, 4, 8))
            for i in range(MEM_MAX) if u16(raw, i * MC_SIZE)]


def mine(cl, seg):
    return sorted([c for c in cl if c[2] == seg], key=lambda c: -c[1])


def uncovered(m, S, win, prefer_title=False):
    """A pixel of `win` that no window ABOVE it covers, or None.

    "Covers" is a Z-ORDER question and not a geometry one - the Disk window
    overlaps everything it launches and spends most of a session BELOW them.
    """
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


def pkg_seg(m, S, title):
    for w in os88geom.windows(m, S):
        if w.title.startswith(title):
            raw = m.read(os88geom.winptr(m, w.i, S) + os88geom.W_SEG, 2)
            return u16(raw), w
    return None, None


# how many checks heapfrag's suite records ([hf_n] once it has run them all),
# read from its source so there is no second copy of the number to go stale
with open(os.path.join(_OS88_ROOT, "tests", "heapfrag", "heapfrag.asm")) as _f:
    HF_ROWS = int(re.search(r"^HF_ROWS\s+equ\s+(\d+)", _f.read(),
                            re.M).group(1))

KBUF = 0x41A                        # 0040:001A/001C - the BIOS ring's head, tail


def ui_idle(m, S):
    """The input is out of both queues (the BIOS keyboard ring and the
    kernel's event ring) and nobody holds the gfx lock, which ui_task takes
    around every handler it dispatches."""
    kb = m.read(KBUF, 4)
    return (kb[0:2] == kb[2:4] and m.read(S("evq_count"), 1)[0] == 0
            and m.read(S("gfx_lock_flag"), 1)[0] == 0)


def until_ok(m, cond, what, limit=30):
    """`until`, reported rather than raised: a step that never gets there
    leaves the checks after it to say what was wrong."""
    try:
        os88marty.until(m, lambda _: cond(), what, poll=0.1, limit=limit)
        return True
    except os88marty.MartyError as e:
        print("  (%s)" % str(e).split(". ")[0])
        return False


def disk_quiet(m, what):
    os88marty.quiesce(m, lambda: m.disk().get("reads"), guest=1.0, what=what)


def _lin(m, seg, off=0):
    """SEG:OFF linear: an LDT selector's base on kern_mega (docs/BOCHS.md)"""
    return m.lin(seg, off) if getattr(m, "bochs", False) else seg * 16 + off


def _key(m, v):
    """A claim word as mem_tab keys its block: on kern_mega (KERN-MEGA-
    MEMORY-PLAN MC7.4) a selector a move rebases and never changes, so "it
    moved" is asked of the paragraph under it. Anything else is itself"""
    if getattr(m, "bochs", False) and v and 0x100 <= v < 0xA000 and v & 4:
        b = m.selector(v)
        return b[0] >> 4 if b else v
    return v


def heapmap(m, S):
    """The whole claim map, holes and all - so a claim that did not move can
    be told apart from a compaction that never ran."""
    base_p = u16(m.read(S("mem_base"), 2))
    top_p = u16(m.read(S("mem_top"), 2))
    fill = base_p
    for bs, pa, ow, rl in sorted(claims(m, S)):
        if bs > fill:
            print("        %5d KB HOLE" % ((bs - fill) // 64))
        print("   %04x %5d KB owner %04x%s"
              % (bs, pa // 64, ow, "  MOVABLE" if rl else ""))
        fill = max(fill, bs + pa)
    if top_p > fill:
        print("        %5d KB HOLE (to the top)" % ((top_p - fill) // 64))


def heapfrag_ran(m, S):
    """heapfrag's suite has recorded every check: [hf_n] (bss +0) reaches
    HF_ROWS. It publishes no other "done", and the suite IS the claim that
    forces the compaction, so this is the wait for the thing under test."""
    def done():
        try:
            sg, _ = pkg_seg(m, S, "Heap")
            if not sg:
                return False
            img = u16(m.read(_lin(m, sg, 8), 2))
            return u16(m.read(_lin(m, sg, img), 2)) >= HF_ROWS
        except Exception:
            return False
    until_ok(m, done, "heapfrag's suite to finish")


def park(mo, m):
    """Put the POINTER somewhere neither capture is looking.

    The arrow is drawn into the framebuffer, so it is part of any picture
    compared - and the two captures below are taken after different gestures,
    so it is somewhere different in each. tests/sheetmove.py failed on exactly
    that and the difference was six pixels wide. Bottom-left of the desktop is
    clear of every window these rows open.
    """
    mo.to(5, 195)
    os88marty.settle(m)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, choices=sorted(APPS))
    ap.add_argument("--machine", default="os8088_5150_cga_gla")
    ap.add_argument("--expect-nomove", action="store_true",
                    help="the A/B: built with HEAPPARK=0, so no worker parks "
                         "at all and NOTHING these three own may move")
    ap.add_argument("--nolk", action="store_true",
                    help="symbols for a HEAPPARKLK=0 build. NOT an inverted "
                         "assertion: SPEC.md 66.5.7.2 measured these three "
                         "moving with the gfx-lock park removed, because "
                         "their workers sleep and reach ALIVE anyway")
    a = ap.parse_args()
    cfg = APPS[a.app]

    def S(name):
        d = []
        if a.nolk:
            d.append("NOPARKLK")
        if a.expect_nomove:
            d.append("NOPARK")
        return os88sym.linear(name, tuple(d))

    rows = cfg.get("rows", PKG)
    # The docstring's `make build/editmove360.img`, run rather than assumed -
    # a registered row cannot depend on a human having read it.
    img = cfg.get("img", "build/editmove360.img")
    # THE SAME `make`, AND IT DOES NOTHING once the runner has built the
    # artefact: Row(wants=...) declares it and os88test's prebuild builds
    # it before any row starts. That is what lets this row drop
    # builds=True and share the emulator lane.
    os88fixture.need(img)
    # has
        # already built the artefact (Row(wants=...) and os88test's prebuild).
        # That is what lets this row drop builds=True and share the lane.
    with os88marty.launch("build/os8088-360.img",
                          apps=img,
                          machine=a.machine, boot=False) as m:
        m.run()
        os88marty.kernel_up(m)          # the boot gate on STATE
        os88marty.no_saver(m)
        mo = os88mouse.Mouse(marty=m)

        dispcp.open_drive(m, mo, S, os88marty.settle, "B")
        dslot = dispcp.win_list(m, S)[-1]
        wx, wy, _, _ = dispcp.win_rect(m, S, dslot)

        # SHOVE IT RIGHT, once - paintmove.py's reason: a Disk window is 320
        # wide at x=103 and a package opens near x=60..150, so the browser
        # otherwise sits squarely on top of everything it launches and every
        # later click meant for an app lands in the listing.
        mo.drag(wx + 60, wy + 9, wx + 60 + 215, wy + 9)
        os88marty.settle(m)
        wx, wy, _, _ = dispcp.win_rect(m, S, dslot)
        disk = (wx, wy)
        print("disk window moved to (%d,%d)" % disk)

        def raise_disk():
            dw = [w for w in os88geom.windows(m, S) if w.i == dslot][0]
            pt = uncovered(m, S, dw)
            if pt is None:           # SPEC.md 11.95: buried on CGA
                dispcp.raise_covered(m, mo, S, dw.i)
                return
            mo.click(*pt)
            os88marty.settle(m)

        # --- heapfrag first, so it owns the floor of the arena --------------
        dispcp.open_named(m, mo, S, os88marty.settle, wx, wy, rows["heapfrag"])
        heapfrag_ran(m, S)
        os88marty.settle(m)
        hf_seg, hf_win = pkg_seg(m, S, "Heap")
        print("heapfrag at %04x" % (hf_seg or 0))

        # --- then the app, which lands ABOVE it -----------------------------
        raise_disk()
        dispcp.open_named(m, mo, S, os88marty.settle, *disk, name=rows[a.app])
        # the window is up; what is left of the open is its file reads
        disk_quiet(m, "%s to finish opening" % cfg["title"])
        os88marty.settle(m)
        seg, win = pkg_seg(m, S, cfg["title"])
        if seg is None:
            print("FAIL: %s never opened a window; on screen: %s"
                  % (cfg["title"], [(w.i, w.title, w.visible)
                                    for w in os88geom.windows(m, S)]))
            return 1

        P = pkg_syms(cfg["src"], cfg["incs"],
                     cfg["words"] + cfg.get("extra", []))

        mega = getattr(m, "bochs", False)

        def pword(name):
            return u16(m.read(_lin(m, seg, P[name]), 2))

        def key(v):
            return _key(m, v)

        # --- give it something to hold --------------------------------------
        cx0, cy0, cx1, cy1 = win.content
        if a.app == "notepad":
            mo.click(cx0 + 20, cy0 + 12)
            os88marty.settle(m)
            text = "the quick brown fox jumps over the lazy dog"
            n0 = pword("np_len")
            m.type_text(text)
            # ...and the typing run CLOSED: half a second with no edit ends
            # an undo group (SPEC.md 27.9), and only then is a Backspace a
            # deletion with a blob to store rather than a shorter insert
            ubyte = lambda: m.read(_lin(m, seg, P["np_uopen"]), 1)[0]
            until_ok(m, lambda: pword("np_len") == n0 + len(text)
                     and ubyte() == 0 and ui_idle(m, S),
                     "Note Pad to take the typing")
            # ...and DELETE some of it, which is what claims the undo arena.
            # An insert records a count and no bytes; only a deletion has a
            # blob to store, so an insert-only session leaves [np_useg] at 0
            # and the two-claims-one-proc half of this test vacuous.
            for _ in range(12):
                m.key("Backspace")
            until_ok(m, lambda: pword("np_len") == n0 + len(text) - 12
                     and ubyte() == 0 and ui_idle(m, S),
                     "Note Pad to take the deletes")
            os88marty.settle(m)
        elif a.app == "fractal":
            # let the cache fill with computed rows: the picture's last
            # progressive pass done ([fr_pass] = 3)
            until_ok(m, lambda: pword("fr_pass") == 3,
                     "Fractal to finish its picture", limit=120)
            os88marty.settle(m)
        elif a.app == "frotz":
            # the story is already loaded: Frotz owns .Z5 (SPEC.md 54), so the
            # double-click that opened the app also loaded it. Let the VM
            # boot and run to its first prompt, so [zf_pcseg] is a live PC
            # INTO the claim rather than 0 - which is the word 66.5.9 is
            # actually about
            until_ok(m, lambda: pword("zf_pcseg") != 0 and ui_idle(m, S),
                     "the story to reach its first prompt")
            os88marty.settle(m)
        elif a.app == "modplug":
            # 'l' is ModPlug's Open (SPEC.md 56), and it has to be the DIALOG
            # rather than a double-click on the row: 56.13 leaves the .MOD
            # extension pointed at Tracker on purpose, so the association
            # would open the wrong player.
            mo.click(cx0 + 20, cy0 + 20)     # focus the player first
            os88marty.settle(m)
            m.key("KeyL")
            # THE CHOOSER IS A DISK WINDOW (SPEC.md 38.1): `chooser` waits for
            # it up and painted, and `chooser_open` names BEVERLY.MOD out of
            # its own listing and waits for it to come down - no remembered
            # row offsets. It opens on this instance's own folder (SPEC.md
            # 38.10), which is B:'s root because MEDIA does not exist on this
            # image.
            ui = os88ui.UI(m, mouse=mo, sym=S)
            try:
                ui.chooser()
            except os88ui.UIError as e:
                print("FAIL: the file dialog never opened (%s)" % e)
                return 1
            ui.chooser_open("BEVERLY.MOD")
            # 116KB off a 360KB floppy: the claim, then the reads stopping
            until_ok(m, lambda: pword("mpp_modseg") != 0,
                     "ModPlug to claim the module")
            disk_quiet(m, "ModPlug to read the module")
            os88marty.settle(m)
        else:
            # ArtfulType is the SPLASH windowed (SPEC.md 46); 'w' takes the
            # document into the fullscreen editor, and that is the transition
            # that both spawns the caret worker and claims the undo/redo/clip
            # arena. Windowed it has neither, so a windowed run would move the
            # document without ever testing OSAPI_MEM_PARKSAFE - passing for
            # the wrong reason, which is the failure this file exists to avoid
            m.key("KeyW")
            # No SCREEN settle inside the editor: its caret blinks, so one
            # never returns, and nothing reads a pixel until the splash.
            until_ok(m, lambda: pword("at_aseg") != 0 and ui_idle(m, S),
                     "the editor to claim its arena")
            m.type_text("hello from the compactor")
            os88marty.quiesce(m, lambda: (bytes(m.read(KBUF, 4)),
                                          ui_idle(m, S)), guest=0.5,
                              what="ArtfulType to take the typing")
            until_ok(m, lambda: ui_idle(m, S), "ArtfulType to take the typing")
            # ...and Esc back to the splash. The fullscreen surface covers the
            # dock, so heapfrag's tile - the only handle on a window nothing
            # else can reach - is unclickable while it is up. Neither claim is
            # freed by leaving, and the caret worker keeps running, so this
            # costs the test nothing it was measuring
            m.key("Escape")
            until_ok(m, lambda: ui_idle(m, S), "the way back to the splash")
            os88marty.settle(m)

        before = mine(claims(m, S), seg)
        print("%s at %04x holds %s"
              % (cfg["title"], seg,
                 ["%04x/%dKB%s" % (b, p // 64, "*" if r else "")
                  for b, p, _, r in before]))
        heapmap(m, S)
        if not any(r for _, _, _, r in before):
            print("FAIL: %s declared no claim movable" % cfg["title"])
            return 1

        # bank each declared base word and the bytes at it
        sizes = {c[0]: c[1] for c in before}
        bank = {}
        for w in cfg["words"]:
            base = key(pword(w))
            if base == 0:
                print("  (%s is 0 - not claimed in this run)" % w)
                continue
            if base not in sizes:
                print("FAIL: [%s] %04x is not a claim %s holds"
                      % (w, base, cfg["title"]))
                return 1
            bank[w] = (base, sizes[base],
                       hashlib.md5(m.read(base * 16,
                                          sizes[base] * 16)).hexdigest())
            print("  [%s] = %04x  %dKB  md5 %s"
                  % (w, base, sizes[base] // 64, bank[w][2][:12]))
        if not bank:
            print("FAIL: no declared base word held a claim")
            return 1
        park(mo, m)
        shot0 = m.vram("cga")

        # --- close heapfrag: the floor under the app opens up ---------------
        #
        # THROUGH THE DOCK, trackmove.py's route: all three of these windows
        # open at x=60..150 and heapfrag is under them, sometimes entirely, so
        # there is no pixel of it to click. A tile TOGGLES minimize (SPEC.md
        # 30), so two clicks hide it and bring it back FRONTMOST - the one way
        # to raise a wholly-covered window that needs no geometry at all, and
        # the dock is the one strip nothing can cover.
        def close_hf(hwin, hseg):
            """Close a heapfrag window and prove its claims went with it."""
            tile = os88geom.tile_xy(m, hwin, S)

            def hf_state():
                for w in os88geom.windows(m, S):
                    if w.i == hwin.i:
                        zn = m.read(S("wm_zn"), 1)[0]
                        z = list(m.read(S("wm_zord"), zn))
                        return w.visible, (z and z[-1] == w.i)
                return False, False

            # DRIVE THE TILE TO A STATE, do not count clicks. A tile click on
            # a window that is not frontmost FRONTS it; on one that is, it
            # minimizes - so "two clicks" lands somewhere different depending
            # on what the app opened last, and the first version of this
            # closed nothing while reporting success.
            # os88ui's raise_window drives it to that state: the tile, with
            # CGA's auto-hidden Dock opened first (SPEC.md 30.6), where a bare
            # tile click lands on the desktop - confirmed off wm_zord
            vis, top = hf_state()
            if not (vis and top):
                dispcp.raise_covered(m, mo, S, hwin.i)
                os88marty.settle(m)
            vis, top = hf_state()
            if not (vis and top):
                print("FAIL: could not bring heapfrag to the front")
                return False
            mo.click(hwin.x + 8, hwin.y + 9)          # now its close box
            os88marty.settle(m)
            # THE CLAIM MAP IS THE PROOF, not the window. A window that closed
            # having freed nothing leaves the arena exactly as packed as it
            # was, and then every later check passes vacuously - which is what
            # the first version of this script did, reporting "still, no hole
            # beneath it" about a heap that had never opened one.
            if any(c[2] == hseg for c in claims(m, S)):
                print("FAIL: heapfrag closed but still holds claims - no hole")
                return False
            return True

        if not close_hf(hf_win, hf_seg):
            return 1
        under = [c for c in claims(m, S)
                 if c[0] < min(b for b, _, _ in bank.values())]
        print("heapfrag freed; %d claims left below the app" % len(under))
        heapmap(m, S)

        # --- and run it again, whose big claim forces the compaction --------
        raise_disk()
        dispcp.open_named(m, mo, S, os88marty.settle, *disk,
                          name=rows["heapfrag"])
        heapfrag_ran(m, S)
        os88marty.settle(m)

        # heapfrag's OWN verdict plus the whole map, so a claim that did not
        # move can be told apart from a compaction that never ran
        hf2_seg, hf2_win = pkg_seg(m, S, "Heap")
        if hf2_seg:
            img = u16(m.read(_lin(m, hf2_seg, 8), 2))
            hb = m.read(_lin(m, hf2_seg, img), 128)
            print("heapfrag#2: %d checks, %s  L1=%dK want=%dK moved=%d"
                  % (u16(hb, 0),
                     "".join("." if b == 0 else "X"
                             for b in hb[40:40 + u16(hb, 0)]),
                     u16(hb, 8), u16(hb, 10), u16(hb, 20)))
        heapmap(m, S)

        # **RE-RESOLVE THE APP'S OWN SEGMENT FIRST.** A package REGION is a
        # movable claim now, so the compaction this row provokes can move the
        # program as well as the blocks it holds - and `seg` was read out of
        # the window record BEFORE the pass. Everything below is keyed on it:
        # `mine()` matches claims by OWNER, and `pword()` reads the package's
        # words at `seg * 16 + offset`. Measured on Note Pad: the instance
        # went 8520 -> 9a40, so the claims it still held read as owned by a
        # segment the row was not asking about ("now holds []") and the two
        # words came back as 4d60/4da0 - bytes read out of the base the
        # program had VACATED, which then matched no claim and reported two
        # relocation failures against a proc that had done its job.
        #
        # The kernel keeps W_SEG current across the move, which is what makes
        # re-reading it the whole fix.
        seg2, _ = pkg_seg(m, S, cfg["title"])
        if seg2 and seg2 != seg:
            print("  %s ITSELF moved %04x -> %04x (its region is movable "
                  "too), so the words and the owner match below are read "
                  "against the new base" % (cfg["title"], seg, seg2))
            seg = seg2
        # A WALL IS A LAYOUT, NOT A VERDICT - and the heap table says which.
        # Nothing moved, and the claim directly beneath the app's lowest is
        # one of heapfrag's own PINNED blocks, ending on the very paragraph
        # the app's begins: no compactor may move a claim through a pin, so
        # this run's compaction could not have moved them and saying "NO"
        # about it would be a verdict on the setup. It is what kern_mega's
        # 1MB arena lays out (tests/megaport.txt): a 32KB purgeable cache sat
        # under Note Pad, the comb's LAST claim - which is check 4's pinned
        # one, the highest even index - took its place once it was shed, and
        # the comb's block size happened to fill the floor to the paragraph.
        # kern_big's arena leaves 21KB between the same pin and Note Pad.
        #
        # So the wall is TAKEN AWAY and the compaction asked for again,
        # through the kernel's own door - heapfrag closed (the pin goes with
        # it, and the claim map proves it), then OSAPI_MEM_COMPACT's post
        # (`[mem_cpq]`, serviced at ui_task step 0, "compact regardless",
        # both passes - pkgmove.py's route) with the app still live. A wall
        # of anybody else's, a hole left under the claims, or a movable
        # neighbour is NOT excused: those are a compactor that should have
        # moved them, and `claim moved` below says so.
        def stuck():
            return all(key(pword(w)) == base
                       for w, (base, _, _) in bank.items())

        low = min(key(pword(w)) for w in bank)
        wall = [c for c in claims(m, S)
                if c[0] + c[1] == low and not c[3] and c[2] == hf2_seg]
        if stuck() and wall and hf2_seg:
            print("  the claim under %s is heapfrag's PINNED block %04x/%dKB,"
                  " flush against it: this layout cannot move them, so "
                  "heapfrag goes and the compaction is POSTED"
                  % (cfg["title"], wall[0][0], wall[0][1] // 64))
            if not close_hf(hf2_win, hf2_seg):
                return 1
            os88geom.post_compact(m, win, 0xFC, S)    # pkgmove's rank
            os88marty.until(m, lambda _: u16(m.read(S("mem_cpq"), 2)) == 0,
                            "the posted compaction", poll=0.2, limit=30)
            os88marty.ui_done(m)
            os88marty.settle(m)
            heapmap(m, S)
            seg2, _ = pkg_seg(m, S, cfg["title"])
            if seg2 and seg2 != seg:
                print("  %s ITSELF moved %04x -> %04x" % (cfg["title"], seg,
                                                         seg2))
                seg = seg2
        after = mine(claims(m, S), seg)
        held = [c[0] for c in after]
        print("%s now holds %s"
              % (cfg["title"], ["%04x/%dKB" % (b, p // 64)
                                for b, p, _, r in after]))

        bad, n = 0, 0
        anymoved = False
        for w, (base, para, h0) in bank.items():
            n += 1
            new = key(pword(w))
            moved = new != base
            anymoved |= moved
            print("  %d [%s] %-9s %s"
                  % (n, w, "moved" if moved else "still",
                     "%04x -> %04x" % (base, new) if moved
                     else "%04x (no hole beneath it)" % base))
            if new not in held:
                print("      ...and it names no claim %s holds"
                      % cfg["title"])
                bad += 1
            elif moved:
                n += 1
                h1 = hashlib.md5(m.read(new * 16, para * 16)).hexdigest()
                ok = h1 == h0
                print("  %d [%s] contents  %s  (%s)"
                      % (n, w, "OK" if ok else "CORRUPT", h1[:12]))
                bad += not ok

        # FROTZ'S TWO EXTRA WORDS are the whole of SPEC.md 66.5.9: the story
        # base is easy and the PROGRAM COUNTER is not. [zf_pcseg] points into
        # the middle of the claim, so it must be SHIFTED by the delta and
        # never set to the new base - and [zf_sdelta] is what zi_yield reads
        # to repair an ES pushed before the move.
        if a.app == "frotz" and "zf_sseg" in bank:
            oldb = bank["zf_sseg"][0]
            newb = key(pword("zf_sseg"))
            d = (newb - oldb) & 0xFFFF
            if mega:                    # KERN-MEGA-MEMORY-PLAN MC7.4: the
                d = 0                   # proc that writes zf_sdelta is never
                # called under protected mode - an ES pushed before the move
                # names a SELECTOR the rebase has already re-aimed, so the
                # delta zi_yield adds to one must be ZERO, or it re-aims it
                # off the story
            n += 1
            pc = key(pword("zf_pcseg"))
            okpc = pc != 0 and newb <= pc < newb + (bank["zf_sseg"][1] >> 0)
            print("  %d [zf_pcseg] in story %s  (%04x, story %04x..%04x)"
                  % (n, "OK" if okpc else "OUTSIDE", pc,
                     newb, newb + bank["zf_sseg"][1]))
            bad += not okpc
            n += 1
            sd = pword("zf_sdelta")
            oksd = sd == d
            print("  %d [zf_sdelta] = delta %s  (%04x vs %04x)"
                  % (n, "OK" if oksd else "WRONG", sd, d))
            bad += not oksd

        n += 1
        print("  %d claim moved        %s"
              % (n, "OK" if anymoved
                 else "NO (expected)" if a.expect_nomove
                 else "NO  <-- the run proves nothing"))
        bad += anymoved if a.expect_nomove else not anymoved

        # --- raise it: the repaint is what reads through the moved base -----
        pt = uncovered(m, S, win, prefer_title=True)
        if pt is not None:
            mo.click(*pt)
        else:
            # wholly buried (SPEC.md 11.95: a CGA window opened zoomed over
            # it): the dock tile, or the capture is of whatever is on top.
            # os88ui's raise is free when it is already in front
            dispcp.raise_covered(m, mo, S, win.i)
        os88marty.settle(m)
        park(mo, m)
        shot1 = m.vram("cga")

        def band(v):
            """The window's content rectangle, ONE BYTE PER PIXEL.

            m.vram() answers a row per scanline and a BYTE per pixel - the
            colour index, not packed bits - so the slice is x directly. It
            said `x // 8` for a year, which against a 640-wide frame compared
            the leftmost (cx1-cx0)/8 PIXELS of each row instead of this
            window: a strip of desktop that is identical in both captures
            whatever the window does. The assertion below was therefore green
            by construction. Found while writing tests/sheetmove.py, which
            failed on it the other way round - the strip it happened to
            compare had a window in one capture and desktop in the other.
            """
            _, _, rows = v
            return b"".join(bytes(rows[y][cx0:cx1])
                            for y in range(cy0, min(cy1, len(rows))))

        if a.app == "frotz":
            # A REPAINT COMPARISON IS THE WRONG QUESTION for a running
            # interpreter - the Z-machine is still executing, so its window
            # legitimately differs from one moment to the next. What matters
            # is that it is still executing CORRECTLY through a base that
            # moved under it, which is what a stale PC would end.
            n += 1
            err = m.read(_lin(m, seg, P["zf_err"]), 1)[0]
            dead = m.read(_lin(m, seg, P["zf_dead"]), 1)[0]
            op = m.read(_lin(m, seg, P["zx_badop"]), 1)[0]
            okz = err == 0 and dead == 0 and op == 0
            print("  %d VM did not fault   %s  (err %02x dead %02x badop %02x)"
                  % (n, "OK" if okz else "HALTED", err, dead, op))
            bad += not okz
            # ...and it must still RUN: type at the prompt and require the
            # window's pixels to change. A stale [zf_pcseg] executes whatever
            # lies at the same offset in some other segment, which is a fault
            # OR a silent wrong answer - this catches the second.
            n += 1
            pre = band(m.vram("cga"))
            m.type_text("look")
            m.key("Enter")
            until_ok(m, lambda: band(m.vram("cga")) != pre and ui_idle(m, S),
                     "the story to answer", limit=10)
            os88marty.settle(m)
            ran = band(m.vram("cga")) != pre
            print("  %d VM still running   %s" % (n, "OK" if ran else "STUCK"))
            bad += not ran
        else:
            n += 1
            same = band(shot0) == band(shot1)
            print("  %d repaint identical   %s"
                  % (n, "OK" if same else "DIFFERENT"))
            bad += not same
        print("VERDICT:", "OK" if not bad else "%d PROBLEM(S)" % bad)
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
