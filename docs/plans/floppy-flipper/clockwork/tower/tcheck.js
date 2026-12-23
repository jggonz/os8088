// node check.js [table] [games] : plays each layout by script and reports what happens on it.
// The games are split over the machine's cores and a game stops at five minutes.
const {Game, Auto, HZ} = require('./tengine.js'), T = require('./ttables.js'), {fork} = require('child_process');
const names = process.argv[2] && process.argv[2] !== 'all' ? [process.argv[2]] : ['escapement', 'overwound'], games = +process.argv[3] || 40, N = 4;

function run(name, from, to) {
  const c = {}, band = [], gaps = [], quiet = [], balls = [], stuck = []; let out = 0, play = 0;
  for (let s = from; s <= to; s++) { const g = new Game(T[name], s), a = new Auto(g, s); let last = null, lq = null, bt = 0, sx = 0, sy = 0, st = 0;
    for (let i = 0; i < HZ * 300 && !g.over; i++) { g.step(a.keys()); const b = g.b, l = b.y / 1.2;
      for (const [id, n] of g.ev) { const k = id === 'flip' ? 'flip ' + n : ['trap','song','gear','lever','job'].includes(id) ? id + ' ' + n : id; c[k] = (c[k] || 0) + 1; if (id === 'lost') { balls.push(bt / HZ); bt = 0; last = null } if (id === 'flip') { if (last !== null && i - last > 14) gaps.push((i - last) / HZ); last = i } }
      if (g.ev.length || b.st !== 'free') { if (lq !== null && b.st === 'free') quiet.push((i - lq) / HZ); lq = i }
      if (b.st !== 'wait' && b.st !== 'over') { bt++; play++; const k = Math.max(0, l / 100 | 0); band[k] = (band[k] || 0) + 1 } if (b.st !== 'free') last = last === null ? null : i;
      if (b.st === 'free') { if (Math.hypot(b.x - sx, b.y - sy) > 5) { sx = b.x; sy = b.y; st = i } else if (i - st > HZ * 4) { stuck.push([b.x | 0, l | 0]); st = i; b.vx += 200 * (g.rnd() - .5); b.vy -= 200 }
        if (b.x < 0 || b.x > 320 || b.y < 0) { out++; g.free(160, 60, 0, 0) } } } }
  return {c, band, gaps, quiet, balls, stuck, out, play} }

if (process.argv[2] === '--shard') process.on('message', m => process.send(run(...m), () => process.exit()));
else for (const name of names) { const got = []; let left = N;
  for (let k = 0; k < N; k++) { const p = fork(__filename, ['--shard']); p.send([name, k * games / N + 1 | 0, (k + 1) * games / N | 0]); p.on('message', m => { got.push(m); if (!--left) report(name, got) }) } }

function report(name, got) {
  const all = k => got.flatMap(g => g[k]).sort((x, y) => x - y), balls = all('balls'), gaps = all('gaps'), stuck = got.flatMap(g => g.stuck), c = {}, band = [];
  const quiet = all('quiet'), hush = quiet.filter(x => x > 1.5).reduce((x, y) => x + y, 0);
  const play = got.reduce((x, g) => x + g.play, 0), out = got.reduce((x, g) => x + g.out, 0), long = gaps.filter(x => x > 3).reduce((x, y) => x + y, 0);
  for (const g of got) { for (const k in g.c) c[k] = (c[k] || 0) + g.c[k]; g.band.forEach((v, i) => band[i] = (band[i] || 0) + (v || 0)) }
  const q = (a, f) => (a[a.length * f | 0] || 0), min = play / HZ / 60, where = {}; stuck.forEach(s => where[s] = (where[s] || 0) + 1);
  console.log(`\n${name}: ${balls.length} balls, ${min.toFixed(0)} min; a ball lasts ${q(balls, .5).toFixed(0)} s (median), 10th ${q(balls, .1).toFixed(0)}, 90th ${q(balls, .9).toFixed(0)}`
    + `\n  between flipper touches: median ${q(gaps, .5).toFixed(2)} s, 90th ${q(gaps, .9).toFixed(2)}; share of play in waits over 3 s: ${(100 * long / (play / HZ)).toFixed(0)}%; nothing touched for over 1.5 s: ${(100 * hush / (play / HZ)).toFixed(0)}%`
    + `\n  time by 100 lines %: ${band.map(x => (100 * x / play).toFixed(0)).join(' ')} | stuck ${stuck.length} ${JSON.stringify(where).slice(0, 200)} | escaped ${out}`
    + '\n  per MINUTE: ' + Object.entries(c).sort((x, y) => y[1] - x[1]).map(([k, v]) => k + ' ' + (v / min).toFixed(1)).join(', ')) }
