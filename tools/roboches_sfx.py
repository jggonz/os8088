#!/usr/bin/env python3
"""roboches_sfx.py - RobotChess's Sound Blaster effects (SPEC.md 142.6).

Synthesizes the battle and board effects that RobotChess plays through a
Sound Blaster's DSP, mixed with the robots' voices (apps/os88sbmix.inc,
SPEC.md 143.4). Everything is made here from oscillators, an LFSR noise source,
one-pole filters and envelopes: no sample library and no third-party sound.
It is deterministic - an LFSR for noise, no `random` - though another host's
libm could in principle round one sample differently, which is why the WAVs,
not this script, are the build's input.

    python3 tools/roboches_sfx.py            # write apps/roboches/sfx/*.wav
    python3 tools/roboches_sfx.py --check    # exit 1 if a committed WAV differs

The WAVs are COMMITTED, like the voices (SPEC.md 143.1): the build packs them
with `tools/os88speak.py pack apps/roboches/sfx/sfx.toml` and never runs this.
`make robochessfx` re-renders them, a deliberate and reviewed change. Each is
8-bit unsigned mono at the voice bank's rate, because the mixer sums both
banks' clips into one stream at one rate. RENDER.json beside them records each
clip's length and SHA-256.

The order and names here are sfx.toml's: robots in piece order, so the
generated SFX_ROW_ATTACK is indexed by piece type - 1, as the voices' rows are.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import tomllib
import wave

RATE = 5000
HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "..", "apps", "roboches", "sfx")
PEAK = 0.70                 # headroom: a voice is mixed on top (143.4)
RMS_TARGET = 0.20           # every effect's loudness


# --- sources -----------------------------------------------------------------

class Noise:
    """16-bit Galois LFSR (taps B400h): white noise in -1..1, seeded."""
    def __init__(self, seed=0xACE1):
        self.s = seed & 0xFFFF or 1

    def __call__(self):
        lsb = self.s & 1
        self.s >>= 1
        if lsb:
            self.s ^= 0xB400
        return (self.s & 0xFF) / 127.5 - 1.0


def secs(n):
    return int(round(n * RATE))


def sweep(f0, f1, n, curve="exp"):
    """A frequency per sample from f0 to f1."""
    out = []
    for i in range(n):
        t = i / max(1, n - 1)
        if curve == "exp":
            out.append(f0 * (f1 / f0) ** t)
        else:
            out.append(f0 + (f1 - f0) * t)
    return out


def osc(freqs, shape="sine", duty=0.5):
    ph = 0.0
    out = []
    for f in freqs:
        if shape == "sine":
            v = math.sin(2 * math.pi * ph)
        elif shape == "square":
            v = 1.0 if ph < duty else -1.0
        elif shape == "saw":
            v = 2.0 * ph - 1.0
        else:                       # triangle
            v = 4.0 * ph - 1.0 if ph < 0.5 else 3.0 - 4.0 * ph
        out.append(v)
        ph = (ph + f / RATE) % 1.0
    return out


def noise(n, seed):
    g = Noise(seed)
    return [g() for _ in range(n)]


def lowpass(x, cut):
    """One-pole low-pass; cut is Hz, or a per-sample list of Hz."""
    y = 0.0
    out = []
    for i, v in enumerate(x):
        c = cut[i] if isinstance(cut, list) else cut
        a = 1.0 - math.exp(-2 * math.pi * min(c, RATE * 0.49) / RATE)
        y += a * (v - y)
        out.append(y)
    return out


def env(n, attack=0.002, decay=None, hold=0.0, release=0.01):
    """Attack, hold, then an exponential decay (time constant `decay` s) or
    a flat sustain, and a short release at the very end so nothing clicks."""
    a = max(1, secs(attack))
    h = secs(hold)
    r = max(1, secs(release))
    out = []
    for i in range(n):
        if i < a:
            g = i / a
        elif decay is None or i < a + h:
            g = 1.0
        else:
            g = math.exp(-(i - a - h) / (decay * RATE))
        if i >= n - r:
            g *= (n - i) / r
        out.append(g)
    return out


def mul(*xs):
    n = min(len(x) for x in xs)
    out = []
    for i in range(n):
        v = 1.0
        for x in xs:
            v *= x[i]
        out.append(v)
    return out


def add(*parts):
    """Sum (gain, signal, offset_samples) parts into one buffer."""
    n = max(off + len(x) for _, x, off in parts)
    out = [0.0] * n
    for g, x, off in parts:
        for i, v in enumerate(x):
            out[off + i] += g * v
    return out


def partials(n, freqs, decays, seed_phase=0.0):
    """Inharmonic metal: sines at freqs, each with its own decay."""
    out = [0.0] * n
    for k, (f, d) in enumerate(zip(freqs, decays)):
        e = env(n, attack=0.001, decay=d)
        s = osc([f] * n)
        for i in range(n):
            out[i] += s[i] * e[i] / len(freqs)
    return out


# --- the effects ---------------------------------------------------------------
# Lengths are kept short: every byte rides each disk RobotChess is on.

def fx_pawn():          # Sentry Bot: "Zap!" - a falling square-wave zap
    n = secs(0.30)
    z = mul(osc(sweep(2200, 260, n), "square", 0.35), env(n, decay=0.10))
    buzz = mul(osc(sweep(140, 90, n), "saw"), env(n, decay=0.06))
    return add((1.0, lowpass(z, 2200), 0), (0.35, buzz, 0))


def fx_knight():        # Strider Mech: lance charge - a rising whine, a thrust
    n = secs(0.50)
    whine = mul(osc(sweep(220, 1500, secs(0.36)), "saw"),
                env(secs(0.36), attack=0.25, decay=None, release=0.02))
    m = secs(0.18)
    rush = mul(lowpass(noise(m, 0x1D2C), sweep(2400, 300, m)),
               env(m, attack=0.004, decay=0.06))
    thud = mul(osc(sweep(150, 55, m)), env(m, attack=0.002, decay=0.05))
    out = add((0.6, lowpass(whine, 1800), 0), (0.9, rush, secs(0.32)),
              (0.8, thud, secs(0.32)))
    return out[:n]


def fx_bishop():        # Arc Priest: lightning - crackle over a 70 Hz hum
    n = secs(0.55)
    g = Noise(0x5EED)
    crack = []
    gate = 0.0
    for i in range(n):
        if (g.s & 0x3F) == 0:           # sparse random strikes
            gate = 1.0
        gate *= 0.985
        crack.append(g() * gate)
    hum = osc([70] * n, "saw")
    hum2 = osc([140] * n, "square")
    e = env(n, attack=0.01, decay=0.30)
    return add((0.9, lowpass(crack, 2300), 0),
               (0.35, mul(lowpass(hum, 600), e), 0),
               (0.12, mul(hum2, e), 0))


def fx_rook():          # Fortress Mech: cannon - a blast and a deep boom
    n = secs(0.50)
    blast = mul(lowpass(noise(n, 0xB00B), sweep(2400, 120, n)),
                env(n, attack=0.001, decay=0.12))
    boom = mul(osc(sweep(95, 38, n)), env(n, attack=0.002, decay=0.16))
    return add((1.0, blast, 0), (0.9, boom, 0))


def fx_queen():         # Sovereign Mech: orbital strike - charge, then beam
    n = secs(0.60)
    c = secs(0.28)
    charge = mul(osc(sweep(300, 1900, c), "triangle"),
                 env(c, attack=0.2, decay=None, release=0.01))
    b = n - c
    vib = [900 + 120 * math.sin(2 * math.pi * 23 * i / RATE) for i in range(b)]
    beam = mul(osc(vib, "square", 0.25), env(b, attack=0.003, decay=0.14))
    shim = mul(lowpass(noise(b, 0x0DD5), 1800), env(b, attack=0.003, decay=0.09))
    return add((0.55, charge, 0), (0.55, lowpass(beam, 2000), c),
               (0.55, shim, c))


def fx_king():          # Overlord Mech: crush - two heavy slams and a ring
    n = secs(0.50)
    def slam(seed):
        m = secs(0.20)
        thud = mul(osc(sweep(110, 40, m)), env(m, attack=0.001, decay=0.06))
        grit = mul(lowpass(noise(m, seed), 900), env(m, attack=0.001, decay=0.03))
        return add((1.0, thud, 0), (0.6, grit, 0))
    ring = partials(secs(0.35), [233, 371, 602], [0.12, 0.08, 0.05])
    return add((1.0, slam(0x0B0E), 0), (1.0, slam(0x0F0E), secs(0.16)),
               (0.5, ring, secs(0.16)))[:n]


def fx_select():        # a servo chirp: the robot looks up
    n = secs(0.09)
    return mul(osc(sweep(650, 1500, n), "square", 0.3), env(n, decay=0.04))


def fx_walk():          # servo whirr as a robot sets off
    n = secs(0.25)
    f = sweep(170, 260, n)
    trem = [0.75 + 0.25 * math.sin(2 * math.pi * 31 * i / RATE) for i in range(n)]
    s = mul(lowpass(osc(f, "saw"), 1100), trem,
            env(n, attack=0.03, decay=None, release=0.06))
    return [0.8 * v for v in s]


def fx_step():          # one heavy footfall
    n = secs(0.12)
    thud = mul(osc(sweep(90, 45, n)), env(n, attack=0.001, decay=0.035))
    clk = mul(lowpass(noise(n, 0x7E57), 1600), env(n, attack=0.001, decay=0.008))
    return add((1.0, thud, 0), (0.5, clk, 0))


def fx_hit():           # the blow lands: a metal clank
    n = secs(0.30)
    metal = partials(n, [410, 663, 1047, 1531], [0.10, 0.07, 0.05, 0.03])
    clk = mul(lowpass(noise(n, 0xC1A2), 2200), env(n, attack=0.001, decay=0.012))
    return add((1.0, metal, 0), (0.7, clk, 0))


def fx_shatter():       # the loser breaks apart: blast and falling debris
    n = secs(0.60)
    blast = mul(lowpass(noise(n, 0xDEB1), sweep(2300, 150, n)),
                env(n, attack=0.002, decay=0.16))
    debris = [0.0] * n
    for k, (t, f) in enumerate([(0.10, 1250), (0.17, 980), (0.24, 1430),
                                (0.31, 760), (0.40, 1110), (0.48, 890)]):
        m = secs(0.07)
        tink = partials(m, [f, f * 1.53], [0.025, 0.015])
        o = secs(t)
        for i in range(m):
            if o + i < n:
                debris[o + i] += tink[i] * (1.0 - 0.1 * k)
    return add((1.0, blast, 0), (0.7, debris, 0))


def fx_check():         # a two-tone alarm
    n = secs(0.40)
    seg = secs(0.08)
    f = [(660 if (i // seg) % 2 == 0 else 880) for i in range(n)]
    s = mul(lowpass(osc(f, "square", 0.5), 1800),
            env(n, attack=0.005, decay=None, release=0.03))
    return [0.75 * v for v in s]


def fx_mate():          # the king powers down
    n = secs(0.70)
    f = sweep(420, 45, n)
    pulse = [1.0 if (i // max(1, secs(0.02 + 0.06 * i / n))) % 2 == 0 else 0.55
             for i in range(n)]
    s = mul(lowpass(osc(f, "saw"), 1500), pulse,
            env(n, attack=0.005, decay=None, release=0.12))
    return [0.85 * v for v in s]


GEN = {
    ("pawn", "attack"): fx_pawn, ("knight", "attack"): fx_knight,
    ("bishop", "attack"): fx_bishop, ("rook", "attack"): fx_rook,
    ("queen", "attack"): fx_queen, ("king", "attack"): fx_king,
    ("board", "select"): fx_select, ("board", "walk"): fx_walk,
    ("board", "step"): fx_step, ("board", "hit"): fx_hit,
    ("board", "shatter"): fx_shatter, ("board", "check"): fx_check,
    ("board", "mate"): fx_mate,
}


def finish(x):
    """Level by loudness, not by peak: each effect is brought to RMS_TARGET
    through a tanh limiter that never passes PEAK, so a square-wave alarm and
    a transient clank sit at one level under the voices. Then the last 4 ms
    fade, and 8-bit unsigned."""
    peak = max((abs(v) for v in x), default=0) or 1.0
    x = [v / peak for v in x]
    rms = math.sqrt(sum(v * v for v in x) / len(x)) * PEAK
    if rms >= RMS_TARGET:               # loud already: scaled down
        y = [PEAK * v * RMS_TARGET / rms for v in x]
    else:                               # quiet: driven into the limiter,
        lo, hi = 1.0, 12.0              # the peak held at PEAK
        for _ in range(30):
            g = (lo + hi) / 2
            y = [PEAK * math.tanh(g * v) / math.tanh(g) for v in x]
            r = math.sqrt(sum(v * v for v in y) / len(y))
            lo, hi = (g, hi) if r < RMS_TARGET else (lo, g)
    r = secs(0.004)
    for i in range(r):
        y[len(y) - 1 - i] *= i / r
    return bytes(max(0, min(255, 128 + int(math.floor(v * 127 + 0.5)))) for v in y)


def clips():
    with open(os.path.join(FOLDER, "sfx.toml"), "rb") as f:
        cfg = tomllib.load(f)
    if int(cfg["bank"]["rate"]) != RATE:
        sys.exit("roboches_sfx: sfx.toml's rate must be %d" % RATE)
    for vname, v in cfg["voice"].items():
        for lname in v["lines"]:
            if (vname, lname) not in GEN:
                sys.exit("roboches_sfx: no generator for %s_%s" % (vname, lname))
            yield vname, lname, v["lines"][lname]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="compare with the committed WAVs; write nothing")
    a = ap.parse_args()
    record = {"tool": "tools/roboches_sfx.py", "rate": RATE, "clips": []}
    bad = 0
    for vname, lname, text in clips():
        data = finish(GEN[(vname, lname)]())
        name = "%s_%s.wav" % (vname, lname)
        path = os.path.join(FOLDER, name)
        if a.check:
            try:
                with wave.open(path, "rb") as w:
                    old = w.readframes(w.getnframes())
            except FileNotFoundError:
                old = None
            if old != data:
                print("roboches_sfx: %s differs from its generator" % name)
                bad += 1
            continue
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(1)
            w.setframerate(RATE)
            w.writeframes(data)
        record["clips"].append({"file": name, "what": text,
                                "samples": len(data),
                                "seconds": round(len(data) / RATE, 3),
                                "sha256": hashlib.sha256(data).hexdigest()})
        print("roboches_sfx: %-20s %5d samples %.2fs  %s"
              % (name, len(data), len(data) / RATE, text))
    if a.check:
        sys.exit(1 if bad else 0)
    with open(os.path.join(FOLDER, "RENDER.json"), "w") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    total = sum(c["samples"] for c in record["clips"])
    print("roboches_sfx: %d clips, %d bytes at %d Hz" % (len(record["clips"]), total, RATE))


if __name__ == "__main__":
    main()
