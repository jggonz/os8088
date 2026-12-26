#!/usr/bin/env python3
"""ESCAPEMENT's SHOW against its rule (FLIPPER-SPEC 115): what its displays say, which clip plays,
what is heard - image by image, over one long game.

    python3 tests/flipper/ffs3.py [vga|cga|herc ...] [--secs N]     # the displays and the sound
    python3 tests/flipper/ffs3.py cga --story                       # the game alone, on the host: what it meets
    python3 tests/flipper/ffs3.py --seq [fm|spk]                    # the bank and the songs on the guest's sequencer

docs/plans/floppy-flipper/esc/eshow.py is the rule, over esc/esim.py; tools/ffpages.py draws what
a page is to look like. The same keys go through both, and now and then the same words are written
into both models (STAGE), so that a game of some minutes meets every page, every clip and nearly every
sound. At every image:
  the text layer     each dot is the page's, of now or of one of the last few images (a page goes over in
                     as many images as the frames have time for: FLIPPER-SPEC 86); how many is counted
  the clip's layer   the clip that is to play, and its frame
  the glass          one look in some: the display in the view is the layer's dots
  the sound          what the engine hands the spine - the effect, its priority and strength, the sting, the cut,
                     the fitting - against EMUSIC.md's table, frame for frame
How the sequencer plays what it is handed is --seq's: the whole of its state at 250 frames of scripts with
every song in every fitting, against emusic.py's model.

FF_NOBUILD=1: build/fftest is there already. FF_SHOTS=1: a picture a page.
"""
import argparse
import os
import random
import struct
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
os.environ.setdefault("FF_TESTDIR", str(Path(__file__).resolve().parents[2] / "build/fftest"))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88marty as M      # noqa: E402
import ffe1                # noqa: E402
import ffs1                # noqa: E402  (describes the table)
import ffesc               # noqa: E402
import ffescshow as SH     # noqa: E402
import ffdmd               # noqa: E402
import ffpages             # noqa: E402

T, Game, boot, Picture = ffs1.T, ffs1.Game, ffs1.boot, ffs1.Picture
RATE, PER = T.RATES, 4
CODE = {v: k for k, v in SH.PAGE_VALUES.items()}
SEED = dict(vga=11, cga=11, herc=11)


def pack(dots):
    return ffdmd.pack([v for r in dots for v in r])


def donors(card):
    """{event, or event:argument: the ball - place and speed - an image before a game met it, loose, no flipper up by it}:
    a stage puts it there, and the same thing happens."""
    if card not in _DON:
        esim = ffesc.esim_()[0]
        S, got = ffesc.sim(card), {}
        P = SH.module("echecks", "echecks.py").Clumsy(S, 3, .1)
        want = {"HUNT", "RAIL", "UNDER", "ROUND", "STRIKE", "HOOT", "MOUSE", "BIRD", "OUTLANE", "DRAIN", "KEY:3", "KEY:4", "KEY:5", "CUP",
                "LEVER:0", "LEVER:1", "LEVER:2", "GRAB"}
        for i in range(200000):
            if S.state == esim.ST_OVER:
                S.reset()
            S.save_t, S.back, S.mid_t = 0, 0, 0
            S.bird_t, S.dest = 100, i >> 10 & 1
            far = all(abs(S.y - f["py"]) > 45 * 307 or not S.fp[j] for j, f in enumerate(S.FL))
            was = dict(x=S.x, y=S.y, vx=S.vx, vy=S.vy) if S.state == esim.ST_PLAY and far else None
            k = P.keys()
            for _ in range(PER):
                S.step(k)
                for v in S.ev if was else ():
                    for n in (esim.EV_NAMES[v >> 8], "%s:%d" % (esim.EV_NAMES[v >> 8], v & 255)):
                        if n in want and n not in got:
                            got[n] = was
            if len(got) == len(want):
                break
        _DON[card] = got
    return _DON[card]


_DON = {}


def stages(card):
    """[(second, the event the ball is put before or None, {field: value})]: what is written into both models, between two
    images - so that what takes a player a quarter of an hour is one shot away."""
    need = lambda n: ffesc.sim(card).K["NIGHTS"][n - 1][:5]       # noqa: E731
    a, b = need(1), need(3)
    less = lambda n, *w: [v - (i in w) for i, v in enumerate(n)]  # noqa: E731
    calm = dict(song=0, song_t=0, save_t=0, tilted=0, tilt_m=0, back=1, hoot_t=0, board_t=0, mid=0, mid_t=0, strokes=0, did=[0] * 5,
                done=0, hour=7, ask=0, levs=0, slip_t=0, night=1)
    st, t = [], 19.0

    def go(secs, to, **f):
        nonlocal t
        st.append((t, to, dict(calm, **f)))
        t += secs
    go(5, "LEVER:0", did=[0] * 5, levs=0)
    go(5, "LEVER:2", levs=0)
    go(7, "HOOT", did=[1, 0, 0, 1, 0])
    go(6.5, "LEVER:1")                                 # her rail: up it, and down at her trapdoor
    go(5, "RAIL", dest=1)
    go(5, "RAIL", dest=2)                              # ...and round the clock
    go(1.6, "HUNT", hunt=0, hunt_t=0)
    for n in (1, 2, 3, 4):
        go(1.6, "HUNT", hunt=n, hunt_t=60)
    go(3, "ROUND", did=[0] * 5)
    go(3, "STRIKE", did=[0] * 5)
    go(3, "UNDER", drops=0, mice_t=150)
    go(4, "BIRD", bird_t=100)
    for n in (3, 4, 5):
        go(1.2, "KEY:%d" % n, dest=n - 3)
    go(9, "GRAB", did=[0] * 5, pick=0, dest=0)         # a song chosen, played, and at its end
    go(7, None, song=2, song_t=25, did=[1, 1, 0, 1, 1])
    go(6, "DRAIN", save_t=60, ball=1, saved=0)         # given back
    go(5, "OUTLANE", save_t=60, saved=0)               # ...and caught by the cup
    go(7, "OUTLANE", back=2)                           # time turned back, out of it
    go(9, "GRAB", did=less(a, 2), done=4, hour=11, ask=2, pick=1, dest=0)      # the fifth job by the box: midnight
    for n in (0, 1, 2):
        go(2.5, "RAIL", mid=1, strokes=3 * n, stroke_t=0, mid_t=300)
    go(5, None, mid=1, mid_t=8)                        # ...missed
    go(8, "STRIKE", did=less(a, 4), done=4, hour=11, ask=4, song=0)            # and again
    for n in (5, 7, 11):                               # (not so many that what is hit meanwhile makes twelve before its time)
        go(2.2 if n < 11 else 10, "KEY:4", mid=1, mid_t=400, strokes=n, stroke_t=0)     # the twelfth: it runs
    go(9, "KEY:3", night=3, did=less(b, 0), done=2, hour=9, ask=0, back=2)            # (a job that hands nothing back)
    go(6, "CUP", slip_t=12, dest=2)
    go(3, "CUP", ask=2, turn=5.5)         # nothing to say: the turns, a second or so before each
    go(3, "CUP", ask=3, turn=5.5)
    go(3, "CUP", ask=2, turn=13.5)
    go(9, "GRAB", night=3, did=[0] * 5, ask=2, pick=0, dest=0)                 # a ball that wakes the music and does not end the job
    go(3, "CUP", night=3, did=less(b, 3), done=4, hour=11, ask=3, drops=0, mice_t=150)      # she asks for the mice, who are away
    go(5, "DRAIN", back=0, ball=1, saved=1)            # lost
    go(1, "CUP", ball=2, back=0)                       # shaken until it tilts
    st.append((t + 4, "DRAIN", {}))
    shake = (t, 4)
    t += 10
    go(17, "DRAIN", back=0, ball=3, score=268150)      # the game's end
    return st, shake, t


class Player:
    """Who waits at a game's start, and winds the shaft; then echecks.py's clumsy one, asked once an image, who loses their
    temper when told to."""

    def __init__(self, S, seed):
        self.S, self.a = S, SH.module("echecks", "echecks.py").Clumsy(S, seed, .1)
        self.n = self.since = 0

    def keys(self, sec, shake):
        self.n += 1
        k = [self.a.keys() for _ in range(PER)][-1]
        self.since = self.since + 1 if self.S.state == 1 else 0
        if self.since:                                 # (the opening's four pages, or half a second; then two thirds of a pull)
            at = self.since * PER / self.S.K["TENTH"] / 10 - (11 if sec < 15 else .5)
            k = 1 if 0 <= at < .6 else 0
        if shake[0] <= sec < shake[0] + shake[1] and self.n % 12 < 2:
            k |= (8, 16, 32)[self.n // 12 % 3]
        return k


def sounds():
    """(a row of sfx.map -> (its effect, a family's first argument), an effect -> its priority): eshow.py's."""
    k, bank, _, _, _ = SH.music()
    return {r[0]: (r[2], r[3]) for r in k.load_map(bank)}, {n: x.prio for n, x in bank.sfx.items()}


def story(card, secs=None, seed=None):
    """-> [an image: dict(keys, stage, state, page, both, clip, heard, evs)], and the canvases they name. `heard`: by which
    of the flippers are in the view, the guest's own camera's to say: (0 the pair at the foot, 1 the high one of the key's)."""
    esim = ffesc.esim_()[0]
    eshow = SH.module("eshow", "eshow.py")
    S, rate = ffesc.sim(card), RATE[card]
    show, P = eshow.Show(esim, S, rate, sounds()), Player(S, seed or SEED[card])
    blob = SH.pages_blob()
    clips = {n: ffdmd.load(SH.DIR / "clips" / (n + ".json"))[1] for n in SH.CLIPS}
    F, at, memo, out, over = [], {}, {}, [], 0
    plan, shake, t = stages(card)
    secs = secs or t
    stage = {int(s * rate / PER): dict(donors(card)[to] if to else {}, **f) for s, to, f in plan}

    def canvas(b):
        if b not in at:
            at[b] = len(F)
            F.append(b)
        return at[b]
    for i in range(int(secs * rate / PER)):
        f = stage.get(i)
        if f and "x" in f:
            S.loose(f["x"], f["y"], f["vx"], f["vy"])
        for n, v in (f or {}).items():
            if n == "ask":                         # (nothing is up that was said of the work before)
                show.turn, show.msg = 0, None
            if n == "turn":
                show.turn = int(v * rate)
            else:
                setattr(S, n, list(v) if isinstance(v, list) else v)
        if f and "night" in f:
            S.row = min(S.night, esim.NIGHTS) - 1
        keys, evs = P.keys(i * PER / rate, shake), []
        prev = show.prev
        for _ in range(PER):
            S.step(keys)
            show.step(keys)
            evs += S.ev
        im = show.image()
        page = im["page"]
        both = []
        for half in (True, False):
            val = {}

            def value(c):
                return val.setdefault(c, show.value(page, CODE[c]))
            key = (page, half, tuple(value(c) for c in used(blob, page)))
            if key not in memo:
                memo[key] = canvas(pack(ffpages.draw(blob, SH.PAGE_ORDER.index(page), value, half)))
            both.append(memo[key])
        clip = im["clip"]
        out.append(dict(keys=keys, down=keys & ~prev & 3, stage=f, state=(S.state, S.x, S.y, S.score) + tuple(S.did) + (S.ask, S.hour, S.done, S.night, S.back, S.song, S.pick, S.strokes), page=page, both=both, clip=clip,
                        dots=canvas(clips[clip[0]][clip[1]]) if clip else None, evs=evs, heard=show.heard(),
                        figures=list(val.items())))
        if S.state == esim.ST_OVER:
            over += 1
            if over > 15 * rate // PER:
                break
    return out, F


_USED = {}


def used(blob, page):
    """The codes a page shows: a drawing asks for each."""
    if page not in _USED:
        got = []
        for lit in (True, False):
            ffpages.draw(blob, SH.PAGE_ORDER.index(page), lambda c: got.append(c) or 1, lit)
        _USED[page] = sorted(set(got))
    return _USED[page]


def met(ims):
    """What a story has of pages, clips, sounds."""
    esim = ffesc.esim_()[0]
    ev, pages, clips, fx, mus = {}, {}, {}, {}, {}
    for im in ims:
        for v in im["evs"]:
            n = esim.EV_NAMES[v >> 8]
            ev[n] = ev.get(n, 0) + 1
        pages[im["page"]] = pages.get(im["page"], 0) + 1
        if im["clip"]:
            clips[im["clip"][0]] = clips.get(im["clip"][0], 0) + 1
        h = im["heard"]
        if h["fx"]:
            fx[h["fx"]] = fx.get(h["fx"], 0) + 1
        for k in ("sting", "cut"):
            if h[k]:
                mus[k + " " + h[k]] = mus.get(k + " " + h[k], 0) + 1
    return ev, pages, clips, fx, mus


def tell(card, secs, seed=None):
    ims, F = story(card, secs, seed)
    esim = ffesc.esim_()[0]
    ev, pages, clips, fx, mus = met(ims)
    _, bank, _, _, _ = SH.music()
    at = lambda i: "%.1f" % (i * PER / RATE[card])                # noqa: E731
    big = {"JOB", "MIDNIGHT", "RUNS", "MISSED", "GRAB", "SONG", "LOST", "SAVED", "TILT", "GAMEOVER", "TURNBACK", "SLIP", "LATCHED", "CAUGHT"}
    print("%s: %d images (%s s), %d canvases" % (card, len(ims), at(len(ims)), len(F)))
    print("  " + "  ".join("%s %s" % (at(i), esim.EV_NAMES[v >> 8]) for i, im in enumerate(ims) for v in im["evs"] if esim.EV_NAMES[v >> 8] in big))
    print("  pages never met: %s" % sorted(set(SH.PAGE_ORDER) - set(pages)))
    print("  clips never met: %s" % sorted(set(SH.CLIPS) - set(clips)))
    print("  events never met: %s" % sorted(set(esim.EV) - set(ev)))
    print("  effects never heard: %s" % sorted(set(bank.sfx) - set(fx)))
    print("  music: %s" % mus)


# --------------------------------------------------------------------------
# the guest
# --------------------------------------------------------------------------
class Rig:
    """A replay held image by image: tgo = 3, an input at a time (ffk2.py's displays())."""

    def __init__(self, ui, card):
        self.g = g = Game(ui, card)
        g.start()
        m = self.m = g.m
        g.setting("Digit1", T.A["FFS_RATE2"], False)
        m.pause()
        self.put("ffe_tn", b"\0\0"); self.put("ffe_tgo", b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec()
        # what a new game's hook does, which the test build's reset leaves (ffzw_new)
        n = g.e["ffzw_z1"] - g.e["ffzw_z0"]
        self.put("ffzw_z0", bytes(n))
        self.put("ffzw_m", b"\xff"); self.put("ffg_lit", b"\0"); self.put("ffe_fit", b"\0"); self.put("ffe_in", b"\0")
        self.put("ffe_ti", b"\0\0"); self.put("ffe_tn", struct.pack("<H", 255))
        self.konst = g.word(g.eat("ffe_l") + T.A["FFL_KONST"])
        self.end, self.heard = g.eat("..@ffe_t_end"), g.at("..@ff_t_heard")

    def put(self, n, b):
        self.m.write(self.g.eat(n), b)

    def w(self, n, k="H"):
        return struct.unpack("<" + k, self.m.read(self.g.eat(n), struct.calcsize("<" + k)))

    def stage(self, f):
        if "x" in f:                               # (ESim.loose's)
            self.put("ffs_state", b"\0\0"); self.put("ffs_clip", b"\0\0"); self.put("ffz_band", b"\0"); self.put("ffe_tjk", b"\1"); self.put("ffs_level", b"\0\0"); self.put("ffzw_clip0", b"\0")
        for n, v in f.items():
            if n == "ask":
                self.put("ffzw_turn", b"\0\0"); self.put("ffzw_m", b"\xff")
            if n == "turn":
                self.put("ffzw_turn", struct.pack("<H", int(v * RATE[self.g.card])))
                continue
            self.put("ffs_" + n, struct.pack("<%dH" % len(v), *v) if isinstance(v, list) else
                     struct.pack("<i", v) if n in ("score", "x", "y") else struct.pack("<H", v & 0xFFFF))
            if n == "drops":                       # (ffz_rows: no mouse, no cell of theirs to ask about)
                assert v == 0
                self.put("ffp_sg1", b"\0\0")
            if n == "night":
                self.put("ffz_night", struct.pack("<H", self.konst + T.A["FFQ_NIGHTS"] + T.A["FFZN_SIZE"] * (min(v, 6) - 1)))

    def image(self, keys):
        """One image: held at the frame's end, its registers for the sound."""
        m = self.m
        self.put("ffe_tin", bytes([keys] * 2)); self.put("ffe_ti", b"\0\0")
        m.run()
        assert m.wait_stop(60) == "breakpoint", "an image never ended (%s)" % m.status()


def show(card, secs):
    ims, F = story(card, secs)
    names = SH.PAGE_ORDER
    CL = {n: ffdmd.load(SH.DIR / "clips" / (n + ".json"))[1] for n in SH.CLIPS}
    k, bank, songs, _, _ = SH.music()
    fxn, song = list(bank.sfx), [s.id for s in songs]
    np = None
    with boot(card) as ui:
        r = Rig(ui, card)
        g, m = r.g, r.m
        pic = Picture(card)
        np = pic.np
        donors(card)
        bss, a = g.vat("ffv_dbss"), T.A
        most = RATE[card] // 8                     # (half a second, in images)
        see = lambda q: (np.frombuffer(q, np.uint8)[:, None] >> np.array([6, 4, 2, 0]) & 3).ravel()      # noqa: E731
        s0 = g.state()
        r.put("ffe_tin", bytes([ims[0]["keys"]] * 2)); r.put("ffe_tgo", b"\3")
        m.bp_exec(r.heard); m.run()                # (the frame that was under way: none of the game's)
        assert m.wait_stop(60) == "breakpoint"
        lag, pages, clips, cbad, hbad, off, hist, never, glass, was = {}, {}, {}, [], [], [], [], 0, [0, 0], None
        fx_met, mus_met, late, shot, before, waits, ages = {}, {}, [], {}, None, 0, [0] * 24
        view = pic.d["view"]
        yk = struct.unpack("<I", T.desc_chunk(card)[a["FFP_YK"]:a["FFP_YK"] + 4])[0]
        pivots = [(f["py"] >> 8) * yk >> 16 for f in ffesc.esim_()[1]["flippers"]]
        near = 0
        cam = r.w("ffe_cam")[0]
        desc = ffesc.card_desc(card)
        line = (desc["disp"][1][1] + (72 if card == "herc" else 48) // 2 - view + desc["rowl"] - 1) // desc["rowl"] * desc["rowl"]
        box, turned, met_, fell = None, [], 0, []       # (the view at the music box: its way to the line, then nothing till the ball is in the zone)
        for i, im in enumerate(ims):
            if im["stage"]:
                r.stage(im["stage"])
            m.bp_exec(r.end)
            r.image(im["keys"])
            state = r.w("ffs_state") + r.w("ffs_x", "ii") + r.w("ffs_score", "i") + r.w("ffs_did", "5H") + sum(
                (r.w("ffs_" + n) for n in ("ask", "hour", "done", "night", "back", "song", "pick", "strokes")), ())
            if state != im["state"]:
                off.append(i)
                if len(off) == 1:
                    print("     THE GAMES PART at image %d: the model's %s, the guest's %s" % (i, im["state"], state))
                if len(off) > 20:
                    break
            clip = m.read(g.eat("ffe_clip"), 1)[0]
            on, over = m.read(bss, 384), m.read(bss + 384, 384)
            # --- the words
            hist = (hist + [im])[-41:]
            lag_ = None
            if on in (F[im["both"][0]], F[im["both"][1]]):
                lag_ = 0
            else:
                left, todo = see(on), np.ones(1536, bool)
                for n, h in enumerate(reversed(hist)):
                    todo &= (see(F[h["both"][0]]) != left) & (see(F[h["both"][1]]) != left)
                    if not todo.any():
                        lag_ = n
                        break
            lag[lag_] = lag.get(lag_, 0) + 1
            if lag_ is None:
                never += 1
                if str(i) in os.environ.get("FF_DOTS", "").split(","):
                    f = lambda q: ["".join(" .+#"[q[16 * r_ + c // 4] >> (6 - 2 * (c % 4)) & 3] for c in range(64)) for r_ in range(24)]      # noqa: E731
                    print("     %s\n%s" % (im["figures"], "\n".join("       |%s|%s|" % v for v in zip(f(on), f(F[im["both"][0]])))))
                if never <= 3:
                    print("     image %d: the layer has dots of no page of the last forty images (%s; the guest's %s, clip %d)" % (
                        i, im["page"], names[min(m.read(g.eat("ffg_pg"), 1)[0], len(names) - 1)], clip))
            else:
                p = hist[-1 - lag_]["page"]
                pages[p] = pages.get(p, 0) + 1
            if lag_ is None or lag_ > most:
                late.append((i, im["page"], lag_))
            # --- the clip
            if im["clip"] or clip != 0xFF:
                want = [h for h in hist[-3:] if h["clip"]]
                may = [F[h["dots"]] for h in want]
                if im["clip"] and im["clip"][0] == "back":     # (a turn of the loop is so many steps and a part of one: a frame may
                    may.append(CL["back"][(im["clip"][1] + 1) % 11])      # come that part of a step sooner)
                if clip == 0xFF or over not in may:
                    fr = [n for n, d in enumerate(CL[SH.CLIPS[clip]]) if d == over] if clip != 0xFF else []
                    cbad.append((i, im["clip"], None if clip == 0xFF else (SH.CLIPS[clip], fr)))
                else:
                    clips[SH.CLIPS[clip]] = clips.get(SH.CLIPS[clip], 0) + 1
            # --- the glass, one look in five: a display that stands
            sp = m.read(bss + 768, 48) if clip == 0xFF and not m.read(g.vat("ffv_dnone"), 1)[0] else b"\xff" * 48
            ages = [ages[q] + 1 if sp[2 * q + 1] != 0xFF else 0 for q in range(24)]
            waits += max(ages) > most
            if i % 5 < 2:
                st = g.state()
                now = (on if clip == 0xFF else over, clip, st["cam"], m.read(g.vat("fd_nd"), 1)[0], m.read(g.vat("ffv_dcur"), 1)[0], m.read(g.vat("ffv_dnone"), 1)[0])
                if i % 5 and now == was and not now[3] and not now[5]:
                    bad = look(pic, g, m, card, st, now)
                    if bad is not None:
                        glass[0] += 1
                        glass[1] += bad > 0
                        if bad and glass[1] <= 3:
                            g.shot("s3-%s-glass%d.png" % (card, glass[1]))
                            print("     THE GLASS at image %d (%s): %d of the display's dots are not the layer's" % (i, im["page"], bad))
                was = now
            if im["page"] != before and im["page"] not in shot and not im["clip"]:
                shot[im["page"]] = i + 10
            before = im["page"]
            if os.environ.get("FF_SHOTS") and (i in shot.values() or im["clip"] and im["clip"][1] in (0, 8, 20)):
                g.shot("s3-%s-%s.png" % (card, "%s%d" % im["clip"] if im["clip"] else im["page"]))
            # --- the sound
            m.bp_exec(r.heard); m.run()
            assert m.wait_stop(60) == "breakpoint"
            q = m.regs()
            fx, bh, sting, cut = q["bx"] & 255, q["bx"] >> 8 & 255, q["si"] & 255, q["si"] >> 8 & 255
            got = dict(fx=None if fx == 0xFF else fxn[fx], prio=bh & 7 if fx != 0xFF else 0, strength=(bh >> 3) * 4 if fx != 0xFF else 0,
                       sting=None if sting == 0xFF else song[sting],
                       cut=None if cut == 0xFF else "stop" if cut & 31 == 31 else song[cut & 31] + " now" * bool(cut & a["FFUC_NOW"]), fit=q["ax"] >> 8 & 255)
            want = dict(im["heard"])
            seen = [0 < y - cam < view for y in pivots]        # (one key is two flippers: whose sound is the view's to say)
            for n_, o_, lo, hi in (("flipl", "fliptop", 0, 2), ("flipr", "flipclaw", 1, 3)):
                if want["fx"] == n_ and not seen[lo] and seen[hi]:
                    want["fx"] = o_
            want["strength"] -= want["strength"] % 4   # (it goes in quarters)
            # THE MUSIC BOX (esc/ROUND7.md, 7.1): ONE move to its line, and there the view stands till the ball it threw out is in the zone
            c0, cam = cam, r.w("ffe_cam")[0]
            st_ = state[0]
            if im["stage"]:
                box = None
            if st_ == 6:                               # (ST_BOX itself, not a stop over it)
                if box is None:
                    box = [line - c0, None]
                    met_ += 1
                if cam != c0 and (cam - c0) * (line - c0) <= 0 or c0 == line and cam != c0:
                    turned.append((i, c0, cam))
            elif box is not None and st_ == 0:
                if box[1] is None:
                    box[1] = i
                on_ = r.w("ffe_bcy", "h")[0] - cam
                if on_ >= 0 and len(box) == 2:
                    fell.append(i - box[1])
                    box.append(0)
                if cam < c0 or cam > c0 and on_ < desc["zt"] - 8:
                    turned.append((i, c0, cam))
                if on_ >= desc["zt"] or i - box[1] > T.FPS[card] // 2:
                    box = None
            elif st_ != 7:
                box = None
            if want != got and not off:
                differ = {k_: (want[k_], got[k_]) for k_ in want if want[k_] != got[k_]}
                if set(differ) <= {"fx", "prio"} and "railjoint" in (want["fx"], got["fx"]):
                    near += 1                      # (looked for once an image: beside another, or its first step)
                else:
                    hbad.append((i, differ))
            if got["fx"]:
                fx_met[got["fx"]] = fx_met.get(got["fx"], 0) + 1
            for q_ in ("sting", "cut"):
                if got[q_]:
                    mus_met[q_ + " " + got[q_]] = mus_met.get(q_ + " " + got[q_], 0) + 1
        m.bp_exec()
        s1 = g.state()
    lost = {q: v for q, v in sorted(lag.items(), key=lambda v: (v[0] is None, v[0] or 0))}
    n = len(ims)
    print("==== %s: %d images of one game, the rule's and the guest's (%d of the model apart); %d frames, %d late" % (
        card, n, len(off), s1["frames"] - s0["frames"], s1["miss"] - s0["miss"]))
    print("     the words: %d pages of %d met; behind by so many images: %s; over half a second %d: %s; a row in the view waits over "
          "half a second in %d" % (len(pages), len(names), lost, len(late), late[:12], waits))
    print("     never met: %s" % ", ".join(sorted(set(names) - set(pages))))
    print("     the clips: %s; %d images not the rule's%s" % (clips, len(cbad), ": %s" % cbad[:12] if cbad else ""))
    print("     the music box: line %d of the view, %d times; %d images moved another way%s; the ball thrown out is in the view after %s images" % (
        line, met_, len(turned), " (image, from, to): %s" % turned[:8] if turned else "", sorted(fell)))
    print("     the glass: %d looks at a display that stands, %d not the layer's" % tuple(glass))
    print("     the sound: %d frames not the rule's, %d with a joint of the rail beside another sound%s; %d effects of %d heard, and %s" % (
        len(hbad), near, " (the rule's, the guest's): %s" % hbad[:8] if hbad else "", len(fx_met), len(fxn), mus_met))
    print("     never heard: %s" % ", ".join(sorted(set(fxn) - set(fx_met))))
    return (not off and not hbad and not turned and met_ and len(cbad) <= 3 and not glass[1] and glass[0] > 60
            and len(late) <= n // 150 and never <= 2 and len(clips) == len(SH.CLIPS) and len(pages) >= 40)


def look(pic, g, m, card, st, now):
    """The display in the view against the layer: dots that differ, or None - too little of it in view, or the ball by it."""
    np = pic.np
    obs = pic.observed(m)
    if card == "herc" and pic.yoff is None:
        pic.wrong(obs, pic.expect(st))
    y0, x0 = pic.yoff if card == "herc" and pic.yoff is not None else (0, 0)
    n, px = (72, 8) if card == "herc" else (48, 4)
    bx, by = pic.d["disp"][now[4]]
    top = st["cam"]
    a, b = max(by - top, 0), min(by + n - top, pic.d["view"])
    if b - a < 8 or not (st.get("hide") or not by - 40 < st["by"] < by + n + 40):
        return None
    want = np.array(ffdmd.render(card, now[0], m.read(g.vat("ffv_dmode"), 1)[0], 80 if card == "vga" else 0), dtype=np.uint8)[a + top - by:b + top - by]
    o = obs[y0 + a:y0 + b, x0 + bx * px:x0 + bx * px + want.shape[1]]
    if card == "vga":                              # (an index is one colour, and two are two)
        cols = {int(v): set(int(q) for q in o[want == v].ravel()) for v in np.unique(want)}
        return sum(len(v) != 1 for v in cols.values()) + (len(set(map(frozenset, cols.values()))) != len(cols))
    w = (o != want) & (o != 9)
    if w.any() and os.environ.get("FF_DOTS"):
        ys, xs = np.nonzero(w)
        print("      dots x %s, rows %s: %s for %s" % (sorted(set(xs.tolist()))[:9], sorted(set(ys.tolist()))[:9], o[w][:6], want[w][:6]))
    return int(w.sum())


# --------------------------------------------------------------------------
# the rule against the web page's, in node
# --------------------------------------------------------------------------
NODE = r"""
"use strict";
const fs = require("fs"), [web, inp, out] = process.argv.slice(2);
let D;
globalThis.window = globalThis;
globalThis.Flip = {data: (id, d) => { D = d; }, table: () => {}};
for (const f of ["../sim/ffsim.js", "shell/kit.js", "shell/board.js", "../../../flipper-page/escapement.js"]) (0, eval)(fs.readFileSync(require("path").join(web, f), "utf8"));
(async () => {
  const I = JSON.parse(fs.readFileSync(inp)), g = await globalThis.Escapement.Game.load(D);
  let told = [];
  g.sound = (...m) => told.push(m);
  if (globalThis.FlipBoard) g.board = new globalThis.FlipBoard();
  g.reset(false);                                  // (a game at once, and not the show it opens with)
  told = [];
  const S = g.S, res = [];
  for (const im of I) {
    const f = im.stage;
    if (f) {
      if ("x" in f) S.loose(f.x, f.y, f.vx, f.vy);
      for (const n in f) if (n === "turn") g.turn = f.turn; else { if (n === "ask") { g.turn = 0; g.msg = null; } if (n === "score") { g.best = f.score; g.beaten = true; } S[n] = Array.isArray(f[n]) ? f[n].slice() : f[n]; }
      if ("night" in f) S.row = Math.min(S.night, 6) - 1;
    }
    told = [];
    g.run((4 + 1e-9) / 140, im.keys);
    g.drawDots();
    let h = "";
    for (let q = 0; q < 1536; q += 4) h += String.fromCharCode(48 + (g.dots.d[q] << 6 | g.dots.d[q + 1] << 4 | g.dots.d[q + 2] << 2 | g.dots.d[q + 3]));
    res.push({page: g.page, told, d: h, s: [S.state, S.x, S.y, S.score]});
  }
  fs.writeFileSync(out, JSON.stringify(res));
})().catch(e => { console.error(e); process.exit(1); });
"""


def page():
    """The story at the page's 140 steps a second, played by esim.js under web/tables/escapement/table.js: every image's dots,
    clip and sounds against eshow.py's."""
    import json
    import subprocess
    import tempfile
    ims, F = story("vga")
    _, bank, _, _, _ = SH.music()
    fxn = list(bank.sfx)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "p.js").write_text(NODE)
        (d / "in.json").write_text(json.dumps([dict(keys=im["keys"], stage=im["stage"]) for im in ims]))
        subprocess.run(["node", str(d / "p.js"), str(SH.DIR.parent / "web"), str(d / "in.json"), str(d / "out.json")], check=True)
        got = json.loads((d / "out.json").read_text())
    bad, near, pages, sounds = [], {}, {}, 0
    for i, (im, q) in enumerate(zip(ims, got)):
        if q["s"] != list(im["state"][:4]):
            bad.append((i, "the model's part", q["s"], im["state"][:4]))
            break
        dots = bytes(ord(c) - 48 for c in q["d"])
        name = "clip " + im["clip"][0] if im["clip"] else im["page"]
        want = [F[im["dots"]]] if im["clip"] else [F[b] for b in im["both"]]
        pages[name] = pages.get(name, 0) + 1
        px = lambda b: [v >> k & 3 for v in b for k in (6, 4, 2, 0)]      # noqa: E731
        off = min(sum(a != b for a, b in zip(px(dots), px(w))) for w in want)
        if q["page"] == name and off:
            near[name] = max(near.get(name, 0), off)
        if q["page"] != name or off > 6:           # (a bar's end: the page's length is not a whole dot's)
            bad.append((i, "the display", (q["page"], off), name))
        h, t = im["heard"], q["told"]
        fx = [fxn[m[1]] for m in t if m[0] == "fx"]
        mine = [h["fx"]] if h["fx"] else []
        # (which of a key's two flippers is heard is the camera's, and a game's is not a page's)
        same = {"flipl": 0, "fliptop": 0, "flipr": 1, "flipclaw": 1}
        if [same.get(v, v) for v in fx] != [same.get(v, v) for v in mine]:
            bad.append((i, "the effect", fx, mine))
        st = [m[1] for m in t if m[0] == "sting"]
        cut = [("stop" if m[1] is None else m[1]) + (" now" if m[0] == "cut" and m[1] == "midnight" else "") for m in t if m[0] in ("cut", "song")]
        fit = [m[3] for m in t if m[0] == "cut"] + [m[1] for m in t if m[0] == "fit"]
        if h["cut"] == "midnight now":               # (it is cut in at once, over the sting of the job that brought it)
            st = []
        if st[-1:] != ([h["sting"]] if h["sting"] else []) or cut[-1:] != ([h["cut"]] if h["cut"] else []) or fit and fit[-1] != h["fit"]:
            bad.append((i, "the music", (st, cut, fit), (h["sting"], h["cut"], h["fit"])))
        sounds += bool(fx or st or cut)
    print("==== the rule against the web page's own, 140 steps a second: %d images, %d pages and clips, %d images with a sound; %d not the same"
          % (len(got), len(pages), sounds, len(bad)))
    print("     a page's dots otherwise, at most: %s" % near)
    for b in bad[:12]:
        print("     image %d, %s: the page's %s, the rule's %s" % b)
    return not bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--secs", type=float, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--story", action="store_true")
    ap.add_argument("--page", action="store_true", help="the rule against the web page's, in node; no emulator")
    a_ = ap.parse_args()
    if a_.page:
        SH.selfcheck()
        sys.exit(0 if page() else 1)
    if a_.story:
        for c in a_.cards:
            tell(c, a_.secs, a_.seed)
        sys.exit(0)
    ffs1.build()
    sys.exit(0 if all([show(c, a_.secs) for c in a_.cards]) else 1)
