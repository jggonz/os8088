"""kmlab - kmusic.py's measurements and renders (KMUSIC.md says what each
found). Not a module to run: `python3 kmusic.py switch|measure|cost|wav|preview`."""
import itertools
import os
import re
import struct
import subprocess
import tempfile

import numpy as np

import __main__ as K
M = K.M


def ops_at(songbar, f, fps, late=20):
    """the frame op that asks for fitting f in the middle of bar `songbar`"""
    t = songbar * 96 - late
    return {int(t / M.TICK_HZ * M.PIT_HZ / M.FPS_PERIOD[fps]): [("fit", f)]}


def switch(args):
    """every ordered pair of fittings, asked for during several bars and the
       last one (the loop's wrap): the notes, the outputs, what is left down.
       (The drums' two channels are left out of the last: a kick's key stays
       down until the next kick, as in every song - it has rung out)"""
    bank, songs, snd, parts = K.load()
    sp = parts["turnkey"]
    bars, bad, worst, n, lost = [3, 10, 18, 27, 33, 43, 49, 58], 0, {}, 0, set()
    for a, b in itertools.permutations(range(K.NFIT), 2):
        for bar in bars:
            for fps in (35, 25):
                secs = (bar + 3) * 96 / M.TICK_HZ
                refs = {}
                for arm in ("spk", "fm"):
                    with K.at(a):
                        q = K.KSeq(snd, sp, arm)
                        ra = K.KSeq(snd, sp, arm)
                    with K.at(b):
                        rb = K.KSeq(snd, sp, arm)
                    qs = (q, ra, rb)
                    chips = [M.Chip(x) if arm == "fm" else None for x in qs]
                    for x in qs:
                        x.keylog = []
                    per, ev = M.FPS_PERIOD[fps], ops_at(bar, b, fps)
                    outs = [[], [], []]
                    lead_late = None
                    for fr in range(int(secs * M.PIT_HZ / per)):
                        for op in ev.get(fr, []):
                            M.apply_op(q, op)
                        for k, x in enumerate(qs):
                            x.frame(per)
                            if arm == "spk":
                                x.spk_out()
                                outs[k].append(x.spk_hz)
                            else:
                                bt = chips[k].frame()
                                outs[k].append(tuple((h.b0, h.a0) if h.b0 & 0x20 else 0 for c, h in
                                                     enumerate(chips[k].have) if c not in (5, 6)))
                                if k == 0 and lead_late is None and q.t > bar * 96 and \
                                        any(r == 0xB0 and v & 0x20 for r, v in bt):
                                    lead_late = (q.t - bar * 96) / M.TICK_HZ
                    cut = bar * 96
                    want = [e for e in ra.keylog if e[0] < cut] + [e for e in rb.keylog if e[0] >= cut]
                    if q.keylog != want:
                        bad += 1
                        print("  %d>%d bar %d %s: the notes differ" % (a, b, bar, arm))
                    if arm == "fm":             # (nothing strikes a chip on the speaker)
                        extra = [d for d in q.dropped if d[0] >= cut and d not in rb.dropped]
                        if extra:
                            worst[("dropped", a, b)] = max(worst.get(("dropped", a, b), 0), len(extra))
                            lost |= {(d[1], (d[0] - cut) // 24) for d in extra}
                    # from when on is the output fitting b's own, frame for frame
                    f0 = int(cut / M.TICK_HZ * M.PIT_HZ / per)
                    k = max([i for i in range(f0, len(outs[0])) if outs[0][i] != outs[2][i]] + [f0 - 1])
                    settle = (k + 1 - f0) * per / M.PIT_HZ
                    worst[(arm, a, b)] = max(worst.get((arm, a, b), 0), settle)
                    if lead_late is not None:
                        worst[("lead", a, b)] = max(worst.get(("lead", a, b), 0), lead_late)
                    n += 1
    print("switch: %d switches (12 pairs, %d bars, 2 frame rates, 2 arms), %d wrong" % (n, len(bars), bad))
    print("  pair   lead's first strike after the bar, AdLib | the output is the new fitting's own after: "
          "AdLib | speaker | keys lost, at most")
    for a, b in itertools.permutations(range(K.NFIT), 2):
        print("  %d > %d   %3.0f ms  | %4.0f ms | %4.0f ms | %d" % (
            a, b, 1000 * worst.get(("lead", a, b), 0), 1000 * worst[("fm", a, b)],
            1000 * worst[("spk", a, b)], worst.get(("dropped", a, b), 0)))
    print("  keys lost are of voices, in beats after the bar: " + ", ".join(
        "%s in beat %d" % (("lead", "bass", "chord 1", "chord 2", "chord 3", "drums")[v], t + 1)
        for v, t in sorted(lost)))
    return not bad


def lufs(y):
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
    M.write_wav(f, y)
    e = subprocess.run(["ffmpeg", "-nostats", "-i", f, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    os.unlink(f)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1])


def bands(y):
    sp = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    fr = np.fft.rfftfreq(len(y), 1 / M.RATE)
    lv = [10 * np.log10(sp[(fr >= lo) & (fr < 2 * lo)].sum() + 1e-9) for lo in (62, 125, 250, 500, 1000, 2000, 4000, 8000)]
    return [x - max(lv) for x in lv]


def db(y):
    return 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9)


def patches():
    """each pitched patch alone, D2 - A5: its measured pitch, cents"""
    bank = K.load_bank()
    seen = {}
    for nm in ("beep", "p", "x", "harp", "poly", "sbass", "slap"):
        res = []
        for n in (38, 50, 62, 74, 81):
            o = M.OplOut()
            pb, s = bank.insts[nm].fm, M.OPL_SLOT[0]
            for k in range(5):
                o.w(M.OPL_OPREG[k] + s, pb[k])
                o.w(M.OPL_OPREG[k] + s + 3, pb[5 + k])
            o.w(0xC0, pb[10])
            a0, b0 = M.pitch_opl(n << 8)
            o.w(0xA0, a0)
            o.w(0xB0, b0 | 0x20)
            o.run_to(0.45)
            y = o.samples()
            hz = (a0 | ((b0 & 3) << 8)) * 49716.0 / (1 << (20 - (b0 >> 2)))
            res.append(M.measure(y, M.RATE, [(0, 0.45, hz)])[0][3])
        seen[nm] = res
    return seen


def measure(args):
    bank, songs, snd, parts = K.load()
    print("patches, cents off the chip's own number (D2 D3 D4 D5 A5):")
    for nm, r in patches().items():
        print("  %-6s %s" % (nm, " ".join("%+5.1f" % x for x in r)))
    sp = parts["turnkey"]
    secs = 34 * 96 / M.TICK_HZ
    print("turnkey, its first 34 bars (A A' B B'), 35 frames a second")
    for f in range(K.NFIT):
        with K.at(f):
            fa, qq, _ = M.play(snd, sp, "fm", secs, 35, want_seq=True)
            sa = M.play(snd, sp, "spk", secs, 35)
        y, approx = M.render_fm(fa, secs)
        z = M.render_spk(sa, secs, cone=False)
        got = M.measure(y, M.RATE, M.fm_segments(fa, secs, 0))
        solo = M.measure(M.render_fm(fa, secs, {0})[0], M.RATE, M.fm_segments(fa, secs, 0))
        sm = M.measure(z, M.RATE, M.spk_segments(sa, secs))
        lv = {k: db(M.render_fm(fa, secs, c)[0]) for k, c in
              (("lead", {0}), ("bass", {1}), ("chords", {2, 3, 4}), ("drums", {5, 6}))}
        ok = lambda g: sum(abs(x[3]) < 5 for x in g)
        print(" fitting %s%s" % (K.FITNAME[f], " (approximate FM)" if approx else ""))
        print("   AdLib   %.1f LUFS, peak %.2f; lead on pitch %d of %d in the mix, %d of %d alone; "
              "under the lead: %s" % (lufs(y), np.abs(y).max(), ok(got), len(got), ok(solo), len(solo),
                                      ", ".join("%s %+.1f dB" % (k, v - lv["lead"]) for k, v in lv.items()
                                                if k != "lead" and v > -100)))
        print("           octaves from 62 Hz, dB: %s" % " ".join("%4.0f" % x for x in bands(y)))
        t = [b - a for a, b, _ in M.spk_segments(sa, secs)]
        print("   speaker %.1f LUFS; %d of %d tones on pitch; %.1f tones a second, median %.0f ms; sounding %.0f%%"
              % (lufs(z), ok(sm), len(sm), len(t) / secs, 1000 * np.median(t), 100 * sum(t) / secs))
    print("the other songs, AdLib LUFS at fitting 3 / 0, one pass (the stings with a second of silence cut):")
    for s in songs[1:]:
        p, r = parts[s.id], []
        for f in (3, 0):
            with K.at(f):
                one = M.song_ticks(p) / M.TICK_HZ
                r.append(lufs(np.tile(M.render(snd, p, "fm", one, 35), 1 if one > 4 else 3)))
        print("  %-9s %.1f / %.1f" % (s.id, *r))


def features(snd, sp, arm, secs):
    acts, q, chip = M.play(snd, sp, arm, secs, 35, want_seq=True)
    fr = secs * M.PIT_HZ / M.FPS_PERIOD[35]
    keys = sum(v.nkeys for v in q.v) / fr
    return (sum(len(b) for _, b in acts) if arm == "fm" else len(acts)) / fr, keys


def cost(args):
    """A LINE fitted to Event Horizon's four songs as measured on MartyPC
       (../../music/MUSIC.md, "What it costs", one pass, 35 frames a second)
       and read for this table's. An estimate: nothing here ran on a 5150"""
    clk = {"spk": [3958, 3798, 4577, 3965], "fm": [6224, 6401, 7953, 6189]}
    with K.stock():
        b0 = M.parse_bank()
        s0 = M.build_snd(b0)
        eh = [M.build_song(M.parse_song(os.path.join(M.MUSDIR, "eh%d.bmu" % i), b0), b0) for i in range(1, 5)]
        F = {arm: np.array([features(s0, p, arm, M.song_ticks(p) / M.TICK_HZ) for p in eh]) for arm in clk}
    bank, songs, snd, parts = K.load()
    for arm in ("spk", "fm"):
        # clocks = a (the sub-ticks and the call) + b * (what is sent + notes keyed)
        x = F[arm].sum(axis=1)
        A = np.stack([np.ones(4), x], 1)
        c, *_ = np.linalg.lstsq(A, np.array(clk[arm], float), rcond=None)
        print("%s: %.0f + %.0f a (send + key) a frame; the four songs come out %s against %s"
              % (arm, c[0], c[1], " ".join("%.0f" % v for v in A @ c), " ".join(map(str, clk[arm]))))
        for name, f in [("turnkey", k) for k in range(4)] + [(s.id, 3) for s in songs[1:7]] + [("kattract", 0)]:
            p = parts[name]
            with K.at(f):
                w = features(snd, p, arm, M.song_ticks(p) / M.TICK_HZ)
            e = c[0] + c[1] * sum(w)
            print("   %-9s fitting %d: sends %.2f, keys %.2f a frame: about %5.0f clocks, %.1f%% of the machine"
                  % (name, f, *w, e, 100 * e / (4772727 / 35.04)))


def wav(args):
    bank, songs, snd, parts = K.load()
    os.makedirs(args.o, exist_ok=True)
    for s in songs:
        for f in (range(4) if s.id == "turnkey" else (0, 3)):
            for arm in ("spk", "fm"):
                with K.at(f):
                    y = M.render(snd, parts[s.id], arm, M.song_ticks(parts[s.id]) / M.TICK_HZ + 1, 35)
                M.write_wav(os.path.join(args.o, "%s-%d-%s.wav" % (s.id, f, arm)), y)
    print("written to " + args.o)


def norm(y, target=-17.0):
    y = y - np.mean(y)
    g = 10 ** ((target - lufs(y)) / 20)
    return y * min(g, 0.95 / (np.abs(y).max() + 1e-9))


def fade(y, a=0.0, b=0.6):
    y = y.copy()
    k = int(b * M.RATE)
    y[-k:] *= np.linspace(1, 0, k)
    return y


def preview(args):
    """preview/: small mono MP3s. One gain a FILE, so the fittings keep their
       own loudness against each other"""
    bank, songs, snd, parts = K.load()
    out = os.path.join(K.HERE, "preview")
    os.makedirs(out, exist_ok=True)
    B = 96 / M.TICK_HZ
    fxn = list(bank.sfx)
    fr = lambda t: int(t * M.PIT_HZ / M.FPS_PERIOD[35])
    gap = np.zeros(int(0.5 * M.RATE), np.float32)

    def save(name, y):
        fm = name.endswith("adlib")
        w = os.path.join(tempfile.gettempdir(), "kmusic-" + name + ".wav")
        M.write_wav(w, norm(y))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", w, "-ac", "1", "-ar", "32000" if fm else "22050",
                        "-b:a", "32k" if fm else "24k",
                        os.path.join(out, name + ".mp3")], check=True)
        os.unlink(w)

    def one(name, arm, secs, ev=(), f=3):
        with K.at(f):
            return M.render(snd, parts[name] if name else None, arm, secs, 35, ev)
    for arm, an in (("fm", "adlib"), ("spk", "speaker")):
        # the tune, a SOUND card at each of A', B and B'
        ev = {}
        for bar, f in ((10, 1), (18, 2), (26, 3)):
            ev.setdefault(fr(bar * B - 0.7), []).append(("fit", f))
        save("turnkey-build-" + an, fade(one("turnkey", arm, 36.2 * B, ev, 0)))
        # the programs, the boot, the attract loop: cut short
        L = []
        for s in songs[1:7] + songs[-1:]:
            t = M.song_ticks(parts[s.id]) / M.TICK_HZ
            L += [fade(one(s.id, arm, min(t, 7.6 if s.id not in ("kbench", "kboot") else 11.9)), b=0.4), gap]
        save("programs-" + an, np.concatenate(L))
        L = []
        for s in songs:
            if s.id in K.STINGS:
                L += [one(s.id, arm, M.song_ticks(parts[s.id]) / M.TICK_HZ + 0.4)]
        save("stings-" + an, np.concatenate(L))
        # HLT inside the tune: the hang
        ev = {fr(12.55 * B): [(fxn.index("halt"), 0, 0), ("hang", int(1.6 * M.TICK_HZ))]}
        a = one("turnkey", arm, 14.6 * B, ev)[int(10.9 * B * M.RATE):]
        save("halt-" + an, fade(a, b=0.4))
        # a sound check: every effect, the chips as a wall going down
        evs, t = {}, 0.2
        order = [n for n in fxn if not n.startswith("chip")] + ["chip%d" % i for r in (16, 8, 0) for i in range(r, r + 8)]
        for n in order:
            evs[fr(t)] = [(fxn.index(n), 0, 0)]
            t += 0.16 if n.startswith("chip") else 1.45 if n in ("launch",) else 0.95 if n in (
                "tilt", "drain", "disk", "diskspin", "hot", "memfull", "total") else 0.6
        save("effects-" + an, one(None, arm, t + 0.6, evs))
    tot = sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out))
    print("preview: %d files, %.0f KB" % (len(os.listdir(out)), tot / 1024))
