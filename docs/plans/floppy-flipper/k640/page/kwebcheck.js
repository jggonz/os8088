/* ../k640.html, proved in a real browser.
 *
 *     node kwebcheck.js [SHOTDIR] [part...]        parts: same sound play stage phone (all when none is named)
 *
 *   same   the page holds ffsim.js and ksim.js byte for byte, and its own copy of them, on its own table and
 *          constants, replays 24,000 steps of ksim.py (ktrace.py's recorder) at 140, 120 and 100 a second
 *   sound  the page's sequencer plays 150 s of calls as ffmusic.py + kmusic.py do, register for register
 *   play   scripted games, fast: no page error, the ball in the view, every event answered
 *   stage  every clip, program and look put up on purpose, HALT frozen, the clips on a display that is in view
 *   phone  the page 390 wide: no sideways scroll, touch works
 * Exit 1 when anything fails. It writes nothing but SHOTDIR's pictures. */
"use strict";
const fs = require("fs"), os = require("os"), path = require("path"), {execFileSync} = require("child_process");
let pw; try { pw = require("playwright"); } catch { pw = require(path.join(execFileSync("npm", ["root", "-g"]).toString().trim(), "playwright")); }
const UP = path.join(__dirname, ".."), HTML = path.join(UP, "k640.html"), tmp = fs.mkdtempSync(path.join(os.tmpdir(), "kweb-"));
const args = process.argv.slice(2), PARTS = ["same", "sound", "play", "stage", "phone"], want = args.filter(a => PARTS.includes(a)), dir = args.find(a => !PARTS.includes(a));
const on = p => !want.length || want.includes(p), read = p => fs.readFileSync(p, "utf8"), html = read(HTML);
let bad = 0;
const ok = (c, s) => { console.log((c ? "  ok    " : "  FAIL  ") + s); if (!c) bad++; };
const python = src => execFileSync("python3", ["-B", "-c", src], {cwd: UP, maxBuffer: 1 << 28, stdio: ["ignore", "ignore", "inherit"]});

(async () => {
  const browser = await pw.chromium.launch(), errors = [];
  const open = async (o = {}) => {
    const p = await (await browser.newContext(o)).newPage();
    await p.route(/^https?:/, r => r.abort());
    p.on("pageerror", e => errors.push(String(e.stack || e)));
    p.on("console", m => { if (m.type() === "error" && !/ERR_FAILED/.test(m.text())) errors.push(m.text()); });
    await p.goto("file://" + HTML);
    await p.waitForFunction(() => window.k640, null, {timeout: 15000}).catch(e => { throw Error("the page did not start: " + (errors[0] || e)); });
    return p;
  };
  const p = await open({viewport: {width: 1240, height: 1000}, colorScheme: "dark"});
  const shot = async (name, whole, q = p) => {
    if (!dir) return;
    fs.mkdirSync(dir, {recursive: true});
    await q.evaluate(() => { k640.draw(); k640.words(); });
    await q.locator(whole ? "#whole" : "#view").screenshot({path: path.join(dir, name + ".png")});
  };

  if (on("same")) {
    console.log("same");
    ok(html.includes(read(path.join(UP, "ksim.js"))) && html.includes(read(path.join(UP, "../sim/ffsim.js"))), "ksim.js and ffsim.js are in the page, their own bytes");
    const f = path.join(tmp, "trace.json");
    python(`import json,ktrace
out=[]
for n,seed,rate in ((14000,8,140),(5000,382,120),(5000,8,100)):
    S,keys,snaps,ev,kinds=ktrace.record(n,seed,rate)
    out.append(dict(rate=rate,K=S.K,keys=keys,snaps=snaps,events=ev,fields=len(S.snapshot())))
json.dump(out,open(${JSON.stringify(f)},"w"))`);
    for (const a of JSON.parse(read(f))) {
      const r = await p.evaluate(a => {
        const D = k640.game.D, K = D.K[a.rate], S = new K640.KSim(D.table, K, D.TAB);
        const sort = o => JSON.stringify(Object.keys(o).sort().map(k => [k, o[k]]));
        if (sort(K) !== sort(a.K)) return "the page's constants are not ksim.py's";
        for (let t = 0; t < a.keys.length; t++) {
          if (S.state === K640.ST_OVER && !(S.fp[0] | S.fp[1] | S.fp[2] | S.fp[3])) S.reset();
          S.step(a.keys[t]);
          const s = S.snapshot();
          for (let i = 0; i < a.fields; i++) if (s[i] !== a.snaps[t * a.fields + i]) return "step " + t + ", field " + i;
          if (JSON.stringify(S.ev) !== JSON.stringify(a.events[t])) return "step " + t + ", events";
        }
        return "";
      }, a);
      ok(!r, `the page's model is ksim.py's at ${a.rate} steps a second for ${a.keys.length} steps ${r}`);
    }
  }

  if (on("sound")) {
    console.log("sound");
    const f = path.join(tmp, "ref.json");
    execFileSync("python3", ["-B", path.join(__dirname, "ksoundref.py"), f]);
    const r = await p.evaluate(R => {
      const L = K640SoundLib(), d = x => Uint8Array.from(atob(x), c => c.charCodeAt(0)), out = [];
      if (R.snd !== k640.game.D.music.snd) return ["the page's bank is not kmusic.py's"];
      const songs = {}; for (const k in k640.game.D.music.songs) songs[k] = d(k640.game.D.music.songs[k]);
      for (const arm of ["fm", "spk"]) {
        const q = new L.Seq(d(R.snd), arm), chip = new L.Chip(q), {ops, log} = R[arm];
        let k = 0, fail = -1;
        for (let n = 0; n < log.length && fail < 0; n++) {
          for (; k < ops.length && ops[k][0] === n; k++) { const o = ops[k], a = o.slice(2).map(x => typeof x === "string" ? songs[x] : x); if (o[1] === "fx") q.trigger(a[0]); else if (o[1] === "fit") q.fit = a[0]; else q[o[1]](...a); }
          q.frame(17025);
          if (JSON.stringify(arm === "fm" ? chip.frame() : q.spkOut()) !== JSON.stringify(log[n])) fail = n;
        }
        out.push(fail < 0 ? "" : arm + " differs at frame " + fail);
      }
      // and it can be heard: the engine's level over ten seconds of each fitting, on each card
      for (const arm of ["fm", "spk"]) for (let f = 0; f < 4; f++) { const e = new L.Engine(44100, {snd: d(R.snd), songs}); e.op(["arm", arm]); e.op(["fit", f]); e.op(["song", "turnkey"]); const y = new Float32Array(441000); e.render(y); let s = 0, m = 0; for (const v of y) { s += v * v; m = Math.max(m, Math.abs(v)); } out.push([arm, f, +Math.sqrt(s / y.length).toFixed(3), +m.toFixed(2)]); }
      return out;
    }, JSON.parse(read(f)));
    ok(!r[0], "AdLib: 10,500 frames of register writes as the reference's " + r[0]);
    ok(!r[1], "speaker: 10,500 frames of tones as the reference's " + r[1]);
    ok(r.slice(2).every(x => x[2] > 0.02 && x[3] < 0.95), "level and peak by fitting: " + r.slice(2).map(x => x.join(" ")).join(" | "));
    // the tune is the game's: a game played with the engine beside it, and which song is playing against what the model is doing
    const t = await p.evaluate(() => {
      k640.hold(true); const L = K640SoundLib(), g = k640.game, D = g.D.music, d = x => Uint8Array.from(atob(x), c => c.charCodeAt(0)), songs = {}, was = g.sound; for (const k in D.songs) songs[k] = d(D.songs[k]);
      const e = new L.Engine(22050, {snd: d(D.snd), songs}), y = new Float32Array(367), name = s => Object.keys(songs).find(k => songs[k] === s), TUNE = ["turnkey", "kdebug", "kmemtest", "kbench", "krecalc", "ksaver", "kboot"], bad = [], heard = {};
      g.sound = (...m) => e.op(m); k640.start(true); g.bot = new K640Page.Auto(g.S, 11);
      let off = 0, hush = 0, long = 0, n = 0;
      for (; n < 60 * 420; n++) {
        if (n === 3000) for (let i = 0; i < 5; i++) g.setCard(i, 2);
        if (n % 2400 === 2399 && g.S.state === 0) g.program(1 + (n / 2400 | 0) % 5);
        if (g.S.state === K640.ST_OVER && g.overT > 9) { g.reset(140, true); g.bot = new K640Page.Auto(g.S, n); }
        g.run(1 / 60, 0); e.render(y);
        const s = name(e.q.s), w = g.S.state === K640.ST_OVER ? "kattract" : TUNE[g.S.mode]; heard[s] = 1;
        off = e.q.stg || s === w ? 0 : off + 1; if (off === 60 * 4) bad.push(s + " while it should be " + w + " at " + (n / 60 | 0) + " s, mode " + g.S.mode + " state " + g.S.state);
        if (e.q.fit !== g.S.cards[1]) bad.push("fitting " + e.q.fit + " with SOUND at " + g.S.cards[1]);
        let m = 0; for (const v of y) m = Math.max(m, Math.abs(v)); hush = m > 0.004 ? 0 : hush + 1; long = Math.max(long, hush);
      }
      g.sound = was; k640.start(true); return [bad.slice(0, 4), Object.keys(heard), +(long / 60).toFixed(2)];
    });
    ok(!t[0].length, "seven minutes of games with the engine beside them: the tune, or the sting over it, is the state's " + t[0].join("; "));
    ok(t[1].length > 10 && t[2] < 3, `songs heard: ${t[1].join(" ")}; longest silence ${t[2]} s`);
    const live = await p.evaluate(async () => { const m = document.getElementById("mute"), says = [m.textContent]; k640.snd.how || m.click(); says.push(m.textContent); m.click(); says.push(m.textContent); m.click(); says.push(m.textContent); await new Promise(r => setTimeout(r, 900)); return [k640.snd.how, !!k640.snd.send, k640.snd.ctx.state, says.join(" / ")]; });
    ok(live[3] === "Sound starts with the first key / Sound is on / Sound is off / Sound is on", "the button says what is so: " + live[3]);
    ok(live[1], "a button wakes the sound: " + live.join(" "));
  }

  if (on("play")) {
    console.log("play");
    const t0 = Date.now(), tot = {ev: {}, clips: {}, pages: {}, looks: {}, mins: 0, out: 0, worst: 0, games: 0, wide: {}, turns: 0, frames: 0};
    for (const seed of [3, 11, 24, 57, 98, 131]) {
      const r = await p.evaluate(seed => {
        k640.hold(true); k640.start(true);
        const g = k640.game, S = g.S, P = K640Page;
        g.bot = new P.Auto(S, seed); g.seen = {clips: {}, pages: {}, looks: {}, events: {}};
        let out = 0, worst = 0, run = 0, n = 0, dir = 0, moved = -99, turns = 0;
        for (; n < 60 * 240 && S.state !== K640.ST_OVER; n++) {
          const was = g.cam;
          g.run(1 / 60, 0);
          if (n % 3 === 0) g.render();
          const l = P.line(S.y) - g.cam;
          if (S.state === K640.ST_PLAY && (l < 0 || l > 199)) { out++; run++; worst = Math.max(worst, run); } else run = 0;
          const d = Math.sign(g.cam - was); if (d) { if (dir && d !== dir && n - moved < 12) turns++; dir = d; moved = n; }
        }
        for (let i = 0; i < 400; i++) { g.run(1 / 60, 0); if (i % 5 === 0) g.render(); }
        return {seen: g.seen, out, worst, n, wide: g.wide || {}, turns};
      }, seed);
      for (const [a, b] of [["ev", "events"], ["clips", "clips"], ["pages", "pages"], ["looks", "looks"]]) for (const k in r.seen[b]) tot[a][k] = (tot[a][k] || 0) + r.seen[b][k];
      Object.assign(tot.wide, r.wide);
      tot.mins += r.n / 3600; tot.out += r.out; tot.worst = Math.max(tot.worst, r.worst); tot.turns += r.turns; tot.frames += r.n;
    }
    ok(!fs.existsSync(path.join(UP, "out/k640-props.json")) || await p.evaluate(() => k640.game.D.props.length > 15), "the props are in the page");
    ok(!errors.length, `${tot.mins.toFixed(1)} minutes of play in ${((Date.now() - t0) / 1000).toFixed(0)} s, no page error ${errors[0] || ""}`);
    ok(tot.worst <= 3, `the ball was out of the view on ${tot.out} of ${tot.frames} images, ${tot.worst} together at most; the view turned back inside 12 images ${tot.turns} times`);
    ok(!Object.keys(tot.wide).length, "no line of words is wider than the display " + Object.keys(tot.wide));
    console.log("  events  " + Object.entries(tot.ev).map(e => e.join(" ")).join(", "));
    console.log("  clips   " + Object.entries(tot.clips).map(e => e.join(" ")).join(", ") + "\n  looks   " + Object.keys(tot.looks).join(" ") + "\n  pages   " + Object.keys(tot.pages).join(" "));
  }

  if (on("stage")) {
    console.log("stage");
    await p.evaluate(() => {
      k640.hold(true); k640.start(true); const g = k640.game; g.seen = {clips: {}, pages: {}, looks: {}, events: {}};
      window.go = (s, f) => { for (let i = 0; i < s * 60; i++) { g.run(1 / 60, 0); g.render(); if (f && f()) return true; } return false; };
      window.fresh = v => { k640.start(true); g.bot = new K640Page.Auto(g.S, 5); for (let i = 0; i < 5; i++) g.setCard(i, v); };
      // is a display whole in the view whenever a clip has been up for a third of a second?
      window.cut = 0; window.showed = 0; const r = g.render.bind(g);
      g.render = () => { r(); if (g.clipOn() && g.clipAge() > 0.35 && ![2, 4].includes(g.S.state)) { showed++; if (!g.S.T.displays.some(d => g.cam <= d[1] - 5 && g.cam + 200 >= d[3] + 5)) cut++; } };
    });
    const at = {S: () => p.evaluate(() => ({look: k640.game.look(), page: k640.game.page, state: k640.game.S.state, mode: k640.game.S.mode}))};
    await p.evaluate(() => { k640.start(true); go(4, () => k640.game.S.state === 2); go(.7); }); await shot("post");
    for (const [v, name] of ["mono", "cga", "ega", "vga"].entries()) { await p.evaluate(v => { fresh(v); go(9, () => k640.game.S.state === 0 && k640.game.S.y > 60000 && k640.game.since("CARD") > 3); }, v); await shot(name); await shot(name + "-whole", 1); }
    await p.evaluate(() => { fresh(3); const g = k640.game; go(6, () => g.S.state === 0); g.setHeat(0); g.S.turbo = 0; go(20, () => g.S.turbo && g.S.state === 0 && g.S.heat > g.S.K.HEAT_MAX * .3); }); await shot("turbo"); await shot("turbo-whole", 1);
    for (const n of [1, 2, 3, 4, 5]) {
      const r = await p.evaluate(n => { fresh(3); const g = k640.game; go(6, () => g.S.state === 0); g.msg = null; g.queue = []; g.program(n); go(1.2); const a = g.page; go(1.5, () => /^load/.test(g.page)); const b = g.page; go(20, () => g.page === "run" + n && g.S.state === 0); return [a, b, g.page, g.S.mode]; }, n);
      ok(r[0] === "clip disk" && r[1] === "load" + n && r[2] === "run" + n && r[3] === n, "program " + n + ": " + r.join(", "));
      await shot(n === 5 ? "saver" : "program" + n); if (n === 5) await shot("saver-whole", 1);
    }
    let r = await p.evaluate(() => { fresh(3); const g = k640.game; go(6, () => g.S.state === 0); g.msg = null; g.queue = []; g.lightBoot(); go(9, () => g.page === "sysdisk"); const a = g.page; g.disk(); go(2.6); return [a, g.page, g.S.mode]; });
    ok(r[0] === "sysdisk" && r[1] === "clip boot" && r[2] === 6, "BOOT: " + r.join(", ")); await shot("boot-clip");
    r = await p.evaluate(() => { const g = k640.game; go(12, () => g.page === "bootrun" && g.S.state === 0 && g.S.y > 80000); return g.page; });
    await shot("boot"); await shot("boot-whole", 1); ok(r === "bootrun", "and then its own page: " + r);
    r = await p.evaluate(() => { fresh(2); const g = k640.game, S = g.S; go(9, () => S.state === 0 && S.y > 60000); for (let i = 0; i < 9 && !S.tilted; i++) { S.nudge_cool = 0; S.lastkeys = 0; const r = g.robot; g.robot = false; g.step(8); g.step(0); g.robot = r; } go(.4); return [S.tilted, g.look(), g.page]; });
    ok(r[0] && r[1] === "parity" && r[2] === "parityp", "tilt: " + r.join(", ")); await shot("parity"); await shot("parity-whole", 1);
    r = await p.evaluate(() => { const g = k640.game; go(25, () => g.page === "clip parity"); go(1); return g.page; });
    ok(r === "clip parity", "and its clip once the ball is held: " + r);
    r = await p.evaluate(() => { k640.start(true); const g = k640.game; go(.1); g.S.ball = 2; go(4, () => g.S.state === 2); go(.7); return g.page; });
    ok(r === "clip signal", "a later ball's launch: " + r);
    // HLT: put the captive ball at the top of its flight and let the model say so
    r = await p.evaluate(() => {
      fresh(3); const g = k640.game, S = g.S; go(9, () => S.state === 0 && S.y > 60000);
      S.xlit = 1; S.pch = S.T.pc.top - 10; S.pcv = 5; S.pcup = 1; go(.3); if (S.state !== 7) return "no hold"; go(.1);
      const lamps = () => Array.from(g.lut).filter((v, i) => i < 229 || i > 233).join(), a = lamps(), b = g.buf.slice(), y = S.y; go(.8);
      let moved = 0; const D = S.T.displays; for (let i = 0; i < b.length; i++) { const x = i % 320, Y = i / 320 | 0; if (b[i] !== g.buf[i] && !D.some(d => x >= d[0] && x < d[2] && Y >= d[1] && Y < d[3])) moved++; }
      const same = lamps() === a, pg = g.page; go(1.2); return [same, moved, y === S.y || S.state !== 7, pg, S.extra].join();
    });
    ok(/^true,0,true,clip halt,1/.test(r), "HALT: every colour but the processor's stands, no pixel off the displays moves, an extra ball: " + r); await shot("halt");
    r = await p.evaluate(() => { fresh(3); const g = k640.game, S = g.S; go(9, () => S.state === 0 && S.y > 60000); S.drops = 0; S.found = 23; S.chipn = 7; const a = g.inject(5, 11); for (const e of [5 << 8 | 11].concat(a.out)) g.event(e >> 8, e & 255, a.was); g.clip = S.clip; g.clip0 = S.t; g.seen.clips.memfull = 1; go(.9); const n = g.page; return [n, S.state]; });
    ok(r[0] === "clip memfull", "640K OK: " + r.join()); await shot("memfull");
    r = await p.evaluate(() => { const g = k640.game; g.S.ball = 3; g.S.extra = 0; go(30, () => g.S.state === 0); g.S.mode = g.S.save_t = 0; g.S.x = 160 * 256; g.S.y = 592 * 256; g.S.vx = 0; g.S.vy = 300; go(60, () => g.page === "clip gameover"); go(.6); const a = g.page; go(3); return [a, g.page]; });
    ok(r[0] === "clip gameover" && /over|high/.test(r[1]), "game over: " + r.join(", ")); await shot("over");
    r = await p.evaluate(() => { fresh(0); const g = k640.game; go(9, () => g.S.state === 0 && g.S.y > 60000); g.parts(9); for (const k of [1, 2, 3]) { g.S.cards[0] = k - 1; g.S.parts = 9; g.S.state = 0; g.S.x = g.S.T.slots[0]; g.S.y = 20000; g.S.vx = 0; g.S.vy = 0; g.S.reg = 0; const a = g.inject(42, 0); for (const e of a.out) g.event(e >> 8, e & 255, a.was); g.clip = g.S.clip; g.clip0 = g.S.t; g.seen.clips.video = 1; go(.9); } return [g.page, g.S.cards[0]]; });
    ok(r[0] === "clip video", "a VIDEO card holds the ball for its clip: " + r.join()); await shot("video");
    // the fittings and the thirty-odd words: every page drawn at least once, with nothing wider than the glass
    r = await p.evaluate(() => { const g = k640.game, w = []; for (const n in g.pages) { const v = g.values(n, {v: {CARD: "MEMORY", POINTS: "1,234,000", N: 3, S: "S", OP: "HLT", STEP: 4, PROGRAM: "BENCHMARK", LIT: 1}}); for (const lit of [0, 1]) for (const e of g.pages[n].elements) if (e.blink !== (lit ? "off" : "on")) g.element(g.dots, e, v, lit); } return [Object.keys(g.pages).length, Object.keys(g.wide || {}).join("; "), Object.keys(g.seen.clips).join(" "), Object.keys(g.seen.looks).join(" "), cut, showed]; });
    ok(!r[1], r[0] + " pages draw, and no line is too wide " + r[1]);
    ok(r[2].split(" ").length === 9, "clips seen: " + r[2]); ok(r[3].split(" ").length === 9, "looks seen: " + r[3]);
    ok(r[4] <= r[5] * 0.02, `with a clip up a third of a second and the ball held, no display was whole in view on ${r[4]} of ${r[5]} images`);
    r = await p.evaluate(() => { const g = k640.game; fresh(1); go(9, () => g.S.state === 0); const pole = g.rolls[0], a = g.skin.id; g.S.turbo = 1; g.run(1 / 60, 0); g.render(); return [a, g.skin.id, g.rolls[0] === pole]; });
    ok(r.join() === "bit,phosphor,true", "Turbo swaps the ball and the roll goes on: " + r.join());
    r = await p.evaluate(() => {                   // the disk is over the ball in the drive: not one of the ball's colours there while it is
      fresh(3); const g = k640.game; go(6, () => g.S.state === 0); g.disk(); let under = 0, ball = 0, out = 0;
      for (let i = 0; i < 150; i++) { g.run(1 / 60, 0); g.render(); if (g.S.state !== K640.ST_DRIVE) continue; let n = 0; for (let y = 388; y < 420; y++) for (let x = 6; x < 32; x++) { const c = g.buf[y * 320 + x]; if (c >= 64 && c < 80) n++; } const d = g.diskPose(); if (d === "in2" || d === "seat") { under++; if (n) ball++; } else if (n) out++; }
      return [under, ball, out]; });
    ok(r[0] > 90 && r[1] === 0 && r[2] > 5, `the disk covers the ball on ${r[0]} images and the ball shows on ${r[1]} of them; before and after, on ${r[2]}`);
    r = await p.evaluate(() => { const g = k640.game, out = []; for (const m of [0, 3, 6]) { k640.start(true); go(3); g.msg = null; g.S.mode = m; g.S.mode_t = 999; g.event(K640.EV.CARDFULL, 1, {score: 0}); out.push(!!g.msg); g.msg = null; g.event(K640.EV.NEEDPARTS, 0x21, {score: 0}); out.push(!!g.msg); } return out.join(); });
    ok(r === "true,true,false,false,false,false", "a full slot's page, or one short of parts, never covers a program's or BOOT's: " + r);
    ok(!errors.length, "no page error " + (errors[0] || ""));
  }

  if (on("phone")) {
    console.log("phone");
    const q = await open({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true, deviceScaleFactor: 2, colorScheme: "light"});
    ok(await q.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "390 wide: nothing runs off the side");
    const b = await q.locator("#view").boundingBox();
    ok(b.y + b.height < 844 && b.width > 230, `the picture is ${Math.round(b.width)} by ${Math.round(b.height)}, at the top`);
    await q.waitForTimeout(500);
    await q.touchscreen.tap(b.x + 40, b.y + 60); await q.waitForTimeout(400);
    ok(await q.evaluate(() => !k640.game.robot), "a touch takes over");
    await q.touchscreen.tap(b.x + 40, b.y + 60); await q.waitForTimeout(500);
    ok(await q.evaluate(() => k640.game.S.state !== K640.ST_WAIT), "the next sends the ball");
    if (dir) await q.screenshot({path: path.join(dir, "phone.png"), fullPage: true});
    await q.evaluate(() => document.querySelectorAll("details").forEach(d => { d.open = true; }));
    ok(await q.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "with the panels open too");
    // keys, at a desk
    const d = await open({viewport: {width: 1240, height: 900}, colorScheme: "light"});
    await d.keyboard.press("ArrowLeft"); await d.waitForTimeout(300); await d.keyboard.press("KeyQ"); await d.waitForTimeout(300);
    ok(await d.evaluate(() => !k640.game.robot && k640.game.S.state === 2), "a key takes over, and any key sends the ball");
    await d.waitForTimeout(1500); await d.keyboard.down("ArrowRight"); await d.waitForTimeout(120);
    ok(await d.evaluate(() => k640.game.S.state === 0 && k640.game.S.fp[1] > 0), "a flipper key gets off the bus and lifts the flippers"); await d.keyboard.up("ArrowRight");
    await d.keyboard.press("KeyP"); const t = await d.evaluate(() => k640.game.S.t); await d.waitForTimeout(200); ok(await d.evaluate(t => k640.game.S.t === t, t), "P pauses"); await d.keyboard.press("KeyP");
    if (dir) { await d.waitForTimeout(700); await d.screenshot({path: path.join(dir, "desk.png")}); await d.evaluate(() => document.querySelectorAll("details").forEach(d => { d.open = true; })); await d.screenshot({path: path.join(dir, "desk-all.png"), fullPage: true}); }
    await d.evaluate(() => { const g = k640.game; k640.start(false); g.S.score = 702900; g.event(K640.EV.GAMEOVER, 0, {score: 0, kb: 0, ball: 3}); if (k640.snd.on) document.getElementById("mute").click(); });
    await d.reload(); await d.waitForFunction(() => window.k640);
    ok(await d.evaluate(() => k640.game.high === 702900 && !k640.snd.on && document.getElementById("mute").textContent === "Sound is off"), "the best score and the mute are remembered");
    ok(!errors.length, "no page error " + (errors[0] || ""));
  }
  await browser.close();
  fs.rmSync(tmp, {recursive: true, force: true});
  console.log(bad ? bad + " FAILED" : "all of it holds; k640.html is " + fs.statSync(HTML).size + " bytes");
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
