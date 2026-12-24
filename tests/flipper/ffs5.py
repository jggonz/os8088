#!/usr/bin/env python3
"""ESCAPEMENT's music on the real sequencer: apps/flipper/ffsnd.inc held to
docs/plans/floppy-flipper/esc/music/emusic.py's model (ESeq), on the AdLib and on the speaker (FLIPPER-SPEC 115.2).

tests/ffprobe/ffp4.asm is the probe (the game's own sound module, a script of calls made to the frame) and ffp4.py its
driver, as ffk3.py's for 640K; the songs are the table file's own (tools/ffescshow.py: the three with two fittings carry
a third order table, so no fitting is past a song's end), and the scripts what only this table does: a song in its two
dresses, midnight in the three of the song it came from and cut at once, the backwards stings, an effect over all of it.
At every frame looked at, the whole of the sequencer's state is the model's.

    python3 tests/flipper/ffs5.py [fm|spk ...]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "ffprobe")]
import ffesc               # noqa: E402
import ffescshow as SH     # noqa: E402

ffesc.describe()
K, BANK, SONGS, SND, PARTS = SH.music()                 # (emusic.py puts its sequencer in ffmusic's place)
import ffp4                # noqa: E402

F = ffp4.F
FPS = {"fm": 35, "spk": 30}


def emit(d):
    """The parts as ffp4.asm names them, and the names its keys use"""
    d = Path(d)
    (d / "EHSND.BIN").write_bytes(SND)
    fx = list(BANK.sfx)
    L = ["FS_NSONG equ %d" % len(SONGS), "FSX_BUMP equ %d" % fx.index("cup0"), "FSX_DRAIN equ %d" % fx.index("outlane"),
         "FS_SONG_SSTART equ %d" % K.SONGS.index("sjob"), "FS_SONG_MDILATE equ 1", "FS_SONG_MSINGUL equ 3",
         "FS_SONG_ATTRACT equ %d" % K.SONGS.index("eattract")]
    for i, s in enumerate(SONGS):
        (d / ("EHM%d.BIN" % i)).write_bytes(PARTS[s.id])
    (d / "ffsndgen.inc").write_text("\n".join(L) + "\n")


def no(name):
    return K.SONGS.index(name) + 1


def scripts():
    fx = list(BANK.sfx).index
    NOW = 0
    # a night: both dresses of each song, its sting, its way back; then midnight at once in each song's dress
    night = [(0, "fit", 0, 0), (0, "song", no("clock"), 0), (60, "fx", fx("cup0"), 0), (150, "fit", 1, 0),
             (260, "sting", no("sjob"), 0), (300, "fx", fx("strike"), 0), (420, "fit", 0, 0), (520, "cut", no("king"), NOW),
             (560, "fit", 1, 0), (700, "sting", no("sback1"), 0), (860, "cut", no("green"), NOW), (900, "fit", 0, 0),
             (1000, "sting", no("sback2"), 0)]
    t = 1150
    for f in range(3):
        night += [(t, "fit", f, 0), (t, "cut", no("midnight"), NOW), (t + 40, "fx", fx("stroke1") + f, 0), (t + 170, "sting", no("sruns"), 0)]
        t += 260
    night += [(t, "fit", 0, 0), (t, "cut", no("eattract"), NOW), (t + 30, "sting", no("sover"), 0)]
    # the third order table, which no song is asked for and none may trip over; and every song there is
    tour = [(0, "fit", 2, 0), (0, "song", no("clock"), 0)]
    for i in range(2, len(K.SONGS) + 1):
        tour += [(90 * (i - 1), "fit", i % 3, 0), (90 * (i - 1), "sting" if K.SONGS[i - 1][0] == "s" else "cut", i, 0)]
    # every effect, one over another
    beat = [(0, "fit", 1, 0), (0, "song", no("green"), 0)] + [(20 + 14 * i, "fx", i, 0) for i in range(len(BANK.sfx))]
    return (("night", night, sorted({e[0] + k for e in night for k in (1, 3, 14, 31, 55)})),
            ("tour", tour, sorted({e[0] + k for e in tour for k in (1, 20, 47, 80)})),
            ("effects", beat, sorted({e[0] + k for e in beat for k in (1, 6, 12)})))


def main():
    arms = [a for a in sys.argv[1:] if a in FPS] or ["fm", "spk"]
    ffp4.OUT = ROOT / "build" / "ffpe"
    F.emit, F.SONGS = emit, [s + ".bmu" for s in K.SONGS]
    sym = ffp4.build()
    parts = [PARTS[s.id] for s in SONGS]
    print("ffsnd.inc: %d bytes of code; the bank %d bytes, %d songs of %d, %d effects"
          % (sym["#code"], len(SND), len(parts), sum(map(len, parts)), len(BANK.sfx)))
    bad = 0
    for arm in arms:
        with ffp4.Rig(arm, sym) as r:
            for name, sc, stops in scripts():
                bad += ffp4.script_check(r, SND, parts, FPS[arm], sc, stops, name)
    print("ffs5: %s" % ("%d difference(s)" % bad if bad else "the guest's sequencer is the model's"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
