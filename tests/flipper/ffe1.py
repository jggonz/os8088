#!/usr/bin/env python3
"""Drive Floppy Flipper's milestone E1 on MartyPC and MEASURE it.

Suite rows flipper-frames-vs-picture-<card> (soak). It boots build/flipper360.img on MartyPC's XT with a VGA,
5150 with a CGA and 5150 with a Hercules, starts the game, and reports per
card: the load, the frame's period at each ball rate, CPU clocks for each
part of a frame (mean, 95th percentile, worst) with nothing instrumented in
the guest - the marks are breakpoints at labels - the idle time left, frames
that missed their retrace, and whether every checked frame shows the table
and the ball where the guest says they are.

MartyPC times the CGA and the Hercules cycle by cycle. ITS VGA CHARGES NO ISA
WAIT STATES: every VGA figure here is a FLOOR.

    python3 tests/flipper/ffe1.py [vga|cga|herc ...] [-n FRAMES] [--images N]
    python3 tests/flipper/ffe1.py cga --look        # pictures only
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import os88geom as G       # noqa: E402
import fftable as T        # noqa: E402

B = ROOT / "build"
OUT = B / "flipper"                # pictures and the figures
MACHINE = {"vga": "os8088_xt_vga", "cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla"}
MODULE = {"vga": "ffvga", "cga": "ffcga", "herc": "ffherc"}


def syms(name):
    """A module's map: label -> offset."""
    out = {}
    for line in (B / (name + ".map")).read_text().splitlines():
        t = line.split()
        if len(t) == 3:
            try:
                out[t[2]] = int(t[0], 16)
            except ValueError:
                pass
    return out


class Game:
    """A booted machine with the game's window open, and its symbols."""

    TABLE = "ffeh"                                # the table's own code (its map in build/)

    def __init__(self, ui, card):
        self.ui, self.m, self.card = ui, ui.m, card
        m = self.m
        ui.open_drive("B")
        ui.open("FLIPPER.O88")
        w = ui.window("Floppy Flipper")
        raw = m.read(m.sym("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        self.base = struct.unpack_from("<H", raw, w.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        self.s = syms("flipper")
        self.e = {**syms("ffeng"), **syms(self.TABLE)}   # (one segment: FLIPPER-SPEC 85)
        self.v = syms(MODULE[card])
        self.ebase = self.vbase = None

    def at(self, n):
        return self.base + self.s[n]

    def word(self, addr):
        return struct.unpack("<H", self.m.read(addr, 2))[0]

    def eat(self, n):
        return self.ebase + self.e[n]

    def vat(self, n):
        return self.vbase + self.v[n]

    def stop(self, addr, limit=240):
        m = self.m
        m.bp_exec(addr)
        m.run()
        assert m.wait_stop(limit) == "breakpoint", "never reached %05X" % addr
        return m.status()["cycles"]

    def start(self):
        """Enter, to the first frame. -> guest seconds: the whole launch, its
        disk reads, its unpacking (the marks are logged, not stopped at)."""
        m = self.m
        marks = {self.at(k): k for k in ("..@ff_t_read0", "..@ff_t_read1",
                                         "..@ff_t_decomp0", "..@ff_t_decomp1")}
        ends = {self.at("..@ff_t_loaded"): "loaded", self.at("ff_unload"): "unload"}
        t0 = m.status()["cycles"]
        with M.bp_trace(m, *marks, *ends, log=list(marks), cap=4000) as tr:
            m.key("Enter")
            while not [h for h in tr.hits if h["addr"] in ends]:
                m.advance(frames=30)
        hits = [(marks.get(h["addr"]) or ends[h["addr"]], h["cycles"]) for h in tr.hits]
        assert hits[-1][0] == "loaded", "the launch did not reach its first frame"
        t1 = hits[-1][1]
        m.pause()
        err = m.read(self.at("ff_err"), 1)[0]
        assert err == 0, "the launch answered error %d" % err
        self.ebase = self.word(self.at("ff_eds")) << 4
        self.vbase = self.word(self.at("ff_vds")) << 4
        # (FF_NOCOVER=1: the cover switched off in the running module, to hold
        # a figure beside the same build's with it - FLIPPER-SPEC 60.6)
        if __import__("os").environ.get("FF_NOCOVER") and "ffv_cvmask" in self.v:
            m.write(self.vat("ffv_cvmask"), b"\0")
        # THE FINE SCROLL IS ON BY DEFAULT (FLIPPER-SPEC 65) and every check
        # that starts here judges the picture without it (R5 draws the table
        # a line or two lower): turned off, as the S key would. A check that
        # wants it presses S (run(), below); ffe10.py launches for itself
        # and keeps what the game ships with
        cur = m.read(self.eat("ffe_set"), 1)[0]
        m.write(self.eat("ffe_set"), bytes([cur & ~T.A["FFS_FINE"]]))
        # NO STEP AHEAD (FLIPPER-SPEC 92.8): a check that reads the model at an
        # image's end wants it as that image shows it. Those that replay a game
        # and hold it to the model at the end turn it back on (ahead(), below)
        self.shipped_ahead = m.read(self.eat("ffe_elm"), 1) if "ffe_elm" in self.e else b"\0"
        self.ahead(False)
        m.run()
        hz = M.GUEST_HZ
        return ((t1 - t0) / hz, sum(spans(hits, "..@ff_t_read0", "..@ff_t_read1")) / hz,
                sum(spans(hits, "..@ff_t_decomp0", "..@ff_t_decomp1")) / hz,
                len(spans(hits, "..@ff_t_read0", "..@ff_t_read1")))

    def ahead(self, on):
        """The next image's first step in this one's wait, as the game ships."""
        if "ffe_elm" in self.e:                   # (not in an older engine: FF_TESTDIR)
            self.m.write(self.eat("ffe_elm"), self.shipped_ahead if on else b"\0")

    def setting(self, key, bit, on):
        """Hold a key across a few frames until the engine's setting follows.
        A press the engine did not take is REPORTED and pressed again (three
        presses at most): FLIPPER-SPEC 18 and 34 each saw one lost between
        two rates of ffe2.py --frames, 35 presses made the same way since
        lost none (FLIPPER-SPEC 40), and a lost press should say what the
        engine was doing rather than end the run."""
        m = self.m
        for press in range(3):
            m.run()
            m.pause()
            f0 = self.word(self.eat("ffe_frames"))
            hold = self.test_hold()
            m.run()
            m.key(key, down=True, up=False)
            m.advance(frames=8)
            m.key(key, down=False, up=True)
            m.advance(frames=4)
            m.pause()
            got = m.read(self.eat("ffe_set"), 1)[0]
            if bool(got & bit) == on:
                m.run()
                return
            f1 = self.word(self.eat("ffe_frames"))
            print("     A KEY NOT TAKEN (%s, press %d): settings %02x, the engine's frames %d -> %d over the "
                  "press%s, CS:IP %04x:%04x" % (key, press + 1, got, f0, f1,
                                               ", the test engine's hold %d" % hold,
                                               m.status()["cs"], m.status()["ip"]))
            self.lost_keys = getattr(self, "lost_keys", 0) + 1
            if hold:                             # (a test engine still holding takes no key at all)
                m.write(self.eat("ffe_tgo"), b"\0")
        assert False, "the engine's settings are %02x after three presses of %s" % (got, key)

    def test_hold(self):
        """The TEST engine's batch state ([ffe_tgo]: 0 in the shipped engine,
        which never writes it)."""
        return self.m.read(self.eat("ffe_tgo"), 1)[0]

    def state(self):
        """What the engine says is on the glass: frames, misses, the view's
        top line, the ball's centre and frame."""
        d = self.m.read(self.eat("ffe_frames"), 20)
        fr, miss, tos, per, cam, bx, by, bf, floor = struct.unpack("<HHHIHHHHH", d)
        n = T.A["FFJ_MAXSPR"]
        pose = struct.unpack("<%dH" % n, self.m.read(self.eat("ffe_pose"), 2 * n))
        hide = self.m.read(self.eat("ffe_hide"), 1)[0]
        level = self.word(self.eat("ffs_level"))
        lng = self.m.read(self.eat("ffe_long"), 1)[0]
        return dict(frames=fr, miss=miss, tos=tos, per=per, cam=cam, bx=bx, by=by, bfr=bf,
                    pose=pose, hide=hide, floor=floor, level=level, long=lng)

    def shot(self, name):
        wd, ht, rgb = self.m.fbuf()
        M.write_png_rgb(str(OUT / name), wd, ht, rgb)
        return wd, ht


class Picture:
    """What a card should show for a state the guest reports: the table's
    rows under the view, and the ball's frame over them."""

    def __init__(self, card):
        import numpy as np
        self.np, self.card = np, card
        rows, _ = T.art(card)
        self.art = np.array([list(r) for r in rows], dtype=np.uint8)
        # the flippers (FLIPPER-SPEC 13): each pose's box, as pixels
        perb = {"vga": 4, "cga": 4, "herc": 8}[card]
        # ...and the props after them (16); a VGA lamp is colour, not pixels
        self.flips = [None if "lamp" in f else
                      (f["x"] * perb, f["y"],
                       [np.array([list(r) for r in box], dtype=np.uint8) for box in f["data"]])
                      for f in T.sprites(card)]
        roll, blur, self.rhot, self.bhot = T.ball_pixels(card)
        self.frames = [np.array([list(r) for r in f], dtype=np.uint8) for f in roll + blur]
        self.d = T.card_desc(card)
        self.xs = 2 if card == "herc" else 1
        self.yoff = None
        # THE COVER (FLIPPER-SPEC 60): a ball the engine sent as on the floor
        # (st["floor"]) is not drawn where the table's cover layer has a bit
        self.cover = T.cover_bits(card)
        self.under = 0                              # ball pixels the last expect() left out

    def top(self, st, fine=False):
        """The table line at the view's first line."""
        d = self.d
        if fine and d["rowl"] > 1:                    # (the Hercules's R5 runs 1..4
            return st["cam"] - (1 if self.card == "cga" else 2)   # about its 2)
        return st["cam"] // d["rowl"] * d["rowl"]

    def expect(self, st, fine=False):
        """fine: R5 draws the picture lower by the lines of the row not yet
        scrolled, so the glass shows the table from a line or two above cam."""
        np, d = self.np, self.d
        top = self.top(st, fine)
        pic = np.zeros((d["view"], self.art.shape[1]), dtype=np.uint8)
        lo = max(0, -top)
        pic[lo:] = self.art[top + lo:top + d["view"]]
        # (a lamp in a flipper's box: one that is off is under the flipper,
        # one that is lit is put back over it - ff6845.inc ffv_glass)
        nf = T.A["FFJ_NFLIP"]
        both = list(zip(self.flips, st.get("pose", (0,) * 72)))
        order = [v for v in both[nf:] if v[1] == 0] + both[:nf] + [v for v in both[nf:] if v[1]]
        for spr, k in order:
            if spr is None:
                continue
            fx, fy, boxes = spr
            box = boxes[k]
            a, b = max(fy, top), min(fy + box.shape[0], top + d["view"])
            if a < b:
                pic[a - top:b - top, fx:fx + box.shape[1]] = box[a - fy:b - fy]
        if st.get("canvas") is not None:           # the display, as the module holds it
            import ffdmd
            n, px = (72, 8) if self.card == "herc" else (48, 4)
            bx, by = d["disp"][st["dcur"]]
            want = np.array(ffdmd.render(self.card, st["canvas"], st["dmode"],
                                         80 if self.card == "vga" else 0), dtype=np.uint8)
            a, b = max(by - top, 0), min(by + n - top, d["view"])
            if a < b:
                pic[a:b, bx * px:bx * px + 32 * px] = want[a - (by - top):b - (by - top)]
        if st.get("hide"):                         # (no ball in play: none drawn)
            return pic
        f = self.frames[st["bfr"]]
        nroll = T.A["FFB_NROLL"]
        hx, hy = self.rhot if st["bfr"] < nroll else self.bhot[(st["bfr"] - nroll) // 3]
        x0, y0 = (st["bx"] - hx) * self.xs, st["by"] - hy - top
        vis = top // d["rowl"] * d["rowl"]        # the ball is clipped to whole rows in view
        self.under = 0
        for r in range(f.shape[0]):
            y = y0 + r
            if 0 <= y < d["view"]:
                row = pic[y, x0:x0 + f.shape[1]]
                m = f[r] != 255
                if st.get("floor") and self.cover is not None:
                    c = self.cover[y + top, x0:x0 + f.shape[1]]
                    self.under += int((m & c).sum())
                    m = m & ~c
                row[m] = f[r][m] + (64 if self.card == "vga" else 0)
        return pic

    def on_cover(self, st):
        """Pixels of the ball's frame, at the place `st` has it, that lie on
        cover bits (whether or not it was drawn under them)."""
        if st.get("hide") or self.cover is None:
            return 0
        f = self.frames[st["bfr"]]
        nroll = T.A["FFB_NROLL"]
        hx, hy = self.rhot if st["bfr"] < nroll else self.bhot[(st["bfr"] - nroll) // 3]
        x0, y0 = (st["bx"] - hx) * self.xs, st["by"] - hy
        if x0 < 0 or y0 < 0 or y0 + f.shape[0] > self.cover.shape[0]:
            return 0
        c = self.cover[y0:y0 + f.shape[0], x0:x0 + f.shape[1]]
        return int(((f != 255)[:, :c.shape[1]] & c).sum())

    def observed(self, m):
        np = self.np
        wd, ht, rgb = m.fbuf()
        a = np.frombuffer(rgb, dtype=np.uint8).reshape(ht, wd, 3).astype(np.int32)
        if self.card == "vga":
            a = a[::2, ::2]
            return (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]
        if self.card == "cga":
            a = a[:, ::2] if wd == 640 else a
            s = a.sum(-1)
            out = np.where(a[..., 0] > a[..., 2], 2, 1)
            out = np.where((a[..., 0] > 160) & (a[..., 1] > 160) & (a[..., 2] > 160), 3, out)
            # (the view is 96 rows centred in the mode's 100: FLIPPER-SPEC 49)
            y0 = (ht - self.d["view"]) // 2
            return np.where(s < 96, 0, out).astype(np.uint8)[y0:y0 + self.d["view"]]
        return (a.sum(-1) > 384).astype(np.uint8)

    def undisplay(self, obs, exp, top, only=None):
        """The two displays' dots are not judged by `wrong` when the game is
        played (it writes them): where a display is in the view, the glass
        and the expectation are both made one value there. only: that
        display alone (the other is judged against the canvas)."""
        h, w = exp.shape
        y0, x0 = self.yoff if self.card == "herc" and self.yoff is not None else (0, 0)
        n, px = (72, 8) if self.card == "herc" else (48, 4)
        for i, (bx, by) in enumerate(self.d["disp"]):
            if only is not None and i != only:
                continue
            a, b = max(by - top, 0), min(by + n - top, h)
            if a < b:
                obs[y0 + a:y0 + b, x0 + bx * px:x0 + bx * px + 32 * px] = 0
                exp[a:b, bx * px:bx * px + 32 * px] = 255 if self.card == "vga" else 0
        return obs, exp

    def bbox(self, obs, exp):
        """Where the glass is not what `exp` says: (x0, y0, x1, y1) in the
        view's own pixels, or None. (wrong() counts; this says where.)"""
        np = self.np
        h, w = exp.shape
        y0, x0 = self.yoff if self.card == "herc" and self.yoff is not None else (0, 0)
        o = obs[y0:y0 + h, x0:x0 + w]
        if self.card == "vga":
            bad = np.zeros(exp.shape, bool)
            for i in np.unique(exp[(exp < 184) | (exp >= 240)]):
                m = exp == i
                vals, n = np.unique(o[m], return_counts=True)
                bad |= m & (o != vals[n.argmax()])
        else:
            bad = o != exp
        ys, xs = np.nonzero(bad)
        return None if not len(xs) else (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))

    def wrong(self, obs, exp, fine=False):
        """Pixels of the glass that are not what `exp` says. fine: the view's
        first and last row are not judged (the window sits up to a row low)."""
        np = self.np
        if fine:
            k = 2 * self.d["rowl"]
            if self.card == "herc" and self.yoff is not None:
                y, x = self.yoff
                return int((obs[y + k:y + exp.shape[0] - k, x:x + exp.shape[1]] != exp[k:-k]).sum())
            if self.card == "cga":
                return int((obs[k:exp.shape[0] - k, :320] != exp[k:-k]).sum())
        if self.card == "vga":
            still = (exp < 184) | (exp >= 240)        # (cycling colours are not judged)
            bad = 0
            for i in np.unique(exp[still]):
                v = obs[:exp.shape[0]][exp == i]
                vals, n = np.unique(v, return_counts=True)
                bad += int(v.size - n.max())
            return bad
        if self.card == "cga":
            return int((obs[:exp.shape[0], :320] != exp).sum())
        h, w = exp.shape
        if self.yoff is None:                         # where the 640x312 field sits
            self.yoff = min(((y, x) for y in range(0, obs.shape[0] - h + 1)
                             for x in range(0, obs.shape[1] - w + 1, 8)),
                            key=lambda p: int((obs[p[0]:p[0] + h:8, p[1]:p[1] + w] != exp[::8]).sum()))
        y, x = self.yoff
        return int((obs[y:y + h, x:x + w] != exp).sum())


def check(g, pic, n, fine=False):
    """n consecutive images, each finished frame against the state the guest
    held when it was presented (or the one before it: the emulator's frame
    may end just after our stop). -> (images checked, images wrong, worst)."""
    m = g.m
    m.bp_exec(g.eat("..@ffe_t_end"))
    prev, older, bad, worst, seen = None, None, 0, 0, 0
    for _ in range(n):
        m.run()
        assert m.wait_stop(60) == "breakpoint"
        obs = pic.observed(m)
        if prev is not None and prev["frames"] > 1:
            if g.card == "herc" and pic.yoff is None and not fine:
                pic.wrong(obs, pic.expect(prev, fine), fine)        # (finds where the field sits)

            def judged(st):
                # (the displays hold whatever the game last wrote: not this check's)
                o, e = pic.undisplay(obs.copy(), pic.expect(st, fine), pic.top(st, fine))
                return pic.wrong(o, e, fine)
            w = judged(prev)
            if w and older is not None:
                w = min(w, judged(older))
            seen += 1
            if w:
                bad += 1
                worst = max(worst, w)
                if bad <= 3:
                    M.write_png_rgb(str(OUT / ("e1-%s-wrong%d.png" % (g.card, bad))), *m.fbuf())
                    print("     wrong image: %d pixels, state %s" % (w, prev))
        older, prev = prev, g.state()
    m.bp_exec()
    return seen, bad, worst


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    if os.environ.get("FF_NOBUILD"):             # (a batch of runs on one build)
        return
    subprocess.run(["make", "build/flipper360.img"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


PARTS = ["keys", "path", "(physics)", "camera", "rows before", "display", "compose", "displays late", "flip",
         "rows after", "palette", "ball write", "sound", "idle", "frame"]
MORE = ["since", "wait 1", "wait 2", "period"]             # (the late frames' pacing: ffe2.py --frames)
LATE = ["late at", "late end"]                              # (the displays' late pass, from the last present)


def spans(hits, a, b):
    """Clocks from each hit of label a to the next hit of label b."""
    out, t = [], None
    for name, c in hits:
        if name == a:
            t = c
        elif name == b and t is not None:
            out.append(c - t)
            t = None
    return out


def measure(g, frames):
    """`frames` frames with every mark LOGGED (the guest is never stopped and
    carries no instrument). -> {part: [clocks a frame]}."""
    m = g.m
    names = mark_names(g)
    f0 = g.state()["frames"]
    with M.bp_trace(m, *names.keys(), log=True, cap=2000000) as tr:
        while g.state()["frames"] < f0 + frames + 2:
            m.advance(frames=20)
    hits = [(names[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in names]
    return frame_parts(hits)


def mark_names(g):
    """Every mark's address -> its short name (the spine's, the engine's, the
    video module's)."""
    names = {g.at("..@ff_t_frame"): "frame", g.at("..@ff_t_snd0"): "snd0",
             g.at("..@ff_t_snd1"): "snd1"}
    for k in g.e:
        if k.startswith("..@ffe_t_"):
            names[g.eat(k)] = k[9:]
    for k in g.v:
        if k.startswith("..@ffv_t_"):
            names[g.vat(k)] = "v_" + k[9:]
    return names


def frame_parts(hits):
    """[(mark, clocks)] in order -> {part: [clocks a frame]}. "path" is the
    whole of the ball's step (the model's steps and the pole); "(physics)"
    the model's steps inside it."""
    cut = [i for i, (n, _) in enumerate(hits) if n == "frame"]
    out = {p: [] for p in PARTS + MORE + LATE}
    for i, j in zip(cut[1:-1], cut[2:]):
        fr = hits[i:j + 1]
        # (how the frame was paced: clocks from the last present to the
        # look at the clock that decides whether the first rise has passed,
        # and each of its two waits)
        last = [c for n, c in hits[max(0, i - 400):i] if n == "flip"]
        mid = [c for n, c in fr if n == "mid"]
        out["since"].append(mid[0] - last[-1] if last and mid else 0)
        pres = [c for n, c in fr if n == "flip"]
        out["period"].append(pres[-1] - last[-1] if last and pres else 0)
        out["wait 1"].append(sum(spans(fr, "mid", "mrise")))
        for k, n_ in (("late at", "dlate"), ("late end", "dlate1")):
            c_ = [c for n, c in fr if n == n_]
            out[k].append(c_[-1] - last[-1] if last and c_ else 0)
        out["wait 2"].append(sum(spans(fr, "wait", "flip")))
        sp = lambda a, b: sum(spans(fr, a, b))          # noqa: E731
        idle = sp("mid", "mrise") + sp("wait", "flip")
        pal = sp("v_pal0", "v_pal1")
        after = sp("v_pend0", "v_pend1")
        bw = sp("v_boxw0", "v_boxw1")
        present = sp("flip", "end")
        dl = sp("dlate", "dlate1")                      # (FLIPPER-SPEC 55: the displays, in the time left)
        mid = sp("mrise", "wait") - dl
        out["keys"].append(sp("frame", "step"))
        out["path"].append(sp("step", "cam"))
        out["(physics)"].append(sp("phys0", "phys1"))
        out["camera"].append(sp("cam", "rows"))
        out["rows before"].append(sp("rows", "disp") if any(n == "disp" for n, _ in fr)
                                  else sp("rows", "comp"))
        out["display"].append(sp("disp", "comp"))
        out["compose"].append(sp("comp", "mid"))
        out["displays late"].append(dl)
        out["rows after"].append(after)
        out["palette"].append(pal)
        out["ball write"].append(bw)
        out["flip"].append(present + mid - pal - after - bw)
        out["sound"].append(sp("snd0", "snd1"))
        out["idle"].append(idle)
        out["frame"].append(fr[-1][1] - fr[0][1])
    return out


def table(title, parts):
    print("  %s, %d frames (clocks a frame: mean / 95th / worst)" % (title, len(parts["frame"])))
    for p in PARTS:
        v = sorted(parts[p])
        if not v:
            continue
        mean = sum(v) / len(v)
        print("    %-12s %8.0f %8d %8d%s" % (p, mean, v[int(len(v) * 0.95)], v[-1],
                                           "   (least %d)" % v[0] if p in ("idle", "frame") else ""))


def run(card, frames, images):
    loop = sum(sg[0] for sg in T.path_segments()) // 2
    frames = frames or loop + 20
    with os88ui.boot("build/os8088-360.img", apps=str(B / "flipper360.img"),
                     machine=MACHINE[card], quick=True) as ui:
        g = Game(ui, card)
        note = "  (VGA: FLOORS - MartyPC charges no ISA wait states)" if card == "vga" else ""
        print("==== %s%s" % (card, note))
        print("  load: %.1f s of guest time from Enter to the first frame"
              ": %.1f s in disk reads, %.1f s unpacking, %d reads"
              % g.start())
        m = g.m
        pic = Picture(card)
        wrong = 0
        g.setting("KeyT", T.A["FFS_PATH"], True)      # THE SCRIPTED PATH (the game is the default)
        for rate, key, on in (("ball at half refresh", "Digit1", False),
                              ("ball at every refresh", "Digit2", True)):
            g.setting(key, T.A["FFS_RATE2"], on)
            s0 = g.state()
            parts = measure(g, frames)
            s1 = g.state()
            table(rate, parts)
            print("    missed retraces %d, waits that gave up %d, in %d frames"
                  % (s1["miss"] - s0["miss"], s1["tos"] - s0["tos"], s1["frames"] - s0["frames"]))
            seen, bad, worst = check(g, pic, images)
            wrong += bad + (not seen)
            print("    %d images checked against the picture: %d wrong%s"
                  % (seen, bad, " (worst %d pixels)" % worst if bad else ""))
            g.shot("e1-%s-%s.png" % (card, key[-1]))
        if card != "vga":                              # the fine scroll, by R5
            g.setting("Digit1", T.A["FFS_RATE2"], False)
            g.setting("KeyS", T.A["FFS_FINE"], True)
            seen, bad, worst = check(g, pic, images, fine=True)
            wrong += bad + (not seen)
            print("  fine scroll on: %d images checked against the picture: %d wrong%s"
                  % (seen, bad, " (worst %d pixels)" % worst if bad else ""))
            g.setting("KeyS", T.A["FFS_FINE"], False)
        m.run(); m.key("Escape"); m.advance(frames=30); m.pause()
        g.shot("e1-%s-after.png" % card)
    return not wrong


def look(card, frames):
    with os88ui.boot("build/os8088-360.img", apps=str(B / "flipper360.img"),
                     machine=MACHINE[card], quick=True) as ui:
        g = Game(ui, card)
        print("==== %s: load %.1f s of guest time" % (card, g.start()[0]))
        m = g.m
        pic = Picture(card)
        print("  %d images checked, %d wrong (worst %d pixels)" % check(g, pic, 60))
        for i in range(frames):
            m.run(); m.advance(frames=40); m.pause()
            st = g.state()
            wd, ht = g.shot("e1-%s-%02d.png" % (card, i))
            print("  shot %d: %dx%d  %s" % (i, wd, ht, st))
        m.run(); m.key("Escape"); m.advance(frames=30); m.pause()
        g.shot("e1-%s-after.png" % card)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--frames", type=int, default=6, help="--look: pictures to take")
    ap.add_argument("-n", type=int, default=0, help="frames to time (default: the path's loop)")
    ap.add_argument("--images", type=int, default=240, help="images to check at each rate")
    a = ap.parse_args()
    build()
    ok = True
    for c in a.cards:
        if a.look:
            look(c, a.frames)
        else:
            ok = run(c, a.n, a.images) and ok
    sys.exit(0 if ok else 1)          # (an image not the picture: a suite row)
