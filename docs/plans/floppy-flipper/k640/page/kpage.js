/* 640K in the page: what is seen and heard of the model, and the page's own controls.
 *
 * The rules are ksim.js's and none is written again here. Game steps the model, answers its events (event():
 * every name of DESIGN 6 has a light, a picture or a page of the display, and a sound), and draws. kdom.js is the
 * DOM: keys, touch, buttons, the loop. mkpage.py puts them in one file with the data; kwebcheck.js proves it.
 */
(function (root) {
  "use strict";
  const M = root.K640, EV = M.EV;
  const W = 320, H = 600, VIEW = 200, FPS = 12;
  const V = ["mono", "cga", "ega", "vga"], CARD = {VIDEO: 0, SOUND: 1, MEMORY: 2, DISK: 3, TURBO: 4};
  const OPS = ["NOP", "ADD", "MUL", "JMP", "HLT"], SAY = ["", "DEBUG", "MEMTEST", "BENCHMARK", "RECALC", "SAVER", "BOOT"];
  const LEVEL = [80, 85, 90, 95];
  const line = y => Math.floor(((y >> 2) * 54613) / 65536) >> 6;
  const commas = n => String(n).replace(/\B(?=(\d{3})+$)/g, ",");
  const hex = s => Uint8Array.from(s.match(/../g) || [], h => parseInt(h, 16));
  const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const inflate = async s => new Uint8Array(await new Response(new Blob([b64(s)]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());
  const HOLDS = [M.ST_FREEZE, M.ST_DRIVE, M.ST_BUS];

  // ---- the player at the controls until somebody plays: kchecks.py's Auto, the middling one -------------------------
  class Auto {
    constructor(S, seed, aim) {
      this.S = S; this.r = Math.imul(seed, 2654435761 | 0) >>> 0; this.hold = [0, 0, 0, 0]; this.rest = [0, 0, 0, 0];
      this.thr = [0, 1, 2, 3].map(() => this.rnd(6, 20) * 256); this.aim = aim === undefined ? 60 : aim; this.want = -1; this.wait = 0;
    }
    rnd(a, b) { this.r = (Math.imul(this.r, 1103515245) + 12345) & 0x7FFFFFFF; return a + (this.r >> 8) % (b - a + 1); }
    keys() {
      const S = this.S;
      let k = 0;
      if (S.state !== M.ST_PLAY) {
        if (S.state === M.ST_BUS) {
          if (this.want < 0) { this.want = this.rnd(0, 99) < this.aim && S.lit < 5 ? S.lit : this.rnd(0, 4); this.wait = this.rnd(10, 40); }
          if (this.wait) this.wait--;
          else if (S.bus_lock === 0 && Math.abs(S.x - S.T.slots[this.want]) < 2560) { this.wait = 6; k = M.K_LEFT; }
        } else if (S.state === M.ST_WAIT) {
          if (this.wait === 0) this.wait = this.rnd(60, 160);
          this.wait--;
          if (this.wait === 1) k = M.K_LEFT;
        }
        return k;
      }
      this.want = -1; this.wait = 0;
      if (S.cards[4] && !S.turbo && !S.hot && S.heat === 0 && S.t % 200 === 0) k |= M.K_PLUNGE;
      for (let i = 0; i < 4; i++) {
        const F = S.FL[i];
        if (this.hold[i]) { k |= F.key; if (--this.hold[i] === 0) { this.rest[i] = 12; this.thr[i] = this.rnd(4, 22) * 256; } continue; }
        if (this.rest[i]) { this.rest[i]--; continue; }
        if (S.band === 0) continue;
        const rx = S.x - F.px, ry = S.y - F.py;
        if (Math.abs(rx) > 17920 || Math.abs(ry) > 17920) continue;
        const a = F.rest & 1023, c = S.COS[a], s = S.SIN[a], u = (rx * c + ry * s) >> 14, top = ((ry * c - rx * s) >> 14) * F.dir;
        if (u > 1024 && u < F.len + 1280 && top > 0 && top < F.rb + this.thr[i]) { k |= F.key; this.hold[i] = 28; }
      }
      return k;
    }
  }

  // ---- the ball's roll (FLIPPER-SPEC 6.8): an axis turned by distance / 8, the nearest of 128 frames, blur at speed --
  let POLES = null;
  class Rolling {
    constructor(p) { const n = Math.hypot(...p); this.p = p.map(v => v / n); this.x = null; this.v = 0; this.dir = 0; this.fast = false; this.k = 0; this.l = 0xACE1; this.at = 0; }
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
      for (let i = 0; i < 128; i++) { const q = POLES[i], d = q[0] * p[0] + q[1] * p[1] + q[2] * p[2]; if (d > bd) { bd = d; m = i; } }
      return m;
    }
  }

  /* one colour part of the way to another by HUE, and all of them one way round: blue goes through violet to ember, green through
   * gold. Mixed as light alone, half way was a grey ball. */
  function redden(a, b, j, t, out, o, up) {
    const hsv = (p) => { const r = p[j] / 255, g = p[j + 1] / 255, l = p[j + 2] / 255, x = Math.max(r, g, l), d = x - Math.min(r, g, l); return [d ? (x === r ? ((g - l) / d + 6) % 6 : x === g ? (l - r) / d + 2 : (r - g) / d + 4) : -1, x ? d / x : 0, x]; };
    if (t <= 0 || a === b) { out[o] = a[j]; out[o + 1] = a[j + 1]; out[o + 2] = a[j + 2]; return; }
    const p = hsv(a), q = hsv(b);
    if (p[0] < 0) p[0] = q[0]; if (q[0] < 0) q[0] = p[0];
    let d = q[0] - p[0]; if (d > 3) d -= 6; else if (d < -3) d += 6; if (up && p[0] > 2 && d < 0) d += 6;
    const h = (p[0] + d * t + 6) % 6, s = p[1] + (q[1] - p[1]) * t, v = p[2] + (q[2] - p[2]) * t;
    for (let i = 0; i < 3; i++) { const k = ([5, 3, 1][i] + h) % 6; out[o + i] = 255 * (v - v * s * Math.max(0, Math.min(k, 4 - k, 1))); }
  }

  // ---- what the page draws until the props are made ------------------------------------------------------------------
  const BUG = [["l...l.....l..", ".l..lkkkl..l.", "..lkkrrrkkl..", "ll.krrRrrk.ll", "..kerrRrrkk..", ".lkerrRrrrkl.", "..kerrRrrkk..", "ll.krrRrrk.ll", "..lkkrrrkkl..", ".l..lkkkl..l.", "l...l.....l.."],
    ["..l.l....l...", "..l..kkk.l...", ".l.kkrrrkk.l.", "..lkrrRrrkl..", "l.kerrRrrkk.l", ".lkerrRrrrkl.", "l.kerrRrrkk.l", "..lkrrRrrkl..", ".l.kkrrrkk.l.", "..l..kkk.l...", "..l.l....l..."]];
  const BUGC = {l: 17, k: 0, r: 41, R: 42, e: 19}, SPLAT = [[0, -7], [5, -5], [7, 0], [5, 5], [0, 7], [-5, 5], [-7, 0], [-5, -5]];

  class Game {
    static async load(D) {
      const g = new Game();
      g.D = D;
      const raw = await inflate(D.tablebin), t = D.table;
      t.data = {};
      for (const k in t.blobs) t.data[k] = raw.slice(t.blobs[k][0], t.blobs[k][0] + t.blobs[k][1]);
      g.plate = await inflate(D.idx);
      const cl = await inflate(D.clips.px);
      let o = 0;
      g.clips = [null].concat(D.clips.list.map(([name, n]) => {
        const px = new Uint8Array(n * 1536);
        for (let q = 0; q < px.length; q++) px[q] = cl[o + (q >> 2)] >> (q & 3) * 2 & 3;
        o += px.length >> 2;
        return {name, n, px};
      }));
      POLES = D.balls.poles;
      for (const b of D.balls.list) {
        for (const k of ["frames", "blur", "spark"]) b[k] = await inflate(b[k]);
        if (b.glow) for (const s of Object.values(b.glow)) for (const q of [s.idle, s.flare]) q.frames = q.frames.map(b64);
        else { b.glow = {}; for (const v of V) b.glow[v] = {idle: {ms: 1000, frames: [Uint8Array.from(b.pals[v].flat())]}, flare: {ms: 50, frames: []}}; }
      }
      for (const p of D.props || []) p.data = await inflate(p.px);
      g.build = D.build;
      for (const r of Object.values(g.build.runs)) { for (const a of Object.values(r.after)) a.frames = a.frames.map(hex); if (r.before) for (const v of V) r.before[v] = hex(r.before[v]); }
      for (const r of Object.values(g.build.lamps)) for (const v of V) r[v] = {on: hex(r[v].on), off: hex(r[v].off)};
      g.art = {}; for (const k in g.build.art) g.art[k] = hex(g.build.art[k]);
      g.scene = {}; for (const s of D.scenes) { g.scene[s.id] = s; if (s.art) s.art = b64(s.art); for (const r of Object.values(s.runs)) r.frames = r.frames.map(b64); }
      // the saver's picture was drawn with a few things just touched, to show how that looks. In play the ball does the touching
      const sv = g.scene.saver.runs, dimmest = f => f.reduce((m, q) => q.reduce((a, b) => a + b) < m.reduce((a, b) => a + b) ? q : m);
      for (const n of ["charge", "speaker"]) sv[n] = {ms: 500, frames: [dimmest(sv[n].frames).map(c => c * (n === "charge" ? 1 : 0.4))]};
      const cell = (n, k, rgb) => sv[n].frames[0].set(rgb, k * 3);
      cell("chips", 4, sv.chips.frames[0].slice(0, 3)); cell("chips", 12, sv.chips.frames[0].slice(0, 3)); cell("bay", 1, [4, 4, 4]);
      for (const k of [3, 4, 5]) cell("cards", k, [24, 8, 8]);
      g.over = {}; for (const e of D.events) { g.over[e.id] = e; for (const r of Object.values(e.runs)) r.frames = r.frames.map(b64); }
      g.base = b64(D.pal);
      g.led = V.map((v, k) => { const p = g.base.slice(240, 288); g.remap(p, k); return p; });
      g.pages = {}; for (const p of D.pages.pages) g.pages[p.name] = p;
      g.sprites = D.pages.sprites;
      g.sound = () => {};
      g.high = 0; g.onHigh = null; g.pick = "duo";
      g.buf = new Uint8Array(W * H); g.pal = new Float32Array(768); g.lut = new Uint32Array(256); g.dots = new Uint8Array(1536);
      g.seen = {clips: {}, pages: {}, looks: {}, events: {}};
      g.reset(140, true);
      return g;
    }

    // ------------------------------------------------------------------------------------------------- the game ---
    reset(rate, robot) {
      this.rate = rate || this.rate;
      this.S = new M.KSim(this.D.table, this.D.K[this.rate], this.D.TAB);
      this.robot = !!robot; this.bot = new Auto(this.S, (Date.now() & 0xFFFF) | 1);
      this.now = 0; this.owed = 0; this.camOwed = 0; this.cam = H - VIEW; this.camDir = 0; this.camFrame = 0; this.camMoved = -99;
      this.at = {}; this.phase = {}; this.wake = {}; this.ov = []; this.msg = null; this.queue = []; this.clip = 0; this.clip0 = 0;
      this.hitAt = -9; this.rolls = [new Rolling(this.D.balls.list[0].start), new Rolling([0.02, -0.02, -1])]; this.skin = null; this.bugWas = [0, 0]; this.lastKb = 0; this.lostBall = 1; this.tiltBall = false; this.savedBall = false; this.loadN = 0;
      this.bootKb = 640; this.progScore = 0; this.heldTune = false; this.beaten = false; this.turn = 0; this.shake = 0; this.bonusT = 0; this.bonusN = 0; this.breathAt = 0;
      this.halted = false; this.latch = 0; this.prevKeys = 0; this.newBall(); this.last = null; this.shown = null; this.page = "";
      this.sound("song", "turnkey"); this.sound("fit", 0);
    }
    newBall() { const S = this.S; this.stat = {n: S.ball, t: 0, score: S.score, flips: 0, chips: 0, bugs: 0, slots: 0, cards: 0, best: -1, quiet: 0, q0: S.t}; }
    since(k) { return this.at[k] === undefined ? 99 : this.now - this.at[k]; }
    fx(name) { const n = this.D.sfx.indexOf(name); if (n >= 0) this.sound("fx", n); }

    /* `dt` seconds of play with `keys` down. The model takes its steps off the clock, 5 for 4 in Turbo. */
    run(dt, keys) {
      const S = this.S, K = S.K;
      this.owed += dt * this.rate * S.steps_a_frame() / K.STEPS;
      let n = Math.floor(this.owed);
      this.owed -= n;
      if (this.latch & ~keys && n) { this.step(keys | this.latch); n--; }       // a tap shorter than a refresh still counts
      if (n >= 0) this.latch = 0;
      while (n-- > 0) this.step(keys);
      this.halted = S.state === M.ST_FREEZE && S.clip === 5;
      if (!this.halted) {                          // HLT: every light, the bug and the glow stand where they were
        this.now += dt;
        for (const name in this.build.runs) this.phase[name] = (this.phase[name] || 0) + dt * 1000 / this.ms(name);
        for (const k in this.wake) { const w = this.wake[k]; for (let i = 0; i < w.length; i++) w[i] = Math.max(0, w[i] - dt / 1.1); }
      }
      this.tickPages(dt);
      if (this.shake > 0) this.shake = Math.max(0, this.shake - dt * 14);
      this.camOwed += Math.abs(dt - 1 / 60) < 0.002 ? 1 : dt * 60;
      let c = Math.floor(this.camOwed + 0.001);
      this.camOwed -= c;
      for (c = Math.min(4, c); c > 0; c--) this.camera();
      this.roll(dt);
    }

    step(keys) {
      const S = this.S, st = this.stat;
      if (this.robot) keys = this.bot.keys();
      const was = {score: S.score, kb: S.kb, ball: S.ball, clip: S.clip, state: S.state, bug: S.bug_i, x: S.x};
      const press = keys & ~this.prevKeys;
      this.prevKeys = keys;
      if (S.state !== M.ST_OVER && !S.tilted) {
        if (press & 1) { this.fx("keyl"); st.flips++; } else if (press & 2) { this.fx("keyr"); st.flips++; }
      }
      S.step(keys);
      for (let i = 0; i < S.ev.length; i++) this.event(S.ev[i] >> 8, S.ev[i] & 255, was);
      if (S.clip !== was.clip || (S.clip && S.state !== was.state && S.state !== M.ST_DRAINED)) {
        this.clip = S.clip; this.clip0 = S.t; this.clipK = -1;
        if (S.clip) { const n = M.CLIP_NAMES[S.clip]; this.seen.clips[n] = (this.seen.clips[n] || 0) + 1; }
      }
      if (this.clip === 4) {                       // the drive's own noises, on the clip's frames
        const k = this.clipFrame();
        if (k !== this.clipK) { this.clipK = k; if (k === 5) this.fx("diskspin"); else if ([7, 8, 9, 11, 13, 15].includes(k)) this.fx("headstep"); }
      }
      if (S.state === M.ST_PLAY) {
        st.t++;
        if (S.ev.length) { st.quiet = Math.max(st.quiet, S.t - st.q0); st.q0 = S.t; }
      } else st.q0 = S.t;
      if (S.bug_i !== was.bug) {
        this.bugWas = [was.bug, this.now];
        const y = line(S.T.bug.pos[S.bug_i][1]);
        if (S.bug_on && S.state === M.ST_PLAY && y > this.cam && y < this.cam + VIEW) this.fx("bugstep");
      }
      if (S.state === M.ST_BUS && was.x - 2048 >> 13 !== S.x - 2048 >> 13) { this.fx("busstep"); this.touch("bay", Math.max(0, Math.min(4, Math.round((S.x / 256 - 24) / 32)))); }
    }

    touch(run, k, v) {                             // a light the ball woke: what SCREEN SAVER sees by
      const r = this.build.runs[run] || this.build.lamps[run], w = this.wake[run] || (this.wake[run] = new Float32Array(r.n));
      if (k === undefined) w.fill(v || 1); else w[k] = v || 1;
    }
    overlay(id) { this.ov = this.ov.filter(o => o.e.id !== id); this.ov.push({e: this.over[id], t: this.now}); }

    /* EVERY EVENT: what is heard is music/sfx.map's; what is seen is here, in the lamps that read `at`, and on the display */
    event(c, a, was) {
      const S = this.S, name = M.EV_NAMES[c], st = this.stat, got = S.score - was.score, map = this.D.map[name], fit = S.cards;
      this.at[name] = this.now; this.at[name + a] = this.now; this.seen.events[name] = (this.seen.events[name] || 0) + 1;
      if (map && map[0] && !(name === "LAUNCH" && S.clip === 1)) this.sound(name === "PART" ? "fxlate" : "fx", this.D.sfx.indexOf(map[0]) + (map[1] === 0x80 ? a : map[1] === 0xC0 ? a & 7 : 0));
      if (/^(CAP|SLING|CHIP|PCHIT|SPEAKER|DRIVESHUT|FAN|BUG|SWITCH|FLIP|CARD)$/.test(name) && this.now - this.hitAt > 0.06) this.hitAt = this.now;
      switch (name) {
        case "LAUNCH": if (S.clip === 1) this.fx("post"); if (!this.savedBall) this.newBall(); this.savedBall = false; this.touch("launch"); break;
        case "ONBUS": this.touch("ribbon"); this.touch("packet", undefined, 0.6); if (a) this.touch("chase", undefined, 0.5); this.loadN = 0; break;
        case "OFFBUS": this.touch("ribbon", undefined, 0.6); break;
        case "SLOT": st.slots++; this.touch("bay", a & 7); this.touch("want", a & 7); for (let i = 0; i < 3; i++) this.touch("cards", (a & 7) * 3 + i); this.touch("rippleA"); this.at["slot" + (a & 7)] = this.now; break;
        case "CARD":
          st.cards++; this.overlay("upgrade"); this.at["card" + (a * 3 + fit[a] - 1)] = this.now;
          if (a === CARD.SOUND) this.sound("fit", fit[1]); else this.sound("sting", "scard");       // SOUND's answer is the tune itself, at the bar
          this.say(M.CARD_NAMES[a].toLowerCase() + fit[a], 3, 3); break;
        case "CARDFULL": this.sound("sting", "sfull"); if (!S.mode) this.say("cardfull", 2, 2, {CARD: M.CARD_NAMES[a], POINTS: commas(got)});      // a program's page is not covered
          for (let i = 0; i < 3; i++) this.at["card" + (a * 3 + i)] = this.now; break;
        case "NEEDPARTS": this.need = S.parts + (a >> 4); if (!S.mode) this.say("needparts", 2, 2, {CARD: M.CARD_NAMES[a & 15], N: a >> 4, S: a >> 4 > 1 ? "S" : ""}); break;
        case "PART": this.touch("parts"); break;
        case "CAP": this.overlay("hit"); this.touch("charge"); this.touch("wind", undefined, 0.6); this.touch("packet", undefined, 0.4); break;
        case "FAN": this.touch("fan"); this.touch("wind"); break;
        case "CHIP": st.chips++; this.touch("chips", a); this.touch("mem"); if (S.mode === 6) this.bootKb = Math.min(1024, this.bootKb + 12); this.say("memory", 2, 2); break;
        case "BANK": this.touch("mem"); break;
        case "MEMFULL": this.sound("sting", "s640"); this.touch("mem640"); if (S.xlit && S.fulls === 1) this.say("hltlit", 3, 3); break;
        case "PCHIT": this.touch("core"); this.touch("city"); break;
        case "PC": st.best = Math.max(st.best, a); for (let i = 0; i <= a; i++) this.touch("op", i); this.touch("core"); this.touch("city"); this.say("pc", 1.5, a > 1 ? 2 : 1, {OP: OPS[a], POINTS: commas(got), STEP: a}); break;
        case "HALT": this.sound("hang", 91); break;
        case "EXTRA": this.sound("sting", "sextra"); this.say("extra", 3, 4); break;
        case "SPEAKER": this.touch("speaker"); this.touch("sound"); break;
        case "DRIVESHUT": this.touch("disk"); this.say("shut", 1.5, 1); break;
        case "DISK": this.touch("disk"); this.touch("drive"); this.sound("sting", "sdisk"); break;
        case "PROGRAM": this.loadN = a; this.progScore = S.score; this.sound("cut", ["", "kdebug", "kmemtest", "kbench", "krecalc", "ksaver"][a], this.heldTune ? 1 : 3); this.heldTune = true; this.msg = null; this.queue = []; break;
        case "BOOT": this.loadN = 0; this.progScore = S.score; this.bootKb = 640; this.sound("cut", "kboot", this.heldTune ? 1 : 3); this.heldTune = true; this.msg = null; this.queue = []; break;
        case "PROGEND": this.sound("back", 1); this.heldTune = false; this.say("progend", 2, 3, {PROGRAM: SAY[a], POINTS: commas(S.score - this.progScore)}); break;
        case "RECALC": this.touch("cards"); this.touch("bay"); this.overlay("upgrade"); this.say("total", 2, 3, {POINTS: commas(got)}); break;
        case "BUG": st.bugs++; this.splat = S.T.bug.pos[S.bug_i]; this.touch("rippleB"); this.say("bug", 2, 2, {POINTS: commas(got), LIT: 0}); break;
        case "SWITCHLIT": this.touch("switch"); if (this.msg && this.msg.page === "bug") this.msg.v.LIT = 1; break;
        case "SWITCH": this.touch("switch"); this.say("switch", 2, 2); break;
        case "SLING": this.touch("charge"); break;
        case "INLANE": case "SLIDE": case "ROOF": this.touch("chase"); this.at.chase = this.now; break;
        case "OUTLANE": this.touch("switch"); break;
        case "TURBOON": this.touch("turbo"); this.touch("heat"); this.turn = 0; break;
        case "TURBOOFF": this.touch("turbo"); break;
        case "HOT": this.say("hot", 3, 3); this.turn = 0; break;
        case "NUDGE": this.shake = 3; this.shakeWay = S.keys & 8 ? -1 : S.keys & 16 ? 1 : 0; break;
        case "TILTWARN": this.say("warn", 1.5, 4); this.shake = 5; break;
        case "TILT": this.overlay("parity"); this.sound("sting", "sparity"); this.tiltBall = true; this.msg = null; this.queue = []; break;
        case "DRAIN": this.sound("sting", "sdrain"); this.lastKb = was.kb; this.lostBall = was.ball; this.bonusT = 0; this.bonusN = 0; break;
        case "SAVED": this.savedBall = true; this.touch("save"); this.say("saved", 2.5, 4); break;
        case "BALLEND":
          st.score = S.score - st.score; st.bonus = S.last_bonus; st.kb = this.lastKb; st.quiet /= this.rate; st.time = st.t / this.rate; this.last = st; this.msg = null; this.queue = [];
          if (this.heldTune) { this.sound("back", 1); this.heldTune = false; } break;
        case "GAMEOVER":
          this.sound("sting", "sover"); this.sound("cut", "kattract", 1);
          if (!this.robot && S.score > this.high) { this.high = S.score; this.beaten = true; if (this.onHigh) this.onHigh(this.high); } break;
        case "SERVE": this.tiltBall = false; this.touch("anykey"); break;
      }
      if (S.mode === 6 && got) this.bootKb = Math.min(1024, this.bootKb + 4);
    }

    // ---------------------------------------------------------------------------------------------- the display ---
    clipFrame() { return Math.min(this.clips[this.clip].n - 1, Math.floor((this.S.t - this.clip0) * FPS / this.rate)); }
    clipOn() {                                     // a clip shows only while the model holds the ball, and to its end
      const S = this.S;
      if (!S.clip || !this.clip) return false;
      return (S.state !== M.ST_DRAINED && S.state !== M.ST_OVER) || this.clipAge() < this.clips[this.clip].n / FPS;
    }
    clipAge() { return (this.S.t - this.clip0) / this.rate; }
    say(page, secs, prio, v) {
      const m = {page, left: secs, prio, v: v || {}}, o = this.msg;
      if (o && (o.prio > prio || (o.prio === prio && prio >= 3))) { if (prio >= 3 && this.queue.length < 3) this.queue.push(m); return; }
      if (o && o.prio >= 3) this.queue.unshift(o);
      this.msg = m;
    }
    tickPages(dt) {
      const S = this.S, m = this.msg;
      if (m && this.shown === m) { if (!this.halted) m.left -= dt; if (m.left <= 0) this.msg = this.queue.shift() || null; }     // spent only while it is up
      this.turn += dt;
      if (S.state === M.ST_OVER) this.overT = (this.overT || 0) + dt; else this.overT = 0;
      if (S.state === M.ST_DRAINED && !this.savedBall && !this.tiltBall) {
        this.bonusT += dt;
        const n = Math.min(this.lastKb, Math.floor(this.bonusT / 1.5 * this.lastKb));
        if (n > this.bonusN) { if (n >> 3 !== this.bonusN >> 3 || n === this.lastKb) this.fx("bonus"); this.bonusN = n; }
      }
    }
    ready() { return this.S.progs === 31 && this.S.cards[0] === 3 && this.S.mode === 0; }
    driveLit() { const S = this.S; return S.mode === 0 && (S.dlit || S.cards[3] === 3); }      // (its top is open whether its door is or not)
    objective() {
      const S = this.S;
      if (S.mode === 6) return "bootrun";
      if (S.mode) return "run" + S.mode;
      if (this.ready()) return "sysdisk";
      if (this.driveLit() && (S.lit > 4 || this.turn % 12 >= 6)) return "drivelit";
      return S.lit < 5 ? "next" : "findparts";
    }
    pageNow() {                                    // a page's name, or a message of the queue's
      const S = this.S, st = S.state, m = this.msg;
      if (st === M.ST_OVER) { const t = this.overT % (this.beaten ? 14 : 10); return t < 6 ? "over" : t < 10 && this.beaten ? "newhigh" : "high"; }
      if (this.tiltBall || S.tilted) return "parityp";
      if (st === M.ST_DRAINED && !this.savedBall) return this.last ? "bonus" : "anykey";
      if (st === M.ST_DRAINED || st === M.ST_WAIT) return m && (m.page === "saved" || m.page === "extra") ? m : "anykey";
      if (st === M.ST_CARRY && S.path && this.loadN) return "load" + this.loadN;
      if (st === M.ST_BUS) return m && /^video/.test(m.page) && m.left > 2 ? m : S.turns >= 3 ? "laststop" : "onbus";
      if (m) return m;
      if ((S.turbo || S.hot) && (this.turn % 6 < 3 || S.turbo && 4 * S.heat >= 3 * S.K.HEAT_MAX)) return S.hot ? "hot" : "turbo";
      return S.mode || this.ready() || this.turn % 6 < 4 ? this.objective() : "status";
    }
    values(name, m) {
      const S = this.S, v = {
        SCORE: commas(S.score), BALL: Math.min(S.balls, S.ball), BALLS: S.balls, KB: 256 + 16 * S.found, HIGH: commas(this.high), SECS: Math.ceil(S.mode_t / this.rate), HEAT: Math.round(100 * S.heat / S.K.HEAT_MAX),
        CARD: M.CARD_NAMES[S.lit] || "", PROGRAM: SAY[S.next_mode], BALLX: Math.round(5 + 13 * (S.x / 256 - 24) / 32), LIT: S.lit, LEVELS: S.cards, LEFT: 24 - S.found, NEXT: 8 - S.chipn, CHIPS: 16 + S.found,
        SLOTS: (S.recalc & 1) + (S.recalc >> 1 & 1) + (S.recalc >> 2 & 1) + (S.recalc >> 3 & 1) + (S.recalc >> 4)};
      if (name === "bootrun") { v.KB = this.bootKb; v.PAST = this.bootKb - 640; }
      if (name === "parityp") v.BALL = S.tilted ? S.ball : this.lostBall;
      if (name === "bonus") { const mult = S.cards[2] + 1; v.TOTAL = commas(S.last_bonus ? this.bonusN * 100 * mult : 0); v.KB = this.lastKb - this.bonusN; v.MULT = mult; }
      if (name === "onbus" || name === "laststop") v.LIT = S.mode === 4 ? Math.floor(S.t / 40) % 5 : S.lit;       // RECALC: all five by turns
      return m ? Object.assign(v, m.v) : v;
    }
    drawDots() {
      const d = this.dots;
      if (this.clipOn()) { const c = this.clips[this.clip], k = this.clipFrame(); d.set(c.px.subarray(k * 1536, k * 1536 + 1536)); this.shown = c; this.page = "clip " + c.name; return; }
      d.fill(0);
      const p = this.pageNow(), m = typeof p === "string" ? null : p, name = m ? m.page : p, P = this.pages[name];
      if (!P) throw Error("no page " + name);
      this.shown = p; this.page = name; this.seen.pages[name] = 1;
      const v = this.values(name, m), lit = Math.floor(this.now / 0.164) & 1;
      for (const e of P.elements) if (e.blink !== (lit ? "off" : "on") && !(name === "bug" && e.y === 17 && !v.LIT) && !(name === "high" && e.y === 19 && this.high < 640000)) this.element(d, e, v, lit);
    }
    element(d, e, v, lit) {
      const L = e.level === undefined ? 3 : e.level, put = (x, y, c) => { if (x >= 0 && x < 64 && y >= 0 && y < 24) d[y * 64 + x] = c; };
      const box = (x, y, w, h, c) => { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) put(i, j, c); };
      const text = (font, s, x, y, c) => { const small = font === "3x5", G = this.D.fonts[small ? 0 : 1]; for (const ch of s) { (G[ch] || G[" "]).forEach((r, j) => { for (let i = 0; i < r.length; i++) if (r[i] === "1") put(x + i, y + j, c); }); x += small ? 4 : 6; } };
      const pic = (rows, x, y) => rows.forEach((r, j) => { for (let i = 0; i < r.length; i++) if (r[i] !== ".") put(x + i, y + j, +r[i]); });
      const frame = (x, y, w, h, c) => { box(x, y, w, 1, c); box(x, y + h - 1, w, 1, c); box(x, y, 1, h, c); box(x + w - 1, y, 1, h, c); };
      if (e.op === "text") {
        const s = e.s.replace(/{(\w+)}/g, (q, k) => v[k]), w = e.font === "3x5" ? 4 * s.length - 1 : 6 * s.length - 1;
        if (w > 64) (this.wide || (this.wide = {}))[s] = 1;
        text(e.font, s, e.align === "right" ? 63 - w : e.align === "center" ? Math.max(0, 64 - w >> 3) * 4 : e.x, e.y, L);
      } else if (e.op === "box") { if (e.upto === undefined || e.step <= v[e.upto]) box(e.x, e.y, e.w, e.h, L); }
      else if (e.op === "frame") frame(e.x, e.y, e.w, e.h, L);
      else if (e.op === "sprite") pic(this.sprites[e.name], e.x, e.y);
      else if (e.op === "bar") {
        let n = Math.round(e.w * Math.min(1, v[e.value] / e.max));
        const [on, off] = e.seg || [e.w, 0];
        if (off) n = Math.round(n / (on + off)) * (on + off);
        for (let i = 0; i < e.w; i++) if (i % (on + off) < on) box(e.x + i, e.y, 1, e.h, i < n ? L : e.ground);
      } else if (e.op === "bank") for (let i = 0; i < 40; i++) box(e.x + 3 * (i % 8), e.y + 4 * (i >> 3), 2, 3, i < v[e.value] ? 3 : 1);
      else if (e.op === "ball") pic([".333.", "32333", "33333", "33331", ".331."], v[e.value] - 2, e.y);
      else if (e.op === "slots") for (let i = 0; i < 5; i++) {
        const x = 13 * i, look = i !== v[e.lit] ? 0 : lit ? 1 : 2, lv = v[e.levels][i];     // plain, bright, dim
        box(x, e.y, 11, 12, [0, 3, 1][look]); frame(x, e.y, 11, 12, look ? 3 : 2); box(x + 3, e.y, 5, 1, 0);
        text("3x5", M.CARD_NAMES[i][0], x + 4, e.y + 2, [2, 0, 3][look]);
        for (let k = 0; k < 3; k++) box(x + 2 + 3 * k, e.y + 8, 1 + (k < 2), 2, k < lv ? (look === 1 ? 0 : 3) : [1, 2, 0][look]);
      }
    }

    // --------------------------------------------------------------------------------------------- the colours ---
    remap(p, v) {                                  // colours as a lesser card shows them: k640.json's own rule
      const [m, c] = this.scene[V[v]].remap || [];
      if (!m) return;
      for (let i = 0; i < p.length; i += 3) {
        const R = p[i], G = p[i + 1], B = p[i + 2];
        let k = 0;
        if (m === "lum") k = Math.min(c.length - 1, Math.floor(Math.pow((0.3 * R + 0.59 * G + 0.11 * B) / 255, 0.8) * c.length));
        else { let bd = 1e9; for (let j = 0; j < c.length; j++) { const z = c[j], d = 0.3 * (R - z[0]) ** 2 + 0.59 * (G - z[1]) ** 2 + 0.11 * (B - z[2]) ** 2; if (d < bd) { bd = d; k = j; } } }
        p[i] = c[k][0]; p[i + 1] = c[k][1]; p[i + 2] = c[k][2];
      }
    }
    look() {
      const S = this.S, v = S.cards[0];
      if (S.tilted || this.tiltBall) return "parity";
      if (S.mode === 6) return "boot";
      if (S.mode === 5) return "saver";
      if (S.clip === 1 && S.state === M.ST_CARRY) return "post";
      return S.turbo && v === 3 ? "turbo" : V[v];
    }
    ms(name) {                                     // how long a step of a run lasts now: the state's own period
      const S = this.S, v = S.cards[0], t = S.cards[4], k = this.look();
      let ms = this.build.runs[name].after[k === "boot" ? "boot" : S.turbo && v === 3 ? "turbo" : V[v]].ms;
      if (S.turbo && v < 3) ms *= 0.6;
      if ((t >= 2 && (name === "packet" || name === "core")) || (t === 3 && name === "fan")) ms *= 0.75;
      if (name === "fan" && this.since("FAN") < 0.6) ms *= 0.5;
      return ms;
    }
    lamp(name, k) {
      const S = this.S, now = this.now, blink = (r = 0.25) => now % (2 * r) < r ? 1 : 0.15, st = S.state, ms = now * 1000;
      switch (name) {
        case "chips":
          if (!(S.drops >> k & 1)) return this.since("CHIP" + k) < 0.13 ? 2 : 0;
          return S.cards[2] >= 2 && Math.floor(ms / 90) % 20 === (k & 7) + (k >> 3) * 2 ? 1.5 : 1;
        case "mem640": return S.cards[2] === 3 || this.since("MEMFULL") < 3 ? 1 : 0;
        case "launch": return st === M.ST_CARRY && !S.path ? Math.max(0, 1 - Math.abs(k + 0.5 - this.along() * 8) / 1.5) : 0;
        case "load": return st === M.ST_CARRY && S.path ? Math.max(0, 1 - Math.abs(k + 0.5 - this.along() * 4)) : S.cards[3] >= 2 && Math.floor(ms / 170) % 9 === k ? 0.55 : 0;
        case "want": return S.mode === 4 ? (S.recalc >> k & 1 ? 1 : blink(0.16)) : k === S.lit ? blink(st === M.ST_BUS ? 0.14 : 0.25) : this.since("slot" + k) < 0.4 ? 1 : 0;
        case "cards": return this.since("card" + k) < 1.4 ? blink(0.08) : S.cards[Math.floor(k / 3)] > k % 3 ? 1 : 0;
        case "bay": { const f = S.cards[k] / 3; return Math.min(1.6, Math.max(f, f * 0.6 + this.lamp("want", k) * 0.45) + (this.since("slot" + k) < 0.3 ? 0.8 : 0)); }
        case "parts": return this.since("NEEDPARTS") < 1.2 && k >= S.parts && k < this.need ? blink(0.1) : k < S.parts ? (k === S.parts - 1 && this.since("PART") < 0.9 ? blink(0.09) : 1) : 0;
        case "op":
          if (this.halted) return k < 4 ? 1 : Math.floor((S.t - this.clip0) / this.rate / 0.14) & 1 ? 0 : 1;
          if (S.mode === 3 && k <= S.pc_best && S.pc_best) return 1;
          if (k === 0 ? S.pch > 600 : S.pch >= S.K.PC_STEP[k - 1]) return 1;
          return this.since("PC" + k) < 1.2 ? blink(0.1) : 0;
        case "extra": return S.xlit ? blink() : this.since("EXTRA") < 3 ? blink(0.08) : 0;
        case "heat": { const f = 7 * S.heat / S.K.HEAT_MAX; return S.hot ? (k < f ? blink(0.12) : 0) : Math.min(1, Math.max(0, f - k + (S.turbo ? 0.35 : 0))); }
        case "drive": return this.ready() ? blink(0.12) : st === M.ST_DRIVE ? blink(0.06) : this.driveLit() ? (S.cards[3] === 3 ? 1 : blink()) : S.cards[3] === 3 ? 0.6 : 0;
        case "prog": return S.mode === k + 1 ? blink(0.18) : S.progs >> k & 1 ? 1 : 0;
        case "boot": return S.mode === 6 ? 1 : this.ready() ? blink(0.12) : 0;
        case "switch": return S.kickback || this.since("SWITCH") < 0.17 ? 1 : 0;       // lit until its handle is over
        case "turbo": return S.turbo ? 1 : S.hot ? blink(0.12) * 0.5 : S.cards[4] ? 0.45 : 0;
        case "anykey": return st === M.ST_WAIT ? blink(0.4) : st === M.ST_BUS ? blink(0.2) : 0.1;
        case "save": return S.save_t ? (S.save_t < 2.5 * this.rate ? blink(0.12) : 1) : this.since("SAVED") < 1.5 ? blink(0.08) : 0;
        case "speaker": return S.cards[1] ? Math.max(0.33, 1 - Math.abs(this.since("SPEAKER") * 9 - k)) : 0;
      }
      return 0;
    }
    along() { const S = this.S, L = S.path ? S.K.LOAD_LEGS : S.K.LAUNCH_LEGS; let all = 0, done = 0; L.forEach((g, i) => { all += g[0]; done += i < S.leg ? g[0] : i === S.leg ? g[0] - S.legn : 0; }); return done / all; }

    colours() {
      const S = this.S, pal = this.pal, v = S.cards[0], look = this.look(), B = this.build, sc = this.scene[look], key = look === "turbo" || look === "boot" ? look : V[v], smooth = v === 0 || v === 3;
      this.seen.looks[look] = 1;
      pal.set(this.art[key], 0);
      pal.set(this.led[look === "parity" ? 0 : v], 240);
      for (const name in B.runs) {
        const r = B.runs[name], awake = !r.wakes || S.cards[CARD[r.wakes.card]] >= r.wakes.level || (name === "chase" && this.since("chase") < 0.5), a = r.after[key];
        pal.set(awake ? a.frames[Math.floor(this.phase[name] || 0) % a.frames.length] : r.before[V[v]], r.start * 3);
      }
      for (const name in B.lamps) {
        const r = B.lamps[name], c = r[V[v]], bs = look === "boot" && name !== "want" && name !== "prog" && sc.runs[name], f = bs && bs.frames.length > 1 ? bs.frames[Math.floor(this.now * 1000 / bs.ms) % bs.frames.length] : null;
        for (let k = 0; k < r.n; k++) {
          const o = (r.start + k) * 3, j = k * 3;
          let q = this.lamp(name, k);
          if (f && (name !== "chips" || q)) { pal[o] = f[j]; pal[o + 1] = f[j + 1]; pal[o + 2] = f[j + 2]; continue; }      // the finale's own shows
          const white = q > 1 ? (q === 2 ? 1 : (q - 1) * 0.6) : 0;
          q = Math.min(1, q);
          if (!smooth) q = q >= (name === "speaker" || name === "bay" ? 0.3 : 0.5) ? 1 : 0;       // four or sixteen colours have no half
          for (let i = 0; i < 3; i++) { const a = c.off[j + i] + (c.on[j + i] - c.off[j + i]) * q; pal[o + i] = a + ((v ? 255 : [146, 242, 147][i]) - a) * white; }
        }
      }
      if (S.state === M.ST_FREEZE && S.clip === 6) {           // 640K OK: the wave goes through the bank as it does on the display
        const t = this.clipAge() * 14 % 14, o = B.lamps.chips.start, w = v ? [255, 255, 255] : [146, 242, 147];
        for (let k = 0; k < 24; k++) { const q = Math.max(0, 1 - Math.abs((k & 7) + (k >> 3) * 2 - t) / 2); for (let i = 0; i < 3; i++) pal[(o + k) * 3 + i] = Math.max(pal[(o + k) * 3 + i], w[i] * (smooth ? q : q > 0.4 ? 1 : 0)); }
      }
      if (look === "saver" || look === "parity" || look === "post") this.dark(sc, look, v);
      this.ov = this.ov.filter(o => {
        let live = false;
        for (const name in o.e.runs) {
          const r = o.e.runs[name], k = Math.floor((this.now - o.t) * 1000 / r.ms);
          if (k < 0 || k >= r.frames.length) continue;
          live = true;
          if (B.lamps[name] && o.e.id === "upgrade") continue;      // the lamps go on saying what is so
          const f = Float32Array.from(r.frames[k]);
          if (o.e.id !== "parity") this.remap(f, v);
          pal.set(f, (B.runs[name] || B.lamps[name]).start * 3);
        }
        return live;
      });
      this.ballColours();
      const lut = this.lut;
      for (let i = 0; i < 256; i++) lut[i] = 0xFF000000 | pal[i * 3 + 2] << 16 | pal[i * 3 + 1] << 8 | pal[i * 3];
    }
    dark(sc, look, v) {                            // the scenes that are a picture of their own: cold start, SCREEN SAVER, tilt
      const S = this.S, B = this.build, pal = this.pal, part = new Float32Array(768), t = look === "post" ? this.clipAge() : this.now;
      part.set(sc.art, 0);
      for (const g of [B.runs, B.lamps]) for (const name in g) {
        const r = sc.runs[name], w = this.wake[name], s = g[name].start, n = g[name].n;
        if (!r) continue;
        const k = Math.floor(t * 1000 / r.ms);
        part.set(r.frames[look === "post" && r.frames.length > 14 ? Math.min(r.frames.length - 1, k) : k % r.frames.length], s * 3);
        if (look !== "saver") continue;            // in the saver what is touched shows its own light, and fades
        const keep = /^(want|anykey|op|launch|load|drive|heat|turbo|prog)$/.test(name) ? 0.35 : 0;
        for (let i = 0; i < n; i++) {
          const q = Math.min(1, Math.max(keep, w ? w[i] : 0)), gone = name === "chips" && !(S.drops >> i & 1) && this.since("CHIP" + i) > 0.2 ? 0.2 : 1;
          for (let c = 0; c < 3; c++) { const o = (s + i) * 3 + c; part[o] = (part[o] + (pal[o] - part[o]) * q) * gone; }
        }
      }
      const a = part.subarray(0, 192), b = part.subarray(288, 768), as = look === "parity" ? 0 : v;
      this.remap(a, as); this.remap(b, as);
      pal.set(a, 0); pal.set(b, 288);
    }

    // ------------------------------------------------------------------------------------------------ the ball ---
    skinNow() {                                    // the bit; phosphor while Turbo is on, and through SCREEN SAVER
      const id = this.pick === "duo" ? (this.S.turbo || this.S.mode === 5 ? "phosphor" : "bit") : this.pick, b = this.D.balls.list.find(q => q.id === id);
      if (this.skin && this.skin !== b) this.hitAt = this.now;     // the change is a flare; the roll goes on
      return this.skin = b;
    }
    ballColours() {
      const S = this.S, g = this.skinNow().glow, s = g[V[S.tilted || this.tiltBall ? 0 : S.cards[0]]], pal = this.pal, h = this.skin.id === "phosphor" ? Math.min(1, 1.15 * S.heat / S.K.HEAT_MAX) : 0;
      if (this.now > this.breathAt) this.breathN = (this.breathN || 0) + (this.now - this.breathAt) * (1 + h);      // hotter, it breathes faster
      this.breathAt = this.now;
      const of = q => { const i = Math.floor((this.now - this.hitAt) * 1000 / q.flare.ms); return i >= 0 && i < q.flare.frames.length ? q.flare.frames[i] : q.idle.frames[Math.floor((this.breathN || 0) * 1000 / q.idle.ms) % q.idle.frames.length]; };
      const c = of(s), hot = h && g.turbo ? of(g.turbo) : c;
      for (let j = 0; j < 48; j += 3) redden(c, hot, j, h, pal, 192 + j, S.cards[0] === 3);
    }
    ballSeen() { return [M.ST_PLAY, M.ST_BUS, M.ST_FREEZE, M.ST_DRIVE].includes(this.S.state); }
    roll(dt) {
      const S = this.S, C = S.T.pc;
      if (this.ballSeen()) this.rolls[0].to(S.x / 256, S.y / 256, dt); else this.rolls[0].x = null;
      this.rolls[1].to(C.x / 256, (C.y - S.pch) / 256, dt);
    }
    stamp(px, o, w, h, X, Y) { for (let j = 0; j < h; j++) { const y = Y + j; if (y < 0 || y >= H) continue; for (let i = 0; i < w; i++) { const c = px[o + j * w + i], x = X + i; if (c !== 255 && x >= 0 && x < W) this.buf[y * W + x] = 64 + c; } } }
    ball(r, x, y) {
      const f = r.frame(this.now), b = this.skin;
      if (f >= 0) this.stamp(b.frames, f * 208, 16, 13, x - 8, y - 6);
      else { const k = -1 - f, q = b.bhot[Math.floor(k / 3)]; this.stamp(b.blur, k * 320, 20, 16, x - q[0], y - q[1]); }
    }

    // --------------------------------------------------------------------------------------------- the picture ---
    dot(x, y, c) { x = Math.round(x); y = Math.round(y); if (x >= 0 && x < W && y >= 0 && y < H) this.buf[y * W + x] = c; }
    shift(x0, y0, x1, y1, dy, back) {              // a box of the plate a little lower: a thing pressed
      for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) this.buf[y * W + x] = y - dy < y0 ? back : this.plate[(y - dy) * W + x];
    }
    flipper(i) {
      const S = this.S, F = S.FL[i], a = ((F.rest + F.dir * S.fp[i]) & 1023) * Math.PI / 512, ca = Math.cos(a), sa = Math.sin(a), L = F.len / 256, px = F.px / 256, py = F.py / 256;
      const x0 = Math.floor(Math.min(px, px + ca * L) - 9), x1 = Math.ceil(Math.max(px, px + ca * L) + 9), y0 = Math.floor((Math.min(py, py + sa * L) - 9) / 1.2), y1 = Math.ceil((Math.max(py, py + sa * L) + 9) / 1.2);
      for (let y = Math.max(0, y0); y <= Math.min(H - 1, y1); y++) for (let x = Math.max(0, x0); x <= Math.min(W - 1, x1); x++) {
        const rx = x + 0.5 - px, ry = (y + 0.5) * 1.2 - py, k = Math.min(1, Math.max(0, (rx * ca + ry * sa) / L)), nx = rx - ca * L * k, ny = ry - sa * L * k, d = Math.hypot(nx, ny) - (F.art_rb + (F.art_rt - F.art_rb) * k);
        if (d < 0.6) this.buf[y * W + x] = d > -0.4 ? 0 : d > -1.7 ? 42 : Math.hypot(rx, ry) < 2.2 ? 15 : 15 + Math.min(4, Math.max(1, 4 - Math.floor(((nx * 0.5 + ny * 0.8) / 6 + 0.5) * 3)));
      }
    }
    props() {
      const S = this.S, T = S.T, has = this.kinds || (this.kinds = new Set((this.D.props || []).map(p => p.role)));
      if (!has.has("door") && (S.gate === 0 || this.since("CARD3") < 0.5)) {     // the drive's door; it goes up when a DISK card is in
        const lift = S.gate ? Math.floor(this.since("CARD3") * 136) : 0, dx = this.since("DRIVESHUT") < 0.12 ? -1 : 0;
        for (let y = 366; y < 434 - lift; y++) for (let x = 0; x < 6; x++) this.buf[y * W + 37 + dx + x] = x === 0 || x === 5 ? 1 : (y + lift) % 17 === 6 ? 22 : [0, 22, 24, 25, 23][x];
      }
      if (!has.has("sling") && this.since("SLING") < 0.1) for (let t = 0; t <= 1; t += 0.008) {
        const o = Math.sin(t * Math.PI) * 5, x = 62 + 34 * t + o * 0.85, y = 475 + 46 * t - o * 0.45;
        for (let k = -1; k < 3; k++) this.dot(x + k, y, k < 0 ? 0 : k === 1 ? 42 : 41);
      }
      if (!has.has("cap")) for (let i = 0; i < 3; i++) {
        const s = this.since("CAP" + i), [x, y] = T.bumpers[i], r = 12.5 + s * 26;
        if (s < 0.16) for (let a = 0; a < 6.28; a += 0.05) { this.dot(x / 256 + Math.cos(a) * r, line(y) + Math.sin(a) * r / 1.2, 19); this.dot(x / 256 + Math.cos(a) * (r + 1), line(y) + Math.sin(a) * (r + 1) / 1.2, 18); }
      }
      if (!has.has("anykey") && this.since("LAUNCH") < 0.14) this.shift(112, 580, 210, 598, 2, 12);
      if (!has.has("switch") && this.since("SWITCH") < 0.35) this.shift(13, 520, 33, 537, 2, 0);
      for (const p of this.D.props || []) this.prop(p);
      if (!has.has("bug")) this.bug();
      if (!has.has("flipper")) for (let i = 0; i < 4; i++) this.flipper(i);
    }
    bug() {
      const S = this.S, P = S.T.bug.pos, s = this.since("BUG");
      if (s < 0.45) {
        const r = 1 + s * 2.4, x = this.splat[0] / 256, y = line(this.splat[1]);
        for (const [i, j] of SPLAT) for (let k = 0; k < 3; k++) { this.dot(x + i * r + k, y + j * r / 1.2, s < 0.15 ? 19 : 42); this.dot(x + i * r + k, y + j * r / 1.2 + 1, 41); }
        return;
      }
      if (!S.bug_on) return;
      const q = Math.min(1, (this.now - this.bugWas[1]) / 0.13), a = P[this.bugWas[0]], b = P[S.bug_i], go = S.bug_i && this.bugWas[0] === S.bug_i - 1 ? q : 1;
      const x = Math.round((a[0] + (b[0] - a[0]) * go) / 256) - 6, y = line(a[1] + (b[1] - a[1]) * go) - 5, art = BUG[(S.bug_i + (go > 0.5 ? 1 : 0)) & 1], left = P[Math.min(12, S.bug_i + 1)][0] < b[0];
      art.forEach((r, j) => { for (let i = 0; i < 13; i++) { const c = r[left ? i : 12 - i]; if (c !== ".") this.dot(x + i, y + j, BUGC[c]); } });
    }
    prop() { }                                     // kprops.js puts its own here when there are props

    render() {
      const S = this.S, b = this.buf, T = S.T;
      b.set(this.plate);
      this.colours();
      this.drawDots();
      for (const D of T.displays) for (let y = 0; y < 48; y++) { const r = (y >> 1) * 64, o = (D[1] + y) * W + D[0]; for (let x = 0; x < 128; x++) b[o + x] = LEVEL[this.dots[r + (x >> 1)]]; }
      this.ball(this.rolls[1], T.pc.x >> 8, line(T.pc.y - S.pch));
      this.props();
      if (S.state === M.ST_CARRY) this.stamp(this.skin.spark, (Math.floor(this.now * 16) % 3) * 56, 8, 7, (S.x >> 8) - 4, line(S.y) - 3);       // a signal on the wire
      else if (this.ballSeen()) this.ball(this.rolls[0], S.x >> 8, line(S.y));
    }
    paint(out) { const l = this.lut, b = this.buf; for (let i = 0; i < b.length; i++) out[i] = l[b[i]]; }

    // ---------------------------------------------------------------------------------------------- the camera ---
    /* The owner's DEAD ZONE (../../sim/CAMERA.md, FLIPPER-SPEC 49), its lines a frame at 35 a second turned into
     * lines a sixtieth, and CLIPS-RULE.md's framing of a display ahead of it. */
    camera() {
      const S = this.S, F = 35 / 60, bottom = H - VIEW, play = S.state === M.ST_PLAY, cam = this.cam;
      this.camFrame++;
      const to = t => {
        const d = t - cam, w = Math.sign(d);
        if (!w || (this.camDir && w !== this.camDir && this.camFrame - this.camMoved < 21)) return;
        this.cam = cam + w * Math.min(Math.abs(d), 24 * F); this.camDir = w; this.camMoved = this.camFrame;
      };
      const t = this.clipLine();
      if (t >= 0) return to(t);
      const l = S.state === M.ST_WAIT || S.state === M.ST_DRAINED || S.state === M.ST_OVER ? line(S.T.wait[1]) : line(S.y), on = l - cam;
      if (!play) return to(Math.max(0, Math.min(bottom, on < 50 ? l - 50 : on > 150 ? l - 150 : cam)));
      const vl = S.vy * S.steps_a_frame() * (this.rate / 140) / 307.2, av = Math.abs(vl), d = on < 50 ? on - 50 : on > 150 ? on - 150 : 0, a = Math.abs(d);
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
      if (vl < -16 && on < 24) { step = -24 * F; must = true; } else if (vl > 16 && on >= VIEW - 24) { step = 24 * F; must = true; }
      if (step && !(must && (step < 0 ? vl < -4 : vl > 4)) && this.camDir && Math.sign(step) !== this.camDir && this.camFrame - this.camMoved < 21) step = 0;
      const c = Math.max(0, Math.min(bottom, cam + step));
      if (c !== cam) { this.camDir = Math.sign(c - cam); this.camMoved = this.camFrame; }
      this.cam = l < c - 40 || l >= c + VIEW + 40 ? Math.max(0, Math.min(bottom, l - 100)) : c;
    }
    clipLine() {                                   // where the view goes for a clip, or -1: the ordinary camera
      const S = this.S, cam = this.cam, ART = 6, KEEP = 28;
      if (!S.clip || !HOLDS.includes(S.state)) return -1;
      const p = line(S.y), D = S.T.displays;       // in every one of these holds the ball is let go where it lies
      if (D.some(d => cam <= d[1] - ART && cam + VIEW >= d[3] + ART) && p >= cam + 8 && p < cam + VIEW - 8) return cam;
      let best = -1, bd = 1e9;
      for (const d of D) {
        const lo = Math.max(0, d[3] + ART - VIEW, p - VIEW + KEEP + 1), hi = Math.min(H - VIEW, d[1] - ART, Math.max(0, p - KEEP)), t = cam < lo ? lo : cam > hi ? hi : cam;
        if (lo <= hi && Math.abs(t - cam) < bd) { bd = Math.abs(t - cam); best = t; }
      }
      return best;
    }

    // --------------------------------------------------------------------------------------------- for testing ---
    /* The panel's buttons go through the model's own rules: an event is put to krules(), or the ball in the drive. */
    inject(c, a) { const S = this.S, was = {score: S.score, kb: S.kb, ball: S.ball}; S.ev = [c << 8 | a]; M.krules(S, S.lastkeys); const out = S.ev.slice(1); S.ev = []; return {out, was}; }
    parts(n) { const S = this.S, sc = S.score, pb = S.pc_best; while (n-- > 0) this.inject(EV.PC, 2); S.score = sc; S.pc_best = pb; this.at.PART = this.now; }
    setCard(i, k) {
      const S = this.S, sc = S.score, p = S.parts, was = [S.state, S.timer, S.clip, S.bus_lock];
      if (S.cards[i] === k) return;
      S.cards[i] = Math.max(0, k - 1);
      if (i === 3 && k === 0) { S.gate = 0; S.dlit = 0; }
      if (i === 4 && k === 0) { S.turbo = 0; S.heat = 0; S.hot = 0; }
      if (k) { S.parts = 9; const r = this.inject(EV.SLOT, i); for (const e of r.out) this.event(e >> 8, e & 255, r.was); [S.state, S.timer, S.clip, S.bus_lock] = was; }
      else if (i === 1) this.sound("fit", 0);
      S.parts = Math.max(0, p - 1); this.parts(1); if (!p) S.parts = 1; S.score = sc;
    }
    disk() {                                       // the ball put in the drive's mouth: the model does the rest
      if (this.S.state === M.ST_OVER) this.reset(this.rate, this.robot);
      if (!this.S.cards[3]) this.setCard(3, 1);
      const S = this.S, D = S.T.drive;
      S.fresh = 0; S.state = M.ST_PLAY; S.clip = 0; S.bus_lock = 0; S.x = D.x; S.y = D.y; S.vx = S.vy = 0; S.reg = 0; S.band = 0; S.dlit = 1; S.tilted = 0; S.mode = 0; S.mode_t = 0; this.tiltBall = false;
    }
    program(n) { this.disk(); if (this.S.progs === 31) this.S.progs = 0; this.S.next_mode = n; }
    lightBoot() { const S = this.S; S.progs = 31; this.setCard(0, 3); if (!S.cards[3]) this.setCard(3, 1); S.dlit = 1; S.mode = 0; S.mode_t = 0; }
    setHeat(f) { const S = this.S; if (!S.cards[4]) this.setCard(4, 1); S.heat = Math.round(f * (S.K.HEAT_MAX - 1)); if (!S.heat) S.hot = 0; }
  }
  root.K640Page = {Game, Auto, Rolling, line, commas, V, W, H, VIEW};
})(typeof window !== "undefined" ? window : globalThis);
