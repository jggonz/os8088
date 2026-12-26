/* Floppy Flipper: the physics model, in JavaScript.
 *
 * ffsim.py IS THE REFERENCE. This file is a line-for-line port of it, kept in
 * the same order and under the same names, and it is CHECKED, not trusted:
 *
 *     python3 make_trace.py && node trace_check.js
 *
 * replays a recorded input script and compares every step with the trace
 * ffsim.py wrote. Change the model in ffsim.py first, then here, then run that.
 *
 * Everything is integer arithmetic on values that fit 32 bits signed, so plain
 * JavaScript numbers are exact; `>>` is an arithmetic shift here as in Python.
 * The one product that passes 2^31 is the line lookup, done with Math.floor.
 * No table is computed here: SIN and ATAN come from ffsim.py with the data, so
 * no float of this machine's is ever in the model.
 */
(function (root) {
  "use strict";

  var K_LEFT = 1, K_RIGHT = 2, K_PLUNGE = 4, K_NL = 8, K_NR = 16, K_NU = 32;
  var ST_PLAY = 0, ST_HOLE = 1, ST_WORM = 2, ST_DRAINED = 3, ST_OVER = 4;
  var MAT_WALL = 1, MAT_RUBBER = 2, MAT_KICK = 3;
  var EV_NAMES = ["", "WALL", "BUMPER", "SLING", "STANDUP", "DROP", "TOPLANE", "SPIN", "ORBIT", "ARCH", "HOLE",
    "WORM", "RAMP_IN", "RAMP_DONE", "RAMP_BACK", "INLANE", "OUTLANE", "KICKBACK", "DRAIN",
    "LAUNCH", "MOON", "FLIP", "FEED", "NUDGE", "EJECT", "SERVE", "LOCK", "MODE", "SINGULARITY",
    "HORIZON", "LANES", "ORBIT_DONE", "OVER", "SAVED", "TILT", "PLUNGE", "SKILL", "MODE_END", "BALL_END", "JACKPOT",
    "FINALE"];
  var EV = {};
  for (var _i = 1; _i < EV_NAMES.length; _i++) EV[EV_NAMES[_i]] = _i;
  var MODE_NAMES = ["", "TIME DILATION", "GRAVITY SHIFT", "LIGHTS OUT", "HAWKING RADIATION", "SPAGHETTIFICATION"];
  var MODE_GOALS = ["", "ALL SHOTS X2", "SHOOT THE HOLE 10000", "RAMP AND ORBITS X5", "BUMPERS 500 AND UP", "TARGETS 2500 EACH"];

  function r14(v) { return (v + 8192) >> 14; }
  function r16(v) { return (v + 32768) >> 16; }
  function r8(v) { return (v + 128) >> 8; }
  function tdiv(a, b) { return a >= 0 ? Math.floor(a / b) : -Math.floor(-a / b); }
  function shr(v, n) { return v >= 0 ? v >> n : -((-v) >> n); }
  /* lines with 6 fraction bits from a true y: floor((y >> 2) * 54613 / 65536) */
  function l6(y) { return Math.floor(((y >> 2) * 54613) / 65536); }

  /* table: the compiled table's JSON, with table.data[name] a Uint8Array.
   * K: ffsim.build_constants(rate). TAB: {SIN: [...1024], ATAN: [...1024]}. */
  function Sim(table, K, TAB) {
    var t = table, D = t.data, i;
    this.T = t;
    this.K = K;
    this.SIN = TAB.SIN;
    this.ATAN = TAB.ATAN;
    this.COS = new Array(1024);
    for (i = 0; i < 1024; i++) this.COS[i] = this.SIN[(i + 256) & 1023];
    this.COLS = t.cols; this.ROWS = t.rows;
    this.CSH = t.cell[0] === 2 ? 9 : 10;
    this.RSH = t.cell[1] === 2 ? 7 : 8;
    this.MAP0 = D.map0; this.MAP1 = D.map1; this.REGS = D.regions;
    this.NORMX = []; this.NORMY = [];
    for (i = 0; i < 64; i++) { this.NORMX.push(t.normals[i][0]); this.NORMY.push(t.normals[i][1]); }
    this.R = t.regions;
    this.GATE = null;
    this.DROPS = [];
    for (i = 0; i < t.patches.length; i++) {
      var p = t.patches[i];
      var rec = [p.cx0, p.cy0, p.cw, p.ch, D[p.blob]];
      if (p.kind === "gate") this.GATE = rec; else this.DROPS.push(rec);
    }
    var b = [1e9, 1e9, -1, -1];
    for (i = 0; i < this.DROPS.length; i++) {
      var q = this.DROPS[i];
      b[0] = Math.min(b[0], q[0]); b[1] = Math.min(b[1], q[1]);
      b[2] = Math.max(b[2], q[0] + q[2]); b[3] = Math.max(b[3], q[1] + q[3]);
    }
    this.BANK = b;
    this.FL = [];
    for (i = 0; i < t.flippers.length; i++) {
      var f = t.flippers[i];
      this.FL.push({px: f.px, py: f.py, len: f.len, rest: f.rest, dir: f.dir, rb: f.rb, rt: f.rt,
        taper: f.taper, tsin: f.tsin, tcos: f.tcos, key: f.key === "L" ? K_LEFT : K_RIGHT, swing: K.SWING[i]});
    }
    for (i = 0; i < this.FL.length; i++) {         // FBOX_FIT's box: the swept flipper, plus FBOX_PAD
      var Fb = this.FL[i], xs = [0], ys = [0], pp, aa;
      for (pp = 0; ; pp += 4) {
        if (pp > Fb.swing) pp = Fb.swing;
        aa = (Fb.rest + Fb.dir * pp) & 1023;
        xs.push(r14(Fb.len * this.COS[aa]));
        ys.push(r14(Fb.len * this.SIN[aa]));
        if (pp === Fb.swing) break;
      }
      Fb.bx0 = Math.min.apply(null, xs) - K.FBOX_PAD; Fb.bx1 = Math.max.apply(null, xs) + K.FBOX_PAD;
      Fb.by0 = Math.min.apply(null, ys) - K.FBOX_PAD; Fb.by1 = Math.max.apply(null, ys) + K.FBOX_PAD;
    }
    this.reset();
  }

  var P = Sim.prototype;

  // ------------------------------------------------------------ state ---
  P.reset = function () {
    this.t = 0;
    this.x = this.y = this.vx = this.vy = 0;
    this.level = 0;
    this.state = ST_DRAINED;
    this.timer = 1;
    this.gate = 1;
    this.drops = 0x7F;
    this.drop_t = 0;
    this.fp = [0, 0, 0];
    this.fw = [0, 0, 0];
    this.fd = [0, 0, 0];
    this.fcap = [0, 0, 0];
    this.fside = [0, 0, 0];
    this.keys = 0;
    this.lastkeys = 0;
    this.charge = 0;
    this.reg = 0;
    this.cool_hole = 0;
    this.cool_worm = 0;
    this.worm_to = 0;
    this.hole_serve = 0;
    this.ejects = 0;
    this.spin_v = [0, 0];
    this.spin_a = [0, 0];
    this.moon = 3;
    this.nudge_cool = 0;
    this.hitdrop = -1;
    this.reverts = 0;
    this.ev = [];
    // the rules' state
    this.score = 0;
    this.ball = 1;
    this.balls = 3; // a game's (the options: FLIPPER-SPEC 95.5)
    this.mult = 1;
    this.lanes = 0;
    this.lock_lit = 0;
    this.locks = 0;
    this.hole_lit = 0;
    this.mode = 0;
    this.mode_t = 0;
    this.next_mode = 1;
    this.kickback = 1;
    this.save_t = 0;
    this.saved = 0;                                // 1: this ball was served by a ball save, and gets none
    this.tilt_m = 0;
    this.tilted = 0;
    this.orb_side = 0;
    this.orb_t = 0;
    this.last_orbit = -1;
    this.bonus = 0;
    this.last_bonus = 0;
    this.bonus_hold = 0;
    this.skill_t = 0;
    this.skill_lane = 0;
    this.hawk = 1;
    this.fin = 0;                          // the Singularity: 0 none; 1..3 the probe in play or next; 4 its total
    this.fin_v = 0;                        // what the open hole pays now; at 4, the total
    this.fin_s0 = 0;                       // the score as the third lock found it
  };

  // ----------------------------------------------------------- lookups --
  P.line = function (y) { return l6(y) >> 6; };

  P.cell = function (level, x, y) {
    var cx = x >> this.CSH;
    var row = l6(y) >> this.RSH;
    var c, g, i, b;
    if (cx < 0 || cx >= this.COLS || row < 0) return 0x40 | 16;
    if (row >= this.ROWS) row = this.ROWS - 1;
    if (level) return this.MAP1[row * this.COLS + cx];
    c = this.MAP0[row * this.COLS + cx];
    if (c) return c;
    if (this.gate === 0) {
      g = this.GATE;
      if (cx >= g[0] && row >= g[1] && cx < g[0] + g[2] && row < g[1] + g[3]) {
        c = g[4][(row - g[1]) * g[2] + (cx - g[0])];
        if (c) return c;
      }
    }
    if (this.drops) {
      b = this.BANK;
      if (cx >= b[0] && row >= b[1] && cx < b[2] && row < b[3]) {
        for (i = 0; i < 7; i++) {
          if (this.drops & (1 << i)) {
            g = this.DROPS[i];
            if (cx >= g[0] && row >= g[1] && cx < g[0] + g[2] && row < g[1] + g[3]) {
              c = g[4][(row - g[1]) * g[2] + (cx - g[0])];
              if (c) { this.hitdrop = i; return c; }
            }
          }
        }
      }
    }
    return 0;
  };

  P.region = function (x, y) {
    var ln = l6(y) >> 6;
    var i = (ln >> 2) * 80 + (x >> 10);
    if (i < 0 || i >= 12000) return 0;
    return this.REGS[i];
  };

  P.dir64 = function (dx, dy) {
    var ax = dx >= 0 ? dx : -dx;
    var ay = dy >= 0 ? dy : -dy;
    while (ax > 31 || ay > 31) { ax >>= 1; ay >>= 1; }
    var q = this.ATAN[(ay << 5) | ax];
    if (dx < 0) q = 32 - q;
    if (dy < 0) q = 64 - q;
    return q & 63;
  };

  P.emit = function (code, arg) { this.ev.push((code << 8) | (arg || 0)); };

  // ---------------------------------------------------------- flippers --
  P.flippers_move = function (keys) {
    var K = this.K, i, F, w, p0, p, wl;
    for (i = 0; i < 3; i++) {
      F = this.FL[i];
      w = this.fw[i];
      if ((keys & F.key) && !this.tilted) {
        w += w < K.W_SOFT ? K.ACC_UP : K.ACC_UP2;
        if (w > K.W_UP) w = K.W_UP;
        if (this.fcap[i] && K.WCAP_K) {            // a capped stroke is a slow stroke
          wl = (this.fcap[i] * K.WCAP_K) >> 10;
          if (wl < K.WCAP_MIN) wl = K.WCAP_MIN;
          if (w > wl) w = wl;
        }
      } else {
        if (w > 0) w = 0;                          // let go: the drive is gone at once, it starts back down
        w -= K.ACC_DN;
        if (w < -K.W_DN) w = -K.W_DN;
      }
      p0 = this.fp[i];
      p = p0 + w;
      if (p >= F.swing) { p = F.swing; w = 0; }
      if (p <= 0) { p = 0; w = 0; }
      this.fp[i] = p;
      this.fw[i] = w;
      this.fd[i] = p - p0;
      if (p <= p0) this.fcap[i] = 0;               // the stroke is over
    }
  };

  P.flipper_hit = function (i) {
    var K = this.K, F = this.FL[i];
    var rx = this.x - F.px, ry = this.y - F.py, box = K.FBOX;
    if (K.FBOX_FIT ? (rx < F.bx0 || rx > F.bx1 || ry < F.by0 || ry > F.by1)
                   : (rx < -box || rx > box || ry < -box || ry > box)) { this.fside[i] = 0; return; }
    var a = (F.rest + F.dir * this.fp[i]) & 1023;
    var c = this.COS[a], s = this.SIN[a];
    var u = r14(rx * c + ry * s);
    var wv = r14(ry * c - rx * s);
    var aw = wv >= 0 ? wv : -wv;
    var ln = F.len, side, uu, cap, cax, cay, cm;
    if (this.fd[i] > 0 && this.fcap[i] === 0 && K.CAP0) {      // a stroke begins: where the ball is sets its cap
      uu = u > 0 ? u : 0;
      if (uu <= K.CAP_U1) this.fcap[i] = K.CAP0 + ((uu * K.CAP_K1) >> 8);
      else this.fcap[i] = K.CAP0 + ((K.CAP_U1 * K.CAP_K1) >> 8) + (((uu - K.CAP_U1) * K.CAP_K2) >> 8);
    }
    side = this.fside[i];
    var hit = 0, nx = 0, ny = 0, depth = 0, r, sn, du, ad, dxw, dyw, n;
    if (u >= 0 && u <= ln) {
      r = F.rb - r16(u * F.taper);
      sn = wv >= 0 ? 1 : -1;
      if (side !== 0 && sn !== side) {
        sn = side;
        depth = r + aw;
        hit = 1;
      } else if (aw < r + K.SKIN) {
        depth = aw < r ? r - aw : 0;
        hit = 1;
      }
      if (sn > 0) {
        nx = r14(c * F.tsin - s * F.tcos);
        ny = r14(s * F.tsin + c * F.tcos);
      } else {
        nx = r14(c * F.tsin + s * F.tcos);
        ny = r14(s * F.tsin - c * F.tcos);
      }
      this.fside[i] = sn;
    } else {
      this.fside[i] = 0;
      du = u;
      r = F.rb;
      if (u > 0) { du = u - ln; r = F.rt; }
      ad = du >= 0 ? du : -du;
      if (ad < r && aw < r && (du * du + wv * wv) < r * r) {
        dxw = r14(du * c - wv * s);
        dyw = r14(du * s + wv * c);
        n = this.dir64(dxw, dyw);
        nx = this.NORMX[n];
        ny = this.NORMY[n];
        depth = r - r14(dxw * nx + dyw * ny);
        if (depth < 0) depth = 0;
        hit = 1;
      }
    }
    if (!hit) return;
    var wk = F.dir * this.fd[i] * K.K_W;
    if (K.HUB_K) {                                 // less of it near the hub
      var pw = (u * K.HUB_K) >> 8;
      if (pw < K.HUB_MIN) pw = K.HUB_MIN;
      if (pw < 256) wk = r8(wk * pw);
    }
    var vsx = r16(-ry * wk);
    var vsy = r16(rx * wk);
    var rvx = this.vx - vsx, rvy = this.vy - vsy;
    var vn = r14(rvx * nx + rvy * ny);
    if (vn < 0) {
      var vn0 = vn, j;
      if (this.fd[i] === 0 && vn > -K.FLIP_REST) j = vn;
      else j = r8(vn * (256 + K.E_FLIP));
      this.vx -= r14(j * nx);
      this.vy -= r14(j * ny);
      rvx = this.vx - vsx;
      rvy = this.vy - vsy;
      vn = r14(rvx * nx + rvy * ny);
      var tx = rvx - r14(vn * nx);
      var ty = rvy - r14(vn * ny);
      this.vx -= shr(tx * K.FRIC_N, 7);
      this.vy -= shr(ty * K.FRIC_N, 7);
      cap = this.fcap[i];
      if (this.fd[i] > 0 && cap) {
        while (cap < K.VMAX) {
          cax = this.vx >= 0 ? this.vx : -this.vx;
          cay = this.vy >= 0 ? this.vy : -this.vy;
          cm = cax > cay ? cax + ((cay * 3) >> 3) : cay + ((cax * 3) >> 3);
          if (cm <= cap) break;
          if (K.CAP_SCALE) {                       // one scale for the loop (a switch, off)
            this.vx = tdiv(this.vx * cap, cm);
            this.vy = tdiv(this.vy * cap, cm);
            break;
          }
          this.vx -= shr(this.vx, 3);
          this.vy -= shr(this.vy, 3);
        }
      }
      if (this.fd[i] > 0) {
        this.emit(EV.FLIP, i);
      } else if (this.fd[i] === 0 && vn0 > -K.REST_V && this.vx > -K.CREEP_V && this.vx < K.CREEP_V) {
        if (nx > 0) this.vx += 2;
        else if (nx < 0) this.vx -= 2;
        else if (c >= 0) this.vx += 2;
        else this.vx -= 2;
      }
    }
    this.x += r14(depth * nx);
    this.y += r14(depth * ny);
  };

  // ------------------------------------------------------------ the map --
  P.bounce = function (n, e, kick) {
    var nx = this.NORMX[n], ny = this.NORMY[n];
    var vn = r14(this.vx * nx + this.vy * ny);
    if (vn >= 0) return 0;
    var j = r8(vn * (256 + e));
    this.vx -= r14(j * nx);
    this.vy -= r14(j * ny);
    if (kick) {
      var v2 = r14(this.vx * nx + this.vy * ny);
      if (v2 < kick) {
        this.vx += r14((kick - v2) * nx);
        this.vy += r14((kick - v2) * ny);
      }
    }
    return -vn;
  };

  P.move = function (dx, dy, half) {
    var K = this.K, R = this.R;
    var x1 = this.x + dx, y1 = this.y + dy;
    this.hitdrop = -1;
    var c = this.cell(this.level, x1, y1);
    if (c === 0) { this.x = x1; this.y = y1; return; }
    var n = c & 63, mat = c >> 6, hd = this.hitdrop;
    var nx = this.NORMX[n], ny = this.NORMY[n];
    var vn = r14(this.vx * nx + this.vy * ny);
    var r, b;
    if (vn < 0) {
      if (mat === MAT_KICK && -vn >= K.KICK_MIN) {
        r = this.region(x1, y1);
        if (r === R.SLING_L || r === R.SLING_R) {
          if (-vn >= K.SLING_MIN) {
            this.bounce(n, K.E_KICK, K.SLING_V);
            this.emit(EV.SLING, r - R.SLING_L);
          } else {
            this.bounce(n, K.E_WALL, 0);
          }
        } else {
          this.bounce(n, K.E_KICK, K.BUMP_V);
          b = r - R.BUMPER1;
          this.emit(EV.BUMPER, (b >= 0 && b <= 2) ? b : 0);
        }
      } else if (-vn < K.REST_V) {
        this.bounce(n, 0, 0);
        if (this.vx > -K.CREEP_V && this.vx < K.CREEP_V) {
          if (nx > 0) this.vx += 2;
          else if (nx < 0) this.vx -= 2;
        }
      } else if (mat === MAT_WALL) {
        this.bounce(n, K.E_WALL, 0);
      } else {
        this.bounce(n, K.E_RUBBER, 0);
        if (hd >= 0) {
          this.drops &= ~(1 << hd);
          this.emit(EV.DROP, hd);
        } else {
          r = this.region(x1, y1);
          if (r >= R.STANDUP1 && r <= R.STANDUP4 && -vn >= K.KICK_MIN) this.emit(EV.STANDUP, r - R.STANDUP1);
        }
      }
    }
    var x2 = this.x + (this.vx >> half), y2 = this.y + (this.vy >> half);
    if (this.cell(this.level, x2, y2) === 0) { this.x = x2; this.y = y2; return; }
    var px = nx >> K.PUSH_SH, py = ny >> K.PUSH_SH, i = 0;
    while (i < K.PUSH_MAX) {
      x1 += px;
      y1 += py;
      if (this.cell(this.level, x1, y1) === 0) { this.x = x1; this.y = y1; return; }
      i += 1;
    }
    // still inside something: the ball stays where the step began, and it is a HEAD-ON HIT - back
    // the way it came at half its speed, and a drop target it was against falls (see ffsim.py)
    this.vx = -shr(this.vx, 1);
    this.vy = -shr(this.vy, 1);
    if (hd >= 0 && (this.drops & (1 << hd))) {
      this.drops &= ~(1 << hd);
      this.emit(EV.DROP, hd);
    }
  };

  P.clamp = function () {
    var vmax = this.K.VMAX, ax, ay, m;
    for (;;) {
      ax = this.vx >= 0 ? this.vx : -this.vx;
      ay = this.vy >= 0 ? this.vy : -this.vy;
      m = ax > ay ? ax + ((ay * 3) >> 3) : ay + ((ax * 3) >> 3);
      if (m <= vmax) return m;
      this.vx -= shr(this.vx, 3);
      this.vy -= shr(this.vy, 3);
    }
  };

  // ---------------------------------------------------------- the ball --
  P.serve = function () {
    var PL = this.T.plunger;
    this.x = PL.x;
    this.y = PL.rest_y - 512;
    this.vx = this.vy = 0;
    this.level = 0;
    this.state = ST_PLAY;
    this.gate = 1;
    this.charge = 0;
    this.reg = 0;
    this.fside = [0, 0, 0];
    this.bonus_hold = 0;
    this.emit(EV.SERVE, 0);
  };

  /* the Singularity: the next locked probe is let go from where it is drawn, the right-hand one first */
  P.free_probe = function () {
    var K = this.K, H = this.T.hole, i = 3 - this.fin;
    this.x = H.x + 5120 * i - 5120;
    this.y = H.y + 6144;
    this.vx = i === 1 ? -K.FREE_VX : 0;
    this.vy = K.FREE_VY;
    this.level = 0;
    this.state = ST_PLAY;
    this.reg = 0;
    this.fside = [0, 0, 0];
    this.cool_hole = K.HOLE_COOL;
    this.locks = i;
    this.emit(EV.EJECT, 0);
    this.emit(EV.FINALE, this.fin);
  };

  P.held = function () {
    var K = this.K, w;
    this.timer -= 1;
    if ((this.bonus_hold || (this.fin === 4 && this.state !== ST_HOLE)) && this.timer < K.BONUS_T - K.BONUS_MIN &&
        (this.keys & ~this.lastkeys & (K_LEFT | K_RIGHT | K_PLUNGE))) this.timer = 0;
    if (this.timer > 0) return;
    if (this.state === ST_HOLE) {
      if (this.fin) {                      // the Singularity: a beat, or the total
        this.state = ST_DRAINED;
        this.timer = K.FIN_T;
        if (this.fin === 4) { this.timer = K.FIN_TOT; this.emit(EV.FINALE, 0); }
        return;
      }
      if (this.hole_serve) { this.hole_serve = this.tilted = this.tilt_m = 0; this.serve(); return; }
      this.ejects += 1;
      this.vx = (this.ejects & 1) ? K.EJECT_VX : -K.EJECT_VX;
      this.vy = K.EJECT_VY;
      this.cool_hole = K.HOLE_COOL;
      this.state = ST_PLAY;
      this.emit(EV.EJECT, 0);
    } else if (this.state === ST_WORM) {
      w = this.T.worms[this.worm_to];
      this.x = w.x;
      this.y = w.y;
      this.vx = r14(w.ox * K.WORM_V);
      this.vy = r14(w.oy * K.WORM_V);
      this.cool_worm = K.WORM_COOL;
      this.state = ST_PLAY;
      this.emit(EV.EJECT, 1 + this.worm_to);
    } else if (this.state === ST_DRAINED) {
      if (this.fin && this.fin < 4) { this.free_probe(); return; }
      this.fin = 0;
      this.serve();
    }
  };

  P.ball_step = function (keys) {
    var K = this.K, R = this.R, T = this.T;
    var x0 = this.x, y0 = this.y;
    var H, dx, dy, n, adx, ady, g, m, r, d, k, w, cr, v, c, cx, row;
    // 2. forces
    if (this.level) {
      this.vy += K.G_RAMP;
      if (this.y < T.ramp.cross_y) this.vx -= K.RAMP_AX;
    } else if (this.reg === R.ORBIT_L || this.reg === R.ORBIT_R) {
      this.vy += this.vy < 0 ? K.G_LANE : K.G;
    } else {
      this.vy += K.G;
      if (this.reg === R.WELL && this.cool_hole === 0) {
        H = T.hole;
        dx = H.x - this.x;
        dy = H.y - this.y;
        n = this.dir64(dx, dy);
        adx = dx >= 0 ? dx : -dx;
        ady = dy >= 0 ? dy : -dy;
        g = (adx < K.DISK_R && ady < K.DISK_R) ? K.WELL_G_IN : K.WELL_G;
        if (this.mode === 2) g += g + g;
        this.vx += r14(this.NORMX[n] * g);
        this.vy += r14(this.NORMY[n] * g);
      }
    }
    this.vx -= shr(this.vx, K.DRAG_SH);
    this.vy -= shr(this.vy, K.DRAG_SH);
    m = this.clamp();
    if ((this.reg === R.FOOT_L || this.reg === R.FOOT_R) && this.vy > 0 && m > K.FOOT_V && this.level === 0) {
      this.vx -= shr(this.vx, 2);
      this.vy -= shr(this.vy, 2);
    }
    // 3. move
    if (m > K.SUB_V) {
      this.move(this.vx >> 1, this.vy >> 1, 1);
      this.move(this.vx - (this.vx >> 1), this.vy - (this.vy >> 1), 1);
    } else {
      this.move(this.vx, this.vy, 0);
    }
    // 4. flippers, 5. the moon
    if (this.level === 0) {
      this.flipper_hit(0);
      this.flipper_hit(1);
      this.flipper_hit(2);
      var M = T.moon, mp = M.pos[this.moon];
      dx = this.x - mp[0];
      dy = this.y - mp[1];
      r = M.r;
      if (dx > -r && dx < r && dy > -r && dy < r && (dx * dx + dy * dy) < r * r) {
        n = this.dir64(dx, dy);
        this.bounce(n, K.E_KICK, K.MOON_V);
        d = r - r14(dx * this.NORMX[n] + dy * this.NORMY[n]);
        if (d > 0) {
          this.x += r14(d * this.NORMX[n]);
          this.y += r14(d * this.NORMY[n]);
        }
        this.emit(EV.MOON, 0);
      }
    }
    this.clamp();
    if (this.cell(this.level, this.x, this.y)) {
      this.x = x0;
      this.y = y0;
      this.reverts += 1;
    }
    // 5. what the ball is over
    r = this.region(this.x, this.y);
    var was = this.reg;
    this.reg = r;
    if (this.level) {
      if (r === R.RAMP_IN && (this.vx * T.ramp.dx + this.vy * T.ramp.dy) < 0) {
        if (this.cell(0, this.x, this.y) === 0) {
          this.level = 0;
          this.emit(EV.RAMP_BACK, 0);
        }
      } else if (this.y > T.ramp.end_y && this.x < 80 * 256) {
        if (this.cell(0, this.x, this.y) === 0) {
          this.level = 0;
          this.vx = shr(this.vx, 1);
          this.vy = shr(this.vy, 1);
          this.emit(EV.RAMP_DONE, 0);
        }
      }
      return;
    }
    if (r === R.WELL) {
      if (this.cool_hole === 0) {
        H = T.hole;
        dx = this.x - H.x;
        dy = this.y - H.y;
        cr = K.CAP_R;
        if (dx > -cr && dx < cr && dy > -cr && dy < cr && (dx * dx + dy * dy) < cr * cr && m < K.CAP_V) {
          this.x = H.x;
          this.y = H.y;
          this.vx = this.vy = 0;
          this.state = ST_HOLE;
          this.timer = K.HOLE_HOLD;
          this.emit(EV.HOLE, 0);
          return;
        }
      }
    } else if (r === R.WORM_A || r === R.WORM_B) {
      if (this.cool_worm === 0) {
        k = r - R.WORM_A;
        w = T.worms[k];
        dx = this.x - w.x;
        dy = this.y - w.y;
        cr = K.WORM_R;
        if (dx > -cr && dx < cr && dy > -cr && dy < cr && (dx * dx + dy * dy) < cr * cr) {
          this.x = w.x;
          this.y = w.y;
          this.vx = this.vy = 0;
          this.state = ST_WORM;
          this.worm_to = 1 - k;
          this.timer = K.WORM_HOLD;
          this.emit(EV.WORM, k);
          return;
        }
      }
    } else if (r === R.RAMP_IN) {
      if (r14(this.vx * T.ramp.dx + this.vy * T.ramp.dy) > K.RAMP_VMIN && this.cell(1, this.x, this.y) === 0) {
        this.level = 1;
        this.emit(EV.RAMP_IN, 0);
      }
    } else if (r === R.DRAIN) {
      this.state = ST_DRAINED;
      this.timer = K.SERVE_T;
      this.emit(EV.DRAIN, 0);
      return;
    } else if (r === R.KICKBACK) {
      if (this.kickback && this.vy > 0) {
        this.kickback = 0;
        this.vy = -K.KB_VY;
        this.vx = K.KB_VX;
        this.emit(EV.KICKBACK, 0);
      }
    } else if (r === R.PLUNGER) {
      var PL = T.plunger;
      if (this.y > PL.rest_y - K.PL_REST && this.vy > -64 && this.vy < 64) {
        if (keys & K_PLUNGE) {
          if (this.charge < K.PL_MAX) this.charge += 1;
        } else if (this.charge) {
          // the place the pull reached (0..15: four to a notch) picks the speed, and the launch starts
          // where a serve puts the ball
          this.x = PL.x;
          this.y = PL.rest_y - 512;
          this.vx = 0;
          this.vy = -K.PL_V[Math.floor((this.charge - 1) / K.PL_SUB)];
          this.charge = 0;
          this.emit(EV.PLUNGE, 0);
        }
      }
    }
    if (r !== was) {
      if (r >= R.TOPLANE1 && r <= R.TOPLANE3) {
        this.emit(EV.TOPLANE, r - R.TOPLANE1);
      } else if (r === R.SPIN_L || r === R.SPIN_R) {
        k = r - R.SPIN_L;
        v = this.vy >= 0 ? this.vy : -this.vy;
        if (v > this.spin_v[k]) this.spin_v[k] = v;
      } else if ((r === R.ORBIT_L || r === R.ORBIT_R) && this.vy < 0 && (was === R.SPIN_L || was === R.SPIN_R)) {
        this.emit(EV.ORBIT, r - R.ORBIT_L);
      } else if (r === R.ARCH_TOP) {
        this.emit(EV.ARCH, this.vx > 0 ? 1 : 0);
      } else if (r === R.INLANE_L || r === R.INLANE_R) {
        this.emit(EV.INLANE, r - R.INLANE_L);
      } else if (r === R.OUTLANE_L || r === R.OUTLANE_R) {
        this.emit(EV.OUTLANE, r - R.OUTLANE_L);
      } else if (r === R.FEED && this.vy > 0) {
        this.emit(EV.FEED, 0);
      }
    }
    // the plunger gate shuts behind the ball
    if (this.gate && r !== R.PLUNGER) {
      g = this.GATE;
      cx = this.x >> this.CSH;
      row = l6(this.y) >> this.RSH;
      c = 0;
      if (cx >= g[0] && row >= g[1] && cx < g[0] + g[2] && row < g[1] + g[3]) {
        c = g[4][(row - g[1]) * g[2] + (cx - g[0])];
      }
      if (c === 0) {
        this.gate = 0;
        this.emit(EV.LAUNCH, 0);
      }
    }
  };

  // ------------------------------------------------------------ a step --
  P.step = function (keys) {
    var K = this.K, k, v, b, cx, row, press, slow, z;
    this.t += 1;
    this.ev = [];
    this.keys = keys;
    this.flippers_move(keys);
    if (this.state === ST_OVER) { this.lastkeys = keys; return; }
    if (this.cool_hole) this.cool_hole -= 1;
    if (this.cool_worm) this.cool_worm -= 1;
    if (this.nudge_cool) this.nudge_cool -= 1;
    for (k = 0; k < 2; k++) {
      v = this.spin_v[k];
      if (v) {
        this.spin_a[k] += v;
        if (this.spin_a[k] >= K.SPIN_UNIT) {
          this.spin_a[k] -= K.SPIN_UNIT;
          this.emit(EV.SPIN, k);
        }
        v -= (v >> K.SPIN_DECAY) + 1;
        this.spin_v[k] = v > 0 ? v : 0;
      }
    }
    if (this.drop_t) {
      this.drop_t -= 1;
      if (this.drop_t === 0) {
        b = this.BANK;
        cx = this.x >> this.CSH;
        row = l6(this.y) >> this.RSH;
        if (cx >= b[0] - 2 && row >= b[1] - 2 && cx < b[2] + 2 && row < b[3] + 2) this.drop_t = 1;
        else this.drops = 0x7F;
      }
    }
    if (this.state !== ST_PLAY) {
      this.held();
    } else {
      press = keys & ~this.lastkeys;
      if ((press & (K_NL | K_NR | K_NU)) && this.nudge_cool === 0 && this.level === 0) {
        this.nudge_cool = K.NUDGE_COOL;
        if (press & K_NL) this.vx -= K.NUDGE;
        if (press & K_NR) this.vx += K.NUDGE;
        if (press & K_NU) this.vy -= K.NUDGE;
        this.emit(EV.NUDGE, 0);
      }
      slow = 0;
      if (this.mode === 1 && (this.t & 1) && this.level === 0) {
        z = this.T.slow_zone;
        if (this.x >= z[0] && this.y >= z[1] && this.x < z[2] && this.y < z[3]) slow = 1;
      }
      if (!slow) this.ball_step(keys);
    }
    rules(this, keys);
    this.lastkeys = keys;
  };

  P.snapshot = function () {
    return [this.x, this.y, this.vx, this.vy, this.level, this.state, this.fp[0], this.fp[1], this.fp[2],
      this.score, this.drops, this.gate, this.ball, this.mode, this.locks, this.mult, this.fin, this.fin_v];
  };

  // ================================================================== rules ==
  /* a lit shot made with a freed probe: 10,000, and the hole is worth as much more, to 60,000 */
  function fin_jackpot(S, which) {
    if (S.fin_v < 60000) S.fin_v += 10000;
    S.emit(EV.FINALE, 4 + which);
    S.emit(EV.JACKPOT, 3);
    return 10000;
  }

  function rules(S, keys) {
    var K = S.K;
    var mul = S.mode === 1 ? 2 : 1;
    var add = 0, v;
    var held = S.state === ST_HOLE || S.state === ST_WORM;   // the play clocks stop while the table holds the ball
    if (S.mode_t && !held) {
      S.mode_t -= 1;
      if (S.mode_t === 0) {
        S.emit(EV.MODE_END, S.mode);
        S.mode = 0;
      }
    }
    if (S.save_t && !held) S.save_t -= 1;
    if (S.skill_t && !held) S.skill_t -= 1;
    if (S.tilt_m) S.tilt_m -= 1;
    var press = keys & ~S.lastkeys;
    if (press & K_LEFT) S.lanes = ((S.lanes << 1) | (S.lanes >> 2)) & 7;
    if (press & K_RIGHT) S.lanes = ((S.lanes >> 1) | (S.lanes << 2)) & 7;
    var i = 0, e, code, arg;
    while (i < S.ev.length) {
      e = S.ev[i];
      i += 1;
      code = e >> 8;
      arg = e & 255;
      if (code === EV.BUMPER) {
        if (S.mode === 4) {
          add += 500 * S.hawk;
          if (S.hawk < 10) S.hawk += 1;
        } else {
          add += 100;
        }
        S.bonus += 1;
      } else if (code === EV.SLING) {
        add += 10;
      } else if (code === EV.STANDUP) {
        add += S.mode === 5 ? 2500 : 500;
        if (arg >= 2) S.kickback = 1;
        else S.moon = (S.moon + 1) & 7;
      } else if (code === EV.DROP) {
        add += S.mode === 5 || S.fin ? 2500 : 500;
        S.bonus += 2;
        if (S.drops === 0) {
          S.drop_t = K.DROP_RESET;
          if (S.fin) {
            add += fin_jackpot(S, 3);
          } else {
            add += 5000;
            S.lock_lit = 1;
            S.emit(EV.HORIZON, 0);
          }
        }
      } else if (code === EV.TOPLANE) {
        add += 500;
        if (S.skill_t) {                                  // THE FIRST top lane after a launch settles the skill
          S.skill_t = 0;                                  // shot: the wanted one makes it, another ends the offer
          if (arg === S.skill_lane) {
            add += 5000;
            S.emit(EV.SKILL, 0);
          }
        }
        S.lanes |= 1 << arg;
        if (S.lanes === 7) {
          S.lanes = 0;
          if (S.mult < 6) S.mult += 1;
          add += 2000;
          S.emit(EV.LANES, 0);
        }
      } else if (code === EV.SPIN) {
        add += 100;
      } else if (code === EV.ORBIT) {
        S.orb_side = arg;
        S.orb_t = S.t;
      } else if (code === EV.ARCH) {
        if (S.orb_t && S.t - S.orb_t < K.ORBIT_WIN && arg !== S.orb_side) {
          v = (S.last_orbit >= 0 && S.last_orbit !== S.orb_side) ? 2000 : 1000;
          S.last_orbit = S.orb_side;
          S.bonus += 3;
          S.emit(EV.ORBIT_DONE, S.orb_side);
          if (S.fin) add += fin_jackpot(S, 1 + S.orb_side);
          else add += S.mode === 3 ? v * 5 : v;
        }
        S.orb_t = 0;
      } else if (code === EV.RAMP_DONE) {
        S.bonus += 5;
        if (S.fin) {
          add += fin_jackpot(S, 0);
        } else {
          add += S.mode === 3 ? 12500 : 2500;
          S.hole_lit = 1;
        }
      } else if (code === EV.HOLE) {
        if (S.fin) {                               // THE OPEN HOLE takes the probe, and pays for it
          if (S.tilted) S.fin_v = 0;
          add += S.fin_v;
          S.emit(EV.FINALE, 8);
          S.emit(EV.JACKPOT, 4);
          S.fin += 1;
          S.tilted = 0;
          S.tilt_m = 0;
        } else if (S.lock_lit) {
          S.lock_lit = 0;
          S.locks += 1;
          add += 5000;
          S.hole_serve = 1;
          S.saved = 0;                             // the ball served after a lock is a new one: it has its save
          S.emit(EV.LOCK, S.locks);
          if (S.locks === 3) {
            add += 100000;
            S.emit(EV.SINGULARITY, 0);
            S.emit(EV.JACKPOT, 2);                 // the Singularity's 100,000
            S.hole_serve = 0;                      // ...and it begins: no mode, no save, no skill shot in it
            S.fin = 1;
            S.fin_v = 0;
            S.fin_s0 = S.score;
            S.mode = 0;
            S.mode_t = 0;
            S.save_t = 0;
            S.skill_t = 0;
          }
        } else if (S.hole_lit) {
          S.hole_lit = 0;
          S.mode = S.next_mode;
          S.next_mode = S.next_mode < 5 ? S.next_mode + 1 : 1;
          S.mode_t = K.MODE_T;
          S.hawk = 1;
          add += 2000;
          S.emit(EV.MODE, S.mode);
        } else if (S.mode === 2) {
          add += 10000;
          S.emit(EV.JACKPOT, 1);
        } else {
          add += 1000;
        }
      } else if (code === EV.WORM) {
        add += 1500;
      } else if (code === EV.INLANE) {
        add += 100;
      } else if (code === EV.OUTLANE) {
        add += 1000;
      } else if (code === EV.MOON) {
        add += 250;
      } else if (code === EV.SERVE) {
        S.skill_lane = S.skill_lane < 2 ? S.skill_lane + 1 : 0;
      } else if (code === EV.LAUNCH) {
        S.save_t = S.saved ? 0 : K.SAVE_T;         // ONE save a ball: a ball a save served has none
        S.skill_t = K.SKILL_T;
      } else if (code === EV.NUDGE) {
        S.tilt_m += K.TILT_ADD;
        if (S.tilt_m > K.TILT_MAX && !S.tilted) {
          S.tilted = 1;
          S.emit(EV.TILT, 0);
        }
      } else if (code === EV.FINALE) {
        if (arg && arg < 4) {                      // a probe is let go
          S.fin_v = 20000;
          S.kickback = 1;
          S.tilted = 0;
          S.tilt_m = 0;
        }
      } else if (code === EV.DRAIN) {
        if (S.fin) {                               // a probe is lost, not a ball: the next, or the total
          S.fin += 1;
          S.tilted = 0;
          S.tilt_m = 0;
          S.timer = K.FIN_T;
          if (S.fin === 4) { S.timer = K.FIN_TOT; S.emit(EV.FINALE, 0); }
        } else if (S.save_t && !S.tilted) {
          S.save_t = 0;                            // ball save: the same ball again, ONCE - the ball
          S.saved = 1;                             // it serves is launched with no save (EV.LAUNCH)
          S.emit(EV.SAVED, 0);
        } else {
          S.saved = 0;
          S.last_bonus = S.tilted ? 0 : S.bonus * 100 * S.mult;
          S.score += S.last_bonus;
          S.bonus = 0;
          S.tilted = 0;
          S.tilt_m = 0;
          S.mode = 0;
          S.mode_t = 0;
          S.kickback = 1;
          S.timer = K.BONUS_T;
          S.bonus_hold = 1;
          S.emit(EV.BALL_END, S.ball);
          S.ball += 1;
          if (S.ball > S.balls) {
            S.ball = S.balls;
            S.state = ST_OVER;
            S.emit(EV.OVER, 0);
          }
        }
      }
    }
    if (!S.tilted) S.score += add * mul;
    if (S.fin === 4 && S.state === ST_DRAINED) S.fin_v = S.score - S.fin_s0;
  }

  root.FFSim = {Sim: Sim, rules: rules, EV: EV, EV_NAMES: EV_NAMES, MODE_NAMES: MODE_NAMES, MODE_GOALS: MODE_GOALS,
    K_LEFT: K_LEFT, K_RIGHT: K_RIGHT, K_PLUNGE: K_PLUNGE, K_NL: K_NL, K_NR: K_NR, K_NU: K_NU,
    ST_PLAY: ST_PLAY, ST_HOLE: ST_HOLE, ST_WORM: ST_WORM, ST_DRAINED: ST_DRAINED, ST_OVER: ST_OVER};
})(typeof module !== "undefined" && module.exports ? module.exports : this);
