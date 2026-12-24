#!/usr/bin/env python3
"""Floppy Flipper's pictures for its pull request: played, recorded and cut from THE GAME THAT SHIPS on MartyPC, a 4.77 MHz PC.

    python3 tests/flipper/ffmedia.py list                  # what there is
    python3 tests/flipper/ffmedia.py take eh-vga ...       # record a take (minutes each) into build/ffmedia/
    python3 tests/flipper/ffmedia.py make [NAME ...]       # cut the files of docs/pr-media/flipper/ out of the takes
    python3 tests/flipper/ffmedia.py all

Not a suite row: it checks nothing. It needs `make`, `make flipperdisk`, `make marty`, node, ffmpeg, Pillow and numpy.
FFMEDIA=dir: where the takes are, for build/ffmedia.

THE PLAYER reads the engine's own words out of the machine after each image's steps, puts them in the model
(docs/plans/floppy-flipper: ffsim.js, ksim.js, esim.js, which the engine matches step for step), tries some dozens
of ways to work the two flipper keys and the plunger over the next seven seconds, and presses the best one's keys on
the machine's KEYBOARD for the next image. Nothing is written into the guest: no state, no seed, no score.

THE CAMERA is the card's own finished picture (fbuf), into a lossless master at the card's refresh (CGA, Hercules) or
every second one (VGA, whose images are two refreshes long: the second, when the image is whole). The sound is MartyPC's own
capture of the AdLib and the speaker, cut at the byte each file had reached as the picture was taken, so the two are the
same instant of the machine. Pictures are made bigger by whole numbers of the game's pixels and by nothing else.
"""
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

os.environ["OS88_BOOTCACHE"] = "0"                # (a restored machine records no sound)
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import os88geom as geom    # noqa: E402
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402

B = ROOT / "build"
W = Path(os.environ.get("FFMEDIA") or B / "ffmedia")
OUT = ROOT / "docs" / "pr-media" / "flipper"
PLAN = ROOT / "docs" / "plans" / "floppy-flipper"
DISK = {"eh": "event360", "k640": "640k-360", "esc": "escap360", "all": "flip-720"}
CODE = {"eh": "ffeh", "k640": "ffk640", "esc": "ffesc"}
MACHINE = {"vga": "os8088_xt_vga_sb", "cga": "os8088_5150_sb_gla", "herc": "os8088_5150_herc_sb_gla"}
# (the disk of the three tables is 720KB, and wants a drive that reads it)
MACHINE7 = {"vga": ("os8088_xt_vga_sb_144", "os8088-720"), "cga": ("os8088_5150_cga_720b_gla", "os8088-360"),
            "herc": ("os8088_5150_herc_sb_720_gla", "os8088-720")}
RATE = {"vga": 140, "cga": 120, "herc": 100}      # steps a second: 4 an image, 2 refreshes an image
HZ = {"vga": 70, "cga": 60, "herc": 50}
KEYS = {1: "ShiftLeft", 2: "ShiftRight", 4: "Space"}
SIGNED = set("x y vx vy fw fd fside pcv pch bus_d orb_side last_orbit hitdrop v spin_v s".split())
OVER = 4                                          # ffs_state: the game is over

# The models' constants at a rate, for the player: in a process of its own (the plan's modules have names tools/ uses)
CONSTS = r"""
import json, sys
plan, t, out = sys.argv[1:4]
sys.path.insert(0, plan + "/sim")
import ffsim
if t == "eh":
    K = {r: ffsim.build_constants(r) for r in (140, 120, 100)}
elif t == "k640":
    sys.path.insert(0, plan + "/k640")
    import ktrace
    K = {r: ktrace.record(10, 8, r)[0].K for r in (140, 120, 100)}
else:
    sys.path.insert(0, plan + "/esc")
    import etrace
    K = {r: etrace.record(10, r, 1, 1)[0].K for r in (140, 120, 100)}
json.dump({"K": K, "TAB": ffsim.tables()}, open(out, "w"))
"""

PLAYER = r'''
/* The player of ffmedia.py: a receding-horizon search in the game's own model (the browser's port of it, which matches
 * the engine step for step). It works two flipper keys and the plunger, nothing else. */
"use strict";
const fs = require("fs");
const PLAN = process.argv[2];
const L = 1, R = 2, PL = 4;

function mkrng(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

function table(stem) {
  const t = JSON.parse(fs.readFileSync(stem + ".json", "utf8")), raw = fs.readFileSync(stem + ".bin");
  t.data = {};
  for (const k of Object.keys(t.blobs)) t.data[k] = new Uint8Array(raw.buffer, raw.byteOffset + t.blobs[k][0], t.blobs[k][1]);
  return t;
}
const pop = v => { let n = 0; while (v) { n += v & 1; v >>>= 1; } return n; };

const T = {
  eh: { stem: "/sim/eh.table", mod: () => { const F = require(PLAN + "/sim/ffsim.js").FFSim; return { C: F.Sim, F }; },
    value(S) {
      let v = S.score / 9000;
      if (S.fin) v += 60 + S.score / 9000;
      else v += 14 * S.locks + (S.lock_lit ? 8 : pop(127 & ~S.drops) * 1.0) + S.score / 40000;
      return v - 40 * (S.ball - 1) - 25 * S.saved - (S.state === 4 ? 100 : 0) - (S.tilted ? 50 : 0);
    } },
  k640: { stem: "/k640/k640.table", mod: () => { const F = require(PLAN + "/k640/ksim.js").K640; return { C: F.KSim, F }; },
    value(S) {
      const c = S.cards;
      let v = S.score / 60000 + 9 * c[0] + 4 * c[1] + 1.5 * c[2] + 7 * Math.min(c[3], 1) + 2.5 * c[3] + 1.5 * c[4] + 2.2 * Math.min(S.parts, 5) + 0.3 * S.chipn + 0.05 * pop(0xFFFFFF & ~S.drops);
      v += 14 * pop(S.progs) + (S.mode ? 8 : 0) + (S.dlit ? 1 : 0);
      if (S.mode === 6) v += 100;
      return v - 60 * (S.ball - 1) - 30 * S.saved - (S.state === 4 ? 100 : 0) - (S.tilted ? 50 : 0);
    } },
  esc: { stem: "/esc/escapement.table", mod: () => { const F = require(PLAN + "/esc/esim.js").ESCAPE; return { C: F.ESim, F }; },
    value(S) {
      const N = S.K.NIGHTS[S.row];
      let v = S.score / 120000 + (S.night - 1) * 160;
      if (S.mid) v += 65 + 5 * S.strokes;
      else for (let i = 0; i < 5; i++) v += (S.did[i] >= N[i] ? 9 : 0) + 6 * Math.min(1, S.did[i] / N[i]);
      return v - 40 * (S.ball - 1) - 20 * S.saved + 3 * S.back - (S.state === 4 ? 100 : 0) - (S.tilted ? 50 : 0);
    },
    near(S) {                            // how near the ball came to a lever that is still to be struck (or a key), 0 to 1
      if (S.mid || S.state !== 0) return 0;
      const N = S.K.NIGHTS[S.row]; let d = 1e9;
      const to = (x, y) => { const q = Math.hypot(S.x / 256 - x, S.y / 256 - 1.2 * y); if (q < d) d = q; };
      if (S.did[1] < N[1]) for (let i = 0; i < 3; i++) if (!(S.levs & 1 << i)) to([58, 84, 112][i], [366, 362, 358][i]);
      if (S.did[0] < N[0]) { to(20, 380); to(300, 415); }
      return d < 150 ? 1 - d / 150 : 0;
    } }
};

class Pilot {
  constructor(id, rate, seed, opt) {
    this.id = id; this.t = T[id]; this.opt = opt || {};
    const m = this.t.mod(), c = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
    this.S = new m.C(table(PLAN + this.t.stem), c.K[rate], c.TAB);
    this.F = m.F; this.rate = rate; this.ips = rate / 4;
    this.rng = mkrng(seed || 1);
    const S = this.S, skip = new Set("T K SIN ATAN COS COLS ROWS CSH RSH MAP0 MAP1 REGS NORMX NORMY R GATE DROPS BANK FL BCOL BROW BAND_U BAND_M BAND_L ev".split(" "));
    this.names = Object.keys(S).filter(k => !skip.has(k) && typeof S[k] === "number");
    this.arrs = Object.keys(S).filter(k => !skip.has(k) && Array.isArray(S[k]) && S[k].every(x => typeof x === "number") && k[0] !== k[0].toUpperCase());
    if (this.opt.taste) { const t0 = this.t, q = this.opt.taste; this.t = Object.assign({}, t0, { value: q === 'modes' ? S => t0.value(S) + 18 * (S.next_mode - 1) + (S.mode ? 10 : 0) + (S.hole_lit ? 6 : 0) - 14 * S.locks - 8 * S.lock_lit : S => t0.value(S) + 25 * Math.min(S.cards[4], 1) + (S.hot ? -15 : 0) }); }
    this.H = Math.round((this.opt.horizon || 7) * this.ips);
    this.plan = null; this.best = -1e9;
    // where a flipper's hand is wanted: the swept box and what is just over it
    this.box = S.FL.map(f => [f.px + (f.bx0 ?? -17408) - 1500, f.px + (f.bx1 ?? 17408) + 1500, f.py + (f.by0 ?? -17408) - 3000, f.py + (f.by1 ?? 17408) + 1500, f.key]);
  }
  save() { const S = this.S, n = this.names, a = this.arrs, o = new Array(n.length + a.length); let i = 0;
    for (; i < n.length; i++) o[i] = S[n[i]];
    for (let j = 0; j < a.length; j++) o[i++] = S[a[j]].slice(); return o; }
  load(o) { const S = this.S, n = this.names, a = this.arrs; let i = 0;
    for (; i < n.length; i++) S[n[i]] = o[i];
    for (let j = 0; j < a.length; j++) S[a[j]] = o[i++].slice(); S.ev = []; }
  steps() { return this.S.steps_a_frame && this.id === "k640" ? this.S.steps_a_frame() : 4; }
  image(k, sink) { const n = this.steps(); for (let i = 0; i < n; i++) { this.S.step(k); if (sink && this.S.ev.length) for (const e of this.S.ev) sink.push(e); } }
  want() {     // the keys that could do something now
    const S = this.S, st = S.state, id = this.id;
    if (id === "eh") { if (st !== 0) return 0;
      if (S.reg === S.R.PLUNGER && S.gate) return PL; }
    if (id === "k640") { if (st === 1) return 8; if (st === 5) return S.bus_lock ? 0 : 16; if (st !== 0) return 0; }
    if (id === "esc") { if (st === 1) return PL; if (st === 5) return 32; if (st === 6) return 64; if (st !== 0) return 0; }
    let w = 0; const x = S.x, y = S.y;
    for (let i = 0; i < this.box.length; i++) { const b = this.box[i]; if (x > b[0] && x < b[1] && y > b[2] && y < b[3]) w |= b[4]; }
    if (this.id === "eh" && S.level) w = 0;
    return w;
  }
  /* one rollout: the plan's keys up to image `cut`, then a hand made up as it goes. -> its value, its keys */
  roll(base, plan, cut) {
    const r = this.rng, keys = new Uint8Array(this.H), S = this.S;
    this.load(base);
    const p = [0.03, 0.08, 0.16, 0.3, 0.5][r() * 5 | 0], long = r() < 0.4 ? 0.25 : 0.04;
    let near = 0, hold = 0, down = 0, v = 0, presses = 0, wt = 0, last = 0;
    for (let i = 0; i < this.H; i++) {
      let k;
      if (i < cut) { k = plan[i]; if (k !== last && k) { down = k; } hold = k ? 2 : 0; }
      else {
        const w = this.want();
        if (hold > 0) { hold--; k = down; if (w === PL && down !== PL) k = 0; }
        else {
          k = 0;
          if (last) k = 0;
          else if (w === PL) { hold = (r() * (this.id === "eh" ? 40 : 31)) | 0; down = k = PL; }
          else if (w === 8) { if (r() < 0.1) { k = down = r() < 0.5 ? L : R; hold = 2; } }
          else if (w === 16) { if (r() < 0.06) { k = down = r() < 0.5 ? L : R; hold = 2; } }
          else if (w === 32 || w === 64) { if (r() < 0.03) { k = down = r() < 0.5 ? L : R; hold = 2; } }
          else if (w) { let q = w; if (q === 3) q = r() < 0.5 ? L : r() < 0.85 ? R : 3; if (r() < p) { k = down = q; hold = r() < long ? 10 + r() * 45 | 0 : 2 + r() * 6 | 0; } }
        }
      }
      if (k & ~last & 3) presses++;
      if (this.opt.taste === 'turbo' && S.state === 0 && S.cards[4] && !S.hot && !(last & PL) && (S.turbo ? S.heat > 54000 : S.heat === 0) && i >= cut) k |= PL;
      keys[i] = k; last = k;
      this.image(k);
      if (this.t.near) { const q = this.t.near(S) * (1 - 0.6 * i / this.H); if (q > near) near = q; }
      if ((i & 15) === 15) { const g = 1 - 0.55 * i / this.H; v += g * this.t.value(S); wt += g; }
    }
    // (what it came to on the way counts, so the sooner the better; and where it ends)
    let end = this.t.value(S);
    if (S.state === 0) { const low = S.y > 0.80 * 256 * S.T.world[1] * 1.2 && S.vy > 0; if (low) end -= 6; }
    return [0.55 * v / wt + 0.45 * end - 0.12 * presses + 4 * near, keys];
  }
  /* from the state as it stands, better the plan by n rollouts */
  think(n) {
    const base = this.save();
    if (!this.plan) { [this.best, this.plan] = this.roll(base, null, 0); }
    else { const [v, k] = this.roll(base, this.plan, this.plan.length); this.best = v; this.plan = k; }
    for (let i = 0; i < n; i++) {
      const fresh = this.rng() < 0.25, cut = fresh ? 1 : 1 + (this.rng() * this.rng() * (this.H - 1) | 0);
      const [v, k] = this.roll(base, this.plan, Math.max(1, cut));
      if (v > this.best) { this.best = v; this.plan = k; }
    }
    this.load(base);
  }
  /* the plan moves on an image; its last is made up */
  shift() { const p = new Uint8Array(this.H); p.set(this.plan.subarray(1)); p[this.H - 1] = 0; const k = this.plan[0]; this.plan = p; return k; }
}
const a = process.argv, P = new Pilot(a[4], +a[5], +a[6], JSON.parse(a[7] || "{}")), S = P.S, NM = P.F.EV_NAMES;
const rl = require("readline").createInterface({ input: process.stdin });
let first = true, last = 0, N = +(P.opt.n || 60);
const LOOSE = new Set(["hitdrop", "reverts", "fup", "band", "fcap", "fside"]);
rl.on("line", line => {
  const q = JSON.parse(line), g = q.st, ev = [], bad = [];
  if (q.names) { console.log(JSON.stringify({ names: P.names, arrs: P.arrs.map(n => [n, S[n].length]) })); return; }
  if (!first) { let n = 0; while (S.t < g.t && n < 40) { S.step(q.keys); n++; for (const e of S.ev) ev.push(NM[e >> 8] + (e & 255 ? "." + (e & 255) : "")); } }
  for (const k in g) { const v = g[k], w = S[k];
    if (Array.isArray(v) ? v.some((x, i) => x !== w[i]) : v !== w) if (!LOOSE.has(k)) bad.push([k, w, v]); }
  if (first || bad.length) { for (const k in g) if (k !== "hitdrop") S[k] = Array.isArray(g[k]) ? g[k].slice() : g[k];
    if (a[4] === "esc") S.row = S.night < 6 ? S.night - 1 : 5;
    if (a[4] === "k640") S.fup = 1; if (a[4] === "esc") S.fup = 1;
    S.fside = g.fside ? g.fside.slice() : S.fside; }
  let key = 0;
  if (!q.quiet) {
    P.think((P.plan ? 1 : 25) * (bad.length && !first ? 4 : 1) * N);
    key = P.shift();
  }
  const f = first; first = false;
  console.log(JSON.stringify({ key, ev, bad: f ? [] : bad, val: P.best }));
});
'''


class Rec:
    """The machine, stepped a refresh at a time: its pictures taken, its sound marked, its keyboard worked"""

    def __init__(self, take, card, disk):
        self.take, self.card, self.every, self.table = take, card, 2 if card == "vga" else 1, disk
        W.mkdir(parents=True, exist_ok=True)
        for f in W.glob(take + ".*"):
            f.unlink()
        os.environ["MARTYPC_WAV"] = str(W / (take + ".wav"))
        machine, system = MACHINE7[card] if disk == "all" else (MACHINE[card], "os8088-360")
        self.boot = os88ui.boot(str(B / (system + ".img")), apps=str(B / (DISK[disk] + ".img")), machine=machine, quick=True)
        self.ui = self.boot.__enter__()
        self.m = self.ui.m
        self.s = syms("flipper")
        self.wavs = sorted(str(f) for f in W.glob(take + ".*.wav"))
        self.film = self.log = self.last = None
        self.ref = self.down = 0
        self.more = {}

    def __enter__(self):
        return self

    def __exit__(self, *e):
        self.cut()
        self.boot.__exit__(*e)

    # --- what the machine holds -------------------------------------------------
    def word(self, a):
        return struct.unpack("<H", self.m.read(a, 2))[0]

    def w(self, n):
        return self.word(self.ebase + self.e[n])

    def byte(self, n):
        return self.m.read(self.ebase + self.e[n], 1)[0]

    def rebase(self):
        seg = self.word(self.m.sym("wm_wins") + self.wini * geom.WIN_SIZE + geom.W_SEG)
        self.base = self.m.lin(seg, 0)

    def window(self):
        self.ui.open_drive("B")
        self.ui.open("FLIPPER.O88")
        self.wini = self.ui.window("Floppy Flipper").i
        self.rebase()

    def launched(self, table, limit=90):
        """On to the engine's first image"""
        self.table = table
        self.e = {**syms("ffeng"), **syms(CODE[table])}
        t0 = self.m.status()["cycles"]
        self.m.bp_exec(self.base + self.s["..@ff_t_loaded"])
        while self.m.status()["state"] != "breakpoint":
            self.tick()
            assert (self.m.status()["cycles"] - t0) / M.GUEST_HZ < limit, "the table never loaded"
        self.m.bp_exec()
        err = self.m.read(self.base + self.s["ff_err"], 1)[0]
        assert err == 0, "the launch answered error %d" % err
        self.ebase = self.m.lin(self.word(self.base + self.s["ff_eds"]), 0)

    def play_from_window(self, table):
        self.window()
        self.tick(200)
        self.m.key("Enter")
        self.launched(table)

    def begin(self):
        """Any key, off the attract show"""
        for _ in range(20):
            if not self.byte("ffe_attr"):
                return
            self.tap("Enter", 12, 12)

    # --- the camera ---------------------------------------------------------------
    def roll(self, reel):
        """A new reel of this take"""
        self.cut()
        w, h, _ = self.m.fbuf()
        self.wh, self.reel, self.n, self.ref0 = (w, h), reel, 0, self.ref
        self.film = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (w, h), "-r", "60", "-i", "-",
                                      "-c:v", "libx264rgb", "-qp", "0", "-preset", "ultrafast", "-g", "120", str(W / ("%s.%s.mkv" % (self.take, reel)))],
                                     stdin=subprocess.PIPE)
        self.log = open(W / ("%s.%s.jsonl" % (self.take, reel)), "w")
        self.c0 = self.m.status()["cycles"]
        self.note(card=self.card, wh=[w, h], wavs={f: os.path.getsize(f) for f in self.wavs}, cycles=self.c0)

    def note(self, **k):
        self.log.write(json.dumps(k) + "\n")

    def cut(self):
        if self.film:
            self.film.stdin.close()
            self.film.wait()
            c = self.m.status()["cycles"]
            self.note(end=1, n=self.n, cycles=c, wavs={f: os.path.getsize(f) for f in self.wavs})
            self.log.close()
            self.film = None
            print("   %s.%s: %d pictures, %.1f s of the machine" % (self.take, self.reel, self.n, (c - self.c0) / M.GUEST_HZ), flush=True)

    def tick(self, n=1, whole=False):
        """n refreshes. On a VGA the picture taken in play is the image's SECOND refresh (`whole`: play()'s), held till the
        next image's: the first can catch the ball half written behind the beam"""
        for _ in range(n):
            self.m.advance(frames=1)  # host: a camera: every refresh is looked at, none is waited out
            self.ref += 1
            if whole and self.film and self.every == 2:
                self.last = self.m.fbuf()
            if self.film and (self.ref - self.ref0) % self.every == 0:
                w, h, d = self.last or self.m.fbuf()
                if (w, h) != self.wh:                    # (the desktop's 640 x 480 and the game's 640 x 400, in one reel)
                    self.more["wh"] = [w, h]
                    d = b"".join(d[y * w * 3:(y + 1) * w * 3] if y < h else bytes(w * 3) for y in range(self.wh[1]))
                self.film.stdin.write(d)
                self.note(i=self.n, c=self.m.status()["cycles"], **self.more)
                self.more = {}
                self.n += 1

    def png(self, name):
        w, h, d = self.m.fbuf(aperture=3 if self.card == "herc" else 0)
        if self.card == "herc":                   # (MartyPC's own window on a Hercules begins 16 dots late: all of the raster, and the picture in it)
            w, h, d = 720, 348, b"".join(d[(y * w + 128) * 3:(y * w + 128 + 720) * 3] for y in range(22, 22 + 348))
        M.write_png_rgb(str(W / ("still-%s.png" % name)), w, h, d)

    # --- the hands ------------------------------------------------------------------
    def keys(self, k):
        for bit, name in KEYS.items():
            if (k ^ self.down) & bit:
                self.m.key(name, down=bool(k & bit), up=not k & bit)
        self.down = k

    def tap(self, key, held=6, after=6):
        self.m.key(key, down=True, up=False)
        self.tick(held)
        self.m.key(key, down=False, up=True)
        self.tick(after)

    def point(self, x, y):
        """The mouse there, as a hand moves it"""
        for _ in range(400):
            dx, dy = x - self.word(self.m.sym("mouse_x")), y - self.word(self.m.sym("mouse_y"))
            k = max(abs(dx), abs(dy))
            if k <= 1:
                return
            s = min(14, max(1, k // 3 if k > 6 else k))
            self.m.mouse(dx=round(dx * s / k), dy=round(dy * s / k))
            self.tick(3)
        raise AssertionError("the pointer never came to %d, %d" % (x, y))

    def click(self, n=1):
        for _ in range(n):
            self.m.mouse(l=True)
            self.tick(6)
            self.m.mouse(l=False)
            self.tick(6)

    # --- the player -------------------------------------------------------------------
    def player(self, seed, **opt):
        js, consts = W / "player.js", W / ("consts-%s.json" % self.table)
        js.write_text(PLAYER)
        if not consts.exists():
            subprocess.run([sys.executable, "-B", "-c", CONSTS, str(PLAN), self.table, str(consts)], check=True)
        self.p = subprocess.Popen(["node", str(js), str(PLAN), str(consts), self.table, str(RATE[self.card]), str(seed), json.dumps(opt)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        r, at = self.ask(names=1), sorted(set(v for k, v in self.e.items() if "." not in k))
        self.words = []                           # (name, its place, its bytes, how many of them)
        for n in r["names"]:
            a = self.e.get("ffs_" + n)
            if a is not None:
                self.words.append((n, a, 4 if next(v for v in at if v > a) - a == 4 else 2, 0))
        self.words += [(n, self.e["ffs_" + n], 2, c) for n, c in r["arrs"] if "ffs_" + n in self.e]
        self.spans = [(self.e[a], self.e[b]) for a, b in (("ffs_z0", "ffs_z1"), ("ffx_z0", "ffx_z1"))]
        self.pressed = self.images = self.other = 0

    def ask(self, **q):
        self.p.stdin.write(json.dumps(q) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def state(self):
        """The model's words as the engine has them"""
        got = [(a, self.m.read(self.ebase + a, b - a)) for a, b in self.spans]

        def val(a, z, signed):
            b, d = next((b, d) for b, d in got if b <= a < b + len(d))
            return int.from_bytes(d[a - b:a - b + z], "little", signed=signed)
        st = {n: [val(a + 2 * i, 2, n in SIGNED) for i in range(c)] if c else val(a, z, n in SIGNED) for n, a, z, c in self.words}
        if self.table == "eh":                    # (four clocks are owed: ffrules.inc)
            left, due = struct.unpack("<2H", self.m.read(self.ebase + self.e["ffp_tleft"], 4))
            for k in ("mode_t", "save_t", "skill_t", "tilt_m"):
                st[k] = max(0, st[k] - (due - left))
        return st

    def play(self, done, limit):
        """The player's, an image at a time, till done(the events, the state) or `limit` seconds"""
        f = self.w("ffe_frames")
        while self.w("ffe_frames") == f:
            self.tick()
        fr = self.w("ffe_frames")
        self.tick(whole=True)
        c0 = self.m.status()["cycles"]
        while True:
            st = self.state()                     # (the image's steps are done, and nothing of the next one's)
            r = self.ask(st=st, keys=self.pressed)
            self.images += 1
            self.other += bool(r["bad"])          # (a key an image later than meant, mostly: the player thinks again)
            self.pressed = r["key"]
            self.keys(r["key"])
            self.more.update(t=st["t"], score=st["score"], k=r["key"])
            if r["ev"]:
                self.more["ev"] = r["ev"]
            secs = (self.m.status()["cycles"] - c0) / M.GUEST_HZ
            if done(r["ev"], st) or secs > limit:
                self.keys(0)
                self.last = None
                print("   %.1f s, score %d; %d images, %d not as foreseen" % (secs, st["score"], self.images, self.other), flush=True)
                self.p.stdin.close()
                return
            for _ in range(8):                    # to the same place of the next image
                self.tick()
                f = self.w("ffe_frames")
                if f != fr:
                    break
            fr = f
            self.tick(whole=True)


def syms(name):
    """A module's map"""
    out = {}
    for line in (B / (name + ".map")).read_text().splitlines():
        t = line.split()
        if len(t) == 3 and all(c in "0123456789ABCDEFabcdef" for c in t[0]):
            out[t[2]] = int(t[0], 16)
    return out


# --- the takes ------------------------------------------------------------------------
def goal(table, card, seed, tries, limit, nights=1):
    """A game from the attract show on, through the table's goal and a little past it (or to `limit`)"""
    with Rec("%s-%s" % (table, card), card, table) as r:
        r.play_from_window(table)
        r.player(seed, n=tries)
        r.roll("a")
        r.tick(2 * RATE[card])
        r.begin()
        past, seen, tail = [0], [], {"eh": 2, "k640": 4, "esc": 6}[table]

        def done(ev, st):
            seen.extend(e for e in ev if e.split(".")[0] in ("FINALE", "SERVE", "PROGEND", "RUNS"))
            over = {"eh": "FINALE" in seen and "SERVE" in seen[seen.index("FINALE"):], "k640": "PROGEND.6" in seen,
                    "esc": sum(e.startswith("RUNS") for e in seen) >= nights}[table]
            past[0] += over
            return past[0] > tail * RATE[card] / 4
        r.play(done, limit)


def taste(what, table, seed, limit):
    """A game for something by the way: Event Horizon's modes, 640K's Turbo"""
    with Rec(what, "vga", table) as r:
        r.play_from_window(table)
        r.player(seed, n=60, taste=what)
        r.roll("a")
        r.begin()
        r.play(lambda ev, st: False, limit)


def show(table):
    """The attract show; the help pages; a game let go, its end, the three letters; attract with the best in it"""
    hz = HZ["vga"]
    with Rec("show-" + table, "vga", table) as r:
        r.play_from_window(table)
        r.roll("attract")
        r.tick(hz * (46 if table == "esc" else 38))
        r.roll("help")
        r.tap("KeyH", 8, hz * 3)
        for k in range(5):
            r.png("help%d-%s" % (k + 1, table))
            r.tap("ArrowRight", 8, hz * 5 // 2)
        r.tap("KeyH", 8, hz)
        r.roll("over")
        r.begin()
        for _ in range(150):                      # (the plunger or any key, and no flipper)
            if r.w("ffs_state") == OVER:
                break
            r.tap("Space", hz // 2, hz // 2)
        r.tick(hz * 4)
        r.roll("name")
        r.tick(hz * 3)
        for q in ("Space",) + ("ShiftRight",) * 2 + ("Space",) + ("ShiftRight",) * 4:
            r.tap(q, 8, 14)
        r.tap("Space", 8, 20)
        r.tick(hz * 3)
        r.roll("again")
        r.tick(hz * 30)


def desk(card):
    """The game opened from the desktop: the disk of the three tables, the window, its options, a table chosen, played"""
    with Rec("desk-" + card, card, "all") as r:
        r.tick(300)
        r.png("desk-" + card)
        if card == "vga":
            r.roll("a")
            r.tick(70)
        r.point(*geom.drive_pt(r.m, "B", r.m.sym))
        r.click(2)
        r.tick(280)
        w = r.ui.disk_window()
        x, y = r.ui.row_xy(w, r.ui.entry("FLIPPER.O88", w)[0])
        r.point(x + 30, y)
        r.click(2)
        for _ in range(60):
            r.tick(10)
            win = [v for v in r.ui.windows() if "Floppy Flipper" in v.title]
            if win:
                break
        r.wini = win[0].i
        r.rebase()
        r.tick(420)
        r.png("window-" + card)
        if card != "vga":
            r.m.key("KeyO")
            r.tick(200)
            r.png("options-" + card)
            r.m.key("Escape")
            r.tick(60)
            for k in (2, 3):
                r.m.key("ArrowDown")
                r.tick(400)
                r.png("window%d-%s" % (k, card))
            return
        for x, y, n, name in ((467, 350, 210, "options"), (567, 350, 140, ""), (260, 202, 350, "window2"), (260, 214, 350, "window3"),
                              (260, 202, 280, ""), (567, 350, 0, "")):
            r.point(x, y)
            r.click()
            r.tick(n)
            if name:
                r.png(name + "-vga")
        r.launched("k640")
        r.tick(HZ["vga"] * 14)


TAKES = {
    "eh-vga": lambda: goal("eh", "vga", 1, 120, 210),
    "k640-vga": lambda: goal("k640", "vga", 1, 60, 330),
    "esc-vga": lambda: goal("esc", "vga", 4, 6, 200, nights=2),
    "eh-cga": lambda: goal("eh", "cga", 1, 60, 170),
    "eh-herc": lambda: goal("eh", "herc", 1, 60, 170),
    "k640-cga": lambda: goal("k640", "cga", 1, 60, 80),
    "k640-herc": lambda: goal("k640", "herc", 1, 60, 75),
    "esc-cga": lambda: goal("esc", "cga", 4, 6, 90),
    "esc-herc": lambda: goal("esc", "herc", 4, 6, 90),
    "modes": lambda: taste("modes", "eh", 3, 100),
    "turbo": lambda: taste("turbo", "k640", 3, 75),
    "show-eh": lambda: show("eh"),
    "show-k640": lambda: show("k640"),
    "show-esc": lambda: show("esc"),
    "desk-vga": lambda: desk("vga"),
    "desk-cga": lambda: desk("cga"),
    "desk-herc": lambda: desk("herc"),
}

# --- the cutting room -------------------------------------------------------------------
# What of a captured picture is the game's (a CGA's view is 192 lines of the 200, a Hercules's 640 x 314 of 720 x 350), and how
# big it is made: whole numbers of a pixel, near 4:3
VIEW = {"vga": "scale=320:200:flags=neighbor", "cga": "crop=640:192:0:4,scale=320:192:flags=neighbor", "herc": "crop=640:314:24:18"}
BIG = {"vga": (1600, 1200), "cga": (1600, 1152), "herc": (1280, 942)}
SMALL = {"vga": (640, 480), "cga": (640, 460), "herc": (640, 471)}
FF = ["ffmpeg", "-v", "error", "-y"]


class Reel:
    def __init__(self, take, reel="a"):
        self.name = "%s.%s" % (take, reel)
        rows = [json.loads(v) for v in open(W / (self.name + ".jsonl"))]
        self.head, self.end = rows[0], rows[-1]
        assert "end" in self.end, self.name + " was not finished"
        self.shots, self.card = rows[1:-1], self.head["card"]
        self.secs = (self.end["cycles"] - self.head["cycles"]) / M.GUEST_HZ
        self.fps = len(self.shots) / self.secs

    def at(self, t):
        """seconds, or (an event, which one of them, seconds past it); "=CARD" is CARD with an argument of 0 alone: VIDEO"""
        if not isinstance(t, tuple):
            return t if t >= 0 else self.secs + t
        ev, nth, past = t
        return [d["i"] for d in self.shots for e in d.get("ev", []) if e == ev.strip("=") or e.split(".")[0] == ev][nth] / self.fps + past

    def film(self, a, b):
        """ffmpeg's input for a to b, and the filter that gives the pictures the machine's own times (a master is stamped at 60)"""
        i, n = round(a * self.fps), round((b - a) * self.fps)
        return (["-ss", "%.5f" % max(0, (i - 0.4) / 60), "-i", str(W / (self.name + ".mkv"))],
                "trim=end_frame=%d,settb=1/1000000,setpts=N/%.6f/TB,fps=%.6f" % (n, self.fps, self.fps))

    def sound(self, a, b):
        """Each source's own samples of a to b -> ffmpeg's inputs, the filter that mixes them to [s]"""
        inp, mix = [], ""
        for f, at in self.head["wavs"].items():
            with open(f, "rb") as s:
                ch, rate = struct.unpack_from("<HI", s.read(44), 22)
                if self.end["wavs"][f] - at < 1000:
                    continue                      # (the Sound Blaster's DSP: the game does not use it)
                s.seek(at + int(a * rate) * ch * 2)
                d = s.read(int((b - a) * rate) * ch * 2)
            cut = W / ("%s.%s.cut" % (self.name, Path(f).name))
            cut.write_bytes(b"RIFF" + struct.pack("<I", 36 + len(d)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, ch, rate, rate * ch * 2, ch * 2, 16)
                            + b"data" + struct.pack("<I", len(d)) + d)
            inp += ["-i", str(cut)]
            mix += "[%d:a]highpass=f=30,aresample=44100,aformat=channel_layouts=stereo[a%d];" % (len(inp) // 2, len(inp) // 2)
        n = len(inp) // 2
        return inp, mix + "".join("[a%d]" % (i + 1) for i in range(n)) + "amix=inputs=%d:normalize=0:duration=longest,alimiter=limit=0.95,afade=t=out:st=%.2f:d=0.6[s]" % (n, b - a - 0.6)


def mp4(out, take, a, b, mb, poster):
    """Two passes to a size in megabytes; and the picture a page shows before it is played"""
    r = Reel(take)
    a, b = r.at(a), r.at(b)
    inp, times = r.film(a, b)
    look = "%s,%s,scale=%d:%d:flags=neighbor,format=yuv420p" % ((times, VIEW[r.card]) + BIG[r.card])
    kb = int(mb * 8000 / (b - a) - 96)
    code = ["-c:v", "libx264", "-preset", "slower", "-tune", "animation", "-b:v", "%dk" % kb, "-maxrate", "%dk" % (4 * kb), "-bufsize", "%dk" % (8 * kb),
            "-passlogfile", str(W / (out + ".pass"))]
    subprocess.run(FF + inp + ["-vf", look] + code + ["-pass", "1", "-an", "-f", "null", "-"], check=True)
    sounds, mix = r.sound(a, b)
    subprocess.run(FF + inp + sounds + ["-filter_complex", "[0:v]%s[v];%s" % (look, mix), "-map", "[v]", "-map", "[s]"] + code
                   + ["-pass", "2", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-movflags", "+faststart", str(OUT / (out + ".mp4"))], check=True)
    still(out + "-poster", take, poster)
    say(out + ".mp4", b - a)


def deskmp4(out, poster):
    """The desktop's take: two rates of refresh in one reel, 640 x 480 and then the game's 640 x 400"""
    r = Reel("desk-vga")
    k = next(i for i, d in enumerate(r.shots) if "wh" in d)
    t = (r.shots[k]["c"] - r.head["cycles"]) / M.GUEST_HZ
    f1, f2 = k / t, (len(r.shots) - k) / (r.secs - t)
    sounds, mix = r.sound(0, r.secs)
    look = ("[0:v]split[p][q];[p]trim=end_frame=%d,settb=1/1000000,setpts=N/%.6f/TB,scale=1280:960:flags=neighbor[a];[q]trim=start_frame=%d,settb=1/1000000,"
            "setpts=N/%.6f/TB,crop=640:400:0:0,scale=320:200:flags=neighbor,scale=1280:960:flags=neighbor[b];[a][b]concat=n=2:v=1,fps=%.6f,format=yuv420p[v];"
            % (k, f1, k, f2, f2))
    subprocess.run(FF + ["-i", str(W / (r.name + ".mkv"))] + sounds + ["-filter_complex", look + mix, "-map", "[v]", "-map", "[s]", "-c:v", "libx264", "-preset", "medium",
                         "-tune", "animation", "-crf", "31", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-movflags", "+faststart", str(OUT / (out + ".mp4"))], check=True)
    shot(out + "-poster", poster, "vga")
    say(out + ".mp4", r.secs)


def gif(out, take, a, b, fps=20, crop=None, reel="a", size=None):
    """crop: x, y, w, h of the game's own pixels"""
    r = Reel(take, reel)
    a, b = r.at(a), r.at(b)
    inp, times = r.film(a, b)
    w, h = size or SMALL[r.card]
    look = "[0:v]%s,%s%s,fps=%s,scale=%d:%d:flags=neighbor,split[x][y];[x]palettegen=stats_mode=full[p];[y][p]paletteuse=dither=none:diff_mode=rectangle" % (
        times, VIEW[r.card], ",crop=%d:%d:%d:%d" % (crop[2], crop[3], crop[0], crop[1]) if crop else "", fps, w, h)
    subprocess.run(FF + inp + ["-filter_complex", look, "-loop", "0", str(OUT / (out + ".gif"))], check=True)
    say(out + ".gif", b - a)


def still(out, take, t, reel="a"):
    r = Reel(take, reel)
    n = round(r.at(t) * r.fps)
    f = W / "_still.png"
    subprocess.run(FF + ["-ss", "%.5f" % max(0, (n - 0.4) / 60), "-i", str(W / (r.name + ".mkv")), "-frames:v", "1", str(f)], check=True)
    fit(out, f, r.card)


def shot(out, name, card):
    fit(out, W / ("still-%s.png" % name), card)


def fit(out, src, card):
    """A captured picture made bigger: the game's part of it, or all of the desktop"""
    from PIL import Image
    im, near = Image.open(src).convert("RGB"), Image.NEAREST
    w, h = im.size
    dark = lambda n: im.crop((0, 0, w, n)).getextrema() == ((0, 0),) * 3                 # noqa: E731  (the game's border)
    if card == "vga" and h == 400:
        im = im.resize((320, 200), near).resize(BIG[card], near)
    elif card == "cga" and dark(4):
        im = im.crop((0, 4, 640, 196)).resize((320, 192), near).resize(BIG[card], near)
    elif card == "herc" and dark(16):
        im = im.crop((24, 18, 664, 332)).resize(BIG[card], near)
    else:
        im = im.resize({"vga": (1280, 960), "cga": (1280, 1000), "herc": (1440, 1044)}[card], near)
    n = len(im.getcolors(1 << 24))
    if n <= 256:
        im = im.quantize(n, dither=Image.Dither.NONE)
    im.save(OUT / (out + ".png"), optimize=True)
    say(out + ".png")


def say(name, secs=None):
    print("   %-44s %6.2f MB%s" % (name, (OUT / name).stat().st_size / 1e6, "  %.1f s" % secs if secs else ""), flush=True)


# WHAT IS MADE: a file's name -> how. A time is seconds of the take (under 0: from its end) or (event, which, seconds past it)
FILES = {
    # --- the films
    "event-horizon.mp4": lambda n: mp4(n, "eh-vga", 0.6, -0.3, 11, ("LOCK", 2, 1.9)),
    "640k.mp4": lambda n: mp4(n, "k640-vga", 0.6, -0.3, 20, ("CARD", 6, 1.0)),
    "escapement.mp4": lambda n: mp4(n, "esc-vga", 0.6, -0.3, 11, ("RUNS", 0, 2.2)),
    "event-horizon-cga.mp4": lambda n: mp4(n, "eh-cga", ("LOCK", 1, 4.5), -0.7, 6, ("LOCK", 2, 2.6)),
    "event-horizon-herc.mp4": lambda n: mp4(n, "eh-herc", ("LOCK.3", 0, -12.8), -0.6, 5, ("LOCK", 2, 2.6)),
    "640k-cga.mp4": lambda n: mp4(n, "k640-cga", 0.6, 61, 6, ("=CARD", 0, 0.9)),
    "640k-herc.mp4": lambda n: mp4(n, "k640-herc", 0.6, 61, 6, ("CARD", 1, 0.9)),
    "escapement-cga.mp4": lambda n: mp4(n, "esc-cga", 0.6, -0.2, 6, ("MIDNIGHT", 0, 2.0)),
    "escapement-herc.mp4": lambda n: mp4(n, "esc-herc", 0.6, -0.2, 6, ("MIDNIGHT", 0, 2.0)),
    "opening-from-the-desktop.mp4": lambda n: deskmp4(n, "window-vga"),
    # --- the loops
    "eh-skill-shot.gif": lambda n: gif(n, "eh-vga", ("PLUNGE", 0, -0.8), ("SKILL", 0, 1.3), 15),
    "eh-ramp-jackpot.gif": lambda n: gif(n, "eh-vga", ("RAMP_IN", 3, -0.7), ("RAMP_DONE", 2, 0.6), 15),
    "eh-lock.gif": lambda n: gif(n, "eh-vga", ("LOCK", 0, -1.3), ("LOCK", 0, 3.0)),
    "eh-singularity.gif": lambda n: gif(n, "eh-vga", ("LOCK", 2, -1.0), ("LOCK", 2, 5.4), 15),
    "eh-bumpers.gif": lambda n: gif(n, "modes", ("LANES", 0, -0.7), ("LANES", 0, 4.0)),
    "eh-lights-out.gif": lambda n: gif(n, "modes", ("MODE", 2, 2.2), ("MODE", 2, 6.0), 15),
    "eh-attract.gif": lambda n: gif(n, "show-eh", 1.5, 12.9, 9, reel="attract", size=(320, 240)),
    "640k-two-video-cards.gif": lambda n: gif(n, "k640-vga", ("=CARD", 0, -0.6), ("=CARD", 1, 2.0)),
    "640k-256-colours.gif": lambda n: gif(n, "k640-vga", ("=CARD", 2, -0.6), ("=CARD", 2, 3.0)),
    "640k-a-disk-read.gif": lambda n: gif(n, "k640-vga", ("DISK.2", 0, -0.9), ("DISK.2", 0, 3.2)),
    "640k-the-processor-halts.gif": lambda n: gif(n, "k640-vga", ("HALT", 0, -1.2), ("HALT", 0, 2.4)),
    "640k-boot.gif": lambda n: gif(n, "k640-vga", ("BOOT", 0, -0.8), ("BOOT", 0, 4.6)),
    "640k-turbo.gif": lambda n: gif(n, "turbo", ("TURBOON", 2, -1.0), ("TURBOON", 2, 3.6)),
    "640k-cga-video-cards.gif": lambda n: gif(n, "k640-cga", ("=CARD", 0, -0.5), ("=CARD", 1, 2.4)),
    "esc-the-music-box.gif": lambda n: gif(n, "esc-vga", ("GRAB", 0, -0.5), ("SONG", 0, 1.6), 15),
    "esc-the-railway.gif": lambda n: gif(n, "esc-vga", ("RAIL", 0, -0.5), ("ROUND", 1, 0.6), 15),
    "esc-midnight.gif": lambda n: gif(n, "esc-vga", ("MIDNIGHT", 0, -1.0), ("MIDNIGHT", 0, 4.4)),
    "esc-the-tower-runs.gif": lambda n: gif(n, "esc-vga", ("RUNS", 0, -1.4), ("RUNS", 0, 3.6)),
    "esc-mountain-king.gif": lambda n: gif(n, "esc-vga", ("HUNT", 0, -1.6), ("JOB.3", 0, 1.0), 15),
    "esc-time-turned-back-herc.gif": lambda n: gif(n, "esc-herc", ("TURNBACK", 0, -1.4), ("FORWARD", 0, 0.6), 25),
    # --- the stills
    "eh-top-lanes.png": lambda n: still(n, "eh-vga", ("SKILL", 0, 0.5)),
    "eh-lock-is-lit.png": lambda n: still(n, "eh-vga", ("HORIZON", 0, 0.7)),
    "eh-lights-out.png": lambda n: still(n, "modes", ("MODE", 2, 5.4)),
    "eh-probe-2-of-3.png": lambda n: still(n, "eh-vga", ("FINALE.2", 0, 0.9)),
    "eh-singularity-total.png": lambda n: still(n, "eh-vga", ("=FINALE", 0, 1.6)),
    "eh-cga.png": lambda n: still(n, "eh-cga", ("SKILL", 0, 0.4)),
    "eh-herc.png": lambda n: still(n, "eh-herc", ("HORIZON", 2, 0.7)),
    "640k-mono.png": lambda n: still(n, "k640-vga", ("=CARD", 0, -2.4)),
    "640k-four-colours.png": lambda n: still(n, "k640-vga", ("=CARD", 0, 1.9)),
    "640k-sixteen-colours.png": lambda n: still(n, "k640-vga", ("HALT", 0, 0.9)),
    "640k-256-colours-recalc.png": lambda n: still(n, "k640-vga", ("RECALC", 0, 0.8)),
    "640k-screen-saver.png": lambda n: still(n, "k640-vga", ("PROGRAM.5", 0, 7.4)),
    "640k-os8088-is-up.png": lambda n: still(n, "k640-vga", ("BOOT", 0, 2.4)),
    "640k-cga.png": lambda n: still(n, "k640-cga", ("=CARD", 1, 2.2)),
    "640k-herc.png": lambda n: still(n, "k640-herc", ("=CARD", 2, 2.2)),
    "esc-choose-a-song.png": lambda n: still(n, "esc-vga", ("SONG", 0, -0.6)),
    "esc-the-railway.png": lambda n: still(n, "esc-vga", ("RAIL", 0, 0.45)),
    "esc-mountain-king.png": lambda n: still(n, "esc-vga", ("UP", 0, 0.5)),
    "esc-hit-any-light.png": lambda n: still(n, "esc-vga", ("STROKE.6", 0, 0.4)),
    "esc-cga.png": lambda n: still(n, "esc-cga", ("STROKE.9", 0, 0.3)),
    "esc-herc.png": lambda n: still(n, "esc-herc", ("STROKE.6", 0, 0.3)),
    "window-vga.png": lambda n: shot(n, "window-vga", "vga"),
    "window-640k-vga.png": lambda n: shot(n, "window2-vga", "vga"),
    "window-escapement-vga.png": lambda n: shot(n, "window3-vga", "vga"),
    "options-vga.png": lambda n: shot(n, "options-vga", "vga"),
    "window-cga.png": lambda n: shot(n, "window-cga", "cga"),
    "window-herc.png": lambda n: shot(n, "window3-herc", "herc"),
    "eh-help.png": lambda n: shot(n, "help4-eh", "vga"),
    "640k-help.png": lambda n: shot(n, "help2-k640", "vga"),
    "esc-help.png": lambda n: shot(n, "help3-esc", "vga"),
    "high-score-initials.png": lambda n: still(n, "show-esc", 5.32, reel="name"),
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("list", "take", "make", "all"):
        print(__doc__)
        return 2
    what, names = sys.argv[1], sys.argv[2:]
    if what == "list":
        print("takes: " + " ".join(TAKES) + "\nfiles: " + " ".join(FILES))
        return 0
    if what in ("take", "all"):
        for t in names if what == "take" else TAKES:
            print("==== " + t, flush=True)
            TAKES[t]()
    if what in ("make", "all"):
        OUT.mkdir(parents=True, exist_ok=True)
        for f in names if what == "make" and names else FILES:
            FILES[f](f.rsplit(".", 1)[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
