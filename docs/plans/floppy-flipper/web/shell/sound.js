/* THE SOUND of every table: the game's own sequencer over a table's own bank and songs, an OPL2 and a square wave.
 *
 *   Seq    tools/ffmusic.py's Seq, ported; a song with an order table a fitting (ESCAPEMENT's, 640K's); and with a bank
 *          of version 3 (640K's) kmusic.py's KSeq: the fittings' instruments and the hang. `webcheck.js sound` plays the same calls through both and compares every register and every tone.
 *   Chip   what the AdLib is sent: what changed, eight registers a frame.
 *   Opl2   the chip: nine two-operator voices from its log-sine and exponent tables, its envelope rates and its
 *          49,716 Hz. No vibrato, tremolo or rhythm mode: no bank uses one.
 *   Engine one frame of the sequencer every refresh of the VGA (70 a second), its output put to the chip or the
 *          speaker, and the samples.
 *
 * It is ../../k640/page/ksound.js, made to take any table's bank. All of it is inside ONE function with no names from
 * outside, because the page hands its text to an AudioWorklet.
 */
function FlipSoundLib() {
  "use strict";
  const PIT = 1193182, SUB = 21845, PERIOD = 17025, MAXT = 8, CAP = 8;
  const HTOP = [], FTOP = [];
  for (let k = 0; k < 12; k++) {
    HTOP.push(Math.floor(440 * Math.pow(2, (96 + k - 69) / 12) + 0.5));
    FTOP.push(Math.floor(440 * Math.pow(2, (60 + k - 69) / 12) * 65536 / 49716 + 0.5));
  }
  const clampP = p => Math.max(12 * 256, Math.min(127 * 256 - 1, p));
  function pitchHz(p) {
    const n = p >> 8, fr = p & 255, o = Math.floor(n / 12), k = n % 12;
    let h = HTOP[k];
    if (fr) h += (((k < 11 ? HTOP[k + 1] : HTOP[0] * 2) - h) * fr) >> 8;
    h = o < 8 ? ((h >> (7 - o)) + 1) >> 1 : h << (o - 8);
    return Math.max(19, Math.min(20000, h));
  }
  function pitchOpl(p) {
    const n = p >> 8, fr = p & 255, o = Math.floor(n / 12), k = n % 12;
    let f = FTOP[k], b = o - 1;
    if (fr) f += (((k < 11 ? FTOP[k + 1] : FTOP[0] * 2) - f) * fr) >> 8;
    if (b < 0) { f >>= 1; b = 0; } else if (b > 7) { f = Math.min(1023, f << (b - 7)); b = 7; }
    return [f & 255, (b << 2) | (f >> 8)];
  }
  const s8 = v => v & 0x80 ? v - 256 : v, u16 = (p, o) => p[o] | (p[o + 1] << 8);
  const VOICES = [[0], [1], [2, 3, 4], [5]];
  const newVoice = irec => ({on: 0, keyed: 0, retrig: 0, note: 0, gate: 0, inst: 0, vol: 12, mpos: 0, age: 0, keys: 0, pitch: 0, irec: irec || 0});

  class Seq {
    constructor(snd, arm) {
      this.p = snd; this.s = null; this.arm = arm; this.spk = arm === "spk";
      this.v = []; for (let i = 0; i < 6; i++) this.v.push(newVoice());
      this.fx = {ptr: 0, left: 0, pitch: 0, slide: 0, vol: 0, decay: 0, jit: 0, trans: 0, boost: 0, prio: 0, inst: 0, retrig: 0, out: 0, segn: 0, rest: false, svol: 0};
      this.lfsr = 0xACE1; this.spkPit = 0; this.spkTok = 0; this.dirty = 0xFF; this.acc = 0; this.t = 0; this.live = false; this.ord = 0;
      this.stg = 0; this.cseg = null; this.cord = 0; this.hseg = null; this.hord = 0; this.pend = null; this.paused = false;
      this.fits = snd[2] >= 3; this.fit = this.fitn = 0; this.hung = 0; this.forced = false; this.flags = 0;
    }
    restart(o) {
      const s = this.s;
      for (let i = 0; i < 6; i++) this.v[i] = newVoice(this.v[i].irec);
      this.dirty |= 0x3F; this.live = false;
      if (!s) return;
      this.live = true; this.t = 0; this.glen = s[3]; this.groove = [s[4], s[5], s[6], s[7]]; this.rows = s[8];
      this.olen = s[9]; this.loop = s[10]; this.flags = s[11]; this.ooff = u16(s, 12); this.poff = u16(s, 14); this.soff = u16(s, 16);
      this.ord = o < this.olen ? o : 0; this.row = 0; this.gi = 0; this.rtick = 0;
      this.cptr = [0, 0, 0, 0]; this.cwait = [0, 0, 0, 0]; this.cinst = [s[18], s[19], s[20], s[21]]; this.cvol = [12, 12, 12, 12];
      this.cshape = [0, 0, 0, 0]; this.cslur = [0, 0, 0, 0]; this.started = false;
    }
    song(sp) { this.s = sp; this.stg = 0; this.pend = null; this.restart(0); }
    nextOrd() { if (!this.live) return 0; const n = this.ord + 1; return n >= this.olen ? this.loop : n; }
    cut(sp, fl) {                                  // 1 at the bar, 2 hold the song being left
      if (this.stg) {
        if (fl & 2) { this.hseg = this.cseg; this.hord = this.cord; }
        this.cseg = sp; this.cord = 0;
        if (!(fl & 1)) { this.stg = 0; this.s = this.cseg; this.restart(this.cord); }
        return;
      }
      if (fl & 1 && this.live) { this.pend = [sp, 0, fl]; return; }
      if (fl & 2) { this.hseg = this.s; this.hord = this.nextOrd(); }
      this.s = sp; this.pend = null; this.restart(0);
    }
    back(fl) {
      const o = fl & 4 ? 0 : this.hord;
      if (this.stg) {
        this.cseg = this.hseg; this.cord = o;
        if (!(fl & 1)) { this.stg = 0; this.s = this.cseg; this.restart(this.cord); }
        return;
      }
      if (fl & 1 && this.live) { this.pend = [this.hseg, o, 0]; return; }
      this.s = this.hseg; this.pend = null; this.restart(o);
    }
    sting(sp) {
      if (!this.stg) {
        if (this.pend) {
          const [sp2, o2, fl] = this.pend;
          if (fl & 2) { this.hseg = this.s; this.hord = this.nextOrd(); }
          this.cseg = sp2; this.cord = o2; this.pend = null;
        } else { this.cseg = this.s; this.cord = this.nextOrd(); }
      }
      this.stg = 1; this.s = sp; this.restart(0);
    }
    hang(sub) {                                    // HLT: the clock stands, the lead stuck on its note
      if (this.stg || !this.live) return;
      this.hung = sub;
      const l = this.v[0];
      if (!l.on && l.note) { l.on = 1; l.retrig = 1; this.forced = true; l.pitch = l.note << 8; this.dirty |= 1; }
    }
    loadPattern() {
      const s = this.s, f = this.fitn = this.fit, fitted = this.flags & 4;       // which dress is read here, at a bar line (640K: which SOUND card)
      const o = this.ooff + 4 * this.ord + (fitted ? 4 * f * this.olen : 0), mask = this.fits ? this.p[16 + 4 * f + 3] : 15;
      for (let c = 0; c < 4; c++) {
        const ph = s[o + c];
        this.cptr[c] = ph === 0xFF ? 0 : u16(s, this.poff + 2 * ph);
        this.cwait[c] = 0; this.cinst[c] = s[18 + c]; this.cvol[c] = 12; this.cshape[c] = 0; this.cslur[c] = 0;
        if (!fitted && !(mask >> c & 1)) this.cptr[c] = 0;
      }
    }
    read(c) {
      const s = this.s;
      for (;;) {
        const p = this.cptr[c];
        if (!p) { this.cwait[c] = 255; return; }
        const b = s[p];
        if (b === 0xFF) { this.cwait[c] = 255; return; }
        if (b === 0) { this.cwait[c] = s[p + 1]; this.cptr[c] = p + 2; return; }
        if (b < 0x80) { this.cwait[c] = s[p + 1]; this.key(c, b, s[p + 2]); this.cptr[c] = p + 3; return; }
        this.cptr[c] = p + 1;
        const hi = b & 0xE0;
        if (hi === 0x80) this.cinst[c] = b & 0x1F;
        else if (hi === 0xA0) this.cshape[c] = b & 0x1F;
        else if ((b & 0xF0) === 0xC0) this.cvol[c] = b & 15;
        else if (b === 0xD0) this.cslur[c] = 1;
      }
    }
    key(c, note, gate) {
      if (c === 3 || !this.fits) return this.key0(c, note, gate);
      const i = this.cinst[c];
      let x = this.p[16 + 4 * this.fitn + c];
      if (c === 0) x = x & 0x80 ? x & 0x7F : i < 9 ? i + x : i;
      this.cinst[c] = x; this.key0(c, note, gate); this.cinst[c] = i;
    }
    key0(c, note, gate) {
      if (c === 2 && this.spk) { this.cslur[c] = 0; return; }
      const notes = [note];
      if (c === 2) { const sh = this.soff + 2 * this.cshape[c]; for (let k = 0; k < 2; k++) { const iv = this.s[sh + k]; notes.push(iv ? note + iv : 0); } }
      const slur = this.cslur[c]; this.cslur[c] = 0;
      VOICES[c].forEach((vi, k) => {
        if (k >= notes.length) return;
        const vo = this.v[vi], n = notes[k];
        if (!n) { if (vo.on) this.dirty |= 1 << vi; vo.on = 0; vo.keyed = 0; return; }
        this.dirty |= 1 << vi;
        vo.keys = (vo.keys + 1) & 255; vo.inst = this.cinst[c]; vo.irec = this.irec(vo.inst); vo.vol = this.cvol[c]; vo.note = n; vo.gate = gate; vo.keyed = 1;
        if (slur && vo.on) return;
        vo.on = 1; vo.retrig = 1; vo.mpos = 0; vo.age = 0;
      });
    }
    swapped(o) { this.restart(o); if (this.live) { this.t = 1; this.musicTick(); } }
    irec(i) { return u16(this.p, 8) + 16 * i; }
    musicTick() {
      if (!this.started) { this.started = true; this.loadPattern(); }
      if (this.rtick === 0) {
        if (this.row === this.rows) {
          let nxt = this.ord + 1;
          if (nxt >= this.olen) {
            if (this.stg) { this.stg = 0; this.s = this.cseg; return this.swapped(this.cord); }
            nxt = this.loop;
          }
          if (this.pend) {
            const [sp, o, fl] = this.pend;
            if (fl & 2) { this.hseg = this.s; this.hord = nxt; }
            this.s = sp; this.pend = null;
            return this.swapped(o);
          }
          this.row = 0; this.ord = nxt; this.loadPattern();
        }
        for (let c = 0; c < 4; c++) { if (this.cwait[c] === 0) this.read(c); if (this.cwait[c] !== 255) this.cwait[c]--; }
        this.rtick = this.groove[this.gi];
        if (++this.gi === this.glen) this.gi = 0;
        this.row++;
      }
      this.rtick--;
      for (let vi = 0; vi < 6; vi++) {
        const vo = this.v[vi];
        if (!vo.on) { if (vo.age < 255) vo.age++; continue; }
        if (vo.keyed) vo.keyed = 0;
        else if (--vo.gate === 0) { vo.on = 0; vo.age = 0; this.dirty |= 1 << vi; continue; }
        const r = vo.irec;
        let p = vo.note << 8, mac = this.p[r + 11];
        if (mac !== 0xFF && !(this.p[r + 14] & 0x20 && !this.spk)) {
          mac += u16(this.p, 14);
          const ln = this.p[mac], lp = this.p[mac + 1];
          p += s8(this.p[mac + 2 + vo.mpos]) * 256;
          if (++vo.mpos === ln) vo.mpos = lp < ln ? lp : ln - 1;
        }
        if (vo.age < 255) vo.age++;
        p = clampP(p);
        if (p !== vo.pitch) this.dirty |= 1 << vi;
        vo.pitch = p;
      }
    }
    rand() { const b = this.lfsr & 1; this.lfsr >>= 1; if (b) this.lfsr ^= 0xB400; return this.lfsr & 255; }
    trigger(n, strength = 0) {
      const p = this.p;
      n = p[u16(p, 12) + 2 * n + (this.spk ? 1 : 0)];
      if (this.paused || n === 0xFF) return false;
      const rec = u16(p, u16(p, 10) + 2 * n), f = this.fx, p0 = p[rec + 1], sens = p[rec + 2], tr = sens >= 16 ? 0 : Math.min(7, strength >> sens);
      if (f.ptr && f.prio > p0) return false;
      f.ptr = rec + 3; f.left = 0; f.prio = p0; f.inst = p[rec]; f.trans = tr; f.boost = tr >> 1; f.out = 0;
      return true;
    }
    fxTick() {
      const f = this.fx, p = this.p;
      if (!f.ptr) return;
      this.dirty |= 0x40;
      if (f.left === 0) {
        const t = p[f.ptr];
        if (t === 0) { f.ptr = 0; f.out = 0; return; }
        const note = p[f.ptr + 1];
        f.left = t;
        if (note & 0x7F) { f.pitch = (note & 0x7F) + f.trans << 8; if (!(note & 0x80)) f.retrig = 1; }
        f.slide = s8(p[f.ptr + 2]) * 16; f.svol = Math.min(15, p[f.ptr + 3] + f.boost); f.vol = f.svol << 4; f.decay = p[f.ptr + 4]; f.jit = p[f.ptr + 5];
        f.rest = !(note & 0x7F); f.segn = (f.segn + 1) & 255; f.ptr += 6;
      }
      if (f.rest || f.vol < 16) f.out = 0;
      else { let q = f.pitch; if (f.jit) q += ((this.rand() & f.jit) - (f.jit >> 1)) * 16; f.out = clampP(q); }
      f.pitch = clampP(f.pitch + f.slide); f.vol = Math.max(0, f.vol - f.decay); f.left--;
    }
    step() {
      if (this.hung) {
        this.fxTick();
        if (--this.hung === 0 && this.forced) { this.forced = false; this.v[0].on = 0; this.v[0].age = 0; this.dirty |= 1; }
        return;
      }
      if (this.live) { this.t++; this.musicTick(); }
      this.fxTick();
    }
    frame(pit) {
      if (this.paused) return;
      let a = this.acc + pit, n = 0;
      while (a >= SUB) { a -= SUB; if (++n === MAXT) { a = 0; break; } }
      this.acc = a;
      while (n--) this.step();
    }
    choice() {
      const f = this.fx, l = this.v[0], d = this.v[5], b = this.v[1];
      if (this.hung && !f.ptr) return [l.pitch, this.hung, 0x500];
      if (f.ptr) return f.out ? [f.out, f.left + 1, 0x100 | f.segn] : [0, 0, 0];
      if (!this.live) return [0, 0, 0];
      if (d.on) {
        const spk = this.p[d.irec + 15] & 0x7F;
        if (spk && d.age <= spk && !(this.flags & 2 && l.on && d.age < l.age && this.p[l.irec + 14] & 0x10)) return [d.pitch, spk - d.age + 1, 0x200 | d.keys];
      }
      if (l.on) return [l.pitch, l.gate, 0x300 | l.keys];
      if (this.flags & 1 && b.on && l.age >= 2) return [b.pitch, b.gate, 0x400 | b.keys];
      return [0, 0, 0];
    }
    spkOut() {                                     // null: nothing sent; else [Hz, system ticks]
      const [p, left, tok] = this.choice();
      if (p === this.spkPit && (p === 0 || tok === this.spkTok)) return null;
      this.spkPit = p; this.spkTok = tok;
      const hz = p ? pitchHz(p) : 0;
      return [hz, hz ? Math.floor((left + 2) / 3) + 1 : 0];
    }
  }

  const SLOT = [0, 1, 2, 8, 9, 10, 16, 17, 18], OPREG = [0x20, 0x40, 0x60, 0x80, 0xE0];
  const ORDER = [[6, 0x40], [0, 1], [5, 0x20], [1, 2], [2, 4], [3, 8], [4, 0x10]];
  class Chip {                                     // the guest's AdLib arm: what changed, eight registers a frame
    constructor(q) { this.q = q; this.have = []; for (let i = 0; i < 8; i++) this.have.push({pitch: 0xFFFF, tl: 0xFF, a0: 0xFF, b0: 0, inst: 0xFF, ppid: 0xFF, ppos: 0}); }
    patch(c, ir) {
      const p = this.q.p, s = SLOT[c], out = [];
      for (let k = 0; k < 5; k++) out.push([OPREG[k] + s, p[ir + k]]);
      for (let k = 0; k < 5; k++) out.push([OPREG[k] + s + 3, p[ir + 5 + k] | (k === 0 && p[ir + 14] & 15 ? 0x40 : 0)]);
      out.push([0xC0 + c, p[ir + 10]]);
      return out;
    }
    voice(v, batch) {
      const q = this.q;
      let src, on, pitch, ir, vol, c;
      if (v >= 6) { src = q.fx; on = src.ptr && src.out ? 1 : 0; pitch = src.out; ir = q.irec(src.inst); vol = src.svol; c = 7; }
      else { src = q.v[v]; on = src.on; pitch = src.pitch; ir = src.irec; c = v; vol = src.vol; if (c === 5 && ir && q.p[ir + 15] & 0x80) c = 6; }
      const h = this.have[c];
      if (on) {
        const pid = q.p[ir + 12];
        if (pid !== h.inst) {
          if (pid !== h.ppid) { h.ppid = pid; h.ppos = 0; }
          const n = Math.min(CAP - batch.length, 11 - h.ppos), pp = this.patch(c, ir);
          for (let k = 0; k < n; k++) batch.push(pp[h.ppos + k]);
          h.ppos += n;
          if (h.ppos < 11) return true;
          h.inst = h.ppid; h.tl = 0xFF; h.ppid = 0xFF;
        }
      }
      if (batch.length > CAP - 4) return true;
      if (!on) { if (h.b0 & 0x20) { h.b0 &= 0xDF; batch.push([0xB0 + c, h.b0]); } return false; }
      const car = q.p[ir + 6], tl = Math.min(63, (car & 0x3F) + (15 - vol) * 2) | (car & 0xC0);
      if (src.retrig && h.b0 & 0x20) { h.b0 &= 0xDF; batch.push([0xB0 + c, h.b0]); }
      let a0 = h.a0, b0 = h.b0 | 0x20;
      if (pitch !== h.pitch) { h.pitch = pitch; [a0, b0] = pitchOpl(pitch); b0 |= 0x20; if (a0 !== h.a0) { h.a0 = a0; batch.push([0xA0 + c, a0]); } }
      if (tl !== h.tl) { h.tl = tl; batch.push([0x43 + SLOT[c], tl]); }
      if (b0 !== h.b0) { h.b0 = b0; batch.push([0xB0 + c, b0]); }
      src.retrig = 0;
      return false;
    }
    frame() {
      const q = this.q, batch = [];
      if (q.dirty & 0x7F) for (const [v, bit] of ORDER) { if (!(q.dirty & bit)) continue; if (this.voice(v, batch)) break; q.dirty &= ~bit; }
      return batch;
    }
  }

  // ---- the chip --------------------------------------------------------------------------------------------------
  const LOGSIN = new Uint16Array(256), EXP = new Uint16Array(256);
  for (let i = 0; i < 256; i++) { LOGSIN[i] = Math.round(-Math.log2(Math.sin((i + 0.5) * Math.PI / 512)) * 256); EXP[i] = Math.round((Math.pow(2, (255 - i) / 256) - 1) * 1024) + 1024; }
  const MUL = [1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 20, 24, 24, 30, 30], INC = [[0, 0, 0, 0], [1, 0, 0, 0], [1, 0, 1, 0], [1, 1, 1, 0]];
  const KSL = [0, 32, 40, 45, 48, 51, 53, 55, 56, 58, 59, 60, 61, 62, 63, 64];
  class Opl2 {
    constructor() {
      this.op = []; for (let i = 0; i < 18; i++) this.op.push({mul: 2, ksr: 0, egt: 0, tl: 0, ksl: 0, ar: 0, dr: 0, sl: 0, rr: 0, ws: 0, ph: 0, eg: 511, st: 3, key: 0, out: 0, prev: 0, kslv: 0});
      this.ch = []; for (let i = 0; i < 9; i++) this.ch.push({f: 0, b: 0, fb: 0, con: 0, on: 0});
      this.timer = 0; this.sub = 0; this.quiet = 0;
      this.map = {}; SLOT.forEach((s, c) => { this.map[s] = c * 2; this.map[s + 3] = c * 2 + 1; });
    }
    write(r, v) {
      const g = r & 0xF0;
      this.quiet = 0;
      if (r >= 0xA0 && r <= 0xA8) { const c = this.ch[r - 0xA0]; c.f = c.f & 0x300 | v; this.scale(r - 0xA0); return; }
      if (r >= 0xB0 && r <= 0xB8) {
        const n = r - 0xB0, c = this.ch[n], on = v >> 5 & 1;
        c.f = c.f & 255 | (v & 3) << 8; c.b = v >> 2 & 7; this.scale(n);
        if (on !== c.on) { c.on = on; for (const o of [this.op[n * 2], this.op[n * 2 + 1]]) { o.key = on; if (on) { o.st = 0; o.ph = 0; if (this.rate(o, c, o.ar) >= 60) o.eg = 0; } else o.st = 3; } }
        return;
      }
      if (r >= 0xC0 && r <= 0xC8) { const c = this.ch[r - 0xC0]; c.fb = v >> 1 & 7; c.con = v & 1; return; }
      const h = r >= 0xE0 ? 0xE0 : g & 0xE0, o = this.op[this.map[r - h]];
      if (!o) return;
      if (h === 0x20) { o.mul = MUL[v & 15]; o.ksr = v >> 4 & 1; o.egt = v >> 5 & 1; }
      else if (h === 0x40) { o.tl = v & 63; o.ksl = [0, 1, 2, 0][v >> 6]; o.kon = v >> 6 ? 1 : 0; this.scale(this.map[r - h] >> 1); }
      else if (h === 0x60) { o.ar = v >> 4; o.dr = v & 15; }
      else if (h === 0x80) { o.sl = v >> 4 === 15 ? 31 : v >> 4; o.rr = v & 15; }
      else if (h === 0xE0) o.ws = v & 3;
    }
    scale(n) {
      const c = this.ch[n], k = Math.max(0, (KSL[c.f >> 6] << 2) - ((8 - c.b) << 5));
      for (const o of [this.op[n * 2], this.op[n * 2 + 1]]) o.kslv = o.kon ? k >> o.ksl : 0;
    }
    rate(o, c, r) { if (!r) return 0; const ks = (c.b << 1 | c.f >> 9) >> (o.ksr ? 0 : 2); return Math.min(63, r * 4 + ks); }
    env(o, c, zeros) {                             // one sample of an operator's envelope: 0 loud .. 511 silent
      const reg = o.st === 0 ? o.ar : o.st === 1 ? o.dr : o.st === 2 ? (o.egt ? 0 : o.rr) : o.rr;
      const rt = this.rate(o, c, reg);
      let sh = 0;
      if (rt) {
        const hi = rt >> 2, lo = rt & 3;
        if (hi < 12) { if (this.sub) { const e = hi + zeros; sh = e === 12 ? 1 : e === 13 ? lo >> 1 : e === 14 ? lo & 1 : 0; } }
        else { sh = (hi & 3) + INC[lo][this.timer & 3]; if (sh & 4) sh = 3; if (!sh) sh = this.sub; }
      }
      if (o.st === 0) {
        if (o.eg === 0) o.st = 1;
        else if (o.key && sh > 0 && rt < 60) o.eg = Math.max(0, o.eg + (~o.eg >> (4 - sh)));
        else if (rt >= 60) o.eg = 0;
      } else if (o.st === 1 && o.eg >> 4 >= o.sl) o.st = 2;
      else if (sh > 0) o.eg = o.eg >= 0x1F8 ? 511 : Math.min(511, o.eg + (1 << (sh - 1)));
    }
    wave(o, mod) {
      const ph = (o.ph >> 9) + mod & 1023;
      let neg = ph & 512, l;
      if (o.ws === 1 && neg || o.ws === 3 && ph & 256) return 0;
      if (o.ws > 1) neg = 0;
      l = LOGSIN[ph & 256 ? 255 - (ph & 255) : ph & 255] + (Math.min(511, o.eg + (o.tl << 2) + o.kslv) << 3);
      if (l > 0x1FFF) return 0;
      const v = EXP[l & 255] << 1 >> (l >> 8);
      return neg ? -v : v;
    }
    sample() {
      let mix = 0, z = 1, live = 0;
      // the envelope clock: how many low zeros the count has, on every other sample
      if (this.sub) { let t = this.eg = (this.eg || 0) + 1 & 0x1FFF; z = 1; if (!t) z = 0; else while (!(t & 1)) { t >>= 1; z++; } }
      this.timer = this.timer + 1 & 0xFFFF;
      for (let n = 0; n < 9; n++) {
        const c = this.ch[n], m = this.op[n * 2], a = this.op[n * 2 + 1];
        if (a.eg === 511 && !c.on && (!c.con || m.eg === 511)) continue;
        live = 1;
        const inc = (c.f << c.b) >> 1;
        const fb = c.fb ? m.out + m.prev >> 9 - c.fb : 0;
        m.prev = m.out; m.out = this.wave(m, fb);
        mix += c.con ? m.out + this.wave(a, 0) : this.wave(a, m.out);
        this.env(m, c, z); this.env(a, c, z);
        m.ph = m.ph + (inc * m.mul >> 1) & 0x7FFFF; a.ph = a.ph + (inc * a.mul >> 1) & 0x7FFFF;
      }
      this.sub ^= 1;
      this.quiet = live ? 0 : this.quiet + 1;
      return mix / 32768;
    }
  }

  class Engine {
    constructor(rate, data) {                      // data: {snd: the bank's bytes, songs: {name: bytes}}
      this.rate = rate; this.songs = data.songs; this.q = new Seq(data.snd, "fm"); this.chip = new Chip(this.q); this.opl = new Opl2();
      [0x21, 0x28, 0xF0, 7, 0, 0x21, 0, 0xF0, 7, 1].forEach((v, k) => { for (let c = 0; c < 9; c++) this.opl.write(OPREG[k % 5] + SLOT[c] + (k > 4 ? 3 : 0), v); });
      this.gain = {fm: 1.7, spk: 0.09}; this.next = 0; this.pos = 0; this.a = 0; this.b = 0; this.hz = 0; this.until = 0; this.ph = 0; this.lp = 0; this.on = true; this.log = null; this.late = -1;
      this.tell = null; this.said = "";                         // (for a table whose picture goes with its music: where the song is)
    }
    op(m) {
      const q = this.q, s = this.songs, k = m[0];
      if (k === "fx") q.trigger(m[1], m[2]);
      else if (k === "fxlate") this.late = m[1];               // a part's notes: when what earned it has been heard
      else if (k === "song") { q.hung = 0; if (m[2] !== undefined) q.fit = m[2]; q.song(s[m[1]] || null); }     // (no name: silence)
      else if (k === "cut") { if (m[3] !== undefined) q.fit = m[3]; q.cut(s[m[1]], m[2]); }       // its fitting comes with it: a bar between the two would be read out of a table that is not there
      else if (k === "back") q.back(m[1]);
      else if (k === "sting") q.sting(s[m[1]]);
      else if (k === "fit") q.fit = m[1];
      else if (k === "hang") q.hang(m[1]);
      else if (k === "on") this.on = m[1];
      else if (k === "pause") { q.paused = m[1]; if (m[1]) this.hush(); else { q.dirty |= 0x7F; for (const v of q.v) if (v.on) v.retrig = 1; q.spkPit = 0; } }
      else if (k === "arm" && m[1] !== q.arm) {                  // the other card: this one's keys up, the tune where it is
        this.hush(); q.arm = m[1]; q.spk = m[1] === "spk"; q.fx.ptr = 0; q.fx.out = 0; q.dirty |= 0x7F; q.spkPit = 0;
        for (const v of q.v) { v.mpos = 0; if (v.on) v.retrig = 1; }
      }
    }
    hush() { for (let c = 0; c < 8; c++) { const h = this.chip.have[c]; if (h.b0 & 0x20) { h.b0 &= 0xDF; this.opl.write(0xB0 + c, h.b0); } } this.hz = 0; this.q.spkPit = 0; }
    tick() {
      const q = this.q;
      if (this.late >= 0 && !q.fx.ptr && !q.paused) { q.trigger(this.late); this.late = -1; }
      q.frame(PERIOD);
      if (this.tell) this.where();
      if (q.paused) return;
      if (q.spk) { const a = q.spkOut(); if (a) { this.hz = a[0] ? PIT / Math.floor(PIT / a[0]) : 0; this.until = this.pos + a[1] * 65536 / PIT * this.rate; } if (this.log) this.log.push(a); }
      else { const b = this.chip.frame(); for (const [r, v] of b) this.opl.write(r, v); if (this.log) this.log.push(b); }
    }
    where() {                                      // [the song, its dress, the order row, rows gone]: each eighth row, and when a song begins, stops, or a sting lies over it
      const q = this.q, on = q.live && !q.stg && !q.paused && q.row, w = on ? [Object.keys(this.songs).find(n => this.songs[n] === q.s), q.fitn, q.ord] : [], k = w.join() + (on ? "," + (q.row - 1 >> 3) : "");
      if (k !== this.said) { this.said = k; this.tell(on ? [...w, q.row - 1 + q.acc / SUB] : null); }
    }
    render(out) {
      const o = this.opl, st = 49716 / this.rate, step = this.rate * PERIOD / PIT;
      for (let i = 0; i < out.length; i++) {
        if (this.pos >= this.next) { this.next += step; this.tick(); }
        this.pos++;
        let y = 0;
        if (o.quiet < 64) {
          this.frac = (this.frac || 0) + st;
          while (this.frac >= 1) { this.frac -= 1; this.a = this.b; this.b = o.sample(); }
          y = (this.a + (this.b - this.a) * this.frac) * this.gain.fm;
        }
        let q = 0;
        if (this.hz && this.pos < this.until) { this.ph += this.hz / this.rate; this.ph -= Math.floor(this.ph); q = this.ph < 0.5 ? 1 : -1; }
        this.lp += (q - this.lp) * 0.35;
        y += this.lp * this.gain.spk;
        out[i] = !this.on ? 0 : y > 0.95 ? 0.95 : y < -0.95 ? -0.95 : y;
      }
    }
  }
  return {Seq, Chip, Opl2, Engine};
}
if (typeof module !== "undefined" && module.exports) module.exports = {FlipSoundLib};
