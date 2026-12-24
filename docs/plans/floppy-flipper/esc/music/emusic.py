#!/usr/bin/env python3
"""emusic - ESCAPEMENT's music, over tools/ffmusic.py (EMUSIC.md).

ffmusic.py is IMPORTED, never edited. What this file adds is little, and the engine has all of
it already (apps/flipper/ffsnd.inc, FLIPPER-SPEC 88.1):

  * `fittings N` in a song: an `order` line is a bar's row for EACH, `/` between them; packed as
    N order tables one after the other and flag bit 2. The guest reads table [fs_fit] as a bar
    begins. (640K's had four, always; the guest never counts them.) The bank is a version 2
    one: with no `fitting` lines in it a phrase's instrument is the one it names.
  * an effect FAMILY in sfx.map: NAME<k>+ is the effect of that name whose number is k more than
    the event's argument says (`cup0+`, `stroke1+`); bit 7 of the packed priority.
  * king.bmu is WRITTEN BY THIS FILE (`king`): it speeds up bar by bar, and no clock in the
    sequencer does, so every length in it is worked out.

    python3 emusic.py --selfcheck       # packed == source; the map against ../esim.py; every effect heard
    python3 emusic.py check [-v] [SONG]  # ffmusic's analysis of every song in every dress
    python3 emusic.py measure           # levels, pitch, what is under the tune, sting against song
    python3 emusic.py notes SONG [F]    # the note list, a bar a line
    python3 emusic.py sizes
    python3 emusic.py wav -o DIR        # everything, both devices
    python3 emusic.py page              # listen.html
    python3 emusic.py emit -o DIR       # ESND.BIN EM<n>.BIN EEVM.BIN emsndgen.inc
    python3 emusic.py king              # king.bmu again
    python3 emusic.py all               # king, selfcheck, check, measure, sizes, page
"""
import argparse
import copy
import math
import os
import re
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 5))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ffmusic as M                                                     # noqa: E402

BANK, SFXMAP = os.path.join(HERE, "bank.bmb"), os.path.join(HERE, "sfx.map")
# THE MANIFEST: song S is SONGS[S]. APPEND, never insert. The first three are PICK's 0, 1, 2 and
# sback0 .. sback2 stand together: the engine adds.
SONGS = ["clock", "king", "green", "midnight", "eattract", "sjob", "sruns", "smissed", "sover", "sbest",
         "slost", "stilt", "sback0", "sback1", "sback2"]
STINGS = [n for n in SONGS if n[0] == "s"]
FLAG_FIT = 4                            # a song's flag bit 2: an order table a fitting
DRESS = {"clock": ("under", "play"), "king": ("under", "play"), "green": ("under", "play"),
         "midnight": ("clock", "king", "green")}
FAMILY = {"CUP": 3, "WHEEL": 2, "KEY": 6, "LEVER": 3, "TRAP": 2, "MOUSE": 3, "PICK": 3, "HUNT": 5, "STROKE": 12, "CAUGHT": 2}


# ================================================================= the king
def king():
    """king.bmu. A row is ONE sub-tick, a pattern 240 (4.4 s), and it holds 4, 5, 6 .. 9 bars of 2/4."""
    P, HALF = 240, [4, 5, 6, 7, 8, 9, 9]                 # bars of 2/4 a pattern: 48, the tune's 24 of 4/4
    LEAD_IN = 40
    D0, D1 = [12.8, 12.6, 11.0, 9.2, 8.0, 7.0, 6.67], [12.2, 11.4, 9.0, 8.0, 7.0, 6.4, 6.67]
    e = lambda s: [None if x == "-" else x for x in s.split()]
    A = e("e f+ g a b g b - b- f+ b- - a f a - e f+ g a b g b >e >d b g b >d - - -")
    B = e("b >c+ >d+ >e >f+ >d+ >f+ - >g >d+ >g - >f+ >d+ >f+ - b >c+ >d+ >e >f+ >d+ >f+ - >g >d+ >g - >f+ - - -")
    tune = [(n, 3) for n in A] + [(n, 4) for n in A] + [(n, 4) for n in B] * 2 + [(n, 5) for n in A] * 2
    # what is under each half bar: root, chord
    ha = "Em Em FS FN Em Em G G".split()
    hb = "B B GS B B B GS B".split()
    harm = ha * 2 + hb * 2 + ha * 2
    ROOT_ = dict(Em="e2", FS="e2", FN="e2", G="g2", B="b1", GS="b1")
    FIF = dict(Em="b1", FS="e2", FN="e2", G="d2", B="f+2", GS="d+2")
    CH = dict(Em="[egb]", FS="[b->e]", FN="[a>e]", G="[gb>d]", B="[f+b>d+]", GS="[g>d+]")
    CO = dict(Em=4, FS=3, FN=3, G=3, B=3, GS=3)
    out, at = [], 0
    for p, h in enumerate(HALF):
        n, room = 4 * h, P - (LEAD_IN if p == 0 else 0)
        d = [D0[p] + (D1[p] - D0[p]) * (i + .5) / n for i in range(n)]
        k = room / sum(d)
        cum, t = [0], 0.0
        for x in d:
            t += x * k
            cum.append(int(round(t)))
        assert cum[-1] == room
        q = [5, 5, 4, 3, 3, 2, 2][p]
        vol = [8, 9, 11, 12, 13, 14, 15][p]
        L, S, C, T = [], [], [], []
        L.append("@box")
        if p == 0:
            L.append("r:%d" % LEAD_IN)
            S.append("@bow q6 v11 e:%d @pizz" % LEAD_IN)
            C.append("r:%d" % LEAD_IN)
            T.append("v9 i:20 v8 n:20")
        S.append("q%d v%d" % ([40, 38, 30, 24, 1, 1, 1][p], vol + 1 if vol < 15 else 15))
        C.append("v%d" % max(5, vol - 3))
        i = 0
        while i < n:
            nm, octv = tune[at + i]
            j = i + 1
            while j < n and tune[at + j][0] is None:
                j += 1
            ln = cum[j] - cum[i]
            up = 0 if nm is None else nm.count(">")
            w = "r:%d" % ln if nm is None else "o%d q%d v%d %s:%d" % (octv + up, q, min(15, vol + (1 if i % 4 == 0 else 0)), nm.lstrip(">"), ln)
            L.append(w)
            i = j
        for b in range(h):
            a, m, z = cum[4 * b], cum[4 * b + 2], cum[4 * b + 4]
            x = harm[(at // 4) + b]
            nt, o = (ROOT_[x] if b % 2 == 0 or p > 3 else FIF[x]), 0
            S.append("o%s %s:%d" % (nt[-1], nt[:-1], z - a) if p < 4 else
                     "o%s %s:%d >%s:%d" % (nt[-1], nt[:-1], m - a, nt[:-1], z - m))
            c1 = cum[4 * b + 1] if p > 4 else m
            C.append("r:%d" % (z - a) if p < 1 else "r:%d o%d q2 %s:%d" % (m - a, CO[x], CH[x], z - m))
            v = min(15, vol + 1)
            if p < 4:
                T.append("v%d i:%d v%d n:%d" % (max(9, vol), m - a, max(8, vol - 1), z - m))
            else:
                T.append("v%d k:%d v%d %s:%d %s:%d" % (v, m - a, vol - 1, "n", cum[4 * b + 3] - m, "I" if p < 6 else "K", z - cum[4 * b + 3]))
        at += n
        tidy = lambda w: re.sub(r"\s+", " ", " ".join(w))
        for kind, nm, w in (("lead", "K", L), ("bass", "B", S), ("chord", "C", C), ("drum", "T", T)):
            out.append("%-5s %s%d = %s |" % (kind, nm, p + 1, thin(tidy(w))))
    E8 = 15                                              # under: two bars of 4/4 a pattern, an eighth 15

    def run(notes, octv, vol):
        w, i, last = ["o%d q9" % octv], 0, None
        while i < len(notes):
            j = i + 1
            while j < len(notes) and notes[j] is None:
                j += 1
            nm = notes[i]
            v = vol + (2 if i % 4 == 0 else 0)
            w.append("o%d v%d %s:%d" % (octv + nm.count(">"), v, nm.lstrip(">"), E8 * (j - i)))
            i = j
        return thin(" ".join(w))
    for nm, notes, o in (("u1", A[:16], 4), ("u2", A[16:], 4), ("u3", B[:16], 4), ("u4", B[16:], 4), ("u5", A[:16], 5), ("u6", A[16:], 5)):
        out.append("lead  %s = @com %s |" % (nm, run(notes, o, 10)))
    out.append("lead  u7 = @com o4 q9 v11 e:120 v9 <b:60 b:60 |")
    P9 = "@pizz q108 v9 "
    out += ["bass  a1 = " + P9 + "o2 e:120 e:120 |", "bass  a2 = " + P9 + "o2 e:120 g:120 |",
            "bass  a3 = " + P9 + "o1 b:120 b:120 |",
            "chord c1 = v6 o3 r:60 [b>e]:180 |", "chord c2 = v6 o3 r:60 [b>e]:120 [b>d]:60 |",
            "chord c3 = v6 o3 r:60 [b>f+]:180 |",
            "drum  t1 = v10 i:60 v8 n:60 v10 i:60 v8 n:60 |"]
    under = ["u1 a1 c1 t1", "u2 a2 c2 t1", "u5 a1 c1 t1", "u6 a2 c2 t1", "u3 a3 c3 t1", "u4 a3 c3 t1", "u7 a1 - t1"]
    for p in range(7):
        out.append("order %s / K%d B%d C%d T%d" % (under[p], p + 1, p + 1, p + 1, p + 1))
    head = """; ESCAPEMENT - "In the Hall of the Mountain King" (Edvard Grieg, Peer Gynt, 1875), in TWO
; FITTINGS (clock.bmu's head says how). WRITTEN BY emusic.py (`king`), which is where to
; change it: the whole point of the piece is that it speeds up, the sequencer has one
; tempo a song, and so A ROW HERE IS ONE SUB-TICK and every length is worked out.
;
; E minor. A pattern is 240 rows, 4.4 s, and holds MORE BARS OF 2/4 EACH TIME: 4, 5, 6, 7, 8,
; 9, 9, so a pattern's end is always a bar line, and the tune goes from 131 to 246 to the
; quarter without a step in it. The 24 bars of the first statement, as Grieg has them:
; the theme twice, twice in the dominant, twice at home; low, then an octave up, then
; two. 30.8 s; then one held low note, a tick and a tock, and it creeps in again.
;   under   the lid down, 109 to the quarter and STEADY, two bars of 4/4 a pattern: the
;           theme, the theme an octave up, the dominant, and two bars of standing still
;   play    louder bar by bar; on tiptoe at first (the tune, a bass, a tick), chords from
;           the second pattern, the bass in octaves and the drum from the fifth
song king "In the Hall of the Mountain King"
fittings 2
groove 1
unit 4
rows 240
spkbass
dissonant
scale e f+ g a b d b- f c c+ d+
voice lead com
voice bass pizz
voice chord com
voice drum tick
"""
    open(os.path.join(HERE, "king.bmu"), "w").write(head + "\n".join(out) + "\nloop 0\n")


def thin(s):
    """no `o5`, `q3`, `v9` said twice running"""
    now, out = {}, []
    for w in s.split():
        k = w[0] if re.match(r"^[oqv]\d+$", w) else None
        if k and now.get(k) == w:
            continue
        if k:
            now[k] = w
        out.append(w)
        if w == ">" or w == "<" or (">" in w or "<" in w) and "[" not in w:
            now.pop("o", None)
    return " ".join(out)


# ============================================================== the sources
def load_song(name, bank):
    """-> a Song whose .orders is its order tables: one, or one a fitting"""
    path, nf = os.path.join(HERE, name + ".bmu"), [1]

    def line_(line):
        m = re.match(r"^fittings\s+(\d)", line)
        if m:
            nf[0] = int(m.group(1))
            return ""
        if nf[0] > 1 and re.match(r"^order\s", line):
            rows = [x.split() for x in line.split(";")[0][5:].split("/")]
            if len(rows) != nf[0] or any(len(r) != 4 for r in rows):
                raise M.ScoreError("%s: an order line is %d rows of four: %s" % (name, nf[0], line))
            return "\n".join("order " + " ".join(r) for r in rows)
        return line
    f = tempfile.NamedTemporaryFile("w", suffix="-%s.bmu" % name, delete=False)
    f.write("\n".join(line_(x) for x in open(path, encoding="utf-8").read().split("\n")))
    f.close()
    try:
        s = M.parse_song(f.name, bank)
    except M.ScoreError as e:
        raise M.ScoreError("%s: %s" % (name, e))
    finally:
        os.unlink(f.name)
    s.orders = [s.order[k::nf[0]] for k in range(nf[0])]
    s.order = s.orders[0]
    if not 0 <= s.loop < len(s.order):
        raise M.ScoreError("%s: loop %d is outside the order" % (name, s.loop))
    return s


def dressed(s, f):
    """fitting f of a song as a stock ffmusic song"""
    v = copy.copy(s)
    v.id = s.id if len(s.orders) == 1 else "%s/%s" % (s.id, DRESS[s.id][f])
    v.order = s.orders[f]
    v.orders = [v.order]
    return v


def plain(s, bank):
    """a song's part as ffmusic packs it, with an order table a fitting"""
    if len(s.orders) == 1:
        return M.build_song(s, bank)
    a = copy.copy(s)
    a.order = [r for o in s.orders for r in o]
    p = bytearray(M.build_song(a, bank))
    p[9] = len(s.orders[0])
    p[11] |= FLAG_FIT
    return bytes(p)


def tight(p):
    """The same part, smaller, and it plays the same to the sub-tick: a REST BEHIND A NOTE is the note's
    own wait (its key goes up by its gate, which is another byte), and one that ends a phrase is
    what a phrase's end is. 250 bytes over all the songs; the selfcheck holds it to plain()."""
    oo, po, so = struct.unpack_from("<HHH", p, 12)
    n = (so - po) // 2
    ptr = struct.unpack_from("<%dH" % n, p, po)
    shapes, blobs = p[so:min(ptr)], []
    for o in ptr:
        evs = []
        while p[o] != M.EV_END:
            if p[o] == M.EV_REST:
                last = evs[-1] if evs else None
                if last and last[0] < 0x80 and last[1] + p[o + 1] < 255:
                    last[1] += p[o + 1]             # (note, WAIT, gate) and (rest, WAIT)
                else:
                    evs.append([M.EV_REST, p[o + 1]])
                o += 2
            else:
                k = 3 if p[o] < 0x80 else 1
                evs.append(list(p[o:o + k]))
                o += k
        while evs and evs[-1][0] == M.EV_REST:
            evs.pop()
        blobs.append(b"".join(map(bytes, evs)) + bytes([M.EV_END]))
    out, at = bytearray(p[:po]), so + len(shapes)
    for b in blobs:
        out += struct.pack("<H", at)
        at += len(b)
    return bytes(out) + shapes + b"".join(blobs)


def build_song(s, bank):
    return tight(plain(s, bank))


# All of it lies behind the first collision map, in one chunk with it. THE CHUNK MAY BE 64,000 BYTES: a CGA's
# and a Hercules's staging buffer is the chunk, 1,024 and what makes whole sectors, in 16 bits (tools/fftable.py
# stage, flipper.asm ff_claimall). (tools/ffescshow.py stops at 64,256, which is 256 too late)
ROOM = 64000 - 160 * 320
NFIT = 3                                # the order tables tools/ffescshow.py gives every fitted song


def block(all_):
    """the bytes there, as tools/ffescshow.py lays them: each part on a paragraph"""
    bank, songs, snd, parts = all_
    up = lambda n: (n + 15) // 16 * 16
    return sum(up(len(parts[s.id]) + 4 * len(s.orders[0]) * (NFIT - len(s.orders) if len(s.orders) > 1 else 0)) for s in songs) + up(len(snd))


def load():
    bank = M.parse_bank(BANK)
    songs = [load_song(n, bank) for n in SONGS]
    return bank, songs, M.build_snd(bank), {s.id: build_song(s, bank) for s in songs}


# ============================================ the sequencer, with the fittings
class ESeq(M.Seq):
    START = 0

    def __init__(self, *a, **k):
        self.fit = ESeq.START               # [fs_fit]
        super().__init__(*a, **k)

    def load_pattern(self):
        keep = self.ooff
        if self.flags & FLAG_FIT:
            self.ooff += 4 * self.fit * self.olen
        super().load_pattern()
        self.ooff = keep


STOCK, _apply = M.Seq, M.apply_op


def apply_op(q, op, chip=None):
    if op[0] == "fit":
        q.fit = op[1]
        return None
    return _apply(q, op, chip)


M.Seq, M.apply_op = ESeq, apply_op


class at:
    """with at(f): new sequencers start with [fs_fit] = f"""
    def __init__(self, f):
        self.f = f

    def __enter__(self):
        self.old, ESeq.START = ESeq.START, self.f

    def __exit__(self, *a):
        ESeq.START = self.old


def every(songs):
    """(song, fitting, its name) of all that plays"""
    for s in songs:
        for f in range(len(s.orders)):
            yield s, f, s.id if len(s.orders) == 1 else "%s-%s" % (s.id, DRESS[s.id][f])


# ============================================================ the event map
def load_map(bank):
    """-> [(event, number or None, effect or None, family or None: its first member's argument,
       priority, music)]"""
    rows = []
    for raw in open(SFXMAP, encoding="utf-8"):
        t = raw.split(";")[0].split()
        if not t:
            continue
        if len(t) != 5:
            raise M.ScoreError("sfx.map: EVENT NO EFFECT PRIO MUSIC: %s" % raw.strip())
        fx = None if t[2] == "-" else t[2].rstrip("+")
        if fx and fx not in bank.sfx:
            raise M.ScoreError("sfx.map: no effect %s" % fx)
        fam = int(re.search(r"\d+$", fx).group()) if t[2].endswith("+") else None
        rows.append((t[0], None if t[1] == "-" else int(t[1]), fx, fam, int(t[3]), t[4]))
    return rows


def pack_map(bank):
    """two bytes an event: the effect (0FFh none; a family's LESS its first argument, so that the
       argument is added to it), the priority (0 its own; bit 7 a family)"""
    rows = [r for r in load_map(bank) if r[1] is not None]
    fxn = list(bank.sfx)
    out = bytearray([0xFF, 0] * (max(r[1] for r in rows) + 1))
    for name, no, fx, fam, prio, music in rows:
        out[2 * no] = 0xFF if fx is None else fxn.index(fx) - (fam or 0)
        out[2 * no + 1] = prio | (0x80 if fam is not None else 0)
    return bytes(out)


# ================================================================== checks
def selfcheck():
    bank, songs, snd, parts = load()
    bad, keys = [], 0
    for s, f, nm in every(songs):
        v, sp = dressed(s, f), parts[s.id]
        want, n = M.source_notes(v, bank)
        with at(f):
            q = ESeq(snd, sp)
            q.keylog = []
            for _ in range(n):
                q.step()
        got = sorted(q.keylog)
        keys += len(got)
        if got != want:
            bad.append("%s: the part's notes are not the source's" % nm)
        for arm in ("spk", "fm"):
            for fps in (35, 25):
                with at(f):
                    a = M.play(snd, sp, arm, n / M.TICK_HZ, fps)
                M.Seq = STOCK
                b = M.play(snd, M.build_song(v, bank), arm, n / M.TICK_HZ, fps)
                M.Seq = ESeq
                if a != b:
                    bad.append("%s %s: the fitted song and its stock twin send different things" % (nm, arm))
    for s, f, nm in every(songs):                # tight() changes nothing that is heard or sent
        p, t = plain(s, bank), M.song_ticks(parts[s.id])
        for arm, fps in ((a, r) for a in ("spk", "fm") for r in (0, 35, 30, 25)):
            with at(f):
                if M.play(snd, p, arm, 2 * t / M.TICK_HZ, fps) != M.play(snd, parts[s.id], arm, 2 * t / M.TICK_HZ, fps):
                    bad.append("%s: packed tight it sends something else (%s, %d)" % (nm, arm, fps))
    if block((bank, songs, snd, parts)) > ROOM:
        bad.append("the music is %d bytes behind the map, and there is room for %d" % (block((bank, songs, snd, parts)), ROOM))
    if len({len(o) for s in songs[:3] for o in s.orders}) and any(len({len(o) for o in s.orders}) != 1 for s in songs):
        bad.append("a song's fittings are not the same length")
    bad += M.seg_problems(bank, BANK)
    names = list(bank.insts)
    if [n for n in names[:32] if n.startswith("fx")] and len([n for n in names if not n.startswith("fx")]) > 32:
        bad.append("more than 32 instruments a song can name")
    # the map: the model's numbers, every event, every effect, the families whole
    sys.path.insert(0, os.path.dirname(HERE))
    from esim import EV
    rows, fxn, used = load_map(bank), list(bank.sfx), set()
    here = {r[0]: r[1] for r in rows if r[1] is not None}
    for nm in sorted(set(EV) | set(here)):
        if EV.get(nm) != here.get(nm):
            bad.append("sfx.map: %s is %s in esim.py, %s here" % (nm, EV.get(nm), here.get(nm)))
    for name, no, fx, fam, prio, music in rows:
        if fx:
            i = fxn.index(fx)
            mem = fxn[i:i + (FAMILY[name] if fam is not None else 1)]
            used |= set(mem)
            if fam is not None:
                stem = re.sub(r"\d+$", "", fx)
                if mem != ["%s%d" % (stem, fam + k) for k in range(FAMILY[name])] or len({bank.sfx[x].prio for x in mem}) != 1:
                    bad.append("sfx.map: %s's family is broken: %s" % (name, mem))
        for w in music.split(","):
            k, _, x = w.partition("=")
            if k in ("sting", "cut") and x.rstrip("+") not in SONGS:
                bad.append("sfx.map: %s names the song %s" % (name, x))
    bad += ["the effect %s is played by nothing" % x for x in fxn if x not in used]
    # each effect sounds on each device at every phase of the frame clock, alone and straight
    # after one on another patch
    for i, nm in enumerate(fxn):
        for arm in ("spk", "fm"):
            if arm == "spk" and bank.sfx[nm].spk == []:
                continue
            for after in ((None,) if arm == "spk" else (None, "hoot", "flipl")):
                miss = 0
                for ph in range(12):
                    for fps in (35, 30, 25):
                        q = ESeq(snd, None, arm)
                        chip = M.Chip(q) if arm == "fm" else None
                        if after:
                            q.trigger(fxn.index(after))
                            for _ in range(40):
                                q.frame(M.FPS_PERIOD[fps])
                                chip.frame()
                        q.acc = ph * M.SUB // 12
                        q.trigger(i)
                        heard = 0
                        for _ in range(8):
                            q.frame(M.FPS_PERIOD[fps])
                            if arm == "spk":
                                a = q.spk_out()
                                heard += bool(a and a[0])
                            else:
                                heard += any(r == 0xB0 + M.FX_CH and v & 0x20 for r, v in chip.frame())
                        miss += not heard
                if miss > (arm == "spk"):
                    bad.append("the effect %s is not heard on %s (after %s) at %d of 36 phases" % (nm, arm, after, miss))
    print("emusic selfcheck: %d songs in %d dresses (%d keys), %d effects, %d events: %d problem(s)"
          % (len(songs), len(list(every(songs))), keys, len(fxn), len(here), len(bad)))
    for x in bad:
        print("  FAIL " + x)
    return not bad


# A tune's fast inner notes the AdLib is allowed to miss a round, at 25 pictures a second and no more:
# the King's comb goes in 16ths over a galloping bass, and eight registers a picture do not hold it all
MISS = {("midnight-king", 25): 10}


def lateness(snd, parts, songs):
    """how late the AdLib strikes. A song is heard on its second time round, all its patches on
       the chip; a sting (and midnight, and a song just chosen) over what it is really asked for
       in: each song in each dress, two bars and a bit in"""
    finds, rows = [], []
    base = [(s, f, nm) for s, f, nm in every(songs) if s.id in SONGS[:3]]
    for s, f, nm in every(songs):
        for fps in (35, 25):
            per, worst, lost = M.FPS_PERIOD[fps], {}, 0
            for b, bf, _ in ([(s, f, nm)] if s.id not in STINGS else base):
                with at(bf):
                    q = ESeq(snd, parts[b.id])
                chip = M.Chip(q)
                fr = lambda t: int(t * M.PIT_HZ / per)
                n0 = fr(M.song_ticks(parts[s.id]) / M.TICK_HZ if b is s else 5.0)
                for _ in range(n0):
                    q.frame(per)
                    chip.frame()
                if b is not s:
                    q.sting(parts[s.id])
                chip.late, q.dropped = [], []
                for _ in range(fr(M.song_ticks(parts[s.id], True) / M.TICK_HZ)):
                    q.frame(per)
                    chip.frame()
                lost = max(lost, len(q.dropped))
                for v, l, t in chip.late:
                    if v < 6:
                        worst[v] = max(worst.get(v, 0), l)
            rows.append((nm, fps, worst, lost))
            if lost > MISS.get((nm, fps), 0):
                finds.append("%s: %d key(s) never struck at %d a second" % (nm, lost, fps))
            if worst.get(0, 0) > 2 or max(worst.values()) > (8 if s.id in STINGS else 3):
                finds.append("%s: struck %d frames late at %d a second (by voice %s)" % (nm, max(worst.values()), fps, worst))
    return finds, rows


def check(verbose=False, only=None):
    """ffmusic's check_song on every song in every dress (the notes, the speaker), and lateness()
       for the AdLib in place of its own, which counts a patch's first loading as a fault"""
    bank, songs, snd, parts = load()
    finds = []
    M.Seq = STOCK
    for s, f, nm in every(songs):
        if only and not nm.startswith(only):
            continue
        v = dressed(s, f)
        finds += [x for x in M.check_song(v, M.build_song(v, bank), snd, bank, [35, 30, 25], verbose)
                  if "late in the loop" not in x and "never struck" not in x]
    M.Seq = ESeq
    more, rows = lateness(snd, parts, songs)
    print("the AdLib's strikes, frames late at worst, at 35 / 25 a second (lead bass chord chord chord drum):")
    for (nm, _, w, _), (_, _, w2, _) in zip(rows[::2], rows[1::2]):
        print("  %-16s %s / %s" % (nm, *["".join("%d" % x[v] if v in x else "." for v in range(6)) for x in (w, w2)]))
    finds += more
    print("emusic check: %d finding(s)" % len(finds))
    for x in finds:
        print("  " + x)
    return not finds


def notes(name, f=0):
    bank, songs, snd, parts = load()
    v = dressed(next(x for x in songs if x.id == name), f)
    for i, r in enumerate(v.order):
        print("%2d %-3s %-4s %-4s %-3s " % ((i,) + tuple(r)) + ("" if r[0] == "-" else " ".join(
            ("%s:%d" % (M.note_name(e.notes[0]), e.rows)) if e.notes else ".:%d" % e.rows for e in v.phrases[r[0]][1])))


def sizes():
    bank, songs, snd, parts = load()
    up = lambda n: (n + 15) // 16 * 16
    tot, room = len(snd), up(len(snd))
    print("ESND.BIN  %5d  %d instruments, %d effects (%d for the speaker alone)" % (
        len(snd), len(bank.insts), len(bank.sfx), sum(bool(x.spk) for x in bank.sfx.values())))
    for i, s in enumerate(songs):
        p = parts[s.id]
        tot += len(p)
        room += up(len(p))
        print("EM%-2d      %5d  %-9s %-34s %2d patterns, a pass %.2f s, the loop %.2f s%s" % (
            i, len(p), s.id, s.name, len(s.orders[0]), M.song_ticks(p) / M.TICK_HZ, M.song_ticks(p, True) / M.TICK_HZ,
            " (%d dresses)" % len(s.orders) if len(s.orders) > 1 else ""))
    m = len(pack_map(bank))
    print("the map   %5d\ntotal     %5d bytes; %d with each part on a paragraph; %d in the table's file, %d left of %d"
          % (m, tot + m, room, block((bank, songs, snd, parts)), ROOM - block((bank, songs, snd, parts)), ROOM))
    return tot + m


def emit(d):
    bank, songs, snd, parts = load()
    os.makedirs(d, exist_ok=True)
    w = lambda n, b: open(os.path.join(d, n), "wb").write(b)
    w("ESND.BIN", snd)
    w("EEVM.BIN", pack_map(bank))
    L = ["; GENERATED by docs/plans/floppy-flipper/esc/music/emusic.py - do not edit.", "FS_NFX equ %d" % len(bank.sfx)]
    L += ["FSX_%-11s equ %d" % (n.upper(), i) for i, n in enumerate(bank.sfx)]
    for i, s in enumerate(songs):
        w("EM%d.BIN" % i, parts[s.id])
        L.append("FS_SONG_%-9s equ %-3d ; %s, %d bytes" % (s.id.upper(), i, s.name, len(parts[s.id])))
    open(os.path.join(d, "emsndgen.inc"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", default="sizes",
                    choices="check measure notes sizes wav page emit king all".split())
    ap.add_argument("args", nargs="*")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("-v", action="store_true")
    ap.add_argument("-o", default=os.path.join(tempfile.gettempdir(), "emusic"))
    a = ap.parse_args()
    try:
        ok = True
        if a.cmd in ("king", "all"):
            king()
        if a.selfcheck or a.cmd == "all":
            ok = selfcheck()
        if a.cmd in ("check", "all"):
            ok = check(a.v, *a.args[:1]) and ok
        if a.cmd == "notes":
            notes(a.args[0], *map(int, a.args[1:2]))
        if a.cmd == "sizes" and not a.selfcheck or a.cmd == "all":
            sizes()
        if a.cmd == "emit":
            emit(a.o)
        if a.cmd in ("measure", "wav", "page", "all"):
            import emlab
            for c in ("measure", "page") if a.cmd == "all" else (a.cmd,):
                getattr(emlab, c)(a)
        sys.exit(0 if ok else 1)
    except M.ScoreError as e:
        sys.exit("emusic: %s" % e)
