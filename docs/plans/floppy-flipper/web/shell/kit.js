/* What a table's glue may use (README.md, "The kit"): numbers, unpacking, the rolling ball, the camera, the displays' dots. */
(function (root) {
  "use strict";
  const W = 320, H = 600, VIEW = 200;
  const line = y => Math.floor(((y >> 2) * 54613) / 65536) >> 6;                 // a true y (8 fraction bits) as a line of the picture
  const commas = n => String(n).replace(/\B(?=(\d{3})+$)/g, ",");
  const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const inflate = async s => new Uint8Array(await new Response(new Blob([b64(s)]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());

  /* THE BALL'S ROLL (FLIPPER-SPEC 6.8): an axis turned by distance / 8, the nearest of its drawn frames, a blur at speed.
   * frame() is a frame's number, or for a blur -1 - (one of eight ways * 3 + one of three). */
  class Rolling {
    constructor(poles, p) { const n = Math.hypot(...p); this.poles = poles; this.p = p.map(v => v / n); this.x = null; this.v = 0; this.dir = 0; this.fast = false; this.k = 0; this.l = 0xACE1; this.at = 0; }
    to(x, y, dt) {
      if (this.x === null) { this.x = x; this.y = y; return; }
      const dx = x - this.x, dy = y - this.y, d = Math.hypot(dx, dy);
      this.x = x; this.y = y;
      if (d > 70) return;                          // it was moved, not rolled
      if (dt > 0) this.v += (d / dt - this.v) * 0.5;
      if (d < 0.001) return;
      this.dir = Math.atan2(dy, dx);
      const p = this.p, a = dx / d, b = dy / d, c = Math.cos(d / 8), s = Math.sin(d / 8), u = p[0] * a + p[1] * b, w = -p[0] * b + p[1] * a;
      const u2 = u * c + p[2] * s, z = -u * s + p[2] * c, q = [u2 * a - w * b, u2 * b + w * a, z], n = Math.hypot(...q);
      this.p = q.map(v => v / n);
    }
    frame(t) {
      if (this.v >= 560) this.fast = true; else if (this.v < 455) this.fast = false;    // 16 and 13 pixels an image at 35 a second
      if (this.fast) {
        if (t - this.at >= 1 / 35) { this.at = t; const b = this.l & 1; this.l = (this.l >> 1) ^ (b ? 0xB400 : 0); this.k = (this.k + 1 + b) % 3; }
        return -1 - ((Math.round(this.dir / (Math.PI / 4)) & 7) * 3 + this.k);
      }
      let m = 0, bd = -2;
      const p = this.p;
      this.poles.forEach((q, i) => { const d = q[0] * p[0] + q[1] * p[1] + q[2] * p[2]; if (d > bd) { bd = d; m = i; } });
      return m;
    }
  }

  /* THE CAMERA the owner chose, DEAD ZONE (../sim/CAMERA.md), its lines a frame at 35 a second turned into lines a sixtieth,
   * and CLIPS-RULE.md's framing of a display. `at` is the view's top line. */
  const F = 35 / 60, FOOT = H - VIEW, CHASE = 24, ART = 6, KEEP = 28, SHOW = 8;
  class Camera {
    constructor() { this.at = FOOT; this.dir = 0; this.n = 0; this.moved = -99; this.owed = 0; }
    tick(dt, move) {                               // `move` is called once a sixtieth, whatever the screen's rate
      this.owed += Math.abs(dt - 1 / 60) < 0.002 ? 1 : dt * 60;
      let c = Math.floor(this.owed + 0.001);
      this.owed -= c;
      for (c = Math.min(4, c); c > 0; c--) { this.n++; move(); }
    }
    waits(w) { return this.dir && w !== this.dir && this.n - this.moved < 21; }       // it moved the other way a moment ago
    to(t) {
      const d = t - this.at, w = Math.sign(d);
      if (!w || this.waits(w)) return;
      this.at += w * Math.min(Math.abs(d), CHASE * F); this.dir = w; this.moved = this.n;
    }
    held(l) { const on = l - this.at; this.to(Math.max(0, Math.min(FOOT, on < 50 ? l - 50 : on > 150 ? l - 150 : this.at))); }     // no ball in play: the line it is on, or will be
    follow(l, vl) {                                // a ball in play on line `l`, going `vl` lines a frame of the game
      const at = this.at, on = l - at, av = Math.abs(vl), d = on < 50 ? on - 50 : on > 150 ? on - 150 : 0, a = Math.abs(d);
      let step = 0, must = on < 10 || on >= VIEW - 10;
      if (a >= 2) {
        const c = Math.max(2, Math.min(16, Math.ceil(av)));
        let sp = c >= 16 ? 16 : c >= 8 ? 8 : c >= 4 ? 4 : 2;
        if (sp < 16 && sp < av) sp *= 2;
        sp *= F;
        while (sp > a) sp /= 2;
        step = d < 0 ? -sp : sp;
      }
      if (must) step = (on < 10 ? -16 : 16) * F;
      if (vl < -16 && on < 24) { step = -CHASE * F; must = true; } else if (vl > 16 && on >= VIEW - 24) { step = CHASE * F; must = true; }
      if (step && !(must && (step < 0 ? vl < -4 : vl > 4)) && this.waits(Math.sign(step))) step = 0;
      const c = Math.max(0, Math.min(FOOT, at + step));
      if (c !== at) { this.dir = Math.sign(c - at); this.moved = this.n; }
      this.at = l < c - 40 || l >= c + VIEW + 40 ? Math.max(0, Math.min(FOOT, l - 100)) : c;
    }
    /* where the view goes so that a display ([x0, y0, x1, y1] each) is whole in it beside one of the lines the ball is, or
     * will be, on. -1: they cannot share a view */
    frame(displays, places) {
      const at = this.at;
      if (displays.some(d => at <= d[1] - ART && at + VIEW >= d[3] + ART) && places.some(p => p >= at + SHOW && p < at + VIEW - SHOW)) return at;
      let best = -1, bd = 1e9;
      for (const d of displays) for (const p of places) {
        const lo = Math.max(0, d[3] + ART - VIEW, p - VIEW + KEEP + 1), hi = Math.min(FOOT, d[1] - ART, p - KEEP), t = at < lo ? lo : at > hi ? hi : at;
        if (lo <= hi && Math.abs(t - at) < bd) { bd = Math.abs(t - at); best = t; }
      }
      return best;
    }
  }

  /* A DISPLAY'S 64 x 24 dots, a level 0 to 3 each. A font is {character: "row/row/..." of 0 and 1}. */
  class Dots {
    constructor() { this.d = new Uint8Array(1536); }
    clear() { this.d.fill(0); }
    put(x, y, v) { if (x >= 0 && x < 64 && y >= 0 && y < 24) this.d[y * 64 + x] = v; }
    box(x, y, w, h, v) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) this.put(i, j, v); }
    pic(rows, x, y) { rows.forEach((r, j) => { for (let i = 0; i < r.length; i++) if (r[i] !== ".") this.put(x + i, y + j, +r[i]); }); }
    text(font, s, x, y, v) { for (const ch of s) { const g = (font[ch] || font[" "]).split("/"); g.forEach((r, j) => { for (let i = 0; i < r.length; i++) if (r[i] === "1") this.put(x + i, y + j, v); }); x += g[0].length + 1; } }
    on(buf, boxes, first) {                        // onto the table's picture: a dot is 2 x 2 pixels, a level five shades
      for (const b of boxes) for (let y = 0; y < 48; y++) { const r = (y >> 1) * 64, o = (b[1] + y) * W + b[0]; for (let x = 0; x < 128; x++) buf[o + x] = first + 5 * this.d[r + (x >> 1)]; }
    }
  }
  root.FlipKit = {W, H, VIEW, line, commas, b64, inflate, Rolling, Camera, Dots};
})(typeof window !== "undefined" ? window : globalThis);
