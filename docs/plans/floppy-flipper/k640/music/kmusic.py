#!/usr/bin/env python3
"""kmusic - the 640K table's music, over tools/ffmusic.py (KMUSIC.md).

ffmusic.py is IMPORTED, never edited: its parser, packer, sequencer model,
chip model, renders and checks do the work, and this file adds the three
things the table asks for, as subclasses and wrappers of them:

  * FITTINGS. `fitting` lines in the bank and `fittings 4` in a song
    (bank.bmb's and turnkey.bmu's heads). Packed: a table of 16 bytes after
    the sound part's 16-byte header (its version byte 3), four a fitting -
    what becomes of a lead's instrument, the bass's, the chords', and the
    channels kept - and, for a
    fitted song, flag bit 2 and FOUR order tables where there was one.
    KSeq is the sequencer with them: [fit] is read at each bar line.
  * the HANG (HLT): KSeq.hang - the tune stops on a stuck note and goes on.
  * an effect FAMILY in sfx.map: NAME+ is NAME's number plus the event's
    argument (NAME+7: its low three bits); bits 7 and 6 of the packed priority.

    python3 kmusic.py --selfcheck        # packed == source, every song, every fitting
    python3 kmusic.py check [-v]         # ffmusic's analysis, every song at every fitting
    python3 kmusic.py switch             # every pair of fittings, both arms, on the bar
    python3 kmusic.py measure            # the audio: pitch, loudness, spectra
    python3 kmusic.py cost               # against Event Horizon's songs, a fitted estimate
    python3 kmusic.py notes [SONG] [F]   # the note list, a bar a line
    python3 kmusic.py sizes
    python3 kmusic.py wav -o DIR         # every song, both arms (turnkey: each fitting)
    python3 kmusic.py preview            # preview/*.mp3 (ffmpeg)
    python3 kmusic.py emit -o DIR        # KSND.BIN KM<n>.BIN KEVM.BIN kmsndgen.inc
"""
import argparse
import copy
import math
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 5))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ffmusic as M                                                     # noqa: E402

BANK = os.path.join(HERE, "bank.bmb")
SFXMAP = os.path.join(HERE, "sfx.map")
# THE MANIFEST: song S is SONGS[S]. APPEND, never insert.
SONGS = ["turnkey",
         "kdebug", "kmemtest", "kbench", "krecalc", "ksaver", "kboot",      # the programs, 1 - 5, and BOOT
         "scard", "sfull", "s640", "shalt", "sdisk", "sextra", "sparity", "sdrain", "sover",
         "kattract"]
STINGS = [n for n in SONGS if n[0] == "s"]
NFIT = 4
FLAG_FIT = 4                    # a song's flag bit 2: four order tables
FAM = 9                         # the lead instruments a `+N` moves: 0 .. 8
FITNAME = ["0 beep", "1 bass+arp", "2 drums", "3 full"]


# ---------------------------------------------------------------------------
# the sources
# ---------------------------------------------------------------------------

def _stock(path, drop):
    """the file with the lines `drop` takes out (or rewrites) -> a temporary
       ffmusic.py can read; line numbers are kept"""
    out = [drop(x) for x in open(path, encoding="utf-8").read().split("\n")]
    f = tempfile.NamedTemporaryFile("w", suffix="-" + os.path.basename(path), delete=False)
    f.write("\n".join(out))
    f.close()
    return f.name


def load_bank():
    fits = {}

    def drop(line):
        m = re.match(r"^fitting\s+(\d)\s+lead\s+(\S+)\s+bass\s+(\w+)\s+chord\s+(\w+)\s+"
                     r"channels\s+([lbcd ]+?)\s*(;.*)?$", line)
        if m:
            fits[int(m.group(1))] = (m.group(2), m.group(3), m.group(4), m.group(5).split())
            return ""
        return line
    tmp = _stock(BANK, drop)
    try:
        b = M.parse_bank(tmp)
    finally:
        os.unlink(tmp)
    names = list(b.insts)
    tab = []
    for f in range(NFIT):
        lead, bass, chord, chans = fits[f]
        mp = (0 if lead == "as-written" else
              0x80 | names.index(lead[1:]) if lead[0] == "=" else int(lead[1:]))
        tab.append((mp, names.index(bass), names.index(chord), sum(1 << "lbcd".index(c) for c in chans)))
    b.fit = tab
    return b


def load_song(name, bank):
    """-> a Song whose .orders is its order table(s): one, or NFIT of them"""
    path = os.path.join(HERE, name + ".bmu")
    fitted = [False]

    def drop(line):
        if re.match(r"^fittings\s+4\b", line):
            fitted[0] = True
            return ""
        if fitted[0] and re.match(r"^order\s", line):
            rows = [x.split() for x in line.split(";")[0][5:].split("/")]
            if len(rows) != NFIT or any(len(r) != 4 for r in rows):
                raise M.ScoreError("%s: a fitted order is four rows of four: %s" % (name, line))
            return "\n".join("order " + " ".join(r) for r in rows)
        return line
    tmp = _stock(path, drop)
    try:
        s = M.parse_song(tmp, bank)
    except M.ScoreError as e:
        raise M.ScoreError("%s: %s" % (name, e))
    finally:
        os.unlink(tmp)
    s.path = path
    s.orders = [s.order[f::NFIT] for f in range(NFIT)] if fitted[0] else [s.order]
    s.order = s.orders[0]
    if not 0 <= s.loop < len(s.order):
        raise M.ScoreError("%s: loop %d is outside the order" % (name, s.loop))
    return s


def fit_song(s, bank, f):
    """fitting f of a song as a STOCK song: its own order (or its one order less
       the channels the fitting drops), the lead's instruments as they become"""
    v = copy.deepcopy(s)
    v.id = "%s/%d" % (s.id, f)
    names = list(bank.insts)
    mp, bass, chord, mask = bank.fit[f]
    v.order = list(s.orders[f]) if len(s.orders) > 1 else [
        tuple(nm if mask >> c & 1 else "-" for c, nm in enumerate(r)) for r in s.orders[0]]
    v.orders = [v.order]

    def become(n):
        i = names.index(n)
        return names[mp & 0x7F] if mp & 0x80 else names[i + mp] if i < FAM else n
    v.voice[M.CH_LEAD] = become(s.voice[M.CH_LEAD])
    v.voice[M.CH_BASS], v.voice[M.CH_CHORD] = names[bass], names[chord]
    for kind, evs in v.phrases.values():
        for e in evs:
            if e.inst and kind != M.CH_DRUM:
                e.inst = become(e.inst) if kind == M.CH_LEAD else v.voice[kind]
    return v


# ---------------------------------------------------------------------------
# packing
# ---------------------------------------------------------------------------

def build_song(s, bank):
    if len(s.orders) == 1:
        return M.build_song(s, bank)
    a = copy.copy(s)
    a.order = [r for o in s.orders for r in o]
    p = bytearray(M.build_song(a, bank))
    p[9] = len(s.orders[0])
    p[11] |= FLAG_FIT
    return bytes(p)


def build_snd(bank):
    """ffmusic's sound part with the fittings' 16 bytes after its header (every
       offset in it 16 more) and version 3"""
    p = M.build_snd(bank)
    h = list(struct.unpack_from("<6H", p, 4))
    nrec = (h[4] - h[3]) // 2           # xoff .. emoff: a word an effect record
    out = bytearray(p)
    out[2] = 3
    struct.pack_into("<6H", out, 4, *[x + 16 for x in h])
    for i in range(nrec):
        o = h[3] + 2 * i
        struct.pack_into("<H", out, o, struct.unpack_from("<H", p, o)[0] + 16)
    fit = b"".join(bytes(x) for x in bank.fit)
    return bytes(out[:16]) + fit + bytes(out[16:])


# ---------------------------------------------------------------------------
# the sequencer: ffmusic's Seq with the fittings and the hang
# ---------------------------------------------------------------------------

SEQ0 = M.Seq
_apply0 = M.apply_op


class KSeq(SEQ0):
    START = 3                           # the fitting a new sequencer starts at

    def __init__(self, *a, **k):
        self.fit = self.fitn = KSeq.START       # fs_fit asked for; fs_fitn, this bar's
        self.hung, self.forced = 0, False
        super().__init__(*a, **k)

    def load_pattern(self):
        self.fitn = f = self.fit        # THE SWITCH: here and nowhere else
        ooff = self.ooff
        if self.flags & FLAG_FIT:
            self.ooff += 4 * f * self.olen
        super().load_pattern()
        self.ooff = ooff
        if not self.flags & FLAG_FIT:
            mask = self.p[16 + 4 * f + 3]
            for c in range(4):
                if not mask >> c & 1:
                    self.cptr[c] = 0

    def key(self, c, note, gate):
        if c == M.CH_DRUM:
            return super().key(c, note, gate)
        i = self.cinst[c]
        x = self.p[16 + 4 * self.fitn + c]
        if c == M.CH_LEAD:
            x = x & 0x7F if x & 0x80 else i + x if i < FAM else i
        self.cinst[c] = x
        super().key(c, note, gate)
        self.cinst[c] = i

    # HLT: fs_hang.  The song's clock stands; the lead is left (or put) down
    # on its last note at the pitch it had, the bass with it if it was down;
    # everything struck rings out.  Effects go on.
    def hang(self, sub):
        if self.stg or not self.live:
            return
        self.hung = sub
        lead = self.v[0]
        if not lead.on and lead.note:
            lead.on, lead.retrig, self.forced = 1, 1, True
            lead.pitch = lead.note << 8
            self.dirty |= 1

    def step(self):
        if self.hung:
            self.fx_tick()
            self.hung -= 1
            if not self.hung and self.forced:
                self.forced, self.v[0].on, self.v[0].age = False, 0, 0
                self.dirty |= 1
            return
        super().step()

    def spk_choice(self):
        if self.hung and not self.fx[0].ptr:
            return self.v[0].pitch, self.hung, 0x500
        return super().spk_choice()


def apply_op(q, op, chip=None):
    if op[0] == "fit":
        q.fit = op[1]
    elif op[0] == "hang":
        q.hang(op[1])
    else:
        return _apply0(q, op, chip)


M.Seq, M.apply_op = KSeq, apply_op


class stock:
    """with stock(): ffmusic's own sequencer (a fitting expanded by fit_song)"""
    def __enter__(self):
        M.Seq = SEQ0

    def __exit__(self, *a):
        M.Seq = KSeq


class at:
    """with at(f): new sequencers start at fitting f"""
    def __init__(self, f):
        self.f = f

    def __enter__(self):
        self.old, KSeq.START = KSeq.START, self.f

    def __exit__(self, *a):
        KSeq.START = self.old


def load():
    bank = load_bank()
    songs = [load_song(n, bank) for n in SONGS if os.path.exists(os.path.join(HERE, n + ".bmu"))]
    return bank, songs, build_snd(bank), {s.id: build_song(s, bank) for s in songs}


# ---------------------------------------------------------------------------
# the event map
# ---------------------------------------------------------------------------

def load_map(bank):
    rows, n = [], 0
    for raw in open(SFXMAP, encoding="utf-8"):
        t = raw.split(";")[0].split()
        if not t:
            continue
        if len(t) != 5:
            raise M.ScoreError("sfx.map: EVENT NO EFFECT PRIO MUSIC: %s" % raw.strip())
        fam = 0xC0 if t[2].endswith("+7") else 0x80 if t[2].endswith("+") else 0
        fx = None if t[2] == "-" else t[2].split("+")[0]
        if fx and fx not in bank.sfx:
            raise M.ScoreError("sfx.map: no effect %s" % fx)
        rows.append((t[0], None if t[1] == "-" else int(t[1]), fx, fam, int(t[3]), t[4]))
    return rows


def pack_map(bank):
    rows = [r for r in load_map(bank) if r[1] is not None]
    fxn = list(bank.sfx)
    out = bytearray([0xFF, 0] * (max(r[1] for r in rows) + 1))
    for name, no, fx, fam, prio, music in rows:
        out[2 * no] = 0xFF if fx is None else fxn.index(fx)
        out[2 * no + 1] = prio | fam
    return bytes(out)


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------

def selfcheck():
    bank, songs, snd, parts = load()
    probs = []
    names = list(bank.insts)
    if names[0] != "beep" or [n[1:] for n in names[1:9]] != [n[1:] for n in names[9:17]]:
        probs.append("the bank's first 17 instruments are not the beep and two families")
    if len([n for n in names if not n.startswith("fx")]) > 32:
        probs.append("more than 32 instruments a song can name")
    snd0 = M.build_snd(bank)
    nkeys = 0
    for s in songs:
        sp = parts[s.id]
        if len(set(len(o) for o in s.orders)) != 1:
            probs.append("%s: its fittings are not the same length" % s.id)
        for f in range(NFIT):
            v = fit_song(s, bank, f)
            want, n = M.source_notes(v, bank)
            with at(f):
                q = KSeq(snd, sp)
                q.keylog = []
                for t in range(n):
                    q.step()
            got = sorted(q.keylog)
            nkeys += len(got)
            if got != want:
                k = next((i for i, (a, b) in enumerate(zip(want, got)) if a != b), min(len(got), len(want)))
                probs.append("%s fitting %d: the part's notes are not the source's, from the %dth: %s / %s"
                             % (s.id, f, k, want[k:k + 1], got[k:k + 1]))
            # ...and the same song through ffmusic's own sequencer and packer
            # sends the same tones and the same registers
            secs = n / M.TICK_HZ
            vp = M.build_song(v, bank)
            for arm in ("spk", "fm"):
                with at(f):
                    a = M.play(snd, sp, arm, secs, 35)
                with stock():
                    b = M.play(snd0, vp, arm, secs, 35)
                if a != b:
                    probs.append("%s fitting %d %s: KSeq and Seq send different things" % (s.id, f, arm))
                if any(x and x[1][0] and not 19 <= x[1][0] <= 20000 for x in a) if arm == "spk" else \
                        any((r & 0xF0) in (0xA0, 0xB0) and r & 15 > 7 for _, bt in a for r, _v in bt):
                    probs.append("%s: a write out of range" % s.id)
    for msg in M.seg_problems(bank, BANK):
        probs.append(msg)
    rows = load_map(bank)
    used = set()
    fxn = list(bank.sfx)
    ev = {r[0]: r[1] for r in rows if r[1] is not None}
    try:
        sys.path.insert(0, os.path.dirname(HERE))
        from ksim import EV as model
    except ImportError:
        print("  (no ../ksim.py: the event numbers are not checked)")
        model = ev
    for nm in sorted(set(model) | set(ev)):
        if model.get(nm) != ev.get(nm):
            probs.append("sfx.map: %s is %s in ksim.py, %s here" % (nm, model.get(nm), ev.get(nm)))
    fam = {"SLOT": 5, "CAP": 3, "CHIP": 24, "PC": 5}
    for name, no, fx, isfam, prio, music in rows:
        if fx:
            i = fxn.index(fx)
            used |= set(fxn[i:i + (fam[name] if isfam else 1)])
        for w in music.split(","):
            k, _, x = w.partition("=")
            if k in ("sting", "cut") and x != "mode" and x not in SONGS:
                probs.append("sfx.map: %s names the song %s" % (name, x))
    probs += ["the effect %s is played by nothing" % x for x in fxn if x not in used]
    # each effect sounds on each arm at every phase of the frame clock
    for i, nm in enumerate(fxn):
        for arm in ("spk", "fm"):
            miss = 0
            for ph, fps in [(p, r) for p in range(12) for r in (35, 30, 25)]:
                q = KSeq(snd, None, arm)
                q.acc = ph * M.SUB // 12
                chip = M.Chip(q) if arm == "fm" else None
                q.trigger(i)
                heard = 0
                for _ in range(8):
                    q.frame(M.FPS_PERIOD[fps])
                    if arm == "spk":
                        a = q.spk_out()
                        heard += bool(a and a[0])
                    else:
                        heard += any((r & 0xF0) == 0xB0 and v & 0x20 for r, v in chip.frame())
                miss += not heard
            # (a two sub-tick speaker blip falls between two frames at one
            # phase in twelve at 25 a second, as Event Horizon's do: allowed)
            if miss > (arm == "spk") and not (arm == "spk" and bank.sfx[nm].spk == []):
                probs.append("the effect %s is not heard on %s at %d of 36 phases and frame rates" % (nm, arm, miss))
    # a SOUND card fitted while a program's tune plays, and while a sting does:
    # the tune comes back where it was left, in the new fitting
    for how in ("cut", "sting"):
        with at(0):
            q = KSeq(snd, parts["turnkey"])
        for t in range(5 * 96 + 40):
            q.step()
        if how == "cut":
            q.cut(parts["kdebug"], M.FSC_BAR | M.FSC_HOLD)
        else:
            q.sting(parts["scard"])
        for t in range(200 if how == "cut" else 40):
            q.step()
        q.fit = 3
        if how == "cut":
            q.back(M.FSC_BAR)
        q.keylog = []
        while q.s is not parts["turnkey"] or q.t < 96:
            q.step()
        want = [(e[0] - 6 * 96,) + e[1:] for e in M.source_notes(fit_song(songs[0], bank, 3), bank)[0]
                if 6 * 96 <= e[0] < 7 * 96]
        if sorted(q.keylog[-len(want):]) != want or q.ord != 6:
            probs.append("a card during a %s: the tune does not come back at bar 6 in fitting 3" % how)
    print("kmusic selfcheck: %d songs at %d fittings (%d keys), %d effects, %d events: %d problem(s)"
          % (len(songs), NFIT, nkeys, len(fxn), len(ev), len(probs)))
    for x in probs:
        print("  FAIL " + x)
    return not probs


def check(verbose=False, only=None):
    """ffmusic's check_song on every song at every fitting"""
    bank, songs, snd, parts = load()
    snd0 = M.build_snd(bank)
    finds = []
    tk = next(s for s in songs if s.id == "turnkey")
    for s in songs:
        if only and s.id != only:
            continue
        for f in range(NFIT):
            v = fit_song(s, bank, f)
            with stock():
                warm = M.build_song(fit_song(tk, bank, f), bank) if s.loop == 0 else None
                finds += M.check_song(v, M.build_song(v, bank), snd0, bank,
                                      [35, 30, 25], verbose, warm=warm)
    print("kmusic check: %d finding(s)" % len(finds))
    for x in finds:
        print("  " + x)
    return not finds


def notes(name="turnkey", f=3):
    bank, songs, snd, parts = load()
    s = next(x for x in songs if x.id == name)
    v = fit_song(s, bank, f)
    for i, r in enumerate(v.order):
        nm = r[0]
        if nm == "-":
            print("%2d -" % i)
            continue
        print("%2d %-3s %-4s %-4s %-3s " % (i, nm, r[1], r[2], r[3]) + " ".join(
            ("%s:%d" % (M.note_name(e.notes[0]), e.rows)) if e.notes else ".:%d" % e.rows
            for e in v.phrases[nm][1]))


def sizes():
    bank, songs, snd, parts = load()
    tot = len(snd)
    print("KSND.BIN  %5d  %d instruments, %d effects" % (len(snd), len(bank.insts), len(bank.sfx)))
    for i, s in enumerate(songs):
        p = parts[s.id]
        tot += len(p)
        print("KM%-2d      %5d  %-9s %-22s %d bars, the loop %.1f s%s"
              % (i, len(p), s.id, s.name, len(s.orders[0]), M.song_ticks(p, True) / M.TICK_HZ,
                 " (four fittings)" if len(s.orders) > 1 else ""))
    print("the map   %5d\ntotal     %5d bytes" % (len(pack_map(bank)), tot + len(pack_map(bank))))
    return tot


def emit(d):
    bank, songs, snd, parts = load()
    os.makedirs(d, exist_ok=True)
    w = lambda n, b: open(os.path.join(d, n), "wb").write(b)
    w("KSND.BIN", snd)
    w("KEVM.BIN", pack_map(bank))
    L = ["; GENERATED by docs/plans/floppy-flipper/k640/music/kmusic.py - do not edit.",
         "FS_NFX equ %d" % len(bank.sfx)]
    L += ["FSX_%-11s equ %d" % (n.upper(), i) for i, n in enumerate(bank.sfx)]
    for i, s in enumerate(songs):
        w("KM%d.BIN" % i, parts[s.id])
        L.append("FS_SONG_%-9s equ %-3d ; %s, %d bytes" % (s.id.upper(), i, s.name, len(parts[s.id])))
    open(os.path.join(d, "kmsndgen.inc"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    import kmlab                                                        # noqa: E402
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", default="sizes",
                    choices=["check", "switch", "measure", "cost", "notes", "sizes", "wav", "preview", "emit"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("-v", action="store_true")
    ap.add_argument("-o", default=os.path.join(tempfile.gettempdir(), "kmusic"))
    a = ap.parse_args()
    try:
        if a.selfcheck:
            sys.exit(0 if selfcheck() else 1)
        if a.cmd == "check":
            sys.exit(0 if check(a.v, *a.args[:1]) else 1)
        if a.cmd == "notes":
            notes(*(a.args[:1] or ["turnkey"]), *map(int, a.args[1:2]))
        elif a.cmd == "sizes":
            sizes()
        elif a.cmd == "emit":
            emit(a.o)
        else:
            sys.exit(0 if getattr(kmlab, a.cmd)(a) in (None, True) else 1)
    except M.ScoreError as e:
        sys.exit("kmusic: %s" % e)
