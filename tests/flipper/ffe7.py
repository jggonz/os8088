#!/usr/bin/env python3
"""Floppy Flipper, E8: WHICH MUSIC PLAYS IN EACH STATE (FLIPPER-SPEC 28), and
what the display and the lamps do with it.

    python3 tests/flipper/ffe7.py [cga|vga|herc|fm ...] [--only music|pause]
    python3 tests/flipper/ffe7.py --only refuse      (the memory refusal, 256KB)

The game is driven through its states and at each the sound module's own
state is read - the song playing ([fs_mseg]), whether it is a sting ([fs_stg]),
what follows a sting ([fs_cseg]), a cut waiting for its bar ([fs_nfl],
[fs_nseg]), the held song ([fs_hseg]) - together with every call the spine
made of fs_sfx, fs_sting, fs_cut, fs_back and fs_song, with its registers:

    the first frame; a ball served and plunged; a lock; each of the five
    modes starting and ending; a lock taken in the middle of a mode; a mode
    replaced by a mode; the Gravity Shift jackpot; the Singularity; a drain;
    a drain in the middle of a mode; game over and the attract loop; a new
    game; the pause.

HOW A STATE IS REACHED. The guest is the TEST engine (make FFTEST=1). The
rules' own words are written from here (a lock lit, the hole open, the mode's
clock at its last steps) and the ball is put where the event happens - at the
hole's mouth, in the drain - with [ffe_tjk] set, which makes the engine forget
what the physics remembered of the ball's old place (ffe_tmoved). The event
itself is then the model's own: the physics captures the ball, the rules
award, the engine's frame hands the spine the effect, the sting and the song
the state wants. The hole's hold is made long (the table's constant, in the
guest) so a state stands still while it is read. FFEV_JACKPOT is reached this
way for the first time: no replay ever raised it.

`fm` is the Hercules machine with a Sound Blaster (the AdLib arm); it also
prices fs_pause's batch. Run by hand; it boots MartyPC. Not a suite row.
"""
import argparse
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffmusic             # noqa: E402

T = ffe1.T
A = T.A
HZ = M.GUEST_HZ
MACHINE = dict(ffe1.MACHINE, fm="os8088_5150_herc_sb_gla")
CARD = {"fm": "herc"}
STEM = [f.rsplit(".", 1)[0] for f in ffmusic.SONGS]
MAIN = "eh3"
MODE_SONG = ["mdilate", "mgravity", "mlights", "mhawking", "mspag"]
FSC_BAR, FSC_HOLD = 1, 2


class Run:
    def __init__(self, g, card):
        self.g, self.m, self.card = g, g.m, card
        self.ok = []
        m = self.m
        m.pause()
        segs = struct.unpack("<%dH" % A["FFU_MAXSONG"], m.read(g.at("ff_songs"), 2 * A["FFU_MAXSONG"]))
        self.song = {s: STEM[i] for i, s in enumerate(segs[:len(STEM)]) if s}
        self.song[0] = "-"
        self.fx = list(ffmusic.parse_bank().sfx)
        self.calls = {g.at("..@ff_t_sfx"): "sfx", g.at("fs_sting"): "sting", g.at("fs_cut"): "cut",
                      g.at("fs_back"): "back", g.at("fs_song"): "song"}
        # the hole's hold made long, so a state stands while it is read
        m.write(g.eat("ffq") + A["FFQ_HOLE_HOLD"], struct.pack("<H", 30000))
        self.hole = m.read(g.eat("ffo") + A["FFO_HOLE_X"], 8)
        self.rate = T.RATES[card]
        # (everything slow on the host is worked out HERE, with the guest
        # stopped: its clocks run while the host thinks, and a mode is 20 s)
        self.mood = [i for i, f in enumerate(T.sprites(card)) if f["drv"][0] == "MOOD"]
        self.place = {n: region_place(n) for n in ("DRAIN", "FOOT_L", "FOOT_R")}
        m.run()

    # --- reading ---------------------------------------------------------------
    def w(self, name, spine=False):
        return self.g.word(self.g.at(name) if spine else self.g.eat(name))

    def b(self, name, spine=False):
        return self.m.read(self.g.at(name) if spine else self.g.eat(name), 1)[0]

    def music(self):
        g = self.g
        name = lambda v: self.song.get(v, "?%04x" % v)             # noqa: E731
        nfl = self.b("fs_nfl", True)
        return dict(play=name(self.w("fs_mseg", True)), sting=self.b("fs_stg", True),
                    live=self.b("fs_live", True), after=name(self.w("fs_cseg", True)),
                    wait=name(self.w("fs_nseg", True)) if nfl & 0x80 else None,
                    held=name(self.w("fs_hseg", True)), want=STEM[self.b("ff_muscur", True)],
                    cutin=self.b("ff_cutin", True))

    def say(self, what, v, got=None):
        self.ok.append((what, bool(v)))
        print("     %-66s %s%s" % (what, "yes" if v else "NO", "" if v or got is None else "   <- %s" % (got,)))

    # --- driving ---------------------------------------------------------------
    def frame(self):
        """Stopped at the start of a frame: the model is between two steps."""
        self.g.stop(self.g.eat("..@ffe_t_keys"))
        self.m.bp_exec()

    def poke(self, **words):
        for k, v in words.items():
            self.m.write(self.g.eat("ffs_" + k), struct.pack("<H", v))

    def ball_to(self, xy, vy=0):
        """The ball put somewhere, at a frame's start (ffe_tmoved)."""
        g, m = self.g, self.m
        m.write(g.eat("ffs_x"), xy + struct.pack("<hhHH", 0, vy, 0, A["FFST_PLAY"]))
        m.write(g.eat("ffe_tjk"), b"\1")

    def until(self, cond, what, limit=40.0):
        try:
            M.until(self.m, lambda _: cond(), what, poll=0.05, limit=limit)
            return True
        except M.MartyError as e:
            print("       (waited for %s: %s)" % (what, str(e).splitlines()[0][:90]))
            return False

    def traced(self, cond, what, limit=40.0):
        """Run until cond, recording the spine's sound calls. -> [(call, value...)]"""
        g, m = self.g, self.m
        with M.bp_trace(m, *self.calls, regs=True) as tr:
            ok = tr.until(cond, what, limit, required=False)
            time.sleep(0.15)                     # (the frame's own calls, to its end)
        if not ok:
            print("       (waited for %s and it did not come)" % what)
        out = []
        for h in tr.hits:
            r, n = h.get("regs", {}), self.calls[h["addr"]]
            ax, dx = r.get("ax", 0), r.get("dx", 0)
            if n == "sfx":
                out.append(("sfx", self.fx[ax & 255] if (ax & 255) < len(self.fx) else ax & 255, ax >> 8))
            elif n == "back":
                out.append(("back", ax & 255))
            elif n == "cut":
                out.append(("cut", self.song.get(dx, "?"), ax & 255))
            else:
                out.append((n, self.song.get(dx, "?")))
        return out

    def capture(self, what, **words):
        """The ball into the hole with the rules' words as given: the model's
        own capture and award, on the first step after. -> the sound calls of
        the frames around it; [self.s0] is the score before."""
        self.frame()
        self.poke(**words)
        self.s0 = self.score()
        t0 = self.w("ffs_t")
        self.ball_to(self.hole)
        calls = self.traced(lambda: (self.w("ffs_t") - t0) & 0xFFFF >= 2 and self.w("ffs_state") == A["FFST_HOLE"],
                            "the hole to take the ball (%s)" % what)
        self.frame()
        self.poke(hole_serve=0)                  # (a lock serves the ball again: not here)
        self.m.run()
        return calls

    def drain(self, place, what, state, **words):
        """The ball into the drain with the ball saver off: the model's own."""
        self.frame()
        self.poke(save_t=0, **words)
        self.ball_to(place, vy=128)
        return self.traced(lambda: self.w("ffs_state") == state, what, 15)

    def score(self):
        return struct.unpack("<I", self.m.read(self.g.eat("ffs_score"), 4))[0]

    def settle(self, song, what, secs=7.0):
        """The music comes to rest on `song`: playing, no sting, nothing waiting."""
        ok = self.until(lambda: (lambda u: u["play"] == song and not u["sting"] and u["wait"] is None)(self.music()),
                        "%s playing" % song, secs)
        self.say(what, ok, self.music())

    def has(self, calls, *want):
        return all(any(c[:len(wv)] == wv for c in calls) for wv in want)


def region_place(name="DRAIN"):
    """A free place in one of the table's regions (the drain, an orbit's
    foot): 16.8 square units, as the model keeps the ball."""
    _, t = T.simmods()
    reg, m0 = t["data"]["regions"], t["data"]["map0"]
    rid = t["regions"][name]
    cells = [(i % 80, i // 80) for i, v in enumerate(reg) if v == rid]
    cells = [(cx, cy) for cx, cy in cells
             if all(m0[(2 * cy + j) * 160 + 2 * cx + i] == 0 for i in range(-4, 6) for j in range(-4, 6)
                    if 0 <= 2 * cx + i < 160 and 0 <= 2 * cy + j < 300)]
    assert cells, "no free cell in the region %s" % name
    mx, my = sum(c[0] for c in cells) / len(cells), sum(c[1] for c in cells) / len(cells)
    cx, cy = min(cells, key=lambda c: (c[0] - mx) ** 2 + (c[1] - my) ** 2)
    x, line = cx * 4 + 2, cy * 4 + 2
    return struct.pack("<ii", x << 8, int(line * 1.2 * 256))


def music(card):
    with os88ui.boot("build/os8088-360.img", apps=str(ffe2.TEST / "flipper360.img"),
                     machine=MACHINE[card], quick=True) as ui:
        g = ffe1.Game(ui, CARD.get(card, card))
        g.start()
        R = Run(g, CARD.get(card, card))
        m, say = R.m, R.say
        print("==== %s: the music by state (the arm open: %d - 1 the speaker, 2 the AdLib)"
              % (card, R.b("fs_arm", True)))
        m.advance(frames=20)
        m.run()
        u = R.music()
        say("the first frame: the table's song", u["play"] == MAIN and u["live"] and not u["sting"], u)

        # --- a ball served and plunged ------------------------------------------
        m.pause()
        ffe6_tap(m, "Space", 0.7, 0.2)
        m.run()
        R.until(lambda: R.w("ffs_gate") == 0 and R.w("ffs_state") == A["FFST_PLAY"], "the ball to leave the lane", 20)
        u = R.music()
        say("a ball in play: the table's song still", u["play"] == MAIN and not u["sting"] and not u["cutin"], u)

        # --- a lock ---------------------------------------------------------------
        c = R.capture("a lock", lock_lit=1, locks=0, hole_lit=0, mode=0, mode_t=0)
        u = R.music()
        say("a lock: the lock's effect and its sting over the song",
            R.has(c, ("sfx", "lock"), ("sting", "slock")) and u["sting"] and u["play"] == "slock"
            and u["after"] == MAIN, (c, u))
        say("...its words and its clip", R.b("ffe_msg") != 0xFF and
            (R.b("ffe_clipw") == T.CLIPS.index("lock") or R.b("ffe_clipon")), (R.b("ffe_msg"), R.b("ffe_clipw")))
        R.settle(MAIN, "...and the table's song again after it")

        # --- each mode starts and ends ------------------------------------------
        for mode in range(1, 6):
            song = MODE_SONG[mode - 1]
            c = R.capture("mode %d" % mode, lock_lit=0, hole_lit=1, next_mode=mode, mode=0, mode_t=0)
            u = R.music()
            say("mode %d starts: its effect, the start's sting, a cut to %s held" % (mode, song),
                R.has(c, ("sfx", "mode"), ("sting", "sstart"), ("cut", song, FSC_BAR | FSC_HOLD))
                and u["play"] == "sstart" and u["after"] == song and u["held"] == MAIN, (c, u))
            R.settle(song, "...%s plays when the sting ends" % song)
            lit = m.read(g.eat("ffe_lit"), A["FFJ_NLAMP"])
            say("...the mode's lamp is lit and the display's clock runs",
                lit[26 + mode] == 1 and R.w("ffe_dbar") > 0, (lit[27:32], R.w("ffe_dbar")))
            if mode == 3:
                # LIGHTS OUT is a mood (FLIPPER-SPEC 32): the table's colours dim
                mood = R.mood
                if mood:
                    ok = R.until(lambda: g.word(g.eat("ffe_pose") + 2 * mood[0]) == 1, "the mood asked for", 3)
                    if R.card == "vga":
                        ok = ok and R.until(lambda: m.read(g.vat("ffv_mood"), 3) == bytes([1, 64, 64]),
                                            "the palette's 64 colours dimmed", 3)
                    m.advance(frames=6); m.run()
                    g.shot("e8-%s-lightsout.png" % card)
                    say("Lights Out: the table's mood is asked for%s"
                        % (" and its 64 colours are written dim" if R.card == "vga" else ""), ok)
                else:
                    print("     (this card has no mood: nothing to dim)")
            if mode == 2:
                # THE JACKPOT that is not the Singularity's: the Gravity Shift hole
                c = R.capture("the Gravity Shift jackpot", lock_lit=0, hole_lit=0)
                u = R.music()
                s0, s1 = R.s0, R.score()
                say("the jackpot (FFEV_JACKPOT, 1): 10,000, its effect and its sting",
                    s1 - s0 == 10000 and R.has(c, ("sfx", "jackpot"), ("sting", "sjackpot"))
                    and u["play"] == "sjackpot" and u["after"] == song, (s1 - s0, c, u))
                say("...its lamp flashes, its words and its clip are asked for",
                    R.b("ffe_flon") is not None and m.read(g.eat("ffe_flon") + 43, 1)[0] == 1
                    and (R.b("ffe_clipw") == T.CLIPS.index("jackpot") or R.b("ffe_clipon")),
                    (m.read(g.eat("ffe_flon") + 43, 1)[0], R.b("ffe_clipw"), R.b("ffe_clipon")))
                R.until(lambda: R.b("ffe_clipon") == 1, "the jackpot's clip to start", 8)
                say("...the clip plays (the camera on the display's framing)",
                    R.b("ffe_clipon") == 1 and R.w("ffe_cam") == R.w("ffe_goal"),
                    (R.b("ffe_clipon"), R.w("ffe_cam"), R.w("ffe_goal")))
                g.shot("e8-%s-jackpot.png" % card)
                R.settle(song, "...and the mode's song again after the sting")
            if mode == 4:
                # a lock in the middle of a mode: the ball is SERVED again, and
                # the mode's song must go on (it was cut to the table's)
                c = R.capture("a lock in a mode", lock_lit=1, locks=0, hole_lit=0)
                u = R.music()
                say("a lock in the middle of a mode: its sting, and no cut away",
                    R.has(c, ("sting", "slock")) and not [x for x in c if x[0] in ("cut", "back")]
                    and u["after"] == song, (c, u))
                R.settle(song, "...the mode's song goes on")
                # a mode replaced by a mode: cut to the new one, not held
                c = R.capture("mode 5 over mode 4", lock_lit=0, hole_lit=1, next_mode=5)
                u = R.music()
                say("a mode replaced by a mode: a cut NOT held (the table's song stays the held one)",
                    R.has(c, ("cut", "mspag", FSC_BAR)) and u["held"] == MAIN, (c, u))
                R.settle("mspag", "...the new mode's song plays")
                R.frame(); R.poke(mode=4); m.run()           # (back to the mode this round is about)
                R.settle(song, "...and the old mode's when it is the mode again")
            # the mode ends: its clock's last steps
            R.frame()
            m.write(g.eat("ffp_tleft"), struct.pack("<H", 3))
            c = R.traced(lambda: R.w("ffs_mode") == 0, "mode %d to end" % mode, 10)
            u = R.music()
            say("mode %d ends: its effect, the end's sting, back" % mode,
                R.has(c, ("sfx", "modeend"), ("sting", "send"), ("back", FSC_BAR))
                and u["play"] == "send" and u["after"] == MAIN, (c, u))
            R.settle(MAIN, "...the table's song where it left off")
            if mode == 3 and mood:
                ok = R.until(lambda: g.word(g.eat("ffe_pose") + 2 * mood[0]) == 0, "the mood taken back", 3)
                if R.card == "vga":
                    ok = ok and R.until(lambda: m.read(g.vat("ffv_mood"), 3) == bytes([0, 64, 64]),
                                        "the palette's 64 colours back", 3)
                m.advance(frames=6); m.run()
                g.shot("e8-%s-lightson.png" % card)
                say("...and the table's colours come back with the mode's end", ok)

        # --- the Singularity ------------------------------------------------------
        c = R.capture("the Singularity", lock_lit=1, locks=2, hole_lit=0, mode=0, mode_t=0)
        u = R.music()
        s0, s1 = R.s0, R.score()
        say("the Singularity: 105,000, its effect, the jackpot's sting, a cut to msingul held",
            s1 - s0 == 105000 and R.has(c, ("sfx", "singul"), ("sting", "sjackpot"),
                                        ("cut", "msingul", FSC_BAR | FSC_HOLD))
            and u["after"] == "msingul" and u["held"] == MAIN, (s1 - s0, c, u))
        say("...the jackpot's lamp flashes; the Singularity's own words and clip",
            m.read(g.eat("ffe_flon") + 43, 1)[0] == 1
            and (R.b("ffe_clipw") == T.CLIPS.index("singular") or R.b("ffe_clipon")),
            (R.b("ffe_clipw"), R.b("ffe_clipon")))
        R.settle("msingul", "...msingul plays when the sting ends")
        g.shot("e8-%s-singular.png" % card)
        R.frame()                                                # its pass, cut short
        m.write(g.eat("ffe_cend"), struct.pack("<H", (R.w("ffs_t") + 20) & 0xFFFF))
        m.run()
        R.settle(MAIN, "...and the table's song when its pass is over", 9.0)

        # --- a drain, and a drain in the middle of a mode -----------------------
        # --- the scoops (the 6845 cards): a ball fed down an orbit's foot -------
        sci = m.read(g.eat("ffe_sci"), 2)
        if sci[0] != 0xFF:
            for side, name in enumerate(("FOOT_L", "FOOT_R")):
                R.frame()
                R.ball_to(R.place[name], vy=96)
                m.run()
                pose = lambda: g.word(g.eat("ffe_pose") + 2 * sci[side])   # noqa: E731
                up = R.until(lambda: pose() == 1, "the %s scoop to spring" % name, 3)
                if up and not side:
                    m.pause(); g.shot("e8-%s-scoop.png" % card); m.run()
                down = R.until(lambda: pose() == 0, "the %s scoop to come back" % name, 5)
                say("a ball fed down the %s orbit's foot: its scoop springs, and comes back"
                    % ("left", "right")[side], up and down, (up, down))
        else:
            print("     (this card shows no scoop: the export's `vga: none`)")
        drain = R.place["DRAIN"]
        c = R.drain(drain, "the ball to drain", A["FFST_DRAINED"])
        u = R.music()
        say("a drain: its effect and its sting", R.has(c, ("sfx", "drain"), ("sting", "sdrain"))
            and u["play"] == "sdrain" and u["after"] == MAIN, (c, u))
        ok = R.until(lambda: R.w("ffe_dsig") == A["FFOB_BONUS"], "the bonus on the display", 3)
        say("...the display says the bonus (no message over it)", ok, hex(R.w("ffe_dsig")))
        g.shot("e8-%s-bonus.png" % card)
        R.settle(MAIN, "...the table's song after it")
        R.until(lambda: R.w("ffs_state") == A["FFST_PLAY"] and R.w("ffs_gate") == 1, "ball 2 to be served", 15)
        m.pause(); ffe6_tap(m, "Space", 0.7, 0.2); m.run()
        R.until(lambda: R.w("ffs_gate") == 0, "ball 2 to leave the lane", 20)
        c = R.capture("mode 1, to be drained in", lock_lit=0, hole_lit=1, next_mode=1, mode=0, mode_t=0)
        R.settle("mdilate", "a mode again (mdilate)")
        c = R.drain(drain, "the ball to drain in a mode", A["FFST_DRAINED"])
        u = R.music()
        say("a drain in the middle of a mode (no FFEV_MODE_END): the sting, and back",
            R.has(c, ("sting", "sdrain"), ("back", FSC_BAR)) and u["after"] == MAIN, (c, u))
        R.settle(MAIN, "...the table's song after it")

        # --- game over, the attract loop, a new game ----------------------------
        R.until(lambda: R.w("ffs_state") == A["FFST_PLAY"] and R.w("ffs_gate") == 1, "ball 3 to be served", 15)
        m.pause(); ffe6_tap(m, "Space", 0.7, 0.2); m.run()
        R.until(lambda: R.w("ffs_gate") == 0, "ball 3 to leave the lane", 20)
        c = R.drain(drain, "the game to end", A["FFST_OVER"], ball=3)
        u = R.music()
        score = R.score()
        say("game over: the game-over sting, a cut to the attract loop",
            R.has(c, ("sting", "sover"), ("cut", "attract")) and u["play"] == "sover" and u["after"] == "attract",
            (c, u))
        R.settle("attract", "...the attract loop plays", 9.0)
        say("...the best score is kept (%d)" % score,
            struct.unpack("<I", m.read(g.eat("ffe_hi"), 4))[0] == score and score > 0)
        m.advance(frames=40); m.run()
        g.shot("e8-%s-over.png" % card)
        with M.bp_trace(m, *R.calls, regs=True) as tr:
            m.key("KeyR")
            tr.until(lambda: R.w("ffs_ball") == 1 and R.w("ffs_state") != A["FFST_OVER"], "a new game", 10,
                     required=False)
            time.sleep(0.15)
        u = R.music()
        say("R: a new game - ball 1, no score, the table's song from its top",
            R.w("ffs_ball") == 1 and R.score() == 0
            and u["play"] == MAIN and not u["sting"] and not u["cutin"]
            and any(R.calls[h["addr"]] == "song" for h in tr.hits), u)
        m.run()
        m.key("Escape")
        m.advance(frames=30)
    bad = [w for w, v in R.ok if not v]
    print("     %d checks, %d failed" % (len(R.ok), len(bad)))
    return not bad


def ffe6_tap(m, key, hold, gap):
    m.key(key, down=True, up=False)
    m.advance(cycles=int(hold * HZ))
    m.key(key, down=False, up=True)
    m.advance(cycles=int(gap * HZ))


def pause(card):
    """fs_pause priced: clocks from the spine's call to its return, with the
    table's song playing (every voice that is down goes up in one batch on
    the AdLib; one tone call on the speaker)."""
    with os88ui.boot("build/os8088-360.img", apps=str(ffe2.TEST / "flipper360.img"),
                     machine=MACHINE[card], quick=True) as ui:
        g = ffe1.Game(ui, CARD.get(card, card))
        g.start()
        m = g.m
        m.advance(frames=120)
        arm = m.read(g.at("fs_arm"), 1)[0]
        marks = {g.at("..@ff_t_pause0"): "p0", g.at("..@ff_t_pause1"): "p1",
                 g.at("..@ff_t_snd0"): "s0", g.at("..@ff_t_snd1"): "s1"}
        spans, snd = [], []
        import random
        rnd = random.Random(5)
        with M.bp_trace(m, *marks, log=True, cap=20000) as tr:
            for _ in range(12):
                m.advance(cycles=int(rnd.uniform(0.9, 2.3) * HZ))
                m.key("KeyP", down=True, up=False); m.advance(cycles=int(0.12 * HZ))
                m.key("KeyP", down=False, up=True); m.advance(cycles=int(0.4 * HZ))
                m.key("KeyP", down=True, up=False); m.advance(cycles=int(0.12 * HZ))
                m.key("KeyP", down=False, up=True)
            m.advance(cycles=int(0.5 * HZ))
            m.run()
        t = {}
        for h in tr.hits:
            n = marks[h["addr"]]
            t[n] = h["cycles"]
            if n == "p1" and "p0" in t:
                spans.append(t["p1"] - t["p0"])
            if n == "s1" and "s0" in t:
                snd.append(t["s1"] - t["s0"])
        snd.sort()
        print("==== %s: fs_pause (the arm open: %d - 1 the speaker, 2 the AdLib)" % (card, arm))
        if spans:
            print("     fs_pause, the call: %d calls, mean %d, least %d, worst %d clocks"
                  % (len(spans), sum(spans) / len(spans), min(spans), max(spans)))
        if snd:
            print("     fs_frame beside it: %d calls, mean %d, 95th %d, worst %d clocks"
                  % (len(snd), sum(snd) / len(snd), snd[int(len(snd) * 0.95)], snd[-1]))
        m.key("Escape")
        m.advance(frames=30)
    return bool(spans)


def refuse(machine="os8088_5150_cga_gla_256k", card="cga"):
    """THE MEMORY REFUSAL (FLIPPER-SPEC 23), on a machine that has too little:
    Enter must answer with its sentence - both figures - before the disk is
    touched, hold nothing afterwards, answer the same a second time, and the
    window must still close."""
    with os88ui.boot("build/os8088-360.img", apps=str(ffe2.TEST / "flipper360.img"),
                     machine=machine, quick=True) as ui:
        g = ffe1.Game(ui, card)
        m = g.m
        ok = []
        texts = []
        for turn in range(2):
            d0 = m.disk()
            with M.bp_trace(m, g.at("..@ff_t_read0"), g.at("ff_load"), log=False) as tr:
                m.key("Enter")
                time.sleep(1.5)
                reads = tr.n
            d1 = m.disk()
            m.pause()
            err = m.read(g.at("ff_err"), 1)[0]
            text = m.read(g.at("ff_e5"), 36).decode("ascii", "replace")
            claims = struct.unpack("<8H", m.read(g.at("ff_claims"), 16))
            fetched = m.read(g.at("ff_fetched"), 2)
            texts.append(text)
            m.run()
            if not turn:
                ffe1.OUT.mkdir(parents=True, exist_ok=True)
                m.advance(frames=30); m.run()
                M.write_png_rgb(str(ffe1.OUT / "e8-refused.png"), *m.fbuf())
                import re
                mt = re.match(r"Needs (\d+)K of free memory: has +(\d+)K\.", text)
                ok += [("Enter answers the memory error (%d)" % err, err == 5),
                       ("...in a sentence with both figures: %r" % text, bool(mt) and int(mt.group(2)) < int(mt.group(1))),
                       ("...before the disk is touched (ff_load not entered; the drive's reads %s before, %s after)"
                        % (d0.get("reads"), d1.get("reads")), reads == 0 and d0 == d1),
                       ("...holding nothing: no claim, no part fetched", not any(claims) and fetched == b"\0\0")]
        ok.append(("a second Enter answers the same", texts[0] == texts[1]))
        try:
            ui.menu_pick("Flipper", "Close")
            closed = True
            try:
                ui.window("Floppy Flipper")
                closed = False
            except Exception:
                pass
        except Exception as e:                       # noqa: BLE001
            closed = False
            print("       (closing: %s)" % str(e).splitlines()[0][:100])
        ok.append(("the window closes", closed))
    print("==== %s: the memory refusal" % machine)
    for what, v in ok:
        print("     %-74s %s" % (what, "yes" if v else "NO"))
    return all(v for _, v in ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["cga"])
    ap.add_argument("--only", choices=("music", "pause", "refuse"))
    a = ap.parse_args()
    ffe2.build()
    ffe1.OUT.mkdir(parents=True, exist_ok=True)
    ok = True
    if a.only == "refuse":
        return 0 if refuse() else 1
    for card in a.cards:
        if a.only in (None, "music"):
            ok &= music(card)
        if a.only in (None, "pause"):
            ok &= pause(card)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
