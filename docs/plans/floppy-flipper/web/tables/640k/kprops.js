/* The props of ../out/k640-props.json over kpage.js: which picture of which prop shows now, by the records' own `play`
 * times. A box's picture has the plate's pixels taken out of it (mkpage.py), so that one prop never wipes another. */
(function (root) {
  "use strict";
  const G = root.K640Page.Game.prototype, M = root.K640, line = root.K640Page.line;
  const WAYS = "e se ne se se e se s s sw w w hole".split(" ");
  const old = {props: G.props, bug: G.bug, ballSeen: G.ballSeen};

  /* the pose of a `play` list at `t` seconds; null when it has run out */
  function at(list, t, loop) {
    if (!list) return null;
    let all = 0;
    for (const [, s] of list) all += s === null ? 1e9 : s;
    if (loop) t %= all;
    for (const [n, s] of list) { if (s === null || t < s) return n; t -= s; }
    return null;
  }
  G.P = function (id) { if (!this.pmap) { this.pmap = {}; for (const p of this.D.props) { this.pmap[p.id] = p; } } return this.pmap[id]; };
  G.plays = function (p, key) {                    // the list for a key, or the VIDEO card's level's
    if (key) return p.play[key];
    for (let v = this.S.cards[0]; v >= 0; v--) if (p.play[v]) return p.play[v];
    return null;
  };
  G.put = function (p, name, X, Y) {               // a box where it is; a loose thing round (X, Y); a mirrored one turned
    let q = p && p.pics[name], flip = false;
    if (!q && p && p.mirror[name]) { q = p.pics[p.mirror[name].replace(/:.*/, "")]; flip = true; }
    if (!q) return false;
    const loose = X !== undefined, x0 = loose ? Math.round(X) + (flip ? -q.x - q.w : q.x) : q.x, y0 = loose ? Math.round(Y) + q.y : q.y;
    for (let y = 0; y < q.h; y++) {
      if (y0 + y < 0 || y0 + y >= 600) continue;
      for (let x = 0; x < q.w; x++) { const c = p.data[q.o + y * q.w + (flip ? q.w - 1 - x : x)], a = x0 + x; if (c !== 255 && a >= 0 && a < 320) this.buf[(y0 + y) * 320 + a] = c; }
    }
    return true;
  };
  G.ballSeen = function () { const n = this.D.props.length && this.diskPose(); return old.ballSeen.call(this) && !(this.S.state === M.ST_DRIVE && n && n !== "none"); };
  G.diskPose = function () {
    const p = this.P("disk"), S = this.S;
    if (!p || S.state !== M.ST_DRIVE) return null;
    const left = S.timer / this.rate, end = p.play["last 0.18 s"];
    return left < 0.18 && end ? at(end, 0.18 - left) || "none" : at(this.plays(p), this.clipAge()) || "seat";
  };

  G.props = function () {
    const S = this.S, T = S.T, on = (id, key, t) => { const p = this.P(id); if (p) { const n = at(this.plays(p, key), t); if (n) this.put(p, n); } };
    let p;
    // the drive: its door, the disk over the ball, the head on its arm
    if (S.gate === 0) this.put(this.P("door"), "shut"); else on("door", null, this.since("CARD3"));
    const d = this.diskPose();
    if (d === "in1") this.ball(this.rolls[0], S.x >> 8, line(S.y));       // the disk is coming over it; from `in2` to `in2` it covers the ball, and no ball is drawn
    if (d) { this.put(this.P("disk"), d); if (d === "seat" && (p = this.P("head"))) this.put(p, at(this.plays(p), this.clipAge(), true) || "t0"); }
    for (let i = 0; i < 3; i++) on("cap" + i, null, this.since("CAP" + i));
    on("sling", null, this.since("SLING"));
    on("speaker", null, this.since("SPEAKER"));
    if (S.kickback) on("switch", "SWITCHLIT", Math.min(this.since("SWITCHLIT"), this.since("SWITCH") < 60 ? this.since("SERVE") : 99)); else on("switch", null, this.since("SWITCH"));
    if (S.turbo) this.put(this.P("turbo"), "in");
    // the keyboard: the bar goes down under any key; nobody there, and H, A, H, A
    on("anykey", "LAUNCH", this.since("LAUNCH"));
    if (S.state === M.ST_WAIT && this.since("SERVE") > 6) { const t = (this.since("SERVE") - 6) % 7, k = Math.floor(t / 0.25); if (k < 4 && t - k * 0.25 < 0.11) this.put(this.P(k & 1 ? "key_a" : "key_h"), "down"); }
    // what is being built: a card down its slot to its lamp, a part to its place on the tape, a chip out of its socket and back
    if ((p = this.P("card"))) for (let i = 0; i < 5; i++) {
      const t = this.since("CARD" + i), lamp = 89 - 11 * (S.cards[i] - 1), q = at(S.cards[0] ? [[58, 0.06], [72, 0.06], [lamp + 2, 0.06], [lamp, 0.14]] : [[72, 0.09], [lamp, 0.11]], t);
      if (q !== null) this.put(p, M.CARD_NAMES[i].toLowerCase(), T.slots[i] >> 8, q);
    }
    if ((p = this.P("part")) && S.cards[0] && S.parts) { const q = at([[128, 0.06], [136, 0.06], [141, 0.06]], this.since("PART")); if (q) this.put(p, q === 141 ? "spark" : "part", p.places[Math.min(8, S.parts - 1)][0], q); }
    if ((p = this.P("chip_out"))) {
      if (this.dropsWas !== undefined && this.dropsWas !== 0xFFFFFF && S.drops === 0xFFFFFF) this.at.refill = this.now;
      this.dropsWas = S.drops;
      for (let i = 0; i < 24; i++) {
        const back = this.since("refill") - 0.02 * i, n = back >= 0 && back < 0.09 ? "up" : at(this.plays(p), this.since("CHIP" + i));
        if (n) this.put(p, n === "tilt" && this.chipFrom && this.chipFrom[i] > 0 ? "tilt_l" : n, p.places[i][0], p.places[i][1]);
      }
    }
    if (!this.P("bug")) old.bug.call(this);
    else this.bug2();
    ["left", "right", "upper", "middle"].forEach((n, i) => { if (!this.put(this.P("flip_" + n), "p" + Math.round(S.fp[i] / S.FL[i].swing * 5))) this.flipper(i); });
  };
  G.bug2 = function () {
    const S = this.S, p = this.P("bug"), P = S.T.bug.pos, hit = at(p.play.BUG, this.since("BUG"));
    if (hit) { this.put(p, hit, this.splat[0] / 256, line(this.splat[1])); return; }
    if (!S.bug_on) return;
    const i = S.bug_i, T = S.mode === 1 ? S.K.BUG_T >> 1 : S.K.BUG_T, q = 1 - S.bug_t / T, a = P[i], b = P[Math.min(12, i + 1)], w = WAYS[i];
    if (w === "hole") { this.put(p, "hole", a[0] / 256, line(a[1])); return; }
    // it stands at its place, where the model has it, and steps off only in the last quarter of its time
    const f = S.cards[0] >= 2 ? (q < 0.76 ? 0 : q < 0.88 ? 1 / 3 : 2 / 3) : 0;
    this.put(p, w + (f > 0.3 && f < 0.5 ? 1 : (i & 1 && S.cards[0] < 2 ? 1 : 0)), (a[0] + (b[0] - a[0]) * f) / 256, line(a[1] + (b[1] - a[1]) * f));
  };
  const step = G.step;
  G.step = function (k) {                          // which way a chip is thrown: away from the ball
    step.call(this, k);
    const S = this.S;
    for (const e of S.ev) if (e >> 8 === M.EV.CHIP) (this.chipFrom || (this.chipFrom = {}))[e & 255] = S.vx > 0 ? 1 : -1;
  };
})(window);
