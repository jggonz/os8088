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
    for the passive bot) by `rrsim.fight` and comes out byte-identical: the
    recordings are not merely self-consistent, they are what today's rules
    and today's bot produce;
  * SHL's attract demo is fighter-gunship-s7.rrc as shipped, byte for byte
    (REGULUS-SPEC 15.3), checked in a private-tree `make regulus`;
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
NAME = re.compile(r"^([a-z]+)-([a-z]+)-s(\d+)(-passive)?\.rrc$")
DEMO = "fighter-gunship-s7.rrc"


def regenerate(path):
    """The recording rrsim.fight makes for this file's name, or None."""
    m = NAME.match(os.path.basename(path))
    if not m:
        return None
    pl, en, seed, passive = m.group(1), m.group(2), int(m.group(3)), m.group(4)
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "f.rrc")
        rrsim.fight(pl, en, seed, 6000, 0 if passive else 1, out=out)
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
            st, _ = rrsim.fight("raider", "gunship", seed, 1600, 1, out=p)
            outs.append((open(p, "rb").read(), rrsim.checksum(st)))
    check(outs[0] == outs[1], "seed 11 twice: identical recordings "
          "(%d bytes, final %04X / %04X)"
          % (len(outs[0][0]), outs[0][1], outs[1][1]),
          "the reference must be a function of its seed and inputs alone")
    check(outs[0][0] != outs[2][0], "seed 11 and seed 12 differ",
          "the control: a sim that ignored its seed would pass the line above")
    h = rrsim.parse_rrc(outs[0][0])
    check(sum(1 for i in range(0, len(h["stream"]), 3)
              if h["stream"][i] == 0) >= 3,
          "the determinism flight carries checkpoints",
          "with none, 'identical' compares two input streams and no state")

    # --- the shipped recordings --------------------------------------------
    check(len(RECS) >= 3, "%d recordings under tests/regulus/" % len(RECS),
          "an empty glob makes every check below vacuous")
    for path in RECS:
        name = os.path.basename(path)
        data = open(path, "rb").read()
        h = rrsim.parse_rrc(data)
        eq(h["simver"], rrsim.RR_SIMVER, "%s: simulation version" % name,
           "a rule changed and RR_SIMVER moved: re-record the shipped set "
           "(rrsim.py fight ... --out) in the same commit")
        ok, msg, st = rrsim.play(data)
        check(ok, "%s replays: %s" % (name, msg),
              "the reference no longer reaches the checkpoints this "
              "recording was made with - FLT is compared against it")
        ncks = sum(1 for i in range(0, len(h["stream"]), 3)
                   if h["stream"][i] == 0)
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
        recs = [i for i in range(0, len(s), 3) if s[i]]
        k = recs[len(recs) // 2]
        s[k + 1] ^= rrsim.IN_YAW_R | rrsim.IN_PITCH_UP
        bad = data[:32 + len(h["start"])] + bytes(s)
        okb, msgb, _ = rrsim.play(bad)
        check(not okb and "DIVERGED" in msgb,
              "%s with one input flipped is refused (%s)" % (name, msgb),
              "the row's red arm: a replay that cannot fail proves nothing")
        s = bytearray(h["stream"])
        ck = [i for i in range(0, len(s), 3) if s[i] == 0][0]
        s[ck + 1] ^= 1
        okc, msgc, _ = rrsim.play(data[:32 + len(h["start"])] + bytes(s))
        check(not okc and "checkpoint" in msgc,
              "%s with a checkpoint altered is refused (%s)" % (name, msgc))

    # --- SHL's attract demo is the shipped recording ------------------------
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    shl = open(os.path.join(t.dir, "rrshl.bin"), "rb").read()
    demo = open(os.path.join(ROOT, "tests", "regulus", DEMO), "rb").read()
    check(shl.find(demo) >= 0, "rrshl.bin carries %s byte for byte" % DEMO,
          "REGULUS-SPEC 15.3: the attract demo replays this file; a stale "
          "copy plays a different fight and reports BAD0 in RRDB_TRACE")
    done("t_regulus_sim")


if __name__ == "__main__":
    main()
