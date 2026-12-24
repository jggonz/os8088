#!/usr/bin/env python3
"""Drive tests/ffprobe/ffp4.asm: Floppy Flipper's music, on the real sequencer.

Not a suite row. It packs the bank and the four candidate songs
(tools/ffmusic.py), builds the probe and a scratch floppy into build/ffp/,
boots MartyPC's 4.77 MHz 5150 twice - with an AdLib (`os8088_5150_herc_sb_gla`)
and with the speaker alone (`os8088_5150_cga_gla`) - and on each:

  MODEL    stops the guest at frames of a song and holds the sequencer's
           state (the song's clock, the order row, every voice, the speaker's
           tone, the chip's shadows) to tools/ffmusic.py's model at that
           frame;
  COST     prices the sequencer a frame: fs_frame to ..@fs_t_end, by
           breakpoints, guest cycles, for one whole pass of each song - mean,
           p95, worst - and the driver's share of it (the SNDV_OPLW batch);
  CAPTURE  plays each song for one pass and the start of the repeat while
           MartyPC records what the card and the speaker actually put out
           (MARTYPC_WAV), cuts the capture a song at a time, measures the
           lead's notes in it against the score, and writes the listening
           samples (docs/plans/floppy-flipper/music/*.mp3, by ffmpeg).

    python3 tests/ffprobe/ffp4.py                       # everything
    python3 tests/ffprobe/ffp4.py --arm fm --songs 1 --do model,cost
    python3 tests/ffprobe/ffp4.py --do capture --fps 35

Every figure is MartyPC's: its 8088 is cycle-exact, its OPL2 is an emulation
(opl3_rs, the Nuked core) and its speaker a sampled square wave. Nothing here
has been through a real YM3812 or a 5150's cone.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import os88geom as G        # noqa: E402
import ffmusic as F         # noqa: E402

OUT = ROOT / "build" / "ffp"
DOC = ROOT / "docs" / "plans" / "floppy-flipper" / "music"
MACHINE = {"fm": "os8088_5150_herc_sb_gla", "spk": "os8088_5150_cga_gla"}
ARMNAME = {"fm": "adlib", "spk": "speaker"}
FPSI = {35: 0, 30: 1, 25: 2, 70: 3}
# the record offsets of apps/flipper/ffsnd.inc (FSV_*)
V_SIZE, V_ON, V_NOTE, V_INST, V_VOL, V_T0, V_END, V_PITCH = 26, 0, 2, 3, 4, 6, 8, 10
H_PITCH, H_TL, H_A0, H_B0, H_INST = 12, 14, 15, 16, 17


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    run = lambda *a: subprocess.run(a, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    F.emit(str(OUT))
    with open(OUT / "ffp4blobs.inc", "w") as f:     # the songs, a paragraph-aligned blob each
        for i in range(len(F.SONGS)):
            f.write('    align 16, db 0\nfp4_b_m%d: incbin "EHM%d.BIN"\n' % (i, i))
    run("nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", "apps/flipper/", "-I", str(OUT) + "/",
        "--before", "[map symbols %s]" % (OUT / "ffp4.map"),
        "-o", str(OUT / "ffp4.bin"), "tests/ffprobe/ffp4.asm")
    run("python3", "tools/os88pkg.py", str(OUT / "ffp4.bin"), "-o", str(OUT / "ffp4.o88"))
    run("python3", "tools/os88disk.py", "-o", str(OUT / "ffp4-360.img"), "--size", "360",
        "--no-pack", str(OUT / "ffp4.o88"))
    sym = {}
    for line in (OUT / "ffp4.map").read_text().splitlines():
        t = line.split()
        if len(t) == 3 and (t[2].startswith("fp4_") or t[2].startswith("fs_")
                            or t[2].startswith("..@fs_")):
            sym[t[2]] = int(t[0], 16)
    sym["#code"] = sym["fp4_periods"] - sym["fs_open"]      # ffsnd.inc's code, bytes
    return sym


class Rig:
    """One boot of one machine with the probe in its bracket."""

    def __init__(self, arm, sym, cap=None):
        self.arm, self.sym, self.cap = arm, sym, cap

    def __enter__(self):
        if self.cap:
            os.environ["MARTYPC_WAV"] = self.cap
        # no boot cache: every build of the probe is a new floppy, so a cached
        # boot is never reused and only leaves a detached emulator behind
        old = os.environ.get("OS88_BOOTCACHE")
        os.environ["OS88_BOOTCACHE"] = "0"
        try:
            self.cm = os88ui.boot("build/os8088-360.img", apps=str(OUT / "ffp4-360.img"),
                                  machine=MACHINE[self.arm], quick=True)
            ui = self.cm.__enter__()
        finally:
            os.environ.pop("MARTYPC_WAV", None)
            if old is None:
                os.environ.pop("OS88_BOOTCACHE", None)
            else:
                os.environ["OS88_BOOTCACHE"] = old
        self.ui, self.m = ui, ui.m
        m = self.m
        ui.open_drive("B")
        ui.open("FFP4.O88")
        w = ui.window("Flipper probe 4")
        raw = m.read(m.sym("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        self.base = struct.unpack_from("<H", raw, w.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        m.key("Enter")
        for _ in range(100):
            M.guest_sleep(m, 0.1)
            if self.b("fp4_res") == ord("K"):
                break
        else:
            raise SystemExit("the probe never reached its loop (result %r)" % chr(self.b("fp4_res")))
        got = {1: "spk", 2: "fm"}.get(self.b("fs_arm"))
        if got != self.arm:
            raise SystemExit("%s: the arm that opened is %r, not %r" % (MACHINE[self.arm], got, self.arm))
        return self

    def __exit__(self, *a):
        try:
            self.m.bp_exec()
            self.m.run()
            self.m.key("Escape")
            M.guest_sleep(self.m, 0.5)
        except Exception:               # noqa: BLE001
            pass
        return self.cm.__exit__(*a)

    def at(self, n):
        return self.base + self.sym[n]

    def b(self, n):
        return self.m.read(self.at(n), 1)[0]

    def w(self, n):
        return struct.unpack("<H", self.m.read(self.at(n), 2))[0]

    def cycles(self):
        return self.m.status()["cycles"]

    def fps(self, fps):
        for _ in range(5):
            if self.b("fp4_fpsi") == FPSI[fps]:
                return
            self.m.key("KeyF")
            M.guest_sleep(self.m, 0.15)
        raise SystemExit("could not set %d fps" % fps)

    def play(self, song):
        """song 1-4 from its top (0: stop). -> the guest's cycles just before"""
        c = self.cycles()
        self.m.key("Digit%d" % song)
        for _ in range(60):
            M.guest_sleep(self.m, 0.05)
            if self.b("fp4_song") == song and self.w("fp4_fno") < 40:
                return c
        raise SystemExit("song %d did not start" % song)

    def stop_at(self, *names, limit=60):
        self.m.bp_exec(*[self.at(n) for n in names])
        self.m.run()
        if self.m.wait_stop(limit) != "breakpoint":
            raise SystemExit("never reached %s" % (names,))
        return self.m.status()


# ---------------------------------------------------------------------------
# SCRIPTS: calls made to the frame, on the guest and on the model alike
# ---------------------------------------------------------------------------
OPS = {"song": 0, "cut": 1, "back": 2, "sting": 3, "fx": 4, "vol": 5, "fxp": 6, "pause": 7, "resume": 8,
       "fit": 9, "hang": 10}
SMAX = 700


def pack_script(sc):
    """[(frame, op, a, b)] -> the probe's bytes (fp4_script)"""
    out = bytearray()
    for f, op, a, b in sorted(sc, key=lambda e: e[0]):
        out += struct.pack("<HBBB", f, OPS[op], a, b)
    assert len(sc) <= SMAX, "the script is %d entries; the probe holds %d" % (len(sc), SMAX)
    return bytes(out) + b"\xff\xff"


def model_ops(sc, parts):
    """the same script as tools/ffmusic.py's calls: {frame: [op]}"""
    ev = {}
    part = lambda a: parts[a - 1] if a else None
    for f, op, a, b in sorted(sc, key=lambda e: e[0]):
        if op == "song":
            o = ("song", part(a))
        elif op == "cut":
            o = ("cut", part(a), b)
        elif op == "back":
            o = ("back", b)
        elif op == "sting":
            o = ("sting", part(a))
        elif op == "fx":
            o = ("fx", a, b, 0)
        elif op == "fxp":
            o = ("fx", a, 0, b)
        elif op in ("pause", "resume"):
            o = (op,)
        elif op in ("fit", "hang"):
            o = (op, a)
        else:
            o = ("vol", a)
        ev.setdefault(f, []).append(o)
    return ev


def arm_script(r, sc):
    """Stop the music, give the AdLib a fresh chip, and start script sc at a
       frame's top with the sequencer in the state the model starts in.
       -> the guest's cycles there (the script's frame 0 ends one period on)"""
    m = r.m
    m.bp_exec()
    m.run()
    r.play(0)
    if r.arm == "fm":                   # closed and opened: nothing written to the chip
        for _ in range(2):
            m.key("KeyS")
            M.guest_sleep(m, 0.3)
    M.guest_sleep(m, 0.9)
    st = r.stop_at("fp4_frame")
    m.write(r.at("fp4_script"), pack_script(sc))
    for n, v in (("fp4_sptr", 0), ("fp4_sfn", 0), ("fs_acc", 0), ("fs_lfsr", 0xACE1)):
        m.write(r.at(n), struct.pack("<H", v))
    m.write(r.at("fs_matt"), b"\x00")       # (the music's volume as written, whatever
    m.write(r.at("fp4_vol"), b"\x0f")       # the last script left it)
    m.write(r.at("fp4_srun"), b"\x01")
    m.bp_exec()
    return st["cycles"]


def script_model(snd, parts, arm, fps, sc, frames):
    q = F.Seq(snd, None, arm)
    chip = F.Chip(q) if arm == "fm" else None
    ev = model_ops(sc, parts)
    for n in range(frames):
        for o in ev.get(n, []):
            F.apply_op(q, o, chip)
        q.frame(F.FPS_PERIOD[fps])
        if q.paused:                    # (a paused fs_frame sends nothing)
            continue
        if arm == "spk":
            q.spk_out()
        else:
            chip.frame()
    return q, chip


def script_check(r, snd, parts, fps, sc, stops, name):
    """Run script sc and hold the guest to the model inside the frames in
       `stops` (script frames, from 0).  -> the differences"""
    r.fps(fps)
    arm_script(r, sc)
    bad = seen = 0
    for want in stops:
        while True:                     # (fp4_done: after the frame's fs_frame, its
            r.stop_at("fp4_done")       # count not yet moved on - a paused frame too)
            k = r.w("fp4_sfn")
            if k >= want:
                break
        q, chip = script_model(snd, parts, r.arm, fps, sc, k + 1)
        diffs = compare(r, guest_state(r), q, chip)
        seen += 1
        if diffs:
            bad += len(diffs)
            print("   %s frame %4d: %s" % (name, k, "; ".join(diffs[:4])))
    r.m.bp_exec()
    r.m.run()
    print("  MODEL  %s, the %s script @%d fps: %d frames compared with the model, %d difference(s)"
          % (ARMNAME[r.arm], name, fps, seen, bad))
    return bad


# the scripts -----------------------------------------------------------------
def song_no(name):
    return [x[:-4] for x in F.SONGS].index(name) + 1        # the probe's: 1-based


def load_events(stream):
    """tests/ffprobe/ffp4.evt -> [(step, name, arg)] of one stream"""
    out = []
    for line in open(Path(__file__).with_name("ffp4.evt")):
        t = line.split("#")[0].split()
        if len(t) == 4 and int(t[0]) == stream:
            out.append((int(t[1]), t[2], int(t[3])))
    return out


def play_script(bank, streams=(1,), fps=35, music=True):
    """A recorded stretch of play as the module's calls: Gravity Well from its
       top, every event's effect by sfx.map (the flipper keys' thunks too), the
       mode's start as its effect, the start sting and a cut at the bar to the
       mode's cut-in (the main song held), its end as the end sting and
       fs_back.  A frame is 4 of the model's steps at 35 a second."""
    rows = F.parse_sfxmap(bank)
    fxn = list(bank.sfx)
    fx = {r[0]: (fxn.index(r[2]) if r[2] else None, r[3]) for r in rows}
    keymap = {"KEY_UP_L": "KEY_FLIP_L", "KEY_UP_R": "KEY_FLIP_R", "KEY_DN_L": "KEY_FLIP_DOWN",
              "KEY_DN_R": "KEY_FLIP_DOWN"}
    per = 140.0 / fps
    sc = [(0, "song", song_no(F.MAIN), 0)] if music else []
    for st in streams:
        for step, name, arg in load_events(st):
            f = int(step / per)
            name = keymap.get(name, name)
            if name == "EV_EJECT" and arg:          # a wormhole's, not the hole's
                name = "WORMHOLE_OUT"
            e, prio = fx.get(name, (None, 0))
            if e is not None:
                sc.append((f, "fxp", e, prio) if prio else (f, "fx", e, 0))
            if music and st == streams[0]:
                if name == "EV_MODE":
                    sc.append((f, "sting", song_no("sstart"), 0))
                    sc.append((f, "cut", song_no("mdilate") + arg - 1, F.FSC_BAR | F.FSC_HOLD))
                elif name == "EV_MODE_END":
                    sc.append((f, "sting", song_no("send"), 0))
                    sc.append((f, "back", 0, F.FSC_BAR))
    return sorted(sc, key=lambda e: e[0])


STING_GAP = 140                         # frames between stings: 4.0 s
STINGS = ["sstart", "send", "sjackpot", "slock", "sdrain", "sover"]
FX_SLOT, FX_AGAIN = 56, 24              # the sound check: an effect every 1.6 s, again 0.69 s on


def stings_script():
    return [(i * STING_GAP, "sting", song_no(n), 0) for i, n in enumerate(STINGS)]


def soundcheck_script(bank):
    sc = []
    for i, n in enumerate(bank.sfx):
        sc.append((i * FX_SLOT, "fx", i, 0))
        sc.append((i * FX_SLOT + FX_AGAIN, "fx", i, 255 if n == "plunge" else 0))
    return sc


def switch_script():
    """every switch the module has, for the model check: a song, a cut at the
       bar with a hold, a sting over it, a back at the bar, a cut at once, a
       sting with a cut named after it, a back from the top, a sting over a
       sting, and effects through it all"""
    g, d, h = song_no(F.MAIN), song_no("mdilate"), song_no("mhawking")
    return [(0, "song", g, 0), (40, "fx", 7, 0),
            (100, "cut", d, F.FSC_BAR | F.FSC_HOLD), (130, "fx", 9, 0),
            (300, "sting", song_no("slock"), 0), (310, "fx", 33, 0),
            (520, "back", 0, F.FSC_BAR), (700, "cut", h, F.FSC_HOLD),
            (760, "fxp", 0, 9), (820, "sting", song_no("sstart"), 0),
            (830, "cut", song_no("mspag"), F.FSC_BAR), (1100, "back", 0, F.FSC_TOP),
            (1250, "sting", song_no("sjackpot"), 0), (1270, "sting", song_no("send"), 0),
            (1290, "back", 0, F.FSC_BAR), (1500, "vol", 11, 0), (1520, "song", 0, 0),
            (1540, "fx", 38, 0)]


def pause_script(bank):
    """the pause, everywhere it can land: in the middle of a song with notes
       held; in a sting; with a cut waiting for its bar; with calls made while
       paused (an effect: dropped; a cut at once, a sting, the volume: taken,
       heard from the resume); over a sustained effect (the outlane's alarm:
       it sounds on) and a struck one (the bank's ding: not struck again);
       paused twice and resumed twice"""
    fx = list(bank.sfx).index
    g, d, h = song_no(F.MAIN), song_no("mdilate"), song_no("mhawking")
    return [(0, "song", g, 0), (150, "pause", 0, 0), (165, "fx", fx("bump"), 0), (230, "resume", 0, 0),
            (400, "sting", song_no("slock"), 0), (430, "pause", 0, 0), (500, "resume", 0, 0),
            (700, "cut", d, F.FSC_BAR | F.FSC_HOLD), (702, "pause", 0, 0), (760, "resume", 0, 0),
            (900, "pause", 0, 0), (910, "cut", h, 0), (920, "vol", 12, 0), (925, "sting", song_no("send"), 0),
            (960, "resume", 0, 0),
            (1150, "fx", fx("outlane"), 0), (1153, "pause", 0, 0), (1190, "resume", 0, 0),
            (1250, "fx", fx("horizon"), 0), (1254, "pause", 0, 0), (1290, "resume", 0, 0),
            (1300, "fx", fx("bump"), 0),
            (1350, "pause", 0, 0), (1351, "pause", 0, 0), (1400, "resume", 0, 0), (1401, "resume", 0, 0),
            (1450, "back", 0, F.FSC_BAR)]


PAUSE_STOPS = (140, 150, 151, 166, 200, 229, 230, 231, 232, 240, 260, 401, 429, 430, 431, 470, 500, 501, 503,
               520, 560, 701, 702, 703, 740, 760, 761, 765, 800, 860, 900, 911, 921, 926, 959, 960, 961, 965,
               1000, 1060, 1100, 1151, 1153, 1154, 1189, 1190, 1191, 1193, 1200, 1251, 1254, 1255, 1289,
               1290, 1291, 1293, 1299, 1301, 1303, 1320, 1350, 1352, 1399, 1400, 1402, 1410, 1451, 1500, 1540)


SWITCH_STOPS = (2, 39, 41, 60, 101, 131, 150, 170, 301, 305, 311, 330, 400, 521, 560, 600, 701, 705,
                761, 770, 821, 831, 880, 930, 1000, 1101, 1110, 1251, 1271, 1291, 1330, 1380, 1450,
                1501, 1505, 1521, 1541, 1560)


# ---------------------------------------------------------------------------
# MODEL: the guest's state at a frame against tools/ffmusic.py's
# ---------------------------------------------------------------------------

def model_state(snd, sp, arm, fps, frames, script=()):
    """the model after `frames` frames of song sp; script: {frame (from 1):
       [op]}, each applied BEFORE that frame's fs_frame (as a key the probe
       reads; tools/ffmusic.py's apply_op forms)"""
    q = F.Seq(snd, sp, arm)
    chip = F.Chip(q) if arm == "fm" else None
    ev = dict(script)
    for n in range(1, frames + 1):
        for op in ev.get(n, []):
            F.apply_op(q, op)
        q.frame(F.FPS_PERIOD[fps])
        if arm == "spk":
            q.spk_out()
        else:
            chip.frame()
    return q, chip


def guest_state(r):
    m = r.m
    raw = m.read(r.at("fs_v"), 8 * V_SIZE)
    return {"nsub": r.w("fs_nsub"), "ord": r.b("fs_ord"), "row": r.b("fs_row"),
            "acc": r.w("fs_acc"), "dirty": r.b("fs_dirty"),
            "spit": r.w("fs_spit"), "shz": r.w("fs_shz"), "v": raw,
            "fx": m.read(r.at("fs_fx"), 22), "live": r.b("fs_live"), "stg": r.b("fs_stg"),
            "paus": r.b("fs_paus"), "fxmute": r.b("fs_fxmute")}


def compare(r, g, q, chip):
    """the guest's state against the model's -> the differences, as strings"""
    diffs = []
    if g["live"] != (1 if q.live else 0):
        diffs.append("a song playing %d, model %d" % (g["live"], q.live))
    if q.live and g["nsub"] != (q.t & 0xFFFF):
        diffs.append("nsub %d, model %d" % (g["nsub"], q.t))
    if q.live and (g["ord"] != q.ord or g["row"] != q.row):
        diffs.append("order %d row %d, model %d %d" % (g["ord"], g["row"], q.ord, q.row))
    if g["stg"] != q.stg:
        diffs.append("a sting playing %d, model %d" % (g["stg"], q.stg))
    if g["paus"] != (1 if q.paused else 0) or g["fxmute"] != q.fxmute:
        diffs.append("paused %d effect muted %d, model %d %d" % (g["paus"], g["fxmute"], q.paused, q.fxmute))
    if g["acc"] != q.acc:
        diffs.append("acc %d, model %d" % (g["acc"], q.acc))
    for vi in range(6):
        rec = g["v"][vi * V_SIZE:(vi + 1) * V_SIZE]
        vo = q.v[vi]
        on, note = rec[V_ON], rec[V_NOTE]
        pitch = struct.unpack_from("<H", rec, V_PITCH)[0]
        if on != vo.on or (on and (note != vo.note or pitch != vo.pitch
                                   or rec[V_VOL] != vo.vol or rec[V_INST] != vo.inst)):
            diffs.append("voice %d on %d note %d pitch %04X, model %d %d %04X"
                         % (vi, on, note, pitch, vo.on, vo.note, vo.pitch))
    f = q.fx[0]
    gptr, gout = struct.unpack_from("<H", g["fx"], 0)[0], struct.unpack_from("<H", g["fx"], 15)[0]
    if (gptr != 0) != (f.ptr != 0) or gout != f.out or (f.ptr and g["fx"][12] != f.prio):
        diffs.append("effect running %d out %04X, model %d %04X" % (gptr != 0, gout, f.ptr != 0, f.out))
    if r.arm == "spk":
        if g["spit"] != q.spk_pit or g["shz"] != q.spk_hz:
            diffs.append("speaker pitch %04X %d Hz, model %04X %d Hz"
                         % (g["spit"], g["shz"], q.spk_pit, q.spk_hz))
    else:
        if g["dirty"] != (q.dirty & 0xFF):
            diffs.append("dirty %02X, model %02X" % (g["dirty"], q.dirty & 0xFF))
        for c in range(8):
            rec = g["v"][c * V_SIZE:(c + 1) * V_SIZE]
            h = chip.have[c]
            got = (struct.unpack_from("<H", rec, H_PITCH)[0], rec[H_TL], rec[H_A0],
                   rec[H_B0], rec[H_INST])
            mod = (h.pitch, h.tl, h.a0, h.b0, h.inst)
            if got != mod:
                diffs.append("channel %d shadows %s, model %s" % (c, got, mod))
    return diffs


def model_check(r, snd, parts, song, fps, stops=(3, 9, 40, 77, 151, 300, 471, 800, 1203),
                extras=False):
    """Stop the guest inside frames of a song (at fs_tp, the arm's output just
       sent) and hold its state to the model's at that frame.  With `extras`,
       then an EFFECT triggered (key X) and the VOLUME taken down (key -),
       each held to the model over the frames after.  -> the differences"""
    sp = parts[song - 1]
    fxn = list(F.parse_bank().sfx)
    fx_x, fx_z = fxn.index("bump"), fxn.index("drain")   # the probe's X and Z keys
    r.fps(fps)
    bad = 0
    for n_, v_ in (("fs_matt", b"\x00"), ("fp4_vol", b"\x0f")):
        r.m.write(r.at(n_), v_)
    if r.arm == "fm":               # a fresh chip: close and open, twice (back to this arm)
        r.m.key("KeyS")
        M.guest_sleep(r.m, 0.3)
        r.m.key("KeyS")
        M.guest_sleep(r.m, 0.3)
    r.m.pause()
    r.m.key("Digit%d" % song)
    seen, script = 0, {}

    def to_frame(want):
        # fp4_fno counts the frames DONE, so at fs_tp inside frame N it reads N - 1
        while True:
            r.stop_at("fs_tp")
            fno, sg = r.w("fp4_fno"), r.b("fp4_song")
            if sg == song and fno + 1 >= want:
                return fno + 1

    def hold(n, tag=""):
        nonlocal bad, seen
        q, chip = model_state(snd, sp, r.arm, fps, n, script)
        diffs = compare(r, guest_state(r), q, chip)
        seen += 1
        if diffs:
            bad += len(diffs)
            print("   frame %4d%s: %s" % (n, tag, "; ".join(diffs[:4])))

    for want in stops:
        hold(to_frame(want))
    if extras:
        n = to_frame(stops[-1] + 30)
        r.m.key("KeyX")                 # read by the NEXT frame, before its fs_frame
        script[n + 1] = [("fx", fx_x, 0, 0)]
        for k in (1, 2, 3, 5, 8, 12, 17, 30):
            hold(to_frame(n + k), " (the bumper's effect)")
        n = to_frame(n + 40)
        r.m.key("KeyZ")
        script[n + 1] = [("fx", fx_z, 0, 0)]
        hold(to_frame(n + 4), " (the drain's)")
        n = to_frame(n + 6)
        r.m.key("KeyX")                 # the bumper's (priority 3) under the drain's 7: refused
        script[n + 1] = [("fx", fx_x, 0, 0)]
        for k in (1, 3, 9, 40):
            hold(to_frame(n + k), " (the bumper's under the drain's)")
        vol = 15
        for i in range(4):
            n = to_frame(n + 50)
            r.m.key("Minus")
            vol -= 1
            script[n + 1] = [("vol", vol)]
            for k in (1, 2, 5, 20):
                hold(to_frame(n + k), " (volume %d)" % vol)
        for i in range(4):              # ...and back to 15 for what follows
            n = to_frame(n + 3)
            r.m.key("Equal")
    r.m.bp_exec()
    r.m.run()
    print("  MODEL  %s song %d @%d fps: %d frames compared with the model%s, %d difference(s)"
          % (ARMNAME[r.arm], song, fps, seen,
             " (an effect, a refused effect and the volume among them)" if extras else "", bad))
    return bad


# ---------------------------------------------------------------------------
# COST: fs_frame to its end, a frame at a time
# ---------------------------------------------------------------------------

def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100.0 * len(xs)))]


def cost(r, song, fps, frames):
    r.fps(fps)
    r.play(song)
    a0, ae = r.at("fs_frame"), r.at("..@fs_t_end")
    ac, ab = r.at("..@fs_t_call"), r.at("..@fs_t_back")
    r.m.pause()
    r.m.bp_exec(a0, ae, ac, ab)
    costs, drv, t0, tc, d = [], [], None, None, 0
    first = None
    while len(costs) < frames:
        r.m.run()
        if r.m.wait_stop(60) != "breakpoint":
            raise SystemExit("the guest stopped answering")
        st = r.m.status()
        ip = (st["cs"] << 4) + st["ip"] if "cs" in st else None
        cyc = st["cycles"]
        if ip is None:
            raise SystemExit("status has no cs:ip: %s" % sorted(st))
        if ip == a0:
            t0, d = cyc, 0
            first = first or cyc
        elif ip == ac:
            tc = cyc
        elif ip == ab and tc is not None:
            d += cyc - tc
            tc = None
        elif ip == ae and t0 is not None:
            costs.append(cyc - t0)
            drv.append(d)
            t0 = None
    span = r.cycles() - first
    r.m.bp_exec()
    r.m.run()
    batches = [x for x in drv if x]
    res = {"song": song, "fps": fps, "arm": r.arm, "frames": len(costs),
           "mean": sum(costs) / len(costs), "p95": pct(costs, 95), "worst": max(costs),
           "median": pct(costs, 50),
           "per_second": sum(costs) / (span / M.GUEST_HZ),
           "share": 100.0 * sum(costs) / span,
           "frame_clk": span / len(costs),
           "driver_mean": sum(drv) / len(drv), "batches": len(batches),
           "batch_mean": (sum(batches) / len(batches)) if batches else 0,
           "batch_worst": max(batches) if batches else 0}
    print("  COST   %s song %d @%d fps, %d frames (a frame %.0f clk): mean %.0f  median %d  p95 %d  "
          "worst %d clk;  %.0f clk a second = %.2f%% of the machine;  the driver's batch: %d frames, "
          "mean %.0f, worst %d"
          % (ARMNAME[r.arm], song, fps, res["frames"], res["frame_clk"], res["mean"], res["median"],
             res["p95"], res["worst"], res["per_second"], res["share"], res["batches"],
             res["batch_mean"], res["batch_worst"]))
    return res


def cost_script(r, fps, sc, frames, name):
    """fs_frame to its end, a frame at a time, while script sc runs (a song,
       the effects, the switches): what the game's frames would pay"""
    r.fps(fps)
    arm_script(r, sc)
    a0, ae = r.at("fs_frame"), r.at("..@fs_t_end")
    ac, ab = r.at("..@fs_t_call"), r.at("..@fs_t_back")
    r.m.bp_exec(a0, ae, ac, ab)
    costs, drv, t0, tc, d, first = [], [], None, None, 0, None
    while len(costs) < frames:
        r.m.run()
        if r.m.wait_stop(60) != "breakpoint":
            raise SystemExit("the guest stopped answering")
        st = r.m.status()
        ip, cyc = (st["cs"] << 4) + st["ip"], st["cycles"]
        if ip == a0:
            t0, d = cyc, 0
            first = first or cyc
        elif ip == ac:
            tc = cyc
        elif ip == ab and tc is not None:
            d += cyc - tc
            tc = None
        elif ip == ae and t0 is not None:
            costs.append(cyc - t0)
            drv.append(d)
            t0 = None
    span = r.cycles() - first
    r.m.bp_exec()
    r.m.run()
    worst = max(range(len(costs)), key=lambda i: costs[i])
    res = {"script": name, "fps": fps, "arm": r.arm, "frames": len(costs),
           "mean": sum(costs) / len(costs), "median": pct(costs, 50), "p95": pct(costs, 95),
           "p99": pct(costs, 99), "worst": costs[worst], "worst_frame": worst,
           "worst_driver": drv[worst], "share": 100.0 * sum(costs) / span,
           "over20k": sum(1 for c in costs if c > 20000), "over25k": sum(1 for c in costs if c > 25000),
           "batches": sum(1 for x in drv if x)}
    print("  COST   %s, the %s script @%d fps, %d frames: mean %.0f  median %d  p95 %d  p99 %d  "
          "worst %d clk (frame %d, %d of it the driver's batch);  %.2f%% of the machine;  "
          "frames over 20k: %d, over 25k: %d"
          % (ARMNAME[r.arm], name, fps, res["frames"], res["mean"], res["median"], res["p95"], res["p99"],
             res["worst"], worst, drv[worst], res["share"], res["over20k"], res["over25k"]))
    return res


# ---------------------------------------------------------------------------
# CAPTURE: what the emulator's card and speaker put out
# ---------------------------------------------------------------------------
def jobs(bank, parts):
    """the scripted captures: [(name, script, seconds, kind)]"""
    out = []
    for n in ("mdilate", "mgravity", "mlights", "mhawking", "mspag"):
        one = F.song_ticks(parts[song_no(n) - 1]) / F.TICK_HZ
        out.append((n, [(0, "song", song_no(n), 0)], 2 * one + 1.0, "song"))
    one = F.song_ticks(parts[song_no("msingul") - 1]) / F.TICK_HZ
    out.append(("msingul", [(0, "song", song_no("msingul"), 0)], one + 5.0, "song"))
    out.append(("attract", [(0, "song", song_no("attract"), 0)], 2 * 11.72 + 1.0, "song"))
    out.append(("stings", stings_script(), (len(STINGS) - 1) * STING_GAP / 35.0 + 5.4, "song"))
    out.append(("soundcheck", soundcheck_script(bank), len(bank.sfx) * FX_SLOT / 35.0 + 0.3, "fx"))
    out.append(("demo", play_script(bank), 45.0, "song"))
    # Gravity Well paused for four seconds in its eleventh bar, an effect asked for meanwhile
    out.append(("pause", [(0, "song", song_no(F.MAIN), 0), (PAUSE_AT, "pause", 0, 0),
                          (PAUSE_AT + 30, "fx", list(bank.sfx).index("bump"), 0),
                          (RESUME_AT, "resume", 0, 0)], 20.0, "song"))
    return out


PAUSE_AT, RESUME_AT = 300, 440


def capture_scripts(arm, sym, fps, todo):
    """each script played from a quiet start while MartyPC records -> the marks"""
    cap = str(OUT / ("capx-%s" % arm))
    for f in OUT.glob("capx-%s.*.wav" % arm):
        f.unlink()
    marks = {}
    with Rig(arm, sym, cap) as r:
        r.fps(fps)
        for name, sc, secs, kind in todo:
            c0 = arm_script(r, sc)
            r.m.run()
            M.guest_sleep(r.m, secs + 0.4)
            marks[name] = (c0, r.cycles())
            print("  CAPTURE %s %s: %.1f s of guest time" % (ARMNAME[arm], name, secs))
        r.play(0)
        M.guest_sleep(r.m, 1.0)
        end, stalls = r.cycles(), r.w("fp4_stalls")
    wavs = sorted(str(f) for f in OUT.glob("capx-%s.*.wav" % arm))
    print("  CAPTURE %s: the probe's clock stalled %d time(s)" % (ARMNAME[arm], stalls))
    with open(OUT / ("capx-%s.json" % arm), "w") as f:
        json.dump({"marks": marks, "end": end, "wavs": wavs, "fps": fps}, f)



def capture(arm, sym, songs, fps, parts, extra=6.0, tag=""):
    """-> {song: (wav path, start s, seconds)} of the raw capture"""
    cap = str(OUT / ("cap-%s%s" % (arm, tag)))
    for f in OUT.glob("cap-%s%s.*.wav" % (arm, tag)):
        f.unlink()
    marks = {}
    with Rig(arm, sym, cap) as r:
        r.fps(fps)
        r.play(0)
        M.guest_sleep(r.m, 1.0)
        for s in songs:
            secs = F.song_ticks(parts[s - 1]) / F.TICK_HZ + extra
            c0 = r.play(s)
            M.guest_sleep(r.m, secs)
            c1 = r.cycles()
            r.play(0)
            M.guest_sleep(r.m, 1.2)
            marks[s] = (c0, c1)
            print("  CAPTURE %s song %d: %.1f s of guest time" % (ARMNAME[arm], s, (c1 - c0) / M.GUEST_HZ))
        end = r.cycles()
        stalls = r.w("fp4_stalls")
    wavs = sorted(str(f) for f in OUT.glob("cap-%s%s.*.wav" % (arm, tag)))
    print("  CAPTURE %s: %s; the probe's clock stalled %d time(s)"
          % (ARMNAME[arm], [os.path.basename(w) for w in wavs], stalls))
    with open(OUT / ("cap-%s%s.json" % (arm, tag)), "w") as f:
        json.dump({"marks": marks, "end": end, "wavs": wavs, "fps": fps}, f)
    return marks, end, wavs


# ---------------------------------------------------------------------------
# REPORT: the captures cut a song at a time, measured against the score, and
# written as listening samples
# ---------------------------------------------------------------------------

def et_cents(hz):
    """cents from the nearest equal-tempered semitone (A4 = 440)"""
    c = 1200.0 * F.math.log2(hz / 440.0)
    return c - 100.0 * round(c / 100.0)


def stat(xs):
    import numpy as np
    a = np.abs(np.array(xs, dtype=float))
    return (float(np.median(a)), float(np.percentile(a, 95)), float(a.max())) if len(a) else (0, 0, 0)


def report(arms, songs, parts, snd, extra=5.0, tag=""):
    import numpy as np
    DOC.mkdir(parents=True, exist_ok=True)
    rows = []
    for arm in arms:
        js = json.loads((OUT / ("cap-%s%s.json" % (arm, tag))).read_text())
        fps = js["fps"]
        pick = "adlib" if arm == "fm" else "pc_speaker"
        wav = [w for w in js["wavs"] if pick in w][0]
        rate, x = F.read_wav(wav)
        total = js["end"] / M.GUEST_HZ
        print("==== %s: %s, %.1f s at %d Hz (the guest ran %.1f s) ====" % (ARMNAME[arm], os.path.basename(wav), len(x) / rate, rate, total))
        for s in songs:
            if str(s) not in js["marks"]:
                continue
            c0, c1 = js["marks"][str(s)]
            sp = parts[s - 1]
            one = F.song_ticks(sp) / F.TICK_HZ
            secs = one + extra
            acts = F.play(snd, sp, arm, secs, fps)
            segs = F.spk_segments(acts, secs) if arm == "spk" else F.fm_segments(acts, secs, 0)
            t0 = c0 / M.GUEST_HZ
            seg = x[int(t0 * rate):int((c1 / M.GUEST_HZ) * rate)]
            peak = float(np.abs(seg - (0.0 if arm == "fm" else 0.5)).max()) if arm == "fm" else 1.0
            first = acts[0][0] if arm == "spk" else min(t for t, regs in acts
                                                        if any((r & 0xF0) == 0xB0 and v & 0x20 for r, v in regs))
            on = F.onset(x, rate, t0, 0.02 if arm == "spk" else 0.02 * float(np.abs(seg).max()))
            off = on - first                    # capture time of the model's 0
            # the alignment refined on the speaker's own edges: tone starts
            m = F.measure(x, rate, segs, off)
            cents = [r[3] for r in m]
            snr = [r[4] for r in m]
            good = [r for r in m if abs(r[3]) <= 5.0]
            et = [1200.0 * F.math.log2(r[2] / r[1]) + et_cents(r[1]) for r in m if abs(r[3]) <= 20.0]
            med, p95, mx = stat(cents)
            emed, ep95, emx = stat(et)
            # the loop: the repeat's first seconds against the first time round
            body = x[int(off * rate):int((off + secs) * rate)]
            body = body - float(np.mean(body)) if arm == "spk" else body
            rms = float(np.sqrt(np.mean(body ** 2)))
            blk = rate // 20
            nb = len(body) // blk
            env = np.sqrt((body[:nb * blk].reshape(nb, blk) ** 2).mean(axis=1))
            quiet = int((env < 0.02 * env.max()).sum())
            longest, run = 0, 0
            for e in env < 0.02 * env.max():
                run = run + 1 if e else 0
                longest = max(longest, run)
            rep_n = [r for r in m if r[0] >= one]          # the repeat's notes
            rep_good = [r for r in rep_n if abs(r[3]) <= 5.0]
            tail = x[int((c1 / M.GUEST_HZ + 0.9) * rate):int((c1 / M.GUEST_HZ + 1.15) * rate)]
            tail_rms = float(np.sqrt(np.mean((tail - np.mean(tail)) ** 2))) if len(tail) else 0.0
            print("  %s song %d: start found %.3f s after the key; %d %s measured: within 5 cents of the "
                  "model's pitch %d (%.1f%%), |cents| median %.2f p95 %.2f worst %.1f; against equal "
                  "temperament median %.2f p95 %.2f worst %.1f; peak over the band median %.0f dB"
                  % (ARMNAME[arm], s, on - t0, len(m), "tones" if arm == "spk" else "lead notes",
                     len(good), 100.0 * len(good) / max(1, len(m)), med, p95, mx, emed, ep95, emx,
                     float(np.median(snr)) if snr else 0))
            print("       level: rms %.3f, peak %.3f of full scale; 50 ms blocks under 2%% of the loudest: %d "
                  "(longest run %d ms); past the loop point, %d of the repeat's %d measured notes on pitch; "
                  "0.9 s after the stop: rms %.4f"
                  % (rms, float(np.abs(body).max()), quiet, longest * 50, len(rep_good), len(rep_n),
                     tail_rms))
            # the listening sample: the capture itself, a pass and `extra` s of
            # the repeat; the speaker's 0..1 centred and halved, the card's
            # scaled to a peak of 0.8, a fade out over the last 1.5 s
            y = x[int((off - 0.15) * rate):int((off + secs) * rate)].astype(np.float64)
            if arm == "spk":            # 0..1: ffmpeg's high-pass centres it
                gain, af = 0.5, ["-af", "highpass=f=25,volume=0.5"]
            else:                       # (a half-sine carrier has a DC part a
                gain = 0.75 / max(1e-6, float(np.abs(y).max()))     # card's output
                af = ["-af", "highpass=f=15"]                       # stage blocks)
                y = y * gain
            k = int(1.5 * rate)
            y[-k:] *= np.linspace(1, 0, k)
            tmp = OUT / ("eh%d-%s%s.wav" % (s, ARMNAME[arm], tag))
            F.write_wav(str(tmp), y.astype(np.float32), rate)
            dst = DOC / ("eh%d-%s%s.mp3" % (s, ARMNAME[arm], tag))
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp)]
                           + af + ["-ac", "1", "-ar", "44100", "-b:a", "80k", str(dst)], check=True)
            print("       %s: %.1f s, %d bytes (gain x%.2f)" % (dst.name, len(y) / rate, dst.stat().st_size, gain))
            rows.append({"song": s, "arm": arm, "fps": fps, "measured": len(m), "good": len(good),
                         "cents_median": med, "cents_p95": p95, "cents_worst": mx,
                         "et_median": emed, "et_p95": ep95, "et_worst": emx, "rms": rms,
                         "peak": float(np.abs(body).max()), "repeat": [len(rep_good), len(rep_n)],
                         "tail_rms": tail_rms,
                         "quiet_blocks": quiet, "longest_quiet_ms": longest * 50,
                         "file": dst.name, "bytes": dst.stat().st_size, "secs": len(y) / rate,
                         "start_after_key": on - t0})
    path = OUT / "ffp4-audit.json"
    old = json.loads(path.read_text()) if path.exists() else []
    keep = [o for o in old if not any(o["song"] == n["song"] and o["arm"] == n["arm"]
                                      and o["fps"] == n["fps"] for n in rows)]
    path.write_text(json.dumps(keep + rows, indent=1))


def report_scripts(arms, todo, parts, snd, bank):
    """the scripted captures: each cut out, measured against the model's
       notes, and written as a listening sample"""
    import numpy as np
    DOC.mkdir(parents=True, exist_ok=True)
    rows = []
    fxn = list(bank.sfx)
    for arm in arms:
        js = json.loads((OUT / ("capx-%s.json" % arm)).read_text())
        fps = js["fps"]
        per = F.FPS_PERIOD[fps] / F.PIT_HZ
        pick = "adlib" if arm == "fm" else "pc_speaker"
        rate, x = F.read_wav([w for w in js["wavs"] if pick in w][0])
        print("==== %s: %.1f s of capture ====" % (ARMNAME[arm], len(x) / rate))
        for name, sc, secs, kind in todo:
            if name not in js["marks"]:
                continue
            c0, c1 = js["marks"][name]
            t0 = c0 / M.GUEST_HZ
            acts = F.play(snd, None, arm, secs, fps, events=model_ops(sc, parts))
            seg = x[int(t0 * rate):int((t0 + secs + 0.3) * rate)]
            if arm == "spk":
                first = min(t for t, a in acts if a[0])
                on = F.onset(x, rate, t0, 0.02)
                segs = F.spk_segments(acts, secs)
            else:
                ch = FX_CH if kind == "fx" else 0
                first = min(t for t, regs in acts if any((r_ & 0xF0) == 0xB0 and v & 0x20 for r_, v in regs))
                on = F.onset(x, rate, t0, 0.02 * float(np.abs(seg).max()))
                segs = F.fm_segments(acts, secs, ch)
            off = on - first
            m = F.measure(x, rate, segs, off, minlen=0.045 if kind == "fx" else 0.085)
            good = [q for q in m if abs(q[3]) <= (10.0 if kind == "fx" else 5.0)]
            line = ("  %s %-10s start found %.3f s after the script was armed (a frame is %.3f); "
                    "%d %s measured, %d on pitch (%.1f%%)"
                    % (ARMNAME[arm], name, on - t0, per, len(m),
                       "tones" if arm == "spk" else ("effect notes" if kind == "fx" else "lead notes"),
                       len(good), 100.0 * len(good) / max(1, len(m))))
            extra = {}
            if kind == "fx":            # every trigger: is there sound where the model says?
                body = x[int(off * rate):int((off + secs) * rate)]
                body = body - (0.0 if arm == "fm" else float(np.mean(body)))
                quiet = float(np.sqrt(np.mean(body[int(0.9 * rate):int(1.2 * rate)] ** 2)))
                ref = float(np.sqrt(np.mean(body ** 2)))
                heard, silent = 0, []
                for i, nm in enumerate(fxn):
                    for k, f in enumerate((i * FX_SLOT, i * FX_SLOT + FX_AGAIN)):
                        a = int((f + 1) * per * rate)
                        w = x[int(off * rate) + a:int(off * rate) + a + int(0.12 * rate)]
                        e = float(np.sqrt(np.mean((w - np.mean(w)) ** 2))) if len(w) else 0.0
                        if e > 0.1 * ref:
                            heard += 1
                        else:
                            silent.append("%s/%d" % (nm, k + 1))
                line += "; %d of %d triggers sound within 120 ms (silent: %s)" % (
                    heard, 2 * len(fxn), " ".join(silent) or "none")
                extra = {"heard": heard, "triggers": 2 * len(fxn), "silent": silent}
            if name == "pause":         # silence while paused, and how soon
                ta, tb = off + PAUSE_AT * per, off + RESUME_AT * per
                ref = float(np.sqrt(np.mean((x[int((ta - 2) * rate):int(ta * rate)]
                                             - np.mean(x[int((ta - 2) * rate):int(ta * rate)])) ** 2)))
                rms = lambda a, b: float(np.sqrt(np.mean((x[int(a * rate):int(b * rate)]
                                                          - np.mean(x[int(a * rate):int(b * rate)])) ** 2)))
                quiet_in = None
                for k in range(0, 100):         # 10 ms blocks after the pause
                    if rms(ta + 0.01 * k, ta + 0.01 * (k + 1)) < 0.01 * ref:
                        quiet_in = 10 * k
                        break
                after = [q for q in m if q[0] >= RESUME_AT * per]
                after_ok = [q for q in after if abs(q[3]) <= 5.0]
                during = [q for q in m if PAUSE_AT * per <= q[0] < RESUME_AT * per]
                line += ("; PAUSED %.1f s: under 1%% of the music's level from %s ms after fs_pause; the "
                         "pause's last 3 s at %.4f of it; after fs_resume %d of %d notes on pitch "
                         "(the model sounds %d notes while paused)"
                         % (tb - ta, quiet_in, rms(tb - 3.0, tb - 0.02) / ref, len(after_ok), len(after), len(during)))
                extra = {"quiet_ms": quiet_in, "paused_level": rms(tb - 3.0, tb - 0.02) / ref,
                         "after": [len(after_ok), len(after)]}
            print(line)
            y = x[int((off - 0.15) * rate):int((off + secs) * rate)].astype(np.float64)
            pk = float(np.abs(y - (0.5 if arm == "spk" else 0.0)).max())
            if arm == "spk":
                gain, af = 0.5, ["-af", "highpass=f=25,volume=0.5"]
            else:
                gain = 0.75 / max(1e-6, float(np.abs(y).max()))
                af = ["-af", "highpass=f=15"]
                y = y * gain
            k = int(0.8 * rate)
            y[-k:] *= np.linspace(1, 0, k)
            tmp = OUT / ("%s-%s.wav" % (name, ARMNAME[arm]))
            F.write_wav(str(tmp), y.astype(np.float32), rate)
            dst = DOC / ("%s-%s.mp3" % (name, ARMNAME[arm]))
            rate_k = "64k" if len(y) / rate > 60 else "80k"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp)]
                           + af + ["-ac", "1", "-ar", "44100", "-b:a", rate_k, str(dst)], check=True)
            print("       %s: %.1f s, %d bytes; the capture's peak %.3f of full scale"
                  % (dst.name, len(y) / rate, dst.stat().st_size, pk))
            row = {"name": name, "arm": arm, "fps": fps, "measured": len(m), "good": len(good),
                   "file": dst.name, "bytes": dst.stat().st_size, "secs": len(y) / rate, "peak": pk,
                   "start": on - t0}
            row.update(extra)
            rows.append(row)
    path = OUT / "ffp4-audit2.json"
    old = json.loads(path.read_text()) if path.exists() else []
    keep = [o for o in old if not any(o["name"] == n["name"] and o["arm"] == n["arm"] for n in rows)]
    path.write_text(json.dumps(keep + rows, indent=1))


FX_CH = 7


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["fm", "spk", "both"], default="both")
    ap.add_argument("--songs", default="1,2,3,4")
    ap.add_argument("--fps", type=int, default=35, choices=[35, 30, 25, 70],
                    help="the frame: 35, 30, 25 a second (two refreshes of the VGA, CGA, "
                         "Hercules), or 70: fs_frame at every refresh of the VGA")
    ap.add_argument("--tag", default="", help="capture, report: a suffix for the files (-70hz)")
    ap.add_argument("--do", default="switch,fxcost,fxcapture,fxreport",
                    help="the songs alone: model,cost,capture,report (with --songs); the "
                         "soundtrack: switch (every song switch held to the model), fxcost (a "
                         "frame's cost under a recorded stretch of play), fxcapture, fxreport")
    ap.add_argument("--only", default="", help="fxcapture, fxreport: these scripts (comma-separated)")
    ap.add_argument("--frames", type=int, default=0, help="cost: frames a song (0: one whole pass)")
    args = ap.parse_args()
    songs = [int(x) for x in args.songs.split(",")]
    do = args.do.split(",")
    sym = build()
    snd, parts, bank, sgs = F.load_parts()
    print("ffsnd.inc: %d bytes of code; the bank %d bytes; the songs %s"
          % (sym["#code"], len(snd), [len(p) for p in parts]))
    results, fxres = [], []
    todo = [j for j in jobs(bank, parts) if not args.only or j[0] in args.only.split(",")]
    for arm in (["fm", "spk"] if args.arm == "both" else [args.arm]):
        print("==== %s (%s) ====" % (ARMNAME[arm], MACHINE[arm]))
        if "switch" in do or "fxcost" in do or "pause" in do:
            with Rig(arm, sym) as r:
                if "pause" in do:
                    script_check(r, snd, parts, args.fps, pause_script(bank), PAUSE_STOPS, "pause")
                if "switch" in do:
                    script_check(r, snd, parts, args.fps, switch_script(), SWITCH_STOPS, "switch")
                    demo = play_script(bank)
                    script_check(r, snd, parts, args.fps, demo,
                                 sorted(set([e[0] + 1 for e in demo][::3] + [384, 386, 388, 460, 500, 1086,
                                                                           1090, 1150, 1200])), "play")
                if "fxcost" in do:
                    n = int(45.0 * F.PIT_HZ / F.FPS_PERIOD[args.fps])
                    fxres.append(cost_script(r, args.fps, [(0, "song", song_no(F.MAIN), 0)], n,
                                             "music alone"))
                    fxres.append(cost_script(r, args.fps, play_script(bank), n, "play"))
                    fxres.append(cost_script(r, args.fps, play_script(bank, (1, 2)), n,
                                             "play, two streams of events"))
                    fxres.append(cost_script(r, args.fps, play_script(bank, (1, 2), music=False), n,
                                             "effects alone, two streams"))
        if "fxcapture" in do:
            capture_scripts(arm, sym, args.fps, todo)
        if "model" in do or "cost" in do:
            with Rig(arm, sym) as r:
                if "model" in do:
                    for s in songs:
                        model_check(r, snd, parts, s, args.fps, extras=(s == songs[0]))
                if "cost" in do:
                    for s in songs:
                        n = args.frames or int(F.song_ticks(parts[s - 1]) * F.SUB
                                               / F.FPS_PERIOD[args.fps])
                        results.append(cost(r, s, args.fps, n))
        if "capture" in do:
            capture(arm, sym, songs, args.fps, parts, tag=args.tag)
    if "report" in do:
        report(["fm", "spk"] if args.arm == "both" else [args.arm], songs, parts, snd, tag=args.tag)
    if "fxreport" in do:
        report_scripts(["fm", "spk"] if args.arm == "both" else [args.arm], todo, parts, snd, bank)
    if fxres:
        path = OUT / "ffp4-fxcost.json"
        old = json.loads(path.read_text()) if path.exists() else []
        keep = [o for o in old if not any(o["script"] == n["script"] and o["arm"] == n["arm"]
                                          and o["fps"] == n["fps"] for n in fxres)]
        path.write_text(json.dumps(keep + fxres, indent=1))
    if results:
        path = OUT / "ffp4-cost.json"
        old = json.loads(path.read_text()) if path.exists() else []
        keep = [o for o in old if not any(o["song"] == n["song"] and o["arm"] == n["arm"]
                                          and o["fps"] == n["fps"] for n in results)]
        path.write_text(json.dumps(keep + results, indent=1))


if __name__ == "__main__":
    main()
