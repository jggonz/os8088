#!/usr/bin/env python3
"""gatebench.py - the lanegate's passage, measured (docs/plans/REGULUS-GATE-PLAN.md 2).

A MEASUREMENT, not a suite row. tools/rrbench.py's `nav` with RRNAVPLAN=props is the
instrument - MartyPC's cycle counter at every stage of a host-stepped flight, the guest's
blocks compared with the reference's after every frame - but its own plan still flies
KESTREL, which left the game at GENVER 9 (REGULUS-SPEC 18.26): on this tree the guest's
blocks DIFFER from frame 0 and it times the wrong flight. This points the same run at THE
REGULUS SYSTEM, as tests/regulusprops.py does, and flies the one leg to the LANEGATE.

    python3 docs/plans/regulus-gate/gatebench.py plan            # the frames and ranges
    RRNAVPLAN=props BENCHOUT=dir SHOTDIR=dir SHOTS=250,258,263,269,272,275 \\
        python3 docs/plans/regulus-gate/gatebench.py c|h|v TAG   # -> dir/TAG.json
    ... TRACE=262 TRACESEQ=1 TRACEMAX=900000 ...                 # frame 262, by instruction

Needs `make build/regulus360.img build/os8088-360.img` and `make marty`.
"""
import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
os.chdir(REPO)
import rrbench as B         # noqa: E402
import rrnav as NV          # noqa: E402
import rrnavbench as NB     # noqa: E402

_plan = NB.plan_props
NB.SY = NV.REGULUS
NB.PROPS_SEED = NB.REG_PROPS_SEED
NB.plan_props = lambda seed: _plan(seed, NV.REGULUS, 24, True, (("LANEGATE", "gate"),))

if __name__ == "__main__":
    if sys.argv[1] == "plan":
        plan, (ok, why) = NB.plan_props(NB.PROPS_SEED)
        assert ok, why
        out = os.environ.get("BENCHOUT")
        if out:                         # (gatemock.py now reads it)
            json.dump([f["lz"] for f in plan], open(os.path.join(out, "plan.json"), "w"))
        for i, f in enumerate(plan):
            if f["stage"] == "gate.through":
                print(i, f["lz"], "GATE" if f["gate"] else "")
    else:
        B.navrun(sys.argv[1], sys.argv[2])
