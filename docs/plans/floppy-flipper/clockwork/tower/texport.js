// node texport.js : the two layouts as layouts.json, for the painters (world pixels and LINES; r in true units);
// node texport.js trails NAME GAMES : where scripted balls go, for tdraw.py.
const {Builder, Game, Auto, A, HZ} = require('./tengine.js'), T = require('./ttables.js'), fs = require('fs'), q = v => Math.round(v * 100) / 100, o = {};
for (const n of ['escapement', 'overwound']) { const t = T[n](Builder); o[n] = {h: t.h,
  walls: t.walls.map(w => ({a: [q(w.ax), q(w.ay / A)], b: [q(w.bx), q(w.by / A)], r: w.r, id: w.id || null, n: w.n ?? null, on: w.on})),
  circles: t.circles.map(c => ({x: c.x, y: q(c.y / A), r: c.r, id: c.id || null, n: c.n ?? null, on: c.on, spin: c.spin || 0, kick: !!c.kick})),
  flippers: t.flips.map(f => ({name: f.name, key: f.key, piv: [f.px, q(f.py / A)], tip: [q(f.px + Math.cos(f.rest) * f.len), q((f.py + Math.sin(f.rest) * f.len) / A)], len: q(f.len), rest: q(f.rest * 180 / Math.PI), swing: 57 * f.dir})),
  zones: t.zones.map(z => ({id: z.id, n: z.n ?? null, box: [z.x0, q(z.y0 / A), z.x1, q(z.y1 / A)]})),
  rails: Object.values(t.rails).map(r => ({id: r.id, pts: r.p.map(p => [p[0], q(p[1] / A)]), traps: r.traps.map(p => ({id: p.id, x: p.x, y: p.line}))})),
  pendulum: t.pend && {x: t.pend.x, y: q(t.pend.y / A), len: t.pend.len, r: t.pend.r, amp: t.pend.amp, period: t.pend.period}, displays: t.displays, movers: [], captives: []} }
fs.writeFileSync(__dirname + '/layouts.json', JSON.stringify(o, null, 1));
if (process.argv[2] === 'trails') { const n = process.argv[3], out = []; for (let s = 1; s <= +process.argv[4]; s++) { const g = new Game(T[n], s), a = new Auto(g, s); for (let i = 0; i < HZ * 200 && !g.over; i++) { g.step(a.keys()); if (g.b.st !== 'wait') out.push([q(g.b.x), q(g.b.y / A), 'free rail carry hold back'.split(' ').indexOf(g.b.st)]) } }
  fs.writeFileSync(process.argv[5], JSON.stringify(out)); console.log(out.length, 'points') } else console.log('layouts.json written');
