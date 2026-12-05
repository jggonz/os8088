#!/usr/bin/env python3
"""rrsong.py - Regulus Run's song and sound-effect compiler (docs/REGULUS-SPEC.md 13).

    python3 tools/rrsong.py emit OUTDIR apps/regulus/music/*.rrs
    python3 tools/rrsong.py wav OUT.wav --song combat [--secs 40] [--spk] FILES...
    python3 tools/rrsong.py wav OUT.wav --sfx boom [--spk] FILES...
    python3 tools/rrsong.py stats FILES...

`emit` writes OUTDIR/rrsnd.inc, the SND module's data: the OPL2 patches, the
effects (FM register steps and speaker steps), the songs (an order list of
patterns, each pattern five channel tracks) and the note tables. Never
committed: the .rrs sources are.

`wav` renders a song or an effect on the host so it can be auditioned without
booting: it runs the SAME sequencer the module runs (Player below mirrors
apps/regulus/rrsnd.asm a tick at a time, register write for register write)
into a small OPL2 approximation - two-operator FM, the four waveforms,
feedback, the ADSR in decibels, vibrato - or, with --spk, the square wave the
PC speaker would play. An approximation: it is for hearing the tune and the
shape of a sound, not for comparing waveforms with a card.

`stats` prints what each song and effect costs the machine: register pairs a
second (each ~1,200 cycles through an OPL2's write delays on an XT, SPEC.md
34.12.1) and driver calls a second.

Standard library only.
"""
import argparse
import math
import os
import re
import struct
import sys
import wave

TICK_HZ = 1193182.0 / 32768.0          # the spine's rate: 36.41 Hz
NCH_MUS = 5                            # music channels 0..4
FX_CH0 = 5                             # effect groups 0..2 on channels 5..7
NGROUP = 3
NNOTE = 96                             # note n is MIDI n + 12: C0 .. B7
OPL_CLOCK = 49716.0

# event codes in a compiled track (rrsnd.asm reads these)
EV_REST, EV_HOLD, EV_PATCH, EV_VOL, EV_END = 0x60, 0x61, 0x62, 0x63, 0xFF
EV_LEGATO = 0x64                       # then a note: no retrigger (key held)

PATCH_REGS = (0x20, 0x40, 0x60, 0x80, 0xE0, 0x21, 0x41, 0x61, 0x81, 0xE1, 0xC0)
OP_FIELDS = ("mult", "tl", "ar", "dr", "sl", "rr", "wave", "ksl", "egt",
             "ksr", "vib", "am")
SFX_EVENTS = ("beam", "ebeam", "bolt", "ebolt", "shield", "eshield", "hull",
              "ehull", "bump", "boom", "jump", "alarm", "lock")
NOTE_RE = re.compile(r"^([a-g])([#b]?)(-?\d)$")
SEMI = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


class SongError(Exception):
    pass


# ---------------------------------------------------------------------------
# tables
# ---------------------------------------------------------------------------
def fnum(hz):
    """(A0h value, B0h value without KEY-ON) for a frequency"""
    for block in range(8):
        f = int(round(hz * (1 << (20 - block)) / OPL_CLOCK))
        if f < 1024:
            return f & 0xFF, (block << 2) | (f >> 8)
    raise SongError("%.1f Hz is above an OPL2's reach" % hz)


def note_hz(n):
    return 440.0 * 2 ** ((n + 12 - 69) / 12.0)


def ftab():
    return [fnum(note_hz(n)) for n in range(NNOTE)]


def htab():
    return [max(19, int(round(note_hz(n)))) for n in range(NNOTE)]


# ---------------------------------------------------------------------------
# parsing
# ---------------------------------------------------------------------------
class Patch:
    def __init__(self, name, idx, regs):
        self.name, self.idx, self.regs = name, idx, regs


class Sfx:
    def __init__(self, name, prio, group, patch):
        self.name, self.prio, self.group, self.patch = name, prio, group, patch
        self.fm, self.spk = [], []         # source steps
        self.fmc = []                      # compiled: [(ticks, [(code, val)])]
        self.spkc = []                     # compiled: [(ticks, hz)]


class Song:
    def __init__(self, name):
        self.name = name
        self.unit = 4
        self.chans = {}                    # ch -> (patch idx, fixed)
        self.spk, self.spk2 = 1, 0xFF
        self.defs = {}
        self.patterns = {}                 # name -> {ch: [events]}
        self.order = []                    # [(pattern name, transpose)]
        self.loop = 0


def parse_note(tok):
    m = NOTE_RE.match(tok)
    if not m:
        return None
    s = SEMI[m.group(1)] + {"": 0, "#": 1, "b": -1}[m.group(2)]
    n = 12 * (int(m.group(3)) + 1) + s - 12
    if not 0 <= n < NNOTE:
        raise SongError("note %s is out of range (c0..b7)" % tok)
    return n


def expand_groups(toks):
    """( ... )xN repetition, nested"""
    out, stack = [], [[]]
    for t in toks:
        if t == "(":
            stack.append([])
        elif re.match(r"^\)x\d+$", t):
            if len(stack) < 2:
                raise SongError("an unopened )x")
            body = stack.pop()
            stack[-1].extend(body * int(t[2:]))
        else:
            stack[-1].append(t)
    if len(stack) != 1:
        raise SongError("an unclosed (")
    return stack[0]


def tokens(text, defs):
    for _ in range(8):                     # $macros, nested up to 8 deep
        new = re.sub(r"\$(\w+)", lambda m: " %s " % defs[m.group(1)]
                     if m.group(1) in defs else m.group(0), text)
        if new == text:
            break
        text = new
    if "$" in text:
        raise SongError("an undefined $macro in: %s" % text.strip())
    text = re.sub(r"\(", " ( ", text)
    text = re.sub(r"\)x(\d+)", r" )x\1 ", text)
    return expand_groups(text.split())


def track_events(text, song, patches):
    """a track's source -> [(kind, a, b)] with b = ticks for notes/rests"""
    out, dur = [], 4
    for t in tokens(text, song.defs):
        if t.startswith("p:"):
            if t[2:] not in patches:
                raise SongError("no patch %s" % t[2:])
            out.append(("p", patches[t[2:]].idx, 0))
            continue
        if re.match(r"^v\d+$", t):
            out.append(("v", min(63, int(t[1:])), 0))
            continue
        name, _, d = t.partition("/")
        if d:
            dur = int(d)
        ticks = dur * song.unit
        leg = name.startswith("~")
        name = name.lstrip("~")
        if name == "r":
            out.append(("r", 0, ticks))
        elif name == "-":
            out.append(("h", 0, ticks))
        else:
            n = parse_note(name)
            if n is None:
                raise SongError("not a note: %s" % t)
            out.append(("l" if leg else "n", n, ticks))
    return out


def slide(f0, f1, n, t):
    if n == 1:
        return ["%d/%d" % (f0, t)]
    return ["%d/%d" % (round(f0 * (f1 / f0) ** (i / (n - 1.0))), t) for i in range(n)]


def noise(lo, hi, n, t, seed):
    out, x = [], seed & 0xFFFF or 1
    for _ in range(n):
        x = (x * 25173 + 13849) & 0xFFFF
        out.append("%d/%d" % (lo + (x >> 4) % (hi - lo + 1), t))
    return out


def step_tokens(text):
    def call(m):
        fn, args = m.group(1), [int(a) for a in m.group(2).split(",")]
        return " ".join({"slide": slide, "noise": noise}[fn](*args))
    return re.sub(r"(slide|noise)\(([^)]*)\)", call, text).split()


def parse_patch(name, args, idx):
    f = {"fb": 0, "con": 0}
    ops = {"m": dict.fromkeys(OP_FIELDS, 0), "c": dict.fromkeys(OP_FIELDS, 0)}
    for a in args:
        if a[:2] in ("m:", "c:"):
            for kv in a[2:].split(","):
                k, _, v = kv.partition("=")
                if k not in OP_FIELDS:
                    raise SongError("patch %s: no field %s" % (name, k))
                ops[a[0]][k] = int(v)
        else:
            k, _, v = a.partition("=")
            if k not in f:
                raise SongError("patch %s: no field %s" % (name, k))
            f[k] = int(v)
    regs = []
    for o in ("m", "c"):
        p = ops[o]
        regs += [p["am"] << 7 | p["vib"] << 6 | p["egt"] << 5 | p["ksr"] << 4 | (p["mult"] & 15),
                 (p["ksl"] & 3) << 6 | (p["tl"] & 63),
                 (p["ar"] & 15) << 4 | (p["dr"] & 15),
                 (p["sl"] & 15) << 4 | (p["rr"] & 15),
                 p["wave"] & 3]
    regs.append((f["fb"] & 7) << 1 | (f["con"] & 1))
    return Patch(name, idx, regs)


class Source:
    def __init__(self):
        self.patches, self.sfx, self.songs, self.loaded = {}, [], [], set()

    def load(self, path):
        path = os.path.abspath(path)
        if path in self.loaded:
            return
        self.loaded.add(path)
        song, pat, sfx = None, None, None
        for ln, raw in enumerate(open(path, encoding="utf-8"), 1):
            line = re.sub(r"(^|\s)#.*$", "", raw).rstrip()  # (g#4 is a note)
            if not line.strip():
                continue
            try:
                w = line.split()
                if line[0] in " \t":           # a continuation: a track or steps
                    body = line.strip()
                    if sfx is not None and body[:4] in ("fm: ", "spk:"):
                        dst = sfx.fm if body.startswith("fm:") else sfx.spk
                        dst.extend(step_tokens(body.split(":", 1)[1]))
                    elif pat is not None and re.match(r"^\d:", body):
                        ch = int(body[0])
                        if ch not in song.chans:
                            raise SongError("channel %d is not declared" % ch)
                        pat.setdefault(ch, []).extend(track_events(body[2:], song, self.patches))
                    else:
                        raise SongError("a line that belongs to nothing")
                    continue
                pat = sfx = None                # a directive ends a pattern or an sfx
                if w[0] == "include":
                    self.load(os.path.join(os.path.dirname(path), w[1]))
                elif w[0] == "patch":
                    if w[1] in self.patches:
                        raise SongError("patch %s twice" % w[1])
                    self.patches[w[1]] = parse_patch(w[1], w[2:], len(self.patches))
                elif w[0] == "sfx":
                    kv = dict(a.split("=") for a in w[2:])
                    if kv["patch"] not in self.patches:
                        raise SongError("no patch %s" % kv["patch"])
                    sfx = Sfx(w[1], int(kv["prio"]), int(kv["group"]), self.patches[kv["patch"]].idx)
                    self.sfx.append(sfx)
                elif w[0] == "song":
                    song = Song(w[1])
                    self.songs.append(song)
                elif w[0] == "unit":
                    song.unit = int(w[1])
                elif w[0] == "channel":
                    ch = int(w[1])
                    if not 0 <= ch < NCH_MUS or w[2] not in self.patches:
                        raise SongError("channel %s %s" % (w[1], w[2]))
                    song.chans[ch] = (self.patches[w[2]].idx, "fixed" in w[3:])
                    if "spk" in w[3:]:
                        song.spk = ch
                    if "spk2" in w[3:]:
                        song.spk2 = ch
                elif w[0] == "def":
                    song.defs[w[1]] = line.split(None, 2)[2]
                elif w[0] == "pattern":
                    pat = {}
                    song.patterns[w[1]] = pat
                elif w[0] == "order":
                    for t in w[1:]:
                        if t == "|":
                            song.loop = len(song.order)
                            continue
                        m = re.match(r"^(\w+)([+-]\d+)?$", t)
                        if not m or m.group(1) not in song.patterns:
                            raise SongError("order: no pattern %s" % t)
                        song.order.append((m.group(1), int(m.group(2) or 0)))
                else:
                    raise SongError("unknown directive %s" % w[0])
            except (SongError, KeyError, ValueError, IndexError) as e:
                raise SongError("%s:%d: %s" % (os.path.basename(path), ln, e))

    def check(self):
        names = [s.name for s in self.sfx]
        missing = [n for n in SFX_EVENTS if n not in names]
        if missing:
            raise SongError("effects the module plays are not defined: %s" % missing)
        for s in self.sfx:
            compile_sfx(s, self.patches_by_idx()[s.patch])
        for song in self.songs:
            for name, pat in song.patterns.items():
                lens = {ch: sum(e[2] for e in ev) for ch, ev in pat.items()}
                if len(set(lens.values())) > 1:
                    raise SongError("song %s pattern %s: tracks of different lengths %s"
                                    % (song.name, name, lens))
            for ch in range(NCH_MUS):
                if ch not in song.chans:
                    raise SongError("song %s: channel %d has no patch" % (song.name, ch))

    def patches_by_idx(self):
        return sorted(self.patches.values(), key=lambda p: p.idx)


# ---------------------------------------------------------------------------
# compiling
# ---------------------------------------------------------------------------
def compile_sfx(s, patch):
    """source steps -> register steps, writing only what changed"""
    s.fmc, a0, b0, keyed, first = [], None, None, False, True
    for t in s.fm:
        m = re.match(r"^(!?)(\d+)/(\d+)(?:@(\d+))?(?:~(\d+))?$", t)
        if not m:
            raise SongError("sfx %s: bad FM step %s" % (s.name, t))
        hz, ticks = int(m.group(2)), int(m.group(3))
        w = []
        if m.group(4) is not None:
            w.append((0x41, (patch.regs[6] & 0xC0) | min(63, int(m.group(4)))))
        if m.group(5) is not None:
            w.append((0x40, (patch.regs[1] & 0xC0) | min(63, int(m.group(5)))))
        if hz == 0:
            if keyed:
                w.append((0xB0, b0 & 0x1F))
                b0, keyed = b0 & 0x1F, False
        else:
            na0, nb0 = fnum(hz)
            nb0 |= 0x20
            if m.group(1) and keyed:
                w.append((0xB0, b0 & 0x1F))
                keyed = False
            if first or na0 != a0:
                w.append((0xA0, na0))
            if first or not keyed or nb0 != b0:
                w.append((0xB0, nb0))
            a0, b0, keyed, first = na0, nb0, True, False
        if not 1 <= ticks <= 255:
            raise SongError("sfx %s: a step of %d ticks" % (s.name, ticks))
        s.fmc.append((ticks, w))
    s.spkc = []
    for t in s.spk:
        m = re.match(r"^(\d+)/(\d+)$", t)
        if not m:
            raise SongError("sfx %s: bad speaker step %s" % (s.name, t))
        hz, ticks = int(m.group(1)), int(m.group(2))
        if s.spkc and s.spkc[-1][1] == hz and s.spkc[-1][0] + ticks <= 255:
            s.spkc[-1] = (s.spkc[-1][0] + ticks, hz)     # one call, not two
        else:
            s.spkc.append((ticks, hz))
    if not s.fmc or not s.spkc:
        raise SongError("sfx %s needs fm: and spk: steps" % s.name)


def encode_track(ev):
    b = bytearray()
    for kind, a, ticks in ev:
        if kind == "p":
            b += bytes((EV_PATCH, a))
            continue
        if kind == "v":
            b += bytes((EV_VOL, a))
            continue
        if kind == "l":
            b.append(EV_LEGATO)
            kind = "n"
        op = {"n": a, "r": EV_REST, "h": EV_HOLD}[kind]
        while ticks > 0:
            d = min(255, ticks)
            b += bytes((op, d))
            ticks -= d
            if op < EV_REST:
                op = EV_HOLD                   # the rest of a long note is held
    b.append(EV_END)
    return bytes(b)


def song_patterns(song):
    """[(len, [track bytes x5])] in order-list order, transposes expanded"""
    seen, pats, order = {}, [], []
    for name, tr in song.order:
        key = (name, tr)
        if key not in seen:
            pat = song.patterns[name]
            length = max(sum(e[2] for e in ev) for ev in pat.values())
            if length > 0xFFFF or length == 0:
                raise SongError("pattern %s is %d ticks" % (name, length))
            tracks = []
            for ch in range(NCH_MUS):
                ev = pat.get(ch, [("r", 0, length)])
                if tr and not song.chans[ch][1]:
                    ev = [(k, a + tr if k in "nl" else a, t) for k, a, t in ev]
                    if any(k in "nl" and not 0 <= a < NNOTE for k, a, t in ev):
                        raise SongError("pattern %s%+d leaves the note range" % (name, tr))
                tracks.append(encode_track(ev))
            seen[key] = len(pats)
            pats.append((length, tracks))
        order.append(seen[key])
    if len(pats) > 254:
        raise SongError("song %s: more than 254 patterns" % song.name)
    return pats, order


def emit(src, outdir):
    src.check()
    L = ["; GENERATED by tools/rrsong.py from apps/regulus/music/*.rrs - never",
         "; committed, never edited. docs/REGULUS-SPEC.md 13 is the format.", ""]
    pl = src.patches_by_idx()
    for p in pl:
        L.append("PATCH_%s equ %d" % (p.name.upper(), p.idx))
    L.append("SNDG_NPATCH equ %d" % len(pl))
    L.append("sndg_patch:                     ; 11 bytes each: mod 20 40 60 80 E0, car 20 40 60 80 E0, C0")
    for p in pl:
        L.append("    db %s ; %s" % (", ".join("0x%02X" % r for r in p.regs), p.name))
    L.append("")
    for i, s in enumerate(src.sfx):
        L.append("SFX_%s equ %d" % (s.name.upper(), i))
    L.append("SNDG_NFX equ %d" % len(src.sfx))
    L.append("sndg_fx:                        ; db prio, group, patch, 0 / dw fm steps, speaker steps")
    for s in src.sfx:
        L.append("    db %d, %d, %d, 0" % (s.prio, s.group, s.patch))
        L.append("    dw sfx_%s_fm, sfx_%s_spk" % (s.name, s.name))
    for s in src.sfx:
        L.append("sfx_%s_fm:" % s.name)
        for ticks, w in s.fmc:
            L.append("    db %d, %d%s" % (ticks, len(w), "".join(", 0x%02X, 0x%02X" % cv for cv in w)))
        L.append("    db 0")
        L.append("sfx_%s_spk:" % s.name)
        for ticks, hz in s.spkc:
            L.append("    db %d" % ticks)
            L.append("    dw %d" % hz)
        L.append("    db 0")
    L.append("")
    trk_labels, trk_out = {}, []
    for i, song in enumerate(src.songs):
        L.append("SONG_%s equ %d" % (song.name.upper(), i))
    L.append("SNDG_NSONG equ %d" % len(src.songs))
    L.append("sndg_songs:")
    for song in src.songs:
        L.append("    dw song_%s" % song.name)
    for song in src.songs:
        pats, order = song_patterns(song)
        L.append("song_%s:                         ; db spk, spk2, 0, 0 / db 5 patches, 0 / dw order, patterns" % song.name)
        L.append("    db %d, %d, 0, 0" % (song.spk, song.spk2))
        L.append("    db %s, 0" % ", ".join(str(song.chans[c][0]) for c in range(NCH_MUS)))
        L.append("    dw song_%s_ord, song_%s_pat" % (song.name, song.name))
        L.append("song_%s_ord:" % song.name)
        L.append("    db %s, 0xFF, %d" % (", ".join(str(o) for o in order), song.loop))
        L.append("song_%s_pat:                     ; dw ticks, track x5" % song.name)
        for length, tracks in pats:
            labs = []
            for t in tracks:
                if t not in trk_labels:
                    trk_labels[t] = "trk_%d" % len(trk_labels)
                    trk_out.append(t)
                labs.append(trk_labels[t])
            L.append("    dw %d, %s" % (length, ", ".join(labs)))
    for t in trk_out:
        L.append("%s: db %s" % (trk_labels[t], ", ".join("0x%02X" % b for b in t)))
    L.append("")
    L.append("sndg_ftab:                      ; by note (MIDI - 12): low A0h, high B0h (no KEY-ON)")
    ft = ftab()
    for i in range(0, NNOTE, 12):
        L.append("    dw %s" % ", ".join("0x%04X" % (b << 8 | a) for a, b in ft[i:i + 12]))
    L.append("sndg_htab:                      ; by note: Hz for the speaker")
    ht = htab()
    for i in range(0, NNOTE, 12):
        L.append("    dw %s" % ", ".join(str(h) for h in ht[i:i + 12]))
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, "rrsnd.inc")
    with open(out + ".tmp", "w") as f:
        f.write("\n".join(L) + "\n")
    os.replace(out + ".tmp", out)
    return out


# ---------------------------------------------------------------------------
# the runtime, mirrored (apps/regulus/rrsnd.asm): a tick at a time
# ---------------------------------------------------------------------------
OPSLOT = (0, 1, 2, 8, 9, 10, 16, 17, 18)


def regof(code, ch):
    if 0xA0 <= code < 0xE0:
        return code + ch
    return (code & 0xFE) + OPSLOT[ch] + (3 if code & 1 else 0)


class Player:
    """rrsnd.asm's sequencer and effect channels, producing per tick the
    register pairs one SNDV_OPLW batch would carry (fm) or the speaker's
    tone calls (spk)."""

    def __init__(self, src, spk=False):
        self.src, self.spk = src, spk
        self.pl = src.patches_by_idx()
        self.b0, self.a0 = [0] * 8, [0] * 8
        self.cpatch = [None] * 8
        self.tlm, self.tlc = [None] * 8, [None] * 8
        self.out = []
        self.song = None
        self.fx = [None] * NGROUP          # [steps, i, cnt, prio]
        self.spkfx = None
        self.spk_mhz = [0, 0]
        self.tone = None                   # (hz, ticks) last call
        self.calls = 0
        self.wrote = False                 # the last service sent a batch

    def wr(self, code, val, ch):
        if code == 0xB0:
            self.b0[ch] = val
        elif code == 0xA0:
            self.a0[ch] = val
        elif code == 0x40:
            self.tlm[ch] = val
        elif code == 0x41:
            self.tlc[ch] = val
        self.out.append((regof(code, ch), val))

    def keyoff(self, ch):
        if self.b0[ch] & 0x20:
            self.wr(0xB0, self.b0[ch] & 0x1F, ch)

    def patch(self, ch, idx):
        new, old = self.pl[idx].regs, (self.pl[self.cpatch[ch]].regs if self.cpatch[ch] is not None else None)
        for i, code in enumerate(PATCH_REGS):
            cur = None if old is None else old[i]
            if code == 0x40:
                cur = self.tlm[ch] if old is not None else None
            if code == 0x41:
                cur = self.tlc[ch] if old is not None else None
            if new[i] != cur:
                self.wr(code, new[i], ch)
        self.cpatch[ch] = idx

    def play(self, name):
        song = [s for s in self.src.songs if s.name == name][0]
        self.song = song
        self.pats, self.order = song_patterns(song)
        self.oi, self.pcnt = 0, 0
        self.ptr = [None] * NCH_MUS
        self.cnt = [0] * NCH_MUS
        if not self.spk:
            for ch in range(NCH_MUS):
                self.keyoff(ch)
                self.patch(ch, song.chans[ch][0])

    def start_fx(self, name):
        s = [x for x in self.src.sfx if x.name == name][0]
        if self.spk:
            if self.spkfx and self.spkfx[3] > s.prio:
                return
            self.spkfx = [s.spkc, 0, 0, s.prio]
            return
        g = s.group
        if self.fx[g] and self.fx[g][3] > s.prio:
            return
        ch = FX_CH0 + g
        self.keyoff(ch)
        self.patch(ch, s.patch)
        self.fx[g] = [s.fmc, 0, 0, s.prio, True, False]   # first, chained

    def tone_call(self, hz, ticks):
        self.calls += 1
        self.tone = (hz, ticks)

    def music_tick(self):
        if self.song is None:
            return
        if self.pcnt == 0:
            o = self.order[self.oi]
            self.oi += 1
            if self.oi >= len(self.order):
                self.oi = self.song.loop
            length, tracks = self.pats[o]
            self.pcnt = length
            self.ptr = [[t, 0] for t in tracks]
            self.cnt = [0] * NCH_MUS
        for ch in range(NCH_MUS):
            if self.cnt[ch] == 0:
                t = self.ptr[ch]
                while True:
                    op = t[0][t[1]]
                    if op == EV_END:
                        self.cnt[ch] = 0xFFFF
                        break
                    leg = op == EV_LEGATO
                    if leg:
                        t[1] += 1
                        op = t[0][t[1]]
                    arg = t[0][t[1] + 1]
                    t[1] += 2
                    if op == EV_PATCH:
                        if not self.spk:
                            self.patch(ch, arg)
                        continue
                    if op == EV_VOL:
                        if not self.spk:
                            self.wr(0x41, (self.pl[self.cpatch[ch]].regs[6] & 0xC0) | arg, ch)
                        continue
                    self.cnt[ch] = arg
                    if op == EV_HOLD:
                        break
                    if op == EV_REST:
                        if self.spk:
                            self.spk_note(ch, 0, arg)
                        else:
                            self.keyoff(ch)
                        break
                    if self.spk:
                        self.spk_note(ch, htab()[op], arg)
                    else:
                        if not leg:
                            self.keyoff(ch)
                        a, b = ftab()[op]
                        if a != self.a0[ch]:
                            self.wr(0xA0, a, ch)
                        self.wr(0xB0, b | 0x20, ch)
                    break
            self.cnt[ch] -= 1
        self.pcnt -= 1

    def spk_note(self, ch, hz, ticks):
        song = self.song
        if ch == song.spk:
            self.spk_mhz[0] = hz
        elif ch == song.spk2:
            self.spk_mhz[1] = hz
            if self.spk_mhz[0]:
                return
        else:
            return
        if self.spkfx is None and hz:
            self.tone_call(hz, (ticks + 1) >> 1)

    def fx_tick(self):
        if self.spk:
            f = self.spkfx
            if f is None:
                return
            if f[2]:
                f[2] -= 1
                if f[2]:
                    return
            if f[1] >= len(f[0]):
                self.spkfx = None
                return
            ticks, hz = f[0][f[1]]
            f[1] += 1
            f[2] = ticks
            if hz:
                self.tone_call(hz, (ticks + 1) >> 1)
            return
        # THE CHATTER RULE (REGULUS-SPEC 14.3): a ONE-TICK step that is
        # neither its effect's first nor its last is POSTPONED when the last
        # service sent a batch: its writes go out on the next tick, in front
        # of the step due then, in the same batch. A glide's run of one-tick
        # steps is heard at every other step, and costs half its batches.
        for g in range(NGROUP):
            f = self.fx[g]
            if f is None:
                continue
            if f[2]:
                f[2] -= 1
                if f[2]:
                    continue
            ch = FX_CH0 + g
            while True:
                if f[1] >= len(f[0]):
                    self.keyoff(ch)
                    self.fx[g] = None
                    break
                ticks, w = f[0][f[1]]
                if (not f[5] and not f[4] and ticks == 1 and self.wrote
                        and f[1] + 1 < len(f[0])):
                    f[5] = True                # postponed to the next tick
                    f[2] = 1
                    break
                f[1] += 1
                f[2] = ticks
                f[4] = False
                for code, val in w:
                    self.wr(code, val, ch)
                if not f[5]:
                    break
                f[5] = False                   # ...and the step due now

    def tick(self):
        """one SERVICE: what was queued since the last (a start's patch
        writes included) and this tick's steps, as one batch"""
        self.tone = None
        self.fx_tick()
        self.music_tick()
        out, self.out = self.out, []
        self.wrote = bool(out)
        return out, self.tone


# ---------------------------------------------------------------------------
# a small OPL2 approximation
# ---------------------------------------------------------------------------
MULT = (0.5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 12, 12, 15, 15)


class Op:
    def __init__(self):
        self.r20 = self.r40 = self.r60 = self.r80 = self.re0 = 0
        self.phase = 0.0
        self.env = 96.0
        self.stage = 4          # 0 attack 1 decay 2 sustain 3 release 4 off
        self.out1 = self.out2 = 0.0

    def keyon(self):
        self.stage = 0

    def keyoff(self):
        if self.stage < 4:
            self.stage = 3

    def step_env(self, dt):
        ar, dr = self.r60 >> 4, self.r60 & 15
        sl, rr = (self.r80 >> 4) * 3.0, self.r80 & 15
        if sl >= 45:
            sl = 93.0
        egt = self.r20 & 0x20

        def rate(r):
            return 0.0 if r == 0 else 96.0 / (39.28 / 2 ** (r - 1))
        if self.stage == 0:
            if ar == 15:
                self.env = 0.0
            elif ar:
                t = 2.826 / 2 ** (ar - 1)
                self.env -= max(1.0, self.env) * dt / t * 4.0
            if self.env <= 0.0:
                self.env, self.stage = 0.0, 1
        elif self.stage == 1:
            self.env += rate(dr) * dt
            if self.env >= sl:
                self.env = sl
                self.stage = 2
        elif self.stage == 2:
            if not egt:
                self.env += rate(rr) * dt
        elif self.stage == 3:
            self.env += rate(rr) * dt
        if self.env >= 96.0:
            self.env = 96.0
            if self.stage >= 2:
                self.stage = 4

    def gain(self):
        att = self.env + (self.r40 & 63) * 0.75
        return 0.0 if att >= 96.0 else 10 ** (-att / 20.0)


def wavefn(w, ph):
    s = math.sin(ph)
    if w == 0:
        return s
    if w == 1:
        return s if s > 0 else 0.0
    if w == 2:
        return abs(s)
    return abs(s) if (ph % (2 * math.pi)) % math.pi < math.pi / 2 else 0.0


class Opl:
    def __init__(self, rate):
        self.rate = rate
        self.ops = [Op() for _ in range(22)]   # by operator SLOT
        self.a0, self.b0, self.c0 = [0] * 9, [0] * 9, [0] * 9
        self.vib = 0.0

    def write(self, reg, val):
        if 0xA0 <= reg <= 0xA8:
            self.a0[reg - 0xA0] = val
        elif 0xB0 <= reg <= 0xB8:
            ch = reg - 0xB0
            was = self.b0[ch] & 0x20
            self.b0[ch] = val
            m, c = self.ops[OPSLOT[ch]], self.ops[OPSLOT[ch] + 3]
            if val & 0x20 and not was:
                m.keyon()
                c.keyon()
            elif was and not val & 0x20:
                m.keyoff()
                c.keyoff()
        elif 0xC0 <= reg <= 0xC8:
            self.c0[reg - 0xC0] = val
        else:
            base, slot = reg & 0xE0, reg & 0x1F
            if base in (0x20, 0x40, 0x60, 0x80, 0xE0) and slot < 22:
                setattr(self.ops[slot], {0x20: "r20", 0x40: "r40", 0x60: "r60", 0x80: "r80", 0xE0: "re0"}[base], val)

    def render(self, n):
        out = [0.0] * n
        dt = 1.0 / self.rate
        tau = 2 * math.pi
        for ch in range(9):
            m, c = self.ops[OPSLOT[ch]], self.ops[OPSLOT[ch] + 3]
            if m.stage == 4 and c.stage == 4:
                continue
            f = self.a0[ch] | (self.b0[ch] & 3) << 8
            blk = (self.b0[ch] >> 2) & 7
            hz = f * OPL_CLOCK / (1 << (20 - blk))
            fb = (self.c0[ch] >> 1) & 7
            fbk = 0.0 if fb == 0 else 4 * math.pi / (1 << (7 - fb))
            con = self.c0[ch] & 1
            dm = tau * hz * MULT[m.r20 & 15] * dt
            dc = tau * hz * MULT[c.r20 & 15] * dt
            vm, vc = m.r20 & 0x40, c.r20 & 0x40
            for i in range(n):
                if i & 15 == 0:
                    m.step_env(dt * 16)
                    c.step_env(dt * 16)
                    gm, gc = m.gain(), c.gain()
                    vib = 1.0 + 0.004 * math.sin(self.vib + tau * 6.1 * i * dt)
                    if c.stage == 4 and m.stage == 4:
                        break
                mo = gm * wavefn(m.re0 & 3, m.phase + fbk * (m.out1 + m.out2) * 0.5)
                m.out2, m.out1 = m.out1, mo
                m.phase += dm * (vib if vm else 1.0)
                co = gc * wavefn(c.re0 & 3, c.phase + (0.0 if con else 8.0 * mo))
                c.phase += dc * (vib if vc else 1.0)
                out[i] += co + (mo if con else 0.0)
        self.vib += tau * 6.1 * n * dt
        return out


def render(src, what, name, spk, secs, rate=11025):
    p = Player(src, spk)
    samples, opl = [], Opl(rate)
    acc, sq_phase, tone_left, tone_hz = 0.0, 0.0, 0, 0
    if what == "song":
        p.play(name)
        nticks = int(secs * TICK_HZ)
    else:
        p.start_fx(name)
        nticks = int(max(secs, 2.0) * TICK_HZ)
    for _ in range(nticks):
        regs, tone = p.tick()
        acc += rate / TICK_HZ
        n = int(acc)
        acc -= n
        if spk:
            if tone:
                tone_hz, tone_left = tone[0], tone[1] * 2   # 18.2 Hz ticks -> ours
            buf = []
            for _ in range(n):
                if tone_left > 0 and tone_hz:
                    sq_phase += tone_hz / rate
                    buf.append(0.25 if (sq_phase % 1.0) < 0.5 else -0.25)
                else:
                    buf.append(0.0)
            tone_left -= 1
            samples += buf
        else:
            for r, v in regs:
                opl.write(r, v)
            samples += [x * 0.18 for x in opl.render(n)]
    return rate, samples


def write_wav(path, rate, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32000)) for s in samples))


def stats(src):
    src.check()
    for song in src.songs:
        pats, order = song_patterns(song)
        ticks = sum(pats[o][0] for o in order)
        p = Player(src)
        p.play(song.name)
        p.out = []                      # (the song's patches: once, at INIT)
        pairs = batches = 0
        for _ in range(ticks):
            out, _ = p.tick()
            pairs += len(out)
            batches += bool(out)
        sp = Player(src, spk=True)
        sp.play(song.name)
        for _ in range(ticks):
            sp.tick()
        secs = ticks / TICK_HZ
        print("song %-8s %5.1f s loop: FM %5.1f pairs/s, %4.1f batches/s | speaker %4.1f calls/s"
              % (song.name, secs, pairs / secs, batches / secs, sp.calls / secs))
    for s in src.sfx:
        pairs = sum(len(w) for _, w in s.fmc) + 1
        ticks = sum(t for t, _ in s.fmc)
        print("sfx  %-8s prio %d group %d: %2d FM pairs over %3d ticks, %2d speaker calls"
              % (s.name, s.prio, s.group, pairs, ticks, sum(1 for _, hz in s.spkc if hz)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("emit")
    e.add_argument("outdir")
    e.add_argument("files", nargs="+")
    w = sub.add_parser("wav")
    w.add_argument("out")
    w.add_argument("--song")
    w.add_argument("--sfx")
    w.add_argument("--spk", action="store_true")
    w.add_argument("--secs", type=float, default=0.0)
    w.add_argument("files", nargs="+")
    s = sub.add_parser("stats")
    s.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    src = Source()
    try:
        for f in a.files:
            src.load(f)
        if a.cmd == "emit":
            print("rrsong: %s" % emit(src, a.outdir))
        elif a.cmd == "stats":
            stats(src)
        else:
            src.check()
            if bool(a.song) == bool(a.sfx):
                raise SongError("wav wants one of --song or --sfx")
            secs = a.secs
            if a.song and not secs:
                song = [x for x in src.songs if x.name == a.song][0]
                pats, order = song_patterns(song)
                secs = sum(pats[o][0] for o in order) / TICK_HZ
            rate, samples = render(src, "song" if a.song else "sfx", a.song or a.sfx, a.spk, secs)
            write_wav(a.out, rate, samples)
            print("rrsong: %s, %.1f s" % (a.out, len(samples) / float(rate)))
    except SongError as ex:
        print("rrsong: %s" % ex, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
