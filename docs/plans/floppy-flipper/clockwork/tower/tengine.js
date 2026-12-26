// The tower tables' PLAY MODEL: retro/play/engine.js plus the parts a clockwork table needs.
//   rails   an overhead track the ball RIDES (its own speed, gravity along the slope, it can roll back),
//           with points that choose the way on and trapdoors that drop it to the floor
//   pend    a pendulum whose bob is solid
//   spin    a round wall that turns: it drags what touches it round with it
//   back    time running backwards: the ball retraces its own path
// Like its parent it proves a layout, not the 8088. World pixels and LINES in, true units inside.
(function (root) {
const FF = typeof module !== 'undefined' ? require('../../retro/play/engine.js') : root.FF;
const {A, HZ} = FF, SUB = 3, DT = 1 / HZ / SUB, G = 306, R = 8;

class Builder extends FF.Builder {
  constructor(n, h) { super(n, h); this.rails = {}; this.pend = null }
  // pts: the way up. traps: [{at: px along, id}] ; end: called when the ball leaves the far end; back: rail joined at the near end
  rail(id, pts, o = {}) { const p = pts.map(q => [q[0], q[1] * A]), L = [0]; for (let i = 1; i < p.length; i++) L.push(L[i-1] + Math.hypot(p[i][0]-p[i-1][0], p[i][1]-p[i-1][1]));
    this.rails[id] = {id, p, L, len: L[L.length-1], traps: [], ...o}; return this }
  trap(rail, x, line, id) { const r = this.rails[rail]; let best = 1e9, s = 0; for (let i = 1; i < r.p.length; i++) for (let k = 0; k <= 40; k++) { const f = k / 40, X = r.p[i-1][0] + (r.p[i][0]-r.p[i-1][0])*f, Y = r.p[i-1][1] + (r.p[i][1]-r.p[i-1][1])*f, d = Math.hypot(X-x, Y-line*A); if (d < best) { best = d; s = r.L[i-1] + (r.L[i]-r.L[i-1])*f } }
    r.traps.push({s, id, x, line, open: false}); return this }
  pendulum(x, line, len, r, amp, period) { this.pend = {x, y: line * A, len, r, amp, period, bx: x, by: line * A + len, vx: 0, vy: 0}; return this }
}

class Game extends FF.Game {
  constructor(make, seed = 1) { super(() => make(Builder), seed) }
  reset() { this.trail = []; this.rew = 0; this.dir = 1; this.t2 = 0; super.reset() }
  spot(rail, s) { const r = this.T.rails[rail]; let i = 1; while (i < r.L.length - 1 && r.L[i] < s) i++; const f = Math.min(1, Math.max(0, (s - r.L[i-1]) / (r.L[i] - r.L[i-1])));
    const a = r.p[i-1], b = r.p[i], n = r.L[i] - r.L[i-1]; return [a[0] + (b[0]-a[0])*f, a[1] + (b[1]-a[1])*f, (b[0]-a[0])/n, (b[1]-a[1])/n] }
  board(rail, s, v) { this.b.st = 'rail'; this.on = {rail, s, v}; const q = this.spot(rail, s); this.b.x = q[0]; this.b.y = q[1] }
  leave(k = 1) { const q = this.spot(this.on.rail, this.on.s), v = this.on.v * k; this.b.x = q[0]; this.b.y = q[1]; this.b.vx = q[2] * v; this.b.vy = q[3] * v; this.b.st = 'free' }
  rewind(sec) { this.rew = Math.min(this.trail.length, sec * HZ | 0); this.dir = -1; this.b.st = 'back' }
  step(keys) {
    if (this.rew > 0) { this.ev.length = 0; const h = this.trail.pop(); this.rew--; if (h) Object.assign(this.b, h.b, {st: 'back'}); this.t2 = (this.t2 || 0) - 1 / HZ;
      if (!this.rew || !this.trail.length) { this.rew = 0; this.dir = 1; Object.assign(this.b, h.b); if (h.on) this.on = {...h.on}; if (this.b.st !== 'free' && this.b.st !== 'rail') this.b.st = 'free'; this.b.vx *= .5; this.b.vy *= .5; this.emit('forward') } this.last = keys; return }
    this.t2 = (this.t2 || 0) + 1 / HZ; const b = this.b; if (b.st === 'free' || b.st === 'rail') { this.trail.push({b: {x: b.x, y: b.y, vx: b.vx, vy: b.vy, st: b.st}, on: b.st === 'rail' ? {...this.on} : null}); if (this.trail.length > 12 * HZ) this.trail.shift() }
    super.step(keys) }
  sub(keys) {
    const T = this.T, b = this.b, P = T.pend;
    if (P) { const w = 2 * Math.PI / P.period, th = P.amp * Math.sin(w * this.t2), dth = P.amp * w * Math.cos(w * this.t2); P.th = th; P.bx = P.x + P.len * Math.sin(th); P.by = P.y + P.len * Math.cos(th); P.vx = P.len * Math.cos(th) * dth; P.vy = -P.len * Math.sin(th) * dth }
    super.sub(keys);
    if (P && b.st === 'free') { const nx = b.x - P.bx, ny = b.y - P.by, d = Math.hypot(nx, ny); if (d < R + P.r) { const ux = nx / (d || 1), uy = ny / (d || 1); b.x += ux * (R + P.r - d); b.y += uy * (R + P.r - d); const rv = (b.vx - P.vx) * ux + (b.vy - P.vy) * uy; if (rv < 0) { b.vx -= 1.5 * rv * ux; b.vy -= 1.5 * rv * uy; if (rv < -20) this.emit('bob') } } }
    if (b.st !== 'rail') return;
    const o = this.on, r = T.rails[o.rail], q = this.spot(o.rail, o.s); o.v += (G * 0.72 * q[3] - o.v * 0.10) * DT; const s0 = o.s; o.s += o.v * DT;
    if (Math.abs(o.v) < 6 && Math.abs(q[3]) < 0.05) o.v += 12 * (o.v < 0 ? -1 : 1) * DT * 10;
    for (const t of r.traps) if (t.open && (s0 - t.s) * (o.s - t.s) <= 0 && o.s !== s0) { o.s = t.s; this.leave(0.12); b.vy = Math.max(b.vy, 30); this.emit('trap', t.id); return }
    if (o.s >= r.len) { o.s = r.len; r.end(this, o) } else if (o.s <= 0) { o.s = 0; r.back ? r.back(this, o) : (this.leave(1), this.emit('rollback')) }
    if (b.st === 'rail') { const z = this.spot(this.on.rail, this.on.s); b.x = z[0]; b.y = z[1] } }
  hit(w, nx, ny, pen) { super.hit(w, nx, ny, pen); if (w.spin) { const b = this.b, tx = -ny, ty = nx, vt = b.vx * tx + b.vy * ty, k = (w.spin * (this.gear || 1) - vt) * 0.35; b.vx += tx * k; b.vy += ty * k; this.emit('gear', w.n) } }
}
const api = {...FF, Builder, Game};
if (typeof module !== 'undefined') module.exports = api; else root.TF = api;
})(typeof window !== 'undefined' ? window : globalThis);
