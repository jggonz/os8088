#!/usr/bin/env python3
"""regulusseed - a Regulus Run row's galaxy seed CHOSEN from the host model
rather than remembered (REGULUS-SPEC 23.19, 23.19.12).

Since the content grew past what one run's RAM holds, a galaxy loads 17-21
of its content groups and the pool differs per galaxy: a row that hard-codes
a seed (2A17, for years) and expects a group, a record or a place of it
fails the PREMISE every time the content moves, not the feature. So a row
says what it needs as a predicate over a `Seed` - the galaxy, the roll
(rrenc.ram_load at the build's least machine, the pilots known 0 as NEW
RUN's fresh META leaves them), the home system's record (rrgal.new_run) -
and `pick` walks the seeds from 2A17 up, deterministically, and takes the
first that holds it. A content change then re-picks on its own; a premise no
seed in PICK_MAX holds is the row's failure, said once, before any boot.

Host-only and cheap: REGULUS.ENC's directory is read once (rrenc.pack_dir
is most of a ram_load's time), so a seed costs a few milliseconds.

    python3 tests/regulusseed.py            # each row's pick, printed
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrship as R                                          # noqa: E402

START = 0x2A17          # the seed the rows were written at: tried first
PICK_MAX = 2048         # seeds tried before the premise is called gone
RAW = []
_PACK = {}


def raw():
    if not RAW:
        RAW.append(open(os88build.at("build/rrgen/regulus.enc"), "rb").read())
    return RAW[0]


def _pack_dir(r, _orig=E.pack_dir):
    """rrenc.pack_dir, once per pack (ram_load reads the directory afresh on
    every call: 60 ms of its 70)"""
    k = (len(r), hash(r))
    if k not in _PACK:
        _PACK[k] = _orig(r)
    return _PACK[k]


E.pack_dir = _pack_dir


def talk_of(r):
    """a pool record's talk: its set's `k`-th record; None past them (24.2:
    a MISSIONS set's headers and steps follow its own)"""
    recs = next(sd for sd in E.SETS if sd["id"] == r["set"])["recs"]
    return recs[r["k"]]["talk"] if r["k"] < len(recs) else None


def group_of(talk):
    """the set id of the group whose records hold `talk` (23.19.9: a talk
    is in whichever group holds it)"""
    return next(sd["id"] for sd in E.SETS if any(r["talk"] == talk for r in sd.get("recs", ())))


def group_talks(talk):
    """the talks of `talk`'s group, in the set's order"""
    sd = next(sd for sd in E.SETS if any(r["talk"] == talk for r in sd.get("recs", ())))
    return [r["talk"] for r in sd["recs"]]


class Seed(object):
    """one galaxy seed as NEW RUN makes it, each part read when first asked:
    `g` the galaxy, `home` its node, `groups` the set ids the roll loads (the
    cheap test: rrenc.roll_sets alone), `rec` the home system's record
    (sites entered), `pois` its POIs' 16 bytes, `station` its first station
    (where NEW RUN docks), `ld` the roll as THE RUN'S RAM holds it
    (rrenc.ram_load) and `pool` its records, each with its `talk`"""
    def __init__(self, gs):
        self.gs = gs & 0xFFFF
        self.g = G.galaxy(self.gs)
        self.home = self.g["home"]
        self._ld = self._rec = self._groups = None

    @property
    def groups(self):
        if self._groups is None:
            _pk, d = E.pack_dir(raw())
            order = E.roll_sets(self.gs, self.g, d, E.build_least() - E.RAM_HEAD - E.enc_stage(d))
            self._groups = {d[i]["id"] for i in order} | {x["id"] for x in E.msn_dir(d)}
            # (23.20: THE MISSION REGION every run's)
        return self._groups

    @property
    def rec(self):
        if self._rec is None:
            nr = G.new_run(self.gs)
            self._run, self._rec = bytes(nr[1]), bytes(nr[2])
        return self._rec

    def verb(self, i):
        """(28.12.7) the home POI i's verb - a SETTLED planet or a GAS GIANT is
        SOMETHING TO DO, the arrival roll at a station's odds (rrship.
        place_verb_sys off the RUN block and the record, as NAV reads them)"""
        rec = self.rec
        return R.place_verb_sys(self._run, rec, i)

    @property
    def pois(self):
        return [self.rec[16 + 16 * i:32 + 16 * i] for i in range(self.rec[3])]

    @property
    def station(self):
        return R.first_station(self.rec)

    @property
    def ld(self):
        if self._ld is None:
            self._ld = E.ram_load(self.gs, self.g, raw(), E.build_least())
            for r in self._ld["pool"]:
                r["talk"] = talk_of(r)
        return self._ld

    @property
    def pool(self):
        return self.ld["pool"]

    def rolls(self, *talks):
        """every group holding `talks` loaded (the cheap test, no pool)"""
        return all(group_of(t) in self.groups for t in talks)

    def rolls_msn(self, *names):
        """every group holding the missions `names` loaded (the cheap test)"""
        return all(next(sd["id"] for sd in E.MSN_GROUPS if any(m["name"] == n for m in sd["msns"]))
                   in self.groups for n in names)

    def kind(self, i):
        return self.pois[i][5]

    def of_kind(self, k):
        return [i for i in range(len(self.pois)) if self.pois[i][5] == k]

    def index(self, talk):
        """the pool index of `talk`'s record, or None (its group not rolled)"""
        return next((i for i, r in enumerate(self.pool) if r["talk"] == talk), None)

    def headers(self):
        """{mission name: its header's pool index} of every group the roll
        loaded (23.19.9)"""
        out = {}
        for sd in E.MSN_GROUPS:
            out.update({m["name"]: pi for m, pi in zip(sd["msns"], E.loaded_headers(self.ld, sd))})
        return out

    def weighted(self, w):
        """the pool with only the records `w` names weighted - {talk: weight}
        (RG.enc_weights' dict) or {pool index: weight} - every other 0, as
        the guest holds it once a row has set them"""
        out = []
        for i, r in enumerate(self.pool):
            wt = w.get(i, w.get(r["talk"], 0))
            out.append(r if r["weight"] == wt else dict(r, weight=wt))
        return out

    def entry(self, i, pool, vis=0):
        """rrenc.poi_entry at the home system's POI i -> the pool index, or None"""
        return E.poi_entry(self.gs, self.home, i, self.pois[i], self.rec[14], self.rec[13],
                           pool, vis, False, pois=self.pois, verb=self.verb(i))

    def entries(self, pool, vis=0):
        """{POI: talk} of every place of the home system with an entry"""
        out = {}
        for i in range(len(self.pois)):
            e = self.entry(i, pool, vis)
            if e is not None:
                out[i] = pool[e]["talk"]
        return out

    def forced(self, talk):
        """the home system's POIs where `talk` FORCED - its record's weight
        alone in the pool, the place's bit clear - is the entry (its class,
        its faction and tier window, the place's arrival roll hits)"""
        k = self.index(talk)
        if k is None:
            return []
        pool = self.weighted({k: self.pool[k]["weight"]})
        return [i for i in range(len(self.pois)) if self.entry(i, pool) == k]


def pick(need, what, start=START, limit=PICK_MAX, quiet=False):
    """the first seed from `start` up whose Seed `need` answers truthily ->
    (Seed, the answer). SystemExit naming `what` when none of `limit` does"""
    for n in range(limit):
        s = Seed(start + n)
        got = need(s)
        if got:
            if not quiet:
                print("regulusseed: %s: seed %04X (%d tried from %04X): home node %d, its "
                      "station POI %d, the groups rolled %s"
                      % (what, s.gs, n + 1, start & 0xFFFF, s.home, s.station,
                         sorted(s.groups)), flush=True)
            return s, got
    raise SystemExit("regulusseed: %s: no seed of %d from %04X holds it - the content moved "
                     "past the row's premise" % (what, limit, start & 0xFFFF))


def pick_only():
    """`--pick-only` on a row's command line: the pick printed, no boot"""
    return "--pick-only" in sys.argv


def main():
    """the row `regulus-seedpick`: every row's pick made (each a seed within
    PICK_MAX, printed), and for the encounter legs and regulus-roll the
    pick's model of the home system held to NAV's own entries at that seed
    (regulusenc.premise: NAV's SELFTEST under unicorn) - the model the
    picks read is the guest's. SEEDRED=1 is the red arm: the model reads
    the NEXT seed's home system, so NAV's entries differ and it FAILS"""
    sys.path.insert(0, HERE)
    sys.argv.append("--pick-only")
    import regulusseed as me            # (the rows' module, not __main__)
    if os.environ.get("SEEDRED"):
        _init = me.Seed.__init__

        def red_init(self, gs):
            _init(self, gs)
            self._rec = bytes(G.new_run((gs + 1) & 0xFFFF)[2])
        me.Seed.__init__ = red_init
    import regulusenc as RE
    import regulusmission as RMI
    import regulusmsnlog as L
    import regulusroll as RR
    for leg in ("event", "hail", "fifty"):
        RE.choose(leg)
        RE.premise(leg)
    RMI.choose(fly=False)
    RMI.choose(fly=True)
    L.premise()
    L.premise(("THE DRY FEAST",))
    RR.choose()
    RE.premise("roll")
    if RE.FAILS:
        print("regulusseed: %d FAILED" % len(RE.FAILS))
        sys.exit(1)
    print("regulusseed: OK - every row's seed picked off the model, the model NAV's")


if __name__ == "__main__":
    main()
