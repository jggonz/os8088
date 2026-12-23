// The two layouts, version 2, as data and rules for engine.js. World pixels and lines.
(function (root) {
const slots = [24, 56, 88, 120, 152], cards = ['VIDEO', 'SOUND', 'MEMORY', 'DISK', 'TURBO'];

function k640(B) {
  const t = new B('k640', 600);
  t.title = '640K';
  // the case: no arch, no orbits, no plunger lane
  t.line([[8, 596], [8, 8], [312, 8], [312, 446]], {r: 2});
  // THE CARD CAGE: five slots between six cards, the bus above them
  for (const x of [40, 72, 104, 136, 168]) t.line([[x, 46], [x, 128]], {r: 3});
  t.line([[168, 44], [312, 40]], {r: 2});
  slots.forEach((x, i) => t.zone('slot', x - 12, 78, x + 12, 84, {n: i}));
  t.zone('bus', 10, 10, 166, 38);
  t.displays.push([176, 54], [96, 412]);
  // the fan and its wind; two capacitors in the draught
  t.line([[312, 112], [286, 126], [280, 142], [286, 158], [312, 168]], {r: 2, id: 'fan'});
  t.wind('fan', 176, 104, 276, 232, -170, 0);
  t.disc(222, 142, 12, {kick: 190, id: 'cap', n: 0}).disc(258, 184, 12, {kick: 190, id: 'cap', n: 1}).disc(204, 196, 12, {kick: 190, id: 'cap', n: 2});
  // tier one: the memory's roof rolls the ball to the first flipper
  t.guide([[8, 194]], [110, 226]);
  t.flip([110, 226], [147, 244], 1, 'upper');
  t.line([[100, 234], [156, 262], [156, 338]], {r: 2});
  // MEMORY: three banks of eight chips, 16K each, and room behind them to rattle in
  for (let r = 0; r < 3; r++) for (let c = 0; c < 8; c++) { const x = 20 + 17 * c, y = 278 + 16 * r; t.line([[x - 5, y], [x + 5, y]], {r: 3.4, id: 'chip' + (r * 8 + c), n: r * 8 + c, soft: true}) }
  // THE PROCESSOR: a captive ball in its middle, knocked up past the instructions
  t.line([[230, 346], [204, 346], [204, 266], [241, 250], [278, 266], [278, 346], [252, 346], [252, 262], [230, 262]], {closed: true, r: 2});
  t.captive('pc', 241, 345, 272);
  // tier two: the right-hand flipper, under its own return lane
  t.guide([[312, 388]], [300, 400]);
  t.flip([300, 400], [263, 418], 2, 'middle');
  // the speaker lies flat in the floor until a SOUND card is fitted; then it kicks
  t.disc(48, 350, 17, {id: 'speaker', on: false, kick: 260, min: 5});
  // DRIVE A: shut until a DISK card is fitted
  t.line([[8, 376], [40, 386]], {r: 2}).line([[8, 424], [40, 426], [8, 452]], {r: 2});   // its foot a wedge: the switch's kick is turned out onto the table
  t.line([[40, 386], [40, 426]], {r: 2, id: 'drivedoor'});
  t.zone('drive', 8, 386, 26, 423);
  // the bug, walking
  t.mover('bug', [[88, 372], [106, 386], [130, 384], [152, 376], [176, 384], [198, 398], [212, 398], [186, 402], [160, 396], [134, 402], [106, 402]], 0.5, 8);
  // the bottom: a slingshot and two lanes on the left, one long slide on the right
  t.line([[62, 470], [62, 504], [96, 516]], {r: 2, mat: 'rubber'}).line([[62, 470], [96, 516]], {r: 2, mat: 'rubber', kick: 230, min: 70, id: 'sling'});
  t.guide([[39, 456], [39, 518]], [110, 548]);
  t.zone('switch', 10, 520, 37, 532);
  t.guide([[312, 446], [304, 480], [286, 506], [256, 526]], [210, 548]);
  t.zone('slide', 280, 470, 312, 490);
  t.flip([110, 548], [147, 566], 1, 'left').flip([210, 548], [173, 566], 2, 'right');

  t.start = g => { g.chips = 24; g.disks = 0; g.fit = [0, 0, 0, 0, 0]; g.want = 0; g.need = {}; g.turbo = false; g.heat = 0; serve(g) };
  function serve(g) { g.kick = 1; g.onbus = null; g.b.st = 'wait'; g.b.x = 160; g.b.y = 560 * 1.2; g.say('PRESS ANY KEY'); if (g.turbo) turbo(g) }
  function turbo(g) { g.turbo = !g.turbo; g.speed = g.turbo ? 1.3 : 1; g.say(g.turbo ? 'TURBO: DOUBLE' : 'TURBO OFF') }
  const pts = (g, n) => g.add(n * (g.turbo ? 2 : 1) * (1 + g.fit[0]));
  t.trace = [[160, 564], [160, 480], [236, 440], [236, 430], [250, 424], [306, 370], [306, 44], [300, 24]];
  t.load = [[16, 404], [4, 396], [4, 30], [24, 24]];
  function ride(g, x, d) { g.b.st = 'bus'; g.b.x = x; g.b.y = 24 * 1.2; g.onbus = {d, laps: 0} }
  t.tick = (g, edge, keys) => {
    const b = g.b;
    if (g.t - (g.msgt || 0) > 2.2) g.msg = '';
    if (b.st === 'wait' && edge) { g.emit('launch'); g.carry(t.trace, 1.3, q => ride(q, 300, -1), 'launch') }
    else if (b.st === 'bus') { const o = g.onbus; b.x += o.d * 120 / 140; if (b.x < 24) { o.d = 1; o.laps++ } if (o.d > 0 && b.x > 152) { o.d = -1; o.laps++ }
      if (b.x <= 158 && (edge & 3 || o.laps > 4)) { let i = 0; slots.forEach((x, k) => { if (Math.abs(x - b.x) < Math.abs(slots[i] - b.x)) i = k }); g.free(slots[i], 40, 0, 60); g.busy = g.t; fit(g, i, true) } }
    if (edge & 4 && (b.st === 'bus' || b.st === 'free')) { if (g.fit[4]) turbo(g); else g.say('NO TURBO CARD') }
    g.heat = Math.min(1, Math.max(0, g.heat + (g.turbo ? 1 / 25 : -1 / 12) / 140));
    if (g.heat >= 1 && g.turbo) { turbo(g); g.say('OVERHEATED'); g.emit('hot') } };
  function fit(g, i, bus) { const lit = i === g.want; pts(g, (lit ? 5000 : 1000) * (bus ? 1 : 2));
    if (g.fit[i] < 3) { g.fit[i]++; g.emit('card', i); g.say(cards[i] + ' CARD ' + g.fit[i]) } else g.say(cards[i] + ' OK');
    if (i === 1) g.set('speaker', true); if (i === 3) g.set('drivedoor', false);
    if (lit) for (let k = 1; k <= 5; k++) { const c = (i + k * 2) % 5; g.want = c; if (g.fit[c] < 3) break } }
  t.rule = (g, id, n) => {
    const b = g.b;
    if (id === 'slot') { if (b.vy < 0) { const i = slots.findIndex(x => Math.abs(x - b.x) < 14); fit(g, i, false) } }
    else if (id === 'bus') { if (b.vy < 0 || !g.busy || g.t - g.busy > 0.6) { pts(g, 1000); g.emit('ride'); ride(g, b.x, b.x > 90 ? -1 : 1); g.say('ON THE BUS') } }
    else if (id === 'cap') pts(g, 100);
    else if (id === 'speaker') pts(g, 300 * g.fit[1]);
    else if (id === 'drivedoor') { pts(g, 100); g.say('NEEDS A DISK CARD') }
    else if (id.startsWith('chip')) { g.set(id, false); g.chips--; pts(g, 500); g.emit('mem', n); g.say(640 - g.chips * 16 + 'K OK'); if (g.chips % 8 === 0) fit(g, g.want, true); if (!g.chips) { pts(g, 64000); g.say('640K OK'); g.emit('full'); for (let i = 0; i < 24; i++) g.set('chip' + i, true); g.chips = 24 } }
    else if (id === 'pc') { const k = Math.min(4, n * 5 | 0); pts(g, [100, 500, 2000, 8000, 20000][k]); g.say(['NOP', 'ADD', 'MUL', 'JMP', 'HLT'][k]); g.emit('op', k); if (k === 3) g.jump = g.t }
    else if (id === 'drive') { pts(g, 3000); g.disks = g.disks % 3 + 1; g.say('READING DISK ' + g.disks); g.hold(0.9, q => { q.emit('load'); q.say('LOADED TO THE BUS'); q.carry(t.load, 0.9, z => ride(z, 24, 1), 'load') }) }
    else if (id === 'bug') { pts(g, 4000); g.say('DEBUGGED') }
    else if (id === 'switch') { if (g.kick) { g.kick = 0; g.say('BIG RED SWITCH'); g.hold(0.3, q => q.free(24, 512, 10, -700)) } }
    else if (id === 'drain') { g.emit('lost'); if (++g.ballno > 3) { g.over = true; b.st = 'over'; g.say('GAME OVER') } else serve(g) } };
  return t }

function nocarrier(B) {
  const t = new B('nocarrier', 700);
  t.title = 'NO CARRIER';
  t.line([[8, 556], [8, 40], [22, 18], [46, 8], [274, 8], [298, 18], [312, 40], [312, 696]], {r: 2});
  // THE BOARD: a small whole table. A tower to loop round, three doors, four callers, one @
  t.line([[146, 74], [160, 58], [174, 74], [174, 128], [146, 128]], {closed: true, r: 2});
  t.zone('door', 150, 131, 170, 142, {n: 1});
  t.line([[8, 104], [28, 110]], {r: 2}).line([[8, 140], [30, 140]], {r: 2}).zone('files', 8, 111, 22, 139);
  t.line([[312, 104], [292, 110]], {r: 2}).line([[312, 140], [290, 140]], {r: 2}).zone('chat', 298, 111, 312, 139);
  t.disc(76, 60, 13, {kick: 200, id: 'caller', n: 0}).disc(244, 60, 13, {kick: 200, id: 'caller', n: 1}).disc(104, 104, 13, {kick: 200, id: 'caller', n: 2}).disc(216, 104, 13, {kick: 200, id: 'caller', n: 3});
  t.zone('loopL', 100, 10, 146, 56).zone('loopR', 174, 10, 220, 56);
  t.mover('at', [70, 94, 118, 142, 166, 190, 214, 238, 214, 190, 166, 142, 118, 94].map(x => [x, 162]), 0.4, 7);
  t.guide([[8, 172]], [100, 208]).guide([[312, 172]], [220, 208]);
  t.flip([100, 208], [137, 226], 1, 'city L').flip([220, 208], [183, 226], 2, 'city R');
  t.zone('fall', 120, 236, 200, 246);
  t.displays.push([96, 248], [96, 584]);
  // THE TOWN, from the side: you fall down it, roof to roof
  t.line([[8, 318], [84, 354], [76, 374], [8, 382]], {r: 2, id: 'roof', n: 0});
  t.line([[244, 330], [280, 358], [274, 382], [214, 382], [208, 358]], {closed: true, r: 2, id: 'roof', n: 1});
  t.line([[150, 372], [194, 402], [186, 424], [114, 424], [106, 402]], {closed: true, r: 2, id: 'roof', n: 2});
  t.disc(116, 326, 3, {id: 'bird', n: 0}).disc(156, 334, 3, {id: 'bird', n: 1}).disc(190, 320, 3, {id: 'bird', n: 2});
  t.line([[11, 404], [11, 430]], {r: 2.5, id: 'trunk'});
  t.guide([[312, 432]], [302, 444]);
  t.flip([302, 444], [265, 462], 2, 'town');
  // THE BEDROOM: the dial, the modem on the left wall, the door on the right
  t.dial = {x: 88, y: 524 * 1.2, r: 34};
  t.zone('dial', 66, 508, 110, 540);
  t.line([[212, 508], [240, 494], [270, 506], [270, 532]], {r: 2}).zone('modem', 238, 508, 268, 526);
  t.disc(14, 512, 10, {mat: 'metal', id: 'cat'});
  t.guide([[8, 556], [16, 584], [36, 608], [64, 626]], [108, 650]);
  t.line([[258, 572], [258, 606], [224, 618]], {r: 2, mat: 'rubber'}).line([[258, 572], [224, 618]], {r: 2, mat: 'rubber', kick: 230, min: 70, id: 'sling'});
  t.guide([[281, 558], [281, 620]], [212, 650]);
  t.line([[312, 542], [281, 557]], {r: 2, id: 'gate'});
  t.disc(160, 684, 6, {id: 'post', on: false});
  t.flip([108, 650], [145, 668], 1, 'left').flip([212, 650], [175, 668], 2, 'right');
  t.wire = [[254, 516], [254, 480], [298, 470], [298, 300], [306, 240], [306, 180], [306, 126]];

  t.start = g => { g.num = ''; g.online = false; g.noise = 0; g.blocks = 0; g.cat = 0; g.birds = 0; serve(g) };
  const X = g => g.online ? 3 : 1;
  const pts = (g, n) => g.add(n * X(g));
  function serve(g) { g.online = g.limp = false; g.b.st = 'wait'; g.b.x = t.dial.x; g.b.y = t.dial.y; g.spin = 0; g.say('PICK UP THE PHONE') }
  function dial(g, d, serve) { g.digit = d; g.spin = 0.45 + (d || 10) * 0.07; g.emit('digit', d); if (g.num.length > 2) g.num = ''; g.num += d; pts(g, 500); g.say(ready(g) ? 'HIT THE MODEM' : 'DIAL ' + g.num);
    g.hold(g.spin, q => { q.dialed = q.t; q.free(112, 548, 40 + 130 * q.rnd(), serve ? 40 : 90) }) }
  const ready = g => g.num.length > (g.redial ? 0 : 2);
  function connect(g) { g.num = ''; g.redial = true; g.emit('connect'); g.say('CONNECT 2400'); g.carry(t.wire, 1.5, q => { q.online = true; q.say('ONLINE X3'); q.free(290, 126, -260, -60) }, 'wire') }
  function noise(g, n) { const was = g.noise; g.noise = Math.min(1, g.noise + n); if (g.noise >= 1 && was < 1) { g.set('gate', false); g.emit('mom'); if (g.online) { g.limp = true; g.say('MOM PICKED UP') } else g.say('MOM IS UP') } }
  t.tick = (g, edge) => {
    const b = g.b; if (g.t - (g.msgt || 0) > 2.2) g.msg = '';
    if (b.st === 'wait' && edge) dial(g, Math.floor(g.t * 7) % 10, true);
    if (b.st === 'free') { if (g.online) noise(g, 1 / 32 / 140); else if (g.noise < 1) g.noise = Math.max(0, g.noise - 0.008 / 140) }
    for (const f of t.flips) if (f.name.startsWith('city')) f.key = g.limp ? 0 : f.name.endsWith('L') ? 1 : 2;
    if (g.cat > 0) { g.cat -= 1 / 140; if (g.cat <= 0) g.set('post', false) } };
  t.rule = (g, id, n) => {
    const b = g.b;
    if (id === 'dial') { if (!g.dialed || g.t - g.dialed > 0.7) dial(g, ((Math.atan2(b.y - t.dial.y, b.x - t.dial.x) / Math.PI * 5 + 10 + g.t * 3) | 0) % 10) }
    else if (id === 'modem') { if (ready(g)) { g.noise = 0; g.set('gate', true); connect(g) } else { pts(g, 300); g.say('DIAL FIRST'); g.hold(0.5, q => q.free(238, 534, -150, 80)) } }
    else if (id === 'trunk') { if (g.lostat && g.t - g.lostat < 12) { g.lostat = 0; pts(g, 10000); connect(g); g.say('LINE RESTORED') } else pts(g, 1000) }
    else if (id === 'fall') { if (g.online && b.vy > 0) { g.online = g.limp = false; g.lostat = g.t; g.say('NO CARRIER'); g.emit('nocarrier') } }
    else if (id === 'files' || id === 'chat' || id === 'door') { g.blocks++; pts(g, 2000); g.say(id === 'files' ? 'BLOCK ' + g.blocks : id === 'chat' ? 'RAVEN: hi' : 'DOOR GAME'); const p = {files: [30, 126, 240, -30], chat: [290, 126, -240, -30], door: [160, 146, 90, 120]}[id]; g.hold(0.7, q => q.free(...p)) }
    else if (id === 'loopL' || id === 'loopR') { if (g.lp && g.lp[0] !== id && g.t - g.lp[1] < 0.6) { pts(g, 1500); g.loops = g.t - (g.lt || -9) < 5 ? g.loops + 1 : 1; g.lt = g.t; g.say('LOOP ' + g.loops); g.emit('loop'); g.lp = null } else g.lp = [id, g.t] }
    else if (id === 'caller') pts(g, 200);
    else if (id === 'at') { pts(g, 4000); g.say('GOT THE @') }
    else if (id === 'roof') { if (b.vy < -20 || g.t - (g.rt || 0) > 0.5) { g.rt = g.t; pts(g, 250); noise(g, 0.06) } }
    else if (id === 'bird') { g.birds++; pts(g, 400) }
    else if (id === 'sling') noise(g, 0.05);
    else if (id === 'cat') { if (g.t - (g.ct || -9) > 1) { g.ct = g.t; g.cat = 14; g.set('post', true); g.say('THE CAT SITS DOWN') } }
    else if (id === 'drain') { g.emit('lost'); g.noise = 0; g.set('gate', true); if (++g.ballno > 3) { g.over = true; b.st = 'over'; g.say('GAME OVER') } else serve(g) } };
  return t }
const api = {k640, nocarrier};
if (typeof module !== 'undefined') module.exports = api; else root.TABLES = api;
})(typeof window !== 'undefined' ? window : globalThis);
