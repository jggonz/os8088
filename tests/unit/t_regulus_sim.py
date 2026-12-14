#!/usr/bin/env python3
"""t_regulus_sim - Regulus Run's reference simulation is deterministic, and
every shipped recording replays to its recorded checkpoints
(docs/REGULUS-SPEC.md 12.2, 15.3, 15.4).

Host only, no build. tools/rrsim.py IS the specification of FLT's tick: the
guest must equal it checksum for checksum, so a reference that drifts - a
rule edited without RR_SIMVER, a float or a dict order creeping in - silently
moves the target every guest comparison is made against. This row holds:

  * `rrsim.py --selfcheck` passes (its own record/play, divergence-window
    report, drift, overflow probes);
  * the same seed gives the same flight twice, byte for byte (the .RRC is
    every input and every 256th-tick checkpoint), and a different seed does
    not (the control: a generator that ignored the seed would pass the first);
  * every tests/regulus/*.rrc is a recording of THIS simulation version, its
    start state checks, and `rrsim.play` replays it with every checkpoint and
    the final CRC equal;
  * each recording is REGENERATED from its name (player-enemy-sN, -passive
    for the passive bot, -person for the PERSON (26.17), by `rrsim.fight`; system-player-enemy-sN by
    `rrsim.system_fight`: RR_SIMVER 8's no-enemy flight, the station bumped,
    a SPAWN event and the fight, the encounter dissolved) and comes out
    byte-identical: the
    recordings are not merely self-consistent, they are what today's rules
    and today's bot produce;
  * the FITTED recordings (class.gun[.alt]-enemy-sN, rrsim.player_fit:
    REGULUS-SPEC 12.7.9) start with the fit's records in the player's stat
    block, and where a fitted weapon has a SPLIT, an ARC or a BURST the
    reference with that rule taken out parts from the recording (red arms);
  * SHL's attract demo is fighter-gunship-s7-person.rrc as shipped, packed by
    rrpack.py and unpacking to it byte for byte (REGULUS-SPEC 15.3, 19.11.6),
    checked in a private-tree `make regulus` (red: a bit off is not carried);
  * the red arms: a recording with one input flipped, and one with a
    checkpoint altered, are both refused by play() naming a window.
"""
import glob
import os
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
import rrsim                                                # noqa: E402

RECS = sorted(glob.glob(os.path.join(ROOT, "tests", "regulus", "*.rrc")))
NAME = re.compile(r"^([a-z]+(?:\.[a-z]+){0,4})-([a-z]+(?:\.t\d)?)-s(\d+)(-passive|-person)?\.rrc$")
#   (-person: flown by the PERSON, REGULUS-SPEC 26.17 - the attract demo)
#   (a player may be FITTED: class.gun[.alt] by WEAPONS labels, `x` the
#   stock - rrsim.player_fit; the arms waves' weapons flown by the bot)
SYSNAME = re.compile(r"^system-([a-z]+)-([a-z]+)-s(\d+)\.rrc$")
GENNAME = re.compile(r"^gen-([0-9a-f]{4})-s(\d+)\.rrc$")
FEVTNAME = re.compile(r"^fevt-(drift|gas|tanker|pirate)-s(\d+)\.rrc$")   # (F2, 17.8.2)
FUELNAME = re.compile(r"^fuel-([0-9a-f]{4})-s(\d+)\.rrc$")    # (F1) a RUN's fuel:
# a lane spent, STRANDED, NO SUB FUEL, a station reached dry, NO JUMP FUEL
LANENAME = re.compile(r"^lane-([0-9a-f]{4})-s(\d+)\.rrc$")    # a RUN through
#   three lanes (REGULUS-SPEC 18.20, G6): rrgal.run_lanes's recording
PODNAME = re.compile(r"^pod-([a-z]+)-s(\d+)\.rrc$")    # THE PODS (H6, RR_SIMVER
#   33, REGULUS-SPEC 19.10): rrship.pod_flight - an eject, a second into the
#   same pod, the ship backed into it and the pick-up
SALVNAME = re.compile(r"^salvage-([a-z]+)-s(\d+)\.rrc$")   # SALVAGE (RR_SIMVER
#   39, REGULUS-SPEC 12.10.9): rrship.salvage_flight - a run's ship slowed to
#   a stop inside a gunship's debris field, its three loads into the hold as
#   SCRAP (EVT_SALVAGE, EVT_PSTAT) and the field consumed
WORKNAME = re.compile(r"^work-([a-z]+)-s(\d+)\.rrc$")   # A WRECK SALVAGED (RR_SIMVER
#   40, REGULUS-SPEC 12.10.10): rrship.work_flight - the SALVAGE KEY at a
#   wreck: EVT_SALVAGE SALV_LOCAL | WORK_POD, the animation thing and a pod
SKIMNAME = re.compile(r"^skim-([a-z]+)-s(\d+)\.rrc$")   # A GIANT SKIMMED (RR_SIMVER
#   64, REGULUS-SPEC 27.12): rrship.skim_flight - R at a gas giant three times:
#   two passes (EVT_SALVAGE SALV_LOCAL | WORK_SKIM | units: the sub tank), DRY
BREACHNAME = re.compile(r"^breach-([a-z]+)-([a-z]+)-s(\d+)\.rrc$")  # THE BREACH
#   (H-S21, REGULUS-SPEC 19.5): rrship.breach_flight - a laden run's ship
#   in a fight, a section lost at each threshold, its EVT_PSTAT
PARLEYNAME = re.compile(r"^parley-([a-z]+)-([a-z]+)-s(\d+)-(wait|leave|engage)\.rrc$")  # THE
#   PARLEY (RR_SIMVER 38, REGULUS-SPEC 20.8): rrsim.system_fight with a parley
#   spawn - it holds and hails; EVT_TALK LEAVE (paid off) or ENGAGE (refused)
#   300 ticks after the spawn, or nothing (its patience runs out)
PJUMPNAME = re.compile(r"^pjump-(parley|fight)-s(\d+)\.rrc$")    # THE PARLEY'S
#   CHANCE (RR_SIMVER 39, REGULUS-SPEC 20.8): rrnav.parley_jump - KESTREL, a
#   J intercepted by a pirate row that can parley; the seed's low byte says
#   whether it does (parley: it holds) or not (fight: straight to it)
HURTNAME = re.compile(r"^hurt-([a-z]+)-s(\d+)\.rrc$")    # A TALK'S HURT (RR_SIMVER
#   55, REGULUS-SPEC 12.12): rrsim.system_fight with HURT (EVT_HURT) - the
#   hull hurt 100% in the cruise (the floor: 1 left), then at the parley the
#   shields drained and the raider engaging, in that order (HURT_FLIGHT)
HURT_FLIGHT = dict(enemy="raider", parley=(300, rrsim.TALK_ENGAGE),
                   hurt=((-200, rrsim.HURT_HULL, 100), (300, rrsim.HURT_SHIELD, 100)))
CIVILNAME = re.compile(r"^civil-([a-z]+)-([a-z]+)-s(\d+)-(pass|flees|fights)\.rrc$")  # CIVIL
#   SHIPS (RR_SIMVER 49, REGULUS-SPEC 22.15): rrsim.system_fight with a civil
#   spawn - `pass` cruised past and never fired on; `flees` and `fights` the
#   bot opens fire CIVIL_FIRE ticks after the spawn, the ship provoked (its
#   SPAWN_FIGHTS clear or set)
CIVIL_FIRE = 60
SYS_TICKS = 5000
FCRC_AT = struct.calcsize("<4sBBHHHHHI")    # the header's final CRC (RRC_HEAD)
DEMO = "fighter-gunship-s7-person.rrc"   # (26.17: flown by the PERSON)
DEMO2 = "kite-raider-s7-person.rrc"      # (15.3, 2026-12-14: the second, in turn)


def hurt_on_tick(data):
    """(RR_SIMVER 55, 12.12) Replays `data` with a trace and checks that each
    EVT_HURT's drop is in the state after the tick it was recorded before:
    the hull lower (unless it was at 1 already), the shields lower (unless
    at 0). Returns (ok, message)."""
    tr, evs = [], []
    ok, msg, st = rrsim.play(data, trace=lambda s_, v: tr.append((s_.phull, s_.pshield)),
                             events=evs)
    if not ok:
        return False, msg
    start = rrsim.unpack_start(rrsim.parse_rrc(data)["start"])
    n = 0
    for t, eid, ed in evs:
        if eid != rrsim.EVT_HURT or not ed[1]:
            continue
        k = 0 if ed[0] == rrsim.HURT_HULL else 1 if ed[0] == rrsim.HURT_SHIELD else None
        if k is None:
            continue
        before = tr[t - 1][k] if t else (start.phull, start.pshield)[k]
        if before > (1 if k == 0 else 0) and not tr[t][k] < before:
            return False, "the %s's EVT_HURT before tick %d shows only later (%d, then %d)" % (
                ("hull", "shields")[k], t, before, tr[t][k])
        n += 1
    return True, "%d EVT_HURTs, each in its tick" % n


def records(stream):
    """[(offset, kind)] of a format-2 stream, kind 'in', 'ck' or 'ev': a
    hold-0 record is the checkpoint where one is owed, else an EVENT of
    its own length (REGULUS-SPEC 17.14)."""
    out, pos, done, due = [], 0, 0, False
    while pos < len(stream):
        hold = stream[pos]
        if hold:
            out.append((pos, "in"))
            done += hold
            due = done % rrsim.CHECK_EVERY == 0
            pos += 3
        elif due:
            out.append((pos, "ck"))
            due = False
            pos += 3
        else:
            out.append((pos, "ev"))
            pos += 3 + stream[pos + 2]
    return out


def play_any(data):
    """rrsim.play, or for a GENERATED system's flight (gen-*: NAV's ticks,
    REGULUS-SPEC 18.11) rrnav.play_system - which replays it from the record
    it carries and refuses one rrgal's GENVER does not regenerate"""
    if rrsim.parse_rrc(data)["sysrec"]:
        import rrnav
        try:
            return rrnav.play_system(data)
        except AssertionError as e:      # NAV would change a recorded word
            return False, "DIVERGED: %s" % e, None
    return rrsim.play(data)


def regenerate(path):
    """The recording rrsim.fight (or, for system-*, rrsim.system_fight: no
    enemy, the station, a spawned fight; for gen-SEED-sN, rrgal's
    record_session in SYS SEED's system) makes for this file's name, or
    None."""
    m = BREACHNAME.match(os.path.basename(path))
    if m:
        import rrship
        return rrship.breach_flight(m.group(1), m.group(2), int(m.group(3)))[0]
    m = PODNAME.match(os.path.basename(path))
    if m:
        import rrship
        return rrship.pod_flight(m.group(1), int(m.group(2)))[0]
    m = SALVNAME.match(os.path.basename(path))
    if m:
        import rrship
        return rrship.salvage_flight(m.group(1), int(m.group(2)))[0]
    m = WORKNAME.match(os.path.basename(path))
    if m:
        import rrship
        return rrship.work_flight(m.group(1), int(m.group(2)))[0]
    m = SKIMNAME.match(os.path.basename(path))
    if m:
        import rrship
        return rrship.skim_flight(m.group(1), int(m.group(2)))[0]
    m = GENNAME.match(os.path.basename(path))
    if m:
        import rrgal
        return rrgal.record_session(int(m.group(1), 16), int(m.group(2)))[0]
    m = FUELNAME.match(os.path.basename(path))
    if m:
        import rrgal
        return rrgal.run_fuel(int(m.group(1), 16), int(m.group(2)))[0].record()
    m = FEVTNAME.match(os.path.basename(path))
    if m:
        import rrgal
        return rrgal.run_fevent(m.group(1), seed=int(m.group(2)))[0].record()
    m = LANENAME.match(os.path.basename(path))
    if m:
        import rrgal
        return rrgal.run_lanes(int(m.group(1), 16), 3, seed=int(m.group(2)), quiet=True).record()
    m = PJUMPNAME.match(os.path.basename(path))
    if m:
        import rrnav
        data, _f, sd = rrnav.parley_jump(m.group(1) == "parley")
        return data if sd == int(m.group(2)) else None
    m = HURTNAME.match(os.path.basename(path))
    if m:
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "h.rrc")
            rrsim.system_fight(m.group(1), HURT_FLIGHT["enemy"], int(m.group(2)), 2400, out=out,
                               parley=HURT_FLIGHT["parley"], hurt=HURT_FLIGHT["hurt"])
            return open(out, "rb").read()
    m = CIVILNAME.match(os.path.basename(path))
    if m:
        how = m.group(4)
        civ = (how == "fights", None if how == "pass" else rrsim.SYS_SPAWN_T + CIVIL_FIRE)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "c.rrc")
            rrsim.system_fight(m.group(1), m.group(2), int(m.group(3)), 2400, out=out,
                               civil=civ)
            return open(out, "rb").read()
    m = PARLEYNAME.match(os.path.basename(path))
    if m:
        v = {"wait": 0, "leave": rrsim.TALK_LEAVE, "engage": rrsim.TALK_ENGAGE}[m.group(4)]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "p.rrc")
            rrsim.system_fight(m.group(1), m.group(2), int(m.group(3)), 2400, out=out,
                               parley=(300, v))
            return open(out, "rb").read()
    m = SYSNAME.match(os.path.basename(path))
    if m:
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "s.rrc")
            rrsim.system_fight(m.group(1), m.group(2), int(m.group(3)),
                               SYS_TICKS, out=out)
            return open(out, "rb").read()
    m = NAME.match(os.path.basename(path))
    if not m:
        return None
    pl, en, seed, how = m.group(1), m.group(2), int(m.group(3)), m.group(4)
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "f.rrc")
        rrsim.fight(pl, en, seed, 6000, {"-passive": 0, "-person": "person"}.get(how, 1), out=out)
        return open(out, "rb").read()


def main():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools",
                                                     "rrsim.py"),
                        "--selfcheck"], capture_output=True, text=True)
    check(r.returncode == 0 and "selfcheck OK" in r.stdout,
          "rrsim.py --selfcheck (rc %d)" % r.returncode,
          "the reference simulation's own invariants:\n" + r.stdout + r.stderr)

    # --- determinism -------------------------------------------------------
    with tempfile.TemporaryDirectory() as tmp:
        outs = []
        for i, seed in enumerate((11, 11, 12)):
            p = os.path.join(tmp, "%d.rrc" % i)
            st, _ = rrsim.fight("raider", "gunship.t4", seed, 1600, 1, out=p)   # (62: t4, alive past 768)
            outs.append((open(p, "rb").read(), rrsim.checksum(st)))
    check(outs[0] == outs[1], "seed 11 twice: identical recordings "
          "(%d bytes, final %04X / %04X)"
          % (len(outs[0][0]), outs[0][1], outs[1][1]),
          "the reference must be a function of its seed and inputs alone")
    check(outs[0][0] != outs[2][0], "seed 11 and seed 12 differ",
          "the control: a sim that ignored its seed would pass the line above")
    h = rrsim.parse_rrc(outs[0][0])
    check(sum(1 for _, k in records(h["stream"]) if k == "ck") >= 3,
          "the determinism flight carries checkpoints",
          "with none, 'identical' compares two input streams and no state")

    # --- the shipped recordings --------------------------------------------
    check(len(RECS) >= 4, "%d recordings under tests/regulus/" % len(RECS),
          "an empty glob makes every check below vacuous")
    check(any(SYSNAME.match(os.path.basename(p)) for p in RECS),
          "a system-* recording (no-enemy flight, then a spawned fight)",
          "RR_SIMVER 8's flight without a fight is replayed by none else")
    check(any(LANENAME.match(os.path.basename(p)) for p in RECS),
          "a lane-* recording (a RUN through three lanes, 18.20)",
          "EVT_LANE and EVT_SYSREC and an arrival's record replace are replayed by none else")
    check(any(FUELNAME.match(os.path.basename(p)) for p in RECS),
          "a fuel-* recording (F1/F2: a lane spent, STRANDED, a J past the tank "
          "started and dry, NO JUMP FUEL - REGULUS-SPEC 17.8.1, 17.8.2, 18.20.1)",
          "the fuel rules are replayed by none else")
    import rrgal
    _, seen = rrgal.run_fuel(5, 1)
    check(seen.get('strand') and seen.get('nosub') and seen.get('go') and seen.get('dry')
          and seen.get('nojump'),
          "the fuel run meets every rule: %r" % seen, "rrgal.run_fuel")
    fevs = {FEVTNAME.match(os.path.basename(p)).group(1) for p in RECS
            if FEVTNAME.match(os.path.basename(p))}
    check(fevs == set(rrgal.FEVENTS),
          "a fevt-* recording for each OUT OF SUBSPACE FUEL event (F2, 17.8.2): %s"
          % sorted(fevs), "the four events are replayed by none else")
    for red in ('lane', 'go', 'strand'):
        try:
            if red == 'strand':
                keep = rrgal.N.stranded
                rrgal.N.stranded = lambda nv, f: False
            try:
                _, s2 = rrgal.run_fuel(5, 1, red=red)
            finally:
                if red == 'strand':
                    rrgal.N.stranded = keep
            ok = all(s2.get(k) for k in ('strand', 'nosub', 'go', 'dry', 'nojump'))
        except AssertionError:
            ok = False
        check(not ok, "RED ARM (%s): the fuel run with that rule broken fails" % red,
              "if not, run_fuel asserts nothing about it")
    gens = [p for p in RECS if GENNAME.match(os.path.basename(p))]
    check(gens, "a gen-* recording (a GENERATED system's flight, 18.11)",
          "a generated record riding a recording is replayed by none else")
    for path in gens:                   # its record: regenerated by GENVER,
        import rrgal                    # and a doctored one refused
        data = open(path, "rb").read()
        okb, msgb, _ = rrsim.play(data)     # (17.14) bare, NAV's tick left out:
        check(not okb and "play_system" in msgb and "DIVERGED" not in msgb,   # refused by
              "%s replayed bare by rrsim.play is refused as a SYSTEM flight (%s)"  # name,
              % (os.path.basename(path), msgb),      # not a false DIVERGED
              "a guest QUICK SKIRMISH read so on 2026-12-13 reported DIVERGED at "
              "its first NAV-moved checkpoint and looked like a lockstep break")
        h = rrsim.parse_rrc(data)
        rec = bytearray(h["sysrec"])
        check(rec[9] == rrgal.GENVER and bytes(rec) == rrgal.system_bytes(
              rrgal.generate(rrgal.context(struct.unpack_from("<H", rec, 10)[0], tier=rec[13]))),
              "%s: its record is GENVER %d's for the seed in its head" % (
                  os.path.basename(path), rrgal.GENVER))
        rec[16 + 6] ^= 1                # POI 0's radius: a record the
        crc = rrsim.crc16(bytes(rec))   # generator does not make
        hd = bytearray(data[:h["head"]])
        at = 32 + len(h["start"]) if "start" in h else h["head"] - len(rec)
        hd[at:at + len(rec)] = rec
        struct.pack_into("<H", hd, 28, crc)
        okr, msgr, _ = play_any(bytes(hd) + bytes(h["stream"]))
        check(not okr and "GENVER" in msgr, "%s with its record doctored is refused "
              "by the host's regeneration (%s)" % (os.path.basename(path), msgr),
              "18.11: the host checks the generator")
    for path in RECS:
        name = os.path.basename(path)
        data = open(path, "rb").read()
        h = rrsim.parse_rrc(data)
        eq(h["simver"], rrsim.RR_SIMVER, "%s: simulation version" % name,
           "a rule changed and RR_SIMVER moved: re-record the shipped set "
           "(rrsim.py fight ... --out) in the same commit")
        ok, msg, st = play_any(data)
        check(ok, "%s replays: %s" % (name, msg),
              "the reference no longer reaches the checkpoints this "
              "recording was made with - FLT is compared against it")
        recl = records(h["stream"])
        ncks = sum(1 for _, k in recl if k == "ck")
        check(ncks >= h["ticks"] // rrsim.CHECK_EVERY,
              "%s: %d checkpoints for %d ticks" % (name, ncks, h["ticks"]))
        regen = regenerate(path)
        if check(regen is not None, "%s: named player-enemy-sN[-passive]"
                 % name, "so this row can regenerate it"):
            eq(regen, data, "%s regenerated by rrsim.fight" % name,
               "same seed, same bot, different bytes: the reference is not "
               "deterministic, or its rules moved without a re-recording")
        # red arms: one input flipped mid-stream; one checkpoint altered
        s = bytearray(h["stream"])
        recs = [i for i, k in recl if k == "in"]
        # (RR_SIMVER 54) a held axis is paid only when the shared tacc
        # CARRIES, and tacc is 0 again the first tick nothing is held - so
        # a one-tick record flipped from nothing held turns nothing at all
        # (pod-wren-s3, fevt-tanker-s2, fuel-0005-s1 went quiet that way).
        # Flip the first record from the middle on long enough to carry
        # from tacc = 0: hold x turn_rate >= 256, else the longest.
        rate = rrsim.unpack_start(h["start"]).pstat.turn_rate if h.get("start") else 0
        need = -(-256 // rate) if rate else 256
        mid = recs[len(recs) // 2:]
        k = next((i for i in mid if s[i] >= need), max(recs, key=lambda i: s[i]))
        s[k + 1] ^= rrsim.IN_YAW_R | rrsim.IN_PITCH_UP
        bad = data[:h["head"]] + bytes(s)
        okb, msgb, _ = play_any(bad)
        check(not okb and "DIVERGED" in msgb,
              "%s with one input flipped is refused (%s)" % (name, msgb),
              "the row's red arm: a replay that cannot fail proves nothing")
        s = bytearray(h["stream"])
        cks = [i for i, k in recl if k == "ck"]
        if cks:
            s[cks[0] + 1] ^= 1
            okc, msgc, _ = play_any(data[:h["head"]] + bytes(s))
            check(not okc and "checkpoint" in msgc,
                  "%s with a checkpoint altered is refused (%s)" % (name, msgc))
        else:
            # (RR_SIMVER 78) a fight over inside CHECK_EVERY ticks - two of
            # the 100-damage LURCHERs kill a fighter by tick ~180 - carries
            # no checkpoint: its FINAL CRC is the one there is to alter
            bad = bytearray(data)
            struct.pack_into("<H", bad, FCRC_AT, h["final"] ^ 1)
            okc, msgc, _ = play_any(bytes(bad))
            check(not okc and "final" in msgc.lower(),
                  "%s (%d ticks, no checkpoint) with its final CRC altered is refused (%s)"
                  % (name, h["ticks"], msgc))

    # --- the FITTED recordings: the arms waves' weapons flown -------------
    import rrship
    fits = [p for p in RECS if NAME.match(os.path.basename(p))      # (A3u: a CLASS
            and not PODNAME.match(os.path.basename(p))
            and not SALVNAME.match(os.path.basename(p))
            and not WORKNAME.match(os.path.basename(p))
            and not SKIMNAME.match(os.path.basename(p))
            and not PJUMPNAME.match(os.path.basename(p))
            and not FEVTNAME.match(os.path.basename(p))
            and not HURTNAME.match(os.path.basename(p))
            and rrsim.player_class(NAME.match(os.path.basename(p)).group(1)) is not None]
    check(len(fits) >= 3, "%d fitted recordings (the arms waves')" % len(fits),
          "A1's weapons are flown by the bot in none else")
    keep = rrsim.damage
    uarms = {}
    for path in fits:
        name = os.path.basename(path)
        data = open(path, "rb").read()
        nm0 = NAME.match(name).group(1)         # flies its stock utilities)
        cls, parts = rrsim.player_fit(nm0) or (nm0, (0,) * rrship.PART_SLOTS)
        k = rrsim.player_class(cls)
        st0 = rrsim.unpack_start(rrsim.parse_rrc(data)["start"])
        pname = NAME.match(name).group(1)
        uts = rrsim.player_utils(pname)
        dv = rrship.derive_fields(k, parts, utils=uts)  # (A3u: SQUIRE's area, and the
        want = [dict(w) for w in dv["w"]]               # passives' terms below)
        got = [{f: getattr(st0.pstat.w[n], f) for f in want[n]} for n in (0, 1)]
        eq(got, want, "%s: the player's mounts are the fit's records" % name)
        eq((st0.pstat.hull_max, st0.pstat.flares, st0.putil),
           (dv["hull_max"], dv["flares"], rrsim.putil_of(uts)),
           "%s: the utilities' stat terms and tick kinds" % name)
        # (RR_SIMVER 31, A3u) each utility's tick rule out: the recording parts
        for kk in {st0.putil & 15, st0.putil >> 4} - {0}:
            nm = [n for n in dir(rrsim) if n.startswith("UK_") and getattr(rrsim, n) == kk][0]
            setattr(rrsim, nm, 99)
            try:
                okr, msgr, _ = play_any(data)
            finally:
                setattr(rrsim, nm, kk)
            uarms.setdefault(nm, []).append(not okr)
        fxs = {(w["kind"] & rrsim.WK_FXMASK) >> rrsim.WK_FXSH for w in want
               if w["kind"] & rrsim.WK_MASK == rrsim.WK_BEAM}
        for nm in ("WK_FX_ARC", "WK_FX_BURST"):     # (RR_SIMVER 28)
            if getattr(rrsim, nm) not in fxs:
                continue
            kv = getattr(rrsim, nm)
            setattr(rrsim, nm, 99)
            try:
                okr, msgr, _ = play_any(data)
            finally:
                setattr(rrsim, nm, kv)
            check(not okr, "%s: red arm: without the %s rule the reference parts "
                  "from it (%s)" % (name, nm[6:], msgr), "the recording never fires it")
        # (RR_SIMVER 30, A3) each fx the fit flies, its rule taken out
        arms = []
        for w in want:
            fx = (w["kind"] & rrsim.WK_FXMASK) >> rrsim.WK_FXSH
            k = w["kind"] & rrsim.WK_MASK
            if k == rrsim.WK_BEAM:
                arms += {rrsim.WK_FX_HEAT: [("WK_FX_HEAT", 99)],
                         rrsim.WK_FX_DRAW: [("DRAW_RULE", False)],
                         rrsim.WK_FX_NOVA: [("WK_FX_NOVA", 99)]}.get(fx, [])
            elif k == rrsim.WK_MSL:
                arms += {rrsim.WK_MFX_PAIR: [("WK_MFX_PAIR", 99)],
                         rrsim.WK_MFX_EMP: [("EMP_RULE", False)],
                         rrsim.WK_MFX_TRUE: [("TRUE_RULE", False)]}.get(fx, [])
        for nm, v in arms:
            kv = getattr(rrsim, nm)
            setattr(rrsim, nm, v)
            try:
                okr, msgr, _ = play_any(data)
            finally:
                setattr(rrsim, nm, kv)
            check(not okr, "%s: red arm: without %s the reference parts from it (%s)"
                  % (name, nm, msgr), "the recording never exercises it")
        def _live(w):                   # a split that can move a hit: CRESSET's
            s = 8 + rrsim._snib(w["split"] >> 4)    # +2/0 on 3 damage cannot
            return w["split"] and ((w["dmg"] * s) >> 3 != w["dmg"] or w["split"] & 15)
        if any(_live(w) for w in want):
            rrsim.damage = lambda st, who, dmg, pierce=0, split=0: keep(st, who, dmg, pierce)
            try:
                okr, msgr, _ = play_any(data)
            finally:
                rrsim.damage = keep
            check(not okr, "%s: red arm: without the SPLIT the reference parts "
                  "from it (%s)" % (name, msgr), "the recording never lands a split hit")

    # --- THE PODS (H6, RR_SIMVER 33): one pod an area, the kill's pod -------
    pods = [p for p in RECS if PODNAME.match(os.path.basename(p))]
    check(pods, "a pod-* recording (an eject, the same pod again, the pick-up)",
          "EVT_POD and EVT_PICK are replayed by none else")
    for path in pods:
        data = open(path, "rb").read()
        evs = [k for _, k in records(rrsim.parse_rrc(data)["stream"])]
        okp, msgp, stp = rrsim.play(data)
        check(okp and not any(t.tkind for t in stp.thing),
              "%s: the pod is born, kept one, and taken (%s)" % (os.path.basename(path), msgp))
    # --- SALVAGE (RR_SIMVER 39, 12.10.9): the loads, the field consumed ------
    salv = [p for p in RECS if SALVNAME.match(os.path.basename(p))]
    check(salv, "a salvage-* recording (a field's loads into the hold, consumed)",
          "EVT_SALVAGE is replayed by none else")
    for path in salv:
        name = os.path.basename(path)
        data = open(path, "rb").read()
        okp, msgp, stp = rrsim.play(data)
        st0 = rrsim.unpack_start(rrsim.parse_rrc(data)["start"])
        check(okp and st0.thing[0].tkind == rrsim.TK_FIELD and not any(t.tkind for t in stp.thing),
              "%s: the field's loads taken and the field consumed (%s)" % (name, msgp))
        # (RR_SIMVER 46: SALV_ANIM = 0's arm retired - the empty field now
        # goes the tick after its animation either way, so the final state
        # no longer tells the two apart; EMPTY_RULE's arm keeps it standing)
        for nm, v in (("SALV_RULE", False), ("EMPTY_RULE", False)):
            kv = getattr(rrsim, nm)
            setattr(rrsim, nm, v)
            try:
                okr, msgr, _ = rrsim.play(data)
            finally:
                setattr(rrsim, nm, kv)
            check(not okr, "%s: red arm: %s = %r parts the reference from it (%s)"
                  % (name, nm, v, msgr), "the recording never takes a load")
    # --- A WORK (RR_SIMVER 40, 12.10.10): a wreck salvaged, its pod -------------
    works = [p for p in RECS if WORKNAME.match(os.path.basename(p))]
    check(works, "a work-* recording (the SALVAGE KEY at a wreck, its pod)",
          "EVT_SALVAGE's SALV_LOCAL form is replayed by none else")
    for path in works:
        name = os.path.basename(path)
        data = open(path, "rb").read()
        okp, msgp, stp = rrsim.play(data)
        check(okp and stp.thing[0].tkind == rrsim.TK_POD and stp.thing[0].tloot == rrsim.LOOT_KILL
              and not stp.thing[1].tkind,
              "%s: the animation played and gone, the pod standing (%s)" % (name, msgp))
        kv = rrsim.SALV_RULE
        rrsim.SALV_RULE = False
        try:
            okr, msgr, _ = rrsim.play(data)
        finally:
            rrsim.SALV_RULE = kv
        check(not okr, "%s: red arm: SALV_RULE off parts the reference from it (%s)" % (name, msgr),
              "the recording never works a place")
    # --- A GIANT SKIMMED (RR_SIMVER 64, 27.12): the SUB tank, never the jump's --
    skims = [p for p in RECS if SKIMNAME.match(os.path.basename(p))]
    check(skims, "a skim-* recording (R at a gas giant: two passes, then dry)",
          "EVT_SALVAGE's WORK_SKIM form is replayed by none else")
    for path in skims:
        import rrship
        name = os.path.basename(path)
        data = open(path, "rb").read()
        okp, msgp, stp = rrsim.play(data)
        st0 = rrsim.unpack_start(rrsim.parse_rrc(data)["start"])
        o = rrsim.nvb()
        _d, _f, _r, presses = rrship.skim_flight(SKIMNAME.match(name).group(1),
                                                 int(SKIMNAME.match(name).group(2)))
        want = presses[-1][2]
        check(okp and stp.nav[o["SFUEL"]] == want and stp.nav[o["JFUEL"]] == st0.nav[o["JFUEL"]]
              and [h for h, _n, _s in presses] == [rrship.SK_TAKEN, rrship.SK_TAKEN, rrship.SK_DRY],
              "%s: the sub tank %d -> %d by two passes, the third DRY, the jump tank %d untouched (%s)"
              % (name, st0.nav[o["SFUEL"]], stp.nav[o["SFUEL"]], stp.nav[o["JFUEL"]], msgp))
        orig = rrsim.work

        def red(st, b, _orig=orig):     # RED ARM: the units into the JUMP tank
            if b & rrsim.WORK_SKIM:
                st.nav[o["JFUEL"]] = (st.nav[o["JFUEL"]] + (b & 0x3F)) & 0xFF
                return
            _orig(st, b)
        rrsim.work = red
        try:
            okr, msgr, _ = rrsim.play(data)
        finally:
            rrsim.work = orig
        check(not okr, "%s: red arm: the skim's units into the jump tank part the reference "
              "from it (%s)" % (name, msgr), "the recording never skims")
    killed = []
    rrsim.POD_RULE = False
    try:
        for path in RECS:
            if PJUMPNAME.match(os.path.basename(path)):
                continue
            if PODNAME.match(os.path.basename(path)):
                okp, msgp, _ = play_any(open(path, "rb").read())
                check(not okp, "%s: red arm: with a pod an EVT_POD (no group rule) the "
                      "reference parts from it (%s)" % (os.path.basename(path), msgp))
            elif not play_any(open(path, "rb").read())[0]:
                killed.append(os.path.basename(path))
    finally:
        rrsim.POD_RULE = True
    import rrnav
    pj = [p_ for p_ in RECS if PJUMPNAME.match(os.path.basename(p_))]
    check(len(pj) == 2, "the parley's chance has a recording each way (%r)"
          % [os.path.basename(p_) for p_ in pj])
    for path in pj:
        name = os.path.basename(path)
        odds = rrnav.PARLEY_ODDS
        rrnav.PARLEY_ODDS = 0 if "parley" in name else 255
        try:
            okr, msgr, _ = play_any(open(path, "rb").read())
        except AssertionError as e:
            okr, msgr = False, str(e)
        finally:
            rrnav.PARLEY_ODDS = odds
        check(not okr, "%s: red arm: the chance forced the other way (PARLEY_ODDS %d) "
              "parts from it (%s)" % (name, 0 if "parley" in name else 255, msgr))
    check(killed, "red arm: without the kill's pod %d recordings part from the "
          "reference (%s)" % (len(killed), ", ".join(killed[:4])),
          "no recording kills an enemy whose field rolled cargo")
    # --- A TALK'S HURT (RR_SIMVER 55, 12.12): EVT_HURT, never lethal --------
    hurts = [p_ for p_ in RECS if HURTNAME.match(os.path.basename(p_))]
    check(hurts, "a hurt-* recording (a talk's EVT_HURT: the hull, then the shields "
          "before an ambush)", "EVT_HURT is replayed by none else")
    for path in hurts:
        name = os.path.basename(path)
        data = open(path, "rb").read()
        h = rrsim.parse_rrc(data)
        stream = h["stream"]
        evs = [stream[o + 1] for o, k in records(stream) if k == "ev"]
        okp, msgp, stp = rrsim.play(data)
        check(okp and rrsim.EVT_HURT in evs and stp.phull >= 1,
              "%s: replays with its EVT_HURTs, the hull never below 1 (%s, hull %d)"
              % (name, msgp, stp.phull))
        check([e for e in evs if e in (rrsim.EVT_HURT, rrsim.EVT_TALK)][-2:] ==
              [rrsim.EVT_HURT, rrsim.EVT_TALK],
              "%s: the shields' EVT_HURT before the ambush's EVT_TALK in its tick" % name)
        rrsim.HURT_FLOOR = False            # RED ARM: the floor taken out
        try:
            okr, msgr, _ = rrsim.play(data)
        finally:
            rrsim.HURT_FLOOR = True
        check(not okr, "%s: red arm: the hull's floor taken out (hull 0) parts the "
              "reference from it (%s)" % (name, msgr), "the recording never hurts to the floor")
        # The hurt's TICK. A checkpoint is 256 ticks apart and a hurt a tick
        # late is the same state a tick on (the hull and the drained shields
        # do not regrow), so no checkpoint can see it: the tick is checked on
        # the replay's own trace instead - the drop shows in the very tick
        # the stream puts the EVT_HURT before, not the one after.
        okt, msgt = hurt_on_tick(data)
        check(okt, "%s: each EVT_HURT lands in the tick it precedes (%s)" % (name, msgt))
        keep_h, keep_t, late, ready = rrsim.apply_hurt, rrsim.tick, [], []

        def _late(st, kind, amount):        # RED ARM: applied a tick late
            late.append((kind, amount))

        def _tick(st, inp, *a, **k):
            while ready:                    # before the tick AFTER the one
                keep_h(st, *ready.pop(0))   # it preceded
            r = keep_t(st, inp, *a, **k)
            ready.extend(late)
            del late[:]
            return r
        rrsim.apply_hurt, rrsim.tick = _late, _tick
        try:
            okr, msgr = hurt_on_tick(data)
        finally:
            rrsim.apply_hurt, rrsim.tick = keep_h, keep_t
        check(not okr, "%s: red arm: EVT_HURT applied a tick late is caught (%s)"
              % (name, msgr), "the event's tick is not checked")
    # --- EVERY KILL A LOAD (RR_SIMVER 47, 12.10.10.2; the owner's Q181) -------
    one = []
    rrsim.ONE_RULE = False
    try:
        for path in RECS:
            if not PJUMPNAME.match(os.path.basename(path)) and \
                    not play_any(open(path, "rb").read())[0]:
                one.append(os.path.basename(path))
    finally:
        rrsim.ONE_RULE = True
    check(one, "red arm: a missed salvage draw leaving NO load (RR_SIMVER 46's empty "
          "field) parts %d recordings from the reference (%s)" % (len(one), ", ".join(one[:4])),
          "no recording kills an enemy whose salvage draw missed")

    # --- THE BREACH (H-S21): two sections lost, the cargo's with them ------
    brs = [p for p in RECS if BREACHNAME.match(os.path.basename(p))]
    check(brs, "a breach-* recording (the hull past both thresholds)",
          "the breach's EVT_PSTAT is replayed by none else")
    for path in brs:
        mm = BREACHNAME.match(os.path.basename(path))
        _, fin, run, hits = rrship.breach_flight(mm.group(1), mm.group(2), int(mm.group(3)))
        check(len(hits) == 2 and any(it for _, lost in hits for _, it, _ in lost),
              "%s: two sections breached, one of them laden (%r)" % (os.path.basename(path), hits))
        rrship.BREACH_RULE = False
        try:
            d0, fin0, _, _ = rrship.breach_flight(mm.group(1), mm.group(2), int(mm.group(3)))
        finally:
            rrship.BREACH_RULE = True
        check(d0 != open(path, "rb").read() and rrsim.pack(fin0) != rrsim.pack(fin),
              "%s: red arm: without the breach the flight is another" % os.path.basename(path),
              "the lost cargo never reaches the stat block")

    # (A3u) every utility's rule is exercised by SOME recording (FETCH has
    # nothing to do against a raider, which carries no missile)
    for nm in ("UK_MANTLE", "UK_PORTCULLIS", "UK_COURSER", "UK_FETCH", "UK_THISTLE",
               "UK_TUSK", "UK_GOVERNOR", "UK_REPRIEVE"):
        check(any(uarms.get(nm, [])), "red arm: without %s some recording parts from "
              "the reference (%d tried)" % (nm, len(uarms.get(nm, []))),
              "no recording exercises the utility")

    # --- THE MISSILE COOLDOWN (RR_SIMVER 76, REGULUS-SPEC 12.7.2.1): a launch
    # holds its mount MSL_COOL at least; RED ARM: 75's rule (the record's own
    # cool alone) parts from some shipped recording, the attract demo among
    # them (a PERSON's opening volley) ----------------------------------------
    parted = []
    keep_mc = rrsim.MSL_COOL
    rrsim.MSL_COOL = 0
    try:
        for path in RECS:
            if NAME.match(os.path.basename(path)) and not play_any(open(path, "rb").read())[0]:
                parted.append(os.path.basename(path))
    finally:
        rrsim.MSL_COOL = keep_mc
    check(parted, "red arm: without the missile cooldown (MSL_COOL 0) %d recording(s) part "
          "from the reference (%s)" % (len(parted), ", ".join(parted[:4])),
          "no recording launches two missiles from one mount inside MSL_COOL")

    # --- THE ENEMIES' ARMS (RR_SIMVER 36, A5): a recording at a tier, each
    # rule taken out, must part from the reference -------------------------
    tiered = [p for p in RECS if NAME.match(os.path.basename(p))
              and ".t" in NAME.match(os.path.basename(p)).group(2)]
    check(len(tiered) >= 5, "five recordings against an enemy at a tier (%d)" % len(tiered),
          "the enemies' arms are flown by no recording")
    for rule in ("TIER_FITS", "EHEAT_RULE", "EARC_RULE", "EPAIR_RULE", "EUTIL_RULE"):
        parted = []
        setattr(rrsim, rule, False)
        try:
            for path in tiered:
                if not play_any(open(path, "rb").read())[0]:
                    parted.append(os.path.basename(path))
        finally:
            setattr(rrsim, rule, True)
        if rule == "TIER_FITS" and not parted:   # (the fit is the SPAWN's: a
            for path in tiered:                     # recording's start holds it -
                mm = NAME.match(os.path.basename(path))     # made again without
                st0 = rrsim.unpack_start(rrsim.parse_rrc(open(path, "rb").read())["start"])
                setattr(rrsim, rule, False)
                try:
                    flat = rrsim.new_state(mm.group(1).split(".")[0].upper(),
                                           mm.group(2), int(mm.group(3)))
                finally:
                    setattr(rrsim, rule, True)
                if [w.kind for w in flat.estat.w] != [w.kind for w in st0.estat.w]:
                    parted.append(os.path.basename(path))
        if rule == "EHEAT_RULE" and not parted:  # (a heat that never locks
            keep_t, seen = rrsim.tick, []           # moves no checkpoint: the
                                                    # rule is the heat byte itself)
            def _tk(st, inp, _k=keep_t):
                ev = _k(st, inp)
                seen.append(max(st.eheat))
                return ev
            rrsim.tick = _tk
            try:
                for path in tiered:
                    play_any(open(path, "rb").read())
            finally:
                rrsim.tick = keep_t
            if max(seen or [0]):
                parted.append("the heat byte (%d at most)" % max(seen))
        check(parted, "red arm: without %s a tiered recording parts from the reference (%s)"
              % (rule, ", ".join(parted)), "no recording exercises it")
    # THE DROP (rrship.kill_drop): a tier-5 gunship's pod by tseed - its
    # weapons, SCEPTRE at d 31, the cargo past the odds; the rule out: cargo
    g = rrsim.ENEMY_SHIPS["gunship"]["model"]
    lk = rrship.LOOT_KILL | 5
    got = {rrship.kill_cargo(ts, lk, g)[0] for ts in range(0, 2048, 32)}
    want = {rrship.weapon_item(w) for w in (rrship.W_SERPENTINE, rrship.W_ROOK, rrship.W_SCEPTRE)}
    check(want <= got, "a tier-5 gunship's pods hold its SERPENTINE, its ROOK and SCEPTRE (%r)"
          % sorted(got))
    n = sum(1 for ts in range(2048) if rrship.kill_drop(g, 0, ts))
    check(n == 2048 * 4 // 32, "tier 0: a weapon in 1 of 8 kill pods (%d of 2048)" % n)
    rrship.DROP_RULE = False
    try:
        check(not any(rrship.kill_drop(g, 7, ts) for ts in range(2048)),
              "red arm: without the drop no pod holds a weapon")
    finally:
        rrship.DROP_RULE = True

    # --- THE RACKS' REFILL (RR_SIMVER 30, A3): rrsim.reload and EVT_RELOAD --
    st = rrsim.new_system("corsair", 3)
    st.pammo = [0, 1]
    ev, rsv = rrsim.reload(st, [0, 9])
    eq((ev, rsv), (bytes([0, 3, st.pflare]), [0, 7]),
       "reload: the LURCHER's rack 1 -> 3 out of a reserve of 9")
    st.flags |= rrsim.SF_ENEMY
    eq(rrsim.reload(st, [0, 9])[0], None, "reload: none while an enemy is present")
    st.flags &= ~rrsim.SF_ENEMY & 0xFF
    st0 = st.copy()
    data, fin = rrsim.record(st0, [0] * 20, rrsim.player_index("corsair") << 8 | 0xFF,
                             events={5: [(rrsim.EVT_RELOAD, ev)]})
    okr, msgr, pst = rrsim.play(data)
    check(okr and list(pst.pammo) == [0, 3], "a recording with EVT_RELOAD replays to "
          "the refilled racks (%s)" % msgr)

    # --- SHL's attract demo is the shipped recording ------------------------
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    shl = open(os.path.join(t.dir, "rrshl.bin"), "rb").read()
    import os88lz
    import rrpack                       # (kept PACKED since RR_ABI 122, 19.11.6)
    at = []
    for name in (DEMO, DEMO2):          # (15.3, 2026-12-14: two, in turn)
        demo = open(os.path.join(ROOT, "tests", "regulus", name), "rb").read()
        z = rrpack.pack(demo)
        at.append(shl.find(z))
        check(at[-1] >= 0 and os88lz.decompress(z, os88lz.LZB, len(demo)) == demo,
              "rrshl.bin carries %s packed (%d -> %d bytes), unpacking to it byte "
              "for byte" % (name, len(demo), len(z)),
              "REGULUS-SPEC 15.3: the attract demo replays this file; a stale "
              "copy plays a different fight and reports BAD0 in RRDB_TRACE")
        okd, msgd, std = rrsim.play(demo)
        check(okd and std.result == rrsim.RES_WON and std.tick <= 75 * 36,
              "%s: the PERSON's fight, won inside 75 s (%s, %d ticks)" % (name, msgd, std.tick),
              "15.3: a demo ends in a clear win in a watchable time")
    # the alternation (sh_dalt): SHL's listing has the toggle choosing the
    # second stream (RED: a SHL that always unpacks sh_rrc plays one fight)
    lst = open(os.path.join(t.dir, "rrshl.lst")).read()
    check(re.search(r"xor\s+byte \[sh_dalt\], 1", lst) and re.search(r"mov\s+si, sh_rrc2", lst)
          and at[0] != at[1],
          "SHL's sh_demo_go toggles sh_dalt and unpacks sh_rrc2 on every other start "
          "(the two streams at %d and %d)" % tuple(at),
          "15.3: the title's idle plays the two demos in turn (regulus-demo-idle sees it)")
    bad = bytearray(demo)
    bad[100] ^= 1
    check(shl.find(rrpack.pack(bytes(bad))) < 0, "RED ARM: a recording one bit "
          "off is not what rrshl.bin carries")
    done("t_regulus_sim")


if __name__ == "__main__":
    main()
