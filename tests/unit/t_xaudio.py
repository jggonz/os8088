#!/usr/bin/env python3
"""XMASTREE's Holiday Radio logic (apps/xmastree/xt_audio.c) on the host.

    python3 tests/unit/t_xaudio.py

Builds tests/xmjuke/xa_hosttest.c - xt_audio.c itself, #included, over a stub
of the second player - with the host C compiler under ASan/UBSan, and runs
it: the radio moves on at a track's end and wraps, repeat holds, shuffle
never repeats the track it leaves and reaches every track, Previous walks
the history, pause freezes the place, a stopped radio stays stopped, music
off and route Off neither sound nor spin, the effects' rate limit (one
start a tick, never cut by a lesser, never restarted by itself), the meter
falls to 0 in silence, and the three settings bytes round-trip while
garbage keeps the defaults. The guest looks (xmjukespk/fm/midi) check the
SOUND; this checks the decisions.

Break it on purpose: make xa_pick return r without skipping xa_cur and the
shuffle checks go red.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "tests", "xmjuke", "xa_hosttest.c")
OUT = os.path.join(ROOT, "build", "xa_hosttest")


def main():
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not cc:
        print("t_xaudio: SKIP - no host C compiler")
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    flags = ["-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-g",
             "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]
    r = subprocess.run([cc] + flags + ["-o", OUT, SRC], capture_output=True, text=True)
    if r.returncode:
        sys.exit("t_xaudio: the host build failed:\n" + r.stderr)
    r = subprocess.run([OUT], capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    if r.returncode:
        sys.exit("t_xaudio: " + (r.stderr.strip() or "failures above"))


if __name__ == "__main__":
    main()
