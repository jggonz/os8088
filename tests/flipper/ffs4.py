#!/usr/bin/env python3
"""ESCAPEMENT's ATTRACT and its HELP PAGES (FLIPPER-SPEC 115.4, 116).

    python3 tests/flipper/ffs4.py [vga|cga|herc ...]           # attract, against esc/ATTRACT.md
    python3 tests/flipper/ffs4.py [cards] --first              # the first key pressed is seen (ffe10.py's: 98.1)
    python3 tests/flipper/ffs4.py [cards] --pages              # the help pages, against sim/ffhelp.py's own drawing

ATTRACT, on the shipped engine, stopped at the end of every image from the launch's first: the view, the turn of the
pages and every group's step are the rule's to the image (ffe10.py's Rule, over 640 lines, with eshow.py's groups);
each leg is an hour, begun as the view comes to rest at an end and nowhere else, with so many jobs done; each lamp's
byte is its group's, and every one is seen both lit and dark; the words are their page's a second after a turn; the
quiet song plays from before the first frame; the glass is the state's picture (on the VGA every colour, over the split
too); the pendulum's phase and the clock go on; a pause holds it; Enter leaves for the ball, and the game has nothing of
it: 1,000 of its steps are esim.py's; a game that ends has attract back by itself.

THE PAGES: from a game at the top of the table, one at its foot and attract: every page round, on the glass and in the
card's memory, is ffhelp.py's drawing over the table as the card holds it, in the colours of its own end (the VGA) or of
the set the table begins with (the CGA); then the claims, the cover's map, the VGA's 262,144 bytes and the engine are
what they were, and the images that follow are right, colour by colour.

FF_NOBUILD=1: build/ (build/fftest for --pages) is there already.
"""
import argparse
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = "--pages" in sys.argv
if PAGES:
    os.environ.setdefault("FF_TESTDIR", str(ROOT / "build/fftest"))
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import ffs1                # noqa: E402  (describes the table)
import os88marty as M      # noqa: E402
import ffe1                # noqa: E402
import ffe10               # noqa: E402
import ffe11               # noqa: E402
import ffesc               # noqa: E402
import ffescshow as SH     # noqa: E402
import ffdmd               # noqa: E402
import ffpages             # noqa: E402

np = ffe11.np
T, A, Game, Picture, boot = ffs1.T, ffs1.T.A, ffs1.Game, ffs1.Picture, ffs1.boot
N = SH.N
esim = ffesc.esim_()[0]


class Rule(ffe10.Rule):
    """The pan, the beat and the pages are ../sim/ATTRACT.md's; the height, the groups and the legs are this table's."""

    def __init__(self, card):
        super().__init__(card)
        e = SH.module("eshow", "eshow.py")
        d = T.desc_chunk(card)
        self.bottom = struct.unpack_from("<H", d, A["FFP_MAXLINE"])[0]
        self.groups, self.legs = e.groups(), e.LEGS
        self.pages = [dict(when="", name=n) for n in e.PAGES]

    def enter(self, cam, lit):
        super().enter(cam, lit)
        self.leg, self.end = 0, True

    def image(self):
        super().image()
        end = self.cam in (self.top, self.bottom)
        if end and not self.end:
            self.leg = (self.leg + 1) % self.legs
        self.end = end


class Show:
    def __init__(self, g, card):
        self.g, self.m, self.card, self.bad = g, g.m, card, []
        self.pic, self.fps = Picture(card), T.FPS[card]
        self.blob = SH.pages_blob()
        self.late = 0

    def fail(self, i, what):
        if len(self.bad) < 30:
            self.bad.append("image %d: %s" % (i, what))

    def byte(self, n):
        return self.m.read(self.g.eat(n), 1)[0]

    def word(self, n):
        return self.g.word(self.g.eat(n))

    def words(self, page):
        """The dots of an attract page, both halves of the blink."""
        val = {"BALLS": 3, "HIGH": "0"}
        name = {v: k for k, v in SH.PAGE_VALUES.items()}
        return [ffdmd.pack([v for r in ffpages.draw(self.blob, SH.PAGE_ORDER.index(page), lambda c: val[name[c]], lit) for v in r])
                for lit in (True, False)]

    def run(self, R, images, name):
        g, m, card = self.g, self.m, self.card
        R.enter(self.word("ffe_cam"), [None] * N["FFZL_N"])
        night = ffesc.sim(card).K["NIGHTS"][0]
        st = older = None
        seen, legs, turned, was, glass, wrong, refp = {}, [], 0, None, 0, 0, g.word(g.eat("ffe_k") + A["FFK_REFP"])
        for i in range(1, images + 1):
            t0, ph0 = self.word("ffs_t"), self.word("ffs_phase")
            ffe10.step(g)
            obs = self.pic.observed(m) if i % 3 == 0 else None
            leg0 = R.leg
            R.image()
            if not self.byte("ffe_attr") or self.word("ffa_at") != R.a:
                self.fail(i, "%s: attract's clock is %d (running %d), the rule's %d" % (name, self.word("ffa_at"), self.byte("ffe_attr"), R.a))
                break
            s = g.state()
            self.pic.note(s)
            cam = self.word("ffe_cam")
            if cam != R.cam:
                self.fail(i, "the view is at line %d, the rule's %d" % (cam, R.cam))
            if not self.byte("ffe_hide") or self.word("ffs_state") != A["FFST_WAIT"]:
                self.fail(i, "a ball is drawn, or the model is in state %d" % self.word("ffs_state"))
            if R.leg != leg0 or i == 1:
                legs.append((R.leg, cam))
            # (the table's own part is done at the frame's end, behind this stop: it is the last image's)
            leg = leg0 if i > 1 else 0
            did = struct.unpack("<5H", m.read(g.eat("ffs_did"), 10))
            got = self.byte("ffzq_leg"), self.word("ffs_hour"), self.word("ffs_done"), self.word("ffs_ask"), self.word("ffs_back"), did
            want = leg, 7 + leg, leg, leg, min(leg, 3), tuple(night[k] if k < leg else 0 for k in range(5))
            if got != want:
                self.fail(i, "the leg, the hour, jobs done, asked for, turn backs, counts are %s; the rule's %s" % (got, want))
            if i > 2 and ((self.word("ffs_t") - t0) & 0xFFFF, (self.word("ffs_phase") - ph0) & 0xFFFF) != (4, 4 * night[11]):
                self.fail(i, "the clock goes on by %d, the pendulum by %d" % (self.word("ffs_t") - t0, self.word("ffs_phase") - ph0))
            lit, gs = m.read(g.eat("ffzq_lit"), N["FFZL_N"]), m.read(g.eat("ffa_gs"), A["FFA_MAXG"])
            for k, gr in enumerate(R.groups):
                if gs[k] != (R.a + gr["phase"]) // gr["period"] % len(gr["steps"]):
                    self.fail(i, "group %s is at step %d" % (gr["name"], gs[k]))
                for x in gr["lamps"]:
                    seen.setdefault(x, set()).add(lit[x])
                    if R.lit[x] is not None and lit[x] != R.lit[x]:
                        self.fail(i, "lamp %d is %d, the rule's %d" % (x, lit[x], R.lit[x]))
            pg = R.words(0)[0]
            turned, was = (turned + 1 if pg == was else 0), pg
            page = SH.PAGE_ORDER[self.byte("ffzw_pg")]
            want = {"high": "atitle"}.get(R.pages[pg]["name"], R.pages[pg]["name"])           # (no game was played: no best)
            if turned > 2 and page != want:
                self.fail(i, "page %s, the rule's %s" % (page, want))
            if turned >= self.fps and turned % 5 == 0:
                a, b = self.words(want)
                on = m.read(g.vat("ffv_dbss"), 384)
                if any(on[r:r + 16] not in (a[r:r + 16], b[r:r + 16]) for r in range(0, 384, 16)):
                    self.fail(i, "a second after the turn the text layer is not the page %s" % want)
            self.late += s["per"] > refp * 5 // 2 and i > 3
            if obs is not None and st:
                if card == "herc" and self.pic.yoff is None:
                    self.pic.wrong(obs, self.pic.expect(st))
                w, q, _ = self.pic.judge(obs, s)
                if w:
                    w, q, _ = min((w, q, 0), self.pic.judge(obs, st), key=lambda v: v[0])
                    if w and card != "vga":
                        w = ffs1.boxes(self.pic, obs, st, s)
                glass += 1
                if w:
                    wrong += 1
                    if wrong <= 2:
                        g.shot("s4-%s-wrong%d.png" % (card, wrong))
                        self.fail(i, "the glass is not the picture: %d pixels (%d the other end's)" % (w, q))
            if i % 60 == 0 and i <= 480:
                g.shot("s4-attract-%s-%d.png" % (card, i // 60))
            older, st = st, s
        if images > 400:
            dark = [x for x in range(N["FFZL_N"]) if seen.get(x) != {0, 1}]
            if dark:
                self.fail(images, "lamps never both lit and dark: %s" % dark)
        print("  %s: %d images; legs begun %s; %d images' glass read, %d wrong; late %d" % (
            name, images, ", ".join("%d:00 at line %d" % (7 + a, b) for a, b in legs), glass, wrong, self.late))


def attract(card):
    with boot(card) as ui:
        ffe1.Game = Game
        g = ffe10.launch(ui, card)
        m = g.m
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_FINE"]]))      # (judged without the fine scroll: ffe1.py)
        print("==== %s: ESCAPEMENT's attract against esc/ATTRACT.md (the shipped engine)" % card)
        w, R = Show(g, card), Rule(card)
        if not w.byte("ffe_attr"):
            w.fail(0, "the game does not open in attract")
        ffe10.song(w, "at the launch, before the first frame")
        end = g.eat("..@ffe_t_end")
        m.bp_exec(end)
        leg = R.bottom // R.speed + R.hold
        w.run(R, 3 * leg, "from the launch")
        # --- a pause holds it
        keep = lambda: [w.word(n) for n in ("ffa_at", "ffe_cam", "ffs_t", "ffs_phase", "ffa_pgc")]         # noqa: E731

        def tap(key, n=8):
            m.key(key, down=True, up=False)
            for _ in range(4):
                ffe10.step(g)
            m.key(key, down=False, up=True)
            for _ in range(n):
                ffe10.step(g)
        tap("KeyP")
        a = keep()
        for _ in range(20):
            ffe10.step(g)
        if keep() != a:
            w.fail(0, "attract moves under a pause")
        tap("KeyP")
        if keep()[0] == a[0]:
            w.fail(0, "attract does not go on after the pause")
        # --- a game
        m.write(g.eat("ffs_score"), struct.pack("<I", 123450))
        m.key("Enter", down=True, up=False)
        k = 0
        while w.byte("ffe_attr") and k < 200:
            ffe10.step(g)
            k += 1
        m.key("Enter", down=False, up=True)
        for _ in range(3):
            ffe10.step(g)
        S = ffesc.sim(card)
        t = w.word("ffs_t")
        while S.t < t:
            S.step(0)
        fields = dict(did="5H", hour="H", done="H", ask="H", back="H", phase="H", score="I", night="H", drops="H", state="H", song="H", ball="H")
        got = {n: struct.unpack("<" + f, m.read(g.eat("ffs_" + n), struct.calcsize("<" + f))) for n, f in fields.items()}
        off = {n: (v, getattr(S, n)) for n, v in got.items() if list(v) != (getattr(S, n) if n == "did" else [getattr(S, n)])}
        if k >= 200 or off or any(m.read(g.eat("ffzq_lit"), N["FFZL_N"])) or w.byte("ffzq_on"):
            w.fail(0, "the game begun from attract has something of it: %d images, %s" % (k, off))
        print("  Enter: the game began %d images on; at step %d its state is a new game's" % (k, t))
        # --- its end: five seconds, and attract by itself, at seven o'clock
        m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_clip"), b"\0\0"); m.write(g.eat("ffs_state"), struct.pack("<H", A["FFST_OVER"]))
        k = 0
        while not w.byte("ffe_attr") and k < 2 * R.over + 200:
            ffe10.step(g)
            k += 1
        if not w.byte("ffe_attr") or abs(k - R.over) > 4:
            w.fail(0, "attract after a game: %d images, the rule's %d" % (k, R.over))
        w.run(R, 40, "after the game")
        print("  the game over: attract again after %d images" % k)
        ffe10.anykey(w)
        m.bp_exec()
        m.key("Escape")
        m.run()
    for b in w.bad:
        print("  WRONG  " + b)
    if w.late > 3 * leg // 100:
        print("  WRONG  %d late frames" % w.late)
    print("  %s: %s" % (card, "attract holds to the rule" if not w.bad else "%d THINGS WRONG" % len(w.bad)))
    return not w.bad and w.late <= 3 * leg // 100


# --------------------------------------------------------------------------
# the help pages
# --------------------------------------------------------------------------
class Help(ffe11.Help):
    def __init__(self, g):
        self.g, self.m, self.card = g, g.m, g.card
        f = (ffe1.B / "ESCAPE.FFT").read_bytes()
        for i in range(struct.unpack_from("<H", f, A["FFT_NCHUNK"])[0]):
            cid, _, fl, _, off, plen, ulen = struct.unpack_from("<BBBBIHH", f, A["FFT_DIR"] + A["FFD_SIZE"] * i)
            if cid == A["FFC_HELP"]:
                self.raw = bytes(ffe11.os88lz.decompress(f[off:off + plen], ffe11.os88lz.LZ4, ulen) if fl & A["FFDF_LZ4"] else f[off:off + plen])
        assert self.raw == SH.help_words(), "the file's pages are not ehelp.py's"
        self.eh = SH.module("ehelp", "ehelp.py")
        self.H = self.eh._ffhelp()
        self.d, self.pic, self.spr = self.H.decode(self.raw), Picture(self.card), T.sprites(self.card)
        n, at = self.raw[1], struct.unpack_from("<H", self.raw, 4)[0]
        self.looks = [self.raw[at + 5 * i:at + 5 * i + 5] for i in range(n)]
        self.tl, self.bad, self.times = {"vga": 640, "cga": 640, "herc": 1000}[self.card], [], []
        self.room = A["FFCV_FINE" + {"vga": "V", "cga": "C", "herc": "H"}[self.card]]
        self.tag = ""

    def table(self):
        """The table as the card holds it. The VGA's lines from HP_PAGE on are the page's own, and in no picture."""
        if self.card == "vga":
            p = np.array([np.frombuffer(b, np.uint8) for b in self.m.planes(0, 640 * 80)])
            return p.T.reshape(640, 320)
        return super().table()

    def dac(self):
        self.m.outb(0x3C7, 0)
        return np.array([[self.m.inb(0x3C9) & 63 for _ in range(3)] for _ in range(256)], np.uint8)

    def page(self, k):
        m = self.m
        got = m.read(self.g.at("ff_hpage"), 1)[0]
        if got != k:
            return self.fail("%s: page %d is up, not page %d" % (self.tag, got + 1, k + 1))
        d, look = self.d, self.looks[k]
        table = self.table()
        if self.card == "vga":                     # (its four colours are entries of the table's)
            r = self.H.render("vga", dict(d, colours=[(i, i, i) for i in range(4)]), k,
                              np.dstack([table, np.ones((640, 320), np.uint8), np.full((640, 320), 77, np.uint8)]), self.font())
            own = np.array([0] * 240 + list(look[1:]) + [0] * 12, np.uint8)
            want = np.where(r[..., 2] == 77, r[..., 0], own[240 + (r[..., 0] >> 2).clip(0, 3)])
        else:
            want = self.render(k, table, self.font())
        n = int((self.screen() != want).sum())
        m.advance(frames=2)
        obs = self.pic.observed(m)
        what = "%s, page %d" % (self.tag, k + 1)
        if n:
            self.fail("%s: %d pixels of the card's memory are not the reference's" % (what, n))
        if self.card == "vga":                     # THE COLOURS: every pixel's, as its end of the table has it
            end = {self.eh.LOW: "low", self.eh.TOP: "top"}[look[0] >> 4]
            o = np.stack([(obs >> 18) & 63, (obs >> 10) & 63, (obs >> 2) & 63], -1)[:200, :320].astype(np.uint8)
            ends, turn = self.pic.colours(self.g.state()["show"])
            exp = ends[end][want]
            for s, c, zone, fr in turn:
                q = (want >= s) & (want < s + c)
                if zone in (None, end) and q.any():
                    i = want[q] - s
                    exp[q] = min((f[i] for f in fr), key=lambda v: int((v != o[q]).sum()))
            off = int(((o != exp).any(-1) & ~((want >= 64) & (want < 80))).sum())
            if off:
                self.fail("%s: %d pixels are not in the colours of the %s end" % (what, off, end))
        else:
            h, w = want.shape
            y, x = self.hyx or (0, 0)
            if self.card == "herc" and self.hyx is None:
                self.hyx = y, x = min(((y, x) for y in range(obs.shape[0] - h + 1) for x in range(0, obs.shape[1] - w + 1, 8)),
                                      key=lambda p: int((obs[p[0]:p[0] + h:8, p[1]:p[1] + w] != want[::8]).sum()))
            off = int(((obs[y:y + h, x:x + w] != want) & (obs[y:y + h, x:x + w] != 9)).sum())
            if off:
                self.fail("%s: %d pixels of the glass are not the reference's" % (what, off))
        M.write_png_rgb(str(ffe1.OUT / ("help-esc-%s-%d.png" % (self.card, k + 1))), *m.fbuf())


def pages(card):
    with boot(card) as ui:
        g = Game(ui, card)
        g.start()
        m, h = g.m, Help(g)
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_FINE"]]))
        end, seen, bad = g.eat("..@ffe_t_end"), 0, 0
        import ffsp
        if m.read(g.vat("ffv_cov"), h.room) != bytes(ffsp.unpacked(card)[0]):
            h.fail("the module's map of the cover is not the file's, unpacked")

        def images(n):
            m.bp_exec(end)
            for _ in range(n):
                m.run()
                assert m.wait_stop(60) == "breakpoint"

        def still(x, y):                           # the ball stopped somewhere: a freeze
            m.pause()
            m.write(g.eat("ffs_x"), struct.pack("<iihh", x * 256, y * 307, 0, 0))
            for n, v in (("state", A["FFST_FREEZE"]), ("fz_st", 0), ("clip", 0), ("timer", 30000)):
                m.write(g.eat("ffs_" + n), struct.pack("<H", v))
            images(60)

        def attr():
            m.write(g.eat("ffn_done"), b"\1"); m.write(g.eat("ffs_state"), struct.pack("<H", A["FFST_OVER"])); m.write(g.eat("ffa_auto"), b"\1")
            m.write(g.eat("ffa_over"), struct.pack("<H", 1000)); m.write(g.eat("ffe_clip"), b"\xff")
            images(40)
            assert m.read(g.eat("ffe_attr"), 1)[0], "attract did not begin"
        for name, prep in (("a ball at the top", lambda: still(100, 80)), ("a ball at the foot, by the drain", lambda: still(160, 560)),
                           ("the view between the ends", lambda: still(140, 320)), ("attract", attr)):
            prep()
            h.tag, wrong = name, len(h.bad)
            h.to("..@ff_t_frame")
            s = dict(eng=m.read(g.ebase, g.e["ffe_end"]), mod=m.read(g.vbase, g.v["ffv_end"]), heap=h.heap(), st=g.state())
            if card == "vga":
                s["vram"] = h.vram()
            else:
                s["table"], s["stale"] = h.table(), 1
            m.bp_exec()
            m.key("KeyH", down=True, up=False)
            h.to(ffe11.HWAIT)
            h.release("KeyH")
            n = len(h.d["pages"])
            at = m.read(g.at("ff_hpage"), 1)[0]
            for k in range(n):
                h.to(ffe11.HWAIT)
                h.page((at + k) % n)
                if card == "vga" and name == "attract":        # THE COLOURS TURN while it stands (66.4)
                    c0 = h.dac()
                    for _ in range(40):
                        h.to(ffe11.HWAIT)
                    moved = [q for q, r in ffesc.runs_by_name().items() if r["kind"] == "cycle"
                             and (h.dac()[r["start"]:r["start"] + r["n"]] != c0[r["start"]:r["start"] + r["n"]]).any()]
                    if len(moved) < 5:
                        h.fail("page %d stands still: only %s turn" % ((at + k) % n + 1, moved))
                h.turn("ArrowRight" if k % 2 else "KeyM")
            h.turn("ArrowLeft")
            h.to(ffe11.HWAIT)
            h.page((at + n - 1) % n)
            m.key("KeyH", down=True, up=False)
            h.to("..@ff_t_frame")
            cov = g.v["ffv_cov"]
            if not s["mod"][g.v["ffv_cvmask"]]:    # (no cover: its map is never read, and is help's leavings)
                g.v["ffv_cov"] = g.v["ffv_end"]
            if card == "vga":
                same(h, s, "%s, after help" % name)
            else:
                h.same(s, "%s, after help" % name)
            g.v["ffv_cov"] = cov
            m.bp_exec()
            m.key("KeyH", down=False, up=True)
            m.pause()
            images(2)                              # (help puts the table on the glass, and the next image the ball: ffe11.py's played())
            r = ffs1.follow(g, h.pic, 40)
            seen, bad = seen + r[0], bad + r[1]
            print("     %s, %s: %s" % (card, name, "ok" if len(h.bad) == wrong and not r[1] else "WRONG"))
        print("==== %s: ESCAPEMENT's help: %d pages and round from 4 states, %s; %d looks after it, %d wrong" % (
            card, n, "all the reference's, each in its end's colours, and all as it was" if not h.bad else "%d WRONG" % len(h.bad), seen, bad))
    return not h.bad and not bad


def same(h, s, what):
    """ffe11's, on the VGA, where the runs of the end in view begin again with its bank (FLIPPER-SPEC 116.1)."""
    g = h.g
    keep, now = s["mod"], h.m.read(g.vbase, g.v["ffv_end"])
    b, marks = bytearray(keep), sorted(v for n, v in g.v.items() if "." not in n)
    for n in ("ffv_zrn", "ffv_zgw", "ffv_zsrc", "ffv_zleft", "ffv_now"):
        a = g.v[n]
        z = next(v for v in marks if v > a)
        b[a:z] = now[a:z]
    s["mod"] = bytes(b)
    h.same(s, what)
    s["mod"] = keep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--pages", action="store_true")
    ap.add_argument("--first", action="store_true")
    a_ = ap.parse_args()
    ffs1.build()
    if a_.first:
        ffe1.Game = Game
        sys.exit(0 if all([ffe10.first(c, "escape-t720.img", boot) for c in a_.cards]) else 1)
    sys.exit(0 if all([(pages if a_.pages else attract)(c) for c in a_.cards]) else 1)
