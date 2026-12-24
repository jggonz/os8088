/* WHAT EVERY TABLE'S DISPLAY SAYS ROUND A GAME'S SCORES (FLIPPER-SPEC 95): the bonus counted out as a ball ends, the letters a
 * player gives for a score that is one of the three best, and the page of the three between games. It is the game's own
 * apps/flipper/ffhigh.inc, routine for routine: the same words, places, letters and levels, and the same rule for a key.
 *
 * A game has one, `board`. Its display asks draw() first and says nothing itself when that answers true (README.md, "The
 * board"). The page (shell.js) says when a game is over and keeps the scores; FONT is tools/ffdmd.py's, put here by mkpage.py. */
(function (root) {
  "use strict";
  const FONT = /*FONT*/null, W = 64, COLS = 16, BIG = 10;
  const {commas, middle, FRAME} = root.FlipKit, RING = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 <", IMAGE = 35;
  const TICKS = 16, PACE = 12, LAST = 26;          // the count: ticks at most, a second, and the one its page goes at
  const WAIT = 1.5, PATIENCE = 30 * IMAGE | 15, FIRST = 12, AGAIN = 4;       // seconds GAME OVER stands; images: until nobody is there, a held key's first step on and the next

  // ---- the display's lines: a character is six dots of the big letters, four of the small; each in the middle -------------------
  const big = (d, s) => { const x0 = s.length === BIG ? 4 : middle(s.length, 6); [...s].forEach((c, i) => (FONT.big[c] || FONT.big[" "]).forEach((r, y) => { for (let x = 0; x < 5; x++) if (r >> 4 - x & 1) d[(FRAME.score + y) * W + x0 + i * 6 + x] = 3; })); };
  const small = (d, s, y, v) => { const x0 = middle(s.length, 4); [...s].forEach((c, i) => (FONT.small[c] || FONT.small[" "]).forEach((r, j) => { for (let x = 0; x < 3; x++) if (r >> 2 - x & 1) d[(y + j) * W + x0 + i * 4 + x] = v; })); };
  const page = (d, a, b) => { d.fill(0); d.fill(1, FRAME.rule * W + 2, FRAME.rule * W + 62); small(d, a, FRAME.a, 3); small(d, b, FRAME.b, 2); };
  const right = (s, n, w) => { const f = commas(n).slice(-w); return s.padEnd(w).slice(0, w - f.length) + f; };       // words, and a number that ends at column `w`
  const row = (i, r) => r ? right(i + " " + (r.name || "---"), r.n, COLS) : "";
  const score = (d, n) => big(d, commas(n).slice(-BIG));       // (ten are a dot and a half off, in the game too)

  class Board {
    constructor() { this.list = []; this.clear(); }          // `list`: the three, best first, {n, name}
    clear() { this.on = ""; this.judged = false; this.mine = null; this.next = null; this.held = null; }      // a new game
    get has() { return this.list.length > 0; }

    /* THE BONUS COUNTED OUT, for a table with no page of its own for it. A table says count() at a ball's end - its number, the
     * score with the bonus in it, the bonus, the multiplier, the model's clock and its steps a second - and then counts() once
     * an image, `held` while the ball is lost and the next not served. It answers true when a tick is to be heard. */
    count(ball, score, bonus, mult, t, rate) {
      if (!bonus) return;
      const h = Math.max(1, Math.floor((Math.floor(bonus / mult / 100) + TICKS - 1) / TICKS));                 // the hundreds in a tick
      this.on = "count"; this.c = {ball, score, bonus, mult, t, rate, left: bonus, k: 0, add: h * 100 * mult};
    }
    counts(t, held) {
      if (this.on !== "count") return false;
      const c = this.c, k = Math.floor(Math.max(0, t - c.t - (c.rate >> 2)) * PACE / c.rate);
      if (!held || k >= LAST) { this.stop(); return false; }
      if (k === c.k) return false;
      c.k = k;
      if (!c.left) return false;                   // all of it: the total stands
      c.left = Math.max(0, c.bonus - k * c.add);
      return true;
    }
    stop() { if (this.on === "count") this.on = ""; }
    get left() { return this.on === "count" ? this.c.left : 0; }       // of a score, what the display does not show yet

    /* THE LETTERS. ask(): this game's score is one of the three, at `place` (0 to 2), and `name` stands ready; `told` hears each
     * change, and each `end`. They are up when the bonus is counted and GAME OVER has been said: tick(), `busy` while a clip shows */
    ask(place, n, name, told) { this.next = {place, n, told, name: [...name.padEnd(3).slice(0, 3)], pos: 0}; }
    get asking() { return this.on === "wait" || this.on === "name"; }
    tick(dt, busy) {
      if (this.next && !this.on) { this.e = this.next; this.next = null; this.on = "wait"; this.e.at = 0; }
      const e = this.e;
      if (this.on === "wait") { e.at += dt; if (!busy && e.at >= WAIT) { this.on = "name"; e.owed = 0; this.held = null; this.fresh(); } return; }
      if (this.on !== "name") return;
      for (e.owed += dt * IMAGE; e.owed >= 1 && this.on === "name"; e.owed--) {
        if (--e.time <= 0) this.end();
        else if (this.held && --this.held.wait <= 0) { this.held.wait = AGAIN; this.step(this.held.way); }
      }
    }
    fresh() { this.e.time = PATIENCE; }            // (its bit 3 is the blink: lit as a key goes down)
    told() { const e = this.e; e.told(e.name.join("").replace("<", " ")); }
    step(way) { const e = this.e, n = RING.length; e.name[e.pos] = RING[(RING.indexOf(e.name[e.pos]) + way + n) % n]; this.told(); }
    /* a key that steps went down: `who` holds it, until release(who) */
    turn(way, who) { if (this.on !== "name") return; this.fresh(); this.held = {who, way, wait: FIRST}; this.step(way); }
    release(who) { if (this.held && (who === undefined || this.held.who === who)) this.held = null; }
    take() {
      const e = this.e;
      if (this.on !== "name") return;
      this.fresh(); this.held = null;
      if (e.name[e.pos] === "<") return this.back();
      if (e.pos === 2) return this.end();
      if (e.name[++e.pos] === " ") e.name[e.pos] = "A";
      this.told();
    }
    back() {
      const e = this.e;
      if (this.on !== "name") return;
      this.fresh(); this.held = null;
      if (e.pos) e.name[e.pos--] = " "; else e.name[0] = "A";
      this.told();
    }
    type(c) {                                      // a name typed from its first letter is a new one
      const e = this.e;
      if (this.on !== "name") return;
      this.fresh(); this.held = null;
      if (!e.pos) e.name[1] = e.name[2] = " ";
      e.name[e.pos] = c; if (e.pos < 2) e.pos++;
      this.told();
    }
    end() { if (!this.asking) return; this.told(); this.on = ""; this.held = null; this.e.told(null); }       // the name is given, or what there is of it

    // ---- what is drawn, into 64 x 24 levels ------------------------------------------------------------------------------
    draw(d) {
      if (this.on === "count") {
        const c = this.c;
        page(d, "BALL " + c.ball + " OVER", c.left ? right("BONUS", Math.floor(c.left / c.mult), 13) + " X" + c.mult : right("BONUS", c.bonus, COLS));
        score(d, c.score - c.left);
      } else if (this.on === "name") {
        const e = this.e;
        page(d, "ENTER INITIALS", right(["1ST", "2ND", "3RD"][e.place], e.n, COLS));
        big(d, e.name.map((q, i) => i === e.pos && !(e.time & 8) ? " " : i >= e.pos && q === " " ? "-" : q).join(" "));
      } else return false;
      return true;
    }
    three(d) { const l = this.list; page(d, row(2, l[1]), row(3, l[2])); small(d, row(1, l[0]), FRAME.top, 3); return true; }
    score(d, n) { score(d, n); }                   // the big line of any page of a table that shows its score there
  }

  /* THE OPTIONS that are the model's (95.5): `o` = {balls: 3 or 5, tilt: "strict", "normal" or "loose"}, for a model just made.
   * As the game does it: the constant halved, as it is, or half as much again. With neither the model is not touched. */
  function rules(S, o) {
    if (!o) return;
    if (o.balls !== 3) S.balls = o.balls;
    const m = S.K.TILT_MAX, half = m >> 1;
    if (o.tilt !== "normal") S.K = {...S.K, TILT_MAX: o.tilt === "strict" ? half : m + half};
  }
  root.FlipBoard = Board; root.FlipKit.rules = rules;
})(typeof window !== "undefined" ? window : globalThis);
