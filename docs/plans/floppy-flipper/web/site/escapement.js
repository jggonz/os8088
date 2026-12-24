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
      for (const r of C.runs) { cut(r, r.n); if (r.on !== undefined) { r.on = rgb.subarray(r.on, r.on + 3 * r.n); r.off = rgb.subarray(r.off, r.off + 3 * r.n); if (r.half !== undefined) r.half = rgb.subarray(r.half, r.half + 3 * r.n); } g.run_[r.name] = r; }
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
      for (const p of D.flippers.flat()) p.data = await inflate(p.px);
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
      for (const r of this.D.colours.runs) if (r.kind === "cycle" && r.name !== "pendulum") this.phase[r.name] = (this.phase[r.name] || 0) + dt * 1000 / this.of(r).ms * this.pace(r.name) * way;
    }
    pace(n) {                                      // how fast a run that turns goes now
      if (n === "barrel") return this.S.song || this.doing === ST_BOX || this.since("SPIN") < 0.75 ? 1 : 0;      // the spinner is on the drum's arbor: a ball that goes by turns both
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
      if (this.show) return i => (this.show.lit[n] || {})[i] || 0;                  // (the show's own: ATTRACT.md, "The lamps")
      switch (n) {
        case "wish": return i => S.mid ? bl : i === want && bl && (i < 2 || ask === 1);
        case "levers": return i => S.mid || ask === 1 && !(S.levs >> i & 1) ? bl : i === S.dest;
        case "dest": return i => i === S.dest;
        case "jobs": return i => {                // dark, HALF for a job begun, lit; the one asked for goes between that and lit, slowly enough to tell which
          if (S.mid) return false;
          const N = this.night[i];
          return S.did[i] >= N || i === ask && now % 1 < 0.5 || S.did[i] > 0 && "half";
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
          for (let i = 0; i < r.n; i++) { const v = on(i); f.set((v === "half" ? r.half : v ? r.on : r.off).subarray(3 * i, 3 * i + 3), 3 * i); }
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
    render() {
      const S = this.S, D = this.D, B = D.ball;
      this.buf.set(this.plate);
      this.drawDots(); this.dots.on(this.buf, D.table.displays, 80);
      S.FL.forEach((F, i) => { const s = D.flippers[i], p = s[Math.round(S.fp[i] * (s.length - 1) / F.swing)]; this.stamp(p.data, 0, p.w, p.h, p.x, p.y, 0, true); });
      if (this.ballSeen()) {
        const f = this.ball.frame(this.now), x = S.x >> 8, y = line(S.y), k = -1 - f, q = f < 0 && B.bhot[Math.floor(k / 3)];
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
      if (S.state === ST_CARRY || S.state === ST_BOX || S.state === ST_FREEZE) {
        const t = this.clipLine(next, S.state === ST_CARRY ? S.legn + (S.path ? S.K.UNDER_LEGS : S.K.LAUNCH_LEGS).slice(S.leg + 1).reduce((a, g) => a + g[0], 0) : S.timer);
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
Flip.data("escapement", {"table":{"abi":1,"ball_r":2048,"bird":{"r":4352,"x":13312,"y":33792},"blobs":{"map0":[0,51200],"patch:latch":[64000,169],"patch:mouse":[64169,68],"regions":[51200,12800]},"bob":{"path":[[119,19456,239,-1],[358,19453,239,-4],[596,19447,238,-7],[834,19438,238,-10],[1072,19426,237,-13],[1308,19412,236,-16],[1544,19395,235,-19],[1778,19375,234,-21],[2011,19352,232,-24],[2243,19326,231,-27],[2473,19298,229,-29],[2701,19268,227,-32],[2927,19235,225,-34],[3151,19199,223,-37],[3372,19162,220,-39],[3591,19122,218,-41],[3808,19080,215,-43],[4022,19036,212,-45],[4233,18990,209,-47],[4441,18942,206,-48],[4645,18893,203,-50],[4847,18843,200,-51],[5045,18791,196,-53],[5239,18737,193,-54],[5430,18683,189,-55],[5618,18627,185,-56],[5801,18571,181,-57],[5980,18514,177,-57],[6156,18457,173,-58],[6327,18399,169,-58],[6494,18340,165,-58],[6657,18282,161,-58],[6815,18223,156,-58],[6969,18165,152,-58],[7118,18107,147,-58],[7263,18049,143,-57],[7404,17992,138,-57],[7539,17936,133,-56],[7670,17880,129,-55],[7796,17826,124,-54],[7918,17772,119,-53],[8034,17720,114,-52],[8146,17669,109,-50],[8252,17619,104,-49],[8354,17571,99,-47],[8451,17525,94,-45],[8543,17480,89,-44],[8630,17437,84,-42],[8712,17397,79,-40],[8788,17358,74,-38],[8860,17322,69,-35],[8927,17287,64,-33],[8988,17255,59,-31],[9045,17226,54,-28],[9096,17199,49,-26],[9142,17174,44,-23],[9183,17152,39,-21],[9219,17133,33,-18],[9250,17116,28,-15],[9276,17103,23,-13],[9296,17091,18,-10],[9312,17083,13,-7],[9322,17077,8,-4],[9327,17075,3,-1],[9327,17075,-3,1],[9322,17077,-8,4],[9312,17083,-13,7],[9296,17091,-18,10],[9276,17103,-23,13],[9250,17116,-28,15],[9219,17133,-33,18],[9183,17152,-39,21],[9142,17174,-44,23],[9096,17199,-49,26],[9045,17226,-54,28],[8988,17255,-59,31],[8927,17287,-64,33],[8860,17322,-69,35],[8788,17358,-74,38],[8712,17397,-79,40],[8630,17437,-84,42],[8543,17480,-89,44],[8451,17525,-94,45],[8354,17571,-99,47],[8252,17619,-104,49],[8146,17669,-109,50],[8034,17720,-114,52],[7918,17772,-119,53],[7796,17826,-124,54],[7670,17880,-129,55],[7539,17936,-133,56],[7404,17992,-138,57],[7263,18049,-143,57],[7118,18107,-147,58],[6969,18165,-152,58],[6815,18223,-156,58],[6657,18282,-161,58],[6494,18340,-165,58],[6327,18399,-169,58],[6156,18457,-173,58],[5980,18514,-177,57],[5801,18571,-181,57],[5618,18627,-185,56],[5430,18683,-189,55],[5239,18737,-193,54],[5045,18791,-196,53],[4847,18843,-200,51],[4645,18893,-203,50],[4441,18942,-206,48],[4233,18990,-209,47],[4022,19036,-212,45],[3808,19080,-215,43],[3591,19122,-218,41],[3372,19162,-220,39],[3151,19199,-223,37],[2927,19235,-225,34],[2701,19268,-227,32],[2473,19298,-229,29],[2243,19326,-231,27],[2011,19352,-232,24],[1778,19375,-234,21],[1544,19395,-235,19],[1308,19412,-236,16],[1072,19426,-237,13],[834,19438,-238,10],[596,19447,-238,7],[358,19453,-239,4],[119,19456,-239,1]],"r":4864,"x":57856,"y":46694},"catch":[5632,186163],"cell":[2,2],"cols":160,"cups":[[11776,47923],[20992,31949],[31232,54682]],"displays":[[8,8,136,56],[104,440,232,488]],"drawer":[35840,82944],"flippers":[{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":10968,"name":"left","px":28160,"py":182477,"rb":3738,"rest":86,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":10968,"name":"right","px":53760,"py":182477,"rb":3738,"rest":426,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":11359,"name":"top","px":5632,"py":63283,"rb":3738,"rest":73,"rt":2918,"swing":162,"taper":4727,"tcos":16341,"tsin":1182},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":11772,"name":"claw","px":76288,"py":114278,"rb":3738,"rest":421,"rt":2918,"swing":162,"taper":4561,"tcos":16344,"tsin":1140}],"launch":[[77824,184320],[78848,132096],[78848,76800],[77824,46080],[77824,29491],[75264,17203],[69120,9216],[60928,6144],[59392,9216]],"mice":[175,197,219],"name":"ESCAPEMENT","normals":[[16384,0],[16305,1606],[16069,3196],[15679,4756],[15137,6270],[14449,7723],[13623,9102],[12665,10394],[11585,11585],[10394,12665],[9102,13623],[7723,14449],[6270,15137],[4756,15679],[3196,16069],[1606,16305],[0,16384],[-1606,16305],[-3196,16069],[-4756,15679],[-6270,15137],[-7723,14449],[-9102,13623],[-10394,12665],[-11585,11585],[-12665,10394],[-13623,9102],[-14449,7723],[-15137,6270],[-15679,4756],[-16069,3196],[-16305,1606],[-16384,0],[-16305,-1606],[-16069,-3196],[-15679,-4756],[-15137,-6270],[-14449,-7723],[-13623,-9102],[-12665,-10394],[-11585,-11585],[-10394,-12665],[-9102,-13623],[-7723,-14449],[-6270,-15137],[-4756,-15679],[-3196,-16069],[-1606,-16305],[0,-16384],[1606,-16305],[3196,-16069],[4756,-15679],[6270,-15137],[7723,-14449],[9102,-13623],[10394,-12665],[11585,-11585],[12665,-10394],[13623,-9102],[14449,-7723],[15137,-6270],[15679,-4756],[16069,-3196],[16305,-1606]],"patches":[{"blob":"patch:latch","ch":13,"cw":13,"cx0":9,"cy0":237,"kind":"gate","name":"latch"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":79,"kind":"drop","name":"mouse 0"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":90,"kind":"drop","name":"mouse 1"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":101,"kind":"drop","name":"mouse 2"}],"piece_first":{"left":6,"right":17,"siding":0,"up":3},"piece_last":{"left":16,"right":29,"siding":2,"up":5},"reg_cell":4,"reg_cols":80,"reg_rows":160,"regions":{"BIRD":28,"BOARD":16,"BODY":26,"BOX":14,"BUMPER1":2,"BUMPER2":3,"BUMPER3":4,"CLOCK":15,"DRAIN":25,"KEY0":5,"KEY1":6,"KEY2":7,"KEY3":8,"KEY4":9,"KEY5":10,"LAST_EDGE":25,"LAST_WALL":16,"LEVER0":11,"LEVER1":12,"LEVER2":13,"NONE":0,"OUTLANE":19,"RAMP":20,"ROUND":22,"RUN":23,"SIDING":21,"SLING_L":1,"SLING_R":255,"SPIN":17,"STANDUP1":5,"STANDUP4":16,"SWEEP":29,"VANE":18,"WELL":24,"WHEEL0":26,"WHEEL1":27},"rows":320,"segs":[{"bck":4,"fwd":0,"len":6476,"piece":"siding","ux":-5181,"uy":-15543,"x":52736,"y":97075},{"bck":0,"fwd":0,"len":6656,"piece":"siding","ux":-6302,"uy":-15124,"x":50688,"y":90931},{"bck":0,"fwd":1,"len":5285,"piece":"siding","ux":-9523,"uy":-13332,"x":48128,"y":84787},{"bck":4,"fwd":0,"len":14134,"piece":"up","ux":-297,"uy":-16381,"x":48896,"y":115507},{"bck":0,"fwd":0,"len":11718,"piece":"up","ux":-1432,"uy":-16321,"x":48640,"y":101376},{"bck":0,"fwd":1,"len":9565,"piece":"up","ux":-4385,"uy":-15786,"x":47616,"y":89702},{"bck":5,"fwd":0,"len":8434,"piece":"left","ux":-7957,"uy":-14322,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":9252,"piece":"left","ux":-14506,"uy":-7616,"x":40960,"y":73114},{"bck":0,"fwd":0,"len":8215,"piece":"left","ux":-16338,"uy":-1225,"x":32768,"y":68813},{"bck":0,"fwd":8,"len":3078,"piece":"left","ux":-16125,"uy":2902,"x":24576,"y":68198},{"bck":8,"fwd":0,"len":7327,"piece":"left","ux":-16125,"uy":2902,"x":21547,"y":68744},{"bck":0,"fwd":0,"len":8060,"piece":"left","ux":-14570,"uy":7493,"x":14336,"y":70042},{"bck":0,"fwd":0,"len":7062,"piece":"left","ux":-4751,"uy":15680,"x":7168,"y":73728},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":80486},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":105370},{"bck":0,"fwd":0,"len":11197,"piece":"left","ux":10489,"uy":12587,"x":5120,"y":130253},{"bck":0,"fwd":2,"len":11866,"piece":"left","ux":7776,"uy":14421,"x":12288,"y":138854},{"bck":5,"fwd":0,"len":7805,"piece":"right","ux":5374,"uy":-15478,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":7609,"piece":"right","ux":14333,"uy":-7938,"x":47616,"y":73114},{"bck":0,"fwd":0,"len":12932,"piece":"right","ux":16217,"uy":-2335,"x":54272,"y":69427},{"bck":0,"fwd":9,"len":4145,"piece":"right","ux":14049,"uy":-8429,"x":67072,"y":67584},{"bck":9,"fwd":0,"len":4215,"piece":"right","ux":14049,"uy":-8429,"x":70626,"y":65452},{"bck":0,"fwd":0,"len":7533,"piece":"right","ux":7238,"uy":-14699,"x":74240,"y":63283},{"bck":0,"fwd":0,"len":10448,"piece":"right","ux":401,"uy":-16379,"x":77568,"y":56525},{"bck":0,"fwd":0,"len":16589,"piece":"right","ux":0,"uy":-16384,"x":77824,"y":46080},{"bck":0,"fwd":0,"len":12552,"piece":"right","ux":-3342,"uy":-16040,"x":77824,"y":29491},{"bck":0,"fwd":0,"len":10077,"piece":"right","ux":-9990,"uy":-12986,"x":75264,"y":17203},{"bck":0,"fwd":0,"len":8749,"piece":"right","ux":-15341,"uy":-5753,"x":69120,"y":9216},{"bck":0,"fwd":0,"len":8709,"piece":"right","ux":-16374,"uy":578,"x":60928,"y":6144},{"bck":0,"fwd":3,"len":9399,"piece":"right","ux":-14280,"uy":8032,"x":52224,"y":6451}],"under":[[6144,73114],[7680,80486],[17920,72499],[16896,61440],[5632,54682],[5120,54682]],"up_out":[45312,12595],"wait":[77824,184320],"wheels":[{"r":6400,"spin":190,"x":23552,"y":160973},{"r":5888,"spin":-190,"x":62976,"y":153600}],"world":[320,640]},"tablebin":"eNrt3Yl3G8d9B/C15bRunbhO78r2/wLwwEHi4gnwACmCJA5ekHiBIkhAsiwrskjqtixHsewcdvVsSWliPz3JFvUix21dx8lLHNdtk6gv8lXJcfISx3VbW2pn9pzZnd2d3Z0FtxK+7+XFFMkfPvwNsLPYYxCPW0tLSE4YTUtLq5yInGhMjPTriTYp7R1iOuV0dXXLSYqxyIvHQlaA+r52rQ/l2fbFW3WALSRgVA1M6LePyLPui4cpgLoNNPKReDZ80VCILCQ2kNpHevLZ8qEvEV2gpoF6PlL7ks58sZAFoI5P2z4yL2XDF28N6gKt+giji+pStnzxkG2grk+H12PLFw0Gg7RAQ58pz54v3kIBNPRRtI/n2fTFgrpAvQZiPtXwknk9PbZ98UhQJTRtIMlnzrPri4cD1EB6n5Zn2xcLBgJmQKSBnCpmvJ4eh754NBDQFWJATjeiz4hn3xdvMQDKI8yZBGkfkdcTsw8MBTRCVQM5mqh5KZTnxAefgkZAjjY4D9X19jrwxSOBgCjUAjkrQXwqniMf2Mhohfq8Isg2ENL3SLzeXqc+cYQ1QM3DT05NTRUl37bp6ekZslDD6405AkYDchAg/sATE5MgIlDigczOqoFanVOfsJFRtRB71PHxCR6o8c3Ozs7NYT+a0uoc+8SNDNpC9CHHxo19c/PoTxN4vVGHPmSEhRaiOhAEqPgUHogG2NvL0BdvbcaEyKMVCjS+UgkHYrq+Pse+eLgZESoPlS8UMKAwwNLwIrxSaQEB4rr+/ohjYCLQ1NSs5eUVoJ5P4i0gQAQHdCx87dGmJlGoPEwuLwClBkoDrAyv3D7AW9iuBgo4kNaIU19HZ3MTL2xGeDktEPWpedtxoKzr72+JRB0Ob1cy0CREfohsTgUk+TDe9kX5lxEcSLjVoa8tlWpR80BEIQYUfSoerwORfx3l9QfDrc4GuCuVSuC+0awaqDQQbR/OWywTfc2BsKMGtoH9yY5AM9q+0VFZiAFln4on6MplbQPT6XRDQ1PYia8zlepuaw0iL45RPkoLBaA4wNLwijypeWU+mA/YBkB8IAG7OLjXkUp2tkVbQsq2ZWQEE/IthA1EfKB9aPME3dKSXEK0ST5fY4wepElXR1ss0oLwYBChAhR9CE/WLfGRagwo4X0+fyu9xyTDI7hQGGM4wooPjK7UPES3tMxpgT4xQdsgFY+PQhRbKAFRnqgTbXz0fRWOTYalyEQJiPhEngpn5FucFuLYl4FBjZIQAqGP5yE6iVaBQX2DfITmzU0rmZlzykONAhEIAXBisrhtZhbyoA7BVeRIdQalQF55BuFNz5W22/cNgWRUSEEIgOPQNwd5vE5Fq1RBCL5qCdVNz5QWy0uqR/3VR7/+zW9/9/Hv6XxSUCQgZnOF8Sn414P6SyitikTrq85uxXwLS+A3sMe8/qHk++Q/rfgwJyCOZguT/F8v0qqEaHyV6a3b0O6V+Sck8ogf/Mc1AIQ+wPv0v/7b2LeFEMU5UigtKS4fIRrf1q1FxDdX8al970Pgrz76zW8//j3k/Y91n/RQAwP9yXBTQ4NfjJFP/mXMt6j+MY577z0I/BD6PoG8zz4z9A0Swm/H0un+vt5kRzQM9nUaGxtg/IQY+WYrmj+De+edd98Fwmsf/vp3n3wKdJ9/fuMGrU/axILZPt0PdD3JrvZYazgI98YaG0Wkymng217Vtpm7evUqIL73/rWPPv4U6G7cuHnzppkPmd3Tgq2/D+hSSbAnEY+2hkNACHcYG1Gk6CT4+Hd807PLpKcB90s+V6++e+3Tz2/e/F8+Rj4VjcdBHeR1d0JfpAUCBaFARJEa36TAW6gSn6bcv/O5cuXnb7/2/cuXv8eHMwWmMRzUQV5XZ3tbPBZphUBeiBIbMZ7iGyrAPe4lnZcRd+XKlV/84uc/+7e333zjtb9/9fuvvHL58mVDXxq1KTqe1wF9UR6IChVjI2k7kJsuVfVe5hzAAd2/vv3WT374+mv/AISASOGTcUAn8lCfBIRCjEjyJaORJl0f9zOg+5e333rzxz964/XX/hEIXzWZQUQbjxN0CC+RQIGSUCQ2NRK2o4PJWDQaDfv1fBzk/fNPoe8H/wSBZjMcruObl0qC0UV9YIThVRY8EBUSfB2JOPBFI816Psh766c/+fGPfviD1yGQMwf2ITqEJ/lQoCJsRnmKLyH4otGWBrKP4wDvTeh7AwApdrEwHRzbJD+6qI8f4bAwxoiQ7EtExQT8ZB/HST66fUBRJzcP8qCvXfDFoE8CSi0M4DzMF5OArY06PmuRdThP8amBotDUF42G/Ax8nJon+dqgLy77VECOwidtahy+SZJ0OE/yqYGCUGc/rSEmvUCkFsI9NKfv4lQ8og8H6u1H+vwR3BeBe2iO32ZqeZhPA9Tdz/X5/GHMB3aAggzepws8aXT59sk+voHyCIfVp5xUPp+vKYI1sJVjEYWn65OBnLHP5w/JOo5dMB4/vLxPGmAZaPg+RtzgNbaytcnnxU19LRyNz+fn3MhjR48ePXLkyOHDhw8dOnTw4MEDB/bv37+2tra6urqysrJv375Hzd4HEqY0+qMFFDH2mb9P1fisHC2gCs/T+gCQ5n20ymftaAF1ZJ4M5Cjf56t81o4WWIvko/lZHZ/FowXuheyzerSg1j6rRwtq7bN6tADNc6fP/t13X3TXZ/logZJnTz135jsvnjvvqs/y0QI53/zWM6dOf/fchZdedtNn+WiBnKe//vVvnjr38vr6JTd9Vo4W4LPgUyBPX9oB4qqP+miBehaEvqd2uO+jO1qgnQVr5aM7WqCdBWvnozhaQJgFa+kzC2EW/MxLPsIseMNLPtIs6CUfaRb0ko8wC77iJR9hFnzVbV/VyvUHhFnQXV9laTt6jaBptLOgq77qAh/639bOgq76/N1WgZpZ0N3xbe9ZsCzEZ0F3ff5kartlIBaXX7/tqdSCI6DLvoZkKjXPXwq66EmfrwMeL15YWESuIfOUDzYw1WX/3ILr8xtoYLKjNYCe4/SUrwG0ry3aoj5P4hmfj+vubItFwpxnfY5S99V9dV/dV/fVfXZ9J3ey8w0x9p188skTx/Y+/NBDO5nwrl9/P8PUd+KrTxw7vLr3kd0PM9HBfJBh6OOOHzt6aG3f3j2sdNevj43lh+z6TmtPFh09fHD/6j5mOsAbm5wYsuE7zYflySKybmxsvDiVseg7LeUMw5NFZB3IVHGrBd9pNGfOvXxxfZ0p74NruA4MMLXvNJ7JyZl1GJY8eEQb08EBpvJpcJOTxeUKa98vr77z7gdjeKZMfQQbTLlSYd1A/h6M4TzmmzD2kW0gcxWXfECYQwd4Wtd3Whc3Obmt4p4PE05WiT4jG7xTe8lVnyIcXyZcUvzc84Y4kAXhvib3fENDGV44Q7jk+dlTzxnZQKYrim/dJR8vnKhqffBCguf1bcKmxQ0f4b6vMuGSdnghwd/q40AWKzXyDZEuuT8Jkyno8+aUG/42wvfkk/y9mbrCYgX3rdfYJ90+pCMUNi0b6FPucCIKSxXP+EjC6YprPsJ9kWY+lXBiYqaxqgGy8hFuPDT3AeGQIJyYjMLl1Fqbqi410KaPF04Uo/J6kq3Nvg31aYEDfdEIloDPU750LKJO0OchX3uEkKCfMZDg81P5eqIRYkJ+txtI9nGmoysl3HAJZmN9bRGDfIXZESuSr4HClzTiRVYYHbEi+xrNff1RYx+TI1Z6voC5LxGJmAA593wpnVtCFV6XCY/l8QOtL23m64vWCkf0DZj54rWyUUwgBF9n7XB2fL3R2uEs+Ti9iYNzNdSvD464W8C5HbWuN9mg60v3J6M1xal8A/09qWSyQ8fHLzUSqykO86V7U8Jyso06t8TzS41Ea2hDfELrhHTq+Dh+qZFa4iSf3DohAVbntxgEPut7MF0ymfKQDzzrVTp0gK3VmoLLhW5ztJSXNj0aXrLNsm9KTtHZUl6EaHidCQu+KVWKpKW82Arb6HxTxBRLmqW8GAO7Ema+KYOUXHldYe1rH9D1TZml5NbrXmlf5yDx/PT45NQULc+N7ZLk6xkknt+H68yZZbLk5naTXym9b4B8fQS/zpyBbKqYiEdj0SZXt+u96UHs+pLKS8qB4ExmJE+CTRbHE8oHQsXEtVjc8eHXD1XPnzt/AfvW6CTeMrC3EFMn0ggXoSMUH4ebbpN/seJbfgFe63AR+1ZmTGhZMRHTymKxaDwYikaCTY2E66XzY5PFmfkFw3+x5HuevzH2kupb6TgJFou3f/ssvD7iwqWdQXRZW+T5mxsvzm1HZhbtv5gmM4T4hBtjd+C+pLpjscTZF3a2Jp9+5sCB1dW1tdWv7N61O0QqnRkeLZaXkZllSPwX+nuc8vncSEb2CRfG4T6M13kGntE8e/bhnTuPP35wTcjK3j279c6zlNG18vgdz1FseUlTHsyQgS8pPMkS3z7znYuh4ydP7F/lTXsfOXTkgOhbJR+7Es78aHxbLPgEXssg2cevExmPn4Bngc8eOLB310OPH1N6tnZY8q2t6J+natD4Bqh9gi4fjOmML//mLXHia0eFlq09uucg0rOVQ8J/G59Hc+ATdLlQeFD2CRc+7kDfvB174jHJtPLoqlnP1L6MX+MbrND5xO6FQjHl9XuEv/BxJ/Lmrevxx7Q9oz8Pad+X5ZelHwuFwgOKr3Hfnt27dj2E/tyxo0rPrM1M0LeF4PNR+YZHsrB5oVAUnT9ePP/SxYv4eYwjsGd2Zk5HPp4EPyFSah9h/nAWwubFygYm3d/bFQ0r7SPMHxvq6+3p7oAfsTmA+vDtCwNfA8FHuYFJdrbHIy34/gFL38jwcCZD9FUqy8vUewhu+YRV0Zsa0bVW+eOd6X58ifuN9DWrFuMU1vTss+1TzR9OeaNqnggsWwBiPvX8wbp9NhqI+QjzB9v2WW/gtzIm8wfT9llu4DPPnnp2iPn8od8+iw38Bn8V4jDr+UO/fRYb+DS/nNELjLcvRu2z1sCnhOWMGPuG4Cr8zYa+Prg0f5XO99QOxj5hgftmMo8H9gnr32+QT1ng3s63DXys5g9pgXt731b7Tu5kPn8IC9zb/baSk/ztYCvy/MFfxrKL80yE8UXWt9izd88j3uGpt3/w9v3dHuKpt38eOf+m+/qt+25Fn7L985xPtf3z6Phu8axPu/3zYP/q2z+GvkrZwz5++TX7a1+5vv1bcLb2levbv2zJY8CvweUAjqQl35ZZr3XwiePHjivnP7YMl7wG/Cp6fHyL3EC7y5sxj3gHl+QTG7i4tLzsKZ9wjxm6mfZ50pfmPyUkFCCer/eALyJ+NL3d5c1c9ontI32QyQbzBF/EYzyVrzfsMZ7K57XuqX0NTUFv8TjNPbYNzV7a/+MI9wDXfXVf7Xl1n51kMhlP+4SP1oYfu+xJ3zCSuo+lz/J1tm7zcJ/162xr6hOvs10se9THX2e7WC6XvcPDfIPwU8DL5Q0G6vv4T8blfUue9AkfjQuvEVj2Ck/l6+/vTy9Vq1WfN33coHTHild4Kp98RNorvozHfV7rn5o373Ff1Vu+0RGcN+Lzli+bzWLEUW/5snwQobd8WTkSccZLviya0ZERYFz2kC+ryigg+jzsA8Kch3xZQore8ZF42YpnfERe3ucVH5GXnfO2L1f1io/cvoLPIz4yL7voEZ8OL+fzhk+Hlx33uG/JwFfdeF7ep+urLpXm5zeYh81tmG+wDHQwteDldX0Vkm9gIN2XnJfjtq4AkqMbXsHX39fTDVIjYaGgD5wj+rhUt5AaCAtS8qZzG7JF6e6ukbCAJGcyt2FbvJoIC3hyxnObaousFbrMA2OcM5rbNDOGu8ICIThw3MTnprBATj6X053biDOuS8KCXvKKMO+j8LkiLBhEARbpfOyFhYIZMEea2wz2qFgKC2bJCy0kDa/+Hh8rYYEiPDA3b8nHSFigCwDmqxZ9DIQF6uTzUz7LPqfCgpVU7fgIwgVXdIWiz55PLVygPU88ms1b4I1VbftQYWlxaZlyPabM8GiO3jfvc+BThC2NDX4/3a/wy31lKXkTPmc+UdgZp7qRl4+w7CodcWzJsQ8KuzriEZobeREfJA7nbL44rB4x6GxPUN3Ii/vMiXovDlePaKjWTTYizvk2wKddeHpoJG/txVFjnw5R/8VRex8kjuZpXxwb4lMTDV4cG+UDyciz35zPiz55yz3h2yifGVAglj3sg0Sft30Ddd8t7cM/rae2Pipgg8d9Ld729SSCXvalEolE2O9ZXzIBE/F70zcg8BKJWMPG+IyBA90JKfEmD/oUHkhzLVn1EPOXfOr1btV69dRTD6ts2rSJbbVNbCo+ACKVc17wAT6bWNV7QF1vk8frsfl7H2A8HnJBNk8X8IRhGLbVvJ4777zT9Gf+RBv9anfaqMgZl6MoiJQ0/Fvp69H1zqDgfSAM6913n+WC5HJ3wdiqRxqPu8TYqsfplrvrLlv1NLnd6nGqen8qx2FBzqjegzBWCiLP5wfloMUsVURfHw8apV6v5vU4RuWU7Qubcuj2iqbaX4mhqactqf1xi/X0cgeIYb17QajnozvuMKx3rxTKFivVCLkXCX05k1rSV5TlKIrR1zMspvo3Z+W0/2i/HvlB2O5jsi7ohXpfFlKTetztNyDuvun5Cz71erdqvXrczxe+wLgcueCXQJjU+yLMl8Q4qncPzBfReo589+D1nPbvHrke+Qf/XIpxvT8AkXyGP2i5nkm8Xo8yzOrdLfzfH4IwKXf33azr3X071gMVmQzvH4GwfN7dbvX+GKRez0nB+q5MPf+vcz/TYkLYVmNW8H62Be+/n21BS/U282FVb7McJvU2b7ZakLrcZqq/mKOvt9nO8/nPhFiupxev17M3vnbqMdp0MC4nVqzPFvXUcxvmr4XU692i9bydv7nNUkL/+FIJ+wL5soR+VSohX86jXyVTyI8lk0llERHwBUf8Yhn7Dod9Ab6U/+sF8L8Xz3HcufMXuAsvvXxxff3SpR0GgZ9IDj/1G36y9r69HLcCfv//AASHyPU=","K":{"RATE":140,"G":4,"DRAG_SH":11,"VMAX":1568,"SUB_V":1930,"E_WALL":115,"E_RUBBER":115,"E_KICK":128,"E_FLIP":90,"SKIN":24,"FLIP_REST":128,"FRIC_N":1,"KICK_MIN":33,"BUMP_V":512,"SLING_MIN":37,"SLING_V":256,"REST_V":33,"CREEP_V":52,"PUSH_SH":7,"PUSH_MAX":20,"SWING":[162,162,162,162],"W_UP":18,"ACC_UP":18,"W_DN":7,"ACC_DN":2,"CAP0":0,"CAP_U1":2048,"CAP_K1":58,"CAP_K2":141,"WCAP_K":17,"WCAP_MIN":4,"W_SOFT":1,"ACC_UP2":18,"K_W":402,"FBOX":17408,"FBOX_FIT":1,"FBOX_PAD":5632,"CAP_SCALE":0,"NUDGE":147,"NUDGE_COOL":40,"TILT_ADD":420,"TILT_MAX":1000,"SERVE_T":98,"STEPS":4,"TENTH":14,"BIRD_E":166,"BIRD_V":400,"E_WHEEL":115,"WHEEL_MIN":73,"WHEEL_KICK":110,"WHEEL_GRIP":90,"E_BOB":128,"BOB_MIN":37,"RAIL_G":5898,"RAMP_MIN":219,"SIDING_MIN":110,"VANE_MIN":146,"ROUND_MIN":73,"TRAP_VY":55,"PULL_MAX":126,"PULL_K":201,"LAUNCH_V":48,"LAUNCH_VY":329,"DRAWER_V":421,"POPUP_V":37,"SPRING_V":951,"CATCH_SAVE":77,"CATCH_BACK":126,"HOLD_BOX":336,"HOLD_WAKE":168,"HOLD_MIDNIGHT":420,"HOLD_RUNS":490,"HOLD_MISSED":187,"HOLD_TILT":234,"REWIND":161,"JUMP":6272,"STILL_T":15,"STILL_V":32,"SHAKE_VX":110,"SHAKE_VY":366,"SONG_T":300,"BIRD_T":200,"SAVE_MORE":50,"MICE_T":200,"HUNT_T":90,"STROKE_T":4,"HOOT_T":6,"BOARD_T":3,"LAUNCH_LEGS":[[51,20,-1024],[55,0,-1005],[30,-34,-1024],[17,0,-976],[12,-213,-1024],[10,-614,-799],[9,-910,-341],[3,-512,1024]],"UNDER_LEGS":[[27,57,273],[47,218,-170],[41,-25,-270],[47,-240,-144],[2,-256,0]],"WHEEL_V":[347,-347],"SEG_G":[-22,-21,-19,-23,-23,-22,-20,-11,-2,4,4,11,22,23,23,18,20,-22,-11,-3,-12,-12,-21,-23,-23,-23,-18,-8,2,11],"NIGHTS":[[4,3,1,3,2,100,150,0,1,3,450,234],[5,3,1,3,3,80,130,0,1,3,400,253],[6,3,2,4,4,60,110,180,2,3,350,275],[6,3,2,4,4,40,90,120,2,3,300,302],[6,3,2,5,4,40,70,120,2,2,250,334],[6,3,2,5,4,40,60,120,2,2,250,360]]},"TAB":{"SIN":[0,101,201,302,402,503,603,704,804,904,1005,1105,1205,1306,1406,1506,1606,1706,1806,1906,2006,2105,2205,2305,2404,2503,2603,2702,2801,2900,2999,3098,3196,3295,3393,3492,3590,3688,3786,3883,3981,4078,4176,4273,4370,4467,4563,4660,4756,4852,4948,5044,5139,5235,5330,5425,5520,5614,5708,5803,5897,5990,6084,6177,6270,6363,6455,6547,6639,6731,6823,6914,7005,7096,7186,7276,7366,7456,7545,7635,7723,7812,7900,7988,8076,8163,8250,8337,8423,8509,8595,8680,8765,8850,8935,9019,9102,9186,9269,9352,9434,9516,9598,9679,9760,9841,9921,10001,10080,10159,10238,10316,10394,10471,10549,10625,10702,10778,10853,10928,11003,11077,11151,11224,11297,11370,11442,11514,11585,11656,11727,11797,11866,11935,12004,12072,12140,12207,12274,12340,12406,12472,12537,12601,12665,12729,12792,12854,12916,12978,13039,13100,13160,13219,13279,13337,13395,13453,13510,13567,13623,13678,13733,13788,13842,13896,13949,14001,14053,14104,14155,14206,14256,14305,14354,14402,14449,14497,14543,14589,14635,14680,14724,14768,14811,14854,14896,14937,14978,15019,15059,15098,15137,15175,15213,15250,15286,15322,15357,15392,15426,15460,15493,15525,15557,15588,15619,15649,15679,15707,15736,15763,15791,15817,15843,15868,15893,15917,15941,15964,15986,16008,16029,16049,16069,16088,16107,16125,16143,16160,16176,16192,16207,16221,16235,16248,16261,16273,16284,16295,16305,16315,16324,16332,16340,16347,16353,16359,16364,16369,16373,16376,16379,16381,16383,16384,16384,16384,16383,16381,16379,16376,16373,16369,16364,16359,16353,16347,16340,16332,16324,16315,16305,16295,16284,16273,16261,16248,16235,16221,16207,16192,16176,16160,16143,16125,16107,16088,16069,16049,16029,16008,15986,15964,15941,15917,15893,15868,15843,15817,15791,15763,15736,15707,15679,15649,15619,15588,15557,15525,15493,15460,15426,15392,15357,15322,15286,15250,15213,15175,15137,15098,15059,15019,14978,14937,14896,14854,14811,14768,14724,14680,14635,14589,14543,14497,14449,14402,14354,14305,14256,14206,14155,14104,14053,14001,13949,13896,13842,13788,13733,13678,13623,13567,13510,13453,13395,13337,13279,13219,13160,13100,13039,12978,12916,12854,12792,12729,12665,12601,12537,12472,12406,12340,12274,12207,12140,12072,12004,11935,11866,11797,11727,11656,11585,11514,11442,11370,11297,11224,11151,11077,11003,10928,10853,10778,10702,10625,10549,10471,10394,10316,10238,10159,10080,10001,9921,9841,9760,9679,9598,9516,9434,9352,9269,9186,9102,9019,8935,8850,8765,8680,8595,8509,8423,8337,8250,8163,8076,7988,7900,7812,7723,7635,7545,7456,7366,7276,7186,7096,7005,6914,6823,6731,6639,6547,6455,6363,6270,6177,6084,5990,5897,5803,5708,5614,5520,5425,5330,5235,5139,5044,4948,4852,4756,4660,4563,4467,4370,4273,4176,4078,3981,3883,3786,3688,3590,3492,3393,3295,3196,3098,2999,2900,2801,2702,2603,2503,2404,2305,2205,2105,2006,1906,1806,1706,1606,1506,1406,1306,1205,1105,1005,904,804,704,603,503,402,302,201,101,0,-101,-201,-302,-402,-503,-603,-704,-804,-904,-1005,-1105,-1205,-1306,-1406,-1506,-1606,-1706,-1806,-1906,-2006,-2105,-2205,-2305,-2404,-2503,-2603,-2702,-2801,-2900,-2999,-3098,-3196,-3295,-3393,-3492,-3590,-3688,-3786,-3883,-3981,-4078,-4176,-4273,-4370,-4467,-4563,-4660,-4756,-4852,-4948,-5044,-5139,-5235,-5330,-5425,-5520,-5614,-5708,-5803,-5897,-5990,-6084,-6177,-6270,-6363,-6455,-6547,-6639,-6731,-6823,-6914,-7005,-7096,-7186,-7276,-7366,-7456,-7545,-7635,-7723,-7812,-7900,-7988,-8076,-8163,-8250,-8337,-8423,-8509,-8595,-8680,-8765,-8850,-8935,-9019,-9102,-9186,-9269,-9352,-9434,-9516,-9598,-9679,-9760,-9841,-9921,-10001,-10080,-10159,-10238,-10316,-10394,-10471,-10549,-10625,-10702,-10778,-10853,-10928,-11003,-11077,-11151,-11224,-11297,-11370,-11442,-11514,-11585,-11656,-11727,-11797,-11866,-11935,-12004,-12072,-12140,-12207,-12274,-12340,-12406,-12472,-12537,-12601,-12665,-12729,-12792,-12854,-12916,-12978,-13039,-13100,-13160,-13219,-13279,-13337,-13395,-13453,-13510,-13567,-13623,-13678,-13733,-13788,-13842,-13896,-13949,-14001,-14053,-14104,-14155,-14206,-14256,-14305,-14354,-14402,-14449,-14497,-14543,-14589,-14635,-14680,-14724,-14768,-14811,-14854,-14896,-14937,-14978,-15019,-15059,-15098,-15137,-15175,-15213,-15250,-15286,-15322,-15357,-15392,-15426,-15460,-15493,-15525,-15557,-15588,-15619,-15649,-15679,-15707,-15736,-15763,-15791,-15817,-15843,-15868,-15893,-15917,-15941,-15964,-15986,-16008,-16029,-16049,-16069,-16088,-16107,-16125,-16143,-16160,-16176,-16192,-16207,-16221,-16235,-16248,-16261,-16273,-16284,-16295,-16305,-16315,-16324,-16332,-16340,-16347,-16353,-16359,-16364,-16369,-16373,-16376,-16379,-16381,-16383,-16384,-16384,-16384,-16383,-16381,-16379,-16376,-16373,-16369,-16364,-16359,-16353,-16347,-16340,-16332,-16324,-16315,-16305,-16295,-16284,-16273,-16261,-16248,-16235,-16221,-16207,-16192,-16176,-16160,-16143,-16125,-16107,-16088,-16069,-16049,-16029,-16008,-15986,-15964,-15941,-15917,-15893,-15868,-15843,-15817,-15791,-15763,-15736,-15707,-15679,-15649,-15619,-15588,-15557,-15525,-15493,-15460,-15426,-15392,-15357,-15322,-15286,-15250,-15213,-15175,-15137,-15098,-15059,-15019,-14978,-14937,-14896,-14854,-14811,-14768,-14724,-14680,-14635,-14589,-14543,-14497,-14449,-14402,-14354,-14305,-14256,-14206,-14155,-14104,-14053,-14001,-13949,-13896,-13842,-13788,-13733,-13678,-13623,-13567,-13510,-13453,-13395,-13337,-13279,-13219,-13160,-13100,-13039,-12978,-12916,-12854,-12792,-12729,-12665,-12601,-12537,-12472,-12406,-12340,-12274,-12207,-12140,-12072,-12004,-11935,-11866,-11797,-11727,-11656,-11585,-11514,-11442,-11370,-11297,-11224,-11151,-11077,-11003,-10928,-10853,-10778,-10702,-10625,-10549,-10471,-10394,-10316,-10238,-10159,-10080,-10001,-9921,-9841,-9760,-9679,-9598,-9516,-9434,-9352,-9269,-9186,-9102,-9019,-8935,-8850,-8765,-8680,-8595,-8509,-8423,-8337,-8250,-8163,-8076,-7988,-7900,-7812,-7723,-7635,-7545,-7456,-7366,-7276,-7186,-7096,-7005,-6914,-6823,-6731,-6639,-6547,-6455,-6363,-6270,-6177,-6084,-5990,-5897,-5803,-5708,-5614,-5520,-5425,-5330,-5235,-5139,-5044,-4948,-4852,-4756,-4660,-4563,-4467,-4370,-4273,-4176,-4078,-3981,-3883,-3786,-3688,-3590,-3492,-3393,-3295,-3196,-3098,-2999,-2900,-2801,-2702,-2603,-2503,-2404,-2305,-2205,-2105,-2006,-1906,-1806,-1706,-1606,-1506,-1406,-1306,-1205,-1105,-1005,-904,-804,-704,-603,-503,-402,-302,-201,-101],"ATAN":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16,8,5,3,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,16,11,8,6,5,4,3,3,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,16,13,10,8,7,6,5,4,4,3,3,3,2,2,2,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,16,14,11,9,8,7,6,5,5,4,4,4,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,1,1,1,1,1,16,14,12,10,9,8,7,6,6,5,5,4,4,4,3,3,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,2,16,14,13,11,10,9,8,7,7,6,6,5,5,4,4,4,4,3,3,3,3,3,3,3,2,2,2,2,2,2,2,2,16,15,13,12,11,10,9,8,7,7,6,6,5,5,5,4,4,4,4,4,3,3,3,3,3,3,3,3,2,2,2,2,16,15,14,12,11,10,9,9,8,7,7,6,6,6,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,3,3,3,16,15,14,13,12,11,10,9,9,8,7,7,7,6,6,6,5,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,16,15,14,13,12,11,10,10,9,9,8,8,7,7,6,6,6,5,5,5,5,5,4,4,4,4,4,4,3,3,3,3,16,15,14,13,12,12,11,10,10,9,8,8,8,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,4,3,16,15,14,14,13,12,11,11,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,16,15,14,14,13,12,12,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,5,4,4,4,4,16,15,15,14,13,13,12,11,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,6,5,5,5,5,5,5,4,4,16,15,15,14,13,13,12,12,11,10,10,10,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,5,16,15,15,14,14,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,6,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,5,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,16,15,15,14,14,14,13,13,12,12,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,6,6,6,6,6,16,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,7,6,6,6,16,16,15,15,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,6,6,16,16,15,15,14,14,13,13,13,12,12,11,11,11,10,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,16,16,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,16,16,15,15,15,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,12,12,12,12,11,11,11,10,10,10,10,10,9,9,9,9,9,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,9,8,8,8]},"plate":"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","cover":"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","pal":"AAAACAgUDBAgFBwtICg9MT1VSVlxbX2WJC09VWF9gpaussLb3+v3////GAwINSAMXT0Uil0gtoYx265R99uK//fKJAwMTRwUfTUcrlUx34JR+7qOCCAkFEVBNXFpebKeFAwMKBgURSgcZUEojl05YSQEulkI+6Yk/+OGRQgUqhgk911NDBhBGDl9PW2+lsLvGBhNKChpRTGCbT2KnlGKzml1745h/75t/+umHBQxOShRYUFplmllzpp5886e/+/ODBAcGBwoKC01OTlFRUlRVVlhZWlxdXl9hoqOlpqeqqquurq+ysrO29vf7+/v////EAgAHBAEKBgENSAIQSgIUTUMYT0QcUkQglUUkmEYomkYtnUcxoIg244g65ok/6ooaVEkBAQEBAQEBAQE/8JVSSgUSSgU/8JVSSgUSSgUAAAAFBwtFBwtFBwtFBwtAAAAFBwtFBwtFBwtFBwtAAAAFBwtFBwtFBwtFBwt/11JcU0cGDF1/64oNRwMNRwM/85ZOQwQDDEtTSQQ68qeOSQMcVE9KCQg5751pnktRT0xJBQQuoo148J5slk1slk1fTUcslk1fTUcfTUcfTUcfTUcslk1slk1slk1fTUc//fKKBgMfVUcjmEgmm0k/11JBAgMztvrztvrBAgMBAgMhpqyhpqyhpqyhpqyHElFKF1Vlv/XBAQIBAQIBAQIBAQIBAQIBAQI16pNBAQIBAQIBAQIBAQIBAQIBAQIBAQI99+WBAQIBAQIqnktBAQIBAQIBAQI+++yzp5FVTkUmm0kFCBJQRQUEDUtRSQYQS0U/31dOSQQECBNec7/ec7/ec7/CCAYhpqyBAQIhpqyBAQIFBQYLRgMroItFBQYICAoDBQgpnUtFBQYDBQgQU1pFBQYDBQgICAoICAoICAoFBQYMSAUKBwMSTkUDAwICAgEJBwMBAQEGBAEBAQINSQQKCAQQTUcRTUUTTkYFBAMQTUgBAQECAQECAgIBAQIfVkgvpZFYUUYqpZdBAQIIBwYyqZVxqJV","low":"DAgIHBAMLRwQRS0YWT0cDAwUGBwtLTlNIAwMSRwUFDEtFBQYKCgtQUFBXVlZhoJ5","colours":{"runs":[{"name":"train","start":96,"n":4,"ms":560,"k":4,"at":0,"zone":null,"kind":"cycle"},{"name":"works","start":192,"n":8,"ms":85,"k":16,"at":48,"zone":"top","kind":"cycle"},{"name":"cups","start":200,"n":3,"ms":150,"k":6,"at":432,"zone":"top","kind":"lamp","on":486,"off":495},{"name":"hand","start":203,"n":24,"ms":500,"k":12,"at":504,"zone":"top","kind":"state"},{"name":"chain","start":192,"n":4,"ms":95,"k":4,"at":1368,"zone":"low","kind":"cycle"},{"name":"keys","start":100,"n":6,"ms":330,"k":3,"at":1416,"zone":null,"kind":"lamp","on":1470,"off":1488},{"name":"mouse0","start":106,"n":5,"ms":600,"k":5,"at":1506,"zone":null,"kind":"state"},{"name":"mouse1","start":111,"n":5,"ms":600,"k":5,"at":1581,"zone":null,"kind":"state"},{"name":"mouse2","start":116,"n":5,"ms":600,"k":5,"at":1656,"zone":null,"kind":"state"},{"name":"levers","start":121,"n":3,"ms":700,"k":3,"at":1731,"zone":null,"kind":"lamp","on":1758,"off":1767},{"name":"wish","start":124,"n":3,"ms":260,"k":6,"at":1776,"zone":null,"kind":"lamp","on":1830,"off":1839},{"name":"songs","start":127,"n":3,"ms":420,"k":6,"at":1848,"zone":null,"kind":"lamp","on":1902,"off":1911},{"name":"jobs","start":196,"n":5,"ms":420,"k":6,"at":1920,"zone":"low","kind":"lamp","on":2010,"off":2025,"half":2040},{"name":"dest","start":201,"n":3,"ms":700,"k":3,"at":2055,"zone":"low","kind":"lamp","on":2082,"off":2091},{"name":"back","start":204,"n":3,"ms":300,"k":6,"at":2100,"zone":"low","kind":"lamp","on":2154,"off":2163},{"name":"vane","start":227,"n":5,"ms":70,"k":5,"at":2172,"zone":"top","kind":"cycle"},{"name":"points","start":130,"n":4,"ms":900,"k":2,"at":2247,"zone":null,"kind":"state"},{"name":"trapbox","start":134,"n":3,"ms":1300,"k":2,"at":2271,"zone":null,"kind":"state"},{"name":"trapclaw","start":137,"n":4,"ms":1300,"k":2,"at":2289,"zone":null,"kind":"state"},{"name":"owl","start":141,"n":12,"ms":700,"k":6,"at":2313,"zone":null,"kind":"state"},{"name":"barrel","start":153,"n":5,"ms":150,"k":5,"at":2529,"zone":null,"kind":"cycle"},{"name":"cuckoo","start":232,"n":12,"ms":220,"k":4,"at":2604,"zone":"top","kind":"state"},{"name":"arms","start":158,"n":6,"ms":900,"k":3,"at":2748,"zone":null,"kind":"state"},{"name":"rods","start":164,"n":4,"ms":110,"k":7,"at":2802,"zone":null,"kind":"state"},{"name":"latch","start":207,"n":5,"ms":1500,"k":2,"at":2886,"zone":"low","kind":"state"},{"name":"well","start":212,"n":16,"ms":420,"k":7,"at":2916,"zone":"low","kind":"state"},{"name":"climb","start":168,"n":3,"ms":130,"k":4,"at":3252,"zone":null,"kind":"cycle"},{"name":"rings","start":244,"n":5,"ms":125,"k":16,"at":3288,"zone":"top","kind":"cycle"},{"name":"pendulum","start":171,"n":21,"ms":83,"k":24,"at":3528,"zone":null,"kind":"cycle"},{"name":"clockrim","start":249,"n":7,"ms":70,"k":8,"at":5040,"zone":"top","kind":"cycle"},{"name":"floor","start":228,"n":19,"ms":110,"k":16,"at":5208,"zone":"low","kind":"cycle"},{"name":"fling","start":247,"n":9,"ms":45,"k":24,"at":6120,"zone":"low","kind":"cycle"}],"looks":{"work":{"art":null,"low":null,"runs":{}},"king":{"art":"BAAECAQIDAQMFAgQIAwULRQcQSAkXS0xIBAUSSAodUVFroJx47aW/9KqGAgEPRgEbS0InkUQ0mEU73ko76JZ98KKJAgIWRQIkiQMxj0U710o54pRFAgQJBQYQSQkgllNEAQIJAwMSRgMaSgUlj0ccRgA10EE/3kQ86ZVTQQIwhAQ+0EkFAgUJBQgSSQ1onltEAQMLQQUVQwYhhgYsi0U10kU83Ug/6o9/9+CFAQIMQwQWRwYlj0kzmkx96ZN/9eO","low":"DAQIHAgIMRAISRwMYSgMDAQIGAgQKBQYIAgIURQIHBAUEAgMIBAUMRgYRSAkaTUx","runs":{"train":{"ms":400,"k":4,"at":6768},"works":{"ms":60,"k":16,"at":6816},"hand":{"ms":500,"k":12,"at":7200},"chain":{"ms":67,"k":4,"at":8064},"mouse0":{"ms":600,"k":5,"at":8112},"mouse1":{"ms":600,"k":5,"at":8187},"mouse2":{"ms":600,"k":5,"at":8262},"vane":{"ms":50,"k":5,"at":8337},"points":{"ms":900,"k":2,"at":8412},"trapbox":{"ms":1300,"k":2,"at":8436},"trapclaw":{"ms":1300,"k":2,"at":8454},"owl":{"ms":700,"k":6,"at":8478},"barrel":{"ms":107,"k":5,"at":8694},"cuckoo":{"ms":220,"k":4,"at":8769},"arms":{"ms":900,"k":3,"at":8913},"rods":{"ms":110,"k":7,"at":8967},"latch":{"ms":1500,"k":2,"at":9051},"well":{"ms":420,"k":7,"at":9081},"rings":{"ms":89,"k":16,"at":9417},"pendulum":{"ms":83,"k":24,"at":9657},"clockrim":{"ms":50,"k":8,"at":11169},"floor":{"ms":78,"k":16,"at":11337},"fling":{"ms":32,"k":24,"at":12249}}},"green":{"art":"AAQMBAwgCBQtDCA9FC1NHEFlLV2CQYKqFDFNNWWSTZrCacLzhuv/mv//DBAUHCQkMUU5SWVRaY5tlrKKstuuqvffEBQYJCgoPUVBVWldgpJ9qsKqBCQxDElRIHV5SbKyDBAYFBwgJDExNUlBTWVZLTEtWWlRoq6CuuOyIBggST1BfX11CBxRED2SJHHSWcL/BBQtCCQ9ED1RHFVlNXV1WZaOirqmutu+7/vjCBQcECg1JElRVYJ5hrKivt/C6/vj","low":"CAwUEBQYGCAgJDUxMUU5CBAgECA9HD1dEBQYJCgoDDU9DBgkGC09KEVROV1pUYaK","runs":{"train":{"ms":746,"k":4,"at":12897},"works":{"ms":113,"k":16,"at":12945},"hand":{"ms":500,"k":12,"at":13329},"chain":{"ms":126,"k":4,"at":14193},"mouse0":{"ms":600,"k":5,"at":14241},"mouse1":{"ms":600,"k":5,"at":14316},"mouse2":{"ms":600,"k":5,"at":14391},"vane":{"ms":93,"k":5,"at":14466},"points":{"ms":900,"k":2,"at":14541},"trapbox":{"ms":1300,"k":2,"at":14565},"trapclaw":{"ms":1300,"k":2,"at":14583},"owl":{"ms":700,"k":6,"at":14607},"barrel":{"ms":200,"k":5,"at":14823},"cuckoo":{"ms":220,"k":4,"at":14898},"arms":{"ms":900,"k":3,"at":15042},"rods":{"ms":110,"k":7,"at":15096},"latch":{"ms":1500,"k":2,"at":15180},"well":{"ms":420,"k":7,"at":15210},"rings":{"ms":166,"k":16,"at":15546},"pendulum":{"ms":83,"k":24,"at":15786},"clockrim":{"ms":93,"k":8,"at":17298},"floor":{"ms":146,"k":16,"at":17466},"fling":{"ms":60,"k":24,"at":18378}}},"back":{"art":"DAgYFBAgHBQkJBwxLSg9QTlNVU1ldW2GMS09XVVtioaaurLG49vr9/P/GBQcMSQcVT0keVk1on1JvqZ5286+7+fvIBQcRSAkbTktllVFuoJtzra2IBwtOTVJXVVtlpKmGBQgJBwoPS0xVUFBdV1VVSgYnlko255J49e+ORQgiiQxymVhIBwtOTVJZV11sqq+NShdTT15bVmSinmqppa6vrLO0srf5+Pv+/v/KBxBTUFpeWmSjoKisqrC187j9/P7","low":"FBAcHBQgLSAkPTEtUT0xGBAkJCAxPTVJIBQcQSAkLSg9HBgoMSg9RT1RWVFpeXGO","runs":{"train":{"ms":560,"k":4,"at":19026},"works":{"ms":85,"k":16,"at":19074},"hand":{"ms":500,"k":12,"at":19458},"chain":{"ms":95,"k":4,"at":20322},"mouse0":{"ms":600,"k":5,"at":20370},"mouse1":{"ms":600,"k":5,"at":20445},"mouse2":{"ms":600,"k":5,"at":20520},"vane":{"ms":70,"k":5,"at":20595},"points":{"ms":900,"k":2,"at":20670},"trapbox":{"ms":1300,"k":2,"at":20694},"trapclaw":{"ms":1300,"k":2,"at":20712},"owl":{"ms":700,"k":6,"at":20736},"barrel":{"ms":150,"k":5,"at":20952},"cuckoo":{"ms":220,"k":4,"at":21027},"arms":{"ms":900,"k":3,"at":21171},"rods":{"ms":110,"k":7,"at":21225},"latch":{"ms":1500,"k":2,"at":21309},"well":{"ms":420,"k":7,"at":21339},"rings":{"ms":125,"k":16,"at":21675},"pendulum":{"ms":83,"k":24,"at":21915},"clockrim":{"ms":70,"k":8,"at":23427},"floor":{"ms":110,"k":16,"at":23595},"fling":{"ms":45,"k":24,"at":24507}}},"midnight":{"art":"AAAEAAQIBAQMBAgUCAwcDBAoEBw5LT1hCAwcGCRFUWWOrsbn5/f/+///BAQMCAwYDBQtHCQ9WVVVsqJ94+e+8//7BAQQCAwcDBQtKChFgmlt18a2BAgUCBAkFCBBYYaWBAQMBAgUCAwgDBQxIChBCBAgLSg9tp5l5/O+BAgUDBQtZUVdBAgUCBAkGChRlrrjCBRNECh1IEGeOWXCXYrbhq7vss771+v/////BAggEBxJKD1955Yt/75J/9+C//fO","low":"AAQIBAQQBAgYCBAgDBQoBAQMBAgUCBAkBAQQCAwcCAwcBAQQCAwcDBQoFBw9OUVl","runs":{"train":{"ms":560,"k":4,"at":25155},"works":{"ms":85,"k":16,"at":25203},"hand":{"ms":500,"k":12,"at":25587},"chain":{"ms":95,"k":4,"at":26451},"mouse0":{"ms":600,"k":5,"at":26499},"mouse1":{"ms":600,"k":5,"at":26574},"mouse2":{"ms":600,"k":5,"at":26649},"vane":{"ms":70,"k":5,"at":26724},"points":{"ms":900,"k":2,"at":26799},"trapbox":{"ms":1300,"k":2,"at":26823},"trapclaw":{"ms":1300,"k":2,"at":26841},"owl":{"ms":700,"k":6,"at":26865},"barrel":{"ms":150,"k":5,"at":27081},"cuckoo":{"ms":220,"k":4,"at":27156},"arms":{"ms":900,"k":3,"at":27300},"rods":{"ms":110,"k":7,"at":27354},"latch":{"ms":1500,"k":2,"at":27438},"well":{"ms":420,"k":7,"at":27468},"rings":{"ms":125,"k":16,"at":27804},"pendulum":{"ms":83,"k":24,"at":28044},"clockrim":{"ms":70,"k":8,"at":29556},"floor":{"ms":110,"k":16,"at":29724},"fling":{"ms":45,"k":24,"at":30636}}}},"strike":{"ms":55,"k":19,"at":31284},"rgb":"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"},"flippers":[[{"x":97,"y":583,"w":63,"h":40,"px":"eNrtlcGOgzAMROUTEnFUAQViOFRol0qJ///7qBMKzRFnL3vo3Md5GTvOtn31VwE4EUChmziJivwj82xFM7ODkrPR9n1/7+3EfNMWcHJ2dHcdWmQOHpR2cXfL0rZmv4EugsPeNA9EfQQrG7x3bdv8GEx+XQEIwZju2fxGN6YK4g+XMxxCIBOFp9/ixOSvnr86F+q8AKpuAOClQJUjxAjoegQwCALVGQDaeVJMAQzevVM4CeIY3a7Pr1/3O2QEzOv1KRAEIahzAumBZowSAmUZGCbVQ5AYd4SiDPdOSoHqgzCRJoIDgT8Ek3aZ7Ah0EjCRchdIjEHG+e2PL2lRrrLUyaOACWFQL8NREKrDPxZs8tRJk+y+6CuAMUgK5NZhK1N6k2OpOyGU/mNf/Se9APiM64o="},{"x":97,"y":583,"w":67,"h":32,"px":"eNrtldFugzAMReWnSMRoAkpIyMOERibF+f/v6+wCLWunLoD2MvWK56NzY9mcz6/8RQAsB+AAwaVL3G5Kl5IvOb5njO1glwOWbdueWqZ4oWyWsewghKZBcUG/vZJNTGiGoa51OUcquQ2VFkRVvSNnRcl+mJA0npq6rj40Tpkp+ZWASOv6sxqLBXEDYWYlQ+T0KisIXiu9PadA4NhRFY8UvE3p+awBYozCCaNSP9jIl/MwACbGTnysW4S+20yVIvy2cLOQtaTcPQax75NLA+RsLoiQrK+amq0oPpHJPwHcTDg8MSWUBUQBtp0SaSY+zHEXnYLinm0WUCBiIeVsMAeOmxGhaA4fydeP4p/nC2+gdKU="},{"x":97,"y":583,"w":69,"h":23,"px":"eNrt1NEKgyAUgGG8knU0ULMsr2I16Pj+z9fMkSs3IYJdDPoO4U38iEbzfPktQsyCBGcbrdswp4KNc5YHNjgT9PtgXGtdab6VBtvQazI94/exNJRiPCP0undwJJ8R31B9LyWwFX/Numww21nbIslEhCjYQR02SWR0wColpbiDx8IThkGcPaA4pQeLCCAfYijgEEqpv7D0UGrEFooIhpsfGsck0N9R+eWSx7xpr85/M4TEt0qyd/0T/toTI9ZJFg=="},{"x":97,"y":575,"w":68,"h":30,"px":"eNrt0l0PgiAUgOFx1eDgmpgKdtFc0gb8/99XB9Ayx/yqS9/7h3NAn8+jo79FMOk7k93WxRqnJNlp3RXLMN7YaoWtx3OR8izEY8yaBasmYyMePACwLnWXsHPKfmYP/mSl1ImrEJWw3x68V+hlbarEFjX6bFb7+Thee5/8JLgFz8qyvJQBJ72e8T6JW/gjimKK4/v1fvZTSodHFG0rxG2sgdHgzZIfn5Hn7M1ZR3XwZN0fqR3wSyFEfmfR026TD29qLYB45B3DKN3sQ5W1Cn7wcRPdt9P3/7oxv/ijv/YCHoURcw=="},{"x":97,"y":567,"w":64,"h":38,"px":"eNrt1cGOgyAQgOFwabPMkEasCPbUrGwCvP/zuYBobU8DPbZz//x1iLos3/msYYy9gS8mBOParsBGHUK4TcGrlnLGNyEQvWdNZUwYEbxlVQt7lJPms1Y1OG5sinjTXo+KNeKoLV3veNearPPGVnzQjqYf6y4aAAy1fcRY0jBbWvupvKWTprTLugsWBRPbh7M6psntV5w5/yE+9xgfWrymkybu3AQUwzBcB3zSxPNedKwn3vewak5vrz7y/n6Xctq1U/SXdPNdx6vbaWwAvPZSdr/n6nben/cA8q+bz/xU286jvDfxxpN2quXryuw6o2KtvwUX551/w3ca5h85B4zy"}],[{"x":160,"y":583,"w":63,"h":40,"px":"eNrtlc2qwyAQRpmVNJqWJE2iyeISGuGOvv/zeSfmr6Ubx8WFQr/94Xwziobwzb8EQFMAMmnjY0wOD9r7saSM3iAb7r0fyrJdIp0GJmz8oCJ9bxo5OOQOHXu3zXSr6x+pMWPosv1tpqmqhLTIh5VS96auq4eYU/F96JVWkuhZCNunre6AI0spKNrajt17owXBSe4DfjJfCMaUSwvvvcWFxB1whj7N8yJOg997L2KEkAUv68IrsE46R3xubKOL9InP3rt5Tj2nl6FXOra+AvNB2MyGJQ7hRkOPOyyIRc6LQmq1t2ata432m5pa98h+Sq2RxBZOp17r10zOGUEwZn4CndU6S3z8QJAPf/NZ+QOj4Omz"},{"x":156,"y":583,"w":67,"h":32,"px":"eNrtlMFuhCAQhjMn4kJjlF0Z5NCYQtLB93++LQimauuubA+9+N2/+X9w8H4/+VcAMADwB1+PE/qlGaAwuL15C5hR0wv1g2+if4twj1Be34iYHydcpeS9p4L6eq6fRsihbtt3jlR8/Akhbp9yGJqGcUeF9ZMfucq2bT6YfTZiri9WthA8ECZYxpx6dJ1Qr+p/y5HLBDrXPft6YpW+8FlVBX+3w3x8s6me7cpWLkJEvy/48vY3foi2Mdopom73eUCd47fpqXeOfriQahzF5ujMWpej4cDLBK8X/oVpzMnd4WcNTvPJ1swjHur9g8H7PtmqXM50hK6k985WnL/1k8QXnl103g=="},{"x":154,"y":583,"w":69,"h":23,"px":"eNrt0ssOgyAQBdCwIi3URHwNsGhInYX4/99nER9R0ETdtAvPJOqCeyGGrrv9A+JBj5CLQWgXJLkW1N7L01KavWTlg3I7OCl6zEJ0FrLYUm0E1x15njFlm7BDuj2V5qvVfJjpNXKHMEaIN4OwBFrNjyoyY9KUMgxLUKpwLRtn/mADnmdCpB9aRyXEWqUoO8Z11JRiFf3YEiFWUzePfvzjuQCI5d7dKJs13FWRk/d1lszt56797We+z4BJAA=="},{"x":155,"y":575,"w":68,"h":30,"px":"eNrt1EtuwyAQgGGxKQqDVRnHNo+VVaYScP/zpWBDGkckcVx15/8AnwbEcLkcHW2JjDJFYrsJFbQOS3stFwznDedGGxN2Wqg0LzUxboy5nWvcYBGlgK9qlqJVBlOvrMF7ryhAzalYdYkMDqX0NjkrKh6sYvkH45DFkV4xAKifrVBBTY8vJjuWzs4dNEt935+58fL5JUdnfnLZWR8tEV0H2rvXr25wDlF6qoqTqb77nITQIN2210uSg5JSuBaNaWpbytBt34Ls2OKcOyHaL3Z6w7hx8GQTIr5bSymO7y/nr8OAsQ/EYed2Zyc2kr98NNFxjpDjy/3HfgAh7xEK"},{"x":159,"y":567,"w":64,"h":38,"px":"eNrt1cFugzAMBmD5MrQkCEEKsZMT2lKJ+P2fr2sCW4FTnd6m/vd8+nHA3G7v/JMAwCunHTOnpZro2AdPzFhHAFNrjNGeiGMFAYnMmhCuNS3mRHoT2uCZGGXjhCk+BGN8nqaMOAnm3kJInIQ2PwgTSgVlTgR2IBKSOpQILCKKwPrvNloxUYRG70u0phAOnhbwcBmZ2KYJog56B8iIItBZKESC559i3+G3BdMsmOShwziOFxMSCu5i7bAS+bi12qdF8kYh0iaMtpuHwWtcRF+WQ1w7jHae+75RcZGtlyzkDhc7DP2X+hSef3Sw1/67aaKrWHGTi7mDUh8xTlVL9i6UuNo1D7Dc89KP5p19fgAGT4zx"}],[{"x":9,"y":195,"w":66,"h":38,"px":"eNrt1cGOgyAQBuBw0ImMJBUYW9eDaWw3LUZ8/6ezI3a73T0J3cMe+kePfBmGCczzO38cIYAjRDqAquQozBKNTJUTAzilGgJLJKKLNTLRADUxYLQxepqSDChLotOx7rUGKeWESoGIFJDsqa77qirkkqWQKAOUtNboqqp2tu18IOIMgQhG66rfAVprMaGODKUv8jz33gOXY9s7wk3tNyICJPhx9CHSMNKtBm4+GCGygpF8RaBbNrN2BCPqCAiMaylPhWDEgDDC2+FS/M+OsLG9qXdk/NURjDtckS/b+e5ImJHIIWOE53tF5NeMlNQexByNjPeOoJfUDsNwuCYgoRDwREOIizKekO7SumZo+Buaa+wVGhAi55oln/wf4+/hvKMPF8LrnTsnXeb7g3tkn/oiPJD6hWdlQc7pwIq88C69879zA/B8zU0="},{"x":9,"y":195,"w":70,"h":29,"px":"eNrt1G1rgzAQwHGOLb2aM6wmXqvbCxk66AMm3//TtRdjWxhbsRYGg/4R9E1/XEKT4/HZHwSAEsBjCJlcMgZRzaaUyYMgFChKNE8CyomZt6WjIEXJ3L88NEEQZ52zOqRmDIV5ztx9rltrUUujFJI0dSiUBZXdet0WhS1LItL6gk3fczS6LJ0timIlH6mGmpHSsjyasDwgQmdt0a4WXpLfni1qxrmEEom77oakSPusVarvex+fb1YzrjEQfxwOdfX2CyX/3Gwh9ZcWAyWb7S5zac18SNXV7ucTsFTLZZZlkZPXIJ3nQt1Ey3ve1iIkaHfjNAG8KAmHssT5Ybc8+obf9/W5PUw4nFdOa4yEDBWVmBAS3HPWAV4jF3eXeX+tgllXh9TtNpsqIV8PXiKxzYM30bP/2QnT8vce"},{"x":9,"y":193,"w":70,"h":24,"px":"eNrtk1FvgyAYRUMWQECTguCme2iMbhEM+P9/Xfvh3EYn7ZYle1rPl/jEPV4ET6c7/wyE6A6MbpCViKpMqfKYqZs3nuxOgqtygaxYvkGY53fL3Pa7JqUwxky6/vRwmPXBE4Tp2hnmdW6dc192RasFJDWg1rUJOiVES8RFyc4Sq4x9MyildB6QH3ngU+c+sBmLHpt+kHJM+ocEHwLxnpvuqgR2xLWulZTyEDzxBDIwKYQFxmj8Lu7F2kfbZI4aHQWtlZLDAV9kGQG2uxN5uHZRtpMWPLABbw5o49kKLgpcoNvZtA2l8GL8li0iP89e/AG/z975U84vxpnW"},{"x":9,"y":184,"w":69,"h":33,"px":"eNrtlMtugzAQAGVF9mKvkcpjSUgqRag9pESY//86ujxDq5Q40GPmPqP1Ytw0L17cQQix1T8c8mv5Jdb6+9bvyYsVvgQI6TIW8rwsxdN+GFqLKR2HBDd8IzO/ZgxyhPW2UPos5bdvajwZR1SOPGgIAXOfCxxImbM707Er7DOx9PkAcO5PgdQY5yqgE8/wd2HwrbX1jVugYpwGgoUZGoE/fWMQu0BiwLUJrUHJ3eIiZGhrO1VmgapDa62CR1ddoEUiurA2n6AvKJ8CA2HNjYSJxwnUVJDS73cDa4nirIjiCIYdDMcIdt63G/g06WeRfUSRWlfoIiZNkoh56wPy2UK3WIQkjrkhOcB7CN5XPBcSTaWVlG3B61PcnwWM3lbor33AbHw7X/wv3yXi73s="},{"x":9,"y":176,"w":64,"h":41,"px":"eNrtlctugzAQRTVCxviBVB4moXQTJZESkPH/fx0ZY3Cz9NBlc/cn94wZx8vyyb8KYI7Dp/OEeR6le09P/Xg5Qp8DPfX9eKJPffveYQyRh6sqzfCL30knCFyV2mkzBHgcn0CiS62dk1KZgFPKgWG1QloNszT+B+4dkGmn2rbls3wMFHUUx7F9N9Jynq0YOKSfOA/VK93M1uY8z4AqHmiOtBDp9CYe5va0FYJB6qJt4nu3Vxd5RhR/67Y5S1QPi+be5/bqBSSLB3rrzn136uAQxaWM3VakfjPmb4heF33Yu7G8SD11pZUx5tE2TaRZMr0svHSIN5g60unrhrzWxtTdpaqrlUb1jHLJOeq3t0t3rSpGGjzyEkevMF9Bnfr3qBRv6hrxAtfth/5AMCXxYzNGV4+7K4VleFOOPk4ABeYPb9snR/ICPRpI4A=="}],[{"x":246,"y":361,"w":65,"h":42,"px":"eNrtlltvgzAMhWVNAZYAubFptEJq0otQ8/9/H7MD67Q3nEl7Wf3++fgcg2FZnvX3BTUW/AJ/o5ptYQuz4sPgvS7mj4eD984VzADEzymNabw5awOb98gPQxqv1zRae+Z5AEove08JG6SziZwJwJmJ1D2av6GDdDdRn3irM1PGMbzLeP+IOrzvDnHKi/PgKHr0jtNrHcLeAWDK0Q3egc084iGEHvbzGN2RptfaWpPV+934AhfwlB15tyGQeg/ASW/GDn4zH0GHE4f2efExuod3jvi0PTfOgSGc+P3yIISZh23xZ0A6m98vr7pOxId3DVH3HFx0WApcjh6H1wCcV5fku7ZtJWzRnVgvPsm3VEo1gaILvLtB8plWSsomFMqrla8r6Nny6/BIy7quGubVEz9w8cI9mvBtXr6KgrMPX3iB+NpAZrxIfOtQSVlB+Vcv3+7nv8N/rU8qqLch"},{"x":241,"y":361,"w":70,"h":34,"px":"eNrtlMtugzAQRXWlWjS8bDCpaqJKeIAqKv//femMHdKsEpNsushhPUf3jsacTi/+G8gYPOf4yvbMsWvwTI59lFhr9YOKmGN/6Pve2nZzGiAzQXE8dt3i+Ptum8ZvUhiZbyGGjqu4ZZ7d0jSj3lLDxk3AyjK4yeLmeXGjIZ9epY01uo6IDYIUco5ID0kCrmInsOAQMoANjTD9TJ+k/QfuGsIuJAPaoGBg2DCOxhjO4b0f7h1FoabzKi1RqMEC8meDKHx9MwlUUVVVhrhKuYpYg0NAS4g6gNt3wYqqLEsu0sYQoFCDiAYeRsJ5F8EgKFp3qb0YpMaQoFDZqiiYHKGGLAI61EiKUa4UQZJDSw3tIaQ+1T+BKBhVE6V0uLZcFMGQ829ohxobHy3yK8NOKQU88hNCFCj19tj85VLen5p/8SKRX7P2V18="},{"x":239,"y":361,"w":72,"h":24,"px":"eNrtlH1rgzAQh/nBRKbWvHY0doMmsUOa7//5ujtjhNm9sP01WJ+ES0Seu1wQr9c7fxigJvA7dUVqs2esws/LzybykrNYa4z4tnisMdZ5yJf9NNGcLEa7cByGwRj92YkoQUWd7xgUZ1x3UCaTHI1XrZT/+O5a8rtd13HA0WZJYbFNiPOijUvns0tKxZvGqrbbsBaP0AsxLptEeVKKMmzPg5KmpcGhbVEkxXkUNaGlVBluy7kQxGmbp2P1HSiSQtkEROqFObjLIQj/tL1nNIvdtA1PAiHGLIGDJAQ4ykCTzuK9P91e82OzoRJZEgIiZDxY9mLG+x5ffbHPVeahp3pAftPPYH4sz7j/IP47b8Ubz4A="},{"x":240,"y":354,"w":71,"h":29,"px":"eNrtlMtugzAQRXWlJqRA8ZOqThQJP5Ai+f+/Lx2DA100TQhSVxyvvDm61xrP9bqxsQYUE8i8YqnqiY+R4hz4UtWurqvqh4pA0FqrgJkn0iTLwKyRSp10UkHry6Vt23B+ZEJZldUMSUuojIDOhEIFihcKSedXJQ77oiQm0zuTCdJ4kX166EnJUrRWizvZJlWyHbgQg0jCy+yhnvp0i0Z3drcc3kZVCSdGJGTGTz3V8aiUlOKvtwJ2+7IA9wRpHAYZwVmuGQ2dKIWwj54cYAlyMetzLsZzTRP73kQhPHt6LsnHc7BbTxlN30fjubNLJryxznHOHXzuSY2iMdyxbuFfaay1DViypWjBhC/H7Cde/MDAmIySkLhbsws6ywZJg7VbpSGwbdd/5BvA3hxK"},{"x":243,"y":345,"w":68,"h":38,"px":"eNrtlcFuwyAMhuVDmqlEAQOqxk7FpDmM93++zkBS7TTJcFz/ez75+wPm+XznXwSGAdO8zBMMcaalRjGnewzF36vGmee+cWBmhDopS58WXFXLcnKUnAKXF6VlIm8HKKqOYZ1zOEJRE7kaFCu9KFewtkE8ESKJSEwpmA9ja5yzLOW9d5uUcgHEvVGoSTHGyCjA83MYgb+kDIko2qRGAWMPSJGyGwiaAYhkSpl1msKpUqzkt01gBdE0KdukzmI4KJmmKTEF0ilVOM5pQTPUKAbOn/3F4XYkR5h7SSlhGahC9pBD3i1iFB3eVSeKeEiF/HiEjJi09A5A1EczmRk5J0OxZ081SlEJgUjf+zYmN4O4he9P0vHWuXhhNSaxho4x3rv3P1+CSliHXhFYOcPv2Tt/5Qe3BCL4"}]],"ball":{"frames":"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","blur":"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","poles":[[0.04521,0.11628,0.99219],[-0.19302,-0.09523,0.97656],[0.26573,-0.07736,0.96094],[-0.16934,0.27876,0.94531],[-0.07164,-0.36132,0.92969],[0.32689,0.24006,0.91406],[-0.43653,0.04742,0.89844],[0.31007,-0.35284,0.88281],[0.01029,0.49788,0.86719],[-0.36204,-0.37917,0.85156],[0.5476,0.03667,0.83594],[-0.44659,0.35728,0.82031],[0.09131,-0.58664,0.80469],[0.34036,0.51141,0.78906],[-0.61541,-0.15187,0.77344],[0.5727,-0.31263,0.75781],[-0.21684,0.63414,0.74219],[-0.27524,-0.62957,0.72656],[0.64299,0.28485,0.71094],[-0.68117,0.22922,0.69531],[0.35459,-0.6421,0.67969],[0.1756,0.72676,0.66406],[-0.63168,-0.42487,0.64844],[0.76566,-0.11535,0.63281],[-0.49452,0.61199,0.61719],[-0.04949,-0.79729,0.60156],[0.58336,0.56247,0.58594],[-0.82116,-0.02098,0.57031],[0.62769,-0.54619,0.55469],[-0.09504,0.83689,0.53906],[-0.50099,-0.68922,0.52344],[0.84419,0.17167,0.50781],[-0.74617,0.4483,0.49219],[0.24984,-0.84289,0.47656],[0.38878,0.79774,0.46094],[-0.83293,-0.32853,0.44531],[0.84319,-0.32311,0.42969],[-0.40674,0.81432,0.41406],[-0.25206,-0.88188,0.39844],[0.78721,0.48348,0.38281],[-0.91326,0.17645,0.36719],[0.5578,-0.75184,0.35156],[0.09715,0.93686,0.33594],[-0.70853,-0.62879,0.32031],[0.95233,-0.01504,0.30469],[-0.69559,0.65772,0.28906],[0.06896,-0.95941,0.27344],[0.5999,0.7574,0.25781],[-0.95795,-0.15389,0.24219],[0.81346,-0.53568,0.22656],[-0.23883,0.94787,0.21094],[-0.46571,-0.86311,0.19531],[0.92924,0.32283,0.17969],[-0.90577,0.39073,0.16406],[0.40496,-0.90221,0.14844],[0.31152,0.94091,0.13281],[-0.867,-0.48433,0.11719],[0.96813,-0.22892,0.10156],[-0.56006,0.82398,0.08594],[-0.14379,-0.98711,0.07031],[0.77357,0.63135,0.05469],[-0.99761,0.05704,0.03906],[0.69741,-0.71628,0.02344],[-0.03042,0.99951,0.00781],[-0.65273,-0.75755,-0.00781],[0.99278,0.11765,-0.02344],[-0.81112,0.58357,-0.03906],[0.20375,-0.97749,-0.05469],[0.50955,0.85756,-0.07031],[-0.95383,-0.28779,-0.08594],[0.8964,-0.43146,-0.10156],[-0.36889,0.92206,-0.11719],[-0.35013,-0.92724,-0.13281],[0.88254,0.4462,-0.14844],[-0.94978,0.26646,-0.16406],[0.51891,-0.83573,-0.17969],[0.18135,0.96383,-0.19531],[-0.78219,-0.58625,-0.21094],[0.96928,-0.09573,-0.22656],[-0.64754,0.72252,-0.24219],[-0.01054,-0.96614,-0.25781],[0.65745,0.70214,-0.27344],[-0.9545,-0.07329,-0.28906],[0.7495,-0.58772,-0.30469],[-0.15482,0.93458,-0.32031],[-0.51417,-0.78916,-0.33594],[0.90667,0.23316,-0.35156],[-0.82073,0.43769,-0.36719],[0.30742,-0.87117,-0.38281],[0.35919,0.84394,-0.39844],[-0.8286,-0.37679,-0.41406],[0.85859,-0.27963,-0.42969],[-0.44047,0.77954,-0.44531],[-0.19999,-0.8646,-0.46094],[0.72466,0.49774,-0.47656],[-0.862,0.12128,-0.49219],[0.54795,-0.66474,-0.50781],[0.04449,0.8509,-0.52344],[-0.60059,-0.59051,-0.53906],[0.83154,0.02937,-0.55469],[-0.6249,0.53314,-0.57031],[0.09929,-0.80425,-0.58594],[0.46336,0.65071,-0.60156],[-0.76947,-0.16431,-0.61719],[0.66758,-0.39228,-0.63281],[-0.22345,0.72774,-0.64844],[-0.32098,-0.67527,-0.66406],[0.67968,0.27578,-0.67969],[-0.6736,0.25061,-0.69531],[0.32037,-0.62605,-0.71094],[0.18237,0.66246,-0.72656],[-0.56764,-0.35629,-0.74219],[0.6418,-0.11752,-0.75781],[-0.38263,0.50536,-0.77344],[-0.0574,-0.61163,-0.78906],[0.44019,0.39839,-0.80469],[-0.57191,0.00345,-0.82031],[0.40244,-0.37316,-0.83594],[-0.04268,0.52251,-0.85156],[-0.30537,-0.39336,-0.86719],[0.46303,0.07903,-0.88281],[-0.36907,0.23791,-0.89844],[0.10292,-0.3923,-0.91406],[0.17174,0.32586,-0.92969],[-0.30704,-0.11004,-0.94531],[0.25519,-0.10714,-0.96094],[-0.09005,0.19549,-0.97656],[-0.03805,-0.11881,-0.99219]],"bhot":[[12,7],[12,9],[8,9],[8,9],[8,7],[8,6],[8,6],[12,6]],"start":[0.2994,-0.25948,0.91817],"pal":"tp2B7t6y//ra////oZl9FBxQIDB9OFC2mbL//9phiV0gypk48sphGAgwMBBQZXWl","flare":{"ms":57.14,"frames":["8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","4ciM+vXp//30////oZl9FBxQPE3abIrqmbL///TSsrHA8OLH+/DSGAgwMBBQZXWl","0rqI9u3W//zr////oZl9FBxQM0O7W3bZmbL//+uspJWL48mX+OOsGAgwMBBQZXWl","xq6F8ufH//vk////oZl9FBxQKzuhTGbKmbL//+SNmH1e2LVv9diNGAgwMBBQZXWl","vaSC8OG7//re////oZl9FBxQJDSMQFm+mbL//95zj2s60KVP89BzGAgwMBBQZXWl"]}},"clips":{"px":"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","list":[["stopped",16],["wound",16],["run",14],["lid",10],["back",11],["midnight",36],["runs",42],["missed",16],["tilt",20],["gameover",22]]},"pages":{"sprites":{"spring":["000000000000000000","000000000000000000","000000000000000000","000000111110000000","000011000001100000","001103333333311000","010033000000330100","010300033330003100","103300330003003010","103003003300300010","103003000300300010","103303330300300010","100300033000300010","010030000003000100","010003333330000100","001100000000011000","000011000001100000","000000111110000000","000000000000000000","000000000000000000"],"signal":["000000000000333300","000000000033333300","000002200333333300","000002233333330000","000003333333000000","000003333330000000","000003333000000000","000002200000000000","000002200000333000","000002200003133300","000002211103333300","000002200003333300","000002200000333000","000002200000000000","000002200000000000","000002200000000000","000002200000000000","002222222200000000","002222222200000000","111111111111000000"],"music":["000000000000000000","000000000003333330","000000333333333330","000003333333033300","000003330333303300","000003333000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000333300","000003300033333300","000333300033333300","033333300033333300","033333300000333000","033333300000000000","000333000000000000","000000000000000000"],"mouse":["000000000000000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000","003330000003330000","031113000031113000","311111333311111300","311113222231111300","033322222222333000","000222222222200000","000233222233200000","000230222203200000","101022222222010100","010102233220101000","000000222200000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000"],"dial7":["000000000000000000","000000000000000000","000000000000000000","000000333330000000","000333003003330000","003002003002003000","030000003000000300","302000003000002030","300000003000000030","300000003000000030","303200033300023030","300000333300000030","300000330000000030","302003330000002030","030003302000000300","003002003002003000","000333000003330000","000000333330000000","000000000000000000","000000000000000000"],"dial12":["00000000000000000000","00000000000000000000","00000033333330000000","00003300030003300000","00330200030002033000","03000000333000000300","30000000333000000030","30200000333000002030","00000000333000000003","00000000333000000003","03200000333000002303","00000000333000000003","00000000000000000003","30200000000000002030","30000000000000000030","03000000000000000300","00330200020002033000","00003300030003300000","00000033333330000000","00000000000000000000"],"watch":["00000002222200000000","00000002000200000000","00000002222200000000","00000003333300000000","00003330010033300000","00030111101111030000","00301000020000103000","03010020000010010300","30133300000000101030","31033333000000000130","31000333330000000130","31000003333000000130","31000000033000000130","31000000000000000130","30100000000000001030","03010000000000010300","00301000000000103000","00030111101111030000","00003330010033300000","00000003333300000000"],"cup":["000000000100000000","000000001110000000","000000010101000000","000000000100000000","000000000000000000","000000033333000000","000000333333200000","000003313333220000","000003333333220000","000003333332210000","003300333222103300","003300022211003300","003300000000003300","003333333333333300","000002222000000000","000000000222200000","000002222000000000","000000000222200000","000002222000000000","000000000222200000"],"lock":["000000000000000000","000000000000000000","000000333333300000","000003333333330000","000003300000333000","000003300000033000","000003300000033000","000003300000033000","000003300000033000","003333333333333300","003223322222233300","003222222222222300","003222220002222300","003222220002222300","003222222022222300","003222222022222300","003222222022222300","003222222222222300","003333333333333300","000000000000000000"],"open":["000000000000000000","000000222222200000","000000222222220000","000002220000220000","000002200000222000","000002200000022000","000002200000022000","000002200000022000","000000000000022000","002222222222222200","002000000000022200","002000000000000200","002000002220000200","002000002220000200","002000000200000200","002000000200000200","002000000200000200","002000000000000200","002222222222222200","000000000000000000"],"cuckoo":["0000000000000000000","0000000000000000000","2222220000000000000","1111120000000000000","1111120033333000000","0000120333303302200","0000123333303322000","0000123333333330000","0000123333333322000","0000123333333302200","0000133333333000000","0000333333300000000","0000123333000000000","2222222222000000000","0000120000000000000","0000120000000000000","1111120000000000000","1111120000000000000","1111120000000000000","0000000000000000000"],"owlet":["330000000000000330","033300000000033300","003333000003333000","000033333333300000","003333303033333000","030000033300000300","030033003003300300","030033003003300300","030000033300000300","003333303033333000","020000033300000200","020000003000000200","020002002002000200","020000000000000200","002002002002002000","000200000000020000","000022222222200000","000033000003300000","111111111111111110","000000000000000000"],"owl":["00000000000000000000000000000","30000000000000000000000000003","33300000000000000000000000333","23330000000000000000000003332","20033300000000000000000333002","20003333000000000000033330002","20000030330000000003303000002","20000000003300000333000000002","20000333333033033033333300002","20003002200300000300220030002","20030220022030003022002203002","20032203002230003220300223002","20302000000203030200000020302","02032200002230003220000223020","02030220022030003022002203020","02003002200303330300220030020","00200333333003330033333300200","00200000000000300000000000200","00200000000000000000000000200","00020000000000000000000002000","00002000000200000200000020000","00000200000000200000000220000","00000020000000000000002000000","00000002222222222222220000000"],"tower":["000000000000002220000000000000","000000000000220002200000000000","000000000022000000022000000000","000000002200000000000220000000","000000020000000000000002000000","000002200000000000000000220000","000220000000033333000000002200","022000000033300300333000000022","202000000300200300200300000020","002000003000000300000030000020","002000030200000300000203000020","002000030000000300000003000020","002000030000000300000003000020","002000030320003330002303000020","002000030000033330000003000020","002000030000033000000003000020","002000030200333000000203000020","002000003000330200000030000020","002000000300200300200300000020","102000000033300000333000000021","112000000000033333000000000021","112000000000000000000000000021","112000000000000000000000000021","112000000000000000000000000021"],"barrel0":["2032222222222222222222222222222222230000","2331131111111111111311113111111131133000","2331101111111111111011110111111101133000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2032222222222222222222222222222222230000"],"barrel1":["2032222222222222222222222222222222230000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2331111011111111011101111111101111133000","2331131111111111111311113111111131133000","2032222222222222222222222222222222230000"],"s0":[".33333.","3.....3","3.333.3","3.3.3.3","3.3.3.3","3.33..3","3....3."],"s1":["....333","..333..","333....","...3...","...3...","...3...",".33333."],"s2":["..33333","..3...3","..3...3","..3...3",".33..33","333.333",".3...3."],"s3":[".33.33.","3..3..3","3.333.3",".33333.",".3.3.3.",".33333.","..333.."],"s4":["..333..",".3.3.3.","3..3..3","3..33.3","3.....3",".3...3.","..333.."],"lamp_note":["0000001111000000","0000110000110000","0001000222001000","0010000200200100","0010000200000100","0010000200000100","0010022200000100","0010022200000100","0001000000001000","0000110000110000","0000001111000000"],"lit_note":["0000003333000000","0000333333330000","0003333000333000","0033333033033300","0033333033333300","0033333033333300","0033300033333300","0033300033333300","0003333333333000","0000333333330000","0000003333000000"],"b0":["01111100","10000010","10222010","12020210","12022210","12000210","10222010","10000010","01111100"],"b0lit":["03333300","33333330","33000330","30303030","30300030","30333030","33000330","33333330","03333300"],"lamp_owl":["0000001111000000","0000110000110000","0001000000001000","0010222002220100","0010202002020100","0010222002220100","0010000220000100","0010000220000100","0001000000001000","0000110000110000","0000001111000000"],"lit_owl":["0000003333000000","0000333333330000","0003333333333000","0033000330003300","0033030330303300","0033000330003300","0033333003333300","0033333003333300","0003333333333000","0000333333330000","0000003333000000"],"b1":["01111100","10000010","12020210","12222210","12222210","10000010","12222210","10000010","01111100"],"b1lit":["03333300","33333330","30303030","30000030","30000030","33333330","30000030","33333330","03333300"],"lamp_clock":["0000001111000000","0000110000110000","0001002222001000","0010020200200100","0010020200200100","0010020220200100","0010020000200100","0010020000200100","0001002222001000","0000110000110000","0000001111000000"],"lit_clock":["0000003333000000","0000333333330000","0003330000333000","0033303033033300","0033303033033300","0033303003033300","0033303333033300","0033303333033300","0003330000333000","0000333333330000","0000003333000000"],"b2":["01111102","10000012","10022212","10222212","12222012","12220012","12000012","10000012","01111102"],"b2lit":["03333302","33333332","33300032","33000032","30000332","30003332","30333332","33333332","03333302"]},"pages":{"open1":{"name":"open1","elements":[{"op":"sprite","name":"tower","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"TOWER","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"STOPPED","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"AT SEVEN","level":2}]},"open2":{"name":"open2","elements":[{"op":"sprite","name":"owl","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"FIVE","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"JOBS","level":3}]},"open3":{"name":"open3","elements":[{"op":"sprite","name":"dial12","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"THEN","level":2},{"op":"text","font":"3x5","x":24,"y":9,"s":"STRIKE","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"MIDNIGHT","level":3}]},"hold":{"name":"hold","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":10,"s":"HOLD + RELEASE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":16,"s":"BALL {BALL} OF 3","level":2,"align":"center"},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"PULL","max":60,"level":3,"ground":1}]},"stand":{"name":"stand","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":9,"s":"{JOB}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":16,"s":"BALL {BALL}","level":2},{"op":"text","font":"3x5","x":28,"y":16,"s":"{DID}/{NEED}","level":3},{"op":"text","font":"3x5","x":null,"y":16,"s":"{HOUR}:00","level":2,"align":"right"},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"WORK","max":60,"level":3,"ground":1}]},"job1":{"name":"job1","elements":[{"op":"sprite","name":"spring","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WIND","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SPRING","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job2":{"name":"job2","elements":[{"op":"sprite","name":"signal","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"SET","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SIGNALS","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job3":{"name":"job3","elements":[{"op":"sprite","name":"music","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WAKE","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MUSIC","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job4":{"name":"job4","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"CATCH","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job5":{"name":"job5","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"START","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"work":{"name":"work","elements":[{"op":"text","font":"3x5","x":0,"y":0,"s":"THE NIGHT'S WORK","level":2},{"op":"sprite","name":"s0","x":4,"y":7},{"op":"sprite","name":"s1","x":16,"y":7},{"op":"sprite","name":"s2","x":28,"y":7},{"op":"sprite","name":"s3","x":40,"y":7},{"op":"sprite","name":"s4","x":52,"y":7},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":3,"upto":"J0","step":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":3,"upto":"J1","step":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":3,"upto":"J2","step":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":3,"upto":"J3","step":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":3,"upto":"J4","step":1},{"op":"text","font":"3x5","x":0,"y":19,"s":"NIGHT {NIGHT}","level":3},{"op":"text","font":"3x5","x":null,"y":19,"s":"BACK {BACK}","level":3,"align":"right"}]},"oclock":{"name":"oclock","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"+ TURN BACK","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"HIT CUCKOO","level":2}]},"oclock2":{"name":"oclock2","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"HIT CUCKOO","level":2}]},"catchset":{"name":"catchset","elements":[{"op":"sprite","name":"cup","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE CATCH","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"IS SET","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"10,000","level":2}]},"hoot":{"name":"hoot","elements":[{"op":"sprite","name":"owl","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"SHE","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"THINKS","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"AGAIN","level":3}]},"song1":{"name":"song1","elements":[{"op":"box","x":0,"y":0,"w":64,"h":1,"level":2},{"op":"box","x":0,"y":1,"w":1,"h":13,"level":2},{"op":"box","x":63,"y":1,"w":1,"h":13,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":2,"s":"GRANDFATHER'S","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":8,"s":"CLOCK","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":8,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":8,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0lit","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song2":{"name":"song2","elements":[{"op":"box","x":0,"y":0,"w":64,"h":1,"level":2},{"op":"box","x":0,"y":1,"w":1,"h":13,"level":2},{"op":"box","x":63,"y":1,"w":1,"h":13,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":2,"s":"MOUNTAIN","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":8,"s":"KING","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":8,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":8,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1lit","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song3":{"name":"song3","elements":[{"op":"box","x":0,"y":0,"w":64,"h":1,"level":2},{"op":"box","x":0,"y":1,"w":1,"h":13,"level":2},{"op":"box","x":63,"y":1,"w":1,"h":13,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":5,"s":"GREENSLEEVES","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":8,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":8,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2lit","x":56,"y":15}]},"playing":{"name":"playing","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":10,"s":"{SONG}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":16,"s":"ALL X2","level":2},{"op":"text","font":"3x5","x":null,"y":16,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"SECS","max":30,"level":3,"ground":1}]},"rail1":{"name":"rail1","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail2":{"name":"rail2","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE OWL","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lit_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail3":{"name":"rail3","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE CLOCK","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lit_clock","x":44,"y":13}]},"slip":{"name":"slip","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"SIGNAL SLIPS TO","level":2,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13,"blink":"on"},{"op":"sprite","name":"lamp_note","x":4,"y":13,"blink":"off"},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"climb":{"name":"climb","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"ROUND","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"2,000","level":2}]},"toowl":{"name":"toowl","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"ROUND TO","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"THE OWL","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"2,000","level":2}]},"claw":{"name":"claw","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"BACK TO","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"HER CLAW","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"1,500","level":2}]},"siding":{"name":"siding","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"SIDING","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"AGAIN: X2","level":2}]},"hunt":{"name":"hunt","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":1,"s":"HUNT","level":2},{"op":"text","font":"5x7","x":24,"y":8,"s":"X{N}","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"{POINTS}","level":3}]},"ticks":{"name":"ticks","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"IT TICKS","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"{LEFT} MORE","level":3}]},"mousep":{"name":"mousep","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"A MOUSE","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"{LEFT} TO GO","level":2}]},"under":{"name":"under","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"UNDER THE","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"MACHINE","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"2,000","level":2}]},"latched":{"name":"latched","elements":[{"op":"sprite","name":"lock","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"IS SHUT","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"{SECS} SECONDS","level":2}]},"unlatched":{"name":"unlatched","elements":[{"op":"sprite","name":"open","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":20,"y":13,"s":"IS OPEN","level":3}]},"mice":{"name":"mice","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":20,"y":13,"s":"ARE BACK","level":3}]},"mstart":{"name":"mstart","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"MIDNIGHT!","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":11,"s":"HIT THE LIGHTS","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"12 IN {SECS} SECS","level":2,"align":"center"}]},"strike":{"name":"strike","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":0,"y":10,"s":"HIT ANY LIGHT","level":3,"blink":"on"},{"op":"text","font":"3x5","x":0,"y":10,"s":"HIT ANY LIGHT","level":2,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":10,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":16,"w":60,"h":4,"value":"STROKES","max":12,"level":3,"ground":1,"seg":[4,1]},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"TIME","max":60,"level":2,"ground":1}]},"up":{"name":"up","elements":[{"op":"text","font":"3x5","x":null,"y":1,"s":"THE TOWER RUNS","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":2,"align":"center","blink":"off"},{"op":"text","font":"3x5","x":null,"y":18,"s":"NOW NIGHT {NIGHT}","level":2,"align":"center"}]},"again":{"name":"again","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"MISSED IT","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"SEVEN","level":2},{"op":"text","font":"3x5","x":24,"y":17,"s":"AGAIN","level":2}]},"caught":{"name":"caught","elements":[{"op":"sprite","name":"cup","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"CAUGHT!","level":3},{"op":"text","font":"3x5","x":20,"y":13,"s":"UP YOU GO","level":3}]},"turnback":{"name":"turnback","elements":[{"op":"sprite","name":"watch","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"TIME","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"TURNS","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"BACK","level":3}]},"forward":{"name":"forward","elements":[{"op":"sprite","name":"watch","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"ON AGAIN","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"{BACK} LEFT","level":2}]},"saved":{"name":"saved","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":10,"s":"BALL SAVED","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":16,"s":"HOLD + RELEASE","level":2,"align":"center"}]},"warn":{"name":"warn","elements":[{"op":"sprite","name":"spring","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"STEADY!","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"ONE MORE","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"TILTS IT","level":2}]},"tilted":{"name":"tilted","elements":[{"op":"text","font":"5x7","x":null,"y":2,"s":"TILT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"SPRING IS LOOSE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"BALL {BALL} IS LOST","level":2,"align":"center"}]},"over":{"name":"over","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"GAME OVER","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"NIGHT {NIGHT}, {HOUR}:00","level":2,"align":"center"}]},"high":{"name":"high","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"BEST NIGHT","level":2},{"op":"text","font":"3x5","x":20,"y":13,"s":"{HIGH}","level":3}]},"newhigh":{"name":"newhigh","elements":[{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":3,"blink":"on"},{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":1,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":5,"s":"HER BEST NIGHT","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":2,"align":"center","blink":"off"}]},"atitle":{"name":"atitle","elements":[{"op":"text","font":"5x7","x":null,"y":4,"s":"ESCAPEMENT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":15,"s":"FLOPPY FLIPPER","level":2,"align":"center"}]},"atplay":{"name":"atplay","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"WIND IT UP","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":14,"s":"ANY FLIPPER KEY","level":2,"align":"center"}]},"athelp":{"name":"athelp","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"PRESS H","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":13,"s":"FOR HELP","level":2,"align":"center"}]},"awake":{"name":"awake","elements":[{"op":"sprite","name":"music","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"THE MUSIC","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"WAKES","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{HOUR} O'CLOCK","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"{POINTS}","level":3}]},"begun":{"name":"begun","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"THE MUSIC WAKES","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"{DID} OF {NEED}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"AGAIN AFTER","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"THE SONG","level":2,"align":"center"}]},"away":{"name":"away","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"{DID} OF {NEED}","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"THEY COME","level":2},{"op":"text","font":"3x5","x":20,"y":17,"s":"BACK","level":2}]}}},"fonts":{"3x5":{" ":"000/000/000/000/000","!":"010/010/010/000/010","\"":"101/101/000/000/000","'":"010/010/000/000/000","(":"001/010/010/010/001",")":"100/010/010/010/100","*":"000/101/010/101/000","+":"000/010/111/010/000",",":"000/000/000/010/100","-":"000/000/111/000/000",".":"000/000/000/000/010","/":"001/001/010/100/100","0":"010/101/101/101/010","1":"010/110/010/010/111","2":"110/001/010/100/111","3":"110/001/010/001/110","4":"101/101/111/001/001","5":"111/100/110/001/110","6":"011/100/110/101/010","7":"111/001/010/010/010","8":"010/101/010/101/010","9":"010/101/011/001/110",":":"000/010/000/010/000","<":"001/010/100/010/001","=":"000/111/000/111/000",">":"100/010/001/010/100","?":"110/001/010/000/010","A":"010/101/111/101/101","B":"110/101/110/101/110","C":"011/100/100/100/011","D":"110/101/101/101/110","E":"111/100/110/100/111","F":"111/100/110/100/100","G":"011/100/101/101/011","H":"101/101/111/101/101","I":"111/010/010/010/111","J":"001/001/001/101/010","K":"101/101/110/101/101","L":"100/100/100/100/111","M":"101/111/111/101/101","N":"110/101/101/101/101","O":"111/101/101/101/111","P":"110/101/110/100/100","Q":"010/101/101/110/011","R":"110/101/110/101/101","S":"011/100/010/001/110","T":"111/010/010/010/010","U":"101/101/101/101/111","V":"101/101/101/101/010","W":"101/101/111/111/101","X":"101/101/010/101/101","Y":"101/101/010/010/010","Z":"111/001/010/100/111"},"5x7":{" ":"00000/00000/00000/00000/00000/00000/00000","!":"00100/00100/00100/00100/00100/00000/00100","\"":"01010/01010/01010/00000/00000/00000/00000","#":"01010/01010/11111/01010/11111/01010/01010","$":"00100/01111/10100/01110/00101/11110/00100","%":"11000/11001/00010/00100/01000/10011/00011","&":"01100/10010/10100/01000/10101/10010/01101","'":"01100/00100/01000/00000/00000/00000/00000","(":"00010/00100/01000/01000/01000/00100/00010",")":"01000/00100/00010/00010/00010/00100/01000","*":"00000/00100/10101/01110/10101/00100/00000","+":"00000/00100/00100/11111/00100/00100/00000",",":"00000/00000/00000/00000/01100/00100/01000","-":"00000/00000/00000/11111/00000/00000/00000",".":"00000/00000/00000/00000/00000/01100/01100","/":"00000/00001/00010/00100/01000/10000/00000","0":"01110/10001/10011/10101/11001/10001/01110","1":"00100/01100/00100/00100/00100/00100/01110","2":"01110/10001/00001/00010/00100/01000/11111","3":"11111/00010/00100/00010/00001/10001/01110","4":"00010/00110/01010/10010/11111/00010/00010","5":"11111/10000/11110/00001/00001/10001/01110","6":"00110/01000/10000/11110/10001/10001/01110","7":"11111/00001/00010/00100/01000/01000/01000","8":"01110/10001/10001/01110/10001/10001/01110","9":"01110/10001/10001/01111/00001/00010/01100",":":"00000/01100/01100/00000/01100/01100/00000",";":"00000/01100/01100/00000/01100/00100/01000","<":"00010/00100/01000/10000/01000/00100/00010","=":"00000/00000/11111/00000/11111/00000/00000",">":"01000/00100/00010/00001/00010/00100/01000","?":"01110/10001/00001/00010/00100/00000/00100","@":"01110/10001/00001/01101/10101/10101/01110","A":"01110/10001/10001/10001/11111/10001/10001","B":"11110/10001/10001/11110/10001/10001/11110","C":"01110/10001/10000/10000/10000/10001/01110","D":"11100/10010/10001/10001/10001/10010/11100","E":"11111/10000/10000/11110/10000/10000/11111","F":"11111/10000/10000/11110/10000/10000/10000","G":"01110/10001/10000/10111/10001/10001/01111","H":"10001/10001/10001/11111/10001/10001/10001","I":"01110/00100/00100/00100/00100/00100/01110","J":"00111/00010/00010/00010/00010/10010/01100","K":"10001/10010/10100/11000/10100/10010/10001","L":"10000/10000/10000/10000/10000/10000/11111","M":"10001/11011/10101/10101/10001/10001/10001","N":"10001/10001/11001/10101/10011/10001/10001","O":"01110/10001/10001/10001/10001/10001/01110","P":"11110/10001/10001/11110/10000/10000/10000","Q":"01110/10001/10001/10001/10101/10010/01101","R":"11110/10001/10001/11110/10100/10010/10001","S":"01111/10000/10000/01110/00001/00001/11110","T":"11111/00100/00100/00100/00100/00100/00100","U":"10001/10001/10001/10001/10001/10001/01110","V":"10001/10001/10001/10001/10001/01010/00100","W":"10001/10001/10001/10101/10101/10101/01010","X":"10001/10001/01010/00100/01010/10001/10001","Y":"10001/10001/10001/01010/00100/00100/00100","Z":"11111/00001/00010/00100/01000/10000/11111"}},"music":{"snd":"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AAAPAAAETwAPAAACAAAPAAAFUwAPAAAADwT/AlgADwAABwAADwAAAlMADwAACQAADwAAAlgADwAADAAADwAAAlMADwAAEAAADwAADDQADwAAAA8E/wI+AA8AAAJDAA8AAAAPA/8CQAAPAAACRwAPAAAADwP/AkoADwAAAkUADwAAAA8D/wJiAA8AAANWAA8AAAAPA/8CZAAPAAADWAAPAAAADwP/AmcADwAAA1sADwAAAA8D/wI7AA8AAAQ0AA8AAAAPA/8CUwAPAAAADwX/AjcADwAAAgAADwAAAlsADwAABE8ADwAAAA8F/wI3AA8AAAIAAA8AAAJfAA8AAARTAA8AAAAPBf8CNwAPAAACAAAPAAACYgAPAAAEVgAPAAAAEQX/AlMADwAAAkwADwAAA0cADwAACUAADwAAAA8D/wIyAA8AAAJRAA8AAAAPBP8CPgAPAAACQwAPAAACRQAPAAACRwAPAAACSgAPAAAADwH/AlgADwAAAA8E/wJKAA8AAAJFAA8AAANAAA8AAAAPBf8CQAAPAAAEOdAPAAADSgAPAAAADwX/AkAADwAABDnQDwAAA0UADwAAAA8F/wJFAA8AAANKAA8AAAAPBf8CSgAPAAACTwAPAAAEUwAPAAAADwX/Ak8ADwAAAlMADwAABFYADwAAAA8E/wJHAA8AAAIAAA8AAAQ3AA8AAAAQA/8DURQPAAACAAAPAAADUxQPAAACAAAPAAADURQPAAAAEAX/CUMADwAABAAADwAAEkD/DwAAABAF/wNfFA8AAAIAAA8AAARiIA8AAAAQBf8DYhQPAAACAAAPAAAEZCAPAAAAEAX/A2QUDwAAAgAADwAABGcgDwAAABAD/wJkAA8AAAQAAA8AAAJnAA8AAAAPBv8DNwAPAAACAAAPAAACSgAPAAACTwAPAAAEUwAPAAAADwT/AkcADwAAAzQADwAAAA8F/wJYAA8AAAIAAA8AAAJbAA8AAAUAAA8AAAJWAA8AAAIAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAIAAA8AAAJWAA8AAAIAAA8AAAJbAA8AAAYAAA8AAAJYAA8AAAIAAA8AAAJTAA8AAAUAAA8AAAJWAA8AAAAPBf8FPjAPAAAAEAb/CU8ADwAABAAADwAAEEwADwAAAA8G/wJPAA8AAAJTAA8AAAJWAA8AAAJbAA8AAAJWAA8AAAVbAA8AAAAPBv8DOdAPAAACAAAPAAAKNAYPAB8DAAAPAAADSgAPAAADTwAPAAADUwAPAAAGVgAPAAAADwb/BEoADwAAB08ADwAABE4ADwAABk8ADwAAAA8G/wRAAA8AAARCAA8AAARDAA8AAARFAA8AAAZHAA8AAAAPBv8ETAAPAAAITwAPAAAEUQAPAAAGUwAPAAAADwX/BTQ4DwAAAA8D/wJTAA8AAAIAAA8AAANPAA8AAAARBv8CUwAPAAACTAAPAAAIQAAPAAAAEQb/AlYADwAAAk8ADwAACEMADwAAABEG/wJYAA8AAAJRAA8AAAhFAA8AAAARBv8CWgAPAAACUwAPAAAIRwAPAAAAEQb/Al0ADwAAAlYADwAACEoADwAAABEG/wJfAA8AAAJYAA8AAAhMAA8AAAARBv8CYgAPAAACWwAPAAAITwAPAAAAEQb/AmQADwAAAl0ADwAACFEADwAAABEG/wJmAA8AAAJfAA8AAAhTAA8AAAARBv8CaQAPAAACYgAPAAAIVgAPAAAAEQb/AmsADwAAAmQADwAACFgADwAAABEG/wJuAA8AAAJnAA8AAAhbAA8AAAASBf8DTAAPAAADRgAPAAADTAAPAAADRgAPAAAADwb/AjsADwAAAzcADwAAAA8G/wI7AA8AAAM3AA8AAAkAAA8AAAJTAA8AAAgAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAQAAA8AAAJYAA8AAAASBv8DN0APAAADO0APAAADQEAPAAAEQ1APAAAADwb/AkMADwAAAkoADwAABE8ADwAAAA8G/wJYAA8AAANPAA8AAAAPAv8CNNAPAAAAEgb/BDQADwAfAgAADwAABDQADwAfABIH/wc0Cg8AHwc6EA8AHwpSuA8AAAg3MA8AAAhA3A8AAAk5Gg8AAAk+8A8AAA47/A8ABwA=","songs":{"clock":"Qk0BAgcGAAAQEQEFFgCeABoBBQgFCyQy/z0lNP89JjY7PSc0/z0oMjg9KTU6PSoz/z0pNjw9KzM5PSw3Oz0tMv89LDc7PS4y/z0v////JjY7PTA0/z0xMjg9AA7/IgEPGSMCEBohAxcZIQQOGCEFEhwjBhMdIQUUHiEHERshCBUfIwkO/yIIFR8hCg7/IgsWIP8CEBojDBcZIQ0OGCEwATwBVAFsAYQBlAGsAccB1wHvAQgCHgIrAjUCQAJOAlwCagJ4AoYClAKiArACvALKAuEC+QIRAygDQANYA3ADiQOWA7oDywPwA/sDEQQkBDUEQgRYBHEEfgSUBKUEswS+BMUEzwTWBN0E5QTtBPUE/QQDBQkFEwUdBScFAAAFCQoACAAEBwMHAwkDCAkAAwAGAAAIAAQAAoDOSgIK/4DPTwQWzU4CCU8CCc9RBBbNTwIJUQIJ/4DPUwQWzVQCCVMCCc9MBBbNUQIJUQIJ/4DPTwQWzU8CCU8CCc9OBBbNTAIJTgIJ/4HPTwgwAASAzU8CCVMCCf+Az1YEFs1TAglRAgnPTwQWzU4CCU8CCf+Az1ECCc1PAglOAglMAgnPSgQWzU8CCVMCCf+Ez1EIMAAEgM1KAglKAgn/gM9PBBbNSgIJSgIJz0wCCc1MAglKBBb/gM5WAgUAAlMCBQACVgIFAALNSgIJSgIJ/4DOVgIFAAJTAgUAAlYCBQACzUoEFv+Az08EEgAEUQQSAAT/gc9PCDCDTggw/4HPTwxKgM1KBBb/zSsECyYECysECyYEC//NKwQLJgQLKgQLJgQL/80rBAsmBAstBAsoBAv/zSYECy0ECyYECyoEC//NKwQLLwQLKAQLLwQL/80mBAstBAsrBAsmBAv/zSsECy8ECy0ECzEEC//NKwQLJgQLJAQLKwQL/84rBAsABCYECwAE/80mBAsrBAsmBAsmBAv/AAKhyj4CDAACPgIMAAI+AgwAAj4CDP8AAqHKPgIMAAI+AgwAAqI+AgwAAj4CDP8AAqHKPgIMAAI+AgwAAqNAAgwAAkACDP8AAqTKPgIMAAI+AgwAAj4CDAACPgIM/wACoco+AgwAAj4CDAACpUACDAACQAIM/wACoso+AgwAAj4CDAACoT4CDAACPgIM/wACoco+AgwAAj4CDAACpkACDAACQAIM/wACoco+AgwAAj4CDAACp0ACDAACoT4CDP+hPgQZAASiPgQZAAT/zkwCDYxMAg2LzEcCDYxHAg2LzkwCDYxMAg2LzEcCDYxHAg3/zkwEGs1HBBrOTAQazUcEGv+KyzcCDYxMAg2LzEcCDYxHAg2LzkwCDYxMAg2LzEcCDYxHAg3/AAgABAACy0oCCP9PBBTKTgIHTwIHzFEEFMpPAgdRAgf/UwQUylQCB1MCB8xMBBTKUQQU/08EFMpPBBROBBRMAgdOAgf/TwQRAAjKTwIEUwIE/1YEFMpTAgdRAgfMTwQUyk4CB08CB/9RAgfKTwIHTgIHTAIHzEoEFMpPAgdTAgf/UQQRAAjKSgIESgIE/08EFMpKAgdKAgfLTAIHykwCB0oEFP/KVgQRUwQRVgQRSgIHSgIH/8pWBBFTBBFWBBFKBBT/TwQRAARRBBEABP9PCCtOCCv/TwgrAATKSgQR/8krCAwACP/JJggMAAj/ySsIDCYIDP/JKwgMKAgM/8krCAwtCAz/ySsIDCQIDP+oxz4QZ/+ixz4QZ/+oxz4IM6lACDP/qMc+CDOjQAgz/6jHPggzqkMIM//KTAQayEcEGspMBBrIRwQa/w==","king":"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","green":"Qk0BAgkIAAAMEQEFFgCeAPYABQkFCxkjKisaIygrGyT/KxwjKCsdJSkrGiMoKxsk/yseJ/8rHyMqKyAm/ysbJP8rHCMoKyElKSsgJv8rGyT/Kx4n/ysiIyorAA8QFgEKEBcCCxEWAwoQFgQMEhYBChAWAgsRFgUNExYGDxUWBw4UGAILERYDChAWCAwSFgcOFBgCCxEWBQ0TFgkPEBb8AAYBGwEwAUUBVwFvAXUBhgGVAaIBqgGyAboBwgHKAc4B4gH2AQoCHgIyAkECSQJUAl8CaAJ7Ao4CoQKxAscCzQLcAugC8gL4Av4CBAMKAxMDGwMjAzADAAAECQcAAAYABIDNTAIQ/4DPTwQhzVECEM5TAxnMVQEHUwIQ/4DPUQQhzU4CEM5KAxnMTAEHTgIQ/4DPTwQhzUwCEM5MAxnMSwEHTAIQ/4DPTgQhzUsCEM5HBCHNTAIQ/4DPTwMZzE4BB0wCEM5LAxnMSQEHSwIQ/4LPTAxl/4HPVgYygFYDGc1VAQdTAhD/gM9OBCHNSwIQhM5HBjL/gs9MCEMAAoDNTAIQ/8soBjEvBjH/yyYGMS0GMf/LIwYxKgYx/8soBjEjBjH/yysGMSYGMf8oDGT/yzQCEDsCEEACEEMCEEACEDsCEP/LMgIQOQIQPgIQQgIQPgIQOQIQ/8svAhA2AhA7AhA/AhA7AhA2AhD/yzQCEDsCEEMCEC8CEDYCEDsCEP/LNwIQOwIQPgIQQwIQPgIQOwIQ/8s0AhA7AhBAAhChQwYy/0wGM8pHBjP/isk0BjOLykcGM/+KyTcGM4vKRwYz/wAGAATKTAII/08EGcpRAgjLUwMRyVUBBVMCCP9RBBnKTgIIy0oDEclMAQVOAgj/TwQZykwCCMtMAxHJSwEFTAII/04EGcpLAgjLRwQZykwCCP9PAxHJTgEFTAIIy0sDEclJAQVLAgj/TAYqAAb/VgYqy1YDEclVAQVTAgj/TgQZyksCCMtHBir/TAYqAATKTAII/4jJKAwM/4jJJgwM/4jJIwwM/4jJKwwM/4jJKAYMIwYM/wAGosdABjL/AAaixzsGMv8ABsdAAhBHAhBMAhD/ykwGM8hHBjP/","midnight":"Qk0BAQUAAAAQEgIFFgDuAEYBAAgFCwAC/wQBA/8FBhv/KQcb/ykIIP8pCRv/KQob/ykLIf8pChv/KQwe/ysGGyMqBxskKgggIyoJGyMrChsjKgshJSoKGyMqDB4nKwAC/wQBA/8FDRv/KQ4b/ykPG/8pEB//KREb/ykSG/8pExv/KRQf/ysNGyMqDhv/Kg8bIyoQHygrERsjKhIb/yoTGyMqFB8oKwAC/wQBA/8FFRv/KRYc/ykXHf8pGB7/KRUb/ykWHP8pGSL/KRob/ysVGyMqFhwlKhcdJioYHicrFRsjKhYcJSoZIiMqGhsjK1IBVQFxAXgBjAGhAcAB1wHuAQUCHwI2AlACcAKKAqECvgLeAvgCDwMsA0ADVQNqA38DmQOxA9ED6wMFBB8EOQRTBG0EhwShBKwEtwTCBM0E2ATjBAsFQQUAAAMHAwAEBwMIBQkAEP8ACM1AAQQ+AQRAAQRCAQRDAQRCAQRDAQRFAQT/zSgIJgAI/80oBBEoBBEoAgcoAgcoAgcoAgf/is40BBSMykwEFIrONAQUjMpMBBT/is40BBSNyygEFCgCCigCCswoAQUoAQXNKAEFKAEF/89MBBLNSgIITAIIz04EEs1MAghOAgj/z08EEs1RAghPAgjPSAQSzU4CCE4CCP/PTAQSzUwCCEwCCM9KBBLNSAIISgII/4LPTAgmgM1MAQRKAQRMAQROAQRPAglTAgn/z1MEEs1PAghOAgjPTAQSzUoCCEwCCP/PTgIIzUwCCEoCCEgCCM9HBBLNTAIITwII/4TPTggmgM1OAQRMAQROAQRPAQRRAQRPAQROAQRKAQT/z0ACCM1CAghDAghFAgjPRwIIzUMCCEcEEv/PRgIIzUICCEYEEs9FAgjNQQIIRQQS/89AAgjNQgIIQwIIRQIIz0cCCM1DAghHAghMAgj/z0oCCM1HAghDAghHAgjPSgIIzUoBBEcBBEoCCUcCCf/PTAIIzU4CCE8CCFECCM9TAgjNTwIIUwQS/89SAgjNTgIIUgQSz1ECCM1NAghRBBL/z0wCCM1OAghPAghRAgjPUwIIzU8CCFMCCFgCCP/PVgIIzVMCCE8CCFMCCITPVggm/89PBBLNUQIIz1MEEs1UAgjPUwQS/89RBBLNTgIIz0oEEs1MAgjPTgQS/89PBBLNTAIIz0wEEs1KAgjPTAQS/89OBBLNSgIIz0cEEs1HAQRIAQRKAglMAgn/z08EEs1OAgjPTAQSzUoCCM9IAghKAgj/gs9MCCaAzUwBBE4BBE8BBFEBBFMBBFEBBE8BBEoBBP/NKAIIKAIINAIIKAIIKAIINAIIKAIINAII/80mAggmAggyAggmAggmAggyAggmAggyAgj/zSQCCCQCCDACCCQCCCQCCDACCCQCCDACCP/NIwIIIwIILwIIIwIIIwIILwIIIwIILwII/80rAggrAgg3AggrAggrAgg3AggmAggrAgj/zSgCCCgCCDQCCCgCCCYCCDICCCYCCDICCP/NJgIIJgIIMgIIJgIIIwIILwIIMgIIJgII/80oAggoAgg0AggoAggkAggwAggmAggyAgj/oUAGG0AGG0AEEf+iQAYbQAYbQAQR/6M+Bhs+Bhs+BBH/pEAGG0AGG0AEEf+hOwYbOwYbOwQR/6U+Bhs+Bhs+BBH/jSgCCozKTAIKi81MAgqMykwCCo3MKAIKjMpMAgqLzUcCCozKTAIK/43OKAIKjMtMAQVMAQWLzkwCCozLTAEFTAEFjc4oAgqMy0wBBY0oAQWLzkcCCozLTAEFTAEF/43OKAIKjMtMAQVMAQWLzkwCCozLTAEFTAEFjc0oAQWOKAEFjc4vAQUvAQUoAQWOKAEFjS8BBS8BBf8=","eattract":"Qk0BAQcAAAAQCAAAFgA2AFYABQgFCwAICw4BCQwOAggLDgMKDQ4ECAsOBQkMDgYICw8HCf8OWABjAG4AeQCBAIkAlACaAKkArgCzALgAxwDWAOUA7gAAAE8IL8pOBBNPBBP/UQgvyk8EE1EEE/9TCC/KVAQTUwQT/0wIL8pRCC//Twgvyk8IL/9OCC/KTAQTTgQT/08ILwAI/8pTBBNRBBPJTwQTSgQT/8grEGf/yCYQZ//IJBBn/wACxz4CDUMCDUcCDQAI/wACxz4CDUUCDUgCDQAI/wACx0ACDUMCDUgCDQAI/8lMCDjHRwg4/4rLNwg4i8dHCDj/","sjob":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBGAFcAZABxAH0AjQChAAAABQkKAAQHAAjOUwIHUQIHTwIHSgIH/89KAgdRAgdTAgeBTwYbAAT/zSsEEgAEKwQSJgQS/80mBBImAggrBhwABP+hyz4IJz4EEz4EE/+iPgQToz4CCaHPPgYdAAT/is83CCiMzEwCCkcCCkwCCkcCCv+MTAIKRwIKTAIKis83Bh6LykcEFP8=","sruns":"Qk0BAQYAAAAgAQABFgAaACIAAAgFCwABAgMqAHIAlgCzAAAABQkEBwMIQwIKQwEERwEEzUMBBEcBBEoBBEcBBM5DAQRHAQRKAQRPAQTPUwEEVgEEWwEEXwEEVgIJUwIJVgIJgVsEFYBTAglRAglPAgn/AAjOKwIKAAIrAgorAgorAgomAgorAgowBBYmAgomAgorAgr/AAihPgQXos5DBBehzz4GI6NABBeiPgQXoT4CC/+NzSgCDIxMAgyNKAIMjEwCDI3OKAIMKAIMKAEGKAEGKAEGKAEGis83BBiNzCgCDIrPNwQYPgIMjcwoAgyKzzcCDP8=","smissed":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEEASABSAAAAAwcHAM5YAglWAglTAQNRAQNPAQNMAQOCzUAILf8ACM0oCC3/octACC+iNAgv/0wCDEcCDEwCDAACis80CDD/","sover":"Qk0BAQUAAAAQBAABFgAmAEQAAAgFCwAECP8BBQkMAgYKDQMHCw5OAFoAcQB8AIMAjwCXAJ8ApgC0AL4AyADOAN4A5wAAAAUJCgAIAAQHzk8ECwAEUQQLAAT/zlMEEM1UAgZTAgbOTAQQzFECBlECBv+BzU8II4PMTggj/4VPCB8ACP/NKwQLAAQmBAsABP/LKwgkLQgk/8smCCQmCCT/yysIHwAI/6HNPgQTAASiPgQTAAT/ocs+CCejQAgn/6HLPggnoj4IJ/+kyjcQT/9MBBTKRwQUzEwEFMpHBBT/y0wIKMlHCCj/is43CCiLyUcIKP8=","sbest":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBoAIoAmACoALEAwQDWAAAABQkEBwoAz1sCCc1aAQRYAQRWAQRUAQRTAQRRAQTPWwEEzVoBBFgBBFYBBFQBBFMBBFEBBE8BBP/PWgEEzVsBBFYBBFgBBFMBBFQBBE8BBFEBBIHPWwYdAAL/zSsEEiYEEisEEiYEEv/NJgQSJgIIJgIIKwYcAAL/ocs+CCc+CCf/oj4EE6M+BBOhzz4GHQAC/4rONwQUjcooBBSKzj4EFI3KKAQU/43KKAIKKAIKKAEFKAEFKAEFKAEFis83CCj/","slost":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEAATABaAAAABQAEAM5TAgpRAQTNTwIKzEwDD8tKAw/KQwUV/8srBBQABAACKwYg/6HKPgQXAAQAAqI3BiP/zUwCDEcCDMxMAxLLRwMSykwGJP8=","stilt":"Qk0BAQYAAAAQAQAAFgAaACIAAAgFCwABAgMmADcARgBQAAAABgwACAAByzsCCTQBAwACLwIJ/84oBBUAAi4CCQACKAYh/wACoc80BiMACP+NzygBBgABKAEGAAHOLwEGAAEoAQYoAQYAAY7NKAEGAAHMKAEGAALLKAEGAAH/","sback0":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAGoAigAAAIfPTwQehk4BBUwBBodOAg2GTwEGTwEFh08CDoZRAQVRAQWHTAIOhlMBBVQBBodTAg2GUQEGTwEFh1ECDoZPAQVOAQWHTwQf/8grBB4mAg4mAg0rBB8tBB4rAg4rAg0mBB8mAg0rBB//AAGMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLzkwCEf8=","sback1":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAHoAkQAAAIfPSgINhkcBBkMBBUcBBUoBBkwBBUcBBUMBBkcBBUUBBUMBBkIBBUABBYdFAg6GQQEFRQEGh0YCDYZCAQZGAQWHRwIOhkMBBUcBBUUBBkMBBUIBBUABBv/IKwYvKAYvKAINKAQfKAINKAQfKAYv/wABjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi85MAhH/","sback2":"Qk0BBAQEBAU8AQAAFgAaACAABgkFCwAB/wIiAG4AiwAAAIfPTAYWhksCBodLBA6GTAIFh08EDoZTAgZVAgVTAgZRAgWHTwQOhk4CBkwCBUoCBk4CBYdRBA6GUwIGVQIFUwIGUQIFh08EDkwGF//IKAYWIwYXKAYWKAYXKAYWJgYXJgYWKAYXKAww/0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi0wEEYxHAgmLRwQRjEwCCItMBBGMRwIJi0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi85MBhr/"}},"sound":{"events":{"LAUNCH":{"fx":6,"fam":null,"does":"-"},"RAIL":{"fx":27,"fam":null,"does":"-"},"ROLLBACK":{"fx":29,"fam":null,"does":"-"},"TRAP":{"fx":30,"fam":0,"does":"-"},"HOME":{"fx":32,"fam":null,"does":"-"},"UP":{"fx":33,"fam":null,"does":"-"},"ROUND":{"fx":34,"fam":null,"does":"-"},"POINTS":{"fx":26,"fam":null,"does":"-"},"LEVER":{"fx":22,"fam":0,"does":"-"},"HUNT":{"fx":35,"fam":1,"does":"-"},"KEY":{"fx":16,"fam":0,"does":"-"},"CUP":{"fx":11,"fam":0,"does":"-"},"BOB":{"fx":14,"fam":null,"does":"-"},"STRIKE":{"fx":25,"fam":null,"does":"-"},"WHEEL":{"fx":9,"fam":0,"does":"-"},"VANE":{"fx":41,"fam":null,"does":"-"},"SPIN":{"fx":15,"fam":null,"does":"-"},"HOOT":{"fx":42,"fam":null,"does":"-"},"MOUSE":{"fx":43,"fam":0,"does":"-"},"LATCHED":{"fx":47,"fam":null,"does":"-"},"UNLATCHED":{"fx":48,"fam":null,"does":"-"},"MICE":{"fx":46,"fam":null,"does":"-"},"UNDER":{"fx":49,"fam":null,"does":"-"},"POPUP":{"fx":50,"fam":null,"does":"-"},"GRAB":{"fx":53,"fam":null,"does":"stop"},"PICK":{"fx":54,"fam":0,"does":"-"},"SONG":{"fx":57,"fam":null,"does":"song"},"SONGEND":{"fx":58,"fam":null,"does":"under"},"JOB":{"fx":null,"fam":null,"does":"sting=sjob"},"CUCKOO":{"fx":51,"fam":null,"does":"-"},"BIRD":{"fx":52,"fam":null,"does":"-"},"MIDNIGHT":{"fx":null,"fam":null,"does":"cut=midnight"},"STROKE":{"fx":59,"fam":1,"does":"-"},"RUNS":{"fx":null,"fam":null,"does":"cut=clock+,sting=sruns"},"MISSED":{"fx":null,"fam":null,"does":"cut=clock+,sting=smissed"},"SLIP":{"fx":40,"fam":null,"does":"-"},"CAUGHT":{"fx":72,"fam":1,"does":"-"},"SPRING":{"fx":74,"fam":null,"does":"-"},"TURNBACK":{"fx":null,"fam":null,"does":"sting=sback0+"},"FORWARD":{"fx":76,"fam":null,"does":"-"},"SAVED":{"fx":75,"fam":null,"does":"-"},"OUTLANE":{"fx":71,"fam":null,"does":"-"},"NUDGE":{"fx":77,"fam":null,"does":"-"},"TILTWARN":{"fx":78,"fam":null,"does":"-"},"TILT":{"fx":79,"fam":null,"does":"sting=stilt"},"LOST":{"fx":null,"fam":null,"does":"sting=slost"},"GAMEOVER":{"fx":null,"fam":null,"does":"cut=eattract,sting=sover"},"SERVE":{"fx":8,"fam":null,"does":"-"},"FLIP":{"fx":null,"fam":null,"does":"-"},"HEAD":{"fx":null,"fam":null,"does":"-"},"TARGET":{"fx":null,"fam":null,"does":"-"},"DRAIN":{"fx":null,"fam":null,"does":"-"},"KEY_LEFT":{"fx":0,"fam":null,"does":"-"},"KEY_LEFT_TOP":{"fx":2,"fam":null,"does":"-"},"KEY_RIGHT":{"fx":1,"fam":null,"does":"-"},"KEY_RIGHT_CLAW":{"fx":3,"fam":null,"does":"-"},"KEY_UP":{"fx":4,"fam":null,"does":"-"},"WINDING":{"fx":5,"fam":null,"does":"-"},"RAIL_JOINT":{"fx":28,"fam":null,"does":"-"},"FIRST_LAUNCH":{"fx":7,"fam":null,"does":"-"}},"sfx":["flipl","flipr","fliptop","flipclaw","flipup","wind","launch","stopped","serve","wheel0","wheel1","cup0","cup1","cup2","bob","spin","key0","key1","key2","key3","key4","key5","lever0","lever1","lever2","strike","points","rail","railjoint","rollback","trap0","trap1","home","up","round","hunt1","hunt2","hunt3","hunt4","hunt5","slip","vane","hoot","mouse0","mouse1","mouse2","mice","latched","unlatched","under","popup","cuckoo","bird","grab","pick0","pick1","pick2","throw","songend","stroke1","stroke2","stroke3","stroke4","stroke5","stroke6","stroke7","stroke8","stroke9","stroke10","stroke11","stroke12","outlane","caught1","caught2","spring","saved","forward","nudge","tiltwarn","tilt"],"prio":[1,1,1,1,1,2,4,4,4,3,3,3,3,3,3,3,3,3,3,3,3,3,5,5,5,5,3,4,1,4,5,5,5,5,5,5,5,5,5,5,4,3,5,5,5,5,3,6,4,5,5,6,6,6,6,6,6,5,3,6,6,6,6,6,6,6,6,6,6,6,6,5,6,6,6,6,6,2,6,7]},"show":{"chunk":"AQcFBAEKBg8QERITAQADAAcADwAfAB4AHAAYABAAAAAGBAAGBxQVFhkYFwEAAgAEAAgAEAAgAAMIAgQCAAECAQACAAQAAgADCAMEAwMEBQEAAgAEAAIAAwgGAwQJCgsBAAIABAADEAEDAQYHCAEAAgAEAAMIBwMFDg0MAQACAAQAhw==","lamps":[["levers",0],["levers",1],["levers",2],["dest",0],["dest",1],["dest",2],["wish",0],["wish",1],["wish",2],["songs",0],["songs",1],["songs",2],["back",0],["back",1],["back",2],["jobs",0],["jobs",1],["jobs",2],["jobs",3],["jobs",4],["keys",0],["keys",1],["keys",2],["keys",3],["keys",4],["keys",5]],"pages":["atitle","atplay","open1","open2","open3","high","athelp"],"legs":6,"wait":12,"speed":2,"hold":18,"page":105},"help":{"chunk":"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","rows":[9,20],"font":"AAAAAAAAAAAAMDAwMAAwAABsbAAAAAAAAGz8bPxsAAAwfPB4PPgwAADEyBAgTIwAAHDYcOzYdgAAMDAAAAAAABwwMDAwMBwAOAwMDAwMOAAAKBB8ECgAAAAAMDD8MDAAAAAAAAAwMGAAAAAAeAAAAAAAAAAAMDAAAAwYGDBgwAAAcNjY2NhwAAAwcDAwMHgAAHDYGDBg+AAA8BhwGNhwAAAYOFjY+BgAAPjA8BjYcAAAOGDw2NhwAAD4GDAwYGAAAHDYcNjYcAAAcNjYeDDgAAAAMDAAMDAAAAAwMAAwMGAAABhgwGAYAAAAAHgAeAAAAABgGAwYYAAAeMwYMAAwAAB4zNzcwHgAAHjMzPzMzAAA+Mz4zMz4AAB4zMDAzHgAAPjMzMzM+AAA/MD4wMD8AAD8wPjAwMAAAHjMwNzMeAAAzMz8zMzMAAD8MDAwMPwAABwMDAzMeAAAzNjw8NjMAADAwMDAwPwAAMbu1sbGxgAAzOzs3NzMAAB4zMzMzHgAAPjMzPjAwAAAeMzMzNx4HAD4zMz42MwAAHjMcBzMeAAA/DAwMDAwAADMzMzMzHgAAMzMzMx4MAAAxsbW1tZsAADMzHh4zMwAAMzMeDAwMAAA/AwYMGD8ADwwMDAwMDwAAMBgYDAYDAA8DAwMDAw8AAAweMwAAAAAAAAAAAAAAP8AYDAAAAAAAAAA+Ax8zHwAwMD4zMzM+AAAAHjMwMx4AAwMfMzMzHwAAAB4zPzAeAA4YPhgYGBgAAAAfMzMfAx4wMD4zMzMzAAwADAwMDAwABgAGBgYGBhwwMDM2PDYzAAwMDAwMDAwAAAA/tbW1tYAAAD4zMzMzAAAAHjMzMx4AAAA+MzMzPjAAAB8zMzMfAwAANzgwMDAAAAAfMB4DPgAAGD4YGBgOAAAAMzMzMx8AAAAzMzMeDAAAADGxtbWbAAAAMx4MHjMAAAAzMzMfAxwAAD8GDBg/AAcMDBgMDAcADAwMDAwMDAA4DAwGDAw4AAAAABmzAAAAA=="}});
