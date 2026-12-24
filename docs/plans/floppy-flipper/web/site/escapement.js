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
      // THE MUSIC BOX HAS THE BALL (esc/ROUND7.md, 7 and 7.1): once to where the box, its lamps and the top 12 rows of the lower display are seen, and there it stands, under the
      // lid's clip too, which is drawn for those rows. The ball is thrown out at the top of that view and falls into it: the view waits for it, and does not go up to meet it
      if (S.state === ST_BOX) return C.to(T.displays[1][1] + 24 - VIEW);
      if (S.state === ST_PLAY && S.song_t > S.K.SONG_T - 8 && l - C.at < 50) return;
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
Flip.data("escapement", {"table":{"abi":1,"ball_r":2048,"bird":{"r":4352,"x":13312,"y":33792},"blobs":{"map0":[0,51200],"patch:latch":[64000,169],"patch:mouse":[64169,68],"regions":[51200,12800]},"bob":{"path":[[119,19456,239,-1],[358,19453,239,-4],[596,19447,238,-7],[834,19438,238,-10],[1072,19426,237,-13],[1308,19412,236,-16],[1544,19395,235,-19],[1778,19375,234,-21],[2011,19352,232,-24],[2243,19326,231,-27],[2473,19298,229,-29],[2701,19268,227,-32],[2927,19235,225,-34],[3151,19199,223,-37],[3372,19162,220,-39],[3591,19122,218,-41],[3808,19080,215,-43],[4022,19036,212,-45],[4233,18990,209,-47],[4441,18942,206,-48],[4645,18893,203,-50],[4847,18843,200,-51],[5045,18791,196,-53],[5239,18737,193,-54],[5430,18683,189,-55],[5618,18627,185,-56],[5801,18571,181,-57],[5980,18514,177,-57],[6156,18457,173,-58],[6327,18399,169,-58],[6494,18340,165,-58],[6657,18282,161,-58],[6815,18223,156,-58],[6969,18165,152,-58],[7118,18107,147,-58],[7263,18049,143,-57],[7404,17992,138,-57],[7539,17936,133,-56],[7670,17880,129,-55],[7796,17826,124,-54],[7918,17772,119,-53],[8034,17720,114,-52],[8146,17669,109,-50],[8252,17619,104,-49],[8354,17571,99,-47],[8451,17525,94,-45],[8543,17480,89,-44],[8630,17437,84,-42],[8712,17397,79,-40],[8788,17358,74,-38],[8860,17322,69,-35],[8927,17287,64,-33],[8988,17255,59,-31],[9045,17226,54,-28],[9096,17199,49,-26],[9142,17174,44,-23],[9183,17152,39,-21],[9219,17133,33,-18],[9250,17116,28,-15],[9276,17103,23,-13],[9296,17091,18,-10],[9312,17083,13,-7],[9322,17077,8,-4],[9327,17075,3,-1],[9327,17075,-3,1],[9322,17077,-8,4],[9312,17083,-13,7],[9296,17091,-18,10],[9276,17103,-23,13],[9250,17116,-28,15],[9219,17133,-33,18],[9183,17152,-39,21],[9142,17174,-44,23],[9096,17199,-49,26],[9045,17226,-54,28],[8988,17255,-59,31],[8927,17287,-64,33],[8860,17322,-69,35],[8788,17358,-74,38],[8712,17397,-79,40],[8630,17437,-84,42],[8543,17480,-89,44],[8451,17525,-94,45],[8354,17571,-99,47],[8252,17619,-104,49],[8146,17669,-109,50],[8034,17720,-114,52],[7918,17772,-119,53],[7796,17826,-124,54],[7670,17880,-129,55],[7539,17936,-133,56],[7404,17992,-138,57],[7263,18049,-143,57],[7118,18107,-147,58],[6969,18165,-152,58],[6815,18223,-156,58],[6657,18282,-161,58],[6494,18340,-165,58],[6327,18399,-169,58],[6156,18457,-173,58],[5980,18514,-177,57],[5801,18571,-181,57],[5618,18627,-185,56],[5430,18683,-189,55],[5239,18737,-193,54],[5045,18791,-196,53],[4847,18843,-200,51],[4645,18893,-203,50],[4441,18942,-206,48],[4233,18990,-209,47],[4022,19036,-212,45],[3808,19080,-215,43],[3591,19122,-218,41],[3372,19162,-220,39],[3151,19199,-223,37],[2927,19235,-225,34],[2701,19268,-227,32],[2473,19298,-229,29],[2243,19326,-231,27],[2011,19352,-232,24],[1778,19375,-234,21],[1544,19395,-235,19],[1308,19412,-236,16],[1072,19426,-237,13],[834,19438,-238,10],[596,19447,-238,7],[358,19453,-239,4],[119,19456,-239,1]],"r":4864,"x":57856,"y":46694},"catch":[5632,186163],"cell":[2,2],"cols":160,"cups":[[11776,47923],[20992,31949],[31232,54682]],"displays":[[8,8,136,56],[104,440,232,488]],"drawer":[35840,82944],"flippers":[{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":10968,"name":"left","px":28160,"py":182477,"rb":3738,"rest":86,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":10968,"name":"right","px":53760,"py":182477,"rb":3738,"rest":426,"rt":2918,"swing":162,"taper":4895,"tcos":16338,"tsin":1224},{"art_rb":6.6,"art_rt":3.4,"dir":-1,"key":"L","len":11359,"name":"top","px":5632,"py":63283,"rb":3738,"rest":73,"rt":2918,"swing":162,"taper":4727,"tcos":16341,"tsin":1182},{"art_rb":6.6,"art_rt":3.4,"dir":1,"key":"R","len":11772,"name":"claw","px":76288,"py":114278,"rb":3738,"rest":421,"rt":2918,"swing":162,"taper":4561,"tcos":16344,"tsin":1140}],"launch":[[77824,184320],[78848,132096],[78848,76800],[77824,46080],[77824,29491],[75264,17203],[69120,9216],[60928,6144],[59392,9216]],"mice":[175,197,219],"name":"ESCAPEMENT","normals":[[16384,0],[16305,1606],[16069,3196],[15679,4756],[15137,6270],[14449,7723],[13623,9102],[12665,10394],[11585,11585],[10394,12665],[9102,13623],[7723,14449],[6270,15137],[4756,15679],[3196,16069],[1606,16305],[0,16384],[-1606,16305],[-3196,16069],[-4756,15679],[-6270,15137],[-7723,14449],[-9102,13623],[-10394,12665],[-11585,11585],[-12665,10394],[-13623,9102],[-14449,7723],[-15137,6270],[-15679,4756],[-16069,3196],[-16305,1606],[-16384,0],[-16305,-1606],[-16069,-3196],[-15679,-4756],[-15137,-6270],[-14449,-7723],[-13623,-9102],[-12665,-10394],[-11585,-11585],[-10394,-12665],[-9102,-13623],[-7723,-14449],[-6270,-15137],[-4756,-15679],[-3196,-16069],[-1606,-16305],[0,-16384],[1606,-16305],[3196,-16069],[4756,-15679],[6270,-15137],[7723,-14449],[9102,-13623],[10394,-12665],[11585,-11585],[12665,-10394],[13623,-9102],[14449,-7723],[15137,-6270],[15679,-4756],[16069,-3196],[16305,-1606]],"patches":[{"blob":"patch:latch","ch":13,"cw":13,"cx0":9,"cy0":237,"kind":"gate","name":"latch"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":79,"kind":"drop","name":"mouse 0"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":90,"kind":"drop","name":"mouse 1"},{"blob":"patch:mouse","ch":17,"cw":4,"cx0":81,"cy0":101,"kind":"drop","name":"mouse 2"}],"piece_first":{"left":6,"right":17,"siding":0,"up":3},"piece_last":{"left":16,"right":29,"siding":2,"up":5},"reg_cell":4,"reg_cols":80,"reg_rows":160,"regions":{"BIRD":28,"BOARD":16,"BODY":26,"BOX":14,"BUMPER1":2,"BUMPER2":3,"BUMPER3":4,"CLOCK":15,"DRAIN":25,"KEY0":5,"KEY1":6,"KEY2":7,"KEY3":8,"KEY4":9,"KEY5":10,"LAST_EDGE":25,"LAST_WALL":16,"LEVER0":11,"LEVER1":12,"LEVER2":13,"NONE":0,"OUTLANE":19,"RAMP":20,"ROUND":22,"RUN":23,"SIDING":21,"SLING_L":1,"SLING_R":255,"SPIN":17,"STANDUP1":5,"STANDUP4":16,"SWEEP":29,"VANE":18,"WELL":24,"WHEEL0":26,"WHEEL1":27},"rows":320,"segs":[{"bck":4,"fwd":0,"len":6476,"piece":"siding","ux":-5181,"uy":-15543,"x":52736,"y":97075},{"bck":0,"fwd":0,"len":6656,"piece":"siding","ux":-6302,"uy":-15124,"x":50688,"y":90931},{"bck":0,"fwd":1,"len":5285,"piece":"siding","ux":-9523,"uy":-13332,"x":48128,"y":84787},{"bck":4,"fwd":0,"len":14134,"piece":"up","ux":-297,"uy":-16381,"x":48896,"y":115507},{"bck":0,"fwd":0,"len":11718,"piece":"up","ux":-1432,"uy":-16321,"x":48640,"y":101376},{"bck":0,"fwd":1,"len":9565,"piece":"up","ux":-4385,"uy":-15786,"x":47616,"y":89702},{"bck":5,"fwd":0,"len":8434,"piece":"left","ux":-7957,"uy":-14322,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":9252,"piece":"left","ux":-14506,"uy":-7616,"x":40960,"y":73114},{"bck":0,"fwd":0,"len":8215,"piece":"left","ux":-16338,"uy":-1225,"x":32768,"y":68813},{"bck":0,"fwd":8,"len":3078,"piece":"left","ux":-16125,"uy":2902,"x":24576,"y":68198},{"bck":8,"fwd":0,"len":7327,"piece":"left","ux":-16125,"uy":2902,"x":21547,"y":68744},{"bck":0,"fwd":0,"len":8060,"piece":"left","ux":-14570,"uy":7493,"x":14336,"y":70042},{"bck":0,"fwd":0,"len":7062,"piece":"left","ux":-4751,"uy":15680,"x":7168,"y":73728},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":80486},{"bck":0,"fwd":0,"len":24883,"piece":"left","ux":0,"uy":16384,"x":5120,"y":105370},{"bck":0,"fwd":0,"len":11197,"piece":"left","ux":10489,"uy":12587,"x":5120,"y":130253},{"bck":0,"fwd":2,"len":11866,"piece":"left","ux":7776,"uy":14421,"x":12288,"y":138854},{"bck":5,"fwd":0,"len":7805,"piece":"right","ux":5374,"uy":-15478,"x":45056,"y":80486},{"bck":0,"fwd":0,"len":7609,"piece":"right","ux":14333,"uy":-7938,"x":47616,"y":73114},{"bck":0,"fwd":0,"len":12932,"piece":"right","ux":16217,"uy":-2335,"x":54272,"y":69427},{"bck":0,"fwd":9,"len":4145,"piece":"right","ux":14049,"uy":-8429,"x":67072,"y":67584},{"bck":9,"fwd":0,"len":4215,"piece":"right","ux":14049,"uy":-8429,"x":70626,"y":65452},{"bck":0,"fwd":0,"len":7533,"piece":"right","ux":7238,"uy":-14699,"x":74240,"y":63283},{"bck":0,"fwd":0,"len":10448,"piece":"right","ux":401,"uy":-16379,"x":77568,"y":56525},{"bck":0,"fwd":0,"len":16589,"piece":"right","ux":0,"uy":-16384,"x":77824,"y":46080},{"bck":0,"fwd":0,"len":12552,"piece":"right","ux":-3342,"uy":-16040,"x":77824,"y":29491},{"bck":0,"fwd":0,"len":10077,"piece":"right","ux":-9990,"uy":-12986,"x":75264,"y":17203},{"bck":0,"fwd":0,"len":8749,"piece":"right","ux":-15341,"uy":-5753,"x":69120,"y":9216},{"bck":0,"fwd":0,"len":8709,"piece":"right","ux":-16374,"uy":578,"x":60928,"y":6144},{"bck":0,"fwd":3,"len":9399,"piece":"right","ux":-14280,"uy":8032,"x":52224,"y":6451}],"under":[[6144,73114],[7680,80486],[17920,72499],[16896,61440],[5632,54682],[5120,54682]],"up_out":[45312,12595],"wait":[77824,184320],"wheels":[{"r":6400,"spin":190,"x":23552,"y":160973},{"r":5888,"spin":-190,"x":62976,"y":153600}],"world":[320,640]},"tablebin":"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","K":{"RATE":140,"G":4,"DRAG_SH":11,"VMAX":1568,"SUB_V":1930,"E_WALL":115,"E_RUBBER":115,"E_KICK":128,"E_FLIP":90,"SKIN":24,"FLIP_REST":128,"FRIC_N":1,"KICK_MIN":33,"BUMP_V":512,"SLING_MIN":37,"SLING_V":256,"REST_V":33,"CREEP_V":52,"PUSH_SH":7,"PUSH_MAX":20,"SWING":[162,162,162,162],"W_UP":18,"ACC_UP":18,"W_DN":7,"ACC_DN":2,"CAP0":0,"CAP_U1":2048,"CAP_K1":58,"CAP_K2":141,"WCAP_K":17,"WCAP_MIN":4,"W_SOFT":1,"ACC_UP2":18,"K_W":402,"FBOX":17408,"FBOX_FIT":1,"FBOX_PAD":5632,"CAP_SCALE":0,"NUDGE":147,"NUDGE_COOL":40,"TILT_ADD":420,"TILT_MAX":1000,"SERVE_T":98,"STEPS":4,"TENTH":14,"BIRD_E":166,"BIRD_V":400,"E_WHEEL":115,"WHEEL_MIN":73,"WHEEL_KICK":110,"WHEEL_GRIP":90,"E_BOB":128,"BOB_MIN":37,"RAIL_G":5898,"RAMP_MIN":219,"SIDING_MIN":110,"VANE_MIN":146,"ROUND_MIN":73,"TRAP_VY":55,"PULL_MAX":126,"PULL_K":201,"LAUNCH_V":48,"LAUNCH_VY":329,"DRAWER_V":421,"POPUP_V":37,"SPRING_V":951,"CATCH_SAVE":77,"CATCH_BACK":126,"HOLD_BOX":336,"HOLD_WAKE":168,"HOLD_MIDNIGHT":420,"HOLD_RUNS":490,"HOLD_MISSED":187,"HOLD_TILT":234,"REWIND":161,"JUMP":6272,"STILL_T":15,"STILL_V":32,"SHAKE_VX":110,"SHAKE_VY":366,"SONG_T":300,"BIRD_T":200,"SAVE_MORE":50,"MICE_T":200,"HUNT_T":90,"STROKE_T":4,"HOOT_T":6,"BOARD_T":3,"LAUNCH_LEGS":[[51,20,-1024],[55,0,-1005],[30,-34,-1024],[17,0,-976],[12,-213,-1024],[10,-614,-799],[9,-910,-341],[3,-512,1024]],"UNDER_LEGS":[[27,57,273],[47,218,-170],[41,-25,-270],[47,-240,-144],[2,-256,0]],"WHEEL_V":[347,-347],"SEG_G":[-22,-21,-19,-23,-23,-22,-20,-11,-2,4,4,11,22,23,23,18,20,-22,-11,-3,-12,-12,-21,-23,-23,-23,-18,-8,2,11],"NIGHTS":[[4,3,1,3,2,100,150,0,1,3,450,234],[5,3,1,3,3,80,130,0,1,3,400,253],[6,3,2,4,4,60,110,180,2,3,350,275],[6,3,2,4,4,40,90,120,2,3,300,302],[6,3,2,5,4,40,70,120,2,2,250,334],[6,3,2,5,4,40,60,120,2,2,250,360]]},"TAB":{"SIN":[0,101,201,302,402,503,603,704,804,904,1005,1105,1205,1306,1406,1506,1606,1706,1806,1906,2006,2105,2205,2305,2404,2503,2603,2702,2801,2900,2999,3098,3196,3295,3393,3492,3590,3688,3786,3883,3981,4078,4176,4273,4370,4467,4563,4660,4756,4852,4948,5044,5139,5235,5330,5425,5520,5614,5708,5803,5897,5990,6084,6177,6270,6363,6455,6547,6639,6731,6823,6914,7005,7096,7186,7276,7366,7456,7545,7635,7723,7812,7900,7988,8076,8163,8250,8337,8423,8509,8595,8680,8765,8850,8935,9019,9102,9186,9269,9352,9434,9516,9598,9679,9760,9841,9921,10001,10080,10159,10238,10316,10394,10471,10549,10625,10702,10778,10853,10928,11003,11077,11151,11224,11297,11370,11442,11514,11585,11656,11727,11797,11866,11935,12004,12072,12140,12207,12274,12340,12406,12472,12537,12601,12665,12729,12792,12854,12916,12978,13039,13100,13160,13219,13279,13337,13395,13453,13510,13567,13623,13678,13733,13788,13842,13896,13949,14001,14053,14104,14155,14206,14256,14305,14354,14402,14449,14497,14543,14589,14635,14680,14724,14768,14811,14854,14896,14937,14978,15019,15059,15098,15137,15175,15213,15250,15286,15322,15357,15392,15426,15460,15493,15525,15557,15588,15619,15649,15679,15707,15736,15763,15791,15817,15843,15868,15893,15917,15941,15964,15986,16008,16029,16049,16069,16088,16107,16125,16143,16160,16176,16192,16207,16221,16235,16248,16261,16273,16284,16295,16305,16315,16324,16332,16340,16347,16353,16359,16364,16369,16373,16376,16379,16381,16383,16384,16384,16384,16383,16381,16379,16376,16373,16369,16364,16359,16353,16347,16340,16332,16324,16315,16305,16295,16284,16273,16261,16248,16235,16221,16207,16192,16176,16160,16143,16125,16107,16088,16069,16049,16029,16008,15986,15964,15941,15917,15893,15868,15843,15817,15791,15763,15736,15707,15679,15649,15619,15588,15557,15525,15493,15460,15426,15392,15357,15322,15286,15250,15213,15175,15137,15098,15059,15019,14978,14937,14896,14854,14811,14768,14724,14680,14635,14589,14543,14497,14449,14402,14354,14305,14256,14206,14155,14104,14053,14001,13949,13896,13842,13788,13733,13678,13623,13567,13510,13453,13395,13337,13279,13219,13160,13100,13039,12978,12916,12854,12792,12729,12665,12601,12537,12472,12406,12340,12274,12207,12140,12072,12004,11935,11866,11797,11727,11656,11585,11514,11442,11370,11297,11224,11151,11077,11003,10928,10853,10778,10702,10625,10549,10471,10394,10316,10238,10159,10080,10001,9921,9841,9760,9679,9598,9516,9434,9352,9269,9186,9102,9019,8935,8850,8765,8680,8595,8509,8423,8337,8250,8163,8076,7988,7900,7812,7723,7635,7545,7456,7366,7276,7186,7096,7005,6914,6823,6731,6639,6547,6455,6363,6270,6177,6084,5990,5897,5803,5708,5614,5520,5425,5330,5235,5139,5044,4948,4852,4756,4660,4563,4467,4370,4273,4176,4078,3981,3883,3786,3688,3590,3492,3393,3295,3196,3098,2999,2900,2801,2702,2603,2503,2404,2305,2205,2105,2006,1906,1806,1706,1606,1506,1406,1306,1205,1105,1005,904,804,704,603,503,402,302,201,101,0,-101,-201,-302,-402,-503,-603,-704,-804,-904,-1005,-1105,-1205,-1306,-1406,-1506,-1606,-1706,-1806,-1906,-2006,-2105,-2205,-2305,-2404,-2503,-2603,-2702,-2801,-2900,-2999,-3098,-3196,-3295,-3393,-3492,-3590,-3688,-3786,-3883,-3981,-4078,-4176,-4273,-4370,-4467,-4563,-4660,-4756,-4852,-4948,-5044,-5139,-5235,-5330,-5425,-5520,-5614,-5708,-5803,-5897,-5990,-6084,-6177,-6270,-6363,-6455,-6547,-6639,-6731,-6823,-6914,-7005,-7096,-7186,-7276,-7366,-7456,-7545,-7635,-7723,-7812,-7900,-7988,-8076,-8163,-8250,-8337,-8423,-8509,-8595,-8680,-8765,-8850,-8935,-9019,-9102,-9186,-9269,-9352,-9434,-9516,-9598,-9679,-9760,-9841,-9921,-10001,-10080,-10159,-10238,-10316,-10394,-10471,-10549,-10625,-10702,-10778,-10853,-10928,-11003,-11077,-11151,-11224,-11297,-11370,-11442,-11514,-11585,-11656,-11727,-11797,-11866,-11935,-12004,-12072,-12140,-12207,-12274,-12340,-12406,-12472,-12537,-12601,-12665,-12729,-12792,-12854,-12916,-12978,-13039,-13100,-13160,-13219,-13279,-13337,-13395,-13453,-13510,-13567,-13623,-13678,-13733,-13788,-13842,-13896,-13949,-14001,-14053,-14104,-14155,-14206,-14256,-14305,-14354,-14402,-14449,-14497,-14543,-14589,-14635,-14680,-14724,-14768,-14811,-14854,-14896,-14937,-14978,-15019,-15059,-15098,-15137,-15175,-15213,-15250,-15286,-15322,-15357,-15392,-15426,-15460,-15493,-15525,-15557,-15588,-15619,-15649,-15679,-15707,-15736,-15763,-15791,-15817,-15843,-15868,-15893,-15917,-15941,-15964,-15986,-16008,-16029,-16049,-16069,-16088,-16107,-16125,-16143,-16160,-16176,-16192,-16207,-16221,-16235,-16248,-16261,-16273,-16284,-16295,-16305,-16315,-16324,-16332,-16340,-16347,-16353,-16359,-16364,-16369,-16373,-16376,-16379,-16381,-16383,-16384,-16384,-16384,-16383,-16381,-16379,-16376,-16373,-16369,-16364,-16359,-16353,-16347,-16340,-16332,-16324,-16315,-16305,-16295,-16284,-16273,-16261,-16248,-16235,-16221,-16207,-16192,-16176,-16160,-16143,-16125,-16107,-16088,-16069,-16049,-16029,-16008,-15986,-15964,-15941,-15917,-15893,-15868,-15843,-15817,-15791,-15763,-15736,-15707,-15679,-15649,-15619,-15588,-15557,-15525,-15493,-15460,-15426,-15392,-15357,-15322,-15286,-15250,-15213,-15175,-15137,-15098,-15059,-15019,-14978,-14937,-14896,-14854,-14811,-14768,-14724,-14680,-14635,-14589,-14543,-14497,-14449,-14402,-14354,-14305,-14256,-14206,-14155,-14104,-14053,-14001,-13949,-13896,-13842,-13788,-13733,-13678,-13623,-13567,-13510,-13453,-13395,-13337,-13279,-13219,-13160,-13100,-13039,-12978,-12916,-12854,-12792,-12729,-12665,-12601,-12537,-12472,-12406,-12340,-12274,-12207,-12140,-12072,-12004,-11935,-11866,-11797,-11727,-11656,-11585,-11514,-11442,-11370,-11297,-11224,-11151,-11077,-11003,-10928,-10853,-10778,-10702,-10625,-10549,-10471,-10394,-10316,-10238,-10159,-10080,-10001,-9921,-9841,-9760,-9679,-9598,-9516,-9434,-9352,-9269,-9186,-9102,-9019,-8935,-8850,-8765,-8680,-8595,-8509,-8423,-8337,-8250,-8163,-8076,-7988,-7900,-7812,-7723,-7635,-7545,-7456,-7366,-7276,-7186,-7096,-7005,-6914,-6823,-6731,-6639,-6547,-6455,-6363,-6270,-6177,-6084,-5990,-5897,-5803,-5708,-5614,-5520,-5425,-5330,-5235,-5139,-5044,-4948,-4852,-4756,-4660,-4563,-4467,-4370,-4273,-4176,-4078,-3981,-3883,-3786,-3688,-3590,-3492,-3393,-3295,-3196,-3098,-2999,-2900,-2801,-2702,-2603,-2503,-2404,-2305,-2205,-2105,-2006,-1906,-1806,-1706,-1606,-1506,-1406,-1306,-1205,-1105,-1005,-904,-804,-704,-603,-503,-402,-302,-201,-101],"ATAN":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16,8,5,3,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,16,11,8,6,5,4,3,3,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,16,13,10,8,7,6,5,4,4,3,3,3,2,2,2,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,16,14,11,9,8,7,6,5,5,4,4,4,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,1,1,1,1,1,16,14,12,10,9,8,7,6,6,5,5,4,4,4,3,3,3,3,3,3,2,2,2,2,2,2,2,2,2,2,2,2,16,14,13,11,10,9,8,7,7,6,6,5,5,4,4,4,4,3,3,3,3,3,3,3,2,2,2,2,2,2,2,2,16,15,13,12,11,10,9,8,7,7,6,6,5,5,5,4,4,4,4,4,3,3,3,3,3,3,3,3,2,2,2,2,16,15,14,12,11,10,9,9,8,7,7,6,6,6,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,3,3,3,16,15,14,13,12,11,10,9,9,8,7,7,7,6,6,6,5,5,5,5,4,4,4,4,4,4,3,3,3,3,3,3,16,15,14,13,12,11,10,10,9,9,8,8,7,7,6,6,6,5,5,5,5,5,4,4,4,4,4,4,3,3,3,3,16,15,14,13,12,12,11,10,10,9,8,8,8,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,4,3,16,15,14,14,13,12,11,11,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,4,4,4,4,4,4,16,15,14,14,13,12,12,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,5,5,5,5,5,5,4,4,4,4,16,15,15,14,13,13,12,11,11,10,10,9,9,8,8,8,7,7,7,6,6,6,6,6,5,5,5,5,5,5,4,4,16,15,15,14,13,13,12,12,11,10,10,10,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,5,16,15,15,14,14,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,5,5,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,9,9,9,8,8,8,7,7,7,7,6,6,6,6,6,6,5,5,5,16,15,15,14,14,13,13,12,12,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,5,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,8,8,8,7,7,7,7,7,6,6,6,6,6,6,16,15,15,14,14,14,13,13,12,12,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,6,6,6,6,6,16,16,15,15,14,14,13,13,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,7,7,7,7,7,6,6,6,16,16,15,15,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,6,6,16,16,15,15,14,14,13,13,13,12,12,11,11,11,10,10,10,10,9,9,9,8,8,8,8,8,7,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,7,16,16,15,15,14,14,14,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,7,16,16,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,7,16,16,15,15,15,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,8,8,8,8,8,7,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,7,16,16,15,15,15,14,14,14,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,8,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,12,12,12,12,11,11,11,10,10,10,10,10,9,9,9,9,9,8,8,8,8,16,16,15,15,15,14,14,14,13,13,13,13,12,12,12,11,11,11,11,10,10,10,10,9,9,9,9,9,9,8,8,8]},"plate":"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","cover":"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","pal":"AAAACAgUDBAgFBwtICg9MT1VSVlxbX2WJC09VWF9gpaussLb3+v3////GAwINSAMXT0Uil0gtoYx265R99uK//fKJAwMTRwUfTUcrlUx34JR+7qOCCAkFEVBNXFpebKeFAwMKBgURSgcZUEojl05YSQEulkI+6Yk/+OGRQgUqhgk911NDBhBGDl9PW2+lsLvGBhNKChpRTGCbT2KnlGKzml1745h/75t/+umHBQxOShRYUFplmllzpp5886e/+/ODBAcGBwoKC01OTlFRUlRVVlhZWlxdXl9hoqOlpqeqqquurq+ysrO29vf7+/v////EAgAHBAEKBgENSAIQSgIUTUMYT0QcUkQglUUkmEYomkYtnUcxoIg244g65ok/6oocVEgBAQEBAQEBAQEPSQMaUkcjmktBAQEBAQE/8JVSSgUSSgU/8JVSSgUSSgUAAAAFBwtFBwtFBwtFBwtAAAAFBwtFBwtFBwtFBwt/11JcU0cGDF1/64oNRwMNRwM/85ZOQwQDDEtTSQQ68qeOSQMcVE9KCQg5751pnktRT0xJBQQuoo148J5slk1slk1fTUcslk1fTUcfTUcfTUcfTUcslk1slk1slk1fTUc//fKKBgMfVUcjmEgmm0k/11JBAgMztvrztvrBAgMBAgMhpqyhpqyhpqyhpqyHElFKF1Vlv/XBAQIBAQIBAQIBAQIBAQIBAQI16pNBAQIBAQIBAQIBAQIBAQIBAQIBAQI99+WBAQIBAQIqnktBAQIBAQIBAQI+++yzp5FVTkUmm0kFCBJQRQUEDUtRSQYQS0UFCBJQRQUEDUtRSQYQS0U/31dOSQQECBNec7/ec7/ec7/CCAYhpqyBAQIhpqyBAQIFBQYLRgMroItFBQYICAoDBQgpnUtFBQYDBQgQU1pFBQYDBQgICAoICAoICAoFBQYLRwUBAQENS0cFBAMCAgEDAgEAAAAEAwMBAQEPTUkJBgMQTUcSTUUSSgYBAQIfVkgvpZFYUUYqpZdBAQIIBwYyqZVxqJV","low":"DAgIHBAMLRwQRS0YWT0cDAwUGBwtLTlNIAwMSRwUFDEtFBQYKCgtQUFBXVlZhoJ5","colours":{"runs":[{"name":"train","start":96,"n":9,"ms":112,"k":20,"at":0,"zone":null,"kind":"cycle"},{"name":"works","start":192,"n":8,"ms":85,"k":16,"at":540,"zone":"top","kind":"cycle"},{"name":"cups","start":200,"n":3,"ms":150,"k":6,"at":924,"zone":"top","kind":"lamp","on":978,"off":987},{"name":"hand","start":203,"n":19,"ms":500,"k":12,"at":996,"zone":"top","kind":"state"},{"name":"chain","start":192,"n":4,"ms":95,"k":4,"at":1680,"zone":"low","kind":"cycle"},{"name":"keys","start":105,"n":6,"ms":330,"k":3,"at":1728,"zone":null,"kind":"lamp","on":1782,"off":1800},{"name":"mouse0","start":222,"n":5,"ms":600,"k":5,"at":1818,"zone":"top","kind":"state"},{"name":"mouse1","start":111,"n":5,"ms":600,"k":5,"at":1893,"zone":null,"kind":"state"},{"name":"mouse2","start":116,"n":5,"ms":600,"k":5,"at":1968,"zone":null,"kind":"state"},{"name":"levers","start":121,"n":3,"ms":700,"k":3,"at":2043,"zone":null,"kind":"lamp","on":2070,"off":2079},{"name":"wish","start":124,"n":3,"ms":260,"k":6,"at":2088,"zone":null,"kind":"lamp","on":2142,"off":2151},{"name":"songs","start":127,"n":3,"ms":420,"k":6,"at":2160,"zone":null,"kind":"lamp","on":2214,"off":2223},{"name":"jobs","start":196,"n":10,"ms":420,"k":6,"at":2232,"zone":"low","kind":"lamp","on":2412,"off":2442},{"name":"dest","start":206,"n":3,"ms":700,"k":3,"at":2472,"zone":"low","kind":"lamp","on":2499,"off":2508},{"name":"back","start":209,"n":3,"ms":300,"k":6,"at":2517,"zone":"low","kind":"lamp","on":2571,"off":2580},{"name":"vane","start":227,"n":5,"ms":70,"k":5,"at":2589,"zone":"top","kind":"cycle"},{"name":"points","start":130,"n":4,"ms":900,"k":2,"at":2664,"zone":null,"kind":"state"},{"name":"trapbox","start":134,"n":3,"ms":1300,"k":2,"at":2688,"zone":null,"kind":"state"},{"name":"trapclaw","start":137,"n":4,"ms":1300,"k":2,"at":2706,"zone":null,"kind":"state"},{"name":"owl","start":141,"n":12,"ms":700,"k":6,"at":2730,"zone":null,"kind":"state"},{"name":"barrel","start":153,"n":5,"ms":150,"k":5,"at":2946,"zone":null,"kind":"cycle"},{"name":"cuckoo","start":232,"n":12,"ms":220,"k":4,"at":3021,"zone":"top","kind":"state"},{"name":"arms","start":158,"n":6,"ms":900,"k":3,"at":3165,"zone":null,"kind":"state"},{"name":"rods","start":164,"n":4,"ms":110,"k":7,"at":3219,"zone":null,"kind":"state"},{"name":"latch","start":212,"n":5,"ms":1500,"k":2,"at":3303,"zone":"low","kind":"state"},{"name":"well","start":217,"n":16,"ms":420,"k":7,"at":3333,"zone":"low","kind":"state"},{"name":"climb","start":168,"n":3,"ms":130,"k":4,"at":3669,"zone":null,"kind":"cycle"},{"name":"rings","start":244,"n":5,"ms":125,"k":16,"at":3705,"zone":"top","kind":"cycle"},{"name":"pendulum","start":171,"n":21,"ms":83,"k":24,"at":3945,"zone":null,"kind":"cycle"},{"name":"clockrim","start":249,"n":7,"ms":70,"k":8,"at":5457,"zone":"top","kind":"cycle"},{"name":"floor","start":233,"n":14,"ms":110,"k":16,"at":5625,"zone":"low","kind":"cycle"},{"name":"fling","start":247,"n":9,"ms":45,"k":24,"at":6297,"zone":"low","kind":"cycle"}],"looks":{"work":{"art":null,"low":null,"runs":{}},"king":{"art":"BAAECAQIDAQMFAgQIAwULRQcQSAkXS0xIBAUSSAodUVFroJx47aW/9KqGAgEPRgEbS0InkUQ0mEU73ko76JZ98KKJAgIWRQIkiQMxj0U710o54pRFAgQJBQYQSQkgllNEAQIJAwMSRgMaSgUlj0ccRgA10EE/3kQ86ZVTQQIwhAQ+0EkFAgUJBQgSSQ1onltEAQMLQQUVQwYhhgYsi0U10kU83Ug/6o9/9+CFAQIMQwQWRwYlj0kzmkx96ZN/9eO","low":"DAQIHAgIMRAISRwMYSgMDAQIGAgQKBQYIAgIURQIHBAUEAgMIBAUMRgYRSAkaTUx","runs":{"train":{"ms":80,"k":20,"at":6945},"works":{"ms":60,"k":16,"at":7485},"hand":{"ms":500,"k":12,"at":7869},"chain":{"ms":67,"k":4,"at":8553},"mouse0":{"ms":600,"k":5,"at":8601},"mouse1":{"ms":600,"k":5,"at":8676},"mouse2":{"ms":600,"k":5,"at":8751},"vane":{"ms":50,"k":5,"at":8826},"points":{"ms":900,"k":2,"at":8901},"trapbox":{"ms":1300,"k":2,"at":8925},"trapclaw":{"ms":1300,"k":2,"at":8943},"owl":{"ms":700,"k":6,"at":8967},"barrel":{"ms":107,"k":5,"at":9183},"cuckoo":{"ms":220,"k":4,"at":9258},"arms":{"ms":900,"k":3,"at":9402},"rods":{"ms":110,"k":7,"at":9456},"latch":{"ms":1500,"k":2,"at":9540},"well":{"ms":420,"k":7,"at":9570},"rings":{"ms":89,"k":16,"at":9906},"pendulum":{"ms":83,"k":24,"at":10146},"clockrim":{"ms":50,"k":8,"at":11658},"floor":{"ms":78,"k":16,"at":11826},"fling":{"ms":32,"k":24,"at":12498}}},"green":{"art":"AAQMBAwgCBQtDCA9FC1NHEFlLV2CQYKqFDFNNWWSTZrCacLzhuv/mv//DBAUHCQkMUU5SWVRaY5tlrKKstuuqvffEBQYJCgoPUVBVWldgpJ9qsKqBCQxDElRIHV5SbKyDBAYFBwgJDExNUlBTWVZLTEtWWlRoq6CuuOyIBggST1BfX11CBxRED2SJHHSWcL/BBQtCCQ9ED1RHFVlNXV1WZaOirqmutu+7/vjCBQcECg1JElRVYJ5hrKivt/C6/vj","low":"CAwUEBQYGCAgJDUxMUU5CBAgECA9HD1dEBQYJCgoDDU9DBgkGC09KEVROV1pUYaK","runs":{"train":{"ms":149,"k":20,"at":13146},"works":{"ms":113,"k":16,"at":13686},"hand":{"ms":500,"k":12,"at":14070},"chain":{"ms":126,"k":4,"at":14754},"mouse0":{"ms":600,"k":5,"at":14802},"mouse1":{"ms":600,"k":5,"at":14877},"mouse2":{"ms":600,"k":5,"at":14952},"vane":{"ms":93,"k":5,"at":15027},"points":{"ms":900,"k":2,"at":15102},"trapbox":{"ms":1300,"k":2,"at":15126},"trapclaw":{"ms":1300,"k":2,"at":15144},"owl":{"ms":700,"k":6,"at":15168},"barrel":{"ms":200,"k":5,"at":15384},"cuckoo":{"ms":220,"k":4,"at":15459},"arms":{"ms":900,"k":3,"at":15603},"rods":{"ms":110,"k":7,"at":15657},"latch":{"ms":1500,"k":2,"at":15741},"well":{"ms":420,"k":7,"at":15771},"rings":{"ms":166,"k":16,"at":16107},"pendulum":{"ms":83,"k":24,"at":16347},"clockrim":{"ms":93,"k":8,"at":17859},"floor":{"ms":146,"k":16,"at":18027},"fling":{"ms":60,"k":24,"at":18699}}},"back":{"art":"DAgYFBAgHBQkJBwxLSg9QTlNVU1ldW2GMS09XVVtioaaurLG49vr9/P/GBQcMSQcVT0keVk1on1JvqZ5286+7+fvIBQcRSAkbTktllVFuoJtzra2IBwtOTVJXVVtlpKmGBQgJBwoPS0xVUFBdV1VVSgYnlko255J49e+ORQgiiQxymVhIBwtOTVJZV11sqq+NShdTT15bVmSinmqppa6vrLO0srf5+Pv+/v/KBxBTUFpeWmSjoKisqrC187j9/P7","low":"FBAcHBQgLSAkPTEtUT0xGBAkJCAxPTVJIBQcQSAkLSg9HBgoMSg9RT1RWVFpeXGO","runs":{"train":{"ms":112,"k":20,"at":19347},"works":{"ms":85,"k":16,"at":19887},"hand":{"ms":500,"k":12,"at":20271},"chain":{"ms":95,"k":4,"at":20955},"mouse0":{"ms":600,"k":5,"at":21003},"mouse1":{"ms":600,"k":5,"at":21078},"mouse2":{"ms":600,"k":5,"at":21153},"vane":{"ms":70,"k":5,"at":21228},"points":{"ms":900,"k":2,"at":21303},"trapbox":{"ms":1300,"k":2,"at":21327},"trapclaw":{"ms":1300,"k":2,"at":21345},"owl":{"ms":700,"k":6,"at":21369},"barrel":{"ms":150,"k":5,"at":21585},"cuckoo":{"ms":220,"k":4,"at":21660},"arms":{"ms":900,"k":3,"at":21804},"rods":{"ms":110,"k":7,"at":21858},"latch":{"ms":1500,"k":2,"at":21942},"well":{"ms":420,"k":7,"at":21972},"rings":{"ms":125,"k":16,"at":22308},"pendulum":{"ms":83,"k":24,"at":22548},"clockrim":{"ms":70,"k":8,"at":24060},"floor":{"ms":110,"k":16,"at":24228},"fling":{"ms":45,"k":24,"at":24900}}},"midnight":{"art":"AAAEAAQIBAQMBAgUCAwcDBAoEBw5LT1hCAwcGCRFUWWOrsbn5/f/+///BAQMCAwYDBQtHCQ9WVVVsqJ94+e+8//7BAQQCAwcDBQtKChFgmlt18a2BAgUCBAkFCBBYYaWBAQMBAgUCAwgDBQxIChBCBAgLSg9tp5l5/O+BAgUDBQtZUVdBAgUCBAkGChRlrrjCBRNECh1IEGeOWXCXYrbhq7vss771+v/////BAggEBxJKD1955Yt/75J/9+C//fO","low":"AAQIBAQQBAgYCBAgDBQoBAQMBAgUCBAkBAQQCAwcCAwcBAQQCAwcDBQoFBw9OUVl","runs":{"train":{"ms":112,"k":20,"at":25548},"works":{"ms":85,"k":16,"at":26088},"hand":{"ms":500,"k":12,"at":26472},"chain":{"ms":95,"k":4,"at":27156},"mouse0":{"ms":600,"k":5,"at":27204},"mouse1":{"ms":600,"k":5,"at":27279},"mouse2":{"ms":600,"k":5,"at":27354},"vane":{"ms":70,"k":5,"at":27429},"points":{"ms":900,"k":2,"at":27504},"trapbox":{"ms":1300,"k":2,"at":27528},"trapclaw":{"ms":1300,"k":2,"at":27546},"owl":{"ms":700,"k":6,"at":27570},"barrel":{"ms":150,"k":5,"at":27786},"cuckoo":{"ms":220,"k":4,"at":27861},"arms":{"ms":900,"k":3,"at":28005},"rods":{"ms":110,"k":7,"at":28059},"latch":{"ms":1500,"k":2,"at":28143},"well":{"ms":420,"k":7,"at":28173},"rings":{"ms":125,"k":16,"at":28509},"pendulum":{"ms":83,"k":24,"at":28749},"clockrim":{"ms":70,"k":8,"at":30261},"floor":{"ms":110,"k":16,"at":30429},"fling":{"ms":45,"k":24,"at":31101}}}},"strike":{"ms":55,"k":19,"at":31749},"rgb":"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"},"flippers":[[{"x":97,"y":583,"w":63,"h":40,"px":"eNrtlcGOgzAMROUTEnFUAQViOFRol0qJ///7qBMKzRFnL3vo3Md5GTvOtn31VwE4EUChmziJivwj82xFM7ODkrPR9n1/7+3EfNMWcHJ2dHcdWmQOHpR2cXfL0rZmv4EugsPeNA9EfQQrG7x3bdv8GEx+XQEIwZju2fxGN6YK4g+XMxxCIBOFp9/ixOSvnr86F+q8AKpuAOClQJUjxAjoegQwCALVGQDaeVJMAQzevVM4CeIY3a7Pr1/3O2QEzOv1KRAEIahzAumBZowSAmUZGCbVQ5AYd4SiDPdOSoHqgzCRJoIDgT8Ek3aZ7Ah0EjCRchdIjEHG+e2PL2lRrrLUyaOACWFQL8NREKrDPxZs8tRJk+y+6CuAMUgK5NZhK1N6k2OpOyGU/mNf/Se9APiM64o="},{"x":97,"y":583,"w":67,"h":32,"px":"eNrtldFugzAMReWnSMRoAkpIyMOERibF+f/v6+wCLWunLoD2MvWK56NzY9mcz6/8RQAsB+AAwaVL3G5Kl5IvOb5njO1glwOWbdueWqZ4oWyWsewghKZBcUG/vZJNTGiGoa51OUcquQ2VFkRVvSNnRcl+mJA0npq6rj40Tpkp+ZWASOv6sxqLBXEDYWYlQ+T0KisIXiu9PadA4NhRFY8UvE3p+awBYozCCaNSP9jIl/MwACbGTnysW4S+20yVIvy2cLOQtaTcPQax75NLA+RsLoiQrK+amq0oPpHJPwHcTDg8MSWUBUQBtp0SaSY+zHEXnYLinm0WUCBiIeVsMAeOmxGhaA4fydeP4p/nC2+gdKU="},{"x":97,"y":583,"w":69,"h":23,"px":"eNrt1NEKgyAUgGG8knU0ULMsr2I16Pj+z9fMkSs3IYJdDPoO4U38iEbzfPktQsyCBGcbrdswp4KNc5YHNjgT9PtgXGtdab6VBtvQazI94/exNJRiPCP0undwJJ8R31B9LyWwFX/Numww21nbIslEhCjYQR02SWR0wColpbiDx8IThkGcPaA4pQeLCCAfYijgEEqpv7D0UGrEFooIhpsfGsck0N9R+eWSx7xpr85/M4TEt0qyd/0T/toTI9ZJFg=="},{"x":97,"y":575,"w":68,"h":30,"px":"eNrt0l0PgiAUgOFx1eDgmpgKdtFc0gb8/99XB9Ayx/yqS9/7h3NAn8+jo79FMOk7k93WxRqnJNlp3RXLMN7YaoWtx3OR8izEY8yaBasmYyMePACwLnWXsHPKfmYP/mSl1ImrEJWw3x68V+hlbarEFjX6bFb7+Thee5/8JLgFz8qyvJQBJ72e8T6JW/gjimKK4/v1fvZTSodHFG0rxG2sgdHgzZIfn5Hn7M1ZR3XwZN0fqR3wSyFEfmfR026TD29qLYB45B3DKN3sQ5W1Cn7wcRPdt9P3/7oxv/ijv/YCHoURcw=="},{"x":97,"y":567,"w":64,"h":38,"px":"eNrt1cGOgyAQgOFwabPMkEasCPbUrGwCvP/zuYBobU8DPbZz//x1iLos3/msYYy9gS8mBOParsBGHUK4TcGrlnLGNyEQvWdNZUwYEbxlVQt7lJPms1Y1OG5sinjTXo+KNeKoLV3veNearPPGVnzQjqYf6y4aAAy1fcRY0jBbWvupvKWTprTLugsWBRPbh7M6psntV5w5/yE+9xgfWrymkybu3AQUwzBcB3zSxPNedKwn3vewak5vrz7y/n6Xctq1U/SXdPNdx6vbaWwAvPZSdr/n6nben/cA8q+bz/xU286jvDfxxpN2quXryuw6o2KtvwUX551/w3ca5h85B4zy"}],[{"x":160,"y":583,"w":63,"h":40,"px":"eNrtlc2qwyAQRpmVNJqWJE2iyeISGuGOvv/zeSfmr6Ubx8WFQr/94Xwziobwzb8EQFMAMmnjY0wOD9r7saSM3iAb7r0fyrJdIp0GJmz8oCJ9bxo5OOQOHXu3zXSr6x+pMWPosv1tpqmqhLTIh5VS96auq4eYU/F96JVWkuhZCNunre6AI0spKNrajt17owXBSe4DfjJfCMaUSwvvvcWFxB1whj7N8yJOg997L2KEkAUv68IrsE46R3xubKOL9InP3rt5Tj2nl6FXOra+AvNB2MyGJQ7hRkOPOyyIRc6LQmq1t2ata432m5pa98h+Sq2RxBZOp17r10zOGUEwZn4CndU6S3z8QJAPf/NZ+QOj4Omz"},{"x":156,"y":583,"w":67,"h":32,"px":"eNrtlMFuhCAQhjMn4kJjlF0Z5NCYQtLB93++LQimauuubA+9+N2/+X9w8H4/+VcAMADwB1+PE/qlGaAwuL15C5hR0wv1g2+if4twj1Be34iYHydcpeS9p4L6eq6fRsihbtt3jlR8/Akhbp9yGJqGcUeF9ZMfucq2bT6YfTZiri9WthA8ECZYxpx6dJ1Qr+p/y5HLBDrXPft6YpW+8FlVBX+3w3x8s6me7cpWLkJEvy/48vY3foi2Mdopom73eUCd47fpqXeOfriQahzF5ujMWpej4cDLBK8X/oVpzMnd4WcNTvPJ1swjHur9g8H7PtmqXM50hK6k985WnL/1k8QXnl103g=="},{"x":154,"y":583,"w":69,"h":23,"px":"eNrt0ssOgyAQBdCwIi3URHwNsGhInYX4/99nER9R0ETdtAvPJOqCeyGGrrv9A+JBj5CLQWgXJLkW1N7L01KavWTlg3I7OCl6zEJ0FrLYUm0E1x15njFlm7BDuj2V5qvVfJjpNXKHMEaIN4OwBFrNjyoyY9KUMgxLUKpwLRtn/mADnmdCpB9aRyXEWqUoO8Z11JRiFf3YEiFWUzePfvzjuQCI5d7dKJs13FWRk/d1lszt56797We+z4BJAA=="},{"x":155,"y":575,"w":68,"h":30,"px":"eNrt1EtuwyAQgGGxKQqDVRnHNo+VVaYScP/zpWBDGkckcVx15/8AnwbEcLkcHW2JjDJFYrsJFbQOS3stFwznDedGGxN2Wqg0LzUxboy5nWvcYBGlgK9qlqJVBlOvrMF7ryhAzalYdYkMDqX0NjkrKh6sYvkH45DFkV4xAKifrVBBTY8vJjuWzs4dNEt935+58fL5JUdnfnLZWR8tEV0H2rvXr25wDlF6qoqTqb77nITQIN2210uSg5JSuBaNaWpbytBt34Ls2OKcOyHaL3Z6w7hx8GQTIr5bSymO7y/nr8OAsQ/EYed2Zyc2kr98NNFxjpDjy/3HfgAh7xEK"},{"x":159,"y":567,"w":64,"h":38,"px":"eNrt1cFugzAMBmD5MrQkCEEKsZMT2lKJ+P2fr2sCW4FTnd6m/vd8+nHA3G7v/JMAwCunHTOnpZro2AdPzFhHAFNrjNGeiGMFAYnMmhCuNS3mRHoT2uCZGGXjhCk+BGN8nqaMOAnm3kJInIQ2PwgTSgVlTgR2IBKSOpQILCKKwPrvNloxUYRG70u0phAOnhbwcBmZ2KYJog56B8iIItBZKESC559i3+G3BdMsmOShwziOFxMSCu5i7bAS+bi12qdF8kYh0iaMtpuHwWtcRF+WQ1w7jHae+75RcZGtlyzkDhc7DP2X+hSef3Sw1/67aaKrWHGTi7mDUh8xTlVL9i6UuNo1D7Dc89KP5p19fgAGT4zx"}],[{"x":9,"y":195,"w":66,"h":38,"px":"eNrt1cGOgyAQBuBw0ImMJBUYW9eDaWw3LUZ8/6ezI3a73T0J3cMe+kePfBmGCczzO38cIYAjRDqAquQozBKNTJUTAzilGgJLJKKLNTLRADUxYLQxepqSDChLotOx7rUGKeWESoGIFJDsqa77qirkkqWQKAOUtNboqqp2tu18IOIMgQhG66rfAVprMaGODKUv8jz33gOXY9s7wk3tNyICJPhx9CHSMNKtBm4+GCGygpF8RaBbNrN2BCPqCAiMaylPhWDEgDDC2+FS/M+OsLG9qXdk/NURjDtckS/b+e5ImJHIIWOE53tF5NeMlNQexByNjPeOoJfUDsNwuCYgoRDwREOIizKekO7SumZo+Buaa+wVGhAi55oln/wf4+/hvKMPF8LrnTsnXeb7g3tkn/oiPJD6hWdlQc7pwIq88C69879zA/B8zU0="},{"x":9,"y":195,"w":70,"h":29,"px":"eNrt1G1rgzAQwHGOLb2aM6wmXqvbCxk66AMm3//TtRdjWxhbsRYGg/4R9E1/XEKT4/HZHwSAEsBjCJlcMgZRzaaUyYMgFChKNE8CyomZt6WjIEXJ3L88NEEQZ52zOqRmDIV5ztx9rltrUUujFJI0dSiUBZXdet0WhS1LItL6gk3fczS6LJ0timIlH6mGmpHSsjyasDwgQmdt0a4WXpLfni1qxrmEEom77oakSPusVarvex+fb1YzrjEQfxwOdfX2CyX/3Gwh9ZcWAyWb7S5zac18SNXV7ucTsFTLZZZlkZPXIJ3nQt1Ey3ve1iIkaHfjNAG8KAmHssT5Ybc8+obf9/W5PUw4nFdOa4yEDBWVmBAS3HPWAV4jF3eXeX+tgllXh9TtNpsqIV8PXiKxzYM30bP/2QnT8vce"},{"x":9,"y":193,"w":70,"h":24,"px":"eNrtk1FvgyAYRUMWQECTguCme2iMbhEM+P9/Xfvh3EYn7ZYle1rPl/jEPV4ET6c7/wyE6A6MbpCViKpMqfKYqZs3nuxOgqtygaxYvkGY53fL3Pa7JqUwxky6/vRwmPXBE4Tp2hnmdW6dc192RasFJDWg1rUJOiVES8RFyc4Sq4x9MyildB6QH3ngU+c+sBmLHpt+kHJM+ocEHwLxnpvuqgR2xLWulZTyEDzxBDIwKYQFxmj8Lu7F2kfbZI4aHQWtlZLDAV9kGQG2uxN5uHZRtpMWPLABbw5o49kKLgpcoNvZtA2l8GL8li0iP89e/AG/z975U84vxpnW"},{"x":9,"y":184,"w":69,"h":33,"px":"eNrtlMtugzAQAGVF9mKvkcpjSUgqRag9pESY//86ujxDq5Q40GPmPqP1Ytw0L17cQQix1T8c8mv5Jdb6+9bvyYsVvgQI6TIW8rwsxdN+GFqLKR2HBDd8IzO/ZgxyhPW2UPos5bdvajwZR1SOPGgIAXOfCxxImbM707Er7DOx9PkAcO5PgdQY5yqgE8/wd2HwrbX1jVugYpwGgoUZGoE/fWMQu0BiwLUJrUHJ3eIiZGhrO1VmgapDa62CR1ddoEUiurA2n6AvKJ8CA2HNjYSJxwnUVJDS73cDa4nirIjiCIYdDMcIdt63G/g06WeRfUSRWlfoIiZNkoh56wPy2UK3WIQkjrkhOcB7CN5XPBcSTaWVlG3B61PcnwWM3lbor33AbHw7X/wv3yXi73s="},{"x":9,"y":176,"w":64,"h":41,"px":"eNrtlctugzAQRTVCxviBVB4moXQTJZESkPH/fx0ZY3Cz9NBlc/cn94wZx8vyyb8KYI7Dp/OEeR6le09P/Xg5Qp8DPfX9eKJPffveYQyRh6sqzfCL30knCFyV2mkzBHgcn0CiS62dk1KZgFPKgWG1QloNszT+B+4dkGmn2rbls3wMFHUUx7F9N9Jynq0YOKSfOA/VK93M1uY8z4AqHmiOtBDp9CYe5va0FYJB6qJt4nu3Vxd5RhR/67Y5S1QPi+be5/bqBSSLB3rrzn136uAQxaWM3VakfjPmb4heF33Yu7G8SD11pZUx5tE2TaRZMr0svHSIN5g60unrhrzWxtTdpaqrlUb1jHLJOeq3t0t3rSpGGjzyEkevMF9Bnfr3qBRv6hrxAtfth/5AMCXxYzNGV4+7K4VleFOOPk4ABeYPb9snR/ICPRpI4A=="}],[{"x":246,"y":361,"w":65,"h":42,"px":"eNrtlltvgzAMhWVNAZYAubFptEJq0otQ8/9/H7MD67Q3nEl7Wf3++fgcg2FZnvX3BTUW/AJ/o5ptYQuz4sPgvS7mj4eD984VzADEzymNabw5awOb98gPQxqv1zRae+Z5AEove08JG6SziZwJwJmJ1D2av6GDdDdRn3irM1PGMbzLeP+IOrzvDnHKi/PgKHr0jtNrHcLeAWDK0Q3egc084iGEHvbzGN2RptfaWpPV+934AhfwlB15tyGQeg/ASW/GDn4zH0GHE4f2efExuod3jvi0PTfOgSGc+P3yIISZh23xZ0A6m98vr7pOxId3DVH3HFx0WApcjh6H1wCcV5fku7ZtJWzRnVgvPsm3VEo1gaILvLtB8plWSsomFMqrla8r6Nny6/BIy7quGubVEz9w8cI9mvBtXr6KgrMPX3iB+NpAZrxIfOtQSVlB+Vcv3+7nv8N/rU8qqLch"},{"x":241,"y":361,"w":70,"h":34,"px":"eNrtlMtugzAQRXWlWjS8bDCpaqJKeIAqKv//femMHdKsEpNsushhPUf3jsacTi/+G8gYPOf4yvbMsWvwTI59lFhr9YOKmGN/6Pve2nZzGiAzQXE8dt3i+Ptum8ZvUhiZbyGGjqu4ZZ7d0jSj3lLDxk3AyjK4yeLmeXGjIZ9epY01uo6IDYIUco5ID0kCrmInsOAQMoANjTD9TJ+k/QfuGsIuJAPaoGBg2DCOxhjO4b0f7h1FoabzKi1RqMEC8meDKHx9MwlUUVVVhrhKuYpYg0NAS4g6gNt3wYqqLEsu0sYQoFCDiAYeRsJ5F8EgKFp3qb0YpMaQoFDZqiiYHKGGLAI61EiKUa4UQZJDSw3tIaQ+1T+BKBhVE6V0uLZcFMGQ829ohxobHy3yK8NOKQU88hNCFCj19tj85VLen5p/8SKRX7P2V18="},{"x":239,"y":361,"w":72,"h":24,"px":"eNrtlH1rgzAQh/nBRKbWvHY0doMmsUOa7//5ujtjhNm9sP01WJ+ES0Seu1wQr9c7fxigJvA7dUVqs2esws/LzybykrNYa4z4tnisMdZ5yJf9NNGcLEa7cByGwRj92YkoQUWd7xgUZ1x3UCaTHI1XrZT/+O5a8rtd13HA0WZJYbFNiPOijUvns0tKxZvGqrbbsBaP0AsxLptEeVKKMmzPg5KmpcGhbVEkxXkUNaGlVBluy7kQxGmbp2P1HSiSQtkEROqFObjLIQj/tL1nNIvdtA1PAiHGLIGDJAQ4ykCTzuK9P91e82OzoRJZEgIiZDxY9mLG+x5ffbHPVeahp3pAftPPYH4sz7j/IP47b8Ubz4A="},{"x":240,"y":354,"w":71,"h":29,"px":"eNrtlMtugzAQRXWlJqRA8ZOqThQJP5Ai+f+/Lx2DA100TQhSVxyvvDm61xrP9bqxsQYUE8i8YqnqiY+R4hz4UtWurqvqh4pA0FqrgJkn0iTLwKyRSp10UkHry6Vt23B+ZEJZldUMSUuojIDOhEIFihcKSedXJQ77oiQm0zuTCdJ4kX166EnJUrRWizvZJlWyHbgQg0jCy+yhnvp0i0Z3drcc3kZVCSdGJGTGTz3V8aiUlOKvtwJ2+7IA9wRpHAYZwVmuGQ2dKIWwj54cYAlyMetzLsZzTRP73kQhPHt6LsnHc7BbTxlN30fjubNLJryxznHOHXzuSY2iMdyxbuFfaay1DViypWjBhC/H7Cde/MDAmIySkLhbsws6ywZJg7VbpSGwbdd/5BvA3hxK"},{"x":243,"y":345,"w":68,"h":38,"px":"eNrtlcFuwyAMhuVDmqlEAQOqxk7FpDmM93++zkBS7TTJcFz/ez75+wPm+XznXwSGAdO8zBMMcaalRjGnewzF36vGmee+cWBmhDopS58WXFXLcnKUnAKXF6VlIm8HKKqOYZ1zOEJRE7kaFCu9KFewtkE8ESKJSEwpmA9ja5yzLOW9d5uUcgHEvVGoSTHGyCjA83MYgb+kDIko2qRGAWMPSJGyGwiaAYhkSpl1msKpUqzkt01gBdE0KdukzmI4KJmmKTEF0ilVOM5pQTPUKAbOn/3F4XYkR5h7SSlhGahC9pBD3i1iFB3eVSeKeEiF/HiEjJi09A5A1EczmRk5J0OxZ081SlEJgUjf+zYmN4O4he9P0vHWuXhhNSaxho4x3rv3P1+CSliHXhFYOcPv2Tt/5Qe3BCL4"}]],"ball":{"frames":"eNq1XOt6q7oOhEZgPsDm/Z+2x7pLhqTt3vvkz1pK0ybG8sxoJPL9/f0982P65sf81R/+RA9fry97xdyjHvMLJv5pDy98LLDgL7++4OJ4oVhDiefZwwX/jL96Wb4n/TGH3/0JkIDC/sS0xNCf+NYF/LwefAOw9WwbvyUs9FMN5fNeGmp8vYllPTHE9Vzjeq4f1jOEv9wfvEq+P8BvqfsDcT90uzDe8I99XTGe4w7MMGts+8Oxr6e/d/zECwwbMq6n1nnetnkZ1gPLkG8w5hvYeiQfx/XAY77BkG/D/sCwPzDuz/IP9gcAwv5IBi1Dvi2P+QZDvsH1Jn6zntv5mfN6lv7ZPq6nFPyrm8bbF8R82yDhwQYJD0rcn/4+BWh/OKn6exTKN05XjKu+VD5xBb6YOd/mId/mfH6GfNM47892y7cR3yDvD8zj/sDSBjzo8RXxIMULxnOCh/Y9XQMeLNeQb8vyH+ABxHx7veDKeHBlPBjw+mvA65BR2zzgwRJ3j9Yz7k//VxJOPnBrY76VWktpth7MN4B1ebc/hgfTgAfKP7y/AJOs52vO64F0fubh/MAPeA1/3R/JHtkfuLaIB7BtCQ+uLeBBxV8O+VZ/zjcY8i3iW814UNPHr83wudbWH3/jH9UHhgeA6yn1y0I6/1X2R1KmFMGDy+KEB6VBBoBF8SHlWwSAZRoAoP+Pngjr6dc45Bt+gHVda+ZTfsLzrSdkS/m29kuGv6zqASiGsCH1vj/w/8KDhG+WXr/hn1fmn6/XdWV9AO/1wUYCAQIerCvMJtnw0/Yru8ZP3Hp6YbpVxwN+BDwomIMatvYFjte1Qcy3mvVowZ8aHkxTcTwgmYJ8JGHiH82oKhFk/pn/D/xj+Aa4HzAz4DkezJRv4HhA+XY5Hmh8PcfrkmO85I3TS7aLTnzIt4wHS0359mc84Hwrigd0RcP+yHlvIPujcUn6oLS6xg3BGDjma9zayimol7w/sa6yBZJv+F+I/NNG/sGHwx/lnyak8Gn/o/SE40HP6jrgAekDzzeJNRS9euMf+Fwv/BM86Dnj+2PH95F/vgb+gS3rUfhL/dMGPdrouEg2ckY5HgjhCBpU458HPIj51vEAQr6VlvinJ1DGg5r0QY/j/ni+4cfkeFZA4HxbY9jzTWLweoHeKeMBawTHgynvD9JP5h9NLzs/MOYb8lHinx4T/4CoVeD4LR5cNzxYBjxY2n/FP0QZUb9db/RoHfRo5XrBDojUCx6LPrhMHxDfOF7T8e9PXY4Htd74h3LuHf+cZ8KD0tILCv7BinKBCKz/3/XBwuxk9U/XnxDwYHI9GmLNN0qpOUXv+Acy/8Dgh3zWoypXpADvodQ7xD/bZXhA/HO95Z915BvKvxAuMcYzH/hHQ663GRwEABgbAh6IHLX92Yb1ZP4JeED80zbdECD+qZvuj/BLSfVpj6M+OFsGgB4rIWm+CSFF/oEb/0QB+lD/ZP5JC6bzU1YlJPV3EDASHqyKB5pvq+pTzTeJe2EkchXjW73wn+hRzKFlqH+upHcCHmyf/ZCkR+dQnlIMgx5lOFDCWZhujHICHliCMR4M/LPvWY/e8AD/iIb9hyuA8U8XD+D808oW9Wj/zYAHFEc86L8OigCYM84/zDF9PRpCrH+mCRL/TPCJf3CDMv/AyD/INs3wAAmqYr5tggfERv2SbYoHIb483mNc73HEA9kBy7eEB7E+faNHB30NV/YPJN/Mr7pEj5ZBj5ZBjxIgzDFeVxegmAyYXQYAkhs9DS3fVG8m/kEG+sA/53m+559S/Imifw7ft6F4JXHBlzfiAazroEfB/BBPMOcfzinlH8E7rX/gL37Ixo8l84/igfGP7E/knyXyz5r5Z+UYLJ8E7yzi9eNGMQBIvnkg+bbWDAB6Qfc97Y+FiAdb1qN8ZifTB0GPnogHrkf7tpa6RT3aXw7uZ0tsl/yk2MqHGPMRb0pIyjAUy5E3/uFYCUb46DsWPMl/kwSL/LO2xD/0ROAfxoN9t3wTPGA/BNhOiXpA4i2Vq3+rT3/NPyofc/8n6tHretMv2QrXp64/8dHB/rL6tEaGKXz+qxGOnl0+8ppNMd/2feCffeSfkxTpJzyQd3T+AbbfWa0m/ukFeeQfNkQMACz3JKMqeAhBj4rlpnhwq39+9EO2rToeAJY3sn7GA4DEP8Inzj/XwD/rwD9r5h8JUxz4x0PKNxanmX/C/lCiBryuWY+WOujRmvVoqSpAiX8CHkj+COFQTOddJAFIHBUo5xvxD2/IfjSWpAoAmE3pxIv/tkDkn0BHpHd6yu3P+TZ39AsClc9PGfFgXkc9Cg96lPhoDhkllxKsHXTvz/1dj/6Jf25+/Nf23J/jEy56VAGgYddB8YDwbY18g/lmZC0ZdcODpvTj/INokPiHHCqTC/gXZnD+QQD4xD81nP8z8s+0ZD3KegcCAJgfZ/yjseYbxZF/sB88xfpnCJ/8EJKjUY+SHE31T4/r3uUc4gEY/ygewIP+HPXpXY/2a7y4efI3PWp26bPfO/ghc+YfJhjqlxSTp9wvKSX1S7DYgKxHq1juVJ8eIkiVf3YVpF7/HMpGi/DPPvDPPupRUqSOByel3PFGj5KW4Kxuko3+wE7fBvTg8wNP/qgJ0A96lEoc55+h/vk0H0JocPNDLhjwgPs/pkeJQiL/mH7ZXHA25xeszzW/NJTYwp7AEwhS6olfDC7kxNen+rTtEQ/q4I/WQY9uyR81wkE8IPVQTI/ixnrc8wm3upbZY+efCYyPzAP9Nj5SxUlPRAHK/EObGf34aXrDP8I1fcniXxd55titn1U4Vv4R/75fQuEf9k8kFnlaJea1ab1AcpX06lL/Kz2a+efmh3wNfog15EyPQvQ7kj+6MRnYiRclKGE/bM4unEItCtJ3/EOIYAm2yyPXp4bXjAZBj54vfVfhn6IoxfxTUDSD8w8SUvBD5IcWrxEPkh+CKbSsEEP3QyzBJnl84J+7H6L2B+NB4B/GAyjEP4YHZWU+Uv6ROOhNyccY44HfklpV/jEEMD1aBz1akx5FN+Rtfw7pPerRmuYpcC+CP0rbYeNWS8YD05tldX16MuFofXogAeETPAX2LVyC2QhLqH/8hBj/LKH+wdc4HiADJf7B037siX/wje/84+YIvSv3S6S/LLHYX1KfGv/AuizZDxnqH0kw4R9w/gH4b/To4MevyQ8xvan5pp+/P0F4oOsD0Z90IFmPqgDdRY/Kxem8n/Fgdz0aAWDfM/9QdVrrlP1R1aN04hszBIUvfHUJehTxAOSSUr4p4WAcC56eUQw29nKtf3xDLKZDzuupq0CArmcJIRkkMfzeCFQt35BwWvJDNrpkR+AfesHRL5jxD30O9UM8pmKX1Spdw83MENmfx/rU7dJ/qkezH3Lvz930KEh/Dv3E5I/WipcHdJ6HksX559STJgL0DHTDfggDhKQYZtNx90MYElrgn1j/EBpE/pHT39QtyXoUtyPp0RJIsVC+uWPD/y8Ayk+1ruAnfuJ5FwunhAeUQpMFklE/8g+p0TnjAXd7HQ/W7Mdfz/xThX9KSXxTpH20u/6U9Ns3D5V/HC2q6FGtR3ezP1J9ukR59qxHkx/SCQWSHlWCITw4DR5IjyJAqAMi+tRPPCyiPeTEE/8cokD5ku+cbxX5CNQPaaxAp+C/oQKN/BP7c+fAP3TYB/7pb8N4UGmWUS1jUnfKPz2NGQ/kCYlVnjbnHzv/5r5rw9TyjRBA8QDA+edf+iHz4Ifc+3Nol+p57/xCfKqx6lHl3ci/+K+bSe2uRymj6FIyAgj/iBr9qEeDP0qbRVsY+IcliPFPo7EhzrfXi8PAPyI6jX/aGv2SEE4lh9P3ECK7kBnneKDsY4Sz5BD9kJr8+K8y9IOFb3btZ23KL6xWX4lvLtI79Prd8SDGAQBC7H5IkKdRjxoePOjR+ov50UXKO9Wj16BHL/FHy8YDQOp3ImQQKGN8Gt8A6dFAQCg40Q85ouLseCCIIEeCAELS1PDggX+yHxLwAN8SYUfxgMoj/KP0BOtR5qg98g+fd+Efi+vwIDwQS/GmR2HQox/5B9768c94sK5Jj67SX2D+kQaj8g+H5scXq78xLhoS3gFBRZP0bDK24ACwSHiQDFB2iQAg9Wn0R1vCA3pDn38zBRn1KBOG16dSjxIeFHVQ6Pz3J1qMm8rbW4zX9TS6EQG6Cx+B4QEnH0Q9Wjn29dTRDwl6dBP6kXybC/HNYX7IJlU/XkJBC76ieN5pXrlILPq0y9NVS4BZrPqVw75/wHTE9hXrUcrHUY/Wmx6tb/tzgx9ym1e+zYuZP9pzS/LN/Y6qAlTrUyGXGOtz5Rj4B+XncQQ/ZKcrQznWEt0kPMj8M+CBKlINX6/T9Cjll8QV6+3T5Wmlevr0AROYTvuwnFH6sxmcf2oNAFDVPflRj1qCTTf+QQay5W4XCZQW/JDNCUnwoIq+FjyokV82oSONhY6s/lEEQDzYjI0Ogl3Ro+GIL9ZMyXrU/aql5vp0q7k/18rXqEdzvx5N6qE+5fqV9CftjwpOFRtieS5mhlUcQgbFA9pcmJR/Djniwj+Ub8GPr4MfwvxTP9Q/kX/6el6d9uQJ4p/XKecdzVThn0POv6KFnn/4GvwSbd0316Pg9anyz7rkfrATjtAP/Ds/RPlnNv5hP4T6c3HeheRCNT1dNBA+KmYnC49oJIQj4p6yse6C18ee+afu+02Pjv2SkvtzdNoNDzhDxA95UUxTG1L/qIHC/CPlqvHRGQjnVPSSi34esjTRnFxetxr0KCrUJfkhy5IMkCH83ob5EKUP4Z+uTkvy47dapEAS/tmqxm1z/iE90HdW3ZEbHgz1Ke/PYu7pn/zR5aZHb/djaL4VHNibdYCM5qs2qj9NjxYe8JpNj7rhcQZ64fg8msO71qeHxqwP8Ek98YQHe/JDuBjaW+gHp3zL/RJKEQKZyD+H+KOYX5Rv+JaN1errfKtHB/5cSpxmWRR6iX0B/uaHvOWfBzxg0Rj4x+ZhlX9q4p8S8qtYvpGeUTXKVaZaJyKP9s3UqRDOstovC/8YGe1v/NF7f44ckeSPVnD+Oakh4v4oFaR8vk2PsoDF+vNs5nlyfFpPjuMjKs4i1Y7GggeiMCfJN23JyXrEEJniej7Nh0i+Bf5xg2Rm7GDBujNacNhYjwogH3zN8DB6w4/1qO4ISjDr1algm8QuMT06mTky6NHf8o/dwpfmxdY13i9j/MN6VA4B1mc18WmN5+fhPDVW7kY4je0PSs7KilOuHKuhKD+zHz/4o6Mf4v6o8M/hepQNENGjFAvF1GVi/01C4htXpMDxEcJJ17cGPyTSEc9fzxBO/CIDIh/0aM3ziYMfX4xfCA8i3zAeVGP4nfDAY65PqxZUoj/t10PMAMB6tDazS1mPtuyPsjsS58Xah/6czePE+Z3sjxYV/IwWResBWBwPSHCy/jy1YqA4GB6kRw0RlH8ON+iNf0iEWn9uH+ZDbnoHP+ONfwwPekIdh+tRzLeTzj/7IZSO+Cl25x+NXZ+pHo36jed71+CX8O0xEOb9bT4Ehn7wkG+f9ajKT+OfVfyiR/4xRwP9DlOcB+prd39Q9e9bcURAgSO5KXjQM6qa2ywJxvM7kX/G+nTUBwjXSY8KY0y+e6wRKd9Ij54cU74pHlSuP9kP0fgMBY/Emm7AevRoMQ78Myn/SPJlP2RJfkj7NB9iAl7UKvo7lm9kj9z5R/EAh539D6RY/RI9/1QEbHKfnftV0rwz//qXenS8f2Hb3ty/QAxTUF5di08DKf+Ynyj8E/Xb6H/giS/WLBP+OdT/OHbxQxggDnVAAx684R8VSzHfbnrU9of16BH5pxRmkf4GPZu4HJLPe6JBcobPP64nhFi3BO7lFDIzCMyPN/r5rR6l8ZDifogeaQ2twaN4YPWM4EEzCbldxfOL+nMl5dsm3rzVP6uFNelRwwMil4gH9en+hdEfnQc92ubsj1LDfrLmitajhBZavpo/qj24hAccM9K75ykn8zCP02JVnO7H+3yItOiC33ufDwnz8Unv0DySkKDPh5yKB3x+hJ/6eefzQ/kq+rRFvEY8MLjAuD/cv2Y9GuUp84/Mk9e38/FjP/ix/tH7txkP1I8vIj/pDb/J+yipn/C2nksxK86mkzS82p37c4wHxj8aSEY96NGnfknSo8O82MsnfrBfj4RzMEOdLeJByrdW1Q/RJjBQLOKBftz1qZffrEcN/JIfb6HMJ0YAECgxPKj5fsCtJj9+swKH+Qe2qoYb88+mP+4J1LavItNLEqscpddTvAb5um/XmgFg0fLV+iU6W6r9UyvTA/980qPUwIakR8nwiHpU9WbEa2q4EV5LOUf+xxl2hGMHAMT3I4aV58XoCTrzKd/ifOJ+06NjP/h8o0eVf0yPSr6hH9pYrRY5/3w+TsGDdvh5EUlzr+eCXuUTH7vf+n12PFq2fNajH/wQ9TRNH0T+of6IzbsgO20l6U0XoKg31cyTI65eiRadm4kjybfqeGDzo/yzdP9C0qPD/sj9tDX256IebUIwMOX6tMZ+vRxw0aOnnn8Cf0YPjQ9rAQPpUXfkgfSo6tW6qB5VP17mQ/R2zXy/5uf5EKWbUP/I/rRiBQ/eL1OaAwDyTanN8YDjuD8dP9ZYL8xz8KtonlyfcP5Jtzvq/Zo3PTrOw3q+gcx3qB41z2+xmwftFqLc315kvkoBusr/T2WYRkeNV4d82hQaxQNVPUoXg/FtP4b6h8XBx/mQcX8kQWK/xPxR2p/zFH80+iGsR5F/NMFqTfjWSYR/UQzehfx4K7BR/8R5F3jmH7q68AkPsh+/qURR/sGfHTYfgnyDriDzD+qDmG8UhxKT61H+1F6f8g7Q/QuUXLpd9Z0eHf1RNrDf3k9r7me43yzezyQTOVOa51vl/gUqH7Srwf162R/sn56OB439rGiATAz0h5z5xfnn2P1+zUc//qMfcqt/fH+Ef1qYD1H+6ZeEVivhIX7ISzNM4qY1HM5PJP2Gfsia+9vLPMz7TzC7W/L8/SE/8I9+P5fxj5Ge5ZvzTylp3gW5qNgH3huXRqfFDp7sv1luHtIPVr/U9ajXp5pv+5M+ePv9Lk/+6Gl6VPBAGYqqo5eYHBVo/gPxoFkc8w003w6VnKckG20X+SGKFwQBsp4mGJDuR4fkx09v50MY30zv1Jb8EAYPZkWcVy5xPcg3/eW0HO6PzEEPBD4yfTAzHrBgEz3a1KLS+VGd32nRH/2LHnW6cTyQL+Cgz1/U7+hc3Gy7msyHvfS8VIz5OGrJWU5XoPiRNKLV63yIpVjT6dBBj9Ygf34zHyI5Hv03788xvgkeKP/IFSY9+lIQEz7l9D2cT93Q8bPGArSG/nZ1fc3BlL6fAuCDHo3f17nFcWvlH1ug8I/OHzAeyAcmvmlJ75g3H+PD6Gi3YktmdL7dPBEAcK8kzovd+nPtvR4Vtp9r2J9Dn2A96vWp7o+fd9of55vGcoPzb9K95+1j/mleDk2qd9rQD2bG8ftlcr49fn/IHuXpfT7E+OdlAocvp6+Hcpz122FHgPBaJRnzjym0Hs8tpN/u/GN+4jILHpg/Og33Nz7erxn5R9wO0W/l4f5TaWDZvOV5BP1p9Rzz6Wk1adaffH6OFgVo83pBM0r7p8kP+UmP0icc6tOsR21ejOd3zkP1qOuDBz0q/eDzCLEQDotMyUSRC3XicTeVoAMe1Pz9SNXOD8vV9/zThvuzxnmkYnpnk3mkeN6LCmo976rZ7PzrxETCC77G7d4vUXMk9uuH+dEbHtQ66lE1HKmeY76pYZ4CP1+H1xLxWvjmpRvCfGPbLfvXouKUnZN865d8l+066o9+fOCf4fsTb/5bnld+BbwmPJCY50PE3+HzXk7nn4P12ufzY+lm/W1Xq37/aRTUbRry7WFeOfKPd9DS/Rj5fnTWOw2HZ238heZDWF8nva1wx/EZ8W2P/rXkm+G15ZuQ0Vt/dJhXlv5p9kcND8yvCv36l+Eb/67lF/GL4bXEiteOB0Y4NB9idER4cIhC3W1/ZBjB/Z2hH/z0/b3lJ/458nziKfPKD/zj+PbAP0GdWr0Qtiv613Z/iY/+vf/+t/T9LuRxGP88fP9OmO/1eUvhH5zfEdYX/vHzk/kH+ekMChT506pVXY/2612PWvK978/xDXQJD8o7PHB/dNSj5oeYf1Cbzsfr/ITpUdOnLayH8cD5FPFAG5A6cK14XX+9P0/fz5f6P1z/8BXgL3z7WG+XhAdezx10/r2eYzxw/Wb4FtIvze/sUb/tf/i+QdGTapdygXMkPJD90X69QFLMN4rPTDjN1sYbonjthDPYcc4/Rjh6s9bwfTV5/uA+r6wJWUY/vgx+vNZzvB/Mp3Yiivd/OG4tCraMB1Xmq/L+aLFa83zvn/It+Imk0IK+9v2ReRcL9fwnPAjLYb49IwA0rRTNgI/rGfdnN/862CNyv4x83P8BUHnTmQ==","blur":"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","poles":[[0.04521,0.11628,0.99219],[-0.19302,-0.09523,0.97656],[0.26573,-0.07736,0.96094],[-0.16934,0.27876,0.94531],[-0.07164,-0.36132,0.92969],[0.32689,0.24006,0.91406],[-0.43653,0.04742,0.89844],[0.31007,-0.35284,0.88281],[0.01029,0.49788,0.86719],[-0.36204,-0.37917,0.85156],[0.5476,0.03667,0.83594],[-0.44659,0.35728,0.82031],[0.09131,-0.58664,0.80469],[0.34036,0.51141,0.78906],[-0.61541,-0.15187,0.77344],[0.5727,-0.31263,0.75781],[-0.21684,0.63414,0.74219],[-0.27524,-0.62957,0.72656],[0.64299,0.28485,0.71094],[-0.68117,0.22922,0.69531],[0.35459,-0.6421,0.67969],[0.1756,0.72676,0.66406],[-0.63168,-0.42487,0.64844],[0.76566,-0.11535,0.63281],[-0.49452,0.61199,0.61719],[-0.04949,-0.79729,0.60156],[0.58336,0.56247,0.58594],[-0.82116,-0.02098,0.57031],[0.62769,-0.54619,0.55469],[-0.09504,0.83689,0.53906],[-0.50099,-0.68922,0.52344],[0.84419,0.17167,0.50781],[-0.74617,0.4483,0.49219],[0.24984,-0.84289,0.47656],[0.38878,0.79774,0.46094],[-0.83293,-0.32853,0.44531],[0.84319,-0.32311,0.42969],[-0.40674,0.81432,0.41406],[-0.25206,-0.88188,0.39844],[0.78721,0.48348,0.38281],[-0.91326,0.17645,0.36719],[0.5578,-0.75184,0.35156],[0.09715,0.93686,0.33594],[-0.70853,-0.62879,0.32031],[0.95233,-0.01504,0.30469],[-0.69559,0.65772,0.28906],[0.06896,-0.95941,0.27344],[0.5999,0.7574,0.25781],[-0.95795,-0.15389,0.24219],[0.81346,-0.53568,0.22656],[-0.23883,0.94787,0.21094],[-0.46571,-0.86311,0.19531],[0.92924,0.32283,0.17969],[-0.90577,0.39073,0.16406],[0.40496,-0.90221,0.14844],[0.31152,0.94091,0.13281],[-0.867,-0.48433,0.11719],[0.96813,-0.22892,0.10156],[-0.56006,0.82398,0.08594],[-0.14379,-0.98711,0.07031],[0.77357,0.63135,0.05469],[-0.99761,0.05704,0.03906],[0.69741,-0.71628,0.02344],[-0.03042,0.99951,0.00781],[-0.65273,-0.75755,-0.00781],[0.99278,0.11765,-0.02344],[-0.81112,0.58357,-0.03906],[0.20375,-0.97749,-0.05469],[0.50955,0.85756,-0.07031],[-0.95383,-0.28779,-0.08594],[0.8964,-0.43146,-0.10156],[-0.36889,0.92206,-0.11719],[-0.35013,-0.92724,-0.13281],[0.88254,0.4462,-0.14844],[-0.94978,0.26646,-0.16406],[0.51891,-0.83573,-0.17969],[0.18135,0.96383,-0.19531],[-0.78219,-0.58625,-0.21094],[0.96928,-0.09573,-0.22656],[-0.64754,0.72252,-0.24219],[-0.01054,-0.96614,-0.25781],[0.65745,0.70214,-0.27344],[-0.9545,-0.07329,-0.28906],[0.7495,-0.58772,-0.30469],[-0.15482,0.93458,-0.32031],[-0.51417,-0.78916,-0.33594],[0.90667,0.23316,-0.35156],[-0.82073,0.43769,-0.36719],[0.30742,-0.87117,-0.38281],[0.35919,0.84394,-0.39844],[-0.8286,-0.37679,-0.41406],[0.85859,-0.27963,-0.42969],[-0.44047,0.77954,-0.44531],[-0.19999,-0.8646,-0.46094],[0.72466,0.49774,-0.47656],[-0.862,0.12128,-0.49219],[0.54795,-0.66474,-0.50781],[0.04449,0.8509,-0.52344],[-0.60059,-0.59051,-0.53906],[0.83154,0.02937,-0.55469],[-0.6249,0.53314,-0.57031],[0.09929,-0.80425,-0.58594],[0.46336,0.65071,-0.60156],[-0.76947,-0.16431,-0.61719],[0.66758,-0.39228,-0.63281],[-0.22345,0.72774,-0.64844],[-0.32098,-0.67527,-0.66406],[0.67968,0.27578,-0.67969],[-0.6736,0.25061,-0.69531],[0.32037,-0.62605,-0.71094],[0.18237,0.66246,-0.72656],[-0.56764,-0.35629,-0.74219],[0.6418,-0.11752,-0.75781],[-0.38263,0.50536,-0.77344],[-0.0574,-0.61163,-0.78906],[0.44019,0.39839,-0.80469],[-0.57191,0.00345,-0.82031],[0.40244,-0.37316,-0.83594],[-0.04268,0.52251,-0.85156],[-0.30537,-0.39336,-0.86719],[0.46303,0.07903,-0.88281],[-0.36907,0.23791,-0.89844],[0.10292,-0.3923,-0.91406],[0.17174,0.32586,-0.92969],[-0.30704,-0.11004,-0.94531],[0.25519,-0.10714,-0.96094],[-0.09005,0.19549,-0.97656],[-0.03805,-0.11881,-0.99219]],"bhot":[[12,7],[12,9],[8,9],[8,9],[8,7],[8,6],[8,6],[12,6]],"start":[0.2994,-0.25948,0.91817],"pal":"tp2B7t6y//ra////oZl9FBxQIDB9OFC2mbL//9phiV0gypk48sphGAgwMBBQZXWl","flare":{"ms":57.14,"frames":["8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","8tqR////////////oZl9FBxQSFn/gaH/mbL/////wtL/////////GAgwMBBQZXWl","4ciM+vXp//30////oZl9FBxQPE3abIrqmbL///TSsrHA8OLH+/DSGAgwMBBQZXWl","0rqI9u3W//zr////oZl9FBxQM0O7W3bZmbL//+uspJWL48mX+OOsGAgwMBBQZXWl","xq6F8ufH//vk////oZl9FBxQKzuhTGbKmbL//+SNmH1e2LVv9diNGAgwMBBQZXWl","vaSC8OG7//re////oZl9FBxQJDSMQFm+mbL//95zj2s60KVP89BzGAgwMBBQZXWl"]}},"clips":{"px":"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","list":[["stopped",16],["wound",16],["run",14],["lid",10],["back",11],["midnight",36],["runs",42],["missed",16],["tilt",20],["gameover",22]]},"pages":{"sprites":{"spring":["000000000000000000","000000000000000000","000000000000000000","000000111110000000","000011000001100000","001103333333311000","010033000000330100","010300033330003100","103300330003003010","103003003300300010","103003000300300010","103303330300300010","100300033000300010","010030000003000100","010003333330000100","001100000000011000","000011000001100000","000000111110000000","000000000000000000","000000000000000000"],"signal":["000000000000333300","000000000033333300","000002200333333300","000002233333330000","000003333333000000","000003333330000000","000003333000000000","000002200000000000","000002200000333000","000002200003133300","000002211103333300","000002200003333300","000002200000333000","000002200000000000","000002200000000000","000002200000000000","000002200000000000","002222222200000000","002222222200000000","111111111111000000"],"music":["000000000000000000","000000000003333330","000000333333333330","000003333333033300","000003330333303300","000003333000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000003300","000003300000333300","000003300033333300","000333300033333300","033333300033333300","033333300000333000","033333300000000000","000333000000000000","000000000000000000"],"mouse":["000000000000000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000","003330000003330000","031113000031113000","311111333311111300","311113222231111300","033322222222333000","000222222222200000","000233222233200000","000230222203200000","101022222222010100","010102233220101000","000000222200000000","000000000000000000","000000000000000000","000000000000000000","000000000000000000"],"dial7":["000000000000000000","000000000000000000","000000000000000000","000000333330000000","000333003003330000","003002003002003000","030000003000000300","302000003000002030","300000003000000030","300000003000000030","303200033300023030","300000333300000030","300000330000000030","302003330000002030","030003302000000300","003002003002003000","000333000003330000","000000333330000000","000000000000000000","000000000000000000"],"dial12":["00000000000000000000","00000000000000000000","00000033333330000000","00003300030003300000","00330200030002033000","03000000333000000300","30000000333000000030","30200000333000002030","00000000333000000003","00000000333000000003","03200000333000002303","00000000333000000003","00000000000000000003","30200000000000002030","30000000000000000030","03000000000000000300","00330200020002033000","00003300030003300000","00000033333330000000","00000000000000000000"],"watch":["00000002222200000000","00000002000200000000","00000002222200000000","00000003333300000000","00003330010033300000","00030111101111030000","00301000020000103000","03010020000010010300","30133300000000101030","31033333000000000130","31000333330000000130","31000003333000000130","31000000033000000130","31000000000000000130","30100000000000001030","03010000000000010300","00301000000000103000","00030111101111030000","00003330010033300000","00000003333300000000"],"cup":["000000000100000000","000000001110000000","000000010101000000","000000000100000000","000000000000000000","000000033333000000","000000333333200000","000003313333220000","000003333333220000","000003333332210000","003300333222103300","003300022211003300","003300000000003300","003333333333333300","000002222000000000","000000000222200000","000002222000000000","000000000222200000","000002222000000000","000000000222200000"],"lock":["000000000000000000","000000000000000000","000000333333300000","000003333333330000","000003300000333000","000003300000033000","000003300000033000","000003300000033000","000003300000033000","003333333333333300","003223322222233300","003222222222222300","003222220002222300","003222220002222300","003222222022222300","003222222022222300","003222222022222300","003222222222222300","003333333333333300","000000000000000000"],"open":["000000000000000000","000000222222200000","000000222222220000","000002220000220000","000002200000222000","000002200000022000","000002200000022000","000002200000022000","000000000000022000","002222222222222200","002000000000022200","002000000000000200","002000002220000200","002000002220000200","002000000200000200","002000000200000200","002000000200000200","002000000000000200","002222222222222200","000000000000000000"],"cuckoo":["0000000000000000000","0000000000000000000","2222220000000000000","1111120000000000000","1111120033333000000","0000120333303302200","0000123333303322000","0000123333333330000","0000123333333322000","0000123333333302200","0000133333333000000","0000333333300000000","0000123333000000000","2222222222000000000","0000120000000000000","0000120000000000000","1111120000000000000","1111120000000000000","1111120000000000000","0000000000000000000"],"owlet":["330000000000000330","033300000000033300","003333000003333000","000033333333300000","003333303033333000","030000033300000300","030033003003300300","030033003003300300","030000033300000300","003333303033333000","020000033300000200","020000003000000200","020002002002000200","020000000000000200","002002002002002000","000200000000020000","000022222222200000","000033000003300000","111111111111111110","000000000000000000"],"owl":["00000000000000000000000000000","30000000000000000000000000003","33300000000000000000000000333","23330000000000000000000003332","20033300000000000000000333002","20003333000000000000033330002","20000030330000000003303000002","20000000003300000333000000002","20000333333033033033333300002","20003002200300000300220030002","20030220022030003022002203002","20032203002230003220300223002","20302000000203030200000020302","02032200002230003220000223020","02030220022030003022002203020","02003002200303330300220030020","00200333333003330033333300200","00200000000000300000000000200","00200000000000000000000000200","00020000000000000000000002000","00002000000200000200000020000","00000200000000200000000220000","00000020000000000000002000000","00000002222222222222220000000"],"tower":["000000000000002220000000000000","000000000000220002200000000000","000000000022000000022000000000","000000002200000000000220000000","000000020000000000000002000000","000002200000000000000000220000","000220000000033333000000002200","022000000033300300333000000022","202000000300200300200300000020","002000003000000300000030000020","002000030200000300000203000020","002000030000000300000003000020","002000030000000300000003000020","002000030320003330002303000020","002000030000033330000003000020","002000030000033000000003000020","002000030200333000000203000020","002000003000330200000030000020","002000000300200300200300000020","102000000033300000333000000021","112000000000033333000000000021","112000000000000000000000000021","112000000000000000000000000021","112000000000000000000000000021"],"barrel0":["2032222222222222222222222222222222230000","2331131111111111111311113111111131133000","2331101111111111111011110111111101133000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2032222222222222222222222222222222230000"],"barrel1":["2032222222222222222222222222222222230000","2331111111113111111111111131111111133000","2331111111110111111111111101111111133000","2331111113111131111111311111111311133000","2331111110111101111111011111111011133000","2331111311111111311131111111131111133000","2331111011111111011101111111101111133000","2331131111111111111311113111111131133000","2032222222222222222222222222222222230000"],"s0":[".33333.","3.....3","3.333.3","3.3.3.3","3.3.3.3","3.33..3","3....3."],"s1":["....333","..333..","333....","...3...","...3...","...3...",".33333."],"s2":["..33333","..3...3","..3...3","..3...3",".33..33","333.333",".3...3."],"s3":[".33.33.","3..3..3","3.333.3",".33333.",".3.3.3.",".33333.","..333.."],"s4":["..333..",".3.3.3.","3..3..3","3..33.3","3.....3",".3...3.","..333.."],"lamp_note":["0000001111000000","0000110000110000","0001000222001000","0010000200200100","0010000200000100","0010000200000100","0010022200000100","0010022200000100","0001000000001000","0000110000110000","0000001111000000"],"lit_note":["0000003333000000","0000333333330000","0003333000333000","0033333033033300","0033333033333300","0033333033333300","0033300033333300","0033300033333300","0003333333333000","0000333333330000","0000003333000000"],"b0":["01111100","10000010","10222010","12020210","12022210","12000210","10222010","10000010","01111100"],"b0lit":["03333300","33333330","33000330","30303030","30300030","30333030","33000330","33333330","03333300"],"lamp_owl":["0000001111000000","0000110000110000","0001000000001000","0010222002220100","0010202002020100","0010222002220100","0010000220000100","0010000220000100","0001000000001000","0000110000110000","0000001111000000"],"lit_owl":["0000003333000000","0000333333330000","0003333333333000","0033000330003300","0033030330303300","0033000330003300","0033333003333300","0033333003333300","0003333333333000","0000333333330000","0000003333000000"],"b1":["01111100","10000010","12020210","12222210","12222210","10000010","12222210","10000010","01111100"],"b1lit":["03333300","33333330","30303030","30000030","30000030","33333330","30000030","33333330","03333300"],"lamp_clock":["0000001111000000","0000110000110000","0001002222001000","0010020200200100","0010020200200100","0010020220200100","0010020000200100","0010020000200100","0001002222001000","0000110000110000","0000001111000000"],"lit_clock":["0000003333000000","0000333333330000","0003330000333000","0033303033033300","0033303033033300","0033303003033300","0033303333033300","0033303333033300","0003330000333000","0000333333330000","0000003333000000"],"b2":["01111102","10000012","10022212","10222212","12222012","12220012","12000012","10000012","01111102"],"b2lit":["03333302","33333332","33300032","33000032","30000332","30003332","30333332","33333332","03333302"]},"pages":{"open1":{"name":"open1","elements":[{"op":"sprite","name":"tower","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"TOWER","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"STOPPED","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"AT SEVEN","level":2}]},"open2":{"name":"open2","elements":[{"op":"sprite","name":"owl","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"FIVE","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"JOBS","level":3}]},"open3":{"name":"open3","elements":[{"op":"sprite","name":"dial12","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"THEN","level":2},{"op":"text","font":"3x5","x":24,"y":9,"s":"STRIKE","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"MIDNIGHT","level":3}]},"hold":{"name":"hold","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":10,"s":"HOLD + RELEASE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":16,"s":"BALL {BALL} OF 3","level":2,"align":"center"},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"PULL","max":60,"level":3,"ground":1}]},"stand":{"name":"stand","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":9,"s":"{JOB}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":16,"s":"BALL {BALL}","level":2},{"op":"text","font":"3x5","x":28,"y":16,"s":"{DID}/{NEED}","level":3},{"op":"text","font":"3x5","x":null,"y":16,"s":"{HOUR}:00","level":2,"align":"right"},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"WORK","max":60,"level":3,"ground":1}]},"job1":{"name":"job1","elements":[{"op":"sprite","name":"spring","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WIND","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SPRING","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job2":{"name":"job2","elements":[{"op":"sprite","name":"signal","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"SET","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE SIGNALS","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job3":{"name":"job3","elements":[{"op":"sprite","name":"music","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"WAKE","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MUSIC","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job4":{"name":"job4","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"CATCH","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"job5":{"name":"job5","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"START","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"{DID} OF {NEED}","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"PAYS DOUBLE","level":3}]},"work":{"name":"work","elements":[{"op":"text","font":"3x5","x":0,"y":0,"s":"THE NIGHT'S WORK","level":2},{"op":"sprite","name":"s0","x":4,"y":7},{"op":"sprite","name":"s1","x":16,"y":7},{"op":"sprite","name":"s2","x":28,"y":7},{"op":"sprite","name":"s3","x":40,"y":7},{"op":"sprite","name":"s4","x":52,"y":7},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":4,"y":15,"w":7,"h":2,"level":3,"upto":"J0","step":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":16,"y":15,"w":7,"h":2,"level":3,"upto":"J1","step":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":28,"y":15,"w":7,"h":2,"level":3,"upto":"J2","step":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":40,"y":15,"w":7,"h":2,"level":3,"upto":"J3","step":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":1},{"op":"box","x":52,"y":15,"w":7,"h":2,"level":3,"upto":"J4","step":1},{"op":"text","font":"3x5","x":0,"y":19,"s":"NIGHT {NIGHT}","level":3},{"op":"text","font":"3x5","x":null,"y":19,"s":"BACK {BACK}","level":3,"align":"right"}]},"oclock":{"name":"oclock","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":0,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":6,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":12,"s":"+ TURN BACK","level":2},{"op":"text","font":"3x5","x":20,"y":18,"s":"HIT CUCKOO","level":2}]},"oclock2":{"name":"oclock2","elements":[{"op":"sprite","name":"cuckoo","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"{HOUR} O'CLOCK","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"{POINTS}","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"HIT CUCKOO","level":2}]},"catchset":{"name":"catchset","elements":[{"op":"sprite","name":"cup","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE CATCH","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"IS SET","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"10,000","level":2}]},"hoot":{"name":"hoot","elements":[{"op":"sprite","name":"owl","x":0,"y":0},{"op":"text","font":"3x5","x":32,"y":2,"s":"SHE","level":3},{"op":"text","font":"3x5","x":32,"y":9,"s":"THINKS","level":3},{"op":"text","font":"3x5","x":32,"y":16,"s":"AGAIN","level":3}]},"song1":{"name":"song1","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":0,"s":"GRANDFATHER'S","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"CLOCK","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":6,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":6,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0lit","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song2":{"name":"song2","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":0,"s":"MOUNTAIN","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"KING","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":6,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":6,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1lit","x":48,"y":15},{"op":"sprite","name":"b2","x":56,"y":15}]},"song3":{"name":"song3","elements":[{"op":"box","x":0,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":63,"y":0,"w":1,"h":14,"level":2},{"op":"box","x":0,"y":14,"w":64,"h":1,"level":3},{"op":"text","font":"3x5","x":null,"y":3,"s":"GREENSLEEVES","level":3,"align":"center"},{"op":"text","font":"3x5","x":4,"y":3,"s":"<","level":2,"blink":"on"},{"op":"text","font":"3x5","x":57,"y":3,"s":">","level":2,"blink":"on"},{"op":"sprite","name":"barrel1","x":0,"y":15,"blink":"on"},{"op":"sprite","name":"barrel0","x":0,"y":15,"blink":"off"},{"op":"sprite","name":"b0","x":40,"y":15},{"op":"sprite","name":"b1","x":48,"y":15},{"op":"sprite","name":"b2lit","x":56,"y":15}]},"playing":{"name":"playing","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":10,"s":"{SONG}","level":3,"align":"center"},{"op":"text","font":"3x5","x":0,"y":16,"s":"ALL X2","level":2},{"op":"text","font":"3x5","x":null,"y":16,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"SECS","max":30,"level":3,"ground":1}]},"rail1":{"name":"rail1","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail2":{"name":"rail2","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE OWL","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lit_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"rail3":{"name":"rail3","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"RAIL TO","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE CLOCK","level":3,"align":"center"},{"op":"sprite","name":"lamp_note","x":4,"y":13},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lit_clock","x":44,"y":13}]},"slip":{"name":"slip","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"SIGNAL SLIPS TO","level":2,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":6,"s":"THE MUSIC BOX","level":3,"align":"center"},{"op":"sprite","name":"lit_note","x":4,"y":13,"blink":"on"},{"op":"sprite","name":"lamp_note","x":4,"y":13,"blink":"off"},{"op":"sprite","name":"lamp_owl","x":24,"y":13},{"op":"sprite","name":"lamp_clock","x":44,"y":13}]},"climb":{"name":"climb","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"ROUND","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"THE CLOCK","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"2,000","level":2}]},"toowl":{"name":"toowl","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"ROUND TO","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"THE OWL","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"2,000","level":2}]},"claw":{"name":"claw","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"BACK TO","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"HER CLAW","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"1,500","level":2}]},"siding":{"name":"siding","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"SIDING","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"AGAIN: X2","level":2}]},"hunt":{"name":"hunt","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":1,"s":"HUNT","level":2},{"op":"text","font":"5x7","x":24,"y":8,"s":"X{N}","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"{POINTS}","level":3}]},"ticks":{"name":"ticks","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"IT TICKS","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"{LEFT} MORE","level":3}]},"mousep":{"name":"mousep","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"SHE HAS","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"A MOUSE","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"{LEFT} TO GO","level":2}]},"under":{"name":"under","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"UNDER THE","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"MACHINE","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"2,000","level":2}]},"latched":{"name":"latched","elements":[{"op":"sprite","name":"lock","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"IS SHUT","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"{SECS} SECONDS","level":2}]},"unlatched":{"name":"unlatched","elements":[{"op":"sprite","name":"open","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE DROP","level":3},{"op":"text","font":"3x5","x":20,"y":13,"s":"IS OPEN","level":3}]},"mice":{"name":"mice","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"THE MICE","level":3},{"op":"text","font":"3x5","x":20,"y":13,"s":"ARE BACK","level":3}]},"mstart":{"name":"mstart","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"MIDNIGHT!","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":11,"s":"HIT THE LIGHTS","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"12 IN {SECS} SECS","level":2,"align":"center"}]},"strike":{"name":"strike","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":0,"y":10,"s":"HIT ANY LIGHT","level":3,"blink":"on"},{"op":"text","font":"3x5","x":0,"y":10,"s":"HIT ANY LIGHT","level":2,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":10,"s":"{SECS}","level":3,"align":"right"},{"op":"bar","x":2,"y":16,"w":60,"h":4,"value":"STROKES","max":12,"level":3,"ground":1,"seg":[4,1]},{"op":"bar","x":2,"y":22,"w":60,"h":2,"value":"TIME","max":60,"level":2,"ground":1}]},"up":{"name":"up","elements":[{"op":"text","font":"3x5","x":null,"y":1,"s":"THE TOWER RUNS","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":8,"s":"100,000","level":2,"align":"center","blink":"off"},{"op":"text","font":"3x5","x":null,"y":18,"s":"NOW NIGHT {NIGHT}","level":2,"align":"center"}]},"again":{"name":"again","elements":[{"op":"sprite","name":"dial7","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"MISSED IT","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"SEVEN","level":2},{"op":"text","font":"3x5","x":24,"y":17,"s":"AGAIN","level":2}]},"caught":{"name":"caught","elements":[{"op":"sprite","name":"cup","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"CAUGHT!","level":3},{"op":"text","font":"3x5","x":20,"y":13,"s":"UP YOU GO","level":3}]},"turnback":{"name":"turnback","elements":[{"op":"sprite","name":"watch","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":2,"s":"TIME","level":3},{"op":"text","font":"3x5","x":24,"y":9,"s":"TURNS","level":3},{"op":"text","font":"3x5","x":24,"y":17,"s":"BACK","level":3}]},"forward":{"name":"forward","elements":[{"op":"sprite","name":"watch","x":0,"y":2},{"op":"text","font":"3x5","x":24,"y":6,"s":"ON AGAIN","level":3},{"op":"text","font":"3x5","x":24,"y":13,"s":"{BACK} LEFT","level":2}]},"saved":{"name":"saved","elements":[{"op":"text","font":"5x7","x":null,"y":0,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":8,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":10,"s":"BALL SAVED","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":16,"s":"HOLD + RELEASE","level":2,"align":"center"}]},"warn":{"name":"warn","elements":[{"op":"sprite","name":"spring","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"STEADY!","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"ONE MORE","level":3},{"op":"text","font":"3x5","x":20,"y":17,"s":"TILTS IT","level":2}]},"tilted":{"name":"tilted","elements":[{"op":"text","font":"5x7","x":null,"y":2,"s":"TILT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"SPRING IS LOOSE","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"BALL {BALL} IS LOST","level":2,"align":"center"}]},"over":{"name":"over","elements":[{"op":"text","font":"5x7","x":null,"y":1,"s":"{SCORE}","level":3,"align":"center"},{"op":"box","x":2,"y":9,"w":60,"h":1,"level":1},{"op":"text","font":"3x5","x":null,"y":11,"s":"GAME OVER","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"NIGHT {NIGHT}, {HOUR}:00","level":2,"align":"center"}]},"high":{"name":"high","elements":[{"op":"sprite","name":"owlet","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":6,"s":"BEST NIGHT","level":2},{"op":"text","font":"3x5","x":20,"y":13,"s":"{HIGH}","level":3}]},"newhigh":{"name":"newhigh","elements":[{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":3,"blink":"on"},{"op":"frame","x":0,"y":0,"w":64,"h":24,"level":1,"blink":"off"},{"op":"text","font":"3x5","x":null,"y":5,"s":"HER BEST NIGHT","level":3,"align":"center"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":3,"align":"center","blink":"on"},{"op":"text","font":"5x7","x":null,"y":13,"s":"{SCORE}","level":2,"align":"center","blink":"off"}]},"atitle":{"name":"atitle","elements":[{"op":"text","font":"5x7","x":null,"y":4,"s":"ESCAPEMENT","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":15,"s":"FLOPPY FLIPPER","level":2,"align":"center"}]},"atplay":{"name":"atplay","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"WIND IT UP","level":3,"align":"center","blink":"on"},{"op":"text","font":"3x5","x":null,"y":14,"s":"ANY FLIPPER KEY","level":2,"align":"center"}]},"athelp":{"name":"athelp","elements":[{"op":"text","font":"3x5","x":null,"y":6,"s":"PRESS H","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":13,"s":"FOR HELP","level":2,"align":"center"}]},"awake":{"name":"awake","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"THE MUSIC WAKES","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"{HOUR}:00 +{POINTS}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":13,"s":"NOW CHOOSE","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":19,"s":"A SONG","level":2,"align":"center"}]},"begun":{"name":"begun","elements":[{"op":"text","font":"3x5","x":null,"y":0,"s":"THE MUSIC WAKES","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":6,"s":"{DID} OF {NEED}","level":3,"align":"center"},{"op":"text","font":"3x5","x":null,"y":12,"s":"AGAIN AFTER","level":2,"align":"center"},{"op":"text","font":"3x5","x":null,"y":18,"s":"THE SONG","level":2,"align":"center"}]},"away":{"name":"away","elements":[{"op":"sprite","name":"mouse","x":0,"y":2},{"op":"text","font":"3x5","x":20,"y":2,"s":"{DID} OF {NEED}","level":3},{"op":"text","font":"3x5","x":20,"y":9,"s":"THEY COME","level":2},{"op":"text","font":"3x5","x":20,"y":17,"s":"BACK","level":2}]}}},"fonts":{"3x5":{" ":"000/000/000/000/000","!":"010/010/010/000/010","\"":"101/101/000/000/000","'":"010/010/000/000/000","(":"001/010/010/010/001",")":"100/010/010/010/100","*":"000/101/010/101/000","+":"000/010/111/010/000",",":"000/000/000/010/100","-":"000/000/111/000/000",".":"000/000/000/000/010","/":"001/001/010/100/100","0":"010/101/101/101/010","1":"010/110/010/010/111","2":"110/001/010/100/111","3":"110/001/010/001/110","4":"101/101/111/001/001","5":"111/100/110/001/110","6":"011/100/110/101/010","7":"111/001/010/010/010","8":"010/101/010/101/010","9":"010/101/011/001/110",":":"000/010/000/010/000","<":"001/010/100/010/001","=":"000/111/000/111/000",">":"100/010/001/010/100","?":"110/001/010/000/010","A":"010/101/111/101/101","B":"110/101/110/101/110","C":"011/100/100/100/011","D":"110/101/101/101/110","E":"111/100/110/100/111","F":"111/100/110/100/100","G":"011/100/101/101/011","H":"101/101/111/101/101","I":"111/010/010/010/111","J":"001/001/001/101/010","K":"101/101/110/101/101","L":"100/100/100/100/111","M":"101/111/111/101/101","N":"110/101/101/101/101","O":"111/101/101/101/111","P":"110/101/110/100/100","Q":"010/101/101/110/011","R":"110/101/110/101/101","S":"011/100/010/001/110","T":"111/010/010/010/010","U":"101/101/101/101/111","V":"101/101/101/101/010","W":"101/101/111/111/101","X":"101/101/010/101/101","Y":"101/101/010/010/010","Z":"111/001/010/100/111"},"5x7":{" ":"00000/00000/00000/00000/00000/00000/00000","!":"00100/00100/00100/00100/00100/00000/00100","\"":"01010/01010/01010/00000/00000/00000/00000","#":"01010/01010/11111/01010/11111/01010/01010","$":"00100/01111/10100/01110/00101/11110/00100","%":"11000/11001/00010/00100/01000/10011/00011","&":"01100/10010/10100/01000/10101/10010/01101","'":"01100/00100/01000/00000/00000/00000/00000","(":"00010/00100/01000/01000/01000/00100/00010",")":"01000/00100/00010/00010/00010/00100/01000","*":"00000/00100/10101/01110/10101/00100/00000","+":"00000/00100/00100/11111/00100/00100/00000",",":"00000/00000/00000/00000/01100/00100/01000","-":"00000/00000/00000/11111/00000/00000/00000",".":"00000/00000/00000/00000/00000/01100/01100","/":"00000/00001/00010/00100/01000/10000/00000","0":"01110/10001/10011/10101/11001/10001/01110","1":"00100/01100/00100/00100/00100/00100/01110","2":"01110/10001/00001/00010/00100/01000/11111","3":"11111/00010/00100/00010/00001/10001/01110","4":"00010/00110/01010/10010/11111/00010/00010","5":"11111/10000/11110/00001/00001/10001/01110","6":"00110/01000/10000/11110/10001/10001/01110","7":"11111/00001/00010/00100/01000/01000/01000","8":"01110/10001/10001/01110/10001/10001/01110","9":"01110/10001/10001/01111/00001/00010/01100",":":"00000/01100/01100/00000/01100/01100/00000",";":"00000/01100/01100/00000/01100/00100/01000","<":"00010/00100/01000/10000/01000/00100/00010","=":"00000/00000/11111/00000/11111/00000/00000",">":"01000/00100/00010/00001/00010/00100/01000","?":"01110/10001/00001/00010/00100/00000/00100","@":"01110/10001/00001/01101/10101/10101/01110","A":"01110/10001/10001/10001/11111/10001/10001","B":"11110/10001/10001/11110/10001/10001/11110","C":"01110/10001/10000/10000/10000/10001/01110","D":"11100/10010/10001/10001/10001/10010/11100","E":"11111/10000/10000/11110/10000/10000/11111","F":"11111/10000/10000/11110/10000/10000/10000","G":"01110/10001/10000/10111/10001/10001/01111","H":"10001/10001/10001/11111/10001/10001/10001","I":"01110/00100/00100/00100/00100/00100/01110","J":"00111/00010/00010/00010/00010/10010/01100","K":"10001/10010/10100/11000/10100/10010/10001","L":"10000/10000/10000/10000/10000/10000/11111","M":"10001/11011/10101/10101/10001/10001/10001","N":"10001/10001/11001/10101/10011/10001/10001","O":"01110/10001/10001/10001/10001/10001/01110","P":"11110/10001/10001/11110/10000/10000/10000","Q":"01110/10001/10001/10001/10101/10010/01101","R":"11110/10001/10001/11110/10100/10010/10001","S":"01111/10000/10000/01110/00001/00001/11110","T":"11111/00100/00100/00100/00100/00100/00100","U":"10001/10001/10001/10001/10001/10001/01110","V":"10001/10001/10001/10001/10001/01010/00100","W":"10001/10001/10001/10101/10101/10101/01010","X":"10001/10001/01010/00100/01010/10001/10001","Y":"10001/10001/10001/01010/00100/00100/00100","Z":"11111/00001/00010/00100/01000/10000/11111"}},"music":{"snd":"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AAAPAAAETwAPAAACAAAPAAAFUwAPAAAADwT/AlgADwAABwAADwAAAlMADwAACQAADwAAAlgADwAADAAADwAAAlMADwAAEAAADwAADDQADwAAAA8E/wI+AA8AAAJDAA8AAAAPA/8CQAAPAAACRwAPAAAADwP/AkoADwAAAkUADwAAAA8D/wJiAA8AAANWAA8AAAAPA/8CZAAPAAADWAAPAAAADwP/AmcADwAAA1sADwAAAA8D/wI7AA8AAAQ0AA8AAAAPA/8CUwAPAAAADwX/AjcADwAAAgAADwAAAlsADwAABE8ADwAAAA8F/wI3AA8AAAIAAA8AAAJfAA8AAARTAA8AAAAPBf8CNwAPAAACAAAPAAACYgAPAAAEVgAPAAAAEQX/AlMADwAAAkwADwAAA0cADwAACUAADwAAAA8D/wIyAA8AAAJRAA8AAAAPBP8CPgAPAAACQwAPAAACRQAPAAACRwAPAAACSgAPAAAADwH/AlgADwAAAA8E/wJKAA8AAAJFAA8AAANAAA8AAAAPBf8CQAAPAAAEOdAPAAADSgAPAAAADwX/AkAADwAABDnQDwAAA0UADwAAAA8F/wJFAA8AAANKAA8AAAAPBf8CSgAPAAACTwAPAAAEUwAPAAAADwX/Ak8ADwAAAlMADwAABFYADwAAAA8E/wJHAA8AAAIAAA8AAAQ3AA8AAAAQA/8DURQPAAACAAAPAAADUxQPAAACAAAPAAADURQPAAAAEAX/CUMADwAABAAADwAAEkD/DwAAABAF/wNfFA8AAAIAAA8AAARiIA8AAAAQBf8DYhQPAAACAAAPAAAEZCAPAAAAEAX/A2QUDwAAAgAADwAABGcgDwAAABAD/wJkAA8AAAQAAA8AAAJnAA8AAAAPBv8DNwAPAAACAAAPAAACSgAPAAACTwAPAAAEUwAPAAAADwT/AkcADwAAAzQADwAAAA8F/wJYAA8AAAIAAA8AAAJbAA8AAAUAAA8AAAJWAA8AAAIAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAIAAA8AAAJWAA8AAAIAAA8AAAJbAA8AAAYAAA8AAAJYAA8AAAIAAA8AAAJTAA8AAAUAAA8AAAJWAA8AAAAPBf8FPjAPAAAAEAb/CU8ADwAABAAADwAAEEwADwAAAA8G/wJPAA8AAAJTAA8AAAJWAA8AAAJbAA8AAAJWAA8AAAVbAA8AAAAPBv8DOdAPAAACAAAPAAAKNAYPAB8DAAAPAAADSgAPAAADTwAPAAADUwAPAAAGVgAPAAAADwb/BEoADwAAB08ADwAABE4ADwAABk8ADwAAAA8G/wRAAA8AAARCAA8AAARDAA8AAARFAA8AAAZHAA8AAAAPBv8ETAAPAAAITwAPAAAEUQAPAAAGUwAPAAAADwX/BTQ4DwAAAA8D/wJTAA8AAAIAAA8AAANPAA8AAAARBv8CUwAPAAACTAAPAAAIQAAPAAAAEQb/AlYADwAAAk8ADwAACEMADwAAABEG/wJYAA8AAAJRAA8AAAhFAA8AAAARBv8CWgAPAAACUwAPAAAIRwAPAAAAEQb/Al0ADwAAAlYADwAACEoADwAAABEG/wJfAA8AAAJYAA8AAAhMAA8AAAARBv8CYgAPAAACWwAPAAAITwAPAAAAEQb/AmQADwAAAl0ADwAACFEADwAAABEG/wJmAA8AAAJfAA8AAAhTAA8AAAARBv8CaQAPAAACYgAPAAAIVgAPAAAAEQb/AmsADwAAAmQADwAACFgADwAAABEG/wJuAA8AAAJnAA8AAAhbAA8AAAASBf8DTAAPAAADRgAPAAADTAAPAAADRgAPAAAADwb/AjsADwAAAzcADwAAAA8G/wI7AA8AAAM3AA8AAAkAAA8AAAJTAA8AAAgAAA8AAAJYAA8AAAYAAA8AAAJTAA8AAAQAAA8AAAJYAA8AAAASBv8DN0APAAADO0APAAADQEAPAAAEQ1APAAAADwb/AkMADwAAAkoADwAABE8ADwAAAA8G/wJYAA8AAANPAA8AAAAPAv8CNNAPAAAAEgb/BDQADwAfAgAADwAABDQADwAfABIH/wc0Cg8AHwc6EA8AHwpSuA8AAAg3MA8AAAhA3A8AAAk5Gg8AAAk+8A8AAA47/A8ABwA=","songs":{"clock":"Qk0BAgcGAAAQEQEFFgCeABoBBQgFCyQy/z0lNP89JjY7PSc0/z0oMjg9KTU6PSoz/z0pNjw9KzM5PSw3Oz0tMv89LDc7PS4y/z0v////JjY7PTA0/z0xMjg9AA7/IgEPGSMCEBohAxcZIQQOGCEFEhwjBhMdIQUUHiEHERshCBUfIwkO/yIIFR8hCg7/IgsWIP8CEBojDBcZIQ0OGCEwATwBVAFsAYQBlAGsAccB1wHvAQgCHgIrAjUCQAJOAlwCagJ4AoYClAKiArACvALKAuEC+QIRAygDQANYA3ADiQOWA7oDywPwA/sDEQQkBDUEQgRYBHEEfgSUBKUEswS+BMUEzwTWBN0E5QTtBPUE/QQDBQkFEwUdBScFAAAFCQoACAAEBwMHAwkDCAkAAwAGAAAIAAQAAoDOSgIK/4DPTwQWzU4CCU8CCc9RBBbNTwIJUQIJ/4DPUwQWzVQCCVMCCc9MBBbNUQIJUQIJ/4DPTwQWzU8CCU8CCc9OBBbNTAIJTgIJ/4HPTwgwAASAzU8CCVMCCf+Az1YEFs1TAglRAgnPTwQWzU4CCU8CCf+Az1ECCc1PAglOAglMAgnPSgQWzU8CCVMCCf+Ez1EIMAAEgM1KAglKAgn/gM9PBBbNSgIJSgIJz0wCCc1MAglKBBb/gM5WAgUAAlMCBQACVgIFAALNSgIJSgIJ/4DOVgIFAAJTAgUAAlYCBQACzUoEFv+Az08EEgAEUQQSAAT/gc9PCDCDTggw/4HPTwxKgM1KBBb/zSsECyYECysECyYEC//NKwQLJgQLKgQLJgQL/80rBAsmBAstBAsoBAv/zSYECy0ECyYECyoEC//NKwQLLwQLKAQLLwQL/80mBAstBAsrBAsmBAv/zSsECy8ECy0ECzEEC//NKwQLJgQLJAQLKwQL/84rBAsABCYECwAE/80mBAsrBAsmBAsmBAv/AAKhyj4CDAACPgIMAAI+AgwAAj4CDP8AAqHKPgIMAAI+AgwAAqI+AgwAAj4CDP8AAqHKPgIMAAI+AgwAAqNAAgwAAkACDP8AAqTKPgIMAAI+AgwAAj4CDAACPgIM/wACoco+AgwAAj4CDAACpUACDAACQAIM/wACoso+AgwAAj4CDAACoT4CDAACPgIM/wACoco+AgwAAj4CDAACpkACDAACQAIM/wACoco+AgwAAj4CDAACp0ACDAACoT4CDP+hPgQZAASiPgQZAAT/zkwCDYxMAg2LzEcCDYxHAg2LzkwCDYxMAg2LzEcCDYxHAg3/zkwEGs1HBBrOTAQazUcEGv+KyzcCDYxMAg2LzEcCDYxHAg2LzkwCDYxMAg2LzEcCDYxHAg3/AAgABAACy0oCCP9PBBTKTgIHTwIHzFEEFMpPAgdRAgf/UwQUylQCB1MCB8xMBBTKUQQU/08EFMpPBBROBBRMAgdOAgf/TwQRAAjKTwIEUwIE/1YEFMpTAgdRAgfMTwQUyk4CB08CB/9RAgfKTwIHTgIHTAIHzEoEFMpPAgdTAgf/UQQRAAjKSgIESgIE/08EFMpKAgdKAgfLTAIHykwCB0oEFP/KVgQRUwQRVgQRSgIHSgIH/8pWBBFTBBFWBBFKBBT/TwQRAARRBBEABP9PCCtOCCv/TwgrAATKSgQR/8krCAwACP/JJggMAAj/ySsIDCYIDP/JKwgMKAgM/8krCAwtCAz/ySsIDCQIDP+oxz4QZ/+ixz4QZ/+oxz4IM6lACDP/qMc+CDOjQAgz/6jHPggzqkMIM//KTAQayEcEGspMBBrIRwQa/w==","king":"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","green":"Qk0BAgkIAAAMEQEFFgCeAPYABQkFCxkjKisaIygrGyT/KxwjKCsdJSkrGiMoKxsk/yseJ/8rHyMqKyAm/ysbJP8rHCMoKyElKSsgJv8rGyT/Kx4n/ysiIyorAA8QFgEKEBcCCxEWAwoQFgQMEhYBChAWAgsRFgUNExYGDxUWBw4UGAILERYDChAWCAwSFgcOFBgCCxEWBQ0TFgkPEBb8AAYBGwEwAUUBVwFvAXUBhgGVAaIBqgGyAboBwgHKAc4B4gH2AQoCHgIyAkECSQJUAl8CaAJ7Ao4CoQKxAscCzQLcAugC8gL4Av4CBAMKAxMDGwMjAzADAAAECQcAAAYABIDNTAIQ/4DPTwQhzVECEM5TAxnMVQEHUwIQ/4DPUQQhzU4CEM5KAxnMTAEHTgIQ/4DPTwQhzUwCEM5MAxnMSwEHTAIQ/4DPTgQhzUsCEM5HBCHNTAIQ/4DPTwMZzE4BB0wCEM5LAxnMSQEHSwIQ/4LPTAxl/4HPVgYygFYDGc1VAQdTAhD/gM9OBCHNSwIQhM5HBjL/gs9MCEMAAoDNTAIQ/8soBjEvBjH/yyYGMS0GMf/LIwYxKgYx/8soBjEjBjH/yysGMSYGMf8oDGT/yzQCEDsCEEACEEMCEEACEDsCEP/LMgIQOQIQPgIQQgIQPgIQOQIQ/8svAhA2AhA7AhA/AhA7AhA2AhD/yzQCEDsCEEMCEC8CEDYCEDsCEP/LNwIQOwIQPgIQQwIQPgIQOwIQ/8s0AhA7AhBAAhChQwYy/0wGM8pHBjP/isk0BjOLykcGM/+KyTcGM4vKRwYz/wAGAATKTAII/08EGcpRAgjLUwMRyVUBBVMCCP9RBBnKTgIIy0oDEclMAQVOAgj/TwQZykwCCMtMAxHJSwEFTAII/04EGcpLAgjLRwQZykwCCP9PAxHJTgEFTAIIy0sDEclJAQVLAgj/TAYqAAb/VgYqy1YDEclVAQVTAgj/TgQZyksCCMtHBir/TAYqAATKTAII/4jJKAwM/4jJJgwM/4jJIwwM/4jJKwwM/4jJKAYMIwYM/wAGosdABjL/AAaixzsGMv8ABsdAAhBHAhBMAhD/ykwGM8hHBjP/","midnight":"Qk0BAQUAAAAQEgIFFgDuAEYBAAgFCwAC/wQBA/8FBhv/KQcb/ykIIP8pCRv/KQob/ykLIf8pChv/KQwe/ysGGyMqBxskKgggIyoJGyMrChsjKgshJSoKGyMqDB4nKwAC/wQBA/8FDRv/KQ4b/ykPG/8pEB//KREb/ykSG/8pExv/KRQf/ysNGyMqDhv/Kg8bIyoQHygrERsjKhIb/yoTGyMqFB8oKwAC/wQBA/8FFRv/KRYc/ykXHf8pGB7/KRUb/ykWHP8pGSL/KRob/ysVGyMqFhwlKhcdJioYHicrFRsjKhYcJSoZIiMqGhsjK1IBVQFxAXgBjAGhAcAB1wHuAQUCHwI2AlACcAKKAqECvgLeAvgCDwMsA0ADVQNqA38DmQOxA9ED6wMFBB8EOQRTBG0EhwShBKwEtwTCBM0E2ATjBAsFQQUAAAMHAwAEBwMIBQkAEP8ACM1AAQQ+AQRAAQRCAQRDAQRCAQRDAQRFAQT/zSgIJgAI/80oBBEoBBEoAgcoAgcoAgcoAgf/is40BBSMykwEFIrONAQUjMpMBBT/is40BBSNyygEFCgCCigCCswoAQUoAQXNKAEFKAEF/89MBBLNSgIITAIIz04EEs1MAghOAgj/z08EEs1RAghPAgjPSAQSzU4CCE4CCP/PTAQSzUwCCEwCCM9KBBLNSAIISgII/4LPTAgmgM1MAQRKAQRMAQROAQRPAglTAgn/z1MEEs1PAghOAgjPTAQSzUoCCEwCCP/PTgIIzUwCCEoCCEgCCM9HBBLNTAIITwII/4TPTggmgM1OAQRMAQROAQRPAQRRAQRPAQROAQRKAQT/z0ACCM1CAghDAghFAgjPRwIIzUMCCEcEEv/PRgIIzUICCEYEEs9FAgjNQQIIRQQS/89AAgjNQgIIQwIIRQIIz0cCCM1DAghHAghMAgj/z0oCCM1HAghDAghHAgjPSgIIzUoBBEcBBEoCCUcCCf/PTAIIzU4CCE8CCFECCM9TAgjNTwIIUwQS/89SAgjNTgIIUgQSz1ECCM1NAghRBBL/z0wCCM1OAghPAghRAgjPUwIIzU8CCFMCCFgCCP/PVgIIzVMCCE8CCFMCCITPVggm/89PBBLNUQIIz1MEEs1UAgjPUwQS/89RBBLNTgIIz0oEEs1MAgjPTgQS/89PBBLNTAIIz0wEEs1KAgjPTAQS/89OBBLNSgIIz0cEEs1HAQRIAQRKAglMAgn/z08EEs1OAgjPTAQSzUoCCM9IAghKAgj/gs9MCCaAzUwBBE4BBE8BBFEBBFMBBFEBBE8BBEoBBP/NKAIIKAIINAIIKAIIKAIINAIIKAIINAII/80mAggmAggyAggmAggmAggyAggmAggyAgj/zSQCCCQCCDACCCQCCCQCCDACCCQCCDACCP/NIwIIIwIILwIIIwIIIwIILwIIIwIILwII/80rAggrAgg3AggrAggrAgg3AggmAggrAgj/zSgCCCgCCDQCCCgCCCYCCDICCCYCCDICCP/NJgIIJgIIMgIIJgIIIwIILwIIMgIIJgII/80oAggoAgg0AggoAggkAggwAggmAggyAgj/oUAGG0AGG0AEEf+iQAYbQAYbQAQR/6M+Bhs+Bhs+BBH/pEAGG0AGG0AEEf+hOwYbOwYbOwQR/6U+Bhs+Bhs+BBH/jSgCCozKTAIKi81MAgqMykwCCo3MKAIKjMpMAgqLzUcCCozKTAIK/43OKAIKjMtMAQVMAQWLzkwCCozLTAEFTAEFjc4oAgqMy0wBBY0oAQWLzkcCCozLTAEFTAEF/43OKAIKjMtMAQVMAQWLzkwCCozLTAEFTAEFjc0oAQWOKAEFjc4vAQUvAQUoAQWOKAEFjS8BBS8BBf8=","eattract":"Qk0BAQcAAAAQCAAAFgA2AFYABQgFCwAICw4BCQwOAggLDgMKDQ4ECAsOBQkMDgYICw8HCf8OWABjAG4AeQCBAIkAlACaAKkArgCzALgAxwDWAOUA7gAAAE8IL8pOBBNPBBP/UQgvyk8EE1EEE/9TCC/KVAQTUwQT/0wIL8pRCC//Twgvyk8IL/9OCC/KTAQTTgQT/08ILwAI/8pTBBNRBBPJTwQTSgQT/8grEGf/yCYQZ//IJBBn/wACxz4CDUMCDUcCDQAI/wACxz4CDUUCDUgCDQAI/wACx0ACDUMCDUgCDQAI/8lMCDjHRwg4/4rLNwg4i8dHCDj/","sjob":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBGAFcAZABxAH0AjQChAAAABQkKAAQHAAjOUwIHUQIHTwIHSgIH/89KAgdRAgdTAgeBTwYbAAT/zSsEEgAEKwQSJgQS/80mBBImAggrBhwABP+hyz4IJz4EEz4EE/+iPgQToz4CCaHPPgYdAAT/is83CCiMzEwCCkcCCkwCCkcCCv+MTAIKRwIKTAIKis83Bh6LykcEFP8=","sruns":"Qk0BAQYAAAAgAQABFgAaACIAAAgFCwABAgMqAHIAlgCzAAAABQkEBwMIQwIKQwEERwEEzUMBBEcBBEoBBEcBBM5DAQRHAQRKAQRPAQTPUwEEVgEEWwEEXwEEVgIJUwIJVgIJgVsEFYBTAglRAglPAgn/AAjOKwIKAAIrAgorAgorAgomAgorAgowBBYmAgomAgorAgr/AAihPgQXos5DBBehzz4GI6NABBeiPgQXoT4CC/+NzSgCDIxMAgyNKAIMjEwCDI3OKAIMKAIMKAEGKAEGKAEGKAEGis83BBiNzCgCDIrPNwQYPgIMjcwoAgyKzzcCDP8=","smissed":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEEASABSAAAAAwcHAM5YAglWAglTAQNRAQNPAQNMAQOCzUAILf8ACM0oCC3/octACC+iNAgv/0wCDEcCDEwCDAACis80CDD/","sover":"Qk0BAQUAAAAQBAABFgAmAEQAAAgFCwAECP8BBQkMAgYKDQMHCw5OAFoAcQB8AIMAjwCXAJ8ApgC0AL4AyADOAN4A5wAAAAUJCgAIAAQHzk8ECwAEUQQLAAT/zlMEEM1UAgZTAgbOTAQQzFECBlECBv+BzU8II4PMTggj/4VPCB8ACP/NKwQLAAQmBAsABP/LKwgkLQgk/8smCCQmCCT/yysIHwAI/6HNPgQTAASiPgQTAAT/ocs+CCejQAgn/6HLPggnoj4IJ/+kyjcQT/9MBBTKRwQUzEwEFMpHBBT/y0wIKMlHCCj/is43CCiLyUcIKP8=","sbest":"Qk0BAQUAAAAQAgABFgAeAC4AAAgFCwACBAYBAwUHNgBoAIoAmACoALEAwQDWAAAABQkEBwoAz1sCCc1aAQRYAQRWAQRUAQRTAQRRAQTPWwEEzVoBBFgBBFYBBFQBBFMBBFEBBE8BBP/PWgEEzVsBBFYBBFgBBFMBBFQBBE8BBFEBBIHPWwYdAAL/zSsEEiYEEisEEiYEEv/NJgQSJgIIJgIIKwYcAAL/ocs+CCc+CCf/oj4EE6M+BBOhzz4GHQAC/4rONwQUjcooBBSKzj4EFI3KKAQU/43KKAIKKAIKKAEFKAEFKAEFKAEFis83CCj/","slost":"Qk0BAQYAAAAQAQABFgAaACIAAAgFCwABAgMoAEAATABaAAAABQAEAM5TAgpRAQTNTwIKzEwDD8tKAw/KQwUV/8srBBQABAACKwYg/6HKPgQXAAQAAqI3BiP/zUwCDEcCDMxMAxLLRwMSykwGJP8=","stilt":"Qk0BAQYAAAAQAQAAFgAaACIAAAgFCwABAgMmADcARgBQAAAABgwACAAByzsCCTQBAwACLwIJ/84oBBUAAi4CCQACKAYh/wACoc80BiMACP+NzygBBgABKAEGAAHOLwEGAAEoAQYoAQYAAY7NKAEGAAHMKAEGAALLKAEGAAH/","sback0":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAGoAigAAAIfPTwQehk4BBUwBBodOAg2GTwEGTwEFh08CDoZRAQVRAQWHTAIOhlMBBVQBBodTAg2GUQEGTwEFh1ECDoZPAQVOAQWHTwQf/8grBB4mAg4mAg0rBB8tBB4rAg4rAg0mBB8mAg0rBB//AAGMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLRwEIjEwBCYtMAQiMRwEIi0cBCYxMAQiLTAEIjEcBCYtHAQiMTAEIi0wBCYxHAQiLzkwCEf8=","sback1":"Qk0BAwgICQAeAQAAFgAaACAABgkFCwAB/wIiAHoAkQAAAIfPSgINhkcBBkMBBUcBBUoBBkwBBUcBBUMBBkcBBUUBBUMBBkIBBUABBYdFAg6GQQEFRQEGh0YCDYZCAQZGAQWHRwIOhkMBBUcBBUUBBkMBBUIBBUABBv/IKwYvKAYvKAINKAQfKAINKAQfKAYv/wABjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi0cBCIxMAQmLTAEIjEcBCItHAQmMTAEIi0wBCIxHAQmLRwEIjEwBCItMAQmMRwEIi85MAhH/","sback2":"Qk0BBAQEBAU8AQAAFgAaACAABgkFCwAB/wIiAG4AiwAAAIfPTAYWhksCBodLBA6GTAIFh08EDoZTAgZVAgVTAgZRAgWHTwQOhk4CBkwCBUoCBk4CBYdRBA6GUwIGVQIFUwIGUQIFh08EDkwGF//IKAYWIwYXKAYWKAYXKAYWJgYXJgYWKAYXKAww/0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi0wEEYxHAgmLRwQRjEwCCItMBBGMRwIJi0cEEYxMAgiLTAQRjEcCCYtHBBGMTAIIi85MBhr/"}},"sound":{"events":{"LAUNCH":{"fx":6,"fam":null,"does":"-"},"RAIL":{"fx":27,"fam":null,"does":"-"},"ROLLBACK":{"fx":29,"fam":null,"does":"-"},"TRAP":{"fx":30,"fam":0,"does":"-"},"HOME":{"fx":32,"fam":null,"does":"-"},"UP":{"fx":33,"fam":null,"does":"-"},"ROUND":{"fx":34,"fam":null,"does":"-"},"POINTS":{"fx":26,"fam":null,"does":"-"},"LEVER":{"fx":22,"fam":0,"does":"-"},"HUNT":{"fx":35,"fam":1,"does":"-"},"KEY":{"fx":16,"fam":0,"does":"-"},"CUP":{"fx":11,"fam":0,"does":"-"},"BOB":{"fx":14,"fam":null,"does":"-"},"STRIKE":{"fx":25,"fam":null,"does":"-"},"WHEEL":{"fx":9,"fam":0,"does":"-"},"VANE":{"fx":41,"fam":null,"does":"-"},"SPIN":{"fx":15,"fam":null,"does":"-"},"HOOT":{"fx":42,"fam":null,"does":"-"},"MOUSE":{"fx":43,"fam":0,"does":"-"},"LATCHED":{"fx":47,"fam":null,"does":"-"},"UNLATCHED":{"fx":48,"fam":null,"does":"-"},"MICE":{"fx":46,"fam":null,"does":"-"},"UNDER":{"fx":49,"fam":null,"does":"-"},"POPUP":{"fx":50,"fam":null,"does":"-"},"GRAB":{"fx":53,"fam":null,"does":"stop"},"PICK":{"fx":54,"fam":0,"does":"-"},"SONG":{"fx":57,"fam":null,"does":"song"},"SONGEND":{"fx":58,"fam":null,"does":"under"},"JOB":{"fx":null,"fam":null,"does":"sting=sjob"},"CUCKOO":{"fx":51,"fam":null,"does":"-"},"BIRD":{"fx":52,"fam":null,"does":"-"},"MIDNIGHT":{"fx":null,"fam":null,"does":"cut=midnight"},"STROKE":{"fx":59,"fam":1,"does":"-"},"RUNS":{"fx":null,"fam":null,"does":"cut=clock+,sting=sruns"},"MISSED":{"fx":null,"fam":null,"does":"cut=clock+,sting=smissed"},"SLIP":{"fx":40,"fam":null,"does":"-"},"CAUGHT":{"fx":72,"fam":1,"does":"-"},"SPRING":{"fx":74,"fam":null,"does":"-"},"TURNBACK":{"fx":null,"fam":null,"does":"sting=sback0+"},"FORWARD":{"fx":76,"fam":null,"does":"-"},"SAVED":{"fx":75,"fam":null,"does":"-"},"OUTLANE":{"fx":71,"fam":null,"does":"-"},"NUDGE":{"fx":77,"fam":null,"does":"-"},"TILTWARN":{"fx":78,"fam":null,"does":"-"},"TILT":{"fx":79,"fam":null,"does":"sting=stilt"},"LOST":{"fx":null,"fam":null,"does":"sting=slost"},"GAMEOVER":{"fx":null,"fam":null,"does":"cut=eattract,sting=sover"},"SERVE":{"fx":8,"fam":null,"does":"-"},"FLIP":{"fx":null,"fam":null,"does":"-"},"HEAD":{"fx":null,"fam":null,"does":"-"},"TARGET":{"fx":null,"fam":null,"does":"-"},"DRAIN":{"fx":null,"fam":null,"does":"-"},"KEY_LEFT":{"fx":0,"fam":null,"does":"-"},"KEY_LEFT_TOP":{"fx":2,"fam":null,"does":"-"},"KEY_RIGHT":{"fx":1,"fam":null,"does":"-"},"KEY_RIGHT_CLAW":{"fx":3,"fam":null,"does":"-"},"KEY_UP":{"fx":4,"fam":null,"does":"-"},"WINDING":{"fx":5,"fam":null,"does":"-"},"RAIL_JOINT":{"fx":28,"fam":null,"does":"-"},"FIRST_LAUNCH":{"fx":7,"fam":null,"does":"-"}},"sfx":["flipl","flipr","fliptop","flipclaw","flipup","wind","launch","stopped","serve","wheel0","wheel1","cup0","cup1","cup2","bob","spin","key0","key1","key2","key3","key4","key5","lever0","lever1","lever2","strike","points","rail","railjoint","rollback","trap0","trap1","home","up","round","hunt1","hunt2","hunt3","hunt4","hunt5","slip","vane","hoot","mouse0","mouse1","mouse2","mice","latched","unlatched","under","popup","cuckoo","bird","grab","pick0","pick1","pick2","throw","songend","stroke1","stroke2","stroke3","stroke4","stroke5","stroke6","stroke7","stroke8","stroke9","stroke10","stroke11","stroke12","outlane","caught1","caught2","spring","saved","forward","nudge","tiltwarn","tilt"],"prio":[1,1,1,1,1,2,4,4,4,3,3,3,3,3,3,3,3,3,3,3,3,3,5,5,5,5,3,4,1,4,5,5,5,5,5,5,5,5,5,5,4,3,5,5,5,5,3,6,4,5,5,6,6,6,6,6,6,5,3,6,6,6,6,6,6,6,6,6,6,6,6,5,6,6,6,6,6,2,6,7]},"show":{"chunk":"AQcFBAEKBg8QERITAQADAAcADwAfAB4AHAAYABAAAAAGBAAGBxQVFhkYFwEAAgAEAAgAEAAgAAMIAgQCAAECAQACAAQAAgADCAMEAwMEBQEAAgAEAAIAAwgGAwQJCgsBAAIABAADEAEDAQYHCAEAAgAEAAMIBwMFDg0MAQACAAQAhw==","lamps":[["levers",0],["levers",1],["levers",2],["dest",0],["dest",1],["dest",2],["wish",0],["wish",1],["wish",2],["songs",0],["songs",1],["songs",2],["back",0],["back",1],["back",2],["jobs",0],["jobs",1],["jobs",2],["jobs",3],["jobs",4],["keys",0],["keys",1],["keys",2],["keys",3],["keys",4],["keys",5]],"pages":["atitle","atplay","open1","open2","open3","high","athelp"],"legs":6,"wait":12,"speed":2,"hold":18,"page":105},"help":{"chunk":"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","rows":[9,20],"font":"AAAAAAAAAAAAMDAwMAAwAABsbAAAAAAAAGz8bPxsAAAwfPB4PPgwAADEyBAgTIwAAHDYcOzYdgAAMDAAAAAAABwwMDAwMBwAOAwMDAwMOAAAKBB8ECgAAAAAMDD8MDAAAAAAAAAwMGAAAAAAeAAAAAAAAAAAMDAAAAwYGDBgwAAAcNjY2NhwAAAwcDAwMHgAAHDYGDBg+AAA8BhwGNhwAAAYOFjY+BgAAPjA8BjYcAAAOGDw2NhwAAD4GDAwYGAAAHDYcNjYcAAAcNjYeDDgAAAAMDAAMDAAAAAwMAAwMGAAABhgwGAYAAAAAHgAeAAAAABgGAwYYAAAeMwYMAAwAAB4zNzcwHgAAHjMzPzMzAAA+Mz4zMz4AAB4zMDAzHgAAPjMzMzM+AAA/MD4wMD8AAD8wPjAwMAAAHjMwNzMeAAAzMz8zMzMAAD8MDAwMPwAABwMDAzMeAAAzNjw8NjMAADAwMDAwPwAAMbu1sbGxgAAzOzs3NzMAAB4zMzMzHgAAPjMzPjAwAAAeMzMzNx4HAD4zMz42MwAAHjMcBzMeAAA/DAwMDAwAADMzMzMzHgAAMzMzMx4MAAAxsbW1tZsAADMzHh4zMwAAMzMeDAwMAAA/AwYMGD8ADwwMDAwMDwAAMBgYDAYDAA8DAwMDAw8AAAweMwAAAAAAAAAAAAAAP8AYDAAAAAAAAAA+Ax8zHwAwMD4zMzM+AAAAHjMwMx4AAwMfMzMzHwAAAB4zPzAeAA4YPhgYGBgAAAAfMzMfAx4wMD4zMzMzAAwADAwMDAwABgAGBgYGBhwwMDM2PDYzAAwMDAwMDAwAAAA/tbW1tYAAAD4zMzMzAAAAHjMzMx4AAAA+MzMzPjAAAB8zMzMfAwAANzgwMDAAAAAfMB4DPgAAGD4YGBgOAAAAMzMzMx8AAAAzMzMeDAAAADGxtbWbAAAAMx4MHjMAAAAzMzMfAxwAAD8GDBg/AAcMDBgMDAcADAwMDAwMDAA4DAwGDAw4AAAAABmzAAAAA=="}});
