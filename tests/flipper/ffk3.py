#!/usr/bin/env python3
"""640K's music on the real sequencer: apps/flipper/ffsnd.inc held to
docs/plans/floppy-flipper/k640/music/kmusic.py's model (KSeq), on the AdLib and
on the speaker.

tests/ffprobe/ffp4.asm is the probe (the game's own sound module in a bracket of
its own, a script of calls made to the frame) and ffp4.py its driver; this gives
them 640K's bank and songs, and scripts of what only this table does: the tune
dressed by the sound card (four fittings, heard at the bar), a cut-in held and
back, stings over both, and the tune stuck on a note (HLT). At every frame looked
at, the whole of the sequencer's state is the model's: the clock, the order row,
every voice, the effect, the speaker's tone or the chip's shadows.

    python3 tests/flipper/ffk3.py [fm|spk ...]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "ffprobe"))
sys.path.insert(0, str(ROOT / "docs" / "plans" / "floppy-flipper" / "k640" / "music"))
import kmusic as K         # noqa: E402  (it puts its sequencer in ffmusic's place)
import ffp4                # noqa: E402

F = ffp4.F
FPS = {"fm": 35, "spk": 30}


def emit(d):
    """The parts as ffp4.asm names them, and the names its keys use"""
    bank, songs, snd, parts = K.load()
    d = Path(d)
    (d / "EHSND.BIN").write_bytes(snd)
    fx = list(bank.sfx)
    L = ["FS_NSONG equ %d" % len(songs), "FSX_BUMP equ %d" % fx.index("cap0"), "FSX_DRAIN equ %d" % fx.index("drain"),
         "FS_SONG_SSTART equ %d" % K.SONGS.index("scard"), "FS_SONG_MDILATE equ 1", "FS_SONG_MSINGUL equ 6",
         "FS_SONG_ATTRACT equ %d" % K.SONGS.index("kattract")]
    for i, s in enumerate(songs):
        (d / ("EHM%d.BIN" % i)).write_bytes(parts[s.id])
    (d / "ffsndgen.inc").write_text("\n".join(L) + "\n")


def no(name):
    return K.SONGS.index(name) + 1


def scripts(bank):
    fx = list(bank.sfx).index
    main = no("turnkey")
    BAR, HOLD = F.FSC_BAR, F.FSC_HOLD
    # a game's worth: every fitting up and down, a held cut-in, stings over both, HLT
    game = [(0, "fit", 0, 0), (0, "song", main, 0), (60, "fx", fx("cap0"), 0), (150, "fit", 1, 0),
            (260, "sting", no("scard"), 0), (300, "fx", fx("pc0") + 3, 0), (420, "fit", 2, 0), (560, "fit", 3, 0),
            (700, "hang", 91, 0), (712, "fx", fx("halt"), 0), (900, "sting", no("s640"), 0), (910, "hang", 91, 0),
            (1050, "cut", no("kbench"), BAR | HOLD), (1200, "hang", 91, 0), (1230, "pause", 0, 0),
            (1260, "resume", 0, 0), (1330, "fit", 0, 0), (1420, "sting", no("sdisk"), 0), (1550, "back", 0, BAR),
            (1650, "hang", 40, 0), (1700, "sting", no("sover"), 0), (1705, "cut", no("kattract"), BAR)]
    # HLT asked for at every place in a bar, so in a note and between two
    halt = [(0, "fit", 2, 0), (0, "song", main, 0)] + [(40 + 67 * i, "hang", 12 + 5 * i, 0) for i in range(16)]
    # every song there is, cut in at once at each fitting in turn
    tour = [(0, "fit", 3, 0), (0, "song", main, 0)]
    for i in range(2, len(K.SONGS) + 1):
        tour += [(90 * (i - 1), "fit", i % 4, 0), (90 * (i - 1), "cut" if i <= 7 or i == 17 else "sting", i, 0)]
    return (("game", game, sorted(set([e[0] + k for e in game for k in (1, 3, 14, 31, 55)]))),
            ("halt", halt, sorted(set([e[0] + k for e in halt for k in (1, 2, 6, 16, 40)]))),
            ("tour", tour, sorted(set([e[0] + k for e in tour for k in (1, 20, 47, 80)]))))


def main():
    arms = [a for a in sys.argv[1:] if a in FPS] or ["fm", "spk"]
    ffp4.OUT = ROOT / "build" / "ffpk"
    F.emit, F.SONGS = emit, [s + ".bmu" for s in K.SONGS]
    sym = ffp4.build()
    bank, songs, snd, parts = K.load()
    parts = [parts[s.id] for s in songs]
    print("ffsnd.inc: %d bytes of code; the bank %d bytes, %d songs of %d"
          % (sym["#code"], len(snd), len(parts), sum(map(len, parts))))
    bad = 0
    for arm in arms:
        with ffp4.Rig(arm, sym) as r:
            for name, sc, stops in scripts(bank):
                bad += ffp4.script_check(r, snd, parts, FPS[arm], sc, stops, name)
    print("ffk3: %s" % ("%d difference(s)" % bad if bad else "the guest's sequencer is the model's"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
