/* 640K for the page. The game is kpage.js and kprops.js, 640K's own page's (../../../k640/page), byte for byte; this is
 * the glue: what the page asks of any table (README.md), 640K's words, its choice of balls and its panel for testing. */
(function (root) {
  "use strict";
  const M = root.K640, P = root.K640Page, G = P.Game.prototype, commas = P.commas;
  Object.defineProperty(G, "best", {get() { return this.high; }, set(n) { this.high = Math.max(640000, n); }});      // 640K is enough
  Object.assign(G, {
    floor: 640000,                                 // the best score before there is one
    start(robot) { this.reset(this.rate, robot); }, tap(bit) { this.latch |= bit; }, top() { return Math.round(this.cam); }, ended() { return this.S.state === M.ST_OVER; }, score() { return this.S.score; },
    sway() { const s = this.shake; return s ? Math.round(Math.sin(this.now * 55) * s) + (this.shakeWay || 0) * Math.round(s / 2) : 0; },
    tune() {                                       // the song the game is in now, for a sound that has only now been turned on
      const S = this.S, out = [["fit", S.cards[1]], ["song", S.state === M.ST_OVER ? "kattract" : "turnkey"]];
      if (S.mode) out.push(["cut", ["", "kdebug", "kmemtest", "kbench", "krecalc", "ksaver", "kboot"][S.mode], 2]);
      return out;
    }
  });
  const DO = {run1: "DEBUG: catch the bug.", run2: "MEMTEST: knock out the memory chips.", run3: "BENCHMARK: hit the ball in the processor, hard.", run4: "RECALC: send the ball through any three different slots.", run5: "SCREEN SAVER: touch anything.",
    bootrun: "os8088 is up. Everything scores ten times, and a lost ball comes back.", sysdisk: "The system disk is in. Shoot the drive.", drivelit: "The drive is lit. Shoot it to run a program.", findparts: "Earn parts: the bug, the chips, the processor, a disk."};
  function goal(g) {
    const S = g.S, st = S.state, n = M.CARD_NAMES[S.lit];
    if (st === M.ST_OVER) return "Game over. Press a key to play again.";
    if (S.tilted || g.tiltBall) return "Tilted. The flippers are dead until the next ball.";
    if (st === M.ST_WAIT) return "Press any key to send the ball up the wire.";
    if (st === M.ST_BUS) return n ? "On the bus. Flip to drop into a slot; " + n + " is lit." : "On the bus. Flip to drop into a slot.";
    const o = g.objective();
    return o === "next" ? "Shoot the " + n + " slot from the upper flipper." : DO[o];
  }

  root.Flip.table("640k", {
    load: D => P.Game.load(D),
    accent: ["#c8321e", "#7d1b0f"],
    act: {name: "Turbo", bit: 4, keys: ["Space", "ArrowUp"], game: ["Space", "ArrowDown"], does: "Turbo"},
    any: g => g.S.state === M.ST_WAIT ? 4 : 0,     // the table says ANY KEY, and means it
    flippers: ["left and upper flippers", "right and middle flippers"],
    about: "<p>A pinball table inside a PC. It starts in green, with one beeping voice. Every card you fit changes it: more colors, more of the band, more that moves.</p>",
    play: ["Press any key to send the ball up the wire to the bus. Flip to drop it into a card slot.",
      "Cards cost parts: 1 for a slot's first card, 2 for its second, 3 for its third. Earn parts from the bug, every eighth memory chip, a hard hit on the ball in the processor, or a disk.",
      "Fit a DISK card and the drive opens. Its tray also catches what falls off the memory. A disk runs a program for 25 seconds, and the display names the one thing to hit.",
      "Fit a TURBO card and Space makes everything faster and worth double, until it overheats.",
      "Run all five programs and fill the VIDEO slot, then shoot the drive once more to boot."],
    stats: g => { const S = g.S; return [["Score", commas(S.score)], ["Ball", Math.min(3, S.ball) + " of 3"], ["Parts", String(S.parts)]]; },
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
