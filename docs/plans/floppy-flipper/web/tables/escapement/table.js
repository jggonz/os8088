/* ESCAPEMENT for the page: what is seen and heard of the model, the robot, and the words beside the picture.
 *
 * The rules are ../../../esc/esim.js's, which is before this in the file, and none is written again here. What each run of
 * colours shows is the played page's (../../../clockwork/tower/play.src.html, pose() and lamps()); which clip is up is the
 * model's own word for it; which page of words, ../../../esc/clips/ECLIPS.md's table; which sound, ../../../esc/music/sfx.map,
 * and what the music does EMUSIC.md's "What the engine does". The show between games is ../../../esc/ATTRACT.md's, by eshow.py's
 * bytes, and the help pages are ehelp.py's.
 *
 * THE PALETTE IS SPLIT (FLIPPER-SPEC 111): entries 192 to 255 and art 48 to 63 are one thing in the top 200 lines and
 * another from line 424 on, and nothing between uses them. The game rewrites them as the view crosses the gap; here the
 * whole table is drawn at once, so there are two sets of colours and each line is painted with its own.
 */
(function (root) {
  "use strict";
  const E = root.ESCAPE, EV = E.EV, {W, VIEW, line, commas, b64, inflate, Rolling, Camera, Dots, rules, lampShow, helpPages, helpKeys, helpDraw} = root.FlipKit, H = 640;
  const {ST_PLAY, ST_WAIT, ST_CARRY, ST_DRAINED, ST_OVER, ST_RAIL, ST_BOX, ST_FREEZE, ST_CATCH, ST_BACK} = E;
  const RATE = 140, IMAGE = 35, GAP = 312, HALF = 0.164;       // steps a second; a line between the ends; the displays' half blink
  const FLOOR = 0xC000;                            // (a place kept for time running back is on the rail from here up: esim.js ON_RAIL)
  const JOBS = ["WIND THE SPRING", "SET THE SIGNALS", "WAKE THE MUSIC", "CATCH THE MICE", "START THE CLOCK"], SONGS = ["GRANDFATHER'S", "MOUNTAIN KING", "GREENSLEEVES"], TUNES = ["clock", "king", "green"];
  const [N_SAVE, N_LATCH, N_BACKS, N_MID] = [5, 6, 8, 10];       // a night's numbers (esim.js)

  /* THE WHEELS MARCH (esc/ROUND7.md, 10; the owner's experiment). While Mountain King plays, every wheel goes on ONE TOOTH A BEAT, and where the
   * beat falls is the song's: its bars in rows, a pattern at a time (../../../esc/music/emusic.py, king()), two beats each. MARCH is a run's steps
   * a beat, and the frame it is in on the beat: the one in which its arms jump to the next place, so that they jump ON the beat. null: as
   * they were. (index.html?gears=still#escapement is the same page as it was, to put beside it.) */
  const MARCH = /[?&]gears=still\b/.test(root.location ? root.location.search : "") ? null : {train: [5, 3], works: [4, 2], clockrim: [8, 4], floor: [4, 0], barrel: [5, 0]};
  const ROW = 21845 / 1193182, REST = 40, BARS = [[51, 50, 50, 49], [50, 49, 48, 47, 46], [43, 42, 41, 39, 38, 37], [36, 36, 35, 34, 34, 33, 32], [32, 31, 31, 30, 30, 29, 29, 28],
    [28, 27, 27, 27, 27, 26, 27, 25, 26], [27, 26, 27, 27, 26, 27, 27, 26, 27]];      // a row's seconds; the rows before the first beat
  function beats(ord, row) {                       // how many beats of the song are gone (before the first: less than none)
    let b = 0, r = row - (ord ? 0 : REST), i = 0;
    for (let p = 0; p < ord; p++) b += BARS[p].length;
    while (i < BARS[ord].length - 1 && r >= BARS[ord][i]) r -= BARS[ord][i++];
    return 2 * (b + i + r / BARS[ord][i]);
  }

  // ---- the robot: esc/echecks.py's Clumsy, which flips when the ball is over a flipper and misses one arrival in three --------------
  /* What it misses is a ball that comes fast. One that lies or rolls on a flipper (LIE steps of it) it always strikes, somewhere on
   * the outer half: watched as it rolled off, that was a third of all the balls it lost, and people remarked on it. */
  const LIE = 14, MISS = 0.33;
  class Robot {
    constructor(S, seed) {
      this.S = S; this.r = seed * 7919 + 1; this.hold = [0, 0, 0, 0]; this.rest = [0, 0, 0, 0]; this.th = [8, 8, 8, 8]; this.mute = [0, 0, 0, 0]; this.near = [0, 0, 0, 0]; this.lain = [0, 0, 0, 0]; this.at = [0.6, 0.6, 0.6, 0.6]; this.wait = 0; this.pull = 0;
      this.F = S.FL.map(f => ({x: f.px / 256, y: f.py / 256, len: f.len / 256, dir: f.dir, key: f.key, c: Math.cos(f.rest * Math.PI / 512), s: Math.sin(f.rest * Math.PI / 512)}));
    }
    rnd() { this.r = (Math.imul(this.r, 1103515245) + 12345) & 0x7FFFFFFF; return (this.r >> 8) / 0x800000; }
    keys() {
      const S = this.S, st = S.state;
      let k = 0;
      if (st === ST_WAIT) {                        // when the display has been read, a pull of any length
        if (!this.pull) { this.wait = 200 + this.rnd() * 100; this.pull = 20 + this.rnd() * 110; }
        if (this.wait > 0) this.wait--; else if (this.pull > 1) { this.pull--; k = 4; }
        return k;
      }
      this.pull = 0;
      if (st !== ST_PLAY && --this.wait < 0) { this.wait = 60 + this.rnd() * 300 | 0; k = this.rnd() < 0.5 ? 1 : 2; }      // a song, or the points
      const x = S.x / 256, y = S.y / 256;
      for (const i of [2, 3, 0, 1]) {
        const f = this.F[i], rx = x - f.x, ry = y - f.y, near = st === ST_PLAY && Math.hypot(rx, ry) < f.len + 40;
        if (near && !this.near[i]) { this.mute[i] = this.rnd() < MISS; this.at[i] = 0.5 + this.rnd() * 0.4; }
        this.near[i] = near;
        const u = rx * f.c + ry * f.s, h = (ry * f.c - rx * f.s) * f.dir, on = near && u > 0 && u < f.len + 5 && h > 0 && h < 15;
        this.lain[i] = on ? this.lain[i] + 1 : 0;
        if (this.hold[i] > 0) { k |= f.key; if (--this.hold[i] === 0) { this.rest[i] = 12; this.th[i] = 2 + this.rnd() * 20; } continue; }
        if (this.rest[i] > 0) { this.rest[i]--; continue; }
        if (this.lain[i] > LIE && u > f.len * this.at[i]) { k |= f.key; this.hold[i] = 24; continue; }
        if (!near || this.mute[i]) continue;
        if (u > 4 + this.rnd() * 14 && u < f.len + 5 && h > 0 && h < 14 + this.th[i]) { k |= f.key; this.hold[i] = 24; }
      }
      return k;
    }
  }

  class Game {
    static async load(D) {
      const g = new Game(), t = D.table, raw = await inflate(D.tablebin), C = D.colours;
      g.D = D; t.data = {};
      for (const k in t.blobs) t.data[k] = raw.slice(t.blobs[k][0], t.blobs[k][0] + t.blobs[k][1]);
      g.plate = await inflate(D.plate); g.cover = await inflate(D.cover); g.base = b64(D.pal); g.low = b64(D.low);
      const rgb = await inflate(C.rgb), cut = (r, n) => { r.f = Array.from({length: r.k}, (q, i) => rgb.subarray(r.at + 3 * n * i, r.at + 3 * n * (i + 1))); };
      g.run_ = {};
      for (const r of C.runs) { cut(r, r.n); if (r.on !== undefined) { r.on = rgb.subarray(r.on, r.on + 3 * r.n); r.off = rgb.subarray(r.off, r.off + 3 * r.n); } g.run_[r.name] = r; }
      for (const s of Object.values(C.looks)) { if (s.art) s.art = b64(s.art); if (s.low) s.low = b64(s.low); for (const n in s.runs) cut(s.runs[n], g.run_[n].n); }
      cut(C.strike, g.run_.rings.n);
      const cl = await inflate(D.clips.px);
      let o = 0;
      g.clips = {};
      for (const [name, n] of D.clips.list) {
        const px = new Uint8Array(n * 1536);
        for (let q = 0; q < px.length; q++) px[q] = cl[o + (q >> 2)] >> (q & 3) * 2 & 3;
        o += px.length >> 2; g.clips[name] = {name, n, px};
      }
      for (const p of [...D.flippers.flat(), ...D.plunger.poses]) p.data = await inflate(p.px);
      for (const k of ["frames", "blur"]) D.ball[k] = await inflate(D.ball[k]);
      g.ballPal = b64(D.ball.pal); g.flare = D.ball.flare.frames.map(b64);
      g.along = []; for (const p in t.piece_first) for (let i = t.piece_first[p], at = 0; i <= t.piece_last[p]; i++) { g.along[i] = at; at += t.segs[i].len; }      // how far up its piece each segment of the rail begins
      g.height = H; g.buf = new Uint8Array(W * H); g.pal = new Float32Array(768); g.lutTop = new Uint32Array(256); g.lutLow = new Uint32Array(256);
      g.dots = new Dots(); g.cam = new Camera(H); g.sound = () => {}; g.best = 0; g.seen = {clips: {}, pages: {}, looks: {}, sfx: {}, songs: {}};
      g.beat = lampShow(D.show.chunk); g.tube = new Uint8Array(W * VIEW); g.book = helpPages(D.help, D.help.rows[1], D.help.rows[0]);
      g.reset(true); g.enter();
      return g;
    }

    // ------------------------------------------------------------------------------------------------- the game ---
    reset(robot) {
      const at = this.cam.at;
      this.S = new E.ESim(this.D.table, this.D.K, this.D.TAB); rules(this.S, this.rules);
      this.robot = !!robot; this.bot = new Robot(this.S, (Date.now() & 0xFFFF) | 1);
      this.cam = new Camera(H); this.cam.at = at;
      this.now = 0; this.owed = 0; this.latch = 0; this.prev = 0; this.at = {}; this.phase = {}; this.bird = 0; this.vy = 0; this.hitAt = -9;
      this.ball = new Rolling(this.D.ball.poles, this.D.ball.start);
      this.msg = null; this.shown = null; this.turn = 0; this.page = ""; this.lit = 0; this.beaten = false;
      this.last = 0; this.ask = null; this.joint = -1; this.wake = 0; this.later = false; this.show = this.coming = this.help = null;
      this.sound("song", TUNES[0], 0);
    }
    /* A game asked for from the show: all is as a new game has it as the view LEAVES, and it begins when the view is at the ball
     * and the show has had its images to be out of the way. The show's song goes on till then. */
    start(robot) {
      if (!this.show) { this.reset(robot); return; }
      this.hush(() => this.reset(robot)); this.coming = {t: 0};
    }
    hush(f) { const s = this.sound; this.sound = () => {}; try { f(); } finally { this.sound = s; } }
    since(k) { return this.at[k] === undefined ? 99 : (this.S.t - this.at[k]) / RATE; }          // seconds
    /* what the ball was doing when the table was stopped, or is doing */
    get doing() { const S = this.S; return S.state === ST_FREEZE ? S.fz_st : S.state; }
    get night() { return this.D.K.NIGHTS[this.S.row]; }

    /* `dt` seconds of play with `keys` down */
    run(dt, keys) {
      const S = this.S;
      if (this.help) { this.idle(dt); return; }    // the game stands, and the colours turn
      if (this.show) { this.tickShow(dt); return; }
      if (this.coming) {
        this.idle(dt); this.coming.t += dt; this.latch = 0; this.cam.tick(dt, () => this.look_());
        if (this.cam.at === this.foot() && this.coming.t * IMAGE >= this.D.show.wait) { this.coming = null; this.sound("song", TUNES[0], 0); }
        return;
      }
      this.owed += dt * RATE;
      let n = Math.floor(this.owed);
      this.owed -= n;
      if (this.latch & ~keys && n) { this.step(keys | this.latch); n--; }       // a tap shorter than a refresh still counts
      if (n >= 0) this.latch = 0;
      while (n-- > 0) this.step(keys);
      if (S.state === ST_FREEZE) this.now += dt;   // the table stopped: every wheel with it
      else {
        this.idle(dt, S.state === ST_BACK ? -1 : 1);
        const to = S.bird_t ? 3 : 0; this.bird += Math.sign(to - this.bird) * Math.min(Math.abs(to - this.bird), dt * 9);
      }
      this.words(dt);
      if (this.ballSeen() && S.state !== ST_FREEZE) this.ball.to(S.x / 256, S.y / 256, dt); else if (S.state !== ST_FREEZE) this.ball.x = null;
      this.cam.tick(dt, () => this.look_());
      if (this.ask) { const [f, s] = this.ask; this.sound("fx", f, s); this.seen.sfx[this.D.sound.sfx[f]] = 1; this.ask = null; }
    }
    idle(dt, way = 1) {                            // what only turns
      this.now += dt;
      const b = way > 0 && !this.help && MARCH ? this.beat_() : null;
      for (const r of this.D.colours.runs) if (r.kind === "cycle" && r.name !== "pendulum") this.phase[r.name] = b !== null && MARCH[r.name] ? b * MARCH[r.name][0] + MARCH[r.name][1] : (this.phase[r.name] || 0) + dt * 1000 / this.of(r).ms * this.pace(r.name) * way;
    }
    hears(w, at) { this.heard = w && {song: w[0], fit: w[1], ord: w[2], row: w[3], at}; }      // the sound says where its song is, and when that is heard
    /* The beat Mountain King is on, or null: another song, its quiet dress, a sting over it, none. Without a sound to ask, the song's own seconds */
    beat_() {
      const S = this.S, h = this.heard, was = this.beaten_;
      let b = null;
      if (h !== undefined) {                       // (what is told each eighth row and then not again has stopped)
        const on = h && h.song === "king" && h.fit === 1, late = on ? (performance.now() - h.at) / 1000 : 9;
        if (late < 0.4) b = beats(h.ord, Math.min(239.9, Math.max(0, h.row + late / ROW)));
      } else if (S.song === 2 && !S.mid) {
        const t = (S.K.SONG_T - S.song_t) / 10;
        this.sung = Math.abs(this.sung - t) < 0.2 ? this.sung + (this.now - this.sungat) : t; this.sungat = this.now;
        const r = this.sung / ROW; b = beats(Math.min(6, Math.floor(r / 240)), r % 240);
      } else this.sung = -9;
      return this.beaten_ = b !== null && was !== null && was > b && was < b + 0.5 ? was : b;      // (never back by a hair)
    }
    pace(n) {                                      // how fast a run that turns goes now
      if (n === "barrel") return this.S.song || this.doing === ST_BOX || this.since("SPIN") < 0.75 ? 1 : 0;      // the spinner is on the drum's arbor: a ball that goes by turns both
      if (n === "chain" && this.pull) return this.S.charge < this.S.K.PULL_MAX ? 0.85 : 0;            // the plunger's screw: its thread goes down as fast as the cup, and stands when that does
      return n === "vane" ? Math.max(0.12, 2.5 - 1.4 * this.since("VANE")) : 1;
    }

    step(keys) {
      const S = this.S;
      if (this.robot) keys = this.bot.keys();
      const down = keys & ~this.prev & 3, up = this.prev & ~keys & 3;
      this.prev = keys;
      S.step(keys);
      if (!S.tilted && S.state !== ST_OVER) {      // one key is two flippers: the sound is of the one in the view
        const high = y => { const l = line(y) - this.top(); return l > 0 && l < VIEW; };
        if (down & 1) this.fx(high(S.FL[0].py) || !high(S.FL[2].py) ? "KEY_LEFT" : "KEY_LEFT_TOP");
        if (down & 2) this.fx(high(S.FL[1].py) || !high(S.FL[3].py) ? "KEY_RIGHT" : "KEY_RIGHT_CLAW");
        if (up && !down) this.fx("KEY_UP");
      }
      if (S.state === ST_WAIT && S.charge && S.charge < S.K.PULL_MAX && S.charge % 16 === 1) this.fx("WINDING", 0, S.charge * 112 / S.K.PULL_MAX | 0);
      if (S.state === ST_RAIL) { const j = Math.floor((this.along[S.seg] + S.s) / 6144); if (j !== this.joint) { if (this.joint >= 0) this.fx("RAIL_JOINT"); this.joint = j; } } else this.joint = -1;      // a joint each 24 units
      this.answer();
      if (this.later && S.rn >= 60) this.turnBack();
      if (!this.robot && S.score > this.best) { this.beaten = true; this.best = S.score; }
    }
    answer() { const S = this.S, ev = S.ev; for (let i = 0; i < ev.length; i++) this.event(E.EV_NAMES[ev[i] >> 8], ev[i] & 255); }

    // ------------------------------------------------------------------------------------------------ the sound ---
    fx(row, a, strength = 0) {                     // of what one image asks for, the highest priority; the later of two equal
      const r = this.D.sound.events[row], P = this.D.sound.prio;
      if (!r || r.fx === null) return;
      const n = r.fx + (r.fam === null ? 0 : a - r.fam);
      if (!(this.ask && P[this.ask[0]] > P[n])) this.ask = [n, strength];
    }
    sting(s) { this.sound("sting", s); this.seen.songs[s] = 1; }
    cut(s, flags, fit) { this.sound("cut", s, flags, fit); this.seen.songs[s + fit] = 1; }       // a song and its dress in one message
    want() {                                       // what should be playing: a song, or "" for silence
      const S = this.S;
      return S.state === ST_OVER || this.show || this.coming ? "eattract" : S.mid ? "midnight" : this.doing === ST_BOX ? "" : TUNES[this.last];
    }
    tune() {                                       // for a sound that has only now been turned on
      const w = this.want();
      return [["song", w || null, w === "midnight" ? this.last : this.S.song && w ? 1 : 0]];
    }
    music(name, a) {
      const S = this.S, mid = S.mid && name !== "MIDNIGHT", T = TUNES;
      if (name === "GRAB" && !mid) this.sound("song", null);        // the box is silent while it is asked
      else if (name === "SONG") { this.last = a; if (!mid) this.cut(T[a], 1, 1); }                  // (nothing plays, or a sting does: at once, or after it)
      else if (name === "SONGEND") { if (!mid) this.sound("fit", 0); }                              // heard at the next bar
      else if (name === "MIDNIGHT") this.cut("midnight", 0, this.last);
      else if (name === "RUNS" || name === "MISSED") { this.sting(name === "RUNS" ? "sruns" : "smissed"); this.cut(T[this.last], 1, 0); }
      else if (name === "TURNBACK") this.sting("sback" + this.last);
      else if (name === "GAMEOVER") { this.sting(this.beaten ? "sbest" : "sover"); this.cut("eattract", 1, 0); }
      else if (name === "JOB" || name === "TILT" || name === "LOST") this.sting({JOB: "sjob", TILT: "stilt", LOST: "slost"}[name]);
    }

    /* EVERY EVENT: its sound, what the music does, and what the display says */
    event(name, a) {
      const S = this.S, N = this.night, dbl = S.song ? 2 : 1, i = S.ask;
      if (name === "GAMEOVER") this.beaten = this.beaten && !this.robot;
      this.at[name] = this.at[name + a] = S.t;
      this.fx(name === "LAUNCH" && S.clip === 1 ? "FIRST_LAUNCH" : name, a);
      this.music(name, a);
      if (/^(FLIP|CUP|BOB|WHEEL|HEAD|BIRD)$/.test(name) && this.now - this.hitAt > 0.34) this.hitAt = this.now;
      if (name === "LEVER") this.lever = a;
      switch (name) {
        case "SERVE": this.turn = 0; if (this.msg && this.msg.page !== "saved") this.msg = null; break;
        case "LAUNCH": this.msg = null; if (S.clip === 1) this.say("job", 2.5, 1); break;
        case "JOB": {                              // over whatever is up (esc/ROUND7.md, 6). In the box the choice of a song would lie over it: a page of its own, before the choice
          const v = {HOUR: S.hour, POINTS: commas((a & E.ASKED ? 20000 : 10000) * dbl)}, then = ["job", 2.5, 1];
          if (S.done >= 5) break;                  // (the fifth is midnight's to say)
          if (S.state === ST_BOX) { this.wake = S.K.HOLD_WAKE; this.say("awake", this.wake / RATE, 9, v, then); }
          else this.say(N[N_BACKS] === 1 || !(S.done & 1) ? "oclock" : "oclock2", 2.5, 9, v, then);
          break;
        }
        case "GRAB":                               // the ball that counts and does not end the job: that is said where a job's end would be
          this.msg = null; this.wake = 0;
          if (!S.mid && S.did[2] < N[2]) { this.wake = S.K.HOLD_WAKE; this.say("begun", this.wake / RATE, 9, {DID: S.did[2], NEED: N[2]}, ["job", 2.5, 1]); }
          break;
        case "HOOT": this.say("hoot", 1, 5, null, ["job", 2.5, 1]); break;
        case "MIDNIGHT": this.msg = null; this.say("mstart", 2, 9, {SECS: N[N_MID] / 10}); break;
        case "RUNS": this.msg = null; this.say("up", 3, 9, null, ["job", 2.5, 1]); break;
        case "MISSED": this.msg = null; this.say("again", 2.5, 9, null, ["job", 2.5, 1]); break;
        case "BIRD": this.say("catchset", 2, 6); break;
        case "LEVER": this.say("rail" + (a + 1), 2, 4); break;
        case "SLIP": this.say("slip", 2, 3); break;
        case "UP": this.say("climb", 1.5, 4); break;
        case "ROUND": this.say("toowl", 1.5, 4); break;
        case "TRAP": if (a) this.say("claw", 1.5, 4); break;
        case "HUNT": this.say(a > 1 ? "hunt" : "siding", 1.5, 4, {N: a, POINTS: commas(1000 * a * dbl)}); break;
        case "STRIKE": if (S.did[4] < N[4]) this.say("ticks", 1.5, 3, {LEFT: N[4] - S.did[4]}); break;
        case "UNDER": this.say("under", 1.5, 3); break;
        case "MOUSE": this.say("mousep", 1.5, 4, {LEFT: (S.drops & 1) + (S.drops >> 1 & 1) + (S.drops >> 2 & 1)}); break;
        case "LATCHED": {                          // the third mouse may have done the job too: the hour first, and then the drop
          const v = {SECS: Math.ceil(S.latch_t / 10)}, m = this.msg;
          if (m && /^oclock/.test(m.page)) m.then = ["latched", 2, 7, v, m.then];
          else if (!S.mid && S.did[3] < N[3]) this.say("away", 2, 7, {DID: S.did[3], NEED: N[3]}, ["latched", 2, 7, v, ["job", 2.5, 1]]);      // the night wants more than three
          else this.say("latched", 2, 7, v);
          break;
        }
        case "UNLATCHED": this.say("unlatched", 1.5, 2); break;
        case "MICE": this.say("mice", 1.5, 2); break;
        case "FORWARD": this.say("forward", 1.5, 4); break;
        case "SPRING": this.say("caught", 1, 5); break;
        case "SAVED": this.msg = null; this.say("saved", 2.5, 5); break;
        case "TILTWARN": this.say("warn", 1.5, 8); break;
        case "TILT": case "TURNBACK": case "CAUGHT": case "GAMEOVER": this.msg = null; break;
      }
      if (i !== S.ask) this.turn = 0;
    }

    // ---------------------------------------------------------------------------------------------- the display ---
    /* A message stands its time, spent only while it is up; the newest takes its place unless what is there matters more and
     * has not been up a second. `then` is what follows it. */
    say(page, left, rank, v, then) {
      const m = this.msg;
      if (m && m.rank > rank && m.up < 1) return;
      if (this.S.mid && !/^(mstart|warn|saved|caught)$/.test(page)) return;       // at midnight only the strokes are shown
      this.msg = {page, left, rank, v, then, up: 0}; this.turn = 0;
    }
    words(dt) {
      const m = this.msg;
      this.turn += dt;
      if (!m || this.shown !== m || this.S.state === ST_FREEZE) return;
      m.up += dt;
      if ((m.left -= dt) <= 0) { this.msg = null; if (m.then) this.say(...m.then); this.turn = 0; }
    }
    /* the clip that is up, and its picture: the model says which and how long the ball is held */
    clip() {
      const S = this.S, K = S.K, c = this.clips[E.CLIP_NAMES[S.clip]], st = S.state;
      if (!c) return null;
      let e = 0;                                   // steps since it began
      if (st === ST_CARRY) { const L = S.path ? K.UNDER_LEGS : K.LAUNCH_LEGS; for (let i = 0; i <= S.leg && i < L.length; i++) e += i < S.leg ? L[i][0] : L[i][0] - S.legn; }
      else if (st === ST_BOX) e = K.HOLD_BOX + this.wake - S.timer;
      else if (st === ST_FREEZE) e = {midnight: K.HOLD_MIDNIGHT, runs: K.HOLD_RUNS, missed: K.HOLD_MISSED}[c.name] - S.timer;
      else if (st === ST_DRAINED) e = K.HOLD_TILT - S.timer;
      else e = S.t - this.at[st === ST_BACK ? "TURNBACK" : "GAMEOVER"];
      const k = Math.floor(e * 12 / RATE);
      if (st === ST_BACK) return [c, k % c.n];
      if (st === ST_CARRY && k >= 8 && this.msg && /^oclock/.test(this.msg.page)) return null;      // the mouse the run took was the last she wanted: that is said before the ball is out
      return k < c.n ? [c, Math.max(0, k)] : st === ST_BOX || st === ST_OVER ? null : [c, c.n - 1];
    }
    pageNow() {                                    // a page's name, or the message that is up
      const S = this.S, st = S.state, m = this.msg, A = this.D.show;
      if (this.show) { const p = A.pages[this.show.page] || "three"; return p === "high" && !this.best ? "atitle" : p; }       // (no best yet: the name again)
      if (this.coming) return "open1";
      if (st === ST_OVER) { const n = this.beaten ? 12 : 8, t = this.since("GAMEOVER") % (n + 4 * this.board.has); return t >= n ? "three" : t < 4 ? this.beaten ? "newhigh" : "over" : t < 8 && this.beaten ? "over" : "high"; }
      if (S.tilted) return "tilted";
      if (st === ST_BOX) return m && (m.page === "awake" || m.page === "begun") ? m : "song" + (S.pick + 1);
      if (st === ST_CATCH) return S.well === 1 ? "caught" : "turnback";
      if (st === ST_WAIT && !S.charge && m && m.page === "saved") return m;
      if (st === ST_WAIT) return S.charge || S.ball > 1 || S.saved || S.score ? "hold" : ["open1", "open2", "open3", "hold"][Math.floor(this.since("SERVE") / 2.4) & 3];
      if (m) return m;
      if (S.mid) return "strike";
      const t = this.turn;
      if (S.song) return t % 6 < 3 ? "playing" : "stand";
      return t % 8 < 6 ? "stand" : t % 16 < 8 ? "job" : "work";
    }
    values() {
      const S = this.S, N = this.night, i = Math.min(4, S.ask), v = {
        SCORE: commas(S.score), HIGH: commas(this.best), BALL: S.ball, JOB: JOBS[i], DID: Math.min(S.did[i], N[i]), NEED: N[i], HOUR: S.hour, NIGHT: S.night, BACK: S.back, STROKES: S.strokes,
        WORK: 60 * S.did.reduce((a, d, k) => a + Math.min(d, N[k]), 0) / (N[0] + N[1] + N[2] + N[3] + N[4]), SECS: Math.ceil((S.mid ? S.mid_t : S.song_t) / 10), TIME: 60 * S.mid_t / N[N_MID],
        SONG: SONGS[S.song ? S.song - 1 : S.pick], PULL: 60 * S.charge / S.K.PULL_MAX};
      for (let k = 0; k < 5; k++) v["J" + k] = +(S.did[k] >= N[k]);
      return v;
    }
    drawDots() {
      const c = this.clip();
      if (c) { this.dots.d.set(c[0].px.subarray(c[1] * 1536, c[1] * 1536 + 1536)); this.shown = c[0]; this.page = "clip " + c[0].name; this.seen.clips[c[0].name] = 1; return; }
      const p = this.pageNow(), balls = this.S.balls, m = typeof p === "string" ? null : p;
      if (p === "three" ? this.board.three(this.dots.d) : this.board.draw(this.dots.d)) { this.shown = p; this.page = "board"; return; }
      let name = m ? m.page : p;
      if (name === "job") { const i = Math.min(4, this.S.ask); name = i === 2 && this.S.song ? "begun" : i === 3 && !this.S.drops ? "away" : name + (i + 1); }      // she asks for what must wait only when nothing else is left: why, then
      let P = this.D.pages.pages[name];
      if (P && balls !== 3) P = {...P, elements: P.elements.map(e => e.s ? {...e, s: e.s.replace("{BALL} OF 3", "{BALL} OF " + balls)} : e)};       // (the words are a game of three's)
      if (!P) throw Error("no page " + name);
      this.shown = p; this.page = name; this.seen.pages[name] = 1;
      for (const w of this.dots.page(P, this.D.fonts, this.D.pages.sprites, m && m.v ? {...this.values(), ...m.v} : this.values(), !(Math.floor(this.now / HALF) & 1))) (this.wide || (this.wide = {}))[w] = 1;
    }

    // --------------------------------------------------------------------------------------------- the colours ---
    look() {                                       // which of the five the table wears
      const S = this.S;
      return S.state === ST_BACK ? "back" : S.state === ST_OVER ? "work" : S.hour === 12 ? "midnight" : S.song === 2 ? "king" : S.song === 3 ? "green" : "work";
    }
    of(r) { return this.D.colours.looks[this.look()].runs[r.name] || r; }         // a run as that look has it
    armed() { const S = this.S; return !S.tilted && S.state !== ST_OVER && !!(S.save_t || S.back); }
    pose(n) {                                      // which picture of a run that is SET by the game's state; -1: it turns
      const S = this.S, now = this.now;
      switch (n) {
        case "owl": {
          if (S.state === ST_OVER) return 0;
          const t = this.since("JOB"), h = this.since("HOOT"), q = now % 4.7;
          if (t < 1.6) return t % 0.5 < 0.1 ? 1 : 2;                    // pleased
          if (h < 0.75) return h < 0.12 ? 1 : h < 0.3 ? 0 : h < 0.42 ? 1 : 2;
          return q < 0.08 ? 1 : q < 0.15 ? 0 : q < 0.22 ? 1 : now % 11 < 1 ? 2 : 3 + (S.mid ? 0 : E.JOB_AT[Math.min(4, S.ask)]);      // a blink; a look at you; or at what she wants
        }
        case "cuckoo": return Math.round(this.bird);
        case "points": return S.points;
        case "trapbox": return +(S.dest === 0 && !S.song);
        case "trapclaw": return +(S.dest === 1);
        case "hand": return S.hour % 12;
        case "mouse0": case "mouse1": case "mouse2": {        // up: he looks, and sniffs; caught: he leaps, and is only a stir in the hole as he goes, and as he comes back
          const i = +n[5], hit = this.since("MOUSE" + i);
          if (S.mid && S.drops >> i & 1) return now % 0.5 < 0.25 ? 3 : 1;      // midnight: he flashes white, a light like the others
          return S.drops >> i & 1 ? this.since("MICE") < 0.15 ? 4 : (now * 1.3 + i * 0.37) % 1 < 0.25 ? 2 : 1 : hit < 0.45 ? 3 : hit < 0.6 ? 4 : 0;
        }
        case "arms": return S.dest;
        case "rods": { const t = this.since("LEVER"); return t < 0.7 ? 1 + Math.min(5, t / 0.7 * 6 | 0) : 0; }
        case "well": return S.state === ST_BACK ? 2 + Math.floor(now * 12) % 4 : this.doing === ST_CATCH ? S.well === 2 ? 2 + Math.floor(now * 9) % 4 : 1 : this.since("SPRING") < 0.4 ? 6 : +this.armed();
        case "latch": return +!S.gate;
        case "pendulum": return Math.round(S.phase * this.run_.pendulum.k / 65536) % this.run_.pendulum.k;
      }
      return -1;
    }
    lamps(n) {                                     // a run of lamps: is the i-th lit?
      const S = this.S, now = this.now, bl = now % 0.5 < 0.25, over = S.state === ST_OVER, ask = over || S.mid ? -1 : S.ask, want = ask < 0 ? -1 : E.JOB_AT[Math.min(4, ask)];
      /* AT MIDNIGHT "HIT THE LIGHTS" is true (esc/ROUND7.md): what gives a stroke flashes, and nothing else does. The levers, the keys
       * and the mice themselves; her three eyes, at the clock, the music box and the levers; and the arrows always run, to the ramp, the
       * siding, the mouse run and round the clock. The cups, and the five lamps of the night's work, are dark. */
      if (this.show) return i => (this.show.lit[n] || {})[n === "jobs" ? i % 5 : i] || 0;                  // (the show's own: ATTRACT.md, "The lamps")
      switch (n) {
        case "wish": return i => S.mid ? bl : i === want && bl && (i < 2 || ask === 1);
        case "levers": return i => S.mid || ask === 1 && !(S.levs >> i & 1) ? bl : i === S.dest;
        case "dest": return i => i === S.dest;
        case "jobs": return k => {                // a bulb in two halves (esc/ROUND7.md, 6.2): 0 to 4 the lower ones, 5 to 9 the upper. Begun, the lower is lit; done, both; what the one asked for lacks blinks
          const i = k % 5;
          return !S.mid && (S.did[i] >= (k < 5 ? 1 : this.night[i]) || i === ask && bl);
        };
        case "songs": return i => this.doing === ST_BOX ? S.pick === i && bl : S.song === i + 1;
        case "back": return i => i < S.back;
        case "keys": return i => this.since("KEY" + i) < 0.4 || (S.mid || ask === 0) && (Math.floor(now * 3) + i) % 3 === 0;
        case "cups": return i => !S.mid && this.since("CUP" + i) < 0.2;
      }
      return null;
    }
    colours() {
      const D = this.D.colours, name = this.look(), L = D.looks[name], pal = this.pal, lit = {}, lev = this.since("LEVER"), rung = Math.min(this.since("STRIKE"), this.since("JOB"), this.since("STROKE")) * 1000 / D.strike.ms;
      this.seen.looks[name] = 1;
      for (const r of D.runs) {                    // each run's colours now, once for the two ends
        const p = L.runs[r.name] || r, on = r.on && this.lamps(r.name);
        if (on) {
          const f = lit[r.name] = new Uint8Array(3 * r.n);
          for (let i = 0; i < r.n; i++) f.set((on(i) ? r.on : r.off).subarray(3 * i, 3 * i + 3), 3 * i);
          if ((r.name === "levers" || r.name === "dest") && lev < 0.6 && lev % 0.2 < 0.1) f.fill(255, 3 * this.lever, 3 * this.lever + 3);      // the one just struck
          continue;
        }
        let k = this.pose(r.name);
        if (k < 0) k = (Math.floor(this.phase[r.name] || 0) % p.k + p.k) % p.k;
        lit[r.name] = r.name === "rings" && rung < D.strike.k && name === "work" ? D.strike.f[Math.floor(rung)] : p.f[Math.min(k, p.k - 1)];      // the clock strikes: a ring of light goes out round it
      }
      const h = Math.floor((this.now - this.hitAt) * 1000 / this.D.ball.flare.ms), skin = h >= 0 && h < this.flare.length ? this.flare[h] : this.ballPal;
      for (const [zone, lut] of [["top", this.lutTop], ["low", this.lutLow]]) {
        pal.set(this.base);
        if (L.art) pal.set(L.art);
        if (zone === "low") pal.set(L.low || this.low, 48 * 3);
        pal.set(skin, 64 * 3);
        for (const r of D.runs) if (!r.zone || r.zone === zone) pal.set(lit[r.name], r.start * 3);
        for (let i = 0; i < 256; i++) lut[i] = 0xFF000000 | pal[i * 3 + 2] << 16 | pal[i * 3 + 1] << 8 | pal[i * 3];
      }
    }

    // --------------------------------------------------------------------------------------------- the picture ---
    covered(x, y) { const i = y * W + x; return this.cover[i >> 3] & 128 >> (i & 7); }      // the rail, the owl's head, the cuckoo's roof
    ballSeen() { const S = this.S, st = this.doing; return !(this.show || this.help || st === ST_BOX || st === ST_OVER || st === ST_DRAINED || st === ST_CARRY && S.path); }
    onFloor() { const S = this.S, st = this.doing; return st === ST_PLAY || st === ST_BACK && S.ringb[S.rh] < FLOOR; }
    stamp(px, o, w, h, x0, y0, add, under) {
      for (let j = 0; j < h; j++) { const y = y0 + j; if (y < 0 || y >= H) continue; for (let i = 0; i < w; i++) { const c = px[o + j * w + i], x = x0 + i; if (c !== 255 && x >= 0 && x < W && !(under && this.covered(x, y))) this.buf[y * W + x] = add + c; } }
    }
    /* THE PLUNGER (esc/ROUND7.md, 9): how far it is pulled, in lines; and its pose. 0 is at rest, 1 to 6 its sixths, begun; the last is past its rest: let go, the
     * cup jumps up there, comes back a little under its place, and stands. A short pull jumps less */
    get pull() { const S = this.S; return S.state === ST_WAIT && S.charge ? Math.ceil(S.charge * 6 / S.K.PULL_MAX) : 0; }
    get jump() { const S = this.S; return S.state === ST_CARRY && !S.path ? this.since("LAUNCH") / (S.charge * 6 > 2 * S.K.PULL_MAX ? 1 : .5) : 9; }       // seconds since, a short pull's twice as fast
    plunger() { const t = this.jump; return this.pull || (t < .07 ? this.D.plunger.poses.length - 1 : t < .1 && this.S.charge * 6 > 2 * this.S.K.PULL_MAX ? 1 : 0); }
    render() {
      const S = this.S, D = this.D, B = D.ball, pl = D.plunger.poses[this.plunger()];
      this.buf.set(this.plate);
      this.drawDots(); this.dots.on(this.buf, D.table.displays, 80);
      this.stamp(pl.data, 0, pl.w, pl.h, pl.x, pl.y, 0);
      S.FL.forEach((F, i) => { const s = D.flippers[i], p = s[Math.round(S.fp[i] * (s.length - 1) / F.swing)]; this.stamp(p.data, 0, p.w, p.h, p.x, p.y, 0, true); });
      if (this.ballSeen()) {
        const f = this.ball.frame(this.now), x = S.x >> 8, y = line(S.y) + D.plunger.ball_dy[this.pull], k = -1 - f, q = f < 0 && B.bhot[Math.floor(k / 3)];
        if (f < 0) this.stamp(B.blur, k * 320, 20, 16, x - q[0], y - q[1], 64, this.onFloor()); else this.stamp(B.frames, f * 208, 16, 13, x - 8, y - 6, 64, this.onFloor());
      }
      this.colours();
      if (this.help) { const n = this.help.page; helpDraw(this.book, n, this.tube, this.buf, this.book.looks[n].slice(1)); }
    }
    paint(out) { const b = this.buf, cut = GAP * W; let l = this.lutTop; for (let i = 0; i < b.length; i++) { if (i === cut) l = this.lutLow; out[i] = l[b[i]]; } }

    // ---------------------------------------------------------------------------------------------- the camera ---
    foot() { return this.D.table.displays[1][1] - 14; }      // the foot of the table, and the lower display whole over it, its name too
    look_() {                                      // the owner's DEAD ZONE, a clip's display first (sim/CLIPS-RULE.md)
      const S = this.S, C = this.cam, st = this.doing, T = this.D.table, l = line(S.y);
      const next = st === ST_CARRY ? line((S.path ? T.under : T.launch).at(-1)[1]) : st === ST_BOX ? line(T.drawer[1]) : l;      // where the ball is, or will come out
      // THE MUSIC BOX HAS THE BALL (esc/ROUND7.md, 7 and 7.1): once to where the box, its lamps and the top 12 rows of the lower display are seen, and there it stands, under the
      // lid's clip too, which is drawn for those rows. The ball is thrown out at the top of that view and falls into it: the view waits for it, and does not go up to meet it
      if (S.state === ST_BOX) return C.to(T.displays[1][1] + 24 - VIEW);
      if (S.state === ST_PLAY && S.song_t > S.K.SONG_T - 8 && l - C.at < 50) return;
      if (this.jump < .1) return;                                  // the cup is let go: the view stands till it is at rest, and then goes up
      if (S.state === ST_CARRY || S.state === ST_FREEZE) {
        const box = S.state === ST_FREEZE && st === ST_BOX ? S.fz_t : 0;       // (the table stopped with the ball in the box: that hold is still to come)
        const t = this.clipLine(next, S.state === ST_CARRY ? S.legn + (S.path ? S.K.UNDER_LEGS : S.K.LAUNCH_LEGS).slice(S.leg + 1).reduce((a, g) => a + g[0], 0) : S.timer + box);
        return t < 0 ? C.held(next) : C.to(t);
      }
      if (st === ST_WAIT || st === ST_DRAINED || st === ST_OVER) return C.to(this.foot());
      if (st === ST_CATCH) return C.held(l);
      C.follow(l, (st === ST_PLAY ? S.vy : st === ST_BACK ? S.dy : S.v / 8 * T.segs[S.seg].uy / 16384) * 4 / 307.2);      // loose, riding or going back: a ball that moves
    }
    /* a display whole in the view beside line `p`. Where none is near enough the view goes to the one nearest it, and is back
     * in time for the ball: `left` is the steps until it is let go. -1: the ordinary camera */
    clipLine(p, left) {
      const C = this.cam, T = this.D.table, t = C.frame(T.displays, [p]), off = q => { const on = p - q; return on < 50 ? 50 - on : on > 150 ? on - 150 : 0; };      // how far the ordinary camera would be from there
      if (t >= 0) return t;
      const q = T.displays.map(d => Math.max(0, d[3] + 6 - VIEW, Math.min(C.foot, d[1] - 6, p < d[1] ? d[3] + 6 - VIEW : C.foot))).reduce((a, b) => off(b) < off(a) ? b : a), on = p - q;
      return on >= 8 && on < VIEW - 8 || left > 4 * (off(q) / 24 + 6) ? q : -1;
    }

    // ----------------------------------------------------------------------------------- between games: the show ---
    /* THE TOWER DREAMS OF A NIGHT'S WORK (esc/ATTRACT.md, FLIPPER-SPEC 115.4): the view goes up and down the table, and each leg of
     * it is an hour, from seven to twelve. It is the model's own state that is dressed up, and no step is taken: so what the hands,
     * the owl's eyes, the look and the pendulum make of an hour is what a game has them make. Image by image, 35 a second, as the
     * engine's; only the view's place between two images is the page's. */
    enter() {
      const over = this.S.state === ST_OVER, score = this.S.score, cam = Math.round(this.cam.at), A = this.D.show;
      this.hush(() => this.reset(true));
      this.S.score = score; this.S.state = ST_WAIT;                                          // (the last game's score stands)
      this.showFor = A.legs * (this.cam.foot / A.speed + A.hold) / IMAGE;                    // every hour, once
      this.show = {at: 0, owed: 0, cam, from: cam, dir: cam > 0 ? -1 : 1, hold: cam > 0 ? 0 : A.hold, end: true, leg: 0, page: 0, turn: A.page, lit: {}};
      this.cam.at = cam;
      if (!over) this.sound("song", "eattract", 0);                                          // (a game that is over plays it already)
      this.hour(0);
    }
    hour(n) {                                      // so many jobs done, in their order, and the next one asked for
      const S = this.S;
      this.show.leg = n; S.done = S.ask = n; S.hour = 7 + n; S.back = Math.min(3, n); S.did = [0, 1, 2, 3, 4].map(i => i < n ? this.night[i] : 0);
    }
    image() {
      const S = this.S, w = this.show, A = this.D.show, foot = this.cam.foot;
      w.at++; w.from = w.cam;
      if (w.hold) w.hold--;
      else {
        w.cam += w.dir * A.speed;
        if (w.cam <= 0 || w.cam >= foot) { w.cam = w.cam <= 0 ? 0 : foot; w.dir = -w.dir; w.hold = A.hold; }
      }
      for (const g of this.beat) if (w.at >= g.pay) {
        const m = g.steps[Math.floor((w.at + g.phase) / g.period) % g.steps.length];
        g.lamps.forEach((x, j) => { const [name, i] = A.lamps[x]; (w.lit[name] || (w.lit[name] = {}))[i] = m >> j & 1; });
      }
      if (!--w.turn) { w.turn = A.page; w.page = (w.page + 1) % (A.pages.length + this.board.has); }         // (behind the last, the three best scores)
      S.t += S.K.STEPS; S.phase = S.phase + S.K.STEPS * this.night[11] & 0xFFFF;
      const end = w.cam === 0 || w.cam === foot;   // the hour changes as the view comes to rest, never while it moves
      if (end && !w.end) this.hour((w.leg + 1) % A.legs);
      w.end = end;
    }
    tickShow(dt) {
      const w = this.show;
      this.idle(dt);
      for (w.owed += dt * IMAGE; w.owed >= 1; w.owed--) this.image();
      this.cam.at = w.from + (w.cam - w.from) * w.owed;
    }

    // ------------------------------------------------------------------------------------------- the help pages ---
    /* The game's own (esc/ehelp.py; FLIPPER-SPEC 116), but for what the first says of the keys: those are this page's. A page's
     * pictures are of one end of the table, which its look names, and have that end's colours. */
    openHelp(keys) { helpKeys(this.book, keys, 2); this.help = {page: this.helpAt || 0}; }
    closeHelp() { this.helpAt = this.help.page; this.help = null; }
    turnHelp(by) { const n = this.book.pages.length; this.help.page = (this.help.page + by + n) % n; }
    paintTube(out) {
      if (!this.help) return false;
      const l = this.book.looks[this.help.page][0] >> 4 === 2 ? this.lutTop : this.lutLow;
      for (let i = 0; i < this.tube.length; i++) out[i] = l[this.tube[i]];
      return true;
    }

    // --------------------------------------------------------------------------------------------- for testing ---
    /* The panel's buttons go through the model's own rules: what they raise is answered as a step's events are. */
    raise(f) { const S = this.S; S.ev = []; f(S); this.answer(); S.ev = []; }
    loose(x, y, vx = 0, vy = 0) {                  // the ball put somewhere on the table, in play
      if (this.S.state === ST_OVER || this.show || this.coming) this.reset(this.robot);
      const S = this.S;
      S.tilted = S.tilt_m = S.charge = 0; S.loose(x * 256, Math.round(y * 307.2), vx, vy); this.ball.x = null; this.msg = null;
    }
    inPlay() { const st = this.S.state; if (st !== ST_PLAY && st !== ST_RAIL) this.loose(232, 30, -200, 329); }
    job(i) { this.inPlay(); this.raise(S => { while (!S.mid && S.did[i] < this.night[i]) { if (i === 1) S.levs = 7; E.job(S, i); } }); }
    midnight() { for (let i = 0; i < 5; i++) if (!this.S.mid) { this.raise(S => { while (!S.mid && S.did[i] < this.night[i]) { if (i === 1) S.levs = 7; E.job(S, i); } }); } }
    toMidnight() { this.inPlay(); this.midnight(); }
    strokes() { if (!this.S.mid) this.toMidnight(); const S = this.S; S.strokes = 11; }       // (the next thing hit is the twelfth)
    turnBack() { this.inPlay(); const S = this.S; if (S.rn < 60) { this.later = true; return; } this.later = false; S.back = Math.max(1, S.back); this.raise(q => q.turn_back()); }
    shutDrop() { this.inPlay(); this.raise(S => { S.drops = 0; S.gate = 0; S.latch_t = this.night[N_LATCH]; S.mice_t = S.K.MICE_T; S.emit(EV.LATCHED); }); }
    arm(save) { this.inPlay(); const S = this.S; if (save) S.save_t = this.night[N_SAVE]; else { S.save_t = 0; S.back = Math.max(1, S.back); } }
    intoCatch(save) { this.loose(22, 570, 0, 200); const S = this.S; S.gate = 1; S.latch_t = 0; this.arm(save); }
    intoBox() { this.inPlay(); const S = this.S; S.song = S.song_t = 0; S.dest = 0; S.state = ST_RAIL; S.seg = S.T.segs.findIndex(g => g.fwd === E.SEG_TRAP); S.s = S.T.segs[S.seg].len - 200; S.v = 2400; }
    setNight(n) { this.inPlay(); const S = this.S; S.night = n; E.nightfall(S); S.back = Math.min(S.back, this.night[9]); this.msg = null; this.say("job", 2.5, 1); }
  }
  Object.assign(Game.prototype, {                  // what the page asks of any table (README.md)
    tap(bit) { this.latch |= bit; }, top() { return Math.round(this.cam.at); }, ended() { return this.S.state === ST_OVER; }, score() { return this.S.score; }, busy() { return !!this.clip(); }
  });

  // ---- the words beside the picture ----------------------------------------------------------------------------------
  const SAY = ["Grandfather's Clock", "In the Hall of the Mountain King", "Greensleeves"], left = (S, N, i) => ` ${Math.min(S.did[i], N[i])} of ${N[i]}.`;
  const DO = [
    (S, N) => "Wind the spring: hit the brass winding keys in both side walls." + left(S, N, 0),
    (S, N) => "Set the signals: hit each lever under the music box." + left(S, N, 1),
    (S, N) => (S.song ? "Wake the music: when this song is over, get the ball into the music box." : S.dest === 0 ? "Wake the music: shoot the ramp. The rail goes to the music box." : "Wake the music: hit the left lever, then shoot the ramp.") + (N[2] > 1 ? left(S, N, 2) : ""),
    (S, N) => (S.drops ? "Catch the mice: hit their board, left of the pendulum, from the owl's claw." : "Catch the mice: they are away, and come back soon.") + left(S, N, 3),
    (S, N) => "Start the clock: send the ball round over it, or hit it past the pendulum." + left(S, N, 4)];
  function goal(g) {
    const S = g.S, st = S.state, N = g.night;
    if (g.show) return "Press a key to play.";
    if (g.coming) return "The ball is coming.";
    if (st === ST_OVER) return "Game over. Press a key to play again.";
    if (S.tilted) return "Tilted. The flippers are dead until the next ball.";
    if (st === ST_WAIT) return "Hold Launch or a flipper, then let go to send the ball.";
    if (st === ST_CARRY && S.path) return "Under the machine. The ball comes up by the top flipper.";
    if (st === ST_BOX) return `Pick a song with the flippers: ${SAY[S.pick]}.`;
    if (st === ST_CATCH) return S.well === 1 ? "Caught. The spring sends the ball back up." : "Caught. Time is about to turn back.";
    if (st === ST_BACK) return "Time runs back. Get ready: you have the ball again when it stops.";
    if (S.mid) return `Midnight. Hit the lights: ${E.STROKES - S.strokes} more ${S.strokes === E.STROKES - 1 ? "stroke" : "strokes"} in ${Math.ceil(S.mid_t / 10)} seconds.`;
    if (st === ST_RAIL) return "On the rail. Flip left for the music box, right for the owl and the clock.";
    return DO[Math.min(4, S.ask)](S, N) + " It pays double.";
  }

  root.Flip.table("escapement", {
    load: D => Game.load(D),
    accent: ["#a4511a", "#5e2c0b"],
    act: {name: "Launch", bit: 4, keys: ["Space", "ArrowDown"], does: "hold and let go to launch. A flipper key does it too", short: "LAUNCH", tip: ": hold, let go"},
    any: g => g.S.state === ST_WAIT ? 4 : 0,
    flippers: ["left and top flippers", "right flipper and the owl's claw"],
    touch: "Hold Launch, or either half, and let go to send the ball.",
    about: "<p>A pinball table in a clock tower. The tower's clock stands at seven. Five jobs take it to midnight: each one done moves it on an hour. Then you have to make it strike twelve.</p>",
    play: ["Hold a flipper key and let go. The ball goes up the shaft and drops over the clock.",
      "The tower's clock stands at seven. Five jobs take it to midnight: each one done moves it on an hour.",
      "Do them in any order. The one the owl asks for pays double: the displays name it. Knock on her head and she asks for another.",
      "Wind the spring: hit the brass winding keys in both side walls. Set the signals: hit all three levers under the music box. Wake the music: get the ball into the music box. Catch the mice: hit their board, left of the pendulum. Start the clock: send the ball round over it, or hit it from below.",
      "Later nights want more of each. A lamp half lit is a job begun. The music box takes the next ball when its song is over, and three mice caught come back.",
      "Shoot the ramp to put the ball on the rail. The three levers under the music box set where the rail goes: to the music box, to the owl's claw or round the clock.",
      "Each job done brings out the cuckoo and gives you a turn back. Lose a ball while you have one, and time runs back until the ball is yours again.",
      "A song in the music box doubles every score for 30 seconds. Pick it with the flippers.",
      "Catch all three mice and the drop on the left is shut for a while.",
      "With all five jobs done it is midnight. Hit the lights: levers, winding keys, mice, the ramp and the siding, the music box, the clock. Each is a stroke. Twelve in 45 seconds pay 100,000 and begin a new night, a little harder."],
    stats: g => { const S = g.S; return [["Score", commas(S.score)], ["Ball", S.ball + " of " + S.balls], ["Night", String(S.night)], ["Jobs", S.done + " of 5"], ["Turn backs", String(S.back)]]; },
    goal,
    test(box, g, add) {
      add("Do a job", ["Spring", "Signals", "Music", "Mice", "Clock"].map((n, i) => [n, () => g.job(i)]));
      add("Midnight", [["Midnight", () => g.toMidnight()], ["Eleven strokes done", () => g.strokes()], ["Night 1", () => g.setNight(1)], ["Night 3", () => g.setNight(3)], ["Night 6", () => g.setNight(6)]]);
      add("The catch and time", [["Turn time back", () => g.turnBack()], ["Shut the left drop", () => g.shutDrop()], ["Ball save on", () => g.arm(true)], ["Catch it: a save", () => g.intoCatch(true)], ["Catch it: a turn back", () => g.intoCatch(false)]]);
      add("The music box", [["Ball into the box", () => g.intoBox()]]);
    }
  });
  root.Escapement = {Game, Robot, goal};
})(window);
