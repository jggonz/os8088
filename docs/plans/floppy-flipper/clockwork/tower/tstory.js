// node tstory.js : ESCAPEMENT's story, driven by its events: jobs in any order, the owl changing her mind, midnight won and lost.
const {Game, HZ} = require('./tengine.js'), T = require('./ttables.js'), assert = require('assert');
const mk = () => { const g = new Game(T.escapement, 1); g.free(160, 300, 0, 0); return g }, tick = (g, s) => { for (let i = 0; i < s * HZ; i++) { g.b.x = 270; g.b.y = 320 * 1.2; g.b.vx = g.b.vy = 0; g.step(0) } }, ev = (g, id, n) => { g.T.rule(g, id, n); tick(g, .5) };
let g = mk(); assert.deepEqual([g.hour, g.ask, g.want], [7, 0, 2]);
ev(g, 'owl'); assert.equal(g.ask, 1); ev(g, 'owl'); assert.equal(g.ask, 2); assert.equal(g.want, 1);        // she thinks again
for (const n of [0, 1, 2]) ev(g, 'mouse' + n, n); assert.equal(g.did[3], 3); assert.equal(g.hour, 8); assert(g.latch > g.t); assert(g.T.walls.find(w => w.id === 'latch').on);
ev(g, 'lever', 2); assert.equal(g.dest, 2); assert.equal(g.points, 1); assert(!g.T.rails.right.traps[0].open); ev(g, 'lever', 2); assert.equal(g.did[1], 1);   // one lever twice is one signal
ev(g, 'lever', 1); assert(g.T.rails.right.traps[0].open); g.last = 0; g.step(1); g.step(0); assert.equal(g.points, 1);                       // a flip does not throw a held point
ev(g, 'lever', 0); assert.equal(g.points, 0); assert(g.T.rails.left.traps[0].open); assert.equal(g.hour, 9);
for (let i = 0; i < 4; i++) ev(g, 'key', i); assert.equal(g.hour, 10);
T_ = g.T; g.b.y = 160 * 1.2; g.T.job(g, 4); g.T.job(g, 4); assert.equal(g.hour, 11); assert.equal(g.ask, 2);
g.T.job(g, 2); assert.equal(g.hour, 12); assert(g.mid > 0); const s0 = g.score; for (let i = 0; i < 12; i++) ev(g, i % 2 ? 'key' : 'lever', i % 3);
assert.equal(g.nights, 2); assert.equal(g.hour, 7); assert.equal(g.back, 3); assert(g.score - s0 >= 160000);
g = mk(); g.T.serve(g); [4, 3, 1, 3, 2].forEach((n, i) => { for (let k = 0; k < n; k++) g.T.job(g, i) }); const m0 = g.mid - g.t; for (let i = 0; i < 10 * HZ; i++) g.step(0); assert(Math.abs(g.mid - g.t - m0) < .2);   // it waits for the launch
g = mk(); [4, 3, 1, 3, 2].forEach((n, i) => { for (let k = 0; k < n; k++) g.T.job(g, i) }); assert(g.mid); tick(g, 46); assert(!g.mid); assert.equal(g.hour, 7); assert.equal(g.nights, 1);
// the catch: a save springs the ball back into play, a turn back brings it up the lane in reverse, unarmed it lets go
g = mk(); g.up = g.t; g.back = 1; g.free(22, 560, 0, 100); let seen = [], top = 999; for (let i = 0; i < 4 * HZ; i++) { g.step(0); for (const e of g.ev) if (['caught', 'spring', 'turnback', 'lost'].includes(e[0])) seen.push(e[0]); if (seen.includes('spring')) top = Math.min(top, g.b.y / 1.2) }
assert.deepEqual(seen.slice(0, 2), ['caught', 'spring']); assert(top < 490, 'sprung only to ' + top); assert.equal(g.back, 1);
g = mk(); g.saved = true; g.back = 1; g.free(60, 440, -60, 0); for (let i = 0; i < 60; i++) g.step(0); g.b.x = 22; g.b.y = 500 * 1.2; g.b.vx = 0; seen = []; let up = 0; for (let i = 0; i < 6 * HZ; i++) { const y = g.b.y; g.step(0); if (g.rew > 0 && g.b.y < y) up++; for (const e of g.ev) seen.push(e[0]); if (seen.includes('forward')) break } assert(seen.includes('turnback') && seen.includes('forward') && up > 20); assert.equal(g.back, 0);
g = mk(); g.saved = true; g.back = 0; g.free(22, 560, 0, 100); seen = []; for (let i = 0; i < 2 * HZ; i++) { g.step(0); for (const e of g.ev) seen.push(e[0]) } assert(!seen.includes('caught') && seen.includes('lost'));
g = mk(); g.saved = true; g.back = 0; for (let k = 0; k < 4; k++) g.T.job(g, 0); assert.equal(g.back, 1); assert(g.bird); g.T.rule(g, 'bird'); assert.equal(g.saved, false); assert(!g.bird);
g = mk(); for (let n = 2; n <= 8; n++) { g.nights = n; g.T.night(g); const v = g.lv, w = g.T.level(n - 1); assert(v.keys >= w.keys && v.clock >= w.clock && v.save <= w.save && v.swing <= w.swing && v.latch <= w.latch); assert(v.keys <= 6 && v.save >= 4 && v.swing >= 1.3) }
assert.deepEqual(mk().T.jobs.map(j => j.need), [4, 3, 1, 3, 2]);
console.log('story holds');
