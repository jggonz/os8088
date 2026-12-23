// node taim.js : what each flipper can hit. A ball rolls down a flipper; the flip is tried at every
// moment of the roll (7 ms apart) for several roll speeds; the first thing of note it reaches is counted.
const {Game, HZ} = require('./tengine.js'), T = require('./ttables.js'), A = 1.2;
const NOTE = new Set(['ramp', 'rail', 'box', 'clock', 'cup', 'key', 'spin', 'num', 'mill', 'catch', 'bird', 'gear', 'bob', 'drain', 'grab', 'mouse0', 'mouse1', 'mouse2', 'hunt', 'lever', 'owl', 'whirl', 'about']);
for (const n of ['escapement', 'overwound']) { console.log('\n' + n); const F = new Game(T[n]).T.flips;
  F.forEach((f, fi) => { const c = {}, win = {}; let tot = 0;
    for (const sp of [20, 60, 110]) for (let d = 0; d < 110; d++) { const g = new Game(T[n], 5); const ca = Math.cos(f.rest), sa = Math.sin(f.rest); g.back = 0; g.t2 = d * .07 + sp;
      g.free(f.px + ca * 3 + f.dir * 0, (f.py - 15.4) / A, ca * sp, sa * sp); let got = null; g.last = 0; g.pulled = false;
      for (let i = 0; i < 500 && !got; i++) { g.step(i >= d && i < d + 30 ? f.key : 0); if (i > d) for (const [id, k] of g.ev) if (NOTE.has(id) && !got) got = id === 'gear' || id === 'lever' ? id + k : id === 'ramp' && !g.ev.some(e => e[0] === 'rail') ? null : id === 'ramp' ? 'RAIL' : id }
      got = got || 'none'; c[got] = (c[got] || 0) + 1; tot++ }
    console.log('  ' + f.name.padEnd(6), Object.entries(c).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + ' ' + (100 * v / tot).toFixed(0) + '%').join(', ')) }) }
