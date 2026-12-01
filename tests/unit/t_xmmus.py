#!/usr/bin/env python3
"""SPEC.md 133.8.6 - XMASTREE's Holiday Radio bank (the second player's v2
bank), read by something that did not write it.

    python3 tests/unit/t_xmmus.py

tools/os88xmmus.py compiles apps/xmastree/music/*.xms into the v2 song bank
apps/cc/gkmus.inc plays with GKM_V2, and carries its own model of the player
(`Player`) - the compiler's own code, so the failure it cannot see is both
halves agreeing on the same wrong thing. This file walks the BYTES with a
decoder written from SPEC.md 133.8.6 alone; it imports only build_all, for
the bytes, and nothing that reads them:

  * the header ('G' 'M' 02, nv = the shims' GKM_NV, the pad byte 0) and the
    order hz < note < patch < MIDI blocks, every offset inside the record;
  * every stream ends (7F), every pattern returns (7D), a call names a
    pattern and never comes from one, 7B carries a velocity 1..127, 7C never
    appears, every note names an entry of the tables, every duration >= 1,
    and the first note of a stream, a loop, a pattern and after a return
    carries its own duration;
  * every voice of a song lasts the same ticks from its start AND from its
    loop point (seamless), and the loop offset is an event;
  * a route mask is bits 0..2; a song has exactly one speaker voice, at
    most six FM voices (channel 8 is the tone tier's), at most eight MIDI;
    an FM voice names a patch that exists, and every patch is OPL2's;
  * the hz table and the note table agree (equal temperament, 3%);
  * a MIDI block: channels 1..15 (an MT-32 does not hear channel 0), voices
    sharing a channel share its program, volume and pan; values 0..127,
    velocity >= 1;
  * the bank is at most 16 KB; the effects bank is v1's, walked as v1's;
  * xt_tracks.h: XA_NTRACKS, the titles in .xms order, XA_SFX_* in
    sfx.txt's order and xa_sfxlen = each effect's ticks read from the bytes;
  * gkmus.inc's GKM_SNDV_* / GKM_SND_SIG equal drivers/sound/sndpkg.inc's
    SNDV_* / SND_SIG (the player restates them; a renumbered verb would be
    a silent MIDI port);
  * MANIFEST.json: one entry per track in order, every downloaded source's
    SHA-256 and every exported .mid's SHA-256 as recorded, and the exports
    current (`os88xmmus.py check-mid`).

Break it on purpose: delete one note from one voice of an .xms with `beat`
unchanged and the build refuses; hand-edit a byte of mid/01-deck.mid and the
manifest check goes red; swap two sfx blocks and xt_tracks.h disagrees.
"""
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from os88xmmus import build_all                     # noqa: E402 (the bytes, nothing else)

MUS = os.path.join(ROOT, "apps", "xmastree", "music")
HDR = os.path.join(MUS, "xt_tracks.h")
GKMUS = os.path.join(ROOT, "apps", "cc", "gkmus.inc")
SNDPKG = os.path.join(ROOT, "drivers", "sound", "sndpkg.inc")
SHIMS = [os.path.join(ROOT, "tests", "xmjuke", "xmjuke.asm"),
         os.path.join(ROOT, "apps", "xmastree", "xmastree.asm")]
BUDGET = 16 * 1024
END, CALL, RET, RSV, VEL = 0x7F, 0x7E, 0x7D, 0x7C, 0x7B


def die(msg):
    sys.exit("t_xmmus: " + msg)


class Walk:
    def __init__(self, rec, nnotes, where):
        self.rec, self.nn, self.where, self.pat = rec, nnotes, where, {}

    def byte(self, p):
        if not 0 <= p < len(self.rec):
            die(f"{self.where}: runs off the record at {p}")
        return self.rec[p]

    def note(self, b, p, dur):
        """A note op at p (b its byte): -> (next p, dur)."""
        op = b & 0x7F
        if op > self.nn:
            die(f"{self.where}: note {op}, the tables have {self.nn}")
        if b & 0x80:
            dur = self.byte(p)
            p += 1
            if not dur:
                die(f"{self.where}: a duration of 0 ticks")
        elif dur is None:
            die(f"{self.where}: a note at {p - 1} inherits a duration it cannot know")
        return p, dur

    def vel(self, p):
        v = self.byte(p)
        if not 1 <= v <= 127:
            die(f"{self.where}: velocity {v}")
        return p + 1

    def stream(self, start):
        p, ticks, dur, at = start, 0, None, {}
        while True:
            at.setdefault(p, ticks)
            b = self.byte(p)
            p += 1
            op = b & 0x7F
            if op == END:
                return ticks, at
            if op == RET:
                die(f"{self.where}: a return outside a pattern")
            if op == RSV:
                die(f"{self.where}: the reserved op 7C")
            if op == VEL:
                p = self.vel(p)
                continue
            if op == CALL:
                if p + 3 > len(self.rec):
                    die(f"{self.where}: a call runs off the record")
                tgt, n = struct.unpack_from("<HB", self.rec, p)
                p += 3
                if not n:
                    die(f"{self.where}: a call repeats 0 times")
                ticks += n * self.pattern(tgt)
                dur = None
                continue
            p, dur = self.note(b, p, dur)
            ticks += dur

    def pattern(self, start):
        if start in self.pat:
            return self.pat[start]
        p, ticks, dur = start, 0, None
        while True:
            b = self.byte(p)
            p += 1
            op = b & 0x7F
            if op == RET:
                if not ticks:
                    die(f"{self.where}: an empty pattern at {start}")
                self.pat[start] = ticks
                return ticks
            if op in (CALL, END, RSV):
                die(f"{self.where}: a pattern at {start} holds op {op:#x} (one level, then 7D)")
            if op == VEL:
                p = self.vel(p)
                continue
            p, dur = self.note(b, p, dur)
            ticks += dur


def check_music(rec, nv_want):
    if rec[:3] != b"GM\x02":
        die("not a version-2 song bank ('GM' 02)")
    n = rec[3]
    hz_off, patch_off, note_off = struct.unpack_from("<HHH", rec, 4)
    nv, pad = rec[10], rec[11]
    if nv != nv_want or pad:
        die(f"nv {nv} (the shims say {nv_want}), pad {pad}")
    srec = nv * 6 + 2
    head = 12 + n * srec
    if not head <= hz_off < note_off < patch_off <= len(rec):
        die(f"tables out of order: head {head}, hz {hz_off}, note {note_off}, patch {patch_off}")
    if note_off - hz_off != 2 * (patch_off - note_off):
        die("the hz table and the note table differ in length")
    nn = patch_off - note_off
    for i in range(nn):
        hz = struct.unpack_from("<H", rec, hz_off + 2 * i)[0]
        mn = rec[note_off + i]
        if not 19 <= hz <= 6208 or mn > 127:
            die(f"table entry {i + 1}: {hz} Hz, note {mn}")
        want = 440 * 2 ** ((mn - 69) / 12)
        if abs(hz / want - 1) > .03:
            die(f"table entry {i + 1}: {hz} Hz is not MIDI note {mn} ({want:.1f})")
    midi_offs = [struct.unpack_from("<H", rec, 12 + s * srec + nv * 6)[0] for s in range(n)]
    blk0 = min([o for o in midi_offs if o] or [len(rec)])
    if (blk0 - patch_off) % 11 or blk0 < patch_off:
        die("the patches are not 11 bytes each before the MIDI blocks")
    npatch = (blk0 - patch_off) // 11
    for i in range(npatch):
        pb = rec[patch_off + 11 * i: patch_off + 11 * i + 11]
        if pb[4] > 3 or pb[9] > 3 or pb[10] > 0x0F:
            die(f"patch {i} is not an OPL2 patch ({pb.hex()})")
    out = []
    for s in range(n):
        w = Walk(rec, nn, f"song {s}")
        lens, loops, rt = [], [], {1: 0, 2: 0, 4: 0}
        mo = midi_offs[s]
        if mo and not blk0 <= mo <= len(rec) - 6 * nv:
            die(f"song {s}: MIDI block at {mo} outside the record")
        chans = {}
        for v in range(nv):
            start, loop, patch, route = struct.unpack_from("<HHBB", rec, 12 + s * srec + 6 * v)
            if not start:
                if route:
                    die(f"song {s} voice {v + 1}: silent but routed {route}")
                continue
            if route & ~7 or not route:
                die(f"song {s} voice {v + 1}: route mask {route:#x}")
            for bit in rt:
                rt[bit] += bool(route & bit)
            if route & 1 and patch >= npatch:
                die(f"song {s} voice {v + 1}: patch {patch} of {npatch}")
            w.where = f"song {s} voice {v + 1}"
            t, at = w.stream(start)
            if loop not in at:
                die(f"song {s} voice {v + 1}: the loop offset {loop} is not an event")
            lens.append(t)
            loops.append(t - at[loop])
            if route & 4:
                if not mo:
                    die(f"song {s}: a MIDI voice and no MIDI block")
                ch, gm, mt, vel, vol, pan = rec[mo + 6 * v: mo + 6 * v + 6]
                if not 1 <= ch <= 15 or max(gm, mt, vel, vol, pan) > 127 or not vel:
                    die(f"song {s} voice {v + 1}: MIDI block {rec[mo + 6 * v: mo + 6 * v + 6].hex()}")
                if chans.setdefault(ch, (gm, mt, vol, pan)) != (gm, mt, vol, pan):
                    die(f"song {s}: channel {ch} shared with different program/volume/pan")
        if len(set(lens)) != 1 or len(set(loops)) != 1:
            die(f"song {s}: voices last {lens} ticks, loops {loops}: not seamless")
        if rt[2] != 1 or rt[1] > 6 or rt[4] > 8:
            die(f"song {s}: {rt[1]} FM, {rt[2]} speaker, {rt[4]} MIDI voices")
        out.append((lens[0], loops[0], rt))
    return out


def check_sfx(rec):
    if rec[:3] != b"GX\x01":
        die("sfx: not a version-1 effects bank ('GX' 01)")
    n, lens = rec[3], []
    for i in range(n):
        o = struct.unpack_from("<H", rec, 4 + 2 * i)[0]
        if not 4 + 2 * n <= o < len(rec) or rec[o] & ~1:
            die(f"sfx: effect {i} at {o}")
        o += 1
        t = 0
        while True:
            if o >= len(rec):
                die(f"sfx: effect {i} runs off the record")
            d = rec[o]
            if not d:
                break
            hz = struct.unpack_from("<H", rec, o + 1)[0]
            if hz and not 19 <= hz <= 6208:
                die(f"sfx: effect {i}: {hz} Hz")
            t += d
            o += 3
        if not t:
            die(f"sfx: effect {i} is empty")
        lens.append(t)
    return lens


def equates(path, names):
    txt = open(path).read()
    got = {}
    for nm in names:
        m = re.search(r"^%s\s+equ\s+(\S+)" % nm, txt, re.M)
        if not m:
            die(f"{os.path.relpath(path, ROOT)}: no {nm}")
        v = m.group(1)
        got[nm] = 0 if v == "PKGV_IDENT" else (v if v.startswith("'") else int(v, 0))
    return got


def main():
    nvs = set()
    for sh in SHIMS:
        if os.path.exists(sh):
            m = re.search(r"^%define GKM_NV (\d+)", open(sh).read(), re.M)
            if m:
                nvs.add(int(m.group(1)))
    if len(nvs) > 1:
        die(f"the shims disagree about GKM_NV: {sorted(nvs)}")
    nv = nvs.pop() if nvs else 8
    songs, bank, fx, _rep, _rows = build_all(MUS)
    got = check_music(bank, nv)
    fxl = check_sfx(fx)
    if len(bank) > BUDGET:
        die(f"the song bank is {len(bank)} bytes, over {BUDGET}")
    # xt_tracks.h against the sources and the bytes
    h = open(HDR).read()
    srcs = sorted(f for f in os.listdir(MUS) if re.match(r"\d\d-.*\.xms$", f))
    titles = [re.search(r"^title (.+)$", open(os.path.join(MUS, f)).read(), re.M).group(1).strip() for f in srcs]
    if int(re.search(r"#define XA_NTRACKS (\d+)", h).group(1)) != len(got) or len(srcs) != len(got):
        die(f"XA_NTRACKS / {len(srcs)} sources / {len(got)} songs disagree")
    ht = re.findall(r'^    "(.*)",$', h.split("xa_titles", 1)[1].split("};", 1)[0], re.M)
    if ht != titles:
        die(f"xt_tracks.h titles {ht} != the sources' {titles}")
    fnames = [re.match(r"sfx (\w+)", ln).group(1) for ln in open(os.path.join(MUS, "sfx.txt"))
              if re.match(r"sfx \w+", ln)]
    hfx = {m.group(1).lower(): int(m.group(2)) for m in re.finditer(r"#define XA_SFX_(\w+) (\d+)", h)}
    if hfx != {n: i for i, n in enumerate(fnames)}:
        die(f"XA_SFX_* {hfx} != sfx.txt's order {fnames}")
    hl = [int(x) for x in re.search(r"xa_sfxlen\[XA_NSFX\] = \{\s*([\d, ]+)\s*\}", h).group(1).split(",")]
    if hl != fxl:
        die(f"xa_sfxlen {hl} != the effects' ticks in the bytes {fxl}")
    # the restated driver verbs
    g = equates(GKMUS, ["GKM_SNDV_IDENT", "GKM_SNDV_MIDINFO", "GKM_SNDV_MIDOPEN",
                        "GKM_SNDV_MIDW", "GKM_SNDV_MIDCLOSE", "GKM_SND_SIG"])
    d = equates(SNDPKG, ["SNDV_IDENT", "SNDV_MIDINFO", "SNDV_MIDOPEN", "SNDV_MIDW",
                         "SNDV_MIDCLOSE", "SND_SIG"])
    for k, v in g.items():
        if d[k[4:]] != v:
            die(f"gkmus.inc {k} = {v} but sndpkg.inc {k[4:]} = {d[k[4:]]}")
    # provenance
    man = json.load(open(os.path.join(MUS, "MANIFEST.json")))
    tr = man["tracks"]
    if [t["source_score"] for t in tr] != srcs:
        die(f"MANIFEST.json tracks {[t['source_score'] for t in tr]} != {srcs}")
    sha = lambda p: hashlib.sha256(open(os.path.join(MUS, p), "rb").read()).hexdigest()
    for t in tr:
        if sha(t["exported_smf"]) != t["exported_smf_sha256"]:
            die(f"{t['exported_smf']}: not the file MANIFEST.json records")
        src = t["source"]
        if isinstance(src, dict) and sha(src["file"]) != src["sha256"]:
            die(f"{src['file']}: not the file downloaded (SHA-256)")
        if not t.get("licence"):
            die(f"{t['source_score']}: no licence")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "os88xmmus.py"), "check-mid"],
                       capture_output=True, text=True)
    if r.returncode:
        die("the exported .mid files are stale: " + (r.stderr or r.stdout).strip())
    secs = [round(t / (1193182 / 65536)) for t, _, _ in got]
    print(f"xmmus: {len(got)} songs, {nv} voices, {len(bank)} of {BUDGET} bytes; "
          f"{', '.join(f'{s}s' for s in secs)}; {len(fxl)} effects; names, verbs, provenance agree")


if __name__ == "__main__":
    main()
