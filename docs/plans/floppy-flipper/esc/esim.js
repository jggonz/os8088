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
