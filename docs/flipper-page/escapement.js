/* Escapement for Floppy Flipper's page. Built by web/mkpage.py; do not edit. */
/* ESCAPEMENT's model, in JavaScript: ESim over ../sim/ffsim.js, as esim.py is over ../sim/ffsim.py.
 *
 * esim.py IS THE REFERENCE. This is its port, line for line, in the same order and under the same names, and
 * it is checked, not trusted:   python3 etrace.py && node etrace.js
 *
 * In a page: load ../sim/ffsim.js, then this. table = escapement.table.json with table.data[name] a Uint8Array;
 * K = esim.build_constants(rate, table); TAB = ffsim.tables(). No float and no divide is in the model.
 */
(function (root) {
  "use strict";
  var FF = typeof module !== "undefined" && module.exports ? require("../sim/ffsim.js").FFSim : root.FFSim;
  var K_LEFT = 1, K_RIGHT = 2, K_PLUNGE = 4, K_NL = 8, K_NR = 16, K_NU = 32;
  var ST_PLAY = 0, ST_WAIT = 1, ST_CARRY = 2, ST_DRAINED = 3, ST_OVER = 4, ST_RAIL = 5, ST_BOX = 6, ST_FREEZE = 7,
    ST_CATCH = 8, ST_BACK = 9;
  var SEG_POINTS = 1, SEG_HOME = 2, SEG_UP = 3, SEG_FOOT = 4, SEG_JOIN = 5, SEG_TRAP = 8;
  var CLIP_NAMES = ["", "stopped", "wound", "run", "lid", "back", "midnight", "runs", "missed", "tilt", "gameover"];
  var CL_NONE = 0, CL_STOPPED = 1, CL_WOUND = 2, CL_RUN = 3, CL_LID = 4, CL_BACK = 5, CL_MIDNIGHT = 6, CL_RUNS = 7,
    CL_MISSED = 8, CL_TILT = 9, CL_GAMEOVER = 10;
  var CLIP_FRAMES = [0, 16, 16, 14, 10, 11, 36, 42, 16, 20, 22];
  var WIND = 0, SIGNALS = 1, MUSIC = 2, MICE = 3, CLOCK = 4;
  var JOB_AT = [2, 2, 1, 1, 0];
  var LAUNCH = 0, UNDER = 1;
  var B = FF.EV;
  var EV = {CUP: B.BUMPER, HEAD: B.SLING, TARGET: B.STANDUP, MOUSE: B.DROP, SPIN: B.SPIN, OUTLANE: B.OUTLANE,
    DRAIN: B.DRAIN, LAUNCH: B.LAUNCH, FLIP: B.FLIP, NUDGE: B.NUDGE, SERVE: B.SERVE, GAMEOVER: B.OVER, SAVED: B.SAVED,
    TILT: B.TILT,
    RAIL: 41, ROLLBACK: 42, TRAP: 43, HOME: 44, UP: 45, ROUND: 46, POINTS: 47, LEVER: 48, HUNT: 49, KEY: 50, BOB: 51,
    STRIKE: 52, WHEEL: 53, VANE: 54, HOOT: 55, LATCHED: 56, UNLATCHED: 57, MICE: 58, UNDER: 59, POPUP: 60, GRAB: 61,
    PICK: 62, SONG: 63, SONGEND: 64, JOB: 65, CUCKOO: 66, BIRD: 67, MIDNIGHT: 68, STROKE: 69, RUNS: 70, MISSED: 71,
    SLIP: 72, CAUGHT: 73, SPRING: 74, TURNBACK: 75, FORWARD: 76, TILTWARN: 77, LOST: 78};
  var EV_NAMES = {};
  Object.keys(EV).forEach(function (k) { EV_NAMES[EV[k]] = k; });
  var STROKES = 12, ASKED = 8, SCORE_MAX = 9999999, RING = 164, ON_RAIL = 0xC000, NIGHTS = 6;
  var N_SAVE = 5, N_LATCH = 6, N_SLIP = 7, N_BACKS = 8, N_HOLD = 9, N_MID = 10, N_SWING = 11;

  function r14(v) { return (v + 8192) >> 14; }
  function r8(v) { return (v + 128) >> 8; }
  function shr(v, n) { return v >= 0 ? v >> n : -((-v) >> n); }
  function l6(y) { return Math.floor(((y >> 2) * 54613) / 65536); }

  function ESim(table, K, TAB) {
    var t = table, D = t.data, i, p;
    this.T = t;
    this.K = K;
    this.SIN = TAB.SIN;
    this.ATAN = TAB.ATAN;
    this.COS = new Array(1024);
    for (i = 0; i < 1024; i++) this.COS[i] = this.SIN[(i + 256) & 1023];
    this.COLS = t.cols; this.ROWS = t.rows;
    this.MAP0 = D.map0; this.REGS = D.regions;
    this.NORMX = t.normals.map(function (n) { return n[0]; });
    this.NORMY = t.normals.map(function (n) { return n[1]; });
    this.R = t.regions;
    this.DROPS = [];
    for (i = 0; i < t.patches.length; i++) {
      p = t.patches[i];
      var rec = [p.cx0, p.cy0, p.cx0 + p.cw, p.cy0 + p.ch, p.cw, D[p.blob]];
      if (p.kind === "gate") this.GATE = rec; else this.DROPS.push(rec);
    }
    this.BANK = [this.DROPS[0][0], this.DROPS[0][1], this.DROPS[2][2], this.DROPS[2][3]];
    this.FL = [];
    for (i = 0; i < 4; i++) {
      var f = t.flippers[i], F = {}, xs = [0], ys = [0], a, pad = K.FBOX_PAD;
      Object.keys(f).forEach(function (k) { F[k] = f[k]; });
      F.key = f.key === "L" ? K_LEFT : K_RIGHT;
      F.swing = K.SWING[i];
      for (p = 0; ; p += 4) {
        if (p > F.swing) p = F.swing;
        a = (F.rest + F.dir * p) & 1023;
        xs.push(r14(F.len * this.COS[a]));
        ys.push(r14(F.len * this.SIN[a]));
        if (p === F.swing) break;
      }
      F.bx0 = Math.min.apply(null, xs) - pad; F.bx1 = Math.max.apply(null, xs) + pad;
      F.by0 = Math.min.apply(null, ys) - pad; F.by1 = Math.max.apply(null, ys) + pad;
      this.FL.push(F);
    }
    f = this.FL;
    this.BAND_U = [f[2].py + f[2].by0, f[2].py + f[2].by1];
    this.BAND_M = [f[3].py + f[3].by0, f[3].py + f[3].by1];
    this.BAND_L = Math.min(f[0].py + f[0].by0, f[1].py + f[1].by0);
    this.SEGS = t.segs;
    this.FIRST = t.piece_first; this.LAST = t.piece_last;
    this.reset();
  }

  var P = ESim.prototype = Object.create(FF.Sim.prototype);
  P.constructor = ESim;

  // ------------------------------------------------------------ state ---
  P.reset = function () {
    var i;
    this.t = 0;
    this.x = this.T.wait[0]; this.y = this.T.wait[1];
    this.vx = this.vy = 0;
    this.level = 0;
    this.state = ST_DRAINED;
    this.timer = 1;
    this.clip = 0;
    this.charge = 0;
    this.leg = this.legn = 0;
    this.path = 0;
    this.seg = 0;
    this.s = 0;
    this.v = 0;
    this.points = 0;
    this.fz_st = this.fz_t = this.fz_clip = 0;
    this.well = 0;
    this.phase = 0;
    this.gate = 1;
    this.drops = 7;
    this.hitdrop = -1;
    this.fp = [0, 0, 0, 0];
    this.fw = [0, 0, 0, 0];
    this.fd = [0, 0, 0, 0];
    this.fcap = [0, 0, 0, 0];
    this.fside = [0, 0, 0, 0];
    this.fup = 0;
    this.band = 0;
    this.keys = this.lastkeys = 0;
    this.reg = 0;
    this.nudge_cool = 0;
    this.reverts = 0;
    this.ev = [];
    this.ringa = []; this.ringb = [];
    for (i = 0; i < RING; i++) { this.ringa.push(0); this.ringb.push(0); }
    this.rh = 0;
    this.rn = 0;
    this.rl = 0;
    this.dx = this.dy = 0;
    this.px = this.py = 0;
    // the rules' state
    this.tenth = this.K.TENTH;
    this.score = 0;
    this.ball = 1;
    this.balls = 3; // a game's (the options: FLIPPER-SPEC 95.5)
    this.night = 1;
    this.back = 1;
    this.dest = 0;
    this.song = 0;
    this.pick = 0;
    this.save_t = 0;
    this.saved = 0;
    this.song_t = this.bird_t = this.latch_t = this.mice_t = this.slip_t = this.mid_t = 0;
    this.hunt_t = this.stroke_t = this.hoot_t = this.board_t = 0;
    this.hunt = 0;
    this.still = 0;
    this.tilt_m = 0;
    this.tilted = 0;
    this.did = [0, 0, 0, 0, 0];
    this.levs = 0;
    this.done = this.hour = this.ask = this.strokes = this.mid = 0;
    nightfall(this);
  };

  // ----------------------------------------------------------- lookups --
  P.cell = function (level, x, y) {
    var cx = x >> 9, row = l6(y) >> 7, c, g, b, i;
    if (cx < 0 || cx >= this.COLS || row < 0) return 0x40 | 16;
    if (row >= this.ROWS) row = this.ROWS - 1;
    c = this.MAP0[row * this.COLS + cx];
    if (c) return c;
    if (this.gate === 0) {
      g = this.GATE;
      if (cx < g[2] && row >= g[1] && row < g[3] && cx >= g[0]) return g[5][(row - g[1]) * g[4] + (cx - g[0])];
    }
    if (this.drops) {
      b = this.BANK;
      if (row >= b[1] && row < b[3] && cx < b[2] && cx >= b[0]) {
        for (i = 0; i < 3; i++) {
          g = this.DROPS[i];
          if ((this.drops & (1 << i)) && row >= g[1] && row < g[3]) {
            c = g[5][(row - g[1]) * g[4] + (cx - g[0])];
            if (c) { this.hitdrop = i; return c; }
          }
        }
      }
    }
    return 0;
  };

  P.region = function (x, y) {
    var i = ((l6(y) >> 6) >> 2) * 80 + (x >> 10);
    if (i < 0 || i >= 12800) return 0;
    return this.REGS[i];
  };

  // ---------------------------------------------------------- flippers --
  P.flippers_move = function (keys) {
    if (!this.fup && !(keys & (K_LEFT | K_RIGHT))) return;
    var K = this.K, up = 0, i, F, p0, p, w, wl;
    for (i = 0; i < 4; i++) {
      F = this.FL[i];
      p0 = this.fp[i];
      w = this.fw[i];
      if ((keys & F.key) && !this.tilted) {
        w += K.ACC_UP;
        if (w > K.W_UP) w = K.W_UP;
        if (this.fcap[i]) {
          wl = (this.fcap[i] * K.WCAP_K) >> 10;
          if (wl < K.WCAP_MIN) wl = K.WCAP_MIN;
          if (w > wl) w = wl;
        }
      } else if (p0 === 0) {
        this.fw[i] = this.fd[i] = this.fcap[i] = 0;
        continue;
      } else {
        if (w > 0) w = 0;
        w -= K.ACC_DN;
        if (w < -K.W_DN) w = -K.W_DN;
      }
      p = p0 + w;
      if (p >= F.swing) { p = F.swing; w = 0; }
      if (p <= 0) { p = 0; w = 0; }
      this.fp[i] = p;
      this.fw[i] = w;
      this.fd[i] = p - p0;
      if (p <= p0) this.fcap[i] = 0;
      if (p || p !== p0) up = 1;
    }
    this.fup = up;
  };

  // ------------------------------------------------------ holds, paths --
  P.loose = function (x, y, vx, vy) {
    this.x = x;
    this.y = y;
    this.vx = vx;
    this.vy = vy;
    this.state = ST_PLAY;
    this.clip = CL_NONE;
    this.reg = 0;
    this.band = 0;
    this.fside = [0, 0, 0, 0];
  };

  P.serve = function () {
    this.loose(this.T.wait[0], this.T.wait[1], 0, 0);
    this.state = ST_WAIT;
    this.charge = 0;
    this.rn = 0;
    this.emit(EV.SERVE);
  };

  P.carry = function (path, clip) {
    var p = (path ? this.T.under : this.T.launch)[0];
    this.path = path;
    this.leg = 0;
    this.legn = (path ? this.K.UNDER_LEGS : this.K.LAUNCH_LEGS)[0][0];
    this.x = p[0]; this.y = p[1];
    this.state = ST_CARRY;
    this.clip = clip;
    this.vx = this.vy = 0;
  };

  P.freeze = function (steps, clip) {
    if (this.state !== ST_FREEZE) {
      this.fz_st = this.state;
      this.fz_t = this.timer;
      this.fz_clip = this.clip;
      this.state = ST_FREEZE;
    } else if (this.timer >= steps) {
      return;
    }
    this.timer = steps;
    this.clip = clip;
  };

  P.held = function (keys) {
    var K = this.K, T = this.T, st = this.state, L, g, p, press;
    if (st === ST_CARRY) {
      L = this.path ? K.UNDER_LEGS : K.LAUNCH_LEGS;
      g = L[this.leg];
      this.legn -= 1;
      if (this.legn) { this.x += g[1]; this.y += g[2]; return; }
      this.leg += 1;
      p = (this.path ? T.under : T.launch)[this.leg];
      if (this.leg < L.length) {
        this.x = p[0];
        this.y = p[1];
        this.legn = L[this.leg][0];
      } else if (this.path) {
        this.loose(p[0], p[1], K.POPUP_V, 0);
        this.emit(EV.POPUP);
      } else {
        this.loose(p[0], p[1], -(K.LAUNCH_V + ((this.charge * K.PULL_K) >> 8)), K.LAUNCH_VY);
      }
      return;
    }
    if (st === ST_WAIT) {
      if (keys & (K_LEFT | K_RIGHT | K_PLUNGE)) {
        if (this.charge < K.PULL_MAX) this.charge += 1;
      } else if (this.charge) {
        this.carry(LAUNCH, this.ball === 1 && this.saved === 0 ? CL_STOPPED : CL_WOUND);
        this.save_t = this.saved ? 0 : K.NIGHTS[this.row][N_SAVE];
        this.emit(EV.LAUNCH);
      }
      return;
    }
    if (st === ST_BACK) { this.back_step(); return; }
    this.timer -= 1;
    if (st === ST_BOX) {
      press = keys & ~this.lastkeys;
      if (press & (K_LEFT | K_RIGHT)) {
        this.pick += press & K_LEFT ? -1 : 1;
        if (this.pick < 0) this.pick = 2;
        if (this.pick > 2) this.pick = 0;
        this.emit(EV.PICK, this.pick);
      }
    }
    if (this.timer > 0) return;
    if (st === ST_FREEZE) {
      this.state = this.fz_st;
      this.timer = this.fz_t;
      this.clip = this.fz_clip;
    } else if (st === ST_BOX) {
      this.loose(T.drawer[0], T.drawer[1], K.DRAWER_V, 0);
      this.song = 1 + this.pick;
      this.song_t = K.SONG_T;
      this.emit(EV.SONG, this.pick);
    } else if (st === ST_CATCH) {
      if (this.well === 1) {
        this.save_t = 0;
        this.saved = 1;
        this.loose(this.x, this.y, 0, -K.SPRING_V);
        this.emit(EV.SPRING);
      } else {
        this.turn_back();
      }
      this.well = 0;
    } else {
      this.serve();
    }
  };

  // ---------------------------------------------------- time turned back --
  P.keep = function () {
    var i = this.rh;
    if (this.state === ST_RAIL) {
      this.ringa[i] = this.s;
      this.ringb[i] = ON_RAIL | this.seg;
    } else {
      this.ringa[i] = this.x >> 1;
      this.ringb[i] = this.y >> 2;
    }
    i += 1;
    this.rh = i === RING ? 0 : i;
    if (this.rn < RING) this.rn += 1;
  };

  P.turn_back = function () {
    this.back -= 1;
    this.vx = this.vy = 0;
    if (this.rn === 0) this.keep();
    this.state = ST_BACK;
    this.clip = CL_BACK;
    this.rl = this.rn < this.K.REWIND ? this.rn : this.K.REWIND;
    this.emit(EV.TURNBACK);
    this.back_aim();
  };

  P.back_aim = function () {
    var p;
    this.rh = this.rh ? this.rh - 1 : RING - 1;
    this.rn -= 1;
    this.rl -= 1;
    this.px = this.x;
    this.py = this.y;
    this.legn = 4;
    p = this.kept(this.rh);
    this.dx = (p[0] - this.x) >> 2;
    this.dy = (p[1] - this.y) >> 2;
  };

  P.kept = function (i) {
    var a = this.ringa[i], b = this.ringb[i], g;
    if (b < ON_RAIL) return [a << 1, b << 2];
    g = this.SEGS[b - ON_RAIL];
    return [g.x + r14(g.ux * a), g.y + r14(g.uy * a)];
  };

  P.back_step = function () {
    var i, p, dx, dy, j, b, g;
    this.legn -= 1;
    if (this.legn) { this.x += this.dx; this.y += this.dy; return; }
    i = this.rh;
    p = this.kept(i);
    this.x = p[0]; this.y = p[1];
    if (this.rl) { this.back_aim(); return; }
    b = this.ringb[i];
    if (b < ON_RAIL && this.rn && this.cell(0, this.x, this.y)) {
      this.rl = 1;
      this.back_aim();
      return;
    }
    dx = this.px - this.x;
    dy = this.py - this.y;
    j = this.K.JUMP;
    if (dx > j || dx < -j || dy > j || dy < -j) dx = dy = 0;
    if (b < ON_RAIL) {
      this.loose(this.x, this.y, shr(dx, 3), shr(dy, 3));
    } else {
      this.loose(this.x, this.y, 0, 0);
      this.state = ST_RAIL;
      this.seg = b - ON_RAIL;
      this.s = this.ringa[i];
      g = this.SEGS[this.seg];
      this.v = r14(dx * g.ux + dy * g.uy) << 1;
    }
    this.emit(EV.FORWARD);
  };

  // ---------------------------------------------------------- the rail --
  P.board = function (seg, v) {
    this.state = ST_RAIL;
    this.seg = seg;
    this.s = 512;
    this.v = v << 3;
    this.vx = this.vy = 0;
  };

  P.leave = function (seg, end, v) {
    var g = this.SEGS[seg], x = g.x, y = g.y;
    if (end) {
      x += r14(g.ux * g.len);
      y += r14(g.uy * g.len);
    }
    this.loose(x, y, r14(g.ux * v), r14(g.uy * v));
    this.set_points(this.dest);
  };

  P.set_points = function (to) {
    to = to ? 1 : 0;
    if (to !== this.points) {
      this.points = to;
      this.emit(EV.POINTS, to);
    }
  };

  P.trap = function (seg, end, code) {
    var i = code - SEG_TRAP;
    if (this.dest !== i || (i === 0 && this.song)) return 0;
    this.leave(seg, end, this.v >> 6);
    if (this.vy < this.K.TRAP_VY) this.vy = this.K.TRAP_VY;
    this.emit(EV.TRAP, i);
    return 1;
  };

  P.ride = function (keys) {
    var K = this.K, press = keys & ~this.lastkeys, i, g, s, c;
    if (press & K_LEFT) this.set_points(0);
    if (press & K_RIGHT) this.set_points(1);
    i = this.seg;
    g = this.SEGS[i];
    this.v += K.SEG_G[i];
    this.v -= shr(this.v, K.DRAG_SH);
    s = this.s + ((this.v + 4) >> 3);
    if (s >= g.len) {
      s -= g.len;
      c = g.fwd;
      if (c >= SEG_TRAP && this.trap(i, 1, c)) return;
      if (c === SEG_HOME) {
        this.leave(i, 1, this.v >> 4);
        this.emit(EV.HOME);
        return;
      }
      if (c === SEG_UP) {
        this.leave(i, 1, (this.v >> 4) + (this.v >> 6));
        this.x = this.T.up_out[0]; this.y = this.T.up_out[1];
        this.emit(EV.UP);
        return;
      }
      i = c !== SEG_POINTS ? i + 1 : this.points ? this.FIRST.right : this.FIRST.left;
      g = this.SEGS[i];
    } else if (s < 0) {
      c = g.bck;
      if (c >= SEG_TRAP && this.trap(i, 0, c)) return;
      if (c === SEG_FOOT) {
        this.leave(i, 0, this.v >> 3);
        this.emit(EV.ROLLBACK);
        return;
      }
      i = c === SEG_JOIN ? this.LAST.up : i - 1;
      g = this.SEGS[i];
      s += g.len;
    }
    this.seg = i;
    this.s = s;
    this.x = g.x + r14(g.ux * s);
    this.y = g.y + r14(g.uy * s);
  };

  // --------------------------------------------------- the round bodies --
  P.disc_hit = function (px, py, r, e, kick) {
    var dx = this.x - px, dy = this.y - py, n, d;
    if (dx <= -r || dx >= r || dy <= -r || dy >= r || dx * dx + dy * dy >= r * r) return 0;
    n = this.dir64(dx, dy);
    this.bounce(n, e, kick);
    d = r - r14(dx * this.NORMX[n] + dy * this.NORMY[n]);
    if (d > 0) {
      this.x += r14(d * this.NORMX[n]);
      this.y += r14(d * this.NORMY[n]);
    }
    return 1;
  };

  P.wheel_hit = function (i) {
    var K = this.K, w = this.T.wheels[i], r = w.r, dx = this.x - w.x, dy = this.y - w.y, n, nx, ny, hit, k, g, d;
    if (dx <= -r || dx >= r || dy <= -r || dy >= r || dx * dx + dy * dy >= r * r) return;
    n = this.dir64(dx, dy);
    nx = this.NORMX[n];
    ny = this.NORMY[n];
    hit = this.bounce(n, r14(this.vx * nx + this.vy * ny) < -K.REST_V ? K.E_WHEEL : 0, 0);
    k = hit >= K.WHEEL_MIN ? K.WHEEL_KICK : 0;
    g = r8((K.WHEEL_V[i] - r14(this.vy * nx - this.vx * ny)) * K.WHEEL_GRIP);
    this.vx += r14(k * nx - g * ny);
    this.vy += r14(k * ny + g * nx);
    d = r - r14(dx * nx + dy * ny);
    if (d > 0) {
      this.x += r14(d * nx);
      this.y += r14(d * ny);
    }
    if (hit >= K.REST_V) this.emit(EV.WHEEL, i);
  };

  P.bob_place = function () {
    var b = this.T.bob, i = this.phase >> 8, q = b.path[i & 127];
    return [i & 128 ? b.x - q[0] : b.x + q[0], b.y + q[1], q];
  };

  P.bob_hit = function () {
    var K = this.K, o = this.bob_place(), q = o[2], r = this.T.bob.r, dx = this.x - o[0], dy = this.y - o[1], n, nx, ny, w, bvx, vn, j, d;
    if (dx <= -r || dx >= r || dy <= -r || dy >= r || dx * dx + dy * dy >= r * r) return;
    n = this.dir64(dx, dy);
    nx = this.NORMX[n];
    ny = this.NORMY[n];
    w = K.NIGHTS[this.row][N_SWING];
    bvx = r8(q[2] * w);
    if (this.phase & 0x8000) bvx = -bvx;
    vn = r14((this.vx - bvx) * nx + (this.vy - r8(q[3] * w)) * ny);
    if (vn < 0) {
      j = r8(vn * (256 + K.E_BOB));
      this.vx -= r14(j * nx);
      this.vy -= r14(j * ny);
      if (vn < -K.BOB_MIN) this.emit(EV.BOB);
    }
    d = r - r14(dx * nx + dy * ny);
    if (d > 0) {
      this.x += r14(d * nx);
      this.y += r14(d * ny);
    }
  };

  // ---------------------------------------------------------- the ball --
  P.soft_touch = function () {
    var k = this.hitdrop;
    if (k >= 0 && this.drops & (1 << k)) {
      this.drops &= ~(1 << k);
      this.emit(EV.MOUSE, k);
    }
  };

  P.ball_step = function (keys) {
    var K = this.K, R = this.R, x0 = this.x, y0 = this.y, m, y, b, r, was;
    this.vy += K.G;
    this.vx -= shr(this.vx, K.DRAG_SH);
    this.vy -= shr(this.vy, K.DRAG_SH);
    m = this.clamp();
    if (m > K.SUB_V) {
      this.move(this.vx >> 1, this.vy >> 1, 1);
      this.soft_touch();
      this.move(this.vx - (this.vx >> 1), this.vy - (this.vy >> 1), 1);
    } else {
      this.move(this.vx, this.vy, 0);
    }
    this.soft_touch();
    y = this.y;
    if (y >= this.BAND_L) b = 3;
    else if (y >= this.BAND_U[0] && y <= this.BAND_U[1]) b = 1;
    else if (y >= this.BAND_M[0] && y <= this.BAND_M[1]) b = 2;
    else b = 0;
    if (b !== this.band) {
      this.band = b;
      this.fside = [0, 0, 0, 0];
    }
    if (b === 3) {
      this.flipper_hit(0);
      this.flipper_hit(1);
    } else if (b) {
      this.flipper_hit(b + 1);
    }
    r = this.region(this.x, this.y);
    if (r >= R.BODY) {
      if (r === R.SWEEP) {
        this.bob_hit();
      } else if (r !== R.BIRD) {
        this.wheel_hit(r - R.WHEEL0);
      } else if (this.bird_t) {
        b = this.T.bird;
        if (this.disc_hit(b.x, b.y, b.r, K.BIRD_E, K.BIRD_V)) this.emit(EV.BIRD);
      }
    }
    m = this.clamp();
    if (this.cell(0, this.x, this.y)) {
      this.x = x0;
      this.y = y0;
      this.reverts += 1;
      this.fside = [0, 0, 0, 0];
    }
    was = this.reg;
    this.reg = r;
    if (r === was || r >= R.BODY || r <= R.LAST_WALL) return;
    if (r === R.DRAIN) {
      this.state = ST_DRAINED;
      this.timer = K.SERVE_T;
      this.emit(EV.DRAIN);
    } else if (this.tilted) {
      return;
    } else if (r === R.SPIN) {
      this.emit(EV.SPIN);
    } else if (r === R.VANE) {
      if (this.vy > K.VANE_MIN || this.vy < -K.VANE_MIN) this.emit(EV.VANE);
    } else if (r === R.OUTLANE) {
      if (this.vy > 0) this.emit(EV.OUTLANE);
    } else if (r === R.RAMP) {
      if (this.vy < -K.RAMP_MIN) {
        this.board(this.FIRST.up, -this.vy);
        this.emit(EV.RAIL);
      }
    } else if (r === R.SIDING) {
      if (this.vx < -K.SIDING_MIN && this.vy < -K.SIDING_MIN) {
        this.hunt = this.hunt_t === 0 ? 1 : this.hunt < 5 ? this.hunt + 1 : 5;
        this.hunt_t = K.HUNT_T;
        this.board(this.FIRST.siding, m);
        this.emit(EV.HUNT, this.hunt);
      }
    } else if (r === R.ROUND) {
      if (this.vx > K.ROUND_MIN) this.emit(EV.ROUND);
    } else if (r === R.RUN) {
      this.carry(UNDER, CL_RUN);
      this.emit(EV.UNDER);
    } else if (this.vy > 0 && (this.save_t || this.back)) {
      this.well = this.save_t ? 1 : 2;
      this.x = this.T["catch"][0]; this.y = this.T["catch"][1];
      this.vx = this.vy = 0;
      this.state = ST_CATCH;
      this.timer = this.well === 1 ? K.CATCH_SAVE : K.CATCH_BACK;
      this.emit(EV.CAUGHT, this.well);
    }
  };

  // ------------------------------------------------------------ a step --
  P.step = function (keys) {
    var K = this.K, st, w, press;
    this.t += 1;
    this.ev = [];
    this.keys = keys;
    this.flippers_move(keys);
    st = this.state;
    if (st === ST_OVER) { this.lastkeys = keys; return; }
    if (this.nudge_cool) this.nudge_cool -= 1;
    if (st !== ST_FREEZE) {
      w = K.NIGHTS[this.row][N_SWING];
      this.phase = (st === ST_BACK ? this.phase - w : this.phase + w) & 0xFFFF;
    }
    if (st === ST_PLAY || st === ST_RAIL) {
      if ((this.t & 3) === 0) this.keep();
      if (st === ST_RAIL) {
        this.ride(keys);
      } else {
        press = keys & ~this.lastkeys;
        if ((press & (K_NL | K_NR | K_NU)) && this.nudge_cool === 0) {
          this.nudge_cool = K.NUDGE_COOL;
          if (press & K_NL) this.vx -= K.NUDGE;
          if (press & K_NR) this.vx += K.NUDGE;
          if (press & K_NU) this.vy -= K.NUDGE;
          this.emit(EV.NUDGE);
        }
        this.ball_step(keys);
      }
    } else {
      this.held(keys);
    }
    erules(this);
    this.lastkeys = keys;
  };

  P.snapshot = function () {
    var f = this.fside;
    return [this.x, this.y, this.vx, this.vy, this.state, this.timer].concat(this.fp, this.fw, this.fcap, [
      (f[0] + 1) | (f[1] + 1) << 2 | (f[2] + 1) << 4 | (f[3] + 1) << 6,
      this.reg, this.clip, this.charge, this.leg, this.legn, this.seg, this.s, this.v, this.points, this.fz_st, this.fz_t,
      this.fz_clip, this.path,
      this.well, this.phase, this.gate, this.drops, this.nudge_cool, this.rh, this.rn, this.rl, this.score, this.ball,
      this.night, this.back, this.dest, this.song, this.pick, this.saved, this.save_t, this.song_t, this.bird_t,
      this.latch_t, this.mice_t, this.slip_t, this.mid_t, this.hunt_t, this.stroke_t, this.hoot_t, this.board_t,
      this.tenth, this.hunt, this.still, this.tilt_m, this.tilted], this.did, [
      this.levs, this.done, this.hour, this.ask, this.strokes, this.mid]);
  };

  // ================================================================== rules ==
  function pts(S, n) {
    S.score += S.song ? n + n : n;
    if (S.score > SCORE_MAX) S.score = SCORE_MAX;
  }

  function nightfall(S) {
    S.row = S.night < NIGHTS ? S.night - 1 : NIGHTS - 1;
    S.done = 0;
    S.did = [0, 0, 0, 0, 0];
    S.levs = 0;
    S.hour = 7;
    S.mid = 0;
    S.mid_t = 0;
    S.strokes = 0;
    S.ask = 0;
    S.slip_t = S.dest ? S.K.NIGHTS[S.row][N_SLIP] : 0;
  }

  function next_job(S, i) {
    var N = S.K.NIGHTS[S.row], n, left = 5;
    for (n = 0; n < 5; n++) {
      i = i < 4 ? i + 1 : 0;
      if (S.did[i] < N[i]) {
        left = i;
        if (i === MUSIC) {
          if (S.song === 0 && S.state !== ST_BOX) return i;
        } else if (i !== MICE || S.drops) {
          return i;
        }
      }
    }
    return left;
  }

  function pass_over(S, i) {
    if (S.mid === 0 && S.ask === i) S.ask = next_job(S, i);
  }

  function stroke(S) {
    var K = S.K;
    if (S.stroke_t) return;
    S.stroke_t = K.STROKE_T;
    S.strokes += 1;
    pts(S, 5000);
    S.emit(EV.STROKE, S.strokes);
    if (S.strokes >= STROKES) {
      pts(S, 100000);
      S.night += 1;
      nightfall(S);
      S.back = K.NIGHTS[S.row][N_HOLD];
      S.emit(EV.RUNS);
      S.freeze(K.HOLD_RUNS, CL_RUNS);
    }
  }

  function job(S, i) {
    var K = S.K, N, asked;
    if (S.mid) { stroke(S); return; }
    N = K.NIGHTS[S.row];
    if (S.did[i] >= N[i]) return;
    S.did[i] += 1;
    if (S.did[i] < N[i]) return;
    asked = S.ask === i ? ASKED : 0;
    pts(S, asked ? 20000 : 10000);
    S.hour += 1;
    S.done += 1;
    if (N[N_BACKS] === 1 || (S.done & 1) === 0) {
      if (S.back < N[N_HOLD]) S.back += 1;
    }
    S.emit(EV.JOB, i | asked);
    S.bird_t = K.BIRD_T;
    S.emit(EV.CUCKOO);
    if (S.done < 5) {
      if (S.ask === i) S.ask = next_job(S, 4);
    } else {
      S.mid = 1;
      S.mid_t = N[N_MID];
      S.hour = 12;
      if (S.drops !== 7) S.mice_t = 1;
      S.emit(EV.MIDNIGHT);
      S.freeze(K.HOLD_MIDNIGHT, CL_MIDNIGHT);
    }
  }

  function mouse(S, k) {
    var K = S.K;
    S.board_t = K.BOARD_T;
    pts(S, 1000);
    job(S, MICE);
    if (S.drops === 0) {
      if (S.did[MICE] < K.NIGHTS[S.row][MICE]) pass_over(S, MICE);
      pts(S, 5000);
      S.latch_t = K.NIGHTS[S.row][N_LATCH];
      S.gate = 0;
      S.mice_t = S.mid ? 1 : K.MICE_T;
      S.emit(EV.LATCHED);
    }
  }

  function nearest_mouse(S) {
    var ln = S.line(S.y), best = 9999, k = -1, i, d;
    for (i = 0; i < 3; i++) {
      if (S.drops & (1 << i)) {
        d = S.T.mice[i] - ln;
        if (d < 0) d = -d;
        if (d < best) { best = d; k = i; }
      }
    }
    return k;
  }

  function grab(S) {
    var K = S.K, n;
    S.pick = S.pick < 2 ? S.pick + 1 : 0;
    S.vx = S.vy = 0;
    S.state = ST_BOX;
    S.timer = K.HOLD_BOX;
    S.clip = CL_LID;
    S.emit(EV.GRAB);
    n = S.did[MUSIC];
    job(S, MUSIC);
    if (S.did[MUSIC] > n && S.mid === 0) {
      S.timer += K.HOLD_WAKE;
      if (S.did[MUSIC] < K.NIGHTS[S.row][MUSIC]) pass_over(S, MUSIC);
    }
  }

  function ball_search(S) {
    var K = S.K;
    if (S.state !== ST_PLAY || S.fup || S.vx > K.STILL_V || S.vx < -K.STILL_V || S.vy > K.STILL_V || S.vy < -K.STILL_V) {
      S.still = 0;
      return;
    }
    S.still += 1;
    if (S.still === K.STILL_T) {
      S.still = 0;
      S.vx = S.phase & 0x100 ? K.SHAKE_VX : -K.SHAKE_VX;
      S.vy = -K.SHAKE_VY;
    }
  }

  function clocks(S) {
    var b, cx, row;
    if (S.save_t) S.save_t -= 1;
    if (S.hunt_t) S.hunt_t -= 1;
    if (S.stroke_t) S.stroke_t -= 1;
    if (S.hoot_t) S.hoot_t -= 1;
    if (S.board_t) S.board_t -= 1;
    if (S.bird_t) S.bird_t -= 1;
    if (S.song_t) {
      S.song_t -= 1;
      if (S.song_t === 0) { S.song = 0; S.emit(EV.SONGEND); }
    }
    if (S.latch_t) {
      S.latch_t -= 1;
      if (S.latch_t === 0) { S.gate = 1; S.emit(EV.UNLATCHED); }
    }
    if (S.mice_t) {
      S.mice_t -= 1;
      if (S.mice_t === 0) {
        b = S.BANK;
        cx = S.x >> 9;
        row = S.line(S.y) >> 1;
        if (S.state === ST_PLAY && cx >= b[0] - 2 && row >= b[1] - 2 && cx < b[2] + 2 && row < b[3] + 2) {
          S.mice_t = 1;
        } else {
          S.drops = 7;
          S.emit(EV.MICE);
        }
      }
    }
    if (S.slip_t) {
      S.slip_t -= 1;
      if (S.slip_t === 0 && S.dest) {
        S.dest = 0;
        S.emit(EV.SLIP);
        if (S.state !== ST_RAIL) S.set_points(0);
      }
    }
    if (S.mid_t) {
      S.mid_t -= 1;
      if (S.mid_t === 0) {
        S.emit(EV.MISSED);
        nightfall(S);
        S.freeze(S.K.HOLD_MISSED, CL_MISSED);
      }
    }
  }

  function erules(S) {
    var K = S.K, i, e, code, arg, n, k;
    if (S.state === ST_PLAY || S.state === ST_RAIL) {
      S.tenth -= 1;
      if (S.tenth === 0) {
        S.tenth = K.TENTH;
        ball_search(S);
        if (!S.tilted) clocks(S);
      }
    }
    if (S.tilt_m) S.tilt_m -= 1;
    i = 0;
    while (i < S.ev.length) {
      e = S.ev[i];
      i += 1;
      code = e >> 8;
      arg = e & 255;
      if (code === EV.FLIP) continue;
      if (code === EV.DRAIN) {
        if (S.tilted === 0 && S.save_t) {
          S.save_t = 0;
          S.saved = 1;
          S.emit(EV.SAVED);
        } else if (S.tilted === 0 && S.back) {
          S.turn_back();
        } else {
          S.emit(EV.LOST, S.ball);
          if (S.tilted) {
            S.timer = K.HOLD_TILT;
            S.clip = CL_TILT;
            if (S.drops === 0 && S.mice_t === 0) S.mice_t = 1;
          }
          S.tilted = 0;
          S.tilt_m = 0;
          S.saved = 0;
          if (S.ball === S.balls) {
            S.state = ST_OVER;
            S.clip = CL_GAMEOVER;
            S.emit(EV.GAMEOVER);
          } else {
            S.ball += 1;
          }
        }
      } else if (S.tilted) {
        continue;
      } else if (code === EV.TARGET) {
        if (arg < 6) {
          pts(S, 500);
          S.emit(EV.KEY, arg);
          job(S, WIND);
        } else if (arg < 9) {
          n = arg - 6;
          pts(S, 500);
          S.emit(EV.LEVER, n);
          S.dest = n;
          S.slip_t = n ? K.NIGHTS[S.row][N_SLIP] : 0;
          S.set_points(n);
          if (S.mid) {
            stroke(S);
          } else if ((S.levs & (1 << n)) === 0) {
            S.levs |= 1 << n;
            job(S, SIGNALS);
          }
        } else if (arg === 9) {
          if (S.mid) stroke(S);
          else if (S.song) pts(S, 50);
          else grab(S);
        } else if (arg === 10) {
          pts(S, 500 * S.hour);
          S.emit(EV.STRIKE, S.hour);
          job(S, CLOCK);
        } else if (S.board_t === 0) {
          k = nearest_mouse(S);
          if (k >= 0) {
            S.drops &= ~(1 << k);
            S.emit(EV.MOUSE, k);
          }
        }
      } else if (code === EV.MOUSE) {
        mouse(S, arg);
      } else if (code === EV.CUP || code === EV.BOB) {
        pts(S, 100);
      } else if (code === EV.WHEEL) {
        pts(S, 50);
      } else if (code === EV.SPIN || code === EV.VANE) {
        pts(S, 200);
      } else if (code === EV.HEAD) {
        if (S.hoot_t === 0) {
          S.hoot_t = K.HOOT_T;
          pts(S, 250);
          S.emit(EV.HOOT);
          if (S.mid === 0) S.ask = next_job(S, S.ask);
        }
      } else if (code === EV.RAIL) {
        pts(S, 1000);
        if (S.mid) stroke(S);
      } else if (code === EV.HUNT) {
        pts(S, 1000 * arg);
        if (S.mid) stroke(S);
      } else if (code === EV.TRAP) {
        pts(S, 1500);
        if (arg) S.hunt_t = K.HUNT_T;
        else grab(S);
      } else if (code === EV.HOME) {
        pts(S, 1000);
      } else if (code === EV.UP || code === EV.ROUND) {
        pts(S, 2000);
        job(S, CLOCK);
      } else if (code === EV.UNDER) {
        pts(S, 2000);
        if (S.mid) stroke(S);
        if (S.drops) {
          k = S.drops & 1 ? 0 : S.drops & 2 ? 1 : 2;
          S.drops &= ~(1 << k);
          S.emit(EV.MOUSE, k);
        }
      } else if (code === EV.BIRD) {
        pts(S, 10000);
        S.bird_t = 0;
        S.saved = 0;
        S.save_t = K.NIGHTS[S.row][N_SAVE] + K.SAVE_MORE;
      } else if (code === EV.NUDGE) {
        S.tilt_m += K.TILT_ADD;
        if (S.tilt_m > K.TILT_MAX) {
          S.tilted = 1;
          S.emit(EV.TILT);
        } else if (S.tilt_m > K.TILT_ADD) {
          S.emit(EV.TILTWARN);
        }
      }
    }
  }

  root.ESCAPE = {ESim: ESim, erules: erules, job: job, nightfall: nightfall, EV: EV, EV_NAMES: EV_NAMES, CLIP_NAMES: CLIP_NAMES, CLIP_FRAMES: CLIP_FRAMES,
    JOB_AT: JOB_AT, SEG_TRAP: SEG_TRAP, RING: RING, NIGHTS: NIGHTS, STROKES: STROKES, ASKED: ASKED,
    ST_PLAY: ST_PLAY, ST_WAIT: ST_WAIT, ST_CARRY: ST_CARRY, ST_DRAINED: ST_DRAINED, ST_OVER: ST_OVER, ST_RAIL: ST_RAIL,
    ST_BOX: ST_BOX, ST_FREEZE: ST_FREEZE, ST_CATCH: ST_CATCH, ST_BACK: ST_BACK,
    K_LEFT: K_LEFT, K_RIGHT: K_RIGHT, K_PLUNGE: K_PLUNGE, K_NL: K_NL, K_NR: K_NR, K_NU: K_NU};
})(typeof module !== "undefined" && module.exports ? module.exports : this);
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
Flip.data("escapement", {"table":{"abi":1,"ball_r":2048,"bird":{"r":4352,"x":13312,"y":33792},"blobs":{"map0":[0,51200],"patch:latch":[64000,169],"patch:mouse":[64169,68],"regions":[51200,12800]},"bob":{"path":[[119,19456,239,-1],[358,19453,239,-4],[596,19447,238,-7],[834,19438,238,-10],[1072,19426,237,-13],[1308,19412,236,-16],[1544,19395,235,-19],[1778,19375,234,-21],[2011,19352,232,-24],[2243,19326,231,-27],[2473,19298,229,-29],[2701,19268,227,-32],[2927,19235,225,-34],[3151,19199,223,-37],[3372,19162,220,-39],[3591,19122,218,-41],[3808,19080,215,-43],[4022,19036,212,-45],[4233,18990,209,-47],[4441,18942,206,-48],[4645,18893,203,-50],[4847,18843,200,-51],[5045,18791,196,-53],[5239,18737,193,-54],[5430,18683,189,-55],[5618,18627,185,-56],[5801,18571,181,-57],[5980,18514,177,-57],[6156,18457,173,-58],[6327,18399,169,-58],[6494,18340,165,-58],[6657,18282,161,-58],[6815,18223,156,-58],[6969,18165,152,-58],[7118,18107,147,-58],[7263,18049,143,-57],[7404,17992,138,-57],[7539,17936,133,-56],[7670,17880,129,-55],[7796,17826,124,-54],[7918,17772,119,-53],[8034,17720,114,-52],[8146,17669,109,-50],[8252,17619,104,-49],[8354,17571,99,-47],[8451,17525,94,-45],[8543,17480,89,-44],[8630,17437,84,-42],[8712,17397,79,-40],[8788,17358,74,-38],[8860,17322,69,-35],[8927,17287,64,-33],[8988,17255,59,-31],[9045,17226,54,-28],[9096,17199,49,-26],[9142,17174,44,-23],[9183,17152,39,-21],[9219,17133,33,-18],[9250,17116,28,-15],[9276,17103,23,-13],[9296,17091,18,-10],[9312,17083,13,-7],[9322,17077,8,-4],[9327,17075,3,-1],[9327,17075,-3,1],[9322,17077,-8,4],[9312,17083,-13,7],[9296,17091,-18,10],[9276,17103,-23,13],[9250,17116,-28,15],[9219,17133,-33,18],[9183,17152,-39,21],[9142,17174,-44,23],[9096,17199,-49,26],[9045,17226,-54,28],[8988,17255,-59,31],[8927,17287,-64,33],[8860,17322,-69,35],[8788,17358,-74,38],[8712,17397,-79,40],[8630,17437,-84,42],[8543,17480,-89,44],[8451,17525,-94,45],[8354,17571,-99,47],[8252,17619,-104,49],[8146,17669,-109,50],[8034,17720,-114,52],[7918,17772,-119,53],[7796,17826,-124,54],[7670,17880,-129,55],[7539,17936,-133,56],[7404,17992,-138,57],[7263,18049,-143,57],[7118,18107,-147,58],[6969,18165,-152,58],[6815,18223,-156,58],[6657,18282,-161,58],[6494,18340,-165,58],[6327,18399,-169,58],[6156,18457,-173,58],[5980,18514,-177,57],[5801,18571,-181,57],[5618,18627,-185,56],[5430,18683,-189,55],[5239,18737,-193,54],[5045,18791,-196,53],[4847,18843,-200,51],[4645,18893,-203,50],[4441,18942,-206,48],[4233,18990,-209,47],[4022,19036,-212,45],[3808,19080,-215,43],[3591,19122,-218,41],[3372,19162,-220,39],[3151,19199,-223,37],[2927,19235,-225,34],[2701,19268,-227,32],[2473,19298,-229,29],[2243,19326,-231,27],[2011,19352,-232,24],[1778,19375,-234,21],[1544,19395,-235,19],[1308,19412,-236,16],[1072,19426,-237,13],[834,19438,-238,10],[596,19447,-238,7],[358,19453,-239,4],[119,19456,-239,1]],"r":4864,"x":57856,"y":46694},"catch":[5632,186163],"cell":[2,2],"cols":160,"cups":[[11776,47923],[20992,31949],[31232,54682]],"displays":[[8,8,136,56],[104,440,232,488]],"drawer":[35840,82944],"flippers":[{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":10968,"name":"left","px":28160,"py":182477,"rb":3738,"rest":86,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":10968,"name":"right","px":53760,"py":182477,"rb":3738,"rest":426,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":11359,"name":"top","px":5632,"py":63283,"rb":3738,"rest":73,"rt":2918,"swing":162,"taper":4727,"tcos":16341,"tsin":1182},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":11772,"name":"claw","px":76288,"py":114278,"rb":3738,"rest":421,"rt":2918,"swing":162,"taper":4561,"tcos":16344,"tsin":1140}],"launch":[[77824,184320],[78848,132096],[78848,76800],[77824,46080],[77824,29491],[75264,17203],[69120,9216],[60928,6144],[59392,9216]],"mice":[175,197,219],"name":"ESCAPEMENT","normals":[[16384,0],[16305,1606],[16069,3196],[15679,4756],[15137,6270],[14449,7723],[13623,9102],[12665,10394],[11585,11585],[10394,12665],[9102,13623],[7723,14449],[6270,15137],[4756,15679],[3196,16069],[1606,16305],[0,16384],[-1606,16305],[-3196,16069],[-4756,15679],[-6270,15137],[-7723,14449],[-9102,13623],[-10394,12665],[-11585,11585],[-12665,10394],[-13623,9102],[-14449,7723],[-15137,6270],[-15679,4756],[-16069,3196],[-16305,1606],[-16384,0],[-16305,-1606],[-16069,-3196],[-15679,-4756],[-15137,-6270],[-14449,-7723],[-13623,-9102],[-12665,-10394],[-11585,-11585],[-10394,-12665],[-9102,-13623],[-7723,-14449],[-6270,-15137],[-4756,-15679],[-3196,-16069],[-1606,-16305],[0,-16384],[1606,-16305],[3196,-16069],[4756,-15679],[6270,-15137],[7723,-14449],[9102,-13623],[10394,-12665],[11585,-11585],[12665,-10394],[13623,-9102],[14449,-7723],[15137,-6270],[15679,-4756],[16069,-3196],[16305,-1606]],"patches":[{"blob":"patch:latch","ch":13,"cw":13,"cx0":9,"cy0":237,"kind":"gate","name":"latch"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":79,"kind":"drop","name":"mouse 0"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":90,"kind":"drop","name":"mouse 1"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":101,"kind":"drop","name":"mouse 2"}],"piece_first":{"left":6,"right":17,"siding":0,"up":3},"piece_last":{"left":16,"right":29,"siding":2,"up":5},"reg_cell":4,"reg_cols":80,"reg_rows":160,"regions":{"BIRD":28,"BOARD":16,"BODY":26,"BOX":14,"BUMPER1":2,"BUMPER2":3,"BUMPER3":4,"CLOCK":15,"DRAIN":25,"KEY0":5,"KEY1":6,"KEY2":7,"KEY3":8,"KEY4":9,"KEY5":10,"LAST_EDGE":25,"LAST_WALL":16,"LEVER0":11,"LEVER1":12,"LEVER2":13,"NONE":0,"OUTLANE":19,"RAMP":20,"ROUND":22,"RUN":23,"SIDING":21,"SLING_L":1,"SLING_R":255,"SPIN":17,"STANDUP1":5,"STANDUP4":16,"SWEEP":29,"VANE":18,"WELL":24,"WHEEL0":26,"WHEEL1":27},"rows":320,"segs":[{"bck":4,"fwd":0,"len":6476,"piece":"siding","ux":-5181,"uy":-15543,"x":52736,"y":97075},{"bck":0,"fwd":0,"len":6656,"piece":"siding","ux":-6302,"uy":-15124,"x":50688,"y":90931},{"bck":0,"fwd":1,"len":5285,"piece":"siding","ux":-9523,"uy":-13332,"x":48128,"y":84787},{"bck":4,"fwd":0,"len":14134,"piece":"up","ux":-297,"uy":-16381,"x":48896,"y":115507},{"bck":0,"fwd":0,"len":11718,"piece":"up","ux":-1432,"uy":-16321,"x":48640,"y":101376},{"bck":0,"fwd":1,"len":9565,"piece":"up","ux":-4385,"uy":-15786,"x":47616,"y":89702},{"bck":5,"fwd":0,"len":8434,"piece":"left","ux":-7957,"uy":-14322,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":9252,"piece":"left","ux":-14506,"uy":-7616,"x":40960,"y":73114},{"bck":0,"fwd":0,"len":8215,"piece":"left","ux":-16338,"uy":-1225,"x":32768,"y":68813},{"bck":0,"fwd":8,"len":3078,"piece":"left","ux":-16125,"uy":2902,"x":24576,"y":68198},{"bck":8,"fwd":0,"len":7327,"piece":"left","ux":-16125,"uy":2902,"x":21547,"y":68744},{"bck":0,"fwd":0,"len":8060,"piece":"left","ux":-14570,"uy":7493,"x":14336,"y":70042},{"bck":0,"fwd":0,"len":7062,"piece":"left","ux":-4751,"uy":15680,"x":7168,"y":73728},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":80486},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":105370},{"bck":0,"fwd":0,"len":11197,"piece":"left","ux":10489,"uy":12587,"x":5120,"y":130253},{"bck":0,"fwd":2,"len":11866,"piece":"left","ux":7776,"uy":14421,"x":12288,"y":138854},{"bck":5,"fwd":0,"len":7805,"piece":"right","ux":5374,"uy":-15478,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":7609,"piece":"right","ux":14333,"uy":-7938,"x":47616,"y":73114},{"bck":0,"fwd":0,"len":12932,"piece":"right","ux":16217,"uy":-2335,"x":54272,"y":69427},{"bck":0,"fwd":9,"len":4145,"piece":"right","ux":14049,"uy":-8429,"x":67072,"y":67584},{"bck":9,"fwd":0,"len":4215,"piece":"right","ux":14049,"uy":-8429,"x":70626,"y":65452},{"bck":0,"fwd":0,"len":7533,"piece":"right","ux":7238,"uy":-14699,"x":74240,"y":63283},{"bck":0,"fwd":0,"len":10448,"piece":"right","ux":401,"uy":-16379,"x":77568,"y":56525},{"bck":0,"fwd":0,"len":16589,"piece":"right","ux":0,"uy":-16384,"x":77824,"y":46080},{"bck":0,"fwd":0,"len":12552,"piece":"right","ux":-3342,"uy":-16040,"x":77824,"y":29491},{"bck":0,"fwd":0,"len":10077,"piece":"right","ux":-9990,"uy":-12986,"x":75264,"y":17203},{"bck":0,"fwd":0,"len":8749,"piece":"right","ux":-15341,"uy":-5753,"x":69120,"y":9216},{"bck":0,"fwd":0,"len":8709,"piece":"right","ux":-16374,"uy":578,"x":60928,"y":6144},{"bck":0,"fwd":3,"len":9399,"piece":"right","ux":-14280,"uy":8032,"x":52224,"y":6451}],"under":[[6144,73114],[7680,80486],[17920,72499],[16896,61440],[5632,54682],[5120,54682]],"up_out":[45312,12595],"wait":[77824,184320],"wheels":[{"r":6400,"spin":190,"x":23552,"y":160973},{"r":5888,"spin":-190,"x":62976,"y":153600}],"world":[320,640]},"tablebin":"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","K":{"RATE":140,"G":4,"DRAG_SH":11,"VMAX":1568,"SUB_V":1930,"E_WALL":115,"E_RUBBER":115,"E_KICK":128,"E_FLIP":90,"SKIN":24,"FLIP_REST":128,"FRIC_N":1,"KICK_MIN":33,"BUMP_V":512,"SLING_MIN":37,"SLING_V":256,"REST_V":33,"CREEP_V":52,"PUSH_SH":7,"PUSH_MAX":20,"SWING":[162,162,162,162],"W_UP":18,"ACC_UP":18,"W_DN":7,"ACC_DN":2,"CAP0":0,"CAP_U1":2048,"CAP_K1":58,"CAP_K2":141,"WCAP_K":17,"WCAP_MIN":4,"W_SOFT":1,"ACC_UP2":18,"K_W":402,"FBOX":17408,"FBOX_FIT":1,"FBOX_PAD":5632,"CAP_SCALE":0,"NUDGE":147,"NUDGE_COOL":40,"TILT_ADD":420,"TILT_MAX":1000,"SERVE_T":98,"STEPS":4,"TENTH":14,"BIRD_E":166,"BIRD_V":400,"E_WHEEL":115,"WHEEL_MIN":73,"WHEEL_KICK":110,"WHEEL_GRIP":90,"E_BOB":128,"BOB_MIN":37,"RAIL_G":5898,"RAMP_MIN":219,"SIDING_MIN":110,"VANE_MIN":146,"ROUND_MIN":73,"TRAP_VY":55,"PULL_MAX":126,"PULL_K":201,"LAUNCH_V":48,"LAUNCH_VY":329,"DRAWER_V":421,"POPUP_V":37,"SPRING_V":951,"CATCH_SAVE":77,"CATCH_BACK":126,"HOLD_BOX":336,"HOLD_WAKE":168,"HOLD_MIDNIGHT":420,"HOLD_RUNS":490,"HOLD_MISSED":187,"HOLD_TILT":234,"REWIND":161,"JUMP":6272,"STILL_T":15,"STILL_V":32,"SHAKE_VX":110,"SHAKE_VY":366,"SONG_T":300,"BIRD_T":200,"SAVE_MORE":50,"MICE_T":200,"HUNT_T":90,"STROKE_T":4,"HOOT_T":6,"BOARD_T":3,"LAUNCH_LEGS":[[51,20,-1024],[55,0,-1005],[30,-34,-1024],[17,0,-976],[12,-213,-1024],[10,-614,-799],[9,-910,-341],[3,-512,1024]],"UNDER_LEGS":[[27,57,273],[47,218,-170],[41,-25,-270],[47,-240,-144],[2,-256,0]],"WHEEL_V":[347,-347],"SEG_G":[-22,-21,-19,-23,-23,-22,-20,-11,-2,4,4,11,22,23,23,18,20,-22,-11,-3,-12,-12,-21,-23,-23,-23,-18,-8,2,11],"NIGHTS":[[4,3,1,3,2,100,150,0,1,3,450,234],[5,3,1,3,3,80,130,0,1,3,400,253],[6,3,2,4,4,60,110,180,2,3,350,275],[6,3,2,4,4,40,90,120,2,3,300,302],[6,3,2,5,4,40,70,120,2,2,250,334],[6,3,2,5,4,40,60,120,2,2,250,360]]},"TAB":{"SIN":[0,101,201,302,402,503,603,704,804,904,1005,1105,1205,1306,1406,1506,1606,1706,1806,1906,2006,2105,2205,2305,2404,2503,2603,2702,2801,2900,2999,3098,3196,3295,3393,3492,3590,3688,3786,3883,3981,4078,4176,4273,4370,4467,4563,4660,4756,4852,4948,5044,5139,5235,5330,5425,5520,5614,5708,5803,5897,5990,6084,6177,6270,6363,6455,6547,6639,6731,6823,6914,7005,7096,7186,7276,7366,7456,7545,7635,7723,7812,7900,7988,8076,8163,8250,8337,8423,8509,8595,8680,8765,8850,8935,9019,9102,9186,9269,9352,9434,9516,9598,9679,9760,9841,9921,10001,10080,10159,10238,10316,10394,10471,10549,10625,10702,10778,10853,10928,11003,11077,11151,11224,11297,11370,11442,11514,11585,11656,11727,11797,11866,11935,12004,12072,12140,12207,12274,12340,12406,12472,12537,12601,12665,12729,12792,12854,12916,12978,13039,13100,13160,13219,13279,13337,13395,13453,13510,13567,13623,13678,13733,13788,13842,13896,13949,14001,14053,14104,14155,14206,14256,14305,14354,14402,14449,14497,14543,14589,14635,14680,14724,14768,14811,14854,14896,14937,14978,15019,15059,15098,15137,15175,15213,15250,15286,15322,15357,15392,15426,15460,15493,15525,15557,15588,15619,15649,15679,15707,15736,15763,15791,15817,15843,15868,15893,15917,15941,15964,15986,16008,16029,16049,16069,16088,16107,16125,16143,16160,16176,16192,16207,16221,16235,16248,16261,16273,16284,16295,16305,16315,16324,16332,16340,16347,16353,16359,16364,16369,16373,16376,16379,16381,16383,16384,16384,16384,16383,16381,16379,16376,16373,16369,16364,16359,16353,16347,16340,16332,16324,16315,16305,16295,16284,16273,16261,16248,16235,16221,16207,16192,16176,16160,16143,16125,16107,16088,16069,16049,16029,16008,15986,15964,15941,15917,15893,15868,15843,15817,15791,15763,15736,15707,15679,15649,15619,15588,15557,15525,15493,15460,15426,15392,15357,15322,15286,15250,15213,15175,15137,15098,15059,15019,14978,14937,14896,14854,14811,14768,14724,14680,14635,14589,14543,14497,14449,14402,14354,14305,14256,14206,14155,14104,14053,14001,13949,13896,13842,13788,13733,13678,13623,13567,13510,13453,13395,13337,13279,13219,13160,13100,13039,12978,12916,12854,12792,12729,12665,12601,12537,12472,12406,12340,12274,12207,12140,12072,12004,11935,11866,11797,11727,11656,11585,11514,11442,11370,11297,11224,11151,11077,11003,10928,10853,10778,10702,10625,10549,10471,10394,10316,10238,10159,10080,10001,9921,9841,9760,9679,9598,9516,9434,9352,9269,9186,9102,9019,8935,8850,8765,8680,8595,8509,8423,8337,8250,8163,8076,7988,7900,7812,7723,7635,7545,7456,7366,7276,7186,7096,7005,6914,6823,6731,6639,6547,6455,6363,6270,6177,6084,5990,5897,5803,5708,5614,5520,5425,5330,5235,5139,5044,4948,4852,4756,4660,4563,4467,4370,4273,4176,4078,3981,3883,3786,3688,3590,3492,3393,3295,3196,3098,2999,2900,2801,2702,2603,2503,2404,2305,2205,2105,2006,1906,1806,1706,1606,1506,1406,1306,1205,1105,1005,904,804,704,603,503,402,302,201,101,0,-101,-201,-302,-402,-503,-603,-704,-804,-904,-1005,-1105,-1205,-1306,-1406,-1506,-1606,-1706,-1806,-1906,-2006,-2105,-2205,-2305,-2404,-2503,-2603,-2702,-2801,-2900,-2999,-3098,-3196,-3295,-3393,-3492,-3590,-3688,-3786,-3883,-3981,-4078,-4176,-4273,-4370,-4467,-4563,-4660,-4756,-4852,-4948,-5044,-5139,-5235,-5330,-5425,-5520,-5614,-5708,-5803,-5897,-5990,-6084,-6177,-6270,-6363,-6455,-6547,-6639,-6731,-6823,-6914,-7005,-7096,-7186,-7276,-7366,-7456,-7545,-7635,-7723,-7812,-7900,-7988,-8076,-8163,-8250,-8337,-8423,-8509,-8595,-8680,-8765,-8850,-8935,-9019,-9102,-9186,-9269,-9352,-9434,-9516,-9598,-9679,-9760,-9841,-9921,-10001,-10080,-10159,-10238,-10316,-10394,-10471,-10549,-10625,-10702,-10778,-10853,-10928,-11003,-11077,-11151,-11224,-11297,-11370,-11442,-11514,-11585,-11656,-11727,-11797,-11866,-11935,-12004,-12072,-12140,-12207,-12274,-12340,-12406,-12472,-12537,-12601,-12665,-12729,-12792,-12854,-12916,-12978,-13039,-13100,-13160,-13219,-13279,-13337,-13395,-13453,-13510,-13567,-13623,-13678,-13733,-13788,-13842,-13896,-13949,-14001,-14053,-14104,-14155,-14206,-14256,-14305,-14354,-14402,-14449,-14497,-14543,-14589,-14635,-14680,-14724,-14768,-14811,-14854,-14896,-14937,-14978,-15019,-15059,-15098,-15137,-15175,-15213,-15250,-15286,-15322,-15357,-15392,-15426,-15460,-15493,-15525,-15557,-15588,-15619,-15649,-15679,-15707,-15736,-15763,-15791,-15817,-15843,-15868,-15893,-15917,-15941,-15964,-15986,-16008,-16029,-16049,-16069,-16088,-16107,-16125,-16143,-16160,-16176,-16192,-16207,-16221,-16235,-16248,-16261,-16273,-16284,-16295,-16305,-16315,-16324,-16332,-16340,-16347,-16353,-16359,-16364,-16369,-16373,-16376,-16379,-16381,-16383,-16384,-16384,-16384,-16383,-16381,-16379,-16376,-16373,-16369,-16364,-16359,-16353,-16347,-16340,-16332,-16324,-16315,-16305,-16295,-16284,-16273,-16261,-16248,-16235,-16221,-16207,-16192,-16176,-16160,-16143,-16125,-16107,-16088,-16069,-16049,-16029,-16008,-15986,-15964,-15941,-15917,-15893,-15868,-15843,-15817,-15791,-15763,-15736,-15707,-15679,-15649,-15619,-15588,-15557,-15525,-15493,-15460,-15426,-15392,-15357,-15322,-15286,-15250,-15213,-15175,-15137,-15098,-15059,-15019,-14978,-14937,-14896,-14854,-14811,-14768,-14724,-14680,-14635,-14589,-14543,-14497,-14449,-14402,-14354,-14305,-14256,-14206,-14155,-14104,-14053,-14001,-13949,-13896,-13842,-13788,-13733,-13678,-13623,-13567,-13510,-13453,-13395,-13337,-13279,-13219,-13160,-13100,-13039,-12978,-12916,-12854,-12792,-12729,-12665,-12601,-12537,-12472,-12406,-12340,-12274,-12207,-12140,-12072,-12004,-11935,-11866,-11797,-11727,-11656,-11585,-11514,-11442,-11370,-11297,-11224,-11151,-11077,-11003,-10928,-10853,-10778,-10702,-10625,-10549,-10471,-10394,-10316,-10238,-10159,-10080,-10001,-9921,-9841,-9760,-9679,-9598,-9516,-9434,-9352,-9269,-9186,-9102,-9019,-8935,-8850,-8765,-8680,-8595,-8509,-8423,-8337,-8250,-8163,-8076,-7988,-7900,-7812,-7723,-7635,-7545,-7456,-7366,-7276,-7186,-7096,-7005,-6914,-6823,-6731,-6639,-6547,-6455,-6363,-6270,-6177,-6084,-5990,-5897,-5803,-5708,-5614,-5520,-5425,-5330,-5235,-5139,-5044,-4948,-4852,-4756,-4660,-4563,-4467,-4370,-4273,-4176,-4078,-3981,-3883,-3786,-3688,-3590,-3492,-3393,-3295,-3196,-3098,-2999,-2900,-2801,-2702,-2603,-2503,-2404,-2305,-2205,-2105,-2006,-1906,-1806,-1706,-1606,-1506,-1406,-1306,-1205,-1105,-1005,-904,-804,-704,-603,-503,-402,-302,-201,-101],"ATAN":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16,8,5,3,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,16,11,8,6,5,4,3,3,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,16,13,10,8,7,6,5,4,4,3,3,3,2,2,2,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,16,14,11,9,8,7,6,5,5,4,4,4,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,1,1,1,1,1,16,14,12,10,9,8,7,6,6,5,5,4,4,4,3,3,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,2,16,14,13,11,10,9,8,7,7,6,6,5,5,4,4,4,4,3,3,3,3,3,3,3,2,2,2,2,2,2,2,2,16,15,13,12,11,10,9,8,7,7,6,6,5,5,5,4,4,4,4,4,3,3,3,3,3,3,3,3,2,2,2,2,16,15,14,12,11,10,9,9,8,7,7,6,6,6,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,3,3,3,16,15,14,13,12,11,10,9,9,8,7,7,7,6,6,6,5,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,16,15,14,13,12,11,10,10,9,9,8,8,7,7,6,6,6,5,5,5,5,5,4,4,4,4,4,4,3,3,3,3,16,15,14,13,12,12,11,10,10,9,8,8,8,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,4,3,16,15,14,14,13,12,11,11,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,16,15,14,14,13,12,12,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,5,4,4,4,4,16,15,15,14,13,13,12,11,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,6,5,5,5,5,5,5,4,4,16,15,15,14,13,13,12,12,11,10,10,10,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,5,16,15,15,14,14,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,6,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,5,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,16,15,15,14,14,14,13,13,12,12,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,6,6,6,6,6,16,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,7,6,6,6,16,16,15,15,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,6,6,16,16,15,15,14,14,13,13,13,12,12,11,11,11,10,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,16,16,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,16,16,15,15,15,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,12,12,12,12,11,11,11,10,10,10,10,10,9,9,9,9,9,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,9,8,8,8]},"plate":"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","cover":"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","pal":"AAAACAgUDBAgFBwtICg9MT1VSVlxbX2WJC09VWF9gpaussLb3+v3////GAwINSAMXT0Uil0gtoYx265R99uK//fKJAwMTRwUfTUcrlUx34JR+7qOCCAkFEVBNXFpebKeFAwMKBgURSgcZUEojl05YSQEulkI+6Yk/+OGRQgUqhgk911NDBhBGDl9PW2+lsLvGBhNKChpRTGCbT2KnlGKzml1745h/75t/+umHBQxOShRYUFplmllzpp5886e/+/ODBAcGBwoKC01OTlFRUlRVVlhZWlxdXl9hoqOlpqeqqquurq+ysrO29vf7+/v////EAgAHBAEKBgENSAIQSgIUTUMYT0QcUkQglUUkmEYomkYtnUcxoIg244g65ok/6oocVEgBAQEBAQEBAQEPSQMaUkcjmktBAQEBAQE/8JVSSgUSSgU/8JVSSgUSSgUAAAAFBwtFBwtFBwtFBwtAAAAFBwtFBwtFBwtFBwt/11JcU0cGDF1/64oNRwMNRwM/85ZOQwQDDEtTSQQ68qeOSQMcVE9KCQg5751pnktRT0xJBQQuoo138J1slk1slk1fTUcslk1fTUcfTUcfTUcfTUcslk1slk1slk1fTUc//fKKBgMfVUcjmEgmm0k/11JBAgMztvrztvrBAgMBAgMhpqyhpqyhpqyhpqyHElFKF1Vlv/XBAQIBAQIBAQIBAQIBAQIBAQI16pNBAQIBAQIBAQIBAQIBAQIBAQIBAQI99+WBAQIBAQIqnktBAQIBAQIBAQI+++yzp5FVTkUmm0kFCBJQRQUEDUtRSQYQS0UFCBJQRQUEDUtRSQYQS0U/31dOSQQECBNec7/ec7/ec7/CCAYhpqyBAQIhpqyBAQIFBQYLRgMroItFBQYICAoDBQgpnUtFBQYDBQgQU1pFBQYDBQgICAoICAoICAoFBQYQTUcDAgENS0cBAQEBAQIEAwMTT0YMSAMFBAMKCQUNS0cEAwIBAAAFBAIBAQIfVkgvpZFYUUYqpZdBAQIIBwYyqZVxqJV","low":"DAgIHBAMLRwQRS0YWT0cDAwUGBwtLTlNIAwMSRwUFDEtFBQYKCgtQUFBXVlZhoJ5","colours":{"runs":[{"name":"train","start":96,"n":9,"ms":112,"k":20,"at":0,"zone":null,"kind":"cycle"},{"name":"works","start":192,"n":8,"ms":85,"k":16,"at":540,"zone":"top","kind":"cycle"},{"name":"cups","start":200,"n":3,"ms":150,"k":6,"at":924,"zone":"top","kind":"lamp","on":978,"off":987},{"name":"hand","start":203,"n":19,"ms":500,"k":12,"at":996,"zone":"top","kind":"state"},{"name":"chain","start":192,"n":4,"ms":95,"k":4,"at":1680,"zone":"low","kind":"cycle"},{"name":"keys","start":105,"n":6,"ms":330,"k":3,"at":1728,"zone":null,"kind":"lamp","on":1782,"off":1800},{"name":"mouse0","start":222,"n":5,"ms":600,"k":5,"at":1818,"zone":"top","kind":"state"},{"name":"mouse1","start":111,"n":5,"ms":600,"k":5,"at":1893,"zone":null,"kind":"state"},{"name":"mouse2","start":116,"n":5,"ms":600,"k":5,"at":1968,"zone":null,"kind":"state"},{"name":"levers","start":121,"n":3,"ms":700,"k":3,"at":2043,"zone":null,"kind":"lamp","on":2070,"off":2079},{"name":"wish","start":124,"n":3,"ms":260,"k":6,"at":2088,"zone":null,"kind":"lamp","on":2142,"off":2151},{"name":"songs","start":127,"n":3,"ms":420,"k":6,"at":2160,"zone":null,"kind":"lamp","on":2214,"off":2223},{"name":"jobs","start":196,"n":10,"ms":420,"k":6,"at":2232,"zone":"low","kind":"lamp","on":2412,"off":2442},{"name":"dest","start":206,"n":3,"ms":700,"k":3,"at":2472,"zone":"low","kind":"lamp","on":2499,"off":2508},{"name":"back","start":209,"n":3,"ms":300,"k":6,"at":2517,"zone":"low","kind":"lamp","on":2571,"off":2580},{"name":"vane","start":227,"n":5,"ms":70,"k":5,"at":2589,"zone":"top","kind":"cycle"},{"name":"points","start":130,"n":4,"ms":900,"k":2,"at":2664,"zone":null,"kind":"state"},{"name":"trapbox","start":134,"n":3,"ms":1300,"k":2,"at":2688,"zone":null,"kind":"state"},{"name":"trapclaw","start":137,"n":4,"ms":1300,"k":2,"at":2706,"zone":null,"kind":"state"},{"name":"owl","start":141,"n":12,"ms":700,"k":6,"at":2730,"zone":null,"kind":"state"},{"name":"barrel","start":153,"n":5,"ms":150,"k":5,"at":2946,"zone":null,"kind":"cycle"},{"name":"cuckoo","start":232,"n":12,"ms":220,"k":4,"at":3021,"zone":"top","kind":"state"},{"name":"arms","start":158,"n":6,"ms":900,"k":3,"at":3165,"zone":null,"kind":"state"},{"name":"rods","start":164,"n":4,"ms":110,"k":7,"at":3219,"zone":null,"kind":"state"},{"name":"latch","start":212,"n":5,"ms":1500,"k":2,"at":3303,"zone":"low","kind":"state"},{"name":"well","start":217,"n":16,"ms":420,"k":7,"at":3333,"zone":"low","kind":"state"},{"name":"climb","start":168,"n":3,"ms":130,"k":4,"at":3669,"zone":null,"kind":"cycle"},{"name":"rings","start":244,"n":5,"ms":125,"k":16,"at":3705,"zone":"top","kind":"cycle"},{"name":"pendulum","start":171,"n":21,"ms":83,"k":24,"at":3945,"zone":null,"kind":"cycle"},{"name":"clockrim","start":249,"n":7,"ms":70,"k":8,"at":5457,"zone":"top","kind":"cycle"},{"name":"floor","start":233,"n":14,"ms":110,"k":16,"at":5625,"zone":"low","kind":"cycle"},{"name":"fling","start":247,"n":9,"ms":45,"k":24,"at":6297,"zone":"low","kind":"cycle"}],"looks":{"work":{"art":null,"low":null,"runs":{}},"king":{"art":"BAAECAQIDAQMFAgQIAwULRQcQSAkXS0xIBAUSSAodUVFroJx47aW/9KqGAgEPRgEbS0InkUQ0mEU73ko76JZ98KKJAgIWRQIkiQMxj0U710o54pRFAgQJBQYQSQkgllNEAQIJAwMSRgMaSgUlj0ccRgA10EE/3kQ86ZVTQQIwhAQ+0EkFAgUJBQgSSQ1onltEAQMLQQUVQwYhhgYsi0U10kU83Ug/6o9/9+CFAQIMQwQWRwYlj0kzmkx96ZN/9eO","low":"DAQIHAgIMRAISRwMYSgMDAQIGAgQKBQYIAgIURQIHBAUEAgMIBAUMRgYRSAkaTUx","runs":{"train":{"ms":80,"k":20,"at":6945},"works":{"ms":60,"k":16,"at":7485},"hand":{"ms":500,"k":12,"at":7869},"chain":{"ms":67,"k":4,"at":8553},"mouse0":{"ms":600,"k":5,"at":8601},"mouse1":{"ms":600,"k":5,"at":8676},"mouse2":{"ms":600,"k":5,"at":8751},"vane":{"ms":50,"k":5,"at":8826},"points":{"ms":900,"k":2,"at":8901},"trapbox":{"ms":1300,"k":2,"at":8925},"trapclaw":{"ms":1300,"k":2,"at":8943},"owl":{"ms":700,"k":6,"at":8967},"barrel":{"ms":107,"k":5,"at":9183},"cuckoo":{"ms":220,"k":4,"at":9258},"arms":{"ms":900,"k":3,"at":9402},"rods":{"ms":110,"k":7,"at":9456},"latch":{"ms":1500,"k":2,"at":9540},"well":{"ms":420,"k":7,"at":9570},"rings":{"ms":89,"k":16,"at":9906},"pendulum":{"ms":83,"k":24,"at":10146},"clockrim":{"ms":50,"k":8,"at":11658},"floor":{"ms":78,"k":16,"at":11826},"fling":{"ms":32,"k":24,"at":12498}}},"green":{"art":"AAQMBAwgCBQtDCA9FC1NHEFlLV2CQYKqFDFNNWWSTZrCacLzhuv/mv//DBAUHCQkMUU5SWVRaY5tlrKKstuuqvffEBQYJCgoPUVBVWldgpJ9qsKqBCQxDElRIHV5SbKyDBAYFBwgJDExNUlBTWVZLTEtWWlRoq6CuuOyIBggST1BfX11CBxRED2SJHHSWcL/BBQtCCQ9ED1RHFVlNXV1WZaOirqmutu+7/vjCBQcECg1JElRVYJ5hrKivt/C6/vj","low":"CAwUEBQYGCAgJDUxMUU5CBAgECA9HD1dEBQYJCgoDDU9DBgkGC09KEVROV1pUYaK","runs":{"train":{"ms":149,"k":20,"at":13146},"works":{"ms":113,"k":16,"at":13686},"hand":{"ms":500,"k":12,"at":14070},"chain":{"ms":126,"k":4,"at":14754},"mouse0":{"ms":600,"k":5,"at":14802},"mouse1":{"ms":600,"k":5,"at":14877},"mouse2":{"ms":600,"k":5,"at":14952},"vane":{"ms":93,"k":5,"at":15027},"points":{"ms":900,"k":2,"at":15102},"trapbox":{"ms":1300,"k":2,"at":15126},"trapclaw":{"ms":1300,"k":2,"at":15144},"owl":{"ms":700,"k":6,"at":15168},"barrel":{"ms":200,"k":5,"at":15384},"cuckoo":{"ms":220,"k":4,"at":15459},"arms":{"ms":900,"k":3,"at":15603},"rods":{"ms":110,"k":7,"at":15657},"latch":{"ms":1500,"k":2,"at":15741},"well":{"ms":420,"k":7,"at":15771},"rings":{"ms":166,"k":16,"at":16107},"pendulum":{"ms":83,"k":24,"at":16347},"clockrim":{"ms":93,"k":8,"at":17859},"floor":{"ms":146,"k":16,"at":18027},"fling":{"ms":60,"k":24,"at":18699}}},"back":{"art":"DAgYFBAgHBQkJBwxLSg9QTlNVU1ldW2GMS09XVVtioaaurLG49vr9/P/GBQcMSQcVT0keVk1on1JvqZ5286+7+fvIBQcRSAkbTktllVFuoJtzra2IBwtOTVJXVVtlpKmGBQgJBwoPS0xVUFBdV1VVSgYnlko255J49e+ORQgiiQxymVhIBwtOTVJZV11sqq+NShdTT15bVmSinmqppa6vrLO0srf5+Pv+/v/KBxBTUFpeWmSjoKisqrC187j9/P7","low":"FBAcHBQgLSAkPTEtUT0xGBAkJCAxPTVJIBQcQSAkLSg9HBgoMSg9RT1RWVFpeXGO","runs":{"train":{"ms":112,"k":20,"at":19347},"works":{"ms":85,"k":16,"at":19887},"hand":{"ms":500,"k":12,"at":20271},"chain":{"ms":95,"k":4,"at":20955},"mouse0":{"ms":600,"k":5,"at":21003},"mouse1":{"ms":600,"k":5,"at":21078},"mouse2":{"ms":600,"k":5,"at":21153},"vane":{"ms":70,"k":5,"at":21228},"points":{"ms":900,"k":2,"at":21303},"trapbox":{"ms":1300,"k":2,"at":21327},"trapclaw":{"ms":1300,"k":2,"at":21345},"owl":{"ms":700,"k":6,"at":21369},"barrel":{"ms":150,"k":5,"at":21585},"cuckoo":{"ms":220,"k":4,"at":21660},"arms":{"ms":900,"k":3,"at":21804},"rods":{"ms":110,"k":7,"at":21858},"latch":{"ms":1500,"k":2,"at":21942},"well":{"ms":420,"k":7,"at":21972},"rings":{"ms":125,"k":16,"at":22308},"pendulum":{"ms":83,"k":24,"at":22548},"clockrim":{"ms":70,"k":8,"at":24060},"floor":{"ms":110,"k":16,"at":24228},"fling":{"ms":45,"k":24,"at":24900}}},"midnight":{"art":"AAAEAAQIBAQMBAgUCAwcDBAoEBw5LT1hCAwcGCRFUWWOrsbn5/f/+///BAQMCAwYDBQtHCQ9WVVVsqJ94+e+8//7BAQQCAwcDBQtKChFgmlt18a2BAgUCBAkFCBBYYaWBAQMBAgUCAwgDBQxIChBCBAgLSg9tp5l5/O+BAgUDBQtZUVdBAgUCBAkGChRlrrjCBRNECh1IEGeOWXCXYrbhq7vss771+v/////BAggEBxJKD1955Yt/75J/9+C//fO","low":"AAQIBAQQBAgYCBAgDBQoBAQMBAgUCBAkBAQQCAwcCAwcBAQQCAwcDBQoFBw9OUVl","runs":{"train":{"ms":112,"k":20,"at":25548},"works":{"ms":85,"k":16,"at":26088},"hand":{"ms":500,"k":12,"at":26472},"chain":{"ms":95,"k":4,"at":27156},"mouse0":{"ms":600,"k":5,"at":27204},"mouse1":{"ms":600,"k":5,"at":27279},"mouse2":{"ms":600,"k":5,"at":27354},"vane":{"ms":70,"k":5,"at":27429},"points":{"ms":900,"k":2,"at":27504},"trapbox":{"ms":1300,"k":2,"at":27528},"trapclaw":{"ms":1300,"k":2,"at":27546},"owl":{"ms":700,"k":6,"at":27570},"barrel":{"ms":150,"k":5,"at":27786},"cuckoo":{"ms":220,"k":4,"at":27861},"arms":{"ms":900,"k":3,"at":28005},"rods":{"ms":110,"k":7,"at":28059},"latch":{"ms":1500,"k":2,"at":28143},"well":{"ms":420,"k":7,"at":28173},"rings":{"ms":125,"k":16,"at":28509},"pendulum":{"ms":83,"k":24,"at":28749},"clockrim":{"ms":70,"k":8,"at":30261},"floor":{"ms":110,"k":16,"at":30429},"fling":{"ms":45,"k":24,"at":31101}}}},"strike":{"ms":55,"k":19,"at":31749},"rgb":"eNrtXS144koUrUBERERERERERMRERERERERERCAQCAQCgYhAIBAIDAKBQCAQCAQCgUAgEBUIRAWioqaioqKioqKiYsUK3plcOp1OQrcL+7634r3vfnn359w7Z+4MZALttl2xSu//hbaaJuYodclsCyEpKoVORXkpioohcSBExZBEQxru+yR5NE+Dh/I0eChP42ySFC2kQaFCGhQqpPG7JEVuEg0xlKdRDXUIlFbVlghQSPQTkis8xIvQf1IKD0lD5IeW6vOQVP/sofP1KZSvf97QYv3vNOFw36o5hhGFs25ASj3QoUxebklJBl0oh0mNQtOqBwVZ8HAMPKqiQ1wragT1il+f1lqdpH3T7vSTwbLWr/mDabV/VfRfLRh0o+H/if9GIi3K2SNS+tlUKf3sOVL62c2h9MLEn6/r21lcxWZu2RBukodMDoB52FUTR4dwRdRPOfPCYVxARjddLovl9Wa7T9uDw2wmmW8/DtDpSmYYxWLu31nqUE/aZdPwOj3dOtw3SIGnvTkgBA8U8iB0WDm+qUKmTZMUyC+d0Ek+ore1QNVUz+VKYGuHaigpCDUe51wBGCHuAUa3kkjXNd+NbSNydclsrQ5fm4dG8rXZfV1+bR6W3a9NNPC3zK9ndOjVMXfNKoeafnjskgLPcH9ACB4o5EGoe3sQRbNCuorCPSKG6ySHl6VvaZBuxbydRRDRQ07u4bBCT9nWXvazwFbblXA1alU9/fC2i0zNsa3nbWfRdSPf2g6D0tVVHHq2rl0P/cddR9Otx4mPPb8eBOuaD+n5Jl25kJ+HID9XLq64gUKBQOEY6DepejgcyC9i4CdTwhCAhDDkJIxYRKopYiQA/Nw8/Ng7htqrmqOGhfc0UUdI1BESdYREHSG8qEslVTecAboRuprhQIcTbXytJppuw88xjdDB+6eIARlg4IcZ1CeIElvk6hnsx7xHGCdsAkB1CIM6gKmqXu7esPm+rnfjEG8jJUW9fXiBQCEhHVfsee7hALznDKZrLi8vd1zfbLfbmx03n55ux/PNN5GKZUAplRS6Ng59XF/27UP2n64brqGu+njVGZblqLq16DAdSlROSYGfBOZ2FHD8YZ8iSk4oqtXBikCBn0TC718Po/sDOcNaCpPwUJCLK4UARgrhAeP1CY8KUCglX5/zIRjwqEDFC+uLfDh/AnM81YfC50ttIQLifJFuJrFTr04O93SNBx26wk9X1fdbFafqa2VPS1wtcrReMxLNcbfWTCwx2q173ETuqB01YpPMWqAj2qna3ETusOlCIROVEW0lBjeR269aFe9oojKiDRyY300orcjgJiqLUZhiLh/3CxP7TZL7ZTnvhPx4nJCy7LqFgIdVpdAvyds92+RYsl8i97P4VGUq8jXz19uuBLiZRvmsQmehPK6rXH/epUfnpv6d3Nt5/LxNC2r+p+kXzv3Czv+Rdf8ju+7sPf/1C0HM+vk0I+Xwtv0t5iTztkPKduQXT2FR/vmy/GWdRqT/eJoWhm4m4XfSMVBhaFi3pKb9hemXzP3Czl+47hfuOt9SH7ateqh7pvqwrq+GMe4sm1F8t6pDQfR+XfcsteLrT7t24mllXwtt5kRKt+HD6ZpqMzZwVJ62XXTyYdMYd5MAZTdNhOCv+BqcuLPAfNq2XENJY6ObJnfLKpR21X7ctjBQLdSf9/16ZMD5sEnriQNno+w83XTw+BzhYUwp+S59DqloqloODRDTNdWxdfg1hPGwqSlxaGtqyfdMJUOqqlIJWW4SmI4Fq+TZDOpYmoEcRXlHIsWKPPa5VjkwdbWEYOLrCNkmQ2qaBiSihqZ4rmmb7GiNcqrK/BmSjX7kmSFxpGUAhZXnPIGUeGYjGhmSLQnnGTjaJ56uiQcsIMGTkJynqSmfeLpm6JusPy4jw4677zwzLiXOMwqsSmRG/nF0kSdMFOc8gUFBDRPK8VQyqpwnQwbG1VWJeIr9BBIhzhNIJAJJPFFBFXhiuA+evoG2A6my8TG0IfKsZEjiGbpsyYDEcBAUEXnGTP/oJyHBE2WAFHmiotjPEiFdC8sHUXP9xE7r1aztJG7ExnLCbr6WaewX1Zt5dTdNgOEhzEBnfVGw1QEI8Piiq1mosZ9XslDJxhFV05Y9j707xcZmwoqg4GZaQ0gcKyt+HAshcaz1KOJjIcTHapXN5bhWOBZewmBYONay74nzEseiLD5W4ul8rGZiivPaziqn5nW3apyal9RDcV5yD0/Mizp/qoen5iWtl9zDE+uFbpxaL/Tw1HohS5yX3ENhXlIPxXmhh71AK12VSGJD6frqLNHJFENSVAqdivJSFBVD4kCIiiGJhjTc90nyaJ4GD+Vp8FCextkkKVpIg0KFNChUSON3SYrcJBpiKE+j4SgQKJ1AJkAh0U9IrvAQL0IipfCQNER+aKk+D0n1zx46X59C+frnDS3W/04T6HsES9FqplHW9aVrpKZxn+gj01i7ekNjV7Ok5qWlGwPD+D/x30ikRTl7REo/myqlnz1HSj+7OZRemPi66T61raajrMsahJvkIZMDYGJ764rGZdKsr3qtquM+dKqS+bafQ6crmZ5hirl/Z6m3dTvQFcgoUJ/bFkT0kJN7OKzQUzOVxwlu3UrqmvNq0LSUt22/rCuWpj0P421Nj0ztvmGCfGjqOEPfNYynYaIp6iE14Nw3jH3EZGyrdOVCfh6CHHo6rsiCAmHp7xjoT2XlcLckv4iBn0wJQwASwpCTMGIRqaaIkQDM/27+2A1drTQO1XnMdp2oIyTqCIk6QqKOEJYMR35ch4ExcHS+jmjjz9DCFX6OaTo69rCIARlcm1liZLm0wyHIJcxTJyaMq1sAUB3CQAFMLSkVJ4CJ3IfUPESWwj5wG0CyZxGFTLr+mPrcwwGjZrNXTrg8b4ZcX/bSzaDNzYfVYFCtfBMJzlCUK4WujUMf15dxzFb5bomor5X2dTzTqKbKWrGtMh0SmDYp8JNAv28aHH/YpwSAE1fV6mBFyE8i4enDfHLSlwuE518uUAhgpJAfMF6f8OKXC/n6nA/BgBe/XMjXF/lw/vzLBbE+FD5fEiIgzhfpbZ+dE+q2UrWUsql0Q0s0B5HT9jQx2gsNbiJ3FFttTyUzdRRE+4HGTeROYh0KmaiMaN9XuYncSag27KOJyoi2nQ8TSt9TuYnKYhSmmMvH/cKUjlWQl66Td7LXxaJByq6mFwNOJMr1pxVcsRy/ROKG9V7ZLSwiOzufCLyMEwnw2LLyWYXO4gn2Pmi8DMOjs+99J/epbb++p3yq+Z+mXzj3Czv/R9b9j+y6s/f81y8EMet12STl7br/W8xJrivHUien0HFe1+1f1mm7yuuiWRjCXe876dJac8FNXGraX5h+ydwv7PyF637hrguN0tMgark42Zaee/513e756k3Deuz6UEJDgRMh3D5wpsWtATeImDk9pPRDA07cRjueCueqonc85bkfjBMbx1Iovl6KDHbrgY5EmM+DCPiup7YC66nj9rIPOuAEjdRVnseV1FURfeqHDVeHs+npz6MEjycRTtWlkm/QarIf2qg6amDg5Kc4uuobqo6TFjuzKbGlE1LJkNBrjopr2dZcdrYrIQshR1cM9gmx8o4seYYWW+zGV7VZNUjFVhlSY0g1QyJqqgzpsg/1S/TDJfATEqOLPFENUa1Eh8kjT44UeWIuaqmkZt/lcJ6hKfNEFpAYnSEFnqAk8QQNjmTn23ee6jsZ4okrmhNbajaRTzxhZsWPPBNLZW1k9WWeMCNT4TwJSf2kmpwnssCK8wQyyk4ahEQ13k8lWzXOE0hDKb03nK2LJvAkJPGMTJVWU2MneRYSeSa2Vrjunq4AKfIERlp3QlZsBaOLPKlp2GmjSLtLbRzVFnUPR3FTVe/b7l3bvU1tYO5Si0JIZN9OXSktlwHwAsGzIYXu204WYkuJCW5r7I0Foeume9eyUfC66WXfJn2MBT8fCyFxrG3D4mMhxMfCi25RcwvHWld00Cgca1czxHmJY1EWH6tifcyr63+a1z51T83roRucmpfUQ3Fecg9PzIvae6qHp+YlrZfcwxPrhW6cWi/08NR6IUucl9xDYV5SD8V5oYdhLWFvOZlYrhOUo3KrRqYYkqJS6FSUl6KoGBIHQlQMSTSk4b5PkkfzNHgoT4OH8jTOJknRQhoUKqRBoUIav0tS5CbREEN5Gm7kQwpXnEKin5Bc4SFeJN8oMSQNkR9aqs9DUv2zh87Xp1C+/nlDi/W/0wT6nFa1XDupmGHitzt2uVabjOx60+90jLiKq2LYeTGSmlVt/p/4ryTSh+fnjkjpZ1M9pp87R0o/uzmUXpi4et0P5n1s40qnDuEmecjkAJjsZzqskEtzddvaPkXt6Xy5lszxjwN0upJpx1Ux9+8stX65MW0bEtWSwbwHET3k5B4OK/TYnju73ZiOE9UqrXHfDfzl273lOIbjzXezWr9pB3573MGzixOFumG1Ru3ZbqoY7nDWw4zSUavWqkPCOKIrF/LzEGSxGeKKNx8oECgcA73RrU0PB/KLGPjJlDAEICEMOQkjFpFqihgJAD83lz8eddOM6uUkrWJfiTpCoo6QqCMk6ghhyUqqqZpB0qhG5Vg1fSZWqBheu9tWDB9+jvHjCHtYxIAMMPDDtBtLRIktcjNYMFtNCWNEHQCozvF93vTZELjl9h5gIrc77fb6HWC6DwcI/4KOdFy393Pu4YB4c6jMbriMX5653trdt28euDl8eqrO999ElmwbCk6adGW/laDoy/0MqwNR8aZhWY1BCkW3A7Si1muq7D3Bcyo9UuAngdmedDj+sE8RJSdTrA5WBAr/IF3C0wf15KQvDgjPvzigEMBIITz7PP+9PuHFLw7y9TkfggEvfnGQry/y4fz5FwdifSh8vtQWIiDOlw1XTdzQdwLP9l3Lc5O0JprVXiuoRGI0bla4idxKp+EnIZluFCAa1RNuIhcHPC8KyERlROHkJnLjehkFyYSCKPDchI5TIjdRWYzCFHP5uF+YV4ouyXg1yDsh68cNKfV+WgiYrIeFfklW90tcsRy/ROLt91RlKvI18+XtXAL0Zt18VqGzUKabEdcXuykps+vRd3IHi/58N8n7/9v0C+d+Yef/yLr/kV139p4vrvZOCWeDj1JP10cmb/e/xZyk2m2Qkp00CgCj5WD1cvPLOniHWT9tCkO9afc76RioMJQ0K+8z3fy16ZfM/cLOX7juF+46HGin24kXB4ZtTTajdNTGnQUvB2RBMR0bTsO2ndDH2dX2PdwgLNdBFCm4i81vpriN+mUgHZzc0MnJ9bjaayJxej1GCApyoSMR5mw3wRW3qrhVH60GUHCngxM0cMOa385RFtVQhNW07aASz29meDyxA09RtezGlH0krBtO5BuOreoGrqbnqprOfr2A+QNF0y3fLRFS03FrU1QdNDBHFAElhKADXFINQqKs5bN7X4kd1301+9kTcC6xWgyp4H8+Gx26yX6F3KTiaCH8TsiQqq4feWZIsKWfYaEs4pkhBZ7ecUSGVHWmc57ZRz0fPDFHwwQSPBEVeWqG8Ymn59rsdu9juAz5wbOUJXKedui7ccD0bHSRJ5AoznlSQVY/xxNIbAnOE0gQo35KPIGEznna2V4Cknhim4k8s+HeeQYeUoBEP2gpRZ5YX6mfGZKW3hd5ks77ydcdToYUeKLVYj+vMiRbvoC9BPL9RJOjRhkPCHgJpJMuTN1yBst+f9HvsnucxkOYQrZXdS8JAUAHNMOkEG7HarZb8Pij6mZ9kJayd6cOnjtmPTSsM+siJI4FPx8LoU9jjdt8LIT4WHhNpZNO4Vh4VwGNwrFwVBbnJY5FWXwsLNbHvMqROK/evHdqXqP18NS85B4K88r1sHOqh6fmJa2X3ENhXrkedk/18NR6oYen1ov1UJhXroedUz0U54UeNis+9i5J4Fj1xOs1EzLFkBSVQqeivBRFxZA4UMB+d+gjJNGQhvs+SR7N0+ChPA0eytM4myRFC2lQqJAGhQpp/C5JkZtEQwzlaZRDBwKlUYkkAhQS/YTkCg/xIiRSCg9JQ+SHlurzkFT/7KHz9SmUr3/e0GL97zSBPqcNvXo3Haf1wXx83WtNt+vbUW+5mGw7zclicu05lbz00tmwu/g/8d9IPP7KwLkjUvrZVI+/cXDuHI//kNe5zaH0wsTnx6fNpFkJ7GEaQrhJHjI5AKaqGDiNcVnM1pvVrtXs7RYbyXx9+QGdrmRGYUXM/TtLPT8+eHhIse1W2dtMGhDRQ07u4bBCT+xY+91N4Jj1Sm08GJU95+XpJbDYF7/7zWLSiUM/XParIB8FiWXai355t1mYhrMbVeCc9avTWgJpBS5duZCfhyCPiwquePOBAoHCMdCXTe/H24H8IgZ+MiUMAUgIQ07CiEWkmiJGAsDPzdfnV8c02xWvVw+wr0QdIVFHSNQREnX2712ZoGdaptuuVtIoggKBk7WxXrcMB36OqUYR9rCIARlg4IdZrTQRJbYsN4PdzOeEiYIyAFSHMFAAMzSrlfZhInc1qt03arpq3u0fIFBISMf1aT/iHg6YT1ej4YzL08ML17FLrzd7bj7cPU3Gi28iQQ8KCNO1cQBJ83a7wOpAMHfXNGfdBIpj+7hO2jGukHJcJwV+EujLQZXjD/uUAHDiqlodrAj5SSQ8fVBPTvrigPD8iwMKAYwU8gPG6xNe/OIgX5/zIRjw4hcH+foiH86ff3Eg1ofC50tCBMT5Ir1ejsuBnfhW7Fmha7UaDdHstbv1JBCjaa3CTeR202Yt9sjEmy2iaSXkJnK7jaQa2mSiMqLNxOUmctsVHwXJhIIo8NyE3ogcbqKyGIUp5vJxvzClYxVkO+/knex94G5PyrQTFwK2i26hX5L7mw17GxlUf4lcT5qnKlMRSa5nbdG82y0lwGpcz2etRvXv0GZvJsse1/eb6btz8J3czSTdbyZFNf/L9AvnfmHn/8i6/5Fdd/ae/7raRMh6vL8l5fnp+beYk4xaxweTxaBSCMASPD08/LJOLXIe724LQ9/ZDEiX1vrjwbYeSE37C9MvmfuFnb9w3S/cdTgT79azaujgMLRdDCf9tJG480HzejFsxK5vwznwLLPs2zebeXYfsQPHghMprXoFTiTWgXTMYStGJ7fLUa/dYonLMUJQkAIddxaYN+sZjnaonDbSzbwHpVkNd+spaFRCe79dVyOnHjvb1aQaR3DWkvjmeoF7U+gHumb4rq8poG0aup0Enmdbhm65tgu/oZkIwYyCSNdM38O6mxDoSejhGgcgbqEIsjBxx7JNHab1jjR8Lww9nBiB9AwdpczId96RNkZkSMUwddN3A9uyqDj5Y58dGpFy5JkhA9dGfWCy0JFnHLifefqokwQudEJynr5rf+Lp4pyGWbvg+Y488jQN8xNP1wcNzBo8dbbKqGwRT101RZ54QilHAHt5nkAa2gfP0HeT0DUYE5knkKDKeTJkNsd3nh/9pJlynkAiEY9CxNOxHd5PQgo8XbRdZX2zs6V0RZ6YKecZZCvIkJgyW3pX5Bkx/aOfhARP7EwMJ/JEq8V+sl2X8cSWiP1PPKmfUNrVYDlKa7E7GeLma9qWt572VtPectxC7mLUpJCeEQOgGrkA+I5jGVYWGq6mXdrGNp5CcGLvlgFDaDZiRVBwNuojJI7Fir+PhZA41rTf4GMhxMdqJN540C8cCy9hMCwcCwBxXuJYlMXHivyPedU/z2sx7p6a12YxOjUvqYfivKQenpoXdf5UD0/NS1ovqYen1gvdOLVeAJxaL2SJ85J6KM5L6qE4L/Qwqo+v2K8fMbHcMkzuEUNSVAqdinKFolJIjObB4hDnkeTRPA0xJNHgoTyNs0nmB8qH8jQoVEjjd0kW8vwlSdFTSOBU5S/WWir1xVJ+sZ2+WMQ84PtDFzLJT/Psob8ZEqpp7J/QM2In7Fl+uza4d8vjweo1Snf14YNTnuOqan5e3MoyaO7+T/w3EmlRzh6R0s+mSulnz5HSz27OcUMWJb7+eBoN2qrmuF4M4SZ5yOQAmFdXJfbbcu8ynG5W23vbq+4XG8l8Oxyg05VMVXfE3L+z1OuPR0U1IDj+j/otiOghJ/dw2AmP9XC/U3AsN4Nms6No9tvPV5iQ+5t5GJbhSet19i9zaoxDvVa7u5mXStq424SzVq15bgxRdZeuXMjPQ5DdsoXr1ZUCBQKFY6BHfvTzcCC/iIGfTAlDABLCkJMwYhGppoiRAPBz8+3wM/sJjcByQuwrUUdI1BESdYREHaFs9dk/IGTaoZr9BsFxKUtaNajChJ9j0C7sYRGT+TX4YeLpJ9vhjG2WyzC7+eyI0RwAqA5h4GSwkmr5WC8FuZ1WsxnXcQu4e/4J4XcE0nF9fJxxDwek0329PeHy8uMH11fb2+v9PTef317T3vybSNCDAmJ0bRz6uN7fLrA6P9kfqmBNKCeVTDFwDcKE6Xij0D1SmJ+kpKXNOscf9ikBmBN4q8NWJPOTSHj6oJ6c9MUB4fkXBxRi4GxR6IsDXp/w4hcH+fqcD8GAF784yNcX+XD+/IsDsT4UPt9jfzIC4nyRjud4vJwzsfDCt5xYNP2wis0pRrEtuZl94FHGJiQTOw1RbG9uss9vnAjvVGQiEVFW8N1ErmEFTMlMphge8B8mdN3jJiqLUTaQkMvH/cKkl4Aoy2k374Q8v94c3wGiciFgPe8V+iV5fNzgiuX4JRJvv6cqUxFJFpNPzB/ulxKg30nzWYXOQrleDrh+dzM9vmGuh9/JHQ/ad7tJ3v/fpl849ws7/0fW/Y/surP3fKGsZkdKOBt8lHq7JeX15+tvMSfxg4SUtFE8hfmk+/Lj4Zd18A7z/LovDPXaze+kzyfFvbLs8L1p+782/ZK5X9j5C9f9wl1XUo39dpodkIzNclirNXBnaTYbq/kguwEZm8UAIdwX7m5mdB/B+Xa9GCDFtCMcdLNzF5Cm5ydwbtcjP6wgEQr7WXechzUbOq4w73ZTwuMWuZj2oOBOd7ubAo8b1sPdKjsAe9v1OKtpgAPO8exHxWsjHKXcKBUfz3XLv2InyMAJ6tKTvoSkq6bbUAw7uGI/oG9TlCOheEk7/4GDqlsSEsOBG68PP08ReYocOE+pOGGkjx2Im+1XP/EMmxTlZaWPOASezaA6QFRsi8SHeNJHHGF1kOcpdS+o9POfqHBuoMp1jizkCZ3zBJLmSMNphivypCziCWT+wxzOU/yYSOo5TZBzE3V0iQ+n6U7+IyOxn8d1DxtR7QP2aawrBSe0bjvFBm6mbXqOmI66o0G318Vtq9ThIfZvJqn0tjMZdfECoScUhMbDThYq0Tk2jisEa7db/V4Lzk6nTY8nfKw+K34cC1dxrDqePd/HQoiPheNoo5kWjoWXMGgUjpUkFXFe4liUxcfCK12YlyfOq99rn5rXaj48NS+ph+K8pB6emhe191QPT81LWi+ph6fWC904tV7o4an1QpY4L6mH4rykHorzQg8PPx/FP1X2/LgTzdvd4vA85+ZmMXy+HXFzPkpvN10875A5bJc308bzpk5mu+rN+uX9vPI6D+lvog3SYD2M7kc+ma2KPe342563azv0F9P6dWfRctZNm8xmYo7r9qxu8b+n1i2bo4rJzUaod5NPf6ktDT/9pbaqr//WX2qTzH8AjOp0FQ=="},"flippers":[[{"x":97,"y":583,"w":63,"h":40,"px":"eNrtlcGOgzAMROUTEnFUAQViOFRol0qJ///7qBMKzRFnL3vo3Md5GTvOtn31VwE4EUChmziJivwj82xFM7ODkrPR9n1/7+3EfNMWcHJ2dHcdWmQOHpR2cXfL0rZmv4EugsPeNA9EfQQrG7x3bdv8GEx+XQEIwZju2fxGN6YK4g+XMxxCIBOFp9/ixOSvnr86F+q8AKpuAOClQJUjxAjoegQwCALVGQDaeVJMAQzevVM4CeIY3a7Pr1/3O2QEzOv1KRAEIahzAumBZowSAmUZGCbVQ5AYd4SiDPdOSoHqgzCRJoIDgT8Ek3aZ7Ah0EjCRchdIjEHG+e2PL2lRrrLUyaOACWFQL8NREKrDPxZs8tRJk+y+6CuAMUgK5NZhK1N6k2OpOyGU/mNf/Se9APiM64o="},{"x":97,"y":583,"w":67,"h":32,"px":"eNrtldFugzAMReWnSMRoAkpIyMOERibF+f/v6+wCLWunLoD2MvWK56NzY9mcz6/8RQAsB+AAwaVL3G5Kl5IvOb5njO1glwOWbdueWqZ4oWyWsewghKZBcUG/vZJNTGiGoa51OUcquQ2VFkRVvSNnRcl+mJA0npq6rj40Tpkp+ZWASOv6sxqLBXEDYWYlQ+T0KisIXiu9PadA4NhRFY8UvE3p+awBYozCCaNSP9jIl/MwACbGTnysW4S+20yVIvy2cLOQtaTcPQax75NLA+RsLoiQrK+amq0oPpHJPwHcTDg8MSWUBUQBtp0SaSY+zHEXnYLinm0WUCBiIeVsMAeOmxGhaA4fydeP4p/nC2+gdKU="},{"x":97,"y":583,"w":69,"h":23,"px":"eNrt1NEKgyAUgGG8knU0ULMsr2I16Pj+z9fMkSs3IYJdDPoO4U38iEbzfPktQsyCBGcbrdswp4KNc5YHNjgT9PtgXGtdab6VBtvQazI94/exNJRiPCP0undwJJ8R31B9LyWwFX/Numww21nbIslEhCjYQR02SWR0wColpbiDx8IThkGcPaA4pQeLCCAfYijgEEqpv7D0UGrEFooIhpsfGsck0N9R+eWSx7xpr85/M4TEt0qyd/0T/toTI9ZJFg=="},{"x":97,"y":575,"w":68,"h":30,"px":"eNrt0l0PgiAUgOFx1eDgmpgKdtFc0gb8/99XB9Ayx/yqS9/7h3NAn8+jo79FMOk7k93WxRqnJNlp3RXLMN7YaoWtx3OR8izEY8yaBasmYyMePACwLnWXsHPKfmYP/mSl1ImrEJWw3x68V+hlbarEFjX6bFb7+Thee5/8JLgFz8qyvJQBJ72e8T6JW/gjimKK4/v1fvZTSodHFG0rxG2sgdHgzZIfn5Hn7M1ZR3XwZN0fqR3wSyFEfmfR026TD29qLYB45B3DKN3sQ5W1Cn7wcRPdt9P3/7oxv/ijv/YCHoURcw=="},{"x":97,"y":567,"w":64,"h":38,"px":"eNrt1cGOgyAQgOFwabPMkEasCPbUrGwCvP/zuYBobU8DPbZz//x1iLos3/msYYy9gS8mBOParsBGHUK4TcGrlnLGNyEQvWdNZUwYEbxlVQt7lJPms1Y1OG5sinjTXo+KNeKoLV3veNearPPGVnzQjqYf6y4aAAy1fcRY0jBbWvupvKWTprTLugsWBRPbh7M6psntV5w5/yE+9xgfWrymkybu3AQUwzBcB3zSxPNedKwn3vewak5vrz7y/n6Xctq1U/SXdPNdx6vbaWwAvPZSdr/n6nben/cA8q+bz/xU286jvDfxxpN2quXryuw6o2KtvwUX551/w3ca5h85B4zy"}],[{"x":160,"y":583,"w":63,"h":40,"px":"eNrtlc2qwyAQRpmVNJqWJE2iyeISGuGOvv/zeSfmr6Ubx8WFQr/94Xwziobwzb8EQFMAMmnjY0wOD9r7saSM3iAb7r0fyrJdIp0GJmz8oCJ9bxo5OOQOHXu3zXSr6x+pMWPosv1tpqmqhLTIh5VS96auq4eYU/F96JVWkuhZCNunre6AI0spKNrajt17owXBSe4DfjJfCMaUSwvvvcWFxB1whj7N8yJOg997L2KEkAUv68IrsE46R3xubKOL9InP3rt5Tj2nl6FXOra+AvNB2MyGJQ7hRkOPOyyIRc6LQmq1t2ata432m5pa98h+Sq2RxBZOp17r10zOGUEwZn4CndU6S3z8QJAPf/NZ+QOj4Omz"},{"x":156,"y":583,"w":67,"h":32,"px":"eNrtlMFuhCAQhjMn4kJjlF0Z5NCYQtLB93++LQimauuubA+9+N2/+X9w8H4/+VcAMADwB1+PE/qlGaAwuL15C5hR0wv1g2+if4twj1Be34iYHydcpeS9p4L6eq6fRsihbtt3jlR8/Akhbp9yGJqGcUeF9ZMfucq2bT6YfTZiri9WthA8ECZYxpx6dJ1Qr+p/y5HLBDrXPft6YpW+8FlVBX+3w3x8s6me7cpWLkJEvy/48vY3foi2Mdopom73eUCd47fpqXeOfriQahzF5ujMWpej4cDLBK8X/oVpzMnd4WcNTvPJ1swjHur9g8H7PtmqXM50hK6k985WnL/1k8QXnl103g=="},{"x":154,"y":583,"w":69,"h":23,"px":"eNrt0ssOgyAQBdCwIi3URHwNsGhInYX4/99nER9R0ETdtAvPJOqCeyGGrrv9A+JBj5CLQWgXJLkW1N7L01KavWTlg3I7OCl6zEJ0FrLYUm0E1x15njFlm7BDuj2V5qvVfJjpNXKHMEaIN4OwBFrNjyoyY9KUMgxLUKpwLRtn/mADnmdCpB9aRyXEWqUoO8Z11JRiFf3YEiFWUzePfvzjuQCI5d7dKJs13FWRk/d1lszt56797We+z4BJAA=="},{"x":155,"y":575,"w":68,"h":30,"px":"eNrt1EtuwyAQgGGxKQqDVRnHNo+VVaYScP/zpWBDGkckcVx15/8AnwbEcLkcHW2JjDJFYrsJFbQOS3stFwznDedGGxN2Wqg0LzUxboy5nWvcYBGlgK9qlqJVBlOvrMF7ryhAzalYdYkMDqX0NjkrKh6sYvkH45DFkV4xAKifrVBBTY8vJjuWzs4dNEt935+58fL5JUdnfnLZWR8tEV0H2rvXr25wDlF6qoqTqb77nITQIN2210uSg5JSuBaNaWpbytBt34Ls2OKcOyHaL3Z6w7hx8GQTIr5bSymO7y/nr8OAsQ/EYed2Zyc2kr98NNFxjpDjy/3HfgAh7xEK"},{"x":159,"y":567,"w":64,"h":38,"px":"eNrt1cFugzAMBmD5MrQkCEEKsZMT2lKJ+P2fr2sCW4FTnd6m/vd8+nHA3G7v/JMAwCunHTOnpZro2AdPzFhHAFNrjNGeiGMFAYnMmhCuNS3mRHoT2uCZGGXjhCk+BGN8nqaMOAnm3kJInIQ2PwgTSgVlTgR2IBKSOpQILCKKwPrvNloxUYRG70u0phAOnhbwcBmZ2KYJog56B8iIItBZKESC559i3+G3BdMsmOShwziOFxMSCu5i7bAS+bi12qdF8kYh0iaMtpuHwWtcRF+WQ1w7jHae+75RcZGtlyzkDhc7DP2X+hSef3Sw1/67aaKrWHGTi7mDUh8xTlVL9i6UuNo1D7Dc89KP5p19fgAGT4zx"}],[{"x":9,"y":195,"w":66,"h":38,"px":"eNrt1cGOgyAQBuBw0ImMJBUYW9eDaWw3LUZ8/6ezI3a73T0J3cMe+kePfBmGCczzO38cIYAjRDqAquQozBKNTJUTAzilGgJLJKKLNTLRADUxYLQxepqSDChLotOx7rUGKeWESoGIFJDsqa77qirkkqWQKAOUtNboqqp2tu18IOIMgQhG66rfAVprMaGODKUv8jz33gOXY9s7wk3tNyICJPhx9CHSMNKtBm4+GCGygpF8RaBbNrN2BCPqCAiMaylPhWDEgDDC2+FS/M+OsLG9qXdk/NURjDtckS/b+e5ImJHIIWOE53tF5NeMlNQexByNjPeOoJfUDsNwuCYgoRDwREOIizKekO7SumZo+Buaa+wVGhAi55oln/wf4+/hvKMPF8LrnTsnXeb7g3tkn/oiPJD6hWdlQc7pwIq88C69879zA/B8zU0="},{"x":9,"y":195,"w":70,"h":29,"px":"eNrt1G1rgzAQwHGOLb2aM6wmXqvbCxk66AMm3//TtRdjWxhbsRYGg/4R9E1/XEKT4/HZHwSAEsBjCJlcMgZRzaaUyYMgFChKNE8CyomZt6WjIEXJ3L88NEEQZ52zOqRmDIV5ztx9rltrUUujFJI0dSiUBZXdet0WhS1LItL6gk3fczS6LJ0timIlH6mGmpHSsjyasDwgQmdt0a4WXpLfni1qxrmEEom77oakSPusVarvex+fb1YzrjEQfxwOdfX2CyX/3Gwh9ZcWAyWb7S5zac18SNXV7ucTsFTLZZZlkZPXIJ3nQt1Ey3ve1iIkaHfjNAG8KAmHssT5Ybc8+obf9/W5PUw4nFdOa4yEDBWVmBAS3HPWAV4jF3eXeX+tgllXh9TtNpsqIV8PXiKxzYM30bP/2QnT8vce"},{"x":9,"y":193,"w":70,"h":24,"px":"eNrtk1FvgyAYRUMWQECTguCme2iMbhEM+P9/Xfvh3EYn7ZYle1rPl/jEPV4ET6c7/wyE6A6MbpCViKpMqfKYqZs3nuxOgqtygaxYvkGY53fL3Pa7JqUwxky6/vRwmPXBE4Tp2hnmdW6dc192RasFJDWg1rUJOiVES8RFyc4Sq4x9MyildB6QH3ngU+c+sBmLHpt+kHJM+ocEHwLxnpvuqgR2xLWulZTyEDzxBDIwKYQFxmj8Lu7F2kfbZI4aHQWtlZLDAV9kGQG2uxN5uHZRtpMWPLABbw5o49kKLgpcoNvZtA2l8GL8li0iP89e/AG/z975U84vxpnW"},{"x":9,"y":184,"w":69,"h":33,"px":"eNrtlMtugzAQAGVF9mKvkcpjSUgqRag9pESY//86ujxDq5Q40GPmPqP1Ytw0L17cQQix1T8c8mv5Jdb6+9bvyYsVvgQI6TIW8rwsxdN+GFqLKR2HBDd8IzO/ZgxyhPW2UPos5bdvajwZR1SOPGgIAXOfCxxImbM707Er7DOx9PkAcO5PgdQY5yqgE8/wd2HwrbX1jVugYpwGgoUZGoE/fWMQu0BiwLUJrUHJ3eIiZGhrO1VmgapDa62CR1ddoEUiurA2n6AvKJ8CA2HNjYSJxwnUVJDS73cDa4nirIjiCIYdDMcIdt63G/g06WeRfUSRWlfoIiZNkoh56wPy2UK3WIQkjrkhOcB7CN5XPBcSTaWVlG3B61PcnwWM3lbor33AbHw7X/wv3yXi73s="},{"x":9,"y":176,"w":64,"h":41,"px":"eNrtlctugzAQRTVCxviBVB4moXQTJZESkPH/fx0ZY3Cz9NBlc/cn94wZx8vyyb8KYI7Dp/OEeR6le09P/Xg5Qp8DPfX9eKJPffveYQyRh6sqzfCL30knCFyV2mkzBHgcn0CiS62dk1KZgFPKgWG1QloNszT+B+4dkGmn2rbls3wMFHUUx7F9N9Jynq0YOKSfOA/VK93M1uY8z4AqHmiOtBDp9CYe5va0FYJB6qJt4nu3Vxd5RhR/67Y5S1QPi+be5/bqBSSLB3rrzn136uAQxaWM3VakfjPmb4heF33Yu7G8SD11pZUx5tE2TaRZMr0svHSIN5g60unrhrzWxtTdpaqrlUb1jHLJOeq3t0t3rSpGGjzyEkevMF9Bnfr3qBRv6hrxAtfth/5AMCXxYzNGV4+7K4VleFOOPk4ABeYPb9snR/ICPRpI4A=="}],[{"x":246,"y":361,"w":65,"h":42,"px":"eNrtlltvgzAMhWVNAZYAubFptEJq0otQ8/9/H7MD67Q3nEl7Wf3++fgcg2FZnvX3BTUW/AJ/o5ptYQuz4sPgvS7mj4eD984VzADEzymNabw5awOb98gPQxqv1zRae+Z5AEove08JG6SziZwJwJmJ1D2av6GDdDdRn3irM1PGMbzLeP+IOrzvDnHKi/PgKHr0jtNrHcLeAWDK0Q3egc084iGEHvbzGN2RptfaWpPV+934AhfwlB15tyGQeg/ASW/GDn4zH0GHE4f2efExuod3jvi0PTfOgSGc+P3yIISZh23xZ0A6m98vr7pOxId3DVH3HFx0WApcjh6H1wCcV5fku7ZtJWzRnVgvPsm3VEo1gaILvLtB8plWSsomFMqrla8r6Nny6/BIy7quGubVEz9w8cI9mvBtXr6KgrMPX3iB+NpAZrxIfOtQSVlB+Vcv3+7nv8N/rU8qqLch"},{"x":241,"y":361,"w":70,"h":34,"px":"eNrtlMtugzAQRXWlWjS8bDCpaqJKeIAqKv//femMHdKsEpNsushhPUf3jsacTi/+G8gYPOf4yvbMsWvwTI59lFhr9YOKmGN/6Pve2nZzGiAzQXE8dt3i+Ptum8ZvUhiZbyGGjqu4ZZ7d0jSj3lLDxk3AyjK4yeLmeXGjIZ9epY01uo6IDYIUco5ID0kCrmInsOAQMoANjTD9TJ+k/QfuGsIuJAPaoGBg2DCOxhjO4b0f7h1FoabzKi1RqMEC8meDKHx9MwlUUVVVhrhKuYpYg0NAS4g6gNt3wYqqLEsu0sYQoFCDiAYeRsJ5F8EgKFp3qb0YpMaQoFDZqiiYHKGGLAI61EiKUa4UQZJDSw3tIaQ+1T+BKBhVE6V0uLZcFMGQ829ohxobHy3yK8NOKQU88hNCFCj19tj85VLen5p/8SKRX7P2V18="},{"x":239,"y":361,"w":72,"h":24,"px":"eNrtlH1rgzAQh/nBRKbWvHY0doMmsUOa7//5ujtjhNm9sP01WJ+ES0Seu1wQr9c7fxigJvA7dUVqs2esws/LzybykrNYa4z4tnisMdZ5yJf9NNGcLEa7cByGwRj92YkoQUWd7xgUZ1x3UCaTHI1XrZT/+O5a8rtd13HA0WZJYbFNiPOijUvns0tKxZvGqrbbsBaP0AsxLptEeVKKMmzPg5KmpcGhbVEkxXkUNaGlVBluy7kQxGmbp2P1HSiSQtkEROqFObjLIQj/tL1nNIvdtA1PAiHGLIGDJAQ4ykCTzuK9P91e82OzoRJZEgIiZDxY9mLG+x5ffbHPVeahp3pAftPPYH4sz7j/IP47b8Ubz4A="},{"x":240,"y":354,"w":71,"h":29,"px":"eNrtlMtugzAQRXWlJqRA8ZOqThQJP5Ai+f+/Lx2DA100TQhSVxyvvDm61xrP9bqxsQYUE8i8YqnqiY+R4hz4UtWurqvqh4pA0FqrgJkn0iTLwKyRSp10UkHry6Vt23B+ZEJZldUMSUuojIDOhEIFihcKSedXJQ77oiQm0zuTCdJ4kX166EnJUrRWizvZJlWyHbgQg0jCy+yhnvp0i0Z3drcc3kZVCSdGJGTGTz3V8aiUlOKvtwJ2+7IA9wRpHAYZwVmuGQ2dKIWwj54cYAlyMetzLsZzTRP73kQhPHt6LsnHc7BbTxlN30fjubNLJryxznHOHXzuSY2iMdyxbuFfaay1DViypWjBhC/H7Cde/MDAmIySkLhbsws6ywZJg7VbpSGwbdd/5BvA3hxK"},{"x":243,"y":345,"w":68,"h":38,"px":"eNrtlcFuwyAMhuVDmqlEAQOqxk7FpDmM93++zkBS7TTJcFz/ez75+wPm+XznXwSGAdO8zBMMcaalRjGnewzF36vGmee+cWBmhDopS58WXFXLcnKUnAKXF6VlIm8HKKqOYZ1zOEJRE7kaFCu9KFewtkE8ESKJSEwpmA9ja5yzLOW9d5uUcgHEvVGoSTHGyCjA83MYgb+kDIko2qRGAWMPSJGyGwiaAYhkSpl1msKpUqzkt01gBdE0KdukzmI4KJmmKTEF0ilVOM5pQTPUKAbOn/3F4XYkR5h7SSlhGahC9pBD3i1iFB3eVSeKeEiF/HiEjJi09A5A1EczmRk5J0OxZ081SlEJgUjf+zYmN4O4he9P0vHWuXhhNSaxho4x3rv3P1+CSliHXhFYOcPv2Tt/5Qe3BCL4"}]],"plunger":{"ball_dy":[0,2,4,6,8,10,12,0],"poses":[{"x":292,"y":602,"w":24,"h":32,"px":"eNpdUgGOwyAMaxICgZ1U6XYPWPf/R6ztx84JsLvVqBI4rnHSMpsQLUR0vvbjpL6vyqKJAk6ffUtZRXJayNd+HOeL+l6D7xrIX/uHvns6vQ//0K8/V6xq4J93bD+ezQx5nlf5fUspfO6f+N5Ai27rdgE5n2Wh6wq9RCM5K1wjJZFNPfjqQNX1lma/CyeLWvYT8qdsUNSMFhevxrQwh1QNgtJuQGsov+ejzA/T2lqvPfgBTtjc1QcilnMtJa4XYRZJCdJWEAYeKfkUGAuo/QKvxpkHTySqpTk6Lx0FHXku8S8yeWYuwyV7wmkCPnL2Frr7uATDcxPP+Y9mdvHIGeeZKVy+Iue0j2IkqX85pxlyauQ0nXTwPczN5zk66q8hZxlBp5zewCczG3/rLyWRJiM="},{"x":292,"y":602,"w":24,"h":32,"px":"eNpdUlmuhDAMI0nTjQ+k1zkAzP0PMcDFnpMWZoQrpMYxzgLMWYgmIjo/+3FSvxdl0UAOo89+pagCfnLVfhznh/q9gI/ZJRPkn3366o230Oj99hcpXY+6qPCrh7+d3k+/K/qJy+uJRTP07/ZqCL5P23JAn++nvG2gRZdXa+33+ev8tmwPkPFRJnoe12NvaCxGRbV1MpqsrusD+GKIagnnfZ+WyxnZaJH3r+vKKaWi6pa8YtYsnKGJJdU6A7UmC7EeZpEAK4G8GgIAGgdIroOLZI/55mdHtS9rvHSYTXSbKjfPjH4uG/2aGN99UEW7+yhydYPUD80Mdxvb0h5fPY12ko007D2ZtVwDjxb7O+p/I1xiuWjnuxhbDjQm6q9pHIub6yWnGwFfII+/7x8edS0T"},{"x":292,"y":602,"w":24,"h":32,"px":"eNpdUVuSgzAMw3bsOOGDme0eYOn9D1HgYusHoS1imHFkRZYBUQlgAoDjte0HZN0YiQsEnD6yBGEyfgrVtu/HC7JuxouGZDL5a5veeuf96PR2+RO11Ntcm/ClT8/MM/xx6KfI86FvJT0zT9bsPsvvHQur8c+HlV/vqsX2et7lj9Vo93l84yd4Xpf1BijWEJrg/oSerGAWETVZLqAFbd8/AFLrNIOI0fZPCAsb1BRIqsoBRUJytNp7r419UQeeDdN5x5v4yfvY+C7Myec1qn12VJE0Oi/hMJrn/jYx3oRhRDEYcQw/febuPheN6EJpESjOI1Pt7qS++LCPZuvDqOG1mSGzi0Wqgw7ejVsYwblRXpMrUB1yGMCijjz8A2ouM9A="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptUluSgzAMw3Ech/DBzKYXoPc/RCkXW9nmte2KCdiKkDyBlCoTDUS0vdb3RlGPklgyOYzeoqQiDH5w1fp+by+KegRfqksGyF/rcOmNt9bo9fRnHkOPXCT80YdnzHP4p0M/+Dz/+Mc83/5f82B+u2KeqMX4+fGJWSr4Z390NNfqS804h+envC+gWeZH7/2+foJf5uUDlBnnvM95Q4I+Zam1ipRSUGQmdDUnTskWc67FIemOIiL2QXPmnYETyqLaDKquBwegECLGK6Kq3h98a9M06Qh7sv7UY6DR91pzgoNntVHww4id5EmnpC42ebnZc+TiFW162PtmeHtumOxmyNU2Hblhbg/PrXtubPhddc9VOeTX4VZHdL99Tzqh"},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkQuOwyAMRBkbKCQrRdr0AE33/nfI52Jr43wK6SREzvAYLCBKDDgA27ysG6zOgTh4FKm9WYkYWHxXqGVdtxlWZ/FjKogTfF7cxauvv2ovZz5zNl72lR0q3jKtnyOfDt6Vfr7kWz/3/Hs/lmn9nP37I7/px2d/P58gfhyerYaQJP89SlmNKXk5t3eLj5P3cs7Dc6z1O0kMeRqmRi8mJhUI9u7lIeT8yKoYQ8Q15fD5qM8lCN0uWfYoLLPO1Pzl40fUi3RNxQPXMFc3KLyq67seJ85NPpPZXPN7inzq/D2cv/Nc+M9n7wXl4v6CKqVg1/0PEyZA8A=="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkQuOhCAQROkuUNBNTBYPMM7e/w5+LrbdtDgOM0VIoHwWJTJHEDkiOtZtP8jWKTCCpyK1D1tSFyC+K9S278dKtk7id7EgTvB1cy9efd2qvV35QDJezpUT3njLtD41nyvvSp8v+dbnM/+zj2Van6u/r/lNH1/z3+/n4qnp4zu5H3e7Hx1Bz53mVlOI4j/znGXzmnmJHuyfLZ4XMJinOed8n78LsegxLY2kEfQJteLiy6JPpk5UvoEBprN1HQrCgoZTqU99ORTlQcNfPv2IRpG+Q2aLj4aH4UDhVcM4jISTBtx57zbNVv8bj8Lfx9lFFcJfUMUY7Pf9A8e/R+0="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkQuOwyAMRLENFJKVIm17gK16/zvkc7H6A3SBDkpERs/DiCAmAnAAcO3HeYHtc0AKHlRiX7aFGIh9p9RxntcOts/sx6SIY3w/3IcXXz7FPlo+UTaez+UTOt4yrU/Nx8o77fMl3/rM+XMfy7Q+rb+v+UMfX/P7+2k8DH18zR/up+VPffx8PyERpu0xaktEiNudt93zBGRNPPsg/OPe69f8v+05iE9GJIQvYl78nG9ZFGOIYiOR8K5bmkI6sRTx2E1Lqo09X3wegR/WypIZINIUfrlyL/aY3XjRsi5r4Un5/6t0EYXwCqKUgv2ONxTpTts="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkFt2hSAMRSUvAvfDD+8ApPMfRFsn1oSX1DYulmFzPB4CwLiFLYRwfX59X/b2nhmQMdRyfLU2CCPy/n7Usasa//jDi3PZj/fhu7mOguT641nGAaXspfxaJRDWPFuPN1ZQ8xHPzyLMhKe1fhvDLb/x5CVMU0+mACKWFGNMyfWsSKIuqMNQVRHXD77FnHMU1tBmZXOg5PqYX7Vy5j4f05sCmVPO9cCjpqFvw2bmmMY8hQFOs39FEQ95wmkMQT357V/vIYgAiESo05+sDNszLt386x467/4eoXFsteTHycG+uv1vE+NtjNW/ufefLPkXDLD6+35mWvy7fT1c/HtEeOYfGP7LP29W/f0PecjDXUSq1NofnT8bkA=="}]},"ball":{"frames":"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","blur":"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","poles":[[0.04521,0.11628,0.99219],[-0.19302,-0.09523,0.97656],[0.26573,-0.07736,0.96094],[-0.16934,0.27876,0.94531],[-0.07164,-0.36132,0.92969],[0.32689,0.24006,0.91406],[-0.43653,0.04742,0.89844],[0.31007,-0.35284,0.88281],[0.01029,0.49788,0.86719],[-0.36204,-0.37917,0.85156],[0.5476,0.03667,0.83594],[-0.44659,0.35728,0.82031],[0.09131,-0.58664,0.80469],[0.34036,0.51141,0.78906],[-0.61541,-0.15187,0.77344],[0.5727,-0.31263,0.75781],[-0.21684,0.63414,0.74219],[-0.27524,-0.62957,0.72656],[0.64299,0.28485,0.71094],[-0.68117,0.22922,0.69531],[0.35459,-0.6421,0.67969],[0.1756,0.72676,0.66406],[-0.63168,-0.42487,0.64844],[0.76566,-0.11535,0.63281],[-0.49452,0.61199,0.61719],[-0.04949,-0.79729,0.60156],[0.58336,0.56247,0.58594],[-0.82116,-0.02098,0.57031],[0.62769,-0.54619,0.55469],[-0.09504,0.83689,0.53906],[-0.50099,-0.68922,0.52344],[0.84419,0.17167,0.50781],[-0.74617,0.4483,0.49219],[0.24984,-0.84289,0.47656],[0.38878,0.79774,0.46094],[-0.83293,-0.32853,0.44531],[0.84319,-0.32311,0.42969],[-0.40674,0.81432,0.41406],[-0.25206,-0.88188,0.39844],[0.78721,0.48348,0.38281],[-0.91326,0.17645,0.36719],[0.5578,-0.75184,0.35156],[0.09715,0.93686,0.33594],[-0.70853,-0.62879,0.32031],[0.95233,-0.01504,0.30469],[-0.69559,0.65772,0.28906],[0.06896,-0.95941,0.27344],[0.5999,0.7574,0.25781],[-0.95795,-0.15389,0.24219],[0.81346,-0.53568,0.22656],[-0.23883,0.94787,0.21094],[-0.46571,-0.86311,0.19531],[0.92924,0.32283,0.17969],[-0.90577,0.39073,0.16406],[0.40496,-0.90221,0.14844],[0.31152,0.94091,0.13281],[-0.867,-0.48433,0.11719],[0.96813,-0.22892,0.10156],[-0.56006,0.82398,0.08594],[-0.14379,-0.98711,0.07031],[0.77357,0.63135,0.05469],[-0.99761,0.05704,0.03906],[0.69741,-0.71628,0.02344],[-0.03042,0.99951,0.00781],[-0.65273,-0.75755,-0.00781],[0.99278,0.11765,-0.02344],[-0.81112,0.58357,-0.03906],[0.20375,-0.97749,-0.05469],[0.50955,0.85756,-0.07031],[-0.95383,-0.28779,-0.08594],[0.8964,-0.43146,-0.10156],[-0.36889,0.92206,-0.11719],[-0.35013,-0.92724,-0.13281],[0.88254,0.4462,-0.14844],[-0.94978,0.26646,-0.16406],[0.51891,-0.83573,-0.17969],[0.18135,0.96383,-0.19531],[-0.78219,-0.58625,-0.21094],[0.96928,-0.09573,-0.22656],[-0.64754,0.72252,-0.24219],[-0.01054,-0.96614,-0.25781],[0.65745,0.70214,-0.27344],[-0.9545,-0.07329,-0.28906],[0.7495,-0.58772,-0.30469],[-0.15482,0.93458,-0.32031],[-0.51417,-0.78916,-0.33594],[0.90667,0.23316,-0.35156],[-0.82073,0.43769,-0.36719],[0.30742,-0.87117,-0.38281],[0.35919,0.84394,-0.39844],[-0.8286,-0.37679,-0.41406],[0.85859,-0.27963,-0.42969],[-0.44047,0.77954,-0.44531],[-0.19999,-0.8646,-0.46094],[0.72466,0.49774,-0.47656],[-0.862,0.12128,-0.49219],[0.54795,-0.66474,-0.50781],[0.04449,0.8509,-0.52344],[-0.60059,-0.59051,-0.53906],[0.83154,0.02937,-0.55469],[-0.6249,0.53314,-0.57031],[0.09929,-0.80425,-0.58594],[0.46336,0.65071,-0.60156],[-0.76947,-0.16431,-0.61719],[0.66758,-0.39228,-0.63281],[-0.22345,0.72774,-0.64844],[-0.32098,-0.67527,-0.66406],[0.67968,0.27578,-0.67969],[-0.6736,0.25061,-0.69531],[0.32037,-0.62605,-0.71094],[0.18237,0.66246,-0.72656],[-0.56764,-0.35629,-0.74219],[0.6418,-0.11752,-0.75781],[-0.38263,0.50536,-0.77344],[-0.0574,-0.61163,-0.78906],[0.44019,0.39839,-0.80469],[-0.57191,0.00345,-0.82031],[0.40244,-0.37316,-0.83594],[-0.04268,0.52251,-0.85156],[-0.30537,-0.39336,-0.86719],[0.46303,0.07903,-0.88281],[-0.36907,0.23791,-0.89844],[0.10292,-0.3923,-0.91406],[0.17174,0.32586,-0.92969],[-0.30704,-0.11004,-0.94531],[0.25519,-0.10714,-0.96094],[-0.09005,0.19549,-0.97656],[-0.03805,-0.11881,-0.99219]],"bhot":[[12,7],[12,9],[8,9],[8,9],[8,7],[8,6],[8,6],[12,6]],"start":[0.2994,-0.25948,0.91817],"pal":"tp2B7t6y//ra////oZl9FBxQIDB9OFC2mbL//9phiV0gypk48sphGAgwMBBQZXWl","flare":{"ms":57.14,"frames":["8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","4ciM+vXp//30////oZl9FBxQPE3abIrqmbL///TSsrHA8OLH+/DSGAgwMBBQZXWl","0rqI9u3W//zr////oZl9FBxQM0O7W3bZmbL//+uspJWL48mX+OOsGAgwMBBQZXWl","xq6F8ufH//vk////oZl9FBxQKzuhTGbKmbL//+SNmH1e2LVv9diNGAgwMBBQZXWl","vaSC8OG7//re////oZl9FBxQJDSMQFm+mbL//95zj2s60KVP89BzGAgwMBBQZXWl"]}},"clips":{"px":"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","list":[["stopped",16],["wound",16],["run",14],["lid",10],["back",11],["midnight",36],["runs",42],["missed",16],["tilt",20],["gameover",22]]},"pages":{"sprites":{"spring":["000000000000000000","000000000000000000","000000000000000000","000000111110000000","000011000001100000","001103333333311000","010033000000330100","010300033330003100","103300330003003010","103003003300300010","103003000300300010","103303330300300010","100300033000300010","010030000003000100","010003333330000100","001100000000011000","000011000001100000","000000111110000000","000000000000000000","000000000000000000"],"signal":["000000000000333300","000000000033333300","000002200333333300","000002233333330000","000003333333000000","000003333330000000","000003333000000000","000002200000000000","000002200000333000","000002200003133300","000002211103333300","000002200003333300","000002200000333000","000002200000000000","000002200000000000","000002200000000000","000002200000000000","002222222200000000","002222222200000000","111111111111000000"],"music":["000000000000000000","000000000003333330","000000333333333330","000003333333033300","000003330333303300","000003333000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000333300","000003300033333300","000333300033333300","033333300033333300","033333300000333000","033333300000000000","000333000000000000","000000000000000000"],"mouse":["000000000000000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000","003330000003330000","031113000031113000","311111333311111300","311113222231111300","033322222222333000","000222222222200000","000233222233200000","000230222203200000","101022222222010100","010102233220101000","000000222200000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000"],"dial7":["000000000000000000","000000000000000000","000000000000000000","000000333330000000","000333003003330000","003002003002003000","030000003000000300","302000003000002030","300000003000000030","300000003000000030","303200033300023030","300000333300000030","300000330000000030","302003330000002030","030003302000000300","003002003002003000","000333000003330000","000000333330000000","000000000000000000","000000000000000000"],"dial12":["00000000000000000000","00000000000000000000","00000033333330000000","00003300030003300000","00330200030002033000","03000000333000000300","30000000333000000030","30200000333000002030","00000000333000000003","00000000333000000003","03200000333000002303","00000000333000000003","00000000000000000003","30200000000000002030","30000000000000000030","03000000000000000300","00330200020002033000","00003300030003300000","00000033333330000000","00000000000000000000"],"watch":["00000002222200000000","00000002000200000000","00000002222200000000","00000003333300000000","00003330010033300000","00030111101111030000","00301000020000103000","03010020000010010300","30133300000000101030","31033333000000000130","31000333330000000130","31000003333000000130","31000000033000000130","31000000000000000130","30100000000000001030","03010000000000010300","00301000000000103000","00030111101111030000","00003330010033300000","00000003333300000000"],"cup":["000000000100000000","000000001110000000","000000010101000000","000000000100000000","000000000000000000","000000033333000000","000000333333200000","000003313333220000","000003333333220000","000003333332210000","003300333222103300","003300022211003300","003300000000003300","003333333333333300","000002222000000000","000000000222200000","000002222000000000","000000000222200000","000002222000000000","000000000222200000"],"lock":["000000000000000000","000000000000000000","000000333333300000","000003333333330000","000003300000333000","000003300000033000","000003300000033000","000003300000033000","000003300000033000","003333333333333300","003223322222233300","003222222222222300","003222220002222300","003222220002222300","003222222022222300","003222222022222300","003222222022222300","003222222222222300","003333333333333300","000000000000000000"],"open":["000000000000000000","000000222222200000","000000222222220000","000002220000220000","000002200000222000","000002200000022000","000002200000022000","000002200000022000","000000000000022000","002222222222222200","002000000000022200","002000000000000200","002000002220000200","002000002220000200","002000000200000200","002000000200000200","002000000200000200","002000000000000200","002222222222222200","000000000000000000"],"cuckoo":["0000000000000000000","0000000000000000000","2222220000000000000","1111120000000000000","1111120033333000000","0000120333303302200","0000123333303322000","0000123333333330000","0000123333333322000","0000123333333302200","0000133333333000000","0000333333300000000","0000123333000000000","2222222222000000000","0000120000000000000","0000120000000000000","1111120000000000000","1111120000000000000","1111120000000000000","0000000000000000000"],"owlet":["330000000000000330","033300000000033300","003333000003333000","000033333333300000","003333303033333000","030000033300000300","030033003003300300","030033003003300300","030000033300000300","003333303033333000","020000033300000200","020000003000000200","020002002002000200","020000000000000200","002002002002002000","000200000000020000","000022222222200000","000033000003300000","111111111111111110","000000000000000000"],"owl":["00000000000000000000000000000","30000000000000000000000000003","33300000000000000000000000333","23330000000000000000000003332","20033300000000000000000333002","20003333000000000000033330002","20000030330000000003303000002","20000000003300000333000000002","20000333333033033033333300002","20003002200300000300220030002","20030220022030003022002203002","20032203002230003220300223002","20302000000203030200000020302","02032200002230003220000223020","02030220022030003022002203020","02003002200303330300220030020","00200333333003330033333300200","00200000000000300000000000200","00200000000000000000000000200","00020000000000000000000002000","00002000000200000200000020000","00000200000000200000000220000","00000020000000000000002000000","00000002222222222222220000000"],"tower":["000000000000002220000000000000","000000000000220002200000000000","000000000022000000022000000000","000000002200000000000220000000","000000020000000000000002000000","000002200000000000000000220000","000220000000033333000000002200","022000000033300300333000000022","202000000300200300200300000020","002000003000000300000030000020","002000030200000300000203000020","002000030000000300000003000020","002000030000000300000003000020","002000030320003330002303000020","002000030000033330000003000020","002000030000033000000003000020","002000030200333000000203000020","002000003000330200000030000020","002000000300200300200300000020","102000000033300000333000000021","112000000000033333000000000021","112000000000000000000000000021","112000000000000000000000000021","112000000000000000000000000021"],"barrel0":["2032222222222222222222222222222222230000","2331131111111111111311113111111131133000","2331101111111111111011110111111101133000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2032222222222222222222222222222222230000"],"barrel1":["2032222222222222222222222222222222230000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2331111011111111011101111111101111133000","2331131111111111111311113111111131133000","2032222222222222222222222222222222230000"],"s0":[".33333.","3.....3","3.333.3","3.3.3.3","3.3.3.3","3.33..3","3....3."],"s1":["....333","..333..","333....","...3...","...3...","...3...",".33333."],"s2":["..33333","..3...3","..3...3","..3...3",".33..33","333.333",".3...3."],"s3":[".33.33.","3..3..3","3.333.3",".33333.",".3.3.3.",".33333.","..333.."],"s4":["..333..",".3.3.3.","3..3..3","3..33.3","3.....3",".3...3.","..333.."],"lamp_note":["0000001111000000","0000110000110000","0001000222001000","0010000200200100","0010000200000100","0010000200000100","0010022200000100","0010022200000100","0001000000001000","0000110000110000","0000001111000000"],"lit_note":["0000003333000000","0000333333330000","0003333000333000","0033333033033300","0033333033333300","0033333033333300","0033300033333300","0033300033333300","0003333333333000","0000333333330000","0000003333000000"],"b0":["01111100","10000010","10222010","12020210","12022210","12000210","10222010","10000010","01111100"],"b0lit":["03333300","33333330","33000330","30303030","30300030","30333030","33000330","33333330","03333300"],"lamp_owl":["0000001111000000","0000110000110000","0001000000001000","0010222002220100","0010202002020100","0010222002220100","0010000220000100","0010000220000100","0001000000001000","0000110000110000","0000001111000000"],"lit_owl":["0000003333000000","0000333333330000","0003333333333000","0033000330003300","0033030330303300","0033000330003300","0033333003333300","0033333003333300","0003333333333000","0000333333330000","0000003333000000"],"b1":["01111100","10000010","12020210","12222210","12222210","10000010","12222210","10000010","01111100"],"b1lit":["03333300","33333330","30303030","30000030","30000030","33333330","30000030","33333330","03333300"],"lamp_clock":["0000001111000000","0000110000110000","0001002222001000","0010020200200100","0010020200200100","0010020220200100","0010020000200100","0010020000200100","0001002222001000","0000110000110000","0000001111000000"],"lit_clock":["0000003333000000","0000333333330000","0003330000333000","0033303033033300","0033303033033300","0033303003033300","0033303333033300","0033303333033300","0003330000333000","0000333333330000","0000003333000000"],"b2":["01111102","10000012","10022212","10222212","12222012","12220012","12000012","10000012","01111102"],"b2lit":["03333302","33333332","33300032","33000032","30000332","30003332","30333332","33333332","03333302"]},"pages":{"open1":{"name":"open1","elements":[{"op":"sprite","name":"tower","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"TOWER","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"STOPPED","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"AT SEVEN","level":2}]},"open2":{"name":"open2","elements":[{"op":"sprite","name":"owl","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"FIVE","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"JOBS","level":3}]},"open3":{"name":"open3","elements":[{"op":"sprite","name":"dial12","x":4,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"THEN","level":2},{"op":"text","font":"3x5","x":28,"y":9,"s":"STRIKE","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"MIDNIGHT","level":3}]},"hold":{"name":"hold","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"HOLD + RELEASE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":17,"s":"BALL {BALL} OF 3","level":2,"align":"center"},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"PULL","max":60,"level":3,"ground":1}]},"stand":{"name":"stand","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":10,"s":"{JOB}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":17,"s":"BALL {BALL}","level":2},{"op":"text","font":"3x5","x":28,"y":17,"s":"{DID}/{NEED}","level":3},{"op":"text","font":"3x5","x":null,"y":17,"s":"{HOUR}:00","level":2,"align":"right"},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"WORK","max":60,"level":3,"ground":1}]},"job1":{"name":"job1","elements":[{"op":"sprite","name":"spring","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WIND","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SPRING","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job2":{"name":"job2","elements":[{"op":"sprite","name":"signal","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"SET","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SIGNALS","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job3":{"name":"job3","elements":[{"op":"sprite","name":"music","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WAKE","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MUSIC","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job4":{"name":"job4","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"CATCH","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job5":{"name":"job5","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"START","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"work":{"name":"work","elements":[{"op":"text","font":"3x5","x":0,"y":0,"s":"THE NIGHT'S WORK","level":2},{"op":"sprite","name":"s0","x":4,"y":7},{"op":"sprite","name":"s1","x":16,"y":7},{"op":"sprite","name":"s2","x":28,"y":7},{"op":"sprite","name":"s3","x":40,"y":7},{"op":"sprite","name":"s4","x":52,"y":7},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":3,"upto":"J0","step":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":3,"upto":"J1","step":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":3,"upto":"J2","step":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":3,"upto":"J3","step":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":3,"upto":"J4","step":1},{"op":"text","font":"3x5","x":0,"y":19,"s":"NIGHT {NIGHT}","level":3},{"op":"text","font":"3x5","x":null,"y":19,"s":"BACK {BACK}","level":3,"align":"right"}]},"oclock":{"name":"oclock","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"+ TURN BACK","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"HIT CUCKOO","level":2}]},"oclock2":{"name":"oclock2","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"HIT CUCKOO","level":2}]},"catchset":{"name":"catchset","elements":[{"op":"sprite","name":"cup","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"THE CATCH","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"IS SET","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"10,000","level":2}]},"hoot":{"name":"hoot","elements":[{"op":"sprite","name":"owl","x":4,"y":0},{"op":"text","font":"3x5","x":36,"y":2,"s":"SHE","level":3},{"op":"text","font":"3x5","x":36,"y":9,"s":"THINKS","level":3},{"op":"text","font":"3x5","x":36,"y":16,"s":"AGAIN","level":3}]},"song1":{"name":"song1","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":0,"s":"GRANDFATHER'S","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"CLOCK","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":6,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":6,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0lit","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song2":{"name":"song2","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":0,"s":"MOUNTAIN","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"KING","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":6,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":6,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1lit","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song3":{"name":"song3","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":3,"s":"GREENSLEEVES","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":3,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":3,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2lit","x":56,"y":15}]},"playing":{"name":"playing","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"{SONG}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":17,"s":"ALL X2","level":2},{"op":"text","font":"3x5","x":null,"y":17,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"SECS","max":30,"level":3,"ground":1}]},"rail1":{"name":"rail1","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail2":{"name":"rail2","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE OWL","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lit_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail3":{"name":"rail3","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE CLOCK","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lit_clock","x":44,"y":13}]},"slip":{"name":"slip","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"SIGNAL SLIPS TO","level":2,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13,"blink":"on"},{"op":"sprite","name":"lamp_note","x":4,"y":13,"blink":"off"},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"climb":{"name":"climb","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"ROUND","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"2,000","level":2}]},"toowl":{"name":"toowl","elements":[{"op":"sprite","name":"owlet","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"ROUND TO","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"THE OWL","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"2,000","level":2}]},"claw":{"name":"claw","elements":[{"op":"sprite","name":"owlet","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"BACK TO","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"HER CLAW","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"1,500","level":2}]},"siding":{"name":"siding","elements":[{"op":"sprite","name":"owlet","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"THE","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"SIDING","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"AGAIN: X2","level":2}]},"hunt":{"name":"hunt","elements":[{"op":"sprite","name":"owlet","x":12,"y":2},{"op":"text","font":"3x5","x":36,"y":1,"s":"HUNT","level":2},{"op":"text","font":"5x7","x":36,"y":8,"s":"X{N}","level":3},{"op":"text","font":"3x5","x":36,"y":17,"s":"{POINTS}","level":3}]},"ticks":{"name":"ticks","elements":[{"op":"sprite","name":"dial7","x":4,"y":2},{"op":"text","font":"3x5","x":28,"y":6,"s":"IT TICKS","level":3},{"op":"text","font":"3x5","x":28,"y":13,"s":"{LEFT} MORE","level":3}]},"mousep":{"name":"mousep","elements":[{"op":"sprite","name":"mouse","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"A MOUSE","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"{LEFT} TO GO","level":2}]},"under":{"name":"under","elements":[{"op":"sprite","name":"mouse","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"UNDER THE","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"MACHINE","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"2,000","level":2}]},"latched":{"name":"latched","elements":[{"op":"sprite","name":"lock","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"IS SHUT","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"{SECS} SECONDS","level":2}]},"unlatched":{"name":"unlatched","elements":[{"op":"sprite","name":"open","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"IS OPEN","level":3}]},"mice":{"name":"mice","elements":[{"op":"sprite","name":"mouse","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":28,"y":13,"s":"ARE BACK","level":3}]},"mstart":{"name":"mstart","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"MIDNIGHT!","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":11,"s":"HIT THE LIGHTS","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"12 IN {SECS} SECS","level":2,"align":"center"}]},"strike":{"name":"strike","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":0,"y":11,"s":"HIT ANY LIGHT","level":3,"blink":"on"},{"op":"text","font":"3x5","x":0,"y":11,"s":"HIT ANY LIGHT","level":2,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":11,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":17,"w":60,"h":4,"value":"STROKES","max":12,"level":3,"ground":1,"seg":[4,1]},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"TIME","max":60,"level":2,"ground":1}]},"up":{"name":"up","elements":[{"op":"text","font":"3x5","x":null,"y":1,"s":"THE TOWER RUNS","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":2,"align":"center","blink":"off"},{"op":"text","font":"3x5","x":null,"y":18,"s":"NOW NIGHT {NIGHT}","level":2,"align":"center"}]},"again":{"name":"again","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"MISSED IT","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"SEVEN","level":2},{"op":"text","font":"3x5","x":24,"y":17,"s":"AGAIN","level":2}]},"caught":{"name":"caught","elements":[{"op":"sprite","name":"cup","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"CAUGHT!","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"UP YOU GO","level":3}]},"turnback":{"name":"turnback","elements":[{"op":"sprite","name":"watch","x":12,"y":2},{"op":"text","font":"3x5","x":36,"y":2,"s":"TIME","level":3},{"op":"text","font":"3x5","x":36,"y":9,"s":"TURNS","level":3},{"op":"text","font":"3x5","x":36,"y":17,"s":"BACK","level":3}]},"forward":{"name":"forward","elements":[{"op":"sprite","name":"watch","x":4,"y":2},{"op":"text","font":"3x5","x":28,"y":6,"s":"ON AGAIN","level":3},{"op":"text","font":"3x5","x":28,"y":13,"s":"{BACK} LEFT","level":2}]},"saved":{"name":"saved","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"BALL SAVED","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":17,"s":"HOLD + RELEASE","level":2,"align":"center"}]},"warn":{"name":"warn","elements":[{"op":"sprite","name":"spring","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"STEADY!","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"ONE MORE","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"TILTS IT","level":2}]},"tilted":{"name":"tilted","elements":[{"op":"text","font":"5x7","x":null,"y":2,"s":"TILT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"SPRING IS LOOSE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"BALL {BALL} IS LOST","level":2,"align":"center"}]},"over":{"name":"over","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"GAME OVER","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":17,"s":"NIGHT {NIGHT}, {HOUR}:00","level":2,"align":"center"}]},"high":{"name":"high","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"BEST NIGHT","level":2},{"op":"text","font":"3x5","x":20,"y":13,"s":"{HIGH}","level":3}]},"newhigh":{"name":"newhigh","elements":[{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":3,"blink":"on"},{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":1,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":5,"s":"HER BEST NIGHT","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":2,"align":"center","blink":"off"}]},"atitle":{"name":"atitle","elements":[{"op":"text","font":"5x7","x":null,"y":4,"s":"ESCAPEMENT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":15,"s":"FLOPPY FLIPPER","level":2,"align":"center"}]},"atplay":{"name":"atplay","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"WIND IT UP","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":14,"s":"ANY FLIPPER KEY","level":2,"align":"center"}]},"athelp":{"name":"athelp","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"PRESS H","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":13,"s":"FOR HELP","level":2,"align":"center"}]},"awake":{"name":"awake","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"THE MUSIC WAKES","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"{HOUR}:00 +{POINTS}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":13,"s":"NOW CHOOSE","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":19,"s":"A SONG","level":2,"align":"center"}]},"begun":{"name":"begun","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"THE MUSIC WAKES","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"{DID} OF {NEED}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"AGAIN AFTER","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"THE SONG","level":2,"align":"center"}]},"away":{"name":"away","elements":[{"op":"sprite","name":"mouse","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"{DID} OF {NEED}","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"THEY COME","level":2},{"op":"text","font":"3x5","x":24,"y":17,"s":"BACK","level":2}]}}},"fonts":{"3x5":{" ":"000/000/000/000/000","!":"010/010/010/000/010","\"":"101/101/000/000/000","'":"010/010/000/000/000","(":"001/010/010/010/001",")":"100/010/010/010/100","*":"000/101/010/101/000","+":"000/010/111/010/000",",":"000/000/000/010/100","-":"000/000/111/000/000",".":"000/000/000/000/010","/":"001/001/010/100/100","0":"010/101/101/101/010","1":"010/110/010/010/111","2":"110/001/010/100/111","3":"110/001/010/001/110","4":"101/101/111/001/001","5":"111/100/110/001/110","6":"011/100/110/101/010","7":"111/001/010/010/010","8":"010/101/010/101/010","9":"010/101/011/001/110",":":"000/010/000/010/000","<":"001/010/100/010/001","=":"000/111/000/111/000",">":"100/010/001/010/100","?":"110/001/010/000/010","A":"010/101/111/101/101","B":"110/101/110/101/110","C":"011/100/100/100/011","D":"110/101/101/101/110","E":"111/100/110/100/111","F":"111/100/110/100/100","G":"011/100/101/101/011","H":"101/101/111/101/101","I":"111/010/010/010/111","J":"001/001/001/101/010","K":"101/101/110/101/101","L":"100/100/100/100/111","M":"101/111/111/101/101","N":"110/101/101/101/101","O":"111/101/101/101/111","P":"110/101/110/100/100","Q":"010/101/101/110/011","R":"110/101/110/101/101","S":"011/100/010/001/110","T":"111/010/010/010/010","U":"101/101/101/101/111","V":"101/101/101/101/010","W":"101/101/111/111/101","X":"101/101/010/101/101","Y":"101/101/010/010/010","Z":"111/001/010/100/111"},"5x7":{" ":"00000/00000/00000/00000/00000/00000/00000","!":"00100/00100/00100/00100/00100/00000/00100","\"":"01010/01010/01010/00000/00000/00000/00000","#":"01010/01010/11111/01010/11111/01010/01010","$":"00100/01111/10100/01110/00101/11110/00100","%":"11000/11001/00010/00100/01000/10011/00011","&":"01100/10010/10100/01000/10101/10010/01101","'":"01100/00100/01000/00000/00000/00000/00000","(":"00010/00100/01000/01000/01000/00100/00010",")":"01000/00100/00010/00010/00010/00100/01000","*":"00000/00100/10101/01110/10101/00100/00000","+":"00000/00100/00100/11111/00100/00100/00000",",":"00000/00000/00000/00000/01100/00100/01000","-":"00000/00000/00000/11111/00000/00000/00000",".":"00000/00000/00000/00000/00000/01100/01100","/":"00000/00001/00010/00100/01000/10000/00000","0":"01110/10001/10011/10101/11001/10001/01110","1":"00100/01100/00100/00100/00100/00100/01110","2":"01110/10001/00001/00010/00100/01000/11111","3":"11111/00010/00100/00010/00001/10001/01110","4":"00010/00110/01010/10010/11111/00010/00010","5":"11111/10000/11110/00001/00001/10001/01110","6":"00110/01000/10000/11110/10001/10001/01110","7":"11111/00001/00010/00100/01000/01000/01000","8":"01110/10001/10001/01110/10001/10001/01110","9":"01110/10001/10001/01111/00001/00010/01100",":":"00000/01100/01100/00000/01100/01100/00000",";":"00000/01100/01100/00000/01100/00100/01000","<":"00010/00100/01000/10000/01000/00100/00010","=":"00000/00000/11111/00000/11111/00000/00000",">":"01000/00100/00010/00001/00010/00100/01000","?":"01110/10001/00001/00010/00100/00000/00100","@":"01110/10001/00001/01101/10101/10101/01110","A":"01110/10001/10001/10001/11111/10001/10001","B":"11110/10001/10001/11110/10001/10001/11110","C":"01110/10001/10000/10000/10000/10001/01110","D":"11100/10010/10001/10001/10001/10010/11100","E":"11111/10000/10000/11110/10000/10000/11111","F":"11111/10000/10000/11110/10000/10000/10000","G":"01110/10001/10000/10111/10001/10001/01111","H":"10001/10001/10001/11111/10001/10001/10001","I":"01110/00100/00100/00100/00100/00100/01110","J":"00111/00010/00010/00010/00010/10010/01100","K":"10001/10010/10100/11000/10100/10010/10001","L":"10000/10000/10000/10000/10000/10000/11111","M":"10001/11011/10101/10101/10001/10001/10001","N":"10001/10001/11001/10101/10011/10001/10001","O":"01110/10001/10001/10001/10001/10001/01110","P":"11110/10001/10001/11110/10000/10000/10000","Q":"01110/10001/10001/10001/10101/10010/01101","R":"11110/10001/10001/11110/10100/10010/10001","S":"01111/10000/10000/01110/00001/00001/11110","T":"11111/00100/00100/00100/00100/00100/00100","U":"10001/10001/10001/10001/10001/10001/01110","V":"10001/10001/10001/10001/10001/01010/00100","W":"10001/10001/10001/10101/10101/10101/01010","X":"10001/10001/01010/00100/01010/10001/10001","Y":"10001/10001/10001/01010/00100/00100/00100","Z":"11111/00001/00010/00100/01000/10000/11111"}},"music":{"snd":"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AAAPAAAERwAPAAACAAAPAAAETAAPAAACAAAPAAAESgAPAAACAAAPAAAETwAPAAACAAAPAAAFUwAPAAAADwT/AlgADwAABwAADwAAAlMADwAACQAADwAAAlgADwAADAAADwAAAlMADwAAEAAADwAADDQADwAAAA8E/wI+AA8AAAJDAA8AAAAPA/8CQAAPAAACRwAPAAAADwP/AkoADwAAAkUADwAAAA8D/wJiAA8AAANWAA8AAAAPA/8CZAAPAAADWAAPAAAADwP/AmcADwAAA1sADwAAAA8D/wI7AA8AAAQ0AA8AAAAPA/8CUwAPAAAADwX/AjcADwAAAgAADwAAAlsADwAABE8ADwAAAA8F/wI3AA8AAAIAAA8AAAJfAA8AAARTAA8AAAAPBf8CNwAPAAACAAAPAAACYgAPAAAEVgAPAAAAEQX/AlMADwAAAkwADwAAA0cADwAACUAADwAAAA8D/wIyAA8AAAJRAA8AAAAPBP8CPgAPAAACQwAPAAACRQAPAAACRwAPAAACSgAPAAAADwH/AlgADwAAAA8E/wJKAA8AAAJFAA8AAANAAA8AAAAPBf8CQAAPAAAEOdAPAAADSgAPAAAADwX/AkAADwAABDnQDwAAA0UADwAAAA8F/wJFAA8AAANKAA8AAAAPBf8CSgAPAAACTwAPAAAEUwAPAAAADwX/Ak8ADwAAAlMADwAABFYADwAAAA8E/wJHAA8AAAIAAA8AAAQ3AA8AAAAQA/8DURQPAAACAAAPAAADUxQPAAACAAAPAAADURQPAAAAEAX/CUMADwAABAAADwAAEkD/DwAAABAF/wNfFA8AAAIAAA8AAARiIA8AAAAQBf8DYhQPAAACAAAPAAAEZCAPAAAAEAX/A2QUDwAAAgAADwAABGcgDwAAABAD/wJkAA8AAAQAAA8AAAJnAA8AAAAPBv8DNwAPAAACAAAPAAACSgAPAAACTwAPAAAEUwAPAAAADwT/AkcADwAAAzQADwAAAA8F/wJYAA8AAAIAAA8AAAJbAA8AAAUAAA8AAAJWAA8AAAIAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAIAAA8AAAJWAA8AAAIAAA8AAAJbAA8AAAYAAA8AAAJYAA8AAAIAAA8AAAJTAA8AAAUAAA8AAAJWAA8AAAAPBf8FPjAPAAAAEAb/CU8ADwAABAAADwAAEEwADwAAAA8G/wJPAA8AAAJTAA8AAAJWAA8AAAJbAA8AAAJWAA8AAAVbAA8AAAAPBv8DOdAPAAACAAAPAAAKNAYPAB8DAAAPAAADSgAPAAADTwAPAAADUwAPAAAGVgAPAAAADwb/BEoADwAAB08ADwAABE4ADwAABk8ADwAAAA8G/wRAAA8AAARCAA8AAARDAA8AAARFAA8AAAZHAA8AAAAPBv8ETAAPAAAITwAPAAAEUQAPAAAGUwAPAAAADwX/BTQ4DwAAAA8D/wJTAA8AAAIAAA8AAANPAA8AAAARBv8CUwAPAAACTAAPAAAIQAAPAAAAEQb/AlYADwAAAk8ADwAACEMADwAAABEG/wJYAA8AAAJRAA8AAAhFAA8AAAARBv8CWgAPAAACUwAPAAAIRwAPAAAAEQb/Al0ADwAAAlYADwAACEoADwAAABEG/wJfAA8AAAJYAA8AAAhMAA8AAAARBv8CYgAPAAACWwAPAAAITwAPAAAAEQb/AmQADwAAAl0ADwAACFEADwAAABEG/wJmAA8AAAJfAA8AAAhTAA8AAAARBv8CaQAPAAACYgAPAAAIVgAPAAAAEQb/AmsADwAAAmQADwAACFgADwAAABEG/wJuAA8AAAJnAA8AAAhbAA8AAAASBf8DTAAPAAADRgAPAAADTAAPAAADRgAPAAAADwb/AjsADwAAAzcADwAAAA8G/wI7AA8AAAM3AA8AAAkAAA8AAAJTAA8AAAgAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAQAAA8AAAJYAA8AAAASBv8DN0APAAADO0APAAADQEAPAAAEQ1APAAAADwb/AkMADwAAAkoADwAABE8ADwAAAA8G/wJYAA8AAANPAA8AAAAPAv8CNNAPAAAAEgb/BDQADwAfAgAADwAABDQADwAfABIH/wc0Cg8AHwc6EA8AHwpSuA8AAAg3MA8AAAhA3A8AAAk5Gg8AAAk+8A8AAA47/A8ABwA=","songs":{"clock":"Qk0BAgcGAAAQEQEFFgCeABoBBQgFCyQy/z0lNP89JjY7PSc0/z0oMjg9KTU6PSoz/z0pNjw9KzM5PSw3Oz0tMv89LDc7PS4y/z0v////JjY7PTA0/z0xMjg9AA7/IgEPGSMCEBohAxcZIQQOGCEFEhwjBhMdIQUUHiEHERshCBUfIwkO/yIIFR8hCg7/IgsWIP8CEBojDBcZIQ0OGCEwATgBUAFoAYABjgGmAcEBzwHnAfoBCgITAh0CKAI2AkQCUgJgAm4CfAKKApgCoAKuAr8C0QLjAvQCBgMYAyoDPQNGA2oDewOgA6cDvQPQA+ED7AMCBBsEJgQ8BE0EWwRiBGkEcQR2BHsEgwSLBJMEmwShBKcEsQS7BMUEAAAFCQoACAAEBwMHAwkDCAkAAwAGAAAOgM5KAgr/gM9PBBbNTgIJTwIJz1EEFs1PAglRAgn/gM9TBBbNVAIJUwIJz0wEFs1RAglRAgn/gM9PBBbNTwIJTwIJz04EFs1MAglOAgn/gc9PDDCAzU8CCVMCCf+Az1YEFs1TAglRAgnPTwQWzU4CCU8CCf+Az1ECCc1PAglOAglMAgnPSgQWzU8CCVMCCf+Ez1EMMIDNSgIJSgIJ/4DPTwQWzUoCCUoCCc9MAgnNTAIJSgQW/4DOVgQFUwQFVgQFzUoCCUoCCf+AzlYEBVMEBVYEBc1KBBb/gM9PCBJRCBL/gc9PCDCDTggw/4HPTwxKgM1KBBb/zSsECyYECysECyYEC//NKwQLJgQLKgQLJgQL/80rBAsmBAstBAsoBAv/zSYECy0ECyYECyoEC//NKwQLLwQLKAQLLwQL/80mBAstBAsrBAsmBAv/zSsECy8ECy0ECzEEC//NKwQLJgQLJAQLKwQL/84rCAsmCAv/zSYECysECyYECyYEC/8AAqHKPgQMPgQMPgQMPgIM/wACoco+BAw+BAyiPgQMPgIM/wACoco+BAw+BAyjQAQMQAIM/wACpMo+BAw+BAw+BAw+Agz/AAKhyj4EDD4EDKVABAxAAgz/AAKiyj4EDD4EDKE+BAw+Agz/AAKhyj4EDD4EDKZABAxAAgz/AAKhyj4EDD4EDKdABAyhPgIM/6E+CBmiPggZ/85MAg2MTAINi8xHAg2MRwINi85MAg2MTAINi8xHAg2MRwIN/85MBBrNRwQazkwEGs1HBBr/iss3Ag2MTAINi8xHAg2MRwINi85MAg2MTAINi8xHAg2MRwIN/wAOy0oCCP9PBBTKTgIHTwIHzFEEFMpPAgdRAgf/UwQUylQCB1MCB8xMBBTKUQQU/08EFMpPBBROBBRMAgdOAgf/TwwRyk8CBFMCBP9WBBTKUwIHUQIHzE8EFMpOAgdPAgf/UQIHyk8CB04CB0wCB8xKBBTKTwIHUwIH/1EMEcpKAgRKAgT/TwQUykoCB0oCB8tMAgfKTAIHSgQU/8pWBBFTBBFWBBFKAgdKAgf/ylYEEVMEEVYEEUoEFP9PCBFRCBH/TwgrTggr/08MK8pKBBH/ySsQDP/JJhAM/8krCAwmCAz/ySsIDCgIDP/JKwgMLQgM/8krCAwkCAz/qMc+EGf/osc+EGf/qMc+CDOpQAgz/6jHPggzo0AIM/+oxz4IM6pDCDP/ykwEGshHBBrKTAQayEcEGv8=","king":"Qk0BAQEAAADwBwAFFgBOAKIABQgFCxwjJikdJCcpICMmKSEkJykeJSgpHyUoKSIj/ykAAQIDBAUGBwgJCgsMDQ4PEBESExQVFhcYGRobtADnAPsA/AAlAWIBcwGJAbIB/gERAiwCXQKqAsEC3gIWA24DoAPAAzEEmgTSBPgEdwXLBQMGJwamBtUGAwcyB1oHiQe3B8MHywfTB9sH4wfvB/cHAAADBwQHBgAHAAUJCAAFAAMAACiAyTQNCMg2DQg3DAc5DQjJOw0IyDcMBzsZFMk6DQjINgwHOhkUyTkMB8g1DQg5GBP/ictAKCKIySgzCyMyCigyCigxCf//yUwUFMhHFBTJTBoayEcZGclMGRnIRxkZyUwZGchHGRnJTBkZyEcYGP+AyjQNCMk2DAc3DQg5DAfKOwwHyTcNCDsMB0AMB8o+DAfJOwwHNwwHOwwHyj4vKkAMB8lCCwZDDAdFCwb/yigyDCMxCyswCiYvCSguCP8AGaHGQDIXQDAWojcwFjcuFaFAFxX/yUwZGchHGRnJTBkZyEcYGMlMGBjIRxgYyUwYGMhHFxfJTBcXyEcXF/+ARwsHy0MLB0cVEcxGCwfLQgoGRhURzEULB8tBCgZFFBDMQAoGy0IKBkMKBkUJBcxHCgbLQwkFRwoGTAkFzEoKBstHCQVDCQVHCQX/KCsNKCoMKCkLIycJKCYIJiUH/wAWochAKhOjOioTpDkoEqFAJhFAJhGiNxIQ/8tMFhbKRxUVy0wVFcpHFRXLTBUVykcUFMtMFBTKRxMTy0wTE8pHExPLTBMTykcSEv+AzUokIUcJBsxJCQZLCQZMCQbNTgkGzEsJBk4RDs1PCQbMSwgFTxEOzU4JBsxLCAVOEQ7NRwgFzEkIBUsJBkwIBc1OCAXMSwgFThAN/80rJAwqJAwjIwsnIgojIgoqIQkjIAj/ABKiyTckEKU2JBA2Ig+mNyIPpTYhDzYhDzYQDv9MEhLLRxISzEwSEstHEhLMTBISy0cREcxMERHLRxERzEwREctHERHMTBAQy0cREcxMEBDLRxAQ/4DOTwgFzUsIBU8QDc5OHxxHCAXNSQcESwgFTAgFzk4HBM1LCAVODwzOTwcEzUsIBU8PDM5OBwTNSwcETg8MzkcHBM1JBwRLCAVMBwTOTgcEzUsHBE4OC//OIxAPLxAPIw8OLxAPIw8OLxAPIw8OLw8OIw8OLw8OIw4NLw8OIw4NLw8OIw4NLw4N/wAQpso3Hw6lNh8ONh8ONh4NpjcdDaU2HQ02HQ02Dgz/jc4oEBCLzEcICIxMCAiNzigPD4vMRwgIjEwICI3OKA8Pi8xHCAiMTAgIjc4oDw+LzEcHB4xMCAiNzigPD4vMRwcHjEwICI3OKA4Oi8xHCAiMTAcHjc4oDg6LzEcICIxMBweNzigODovMRwcHjEwHB/+Az08HBc5LBwVPDgzPThsZTAcFzk4HBU8HBVEGBM9TBwXOTwcFUw0Lz1IHBc5OBwVSDQvPUQcFzk0GBFENC89MBwXOTgYETwcFUQcFz1MGBM5PBgRTBwVYBgTPVgcFzlMGBE8HBVMGBP/PIw4NLw4NIw0MLw4NKA4NNA0MKA4NNA0MKA4NNA0MKA0MNA0MKA0MNA4NKAwLNA0MKw0MNw0M/wAOpss3GwylNhwMoUAbC0AbC6M6GgukORoLoUAaDEAaC6I3DQv/jc8oDg6LzUcHB4xMBweNzygNDYvNRwcHjEwHB43PKA4Oi81HBweMTAYGjc8oDg6LzUcHB4xMBgaNzygODovNRwYGjEwHB43PKA0Ni81HBweMTAYGjc8oDQ2LzUcHB4xMBweNzygMDIvNRwcHjEwGBo3PKA0Ni81HBweMTAYG/4DPVhsZTAYETgcFTwcFUQYEUwcFTwcFUw0LUgcFTgYEUg4MUQYETQcFUQ0LTAcFTgcFTwYEUQcFUwcFTwYEUwcFWAcFVgYEUwcFTwcFUwYEVhsZ/88rDQw3Dg0oDQw0DQwoDg00DQwoDQw0Dg0oDQw0DQwoDg00DQwoDQw0Dg0rDQw3DQwrDg03DQz/AA2iNxsMoUAbC0AaC6M6GwykORsLoUAaC0AbDKI3Gws3DQv/jc8oDQ2LzkcHB44oBweNzygNDYvORwcHjigGBo3PKA4Oi85HBgaOKAcHjc8oDQ2LzkcHB44oBweNzygNDYvORwcHjigGBo3PKA4Oi85HBgaOKAcHjc8oDQ2LzkcHB44oBweNzygNDYvORwcHjigGBo3PKA4Oi85HBgaOKAcH/0APBspCDwZDDwZFDwbMRw8GykMPBkceFcxGDwbKQg8GRh4VzEUPBspBDwZFHhX/QA8GykIPBkMPBkUPBsxHDwbKQw8GRw8GTA8GzEoPBspHDwZDDwZHDwbMSjwz/0cPBspJDwZLDwZMDwbMTg8GyksPBk4eFcxPDwbKSw8GTx4VzE4PBspLDwZOHhX/Rw8GykkPBksPBkwPBsxODwbKSw8GTh4VzE8PBspLDwZPHhXMTjwz/0wPBspODwZPDwZRDwbMUw8Gyk8PBlMeFcxSDwbKTg8GUh4VzFEPBspNDwZRHhX/TA8Gyk4PBk8PBlEPBsxTDwbKTw8GUw8GWA8GzFYPBspTDwZPDwZTDwbMVjwz/8tAeG/JOzwzOzwz/8koeAwoeAz/ySh4DCt4DP/JI3gMI3gM/wA8p8Y7tLP/ADynxjt4d6g7PDv/ADykxju0s//KTDw8yEc8PMpMPDzIRzw8/w==","green":"Qk0BAgkIAAAMEQEFFgCeAPYABQkFCxkjKisaIygrGyT/KxwjKCsdJSkrGiMoKxsk/yseJ/8rHyMqKyAm/ysbJP8rHCMoKyElKSsgJv8rGyT/Kx4n/ysiIyorAA8QFgEKEBcCCxEWAwoQFgQMEhYBChAWAgsRFgUNExYGDxUWBw4UGAILERYDChAWCAwSFgcOFBgCCxEWBQ0TFgkPEBb8AAQBGQEuAUMBVQFtAXMBhAGTAZ4BpgGuAbYBvgHGAcoB3gHyAQYCGgIuAj0CRQJQAlsCYgJ1AogCmwKrAsECxQLUAuAC6ALuAvQC+gIAAwkDEQMZAyYDAAAECQcAAAqAzUwCEP+Az08EIc1RAhDOUwMZzFUBB1MCEP+Az1EEIc1OAhDOSgMZzEwBB04CEP+Az08EIc1MAhDOTAMZzEsBB0wCEP+Az04EIc1LAhDORwQhzUwCEP+Az08DGcxOAQdMAhDOSwMZzEkBB0sCEP+Cz0wMZf+Bz1YGMoBWAxnNVQEHUwIQ/4DPTgQhzUsCEITORwYy/4LPTApDgM1MAhD/yygGMS8GMf/LJgYxLQYx/8sjBjEqBjH/yygGMSMGMf/LKwYxJgYx/ygMZP/LNAIQOwIQQAIQQwIQQAIQOwIQ/8syAhA5AhA+AhBCAhA+AhA5AhD/yy8CEDYCEDsCED8CEDsCEDYCEP/LNAIQOwIQQwIQLwIQNgIQOwIQ/8s3AhA7AhA+AhBDAhA+AhA7AhD/yzQCEDsCEEACEKFDBjL/TAYzykcGM/+KyTQGM4vKRwYz/4rJNwYzi8pHBjP/AArKTAII/08EGcpRAgjLUwMRyVUBBVMCCP9RBBnKTgIIy0oDEclMAQVOAgj/TwQZykwCCMtMAxHJSwEFTAII/04EGcpLAgjLRwQZykwCCP9PAxHJTgEFTAIIy0sDEclJAQVLAgj/TAwq/1YGKstWAxHJVQEFUwII/04EGcpLAgjLRwYq/0wKKspMAgj/iMkoDAz/iMkmDAz/iMkjDAz/iMkrDAz/iMkoBgwjBgz/AAaix0AGMv8ABqLHOwYy/wAGx0ACEEcCEEwCEP/KTAYzyEcGM/8=","midnight":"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","eattract":"Qk0BAQcAAAAQCAAAFgA2AFYABQgFCwAICw4BCQwOAggLDgMKDQ4ECAsOBQkMDgYICw8HCf8OWABjAG4AeQCBAIkAlACYAKcArACxALYAwwDQAN0A5gAAAE8IL8pOBBNPBBP/UQgvyk8EE1EEE/9TCC/KVAQTUwQT/0wIL8pRCC//Twgvyk8IL/9OCC/KTAQTTgQT/08QL//KUwQTUQQTyU8EE0oEE//IKxBn/8gmEGf/yCQQZ/8AAsc+Ag1DAg1HCg3/AALHPgINRQINSAoN/wACx0ACDUMCDUgKDf/JTAg4x0cIOP+KyzcIOIvHRwg4/w==","sjob":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBGAFUAYABrAHcAhQCZAAAABQkKAAQHAAjOUwIHUQIHTwIHSgIH/89KAgdRAgdTAgeBTwob/80rCBIrBBImBBL/zSYEEiYCCCsKHP+hyz4IJz4EEz4EE/+iPgQToz4CCaHPPgod/4rPNwgojMxMAgpHAgpMAgpHAgr/jEwCCkcCCkwCCorPNwYei8pHBBT/","sruns":"Qk0BAQYAAAAgAQABFgAaACIAAAgFCwABAgMqAHIAlACxAAAABQkEBwMIQwIKQwEERwEEzUMBBEcBBEoBBEcBBM5DAQRHAQRKAQRPAQTPUwEEVgEEWwEEXwEEVgIJUwIJVgIJgVsEFYBTAglRAglPAgn/AAjOKwQKKwIKKwIKKwIKJgIKKwIKMAQWJgIKJgIKKwIK/wAIoT4EF6LOQwQXoc8+BiOjQAQXoj4EF6E+Agv/jc0oAgyMTAIMjSgCDIxMAgyNzigCDCgCDCgBBigBBigBBigBBorPNwQYjcwoAgyKzzcEGD4CDI3MKAIMis83Agz/","smissed":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEEASABSAAAAAwcHAM5YAglWAglTAQNRAQNPAQNMAQOCzUAILf8ACM0oCC3/octACC+iNAgv/0wCDEcCDEwEDIrPNAgw/w==","sover":"Qk0BAQUAAAAQBAABFgAmAEQAAAgFCwAECP8BBQkMAgYKDQMHCw5OAFYAbQB4AH0AhQCNAJUAmgCkAK4AuAC+AM4A1wAAAAUJCgAIAAQHzk8IC1EIC//OUwQQzVQCBlMCBs5MBBDMUQIGUQIG/4HNTwgjg8xOCCP/hU8QH//NKwgLJggL/8srCCQtCCT/yyYIJCYIJP/LKxAf/6HNPggToj4IE/+hyz4IJ6NACCf/ocs+CCeiPggn/6TKNxBP/0wEFMpHBBTMTAQUykcEFP/LTAgoyUcIKP+KzjcIKIvJRwgo/w==","sbest":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBoAIgAlgCkAK0AuwDQAAAABQkEBwoAz1sCCc1aAQRYAQRWAQRUAQRTAQRRAQTPWwEEzVoBBFgBBFYBBFQBBFMBBFEBBE8BBP/PWgEEzVsBBFYBBFgBBFMBBFQBBE8BBFEBBIHPWwgd/80rBBImBBIrBBImBBL/zSYEEiYCCCYCCCsIHP+hyz4IJz4IJ/+iPgQToz4EE6HPPggd/4rONwQUjcooBBSKzj4EFI3KKAQU/43KKAIKKAIKKAEFKAEFKAEFKAEFis83CCj/","slost":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEAASABSAAAABQAEAM5TAgpRAQTNTwIKzEwDD8tKAw/KQwUV/8srChQrBiD/oco+CheiNwYj/81MAgxHAgzMTAMSy0cDEspMBiT/","stilt":"Qk0BAQYAAAAQAQAAFgAaACIAAAgFCwABAgMmADMAPgBGAAAABgwACcs7Agk0AwMvAgn/zigGFS4ECSgGIf8AAqHPNA4j/43PKAIGKAIGzi8CBigBBigCBo7NKAIGzCgDBssoAgb/","sback0":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAGoAigAAAIfPTwQehk4BBUwBBodOAg2GTwEGTwEFh08CDoZRAQVRAQWHTAIOhlMBBVQBBodTAg2GUQEGTwEFh1ECDoZPAQVOAQWHTwQf/8grBB4mAg4mAg0rBB8tBB4rAg4rAg0mBB8mAg0rBB//AAGMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLzkwCEf8=","sback1":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAHoAkQAAAIfPSgINhkcBBkMBBUcBBUoBBkwBBUcBBUMBBkcBBUUBBUMBBkIBBUABBYdFAg6GQQEFRQEGh0YCDYZCAQZGAQWHRwIOhkMBBUcBBUUBBkMBBUIBBUABBv/IKwYvKAYvKAINKAQfKAINKAQfKAYv/wABjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi85MAhH/","sback2":"Qk0BBAQEBAU8AQAAFgAaACAABgkFCwAB/wIiAG4AiwAAAIfPTAYWhksCBodLBA6GTAIFh08EDoZTAgZVAgVTAgZRAgWHTwQOhk4CBkwCBUoCBk4CBYdRBA6GUwIGVQIFUwIGUQIFh08EDkwGF//IKAYWIwYXKAYWKAYXKAYWJgYXJgYWKAYXKAww/0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi0wEEYxHAgmLRwQRjEwCCItMBBGMRwIJi0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi85MBhr/"}},"sound":{"events":{"LAUNCH":{"fx":6,"fam":null,"does":"-"},"RAIL":{"fx":27,"fam":null,"does":"-"},"ROLLBACK":{"fx":29,"fam":null,"does":"-"},"TRAP":{"fx":30,"fam":0,"does":"-"},"HOME":{"fx":32,"fam":null,"does":"-"},"UP":{"fx":33,"fam":null,"does":"-"},"ROUND":{"fx":34,"fam":null,"does":"-"},"POINTS":{"fx":26,"fam":null,"does":"-"},"LEVER":{"fx":22,"fam":0,"does":"-"},"HUNT":{"fx":35,"fam":1,"does":"-"},"KEY":{"fx":16,"fam":0,"does":"-"},"CUP":{"fx":11,"fam":0,"does":"-"},"BOB":{"fx":14,"fam":null,"does":"-"},"STRIKE":{"fx":25,"fam":null,"does":"-"},"WHEEL":{"fx":9,"fam":0,"does":"-"},"VANE":{"fx":41,"fam":null,"does":"-"},"SPIN":{"fx":15,"fam":null,"does":"-"},"HOOT":{"fx":42,"fam":null,"does":"-"},"MOUSE":{"fx":43,"fam":0,"does":"-"},"LATCHED":{"fx":47,"fam":null,"does":"-"},"UNLATCHED":{"fx":48,"fam":null,"does":"-"},"MICE":{"fx":46,"fam":null,"does":"-"},"UNDER":{"fx":49,"fam":null,"does":"-"},"POPUP":{"fx":50,"fam":null,"does":"-"},"GRAB":{"fx":53,"fam":null,"does":"stop"},"PICK":{"fx":54,"fam":0,"does":"-"},"SONG":{"fx":57,"fam":null,"does":"song"},"SONGEND":{"fx":58,"fam":null,"does":"under"},"JOB":{"fx":null,"fam":null,"does":"sting=sjob"},"CUCKOO":{"fx":51,"fam":null,"does":"-"},"BIRD":{"fx":52,"fam":null,"does":"-"},"MIDNIGHT":{"fx":null,"fam":null,"does":"cut=midnight"},"STROKE":{"fx":59,"fam":1,"does":"-"},"RUNS":{"fx":null,"fam":null,"does":"cut=clock+,sting=sruns"},"MISSED":{"fx":null,"fam":null,"does":"cut=clock+,sting=smissed"},"SLIP":{"fx":40,"fam":null,"does":"-"},"CAUGHT":{"fx":72,"fam":1,"does":"-"},"SPRING":{"fx":74,"fam":null,"does":"-"},"TURNBACK":{"fx":null,"fam":null,"does":"sting=sback0+"},"FORWARD":{"fx":76,"fam":null,"does":"-"},"SAVED":{"fx":75,"fam":null,"does":"-"},"OUTLANE":{"fx":71,"fam":null,"does":"-"},"NUDGE":{"fx":77,"fam":null,"does":"-"},"TILTWARN":{"fx":78,"fam":null,"does":"-"},"TILT":{"fx":79,"fam":null,"does":"sting=stilt"},"LOST":{"fx":null,"fam":null,"does":"sting=slost"},"GAMEOVER":{"fx":null,"fam":null,"does":"cut=eattract,sting=sover"},"SERVE":{"fx":8,"fam":null,"does":"-"},"FLIP":{"fx":null,"fam":null,"does":"-"},"HEAD":{"fx":null,"fam":null,"does":"-"},"TARGET":{"fx":null,"fam":null,"does":"-"},"DRAIN":{"fx":null,"fam":null,"does":"-"},"KEY_LEFT":{"fx":0,"fam":null,"does":"-"},"KEY_LEFT_TOP":{"fx":2,"fam":null,"does":"-"},"KEY_RIGHT":{"fx":1,"fam":null,"does":"-"},"KEY_RIGHT_CLAW":{"fx":3,"fam":null,"does":"-"},"KEY_UP":{"fx":4,"fam":null,"does":"-"},"WINDING":{"fx":5,"fam":null,"does":"-"},"RAIL_JOINT":{"fx":28,"fam":null,"does":"-"},"FIRST_LAUNCH":{"fx":7,"fam":null,"does":"-"}},"sfx":["flipl","flipr","fliptop","flipclaw","flipup","wind","launch","stopped","serve","wheel0","wheel1","cup0","cup1","cup2","bob","spin","key0","key1","key2","key3","key4","key5","lever0","lever1","lever2","strike","points","rail","railjoint","rollback","trap0","trap1","home","up","round","hunt1","hunt2","hunt3","hunt4","hunt5","slip","vane","hoot","mouse0","mouse1","mouse2","mice","latched","unlatched","under","popup","cuckoo","bird","grab","pick0","pick1","pick2","throw","songend","stroke1","stroke2","stroke3","stroke4","stroke5","stroke6","stroke7","stroke8","stroke9","stroke10","stroke11","stroke12","outlane","caught1","caught2","spring","saved","forward","nudge","tiltwarn","tilt"],"prio":[1,1,1,1,1,2,4,4,4,3,3,3,3,3,3,3,3,3,3,3,3,3,5,5,5,5,3,4,1,4,5,5,5,5,5,5,5,5,5,5,4,3,5,5,5,5,3,6,4,5,5,6,6,6,6,6,6,5,3,6,6,6,6,6,6,6,6,6,6,6,6,5,6,6,6,6,6,2,6,7]},"show":{"chunk":"AQcFBAEKBg8QERITAQADAAcADwAfAB4AHAAYABAAAAAGBAAGBxQVFhkYFwEAAgAEAAgAEAAgAAMIAgQCAAECAQACAAQAAgADCAMEAwMEBQEAAgAEAAIAAwgGAwQJCgsBAAIABAADEAEDAQYHCAEAAgAEAAMIBwMFDg0MAQACAAQAhw==","lamps":[["levers",0],["levers",1],["levers",2],["dest",0],["dest",1],["dest",2],["wish",0],["wish",1],["wish",2],["songs",0],["songs",1],["songs",2],["back",0],["back",1],["back",2],["jobs",0],["jobs",1],["jobs",2],["jobs",3],["jobs",4],["keys",0],["keys",1],["keys",2],["keys",3],["keys",4],["keys",5]],"pages":["atitle","atplay","open1","open2","open3","high","athelp"],"legs":6,"wait":12,"speed":2,"hold":18,"page":105},"help":{"chunk":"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","rows":[9,20],"font":"AAAAAAAAAAAAMDAwMAAwAABsbAAAAAAAAGz8bPxsAAAwfPB4PPgwAADEyBAgTIwAAHDYcOzYdgAAMDAAAAAAABwwMDAwMBwAOAwMDAwMOAAAKBB8ECgAAAAAMDD8MDAAAAAAAAAwMGAAAAAAeAAAAAAAAAAAMDAAAAwYGDBgwAAAcNjY2NhwAAAwcDAwMHgAAHDYGDBg+AAA8BhwGNhwAAAYOFjY+BgAAPjA8BjYcAAAOGDw2NhwAAD4GDAwYGAAAHDYcNjYcAAAcNjYeDDgAAAAMDAAMDAAAAAwMAAwMGAAABhgwGAYAAAAAHgAeAAAAABgGAwYYAAAeMwYMAAwAAB4zNzcwHgAAHjMzPzMzAAA+Mz4zMz4AAB4zMDAzHgAAPjMzMzM+AAA/MD4wMD8AAD8wPjAwMAAAHjMwNzMeAAAzMz8zMzMAAD8MDAwMPwAABwMDAzMeAAAzNjw8NjMAADAwMDAwPwAAMbu1sbGxgAAzOzs3NzMAAB4zMzMzHgAAPjMzPjAwAAAeMzMzNx4HAD4zMz42MwAAHjMcBzMeAAA/DAwMDAwAADMzMzMzHgAAMzMzMx4MAAAxsbW1tZsAADMzHh4zMwAAMzMeDAwMAAA/AwYMGD8ADwwMDAwMDwAAMBgYDAYDAA8DAwMDAw8AAAweMwAAAAAAAAAAAAAAP8AYDAAAAAAAAAA+Ax8zHwAwMD4zMzM+AAAAHjMwMx4AAwMfMzMzHwAAAB4zPzAeAA4YPhgYGBgAAAAfMzMfAx4wMD4zMzMzAAwADAwMDAwABgAGBgYGBhwwMDM2PDYzAAwMDAwMDAwAAAA/tbW1tYAAAD4zMzMzAAAAHjMzMx4AAAA+MzMzPjAAAB8zMzMfAwAANzgwMDAAAAAfMB4DPgAAGD4YGBgOAAAAMzMzMx8AAAAzMzMeDAAAADGxtbWbAAAAMx4MHjMAAAAzMzMfAxwAAD8GDBg/AAcMDBgMDAcADAwMDAwMDAA4DAwGDAw4AAAAABmzAAAAA=="}});
