/* 640K for the page. The game is kpage.js and kprops.js, 640K's own page's (../../../k640/page), byte for byte; this is
 * the glue: what the page asks of any table (README.md), 640K's words, its choice of balls and its panel for testing. */
(function (root) {
  "use strict";
  const M = root.K640, P = root.K640Page, G = P.Game.prototype, commas = P.commas;
  const KIT = root.FlipKit, IMAGE = 35, BOTTOM = KIT.H - KIT.VIEW, V = ["mono", "cga", "ega", "vga"];
  Object.defineProperty(G, "best", {get() { return this.high; }, set(n) { this.high = n; }});
  Object.assign(G, {
    tap(bit) { this.latch |= bit; }, top() { return Math.round(this.cam); }, ended() { return this.S.state === M.ST_OVER; }, score() { return this.S.score; }, busy() { return this.clipOn(); },
    sway() { const s = this.shake; return s ? Math.round(Math.sin(this.now * 55) * s) + (this.shakeWay || 0) * Math.round(s / 2) : 0; },
    tune() {                                       // the song the game is in now, for a sound that has only now been turned on
      const S = this.S, out = [["fit", S.cards[1]], ["song", S.state === M.ST_OVER || this.show || this.coming ? "kattract" : "turnkey"]];
      if (this.show) return out;
      if (S.mode) out.push(["cut", ["", "kdebug", "kmemtest", "kbench", "krecalc", "ksaver", "kboot"][S.mode], 2]);
      return out;
    }
  });

  // ---- between games: A PC LEFT ALONE (../../../k640/ATTRACT.md, FLIPPER-SPEC 64.7) ----------------------------------------
  /* As the game has it, the show is the model's own state dressed up: at the keyboard, with a leg's cards in, and no step taken.
   * So the look, what is awake, the slots' light, the bar that blinks and the H and the A are what a game shows then. The lamps'
   * beat, the pages, the legs and the images a game waits are kshow.py's and ffk640t.inc's (data.py). It goes image by image, 35
   * a second, as the engine's; only the view's place between two images is the page's. */
  const was = Object.fromEntries(["run", "reset", "lamp", "look", "pageNow", "ball", "stamp", "render", "dark", "drawDots"].map(k => [k, G[k]]));
  Object.assign(G, {
    hush(f) { const s = this.sound; this.sound = () => {}; try { f(); } finally { this.sound = s; } },
    enter() {
      const over = this.S.state === M.ST_OVER, score = this.S.score, cam = Math.round(this.cam), A = this.D.show;
      this.beat = this.beat || KIT.lampShow(A.chunk);
      this.hush(() => this.reset(this.rate, true));
      this.S.score = score; this.S.state = M.ST_WAIT; this.cam = cam; this.at.SERVE = this.now;          // (the last game's score stands)
      this.showFor = A.legs * (BOTTOM / A.speed + A.hold) / IMAGE;                                        // every leg, once
      this.show = {at: 0, owed: 0, cam, from: cam, dir: cam > 0 ? -1 : 1, hold: cam > 0 ? 0 : A.hold, end: true, leg: 0, page: 0, turn: A.page, lit: {}};
      if (!over) this.sound("song", "kattract");   // (a game that is over plays it already)
      this.leg(0);
    },
    leg(n) {                                       // MONO, the first of each card, the second, the third, and SCREEN SAVER
      const S = this.S, v = Math.min(n, 3);
      this.show.leg = n; S.cards.fill(v); S.gate = v; S.mode = n === 4 ? 5 : 0;
      this.sound("fit", v);
    },
    image() {
      const w = this.show, A = this.D.show;
      w.at++; w.from = w.cam;
      if (w.hold) w.hold--;
      else {
        w.cam += w.dir * A.speed;
        if (w.cam <= 0 || w.cam >= BOTTOM) { w.cam = w.cam <= 0 ? 0 : BOTTOM; w.dir = -w.dir; w.hold = A.hold; }
      }
      for (const g of this.beat) if (w.at >= g.pay) {
        const m = g.steps[Math.floor((w.at + g.phase) / g.period) % g.steps.length];
        g.lamps.forEach((x, j) => {
          const [name, k] = A.lamps[x], on = m >> j & 1;
          if (name === "chips") this.S.drops = (on ? this.S.drops | 1 << k : this.S.drops & ~(1 << k)) >>> 0; else (w.lit[name] || (w.lit[name] = {}))[k] = on;
        });
      }
      if (!--w.turn) { w.turn = A.page; w.page = (w.page + 1) % (A.pages.length + this.board.has); }       // (behind the last, the three best scores)
      this.S.t += this.S.K.STEPS;
      const end = w.cam === 0 || w.cam === BOTTOM;       // a leg's look comes as the view comes to rest, never while it moves
      if (end && !w.end) this.leg((w.leg + 1) % A.legs);
      w.end = end;
    },
    idle(dt) { this.now += dt; for (const n in this.build.runs) this.phase[n] = (this.phase[n] || 0) + dt * 1000 / this.ms(n); },
    /* A game asked for from the show: all is as a new game has it as the view LEAVES, and the game begins when the view is at the
     * keyboard and the show has had its images to be out of the way. */
    start(robot) {
      const from = this.show && this.cam;
      if (!this.show) { this.reset(this.rate, robot); return; }
      this.hush(() => this.reset(this.rate, robot));
      this.cam = from; this.coming = {t: 0}; this.sound("fit", 0);
    },
    reset(rate, robot) { this.show = this.coming = this.help = null; was.reset.call(this, rate, robot); KIT.rules(this.S, this.rules); },
    drawDots() { if (this.show && this.show.page === this.D.show.pages.length ? !this.board.three(this.dots) : !this.board.draw(this.dots)) was.drawDots.call(this); },
    run(dt, keys) {
      if (this.help) return;                       // all stands
      if (this.show) {
        const w = this.show;
        this.idle(dt);
        for (w.owed += dt * IMAGE; w.owed >= 1; w.owed--) this.image();
        this.cam = w.from + (w.cam - w.from) * w.owed;
      } else if (this.coming) {
        const c = this.coming, at = this.cam;
        let n = Math.floor((this.camOwed += dt * 60) + 0.001);
        this.idle(dt); c.t += dt; this.latch = 0; this.camOwed -= n;
        if (!n) return;
        while (n--) this.camera();
        if (this.cam === at && c.t * IMAGE >= this.D.show.wait && this.since("refill") > 0.6) {     // (the chips stand up again one after another)
          this.coming = null; this.sound("song", "turnkey"); }
      } else was.run.call(this, dt, keys);
    },
    pageNow() {                                    // the best score's page is the name again while there is none
      const p = this.show ? this.D.show.pages[this.show.page] : was.pageNow.call(this);
      return p === "high" && !this.high ? "atitle" : p;
    },
    lamp(name, k) {
      if (this.sheet) return this.sheet.lamps[name][k];
      if (this.show && name === "launch") return Math.max(0, 1 - Math.abs(k + 0.5 - (this.S.t * 16 & 4095) / 256) / 1.5);       // a signal runs up the start-up line every 1.8 s
      if (this.show && name === "chips") return this.S.drops >> k & 1;                              // (in its socket or out of it: no refresh goes through them)
      const q = this.show && this.show.lit[name];
      return q && q[k] !== undefined ? q[k] : was.lamp.call(this, name, k);
    },
    dark(sc, look, v) {                            // the show's SCREEN SAVER: a lamp is lit or it is not, for no ball touches one
      was.dark.call(this, sc, look, v);
      if (!this.show || look !== "saver") return;
      for (const [n, r] of Object.entries(this.build.lamps)) {
        const dim = Float32Array.from(sc.runs[n].frames.reduce((a, f) => f.map((q, i) => Math.min(q, a[i])))), on = r[V[v]].on;
        this.remap(dim, v);
        for (let k = 0; k < r.n; k++) { const q = Math.min(1, this.lamp(n, k)); for (let i = k * 3; i < k * 3 + 3; i++) this.pal[r.start * 3 + i] = dim[i] + (on[i] - dim[i]) * q; }
      }
    },

    // ---- the help pages (khelp.py; FLIPPER-SPEC 98.2): each in a look of its own, whatever the game is in --------------------
    openHelp(keys) {
      this.pages_ = this.pages_ || KIT.helpPages(this.D.help, 20); this.tube = this.tube || new Uint8Array(KIT.W * KIT.VIEW); this.tubeLut = this.tubeLut || new Uint32Array(256);
      KIT.helpKeys(this.pages_, keys, 2);
      this.help = {page: this.helpAt || 0};
    },
    closeHelp() { this.helpAt = this.help.page; this.help = null; },
    turnHelp(by) { const n = this.pages_.pages.length; this.help.page = (this.help.page + by + n) % n; },
    paintTube(out) { if (!this.help) return false; for (let i = 0; i < this.tube.length; i++) out[i] = this.tubeLut[this.tube[i]]; return true; },
    look() { return this.sheet ? this.sheet.look : was.look.call(this); },
    ball(r, x, y) { if (!this.help || r !== this.rolls[0]) was.ball.call(this, r, x, y); },        // the pictures are of the table with no ball
    stamp(px, ...a) { if (!this.help || px !== this.skin.spark) was.stamp.call(this, px, ...a); },
    render() { was.render.call(this); if (this.help) this.drawHelp(); },
    drawHelp() {                                   // the colours alone are the page's: what is lit, awake and how far on is the game's
      const S = this.S, B = this.build, n = this.help.page, [look, ...ink] = this.pages_.looks[n], v = Math.min(look, 3), name = V[look] || "turbo", keep = [this.lut, this.ov, S.cards[0], S.clip], lamps = {};
      KIT.helpDraw(this.pages_, n, this.tube, this.buf, ink);
      for (const l in B.lamps) lamps[l] = Array.from({length: B.lamps[l].n}, (q, k) => this.lamp(l, k));
      this.sheet = {look: name, lamps}; this.lut = this.tubeLut; this.ov = []; S.cards[0] = v; S.clip = 0;
      this.colours();
      for (const [i, r] of Object.entries(B.runs)) if (r.wakes && r.wakes.card === "VIDEO") {     // (these sleep by the card the look was just changed with)
        const a = r.after[name].frames, f = keep[2] >= r.wakes.level ? a[Math.floor(this.phase[i] || 0) % a.length] : r.before[V[v]];
        for (let k = 0; k < r.n; k++) this.tubeLut[r.start + k] = 0xFF000000 | f[k * 3 + 2] << 16 | f[k * 3 + 1] << 8 | f[k * 3];
      }
      [this.lut, this.ov, S.cards[0], S.clip] = keep; this.sheet = null;
    }
  });
  const DO = {run1: "DEBUG: catch the bug.", run2: "MEMTEST: knock out the memory chips.", run3: "BENCHMARK: hit the ball in the processor, hard.", run4: "RECALC: send the ball through any three different slots.", run5: "SCREEN SAVER: touch anything.",
    bootrun: "os8088 is up. Everything scores ten times, and a lost ball comes back.", sysdisk: "The system disk is in. Shoot the drive.", drivelit: "The drive is lit. Shoot it to run a program.", findparts: "Earn parts: the bug, the chips, the processor, a disk."};
  function goal(g) {
    const S = g.S, st = S.state, n = M.CARD_NAMES[S.lit];
    if (g.show) return "Press a key to play.";
    if (st === M.ST_OVER) return "Game over. Press a key to play again.";
    if (S.tilted || g.tiltBall) return "Tilted. The flippers are dead until the next ball.";
    if (st === M.ST_WAIT) return "Press any key to send the ball up the wire.";
    if (st === M.ST_BUS) return n ? "On the bus. Flip to drop into a slot; " + n + " is lit." : "On the bus. Flip to drop into a slot.";
    const o = g.objective();
    return o === "next" ? "Shoot the " + n + " slot from the upper flipper." : DO[o];
  }

  root.Flip.table("640k", {
    load: async D => { const g = await P.Game.load(D); g.enter(); return g; },
    accent: ["#c8321e", "#7d1b0f"],
    act: {name: "Turbo", bit: 4, keys: ["Space", "ArrowUp"], game: ["Space", "ArrowDown"], does: "Turbo", short: "TURBO"},
    any: g => g.S.state === M.ST_WAIT ? 4 : 0,     // the table says ANY KEY, and means it
    flippers: ["left and upper flippers", "right and middle flippers"],
    about: "<p>A pinball table inside a PC. It starts in green, with one beeping voice. Every card you fit changes it: more colors, more of the band, more that moves.</p>",
    play: ["Press any key to send the ball up the wire to the bus. Flip to drop it into a card slot.",
      "Cards cost parts: 1 for a slot's first card, 2 for its second, 3 for its third. Earn parts from the bug, every eighth memory chip, a hard hit on the ball in the processor, or a disk.",
      "Fit a DISK card and the drive opens. Its tray also catches what falls off the memory. A disk runs a program for 25 seconds, and the display names the one thing to hit.",
      "Fit a TURBO card and Space makes everything faster and worth double, until it overheats.",
      "Run all five programs and fill the VIDEO slot, then shoot the drive once more to boot."],
    stats: g => { const S = g.S; return [["Score", commas(S.score)], ["Ball", Math.min(S.balls, S.ball) + " of " + S.balls], ["Parts", String(S.parts)]]; },
    goal,

    extras(section, g, store) {
      const list = g.D.balls.list, BALLS = [{id: "duo", label: "Bit and phosphor", note: "The bit. In Turbo it lights up as phosphor and reddens as the machine heats. It is phosphor through SCREEN SAVER too."}, ...list];
      const box = section("Choose another ball"), row = document.createElement("div"), say = document.createElement("p");
      row.className = "row balls"; row.setAttribute("role", "group"); row.setAttribute("aria-label", "Ball"); box.append(row, say);
      const choose = id => { const b = BALLS.find(q => q.id === id) || BALLS[0]; g.pick = b.id; store.set("ball", b.id); say.textContent = b.note; for (const e of row.children) e.setAttribute("aria-pressed", e.dataset.b === b.id); };
      for (const b of BALLS) {
        const e = document.createElement("button"), c = document.createElement("canvas"), src = b.id === "duo" ? list[0] : b, x = c.getContext("2d"), im = x.createImageData(16, 13), p = src.glow.vga.idle.frames[0], f = new P.Rolling(src.start).frame(0);
        e.type = "button"; e.dataset.b = b.id; c.width = 16; c.height = 13; c.setAttribute("aria-hidden", "true"); e.append(c, b.label); e.onclick = () => choose(b.id);
        for (let i = 0; i < 208; i++) { const v = src.frames[f * 208 + i]; if (v === 255) continue; for (let q = 0; q < 3; q++) im.data[i * 4 + q] = p[v * 3 + q]; im.data[i * 4 + 3] = 255; }
        x.putImageData(im, 0, 0); row.append(e);
      }
      choose(store.get("ball", "duo"));
    },
    test(box, g, add) {
      const picks = M.CARD_NAMES.map((n, i) => {
        const l = document.createElement("label"), s = document.createElement("select");
        for (let k = 0; k < 4; k++) s.add(new Option(k, k));
        s.onchange = () => { box.touched(); g.setCard(i, +s.value); s.blur(); };
        l.append(n, s);
        return [l, s];
      });
      add("Cards", picks.map(p => p[0]));
      add("", [["Give 3 parts", () => g.parts(3)], ["Ball into the drive", () => g.disk()], ["Light BOOT", () => g.lightBoot()]]);
      add("Start a program", M.PROGRAM_NAMES.slice(1, 6).map((n, i) => [n, () => g.program(i + 1)]));
      const heat = Object.assign(document.createElement("input"), {type: "range", min: 0, max: 100, value: 0}), hl = document.createElement("label");
      heat.oninput = () => { box.touched(); g.setHeat(heat.value / 100); }; hl.append("Turbo heat", heat); add("", [hl]);
      add("Steps a second (starts a new game)", [140, 120, 100].map(n => [String(n), () => { g.rate = n; g.reset(n, g.robot); }]));
      const last = document.createElement("p"); add("The last ball", [last]);
      return () => {                               // what the panel shows, kept as the game has it
        picks.forEach(([, s], i) => { if (document.activeElement !== s && +s.value !== g.S.cards[i]) s.value = g.S.cards[i]; });
        if (document.activeElement !== heat) heat.value = Math.round(100 * g.S.heat / g.S.K.HEAT_MAX);
        const b = g.last;
        last.textContent = b ? `Ball ${b.n}: ${b.time.toFixed(0)} s in play, ${commas(b.score)} points with a bonus of ${commas(b.bonus)} (${b.kb}K). Flips ${b.flips}, slots ${b.slots}, cards ${b.cards}, chips ${b.chips}, bugs ${b.bugs}, best on the processor ${b.best < 0 ? "none" : ["NOP", "ADD", "MUL", "JMP", "HLT"][b.best]}. Longest time with nothing touched: ${b.quiet.toFixed(1)} s.` : "No ball has ended yet.";
      };
    }
  });
})(window);
