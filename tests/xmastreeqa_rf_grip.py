#!/usr/bin/env python3
"""xmastreeqa_rf_grip.py - MANUAL PROBE - not a gate. Final pass: does the
window's resize grip (the box at the right end of the status bar) flash
when the package repaints its status bar? MartyPC VGA XT, the space
selector after New Scene. For each of 8 taps (Right, Left alternately) the
paused machine is advanced in 2 ms steps for 1.2 s; every sample whose grip
box (x 624..639, y 438..455) differs from the settled grip is counted, with
the run lengths (a flash = the grip changes and comes back). The first
deviating frame is saved, enlarged, next to the settled one."""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xmastreeqa_rb_feedback as F  # noqa
from xmastreeqa_lib import *  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-rf-grip.json")
EV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "xmastree", "evidence")
rep = {"taps": []}
G = (slice(438, 456), slice(608, 640))
with session() as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    saved = False
    for i in range(8):
        k = "ArrowRight" if i % 2 == 0 else "ArrowLeft"
        D.mo.to(560, 300); D.drain(); guest(m, 0.8)
        m.pause()
        base = F.fb(m)
        g0 = base[G].copy()
        m.key(k, up=False); t0 = F.cyc(m)
        runs, cur, n, first = [], 0, 0, None
        for s in range(600):
            m.advance(cycles=int(F.HZ * 0.002))
            if s == 30:
                m.key(k, down=False)
            f = F.fb(m)
            dev = (f[G] != g0).any(-1).sum()
            if dev:
                n += 1; cur += 1
                if first is None:
                    first = ((F.cyc(m) - t0) * 1000.0 / F.HZ, int(dev), f.copy())
            elif cur:
                runs.append(cur * 2); cur = 0
        if cur:
            runs.append(cur * 2)
        final_dev = int((F.fb(m)[G] != g0).any(-1).sum())
        m.run()
        row = dict(key=k, samples_deviating=n, runs_ms=runs, final_dev_px=final_dev,
                   first_ms=first and round(first[0], 1), first_px=first and first[1])
        rep["taps"].append(row)
        print("tap %d %-10s grip deviated in %d of 600 2-ms samples, runs (ms) %s, settled grip back: %s, first at %s ms (%s px)"
              % (i + 1, k, n, runs, final_dev == 0, row["first_ms"], row["first_px"]), flush=True)
        if first and not saved:
            a = Image.fromarray(base[430:460, 560:640]).resize((640, 240), Image.NEAREST)
            b = Image.fromarray(first[2][430:460, 560:640]).resize((640, 240), Image.NEAREST)
            c = Image.new("RGB", (640, 490), (255, 255, 255)); c.paste(a, (0, 0)); c.paste(b, (0, 250))
            c.save(os.path.join(EV, "vga-rf-grip-flash.png")); saved = True
json.dump(rep, open(OUT, "w"), indent=1, default=str)
