#!/usr/bin/env python3
"""os88speak.py - speech banks for os8088 packages (SPEC.md 143).

Text-to-speech for an 8088 is done ON THE HOST. A package's voice script (a
TOML file beside its source) names its voices - each an eSpeak NG voice with
its own pitch, speed and a robot "effects box" - and the lines each one says.
This tool has two verbs:

  render SCRIPT.toml     runs eSpeak NG (https://github.com/espeak-ng/espeak-ng,
                         the maintained eSpeak; meSpeak is the same engine
                         compiled to JavaScript) for every line, applies the
                         voice's effects, and writes one small 8-bit unsigned
                         mono WAV per line at the bank's rate into the
                         script's folder, plus RENDER.json: the eSpeak NG
                         version and the exact command line of every clip.
                         Only this verb needs espeak-ng. The WAVs are
                         COMMITTED, like generated artwork (CLAUDE.md, "retain
                         the selected source and exact prompt"), so a build
                         never runs a synthesizer.

  pack SCRIPT.toml -o BANK.bin --inc IDS.inc
                         reads the committed WAVs - deterministic, no
                         synthesizer - and writes the bank a package embeds
                         (an OS88_PART asset, SPEC.md 20.12) and a NASM
                         include naming every clip (SPK_<VOICE>_<LINE>).

The bank (SPEC.md 143.2), all words little-endian:

    db 'SPK1'
    dw rate            ; Hz, 4,679..16,124 (os88pcm_play's range)
    dw count
    count x { dw offset, dw length }   ; offset from the bank's start
    ...8-bit unsigned samples

apps/os88speak.inc plays clip N of it through apps/os88pcm.inc.
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import wave

PCM_MIN, PCM_MAX = 4679, 16124          # os88pcm_play's rate window
BANK_MAX = 65535                        # one segment
MAGIC = b"SPK1"


def die(msg):
    sys.exit("os88speak: " + msg)


def load(script):
    with open(script, "rb") as f:
        cfg = tomllib.load(f)
    bank = cfg.get("bank", {})
    rate = int(bank.get("rate", 5000))
    if not PCM_MIN <= rate <= PCM_MAX:
        die("bank rate %d is outside %d..%d" % (rate, PCM_MIN, PCM_MAX))
    voices = cfg.get("voice", {})
    if not voices:
        die("%s names no [voice.*]" % script)
    clips = []                          # (voice, line, text) in bank order
    for vname, v in voices.items():
        for lname, text in v.get("lines", {}).items():
            clips.append((vname, lname, text))
    return cfg, rate, voices, clips


def clip_file(folder, vname, lname):
    return os.path.join(folder, "%s_%s.wav" % (vname, lname))


# --- render ------------------------------------------------------------------

def espeak():
    exe = shutil.which("espeak-ng")
    if not exe:
        die("render needs espeak-ng (macOS: brew install espeak-ng; Debian/"
            "Ubuntu: apt-get install espeak-ng). `pack` does not.")
    ver = subprocess.run([exe, "--version"], capture_output=True,
                         text=True).stdout.strip()
    return exe, ver


def read_wav16(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            die("%s: want 16-bit mono from espeak-ng" % path)
        rate = w.getframerate()
        raw = w.readframes(w.getnframes())
    n = len(raw) // 2
    return rate, [s / 32768.0 for s in struct.unpack("<%dh" % n, raw)]


def lowpass_resample(x, src, dst):
    """Windowed-sinc low-pass at 0.45 * dst, then sample at dst."""
    fc = 0.45 * dst / src               # cutoff, cycles per source sample
    half = 24
    taps = []
    for k in range(-half, half + 1):
        sinc = 2 * fc if k == 0 else math.sin(2 * math.pi * fc * k) / (math.pi * k)
        win = 0.42 + 0.5 * math.cos(math.pi * k / half) + 0.08 * math.cos(2 * math.pi * k / half)
        taps.append(sinc * win)
    out = []
    step = src / dst
    n = int(len(x) / step)
    for i in range(n):
        t = i * step
        c = int(t)
        acc = 0.0
        for j, h in enumerate(taps):
            idx = c + j - half
            if 0 <= idx < len(x):
                acc += x[idx] * h
        out.append(acc)
    return out


def effects(x, rate, fx):
    """The voice's effects box: comb (tin can), ring modulator, drive, crush."""
    y = list(x)
    comb_ms = float(fx.get("comb_ms", 0))
    if comb_ms > 0:
        d = max(1, int(rate * comb_ms / 1000))
        g = float(fx.get("comb_gain", 0.5))
        for i in range(d, len(y)):
            y[i] += g * y[i - d]
    ring_hz = float(fx.get("ring_hz", 0))
    if ring_hz > 0:
        mix = float(fx.get("ring_mix", 1.0))
        for i in range(len(y)):
            car = math.sin(2 * math.pi * ring_hz * i / rate)
            y[i] = y[i] * (1 - mix) + y[i] * car * mix
    peak = max((abs(v) for v in y), default=0) or 1.0
    y = [v / peak for v in y]
    drive = float(fx.get("drive", 2.0))          # loudness for a speaker
    if drive > 0:
        t = math.tanh(drive)
        y = [math.tanh(drive * v) / t for v in y]
    levels = int(fx.get("crush", 0))
    if levels >= 2:
        y = [round((v + 1) / 2 * (levels - 1)) / (levels - 1) * 2 - 1 for v in y]
    return y


def trim(x, rate, floor=0.03, pad_ms=15):
    idx = [i for i, v in enumerate(x) if abs(v) > floor]
    if not idx:
        return x
    pad = int(rate * pad_ms / 1000)
    return x[max(0, idx[0] - pad):idx[-1] + pad + 1]


def write_wav8(path, rate, y):
    data = bytes(max(0, min(255, int(round(v * 127)) + 128)) for v in y)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(rate)
        w.writeframes(data)
    return data


def render(script):
    cfg, rate, voices, clips = load(script)
    folder = os.path.dirname(os.path.abspath(script))
    exe, ver = espeak()
    record = {"espeak_ng": ver, "rate": rate, "clips": []}
    with tempfile.TemporaryDirectory() as tmp:
        for vname, lname, text in clips:
            v = voices[vname]
            es = v.get("espeak", {})
            argv = [exe, "-v", es.get("voice", "en-us"),
                    "-p", str(es.get("pitch", 50)),
                    "-s", str(es.get("speed", 175)),
                    "-a", str(es.get("amplitude", 120)),
                    "-g", str(es.get("gap", 0))]
            wav = os.path.join(tmp, "c.wav")
            argv += ["-w", wav, text]
            subprocess.run(argv, check=True)
            src, x = read_wav16(wav)
            x = trim(x, src)
            y = lowpass_resample(x, src, rate)
            y = effects(y, rate, v.get("fx", {}))
            y = trim(y, rate, floor=0.0, pad_ms=0)
            out = clip_file(folder, vname, lname)
            data = write_wav8(out, rate, y)
            shown = [os.path.basename(argv[0])] + argv[1:-3] + ["-w", "OUT.wav", text]
            record["clips"].append({
                "file": os.path.basename(out), "voice": vname, "line": lname,
                "text": text, "argv": shown, "fx": v.get("fx", {}),
                "samples": len(data), "seconds": round(len(data) / rate, 3),
                "sha256": hashlib.sha256(data).hexdigest()})
            print("os88speak: %-24s %5d samples %.2fs  %r"
                  % (os.path.basename(out), len(data), len(data) / rate, text))
    with open(os.path.join(folder, "RENDER.json"), "w") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    total = sum(c["samples"] for c in record["clips"])
    print("os88speak: %d clips, %d bytes of samples at %d Hz (%s)"
          % (len(clips), total, rate, ver))


# --- pack --------------------------------------------------------------------

def read_wav8(path, rate):
    with wave.open(path, "rb") as w:
        if (w.getsampwidth(), w.getnchannels(), w.getframerate()) != (1, 1, rate):
            die("%s: want 8-bit mono at %d Hz (re-run render)" % (path, rate))
        return w.readframes(w.getnframes())


def symbol(vname, lname, px="SPK"):
    return "%s_%s_%s" % (px, vname.upper(), lname.upper())


def pack(script, out, inc):
    cfg, rate, voices, clips = load(script)
    folder = os.path.dirname(os.path.abspath(script))
    datas = []
    for vname, lname, _ in clips:
        p = clip_file(folder, vname, lname)
        if not os.path.exists(p):
            die("%s is missing - run `os88speak.py render %s`" % (p, script))
        datas.append(read_wav8(p, rate))
    head = 8 + 4 * len(clips)
    body = bytearray()
    table = bytearray()
    for d in datas:
        table += struct.pack("<HH", head + len(body), len(d))
        body += d
    bank = MAGIC + struct.pack("<HH", rate, len(clips)) + table + body
    if len(bank) > BANK_MAX:
        die("the bank is %d bytes; one segment holds %d - shorten lines or "
            "lower the rate" % (len(bank), BANK_MAX))
    with open(out, "wb") as f:
        f.write(bank)
    name = cfg.get("bank", {}).get("name", "SPK")
    # [bank] prefix names the include's symbols (default SPK), so a package
    # may carry two banks - RobotChess's voices and its effects (142.6)
    px = cfg.get("bank", {}).get("prefix", "SPK")
    if not px.isidentifier() or not px.isupper():
        die("bank prefix %r is not an upper-case NASM name" % px)
    lines = ["; %s - generated by tools/os88speak.py pack from %s. DO NOT EDIT."
             % (os.path.basename(inc), os.path.relpath(script)),
             "%s_RATE equ %d" % (px, rate),
             "%s_COUNT equ %d" % (px, len(clips)),
             "%s_BANK_BYTES equ %d" % (px, len(bank))]
    for i, (vname, lname, text) in enumerate(clips):
        lines.append("%s equ %d    ; %s: %s" % (symbol(vname, lname, px), i, vname, text))
    # per-voice line tables, in [voice.*] order, for a package indexing by voice
    order = list(voices)
    lnames = []
    for vname in order:
        for lname in voices[vname].get("lines", {}):
            if lname not in lnames:
                lnames.append(lname)
    for lname in lnames:
        row = []
        for vname in order:
            if lname in voices[vname].get("lines", {}):
                row.append(str(symbol(vname, lname, px)))
            else:
                row.append("0FFFFh")
        lines.append("%%define %s_ROW_%s dw %s" % (px, lname.upper(), ", ".join(row)))
    with open(inc, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("os88speak: %s - %d clips, %d bytes (%.1f s at %d Hz) -> %s, %s"
          % (name, len(clips), len(bank), sum(map(len, datas)) / rate, rate,
             out, inc))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    r = sub.add_parser("render", help="run espeak-ng; write the clips")
    r.add_argument("script")
    p = sub.add_parser("pack", help="committed clips -> bank + include")
    p.add_argument("script")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--inc", required=True)
    a = ap.parse_args()
    if a.verb == "render":
        render(a.script)
    else:
        pack(a.script, a.out, a.inc)


if __name__ == "__main__":
    main()
