/* RETRY, the tuning round's rule E (../TUNING.md), laid over ksim.js: a ball that falls between the bottom flippers and
 * touches neither is served again, once a ball. It uses the ball save's own word, so the two share the once. The model
 * itself has not got it: taking E means putting it in ksim.py, ksim.js and the assembly. On when the table says `retry`. */
(function (root) {
  "use strict";
  var M = typeof module !== "undefined" && module.exports ? require("../ksim.js").K640 : root.K640, P = M.KSim.prototype, step = P.step, hit = P.flipper_hit, emit = P.emit;
  P.step = function (keys) { this.band0 = this.band; step.call(this, keys); };
  P.flipper_hit = function (i) {
    if (!this.T.retry || i > 1) { hit.call(this, i); return; }
    if (i === 0 && this.band0 !== 3) this.clean = this.vy > 0 ? 1 : 0;             // it has just come down to them
    var x = this.x, y = this.y, vx = this.vx, vy = this.vy;
    hit.call(this, i);
    if (x !== this.x || y !== this.y || vx !== this.vx || vy !== this.vy) this.clean = 0;
  };
  P.emit = function (code, arg) {
    if (code === M.EV.DRAIN && this.T.retry && this.clean && !this.saved && !this.tilted && !this.save_t) this.save_t = 1;   // the rules find a save running
    emit.call(this, code, arg);
  };
})(typeof window !== "undefined" ? window : globalThis);
