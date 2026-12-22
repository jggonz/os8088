/* ATTRACT AND HELP, checked on the built page's own Game under node. web_check.js calls this
 * with the data and the scripts it took out of flipper.html:
 *
 *     var fails = require("./attract_help_check.js")(DATA, sandbox, lineOf);
 *
 * It answers the number of things wrong, and prints what it found. sim/ATTRACT.md and
 * sim/HELP.md are the rules it holds the page to. What it cannot see: the DOM's key events
 * (attach()'s handler), which a browser run has to cover.
 */
"use strict";
module.exports = function (DATA, sandbox, lineOf) {
  var FF = sandbox.FFSim, UI = sandbox.FFUI, AT = sandbox.FFAttract, HP = sandbox.FFHelp;
  var fails = 0, said = 0;
  function bad(what) { fails += 1; if (said++ < 24) console.log("   WRONG: " + what); }
  function ok(test, what) { if (!test) bad(what); return !!test; }
  if (!AT || !HP || !DATA.attract || !DATA.help) { console.log("attract and help: NOT IN THE PAGE"); return 1; }

  /* web_check.js's robot: plunge, and flip at what comes down. THIS ROBOT NEED NEVER LOSE A BALL: the
   * model is exact and the robot is a rule, so "the robot's game" is one fixed game, and how long it
   * lasts is whatever that one game happens to be - with the plunger's notches it kept its first ball
   * for 30 minutes and its third for more than seven hours (no ball save in it and no fault: it flips
   * at everything that comes down, for ever). So a game that has to END is played by a robot that
   * TIRES: with `tired` it goes on plunging and leaves the flippers alone, and every ball then drains -
   * twice at most, the ball save being one a ball (checks.py (o)). */
  function robot(g, hold, tired) {
    var s = g.sim, keys = 0, ln = lineOf(s.y), x = s.x >> 8;
    if (s.reg === s.R.PLUNGER && s.gate && s.state === FF.ST_PLAY) {
      if (hold.n === 0) hold.serves = (hold.serves || 0) + 1;
      hold.n += 1;                                       // (with hold.vary each serve is another pull, through every notch)
      if (hold.n > 10 && hold.n < (hold.vary ? 13 + (hold.serves * 7) % 40 : 40)) keys |= 4;
    } else hold.n = 0;
    if (tired) return keys;
    if (s.state === FF.ST_PLAY && ln > 520 && ln < 566 && s.vy > 0) keys |= x < 150 ? 1 : 2;
    if (s.state === FF.ST_PLAY && ln > 345 && ln < 392 && x > 236 && x < 262 && s.vy > 0) keys |= 2;
    return keys;
  }
  var TIRES = 2100;                                      // frames of play before the robot leaves the flippers: a minute
  /* everything a game IS: the model's own numbers and small arrays (its tables are not state),
   * and what the page keeps beside it. The picture's own clock (idle), help and attract are not
   * in it: they are what is being switched. */
  function snap(g) {
    var s = g.sim, o = {}, k, v;
    for (k in s) {
      v = s[k];
      if (typeof v === "number" || typeof v === "boolean" || typeof v === "string") o[k] = v;
      else if (Array.isArray(v) && v.length <= 64 && (v.length === 0 || typeof v[0] === "number")) o[k] = v.slice();
    }
    return JSON.stringify([o, g.cam, g.camGoal, g.camDir, g.camMoved, g.camFrame, g.camLead, g.clip, g.clipT0, g.clipWant, g.clipT,
                           g.message, g.messageEnd, g.queue, g.evAt, g.flash, g.props.map(function (p) { return p.at; }),
                           g.pole, g.lastX, g.lastY, g.rollT, g.speed, g.heading, g.blurred, g.bvar, g.lfsr, g.log, g.tSeen]);
  }

  // ===================================================================== ATTRACT ==
  var groups = AT.parse(DATA.attract.chunk), D = DATA.attract;
  var top = DATA.table.framings[0][1], bottom = DATA.table.framings[DATA.table.framings.length - 1][1];
  (function () {
    var seen = {}, i, j, g, s, n = DATA.lamps.length;
    groups.forEach(function (gr, gi) {
      gr.lamps.forEach(function (l) { ok(!(l in seen), "lamp " + l + " is in two groups"); seen[l] = gi; });
      ok(gr.period >= 1 && gr.phase < gr.period && gr.steps.length >= 2 && gr.lamps.length <= 16, "group " + gi + " is malformed");
    });
    for (i = 0; i < n; i++) ok(i in seen, "lamp " + i + " (" + DATA.lamps[i].name + ") is in no group");
    ok(D.names.length === n && D.names.every(function (nm, k) { return nm === DATA.lamps[k].name; }), "the chunk numbers the lamps another way than the page");

    // ---- the camera, the lamps, the displays, over three round trips of the view and one whole lamp cycle
    g = new UI.Game(DATA); s = g.sim;
    ok(!g.attract, "a new Game is in attract without being asked (the other checks rely on it not being)");
    AT.enter(g);
    var pan = Math.ceil((bottom - top) / D.speed), round = 2 * (pan + D.hold), cycle = 1;
    function gcd(a, b) { return b ? gcd(b, a % b) : a; }
    groups.forEach(function (gr) { var c = gr.period * gr.steps.length; cycle = cycle * c / gcd(cycle, c); });
    var total = Math.max(3 * round + 50, cycle + 10), f, cam0, d, rest = 0, rests = [], dir = 0, turns = 0, moved = 0, legs = [];
    var lit0 = g.lampStates().slice(), lit, worst = 0, sum = 0, everOn = [], everOff = [], stepsSeen = groups.map(function () { return 0; });
    var k = groups.map(function () { return 0; }), drawnBad = 0, drawn = 0, ballPx = 0, pagesSeen = {}, t0 = s.t, changedMax = 0;
    for (i = 0; i < n; i++) { everOn.push(lit0[i]); everOff.push(!lit0[i]); }
    groups.forEach(function (gr, gi) {                    // image 0: every group at its first step
      gr.lamps.forEach(function (l, b) { ok(lit0[l] === ((gr.steps[0] >> b) & 1), "at the start group " + gi + " is not at its first step"); });
    });
    for (f = 1; f <= total; f++) {
      cam0 = g.cam;
      g.advance(f % 7 === 0 ? 3 : 0);                    // (a flipper key in attract moves nothing)
      d = g.cam - cam0;
      if (d === 0) rest += 1;
      else {
        ok(Math.abs(d) === D.speed || g.cam === top || g.cam === bottom, "image " + f + ": the view moved " + d + " lines, not " + D.speed);
        if (rest) { rests.push(rest); rest = 0; }
        if (dir && (d > 0 ? 1 : -1) !== dir) { turns += 1; legs.push(moved); moved = 0; }
        dir = d > 0 ? 1 : -1;
        moved += Math.abs(d);
      }
      if (d === 0 && dir) ok(g.cam === top || g.cam === bottom, "image " + f + ": the view rests at line " + g.cam + ", not at an end");
      // the lamps: a group steps on the images where (image + phase) is a multiple of its period, and only then
      lit = g.lampStates();
      var ch = 0;
      groups.forEach(function (gr, gi) {
        var due = (f + gr.phase) % gr.period === 0, any = 0;
        if (due) { k[gi] = (k[gi] + 1) % gr.steps.length; stepsSeen[gi] += 1; }
        gr.lamps.forEach(function (l, b) {
          if (lit[l] !== lit0[l]) { any = 1; ch += 1; }
          if (lit[l] !== ((gr.steps[k[gi]] >> b) & 1)) bad("image " + f + ": lamp " + l + " is not at its group's step " + k[gi]);
        });
        if (any && !due) bad("image " + f + ": group " + gi + " changed off its beat");
      });
      for (i = 0; i < n; i++) { if (lit[i]) everOn[i] = 1; else everOff[i] = 1; }
      worst = Math.max(worst, ch); sum += ch;
      changedMax = Math.max(changedMax, g.attract.changed);
      lit0 = lit.slice();
      // as DRAWN, on a sample: each lamp's two palette entries; no ball; both panels the same words
      if (f % 11 === 0 || f < 40) {
        g.render();
        for (i = 0; i < n; i++) {
          var lm = DATA.lamps[i], c = [g.pal[lm.core * 3], g.pal[lm.core * 3 + 1], g.pal[lm.core * 3 + 2]].join();
          var h = [g.pal[lm.halo * 3], g.pal[lm.halo * 3 + 1], g.pal[lm.halo * 3 + 2]].join();
          drawn += 1;
          if (c !== (lit[i] ? lm.on : lm.off).join() || h !== (lit[i] ? lm.halo_on : lm.halo_off).join()) drawnBad += 1;
        }
        for (i = 0; i < g.frame.length; i++) if (g.frame[i] >= 64 && g.frame[i] < 80) ballPx += 1;
        for (i = 0; i < 1536; i++) if (g.dots[0][i] !== g.dots[1][i]) { bad("image " + f + ": the two displays differ"); break; }
        var pg = AT.page(g);
        pagesSeen[pg.a + " / " + pg.b] = 1;
        ok(pg.a.length <= 16 && pg.b.replace("{HIGH}", "999,999,999").length <= 16, "a display line is too long: " + JSON.stringify(pg));
        for (j = 0; j < g.props.length; j++) if (g.propPose(g.props[j]) !== 0) { bad("image " + f + ": prop " + g.props[j].id + " is not at rest"); break; }
      }
    }
    ok(s.t === t0, "the model took " + (s.t - t0) + " steps in attract");
    ok(drawnBad === 0, drawnBad + " of " + drawn + " lamps were not drawn as the show has them");
    ok(ballPx === 0, "a ball was drawn in attract (" + ballPx + " pixels)");
    ok(rests.length >= 5 && rests.every(function (r) { return r === D.hold; }), "the rests are " + rests.slice(0, 8).join(",") + " images, not " + D.hold);
    ok(legs.length >= 4 && legs.slice(1).every(function (l) { return l === bottom - top; }), "the pans are " + legs.join(",") + " lines, not " + (bottom - top));
    ok(worst === D.worst && changedMax === D.worst, "the most lamps changed on one image is " + worst + ", and attract.json says " + D.worst);
    stepsSeen.forEach(function (c, gi) { ok(c >= 2 * groups[gi].steps.length - 1, "group " + gi + " (" + D.groups[gi] + ") made " + c + " steps: not its whole sequence twice"); });
    for (i = 0; i < n; i++) ok(everOn[i] && everOff[i], "lamp " + i + " (" + DATA.lamps[i].name + ") is never " + (everOn[i] ? "dark" : "lit"));
    ok(Object.keys(pagesSeen).length === D.display.filter(function (p) { return p.when !== "high"; }).length, "the display showed " + Object.keys(pagesSeen).length + " pages before any game");
    console.log("attract: " + total + " images with no step of the model and no ball drawn. The view goes " + (bottom - top) + " lines in " + pan +
      " images (" + (pan / UI.FPS).toFixed(2) + " s) at " + D.speed + " an image, rests " + D.hold + " images (" + Math.round(1000 * D.hold / UI.FPS) +
      " ms) at each end, " + turns + " turns; " + groups.length + " lamp groups each on its own beat through its whole sequence, every one of " + n +
      " lamps both lit and dark; at most " + worst + " lamps change on an image (" + (sum / total).toFixed(2) + " on average); " + drawn +
      " drawn lamps as the show has them; the displays' pages: " + Object.keys(pagesSeen).join(" | "));
  }());

  // ---- a game starts from attract, wherever the view is, and the page goes back to attract after it
  (function () {
    var g = new UI.Game(DATA), s = g.sim, hold = {n: 0}, f, cam0, i, over = -1, entered = -1, served = 0, maxStep = 0, score, from, leave;
    g.autoAttract = true;
    AT.enter(g);
    for (f = 0; f < 137; f++) g.advance(0);              // part of the way up
    cam0 = g.cam;
    from = cam0;
    ok(cam0 > top && cam0 < bottom, "the staged start is not in mid pan (line " + cam0 + ")");
    ok(AT.key(g, "Space", true) === true && g.attract && g.attract.leaving, "Space did not ask for a game from attract");
    ok(g.cam === cam0, "asking for a game moved the view from " + cam0 + " to " + g.cam + " at once");
    ok(AT.key(g, "Space", true) === true && AT.key(g, "Space", false) === true, "the key that started the game was let through while still down");
    for (f = 0; f < 40 && g.attract; f++) {              // the view runs to the plunger; then the game begins
      cam0 = g.cam;
      g.advance(4);                                      // (the plunger's key, held: it must reach nothing yet)
      maxStep = Math.max(maxStep, Math.abs(g.cam - cam0));
      if (g.attract) ok(s.t === 0 || s.state === FF.ST_OVER, "the model stepped before the view was at the plunger");
    }
    leave = f;
    ok(!g.attract && leave <= Math.ceil((bottom - top) / UI.CAM.CHASE) + 1, "attract did not end within " + (Math.ceil((bottom - top) / UI.CAM.CHASE) + 1) + " images of the key");
    ok(maxStep <= UI.CAM.CHASE && maxStep > D.speed, "the view went to the plunger at " + maxStep + " lines an image");
    ok(lineOf(DATA.table.plunger.rest_y) >= g.cam + 50 && lineOf(DATA.table.plunger.rest_y) <= g.cam + 150 || g.cam === bottom, "the game began with the plunger outside the camera's zone");
    ok(s.t === 0 && s.score === 0 && s.ball === 1, "the game that began is not a new one");
    ok(AT.key(g, "Space", true) === false, "the starting key is still swallowed after it came up and the game began");
    var flips = 0, kk;
    for (f = 0; f < 60000 && entered < 0; f++) {
      cam0 = g.cam;
      kk = robot(g, hold, f >= TIRES);
      if (kk & 3) flips += 1;
      g.advance(kk);
      if (f < 60) { maxStep = Math.max(maxStep, Math.abs(g.cam - cam0)); for (i = 0; i < s.ev.length; i++) if ((s.ev[i] >> 8) === FF.EV.SERVE) served = 1; }
      if (f === 59) {
        ok(served || s.ball === 1, "no ball was served after the start");
        ok(maxStep <= UI.CAM.CHASE, "the view cut " + maxStep + " lines after the start");
      }
      if (s.state === FF.ST_OVER && over < 0) { over = f; score = s.score; }
      if (g.attract) entered = f;
    }
    ok(over > 0, "the robot's game did not end");
    ok(flips > 20 && over > TIRES, "the robot's game was over before it had played (" + flips + " frames with a flipper key, over at frame " + over + ")");
    ok(over < TIRES + 6 * 60 * UI.FPS, "with nobody at the flippers the game went on " + ((over - TIRES) / UI.FPS).toFixed(0) + " s");
    ok(entered > 0, "the page did not go back to attract after the game");
    ok(entered - over >= D.over - 1 && entered - over <= D.over + 110, "attract began " + (entered - over) + " frames after GAME OVER, not about " + D.over);
    ok(g.best === score && score > 0, "the best score kept is " + g.best + ", the game's was " + score);
    ok(AT.pages(g).length === D.display.length, "the BEST SCORE page is not among attract's after a game");
    cam0 = g.cam;
    for (f = 0; f < 30; f++) g.advance(0);
    ok(g.cam === Math.max(top, cam0 - 30 * D.speed), "after the game the view does not pan up from where it stood");
    // what a game can leave behind must not show: the hole lit, a spinner turning, probes locked
    s.hole_lit = 1; s.lock_lit = 1; s.locks = 2; s.spin_v[0] = s.K.SPIN_UNIT;
    g.cam = Math.max(top, lineOf(DATA.table.hole.y) - 100);
    g.render();
    for (i = 0; i < g.props.length; i++) ok(g.propPose(g.props[i]) === 0, "after a game, in attract, " + g.props[i].id + " is not at rest");
    for (i = 0, f = 0; i < g.frame.length; i++) if (g.frame[i] >= 64 && g.frame[i] < 80) f += 1;
    ok(f === 0, "after a game, in attract, locked probes are drawn (" + f + " ball pixels)");
    g.cam = cam0 - 30 * D.speed; s.hole_lit = 0; s.lock_lit = 0; s.locks = 0; s.spin_v[0] = 0;
    ok(AT.key(g, "Enter", true) === true && g.attract.leaving, "Enter did not ask for a second game");
    for (f = 0; f < 40 && g.attract; f++) g.advance(0);
    ok(!g.attract && s.score === 0 && s.ball === 1 && s.t === 0, "Enter did not start a second game");
    // GAME OVER, before attract has begun: Enter is a new game at once, Space is not
    (function () {
      var q = new UI.Game(DATA), k;
      q.autoAttract = true;
      for (k = 0; k < 50; k++) q.advance(0);
      q.sim.state = FF.ST_OVER;
      ok(AT.key(q, "Space", true) === false && q.sim.state === FF.ST_OVER, "Space at GAME OVER was taken as a start");
      ok(AT.key(q, "Enter", true) === true && q.sim.state !== FF.ST_OVER && q.sim.t === 0 && !q.attract, "Enter at GAME OVER did not start a game");
    }());
    console.log("attract to a game and back: asked for with the view at line " + from + " of its pan: the view went to the plunger in " + leave +
      " images, at most " + maxStep + " lines an image, and the game began there with no cut; the robot played " + TIRES + " frames (" + flips + " of them with a flipper key down) and then left the flippers alone: the game ended at frame " + over +
      " (" + ((over - TIRES) / UI.FPS).toFixed(0) + " s later) with " + score + "; attract began " + (entered - over) +
      " frames after GAME OVER (" + ((entered - over) / UI.FPS).toFixed(1) + " s) and kept " + g.best + " as the best score; Enter started the next");
  }());

  // ======================================================================== HELP ==
  var help = HP.parse(DATA.help.chunk), NG = help.glyphs.length / 8;
  (function () {
    var used = 0;
    help.pages.forEach(function (p, pi) {
      var cells = {}, last = null, where = "help page " + (pi + 1) + ": ";
      p.lit.forEach(function (l) { ok(l < DATA.lamps.length, where + "lamp " + l); });
      p.items.forEach(function (it) {
        var c, r, i, ch, x, y;
        if (it.k === 1) {
          ok(it.x % 8 === 0 && it.x + it.w * 8 <= 320 && it.y + it.h <= 600 && it.h % 8 === 0, where + "a picture's rectangle is off the table or its grid");
          for (r = it.row; r < it.row + it.h / 8; r++) for (c = it.col; c < it.col + it.w; c++) {
            ok(c < 40 && r >= 1 && r <= 22 && !cells[c + "," + r], where + "a picture's cell " + c + "," + r + " is taken or off the page");
            cells[c + "," + r] = "p";
          }
          last = it;
        } else if (it.k === 2) {
          ok(last && it.x0 >= last.x && it.x1 <= last.x + last.w * 8 && it.y0 >= last.y && it.y1 <= last.y + last.h && it.x1 - it.x0 >= 8 && it.y1 - it.y0 >= 6,
             where + "a box is not inside its picture");
        } else if (it.k === 3) {
          ok(last && it.x >= last.x && it.x + 8 <= last.x + last.w * 8 && it.y >= last.y && it.y + 8 <= last.y + last.h, where + "a tag is not inside its picture");
          ok((it.ch >= 33 && it.ch < 127) || (it.ch >= 128 && it.ch < 128 + NG), where + "a tag's character " + it.ch);
        } else {
          c = it.col; r = it.row;
          for (i = 0; i < it.s.length; i++) {
            ch = it.s[i];
            if (ch === 10) { c = it.col; r += 1; }
            else if (ch < 8) ok(ch >= 1 && ch <= 4, where + "text colour " + ch);
            else {
              ok((ch >= 32 && ch < 127) || (ch >= 128 && ch < 128 + NG), where + "text byte " + ch);
              if (ch !== 32) {
                ok(c < 40 && r <= 22 && !cells[c + "," + r], where + "a letter at " + c + "," + r + " is off the page, on a picture or on other words");
                cells[c + "," + r] = "t";
                used += 1;
              }
              c += 1;
            }
          }
        }
      });
    });
    ok(help.foot.length <= 34, "the foot line is " + help.foot.length + " columns");
    ok(help.pages.length === DATA.help.titles.length && help.pages.length >= 8, "pages");
    console.log("help: " + help.pages.length + " pages in a chunk of " + Buffer.from(DATA.help.chunk, "base64").length + " bytes; every picture on the table and on the 8-pixel grid, " +
      "every box and tag inside its picture, " + used + " letters none of them on a picture, on another, or off the 40 x 24 grid");
  }());

  // ---- help in the middle of a game: opened, paged both ways, shut, and the game is what it was
  (function () {
    var A = new UI.Game(DATA), B = new UI.Game(DATA), ha = {n: 0, vary: 1}, hb = {n: 0, vary: 1}, f, before, after, i, n = help.pages.length, games = 1;
    var opened = 0, order = [], pics = {}, sig, same = 0, at = -1, flying = 0, moods = 0;
    function sign(g) {                                   // what a rendered page is: a sum over the picture's indices
      var v = 0, j;
      g.render();
      for (j = 0; j < g.frame.length; j += 3) v = (v * 31 + g.frame[j]) >>> 0;
      return v;
    }
    for (f = 0; f < 40000; f++) {
      var s = A.sim;
      // three openings: a ball in flight, a ball held by the hole or a wormhole, and a mode's mood if one comes
      var want = (opened === 0 && s.state === FF.ST_PLAY && !s.gate && Math.abs(s.vy) > 600 && f > 400) ||
                 (opened === 1 && (s.state === FF.ST_HOLE || s.state === FF.ST_WORM) && A.clip >= 0) ||
                 (opened === 2 && s.state === FF.ST_PLAY && !s.gate && f > at + 900);
      if (want) {
        opened += 1; at = f;
        if (s.state === FF.ST_PLAY) flying += 1;
        before = snap(A);
        HP.toggle(A);
        ok(A.help && A.help.page === (opened === 1 ? 0 : A.helpPage), "help did not open at the page it was shut on");
        order = []; pics = {};
        for (i = 0; i < n + 2; i++) {                   // forward, past the last page to the first
          A.advance(i & 1 ? 7 : 24);                    // (keys under help reach nothing)
          order.push(A.help.page);
          sig = sign(A);
          if (pics[A.help.page] !== undefined && pics[A.help.page] !== sig) bad("help page " + (A.help.page + 1) + " is not drawn the same twice");
          pics[A.help.page] = sig;
          ok(HP.key(A, i % 3 === 0 ? "ArrowRight" : (i % 3 === 1 ? "ShiftRight" : "Slash"), true, false) === true, "a page-turning key was not taken");
        }
        for (i = 0; i < 4; i++) { ok(HP.key(A, i & 1 ? "ArrowLeft" : "ShiftLeft", true, false) === true, "a back key was not taken"); order.push(A.help.page); A.advance(0); }
        ok(HP.key(A, "KeyP", true, false) === true && HP.key(A, "Space", true, false) === true && HP.key(A, "KeyR", true, false) === true, "another key got past help");
        ok(HP.key(A, "ShiftLeft", false, false) === false, "a key's release is held back under help");
        for (i = 0; i < 150; i++) A.advance(i % 5 ? 0 : 4);
        var expect = [];
        for (i = 0; i < n + 2; i++) expect.push((order[0] + i) % n);
        for (i = 0; i < 4; i++) expect.push((order[0] + n + 1 - i + 10 * n) % n);
        ok(order.join() === expect.join(), "the pages went " + order.join(",") + " and should have gone " + expect.join(","));
        ok(Object.keys(pics).length === n, "only " + Object.keys(pics).length + " different pages were drawn");
        Object.keys(pics).forEach(function (a) { Object.keys(pics).forEach(function (b) { if (a < b && pics[a] === pics[b]) same += 1; }); });
        ok(HP.key(A, opened === 2 ? "KeyH" : "Escape", true, false) === true && !A.help, "help did not shut");
        after = snap(A);
        if (after !== before) bad("opening " + opened + " at frame " + f + ": the game is not what it was before help");
      }
      A.advance(robot(A, ha));
      B.advance(robot(B, hb));
      // a game that ends before help has been opened three times is followed by another (and the
      // robot's pulls go on changing, so it is another game): how long one robot's game lasts is chance
      if (A.sim.state === FF.ST_OVER && B.sim.state === FF.ST_OVER && opened < 3) { A.restart(); B.restart(); games += 1; }
      if (f % 50 === 0 || f - at < 40) { if (snap(A) !== snap(B)) { bad("frame " + f + ": the game that was helped and its twin have parted"); break; } }
      if (opened === 3 && f > at + 3000) break;
    }
    ok(opened === 3 && flying >= 1, "help was opened " + opened + " times, " + flying + " with a ball in flight");
    ok(same === 0, same + " pairs of help pages are drawn the same");
    console.log("help in a game: opened " + opened + " times (a ball in flight, a ball held under a clip, and later in play), each time paged forward through all " + n +
      " and round to the first, back four, with flipper keys and arrows; other keys taken and ignored; shut with Esc and with H. The model, the camera, " +
      "the clip, the message and every prop's clock were byte for byte what they were, and " + (f + 1) + " frames on (" + games + " games) the game and a twin that never opened help are still the same game");
  }());

  // ---- help from attract: attract waits, and goes on
  (function () {
    var g = new UI.Game(DATA), f, at0, cam0;
    AT.enter(g);
    for (f = 0; f < 90; f++) g.advance(0);
    at0 = g.attract.at; cam0 = g.cam;
    HP.toggle(g);
    ok(AT.key(g, "Enter", true) === false, "Enter under help started a game");
    for (f = 0; f < 200; f++) g.advance(0);
    g.render();
    ok(g.attract && g.attract.at === at0 && g.cam === cam0, "attract went on under help");
    HP.toggle(g);
    g.advance(0);
    ok(g.attract && g.attract.at === at0 + 1 && g.cam === cam0 - D.speed, "attract did not go on from where it stood after help");
    console.log("help from attract: 200 images under help and attract's clock and view stood (image " + at0 + ", line " + cam0 + "); shut, it went on from there");
  }());

  return fails;
};
