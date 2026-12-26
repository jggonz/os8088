// node tcradle.js : can a flipper CATCH a ball? It is held up while balls come at it from its usual side,
// and the ball must be lying still on it a while later. Then it is let go and flipped: what does it reach?
const {Game} = require('./tengine.js'), T = require('./ttables.js'), A = 1.2;
for (const [nm, x0, x1, y0] of [['claw', 264, 280, 336], ['top', 26, 52, 176], ['left', 114, 140, 540], ['right', 180, 206, 540]]) { let held = 0, n = 0; const c = {};
  for (let k = 0; k < 40; k++) { const g = new Game(T.escapement, k + 1), f = g.T.flips.find(q => q.name === nm); g.back = 0; g.pulled = false; g.t2 = k * .3; if (nm === 'claw') g.T.pend.x = -500;
    g.free(x0 + (x1 - x0) * (k % 8) / 7, y0, (k % 5 - 2) * 25, 30 + 20 * (k % 4)); let i = 0; for (; i < 420; i++) g.step(f.key); n++;
    const d = Math.hypot(g.b.x - f.px, g.b.y - f.py); if (g.b.st === 'free' && d < f.len + 14 && Math.hypot(g.b.vx, g.b.vy) < 25) { held++;
      for (let d = 20; d < 200; d += 4) { const h = new Game(T.escapement, 3); Object.assign(h.b, g.b); h.back = 0; h.t2 = d; h.T.flips.forEach((q, j) => q.t = g.T.flips[j].t); let got = 0; for (let j = 0; j < d + 340 && !got; j++) { h.step(j < d ? 0 : f.key); if (j > d) for (const e of h.ev) if (!got && !['flip', 'siding', 'vane', 'ramp', 'gear', 'cuckoo', 'board', 'mouse0', 'mouse1', 'mouse2', 'run', 'owl', 'zone'].includes(e[0])) got = e[0] === 'lever' ? 'lever' + e[1] : e[0] } c[got || 'none'] = (c[got || 'none'] || 0) + 1 } } }
  const t = Object.values(c).reduce((a, b) => a + b, 0); console.log(nm.padEnd(6), `caught ${held} of ${n}; then:`, Object.entries(c).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + ' ' + (100 * v / t).toFixed(0) + '%').join(', ')) }
