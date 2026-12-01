#!/usr/bin/env python3
"""os88xmmus.py - XMASTREE's music compiler: arrangements -> the v2 song bank.

The second gkmus player (apps/cc/gkmus.inc with GKM_V2, SPEC.md 133.8.6)
plays a V2 SONG BANK: up to eight voices a song, each with a route mask
(FM / speaker / MIDI), a MIDI channel, GM and MT-32 programs, velocity,
volume and pan. This tool is its compiler and its host reference. It is a
tool of its own rather than a mode of tools/os88gkmus.py because that file's
compile_music is pinned (D1) to the v1 bank two shipped games read, and a
second format beside it would put both at risk for no shared line of output;
what IS shared - the pitch and duration grammar, the OPL patch block, the
effects bank, the FM preview synth - is imported from it, not copied.

    os88xmmus.py --selfcheck                        the built-in fixtures
    os88xmmus.py build -o XTSOUND.BIN [--dir D] [--header H]
                       the art part: record 0 the song bank, record 1 the
                       effects bank (D/sfx.txt); H the C names header
    os88xmmus.py info [--dir D]                     per song: length, bytes,
                                                    voices, budgets
    os88xmmus.py render --song N --route fm|spk|midi --wav OUT [--secs S]
    os88xmmus.py export-smf --song N -o OUT.mid [--mt32]
    os88xmmus.py wire --song N [--ticks T] [--mt32] [-o OUT.json]
                       the MIDI route's bytes per step, batch by batch -
                       what the MPU receives, the MartyPC comparison's truth
    os88xmmus.py import-smf IN.mid -o OUT.xms --beat B [--voices N] [--time 3/4]
                       [--bars 4] [--file-tempo]   (see import_smf)
    os88xmmus.py previews -o DIR                    every song: FM and
                       speaker WAVs, the GM .mid, and a FluidSynth WAV of it
                       when fluidsynth and a soundfont are found
    os88xmmus.py check-mid [--dir D]                the committed .mid files
                                                    are what export-smf writes

THE SOURCE: one song per D/NN-name.xms (NN = the track order), the OPL
patches in D/patches.txt (os88gkmus.py's `patch NAME ... end` blocks) and the
effects in D/sfx.txt (os88gkmus.py's sfx notation, effect bank v1).

    song deck                          an id: a-z, 0-9, _
    title Deck the Halls               shown by the player (32 chars at most)
    credit Traditional Welsh ...       one line for the credits screen
    beat 6                             OS ticks a quarter note (18.2065 Hz)
    time 4/4
    voice mel route=fm,midi patch=flute fmtl=+2 gm=73 mt=72 ch=1 vel=100
          vol=110 pan=64 range=C4-C6   (one line; every key optional but
                                        route; gm/mt are 0-based programs)
    groove NAME                        a line to repeat: `loop:NAME`
      n54:8 n70 n54 n70 ...
    end
    section verse                      a passage: chords and named lines
      chords C . G . | F C G C | ...   each bar's tokens split it evenly;
                                       `.` holds the chord before
      mel: G5:4. F5:8 E5:4 D5 | ...    any LINE NAME then `:`
    end
    form                               the song, in order; `%` the loop point
      play verse mel=line bass=root alto=pad:1 ten=pad:2 spk=fill bell=-
      %
      play verse bell=arp:8/v70        a play line changes only the voices it
    end                                names; the rest keep their texture

NOTES (lines and grooves) are os88gkmus.py's: PITCH[:DUR] with DUR 1 2 4 8
16 32 or any N, dots and `+` ties, `r` a rest, `|` bar checks - plus `nNN`
(a MIDI note number, for drum keys), `:tN` (N ticks), `_[:DUR]` (the note
before held longer: a tie across a bar line) and `vN` (the velocity of the
notes after it, MIDI only).

TEXTURES (VOICE=GEN[:ARG][/OPT]...):
    -  or rest        silence
    line[:L]          the section's line L (default: the voice's own name)
    pad[:K]           the chord as a group: every pad voice of the play line
                      voices one note of it (K = 1 the top), close, moving
                      least; /rN re-strikes it every 1/N
    root              the chord's bass note, held;  r5[:N] root and fifth
                      alternating every 1/N (4);  walk  quarter notes walking
                      to the next chord
    arp[:N]           the chord broken in 1/N notes (8), up and down;
                      /up /down
    accent[:N]        the chord's top tone in range at each chord, 1/N long
    loop:G            groove G, repeated to fill the section
    fill[:L]          the SPEAKER's line: L (mel) as it is, but a note longer
                      than a beat sounds for one beat and then its chord is
                      broken under it in 1/A notes (/aN, 8), and a rest of a
                      beat or more is filled the same way
    options: /vN velocity, /oN octaves (/o-1), /tN semitones

THE CHECKS THAT FAIL THE BUILD: every voice of a song the same length to the
tick (by construction: a section is its chords' length and every texture
fills it) and the loop point in all of them; at most 6 voices with the FM
route (channels 0..7 less the tone tier's 8 and one spare) and 8 with MIDI;
exactly one speaker voice, sounding; a note longer than 255 ticks is split
and reported; the worst MIDI step at most MIDI_STEP_MAX bytes, measured by
running the reference player over a full pass and the loop; at most 122
pitches; the whole bank at most BANK_MAX bytes.

Everything but render/previews (numpy, fluidsynth) is stdlib.
"""
import argparse, glob, itertools, json, os, re, shutil, struct, subprocess, sys
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import os88gkmus as G           # noqa: E402  the notation, patches, effects, FM preview

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MUSIC_DIR = os.path.join(ROOT, "apps", "xmastree", "music")
TICK_HZ = G.TICK_HZ
NV = 8                          # GKM_NV of XMASTREE's build
END, CALL, RET, VEL = 0x7F, 0x7E, 0x7D, 0x7B
MAXNOTE = 0x7A                  # pitch indices 1..122 (7B is the velocity op)
BANK_MAX = 16 * 1024
MIDI_STEP_MAX = 64              # bytes in one step's batch (~20 ms at 31,250 baud)
FM_MAX, MIDI_MAX = 6, 8
R_FM, R_SPK, R_MIDI = 1, 2, 4
ROUTES = {"fm": R_FM, "spk": R_SPK, "midi": R_MIDI}
GMON = bytes([0xF0, 0x7E, 0x7F, 0x09, 0x01, 0xF7])


class XmError(Exception):
    pass


def fail(msg):
    raise XmError(msg)


# ---- pitches, durations, chords --------------------------------------------

NOTE_PC = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
QUAL = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10),
        "maj7": (0, 4, 7, 11), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9),
        "sus4": (0, 5, 7), "sus2": (0, 2, 7), "dim": (0, 3, 6), "dim7": (0, 3, 6, 9),
        "aug": (0, 4, 8), "7sus4": (0, 5, 7, 10), "add9": (0, 4, 7, 2), "5": (0, 7)}


def note_of(tok, where):
    """'C4' -> 60, 'n54' -> 54, 'r' -> 0."""
    if tok == "r":
        return 0
    if re.fullmatch(r"n\d{1,3}", tok):
        n = int(tok[1:])
    else:
        n = G.note_midi(tok, where)
    if not 1 <= n <= 127:
        fail(f"{where}: {tok}: MIDI note {n} outside 1..127")
    return n


def parse_pitch_name(s, where):
    """'Bb' -> pitch class."""
    m = re.fullmatch(r"([A-Ga-g])([#b]?)", s)
    if not m:
        fail(f"{where}: {s!r} is not a note name")
    return (NOTE_PC[m.group(1).lower()] + {"": 0, "#": 1, "b": -1}[m.group(2)]) % 12


class Chord:
    def __init__(self, sym, where):
        main, _, bass = sym.partition("/")
        m = re.fullmatch(r"([A-G][#b]?)(.*)", main)
        if not m or m.group(2) not in QUAL:
            fail(f"{where}: chord {sym!r} (qualities: {' '.join(q or 'maj' for q in QUAL)})")
        self.root = parse_pitch_name(m.group(1), where)
        self.pcs = [(self.root + i) % 12 for i in QUAL[m.group(2)]]
        self.bass = parse_pitch_name(bass, where) if bass else self.root
        self.sym = sym

    def fifth(self):
        return self.pcs[2] if len(self.pcs) > 2 else (self.root + 7) % 12


def in_range(pcs, lo, hi):
    return [p for p in range(lo, hi + 1) if p % 12 in pcs]


def dur_ticks(text, wpt, where):
    """A duration token (after ':') -> ticks. 'tN' is ticks."""
    if text.startswith("t") and text[1:].isdigit():
        return int(text[1:])
    t = G.parse_dur(text, where) * wpt
    if t.denominator != 1 or t < 1:
        fail(f"{where}: :{text} is {float(t):.2f} ticks; a duration must be whole ticks "
             f"(change `beat` or the note value)")
    return int(t)


def parse_line(text, where, wpt, bar):
    """Notes -> [('n', note, ticks) | ('v', vel)]. `|` checks bars."""
    ev, cur, pos = [], None, 0
    for tok in text.split():
        if tok == "|":
            if bar and pos % bar:
                fail(f"{where}: `|` at tick {pos}, not on a bar ({bar} ticks)")
            continue
        if re.fullmatch(r"v\d{1,3}", tok):
            v = int(tok[1:])
            if not 1 <= v <= 127:
                fail(f"{where}: {tok}: velocity is 1..127")
            ev.append(("v", v))
            continue
        p, _, d = tok.partition(":")
        if d:
            cur = dur_ticks(d, wpt, where)
        elif cur is None:
            fail(f"{where}: {tok!r} has no duration and none came before it")
        if p == "_":
            last = next((i for i in range(len(ev) - 1, -1, -1) if ev[i][0] == "n"), None)
            if last is None:
                fail(f"{where}: `_` with nothing before it to hold")
            ev[last] = ("n", ev[last][1], ev[last][2] + cur)
        else:
            ev.append(("n", note_of(p, where), cur))
        pos += cur
    return ev, pos


def ev_len(ev):
    return sum(e[2] for e in ev if e[0] == "n")


# ---- the source -------------------------------------------------------------

# General MIDI program -> the MT-32's nearest preset (both 0-based; the MT-32
# list is its own, not GM's): the default of a voice's mt= when it names none
GM2MT = {0: 0, 1: 1, 2: 2, 4: 3, 5: 4, 6: 16, 7: 19, 8: 22, 9: 101, 10: 100, 11: 97,
         12: 104, 13: 104, 14: 102, 16: 8, 19: 12, 20: 12, 21: 15, 24: 59, 25: 60,
         32: 64, 33: 66, 35: 70, 40: 52, 41: 53, 42: 54, 43: 56, 44: 50, 45: 51, 46: 57,
         47: 112, 48: 48, 49: 49, 50: 49, 52: 33, 56: 88, 57: 90, 58: 94, 60: 92, 61: 95,
         64: 78, 65: 79, 66: 80, 68: 84, 69: 85, 70: 86, 71: 82, 72: 74, 73: 72, 74: 76,
         75: 77, 79: 108, 88: 34, 89: 36, 91: 35, 98: 41, 112: 101}


class Voice:
    def __init__(self, name, k, where):
        self.name, self.k, self.where = name, k, where
        self.route = 0
        self.patch = None
        self.fmtl = 0
        self.gm = 0
        self.mt = 0
        self.ch = 0
        self.vel = 100
        self.vol = 100
        self.pan = 64
        self.range = (48, 84)


class Song:
    def __init__(self, path):
        self.path = path
        self.id = None
        self.title = ""
        self.credit = ""
        self.beat = None
        self.bar = None          # ticks
        self.voices = []
        self.grooves = {}
        self.sections = {}
        self.form = []           # ('play', section, {voice: tex}, where) | ('%',)


def parse_song(path):
    s = Song(path)
    lines = []
    for no, raw in enumerate(open(path, encoding="utf-8").read().split("\n"), 1):
        line = G.strip(raw)
        if line:
            lines.append((f"{os.path.basename(path)}:{no}", line))
    i = 0

    def block(i):
        body = []
        while i < len(lines) and lines[i][1] != "end":
            body.append(lines[i])
            i += 1
        if i >= len(lines):
            fail(f"{lines[i - 1][0]}: a block with no `end`")
        return body, i + 1

    while i < len(lines):
        where, line = lines[i]
        w = line.split()
        i += 1
        if w[0] == "song" and len(w) == 2 and re.fullmatch(r"[a-z][a-z0-9_]*", w[1]):
            s.id = w[1]
        elif w[0] == "title":
            s.title = line[5:].strip()
            if not 1 <= len(s.title) <= 32 or not s.title.isascii():
                fail(f"{where}: a title is 1..32 ASCII characters")
        elif w[0] == "credit":
            s.credit = line[6:].strip()
            if not s.credit.isascii() or len(s.credit) > 120:
                fail(f"{where}: a credit is ASCII, 120 characters at most")
        elif w[0] == "beat" and len(w) == 2:
            s.beat = int(w[1])
            if not 2 <= s.beat <= 60:
                fail(f"{where}: beat is 2..60 ticks a quarter note")
        elif w[0] == "time" and len(w) == 2 and re.fullmatch(r"\d+/\d+", w[1]):
            if s.beat is None:
                fail(f"{where}: `beat` before `time`")
            a, b = map(int, w[1].split("/"))
            t = Fraction(a, b) * s.beat * 4
            if t.denominator != 1:
                fail(f"{where}: a bar of {w[1]} is not whole ticks at beat {s.beat}")
            s.bar = int(t)
        elif w[0] == "voice" and len(w) >= 3:
            parse_voice(s, w, where)
        elif w[0] == "groove" and len(w) == 2:
            body, i = block(i)
            if s.beat is None:
                fail(f"{where}: `beat` before a groove")
            ev, n = parse_line(" ".join(b[1] for b in body), where, s.beat * 4, s.bar)
            if not n:
                fail(f"{where}: groove {w[1]} is empty")
            s.grooves[w[1]] = ev
        elif w[0] == "section" and len(w) == 2:
            body, i = block(i)
            parse_section(s, w[1], body, where)
        elif w[0] == "form" and len(w) == 1:
            body, i = block(i)
            parse_form(s, body)
        else:
            fail(f"{where}: unexpected {line!r}")
    for k in ("id", "beat", "bar"):
        if getattr(s, k) is None:
            fail(f"{path}: no `{ {'id': 'song', 'beat': 'beat', 'bar': 'time'}[k] }`")
    if not s.title:
        fail(f"{path}: no title")
    if not s.form:
        fail(f"{path}: no form")
    return s


def parse_voice(s, w, where):
    name = w[1]
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or any(v.name == name for v in s.voices):
        fail(f"{where}: voice name {name!r} (a-z0-9_, once)")
    if len(s.voices) >= NV:
        fail(f"{where}: more than {NV} voices")
    v = Voice(name, len(s.voices), where)
    for kv in w[2:]:
        k, _, val = kv.partition("=")
        if k == "route":
            for r in val.split(","):
                if r not in ROUTES:
                    fail(f"{where}: route {r!r} (fm, spk, midi)")
                v.route |= ROUTES[r]
        elif k == "patch":
            v.patch = val
        elif k == "fmtl":
            v.fmtl = int(val)
        elif k in ("gm", "mt", "ch", "vel", "vol", "pan"):
            n = int(val)
            lim = {"ch": 15, "vel": 127}.get(k, 127)
            if not 0 <= n <= lim or (k == "vel" and n == 0):
                fail(f"{where}: {k}={val} out of range")
            setattr(v, k, n)
        elif k == "range":
            m = re.fullmatch(r"([A-G][#b]?-?\d)-([A-G][#b]?-?\d)", val)
            if not m:
                fail(f"{where}: range=LO-HI, e.g. C4-G5")
            v.range = (G.note_midi(m.group(1), where), G.note_midi(m.group(2), where))
            if v.range[1] - v.range[0] < 11:
                fail(f"{where}: a range must span an octave")
        else:
            fail(f"{where}: voice key {k!r}")
    if not v.route:
        fail(f"{where}: voice {name} has no route")
    if not any(kv.startswith("mt=") for kv in w[2:]):
        v.mt = GM2MT.get(v.gm, v.gm)
    if v.route & R_FM and not v.patch:
        fail(f"{where}: an FM voice needs patch=")
    s.voices.append(v)


def parse_section(s, name, body, where):
    if s.beat is None or s.bar is None:
        fail(f"{where}: `beat` and `time` before a section")
    if name in s.sections:
        fail(f"{where}: section {name} twice")
    sec = {"chords": [], "lines": {}, "len": None, "where": where}
    wpt = s.beat * 4
    for w2, line in body:
        if line.startswith("chords"):
            for bar_txt in line[6:].split("|"):
                toks = bar_txt.split()
                if not toks:
                    continue
                if s.bar % len(toks):
                    fail(f"{w2}: {len(toks)} chords do not split a bar of {s.bar} ticks")
                d = s.bar // len(toks)
                for t in toks:
                    if t == ".":
                        if not sec["chords"]:
                            fail(f"{w2}: `.` with no chord before it")
                        sec["chords"][-1][1] += d
                    else:
                        sec["chords"].append([Chord(t, w2), d])
        else:
            m = re.match(r"([a-z][a-z0-9_]*):\s*(.*)$", line)
            if not m:
                fail(f"{w2}: in a section: `chords ...` or `NAME: notes`")
            ln = sec["lines"].setdefault(m.group(1), [])
            ev, _ = parse_line(m.group(2), w2, wpt, None)
            ln.extend(ev)
    if sec["chords"]:
        sec["len"] = sum(d for _, d in sec["chords"])
    for ln, ev in sec["lines"].items():
        n = ev_len(ev)
        if sec["len"] is None:
            sec["len"] = n
        if n != sec["len"]:
            fail(f"{where}: section {name}: line {ln} is {n} ticks, the section {sec['len']}")
    if not sec["len"]:
        fail(f"{where}: section {name} is empty")
    if sec["len"] % s.bar:
        fail(f"{where}: section {name} is not whole bars")
    s.sections[name] = sec


def parse_form(s, body):
    names = {v.name for v in s.voices}
    for w2, line in body:
        w = line.split()
        if w == ["%"]:
            if any(f[0] == "%" for f in s.form):
                fail(f"{w2}: a second loop point")
            s.form.append(("%",))
            continue
        if w[0] != "play" or len(w) < 2 or w[1] not in s.sections:
            fail(f"{w2}: `play SECTION voice=texture...` or `%`")
        tex = {}
        for kv in w[2:]:
            k, _, val = kv.partition("=")
            if k not in names or not val:
                fail(f"{w2}: {kv!r}: VOICE=TEXTURE, voices {sorted(names)}")
            tex[k] = val
        s.form.append(("play", w[1], tex, w2))


# ---- the textures -----------------------------------------------------------

def tex_parse(t, where):
    parts = t.split("/")
    gen, _, arg = parts[0].partition(":")
    opt = {}
    for o in parts[1:]:
        m = re.fullmatch(r"([a-z]+)(-?\d*)", o)
        if not m:
            fail(f"{where}: texture option /{o}")
        opt[m.group(1)] = int(m.group(2)) if m.group(2) else True
    if gen not in ("-", "rest", "line", "pad", "root", "r5", "walk", "arp", "accent",
                   "loop", "fill"):
        fail(f"{where}: texture {gen!r}")
    return gen, arg, opt


def chord_at(chords, t):
    a = 0
    for c, d in chords:
        if a <= t < a + d:
            return c
        a += d
    return chords[-1][0]


def nearest(cands, target):
    return min(cands, key=lambda p: (abs(p - target), p))


def gen_pad(sec, group, where):
    """group: [(voice, k, opt)] sorted by k (1 = top). -> {voice name: events}."""
    out = {v.name: [] for v, _, _ in group}
    prev = None
    n = len(group)
    for c, d in sec["chords"]:
        best = None
        lo = min(v.range[0] for v, _, _ in group)
        hi = max(v.range[1] for v, _, _ in group)
        cands = in_range(c.pcs, lo, hi)
        for combo in itertools.combinations(cands, n):
            s = sorted(combo, reverse=True)       # top first
            ok = all(group[i][0].range[0] <= s[i] <= group[i][0].range[1] for i in range(n))
            if not ok:
                continue
            spread = s[0] - s[-1]
            if spread > 14:
                continue
            pcs = {p % 12 for p in s}
            score = 0
            if len(c.pcs) >= 2 and c.pcs[1] not in pcs:
                score += 20                        # the third carries the chord
            score += 3 * (n - len(pcs))            # doubled tones
            if prev:
                score += sum(abs(a - b) for a, b in zip(s, prev))
            else:
                mid = sum((v.range[0] + v.range[1]) / 2 for v, _, _ in group) / n
                score += abs(sum(s) / n - mid)
            key = (score, s)
            if best is None or key < best:
                best = key
        if best is None:
            fail(f"{where}: no {n}-note voicing of {c.sym} inside the pad ranges")
        prev = best[1]
        for i, (v, k, opt) in enumerate(group):
            r = opt.get("r")
            p = prev[i]
            if r:
                step = sec["unit"](r)
                t = 0
                while t < d:
                    out[v.name].append(("n", p, min(step, d - t)))
                    t += step
            else:
                out[v.name].append(("n", p, d))
    return out


def gen_bass(sec, v, gen, arg, unit, where):
    ev = []
    lo, hi = v.range
    prev = None
    chords = sec["chords"]
    for ci, (c, d) in enumerate(chords):
        cands = in_range([c.bass], lo, hi)
        b = nearest(cands, prev if prev else lo + 5)
        prev = b
        if gen == "root":
            ev.append(("n", b, d))
        elif gen == "r5":
            step = unit(int(arg) if arg else 4)
            f = [p for p in in_range([c.fifth()], lo, hi)]
            f5 = nearest(f, b + 7) if f else b
            t, k = 0, 0
            while t < d:
                ev.append(("n", b if k % 2 == 0 else f5, min(step, d - t)))
                t += step
                k += 1
        else:                                       # walk
            step = unit(4)
            nxt = chords[ci + 1][0] if ci + 1 < len(chords) else chords[0][0]
            nb = nearest(in_range([nxt.bass], lo, hi), b)
            steps = max(1, d // step)
            tones = [b]
            pool = sorted(set(in_range(c.pcs, lo, hi)))
            for k in range(1, steps):
                if k == steps - 1 and steps > 1:
                    ap = nb - 1 if nb > tones[-1] else nb + 1
                    tones.append(ap if lo <= ap <= hi else nearest(pool, nb))
                else:
                    up = [p for p in pool if p > tones[-1]]
                    tones.append(up[0] if up and up[0] - tones[-1] <= 5 else nearest(pool, tones[-1] - 3))
            t = 0
            for k, p in enumerate(tones):
                dd = step if k < len(tones) - 1 else d - t
                ev.append(("n", p, dd))
                t += dd
    return ev


def gen_arp(sec, v, arg, opt, unit, where):
    step = unit(int(arg) if arg else 8)
    ev = []
    for c, d in sec["chords"]:
        pool = in_range(c.pcs, *v.range)
        if not pool:
            fail(f"{where}: {c.sym} has no tone in {v.name}'s range")
        if opt.get("down"):
            seq = pool[::-1]
        elif opt.get("up"):
            seq = pool
        else:
            seq = pool + pool[-2:0:-1]
        t, k = 0, 0
        while t < d:
            ev.append(("n", seq[k % len(seq)], min(step, d - t)))
            t += step
            k += 1
    return ev


def gen_accent(sec, v, arg, unit, where):
    ln = unit(int(arg) if arg else 4)
    ev = []
    for c, d in sec["chords"]:
        top = max(in_range(c.pcs, *v.range))
        if d > ln:
            ev += [("n", top, ln), ("n", 0, d - ln)]
        else:
            ev.append(("n", top, d))
    return ev


def gen_fill(s, sec, v, src, opt, unit, where):
    """The speaker's arrangement: the line, its long notes and rests broken
    into the chord under them."""
    step = unit(opt.get("a", 8))
    beat = s.beat
    ev, t = [], 0
    lo, hi = v.range
    for e in src:
        if e[0] != "n":
            ev.append(e)
            continue
        _, n, d = e
        head = beat if n else 0
        if d <= beat or (n and d < beat + step):
            ev.append(e)
            t += d
            continue
        if head:
            ev.append(("n", n, head))
        tt = t + head
        anchor = n if n else None
        k = 0
        while tt < t + d:
            c = chord_at(sec["chords"], tt) if sec["chords"] else None
            pool = in_range(c.pcs, lo, hi) if c else []
            if anchor:
                pool = [p for p in pool if anchor - 12 <= p < anchor] or pool
            if not pool:
                ev.append(("n", 0, min(step, t + d - tt)))
            else:
                seq = sorted(pool)[-3:]
                seq = seq[::-1] + seq[1:-1] if len(seq) > 2 else seq[::-1]
                ev.append(("n", seq[k % len(seq)], min(step, t + d - tt)))
            tt += step
            k += 1
        t += d
    return ev


def transform(ev, opt):
    sh = 12 * opt.get("o", 0) + opt.get("t", 0)
    if not sh:
        return ev
    return [(e[0], e[1] + sh if e[1] else 0, e[2]) if e[0] == "n" else e for e in ev]


def render_section(s, sec, play_tex, where):
    """-> {voice name: events} for one play of a section."""
    wpt = s.beat * 4

    def unit(n):
        t = Fraction(wpt, n)
        if t.denominator != 1:
            fail(f"{where}: a 1/{n} note is not whole ticks at beat {s.beat}")
        return int(t)
    sec["unit"] = unit
    out = {}
    pads = []
    for v in s.voices:
        t = play_tex.get(v.name, "-")
        gen, arg, opt = tex_parse(t, where)
        need_ch = gen in ("pad", "root", "r5", "walk", "arp", "accent")
        if need_ch and not sec["chords"]:
            fail(f"{where}: {v.name}={t} needs the section's chords")
        if gen in ("-", "rest"):
            ev = [("n", 0, sec["len"])]
        elif gen == "line":
            ln = arg or v.name
            if ln not in sec["lines"]:
                fail(f"{where}: section has no line {ln!r} for {v.name}")
            ev = list(sec["lines"][ln])
        elif gen == "pad":
            pads.append((v, int(arg or 1), opt))
            continue
        elif gen in ("root", "r5", "walk"):
            ev = gen_bass(sec, v, gen, arg, unit, where)
        elif gen == "arp":
            ev = gen_arp(sec, v, arg, opt, unit, where)
        elif gen == "accent":
            ev = gen_accent(sec, v, arg, unit, where)
        elif gen == "loop":
            if arg not in s.grooves:
                fail(f"{where}: no groove {arg!r}")
            g = s.grooves[arg]
            ev, n = [], 0
            while n < sec["len"]:
                for e in g:
                    if e[0] == "n":
                        d = min(e[2], sec["len"] - n)
                        if d <= 0:
                            break
                        ev.append(("n", e[1], d))
                        n += d
                    else:
                        ev.append(e)
        elif gen == "fill":
            ln = arg or "mel"
            if ln not in sec["lines"]:
                fail(f"{where}: section has no line {ln!r} for {v.name}")
            ev = gen_fill(s, sec, v, sec["lines"][ln], opt, unit, where)
        ev = transform(ev, opt)
        if "v" in opt:
            ev = [("v", opt["v"])] + ev
        out[v.name] = ev
    if pads:
        pads.sort(key=lambda x: x[1])
        res = gen_pad(sec, pads, where)
        for v, k, opt in pads:
            ev = transform(res[v.name], opt)
            if "v" in opt:
                ev = [("v", opt["v"])] + ev
            out[v.name] = ev
    for name, ev in out.items():
        if ev_len(ev) != sec["len"]:
            fail(f"{where}: {name}'s texture is {ev_len(ev)} ticks, the section {sec['len']}")
    return out


def tidy(ev):
    """Merge rests, split notes past 255 ticks, drop a velocity that changes
    nothing; -> (events, splits)."""
    out, splits = [], 0
    for e in ev:
        if e[0] == "n" and e[2] == 0:
            continue
        if e[0] == "n" and e[1] == 0 and out and out[-1][0] == "n" and out[-1][1] == 0:
            out[-1] = ("n", 0, out[-1][2] + e[2])
            continue
        out.append(e)
    res = []
    for e in out:
        if e[0] == "n" and e[2] > 255:
            d = e[2]
            first = True
            while d > 0:
                c = min(255, d)
                res.append(("n", e[1] if first or not e[1] else e[1], c))
                if not first and e[1]:
                    splits += 1
                first = False
                d -= c
        else:
            res.append(e)
    return res, splits


def compile_song(s):
    """-> dict: voices' segments [(events, is_loop_start)], length, loop tick."""
    segs = {v.name: [] for v in s.voices}
    tex = {}
    t = 0
    loop_t = None
    for f in s.form:
        if f[0] == "%":
            loop_t = t
            for v in s.voices:
                segs[v.name].append("%")
            continue
        _, secname, ptex, where = f
        tex.update(ptex)
        sec = s.sections[secname]
        r = render_section(s, sec, tex, where)
        for v in s.voices:
            segs[v.name].append(r[v.name])
        t += sec["len"]
    return {"segs": segs, "ticks": t, "loop": loop_t or 0}


# ---- the bank ----------------------------------------------------------------

def load_patches(path):
    pats = {}
    for kind, name, args, lines, where in G.blocks(path):
        if kind != "patch":
            fail(f"{where}: only patch blocks in {os.path.basename(path)}")
        pats[name] = G.parse_patch(name, lines)
    return pats


def patch_tl(p, add):
    """The patch with its carrier (and an additive modulator) quieter by add
    steps of 0.75 dB."""
    if not add:
        return p
    b = bytearray(p)
    b[6] = (b[6] & 0xC0) | min(63, (b[6] & 0x3F) + add)
    if p[10] & 1:
        b[1] = (b[1] & 0xC0) | min(63, (b[1] & 0x3F) + add)
    return bytes(b)


def song_files(d):
    fs = sorted(glob.glob(os.path.join(d, "[0-9][0-9]-*.xms")))
    if not fs:
        fail(f"{d}: no NN-name.xms songs")
    return fs


def load(d):
    songs = [parse_song(p) for p in song_files(d)]
    ids = [s.id for s in songs]
    if len(set(ids)) != len(ids):
        fail("two songs share an id")
    patches = load_patches(os.path.join(d, "patches.txt"))
    for s in songs:
        s.comp = compile_song(s)
        for v in s.voices:
            if v.route & R_FM and v.patch not in patches:
                fail(f"{v.where}: no patch {v.patch!r} in patches.txt")
    return songs, patches


def encode(ev, nidx):
    """events -> stream bytes; the first note carries its duration."""
    out = bytearray()
    cur = None
    for e in ev:
        if e[0] == "v":
            out += bytes([VEL, e[1]])
            continue
        _, n, t = e
        i = nidx[n] if n else 0
        if t != cur:
            out += bytes([0x80 | i, t])
            cur = t
        else:
            out.append(i)
    return out


def build_bank(songs, patches):
    """-> (bytes, report)."""
    notes = set()
    report = {"splits": 0, "songs": []}
    voice_events = []            # per song, per voice: list of segments (tidied) and '%'
    for s in songs:
        if len(s.voices) > NV:
            fail(f"{s.path}: {len(s.voices)} voices")
        fm = [v for v in s.voices if v.route & R_FM]
        mi = [v for v in s.voices if v.route & R_MIDI]
        sp = [v for v in s.voices if v.route & R_SPK]
        if len(fm) > FM_MAX:
            fail(f"{s.path}: {len(fm)} FM voices, at most {FM_MAX}")
        if len(mi) > MIDI_MAX:
            fail(f"{s.path}: {len(mi)} MIDI voices")
        if len(sp) != 1:
            fail(f"{s.path}: {len(sp)} speaker voices; exactly one")
        if not fm or not mi:
            fail(f"{s.path}: needs at least one FM and one MIDI voice")
        chans = {}
        for v in mi:
            if v.ch in chans and (chans[v.ch].gm, chans[v.ch].mt, chans[v.ch].vol, chans[v.ch].pan) \
                    != (v.gm, v.mt, v.vol, v.pan):
                fail(f"{v.where}: channel {v.ch} shared with {chans[v.ch].name} "
                     f"but its program/volume/pan differ")
            chans.setdefault(v.ch, v)
        per = []
        for v in s.voices:
            segs = []
            for seg in s.comp["segs"][v.name]:
                if seg == "%":
                    segs.append("%")
                    continue
                t, sp_ = tidy(seg)
                report["splits"] += sp_
                segs.append(t)
                notes.update(e[1] for e in t if e[0] == "n" and e[1])
            per.append(segs)
        sp_ev = [e for seg in per[s.voices.index(sp[0])] if seg != "%" for e in seg if e[0] == "n"]
        if not any(e[1] for e in sp_ev):
            fail(f"{s.path}: the speaker voice never sounds")
        voice_events.append(per)
    nl = sorted(notes)
    if len(nl) > MAXNOTE:
        fail(f"{len(nl)} distinct notes, at most {MAXNOTE}")
    nidx = {n: i + 1 for i, n in enumerate(nl)}
    hz = [G.midi_hz(n) for n in nl]
    for n, h in zip(nl, hz):
        if not G.HZ_LO <= h <= G.HZ_HI:
            fail(f"note {n} is {h} Hz, outside {G.HZ_LO}..{G.HZ_HI}")
    # patterns: a segment used twice or more anywhere, worth more than its call
    count = {}
    for per in voice_events:
        for segs in per:
            prev = None
            for seg in segs:
                if seg == "%":
                    prev = None
                    continue
                key = tuple(seg)
                if key != prev:
                    count[key] = count.get(key, 0) + 1
                else:
                    count[key] = count.get(key, 0) + 1
                prev = key
    patterns = {}
    for key, c in count.items():
        if c >= 2 and len(encode(list(key), nidx)) + 1 > 4:
            patterns[key] = None
    # the patches each song's FM voices use
    plist = []
    for s in songs:
        for v in s.voices:
            if v.route & R_FM:
                p = patch_tl(patches[v.patch], v.fmtl)
                if p not in plist:
                    plist.append(p)
    head = 12 + len(songs) * (NV * 6 + 2)
    body = bytearray()
    fixes = []
    recs = []
    for s, per in zip(songs, voice_events):
        vrec = []
        for k in range(NV):
            if k >= len(s.voices):
                vrec.append((0, 0, 0, 0))
                continue
            v = s.voices[k]
            segs = per[k]
            start = head + len(body)
            loop = start
            stream = bytearray()
            prev = None
            run = 0
            pieces = []      # (kind, key or bytes)
            has_v = any(e[0] == "v" for seg in segs if seg != "%" for e in seg)
            vstate = v.vel
            loop_seen = False
            for seg in segs:
                if seg == "%":
                    pieces.append(("%", None))
                    loop_seen = True
                    if has_v:       # the loop comes back with the end's velocity
                        pieces.append(("ev", [("v", vstate)]))
                    continue
                if not loop_seen:
                    for e in seg:
                        if e[0] == "v":
                            vstate = e[1]
                key = tuple(seg)
                if key in patterns:
                    if pieces and pieces[-1][0] == "call" and pieces[-1][1] == key and pieces[-1][2] < 255:
                        pieces[-1] = ("call", key, pieces[-1][2] + 1)
                    else:
                        pieces.append(("call", key, 1))
                else:
                    pieces.append(("ev", list(seg)))
            if has_v and not loop_seen:
                pieces.insert(0, ("ev", [("v", v.vel)]))
            # encode with the duration state: explicit after a call and at
            # the start and the loop point
            cur_inline = []
            for pc in pieces:
                if pc[0] == "ev":
                    cur_inline += pc[1]
                    continue
                if cur_inline:
                    stream += encode(cur_inline, nidx)
                    cur_inline = []
                if pc[0] == "%":
                    loop = start + len(stream)
                    continue
                stream += bytes([CALL, 0, 0, pc[2]])
                fixes.append((start + len(stream) - 3, pc[1]))
            if cur_inline:
                stream += encode(cur_inline, nidx)
            stream.append(END)
            body += stream
            pi = plist.index(patch_tl(patches[v.patch], v.fmtl)) if v.route & R_FM else 0
            vrec.append((start, loop, pi, v.route))
        recs.append(vrec)
    patoff = {}
    for key in patterns:
        if not any(f[1] == key for f in fixes):
            continue
        patoff[key] = head + len(body)
        body += encode(list(key), nidx) + bytes([RET])
    hz_off = head + len(body)
    for h in hz:
        body += struct.pack("<H", h)
    note_off = head + len(body)
    body += bytes(nl)
    patch_off = head + len(body)
    for p in plist:
        body += p
    midi_offs = []
    blocks = {}
    for s in songs:
        blk = bytearray()
        for k in range(NV):
            if k < len(s.voices):
                v = s.voices[k]
                blk += bytes([v.ch, v.gm, v.mt, v.vel, v.vol, v.pan])
            else:
                blk += bytes(6)
        blk = bytes(blk)
        if blk not in blocks:
            blocks[blk] = head + len(body)
            body += blk
        midi_offs.append(blocks[blk])
    rec = bytearray(b"GM" + bytes([2, len(songs)]) + struct.pack("<HHH", hz_off, patch_off, note_off)
                    + bytes([NV, 0]))
    for vrec, mo in zip(recs, midi_offs):
        for st, lp, pi, rt in vrec:
            rec += struct.pack("<HHBB", st, lp, pi, rt)
        rec += struct.pack("<H", mo)
    assert len(rec) == head
    rec += body
    for pos, key in fixes:
        struct.pack_into("<H", rec, pos, patoff[key])
    if len(rec) > BANK_MAX:
        fail(f"the bank is {len(rec)} bytes, at most {BANK_MAX}")
    report.update({"notes": len(nl), "patches": len(plist), "patterns": len(patoff),
                   "bytes": len(rec)})
    return bytes(rec), report


# ---- the reader and the player: the reference for gkmus.inc's GKM_V2 -------

class Bank:
    def __init__(self, rec):
        if rec[:3] != b"GM\x02":
            fail("not a v2 song bank")
        self.rec = rec
        self.n = rec[3]
        self.hz_off, self.patch_off, self.note_off = struct.unpack_from("<HHH", rec, 4)
        self.nv = rec[10]

    def srec(self, i):
        return 12 + i * (self.nv * 6 + 2)

    def voices(self, i):
        o = self.srec(i)
        return [struct.unpack_from("<HHBB", self.rec, o + 6 * k) for k in range(self.nv)]

    def midi(self, i):
        o = struct.unpack_from("<H", self.rec, self.srec(i) + self.nv * 6)[0]
        return [tuple(self.rec[o + 6 * k:o + 6 * k + 6]) for k in range(self.nv)] if o else None

    def hz(self, n):
        return struct.unpack_from("<H", self.rec, self.hz_off + 2 * (n - 1))[0]

    def note(self, n):
        return self.rec[self.note_off + n - 1]

    def patch(self, i):
        return self.rec[self.patch_off + 11 * i: self.patch_off + 11 * i + 11]


RT_FM, RT_SPK, RT_MIDI = 1, 2, 3


class Player:
    """gkmus.inc's second player, decision for decision, minus the driver:
    route is fixed (acquire always succeeds). Output lists:
      fm   [(tick, voice, 'off'|'on', hz)]
      spk  [(tick, hz, lease)]
      midi [(tick, bytes)] one entry per SNDV_MIDW batch."""

    def __init__(self, bank, song, loop, route, mt32=False):
        self.b, self.loop, self.rt, self.mt32 = bank, loop, route, mt32
        r = bank.rec
        self.V = []
        mid = bank.midi(song)
        for k, (st, lp, pi, rm) in enumerate(bank.voices(song)):
            self.V.append({"ptr": st, "rem": 0, "loop": lp, "ret": 0, "pst": 0, "cnt": 0,
                           "dur": 0, "vel": mid[k][3] if mid else 100,
                           "out": rm & (1 << (route - 1)), "mnote": 0,
                           "mch": 0, "patch": pi})
        self.fm, self.spk, self.midi = [], [], []
        self.batch = bytearray()
        self.mrs = 0
        self.tick = 0
        self.playing = True
        if route == RT_MIDI:
            if not mt32:
                self.batch += GMON
            for k, v in enumerate(self.V):
                if not v["out"]:
                    continue
                ch, gm, mt, vel, vol, pan = mid[k]
                v["mch"] = ch & 15
                self.stat(0xC0 | v["mch"])
                self.batch.append(mt if mt32 else gm)
                self.stat(0xB0 | v["mch"])
                self.batch += bytes([7, vol, 10, pan])
            self.flush()
        _ = r

    def stat(self, s):
        if s != self.mrs:
            self.mrs = s
            self.batch.append(s)

    def flush(self):
        self.mrs = 0
        if self.batch:
            self.midi.append((self.tick, bytes(self.batch)))
            self.batch = bytearray()

    def step(self, el):
        if not self.playing:
            return
        r = self.b.rec
        for k, v in enumerate(self.V):
            si = v["ptr"]
            if not si:
                continue
            v["rem"] -= el
            pend = None
            guard = 0
            while v["rem"] <= 0:
                guard += 1
                if guard > 100000:
                    fail("a stream spins")
                b = r[si]
                si += 1
                op = b & 0x7F
                if op == VEL:
                    v["vel"] = r[si]
                    si += 1
                    continue
                if op == RET:
                    v["cnt"] -= 1
                    si = v["pst"] if v["cnt"] else v["ret"]
                    continue
                if op == CALL:
                    v["pst"] = struct.unpack_from("<H", r, si)[0]
                    v["cnt"] = r[si + 2]
                    v["ret"] = si + 3
                    si = v["pst"]
                    continue
                if op > VEL:                       # END (and 7C)
                    if self.loop:
                        si = v["loop"]
                        continue
                    si = 0
                    pend = 0
                    break
                if b & 0x80:
                    v["dur"] = r[si]
                    si += 1
                pend = op
                v["rem"] += v["dur"]
            v["ptr"] = si
            if pend is not None:
                self.out(k, v, pend)
        if self.rt == RT_MIDI:
            self.flush()
        if not any(v["ptr"] for v in self.V):
            self.release()
            self.playing = False

    def out(self, k, v, n):
        if not v["out"]:
            return
        if self.rt == RT_FM:
            hz = self.b.hz(n) if n else 0
            self.fm.append((self.tick, k, "off", 0))
            if hz:
                self.fm.append((self.tick, k, "on", hz))
        elif self.rt == RT_SPK:
            if n:
                c = v["rem"]
                self.spk.append((self.tick, self.b.hz(n), c - 1 if c > 2 else c))
        else:
            if v["mnote"]:
                self.stat(0x90 | v["mch"])
                self.batch += bytes([v["mnote"], 0])
                v["mnote"] = 0
            if n:
                self.stat(0x90 | v["mch"])
                v["mnote"] = self.b.note(n)
                self.batch += bytes([v["mnote"], v["vel"]])

    def release(self):
        if self.rt != RT_MIDI:
            return
        used = 0
        for v in self.V:
            if v["out"]:
                used |= 1 << v["mch"]
                if v["mnote"]:
                    self.stat(0x90 | v["mch"])
                    self.batch += bytes([v["mnote"], 0])
                    v["mnote"] = 0
        for ch in range(16):
            if used >> ch & 1:
                self.stat(0xB0 | ch)
                self.batch += bytes([0x40, 0, 0x7B, 0])
        self.flush()

    def run(self, ticks):
        self.step(0)
        for t in range(1, ticks + 1):
            if not self.playing:
                break
            self.tick = t
            self.step(1)
        return self


def song_ticks(bank, i):
    """A song's length and loop tick, measured by playing it once."""
    p = Player(bank, i, False, RT_FM)
    p.run(200000)
    st = bank.voices(i)
    lp = [l - s for s, l, _, _ in st if s]
    return p.tick, lp


def budgets(bank, songs):
    """Run each song over a pass and its loop on every route: worst MIDI
    bytes a step, FM key events a step, the speaker voice. -> list of rows."""
    rows = []
    for i, s in enumerate(songs):
        L = s.comp["ticks"]
        ticks = L + (L - s.comp["loop"])
        m = Player(bank, i, True, RT_MIDI).run(ticks)
        setup = m.midi[0][1] if m.midi and m.midi[0][0] == 0 else b""
        steps = m.midi[1:] if setup else m.midi
        worst = max((len(b) for _, b in steps), default=0)
        f = Player(bank, i, True, RT_FM).run(ticks)
        per = {}
        for t, k, kind, _ in f.fm:
            per[t] = per.get(t, 0) + 1
        sp = Player(bank, i, True, RT_SPK).run(ticks)
        mo = Player(bank, i, False, RT_MIDI).run(L + 2)
        held = {}
        for _, b in mo.midi:
            held = scan_held(b, held)
        rows.append({"song": s.id, "ticks": L, "secs": L / TICK_HZ, "loop": s.comp["loop"],
                     "midi_setup": len(setup), "midi_step_max": worst,
                     "midi_bytes_s": sum(len(b) for _, b in steps) / (ticks / TICK_HZ),
                     "fm_events_max": max(per.values(), default=0),
                     "spk_notes": len(sp.spk), "held_at_end": sum(len(v) for v in held.values())})
        if worst > MIDI_STEP_MAX:
            fail(f"{s.id}: a MIDI step of {worst} bytes, at most {MIDI_STEP_MAX}")
        if rows[-1]["held_at_end"]:
            fail(f"{s.id}: notes still held when the song ends")
    return rows


def scan_held(b, held):
    """MIDI bytes (running status) -> the set of held (channel, note)."""
    i, st = 0, 0
    while i < len(b):
        if b[i] == 0xF0:
            i = b.index(0xF7, i) + 1
            st = 0
            continue
        if b[i] & 0x80:
            st = b[i]
            i += 1
        n = 1 if st & 0xF0 in (0xC0, 0xD0) else 2
        d = b[i:i + n]
        i += n
        ch = st & 15
        if st & 0xF0 == 0x90 and d[1]:
            held.setdefault(ch, set()).add(d[0])
        elif st & 0xF0 in (0x80, 0x90):
            held.get(ch, set()).discard(d[0])
        elif st & 0xF0 == 0xB0 and d[0] in (0x7B, 0x78):
            held[ch] = set()
    return {c: v for c, v in held.items() if v}


# ---- SMF out ------------------------------------------------------------------

def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def split_msgs(b):
    """A batch's bytes (running status) -> full messages."""
    out, i, st = [], 0, 0
    while i < len(b):
        if b[i] == 0xF0:
            j = b.index(0xF7, i) + 1
            out.append(bytes(b[i:j]))
            i, st = j, 0
            continue
        if b[i] & 0x80:
            st = b[i]
            i += 1
        n = 1 if st & 0xF0 in (0xC0, 0xD0) else 2
        out.append(bytes([st]) + bytes(b[i:i + n]))
        i += n
    return out


def export_smf(bank, songs, i, mt32=False, loop_passes=0):
    """The MIDI route's stream, played once, as a type-0 SMF whose division is
    the song's beat, so one SMF tick is one OS tick."""
    s = songs[i]
    p = Player(bank, i, False, RT_MIDI, mt32).run(s.comp["ticks"] + 2)
    tempo = int(round(s.beat * 1e6 / TICK_HZ))
    trk = bytearray()
    title = (s.title + " - " + (s.credit or "")).encode("ascii")[:200]
    trk += vlq(0) + b"\xFF\x03" + vlq(len(s.title)) + s.title.encode("ascii")
    trk += vlq(0) + b"\xFF\x02" + vlq(len(title)) + title
    trk += vlq(0) + b"\xFF\x51\x03" + tempo.to_bytes(3, "big")
    last = 0
    for t, b in p.midi:
        for msg in split_msgs(b):
            trk += vlq(t - last)
            last = t
            if msg[0] == 0xF0:
                trk += b"\xF0" + vlq(len(msg) - 1) + msg[1:]
            else:
                trk += msg
    trk += vlq(0) + b"\xFF\x2F\x00"
    return (b"MThd" + struct.pack(">IHHH", 6, 0, 1, s.beat) + b"MTrk" + struct.pack(">I", len(trk))
            + bytes(trk))


def wire(bank, songs, i, ticks=None, mt32=False):
    s = songs[i]
    p = Player(bank, i, True, RT_MIDI, mt32).run(ticks or s.comp["ticks"])
    return [{"tick": t, "bytes": b.hex()} for t, b in p.midi]


# ---- SMF in -------------------------------------------------------------------

CHORD_TEMPLATES = [("", (0, 4, 7)), ("m", (0, 3, 7)), ("7", (0, 4, 7, 10)), ("m7", (0, 3, 7, 10)),
                   ("dim", (0, 3, 6)), ("sus4", (0, 5, 7))]
PC_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def detect_chord(weights, bass_pc, prev):
    """weights: pitch class -> sounding ticks in the window. -> a symbol."""
    if not sum(weights.values()):
        return prev
    best = None
    for root in range(12):
        for q, iv in CHORD_TEMPLATES:
            pcs = {(root + i) % 12 for i in iv}
            sc = sum(w for pc, w in weights.items() if pc in pcs) \
                - 0.6 * sum(w for pc, w in weights.items() if pc not in pcs)
            sc -= 0.15 * len(iv) * max(weights.values()) if len(iv) > 3 else 0
            if q in ("sus4", "dim"):
                sc -= 0.2 * max(weights.values())
            if bass_pc == root:
                sc += 0.25 * max(weights.values())
            if prev and prev == PC_NAMES[root] + q:
                sc += 0.05 * max(weights.values())
            if best is None or sc > best[0]:
                best = (sc, PC_NAMES[root] + q)
    return best[1]


def import_smf(data, beat, nvoices=7, name="imported", fit=True, time_sig=(4, 4), bars=4,
               pickup=None):
    """An SMF -> .xms text with explicit lines, and a report. Format 0/1 and
    the tempo map (os88midi.read_smf's rules: SMPTE and format 2 refused);
    note-on velocity 0 is a note-off; the sustain pedal folds into
    durations; SysEx, aftertouch, pitch bend and other controllers are
    dropped and counted; each channel is split into monophonic voices,
    greedily, and the voices ordered from the highest; notes past the voice
    count are dropped and counted.

    TIME: every event's SECONDS come from the file's tempo map. fit=False
    puts seconds on the OS tick grid as they are (the file's own tempo);
    fit=True (the default) scales every second by one factor so the file's
    FIRST tempo lands on `beat` ticks a quarter - an even grid for the
    music, the file's later tempo changes (a final ritardando) kept in
    proportion; the report says the factor and the tempo it plays at.
    Sections of `bars` bars each, with a chord a beat guessed from what
    sounds (for the speaker's fill and the bells), so a later edit can
    re-form the piece and identical passages become patterns."""
    import os88midi as M
    fmt, div, tracks = M.read_smf(data)
    merged = []
    for ti, ev in enumerate(tracks):
        for seq, (tick, kind, pl) in enumerate(ev):
            merged.append((tick, ti, seq, kind, pl))
    merged.sort()
    tempo, last_tick, secs = 500000, 0, 0.0
    first_tempo, tempos = None, []
    on, notes = {}, []
    drop = {"sysex/other meta": 0, "aftertouch": 0, "bend": 0, "cc (not 64)": 0}
    sustain, sus_held, progs = {}, {}, {}
    for tick, ti, seq, kind, pl in merged:
        secs += (tick - last_tick) * tempo / (div * 1e6)
        last_tick = tick
        if kind == "meta":
            if pl[0] == 0x51 and len(pl[1]) == 3:
                tempo = int.from_bytes(pl[1], "big")
                tempos.append((round(secs, 3), round(60e6 / tempo, 2)))
                if first_tempo is None:
                    first_tempo = tempo
            elif pl[0] not in (0x2F, 0x03, 0x02, 0x01, 0x58, 0x59):
                drop["sysex/other meta"] += 1
            continue
        st, d = pl
        ch, typ = st & 15, st & 0xF0
        if typ == 0x90 and d[1]:
            on[(ch, d[0])] = (secs, d[1])
        elif typ in (0x80, 0x90):
            if (ch, d[0]) in on:
                if sustain.get(ch):
                    sus_held.setdefault(ch, []).append((d[0], on.pop((ch, d[0]))))
                else:
                    s0, v = on.pop((ch, d[0]))
                    notes.append((s0, secs, ch, d[0], v))
        elif typ == 0xB0 and d[0] == 64:
            sustain[ch] = d[1] >= 64
            if not sustain[ch]:
                for n, (s0, v) in sus_held.pop(ch, []):
                    notes.append((s0, secs, ch, n, v))
        elif typ == 0xC0:
            progs.setdefault(ch, d[0])
        elif typ in (0xA0, 0xD0):
            drop["aftertouch"] += 1
        elif typ == 0xE0:
            drop["bend"] += 1
        elif typ == 0xB0:
            drop["cc (not 64)"] += 1
    for (ch, n), (s0, v) in on.items():
        notes.append((s0, secs, ch, n, v))
    for ch, held in sus_held.items():
        for n, (s0, v) in held:
            notes.append((s0, secs, ch, n, v))
    notes.sort()
    first_tempo = first_tempo or 500000
    scale = (beat * 60e6 / first_tempo / 60.0) / TICK_HZ if fit else 1.0
    tk = lambda x: x * TICK_HZ * scale
    q = lambda x: int(round(tk(x)))
    err = [abs(tk(x) - q(x)) for n in notes for x in n[:2]]
    # each channel's chords: how many voices it needs, and how many it gets
    # (the most polyphonic channel gives one up until the total fits; a chord
    # with more notes than its channel's voices keeps its outer notes)
    qn = [(q(s0), max(q(s0) + 1, q(s1)), ch, n, v) for s0, s1, ch, n, v in notes]
    need = {}
    for a, b, ch, n, v in qn:
        live = sum(1 for a2, b2, c2, _, _ in qn if c2 == ch and a2 <= a < b2)
        need[ch] = max(need.get(ch, 0), live)
    cap = dict(need)
    while sum(cap.values()) > nvoices:
        ch = max(cap, key=lambda c: (cap[c], c))
        if cap[ch] <= 1:
            break
        cap[ch] -= 1
    voices, dropped = [], 0
    byon = {}
    for a, b, ch, n, v in qn:
        byon.setdefault((a, ch), []).append((a, b, ch, n, v))
    for key in sorted(byon):
        grp = sorted(byon[key], key=lambda e: -e[3])
        a, ch = key
        mine = [vc for vc in voices if vc["ch"] == ch]
        free = [vc for vc in mine if vc["end"] <= a] + \
            [None] * max(0, cap[ch] - len(mine))
        if len(grp) > len(free):
            keep = [grp[0], grp[-1]] + grp[1:-1]
            dropped += len(grp) - len(free)
            grp = sorted(keep[:len(free)], key=lambda e: -e[3])
        free_v = sorted([vc for vc in free if vc], key=lambda vc: -vc["ev"][-1][2])
        for e in grp:
            if free_v:
                vc = free_v.pop(0)
                vc["ev"].append(e[:2] + e[3:])
                vc["end"] = e[1]
            else:
                voices.append({"ch": ch, "end": e[1], "ev": [e[:2] + e[3:]]})
    voices.sort(key=lambda vc: -sum(e[2] for e in vc["ev"]) / len(vc["ev"]))
    # legato: a note ending a little before its voice's next one holds to it
    # (a performance's gate is not worth a rest event on an XT)
    snapped = 0
    gap = max(1, beat // 4)
    for vc in voices:
        ev = vc["ev"]
        for i in range(len(ev) - 1):
            a, b, n, v = ev[i]
            if 0 < ev[i + 1][0] - b <= gap:
                ev[i] = (a, ev[i + 1][0], n, v)
                snapped += 1
            elif ev[i + 1][0] < b:
                ev[i] = (a, ev[i + 1][0], n, v)
        vc["end"] = ev[-1][1]
    bar = beat * 4 * time_sig[0] // time_sig[1]
    # the pickup: shift so the most weight of onsets falls on downbeats
    best = (None, 0)
    step = max(1, beat // 2)
    for sh in range(0, bar, step):
        sc = sum(b - a for vc in voices for a, b, n, v in vc["ev"] if (a + sh) % bar == 0)
        if best[0] is None or sc > best[0]:
            best = (sc, sh)
    shift = best[1] if pickup is None else int(round(pickup * beat))
    for vc in voices:
        vc["ev"] = [(a + shift, b + shift, n, v) for a, b, n, v in vc["ev"]]
        vc["end"] += shift
    total = max((vc["end"] for vc in voices), default=0)
    total = -(-total // (bar * bars)) * bar * bars
    # chords: a beat at a time, from every note sounding in it
    unit = beat * 4 // time_sig[1]
    chords, prev = [], None
    for t in range(0, total, unit):
        w, lo = {}, None
        for vc in voices:
            for a, b, n, v in vc["ev"]:
                ov = min(b, t + unit) - max(a, t)
                if ov > 0:
                    w[n % 12] = w.get(n % 12, 0) + ov
                    lo = n if lo is None or n < lo else lo
        prev = detect_chord(w, lo % 12 if lo is not None else None, prev) or "C"
        chords.append(prev)
    out = [f"# imported by os88xmmus.py import-smf: {len(notes)} notes in {len(voices)} voices, "
           f"{dropped} dropped; time x{scale:.4f} ({60 * TICK_HZ / beat:.1f} BPM a quarter)",
           f"song {name}", f"title {name[:24]}", "credit (fill in the provenance)",
           f"beat {beat}", f"time {time_sig[0]}/{time_sig[1]}"]
    for k, vc in enumerate(voices):
        out.append(f"voice v{k + 1} route=midi gm={progs.get(vc['ch'], 0)} mt={progs.get(vc['ch'], 0)} "
                   f"ch={vc['ch']} vel=100 vol=100 pan=64")
    lines = []
    for vc in voices:
        toks, t, lastv = [], 0, None
        cells = []
        for a, b, n, v in vc["ev"]:
            if a > t:
                cells.append((t, a, 0, None))
            cells.append((a, b, n, v))
            t = b
        if t < total:
            cells.append((t, total, 0, None))
        lines.append(cells)
    nsec = total // (bar * bars)
    restruck = 0
    for si in range(nsec):
        a0, a1 = si * bar * bars, (si + 1) * bar * bars
        out.append(f"section s{si + 1}")
        cs = chords[a0 // unit:a1 // unit]
        per = bar // unit
        bl = []
        for b in range(bars):
            row = cs[b * per:(b + 1) * per]
            bl.append(" ".join(c if i == 0 or c != row[i - 1] else "." for i, c in enumerate(row)))
        out.append("  chords " + " | ".join(bl))
        for k, cells in enumerate(lines):
            toks, lastv = [], None
            for a, b, n, v in cells:
                a2, b2 = max(a, a0), min(b, a1)
                if b2 <= a2:
                    continue
                if n:
                    vq = min(127, max(8, (v + 8) // 16 * 16 - 1))   # 16 steps
                    if lastv is None or abs(vq - lastv) >= 16:
                        toks.append(f"v{vq}")
                        lastv = vq
                if n and a < a0:
                    restruck += 1               # a note across a section line
                toks.append((f"n{n}" if n else "r") + f":t{b2 - a2}")
            out.append(f"  v{k + 1}: " + " ".join(toks))
        out.append("end")
    out.append("form")
    first = " ".join(f"v{k + 1}=line" for k in range(len(voices)))
    for si in range(nsec):
        out.append(f"  play s{si + 1}" + (" " + first if si == 0 else ""))
    out.append("end")
    rep = {"format": fmt, "division": div, "tracks": len(tracks), "notes": len(notes),
           "voices": len(voices), "dropped_notes": dropped, "dropped_events": drop,
           "tempo_map_bpm": tempos, "time_scale": round(scale, 5),
           "plays_at_bpm": round(60 * TICK_HZ / beat, 2) if fit else round(60e6 / first_tempo, 2),
           "restruck_at_section_lines": restruck, "legato_snapped": snapped,
           "pickup_shift_ticks": shift, "voices_per_channel": cap, "channel_polyphony": need,
           "quant_err_ticks_max": round(max(err, default=0), 3),
           "quant_err_ticks_mean": round((sum(err) / len(err)) if err else 0, 3),
           "file_secs": round(secs, 2), "ticks": total, "secs": round(total / TICK_HZ, 1),
           "programs": progs}
    return "\n".join(out) + "\n", rep


# ---- previews -------------------------------------------------------------------

def render(bank, songs, i, route, secs=None, rate=22050):
    import numpy as np
    s = songs[i]
    ticks = int((secs * TICK_HZ) if secs else s.comp["ticks"]) + 1
    spt = rate / TICK_HZ
    total = int((ticks + 12) * spt)
    mix = np.zeros(total)
    stems = {}
    if route == "spk":
        p = Player(bank, i, False, RT_SPK).run(ticks)
        cur_end = 0
        evs = p.spk
        for j, (t, hz, lease) in enumerate(evs):
            s0 = int(t * spt)
            nxt = int(evs[j + 1][0] * spt) if j + 1 < len(evs) else total
            n = min(int(lease * spt), nxt - s0, total - s0)
            ph = np.arange(n) * hz / rate
            mix[s0:s0 + n] = 0.25 * np.where((ph % 1) < 0.5, 1.0, -1.0)
            cur_end = s0 + n
        _ = cur_end
        return mix, rate, {"spk": float(np.sqrt(np.mean(mix ** 2)))}
    p = Player(bank, i, False, RT_FM).run(ticks)
    vo = bank.voices(i)
    by = {}
    for t, k, kind, hz in p.fm:
        by.setdefault(k, []).append((t, kind, hz))
    for k, evs in by.items():
        stem = np.zeros(total)
        patch = bank.patch(vo[k][2])
        ons = [(t, hz) for t, kind, hz in evs if kind == "on"]
        offs = sorted(t for t, kind, _ in evs if kind == "off")
        for t, hz in ons:
            nxt = next((o for o in offs if o > t), ticks)
            s0 = int(t * spt)
            keyoff = int((nxt - t) * spt)
            n = min(keyoff + int(0.5 * rate), total - s0)
            if n > 0:
                stem[s0:s0 + n] += 0.2 * G.fm_note(np, patch, hz, n, keyoff, rate)
        stems[s.voices[k].name] = float(np.sqrt(np.mean(stem ** 2)))
        mix += stem
    return mix, rate, stems


def write_wav(path, samples, rate):
    """No normalisation: the level is the preview's own (peak reported)."""
    import numpy as np
    pk = float(np.max(np.abs(samples))) if len(samples) else 0
    g = 0.9 / pk if pk > 0.9 else 1.0
    pcm = (np.clip(samples * g, -1, 1) * 32767).astype("<i2").tobytes()
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " +
                struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) +
                b"data" + struct.pack("<I", len(pcm)) + pcm)
    return pk


def find_sf2():
    for p in (os.environ.get("OS88_SF2", ""),
              os.path.join(ROOT, "build", "midibank-src", "GeneralUser-GS.sf2"),
              os.path.expanduser("~/Repos/os8088/build/midibank-src/GeneralUser-GS.sf2")):
        if p and os.path.exists(p):
            return p
    return None


# ---- the part, the header, the manifest ------------------------------------------

def build_all(d):
    songs, patches = load(d)
    bank, rep = build_bank(songs, patches)
    b = Bank(bank)
    rows = budgets(b, songs)
    fx = G.compile_sfx(os.path.join(d, "sfx.txt"))
    return songs, bank, fx, rep, rows


def header_text(songs, d):
    fx = G.parse_sfx(os.path.join(d, "sfx.txt"))
    out = ["/* xt_tracks.h - GENERATED by `python3 tools/os88xmmus.py build --header`;",
           " * do not edit. The Holiday Radio's tracks in bank order (the song",
           " * sources apps/xmastree/music/NN-*.xms) and the effect numbers",
           " * (apps/xmastree/music/sfx.txt). Provenance: music/MANIFEST.json. */",
           "#ifndef XT_TRACKS_H", "#define XT_TRACKS_H",
           f"#define XA_NTRACKS {len(songs)}"]
    for i, f in enumerate(fx):
        out.append(f"#define XA_SFX_{f['name'].upper()} {i}")
    out.append(f"#define XA_NSFX {len(fx)}")
    out.append("/* each effect's length in OS ticks (xt_audio.c's rate limit) */")
    out.append("static const unsigned char xa_sfxlen[XA_NSFX] = {")
    out.append("    " + ", ".join(str(sum(d for _, d in f["steps"])) for f in fx))
    out.append("};")
    out.append("static const char *const xa_titles[XA_NTRACKS] = {")
    out += [f"    \"{s.title}\"," for s in songs]
    out.append("};")
    out.append("static const char *const xa_credits[XA_NTRACKS] = {")
    out += [f"    \"{s.credit}\"," for s in songs]
    out.append("};")
    out.append("/* seconds, once through (the radio's progress) */")
    out.append("static const unsigned char xa_secs_t[XA_NTRACKS] = {")
    out.append("    " + ", ".join(str(int(round(s.comp['ticks'] / TICK_HZ))) for s in songs))
    out.append("};")
    out.append("#endif")
    return "\n".join(out) + "\n"


def art_part(records):
    return G.art_part(records)


# ---- selfcheck ---------------------------------------------------------------------

SELF_PATCHES = """
patch p
  mod 20=21 40=10 60=F2 80=54 E0=00
  car 20=01 40=00 60=F3 80=65 E0=01
  c0 0C
end
"""
SELF_SONG = """
song t
title Test
credit selfcheck
beat 4
time 2/4
voice mel route=fm,midi patch=p gm=73 mt=72 ch=1 vel=90 vol=100 pan=64 range=C4-C6
voice spk route=spk range=C4-C6
voice bass route=fm,midi patch=p fmtl=4 gm=32 mt=64 ch=2 vel=80 vol=90 pan=50 range=C2-C3
voice dr route=midi gm=0 mt=0 ch=9 vel=70 vol=100 pan=64
groove beat
  n42:8 n36
end
section a
  chords C | G
  mel: C4:8 E4 G4 C5 | v110 C5:4 r:8 G4
end
form
  play a mel=line spk=fill bass=root dr=loop:beat
  %
  play a bass=r5:8
end
"""
SELF_SFX = """
sfx ping duck
  C6:2 r:1 1000:3
end
"""


def selfcheck():
    import tempfile
    d = tempfile.mkdtemp()
    open(os.path.join(d, "patches.txt"), "w").write(SELF_PATCHES)
    open(os.path.join(d, "01-t.xms"), "w").write(SELF_SONG)
    open(os.path.join(d, "sfx.txt"), "w").write(SELF_SFX)
    songs, bank, fx, rep, rows = build_all(d)
    b = Bank(bank)
    assert b.n == 1 and b.nv == NV and bank[:4] == b"GM\x02\x01"
    vo = b.voices(0)
    assert [v[3] for v in vo[:4]] == [R_FM | R_MIDI, R_SPK, R_FM | R_MIDI, R_MIDI], vo
    assert vo[4][0] == 0
    # beat 4: an eighth is 2 ticks. mel: C4 E4 G4 C5 (2 each), vel 110, C5 4, r 2, G4 2
    p = Player(b, 0, True, RT_FM).run(40)
    mel = [(t, h) for t, k, kind, h in p.fm if k == 0 and kind == "on"]
    assert mel[:6] == [(0, 262), (2, 330), (4, 392), (6, 523), (8, 523), (14, 392)], mel[:6]
    assert mel[6] == (16, 262), mel[6]                     # looped to the % (tick 16)
    offs = [t for t, k, kind, _ in p.fm if k == 0 and kind == "off"]
    assert 12 in offs                                       # the rest keys off
    # the speaker: fill keeps short notes as they are (nothing over a beat)
    s = Player(b, 0, True, RT_SPK).run(15)
    assert [(t, h) for t, h, _ in s.spk][:4] == [(0, 262), (2, 330), (4, 392), (6, 523)], s.spk
    assert s.spk[0][2] == 2 and s.spk[4][2] == 3            # a lease a tick short past 2
    # MIDI: setup (GM ON, programs on the MIDI voices), then running status
    m = Player(b, 0, False, RT_MIDI).run(40)
    t0, setup = m.midi[0]
    assert setup[:6] == GMON and setup[6:14] == bytes([0xC1, 73, 0xB1, 7, 100, 10, 64, 0xC2]), setup.hex()
    t1, first = m.midi[1]
    assert first[:3] == bytes([0x91, 60, 90]), first.hex()     # mel C4 at vel 90
    assert bytes([0x99, 42, 70]) in first
    # vel 110 reaches the second bar's C5; the off is a velocity-0 note-on
    tick8 = dict(m.midi)[8]
    assert bytes([0x91, 72, 0, 72, 110]) in tick8 or bytes([72, 0, 72, 110]) in tick8, tick8.hex()
    # played once, everything is let go
    assert not scan_held(b"".join(x for _, x in m.midi), {})
    mt = Player(b, 0, False, RT_MIDI, mt32=True).run(2)
    assert mt.midi[0][1][:4] == bytes([0xC1, 72, 0xB1, 7]), mt.midi[0][1].hex()
    # the exported SMF reads back through os88midi with the same messages
    import os88midi as M
    smf = export_smf(b, songs, 0)
    ev, secs = M.timeline(smf)
    msgs = [bytes([st]) + bytes(dd) for _, st, dd in ev]
    want = [x for _, bb in m.midi for x in split_msgs(bb) if x[0] != 0xF0]
    assert msgs == want, (len(msgs), len(want))
    assert abs(secs - m.tick / TICK_HZ) < 0.01, (secs, m.tick)
    # the import of that export comes back with its notes on the grid
    txt, irep = import_smf(smf, 4)
    assert irep["quant_err_ticks_max"] < 0.02 and irep["dropped_notes"] == 0, irep
    open(os.path.join(d, "02-i.xms"), "w").write(
        txt.replace("patch=PATCH", "patch=p").replace("song imported", "song imp"))
    parse_song(os.path.join(d, "02-i.xms"))
    os.remove(os.path.join(d, "02-i.xms"))
    # patterns: the drum groove section repeats -> a pattern
    assert rep["patterns"] >= 1, rep
    # the refusals
    for bad, why in ((SELF_SONG.replace("voice spk route=spk", "voice spk route=fm"), "speaker"),
                     (SELF_SONG.replace("mel: C4:8 E4 G4 C5 |", "mel: C4:8 E4 G4 |"), "length"),
                     (SELF_SONG.replace("beat 4", "beat 3"), "ticks"),
                     (SELF_SONG.replace("C5:4 r:8", "C5:4 r:8 C5:8"), "length2"),
                     (SELF_SONG.replace("ch=2 vel=80", "ch=1 vel=80"), "channel")):
        open(os.path.join(d, "01-t.xms"), "w").write(bad)
        try:
            build_all(d)
        except (XmError, G.GkmError):
            continue
        raise AssertionError(f"selfcheck: a {why} error was accepted")
    print("os88xmmus: selfcheck OK")


# ---- main ----------------------------------------------------------------------------

def song_index(songs, key):
    ids = [s.id for s in songs]
    return ids.index(key) if key in ids else int(key)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", choices=["build", "info", "render", "export-smf", "wire",
                                               "import-smf", "previews", "check-mid"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--dir", default=MUSIC_DIR)
    ap.add_argument("-o", "--out")
    ap.add_argument("--header")
    ap.add_argument("--song", default="0")
    ap.add_argument("--route", default="fm", choices=["fm", "spk", "midi"])
    ap.add_argument("--wav")
    ap.add_argument("--secs", type=float, default=0)
    ap.add_argument("--ticks", type=int, default=0)
    ap.add_argument("--mt32", action="store_true")
    ap.add_argument("--beat", type=int, default=8)
    ap.add_argument("--voices", type=int, default=7)
    ap.add_argument("--time", default="4/4")
    ap.add_argument("--bars", type=int, default=4)
    ap.add_argument("--pickup", type=float, help="import: quarters of rest before the file (else found)")
    ap.add_argument("--file-tempo", action="store_true",
                    help="import: the file's own seconds on the tick grid, no fit")
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    try:
        if a.selfcheck:
            selfcheck()
        if not a.cmd:
            if not a.selfcheck:
                ap.print_help()
            return
        if a.cmd == "import-smf":
            ts = tuple(int(x) for x in a.time.split("/"))
            txt, rep = import_smf(open(a.files[0], "rb").read(), a.beat, a.voices,
                                  re.sub(r"[^a-z0-9_]", "_", os.path.splitext(
                                      os.path.basename(a.files[0]))[0].lower())[:20] or "imported",
                                  fit=not a.file_tempo, time_sig=ts, bars=a.bars,
                                  pickup=a.pickup)
            if not re.match(r"[a-z]", txt.split("song ", 1)[1]):
                txt = txt.replace("song ", "song m", 1)
            open(a.out, "w").write(txt)
            print(json.dumps(rep, indent=1))
            return
        songs, bank, fx, rep, rows = build_all(a.dir)
        b = Bank(bank)
        if a.cmd == "build":
            part = art_part({0: bank, 1: fx})
            open(a.out, "wb").write(part)
            if a.header:
                txt = header_text(songs, a.dir)
                if not os.path.exists(a.header) or open(a.header).read() != txt:
                    open(a.header, "w").write(txt)
            print(f"os88xmmus: {a.out}: {len(part)} bytes (song bank {len(bank)}, effects "
                  f"{len(fx)}); {len(songs)} songs, {rep['notes']} notes, {rep['patches']} "
                  f"patches, {rep['patterns']} patterns")
        elif a.cmd == "info":
            print(f"song bank {len(bank)} bytes: {len(songs)} songs, {rep['notes']} notes, "
                  f"{rep['patches']} patches, {rep['patterns']} patterns, "
                  f"{rep['splits']} long notes split; effects {len(fx)} bytes")
            for i, (s, r) in enumerate(zip(songs, rows)):
                fm = sum(1 for v in s.voices if v.route & R_FM)
                mi = sum(1 for v in s.voices if v.route & R_MIDI)
                print(f"  {i} {s.id:10s} {s.title:24s} beat {s.beat:2d} {r['secs']:5.1f} s "
                      f"loop@{r['loop'] / TICK_HZ:4.1f}s  voices fm {fm} midi {mi}  MIDI worst "
                      f"step {r['midi_step_max']} B, {r['midi_bytes_s']:.0f} B/s, setup "
                      f"{r['midi_setup']} B; FM worst {r['fm_events_max']} key events/step; "
                      f"speaker {r['spk_notes']} notes")
        elif a.cmd == "render":
            i = song_index(songs, a.song)
            mix, rate, stems = render(b, songs, i, a.route, a.secs or None)
            pk = write_wav(a.wav, mix, rate)
            print(f"os88xmmus: {a.wav}: peak {pk:.2f}, stems " +
                  ", ".join(f"{k} {v:.3f}" for k, v in stems.items()))
        elif a.cmd == "export-smf":
            open(a.out, "wb").write(export_smf(b, songs, song_index(songs, a.song), a.mt32))
        elif a.cmd == "wire":
            w = wire(b, songs, song_index(songs, a.song), a.ticks or None, a.mt32)
            txt = json.dumps(w, indent=0)
            if a.out:
                open(a.out, "w").write(txt)
            else:
                print(txt)
        elif a.cmd == "check-mid":
            bad = 0
            for i, s in enumerate(songs):
                p = os.path.join(a.dir, "mid", os.path.basename(s.path)[:-4] + ".mid")
                want = export_smf(b, songs, i)
                if not os.path.exists(p) or open(p, "rb").read() != want:
                    print(f"os88xmmus: {os.path.relpath(p, ROOT)} is STALE")
                    bad = 1
            if bad:
                sys.exit(1)
            print(f"os88xmmus: {len(songs)} .mid files current")
        elif a.cmd == "previews":
            os.makedirs(a.out, exist_ok=True)
            sf2 = find_sf2()
            fs = shutil.which("fluidsynth")
            for i, s in enumerate(songs):
                base = os.path.join(a.out, os.path.basename(s.path)[:-4])
                for rt in ("fm", "spk"):
                    mix, rate, stems = render(b, songs, i, rt)
                    pk = write_wav(f"{base}-{rt}.wav", mix, rate)
                    print(f"{s.id:10s} {rt:4s} peak {pk:.2f} " +
                          " ".join(f"{k}={v:.3f}" for k, v in stems.items()))
                open(base + ".mid", "wb").write(export_smf(b, songs, i))
                if sf2 and fs:
                    subprocess.run([fs, "-ni", "-q", "-g", "0.6", "-r", "22050", "-F",
                                    base + "-midi.wav", sf2, base + ".mid"], check=True,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (XmError, G.GkmError) as e:
        sys.exit(f"os88xmmus: {e}")


if __name__ == "__main__":
    main()
