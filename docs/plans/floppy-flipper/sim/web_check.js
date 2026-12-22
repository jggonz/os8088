/* Drive the page's own Game object under node: there is no browser on the
 * build machine, so this is the only look at what flipper.html draws.
 *
 *     node docs/plans/floppy-flipper/sim/web_check.js [outdir]
 *
 * It takes the data and the two scripts OUT OF flipper.html (so it tests the
 * built page, not the sources), plays a few thousand frames with a simple
 * robot on the keys, checks that the ball is never outside the view and that
 * nothing throws, and, given an outdir, writes some frames as PPM pictures
 * (320x200; a tube shows them 1.2 times as tall). It does not test the DOM
 * code in attach(): keys, the canvas, the HUD and the timing loop are
 * unverified until a person opens the page.
 */
"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
var html = fs.readFileSync(process.env.FLIPPER_HTML || path.join(__dirname, "flipper.html"), "utf8");
function between(a, b, from) {
  var i = html.indexOf(a, from || 0), j = html.indexOf(b, i + a.length);
  return [html.slice(i + a.length, j), j];
}
var d = between('<script id="data" type="application/json">', "</script>");
var e = between("<script>", "</script>", d[1]);
var u = between("<script>", "</script>", e[1]);
var DATA = JSON.parse(d[0]);
var sandbox = {console: console, Buffer: Buffer, Math: Math};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(e[0], sandbox, {filename: "ffsim.js (from flipper.html)"});
vm.runInContext(u[0], sandbox, {filename: "ffui.js (from flipper.html)"});
var FF = sandbox.FFSim, UI = sandbox.FFUI;
var game = new UI.Game(DATA);
var S = game.sim;
var out = process.argv[2];
var out32 = new Uint32Array(320 * 200);

function ppm(name) {
  game.render();
  game.toRGBA(out32);
  var buf = Buffer.alloc(15 + 320 * 200 * 3);
  buf.write("P6\n320 200\n255\n", 0, "ascii");
  for (var i = 0; i < 64000; i++) {
    buf[15 + i * 3] = out32[i] & 255;
    buf[15 + i * 3 + 1] = (out32[i] >> 8) & 255;
    buf[15 + i * 3 + 2] = (out32[i] >> 16) & 255;
  }
  fs.writeFileSync(path.join(out, name + ".ppm"), buf);
}

function lineOf(y) { return Math.floor(((y >> 2) * 54613) / 65536) >> 6; }
var lampBad = 0, lampAt = [];
var reversals = 0, turned = 0, cuts = 0, lastSign = 0, lastMove = -99, reversalAt = [];
var frames = 30000, offscreen = 0, camMoves = {}, held = 0, seen = {}, worst = 0, shots = 0, objectives = {}, said = {};
var want = {40: "plunger", 150: "launch"};
for (var f = 0; f < frames; f++) {
  var keys = 0;
  if (S.reg === S.R.PLUNGER && S.gate && S.state === FF.ST_PLAY) { held += 1; if (held > 10 && held < 40) keys |= 4; }
  else held = 0;
  var ln = lineOf(S.y), x = S.x >> 8;
  if (S.state === FF.ST_PLAY && ln > 520 && ln < 566 && S.vy > 0) {       // flip at anything that comes down
    if (x < 150) keys |= 1; else keys |= 2;
  }
  if (S.state === FF.ST_PLAY && ln > 345 && ln < 392 && x > 236 && x < 262 && S.vy > 0) keys |= 2;
  var cam0 = game.cam;
  game.advance(keys);
  var la = game.lampStates(), lb = game.lampStatesPage(), li;
  for (li = 0; li < lb.length; li++) {
    if ((la[li] ? 1 : 0) !== (lb[li] ? 1 : 0)) { lampBad += 1; if (lampAt.length < 6) lampAt.push("frame " + f + " lamp " + li); }
  }
  var dc = Math.abs(game.cam - cam0);
  camMoves[dc] = (camMoves[dc] || 0) + 1;
  // THE JUDDER CHECK: the camera may rest, or move one way. A move against the last move's
  // direction within 12 frames of it is a reversal (the plan, 5.2: never trickle, never
  // turn back within a move); a move of more than 24 lines in a frame is a cut.
  var sgn = game.cam > cam0 ? 1 : (game.cam < cam0 ? -1 : 0);
  if (dc > 24) cuts += 1;
  if (sgn) {
    if (lastSign && sgn !== lastSign && f - lastMove < 12) {
      // allowed only when the BALL has turned and the camera is going after it at speed
      var vlines = (S.vy * 4 / 256) / 1.2;
      if (S.state === FF.ST_PLAY && vlines * sgn > 4) turned += 1;
      else { reversals += 1; if (reversalAt.length < 6) reversalAt.push(f + ":" + cam0 + ">" + game.cam); }
    }
    lastSign = sgn; lastMove = f;
  }
  if (S.state === FF.ST_PLAY) {
    var on = lineOf(S.y) - game.cam;
    if (on < 0 || on >= 200) offscreen += 1;
    worst = Math.max(worst, game.speed);
  }
  game.render();
  var o = game.objective();
  objectives[o.hud.replace(/[0-9,]+/g, "N")] = 1;
  if (o.big[0].length > 10 || o.big[1].length > 10 || o.small[0].length > 16 || o.small[1].length > 16) {
    console.log("an objective line is too long for the display: " + JSON.stringify(o));
    process.exit(1);
  }
  if (game.message) {
    said[game.message.hud] = 1;
    if (game.message.a.length > 16 || game.message.b.length > 16) {
      console.log("a message line is too long for the display: " + JSON.stringify(game.message));
      process.exit(1);
    }
  }
  for (var i = 0; i < S.ev.length; i++) seen[FF.EV_NAMES[S.ev[i] >> 8]] = 1;       // (the frame's last step only)
  if (S.state === FF.ST_WORM) seen.WORM = 1;
  if (S.state === FF.ST_DRAINED) seen.DRAIN = 1;
  if (out) {
    if (want[f]) ppm("frame-" + want[f]);
    if (f % 600 === 599 && shots < 12) { ppm("frame-" + (f + 1)); shots += 1; }
    if (S.level === 1 && !seen._ramp) { seen._ramp = 1; ppm("frame-on-ramp"); }
    if (S.state === FF.ST_HOLE && !seen._hole) { seen._hole = 1; ppm("frame-in-hole"); }
    if (game.message && !seen._msg && game.cam > 300) { seen._msg = 1; ppm("frame-message"); }
    if (S.mode && !seen._mode) { seen._mode = 1; ppm("frame-mode"); }
    if (S.bonus_hold && S.state === FF.ST_DRAINED && !seen._bonus) { seen._bonus = 1; ppm("frame-bonus"); }
  }
  if (S.state === FF.ST_OVER) { if (out) ppm("frame-game-over"); game.restart(); }
}
if (out) { game.showMap = true; ppm("frame-collision-map"); game.showMap = false; }
var speeds = Object.keys(camMoves).map(Number).sort(function (a, b) { return a - b; });
console.log(frames + " frames of the built page's Game under node: no exception");
console.log("ball outside the view on " + offscreen + " frames; fastest ball " + worst.toFixed(1) + " px a frame");
console.log("camera: " + reversals + " reversals inside 12 frames (and " + turned + " turns after a ball that itself " +
  "turned and is moving that way at over 4 lines a frame), " + cuts + " cuts, in " + frames + " frames" +
  (reversalAt.length ? "  (first at frame:from>to " + reversalAt.join(" ") + ")" : ""));
console.log("camera moved by (lines a frame: frames): " + speeds.map(function (s) { return s + ": " + camMoves[s]; }).join(", "));
console.log(Object.keys(objectives).length + " objectives shown:");
Object.keys(objectives).sort().forEach(function (k) { console.log("   " + k); });
console.log(Object.keys(said).length + " messages shown; the last log: " + JSON.stringify(game.log));
console.log("score " + S.score + "; events seen: " + Object.keys(seen).filter(function (k) { return k[0] !== "_"; }).sort().join(" "));
// THE CAMERAS, one after another over the same kind of play (key K on the page)
function camStats(mode, n) {
  var g = new UI.Game(DATA), s = g.sim, hold = 0, f, keys, ln, x, c0, sg, on;
  var r = {moved: 0, starts: 0, rev: 0, turns: 0, play: 0, full: 0, worst: 0, fastest: 0};
  var ls = 0, lm = -99, moving = false;
  g.camMode = mode;
  for (f = 0; f < n; f++) {
    keys = 0;
    if (s.reg === s.R.PLUNGER && s.gate && s.state === FF.ST_PLAY) { hold += 1; if (hold > 10 && hold < 40) keys |= 4; } else hold = 0;
    ln = lineOf(s.y); x = s.x >> 8;
    if (s.state === FF.ST_PLAY && ln > 520 && ln < 566 && s.vy > 0) keys |= x < 150 ? 1 : 2;
    if (s.state === FF.ST_PLAY && ln > 345 && ln < 392 && x > 236 && x < 262 && s.vy > 0) keys |= 2;
    c0 = g.cam;
    g.advance(keys);
    sg = g.cam > c0 ? 1 : (g.cam < c0 ? -1 : 0);
    r.moved += Math.abs(g.cam - c0);
    r.fastest = Math.max(r.fastest, Math.abs(g.cam - c0) > 40 ? 0 : Math.abs(g.cam - c0));
    if ((sg !== 0) !== moving) { moving = sg !== 0; r.starts += 1; }
    if (sg) {
      if (ls && sg !== ls && f - lm < 12) {
        if (s.state === FF.ST_PLAY && ((s.vy * 4 / 256) / 1.2) * sg > 4) r.turns += 1; else r.rev += 1;
      }
      ls = sg; lm = f;
    }
    if (s.state === FF.ST_PLAY) {
      on = lineOf(s.y) - g.cam;
      r.play += 1;
      if (on >= 6 && on < 194) r.full += 1;
      r.worst = Math.max(r.worst, on < 0 ? -on : (on > 199 ? on - 199 : 0));
    }
  }
  return r;
}
var badCam = 0, cm;
console.log("cameras over 20000 frames of autoplay each (lines a second; starts and stops a minute; reversals " +
  "inside 12 frames; turns after a ball that turned; ball fully on screen; worst lines outside; fastest move):");
for (cm = 0; cm < UI.CAM_MODES.length; cm++) {
  var cr = camStats(cm, 20000);
  console.log("  " + (cm + 1) + " " + UI.CAM_MODES[cm].split(" (")[0] + ": " + (cr.moved / (20000 / 35)).toFixed(0) + " lines/s, " +
    (cr.starts / (20000 / 35 / 60)).toFixed(0) + " starts+stops/min, " + cr.rev + " reversals, " + cr.turns + " turns, " +
    (100 * cr.full / cr.play).toFixed(1) + "% on screen, worst " + cr.worst + " outside, fastest " + cr.fastest + " lines a frame");
  if (cr.rev) badCam = 1;
}
if (badCam) { console.log("FAIL: a camera reverses inside 12 frames"); process.exit(1); }
// the 70 steps a second trial (key H): it must run, and come back
(function () {
  var g = new UI.Game(DATA), f, hold = 0, s, keys, off = 0;
  g.setRate(70);
  for (f = 0; f < 6000; f++) {
    s = g.sim; keys = 0;
    if (s.reg === s.R.PLUNGER && s.gate && s.state === FF.ST_PLAY) { hold += 1; if (hold > 10 && hold < 40) keys |= 4; } else hold = 0;
    if (s.state === FF.ST_PLAY && lineOf(s.y) > 520 && lineOf(s.y) < 566 && s.vy > 0) keys |= (s.x >> 8) < 150 ? 1 : 2;
    g.advance(keys);
    if (s.state === FF.ST_PLAY && (lineOf(s.y) < g.cam || lineOf(s.y) >= g.cam + 200)) off += 1;
  }
  console.log("70 steps a second: 6000 frames, " + g.sim.t + " steps, score " + g.sim.score + ", ball off the view on " + off + " frames");
  if (g.sim.t !== 12000) { console.log("FAIL: the 70 Hz trial did not take two steps a frame"); process.exit(1); }
  g.setRate(140);
  g.advance(0);
  if (g.sim.t !== 4) { console.log("FAIL: back at 140 the game does not take four steps a frame"); process.exit(1); }
}());
console.log("lamps: the records' rules against the page's lamp logic, 44 lamps over " + frames + " frames: " + lampBad +
  " disagreements" + (lampAt.length ? " (" + lampAt.join(", ") + ")" : ""));
if (lampBad) process.exit(1);
if (offscreen || reversals) process.exit(1);
