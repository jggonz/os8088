/* The tuning round's bench: a table ktune.py compiled, played by script and counted. TUNING.md has what it found.
 *
 *     node ktune.js DIR play|careful|sweep|falls|both [rate 140] [first seed 1] [games 40]       one line of JSON
 *
 * TWO PLAYERS. `play` is kchecks.py's Auto, number for number: it flips when the ball is over a flipper and knows
 * nothing of shots or of what it can save. `careful` never misses what can be saved: once a falling ball has had
 * nothing in its way for 150 ms, it works out every moment at which one key throws the ball back up, takes one of
 * them, and is out by about 15 ms. A ball it loses is one the TABLE lost, so its ball is far longer than a person's.
 * `sweep` plays no game: it brings the ball to a bottom flipper in 64 ways, flips at every step there is, and says
 * where each shot went.
 *
 * A BALL SENT UP is a bottom flipper's stroke after which the ball is over line 470. It COMES BACK when it is under 478
 * again and no other flipper, and nothing that holds a ball, has had it. fate() (kchecks.py's) then says for how long
 * in one run a key saves it, from the last thing it struck. Under 60 ms is DEAD and under 150 is SHORT.
 */
"use strict";
var fs = require("fs"), path = require("path");
var FF = require("../sim/ffsim.js").FFSim, K640 = require("./ksim.js").K640;
require("./page/kretry.js");
var dir = process.argv[2], mode = process.argv[3] || "both", rate = +(process.argv[4] || 140), first = +(process.argv[5] || 1), games = +(process.argv[6] || 40);
var D = JSON.parse(fs.readFileSync(path.join(dir, "table.json"), "utf8")), T = D.table, eh = D.kind === "eh", K = D.K[rate], E, ST_PLAY = 0, ST_OVER = 4;
T.data = {};
Object.keys(D.data).forEach(function (k) { T.data[k] = new Uint8Array(Buffer.from(D.data[k], "base64")); });
var NEAR = Buffer.from(D.near, "base64"), NAMES = {};
var Model = eh ? FF.Sim : K640.KSim;
E = eh ? FF.EV : K640.EV;
Object.keys(E).forEach(function (k) { NAMES[E[k]] = k; });
function R(ms) { return Math.round(ms * rate / 1000); }

// what was struck: the model says nothing of a plain wall, so its two bounces are listened to
var struck = null;
function listen(name) {
  var was = Model.prototype[name];
  Model.prototype[name] = function (n) {
    var nx = this.NORMX[n], ny = this.NORMY[n], vn = -(this.vx * nx + this.vy * ny) >> 14;
    if (vn > K.REST_V && (!struck || vn > struck.v)) struck = {v: vn, x: (this.x - (nx >> 14 - 11)) / 256, y: (this.y - (ny >> 14 - 11)) / 307.2, n: n};
    return was.apply(this, arguments);
  };
}
listen("bounce");
var KEYS = null, POOL = [];
function clone(S) {
  if (!KEYS) KEYS = Object.keys(S).filter(function (k) { return !/^(T|K|SIN|COS|ATAN|MAP.|REGS|NORM.|R|GATE|DROPS|BANK|BCOL|BROW|FL|COLS|ROWS|.SH|BAND_.)$/.test(k); });
  var N = POOL.length ? POOL.pop() : new Model(T, K, D.TAB), i, v;
  for (i = 0; i < KEYS.length; i++) { v = S[KEYS[i]]; N[KEYS[i]] = Array.isArray(v) ? v.slice() : v; }
  return N;
}
function free(N) { POOL.push(N); }
function line(S) { return S.y / 307.2; }
function what(S, h) {                                        // the name of what the ball struck, by the events and then by the place
  var i, c, n;
  for (i = 0; i < S.ev.length; i++) {
    n = NAMES[S.ev[i] >> 8];
    if (/^(CAP|BUMPER|SLING|CHIP|DROP|BUG|SPEAKER|PCHIT|FAN|DRIVESHUT|MOON|STANDUP)$/.test(n)) return n.toLowerCase();
  }
  if (!h) return null;
  if (eh) return "x" + 40 * Math.floor(h.x / 40) + " y" + 50 * Math.floor(h.y / 50);
  c = D.names[NEAR[Math.min(299, Math.max(0, h.y >> 1)) * 160 + Math.min(159, Math.max(0, h.x >> 1))]];
  if (c === "shaft") {
    var s = 231, x = h.x;
    c = h.y > 300 ? (x < 197 && x < T.pc.x / 256 - 28 ? "leg" : x > T.pc.x / 256 + 28 ? "cpu right foot" : "cpu mouth") : h.y < 262 ? "cpu roof" : x < T.pc.x / 256 ? "cpu left side" : "cpu right side";
  } else if (c === "board") c = h.y > 285 ? "board foot" : h.y > 262 ? "board side" : "board roof";
  else if (/^card/.test(c)) c = h.y > 118 && c === "card 4" ? "duct" : "card";
  return c;
}

function Rnd(seed) { this.r = Number(BigInt(seed) * 2654435761n & 0xFFFFFFFFn); }
Rnd.prototype.of = function (a, b) {
  this.r = (Math.imul(this.r, 1103515245) + 12345) & 0x7FFFFFFF;
  return a + (this.r >> 8) % (b - a + 1);
};
/* both tables' Auto */
function Auto(S, seed, aim) {
  var i, n = S.FL.length;
  this.S = S; this.R = new Rnd(seed); this.hold = []; this.rest = []; this.thr = [];
  for (i = 0; i < n; i++) { this.hold.push(0); this.rest.push(0); this.thr.push(this.R.of(6, 20) * 256); }
  this.aim = aim === undefined ? 60 : aim; this.want = -1; this.wait = 0; this.careful = 0;
  if (eh) { this.plunge = this.R.of(8, K.PL_MAX + 8); this.ptime = 0; }
}
Auto.prototype.ehplunge = function () {
  var S = this.S, k = 0;
  if (S.reg === S.R.PLUNGER && S.gate) {
    this.ptime += 1;
    if (this.ptime < 30 + this.plunge) { if (this.ptime > 30) k = 4; }
    else if (this.ptime > 230 + this.plunge) { this.ptime = 0; this.plunge = this.R.of(8, K.PL_MAX + 8); }
  } else {
    if (this.ptime) this.plunge = this.R.of(8, K.PL_MAX + 8);
    this.ptime = 0;
  }
  return k;
};
Auto.prototype.keys = function () {
  var S = this.S, k = 0, i, F, rx, ry, a, c, s, u, top;
  if (S.state !== ST_PLAY) {
    if (eh) { this.ptime = 0; return 0; }
    if (S.state === K640.ST_BUS) {
      if (this.want < 0) { this.want = this.R.of(0, 99) < this.aim && S.lit < 5 ? S.lit : this.R.of(0, 4); this.wait = this.R.of(10, 40); }
      if (this.wait) this.wait -= 1;
      else if (S.bus_lock === 0 && Math.abs(S.x - S.T.slots[this.want]) < 2560) { this.wait = 6; k = 1; }
    } else if (S.state === K640.ST_WAIT) {
      if (this.wait === 0) this.wait = this.R.of(60, 160);
      this.wait -= 1;
      if (this.wait === 1) k = 1;
    }
    return k;
  }
  this.want = -1;
  if (eh) k |= this.ehplunge();
  else {
    this.wait = 0;
    if (S.cards[4] && !S.turbo && !S.hot && S.heat === 0 && S.t % 200 === 0) k |= 4;
  }
  for (i = this.careful ? 2 : 0; i < S.FL.length; i++) {
    F = S.FL[i];
    if (this.hold[i]) {
      this.hold[i] -= 1;
      k |= F.key;
      if (this.hold[i] === 0) { this.rest[i] = 12; this.thr[i] = this.R.of(4, 22) * 256; }
      continue;
    }
    if (this.rest[i]) { this.rest[i] -= 1; continue; }
    if (!eh && S.band === 0) continue;
    rx = S.x - F.px; ry = S.y - F.py;
    if (Math.abs(rx) > 17920 || Math.abs(ry) > 17920 || S.level) continue;
    a = F.rest & 1023; c = S.COS[a]; s = S.SIN[a];
    u = (rx * c + ry * s) >> 14;
    top = ((ry * c - rx * s) >> 14) * F.dir;
    if (u > 1024 && u < F.len + 1280 && top > 0 && top < F.rb + this.thr[i]) { k |= F.key; this.hold[i] = 28; }
  }
  return k;
};

/* every moment from now at which one key throws the ball back up over line 478, hands off till then */
function saves(S0, secs) {
  var S = clone(S0), out = [], k, key, N, q, end = null, keep = struck;
  for (k = 0; k < rate * secs; k += 1) {
    if (k % 3 === 0 && line(S) > 460) for (key = 1; key < 3; key++) {
      N = clone(S);
      for (q = 0; q < rate * 1.2; q++) {
        N.step(q < 0.25 * rate ? key : 0);
        if (N.state !== ST_PLAY) break;
        if (q > 4 && N.vy < 0 && line(N) < 478) { out.push([k, key]); break; }
      }
      free(N);
    }
    S.step(0);
    if (S.state !== ST_PLAY) { end = k; break; }
    if (S.vy < 0 && line(S) < 440) break;
  }
  free(S);
  struck = keep;
  return {moments: out, lost: end !== null};
}
/* the careful player's bottom flippers */
function Careful(S, seed, aim) { Auto.call(this, S, seed, aim); this.careful = 1; this.plan = null; this.clear = 0; this.down = 0; this.none = 0; }
Careful.prototype = Object.create(Auto.prototype);
Careful.prototype.keys = function () {
  var k = Auto.prototype.keys.call(this), S = this.S, p, w, i, j, m, runs, best;
  if (S.state !== ST_PLAY) { this.plan = null; this.down = 0; this.clear = 0; this.none = 0; return k; }
  this.clear = struck || S.ev.some(function (e) { return e >> 8 === E.FLIP; }) ? 0 : this.clear + 1;
  if (this.down) { this.down -= 1; if (!this.down) this.plan = null; return k | this.kd; }
  if (this.plan) {
    if (this.plan.at-- <= 0) { this.kd = this.plan.key; this.down = R(200); return k | this.kd; }
    return k;
  }
  if (S.level || S.vy <= 0 || line(S) < 400 || this.clear < R(150) && line(S) < 540 && !(this.clear > 2 && Math.abs(S.vy) < 300) || S.t < this.none) return k;
  p = saves(S, 1.6);
  if (!p.moments.length) { this.none = S.t + R(40); return k; }
  runs = [];                                                  // runs of moments, a key at a time
  for (j = 1; j < 3; j++) {
    w = null;
    for (i = 0; i < p.moments.length; i++) {
      m = p.moments[i];
      if (m[1] !== j) continue;
      if (w && m[0] - w[1] <= 3) w[1] = m[0]; else runs.push(w = [m[0], m[0], j]);
    }
  }
  best = runs.filter(function (r) { return r[1] - r[0] >= R(60); });
  if (!best.length) best = [runs.reduce(function (a, b) { return b[1] - b[0] > a[1] - a[0] ? b : a; })];
  w = best[this.R.of(0, best.length - 1)];
  i = Math.min((w[1] - w[0]) >> 1, R(25));                    // well inside the run, and out by about 15 ms
  m = this.R.of(w[0] + i, w[1] - i) + this.R.of(-R(12), R(12)) + this.R.of(-R(12), R(12));
  this.plan = {at: Math.max(0, m), key: w[2]};
  return k;
};

/* kchecks.py's fate(), on a ball just off the last thing it struck */
function fate(S0, secs, top) {
  var S = clone(S0), pathv = [], touch = 0, end = null, k, i, F, rx, ry, c, s, u, keep = struck, best = 0, run, key, N, q, ok, x = null;
  for (k = 0; k < rate * secs; k++) {
    pathv.push(line(S) > (top || 430) && k % 2 === 0 ? clone(S) : null);
    S.step(0);
    if (S.state !== ST_PLAY) { end = k; break; }
    if (x === null && line(S) >= 535) x = S.x / 256;
    for (i = 0; i < 2; i++) if (S.fside[i]) {
      F = S.FL[i]; rx = S.x - F.px; ry = S.y - F.py; c = S.COS[F.rest & 1023]; s = S.SIN[F.rest & 1023];
      u = (rx * c + ry * s) >> 14;
      if (u > -2048 && u < F.len + 1024 && Math.abs((ry * c - rx * s) >> 14) < F.rb + 200) touch = 1;
    }
  }
  free(S);
  if (end === null) { struck = keep; pathv.forEach(function (p) { if (p) free(p); }); return {lost: 0, touch: touch, window: 9999, x: x}; }
  for (key = 1; key < 3; key++) {
    run = 0;
    for (k = 0; k < end; k++) {
      if (!pathv[k]) continue;
      N = clone(pathv[k]); ok = null;
      for (q = 0; q < Math.floor(rate * 1.2); q++) {
        N.step(q < 0.3 * rate ? key : 0);
        if (N.state !== ST_PLAY || q > 4 && N.vy < 0 && line(N) < 478) { ok = N.state === ST_PLAY; break; }
      }
      if (ok === null) {
        free(N);
        N = clone(pathv[k]);
        for (q = 0; q < Math.floor(rate * 1.5); q++) { N.step(key); if (N.state !== ST_PLAY) break; }
        ok = N.state === ST_PLAY;
      }
      free(N);
      run = ok ? run + 1 : 0;
      best = Math.max(best, run);
    }
  }
  pathv.forEach(function (p) { if (p) free(p); });
  struck = keep;
  return {lost: 1, touch: touch, window: best * 2000 / rate, x: x};
}

/* follows a ball from a bottom flipper's stroke until something has it. */
function Tracker(S, own) { this.S = S; this.own = own || [0, 1]; this.on = 0; this.last = null; this.list = []; this.cb = null; }
Tracker.prototype.step = function () {                        // call after S.step; returns an episode that has just ended, or null
  var S = this.S, i, e, n, out = null, ln = line(S);
  for (i = 0; i < S.ev.length; i++) {
    e = S.ev[i] >> 8;
    if (e === E.FLIP) {
      n = S.ev[i] & 255;
      if (this.own.indexOf(n) >= 0) {
        if (this.on !== 1 || S.t - this.t0 > R(120)) this.sent = 0;
        this.on = 1; this.from = n; this.t0 = S.t; this.last = null; this.snap = null; this.touched = [];
      } else if (this.on) { out = this.sent ? {to: "other"} : null; this.on = 0; }
    }
  }
  if (!this.on) return out;
  if (S.state !== ST_PLAY && S.state !== 7 || S.level) { this.on = 0; return this.sent ? {to: "taken", state: S.state} : null; }
  if (ln < 470) this.sent = 1;
  if (!this.sent) return null;
  n = what(S, struck);
  if (n) { this.last = n; if (this.snap) free(this.snap); this.snap = clone(S); this.touched.push(n); this.at = struck; }
  for (i = 0; i < S.FL.length; i++) if (S.fside[i] && this.own.indexOf(i) < 0 && (i > 1 || ln < 478)) { this.on = 0; return {to: "other"}; }
  if (ln > 478 && S.vy > 0) {
    this.on = 0;
    return {to: "back", from: this.from, off: this.last || "nothing", snap: this.snap || clone(S), touched: this.touched, at: this.at};
  }
  return null;
};

function med(a, f) { a = a.slice().sort(function (x, y) { return x - y; }); return a.length ? a[Math.floor(a.length * f)] : 0; }
function add(o, k, n) { o[k] = (o[k] || 0) + (n === undefined ? 1 : n); }

/* `falls` is the balls that come down the channel past line 290, judged the same way.
 * one ball that came back: counted whole, and by the last thing it struck: [balls, straight through hands off, dead, short, under 250 ms] */
function judge(C, x, alone) {
  var f = fate(x.snap, 4), o = alone || (C.off[x.off] = C.off[x.off] || [0, 0, 0, 0, 0]), a = [1, f.lost && !f.touch, f.lost && f.window < 60, f.lost && f.window < 150, f.lost && f.window < 250], i;
  free(x.snap);
  for (i = 0; i < 5; i++) { if (!alone) C.back[i] += +!!a[i]; o[i] += +!!a[i]; }
  return f;
}

function play(careful) {
  var C = {ev: {}, sent: 0, to: {}, back: [0, 0, 0, 0, 0], off: {}, lost: 0, lane: 0, lostup: 0, lostupoff: {}, lostdead: 0, balls: [], play: 0,
    stuck: 0, tunnel: 0, escape: 0, scores: [], pc: [0, 0, 0, 0, 0], how: {}, cards: [], falls: [0, 0, 0, 0, 0]};
  var g, S, A, W, ball, x, lane, f, i, e, n, lastup, ax, ay, at, since;
  for (g = first; g < first + games; g++) {
    S = new Model(T, K, D.TAB);
    A = careful ? new Careful(S, g) : new Auto(S, g);
    W = new Tracker(S);
    ball = 0; lane = 0; lastup = null; at = -1; since = "serve";
    for (i = 0; i < rate * 60 * (careful ? 40 : 30); i++) {
      struck = null;
      var ks = A.keys();
      struck = null;
      var was = S.state === ST_PLAY ? line(S) : 999;
      S.step(ks);
      if (!eh && was < 290 && line(S) >= 290 && S.state === ST_PLAY && S.x > 35840 && S.x < 52480) judge(C, {snap: clone(S), off: ""}, C.falls);
      x = W.step();
      if (x) {
        C.sent++; add(C.to, x.to);
        lastup = null;
        if (x.to === "back") {
          f = judge(C, x);
          lastup = f; lastup.off = x.off;
        }
      }
      for (n = 0; n < S.ev.length; n++) {
        e = NAMES[S.ev[n] >> 8];
        if (e !== "FLIP") add(C.ev, e === "SLOT" ? (S.ev[n] & 8 ? "SLOT below" : "SLOT bus") : e);
        else { lastup = null; since = ["left", "right", "upper", "middle"][S.ev[n] & 255]; }
        if (/^(BUG|SPEAKER|SLING|OFFBUS|SWITCH|KICKBACK|EJECT)$/.test(e)) since = e.toLowerCase();
        if (e === "OUTLANE") lane = eh ? (S.ev[n] & 255) + 1 : 1;
        if (e === "SWITCH" || e === "KICKBACK" || e === "OFFBUS" || e === "SERVE") { lane = 0; lastup = null; }
        if (e === "PC") C.pc[S.ev[n] & 255]++;
        if (e === "DRAIN") {
          C.lost++; C.balls.push(ball / rate); ball = 0;
          if (lane) C.lane++; else add(C.how, since);
          if (!lane && lastup) { C.lostup++; add(C.lostupoff, lastup.off); if (lastup.window < 150) C.lostdead++; }
          lane = 0; lastup = null;
        }
      }
      if (eh ? S.state < 3 : S.state !== 1 && S.state !== 3 && S.state !== ST_OVER) { C.play++; ball++; }
      if (S.state === ST_PLAY && !(eh && S.reg === S.R.PLUNGER)) {
        if (S.cell(S.level, S.x, S.y)) C.tunnel++;
        if (at < 0 || ks & 3 || Math.abs(S.x - ax) + Math.abs(S.y - ay) > 1024) { ax = S.x; ay = S.y; at = S.t; }
        else if (S.t - at > 5 * rate) { C.stuck++; at = -1; (C.where = C.where || []).push([g, S.x / 256, line(S)]); S.vx += 300; S.vy -= 500; }
      } else at = -1;
      if (S.state === ST_OVER) break;
    }
    C.scores.push(S.score);
    if (!eh) C.cards.push(S.cards.reduce(function (a, b) { return a + b; }));
  }
  C.reverts = S.reverts;
  return C;
}

/* no games: every flip there is, from 64 feeds, and where each went */
function sweep() {
  var v = 140 / rate, out = {}, i, feeds;
  function put(x, ln, vx, vy, held) {
    var S = new Model(T, K, D.TAB), n;
    if (held) for (n = 0; n < 40; n++) S.step(held);
    if (eh) S.serve();
    S.x = Math.floor(x * 256); S.y = Math.floor(ln * 307.2); S.vx = Math.floor(vx * v * 256); S.vy = Math.floor(vy * v * 256);
    S.state = ST_PLAY; S.fresh = 0;
    if (!eh) { S.cards = [0, 1, 0, 1, 0]; S.gate = 1; S.bug_on = 0; S.bug_t = 1 << 30; }
    else { S.gate = 0; }
    S.reg = S.region(S.x, S.y);
    return S;
  }
  function cradle(i, secs) {
    var S = put(160, 300, 0, 0, 0), F = S.FL[i], a = (F.rest + F.dir * F.swing) & 1023, c = S.COS[a] / 16384, s = S.SIN[a] / 16384, n;
    S = put(F.px / 256 + 20 * c - 16 * s * F.dir, (F.py / 256 + 20 * s + 16 * c * F.dir) / 1.2, 0, 0, F.key);
    for (n = 0; n < secs * rate; n++) S.step(F.key);
    return S;
  }
  function over(S, i) {
    var F = S.FL[i], rx = S.x - F.px, ry = S.y - F.py, a = F.rest & 1023, u, top;
    if (S.state !== ST_PLAY || Math.abs(rx) > 17920 || Math.abs(ry) > 17920) return false;
    u = (rx * S.COS[a] + ry * S.SIN[a]) >> 14; top = ((ry * S.COS[a] - rx * S.SIN[a]) >> 14) * F.dir;
    return u > 512 && u < F.len + 768 && top > 0 && top < F.rb + 2304;
  }
  for (i = 0; i < (eh ? 2 : 4); i++) if (i !== 2) {
    var hub = T.flippers[i].px / 256, d = i ? -1 : 1, C = {flips: 0, sent: 0, to: {}, back: [0, 0, 0, 0, 0], off: {}, got: {}}, w;
    feeds = [];
    [4, 4.021, 4.043, 4.064, 4.086, 4.107].forEach(function (s) { feeds.push(function () { return cradle(i, s); }); });
    for (w = 0; w < 4; w += 0.25) (function (w) {
      if (i === 3) { feeds.push(function () { return put(301, 300, 0, w); }); feeds.push(function () { return put(288, 352, 0, w); }); feeds.push(function () { return put(292, 345, 0, w); }); return; }
      feeds.push(function () { return i ? put(eh ? hub + 60 : 296, eh ? 480 : 462, 0, w) : put(eh ? 42 : 49, 480, 0, w); });
    })(w);
    if (i < 2) [6, 10, 14, 18, 22, 26, 30].forEach(function (x) { [0.5, 1, 1.5, 2, 2.5, 3].forEach(function (w) { feeds.push(function () { return put(hub + d * x, 495, d * 0.15, w); }); }); });
    feeds.forEach(function (feed) {
      var S = feed(), F = S.FL[i], seen = 0, n, N, W, q, x, k, got, hold = Math.floor(0.29 * rate);
      for (n = 0; n < rate * 5; n++) {
        if (over(S, i)) {
          seen++; C.flips++;
          N = clone(S); W = new Tracker(N, i < 2 ? [0, 1] : [i]); x = null; got = {};
          for (q = 0; q < 5 * rate && !x; q++) {
            struck = null;
            N.step(q < hold ? F.key : 0);
            x = W.step();
            for (k = 0; k < N.ev.length; k++) got[NAMES[N.ev[k] >> 8] === "SLOT" ? "SLOT" + (N.ev[k] & 8 ? " below" : "") : NAMES[N.ev[k] >> 8]] = 1;
          }
          free(N);
          for (k in got) add(C.got, k);
          if (x) {
            C.sent++; add(C.to, x.to === "taken" ? "taken " + x.state : x.to);
            if (x.to === "back") judge(C, x);
          }
        } else if (seen && (S.state !== ST_PLAY || line(S) < 440 === i < 2)) break;
        S.step(0);
      }
    });
    out[["left", "right", "upper", "middle"][i]] = C;
  }
  return out;
}
/* the five drops from the bus, hands off (kchecks.py's bus_drop): is the ball in the left lane, and for how long a key saves it */
function drops() {
  return T.slots.map(function (x) {
    var S = new Model(T, K, D.TAB), N, n, lane = 0, f;
    S.x = x; S.y = T.drop_y; S.vx = 0; S.vy = K.DROP_V; S.state = ST_PLAY; S.fresh = 0; S.bug_on = 0; S.bug_t = 1 << 30; S.kickback = 0;
    N = clone(S);
    for (n = 0; n < rate * 8 && N.state === ST_PLAY; n++) { N.step(0); if (N.ev.some(function (e) { return e >> 8 === E.OUTLANE; })) lane = 1; }
    f = fate(S, 8);
    return {lane: lane, x: Math.round(f.x), window: Math.round(f.window), touch: f.touch};
  });
}
/* kchecks.py's falls(): the balls that come down 640K's channel in a game's first six minutes, 40 a game at most. [balls, no key saves
 * it for 60 ms, for 150 ms, straight through hands off, balls lost, lost straight from there] */
function falls() {
  var out = [0, 0, 0, 0], g, S, A, i, was, f, n, N;
  for (g = first; g < first + games; g++) {
    S = new Model(T, K, D.TAB); A = new Auto(S, g);
    n = 0;
    for (i = 0; i < rate * 360 && S.state !== ST_OVER; i++) {
      was = S.state === ST_PLAY ? line(S) : 999;
      S.step(A.keys());
      if (S.state === ST_PLAY && was < 290 && line(S) >= 290 && S.x >= 35840 && S.x <= 52480 && n < 40) {
        n++;
        N = clone(S); f = fate(N, 2.5, 300); free(N);
        out[0]++; out[1] += f.lost && f.window < 60 ? 1 : 0; out[2] += f.lost && f.window < 150 ? 1 : 0; out[3] += f.lost && !f.touch ? 1 : 0;
      }
    }
  }
  return out;
}
var res = {};
if (mode === "play" || mode === "both") res.play = play(0);
if (mode === "falls") res.falls = falls();
if (mode === "careful" || mode === "both") res.careful = play(1);
if (mode === "sweep") res.sweep = sweep();
if (mode === "sweep" && !eh) res.drops = drops();
console.log(JSON.stringify(res));
