#!/usr/bin/env python3
"""t_regulus_nav - Regulus Run's navigation REFERENCE, tools/rrnav.py, is the
specification NAV's tick is held to, and NAV's data is what it emits
(docs/REGULUS-SPEC.md 17; docs/plans/REGULUS-NAV-PLAN.md 11.1).

Host only. rrnav.py is NORMATIVE for the NAV tick (17.7: the guest's
rrnav.asm equals `nav_tick` tick for tick), so a reference that drifts moves
the target every guest comparison is made against. This row holds:

  * `rrnav.py --selfcheck` passes, all its groups (14 today: the record's
    size, integer directions, the nudge, one area item in view, selection
    hysteresis, the jump, interception, the autopilot, costs, six squares
    reach, the contract's data, the tick, the map's J, a planet's phase across an arrival);
  * NAV_TICK IS DETERMINISTIC, read a second way: a fuzzed session (the
    overlay, Tab, J, turns, thrust, waits) stepped through `spine_step`
    twice from one start gives the same packed start record after EVERY
    step; the CONTROL - another flight seed - differs (a reference that
    ignored the seed would pass the first half), and the session left the
    start area (a `depart` event), so it compared a jump and not a parked
    ship;
  * THE NUDGE (17.4, the owner's "never two backdrops"): every arrival
    area and 600 drop-out points, `make_area` then `area_proof` - no pair
    of kept bodies close enough to share the view. The POSITIVE CONTROL:
    the same places with the TRUE directions (the nudge skipped) fail the
    proof somewhere, so the proof can fail;
  * SIX SQUARES REACH EVERY POI (the owner's condition, 2026-12-06):
    `reach_report` - a square for every POI with the nose on it, at every
    arrival, on every adapter. RED ARM: with the twin rule's cone shut
    (COS_STEAL past 16384) the same report refuses - the Tab path between
    twins is load-bearing, so a reference that lost it is caught;
  * THE PACK AND THE EMIT (17.11): `unpack_systems(pack_systems)` gives
    the record back; and off a private-tree `make regulus`, `rrnav.py
    emit` NOW is byte-for-byte the tree's build/rrgen/rrnav.inc, and every
    table it emits (nv_cosq, nv_atan, ..., nv_rbody - THE REGULUS BODY's
    record, REGULUS-SPEC 18.26.1) is in the ASSEMBLED rrnav.bin, exactly
    once.
"""
import os
import random
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrnav as N                                           # noqa: E402
import rrsim as S                                           # noqa: E402

SY = N.KESTREL


def selfcheck():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "rrnav.py"),
                        "--selfcheck"], cwd=ROOT, capture_output=True,
                       text=True, timeout=600)
    m = re.search(r"rrnav selfcheck: (\d+) groups passed", r.stdout)
    check(r.returncode == 0 and m and int(m.group(1)) >= 14,
          "rrnav.py --selfcheck passes all 14 groups",
          "REGULUS-SPEC 17: the reference every NAV comparison is made "
          "against has moved under its own proofs",
          got="rc %d: %s%s" % (r.returncode, r.stdout[-400:], r.stderr[-800:]),
          want="rc 0, 14 groups")


def session(seed, words):
    """Step a flight through `words` [(inp, cnt)] -> [start record a step]
    and the events seen."""
    st = N.new_flight(SY, seed=seed)
    out, evs = [S.pack_start(st)], set()
    for inp, cnt in words:
        log = []
        N.spine_step(st, SY, inp, cnt, log)
        for item in log:
            ev = item[0]
            if getattr(ev, "event", None):
                evs.add(ev.event[0])
        out.append(S.pack_start(st))
    return out, evs, st


def fuzz(n, rseed):
    rnd = random.Random(rseed)
    words, total = [], 0
    while total < n:
        r = rnd.random()
        w = ((0, rnd.randrange(1, 60)) if r < 0.3 else
             (rnd.choice([1, 2, 4, 8, 0x40, 0x100, 0x41]), rnd.randrange(1, 30))
             if r < 0.5 else (0x1000, 1) if r < 0.56 else (0x0400, 1)
             if r < 0.76 else (0x2000, 1) if r < 0.9 else (0, 1))
        words.append(w)
        total += w[1]
    return words


def determinism():
    words = fuzz(5000, 17)
    a, ev_a, sa = session(11, words)
    b, ev_b, _ = session(11, words)
    first = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)
    check(first is None and len(a) == len(b),
          "nav_tick + rrsim.tick: one start, one fuzzed session (%d steps), "
          "twice - the same state after every step" % len(words),
          "REGULUS-SPEC 17.7: a recording replays only if the reference is a "
          "function of its inputs; first differing step %s" % first)
    check("depart" in ev_a,
          "the fuzzed session jumped (events seen: %s)" % sorted(ev_a),
          "a session that never left the start area compared a parked ship")
    c, _, _ = session(12, words)
    check(c[-1] != a[-1], "the CONTROL: another flight seed gives another "
          "flight", "a reference that ignored the seed passes the half above")
    return len(words), sum(n for _, n in words), sorted(ev_a)


def nudge():
    places = [N.at_poi(SY, i, came_from=0 if i else 2)[0]
              for i in range(len(SY["pois"]))]
    places += [P for P, _ in N.sample_points(SY)]
    fails, raw_fails, kept = [], 0, 0
    for P in places:
        area = N.make_area(SY, P)
        kept += len(area["items"])
        fails += N.area_proof(area)
        # the positive control: the same bodies at their TRUE directions
        cand = [e for e in N.sky(SY, P) if not e["here"]
                and e["kind"] in N.BODIES and e["disc"]]
        raw = dict(items=[dict(i=e["i"], kind=e["kind"], d=e["d"], t=e["t"])
                          for e in cand])
        raw_fails += len(N.area_proof(raw))
    check(not fails and kept > len(places),
          "the nudge: %d areas, %d bodies kept, no two can share the view"
          % (len(places), kept), "REGULUS-SPEC 17.4: two backdrops drawn at "
          "once - the area rule the owner set", got=fails[:5], want=[])
    check(raw_fails > 0, "the POSITIVE CONTROL: without the nudge the same "
          "places FAIL area_proof (%d pairs)" % raw_fails,
          "an area_proof that passes everything proves nothing")
    return len(places), kept, raw_fails


def reach():
    st = N.reach_report(SY, quiet=True)
    check(st["views"] > 100 and st["squares"] == st["views"],
          "six squares reach every POI: %(views)d views, %(squares)d squares, "
          "%(direct)d direct, %(twins)d by a twin and Tab" % st,
          "the owner's condition (2026-12-06): a POI that no view can square "
          "cannot be selected, so cannot be flown to")
    keep = N.COS_STEAL
    N.COS_STEAL = 16385              # the RED ARM: no twin is in the cone
    try:
        N.reach_report(SY, quiet=True)
        red = False
    except AssertionError:
        red = True
    finally:
        N.COS_STEAL = keep
    check(red, "RED ARM: reach_report refuses with the twin cone shut",
          "if it passes, the Tab path between twins is not being proved")
    return st


def inc_tables(text):
    """{label: bytes} of the emitted include's `label:` + `db/dw` rows."""
    out, cur = {}, None
    for line in text.split("\n"):
        m = re.match(r"^(nv_\w+):\s*(db|dw)?\s*(.*)$", line)
        if m:
            cur = m.group(1)
            out[cur] = bytearray()
            if not m.group(2):
                continue
            kind, rest = m.group(2), m.group(3)
        else:
            m = re.match(r"^\s+(db|dw)\s+(.*)$", line)
            if not m or cur is None:
                cur = None if not line.startswith(" ") else cur
                continue
            kind, rest = m.group(1), m.group(2)
        for tok in re.findall(r"'[^']*'|-?\d+", rest):
            if tok.startswith("'"):
                out[cur] += tok[1:-1].encode()
            elif kind == "dw":
                out[cur] += struct.pack("<H", int(tok) & 0xFFFF)
            else:
                out[cur].append(int(tok) & 0xFF)
    return out


def pack_and_emit():
    pk = N.pack_systems([SY])
    (nm, seed, npoi, rec), = N.unpack_systems(pk)
    b = N.system_bytes(SY)
    check(nm == SY["name"] and seed == SY["seed"]
          and npoi == len(SY["pois"]) and rec[:len(b)] == b,
          "pack_systems -> unpack_systems gives KESTREL's record back",
          "17.11: SYSTEMS.RRD and the guest's copy are this pack")
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    built = open(os.path.join(t.dir, "rrgen", "rrnav.inc")).read()
    with tempfile.TemporaryDirectory() as tmp:
        N.emit(tmp)
        now = open(os.path.join(tmp, "rrnav.inc")).read()
    eq(now.encode(), built.encode(), "rrnav.py emit NOW is the tree's "
       "rrgen/rrnav.inc", "the assembled NAV carries an older reference's "
       "tunables or tables")
    nb = open(os.path.join(t.dir, "rrnav.bin"), "rb").read()
    tabs = inc_tables(now)
    # (21.11) the galaxy scan's tables are SCR's (%ifdef NV_GSCAN), not NAV's
    blk, k = "", now.find("%ifdef NV_GSCAN")     # (every such block: the size
    while k >= 0:                                   # pass moved SCR's texts into one
        blk += now[k:now.index("%endif", k)]        # of their own, ahead of the scan's)
        k = now.find("%ifdef NV_GSCAN", k + 1)
    scr_only = {n for n in tabs if ("\n%s:" % n) in blk}
    check("nv_rbody" in tabs and len(tabs) >= 8,
          "the emitted include has its tables (%s)" % sorted(tabs),
          "an empty parse makes the checks below vacuous")
    eq(bytes(tabs.get("nv_rbody", b"")), N.system_bytes(N.REGULUS_BODY), "the emitted "
       "nv_rbody is system_bytes(REGULUS_BODY) (18.26.1: the body, round the gates)")
    for name, data in sorted(tabs.items()):
        if name in scr_only:
            continue
        n = nb.count(bytes(data))
        check(len(data) >= 4 and n >= 1,
              "%s (%d bytes) is in the assembled rrnav.bin (%d times)"
              % (name, len(data), n),
              "NAV assembled other data than rrnav.py emits")
    return len(tabs), len(nb)


def main():
    selfcheck()
    ns, nt, ev = determinism()
    na, kept, rawf = nudge()
    st = reach()
    ntab, nbin = pack_and_emit()
    print("t_regulus_nav: %d-step session (%d ticks, events %s) twice equal; "
          "%d areas nudged clean (%d pairs fail unnudged); %d views squared; "
          "%d emitted tables in rrnav.bin (%d bytes)"
          % (ns, nt, ",".join(ev), na, rawf, st["views"], ntab, nbin))
    done("t_regulus_nav")


if __name__ == "__main__":
    main()
