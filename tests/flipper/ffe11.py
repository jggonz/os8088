#!/usr/bin/env python3
"""Floppy Flipper: THE HELP PAGES held to their reference (FLIPPER-SPEC 66;
the pages and their bytes are docs/plans/floppy-flipper/sim/HELP.md).

    python3 tests/flipper/ffe11.py [vga|cga|herc ...] [--look]

The SHIPPED engine (build/flipper360.img), about a minute a card. Help is
opened three times:

  from attract     as the game opens in it: H. Every page forward, a
                   different key a turn, round to the first, and one back.
                   Shut with H
  a break lost     the kernel's map made to hold H, then M, down while they are
                   up (it is advice, SPEC.md 9.7): the next press must still
                   open, turn and shut
  a ball in play   plunged, and stopped in flight: H. It opens at the page it
                   was shut on; back four pages. P is held as Esc - held too,
                   for a second - shuts it: the game must neither leave nor
                   pause
  the same, paused by P first and with Lights Out running: help opens on it,
                   lifts the mood, puts it back, and the pause stands

and before those it is refused: with another floppy in the drive (once help
has been read the kernel has its sectors and needs no disk), and on the VGA
with no memory for its claim. It must not open, and the display says why.
Last, a table with no pages: H is nothing. All of it held to:

  a page     THE GLASS AND THE CARD'S MEMORY are what sim/ffhelp.py's own
             render() draws from the chunk read back out of the table FILE,
             on the table as the card holds it - and that table is the plate
             with every sprite as the engine last asked, but the page's lamps
             lit and the others dark (the displays' dots are not judged)
  the game   the engine's segment is byte for byte what it was before H but
             for the keys' map (which the spine writes): the model, the
             camera, the clip, the message, attract, every clock. The VGA:
             all 262,144 bytes of video memory, and the module's. The ring
             cards: the picture, and the glass is the view again
  after      the game goes on: images of play against ffe1's picture, the
             model's steps counted
  memory     the heap has what it had

Run by hand; it boots MartyPC. Not a suite row. Exit status 1 when anything
is wrong.
"""
import argparse
import base64
import json
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for d in ("tools", "tests/flipper", "docs/plans/floppy-flipper/sim"):
    sys.path.insert(0, str(ROOT / d))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import os88lz              # noqa: E402
import ffe1                # noqa: E402
import ffe10               # noqa: E402
import ffhelp              # noqa: E402
import numpy as np         # noqa: E402

T = ffe1.T
A = T.A
HZ = M.GUEST_HZ
NLAMP = A["FFJ_NLAMP"]
HWAIT = "..@ff_t_hwait"
HP_VRAM = (65536 // 80 - 200) * 80      # ffhelp.inc HP_PAGE: the page's first address, the memory's last 200 lines
MC_OWNER = 4               # kernel/memory.inc


def chunk(img):
    """FFC_HELP out of the table file as it is built."""
    f = (ffe1.B / "EVENTHZN.FFT").read_bytes()
    n, = struct.unpack_from("<H", f, A["FFT_NCHUNK"])
    for i in range(n):
        cid, card, flags, seq, off, plen, ulen, a, b = struct.unpack_from("<BBBBIHHHH", f, A["FFT_DIR"] + A["FFD_SIZE"] * i)
        if cid == A["FFC_HELP"]:
            z = f[off:off + plen]
            return os88lz.decompress(z, os88lz.LZ4, ulen) if flags & A["FFDF_LZ4"] else z
    raise SystemExit("the table file has no help pages")


class Help:
    def __init__(self, g):
        self.g, self.m, self.card = g, g.m, g.card
        self.raw = bytes(chunk(None))
        want = base64.b64decode(json.loads((T.PLAN / "sim/help.json").read_text())["chunk"])
        assert self.raw == want, "the file's chunk is not sim/help.json's"
        self.d = ffhelp.decode(self.raw)
        self.pic = ffe1.Picture(self.card)
        self.spr = T.sprites(self.card)
        self.tl = {"vga": 600, "cga": 600, "herc": 936}[self.card]
        self.bad = []
        self.room = A["FFCV_FINE" + {"vga": "V", "cga": "C", "herc": "H"}[self.card]]
        self.times = []

    def fail(self, s):
        self.bad.append(s)
        print("     WRONG  " + s)

    # --- what the card holds --------------------------------------------------
    def vram(self):
        return self.m.planes(0, 65536)

    def table(self):
        """The table as the card holds it now: palette indices, 0..3, 0..1."""
        if self.card == "vga":
            p = np.array([np.frombuffer(b[:48000], np.uint8) for b in self.m.planes(0, 48000)])
            return p.T.reshape(600, 320)
        sp = self.g.word(self.g.vat("ffv_split"))
        a = self.g.word(self.g.vat("ffv_img0")) << 4
        n0 = min(sp, self.tl)
        b = self.m.read(a, n0 * 80)
        if n0 < self.tl:
            b += self.m.read(self.g.word(self.g.vat("ffv_img1")) << 4, (self.tl - n0) * 80)
        return self.unpack(np.frombuffer(b, np.uint8).reshape(self.tl, 80))

    def unpack(self, b):
        bits = np.unpackbits(b, axis=1)
        return bits[:, ::2] * 2 + bits[:, 1::2] if self.card == "cga" else bits

    def expected(self, pose, lit=None):
        """The table with every sprite in `pose`, its lamps as `lit` says."""
        pose = list(pose)
        if lit is not None:
            for i, f in enumerate(self.spr):
                if f["drv"][0] == "LAMP":
                    pose[i] = int(f["drv"][1] in lit)
        p = self.pic
        keep, p.d = p.d, dict(p.d, view=self.tl)
        out = p.expect(dict(cam=0, pose=pose, hide=1))
        p.d = keep
        return out

    def undots(self, a):
        """The displays' dots, out of a picture of the whole table."""
        n, px = (72, 8) if self.card == "herc" else (48, 4)
        for bx, by in self.pic.d["disp"]:
            a[by:by + n, bx * px:(bx + 32) * px] = 0
        return a

    def screen(self):
        """What a page is drawn in, out of the card's memory."""
        if self.card == "vga":
            p = np.array([np.frombuffer(b, np.uint8) for b in self.m.planes(HP_VRAM, 16000)])
            return p.T.reshape(200, 320)
        rl, rb, left, n = (2, 80, 0, 192) if self.card == "cga" else (4, 90, 5, 312)
        v = self.m.read(0xB8000 if self.card == "cga" else 0xB0000, rl * 8192)
        rows = [v[(y % rl) * 8192 + y // rl * rb + left:][:80] for y in range(n)]
        return self.unpack(np.array([np.frombuffer(r, np.uint8) for r in rows]))

    def render(self, k, table, font):
        """sim/ffhelp.py's page k, as this card's own pixel values."""
        d = self.d
        if self.card == "vga":
            # (render() gives colours: the table's indices are passed through it
            # as colours no text has, and the four back to their entries)
            pic = np.zeros(table.shape + (3,), np.uint8)
            pic[..., 0], pic[..., 1], pic[..., 2] = table, 1, 77
            r = ffhelp.render("vga", dict(d, colours=[(i, i, i) for i in range(4)]), k, pic, font)
            return np.where(r[..., 2] == 77, r[..., 0], 240 + (r[..., 0] >> 2))
        r = ffhelp.render(self.card, d, k, table, font)
        if self.card == "herc":
            return (r[..., 0] > 128).astype(np.uint8)
        import ehart
        out = np.full(r.shape[:2], 255, np.uint8)
        for i, c in enumerate(np.array(ehart.CGA_PALS["2h"], np.uint8)):
            out[(r == c).all(-1)] = i
        return out

    # --- a page ----------------------------------------------------------------
    def font(self):
        g = self.g
        end = g.word(g.vbase + A["FFM_HROOM"] + 2)    # (the room as the module says it: the VGA keeps the last of its map)
        b = self.m.read(g.vat("ffv_cov") + end - A["FFH_GLYB"], A["FFH_GLYB"])
        return {32 + i: list(b[8 * i:8 * i + 8]) for i in range(95)}

    def page(self, k, pose):
        """Page k is up and has stood two refreshes: the glass against it."""
        m, d = self.m, self.d
        got = m.read(self.g.at("ff_hpage"), 1)[0]
        if got != k:
            self.fail("page %d is up, not page %d" % (got + 1, k + 1))
            return
        table = self.table()
        lit = d["pages"][k]["lit"]
        a = self.undots(table.copy())
        b = self.undots(self.expected(pose, lit))
        if self.card == "vga":                  # (a prop owed to lines out of the view: shown
            po = m.read(self.g.vat("ffv_po"), A["FFJ_MAXSPR"])     # as those lines are, 66.3)
            for f, owed in zip(self.spr, po):
                if owed and "lamp" not in f:
                    a[f["y"]:f["y"] + f["h"], f["x"] * 4:(f["x"] + f["w"]) * 4] = 0
                    b[f["y"]:f["y"] + f["h"], f["x"] * 4:(f["x"] + f["w"]) * 4] = 0
        if (a != b).any():
            ys, xs = np.nonzero(a != b)
            self.fail("page %d: the table it is copied from is not the plate with its lamps: %d pixels, x %d-%d, "
                      "lines %d-%d" % (k + 1, len(xs), xs.min(), xs.max(), ys.min(), ys.max()))
        want = self.render(k, table, self.font())
        scr = self.screen()
        n = int((scr != want).sum())
        obs = self.pic.observed(m)
        if self.card == "vga":
            q = 0
            for i in np.unique(want):
                if 184 <= i < 240:
                    continue                    # (a cycling colour turns under the beam)
                v, c = np.unique(obs[:200][want == i], return_counts=True)
                q += int(c.sum() - c.max())
                rgb = int(v[c.argmax()])
                if i >= 240:
                    w = d["colours"][i - 240]
                    if any(abs((rgb >> s & 255) - (x * 255 // 63)) > 6 for s, x in zip((16, 8, 0), w)):
                        self.fail("page %d: colour %d is %06x on the glass" % (k + 1, i, rgb))
                for f in self.spr:
                    if "lamp" in f and i in f["lamp"][:2] and f["drv"][0] == "LAMP":
                        s = f["lamp"][2][f["drv"][1] in lit][3 * (i == f["lamp"][1]):][:3]
                        if any(abs((rgb >> z & 255) - (x * 255 // 63)) > 6 for z, x in zip((16, 8, 0), s)):
                            self.fail("page %d: lamp %d's colour %d is %06x" % (k + 1, f["drv"][1], i, rgb))
        else:
            if self.card == "herc" and self.hyx is None:
                h, w = want.shape
                self.hyx = min(((y, x) for y in range(0, obs.shape[0] - h + 1)
                                for x in range(0, obs.shape[1] - w + 1, 8)),
                               key=lambda p: int((obs[p[0]:p[0] + h:8, p[1]:p[1] + w] != want[::8]).sum()))
            y, x = self.hyx or (0, 0)
            q = int((obs[y:y + want.shape[0], x:x + want.shape[1]] != want).sum())
        M.write_png_rgb(str(ffe1.OUT / ("help-%s-%02d.png" % (self.card, k + 1))), *m.fbuf())
        if n or q:
            ys, xs = np.nonzero(scr != want)
            self.fail("page %d: %d pixels of the card's memory and %d of the glass are not the reference's%s"
                      % (k + 1, n, q, " (x %d-%d, lines %d-%d)" % (xs.min(), xs.max(), ys.min(), ys.max()) if n else ""))

    hyx = None

    # --- keys ------------------------------------------------------------------
    def to(self, label, limit=120):
        m = self.m
        m.bp_exec(self.g.at(label))
        m.run()
        if m.wait_stop(limit) != "breakpoint":
            m.pause()
            r, w = m.regs(), lambda n: self.g.word(self.g.at(n))
            M.write_png_rgb(str(ffe1.OUT / ("help-%s-stuck.png" % self.card)), *m.fbuf())
            raise SystemExit("never reached %s: at %04x:%04x (the game is at %04x), frame %d, page %d, keys %04x, mask %s, map %s"
                             % (label, r["cs"], r["ip"], self.g.base >> 4, self.g.word(self.g.eat("ffe_frames")),
                                w("ff_hpage") & 255, w("ff_hk"), m.read(self.g.at("ff_hmask"), 16).hex(),
                                m.read(self.g.at("ff_kmap"), 16).hex()))
        return m.status()["cycles"]

    def release(self, key):
        """A key let go under help, waited for in help's own word. (On the
        VGA a break was now and then not seen: FLIPPER-SPEC 66.1.)"""
        m = self.m
        for n in range(4):
            m.key(key, down=False, up=True)
            m.advance(frames=4)
            for _ in range(10):
                if not self.g.word(self.g.at("ff_hk")):
                    return
                m.advance(frames=1)
            print("     (help did not see %s come up: let go again)" % key)
        raise SystemExit("%s does not come up: help has %04x" % (key, self.g.word(self.g.at("ff_hk"))))

    def lost(self, scan, bit):
        """A LOST BREAK, made: the kernel's map has the key down when it is
        not, and the game has seen it so (`bit`: its place in ff_hkeys)."""
        m = self.m
        m.bp_exec(self.g.at(HWAIT), self.g.at("..@ff_t_frame"))
        m.run()                                 # (between two looks at the keys)
        assert m.wait_stop(20) == "breakpoint"
        m.bp_exec()
        a = m.sym("kbd_dnmap") + (scan >> 3)
        m.write(a, bytes([m.read(a, 1)[0] | 1 << (scan & 7)]))
        for w, v in (("ff_hk", 1 << bit), ("ff_hprev", 1 << (scan & 7) if scan == 0x23 else 0)):
            b = m.read(self.g.at(w), 2)
            m.write(self.g.at(w), bytes([b[0] | v & 255, b[1] | v >> 8]))
        m.advance(frames=70)

    def turn(self, key):
        """A key's press and release; -> guest seconds from it to the page's
        last pixel (the wait behind the draw)."""
        m, g = self.m, self.g
        m.pause()
        t0 = m.status()["cycles"]
        m.bp_exec(g.vat("..@ffv_t_help0"))
        m.key(key, down=True, up=False)
        m.run()
        ok = m.wait_stop(20)
        assert ok == "breakpoint", "%s turned no page" % key
        t1 = self.to(HWAIT)
        self.times.append((t1 - t0) / HZ)
        m.bp_exec()
        self.release(key)

    def before(self):
        """The game stopped between two frames: what must be the same after."""
        g, m = self.g, self.m
        s = dict(eng=m.read(g.ebase, 65536 if g.e["ffe_end"] > 65535 else g.e["ffe_end"]),
                 mod=m.read(g.vbase, g.v["ffv_end"]), heap=self.heap(), st=g.state(),
                 steps=g.word(g.eat("ffs_t")))
        if self.card == "vga":
            s["vram"] = self.vram()
        else:
            s["table"] = self.table()
            s["stale"] = m.read(g.vat("ffv_stale"), 1)[0]
        return s

    def heap(self):
        """The game's own claims, off the kernel's table (its caches, which
        come and go with a read, are not the game's)."""
        t = self.m.read(self.m.sym("mem_tab"), 32 * 10)
        own = struct.pack("<H", self.g.base >> 4)
        got = sorted(t[i:i + 10] for i in range(0, 320, 10)
                     if t[i:i + 2] != b"\0\0" and t[i + MC_OWNER:i + MC_OWNER + 2] == own)
        assert len(got) >= 5, "the game's claims were not found"
        return got

    def wrongs(self, obs, st):
        """The glass against a state: a mask of the view, the displays out."""
        e = self.pic.expect(st)
        o, e = self.pic.undisplay(obs.copy(), e, self.pic.top(st))
        y, x = self.hyx or (0, 0)
        o = o[y:y + e.shape[0], x:x + e.shape[1]]
        if self.card != "vga":
            return o != e
        bad = np.zeros(e.shape, bool)
        for i in np.unique(e[(e < 184) | (e >= 240)]):
            m = e == i
            v, n = np.unique(o[m], return_counts=True)
            bad |= m & (o != v[n.argmax()])
        return bad

    def played(self, n):
        """n images of play, each finished frame against the state it was
        presented from or the one before. A prop the wheel is moving may be
        on the glass a refresh early (FLIPPER-SPEC 19, 44): the boxes of those
        whose pose changes are not judged in that image. -> images, wrong."""
        g, m = self.g, self.m
        px = 8 if self.card == "herc" else 4
        self.pic.yoff = self.hyx
        m.bp_exec(g.eat("..@ffe_t_end"))
        hist, seen, bad = [], 0, 0
        for _ in range(n):
            m.run()
            assert m.wait_stop(60) == "breakpoint"
            obs, now = self.pic.observed(m), g.state()
            if len(hist) == 2:
                w = min((self.wrongs(obs, st) for st in hist), key=lambda b: b.sum())
                for i, f in enumerate(self.spr):
                    if "lamp" not in f and len({st["pose"][i] for st in hist + [now]}) > 1:
                        for st in hist:
                            t = max(0, f["y"] - self.pic.top(st))
                            w[t:max(0, f["y"] + f["h"] - self.pic.top(st)), f["x"] * px:(f["x"] + f["w"]) * px] = 0
                seen += 1
                if w.any():
                    bad += 1
                    if bad <= 2:
                        ys, xs = np.nonzero(w)
                        print("     wrong image: %d pixels, x %d-%d, lines %d-%d of the view, frame %d, view %d, ball %d, %d"
                              % (len(xs), xs.min(), xs.max(), ys.min(), ys.max(), now["frames"], now["cam"], now["bx"], now["by"]))
                        M.write_png_rgb(str(ffe1.OUT / ("help-%s-wrong%d.png" % (self.card, bad))), *m.fbuf())
            hist = (hist + [now])[-2:]
        m.bp_exec()
        return seen, bad

    def same(self, s, what):
        """The first frame's top after help shut: against before()."""
        g, m = self.g, self.m
        if self.heap() != s["heap"]:
            self.fail("%s: the heap's claims are not what they were" % what)
        e = m.read(g.ebase, len(s["eng"]))
        k = g.e["ffe_kmap"]
        diff = [i for i in range(len(e)) if e[i] != s["eng"][i] and not k <= i < k + 16]
        if diff:
            names = sorted((v, n) for n, v in g.e.items() if "." not in n)
            at = [max((v, n) for v, n in names if v <= i)[1] for i in diff[:8]]
            self.fail("%s: %d bytes of the engine are not what they were: %s" % (what, len(diff), ", ".join(sorted(set(at)))))
        v = m.read(g.vbase, len(s["mod"]))
        cov = g.v["ffv_cov"]
        if v[cov:] != s["mod"][cov:]:
            d = [i for i in range(cov, len(v)) if v[i] != s["mod"][i]]
            self.fail("%s: the cover's map is not what it was: %d bytes, from its byte %d to %d" % (what, len(d), d[0] - cov, d[-1] - cov))
        if self.card == "vga":
            now = self.vram()
            n = [sum(a != b for a, b in zip(x, y)) for x, y in zip(s["vram"], now)]
            if any(n):
                f = min(i for x, y in zip(s["vram"], now) for i in range(65536) if x[i] != y[i])
                self.fail("%s: %s bytes of the video memory's planes are not what they were (first: line %d)"
                          % (what, n, f // 80))
            for a in ("ffv_pose", "ffv_o", "ffv_sold", "ffv_line", "ffv_old", "ffv_po", "ffv_mood", "ffv_ounder"):
                i = g.v[a]
                w = {"ffv_pose": A["FFJ_MAXSPR"], "ffv_po": A["FFJ_MAXSPR"], "ffv_o": 8}.get(a, 1)
                if v[i:i + w] != s["mod"][i:i + w]:
                    self.fail("%s: the module's %s is not what it was" % (what, a))
            if v[g.v["ffv_lln"]]:
                self.fail("%s: a lamp's colours are still owed" % what)
        else:
            t = self.table()
            want = self.undots(self.expected(s["st"]["pose"]))
            if (self.undots(t.copy()) != want).any():
                ys, xs = np.nonzero(self.undots(t.copy()) != want)
                self.fail("%s: the picture is not the table as the engine has it: %d pixels, x %d-%d, lines %d-%d"
                          % (what, len(xs), xs.min(), xs.max(), ys.min(), ys.max()))
            if not s["stale"] and (t != s["table"]).any():
                self.fail("%s: %d pixels of the picture are not what they were" % (what, int((t != s["table"]).sum())))
        return e

    def open(self, name):
        """H, from a frame's top. -> what was there."""
        g, m = self.g, self.m
        self.to("..@ff_t_frame")
        s = self.before()
        m.bp_exec()
        t0 = m.status()["cycles"]
        m.key("KeyH", down=True, up=False)
        # the frame H is seen in is the one before(): the engine has not run since
        while True:
            m.bp_exec(g.at("ff_help"), g.at("..@ff_t_frame"))
            m.run()
            assert m.wait_stop(60) == "breakpoint", "neither help nor a frame"
            st = m.status()
            if ((st["cs"] << 4) + st["ip"]) & 0xFFFFF == g.at("ff_help"):
                break
            s = self.before()
        t2 = self.to(HWAIT)
        print("     %s: H to the first page up %.2f s" % (name, (t2 - t0) / HZ))
        m.bp_exec()
        self.release("KeyH")
        return s


def run(card, look):
    g = None
    with os88ui.boot(str(ffe1.B / "os8088-360.img"), apps=str(ffe1.B / "flipper360.img"),
                     machine=ffe1.MACHINE[card]) as ui:
        print("%s:" % card)
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        g = ffe10.launch(ui, card)
        m = g.m
        h = Help(g)
        n = len(h.d["pages"])
        m.bp_exec()
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_FINE"]]))
        m.advance(frames=150)

        if not look:
            # --- refused ---------------------------------------------------------
            def refused(which, what):
                h.to("..@ff_t_frame")
                m.bp_exec()
                m.key("KeyH")
                s0 = None
                for _ in range(100):
                    m.advance(frames=5)
                    if m.read(g.eat("ffe_dsig") + 1, 1)[0] == 5:
                        s0 = m.read(g.eat("ffe_dsig"), 1)[0]
                        break
                f0 = g.word(g.eat("ffe_frames"))
                m.advance(frames=30)
                if s0 != which:
                    h.fail("%s: the display does not say so (%s)" % (what, s0))
                if g.word(g.eat("ffe_frames")) <= f0:
                    h.fail("%s: the game stands" % what)
                M.write_png_rgb(str(ffe1.OUT / ("help-%s-%s.png" % (card, what.split()[1]))), *m.fbuf())
                m.advance(frames=250)
                if m.read(g.eat("ffe_note"), 2) != b"\0\0":
                    h.fail("%s: the line stays" % what)
                print("     %s: refused, the display says so, the game goes on" % what)

            cov = m.read(g.vat("ffv_cov"), h.room)
            if card == "vga":
                code = m.read(g.at("ff_help"), 200)
                i = code.index(b"\xB8" + struct.pack("<H", (A["FFH_VGAB"] + 15) // 16))
                m.write(g.at("ff_help") + i + 1, struct.pack("<H", 0xF000))
                refused(A["FFEN_MEM"], "no memory")
                m.write(g.at("ff_help") + i + 1, struct.pack("<H", (A["FFH_VGAB"] + 15) // 16))
            heap = h.heap()                     # (the claim refused has emptied the kernel's caches)
            blank, game = ffe1.OUT / "blank.img", ffe1.OUT / "game.img"
            shutil.copy(ffe1.B / "flipper360.img", game)
            shutil.copy(ffe1.B / "media360.img", blank)
            m.mount(1, str(blank))
            m.advance(frames=200)
            refused(A["FFEN_DISK"], "no disk")
            if m.read(g.vat("ffv_cov"), h.room) != cov:
                h.fail("a refusal left the cover's map changed")
            if h.heap() != heap:
                h.fail("a refusal left the heap's claims changed")
            m.mount(1, str(game))
            m.advance(frames=200)

        # --- from attract ----------------------------------------------------
        s = h.open("attract, its image %d" % g.word(g.eat("ffa_at")))
        if not m.read(g.eat("ffe_attr"), 1)[0]:
            h.fail("the game is not in attract")
        h.page(0, s["st"]["pose"])
        if look:
            for k in range(1, n):
                h.turn("ArrowRight")
                h.page(k, s["st"]["pose"])
            return not h.bad
        keys = ["ArrowRight", "ShiftRight", "Slash", "KeyM"]
        for i in range(1, n + 1):
            h.turn(keys[i % 4])
            h.page(i % n, s["st"]["pose"])
        h.turn("ArrowLeft")
        h.page(n - 1, s["st"]["pose"])
        m.pause()
        m.key("KeyH", down=True, up=False)
        t0 = m.status()["cycles"]
        t1 = h.to("..@ff_t_frame")
        print("     shut with H: %.2f s to the game's next frame" % ((t1 - t0) / HZ))
        h.same(s, "attract")
        a0 = g.word(g.eat("ffa_at"))
        m.bp_exec()
        m.advance(frames=20)
        m.key("KeyH", down=False, up=True)
        m.advance(frames=20)
        if g.word(g.eat("ffa_at")) <= a0:
            h.fail("attract does not go on")

        # --- a break lost: the map has a key down that is up. Its next press
        # must still open help, turn a page and shut it
        for key, scan, bit, want in (("KeyH", 0x23, 7, "open"), ("KeyM", 0x32, 6, "turn"), ("KeyH", 0x23, 7, "shut")):
            h.lost(scan, bit)
            k0 = m.read(g.at("ff_hpage"), 1)[0]
            m.key(key)
            m.advance(frames=110)
            f1, k1 = g.word(g.eat("ffe_frames")), m.read(g.at("ff_hpage"), 1)[0]
            m.advance(frames=10)
            still = g.word(g.eat("ffe_frames")) == f1
            if (want == "turn" and k1 != (k0 + 1) % n) or still != (want != "shut"):
                h.fail("%s with its last break lost: help did not %s" % (key, want))

        # --- the view moving in half-steps, one owed to the glass (FLIPPER-SPEC
        # 67): it must land neither on the page nor in the game after it
        def half(want, what):
            for _ in range(6):
                if want & 2:                    # (a ball plunged: the view follows it)
                    m.bp_exec()
                    m.run()
                    for _ in range(100):
                        if g.word(g.eat("ffs_state")) == A["FFST_PLAY"]:
                            break
                        m.advance(frames=5)
                    m.key("Space", down=True, up=False)
                    m.advance(frames=70)
                    m.key("Space", down=False, up=True)
                m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] | A["FFS_FINE"]]))
                for _ in range(400):
                    h.to("..@ff_t_frame")
                    if m.read(g.eat("ffe_hf"), 1)[0] & want == want:
                        break
                s = h.open("%s, a half-step owed" % what)
                owed = s["eng"][g.e["ffe_hf"]]
                k = m.read(g.at("ff_hpage"), 1)[0]
                h.page(k, s["st"]["pose"])
                m.key("KeyH", down=True, up=False)
                h.to("..@ff_t_frame")
                h.same(s, what)
                m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_FINE"]]))
                m.bp_exec()
                m.key("KeyH", down=False, up=True)
                for _ in range(3):
                    h.to("..@ff_t_frame")
                if owed & want == want:
                    break
            else:
                h.fail("%s: H never met a half-step owed (%d wanted, %d seen)" % (what, want, owed))
            seen, wrong = h.played(20)
            if wrong:
                h.fail("%s: %d of %d images after help are wrong" % (what, wrong, seen))
        if card != "vga":
            half(1, "attract")

        # --- a ball in play --------------------------------------------------
        m.run()
        m.key("Enter")
        for _ in range(400):
            m.advance(frames=10)
            if not m.read(g.eat("ffe_attr"), 1)[0] and g.word(g.eat("ffs_state")) == A["FFST_PLAY"]:
                break
        m.advance(frames=60)
        m.key("Space", down=True, up=False)
        m.advance(frames=70)
        m.key("Space", down=False, up=True)
        for _ in range(60):
            m.advance(frames=4)
            if struct.unpack("<h", m.read(g.eat("ffs_vy"), 2))[0] > 200 and g.word(g.eat("ffs_state")) == A["FFST_PLAY"]:
                break
        # --- paused, with Lights Out running (the mood: the VGA's 64 colours,
        # the CGA's intensity): help lifts it, puts it back and leaves P alone
        mood = [f["drv"][1] for f in h.spr if f["drv"][0] == "MOOD"]
        if mood:
            m.pause()
            m.write(g.eat("ffs_mode"), struct.pack("<H", mood[0]))
            m.write(g.eat("ffs_mode_t"), struct.pack("<H", 2000))
            m.advance(frames=8)
        m.key("KeyP")
        m.advance(frames=12)
        s = h.open("paused%s" % (", Lights Out" if mood else ""))
        if s["st"]["hide"]:
            h.fail("no ball was in play under the pause: the check proves nothing")
        k = m.read(g.at("ff_hpage"), 1)[0]
        h.page(k, s["st"]["pose"])
        m.key("KeyH", down=True, up=False)
        h.to("..@ff_t_frame")
        h.same(s, "paused")
        t0 = g.word(g.eat("ffs_t"))
        m.key("KeyH", down=False, up=True)
        for _ in range(4):                      # (the mood's colours, four windows)
            h.to("..@ff_t_frame")
        seen, wrong = h.played(20)
        if wrong:
            h.fail("%d of %d images of the pause after help are wrong" % (wrong, seen))
        if mood and card == "cga" and m.read(g.vat("ffv_moodq"), 1)[0]:
            h.fail("the mood is still owed")
        if g.word(g.eat("ffs_t")) != t0 or not m.read(g.at("fs_paus"), 1)[0]:
            h.fail("help ended the pause")
        M.write_png_rgb(str(ffe1.OUT / ("help-%s-paused.png" % card)), *m.fbuf())
        m.key("KeyP")
        m.advance(frames=8)
        s = h.open("a ball at %d, line %d, the view at %d" % (g.state()["bx"], g.state()["by"], g.state()["cam"]))
        if s["st"]["hide"]:
            h.fail("no ball was in play: the check proves nothing")
        h.page(0, s["st"]["pose"])              # (page 10, and the M above)
        for i, key in enumerate(("ShiftLeft", "KeyZ", "ArrowLeft", "KeyZ")):
            h.turn(key)
            h.page(n - 1 - i, s["st"]["pose"])
        m.key("KeyP", down=True, up=False)
        m.advance(frames=10)
        m.pause()
        m.key("Escape", down=True, up=False)
        h.to("..@ff_t_frame")
        h.same(s, "the game")
        t0, f0 = g.word(g.eat("ffs_t")), g.word(g.eat("ffe_frames"))
        seen, wrong = h.played(60)
        if wrong:
            h.fail("%d of %d images after help are wrong" % (wrong, seen))
        m.advance(frames=60)
        m.key("Escape", down=False, up=True)
        m.key("KeyP", down=False, up=True)
        m.advance(frames=30)
        t1, f1 = g.word(g.eat("ffs_t")), g.word(g.eat("ffe_frames"))
        if m.read(g.eat("ffe_set"), 1)[0] & A["FFS_STILL"]:
            h.fail("P, pressed under help, paused the game")
        if f1 <= f0 + 60 or t1 <= t0:
            h.fail("the game did not go on after Esc: frames %d to %d, steps %d to %d" % (f0, f1, t0, t1))
        print("     shut with Esc, held: %d images checked, %d wrong; %d frames and %d steps on" % (seen, wrong, f1 - f0, t1 - t0))

        if card != "vga":
            half(2, "a ball in play")

        # a table with no pages: H is nothing
        m.write(g.at("ff_hent") + A["FFD_ULEN"], b"\0\0")
        f0 = g.word(g.eat("ffe_frames"))
        m.run()
        m.key("KeyH")
        m.advance(frames=60)
        if g.word(g.eat("ffe_frames")) < f0 + 20 or m.read(g.eat("ffe_note"), 2) != b"\0\0":
            h.fail("H did something at a table with no pages")
        if h.times:
            print("     a page turned: %.2f to %.2f s, the key to its last pixel (%d turns, mean %.2f)"
                  % (min(h.times), max(h.times), len(h.times), sum(h.times) / len(h.times)))
        m.key("Escape")
        m.advance(frames=30)
    print("  %s: %s" % (card, "help holds to its reference" if not h.bad else "%d THINGS WRONG" % len(h.bad)))
    return not h.bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--look", action="store_true", help="the pages from attract alone, a picture each")
    a = ap.parse_args()
    ok = [run(c, a.look) for c in a.cards]
    sys.exit(0 if all(ok) else 1)
