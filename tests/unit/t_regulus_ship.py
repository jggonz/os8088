#!/usr/bin/env python3
"""t_regulus_ship - Regulus Run's ships, hold, credits and save slots
(docs/REGULUS-SPEC.md 19, Phase 4a): the host references are what the guest
will be made equal to, so they are held here.

Host only, no build:

  * `rrship.py --selfcheck` passes: the classes and their stock derivation
    (CORSAIR = today's player fighter but its armour), the masks equal
    rrshipart's and the lattice the viewscreen's legible most, the bonus and
    the load, each part's effect, the hold, breach and repair, the enemy
    tier rule at tier 0, nine slots round-tripped, single-bit flips refused
    slot by slot, the meaning fence's RED ARMS, ABANDON paid as a death, the
    write window on four cluster sizes;
  * `rrsim.py --selfcheck` passes in LAYOUT 22 (RR_LAYOUT=22): the whole of
    it in the stat block 22, plus layout_selfcheck (19.16: today's ships fly
    alike in both layouts; its red arms part them);
  * RED ARM of this row: a derivation that forgets the load factor is seen
    (a loaded ATLAS would fly at full speed), so the row can fail;
  * THE ARMS' GUEST TABLE (RR_ABI 53, REGULUS-SPEC 12.7.7): rrarms.inc as
    `rrship.py emit-fence` writes it, assembled by nasm, is arms_bytes()
    byte for byte - the engine record of every weapon is rrsim's WEAPON22
    packing of its row - and a row changed in the table moves the bytes
    (its red arm).
"""
import tempfile
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrship as R                                          # noqa: E402


def run(tool, *args, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool)] + list(args),
                          capture_output=True, text=True, env=e)


def main():
    r = run("rrship.py", "--selfcheck")
    check(r.returncode == 0 and "rrship selfcheck OK" in r.stdout,
          "rrship.py --selfcheck (rc %d)" % r.returncode, r.stdout + r.stderr)
    r = run("rrsim.py", "--selfcheck", env={"RR_LAYOUT": "22"})     # (48: PIERCE 23, SPLIT 25)
    check(r.returncode == 0 and "selfcheck OK" in r.stdout and "stat block 48 bytes" in r.stdout,
          "rrsim.py --selfcheck in layout 22 (rc %d)" % r.returncode, r.stdout[-2000:] + r.stderr)
    # red arm: the load factor taken away, a loaded ATLAS's top speed is
    # its unladen one - the comparison below sees it
    s0 = R.stat_of(R.derive(R.ATLAS)).speed_max
    s1 = R.stat_of(R.derive(R.ATLAS, cargo=280)).speed_max
    check(s1 < s0, "cargo slows the ATLAS (%d -> %d)" % (s0, s1))
    keep = R.load_factor
    R.load_factor = lambda mass, cargo: 256
    try:
        s2 = R.stat_of(R.derive(R.ATLAS, cargo=280)).speed_max
    finally:
        R.load_factor = keep
    eq(s2, s0, "red arm: without the load factor the ATLAS flies unladen")
    with tempfile.TemporaryDirectory() as tmp:
        def asm():
            R.emit_fence(tmp)
            src = os.path.join(tmp, "t.asm")
            out = os.path.join(tmp, "t.bin")
            open(src, "w").write('%include "rrarms.inc"\n')
            r = subprocess.run(["nasm", "-f", "bin", "-I", tmp + "/", "-o", out, src],
                               capture_output=True, text=True)
            return r.returncode, (open(out, "rb").read() if r.returncode == 0 else r.stderr)
        rc, got = asm()
        want = b"".join(R.arms_bytes())
        check(rc == 0 and got == want, "rrarms.inc assembles to rrship.arms_bytes() (%d bytes)" % len(want),
              got if rc else "the guest's table is not the host's")
        keep = dict(R.WEAPONS[R.W_SAKER]['rec'])
        R.WEAPONS[R.W_SAKER]['rec']['dmg'] += 1
        try:
            rc, got2 = asm()
        finally:
            R.WEAPONS[R.W_SAKER]['rec'] = keep
        check(rc == 0 and got2 != got, "red arm: a row changed in the table moves the guest's bytes")
    done("t_regulus_ship")


if __name__ == "__main__":
    main()
