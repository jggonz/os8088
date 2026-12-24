#!/usr/bin/env python3
"""Every combination of the tuning round's changes, built whole: its table, its picture and its props.

    python3 ktunebuild.py WORK [name ...]       # WORK/A+B/k640/... ; all of klayout.combos() unless named. 4 at once

WORK is scratch. Each is a copy of this folder with $K640_LAYOUT set, so nothing here is written. page/mktune.py
puts them on one page.
"""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import klayout  # noqa: E402


def one(work, name):
    d = os.path.join(work, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "k640", "out", "props"))
    for n in ("sim", "retro", "ehart.py", "ehlayout.py", "probe", "art"):
        os.symlink(os.path.join(UP, n), os.path.join(d, n))
    for n in os.listdir(HERE):
        s = os.path.join(HERE, n)
        if n.endswith((".py", ".md")):
            shutil.copy(s, os.path.join(d, "k640", n))
        elif os.path.isdir(s) and n not in ("out", "__pycache__"):
            os.symlink(s, os.path.join(d, "k640", n))
    env = dict(os.environ, K640_LAYOUT=name, PYTHONDONTWRITEBYTECODE="1")
    for tool in ("ktable.py", "kart.py", "kcards.py", "kprops.py"):
        r = subprocess.run([sys.executable, tool], cwd=os.path.join(d, "k640"), env=env, capture_output=True, text=True)
        if r.returncode:
            return name, "%s: %s" % (tool, (r.stdout + r.stderr)[-1500:])
        if tool == "kart.py":
            said = [ln for ln in r.stdout.splitlines() if "solids" in ln or "stopped" in ln]
    return name, "; ".join(said)


def main(work, *names):
    with ThreadPoolExecutor(4) as ex:
        for name, said in ex.map(lambda n: one(work, n), names or klayout.combos()):
            print("%-10s %s" % (name, said), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
