#!/usr/bin/env python3
"""ESCAPEMENT on the glass (FLIPPER-SPEC 110 to 112): every finished frame of a run against the
table's picture, the flippers in their poses and the ball, ALL COLOURS JUDGED on the VGA - each
entry the colour its own end of the table has there, each run whole in one of its frames.

    python3 tests/flipper/ffs1.py [vga|cga|herc ...] [--images N]     # a run, the flippers worked
    python3 tests/flipper/ffs1.py vga --cross         # THE SPLIT: a view sent across the gap, at every
                                                      # speed the camera has, turned back in it, and jumped
    python3 tests/flipper/ffs1.py cga --look          # pictures
    ... --rate2                                       # the ball at every refresh

It is judged at the end of each image and at the rise in the middle of one, so both refreshes an
image stands are seen. FF_NOBUILD=1: build/ is there already. FF_SPLITBREAK=1: the module's rule
that a bank is whole before its end is shown is taken out, to see this fail.
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffesc               # noqa: E402

T = ffesc.describe()       # (from here ffe1's Picture is ESCAPEMENT's)
# (with a 720KB drive for B:, which the table and the package together need; the Hercules's has two)
MACHINE = {"vga": "os8088_xt_vga_720b", "cga": "os8088_5150_cga_720b_gla", "herc": "os8088_5150_herc_720_gla"}
B = Path(os.environ.get("FF_TESTDIR") or ROOT / "build")


def build():
    ffe1.OUT.mkdir(parents=True, exist_ok=True)
    if not os.environ.get("FF_NOBUILD"):
        subprocess.run(["make", "BUILD=%s" % B.relative_to(ROOT)] + (["FFTEST=1"] if "fftest" in B.name else [])
                       + [str(B.relative_to(ROOT) / "escape-t720.img")], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    ffe1.B = B


def boot(card, ram=None, img=None):
    return os88ui.boot("build/os8088-%d.img" % (720 if card == "herc" else 360), apps=str(img or B / "escape-t720.img"), machine=MACHINE[card],
                       quick=True)


class Game(ffe1.Game):
    TABLE = "ffesc"

    def start(self):
        """ffe1's; on 86Box (OS88_EMU=86box), which logs no marks, by two plain stops."""
        if not os.environ.get("OS88_EMU"):
            return super().start()
        m = self.m
        m.pause()
        m.bp_exec(self.at("..@ff_t_loaded"), self.at("ff_unload"))
        t0 = m.status()["cycles"]
        m.run()
        m.key("Enter")
        assert m.wait_stop(300) == "breakpoint", "the launch never ended"
        err, t1 = m.read(self.at("ff_err"), 1)[0], m.status()["cycles"]
        assert err == 0, "the launch answered error %d" % err
        self.ebase = m.lin(self.word(self.at("ff_eds")), 0)
        self.vbase = m.lin(self.word(self.at("ff_vds")), 0)
        m.bp_exec()
        m.run()
        return (t1 - t0) / M.GUEST_HZ, 0, 0, 0

    def state(self):
        st = super().state()
        if self.card != "vga":                    # (a box that is due goes when there is time: what the GLASS has of each)
            st["pose"] = tuple(self.m.read(self.vat("ffv_gp"), ffesc.A["FFZP_N"]))
        if self.card == "vga":                    # (what the module shows, which may not be what was asked)
            st["ask"], st["cam"] = st["cam"], self.word(self.vat("ffv_cur"))
            st["left"], st["cur"] = self.m.read(self.vat("ffv_zleft"), 1)[0], self.m.read(self.vat("ffv_zcur"), 1)[0]
            A = ffesc.A                           # (what the colours are told: the look, each state's frame, the lamps)
            b = self.m.read(self.eat("ffz_pl"), A["FFPL_ZSIZE"])
            st["show"] = b[0], bytes(b[A["FFPL_FR"]:A["FFPL_ON"]]), bytes(b[A["FFPL_ON"]:A["FFPL_WHITE"] + 2])
        return st


class Picture(ffe1.Picture):
    """ffe1's; on the VGA an expected COLOUR a pixel, by the end its line is in."""

    def __init__(self, card):
        super().__init__(card)
        self.told, self.sets, self.slow, self.end, self.bank = {}, {}, 9, 0, -99

    def colours(self, show):
        """What the 256 entries are at each end, told `show`; and the runs that turn by the clock, any frame of
        which will do: (entry, colours, end, frames) each - the ball's sixteen, which flare, one of them."""
        if show in self.sets:
            return self.sets[show]
        np, a = self.np, ffesc.art_()
        six = lambda b: np.frombuffer(bytes(v >> 2 for v in b), np.uint8).reshape(-1, 3)      # noqa: E731
        look, frames, lamps = ffesc.LOOKS[show[0]], show[1], show[2]
        art, runs, rec = six(ffesc.look_art(look)), ffesc.look_runs(look), ffesc.runs_by_name()
        base = six(a["pal"].tobytes()).copy()
        base[:64] = art[:64]
        ends = {"top": base, "low": base.copy()}
        ends["low"][48:64] = art[64:]

        def put(n, c):
            r = rec[n]
            for z in ("top", "low"):
                if r["zone"] in (None, z):
                    ends[z][r["start"]:r["start"] + r["n"]] = c
        for k, n in enumerate(ffesc.STATERUNS):
            put(n, six(runs[n][0][frames[k]]))
        for k, n in enumerate(ffesc.LAMPRUNS):
            on, off = six(rec[n]["on_"]), six(rec[n]["off_"])
            white = lamps[len(ffesc.LAMPRUNS) + k] if k < 2 else 0
            put(n, np.array([(63, 63, 63) if white >> i & 1 else on[i] if lamps[k] >> i & 1 else off[i] for i in range(rec[n]["n"])], np.uint8))
        turn = [(rec[n]["start"], rec[n]["n"], rec[n]["zone"], [six(f) for f in runs[n][0]]) for n in ffesc.CYCLERUNS]
        turn.append((64, 16, None, [np.frombuffer(T.ball_palette(), np.uint8).reshape(16, 3)] + [six(f) for f in ffesc.flare()[0]]))
        self.sets[show] = ends, turn
        return self.sets[show]

    # the sixteen colours, of which a mood has three and black (3D8h, 3D9h: esc/CARDS.md)
    CGA16 = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170), (85, 85, 85),
             (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)]
    MOODS = [c["colours"] for c in ffesc.cga_sets()]
    mood = 0

    def observed(self, m):
        if self.card != "cga":
            return super().observed(m)
        np = self.np
        wd, ht, rgb = m.fbuf()
        a = np.frombuffer(rgb, np.uint8).reshape(ht, wd, 3).astype(np.int32)
        a = a[:, ::2] if wd == 640 else a
        y0 = (ht - self.d["view"]) // 2
        a = a[y0:y0 + self.d["view"]]
        # (whichever mood it is nearest to: a frame may have been finished before the change)
        def read(k):
            v = np.full(a.shape[:2], 9, np.uint8)
            for i, c in enumerate(self.MOODS[k]):
                v[(np.abs(a - np.array(self.CGA16[c])) < 24).all(-1)] = i
            return v
        self.mood = min(range(len(self.MOODS)), key=lambda k: int((read(k)[::4, ::4] == 9).sum()))
        return read(self.mood)

    def note(self, st):
        """The colours the module has been told by now."""
        if self.card == "vga":
            self.told[st["show"]] = max(st["frames"], self.told.get(st["show"], 0))
            if st["left"] or st["cur"] != self.end:
                self.end, self.bank = st["cur"], st["frames"]

    def judge(self, obs, st):
        """(pixels that are not what they should be, how many of them are the other end's colour, {run: frame}). The
        displays' dots are the game's to write (tests/flipper/ffs3.py judges them): not here."""
        np = self.np
        if self.card != "vga":
            obs, e = self.undisplay(obs.copy(), self.expect(st), st["cam"])
            w = self.wrong(obs, e)
            self.where = str(self.bbox(obs, e)) if w else ""
            return w, 0, {}
        exp, top = self.expect(st), st["cam"]
        self.note(st)
        # (a change goes over in some seven windows: until then the old colour is as good)
        # (...and later where the view crosses the gap in it: an end's bank goes before all that both ends have, so a new
        # look's last runs stand in the old look's colours, whole and right, some ten images - FLIPPER-SPEC 111.2, 82)
        slow = self.slow + (8 if abs(st["frames"] - self.bank) < self.slow + 8 else 0)
        self.told = {k: v for k, v in self.told.items() if abs(st["frames"] - v) < slow}
        obs = obs[:200, :320]
        o = np.stack([(obs >> 18) & 63, (obs >> 10) & 63, (obs >> 2) & 63], -1).astype(np.uint8)
        line = top + np.arange(200)[:, None] + np.zeros((1, 320), int)
        low = line >= 424
        good, foreign = np.zeros(exp.shape, bool), np.zeros(exp.shape, bool)
        for show in self.told:
            ends, turn = self.colours(show)
            want = np.where(low[..., None], ends["low"][exp], ends["top"][exp])
            other = np.where(low[..., None], ends["top"][exp], ends["low"][exp])
            for s, n, zone, fr in turn:
                m = (exp >= s) & (exp < s + n)
                if zone:
                    m &= low if zone == "low" else line < 200
                if not m.any():
                    continue
                i, got = exp[m] - s, o[m]
                miss = [int((f[i] != got).any(-1).sum()) for f in fr]
                want[m] = fr[miss.index(min(miss))][i]
            good |= (o == want).all(-1)
            foreign |= (o == other).all(-1)
        bad = ~good
        for bx, by in self.d["disp"]:
            bad[max(by - top, 0):max(by + 48 - top, 0), bx * 4:bx * 4 + 128] = False
        ys, xs = np.nonzero(bad)
        self.where = "" if not len(xs) else "x %d-%d, lines %d-%d of the view, entries %s" % (
            xs.min(), xs.max(), ys.min(), ys.max(), sorted(set(exp[bad].tolist()))[:12])
        zoned = (exp >= 192) | ((exp >= 48) & (exp < 64))
        return int(bad.sum()), int((bad & zoned & foreign).sum()), {}

    def either(self, obs, st, older):
        """The emulator's finished frame is this image's or the last one's; and on a CGA and a Hercules a box that has
        just changed went before the beam or after it: it is whole in the one pose or the other. -> (wrong, the other end's)."""
        both = [v for v in (older, st) if v]
        w, q, _ = min((self.judge(obs, v) for v in both), key=lambda v: v[0])
        if not w or self.card == "vga" or len(both) < 2:
            return w, q
        best = self.where
        for v in both:
            v = dict(v, pose=list(v["pose"]))
            for k in [k for k in range(len(v["pose"])) if older["pose"][k] != st["pose"][k]]:
                keep, was = v["pose"][k], self.judge(obs, v)[0]
                v["pose"][k] = older["pose"][k] + st["pose"][k] - keep
                if self.judge(obs, v)[0] >= was:
                    v["pose"][k] = keep
            n = self.judge(obs, v)[0]
            if n < w:
                w, best = n, self.where
        self.where = best
        return w, q


def boxes(pic, obs, older, st):
    """A ring card's glass where a box has just changed, before the beam, after it or as it went by: -> the pixels that are
    neither the one pose's nor the other's, in the view of either image."""
    best = 1 << 30
    for v in (older, st):
        off = None
        for p in (older, st):
            o, e = pic.undisplay(obs.copy(), pic.expect(dict(v, pose=p["pose"])), v["cam"])
            y, x = (pic.yoff if pic.card == "herc" else None) or (0, 0)
            w = o[y:y + e.shape[0], x:x + e.shape[1]] != e
            off = w if off is None else off & w
        best = min(best, int(off.sum()))
    return best


def follow(g, pic, n, act=None, shots=None):
    """n images, both their refreshes judged. act(i): called before image i. -> (judged, wrong, the other
    end's, images whose view the palette held, late)."""
    m = g.m
    end, mid = g.eat("..@ffe_t_end"), g.eat("..@ffe_t_mrise")
    m.pause()
    m.bp_exec(end)
    m.run()
    assert m.wait_stop(60) == "breakpoint"
    st, older, seen, bad, others, held, i, behind = g.state(), None, 0, 0, 0, 0, 0, []
    miss0 = st["miss"]
    m.bp_exec(end, mid)
    while i < n:
        if act:
            act(i)
        m.run()
        assert m.wait_stop(60) == "breakpoint"
        s = m.status()
        obs = pic.observed(m)
        at_end = m.lin(s["cs"], s["ip"]) == end
        if g.card == "herc" and pic.yoff is None:
            pic.wrong(obs, pic.expect(st))
        now = g.state()                            # (what has been told since: the colours in the middle of an image, a box
        pic.note(now)                              # that went in the spare time)
        w, q, _ = pic.judge(obs, st)
        where = pic.where
        if w:
            w, q = min(pic.either(obs, st, older), pic.either(obs, dict(st, pose=now["pose"]), st))
        if w and g.card != "vga":                  # (...or a box as the beam went by it)
            for a, b in ((older, now), (older, st), (st, now)):
                if w and a:
                    w = min(w, boxes(pic, obs, a, b))
        seen += 1
        if shots:
            M.write_png_rgb(str(ffe1.OUT / ("s1-%s-%02d%s-%d.png" % (shots, i, "b" if at_end else "a", st["cam"]))), *m.fbuf())
        if not older:                              # (the first image's two: attract's view was on its way, and there is no
            w = 0                                  # state before it to judge by)
        if i < 2 and shots:                        # (a replay held for its keys: its first image is no image of a run)
            w = 0
        if w and not at_end and not q:             # (the first of the two refreshes: a flipper's lines or the ball's
            behind.append(w)                       # may be written behind the beam - FLIPPER-SPEC 52 - never the colours)
        elif w:
            bad += 1
            others += q
        if w and bad + len(behind) <= 6:
            M.write_png_rgb(str(ffe1.OUT / ("s1-%s-wrong%d.png" % (g.card, bad + len(behind)))), *m.fbuf())
            print("     wrong frame (%s): %d pixels, %d the other end's; %s; image %d, view %d, ball %d,%d frame %d, poses %s"
                  % ("end" if at_end else "mid", w, q, where, st["frames"], st["cam"], st["bx"], st["by"], st["bfr"], st["pose"][:4]))
        if at_end:
            older, st = st, g.state()
            held += "ask" in st and st["ask"] != st["cam"]
            i += 1
    m.bp_exec()
    m.run()
    if behind:
        print("  (written behind the beam in an image's first refresh, right in its second: %d frames, %d pixels at most)"
              % (len(behind), max(behind)))
    return seen, bad, others, held, g.state()["miss"] - miss0


def run(card, images, rate2=False):
    with boot(card) as ui:
        g = Game(ui, card)
        print("==== %s\n  load: %.1f s from Enter to the first frame: %.1f in reads, %.1f unpacking, %d reads" % ((card,) + g.start()))
        m = g.m
        if card == "vga" and os.environ.get("FF_SPLITBREAK"):
            breaker(g)
        if rate2:
            g.setting("Digit2", T.A["FFS_RATE2"], True)
        pic = Picture(card)
        keys = ("ShiftLeft", "ShiftRight")

        def act(i):                                # both flipper keys, in turn, twenty images each
            if i % 20 == 0:
                m.key(keys[i // 20 % 2], down=i // 40 % 2 == 0, up=i // 40 % 2 == 1)
        r = follow(g, pic, images, act)
        print("  %d finished frames judged, %d wrong (%d pixels the other end's); views held %d; late %d of %d" % (r + (images,)))
        m.pause()
        g.shot("s1-%s.png" % card)
        m.run(); m.key("Escape"); m.advance(frames=60)
    return r[0] > images and not r[1]


def breaker(g):
    """The rule of FLIPPER-SPEC 111.2 taken out in the running module: every line shown as it is asked."""
    g.m.pause()
    at = g.vat("ffv_sflip")
    d = g.v["ffv_start"] - (g.v["ffv_sflip"] + 3)
    g.m.write(at, b"\xe9" + struct.pack("<h", d))
    print("  (BROKEN ON PURPOSE: the view goes where it is asked)")
    g.m.run()


def cross(card, rate2=False):
    """The view driven by hand over the gap: [ffe_cam] written after the camera's own step."""
    assert card == "vga"
    ok = True
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m = g.m
        if os.environ.get("FF_SPLITBREAK"):
            breaker(g)
        if rate2:
            g.setting("Digit2", T.A["FFS_RATE2"], True)
        pic = Picture(card)
        cam = g.eat("ffe_cam")
        put = lambda v: m.write(cam, struct.pack("<H", v))           # noqa: E731

        def drive(name, lines):
            """An image a line. The camera is stopped where it has just decided. (FF_ONLY=jump: those runs alone)"""
            nonlocal ok
            if os.environ.get("FF_ONLY", "") not in name:
                return
            m.pause()
            pose, end, mid = g.eat("..@ffe_t_pose"), g.eat("..@ffe_t_end"), g.eat("..@ffe_t_mrise")
            st = older = None
            wrong = others = held = seen = longest = 0
            miss = g.word(g.eat("ffe_miss")) if "ffe_miss" in g.e else 0
            m.bp_exec(pose, end, mid)
            lines = [lines[0]] * 5 + list(lines) + [lines[-1]] * 5
            i, late, shots = 0, 0, 0
            run_ = 0
            while i < len(lines):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                s = m.status()
                at = m.lin(s["cs"], s["ip"])
                if at == pose:
                    put(lines[i])
                    continue
                obs = pic.observed(m)
                if st and i > 3:
                    pic.note(g.state())
                    w, q = pic.either(obs, st, older)
                    seen += 1
                    if w:
                        wrong += 1
                        others += q
                        shots += 1
                        if shots <= 2:
                            M.write_png_rgb(str(ffe1.OUT / ("s1-cross-%s-%d.png" % (name.split()[0], shots))), *m.fbuf())
                            print("     wrong (%s): %d pixels, %d the other end's; %s; view %d, shown %s" % (
                                "end" if at == end else "mid", w, q, pic.where, st["cam"], st.get("show")))
                if at == end:
                    older, st = st, g.state()
                    if st["ask"] != st["cam"]:
                        held += 1
                        run_ += 1
                        longest = max(longest, run_)
                        if held == 1:
                            M.write_png_rgb(str(ffe1.OUT / ("s1-cross-%s-held.png" % name.split()[0])), *m.fbuf())
                    else:
                        run_ = 0
                    i += 1
            m.bp_exec()
            m.run()
            ok = ok and not wrong and seen > 0
            print("  %-34s %3d frames judged, %d wrong (%d pixels the other end's), views held %d (%d running at most)"
                  % (name, seen, wrong, others, held, longest))
        for v in ((24, 16, 8, 4, 1) if not rate2 else (12, 8, 4, 1)):
            for at in (0, 7, 13):                 # (where in the gap a step falls)
                drive("up-%d-%d at %d lines an image" % (v, at, v), range(272 + at % v, 150, -v))
                drive("down-%d-%d at %d lines an image" % (v, at, v), range(150 + at % v, 272, v))
        drive("turn-up in the gap, back up", [240, 224, 212, 224, 240, 240])
        drive("turn-down in the gap, back down", [185, 200, 212, 199, 180, 180])
        drive("jump-up, in one image", [440, 440, 100, 100])
        drive("jump-down, in one image", [0, 0, 440, 440])
        pic.slow = 30                              # (a bank an image goes in before all that both ends have)
        drive("shake, an end and the other", [100, 300] * 8)
        m.key("Escape"); m.advance(frames=30)
    return ok


def look(card, n):
    with boot(card) as ui:
        g = Game(ui, card)
        print("==== %s: load %.1f s" % (card, g.start()[0]))
        m = g.m
        for i in range(n):
            m.run(); m.advance(frames=70); m.pause()
            g.shot("s1-%s-%02d.png" % (card, i))
            print("  shot %d: %s" % (i, g.state()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--images", type=int, default=600)
    ap.add_argument("--cross", action="store_true")
    ap.add_argument("--rate2", action="store_true")
    ap.add_argument("--look", action="store_true")
    a = ap.parse_args()
    build()
    ok = True
    for c in a.cards:
        ok = (cross(c, a.rate2) if a.cross else look(c, 8) or True if a.look else run(c, a.images, a.rate2)) and ok
    sys.exit(0 if ok else 1)
