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

  /* `new Camera(h)` for a table h lines high, if that is not H.
   * THE CAMERA the owner chose, DEAD ZONE (../sim/CAMERA.md), its lines a frame at 35 a second turned into lines a sixtieth,
   * and CLIPS-RULE.md's framing of a display. `at` is the view's top line. */
  const F = 35 / 60, CHASE = 24, ART = 6, KEEP = 28, SHOW = 8;
  class Camera {
    constructor(h = H) { this.foot = h - VIEW; this.at = this.foot; this.dir = 0; this.n = 0; this.moved = -99; this.owed = 0; }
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
    held(l) { const on = l - this.at; this.to(Math.max(0, Math.min(this.foot, on < 50 ? l - 50 : on > 150 ? l - 150 : this.at))); }     // no ball in play: the line it is on, or will be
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
      const c = Math.max(0, Math.min(this.foot, at + step));
      if (c !== at) { this.dir = Math.sign(c - at); this.moved = this.n; }
      this.at = l < c - 40 || l >= c + VIEW + 40 ? Math.max(0, Math.min(this.foot, l - 100)) : c;
    }
    /* where the view goes so that a display ([x0, y0, x1, y1] each) is whole in it beside one of the lines the ball is, or
     * will be, on. -1: they cannot share a view */
    frame(displays, places) {
      const at = this.at;
      if (displays.some(d => at <= d[1] - ART && at + VIEW >= d[3] + ART) && places.some(p => p >= at + SHOW && p < at + VIEW - SHOW)) return at;
      let best = -1, bd = 1e9;
      for (const d of displays) for (const p of places) {
        const lo = Math.max(0, d[3] + ART - VIEW, p - VIEW + KEEP + 1), hi = Math.min(this.foot, d[1] - ART, p - KEEP), t = at < lo ? lo : at > hi ? hi : at;
        if (lo <= hi && Math.abs(t - at) < bd) { bd = Math.abs(t - at); best = t; }
      }
      return best;
    }
  }

  /* A DISPLAY'S 64 x 24 dots, a level 0 to 3 each. A font is {character: "row/row/..." of 0 and 1}. */
  /* A LINE IN THE MIDDLE (FLIPPER-SPEC 107): the first dot of `n` letters of `pitch` dots, the last of them a gap - as many dots free
   * on one side as on the other but for one, on the even dot of two as near. Every table's, and the game's own rule (tools/ffdmd.py). */
  const middle = (n, pitch) => { const x = Math.max(0, 65 - n * pitch >> 1); return x + x % 2; };
  const FRAME = {score: 1, top: 2, rule: 9, a: 11, b: 17, clock: 23};      // the rows of a page with a score, every table's
  class Dots {
    constructor() { this.d = new Uint8Array(1536); }
    clear() { this.d.fill(0); }
    put(x, y, v) { if (x >= 0 && x < 64 && y >= 0 && y < 24) this.d[y * 64 + x] = v; }
    box(x, y, w, h, v) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) this.put(i, j, v); }
    pic(rows, x, y) { rows.forEach((r, j) => { for (let i = 0; i < r.length; i++) if (r[i] !== ".") this.put(x + i, y + j, +r[i]); }); }
    text(font, s, x, y, v) { for (const ch of s) { const g = (font[ch] || font[" "]).split("/"); g.forEach((r, j) => { for (let i = 0; i < r.length; i++) if (r[i] === "1") this.put(x + i, y + j, v); }); x += g[0].length + 1; } }
    /* a page of words as a table's clips' tool writes them (../esc/clips/ECLIPS.md): `fonts` and `sprites` by their names, `v`
     * the figures, `lit` the lamps' half of a blink. It returns the words too wide for the display, if any */
    page(P, fonts, sprites, v, lit) {
      const wide = [], frame = (x, y, w, h, c) => { this.box(x, y, w, 1, c); this.box(x, y + h - 1, w, 1, c); this.box(x, y, 1, h, c); this.box(x + w - 1, y, 1, h, c); };
      this.clear();
      for (const e of P.elements) {
        if (e.blink === (lit ? "off" : "on")) continue;
        const L = e.level === undefined ? 3 : e.level;
        if (e.op === "text") {
          const s = e.s.replace(/{(\w+)}/g, (q, k) => { if (v[k] === undefined) throw Error("the page " + P.name + " has no figure " + k); return v[k]; }), pitch = e.font === "3x5" ? 4 : 6, w = pitch * s.length - 1;
          if (w > 64) wide.push(s);
          this.text(fonts[e.font], s, e.align === "right" ? 63 - w : e.align === "center" ? middle(s.length, pitch) : e.x, e.y, L);
        } else if (e.op === "box") { if (e.upto === undefined || e.step <= v[e.upto]) this.box(e.x, e.y, e.w, e.h, L); }
        else if (e.op === "frame") frame(e.x, e.y, e.w, e.h, L);
        else if (e.op === "sprite") this.pic(sprites[e.name], e.x, e.y);
        else if (e.op === "bar") {
          const [on, off] = e.seg || [e.w, 0];
          let n = Math.round(e.w * Math.min(1, v[e.value] / e.max));
          if (off) n = Math.round(n / (on + off)) * (on + off);
          for (let i = 0; i < e.w; i++) if (i % (on + off) < on) this.box(e.x + i, e.y, 1, e.h, i < n ? L : e.ground);
        } else throw Error("a page's element " + e.op);
      }
      return wide;
    }
    on(buf, boxes, first) {                        // onto the table's picture: a dot is 2 x 2 pixels, a level five shades
      for (const b of boxes) for (let y = 0; y < 48; y++) { const r = (y >> 1) * 64, o = (b[1] + y) * W + b[0]; for (let x = 0; x < 128; x++) buf[o + x] = first + 5 * this.d[r + (x >> 1)]; }
    }
  }

  // ---- what the game's own tools pack: the lamp show between games, and the help pages ---------------------------------
  const codes = s => Array.from(s, c => ({"←": 128, "→": 129, "↑": 130, "↓": 131})[c] || c.charCodeAt(0));
  function lampShow(s) {                           // ../sim/ATTRACT.md, "The bytes"; `pay` = the image a group is first set on
    const b = b64(s), out = [];
    let o = 2;
    if (b[0] !== 1) throw Error("a lamp show of version " + b[0]);
    while (out.length < b[1]) {
      const n = b[o], k = b[o + 3], g = {period: b[o + 1], phase: b[o + 2], pay: b[o + 4], lamps: [...b.subarray(o + 5, o + 5 + n)], steps: []};
      for (let i = 0; i < k; i++) g.steps.push(b[o + 5 + n + i * 2] | b[o + 6 + n + i * 2] << 8);
      o += 5 + n + 2 * k; out.push(g);
    }
    return out;
  }
  /* ../sim/HELP.md, "The bytes", and FLIPPER-SPEC 98.2: with byte 3 = 2 each page has a look of the table's and four entries
   * of its palette. The first page's rows of keys, `from` to `last`, are taken out: helpKeys() puts the page's own there. */
  function helpPages(D, last = 23, from = 10) {
    const b = b64(D.chunk), n = b[1], w = o => b[o] | b[o + 1] << 8, str = o => { const e = b.indexOf(0, o); return [[...b.subarray(o, e)], e + 1]; };
    if (b[0] !== 1) throw Error("help pages of version " + b[0]);
    const d = {colours: [0, 1, 2, 3].map(i => [...b.subarray(4 + 3 * i, 7 + 3 * i)]), looks: b[3] === 2 ? Array.from({length: n}, (q, i) => [...b.subarray(w(4) + 5 * i, w(4) + 5 * i + 5)]) : null,
      glyphs: b.subarray(18 + 2 * n, 18 + 2 * n + 8 * b[2]), font: b64(D.font), foot: str(w(16))[0], titles: D.titles, from, pages: []};
    for (let i = 0; i < n; i++) {
      let o = w(18 + 2 * i);
      const lit = [...b.subarray(o + 1, o + 1 + b[o])], items = [];
      o += 1 + b[o];
      while (b[o]) {
        const k = b[o];
        if (k === 1) { items.push({k, col: b[o + 1], row: b[o + 2], x: b[o + 3] * 8, y: w(o + 4), w: b[o + 6], h: b[o + 7]}); o += 8; }
        else if (k === 2) { items.push({k, x0: b[o + 1] * 4, y0: w(o + 2), x1: b[o + 4] * 4, y1: w(o + 5)}); o += 7; }
        else if (k === 3) { items.push({k, x: b[o + 1] * 8, y: w(o + 2), ch: b[o + 4]}); o += 5; }
        else if (k === 4) { const [s, e] = str(o + 3); items.push({k, col: b[o + 1], row: b[o + 2], s}); o = e; }
        else throw Error("a help page's item " + k);
      }
      d.pages.push({lit, items});
    }
    d.first = d.pages[0].items.filter(it => it.k !== 4 || it.row < from || it.row > last);
    return d;
  }
  /* the first page's keys, `[what, which]` a row from the first of the game's own; the first `marks` of them have their number in the picture */
  function helpKeys(d, keys, marks) {
    const row = (r, i) => [{k: 4, col: 0, row: d.from + i, s: i < marks ? [4, 49 + i, 1, 32, 2] : [32, 32, 2]}, {k: 4, col: 2, row: d.from + i, s: [2, ...codes(r[0])]}, {k: 4, col: 17, row: d.from + i, s: codes(r[1])}];
    d.pages[0].items = d.first.concat(...keys.map(row));
  }
  /* page `n` into `f`, 320 x 200 bytes: the table's picture is `buf`'s, and the page's ground, words, accent and mark are `ink` */
  function helpDraw(d, n, f, buf, ink) {
    const Y0 = 4, cell = (x, y, c, fg, bg) => {
      const g = c >= 128 ? d.glyphs : d.font, o = (c >= 128 ? c - 128 : c - 32) * 8;
      for (let r = 0; r < 8; r++) for (let i = 0; i < 8; i++) if (y + r >= 0 && y + r < VIEW && x + i < W) f[(y + r) * W + x + i] = ink[g[o + r] & 128 >> i ? fg : bg];
    };
    const put = (col, row, s) => {                 // codes 1 to 3 pick a colour, 4 a mark's own: ground on its colour
      let role = 1, x = col, y = row;
      for (const c of s) if (c === 10) { x = col; y++; } else if (c < 8) role = c; else { if (c !== 32) cell(x * 8, Y0 + y * 8, c, role === 4 ? 0 : role, role === 4 ? 3 : 0); x++; }
    };
    let ox = 0, oy = 0;
    f.fill(ink[0]);
    for (const it of d.pages[n].items) {
      if (it.k === 1) { ox = it.col * 8 - it.x; oy = Y0 + it.row * 8 - it.y; for (let y = it.y; y < it.y + it.h; y++) f.set(buf.subarray(y * W + it.x, y * W + it.x + it.w * 8), (oy + y) * W + ox + it.x); }
      else if (it.k === 2) for (let c = 0; c < 2; c++) {
        const v = ink[c ? 0 : 3];
        for (let x = it.x0 + c; x < it.x1 - c; x++) f[(oy + it.y0 + c) * W + ox + x] = f[(oy + it.y1 - 1 - c) * W + ox + x] = v;
        for (let y = it.y0 + c; y < it.y1 - c; y++) f[(oy + y) * W + ox + it.x0 + c] = f[(oy + y) * W + ox + it.x1 - 1 - c] = v;
      } else if (it.k === 3) cell(ox + it.x, oy + it.y, it.ch, 0, 3);
      else put(it.col, it.row, it.s);
    }
    put(0, 23, [2, ...d.foot]);
    put(35, 23, [2, ...codes(String(n + 1).padStart(2) + "/" + String(d.pages.length).padEnd(2))]);
  }
  root.FlipKit = {W, H, VIEW, line, commas, b64, inflate, Rolling, Camera, Dots, middle, FRAME, lampShow, helpPages, helpKeys, helpDraw};
})(typeof window !== "undefined" ? window : globalThis);
