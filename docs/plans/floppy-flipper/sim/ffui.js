/* Floppy Flipper: the browser page's own code - camera, palette, drawing, keys.
 *
 * THE PHYSICS IS NOT HERE. ffsim.py is the reference model; ffsim.js (above
 * this script in the page) is its line-for-line port, checked step for step by
 * trace_check.js. This file only LOOKS at the model: it may use floats, and
 * nothing it computes goes back into a step.
 *
 * Game is free of the DOM (web_check.js drives it under node and writes
 * frames out); attach() at the bottom is the page. Every clock in Game is the
 * model's step count, so what it shows does not depend on how often it draws.
 */
(function (root) {
  "use strict";
  var FF = root.FFSim || (typeof require !== "undefined" ? require("./ffsim.js").FFSim : null);
  /* ATTRACT AND HELP (sim/ATTRACT.md, sim/HELP.md) are ffattract.js and ffhelp.js, which the page loads before this
   * file in the same script. They take over the lamps, the displays, the camera, the keys and the picture at the
   * places marked AT/HP below; with neither loaded every one of those places does what it did. */
  function AT() { return root.FFAttract; }
  function HP() { return root.FFHelp; }

  // ------------------------------------------------------------ tunables --
  var FPS = 35;                // the game's frames a second (half of VGA's 70 Hz)
  var STEPS = 4;               // physics steps a game frame: 140 a second
  var RATE = 140;              // steps a second; every clock below is counted in steps
  var FIN_LINE = 200;          // between two probes of the Singularity: the view with the upper display and the hole
  var CYCLE_HZ = 12;           // palette cycle steps a second (the twinkle at half that)
  var BLINK_STEPS = 23;        // the wanted shot's lamp: on 23 steps, off 23 (3 times a second)
  var MESSAGE_STEPS = 420;     // an award's message stays up 3 seconds; later ones queue behind it
  var LOG_LINES = 4;
  /* THE DISPLAY'S CLIPS (sim/CLIPS-RULE.md is the rule, written for the engine to port). */
  var CLIP_FPS = 12;           // a clip's frames a second, counted off the model's steps
  var CLIP_SHADE = [0, 5, 10, 15];   // a dot's level 0-3 as a display shade: DAC entries 80, 85, 90, 95
  var CLIP_LEAVE = 1;          // seconds of a lock's hold left when the camera leaves the clip for the plunger
  var CLIP_ART = 6;            // lines of the table a display is shown with, above and below its dots: its
                               // frame's 4 and two more (the owner: the panel must not look cut off)
  var CLIP_TILT = 6;           // DATA.clips, most important first: singular jackpot lock blackhol wormhole launch tilt
  var PL_SNAP = 4;             // steps a pose of the plunger's way back shows after the launch: two poses, 8 steps
  /* THE SKILL SHOT'S PAGE (sim/DISPLAY-SKILL.md is the rule and the dots, written for the engine to port):
   * rows 16 to 23 of the lower display, three cells of 16 dots from x = 8, each one of these six. A dot is
   * a level 0 to 3, the clips' levels (CLIP_SHADE). A cell's first row is dark: in the game the words stand
   * right above it (FLIPPER-SPEC 107). */
  var SKILL_X = 8, SKILL_Y = 16;
  var SKILL_CELL = {
    hollow: ["0000000000000000", "0001111111111000", "0010000000000100", "0010000000000100",
             "0010000000000100", "0010000000000100", "0010000000000100", "0001111111111000"],
    bright: ["0000000000000000", "0003333333333000", "0033333333333300", "0033333333333300",
             "0033333333333300", "0033333333333300", "0033333333333300", "0003333333333000"],
    dim:    ["0000000000000000", "0003333333333000", "0031111111111300", "0031111111111300",
             "0031111111111300", "0031111111111300", "0031111111111300", "0003333333333000"]
  };
  var SKILL_BALL = ["0330", "3333", "3333", "0330"];        // the aim: rows 2 to 5 of a cell, its dots 6 to 9
  var SKILL_HOLE = ["0000", "0330", "0330", "0000"];        // ... in a wanted lane, which is lit: a dark disc, a bright core
  var SKILL_PAST = ["00000000", "00000000", "00300000", "03000000", "33333330", "03000000", "00300000", "00000000"];
  var VIEW_W = 320, VIEW_H = 200, WORLD_H = 600;

  /* THE CAMERA (the plan, 5.2). It rests on a framing, or moves at one of a
   * few fixed speeds in whole lines; it never tracks the ball one to one, and
   * it does not turn back within a move. */
  var CAM = {
    LOOKAHEAD: 8,              // frames ahead: where the ball will be picks between framings that show it
    SPEEDS: [2, 4, 8, 12],     // lines a frame for a move between framings
    FAR: [0, 20, 56, 110],     // a move longer than FAR[i] lines uses SPEEDS[i]
    KEEP: 28,                  // a framing is kept until the ball is within this many lines of its edge
    SHOW: 8,                   // a framing "shows" the ball if the ball is this far inside it
    CHASE: 24,                 // lines a frame when the ball is about to leave the view: faster than any ball
    EDGE: 24,                  // ... which is when it is this close to the edge it is heading for
                               // (inside KEEP, so the goal has already moved on to the next framing)
    TURN: 12,                  // frames the camera waits before moving against its last move
    AGAINST: 1                 // it does not move toward a framing while the ball moves the other way
                               // faster than this many lines a frame: it rests until the ball settles it
  };

  // --------------------------------------------------------------- blobs --
  function b64(s) {
    if (typeof atob === "function") {
      var bin = atob(s), n = bin.length, out = new Uint8Array(n);
      for (var i = 0; i < n; i++) out[i] = bin.charCodeAt(i);
      return out;
    }
    return new Uint8Array(Buffer.from(s, "base64"));
  }

  /* the LZ4-style block build_web.py's pack() writes */
  function unlz(src, n) {
    var out = new Uint8Array(n), i = 0, o = 0, t, ll, ml, b, off, p;
    while (i < src.length) {
      t = src[i++];
      ll = t >> 4;
      if (ll === 15) { do { b = src[i++]; ll += b; } while (b === 255); }
      while (ll-- > 0) out[o++] = src[i++];
      if (i >= src.length) break;
      off = src[i] | (src[i + 1] << 8);
      i += 2;
      ml = t & 15;
      if (ml === 15) { do { b = src[i++]; ml += b; } while (b === 255); }
      ml += 4;
      p = o - off;
      while (ml-- > 0) out[o++] = out[p++];
    }
    return out;
  }

  function blob(b) { return unlz(b64(b.z), b.n); }

  function lineOf(y) { return Math.floor(((y >> 2) * 54613) / 65536) >> 6; }

  // ---------------------------------------------------------------- game --
  function Game(DATA) {
    var t = DATA.table, k, i, j;
    this.DATA = DATA;
    t.data = {};
    for (k in DATA.blobs) t.data[k] = blob(DATA.blobs[k]);
    this.table = t;
    this.sim = new FF.Sim(t, DATA.K, DATA.TAB);
    this.props = (DATA.props || []).map(function (p) {
      return {id: p.id, kind: p.kind, n: parseInt(p.id.replace(/[^0-9]/g, ""), 10) || 0, x: p.x, y: p.y, w: p.w, h: p.h,
              poses: p.poses, frames: p.events.length ? p.events[0].frames[0] : 0, px: blob(p.px), at: -9999,
              ballDy: p.ball_dy || []};
    });
    this.evAt = {};
    this.plate = blob(DATA.plate);
    this.cover = blob(DATA.cover);               // THE COVER LAYER (sim/ffcover.py): 600 rows x 40 bytes, a bit a pixel
    this.frame = new Uint8Array(VIEW_W * VIEW_H);
    this.pal = new Uint8Array(256 * 3);
    this.pal32 = new Uint32Array(256);
    this.flips = [];
    for (i = 0; i < DATA.flippers.length; i++) {
      var poses = [];
      for (j = 0; j < DATA.flippers[i].length; j++) {
        var s = DATA.flippers[i][j];
        poses.push({dx: s.dx, dy: s.dy, w: s.w, h: s.h, px: blob(s.px)});
      }
      this.flips.push(poses);
    }
    var m = DATA.moon;
    this.moonSprite = {dx: m.dx, dy: m.dy, w: m.w, h: m.h, px: blob(m.px)};
    var B = DATA.ball;
    this.ballFrames = blob(B.frames);
    this.ballBlur = blob(B.blur);
    this.framings = [];
    for (i = 0; i < t.framings.length; i++) this.framings.push(t.framings[i][1]);
    this.dots = [new Uint8Array(64 * 24), new Uint8Array(64 * 24)];
    this.clips = (DATA.clips || []).map(function (c) {       // four dots a byte, the first in the low bits
      var z = blob(c.px), px = new Uint8Array(c.frames * 1536), q;
      for (q = 0; q < px.length; q++) px[q] = (z[q >> 2] >> ((q & 3) * 2)) & 3;
      return {name: c.name, frames: c.frames, px: px};
    });
    this.showMap = false;
    this.freeLook = false;
    this.restart();
  }

  var G = Game.prototype;

  /* THE STEP RATE, a trial (key H): the same table at 70 steps a second - two a
   * game frame - with ffsim's constants built for that rate (DATA.K70). The
   * default, and what the engine is ported from, is 140. */
  G.setRate = function (rate) {
    var K = rate === 140 ? this.DATA.K : this.DATA["K" + rate];
    if (!K) return;
    RATE = rate;
    STEPS = rate / FPS;
    BLINK_STEPS = Math.round(rate / 6);
    MESSAGE_STEPS = 3 * rate;
    this.rate = rate;
    this.sim = new FF.Sim(this.table, K, this.DATA.TAB);
    this.restart();
  };

  G.restart = function () {
    this.sim.reset();
    this.cam = this.framings[this.framings.length - 1];
    this.camGoal = this.cam;
    this.camDir = 0; this.camMoved = -99; this.camFrame = 0; this.camLead = 1;
    if (this.camMode === undefined) this.camMode = 1;      // DEAD ZONE: the owner's pick, 2026-12-22
    this.pole = [0.55, -0.45, 0.70];
    this.lastX = -1; this.lastY = -1; this.rollT = 0;
    this.speed = 0;                              // world pixels a game frame, for the ball's frame and the HUD
    this.heading = 0;
    this.blurred = false;
    this.bvar = 0; this.lfsr = 0xACE1;
    this.flash = {};                             // lamp number -> the step it stops flashing
    this.forget();
    this.clip = -1; this.clipT0 = 0;             // the clip the displays show (an index into this.clips), and its first step
    this.clipWant = -1;                          // a clip that waits for the ball to stop (only the tilt's does)
    this.clipT = -1;                             // the line the camera frames for it, or -1
    this.plPose = 0; this.plAt = -9999;          // the plunger's way back: the pose a pull had reached when it was let go, and that step
    this.queue = [];                             // messages waiting: {hud, a, b}
    this.message = null; this.messageEnd = 0;
    this.log = [];                               // the last few things that scored
    if (AT()) AT().reset(this);                  // AT/HP: a game begun is not attract
  };

  /* A NEW CLOCK: no event of the old one is "just now" on it, and no prop is mid-pose. Everything
   * the page keeps as "the step it happened" is forgotten here - restart() calls it, and steps()
   * calls it if it ever finds the model's clock behind the one it last saw. (Before this, a new
   * game kept the last game's event times: "steps since" was negative, so the slingshots stood
   * kicked, the bumpers' lamps lit and the stand-ups' dark until each was next struck.) */
  G.forget = function () {
    this.evAt = {};
    this.flash = {};
    (this.props || []).forEach(function (p) { p.at = -9999; });
    this.plPose = 0; this.plAt = -9999;
    this.tSeen = this.sim.t;
  };

  /* an award's message: `hud` for the page, `a` and `b` two lines of up to 16
   * characters for the glass displays. It is shown for MESSAGE_STEPS, after
   * whatever is already showing. */
  G.say = function (hud, a, b) {
    if (this.queue.length >= 4) this.queue.shift();
    this.queue.push({hud: hud, a: a || "", b: b || ""});
  };

  G.note = function (text, points) {
    this.log.unshift(text + (points ? "  +" + commas(points) : ""));
    if (this.log.length > LOG_LINES) this.log.pop();
  };

  /* n steps of the model on one input byte; what happened goes to the lamps,
   * the messages and the log */
  G.steps = function (n, keys) {
    var S = this.sim, EV = FF.EV, i, e, code, arg, before, what, K = S.K, t, req, held, pull;
    if (this.attract || this.help) return;         // AT/HP: no step of the model in attract or under help
    while (n-- > 0) {
      before = S.score;
      if (S.t < this.tSeen) this.forget();         // the model was reset under the page
      pull = this.plungerPull();
      S.step(keys);
      t = S.t;
      this.tSeen = t;
      what = "";
      req = 99;
      for (i = 0; i < S.ev.length; i++) {
        e = S.ev[i]; code = e >> 8; arg = e & 255;
        this.evAt[code * 256 + arg] = t;
        this.evAt["any" + code] = t;
        // the clip this event asks for; of two in one step the more important (the lower number)
        if (code === EV.SINGULARITY) req = Math.min(req, 0);
        else if (code === EV.JACKPOT && arg === 1) req = Math.min(req, 1);
        else if (code === EV.LOCK) req = Math.min(req, 2);
        else if (code === EV.HOLE) req = Math.min(req, 3);
        else if (code === EV.WORM) req = Math.min(req, 4);
        else if (code === EV.SERVE) req = Math.min(req, 5);
        else if (code === EV.TILT) req = Math.min(req, CLIP_TILT);
        if (code === EV.JACKPOT) this.flash[43] = t + 52 * STEPS;
        if (code === EV.PLUNGE) { this.plPose = pull; this.plAt = t; }       // the cap is seen on its way back
        if (code === EV.SLING) this.propHit("sling", arg, t);
        else if (code === EV.KICKBACK) this.propHit("kickback", 0, t);
        if (code === EV.BUMPER) { this.flash[3 + arg] = t + 20; what = what || "BUMPER"; }
        else if (code === EV.STANDUP) { this.flash[13 + arg] = t + 32; what = "TARGET " + (arg + 1); }
        else if (code === EV.DROP) what = "HORIZON " + "HORIZON".charAt(arg);
        else if (code === EV.INLANE) { this.flash[37 + arg] = t + 52; what = what || "INLANE"; }
        else if (code === EV.OUTLANE) { this.flash[39 + arg] = t + 80; what = "OUTLANE"; }
        else if (code === EV.ORBIT) this.flash[17 + arg] = t + 120;
        else if (code === EV.TOPLANE) what = "TOP LANE " + (arg + 1);
        else if (code === EV.SPIN) what = what || "SPINNER";
        else if (code === EV.MOON) what = what || "MOON";
        else if (code === EV.SLING) what = what || "SLINGSHOT";
        else if (code === EV.SKILL) { what = "SKILL SHOT"; this.say("SKILL SHOT 5000", "SKILL SHOT", "5000"); }
        else if (code === EV.RAMP_DONE) {
          what = "RAMP";
          this.say("RAMP - THE HOLE IS OPEN: SHOOT IT TO START A MODE", "RAMP 2500", "THE HOLE IS OPEN");
        } else if (code === EV.ORBIT_DONE) {
          what = arg ? "RIGHT ORBIT" : "LEFT ORBIT";
          this.say(what + " - SHOOT THE OTHER ONE FOR DOUBLE", what, "OTHER SIDE X2");
        } else if (code === EV.HORIZON) {
          what = "HORIZON COMPLETE";
          this.say("HORIZON COMPLETE - LOCK IS LIT: SHOOT THE HOLE", "HORIZON COMPLETE", "LOCK IS LIT");
        } else if (code === EV.LOCK) {
          what = "PROBE " + arg + " LOCKED";
          if (arg < 3) this.say("PROBE " + arg + " LOCKED - " + (3 - arg) + " MORE FOR SINGULARITY", what, (3 - arg) + " MORE TO GO");
        } else if (code === EV.SINGULARITY) {
          what = "SINGULARITY";
          this.say("SINGULARITY: 100,000 - THE THREE PROBES ARE LET GO, ONE AT A TIME", "SINGULARITY", "100000");
        } else if (code === EV.FINALE) {
          what = arg > 7 ? "INTO THE HOLE" : arg > 3 ? ["RAMP", "LEFT ORBIT", "RIGHT ORBIT", "HORIZON"][arg - 4] + " JACKPOT" : "";
          this.queue = [];                         // (the newest is what matters in it)
          this.message = null;
          if (arg > 7) this.say("THE HOLE PAID " + commas(S.fin_v), what, commas(S.fin_v));
          else if (arg > 3) this.say(what + ": 10,000 - AND THE HOLE IS WORTH MORE", ["THE RAMP", "LEFT ORBIT", "RIGHT ORBIT", "HORIZON"][arg - 4], "JACKPOT 10000");
          else if (arg) this.say("PROBE " + arg + " OF 3 - JACKPOTS ARE LIT", "PROBE " + arg + " OF 3", "JACKPOTS ARE LIT");
        } else if (code === EV.MODE) {
          what = FF.MODE_NAMES[arg];
          this.say(what + " - " + FF.MODE_GOALS[arg] + " FOR " + Math.round(K.MODE_T / RATE) + " SECONDS",
                   MODE_SHORT[arg], MODE_SMALL[arg]);
        } else if (code === EV.MODE_END) {
          this.say(FF.MODE_NAMES[arg] + " IS OVER - SHOOT THE RAMP FOR THE NEXT MODE", MODE_SHORT[arg], "IS OVER");
        } else if (code === EV.LANES) {
          what = "TOP LANES";
          this.say("ALL THREE TOP LANES - END OF BALL BONUS IS NOW X" + S.mult, "TOP LANES DONE", "BONUS X" + S.mult);
        } else if (code === EV.WORM) { what = "WORMHOLE " + "AB".charAt(arg); }
        else if (code === EV.KICKBACK) {
          what = "KICKBACK";
          this.say("KICKBACK - THE LOWER LEFT TARGETS RELIGHT IT", "KICKBACK", "TARGETS RELIGHT");
        } else if (code === EV.SAVED) this.say("BALL SAVED - PLUNGE AGAIN", "BALL SAVED", "PLUNGE AGAIN");
        else if (code === EV.TILT) this.say("TILT - FLIPPERS ARE DEAD UNTIL THE BALL DRAINS", "TILT", "");
        else if (code === EV.HOLE) what = "HOLE";
        else if (code === EV.BALL_END) {
          this.queue = [];
          this.message = null;
          this.note("BALL " + arg + " BONUS", S.last_bonus);
        }
      }
      if (what && S.score > before) this.note(what, S.score - before);
      // THE CLIP: it starts the step it is asked for if no ball moves, plays while none does, and
      // stops the step one moves. In the plunger lane, or with the ball lost, it ends after its
      // last frame; in the hole's and a wormhole's timed holds the last frame stays until the ball
      // is let go. Only the tilt's waits for the ball to stop (the drain).
      held = this.ballHeld();
      if (req < 99 && req < this.clips.length) {
        this.clipWant = -1;
        if (held) { this.clip = req; this.clipT0 = t; }
        else if (req === CLIP_TILT) this.clipWant = req;
      } else if (held && this.clipWant >= 0) {
        this.clip = this.clipWant; this.clipT0 = t; this.clipWant = -1;
      }
      if (!held) this.clip = -1;
      else if (this.clip >= 0 && S.state !== FF.ST_HOLE && S.state !== FF.ST_WORM &&
               (t - this.clipT0) * CLIP_FPS >= this.clips[this.clip].frames * RATE) this.clip = -1;
      // A PLUNGER BEING DRAWN ENDS THE CLIP (the launch's two seconds, at every serve): the display then
      // owes the player the skill shot's page, and a pull is over in a second
      if (this.clip >= 0 && S.state === FF.ST_PLAY && S.charge > 0) this.clip = -1;
      // ... and while that page is up no message shows or waits: what it would say is about a ball
      // that is gone ("BALL SAVED - PLUNGE AGAIN" came up after the ball had been plunged)
      if (this.skillPage()) { this.queue = []; this.message = null; }
      if (this.message && this.clip >= 0) this.messageEnd += 1;    // a message is not spent behind a clip
      if (this.message && t >= this.messageEnd) this.message = null;
      if (!this.message && this.queue.length) {
        this.message = this.queue.shift();
        this.messageEnd = t + MESSAGE_STEPS;
      }
    }
  };

  /* NO BALL MOVES: the table holds it (the hole, a wormhole), it is lost and not yet served, the
   * game is over - or it lies at rest in the plunger lane, by the model's own test for a plunger
   * that may charge. A clip may show only while this is true. */
  G.ballHeld = function () {
    var S = this.sim;
    if (S.state !== FF.ST_PLAY) return true;
    return !!S.gate && S.y > this.table.plunger.rest_y - S.K.PL_REST && S.vy > -64 && S.vy < 64;
  };

  /* THE SKILL SHOT'S PAGE IS UP: a ball lies at rest on the plunger (the test above, in ST_PLAY) and no
   * clip shows. The lower display then says PLUNGE FOR and draws the three top lanes. */
  G.skillPage = function () {
    var S = this.sim;
    return this.clip < 0 && S.state === FF.ST_PLAY && this.ballHeld();
  };

  /* THE PLUNGER'S PULL, 0 to 8: the pose the charge has it in, two to a notch (PL_MAX is 4 * PL_STEP).
   * The NOTCH is (pull - 1) >> 1: 0 the right top lane, 1 the middle, 2 the left, 3 the left orbit. */
  G.plungerPull = function () {
    var S = this.sim, K = S.K;
    if (S.state !== FF.ST_PLAY || S.reg !== S.R.PLUNGER || !S.charge) return 0;
    return Math.floor((2 * S.charge + K.PL_STEP - 1) / K.PL_STEP);
  };

  /* the frame a playing clip shows now (its last one is held), or -1 */
  G.clipFrame = function () {
    if (this.clip < 0) return -1;
    var n = this.clips[this.clip].frames, k = Math.floor((this.sim.t - this.clipT0) * CLIP_FPS / RATE);
    return k < n ? k : n - 1;
  };

  /* THE CAMERA FRAMES A DISPLAY FOR A CLIP (the plan, 5.2: the owner's rule of 2026-12-22).
   * The line the view's top goes to while a clip shows in a timed hold, or -1 for the ordinary
   * camera. A display is wholly in view from line y1 - VIEW_H to line y0 (its box is x0 y0 x1 y1).
   *   places   where the ball is or will next appear: a wormhole's EXIT; the hole; for a lock the
   *            hole and the plunger (the ball is served there)
   *   (1)      a display is wholly in view, and a place is in view (SHOW lines inside): no move
   *   (2)      else, of every display and place, the nearest line that shows the whole display
   *            with the place KEEP lines inside the view - so the camera's own rules keep that
   *            view when the ball is let go. It goes no further than that line
   *   a lock   with CLIP_LEAVE seconds of the hold left the ordinary camera takes over, which
   *            goes to the plunger's framing and is there before the ball is served
   *   else     in the plunger lane, or with the ball lost, the ordinary camera already holds the
   *            plunger's framing (the bottom one), where the lower display is whole */
  G.clipTarget = function () {
    var S = this.sim, T = this.table, fr = this.framings, top = fr[0], bottom = fr[fr.length - 1];
    var cam = this.cam, places, i, j, d, p, lo, hi, t, best = -1, bd = 1e9;
    if (this.clip < 0) return -1;
    if (S.state === FF.ST_WORM) places = [lineOf(T.worms[S.worm_to].y)];
    else if (S.state === FF.ST_HOLE) {
      if (S.hole_serve && S.timer <= CLIP_LEAVE * RATE) return -1;
      places = [lineOf(T.hole.y)];
      if (S.hole_serve) places.push(lineOf(T.plunger.rest_y));
    } else return -1;
    for (i = 0; i < T.displays.length; i++) {
      d = T.displays[i];
      if (cam > d[1] - CLIP_ART || cam + VIEW_H < d[3] + CLIP_ART) continue;
      for (j = 0; j < places.length; j++) {
        if (places[j] >= cam + CAM.SHOW && places[j] < cam + VIEW_H - CAM.SHOW) return cam;
      }
    }
    for (i = 0; i < T.displays.length; i++) {
      d = T.displays[i];
      for (j = 0; j < places.length; j++) {
        p = places[j];
        lo = Math.max(top, d[3] + CLIP_ART - VIEW_H, p - VIEW_H + CAM.KEEP + 1);
        hi = Math.min(bottom, d[1] - CLIP_ART, p - CAM.KEEP);
        if (lo > hi) continue;                      // this display and this place cannot share a view
        t = cam < lo ? lo : (cam > hi ? hi : cam);
        if (Math.abs(t - cam) < bd) { bd = Math.abs(t - cam); best = t; }
      }
    }
    return best;
  };

  /* a move to a line for a clip: in whole lines at the CHASE speed, the last step whatever is
   * left - rest, or move fast (no ball is on the move to be judged against it, and every frame
   * of the way is a frame of the clip with its display cut); no move against the last move
   * inside TURN frames */
  G.moveCameraTo = function (t) {
    var dist = t - this.cam, ad = Math.abs(dist), dir = dist > 0 ? 1 : (dist < 0 ? -1 : 0);
    this.camFrame = (this.camFrame || 0) + 1;
    this.camGoal = t;                              // it rests here when the ball is let go, until the ball nears the view's edge
    if (!dir) return;
    if (this.camDir && dir !== this.camDir && this.camFrame - this.camMoved < CAM.TURN) return;
    this.cam += dir * Math.min(ad, CAM.CHASE);
    this.camDir = dir;
    this.camMoved = this.camFrame;
  };

  /* one GAME frame's worth of looking: the camera moves (at most once a frame,
   * whatever the draw rate) */
  G.frameTick = function () {
    if (AT() && AT().frame(this, STEPS)) return;   // AT/HP: attract's image (its camera, its lamps); nothing under help
    if (!this.freeLook) this.moveCamera();
  };

  /* one game frame, as web_check.js and the 35 fps reckoning use it */
  G.advance = function (keys) {
    this.steps(STEPS, keys);
    this.rollBall();
    this.frameTick();
  };

  var MODE_SHORT = ["", "TIME DILATION", "GRAVITY SHIFT", "LIGHTS OUT", "HAWKING", "SPAGHETTI"];
  var MODE_BIG = [["", ""], ["DILATE", "ALL X2"], ["GRAVITY", "SHOOT HOLE"], ["DARK", "RAMP X5"],
                  ["HAWKING", "BUMPERS"], ["SPAGHET", "TARGETS"]];
  var MODE_SMALL = ["", "ALL SHOTS X2", "HOLE IS 10000", "RAMP ORBITS X5", "BUMPERS 500 UP", "TARGETS 2500"];

  /* THE OBJECTIVE: one plain line saying what to shoot now. `hud` is the page's
   * line; `big` two lines of up to 10 characters (the 5x7 font) and `small` two
   * of up to 16 (the 3x5 font) for the glass displays; `lamps` the lamps that
   * blink to point at it. sim/RULES.md is the table this is read from. */
  G.objective = function () {
    var S = this.sim, K = S.K, secs = Math.ceil(S.mode_t / RATE), n;
    if (this.help) return HP().objective(this);    // AT/HP
    if (this.attract) return AT().objective(this);
    if (S.state === FF.ST_OVER) {
      return {hud: "GAME OVER - FINAL SCORE " + commas(S.score) + " - PRESS R FOR A NEW GAME",
              big: ["GAME OVER", "PRESS R"], small: ["GAME OVER", "PRESS R"], lamps: []};
    }
    if (S.bonus_hold && S.state === FF.ST_DRAINED) {
      n = S.ball - 1;
      return {hud: "BALL " + n + " OVER - BONUS " + commas(S.last_bonus) + " - PRESS A FLIPPER",
              big: ["BONUS", commas(S.last_bonus)], small: ["BALL " + n + " OVER", "BONUS " + S.last_bonus], lamps: []};
    }
    if (S.tilted) return {hud: "TILT - THIS BALL IS LOST", big: ["TILT", ""], small: ["TILT", "BALL IS LOST"], lamps: []};
    if (S.fin === 4) return {hud: "THE SINGULARITY PAID " + commas(S.fin_v), big: ["TOTAL", commas(S.fin_v)],
                             small: ["SINGULARITY", "TOTAL " + commas(S.fin_v)], lamps: []};
    if (S.fin) {                                   // the Singularity: which probe, and what the open hole pays now
      if (S.state !== FF.ST_PLAY) return {hud: "PROBE " + S.fin + " OF 3 - GET READY", big: ["PROBE " + S.fin, "GET READY"],
                                          small: ["PROBE " + S.fin + " OF 3", "GET READY"], lamps: []};
      return {hud: "PROBE " + S.fin + " OF 3 - RAMP, ORBITS AND HORIZON PAY 10,000; THE HOLE PAYS " + commas(S.fin_v) + " AND TAKES THE PROBE",
              big: ["PROBE " + S.fin, "HOLE " + S.fin_v / 1000 + "K"], small: ["PROBE " + S.fin + " OF 3", "HOLE PAYS " + commas(S.fin_v)],
              lamps: [19, 17, 18, 43]};
    }
    if (S.state === FF.ST_PLAY && S.reg === S.R.PLUNGER && S.gate) {
      // (`small` shows only while the ball is on its way up the lane: at rest the skill shot's page is up)
      return {hud: "SKILL SHOT 5000: HOLD SPACE TO NOTCH " + (3 - S.skill_lane) + " OF 4 AND LET GO, FOR THE " +
                   ["LEFT", "MIDDLE", "RIGHT"][S.skill_lane] + " TOP LANE (1 RIGHT, 2 MIDDLE, 3 LEFT, 4 THE LEFT ORBIT)",
              big: ["HOLD SPACE", "LET GO"], small: ["SKILL SHOT", "BLINKING LANE"], lamps: [S.skill_lane]};
    }
    if (S.mode) {
      return {hud: FF.MODE_NAMES[S.mode] + " " + secs + "s - " + FF.MODE_GOALS[S.mode],
              big: [MODE_BIG[S.mode][0] + " " + secs, MODE_BIG[S.mode][1]],
              small: [MODE_SHORT[S.mode] + " " + secs, MODE_SMALL[S.mode]],
              lamps: [[19, 17, 18], [43], [19, 17, 18], [3, 4, 5], [13, 14, 15, 16]][S.mode - 1].concat(
                S.lock_lit ? [22 + S.locks] : [])};
    }
    if (S.lock_lit) {
      n = S.locks + 1;
      return {hud: "LOCK IS LIT - SHOOT THE HOLE TO LOCK PROBE " + n + " OF 3",
              big: ["LOCK LIT", "SHOOT HOLE"], small: ["LOCK IS LIT", "SHOOT THE HOLE"], lamps: [22 + S.locks, 43]};
    }
    if (S.hole_lit) {
      return {hud: "THE HOLE IS OPEN - SHOOT THE HOLE TO START " + FF.MODE_NAMES[S.next_mode],
              big: ["HOLE OPEN", "SHOOT IT"], small: ["THE HOLE IS OPEN", "SHOOT THE HOLE"], lamps: [43, 26 + S.next_mode]};
    }
    if (S.skill_t && S.state === FF.ST_PLAY) {
      return {hud: "SKILL SHOT - DROP INTO THE BLINKING TOP LANE FOR 5000",
              big: ["SKILL SHOT", "TOP LANE"], small: ["SKILL SHOT", "BLINKING LANE"], lamps: [S.skill_lane]};
    }
    return {hud: "SHOOT THE RAMP TO OPEN THE HOLE - OR SPELL HORIZON TO LIGHT A LOCK",
            big: ["SHOOT THE", "RAMP"], small: ["SHOOT THE RAMP", "TO OPEN THE HOLE"], lamps: [19]};
  };

  // ------------------------------------------------------------- the ball --
  /* technique A (BALL-STUDY.md): the pattern has one axis, the pole; a roll of
   * d turns it by d / R about the level axis across the travel. */
  G.rollBall = function () {
    var S = this.sim, x = S.x / 256, y = S.y / 256;
    if (this.help) return;                         // AT/HP: under help the ball has not been "drawn": nothing of the roll moves
    if (this.lastX < 0 || S.state !== FF.ST_PLAY) {
      this.lastX = x; this.lastY = y; this.rollT = S.t; this.speed = 0;
      return;
    }
    var dx = x - this.lastX, dy = y - this.lastY, d = Math.sqrt(dx * dx + dy * dy);
    var dt = S.t - this.rollT;                     // steps since the ball was last drawn
    this.lastX = x; this.lastY = y; this.rollT = S.t;
    if (d > 60 || dt <= 0) { this.speed = 0; return; }   // it was moved, not rolled
    this.speed = d * STEPS / dt;                   // as pixels a game frame, whatever the draw rate
    if (d < 0.01) return;
    this.heading = Math.atan2(dy, dx);
    var p = this.pole, tx = dx / d, ty = dy / d, th = d / this.DATA.ball.radius;
    var par = p[0] * tx + p[1] * ty, perp = -p[0] * ty + p[1] * tx;
    var par2 = par * Math.cos(th) + p[2] * Math.sin(th), z2 = -par * Math.sin(th) + p[2] * Math.cos(th);
    var q0 = par2 * tx - perp * ty, q1 = par2 * ty + perp * tx, nn = Math.sqrt(q0 * q0 + q1 * q1 + z2 * z2);
    this.pole = [q0 / nn, q1 / nn, z2 / nn];
  };

  G.ballFrame = function () {
    var B = this.DATA.ball, p = this.pole, best = 0, bd = -2, i, d;
    for (i = 0; i < B.n; i++) {
      d = B.poles[i][0] * p[0] + B.poles[i][1] * p[1] + B.poles[i][2] * p[2];
      if (d > bd) { bd = d; best = i; }
    }
    return best;
  };

  // ----------------------------------------------------------- the camera --
  /* Why it is written this way: the first camera chose its goal afresh every
   * frame from three rules with hard thresholds (follow above a speed, stick
   * below a line, else the nearest framing to a prediction), and snapped to
   * the ball if it left the view. A ball near any threshold flipped the goal
   * frame by frame, and the view juddered. Now:
   *   - the goal is always a framing, and is KEPT until the ball is within
   *     KEEP lines of that framing's edge (or is not in it at all);
   *   - a new goal must be a framing that shows the ball NOW; the prediction
   *     only picks between those, so the camera never runs past the ball;
   *   - a move against the last move's direction waits TURN frames;
   *   - the one override is the chase: a ball about to leave the view is
   *     followed at CHASE, which no ball outruns. */
  /* CAMERAS TO CHOOSE BETWEEN (key K). All move in whole lines at a few fixed
   * speeds, none faster than 16 lines a game frame (8 a refresh) except the
   * pass-3 one, kept as it was. Every one: no move against the last move
   * inside CAM.TURN frames unless the ball is at the picture's edge. */
  var CAM_MODES = ["LATTICE (rest, or one fast move)", "DEAD ZONE (still while the ball is mid-screen)",
                   "LOOK-AHEAD (centres where the ball is going)", "GOAL + LOCK (the third pass's)",
                   "LEAD (ball low when rising, high when falling)"];
  /* what each camera does, in a line a player can tell apart on the screen (the settings panel) */
  var CAM_NOTES = ["the view rests on fixed framings and jumps between them in one fast move",
                   "the view stays still while the ball is mid-screen and moves only near an edge - the owner's pick",
                   "the view centres on where the ball is heading",
                   "the view goes to the area the ball is in and stays there - the game disks still use this one",
                   "the ball sits low on the screen while it rises and high while it falls"];
  function camSpeed(n) { return n >= 16 ? 16 : n >= 8 ? 8 : n >= 4 ? 4 : n >= 2 ? 2 : 0; }

  G.moveCamera = function () {
    this.clipT = this.clipTarget();
    if (this.clipT >= 0) { this.moveCameraTo(this.clipT); return; }
    if (this.camMode === 3) { this.moveCameraGoal(); return; }
    var S = this.sim, fr = this.framings, top = fr[0], bottom = fr[fr.length - 1];
    var line = lineOf(S.y), playing = S.state === FF.ST_PLAY, m = this.camMode;
    var vl = playing ? (S.vy * STEPS / 256) / 1.2 : 0, av = vl < 0 ? -vl : vl;
    if (S.state === FF.ST_WORM) line = lineOf(this.table.worms[S.worm_to].y);
    else if (S.state === FF.ST_DRAINED && S.fin && S.fin < 4) line = FIN_LINE;
    else if (S.state === FF.ST_DRAINED || (S.state === FF.ST_HOLE && S.hole_serve)) line = lineOf(this.table.plunger.rest_y);
    var cam = this.cam, on = line - cam, step = 0, i, d, a, bd, best, t, sp;
    if (m === 1 && !playing) {                     // DEAD ZONE, no ball in play: nothing on the picture is judged
      t = on < 50 ? line - 50 : (on > 150 ? line - 150 : cam);     // against the move, so the place the ball is or
      this.moveCameraTo(Math.max(top, Math.min(bottom, t)));       // will next appear is brought into the zone at
      return;                                                      // the CHASE speed - there before the ball is
    }
    this.camFrame = (this.camFrame || 0) + 1;
    if (m === 0) {                                 // LATTICE
      if ((cam === this.camGoal && (on < 26 || on >= VIEW_H - 26)) || (playing && (on < 10 || on >= VIEW_H - 10))) {
        bd = 1e9; best = -1;
        for (i = 0; i < fr.length; i++) {
          d = Math.abs(fr[i] + VIEW_H / 2 - (line + vl * 8));
          if (line >= fr[i] + 30 && line < fr[i] + VIEW_H - 30 && d < bd) { bd = d; best = i; }
        }
        if (best < 0) for (i = 0; i < fr.length; i++) {
          d = Math.abs(fr[i] + VIEW_H / 2 - line);
          if (d < bd) { bd = d; best = i; }
        }
        this.camGoal = fr[best];
      }
      d = this.camGoal - cam;
      step = d > 0 ? Math.min(16, d) : -Math.min(16, -d);
    } else if (m === 1) {                          // DEAD ZONE: the middle half of the screen
      d = on < 50 ? on - 50 : (on > 150 ? on - 150 : 0);
      a = d < 0 ? -d : d;
      if (a >= 2) {
        sp = camSpeed(Math.max(2, Math.min(16, Math.ceil(av))));
        if (sp < 16 && sp < av) sp *= 2;
        while (sp > a) sp >>= 1;
        step = d < 0 ? -sp : sp;
      }
    } else if (m === 2) {                          // LOOK-AHEAD
      t = line + Math.max(-60, Math.min(60, vl * 8)) - VIEW_H / 2;
      if (line > 440 && vl > -3) t = bottom;       // the flipper zone is sticky
      t = Math.max(top, Math.min(bottom, Math.round(t)));
      d = t - cam; a = d < 0 ? -d : d;
      sp = a >= 96 ? 16 : a >= 44 ? 8 : a >= 18 ? 4 : a >= 8 ? 2 : 0;       // nearer is slower: no overshoot
      if (sp === 0 && this.camDir && a >= 2 && this.camFrame - this.camMoved < 2) sp = 2;   // finish the move
      step = d < 0 ? -Math.min(sp, a) : Math.min(sp, a);
    } else {                                       // LEAD
      if (vl < -1.5) this.camLead = -1; else if (vl > 1.5) this.camLead = 1;
      t = line - (this.camLead < 0 ? 134 : 66);
      if (line > 440 && this.camLead > 0) t = bottom;
      t = Math.max(top, Math.min(bottom, t));
      d = t - cam; a = d < 0 ? -d : d;
      sp = a >= 40 ? 16 : a >= 12 ? 4 : 0;
      if (sp === 0 && a >= 4 && this.camFrame - this.camMoved < 2) sp = 4;
      step = d < 0 ? -Math.min(sp, a) : Math.min(sp, a);
    }
    var must = playing && (on < 10 || on >= VIEW_H - 10);
    if (must && m !== 0) step = on < 10 ? -16 : 16;   // the ball is at the edge: go with it (the lattice re-aims)
    if (m === 1 && playing) {                      // DEAD ZONE: a ball faster than the camera's 16 lines a frame, heading
      if (vl < -16 && on < CAM.EDGE) { step = -CAM.CHASE; must = true; }             // out of the view and within EDGE
      else if (vl > 16 && on >= VIEW_H - CAM.EDGE) { step = CAM.CHASE; must = true; }   // of that edge, is CHASEd: it
    }                                              // would otherwise leave the picture (24 frames in 30,000)
    if (!(must && (step < 0 ? vl < -4 : vl > 4)) && step && this.camDir && (step > 0 ? 1 : -1) !== this.camDir &&
        this.camFrame - this.camMoved < CAM.TURN) step = 0;      // it moved the other way a moment ago: wait
    cam += step;
    if (cam < top) cam = top;
    if (cam > bottom) cam = bottom;
    if (cam !== this.cam) { this.camDir = cam > this.cam ? 1 : -1; this.camMoved = this.camFrame; }
    this.cam = cam;
    if (playing && (line < cam - 40 || line >= cam + VIEW_H + 40)) {       // a ball that was MOVED: a cut
      this.cam = Math.max(top, Math.min(bottom, line - VIEW_H / 2));
      this.camGoal = this.cam;
    }
    if (m !== 0) this.camGoal = this.cam;
  };

  G.moveCameraGoal = function () {
    var S = this.sim, fr = this.framings, top = fr[0], bottom = fr[fr.length - 1];
    var line = lineOf(S.y), playing = S.state === FF.ST_PLAY;
    var vl = playing ? (S.vy * STEPS / 256) / 1.2 : 0;                    // lines a game frame
    // a held ball is not followed: the camera goes where the ball will next appear, and is there first
    if (S.state === FF.ST_WORM) line = lineOf(this.table.worms[S.worm_to].y);
    else if (S.state === FF.ST_DRAINED && S.fin && S.fin < 4) line = FIN_LINE;
    else if (S.state === FF.ST_DRAINED || (S.state === FF.ST_HOLE && S.hole_serve)) line = lineOf(this.table.plunger.rest_y);
    var goal = this.camGoal, i, d, bd, best = -1, any = -1, ad_, pred;
    this.camFrame = (this.camFrame || 0) + 1;
    if (line < goal + CAM.KEEP || line >= goal + VIEW_H - CAM.KEEP) {
      pred = line + vl * CAM.LOOKAHEAD;
      bd = 1e9; ad_ = 1e9;
      for (i = 0; i < fr.length; i++) {
        d = Math.abs(fr[i] + VIEW_H / 2 - pred);
        if (line >= fr[i] + CAM.SHOW && line < fr[i] + VIEW_H - CAM.SHOW && d < bd) { bd = d; best = i; }
        d = Math.abs(fr[i] + VIEW_H / 2 - line);
        if (d < ad_) { ad_ = d; any = i; }
      }
      goal = fr[best >= 0 ? best : any];
      this.camGoal = goal;
    }
    var dist = goal - this.cam, ad = Math.abs(dist), dir = dist > 0 ? 1 : (dist < 0 ? -1 : 0), sp = CAM.SPEEDS[0];
    for (i = 0; i < CAM.FAR.length; i++) if (ad > CAM.FAR[i]) sp = CAM.SPEEDS[i];
    var on = line - this.cam, chase = 0, must = false;
    if (playing) {                                // the chase: the ball is about to leave the picture
      if ((on < CAM.EDGE && vl < 0) || on < CAM.SHOW) chase = -1;
      else if ((on >= VIEW_H - CAM.EDGE && vl > 0) || on >= VIEW_H - CAM.SHOW) chase = 1;
      must = on < CAM.SHOW || on >= VIEW_H - CAM.SHOW;
    } else if (ad > CAM.FAR[CAM.FAR.length - 1]) {
      sp = CAM.CHASE;                             // a held ball: be where it will come out before it does
    }
    if (chase) {
      dir = chase;
      sp = CAM.CHASE;
      ad = chase < 0 ? this.cam - top : bottom - this.cam;
    }
    if (!must && dir && this.camDir && dir !== this.camDir && this.camFrame - this.camMoved < CAM.TURN) {
      return;                                     // it moved the other way a moment ago: wait
    }
    if (!chase && playing && vl * dir < -CAM.AGAINST) {
      return;                                     // the ball is going the other way: rest, do not move away from it
    }
    if (dir && ad) {
      this.cam += dir * Math.min(ad, sp);
      this.camDir = dir;
      this.camMoved = this.camFrame;
    }
    if (playing && (line < this.cam || line >= this.cam + VIEW_H)) {      // only ever a ball that was MOVED
      this.cam = Math.max(top, Math.min(bottom, line - VIEW_H / 2));      // (a serve, a kick-out): a cut
    }
  };

  // ----------------------------------------------------------- the lamps --
  /* THE LAMPS, FROM THE RECORDS (art/props/props.json, `light`): the page draws
   * what the records say. lampStatesPage below is the page's first lamp logic,
   * kept as the check: web_check.js runs both over a long autoplay. */
  G.lampDerived = function () {
    var S = this.sim, EV = FF.EV, t = S.t, at = this.evAt, m = S.mode, o, i, d;
    if (S.state === FF.ST_OVER || (S.bonus_hold && S.state === FF.ST_DRAINED) || S.tilted) o = 0;
    else if (S.state === FF.ST_PLAY && S.reg === S.R.PLUNGER && S.gate) o = 1;
    else if (m) o = 2;
    else if (S.lock_lit) o = 3;
    else if (S.hole_lit) o = 4;
    else if (S.skill_t && S.state === FF.ST_PLAY) o = 5;
    else o = 6;
    d = {always: 1, obj: o,
         want_lane: (o === 1 || o === 5) ? S.skill_lane : -1,
         want_arrows: (o === 2 && (m === 1 || m === 3)) ? 1 : 0,
         want_ramp: (o === 6 || (o === 2 && (m === 1 || m === 3))) ? 1 : 0,
         want_jackpot: (o === 3 || o === 4 || (o === 2 && m === 2)) ? 1 : 0,
         want_bumpers: (o === 2 && m === 4) ? 1 : 0,
         want_standups: (o === 2 && m === 5) ? 1 : 0,
         want_lock: (S.lock_lit && (o === 2 || o === 3)) ? S.locks + 1 : 0,
         want_mode: o === 4 ? S.next_mode : 0};
    for (i = 0; i < 3; i++) d["hit_bumper_" + i] = t - (at[EV.BUMPER * 256 + i] || -9999) < 20 ? 1 : 0;
    for (i = 0; i < 4; i++) d["hit_standup_" + i] = t - (at[EV.STANDUP * 256 + i] || -9999) < 32 ? 1 : 0;
    return d;
  };
  G.lampStates = function () {
    var rules = this.DATA.lampRules, S = this.sim, t = S.t, d, lit = [], i, r, at = this.evAt;
    if (this.help) return HP().lamps(this);        // AT/HP: a help page's lamps; attract's show
    if (this.attract) return AT().lamps(this);
    if (!rules) return this.lampStatesPage();
    d = this.lampDerived();
    function test(T) {
      if (!T) return 0;
      var n = T[0], k = n.indexOf("["), v;
      v = n in d ? d[n] : (k > 0 ? S[n.slice(0, k)][parseInt(n.slice(k + 1), 10)] : S[n]);
      if (T[1] === "ge") return v >= T[2] ? 1 : 0;
      if (T[1] === "eq") return v === T[2] ? 1 : 0;
      if (T[1] === "bit") return (v >> T[2]) & 1;
      if (T[1] === "nz") return v ? 1 : 0;
      return v ? 0 : 1;
    }
    var blink = ((t / BLINK_STEPS) | 0) & 1;
    function rule(r) {
      var code, when;
      if (!r) return 0;
      if (r[0] === "steady") return test(r[1]);
      if (r[0] === "blink") return test(r[2]) ? blink : test(r[3]);
      code = FF.EV[r[2].slice(3)];                 // flash: FRAMES after the event, then the rule under it
      when = at[r[3] === "any" ? "any" + code : code * 256 + r[3]];
      if (when !== undefined && t - when < r[1] * STEPS) return 1;
      return rule(r[4]);
    }
    for (i = 0; i < rules.length; i++) lit.push(rule(rules[i]));
    return lit;
  };

  G.lampStatesPage = function () {
    var S = this.sim, lit = [], i, t = S.t, f = this.flash;
    var blink = ((t / BLINK_STEPS) | 0) & 1;
    function fl(n) { return f[n] > t; }
    for (i = 0; i < 44; i++) lit.push(0);
    for (i = 0; i < 3; i++) lit[i] = (S.lanes >> i) & 1;
    for (i = 0; i < 3; i++) lit[3 + i] = fl(3 + i) ? 1 : 0;
    for (i = 0; i < 7; i++) lit[6 + i] = (S.drops >> i) & 1;                 // a target that is up shows its card
    for (i = 0; i < 4; i++) lit[13 + i] = fl(13 + i) ? 0 : 1;               // lit; dark while it was just hit
    lit[17] = 1;
    lit[18] = 1;
    lit[19] = 0;
    lit[20] = S.spin_v[0] > 0 ? 1 : 0;
    lit[21] = S.spin_v[1] > 0 ? 1 : 0;
    for (i = 0; i < 3; i++) lit[22 + i] = i < S.locks ? 1 : 0;
    lit[25] = S.cool_worm ? 0 : 1;
    lit[26] = S.cool_worm ? 0 : 1;
    for (i = 0; i < 5; i++) lit[27 + i] = (S.mode === i + 1) ? 1 : 0;
    for (i = 0; i < 5; i++) lit[32 + i] = S.mult >= i + 2 ? 1 : 0;
    for (i = 0; i < 4; i++) lit[37 + i] = fl(37 + i) ? 1 : 0;
    lit[41] = S.kickback;
    lit[42] = S.save_t > 0 ? 1 : 0;
    lit[43] = 0;
    // THE WANTED SHOT BLINKS, three times a second: the table points at the goal
    var want = this.objective().lamps;
    for (i = 0; i < want.length; i++) lit[want[i]] = blink;
    if (fl(43)) lit[43] = 1;                       // a jackpot lights its lamp for a second and a half
    return lit;
  };

  /* the 256 colours for this frame: the table's, the ball's, the lamps as the
   * rules have them, and each cycle's run turned (PALETTE.md) */
  G.buildPalette = function () {
    var D = this.DATA, pal = this.pal, src = D.pal, i, k, c, lm, n, a, step, turn, to;
    for (i = 0; i < 256; i++) { pal[i * 3] = src[i][0]; pal[i * 3 + 1] = src[i][1]; pal[i * 3 + 2] = src[i][2]; }
    if (this.sim.mode === 3 && !this.help) {      // Lights Out is a palette mood: the table's 64 colours go dim
                                                  // (AT/HP: a help page shows the table at full)
      for (i = 0; i < 64 * 3; i++) pal[i] = (pal[i] * 5) >> 4;
    }
    for (i = 0; i < 16; i++) {
      c = D.ball.pal[i];
      pal[(64 + i) * 3] = c[0]; pal[(64 + i) * 3 + 1] = c[1]; pal[(64 + i) * 3 + 2] = c[2];
    }
    var lit = this.lampStates();
    for (i = 0; i < D.lamps.length; i++) {
      lm = D.lamps[i];
      c = lit[i] ? lm.on : lm.off;
      pal[lm.core * 3] = c[0]; pal[lm.core * 3 + 1] = c[1]; pal[lm.core * 3 + 2] = c[2];
      c = lit[i] ? lm.halo_on : lm.halo_off;
      pal[lm.halo * 3] = c[0]; pal[lm.halo * 3 + 1] = c[1]; pal[lm.halo * 3 + 2] = c[2];
    }
    var phase = Math.floor((this.sim.t + (this.idle || 0)) * CYCLE_HZ / RATE);   // (AT/HP: idle is attract's and help's images, as steps)
    for (i = 0; i < D.cycles.length; i++) {
      c = D.cycles[i]; n = c.len; a = c.start; turn = c.turn;
      step = c.name === "starfield twinkle" ? phase >> 1 : phase;
      for (k = 0; k < n; k++) {
        to = (((k + step * turn) % n) + n) % n;
        pal[(a + to) * 3] = src[a + k][0]; pal[(a + to) * 3 + 1] = src[a + k][1]; pal[(a + to) * 3 + 2] = src[a + k][2];
      }
    }
    for (i = 0; i < 256; i++) {
      this.pal32[i] = (255 << 24) | (pal[i * 3 + 2] << 16) | (pal[i * 3 + 1] << 8) | pal[i * 3];
    }
  };

  // ---------------------------------------------------------- the displays --
  function glyph(font, ch) { return font[ch] || font[" "]; }

  G.text = function (dots, font, x, y, str, shade) {
    var i, r, c, rows, g;
    for (i = 0; i < str.length; i++) {
      g = glyph(font, str.charAt(i));
      rows = g.split("/");
      for (r = 0; r < rows.length; r++) {
        for (c = 0; c < rows[r].length; c++) {
          if (rows[r].charAt(c) === "1" && x + c >= 0 && x + c < 64 && y + r >= 0 && y + r < 24) dots[(y + r) * 64 + x + c] = shade;
        }
      }
      x += rows[0].length + 1;
    }
  };

  G.textWidth = function (font, str) {
    var w = 0, i;
    for (i = 0; i < str.length; i++) w += glyph(font, str.charAt(i)).split("/")[0].length + 1;
    return w - 1;
  };

  G.centre = function (dots, font, y, str, shade) {
    this.text(dots, font, (64 - this.textWidth(font, str)) >> 1, y, str, shade);
  };

  function commas(n) {
    var s = String(n), out = "";
    while (s.length > 3) { out = "," + s.slice(-3) + out; s = s.slice(0, -3); }
    return s + out;
  }

  function clean(s, n) { return s.replace(/[^A-Z0-9 .:>,-]/g, " ").slice(0, n); }

  /* Both displays say what to do; the one in view is the one that matters.
   *   the scanner (upper): the objective in big letters, then ball, locks, bonus
   *   the helm (lower):    the score, the objective in small letters, a mode's timer
   * A message takes over both for its three seconds. */
  G.drawDisplays = function () {
    var S = this.sim, F3 = this.DATA.font3, F5 = this.DATA.font5, d, i, x;
    var o = this.objective(), msg = this.message;
    var k = this.clipFrame(), px, d1;
    if (this.attract) { AT().display(this); return; }     // AT/HP
    if (k >= 0) {                                  // a clip: one picture, on both panels
      px = this.clips[this.clip].px; d = this.dots[0]; d1 = this.dots[1];
      for (i = 0; i < 1536; i++) d[i] = d1[i] = CLIP_SHADE[px[k * 1536 + i]];
      return;
    }
    d = this.dots[0];
    for (i = 0; i < d.length; i++) d[i] = 0;
    if (msg) {
      this.centre(d, F3, 3, clean(msg.a, 16), 15);
      this.centre(d, F3, 11, clean(msg.b, 16), 12);
    } else {
      this.centre(d, F5, 0, clean(o.big[0], 10).replace(/[.:>]/g, " "), 15);
      this.centre(d, F5, 8, clean(o.big[1], 10).replace(/[.:>]/g, " "), 13);
    }
    for (x = 2; x < 62; x += 3) d[17 * 64 + x] = 4;
    this.centre(d, F3, 19, "BALL " + S.ball + " LOCK " + S.locks + " X" + S.mult, 9);
    d = this.dots[1];
    for (i = 0; i < d.length; i++) d[i] = 0;
    this.centre(d, F5, 0, commas(S.score), 15);
    for (x = 2; x < 62; x++) d[8 * 64 + x] = 4;
    if (this.skillPage()) { this.drawSkill(d); return; }
    this.centre(d, F3, 10, clean(msg ? msg.a : o.small[0], 16), msg ? 15 : 12);
    this.centre(d, F3, 16, clean(msg ? msg.b : o.small[1], 16), 12);
    if (S.mode_t) {
      var left = Math.ceil(60 * S.mode_t / S.K.MODE_T);
      for (x = 0; x < 60; x++) {
        var sh = x < left ? 15 - ((x * 10 / 60) | 0) : 1;
        d[22 * 64 + 2 + x] = sh; d[23 * 64 + 2 + x] = sh;
      }
    }
  };

  /* THE SKILL SHOT'S PAGE, under the score and its rule (sim/DISPLAY-SKILL.md): PLUNGE FOR, and the
   * three top lanes as they stand on the table, left to right. The wanted lane is the only one FILLED,
   * and it pulses with its lamp on the table - bright while the lamp is lit, dim while it is dark - so
   * it is the wanted one at any instant, on any card. While the plunger is drawn a ball sits in the
   * lane that pull would send it to, and past the lanes an arrow shows for the full pull's orbit. */
  G.drawSkill = function (d) {
    var S = this.sim, F3 = this.DATA.font3, lit = (Math.floor(S.t / BLINK_STEPS) & 1) === 1;
    var pull = this.plungerPull(), aim = pull ? 2 - ((pull - 1) >> 1) : -2, k, r, c, cell, x0, v, mark;
    this.centre(d, F3, 10, "PLUNGE FOR", 15);
    for (k = 0; k < 3; k++) {
      cell = SKILL_CELL[k === S.skill_lane ? (lit ? "bright" : "dim") : "hollow"];
      mark = k === S.skill_lane ? SKILL_HOLE : SKILL_BALL;
      x0 = SKILL_X + 16 * k;
      for (r = 0; r < 8; r++) {
        for (c = 0; c < 16; c++) {
          v = cell[r].charCodeAt(c) - 48;
          if (k === aim && r >= 2 && r < 6 && c >= 6 && c < 10) v = mark[r - 2].charCodeAt(c - 6) - 48;
          d[(SKILL_Y + r) * 64 + x0 + c] = CLIP_SHADE[v];
        }
      }
    }
    if (aim === -1) {                                // the fourth notch: past the lanes, round the arch
      for (r = 0; r < 8; r++) for (c = 0; c < 8; c++) d[(SKILL_Y + r) * 64 + c] = CLIP_SHADE[SKILL_PAST[r].charCodeAt(c) - 48];
    }
  };

  // -------------------------------------------------------------- drawing --
  G.sprite = function (s, x, y) {
    var f = this.frame, cam = this.cam, w = s.w, h = s.h, px = s.px, i, j, sy, sx, v;
    for (j = 0; j < h; j++) {
      sy = y + j - cam;
      if (sy < 0 || sy >= VIEW_H) continue;
      for (i = 0; i < w; i++) {
        v = px[j * w + i];
        sx = x + i;
        if (v !== 255 && sx >= 0 && sx < VIEW_W) f[sy * VIEW_W + sx] = v;
      }
    }
  };

  /* THE BALL, AND THE COVER LAYER. (x, y): the ball's centre in world pixels and lines. `floor`: the
   * ball is on the floor (the model's level 0) - then a pixel of its frame that falls on a bit of the
   * cover layer is NOT drawn, and what is there stays: the ramp's rails, hoops and wires go over the
   * ball. On the ramp (level 1) the ball is drawn whole. The layer is art/eh-cover-vga.png, the file
   * the engine packs (sim/ffcover.py); nothing else in the page reads it. `lastBall` is what was
   * drawn, for web_check.js. */
  G.drawBall = function (x, y, frame, floor) {
    var B = this.DATA.ball, f = this.frame, cam = this.cam, w = B.w, h = B.h, src = this.ballFrames, base = frame * w * h;
    var ox = x - (w >> 1), oy = y - (h >> 1), hot;
    if (frame < 0) {                              // a blur frame: -1 - (direction * 3 + variant)
      var k = -1 - frame;
      w = B.bw; h = B.bh; src = this.ballBlur; base = k * w * h;
      hot = B.bhot[(k / 3) | 0];
      ox = x - hot[0]; oy = y - hot[1];
    }
    var i, j, sx, sy, v, wy, cover = this.cover, cut = 0;
    for (j = 0; j < h; j++) {
      wy = oy + j; sy = wy - cam;
      if (sy < 0 || sy >= VIEW_H || wy < 0 || wy >= WORLD_H) continue;
      for (i = 0; i < w; i++) {
        v = src[base + j * w + i];
        sx = ox + i;
        if (v === 255 || sx < 0 || sx >= VIEW_W) continue;
        if (floor && (cover[wy * 40 + (sx >> 3)] & (128 >> (sx & 7)))) { cut += 1; continue; }
        f[sy * VIEW_W + sx] = 64 + v;
      }
    }
    return {ox: ox, oy: oy, w: w, h: h, src: src, base: base, floor: floor, cut: cut};
  };

  /* THE PROPS (art/props/props.json, sim/props.py): each is a box of the plate
   * with a few poses; pose 0 is the plate itself. An event starts a prop's one
   * hit pose for its `frames`; a spinner and the plunger follow the model. */
  G.propHit = function (kind, n, t) {
    for (var i = 0; i < this.props.length; i++) {
      if (this.props[i].kind === kind && this.props[i].n === n) this.props[i].at = t;
    }
  };
  G.propPose = function (p) {
    var S = this.sim, K = S.K;
    if (this.attract) return 0;                    // AT/HP: in attract every prop but the lamps rests
    if (p.kind === "sling" || p.kind === "kickback") return S.t - p.at < p.frames * STEPS ? 1 : 0;
    if (p.kind === "spinner") {                    // face, three-quarter, edge, back; the last pose is the blur
      if (S.spin_v[p.n] > (K.SPIN_UNIT >> 3)) return p.poses.length - 1;
      if (!S.spin_v[p.n]) return 0;                // AT REST IT HANGS FACE ON, wherever spin_a stopped: the angle is
                                                   // kept from ball to ball, and a vane lying edge-on or on its back
                                                   // until next struck read as a prop in the wrong state
      return Math.floor(S.spin_a[p.n] * 4 / K.SPIN_UNIT) & 3;
    }
    if (p.kind === "plunger") {                    // drawn back two poses a notch; let go, it is seen on its way back:
      if (this.plungerPull()) return this.plungerPull();                 // half the pull for PL_SNAP steps, a quarter
      if (S.t - this.plAt < PL_SNAP) return this.plPose >> 1;            // for PL_SNAP more, then at rest
      if (S.t - this.plAt < 2 * PL_SNAP) return this.plPose >> 2;
      return 0;
    }
    if (p.kind === "hole") {                       // light: blink slow while a lock is lit, steady while the hole is open
      if (S.lock_lit || (S.fin && S.state === FF.ST_PLAY)) return (Math.floor(S.t / (12 * STEPS)) & 1) ? 0 : 1;
      return S.hole_lit ? 1 : 0;
    }
    return 0;
  };
  /* THE BALL RIDES THE PLUNGER'S CAP: while the plunger is drawn the ball is DRAWN that pose's ball_dy
   * lower than the model has it (the model's ball does not move while it charges; the record says how far
   * the cap is down in each pose). Nothing but the picture knows. */
  G.ballDy = function () {
    var pull = this.plungerPull(), i;
    if (!pull || !this.ballHeld()) return 0;
    for (i = 0; i < this.props.length; i++) if (this.props[i].kind === "plunger") return this.props[i].ballDy[pull] || 0;
    return 0;
  };
  G.drawProps = function () {
    var f = this.frame, cam = this.cam, i, p, pose, y, sy, o;
    for (i = 0; i < this.props.length; i++) {
      p = this.props[i];
      if (p.y + p.h <= cam || p.y >= cam + VIEW_H) continue;
      pose = this.propPose(p);
      if (!pose) continue;
      for (y = 0; y < p.h; y++) {
        sy = p.y + y - cam;
        if (sy < 0 || sy >= VIEW_H) continue;
        o = y * p.w * p.poses.length + pose * p.w;
        f.set(p.px.subarray(o, o + p.w), sy * VIEW_W + p.x);
      }
    }
  };

  G.render = function () {
    var S = this.sim, T = this.table, f = this.frame, cam = this.cam, i, j, x, y, r, d, v, sy;
    if (this.help) { HP().render(this); return; }  // AT/HP: a help page is the whole picture
    f.set(this.plate.subarray(cam * VIEW_W, (cam + VIEW_H) * VIEW_W));
    this.drawProps();
    // the displays' dots: 2 pixels by 2 lines each
    this.drawDisplays();
    var led0 = this.DATA.led0;
    for (i = 0; i < 2; i++) {
      r = T.displays[i]; d = this.dots[i];
      if (r[3] <= cam || r[1] >= cam + VIEW_H) continue;
      for (y = 0; y < 24; y++) {
        for (j = 0; j < 2; j++) {
          sy = r[1] + y * 2 + j - cam;
          if (sy < 0 || sy >= VIEW_H) continue;
          for (x = 0; x < 64; x++) {
            v = d[y * 64 + x];
            if (v) { f[sy * VIEW_W + r[0] + x * 2] = led0 + v; f[sy * VIEW_W + r[0] + x * 2 + 1] = led0 + v; }
          }
        }
      }
    }
    // locked probes, still, beside the hole
    var H = T.hole, hx = H.x >> 8, hy = lineOf(H.y);
    for (i = 0; !this.attract && i < S.locks; i++) this.drawBall(hx - 20 + i * 20, hy + 20, 3 + i * 40, true);   // (on the floor; AT/HP: no ball in attract)
    // the moon, the flippers
    var mp = T.moon.pos[S.moon];
    this.sprite(this.moonSprite, (mp[0] >> 8) + this.moonSprite.dx, lineOf(mp[1]) + this.moonSprite.dy);
    for (i = 0; i < 3; i++) {
      var poses = this.flips[i], F = S.FL[i];
      var k = Math.round(S.fp[i] * (poses.length - 1) / F.swing), s = poses[k];
      this.sprite(s, (F.px >> 8) + s.dx, lineOf(F.py) + s.dy);
    }
    // the ball: under the cover layer while it is on the floor, whole on the ramp
    this.lastBall = null;
    if (S.state === FF.ST_PLAY) {
      var B = this.DATA.ball, bx = S.x >> 8, by = lineOf(S.y) + this.ballDy(), fr;
      if (this.speed >= B.blur_on) this.blurred = true; else if (this.speed < B.blur_off) this.blurred = false;
      if (this.blurred) {
        var dir = Math.round(this.heading / (Math.PI / 4)) & 7, bit = this.lfsr & 1;
        this.lfsr = (this.lfsr >> 1) ^ (bit ? 0xB400 : 0);
        this.bvar = (this.bvar + 1 + bit) % 3;
        fr = -1 - (dir * 3 + this.bvar);
      } else {
        fr = this.ballFrame();
      }
      this.lastBall = this.drawBall(bx, by, fr, S.level === 0);
    }
    this.buildPalette();
  };

  /* palette the frame into 32-bit pixels; with showMap, tint what the map says is solid */
  G.toRGBA = function (out32) {
    var f = this.frame, p = this.pal32, i, n = VIEW_W * VIEW_H;
    for (i = 0; i < n; i++) out32[i] = p[f[i]];
    if (!this.showMap) return;
    var S = this.sim, x, y, row, c, c1, cam = this.cam, g = S.GATE, dr, k, col, q, px;
    for (y = 0; y < VIEW_H; y++) {
      row = (cam + y) >> 1;
      for (x = 0; x < VIEW_W; x++) {
        col = x >> 1;
        c = S.MAP0[row * 160 + col];
        if (!c && S.gate === 0 && col >= g[0] && row >= g[1] && col < g[0] + g[2] && row < g[1] + g[3]) {
          c = g[4][(row - g[1]) * g[2] + col - g[0]];
        }
        if (!c) {
          for (k = 0; k < 7; k++) {
            if (S.drops & (1 << k)) {
              dr = S.DROPS[k];
              if (col >= dr[0] && row >= dr[1] && col < dr[0] + dr[2] && row < dr[1] + dr[3]) {
                c = dr[4][(row - dr[1]) * dr[2] + col - dr[0]];
                if (c) break;
              }
            }
          }
        }
        c1 = S.MAP1[row * 160 + col];
        q = y * VIEW_W + x; px = out32[q];
        if (c) {
          var m = c >> 6;                          // wall red, rubber pink, kicker yellow
          px = mix(px, m === 3 ? 0x00D8FF : (m === 2 ? 0xC878FF : 0x3C3CFF), 110);
        }
        if (!c1 && ((x + y) & 3) === 0) px = mix(px, 0xFF78C0, 150);        // the ramp's channel, dotted
        out32[q] = px;
      }
    }
  };

  function mix(a, b, t) {                          // 0xAABBGGRR colours; t of 256 toward b
    var r = ((a & 255) * (256 - t) + (b & 255) * t) >> 8;
    var g = (((a >> 8) & 255) * (256 - t) + ((b >> 8) & 255) * t) >> 8;
    var bl = (((a >> 16) & 255) * (256 - t) + ((b >> 16) & 255) * t) >> 8;
    return (255 << 24) | (bl << 16) | (g << 8) | r;
  }

  // ------------------------------------------------------------- the page --
  function attach(doc, win) {
    var DATA = JSON.parse(doc.getElementById("data").textContent);
    var game = new Game(DATA);
    if (AT() && DATA.attract) { game.autoAttract = true; AT().enter(game); }   // AT/HP: the page opens in attract, and goes back to it
    var canvas = doc.getElementById("screen"), ctx = canvas.getContext("2d");
    var img = ctx.createImageData(VIEW_W, VIEW_H);
    var out32 = new Uint32Array(img.data.buffer);
    var keys = 0, paused = false, debug = true, lookDir = 0;
    var latch = 0;
    var everyRefresh = false;                      // key B: draw on every refresh, or on every other one
    var el = function (id) { return doc.getElementById(id); };
    var KEYMAP = {
      KeyZ: 1, ShiftLeft: 1, Slash: 2, KeyM: 2, ShiftRight: 2, Space: 4, ArrowDown: 4, Enter: 4,
      ArrowLeft: 8, KeyA: 8, ArrowRight: 16, KeyD: 16, ArrowUp: 32, KeyW: 32
    };
    function codeOf(e) {
      if (e.code) return e.code;
      var k = e.key || "";                         // an old browser: make a code out of the key
      if (k === " ") return "Space";
      if (k === "/") return "Slash";
      if (k === "Shift") return e.location === 2 ? "ShiftRight" : "ShiftLeft";
      if (k.length === 1) return "Key" + k.toUpperCase();
      return k;
    }
    /* WHICH KEYS ARE DOWN, by code, so that two keys on one flipper do not let go of it together -
     * and so that a Shift whose key-up never came can be dropped. With BOTH Shift keys down, Windows
     * sends no key-up for the first one let go: the page then held that flipper up until the same
     * Shift was pressed and let go again. Every key event says whether any Shift is down
     * (e.shiftKey); when none is, neither Shift is held, whatever events were lost. */
    var heldKeys = {}, padKeys = 0;                // (padKeys: the on-screen buttons)
    function rekey() {
      var c2;
      keys = padKeys;
      for (c2 in heldKeys) keys |= KEYMAP[c2];
    }
    function shifts(e) {
      if (e.shiftKey === false) { delete heldKeys.ShiftLeft; delete heldKeys.ShiftRight; }
    }
    function toggle(c) {                          // the page's own commands, by key or by button
      if (c === "KeyP") paused = !paused;
      else if (c === "KeyR") { game.restart(); paused = false; }
      else if (c === "KeyC") game.showMap = !game.showMap;
      else if (c === "KeyL") { game.freeLook = !game.freeLook; lookDir = 0; }
      else if (c === "KeyI") debug = !debug;
      else if (c === "KeyB") everyRefresh = !everyRefresh;
      else if (c === "KeyK") game.camMode = (game.camMode + 1) % CAM_MODES.length;
      else if (/^Digit[1-5]$/.test(c)) game.camMode = parseInt(c.slice(5), 10) - 1;     // a camera by its number
      else if (c === "KeyH") { if (HP() && DATA.help) HP().toggle(game); }       // AT/HP: H is help (the trial moved to T)
      else if (c === "KeyT") {
        var was = game.attract;
        game.setRate(game.rate === 70 ? 140 : 70); owed = 0;
        if (was && AT()) AT().enter(game);
      }
      said(c);
    }
    /* what a key just changed, over the picture for two seconds: the eye is on the table */
    var toastEnd = 0;
    function said(c) {
      var t = el("toast"), w = "";
      if (c === "KeyK" || /^Digit[1-5]$/.test(c)) w = "CAMERA " + (game.camMode + 1) + ": " + camName(game.camMode);
      else if (c === "KeyT") w = "PHYSICS " + (game.rate || 140) + " STEPS A SECOND";
      else if (c === "KeyB") w = "DRAW " + (everyRefresh ? "EVERY REFRESH" : "EVERY OTHER REFRESH");
      else if (c === "KeyL") w = "FREE LOOK " + (game.freeLook ? "ON" : "OFF");
      else if (c === "KeyC") w = "COLLISION MAP " + (game.showMap ? "ON" : "OFF");
      if (!t || !w) return;
      t.textContent = w;
      t.style.display = "block";
      toastEnd = Date.now() + 2000;
    }
    function camName(i) { return CAM_MODES[i].replace(/ *\(.*$/, ""); }
    function esc(x) { return String(x).replace(/&/g, "&amp;").replace(/</g, "&lt;"); }
    var panelWas = "";
    function panel() {
      var i, h, rows = [], p = el("settings"), t = el("toast");
      if (t && toastEnd && Date.now() > toastEnd) { t.style.display = "none"; toastEnd = 0; }
      if (!p) return;
      function row(name, value, keys, note) {
        rows.push("<tr><td>" + name + "</td><td><b>" + esc(value) + "</b>" + (note ? "<br><span>" + esc(note) + "</span>" : "") +
                  "</td><td>" + keys + "</td></tr>");
      }
      row("camera", (game.camMode + 1) + " of " + CAM_MODES.length + ": " + camName(game.camMode),
          "<kbd>K</kbd> next<br><kbd>1</kbd>-<kbd>" + CAM_MODES.length + "</kbd> pick", CAM_NOTES[game.camMode]);
      row("physics", (game.rate || 140) + " steps a second" + (game.rate === 70 ? " (a trial: two a frame)" : ""), "<kbd>T</kbd>", "");
      row("draw", (everyRefresh ? "every refresh" : "every game frame") + ", " + drawRate.toFixed(0) + " a second here",
          "<kbd>B</kbd>", "the game: 35 a second, or the ball at 70");
      row("free look", game.freeLook ? "ON" : "off", "<kbd>L</kbd>", "");
      row("collision map", game.showMap ? "ON" : "off", "<kbd>C</kbd>", "");
      h = "<table>" + rows.join("") + "</table><div class=\"cams\">";
      for (i = 0; i < CAM_MODES.length; i++) {
        h += "<span data-c=\"" + (i + 1) + "\"" + (i === game.camMode ? " class=\"on\"" : "") + ">" + (i + 1) + " " +
             esc(camName(i)) + "</span>";
      }
      h += "</div>";
      if (h !== panelWas) { p.innerHTML = h; panelWas = h; }
    }
    function key(e, down) {
      var c = codeOf(e), bit = KEYMAP[c];
      if (e.ctrlKey || e.metaKey || e.altKey) return;      // the browser's own shortcuts stay the browser's
      // AT/HP: an open help page takes every key; attract takes the keys that start a game
      if ((HP() && HP().key(game, c, down, e.repeat)) || (AT() && AT().key(game, c, down))) {
        shifts(e); rekey(); e.preventDefault();
        return;
      }
      if (game.freeLook && (c === "ArrowUp" || c === "ArrowDown")) {
        lookDir = down ? (c === "ArrowUp" ? -1 : 1) : 0;
        e.preventDefault();
        return;
      }
      if (bit) {
        if (down) { heldKeys[c] = 1; latch |= bit; } else delete heldKeys[c];
        shifts(e);
        rekey();
        e.preventDefault();
        return;
      }
      shifts(e);
      rekey();
      // EVERY key the page handles is taken from the browser, down and up: a browser with
      // find-as-you-type otherwise starts a search on B, C, L, P, R or I
      if (/^(Key[PRCLIBKHT]|Digit[1-5])$/.test(c)) e.preventDefault(); else return;
      if (!down || e.repeat) return;
      toggle(c);
    }
    doc.addEventListener("keydown", function (e) { key(e, true); });
    doc.addEventListener("keyup", function (e) { key(e, false); });
    win.addEventListener("blur", function () { heldKeys = {}; padKeys = 0; keys = 0; lookDir = 0; });
    // the picture takes the keyboard when it is clicked
    canvas.setAttribute("tabindex", "0");
    function grab() { if (canvas.focus) canvas.focus(); }
    canvas.addEventListener("mousedown", grab);
    canvas.addEventListener("touchstart", grab);
    grab();
    if (el("settings")) el("settings").addEventListener("click", function (e) {      // a camera's name picks it
      var c = e.target && e.target.getAttribute && e.target.getAttribute("data-c");
      if (c) { toggle("Digit" + c); grab(); }
    });
    var tg = doc.querySelectorAll("#toggles button"), ti;
    function bindToggle(b) {
      b.addEventListener("click", function (e) { toggle(b.getAttribute("data-t")); e.preventDefault(); grab(); });
    }
    for (ti = 0; ti < tg.length; ti++) bindToggle(tg[ti]);

    // the on-screen buttons: touch, pen or mouse
    var pads = doc.querySelectorAll("#pad div"), i;
    function bind(pad) {
      var bit = parseInt(pad.getAttribute("data-k"), 10);
      function on(e) {
        if ((HP() && HP().pad(game, bit)) || (AT() && AT().pad(game, bit))) { e.preventDefault(); return; }   // AT/HP
        padKeys |= bit; latch |= bit; rekey(); pad.className = "on"; e.preventDefault();
      }
      function off(e) { padKeys &= ~bit; rekey(); pad.className = ""; e.preventDefault(); }
      if (win.PointerEvent) {
        pad.addEventListener("pointerdown", on);
        pad.addEventListener("pointerup", off);
        pad.addEventListener("pointercancel", off);
        pad.addEventListener("pointerleave", off);
      } else {
        pad.addEventListener("touchstart", on);
        pad.addEventListener("touchend", off);
        pad.addEventListener("touchcancel", off);
        pad.addEventListener("mousedown", on);
        pad.addEventListener("mouseup", off);
        pad.addEventListener("mouseleave", off);
      }
    }
    for (i = 0; i < pads.length; i++) bind(pads[i]);

    // a 320x200 picture on a 4:3 tube: every pixel 1.2 times as tall as wide
    function size() {
      var w = win.innerWidth || 640, h = win.innerHeight || 480;
      var s = Math.min((w - 16) / 320, (h - 100) / 240);
      if (w > 760) s = Math.min((w - 380) / 320, (h - 100) / 240);
      s = s >= 1 ? Math.floor(s * 2) / 2 : Math.max(0.5, s);   // half steps: 1.5x on a small screen
      canvas.style.width = Math.round(320 * s) + "px";
      canvas.style.height = Math.round(240 * s) + "px";
    }
    win.addEventListener("resize", size);
    size();

    var rate = 0, drawn = 0, drawRate = 0, stepCount = 0, t0 = 0;
    function hud() {
      var S = game.sim, o = game.objective();
      el("score").textContent = commas(S.score);
      el("ball").textContent = S.ball;
      el("locks").textContent = S.locks + (S.lock_lit ? " (lit)" : "");
      el("mult").textContent = S.mult;
      el("obj").textContent = o.hud;
      el("msg").textContent = paused ? "PAUSED" : (game.message ? game.message.hud : "");
      el("log").textContent = game.log.join("\n");
      panel();                                    // camera, physics, draw rate: the panel under the picture
      el("dbg").textContent = !debug ? "" :
        "ball " + game.speed.toFixed(1) + " px a game frame   " + rate.toFixed(0) + " steps/s\n" +
        "x " + (S.x >> 8) + " line " + lineOf(S.y) + " level " + S.level + "   view " + game.cam +
        (game.freeLook ? " FREE" : "") + (game.showMap ? " MAP" : "");
    }

    function present() {
      game.rollBall();
      game.render();
      game.toRGBA(out32);
      ctx.putImageData(img, 0, 0);
      drawn += 1;
    }

    /* THE LOOP. The model takes its 140 steps a second off the clock, the same
     * in both draw modes. A "game frame" is two refreshes: the camera moves once
     * in it. The picture is drawn on every refresh, or on every other one - an
     * APPROXIMATION of the machine's choice between the ball at 70 a second and
     * everything at 35, on a monitor that is usually 60 Hz. */
    var last = 0, owed = 0, fowed = 0;
    function loop(now) {
      if (!last) { last = now; t0 = now; }
      var dt = now - last, n, ticks;
      last = now;
      if (dt > 100) dt = 100;                      // a hidden tab: do not try to catch up
      // GAME FRAMES ARE COUNTED IN TIME, not in the monitor's refreshes: the
      // camera, attract's pan and its lamps, and help's clock all move once a
      // game frame, and "every other refresh" ran them at double speed on a
      // 120 Hz or 144 Hz monitor (the owner, 2026-12-22: attract at twice the pace)
      fowed += dt * RATE / STEPS / 1000;
      ticks = Math.floor(fowed);
      fowed -= ticks;
      if (ticks > 4) ticks = 4;
      if (!paused) {
        owed += dt * RATE / 1000;
        n = Math.floor(owed);
        owed -= n;
        if (n > 16) n = 16;
        if (n > 0) {
          if (latch & ~keys) {                    // a tap shorter than a refresh still counts: one step
            game.steps(1, keys | latch);
            n -= 1;
            stepCount += 1;
          }
          latch = 0;
        }
        game.steps(n, keys);
        stepCount += n;
      }
      for (n = 0; n < ticks; n++) {
        if (!paused) game.frameTick();
        if (game.freeLook && lookDir) game.cam = Math.max(0, Math.min(WORLD_H - VIEW_H, game.cam + lookDir * 6));
      }
      if (everyRefresh || ticks > 0) present();
      if (now - t0 >= 1000) {
        rate = stepCount * 1000 / (now - t0);
        drawRate = drawn * 1000 / (now - t0);
        stepCount = 0; drawn = 0; t0 = now;
      }
      if (ticks > 0) hud();
      win.requestAnimationFrame(loop);
    }
    present();
    hud();
    win.requestAnimationFrame(loop);
    return game;
  }

  root.FFUI = {Game: Game, attach: attach, CAM: CAM, CAM_MODES: CAM_MODES, FPS: FPS, STEPS: STEPS, VIEW_W: VIEW_W, VIEW_H: VIEW_H,
               PL_SNAP: PL_SNAP, SKILL: {x: SKILL_X, y: SKILL_Y, cell: SKILL_CELL, ball: SKILL_BALL, hole: SKILL_HOLE, past: SKILL_PAST}};
  if (typeof document !== "undefined" && document.getElementById("data")) {
    try {
      root.game = attach(document, window);
    } catch (err) {
      var m = document.getElementById("msg");
      if (m) m.textContent = "The page failed to start: " + err;
      throw err;
    }
  }
})(typeof module !== "undefined" && module.exports ? module.exports : this);
