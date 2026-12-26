#!/usr/bin/env python3
"""Floppy Flipper: WHAT THE CHECKS' SCRIPTS REACH, and the staged scripts that
reach the rest (FLIPPER-SPEC 97). HOST ONLY: the two models and nothing else.

    python3 tests/flipper/ffgaps.py [eh|k640] [vga|cga|herc] [--all] [--quick]
    python3 tests/flipper/ffgaps.py --mutants [eh|k640] [vga]   # (minutes)
    python3 tests/flipper/ffgaps.py --record eh vga       # (JSON, for ffstage.py)

A step trace (ffe2.py, ffk2.py) proves the guest is the model on the steps its
script plays, and says nothing of a rule no step of it ran. This runs the very
scripts the suite's rows play - the traces', read out of those two files, and
the STAGED ones below - in the models, and lists for every one of them
  * every EVENT the model can raise, with each argument it can have, every mode
    or program, state, award and the crossings of two of them that a rule is
    about (the DOMAIN of each table, below);
  * every CONDITION in the models' own source, both ways: the source is read,
    each test of an if, a while, a conditional expression and each side of an
    and / or is wrapped, and which answers it gave is kept. A rule added to a
    model is on the list from then on without a word here.
It prints what each card's scripts meet and EXITS 1 when something is met by no
script of a card and has no reason in UNMET, when a reason there is out of date,
or when a script misses what its row claims.

--mutants breaks the models' rules one at a time, a condition turned round or a
number one off, and plays the staged scripts' inputs again: a break that no step
shows is a rule no row would notice being wrong in the guest either.

THE STAGED SCRIPTS (stages_eh, stages_k640) put a model in a CHOSEN state at a
step's boundary and go on from there. ffstage.py puts the guest in the same one.
"""
import argparse
import ast
import json
import re
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FF = ROOT / "docs/plans/floppy-flipper"
SIM, KDIR = FF / "sim", FF / "k640"
CARDS = ("vga", "cga", "herc")
RATE = {"vga": 140, "cga": 120, "herc": 100}


# ------------------------------------------------ the models, instrumented --
HITS = {}                                  # condition -> 1 it was true, 2 it was false
ON = [True]                                # (a search for a place to stand counts nothing)
TRY = {}                                   # ...but looks here for the answer it wants
NOTRULES = {"build_constants", "__init__", "main", "load_sim", "tables", "legs", "m32", "snapshot", "run", "reset", "steps_a_frame"}


class Wrap(ast.NodeTransformer):
    """Every condition of the functions that are a step's, wrapped in _c(id, value)."""

    def __init__(self, src, mod):
        self.src, self.mod, self.fn, self.seen = src, mod, None, {}
        self.ids = []

    def visit_FunctionDef(self, n):
        if n.name in NOTRULES:
            return n
        was, self.fn = self.fn, n.name
        self.generic_visit(n)
        self.fn = was
        return n

    def c(self, e):
        if isinstance(e, ast.BoolOp):
            e.values = [self.c(v) for v in e.values]
            return e
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            e.operand = self.c(e.operand)
            return e
        if isinstance(e, ast.Constant):
            return e
        text = " ".join((ast.get_source_segment(self.src, e) or "?").split())
        k = "%s: %s" % (self.fn, text)
        self.seen[k] = self.seen.get(k, 0) + 1
        if self.seen[k] > 1:
            k += " #%d" % self.seen[k]
        self.ids.append((self.mod, self.fn, e.lineno, k))
        return ast.copy_location(ast.Call(ast.Name("_c", ast.Load()), [ast.Constant(k), self.visit(e)], []), e)

    def visit_If(self, n):
        if self.fn:
            n.test = self.c(n.test)
        n.body = [self.visit(v) for v in n.body]
        n.orelse = [self.visit(v) for v in n.orelse]
        return n
    visit_While = visit_If

    def visit_IfExp(self, n):
        if self.fn:
            n.test = self.c(n.test)
        n.body, n.orelse = self.visit(n.body), self.visit(n.orelse)
        return n


def _c(k, v):
    if ON[0]:
        HITS[k] = HITS.get(k, 0) | (1 if v else 2)
    elif k in TRY:
        TRY[k] |= 1 if v else 2
    return v


IDS = {}


def model(name, path, change=None, plain=False):
    """One of the models' files as a module, its conditions wrapped, under the
    name the others import it by. change(tree): a mutant's one difference."""
    src = path.read_text()
    tree = ast.parse(src)
    if change:
        change(tree)
    if not plain:
        w = Wrap(src, name)
        tree = w.visit(tree)
        IDS[name] = w.ids
    m = types.ModuleType(name)
    m.__file__, m._c = str(path), _c
    sys.modules[name] = m
    exec(compile(ast.fix_missing_locations(tree), str(path), "exec"), m.__dict__)
    return m


def load(table, change=None, plain=False):
    """-> the table's model module; `checks` or `kchecks` beside it, as the
    traces' scripts import them."""
    for p in (SIM, KDIR):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    for n in ("ffsim", "ksim", "checks", "kchecks", "ktrace"):
        sys.modules.pop(n, None)
    ch = change or {}
    ff = model("ffsim", SIM / "ffsim.py", ch.get("ffsim"), plain)
    if table == "eh":
        return ff
    return model("ksim", KDIR / "ksim.py", ch.get("ksim"), plain)


def asked(table, mod):
    """The conditions that are this table's to meet: 640K's model keeps some of
    Event Horizon's methods and replaces the others."""
    ids = IDS["ffsim"]
    if table == "k640":
        own = {k for k in vars(mod.KSim)}
        # (a method of Event Horizon's that nothing of 640K's calls is not its)
        body = {f.name: ast.unparse(f) for c in ast.parse((SIM / "ffsim.py").read_text()).body
                if isinstance(c, ast.ClassDef) and c.name == "Sim" for f in c.body if isinstance(f, ast.FunctionDef)}
        text, base = (KDIR / "ksim.py").read_text(), set()
        while True:
            more_ = {k for k in body if k not in own and k not in base and re.search(r"\b(self|S)\.%s\b" % k, text)}
            if not more_:
                break
            base |= more_
            text += "".join(body[k] for k in more_)
        free = {"r14", "r16", "r8", "shr", "tdiv"}
        ids = [i for i in ids if (i[1] in base and i[1] not in own or i[1] in free)] + IDS["ksim"]
    return [i for i in ids]


def fields(mod, table):
    """The model's state: what its reset() sets, in that order."""
    src = (SIM / "ffsim.py" if table == "eh" else KDIR / "ksim.py").read_text()
    cls = "Sim" if table == "eh" else "KSim"
    c = [n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == cls][0]
    out = []
    for n in ast.walk([f for f in c.body if isinstance(f, ast.FunctionDef) and f.name == "reset"][0]):
        for t in (n.targets if isinstance(n, ast.Assign) else ()):
            for v in (t.elts if isinstance(t, ast.Tuple) else (t,)):
                if isinstance(v, ast.Attribute) and v.attr != "ev" and v.attr not in out:
                    out.append(v.attr)
    return out


def flat(S, names):
    out = []
    for n in names:
        v = getattr(S, n)
        out.extend(v) if isinstance(v, list) else out.append(v)
    return out


# --------------------------------------------------- what a step was about --
def names_of(table, mod):
    if table == "eh":
        return {v: k[3:] for k, v in vars(mod).items() if k.startswith("EV_") and isinstance(v, int)}
    return dict(mod.EV_NAMES)


class Watch:
    """The items a step met, beside the conditions: by the state before it, its
    events and the state after."""

    def __init__(self, table, mod, names):
        self.table, self.mod, self.names, self.ev = table, mod, names, names_of(table, mod)
        self.met = {}
        self.look = self.eh if table == "eh" else self.k640

    def step(self, S, keys, go):
        if not ON[0]:
            return go(S, keys)
        p = types.SimpleNamespace(**{n: (list(v) if isinstance(v, list) else v)
                                     for n in self.names for v in (getattr(S, n),)})
        go(S, keys)
        E = {}
        for e in S.ev:
            n, a = self.ev.get(e >> 8, "?%d" % (e >> 8)), e & 255
            self.hit(n)
            self.hit("%s %d" % (n, a))
            E.setdefault(n, []).append(a)
        self.look(p, S, E, keys)

    def hit(self, k):
        self.met[k] = self.met.get(k, 0) + 1

    def eh(self, p, S, E, keys):
        h, M = self.hit, self.mod
        h("state %d" % S.state)
        h("multiplier x%d" % S.mult)
        h("locks held %d" % S.locks)
        if "LOCK" in E:
            if p.saved: h("a saved ball is locked")
            if p.mode: h("a lock taken in a mode")
            if p.hole_lit: h("a lit lock is taken before an open hole")
        if "MODE" in E and p.mode: h("a mode replaced by a mode")
        if "BALL_END" in E:
            if p.mode: h("mode %d ended by the drain" % p.mode)
            if p.tilted: h("a tilted ball ends: no bonus" if p.bonus else "a tilted ball ends")
            if p.tilted and p.save_t: h("a tilted ball is not saved")
            if S.last_bonus: h("a bonus counted at x%d" % p.mult)
        if "DRAIN" in E and p.saved: h("the ball a save served is lost")
        if "LANES" in E and p.mult == 6: h("the lanes at x6")
        if p.mode == 4:
            for _ in E.get("BUMPER", ()): h("Hawking: a hit at %d x 500" % p.hawk)
        for ev, what in (("RAMP_DONE", "ramp"), ("ORBIT_DONE", "orbit"), ("DROP", "HORIZON target"), ("STANDUP", "stand-up"),
                         ("BUMPER", "bumper"), ("HOLE", "hole"), ("WORM", "wormhole"), ("SPIN", "spinner"), ("MOON", "moon"),
                         ("TOPLANE", "top lane"), ("OUTLANE", "outlane")):
            if ev in E and p.mode and not p.tilted: h("mode %d: a %s" % (p.mode, what))
            if ev in E and p.tilted: h("an award in a tilt pays nothing")
        if "ORBIT_DONE" in E:
            two = p.last_orbit >= 0 and p.last_orbit != p.orb_side
            h("an orbit of %d%s" % (2000 if two else 1000, " x5" if p.mode == 3 else ""))
        if "PLUNGE" in E: h("plunger place %d" % ((p.charge - 1) // S.K["PL_SUB"]))
        if "MOON" in E: h("the moon hit at place %d" % p.moon)
        if p.tilted and keys & 3: h("a flipper key in a tilt")
        if p.mode_t and S.state in (M.ST_HOLE, M.ST_WORM) and p.state == S.state: h("mode %d's clock stands in a hold" % p.mode)
        if "OVER" in E and p.tilted: h("the game ends in a tilt")
        if "KICKBACK" in E and p.tilted: h("the kickback in a tilt")
        if "SINGULARITY" in E and p.mode: h("the third lock in a mode")
        if "SERVE" in E and p.hole_serve: h("a ball served after a lock")
        if p.bonus_hold and p.timer > 1 and "SERVE" in E: h("the bonus's hold cut short")
        if p.drops != 0x7F and S.drops == 0x7F: h("the bank stands again")

    def k640(self, p, S, E, keys):
        h, M = self.hit, self.mod
        h("state %d" % S.state)
        if S.clip: h("clip %s" % M.CLIP_NAMES[S.clip])
        for a in E.get("SLOT", ()):
            i, below = a & 7, a >> 3
            how = "from below" if below else "from the bus"
            if S.cards[i] != p.cards[i]:
                h("%s card %d fitted" % (M.CARD_NAMES[i], S.cards[i]))
                h("a card fitted " + how)
                if p.lit == i: h("the lit card fitted " + how)
                else: h("a card that is not the lit one " + how)
            elif "CARDFULL" in E: h("a full slot " + how)
            elif "NEEDPARTS" in E: h("a card short of parts " + how)
            if p.mode == M.RECALC: h("RECALC: a slot " + how)
            if p.tilted: h("a slot in a tilt")
        if "PROGRAM" in E: h("program %d started" % S.mode)
        for a in E.get("PROGEND", ()): h("program %d run to its end" % a)
        if "BALLEND" in E:
            if p.mode: h("program %d ended by the drain" % p.mode)
            if p.tilted: h("a tilted ball ends: no bonus" if p.kb else "a tilted ball ends")
            if S.last_bonus: h("a bonus with MEMORY %d" % p.cards[M.MEMORY])
            if p.extra: h("an extra ball played")
        if "SAVED" in E:
            h("a ball lost while os8088 runs" if p.mode == M.BOOTED else "a ball saved")
        if "DRAIN" in E and p.saved and "SAVED" not in E: h("the ball a save served is lost")
        if "DRAIN" in E and p.tilted: h("a tilted machine loses the ball to region %d" % S.reg)
        gain = S.score - p.score
        if gain and "BALLEND" not in E: h("points x%d" % ((10 if p.mode == M.BOOTED else 1) * (2 if S.turbo else 1)))
        if S.score == 9999999: h("the score's end")
        for a in E.get("PC", ()): h("PC step %d%s" % (a, " in BENCHMARK" if p.mode == M.BENCHMARK else ""))
        if "SPEAKER" in E: h("the speaker with SOUND %d" % p.cards[M.SOUND])
        if "DISK" in E:
            h("a disk read with DISK %d" % p.cards[M.DISK])
            if p.mode: h("a disk read in a program")
            elif not p.dlit: h("a disk read, the drive not lit")
        if "BUG" in E and p.mode == M.DEBUG: h("DEBUG: bug %s" % (S.debug_n if S.debug_n < 3 else "3 or more"))
        if "CHIP" in E and p.mode == M.MEMTEST: h("MEMTEST: a chip")
        if "CHIP" in E and p.tilted: h("a chip in a tilt")
        if p.mode == M.SAVER and {"CHIP", "CAP", "SLING", "PANEL", "PCHIT", "SPEAKER", "BUG"} & set(E): h("SAVER: a touch")
        if "TURBOON" in E: h("Turbo on with TURBO %d" % S.cards[M.TURBO])
        if "TURBOOFF" in E:
            h("Turbo off by " + ("the heat" if "HOT" in E else "the tilt" if "TILT" in E else "the drain" if "DRAIN" in E
                                 else "the key"))
        if p.hot and keys & ~p.lastkeys & M.K_PLUNGE and S.state == M.ST_PLAY: h("Space while it is too hot")
        if p.hot and not S.hot and "DRAIN" not in E: h("cooled, and Turbo again")
        if "MEMFULL" in E: h("memory full, time %s" % ("1" if S.fulls == 1 else "2 or more"))
        if p.state == M.ST_BUS and p.bus_lock: h("the bus keeps the ball for a VIDEO card")
        if "OFFBUS" in E and not (keys & ~p.lastkeys & 3): h("the bus lets go by itself")
        if p.bonus_hold and p.timer > 1 and "SERVE" in E: h("the bonus's hold cut short")
        if p.parts == 9 and ("BANK" in E or "DISK" in E): h("a part earned with nine")
        if "HALT" in E: h("HLT%s" % (" with the extra ball lit" if p.xlit else ""))
        if "GAMEOVER" in E and p.tilted: h("the game ends in a tilt")
        if p.drops != M.ALL_CHIPS and S.drops == M.ALL_CHIPS: h("the bank stands again")
        if p.tilted and keys & 3: h("a flipper key in a tilt")
        if p.state == M.ST_FREEZE: h("a hold where it is: clip %s" % M.CLIP_NAMES[p.clip])


def domain(table, mod):
    """Every item there is to meet."""
    ev = lambda **k: ["%s %d" % (n, a) for n, r in k.items() for a in r]               # noqa: E731
    R = range
    if table == "eh":
        return (sorted(set(names_of(table, mod).values()))
                + ev(BUMPER=R(3), SLING=R(2), STANDUP=R(4), DROP=R(7), TOPLANE=R(3), SPIN=R(2), ORBIT=R(2), ARCH=R(2), WORM=R(2),
                     INLANE=R(2), OUTLANE=R(2), EJECT=R(3), FLIP=R(3), LOCK=R(1, 4), MODE=R(1, 6), MODE_END=R(1, 6),
                     ORBIT_DONE=R(2), BALL_END=R(1, 4), JACKPOT=R(1, 3))
                + ["state %d" % i for i in R(5)] + ["multiplier x%d" % i for i in R(1, 7)] + ["locks held %d" % i for i in R(3)]
                + ["a saved ball is locked", "a lock taken in a mode", "a lit lock is taken before an open hole",
                   "a mode replaced by a mode", "a tilted ball ends: no bonus", "a tilted ball is not saved",
                   "the ball a save served is lost", "the lanes at x6", "an award in a tilt pays nothing",
                   "a flipper key in a tilt", "the game ends in a tilt", "the kickback in a tilt", "the third lock in a mode",
                   "a ball served after a lock", "the bonus's hold cut short", "the bank stands again"]
                + ["mode %d ended by the drain" % i for i in R(1, 6)] + ["mode %d's clock stands in a hold" % i for i in R(1, 6)]
                + ["a bonus counted at x%d" % i for i in R(1, 7)] + ["Hawking: a hit at %d x 500" % i for i in R(1, 11)]
                + ["mode %d: a %s" % (i, w) for i in R(1, 6) for w in (
                    "ramp", "orbit", "HORIZON target", "stand-up", "bumper", "hole", "wormhole", "spinner", "moon", "top lane",
                    "outlane")]
                + ["an orbit of %d%s" % (v, x) for v in (1000, 2000) for x in ("", " x5")]
                + ["plunger place %d" % i for i in R(16)] + ["the moon hit at place %d" % i for i in R(8)])
    M = mod
    return (sorted(names_of(table, mod).values())
            + ev(CAP=R(3), PANEL=R(2), CHIP=R(24), FLIP=R(4), ONBUS=R(2), CARD=R(5), CARDFULL=R(5), PC=R(5), PROGRAM=R(1, 6),
                 PROGEND=R(1, 7), PART=R(1, 10), BALLEND=R(1, 4), DISK=R(1, 6))
            + ["SLOT %d" % (i | b) for b in (0, 8) for i in R(5)]
            + ["state %d" % i for i in R(8)] + ["clip %s" % n for n in M.CLIP_NAMES[1:]]
            + ["%s card %d fitted" % (n, i) for n in M.CARD_NAMES for i in R(1, 4)]
            + ["%s %s" % (w, h) for w in ("a card fitted", "the lit card fitted", "a card that is not the lit one", "a full slot",
                                          "a card short of parts", "RECALC: a slot") for h in ("from the bus", "from below")]
            + ["program %d started" % i for i in R(1, 6)] + ["program %d run to its end" % i for i in R(1, 7)]
            + ["program %d ended by the drain" % i for i in R(1, 6)] + ["a bonus with MEMORY %d" % i for i in R(4)]
            + ["the speaker with SOUND %d" % i for i in R(1, 4)] + ["a disk read with DISK %d" % i for i in R(1, 4)]
            + ["PC step %d%s" % (i, w) for i in R(5) for w in ("", " in BENCHMARK")]
            + ["DEBUG: bug %s" % i for i in ("1", "2", "3 or more")] + ["Turbo on with TURBO %d" % i for i in R(1, 4)]
            + ["Turbo off by " + w for w in ("the heat", "the tilt", "the drain", "the key")]
            + ["points x%d" % i for i in (1, 2, 10, 20)]
            + ["a tilted machine loses the ball to region %d" % i for i in (11, 12, 13)]
            + ["a slot in a tilt", "a tilted ball ends: no bonus", "an extra ball played", "a ball lost while os8088 runs",
               "a ball saved", "the ball a save served is lost", "the score's end", "a disk read in a program",
               "a disk read, the drive not lit", "MEMTEST: a chip", "a chip in a tilt", "SAVER: a touch",
               "Space while it is too hot", "cooled, and Turbo again", "memory full, time 1", "memory full, time 2 or more",
               "the bus keeps the ball for a VIDEO card", "the bus lets go by itself", "the bonus's hold cut short",
               "a part earned with nine", "HLT", "HLT with the extra ball lit", "the game ends in a tilt",
               "the bank stands again", "a flipper key in a tilt", "a hold where it is: clip video",
               "a hold where it is: clip halt", "a hold where it is: clip memfull"])


# -------------------------------------------------------- the traces' scripts --
def constants_of(path, *names):
    out = {}
    for n in ast.parse(path.read_text()).body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in names:
            out[n.targets[0].id] = ast.literal_eval(n.value)
    return out


def play_trace(table, card, steps):
    """The step trace's own recorder, out of the check's file, run in this
    process on the wrapped model."""
    keep = sys.argv, json.dump
    try:
        json.dump = lambda *a, **k: None
        if table == "eh":
            c = constants_of(HERE / "ffe2.py", "RECORD", "SEEDS", "RATTLE")
            sys.argv = ["-c", str(SIM), str(RATE[card]), str(steps), ",".join(map(str, c["SEEDS"][card])), str(c["RATTLE"][card])]
        else:
            c = constants_of(HERE / "ffk2.py", "RECORD", "SEEDS")
            sys.argv = ["-c", str(KDIR), str(steps), str(c["SEEDS"][card]), str(RATE[card])]
        exec(compile(c["RECORD"], "RECORD", "exec"), {"__name__": "trace"})
    finally:
        sys.argv, json.dump = keep


# ------------------------------------------------------------- the staged ones --
class Director:
    """Makes the staged scripts of a table at a card's rate. A stage is a name,
    what it CLAIMS to meet, and segments; a segment is a state (every field of
    the model) and the inputs from there on."""

    def __init__(self, table, card, mod):
        self.table, self.mod, self.card = table, mod, card
        self.names = fields(mod, table)
        self.stages, self.S, self.seg = [], None, None
        self.eh = table == "eh"
        if self.eh:
            import checks as ck
            self.fresh = lambda: ck.new_sim(K=mod.build_constants(RATE[card]))
        else:
            import kchecks as ck
            self.fresh = lambda: ck.new_sim(RATE[card])
        self.ck = ck
        self.base = self.fresh()
        self.ev = {v: k for k, v in names_of(table, mod).items()}
        self.w = None

    def stage(self, name, *claims):
        self.stages.append(dict(name=name, claims=list(claims), segs=[]))

    def clone(self, S):
        n = object.__new__(type(S))
        n.__dict__.update({k: (list(v) if isinstance(v, list) and k in self.names else v) for k, v in S.__dict__.items()})
        n.ev = []
        return n

    def put(self, **f):
        """A new segment: a ball loose in mid-table and a game under way, with
        the fields given. (t is a word's end away, so that a count that is a
        dword in the model is one in the guest)"""
        S = self.S = self.clone(self.base)
        S.reset()
        S.state, S.timer, S.t, S.gate = self.mod.ST_PLAY, 0, 65400, 0
        S.x, S.y = (150 * 256, 260 * 256) if self.eh else (150 * 256, 300 * 256)
        for k, v in f.items():
            assert k in self.names, k
            setattr(S, k, list(v) if isinstance(v, (list, tuple)) else v)
        self.open()
        return S

    def open(self):
        self.seg = dict(state=None, keys=[], snaps=[], events=[])
        self.stages[-1]["segs"].append(self.seg)

    def step(self, k):
        S = self.S
        if self.seg["state"] is None:
            self.seg["state"] = flat(S, self.names)
        S.step(k)
        self.seg["keys"].append(k)
        self.seg["snaps"].append(flat(S, self.names))
        self.seg["events"].append(list(S.ev))

    def run(self, n, keys=0):
        """n steps: a key byte held, a list of them, or a player's keys()"""
        for i in range(n):
            self.step(keys() if callable(keys) else keys[i % len(keys)] if isinstance(keys, (list, tuple)) else keys)

    def auto(self, n, seed):
        self.run(n, self.ck.Auto(self.S, seed).keys)

    def until(self, what, limit, keys=0, then=0):
        """Steps until an event (or a test of the model) is met, and `then` more"""
        code = self.ev.get(what) if isinstance(what, str) else None
        for i in range(limit):
            self.run(1, keys)
            if any(e >> 8 == code for e in self.S.ev) if code else what(self.S):
                self.run(then, keys)
                return i
        raise AssertionError("%s %s: %r not met in %d steps (%s)" % (self.table, self.card, what, limit, self.stages[-1]["name"]))

    # --- a place to stand -------------------------------------------------------
    def spots(self, region):
        """The middles of a region's cells"""
        r = self.S.R[region] if isinstance(region, str) else region
        out = [((i % 80) * 1024 + 512, int((i // 80 * 4 + 2) * 307.2)) for i, v in enumerate(self.S.REGS) if v == r]
        assert out, region
        return out[::max(1, len(out) // 12)]

    def aim(self, event, arg=None, at=None, level=0, within=30, keys=0, speeds=(1.0, 2.5, 4.0), ds=(0, 6, 12, 18), up=None):
        """The ball is put by a target - at: a region's name, or places - and at
        it, so that `event` (with `arg`) is what its next steps raise and nothing
        is awarded before it. The first place of a fixed search that does it."""
        import math
        S, code = self.S, self.ev[event]
        assert self.seg["state"] is None, "aim is for a segment's beginning"
        spots = self.spots(at) if isinstance(at, (str, int)) else [at] if isinstance(at, tuple) else at
        S.state, S.timer = self.mod.ST_PLAY, 0
        ON[0], v = False, 256 * 140.0 / RATE[self.card]
        try:
            for (px, py) in spots:
                for d in ds:
                    for q in range(16):
                        c, s = math.cos(q * math.pi / 8), math.sin(q * math.pi / 8)
                        x, y = int(px - c * d * 256), int(py - s * d * 256)
                        if S.cell(level, x, y):
                            continue
                        for sp in speeds:
                            if up is not None and (s < 0) != up:
                                continue
                            T = self.clone(S)
                            T.x, T.y, T.vx, T.vy, T.level = x, y, int(c * sp * v), int(s * sp * v), level
                            T.reg = 0
                            start = (T.x, T.y, T.vx, T.vy)
                            for _ in range(within):
                                T.step(keys)
                                got = [e for e in T.ev if e >> 8 not in (self.ev["FLIP"], self.ev["LAUNCH"])]
                                if any(e >> 8 == code and (arg is None or e & 255 == arg) for e in got):
                                    S.x, S.y, S.vx, S.vy = start
                                    S.level, S.reg = level, 0
                                    return
                                if got or T.state != self.mod.ST_PLAY:
                                    break
        finally:
            ON[0] = True
        raise AssertionError("%s %s: nowhere to stand for %s %s" % (self.table, self.card, event, arg))

    def count(self, event):
        """Steps from here, no key, until the event"""
        C, code, was = self.clone(self.S), self.ev[event], ON[0]
        ON[0] = False
        for n in range(1, 400):
            C.step(0)
            if any(e >> 8 == code for e in C.ev):
                ON[0] = was
                return n
        raise AssertionError("no %s" % event)

    def aim_on(self, *a, **k):
        """aim from the state as it has become: a segment of its own"""
        self.S = self.clone(self.S)
        self.open()
        self.aim(*a, **k)

    def need(self, cond, box, v=4.0, keys=0, within=12, tries=4000, then=6, level=0, seed=7, **f):
        """A segment for ONE ANSWER OF ONE CONDITION ("function: its text = true"):
        starts are drawn in a box of the table (x0, x1 in pixels, y0, y1 in lines),
        at speeds up to v in any direction, till one gives the answer within so many
        steps. The draw is a fixed one, so a script is the same every time."""
        import math
        k, want = cond.rsplit(" = ", 1)
        want = 1 if want == "true" else 2
        base = self.put(**f)
        r, u = seed * 7919 + 12345, 256 * 140.0 / RATE[self.card]

        def rnd(a, b):
            nonlocal r
            r = (r * 1103515245 + 12345) & 0x7FFFFFFF
            return a + (b - a) * ((r >> 8) % 4096) / 4095.0
        ON[0] = False
        try:
            for _ in range(tries):
                S = self.clone(base)
                S.x, S.y = int(rnd(box[0], box[1]) * 256), int(rnd(box[2], box[3]) * 307.2)
                q, sp = rnd(0, 2 * math.pi), rnd(0, 1) ** 2 * v * u
                S.vx, S.vy, S.level = int(math.cos(q) * sp), int(math.sin(q) * sp), level
                if S.cell(level, S.x, S.y):
                    continue
                start = (S.x, S.y, S.vx, S.vy)
                TRY.clear(); TRY[k] = 0
                for n in range(within):
                    S.step(keys)
                    if TRY[k] & want:
                        break
                    if S.state != self.mod.ST_PLAY:
                        break
                if TRY[k] & want:
                    base.x, base.y, base.vx, base.vy = start
                    base.level = level
                    break
            else:
                raise AssertionError("%s %s: %d starts and none gives %r" % (self.table, self.card, tries, cond))
        finally:
            ON[0] = True
            TRY.clear()
        self.run(n + 1 + then, keys)


def stages_eh(D):
    M, S0 = D.mod, D.base
    T, K = S0.T, S0.K
    L, Rt, P, NL, NR, NU = M.K_LEFT, M.K_RIGHT, M.K_PLUNGE, M.K_NL, M.K_NR, M.K_NU
    hole = (T["hole"]["x"], T["hole"]["y"])
    worm = lambda i: (T["worms"][i]["x"], T["worms"][i]["y"])                          # noqa: E731
    drop = lambda i: ((T["drops"][i]["rect"][2] + 6) * 256, int((T["drops"][i]["rect"][1] + 5) * 307.2))   # noqa: E731
    moon = lambda i: tuple(T["moon"]["pos"][i])                                        # noqa: E731
    bump = lambda i: tuple(T["bumpers"][i])                                            # noqa: E731
    HOLD = K["HOLE_HOLD"]
    # the end of the ramp's wire: level 1, over the left inlane
    wire = [(x * 256, T["ramp"]["end_y"] - d * 256) for d in (1, 4) for x in range(10, 79)]

    def ramp():
        D.aim("RAMP_DONE", at=wire, level=1, ds=(0,), speeds=(1.0,))

    def arch(side):
        """an orbit whose lane was entered on `side`, about to be made at the arch"""
        D.S.orb_side, D.S.orb_t = side, D.S.t - 100
        D.aim("ARCH", 1 - side, at="ARCH_TOP", ds=(6, 12, 18), speeds=(2.5,))

    # (what the third lock begins: a ball served, or the finale once the model has one)
    after, FIN = ("FINALE", HOLD + K["FIN_T"] + 60) if hasattr(S0, "fin") else ("SERVE", HOLD + 60)
    D.stage("the third lock", "LOCK 3", "SINGULARITY", "JACKPOT 2", "locks held 2")
    D.put(locks=2)
    D.run(1)
    D.put(lock_lit=1, locks=2, score=12345)
    D.aim("HOLE", at=hole)
    D.until(after, FIN, then=20)
    D.auto(700, 5)
    D.stage("the third lock in a mode", "the third lock in a mode", "a lit lock is taken before an open hole", "a lock taken in a mode")
    D.put(lock_lit=1, locks=2, mode=1, mode_t=600, hole_lit=1, next_mode=2)
    D.aim("HOLE", at=hole)
    D.until(after, FIN, then=20)
    D.stage("locks 1 and 2; a saved ball locked", "LOCK 1", "LOCK 2", "a saved ball is locked", "a ball served after a lock")
    D.put(lock_lit=1, locks=1, saved=1, save_t=0)
    D.aim("HOLE", at=hole)
    D.until("SERVE", HOLD + 60, then=20)
    D.auto(600, 9)                                     # (launched, that ball has its save)
    D.put(lock_lit=1, saved=1)
    D.aim("HOLE", at=hole)
    D.run(60, [L, L, 0, 0, Rt, 0])                     # (a lane change in a hold)
    D.put(lock_lit=1, tilted=1, tilt_m=K["TILT_MAX"])  # (locked in a tilt: the next ball has none on it)
    D.aim("HOLE", at=hole)
    D.until("SERVE", HOLD + 60, then=1)
    assert not D.S.tilted and not D.S.tilt_m, "the ball served after a lock is tilted"

    D.stage("the tilt: a nudge short of it", "TILT", "a flipper key in a tilt", "an award in a tilt pays nothing",
            "a tilted ball ends: no bonus", "a tilted ball is not saved")
    D.put(tilt_m=K["TILT_MAX"] - K["TILT_ADD"] + 1, bonus=40, mult=3, save_t=2000, mode=2, mode_t=2000)
    D.run(1)                                           # (at the limit exactly: no tilt)
    D.run(4, [NL, NL, 0, 0])
    D.run(K["NUDGE_COOL"] + 4)
    D.run(8, [NR, 0])
    D.run(60, [L | Rt] * 5 + [0] * 5)
    seg = D.clone(D.S)
    for ev, at, arg in (("DROP", drop(2), None), ("HOLE", hole, None), ("KICKBACK", "KICKBACK", None), ("DRAIN", "DRAIN", None)):
        D.S = D.clone(seg)
        D.open()
        D.aim(ev, arg, at=at, speeds=(1.0, 2.5), up=False if ev == "KICKBACK" else None)
        D.until(ev, 40, L, then=60)
    D.run(K["BONUS_T"] + 20)
    D.stage("a tilt by three nudges, and the last ball lost in one", "TILT", "the game ends in a tilt", "a flipper key in a tilt")
    D.put(ball=3, bonus=7, mult=2)
    for k in (NL, NR, NU):
        D.run(4, k)
        D.run(K["NUDGE_COOL"] + 2)
    D.run(20, L)
    seg = D.clone(D.S)
    assert seg.tilted
    D.S = seg
    D.open()
    D.aim("DRAIN", at="DRAIN")
    D.until("OVER", 40, then=60, keys=[L, 0])

    D.stage("Time Dilation: everything twice", *["mode 1: a %s" % w for w in (
        "ramp", "orbit", "HORIZON target", "stand-up", "bumper", "hole", "wormhole", "moon", "top lane", "outlane")])
    m1 = dict(mode=1, mode_t=K["MODE_T"], next_mode=2)
    each(D, m1, hole, worm, drop, moon, bump, ramp, arch)
    D.put(**m1)
    D.S.x, D.S.y = T["slow_zone"][0] + 40 * 256, T["slow_zone"][1] + 1024
    D.auto(500, 3)                                     # (the slow zone, and in and out of it)

    D.stage("Gravity Shift: the hole three times as strong, and 10,000 in it", "JACKPOT 1", "mode 2: a hole",
            "mode 2's clock stands in a hold", *["mode 2: a %s" % w for w in ("ramp", "orbit", "bumper")])
    m2 = dict(mode=2, mode_t=K["MODE_T"], next_mode=3)
    D.put(**m2)
    D.S.x, D.S.y = hole[0] + 34 * 256, hole[1] - 40 * 256
    D.run(200)
    each(D, m2, hole, worm, drop, moon, bump, ramp, arch)
    D.put(**m2)
    D.aim("HOLE", at=hole)
    D.until("EJECT", HOLD + 60, then=200)

    D.stage("Lights Out: the ramp and the orbits x5", "mode 3: a ramp", "mode 3: a orbit",
            "an orbit of 1000 x5", "an orbit of 2000 x5")
    m3 = dict(mode=3, mode_t=K["MODE_T"], next_mode=4)
    each(D, m3, hole, worm, drop, moon, bump, ramp, arch)
    for side in (0, 1):
        D.put(last_orbit=1 - side, **m3)
        arch(side)
        D.until("ORBIT_DONE", 40, then=30)
        D.put(last_orbit=side, **m3)
        arch(side)
        D.until("ORBIT_DONE", 40, then=30)

    D.stage("Hawking Radiation: ten hits, each worth more", *["Hawking: a hit at %d x 500" % i for i in range(1, 11)])
    m4 = dict(mode=4, mode_t=15 * RATE[D.card], next_mode=5, mult=5)
    for h in range(1, 11):
        D.put(hawk=h, **m4)
        D.aim("BUMPER", h % 3, at=bump(h % 3), ds=(18, 22, 26))
        D.until("BUMPER", 40, then=12)
    each(D, dict(m4, hawk=9), hole, worm, drop, moon, bump, ramp, arch)
    D.stage("mode 4 with 15 s left, played out", "MODE_END 4", "mode 4: a bumper")
    D.put(hawk=9, **m4)
    D.aim("BUMPER", 0, at=bump(0), ds=(18, 22, 26))
    D.until("MODE_END", 40 * RATE[D.card], D.ck.Auto(D.S, 4).keys, then=60)

    D.stage("Spaghettification: 2,500 a target", "mode 5: a HORIZON target", "mode 5: a stand-up")
    m5 = dict(mode=5, mode_t=K["MODE_T"], next_mode=1)
    each(D, m5, hole, worm, drop, moon, bump, ramp, arch)
    for i in range(4):
        D.put(kickback=0, moon=7, **m5)
        D.aim("STANDUP", i, at="STANDUP%d" % (i + 1))
        D.until("STANDUP", 40, then=20)

    D.stage("every mode begun and ended by its clock", *["MODE_END %d" % i for i in range(1, 6)] + ["MODE %d" % i for i in range(1, 6)]
            + ["mode %d's clock stands in a hold" % i for i in range(1, 6)] + ["a mode replaced by a mode"])
    for i in range(1, 6):
        D.put(hole_lit=1, next_mode=i, mode=(i + 1) % 6, mode_t=50 if (i + 1) % 6 else 0)
        D.aim("HOLE", at=hole)
        D.until("HOLE", 40, then=30)
        D.put(mode=i, mode_t=3, save_t=2, skill_t=1, tilt_m=2)
        D.run(8)
        D.put(mode=i, mode_t=30)
        D.aim("WORM", at=worm(i & 1))
        D.until("MODE_END", K["WORM_HOLD"] + 60, then=10)
        D.put(mode=i, mode_t=900, bonus=3)
        D.aim("DRAIN", at="DRAIN")
        D.until("DRAIN", 40, then=30)

    D.stage("the multiplier to its end, and every bonus", "multiplier x6", "the lanes at x6",
            *["a bonus counted at x%d" % i for i in range(1, 7)] + ["the bonus's hold cut short"])
    for m in range(1, 7):
        lane = (m - 1) % 3
        D.put(mult=m, lanes=7 & ~(1 << lane), bonus=700 * m, skill_t=50, skill_lane=lane if m & 1 else (lane + 1) % 3)
        D.aim("TOPLANE", lane, at="TOPLANE%d" % (lane + 1))
        D.until("LANES", 40, then=20)
        D.put(mult=m, bonus=700 * m, score=65000 * m)
        D.aim("DRAIN", at="DRAIN")
        D.until("DRAIN", 40, then=K["BONUS_MIN"] - 6)
        D.run(20, [L if m & 1 else P] * 10 + [0] * 10)
        D.run(6, Rt if m & 1 else L)
    D.stage("the kickback, lit and not", "KICKBACK", "OUTLANE 0")
    for lit in (1, 0):
        D.put(kickback=lit)
        D.aim("OUTLANE", 0, at="OUTLANE_L", up=False)
        D.until("KICKBACK" if lit else "DRAIN", 600, then=90)
    D.stage("a save, and the save's own ball", "SAVED", "the ball a save served is lost", "BALL_END 2")
    D.put(ball=2, save_t=400, bonus=5)
    D.aim("DRAIN", at="DRAIN")
    D.until("DRAIN", 40, then=K["SERVE_T"] + 60)
    D.run(4 * K["PL_SUB"] + 3, P)
    D.until("LAUNCH", 400, then=30)
    D.put(ball=2, saved=1, bonus=5)
    D.aim("DRAIN", at="DRAIN")
    D.until("DRAIN", 40, then=30)
    D.stage("the last ball, in a mode", "OVER", "BALL_END 3")
    D.put(ball=3, mode=3, mode_t=500, bonus=12, mult=6, locks=2, score=0x1FFF0)
    D.aim("DRAIN", at="DRAIN")
    D.until("OVER", 40, then=60, keys=[L, 0, Rt])

    D.stage("the bank: the last target, and it waits for the ball", "HORIZON", "the bank stands again")
    for i in range(7):
        D.put(drops=1 << i, lock_lit=0)
        D.aim("DROP", i, at=drop(i), ds=(6, 12))
        D.until("HORIZON", 40, then=20)
    D.put(drops=0, drop_t=2)
    D.S.x, D.S.y = drop(3)[0], drop(3)[1]              # (in its columns and rows, and out of each)
    D.run(80)
    for x, y in ((drop(3)[0] + 40 * 256, drop(3)[1]), (drop(3)[0], drop(0)[1] - 40 * 256), (drop(3)[0], drop(6)[1] + 40 * 256)):
        D.put(drops=0, drop_t=1)
        D.S.x, D.S.y = x, y
        D.run(3)
    D.stage("sixteen launches", *["plunger place %d" % i for i in range(16)])
    for i in range(16):
        S = D.put()
        S.x, S.y, S.gate, S.reg = T["plunger"]["x"], T["plunger"]["rest_y"] - 512, 1, S.R["PLUNGER"]
        S.charge = i * K["PL_SUB"]
        D.run(1 + (K["PL_SUB"] if i == 15 else 0), P)
        D.run(40)
    D.stage("what is struck: the moon at its eight places, the walls and the lanes", *["the moon hit at place %d" % i for i in range(8)])
    for i in range(8):
        D.put(moon=i)
        D.aim("MOON", at=moon(i), ds=(18, 22))
        D.until("MOON", 40, then=30)
    each(D, {}, hole, worm, drop, moon, bump, ramp, arch, everything=True)
    D.stage("the rules' own corners", "an orbit of 2000", "INLANE 0", "INLANE 1", "ORBIT 0", "ORBIT 1")
    for i in (0, 1):
        D.put(last_orbit=1 - i)
        arch(i)
        D.until("ORBIT_DONE", 45, then=12)
        D.put(orb_side=i, orb_t=D.S.t - 100)           # (back over the arch to the side it came from)
        D.aim("ARCH", i, at="ARCH_TOP", ds=(6, 12, 18), speeds=(2.5,))
        D.until("ARCH", 45, then=6)
        D.put(orb_side=i, orb_t=D.S.t - K["ORBIT_WIN"] - 40)     # (too long ago)
        D.aim("ARCH", 1 - i, at="ARCH_TOP", ds=(6, 12, 18), speeds=(2.5,))
        D.until("ARCH", 45, then=6)
        D.put()
        D.aim("INLANE", i, at="INLANE_" + "LR"[i])
        D.until("INLANE", 45, then=60)
        D.put(kickback=0)
        D.aim("ORBIT", i, at="SPIN_" + "LR"[i], up=True, speeds=(4.0, 5.5))
        D.until("ORBIT", 45, then=60)
    D.put(skill_t=50, save_t=50, tilt_m=300)           # (a hold: these two stand, the meter does not)
    D.aim("HOLE", at=hole)
    D.until("EJECT", HOLD + 60, then=80)
    D.put(tilted=1, tilt_m=K["TILT_MAX"])              # (nudged on, in a tilt)
    D.run(6, [NL, 0])
    D.put(level=1)
    D.S.x, D.S.y = 250 * 256, int(230 * 307.2)         # (no nudge reaches the ramp)
    D.run(12, [NU, 0, NL, 0, NR, 0])
    D.put(drops=0, drop_t=1)
    D.S.x, D.S.y = 18 * 256, drop(3)[1]                # (left of the bank: it is clear)
    D.run(3)
    S = D.put()
    S.x, S.y, S.gate, S.reg = T["plunger"]["x"], T["plunger"]["rest_y"] - 512, 1, S.R["PLUNGER"]
    S.charge = K["PL_MAX"] - 2
    D.run(6, P)                                        # (held against the stop)
    D.run(30)
    S = D.put(tilted=1, tilt_m=500)                    # (a tilt stops no kickback)
    D.aim("KICKBACK", at="KICKBACK", up=False)
    D.until("KICKBACK", 40, then=30)

    D.stage("the exact limits, and each side of them", "TILT", "LANES", "RAMP_IN", "RAMP_BACK", "SERVE")
    for v in range(1, 7):
        for k in (L, Rt, L | Rt):
            D.put(lanes=v)
            D.run(4, [k, k, 0, 0])
    D.put(lanes=5)
    D.run(2, L)                                        # (the lit lamps moved: the lane under the ball is the third)
    D.aim_on("TOPLANE", 2, at="TOPLANE3")
    D.until("LANES", 40, then=4)
    for i in range(3):
        D.put(state=M.ST_DRAINED, timer=2, skill_lane=i)
        D.run(4)
    for more in (1, 2):
        D.put(tilt_m=K["TILT_MAX"] - K["TILT_ADD"] + more)
        D.run(6, [NL, 0, 0])
        D.put(state=M.ST_DRAINED, timer=K["BONUS_T"] - K["BONUS_MIN"] + more - 1, bonus_hold=1)
        D.run(6, [P, 0, 0])
        D.put(orb_side=0)
        D.aim("ARCH", 1, at="ARCH_TOP", ds=(6, 12, 18), speeds=(2.5,))
        n = D.count("ARCH")
        D.S.orb_t = D.S.t + n - K["ORBIT_WIN"] + more - 1
        D.run(n + 4)
    D.put()
    D.aim("RAMP_IN", at="RAMP_IN", up=True, speeds=(3.0, 4.5))
    D.until("RAMP_IN", 40, then=60)
    D.put()
    D.aim("RAMP_BACK", at="RAMP_IN", level=1, up=False, speeds=(1.0, 2.0))
    D.until("RAMP_BACK", 40, then=30)
    D.need("ball_step: (r14(self.vx * T[\"ramp\"][\"dx\"] + self.vy * T[\"ramp\"][\"dy\"])) > K[\"RAMP_VMIN\"] = false",
           box=(200, 256, 328, 352), v=1.0)

    # THE PHYSICS' OWN BRANCHES: a start for each, looked for (Director.need)
    D.stage("the step's own branches")
    near = lambda p, a: (p[0] / 256 - a, p[0] / 256 + a, p[1] / 307.2 - a, p[1] / 307.2 + a)       # noqa: E731
    physics(D, near, [f["swing"] for f in S0.FL], dict(), (90, 210, 520, 580))
    g, mo = S0.GATE, near(moon(3), 20)
    gb = (g[0] * 2 - 30, 320, 2, 110)
    for c, k in (
            ("bounce: vn >= 0 = true", dict(box=mo)),
            ("bounce: v2 < kick = false", dict(box=(40, 100, 440, 520), v=6)),
            ("move: -vn >= K[\"KICK_MIN\"] = false", dict(box=(40, 100, 440, 520), v=0.4)),
            ("move: -vn >= K[\"KICK_MIN\"] #2 = false", dict(box=(210, 262, 90, 142), v=0.5)),
            ("move: hd >= 0 #2 = true", dict(box=(40, 56, 258, 340), drops=0b1010101)),
            ("move: self.drops & (1 << hd) = true", dict(box=(40, 56, 258, 340), drops=0b1010101)),
            ("move: self.drops & (1 << hd) = false", dict(box=(40, 56, 258, 340), drops=0b1010101)),
            ("ball_step: d > 0 = false", dict(box=mo, tries=30000)),
            ("ball_step: self.cell(self.level, self.x, self.y) = true", dict(box=near((S0.FL[2]["px"], S0.FL[2]["py"]), 40), v=6, within=20,
                                                                             fp=[162, 162, 205], tries=30000)),
            ("ball_step: self.cell(0, self.x, self.y) == 0 #2 = false", dict(box=(0, 100, 300, 600), level=1)),
            ("ball_step: dx > -cr #2 = false", dict(box=near(worm(0), 14))),
            ("ball_step: self.vy > 0 #2 = false", dict(box=(6, 30, 534, 556))),
            ("ball_step: self.vy > -64 = false", dict(box=(298, 314, 540, 550), gate=1)),
            ("ball_step: self.vy < 64 = false", dict(box=(298, 314, 530, 550), gate=1)),
            ("ball_step: v > self.spin_v[k] = false", dict(box=(8, 28, 325, 355), spin_v=[4000, 4000])),
            ("ball_step: cx >= g[0] = false", dict(box=gb, gate=1)),
            ("ball_step: row < g[1] + g[3] = false", dict(box=gb, gate=1)),
            ("cell: row >= self.ROWS = true", dict(box=(0, 320, 580, 599), v=6)),
            ("region: i >= 12000 = true", dict(box=(0, 320, 580, 599), v=6))):
        D.need(c, **dict(dict(moon=3), **k))


def physics(D, near, swing, f, two):
    """The flippers' branches, any table's: struck from the wrong side, near the
    hub, a ball lying on a round end - and the same slower and faster."""
    import math
    S0 = D.base

    def end(i):                                        # over the flipper's end, held up
        F = S0.FL[i]
        a = (F["rest"] + F["dir"] * swing[i]) * math.pi / 512
        x, y = F["px"] / 256 + F["len"] / 256 * math.cos(a), (F["py"] + F["len"] * math.sin(a)) / 307.2
        return (x - 9, x + 9, y - 14, y - 6)
    fl = lambda i, a: near((S0.FL[i]["px"], S0.FL[i]["py"]), a)                         # noqa: E731
    up = dict(f, fp=list(swing), keys=3, v=0.2, within=20, tries=8000)
    for c, k in [("flippers_move: wl < K[\"WCAP_MIN\"] = true", dict(box=fl(0, 12), keys=1)),
                 ("flipper_hit: u > 0 = false", dict(box=fl(0, 12), keys=1)),
                 ("flipper_hit: vn0 > -K[\"REST_V\"] = true", dict(box=two, v=0.3)),
                 ("flipper_hit: self.vx > -K[\"CREEP_V\"] = false", dict(box=two, v=2)),
                 ("flipper_hit: self.vx < K[\"CREEP_V\"] = false", dict(box=two, v=2)),
                 ("flipper_hit: nx > 0 = true", dict(box=two, v=0.3)), ("flipper_hit: nx < 0 = true", dict(box=two, v=0.3)),
                 ("flipper_hit: c >= 0 = true", dict(up, box=end(0))), ("flipper_hit: c >= 0 = false", dict(up, box=end(1)))]:
        D.need(c, **dict(f, **k) if "fp" not in k else k)
    for i in range(len(S0.FL)):
        for side in (-1, 1):
            D.need("flipper_hit: sn != side = true", box=fl(i, 40), keys=3 if side > 0 else 0,
                   **dict(f, fside=[side if j == i else 0 for j in range(len(S0.FL))], **({"band": (3, 3, 1, 2)[i]} if D.table == "k640" else {})))


def each(D, f, hole, worm, drop, moon, bump, ramp, arch, everything=False):
    """One of each award with the fields f: what a mode pays for it."""
    def go(ev, arg=None, then=12, **k):                                              # noqa: E306
        D.put(**dict(dict(kickback=0), **f))
        D.aim(ev, arg, **k)
        D.until(ev, 45, then=then)
    go("HOLE", at=hole)
    for i in (0, 1) if everything else (0,):
        go("WORM", i, at=worm(i))
        go("SPIN", i, at="SPIN_" + "LR"[i], speeds=(4.0, 5.5), within=45)
        go("OUTLANE", i, at="OUTLANE_" + "LR"[i], up=False)
        go("SLING", i, at="SLING_" + "LR"[i], ds=(18, 24, 30))
        D.put(**f)
        arch(i)
        D.until("ORBIT_DONE", 45, then=12)
    for i in range(7) if everything else (1, 4):
        go("DROP", i, at=drop(i), ds=(6, 12))
    for i in range(4) if everything else (0, 3):
        go("STANDUP", i, at="STANDUP%d" % (i + 1))
    for i in range(3) if everything else (1,):
        go("BUMPER", i, at=bump(i), ds=(18, 22, 26))
        go("TOPLANE", i, at="TOPLANE%d" % (i + 1))
    go("MOON", at=moon(3), ds=(18, 22))
    D.put(**f)
    ramp()
    D.until("RAMP_DONE", 45, then=12)


def stages_k640(D):
    M, S0 = D.mod, D.base
    T, K, R = S0.T, S0.K, S0.R
    L, Rt, P, NL, NR, NU = M.K_LEFT, M.K_RIGHT, M.K_PLUNGE, M.K_NL, M.K_NR, M.K_NU
    drive, speaker, pc = [(T[k]["x"], T[k]["y"]) for k in ("drive", "speaker", "pc")]
    chip = lambda i: (int((S0.DROPS[i][0] + 8) * 512), int((S0.DROPS[i][1] + 5) * 614.4))    # noqa: E731
    bug = lambda i: tuple(T["bug"]["pos"][i])                                          # noqa: E731
    OPEN = dict(gate=1, bug_on=0, bug_t=5000)          # (the drive open, the bug out of the way)

    def put(**f):
        S = D.put(**f)
        if "lit" not in f:
            M.relight(S)                               # (as the rules left it: by the cards and the parts)
            S.ev = []
        return S

    def bus(i, **f):
        """over slot i, a flipper's press away from going down it"""
        put(**dict(dict(state=M.ST_BUS, x=T["slots"][i], y=T["bus"]["y"], reg=R["BUS"]), **f))
        D.run(1)
        D.until("SLOT", 4, L, then=30)

    def below(i, **f):
        put(**f)
        D.aim("SLOT", 8 | i, at=R["GATE1"] + i, up=True, speeds=(3.0, 4.5))
        D.until("SLOT", 40, then=40)

    def lost(then=30, **f):
        put(**f)
        D.aim("DRAIN", at="DRAIN")
        D.until("DRAIN", 40, then=then)

    def read(then=30, **f):
        """the drive takes the ball"""
        put(**dict(OPEN, **f))
        D.aim("DISK", at="DRIVE", ds=(0, 4, 8), speeds=(1.0, 2.5))
        D.until("DISK", 40, then=then)

    cards = lambda **k: [k.get(n, 0) for n in M.CARD_NAMES]                              # noqa: E731
    D.stage("the fifteen cards, from the bus and from below",
            *["%s card %d fitted" % (n, i) for n in M.CARD_NAMES for i in (1, 2, 3)]
            + ["%s %s" % (w, h) for w in ("a card fitted", "the lit card fitted", "a card that is not the lit one", "a full slot",
                                          "a card short of parts") for h in ("from the bus", "from below")]
            + ["the bus keeps the ball for a VIDEO card", "a hold where it is: clip video"])
    for i, n in enumerate(M.CARD_NAMES):
        for c in range(3):
            (bus if (i + c) & 1 else below)(i, cards=cards(**{n: c}), parts=c + 1)
            (below if (i + c) & 1 else bus)(i, cards=[3 if j != i else c for j in range(5)], parts=9)
        for go in (bus, below):
            go(i, cards=cards(**{n: 3}), parts=9)      # (full)
            go(i, cards=cards(**{n: 2}), parts=i % 3)  # (short of one, two or three)
    below(0, cards=cards(VIDEO=1), parts=2)
    D.run(K["HOLD_VIDEO"] + 300)                       # (the clip on the bus, and off it by itself)
    bus(0, cards=cards(VIDEO=0), parts=1)
    D.run(K["HOLD_VIDEO"] + 60)
    D.stage("the bus lets go by itself after its turns", "the bus lets go by itself")
    put(state=M.ST_BUS, x=T["slots"][2], y=T["bus"]["y"], reg=R["BUS"], turns=2)
    D.until("OFFBUS", 1200, then=60)

    D.stage("the five programs, each from the drive to its end", *["program %d started" % i for i in range(1, 6)]
            + ["program %d run to its end" % i for i in range(1, 6)] + ["program %d ended by the drain" % i for i in range(1, 6)]
            + ["a disk read with DISK %d" % i for i in (1, 2, 3)] + ["a disk read in a program", "a disk read, the drive not lit"])
    for n in range(1, 6):
        read(dlit=1, next_mode=n, cards=cards(DISK=1 + n % 3), then=K["HOLD_DISK"] + 200 if n == 2 else 30,
             drops=0x00FF00 if n == 2 else M.ALL_CHIPS, found=16 if n == 2 else 0)
        put(mode=n, mode_t=3, progs=(1 << n - 1) - 1)
        D.run(6)
        lost(mode=n, mode_t=900, kb=3)
    read(dlit=1, mode=3, mode_t=900, cards=cards(DISK=2))
    read(dlit=0, cards=cards(DISK=2))
    read(dlit=0, cards=cards(DISK=3), next_mode=5)

    D.stage("DEBUG: each bug worth more, and it comes back sooner", "DEBUG: bug 1", "DEBUG: bug 2", "DEBUG: bug 3 or more", "SWITCHLIT")
    for n in range(4):
        put(mode=M.DEBUG, mode_t=2000, debug_n=n, bug_i=3 * n, kickback=n & 1, bug_t=60)
        D.aim("BUG", at=bug(3 * n))
        D.until("BUG", 40, then=(K["BUG_BACK"] >> 1) + (K["BUG_T"] if n == 3 else 0) + 10 if n > 1 else 20)
    put(bug_i=12, bug_t=2)
    D.run(6)
    D.stage("MEMTEST: the bank again, a chip 2,000", "MEMTEST: a chip")
    for i in (0, 9, 23):
        put(mode=M.MEMTEST, mode_t=900, drops=1 << i | 0x100, chipn=i % 8)
        D.aim("CHIP", i, at=chip(i))
        D.until("CHIP", 40, then=20)
    D.stage("the captive ball's five steps, and in BENCHMARK", "HALT", "HLT", "HLT with the extra ball lit", "a hold where it is: clip halt",
            *["PC step %d%s" % (i, w) for i in range(5) for w in ("", " in BENCHMARK")])
    for bench in (0, 1):
        for k in range(5):
            h = K["PC_STEP"][k] + 3 if k < 4 else T["pc"]["top"] - 2
            put(mode=M.BENCHMARK if bench else 0, mode_t=900 * bench, pcup=1, pch=h if k == 4 else h - 40 - K["G"], pcv=40 if k == 4 else K["G"],
                xlit=bench, pc_best=2, parts=2)
            D.until("PC", 60, then=K["HOLD_HALT"] + 40 if k == 4 else 40)
    put(state=M.ST_BUS, x=T["slots"][1], y=T["bus"]["y"], reg=R["BUS"], pcup=1, pch=T["pc"]["top"] - 2, pcv=60)
    D.until("HALT", 20, then=40)                       # (it stops nothing with the ball on the bus)
    for d in (0, 1, 2):
        put(**OPEN)
        D.aim("PCHIT", at=pc, ds=(16, 20, 26), speeds=((2.0, 4.0, 5.5)[d],))
        D.until("PC", 600, then=60)
    D.stage("RECALC: any slot 5,000, three of them 30,000", "RECALC", "RECALC: a slot from the bus", "RECALC: a slot from below")
    for i in range(5):
        for go, two in ((bus, 0b11), (below, 0b10100)):
            go(i, mode=M.RECALC, mode_t=2000, recalc=two, cards=cards(SOUND=3), parts=i % 3)
    D.stage("SCREEN SAVER: every touch 1,500 more", "SAVER: a touch", "PANEL 0", "PANEL 1", "SPEAKER")
    sv = dict(mode=M.SAVER, mode_t=900)

    def touches(**f):
        for i in range(3):
            put(**dict(OPEN, **f))
            D.aim("CAP", i, at=tuple(T["bumpers"][i]), ds=(18, 22, 26))
            D.until("CAP", 40, then=12)
        for i in (0, 1):                               # (the drive's shut door, the fan)
            put(**dict(OPEN, gate=i, **f))
            D.aim("PANEL", i, at="STANDUP%d" % (i + 1))
            D.until("PANEL", 40, then=12)
        put(**dict(OPEN, **f))
        D.aim("SLING", at="SLING_L", ds=(18, 24, 30))
        D.until("SLING", 40, then=12)
        for i in (0, 1, 2, 3):
            put(**dict(OPEN, cards=cards(SOUND=i), **f))
            if i:
                D.aim("SPEAKER", at=speaker, ds=(24, 28, 34))
                D.until("SPEAKER", 40, then=12)
            else:
                D.S.x, D.S.y = speaker
                D.run(30)                              # (none fitted: it is not there)
        put(**dict(OPEN, bug_on=1, bug_i=5, **f))
        D.aim("BUG", at=bug(5))
        D.until("BUG", 40, then=12)
        put(**dict(OPEN, **f))
        D.aim("PCHIT", at=pc, ds=(16, 20, 26))
        D.until("PCHIT", 40, then=12)
        put(**dict(OPEN, drops=1 << 12 | 1, **f))
        D.aim("CHIP", 12, at=chip(12))
        D.until("CHIP", 40, then=12)
    touches(**sv)
    touches(tilted=1, tilt_m=500, **sv)
    touches(mode=M.BOOTED, mode_t=900)

    D.stage("BOOT, from the drive to its end", "BOOT", "clip boot", "program 6 run to its end", "a ball lost while os8088 runs", "points x10", "points x20")
    read(dlit=1, progs=31, next_mode=1, cards=cards(VIDEO=3, DISK=1, TURBO=3), parts=9, then=K["HOLD_BOOT"] + 20)
    D.auto(1200, 2)
    lost(mode=M.BOOTED, mode_t=2000, saved=1, kb=4, then=K["SERVE_T"] + 30)
    put(mode=M.BOOTED, mode_t=40, progs=31, next_mode=3, turbo=1, cards=cards(TURBO=2), heat=100)
    D.run(60)
    read(dlit=1, progs=31, next_mode=2, cards=cards(VIDEO=2, DISK=1))     # (no VGA card: a program)
    read(dlit=1, progs=15, next_mode=5, cards=cards(VIDEO=3, DISK=1))

    D.stage("Turbo's heat", "HOT", "Space while it is too hot", "cooled, and Turbo again", *["Turbo on with TURBO %d" % i for i in (1, 2, 3)]
            + ["Turbo off by " + w for w in ("the heat", "the tilt", "the drain", "the key")])
    for lv in (1, 2, 3):
        put(cards=cards(TURBO=lv), heat=K["HEAT_MAX"] - 40 * K["HEAT_UP"][lv], bug_on=0, bug_t=5000)
        D.run(3, P)
        D.run(3)
        D.until("HOT", 80, then=6)
        D.run(4, [P, P, 0, 0])
        put(cards=cards(TURBO=lv), heat=5 * K["HEAT_DN"] + 1, hot=1)
        D.run(3, [P, 0, 0])
        D.run(6)
        D.run(4, [P, 0, 0, 0])
        D.run(12)
        D.run(3, [P, 0, 0])
        D.run(20)
        lost(cards=cards(TURBO=lv), turbo=1, heat=3000)
    put(cards=cards(TURBO=2), turbo=1, heat=3000, tilt_m=K["TILT_MAX"] - 100)
    D.run(4, [NL, 0])
    D.run(6, [P, 0])
    put(cards=cards(TURBO=1), state=M.ST_BUS, x=T["slots"][3], y=T["bus"]["y"], reg=R["BUS"])
    D.run(8, [P, 0, 0, 0])
    for st in (M.ST_FREEZE, M.ST_WAIT):                # (Space there is not Turbo's)
        put(cards=cards(TURBO=1), state=st, timer=30)
        D.run(6, [P, 0])
    put(cards=cards(), reg=0)
    D.run(6, [P, 0])
    put(turbo=1, cards=cards(TURBO=1))                 # (the wind, stronger)
    D.S.x, D.S.y = D.spots("WIND")[0]
    D.run(40)

    D.stage("the tilt", "TILT", "TILTWARN", "a flipper key in a tilt", "a chip in a tilt", "a slot in a tilt", "clip parity",
            "a tilted ball ends: no bonus", *["a tilted machine loses the ball to region %d" % i for i in (11, 12, 13)])
    put(tilt_m=K["TILT_MAX"] - K["TILT_ADD"] + 1, kb=9, save_t=900)
    D.run(1)
    D.run(4, [NL, NL, 0, 0])
    D.run(K["NUDGE_COOL"] + 4)
    D.run(8, [NU, 0])
    D.run(60, [L | Rt] * 5 + [0] * 5)
    put(**OPEN)
    D.run(K["NUDGE_COOL"] * 3 + 9, [NR] * 3 + [0] * K["NUDGE_COOL"])
    tl = dict(tilted=1, tilt_m=900, kb=9, cards=cards(MEMORY=2, DISK=1), parts=5)
    for ev, at in (("DRAIN", "DRIVE"), ("DRAIN", "BUS"), ("DRAIN", "DRAIN")):
        put(**dict(OPEN, mode=M.BOOTED if at == "BUS" else 0, mode_t=500 if at == "BUS" else 0, **tl))
        D.aim(ev, at=at)
        D.until(ev, 40, then=K["HOLD_PARITY"] - 20)
        D.run(K["BONUS_T"] - K["HOLD_PARITY"] + 60, [0, L, 0, 0])
    put(chipn=7, drops=1, **tl)
    D.aim("CHIP", 0, at=chip(0))
    D.until("CHIP", 40, then=K["DROP_RESET"] + 60)     # (the last to stand: the bank fills again all the same)
    assert D.S.drops, "no chip came back after a tilt took the last"
    for f in (dict(drops=0b11), dict(drops=1, drop_t=60)):              # (...and not for another, nor twice)
        put(**dict(tl, **f))
        D.aim("CHIP", 0, at=chip(0))
        D.until("CHIP", 40, then=10)
    below(1, **tl)
    put(kickback=1, **tl)
    D.S.x, D.S.y, D.S.vy = D.spots("SWITCH")[0][0], D.spots("SWITCH")[0][1] - 10 * 256, 200
    D.run(90)
    lost(ball=3, extra=0, **tl)
    D.stage("the last ball lost in a tilt", "the game ends in a tilt", "clip gameover")
    lost(ball=3, then=60, **tl)

    D.stage("the bonus by the MEMORY card, and its hold cut short", *["a bonus with MEMORY %d" % i for i in range(4)] + ["the bonus's hold cut short"])
    for i in range(4):
        lost(cards=cards(MEMORY=i), kb=24 + 20 * i, ball=1 + i % 2, then=K["BONUS_MIN"] - 6)
        D.run(20, [L, 0] if i & 1 else [P, 0])
        D.run(8)
    D.stage("memory full, the extra ball it lights, and that ball", "MEMFULL", "memory full, time 1", "memory full, time 2 or more", "EXTRA",
            "an extra ball played", "a hold where it is: clip memfull", "the bank stands again", "a part earned with nine", "BANK")
    for i in range(24):
        put(drops=1 << i, chipn=i % 8, fulls=i & 1, parts=9 if i & 1 else 8, found=23, kb=23)
        D.aim("CHIP", i, at=chip(i))
        D.until("CHIP", 40, then=20 if i else K["HOLD_MEMFULL"] + K["DROP_RESET"] + 60)
    for n in (6, 7):                                   # (...and short of eight parts: the eighth)
        put(drops=1 << n, chipn=n, parts=n, found=23, kb=23)
        D.aim("CHIP", n, at=chip(n))
        D.until("CHIP", 40, then=20)
    put(drops=1 << 5, drop_t=60)                       # (the last chip while the bank waits: no memory full)
    D.aim("CHIP", 5, at=chip(5))
    D.until("CHIP", 40, then=70)
    put(xlit=1, pcup=1, pch=T["pc"]["top"] - 2, pcv=60, parts=8)
    D.until("EXTRA", 20, then=20)
    for ball in (2, 3):
        lost(ball=ball, extra=1, kb=2, then=K["BONUS_T"] + 20)
    x, y = chip(11)
    for dx, dy in ((0, 0), (0, -60 * 256), (0, 60 * 256), (90 * 256, 0)):
        put(drops=0, drop_t=2, **OPEN)
        D.S.x, D.S.y = x + dx, y + dy
        D.run(60 if dx == dy == 0 else 3)
    put(drops=0, drop_t=2, state=M.ST_WAIT)
    D.run(4)
    D.stage("a save, the save's own ball, the last ball", "a ball saved", "the ball a save served is lost", "GAMEOVER", "LAUNCH", "clip post", "clip signal")
    lost(save_t=500, kb=3, then=K["SERVE_T"] + 20)
    D.run(2, L)
    D.until("OFFBUS", 1500, then=30)
    D.until("DRAIN", 3000, then=30)
    lost(saved=1, kb=3)
    lost(ball=3, then=60, mode=2, mode_t=300, kb=1)
    for ball in (1, 2):
        put(state=M.ST_WAIT, ball=ball, reg=0)
        D.S.x, D.S.y = T["wait"]
        D.run(3)
        D.until("ONBUS", 600, [Rt, P][ball - 1], then=10)
    D.stage("the switch, lit and not, and the lanes", "SWITCH", "OUTLANE", "INLANE", "SLIDE", "ROOF")
    for lit in (1, 0):
        put(kickback=lit)
        D.aim("OUTLANE", at="OUTLANE", up=False)
        D.until("SWITCH" if lit else "DRAIN", 600, then=90)
    for ev in ("INLANE", "SLIDE", "ROOF"):
        put()
        D.aim(ev, at=ev)
        D.until(ev, 40, then=60)
    put(**OPEN)
    D.aim("ONBUS", 1, at="BUS", up=True)
    D.until("ONBUS", 40, then=60)
    D.stage("the score's end", "the score's end")
    for sc, m in ((9999900, 0), (9900000, M.BOOTED), (9999999, 0)):
        put(score=sc, mode=m, mode_t=900 if m else 0, **OPEN)
        D.aim("PCHIT", at=pc, ds=(16, 20, 26), speeds=(4.0,))
        D.until("PC", 600, then=10)
    lost(score=9999000, kb=24, cards=cards(MEMORY=3))
    assert D.S.score == 9999999, "a bonus goes past the score's end"

    D.stage("two holds asked for at once: the longer stands", "MEMFULL", "HALT")
    top, G = T["pc"]["top"], K["G"]
    put(state=M.ST_BUS, x=T["slots"][0], y=T["bus"]["y"], reg=R["BUS"], cards=cards(), parts=1, pcup=1, pch=top - 2, pcv=60)
    D.run(1, L)                                        # (HLT's, then the VIDEO card's: shorter)
    D.run(K["HOLD_HALT"] + 20)
    put(drops=1 << 20, **OPEN)
    D.aim("CHIP", 20, at=chip(20))
    n = D.count("CHIP")
    D.S.pcup, D.S.pcv = 1, 300 + n * G                 # (at its top on the step the last chip falls)
    D.S.pch = top - sum(D.S.pcv - G * i for i in range(1, n + 1))
    D.run(n + K["HOLD_MEMFULL"] + 20)
    D.stage("the exact limits, and each side of them", "TILT", "HOT", "HALT")
    for more in (1, 2):
        put(tilt_m=K["TILT_MAX"] - K["TILT_ADD"] + more)
        D.run(6, [NL, 0, 0])
        put(state=M.ST_DRAINED, timer=K["BONUS_T"] - K["BONUS_MIN"] + more - 1, bonus_hold=K["BONUS_T"] - K["BONUS_MIN"])
        D.run(6, [P, 0, 0])
        put(score=9999898 + more, pcup=1, pch=5, pcv=K["G"])            # (NOP: 100)
        D.run(4)
        put(turbo=1, cards=cards(TURBO=1), heat=K["HEAT_MAX"] - K["HEAT_UP"][1] - 2 + more)
        D.run(4)
        put(cards=cards(TURBO=1), hot=1, heat=K["HEAT_DN"] - 1 + more)
        D.run(4)
        put(parts=6 + more, pcup=1, pch=top - 2, pcv=60)
        D.run(4)
        for i in range(4):                             # (half way from a slot to the next)
            put(state=M.ST_BUS, x=T["slots"][i] + 4095 + more - K["BUS_V"], y=T["bus"]["y"], reg=R["BUS"])
            D.run(4, [L, 0, 0, 0])
    put(**sv)                                          # (what is no touch is not paid as one)
    D.aim("INLANE", at="INLANE")
    D.until("INLANE", 40, then=6)
    D.stage("a tilt's own corners")
    tl.pop("cards"); tl.pop("parts")
    for k in range(5):
        put(pcup=1, pch=K["PC_STEP"][k] + 3 if k < 4 else top - 2, pcv=0 if k < 4 else 60, **dict(OPEN, **tl))
        D.run(4)
    put(**dict(tl, tilt_m=K["TILT_MAX"]))
    D.run(6, [NL, 0])
    lost(save_t=500, **tl)

    D.stage("the step's own branches")
    near = lambda p, a: (p[0] / 256 - a, p[0] / 256 + a, p[1] / 307.2 - a, p[1] / 307.2 + a)       # noqa: E731
    swing = [f["swing"] for f in S0.FL]
    physics(D, near, swing, dict(), (95, 225, 525, 585))
    bank = dict(box=(0, 160, 255, 335), v=5, drops=0x5A5A5A)
    fr = lambda i: dict(box=near((S0.FL[i]["px"], S0.FL[i]["py"]), 40), v=6, within=20, fp=swing, fup=1, tries=30000)     # noqa: E731
    for c, k in (
            ("move: -vn >= K[\"KICK_MIN\"] = false", dict(box=(45, 110, 450, 535), v=0.4)),
            ("move: -vn >= K[\"SLING_MIN\"] = false", dict(box=(45, 110, 450, 535), v=0.9)),
            ("move: nx < 0 = true", dict(box=(0, 320, 40, 580), v=0.3)),
            ("move: nx < 0 = false", dict(box=(0, 320, 40, 580), v=0.15, tries=30000, within=20)),
            ("move: r <= self.R[\"STANDUP4\"] = false", dict(box=(0, 320, 40, 580), v=6)),
            ("move: -vn >= K[\"KICK_MIN\"] #2 = false", dict(box=(262, 318, 95, 185), v=0.5)),
            ("move: i < K[\"PUSH_MAX\"] = false", bank), ("move: hd >= 0 #2 = true", bank),
            ("move: hd >= 0 #2 = false", dict(box=(0, 320, 40, 580), v=6, tries=20000)),
            ("move: self.drops & (1 << hd) = true", dict(bank, tries=20000)), ("move: self.drops & (1 << hd) = false", bank),
            ("cell: i >= 0 = false", dict(box=(2, 40, 262, 330), v=2, drops=0xFEFEFE)),
            ("cell: row >= self.ROWS = true", dict(box=(0, 320, 580, 599), v=6)),
            ("region: i >= 12000 = true", dict(box=(0, 320, 580, 599), v=6)),
            ("pc_hit: dx <= -r = true", dict(OPEN, box=near(pc, 34))),
            ("pc_hit: vn < 0 = false", dict(OPEN, box=near(pc, 20))),
            ("pc_hit: s < 12 = false", dict(OPEN, box=(196, 264, 320, 370), v=6)),
            ("pc_hit: -vn >= K[\"KICK_MIN\"] = false", dict(OPEN, box=near(pc, 24), v=0.3)),
            ("pc_hit: d > 0 = false", dict(OPEN, box=near(pc, 24), tries=30000)),
            ("disc_hit: d > 0 = false", dict(OPEN, box=near(speaker, 34), tries=30000, cards=cards(SOUND=1))),
            ("ball_step: self.band == 1 = true", fr(2)), ("ball_step: self.band == 1 = false", fr(3)),
            ("ball_step: self.vy > 0 #2 = false", dict(box=(8, 36, 520, 545)))):
        D.need(c, **k)


def more(D):
    """A round's own stages, in a file of its own beside this one: ffstg_<name>.py
    with TABLE and stages(D) in it, and nothing imported that is not the host's."""
    for f in sorted(HERE.glob("ffstg_*.py")):
        ns = {"__name__": f.stem}
        exec(compile(f.read_text(), str(f), "exec"), ns)
        if ns["TABLE"] == D.table:
            ns["stages"](D)


STAGES = {"eh": lambda D: (stages_eh(D), more(D)), "k640": lambda D: (stages_k640(D), more(D))}


def staged(table, card, mod):
    D = Director(table, card, mod)
    STAGES[table](D)
    return D


# ----------------------------------------------------------------- the table --
# What no script meets, and why. A condition is named by its function and its own
# text; " = true" or " = false" is the answer it never gives.
# A key is a regular expression for the whole of an item; the cards it stands for
# (None: all three), the reason.
SWITCH = "a constant that switches a rule off or another way, and no table does (build_constants)"
WHOLE = "the ball's middle cannot be there: every cell of the map's left, right and top edge is solid"
BOTH = {
    r"tdiv: .*|flipper_hit: K\[.CAP_SCALE.\] = true": (None, SWITCH),
    r"flipper_hit: K\[.(FBOX_FIT|CAP0).\] = false": (None, SWITCH),
    r"flipper_hit: cap = false": (None, "a stroke with the ball in the flipper's box has had its cap set a few lines above"),
    r"flipper_hit: depth < 0 = true": (None, "a guard against rounding: a ball inside the end's circle is less than r from its middle "
                                             "(20,000 starts on Event Horizon found none)"),
    r"move: 0 <= b <= 2 = false": (None, "every kicker cell of either map is a bumper's or a slingshot's (looked at, all of them)"),
    r"cell: (cx < 0|cx >= self\.COLS|row < 0) = true|region: i < 0 = true": (None, WHOLE),
    r"ball_step: m > K\[.SUB_V.\] = true": (("vga", "cga"), "VMAX is under SUB_V but at 100 steps a second"),
}
UNMET = {
    "eh": dict(BOTH, **{
        r"WALL": (None, "a number of the model's that nothing raises"),
        r"flippers_move: K\[.WCAP_K.\] = false": (None, SWITCH),
        r"cell: row >= g\[1\] = false|cell: cx < g\[0\] \+ g\[2\] = false|ball_step: (row >= g\[1\]|cx < g\[0\] \+ g\[2\]) = false": (
            None, "the plunger gate's patch begins at the map's first row and ends at its last column"),
        r"cell: (cx >= g\[0\]|cx < g\[0\] \+ g\[2\]) #2 = false": (None, "the seven targets' patches have the bank's own columns"),
        r"held: self\.state == ST_DRAINED = false": (None, "the last of the three states a ball is held in"),
        r"ball_step: self\.x < 80 \* 256 = false": (None, "past the line where the ramp ends its map has no free cell right of x 80"),
        r"ball_step: dy > -cr #2 = false": (None, "over both wormholes the map is solid from their catching circle up"),
    }),
    "k640": dict(BOTH, **{
        r"move: r == self\.R\[.SLING_R.\] = true": (None, "640K has one slingshot"),
        r"cell: cx >= b\[0\] = false|step: cx >= b\[0\] - 2 = false": (None, "the bank begins at the map's third column, and the two before it are solid"),
        r"flippers_move: p != p0 = false": (None, "a flipper at rest with its key up is passed over before this"),
        r"pc_hit: (dy <= -r = true|ny > 0 = false)": (None, "the captive ball is in a shaft: no free cell of its region is higher than its rest"),
        r"krules: S\.bugn >= K\[.BUG_PART.\] = false": (None, "BUG_PART is 1: each bug earns one"),
    }),
}



def survey(table, card, steps, only=None):
    """-> {script: (items met, conditions' answers)}, the domain, the
    conditions, the stages' misses"""
    mod = load(table)
    cls = mod.Sim if table == "eh" else mod.KSim
    names = fields(mod, table)
    W = Watch(table, mod, names)
    go = cls.step
    cls.step = lambda S, k: W.step(S, k, go)
    out, misses = {}, []
    if only != "staged":
        play_trace(table, card, steps)
        out["trace"] = (dict(W.met), dict(HITS))
    HITS.clear(); W.met.clear()
    D = Director(table, card, mod)
    # (each stage by itself, so that a stage's claims are its own)
    tot, hits, n, was = {}, {}, 0, {}
    stage0 = D.stage

    def close():
        if D.stages:
            s = D.stages[-1]
            for c in s["claims"]:
                if not W.met.get(c):
                    misses.append("stage %r claims %r and does not meet it" % (s["name"], c))
        for k, v in W.met.items():
            tot[k] = tot.get(k, 0) + v
        W.met.clear()

    def stage(name, *claims):
        close()
        stage0(name, *claims)
    D.stage = stage
    STAGES[table](D)
    close()
    out["staged"] = (tot, dict(HITS))
    HITS.clear()
    return out, domain(table, mod), asked(table, mod), misses, D


def breaks_of(path):
    """Every single break of a model's step: [(line, what, change(tree))]"""
    src = path.read_text()
    out = []

    def nodes(tree):
        for f in ast.walk(tree):
            if isinstance(f, ast.FunctionDef) and f.name not in NOTRULES and f.name not in ("place", "tdiv"):
                yield from ((f.name, n) for n in ast.walk(f))
    FLIP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
    for i, (fn, n) in enumerate(nodes(ast.parse(src))):
        if isinstance(n, (ast.If, ast.While, ast.IfExp)):
            t = " ".join((ast.get_source_segment(src, n.test) or "").split())

            def turn(tree, i=i):
                m = [x for _, x in nodes(tree)][i]
                m.test = ast.UnaryOp(ast.Not(), m.test)
            out.append((n.lineno, "%s: %s, turned round" % (fn, t), turn))
        elif isinstance(n, ast.Compare) and type(n.ops[0]) in FLIP:
            def end(tree, i=i):
                m = [x for _, x in nodes(tree)][i]
                m.ops[0] = FLIP[type(m.ops[0])]()
            text = " ".join((ast.get_source_segment(src, n) or "").split())
            out.append((n.lineno, "%s: %s, its %s one off" % (fn, text, "end" if not isinstance(n.ops[0], (ast.Eq, ast.NotEq)) else "sense"), end))
        elif isinstance(n, ast.Constant) and type(n.value) is int and n.value not in (256,):
            def off(tree, i=i):
                [x for _, x in nodes(tree)][i].value += 1
            line = src.splitlines()[n.lineno - 1].split("#")[0].strip()
            out.append((n.lineno, "%s: the %d in %s" % (fn, n.value, line), off))
    return out


def lived(job):
    """One break: -> its name when every step of every script is as it was"""
    import signal
    table, name, i = job
    line, what, change = JOB["breaks"][i]

    def bell(*a):
        raise TimeoutError
    signal.signal(signal.SIGALRM, bell)
    signal.alarm(6)                                    # (a whole play takes a second: longer is a step that never ends)
    try:
        mod = load(table, {name: change}, plain=True)
        S = object.__new__(mod.Sim if table == "eh" else mod.KSim)
        S.__dict__.update(JOB["base"].__dict__)
        for st in JOB["stages"]:
            for seg in st["segs"]:
                it = iter(seg["state"])
                for n in JOB["names"]:
                    v = getattr(JOB["base"], n)
                    setattr(S, n, [next(it) for _ in v] if isinstance(v, list) else next(it))
                S.ev = []
                for k, w, e in zip(seg["keys"], seg["snaps"], seg["events"]):
                    S.step(k)
                    if S.ev != e or flat(S, JOB["names"]) != w:
                        return None
    except Exception:                                  # noqa: BLE001 (a break that stops the model is seen)
        return None
    finally:
        signal.alarm(0)
    return "%s:%d  %s" % (name, line, what)


JOB = {}


def mutants(table, card, jobs):
    import multiprocessing as mp
    mod = load(table)
    D = staged(table, card, mod)
    JOB.update(base=D.base, stages=D.stages, names=D.names)
    name = "ffsim" if table == "eh" else "ksim"
    JOB["breaks"] = breaks_of(SIM / "ffsim.py" if table == "eh" else KDIR / "ksim.py")
    todo = [(table, name, i) for i in range(len(JOB["breaks"]))]
    JOB["breaks"].append((0, "nothing at all", lambda tree: None))
    assert lived((table, name, len(todo))), "a model with no break in it is not itself"
    left = []
    with mp.get_context("fork").Pool(jobs) as pool:
        for r in pool.imap(lived, todo, 4):
            if r:
                left.append(r)
                print("     " + r, flush=True)
    print("==== %s, %s: the model's step broken in %d places, one at a time: %d seen by the staged scripts, %d not (above)"
          % (table, card, len(todo), len(todo) - len(left), len(left)))


def report(table, cards, steps, everything):
    bad = 0
    res = {}
    for card in cards:
        res[card] = survey(table, card, steps)
    dom, conds = res[cards[0]][1], res[cards[0]][2]
    keys = [(c, s) for c in cards for s in ("trace", "staged")]
    print("==== %s: what each card's scripts meet (T the step trace, S the staged one)" % table)
    met_any = lambda card, item: [s for s in ("trace", "staged") if item(res[card][0][s])]           # noqa: E731
    rows = [("", d, lambda r, d=d: r[0].get(d)) for d in dom]
    for (m, fn, ln, k) in conds:
        rows += [("%s:%d" % (m, ln), "%s = %s" % (k, w), lambda r, k=k, b=b: r[1].get(k, 0) & b) for w, b in (("true", 1), ("false", 2))]
    reasons = UNMET[table]
    excused = lambda what, c: any(re.fullmatch(k, what) and (on is None or c in on) for k, (on, _) in reasons.items())    # noqa: E731
    unmet, n = [], [0, 0]
    for where, what, f in rows:
        got = {c: met_any(c, f) for c in cards}
        n[bool(where)] += 1
        gone = [c for c in cards if not got[c]]
        if gone:
            unmet.append((what, where, gone))
        if everything or gone:
            print("  %-86s %s %s" % (what[:86], " ".join("%s:%s" % (c, "".join(s[0].upper() for s in got[c]) or "--") for c in cards), where))
    for card in cards:
        for miss in res[card][3]:
            print("  %s: %s" % (card, miss))
            bad += 1
    for s in ("trace", "staged"):
        for i, part in ((0, "items"), (1, "answers of conditions")):
            print("  %-7s meets %s" % (s, ", ".join("%s %d" % (c, sum(1 for w, d, f in rows if bool(w) == bool(i) and f(res[c][0][s])))
                                                     for c in cards)) + " of %d %s" % (n[i], part))
    for what, where, gone in unmet:
        left = [c for c in gone if not excused(what, c)]
        if left:
            bad += 1
            print("  UNMET on %s, and no reason: %s  %s" % (", ".join(left), what, where))
    for k, (on, why) in reasons.items():
        hit = [what for what, _, gone in unmet if re.fullmatch(k, what) and any(on is None or c in on for c in gone)]
        if hit:
            print("  unmet, and why: %s\n      %s" % ("; ".join(hit), why))
        elif len(cards) == len(CARDS):
            bad += 1
            print("  A REASON FOR NOTHING: %s is met now, or is gone" % k)
    print("==== %s: %d on the list, %d unmet with a reason, %d THINGS WRONG" % (table, sum(n), sum(
        1 for w, _, g in unmet if all(excused(w, c) for c in g)), bad))
    return bad == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="*")
    ap.add_argument("--record", action="store_true", help="a card's staged scripts as JSON")
    ap.add_argument("--steps", type=int, default=60000)
    ap.add_argument("--all", action="store_true", help="every line of the table, not the unmet alone")
    ap.add_argument("--mutants", action="store_true", help="break the models a place at a time: which breaks no script shows")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    tables = [t for t in ("eh", "k640") if t in a.what] or ["eh", "k640"]
    cards = [c for c in CARDS if c in a.what] or list(CARDS)
    if a.record:
        mod = load(tables[0])                      # (wrapped: Director.need looks by the conditions)
        D = staged(tables[0], cards[0], mod)
        json.dump(dict(fields=[[n, len(getattr(D.base, n)) if isinstance(getattr(D.base, n), list) else 0] for n in D.names],
                       stages=D.stages), sys.stdout, separators=(",", ":"))
        return 0
    if a.mutants:
        for t in tables:
            mutants(t, cards[0], a.jobs)
        return 0
    ok = True
    for t in tables:
        ok = report(t, cards, a.steps, a.all) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
