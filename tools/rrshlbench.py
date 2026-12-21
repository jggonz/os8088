#!/usr/bin/env python3
"""rrshlbench.py - what SHL's PAGES cost (REGULUS-SPEC 15.8).

A MEASUREMENT, not a suite row: MartyPC's cycle counter round SHL's FRAME
verb while the shell's pages are driven by keys, on one machine.

    python3 tools/rrshlbench.py MACHINE [--json OUT]    # h, c, v or a name

For every step (a page opened, an arrow, a value change, the title's
blink) it prints the SHL frames that followed the key: each frame's cycles
in SHL's FRAME (inclusive: the sound polls inside it too), the glyph cells
it put (a breakpoint at the text routine: `sh_run`'s CX, or before 15.8
`sh_text`'s string length), the bar cells and the bytes it cleared; then,
in a second pass with no breakpoints, the glass frame by frame OUTSIDE THE
VIEW (the ship turns inside it every frame): the frames that changed
before it settled and the TRANSIENT pixels - those that were neither the
old picture nor the new one at a frame's end.

Cycles are the 4.77 MHz guest's own (MartyPC's counter), so a cell's
microseconds are cycles / 4.77.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path[:0] = [HERE]
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import rrprobe                                              # noqa: E402
from rrbench import lstoff, MACH                            # noqa: E402

K = rrprobe.K
HZ = 4.772727

# (what, keys before it, the key measured, or a mailbox mode)
STEPS = [
    ("OPTIONS opens", [], "KeyO"),
    ("OPTIONS: Down", [], "ArrowDown"),
    ("OPTIONS: Right (a value)", [], "ArrowRight"),
    ("OPTIONS: Up", [], "ArrowUp"),
    ("OPTIONS: Right (back)", ["ArrowDown"], "ArrowRight"),
    ("TITLE opens (Esc)", ["ArrowUp"], "Escape"),
    ("TITLE: blink", [], None),
    ("SETUP opens", [], "Enter"),
    ("SETUP: Down", [], "ArrowDown"),
    ("SETUP: Right (a ship)", [], "ArrowRight"),
    ("SETUP: Left (back)", [], "ArrowLeft"),
    ("SETUP: Up", [], "ArrowUp"),
    ("TITLE (Esc)", [], "Escape"),
    ("NEW RUN opens", [], "KeyN"),
    ("NEW RUN: a digit", [], "Digit5"),
    ("TITLE again (Esc)", [], "Escape"),
    ("RESULT opens", [], "mode:RESULT"),
]
if os.environ.get("RRSHLSTEPS") == "title":     # (15.9: the front screen's
    STEPS = [                                   # keys; the glass pass ends
        ("OPTIONS opens", [], "KeyO"),          # on the title)
        ("TITLE opens (Esc)", [], "Escape"),
        ("TITLE: Down", [], "ArrowDown"),
        ("TITLE: Up", [], "ArrowUp"),
        ("TITLE: 2 (a slot)", [], "Digit2"),
        ("TITLE: D (an empty slot)", [], "KeyD"),
        ("TITLE: X (the hint back)", [], "KeyX"),
        ("TITLE: 1 (a slot)", [], "Digit1"),
    ]
elif os.environ.get("RRSHLSTEPS") == "pages":  # (15.9.7: the other pages,
    STEPS = [                                   # reached from the front
        ("OPTIONS opens", [], "KeyO"),          # screen as it is now)
        ("OPTIONS: Down", [], "ArrowDown"),
        ("OPTIONS: Right (a value)", [], "ArrowRight"),
        ("OPTIONS: Left (back)", [], "ArrowLeft"),
        ("OPTIONS: Up", [], "ArrowUp"),
        ("TITLE opens (Esc)", [], "Escape"),
        ("NEW RUN opens (Enter)", [], "Enter"),
        ("NEW RUN: a digit", [], "Digit5"),
        ("TITLE (Esc)", [], "Escape"),
        ("SETUP opens (QUICK SKIRMISH)", ["ArrowDown"], "Enter"),
        ("SETUP: Down", [], "ArrowDown"),
        ("SETUP: Right (a ship)", [], "ArrowRight"),
        ("SETUP: Left (back)", [], "ArrowLeft"),
        ("SETUP: Up", [], "ArrowUp"),
        ("RESULT opens", [], "mode:RESULT"),
    ]
elif os.environ.get("RRSHLSTEPS") == "newrun":  # (15.10: NEW RUN's pages,
    STEPS = [                                   # a fresh disk's slot 1)
        ("NEW RUN opens: SHIPS", [], "Enter"),
        ("SHIPS: Down (KITE)", [], "ArrowDown"),
        ("SHIPS: Up (WREN)", [], "ArrowUp"),
        ("PILOT opens (Tab)", [], "Tab"),
        ("PILOT: Right", [], "ArrowRight"),
        ("PILOT: Left", [], "ArrowLeft"),
        ("HUB opens (Enter)", [], "Enter"),
        ("HUB: Up (PERKS)", [], "ArrowUp"),
        ("PERKS opens (Enter)", [], "Enter"),
        ("PERKS: Down", [], "ArrowDown"),
        ("HUB again (Esc)", [], "Escape"),
        ("UPGRADES opens", ["ArrowUp", "ArrowRight"], "Enter"),
        ("UPGRADES: Down", [], "ArrowDown"),
        ("HUB again (Esc) ", [], "Escape"),
        ("TITLE (Esc)", [], "Escape"),
    ]
NFR = 6


def rd16(m, a):
    return struct.unpack("<H", bytes(m.read(a, 2)))[0]


def geom(m, seg):
    ctx = rd16(m, m.lin(seg, K["RRH_CTX"]))
    g = m.lin(seg, ctx + K["RRC_GEOM"])
    return {k: rd16(m, g + K["RRG_" + k]) for k in ("SW", "SH", "VX", "VY", "VW", "VH")}


def post(p, key):
    """A mailbox mode request written into a STOPPED guest (rrprobe's
    command() without its wait: the frames that carry it out are measured)."""
    a = p.m.lin(p.block()["spine"], K["RR_DBG_OFF"])
    p.m.write(a + K["RRMB_ARG0"], struct.pack("<HH", K["RRMO_" + key[5:]], 0))
    p.m.write(a + K["RRMB_CMD"], bytes([rrprobe.CMDS["mode"]]))


def frames_of(m, p, shl, spine, labs, key, nfr=NFR):
    """Stopped at SHL's FRAME entry; press `key`; nfr SHL frames recorded."""
    out, cur, top = [], None, None
    if key and key.startswith("mode:"):
        post(p, key)
        key = None
    elif key:
        m.key(key)
    names = labs["names"]
    m.breakpoints(labs["bps"])
    while len(out) < nfr:
        m.run()
        if not m.wait_stop(120, poll=0.001):
            raise SystemExit("no stop")
        st = m.status()
        nm = names.get(((st["cs"] << 4) + st["ip"]) & 0xFFFFF)
        cy = int(st["cycles"])
        r = m.regs()
        if nm == "entry":
            cur = {"c0": cy, "cells": 0, "bars": 0, "clr": 0, "runs": 0}
            top = (r["sp"] + 4) & 0xFFFF
        elif nm == "mret" and cur is not None and r["sp"] == top:
            cur["cycles"] = cy - cur.pop("c0")
            out.append(cur)
            cur = None
        elif cur is None:
            continue
        elif nm == "text":
            if labs["new"]:
                cur["cells"] += r["cx"]
            else:                       # (sh_text: DS:SI a NUL-ended string)
                s = bytes(m.read(m.lin(shl, r["si"]), 64))
                cur["cells"] += s.index(0)
            cur["runs"] += 1
        elif nm == "bar":
            cur["bars"] += r["cx"]
        elif nm == "clr":
            cur["clr"] += r["bx"] * r["cx"]
    m.breakpoints([labs["bps"][0]])
    return out


def glass(m, p, g, key, name="", nfr=int(os.environ.get("GLASSN", "75"))):
    """The glass outside the view, a frame at a time, after `key`."""
    m.breakpoints([])
    if key and key.startswith("mode:"):
        post(p, key)
        key = None
    w, h, d0 = m.fbuf(0)
    sx, sy = w / g["SW"], h / g["SH"]   # (the raster can be wider than the
    vx0, vx1 = int((g["VX"]) * sx) - 16, int((g["VX"] + g["VW"]) * sx) + 16  # mode;
    vy0, vy1 = int(g["VY"] * sy) - 3, int((g["VY"] + g["VH"]) * sy) + 3    # a margin:
    vx0, vy0 = max(vx0, 0), max(vy0, 0)     # the Hercules raster's edge, the frame)

    def mask(d):
        rows = []
        for y in range(h):
            row = d[y * w * 3:(y + 1) * w * 3]
            if vy0 <= y < vy1:
                row = row[:vx0 * 3] + b"\0" * ((vx1 - vx0) * 3) + row[vx1 * 3:]
            rows.append(row)
        return rows
    shots = [mask(d0)]
    if key:
        m.key(key)
    for _ in range(nfr):
        m.advance(frames=1)
        shots.append(mask(m.fbuf(0)[2]))
    first, last = shots[0], shots[-1]
    import hashlib
    sig = [hashlib.md5(b"".join(shots[-1 - i])).hexdigest() for i in (0, 1)]
    if os.environ.get("SHOTDIR"):       # (the glass as the step left it,
        nm = os.path.join(os.environ["SHOTDIR"], "%s.png" % name)    # the view
        M.write_png_rgb(nm, w, h, b"".join(last))                     # blacked)
    moved, trans, last_change = 0, 0, 0
    for k in range(1, len(shots)):
        ch = sum(a != b for a, b in zip(shots[k], shots[k - 1]))
        if ch:
            moved += 1
            last_change = k
        t = 0
        for y in range(h):
            a, b, c = shots[k][y], first[y], last[y]
            if a != b and a != c:
                t += sum(1 for x in range(w) if a[x * 3:x * 3 + 3] != b[x * 3:x * 3 + 3]
                         and a[x * 3:x * 3 + 3] != c[x * 3:x * 3 + 3])
        trans = max(trans, t)
    return {"frames_changed": moved, "settled_at": last_change, "transient": trans,
            "sig": sorted(sig)}


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    machine = MACH.get(argv[0], argv[0])
    jout = argv[argv.index("--json") + 1] if "--json" in argv else None
    lst = "build/rrshl.lst"
    new = True
    try:
        textoff = lstoff(lst, "sh_run")
    except KeyError:
        new, textoff = False, lstoff(lst, "sh_text")
    res = []
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img",
                     machine=machine, quick=True) as ui:
        m = ui.m
        ui.path("B:/REGULUS.O88")
        w = ui.wait_window("Regulus Run")
        p = rrprobe.Probe(m, w)
        m.key("Enter")
        b = p.wait(lambda b: b["bracket"] and b["ticks"] > 20
                   and b["mode"] == K["RRMO_TITLE"], "the title", guest=90)
        spine, shl = b["spine"], b["slots"]["M1"][0]
        g = geom(m, shl)
        ent = rd16(m, m.lin(shl, K["RRH_VERBS"] + 2 * 5))
        names, bps = {}, []

        def bp(seg, off, nm):
            bps.append({"type": "execseg", "seg": seg, "off": off})
            names[((seg << 4) + off) & 0xFFFFF] = nm
        bp(shl, ent, "entry")
        bp(spine, lstoff("build/regulus.lst", "rr_mret"), "mret")
        bp(shl, textoff, "text")
        for lab, nm in (("sh_bar", "bar"), ("sh_clr1", "clr"), ("sh_fill", "clr")):
            try:
                bp(shl, lstoff(lst, lab), nm)
            except KeyError:
                pass
        labs = {"names": names, "bps": bps, "new": new}
        print("%s: %s, screen %dx%d, view %d,%d %dx%d" % (
            machine, "sh_run" if new else "sh_text (before 15.8)",
            g["SW"], g["SH"], g["VX"], g["VY"], g["VW"], g["VH"]), flush=True)
        gonly = bool(os.environ.get("GLASSONLY"))
        for what, pre, key in ([] if gonly else STEPS):
            for k in pre:
                m.breakpoints([])
                m.run()
                M.key_taken(m, k, ui=False, tail=0.3)
            p.wait_ticks(6)
            # the glass first (its own copy of the step: the key, then back)
            m.breakpoints([bps[0]])
            m.run()
            m.wait_stop(60, poll=0.001)
            if key is None:             # the blink: wait for SHL to draw
                fr = []
                for _ in range(40):
                    fr = frames_of(m, p, shl, spine, labs, None, 1)
                    if fr[0]["cells"]:
                        break
                gl = {}
            else:
                fr = frames_of(m, p, shl, spine, labs, key)
                gl = {}
            drew = [f for f in fr if f["cells"] or f["bars"] or f["clr"]]
            cyc = sum(f["cycles"] for f in drew)
            cells = sum(f["cells"] for f in drew)
            idle = min(f["cycles"] for f in fr)
            print("  %-26s frames %s" % (what, " ".join(
                "%d/%dc%s%s" % (f["cycles"], f["cells"],
                                "/%db" % f["bars"] if f["bars"] else "",
                                "/%dz" % f["clr"] if f["clr"] else "") for f in fr)),
                flush=True)
            r = {"step": what, "frames": fr, "draw_frames": len(drew),
                 "cycles": cyc, "cells": cells, "idle": idle,
                 "ms": round(cyc / HZ / 1000.0, 1),
                 "per_cell": round((cyc - idle * len(drew)) / cells) if cells else None}
            print("  %-26s -> %d cells, %d cycles, %.1f ms at 4.77 MHz, %s cycles a cell, "
                  "%d frame(s) drawing" % ("", cells, cyc, r["ms"], r["per_cell"],
                                           len(drew)), flush=True)
            res.append(r)
            m.breakpoints([])
            m.run()
        # THE GLASS: the same steps again, sampled a frame at a time
        m.breakpoints([])
        m.run()
        if gonly:
            res = [{"step": w_} for w_, _, _ in STEPS]
        else:
            M.key_taken(m, "Enter", ui=False, tail=0.5)     # (RESULT -> SETUP)
            M.key_taken(m, "Escape", ui=False, tail=0.5)    # (-> TITLE)
        p.wait(lambda b: b["mode"] == K["RRMO_TITLE"], "the title", 20)
        for i, (what, pre, key) in enumerate(STEPS):
            if key is None:
                continue
            for k in pre:
                m.run()
                M.key_taken(m, k, ui=False, tail=0.3)
            m.run()
            p.wait_ticks(6)
            m.pause()
            gl = glass(m, p, g, key, "%02d" % i)
            m.run()
            res[i]["glass"] = gl
            print("  %-26s glass: %d frame(s) changed, the last %d, worst transient %d px"
                  % (what, gl["frames_changed"], gl["settled_at"], gl["transient"]),
                  flush=True)
    if jout:
        json.dump({"machine": machine, "new": new, "steps": res}, open(jout, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
