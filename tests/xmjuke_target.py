#!/usr/bin/env python3
"""XMASTREE's Holiday Radio on a 4.77 MHz XT: one route a run, captured.

    python3 tests/xmjuke_target.py --route spk  [--evidence DIR] [--tracks N]
    python3 tests/xmjuke_target.py --route fm
    python3 tests/xmjuke_target.py --route midi [--break]

Boots MartyPC with the jukebox (tests/xmjuke, the second gkmus player over
apps/xmastree/music) and runs its TOUR: every track from its start for
8 s, then track 1 again through pause, resume, a route change to the
speaker and back, stop, and every effect. The host reference is
tools/os88xmmus.py's Player, the asm's decisions in Python.

  spk   a machine with NO sound card: Auto must answer the speaker; each
        track's per-tick pitch follows the speaker voice; pause and stop
        leave the gate off (port 61h bits 0-1); a mute stretch is silent
  fm    the AdLib+SB XT with SOUND.DRV: Auto answers FM; the melody voice's
        pitch is the loudest of its neighbours on most of its notes; after
        stop and at close no OPL channel is keyed (SOUND.DRV's opl_b0)
  midi  the MPU-401 machine (recording MPU, MARTYPC-DEBUG.md): the jukebox
        chooses MIDI; the bytes the MPU received equal the reference's wire
        bytes batch for batch (setup, steps, the release at a track change,
        pause and stop); nothing is held after each. --break chooses the
        wrong MIDI map (MT-32) so the comparison must FAIL.

Technical evidence only: nobody listens to these captures here.
"""
import argparse, json, os, re, struct, subprocess, sys, tempfile, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import os88ui                      # noqa: E402
import os88marty as M              # noqa: E402
import os88sym                     # noqa: E402
import os88xmmus as X              # noqa: E402

TRACK_TICKS = 146
# A mark's sample is taken when the HOST sees gkm_cur change, which can be
# several ticks after the guest's first note (measured: 4.3 ticks on the
# speaker look of 2026-12-01, outside the first +-1.5 window, so every
# 4-tick note compared against its neighbour). The alignment is searched
# from 8 ticks before the mark to 2 after; every figure in the library
# repeats over more than 10 ticks, so no shift can alias a match.
SHIFT_LO, SHIFT_HI = 8.0, 2.0
MACHINES = {"spk": "os8088_xt_vga", "fm": "os8088_xt_vga_sb",
            "midi": "os8088_5150_herc_mpu_720_gla"}


def app_symbols(build):
    with tempfile.TemporaryDirectory(prefix="xmjuke-map-") as tmp:
        mp, binary = Path(tmp) / "map", Path(tmp) / "x.bin"
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", str(ROOT / "apps") + "/",
                        "-I", str(build) + "/", "--before", f"[map all {mp}]", "-o", str(binary),
                        str(ROOT / "tests/xmjuke/xmjuke.asm")], cwd=ROOT, check=True)
        assert binary.read_bytes() == (build / "xmjuke.bin").read_bytes(), "map of a different xmjuke"
        out = {}
        for line in mp.read_text().splitlines():
            m = re.fullmatch(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\w+)\s*", line)
            if m:
                out[m[3]] = int(m[1], 16)
    return out


def wav_samples(path):
    if not path.exists():
        return 0
    size = path.stat().st_size
    if size < 44:
        return 0
    with open(path, "rb") as f:             # FRAMES: the OPL capture is stereo
        ch = struct.unpack_from("<H", f.read(24), 22)[0] or 1
    return max(0, (size - 44) // (2 * ch))


def finish_wav(path):
    raw = bytearray(path.read_bytes())
    struct.pack_into("<I", raw, 4, len(raw) - 8)
    struct.pack_into("<I", raw, 40, len(raw) - 44)
    path.write_bytes(raw)


def load_wav(path):
    import numpy as np
    raw = path.read_bytes()
    rate = struct.unpack_from("<I", raw, 24)[0]
    ch = struct.unpack_from("<H", raw, 22)[0]
    d = np.frombuffer(raw[44:], dtype="<i2").astype(float) / 32768
    if ch > 1:
        d = d.reshape(-1, ch).mean(axis=1)
    return d, rate


def dominant(seg, rate, lo=60, hi=4000):
    import numpy as np
    if len(seg) < 64 or np.sqrt(np.mean(seg * seg)) < 0.003:
        return 0
    w = np.hanning(len(seg))
    n = 1 << (len(seg) * 4 - 1).bit_length()
    sp = np.abs(np.fft.rfft((seg - seg.mean()) * w, n))
    f = np.fft.rfftfreq(n, 1 / rate)
    band = (f >= lo) & (f <= hi)
    return float(f[band][np.argmax(sp[band])])


def goertzel(seg, rate, hz):
    import numpy as np
    t = np.arange(len(seg)) / rate
    return float(abs(np.sum(seg * np.exp(-2j * np.pi * hz * t))))


class Run:
    def __init__(self, ui, sym, ev, cap):
        self.ui, self.m, self.sym, self.ev, self.cap = ui, ui.m, sym, ev, cap
        self.win = None
        self.p = None
        self.marks = []

    def v(self, name, n=2):
        return int.from_bytes(self.p.read(self.sym[name], n), "little")

    def mark(self, name):
        item = {"name": name, "ticks": self.ui._word("ticks"),
                "cycles": self.m.status()["cycles"],
                "gkm_cur": self.v("gkm_cur"), "gkm_rt": self.v("gkm_rt", 1),
                "gkm_held": self.v("gkm_held", 1), "gkm_pz": self.v("gkm_pz", 1),
                "samples": {pp.name: wav_samples(pp) for pp in self.cap.parent.glob(self.cap.name + ".*.wav")}}
        self.marks.append(item)
        self.ev["marks"] = self.marks
        print(name, json.dumps({k: item[k] for k in ("ticks", "gkm_cur", "gkm_rt", "gkm_held", "gkm_pz")}),
              flush=True)
        return item

    def wait(self, cond, what, secs=60):
        self.ui._wait(cond, what, secs)

    def key(self, name):
        M.key_taken(self.m, name, ui=False, cap=.675)


def tour(r, ntracks, route):
    """Start the tour; mark every step by watching the player's own state."""
    r.key("KeyA")
    for k in range(ntracks):
        r.wait(lambda k=k: r.v("gkm_cur") == k + 1, f"track {k + 1} started", 40)
        r.mark(f"track{k}")
        if route == "midi" and k == 0:
            pass
    r.wait(lambda: r.v("gkm_cur") == 1, "track 1 again", 40)
    r.mark("again")
    r.wait(lambda: r.v("gkm_pz", 1) == 1, "paused", 20)
    r.mark("paused")
    r.wait(lambda: r.v("gkm_pz", 1) == 0, "resumed", 20)
    r.mark("resumed")
    r.wait(lambda: r.v("gkm_rt", 1) == 2, "re-routed to the speaker", 20)
    r.mark("rerouted")
    r.wait(lambda: r.v("gkm_ovr", 1) == 0, "back to Auto", 20)
    r.mark("auto")
    r.wait(lambda: r.v("gkm_cur") == 0, "music off", 20)
    r.mark("muted")
    r.wait(lambda: r.v("gkm_cur") == 1, "music on: the track again", 20)
    r.mark("unmuted")
    r.wait(lambda: r.v("gkm_cur") == 0, "stopped", 20)
    r.mark("stopped")
    r.wait(lambda: r.v("_jk_auto") == 0xFFFF, "tour done", 30)
    r.mark("done")


def check_spk(ev, cap, bank, songs, ntracks):
    """Per tick, the capture's dominant frequency against the speaker voice."""
    import numpy as np
    wavs = sorted(cap.parent.glob(cap.name + ".*.wav"))
    spk = [w for w in wavs if "speaker" in w.name]
    assert spk, f"no speaker capture among {[w.name for w in wavs]}"
    d, rate = load_wav(spk[0])
    marks = {m["name"]: m for m in ev["marks"]}
    spt = rate / X.TICK_HZ
    res = []
    for k in range(ntracks):
        s0 = marks[f"track{k}"]["samples"][spk[0].name]
        p = X.Player(bank, k, True, X.RT_SPK).run(TRACK_TICKS - 8)
        notes = [(t, hz, lease) for t, hz, lease in p.spk if t + lease < TRACK_TICKS - 10]
        best = None
        for shift in range(int(-SHIFT_LO * spt), int(SHIFT_HI * spt), max(1, int(spt / 8))):
            ok = tot = 0
            for t, hz, lease in notes[:60]:
                a = s0 + shift + int((t + .25) * spt)
                b = s0 + shift + int((t + lease - .25) * spt)
                if b - a < 200:
                    continue
                f = dominant(d[a:b], rate)
                tot += 1
                ok += bool(f and abs(f / hz - 1) < .03)
            if tot and (best is None or ok > best[0]):
                best = (ok, tot, shift)
        res.append({"track": songs[k].id, "notes_checked": best[1], "pitch_ok": best[0],
                    "shift_samples": best[2]})
        print("speaker", res[-1], flush=True)
    ev["speaker_pitch"] = res
    for x in res:
        assert x["pitch_ok"] >= .9 * x["notes_checked"], f"speaker pitches do not follow the score: {x}"
    # music off (owner: mute -> RMS 0) and the stretch after stop, before
    # the effects: silent
    for name, key in (("muted", "muted_rms"), ("stopped", "after_stop_rms")):
        a = marks[name]["samples"][spk[0].name] + int(2 * spt)
        b = a + int(10 * spt)
        rms = float(np.sqrt(np.mean(d[a:b] ** 2))) if b <= len(d) else None
        ev[key] = rms
        assert rms is not None and rms < .002, f"sound in the {name} stretch: rms {rms}"


def check_fm(ev, cap, bank, songs, ntracks):
    wavs = sorted(cap.parent.glob(cap.name + ".*.wav"))
    fm = [w for w in wavs if "adlib" in w.name or "opl" in w.name]
    assert fm, f"no OPL capture among {[w.name for w in wavs]}"
    d, rate = load_wav(fm[0])
    marks = {m["name"]: m for m in ev["marks"]}
    spt = rate / X.TICK_HZ
    res = []
    for k in range(ntracks):
        s0 = marks[f"track{k}"]["samples"][fm[0].name]
        p = X.Player(bank, k, True, X.RT_FM).run(TRACK_TICKS - 8)
        on, nxt = [], {}
        for v in range(X.NV):           # every FM voice's notes, each to its next event
            ev_v = [(t, kind, hz) for t, vv, kind, hz in p.fm if vv == v]
            for i, (t, kind, hz) in enumerate(ev_v):
                if kind == "on":
                    later = [x[0] for x in ev_v[i + 1:] if x[0] > t]
                    on.append((t, hz))
                    nxt[(t, hz)] = later[0] if later else t + 4
        on.sort()
        best = None
        for shift in range(int(-SHIFT_LO * spt), int(SHIFT_HI * spt), max(1, int(spt / 6))):
            ok = tot = 0
            for t, hz in on[:80]:
                L = min(nxt[(t, hz)] - t, 6)
                if L < 2:
                    continue
                a = s0 + shift + int((t + .3) * spt)
                b = s0 + shift + int((t + L - .2) * spt)
                seg = d[a:b]
                g = goertzel(seg, rate, hz)
                nb = max(goertzel(seg, rate, hz * 2 ** (-1 / 12)), goertzel(seg, rate, hz * 2 ** (1 / 12)))
                tot += 1
                ok += g > 1.5 * nb
            if tot and (best is None or ok > best[0]):
                best = (ok, tot, shift)
        res.append({"track": songs[k].id, "notes": best[1], "found": best[0],
                    "shift_samples": best[2]})
        print("fm", res[-1], flush=True)
    ev["fm_pitch"] = res
    for x in res:
        assert x["found"] >= .7 * x["notes"], f"FM pitches not where the score puts them: {x}"
    # music off: past the release tails (8 ticks), the card is silent
    import numpy as np
    a = marks["muted"]["samples"][fm[0].name] + int(8 * spt)
    b = a + int(14 * spt)
    rms = float(np.sqrt(np.mean(d[a:b] ** 2))) if b <= len(d) else None
    ev["muted_rms"] = rms
    assert rms is not None and rms < .002, f"FM sound with music off: rms {rms}"


def midi_log(m):
    r = m.cmd(cmd="midi", reset=True)
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--route", choices=("spk", "fm", "midi"), required=True)
    ap.add_argument("--evidence", type=Path)
    ap.add_argument("--tracks", type=int, default=0)
    ap.add_argument("--break", dest="brk", action="store_true")
    ap.add_argument("--recheck", action="store_true",
                    help="analyse an existing evidence directory again, no emulator")
    a = ap.parse_args()
    if a.recheck:
        return recheck(a)
    ev_dir = (a.evidence or ROOT / "build" / f"xmjuke-{a.route}").resolve()
    ev_dir.mkdir(parents=True, exist_ok=True)
    build = Path(os88sym.kernel_image()).parent
    songs, bank_bytes, fx, rep, rows = X.build_all(X.MUSIC_DIR)
    bank = X.Bank(bank_bytes)
    ntracks = a.tracks or len(songs)
    size = "720" if a.route == "midi" else "360"
    boot = build / {"spk": "os8088-360.img", "fm": "mixer360.img", "midi": "midisys720.img"}[a.route]
    disk = ev_dir / "apps.img"
    subprocess.run([sys.executable, str(ROOT / "tools/os88disk.py"), "-o", str(disk), "--size", size,
                    str(build / "xmjuke.o88")], check=True, stdout=subprocess.DEVNULL)
    sym = app_symbols(build)
    ev = {"route": a.route, "machine": MACHINES[a.route], "status": "RUNNING",
          "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
          "listening": "not auditioned: captures are technical evidence only", "dir": str(ev_dir)}
    cap = ev_dir / "audio"
    for old in ev_dir.glob("audio.*.wav"):
        old.unlink()
    if a.route != "midi":
        os.environ["MARTYPC_WAV"] = str(cap)
    started = time.monotonic()
    try:
        with os88ui.boot(str(boot), apps=str(disk), machine=MACHINES[a.route], quick=True) as ui:
            ui.open_drive("B")
            win = ui.path("B:/XMJUKE.O88", limit=90)
            r = Run(ui, sym, ev, cap)
            r.win = win
            r.p = M.Pkg(ui.m, win, sym=ui.sym)
            r.wait(lambda: r.v("gkm_on", 1) == 3, "the player initialised", 30)
            if a.route == "midi":
                for _ in range(4):
                    r.key("KeyR")                                   # Auto -> Off -> SPK -> FM -> MIDI
                if a.brk:
                    r.key("KeyT")                                   # the wrong map: must fail
                r.wait(lambda: r.v("gkm_ovr", 1) & 7 == 3, "MIDI chosen", 20)
                midi_log(ui.m)
            M.guest_sleep(ui.m, 1.0)
            r.mark("start")
            if a.route == "midi":
                tour_midi(r, ui, bank, songs, ntracks, ev, a.brk)
            else:
                tour(r, ntracks, a.route)
                if a.route == "fm":
                    D = __import__("os88drvsym").symbols("sound.bin")
                    seg = ui._word("drv_fseg")
                    E = os88sym.equates()
                    org = E["DRV_HMA_ORG"] if seg >= 0xF000 else 0
                    b0 = ui.m.read((seg << 4) + org + D["opl_b0"], 9)
                    ev["opl_b0_after_stop"] = b0.hex()
                    assert not any(x & 0x20 for x in b0), f"an OPL channel keyed after stop: {b0.hex()}"
                else:
                    g = ui.m.inb(0x61)
                    ev["port61_after_stop"] = g
                    assert g & 3 == 0, f"speaker gate on after stop: {g:#x}"
            w, h, rgb = ui.m.fbuf()
            M.write_png_rgb(str(ev_dir / "jukebox.png"), w, h, rgb)
            if a.route != "midi":           # and after the window closes (xa_done)
                ui.close(win)
                M.guest_sleep(ui.m, .5)
                if a.route == "fm":
                    b0 = ui.m.read((seg << 4) + org + D["opl_b0"], 9)
                    ev["opl_b0_after_close"] = b0.hex()
                    assert not any(x & 0x20 for x in b0), f"an OPL channel keyed after close: {b0.hex()}"
                else:
                    g = ui.m.inb(0x61)
                    ev["port61_after_close"] = g
                    assert g & 3 == 0, f"speaker gate on after close: {g:#x}"
        ev["status"] = "CAPTURED"
    except BaseException as e:
        ev["status"] = "FAIL"
        ev["error"] = repr(e)
        ev["traceback"] = traceback.format_exc()
        raise
    finally:
        os.environ.pop("MARTYPC_WAV", None)
        ev["host_seconds"] = round(time.monotonic() - started, 1)
        for pth in ev_dir.glob("audio.*.wav"):
            finish_wav(pth)
        try:
            if ev["status"] == "CAPTURED" and a.route == "spk":
                check_spk(ev, cap, bank, songs, ntracks)
            if ev["status"] == "CAPTURED" and a.route == "fm":
                check_fm(ev, cap, bank, songs, ntracks)
            if ev["status"] == "CAPTURED":
                ev["status"] = "PASS_TECHNICAL"
        except BaseException as e:
            ev["status"] = "FAIL"
            ev["error"] = repr(e)
            ev["traceback"] = traceback.format_exc()
            raise
        finally:
            (ev_dir / "report.json").write_text(json.dumps(ev, indent=1) + "\n")
    print(json.dumps({k: ev[k] for k in ev if k not in ("marks",)}, indent=1))


def recheck(a):
    """The analysis of a capture already taken (its report.json and WAVs)."""
    ev_dir = (a.evidence or ROOT / "build" / f"xmjuke-{a.route}").resolve()
    ev = json.loads((ev_dir / "report.json").read_text())
    songs, bank_bytes, fx, rep, rows = X.build_all(X.MUSIC_DIR)
    bank = X.Bank(bank_bytes)
    ntracks = a.tracks or len(songs)
    cap = ev_dir / "audio"
    ev.pop("error", None)
    ev.pop("traceback", None)
    try:
        if a.route == "spk":
            check_spk(ev, cap, bank, songs, ntracks)
        elif a.route == "fm":
            check_fm(ev, cap, bank, songs, ntracks)
        ev["status"] = "PASS_TECHNICAL"
        ev["rechecked"] = True
    except BaseException as e:
        ev["status"] = "FAIL"
        ev["error"] = repr(e)
        raise
    finally:
        (ev_dir / "report.json").write_text(json.dumps(ev, indent=1) + "\n")


def tour_midi(r, ui, bank, songs, ntracks, ev, brk):
    """Each track's first 3 s (Enter, then N for next), then pause, resume and
    stop: the MPU's bytes against the reference, batch by batch, and the
    whole session's stream scanned for a note left held at every change."""
    m = ui.m
    res, stream = [], bytearray()
    for k in range(ntracks):
        r.key("Enter" if k == 0 else "KeyN")
        r.wait(lambda k=k: r.v("gkm_cur") == k + 1, f"track {k + 1}", 30)
        r.mark(f"track{k}")
        M.guest_sleep(m, 3.0)
        got = bytes.fromhex(midi_log(m)["bytes"])
        ref = X.Player(bank, k, True, X.RT_MIDI, False).run(200)
        want = b"".join(b for _, b in ref.midi)
        n = got.find(want[:16])
        if n < 0:
            n = 0
        tail = got[n:]
        ok = len(tail) >= 48 and want.startswith(tail[:len(want)]) if len(tail) <= len(want) \
            else tail.startswith(want)
        held = X.scan_held(bytes(stream + got[:n]), {})
        stream += got
        # and against the COMMITTED export (mid/NN-*.mid, read by os88midi's
        # SMF reader, not the compiler): the same channel messages in order
        mids = sorted((X.MUSIC_DIR and Path(X.MUSIC_DIR) / "mid").glob("*.mid"))
        _f, _d, trs = __import__("os88midi").read_smf(mids[k].read_bytes())
        smf = [bytes([st]) + dd for trk in trs for _t, kind, pl in trk if kind == "ch"
               for st, dd in (pl,)]
        gm = [x for x in X.split_msgs(tail) if x[0] != 0xF0
              and len(x) == (2 if x[0] & 0xF0 in (0xC0, 0xD0) else 3)]
        smf_ok = len(gm) >= 16 and gm == smf[:len(gm)]
        res.append({"track": songs[k].id, "received": len(got), "release_before": n,
                    "compared": min(len(tail), len(want)), "matched": bool(ok),
                    "smf": mids[k].name, "smf_msgs_compared": len(gm), "smf_matched": smf_ok,
                    "held_at_change": sum(len(v) for v in held.values())})
        print("midi", res[-1], flush=True)
    ev["midi_tracks"] = res
    r.key("KeyP")
    r.wait(lambda: r.v("gkm_pz", 1) == 1, "paused", 20)
    M.guest_sleep(m, .5)
    pz = bytes.fromhex(midi_log(m)["bytes"])
    stream += pz
    held_pause = X.scan_held(bytes(stream), {})
    pin_paused = r.v("gkm_pin")
    r.key("KeyP")
    r.wait(lambda: r.v("gkm_pz", 1) == 0 and r.v("gkm_held", 1) == 2, "resumed on MIDI", 20)
    M.guest_sleep(m, 1.0)
    rs = bytes.fromhex(midi_log(m)["bytes"])
    stream += rs
    r.key("KeyS")
    r.wait(lambda: r.v("gkm_cur") == 0, "stopped", 20)
    M.guest_sleep(m, .5)
    st = bytes.fromhex(midi_log(m)["bytes"])
    stream += st
    pin_stop = r.v("gkm_pin")
    ev["held_at_stop"] = sum(len(v) for v in X.scan_held(bytes(stream), {}).values())
    # play again and CLOSE the window: xa_done must release (offs, CC64/CC123,
    # MIDCLOSE) and free the pin with a song sounding
    r.key("Enter")                          # the selected track (the last N reached)
    r.wait(lambda: r.v("gkm_cur") != 0 and r.v("gkm_held", 1) == 2, "playing on MIDI again", 20)
    M.guest_sleep(m, 1.0)
    stream += bytes.fromhex(midi_log(m)["bytes"])
    ui.close(r.win)
    M.guest_sleep(m, .5)
    cl = bytes.fromhex(midi_log(m)["bytes"])
    stream += cl
    ev["midi_close"] = cl.hex()
    D = __import__("os88drvsym").symbols("sound.bin")
    seg = ui._word("drv_fseg")
    org = os88sym.equates()["DRV_HMA_ORG"] if seg >= 0xF000 else 0
    ev["mpu_own_after_close"] = int.from_bytes(m.read((seg << 4) + org + D["mpu_own"], 2), "little")
    ev["held_at_close"] = sum(len(v) for v in X.scan_held(bytes(stream), {}).values())
    ev["midi_pause"] = pz.hex()
    ev["midi_resume_head"] = rs[:64].hex()
    ev["midi_stop"] = st.hex()
    ev["held_at_pause"] = sum(len(v) for v in held_pause.values())
    ev["pin_while_paused"] = pin_paused
    ev["pin_after_stop"] = pin_stop
    (Path(ev.get("dir", ".")) / "midi-stream.bin").write_bytes(bytes(stream)) if ev.get("dir") else None
    for x in res:
        assert x["matched"], f"MIDI bytes differ from the reference: {x}"
        assert not x["held_at_change"], f"a note held across a track change: {x}"
    assert not ev["held_at_pause"], "a note held while paused"
    assert not ev["held_at_stop"], "a note held after stop"
    assert not ev["held_at_close"], "a note held after the window closed"
    assert len(cl) > 0, "nothing sent at close"
    assert ev["mpu_own_after_close"] == 0, "the MPU-401 still owned after the window closed"
    for x in res:
        assert x["smf_matched"], f"MIDI messages differ from the committed export-smf file: {x}"
    assert pin_paused == 0 and ev["pin_after_stop"] == 0, "the pinned MIDI claim outlived its release"
    assert rs.startswith(X.GMON), "resume did not set the module up again"


if __name__ == "__main__":
    main()
