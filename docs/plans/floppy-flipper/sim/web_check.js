/* Drive the page's own Game object under node: there is no browser on the
 * build machine, so this is the only look at what flipper.html draws.
 *
 *     node docs/plans/floppy-flipper/sim/web_check.js [outdir]
 *
 * It takes the data and the two scripts OUT OF flipper.html (so it tests the
 * built page, not the sources), plays a few thousand frames with a simple
 * robot on the keys, checks that nothing throws and that the ball is not
 * outside the view for more than OUT_RUN frames together (it reports every
 * frame it is, and the longest run: the owner's word, 2026-12-22, is that a
 * frame or two lost at the ball's top speed and caught up is acceptable),
 * holds the skill shot's page to sim/DISPLAY-SKILL.md and the plunger's
 * notches to where the ball then goes, and, given an outdir, writes some frames as PPM pictures
 * (320x200; a tube shows them 1.2 times as tall). A second autoplay holds every
 * prop, lamp and clip to the records and the model's state (PROPS, LAMPS AND
 * CLIPS, below), and every clip is staged from every camera line. THE COVER LAYER is read
 * back off the picture on every frame of the three autoplays (coverLook). ATTRACT AND HELP are
 * attract_help_check.js, called near the end. It does not test the DOM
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
var OUT_RUN = 3;                                        // frames together the ball's line may be outside the view
var outRun = 0, outWorst = 0, outLines = 0, outAt = [];
function outLook(g, f, tag) {                           // the ball's line against the view, after a frame
  var s = g.sim, on;
  if (s.state !== FF.ST_PLAY) { outRun = 0; return; }
  on = lineOf(s.y) - g.cam;
  if (on >= 0 && on < 200) { outRun = 0; return; }
  offscreen += 1; outRun += 1;
  outWorst = Math.max(outWorst, outRun);
  outLines = Math.max(outLines, on < 0 ? -on : on - 199);
  if (outAt.length < 6) outAt.push(tag + " frame " + f + ": line " + on + " of the view, the ball at " + ((s.vy * 4 / 256) / 1.2).toFixed(1) + " lines a frame");
}
// THE SKILL SHOT'S PAGE (sim/DISPLAY-SKILL.md), read back off the lower display's dots by a second
// reading of the rule: which lane is filled, which holds the aim, what the words are.
var SK = UI.SKILL, skill = {frames: 0, bad: [], plunges: 0, right: 0, wrong: [], aimNow: -9, lit: 0, dim: 0, shown: {}};
function skillLook(g, f) {
  var s = g.sim, K = s.K, d = g.dots[1], k, r, c, v, fill, ball, lane = -1, aim = -9, lv = [0, 5, 10, 15];
  var rest = s.state === FF.ST_PLAY && !!s.gate && s.y > g.table.plunger.rest_y - K.PL_REST && s.vy > -64 && s.vy < 64;
  var up = rest && g.clip < 0;
  if (up !== g.skillPage()) skill.bad.push("frame " + f + ": the page is " + (g.skillPage() ? "up" : "not up") + " with the ball " + (rest ? "at rest" : "not at rest") + " in the lane and clip " + g.clip);
  if (!up) { skill.aimNow = -9; return; }
  skill.frames += 1;
  var notch = s.charge ? Math.floor((s.charge - 1) / K.PL_STEP) : -1;
  var wantAim = notch < 0 ? -9 : 2 - notch;             // the lane that notch sends the ball to; -1 the orbit
  var bright = (Math.floor(s.t / 23) & 1) === 1;
  for (k = 0; k < 3; k++) {
    fill = 0; ball = 0;
    for (r = 1; r < 7; r++) for (c = 3; c < 13; c++) {
      v = d[(SK.y + r) * 64 + SK.x + 16 * k + c];
      if (r >= 2 && r < 6 && c >= 6 && c < 10) { if ((c === 7 || c === 8) && (r === 3 || r === 4) && v === 15) ball += 1; }
      else if (v) fill += 1;
    }
    if (fill === 44) { if (lane >= 0) skill.bad.push("frame " + f + ": two lanes are filled"); lane = k; }
    else if (fill) skill.bad.push("frame " + f + ": lane " + (k + 1) + " is neither filled nor hollow (" + fill + " dots)");
    // the aim's mark: a bright core, in a hollow lane with bright dots above it (a ball), in a filled lane
    // with DARK dots above it (a hole in the fill)
    v = d[(SK.y + 2) * 64 + SK.x + 16 * k + 7];
    if (ball === 4 && (fill === 44 ? v === 0 : v === 15)) aim = k;
    v = d[(SK.y + 3) * 64 + SK.x + 16 * k + 4];         // a dot of the fill, clear of the aim
    if (k === s.skill_lane && v !== (bright ? 15 : 5)) skill.bad.push("frame " + f + ": the wanted lane's fill is " + v + " with its lamp " + (bright ? "lit" : "dark"));
  }
  if (d[(SK.y + 4) * 64 + 3] === 15) aim = -1;          // the arrow past the lanes
  if (lane !== s.skill_lane) skill.bad.push("frame " + f + ": lane " + (lane + 1) + " is the filled one, lane " + (s.skill_lane + 1) + " is wanted");
  if (aim !== wantAim) skill.bad.push("frame " + f + ": the aim shows " + aim + ", the pull's notch is " + notch);
  if (bright) skill.lit += 1; else skill.dim += 1;
  // the words: row 10 to 14 is PLUNGE FOR in the 3 x 5 font from dot 12, and nothing else is on those rows
  var word = "PLUNGE FOR", F3 = DATA.font3, x = 12, q, g3, want10 = {};
  for (q = 0; q < word.length; q++) {
    g3 = (F3[word.charAt(q)] || F3[" "]).split("/");
    for (r = 0; r < 5; r++) for (c = 0; c < 3; c++) if (g3[r].charAt(c) === "1") want10[(10 + r) * 64 + x + c] = 1;
    x += 4;
  }
  for (r = 10; r < 15; r++) for (c = 0; c < 64; c++) {
    if ((d[r * 64 + c] ? 1 : 0) !== (want10[r * 64 + c] ? 1 : 0)) { skill.bad.push("frame " + f + ": the words are not PLUNGE FOR at dot " + c + "," + r); r = 99; break; }
  }
  skill.aimNow = aim;
  skill.shown[s.skill_lane + ":" + aim] = 1;
}
// THE COVER LAYER (sim/ffcover.py; art/eh-cover-vga.png is the page's `cover`): the picture read back after
// a frame is drawn. With the ball ON THE FLOOR no pixel of the layer may show a ball's colour (64 to 79),
// anywhere in the view; every other pixel of the ball's frame must show the ball; and ON THE RAMP every
// pixel of its frame must - a ball up there is never cut. Counted besides: how often a floor ball lies on
// the layer, and whether it does in the frame next to a change of its LEVEL - the last frame on the floor
// before it goes up, the first on the floor after it comes down (the layer's two ends are laid so that
// a ball changing level is out of its reach: ehart.ramp_lift).
var cov = {floor: 0, ramp: 0, on: 0, cut: 0, most: 0, bad: [], n: 0, changes: 0, seenChange: 0, worstChange: 0, where: {}, at: []};
function coverBad(msg) { cov.n += 1; if (cov.bad.length < 8) cov.bad.push(msg); }
function coverLook(g, tag) {
  var s = g.sim, b = g.lastBall, fr = g.frame, C = g.cover, cam = g.cam, st = g._cov || (g._cov = {level: -1, on: 0});
  var x, y, q, by, v, i, j, sx, sy, wy, bit, on = 0;
  if (g.help || g.attract || s.state !== FF.ST_PLAY || !b) { st.level = -1; return; }
  if (b.floor !== (s.level === 0)) coverBad(tag + ": the ball is drawn as " + (b.floor ? "on the floor" : "on the ramp") + " at level " + s.level);
  if (s.level === 0) {
    cov.floor += 1;
    for (y = 0; y < 200; y++) {
      for (q = 0; q < 40; q++) {
        by = C[(cam + y) * 40 + q];
        if (!by) continue;
        for (x = 0; x < 8; x++) {
          v = fr[y * 320 + q * 8 + x];
          if ((by & (128 >> x)) && v >= 64 && v < 80) coverBad(tag + ": a cover pixel shows the ball at x " + (q * 8 + x) + " line " + (cam + y));
        }
      }
    }
  } else cov.ramp += 1;
  for (j = 0; j < b.h; j++) {
    wy = b.oy + j; sy = wy - cam;
    if (sy < 0 || sy >= 200 || wy < 0 || wy >= 600) continue;
    for (i = 0; i < b.w; i++) {
      v = b.src[b.base + j * b.w + i]; sx = b.ox + i;
      if (v === 255 || sx < 0 || sx >= 320) continue;
      bit = C[wy * 40 + (sx >> 3)] & (128 >> (sx & 7));
      if (bit) on += 1;
      if (bit && s.level === 0) continue;
      if (fr[sy * 320 + sx] !== 64 + v) coverBad(tag + ": the ball " + (s.level ? "ON THE RAMP " : "") + "is cut at x " + sx + " line " + wy + (bit ? " (a cover pixel)" : " (no cover there)"));
    }
  }
  if (s.level === 0 && on) { cov.on += 1; cov.cut += on; cov.most = Math.max(cov.most, on); }
  if (s.level === 0 && b.cut !== on) coverBad(tag + ": the page left " + b.cut + " pixels to the table, " + on + " of the ball's lie on the layer");
  if (st.level >= 0 && st.level !== s.level) {
    cov.changes += 1;
    var k = (s.level ? "up at the mouth" : ((s.x >> 8) < 80 ? "down at the wire's end" : "back out of the mouth"));
    cov.where[k] = (cov.where[k] || 0) + 1;
    var cutThen = s.level ? st.on : on;                   // (in the one of the two frames that has it on the floor)
    if (cutThen) { cov.seenChange += 1; cov.worstChange = Math.max(cov.worstChange, cutThen); if (cov.at.length < 6) cov.at.push(tag + ", " + k + ": " + cutThen + " pixels, the ball at x " + (s.x >> 8) + " line " + lineOf(s.y)); }
  }
  st.level = s.level; st.on = on;
}
// ... and the promise the aim makes: the first top lane a plunged ball enters (or the left orbit lane,
// if it comes round the arch and down it first) is the one the page showed on the frame before.
var flight = null;
function flightLook(g, f, aimBefore) {
  var s = g.sim, i, e, got = null;
  for (i = 0; i < frameEv.length; i++) if ((frameEv[i] >> 8) === FF.EV.PLUNGE) { flight = {aim: aimBefore, f: f}; skill.plunges += 1; }
  if (!flight) return;
  for (i = 0; i < frameEv.length; i++) { e = frameEv[i]; if ((e >> 8) === FF.EV.TOPLANE && got === null) got = e & 255; }
  if (got === null && !s.gate && s.reg === s.R.ORBIT_L && s.vy > 0 && lineOf(s.y) > 200) got = -1;
  if (got === null && (s.state !== FF.ST_PLAY || f - flight.f > 400)) got = -7;
  if (got === null) return;
  if (got === flight.aim) skill.right += 1;
  else if (skill.wrong.length < 6) skill.wrong.push("plunged at frame " + flight.f + " aiming " + flight.aim + ", went to " + got);
  else skill.wrong.push("");
  flight = null;
}
var want = {84: "plunger", 150: "launch"};
var plunged = 0, frameEv = [];
(function () {                                          // every event of a frame's steps, not only its last step's
  var step1 = S.step;
  S.step = function (k) { step1.call(S, k); for (var j = 0; j < S.ev.length; j++) frameEv.push(S.ev[j]); };
}());
for (var f = 0; f < frames; f++) {
  var keys = 0;
  if (S.reg === S.R.PLUNGER && S.gate && S.state === FF.ST_PLAY) { held += 1; if (held > 80 && held < 83 + (plunged * 13) % 46) keys |= 4; }
  else { if (held) plunged += 1; held = 0; }            // (80 frames: the launch clip plays out; then a pull of 2 to 47 frames)
  var ln = lineOf(S.y), x = S.x >> 8;
  if (S.state === FF.ST_PLAY && ln > 520 && ln < 566 && S.vy > 0) {       // flip at anything that comes down
    if (x < 150) keys |= 1; else keys |= 2;
  }
  if (S.state === FF.ST_PLAY && ln > 345 && ln < 392 && x > 236 && x < 262 && S.vy > 0) keys |= 2;
  var cam0 = game.cam, aim0 = skill.aimNow;
  frameEv = [];
  game.advance(keys);
  flightLook(game, f, aim0);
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
  outLook(game, f, "first autoplay,");
  if (S.state === FF.ST_PLAY) worst = Math.max(worst, game.speed);
  game.render();
  coverLook(game, "first autoplay, frame " + f);
  skillLook(game, f);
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
  if (out && game.skillPage() && !seen._skill0) { seen._skill0 = 1; ppm("frame-skill-page"); }
  if (out && game.skillPage() && game.plungerPull() === 5 && !seen._skill1) { seen._skill1 = 1; ppm("frame-skill-pull"); }
  if (S.state === FF.ST_OVER) { if (out) ppm("frame-game-over"); game.restart(); flight = null; }
}
if (out) { game.showMap = true; ppm("frame-collision-map"); game.showMap = false; }
var speeds = Object.keys(camMoves).map(Number).sort(function (a, b) { return a - b; });
console.log(frames + " frames of the built page's Game under node: no exception");
console.log("fastest ball " + worst.toFixed(1) + " px a frame");
console.log("the skill shot's page (DISPLAY-SKILL.md): up on " + skill.frames + " frames (" + skill.lit + " bright, " + skill.dim +
  " dim), " + Object.keys(skill.shown).length + " of the 15 pairs of wanted lane and aim seen; " +
  (skill.bad.length ? skill.bad.length + " FAULTS" : "the one filled lane is the wanted one, it pulses with its lamp, the aim is the pull's notch, the words are PLUNGE FOR"));
skill.bad.slice(0, 6).forEach(function (b) { console.log("   " + b); });
console.log("the aim's promise: " + skill.plunges + " plunges, " + skill.right + " went first to the lane (or the orbit) the page showed" +
  (skill.wrong.length ? "; " + skill.wrong.length + " did NOT: " + skill.wrong.filter(String).join("; ") : ""));
console.log("camera: " + reversals + " reversals inside 12 frames (and " + turned + " turns after a ball that itself " +
  "turned and is moving that way at over 4 lines a frame), " + cuts + " cuts, in " + frames + " frames" +
  (reversalAt.length ? "  (first at frame:from>to " + reversalAt.join(" ") + ")" : ""));
console.log("camera moved by (lines a frame: frames): " + speeds.map(function (s) { return s + ": " + camMoves[s]; }).join(", "));
console.log(Object.keys(objectives).length + " objectives shown:");
Object.keys(objectives).sort().forEach(function (k) { console.log("   " + k); });
console.log(Object.keys(said).length + " messages shown; the last log: " + JSON.stringify(game.log));
console.log("score " + S.score + "; events seen: " + Object.keys(seen).filter(function (k) { return k[0] !== "_"; }).sort().join(" "));
// THE PLUNGER AND THE PAGE, STAGED: a fresh game for every length of pull from one frame to 47 (4 to 188
// steps: every notch, and held against the stop), with each lane wanted in turn. The launch's clip plays
// out first (the page must not be up under it, and must be up after it); then, every frame of the pull,
// the page is read back as above; then the ball is followed to the first top lane it enters.
(function () {
  var n, g, s, f, aim0, k, r0 = skill.right, p0 = skill.plunges, f0 = skill.frames, under = 0, early = 0;
  for (n = 1; n <= 47; n++) {
    g = new UI.Game(DATA); s = g.sim;
    (function (s1) { var st = s1.step; s1.step = function (q) { st.call(s1, q); for (var j = 0; j < s1.ev.length; j++) frameEv.push(s1.ev[j]); }; }(s));
    flight = null; skill.aimNow = -9;
    for (f = 0; f < 500; f++) {
      k = (f >= 90 && f < 90 + n) ? 4 : 0;
      if (f === 1) s.skill_lane = n % 3;
      aim0 = skill.aimNow;
      frameEv = [];
      g.advance(k);
      g.render();
      if (f > 2 && f < 60 && g.clip >= 0 && g.skillPage()) under += 1;
      if (f >= 75 && f < 90 && !g.skillPage()) early += 1;
      skillLook(g, "pull " + n + ", " + f);
      flightLook(g, f, aim0);
      if (f > 90 + n && !flight) break;
    }
  }
  // a pull begun UNDER the launch's clip ends the clip: the page is up from the first frame of the pull
  g = new UI.Game(DATA); s = g.sim;
  for (f = 0; f < 12; f++) g.advance(0);
  var clipWas = g.clip >= 0 ? g.clips[g.clip].name : "none";
  g.advance(4);
  var cut = g.clip < 0 && g.skillPage();
  console.log("the plunger and the page, staged: 47 pulls of 1 to 47 frames, each lane wanted in turn: the page read back on " +
    (skill.frames - f0) + " frames; " + (skill.right - r0) + " of " + (skill.plunges - p0) + " balls went first where the page's aim said; " +
    Object.keys(skill.shown).length + " of the 15 pairs of wanted lane and aim seen; the page up under the launch's clip on " + under +
    " frames, not up after it on " + early + "; a pull begun under the clip (" + clipWas + ") " + (cut ? "ends it and brings the page up" : "DOES NOT end it"));
  if (under || early || !cut || clipWas !== "launch") { skill.bad.push("the page and the launch's clip"); }
}());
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
  if (cr.rev && cm === 1) badCam = 1;                   // DEAD ZONE is the game's camera; the other four are kept
}                                                       // beside it for comparison, and are only reported
if (badCam) { console.log("FAIL: the DEAD ZONE camera reverses inside 12 frames"); process.exit(1); }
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
  var oPl = {pose: 0, at: -1e9};                        // the plunger's way back, by the oracle's own clock
  function pullOf() {
    return s.state === FF.ST_PLAY && s.reg === s.R.PLUNGER && s.charge ? Math.floor((2 * s.charge + K.PL_STEP - 1) / K.PL_STEP) : 0;
  }
  s.step = function (k) {                               // the oracle's clock: steps taken, never set back
    var j, e, pull = pullOf();
    step0.call(s, k);
    N += 1;
    for (j = 0; j < s.ev.length; j++) if ((s.ev[j] >> 8) === EVN.PLUNGE) oPl = {pose: pull, at: N};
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
    if (p.kind === "plunger") {                         // (the record's `state`: two poses a notch; then its way back)
      if (pullOf()) return pullOf();
      return N - oPl.at < 4 ? oPl.pose >> 1 : (N - oPl.at < 8 ? oPl.pose >> 2 : 0);
    }
    if (p.light) return lit(p.light, d, 1);
    return 0;
  }
  // what drawProps left in the frame, before any sprite went over it; where the moon went
  var after = new Uint8Array(320 * 200), moonAt = null, drawProps0 = g.drawProps, sprite0 = g.sprite;
  g.drawProps = function () { drawProps0.call(g); after.set(g.frame); };
  g.sprite = function (sp, x, y) { if (sp === g.moonSprite) moonAt = [x, y]; sprite0.call(g, sp, x, y); };
  var bad = [], counts = {pose: 0, drawn: 0, lamps: 0, moon: 0, serves: 0, restarts: 0, games: 0, kicks: 0, atServe: {}, pulls: {}, snaps: 0};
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
    g.restart(); evN = {}; oPl = {pose: 0, at: -1e9}; counts.restarts += 1; fresh = 3; hold = 0; cs = 0;
  }
  var hold = 0, fresh = 3, keys, ln, x, d, j, cam0, nudge = 0, gm, awake;
  var total = 90000;
  for (f = 0; f < total; f++) {
    keys = 0;
    if (s.reg === s.R.PLUNGER && s.gate && s.state === FF.ST_PLAY) { hold += 1; if (hold > 10 && hold < 13 + (counts.serves * 7) % 44) keys |= 4; }
    else hold = 0;                                      // (a pull of 2 to 45 frames: every notch, and held at the stop)
    ln = lineOf(s.y); x = s.x >> 8;
    gm = counts.games + counts.restarts;                // every game is played another way: a good robot, one that
    awake = gm % 3 !== 1 || (((f / 140) | 0) & 3) === 0;                 // sleeps three seconds in every four (so that
    if (awake && s.state === FF.ST_PLAY && ln > (gm % 3 === 2 ? 546 : 520) && ln < 566 && s.vy > 0) {     // games are played OUT:
      if (x >= 150) keys |= 2; else keys |= 1;          // with the plunger's notches the robot whose left flipper
    }                                                   // slept kept its ball), one that flips late
    if (awake && s.state === FF.ST_PLAY && ln > 345 && ln < 392 && x > 236 && x < 262 && s.vy > 0) keys |= 2;
    if ((counts.games + counts.restarts) % 4 === 3 && s.ball === 2 && s.state === FF.ST_PLAY && !s.gate && !s.tilted && ln < 500) {
      nudge += 1;                                       // a game in four tilts its second ball
      if (nudge % 12 < 2) keys |= 8;
    }
    flags = {};
    cam0 = g.cam;
    g.advance(keys);
    outLook(g, f, "second autoplay,");
    if (pullOf()) {                                     // drawn: the ball is drawn on the cap, as the record says
      counts.pulls[pullOf()] = (counts.pulls[pullOf()] || 0) + 1;
      if (g.ballDy() !== DATA.props.filter(function (q) { return q.kind === "plunger"; })[0].ball_dy[pullOf()]) fail("the ball is not drawn on the plunger's cap in pull " + pullOf());
    } else if (g.ballDy()) fail("the ball is drawn off its place with the plunger at rest");
    if (flags.PLUNGE) counts.snaps += 1;
    d = derived();
    for (j = 0; j < g.props.length; j++) {
      if (g.propPose(g.props[j]) !== wantPose(DATA.props[j], d)) fail(g.props[j].id + ": the page's pose is " + g.propPose(g.props[j]) + ", the record and the state say " + wantPose(DATA.props[j], d));
      counts.pose += 1;
    }
    if (flags.SERVE) { counts.serves += 1; look("serve"); }
    else if (fresh > 0 || flags.SLING || flags.KICKBACK || flags.JACKPOT || f % 35 === 0 || pullOf() || N - oPl.at < 12) look(fresh > 0 ? "a new game" : "sample");
    else g.render();
    coverLook(g, "second autoplay, frame " + f);
    if (fresh > 0) fresh -= 1;
    if (flags.SLING) counts.kicks += 1;
    clipLook(cam0);
    camLook(cam0);
    if (s.state === FF.ST_OVER && g.clip < 0) { counts.games += 1; again(); }
    else if (flags.SLING && counts.kicks % 40 === 7) again();        // R while a slingshot stands kicked
    else if (f % 4999 === 2500) again();                             // R at any moment
  }
  if (cur) cur.cut = 1;                                 // a clip still running when the frames run out was not cut short
  clipDone();                                           // by the page (the run once ended 23 frames into a wormhole's)
  console.log("props, lamps and the moon against the records and the model's state, " + total + " frames, " + counts.games +
    " games played out, " + counts.restarts + " restarts, " + counts.serves + " serves: " + counts.pose + " poses compared, " +
    counts.drawn + " drawn props, " + counts.lamps + " drawn lamps, " + counts.moon + " moons: " + (bad.length ? propsFail + " wrong" : "all as the records say"));
  bad.forEach(function (b) { console.log("   " + b); });
  console.log("   poses other than a prop's first that a serve found (and the state called for): " + (JSON.stringify(counts.atServe)));
  console.log("   the plunger: frames drawn in each pull 1 to 8 (the picture compared on every one, and for 3 frames after each of " +
    counts.snaps + " launches): " + JSON.stringify(counts.pulls));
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
  function hole(name, clip, words) { cams(hl).forEach(function (cm) { scenes.push({name: name, clip: clip, x: H.x, y: H.y, cam: cm, words: words, out: words.locks === 2 ? 200 : words.lock_lit ? lineOf(T.plunger.rest_y) : hl}); }); }
  hole("the hole", "blackhol", {});
  hole("the hole, open (a mode starts)", "blackhol", {hole_lit: 1});
  hole("the hole in Gravity Shift (a jackpot)", "jackpot", {mode: 2, mode_t: 2000});
  hole("a lock", "lock", {lock_lit: 1, locks: 0});
  // (no ball comes out of the third lock's hold: a beat follows it, whose view is line 200's - RULES.md, FLIPPER-SPEC 94.2)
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
// ATTRACT AND HELP (sim/ATTRACT.md, sim/HELP.md): attract_help_check.js, on the same built page
var extraFail = require("./attract_help_check.js")(DATA, sandbox, lineOf);
if (extraFail) { console.log("FAIL: attract or help (above): " + extraFail + " wrong"); process.exitCode = 1; }
if (propsFail) { console.log("FAIL: props, lamps or clips (above)"); process.exitCode = 1; }
console.log("lamps: the records' rules against the page's lamp logic, 44 lamps over " + frames + " frames: " + lampBad +
  " disagreements" + (lampAt.length ? " (" + lampAt.join(", ") + ")" : ""));
if (lampBad) process.exit(1);
// A THIRD PLAY, for the camera alone: the model's own autoplayer (checks.py Auto), which cradles and flips
// from a zone over each flipper - other play than the robots above. Its keys are sim/trace.json's (make_trace.py),
// a scratch file: with none, this is skipped and said.
var thirdFrames = 0;
(function () {
  var p = path.join(__dirname, "trace.json"), tr, g, i, f;
  if (!fs.existsSync(p)) { console.log("no sim/trace.json: the camera was not run under the model's autoplayer"); return; }
  tr = JSON.parse(fs.readFileSync(p, "utf8"));
  g = new UI.Game(DATA);
  outRun = 0;
  for (f = 0; f + 4 <= tr.inputs.length; f += 4) {
    for (i = 0; i < 4; i++) g.steps(1, tr.inputs[f + i]);
    g.rollBall();
    g.frameTick();
    g.render();
    coverLook(g, "the model's autoplayer, frame " + f / 4);
    outLook(g, f / 4, "the model's autoplayer,");
    thirdFrames += 1;
  }
  console.log("the camera under the model's own autoplayer (trace.json): " + thirdFrames + " frames, score " + g.sim.score);
}());
// THE RULE'S KNOWN GAP, STAGED (CAMERA.md, step 8; the engine met it on 2 of 5,391 images): a ball creeping up
// at under 4 lines a frame at the view's top, inside TURN frames of a move DOWN, has step 6's move dropped by
// step 8 and goes out of the top of the view until the turn is allowed. No autoplay here meets it; this sets
// it up so that the figure is on record. Reported, not failed: the rule is the owner's choice as it stands.
(function () {
  var rows = [], v, g, s, f, on, out, lines, first;
  for (v = 1; v <= 4; v++) {
    g = new UI.Game(DATA); s = g.sim;
    for (f = 0; f < 4; f++) g.advance(0);
    s.x = 60 * 256; s.y = Math.round(240 * 1.2 * 256); s.vx = 0; s.vy = -Math.round(v * 1.2 * 256 / 4);
    s.level = 0; s.gate = 0; s.state = FF.ST_PLAY; s.reg = 0;
    g.cam = 240 - 9; g.camGoal = g.cam; g.camDir = 1; g.camMoved = g.camFrame;      // it moved down on the frame before
    out = 0; lines = 0; first = -1;
    for (f = 0; f < 40; f++) {
      g.advance(0);
      on = lineOf(s.y) - g.cam;
      if (on < 0) { out += 1; lines = Math.max(lines, -on); if (first < 0) first = f; }
    }
    rows.push(v + " lines a frame: out on " + out + " frames, " + lines + " lines at worst");
  }
  console.log("the rule's known gap, staged (a ball 9 lines from the view's top, rising, the frame after the view moved down): " + rows.join("; "));
}());
console.log("THE BALL AND THE VIEW, over the autoplays (" + (frames + 90000 + thirdFrames) + " frames): the ball's line outside the view on " + offscreen +
  " frames, at worst " + outWorst + " together and " + outLines + " lines out" + (outAt.length ? ":" : ""));
outAt.forEach(function (o) { console.log("   " + o); });
console.log("THE COVER LAYER, over the autoplays: a ball on the floor on " + cov.floor + " frames and on the ramp on " + cov.ramp +
  "; the floor ball lay on the layer on " + cov.on + " (" + (100 * cov.on / Math.max(1, cov.floor)).toFixed(1) + "%), " + cov.cut +
  " of its pixels left to the table, " + cov.most + " at most in a frame; " +
  (cov.n ? cov.n + " FAULTS" : "no cover pixel showed a ball's colour, no other pixel of a floor ball was missing, no ball on the ramp was cut"));
cov.bad.forEach(function (b) { console.log("   " + b); });
console.log("   the ball's level changed between two frames " + cov.changes + " times (" +
  Object.keys(cov.where).sort().map(function (k) { return cov.where[k] + " " + k; }).join(", ") + "); in the frame on the floor next to the change the ball lay on the layer at " +
  cov.seenChange + " of them" + (cov.seenChange ? " (" + cov.worstChange + " pixels at most)" : ": no change of level shows"));
cov.at.forEach(function (b) { console.log("      " + b); });
if (cov.n) { console.log("FAIL: the cover layer (above)"); process.exit(1); }
if (!cov.on || !cov.ramp) { console.log("FAIL: the cover layer was not exercised (no floor ball on it, or no ball on the ramp)"); process.exit(1); }
if (outWorst > OUT_RUN) { console.log("FAIL: the ball stayed outside the view for " + outWorst + " frames together (more than " + OUT_RUN + ")"); process.exit(1); }
if (skill.bad.length || skill.wrong.length) { console.log("FAIL: the skill shot's page (above)"); process.exit(1); }
if (reversals) process.exit(1);
