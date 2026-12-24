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
Flip.data("escapement", {"table":{"abi":1,"ball_r":2048,"bird":{"r":4352,"x":13312,"y":33792},"blobs":{"map0":[0,51200],"patch:latch":[64000,169],"patch:mouse":[64169,68],"regions":[51200,12800]},"bob":{"path":[[119,19456,239,-1],[358,19453,239,-4],[596,19447,238,-7],[834,19438,238,-10],[1072,19426,237,-13],[1308,19412,236,-16],[1544,19395,235,-19],[1778,19375,234,-21],[2011,19352,232,-24],[2243,19326,231,-27],[2473,19298,229,-29],[2701,19268,227,-32],[2927,19235,225,-34],[3151,19199,223,-37],[3372,19162,220,-39],[3591,19122,218,-41],[3808,19080,215,-43],[4022,19036,212,-45],[4233,18990,209,-47],[4441,18942,206,-48],[4645,18893,203,-50],[4847,18843,200,-51],[5045,18791,196,-53],[5239,18737,193,-54],[5430,18683,189,-55],[5618,18627,185,-56],[5801,18571,181,-57],[5980,18514,177,-57],[6156,18457,173,-58],[6327,18399,169,-58],[6494,18340,165,-58],[6657,18282,161,-58],[6815,18223,156,-58],[6969,18165,152,-58],[7118,18107,147,-58],[7263,18049,143,-57],[7404,17992,138,-57],[7539,17936,133,-56],[7670,17880,129,-55],[7796,17826,124,-54],[7918,17772,119,-53],[8034,17720,114,-52],[8146,17669,109,-50],[8252,17619,104,-49],[8354,17571,99,-47],[8451,17525,94,-45],[8543,17480,89,-44],[8630,17437,84,-42],[8712,17397,79,-40],[8788,17358,74,-38],[8860,17322,69,-35],[8927,17287,64,-33],[8988,17255,59,-31],[9045,17226,54,-28],[9096,17199,49,-26],[9142,17174,44,-23],[9183,17152,39,-21],[9219,17133,33,-18],[9250,17116,28,-15],[9276,17103,23,-13],[9296,17091,18,-10],[9312,17083,13,-7],[9322,17077,8,-4],[9327,17075,3,-1],[9327,17075,-3,1],[9322,17077,-8,4],[9312,17083,-13,7],[9296,17091,-18,10],[9276,17103,-23,13],[9250,17116,-28,15],[9219,17133,-33,18],[9183,17152,-39,21],[9142,17174,-44,23],[9096,17199,-49,26],[9045,17226,-54,28],[8988,17255,-59,31],[8927,17287,-64,33],[8860,17322,-69,35],[8788,17358,-74,38],[8712,17397,-79,40],[8630,17437,-84,42],[8543,17480,-89,44],[8451,17525,-94,45],[8354,17571,-99,47],[8252,17619,-104,49],[8146,17669,-109,50],[8034,17720,-114,52],[7918,17772,-119,53],[7796,17826,-124,54],[7670,17880,-129,55],[7539,17936,-133,56],[7404,17992,-138,57],[7263,18049,-143,57],[7118,18107,-147,58],[6969,18165,-152,58],[6815,18223,-156,58],[6657,18282,-161,58],[6494,18340,-165,58],[6327,18399,-169,58],[6156,18457,-173,58],[5980,18514,-177,57],[5801,18571,-181,57],[5618,18627,-185,56],[5430,18683,-189,55],[5239,18737,-193,54],[5045,18791,-196,53],[4847,18843,-200,51],[4645,18893,-203,50],[4441,18942,-206,48],[4233,18990,-209,47],[4022,19036,-212,45],[3808,19080,-215,43],[3591,19122,-218,41],[3372,19162,-220,39],[3151,19199,-223,37],[2927,19235,-225,34],[2701,19268,-227,32],[2473,19298,-229,29],[2243,19326,-231,27],[2011,19352,-232,24],[1778,19375,-234,21],[1544,19395,-235,19],[1308,19412,-236,16],[1072,19426,-237,13],[834,19438,-238,10],[596,19447,-238,7],[358,19453,-239,4],[119,19456,-239,1]],"r":4864,"x":57856,"y":46694},"catch":[5632,186163],"cell":[2,2],"cols":160,"cups":[[11776,47923],[20992,31949],[31232,54682]],"displays":[[8,8,136,56],[104,440,232,488]],"drawer":[35840,82944],"flippers":[{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":10968,"name":"left","px":28160,"py":182477,"rb":3738,"rest":86,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":10968,"name":"right","px":53760,"py":182477,"rb":3738,"rest":426,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":11359,"name":"top","px":5632,"py":63283,"rb":3738,"rest":73,"rt":2918,"swing":162,"taper":4727,"tcos":16341,"tsin":1182},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":11772,"name":"claw","px":76288,"py":114278,"rb":3738,"rest":421,"rt":2918,"swing":162,"taper":4561,"tcos":16344,"tsin":1140}],"launch":[[77824,184320],[78848,132096],[78848,76800],[77824,46080],[77824,29491],[75264,17203],[69120,9216],[60928,6144],[59392,9216]],"mice":[175,197,219],"name":"ESCAPEMENT","normals":[[16384,0],[16305,1606],[16069,3196],[15679,4756],[15137,6270],[14449,7723],[13623,9102],[12665,10394],[11585,11585],[10394,12665],[9102,13623],[7723,14449],[6270,15137],[4756,15679],[3196,16069],[1606,16305],[0,16384],[-1606,16305],[-3196,16069],[-4756,15679],[-6270,15137],[-7723,14449],[-9102,13623],[-10394,12665],[-11585,11585],[-12665,10394],[-13623,9102],[-14449,7723],[-15137,6270],[-15679,4756],[-16069,3196],[-16305,1606],[-16384,0],[-16305,-1606],[-16069,-3196],[-15679,-4756],[-15137,-6270],[-14449,-7723],[-13623,-9102],[-12665,-10394],[-11585,-11585],[-10394,-12665],[-9102,-13623],[-7723,-14449],[-6270,-15137],[-4756,-15679],[-3196,-16069],[-1606,-16305],[0,-16384],[1606,-16305],[3196,-16069],[4756,-15679],[6270,-15137],[7723,-14449],[9102,-13623],[10394,-12665],[11585,-11585],[12665,-10394],[13623,-9102],[14449,-7723],[15137,-6270],[15679,-4756],[16069,-3196],[16305,-1606]],"patches":[{"blob":"patch:latch","ch":13,"cw":13,"cx0":9,"cy0":237,"kind":"gate","name":"latch"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":79,"kind":"drop","name":"mouse 0"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":90,"kind":"drop","name":"mouse 1"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":101,"kind":"drop","name":"mouse 2"}],"piece_first":{"left":6,"right":17,"siding":0,"up":3},"piece_last":{"left":16,"right":29,"siding":2,"up":5},"reg_cell":4,"reg_cols":80,"reg_rows":160,"regions":{"BIRD":28,"BOARD":16,"BODY":26,"BOX":14,"BUMPER1":2,"BUMPER2":3,"BUMPER3":4,"CLOCK":15,"DRAIN":25,"KEY0":5,"KEY1":6,"KEY2":7,"KEY3":8,"KEY4":9,"KEY5":10,"LAST_EDGE":25,"LAST_WALL":16,"LEVER0":11,"LEVER1":12,"LEVER2":13,"NONE":0,"OUTLANE":19,"RAMP":20,"ROUND":22,"RUN":23,"SIDING":21,"SLING_L":1,"SLING_R":255,"SPIN":17,"STANDUP1":5,"STANDUP4":16,"SWEEP":29,"VANE":18,"WELL":24,"WHEEL0":26,"WHEEL1":27},"rows":320,"segs":[{"bck":4,"fwd":0,"len":6476,"piece":"siding","ux":-5181,"uy":-15543,"x":52736,"y":97075},{"bck":0,"fwd":0,"len":6656,"piece":"siding","ux":-6302,"uy":-15124,"x":50688,"y":90931},{"bck":0,"fwd":1,"len":5285,"piece":"siding","ux":-9523,"uy":-13332,"x":48128,"y":84787},{"bck":4,"fwd":0,"len":14134,"piece":"up","ux":-297,"uy":-16381,"x":48896,"y":115507},{"bck":0,"fwd":0,"len":11718,"piece":"up","ux":-1432,"uy":-16321,"x":48640,"y":101376},{"bck":0,"fwd":1,"len":9565,"piece":"up","ux":-4385,"uy":-15786,"x":47616,"y":89702},{"bck":5,"fwd":0,"len":8434,"piece":"left","ux":-7957,"uy":-14322,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":9252,"piece":"left","ux":-14506,"uy":-7616,"x":40960,"y":73114},{"bck":0,"fwd":0,"len":8215,"piece":"left","ux":-16338,"uy":-1225,"x":32768,"y":68813},{"bck":0,"fwd":8,"len":3078,"piece":"left","ux":-16125,"uy":2902,"x":24576,"y":68198},{"bck":8,"fwd":0,"len":7327,"piece":"left","ux":-16125,"uy":2902,"x":21547,"y":68744},{"bck":0,"fwd":0,"len":8060,"piece":"left","ux":-14570,"uy":7493,"x":14336,"y":70042},{"bck":0,"fwd":0,"len":7062,"piece":"left","ux":-4751,"uy":15680,"x":7168,"y":73728},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":80486},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":105370},{"bck":0,"fwd":0,"len":11197,"piece":"left","ux":10489,"uy":12587,"x":5120,"y":130253},{"bck":0,"fwd":2,"len":11866,"piece":"left","ux":7776,"uy":14421,"x":12288,"y":138854},{"bck":5,"fwd":0,"len":7805,"piece":"right","ux":5374,"uy":-15478,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":7609,"piece":"right","ux":14333,"uy":-7938,"x":47616,"y":73114},{"bck":0,"fwd":0,"len":12932,"piece":"right","ux":16217,"uy":-2335,"x":54272,"y":69427},{"bck":0,"fwd":9,"len":4145,"piece":"right","ux":14049,"uy":-8429,"x":67072,"y":67584},{"bck":9,"fwd":0,"len":4215,"piece":"right","ux":14049,"uy":-8429,"x":70626,"y":65452},{"bck":0,"fwd":0,"len":7533,"piece":"right","ux":7238,"uy":-14699,"x":74240,"y":63283},{"bck":0,"fwd":0,"len":10448,"piece":"right","ux":401,"uy":-16379,"x":77568,"y":56525},{"bck":0,"fwd":0,"len":16589,"piece":"right","ux":0,"uy":-16384,"x":77824,"y":46080},{"bck":0,"fwd":0,"len":12552,"piece":"right","ux":-3342,"uy":-16040,"x":77824,"y":29491},{"bck":0,"fwd":0,"len":10077,"piece":"right","ux":-9990,"uy":-12986,"x":75264,"y":17203},{"bck":0,"fwd":0,"len":8749,"piece":"right","ux":-15341,"uy":-5753,"x":69120,"y":9216},{"bck":0,"fwd":0,"len":8709,"piece":"right","ux":-16374,"uy":578,"x":60928,"y":6144},{"bck":0,"fwd":3,"len":9399,"piece":"right","ux":-14280,"uy":8032,"x":52224,"y":6451}],"under":[[6144,73114],[7680,80486],[17920,72499],[16896,61440],[5632,54682],[5120,54682]],"up_out":[45312,12595],"wait":[77824,184320],"wheels":[{"r":6400,"spin":190,"x":23552,"y":160973},{"r":5888,"spin":-190,"x":62976,"y":153600}],"world":[320,640]},"tablebin":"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","K":{"RATE":140,"G":4,"DRAG_SH":11,"VMAX":1568,"SUB_V":1930,"E_WALL":115,"E_RUBBER":115,"E_KICK":128,"E_FLIP":90,"SKIN":24,"FLIP_REST":128,"FRIC_N":1,"KICK_MIN":33,"BUMP_V":512,"SLING_MIN":37,"SLING_V":256,"REST_V":33,"CREEP_V":52,"PUSH_SH":7,"PUSH_MAX":20,"SWING":[162,162,162,162],"W_UP":18,"ACC_UP":18,"W_DN":7,"ACC_DN":2,"CAP0":0,"CAP_U1":2048,"CAP_K1":58,"CAP_K2":141,"WCAP_K":17,"WCAP_MIN":4,"W_SOFT":1,"ACC_UP2":18,"K_W":402,"FBOX":17408,"FBOX_FIT":1,"FBOX_PAD":5632,"CAP_SCALE":0,"NUDGE":147,"NUDGE_COOL":40,"TILT_ADD":420,"TILT_MAX":1000,"SERVE_T":98,"STEPS":4,"TENTH":14,"BIRD_E":166,"BIRD_V":400,"E_WHEEL":115,"WHEEL_MIN":73,"WHEEL_KICK":110,"WHEEL_GRIP":90,"E_BOB":128,"BOB_MIN":37,"RAIL_G":5898,"RAMP_MIN":219,"SIDING_MIN":110,"VANE_MIN":146,"ROUND_MIN":73,"TRAP_VY":55,"PULL_MAX":126,"PULL_K":201,"LAUNCH_V":48,"LAUNCH_VY":329,"DRAWER_V":421,"POPUP_V":37,"SPRING_V":951,"CATCH_SAVE":77,"CATCH_BACK":126,"HOLD_BOX":336,"HOLD_WAKE":168,"HOLD_MIDNIGHT":420,"HOLD_RUNS":490,"HOLD_MISSED":187,"HOLD_TILT":234,"REWIND":161,"JUMP":6272,"STILL_T":15,"STILL_V":32,"SHAKE_VX":110,"SHAKE_VY":366,"SONG_T":300,"BIRD_T":200,"SAVE_MORE":50,"MICE_T":200,"HUNT_T":90,"STROKE_T":4,"HOOT_T":6,"BOARD_T":3,"LAUNCH_LEGS":[[51,20,-1024],[55,0,-1005],[30,-34,-1024],[17,0,-976],[12,-213,-1024],[10,-614,-799],[9,-910,-341],[3,-512,1024]],"UNDER_LEGS":[[27,57,273],[47,218,-170],[41,-25,-270],[47,-240,-144],[2,-256,0]],"WHEEL_V":[347,-347],"SEG_G":[-22,-21,-19,-23,-23,-22,-20,-11,-2,4,4,11,22,23,23,18,20,-22,-11,-3,-12,-12,-21,-23,-23,-23,-18,-8,2,11],"NIGHTS":[[4,3,1,3,2,100,150,0,1,3,450,234],[5,3,1,3,3,80,130,0,1,3,400,253],[6,3,2,4,4,60,110,180,2,3,350,275],[6,3,2,4,4,40,90,120,2,3,300,302],[6,3,2,5,4,40,70,120,2,2,250,334],[6,3,2,5,4,40,60,120,2,2,250,360]]},"TAB":{"SIN":[0,101,201,302,402,503,603,704,804,904,1005,1105,1205,1306,1406,1506,1606,1706,1806,1906,2006,2105,2205,2305,2404,2503,2603,2702,2801,2900,2999,3098,3196,3295,3393,3492,3590,3688,3786,3883,3981,4078,4176,4273,4370,4467,4563,4660,4756,4852,4948,5044,5139,5235,5330,5425,5520,5614,5708,5803,5897,5990,6084,6177,6270,6363,6455,6547,6639,6731,6823,6914,7005,7096,7186,7276,7366,7456,7545,7635,7723,7812,7900,7988,8076,8163,8250,8337,8423,8509,8595,8680,8765,8850,8935,9019,9102,9186,9269,9352,9434,9516,9598,9679,9760,9841,9921,10001,10080,10159,10238,10316,10394,10471,10549,10625,10702,10778,10853,10928,11003,11077,11151,11224,11297,11370,11442,11514,11585,11656,11727,11797,11866,11935,12004,12072,12140,12207,12274,12340,12406,12472,12537,12601,12665,12729,12792,12854,12916,12978,13039,13100,13160,13219,13279,13337,13395,13453,13510,13567,13623,13678,13733,13788,13842,13896,13949,14001,14053,14104,14155,14206,14256,14305,14354,14402,14449,14497,14543,14589,14635,14680,14724,14768,14811,14854,14896,14937,14978,15019,15059,15098,15137,15175,15213,15250,15286,15322,15357,15392,15426,15460,15493,15525,15557,15588,15619,15649,15679,15707,15736,15763,15791,15817,15843,15868,15893,15917,15941,15964,15986,16008,16029,16049,16069,16088,16107,16125,16143,16160,16176,16192,16207,16221,16235,16248,16261,16273,16284,16295,16305,16315,16324,16332,16340,16347,16353,16359,16364,16369,16373,16376,16379,16381,16383,16384,16384,16384,16383,16381,16379,16376,16373,16369,16364,16359,16353,16347,16340,16332,16324,16315,16305,16295,16284,16273,16261,16248,16235,16221,16207,16192,16176,16160,16143,16125,16107,16088,16069,16049,16029,16008,15986,15964,15941,15917,15893,15868,15843,15817,15791,15763,15736,15707,15679,15649,15619,15588,15557,15525,15493,15460,15426,15392,15357,15322,15286,15250,15213,15175,15137,15098,15059,15019,14978,14937,14896,14854,14811,14768,14724,14680,14635,14589,14543,14497,14449,14402,14354,14305,14256,14206,14155,14104,14053,14001,13949,13896,13842,13788,13733,13678,13623,13567,13510,13453,13395,13337,13279,13219,13160,13100,13039,12978,12916,12854,12792,12729,12665,12601,12537,12472,12406,12340,12274,12207,12140,12072,12004,11935,11866,11797,11727,11656,11585,11514,11442,11370,11297,11224,11151,11077,11003,10928,10853,10778,10702,10625,10549,10471,10394,10316,10238,10159,10080,10001,9921,9841,9760,9679,9598,9516,9434,9352,9269,9186,9102,9019,8935,8850,8765,8680,8595,8509,8423,8337,8250,8163,8076,7988,7900,7812,7723,7635,7545,7456,7366,7276,7186,7096,7005,6914,6823,6731,6639,6547,6455,6363,6270,6177,6084,5990,5897,5803,5708,5614,5520,5425,5330,5235,5139,5044,4948,4852,4756,4660,4563,4467,4370,4273,4176,4078,3981,3883,3786,3688,3590,3492,3393,3295,3196,3098,2999,2900,2801,2702,2603,2503,2404,2305,2205,2105,2006,1906,1806,1706,1606,1506,1406,1306,1205,1105,1005,904,804,704,603,503,402,302,201,101,0,-101,-201,-302,-402,-503,-603,-704,-804,-904,-1005,-1105,-1205,-1306,-1406,-1506,-1606,-1706,-1806,-1906,-2006,-2105,-2205,-2305,-2404,-2503,-2603,-2702,-2801,-2900,-2999,-3098,-3196,-3295,-3393,-3492,-3590,-3688,-3786,-3883,-3981,-4078,-4176,-4273,-4370,-4467,-4563,-4660,-4756,-4852,-4948,-5044,-5139,-5235,-5330,-5425,-5520,-5614,-5708,-5803,-5897,-5990,-6084,-6177,-6270,-6363,-6455,-6547,-6639,-6731,-6823,-6914,-7005,-7096,-7186,-7276,-7366,-7456,-7545,-7635,-7723,-7812,-7900,-7988,-8076,-8163,-8250,-8337,-8423,-8509,-8595,-8680,-8765,-8850,-8935,-9019,-9102,-9186,-9269,-9352,-9434,-9516,-9598,-9679,-9760,-9841,-9921,-10001,-10080,-10159,-10238,-10316,-10394,-10471,-10549,-10625,-10702,-10778,-10853,-10928,-11003,-11077,-11151,-11224,-11297,-11370,-11442,-11514,-11585,-11656,-11727,-11797,-11866,-11935,-12004,-12072,-12140,-12207,-12274,-12340,-12406,-12472,-12537,-12601,-12665,-12729,-12792,-12854,-12916,-12978,-13039,-13100,-13160,-13219,-13279,-13337,-13395,-13453,-13510,-13567,-13623,-13678,-13733,-13788,-13842,-13896,-13949,-14001,-14053,-14104,-14155,-14206,-14256,-14305,-14354,-14402,-14449,-14497,-14543,-14589,-14635,-14680,-14724,-14768,-14811,-14854,-14896,-14937,-14978,-15019,-15059,-15098,-15137,-15175,-15213,-15250,-15286,-15322,-15357,-15392,-15426,-15460,-15493,-15525,-15557,-15588,-15619,-15649,-15679,-15707,-15736,-15763,-15791,-15817,-15843,-15868,-15893,-15917,-15941,-15964,-15986,-16008,-16029,-16049,-16069,-16088,-16107,-16125,-16143,-16160,-16176,-16192,-16207,-16221,-16235,-16248,-16261,-16273,-16284,-16295,-16305,-16315,-16324,-16332,-16340,-16347,-16353,-16359,-16364,-16369,-16373,-16376,-16379,-16381,-16383,-16384,-16384,-16384,-16383,-16381,-16379,-16376,-16373,-16369,-16364,-16359,-16353,-16347,-16340,-16332,-16324,-16315,-16305,-16295,-16284,-16273,-16261,-16248,-16235,-16221,-16207,-16192,-16176,-16160,-16143,-16125,-16107,-16088,-16069,-16049,-16029,-16008,-15986,-15964,-15941,-15917,-15893,-15868,-15843,-15817,-15791,-15763,-15736,-15707,-15679,-15649,-15619,-15588,-15557,-15525,-15493,-15460,-15426,-15392,-15357,-15322,-15286,-15250,-15213,-15175,-15137,-15098,-15059,-15019,-14978,-14937,-14896,-14854,-14811,-14768,-14724,-14680,-14635,-14589,-14543,-14497,-14449,-14402,-14354,-14305,-14256,-14206,-14155,-14104,-14053,-14001,-13949,-13896,-13842,-13788,-13733,-13678,-13623,-13567,-13510,-13453,-13395,-13337,-13279,-13219,-13160,-13100,-13039,-12978,-12916,-12854,-12792,-12729,-12665,-12601,-12537,-12472,-12406,-12340,-12274,-12207,-12140,-12072,-12004,-11935,-11866,-11797,-11727,-11656,-11585,-11514,-11442,-11370,-11297,-11224,-11151,-11077,-11003,-10928,-10853,-10778,-10702,-10625,-10549,-10471,-10394,-10316,-10238,-10159,-10080,-10001,-9921,-9841,-9760,-9679,-9598,-9516,-9434,-9352,-9269,-9186,-9102,-9019,-8935,-8850,-8765,-8680,-8595,-8509,-8423,-8337,-8250,-8163,-8076,-7988,-7900,-7812,-7723,-7635,-7545,-7456,-7366,-7276,-7186,-7096,-7005,-6914,-6823,-6731,-6639,-6547,-6455,-6363,-6270,-6177,-6084,-5990,-5897,-5803,-5708,-5614,-5520,-5425,-5330,-5235,-5139,-5044,-4948,-4852,-4756,-4660,-4563,-4467,-4370,-4273,-4176,-4078,-3981,-3883,-3786,-3688,-3590,-3492,-3393,-3295,-3196,-3098,-2999,-2900,-2801,-2702,-2603,-2503,-2404,-2305,-2205,-2105,-2006,-1906,-1806,-1706,-1606,-1506,-1406,-1306,-1205,-1105,-1005,-904,-804,-704,-603,-503,-402,-302,-201,-101],"ATAN":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16,8,5,3,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,16,11,8,6,5,4,3,3,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,16,13,10,8,7,6,5,4,4,3,3,3,2,2,2,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,16,14,11,9,8,7,6,5,5,4,4,4,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,1,1,1,1,1,16,14,12,10,9,8,7,6,6,5,5,4,4,4,3,3,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,2,16,14,13,11,10,9,8,7,7,6,6,5,5,4,4,4,4,3,3,3,3,3,3,3,2,2,2,2,2,2,2,2,16,15,13,12,11,10,9,8,7,7,6,6,5,5,5,4,4,4,4,4,3,3,3,3,3,3,3,3,2,2,2,2,16,15,14,12,11,10,9,9,8,7,7,6,6,6,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,3,3,3,16,15,14,13,12,11,10,9,9,8,7,7,7,6,6,6,5,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,16,15,14,13,12,11,10,10,9,9,8,8,7,7,6,6,6,5,5,5,5,5,4,4,4,4,4,4,3,3,3,3,16,15,14,13,12,12,11,10,10,9,8,8,8,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,4,3,16,15,14,14,13,12,11,11,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,16,15,14,14,13,12,12,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,5,4,4,4,4,16,15,15,14,13,13,12,11,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,6,5,5,5,5,5,5,4,4,16,15,15,14,13,13,12,12,11,10,10,10,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,5,16,15,15,14,14,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,6,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,5,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,16,15,15,14,14,14,13,13,12,12,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,6,6,6,6,6,16,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,7,6,6,6,16,16,15,15,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,6,6,16,16,15,15,14,14,13,13,13,12,12,11,11,11,10,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,16,16,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,16,16,15,15,15,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,12,12,12,12,11,11,11,10,10,10,10,10,9,9,9,9,9,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,9,8,8,8]},"plate":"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","cover":"eNrtnM2KJbcVxyW0kBfhyuCFAy5fPYQ3HSjfyqP4ETpkkYK501WXDngT6BcwntfwIjDVGcjsPC8QPGp6MYFARsMEppqpLkWquh/1oVv1n+Ha7QSdxYUufkjnHB1Jp45UTUiQIFOiMmMATBgrehZjppEcaa6SRs1xstRpvJTVHGdyx3FTzHFFwz2ds+S24QSfs2SjLBcJNmdJyy34k3KayxtuyVk9zRXnfzSmdh1PW6z+5IajEvxKz0aB5Zb8clpBbaH4C/M9p9Pco+r39jerxIwhyT/d7+f1gk0HYdaOg/mJX02OyLa3xFo8OSLVLlyXbNIxO+9mFdXIbJIlhzhayhKantUqhrhVJSFOaJFDnBIFxBUJxHGVKcgxNyXkQPJWrSEuKy4gLiEYtyIG4iTDOP7tc2hA2MtLyNG0xiKVVhSLwJKBkSowbpX8gDmwjsGIjjCuWGIDkmMcK7AZR59hgUANxjGQoxXHOMWhACQa5gqMcysH0Gbm9jhgNTINN7/KmGcYl1Ks3zOqIDvihptvL3ZbCKBf7PKxZH6yJ47Lqnmu0jYIa2Cl1FAQLsk54WY2JSMLkhJp5nNBQdbWlvkkVNh00aYzswYLi9ikpwY5M78QxQRJfnnuuKezBvM8IkjWzeyC5bi55ZddG2JezhvsxtYABjPbkqnnDWZG2PbuZ0eYKcvJ+1mDqeMAxzjuPeJAxcm7Jv2dXaBz8+Jf9ZwDG05zrD3F5h1o9bOzCOPsTH8HcM4EhKsAztlRgpwCOfIB3FvADidfgdxnIEdBDtj484fgUP0einsovwT/Bb8E/32sHa6QpH4Wblo/mxnuUs1JTh720UlOHBKgSY7vE6ppO9g+H5jm6D6Rm4mXQ14zzWX7vGt6fJOd+1zeNOnA/KTcB78An3xeovo9FGeu0MJAfkoOHo9fuf/YqQsr/zd+eRj/MbAgxk5csBMFWCjUYOERLFAuM6wwGoEF1DVYkE0JxoEFY2I2CuNuCyhMb8HlqsA4XkiIEzkW9kJhYSUrLKwuMixcKuxkiJa8xNTD6vzZT1gYZIIhYUAr/i0SBrL+4gUybMmLR9CqkfH7GlGv5nUFqScN4L5F9iIDTsd/kxk+2nylKQaO+q1NKUeFUzmqZH1qHzyXg0X3d+MDePvnK/5kUI2yD3m/+Gn/+pGzq34fLvtm1686nTw15h8Lfvm8qx5t+mSbQu+f2sbLpeCbV6a/Q7ScSqo9V7pz9s3rqmdrmbTc452CiWrO4zdd9ajRqeW45dLtATE1juPssqser/WZ4y6v1blsg5ffW27BWW9whT6Pt5xO6u0ioM+iBd95nrZOKVLHmdtrpdLWvqQ4P4vE4VWgNc320QybuVFpc0zKGvUObyotV6o0ajlT6MYz9tHZ1weMsLYPq4sx7924Fepr06oX27/+Rjqcc8FZc6mDbcxd65mkSG0Hfz94ZOuCZDuwzBTn0naWKeuov3QGYt/Hn7fDYBVUdu2xj77rholjbRPm3ztXvlGPS8KVlr3ZaNqRPNzn4PdFemF35lSqXpzYn8cqzg5h7Dxjue4j945mf7ROOjEmCyVzqaXpv9q46nIq/9OJibsiyZNS6P6kcNtI3D3RZibPingti2GiY7OJfh+b90W6SgavkM2Be88F4tmNGjxq5rCo+kc+/F3xRncuJ5w3k9FmExeDbc6Qu7KzJJfNbCQklk8H+w/J6sPpE63cFHXccBtZ0XtzOJKmdbPyuNOwwfomhXnZ8YD1U8OVQ04kTzZd7ro9WjBssOrxWuTJYEkxnmyCl6KT8B244brKlQ2XMXcz5JjqJnzbC0w2iR5lEzbO0kN72Y4b3afQ3aOYHceKUdbxqHdkk7Qc14vR1lffeTgzyk6Sv651f+VuuNF2uFp3r2LsuKsRJ9fGw5ERJ7LuYrv1nyCxp1JSjNoTJB2/R1wpiKvEuD1ZjbmSezjPtq67IZlMcHKs32KsH/lD13/Jjjv3VGj0YJ8/wukU48iq5/VjXEzkcG/22ht3T8EnuIh0HWOa9MLHLdnQMZVXv2XPMaLJf3ycMFr3DSm8nN2L0p7ba+Lnih4nnBY+OzjpB/kn5AiXdwdkn+J4OD7KcX362X29hjjPGa6fqwTGja85eDk15nz2UkWGm4CXI4qM3jm8nKajJNynH3kzPov2cpnB2rNuhriMjFYJrx1nOBcjXExGl9u8+sVsFFheLjEw9yPGEQLp56sye+1VEBfBnIb0WyYYJw3GJSAnx3cmvXYsxxWhU3Ne/Tybo5cTpgT9V560PU9y4bX3F+D8+gnU3uq0fqniKTtWh41rkstOwO31+6THrY9yq65+E/tl5qb3B3NH/Bxtue10ZHnkt7dVLtpV5o5ybacRrRDum4gfb6/Vr+002lUYj9obtdyaIFz1pZ7ndCTK/Wbvqey3drhOE03JPFdF5eRJwZZj5edqktvqJ0qaI9zFN/03miP2flkSiBukP+wYR4cl8SW0vvwCnHfdYFh+OjnfPob71fsF5DiWt8Ocr2INclD5+2fgTm1H8EvwX/BLiKsQV8EvwX/BLx/LeV7Z/RyrMA60F+Yq8PISfLkK+8qR5QnGgbd56LO3BcS9vgZvL+XgbSiCDVxFMW7Na4hbCeyWp5DY55W8gu7pEFaCnBbYd8Ua/LK9vMAiNS6xCJTol+3wPTHwy/biDnIgvdGYY96hX7bnJ/6ynZ74y/Yr8Mv20VWAIw4EI5pq8EIj+L8ayJnEuDjD9gaJrtEK4yS4RguQ4zl8kRdby1/fYpzB/sUBqanCBhgMhCBBggQJEiRIkCBBggQJEiRIkCBBggQJEiRIkCBB/jfkv96tQLQ=","pal":"AAAACAgUDBAgFBwtICg9MT1VSVlxbX2WJC09VWF9gpaussLb3+v3////GAwINSAMXT0Uil0gtoYx265R99uK//fKJAwMTRwUfTUcrlUx34JR+7qOCCAkFEVBNXFpebKeFAwMKBgURSgcZUEojl05YSQEulkI+6Yk/+OGRQgUqhgk911NDBhBGDl9PW2+lsLvGBhNKChpRTGCbT2KnlGKzml1745h/75t/+umHBQxOShRYUFplmllzpp5886e/+/ODBAcGBwoKC01OTlFRUlRVVlhZWlxdXl9hoqOlpqeqqquurq+ysrO29vf7+/v////EAgAHBAEKBgENSAIQSgIUTUMYT0QcUkQglUUkmEYomkYtnUcxoIg244g65ok/6oocVEgBAQEBAQEBAQEPSQMaUkcjmktBAQEBAQE/8JVSSgUSSgU/8JVSSgUSSgUAAAAFBwtFBwtFBwtFBwtAAAAFBwtFBwtFBwtFBwt/11JcU0cGDF1/64oNRwMNRwM/85ZOQwQDDEtTSQQ68qeOSQMcVE9KCQg5751pnktRT0xJBQQuoo138J1slk1slk1fTUcslk1fTUcfTUcfTUcfTUcslk1slk1slk1fTUc//fKKBgMfVUcjmEgmm0k/11JBAgMztvrztvrBAgMBAgMhpqyhpqyhpqyhpqyHElFKF1Vlv/XBAQIBAQIBAQIBAQIBAQIBAQI16pNBAQIBAQIBAQIBAQIBAQIBAQIBAQI99+WBAQIBAQIqnktBAQIBAQIBAQI+++yzp5FVTkUmm0kFCBJQRQUEDUtRSQYQS0UFCBJQRQUEDUtRSQYQS0U/31dOSQQECBNec7/ec7/ec7/CCAYhpqyBAQIhpqyBAQIFBQYLRgMroItFBQYICAoDBQgpnUtFBQYDBQgQU1pFBQYDBQgICAoICAoICAoFBQYLRwUBAQENS0cFBAMCAgEDAgEAAAAEAwMBAQEPTUkJBgMQTUcSTUUSSgYBAQIfVkgvpZFYUUYqpZdBAQIIBwYyqZVxqJV","low":"DAgIHBAMLRwQRS0YWT0cDAwUGBwtLTlNIAwMSRwUFDEtFBQYKCgtQUFBXVlZhoJ5","colours":{"runs":[{"name":"train","start":96,"n":9,"ms":112,"k":20,"at":0,"zone":null,"kind":"cycle"},{"name":"works","start":192,"n":8,"ms":85,"k":16,"at":540,"zone":"top","kind":"cycle"},{"name":"cups","start":200,"n":3,"ms":150,"k":6,"at":924,"zone":"top","kind":"lamp","on":978,"off":987},{"name":"hand","start":203,"n":19,"ms":500,"k":12,"at":996,"zone":"top","kind":"state"},{"name":"chain","start":192,"n":4,"ms":95,"k":4,"at":1680,"zone":"low","kind":"cycle"},{"name":"keys","start":105,"n":6,"ms":330,"k":3,"at":1728,"zone":null,"kind":"lamp","on":1782,"off":1800},{"name":"mouse0","start":222,"n":5,"ms":600,"k":5,"at":1818,"zone":"top","kind":"state"},{"name":"mouse1","start":111,"n":5,"ms":600,"k":5,"at":1893,"zone":null,"kind":"state"},{"name":"mouse2","start":116,"n":5,"ms":600,"k":5,"at":1968,"zone":null,"kind":"state"},{"name":"levers","start":121,"n":3,"ms":700,"k":3,"at":2043,"zone":null,"kind":"lamp","on":2070,"off":2079},{"name":"wish","start":124,"n":3,"ms":260,"k":6,"at":2088,"zone":null,"kind":"lamp","on":2142,"off":2151},{"name":"songs","start":127,"n":3,"ms":420,"k":6,"at":2160,"zone":null,"kind":"lamp","on":2214,"off":2223},{"name":"jobs","start":196,"n":10,"ms":420,"k":6,"at":2232,"zone":"low","kind":"lamp","on":2412,"off":2442},{"name":"dest","start":206,"n":3,"ms":700,"k":3,"at":2472,"zone":"low","kind":"lamp","on":2499,"off":2508},{"name":"back","start":209,"n":3,"ms":300,"k":6,"at":2517,"zone":"low","kind":"lamp","on":2571,"off":2580},{"name":"vane","start":227,"n":5,"ms":70,"k":5,"at":2589,"zone":"top","kind":"cycle"},{"name":"points","start":130,"n":4,"ms":900,"k":2,"at":2664,"zone":null,"kind":"state"},{"name":"trapbox","start":134,"n":3,"ms":1300,"k":2,"at":2688,"zone":null,"kind":"state"},{"name":"trapclaw","start":137,"n":4,"ms":1300,"k":2,"at":2706,"zone":null,"kind":"state"},{"name":"owl","start":141,"n":12,"ms":700,"k":6,"at":2730,"zone":null,"kind":"state"},{"name":"barrel","start":153,"n":5,"ms":150,"k":5,"at":2946,"zone":null,"kind":"cycle"},{"name":"cuckoo","start":232,"n":12,"ms":220,"k":4,"at":3021,"zone":"top","kind":"state"},{"name":"arms","start":158,"n":6,"ms":900,"k":3,"at":3165,"zone":null,"kind":"state"},{"name":"rods","start":164,"n":4,"ms":110,"k":7,"at":3219,"zone":null,"kind":"state"},{"name":"latch","start":212,"n":5,"ms":1500,"k":2,"at":3303,"zone":"low","kind":"state"},{"name":"well","start":217,"n":16,"ms":420,"k":7,"at":3333,"zone":"low","kind":"state"},{"name":"climb","start":168,"n":3,"ms":130,"k":4,"at":3669,"zone":null,"kind":"cycle"},{"name":"rings","start":244,"n":5,"ms":125,"k":16,"at":3705,"zone":"top","kind":"cycle"},{"name":"pendulum","start":171,"n":21,"ms":83,"k":24,"at":3945,"zone":null,"kind":"cycle"},{"name":"clockrim","start":249,"n":7,"ms":70,"k":8,"at":5457,"zone":"top","kind":"cycle"},{"name":"floor","start":233,"n":14,"ms":110,"k":16,"at":5625,"zone":"low","kind":"cycle"},{"name":"fling","start":247,"n":9,"ms":45,"k":24,"at":6297,"zone":"low","kind":"cycle"}],"looks":{"work":{"art":null,"low":null,"runs":{}},"king":{"art":"BAAECAQIDAQMFAgQIAwULRQcQSAkXS0xIBAUSSAodUVFroJx47aW/9KqGAgEPRgEbS0InkUQ0mEU73ko76JZ98KKJAgIWRQIkiQMxj0U710o54pRFAgQJBQYQSQkgllNEAQIJAwMSRgMaSgUlj0ccRgA10EE/3kQ86ZVTQQIwhAQ+0EkFAgUJBQgSSQ1onltEAQMLQQUVQwYhhgYsi0U10kU83Ug/6o9/9+CFAQIMQwQWRwYlj0kzmkx96ZN/9eO","low":"DAQIHAgIMRAISRwMYSgMDAQIGAgQKBQYIAgIURQIHBAUEAgMIBAUMRgYRSAkaTUx","runs":{"train":{"ms":80,"k":20,"at":6945},"works":{"ms":60,"k":16,"at":7485},"hand":{"ms":500,"k":12,"at":7869},"chain":{"ms":67,"k":4,"at":8553},"mouse0":{"ms":600,"k":5,"at":8601},"mouse1":{"ms":600,"k":5,"at":8676},"mouse2":{"ms":600,"k":5,"at":8751},"vane":{"ms":50,"k":5,"at":8826},"points":{"ms":900,"k":2,"at":8901},"trapbox":{"ms":1300,"k":2,"at":8925},"trapclaw":{"ms":1300,"k":2,"at":8943},"owl":{"ms":700,"k":6,"at":8967},"barrel":{"ms":107,"k":5,"at":9183},"cuckoo":{"ms":220,"k":4,"at":9258},"arms":{"ms":900,"k":3,"at":9402},"rods":{"ms":110,"k":7,"at":9456},"latch":{"ms":1500,"k":2,"at":9540},"well":{"ms":420,"k":7,"at":9570},"rings":{"ms":89,"k":16,"at":9906},"pendulum":{"ms":83,"k":24,"at":10146},"clockrim":{"ms":50,"k":8,"at":11658},"floor":{"ms":78,"k":16,"at":11826},"fling":{"ms":32,"k":24,"at":12498}}},"green":{"art":"AAQMBAwgCBQtDCA9FC1NHEFlLV2CQYKqFDFNNWWSTZrCacLzhuv/mv//DBAUHCQkMUU5SWVRaY5tlrKKstuuqvffEBQYJCgoPUVBVWldgpJ9qsKqBCQxDElRIHV5SbKyDBAYFBwgJDExNUlBTWVZLTEtWWlRoq6CuuOyIBggST1BfX11CBxRED2SJHHSWcL/BBQtCCQ9ED1RHFVlNXV1WZaOirqmutu+7/vjCBQcECg1JElRVYJ5hrKivt/C6/vj","low":"CAwUEBQYGCAgJDUxMUU5CBAgECA9HD1dEBQYJCgoDDU9DBgkGC09KEVROV1pUYaK","runs":{"train":{"ms":149,"k":20,"at":13146},"works":{"ms":113,"k":16,"at":13686},"hand":{"ms":500,"k":12,"at":14070},"chain":{"ms":126,"k":4,"at":14754},"mouse0":{"ms":600,"k":5,"at":14802},"mouse1":{"ms":600,"k":5,"at":14877},"mouse2":{"ms":600,"k":5,"at":14952},"vane":{"ms":93,"k":5,"at":15027},"points":{"ms":900,"k":2,"at":15102},"trapbox":{"ms":1300,"k":2,"at":15126},"trapclaw":{"ms":1300,"k":2,"at":15144},"owl":{"ms":700,"k":6,"at":15168},"barrel":{"ms":200,"k":5,"at":15384},"cuckoo":{"ms":220,"k":4,"at":15459},"arms":{"ms":900,"k":3,"at":15603},"rods":{"ms":110,"k":7,"at":15657},"latch":{"ms":1500,"k":2,"at":15741},"well":{"ms":420,"k":7,"at":15771},"rings":{"ms":166,"k":16,"at":16107},"pendulum":{"ms":83,"k":24,"at":16347},"clockrim":{"ms":93,"k":8,"at":17859},"floor":{"ms":146,"k":16,"at":18027},"fling":{"ms":60,"k":24,"at":18699}}},"back":{"art":"DAgYFBAgHBQkJBwxLSg9QTlNVU1ldW2GMS09XVVtioaaurLG49vr9/P/GBQcMSQcVT0keVk1on1JvqZ5286+7+fvIBQcRSAkbTktllVFuoJtzra2IBwtOTVJXVVtlpKmGBQgJBwoPS0xVUFBdV1VVSgYnlko255J49e+ORQgiiQxymVhIBwtOTVJZV11sqq+NShdTT15bVmSinmqppa6vrLO0srf5+Pv+/v/KBxBTUFpeWmSjoKisqrC187j9/P7","low":"FBAcHBQgLSAkPTEtUT0xGBAkJCAxPTVJIBQcQSAkLSg9HBgoMSg9RT1RWVFpeXGO","runs":{"train":{"ms":112,"k":20,"at":19347},"works":{"ms":85,"k":16,"at":19887},"hand":{"ms":500,"k":12,"at":20271},"chain":{"ms":95,"k":4,"at":20955},"mouse0":{"ms":600,"k":5,"at":21003},"mouse1":{"ms":600,"k":5,"at":21078},"mouse2":{"ms":600,"k":5,"at":21153},"vane":{"ms":70,"k":5,"at":21228},"points":{"ms":900,"k":2,"at":21303},"trapbox":{"ms":1300,"k":2,"at":21327},"trapclaw":{"ms":1300,"k":2,"at":21345},"owl":{"ms":700,"k":6,"at":21369},"barrel":{"ms":150,"k":5,"at":21585},"cuckoo":{"ms":220,"k":4,"at":21660},"arms":{"ms":900,"k":3,"at":21804},"rods":{"ms":110,"k":7,"at":21858},"latch":{"ms":1500,"k":2,"at":21942},"well":{"ms":420,"k":7,"at":21972},"rings":{"ms":125,"k":16,"at":22308},"pendulum":{"ms":83,"k":24,"at":22548},"clockrim":{"ms":70,"k":8,"at":24060},"floor":{"ms":110,"k":16,"at":24228},"fling":{"ms":45,"k":24,"at":24900}}},"midnight":{"art":"AAAEAAQIBAQMBAgUCAwcDBAoEBw5LT1hCAwcGCRFUWWOrsbn5/f/+///BAQMCAwYDBQtHCQ9WVVVsqJ94+e+8//7BAQQCAwcDBQtKChFgmlt18a2BAgUCBAkFCBBYYaWBAQMBAgUCAwgDBQxIChBCBAgLSg9tp5l5/O+BAgUDBQtZUVdBAgUCBAkGChRlrrjCBRNECh1IEGeOWXCXYrbhq7vss771+v/////BAggEBxJKD1955Yt/75J/9+C//fO","low":"AAQIBAQQBAgYCBAgDBQoBAQMBAgUCBAkBAQQCAwcCAwcBAQQCAwcDBQoFBw9OUVl","runs":{"train":{"ms":112,"k":20,"at":25548},"works":{"ms":85,"k":16,"at":26088},"hand":{"ms":500,"k":12,"at":26472},"chain":{"ms":95,"k":4,"at":27156},"mouse0":{"ms":600,"k":5,"at":27204},"mouse1":{"ms":600,"k":5,"at":27279},"mouse2":{"ms":600,"k":5,"at":27354},"vane":{"ms":70,"k":5,"at":27429},"points":{"ms":900,"k":2,"at":27504},"trapbox":{"ms":1300,"k":2,"at":27528},"trapclaw":{"ms":1300,"k":2,"at":27546},"owl":{"ms":700,"k":6,"at":27570},"barrel":{"ms":150,"k":5,"at":27786},"cuckoo":{"ms":220,"k":4,"at":27861},"arms":{"ms":900,"k":3,"at":28005},"rods":{"ms":110,"k":7,"at":28059},"latch":{"ms":1500,"k":2,"at":28143},"well":{"ms":420,"k":7,"at":28173},"rings":{"ms":125,"k":16,"at":28509},"pendulum":{"ms":83,"k":24,"at":28749},"clockrim":{"ms":70,"k":8,"at":30261},"floor":{"ms":110,"k":16,"at":30429},"fling":{"ms":45,"k":24,"at":31101}}}},"strike":{"ms":55,"k":19,"at":31749},"rgb":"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"},"flippers":[[{"x":97,"y":583,"w":63,"h":40,"px":"eNrtlcGOgzAMROUTEnFUAQViOFRol0qJ///7qBMKzRFnL3vo3Md5GTvOtn31VwE4EUChmziJivwj82xFM7ODkrPR9n1/7+3EfNMWcHJ2dHcdWmQOHpR2cXfL0rZmv4EugsPeNA9EfQQrG7x3bdv8GEx+XQEIwZju2fxGN6YK4g+XMxxCIBOFp9/ixOSvnr86F+q8AKpuAOClQJUjxAjoegQwCALVGQDaeVJMAQzevVM4CeIY3a7Pr1/3O2QEzOv1KRAEIahzAumBZowSAmUZGCbVQ5AYd4SiDPdOSoHqgzCRJoIDgT8Ek3aZ7Ah0EjCRchdIjEHG+e2PL2lRrrLUyaOACWFQL8NREKrDPxZs8tRJk+y+6CuAMUgK5NZhK1N6k2OpOyGU/mNf/Se9APiM64o="},{"x":97,"y":583,"w":67,"h":32,"px":"eNrtldFugzAMReWnSMRoAkpIyMOERibF+f/v6+wCLWunLoD2MvWK56NzY9mcz6/8RQAsB+AAwaVL3G5Kl5IvOb5njO1glwOWbdueWqZ4oWyWsewghKZBcUG/vZJNTGiGoa51OUcquQ2VFkRVvSNnRcl+mJA0npq6rj40Tpkp+ZWASOv6sxqLBXEDYWYlQ+T0KisIXiu9PadA4NhRFY8UvE3p+awBYozCCaNSP9jIl/MwACbGTnysW4S+20yVIvy2cLOQtaTcPQax75NLA+RsLoiQrK+amq0oPpHJPwHcTDg8MSWUBUQBtp0SaSY+zHEXnYLinm0WUCBiIeVsMAeOmxGhaA4fydeP4p/nC2+gdKU="},{"x":97,"y":583,"w":69,"h":23,"px":"eNrt1NEKgyAUgGG8knU0ULMsr2I16Pj+z9fMkSs3IYJdDPoO4U38iEbzfPktQsyCBGcbrdswp4KNc5YHNjgT9PtgXGtdab6VBtvQazI94/exNJRiPCP0undwJJ8R31B9LyWwFX/Numww21nbIslEhCjYQR02SWR0wColpbiDx8IThkGcPaA4pQeLCCAfYijgEEqpv7D0UGrEFooIhpsfGsck0N9R+eWSx7xpr85/M4TEt0qyd/0T/toTI9ZJFg=="},{"x":97,"y":575,"w":68,"h":30,"px":"eNrt0l0PgiAUgOFx1eDgmpgKdtFc0gb8/99XB9Ayx/yqS9/7h3NAn8+jo79FMOk7k93WxRqnJNlp3RXLMN7YaoWtx3OR8izEY8yaBasmYyMePACwLnWXsHPKfmYP/mSl1ImrEJWw3x68V+hlbarEFjX6bFb7+Thee5/8JLgFz8qyvJQBJ72e8T6JW/gjimKK4/v1fvZTSodHFG0rxG2sgdHgzZIfn5Hn7M1ZR3XwZN0fqR3wSyFEfmfR026TD29qLYB45B3DKN3sQ5W1Cn7wcRPdt9P3/7oxv/ijv/YCHoURcw=="},{"x":97,"y":567,"w":64,"h":38,"px":"eNrt1cGOgyAQgOFwabPMkEasCPbUrGwCvP/zuYBobU8DPbZz//x1iLos3/msYYy9gS8mBOParsBGHUK4TcGrlnLGNyEQvWdNZUwYEbxlVQt7lJPms1Y1OG5sinjTXo+KNeKoLV3veNearPPGVnzQjqYf6y4aAAy1fcRY0jBbWvupvKWTprTLugsWBRPbh7M6psntV5w5/yE+9xgfWrymkybu3AQUwzBcB3zSxPNedKwn3vewak5vrz7y/n6Xctq1U/SXdPNdx6vbaWwAvPZSdr/n6nben/cA8q+bz/xU286jvDfxxpN2quXryuw6o2KtvwUX551/w3ca5h85B4zy"}],[{"x":160,"y":583,"w":63,"h":40,"px":"eNrtlc2qwyAQRpmVNJqWJE2iyeISGuGOvv/zeSfmr6Ubx8WFQr/94Xwziobwzb8EQFMAMmnjY0wOD9r7saSM3iAb7r0fyrJdIp0GJmz8oCJ9bxo5OOQOHXu3zXSr6x+pMWPosv1tpqmqhLTIh5VS96auq4eYU/F96JVWkuhZCNunre6AI0spKNrajt17owXBSe4DfjJfCMaUSwvvvcWFxB1whj7N8yJOg997L2KEkAUv68IrsE46R3xubKOL9InP3rt5Tj2nl6FXOra+AvNB2MyGJQ7hRkOPOyyIRc6LQmq1t2ata432m5pa98h+Sq2RxBZOp17r10zOGUEwZn4CndU6S3z8QJAPf/NZ+QOj4Omz"},{"x":156,"y":583,"w":67,"h":32,"px":"eNrtlMFuhCAQhjMn4kJjlF0Z5NCYQtLB93++LQimauuubA+9+N2/+X9w8H4/+VcAMADwB1+PE/qlGaAwuL15C5hR0wv1g2+if4twj1Be34iYHydcpeS9p4L6eq6fRsihbtt3jlR8/Akhbp9yGJqGcUeF9ZMfucq2bT6YfTZiri9WthA8ECZYxpx6dJ1Qr+p/y5HLBDrXPft6YpW+8FlVBX+3w3x8s6me7cpWLkJEvy/48vY3foi2Mdopom73eUCd47fpqXeOfriQahzF5ujMWpej4cDLBK8X/oVpzMnd4WcNTvPJ1swjHur9g8H7PtmqXM50hK6k985WnL/1k8QXnl103g=="},{"x":154,"y":583,"w":69,"h":23,"px":"eNrt0ssOgyAQBdCwIi3URHwNsGhInYX4/99nER9R0ETdtAvPJOqCeyGGrrv9A+JBj5CLQWgXJLkW1N7L01KavWTlg3I7OCl6zEJ0FrLYUm0E1x15njFlm7BDuj2V5qvVfJjpNXKHMEaIN4OwBFrNjyoyY9KUMgxLUKpwLRtn/mADnmdCpB9aRyXEWqUoO8Z11JRiFf3YEiFWUzePfvzjuQCI5d7dKJs13FWRk/d1lszt56797We+z4BJAA=="},{"x":155,"y":575,"w":68,"h":30,"px":"eNrt1EtuwyAQgGGxKQqDVRnHNo+VVaYScP/zpWBDGkckcVx15/8AnwbEcLkcHW2JjDJFYrsJFbQOS3stFwznDedGGxN2Wqg0LzUxboy5nWvcYBGlgK9qlqJVBlOvrMF7ryhAzalYdYkMDqX0NjkrKh6sYvkH45DFkV4xAKifrVBBTY8vJjuWzs4dNEt935+58fL5JUdnfnLZWR8tEV0H2rvXr25wDlF6qoqTqb77nITQIN2210uSg5JSuBaNaWpbytBt34Ls2OKcOyHaL3Z6w7hx8GQTIr5bSymO7y/nr8OAsQ/EYed2Zyc2kr98NNFxjpDjy/3HfgAh7xEK"},{"x":159,"y":567,"w":64,"h":38,"px":"eNrt1cFugzAMBmD5MrQkCEEKsZMT2lKJ+P2fr2sCW4FTnd6m/vd8+nHA3G7v/JMAwCunHTOnpZro2AdPzFhHAFNrjNGeiGMFAYnMmhCuNS3mRHoT2uCZGGXjhCk+BGN8nqaMOAnm3kJInIQ2PwgTSgVlTgR2IBKSOpQILCKKwPrvNloxUYRG70u0phAOnhbwcBmZ2KYJog56B8iIItBZKESC559i3+G3BdMsmOShwziOFxMSCu5i7bAS+bi12qdF8kYh0iaMtpuHwWtcRF+WQ1w7jHae+75RcZGtlyzkDhc7DP2X+hSef3Sw1/67aaKrWHGTi7mDUh8xTlVL9i6UuNo1D7Dc89KP5p19fgAGT4zx"}],[{"x":9,"y":195,"w":66,"h":38,"px":"eNrt1cGOgyAQBuBw0ImMJBUYW9eDaWw3LUZ8/6ezI3a73T0J3cMe+kePfBmGCczzO38cIYAjRDqAquQozBKNTJUTAzilGgJLJKKLNTLRADUxYLQxepqSDChLotOx7rUGKeWESoGIFJDsqa77qirkkqWQKAOUtNboqqp2tu18IOIMgQhG66rfAVprMaGODKUv8jz33gOXY9s7wk3tNyICJPhx9CHSMNKtBm4+GCGygpF8RaBbNrN2BCPqCAiMaylPhWDEgDDC2+FS/M+OsLG9qXdk/NURjDtckS/b+e5ImJHIIWOE53tF5NeMlNQexByNjPeOoJfUDsNwuCYgoRDwREOIizKekO7SumZo+Buaa+wVGhAi55oln/wf4+/hvKMPF8LrnTsnXeb7g3tkn/oiPJD6hWdlQc7pwIq88C69879zA/B8zU0="},{"x":9,"y":195,"w":70,"h":29,"px":"eNrt1G1rgzAQwHGOLb2aM6wmXqvbCxk66AMm3//TtRdjWxhbsRYGg/4R9E1/XEKT4/HZHwSAEsBjCJlcMgZRzaaUyYMgFChKNE8CyomZt6WjIEXJ3L88NEEQZ52zOqRmDIV5ztx9rltrUUujFJI0dSiUBZXdet0WhS1LItL6gk3fczS6LJ0timIlH6mGmpHSsjyasDwgQmdt0a4WXpLfni1qxrmEEom77oakSPusVarvex+fb1YzrjEQfxwOdfX2CyX/3Gwh9ZcWAyWb7S5zac18SNXV7ucTsFTLZZZlkZPXIJ3nQt1Ey3ve1iIkaHfjNAG8KAmHssT5Ybc8+obf9/W5PUw4nFdOa4yEDBWVmBAS3HPWAV4jF3eXeX+tgllXh9TtNpsqIV8PXiKxzYM30bP/2QnT8vce"},{"x":9,"y":193,"w":70,"h":24,"px":"eNrtk1FvgyAYRUMWQECTguCme2iMbhEM+P9/Xfvh3EYn7ZYle1rPl/jEPV4ET6c7/wyE6A6MbpCViKpMqfKYqZs3nuxOgqtygaxYvkGY53fL3Pa7JqUwxky6/vRwmPXBE4Tp2hnmdW6dc192RasFJDWg1rUJOiVES8RFyc4Sq4x9MyildB6QH3ngU+c+sBmLHpt+kHJM+ocEHwLxnpvuqgR2xLWulZTyEDzxBDIwKYQFxmj8Lu7F2kfbZI4aHQWtlZLDAV9kGQG2uxN5uHZRtpMWPLABbw5o49kKLgpcoNvZtA2l8GL8li0iP89e/AG/z975U84vxpnW"},{"x":9,"y":184,"w":69,"h":33,"px":"eNrtlMtugzAQAGVF9mKvkcpjSUgqRag9pESY//86ujxDq5Q40GPmPqP1Ytw0L17cQQix1T8c8mv5Jdb6+9bvyYsVvgQI6TIW8rwsxdN+GFqLKR2HBDd8IzO/ZgxyhPW2UPos5bdvajwZR1SOPGgIAXOfCxxImbM707Er7DOx9PkAcO5PgdQY5yqgE8/wd2HwrbX1jVugYpwGgoUZGoE/fWMQu0BiwLUJrUHJ3eIiZGhrO1VmgapDa62CR1ddoEUiurA2n6AvKJ8CA2HNjYSJxwnUVJDS73cDa4nirIjiCIYdDMcIdt63G/g06WeRfUSRWlfoIiZNkoh56wPy2UK3WIQkjrkhOcB7CN5XPBcSTaWVlG3B61PcnwWM3lbor33AbHw7X/wv3yXi73s="},{"x":9,"y":176,"w":64,"h":41,"px":"eNrtlctugzAQRTVCxviBVB4moXQTJZESkPH/fx0ZY3Cz9NBlc/cn94wZx8vyyb8KYI7Dp/OEeR6le09P/Xg5Qp8DPfX9eKJPffveYQyRh6sqzfCL30knCFyV2mkzBHgcn0CiS62dk1KZgFPKgWG1QloNszT+B+4dkGmn2rbls3wMFHUUx7F9N9Jynq0YOKSfOA/VK93M1uY8z4AqHmiOtBDp9CYe5va0FYJB6qJt4nu3Vxd5RhR/67Y5S1QPi+be5/bqBSSLB3rrzn136uAQxaWM3VakfjPmb4heF33Yu7G8SD11pZUx5tE2TaRZMr0svHSIN5g60unrhrzWxtTdpaqrlUb1jHLJOeq3t0t3rSpGGjzyEkevMF9Bnfr3qBRv6hrxAtfth/5AMCXxYzNGV4+7K4VleFOOPk4ABeYPb9snR/ICPRpI4A=="}],[{"x":246,"y":361,"w":65,"h":42,"px":"eNrtlltvgzAMhWVNAZYAubFptEJq0otQ8/9/H7MD67Q3nEl7Wf3++fgcg2FZnvX3BTUW/AJ/o5ptYQuz4sPgvS7mj4eD984VzADEzymNabw5awOb98gPQxqv1zRae+Z5AEove08JG6SziZwJwJmJ1D2av6GDdDdRn3irM1PGMbzLeP+IOrzvDnHKi/PgKHr0jtNrHcLeAWDK0Q3egc084iGEHvbzGN2RptfaWpPV+934AhfwlB15tyGQeg/ASW/GDn4zH0GHE4f2efExuod3jvi0PTfOgSGc+P3yIISZh23xZ0A6m98vr7pOxId3DVH3HFx0WApcjh6H1wCcV5fku7ZtJWzRnVgvPsm3VEo1gaILvLtB8plWSsomFMqrla8r6Nny6/BIy7quGubVEz9w8cI9mvBtXr6KgrMPX3iB+NpAZrxIfOtQSVlB+Vcv3+7nv8N/rU8qqLch"},{"x":241,"y":361,"w":70,"h":34,"px":"eNrtlMtugzAQRXWlWjS8bDCpaqJKeIAqKv//femMHdKsEpNsushhPUf3jsacTi/+G8gYPOf4yvbMsWvwTI59lFhr9YOKmGN/6Pve2nZzGiAzQXE8dt3i+Ptum8ZvUhiZbyGGjqu4ZZ7d0jSj3lLDxk3AyjK4yeLmeXGjIZ9epY01uo6IDYIUco5ID0kCrmInsOAQMoANjTD9TJ+k/QfuGsIuJAPaoGBg2DCOxhjO4b0f7h1FoabzKi1RqMEC8meDKHx9MwlUUVVVhrhKuYpYg0NAS4g6gNt3wYqqLEsu0sYQoFCDiAYeRsJ5F8EgKFp3qb0YpMaQoFDZqiiYHKGGLAI61EiKUa4UQZJDSw3tIaQ+1T+BKBhVE6V0uLZcFMGQ829ohxobHy3yK8NOKQU88hNCFCj19tj85VLen5p/8SKRX7P2V18="},{"x":239,"y":361,"w":72,"h":24,"px":"eNrtlH1rgzAQh/nBRKbWvHY0doMmsUOa7//5ujtjhNm9sP01WJ+ES0Seu1wQr9c7fxigJvA7dUVqs2esws/LzybykrNYa4z4tnisMdZ5yJf9NNGcLEa7cByGwRj92YkoQUWd7xgUZ1x3UCaTHI1XrZT/+O5a8rtd13HA0WZJYbFNiPOijUvns0tKxZvGqrbbsBaP0AsxLptEeVKKMmzPg5KmpcGhbVEkxXkUNaGlVBluy7kQxGmbp2P1HSiSQtkEROqFObjLIQj/tL1nNIvdtA1PAiHGLIGDJAQ4ykCTzuK9P91e82OzoRJZEgIiZDxY9mLG+x5ffbHPVeahp3pAftPPYH4sz7j/IP47b8Ubz4A="},{"x":240,"y":354,"w":71,"h":29,"px":"eNrtlMtugzAQRXWlJqRA8ZOqThQJP5Ai+f+/Lx2DA100TQhSVxyvvDm61xrP9bqxsQYUE8i8YqnqiY+R4hz4UtWurqvqh4pA0FqrgJkn0iTLwKyRSp10UkHry6Vt23B+ZEJZldUMSUuojIDOhEIFihcKSedXJQ77oiQm0zuTCdJ4kX166EnJUrRWizvZJlWyHbgQg0jCy+yhnvp0i0Z3drcc3kZVCSdGJGTGTz3V8aiUlOKvtwJ2+7IA9wRpHAYZwVmuGQ2dKIWwj54cYAlyMetzLsZzTRP73kQhPHt6LsnHc7BbTxlN30fjubNLJryxznHOHXzuSY2iMdyxbuFfaay1DViypWjBhC/H7Cde/MDAmIySkLhbsws6ywZJg7VbpSGwbdd/5BvA3hxK"},{"x":243,"y":345,"w":68,"h":38,"px":"eNrtlcFuwyAMhuVDmqlEAQOqxk7FpDmM93++zkBS7TTJcFz/ez75+wPm+XznXwSGAdO8zBMMcaalRjGnewzF36vGmee+cWBmhDopS58WXFXLcnKUnAKXF6VlIm8HKKqOYZ1zOEJRE7kaFCu9KFewtkE8ESKJSEwpmA9ja5yzLOW9d5uUcgHEvVGoSTHGyCjA83MYgb+kDIko2qRGAWMPSJGyGwiaAYhkSpl1msKpUqzkt01gBdE0KdukzmI4KJmmKTEF0ilVOM5pQTPUKAbOn/3F4XYkR5h7SSlhGahC9pBD3i1iFB3eVSeKeEiF/HiEjJi09A5A1EczmRk5J0OxZ081SlEJgUjf+zYmN4O4he9P0vHWuXhhNSaxho4x3rv3P1+CSliHXhFYOcPv2Tt/5Qe3BCL4"}]],"plunger":{"ball_dy":[0,2,4,6,8,10,12,0],"poses":[{"x":292,"y":602,"w":24,"h":32,"px":"eNpdUgGOwyAMaxICgZ1U6XYPWPf/R6ztx84JsLvVqBI4rnHSMpsQLUR0vvbjpL6vyqKJAk6ffUtZRXJayNd+HOeL+l6D7xrIX/uHvns6vQ//0K8/V6xq4J93bD+ezQx5nlf5fUspfO6f+N5Ai27rdgE5n2Wh6wq9RCM5K1wjJZFNPfjqQNX1lma/CyeLWvYT8qdsUNSMFhevxrQwh1QNgtJuQGsov+ejzA/T2lqvPfgBTtjc1QcilnMtJa4XYRZJCdJWEAYeKfkUGAuo/QKvxpkHTySqpTk6Lx0FHXku8S8yeWYuwyV7wmkCPnL2Frr7uATDcxPP+Y9mdvHIGeeZKVy+Iue0j2IkqX85pxlyauQ0nXTwPczN5zk66q8hZxlBp5zewCczG3/rLyWRJiM="},{"x":292,"y":602,"w":24,"h":32,"px":"eNpdUlmuhDAMI0nTjQ+k1zkAzP0PMcDFnpMWZoQrpMYxzgLMWYgmIjo/+3FSvxdl0UAOo89+pagCfnLVfhznh/q9gI/ZJRPkn3366o230Oj99hcpXY+6qPCrh7+d3k+/K/qJy+uJRTP07/ZqCL5P23JAn++nvG2gRZdXa+33+ev8tmwPkPFRJnoe12NvaCxGRbV1MpqsrusD+GKIagnnfZ+WyxnZaJH3r+vKKaWi6pa8YtYsnKGJJdU6A7UmC7EeZpEAK4G8GgIAGgdIroOLZI/55mdHtS9rvHSYTXSbKjfPjH4uG/2aGN99UEW7+yhydYPUD80Mdxvb0h5fPY12ko007D2ZtVwDjxb7O+p/I1xiuWjnuxhbDjQm6q9pHIub6yWnGwFfII+/7x8edS0T"},{"x":292,"y":602,"w":24,"h":32,"px":"eNpdUVuSgzAMw3bsOOGDme0eYOn9D1HgYusHoS1imHFkRZYBUQlgAoDjte0HZN0YiQsEnD6yBGEyfgrVtu/HC7JuxouGZDL5a5veeuf96PR2+RO11Ntcm/ClT8/MM/xx6KfI86FvJT0zT9bsPsvvHQur8c+HlV/vqsX2et7lj9Vo93l84yd4Xpf1BijWEJrg/oSerGAWETVZLqAFbd8/AFLrNIOI0fZPCAsb1BRIqsoBRUJytNp7r419UQeeDdN5x5v4yfvY+C7Myec1qn12VJE0Oi/hMJrn/jYx3oRhRDEYcQw/febuPheN6EJpESjOI1Pt7qS++LCPZuvDqOG1mSGzi0Wqgw7ejVsYwblRXpMrUB1yGMCijjz8A2ouM9A="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptUluSgzAMw3Ech/DBzKYXoPc/RCkXW9nmte2KCdiKkDyBlCoTDUS0vdb3RlGPklgyOYzeoqQiDH5w1fp+by+KegRfqksGyF/rcOmNt9bo9fRnHkOPXCT80YdnzHP4p0M/+Dz/+Mc83/5f82B+u2KeqMX4+fGJWSr4Z390NNfqS804h+envC+gWeZH7/2+foJf5uUDlBnnvM95Q4I+Zam1ipRSUGQmdDUnTskWc67FIemOIiL2QXPmnYETyqLaDKquBwegECLGK6Kq3h98a9M06Qh7sv7UY6DR91pzgoNntVHww4id5EmnpC42ebnZc+TiFW162PtmeHtumOxmyNU2Hblhbg/PrXtubPhddc9VOeTX4VZHdL99Tzqh"},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkQuOwyAMRBkbKCQrRdr0AE33/nfI52Jr43wK6SREzvAYLCBKDDgA27ysG6zOgTh4FKm9WYkYWHxXqGVdtxlWZ/FjKogTfF7cxauvv2ovZz5zNl72lR0q3jKtnyOfDt6Vfr7kWz/3/Hs/lmn9nP37I7/px2d/P58gfhyerYaQJP89SlmNKXk5t3eLj5P3cs7Dc6z1O0kMeRqmRi8mJhUI9u7lIeT8yKoYQ8Q15fD5qM8lCN0uWfYoLLPO1Pzl40fUi3RNxQPXMFc3KLyq67seJ85NPpPZXPN7inzq/D2cv/Nc+M9n7wXl4v6CKqVg1/0PEyZA8A=="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkQuOhCAQROkuUNBNTBYPMM7e/w5+LrbdtDgOM0VIoHwWJTJHEDkiOtZtP8jWKTCCpyK1D1tSFyC+K9S278dKtk7id7EgTvB1cy9efd2qvV35QDJezpUT3njLtD41nyvvSp8v+dbnM/+zj2Van6u/r/lNH1/z3+/n4qnp4zu5H3e7Hx1Bz53mVlOI4j/znGXzmnmJHuyfLZ4XMJinOed8n78LsegxLY2kEfQJteLiy6JPpk5UvoEBprN1HQrCgoZTqU99ORTlQcNfPv2IRpG+Q2aLj4aH4UDhVcM4jISTBtx57zbNVv8bj8Lfx9lFFcJfUMUY7Pf9A8e/R+0="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkQuOwyAMRLENFJKVIm17gK16/zvkc7H6A3SBDkpERs/DiCAmAnAAcO3HeYHtc0AKHlRiX7aFGIh9p9RxntcOts/sx6SIY3w/3IcXXz7FPlo+UTaez+UTOt4yrU/Nx8o77fMl3/rM+XMfy7Q+rb+v+UMfX/P7+2k8DH18zR/up+VPffx8PyERpu0xaktEiNudt93zBGRNPPsg/OPe69f8v+05iE9GJIQvYl78nG9ZFGOIYiOR8K5bmkI6sRTx2E1Lqo09X3wegR/WypIZINIUfrlyL/aY3XjRsi5r4Un5/6t0EYXwCqKUgv2ONxTpTts="},{"x":292,"y":602,"w":24,"h":32,"px":"eNptkFt2hSAMRSUvAvfDD+8ApPMfRFsn1oSX1DYulmFzPB4CwLiFLYRwfX59X/b2nhmQMdRyfLU2CCPy/n7Usasa//jDi3PZj/fhu7mOguT641nGAaXspfxaJRDWPFuPN1ZQ8xHPzyLMhKe1fhvDLb/x5CVMU0+mACKWFGNMyfWsSKIuqMNQVRHXD77FnHMU1tBmZXOg5PqYX7Vy5j4f05sCmVPO9cCjpqFvw2bmmMY8hQFOs39FEQ95wmkMQT357V/vIYgAiESo05+sDNszLt386x467/4eoXFsteTHycG+uv1vE+NtjNW/ufefLPkXDLD6+35mWvy7fT1c/HtEeOYfGP7LP29W/f0PecjDXUSq1NofnT8bkA=="}]},"ball":{"frames":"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","blur":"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","poles":[[0.04521,0.11628,0.99219],[-0.19302,-0.09523,0.97656],[0.26573,-0.07736,0.96094],[-0.16934,0.27876,0.94531],[-0.07164,-0.36132,0.92969],[0.32689,0.24006,0.91406],[-0.43653,0.04742,0.89844],[0.31007,-0.35284,0.88281],[0.01029,0.49788,0.86719],[-0.36204,-0.37917,0.85156],[0.5476,0.03667,0.83594],[-0.44659,0.35728,0.82031],[0.09131,-0.58664,0.80469],[0.34036,0.51141,0.78906],[-0.61541,-0.15187,0.77344],[0.5727,-0.31263,0.75781],[-0.21684,0.63414,0.74219],[-0.27524,-0.62957,0.72656],[0.64299,0.28485,0.71094],[-0.68117,0.22922,0.69531],[0.35459,-0.6421,0.67969],[0.1756,0.72676,0.66406],[-0.63168,-0.42487,0.64844],[0.76566,-0.11535,0.63281],[-0.49452,0.61199,0.61719],[-0.04949,-0.79729,0.60156],[0.58336,0.56247,0.58594],[-0.82116,-0.02098,0.57031],[0.62769,-0.54619,0.55469],[-0.09504,0.83689,0.53906],[-0.50099,-0.68922,0.52344],[0.84419,0.17167,0.50781],[-0.74617,0.4483,0.49219],[0.24984,-0.84289,0.47656],[0.38878,0.79774,0.46094],[-0.83293,-0.32853,0.44531],[0.84319,-0.32311,0.42969],[-0.40674,0.81432,0.41406],[-0.25206,-0.88188,0.39844],[0.78721,0.48348,0.38281],[-0.91326,0.17645,0.36719],[0.5578,-0.75184,0.35156],[0.09715,0.93686,0.33594],[-0.70853,-0.62879,0.32031],[0.95233,-0.01504,0.30469],[-0.69559,0.65772,0.28906],[0.06896,-0.95941,0.27344],[0.5999,0.7574,0.25781],[-0.95795,-0.15389,0.24219],[0.81346,-0.53568,0.22656],[-0.23883,0.94787,0.21094],[-0.46571,-0.86311,0.19531],[0.92924,0.32283,0.17969],[-0.90577,0.39073,0.16406],[0.40496,-0.90221,0.14844],[0.31152,0.94091,0.13281],[-0.867,-0.48433,0.11719],[0.96813,-0.22892,0.10156],[-0.56006,0.82398,0.08594],[-0.14379,-0.98711,0.07031],[0.77357,0.63135,0.05469],[-0.99761,0.05704,0.03906],[0.69741,-0.71628,0.02344],[-0.03042,0.99951,0.00781],[-0.65273,-0.75755,-0.00781],[0.99278,0.11765,-0.02344],[-0.81112,0.58357,-0.03906],[0.20375,-0.97749,-0.05469],[0.50955,0.85756,-0.07031],[-0.95383,-0.28779,-0.08594],[0.8964,-0.43146,-0.10156],[-0.36889,0.92206,-0.11719],[-0.35013,-0.92724,-0.13281],[0.88254,0.4462,-0.14844],[-0.94978,0.26646,-0.16406],[0.51891,-0.83573,-0.17969],[0.18135,0.96383,-0.19531],[-0.78219,-0.58625,-0.21094],[0.96928,-0.09573,-0.22656],[-0.64754,0.72252,-0.24219],[-0.01054,-0.96614,-0.25781],[0.65745,0.70214,-0.27344],[-0.9545,-0.07329,-0.28906],[0.7495,-0.58772,-0.30469],[-0.15482,0.93458,-0.32031],[-0.51417,-0.78916,-0.33594],[0.90667,0.23316,-0.35156],[-0.82073,0.43769,-0.36719],[0.30742,-0.87117,-0.38281],[0.35919,0.84394,-0.39844],[-0.8286,-0.37679,-0.41406],[0.85859,-0.27963,-0.42969],[-0.44047,0.77954,-0.44531],[-0.19999,-0.8646,-0.46094],[0.72466,0.49774,-0.47656],[-0.862,0.12128,-0.49219],[0.54795,-0.66474,-0.50781],[0.04449,0.8509,-0.52344],[-0.60059,-0.59051,-0.53906],[0.83154,0.02937,-0.55469],[-0.6249,0.53314,-0.57031],[0.09929,-0.80425,-0.58594],[0.46336,0.65071,-0.60156],[-0.76947,-0.16431,-0.61719],[0.66758,-0.39228,-0.63281],[-0.22345,0.72774,-0.64844],[-0.32098,-0.67527,-0.66406],[0.67968,0.27578,-0.67969],[-0.6736,0.25061,-0.69531],[0.32037,-0.62605,-0.71094],[0.18237,0.66246,-0.72656],[-0.56764,-0.35629,-0.74219],[0.6418,-0.11752,-0.75781],[-0.38263,0.50536,-0.77344],[-0.0574,-0.61163,-0.78906],[0.44019,0.39839,-0.80469],[-0.57191,0.00345,-0.82031],[0.40244,-0.37316,-0.83594],[-0.04268,0.52251,-0.85156],[-0.30537,-0.39336,-0.86719],[0.46303,0.07903,-0.88281],[-0.36907,0.23791,-0.89844],[0.10292,-0.3923,-0.91406],[0.17174,0.32586,-0.92969],[-0.30704,-0.11004,-0.94531],[0.25519,-0.10714,-0.96094],[-0.09005,0.19549,-0.97656],[-0.03805,-0.11881,-0.99219]],"bhot":[[12,7],[12,9],[8,9],[8,9],[8,7],[8,6],[8,6],[12,6]],"start":[0.2994,-0.25948,0.91817],"pal":"tp2B7t6y//ra////oZl9FBxQIDB9OFC2mbL//9phiV0gypk48sphGAgwMBBQZXWl","flare":{"ms":57.14,"frames":["8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","4ciM+vXp//30////oZl9FBxQPE3abIrqmbL///TSsrHA8OLH+/DSGAgwMBBQZXWl","0rqI9u3W//zr////oZl9FBxQM0O7W3bZmbL//+uspJWL48mX+OOsGAgwMBBQZXWl","xq6F8ufH//vk////oZl9FBxQKzuhTGbKmbL//+SNmH1e2LVv9diNGAgwMBBQZXWl","vaSC8OG7//re////oZl9FBxQJDSMQFm+mbL//95zj2s60KVP89BzGAgwMBBQZXWl"]}},"clips":{"px":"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","list":[["stopped",16],["wound",16],["run",14],["lid",10],["back",11],["midnight",36],["runs",42],["missed",16],["tilt",20],["gameover",22]]},"pages":{"sprites":{"spring":["000000000000000000","000000000000000000","000000000000000000","000000111110000000","000011000001100000","001103333333311000","010033000000330100","010300033330003100","103300330003003010","103003003300300010","103003000300300010","103303330300300010","100300033000300010","010030000003000100","010003333330000100","001100000000011000","000011000001100000","000000111110000000","000000000000000000","000000000000000000"],"signal":["000000000000333300","000000000033333300","000002200333333300","000002233333330000","000003333333000000","000003333330000000","000003333000000000","000002200000000000","000002200000333000","000002200003133300","000002211103333300","000002200003333300","000002200000333000","000002200000000000","000002200000000000","000002200000000000","000002200000000000","002222222200000000","002222222200000000","111111111111000000"],"music":["000000000000000000","000000000003333330","000000333333333330","000003333333033300","000003330333303300","000003333000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000333300","000003300033333300","000333300033333300","033333300033333300","033333300000333000","033333300000000000","000333000000000000","000000000000000000"],"mouse":["000000000000000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000","003330000003330000","031113000031113000","311111333311111300","311113222231111300","033322222222333000","000222222222200000","000233222233200000","000230222203200000","101022222222010100","010102233220101000","000000222200000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000"],"dial7":["000000000000000000","000000000000000000","000000000000000000","000000333330000000","000333003003330000","003002003002003000","030000003000000300","302000003000002030","300000003000000030","300000003000000030","303200033300023030","300000333300000030","300000330000000030","302003330000002030","030003302000000300","003002003002003000","000333000003330000","000000333330000000","000000000000000000","000000000000000000"],"dial12":["00000000000000000000","00000000000000000000","00000033333330000000","00003300030003300000","00330200030002033000","03000000333000000300","30000000333000000030","30200000333000002030","00000000333000000003","00000000333000000003","03200000333000002303","00000000333000000003","00000000000000000003","30200000000000002030","30000000000000000030","03000000000000000300","00330200020002033000","00003300030003300000","00000033333330000000","00000000000000000000"],"watch":["00000002222200000000","00000002000200000000","00000002222200000000","00000003333300000000","00003330010033300000","00030111101111030000","00301000020000103000","03010020000010010300","30133300000000101030","31033333000000000130","31000333330000000130","31000003333000000130","31000000033000000130","31000000000000000130","30100000000000001030","03010000000000010300","00301000000000103000","00030111101111030000","00003330010033300000","00000003333300000000"],"cup":["000000000100000000","000000001110000000","000000010101000000","000000000100000000","000000000000000000","000000033333000000","000000333333200000","000003313333220000","000003333333220000","000003333332210000","003300333222103300","003300022211003300","003300000000003300","003333333333333300","000002222000000000","000000000222200000","000002222000000000","000000000222200000","000002222000000000","000000000222200000"],"lock":["000000000000000000","000000000000000000","000000333333300000","000003333333330000","000003300000333000","000003300000033000","000003300000033000","000003300000033000","000003300000033000","003333333333333300","003223322222233300","003222222222222300","003222220002222300","003222220002222300","003222222022222300","003222222022222300","003222222022222300","003222222222222300","003333333333333300","000000000000000000"],"open":["000000000000000000","000000222222200000","000000222222220000","000002220000220000","000002200000222000","000002200000022000","000002200000022000","000002200000022000","000000000000022000","002222222222222200","002000000000022200","002000000000000200","002000002220000200","002000002220000200","002000000200000200","002000000200000200","002000000200000200","002000000000000200","002222222222222200","000000000000000000"],"cuckoo":["0000000000000000000","0000000000000000000","2222220000000000000","1111120000000000000","1111120033333000000","0000120333303302200","0000123333303322000","0000123333333330000","0000123333333322000","0000123333333302200","0000133333333000000","0000333333300000000","0000123333000000000","2222222222000000000","0000120000000000000","0000120000000000000","1111120000000000000","1111120000000000000","1111120000000000000","0000000000000000000"],"owlet":["330000000000000330","033300000000033300","003333000003333000","000033333333300000","003333303033333000","030000033300000300","030033003003300300","030033003003300300","030000033300000300","003333303033333000","020000033300000200","020000003000000200","020002002002000200","020000000000000200","002002002002002000","000200000000020000","000022222222200000","000033000003300000","111111111111111110","000000000000000000"],"owl":["00000000000000000000000000000","30000000000000000000000000003","33300000000000000000000000333","23330000000000000000000003332","20033300000000000000000333002","20003333000000000000033330002","20000030330000000003303000002","20000000003300000333000000002","20000333333033033033333300002","20003002200300000300220030002","20030220022030003022002203002","20032203002230003220300223002","20302000000203030200000020302","02032200002230003220000223020","02030220022030003022002203020","02003002200303330300220030020","00200333333003330033333300200","00200000000000300000000000200","00200000000000000000000000200","00020000000000000000000002000","00002000000200000200000020000","00000200000000200000000220000","00000020000000000000002000000","00000002222222222222220000000"],"tower":["000000000000002220000000000000","000000000000220002200000000000","000000000022000000022000000000","000000002200000000000220000000","000000020000000000000002000000","000002200000000000000000220000","000220000000033333000000002200","022000000033300300333000000022","202000000300200300200300000020","002000003000000300000030000020","002000030200000300000203000020","002000030000000300000003000020","002000030000000300000003000020","002000030320003330002303000020","002000030000033330000003000020","002000030000033000000003000020","002000030200333000000203000020","002000003000330200000030000020","002000000300200300200300000020","102000000033300000333000000021","112000000000033333000000000021","112000000000000000000000000021","112000000000000000000000000021","112000000000000000000000000021"],"barrel0":["2032222222222222222222222222222222230000","2331131111111111111311113111111131133000","2331101111111111111011110111111101133000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2032222222222222222222222222222222230000"],"barrel1":["2032222222222222222222222222222222230000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2331111011111111011101111111101111133000","2331131111111111111311113111111131133000","2032222222222222222222222222222222230000"],"s0":[".33333.","3.....3","3.333.3","3.3.3.3","3.3.3.3","3.33..3","3....3."],"s1":["....333","..333..","333....","...3...","...3...","...3...",".33333."],"s2":["..33333","..3...3","..3...3","..3...3",".33..33","333.333",".3...3."],"s3":[".33.33.","3..3..3","3.333.3",".33333.",".3.3.3.",".33333.","..333.."],"s4":["..333..",".3.3.3.","3..3..3","3..33.3","3.....3",".3...3.","..333.."],"lamp_note":["0000001111000000","0000110000110000","0001000222001000","0010000200200100","0010000200000100","0010000200000100","0010022200000100","0010022200000100","0001000000001000","0000110000110000","0000001111000000"],"lit_note":["0000003333000000","0000333333330000","0003333000333000","0033333033033300","0033333033333300","0033333033333300","0033300033333300","0033300033333300","0003333333333000","0000333333330000","0000003333000000"],"b0":["01111100","10000010","10222010","12020210","12022210","12000210","10222010","10000010","01111100"],"b0lit":["03333300","33333330","33000330","30303030","30300030","30333030","33000330","33333330","03333300"],"lamp_owl":["0000001111000000","0000110000110000","0001000000001000","0010222002220100","0010202002020100","0010222002220100","0010000220000100","0010000220000100","0001000000001000","0000110000110000","0000001111000000"],"lit_owl":["0000003333000000","0000333333330000","0003333333333000","0033000330003300","0033030330303300","0033000330003300","0033333003333300","0033333003333300","0003333333333000","0000333333330000","0000003333000000"],"b1":["01111100","10000010","12020210","12222210","12222210","10000010","12222210","10000010","01111100"],"b1lit":["03333300","33333330","30303030","30000030","30000030","33333330","30000030","33333330","03333300"],"lamp_clock":["0000001111000000","0000110000110000","0001002222001000","0010020200200100","0010020200200100","0010020220200100","0010020000200100","0010020000200100","0001002222001000","0000110000110000","0000001111000000"],"lit_clock":["0000003333000000","0000333333330000","0003330000333000","0033303033033300","0033303033033300","0033303003033300","0033303333033300","0033303333033300","0003330000333000","0000333333330000","0000003333000000"],"b2":["01111102","10000012","10022212","10222212","12222012","12220012","12000012","10000012","01111102"],"b2lit":["03333302","33333332","33300032","33000032","30000332","30003332","30333332","33333332","03333302"]},"pages":{"open1":{"name":"open1","elements":[{"op":"sprite","name":"tower","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"TOWER","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"STOPPED","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"AT SEVEN","level":2}]},"open2":{"name":"open2","elements":[{"op":"sprite","name":"owl","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"FIVE","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"JOBS","level":3}]},"open3":{"name":"open3","elements":[{"op":"sprite","name":"dial12","x":4,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"THEN","level":2},{"op":"text","font":"3x5","x":28,"y":9,"s":"STRIKE","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"MIDNIGHT","level":3}]},"hold":{"name":"hold","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"HOLD + RELEASE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":17,"s":"BALL {BALL} OF 3","level":2,"align":"center"},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"PULL","max":60,"level":3,"ground":1}]},"stand":{"name":"stand","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":10,"s":"{JOB}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":17,"s":"BALL {BALL}","level":2},{"op":"text","font":"3x5","x":28,"y":17,"s":"{DID}/{NEED}","level":3},{"op":"text","font":"3x5","x":null,"y":17,"s":"{HOUR}:00","level":2,"align":"right"},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"WORK","max":60,"level":3,"ground":1}]},"job1":{"name":"job1","elements":[{"op":"sprite","name":"spring","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WIND","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SPRING","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job2":{"name":"job2","elements":[{"op":"sprite","name":"signal","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"SET","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SIGNALS","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job3":{"name":"job3","elements":[{"op":"sprite","name":"music","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WAKE","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MUSIC","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job4":{"name":"job4","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"CATCH","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job5":{"name":"job5","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"START","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"work":{"name":"work","elements":[{"op":"text","font":"3x5","x":0,"y":0,"s":"THE NIGHT'S WORK","level":2},{"op":"sprite","name":"s0","x":4,"y":7},{"op":"sprite","name":"s1","x":16,"y":7},{"op":"sprite","name":"s2","x":28,"y":7},{"op":"sprite","name":"s3","x":40,"y":7},{"op":"sprite","name":"s4","x":52,"y":7},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":3,"upto":"J0","step":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":3,"upto":"J1","step":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":3,"upto":"J2","step":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":3,"upto":"J3","step":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":3,"upto":"J4","step":1},{"op":"text","font":"3x5","x":0,"y":19,"s":"NIGHT {NIGHT}","level":3},{"op":"text","font":"3x5","x":null,"y":19,"s":"BACK {BACK}","level":3,"align":"right"}]},"oclock":{"name":"oclock","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"+ TURN BACK","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"HIT CUCKOO","level":2}]},"oclock2":{"name":"oclock2","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"HIT CUCKOO","level":2}]},"catchset":{"name":"catchset","elements":[{"op":"sprite","name":"cup","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"THE CATCH","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"IS SET","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"10,000","level":2}]},"hoot":{"name":"hoot","elements":[{"op":"sprite","name":"owl","x":4,"y":0},{"op":"text","font":"3x5","x":36,"y":2,"s":"SHE","level":3},{"op":"text","font":"3x5","x":36,"y":9,"s":"THINKS","level":3},{"op":"text","font":"3x5","x":36,"y":16,"s":"AGAIN","level":3}]},"song1":{"name":"song1","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":0,"s":"GRANDFATHER'S","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"CLOCK","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":6,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":6,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0lit","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song2":{"name":"song2","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":0,"s":"MOUNTAIN","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"KING","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":6,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":6,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1lit","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song3":{"name":"song3","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":3,"s":"GREENSLEEVES","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":3,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":3,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2lit","x":56,"y":15}]},"playing":{"name":"playing","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"{SONG}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":17,"s":"ALL X2","level":2},{"op":"text","font":"3x5","x":null,"y":17,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"SECS","max":30,"level":3,"ground":1}]},"rail1":{"name":"rail1","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail2":{"name":"rail2","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE OWL","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lit_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail3":{"name":"rail3","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE CLOCK","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lit_clock","x":44,"y":13}]},"slip":{"name":"slip","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"SIGNAL SLIPS TO","level":2,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13,"blink":"on"},{"op":"sprite","name":"lamp_note","x":4,"y":13,"blink":"off"},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"climb":{"name":"climb","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"ROUND","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"2,000","level":2}]},"toowl":{"name":"toowl","elements":[{"op":"sprite","name":"owlet","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"ROUND TO","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"THE OWL","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"2,000","level":2}]},"claw":{"name":"claw","elements":[{"op":"sprite","name":"owlet","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"BACK TO","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"HER CLAW","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"1,500","level":2}]},"siding":{"name":"siding","elements":[{"op":"sprite","name":"owlet","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"THE","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"SIDING","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"AGAIN: X2","level":2}]},"hunt":{"name":"hunt","elements":[{"op":"sprite","name":"owlet","x":12,"y":2},{"op":"text","font":"3x5","x":36,"y":1,"s":"HUNT","level":2},{"op":"text","font":"5x7","x":36,"y":8,"s":"X{N}","level":3},{"op":"text","font":"3x5","x":36,"y":17,"s":"{POINTS}","level":3}]},"ticks":{"name":"ticks","elements":[{"op":"sprite","name":"dial7","x":4,"y":2},{"op":"text","font":"3x5","x":28,"y":6,"s":"IT TICKS","level":3},{"op":"text","font":"3x5","x":28,"y":13,"s":"{LEFT} MORE","level":3}]},"mousep":{"name":"mousep","elements":[{"op":"sprite","name":"mouse","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"A MOUSE","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"{LEFT} TO GO","level":2}]},"under":{"name":"under","elements":[{"op":"sprite","name":"mouse","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"UNDER THE","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"MACHINE","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"2,000","level":2}]},"latched":{"name":"latched","elements":[{"op":"sprite","name":"lock","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"IS SHUT","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"{SECS} SECONDS","level":2}]},"unlatched":{"name":"unlatched","elements":[{"op":"sprite","name":"open","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"IS OPEN","level":3}]},"mice":{"name":"mice","elements":[{"op":"sprite","name":"mouse","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":28,"y":13,"s":"ARE BACK","level":3}]},"mstart":{"name":"mstart","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"MIDNIGHT!","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":11,"s":"HIT THE LIGHTS","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"12 IN {SECS} SECS","level":2,"align":"center"}]},"strike":{"name":"strike","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":0,"y":11,"s":"HIT ANY LIGHT","level":3,"blink":"on"},{"op":"text","font":"3x5","x":0,"y":11,"s":"HIT ANY LIGHT","level":2,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":11,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":17,"w":60,"h":4,"value":"STROKES","max":12,"level":3,"ground":1,"seg":[4,1]},{"op":"bar","x":2,"y":23,"w":60,"h":1,"value":"TIME","max":60,"level":2,"ground":1}]},"up":{"name":"up","elements":[{"op":"text","font":"3x5","x":null,"y":1,"s":"THE TOWER RUNS","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":2,"align":"center","blink":"off"},{"op":"text","font":"3x5","x":null,"y":18,"s":"NOW NIGHT {NIGHT}","level":2,"align":"center"}]},"again":{"name":"again","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"MISSED IT","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"SEVEN","level":2},{"op":"text","font":"3x5","x":24,"y":17,"s":"AGAIN","level":2}]},"caught":{"name":"caught","elements":[{"op":"sprite","name":"cup","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"CAUGHT!","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"UP YOU GO","level":3}]},"turnback":{"name":"turnback","elements":[{"op":"sprite","name":"watch","x":12,"y":2},{"op":"text","font":"3x5","x":36,"y":2,"s":"TIME","level":3},{"op":"text","font":"3x5","x":36,"y":9,"s":"TURNS","level":3},{"op":"text","font":"3x5","x":36,"y":17,"s":"BACK","level":3}]},"forward":{"name":"forward","elements":[{"op":"sprite","name":"watch","x":4,"y":2},{"op":"text","font":"3x5","x":28,"y":6,"s":"ON AGAIN","level":3},{"op":"text","font":"3x5","x":28,"y":13,"s":"{BACK} LEFT","level":2}]},"saved":{"name":"saved","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"BALL SAVED","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":17,"s":"HOLD + RELEASE","level":2,"align":"center"}]},"warn":{"name":"warn","elements":[{"op":"sprite","name":"spring","x":8,"y":2},{"op":"text","font":"3x5","x":28,"y":2,"s":"STEADY!","level":3},{"op":"text","font":"3x5","x":28,"y":9,"s":"ONE MORE","level":3},{"op":"text","font":"3x5","x":28,"y":17,"s":"TILTS IT","level":2}]},"tilted":{"name":"tilted","elements":[{"op":"text","font":"5x7","x":null,"y":2,"s":"TILT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"SPRING IS LOOSE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"BALL {BALL} IS LOST","level":2,"align":"center"}]},"over":{"name":"over","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"GAME OVER","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":17,"s":"NIGHT {NIGHT}, {HOUR}:00","level":2,"align":"center"}]},"high":{"name":"high","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"BEST NIGHT","level":2},{"op":"text","font":"3x5","x":20,"y":13,"s":"{HIGH}","level":3}]},"newhigh":{"name":"newhigh","elements":[{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":3,"blink":"on"},{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":1,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":5,"s":"HER BEST NIGHT","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":2,"align":"center","blink":"off"}]},"atitle":{"name":"atitle","elements":[{"op":"text","font":"5x7","x":null,"y":4,"s":"ESCAPEMENT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":15,"s":"FLOPPY FLIPPER","level":2,"align":"center"}]},"atplay":{"name":"atplay","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"WIND IT UP","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":14,"s":"ANY FLIPPER KEY","level":2,"align":"center"}]},"athelp":{"name":"athelp","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"PRESS H","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":13,"s":"FOR HELP","level":2,"align":"center"}]},"awake":{"name":"awake","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"THE MUSIC WAKES","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"{HOUR}:00 +{POINTS}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":13,"s":"NOW CHOOSE","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":19,"s":"A SONG","level":2,"align":"center"}]},"begun":{"name":"begun","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"THE MUSIC WAKES","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"{DID} OF {NEED}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"AGAIN AFTER","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"THE SONG","level":2,"align":"center"}]},"away":{"name":"away","elements":[{"op":"sprite","name":"mouse","x":4,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"{DID} OF {NEED}","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"THEY COME","level":2},{"op":"text","font":"3x5","x":24,"y":17,"s":"BACK","level":2}]}}},"fonts":{"3x5":{" ":"000/000/000/000/000","!":"010/010/010/000/010","\"":"101/101/000/000/000","'":"010/010/000/000/000","(":"001/010/010/010/001",")":"100/010/010/010/100","*":"000/101/010/101/000","+":"000/010/111/010/000",",":"000/000/000/010/100","-":"000/000/111/000/000",".":"000/000/000/000/010","/":"001/001/010/100/100","0":"010/101/101/101/010","1":"010/110/010/010/111","2":"110/001/010/100/111","3":"110/001/010/001/110","4":"101/101/111/001/001","5":"111/100/110/001/110","6":"011/100/110/101/010","7":"111/001/010/010/010","8":"010/101/010/101/010","9":"010/101/011/001/110",":":"000/010/000/010/000","<":"001/010/100/010/001","=":"000/111/000/111/000",">":"100/010/001/010/100","?":"110/001/010/000/010","A":"010/101/111/101/101","B":"110/101/110/101/110","C":"011/100/100/100/011","D":"110/101/101/101/110","E":"111/100/110/100/111","F":"111/100/110/100/100","G":"011/100/101/101/011","H":"101/101/111/101/101","I":"111/010/010/010/111","J":"001/001/001/101/010","K":"101/101/110/101/101","L":"100/100/100/100/111","M":"101/111/111/101/101","N":"110/101/101/101/101","O":"111/101/101/101/111","P":"110/101/110/100/100","Q":"010/101/101/110/011","R":"110/101/110/101/101","S":"011/100/010/001/110","T":"111/010/010/010/010","U":"101/101/101/101/111","V":"101/101/101/101/010","W":"101/101/111/111/101","X":"101/101/010/101/101","Y":"101/101/010/010/010","Z":"111/001/010/100/111"},"5x7":{" ":"00000/00000/00000/00000/00000/00000/00000","!":"00100/00100/00100/00100/00100/00000/00100","\"":"01010/01010/01010/00000/00000/00000/00000","#":"01010/01010/11111/01010/11111/01010/01010","$":"00100/01111/10100/01110/00101/11110/00100","%":"11000/11001/00010/00100/01000/10011/00011","&":"01100/10010/10100/01000/10101/10010/01101","'":"01100/00100/01000/00000/00000/00000/00000","(":"00010/00100/01000/01000/01000/00100/00010",")":"01000/00100/00010/00010/00010/00100/01000","*":"00000/00100/10101/01110/10101/00100/00000","+":"00000/00100/00100/11111/00100/00100/00000",",":"00000/00000/00000/00000/01100/00100/01000","-":"00000/00000/00000/11111/00000/00000/00000",".":"00000/00000/00000/00000/00000/01100/01100","/":"00000/00001/00010/00100/01000/10000/00000","0":"01110/10001/10011/10101/11001/10001/01110","1":"00100/01100/00100/00100/00100/00100/01110","2":"01110/10001/00001/00010/00100/01000/11111","3":"11111/00010/00100/00010/00001/10001/01110","4":"00010/00110/01010/10010/11111/00010/00010","5":"11111/10000/11110/00001/00001/10001/01110","6":"00110/01000/10000/11110/10001/10001/01110","7":"11111/00001/00010/00100/01000/01000/01000","8":"01110/10001/10001/01110/10001/10001/01110","9":"01110/10001/10001/01111/00001/00010/01100",":":"00000/01100/01100/00000/01100/01100/00000",";":"00000/01100/01100/00000/01100/00100/01000","<":"00010/00100/01000/10000/01000/00100/00010","=":"00000/00000/11111/00000/11111/00000/00000",">":"01000/00100/00010/00001/00010/00100/01000","?":"01110/10001/00001/00010/00100/00000/00100","@":"01110/10001/00001/01101/10101/10101/01110","A":"01110/10001/10001/10001/11111/10001/10001","B":"11110/10001/10001/11110/10001/10001/11110","C":"01110/10001/10000/10000/10000/10001/01110","D":"11100/10010/10001/10001/10001/10010/11100","E":"11111/10000/10000/11110/10000/10000/11111","F":"11111/10000/10000/11110/10000/10000/10000","G":"01110/10001/10000/10111/10001/10001/01111","H":"10001/10001/10001/11111/10001/10001/10001","I":"01110/00100/00100/00100/00100/00100/01110","J":"00111/00010/00010/00010/00010/10010/01100","K":"10001/10010/10100/11000/10100/10010/10001","L":"10000/10000/10000/10000/10000/10000/11111","M":"10001/11011/10101/10101/10001/10001/10001","N":"10001/10001/11001/10101/10011/10001/10001","O":"01110/10001/10001/10001/10001/10001/01110","P":"11110/10001/10001/11110/10000/10000/10000","Q":"01110/10001/10001/10001/10101/10010/01101","R":"11110/10001/10001/11110/10100/10010/10001","S":"01111/10000/10000/01110/00001/00001/11110","T":"11111/00100/00100/00100/00100/00100/00100","U":"10001/10001/10001/10001/10001/10001/01110","V":"10001/10001/10001/10001/10001/01010/00100","W":"10001/10001/10001/10101/10101/10101/01010","X":"10001/10001/01010/00100/01010/10001/10001","Y":"10001/10001/10001/01010/00100/00100/00100","Z":"11111/00001/00010/00100/01000/10000/11111"}},"music":{"snd":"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AAAPAAAETwAPAAACAAAPAAAFUwAPAAAADwT/AlgADwAABwAADwAAAlMADwAACQAADwAAAlgADwAADAAADwAAAlMADwAAEAAADwAADDQADwAAAA8E/wI+AA8AAAJDAA8AAAAPA/8CQAAPAAACRwAPAAAADwP/AkoADwAAAkUADwAAAA8D/wJiAA8AAANWAA8AAAAPA/8CZAAPAAADWAAPAAAADwP/AmcADwAAA1sADwAAAA8D/wI7AA8AAAQ0AA8AAAAPA/8CUwAPAAAADwX/AjcADwAAAgAADwAAAlsADwAABE8ADwAAAA8F/wI3AA8AAAIAAA8AAAJfAA8AAARTAA8AAAAPBf8CNwAPAAACAAAPAAACYgAPAAAEVgAPAAAAEQX/AlMADwAAAkwADwAAA0cADwAACUAADwAAAA8D/wIyAA8AAAJRAA8AAAAPBP8CPgAPAAACQwAPAAACRQAPAAACRwAPAAACSgAPAAAADwH/AlgADwAAAA8E/wJKAA8AAAJFAA8AAANAAA8AAAAPBf8CQAAPAAAEOdAPAAADSgAPAAAADwX/AkAADwAABDnQDwAAA0UADwAAAA8F/wJFAA8AAANKAA8AAAAPBf8CSgAPAAACTwAPAAAEUwAPAAAADwX/Ak8ADwAAAlMADwAABFYADwAAAA8E/wJHAA8AAAIAAA8AAAQ3AA8AAAAQA/8DURQPAAACAAAPAAADUxQPAAACAAAPAAADURQPAAAAEAX/CUMADwAABAAADwAAEkD/DwAAABAF/wNfFA8AAAIAAA8AAARiIA8AAAAQBf8DYhQPAAACAAAPAAAEZCAPAAAAEAX/A2QUDwAAAgAADwAABGcgDwAAABAD/wJkAA8AAAQAAA8AAAJnAA8AAAAPBv8DNwAPAAACAAAPAAACSgAPAAACTwAPAAAEUwAPAAAADwT/AkcADwAAAzQADwAAAA8F/wJYAA8AAAIAAA8AAAJbAA8AAAUAAA8AAAJWAA8AAAIAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAIAAA8AAAJWAA8AAAIAAA8AAAJbAA8AAAYAAA8AAAJYAA8AAAIAAA8AAAJTAA8AAAUAAA8AAAJWAA8AAAAPBf8FPjAPAAAAEAb/CU8ADwAABAAADwAAEEwADwAAAA8G/wJPAA8AAAJTAA8AAAJWAA8AAAJbAA8AAAJWAA8AAAVbAA8AAAAPBv8DOdAPAAACAAAPAAAKNAYPAB8DAAAPAAADSgAPAAADTwAPAAADUwAPAAAGVgAPAAAADwb/BEoADwAAB08ADwAABE4ADwAABk8ADwAAAA8G/wRAAA8AAARCAA8AAARDAA8AAARFAA8AAAZHAA8AAAAPBv8ETAAPAAAITwAPAAAEUQAPAAAGUwAPAAAADwX/BTQ4DwAAAA8D/wJTAA8AAAIAAA8AAANPAA8AAAARBv8CUwAPAAACTAAPAAAIQAAPAAAAEQb/AlYADwAAAk8ADwAACEMADwAAABEG/wJYAA8AAAJRAA8AAAhFAA8AAAARBv8CWgAPAAACUwAPAAAIRwAPAAAAEQb/Al0ADwAAAlYADwAACEoADwAAABEG/wJfAA8AAAJYAA8AAAhMAA8AAAARBv8CYgAPAAACWwAPAAAITwAPAAAAEQb/AmQADwAAAl0ADwAACFEADwAAABEG/wJmAA8AAAJfAA8AAAhTAA8AAAARBv8CaQAPAAACYgAPAAAIVgAPAAAAEQb/AmsADwAAAmQADwAACFgADwAAABEG/wJuAA8AAAJnAA8AAAhbAA8AAAASBf8DTAAPAAADRgAPAAADTAAPAAADRgAPAAAADwb/AjsADwAAAzcADwAAAA8G/wI7AA8AAAM3AA8AAAkAAA8AAAJTAA8AAAgAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAQAAA8AAAJYAA8AAAASBv8DN0APAAADO0APAAADQEAPAAAEQ1APAAAADwb/AkMADwAAAkoADwAABE8ADwAAAA8G/wJYAA8AAANPAA8AAAAPAv8CNNAPAAAAEgb/BDQADwAfAgAADwAABDQADwAfABIH/wc0Cg8AHwc6EA8AHwpSuA8AAAg3MA8AAAhA3A8AAAk5Gg8AAAk+8A8AAA47/A8ABwA=","songs":{"clock":"Qk0BAgcGAAAQEQEFFgCeABoBBQgFCyQy/z0lNP89JjY7PSc0/z0oMjg9KTU6PSoz/z0pNjw9KzM5PSw3Oz0tMv89LDc7PS4y/z0v////JjY7PTA0/z0xMjg9AA7/IgEPGSMCEBohAxcZIQQOGCEFEhwjBhMdIQUUHiEHERshCBUfIwkO/yIIFR8hCg7/IgsWIP8CEBojDBcZIQ0OGCEwATwBVAFsAYQBlAGsAccB1wHvAQgCHgIrAjUCQAJOAlwCagJ4AoYClAKiArACvALKAuEC+QIRAygDQANYA3ADiQOWA7oDywPwA/sDEQQkBDUEQgRYBHEEfgSUBKUEswS+BMUEzwTWBN0E5QTtBPUE/QQDBQkFEwUdBScFAAAFCQoACAAEBwMHAwkDCAkAAwAGAAAIAAQAAoDOSgIK/4DPTwQWzU4CCU8CCc9RBBbNTwIJUQIJ/4DPUwQWzVQCCVMCCc9MBBbNUQIJUQIJ/4DPTwQWzU8CCU8CCc9OBBbNTAIJTgIJ/4HPTwgwAASAzU8CCVMCCf+Az1YEFs1TAglRAgnPTwQWzU4CCU8CCf+Az1ECCc1PAglOAglMAgnPSgQWzU8CCVMCCf+Ez1EIMAAEgM1KAglKAgn/gM9PBBbNSgIJSgIJz0wCCc1MAglKBBb/gM5WAgUAAlMCBQACVgIFAALNSgIJSgIJ/4DOVgIFAAJTAgUAAlYCBQACzUoEFv+Az08EEgAEUQQSAAT/gc9PCDCDTggw/4HPTwxKgM1KBBb/zSsECyYECysECyYEC//NKwQLJgQLKgQLJgQL/80rBAsmBAstBAsoBAv/zSYECy0ECyYECyoEC//NKwQLLwQLKAQLLwQL/80mBAstBAsrBAsmBAv/zSsECy8ECy0ECzEEC//NKwQLJgQLJAQLKwQL/84rBAsABCYECwAE/80mBAsrBAsmBAsmBAv/AAKhyj4CDAACPgIMAAI+AgwAAj4CDP8AAqHKPgIMAAI+AgwAAqI+AgwAAj4CDP8AAqHKPgIMAAI+AgwAAqNAAgwAAkACDP8AAqTKPgIMAAI+AgwAAj4CDAACPgIM/wACoco+AgwAAj4CDAACpUACDAACQAIM/wACoso+AgwAAj4CDAACoT4CDAACPgIM/wACoco+AgwAAj4CDAACpkACDAACQAIM/wACoco+AgwAAj4CDAACp0ACDAACoT4CDP+hPgQZAASiPgQZAAT/zkwCDYxMAg2LzEcCDYxHAg2LzkwCDYxMAg2LzEcCDYxHAg3/zkwEGs1HBBrOTAQazUcEGv+KyzcCDYxMAg2LzEcCDYxHAg2LzkwCDYxMAg2LzEcCDYxHAg3/AAgABAACy0oCCP9PBBTKTgIHTwIHzFEEFMpPAgdRAgf/UwQUylQCB1MCB8xMBBTKUQQU/08EFMpPBBROBBRMAgdOAgf/TwQRAAjKTwIEUwIE/1YEFMpTAgdRAgfMTwQUyk4CB08CB/9RAgfKTwIHTgIHTAIHzEoEFMpPAgdTAgf/UQQRAAjKSgIESgIE/08EFMpKAgdKAgfLTAIHykwCB0oEFP/KVgQRUwQRVgQRSgIHSgIH/8pWBBFTBBFWBBFKBBT/TwQRAARRBBEABP9PCCtOCCv/TwgrAATKSgQR/8krCAwACP/JJggMAAj/ySsIDCYIDP/JKwgMKAgM/8krCAwtCAz/ySsIDCQIDP+oxz4QZ/+ixz4QZ/+oxz4IM6lACDP/qMc+CDOjQAgz/6jHPggzqkMIM//KTAQayEcEGspMBBrIRwQa/w==","king":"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","green":"Qk0BAgkIAAAMEQEFFgCeAPYABQkFCxkjKisaIygrGyT/KxwjKCsdJSkrGiMoKxsk/yseJ/8rHyMqKyAm/ysbJP8rHCMoKyElKSsgJv8rGyT/Kx4n/ysiIyorAA8QFgEKEBcCCxEWAwoQFgQMEhYBChAWAgsRFgUNExYGDxUWBw4UGAILERYDChAWCAwSFgcOFBgCCxEWBQ0TFgkPEBb8AAYBGwEwAUUBVwFvAXUBhgGVAaIBqgGyAboBwgHKAc4B4gH2AQoCHgIyAkECSQJUAl8CaAJ7Ao4CoQKxAscCzQLcAugC8gL4Av4CBAMKAxMDGwMjAzADAAAECQcAAAYABIDNTAIQ/4DPTwQhzVECEM5TAxnMVQEHUwIQ/4DPUQQhzU4CEM5KAxnMTAEHTgIQ/4DPTwQhzUwCEM5MAxnMSwEHTAIQ/4DPTgQhzUsCEM5HBCHNTAIQ/4DPTwMZzE4BB0wCEM5LAxnMSQEHSwIQ/4LPTAxl/4HPVgYygFYDGc1VAQdTAhD/gM9OBCHNSwIQhM5HBjL/gs9MCEMAAoDNTAIQ/8soBjEvBjH/yyYGMS0GMf/LIwYxKgYx/8soBjEjBjH/yysGMSYGMf8oDGT/yzQCEDsCEEACEEMCEEACEDsCEP/LMgIQOQIQPgIQQgIQPgIQOQIQ/8svAhA2AhA7AhA/AhA7AhA2AhD/yzQCEDsCEEMCEC8CEDYCEDsCEP/LNwIQOwIQPgIQQwIQPgIQOwIQ/8s0AhA7AhBAAhChQwYy/0wGM8pHBjP/isk0BjOLykcGM/+KyTcGM4vKRwYz/wAGAATKTAII/08EGcpRAgjLUwMRyVUBBVMCCP9RBBnKTgIIy0oDEclMAQVOAgj/TwQZykwCCMtMAxHJSwEFTAII/04EGcpLAgjLRwQZykwCCP9PAxHJTgEFTAIIy0sDEclJAQVLAgj/TAYqAAb/VgYqy1YDEclVAQVTAgj/TgQZyksCCMtHBir/TAYqAATKTAII/4jJKAwM/4jJJgwM/4jJIwwM/4jJKwwM/4jJKAYMIwYM/wAGosdABjL/AAaixzsGMv8ABsdAAhBHAhBMAhD/ykwGM8hHBjP/","midnight":"Qk0BAQUAAAAQEgIFFgDuAEYBAAgFCwAC/wQBA/8FBhv/KQcb/ykIIP8pCRv/KQob/ykLIf8pChv/KQwe/ysGGyMqBxskKgggIyoJGyMrChsjKgshJSoKGyMqDB4nKwAC/wQBA/8FDRv/KQ4b/ykPG/8pEB//KREb/ykSG/8pExv/KRQf/ysNGyMqDhv/Kg8bIyoQHygrERsjKhIb/yoTGyMqFB8oKwAC/wQBA/8FFRv/KRYc/ykXHf8pGB7/KRUb/ykWHP8pGSL/KRob/ysVGyMqFhwlKhcdJioYHicrFRsjKhYcJSoZIiMqGhsjK1IBVQFxAXgBjAGhAcAB1wHuAQUCHwI2AlACcAKKAqECvgLeAvgCDwMsA0ADVQNqA38DmQOxA9ED6wMFBB8EOQRTBG0EhwShBKwEtwTCBM0E2ATjBAsFQQUAAAMHAwAEBwMIBQkAEP8ACM1AAQQ+AQRAAQRCAQRDAQRCAQRDAQRFAQT/zSgIJgAI/80oBBEoBBEoAgcoAgcoAgcoAgf/is40BBSMykwEFIrONAQUjMpMBBT/is40BBSNyygEFCgCCigCCswoAQUoAQXNKAEFKAEF/89MBBLNSgIITAIIz04EEs1MAghOAgj/z08EEs1RAghPAgjPSAQSzU4CCE4CCP/PTAQSzUwCCEwCCM9KBBLNSAIISgII/4LPTAgmgM1MAQRKAQRMAQROAQRPAglTAgn/z1MEEs1PAghOAgjPTAQSzUoCCEwCCP/PTgIIzUwCCEoCCEgCCM9HBBLNTAIITwII/4TPTggmgM1OAQRMAQROAQRPAQRRAQRPAQROAQRKAQT/z0ACCM1CAghDAghFAgjPRwIIzUMCCEcEEv/PRgIIzUICCEYEEs9FAgjNQQIIRQQS/89AAgjNQgIIQwIIRQIIz0cCCM1DAghHAghMAgj/z0oCCM1HAghDAghHAgjPSgIIzUoBBEcBBEoCCUcCCf/PTAIIzU4CCE8CCFECCM9TAgjNTwIIUwQS/89SAgjNTgIIUgQSz1ECCM1NAghRBBL/z0wCCM1OAghPAghRAgjPUwIIzU8CCFMCCFgCCP/PVgIIzVMCCE8CCFMCCITPVggm/89PBBLNUQIIz1MEEs1UAgjPUwQS/89RBBLNTgIIz0oEEs1MAgjPTgQS/89PBBLNTAIIz0wEEs1KAgjPTAQS/89OBBLNSgIIz0cEEs1HAQRIAQRKAglMAgn/z08EEs1OAgjPTAQSzUoCCM9IAghKAgj/gs9MCCaAzUwBBE4BBE8BBFEBBFMBBFEBBE8BBEoBBP/NKAIIKAIINAIIKAIIKAIINAIIKAIINAII/80mAggmAggyAggmAggmAggyAggmAggyAgj/zSQCCCQCCDACCCQCCCQCCDACCCQCCDACCP/NIwIIIwIILwIIIwIIIwIILwIIIwIILwII/80rAggrAgg3AggrAggrAgg3AggmAggrAgj/zSgCCCgCCDQCCCgCCCYCCDICCCYCCDICCP/NJgIIJgIIMgIIJgIIIwIILwIIMgIIJgII/80oAggoAgg0AggoAggkAggwAggmAggyAgj/oUAGG0AGG0AEEf+iQAYbQAYbQAQR/6M+Bhs+Bhs+BBH/pEAGG0AGG0AEEf+hOwYbOwYbOwQR/6U+Bhs+Bhs+BBH/jSgCCozKTAIKi81MAgqMykwCCo3MKAIKjMpMAgqLzUcCCozKTAIK/43OKAIKjMtMAQVMAQWLzkwCCozLTAEFTAEFjc4oAgqMy0wBBY0oAQWLzkcCCozLTAEFTAEF/43OKAIKjMtMAQVMAQWLzkwCCozLTAEFTAEFjc0oAQWOKAEFjc4vAQUvAQUoAQWOKAEFjS8BBS8BBf8=","eattract":"Qk0BAQcAAAAQCAAAFgA2AFYABQgFCwAICw4BCQwOAggLDgMKDQ4ECAsOBQkMDgYICw8HCf8OWABjAG4AeQCBAIkAlACaAKkArgCzALgAxwDWAOUA7gAAAE8IL8pOBBNPBBP/UQgvyk8EE1EEE/9TCC/KVAQTUwQT/0wIL8pRCC//Twgvyk8IL/9OCC/KTAQTTgQT/08ILwAI/8pTBBNRBBPJTwQTSgQT/8grEGf/yCYQZ//IJBBn/wACxz4CDUMCDUcCDQAI/wACxz4CDUUCDUgCDQAI/wACx0ACDUMCDUgCDQAI/8lMCDjHRwg4/4rLNwg4i8dHCDj/","sjob":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBGAFcAZABxAH0AjQChAAAABQkKAAQHAAjOUwIHUQIHTwIHSgIH/89KAgdRAgdTAgeBTwYbAAT/zSsEEgAEKwQSJgQS/80mBBImAggrBhwABP+hyz4IJz4EEz4EE/+iPgQToz4CCaHPPgYdAAT/is83CCiMzEwCCkcCCkwCCkcCCv+MTAIKRwIKTAIKis83Bh6LykcEFP8=","sruns":"Qk0BAQYAAAAgAQABFgAaACIAAAgFCwABAgMqAHIAlgCzAAAABQkEBwMIQwIKQwEERwEEzUMBBEcBBEoBBEcBBM5DAQRHAQRKAQRPAQTPUwEEVgEEWwEEXwEEVgIJUwIJVgIJgVsEFYBTAglRAglPAgn/AAjOKwIKAAIrAgorAgorAgomAgorAgowBBYmAgomAgorAgr/AAihPgQXos5DBBehzz4GI6NABBeiPgQXoT4CC/+NzSgCDIxMAgyNKAIMjEwCDI3OKAIMKAIMKAEGKAEGKAEGKAEGis83BBiNzCgCDIrPNwQYPgIMjcwoAgyKzzcCDP8=","smissed":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEEASABSAAAAAwcHAM5YAglWAglTAQNRAQNPAQNMAQOCzUAILf8ACM0oCC3/octACC+iNAgv/0wCDEcCDEwCDAACis80CDD/","sover":"Qk0BAQUAAAAQBAABFgAmAEQAAAgFCwAECP8BBQkMAgYKDQMHCw5OAFoAcQB8AIMAjwCXAJ8ApgC0AL4AyADOAN4A5wAAAAUJCgAIAAQHzk8ECwAEUQQLAAT/zlMEEM1UAgZTAgbOTAQQzFECBlECBv+BzU8II4PMTggj/4VPCB8ACP/NKwQLAAQmBAsABP/LKwgkLQgk/8smCCQmCCT/yysIHwAI/6HNPgQTAASiPgQTAAT/ocs+CCejQAgn/6HLPggnoj4IJ/+kyjcQT/9MBBTKRwQUzEwEFMpHBBT/y0wIKMlHCCj/is43CCiLyUcIKP8=","sbest":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBoAIoAmACoALEAwQDWAAAABQkEBwoAz1sCCc1aAQRYAQRWAQRUAQRTAQRRAQTPWwEEzVoBBFgBBFYBBFQBBFMBBFEBBE8BBP/PWgEEzVsBBFYBBFgBBFMBBFQBBE8BBFEBBIHPWwYdAAL/zSsEEiYEEisEEiYEEv/NJgQSJgIIJgIIKwYcAAL/ocs+CCc+CCf/oj4EE6M+BBOhzz4GHQAC/4rONwQUjcooBBSKzj4EFI3KKAQU/43KKAIKKAIKKAEFKAEFKAEFKAEFis83CCj/","slost":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEAATABaAAAABQAEAM5TAgpRAQTNTwIKzEwDD8tKAw/KQwUV/8srBBQABAACKwYg/6HKPgQXAAQAAqI3BiP/zUwCDEcCDMxMAxLLRwMSykwGJP8=","stilt":"Qk0BAQYAAAAQAQAAFgAaACIAAAgFCwABAgMmADcARgBQAAAABgwACAAByzsCCTQBAwACLwIJ/84oBBUAAi4CCQACKAYh/wACoc80BiMACP+NzygBBgABKAEGAAHOLwEGAAEoAQYoAQYAAY7NKAEGAAHMKAEGAALLKAEGAAH/","sback0":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAGoAigAAAIfPTwQehk4BBUwBBodOAg2GTwEGTwEFh08CDoZRAQVRAQWHTAIOhlMBBVQBBodTAg2GUQEGTwEFh1ECDoZPAQVOAQWHTwQf/8grBB4mAg4mAg0rBB8tBB4rAg4rAg0mBB8mAg0rBB//AAGMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLzkwCEf8=","sback1":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAHoAkQAAAIfPSgINhkcBBkMBBUcBBUoBBkwBBUcBBUMBBkcBBUUBBUMBBkIBBUABBYdFAg6GQQEFRQEGh0YCDYZCAQZGAQWHRwIOhkMBBUcBBUUBBkMBBUIBBUABBv/IKwYvKAYvKAINKAQfKAINKAQfKAYv/wABjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi85MAhH/","sback2":"Qk0BBAQEBAU8AQAAFgAaACAABgkFCwAB/wIiAG4AiwAAAIfPTAYWhksCBodLBA6GTAIFh08EDoZTAgZVAgVTAgZRAgWHTwQOhk4CBkwCBUoCBk4CBYdRBA6GUwIGVQIFUwIGUQIFh08EDkwGF//IKAYWIwYXKAYWKAYXKAYWJgYXJgYWKAYXKAww/0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi0wEEYxHAgmLRwQRjEwCCItMBBGMRwIJi0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi85MBhr/"}},"sound":{"events":{"LAUNCH":{"fx":6,"fam":null,"does":"-"},"RAIL":{"fx":27,"fam":null,"does":"-"},"ROLLBACK":{"fx":29,"fam":null,"does":"-"},"TRAP":{"fx":30,"fam":0,"does":"-"},"HOME":{"fx":32,"fam":null,"does":"-"},"UP":{"fx":33,"fam":null,"does":"-"},"ROUND":{"fx":34,"fam":null,"does":"-"},"POINTS":{"fx":26,"fam":null,"does":"-"},"LEVER":{"fx":22,"fam":0,"does":"-"},"HUNT":{"fx":35,"fam":1,"does":"-"},"KEY":{"fx":16,"fam":0,"does":"-"},"CUP":{"fx":11,"fam":0,"does":"-"},"BOB":{"fx":14,"fam":null,"does":"-"},"STRIKE":{"fx":25,"fam":null,"does":"-"},"WHEEL":{"fx":9,"fam":0,"does":"-"},"VANE":{"fx":41,"fam":null,"does":"-"},"SPIN":{"fx":15,"fam":null,"does":"-"},"HOOT":{"fx":42,"fam":null,"does":"-"},"MOUSE":{"fx":43,"fam":0,"does":"-"},"LATCHED":{"fx":47,"fam":null,"does":"-"},"UNLATCHED":{"fx":48,"fam":null,"does":"-"},"MICE":{"fx":46,"fam":null,"does":"-"},"UNDER":{"fx":49,"fam":null,"does":"-"},"POPUP":{"fx":50,"fam":null,"does":"-"},"GRAB":{"fx":53,"fam":null,"does":"stop"},"PICK":{"fx":54,"fam":0,"does":"-"},"SONG":{"fx":57,"fam":null,"does":"song"},"SONGEND":{"fx":58,"fam":null,"does":"under"},"JOB":{"fx":null,"fam":null,"does":"sting=sjob"},"CUCKOO":{"fx":51,"fam":null,"does":"-"},"BIRD":{"fx":52,"fam":null,"does":"-"},"MIDNIGHT":{"fx":null,"fam":null,"does":"cut=midnight"},"STROKE":{"fx":59,"fam":1,"does":"-"},"RUNS":{"fx":null,"fam":null,"does":"cut=clock+,sting=sruns"},"MISSED":{"fx":null,"fam":null,"does":"cut=clock+,sting=smissed"},"SLIP":{"fx":40,"fam":null,"does":"-"},"CAUGHT":{"fx":72,"fam":1,"does":"-"},"SPRING":{"fx":74,"fam":null,"does":"-"},"TURNBACK":{"fx":null,"fam":null,"does":"sting=sback0+"},"FORWARD":{"fx":76,"fam":null,"does":"-"},"SAVED":{"fx":75,"fam":null,"does":"-"},"OUTLANE":{"fx":71,"fam":null,"does":"-"},"NUDGE":{"fx":77,"fam":null,"does":"-"},"TILTWARN":{"fx":78,"fam":null,"does":"-"},"TILT":{"fx":79,"fam":null,"does":"sting=stilt"},"LOST":{"fx":null,"fam":null,"does":"sting=slost"},"GAMEOVER":{"fx":null,"fam":null,"does":"cut=eattract,sting=sover"},"SERVE":{"fx":8,"fam":null,"does":"-"},"FLIP":{"fx":null,"fam":null,"does":"-"},"HEAD":{"fx":null,"fam":null,"does":"-"},"TARGET":{"fx":null,"fam":null,"does":"-"},"DRAIN":{"fx":null,"fam":null,"does":"-"},"KEY_LEFT":{"fx":0,"fam":null,"does":"-"},"KEY_LEFT_TOP":{"fx":2,"fam":null,"does":"-"},"KEY_RIGHT":{"fx":1,"fam":null,"does":"-"},"KEY_RIGHT_CLAW":{"fx":3,"fam":null,"does":"-"},"KEY_UP":{"fx":4,"fam":null,"does":"-"},"WINDING":{"fx":5,"fam":null,"does":"-"},"RAIL_JOINT":{"fx":28,"fam":null,"does":"-"},"FIRST_LAUNCH":{"fx":7,"fam":null,"does":"-"}},"sfx":["flipl","flipr","fliptop","flipclaw","flipup","wind","launch","stopped","serve","wheel0","wheel1","cup0","cup1","cup2","bob","spin","key0","key1","key2","key3","key4","key5","lever0","lever1","lever2","strike","points","rail","railjoint","rollback","trap0","trap1","home","up","round","hunt1","hunt2","hunt3","hunt4","hunt5","slip","vane","hoot","mouse0","mouse1","mouse2","mice","latched","unlatched","under","popup","cuckoo","bird","grab","pick0","pick1","pick2","throw","songend","stroke1","stroke2","stroke3","stroke4","stroke5","stroke6","stroke7","stroke8","stroke9","stroke10","stroke11","stroke12","outlane","caught1","caught2","spring","saved","forward","nudge","tiltwarn","tilt"],"prio":[1,1,1,1,1,2,4,4,4,3,3,3,3,3,3,3,3,3,3,3,3,3,5,5,5,5,3,4,1,4,5,5,5,5,5,5,5,5,5,5,4,3,5,5,5,5,3,6,4,5,5,6,6,6,6,6,6,5,3,6,6,6,6,6,6,6,6,6,6,6,6,5,6,6,6,6,6,2,6,7]},"show":{"chunk":"AQcFBAEKBg8QERITAQADAAcADwAfAB4AHAAYABAAAAAGBAAGBxQVFhkYFwEAAgAEAAgAEAAgAAMIAgQCAAECAQACAAQAAgADCAMEAwMEBQEAAgAEAAIAAwgGAwQJCgsBAAIABAADEAEDAQYHCAEAAgAEAAMIBwMFDg0MAQACAAQAhw==","lamps":[["levers",0],["levers",1],["levers",2],["dest",0],["dest",1],["dest",2],["wish",0],["wish",1],["wish",2],["songs",0],["songs",1],["songs",2],["back",0],["back",1],["back",2],["jobs",0],["jobs",1],["jobs",2],["jobs",3],["jobs",4],["keys",0],["keys",1],["keys",2],["keys",3],["keys",4],["keys",5]],"pages":["atitle","atplay","open1","open2","open3","high","athelp"],"legs":6,"wait":12,"speed":2,"hold":18,"page":105},"help":{"chunk":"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","rows":[9,20],"font":"AAAAAAAAAAAAMDAwMAAwAABsbAAAAAAAAGz8bPxsAAAwfPB4PPgwAADEyBAgTIwAAHDYcOzYdgAAMDAAAAAAABwwMDAwMBwAOAwMDAwMOAAAKBB8ECgAAAAAMDD8MDAAAAAAAAAwMGAAAAAAeAAAAAAAAAAAMDAAAAwYGDBgwAAAcNjY2NhwAAAwcDAwMHgAAHDYGDBg+AAA8BhwGNhwAAAYOFjY+BgAAPjA8BjYcAAAOGDw2NhwAAD4GDAwYGAAAHDYcNjYcAAAcNjYeDDgAAAAMDAAMDAAAAAwMAAwMGAAABhgwGAYAAAAAHgAeAAAAABgGAwYYAAAeMwYMAAwAAB4zNzcwHgAAHjMzPzMzAAA+Mz4zMz4AAB4zMDAzHgAAPjMzMzM+AAA/MD4wMD8AAD8wPjAwMAAAHjMwNzMeAAAzMz8zMzMAAD8MDAwMPwAABwMDAzMeAAAzNjw8NjMAADAwMDAwPwAAMbu1sbGxgAAzOzs3NzMAAB4zMzMzHgAAPjMzPjAwAAAeMzMzNx4HAD4zMz42MwAAHjMcBzMeAAA/DAwMDAwAADMzMzMzHgAAMzMzMx4MAAAxsbW1tZsAADMzHh4zMwAAMzMeDAwMAAA/AwYMGD8ADwwMDAwMDwAAMBgYDAYDAA8DAwMDAw8AAAweMwAAAAAAAAAAAAAAP8AYDAAAAAAAAAA+Ax8zHwAwMD4zMzM+AAAAHjMwMx4AAwMfMzMzHwAAAB4zPzAeAA4YPhgYGBgAAAAfMzMfAx4wMD4zMzMzAAwADAwMDAwABgAGBgYGBhwwMDM2PDYzAAwMDAwMDAwAAAA/tbW1tYAAAD4zMzMzAAAAHjMzMx4AAAA+MzMzPjAAAB8zMzMfAwAANzgwMDAAAAAfMB4DPgAAGD4YGBgOAAAAMzMzMx8AAAAzMzMeDAAAADGxtbWbAAAAMx4MHjMAAAAzMzMfAxwAAD8GDBg/AAcMDBgMDAcADAwMDAwMDAA4DAwGDAw4AAAAABmzAAAAA=="}});
