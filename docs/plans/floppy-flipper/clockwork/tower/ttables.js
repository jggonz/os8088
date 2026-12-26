// The two tower layouts as data and rules for tengine.js. World pixels and lines; 320 x 640.
// ZONES OF THE PALETTE: nothing that moves in lines 0-200 shares a view with anything in 416-640.
(function (root) {
const A = 1.2, arc = (x, y, r, a0, a1, n) => Array.from({length: n + 1}, (_, k) => { const a = (a0 + (a1 - a0) * k / n) * Math.PI / 180; return [x + r * Math.cos(a), y + r * Math.sin(a) / A] });
const SONGS = ["GRANDFATHER'S CLOCK", 'MOUNTAIN KING', 'GREENSLEEVES'];

// ---- what both share: the score, the owl's three wishes, the music box, time turned back
function common(t, asks) {
  const pts = t.pts = (g, n) => g.add(n * (g.song ? 2 : 1));
  t.start = g => { g.want = 0; g.done = 0; g.hour = 0; g.song = 0; g.songt = 0; g.pick = 0; g.points = 0; g.back = 1; g.bird = 0; g.birds = 0; g.wind = 0; g.gear = 1; t.init?.(g); t.serve(g) };
  t.serve = g => { g.b.st = 'wait'; g.b.x = t.home[0]; g.b.y = t.home[1] * A; g.trail.length = 0; g.saved = false; g.pull = 0; g.say('HOLD AND RELEASE') };
  t.wish = (g, k) => { if (t.levers || k !== g.want) return; pts(g, 5000); g.done++; g.say('SHE IS PLEASED'); g.emit('wish', k); g.want = (g.want + 1) % 3; if (g.done % 3 === 0) { g.bird = 1; g.birdt = g.t + 20; g.set('bird', true); g.emit('cuckoo'); g.say('CUCKOO!') } };
  t.grab = g => { g.pick = (g.pick + 1) % 3; g.emit('grab'); t.job?.(g, 2); g.say(SONGS[g.pick]); t.wish(g, 1); g.hold(2.4, q => { q.song = 1 + q.pick; q.songt = q.t + 30; q.emit('song', q.pick); q.say(SONGS[q.pick]); t.spit(q) }) };
  t.tick = (g, edge, keys) => {
    if (g.t - (g.msgt || 0) > 2.4) g.msg = '';
    const b = g.b;
    if (b.st === 'wait') { if (keys) { g.pull = Math.min(1, g.pull + 1 / 140 / 0.9); g.pulled = true } else if (g.pulled) { g.pulled = false; g.up = g.t; g.emit('launch'); t.launch(g, g.pull); g.pull = 0 } }
    if (b.st === 'hold' && !g.well && edge & 3 && g.ev.length === 0) { g.pick = (g.pick + (edge & 1 ? 2 : 1)) % 3; g.say(SONGS[g.pick]); g.emit('pick', g.pick) }
    if (!t.levers || b.st === 'rail') { if (edge & 1) g.points = 0; if (edge & 2) g.points = 1 }                                            // THE POINTS: your flips throw them
    if (g.song && g.t > g.songt) { g.song = 0; g.emit('songend') }
    if (g.bird && g.t > g.birdt) { g.bird = 0; g.set('bird', false) }
    t.more?.(g, edge, keys) };
  t.shared = (g, id, n) => {
    if (id === 'drain') { if (!g.saved && g.t - g.up < (g.lv ? g.lv.save : 10)) { t.serve(g); g.saved = true; g.say('BALL SAVED'); g.emit('saved'); return true } if (g.back > 0) { g.back--; g.say('TIME TURNS BACK'); g.emit('turnback'); g.rewind(4.5); return true } g.emit('lost'); if (++g.ballno > 3) { g.over = true; g.b.st = 'over'; g.say('GAME OVER') } else { g.back = Math.max(g.back, 0); t.serve(g) } return true }
    if (id === 'bird') { pts(g, 10000); g.birds++; g.bird = 0; g.set('bird', false); g.back = Math.min(3, g.back + 1); g.say('A TURN BACK IS YOURS'); return true }
    if (id === 'cup') { pts(g, 100); return true } if (id === 'gear') { pts(g, 50); return true } if (id === 'bob') { pts(g, 100); return true }
    if (id === 'key') { pts(g, 500); g.wind = Math.min(12, g.wind + 1); return true }
    if (id === 'spin') { pts(g, 200); g.wind = Math.min(12, g.wind + 1); return true } };
}

function escapement(B) {
  const t = new B('escapement', 640); t.title = 'ESCAPEMENT'; t.home = [304, 600];
  // the tower: a stair wall on the left, the clock's round head on the right
  t.line([[8, 636], [8, 72], [132, 64], ...arc(222, 94, 90, 200, 360, 18), [312, 238]], {r: 2});
  t.disc(222, 94, 56, {mat: 'metal', id: 'clock'});                                                   // the clock, solid: the ball goes ROUND it
  t.pendulum(226, 152, 76, 11, 0.5, 2);
  t.line([[8, 88], [34, 92], [34, 126], [8, 132]], {r: 2}).disc(52, 110, 9, {id: 'bird', on: false, kick: 120});   // the cuckoo's house; the bird when it is out
  t.disc(46, 156, 12, {kick: 150, id: 'cup', n: 0}).disc(82, 104, 12, {kick: 150, id: 'cup', n: 1}).disc(122, 178, 12, {kick: 150, id: 'cup', n: 2}).zone('round', 212, 18, 236, 40);
  // THE TOP FLIPPER, on the left key: round the clock, the cuckoo, the bell cups
  t.guide([[8, 188]], [22, 206]); t.flip([22, 206], [62, 222], 1, 'top');
  // the music box, tilted; its drawer faces the owl's claw
  t.line([[42, 266], [114, 246], [124, 292]], {r: 2, id: 'box'}).line([[124, 292], [52, 314], [42, 266]], {r: 2});
  t.zone('spin', 10, 280, 38, 290);
  for (let i = 0; i < 3; i++) t.line([[10, 352 + 20 * i], [10, 364 + 20 * i]], {r: 4, id: 'key', n: i});
  // the owl's niche on the right and her claw
  t.line([[312, 236], [286, 250]], {r: 2, id: 'owl', kick: 70, min: 20}).line([[286, 250], [284, 276], [288, 322], [312, 340]], {r: 2});
  t.line([[312, 340], [312, 442]], {r: 2}).guide([[312, 354]], [298, 372]); t.flip([298, 372], [259, 392.3], 2, 'claw');
  // WHAT SHE HUNTS: three clockwork mice in a skirting board across from her
  t.line([[152, 162], [152, 232]], {r: 2, id: 'board'}); for (let i = 0; i < 3; i++) t.line([[158, 168 + 22 * i], [158, 182 + 22 * i]], {r: 4, id: 'mouse' + i, n: i});
  t.zone('run', 9, 230, 42, 246);                                                                  // THE MOUSE RUN: a hole under the machine, at the head of the left alley
  t.zone('siding', 190, 302, 214, 326).zone('vane', 162, 186, 204, 194);
  t.zone('well', 8, 598, 37, 620);                                                                 // THE CATCH at the foot of the left drop
  // THE SIGNAL FRAME under the music box: three levers on its underside, one for each place the rail can go
  t.line([[46, 358], [46, 346], [120, 334], [120, 347]], {r: 2}).line([[46, 358], [120, 347]], {r: 2});
  for (let i = 0; i < 3; i++) t.line([[53 + 24 * i, 360.5 - 3.6 * i], [67 + 24 * i, 358.4 - 3.6 * i]], {r: 3, id: 'lever', n: i});
  for (let i = 0; i < 3; i++) t.line([[310, 394 + 16 * i], [310, 404 + 16 * i]], {r: 4, id: 'key', n: 3 + i});
  // the ramp's mouth and the rail above
  t.line([[160, 398], [170, 378], [173, 354]], {r: 2}).line([[222, 398], [212, 378], [209, 354]], {r: 2}).zone('ramp', 172, 364, 210, 382);
  t.rail('siding', [[206, 316], [198, 296], [188, 276], [176, 262]], {end: (g, o) => g.board(g.points ? 'right' : 'left', 0, o.v)});
  t.rail('up', [[191, 376], [190, 330], [186, 292], [176, 262]], {end: (g, o) => g.board(g.points ? 'right' : 'left', 0, o.v)});
  const join = (g, o) => g.board('up', g.T.rails.up.len, o.v);
  t.rail('left', [[176, 262], [160, 238], [128, 224], [96, 222], [56, 228], [28, 240], [20, 262], [20, 424], [48, 452], [70, 486]], {back: join, end: g => { g.leave(.5); g.emit('home') }});
  t.rail('right', [[176, 262], [186, 238], [212, 226], [262, 220], [290, 206], [303, 184], [304, 150], [304, 96], [294, 56], [270, 30], [238, 20], [204, 21], [172, 36]], {back: join, end: g => { g.leave(.6); g.emit('up') }});
  t.trap('left', 84, 223, 'box').trap('right', 278, 216, 'claw');
  // the foot of the tower, over the gears
  t.disc(92, 524, 17, {mat: 'metal', spin: 190, kick: 60, min: 40, n: 0}).disc(246, 500, 15, {mat: 'metal', spin: -190, kick: 60, min: 40, n: 1});
  t.line([[8, 436], [24, 449], [8, 462]], {r: 2}).guide([[33, 494], [37, 501], [37, 552]], [110, 594]);
  t.line([[8, 478], [34, 495]], {r: 2, id: 'latch', on: false});
  t.guide([[312, 440], [308, 478], [294, 516], [262, 556]], [210, 594]);
  t.flip([110, 594], [147, 612], 1, 'left').flip([210, 594], [173, 612], 2, 'right');
  t.displays.push([8, 8], [104, 440]);
  t.trace = [[304, 600], [308, 430], [308, 250], [304, 150], [304, 96], [294, 56], [270, 30], [238, 20]];
  common(t);
  t.levers = true;
  t.launch = (g, p) => g.carry(t.trace, 0.9, q => q.free(232, 24, -90 - 330 * p, 20), 'launch');
  t.spit = g => g.free(140, 270, 230, 0);                                                         // out of the drawer, over the ramp, onto her claw
  t.under = [[24, 238], [30, 262], [70, 236], [66, 200], [22, 178]];
  // THE STORY. The tower has stopped at seven. Five jobs, in any order; each done moves the clock on an
  // hour; at twelve, midnight has to be struck. The owl looks at the job she wants (0 up, 1 across, 2 down).
  t.jobs = [{say: 'WIND THE SPRING', at: 2, need: 4}, {say: 'SET THE SIGNALS', at: 2, need: 3}, {say: 'WAKE THE MUSIC', at: 1, need: 1}, {say: 'CATCH THE MICE', at: 1, need: 3}, {say: 'START THE CLOCK', at: 0, need: 2}];
  const LAST = 45, open = g => t.jobs.map((_, i) => i).filter(i => g.did[i] < t.jobs[i].need);
  t.ask = (g, i) => { g.ask = i; g.want = t.jobs[i].at };
  // EACH NIGHT IS A LITTLE HARDER. The first is for beginners and nothing in it changes; from the second the
  // jobs are longer and the clock quicker; from the third the signals slip back and help is rarer.
  t.level = n => ({keys: Math.min(6, 3 + n), music: n < 3 ? 1 : 2, mice: n < 3 ? 3 : n < 5 ? 4 : 5, clock: Math.min(4, 1 + n), save: Math.max(4, 12 - 2 * n), latch: Math.max(6, 17 - 2 * n),
    swing: Math.max(1.3, 2.15 - 0.15 * n), slip: n < 3 ? 0 : Math.max(12, 36 - 6 * n), backs: n < 3 ? 1 : 2, hold: n < 5 ? 3 : 2});
  t.night = g => { const v = g.lv = t.level(g.nights); [v.keys, 3, v.music, v.mice, v.clock].forEach((k, i) => t.jobs[i].need = k); if (t.pend) t.pend.period = v.swing; g.done = 0; if (g.nights > 1) g.say('NIGHT ' + g.nights); g.did = [0, 0, 0, 0, 0]; g.levs = [0, 0, 0]; g.hour = 7; g.mid = 0; g.strokes = 0; t.ask(g, 0) };
  t.job = (g, i, n) => { if (g.mid) return t.stroke(g); const j = t.jobs[i]; if (g.did[i] >= j.need) return; g.did[i]++; if (g.did[i] < j.need) return;
    // an hour done is an hour handed back: one turn back
    t.pts(g, 10000); g.hour++; if (++g.done % g.lv.backs === 0) g.back = Math.min(g.lv.hold, g.back + 1); g.emit('job', i); g.bird = 1; g.birdt = g.t + 20; g.set('bird', true); g.emit('cuckoo'); const left = open(g);
    if (left.length) { g.say(g.hour + " O'CLOCK. TIME BACK"); if (g.ask === i) t.ask(g, left[0]) } else { g.midlen = Math.max(25, LAST + 5 - 5 * g.nights); g.mid = g.t + g.midlen; g.hour = 12; g.want = 0; g.say('MIDNIGHT! STRIKE IT'); g.emit('midnight') } };
  t.stroke = g => { if (g.t - (g.strt || -9) < 0.4) return; g.strt = g.t; g.strokes++; t.pts(g, 5000); g.emit('stroke', g.strokes); if (g.strokes >= 12) { t.pts(g, 100000); g.nights = (g.nights || 1) + 1; g.emit('runs'); t.night(g); g.back = g.lv.hold; g.say('THE TOWER RUNS! NIGHT ' + g.nights) } };
  // THE CATCH: a sprung cup with a little dial. Armed, it holds what falls in where you can see it; a ball
  // save springs it back up the lane, a turn back spins the dial's hand the wrong way and then time goes with it.
  t.armed = g => !g.saved && g.t - g.up < g.lv.save ? 'save' : g.back > 0 ? 'back' : null;
  t.catch = g => { const how = t.armed(g); if (!how) return; g.b.x = 22; g.b.y = 606 * A; g.b.vx = g.b.vy = 0; g.well = how; g.wellt = g.t; g.emit('caught', how); g.say(how === 'save' ? 'CAUGHT!' : 'TIME TURNS BACK');
    g.hold(how === 'save' ? 0.55 : 0.9, q => { q.well = null; q.wellt = q.t; if (how === 'save') { q.saved = true; q.free(22, 602, 0, -520); q.emit('spring') } else { q.back--; q.emit('turnback'); q.rewind(4.5) } }) };
  t.init = g => { g.well = null; g.wellt = -9; g.traps = 0; g.mice = [1, 1, 1]; g.latch = 0; g.loop = 0; g.dest = 0; g.nights = 1; t.night(g); t.show(g) };
  t.show = g => { for (let i = 0; i < 3; i++) g.set('mouse' + i, !!g.mice[i]); g.set('latch', g.t < g.latch) };
  t.more = g => { if (g.latch && g.t > g.latch) { g.latch = 0; t.show(g) } if (g.miceback && g.t > g.miceback) { g.miceback = 0; g.mice = [1, 1, 1]; t.show(g); g.emit('mice') }
    if (g.mid && (g.b.st === 'wait' || g.b.st === 'hold')) g.mid += 1 / 140;                          // midnight waits while the ball does
    if (g.mid && g.t > g.mid) { g.say('MISSED IT. AGAIN'); g.emit('missed'); t.night(g) }
    if (g.lv.slip && g.dest && g.t - g.levt > g.lv.slip) { g.dest = 0; g.levt = g.t; g.levn = 0; g.say('THE SIGNAL SLIPS'); g.emit('points', 0) }
    if (g.b.st !== 'rail') g.points = g.dest ? 1 : 0;                                                  // the levers hold the points; a flip throws them only under a riding ball
    t.rails.left.traps[0].open = !g.song && g.dest === 0; t.rails.right.traps[0].open = g.dest === 1 };
  t.rule = (g, id, n) => { const b = g.b;
    if (id === 'key') t.job(g, 0);
    if (id === 'bird') { t.pts(g, 10000); g.birds++; g.bird = 0; g.set('bird', false); g.saved = false; g.up = g.t + 5; g.say('THE CATCH IS SET'); return }   // the cuckoo arms the ball save again, for fifteen seconds
    if (t.shared(g, id, n)) return;
    if (id === 'lever') { t.pts(g, 500); g.dest = n; g.levt = g.t; g.levn = n; g.say('RAIL: ' + ['MUSIC BOX', 'THE OWL', 'THE CLOCK'][n]); g.emit('points', n); if (g.mid) t.stroke(g); else if (!g.levs[n]) { g.levs[n] = 1; t.job(g, 1) } }
    else if (id === 'owl') { if (g.t - (g.patt || -9) < 0.6) return; g.patt = g.t; t.pts(g, 250); g.emit('hoot'); if (!g.mid) { const left = open(g); t.ask(g, left[(left.indexOf(g.ask) + 1) % left.length]); g.say('SHE THINKS AGAIN') } }
    else if (id === 'well') { if (b.vy > 0) t.catch(g) }
    else if (id === 'ramp') { if (b.vy < -120) { t.pts(g, 1000); if (g.mid) t.stroke(g); g.emit('rail'); g.board('up', 2, -b.vy) } }
    else if (id === 'box') { if (g.mid) t.stroke(g); else if (!g.song) t.grab(g); else t.pts(g, 50) }
    else if (id === 'trap') { t.pts(g, 1500); if (n === 'box') t.grab(g); else { g.loopt = g.t; g.say('BACK TO HER CLAW') } }
    else if (id === 'vane') { if (Math.abs(b.vy) > 80) { t.pts(g, 200); g.vane = g.t; g.emit('whirl') } }
    else if (id === 'clock') { if (b.y > 94 * A + 52) { t.pts(g, 500 * g.hour); g.emit('strike', g.hour); t.job(g, 4); if (g.did[4] < 2 && !g.mid) g.say('IT TICKS. AGAIN') } }
    else if (id === 'board') { if (g.t - (g.mouset || -9) > 0.3) { const y = b.y / A, up = [0, 1, 2].filter(i => g.mice[i]).sort((i, j) => Math.abs(175 + 22 * i - y) - Math.abs(175 + 22 * j - y)); if (up.length) t.rule(g, 'mouse' + up[0], up[0]) } }
    else if (id === 'run') { const up = [0, 1, 2].filter(i => g.mice[i]); t.pts(g, 2000); g.say('UNDER THE MACHINE'); g.emit('under'); if (g.mid) t.stroke(g); if (up.length) t.rule(g, 'mouse' + up[0], up[0]); g.carry(t.under, 1.1, q => { q.free(20, 178, 20, 0); q.emit('popup') }, 'under') }
    else if (id.startsWith('mouse')) { g.mouset = g.t; g.mice[n] = 0; g.gone = g.gone || [-9, -9, -9]; g.gone[n] = g.t; t.pts(g, 1000); g.emit('squeak', n); g.say('SHE HAS A MOUSE'); t.job(g, 3); if (!g.mice.some(Boolean)) { t.pts(g, 5000); g.latch = g.t + g.lv.latch; g.miceback = g.t + 20; g.say('THE DROP IS SHUT'); g.emit('latched') } t.show(g) }
    else if (id === 'siding') { if (b.vx < -60 && b.vy < -60) { g.loop = g.t - (g.loopt || -99) < 9 ? Math.min(5, g.loop + 1) : 1; g.loopt = g.t; t.pts(g, 1000 * g.loop); g.say(g.loop > 1 ? 'HUNT X' + g.loop : 'THE SIDING'); g.emit('hunt', g.loop); if (g.mid) t.stroke(g); g.board('siding', 2, Math.hypot(b.vx, b.vy)) } }
    else if (id === 'round') { if (b.vx > 40) { t.pts(g, 2000); g.say('ROUND TO THE OWL'); g.emit('about'); t.job(g, 4) } }
    else if (id === 'up') { t.pts(g, 2000); g.say('ROUND THE CLOCK'); t.job(g, 4) }
    else if (id === 'home') t.pts(g, 1000) };
  return t }

function overwound(B) {
  const t = new B('overwound', 640); t.title = 'OVERWOUND'; t.home = [160, 566];
  // a broad square tower room; the clock is let into the floor at the top left
  t.line([[8, 636], [8, 40], [22, 18], [46, 8], [288, 8], [306, 20], [312, 44], [312, 636]], {r: 2});
  for (let k = 0; k < 12; k++) { const a = (k * 30 - 90) * Math.PI / 180, x = 88 + 50 * Math.cos(a), y = 92 + 50 * Math.sin(a) / A; t.zone('num', x - 9, y - 7.5, x + 9, y + 7.5, {n: k || 12}) }
  // three wheels under the roof that throw the ball about
  t.disc(186, 54, 17, {mat: 'metal', spin: 230, kick: 70, min: 30, n: 0}).disc(238, 80, 17, {mat: 'metal', spin: -230, kick: 70, min: 30, n: 1}).disc(188, 116, 17, {mat: 'metal', spin: 230, kick: 70, min: 30, n: 2});
  t.line([[312, 96], [286, 100], [286, 134], [312, 140]], {r: 2}).disc(268, 118, 9, {id: 'bird', on: false, kick: 120});
  // the owl on the left, her claw below her
  t.line([[8, 230], [40, 242], [46, 268], [42, 314], [8, 338]], {r: 2});
  t.guide([[8, 350]], [22, 368]); t.flip([22, 368], [62, 386], 1, 'claw');
  // the music box on the right, tilted the other way, its drawer facing the claw
  t.line([[276, 268], [204, 248], [194, 294]], {r: 2, id: 'box'}).line([[194, 294], [266, 316], [276, 268]], {r: 2});
  t.zone('spin', 282, 290, 310, 300);
  for (let i = 0; i < 3; i++) t.line([[310, 344 + 20 * i], [310, 356 + 20 * i]], {r: 4, id: 'key', n: i});
  // THE MILL: two great wheels, turning in and up
  t.disc(114, 404, 34, {mat: 'metal', spin: -200, n: 3}).disc(202, 404, 34, {mat: 'metal', spin: 200, n: 4}).zone('mill', 149, 392, 167, 416);
  // the rail: caught at the top of a good throw, and down either side of the tower
  t.zone('catch', 140, 168, 176, 178);
  const down = {back: g => { g.leave(1); g.emit('rollback') }};
  t.rail('left', [[158, 172], [150, 156], [128, 150], [96, 152], [40, 158], [22, 172], [18, 200], [18, 420], [22, 470], [40, 506]], {...down, end: g => { g.leave(.5); g.emit('home') }});
  t.rail('right', [[158, 172], [166, 156], [190, 150], [236, 156], [262, 180], [272, 208], [298, 224], [303, 250], [303, 430], [296, 476], [276, 504]], {...down, end: g => { g.leave(.5); g.emit('home') }});
  t.trap('left', 18, 214, 'claw').trap('right', 254, 172, 'box');
  // the foot of the tower
  t.guide([[8, 470], [18, 506], [44, 548]], [110, 594]);
  t.guide([[284, 510], [284, 552]], [210, 594]);
  t.disc(238, 518, 16, {mat: 'metal', spin: -190, kick: 60, min: 40, n: 5}).disc(66, 474, 14, {mat: 'metal', spin: 190, kick: 60, min: 40, n: 6});
  for (let i = 0; i < 3; i++) t.line([[10, 408 + 18 * i], [10, 418 + 18 * i]], {r: 4, id: 'key', n: 3 + i});
  t.disc(160, 622, 4, {id: 'pawl', on: false, mat: 'metal', kick: 160, min: 0});
  t.flip([110, 594], [147, 612], 1, 'left').flip([210, 594], [173, 612], 2, 'right');
  t.displays.push([176, 192], [96, 456]);
  t.trace = [[160, 566], [160, 420]];
  common(t);
  const mill = g => { const b = g.b; b.vx *= .15; b.vx += 60 * (g.rnd() - .5); b.vy = -(430 + 26 * g.wind); b.y = 398 * A; g.emit('throw', g.wind); t.pts(g, 300 * (1 + g.wind)); g.wind = Math.min(12, g.wind + 1); if (g.wind >= 12 && !g.over12) { g.over12 = g.t + 20; g.gear = 2; g.say('OVERWOUND!'); g.emit('overwound') } };
  t.launch = (g, p) => { g.wind = Math.round(p * 8); g.carry(t.trace, 0.5, q => { q.free(158, 400, 0, 0); mill(q) }, 'launch') };
  t.spit = g => g.free(176, 276, -130, 20);
  t.more = g => { t.rails.left.traps[0].open = g.want === 0; t.rails.right.traps[0].open = !g.song && g.want === 1; if (g.over12 && g.t > g.over12) { g.over12 = 0; g.gear = 1; g.wind = 0; g.say('RUN DOWN') } g.set('pawl', !!g.over12 || g.b.y < 0) };
  t.rule = (g, id, n) => { const b = g.b;
    if (t.shared(g, id, n)) return;
    if (id === 'mill') mill(g);
    else if (id === 'catch') { if (b.vy < -90) { t.pts(g, 1000); g.emit('rail'); t.wish(g, 2); g.board(g.points ? 'right' : 'left', 2, Math.max(150, -b.vy)) } }
    else if (id === 'box') { if (!g.song) t.grab(g); else t.pts(g, 50) }
    else if (id === 'trap') { if (n === 'box') t.grab(g); else { t.pts(g, 1500); g.say('TRAPDOOR') } }
    else if (id === 'num') { g.nums = g.nums || {}; if (!g.nums[n]) { g.nums[n] = 1; t.pts(g, 500); g.hour = Object.keys(g.nums).length; g.emit('strike', n); if (g.hour % 4 === 0) t.wish(g, 0); if (g.hour === 12) { t.pts(g, 50000); g.nums = {}; g.hour = 0; g.say('TWELVE!') } } }
    else if (id === 'home') t.pts(g, 1000) };
  return t }

const api = {escapement, overwound, SONGS};
if (typeof module !== 'undefined') module.exports = api; else root.TTABLES = api;
})(typeof window !== 'undefined' ? window : globalThis);
