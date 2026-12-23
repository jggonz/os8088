#!/usr/bin/env python3
"""Floppy Flipper, E8: WHICH MUSIC PLAYS IN EACH STATE (FLIPPER-SPEC 28), and
what the display and the lamps do with it.

    python3 tests/flipper/ffe7.py [cga|vga|herc|fm ...] [--only music|pause|clips|words]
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

`--only clips` (and every run without --only) is FLIPPER-SPEC 43's check: the
hole, each wormhole and a lock with the table's own holds - the clip's last
frame on the glass before the ball is let go, a display whole in view while
the camera stands, the place the ball comes out in view when it does, the
mode's clock standing through the hold - and how many of a clip's frames were
shown with no display whole in view.

`--only words` (and every run without --only) is FLIPPER-SPEC 48's and 51's:
the words change under a ball cradled on a raised flipper - a strike every
step, which is what starves the display - and on every image each line ON
THE GLASS is wholly one text (never a line half the old words); then, a
second after, every dot of the three lines is what the words compose to and
the glass is the canvas. On the VGA the music run also reads the DAC:
entries 0 to 95 are the table's at every state (0 to 63 dimmed in Lights Out).

`fm` is the Hercules machine with a Sound Blaster (the AdLib arm); it also
prices fs_pause's batch. It boots MartyPC. Suite rows flipper-states-<card>
and flipper-refuse-cga (soak); the `fm` arm is run by hand.
"""
import argparse
import struct
import sys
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
    def __init__(self, g, card, long_hold=True):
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
        if long_hold:
            m.write(g.eat("ffq") + A["FFQ_HOLE_HOLD"], struct.pack("<H", 30000))
        self.hole = m.read(g.eat("ffo") + A["FFO_HOLE_X"], 8)
        # the plunger's lane, the ball on the plunger (Sim.serve's place)
        px, py = struct.unpack("<ii", m.read(g.eat("ffo") + A["FFO_PL_X"], 8))
        self.lane = struct.pack("<ii", px, py - 512)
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

    def dac(self, what):
        """THE DAC, READ (VGA): entries 0 to 95 - the table art's 64, the
        ball's and the display's 80 to 95 - are the table's own, or the art's
        64 dimmed while Lights Out is on. A lamp is two entries of 96 to 183
        and may write no other: one that did - the mood owed as a lamp,
        FLIPPER-SPEC 45 - made entry 0 green, and no picture check sees an
        entry's colour (ffe2.py --played asks only that one index shows one
        colour). At a frame's start, where no palette write is half made."""
        if self.card != "vga":
            return
        g, m = self.g, self.m
        self.frame()
        got = []
        for i in range(96):
            m.outb(0x3C7, i)
            got.append(bytes(m.inb(0x3C9) & 63 for _ in range(3)))
        pal = m.read(g.vat("ffv_pal"), 288)
        dim = m.read(g.vat("ffv_dim"), 192)
        mood = m.read(g.vat("ffv_mood"), 1)[0]
        want = [(dim if mood and i < 64 else pal)[3 * i:3 * i + 3] for i in range(96)]
        bad = [(i, tuple(got[i]), tuple(want[i])) for i in range(96) if got[i] != want[i]]
        self.say("...the DAC's entries 0 to 95 are the table's (%s%s)" % (what, ", dimmed" if mood else ""),
                 not bad, bad[:4])
        m.run()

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
        self.poke(cool_hole=0, cool_worm=0)      # (the table's own: ffe_tmoved clears what is the engine's)
        m.write(g.eat("ffe_tjk"), b"\1")

    def park(self):
        """The ball out of the hole and at rest in the plunger's lane, its gate
        shut (so it is a ball in PLAY: the play clocks run again - they stand
        while the hole holds it, FLIPPER-SPEC 42). At a frame's start."""
        self.ball_to(self.lane)
        self.poke(gate=0)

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
            M.guest_sleep(m, 0.3)                     # (the frame's own calls, to its end)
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
        R.dac("the first frames")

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
            R.b("ffe_clip") == T.CLIPS.index("lock"), (R.b("ffe_msg"), R.b("ffe_clip")))
        R.settle(MAIN, "...and the table's song again after it")
        R.dac("a lock")

        # --- each mode starts and ends ------------------------------------------
        for mode in range(1, 6):
            song = MODE_SONG[mode - 1]
            c = R.capture("mode %d" % mode, lock_lit=0, hole_lit=1, next_mode=mode, mode=0, mode_t=0)
            u = R.music()
            say("mode %d starts: its effect, the start's sting, a cut to %s held" % (mode, song),
                R.has(c, ("sfx", "mode"), ("sting", "sstart"), ("cut", song, FSC_BAR | FSC_HOLD))
                and u["play"] == "sstart" and u["after"] == song and u["held"] == MAIN, (c, u))
            R.settle(song, "...%s plays when the sting ends" % song)
            m.advance(frames=20); m.run()
            R.dac("mode %d, the hole open before it" % mode)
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
                    and R.b("ffe_clip") == T.CLIPS.index("jackpot"),
                    (m.read(g.eat("ffe_flon") + 43, 1)[0], R.b("ffe_clip")))
                R.until(lambda: R.w("ffe_clipk") == R.w("ffe_clipn") and R.w("ffe_cam") == R.w("ffe_goal"),
                        "the jackpot's clip to reach its last frame", 8)
                say("...the clip plays to its last frame and stays on it, a display whole in view",
                    R.b("ffe_clip") == T.CLIPS.index("jackpot") and R.w("ffe_clipk") == R.w("ffe_clipn")
                    and whole(R), (R.b("ffe_clip"), R.w("ffe_clipk"), R.w("ffe_clipn"), R.w("ffe_cam")))
                g.shot("e8-%s-jackpot.png" % card)
                R.dac("the jackpot's lamp flashing")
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
            # the mode's clock STANDS while the hole holds the ball
            # (FLIPPER-SPEC 42): the same seconds a second apart
            t0 = (R.w("ffs_mode_t"), R.w("ffe_dbar"), R.w("ffs_t"))
            R.until(lambda: (R.w("ffs_t") - t0[2]) & 0xFFFF >= R.rate, "a second of the hold", 5)
            t1 = (R.w("ffs_mode_t"), R.w("ffe_dbar"), R.w("ffs_t"))
            say("...and its clock stands while the hole holds the ball",
                t0[:2] == t1[:2] and t0[0] > 0, (t0, t1))
            # the mode ends: its clock's last steps, with the ball in play
            R.frame()
            R.park()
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
            and R.b("ffe_clip") == T.CLIPS.index("singular"), R.b("ffe_clip"))
        R.settle("msingul", "...msingul plays when the sting ends")
        g.shot("e8-%s-singular.png" % card)
        # (the finale the third lock begins, FLIPPER-SPEC 94, is fffin.py's; its song is
        # this one to its end, whatever one pass of it is)
        R.frame()
        m.write(g.eat("ffe_cend"), struct.pack("<H", (R.w("ffs_t") - 20) & 0xFFFF))
        t0 = R.w("ffs_t")
        m.run()
        R.until(lambda: (R.w("ffs_t") - t0) & 0xFFFF > R.rate, "a second more of it", 5)
        say("...and still, a pass of it over, while the finale runs", R.music()["want"] == "msingul", R.music())
        R.frame()
        R.poke(fin=0, locks=0)
        m.run()
        R.settle(MAIN, "...and the table's song when the finale is over", 9.0)
        R.dac("after the Singularity")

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
        # A NEW GAME FORGETS THE OLD CLOCK (FLIPPER-SPEC 42): a bumper's lamp
        # flashing and a slingshot struck when R is pressed - the flash's end
        # is a step of the clock that is about to start again from 0
        sling = [i for i, f in enumerate(T.sprites(R.card)) if f["drv"][:2] == ("EVENT", "SLING")][0]
        R.frame()
        t = R.w("ffs_t")
        m.write(g.eat("ffe_fl") + 2 * 3, struct.pack("<H", (t + 6000) & 0xFFFF))
        m.write(g.eat("ffe_flon") + 3, b"\1")
        m.write(g.eat("ffe_flmin"), struct.pack("<H", (t + 6000) & 0xFFFF))
        m.write(g.eat("ffe_flact"), b"\1")
        m.write(g.eat("ffe_pt") + sling, bytes([250]))
        m.write(g.eat("ffe_pact"), b"\1")
        m.write(g.eat("ffe_pdirty"), b"\1")
        m.run()
        lit = R.until(lambda: m.read(g.eat("ffe_lit") + 3, 1)[0] == 1
                      and g.word(g.eat("ffe_pose") + 2 * sling) == 1, "the lamp lit and the sling struck", 3)
        with M.bp_trace(m, *R.calls, regs=True) as tr:
            m.key("KeyR")
            tr.until(lambda: R.w("ffs_ball") == 1 and R.w("ffs_state") != A["FFST_OVER"], "a new game", 10,
                     required=False)
            M.guest_sleep(m, 0.3)
        u = R.music()
        say("R: a new game - ball 1, no score, the table's song from its top",
            R.w("ffs_ball") == 1 and R.score() == 0
            and u["play"] == MAIN and not u["sting"] and not u["cutin"]
            and any(R.calls[h["addr"]] == "song" for h in tr.hits), u)
        m.run()
        m.advance(frames=12); m.run()
        R.dac("a new game")
        m.pause()
        n = A["FFJ_MAXSPR"]
        rest = (m.read(g.eat("ffe_flon"), A["FFJ_NLAMP"]), m.read(g.eat("ffe_pt"), n),
                m.read(g.eat("ffe_lit") + 3, 3), g.word(g.eat("ffe_pose") + 2 * sling),
                R.b("ffe_msg"), R.b("ffe_clipwant"))
        # (a new game's ball is served: `launch` is the one clip that may show)
        say("a new game with a bumper's lamp flashing and a slingshot struck: every flash off, "
            "every struck prop home, no clip waiting",
            lit and not any(rest[0]) and not any(rest[1]) and not any(rest[2]) and rest[3] == 0
            and rest[5] == 0xFF
            and R.b("ffe_clip") in (0xFF, T.CLIPS.index("launch")),
            (lit, [i for i, v in enumerate(rest[0]) if v], [i for i, v in enumerate(rest[1]) if v],
             rest[2:], R.b("ffe_clip")))
        m.run()
        m.key("Escape")
        m.advance(frames=30)
    bad = [w for w, v in R.ok if not v]
    print("     %d checks, %d failed" % (len(R.ok), len(bad)))
    return not bad


def whole(R, cam=None):
    """Is a display whole in the view at this line (the engine's now)?"""
    d = T.card_desc(R.card)
    cam = R.w("ffe_cam") if cam is None else cam
    n = 72 if R.card == "herc" else 48
    return any(cam <= y - d["art"] and cam + d["view"] >= y + n + d["art"] for _, y in d["disp"])


def clips(card):
    """FLIPPER-SPEC 43: a clip plays to its end inside its hold, and the camera
    follows the owner's rule. The table's own holds; the model's own capture."""
    with os88ui.boot("build/os8088-360.img", apps=str(ffe2.TEST / "flipper360.img"),
                     machine=MACHINE[card], quick=True) as ui:
        g = ffe1.Game(ui, CARD.get(card, card))
        g.start()
        R = Run(g, CARD.get(card, card), long_hold=False)
        m, say, card = R.m, R.say, R.card
        d = T.card_desc(card)
        view, show, keep = d["view"], d["show"], d["keep"]
        sim, tab = T.simmods()
        K = sim.build_constants(R.rate)
        yk = d["yk"]
        line = lambda y: ((y >> 8) * yk) >> 16                    # noqa: E731 (ffe_yline)
        worms = [struct.pack("<ii", w["x"], w["y"]) for w in tab["worms"]]
        wline = [line(w["y"]) for w in tab["worms"]]
        hline = line(struct.unpack("<ii", R.hole)[1])
        pline = line(struct.unpack("<ii", R.lane)[1] + 512)
        fps = T.FPS[card]
        print("==== %s: clips and the camera (FLIPPER-SPEC 43): view %d, displays at %s, the hole at line %d, "
              "wormholes %s, the plunger %d" % (card, view, [y for _, y in d["disp"]], hline, wline, pline))
        m.advance(frames=20); m.run()
        m.pause(); ffe6_tap(m, "Space", 0.7, 0.2); m.run()
        R.until(lambda: R.w("ffs_gate") == 0 and R.w("ffs_state") == A["FFST_PLAY"], "the ball to leave the lane", 20)
        end = g.eat("..@ffe_t_end")

        def stage(to):
            """The camera brought to rest by its own rules where it shows a
            place: the ball `held` with no event (so no clip), to come
            out of wormhole `to` (0, 1) or thrown back by the hole (None)."""
            R.frame()
            m.write(g.eat("ffs_timer"), struct.pack("<H", 30000))
            if to is None:
                m.write(g.eat("ffs_x"), R.hole + struct.pack("<hhHH", 0, 0, 0, A["FFST_HOLE"]))
                R.poke(hole_serve=0)
            else:
                R.poke(state=A["FFST_WORM"], worm_to=to)
            m.run()
            R.until(lambda: R.w("ffe_cam") == R.w("ffe_goal") and R.b("ffe_clip") == 0xFF, "the camera to rest", 12)
            m.advance(frames=14); m.run()

        def watch(what, clip, place, stop, limit=260):
            """An image at a time from the capture until `stop`: -> the rows
            (cam, the clip, frames decoded, the clip's frames, rows waiting,
            a display in the view, state, timer)."""
            rows = []
            m.bp_exec(end)
            for _ in range(limit):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                cn, left = g.word(g.vat("fd_cn")), g.word(g.vat("fd_left"))
                rows.append(dict(cam=R.w("ffe_cam"), clip=R.b("ffe_clip"), k=cn - left, n=cn,
                                 nd=m.read(g.vat("fd_nd"), 1)[0], none=m.read(g.vat("ffv_dnone"), 1)[0],
                                 state=R.w("ffs_state"), timer=R.w("ffs_timer"), t=R.w("ffs_t"),
                                 mode_t=R.w("ffs_mode_t"), bar=R.w("ffe_dbar"), secs=R.w("ffe_dsecs"),
                                 play=m.read(g.vat("fd_play"), 1)[0]))
                if stop(rows):
                    break
            m.bp_exec()
            m.run()
            return rows

        def judge(what, rows, clip, frames, place, held):
            """The owner's rule and the clip's end, off the rows of one hold."""
            hold = [r for r in rows if r["state"] in held]
            shown = [r for r in hold if r["clip"] == clip]
            last = [r for r in shown if r["k"] == frames and r["n"] == frames and r["nd"] == 0 and not r["none"]]
            out = [r for r in rows if r["state"] not in held]
            say("%s: the clip starts in the image of the capture" % what,
                bool(hold) and hold[0]["clip"] == clip and hold[0]["k"] >= 1, hold[:1])
            say("...and its last frame (%d) is on the glass before the ball is let go, %d images of it"
                % (frames, len(last)), len(last) >= 1, (len(hold), [r["k"] for r in hold[-4:]]))
            # the camera standing: the same line as the image before, the first TURN images apart
            still = [r for i, r in enumerate(shown) if i >= d["cam1"]["turn"] and i and shown[i - 1]["cam"] == r["cam"]]
            say("...a display is whole in view on every image the camera stands (%d of them)" % len(still),
                bool(still) and all(whole(R, r["cam"]) for r in still),
                [r["cam"] for r in still if not whole(R, r["cam"])][:6])
            dark = [r for r in shown if not whole(R, r["cam"])]
            if out:
                c = out[0]["cam"]
                say("...the place the ball comes out (line %d) is in view when it does (the view at %d)"
                    % (place, c), c + show <= place < c + view - show, (c, place))
            print("       %s: %d images of the clip, %d with NO display whole in view; the view %d -> %d"
                  % (what, len(shown), len(dark), rows[0]["cam"], hold[-1]["cam"] if hold else -1))
            return len(dark)

        HELD = (A["FFST_HOLE"], A["FFST_WORM"])
        released = lambda rows: len(rows) > 3 and rows[-1]["state"] == A["FFST_PLAY"] and rows[-2]["state"] == A["FFST_PLAY"]  # noqa: E731
        worst = {}
        # --- the hole, from where the camera has it: nothing moves, or a row ------
        stage(None)
        cam0 = R.w("ffe_cam")
        R.frame(); R.poke(lock_lit=0, hole_lit=0, mode=0, mode_t=0, timer=1, state=A["FFST_PLAY"])
        R.ball_to(R.hole)
        rows = watch("the hole", T.CLIPS.index("blackhol"), hline, released)
        worst["the hole"] = judge("the hole (blackhol), the view at %d" % cam0, rows, T.CLIPS.index("blackhol"),
                                  36, hline, HELD)
        # (the dead zone leaves the view where the hole is at the zone's edge:
        # on the VGA that line has the upper display whole and nothing moves;
        # on the CGA and the Hercules it is a row short of the display's frame,
        # and the view goes that row and then stands)
        hold = [r for r in rows if r["state"] in HELD]
        first = next((i for i, r in enumerate(hold) if whole(R, r["cam"])), len(hold))
        say("...and from the image a display is whole in view the view does not move (the owner's rule): "
            "whole from image %d of %d, the view %d -> %d" % (first, len(hold), cam0, hold[-1]["cam"]),
            first < len(hold) and len(set(r["cam"] for r in hold[first:])) == 1
            and (first == 0 or not whole(R, cam0)) and abs(hold[-1]["cam"] - cam0) <= 2 * d["art"],
            [r["cam"] for r in hold[:first + 2]])
        # --- the Gravity Shift jackpot in the hole, from a view below: the
        # view comes up only as far as shows the upper display whole; the clip
        # (2.5 s) stays on its last frame; the mode's clock stands ---------------
        stage(1)
        cam0 = R.w("ffe_cam")
        R.frame(); R.poke(lock_lit=0, hole_lit=0, mode=2, mode_t=10 * R.rate, timer=1, state=A["FFST_PLAY"])
        m.write(g.eat("ffp_tleft"), struct.pack("<H", 10 * R.rate))
        m.write(g.eat("ffp_tdue0"), struct.pack("<H", 10 * R.rate))
        R.ball_to(R.hole)
        rows = watch("the jackpot", T.CLIPS.index("jackpot"), hline, released)
        n = judge("the hole's jackpot (jackpot), the view from %d" % cam0, rows, T.CLIPS.index("jackpot"),
                  30, hline, HELD)
        worst["the hole"] = max(worst["the hole"], n)
        hold = [r for r in rows if r["state"] in HELD]
        tail = [r for r in hold if r["k"] == 30]
        say("...the clip stays on its last frame until the ball is let go (%d images)" % len(tail),
            len(tail) > fps // 3 and hold[-1]["clip"] == T.CLIPS.index("jackpot") and hold[-1]["play"] == 1,
            (len(tail), hold[-1]))
        y0 = d["disp"][0][1]
        y0 -= d["art"]
        say("...the view went no further than shows the display and its frame (to line %d: the display's "
            "first less ART is %d)" % (hold[-1]["cam"], y0), y0 - d["rowl"] < hold[-1]["cam"] <= y0, hold[-1]["cam"])
        say("...the mode's clock, its seconds and its bar stand through the hold",
            len(set((r["mode_t"], r["bar"], r["secs"]) for r in hold[2:])) == 1 and hold[-1]["mode_t"] > 0,
            sorted(set((r["mode_t"], r["bar"], r["secs"]) for r in hold)))
        R.frame(); R.poke(mode=0, mode_t=0); m.run()
        # --- each wormhole: the view leaves at once for the display by the EXIT --
        for a, name in ((0, "A"), (1, "B")):
            stage(a)                                         # (at rest where mouth `a` shows)
            cam0 = R.w("ffe_cam")
            R.frame(); R.poke(timer=1, state=A["FFST_PLAY"])
            R.ball_to(worms[a])
            rows = watch("wormhole " + name, T.CLIPS.index("wormhole"), wline[1 - a], released)
            n = judge("wormhole %s (wormhole), the view from %d" % (name, cam0), rows,
                      T.CLIPS.index("wormhole"), 30, wline[1 - a], HELD)
            worst["a wormhole"] = max(worst.get("a wormhole", 0), n)
            hold = [r for r in rows if r["state"] in HELD]
            dn = 1 if wline[1 - a] > d["disp"][0][1] + 40 else 0
            yd = d["disp"][dn][1]
            n_ = 72 if card == "herc" else 48
            say("...it rests with the display by the exit whole in view (the view at %d)" % hold[-1]["cam"],
                hold[-1]["cam"] <= yd - d["art"] and hold[-1]["cam"] + view >= yd + n_ + d["art"],
                (hold[-1]["cam"], yd))
        # --- a lock: the clip by the hole with no scroll; the ordinary camera
        # leaves for the plunger with a second of the hold left; `launch` there --
        stage(None)
        cam0 = R.w("ffe_cam")
        R.frame(); R.poke(lock_lit=1, locks=0, hole_lit=0, mode=0, mode_t=0, timer=1, state=A["FFST_PLAY"])
        R.ball_to(R.hole)
        served = lambda rows: len(rows) > 3 and rows[-1]["state"] == A["FFST_PLAY"] and rows[-1]["clip"] == 0xFF  # noqa: E731
        rows = watch("a lock", T.CLIPS.index("lock"), pline, served, limit=400)
        worst["a lock"] = judge("a lock (lock), the view at %d" % cam0, rows, T.CLIPS.index("lock"), 26,
                                pline, (A["FFST_HOLE"],))
        hold = [r for r in rows if r["state"] == A["FFST_HOLE"]]
        early = [r for r in hold if r["timer"] > R.rate + 8]
        first = next((i for i, r in enumerate(early) if whole(R, r["cam"])), len(early))
        say("...the view stands by the hole, a display whole in view, until a second of the hold is left",
            first < len(early) // 4 and len(set(r["cam"] for r in early[first:])) == 1,
            (first, sorted(set(r["cam"] for r in early))))
        after = [r for r in rows if r["state"] == A["FFST_PLAY"]]
        launch = [r for r in after if r["clip"] == T.CLIPS.index("launch")]
        say("...the ball served, `launch` plays to its last frame (%d images) and the words come back"
            % len(launch), bool(launch) and max(r["k"] for r in launch) == 24 and after[-1]["clip"] == 0xFF
            and after[-1]["play"] == 0, (len(launch), after[-1] if after else None))
        say("...on the lower display, whole in view, from the first image the camera stands",
            all(whole(R, r["cam"]) for i, r in enumerate(launch) if i and launch[i - 1]["cam"] == r["cam"]),
            [r["cam"] for r in launch][:8])
        print("     clip images shown with NO display whole in view, worst: %s   (the page, at 35 a second: "
              "the hole 6, a lock 10, a wormhole 7)" % ", ".join("%s %d" % kv for kv in worst.items()))
        m.key("Escape")
        m.advance(frames=30)
    bad = [w for w, v in R.ok if not v]
    print("     %d checks, %d failed" % (len(R.ok), len(bad)))
    return not bad


GROUPS = ((0, 7), (10, 15), (16, 21), (22, 24))     # ffvdisp.inc ffv_dgs / ffv_dge


def words(card):
    """FLIPPER-SPEC 48: a line of the display is written whole or not at all,
    and what stands when the display has caught up is the words."""
    import ffdmd
    with os88ui.boot("build/os8088-360.img", apps=str(ffe2.TEST / "flipper360.img"),
                     machine=MACHINE[card], quick=True) as ui:
        g = ffe1.Game(ui, CARD.get(card, card))
        g.start()
        R = Run(g, CARD.get(card, card))
        m, say, card = R.m, R.say, R.card
        pic = ffe1.Picture(card)
        bss = g.vat("ffv_dbss")
        end = g.eat("..@ffe_t_end")
        print("==== %s: the display's words (FLIPPER-SPEC 48)" % card)
        # (the ball stays where it was served, at rest in the plunger's lane:
        # the frames `launch` plays in and HOLD SPACE is read in)
        m.advance(frames=20); m.run()
        R.until(lambda: R.b("ffe_clip") == 0xFF, "`launch` to end", 6)

        def idle(what, secs=6):
            return R.until(lambda: m.read(g.vat("fd_nd"), 1)[0] == 0 and R.b("ffe_dpend") == 0
                           and not m.read(g.vat("ffv_dnone"), 1)[0], what, secs)

        def judged(what):
            """The display a second idle: the canvas against the words, the
            glass against the canvas."""
            ok = idle("the display to catch up (%s)" % what)
            m.advance(frames=T.FPS[card]); m.run()
            g.stop(end); m.bp_exec()
            def look_():
                st = g.state()
                dcur = m.read(g.vat("ffv_dcur"), 1)[0]
                nd, pend = m.read(g.vat("fd_nd"), 1)[0], R.b("ffe_dpend")
                canvas = m.read(bss, 384)
                shad = m.read(g.vat("ffv_dshad"), 12 + 2 * A["FFW_COLS"])
                dots = [[0] * 64 for _ in range(24)]
                ffdmd.text_onto(dots, shad[:10].decode("ascii", "replace"), 0, 0, 3)
                ffdmd.small_onto(dots, shad[12:28].decode("ascii", "replace"), 10, 3)
                if shad[28:44] == b"\xff" * 16:
                    # THE SKILL SHOT'S PAGE is up (the ball lies on the plunger;
                    # FLIPPER-SPEC 61): line 2's words are forgotten and its rows
                    # are the page's picture - the wanted lane's cell by the lamps'
                    # blink, no pull
                    art_, lane, lit = T.skill_art(), R.w("ffs_skill_lane"), R.b("ffe_bk")
                    for k_ in range(3):
                        cell = art_["hollow" if k_ != lane else "bright" if lit else "dim"]
                        for r_ in range(5):
                            dots[16 + r_][8 + 16 * k_:24 + 16 * k_] = [int(c) for c in cell[r_]]
                else:
                    ffdmd.small_onto(dots, shad[28:44].decode("ascii", "replace"), 16, 2)
                want = ffdmd.pack([v for row in dots for v in row])
                rows = [r for a, b in GROUPS[:3] for r in range(a, b)]
                badc = [r for r in rows if canvas[16 * r:16 * r + 16] != want[16 * r:16 * r + 16]]
                r1 = ("%s: nothing waits, and every dot of the three lines is the words' (%r / %r)"
                      % (what, shad[12:28].decode("ascii", "replace").strip(),
                         "the skill shot's lanes" if shad[28:44] == b"\xff" * 16
                         else shad[28:44].decode("ascii", "replace").strip()),
                      ok and nd == 0 and pend == 0 and not badc, (nd, pend, badc))
                obs = pic.observed(m)
                st.update(canvas=canvas, craw=canvas, dcur=dcur, dmode=m.read(g.vat("ffv_dmode"), 1)[0])
                exp = pic.expect(st)
                if card == "herc" and pic.yoff is None:
                    pic.wrong(obs, exp, False)
                y0, x0 = pic.yoff if card == "herc" and pic.yoff is not None else (0, 0)
                n, px = (72, 8) if card == "herc" else (48, 4)
                bx, by = pic.d["disp"][dcur]
                a, b = max(by - pic.top(st), 0), min(by + n - pic.top(st), pic.d["view"])
                e = exp[a:b, bx * px:bx * px + 32 * px]
                o = obs[y0 + a:y0 + b, x0 + bx * px:x0 + bx * px + 32 * px]
                if card == "vga":                    # (an index is one colour, and two are two)
                    cols = {int(i): set(int(v) for v in o[e == i].ravel()) for i in set(int(v) for v in e.ravel())}
                    bad = sum(len(v) != 1 for v in cols.values()) + (len(set(map(frozenset, cols.values()))) != len(cols))
                else:
                    bad = int((o != e).sum())
                r2 = ("...and the glass is the canvas (%d lines of the display in the view)" % (b - a),
                      b - a == n and bad == 0, (a, b, bad))
                return shad[28:44] == b"\xff" * 16, r1, r2

            # (THE SKILL SHOT'S PAGE BLINKS six times a second: a look can fall
            # on the image a turn is being written in. With the page up, up to
            # eight images running are looked at and one that is whole passes)
            for _try in range(8):
                page_, r1, r2 = look_()
                if (r1[1] and r2[1]) or not page_:
                    break
                g.stop(end); m.bp_exec()
            say(*r1)
            say(*r2)
            m.run()

        judged("at rest")
        # THE WORDS CHANGE UNDER A BALL CRADLED ON A RAISED FLIPPER - the
        # owner's screenshot: a strike every step, so a frame has room for
        # nothing, or for a dot row or two, and a line of words is five. The
        # left flipper is held up and the ball put where the model says it
        # comes to rest on it; the objective is changed five times (the lock's,
        # the hole's, the ramp's) and the status page made to take its turn;
        # the reserve is lowered until a frame of the cradle has room for a
        # row or two and not for a line. ON EVERY IMAGE every line ON THE
        # GLASS is wholly one text: its lines in the view are the lines of
        # ONE of the canvases the module has held. A line being written may
        # be caught part way down by the one refresh it is written in; one
        # that is a mixture on two images running, or while rows of it still
        # wait, is part written - which is what FD_GROUPS is there to stop
        # (break it and this goes red: FLIPPER-SPEC 51).
        sim, tab = T.simmods()
        K = sim.build_constants(R.rate)
        S = sim.Sim(tab, K)
        S.step(0)
        F = S.FL[0]
        S.x, S.y, S.vx, S.vy, S.state, S.gate = F["px"] + 14 * 256, F["py"] - 30 * 256, 0, 0, sim.ST_PLAY, 0
        struck = 0
        for i in range(1200):
            S.step(sim.K_LEFT)
            struck += i >= 1000 and S.state == sim.ST_PLAY and abs(S.vx) + abs(S.vy) < 256
        cradle = struct.pack("<ii", S.x, S.y)
        gate0 = R.w("ffs_gate")
        dres, shift = R.w("ffe_dres"), R.b("ffe_dshift")
        # (THE LATE PASS IS STARVED TOO, FLIPPER-SPEC 55: it writes the display
        # in the time a frame has left before its sync, by the same groups,
        # and on the VGA the cradle leaves it enough that rows waited on 16
        # images of 240 - the test no longer bit. Its margin is made the whole
        # frame for the starved changes, so what is judged is the frame's own
        # budget giving a row or two; tests/flipper/ffe9.py judges the late
        # pass's lines on the glass through a played game.)
        dlmarg = R.w("ffe_dlmarg")
        n, px = (72, 8) if card == "herc" else (48, 4)
        per = n // 24                                  # the glass's lines a dot row
        m.key("ShiftLeft", down=True, up=False)
        R.frame(); R.ball_to(cradle); R.poke(gate=0, lock_lit=0, hole_lit=0, mode=0, mode_t=0)
        m.run(); m.advance(frames=3 * T.FPS[card]); m.run()
        R.frame()
        bx_, by_ = struct.unpack("<ii", m.read(g.eat("ffs_x"), 8))
        say("the ball is cradled on the raised left flipper (%d, %d; the model's %d, %d: at rest there on %d of "
            "its last 200 steps)" % (bx_ >> 8, by_ >> 8, S.x >> 8, S.y >> 8, struck),
            R.w("ffs_state") == A["FFST_PLAY"] and abs(bx_ - S.x) < 512 and abs(by_ - S.y) < 512 and struck > 150,
            (bx_, by_, S.x, S.y, struck))
        # what a frame of the cradle has left with NO reserve (PIT counts)
        seen, order = {}, []                           # the canvases the module has held, drawn as the card shows them

        def drawn(canvas, dmode):
            key = (bytes(canvas), dmode)
            if key not in seen:
                seen[key] = pic.np.array(ffdmd.render(card, canvas, dmode, 80 if card == "vga" else 0),
                                         dtype=pic.np.uint8)
                order.append(key)
                for old in order[:-12]:
                    seen.pop(old, None)
                del order[:-12]
            return seen[key]

        # (THE CANVASES HELD WHILE THE ROOM IS MEASURED COUNT TOO. The status
        # page takes its turn four seconds after the words last changed, which
        # is about here, and the engine counts those seconds in images that
        # are not long - so which image it falls in moves with anything that
        # changes which images are long. When it fell inside these 24, a line
        # of it was on the glass at the first judged image with its rows
        # waiting, and no canvas this test had seen was it: three "mixtures"
        # at k = 0, on whichever card the count happened to land so -
        # FLIPPER-SPEC 54)
        m.write(g.eat("ffe_dres"), struct.pack("<H", 0))
        m.write(g.eat("ffe_dlmarg"), struct.pack("<H", 0xFFFF))
        room = []
        m.bp_exec(end)
        for _ in range(24):
            m.run()
            assert m.wait_stop(60) == "breakpoint"
            room.append(R.w("ffe_dleft"))
            drawn(m.read(bss, 384), m.read(g.vat("ffv_dmode"), 1)[0])
        m.bp_exec()
        room.sort()
        left0 = room[len(room) // 2]

        def same(o, e):
            """The glass's lines are this drawing's."""
            if card != "vga":
                return bool((o == e).all())
            cols = {int(i): set(int(v) for v in o[e == i].ravel()) for i in set(int(v) for v in e.ravel())}
            return all(len(v) == 1 for v in cols.values()) and len(set(map(frozenset, cols.values()))) == len(cols)

        OBJ = (dict(lock_lit=1, hole_lit=0), dict(lock_lit=0, hole_lit=1), dict(lock_lit=0, hole_lit=0),
               dict(lock_lit=1, hole_lit=0), dict(lock_lit=0, hole_lit=1))
        UNITS = (60, 30, 90, 45, 70)                   # what a frame is let have: a row is 24 and up, a line 120
        images = waited = starved = wrote = 0
        torn, part, runs, texts, buds = {}, [], 0, set(), []
        dcur = m.read(g.vat("ffv_dcur"), 1)[0]
        dx0, dy0 = pic.d["disp"][dcur]
        for k in range(5):
            want_left = UNITS[k] << shift
            tight = struct.pack("<H", max(0, left0 - want_left))
            for f in range(48):
                R.frame()
                m.write(g.eat("ffe_dres"), tight)
                m.write(g.eat("ffe_dlmarg"), struct.pack("<H", 0xFFFF))
                R.poke(**OBJ[k])
                if f == 24:                           # (the status page's turn, and back)
                    m.write(g.eat("ffe_rot"), struct.pack("<H", R.w("ffe_rot4")))
                g.stop(end); m.bp_exec()
                st = g.state()
                canvas = m.read(bss, 384)
                dmode = m.read(g.vat("ffv_dmode"), 1)[0]
                drawn(canvas, dmode)
                sp = m.read(bss + 768, 48)
                dirty = [sp[2 * r + 1] != 0xFF for r in range(24)]
                bud = R.w("ffe_dbud")
                buds.append(bud)
                images += 1
                waited += any(dirty)
                starved += bud < 120
                texts.add(m.read(g.vat("ffv_dshad"), 12 + 2 * A["FFW_COLS"])[12:])
                obs = pic.observed(m)
                if card == "herc" and pic.yoff is None:
                    pic.wrong(obs, pic.expect(dict(st, canvas=canvas, craw=canvas, dcur=dcur, dmode=dmode)), False)
                y0, x0 = pic.yoff if card == "herc" and pic.yoff is not None else (0, 0)
                top = pic.top(st)
                for gi, (ra, rb) in enumerate(GROUPS):
                    la, lb = dy0 - top + ra * per, dy0 - top + rb * per
                    if la < 0 or lb > pic.d["view"]:
                        continue
                    o = obs[y0 + la:y0 + lb, x0 + dx0 * px:x0 + dx0 * px + 32 * px]
                    whole_ = any(same(o, e[ra * per:rb * per]) for e in seen.values())
                    mixed = len(set(dirty[ra:rb])) > 1
                    if mixed:
                        part.append((k, f, gi, "rows of it waiting and rows written", [int(v) for v in dirty[ra:rb]]))
                    if not whole_:
                        if any(dirty[ra:rb]):
                            part.append((k, f, gi, "a mixture on the glass with rows of it waiting"))
                        if torn.get(gi) == images - 1:
                            part.append((k, f, gi, "a mixture on the glass on two images running"))
                        torn[gi] = images
                        runs += 1
        m.key("ShiftLeft", down=False, up=True)
        buds.sort()
        say("the words changed under the cradled ball: %d images, %d texts on the display, rows waiting on %d, "
            "the display given less than a line (120 units; median %d) on %d: every line on the glass was "
            "wholly one text (%d captures caught a line in the refresh it was written in)"
            % (images, len(texts), waited, buds[len(buds) // 2], starved, runs), not part, part[:4])
        say("...and the test bit: rows waited on at least 20 images and at least three texts were shown",
            waited >= 20 and len(texts) >= 3, (waited, len(texts), left0, buds[::30]))
        R.frame(); m.write(g.eat("ffe_dres"), struct.pack("<H", dres))
        m.write(g.eat("ffe_dlmarg"), struct.pack("<H", dlmarg))
        R.ball_to(R.lane); R.poke(gate=gate0, lock_lit=0, hole_lit=0); m.run()
        m.advance(frames=T.FPS[card]); m.run()
        judged("after the starved changes")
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
            # COUNTED TO THE ANSWER, where the launch hands back to the window
            # (ff_shback's first call): the window gave its own part up to make
            # room and reads that again after it (FLIPPER-SPEC 93.5)
            back = g.at("ff_shback")
            with M.bp_trace(m, g.at("..@ff_t_read0"), g.at("ff_load"), back, log=False, on_hit=lambda m, h: m.disk()) as tr:
                m.key("Enter")
                M.guest_sleep(m, 6.0)
            hits = list(tr.hits)
            n = next((i for i, h in enumerate(hits) if h["addr"] == back), None)
            assert n is not None, "Enter was never answered"
            reads, d1 = n, hits[n]["hit"]
            own = m.disk()["reads"] - d1["reads"]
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
                       ("...and the window has its own part back (%d reads after the answer)" % own, own > 0),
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
    ap.add_argument("--only", choices=("music", "pause", "refuse", "clips", "words"))
    a = ap.parse_args()
    ffe2.build()
    ffe1.OUT.mkdir(parents=True, exist_ok=True)
    ok = True
    if a.only == "refuse":
        return 0 if refuse() else 1
    for card in a.cards:
        if a.only in (None, "music"):
            ok &= music(card)
        if a.only in (None, "clips") and card != "fm":
            ok &= clips(card)
        if a.only in (None, "words") and card != "fm":
            ok &= words(card)
        if a.only in (None, "pause"):
            ok &= pause(card)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
