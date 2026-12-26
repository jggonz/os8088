// The retro tables' PLAY MODEL: a grey-box pinball for trying layouts, in a page or in node.
// It is NOT the reference model (../../sim/ffsim.py is): it is floating point, walls are line
// segments, and it has parts that model does not (a captive ball, a carried ball, moving targets,
// a rotary dial). Its gravity, bounce, flipper swing and speed limit are Event Horizon's, so a
// shot that works here is worth building there. Units are TRUE: y = world line * 1.2.
(function (root) {
const A = 1.2, HZ = 140, SUB = 3, DT = 1 / HZ / SUB, R = 8;
const G = 306, VMAX = 854, DRAG = 0.068, E = {metal: 0.45, rubber: 0.65, flip: 0.35};
const SWING = 57 * Math.PI / 180, UPT = 0.064, DOWNT = 0.12;

class Builder {                                   // layouts are written in world pixels and LINES
  constructor(name, h) { Object.assign(this, {name, h, walls: [], circles: [], flips: [], zones: [], fields: [], captives: [], movers: [], displays: []}) }
  line(pts, o = {}) { const p = pts.map(q => [q[0], q[1] * A]); if (o.closed) p.push(p[0]);
    for (let i = 1; i < p.length; i++) this.walls.push({ax: p[i-1][0], ay: p[i-1][1], bx: p[i][0], by: p[i][1], r: 1.5, mat: 'metal', on: true, ...o}); return this }
  disc(x, y, r, o = {}) { this.circles.push({x, y: y * A, r, mat: 'rubber', on: true, ...o}); return this }
  flip(piv, tip, key, name) { const px = piv[0], py = piv[1] * A, dx = tip[0] - px, dy = tip[1] * A - py, a = Math.atan2(dy, dx), left = dx > 0;
    this.flips.push({px, py, len: Math.hypot(dx, dy), rest: a, dir: left ? -1 : 1, key, name, t: 0, w: 0, r0: 6.6, r1: 3.6}); return this }
  // a guide that ends TANGENT on a flipper's hub, so a ball rolls from one to the other
  guide(pts, piv, o = {}) { const q = pts[pts.length-1], hx = piv[0], hy = piv[1] * A, sx = q[0], sy = q[1] * A; let ex = hx, ey = hy - 5;
    for (let i = 0; i < 6; i++) { const L = Math.hypot(ex - sx, ey - sy); let nx = (ey - sy) / L, ny = -(ex - sx) / L; if (ny > 0) { nx = -nx; ny = -ny } ex = hx + 5.1 * nx; ey = hy + 5.1 * ny }
    return this.line([...pts, [ex, ey / A]], {r: 1.5, ...o}) }
  zone(id, x0, y0, x1, y1, o = {}) { this.zones.push({id, x0, y0: y0 * A, x1, y1: y1 * A, inside: false, ...o}); return this }
  wind(id, x0, y0, x1, y1, ax, ay) { this.fields.push({id, x0, y0: y0 * A, x1, y1: y1 * A, ax, ay, k: 1}); return this }
  captive(id, x, y0, y1) { this.captives.push({id, x, y0: y0 * A, y1: y1 * A, y: y0 * A, v: 0, best: 0}); return this }
  mover(id, pts, step, r) { this.movers.push({id, pts: pts.map(q => [q[0], q[1] * A]), step, r, on: true, cool: 0}); return this }
}

class Game {
  constructor(make, seed = 1) { this.make = make; this.seed = seed; this.reset() }
  reset() { this.T = this.make(Builder); this.t = 0; this.score = 0; this.ballno = 1; this.log = []; this.ev = []; this.msg = ''; this.over = false;
    this.speed = 1; this.last = 0; this.b = {x: 160, y: 0, vx: 0, vy: 0, st: 'wait', t: 0}; this.T.start(this) }
  rnd() { this.seed = (this.seed * 1103515245 + 12345) % 2147483648; return this.seed / 2147483648 }
  emit(id, a) { this.ev.push([id, a]); this.T.rule(this, id, a) }
  add(n) { this.score += n }
  say(m) { this.msg = m; this.msgt = this.t }
  free(x, line, vx, vy) { Object.assign(this.b, {x, y: line * A, vx, vy, st: 'free'}) }
  hold(sec, then) { this.b.st = 'hold'; this.b.t = sec; this.then = then }
  carry(pts, sec, then, name) { const p = pts.map(q => [q[0], q[1] * A]); let L = [0]; for (let i = 1; i < p.length; i++) L.push(L[i-1] + Math.hypot(p[i][0]-p[i-1][0], p[i][1]-p[i-1][1]));
    this.b.st = 'carry'; this.path = {p, L, s: 0, v: L[L.length-1] / sec, name}; this.then = then }
  set(id, on) { for (const w of this.T.walls) if (w.id === id) w.on = on; for (const c of this.T.circles) if (c.id === id) c.on = on }
  step(keys) {
    this.ev.length = 0; const edge = keys & ~this.last; this.last = keys; if (this.over) return;
    for (let i = 0; i < SUB; i++) this.sub(keys);
    this.T.tick(this, edge, keys); this.t += 1 / HZ }
  sub(keys) {
    const T = this.T, b = this.b;
    for (const f of T.flips) { const up = (keys & f.key) !== 0, t0 = f.t; f.t = Math.min(1, Math.max(0, t0 + (up ? DT / UPT : -DT / DOWNT))); f.w = (f.t - t0) * SWING * f.dir / DT }
    for (const c of T.captives) if (c.y < c.y0 || c.v) { c.v += G * DT; c.y += c.v * DT; if (c.y < c.y1) { c.y = c.y1; c.v = Math.abs(c.v) * 0.3; this.emit(c.id + ':top') } c.best = Math.min(c.best || c.y0, c.y);
      if (c.y >= c.y0) { c.y = c.y0; if (Math.abs(c.v) < 40) { c.v = 0; this.emit(c.id, (c.y0 - c.best) / (c.y0 - c.y1)); c.best = c.y0 } else c.v *= -0.25 } }
    for (const m of T.movers) { const n = m.pts.length, k = Math.floor(this.t / m.step) % n; m.x = m.pts[k][0]; m.y = m.pts[k][1]; m.k = k; if (m.cool > 0) m.cool -= DT }
    if (b.st === 'hold') { b.t -= DT; if (b.t <= 0) { b.st = 'free'; this.then(this) } return }
    if (b.st === 'carry') { const P = this.path, e = P.L[P.L.length-1]; P.s += P.v * DT; let i = 1; while (i < P.L.length - 1 && P.L[i] < P.s) i++;
      const f = Math.min(1, (P.s - P.L[i-1]) / (P.L[i] - P.L[i-1])); b.x = P.p[i-1][0] + (P.p[i][0]-P.p[i-1][0]) * f; b.y = P.p[i-1][1] + (P.p[i][1]-P.p[i-1][1]) * f;
      if (P.s >= e) { b.st = 'free'; this.then(this) } return }
    if (b.st !== 'free') return;
    let ax = 0, ay = G; for (const q of T.fields) if (b.x > q.x0 && b.x < q.x1 && b.y > q.y0 && b.y < q.y1) { ax += q.ax * q.k; ay += q.ay * q.k }
    b.vx += (ax - b.vx * DRAG) * DT; b.vy += (ay - b.vy * DRAG) * DT;
    const v = Math.hypot(b.vx, b.vy); if (v > VMAX) { b.vx *= VMAX / v; b.vy *= VMAX / v }
    b.x += b.vx * DT; b.y += b.vy * DT;
    for (const w of T.walls) { if (!w.on) continue; const dx = w.bx - w.ax, dy = w.by - w.ay, k = Math.min(1, Math.max(0, ((b.x - w.ax) * dx + (b.y - w.ay) * dy) / (dx*dx + dy*dy))), nx = b.x - w.ax - k*dx, ny = b.y - w.ay - k*dy;
      const d = Math.hypot(nx, ny); if (d < R + w.r) this.hit(w, nx / (d || 1), ny / (d || 1), R + w.r - d) }
    for (const c of T.circles) { if (!c.on) continue; const nx = b.x - c.x, ny = b.y - c.y, d = Math.hypot(nx, ny); if (d < R + c.r) this.hit(c, nx / (d || 1), ny / (d || 1), R + c.r - d) }
    for (const m of T.movers) if (m.on && m.cool <= 0) { const nx = b.x - m.x, ny = b.y - m.y, d = Math.hypot(nx, ny); if (d < R + m.r) { m.cool = 1; this.hit({mat: 'rubber', id: m.id}, nx / (d || 1), ny / (d || 1), 0) } }
    for (const c of T.captives) { const nx = b.x - c.x, ny = b.y - c.y, d = Math.hypot(nx, ny); if (d < 2 * R) { const ux = nx / d, uy = ny / d, rv = b.vx * ux + (b.vy - c.v) * uy; b.x += ux * (2*R - d); b.y += uy * (2*R - d);
      if (rv < 0) { const j = -rv * 0.95; b.vx += ux * j * 0.75; b.vy += uy * j * 0.75; if (uy > 0) c.v -= uy * j * 0.30; this.emit(c.id + ':hit', -rv) } } }
    for (const f of T.flips) { const a = f.rest + SWING * f.dir * f.t, ca = Math.cos(a), sa = Math.sin(a), rx = b.x - f.px, ry = b.y - f.py, k = Math.min(1, Math.max(0, (rx*ca + ry*sa) / f.len)), nx = rx - ca*f.len*k, ny = ry - sa*f.len*k, d = Math.hypot(nx, ny), rad = R + f.r0 + (f.r1 - f.r0) * k;
      if (d < rad) { const ux = nx / (d || 1), uy = ny / (d || 1), cx = rx - ux * R, cy = ry - uy * R, sx = -f.w * cy, sy = f.w * cx, rv = (b.vx - sx) * ux + (b.vy - sy) * uy; b.x += ux * (rad - d); b.y += uy * (rad - d);
        if (rv < 0) { const j = -(1 + (rv < -40 ? E.flip : 0)) * rv; b.vx += ux * j; b.vy += uy * j; if (f.w && f.w * f.dir > 0) this.touch = this.t, this.emit('flip', f.name); else this.rest = this.t } } }
    for (const z of T.zones) { const i = b.x > z.x0 && b.x < z.x1 && b.y > z.y0 && b.y < z.y1; if (i && !z.inside && b.st === 'free') { z.inside = true; this.emit(z.id) } else z.inside = i }
    if (b.y > (T.h - 4) * A) this.emit('drain') }
  hit(w, nx, ny, pen) { const b = this.b; b.x += nx * pen; b.y += ny * pen; const rv = b.vx * nx + b.vy * ny;
    if (w.oneway && nx * w.oneway[0] + ny * w.oneway[1] < 0) { b.x -= nx * pen; b.y -= ny * pen; return }
    if (rv < 0) { const j = -(1 + (rv < -25 ? E[w.mat] || 0.45 : 0)) * rv; b.vx += nx * j; b.vy += ny * j;
      if (w.kick && rv < -(w.min || 30)) { b.vx += nx * w.kick; b.vy += ny * w.kick } }
    if (w.id && (rv < -8 || w.soft)) this.emit(w.id, w.n) }
}

// A script that plays: it flips when the ball is over a flipper, with the depth varied, and
// presses at random moments when the ball is being carried or held.
class Auto {
  constructor(g, seed) { this.g = g; this.r = seed * 7919 + 1; this.s = g.T.flips.map(() => ({hold: 0, rest: 0, th: 8})); this.wait = 0 }
  rnd() { this.r = (this.r * 1103515245 + 12345) % 2147483648; return this.r / 2147483648 }
  keys() { const g = this.g, b = g.b; let k = 0;
    if (b.st !== 'free') { if (--this.wait < 0) { this.wait = 30 + this.rnd() * 300 | 0; k |= 1 + (this.rnd() * 2 | 0) } }
    g.T.flips.forEach((f, i) => { const s = this.s[i]; if (s.hold > 0) { s.hold--; k |= f.key; if (!s.hold) { s.rest = 12; s.th = 2 + this.rnd() * 20 } return } if (s.rest > 0) { s.rest--; return }
      if (b.st !== 'free') return; const rx = b.x - f.px, ry = b.y - f.py, ca = Math.cos(f.rest), sa = Math.sin(f.rest), u = rx*ca + ry*sa, h = -(ry*ca - rx*sa) * -f.dir;
      if (u > 4 + this.rnd() * 14 && u < f.len + 5 && h > 0 && h < 14 + s.th) { k |= f.key; s.hold = 24 } }); return k }
}
const api = {A, HZ, R, SWING, Builder, Game, Auto};
if (typeof module !== 'undefined') module.exports = api; else root.FF = api;
})(typeof window !== 'undefined' ? window : globalThis);
