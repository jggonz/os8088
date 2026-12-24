#!/usr/bin/env python3
"""ESCAPEMENT's SHOW, the rule in Python: what the displays say and when, which clip plays, what is
heard; and attract's lamps as data (ATTRACT.md; FLIPPER-SPEC 115).

    python3 docs/plans/floppy-flipper/esc/eshow.py          # attract's groups, printed

It is the web page's (../web/tables/escapement/table.js: event, say, words, pageNow, clip, music, step), which
came of ECLIPS.md's table and EMUSIC.md's "What the engine does", in whole steps of the model and at any of the
three rates. tests/flipper/ffs3.py holds it to the page itself, in node (`--page`), and the guest to it, image by
image. ONE THING IS OTHERWISE than the page's, and is the engine's own way: what is shown for the ball of five a
player may choose ("OF 3"). FLIPPER-SPEC 115 has the rule in words.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "sim"))

JOBS = ["WIND THE SPRING", "SET THE SIGNALS", "WAKE THE MUSIC", "CATCH THE MICE", "START THE CLOCK"]
TITLES = ["GRANDFATHER'S", "MOUNTAIN KING", "GREENSLEEVES"]
TUNES = ["clock", "king", "green"]
JOB = ("job", 5, 1, {}, None)
# event: a page, its half seconds, its rank, what follows; what depends on more is in Show.say_of
SAYS = dict(HOOT=("hoot", 2, 5, JOB), RUNS=("up", 6, 9, JOB), MISSED=("again", 5, 9, JOB), MIDNIGHT=("mstart", 4, 9, None),
            BIRD=("catchset", 4, 6, None), SLIP=("slip", 4, 3, None), UP=("climb", 3, 4, None), ROUND=("toowl", 3, 4, None),
            UNDER=("under", 3, 3, None), UNLATCHED=("unlatched", 3, 2, None), MICE=("mice", 3, 2, None), FORWARD=("forward", 3, 4, None),
            SPRING=("caught", 2, 5, None), SAVED=("saved", 5, 5, None), TILTWARN=("warn", 3, 8, None))
CLEARS = ("LAUNCH", "MIDNIGHT", "RUNS", "MISSED", "SAVED", "TILT", "TURNBACK", "CAUGHT", "GRAB", "GAMEOVER")          # (GRAB, and then what the ball counts for)
AT_MIDNIGHT = ("mstart", "warn", "saved", "caught")
STINGS = dict(JOB="sjob", TILT="stilt", LOST="slost", RUNS="sruns", MISSED="smissed")


class Show:
    """A Show is told every step of an esim.ESim (`step`, after it), then every image (`image`)."""

    def __init__(self, esim, S, rate, sounds=None, balls=3, high=0):
        """sounds: (an event's or a row's name -> (its effect or None, a family's first argument or None), an effect -> its
        priority)."""
        self.e, self.S, self.rate, self.sounds, self.balls, self.high = esim, S, rate, sounds, balls, high
        self.along, t = {}, S.T                        # how far up its piece each segment of the rail begins
        for p in t["piece_first"]:
            at = 0
            for i in range(t["piece_first"][p], t["piece_last"][p] + 1):
                self.along[i] = at
                at += t["segs"][i]["len"]
        self.reset()

    def reset(self):
        self.msg = self.shown = None                   # [page, steps left, rank, figures, what follows, steps up]
        self.turn, self.at, self.t = 0, {}, self.S.t
        self.beat, self.last, self.joint, self.prev = False, 0, -1, 0
        self.wake = 0                                  # the box holds a ball that wakes the music so much longer
        self.fit = 0
        self.ask()

    def ask(self):
        """(an image's sounds begin)"""
        self.out = dict(fx=None, prio=0, strength=0, sting=None, cut=None)

    def since(self, n):
        return self.S.t - self.at[n] if n in self.at else 99 * self.rate

    # ------------------------------------------------------------------ a step --
    def fx(self, row, a=0, strength=0):
        if not self.sounds:
            return
        name, fam = self.sounds[0][row]
        if name is None:
            return
        if fam is not None:
            name = "%s%d" % (name[:-len(str(fam))], a)
        p = self.sounds[1][name]
        if p >= self.out["prio"]:                      # of an image's the highest priority, the later of two equal
            self.out.update(fx=name, prio=p, strength=strength)

    def step(self, keys, view=None):
        """A step is done, with these keys. view(y) -> is that height in the view (the high flippers' sounds)."""
        S, e = self.S, self.e
        down, up = keys & ~self.prev & 3, self.prev & ~keys & 3
        self.prev = keys
        if not S.tilted and S.state != e.ST_OVER:      # one key is two flippers: the sound is of the one in the view
            see = view or (lambda y: True)
            for bit, low, top, row in ((1, 0, 2, "KEY_LEFT"), (2, 1, 3, "KEY_RIGHT")):
                if down & bit:
                    high = not see(S.FL[low]["py"]) and see(S.FL[top]["py"])
                    self.fx(row + (("_TOP", "_CLAW")[bit - 1] if high else ""))
            if up and not down:
                self.fx("KEY_UP")
        if S.state == e.ST_WAIT and 0 < S.charge < S.K["PULL_MAX"] and S.charge % 16 == 1:
            self.fx("WINDING", 0, S.charge * 112 // S.K["PULL_MAX"])
        if S.state == e.ST_RAIL:
            j = (self.along[S.seg] + S.s) // 6144
            if j != self.joint and self.joint >= 0:
                self.fx("RAIL_JOINT")
            self.joint = j
        else:
            self.joint = -1
        for v in S.ev:
            self.event(e.EV_NAMES[v >> 8], v & 255)

    def music(self, n, a):
        S = self.S
        if n in STINGS:
            self.out["sting"] = STINGS[n]
        if n == "SONG":
            self.last = a
        if n == "MIDNIGHT":                            # over whatever plays, its own job's sting too
            self.out.update(sting=None, cut="midnight now")
            self.fit = self.last
        elif n in ("RUNS", "MISSED"):
            self.out["cut"] = TUNES[self.last]
            self.fit = 0
        elif n == "TURNBACK":
            self.out["sting"] = "sback%d" % self.last
        elif n == "GAMEOVER":
            self.out.update(sting="sbest" if self.beat else "sover", cut="eattract")
            self.fit = 0
        elif S.mid:                                    # (midnight's music wins over the box's)
            pass
        elif n == "GRAB":
            self.out["cut"] = "stop"
        elif n == "SONG":
            self.out["cut"] = TUNES[a]
            self.fit = 1
        elif n == "SONGEND":
            self.fit = 0

    def event(self, n, a):
        S, e = self.S, self.e
        need = S.K["NIGHTS"][S.row]
        if n == "GAMEOVER":
            self.beat = S.score > self.high
        self.at[n] = S.t
        self.fx("FIRST_LAUNCH" if n == "LAUNCH" and S.clip == e.CL_STOPPED else n, a)
        self.music(n, a)
        if n in CLEARS or n == "SERVE" and self.msg and self.msg[0] != "saved":
            self.msg = None
        if n in SAYS:
            page, half, rank, then = SAYS[n]
            self.say(page, half, rank, {}, then)
        elif n == "SERVE":
            self.turn = 0
        elif n == "LAUNCH" and S.clip == e.CL_STOPPED:
            self.say(*JOB)
        elif n == "JOB" and S.done < 5:
            v = dict(POINTS=1000 * (20 if a & e.ASKED else 10) * (2 if S.song else 1))
            if S.state == e.ST_BOX:                    # (the choice of a song would lie over it)
                self.wake = S.K["HOLD_WAKE"]
                self.say("awake", 2.4, 9, v, JOB)
            else:
                self.say("oclock" if need[8] == 1 or not S.done & 1 else "oclock2", 5, 9, v, JOB)
        elif n == "GRAB":
            self.wake = 0
            if not S.mid and S.did[2] < need[2]:       # it counts, and does not end the job
                self.wake = S.K["HOLD_WAKE"]
                self.say("begun", 2.4, 9, {}, JOB)
        elif n == "LEVER":
            self.say("rail%d" % (a + 1), 4, 4)
        elif n == "TRAP" and a:
            self.say("claw", 3, 4)
        elif n == "HUNT":
            self.say("hunt" if a > 1 else "siding", 3, 4, dict(N=a, POINTS=1000 * a * (2 if S.song else 1)))
        elif n == "STRIKE" and S.did[4] < need[4]:
            self.say("ticks", 3, 3, dict(LEFT=need[4] - S.did[4]))
        elif n == "MOUSE":
            self.say("mousep", 3, 4, dict(LEFT=bin(S.drops).count("1")))
        elif n == "LATCHED":                           # the third mouse may have done the job too: the hour first, and then the drop
            v = dict(SECS=(S.latch_t + 9) // 10)
            if self.msg and self.msg[0].startswith("oclock"):
                self.msg[4] = ("latched", 4, 7, v, self.msg[4])
            elif not S.mid and S.did[3] < need[3]:     # (the night wants more than three)
                self.say("away", 4, 7, {}, ("latched", 4, 7, v, JOB))
            else:
                self.say("latched", 4, 7, v)

    def say(self, page, half, rank, figures=None, then=None):
        """The newest message takes the place of the one that is up, unless that ranks higher and has not been up a second."""
        m = self.msg
        if m and m[2] > rank and m[5] < self.rate or self.S.mid and page not in AT_MIDNIGHT:
            return
        self.msg = [page, int(half * self.rate / 2 + .01), rank, figures or {}, then, 0]
        self.turn = 0

    # ---------------------------------------------------------------- an image --
    def clip(self):
        """-> (its name, its frame from 0), or None: the clip of the hold the model says it is for."""
        S, e = self.S, self.e
        c, K = S.clip, S.K
        if not c:
            return None
        n = e.CLIP_FRAMES[c]
        if S.state == e.ST_CARRY:
            legs = K["UNDER_LEGS"] if S.path else K["LAUNCH_LEGS"]
            gone = sum(g[0] for g in legs[:S.leg]) + legs[S.leg][0] - S.legn
        elif S.state == e.ST_BOX:
            gone = K["HOLD_BOX"] + self.wake - S.timer
        elif S.state == e.ST_FREEZE:
            gone = {e.CL_MIDNIGHT: K["HOLD_MIDNIGHT"], e.CL_RUNS: K["HOLD_RUNS"], e.CL_MISSED: K["HOLD_MISSED"]}[c] - S.timer
        elif S.state == e.ST_DRAINED:
            gone = K["HOLD_TILT"] - S.timer
        else:
            gone = self.since("TURNBACK" if S.state == e.ST_BACK else "GAMEOVER")
        f = gone * 12 // self.rate
        if S.state == e.ST_CARRY and f >= 8 and self.msg and self.msg[0].startswith("oclock"):
            return None                                # (the mouse the run took was the last she wanted: said before the ball is out)
        if S.state == e.ST_BACK:
            return e.CLIP_NAMES[c], f % n
        if f >= n and S.state in (e.ST_BOX, e.ST_OVER):
            return None
        return e.CLIP_NAMES[c], min(max(f, 0), n - 1)

    def image(self):
        """-> dict(page, clip): what stands at the end of this image, `page` behind the clip."""
        S, e = self.S, self.e
        gone, self.t = S.t - self.t, S.t
        self.turn += gone
        m = self.msg
        if m and self.shown is m and S.state != e.ST_FREEZE:
            m[5] += gone
            m[1] -= gone
            if m[1] <= 0:
                self.msg = None
                if m[4]:
                    self.say(*m[4])
                self.turn = 0
        clip = self.clip()
        page = self.which()
        self.shown = None if clip else page if page is self.msg else None
        page = page[0] if isinstance(page, list) else page
        if page == "job":                              # (she asks for what must wait only when nothing else is left: why, then)
            i = min(4, S.ask)
            page = "begun" if i == 2 and S.song else "away" if i == 3 and not S.drops else "job%d" % (i + 1)
        return dict(page=page, clip=clip)

    def which(self):
        """A page's name, or the message that is up."""
        S, e, m = self.S, self.e, self.msg
        if S.state == e.ST_OVER:
            four = self.since("GAMEOVER") // (4 * self.rate)
            return ("newhigh", "over", "high")[four % 3] if self.beat else ("over", "high")[four % 2]
        if S.tilted:
            return "tilted"
        if S.state == e.ST_BOX:
            return m if m and m[0] in ("awake", "begun") else "song%d" % (S.pick + 1)
        if S.state == e.ST_CATCH:
            return "caught" if S.well == 1 else "turnback"
        if S.state == e.ST_WAIT:
            if not S.charge and m and m[0] == "saved":
                return m
            if S.charge or S.ball > 1 or S.saved or S.score:
                return "hold"
            return ("open1", "open2", "open3", "hold")[5 * self.since("SERVE") // (12 * self.rate) & 3]
        if m:
            return m
        if S.mid:
            return "strike"
        s = self.turn // self.rate
        if S.song:
            return "playing" if s % 6 < 3 else "stand"
        return "stand" if s % 8 < 6 else "job" if s % 16 < 8 else "work"

    def value(self, page, name):
        """What {NAME} is on a page now: a number (with commas, for the long ones) or a word."""
        S, m = self.S, self.msg
        need, i = S.K["NIGHTS"][S.row], dict(begun=2, away=3).get(page, min(4, S.ask))
        if m and page == m[0] and name in m[3]:
            v = m[3][name]
            return "{:,}".format(v) if name == "POINTS" else v
        if name in ("SCORE", "HIGH", "POINTS"):
            return "{:,}".format(dict(SCORE=S.score, HIGH=max(self.high, S.score if S.state == self.e.ST_OVER else 0), POINTS=0)[name])
        if name[0] == "J" and name[1:].isdigit():
            return int(S.did[int(name[1])] >= need[int(name[1])])
        return dict(
            BALL=lambda: S.ball, BALLS=lambda: self.balls, DID=lambda: S.did[i], NEED=lambda: need[i], HOUR=lambda: S.hour,
            WORK=lambda: 60 * sum(S.did) // sum(need[:5]), TIME=lambda: 60 * S.mid_t // need[10],
            SECS=lambda: ((need[10] if page == "mstart" else S.mid_t if S.mid else S.song_t) + 9) // 10,
            STROKES=lambda: S.strokes, NIGHT=lambda: S.night, BACK=lambda: S.back, PULL=lambda: 60 * S.charge // S.K["PULL_MAX"],
            LEFT=lambda: 0, N=lambda: 0, JOB=lambda: JOBS[i], SONG=lambda: TITLES[S.song - 1] if S.song else TITLES[S.pick])[name]()

    def heard(self):
        """What the image that has gone asked of the sound."""
        out = dict(self.out, fit=self.fit)
        self.ask()
        return out


# ==================================================================== attract ==
# the lamps' numbers (apps/flipper/ffescb.inc FFZL_*), as esc/out/esc-props.json's records have them on the floor
LAMPS = (["lever%d" % i for i in range(3)] + ["dest%d" % i for i in range(3)] + ["wish%d" % i for i in range(3)]
         + ["song%d" % i for i in range(3)] + ["back%d" % i for i in range(3)] + ["job%d" % i for i in range(5)]
         + ["keyl%d" % i for i in range(3)] + ["keyr%d" % i for i in range(3)])
PAGES = ("atitle", "atplay", "open1", "open2", "open3", "high", "athelp")          # ffescq.inc ffzq_pages
LEGS = 6                                               # seven o'clock to twelve


def groups():
    import ffattract as A
    at = lambda *names: [LAMPS.index(n) for n in names]           # noqa: E731
    run = lambda n, k: at(*("%s%d" % (n, i) for i in range(k)))   # noqa: E731
    out = [("THE NIGHT'S WORK", 4, run("job", 5), A.masks("fill", 5), "the five jobs are done one by one, then to do again"),
           ("KEYS", 4, run("keyl", 3) + run("keyr", 3)[::-1], A.masks("chase", 6), "one light goes round the case: down the left, up the right"),
           ("LEVERS", 8, run("lever", 3), A.masks("bounce", 3), "the signal is tried, box to clock and back"),
           ("RAIL", 8, run("dest", 3), A.masks("bounce", 3), "...and the instrument by the display goes with it, a beat behind"),
           ("SONGS", 8, run("song", 3), A.masks("chase", 3), "one song after another"),
           ("WISHES", 16, run("wish", 3), A.masks("chase", 3), "she wants one thing, and then another"),
           ("TURN BACKS", 8, run("back", 3)[::-1], A.masks("chase", 3), "one light, right to left: the wrong way round")]
    gs = [dict(name=n, period=p, phase=0, lamps=ls, steps=st, why=w) for n, p, ls, st, w in out]
    A.choose_phases(gs)
    for rank, g in enumerate(sorted(gs, key=lambda g: (sum(A.changes(g["steps"])) / len(g["steps"]) / g["period"], len(g["lamps"])))):
        g["pay"] = rank + 1                            # (first set the cheapest first: ../sim/ATTRACT.md)
    assert sorted(x for g in gs for x in g["lamps"]) == list(range(len(LAMPS))), "a lamp in no group, or in two"
    return gs


def chunk():
    """FFC_ATTRACT: the show, then the count of its pages, which are the table's own (FFAP_OWN)."""
    import ffattract as A
    return A.compile_chunk(groups()) + bytes([0x80 | len(PAGES)])


if __name__ == "__main__":
    import ffattract as A
    gs = groups()
    tl = A.timeline(gs, 16 * 9 * 5 * 4)
    print("%d groups, %d bytes; lamps changed on one image: at most %d, %.2f on average" % (
        len(gs), len(chunk()), max(map(len, tl)), sum(map(len, tl)) / len(tl)))
    for g in sorted(gs, key=lambda g: g["pay"]):
        print("  pay %2d  %-16s period %2d phase %2d  %2d steps  %s: %s" % (
            g["pay"], g["name"], g["period"], g["phase"], len(g["steps"]), " ".join(LAMPS[i] for i in g["lamps"]), g["why"]))
