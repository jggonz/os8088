#!/usr/bin/env python3
"""regulussong - Regulus Run's MUSIC: the source analysed on the host, and
two songs played by the guest's SND equal to tools/rrsong.py's Player
register pair for register pair, on an AdLib and on the speaker
(docs/REGULUS-SPEC.md 14.4-14.6).

  * HOST: `rrsong.check` over every apps/regulus/music/*.rrs - every song
    in its key, whole beats a bar, no stuck note, the loop point on a bar
    line - with no finding; every song the emitted rrsnd.inc numbers
    (SONG_*) is one `check` analysed (none skipped). RED ARM: the same
    source with one note of a song in a key moved a semitone OUT of it is
    a finding - so `check` can fail;
  * GUEST, AdLib (os8088_5150_herc_sb_gla): tools/rrsongguest.py's PARITY
    for `title` and `combat` - the game at SETUP, the host's song request,
    Player set to SND's own state, two breakpoints in SND (its SERVICE and
    its OPL write batch), every service made again by Player and its
    register pairs the guest's, pair for pair, over SECS guest seconds;
  * GUEST, the speaker (os8088_5150_herc_gla): the same for `title` and
    `system`, the tone calls compared.

The guest half IS rrsongguest's parity (a measurement tool, run here as a
row): this file points its build/ reads at the run's tree
(os88build.at) and asserts that each song was compared and came out EQUAL.
"""
import io
import os
import re
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import rrsong                                               # noqa: E402
from os88fixture import need                                # noqa: E402

SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
MUSIC = os.path.join(ROOT, "apps", "regulus", "music")
SECS = 6.0
GUEST = (("os8088_5150_herc_sb_gla", "fm", ("title", "combat")),
         ("os8088_5150_herc_gla", "speaker", ("title", "system")))
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulussong: FAIL %s" % msg, flush=True)
    return cond


def source():
    src = rrsong.Source()
    for f in sorted(os.listdir(MUSIC)):
        if f.endswith(".rrs"):
            src.load(os.path.join(MUSIC, f))
    return src


def host():
    src = source()
    buf = io.StringIO()
    with redirect_stdout(buf):
        n = rrsong.check(src)
    out = buf.getvalue()
    names = [s.name for s in src.ordered_songs()]
    shown = re.findall(r"^(\w+)\s+(?:loop|sting)\s", out, re.M)
    check(n == 0, "rrsong check: %d finding(s):\n%s" % (n, out[-1500:]))
    inc = open(os88build.at("build/rrgen/rrsnd.inc")).read()
    emitted = sorted(x.lower() for x in re.findall(r"^SONG_(\w+) equ", inc, re.M))
    check(len(names) >= 10 and sorted(shown) == sorted(names)
          and set(emitted) <= set(names),
          "every song analysed: check printed %s; the source has %s; rrsnd.inc "
          "numbers %s" % (sorted(shown), sorted(names), emitted))
    # RED ARM: one note moved a semitone out of its song's key
    red = source()
    for song in red.ordered_songs():
        if not song.key:
            continue
        for pname, tr in song.order:
            for ch, ev in song.patterns[pname].items():
                if song.chans[ch][1]:
                    continue
                for k, (kind, a, ln) in enumerate(ev):
                    if kind in "nl" and (a + tr + 1) % 12 not in song.key[1]:
                        ev[k] = (kind, a + 1, ln)
                        with redirect_stdout(io.StringIO()):
                            nr = rrsong.check(red)
                        check(nr > 0, "RED ARM: %s with a note moved out of %s "
                              "passes check" % (song.name, song.key[0]))
                        return len(names)
    check(False, "RED ARM: no song had a note to move out of its key")
    return len(names)


def guest():
    """rrsongguest's parity, its build/ reads pointed at the run's tree."""
    import rrsongguest as G
    with tempfile.TemporaryDirectory() as farm:
        # rrsongguest reads ROOT/build/<x> and ROOT/apps/...: a ROOT whose
        # build/ is the tree os88build.at answers for
        os.symlink(os.path.dirname(os.path.abspath(os88build.at("build/rrsnd.lst"))),
                   os.path.join(farm, "build"))
        os.symlink(os.path.join(ROOT, "apps"), os.path.join(farm, "apps"))
        G.ROOT = farm
        for machine, kind, songs in GUEST:
            G.FAILS[:] = []
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    rc = G.main(["parity", "-m", machine, "-s", ",".join(songs),
                                 "--secs", str(SECS)])
            except SystemExit as e:
                rc = e.code
            out = buf.getvalue()
            got = dict(re.findall(r"parity (\w+)\s+\w+: .*?, (EQUAL|\w+)$", out, re.M))
            check(rc == 0 and all(got.get(s) == "EQUAL" for s in songs)
                  and ("backend FM" in out) == (kind == "fm"),
                  "%s (%s): rrsongguest parity rc %s, songs %r:\n%s"
                  % (machine, kind, rc, got, out[-1500:]))
            for ln in out.split("\n"):
                if ln.startswith("rrsongguest: parity"):
                    print("regulussong: %s" % ln[len("rrsongguest: "):], flush=True)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    n = host()
    print("regulussong: rrsong check: %d songs, no finding; the red arm "
          "refused" % n, flush=True)
    guest()
    if FAILS:
        print("regulussong: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulussong: ok")


if __name__ == "__main__":
    main()
