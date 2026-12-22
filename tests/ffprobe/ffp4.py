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
    run("nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", "apps/flipper/", "-I", "build/ffp/",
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
# MODEL: the guest's state at a frame against tools/ffmusic.py's
# ---------------------------------------------------------------------------

def model_state(snd, sp, arm, fps, frames, script=()):
    """the model after `frames` frames; script: {frame: [("fx", n) | ("vol", v)]},
       each applied BEFORE that frame's fs_frame (as a key the probe reads)"""
    q = F.Seq(snd, sp, arm)
    chip = F.Chip(q) if arm == "fm" else None
    ev = dict(script)
    for n in range(1, frames + 1):
        for what, v in ev.get(n, []):
            if what == "fx":
                q.trigger(v)
            else:
                q.set_vol(v)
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
            "fx": m.read(r.at("fs_fx"), 22)}


def compare(r, g, q, chip):
    """the guest's state against the model's -> the differences, as strings"""
    diffs = []
    if g["nsub"] != (q.t & 0xFFFF):
        diffs.append("nsub %d, model %d" % (g["nsub"], q.t))
    if g["ord"] != q.ord or g["row"] != q.row:
        diffs.append("order %d row %d, model %d %d" % (g["ord"], g["row"], q.ord, q.row))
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
    r.fps(fps)
    bad = 0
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
        script[n + 1] = [("fx", 0)]
        for k in (1, 2, 3, 5, 8, 12, 17, 30):
            hold(to_frame(n + k), " (effect 0)")
        n = to_frame(n + 40)
        r.m.key("KeyZ")
        script[n + 1] = [("fx", 1)]
        hold(to_frame(n + 4), " (effect 1)")
        n = to_frame(n + 6)
        r.m.key("KeyX")                 # effect 0 (priority 4) against 1's 5: refused
        script[n + 1] = [("fx", 0)]
        for k in (1, 3, 9, 40):
            hold(to_frame(n + k), " (effect 0 under effect 1)")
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


# ---------------------------------------------------------------------------
# CAPTURE: what the emulator's card and speaker put out
# ---------------------------------------------------------------------------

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["fm", "spk", "both"], default="both")
    ap.add_argument("--songs", default="1,2,3,4")
    ap.add_argument("--fps", type=int, default=35, choices=[35, 30, 25, 70],
                    help="the frame: 35, 30, 25 a second (two refreshes of the VGA, CGA, "
                         "Hercules), or 70: fs_frame at every refresh of the VGA")
    ap.add_argument("--tag", default="", help="capture, report: a suffix for the files (-70hz)")
    ap.add_argument("--do", default="model,cost,capture,report")
    ap.add_argument("--frames", type=int, default=0, help="cost: frames a song (0: one whole pass)")
    args = ap.parse_args()
    songs = [int(x) for x in args.songs.split(",")]
    do = args.do.split(",")
    sym = build()
    snd, parts, bank, sgs = F.load_parts()
    print("ffsnd.inc: %d bytes of code; the bank %d bytes; the songs %s"
          % (sym["#code"], len(snd), [len(p) for p in parts]))
    results = []
    for arm in (["fm", "spk"] if args.arm == "both" else [args.arm]):
        print("==== %s (%s) ====" % (ARMNAME[arm], MACHINE[arm]))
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
    if results:
        path = OUT / "ffp4-cost.json"
        old = json.loads(path.read_text()) if path.exists() else []
        keep = [o for o in old if not any(o["song"] == n["song"] and o["arm"] == n["arm"]
                                          and o["fps"] == n["fps"] for n in results)]
        path.write_text(json.dumps(keep + results, indent=1))


if __name__ == "__main__":
    main()
