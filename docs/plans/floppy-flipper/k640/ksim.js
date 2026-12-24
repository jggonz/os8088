/* 640K's model, in JavaScript: KSim over ../sim/ffsim.js, as ksim.py is over ../sim/ffsim.py.
 *
 * ksim.py IS THE REFERENCE. This is its port, line for line, in the same order and under the same names, and
 * it is checked, not trusted:   python3 ktrace.py && node ktrace.js
 *
 * In a page: load ../sim/ffsim.js, then this. table = k640.table.json with table.data[name] a Uint8Array;
 * K = ksim.build_constants(rate, table); TAB = ffsim.tables(). No float and no divide is in the model.
 */
(function (root) {
  "use strict";
  var FF = typeof module !== "undefined" && module.exports ? require("../sim/ffsim.js").FFSim : root.FFSim;
  var K_LEFT = 1, K_RIGHT = 2, K_PLUNGE = 4, K_NL = 8, K_NR = 16, K_NU = 32;
  var ST_PLAY = 0, ST_WAIT = 1, ST_CARRY = 2, ST_DRAINED = 3, ST_OVER = 4, ST_BUS = 5, ST_DRIVE = 6, ST_FREEZE = 7;
  var CL_NONE = 0, CL_POST = 1, CL_SIGNAL = 2, CL_VIDEO = 3, CL_DISK = 4, CL_HALT = 5, CL_MEMFULL = 6, CL_PARITY = 7,
    CL_BOOT = 8, CL_GAMEOVER = 9;
  var CLIP_NAMES = ["", "post", "signal", "video", "disk", "halt", "memfull", "parity", "boot", "gameover"];
  var VIDEO = 0, SOUND = 1, MEMORY = 2, DISK = 3, TURBO = 4;
  var CARD_NAMES = ["VIDEO", "SOUND", "MEMORY", "DISK", "TURBO"];
  var DEBUG = 1, MEMTEST = 2, BENCHMARK = 3, RECALC = 4, SAVER = 5, BOOTED = 6;
  var PROGRAM_NAMES = ["", "DEBUG", "MEMTEST", "BENCHMARK", "RECALC", "SCREEN SAVER", "BOOT"];
  var ALL_CHIPS = 0xFFFFFF;
  var B = FF.EV;
  var EV = {CAP: B.BUMPER, SLING: B.SLING, PANEL: B.STANDUP, CHIP: B.DROP, INLANE: B.INLANE, OUTLANE: B.OUTLANE,
    SWITCH: B.KICKBACK, DRAIN: B.DRAIN, LAUNCH: B.LAUNCH, FLIP: B.FLIP, NUDGE: B.NUDGE, SERVE: B.SERVE,
    GAMEOVER: B.OVER, SAVED: B.SAVED, TILT: B.TILT, BALLEND: B.BALL_END,
    ONBUS: 40, OFFBUS: 41, SLOT: 42, CARD: 43, CARDFULL: 44, BANK: 45, MEMFULL: 46, PCHIT: 47, PC: 48, HALT: 49,
    SPEAKER: 50, DISK: 51, PROGRAM: 52, PROGEND: 53, BOOT: 54, BUG: 55, SWITCHLIT: 56, SLIDE: 57, TURBOON: 58,
    TURBOOFF: 59, HOT: 60, EXTRA: 61, FAN: 62, DRIVESHUT: 63, ROOF: 64, TILTWARN: 65, RECALC: 66, PART: 67, NEEDPARTS: 68};
  var EV_NAMES = {};
  Object.keys(EV).forEach(function (k) { EV_NAMES[EV[k]] = k; });
  var PARTS_MAX = 9, LIT_ORDER = [VIDEO, SOUND, DISK, TURBO, MEMORY], NOLIT = 7;
  var PC_PTS = [100, 500, 2000, 8000, 20000], PC_BENCH = [1000, 2000, 5000, 10000, 25000];

  function r14(v) { return (v + 8192) >> 14; }
  function r8(v) { return (v + 128) >> 8; }
  function shr(v, n) { return v >= 0 ? v >> n : -((-v) >> n); }
  function l6(y) { return Math.floor(((y >> 2) * 54613) / 65536); }

  function KSim(table, K, TAB) {
    var t = table, D = t.data, i, p;
    this.T = t;
    this.K = K;
    this.SIN = TAB.SIN;
    this.ATAN = TAB.ATAN;
    this.COS = new Array(1024);
    for (i = 0; i < 1024; i++) this.COS[i] = this.SIN[(i + 256) & 1023];
    this.COLS = t.cols; this.ROWS = t.rows;
    this.CSH = 9; this.RSH = 7;
    this.MAP0 = D.map0; this.REGS = D.regions;
    this.NORMX = t.normals.map(function (n) { return n[0]; });
    this.NORMY = t.normals.map(function (n) { return n[1]; });
    this.R = t.regions;
    this.DROPS = [];
    for (i = 0; i < t.patches.length; i++) {
      p = t.patches[i];
      var rec = [p.cx0, p.cy0, p.cw, p.ch, D[p.blob]];
      if (p.kind === "gate") this.GATE = rec; else this.DROPS.push(rec);
    }
    var b = t.bank;
    this.BANK = [b.cx0, b.cy0, b.cx0 + b.cw, b.cy0 + b.ch];
    this.BCOL = b.col; this.BROW = b.row;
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
    this.reset();
  }

  var P = KSim.prototype = Object.create(FF.Sim.prototype);
  P.constructor = KSim;

  // ------------------------------------------------------------ state ---
  P.reset = function () {
    this.t = 0;
    this.x = this.T.wait[0]; this.y = this.T.wait[1];
    this.vx = this.vy = 0;
    this.level = 0;
    this.state = ST_DRAINED;
    this.timer = 1;
    this.clip = 0;
    this.leg = this.legn = 0;
    this.path = 0;
    this.bus_d = 1;
    this.turns = 0;
    this.bus_lock = 0;
    this.from_play = 0;
    this.gate = 0;
    this.drops = ALL_CHIPS;
    this.drop_t = 0;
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
    this.hitdrop = -1;
    this.reverts = 0;
    this.ev = [];
    this.pch = this.pcv = 0;
    this.pcup = 0;
    this.bug_i = 0;
    this.bug_on = 1;
    this.bug_t = this.K.BUG_T;
    this.turbo = 0;
    this.heat = 0;
    this.hot = 0;
    // the rules' state
    this.score = 0;
    this.ball = 1;
    this.balls = 3; // a game's (the options: FLIPPER-SPEC 95.5)
    this.cards = [0, 0, 0, 0, 0];
    this.parts = 0;
    this.lit = NOLIT;
    this.bugn = 0;
    this.chipn = 0;
    this.kb = 0;
    this.found = 0;
    this.fulls = 0;
    this.xlit = 0;
    this.extra = 0;
    this.mode = 0;
    this.mode_t = 0;
    this.next_mode = 1;
    this.dlit = 0;
    this.progs = 0;
    this.debug_n = 0;
    this.recalc = 0;
    this.pc_best = 0;
    this.kickback = 1;
    this.save_t = 0;
    this.saved = 0;
    this.fresh = 1;
    this.tilt_m = 0;
    this.tilted = 0;
    this.last_bonus = 0;
    this.bonus_hold = 0;
    this.clean = 0; // RETRY (a table that has it): this fall, neither bottom flipper has touched the ball
  };

  P.steps_a_frame = function () { return this.turbo ? this.K.STEPS_TURBO : this.K.STEPS; };

  // ----------------------------------------------------------- lookups --
  P.cell = function (level, x, y) {
    var cx = x >> 9, row = l6(y) >> 7, c, g, b, i, j, k, n, dx, dy;
    if (cx < 0 || cx >= this.COLS || row < 0) return 0x40 | 16;
    if (row >= this.ROWS) row = this.ROWS - 1;
    c = this.MAP0[row * this.COLS + cx];
    if (c) return c;
    if (this.gate === 0) {
      g = this.GATE;
      if (cx < g[0] + g[2] && row >= g[1] && row < g[1] + g[3] && cx >= g[0]) return g[4][(row - g[1]) * g[2] + (cx - g[0])];
    }
    if (this.drops) {
      b = this.BANK;
      if (row >= b[1] && row < b[3] && cx < b[2] && cx >= b[0]) {
        j = this.BROW[row - b[1]];
        while (j >= 0) {
          i = this.BCOL[cx - b[0]];
          n = 2;
          while (n && i >= 0) {
            k = (j << 3) + i;
            if (this.drops & (1 << k)) {
              g = this.DROPS[k];
              dx = cx - g[0];
              dy = row - g[1];
              if (dx < g[2] && dy < g[3]) {
                c = g[4][dy * g[2] + dx];
                if (c) { this.hitdrop = k; return c; }
              }
            }
            i -= 1;
            n -= 1;
          }
          j -= 1;
        }
      }
    }
    return 0;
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
  P.serve = function () {
    this.x = this.T.wait[0]; this.y = this.T.wait[1];
    this.vx = this.vy = 0;
    this.state = ST_WAIT;
    this.clip = 0;
    this.bus_lock = 0;
    this.reg = 0;
    this.band = 0;
    this.fside = [0, 0, 0, 0];
    this.bonus_hold = 0;
    this.emit(EV.SERVE);
  };

  P.carry = function (path) {
    this.path = path;
    this.leg = 0;
    this.legn = (path ? this.K.LOAD_LEGS : this.K.LAUNCH_LEGS)[0][0];
    this.state = ST_CARRY;
    this.vx = this.vy = 0;
  };

  P.onto_bus = function (d) {
    this.y = this.T.bus.y;
    this.vx = this.vy = 0;
    this.state = ST_BUS;
    this.bus_d = d;
    this.turns = 0;
    this.reg = this.R.BUS;
    this.band = 0;
    this.fside = [0, 0, 0, 0];
    this.clip = this.bus_lock ? CL_VIDEO : CL_NONE;
    this.emit(EV.ONBUS, this.from_play);
  };

  P.freeze = function (steps, clip) {
    if (this.state === ST_FREEZE && this.timer >= steps) return;
    this.state = ST_FREEZE;
    this.timer = steps;
    this.clip = clip;
  };

  P.held = function (keys) {
    var K = this.K, T = this.T, st = this.state, press = keys & ~this.lastkeys, b, i, L, g, p;
    if (st === ST_BUS) {
      b = T.bus;
      if (this.bus_lock) {
        this.bus_lock -= 1;
        if (this.bus_lock === 0) this.clip = CL_NONE;
      }
      if (this.bus_d > 0) {
        this.x += K.BUS_V;
        if (this.x >= b.x1) { this.x = b.x1; this.bus_d = -1; this.turns += 1; }
      } else {
        this.x -= K.BUS_V;
        if (this.x <= b.x0) { this.x = b.x0; this.bus_d = 1; this.turns += 1; }
      }
      if (this.bus_lock === 0 && ((press & (K_LEFT | K_RIGHT)) || this.turns >= K.BUS_TURNS)) {
        i = 0;
        while (i < 4 && this.x > T.slots[i] + 4096) i += 1;
        this.x = T.slots[i];
        this.y = T.drop_y;
        this.vy = K.DROP_V;
        this.state = ST_PLAY;
        this.reg = 0;
        this.emit(EV.OFFBUS);
        this.emit(EV.SLOT, i);
      }
      return;
    }
    if (st === ST_CARRY) {
      L = this.path ? K.LOAD_LEGS : K.LAUNCH_LEGS;
      g = L[this.leg];
      this.legn -= 1;
      if (this.legn) { this.x += g[1]; this.y += g[2]; return; }
      this.leg += 1;
      p = (this.path ? T.load : T.launch)[this.leg];
      this.x = p[0]; this.y = p[1];
      if (this.leg < L.length) { this.legn = L[this.leg][0]; return; }
      this.from_play = 0;
      this.onto_bus(this.path ? 1 : -1);
      return;
    }
    if (st === ST_WAIT) {
      if (press & (K_LEFT | K_RIGHT | K_PLUNGE)) {
        this.clip = this.ball === 1 && this.saved === 0 ? CL_POST : CL_SIGNAL;
        this.carry(0);
        this.emit(EV.LAUNCH);
      }
      return;
    }
    this.timer -= 1;
    if (this.bonus_hold && this.timer < this.bonus_hold && (press & (K_LEFT | K_RIGHT | K_PLUNGE))) this.timer = 0;
    if (this.timer > 0) return;
    if (st === ST_FREEZE) {
      this.state = ST_PLAY;
      this.clip = CL_NONE;
    } else if (st === ST_DRIVE) {
      this.clip = CL_NONE;
      this.carry(1);
    } else {
      this.serve();
    }
  };

  // ------------------------------------------------- the moving things --
  P.pc_move = function () {
    var K = this.K, h, top, s, k, v;
    this.pcv -= K.G;
    h = this.pch + this.pcv;
    top = this.T.pc.top;
    if (h >= top) { h = top; this.pcv = 0; }
    if (this.pcup && this.pcv <= 0) {
      this.pcup = 0;
      s = K.PC_STEP;
      k = 0;
      while (k < 4 && h >= s[k]) k += 1;
      this.emit(EV.PC, k);
    }
    if (h <= 0) {
      h = 0;
      v = shr(this.pcv, 2);
      this.pcv = -v > K.REST_V ? -v : 0;
    }
    this.pch = h;
  };

  P.pc_hit = function () {
    var K = this.K, C = this.T.pc, dx = this.x - C.x, dy = this.y - (C.y - this.pch), r = C.r, n, nx, ny, vn, j, b, s, w, d;
    if (dx <= -r || dx >= r || dy <= -r || dy >= r || dx * dx + dy * dy >= r * r) return 0;
    n = this.dir64(dx, dy);
    nx = this.NORMX[n];
    ny = this.NORMY[n];
    vn = r14(this.vx * nx + (this.vy + this.pcv) * ny);
    if (vn < 0) {
      j = r8(vn * (256 + K.E_PC));
      b = r8(j * K.PC_BALL);
      this.vx -= r14(b * nx);
      this.vy -= r14(b * ny);
      if (ny > 0) {
        s = (-r14(j * ny) * K.PC_S) >> 14;
        w = K.PC_LIFT[s < 12 ? s : 12];
        if (w > this.pcv) this.pcv = w;
        if (-vn >= K.KICK_MIN) {
          this.pcup = 1;
          this.emit(EV.PCHIT);
        }
      }
    }
    d = r - r14(dx * nx + dy * ny);
    if (d > 0) {
      this.x += r14(d * nx);
      this.y += r14(d * ny);
    }
    return 1;
  };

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

  // ---------------------------------------------------------- the ball --
  P.chip_soft = function () {
    var k = this.hitdrop;
    if (k >= 0 && this.drops & (1 << k)) {
      this.drops &= ~(1 << k);
      this.emit(EV.CHIP, k);
    }
  };

  P.ball_step = function (keys) {
    var K = this.K, R = this.R, T = this.T, x0 = this.x, y0 = this.y, r = this.reg, m, y, b, s, was, q;
    if (r < R.FORCE) {
      this.vy += K.G;
    } else if (r <= R.SLOT) {
      this.vy += this.vy < 0 ? K.G_LANE : K.G;
    } else {
      this.vy += K.G;
      this.vx -= this.turbo ? K.WIND_T : K.WIND;
    }
    this.vx -= shr(this.vx, K.DRAG_SH);
    this.vy -= shr(this.vy, K.DRAG_SH);
    m = this.clamp();
    if (m > K.SUB_V) {
      this.move(this.vx >> 1, this.vy >> 1, 1);
      this.chip_soft();
      this.move(this.vx - (this.vx >> 1), this.vy - (this.vy >> 1), 1);
    } else {
      this.move(this.vx, this.vy, 0);
    }
    this.chip_soft();
    y = this.y;
    if (y >= this.BAND_L) b = 3;
    else if (y >= this.BAND_U[0] && y <= this.BAND_U[1]) b = 1;
    else if (y >= this.BAND_M[0] && y <= this.BAND_M[1]) b = 2;
    else b = 0;
    if (b !== this.band) {
      this.band = b;
      this.fside = [0, 0, 0, 0];
      this.clean = b === 3 && this.vy > 0 ? 1 : 0;
    }
    if (b === 3) {
      m = this.vx; s = this.vy; was = this.x; q = this.y;
      this.flipper_hit(0);
      this.flipper_hit(1);
      if (m !== this.vx || s !== this.vy || was !== this.x || q !== this.y) this.clean = 0;
    } else if (b) {
      this.flipper_hit(b + 1);
    }
    r = this.region(this.x, this.y);
    if (r >= R.PC && r <= R.BUG) {
      if (r === R.PC) {
        this.pc_hit();
      } else if (r === R.SPEAKER) {
        if (this.cards[SOUND]) {
          s = T.speaker;
          if (this.disc_hit(s.x, s.y, s.r, K.E_KICK, K.SPK_V)) this.emit(EV.SPEAKER);
        }
      } else if (this.bug_on) {
        q = T.bug.pos[this.bug_i];
        if (this.disc_hit(q[0], q[1], T.bug.r, K.E_KICK, K.BUG_V)) {
          this.bug_on = 0;
          this.bug_t = this.mode === DEBUG ? K.BUG_BACK >> 1 : K.BUG_BACK;
          this.emit(EV.BUG);
        }
      }
    }
    this.clamp();
    if (this.cell(0, this.x, this.y)) {
      this.x = x0;
      this.y = y0;
      this.reverts += 1;
      if (this.band === 1) this.fside[2] = 0;
    }
    was = this.reg;
    this.reg = r;
    if (r === was && (r <= R.LAST_EDGE || r > R.BUS)) return;
    if (r <= R.LAST_EDGE) {
      if (r === R.INLANE) this.emit(EV.INLANE);
      else if (r === R.OUTLANE) { if (this.vy > 0) this.emit(EV.OUTLANE); }
      else if (r === R.SLIDE) this.emit(EV.SLIDE);
      else if (r === R.ROOF) this.emit(EV.ROOF);
    } else if (r <= R.BUS) {
      if (r === R.DRAIN || (this.tilted && r !== R.SWITCH)) {
        this.state = ST_DRAINED;
        this.timer = K.SERVE_T;
        this.emit(EV.DRAIN);
      } else if (r === R.SWITCH) {
        if (this.kickback && this.vy > 0 && !this.tilted) {
          this.kickback = 0;
          this.x = T.kick.x;
          this.y = T.kick.y;
          this.vx = K.KB_VX;
          this.vy = -K.KB_VY;
          this.emit(EV.SWITCH);
        }
      } else if (r === R.DRIVE) {
        this.x = T.drive.x;
        this.y = T.drive.y;
        this.vx = this.vy = 0;
        this.state = ST_DRIVE;
        this.timer = K.HOLD_DISK;
        this.clip = CL_DISK;
        this.emit(EV.DISK, this.next_mode);
      } else {
        this.from_play = 1;
        this.onto_bus(this.x > 88 * 256 ? -1 : 1);
      }
    } else if (r >= R.GATE1 && r <= R.GATE5 && this.vy < 0) {
      this.emit(EV.SLOT, 8 | (r - R.GATE1));
    }
  };

  // ------------------------------------------------------------ a step --
  P.step = function (keys) {
    var K = this.K, b, cx, row, press;
    this.t += 1;
    this.ev = [];
    this.keys = keys;
    this.flippers_move(keys);
    if (this.state === ST_OVER) { this.lastkeys = keys; return; }
    if (this.nudge_cool) this.nudge_cool -= 1;
    if (this.state !== ST_FREEZE) {
      if (this.pch || this.pcv) this.pc_move();
      this.bug_t -= 1;
      if (this.bug_t === 0) {
        this.bug_t = this.mode === DEBUG ? K.BUG_T >> 1 : K.BUG_T;
        if (this.bug_on) {
          this.bug_i = this.bug_i < 12 ? this.bug_i + 1 : 0;
        } else {
          this.bug_on = 1;
          this.bug_i = 0;
        }
      }
      if (this.drop_t) {
        this.drop_t -= 1;
        if (this.drop_t === 0) {
          b = this.BANK;
          cx = this.x >> 9;
          row = l6(this.y) >> 7;
          if (this.state === ST_PLAY && cx >= b[0] - 2 && row >= b[1] - 2 && cx < b[2] + 2 && row < b[3] + 2) {
            this.drop_t = 1;
          } else {
            this.drops = ALL_CHIPS;
            this.found = 0;
          }
        }
      }
    }
    if (this.state === ST_PLAY) {
      press = keys & ~this.lastkeys;
      if ((press & (K_NL | K_NR | K_NU)) && this.nudge_cool === 0) {
        this.nudge_cool = K.NUDGE_COOL;
        if (press & K_NL) this.vx -= K.NUDGE;
        if (press & K_NR) this.vx += K.NUDGE;
        if (press & K_NU) this.vy -= K.NUDGE;
        this.emit(EV.NUDGE);
      }
      this.ball_step(keys);
    } else {
      this.held(keys);
    }
    krules(this, keys);
    this.lastkeys = keys;
  };

  P.snapshot = function () {
    var c = this.cards;
    return [this.x, this.y, this.vx, this.vy, this.state, this.timer, this.fp[0], this.fp[1], this.fp[2], this.fp[3],
      this.pch, this.pcv, this.bug_i | this.bug_on << 4, this.score, this.drops, this.gate, this.ball,
      this.mode, this.mode_t, c[0] | c[1] << 2 | c[2] << 4 | c[3] << 6 | c[4] << 8, this.lit, this.turbo,
      this.heat, this.clip, this.progs, this.kb, this.found | this.dlit << 5 | this.kickback << 6,
      this.parts | this.bugn << 4];
  };

  // ================================================================== rules ==
  function relight(S) {
    var best = S.parts + 1, k, i, c;
    S.lit = NOLIT;
    for (k = 0; k < 5; k++) {
      i = LIT_ORDER[k];
      c = S.cards[i];
      if (c < 3 && c + 1 < best) {
        best = c + 1;
        S.lit = i;
      }
    }
  }

  function earn(S, n) {
    if (S.parts < PARTS_MAX) {
      S.parts += n;
      if (S.parts > PARTS_MAX) S.parts = PARTS_MAX;
      S.emit(EV.PART, S.parts);
      relight(S);
    }
  }

  function fit(S, i, below) {
    var c = S.cards[i], n;
    if (c === 3) {
      S.emit(EV.CARDFULL, i);
      n = 1000 << below;
    } else if (S.parts <= c) {
      S.emit(EV.NEEDPARTS, i | (c + 1 - S.parts) << 4);
      n = 500;
    } else {
      n = (i === S.lit ? 5000 : 1000) << below;
      S.parts -= c + 1;
      S.cards[i] = c + 1;
      S.emit(EV.CARD, i);
      if (i === DISK) {
        S.gate = 1;
        S.dlit = 1;
      }
      relight(S);
    }
    return S.mode === RECALC ? 5000 << below : n;
  }

  function program(S, n) {
    var K = S.K;
    S.mode = n;
    S.mode_t = n === BOOTED ? K.BOOT_T : K.MODE_T;
    S.debug_n = 0;
    S.recalc = 0;
    S.pc_best = 0;
    if (n === BOOTED) { S.emit(EV.BOOT); return; }
    S.next_mode = n < 5 ? n + 1 : 1;
    if (n === MEMTEST) S.drop_t = 1;
    S.emit(EV.PROGRAM, n);
  }

  function turbo_off(S) {
    S.turbo = 0;
    S.emit(EV.TURBOOFF);
  }

  function krules(S, keys) {
    var K = S.K, add, touch, saver, mul, i, e, code, arg, c, n, b;
    if (S.state === ST_PLAY) {
      if (S.mode_t) {
        S.mode_t -= 1;
        if (S.mode_t === 0) {
          S.emit(EV.PROGEND, S.mode);
          if (S.mode === BOOTED) {
            S.progs = 0;
            S.next_mode = 1;
          } else {
            S.progs |= 1 << (S.mode - 1);
          }
          S.mode = 0;
        }
      }
      if (S.save_t) S.save_t -= 1;
      if (S.turbo) {
        S.heat += K.HEAT_UP[S.cards[TURBO]];
        if (S.heat >= K.HEAT_MAX) {
          S.heat = K.HEAT_MAX;
          S.hot = 1;
          S.emit(EV.HOT);
          turbo_off(S);
        }
      } else if (S.heat) {
        S.heat -= S.hot ? K.HOT_DN[S.cards[TURBO]] : K.HEAT_DN;
        if (S.heat <= 0) {
          S.heat = 0;
          S.hot = 0;
        }
      }
    }
    if (S.tilt_m) S.tilt_m -= 1;
    if ((keys & ~S.lastkeys & K_PLUNGE) && S.cards[TURBO] && !S.tilted && (S.state === ST_PLAY || S.state === ST_BUS)) {
      if (S.turbo) {
        turbo_off(S);
      } else if (!S.hot) {
        S.turbo = 1;
        S.emit(EV.TURBOON);
      }
    }
    if (!S.ev.length) return;
    add = 0;
    touch = 0;
    saver = S.mode === SAVER;
    mul = S.mode === BOOTED ? 10 : 1;
    if (S.turbo) mul += mul;
    i = 0;
    while (i < S.ev.length) {
      e = S.ev[i];
      i += 1;
      code = e >> 8;
      arg = e & 255;
      if (code === EV.FLIP) continue;
      if (code === EV.CHIP) {
        add += S.mode === MEMTEST ? 2000 : 500;
        touch = 1;
        S.found += 1;
        if (S.tilted) continue;
        S.kb += 1;
        S.chipn += 1;
        if (S.chipn === 8) {
          S.chipn = 0;
          S.dlit = 1;
          S.emit(EV.BANK);
          earn(S, 1);
        }
        if (S.drops === 0 && S.drop_t === 0) {
          add += 64000;
          S.drop_t = K.DROP_RESET;
          S.fulls += 1;
          if (S.fulls === 1) S.xlit = 1;
          S.freeze(K.HOLD_MEMFULL, CL_MEMFULL);
          S.emit(EV.MEMFULL);
        }
      } else if (code === EV.CAP) {
        add += 100;
        touch = 1;
      } else if (code === EV.SLING) {
        add += 10;
        touch = 1;
      } else if (code === EV.PANEL) {
        touch = 1;
        if (arg) {
          add += 50;
          S.emit(EV.FAN);
        } else {
          add += 100;
          S.emit(EV.DRIVESHUT);
        }
      } else if (code === EV.SLOT) {
        if (S.tilted) continue;
        c = arg & 7;
        n = S.cards[VIDEO];
        add += fit(S, c, arg >> 3);
        if (S.cards[VIDEO] !== n) {
          if (arg >> 3) S.bus_lock = K.HOLD_VIDEO;
          else S.freeze(K.HOLD_VIDEO, CL_VIDEO);
        }
        if (S.mode === RECALC) {
          S.recalc |= 1 << c;
          b = S.recalc;
          n = (b & 1) + (b >> 1 & 1) + (b >> 2 & 1) + (b >> 3 & 1) + (b >> 4);
          if (n === 3) {
            S.recalc = 0;
            add += 30000;
            S.emit(EV.RECALC);
          }
        }
      } else if (code === EV.ONBUS) {
        if (arg) add += 1000;
      } else if (code === EV.OFFBUS) {
        if (S.fresh) {
          S.fresh = 0;
          S.save_t = S.saved ? 0 : K.SAVE_T;
        }
      } else if (code === EV.PCHIT) {
        touch = 1;
      } else if (code === EV.PC) {
        add += S.mode === BENCHMARK ? PC_BENCH[arg] : PC_PTS[arg];
        if (arg > S.pc_best) S.pc_best = arg;
        if (arg >= 2 && !S.tilted) earn(S, arg === 4 ? 2 : 1);
        if (arg === 4 && !S.tilted) {
          S.emit(EV.HALT);
          if (S.xlit) {
            S.xlit = 0;
            S.extra += 1;
            S.emit(EV.EXTRA);
          }
          if (S.state === ST_PLAY) S.freeze(K.HOLD_HALT, CL_HALT);
        }
      } else if (code === EV.SPEAKER) {
        n = S.cards[SOUND];
        add += n < 2 ? 300 : n === 2 ? 600 : 900;
        touch = 1;
      } else if (code === EV.DISK) {
        add += S.cards[DISK] >= 2 ? 6000 : 3000;
        earn(S, 1);
        if (S.mode === 0 && (S.dlit || S.cards[DISK] === 3)) {
          S.dlit = 0;
          if (S.progs === 31 && S.cards[VIDEO] === 3) {
            S.timer = K.HOLD_BOOT;
            S.clip = CL_BOOT;
            program(S, BOOTED);
          } else {
            program(S, S.next_mode);
          }
        }
      } else if (code === EV.BUG) {
        touch = 1;
        if (S.mode === DEBUG) {
          S.debug_n += 1;
          n = S.debug_n;
          while (n) {
            add += 2000;
            n -= 1;
          }
          add += 8000;
        } else {
          add += 2500;
        }
        S.bugn += 1;
        if (S.bugn >= K.BUG_PART && !S.tilted) {
          S.bugn = 0;
          earn(S, 1);
        }
        if (S.kickback === 0) {
          S.kickback = 1;
          S.emit(EV.SWITCHLIT);
        }
      } else if (code === EV.INLANE || code === EV.SLIDE) {
        add += 100;
      } else if (code === EV.OUTLANE) {
        add += 500;
      } else if (code === EV.NUDGE) {
        S.tilt_m += K.TILT_ADD;
        if (S.tilt_m > K.TILT_MAX) {
          if (!S.tilted) {
            S.tilted = 1;
            if (S.turbo) turbo_off(S);
            S.emit(EV.TILT);
          }
        } else if (S.tilt_m > K.TILT_ADD) {
          S.emit(EV.TILTWARN);
        }
      } else if (code === EV.DRAIN) {
        if (S.turbo) turbo_off(S);
        if (S.mode === BOOTED && !S.tilted) {
          S.emit(EV.SAVED);
        } else if ((S.save_t || S.T.retry && S.clean && !S.saved) && !S.tilted) {
          S.save_t = 0;
          S.saved = 1;
          S.emit(EV.SAVED);
        } else {
          n = S.tilted ? 0 : S.kb * 1600;
          S.last_bonus = n;
          while (S.cards[MEMORY] && n && S.last_bonus < n * (S.cards[MEMORY] + 1)) S.last_bonus += n;
          S.score += S.last_bonus;
          S.timer = K.BONUS_T;
          S.bonus_hold = K.BONUS_T - K.BONUS_MIN;
          if (S.tilted) {
            S.clip = CL_PARITY;
            S.bonus_hold = K.BONUS_T - K.HOLD_PARITY;
          }
          S.kb = 0;
          S.saved = 0;
          S.fresh = 1;
          S.tilted = 0;
          S.tilt_m = 0;
          S.mode = 0;
          S.mode_t = 0;
          S.heat = 0;
          S.hot = 0;
          S.kickback = 1;
          S.emit(EV.BALLEND, S.ball);
          if (S.extra) {
            S.extra -= 1;
          } else if (S.ball === S.balls) {
            S.state = ST_OVER;
            S.clip = CL_GAMEOVER;
            S.emit(EV.GAMEOVER);
          } else {
            S.ball += 1;
          }
          add = 0;
          touch = 0;
        }
      }
      if (saver && touch) {
        add += 1500;
        touch = 0;
      }
    }
    if (add && !S.tilted) {
      S.score += S.hot ? (add * mul) >> 2 : add * mul;        // overheated: a quarter, until the bar is empty
      if (S.score > 9999999) S.score = 9999999;
    }
  }

  root.K640 = {KSim: KSim, krules: krules, EV: EV, EV_NAMES: EV_NAMES, CLIP_NAMES: CLIP_NAMES, CARD_NAMES: CARD_NAMES,
    PROGRAM_NAMES: PROGRAM_NAMES, LIT_ORDER: LIT_ORDER, PARTS_MAX: PARTS_MAX, NOLIT: NOLIT, ST_PLAY: ST_PLAY, ST_WAIT: ST_WAIT, ST_CARRY: ST_CARRY,
    ST_DRAINED: ST_DRAINED, ST_OVER: ST_OVER, ST_BUS: ST_BUS, ST_DRIVE: ST_DRIVE, ST_FREEZE: ST_FREEZE,
    K_LEFT: K_LEFT, K_RIGHT: K_RIGHT, K_PLUNGE: K_PLUNGE, K_NL: K_NL, K_NR: K_NR, K_NU: K_NU};
})(typeof module !== "undefined" && module.exports ? module.exports : this);
