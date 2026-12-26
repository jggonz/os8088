#!/usr/bin/env python3
"""ffmusic - Floppy Flipper's music and effects: the song compiler, the
sequencer's model and the host preview (docs/plans/floppy-flipper/music/MUSIC.md).

A PORT of Bounce Bonanza's tools/bbmusic.py (branch bounce-bonanza, its SPEC.md
148.20). The song format, the bank format, the packer and the Python copy of
the guest's sequencer (Seq) are Bonanza's, kept byte for byte where nothing
below says otherwise, so a song written for one plays on the other.

    python3 tools/ffmusic.py emit [-o build/ffp]     # EHSND.BIN, EHM<n>.BIN, EHEVM.BIN, ffsndgen.inc
    python3 tools/ffmusic.py --selfcheck             # the packed notes == the source's
    python3 tools/ffmusic.py wav -o DIR [--arm spk|fm] [--song N] [--secs S] [--fps 35]
    python3 tools/ffmusic.py sizes                   # bytes a part
    python3 tools/ffmusic.py check [--fps 35]        # the music analysed, no ears:
                                                     # scale, ranges, the fold, the cap

THE CLOCK is Bonanza's SUB-TICK, 54.6 Hz (21,845 PIT counts, three to a system
tick), so its tempos, drum macros and effects carry over. Flipper's FRAME is
two refreshes (35, 30 or 25 a second, FLIPPER-SPEC 8.1): apps/flipper/ffsnd.inc
adds each frame's PIT counts to an accumulator, steps one sub-tick for every
21,845 in it and then sends the arm's output ONCE. `--fps` renders exactly
that (the frame's period is the card's two refreshes in PIT counts; 70 is
fs_frame called at EVERY refresh of the VGA instead); without it the output
is sent every sub-tick, which is Bonanza's model and the ideal.

WHAT IS NEW HERE, each backward compatible (a Bonanza song or bank packs to
the bytes bbmusic.py gives it):
  * `spkonly` after an instrument's `macro`: the macro moves the pitch on the
    SPEAKER only; the AdLib holds the note (its chord voices carry the
    harmony there, and a moving pitch is a register batch every frame). Bit 5
    of the record's byte 14 (Bonanza's is always 0).
  * `scale` in a song: its pitch classes, for `check` alone. Not packed.
  * an EFFECT is triggered by its number (ffsndgen.inc's FSX_<NAME>), with an
    optional priority. It may have a version of its own for the SPEAKER
    (`sfxspk NAME : segments`, or `: none`): Bonanza's event map (material x
    event) is not built, and where it was the part carries the ARM MAP - two
    bytes an effect, the record the AdLib plays and the one the speaker
    plays. The part's version byte is 2. An effect's instrument may be past
    the bank's 32nd (a song's may not).
  * sfx.map (apps/flipper/music/) says which of the physics model's events
    plays which effect at which priority; `emit` packs it (EHEVM.BIN, and
    FS_EVMAP in ffsndgen.inc) and the selfcheck holds it to the model's EV_*
    numbers and to the bank.
  * the model follows ffsnd.inc's song SWITCHES: Seq.cut, Seq.back and
    Seq.sting are fs_cut, fs_back and fs_sting, and `play` takes a script of
    calls. A song with no intro of its own (a mode's cut-in, a sting) is
    checked as it is played - cut in from the main song, its patches already
    on the chip. `dissonant` in a song says its minor ninths are meant.
  * Chip models the guest's AdLib arm REGISTER FOR REGISTER, the cap of
    FMCAP a frame and a patch written across frames included (bbmusic.py's
    flushed everything at once), so a note the cap delays or drops is found
    on the host.

The FM render uses pyopl (DOSBox's OPL2 core, `pip install pyopl`) when it is
installed - the same chip MartyPC's AdLib is not, so treat it as a second
opinion - and otherwise tools/rrsong.py's small two-operator approximation,
which is for the notes and the shape only. The speaker render is the PIT's
square wave at the PIT's own divisors: exact but for the cone. numpy is
wanted for any render or `check`; packing and the selfcheck are standard
library only, and nothing here is run by `make`.
"""
import argparse
import math
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSDIR = os.path.join(ROOT, "apps", "flipper", "music")
BANK = os.path.join(MUSDIR, "bank.bmb")
# THE MANIFEST: song S is SONGS[S]; every user of a number asks this list by name. (The three candidates
# for the table's music that were not chosen are in docs/plans/floppy-flipper/music/unused/, and `--only`
# plays them from there.)
SONGS = ["eh3.bmu",                                       # the table's: Gravity Well
         # the modes' cut-ins, in the modes' order, then the Singularity's
         "mdilate.bmu", "mgravity.bmu", "mlights.bmu", "mhawking.bmu", "mspag.bmu", "msingul.bmu",
         # the stings (one-shots: fs_sting plays one to its end and the music resumes)
         "sstart.bmu", "send.bmu", "sjackpot.bmu", "slock.bmu", "sdrain.bmu", "sover.bmu",
         "attract.bmu"]
SFXMAP = os.path.join(MUSDIR, "sfx.map")
FSC_BAR, FSC_HOLD, FSC_TOP = 1, 2, 4    # fs_cut's and fs_back's flags (ffsnd.inc)

PIT_HZ = 1193182
SUB = 21845
TICK_HZ = PIT_HZ / SUB                  # 54.62 sub-ticks a second
RATE = 44100
MAXT = 8                                # FS_MAXT: sub-ticks a frame steps, at most
# a FRAME in PIT counts: two refreshes of the card (ffvga.asm, ffcga.asm,
# ffherc.asm's FFK_REFP: 17,025, 19,908 and 23,465)
FPS_PERIOD = {35: 2 * 17025, 30: 2 * 19908, 25: 2 * 23465,
              70: 17025}        # ...and 70: fs_frame called at EVERY refresh of the VGA

CH_LEAD, CH_BASS, CH_CHORD, CH_DRUM = range(4)
KINDS = {"lead": CH_LEAD, "bass": CH_BASS, "chord": CH_CHORD, "drum": CH_DRUM}
KNAME = {v: k for k, v in KINDS.items()}
# a channel's FM voices: lead 0, bass 1, chord 2 - 4, drums 5; effects 6, 7
CH_VOICES = {CH_LEAD: [0], CH_BASS: [1], CH_CHORD: [2, 3, 4], CH_DRUM: [5]}
NVOICE = 6
# THE ADLIB'S CHANNELS: voices 0 - 4 on channels 0 - 4, the drum voice on 5 -
# or on 6 for an instrument marked `alt` (the noise family), so a hit never
# re-patches - and the effect on 7. Channel 8 is the OS's tone voice.
FX_CH = 7

EV_REST, EV_INST, EV_SHAPE, EV_VOL, EV_SLUR, EV_END = 0x00, 0x80, 0xA0, 0xC0, 0xD0, 0xFF
NOTE_PC = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
PC_NAME = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Bonanza's event map is material x event. Flipper triggers an effect by its
# number; the part's map is instead the ARM's: two bytes an effect, the record
# the AdLib plays and the one the speaker plays (an effect may have a version
# of its own for the speaker: `sfxspk`).
EVENTS = []
MATS = []
SONG_FLAG_SPKBASS = 1
SONG_FLAG_SPKRING = 2
BZI_RING = 0x10                         # an instrument's +14 bit 4: its macro loops
BZI_SPKMAC = 0x20                       # ...bit 5 (NEW): the macro is the speaker's alone

OPL_SLOT = [0, 1, 2, 8, 9, 10, 16, 17, 18]
OPL_OPREG = [0x20, 0x40, 0x60, 0x80, 0xE0]
FMCAP = 8                                # FS_FMCAP: registers a frame
class ScoreError(Exception):
    pass


# ---------------------------------------------------------------------------
# THE PITCH TABLES (Bonanza's contract, section 148.20.3): a word a note, 0 - 127
# ---------------------------------------------------------------------------

# ONE OCTAVE EACH, shifted per octave on the guest (bzs_hzn, bzs_opn): the
# speaker's Hz for C7..B7 and the OPL2's F-numbers for C4..B4 (block 4).
HTOP = [int(440.0 * 2.0 ** ((96 + k - 69) / 12.0) + 0.5) for k in range(12)]
FTOP = [int(440.0 * 2.0 ** ((60 + k - 69) / 12.0) * 65536 / 49716.0 + 0.5)
        for k in range(12)]


def hz_n(n):
    """note n's Hz - bzs_hzn's arithmetic"""
    o, k = divmod(n, 12)
    if o < 8:
        h = ((HTOP[k] >> (7 - o)) + 1) >> 1     # rounded
    else:
        h = HTOP[k] << (o - 8)
    return max(19, min(20000, h))


def opl_n(n):
    """note n's block << 10 | F-number - bzs_opn's arithmetic"""
    o, k = divmod(n, 12)
    f, b = FTOP[k], o - 1
    if b < 0:
        f >>= -b
        b = 0
    elif b > 7:
        f = min(1023, f << (b - 7))
        b = 7
    return (b << 10) | f


def hz_table():
    return [hz_n(n) for n in range(128)]


def opl_table():
    return [opl_n(n) for n in range(128)]


HZT = hz_table()
OPLT = opl_table()


def clamp_pitch(p):
    return max(12 * 256, min(127 * 256 - 1, p))


def pitch_hz(p):
    """the speaker's Hz for a pitch word - bzs_hz's arithmetic, to the bit:
       interpolated in the top octave's table, then shifted to the octave"""
    n, fr = p >> 8, p & 255
    o, k = divmod(n, 12)
    h = HTOP[k]
    if fr:
        h1 = HTOP[k + 1] if k < 11 else HTOP[0] * 2
        h += ((h1 - h) * fr) >> 8
    if o < 8:
        h = ((h >> (7 - o)) + 1) >> 1           # rounded
    else:
        h <<= o - 8
    return max(19, min(20000, h))


def pitch_opl(p):
    """(A0h, B0h without the key) for a pitch word - bzs_fnum's arithmetic:
       interpolated in C4..B4's F-numbers, the block the octave less one"""
    n, fr = p >> 8, p & 255
    o, k = divmod(n, 12)
    f = FTOP[k]
    if fr:
        f1 = FTOP[k + 1] if k < 11 else FTOP[0] * 2
        f += ((f1 - f) * fr) >> 8
    b = o - 1
    if b < 0:
        f >>= 1
        b = 0
    elif b > 7:
        f = min(1023, f << (b - 7))
        b = 7
    return f & 0xFF, (b << 2) | (f >> 8)


# ---------------------------------------------------------------------------
# THE BANK
# ---------------------------------------------------------------------------

class Inst:
    def __init__(self, name):
        self.name = name
        self.fm = [0x21, 0x28, 0xF0, 0x07, 0x00, 0x21, 0x00, 0xF0, 0x07, 0x01, 0x00]
        self.macro = None               # (loop, [semitones])
        self.vdelay, self.vdepth = 0, 0
        self.spk = 0                     # a drum's speaker blip, sub-ticks
        self.alt = 0                     # the AdLib's second drum channel (6)
        self.spkonly = 0                 # NEW: the macro is the speaker's alone


class Sfx:
    def __init__(self, name):
        self.name = name
        self.inst = None
        self.prio = 1
        self.sens = 255
        self.segs = []                   # (ticks, note|0x80 legato|0, slide, vol, decay, jitter)
        self.spk = None                  # NEW: the speaker's own segments (`sfxspk`), or None


class Bank:
    def __init__(self):
        self.insts = {}                  # name -> Inst, in order
        self.drums = {}                  # letter -> (inst, note)
        self.sfx = {}                    # name -> Sfx, in order
        self.emap = {}                   # (mat, event) -> sfx name


def strip_comment(line):
    """`;` starts a comment - EXCEPT as an effect's SEGMENT separator, which is
       a `;` after content and followed by nothing (a continued line) or by
       `t=`.  (Before wave 8R every `;` was a comment, so a multi-segment effect
       kept ONE segment: the last of a continued line, the first of a one-line
       one.)"""
    i = line.find(";")
    while i >= 0:
        rest = line[i + 1:].strip()
        if line[:i].strip() and (rest == "" or rest.startswith("t=")):
            i = line.find(";", i + 1)
            continue
        return line[:i]
    return line


def logical_lines(path):
    """Join an indented continuation onto the line above it."""
    out = []
    for n, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = strip_comment(raw)
        if not line.strip():
            continue
        if raw[0] in " \t" and out:
            out[-1] = (out[-1][0], out[-1][1] + " " + line.strip())
        else:
            out.append((n, line.strip()))
    return out


def parse_abs_note(s, where):
    """`c4`, `f+3`, `b-2` -> a note number (C4 = 60)"""
    m = re.match(r"^([a-gA-G])([+#-]?)(-?\d)$", s)
    if not m:
        raise ScoreError("%s: %r is not a note like c4 or f+3" % (where, s))
    return (12 * (int(m.group(3)) + 1) + NOTE_PC[m.group(1).lower()]
            + {"": 0, "+": 1, "#": 1, "-": -1}[m.group(2)])


def hexbytes(toks, n, where):
    try:
        v = [int(t, 16) for t in toks]
    except ValueError:
        raise ScoreError("%s: want hex bytes" % where)
    if len(v) != n or any(not 0 <= x <= 255 for x in v):
        raise ScoreError("%s: want %d hex bytes" % (where, n))
    return v


def parse_segs(segs, where):
    """an effect's segments -> [(ticks, note|0x80 legato|0, slide, vol, decay, jitter)]"""
    out = []
    for seg in segs.split(";"):
        if not seg.strip():
            continue
        d = {"t": 1, "n": None, "s": 0, "v": 15, "d": 0, "j": 0, "leg": 0}
        for kv in seg.split():
            if kv == "legato":
                d["leg"] = 1
                continue
            kk, _, vv = kv.partition("=")
            if kk == "n":
                d["n"] = 0 if vv == "r" else parse_abs_note(vv, where)
            elif kk in d:
                d[kk] = int(vv)
            else:
                raise ScoreError("%s: a segment is t= n= s= v= d= j= [legato]" % where)
        if d["n"] is None:
            raise ScoreError("%s: a segment wants its n=" % where)
        if not (1 <= d["t"] <= 255 and -128 <= d["s"] <= 127 and 0 <= d["v"] <= 15
                and 0 <= d["d"] <= 255 and d["j"] in (0, 1, 3, 7, 15, 31, 63, 127)):
            raise ScoreError("%s: t 1..255, s -128..127, v 0..15, d 0..255, "
                             "j a mask (0,1,3,..127)" % where)
        note = d["n"] | (0x80 if d["leg"] and d["n"] else 0)
        out.append((d["t"], note, d["s"] & 0xFF, d["v"], d["d"], d["j"]))
    if not out:
        raise ScoreError("%s: an effect wants a segment" % where)
    return out


def parse_bank(path=BANK):
    b = Bank()
    base = os.path.basename(path)
    cur = None
    for n, line in logical_lines(path):
        where = "%s:%d" % (base, n)
        t = line.split()
        k = t[0]
        if k == "inst":
            if t[1] in b.insts:
                raise ScoreError("%s: instrument %s twice" % (where, t[1]))
            cur = b.insts[t[1]] = Inst(t[1])
            rest = t[2:]
            while rest:
                w = rest.pop(0)
                if w == "fm":
                    toks = [x for x in rest[:13] if x != "/"]
                    cur.fm = hexbytes(toks[:11], 11, where)
                    used = 0
                    cnt = 0
                    for x in rest:
                        used += 1
                        if x != "/":
                            cnt += 1
                        if cnt == 11:
                            break
                    rest = rest[used:]
                elif w == "macro":
                    loop, vals = None, []
                    while rest and re.match(r"^(-?\d+|\|)$", rest[0]):
                        x = rest.pop(0)
                        if x == "|":
                            loop = len(vals)
                        else:
                            vals.append(int(x))
                    if not 1 <= len(vals) <= 32 or any(not -64 <= v <= 63 for v in vals):
                        raise ScoreError("%s: a macro is 1..32 semitones, -64..63" % where)
                    cur.macro = (len(vals) if loop is None else loop, vals)
                elif w == "vib":
                    cur.vdelay, cur.vdepth = int(rest.pop(0)), int(rest.pop(0))
                    if not 0 <= cur.vdelay <= 255 or not 0 <= cur.vdepth <= 15:
                        raise ScoreError("%s: vib DELAY(0..255) DEPTH(0..15)" % where)
                elif w == "spk":
                    cur.spk = int(rest.pop(0))
                    if not 0 <= cur.spk <= 127:
                        raise ScoreError("%s: spk 0..127" % where)
                elif w == "alt":
                    cur.alt = 1
                elif w == "spkonly":
                    cur.spkonly = 1
                else:
                    raise ScoreError("%s: what is %s?" % (where, w))
        elif k == "drum":
            if len(t) != 4 or t[2] not in b.insts or len(t[1]) != 1:
                raise ScoreError("%s: drum LETTER INSTRUMENT NOTE" % where)
            b.drums[t[1]] = (t[2], parse_abs_note(t[3], where))
        elif k == "sfx":
            s = Sfx(t[1])
            if t[1] in b.sfx:
                raise ScoreError("%s: effect %s twice" % (where, t[1]))
            head, _, segs = line.partition(":")
            ht = head.split()[2:]
            while ht:
                w = ht.pop(0)
                if w == "inst":
                    s.inst = ht.pop(0)
                    if s.inst not in b.insts:
                        raise ScoreError("%s: no instrument %s" % (where, s.inst))
                elif w == "prio":
                    s.prio = int(ht.pop(0))
                elif w == "sens":
                    s.sens = int(ht.pop(0))
                else:
                    raise ScoreError("%s: sfx NAME inst I prio P sens S : segments" % where)
            if s.inst is None:
                raise ScoreError("%s: an effect wants its inst" % where)
            s.segs = parse_segs(segs, where)
            b.sfx[t[1]] = s
        elif k == "sfxspk":                 # NEW: `sfxspk NAME : segments` - the
            if len(t) < 2 or t[1] not in b.sfx:     # speaker's own version of effect NAME
                raise ScoreError("%s: sfxspk NAME : segments, after NAME's sfx" % where)
            if b.sfx[t[1]].spk is not None:
                raise ScoreError("%s: effect %s has its speaker version twice" % (where, t[1]))
            body = line.partition(":")[2]
            b.sfx[t[1]].spk = [] if body.strip() == "none" else parse_segs(body, where)
        elif k == "event":
            if t[1] not in EVENTS:
                raise ScoreError("%s: Flipper has no event map: an effect is triggered "
                                 "by its number (FSX_<NAME>)" % where)
            for kv in t[2:]:
                kk, _, vv = kv.partition("=")
                if vv not in b.sfx:
                    raise ScoreError("%s: no effect %s" % (where, vv))
                mats = MATS if kk == "all" else [kk]
                for m in mats:
                    if m not in MATS:
                        raise ScoreError("%s: a material is rubber, steel, glass or all" % where)
                    b.emap[(m, t[1])] = vv
        else:
            raise ScoreError("%s: what is %s?" % (where, k))
    # a SONG names an instrument in five bits; an effect in a byte. So the
    # songs' instruments come first, and the effects' own may follow past 32
    if len(b.insts) > 255:
        raise ScoreError("more than 255 instruments")
    if len(b.sfx) + sum(1 for x in b.sfx.values() if x.spk) > 254:
        raise ScoreError("more than 254 effect records")
    return b


# ---------------------------------------------------------------------------
# THE SONGS
# ---------------------------------------------------------------------------

class Ev:
    def __init__(self, row, rows, notes, inst, q, vol, slur=False):
        self.row, self.rows, self.notes, self.inst = row, rows, notes, inst
        self.q, self.vol, self.slur = q, vol, slur


class Song:
    def __init__(self, path):
        self.path = path
        self.id = None
        self.name = None
        self.groove = [6]
        self.unit = 16
        self.rows = 16
        self.measure = 0
        self.voice = {}
        self.phrases = {}
        self.order = []
        self.loop = 0
        self.flags = 0
        self.scale = None               # NEW: pitch classes, for `check`
        self.dissonant = False          # NEW: its minor ninths are meant (`check`)


TOKEN = re.compile(r"\s*(?:"
                   r"(?P<inst>@[A-Za-z_][\w]*)"
                   r"|(?P<oct>o\d)"
                   r"|(?P<up>>)|(?P<dn><)"
                   r"|(?P<len>l\d+\.*)"
                   r"|(?P<q>q\d+)"
                   r"|(?P<vol>v\d+)"
                   r"|(?P<bar>\|)"
                   r"|(?P<amp>&)"
                   r"|(?P<ext>\^(?:\d+\.*|:\d+))"
                   r"|(?P<chord>\[[^\]]*\](?:\d+\.*|:\d+)?)"
                   r"|(?P<note>[a-zA-Z][+#-]?(?:\d+\.*|:\d+)?)"
                   r")")


def length_rows(spec, default, unit, where):
    """`8`, `4.`, `:3` -> rows; '' -> the default."""
    if not spec:
        return default
    if spec.startswith(":"):
        return int(spec[1:])
    m = re.match(r"^(\d+)(\.*)$", spec)
    n, dots = int(m.group(1)), len(m.group(2))
    if n == 0 or unit % n:
        raise ScoreError("%s: a 1/%d is not a whole number of rows at unit %d"
                         % (where, n, unit))
    r = unit // n
    add, part = r, r
    for _ in range(dots):
        if part % 2:
            raise ScoreError("%s: 1/%d%s is not a whole number of rows"
                             % (where, n, "." * dots))
        part //= 2
        add += part
    return add


def parse_phrase(body, kind, song, bank, where):
    octave, q, vol = 4, (0 if kind == CH_DRUM else 1), 12
    dlen = length_rows("8", 1, song.unit, where) if song.unit >= 8 else 1
    inst = song.voice.get(kind)
    evs, row, pos = [], 0, 0
    pending_amp = False
    while pos < len(body):
        m = TOKEN.match(body, pos)
        if not m or m.end() == pos:
            if body[pos:].strip() == "":
                break
            raise ScoreError("%s: cannot read '%s'" % (where, body[pos:pos + 12].strip()))
        pos = m.end()
        g = m.lastgroup
        v = m.group(g)
        if g == "inst":
            if v[1:] not in bank.insts:
                raise ScoreError("%s: no instrument %s" % (where, v))
            inst = v[1:]
        elif g == "oct":
            octave = int(v[1:])
        elif g == "up":
            octave += 1
        elif g == "dn":
            octave -= 1
        elif g == "len":
            dlen = length_rows(v[1:], dlen, song.unit, where)
        elif g == "q":
            q = int(v[1:])
        elif g == "vol":
            vol = int(v[1:])
            if not 0 <= vol <= 15:
                raise ScoreError("%s: a volume is v0..v15" % where)
        elif g == "bar":
            if song.measure and row % song.measure:
                raise ScoreError("%s: a bar line at row %d, not a multiple of %d"
                                 % (where, row, song.measure))
        elif g == "amp":
            pending_amp = True
        elif g == "ext":
            if not evs:
                raise ScoreError("%s: ^ with nothing to extend" % where)
            add = length_rows(v[1:], dlen, song.unit, where)
            evs[-1].rows += add
            row += add
        elif g in ("note", "chord"):
            if g == "chord":
                if kind != CH_CHORD:
                    raise ScoreError("%s: [chords] are for the chord channel" % where)
                inner, spec = re.match(r"^\[([^\]]*)\](.*)$", v).groups()
                notes, o2 = [], octave
                for tok in re.findall(r"[<>]|[a-g][+#-]?", inner.lower()):
                    if tok == ">":
                        o2 += 1
                    elif tok == "<":
                        o2 -= 1
                    else:
                        notes.append(12 * (o2 + 1) + NOTE_PC[tok[0]]
                                     + {"": 0, "+": 1, "#": 1, "-": -1}[tok[1:]])
                if not 1 <= len(notes) <= 3 or notes != sorted(notes) \
                        or len(set(notes)) != len(notes):
                    raise ScoreError("%s: a chord is 1..3 notes, lowest first: %s"
                                     % (where, v))
                ev_inst = inst
            else:
                mm = re.match(r"^([a-zA-Z])([+#-]?)(.*)$", v)
                letter, acc, spec = mm.group(1), mm.group(2), mm.group(3)
                if letter in "rR" and not (kind == CH_DRUM and letter in bank.drums):
                    notes, ev_inst = [], inst
                elif kind == CH_DRUM:
                    if letter not in bank.drums:
                        raise ScoreError("%s: no drum %s in the bank" % (where, letter))
                    ev_inst, dn = bank.drums[letter]
                    notes = [dn]
                else:
                    if letter.lower() not in NOTE_PC:
                        raise ScoreError("%s: %s is not a note" % (where, v))
                    notes = [12 * (octave + 1) + NOTE_PC[letter.lower()]
                             + {"": 0, "+": 1, "#": 1, "-": -1}[acc]]
                    ev_inst = inst
            rows = length_rows(spec, dlen, song.unit, where)
            if notes and ev_inst is None:
                raise ScoreError("%s: a note before any instrument (voice or @)" % where)
            for n in notes:
                if not 24 <= n <= 115:
                    raise ScoreError("%s: note %d is outside C1..G8" % (where, n))
            if pending_amp and evs and evs[-1].notes and notes == evs[-1].notes:
                evs[-1].rows += rows            # c4&c8: a TIE, one longer note
            else:
                evs.append(Ev(row, rows, notes, ev_inst, q, vol,
                              slur=pending_amp and bool(notes) and bool(evs)
                              and bool(evs[-1].notes)))
            pending_amp = False
            row += rows
    if row != song.rows:
        raise ScoreError("%s: %d rows, and the song's patterns are %d"
                         % (where, row, song.rows))
    return evs


def parse_song(path, bank):
    s = Song(path)
    base = os.path.basename(path)
    for n, line in logical_lines(path):
        where = "%s:%d" % (base, n)
        t = line.split()
        k = t[0]
        if k == "song":
            s.id = t[1]
            m = re.search(r'"([^"]*)"', line)
            if not m:
                raise ScoreError('%s: song wants a "name"' % where)
            s.name = m.group(1)
        elif k == "groove":
            s.groove = [int(x) for x in t[1:]]
        elif k == "unit":
            s.unit = int(t[1])
        elif k == "rows":
            s.rows = int(t[1])
        elif k == "measure":
            s.measure = int(t[1])
        elif k == "spkbass":
            s.flags |= SONG_FLAG_SPKBASS
        elif k == "spkring":
            s.flags |= SONG_FLAG_SPKRING
        elif k == "dissonant":            # NEW, not packed: `check` counts its
            s.dissonant = True            # minor ninths and does not report them
        elif k == "scale":                # NEW, not packed: `scale d e f g a b- c`
            s.scale = set()
            for x in t[1:]:
                m = re.match(r"^([a-g])([+#-]?)$", x)
                if not m:
                    raise ScoreError("%s: scale wants note names (c d e- f+ ...)" % where)
                s.scale.add((NOTE_PC[m.group(1)] + {"": 0, "+": 1, "#": 1, "-": -1}[m.group(2)]) % 12)
        elif k == "voice":
            if t[1] not in KINDS or t[2] not in bank.insts:
                raise ScoreError("%s: voice <lead|bass|chord|drum> <instrument>" % where)
            s.voice[KINDS[t[1]]] = t[2]
        elif k in KINDS:
            if len(t) < 3 or t[2] != "=":
                raise ScoreError("%s: %s NAME = ..." % (where, k))
            if t[1] in s.phrases:
                raise ScoreError("%s: phrase %s twice" % (where, t[1]))
            body = line.split("=", 1)[1]
            s.phrases[t[1]] = (KINDS[k], parse_phrase(body, KINDS[k], s, bank,
                                                      "%s %s" % (where, t[1])))
        elif k == "order":
            if len(t) != 5:
                raise ScoreError("%s: order LEAD BASS CHORD DRUM (- for silence)" % where)
            for kind, nm in zip((CH_LEAD, CH_BASS, CH_CHORD, CH_DRUM), t[1:]):
                if nm == "-":
                    continue
                if nm not in s.phrases:
                    raise ScoreError("%s: no phrase %s" % (where, nm))
                if s.phrases[nm][0] != kind:
                    raise ScoreError("%s: %s is a %s phrase, not a %s one"
                                     % (where, nm, KNAME[s.phrases[nm][0]], KNAME[kind]))
            s.order.append(tuple(t[1:]))
        elif k == "loop":
            s.loop = int(t[1])
        else:
            raise ScoreError("%s: what is %s?" % (where, k))
    if not s.id or not s.order:
        raise ScoreError("%s: a song wants `song` and at least one `order`" % base)
    if not 1 <= len(s.groove) <= 4 or any(not 1 <= g <= 15 for g in s.groove):
        raise ScoreError("%s: a groove is 1..4 sub-tick counts of 1..15" % base)
    if s.rows % len(s.groove) or not 1 <= s.rows <= 255:
        raise ScoreError("%s: rows must be 1..255 and a multiple of the groove" % base)
    if not 0 <= s.loop < len(s.order) or len(s.order) > 255:
        raise ScoreError("%s: loop %d is outside the order" % (base, s.loop))
    return s


# ---------------------------------------------------------------------------
# PACKING
# ---------------------------------------------------------------------------

def row_ticks(groove, rows):
    """tick offset of every row boundary 0..rows, from a pattern's start"""
    t, out = 0, [0]
    for r in range(rows):
        t += groove[r % len(groove)]
        out.append(t)
    return out


def pack_phrase(kind, evs, song, iidx, shapes):
    rt = row_ticks(song.groove, song.rows)
    out = bytearray()
    cur_inst, cur_shape, cur_vol = song.voice.get(kind), 0, 12
    for i, e in enumerate(evs):
        nxt = evs[i + 1] if i + 1 < len(evs) else None
        ticks = rt[e.row + e.rows] - rt[e.row]
        if not e.notes:
            out += bytes([EV_REST, e.rows])
            continue
        if e.inst != cur_inst:
            if iidx[e.inst] > 31:
                raise ScoreError("%s: instrument %s is number %d in the bank; a song's must be "
                                 "among the first 32" % (song.id, e.inst, iidx[e.inst]))
            out.append(EV_INST | iidx[e.inst])
            cur_inst = e.inst
        if kind == CH_CHORD:
            sh = tuple(n - e.notes[0] for n in e.notes[1:]) + (0,) * (3 - len(e.notes))
            if sh not in shapes:
                shapes.append(sh)
            if len(shapes) > 32:
                raise ScoreError("%s: more than 32 chord shapes" % song.id)
            si = shapes.index(sh)
            if si != cur_shape:
                out.append(EV_SHAPE | si)
                cur_shape = si
        if e.vol != cur_vol:
            out.append(EV_VOL | e.vol)
            cur_vol = e.vol
        if e.slur:
            out.append(EV_SLUR)
        if nxt is not None and nxt.slur:
            gate = ticks + 1                    # held into the note it slurs to
        else:
            gate = max(1, ticks - e.q)
        if gate > 255:
            raise ScoreError("%s: a note of %d sub-ticks; a gate is a byte" % (song.id, gate))
        if e.rows > 255:
            raise ScoreError("%s: an event of %d rows" % (song.id, e.rows))
        out += bytes([e.notes[0], e.rows, gate])
    out.append(EV_END)
    return bytes(out)


def build_song(s, bank):
    """-> the song part's bytes (Bonanza's contract, section 148.20.3)"""
    names = list(bank.insts)
    iidx = {n: i for i, n in enumerate(names)}
    shapes = [(0, 0)]                   # shape 0: a single note
    pidx, blobs = {}, []
    for nm, (kind, evs) in s.phrases.items():
        used = any(row[kind] == nm for row in s.order)
        if not used:
            continue
        pidx[nm] = len(blobs)
        blobs.append(pack_phrase(kind, evs, s, iidx, shapes))
    if len(blobs) > 254:
        raise ScoreError("%s: more than 254 phrases" % s.id)
    shapes = [sh[:2] for sh in shapes]
    head = 18 + 4
    order = bytearray()
    for row in s.order:
        order += bytes([0xFF if nm == "-" else pidx[nm] for nm in row])
    ooff = head
    poff = ooff + len(order)
    soff = poff + 2 * len(blobs)
    boff = soff + 2 * len(shapes)
    out = bytearray(b"BM")
    out += bytes([1, len(s.groove)])
    g = s.groove + [0] * (4 - len(s.groove))
    out += bytes(g)
    out += bytes([s.rows, len(s.order), s.loop, s.flags])
    out += struct.pack("<HHH", ooff, poff, soff)
    out += bytes([iidx[s.voice[k]] if k in s.voice else 0 for k in range(4)])
    assert len(out) == head
    out += order
    o = boff
    for b in blobs:
        out += struct.pack("<H", o)
        o += len(b)
    for sh in shapes:
        out += bytes([sh[0] & 0xFF, sh[1] & 0xFF])
    for b in blobs:
        out += b
    return bytes(out)


SND_HEAD = 16


def build_snd(bank):
    """-> the sound part's bytes (Bonanza's contract, section 148.20.3)"""
    names = list(bank.insts)
    iidx = {n: i for i, n in enumerate(names)}
    sfxn = list(bank.sfx)
    hzoff = SND_HEAD
    opoff = hzoff + 24
    ioff = opoff + 24
    moff = ioff + 16 * len(names)
    macros = bytearray()
    mpos = {}
    for n in names:
        mac = bank.insts[n].macro
        if mac:
            mpos[n] = len(macros)       # a BYTE: from the macro pool's start
            loop, vals = mac
            macros += bytes([len(vals), loop]) + bytes(v & 0xFF for v in vals)
    if len(macros) > 255:
        raise ScoreError("the macros are %d bytes; an instrument names one by a byte" % len(macros))
    pids = []                           # a PATCH ID: instruments that share
    for n in names:                     # their 11 bytes share it, so changing
        fm = bytes(bank.insts[n].fm)    # between them re-patches nothing
        if fm not in pids:
            pids.append(fm)
    # the effect RECORDS: every effect's own, then the speaker versions; the
    # MAP (where Bonanza's event map was): two bytes an effect, the record the
    # AdLib plays and the record the speaker plays
    recs, amap = [], []
    for n in sfxn:
        recs.append((bank.sfx[n], bank.sfx[n].segs))
    for n in sfxn:
        x = bank.sfx[n]
        if x.spk == []:                 # `none`: the speaker plays nothing for it
            amap.append((sfxn.index(n), 0xFF))
        elif x.spk is not None:
            amap.append((sfxn.index(n), len(recs)))
            recs.append((x, x.spk))
        else:
            amap.append((sfxn.index(n), sfxn.index(n)))
    xoff = moff + len(macros)
    emoff = xoff + 2 * len(recs)
    fxoff = emoff + 2 * len(sfxn)
    out = bytearray(b"BS")
    out += bytes([2, len(names) & 0xFF])
    out += struct.pack("<HHHHHH", hzoff, opoff, ioff, xoff, emoff, moff)
    assert len(out) == SND_HEAD
    out += b"".join(struct.pack("<H", h) for h in HTOP)
    out += b"".join(struct.pack("<H", v) for v in FTOP)
    for n in names:
        i = bank.insts[n]
        out += bytes(i.fm)
        ring = BZI_RING if i.macro and i.macro[0] < len(i.macro[1]) else 0
        out += bytes([mpos.get(n, 0xFF), pids.index(bytes(i.fm)), i.vdelay,
                      i.vdepth | ring | (BZI_SPKMAC if i.spkonly and i.macro else 0),
                      i.spk | (i.alt << 7)])
    out += macros
    fxbytes = bytearray()
    for x, segs in recs:
        out += struct.pack("<H", fxoff + len(fxbytes))
        fxbytes += bytes([iidx[x.inst], x.prio, x.sens])
        for seg in segs:
            fxbytes += bytes(seg)
        fxbytes.append(0)
    for fm, spk in amap:
        out += bytes([fm, spk])
    assert len(out) == fxoff
    out += fxbytes
    return bytes(out)


ONLY = None                             # --only FILE: that song alone (a composer's)


def load_all():
    bank = parse_bank()
    if ONLY:
        return bank, [parse_song(ONLY, bank)]
    songs = [parse_song(os.path.join(MUSDIR, f), bank) for f in SONGS]
    return bank, songs




# ---------------------------------------------------------------------------
# THE SEQUENCER - apps/flipper/ffsnd.inc's, step for step (Bonanza's
# bzsound.inc, whose model this is: bbmusic.py's Seq)
# ---------------------------------------------------------------------------

def u8(p, o):
    return p[o]


def s8(p, o):
    v = p[o]
    return v - 256 if v & 0x80 else v


def u16(p, o):
    return p[o] | (p[o + 1] << 8)


class Voice:
    def __init__(self):
        self.on = 0           # keyed
        self.keyed = 0        # keyed THIS tick (not aged)
        self.retrig = 0       # to strike on the chip
        self.note = 0         # the base note
        self.gate = 0         # sub-ticks left
        self.inst = 0
        self.vol = 12
        self.mpos = 0         # the macro's position
        self.age = 0          # sub-ticks since keyed - or, while off, since
                              # the key went up (saturates at 255)
        self.keys = 0         # notes keyed, a byte: the speaker's re-send
        self.pitch = 0        # the output pitch word, this tick
        self.irec = 0         # its instrument's record (V_IREC), set when keyed
        self.pend = None      # (check's) the frame its last key waits from
        self.nkeys = 0        # (check's) notes keyed, not wrapped


class Fx:
    def __init__(self):
        self.ptr = 0          # the next segment, 0 = idle
        self.left = 0
        self.pitch = 0
        self.slide = 0
        self.vol = 0          # 4.4
        self.decay = 0
        self.jit = 0
        self.trans = 0
        self.boost = 0
        self.prio = 0
        self.inst = 0
        self.retrig = 0
        self.out = 0          # the output pitch, 0 silent
        self.seq = 0          # when it started
        self.segn = 0         # segments begun, a byte: the speaker's re-send
        self.rest = False
        self.svol = 0         # the segment's own volume: the AdLib's level
        self.pend = None


class Seq:
    """One song (or None: no music) and the effect slot, one sub-tick a step.
       `arm` is 'spk' or 'fm'; `mvol` the music's volume, 0 - 15 (fs_vol)."""

    def __init__(self, snd, song, arm="fm", mvol=15):
        self.p, self.s, self.arm = snd, song, arm
        self.v = [Voice() for _ in range(NVOICE)]
        self.fx = [Fx()]            # ONE effect slot on either arm
        self.spk = arm == "spk"     # the speaker keys no chord voice: it never plays one
        self.lfsr = 0xACE1
        self.fxseq = 0
        self.spk_hz = 0          # the speaker's last tone (0 off)
        self.spk_tok = 0         # ...and what sounded it (fs_stok)
        self.spk_pit = 0         # ...and its pitch word (fs_spit)
        self.keylog = None       # the selfcheck's: (tick, voice, note, gate, inst, vol)
        self.t = 0               # fs_nsub: the song's sub-ticks
        self.dirty = 0xFF        # fs_dirty: the voices the chip has not caught up with
        self.acc = 0             # fs_acc: PIT counts not yet stepped
        self.mvol = mvol
        self.frame_no = 0        # (check's)
        self.dropped = []        # (check's) keys the chip never struck
        self.live = False
        self.ord = 0
        # the switching state (fs_cut, fs_back, fs_sting): a STING playing and
        # the song it interrupted (the CONTEXT, and the order row it resumes
        # at), the HELD song (fs_back's), and a cut waiting for the bar
        self.stg = 0
        self.cseg, self.cord = None, 0
        self.hseg, self.hord = None, 0
        self.pend = None         # (song, order row, flags)
        self.paused = False      # fs_paus: fs_pause .. fs_resume
        self.fxmute = 0          # fs_fxmute: a struck effect a pause interrupted
        if song is not None:
            self.restart()

    # --- the song ---------------------------------------------------------
    def restart(self, ord0=0):
        """fs_rstart: the song self.s from order row ord0 (None: no song)"""
        s = self.s
        for vo in self.v:               # (the guest clears a voice's first 12
            ir = vo.irec                # bytes: its instrument's record stays,
            vo.__init__()               # and with it WHICH drum channel a
            vo.irec = ir                # silenced drum voice's key-off goes to)
        self.dirty |= 0x3F
        self.live = False
        if s is None:
            return
        self.live = True
        self.t = 0
        self.glen = u8(s, 3)
        self.groove = list(s[4:8])
        self.rows = u8(s, 8)
        self.olen, self.loop, self.flags = u8(s, 9), u8(s, 10), u8(s, 11)
        self.ooff, self.poff, self.soff = u16(s, 12), u16(s, 14), u16(s, 16)
        self.ord = ord0 if ord0 < self.olen else 0
        self.row = 0                  # rows begun in this pattern
        self.gi = 0
        self.rtick = 0
        self.cptr = [0] * 4           # 0 = the channel is silent this pattern
        self.cwait = [0] * 4
        self.cinst = [u8(s, 18 + c) for c in range(4)]
        self.cvol = [12] * 4
        self.cshape = [0] * 4
        self.cslur = [0] * 4
        self.started = False

    def song(self, sp):
        """fs_song: this song at once, from its top (None: fs_stop).  Ends a
           sting and forgets a cut that was waiting; the held song is kept"""
        self.s, self.stg, self.pend = sp, 0, None
        self.restart()

    def next_ord(self):
        """the order row the playing song would play next (0 with none)"""
        if not self.live:
            return 0
        n = self.ord + 1
        return self.loop if n >= self.olen else n

    def cut(self, sp, flags=0):
        """fs_cut: to song sp from its top - at the next bar (FSC_BAR: the end
           of the pattern playing) or at once; FSC_HOLD keeps the song being
           left, and the bar it would have played next, for fs_back.  While a
           sting plays the cut is to what follows the sting."""
        if self.stg:
            if flags & FSC_HOLD:
                self.hseg, self.hord = self.cseg, self.cord
            self.cseg, self.cord = sp, 0
            if not flags & FSC_BAR:
                self.stg = 0
                self.s = self.cseg
                self.restart(self.cord)
            return
        if flags & FSC_BAR and self.live:
            self.pend = (sp, 0, flags)
            return
        if flags & FSC_HOLD:
            self.hseg, self.hord = self.s, self.next_ord()
        self.s, self.pend = sp, None
        self.restart()

    def back(self, flags=0):
        """fs_back: to the held song, where it left off (the bar after the one
           it was cut in) or, FSC_TOP, from its top; at the next bar (FSC_BAR)
           or at once"""
        o = 0 if flags & FSC_TOP else self.hord
        if self.stg:
            self.cseg, self.cord = self.hseg, o
            if not flags & FSC_BAR:
                self.stg = 0
                self.s = self.cseg
                self.restart(self.cord)
            return
        if flags & FSC_BAR and self.live:
            self.pend = (self.hseg, o, 0)
            return
        self.s, self.pend = self.hseg, None
        self.restart(o)

    def sting(self, sp):
        """fs_sting: song sp ONCE, at once; at its end the song it interrupted
           resumes at its next bar (or whatever a cut or a back has put in its
           place since).  A sting over a sting replaces it."""
        if not self.stg:
            if self.pend is not None:       # a cut was waiting: it is what follows
                sp2, o2, fl = self.pend
                if fl & FSC_HOLD:
                    self.hseg, self.hord = self.s, self.next_ord()
                self.cseg, self.cord, self.pend = sp2, o2, None
            else:
                self.cseg, self.cord = self.s, self.next_ord()
        self.stg = 1
        self.s = sp
        self.restart()

    def set_vol(self, v):
        """fs_vol: the music's volume, 0 - 15; the voices sounding take it too"""
        self.mvol = max(0, min(15, v))
        self.dirty |= 0x3F

    def stop(self):
        """fs_stop: the music's keys up, the effects go on"""
        self.song(None)

    def load_pattern(self):
        o = self.ooff + 4 * self.ord
        for c in range(4):
            ph = u8(self.s, o + c)
            self.cptr[c] = 0 if ph == 0xFF else u16(self.s, self.poff + 2 * ph)
            self.cwait[c] = 0
            # every pattern starts from the voice's own instrument, v12 and a
            # single note: the state pack_phrase packs every phrase from
            self.cinst[c] = u8(self.s, 18 + c)
            self.cvol[c] = 12
            self.cshape[c] = 0
            self.cslur[c] = 0

    def read(self, c):
        s = self.s
        while True:
            p = self.cptr[c]
            if p == 0:
                self.cwait[c] = 255
                return
            b = s[p]
            if b == EV_END:
                self.cwait[c] = 255
                return
            if b == EV_REST:
                self.cwait[c] = s[p + 1]
                self.cptr[c] = p + 2
                return
            if b < 0x80:
                self.cwait[c] = s[p + 1]
                self.key(c, b, s[p + 2])
                self.cptr[c] = p + 3
                return
            self.cptr[c] = p + 1
            hi = b & 0xE0
            if hi == EV_INST:
                self.cinst[c] = b & 0x1F
            elif hi == EV_SHAPE:
                self.cshape[c] = b & 0x1F
            elif (b & 0xF0) == EV_VOL:
                self.cvol[c] = b & 0x0F
            elif b == EV_SLUR:
                self.cslur[c] = 1

    def key(self, c, note, gate):
        if c == CH_CHORD and self.spk:      # (fs_key: the fold never plays it)
            self.cslur[c] = 0
            return
        notes = [note]
        if c == CH_CHORD:
            sh = self.soff + 2 * self.cshape[c]
            for k in range(2):
                iv = self.s[sh + k]
                notes.append(note + iv if iv else 0)
        slur = self.cslur[c]
        self.cslur[c] = 0
        for vi, n in zip(CH_VOICES[c], notes):
            vo = self.v[vi]
            if n == 0:
                if vo.on:
                    self.dirty |= 1 << vi
                vo.on = 0
                vo.keyed = 0
                continue
            if self.keylog is not None:
                self.keylog.append((self.t - 1, vi, n, gate, self.cinst[c], self.cvol[c]))
            if vo.pend is not None:
                self.dropped.append((self.t - 1, vi, vo.note))
            vo.pend = self.frame_no
            self.dirty |= 1 << vi
            vo.keys = (vo.keys + 1) & 0xFF
            vo.nkeys += 1
            vo.inst = self.cinst[c]
            vo.irec = self.inst_rec(vo.inst)
            vo.vol = self.cvol[c]
            vo.note = n
            vo.gate = gate
            vo.keyed = 1
            if slur and vo.on:
                continue            # legato: re-pitched, not re-keyed
            vo.on = 1
            vo.retrig = 1
            vo.mpos = 0
            vo.age = 0

    def swapped(self, ord0):
        """a song changed on a bar line, inside a sub-tick: that sub-tick is
           the new song's first"""
        self.restart(ord0)
        if self.live:
            self.t = 1
            self.music_tick()

    def inst_rec(self, i):
        return u16(self.p, 8) + 16 * i

    def music_tick(self):
        if not self.started:
            self.started = True
            self.load_pattern()
        if self.rtick == 0:                 # a ROW begins
            if self.row == self.rows:       # ...past the pattern's last: A BAR LINE
                nxt = self.ord + 1
                if nxt >= self.olen:
                    if self.stg:            # the sting is over: what it interrupted
                        self.stg = 0
                        self.s = self.cseg
                        return self.swapped(self.cord)
                    nxt = self.loop
                if self.pend is not None:   # a cut waited for this
                    sp, o, fl = self.pend
                    if fl & FSC_HOLD:
                        self.hseg, self.hord = self.s, nxt
                    self.s, self.pend = sp, None
                    return self.swapped(o)
                self.row = 0
                self.ord = nxt
                self.load_pattern()
            for c in range(4):
                if self.cwait[c] == 0:
                    self.read(c)
                if self.cwait[c] != 255:
                    self.cwait[c] -= 1
            self.rtick = self.groove[self.gi]
            self.gi += 1
            if self.gi == self.glen:
                self.gi = 0
            self.row += 1
        self.rtick -= 1
        for vi, vo in enumerate(self.v):    # every sounding note AGES
            if not vo.on:
                if vo.age < 255:            # (a silent voice counts its
                    vo.age += 1             # silence: the speaker's bass)
                continue
            if vo.keyed:
                vo.keyed = 0
            else:
                vo.gate -= 1
                if vo.gate == 0:
                    vo.on = 0
                    vo.age = 0
                    self.dirty |= 1 << vi
                    continue
            r = vo.irec
            p = vo.note << 8
            mac = self.p[r + 11]
            if mac != 0xFF and not (self.p[r + 14] & BZI_SPKMAC and not self.spk):
                mac += u16(self.p, 14)
                ln, lp = self.p[mac], self.p[mac + 1]
                p += s8(self.p, mac + 2 + vo.mpos) << 8
                vo.mpos += 1
                if vo.mpos == ln:
                    vo.mpos = lp if lp < ln else ln - 1
            if vo.age < 255:
                vo.age += 1
            p = clamp_pitch(p)
            if p != vo.pitch:
                self.dirty |= 1 << vi
            vo.pitch = p

    # --- the effects ------------------------------------------------------
    def rand(self):
        lsb = self.lfsr & 1
        self.lfsr >>= 1
        if lsb:
            self.lfsr ^= 0xB400
        return self.lfsr & 0xFF

    def trigger(self, n, strength=0, prio=0):
        """fs_sfx: effect N into the slot, at its own priority or `prio`: it
           plays when the slot is idle or holds nothing ABOVE it"""
        n = self.p[u16(self.p, 12) + 2 * n + (1 if self.spk else 0)]   # the arm's record
        if self.paused or n == 0xFF:        # (paused: dropped; or none on this arm)
            return False
        rec = u16(self.p, u16(self.p, 10) + 2 * n)
        p0, sens = self.p[rec + 1], self.p[rec + 2]
        if prio:
            p0 = prio
        f = self.fx[0]
        if f.ptr and f.prio > p0:
            return False
        tr = 0 if sens >= 16 else min(7, strength >> sens)
        self.fxseq = (self.fxseq + 1) & 0xFFFF
        self.fxmute = 0
        f.ptr, f.left = rec + 3, 0
        f.prio, f.inst, f.trans, f.boost = p0, self.p[rec], tr, tr >> 1
        f.seq = self.fxseq
        f.out = 0
        return True

    def fx_tick(self):
        for f in self.fx:
            if f.ptr == 0:
                continue
            self.dirty |= 0x40
            if f.left == 0:
                p = self.p
                t = p[f.ptr]
                if t == 0:
                    f.ptr = 0
                    f.out = 0
                    continue
                note = p[f.ptr + 1]
                f.left = t
                if note & 0x7F:
                    f.pitch = ((note & 0x7F) + f.trans) << 8
                    if not note & 0x80:
                        f.retrig = 1
                f.slide = s8(p, f.ptr + 2) * 16
                f.svol = min(15, p[f.ptr + 3] + f.boost)
                f.vol = f.svol << 4
                f.decay = p[f.ptr + 4]
                f.jit = p[f.ptr + 5]
                f.rest = (note & 0x7F) == 0
                f.segn = (f.segn + 1) & 0xFF
                f.ptr += 6
            if f.rest or f.vol < 16:
                f.out = 0
            else:
                p = f.pitch
                if f.jit:
                    p += ((self.rand() & f.jit) - (f.jit >> 1)) * 16
                f.out = clamp_pitch(p)
            f.pitch = clamp_pitch(f.pitch + f.slide)
            f.vol = max(0, f.vol - f.decay)
            f.left -= 1

    # --- one sub-tick, a frame, and what the arms make of it ----------------
    def step(self):
        if self.live:
            self.t += 1
            self.music_tick()
        self.fx_tick()

    def frame(self, pit):
        """fs_frame's clock: `pit` PIT counts have passed; the sub-ticks in
           them are stepped (at most MAXT, the rest of a stall dropped).
           -> the sub-ticks stepped.  The arm's output is the caller's."""
        if self.paused:                 # (nothing, and the time is not kept)
            return 0
        self.frame_no += 1
        a, n = self.acc + pit, 0
        while a >= SUB:
            a -= SUB
            n += 1
            if n == MAXT:
                a = 0
                break
        self.acc = a
        for _ in range(n):
            self.step()
        return n

    def spk_choice(self):
        """(pitch, sub-ticks it lasts, token) the speaker sounds, or pitch 0.
           The TOKEN names the source and its note: a new note at the same
           pitch is sent again, or the first one's duration would end it."""
        f = self.fx[0]
        if f.ptr:
            return (f.out, f.left + 1, 0x100 | f.segn) if f.out else (0, 0, 0)
        if not self.live:
            return (0, 0, 0)
        d = self.v[5]
        if d.on:
            spk = self.p[d.irec + 15] & 0x7F
            lead = self.v[0]
            # `spkring`: a drum keyed AFTER an arpeggiated lead note began is
            # the chip's alone - its blip would break the ring (a lead whose
            # macro LOOPS: the record's BZI_RING)
            if spk and d.age <= spk and not (
                    self.flags & SONG_FLAG_SPKRING and lead.on and d.age < lead.age
                    and self.p[lead.irec + 14] & BZI_RING):
                return d.pitch, spk - d.age + 1, 0x200 | d.keys
        lead = self.v[0]
        if lead.on:
            return lead.pitch, lead.gate, 0x300 | lead.keys
        # the BASS, where the song says so and the lead has been silent for
        # more than an articulation gap (its age counts the silence)
        b = self.v[1]
        if self.flags & SONG_FLAG_SPKBASS and b.on and lead.age >= 2:
            return b.pitch, b.gate, 0x400 | b.keys
        return (0, 0, 0)

    def spk_out(self):
        """the tone fs_spk would send now: None (nothing sent), or (Hz,
           duration in system ticks), Hz 0 = off"""
        p, left, tok = self.spk_choice()
        if p == self.spk_pit and (p == 0 or tok == self.spk_tok):
            return None
        self.spk_pit, self.spk_tok = p, tok
        self.spk_hz = hz = pitch_hz(p) if p else 0
        return (hz, (left + 2) // 3 + 1 if hz else 0)


class Shadow:
    """what the guest believes an OPL channel holds (the H_* fields)"""

    def __init__(self):
        self.pitch = 0xFFFF
        self.tl = 0xFF
        self.a0 = 0xFF
        self.b0 = 0
        self.inst = 0xFF            # the patch ID the channel holds
        self.ppid = 0xFF            # ...and the one being written, and how far
        self.ppos = 0


class Chip:
    """The guest's AdLib arm (fs_fm, fs_fmv, fs_patch), register for register:
       only the DIRTY logical voices, in the serving order, onto ONE batch of
       at most `cap` registers; a patch written a cap's worth a frame; a voice
       the cap stops stays dirty.  cap None is Bonanza's model (no cap)."""
    ORDER = [(6, 0x40), (0, 0x01), (5, 0x20), (1, 0x02), (2, 0x04), (3, 0x08), (4, 0x10)]

    def __init__(self, seq, cap=FMCAP):
        self.q = seq
        self.cap = 10 ** 6 if cap is None else cap
        self.have = [Shadow() for _ in range(8)]
        self.late = []                  # (voice, frames a key waited)

    def patch(self, c, irec):
        pb = list(self.q.p[irec:irec + 11])
        if self.q.p[irec + 14] & 0x0F:  # a vibrato: the chip's own, on the carrier
            pb[5] |= 0x40
        s = OPL_SLOT[c]
        regs = [(OPL_OPREG[k] + s, pb[k]) for k in range(5)]
        regs += [(OPL_OPREG[k] + s + 3, pb[5 + k]) for k in range(5)]
        regs.append((0xC0 + c, pb[10]))
        return regs

    def fmv(self, v, batch):
        """logical voice v onto the batch; True = the cap stopped the serving"""
        q = self.q
        if v >= NVOICE:
            src = q.fx[0]
            on = 1 if (src.ptr != 0 and src.out != 0 and not q.fxmute) else 0
            pitch, irec, vol, c = src.out, q.inst_rec(src.inst), src.svol, FX_CH
        else:
            src = q.v[v]
            on, pitch, irec, c = src.on, src.pitch, src.irec, v
            vol = max(0, src.vol - (15 - q.mvol))
            if c == 5 and irec and q.p[irec + 15] & 0x80:
                c = 6
        h = self.have[c]
        if on:
            pid = q.p[irec + 12]
            if pid != h.inst:
                if pid != h.ppid:
                    h.ppid, h.ppos = pid, 0
                n = min(self.cap - len(batch), 11 - h.ppos)
                batch += self.patch(c, irec)[h.ppos:h.ppos + n]
                h.ppos += n
                if h.ppos < 11:
                    return True
                h.inst, h.tl, h.ppid = h.ppid, 0xFF, 0xFF
        if len(batch) > self.cap - 4:
            return True
        if not on:
            if h.b0 & 0x20:
                h.b0 &= 0xDF
                batch.append((0xB0 + c, h.b0))
            return False
        car40 = q.p[irec + 6]
        tl = min(63, (car40 & 0x3F) + (15 - vol) * 2) | (car40 & 0xC0)
        if src.retrig and h.b0 & 0x20:
            h.b0 &= 0xDF
            batch.append((0xB0 + c, h.b0))
        if pitch != h.pitch:
            h.pitch = pitch
            a0, b0 = pitch_opl(pitch)
            b0 |= 0x20
            if a0 != h.a0:
                h.a0 = a0
                batch.append((0xA0 + c, a0))
        else:
            a0, b0 = h.a0, h.b0 | 0x20
        if tl != h.tl:
            h.tl = tl
            batch.append((0x43 + OPL_SLOT[c], tl))
        if b0 != h.b0:
            h.b0 = b0
            batch.append((0xB0 + c, b0))
        src.retrig = 0
        if src.pend is not None:
            self.late.append((v, q.frame_no - src.pend, q.t))
            src.pend = None
        return False

    def frame(self):
        """-> the batch fs_fm sends now: [(register, value)]"""
        q, batch = self.q, []
        if q.dirty & 0x7F:
            for v, bit in self.ORDER:
                if not q.dirty & bit:
                    continue
                if self.fmv(v, batch):
                    break
                q.dirty &= ~bit
        return batch


MAIN = "eh3"                            # the table's song: what a cut-in cuts in from


def fm_run(snd, sp, secs, fps, warm=None):
    """the AdLib arm's model for `secs` of song sp -> (batches, Seq, Chip).
       `warm`: the main song's part - it plays three bars first and sp is cut
       in at once, as a cut-in or a sting is in the game: the patches are on
       the chip already (every song of the soundtrack keeps the main song's
       instruments on its channels), so this is what its first bar costs."""
    if warm is None or warm is sp:
        return play(snd, sp, "fm", secs, fps, want_seq=True)
    q = Seq(snd, warm, "fm")
    chip = Chip(q, FMCAP if fps else None)
    period = FPS_PERIOD[fps] if fps else SUB
    for _ in range(int(4.5 * PIT_HZ / period)):
        q.frame(period)
        chip.frame()
    q.cut(sp, 0)
    chip.late, q.dropped = [], []
    out, n = [], 0
    while (n + 1) * period / PIT_HZ <= secs:
        q.frame(period)
        b = chip.frame()
        if b:
            out.append(((n + 1) * period / PIT_HZ, b))
        n += 1
    return out, q, chip


def load_parts():
    bank, songs = load_all()
    return build_snd(bank), [build_song(s, bank) for s in songs], bank, songs


def song_ticks(sp, loop_only=False):
    """sub-ticks in one pass of the order (intro and body), or of the loop"""
    glen = sp[3]
    g = list(sp[4:8])[:glen]
    rows, olen, loop = sp[8], sp[9], sp[10]
    return sum(g[r % glen] for r in range(rows)) * (olen - loop if loop_only else olen)


def pause(q, chip=None):
    """fs_pause -> what it sends at once: for the speaker (0, 0), the tone
       off; for the AdLib a batch, every key that is down keyed up"""
    if q.paused:
        return None
    q.paused = True
    if chip is None:
        q.spk_pit = q.spk_hz = 0
        return (0, 0)
    batch = []
    for c in range(8):
        h = chip.have[c]
        if h.b0 & 0x20:
            h.b0 &= 0xDF
            batch.append((0xB0 + c, h.b0))
    return batch or None


def resume(q, chip=None):
    """fs_resume: a sustained voice that is on is the chip's to key again; a
       struck one's channel is taken as keyed (nothing is written until its
       next note); a struck effect runs out unheard"""
    if not q.paused:
        return
    q.paused = False
    if chip is None:
        return
    for vi, vo in enumerate(q.v):
        if not vo.on:
            continue
        if q.p[vo.irec + 5] & 0x20:
            q.dirty |= 1 << vi
        else:
            c = 6 if (vi == 5 and q.p[vo.irec + 15] & 0x80) else vi
            chip.have[c].b0 |= 0x20
    f = q.fx[0]
    if f.ptr and not q.p[q.inst_rec(f.inst) + 5] & 0x20:
        q.fxmute = 1


def apply_op(q, op, chip=None):
    """one call of the module on the model: ("fx", effect, strength, prio),
       ("song", part), ("cut", part, flags), ("back", flags), ("sting", part),
       ("vol", v), ("pause",), ("resume",).  A bare tuple (effect, strength,
       prio) is an effect.  -> what the call itself sends at once (fs_pause
       alone sends anything), or None"""
    k = op[0]
    if k == "fx":
        q.trigger(*op[1:])
    elif k == "song":
        q.song(op[1])
    elif k == "cut":
        q.cut(op[1], op[2])
    elif k == "back":
        q.back(op[1])
    elif k == "sting":
        q.sting(op[1])
    elif k == "vol":
        q.set_vol(op[1])
    elif k == "pause":
        return pause(q, chip)
    elif k == "resume":
        resume(q, chip)
    else:
        q.trigger(*op)
    return None


def play(snd, sp, arm, secs, fps=0, events=(), cap=FMCAP, mvol=15, want_seq=False):
    """Run the model for `secs` seconds.  -> [(time s, action)]: for 'spk' an
       action is (Hz, duration in system ticks), Hz 0 off; for 'fm' a batch
       [(register, value)].  fps 35/30/25: the output once a FRAME (the
       game's); 0: once a sub-tick (the ideal, Bonanza's model, no cap unless
       `cap` is given).  events: {frame or sub-tick index (from 0): [op]},
       each applied BEFORE that frame's fs_frame (apply_op's forms)"""
    q = Seq(snd, sp, arm, mvol)
    chip = Chip(q, cap if fps else None) if arm == "fm" else None
    period = FPS_PERIOD[fps] if fps else SUB
    out, n, ev = [], 0, dict(events)
    while True:
        t = (n + 1) * period / PIT_HZ
        if t > secs:
            break
        for e in ev.get(n, []):
            now = apply_op(q, e, chip)
            if now is not None:         # (fs_pause's own silence, at the frame's start)
                out.append((n * period / PIT_HZ, now))
        q.frame(period)
        if not q.paused:                # (a paused fs_frame sends nothing)
            if arm == "spk":
                a = q.spk_out()
                if a is not None:
                    out.append((t, a))
            else:
                b = chip.frame()
                if b:
                    out.append((t, b))
        n += 1
    return (out, q, chip) if want_seq else out


# ---------------------------------------------------------------------------
# THE RENDERS
# ---------------------------------------------------------------------------

def render_spk(acts, secs, cone=True):
    """acts: [(t, (Hz, duration ticks))].  PIT channel 2 mode 3: a square at
       the PIT's own divisor; EXACT but for the cone (one gentle low-pass)."""
    import numpy as np
    n = int(secs * RATE) + 1
    freq = np.zeros(n, dtype=np.float64)
    for i, (t, (hz, dur)) in enumerate(acts):
        a0 = int(t * RATE)
        end = acts[i + 1][0] if i + 1 < len(acts) else secs
        if hz:
            end = min(end, t + dur / (PIT_HZ / 65536.0))    # the kernel ends it
            freq[a0:int(end * RATE)] = PIT_HZ / (PIT_HZ // hz)
    ph = np.cumsum(freq / RATE)
    out = np.where(freq > 0, np.where((ph % 1.0) < 0.5, 0.22, -0.22), 0.0)
    if cone:
        k = 0.35
        ker = k * (1 - k) ** np.arange(48)
        out = np.convolve(out, ker)[:n]
    return out.astype(np.float32)


class OplOut:
    """An OPL2 the batches are written to: pyopl (DOSBox's core) when it is
       installed, else tools/rrsong.py's two-operator approximation (which is
       for the notes and their shape - `approx` says which this is)."""

    def __init__(self):
        self.approx = False
        try:
            import pyopl
            self.o = pyopl.opl(RATE, 2, 1)
            self.w = self.o.writeReg
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import rrsong
            self.o = rrsong.Opl(RATE)
            self.w = self.o.write
            self.approx = True
        self.w(0x01, 0x20)
        self.w(0xBD, 0x00)
        defp = [0x21, 0x28, 0xF0, 0x07, 0x00, 0x21, 0x00, 0xF0, 0x07, 0x01, 0x00]
        for v in range(9):
            s = OPL_SLOT[v]
            for k in range(5):
                self.w(OPL_OPREG[k] + s, defp[k])
                self.w(OPL_OPREG[k] + s + 3, defp[5 + k])
            self.w(0xC0 + v, defp[10])
        self.chunks = []
        self.done = 0

    def run_to(self, secs):
        import numpy as np
        want = int(secs * RATE) - self.done
        if want <= 0:
            return
        self.done += want
        if self.approx:
            self.chunks.append(np.array(self.o.render(want), dtype=np.float32) * 0.18)
            return
        while want > 0:
            k = min(want, 512)
            buf = bytearray(k * 2)
            self.o.getSamples(buf)
            self.chunks.append(np.frombuffer(bytes(buf), dtype="<i2").astype(np.float32)
                               / 32768.0)
            want -= k

    def samples(self):
        import numpy as np
        return np.concatenate(self.chunks) if self.chunks else np.zeros(1, np.float32)


def render_fm(acts, secs, only=None):
    """acts: [(t, batch)] -> samples.  `only`: a set of OPL channels to keep
       (the others' key-ons are dropped: a voice heard alone, for measuring)"""
    o = OplOut()
    for t, regs in acts:
        o.run_to(t)
        for r, v in regs:
            if only is not None and (r & 0xF0) == 0xB0 and (r & 0x0F) not in only:
                v &= 0xDF
            o.w(r, v)
    o.run_to(secs)
    return o.samples(), o.approx


def render(snd, sp, arm, secs, fps=0, events=(), mvol=15):
    acts = play(snd, sp, arm, secs, fps, events, mvol=mvol)
    if arm == "spk":
        return render_spk(acts, secs)
    return render_fm(acts, secs)[0]


def write_wav(path, y, rate=RATE):
    import numpy as np
    y = np.clip(y, -1, 1)
    pcm = (y * 32000).astype("<i2").tobytes()
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16))
        f.write(b"data" + struct.pack("<I", len(pcm)) + pcm)


def read_wav(path):
    """-> (rate, float32 mono).  Tolerates a zeroed size field (a capture
       whose writer was killed)."""
    import numpy as np
    raw = open(path, "rb").read()
    if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ScoreError("%s: not a WAV" % path)
    pos, fmt, data = 12, None, b""
    while pos + 8 <= len(raw):
        cid, sz = raw[pos:pos + 4], struct.unpack("<I", raw[pos + 4:pos + 8])[0]
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", raw[pos + 8:pos + 24])
        elif cid == b"data":
            data = raw[pos + 8:pos + 8 + sz] if sz and pos + 8 + sz <= len(raw) else raw[pos + 8:]
            break
        if sz == 0:
            break
        pos += 8 + ((sz + 1) & ~1)
    _, nch, rate, _, _, bits = fmt
    if bits == 16:
        x = np.frombuffer(data[:len(data) & ~1], dtype="<i2").astype(np.float32) / 32768.0
    else:
        x = (np.frombuffer(data, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    if nch > 1:
        x = x[:len(x) // nch * nch].reshape(-1, nch).mean(axis=1)
    return rate, x


# ---------------------------------------------------------------------------
# AUDIT: an audio file (a host render, or an emulator's capture) against the
# score.  The model says what should sound when; these measure what does.
# ---------------------------------------------------------------------------

def spk_segments(acts, secs):
    """the speaker's tones as the model sends them: [(start s, end s, Hz)] -
       the Hz the PIT really makes (1,193,182 over a whole divisor)"""
    out = []
    for i, (t, (hz, dur)) in enumerate(acts):
        end = acts[i + 1][0] if i + 1 < len(acts) else secs
        if hz:
            out.append((t, min(end, t + dur / (PIT_HZ / 65536.0)), PIT_HZ / (PIT_HZ // hz)))
    return out


def fm_segments(acts, secs, ch=0):
    """OPL channel `ch`'s notes as the model writes them: [(key-on s, key-off
       s, Hz)], the Hz from the F-number and block on the chip at the key-on
       (a re-pitch under a held key starts a new segment)"""
    out, a0, b0, on = [], 0, 0, None
    for t, regs in acts:
        for r, v in regs:
            if r == 0xA0 + ch:
                a0 = v
            elif r == 0xB0 + ch:
                b0 = v
            else:
                continue
            hz = (a0 | ((b0 & 3) << 8)) * 49716.0 / (1 << (20 - ((b0 >> 2) & 7)))
            if on is not None and (not b0 & 0x20 or hz != on[1]):
                if t > on[0]:
                    out.append((on[0], t, on[1]))
                on = None
            if b0 & 0x20 and on is None:
                on = (t, hz)
    if on is not None:
        out.append((on[0], secs, on[1]))
    return out


def measure(x, rate, segs, offset=0.0, minlen=0.085, lead_in=0.02, lead_out=0.012, span=0.045):
    """For each segment of at least `minlen` s: the strongest spectral peak
       within `span` (a fraction) of the expected Hz, in the segment's middle.
       -> [(start s, expected Hz, measured Hz, cents, dB over the band's
       median)]"""
    import numpy as np
    out = []
    for t0, t1, hz in segs:
        if t1 - t0 < minlen:
            continue
        a, b = int((t0 + offset + lead_in) * rate), int((t1 + offset - lead_out) * rate)
        if a < 0 or b > len(x) or b - a < 64:
            continue
        seg = x[a:b] - np.mean(x[a:b])
        n = 1 << max(15, int(math.ceil(math.log2(len(seg) * 8))))
        sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n))
        k0, k1 = int(hz * (1 - span) * n / rate), int(hz * (1 + span) * n / rate) + 1
        k = k0 + int(np.argmax(sp[k0:k1 + 1]))
        if 0 < k < len(sp) - 1 and sp[k] > 0:           # parabolic refinement
            y0, y1, y2 = sp[k - 1], sp[k], sp[k + 1]
            d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0.0
        else:
            d = 0.0
        got = (k + d) * rate / n
        lo, hi = int(hz * 0.5 * n / rate), int(hz * 1.5 * n / rate)
        floor = float(np.median(sp[lo:hi])) + 1e-12
        out.append((t0, hz, got, 1200.0 * math.log2(got / hz) if got > 0 else 0.0,
                    20.0 * math.log10(sp[k] / floor + 1e-12)))
    return out


def onset(x, rate, t_from=0.0, thresh=0.02, hold=0.004):
    """the first time at or after t_from that |x| passes `thresh` and stays
       busy for `hold` s; None if never"""
    import numpy as np
    a = int(t_from * rate)
    idx = np.nonzero(np.abs(x[a:]) > thresh)[0]
    return (a + int(idx[0])) / rate if len(idx) else None


def wav_cmd(args):
    import numpy as np
    snd, parts, bank, songs = load_parts()
    os.makedirs(args.o, exist_ok=True)
    arms = [args.arm] if args.arm else ["spk", "fm"]
    if args.sfx:
        names = list(bank.sfx)
        per = int(1.2 * (args.fps or TICK_HZ))
        evs = {5 + i * per: [(i, 0, 0)] for i in range(len(names))}
        secs = 1.2 * len(names) + 1
        for arm in arms:
            y = render(snd, None, arm, secs, args.fps, evs)
            path = os.path.join(args.o, "sfx-%s.wav" % arm)
            write_wav(path, y)
            print("%s: every effect (%s), %.1f s" % (path, " ".join(names), secs))
        return
    for si, (s, sp) in enumerate(zip(songs, parts)):
        if args.song is not None and si != args.song:
            continue
        one = song_ticks(sp) / TICK_HZ
        secs = args.secs if args.secs else one + 5.0
        for arm in arms:
            y = render(snd, sp, arm, secs, args.fps)
            if not args.secs:
                k = min(len(y), int(1.5 * RATE))
                y[-k:] *= np.linspace(1, 0, k)
            path = os.path.join(args.o, "%s-%s%s.wav" % (s.id, arm,
                                                         "-%dfps" % args.fps if args.fps else ""))
            write_wav(path, y)
            print("%s: %s, %.1f s (one pass %.1f s)" % (path, s.name, len(y) / RATE, one))


# ---------------------------------------------------------------------------
# EMIT, SIZES, SELFCHECK
# ---------------------------------------------------------------------------

def parse_sfxmap(bank, path=SFXMAP):
    """sfx.map -> [(event name, number or None, effect name or None, prio,
       music hint)].  Every effect it names must be the bank's."""
    rows = []
    base = os.path.basename(path)
    for n, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.split(";")[0].strip()
        if not line:
            continue
        t = line.split()
        if len(t) != 5:
            raise ScoreError("%s:%d: EVENT NO EFFECT PRIO MUSIC" % (base, n))
        no = None if t[1] == "-" else int(t[1])
        fx = None if t[2] == "-" else t[2]
        if fx is not None and fx not in bank.sfx:
            raise ScoreError("%s:%d: no effect %s in the bank" % (base, n, fx))
        if not 0 <= int(t[3]) <= 255:
            raise ScoreError("%s:%d: a priority is 0..255" % (base, n))
        rows.append((t[0], no, fx, int(t[3]), t[4]))
    return rows


def model_events():
    """{name: number} of the physics model's EV_* (ffsim.py's tuple), or None
       if the model is not in this tree"""
    path = os.path.join(ROOT, "docs", "plans", "floppy-flipper", "sim", "ffsim.py")
    if not os.path.exists(path):
        return None
    m = re.search(r"^\((EV_[A-Z_0-9,\s]+)\)\s*=\s*range\(1,\s*(\d+)\)", open(path).read(), re.M)
    if not m:
        return None
    names = [x.strip() for x in m.group(1).split(",") if x.strip()]
    return {nm: i + 1 for i, nm in enumerate(names)}


def sfxmap_problems(bank):
    """the map against the model and the bank -> problems (strings)"""
    out = []
    rows = parse_sfxmap(bank)
    ev = model_events()
    seen, used = set(), set()
    for name, no, fx, prio, music in rows:
        if fx:
            used.add(fx)
        if no is None:
            continue
        seen.add(name)
        if ev is not None and ev.get(name) != no:
            out.append("sfx.map: %s is %s in the model, %d here" % (name, ev.get(name), no))
        for w in music.split(","):
            k, _, v = w.partition("=")
            if k in ("sting", "cut") and v != "mode" and v + ".bmu" not in SONGS:
                out.append("sfx.map: %s names the song %s, which is not in the manifest" % (name, v))
    if ev is not None:
        for nm in ev:
            if nm not in seen:
                out.append("sfx.map: the model's %s has no row" % nm)
    for nm in bank.sfx:
        if nm not in used:
            out.append("sfx.map: the effect %s is played by nothing" % nm)
    return out


def build_evmap(bank):
    """EHEVM.BIN: two bytes an event number from 0 - the effect's number (FFh
       none) and the priority (0: the effect's own)"""
    rows = [r for r in parse_sfxmap(bank) if r[1] is not None]
    n = max(r[1] for r in rows) + 1
    out = bytearray([0xFF, 0] * n)
    fxn = list(bank.sfx)
    for name, no, fx, prio, music in rows:
        out[2 * no] = 0xFF if fx is None else fxn.index(fx)
        out[2 * no + 1] = prio
    return bytes(out), rows


def emit(outdir):
    """EHSND.BIN (the bank and the effects), EHM<n>.BIN (a song each),
       EHEVM.BIN (sfx.map packed) and ffsndgen.inc (the counts, a song's and
       an effect's number by name, the event map as a macro, the sizes)"""
    snd, parts, bank, songs = load_parts()
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "EHSND.BIN"), "wb") as f:
        f.write(snd)
    for si, sp in enumerate(parts):
        with open(os.path.join(outdir, "EHM%d.BIN" % si), "wb") as f:
            f.write(sp)
    lines = [
        "; GENERATED by tools/ffmusic.py from apps/flipper/music/ - do not edit.",
        "FS_NSONG        equ %d" % len(parts),
        "FS_NINST        equ %d" % len(bank.insts),
        "FS_NFX          equ %d" % len(bank.sfx),
        "FS_SNDBYTES     equ %d     ; EHSND.BIN" % len(snd),
        "; an EFFECT's number: fs_sfx's AL",
    ]
    for i, n in enumerate(bank.sfx):
        lines.append("FSX_%-11s equ %d" % (n.upper(), i))
    lines.append("; a SONG's number: EHM<n>.BIN")
    for si, (s, sp) in enumerate(zip(songs, parts)):
        lines.append("FS_SONG_%-9s equ %-3d ; %s: %d bytes, %.1f s a pass, the loop %.1f s"
                     % (s.id.upper(), si, s.name, len(sp), song_ticks(sp) / TICK_HZ,
                        song_ticks(sp, True) / TICK_HZ))
    if os.path.exists(SFXMAP):
        evm, rows = build_evmap(bank)
        with open(os.path.join(outdir, "EHEVM.BIN"), "wb") as f:
            f.write(evm)
        lines += ["; THE EVENT MAP (sfx.map; EHEVM.BIN is the same bytes): the model's event",
                  "; number x 2 -> the effect's number (0FFh: none), its priority (0: its own)",
                  "FS_NEV          equ %d" % (len(evm) // 2),
                  "%macro FS_EVMAP 0"]
        byno = {r[1]: r for r in rows}
        fxn = list(bank.sfx)
        for no in range(len(evm) // 2):
            r = byno.get(no)
            lines.append("    db %3d, %d %s; %d %s" % (evm[2 * no], evm[2 * no + 1], " " * 8, no,
                                                      ("%s: %s" % (r[0], r[2] or "-")) if r else "-"))
        lines.append("%endmacro")
    lines.append("")
    with open(os.path.join(outdir, "ffsndgen.inc"), "w") as f:
        f.write("\n".join(lines))


def sizes():
    snd, parts, bank, songs = load_parts()
    print("EHSND.BIN %5d bytes: %d instruments, %d effects" % (len(snd), len(bank.insts),
                                                             len(bank.sfx)))
    tot = len(snd)
    for si, (s, sp) in enumerate(zip(songs, parts)):
        print("EHM%d.BIN  %5d bytes: %-24s one pass %5.1f s, the loop %5.1f s, %d patterns"
              % (si, len(sp), s.name, song_ticks(sp) / TICK_HZ,
                 song_ticks(sp, True) / TICK_HZ, len(s.order)))
        tot += len(sp)
    print("total     %5d bytes (before any compression)" % tot)


def source_notes(s, bank):
    """(tick, voice, note, gate, inst, vol) the SOURCE keys - read off the
       parse, not the part - for the first pass and the loop's first pattern
       again"""
    rt = row_ticks(s.groove, s.rows)
    ptick = rt[-1]
    iidx = {n: i for i, n in enumerate(bank.insts)}
    out = []
    seq = list(range(len(s.order))) + [s.loop]
    for k, oi in enumerate(seq):
        base = k * ptick
        row = s.order[oi]
        for c in range(4):
            nm = row[c]
            if nm == "-":
                continue
            evs = s.phrases[nm][1]
            for i, e in enumerate(evs):
                if not e.notes:
                    continue
                nxt = evs[i + 1] if i + 1 < len(evs) else None
                ticks = rt[e.row + e.rows] - rt[e.row]
                gate = ticks + 1 if (nxt is not None and nxt.slur) else max(1, ticks - e.q)
                notes = e.notes + [0] * (3 - len(e.notes)) if c == CH_CHORD else e.notes
                for vi, n in zip(CH_VOICES[c], notes):
                    if n:
                        out.append((base + rt[e.row], vi, n, gate, iidx[e.inst], e.vol))
    return sorted(out), ptick * len(seq)


def seg_problems(bank, path=BANK):
    """every effect keeps EVERY segment its source writes (bbmusic.py's guard
       on strip_comment: a separator read as a comment cut an effect to one)"""
    out, cur = [], None
    want = {}
    for raw in open(path, encoding="utf-8"):
        st = raw.strip()
        if not st or st.startswith(";"):
            if not st:
                cur = None
            continue
        t = st.split()
        if raw[0] not in " \t":
            cur = t[1] if t[0] == "sfx" else (t[1] + " (speaker)" if t[0] == "sfxspk" else None)
        if cur is not None:
            want[cur] = want.get(cur, 0) + len(re.findall(r"(?:^|[\s:;])n=", st))
    for nm, n in want.items():
        base = nm.replace(" (speaker)", "")
        if base not in bank.sfx:
            got = 0
        elif nm != base:
            got = len(bank.sfx[base].spk or [])
        else:
            got = len(bank.sfx[nm].segs)
        if got != n:
            out.append("effect %s keeps %d segment(s), its source writes %d" % (nm, got, n))
    return out


def selfcheck():
    problems = 0
    snd, parts, bank, songs = load_parts()

    def bad(msg):
        nonlocal problems
        problems += 1
        print("FAIL: " + msg)

    # 1. the tables
    for n in range(24, 115):
        hz = 440.0 * 2 ** ((n - 69) / 12.0)
        a0, b0 = pitch_opl(n << 8)
        f = a0 | ((b0 & 3) << 8)
        blk = b0 >> 2
        fhz = f * 49716.0 / (1 << (20 - blk))
        if abs(fhz / hz - 1) > 0.003:
            bad("OPL note %d: %.2f Hz against %.2f" % (n, fhz, hz))
        if abs(pitch_hz(n << 8) / hz - 1) > 0.02:
            bad("Hz note %d" % n)
    ids = [x.id for x in songs]
    main = parts[ids.index(MAIN)] if MAIN in ids else None
    # 2. every song: the notes the part keys are the source's, tick for tick,
    # instruments and volumes too
    for si, (s, sp) in enumerate(zip(songs, parts)):
        want, n = source_notes(s, bank)
        q = Seq(snd, sp)
        q.keylog = []
        for t in range(n):
            q.step()
        gg = sorted(q.keylog)
        if want != gg:
            for a, b in zip(want, gg):
                if a != b:
                    bad("%s: the source keys %s and the part %s" % (s.id, a, b))
                    break
            else:
                bad("%s: %d notes in the source, %d from the part" % (s.id, len(want), len(gg)))
        # 3. the speaker's tones and the chip's writes are well formed, at the
        # ideal and at every frame rate; no key the cap makes the chip miss
        secs = n / TICK_HZ
        for fps in (0, 35, 30, 25):
            acts = play(snd, sp, "spk", secs, fps)
            if not any(a[0] for _, a in acts):
                bad("%s: the speaker never sounds (fps %d)" % (s.id, fps))
            if any(a[0] and not 19 <= a[0] <= 20000 for _, a in acts):
                bad("%s: a tone outside 19..20000 Hz" % s.id)
            warm = main if s.loop == 0 else None
            acts, q, chip = fm_run(snd, sp, secs, fps, warm)
            if any((r & 0xF0) in (0xA0, 0xB0) and (r & 0x0F) > 7 for _, regs in acts for r, v in regs):
                bad("%s: a write to channel 8 (the tone tier's)" % s.id)
            if fps and any(len(regs) > FMCAP for _, regs in acts):
                bad("%s: a batch over the cap (fps %d)" % (s.id, fps))
            # (a hat in the INTRO can fall to the cap: its patch's eleven
            # registers are still going out when its three sub-ticks end.
            # Once, at the song's start; the loop is held to none)
            intro_t = song_ticks(sp) - song_ticks(sp, True)
            drops = [d for d in q.dropped if warm is not None or d[0] > intro_t]
            if drops:
                bad("%s: %d key(s) the chip never struck in the loop at %d fps, the first %s"
                    % (s.id, len(drops), fps, drops[0]))
    # 4. the effects are well formed, and each sounds on both arms
    for msg in seg_problems(bank):
        bad(msg)
    if os.path.exists(SFXMAP):              # ...and the event map names them all
        for msg in sfxmap_problems(bank):
            bad(msg)
    for i, nm in enumerate(bank.sfx):
        for arm in ("spk", "fm"):
            acts = play(snd, None, arm, 3.0, 35, {2: [(i, 0, 0)]})
            if not acts and not (arm == "spk" and bank.sfx[nm].spk == []):
                bad("effect %s never sounds on %s" % (nm, arm))
    # 5. the packing is deterministic
    if build_snd(bank) != snd or [build_song(s, bank) for s in songs] != parts:
        bad("packing twice gave different bytes")
    print("ffmusic selfcheck: %d songs, %d effects, %d problem(s)"
          % (len(songs), len(bank.sfx), problems))
    return problems == 0


# ---------------------------------------------------------------------------
# CHECK: the music analysed rather than heard
# ---------------------------------------------------------------------------

def note_name(n):
    return "%s%d" % (PC_NAME[n % 12], n // 12 - 1)


def timeline(s, bank, passes=1):
    """[(start tick, end tick, voice, note, inst name)] of the source for the
       intro and `passes` loops (gate ends, not rows)"""
    rt = row_ticks(s.groove, s.rows)
    ptick = rt[-1]
    out = []
    seq = list(range(len(s.order))) + list(range(s.loop, len(s.order))) * (passes - 1)
    for k, oi in enumerate(seq):
        base = k * ptick
        row = s.order[oi]
        for c in range(4):
            if row[c] == "-":
                continue
            evs = s.phrases[row[c]][1]
            for i, e in enumerate(evs):
                if not e.notes:
                    continue
                nxt = evs[i + 1] if i + 1 < len(evs) else None
                ticks = rt[e.row + e.rows] - rt[e.row]
                gate = ticks + 1 if (nxt is not None and nxt.slur) else max(1, ticks - e.q)
                for vi, n in zip(CH_VOICES[c], e.notes):
                    out.append((base + rt[e.row], base + rt[e.row] + gate, vi, n, e.inst))
    return sorted(out), ptick * len(seq)


def check_song(s, sp, snd, bank, fps_list, verbose=True, warm=None):
    """-> the findings (strings); prints the report"""
    finds = []
    rt = row_ticks(s.groove, s.rows)
    ptick = rt[-1]
    row_t = sum(s.groove) / len(s.groove)
    P = print if verbose else (lambda *a, **k: None)
    beat_rows = s.unit // 4
    bpm = 60.0 * TICK_HZ / (row_t * beat_rows)
    P("== %s \"%s\": %d bytes, groove %s (a row %.1f ms), %.1f BPM, a pattern %d rows = %.2f s"
      % (s.id, s.name, len(sp), s.groove, 1000 * row_t / TICK_HZ, bpm, s.rows,
         ptick / TICK_HZ))
    P("   intro %d pattern(s), loop %d pattern(s): %.1f s; one pass %.1f s"
      % (s.loop, len(s.order) - s.loop, song_ticks(sp, True) / TICK_HZ, song_ticks(sp) / TICK_HZ))
    if s.measure and s.rows % s.measure:
        finds.append("%s: a pattern is not a whole number of bars" % s.id)
    tl, total = timeline(s, bank)
    # ranges and the scale
    byv = {}
    for a, b, vi, n, inst in tl:
        byv.setdefault(vi, []).append((a, b, n, inst))
    names = {0: "lead", 1: "bass", 2: "chord1", 3: "chord2", 4: "chord3", 5: "drum"}
    for vi in sorted(byv):
        ns = [n for _, _, n, _ in byv[vi]]
        insts = sorted(set(i for _, _, _, i in byv[vi]))
        P("   %-6s %4d notes, %s..%s  %s" % (names[vi], len(ns), note_name(min(ns)),
                                             note_name(max(ns)), " ".join(insts)))
    if s.scale:
        outs = {}
        for a, b, vi, n, inst in tl:
            if vi < 5 and n % 12 not in s.scale:
                outs.setdefault((names[vi], PC_NAME[n % 12]), []).append(a)
        if outs:
            P("   outside the scale: " + ", ".join("%s %s x%d" % (k[0], k[1], len(v))
                                                   for k, v in sorted(outs.items())))
        else:
            P("   every pitched note is in the scale (%s)"
              % " ".join(PC_NAME[k] for k in sorted(s.scale)))
    else:
        P("   (no `scale` declared)")
    # lead against bass: crossings, and semitone clashes between any two voices
    cross, clash, sevenths = 0, [], 0
    mel = [x for x in tl if x[2] < 5]
    for i, (a, b, vi, n, _) in enumerate(mel):
        for (a2, b2, vj, n2, _) in mel[i + 1:]:
            if a2 >= b:
                break
            if vj == vi:
                continue
            ov = min(b, b2) - max(a, a2)
            if ov <= 0:
                continue
            if {vi, vj} == {0, 1} and (n2 - n) * (1 if vj == 0 else -1) <= 0:
                cross += 1
            # a MINOR NINTH (or second): the upper note a semitone above the
            # lower's pitch class - harsh.  The other way up is a major
            # seventh (a maj7 or add9 colour): counted, not a finding
            hi, lo = max(n, n2), min(n, n2)
            if (hi - lo) % 12 == 1 and ov >= 8:
                clash.append((max(a, a2), names[vi], note_name(n), names[vj], note_name(n2), ov))
            elif (hi - lo) % 12 == 11 and ov >= 8:
                sevenths += 1
    P("   lead under or on the bass: %d time(s); minor ninths held 8+ sub-ticks: %d; "
      "major sevenths: %d%s"
      % (cross, len(clash), sevenths, "".join("\n      tick %d: %s %s against %s %s for %d" % c
                                              for c in clash[:6])))
    if cross:
        finds.append("%s: the lead meets or crosses the bass %d time(s)" % (s.id, cross))
    if clash and not s.dissonant:
        finds.append("%s: %d minor ninth(s)" % (s.id, len(clash)))
    # the speaker's fold, and the chip's cap, a frame rate at a time
    secs = (song_ticks(sp) + song_ticks(sp, True)) / TICK_HZ
    nlead = len(byv.get(0, []))
    for fps in fps_list:
        q = Seq(snd, sp, "spk")
        period = FPS_PERIOD[fps] if fps else SUB
        share = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
        heard, tones, n, run0, gap = set(), 0, 0, 0, 0
        while (n + 1) * period / PIT_HZ <= secs:
            q.frame(period)
            p, left, tok = q.spk_choice()
            src = tok >> 8 if p else 0
            share[src] += 1
            if src == 3:
                heard.add(q.v[0].nkeys)
            if q.spk_out() is not None and p:
                tones += 1
            run0 = run0 + 1 if not p else 0
            gap = max(gap, run0)
            n += 1
        tot = float(n)
        keyed = q.v[0].nkeys            # lead notes keyed in the span
        P("   speaker @%s: lead %2.0f%% bass %2.0f%% drums %2.0f%% silent %2.0f%%; %.1f tones/s; "
          "longest silence %.0f ms; lead notes sounded %d of %d"
          % ("%dfps" % fps if fps else "ideal", 100 * share[3] / tot, 100 * share[4] / tot,
             100 * share[2] / tot, 100 * share[0] / tot, tones / secs,
             1000 * gap * period / PIT_HZ, len(heard), keyed))
        if len(heard) < 0.9 * keyed:
            finds.append("%s: the speaker sounds only %d of %d lead notes at %s fps"
                         % (s.id, len(heard), keyed, fps))
        acts, q, chip = fm_run(snd, sp, secs, fps, warm)
        nreg = [len(b) for _, b in acts]
        frames = int(secs * PIT_HZ / period)
        intro_t = song_ticks(sp) - song_ticks(sp, True)
        hist, lv, lvi = {}, {}, 0
        for v, l, t in chip.late:
            if v >= 6:
                continue
            if warm is None and t <= intro_t + 12:  # the intro, and the loop's first
                lvi = max(lvi, l)       # beat: every patch is written there, once
                continue
            hist[l] = hist.get(l, 0) + 1
            lv[v] = max(lv.get(v, 0), l)
        drops = [d for d in q.dropped if warm is not None or d[0] > intro_t]
        P("   AdLib   @%s: %.1f registers/s in %.1f batches/s (%.0f%% of frames), the fullest %d;"
          "\n            in the loop, keys struck late by frames %s; worst by voice %s; never struck %d"
          " (%s); the intro's worst %d"
          % ("%dfps" % fps if fps else "ideal", sum(nreg) / secs, len(nreg) / secs,
             100.0 * len(nreg) / frames, max(nreg) if nreg else 0,
             " ".join("%d:%d" % (k, hist[k]) for k in sorted(hist)),
             " ".join("%s:%d" % (names.get(v, "fx"), lv[v]) for v in sorted(lv)),
             len(drops), " ".join("%s@%d" % (names[v], t) for t, v, n in drops[:4]), lvi))
        if drops:
            finds.append("%s: %d key(s) never struck on the AdLib at %s fps, in the loop"
                         % (s.id, len(drops), fps))
        if fps and max(list(lv.values()) + [0]) > 2:
            finds.append("%s: a key struck %d frames late in the loop at %s fps"
                         % (s.id, max(lv.values()), fps))
    return finds


def check_cmd(args):
    snd, parts, bank, songs = load_parts()
    finds = []
    fl = [args.fps] if args.fps else [0, 35, 30, 25]
    ids = [x.id for x in songs]
    main = parts[ids.index(MAIN)] if MAIN in ids else None
    for si, (s, sp) in enumerate(zip(songs, parts)):
        if args.song is not None and si != args.song:
            continue
        # a song with no intro of its own is cut in from the main song
        finds += check_song(s, sp, snd, bank, fl, warm=main if s.loop == 0 else None)
    print("ffmusic check: %d finding(s)" % len(finds))
    for f in finds:
        print("  " + f)
    return not finds


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", default="emit", choices=["emit", "wav", "sizes", "check"])
    ap.add_argument("-o", default=os.path.join(ROOT, "build", "ffp"))
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--arm", choices=["spk", "fm"])
    ap.add_argument("--song", type=int)
    ap.add_argument("--sfx", action="store_true", help="wav: every effect, 1.2 s apart")
    ap.add_argument("--secs", type=float, default=0)
    ap.add_argument("--fps", type=int, default=0, choices=[0, 35, 30, 25, 70],
                    help="the game's frame rate (0: the ideal, a sub-tick an output; "
                         "70: fs_frame at every refresh)")
    ap.add_argument("--only", help="check, size or render this one .bmu alone")
    args = ap.parse_args()
    global ONLY
    ONLY = args.only
    try:
        if args.selfcheck:
            sys.exit(0 if selfcheck() else 1)
        if args.cmd == "wav":
            wav_cmd(args)
        elif args.cmd == "sizes":
            sizes()
        elif args.cmd == "check":
            sys.exit(0 if check_cmd(args) else 1)
        else:
            emit(args.o)
    except ScoreError as e:
        print("ffmusic: " + str(e), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
