// node tclumsy.js : how long a ball lasts for somebody who fumbles. The script's player, but at each arrival
// of the ball at a flipper it fails to react with the given chance. Whole games, 15 minutes at most.
const {Game, Auto, HZ} = require('./tengine.js'), T = require('./ttables.js'), {fork} = require('child_process');
if (process.argv[2] === '--one') { const miss = +process.argv[3], balls = [], ways = {left: 0, middle: 0}, jobs = [], len = []; let mids = 0, runs = 0;
  for (let s = 1; s <= 40; s++) { const g = new Game(T.escapement, s), a = new Auto(g, s); let r = s * 31 + 7, mute = {}, near = {}, bt = 0, j = 0, i = 0; const rnd = () => (r = (r * 1103515245 + 12345) % 2147483648) / 2147483648;
    for (; i < HZ * 900 && !g.over; i++) { let k = a.keys(); if (g.b.st === 'free') g.T.flips.forEach((f, n) => { const d = Math.hypot(g.b.x - f.px, g.b.y - f.py) < f.len + 40; if (d && !near[n]) mute[n] = rnd() < miss; near[n] = d; if (mute[n] && d) k &= ~f.key });
      const x = g.b.x; g.step(k); bt++; for (const [id] of g.ev) { if (id === 'lost') { balls.push(bt / HZ); bt = 0; ways[x < 60 ? 'left' : 'middle']++ } if (id === 'job') j++; if (id === 'midnight') mids++; if (id === 'runs') runs++ } }
    jobs.push(j); len.push(i / HZ) }
  const q = (v, f) => v.sort((x, y) => x - y)[v.length * f | 0]; console.log(`misses ${(miss * 100).toFixed(0)}%: a ball ${q(balls, .5)?.toFixed(0)} s (10th ${q(balls, .1)?.toFixed(0)}, 90th ${q(balls, .9)?.toFixed(0)}); a game ${(q(len, .5) / 60).toFixed(1)} min; jobs a game ${q(jobs, .5)}; midnights in 40 games ${mids}, won ${runs}; lost left ${ways.left}, middle ${ways.middle}`) }
else for (const m of [.1, .25, .4, .55]) fork(__filename, ['--one', m]);
