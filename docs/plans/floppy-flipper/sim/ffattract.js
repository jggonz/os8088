/* Floppy Flipper: ATTRACT MODE in the browser build (sim/ATTRACT.md is the rule, for the engine).
 *
 * When no game is being played the view pans up the table at the camera's slowest speed, rests
 * half a second, pans down, rests, and again; every lamp runs its group's sequence; the displays
 * take turns with the table's name, how to start and that H is help. No step of the model is
 * taken: there is no ball, and every prop but the lamps rests.
 *
 * This file is loaded BEFORE ffui.js in the page's one script. ffui.js calls it at a handful of
 * marked places (FFAttract.frame, .lamps, .display, .objective, .key); a Game is `g` here and
 * its attract state is g.attract (null while a game is played). The lamp show is read from the
 * same BYTES the engine gets (DATA.attract.chunk, sim/ffattract.py compile_chunk).
 */
(function (root) {
  "use strict";
  var A = {};

  function bytes(s) {
    if (typeof atob === "function") {
      var bin = atob(s), n = bin.length, out = new Uint8Array(n), i;
      for (i = 0; i < n; i++) out[i] = bin.charCodeAt(i);
      return out;
    }
    return new Uint8Array(Buffer.from(s, "base64"));
  }

  /* the chunk: byte version, byte groups; a group is bytes n, period, phase, steps, pay, then n
   * lamp numbers, then `steps` words of mask (bit i = lamp i of the list) */
  A.parse = function (b64) {
    var b = bytes(b64), o = 2, g, i, groups = [];
    if (b[0] !== 1) throw new Error("attract chunk version " + b[0]);
    while (groups.length < b[1]) {
      g = {period: b[o + 1], phase: b[o + 2], pay: b[o + 4], lamps: [], steps: []};
      for (i = 0; i < b[o]; i++) g.lamps.push(b[o + 5 + i]);
      for (i = 0; i < b[o + 3]; i++) g.steps.push(b[o + 5 + b[o] + i * 2] | (b[o + 6 + b[o] + i * 2] << 8));
      o += 5 + b[o] + 2 * b[o + 3];
      groups.push(g);
    }
    if (o !== b.length) throw new Error("attract chunk length");
    return groups;
  };

  function data(g) {
    var D = g.DATA.attract;
    if (!D._groups) D._groups = A.parse(D.chunk);
    return D;
  }

  A.active = function (g) { return !!g.attract; };

  /* ATTRACT BEGINS: from wherever the view is. Up first, unless it is at the top already. */
  A.enter = function (g) {
    var D = data(g), S = g.sim, top = g.framings[0];
    if (S.score > (g.best || 0)) g.best = S.score;
    g.attract = {at: 0, dir: g.cam > top ? -1 : 1, hold: g.cam > top ? 0 : D.hold, lit: null, changed: 0};
    g.overFrames = 0;
    g.clip = -1; g.clipWant = -1; g.clipT = -1;
    g.queue = []; g.message = null;
    g.attract.lit = A.masksAt(g, 0);
  };

  /* restart() calls this: a new game is not attract */
  A.reset = function (g) { g.attract = null; g.overFrames = 0; };

  /* A GAME IS ASKED FOR: the pan stops where it is and the view goes to the plunger by the
   * camera's own move for a view with no ball in play (CAMERA.md, 3: CHASE lines an image, the
   * last step whatever is left), the lamp show still running. The image it is there, the game
   * begins. Nothing cuts, and the ball is served into a view that already shows it. */
  A.start = function (g) {
    if (!g.attract || g.attract.leaving) return;
    g.attract.leaving = true;
    g.camDir = 0;                                  // the move starts at once, whichever way the pan was going
    if (A.target(g) === g.cam) A.begin(g);
  };
  /* where the view goes to show the plunger: the nearest line that has it in the camera's zone */
  A.target = function (g) {
    var top = g.framings[0], bottom = g.framings[g.framings.length - 1];
    var line = lineOf(g.table.plunger.rest_y), on = line - g.cam, t = on < 50 ? line - 50 : (on > 150 ? line - 150 : g.cam);
    return Math.max(top, Math.min(bottom, t));
  };
  A.begin = function (g) {
    var cam = g.cam;
    g.restart();                                   // (which ends attract: A.reset)
    g.cam = cam; g.camGoal = cam;
  };
  function lineOf(y) { return Math.floor(((y >> 2) * 54613) / 65536) >> 6; }

  /* every lamp's state on image `at`: a group is at step floor((at + phase) / period) */
  A.masksAt = function (g, at) {
    var D = data(g), lit = [], i, j, gr, m;
    for (i = 0; i < g.DATA.lamps.length; i++) lit.push(0);
    for (i = 0; i < D._groups.length; i++) {
      gr = D._groups[i];
      m = gr.steps[Math.floor((at + gr.phase) / gr.period) % gr.steps.length];
      for (j = 0; j < gr.lamps.length; j++) lit[gr.lamps[j]] = (m >> j) & 1;
    }
    return lit;
  };

  /* ONE IMAGE (ffui.js frameTick, once a game frame). Answers true when it has dealt with the
   * frame - attract is running, or help is open - and the ordinary camera is not to move. */
  A.frame = function (g, steps) {
    var S = g.sim, FF = root.FFSim, D, a, top, bottom, lit, i, n;
    if (g.help) { g.idle = (g.idle || 0) + steps; return true; }      // help: the picture's clock alone goes on
    if (!g.attract) {
      // GAME OVER stands for D.over images (5 s), then attract begins; a clip plays out first
      if (g.autoAttract && S.state === FF.ST_OVER && g.clip < 0) {
        g.overFrames = (g.overFrames || 0) + 1;
        if (g.overFrames >= data(g).over) { A.enter(g); return true; }
      } else g.overFrames = 0;
      return false;
    }
    D = data(g); a = g.attract; top = g.framings[0]; bottom = g.framings[g.framings.length - 1];
    a.at += 1;
    g.idle = (g.idle || 0) + steps;                            // the palette's cycles turn on (ffui.js buildPalette)
    // the camera: leaving for a game, THE MOVE to the plunger; else rest, or one step of the first
    // speed, and at an end rest D.hold images and turn
    if (a.leaving) {
      g.moveCameraTo(A.target(g));
      if (g.cam === A.target(g)) { A.begin(g); return true; }
    } else if (a.hold > 0) a.hold -= 1;
    else {
      g.cam += a.dir * D.speed;
      if (g.cam <= top) { g.cam = top; a.dir = 1; a.hold = D.hold; }
      else if (g.cam >= bottom) { g.cam = bottom; a.dir = -1; a.hold = D.hold; }
      g.camGoal = g.cam;
    }
    // the lamps
    lit = A.masksAt(g, a.at);
    for (i = 0, n = 0; i < lit.length; i++) if (lit[i] !== a.lit[i]) n += 1;
    a.changed = n;
    a.lit = lit;
    return true;
  };

  A.lamps = function (g) { return g.attract.lit; };

  /* the pages of words that take turns (the BEST SCORE page only once a game has been played) */
  A.pages = function (g) {
    return data(g).display.filter(function (p) { return p.when !== "high" || (g.best || 0) > 0; });
  };
  A.page = function (g) {
    var p = A.pages(g);
    return p[Math.floor(g.attract.at / data(g).page) % p.length];
  };

  function commas(n) {
    var s = String(n), out = "";
    while (s.length > 3) { out = "," + s.slice(-3) + out; s = s.slice(0, -3); }
    return s + out;
  }
  function words(g, s) { return s.replace("{HIGH}", commas(g.best || 0)); }

  /* THE DISPLAYS: one canvas on both panels, laid out as the engine's is (FLIPPER-SPEC 29) -
   * the score line (the last game's score), a rule, two lines of words */
  A.display = function (g) {
    var F3 = g.DATA.font3, F5 = g.DATA.font5, d = g.dots[0], p = A.page(g), i, x;
    for (i = 0; i < d.length; i++) d[i] = 0;
    g.centre(d, F5, 0, commas(g.sim.score), 15);
    for (x = 2; x < 62; x++) d[8 * 64 + x] = 4;
    g.centre(d, F3, 10, words(g, p.a), 15);
    g.centre(d, F3, 16, words(g, p.b), 12);
    g.dots[1].set(d);
  };

  A.objective = function (g) {
    var p = A.page(g);
    return {hud: "PRESS ENTER OR SPACE TO START A GAME - H IS HELP" + ((g.best || 0) > 0 ? " - BEST SCORE " + commas(g.best) : ""),
            big: ["PRESS", "ENTER"], small: [words(g, p.a), words(g, p.b)], lamps: []};
  };

  /* THE KEYS (the page's key handler asks first). Enter, Space or R starts a game. The key that
   * started it is nobody's until it has come up: a Space still held is not yet the plunger. */
  var START = {Enter: 1, NumpadEnter: 1, Space: 1, KeyR: 1};
  A.key = function (g, code, down) {
    if (g.startKey && code === g.startKey) {
      if (!down) g.startKey = null;
      return true;
    }
    if (g.help) return false;
    if (!g.attract) {
      // GAME OVER, in the five seconds before attract: Enter starts the next game at once (R is
      // the page's own restart). Space is not taken here: it is being pressed for the plunger
      if (down && g.autoAttract && g.sim.state === root.FFSim.ST_OVER && (code === "Enter" || code === "NumpadEnter")) {
        g.startKey = code;
        A.begin(g);
        return true;
      }
      return false;
    }
    if (down && START[code]) {
      g.startKey = code;
      A.start(g);
      return true;
    }
    return false;
  };
  /* the on-screen buttons: the plunger's starts a game */
  A.pad = function (g, bit) {
    if (!g.attract || g.help || bit !== 4) return false;
    A.start(g);
    return true;
  };

  root.FFAttract = A;
})(typeof module !== "undefined" && module.exports ? module.exports : this);
