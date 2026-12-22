#!/usr/bin/env python3
"""Drive tests/ffprobe/ffp3.asm: Floppy Flipper's probe P6, the LED display
(apps/flipper/ffdmd.inc, tools/ffdmd.py).

Not a suite row. It packs the clips under docs/plans/floppy-flipper/clips/
(and three made here) into FFCLIPS.BIN, builds the probe and a scratch
floppy into build/ffp/, boots it on MartyPC and reports, a card and a mode:
what a clip frame costs to DECODE, what its dirty spans cost to WRITE, a
full repaint, a score's digits, a two-line message, and the worst game frame
under a budget - and checks finished frames against a host rendering of the
same canvas. MartyPC times the CGA and the Hercules faithfully; its VGA
charges no ISA wait states, so every VGA figure is a FLOOR.

    python3 tests/ffprobe/ffp3.py time  [vga|cga|herc ...]   clocks, every clip
    python3 tests/ffprobe/ffp3.py check [vga|cga|herc ...]   frames against the host
    python3 tests/ffprobe/ffp3.py codec                      lists, raw, the choice (CGA)
    python3 tests/ffprobe/ffp3.py variants                   the decoder built other ways
    python3 tests/ffprobe/ffp3.py budget CARD BYTES...       the worst frame at a budget
    python3 tests/ffprobe/ffp3.py shots [vga|cga|herc ...]   pictures into build/ffp/
"""
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import os88geom as G       # noqa: E402
import ffdmd as D          # noqa: E402

OUT = ROOT / "build" / "ffp"
CLIPS = ROOT / "docs/plans/floppy-flipper/clips"
MACHINE = {"vga": "os8088_xt_vga", "cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla"}
FPS = {"vga": 35, "cga": 30, "herc": 25}
BLOBS = {"auto": "FFCLIPS.BIN", "lists": "FFCLIPL.BIN", "raw": "FFCLIPR.BIN"}
MARKS = ("t0", "t1", "t2", "s0", "s1", "m0", "m1")


def clip_paths():
    real = sorted(CLIPS.glob("*.json"))
    made = D.gen(OUT / "clips")
    return real + made


def build(variant=""):
    """-> (symbols, {codec: [(meta, frames, stats)]}). `variant` builds the
    probe another way, as ffp3<variant>.*: "u4" and "u8" a poke list's round
    of 4 and of 8 (it is 1), "nl" without the lists at all."""
    OUT.mkdir(parents=True, exist_ok=True)
    run = lambda *a: subprocess.run(a, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    name = "ffp3" + variant
    extra = {"u4": ["-DFD_U=4"], "u8": ["-DFD_U=8"], "nl": ["-DFD_NOLISTS"]}.get(variant, [])
    run("nasm", "-f", "bin", "-w+error", "-I", "apps/", *extra,
        "--before", "[map symbols %s]" % (OUT / (name + ".map")),
        "-o", str(OUT / (name + ".bin")), "tests/ffprobe/ffp3.asm")
    run("python3", "tools/os88pkg.py", str(OUT / (name + ".bin")), "-o", str(OUT / "ffp3.o88"))
    paths = clip_paths()
    clips = {}
    for codec, fname in BLOBS.items():
        blob, cl = D.build(paths, codec, quiet=True)
        (OUT / fname).write_bytes(blob)
        clips[codec] = [(m, D.decode(s, m["frames"]), st) for m, s, st in cl]
    run("python3", "tools/os88disk.py", "-o", str(OUT / "ffp3-360.img"), "--size", "360",
        "--no-pack", str(OUT / "ffp3.o88"), *[str(OUT / f) for f in BLOBS.values()])
    sym = {}
    for line in (OUT / (name + ".map")).read_text().splitlines():
        t = line.split()
        if len(t) == 3 and (t[2].startswith(("f3_", "fd_", "..@f3_"))):
            sym[t[2]] = int(t[0], 16)
    return sym, clips


class Probe:
    """A booted machine with the probe in its bracket."""

    def __init__(self, ui, card, sym, codec="auto"):
        self.ui, self.m, self.card, self.sym = ui, ui.m, card, sym
        m = self.m
        ui.open_drive("B")
        ui.open("FFP3.O88")
        w = ui.window("Flipper probe 3")
        raw = m.read(m.sym("wm_wins"), G.MAX_WIN * G.WIN_SIZE)
        self.base = struct.unpack_from("<H", raw, w.i * G.WIN_SIZE + G.W_SEG)[0] << 4
        self.enter(codec)

    def at(self, n):
        return self.base + self.sym[n]

    def byte(self, n):
        return self.m.read(self.at(n), 1)[0]

    def word(self, n):
        return struct.unpack("<H", self.m.read(self.at(n), 2))[0]

    def poke(self, n, *vals, word=False):
        self.m.write(self.at(n), b"".join(struct.pack("<H" if word else "<B", v) for v in vals))

    def stop(self, n, limit=120):
        m = self.m
        m.bp_exec(self.at(n))
        m.run()
        assert m.wait_stop(limit) == "breakpoint", "never reached " + n
        return m.status()["cycles"]

    def free(self):
        self.m.bp_exec()
        self.m.run()

    def enter(self, codec="auto"):
        """Enter: the blob read, the mode set, the first frame."""
        m = self.m
        self.m.write(self.at("f3_n_blob"), BLOBS[codec].encode())
        t0 = m.status()["cycles"]
        m.key("Enter")
        first = self.stop("..@f3_t0", 300)
        res = chr(self.byte("f3_res"))
        assert res == "K", "the probe answered %r" % res
        self.fdbss = self.sym["f3_fdbss"]
        self.free()
        return (first - t0) / M.GUEST_HZ

    def leave(self):
        self.cmd(27)
        self.m.advance(frames=30)
        self.m.run()

    def cmd(self, key):
        """A key, through f3_cmd, and wait for the frame loop to take it."""
        self.poke("f3_cmd", key if isinstance(key, int) else ord(key))
        for _ in range(200):
            self.m.advance(frames=1)
            if self.byte("f3_cmd") == 0:
                self.m.run()
                return
        raise AssertionError("the probe never took the key %r" % key)

    def mode(self, mode, via=None):
        """The display's mode (FDM_*) and, on CGA, by the image or direct."""
        self.poke("f3_dmode", (mode - 1) % 256)
        if via is not None and self.byte("f3_via") != via:
            self.poke("f3_via", via)
        self.cmd("e")                       # (it steps the mode, then sets it)
        assert self.byte("f3_dmode") == mode
        self.m.advance(frames=12)
        self.m.run()

    def layer(self, which):
        """The 384 bytes of the text (0) or clip (1) layer."""
        return self.m.read(self.base + self.fdbss + 384 * which, 384)

    def trace(self):
        marks = {self.at("..@f3_" + k): k for k in MARKS}
        marks[self.at("fd_dframe")] = "df"      # a clip frame decoded
        marks[self.at("fd_stop")] = "st"        # ...or the clip ended
        return M.bp_trace(self.m, *marks, log=True, cap=4000000), marks


def frames_of(hits):
    """[(name, cycles)] -> a dict a game frame: tick, write, blit, all, and
    the score's and message's spans where they ran."""
    out, cur = [], None
    for n, c in hits:
        if n == "t0":
            if cur and "t2" in cur:
                cur["period"] = c - cur["t0"]
                out.append(cur)
            cur = {"t0": c}
        elif cur is not None:
            cur[n] = c
    res = []
    for f in out:
        r = dict(tick=f["t1"] - f["t0"], write=f["t2"] - f["t1"],
                 all=f["t2"] - f["t0"], period=f["period"],
                 dec=f["t0"] < f.get("df", 0) < f["t1"], end=f["t0"] < f.get("st", 0) < f["t1"])
        if "s0" in f and "s1" in f:
            r["score"] = f["s1"] - f["s0"]
        if "m0" in f and "m1" in f:
            r["msg"] = f["m1"] - f["m0"]
        res.append(r)
    return res


def mpw(v):
    """mean / 95th / worst."""
    if not v:
        return "-"
    s = sorted(v)
    return "%5.0f /%6d /%6d" % (sum(s) / float(len(s)), s[min(len(s) - 1, int(len(s) * .95))], s[-1])


def play(g, cid, budget=576, bdec=None, tail=10):
    """Clip `cid` from its start to its end and the text layer's repaint
    after it, every mark logged. `budget` is fd_write's canvas bytes a game
    frame, `bdec` its budget in a frame that decoded. -> the game frames."""
    m = g.m
    g.poke("f3_budget", budget, word=True)
    g.poke("f3_bdec", budget if bdec is None else bdec, word=True)
    g.backlog = 0
    tr, marks = g.trace()
    with tr:
        g.poke("f3_cmd", ord("1") + cid)
        seen = False
        for _ in range(4000):
            m.advance(frames=6)
            p = g.byte("fd_play")
            seen = seen or p == 1
            if p == 1:
                g.backlog = max(g.backlog, g.byte("fd_nd"))
            if seen and p == 0 and g.byte("fd_nd") == 0:
                break
        else:
            raise AssertionError("clip %d never ended" % cid)
        m.advance(frames=tail)
    hits = [(marks[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in marks]
    return frames_of(hits)


def fit(rows):
    """Least squares: clocks = a + b x rows + c x bytes."""
    import numpy as np
    a = np.array([[1.0, r, b] for r, b, _ in rows])
    y = np.array([c for _, _, c in rows], dtype=float)
    k, *_ = np.linalg.lstsq(a, y, rcond=None)
    err = np.abs(a @ k - y)
    return k, float(err.max())


def boot(card):
    return os88ui.boot("build/os8088-360.img", apps=str(OUT / "ffp3-360.img"),
                       machine=MACHINE[card], quick=True)


def configs(card, alone=False):
    """(mode, via, label). via: 0 straight onto the screen, 1 into the RAM
    image and each span copied to the screen, 2 the image alone."""
    out = []
    for mode in D.MODES[card]:
        n = D.MODE_NAME[mode]
        if card == "vga":
            out.append((mode, None, n))
            continue
        if card == "cga":
            out.append((mode, 0, n + ", direct"))
        if alone:
            out.append((mode, 2, n + ", into the image"))
        out.append((mode, 1, n + ", image + copy"))
    return out


def cmd_time(cards, sym, clips):
    cl = clips["auto"]
    for card in cards:
        print("==== %s (%s), %d game frames a second ====" % (card, MACHINE[card], FPS[card]))
        with boot(card) as ui:
            g = Probe(ui, card, sym)
            for mode, via, label in configs(card, alone=True):
                g.mode(mode, via)
                print("-- %s --" % label)
                pts, idle, idle_all, period, rep = [], [], [], [], []
                for cid, (meta, frames, stats) in enumerate(cl):
                    fr = play(g, cid)
                    dec = [f for f in fr if f["dec"] or f["end"]]
                    idle += [f["tick"] for f in fr if not (f["dec"] or f["end"])]
                    idle_all += [f["all"] for f in fr if not (f["dec"] or f["end"]) and f["write"] < 400]
                    period += [f["period"] for f in fr]
                    n = meta["frames"]
                    assert len(dec) == n + 1 and dec[n]["end"], (meta["name"], len(dec), n)
                    body = dec[1:n]
                    for f, st in zip(body, stats[1:]):
                        pts.append((st["rows"], st["span"], f["write"]))
                    rep += [dec[0]["write"], dec[n]["write"]]
                    print("  %-8s decode %s   write %s   game frame %s"
                          % (meta["name"], mpw([f["tick"] for f in body]),
                             mpw([f["write"] for f in body]), mpw([f["all"] for f in body])))
                k, e = fit(pts)
                print("  write = %.0f + %.0f a row + %.1f a canvas byte (worst miss %.0f)" % (k[0], k[1], k[2], e))
                print("  a full repaint (24 rows, 384 bytes): %s" % mpw(rep))
                print("  a game frame with no clip frame due: tick %s; tick and an empty write %s"
                      % (mpw(idle), mpw(idle_all)))
                print("  frame period %s clk" % sorted(set(round(p, -3) for p in period)))
            text(g)
            g.leave()


def text(g):
    """The text demo: the message's cost, a score update's, and their rows."""
    for mode, via, label in configs(g.card, alone=True):
        g.mode(mode, via)
        g.poke("f3_budget", 576, word=True)
        g.poke("f3_bdec", 576, word=True)
        tr, marks = g.trace()
        with tr:
            g.m.advance(frames=4)
            g.poke("f3_cmd", ord("t"))
            g.m.advance(frames=160)
        hits = [(marks[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in marks]
        fr = frames_of(hits)
        i0 = next(i for i, f in enumerate(fr) if "msg" in f)   # the key was taken here
        a, b, rest = fr[i0 + 1], fr[i0 + 2], fr[i0 + 4:]
        print("  text, %s: the two-line message drawn %d clk, its 24 rows written %d; the score's ten "
              "digits drawn %d, written %d" % (label, fr[i0]["msg"], a["write"], a["score"], b["write"]))
        print("      a score update (4 digits change): drawn %s, written %s, the game frame %s"
              % (mpw([f["score"] for f in rest]), mpw([f["write"] for f in rest]),
                 mpw([f["score"] + f["all"] for f in rest])))
        g.cmd("s")


class Glass:
    """The display's pixels off the card's finished frame."""

    def __init__(self, card):
        import numpy as np
        self.np, self.card, self.off = np, card, None

    def observed(self, m):
        np = self.np
        wd, ht, rgb = m.fbuf()
        a = np.frombuffer(rgb, dtype=np.uint8).reshape(ht, wd, 3).astype(np.int32)
        if self.card == "vga":
            a = a[::ht // 200, ::wd // 320]
            return ((a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2])[76:124, 88:216]
        if self.card == "cga":
            a = a[:, ::2] if wd == 640 else a
            s = a.sum(-1)
            out = np.where(a[..., 0] > a[..., 2], 2, 1)
            out = np.where((a[..., 0] > 160) & (a[..., 1] > 160) & (a[..., 2] > 160), 3, out)
            return np.where(s < 96, 0, out).astype(np.uint8)[76:124, 88:216]
        bits = (a.sum(-1) > 384).astype(np.uint8)
        if self.off is None:                    # where the emulator's frame puts
            ys, xs = np.nonzero(bits)           # the card's first pixel: found from
            self.off = (int(ys.min()) + 2, int(xs.min()) + 8)   # the bezel, once
            print("     (the Hercules frame is %dx%d; the display's first pixel is at %d, %d of it)"
                  % (wd, ht, self.off[1], self.off[0]))
        y, x = self.off
        return bits[y:y + 72, x:x + 256]

    def wrong(self, obs, canvas, mode):
        """Pixels that are not what the host says the canvas looks like."""
        np = self.np
        exp = np.array(D.render(self.card, canvas, mode), dtype=np.int32)
        if self.card != "vga":
            return int((obs != exp).sum())
        bad, seen = 0, {}
        for i in np.unique(exp):                # each index one colour, and its own
            v = obs[exp == i]
            vals, n = np.unique(v, return_counts=True)
            bad += int(v.size - n.max())
            seen[int(i)] = int(vals[n.argmax()])
        if len(set(seen.values())) != len(seen):
            bad += 1000000                      # two shades came out one colour
        return bad


def cmd_check(cards, sym, clips):
    cl = clips["auto"]
    for card in cards:
        print("==== %s: finished frames against the host's rendering ====" % card)
        glass = Glass(card)
        with boot(card) as ui:
            g = Probe(ui, card, sym)
            m = g.m
            g.poke("f3_extra", 1, word=True)
            for mode, via, label in configs(card):
                g.mode(mode, via)
                total = badf = badpx = badcv = 0
                for cid, (meta, frames, stats) in enumerate(cl):
                    g.poke("f3_cmd", ord("1") + cid)
                    n = meta["frames"]
                    k = 0
                    while True:
                        g.stop("..@f3_chk", 60)
                        if g.byte("fd_play") != 1:
                            break
                        left = g.word("fd_left")
                        k = n - left - 1
                        cv = g.layer(1)
                        if cv != frames[k]:
                            badcv += 1
                        w = glass.wrong(glass.observed(m), frames[k], mode)
                        total += 1
                        if w:
                            badf += 1
                            badpx += w
                            if badf <= 2:
                                M.write_png_rgb(str(OUT / ("ffp3-%s-wrong%d.png" % (card, badf))), *m.fbuf())
                                print("     wrong: %s frame %d, %d pixels" % (meta["name"], k, w))
                    assert k == n - 1, (meta["name"], k, n)
                    g.free()
                    m.advance(frames=20)       # the text layer comes back
                    m.run()
                    w = glass.wrong(glass.observed(m), g.layer(0), mode)
                    if w:
                        badf += 1
                        badpx += w
                        print("     wrong after %s: the text layer, %d pixels" % (meta["name"], w))
                    total += 1
                print("  %-36s %4d frames of %d clips: %d wrong frames, %d wrong pixels, "
                      "%d canvases not the host's" % (label, total, len(cl), badf, badpx, badcv))
            flags(g, glass, cl)
            # the text demo: the guest's text layer against the host's drawing of it
            g.mode(0, 0 if card == "cga" else None)
            g.cmd("t")
            m.advance(frames=40)
            g.poke("f3_score", 0)               # (the score stands still to be read)
            m.advance(frames=8)
            m.run()
            g.stop("..@f3_t0")
            digits = m.read(g.at("f3_digits"), 10).decode()
            shown = m.read(g.base + g.sym["f3_shadow"], 10).decode()
            dots = [[0] * 64 for _ in range(24)]
            D.text_onto(dots, "FLOPPY P6!", 0, 9, 3)
            D.text_onto(dots, "BALL 1 X2", 0, 17, 2)
            for x in range(2, 62):
                dots[16][x] = 3 if x < 25 else 1
            D.text_onto(dots, shown, 0, 1, 3)
            dots[0] = [x & 3 for x in range(64)]        # fd_setrow's row
            want = D.pack(sum(dots, []))
            got = g.layer(0)
            diff = sum(1 for a, b in zip(want, got) if a != b)
            w = glass.wrong(glass.observed(m), got, 0)
            print("  the text demo (score %s, drawn %s): %d canvas bytes not the host's, "
                  "%d wrong pixels" % (digits, shown, diff, w))
            g.free()
            g.leave()


def flags(g, glass, cl):
    """The paths the clips' plain run does not take: a clip HELD on its last
    frame, a clip LOOPED past its end, and rows written a line at a time by
    fd_xline instead of the card's row writer."""
    m, card = g.m, g.card
    cid = [i for i, c in enumerate(cl) if c[0]["name"] == "launch"][0]
    meta, frames, stats = cl[cid]
    n = meta["frames"]
    for mode, via, label in configs(card):
        if via == 0:
            continue
        g.mode(mode, via)
        bad = 0
        if via == 1:
            g.poke("f3_xl", 1)
        g.poke("f3_pflags", 1)                  # FDP_HOLD
        g.poke("f3_cmd", ord("1") + cid)
        for _ in range(n):
            g.stop("..@f3_chk", 60)
            k = n - g.word("fd_left") - 1
            bad += glass.wrong(glass.observed(m), frames[k], mode) + (g.layer(1) != frames[k])
        g.free()
        m.advance(frames=30)
        held = g.byte("fd_play") == 2 and not glass.wrong(glass.observed(m), frames[n - 1], mode)
        m.run()
        g.poke("f3_pflags", 2)                  # FDP_LOOP
        g.poke("f3_cmd", ord("1") + cid)
        seen = []
        for _ in range(n + 6):
            g.stop("..@f3_chk", 60)
            k = n - g.word("fd_left") - 1
            seen.append(k)
            bad += glass.wrong(glass.observed(m), frames[k], mode) + (g.layer(1) != frames[k])
        looped = seen == [i % n for i in range(n + 6)]
        g.free()
        g.poke("f3_pflags", 0)
        g.poke("f3_xl", 0)
        g.cmd("s")
        m.advance(frames=20)
        back = g.byte("fd_play") == 0 and not glass.wrong(glass.observed(m), g.layer(0), mode)
        m.run()
        print("  %-36s held on its last frame: %s; looped past its end: %s; stopped back to the text: "
              "%s; %d wrong (%s)" % (label, held, looped, back, bad,
                                     "rows by fd_xline" if via == 1 else "rows by the card's writer"))


def cmd_codec(sym, clips):
    """Decode clocks by codec, on the CGA 5150 (the decode is RAM to RAM,
    so the card does not matter)."""
    card = "cga"
    res = {}
    with boot(card) as ui:
        g = None
        for codec in ("auto", "lists", "raw"):
            if g is None:
                g = Probe(ui, card, sym, codec)
            else:
                g.leave()
                g.enter(codec)
            g.mode(1, 0)
            for cid, (meta, frames, stats) in enumerate(clips[codec]):
                fr = play(g, cid)
                dec = [f for f in fr if f["dec"] or f["end"]]
                n = meta["frames"]
                assert len(dec) == n + 1 and dec[n]["end"]
                res[(codec, meta["name"])] = ([f["tick"] for f in dec[1:n]], stats)
        g.leave()
    print("decode, clocks a frame after the first (mean / 95th / worst), and the stream's bytes:")
    for meta, _, _ in clips["auto"]:
        line = "  %-8s" % meta["name"]
        for codec in ("lists", "raw", "auto"):
            t, st = res[(codec, meta["name"])]
            line += "  %s %s %5d B" % (codec, mpw(t), sum(s["bytes"] for s in st))
        print(line)
    for codec in ("lists", "raw", "auto"):
        allt = sum((res[(codec, m["name"])][0] for m, _, _ in clips["auto"]), [])
        by = sum(sum(s["bytes"] for s in res[(codec, m["name"])][1]) for m, _, _ in clips["auto"])
        print("  ALL %-6s %s   %d bytes" % (codec, mpw(allt), by))
    # what the cost model should say: dump (kind, clocks) for a fit
    rows = []
    for codec in ("lists", "raw"):
        for meta, _, _ in clips[codec]:
            t, st = res[(codec, meta["name"])]
            for c, s in zip(t, st[1:]):
                rows.append(dict(codec=codec, clip=meta["name"], clk=c, rows=s["rows"], span=s["span"],
                                 changed=s["changed"], model=s["clk"], bytes=s["bytes"]))
    (OUT / "ffp3-codec.json").write_text(json.dumps(rows))
    for codec in ("lists", "raw"):
        r = [x for x in rows if x["codec"] == codec and x["rows"]]
        miss = [x["clk"] - x["model"] for x in r]
        print("  the cost model against the guest, %s: mean miss %+.0f, worst %+d / %+d"
              % (codec, sum(miss) / len(miss), min(miss), max(miss)))


def cmd_variants():
    """The decoder built other ways: its bytes, and its clocks on the CGA 5150."""
    for variant, codec in (("", "lists"), ("u4", "lists"), ("u8", "lists"), ("nl", "raw")):
        sym, clips = build(variant)
        size = sym["fd_end"] - sym["fd_blob"]
        dec = (sym["fd_write"] - sym["fd_nmap"]) if "fd_nmap" in sym else 0
        allt = []
        with boot("cga") as ui:
            g = Probe(ui, "cga", sym, codec)
            g.mode(1, 0)
            for cid, (meta, frames, stats) in enumerate(clips[codec]):
                fr = play(g, cid)
                dec_f = [f for f in fr if f["dec"] or f["end"]]
                allt += [f["tick"] for f in dec_f[1:meta["frames"]]]
            g.leave()
        print("  %-22s module %d bytes, the lists' decoder %4d; decode of every frame, %s blob: %s"
              % ({"": "round of 1 (as built)", "u4": "round of 4", "u8": "round of 8 (vd_native's)",
                  "nl": "no lists (FD_NOLISTS)"}[variant], size, dec, codec, mpw(allt)))
    build()


def cmd_budget(card, budgets, sym, clips):
    """Each clip under a budget: fd_write gets `b` (canvas bytes, a row 8
    more) in a game frame that decoded nothing, and NOTHING in one that
    decoded."""
    cl = clips["auto"]
    print("==== %s: the worst game frame under a budget (canvas bytes + 8 a row, a game frame; "
          "nothing written in a frame that decodes) ====" % card)
    with boot(card) as ui:
        g = Probe(ui, card, sym)
        for mode, via, label in configs(card):
            g.mode(mode, via)
            for b in budgets:
                wdec, wwr, lag = 0, 0, []
                for cid, (meta, frames, stats) in enumerate(cl):
                    fr = play(g, cid, budget=b, bdec=0)
                    wdec = max([wdec] + [f["all"] for f in fr if f["dec"]])
                    wwr = max([wwr] + [f["all"] for f in fr if not f["dec"]])
                    n, tot, whole = g.word("f3_lagn"), g.word("f3_lagsum"), g.word("f3_lag0")
                    lag.append("%s %d%% %.0f/%d" % (meta["name"][:5], 100 * whole // max(n, 1),
                                                    tot / float(max(n, 1)), g.byte("f3_lagmax")))
                print("  %-32s %3d: worst writing frame %6d, worst decoding frame %6d" % (label, b, wwr, wdec))
                print("        frames whole on the glass before the next, rows waiting mean/worst: %s"
                      % "  ".join(lag))
        g.leave()


def cmd_shots(cards, sym, clips):
    for card in cards:
        with boot(card) as ui:
            g = Probe(ui, card, sym)
            m = g.m
            for mode, via, label in configs(card):
                if via:
                    continue
                g.mode(mode, via)
                g.poke("f3_cmd", ord("1") + 6)      # wormhole
                m.advance(frames=70)
                M.write_png_rgb(str(OUT / ("ffp3-%s-m%d-clip.png" % (card, mode))), *m.fbuf())
                m.run()
                g.cmd("t")
                m.advance(frames=30)
                M.write_png_rgb(str(OUT / ("ffp3-%s-m%d-text.png" % (card, mode))), *m.fbuf())
                m.run()
                g.cmd("s")
            g.leave()
        print("shots: build/ffp/ffp3-%s-m*-{clip,text}.png" % card)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "time"
    rest = sys.argv[2:]
    sym, clips = build()
    if what == "time":
        cmd_time(rest or ["cga", "herc", "vga"], sym, clips)
    elif what == "check":
        cmd_check(rest or ["cga", "herc", "vga"], sym, clips)
    elif what == "codec":
        cmd_codec(sym, clips)
    elif what == "budget":
        cmd_budget(rest[0], [int(v) for v in rest[1:]], sym, clips)
    elif what == "shots":
        cmd_shots(rest or ["cga", "herc", "vga"], sym, clips)
    elif what == "variants":
        cmd_variants()
    elif what == "build":
        print("built: %d clips, blob %d bytes" % (len(clips["auto"]), (OUT / "FFCLIPS.BIN").stat().st_size))
    else:
        raise SystemExit(__doc__)
