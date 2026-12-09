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
    (its red arm);
  * THE ENEMY TABLE AND THE LADDERS (RR_SIMVER 42, REGULUS-SPEC 19.9.3,
    19.9.4): rows 0..15 enemies and 16..21 civil, each row's model its hull's
    prop id (rrmodel.PROP_IDS by name, R3D's own for 0..2); every ladder
    candidate an ENEMY row, a faction's own hull never in a livery, faction 0
    and a slot past 2 the row's ship; a spawn record's SPAWN_LIV taken to the
    block's elivery and FRAME's object 0 (rrsim.frame_objects) - its RED ARM
    the reference without the livery bit, and the table's (a model id one off)
    seen.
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
import rrsim as S                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrmodel as M                                         # noqa: E402

OWN_HULLS = ("cutter", "picket", "frigate", "bigbox", "prowler", "warden", "jalopy", "talon")


def table_ok(ships):
    """-> the rows of rrsim's ENEMY_SHIPS (by SHIP_NAMES) whose model is not
    its hull's id"""
    ids = {v: k for k, v in M.PROP_IDS.items()}
    own = {"fighter": 0, "gunship": 1, "raider": 2}
    return [n for n in S.SHIP_NAMES if ships[n]["model"] != own.get(n, ids.get(n))]


def enemy_table():
    eq(S.ENEMY_N, 16, "rows 0..15 are enemies")
    eq(S.SHIP_NAMES[S.CIVIL_FIRST:], ["dropvan", "mattock", "skip", "jerrycan", "liner",
                                      "bulker"], "rows 16..21 are the civil hulls")
    eq(table_ok(S.ENEMY_SHIPS), [], "every row flies its own hull's model")
    red = dict(S.ENEMY_SHIPS, talon=dict(S.ENEMY_SHIPS["talon"], model=41))
    eq(table_ok(red), ["talon"], "red arm: a row with its model one off is seen")
    cands = [(f, b, c, r) for f, bands in N.LADDER.items() for b, cells in enumerate(bands)
             for c, pair in enumerate(cells) for r in pair]
    check(all(r & 0x7F < S.ENEMY_N for *_, r in cands), "every ladder candidate is an enemy row")
    bad = [(f, S.SHIP_NAMES[r & 0x7F]) for f, b, c, r in cands
           if r & S.SPAWN_LIV and S.SHIP_NAMES[r & 0x7F] in OWN_HULLS]
    eq(bad, [], "a faction's own hull is never in a livery (11.6.3)")
    eq([N.pick_enemy(0, 5, sl, 0x40) for sl in range(3)], [0, 1, 2],
       "faction 0 keeps the row's ship")
    eq(N.pick_enemy(3, 4, 3, 0), 3, "a slot past 2 keeps the row's ship")
    eq(N.pick_enemy(4, 6, 1, 0x00), S.SHIP_NAMES.index("warden"),
       "THE FEEDERATION's heavy at tier 6, pick 0: the warden")
    eq(N.pick_enemy(3, 0, 0, 0x00), S.SHIP_NAMES.index("fighter") | S.SPAWN_LIV,
       "SCALLYWAGS LOCAL 9's light at tier 0, pick 0: a fighter in their livery")
    eq(len(N.ladder_bytes()), N.LADDER_NFAC * 18, "NAV's table: 18 bytes a faction")
    # the spawn: SPAWN_LIV -> elivery -> FRAME's object 0
    st = S.new_state("corsair", "gunship@3", 5)
    eq(st.elivery, 3 << 2, "a Skirmish's 'gunship@3' flies livery 3 (the block's RRSOL_LIV bits)")
    o0 = S.frame_objects(st, 0, S.FrameState())["objs"][0]
    eq((o0["model"], o0.get("livery")), (1, 3), "FRAME's object 0: the gunship in livery 3")
    st2 = S.new_state("corsair", "gunship", 5)
    eq(st2.elivery, 0, "a Skirmish's plain 'gunship' is as authored")
    keep = S.enemy_class
    S.enemy_class = lambda ship, fac: (ship & 0x7F, 0)
    try:
        st3 = S.new_state("corsair", "gunship@3", 5)
    finally:
        S.enemy_class = keep
    check(S.pack(st3) != S.pack(st), "red arm: without the livery bit the block differs")
    eq(S.enemy_byte("talon.t4@6"), 15 | 6 << 5, "RRSN_ENEMY: the row, the livery in bits 5-7")
    # THE REACH (GENVER 6, REGULUS-SPEC 21.5): every rrfac faction's ladder
    # is flown in a generated galaxy - a table of its own in some system,
    # as a primary or a secondary; RED: every node rolled SCALLYWAGS alone
    import rrgal as G
    import rrfac as F

    def reach(g, body=True):
        out = set()
        for i in range(len(g["nodes"])):
            if not body and i == g["regulus"]:  # (THE REGULUS SYSTEM's tables
                continue                        # are authored: 18.26.1)
            sy = G.generate(G.node_context(g, i))
            out |= {f for t in sy["encs"] for (w, f, _, _) in t if w and f}
        return out
    eq(sorted(reach(G.galaxy(0x2A17))), list(range(1, F.F_N)),
       "every faction's ladder is reachable in a generated galaxy")
    keep = G.node_roll

    def scw(nd):
        keep(nd)
        nd["faction"], nd["sec"] = F.F_SCW, []
    G.node_roll = scw
    try:
        eq(sorted(reach(G.galaxy(0x2A17), body=False)), [F.F_SCW],
           "red arm: a galaxy of SCALLYWAGS reaches one ladder (its authored Regulus aside)")
    finally:
        G.node_roll = keep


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
    enemy_table()
    done("t_regulus_ship")


if __name__ == "__main__":
    main()
