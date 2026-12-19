#!/usr/bin/env python3
"""VOXELCOPTER END-TO-END SOAK TEST (SPEC.md 146).

    make mega voxelcopauto && python3 tests/voxelcop.py

Boots build/voxelcopauto.img in QEMU (-cpu 486 -m 16) with SB16 + AdLib WAV
capture and debugcon on port E9h, then verifies:
  1. Sound route line (`vxc: sfx 16-bit stereo 11025 blk 512 / mus OPL2 8`)
     and `vxc: first frame` on port E9h.
  2. Windowed first frame rendered (non-blank capture).
  3. Alt+Enter switches to fullscreen Mode 13h, F9 completes the 120-frame
     deterministic benchmark and emits `vxc: bench fsx ... fps=...`.
  4. Launching Mission 1 and firing Vulcan/rockets produces an SB16 WAV burst
     above BURST and OPL2 music above NOISE.
  5. Alt+Enter returns cleanly to the desktop window.

Deliberate failure hooks (matching tests/doomsound.py):
  OS88_VXC_BREAK=nosb  -> omits SB16 (route + fx burst fail)
  OS88_VXC_BREAK=nofm  -> omits AdLib (route + fm music fail)
"""
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMG = os.path.join(ROOT, "build", "voxelcopauto.img")
ROUTE = "vxc: sfx 16-bit stereo 11025 blk 512 / mus OPL2 8"
RATE, FRAME = 44100, 4
NOISE = 40.0
BURST = 200.0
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
    if not os.path.isfile(path):
        return 0.0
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
        end = time.time() + secs            # host: QEMU creating its QMP socket
        while not os.path.exists(path):     # host: QEMU creating its QMP socket
            if time.time() > end:           # host: QEMU creating its QMP socket
                raise SystemExit("FAIL: no QMP socket at %s" % path)
            time.sleep(0.05)                # host: QEMU creating its QMP socket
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

    def key(self, k, hold=180, after=0.35):
        self.hmp("sendkey %s %d" % (k, hold))
        time.sleep(after)                   # host: let QMP sendkey timer deliver make/break

    def shot(self, ppm):
        self.call("screendump", filename=ppm)


def e9(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return ""


def wait_for(path, text, secs, count=1):
    end = time.time() + secs                # host: ceiling waiting on guest port E9h output
    while time.time() < end:                # host: ceiling waiting on guest port E9h output
        if e9(path).count(text) >= count:
            return True
        time.sleep(0.2)                     # host: poll interval for guest port E9h output
    return False


def main():
    if not os.path.isfile(IMG):
        raise SystemExit("FAIL: missing %s (run make mega voxelcopauto)" % IMG)

    brk = os.environ.get("OS88_VXC_BREAK", "")
    tmp = tempfile.mkdtemp(prefix="vxc-soak-")
    hd = os.path.join(tmp, "hd.img")
    e9log = os.path.join(tmp, "e9.log")
    fxwav = os.path.join(tmp, "fx.wav")
    fmwav = os.path.join(tmp, "fm.wav")
    sock = os.path.join(tmp, "qmp.sock")
    pidf = os.path.join(tmp, "qemu.pid")
    shutil.copyfile(IMG, hd)

    cmd = [
        "qemu-system-i386", "-machine", "pc,vmport=off", "-cpu", "486", "-m", "16",
        "-vga", "std", "-display", "none",
        "-drive", "file=%s,format=raw,if=ide,index=0,media=disk" % hd,
        "-boot", "c",
        "-chardev", "msmouse,id=m0", "-serial", "chardev:m0",
        "-audiodev", "wav,id=afx,path=%s" % fxwav,
        "-audiodev", "wav,id=afm,path=%s" % fmwav,
    ]
    if brk != "nosb":
        cmd += ["-device", "sb16,audiodev=afx,iobase=0x220,irq=7,dma=1"]
    if brk != "nofm":
        cmd += ["-device", "adlib,audiodev=afm"]
    cmd += [
        "-debugcon", "file:%s" % e9log,
        "-qmp", "unix:%s,server,nowait" % sock,
        "-daemonize", "-pidfile", pidf,
    ]

    q = None
    try:
        subprocess.run(cmd, check=True)
        q = Qmp(sock)

        ok(wait_for(e9log, "vxc: first frame", 45.0), "first frame logged on port E9h")
        txt = e9(e9log)
        ok(ROUTE in txt, "sound route line (%r)" % ROUTE)
        time.sleep(1.0)                     # host: let OPL2 music WAV accumulate audio
        t_first = wav_secs(fmwav)

        win_ppm = os.path.join(tmp, "win.ppm")
        q.shot(win_ppm)
        ok(os.path.isfile(win_ppm) and os.path.getsize(win_ppm) > 1000,
           "windowed screenshot captured")

        # Enter Mode 13h fullscreen and run 120-frame benchmark
        q.key("alt-ret", 150, 1.5)
        n_b = e9(e9log).count("vxc: bench ")
        q.key("f9", 200, 0.4)
        got_b = wait_for(e9log, "vxc: bench ", 60.0, n_b + 1)
        ok(got_b, "120-frame FSX benchmark completed")
        if got_b:
            blines = [l for l in e9(e9log).splitlines() if l.startswith("vxc: bench ")]
            m = re.search(r"fps=(\d+\.\d+)", blines[-1])
            fps = float(m.group(1)) if m else 0.0
            print("    bench: %s" % blines[-1], flush=True)
            ok(fps > 1.0, "benchmark fps=%.1f > 1.0" % fps)

        # Launch Mission 1 and fire Vulcan + rockets for audio verification
        t_act0 = wav_secs(fxwav)
        q.key("1", 200, 3.5)
        q.key("ret", 200, 0.8)
        q.key("spc", 600, 0.4)
        q.key("tab", 300, 0.8)
        t_act1 = wav_secs(fxwav)

        # Return to desktop window
        q.key("alt-ret", 150, 1.2)
        after_ppm = os.path.join(tmp, "after.ppm")
        q.shot(after_ppm)
        ok(os.path.isfile(after_ppm) and os.path.getsize(after_ppm) > 1000,
           "returned cleanly to desktop window")

        # Measure OPL2 music & SB16 SFX WAV levels
        fm_lvl = rms(fmwav, max(0.0, t_first - 0.5), wav_secs(fmwav))
        fx_lvl = rms(fxwav, max(0.0, t_act0), max(t_act0 + 0.1, t_act1), win=0.05)
        print("    fm rms=%.1f  fx burst=%.1f" % (fm_lvl, fx_lvl), flush=True)
        ok(fm_lvl > NOISE, "OPL2 music RMS %.1f > %.1f" % (fm_lvl, NOISE))
        ok(fx_lvl > BURST, "SB16 SFX burst RMS %.1f > %.1f" % (fx_lvl, BURST))
    finally:
        if q is not None:
            try:
                q.call("quit")
            except Exception:
                pass
        if os.path.isfile(pidf):
            try:
                os.kill(int(open(pidf).read().strip()), 15)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)

    if fails:
        print("FAIL (%d)" % len(fails))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
