#!/usr/bin/env python3
"""DUKE3D'S SOUND: EFFECTS ON THE SB16, MUSIC ON ITS FM CHIP (SPEC.md 144.4).

    make duke3dauto && python3 tests/duke3dsound.py

build/duke3dauto.img on QEMU with an SB16 at 220h/IRQ 7/DMA 1 and an AdLib at
388h, each into a WAV of its own (fx.wav, fm.wav) and Port E9h into e9.log.
The row waits for Duke3D's first frame (`os88_display: first frame`), lets the
title music run for 4 guest seconds while fx.wav stays quiet, then opens the
menu (`esc`, `down`) so a menu effect plays through the ring, and verifies:

  1. the route line: `os88snd: sfx 16-bit stereo 11025 blk 512 / mus OPL2 8`;
  2. MUSIC: fm.wav RMS > NOISE over the title;
  3. EFFECTS: fx.wav quiet before the menu key, loudest 50 ms > BURST after;
  4. sequencer timing report: `os88mus: playing ...` within 30 s.

Deliberate failures:
  OS88_DUKESND_BREAK=nosb  -> 1 (sfx none) and 3 (no burst) fail, 2 passes
  OS88_DUKESND_BREAK=nofm  -> 1 (mus none), 2 and 4 fail, 3 passes
"""
import json
import os
import shutil
import socket
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import os88qemu  # noqa: E402

IMG = os.path.join(ROOT, "build", "duke3dauto.img")
ROUTE = "os88snd: sfx 16-bit stereo 11025 blk 512 / mus OPL2 8"
RATE, FRAME = 44100, 4
NOISE = 60.0
BURST = 300.0
fails = []


def ok(cond, what):
    print("  %s  %s" % ("ok  " if cond else "FAIL", what), flush=True)
    if not cond:
        fails.append(what)


def wav_secs(path):
    try:
        return max(0, os.path.getsize(path) - 44) / float(RATE * FRAME)
    except OSError:
        return 0.0


def rms(path, t0, t1, win=None):
    with open(path, "rb") as f:
        f.seek(44 + int(t0 * RATE) * FRAME)
        b = f.read(max(0, int((t1 - t0) * RATE)) * FRAME)
    n = len(b) // 2
    if n == 0:
        return 0.0
    s = struct.unpack("<%dh" % n, b[:n * 2])
    if not win:
        return (sum(x * x for x in s) / float(n)) ** 0.5
    w = int(win * RATE) * 2
    best = 0.0
    for i in range(0, max(1, n - w + 1), w // 2 or 1):
        seg = s[i:i + w]
        if seg:
            best = max(best, (sum(x * x for x in seg) / float(len(seg))) ** 0.5)
    return best


class Qmp:
    def __init__(self, path, secs=20.0):
        end = time.time() + secs            # host: QEMU creating its socket
        while not os.path.exists(path):     # host: QEMU creating its socket
            if time.time() > end:           # host: QEMU creating its socket
                raise SystemExit("FAIL: no QMP socket at %s" % path)
            time.sleep(0.05)                # host: QEMU creating its socket
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(path)
        self.f = self.s.makefile("rwb")
        self.f.readline()
        self.call("qmp_capabilities")

    def call(self, c, **a):
        m = {"execute": c}
        if a:
            m["arguments"] = a
        self.f.write((json.dumps(m) + "\n").encode())
        self.f.flush()
        while True:
            r = json.loads(self.f.readline())
            if "return" in r or "error" in r:
                return r

    def hmp(self, line):
        return self.call("human-monitor-command", **{"command-line": line})

    def read(self, linear, n):
        r = self.hmp("xp /%dbx 0x%x" % (n, linear))["return"]
        return bytes(int(w, 16) for ln in r.splitlines()
                     for w in ln.split(":", 1)[1].split())[:n]


def e9(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return ""


def wait_for(path, text, secs):
    end = time.time() + secs        # host: a ceiling on guest output, which is the wait
    while time.time() < end:        # host: a ceiling on guest output, which is the wait
        if text in e9(path):
            return True
        time.sleep(0.25)            # host: a ceiling on guest output, which is the wait
    return False


def main():
    if not os.path.exists(IMG):
        raise SystemExit("FAIL: %s missing - make duke3dauto" % IMG)
    brk = os.environ.get("OS88_DUKESND_BREAK", "")
    wd = os88qemu.workdir("duke3d")
    hd = os.path.join(wd, "hd.img")
    shutil.copyfile(IMG, hd)
    fx, fm, log = (os.path.join(wd, n) for n in ("fx.wav", "fm.wav", "e9.log"))
    sock, pid = os88qemu.paths("duke3d")
    cmd = ["qemu-system-i386", "-machine", "pc,vmport=off", "-cpu", "486", "-m", "16",
           "-vga", "std", "-display", "none",
           "-drive", "file=%s,format=raw,if=ide,index=0,media=disk" % hd,
           "-boot", "c", "-chardev", "msmouse,id=m0", "-serial", "chardev:m0",
           "-audiodev", "wav,id=fx,path=%s" % fx,
           "-audiodev", "wav,id=fm,path=%s" % fm,
           "-debugcon", "file:%s" % log,
           "-qmp", "unix:%s,server,nowait" % sock,
           "-daemonize", "-pidfile", pid]
    if brk != "nosb":
        cmd += ["-device", "sb16,audiodev=fx,iobase=0x220,irq=7,dma=1"]
    if brk != "nofm":
        cmd += ["-device", "adlib,audiodev=fm"]
    os88qemu.own(pid, sock)
    os88qemu.start(cmd)
    q = Qmp(sock)
    t_start = time.time()

    if not wait_for(log, "os88_display: first frame", 180):
        print(e9(log)[-2000:])
        raise SystemExit("FAIL: Duke3D drew no first frame in 180 s")
    print("  Duke3D's first frame %.0f s after power-on" % (time.time() - t_start))
    a0, m0 = wav_secs(fx), wav_secs(fm)
    os88qemu.pace(q, 4.0)
    a1, m1 = wav_secs(fx), wav_secs(fm)
    q.hmp("sendkey esc")
    os88qemu.pace(q, 0.5)
    q.hmp("sendkey down")
    os88qemu.pace(q, 2.5)
    a2 = wav_secs(fx)

    line = [x for x in e9(log).splitlines() if x.startswith("os88snd:")]
    print("  route: %s" % (line[0] if line else "(none)"))
    ok(line and line[0].strip() == ROUTE, "1. the route is %r" % ROUTE)

    lvl = rms(fm, m0 + 0.5, m1) if m1 > m0 + 1 else 0.0
    ok(lvl > NOISE, "2. music: fm.wav RMS %.0f over the title (> %.0f)"
       % (lvl, NOISE))

    quiet = rms(fx, a0, a1) if a1 > a0 else 0.0
    burst = rms(fx, a1, min(a2, a1 + 2.5), win=0.05) if a2 > a1 else 0.0
    ok(quiet < NOISE and burst > BURST,
       "3. effects: fx.wav RMS %.0f before menu (< %.0f), loudest 50 ms "
       "after it %.0f (> %.0f)" % (quiet, NOISE, burst, BURST))

    have = wait_for(log, "os88mus: playing", 30)
    rep = [x for x in e9(log).splitlines() if x.startswith("os88mus: playing")]
    if rep:
        print("  " + rep[0])
    ok(have, "4. the sequencer reports itself playing")

    try:
        q.call("quit")
    except Exception:
        pass
    if fails:
        print("FAIL: %d of 4 (%s)" % (len(fails), "; ".join(fails)))
        return 1
    print("PASS: duke3dsound")
    return 0


if __name__ == "__main__":
    sys.exit(main())
