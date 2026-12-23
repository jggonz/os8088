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
  t.wish = (g, k) => { if (k !== g.want) return; pts(g, 5000); g.done++; g.say('SHE IS PLEASED'); g.emit('wish', k); g.want = (g.want + 1) % 3; if (g.done % 3 === 0) { g.bird = 1; g.birdt = g.t + 20; g.set('bird', true); g.emit('cuckoo'); g.say('CUCKOO!') } };
  t.grab = g => { g.pick = (g.pick + 1) % 3; g.emit('grab'); g.say(SONGS[g.pick]); t.wish(g, 1); g.hold(2.4, q => { q.song = 1 + q.pick; q.songt = q.t + 30; q.emit('song', q.pick); q.say(SONGS[q.pick]); t.spit(q) }) };
  t.tick = (g, edge, keys) => {
    if (g.t - (g.msgt || 0) > 2.4) g.msg = '';
    const b = g.b;
    if (b.st === 'wait') { if (keys) { g.pull = Math.min(1, g.pull + 1 / 140 / 0.9); g.pulled = true } else if (g.pulled) { g.pulled = false; g.up = g.t; g.emit('launch'); t.launch(g, g.pull); g.pull = 0 } }
    if (b.st === 'hold' && edge & 3 && g.ev.length === 0) { g.pick = (g.pick + (edge & 1 ? 2 : 1)) % 3; g.say(SONGS[g.pick]); g.emit('pick', g.pick) }
    if (edge & 1) g.points = 0; if (edge & 2) g.points = 1;                                            // THE POINTS: your flips throw them
    if (g.song && g.t > g.songt) { g.song = 0; g.emit('songend') }
    if (g.bird && g.t > g.birdt) { g.bird = 0; g.set('bird', false) }
    t.more?.(g, edge, keys) };
  t.shared = (g, id, n) => {
    if (id === 'drain') { if (!g.saved && g.t - g.up < 10) { t.serve(g); g.saved = true; g.say('BALL SAVED'); g.emit('saved'); return true } if (g.back > 0) { g.back--; g.say('TIME TURNS BACK'); g.emit('turnback'); g.rewind(4.5); return true } g.emit('lost'); if (++g.ballno > 3) { g.over = true; g.b.st = 'over'; g.say('GAME OVER') } else { g.back = Math.max(g.back, 0); t.serve(g) } return true }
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
  t.disc(66, 162, 12, {kick: 150, id: 'cup', n: 0}).disc(110, 146, 12, {kick: 150, id: 'cup', n: 1}).disc(104, 194, 12, {kick: 150, id: 'cup', n: 2});
  // the music box, tilted; its drawer faces the owl's claw
  t.line([[42, 266], [114, 246], [124, 292]], {r: 2, id: 'box'}).line([[124, 292], [52, 314], [42, 266]], {r: 2});
  t.zone('spin', 10, 280, 38, 290);
  for (let i = 0; i < 3; i++) t.line([[10, 352 + 20 * i], [10, 364 + 20 * i]], {r: 4, id: 'key', n: i});
  // the owl's niche on the right and her claw
  t.line([[312, 238], [290, 250], [284, 276], [288, 322], [312, 340]], {r: 2});
  t.line([[312, 340], [312, 442]], {r: 2}).guide([[312, 354]], [298, 372]); t.flip([298, 372], [265, 399], 2, 'claw');
  // WHAT SHE HUNTS: three clockwork mice in a skirting board across from her
  t.line([[152, 162], [152, 222]], {r: 2}); for (let i = 0; i < 3; i++) t.line([[156, 167 + 20 * i], [156, 179 + 20 * i]], {r: 3, id: 'mouse' + i, n: i});
  t.zone('siding', 190, 302, 214, 326);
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
  t.line([[8, 436], [24, 449], [8, 462]], {r: 2}).guide([[36, 496], [36, 552]], [110, 594]);
  t.line([[8, 478], [36, 496]], {r: 2, id: 'latch', on: false});
  t.guide([[312, 440], [308, 478], [294, 516], [262, 556]], [210, 594]);
  t.flip([110, 594], [147, 612], 1, 'left').flip([210, 594], [173, 612], 2, 'right');
  t.displays.push([8, 8], [104, 440]);
  t.trace = [[304, 600], [308, 430], [308, 250], [304, 150], [304, 96], [294, 56], [270, 30], [238, 20]];
  common(t);
  t.launch = (g, p) => g.carry(t.trace, 0.9, q => q.free(232, 24, -90 - 330 * p, 20), 'launch');
  t.spit = g => g.free(140, 276, 130, 20);
  t.init = g => { g.traps = 0; g.mice = [1, 1, 1]; g.latch = 0; g.loop = 0; t.show(g) };
  t.show = g => { for (let i = 0; i < 3; i++) g.set('mouse' + i, !!g.mice[i]); g.set('latch', g.t < g.latch) };
  t.more = g => { if (g.latch && g.t > g.latch) { g.latch = 0; t.show(g) } if (g.miceback && g.t > g.miceback) { g.miceback = 0; g.mice = [1, 1, 1]; t.show(g); g.emit('mice') }
    const L = t.rails.left.traps[0], Q = t.rails.right.traps[0]; L.open = !g.song && g.want === 1; Q.open = g.want !== 0 };
  t.rule = (g, id, n) => { const b = g.b;
    if (t.shared(g, id, n)) return;
    if (id === 'ramp') { if (b.vy < -120) { t.pts(g, 1000); g.emit('rail'); t.wish(g, 2); g.board('up', 2, -b.vy) } }
    else if (id === 'box') { if (!g.song) t.grab(g); else t.pts(g, 50) }
    else if (id === 'trap') { if (n === 'box') t.grab(g); else { g.traps++; t.pts(g, 1500); g.loopt = g.t; g.say('BACK TO HER CLAW') } }
    else if (id === 'clock') { if (b.y > 94 * A + 52) { g.hour = g.hour % 12 + 1; t.pts(g, 2000 * g.hour); g.say(g.hour + " O'CLOCK"); g.emit('strike', g.hour); t.wish(g, 0) } }
    else if (id.startsWith('mouse')) { g.mice[n] = 0; t.pts(g, 1000); g.emit('squeak', n); if (!g.mice.some(Boolean)) { t.pts(g, 5000); g.latch = g.t + 30; g.miceback = g.t + 12; g.say('THE DROP IS SHUT'); g.emit('latched') } else g.say('SHE HAS A MOUSE'); t.show(g) }
    else if (id === 'siding') { if (b.vx < -60 && b.vy < -60) { g.loop = g.t - (g.loopt || -99) < 9 ? Math.min(5, g.loop + 1) : 1; g.loopt = g.t; t.pts(g, 1000 * g.loop); g.say(g.loop > 1 ? 'HUNT X' + g.loop : 'THE SIDING'); g.emit('hunt', g.loop); g.board('siding', 2, Math.hypot(b.vx, b.vy)) } }
    else if (id === 'up') { g.traps++; t.pts(g, 2000); g.say('ROUND THE CLOCK') }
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
