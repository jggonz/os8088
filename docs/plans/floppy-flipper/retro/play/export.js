// node export.js : the two layouts as ../layouts.json (world pixels and LINES; r in true units),
// for the painters: the picture is made from the same numbers the ball meets.
const {Builder, A} = require('./engine.js'), T = require('./tables.js'), fs = require('fs'), o = {}, q = v => Math.round(v * 100) / 100;
for (const n in T) { const t = T[n](Builder); o[n] = {h: t.h,
  walls: t.walls.map(w => ({a: [q(w.ax), q(w.ay / A)], b: [q(w.bx), q(w.by / A)], r: w.r, id: w.id || null, n: w.n ?? null, kick: !!w.kick, on: w.on})),
  circles: t.circles.map(c => ({x: c.x, y: q(c.y / A), r: c.r, id: c.id || null, n: c.n ?? null, on: c.on})),
  flippers: t.flips.map(f => ({name: f.name, piv: [f.px, q(f.py / A)], tip: [q(f.px + Math.cos(f.rest) * f.len), q((f.py + Math.sin(f.rest) * f.len) / A)]})),
  zones: t.zones.map(z => ({id: z.id, n: z.n ?? null, box: [z.x0, q(z.y0 / A), z.x1, q(z.y1 / A)]})), fields: t.fields.map(z => ({id: z.id, box: [z.x0, q(z.y0 / A), z.x1, q(z.y1 / A)]})),
  captives: t.captives.map(c => ({id: c.id, x: c.x, y0: q(c.y0 / A), y1: q(c.y1 / A), r: 8})), movers: t.movers.map(m => ({id: m.id, r: m.r, pts: m.pts.map(p => [p[0], q(p[1] / A)])})),
  dial: t.dial ? {x: t.dial.x, y: q(t.dial.y / A), r: t.dial.r} : null, displays: t.displays, paths: {launch: t.trace, load: t.load, wire: t.wire}} }
fs.writeFileSync(__dirname + '/../layouts.json', JSON.stringify(o, null, 1)); console.log('layouts.json written');
