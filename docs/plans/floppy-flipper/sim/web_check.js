/* Drive the page's own Game object under node: there is no browser on the
 * build machine, so this is the only look at what flipper.html draws.
 *
 *     node docs/plans/floppy-flipper/sim/web_check.js [outdir]
 *
 * It takes the data and the two scripts OUT OF flipper.html (so it tests the
 * built page, not the sources), plays a few thousand frames with a simple
 * robot on the keys, checks that the ball is never outside the view and that
 * nothing throws, and, given an outdir, writes some frames as PPM pictures
 * (320x200; a tube shows them 1.2 times as tall). A second autoplay holds every
 * prop, lamp and clip to the records and the model's state (PROPS, LAMPS AND
 * CLIPS, below), and every clip is staged from every camera line. It does not test the DOM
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
// =====================================================================================
// PROPS, LAMPS AND CLIPS: a second autoplay over several games, with restarts at awkward
// moments, against an ORACLE that reads the records (art/props/props.json, as the page
// carries them) and the model's state and keeps its own event clock - one that is not the
// model's, so a clock that starts again cannot fool both. What is compared is what was
// DRAWN: a pixel prop's box in the frame as drawProps leaves it, a lamp's two palette
// entries, the moon's place. Every frame the page's pose is compared; the drawn picture
// at every serve, every frame after a restart, every frame with a kick, and each 35th.
// =====================================================================================
var propsFail = 0;
(function () {
  var g = new UI.Game(DATA), s = g.sim, K = s.K, STEPS = UI.STEPS, T = g.table, EVN = FF.EV;
  var N = 0, evN = {}, flags = {}, i, f;
  var step0 = s.step;
  s.step = function (k) {                               // the oracle's clock: steps taken, never set back
    var j, e;
    step0.call(s, k);
    N += 1;
    for (j = 0; j < s.ev.length; j++) {
      e = s.ev[j];
      evN[e] = N; evN["any" + (e >> 8)] = N;
      flags[FF.EV_NAMES[e >> 8]] = 1;
    }
  };
  function since(code, arg) {
    var k = arg === "any" ? "any" + code : code * 256 + arg;
    return k in evN ? N - evN[k] : 1e9;
  }
  function derived() {                                  // props.json derived_states, read off the model
    var m = s.mode, o, d, j;
    if (s.state === FF.ST_OVER || (s.bonus_hold && s.state === FF.ST_DRAINED) || s.tilted) o = 0;
    else if (s.state === FF.ST_PLAY && s.reg === s.R.PLUNGER && s.gate) o = 1;
    else if (m) o = 2;
    else if (s.lock_lit) o = 3;
    else if (s.hole_lit) o = 4;
    else if (s.skill_t && s.state === FF.ST_PLAY) o = 5;
    else o = 6;
    d = {always: 1, obj: o, want_lane: (o === 1 || o === 5) ? s.skill_lane : -1,
         want_arrows: (o === 2 && (m === 1 || m === 3)) ? 1 : 0,
         want_ramp: (o === 6 || (o === 2 && (m === 1 || m === 3))) ? 1 : 0,
         want_jackpot: (o === 3 || o === 4 || (o === 2 && m === 2)) ? 1 : 0,
         want_bumpers: (o === 2 && m === 4) ? 1 : 0, want_standups: (o === 2 && m === 5) ? 1 : 0,
         want_lock: (s.lock_lit && (o === 2 || o === 3)) ? s.locks + 1 : 0, want_mode: o === 4 ? s.next_mode : 0};
    for (j = 0; j < 3; j++) d["hit_bumper_" + j] = since(EVN.BUMPER, j) < 20 ? 1 : 0;
    for (j = 0; j < 4; j++) d["hit_standup_" + j] = since(EVN.STANDUP, j) < 32 ? 1 : 0;
    return d;
  }
  function lit(r, d, slow) {                            // a `light` rule's answer
    function test(t) {
      if (!t) return 0;
      var n = t[0], k = n.indexOf("["), v = n in d ? d[n] : (k > 0 ? s[n.slice(0, k)][parseInt(n.slice(k + 1), 10)] : s[n]);
      return t[1] === "ge" ? (v >= t[2] ? 1 : 0) : t[1] === "eq" ? (v === t[2] ? 1 : 0) :
             t[1] === "bit" ? (v >> t[2]) & 1 : t[1] === "nz" ? (v ? 1 : 0) : (v ? 0 : 1);
    }
    if (!r) return 0;
    if (r[0] === "steady") return test(r[1]);
    if (r[0] === "blink") {
      if (!test(r[2])) return test(r[3]);
      return r[1] === "slow" ? ((Math.floor(s.t / (12 * STEPS)) & 1) ? 0 : 1) : (Math.floor(s.t / 23) & 1);
    }
    if (since(EVN[r[2].slice(3)], r[3]) < r[1] * STEPS) return 1;
    return lit(r[4], d, slow);
  }
  function wantPose(p, d) {                             // a pixel prop's pose, by its record
    var ev, v;
    if (p.events && p.events.length) {
      ev = p.events[0];
      return since(EVN[ev.ev.slice(3)], ev.arg) < ev.frames[0] * STEPS ? p.poses.indexOf(ev.play[0]) : 0;
    }
    if (p.kind === "spinner") {
      ev = parseInt(p.id.replace(/[^0-9]/g, ""), 10);
      v = s.spin_v[ev];
      if (v > (K.SPIN_UNIT >> 3)) return p.poses.indexOf("blur");
      return v ? Math.floor(s.spin_a[ev] * 4 / K.SPIN_UNIT) & 3 : 0;
    }
    if (p.kind === "plunger") {
      return s.state === FF.ST_PLAY && s.reg === s.R.PLUNGER ? Math.floor(s.charge * p.poses.length / (K.PL_MAX + 1)) : 0;
    }
    if (p.light) return lit(p.light, d, 1);
    return 0;
  }
  // what drawProps left in the frame, before any sprite went over it; where the moon went
  var after = new Uint8Array(320 * 200), moonAt = null, drawProps0 = g.drawProps, sprite0 = g.sprite;
  g.drawProps = function () { drawProps0.call(g); after.set(g.frame); };
  g.sprite = function (sp, x, y) { if (sp === g.moonSprite) moonAt = [x, y]; sprite0.call(g, sp, x, y); };
  var bad = [], counts = {pose: 0, drawn: 0, lamps: 0, moon: 0, serves: 0, restarts: 0, games: 0, kicks: 0, atServe: {}};
  function fail(what) { propsFail += 1; if (bad.length < 10) bad.push("frame " + f + " (game " + counts.games + ", t " + s.t + "): " + what); }
  function look(why) {                                  // the drawn picture against the oracle
    var d = derived(), j, p, want, y, x, sy, o, lm, c, on, mp;
    g.render();
    for (j = 0; j < g.props.length; j++) {
      p = g.props[j];
      want = wantPose(DATA.props[j], d);
      if (why === "serve" && want) counts.atServe[p.id + ":" + p.poses[want]] = (counts.atServe[p.id + ":" + p.poses[want]] || 0) + 1;
      for (y = 0; y < p.h; y++) {
        sy = p.y + y - g.cam;
        if (sy < 0 || sy >= 200) continue;
        o = y * p.w * p.poses.length + want * p.w;
        for (x = 0; x < p.w; x++) {
          if (after[sy * 320 + p.x + x] !== p.px[o + x]) { fail(p.id + " is not drawn as `" + p.poses[want] + "` (" + why + ")"); y = p.h; break; }
        }
      }
      counts.drawn += 1;
    }
    for (j = 0; j < DATA.lamps.length; j++) {
      lm = DATA.lamps[j];
      c = [g.pal[lm.core * 3], g.pal[lm.core * 3 + 1], g.pal[lm.core * 3 + 2]].join();
      on = c === lm.on.join() ? 1 : (c === lm.off.join() ? 0 : -1);
      if (on !== lit(DATA.lampRules[j], d)) fail("lamp " + j + " (" + lm.name + ") is drawn " + on + " (" + why + ")");
      counts.lamps += 1;
    }
    mp = T.moon.pos[s.moon];
    if (!moonAt || moonAt[0] !== (mp[0] >> 8) + g.moonSprite.dx || moonAt[1] !== lineOf(mp[1]) + g.moonSprite.dy) fail("the moon is not drawn at place " + s.moon);
    counts.moon += 1;
  }
  // ---- the clips: what showed, where the camera was
  var clipStat = {}, cur = null, clipBad = [], cs = 0, cm = -99, crev = 0, orev = 0, orevAt = [], clipSeen = -99;
  function whole() {                                    // is a display wholly in view?
    for (var j = 0; j < T.displays.length; j++) if (g.cam <= T.displays[j][1] - 6 && g.cam + 200 >= T.displays[j][3] + 6) return true;   // (with its frame and two lines: CLIP_ART)
    return false;
  }
  function clipDone() {
    if (!cur) return;
    var st = clipStat[cur.name] = clipStat[cur.name] || {n: 0, timed: 0, off: 0, last: 0, moved: 0};
    st.n += 1;
    st.off = Math.max(st.off, cur.off);
    st.moved = Math.max(st.moved, cur.moved);
    if (cur.timed) {
      st.timed += 1;
      if (cur.max === g.clips[cur.k].frames - 1) st.last += 1;
      else if (!cur.cut) { propsFail += 1; if (clipBad.length < 6) clipBad.push(cur.name + " started in a timed hold at frame " + cur.f0 + " and reached frame " + cur.max + " of " + (g.clips[cur.k].frames - 1)); }
    }
    cur = null;
  }
  function clipLook(cam0) {
    var k = g.clipFrame(), atRest;
    if (cur && (g.clip !== cur.k || g.clipT0 !== cur.t0)) clipDone();
    if (g.clip < 0) return;
    clipSeen = f;
    if (!cur) cur = {k: g.clip, name: g.clips[g.clip].name, t0: g.clipT0, f0: f, max: -1, off: 0, moved: 0, cut: 0,
                     timed: s.state === FF.ST_HOLE || s.state === FF.ST_WORM};
    if (k < cur.max) { propsFail += 1; if (clipBad.length < 6) clipBad.push(cur.name + " went back from frame " + cur.max + " to " + k); }
    cur.max = Math.max(cur.max, k);
    cur.moved += Math.abs(g.cam - cam0);
    atRest = g.cam === cam0 && f - cur.f0 >= 12;      // still, and not for the wait before a turn at the clip's start
    if (!whole()) {
      cur.off += 1;
      if (atRest) { propsFail += 1; if (clipBad.length < 6) clipBad.push(cur.name + ": the camera rests at line " + g.cam + " with no display whole in view (frame " + f + ", state " + s.state + ")"); }
    }
  }
  function camLook(cam0) {                              // the judder check, as above
    var sg = g.cam > cam0 ? 1 : (g.cam < cam0 ? -1 : 0);
    if (!sg) return;
    if (cs && sg !== cs && f - cm < 12 && !(s.state === FF.ST_PLAY && ((s.vy * 4 / 256) / 1.2) * sg > 4)) {
      if (f - clipSeen < 12) {                          // one of the two moves was made for a clip
        crev += 1; propsFail += 1;
        if (clipBad.length < 6) clipBad.push("the camera reverses at frame " + f + ": " + cam0 + ">" + g.cam);
      } else {
        orev += 1;
        if (orevAt.length < 4) orevAt.push(f + ":" + cam0 + ">" + g.cam);
      }
    }
    cs = sg; cm = f;
  }
  function again() {                                    // a new game: the oracle's events are of the old one
    if (cur) cur.cut = 1;
    g.restart(); evN = {}; counts.restarts += 1; fresh = 3; hold = 0; cs = 0;
  }
  var hold = 0, fresh = 3, keys, ln, x, d, j, cam0, nudge = 0, gm;
  var total = 90000;
  for (f = 0; f < total; f++) {
    keys = 0;
    if (s.reg === s.R.PLUNGER && s.gate && s.state === FF.ST_PLAY) { hold += 1; if (hold > 10 && hold < 36 + ((counts.games + counts.restarts) * 3) % 8) keys |= 4; }
    else hold = 0;
    ln = lineOf(s.y); x = s.x >> 8;
    gm = counts.games + counts.restarts;                // every game is played another way: a good robot, one whose
    if (s.state === FF.ST_PLAY && ln > (gm % 3 === 2 ? 546 : 520) && ln < 566 && s.vy > 0) {      // left flipper sleeps, one that flips late
      if (x >= 150) keys |= 2; else if (gm % 3 !== 1) keys |= 1;
    }
    if (s.state === FF.ST_PLAY && ln > 345 && ln < 392 && x > 236 && x < 262 && s.vy > 0) keys |= 2;
    if ((counts.games + counts.restarts) % 4 === 3 && s.ball === 2 && s.state === FF.ST_PLAY && !s.gate && !s.tilted && ln < 500) {
      nudge += 1;                                       // a game in four tilts its second ball
      if (nudge % 12 < 2) keys |= 8;
    }
    flags = {};
    cam0 = g.cam;
    g.advance(keys);
    d = derived();
    for (j = 0; j < g.props.length; j++) {
      if (g.propPose(g.props[j]) !== wantPose(DATA.props[j], d)) fail(g.props[j].id + ": the page's pose is " + g.propPose(g.props[j]) + ", the record and the state say " + wantPose(DATA.props[j], d));
      counts.pose += 1;
    }
    if (flags.SERVE) { counts.serves += 1; look("serve"); }
    else if (fresh > 0 || flags.SLING || flags.KICKBACK || flags.JACKPOT || f % 35 === 0) look(fresh > 0 ? "a new game" : "sample");
    else g.render();
    if (fresh > 0) fresh -= 1;
    if (flags.SLING) counts.kicks += 1;
    clipLook(cam0);
    camLook(cam0);
    if (s.state === FF.ST_OVER && g.clip < 0) { counts.games += 1; again(); }
    else if (flags.SLING && counts.kicks % 40 === 7) again();        // R while a slingshot stands kicked
    else if (f % 4999 === 2500) again();                             // R at any moment
  }
  clipDone();
  console.log("props, lamps and the moon against the records and the model's state, " + total + " frames, " + counts.games +
    " games played out, " + counts.restarts + " restarts, " + counts.serves + " serves: " + counts.pose + " poses compared, " +
    counts.drawn + " drawn props, " + counts.lamps + " drawn lamps, " + counts.moon + " moons: " + (bad.length ? propsFail + " wrong" : "all as the records say"));
  bad.forEach(function (b) { console.log("   " + b); });
  console.log("   poses other than a prop's first that a serve found (and the state called for): " + (JSON.stringify(counts.atServe)));
  console.log("clips in that autoplay (times shown; those begun in a timed hold, and how many of them reached their last frame; " +
    "worst game frames with no display whole in view; most lines the camera moved under one):");
  Object.keys(clipStat).sort().forEach(function (k) {
    var st = clipStat[k];
    console.log("   " + k + ": " + st.n + " shown; timed " + st.timed + ", to the last frame " + st.last + "; off-screen at worst " + st.off +
      " frames (" + (st.off * 12 / 35).toFixed(1) + " of the clip's); camera " + st.moved + " lines");
  });
  clipBad.forEach(function (b) { console.log("   " + b); });
  console.log("   camera reversals inside 12 frames in that autoplay, with a clip on or just off: " + crev +
    "; with none (the ordinary camera, under this robot: a ball that rose fast and stopped at the view's top edge): " + orev +
    (orevAt.length ? " (" + orevAt.join(" ") + ")" : ""));
}());
// =====================================================================================
// EVERY CLIP, STAGED: the autoplay seldom locks three balls or shoots the hole in Gravity
// Shift, so each capture is set up by writing the rules' words and the ball's place (the
// next step is then the model's own capture), from every camera line that shows the ball.
// Checked: the clip the events call for is the one shown; it reaches its last frame
// before the ball is let go; on every frame the camera is still (the first 12 apart: it
// may be waiting out a turn) a display is whole in view; the ball's place is in view when
// it is let go; the camera does not reverse.
// =====================================================================================
(function () {
  var T = DATA.table, scenes = [], worst = {}, bad = [], n = 0, H = T.hole, hl = lineOf(H.y), k, c;
  var jk = DATA.lamps.map(function (l) { return l.name; }).indexOf("jackpot"), JK = DATA.lamps[jk], jkLit = 0, jkBad = 0, jkAfter = 0;
  function cams(line) { var o = [], v; for (v = Math.max(0, line - 199); v <= Math.min(400, line); v += 7) o.push(v); o.push(Math.min(400, line)); return o; }
  function hole(name, clip, words) { cams(hl).forEach(function (cm) { scenes.push({name: name, clip: clip, x: H.x, y: H.y, cam: cm, words: words, out: words.lock_lit ? lineOf(T.plunger.rest_y) : hl}); }); }
  hole("the hole", "blackhol", {});
  hole("the hole, open (a mode starts)", "blackhol", {hole_lit: 1});
  hole("the hole in Gravity Shift (a jackpot)", "jackpot", {mode: 2, mode_t: 2000});
  hole("a lock", "lock", {lock_lit: 1, locks: 0});
  hole("the third lock (the Singularity)", "singular", {lock_lit: 1, locks: 2});
  T.worms.forEach(function (w, wi) {
    cams(lineOf(w.y)).forEach(function (cm) {
      scenes.push({name: "wormhole " + w.name, clip: "wormhole", x: w.x, y: w.y, cam: cm, words: {}, out: lineOf(T.worms[1 - wi].y)});
    });
  });
  scenes.forEach(function (sc) {
    var g = new UI.Game(DATA), s = g.sim, f, w, cam0, max = -1, off = 0, sg, ls = 0, lm = -99, rev = 0, shown = "", state0, rest = 0, on;
    for (f = 0; f < 80; f++) g.advance(0);              // (the first ball's launch clip plays out in the lane)
    s.x = sc.x; s.y = sc.y; s.vx = 0; s.vy = 0; s.level = 0; s.gate = 0; s.reg = 0; s.cool_hole = 0; s.cool_worm = 0;
    for (w in sc.words) s[w] = sc.words[w];
    g.cam = sc.cam; g.camGoal = sc.cam; g.camDir = 0;
    for (f = 0; f < 400; f++) {
      cam0 = g.cam;
      state0 = s.state;
      g.advance(0);
      g.render();
      if (f === 0) {
        shown = g.clip < 0 ? "none" : g.clips[g.clip].name;
        if (s.state !== FF.ST_HOLE && s.state !== FF.ST_WORM) { bad.push(sc.name + ": the staged ball was not captured"); break; }
      }
      sg = g.cam > cam0 ? 1 : (g.cam < cam0 ? -1 : 0);
      if (sg) { if (ls && sg !== ls && f - lm < 12) rev += 1; ls = sg; lm = f; }
      if (sc.clip === "jackpot" || sc.clip === "singular") {             // a jackpot lights its lamp for 52 frames
        w = g.pal[JK.core * 3] === JK.on[0] && g.pal[JK.core * 3 + 1] === JK.on[1] && g.pal[JK.core * 3 + 2] === JK.on[2];
        if (f < 52 && !(w && g.lampStates()[jk] && g.lampStatesPage()[jk])) { bad.push(sc.name + " from line " + sc.cam + ": the jackpot lamp is not lit on frame " + f); jkBad += 1; }
        if (f < 52) jkLit += 1;
        if (f >= 52 && f < 104 && w !== !!g.lampStates()[jk]) bad.push(sc.name + ": the jackpot lamp as drawn is not as its rule says on frame " + f);
        if (f >= 52 && f < 104 && w) jkAfter += 1;
      }
      if (s.state === FF.ST_HOLE || s.state === FF.ST_WORM) {
        max = Math.max(max, g.clipFrame());
        on = false;
        for (k = 0; k < T.displays.length; k++) if (g.cam <= T.displays[k][1] - 6 && g.cam + 200 >= T.displays[k][3] + 6) on = true;
        if (!on) {
          off += 1;
          if (g.cam === cam0 && f >= 12) bad.push(sc.name + " from line " + sc.cam + ": the camera rests at " + g.cam + " with no display whole in view");
        }
      } else if (state0 === FF.ST_HOLE || state0 === FF.ST_WORM) {      // let go on this frame
        rest = f;
        c = g.clips.filter(function (q) { return q.name === sc.clip; })[0];
        if (shown !== sc.clip) bad.push(sc.name + " from line " + sc.cam + ": the clip shown was " + shown + ", not " + sc.clip);
        if (max !== c.frames - 1) bad.push(sc.name + " from line " + sc.cam + ": the clip reached frame " + max + " of " + (c.frames - 1));
        if (sc.out < g.cam + UI.CAM.SHOW || sc.out >= g.cam + 200 - UI.CAM.SHOW) bad.push(sc.name + " from line " + sc.cam + ": the ball comes out at line " + sc.out + " with the view at " + g.cam);
      } else if (rest && f - rest > 60) break;
    }
    if (rev) bad.push(sc.name + " from line " + sc.cam + ": the camera reverses " + rev + " times");
    worst[sc.name] = worst[sc.name] || {clip: sc.clip, off: 0, from: 0, n: 0};
    worst[sc.name].n += 1;
    if (off > worst[sc.name].off) { worst[sc.name].off = off; worst[sc.name].from = sc.cam; }
    n += 1;
  });
  console.log("every clip staged, " + n + " captures from every seventh camera line that shows the ball: " +
    (bad.length ? bad.length + " FAULTS" : "each showed its clip to the last frame, a display whole in view whenever the camera had come to rest, the ball in view when let go, no reversal"));
  Object.keys(worst).forEach(function (k2) {
    console.log("   " + k2 + " (" + worst[k2].clip + "), " + worst[k2].n + " camera lines: at worst " + worst[k2].off + " game frames (" +
      (worst[k2].off * 12 / 35).toFixed(1) + " of the clip's) with no display whole in view, starting from line " + worst[k2].from);
  });
  console.log("   the jackpot lamp (" + jk + ", DAC " + JK.core + " and " + JK.halo + ") in the jackpot's and the Singularity's captures: lit as drawn, by its record and by the page's logic on " +
    (jkLit - jkBad) + " of " + jkLit + " frames inside 52 of the event; lit on " + jkAfter + " frames of the 52 after (the wanted shot's blink, where it is wanted)");
  bad.slice(0, 12).forEach(function (b) { console.log("   " + b); });
  propsFail += bad.length;
}());
if (propsFail) { console.log("FAIL: props, lamps or clips (above)"); process.exitCode = 1; }
console.log("lamps: the records' rules against the page's lamp logic, 44 lamps over " + frames + " frames: " + lampBad +
  " disagreements" + (lampAt.length ? " (" + lampAt.join(", ") + ")" : ""));
if (lampBad) process.exit(1);
if (offscreen || reversals) process.exit(1);
