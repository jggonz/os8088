#!/usr/bin/env python3
"""regulusexact - Regulus Run's renderer EXACT against its reference on every
raster core: tools/rrexact.py run as a row (docs/REGULUS-SPEC.md 11.3,
8.4, 17.9; the combat plan's `regulus-render`).

rrexact pins packets through SCENE (FLT and SHL unloaded, the host owning
the packet) and diffs what R3D drew against tools/rrrender.py, one pinned
scene after another - ships at every range and pose, two objects, lines,
every backdrop kind and disc size, the planets' night side, the areas as
FLT places them, the dust stepped by every motion, and NAV's extension
(markers, streaks, a large object, the sub-window). THE SCENE LIST IS
RREXACT'S OWN: this row pins none of its own, so it follows the tool as the
renderer's scenes are added or changed. Four legs:

  cga       R3DC into COMPOSE, os8088_5150_cga_gla
  planar16  R3DP into VP's hidden mode 0Dh page, os8088_xt_vga
  hercpage  R3DH into the hidden Hercules page, os8088_5150_herc_gla
  herc      R3D into COMPOSE with the Hercules PRIMARY beside a colour
            card (RRPRIMARY=herc), os8088_5150_both_gla

Each leg must print a result line for at least MIN_SCENES scenes, every
one OK, "EXACT <adapter>: ALL OK", and where the core has a dirty list and
one page the glass compared ALL OK; a paged core both pages drawn. rrexact's
build/ reads are pointed at the run's tree (os88build.at), and what it
writes for a differing scene goes in a directory of this run's own.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
from os88fixture import need                                # noqa: E402

SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
LEGS = (("cga", "os8088_5150_cga_gla", {}),
        ("planar16", "os8088_xt_vga", {}),
        ("hercpage", "os8088_5150_herc_gla", {}),
        ("herc", "os8088_5150_both_gla", {"RRPRIMARY": "herc"}))
MIN_SCENES = 100
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusexact: FAIL %s" % msg, flush=True)
    return cond


def leg(adapter, machine, env, farm, out):
    e = dict(os.environ, RRROOT=farm, RREXACT=out, **env)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "rrexact.py"),
                        machine, adapter], cwd=ROOT, env=e, capture_output=True,
                       text=True, timeout=1500)
    log = r.stdout + r.stderr
    res = re.findall(r"^\s*\d+ (\S.{0,25}?)\s+(OK |BAD)\s(.*)$", log, re.M)
    bad = [n for n, v, rest in res if v != "OK " or "BAD" in rest]
    nnav = sum(1 for n, _, _ in res if n.startswith("NV"))
    paged = adapter in ("planar16", "hercpage")
    fin = re.search(r"^EXACT %s: (.*)$" % adapter, log, re.M)
    ok = (r.returncode == 0 and len(res) >= MIN_SCENES and not bad and fin
          and fin.group(1).startswith("ALL OK")
          and (paged or "glass ALL OK" in fin.group(1))
          and (not paged or re.search(r"^pages drawn: \['\w+', '\w+'\]$", log, re.M)))
    check(ok, "%s on %s: rc %d, %d scenes (%d NAV), %d BAD %s; %s\n%s"
          % (adapter, machine, r.returncode, len(res), nnav, len(bad), bad[:8],
             fin.group(0) if fin else "no EXACT line", log[-1500:]))
    if ok:
        print("regulusexact: %-8s %s: %d scenes exact (%d of them NAV's)%s"
              % (adapter, machine, len(res), nnav,
                 "" if paged else ", the glass too"), flush=True)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:] or [a for a, _, _ in LEGS]
    with tempfile.TemporaryDirectory() as farm:
        # rrexact chdirs to RRROOT and reads build/<x> there: a root whose
        # build/ is the tree os88build.at answers for, the rest the repo's
        os.symlink(os.path.dirname(os.path.abspath(os88build.at("build/regulus.lst"))),
                   os.path.join(farm, "build"))
        for e in os.listdir(ROOT):          # (the symbol reader assembles
            if e != "build":                # the kernel from there too:
                os.symlink(os.path.join(ROOT, e), os.path.join(farm, e))
        for adapter, machine, env in LEGS:
            if adapter in only:
                out = os.path.join(farm, "out-" + adapter)
                os.makedirs(out)
                leg(adapter, machine, env, farm, out)
    if FAILS:
        print("regulusexact: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusexact: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
