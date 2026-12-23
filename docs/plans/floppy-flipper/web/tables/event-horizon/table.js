/* EVENT HORIZON for the page: what is seen and heard of the model, the robot, and the words beside the picture.
 *
 * The rules are ../../../sim/ffsim.js's (the page has it, for every table) and none is written again here. What the
 * display says, which clip an event asks for and which sound it makes are the game's own tables, packed by data.py; when
 * each is shown or heard is FLIPPER-SPEC 28, 29, 55 and 61, sim/CLIPS-RULE.md, DISPLAY-SKILL.md and ATTRACT.md.
 *
 * THE SINGULARITY'S FINALE (FLIPPER-SPEC 94) is what reads S.fin: objective(), want(), facts(), dark(), the hole's ring in
 * pose(), the disk in turnDisk() (nothing else reads its cycle) and look(). A model without it has no `fin`, and none of
 * them does anything.
 */
(function (root) {
  "use strict";
  const FF = root.FFSim, EV = FF.EV, {W, H, VIEW, line, commas, b64, inflate, Rolling, Camera, Dots} = root.FlipKit;
  const {ST_PLAY, ST_HOLE, ST_WORM, ST_DRAINED, ST_OVER, K_LEFT, K_RIGHT, K_PLUNGE} = FF;
  const RATE = 140, IMAGE = 35;                    // the model's steps a second; the VGA game's images a second
  const BLINK = 23;                                // a lamp's half blink, in steps: the engine's, for the wanted shot's lamps and the hole's ring alike
  const CLIP_FPS = 12, MESSAGE = 3;                // seconds a message stands

  // ---- the robot: sim/checks.py's Auto, with a plunger that aims ---------------------------------------------------------------
  /* It pulls the plunger to the notch of the blinking lane seven times in ten, and flips when the ball comes into a zone over a
   * flipper whose depth changes from flip to flip, so that its shots spread. A ball lasts it three minutes or so, and it locks
   * two or three balls a game: over 80 games half scored more than 220,000. */
  class Robot {
    constructor(S, seed) {
      this.S = S; this.r = Math.imul(seed, 2654435761 | 0) >>> 0; this.hold = [0, 0, 0]; this.rest = [0, 0, 0]; this.ptime = 0; this.pull = 0;
      this.thr = [0, 1, 2].map(() => this.rnd(6, 20) * 256);
    }
    rnd(a, b) { this.r = (Math.imul(this.r, 1103515245) + 12345) & 0x7FFFFFFF; return a + (this.r >> 8) % (b - a + 1); }
    keys() {
      const S = this.S, K = S.K;
      let k = 0;
      if (S.state !== ST_PLAY) { this.ptime = 0; return 0; }
      if (S.reg === S.R.PLUNGER && S.gate) {
        if (!this.ptime) { const n = this.rnd(0, 9) < 7 ? 2 - S.skill_lane : this.rnd(0, 3); this.pull = n * K.PL_STEP + this.rnd(2, K.PL_STEP - 1); this.wait = this.rnd(320, 420); }      // (when the clip is over and the lanes have been seen)
        this.ptime++;
        if (this.ptime > this.wait && this.ptime <= this.wait + this.pull) k |= K_PLUNGE;
        if (this.ptime > this.wait + this.pull + 200) this.ptime = 0;
        return k;
      }
      this.ptime = 0;
      for (let i = 0; i < 3; i++) {
        const F = S.FL[i];
        if (this.hold[i]) { k |= F.key; if (--this.hold[i] === 0) { this.rest[i] = 12; this.thr[i] = this.rnd(4, 22) * 256; } continue; }
        if (this.rest[i]) { this.rest[i]--; continue; }
        const rx = S.x - F.px, ry = S.y - F.py;
        if (Math.abs(rx) > 17920 || Math.abs(ry) > 17920 || S.level) continue;
        const a = F.rest & 1023, c = S.COS[a], s = S.SIN[a], u = (rx * c + ry * s) >> 14, top = ((ry * c - rx * s) >> 14) * F.dir;
        if (u > 1024 && u < F.len + 1280 && top > 0 && top < F.rb + this.thr[i]) { k |= F.key; this.hold[i] = 28; }
      }
      return k;
    }
  }

  class Game {
    static async load(D) {
      const g = new Game(), t = D.table, raw = await inflate(D.tablebin);
      g.D = D;
      t.data = {};
      for (const k in t.blobs) t.data[k] = raw.slice(t.blobs[k][0], t.blobs[k][0] + t.blobs[k][1]);
      g.plate = await inflate(D.plate); g.cover = await inflate(D.cover); g.base = b64(D.pal);
      const cl = await inflate(D.clips.px);
      let o = 0;
      g.clips = {};
      for (const [name, n] of D.clips.list) {
        const px = new Uint8Array(n * 1536);
        for (let q = 0; q < px.length; q++) px[q] = cl[o + (q >> 2)] >> (q & 3) * 2 & 3;
        o += px.length >> 2;
        g.clips[name] = {name, n, px};
      }
      g.rank = D.clips.list.map(c => c[0]);
      for (const p of [...D.props, D.moon, ...D.flippers.flat()]) p.data = await inflate(p.px);
      for (const k of ["frames", "blur"]) D.ball[k] = await inflate(D.ball[k]);
      g.show_ = lampShow(D.attract.chunk);
      g.pages = helpPages(D.help);
      g.buf = new Uint8Array(W * H); g.tube = new Uint8Array(W * VIEW); g.pal = new Uint8Array(768); g.lut = new Uint32Array(256); g.tubeLut = new Uint32Array(256);
      g.dots = new Dots(); g.cam = new Camera();
      g.sound = () => {}; g.best = 0; g.seen = {clips: {}, messages: {}, objectives: {}, songs: {}, sfx: {}};
      g.reset(true); g.enter();
      return g;
    }

    // ------------------------------------------------------------------------------------------------- the game ---
    reset(robot) {
      const at = this.cam.at;
      this.S = new FF.Sim(this.D.table, this.D.K, this.D.TAB);
      this.robot = !!robot; this.bot = new Robot(this.S, (Date.now() & 0xFFFF) | 1);
      this.cam = new Camera(); this.cam.at = at;
      this.now = 0; this.owed = 0; this.latch = 0; this.prev = 0; this.show = null; this.help = null; this.coming = false;
      this.at = {}; this.ball = new Rolling(this.D.ball.poles, [0.55, -0.45, 0.70]);
      this.msg = null; this.turn = 0; this.goalWas = ""; this.clip = null; this.clip0 = 0; this.clipWant = null;
      this.plPose = 0; this.plAt = -99;
      this.disk = {way: 1, speed: 1, dim: 1, colours: null, turned: 0};
      this.csong = null; this.cend = 0; this.cutin = false; this.cur = this.D.sound.main; this.ask = {fx: null, sting: null};
      this.sound("song", this.cur);
    }
    start(robot) { this.reset(robot); this.coming = true; }        // nothing is served until the view has come to the plunger
    since(k) { return this.at[k] === undefined ? 9999 : this.S.t - this.at[k]; }                 // steps

    /* `dt` seconds of play with `keys` down */
    run(dt, keys) {
      if (this.help) { this.idle(dt); return; }
      if (this.show) { this.tickShow(dt); this.idle(dt); return; }
      if (this.coming) {
        const was = this.cam.at;
        this.cam.tick(dt, () => this.cam.held(line(this.D.table.plunger.rest_y)));
        this.idle(dt); this.coming = this.cam.at !== was;
        if (this.coming) return;
      }
      this.owed += dt * RATE;
      let n = Math.floor(this.owed);
      this.owed -= n;
      if (this.latch & ~keys && n) { this.step(keys | this.latch); n--; }       // a tap shorter than a refresh still counts
      if (n >= 0) this.latch = 0;
      while (n-- > 0) this.step(keys);
      this.idle(dt);
      this.words(dt);
      const S = this.S;
      if (S.state === ST_PLAY) this.ball.to(S.x / 256, S.y / 256, dt); else this.ball.x = null;
      this.cam.tick(dt, () => this.look());
      this.music();
    }
    idle(dt) { this.now += dt; this.turnDisk(); this.disk.turned += dt * 12 * this.disk.speed * this.disk.way; }  // the colours that only turn

    step(keys) {
      const S = this.S, held0 = S.state;
      if (this.robot) keys = this.bot.keys();
      const down = keys & ~this.prev & 3, up = this.prev & ~keys & 3, pull = this.pulled(), nudged = S.tilt_m;
      this.prev = keys;
      S.step(keys);
      if (!S.tilted && S.state !== ST_OVER) {      // the flippers' thunk is the KEY; a lit top lane turns with it
        if (down) { this.fx(down & 1 ? "KEY_FLIP_L" : "KEY_FLIP_R"); if (S.lanes) this.fx("LANE_CHANGE"); } else if (up) this.fx("KEY_FLIP_DOWN");
      }
      let want = null;
      for (const e of S.ev) {
        const name = FF.EV_NAMES[e >> 8], a = e & 255, w = this.D.words.messages[name];
        this.at[name] = this.at[name + a] = S.t;
        this.heard(name, a);
        if (w && !(w.one && a !== 1)) {
          if (w.down) this.msg = null;
          else {
            const l = w.lines && w.lines[w.arg ? a : 0];
            if (l) this.say(l);                    // the newest replaces what stood there
            if (w.clip && (!want || this.rank.indexOf(w.clip) < this.rank.indexOf(want))) want = w.clip;
          }
        }
        if (name === "PLUNGE") { this.plPose = pull; this.plAt = S.t; }
        if (name === "NUDGE" && !S.tilted && S.tilt_m + S.K.TILT_ADD > S.K.TILT_MAX) { this.fx("TILT_WARNING"); this.say(this.D.words.warning); }
      }
      this.clips_(want);
      if (this.skill()) this.msg = null;           // no message shows or waits behind the skill shot's page
      if (!this.robot && S.score > this.best) this.best = S.score;
    }

    // ------------------------------------------------------------------------------------------------ the sound ---
    fx(row) {                                      // of what one image asks for, the highest priority; the later of two equal
      const n = this.D.sound.events[row].fx, p = this.D.sound.prio[n];
      if (n && !(this.ask.fx && this.ask.fx[1] > p)) this.ask.fx = [n, p];
    }
    heard(name, a) {
      const r = this.D.sound.events[name];
      if (!r) return;
      if (name === "EJECT" && a) this.fx("WORMHOLE_OUT"); else this.fx(name);
      if (r.sting) this.ask.sting = r.sting;
      if (r.song) { this.csong = r.song; this.cend = this.S.t + r.secs * RATE; }
    }
    want() {                                       // WHAT PLAYS IS THE STATE'S (FLIPPER-SPEC 28)
      const S = this.S, M = this.D.sound;
      if (this.show || S.state === ST_OVER) return M.attract;
      if (this.csong && S.fin) this.cend = S.t;    // the finale's song lasts as long as it does
      if (this.csong && (S.fin || S.state !== ST_DRAINED && S.t < this.cend)) return this.csong;
      this.csong = null;
      return S.mode ? M.modes[S.mode - 1] : M.main;
    }
    music() {
      const q = this.ask, w = this.want();
      if (q.fx) { this.sound("fx", this.D.sound.sfx.indexOf(q.fx[0])); this.seen.sfx[q.fx[0]] = 1; }
      if (q.sting) this.sound("sting", q.sting);
      q.fx = q.sting = null;
      if (w === this.cur) return;
      this.cur = w; this.seen.songs[w] = 1;
      if (w !== this.D.sound.main) { this.sound("cut", w, this.cutin ? 1 : 3); this.cutin = true; } else if (this.cutin) { this.cutin = false; this.sound("back", 1); }
    }
    tune() { return this.cutin ? [["song", this.D.sound.main], ["cut", this.cur, 2]] : [["song", this.cur]]; }       // for a sound that has only now been turned on

    // ---------------------------------------------------------------------------------------------- the display ---
    held() {                                       // no ball moves: the table has it, or it lies on the plunger
      const S = this.S;
      return S.state !== ST_PLAY || !!S.gate && S.y > this.D.table.plunger.rest_y - S.K.PL_REST && S.vy > -64 && S.vy < 64;
    }
    skill() { return !this.clip && this.S.state === ST_PLAY && this.held(); }
    pulled() { const S = this.S; return S.state === ST_PLAY && S.reg === S.R.PLUNGER && S.charge ? Math.floor((2 * S.charge + S.K.PL_STEP - 1) / S.K.PL_STEP) : 0; }
    say(l) { this.msg = {l, left: MESSAGE}; this.seen.messages[l[0]] = 1; }

    clips_(want) {                                 // sim/CLIPS-RULE.md: start, wait, stop, end
      const S = this.S, held = this.held(), put = c => { this.clip = this.clips[c]; this.clip0 = S.t; this.seen.clips[c] = (this.seen.clips[c] || 0) + 1; };
      if (want) { this.clipWant = null; if (held) put(want); else if (want === "tilt") this.clipWant = want; }
      else if (held && this.clipWant) { put(this.clipWant); this.clipWant = null; }
      if (!held || S.state === ST_PLAY && S.charge > 0) this.clip = null;
      else if (this.clip && S.state !== ST_HOLE && S.state !== ST_WORM && (S.t - this.clip0) * CLIP_FPS >= this.clip.n * RATE) this.clip = null;
    }
    objective() {                                  // what to shoot (sim/RULES.md): the first that applies
      const S = this.S, play = S.state === ST_PLAY;
      return S.state === ST_OVER ? "over" : S.bonus_hold && S.state === ST_DRAINED ? "bonus" : S.tilted ? "tilt"
        : S.fin ? (S.fin === 4 ? "fintotal" : play ? "finale" : "finwait") : play && S.reg === S.R.PLUNGER && S.gate ? "plunge"
        : S.mode ? "mode" + S.mode : S.lock_lit ? "lock" : S.hole_lit ? "hole" : S.skill_t && play ? "skill" : "ramp";
    }
    words(dt) {                                    // whose turn it is: a message's three seconds, else four of the objective and two of the status
      const o = this.objective(), m = this.msg;
      this.seen.objectives[o] = 1;
      if (m) { if (!this.clip && (m.left -= dt) <= 0) { this.msg = null; this.turn = 0; } return; }
      this.turn = o === this.goalWas ? (this.turn + dt) % 6 : 0; this.goalWas = o;
    }
    secs() { return Math.ceil(this.S.mode_t / RATE); }
    fill(s) {
      const S = this.S, n = this.secs(), v = {SCORE: commas(S.score), HIGH: commas(this.best), BONUS: commas(S.fin ? S.fin_v : S.last_bonus), BALL: S.ball, BALL1: S.fin || S.ball - 1, LOCKS: S.locks, MULT: S.mult, SEC10: n > 9 ? Math.floor(n / 10) : " ", SEC1: n % 10};
      return s.replace(/{(\w+)}/g, (q, k) => { if (v[k] === undefined) throw Error("the display has no figure " + k); return v[k]; });
    }
    drawDots() {
      const d = this.dots, S = this.S, [F3, F5] = this.D.fonts, c = this.clip;
      if (c && !this.show) { const k = Math.min(c.n - 1, Math.floor((S.t - this.clip0) * CLIP_FPS / RATE)); d.d.set(c.px.subarray(k * 1536, k * 1536 + 1536)); return; }
      d.clear();
      const score = commas(S.score), put = (s, y, v) => { s = this.fill(s); if (s.length > 16) (this.wide || (this.wide = {}))[s] = 1; d.text(F3, s, 4 * Math.floor((16 - s.length) / 2), y, v); };
      d.text(F5, score, 65 - 6 * score.length >> 1, 0, 3);
      d.box(2, 8, 60, 1, 1);
      if (!this.show && this.skill()) return this.drawSkill(d, put);
      const W2 = this.D.words, l = this.show ? this.showWords() : this.msg ? this.msg.l : W2.objectives[this.turn < 4 ? this.objective() : "status"];
      put(l[0], 10, 3); put(l[1], 16, 2);
      if (S.mode_t && !this.show) d.box(2, 22, Math.min(60, 3 * this.secs()), 2, 3);
    }
    drawSkill(d, put) {                            // PLUNGE FOR, and the three top lanes; the wanted one is filled, and beats with its lamp
      const S = this.S, A = this.D.words.skill, pull = this.pulled(), aim = pull ? 2 - (pull - 1 >> 1) : -2;
      put("PLUNGE FOR", 10, 3);
      for (let k = 0; k < 3; k++) {
        const it = k === S.skill_lane;
        d.pic(A[it ? (Math.floor(S.t / BLINK) & 1 ? "bright" : "dim") : "hollow"], 8 + 16 * k, 16);
        if (k === aim) d.pic(A[it ? "hole" : "ball"], 14 + 16 * k, 18);
      }
      if (aim === -1) d.pic(A.past, 0, 16);        // a full pull goes past them all
    }

    // ------------------------------------------------------------------------------------------- lamps, colours ---
    dark() { return this.S.fin === 1 && this.S.state !== ST_PLAY; }            // the third lock's hold, and the beat after it
    facts() {                                      // what the lamps' rules read besides the model's own state (art/props)
      const S = this.S, o = this.objective(), m = o.startsWith("mode") ? S.mode : 0, f = o === "finale", d = {
        always: 1, want_lane: o === "plunge" || o === "skill" ? S.skill_lane : -1, want_arrows: f || m === 1 || m === 3 ? 1 : 0, want_ramp: f || o === "ramp" || m === 1 || m === 3 ? 1 : 0,
        want_jackpot: f || o === "lock" || o === "hole" || m === 2 ? 1 : 0, want_bumpers: m === 4 ? 1 : 0, want_standups: m === 5 ? 1 : 0, want_lock: S.lock_lit && (m || o === "lock") ? S.locks + 1 : 0, want_mode: o === "hole" ? S.next_mode : 0};
      d.obj = {over: 0, bonus: 0, tilt: 0, plunge: 1, lock: 3, hole: 4, skill: 5, ramp: 6}[o] ?? 2;
      for (let i = 0; i < 3; i++) d["hit_bumper_" + i] = this.since("BUMPER" + i) < 20 ? 1 : 0;
      for (let i = 0; i < 4; i++) d["hit_standup_" + i] = this.since("STANDUP" + i) < 32 ? 1 : 0;
      return d;
    }
    rule(r, d) {
      const S = this.S, on = T => {
        if (!T) return 0;
        const [n, op, x] = T, k = n.indexOf("["), v = n in d ? d[n] : k > 0 ? S[n.slice(0, k)][parseInt(n.slice(k + 1), 10)] : S[n];
        if (v === undefined) throw Error("a lamp reads " + n);
        return op === "ge" ? +(v >= x) : op === "eq" ? +(v === x) : op === "bit" ? v >> x & 1 : op === "nz" ? +!!v : +!v;
      };
      if (!r) return 0;
      if (r[0] === "steady") return on(r[1]);
      if (r[0] === "blink") return on(r[2]) ? Math.floor(S.t / BLINK) & 1 : on(r[3]);
      return this.since(r[2].slice(3) + (r[3] === "any" ? "" : r[3])) < r[1] * 4 ? 1 : this.rule(r[4], d);
    }
    lamps() {
      if (this.show) return this.show.lit;
      const d = this.facts(), lit = this.D.lamps.map(l => this.rule(l.light, d));
      if (this.since("JACKPOT") < 52 * 4) lit[43] = 1;         // the engine's own: a jackpot's lamp, a second and a half
      return this.dark() ? lit.map((q, i) => i > 5 && i < 13 ? q : 0) : lit;       // (HORIZON's targets stand or do not)
    }
    turnDisk() {                                   // the disk in the finale: backwards, three times as fast, down to dim, and up in other colours
      const S = this.S, d = this.disk, K = S.K, up = (t, n) => (3 + 13 * Math.max(0, Math.min(1, t / n))) / 16;
      d.way = d.speed = d.dim = 1; d.colours = null;
      if (!S.fin || this.show) return;
      if (S.fin === 4 && S.state === ST_DRAINED) { d.dim = up(K.FIN_TOT - S.timer, K.FIN_TOT / 4); return; }
      d.way = -1; d.speed = 3; d.colours = this.D.cold;
      if (S.fin !== 1 || S.state === ST_PLAY) return;
      if (S.state === ST_HOLE) { d.colours = null; d.dim = up(S.timer, K.HOLE_HOLD / 2); } else d.dim = up(K.FIN_T - S.timer, K.FIN_T);
    }
    colours(lut, lit) {
      const D = this.D, pal = this.pal, base = this.base, d = this.disk, put = (i, c) => { pal[i * 3] = c[0]; pal[i * 3 + 1] = c[1]; pal[i * 3 + 2] = c[2]; };
      pal.set(base);
      if ((this.S.mode === 3 || this.dark()) && !this.show && !this.help) for (let i = 0; i < 192; i++) pal[i] = base[i] * 5 >> 4;     // LIGHTS OUT, and the finale's dark
      D.ball.pal.forEach((c, i) => put(64 + i, c));
      D.lamps.forEach((l, i) => { put(l.core, lit[i] ? l.on : l.off); put(l.halo, lit[i] ? l.hon : l.hoff); });
      for (const c of D.cycles) {
        const disk = c.name === "accretion disk", step = Math.floor(disk ? d.turned : this.now * (c.name === "starfield twinkle" ? 6 : 12)) * c.turn;
        for (let k = 0; k < c.len; k++) {
          const o = (c.start + ((k + step) % c.len + c.len) % c.len) * 3, src = disk && d.colours || base, s = disk && d.colours ? k * 3 : (c.start + k) * 3;
          for (let i = 0; i < 3; i++) pal[o + i] = src[s + i] * (disk ? d.dim : 1);
        }
      }
      for (let i = 0; i < 256; i++) lut[i] = 0xFF000000 | pal[i * 3 + 2] << 16 | pal[i * 3 + 1] << 8 | pal[i * 3];
    }

    // --------------------------------------------------------------------------------------------- the picture ---
    stamp(px, o, w, h, x0, y0, wide) {             // `wide`: the sheet's own width, when poses stand side by side
      for (let j = 0; j < h; j++) { const y = y0 + j; if (y < 0 || y >= H) continue; for (let i = 0; i < w; i++) { const c = px[o + j * (wide || w) + i], x = x0 + i; if (c !== 255 && x >= 0 && x < W) this.buf[y * W + x] = c; } }
    }
    drawBall(f, x, y, floor) {                     // on the floor it goes under what the cover layer has: the ramp's rails and wires
      const B = this.D.ball, k = -1 - f, q = f < 0 ? B.bhot[Math.floor(k / 3)] : [8, 6], w = f < 0 ? 20 : 16, h = f < 0 ? 16 : 13, src = f < 0 ? B.blur : B.frames, o = (f < 0 ? k : f) * w * h;
      for (let j = 0; j < h; j++) {
        const Y = y - q[1] + j;
        if (Y < 0 || Y >= H) continue;
        for (let i = 0; i < w; i++) { const c = src[o + j * w + i], X = x - q[0] + i; if (c !== 255 && X >= 0 && X < W && !(floor && this.cover[Y * 40 + (X >> 3)] & 128 >> (X & 7))) this.buf[Y * W + X] = 64 + c; }
      }
    }
    pose(p) {
      const S = this.S, K = S.K;
      if (this.show || this.help) return 0;
      if (p.kind === "sling") return this.since("SLING" + p.n) < p.frames * 4 ? 1 : 0;
      if (p.kind === "kickback") return this.since("KICKBACK") < p.frames * 4 ? 1 : 0;
      if (p.kind === "spinner") return S.spin_v[p.n] > K.SPIN_UNIT >> 3 ? p.poses.length - 1 : S.spin_v[p.n] ? Math.floor(S.spin_a[p.n] * 4 / K.SPIN_UNIT) & 3 : 0;
      if (p.kind === "plunger") return this.pulled() || (S.t - this.plAt < 4 ? this.plPose >> 1 : S.t - this.plAt < 8 ? this.plPose >> 2 : 0);
      if (S.fin) return S.state === ST_PLAY ? Math.floor(S.t / BLINK) & 1 : 0;
      return this.rule(p.light, {});               // the hole's ring: it blinks for a lock with the lamps, and stands lit while the hole is open
    }
    probes() { const T = this.D.table.hole; return this.show ? [] : Array.from({length: this.S.locks}, (q, i) => [T.x / 256 - 20 + i * 20, line(T.y) + 20, 3 + i * 40]); }
    scene() {                                      // the table and what stands on it, but the ball
      const S = this.S, D = this.D, m = D.moon, [mx, my] = m.at[S.moon];
      this.buf.set(this.plate);
      for (const p of D.props) { const k = this.pose(p); if (k) this.stamp(p.data, k * p.w, p.w, p.h, p.x, p.y, p.w * p.poses.length); }
      this.drawDots(); this.dots.on(this.buf, D.table.displays, D.led0);
      for (const [x, y, f] of this.probes()) this.drawBall(f, x, y, true);
      this.stamp(m.data, (!this.show && this.since("MOON") < m.frames * 4 ? 2 : 1) * m.w, m.w, m.h, mx, my, m.w * 3);
      S.FL.forEach((F, i) => { const s = D.flippers[i], p = s[Math.round(S.fp[i] * (s.length - 1) / F.swing)]; this.stamp(p.data, 0, p.w, p.h, (F.px >> 8) + p.dx, line(F.py) + p.dy); });
    }
    render() {
      const S = this.S;
      this.scene();
      if (S.state === ST_PLAY && !this.show) {
        const pull = this.pulled(), rides = pull && this.held() ? this.D.props.find(p => p.kind === "plunger").ball_dy[pull] : 0;      // it rides the plunger's cap down
        this.drawBall(this.ball.frame(this.now), S.x >> 8, line(S.y) + rides, S.level === 0);
      }
      this.colours(this.lut, this.lamps());
      if (this.help) this.drawHelp();
    }
    paint(out) { const l = this.lut, b = this.buf; for (let i = 0; i < b.length; i++) out[i] = l[b[i]]; }

    // ---------------------------------------------------------------------------------------------- the camera ---
    look() {                                       // (line 200, between two probes: the view then stops with the upper display and the probes in it)
      const S = this.S, T = this.D.table, C = this.cam, plunger = line(T.plunger.rest_y), hole = line(T.hole.y);
      if (this.clip) {                             // a clip in a timed hold: a display whole in view, beside where the ball is or will come out
        const at = S.state === ST_WORM ? [line(T.worms[S.worm_to].y)] : S.state === ST_HOLE && !(S.hole_serve && S.timer <= RATE) ? (S.hole_serve ? [hole, plunger] : [hole]) : null;
        const t = at ? C.frame(T.displays, at) : -1;
        if (t >= 0) return C.to(t);
      }
      if (S.state === ST_PLAY) return C.follow(line(S.y), S.vy * 4 / 307.2);
      C.held(S.state === ST_WORM ? line(T.worms[S.worm_to].y) : S.fin && S.fin < 4 && S.state === ST_DRAINED ? 200 : S.state === ST_DRAINED || S.state === ST_HOLE && S.hole_serve ? plunger : line(S.y));
    }

    // ----------------------------------------------------------------------------------- between games: the show ---
    enter() {                                      // sim/ATTRACT.md: the view pans, every group of lamps runs, the displays say how to start
      this.show = {t: 0, dir: this.cam.at > 0 ? -1 : 1, hold: this.cam.at > 0 ? 0 : 0.5, lit: this.D.lamps.map(() => 0)};
      this.clip = this.clipWant = this.msg = null; this.robot = true;
      this.music();
    }
    tickShow(dt) {
      const w = this.show, C = this.cam;
      w.t += dt;
      if ((w.hold -= dt) <= 0) {
        C.at += w.dir * 2 * IMAGE * dt;            // the camera's slowest speed, and half a second at each end
        if (C.at <= 0 || C.at >= H - VIEW) { C.at = C.at <= 0 ? 0 : H - VIEW; w.dir = -w.dir; w.hold = 0.5; }
      }
      const at = Math.floor(w.t * IMAGE);
      for (const g of this.show_) { const m = g.steps[Math.floor((at + g.phase) / g.period) % g.steps.length]; g.lamps.forEach((n, j) => { w.lit[n] = m >> j & 1; }); }
      this.music();
    }
    showWords() {
      const p = this.D.attract.display.filter(q => q.when !== "high" || this.best > 0), q = p[Math.floor(this.show.t * IMAGE / this.D.attract.page) % p.length];
      return [q.a, q.b];
    }

    // ------------------------------------------------------------------------------------------- the help pages ---
    /* The game's own pages (sim/HELP.md), but for what the first one says of the keys: those are this page's, `keys` as
     * [what, which], so that a key named there does what it says. */
    openHelp(keys) {
      const row = (r, i) => [{k: 4, col: 0, row: 10 + i, s: i < 3 ? [4, 49 + i, 1, 32, 2] : [32, 32, 2]}, {k: 4, col: 2, row: 10 + i, s: [2, ...codes(r[0])]}, {k: 4, col: 17, row: 10 + i, s: codes(r[1])}];
      this.pages.pages[0].items = this.pages.first.concat(...keys.map(row));
      this.help = {page: this.helpAt || 0};
    }
    closeHelp() { this.helpAt = this.help.page; this.help = null; }
    turnHelp(by) { const n = this.pages.pages.length; this.help.page = (this.help.page + by + n) % n; }
    drawHelp() {
      const f = this.tube, d = this.pages, p = d.pages[this.help.page], lit = this.D.lamps.map((l, i) => +p.lit.includes(i)), DAC = 240, Y0 = 4;
      const cell = (x, y, c, fg, bg) => {
        const g = c >= 128 ? d.glyphs : d.font, o = (c >= 128 ? c - 128 : c - 32) * 8;
        for (let r = 0; r < 8; r++) for (let i = 0; i < 8; i++) if (y + r >= 0 && y + r < VIEW && x + i < W) f[(y + r) * W + x + i] = DAC + (g[o + r] & 128 >> i ? fg : bg);
      };
      const put = (col, row, s) => {               // codes 1 to 3 pick a colour, 4 a mark's own black on gold
        let role = 1, x = col, y = row;
        for (const c of s) if (c === 10) { x = col; y++; } else if (c < 8) role = c; else { if (c !== 32) cell(x * 8, Y0 + y * 8, c, role === 4 ? 0 : role, role === 4 ? 3 : 0); x++; }
      };
      let ox = 0, oy = 0;
      f.fill(DAC);
      this.scene();                                // the pictures are of the table as it stands, with no ball
      for (const it of p.items) {
        if (it.k === 1) { ox = it.col * 8 - it.x; oy = Y0 + it.row * 8 - it.y; for (let y = it.y; y < it.y + it.h; y++) f.set(this.buf.subarray(y * W + it.x, y * W + it.x + it.w * 8), (oy + y) * W + ox + it.x); }
        else if (it.k === 2) for (let c = 0; c < 2; c++) {
          const v = DAC + (c ? 0 : 3);
          for (let x = it.x0 + c; x < it.x1 - c; x++) f[(oy + it.y0 + c) * W + ox + x] = f[(oy + it.y1 - 1 - c) * W + ox + x] = v;
          for (let y = it.y0 + c; y < it.y1 - c; y++) f[(oy + y) * W + ox + it.x0 + c] = f[(oy + y) * W + ox + it.x1 - 1 - c] = v;
        } else if (it.k === 3) cell(ox + it.x, oy + it.y, it.ch, 0, 3);
        else put(it.col, it.row, it.s);
      }
      put(0, 23, [2, ...d.foot]);
      put(35, 23, [2, ...codes((this.help.page + 1 + "/" + d.pages.length).padStart(5))]);
      this.colours(this.tubeLut, lit);
      d.colours.forEach((c, i) => { this.tubeLut[DAC + i] = 0xFF000000 | c[2] * 4.05 << 16 | c[1] * 4.05 << 8 | c[0] * 4.05; });
    }

    // --------------------------------------------------------------------------------------------- for testing ---
    /* The panel's buttons set what the rules would have set and put the ball in the hole's mouth: the model does the rest. */
    toHole(f) {
      if (this.show || this.S.state === ST_OVER) this.reset(this.robot);
      const S = this.S, T = this.D.table.hole;
      if (S.fin) S.fin = S.locks = 0;
      f(S);
      S.state = ST_PLAY; S.gate = 0; S.charge = 0; S.bonus_hold = 0; S.hole_serve = 0; S.level = 0; S.tilted = 0; S.cool_hole = 0; S.fside = [0, 0, 0];
      S.x = T.x; S.y = T.y; S.vx = S.vy = 0; S.reg = S.region(S.x, S.y); this.ball.x = null;
    }
    mode(n) { this.toHole(S => { S.lock_lit = 0; S.hole_lit = 1; S.next_mode = n; }); }
    lock(n) { this.toHole(S => { S.lock_lit = 1; S.locks = n - 1; }); }
  }

  const codes = s => Array.from(s, c => ({"←": 128, "→": 129, "↑": 130, "↓": 131})[c] || c.charCodeAt(0));
  function lampShow(s) {                           // sim/ATTRACT.md, "The bytes"
    const b = b64(s), out = [];
    let o = 2;
    if (b[0] !== 1) throw Error("a lamp show of version " + b[0]);
    while (out.length < b[1]) {
      const n = b[o], k = b[o + 3], g = {period: b[o + 1], phase: b[o + 2], lamps: [...b.subarray(o + 5, o + 5 + n)], steps: []};
      for (let i = 0; i < k; i++) g.steps.push(b[o + 5 + n + i * 2] | b[o + 6 + n + i * 2] << 8);
      o += 5 + n + 2 * k; out.push(g);
    }
    return out;
  }
  function helpPages(D) {                          // sim/HELP.md, "The bytes"
    const b = b64(D.chunk), n = b[1], w = o => b[o] | b[o + 1] << 8, str = o => { const e = b.indexOf(0, o); return [[...b.subarray(o, e)], e + 1]; };
    if (b[0] !== 1) throw Error("help pages of version " + b[0]);
    const d = {colours: [0, 1, 2, 3].map(i => [...b.subarray(4 + 3 * i, 7 + 3 * i)]), glyphs: b.subarray(18 + 2 * n, 18 + 2 * n + 8 * b[2]), font: b64(D.font), foot: str(w(16))[0], titles: D.titles, pages: []};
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
    d.first = d.pages[0].items.filter(it => it.k !== 4 || it.row < 10);
    return d;
  }
  Object.assign(Game.prototype, {                  // what the page asks of any table (README.md)
    tap(bit) { this.latch |= bit; }, top() { return Math.round(this.cam.at); }, ended() { return !this.show && this.S.state === ST_OVER; }, score() { return this.S.score; },
    paintTube(out) { if (!this.help) return false; for (let i = 0; i < this.tube.length; i++) out[i] = this.tubeLut[this.tube[i]]; return true; }
  });

  // ---- the words beside the picture ----------------------------------------------------------------------------------
  const LANE = ["left", "middle", "right"], PULL = ["a long pull, past two brass marks", "a pull past one brass mark", "a tap"];
  const GOAL = {
    over: () => "Game over. Press a key to play again.",
    bonus: S => `Ball ${S.ball - 1} is over. Bonus ${commas(S.last_bonus)}.`,
    tilt: () => "Tilted. The flippers are dead until the next ball.",
    plunge: S => `Aim for the ${LANE[S.skill_lane]} top lane: ${PULL[S.skill_lane]}.`,
    mode1: () => "Time Dilation: every score is doubled.",
    mode2: () => "Gravity Shift: shoot the black hole for 10,000.",
    mode3: () => "Lights Out: the ramp and the orbits score five times as much.",
    mode4: () => "Hawking Radiation: hit the bumpers. Each hit is worth more.",
    mode5: () => "Spaghettification: every target is worth 2,500.",
    lock: S => `A lock is lit. Shoot the black hole to lock ball ${S.locks + 1} of 3.`,
    hole: S => "The hole is open. Shoot it to start " + ["", "Time Dilation", "Gravity Shift", "Lights Out", "Hawking Radiation", "Spaghettification"][S.next_mode] + ".",
    skill: () => "Skill shot: drop into the blinking top lane for 5,000.",
    finale: S => `Ball ${S.fin} of 3 is loose. The jackpots are lit, and the hole pays ${commas(S.fin_v)}.`,
    finwait: S => `The Singularity. Ball ${S.fin} of 3 is about to be let go.`,
    fintotal: S => `The Singularity is over. It made ${commas(S.fin_v)}.`,
    ramp: () => "Shoot the ramp to open the black hole, or spell HORIZON to light a lock."
  };
  root.Flip.table("event-horizon", {
    load: D => Game.load(D),
    accent: ["#5b3fd6", "#35209a"],
    act: {name: "Plunger", bit: K_PLUNGE, keys: ["Space", "ArrowDown"], does: "plunger: hold, then let go", short: "PLUNGER", tip: ": hold, let go"},
    flippers: ["left flipper", "right and upper flippers"],
    touch: "Hold Plunger and let go to send the ball.",
    about: "<p>A pinball table round a black hole. The hole pulls at the ball, and most of what the table has to give comes out of it.</p>",
    play: ["Hold the plunger and let go. How far you pull picks a top lane, and the blinking one pays 5,000.",
      "Shoot the ramp, the violet track, from the left flipper. It opens the black hole.",
      "Shoot the hole while it is open. It starts one of five modes for 20 seconds, and the display says what pays.",
      "Knock down the seven yellow HORIZON targets with the small upper flipper. That lights a lock: shoot the hole to lock the ball.",
      EV.FINALE ? "Lock three balls for the Singularity: 100,000. Then the three come back one at a time, with jackpots lit and the hole paying more for each one you make." : "Lock three balls for the Singularity: 100,000."],
    stats: g => { const S = g.S; return [["Score", commas(S.score)], ["Ball", S.ball + " of 3"], ["Locks", S.locks + " of 3"], ["Bonus", "×" + S.mult]]; },
    goal: g => g.show ? "Press a key to play." : GOAL[g.objective()](g.S),
    test(box, g, add) {
      add("Start a mode", FF.MODE_NAMES.slice(1).map((n, i) => [n[0] + n.slice(1).toLowerCase(), () => g.mode(i + 1)]));
      add("Lock a ball", [1, 2, 3].map(n => [n < 3 ? "Lock " + n : "Lock 3: Singularity", () => g.lock(n)]));
    }
  });
  root.EventHorizon = {Game, Robot, GOAL};
})(window);
