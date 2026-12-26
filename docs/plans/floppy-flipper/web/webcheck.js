/* docs/flipper-page/ - the page and its tables - proved in a real browser, from the folder.
 *
 *     node webcheck.js [SHOTDIR] [part...]        parts: same sound play stage scores page (all when none is named)
 *
 *   same   each table's file replays, step for step, games the PYTHON model played (traces.py); the words, the event map,
 *          the bank and the constants in it are what the sources say now; every name in one of them is in the others
 *   sound  shell/sound.js plays 150 s of calls as the game's own sequencer does, register for register, with each bank;
 *          and through minutes of games the song playing is the one the state wants
 *   play   the robot plays games of each table, fast: no error, the ball in the view, nothing wider than a display
 *   stage  Event Horizon's every clip, mode, objective and help page put up on purpose, and ESCAPEMENT's every clip, page, look
 *          and state; and 640K's show between games and its help pages, image by image and pixel by pixel against kref.py, which
 * *          plays the rule and draws the pages itself, and ESCAPEMENT's against eref.py. (640K's clips, pages and states are ../k640/page/kwebcheck.js's)
 *   scores the bonus counted out, a name given by the flippers, typed and by touch, the three best and their order, what was stored
 *          before there were three, the page of them between games, and the options against the models (FLIPPER-SPEC 95); the
 *          displays dot for dot as tests/flipper/ffhs.py's canvas() draws them (boardref.py)
 *   page   the page as a person has it, a desk and a phone: the picker, the address, keys, touch, the robot, scores kept,
 *          a file that does not come, and ten tables in the picker
 * A part and a table's id together do that part of that table alone (`webcheck.js play escapement`).
 * Exit 1 when anything fails. It writes nothing but SHOTDIR's pictures. */
"use strict";
const fs = require("fs"), os = require("os"), path = require("path"), {execFileSync} = require("child_process");
let pw; try { pw = require("playwright"); } catch { pw = require(path.join(execFileSync("npm", ["root", "-g"]).toString().trim(), "playwright")); }
const SITE = path.join(__dirname, "../../../flipper-page"), PLAN = path.join(__dirname, ".."), URL_ = "file://" + path.join(SITE, "index.html"), tmp = fs.mkdtempSync(path.join(os.tmpdir(), "fweb-"));
const TABLES = fs.readFileSync(path.join(SITE, "index.html"), "utf8").match(/<a href="#[\w-]+"><img/g).map(s => s.match(/#([\w-]+)/)[1]);
const args = process.argv.slice(2), PARTS = ["same", "sound", "play", "stage", "scores", "page"], want = args.filter(a => PARTS.includes(a)), some = args.filter(a => TABLES.includes(a)), dir = args.find(a => !PARTS.includes(a) && !TABLES.includes(a)), DO = some.length ? some : TABLES;
const on = p => !want.length || want.includes(p), read = p => fs.readFileSync(p, "utf8");
let bad = 0;
const ok = (c, s) => { console.log((c ? "  ok    " : "  FAIL  ") + s); if (!c) bad++; return c; };
const python = (f, ...a) => { const o = path.join(tmp, f + path.basename(a[0]) + ".json"); execFileSync("python3", ["-B", path.join(__dirname, f + ".py"), ...a, o], {stdio: ["ignore", "ignore", "inherit"]}); return JSON.parse(read(o)); };

(async () => {
  const browser = await pw.chromium.launch(), errors = [];
  // what a check asks of a table by its own names: its events, its robot, the song its state wants, whether the ball has been sent
  const own = () => { window.own = id => ({
    "event-horizon": {names: () => FFSim.EV_NAMES, bot: (g, s) => new EventHorizon.Robot(g.S, s), want: g => g.want(), sent: g => !g.S.gate || g.S.vy < 0 || g.S.y < g.S.T.plunger.rest_y - 2000,
      lose: g => { const S = g.S, R = S.T.regions.DRAIN; g.clip = null; S.save_t = S.gate = S.state = S.level = S.vx = S.vy = 0; S.saved = 1; for (let y = 599; y > 500 && S.region(S.x, S.y) !== R; y--) for (let x = 100; x < 200; x++) if (S.region(x << 8, y * 307) === R) { S.x = x << 8; S.y = y * 307; break; } },
      poke: (g, k) => { if (!g.S.fin) k === 6 ? g.lock(3) : k === 7 ? g.lock(1) : g.mode(1 + k % 5); }},
    "640k": {names: () => K640.EV_NAMES, bot: (g, s) => new K640Page.Auto(g.S, s), want: g => g.S.state === K640.ST_OVER || g.show || g.coming ? "kattract" : ["turnkey", "kdebug", "kmemtest", "kbench", "krecalc", "ksaver", "kboot"][g.S.mode], sent: g => g.S.state !== K640.ST_WAIT,
      lose: g => { const S = g.S, R = S.T.regions.DRAIN; S.save_t = S.state = S.level = S.vx = S.vy = S.extra = S.mode = S.kb = 0; for (let y = 599; y > 500 && S.region(S.x, S.y) !== R; y--) for (let x = 100; x < 220; x++) if (S.region(x << 8, y * 307) === R) { S.x = x << 8; S.y = y * 307; break; } },
      poke: (g, k) => { if (k === 1) for (let i = 0; i < 5; i++) g.setCard(i, 2); if (k === 9) { g.S.ball = g.S.balls; own("640k").lose(g); } else g.program(1 + k % 5); }},      // (the tenth ends the game: seven minutes do not)
    escapement: {names: () => ESCAPE.EV_NAMES, bot: (g, s) => new Escapement.Robot(g.S, s), want: g => g.want(), sent: g => g.S.state !== ESCAPE.ST_WAIT,
      lose: g => { g.S.save_t = g.S.back = 0; g.S.loose(160 * 256, 625 * 307, 0, 300); },
      poke: (g, k) => { if (!g.S.mid) [() => g.job(2), () => g.intoBox(), () => g.toMidnight(), () => g.turnBack()][k % 4](); }}})[id]; };
  const open = async (hash = "", o = {}, before) => {
    const p = await (await browser.newContext(o)).newPage();
    await p.route(/^https?:/, r => r.fulfill({status: 200, contentType: "text/css", body: ""}));
    p.on("pageerror", e => errors.push(String(e.stack || e)));
    p.on("console", m => errors.push(m.type() + ": " + m.text()));      // not a word of any kind is expected
    await p.addInitScript(own);
    if (before) await before(p);
    await p.goto(URL_ + hash);
    await p.waitForFunction(() => window.flip && flip.game, null, {timeout: 15000}).catch(e => { throw Error("the page did not start: " + (errors[0] || e)); });
    return p;
  };
  const quiet = s => { ok(!errors.length, s + ": no error, no message " + errors.splice(0).slice(0, 2).join(" | ").slice(0, 600)); };
  const to = async (p, id) => { await p.evaluate(i => { location.hash = i; }, id); await p.waitForFunction(i => flip.id === i && flip.game, id); };
  const shot = async (p, name, sel) => { if (dir) { fs.mkdirSync(dir, {recursive: true}); await p.evaluate(() => { flip.draw(); flip.words(); scrollTo(0, 0); }); await (sel ? p.locator(sel) : p).screenshot({path: path.join(dir, name + ".png")}); } };
  const DESK = {viewport: {width: 1280, height: 800}, colorScheme: "dark"}, PHONE = {viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true, deviceScaleFactor: 2, colorScheme: "light"};
  const p = await open("", DESK);

  if (on("same")) for (const id of DO) {
    console.log("same: " + id);
    await to(p, id);
    const T = python("traces", id);
    if (id === "event-horizon") ok(read(path.join(SITE, "index.html")).includes(read(path.join(PLAN, "sim/ffsim.js"))), "sim/ffsim.js is in the page, its own bytes");
    else if (id === "escapement") ok(read(path.join(SITE, id + ".js")).includes(read(path.join(PLAN, "esc/esim.js"))), "esc/esim.js is in the file, its own bytes");
    else {
      ok(read(path.join(SITE, id + ".js")).includes(read(path.join(PLAN, "k640/ksim.js"))), "k640/ksim.js is in the file, its own bytes");
      for (const f of ["kpage.js", "kprops.js", "kpropsin.py"]) if (read(path.join(__dirname, "tables/640k", f)) !== read(path.join(PLAN, "k640/page", f))) console.log("  note  k640/page/" + f + " has changed since it was copied to tables/640k");
    }
    if (id === "escapement") {                    // the bars the wheels march to are the song's: a bar begins with its drum's i or k
      const say = JSON.parse(read(path.join(__dirname, "tables/escapement/table.js")).match(/BARS = (\[\[[^;]*\]\]);/)[1]), bars = [...read(path.join(PLAN, "esc/music/king.bmu")).matchAll(/^drum +T\d = (.*?) *\|/gm)].map((m, p) => {
        const L = []; for (const [, n, d] of m[1].matchAll(/([a-zA-Z]):(\d+)/g)) /[ik]/.test(n) ? L.push(+d) : L[L.length - 1] += +d;
        return p ? L : L.slice(1); });              // (its first is the lead-in)
      ok(JSON.stringify(say) === JSON.stringify(bars), "Mountain King's bars are king.bmu's: " + bars.map(b => b.length).join());
    }
    for (const a of T.runs) {
      const r = await p.evaluate(a => {
        const D = flip.game.D, sort = o => JSON.stringify(Object.keys(o).sort().map(k => [k, o[k]])), n = a.snaps.length / a.keys.length;
        const esc = a.night !== undefined;
        if (a.rate && !esc && sort(D.K[a.rate]) !== sort(a.K)) return "the file's constants are not the model's";
        const S = esc ? new ESCAPE.ESim(D.table, a.K, D.TAB) : a.rate ? new K640.KSim(D.table, D.K[a.rate], D.TAB) : new FFSim.Sim(D.table, a.K, D.TAB);
        const begin = put => { S.reset(); S.night = a.night; ESCAPE.nightfall(S); if (put) S.loose(put[0] * 256 + 128, put[1] * 307, 0, 0); };
        if (esc) begin(a.put);
        for (let t = 0; t < a.keys.length; t++) {
          if (esc) { if (S.state === ESCAPE.ST_OVER && !(S.fp[0] | S.fp[1] | S.fp[2] | S.fp[3])) begin(); }
          else if (a.rate && S.state === K640.ST_OVER && !(S.fp[0] | S.fp[1] | S.fp[2] | S.fp[3])) S.reset();
          S.step(a.keys[t]);
          const s = S.snapshot();
          for (let i = 0; i < n; i++) if (s[i] !== a.snaps[t * n + i]) return "step " + t + ", field " + i;
          if (JSON.stringify(S.ev) !== JSON.stringify(a.events[t])) return "step " + t + ", events";
        }
        return "";
      }, a);
      ok(!r, `the model is Python's for ${a.keys.length} steps (${a.name}) ${r}`);
    }
    const r = await p.evaluate(([id, now]) => {
      const D = flip.game.D, out = [], sort = o => JSON.stringify(o, (k, v) => v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort()) : v);
      for (const k in now) if (sort(D[k]) !== sort(now[k])) out.push(k + " is not what the sources say now: run mkpage.py");
      const songs = D.music.songs, eh = id === "event-horizon", names = Object.values(own(id).names()).filter(Boolean);
      if (eh) {
        const E = D.sound.events, W = D.words, clips = D.clips.list.map(c => c[0]);
        for (const n of names) if (!E[n]) out.push("no row of sfx.map for " + n);
        for (const [n, e] of Object.entries(E)) { if (e.fx && !D.sound.sfx.includes(e.fx)) out.push(n + ": no effect " + e.fx); for (const s of [e.sting, e.song]) if (s && !songs[s]) out.push(n + ": no song " + s); if (/^[A-Z_]+$/.test(n) && !names.includes(n) && !/^(KEY_|LANE_CHANGE|WORMHOLE_OUT|BONUS_TICK|EXTRA_BALL|TILT_WARNING|JACKPOT)/.test(n)) out.push("sfx.map's " + n + " is no event"); }
        for (const [n, m] of Object.entries(W.messages)) { if (!names.includes(n)) out.push("a message for " + n + ", which is no event"); if (m.clip && !clips.includes(m.clip)) out.push("no clip " + m.clip); }
        for (const s of [D.sound.main, D.sound.attract, ...D.sound.modes]) if (!songs[s]) out.push("no song " + s);
        for (const o in W.objectives) if (o !== "status" && !EventHorizon.GOAL[o]) out.push("no goal line for " + o);
      } else if (id === "escapement") {
        const M = D.sound, fx = r => r.fx === null || r.fx - (r.fam || 0) >= 0 && r.fx < M.sfx.length;
        for (const n of names) if (!M.events[n]) out.push("no row of sfx.map for " + n);
        for (const [n, r] of Object.entries(M.events)) if (!fx(r)) out.push(n + ": no effect");
        for (const s of ["clock", "king", "green", "midnight", "eattract", "sjob", "sruns", "smissed", "sover", "sbest", "slost", "stilt", "sback0", "sback1", "sback2"]) if (!songs[s]) out.push("no song " + s);
      } else for (const n of names) if (!D.map[n]) out.push("no row of sfx.map for " + n);
      return [out, names.length];
    }, [id, T.now]);
    ok(!r[0].length, `the words, sounds and constants are the sources', and the model's ${r[1]} events have a sound or are known to be silent ${r[0].slice(0, 5).join("; ")}`);
    if (T.dots) {                                 // each page of the display, dot for dot, as the clips' own tool draws it
      const r = await p.evaluate(dots => { const D = flip.game.D, d = new FlipKit.Dots(), out = [], wide = []; let n = 0; for (const k in dots) for (const lit of [0, 1]) { n++; wide.push(...d.page(D.pages.pages[k], D.fonts, D.pages.sprites, dots[k].v, lit)); if (d.d.join("") !== dots[k].lit[lit]) out.push(k + " " + lit); } return [n, out, wide]; }, T.dots);
      ok(r[0] === 2 * Object.keys(T.dots).length && r[0] >= 100 && !r[1].length && !r[2].length, `the display's ${r[0] / 2} pages, both halves of the blink, are eclips.py's to the dot ${r[1].slice(0, 5)} ${r[2]}`);
    }
    quiet(id);
  }

  if (on("sound")) for (const id of DO) {
    console.log("sound: " + id);
    await to(p, id);
    const r = await p.evaluate(R => {
      const L = FlipSoundLib(), M = flip.game.D.music, d = x => Uint8Array.from(atob(x), c => c.charCodeAt(0)), out = [], songs = {};
      for (const k in R.songs) { songs[k] = d(R.songs[k]); if (M.songs[k] !== R.songs[k]) return ["the file's " + k + " is not the reference's"]; }
      if (R.snd !== M.snd) return ["the file's bank is not the reference's"];
      for (const arm of ["fm", "spk"]) {
        const q = new L.Seq(d(R.snd), arm), chip = new L.Chip(q), {ops, log} = R[arm];
        let k = 0, fail = -1;
        for (let n = 0; n < log.length && fail < 0; n++) {
          for (; k < ops.length && ops[k][0] === n; k++) { const o = ops[k], a = o.slice(2).map(x => typeof x === "string" ? songs[x] : x); if (o[1] === "fx") q.trigger(...a); else if (o[1] === "fit") q.fit = a[0]; else { const f = {song: 1, cut: 2}[o[1]]; if (a[f] !== undefined) q.fit = a[f]; q[o[1]](...a); } }
          q.frame(17025);
          if (JSON.stringify(arm === "fm" ? chip.frame() : q.spkOut()) !== JSON.stringify(log[n])) fail = n;
        }
        out.push(fail < 0 ? "" : arm + " differs at frame " + fail);
      }
      // every effect can be heard, on each card
      const deaf = [], n = d(R.snd), names = flip.game.D.sound ? flip.game.D.sound.sfx : flip.game.D.sfx;
      for (const arm of ["fm", "spk"]) names.forEach((name, i) => { const e = new L.Engine(22050, {snd: n, songs}), y = new Float32Array(11025); e.op(["arm", arm]); if (e.q.p[(n[12] | n[13] << 8) + 2 * i + (arm === "spk" ? 1 : 0)] === 255) return; e.op(["fx", i]); e.render(y); if (Math.max(...y.map(Math.abs)) < 0.01) deaf.push(arm + " " + name); });
      return [...out, deaf.join(", ")];
    }, python("soundref", id));
    ok(!r[0], "AdLib: 10,500 frames of register writes as the game's sequencer's " + r[0]);
    ok(!r[1], "PC speaker: 10,500 frames of tones " + (r[1] || "as the game's sequencer's"));
    ok(!r[2], "every effect of the bank makes a sound on both cards " + (r[2] || ""));
    const t = await p.evaluate(id => {             // games with the engine beside them: which song is playing against what the state wants
      flip.hold(true); const L = FlipSoundLib(), g = flip.game, D = g.D, d = x => Uint8Array.from(atob(x), c => c.charCodeAt(0)), songs = {}, was = g.sound, eh = id === "event-horizon", O = own(id);
      for (const k in D.music.songs) songs[k] = d(D.music.songs[k]);
      const e = new L.Engine(22050, {snd: d(D.music.snd), songs}), y = new Float32Array(367), name = s => Object.keys(songs).find(k => songs[k] === s), bad = [], heard = {};
      const TUNE = eh && [D.sound.main, ...D.sound.modes]; let split = 0;
      g.sound = (...m) => { e.op(m); if (m[0] === "sting") heard[m[1]] = 1; if (id === "escapement" && (e.q.s && e.q.s[11] & 4 || e.q.stg && e.q.cseg && e.q.cseg[11] & 4)) { const s = e.q.stg ? e.q.cseg : e.q.s; if (e.q.fit >= (s === songs.midnight ? 3 : 2)) split++; } }; flip.start(true); g.bot = O.bot(g, 11);
      let off = 0, hush = 0, long = 0, n = 0, due = -1;
      for (; n < 60 * 420; n++) {
        if (n % 2400 === 2399) due = n / 2400 | 0;
        if (due >= 0 && g.S.state === 0 && !g.show) { O.poke(g, due); due = -1; }
        flip.tick(1 / 60); e.render(y);
        const s = name(e.q.s) || "", w = O.want(g); if (s) heard[s + (e.q.flags & 4 && !e.q.fits ? "/" + e.q.fitn : "")] = 1;
        if (eh && !g.csong && !g.show && g.S.state !== FFSim.ST_OVER && w !== TUNE[g.S.mode]) bad.push("the state wants " + w + " in mode " + g.S.mode);
        off = e.q.stg || s === w ? 0 : off + 1; if (off === 60 * 4) bad.push(s + " while it should be " + w + " at " + (n / 60 | 0) + " s, mode " + g.S.mode + " state " + g.S.state);
        let m = 0; for (const v of y) m = Math.max(m, Math.abs(v)); hush = m > 0.004 || !w ? 0 : hush + 1; long = Math.max(long, hush);
      }
      if (split) bad.push("a song was left with a dress it has not got, " + split + " times");
      g.sound = was; flip.start(true); flip.hold(false); return [bad.slice(0, 4), Object.keys(heard), +(long / 60).toFixed(2)];
    }, id);
    ok(!t[0].length, "seven minutes of games: the song, or the sting over it, is the one the state wants " + t[0].join("; "));
    ok(t[1].length > 10 && t[2] < 3, `heard: ${t[1].join(" ")}; longest silence ${t[2]} s`);
    quiet(id);
  }

  if (on("play")) for (const id of DO) {
    console.log("play: " + id);
    await to(p, id);
    const t0 = Date.now(), r = await p.evaluate(id => {
      flip.hold(true); const g = flip.game, O = own(id), out = new Uint32Array(320 * (g.height || 600)), tot = {n: 0, out: 0, worst: 0, back: 0, games: 0, best: 0, ev: {}};
      const step = g.step.bind(g); g.step = k => { step(k); for (const e of g.S.ev) { const n = O.names()[e >> 8]; tot.ev[n] = (tot.ev[n] || 0) + 1; } };
      for (const seed of [3, 11, 24, 57, 98]) {
        flip.start(true); g.bot = O.bot(g, seed);
        let run = 0, dir = 0, moved = -99;
        for (let n = 0; n < 60 * 240 && !g.ended(); n++, tot.n++) {
          const was = g.top();
          g.run(1 / 60, 0);
          if (n % 3 === 0) { g.render(); g.paint(out); }
          const l = FlipKit.line(g.S.y) - g.top(), play = g.S.state === 0;
          if (play && (l < 0 || l > 199)) { tot.out++; tot.worst = Math.max(tot.worst, ++run); } else run = 0;
          const d = Math.sign(g.top() - was); if (d) { if (dir && d !== dir && n - moved < 12) tot.back++; dir = d; moved = n; }
        }
        tot.games++; tot.best = Math.max(tot.best, g.score()); tot.sum = (tot.sum || 0) + g.score();
      }
      delete g.step; flip.hold(false); return {...tot, wide: Object.keys(g.wide || {}), seen: g.seen};
    }, id);
    ok(r.worst <= 3, `${(r.n / 3600).toFixed(1)} minutes of the robot's play in ${((Date.now() - t0) / 1000).toFixed(0)} s, best ${r.best}: the ball was out of the view on ${r.out} images, ${r.worst} together at most; the view turned back within 12 images ${r.back} times`);
    ok(!r.wide.length, "no line of words is wider than the display " + r.wide);
    ok(r.sum / (r.n / 3600) > 7000, `it plays well enough to watch: ${Math.round(r.sum / (r.n / 3600))} points a minute`);
    console.log("  events  " + Object.entries(r.ev).map(e => e.join(" ")).join(", "));
    quiet(id);
  }

  if (on("stage") && DO.includes("event-horizon")) {
    console.log("stage: event-horizon");
    await to(p, "event-horizon");
    await p.evaluate(() => {
      Date.now = () => 20261223;                   // (the robot's seed: the same games every time)
      flip.hold(true); const g = flip.game; flip.start(true); g.seen = {clips: {}, messages: {}, objectives: {}, songs: {}, sfx: {}};
      window.go = (s, f) => { for (let i = 0; i < s * 60; i++) { g.run(1 / 60, window.kk || 0); g.render(); if (f && f()) return true; } return false; };
      window.cut = 0; window.showed = 0; const r = g.render.bind(g);          // is a display whole in the view whenever a clip has been up a third of a second?
      g.render = () => { r(); if (g.clip && g.S.t - g.clip0 > 50) { showed++; if (!g.D.table.displays.some(d => g.top() <= d[1] - 5 && g.top() + 200 >= d[3] + 5)) cut++; } };
      window.lit = n => g.lamps()[g.D.lamps.findIndex(l => l.name === n)];
    });
    let r = await p.evaluate(() => { const g = flip.game; go(1.5); const a = g.clip && g.clip.name; go(4, () => g.skill()); const b = g.skill(), m = g.msg; go(9, () => !g.S.gate); return [a, b, m, g.seen.objectives.plunge]; });
    ok(r[0] === "launch" && r[1] && r[2] === null && r[3], "a ball is served: the launch's clip, then the skill shot's page and no message with it: " + r.join());
    // a pull past one brass mark goes where the page says it will
    r = await p.evaluate(() => { const g = flip.game, out = []; for (const [pull, lane] of [[.12, 2], [.42, 1], [.72, 0]]) { flip.start(false); go(3, () => g.skill()); window.kk = 4; go(pull); const aim = g.pulled(); window.kk = 0; let got = -1; go(4, () => { for (let i = 0; i < 3; i++) if (g.at["TOPLANE" + i]) got = i; return got >= 0; }); out.push([aim ? 2 - (aim - 1 >> 1) : -1, got, lane].join("/")); } return out; });
    ok(r.every(x => new Set(x.split("/")).size === 1), "a tap, a pull past one mark and past two go to the right, middle and left lane, as the display's aim says: " + r.join(" "));
    for (let n = 1; n <= 5; n++) {
      r = await p.evaluate(n => { const g = flip.game; flip.start(true); go(3); g.mode(n); go(.5); const a = g.clip && g.clip.name; go(4, () => !g.clip); go(.2); const said = g.msg && g.msg.l[0]; go(5, () => g.S.state === 0 && !g.msg); const o = g.objective(), song = g.cur; go(.1); return [a, said, o, song, g.D.sound.modes[n - 1]]; }, n);
      ok(r[0] === "blackhol" && r[1] && r[2] === "mode" + n && r[3] === r[4], `mode ${n}: ${r.join(", ")}`);
      await shot(p, "eh-mode" + n, "#view");
    }
    r = await p.evaluate(() => { const g = flip.game; flip.start(true); go(9, () => !g.S.gate); g.S.lock_lit = 1; let same = 0, n = 0, ring = {}; const h = g.D.props.find(q => q.kind === "hole"); for (let i = 0; i < 90; i++) { g.run(1 / 60, 0); if (g.objective() === "lock") { n++; same += g.pose(h) === lit("lock 1") ? 1 : 0; ring[g.pose(h)] = 1; } } return [n, same, Object.keys(ring).length]; });
    ok(r[0] > 20 && r[1] === r[0] && r[2] === 2, "the hole's ring blinks with the lock's lamp: " + r.join());
    r = await p.evaluate(() => { const g = flip.game; flip.start(true); go(3); g.lock(1); go(.6); const a = g.clip.name; go(4, () => g.S.state === 0); const n = g.S.locks; g.lock(3); go(.6); const b = g.clip.name; go(3, () => g.cur === "msingul"); return [a, n, b, g.cur, g.seen.messages.SINGULARITY]; });
    ok(r[0] === "lock" && r[1] === 1 && r[2] === "singular" && r[3] === "msingul" && r[4], "a lock, and the third: " + r.join()); await shot(p, "eh-singularity", "#view");
    r = await p.evaluate(() => { const g = flip.game; flip.start(true); go(3); g.mode(2); go(6, () => g.S.state === 0 && g.S.mode === 2); g.toHole(() => {}); go(.5); return [g.clip && g.clip.name]; });
    ok(r[0] === "jackpot", "Gravity Shift's jackpot: " + r);
    r = await p.evaluate(() => { const g = flip.game, S = () => g.S; flip.start(false); go(3, () => g.skill()); window.kk = 4; go(.12); window.kk = 0; go(1.5); g.msg = null; const say = [], hit = k => { g.run(1 / 60, k); g.run(.05, 0); }; S().nudge_cool = 0; hit(8); say.push(g.msg ? g.msg.l[0] : "-"); for (let i = 0; i < 6 && !S().tilted; i++) { S().nudge_cool = 0; hit(16); say.push(g.msg ? g.msg.l[0] : "-"); } const t = S().tilted, o = g.objective(); S().nudge_cool = 0; go(30, () => g.clip); return [say.join("/"), t, o, g.clip && g.clip.name, !!g.seen.sfx.tiltwarn]; });
    ok(/DANGER\/TILT/.test(r[0]) && r[1] && r[2] === "tilt" && r[3] === "tilt" && r[4], "a nudge too many: the warning first, then the tilt, and its clip when the ball is lost: " + r.join());
    r = await p.evaluate(() => { const g = flip.game; flip.start(true); go(9, () => g.S.state === 0 && !g.S.gate); g.event_ = 0; const S = g.S, M = S.T.moon.pos[S.moon]; S.x = M[0] - 3000; S.y = M[1]; S.vx = 400; S.vy = 0; S.level = 0; go(.4, () => g.since("MOON") < 9); g.render(); const [x, y] = g.D.moon.at[S.moon], hot = g.buf[(y + 1) * 320 + x + 12]; go(.3); return [g.at.MOON !== undefined, hot !== g.buf[(y + 1) * 320 + x + 12]]; });
    ok(r[0] && r[1], "the moon has its struck look when it is hit: " + r.join());
    r = await p.evaluate(() => { const g = flip.game; flip.start(true); go(2); g.say(["ONE", ""]); g.say(["TWO", ""]); return [g.msg.l[0], g.queue]; });
    ok(r[0] === "TWO" && !r[1], "the newest message replaces the last, and none waits");
    r = await p.evaluate(() => { const g = flip.game; flip.start(true); go(9, () => g.S.state === 0 && !g.S.gate); const S = g.S, w = S.T.worms[0]; S.x = w.x; S.y = w.y; S.vx = S.vy = 0; S.cool_worm = 0; go(1); const a = g.clip && g.clip.name; go(3, () => S.state === 0); return [a, FlipKit.line(S.y) > g.top() + 7 && FlipKit.line(S.y) < g.top() + 193, !!g.seen.sfx.wormout]; });
    ok(r[0] === "wormhole" && r[1] && r[2], "a wormhole: its clip, the view already where the ball comes out, and the sound of that: " + r.join());
    r = await p.evaluate(() => { const g = flip.game; let t = 0; flip.start(true); go(2); g.S.ball = 3; g.S.saved = 1; g.S.save_t = 0; g.S.gate = 0; g.S.state = 0; const R = g.S.T.regions.DRAIN; const S = g.S; for (let y = 599; y > 500 && S.region(S.x, S.y) !== R; y--) for (let x = 100; x < 200; x++) if (S.region(x << 8, y * 307) === R) { S.x = x << 8; S.y = y * 307; break; } S.vx = S.vy = 0; go(3, () => g.ended()); const a = g.ended(), o = g.objective(); for (; t < 60 * 7 && !g.show; t++) flip.tick(1 / 60); const b = !!g.show, song = g.cur, say = g.showWords()[0]; for (let i = 0; i < 60 * 27 && g.show; i++) flip.tick(1 / 60); return [a, o, b, (t / 60).toFixed(0), song, say, !g.show && g.robot]; });
    ok(r[0] && r[1] === "over" && r[2] && r[3] === "5" && r[4] === "attract" && r[5] === "EVENT HORIZON" && r[6], "game over, five seconds, the show with its song, and then a game that plays itself: " + r.join());
    if (await p.evaluate(() => !!FFSim.EV.FINALE)) {   // THE SINGULARITY'S FINALE (FLIPPER-SPEC 94)
      r = await p.evaluate(() => {
        const g = flip.game, S = () => g.S, out = [], dirs = {}, disk = () => g.D.lamps.map((l, i) => i).filter(i => (i < 6 || i > 12) && g.lamps()[i]).length; flip.start(true); go(3); g.bot.keys = () => 0; const ball = S().ball; g.lock(3); g.S.locks = 2;
        go(1.2); out.push(["the dark", S().fin, g.dark(), disk() === 0, g.disk.way, g.disk.speed]); go(1.6); out.push(["dim", g.disk.dim < 0.4]);
        for (let i = 1; i <= 3; i++) {
          const y = S().T.hole.y; go(8, () => S().state === 0 && S().fin === i); out.push(["probe " + i, S().fin, S().locks === 3 - i, FlipKit.line(S().y) > g.top() && FlipKit.line(S().y) < g.top() + 200, g.objective(), !!g.disk.colours, g.cur, g.pose(g.D.props.find(q => q.kind === "hole")) === lit("ramp arrow")]);
          if (i === 2) { S().x = S().T.hole.x; S().y = y; S().vx = S().vy = 0; S().cool_hole = 0; go(.5); out.push(["in", g.msg.l[0], S().state]); } else go(20, () => S().state !== 0);
        }
        go(9, () => S().fin === 4 && S().state === 3); go(.5); out.push(["total", g.objective(), g.disk.way, g.disk.colours, g.fill("{BONUS}") !== "0"]); go(9, () => !S().fin); go(3); out.push(["after", S().ball === ball, S().locks, g.cur, g.disk.way, g.disk.dim]);
        return out;
      });
      const e = JSON.stringify(r);
      ok(e === JSON.stringify([["the dark", 1, true, true, -1, 3], ["dim", true], ...[1, 2, 3].flatMap(i => [["probe " + i, i, true, true, "finale", true, "msingul", true], ...(i === 2 ? [["in", "INTO THE HOLE", 1]] : [])]), ["total", "fintotal", 1, null, true], ["after", true, 0, "eh3", 1, 1]]), "the finale: " + e);
    } else console.log("  note  the model has no finale yet");
    // every word of the tables draws, whoever says it; every page of help
    r = await p.evaluate(() => {
      const g = flip.game, W = g.D.words, w = []; g.wide = {};
      g.S.score = 98765432; g.best = 98765432; g.S.last_bonus = 987600; g.S.mode_t = 2800;
      const all = [...Object.values(W.objectives), ...Object.values(W.messages).flatMap(m => m.lines || []), W.warning, ...g.D.attract.display.map(q => [q.a, q.b])];
      for (const l of all) { g.clip = null; g.S.state = 3; g.msg = {l, left: 1}; if (/HOLE PAYS/.test(l[1])) { g.S.fin = 1; g.S.fin_v = 60000; } g.drawDots(); if (g.S.fin) g.S.fin = 0; }
      flip.start(false); const pics = new Set(); flip.help(true); for (let i = 0; i < g.pages.pages.length; i++) { g.render(); let h = 0; for (const c of g.tube) h = h * 31 + c | 0; pics.add(h); g.turnHelp(1); }
      const first = g.pages.pages[0].items.filter(it => it.k === 4 && it.row > 9).map(it => String.fromCharCode(...it.s.filter(c => c > 31))).join(" | "), long = g.pages.pages[0].items.filter(it => it.k === 4 && it.col + it.s.length > 41).length; flip.help(false);
      return [all.length, Object.keys(g.wide), pics.size, g.pages.pages.length, first, long];
    });
    ok(!r[1].length, r[0] + " pairs of lines draw and none is too wide " + r[1]); ok(r[2] === r[3] && !r[5], r[2] + " help pages, each its own; the first says: " + r[4]);
    await p.evaluate(() => { flip.help(true); }); await shot(p, "eh-help1", "#view"); await p.evaluate(() => { flip.game.turnHelp(3); }); await shot(p, "eh-help4", "#view"); await p.evaluate(() => flip.help(false));
    r = await p.evaluate(() => { const g = flip.game; return [Object.keys(g.seen.clips), Object.keys(g.D.words.objectives).filter(o => !g.seen.objectives[o]), cut, showed]; });
    ok(r[0].length === 7, "clips seen: " + r[0].join(" ")); ok(!r[1].filter(o => !/status|skill|ramp|hole|bonus|lock|^fin/.test(o)).length, "objectives not seen here: " + r[1].join(" "));
    ok(r[2] <= r[3] * 0.02, `with a clip up a third of a second, no display was whole in view on ${r[2]} of ${r[3]} images`);
    await p.evaluate(() => { delete flip.game.render; flip.hold(false); });
    quiet("stage");
  }

  if (on("stage") && DO.includes("640k")) {
    console.log("stage: 640k");
    const first = await open("#640k", DESK);
    let r = await first.evaluate(() => [!!flip.game.show, flip.game.robot, document.querySelector("#goal").textContent, document.querySelector("#who").textContent, flip.game.tune().join(" ")]);
    ok(r[0] && r[1] && /^Press a/.test(r[2]) && r[4].endsWith("song,kattract"), "the table opens in its show, with its song: " + r.slice(2).join(" | "));
    await first.close(); await to(p, "640k");
    const R = python("kref", "640k", JSON.stringify(await p.evaluate(() => { let k; const g = flip.game, o = g.openHelp; g.openHelp = q => { k = q; o.call(g, q); }; flip.help(true); flip.help(false); delete g.openHelp; return k; })));
    await p.evaluate(R => {
      flip.hold(true); const g = flip.game; window.R = R; window.told = []; window.told0 = g.sound; g.sound = (...m) => told.push(m.join(" "));
      window.go = (s, f) => { for (let i = 0; i < s * 60; i++) { g.run(1 / 60, 0); g.render(); if (f && f()) return true; } return false; };
      window.fresh = over => { g.reset(140, true); if (over) g.S.state = K640.ST_OVER; g.cam = 400; told.length = 0; g.enter(); };
      // which colours are not the look's: the art and the displays' exactly, a run's of one of its frames, a lamp's between dark and lit (past it to white)
      window.wrong = (lut, name, saver) => {
        const L = R.looks[name], bad = [], c = i => [lut[i] & 255, lut[i] >> 8 & 255, lut[i] >> 16 & 255], near = (i, a, o) => c(i).every((v, q) => Math.abs(v - a[o * 3 + q]) <= 2);
        for (let i = 0; i < 64; i++) if (!near(i, L.art, i)) bad.push(i);
        for (let i = 0; i < 16; i++) if (!near(80 + i, L.led, i)) bad.push(80 + i);
        if (!saver) for (const [n, q] of Object.entries(L.runs)) { const k = q.sets[0].length / 3; if (!q.sets.some(f => Array.from({length: k}, (z, i) => near(q.start + i, f, i)).every(Boolean))) bad.push(n); }
        for (let i = 0; i < 98; i++) if (!c(158 + i).every((v, q) => { const a = L.off[i * 3 + q], b = L.on[i * 3 + q]; return v >= Math.min(a, b) - 2 && v <= (Math.max(a, b) + 255) / 2 + 2; })) bad.push(158 + i);
        return bad;
      };
      window.lampsWrong = (lut, name, lit) => {    // every lamp of the show: its lit colour or its dark one, and no other
        const L = R.looks[name], B = g.build.lamps;
        return R.show.lamps.filter((x, j) => { const [n, k] = g.D.show.lamps[x], i = B[n].start + k, a = lit[j] === "1" ? L.on : L.off, v = [lut[i] & 255, lut[i] >> 8 & 255, lut[i] >> 16 & 255];
          return lit[j] !== "2" && v.some((q, z) => Math.abs(q - a[(i - 158) * 3 + z]) > 2); });
      };
    }, R);
    // THE SHOW, image by image
    r = await p.evaluate(() => {
      const g = flip.game, bad = [], seen = {}, looks = {}, legs = [], A = g.D.show, most = {n: 0};
      let last = null;
      for (const high of [0, 700000]) {
        g.high = high; fresh(); legs.length = 0; last = null;
        R.show.images.forEach(([cam, leg, page, lit], i) => {
          g.image(); g.now += 1 / 35;
          const w = g.show, now = page === "high" && !high ? "atitle" : page, say = t => { if (bad.length < 9) bad.push("image " + (i + 1) + ": " + t); };
          if (w.cam !== cam) say("the view at " + w.cam + ", the rule's " + cam);
          if (w.leg !== leg) say("leg " + w.leg + ", the rule's " + leg);
          if (g.pageNow() !== now) say("page " + g.pageNow() + ", the rule's " + now); seen[now] = 1;
          R.show.lamps.forEach((x, j) => { const [n, k] = A.lamps[x], q = +lit[j]; if (q < 2 && (g.lamp(n, k) >= 0.5 ? 1 : 0) !== q) say("lamp " + n + " " + k); });
          if (last && last.lit.length) { const n = [...lit].filter((c, j) => c !== last.lit[j] && last.lit[j] !== "2").length; most.n = Math.max(most.n, n); }
          last = {lit};
          if (leg !== legs[legs.length - 1]) legs.push(leg);
          if (g.S.cards.some(c => c !== Math.min(leg, 3)) || g.S.state !== K640.ST_WAIT || g.ballSeen()) say("cards " + g.S.cards + " in state " + g.S.state);
          if (i % 60 === 40) { g.render(); const c = wrong(g.lut, R.legs[leg], leg === 4); looks[g.look()] = 1; if (c.length) say("colours not the look's in leg " + leg + ": " + c.slice(0, 5)); const l = lampsWrong(g.lut, R.legs[leg], lit); if (l.length) say("lamps in neither of their colours in leg " + leg + ": " + l); }
        });
      }
      g.high = 0;
      return [bad, R.show.images.length, legs.join(), Object.keys(seen).join(), Object.keys(looks).join(), most.n, Object.keys(g.wide || {}).join()];
    });
    ok(!r[0].length, `the show, twice ${r[1]} images: the view, the legs ${r[2]}, the pages (${r[3]}), the lamps and the looks (${r[4]}) are the rule's ${r[0].join("; ")}`);
    ok(r[5] <= 4 && !r[6], `at most ${r[5]} lamps change on one image, and no line of words is too wide ${r[6]}`);
    r = await p.evaluate(() => { const g = flip.game; fresh(); let jump = 0, was = g.cam; for (let i = 0; i < 60 * 20; i++) { g.run(1 / 60, 0); jump = Math.max(jump, Math.abs(g.cam - was)); was = g.cam; } return [g.show.at, jump, told.join(", ")]; });
    ok(Math.abs(r[0] - 700) <= 1 && r[1] < 1.3 && r[2] === "song kattract, fit 0, fit 1, fit 2, fit 3", `at the page's own rate it is as fast, and the view glides: ${r[0]} images in 20 s, ${r[1].toFixed(2)} lines at most; told: ${r[2]}`);
    r = await p.evaluate(() => { const g = flip.game; g.high = 640000; fresh(); g.S.score = 5; while (g.pageNow() !== "high") g.image(); g.drawDots(); const row = y => g.dots.subarray(y * 64, y * 64 + 64).some(Boolean), a = row(20); g.high = 639999; g.drawDots(); const b = row(20); g.high = 0; return [a, b]; });
    ok(r[0] && !r[1], "640K IS ENOUGH stands under a best score from 640,000 up, and not under one below it");
    // a game over, the show, and the robot; and a game asked for from every leg
    r = await p.evaluate(() => { const g = flip.game; flip.start(true); go(2); g.S.score = 4321; g.S.state = K640.ST_OVER; told.length = 0; let t = 0, n = 0; for (; t < 60 * 7 && !g.show; t++) flip.tick(1 / 60); const a = [(t / 60).toFixed(0), !!g.show, g.score(), told.join()], legs = new Set(); for (; n < 60 * 60 && g.show; n++) { flip.tick(1 / 60); if (g.show) legs.add(g.show.leg); } return [...a, legs.size, (n / 60).toFixed(0), !g.show && g.robot]; });
    ok(r[0] === "5" && r[1] && r[2] === 4321 && !/song/.test(r[3]) && r[4] === 5 && r[6], `game over, five seconds, the show over the last score with the song going on, all ${r[4]} legs in ${r[5]} s, and then a game that plays itself`);
    r = await p.evaluate(() => {
      const g = flip.game, bad = [], waits = [], pic = () => { g.render(); let h = 0; for (const q of [g.buf, g.lut]) for (const v of q) h = h * 31 + v | 0; return h; };
      for (let leg = 0; leg < 5; leg++) for (const extra of [3, 90]) {
        fresh(); let n = 0; while (g.show.leg < leg) g.image(); for (let i = 0; i < extra; i++) g.image(); g.cam = g.show.cam; g.render();
        const from = g.cam; told.length = 0; flip.start(false);
        const at = [g.look(), g.S.cards.join(""), g.S.drops, g.cam === from]; g.tap(4);
        while (g.coming && n < 600) { g.run(1 / 60, 0); g.render(); n++; }
        waits.push(n);
        const S = JSON.stringify({...g.S, T: 0, K: 0, D: 0}), now = g.now, cam = g.cam, heard = told.join(), mine = pic();
        g.reset(140, false); g.now = now; const same = S === JSON.stringify({...g.S, T: 0, K: 0, D: 0}); for (const k in g.build.runs) g.phase[k] = 0; const p1 = pic();
        if (at.join() !== "mono,00000,16777215,true" || !same || cam !== 400 || n < 27 || heard !== "fit 0,song turnkey") bad.push([leg, from, at, same, cam, n, heard].join(" "));
        fresh(); g.cam = 400; flip.start(false); while (g.coming) { g.run(1 / 60, 0); g.render(); } g.now = now; for (const k in g.build.runs) g.phase[k] = 0; g.at = {}; g.wake = {}; const p2 = pic(); if (p1 !== p2) bad.push("leg " + leg + ": the first picture is another");
      }
      return [bad, Math.min(...waits), Math.max(...waits)];
    });
    ok(!r[0].length, `a game asked for in any leg: MONO as the view leaves, the ball not sent by the key, a new game's model, picture and song ${r[1]} to ${r[2]} sixtieths later ${r[0].join("; ")}`);
    // THE HELP, pixel by pixel, from games in every look
    r = await p.evaluate(() => {
      const g = flip.game, bad = [], out = new Uint32Array(320 * 200), keep = new Uint32Array(320 * 600), after = new Uint32Array(320 * 600), froms = {
        "a new game": () => { flip.start(false); go(1); }, "a ball in play": () => { flip.start(true); go(20, () => g.S.state === K640.ST_PLAY); g.robot = false; },
        "a signal on the wire": () => { flip.start(false); go(.2); g.tap(4); go(3, () => g.S.state === K640.ST_CARRY); },
        "VGA in Turbo": () => { flip.start(true); go(20, () => g.S.state === K640.ST_PLAY); for (let i = 0; i < 5; i++) g.setCard(i, 3); g.S.turbo = 1; g.S.heat = 900; go(.1); },
        "SCREEN SAVER": () => { flip.start(true); go(2); g.setCard(0, 2); g.program(5); go(9, () => g.S.mode === 5 && g.S.state === K640.ST_PLAY); }, "a tilt": () => { flip.start(true); go(20, () => g.S.state === K640.ST_PLAY); g.S.tilted = 1; go(.1); }, "the show": () => { fresh(); go(29); }};
      // the ball's own sixteen colours, anywhere but where the captive ball is
      const balls = () => { const x = g.S.T.pc.x >> 8; let n = 0; g.buf.forEach((v, i) => { if (v > 63 && v < 80 && Math.abs(i % 320 - x) > 12) n++; }); return n; }, had = [];
      for (const [from, f] of Object.entries(froms)) {
        g.helpAt = 0; f(); g.render(); if (balls()) had.push(from); g.paint(keep); const t = [g.S.t, g.now, g.look(), g.S.cards.join("")].join(); flip.help(true); go(.5);
        R.help.forEach((h, n) => {
          g.render(); const up = g.paintTube(out); let off = 0;
          h.map.forEach((q, i) => { if (out[i] !== g.tubeLut[q < 0 ? h.ink[-1 - q] : g.buf[q]]) off++; });
          const c = wrong(g.tubeLut, h.look);
          if (!up || g.help.page !== n || off || c.length || balls()) bad.push(`${from}, page ${n + 1}: ${off} pixels, ${balls()} of a ball, colours ${c.slice(0, 6)}`);
          flip.game.turnHelp(1);
        });
        const same = t === [g.S.t, g.now, g.look(), g.S.cards.join("")].join(), round = g.help.page; flip.help(false); g.render(); g.paint(after);
        let d = 0; after.forEach((v, i) => { if (v !== keep[i]) d++; });
        if (!same || d || round || g.paintTube(out)) bad.push(`${from}: after it ${d} pixels are not what they were, ${same}, ${round}`);
      }
      return [bad, Object.keys(froms).length, R.help.map(h => h.look).join(), String.fromCharCode(...g.pages_.pages[0].items.filter(i => i.k === 4 && i.row > 9 && i.row < 21).flatMap(i => i.s.filter(c => c > 31).concat(32))), g.pages_.pages.flatMap(q => q.items).filter(i => i.k === 4 && i.col + Math.max(...i.s.reduce((a, c) => c === 10 ? [...a, 0] : (a[a.length - 1] += c > 31, a), [0])) > 40).length, had.join()];
    });
    ok(!r[0].length, `the five help pages from ${r[1]} places in a game: every pixel is ffhelp.py's, the looks ${r[2]} are the game's, no ball is in the picture (${r[5]} had one), and after them the game's own is back ${r[0].join("; ")}`);
    ok(/ball in play/.test(r[5]) && /signal/.test(r[5]), "and there was a ball to leave out");
    ok(/LEFT FLIPPERS/.test(r[3]) && /TURBO/.test(r[3]) && !r[4], "its first page names this page's keys, and no line is too long: " + r[3]);
    for (let n = 0; n < 5; n++) {
      await p.evaluate(n => { fresh(); while (flip.game.show.leg < n) flip.game.image(); for (let i = 0; i < 70; i++) { flip.game.image(); flip.game.idle(1 / 35); } flip.game.cam = flip.game.show.cam; flip.game.render(); }, n); await shot(p, "640k-show" + (n + 1), "#view");
      await p.evaluate(n => { if (!n) flip.game.helpAt = 0; flip.start(false); go(1); flip.game.helpAt = n; flip.help(true); }, n); await shot(p, "640k-help" + (n + 1), "#view"); await p.evaluate(() => flip.help(false));
    }
    await p.evaluate(() => { flip.game.sound = told0; flip.game.helpAt = 0; flip.start(true); flip.hold(false); });
    quiet("stage");
  }

  if (on("stage") && DO.includes("escapement")) {
    console.log("stage: escapement");
    await to(p, "escapement");
    await p.evaluate(() => {
      Date.now = () => 20261223; flip.hold(true); const g = flip.game; g.seen = {clips: {}, pages: {}, looks: {}, sfx: {}, songs: {}};
      window.go = (s, f, k = 0) => { for (let i = 0; i < s * 60; i++) { g.run(1 / 60, k); g.render(); if (f && f()) return true; } return false; };
      window.play = () => { flip.start(false); go(.3); go(.5, null, 4); return go(4, () => g.S.state === 0); };
      window.told = []; window.told0 = g.sound; g.sound = (...m) => told.push(m); window.cut = window.showed = 0; const r = g.render.bind(g);
      g.render = () => { r(); const c = g.clip(); if (c && c[1] >= 5 && c[0].name !== "back" && c[0].name !== "lid") { showed++; if (!g.D.table.displays.some(d => g.top() <= d[1] - 4 && g.top() + 200 >= d[3] + 4)) cut++; } };
    });
    let r = await p.evaluate(() => { const g = flip.game, S = () => g.S, out = []; flip.start(false); go(3, () => !g.coming); told = []; for (let i = 0; i < 4; i++) { go(.3); out.push(g.page); go(2.1); } go(.45, null, 4); out.push(g.page, Math.round(g.values().PULL)); go(.1); out.push(g.page); go(3, () => S().state === 0); out.push(g.top(), g.S.state); go(.2); out.push(g.page); return out; });
    ok(JSON.stringify(r) === '["open1","open2","open3","hold","hold",30,"clip stopped",0,0,"job1"]', "a first ball: the story by turns, the pull as it is wound, the clip, and the view over the clock when the ball comes out: " + r.join());
    r = await p.evaluate(() => { const g = flip.game, out = []; for (let i = 0; i < 5; i++) { play(); const S = g.S, rest = [0, 1, 2, 3, 4].filter(k => k !== i); g.job(i); go(.7); const a = [g.page, S.hour, S.back, g.lamps("jobs")(i) && g.lamps("jobs")(i + 5), g.pose("cuckoo"), g.pose("hand")]; go(9, () => /^job/.test(g.page)); out.push([...a, g.page === "job" + (rest.includes(S.ask) ? S.ask + 1 : 0)].join()); } return out; });
    ok(r.every(x => x === "oclock,8,2,true,3,8,true"), "each job done: the hour, a turn back, its lamp, the cuckoo out, the hand moved on, and then what she asks next: " + r.join(" "));
    r = await p.evaluate(() => {
      const g = flip.game, out = []; play(); const S = g.S; g.last = 1; told = []; g.toMidnight(); go(.3); const ph = JSON.stringify([g.phase, S.phase]); go(1); out.push(g.page, g.look(), ph === JSON.stringify([g.phase, S.phase]), told.filter(m => m[0] === "cut").map(m => m.join()).join("|"), told.some(m => m[0] === "fit"));
      go(3, () => S.state !== 7); go(.2); out.push(g.page); go(2.5); out.push(g.page); const n = S.strokes; g.raise(S => { S.stroke_t = 0; ESCAPE.job(S, 0); }); go(.1); out.push(S.strokes - n, g.page, g.want());
      told = []; S.strokes = 11; S.stroke_t = 0; g.raise(S => ESCAPE.job(S, 0)); go(1); out.push(g.page, g.look(), S.night, S.back, told.filter(m => /cut|sting/.test(m[0])).map(m => m.join()).join("|")); go(4, () => S.state !== 7); go(.2); out.push(g.page); return out;
    });
    ok(JSON.stringify(r) === JSON.stringify(["clip midnight", "midnight", true, "cut,midnight,0,1", false, "mstart", "strike", 1, "strike", "midnight", "clip runs", "work", 2, 3, "sting,sruns|cut,king,1,0", "up"]), "midnight: every wheel stands for its clip, its song comes with the dress of the last one in the one message, a stroke is a cell, the twelfth starts the tower and the next night: " + r.join());
    r = await p.evaluate(() => { const g = flip.game, out = []; play(); g.toMidnight(); go(4, () => g.S.state !== 7); told = []; g.S.mid_t = 1; go(.5); out.push(g.page, told.filter(m => /cut|sting/.test(m[0])).map(m => m.join()).join("|")); go(4, () => g.S.state !== 7); go(.2); out.push(g.page, g.S.hour, g.S.done); return out; });
    ok(r.join() === "clip missed,sting,smissed|cut,clock,1,0,again,7,0", "midnight missed: seven again: " + r.join());
    r = await p.evaluate(() => {
      const g = flip.game; play(); go(2, () => g.S.rn > 90); const S = g.S, back = S.back; g.turnBack(); go(.05); const a = {...g.phase}, ph = S.phase, look = g.look(), page = g.page; go(.3); const dir = Object.keys(a).filter(k => g.phase[k] > a[k]), bob = (S.phase - ph & 0xFFFF) > 0x8000, well = g.pose("well"); go(9, () => S.state !== 9); const c = g.clip(), b = {...g.phase}; go(.2); return [look, page, dir.length, bob, well > 1 && well < 6, back - S.back, g.look(), Object.keys(b).some(k => g.phase[k] < b[k]), g.page];
    });
    ok(r.join() === "back,clip back,0,true,true,1,work,false,forward", "time runs back: its look, its clip, every wheel and the pendulum the other way and the watch spinning, and then all of it on again: " + r.join());
    r = await p.evaluate(() => { const g = flip.game, out = []; play(); let S = g.S; S.did[3] = 3; g.shutDrop(); go(.2); out.push(g.pose("latch"), g.page); go(1); S.latch_t = 1; go(.3); out.push(g.pose("latch"), g.page); g.S.save_t = 0; g.S.back = 0; out.push(g.pose("well")); g.arm(true); out.push(g.pose("well")); g.intoCatch(true); go(3, () => S.state === 8); go(.1); out.push(g.page, S.well); go(2, () => S.state === 0); go(.1); out.push(g.pose("well"), S.vy < 0); go(1); g.intoCatch(false); go(3, () => S.state === 8); go(.1); out.push(g.page, S.well, g.pose("well") > 1); return out; });
    ok(r.join() === "1,latched,0,unlatched,0,1,caught,1,6,true,turnback,2,true", "the drop shut and open again; the catch dark, armed, a save thrown up its lane, a turn back held: " + r.join());
    r = await p.evaluate(() => { const g = flip.game, out = []; play(); told = []; g.S.did[2] = g.S.done = 1; g.intoBox(); go(4, () => g.S.state === 6); go(1.2); out.push(g.page.slice(0, 4), g.S.dest, JSON.stringify(told.find(m => m[0] === "song"))); const was = g.S.pick; go(.1, null, 2); go(.05); out.push((g.S.pick - was + 3) % 3, g.page === "song" + (g.S.pick + 1)); told = []; go(3, () => g.S.state === 0); out.push(told.filter(m => m[0] === "cut").map(m => m[3]).join(), g.S.song - 1 === g.last); g.msg = null; g.turn = 0; go(.2); out.push(g.page); return out; });
    ok(r.join() === 'song,0,["song",null],1,true,1,true,playing', "the music box: silent while it is asked, a flipper turns to the next song, and the song begins in its full dress: " + r.join());
    r = await p.evaluate(() => { const g = flip.game, S = g.S, out = []; play(); g.S.loose(30 * 256, 300 * 307, 0, -600); go(2, () => g.S.state === 2); go(.6); out.push(g.page, g.ballSeen(), g.top()); go(2, () => g.S.state === 0); const l = FlipKit.line(g.S.y) - g.top(); out.push(l > 8 && l < 192); go(.2); out.push(g.page, g.S.drops); return out; });
    ok(r.join() === "clip run,false,2,true,mousep,6", "the mouse run: its clip, the ball out of sight, the view already where it comes up, and a mouse the fewer: " + r.join());
    r = await p.evaluate(() => {                   // the wheels and Mountain King (esc/ROUND7.md, 10): by the song's seconds, then by what the sound tells
      const g = flip.game, out = [], T = n => g.phase[n], teeth = () => [T("train") / 5, T("works") / 4, T("clockrim") / 8, T("floor") / 4]; play(); const S = g.S, was = g.heard; g.heard = undefined; S.song = 2; S.song_t = S.K.SONG_T;
      let at = 0, back = 0, last = null; const idle = s => { for (let e = at + s; at < e; at += 1 / 60) { S.song_t = Math.max(0, S.K.SONG_T - Math.floor(at * 10)); S.song = S.song_t ? 2 : 0; g.idle(1 / 60); if (last !== null && T("train") < last) back++; last = T("train"); } };
      const pace = s => { idle(.05); const a = teeth(); idle(s); return teeth().map((t, i) => ((t - a[i]) / s).toFixed(1)).join("/"); };
      idle(1); out.push(pace(2)); idle(10); out.push(pace(2)); idle(11.5); out.push(pace(2)); idle(2); out.push(pace(1), back);
      const hear = (...w) => { g.hears(w.length ? w : null, performance.now()); g.idle(1 / 60); return T("train"); }, near = (a, b) => Math.abs(a - b) < .6; g.beaten_ = null;
      out.push(near(hear("king", 1, 0, 40), 3), near(hear("king", 1, 1, 0), 43), near(hear("king", 1, 6, 0), 393));
      const free = f => { const a = T("train"); f(); return near(T("train") - a, 1000 / 60 / 112); }; out.push(free(() => hear()), free(() => hear("king", 0, 3, 100)), free(() => hear("clock", 1, 3, 100))); g.heard = was; return out;
    });
    ok(r.join() === "2.2/2.2/2.2/2.2,3.1/3.1/3.1/3.1,4.1/4.1/4.1/4.1,1.8/3.0/1.8/2.3,0,true,true,true,true,true,true", "Mountain King: every wheel a tooth a beat, faster and faster, never back, and as before when it is over, quiet, under a sting or another song: " + r.join());
    // the ball goes under the rail, the owl's head and the cuckoo's roof when it is on the floor, and over them when it rides
    r = await p.evaluate(() => {
      const g = flip.game, out = []; play();
      for (const [x, y, st] of [[96, 222, 0], [192, 340, 0], [294, 262, 0], [22, 92, 0], [96, 222, 5]]) { const S = g.S; S.x = x * 256; S.y = Math.round(y * 307.2); S.state = st; S.seg = 8; g.render(); let on = 0, under = 0; for (let i = 0; i < g.buf.length; i++) if (g.buf[i] >= 64 && g.buf[i] < 80) { on++; if (g.covered(i % 320, i / 320 | 0)) under++; } out.push([on > 0 || y === 262 || y === 92, under > 0].join()); S.state = 0; }
      return out;
    });
    ok(r.join(" ") === "true,false true,false true,false true,false true,true", "a ball on the floor is under the rail, the owl's head and the cuckoo's roof, a riding one over them: " + r.join(" "));
    // the split palette: each end in its own colours, in all five looks
    r = await p.evaluate(() => {
      const g = flip.game, bad = [], out = new Uint32Array(320 * 640), rgb = (c, i) => c[i * 3] | c[i * 3 + 1] << 8 | c[i * 3 + 2] << 16; play(); g.now = 100; let n = 0;
      for (const [look, set] of Object.entries({work: S => S, king: S => { S.song = 2; }, green: S => { S.song = 3; }, midnight: S => { S.song = 0; S.hour = 12; }, back: S => { S.hour = 7; S.state = 9; }})) {
        set(g.S); g.at.TURNBACK = g.S.t; g.render(); g.paint(out); if (g.look() !== look) bad.push(look + " is not worn");
        const L = g.D.colours.looks[look], works = L.runs.works || g.run_.works, floor = L.runs.floor || g.run_.floor, at = (r, name) => { const k = r.k, f = (Math.floor(g.phase[name] || 0) % k + k) % k; return r.f[f]; };
        for (let i = 0; i < out.length; i++) { const c = g.buf[i], y = i / 320 | 0; let w; if (c >= 48 && c < 64) w = y < 200 ? rgb(L.art || g.base, c) : rgb(L.low || g.low, c - 48); else if (c >= 192 && c < 200 && y < 200) w = rgb(at(works, "works"), c - 192); else if (c >= g.run_.floor.start && c < g.run_.floor.start + g.run_.floor.n && y >= 424) w = rgb(at(floor, "floor"), c - g.run_.floor.start); else { if (c >= 192 && y >= 200 && y < 424) bad.push("an end's colour on line " + y); continue; } n++; if ((out[i] & 0xFFFFFF) !== w) { bad.push(look + " line " + y + " colour " + c); break; } }
      }
      return [bad.slice(0, 3), n];
    });
    ok(!r[0].length && r[1] > 50000, `the split palette: each end of the table in its own colours, in five looks (${r[1]} pixels) ${r[0]}`);
    r = await p.evaluate(() => { const g = flip.game, out = []; play(); g.S.nudge_cool = 0; go(.05, null, 8); go(.2); g.S.nudge_cool = 0; go(.05, null, 16); go(.1); out.push(g.page); g.S.nudge_cool = 0; go(.05, null, 8); go(.2); out.push(g.page, g.S.tilted); g.S.loose(160 * 256, 625 * 307, 0, 300); go(2, () => g.S.state === 3); go(.8); out.push(g.page); go(3, () => g.S.state === 1); go(.2); out.push(g.page, g.S.ball); go(.3, null, 4); go(.6); out.push(g.page); return out; });
    ok(r.join() === "warn,tilted,1,clip tilt,hold,2,clip wound", "a warning, a tilt, its clip when the ball is lost, and the next ball's own clip: " + r.join());
    r = await p.evaluate(() => { const g = flip.game, out = []; for (const best of [0, 1e7]) { play(); g.best = best; g.S.score = 5000; g.S.ball = 3; g.S.save_t = g.S.back = 0; told = []; g.S.loose(160 * 256, 625 * 307, 0, 300); go(2, () => g.ended()); go(.5); out.push(g.page, told.filter(m => /cut|sting/.test(m[0])).map(m => m[1]).pop() + "/" + told.filter(m => m[0] === "sting").map(m => m[1]).pop()); go(2); out.push(g.page); go(5); out.push(g.page); } return out; });
    ok(r.join() === "clip gameover,eattract/sbest,newhigh,over,clip gameover,eattract/sover,over,high", "the end of a game, with a best score and without one: " + r.join());
    // the plunger: at rest it is the picture; pulled, the cup and the ball on it go down together, two lines a sixth; let go, it jumps past its rest and the view waits for that
    r = await p.evaluate(() => {
      const g = flip.game, T = 1 / 35, D = g.D.plunger, out = [], rows = (f, x0, x1) => { let a = 999, b = 0; for (let y = 560; y < 640; y++) for (let x = x0; x < x1; x++) if (f(g.buf[y * 320 + x], y * 320 + x)) { a = Math.min(a, y); b = y; } return a; };
      const ball = () => rows(c => c >= 64 && c < 80, 292, 320), run = keys => { g.run(T, keys); g.render(); return g.plunger(); };
      flip.start(false); g.show = g.coming = null; g.reset(false); g.cam.at = g.foot(); g.step(0); g.render(); const at = ball(), p0 = D.poses[0]; let same = true;
      for (let y = 0; y < p0.h; y++) for (let x = 0; x < p0.w; x++) if (p0.data[y * p0.w + x] !== g.plate[(p0.y + y) * 320 + p0.x + x]) same = false;
      out.push(D.poses.length, same);
      for (const hold of [3, 40]) { let seen = [], dy = [], k = 0; for (let i = 0; i < hold; i++) { k = run(4); if (!seen.includes(k)) { seen.push(k); dy.push(ball() - at); } } out.push(seen.join("") + "/" + dy.join(".")); seen = []; const cam = g.top(); let stood = 0; for (let i = 0; i < 9; i++) { seen.push(run(0)); if (g.top() === cam) stood++; } out.push(seen.join(""), stood); g.reset(false); g.cam.at = g.foot(); g.step(0); g.render(); }
      return out;
    });
    ok(r.join() === "8,true,1/2,700000000,1,123456/2.4.6.8.10.12,771000000,3", "the plunger: the picture at rest; a tap pulls it two lines, a whole pull twelve, the ball on it; let go it jumps, and the view waits for it: " + r.join());
    // ROUND 7: a job done is said when it is done, whatever is up; the box holds the ball that wakes the music for it, and the flippers choose meanwhile
    r = await p.evaluate(() => {
      const g = flip.game, out = [], T = 1 / 60; play(); told = []; g.intoBox(); go(4, () => g.S.state === 6); const S = g.S; go(.1);
      out.push(told.filter(m => m[0] === "sting").map(m => m[1]).join(), S.hour, g.pose("hand"), g.lamps("jobs")(2) && g.lamps("jobs")(7)); const seen = {}; let was = "", k = 0; const pick = S.pick;
      for (let i = 0; i < 300 && S.state === 6; i++) { const q = g.page.replace(/\d$/, ""); seen[q] = (seen[q] || 0) + T; if (q !== was) out.push(was = q); g.run(T, i === 30 ? 2 : 0); g.render(); }
      out.push((S.pick - pick + 3) % 3, Math.abs(seen.awake - 1.2) < .05, Math.abs(seen.song - 1.57) < .05); go(.2); out.push(g.page);
return out;
    });
    ok(r.join() === "sjob,8,8,true,clip lid,awake,song,1,true,true,job1", "a ball wakes the music: the sting, the hand and the lamp as it goes in; the lid, the music wakes, the choice; then what she asks next: " + r.join());
    // 7 and 7.1: the view goes once to the music box, with the top half of the display, stands there, and is moved again only by the ball. Midnight's clip has the display whole first
    r = await p.evaluate(() => {
      const g = flip.game, out = [], kinds = [() => {}, g => { g.S.did[2] = g.S.done = 1; }, g => g.setNight(3), g => { for (const i of [0, 1, 3, 4]) g.job(i); g.msg = null; }];
      const ways = [g => g.intoBox(), g => g.S.loose(80 * 256, 150 * 307, 0, 100), g => g.S.loose(190 * 256, 470 * 307, -150, -930)];       // from the rail; down on to the lid; up against its end
      for (const kind of kinds) for (const way of ways) {
        play(); kind(g); g.S.save_t = 0; g.cam.at = way === ways[2] ? 330 : 60; way(g); go(6, () => g.S.state === 6 || g.S.state === 7); const S = g.S, d = g.D.table.displays[1], home = d[1] + 24 - 200, turns = []; let was = g.top(), way_ = 0, stood = 0, cut = 0, shown = 0, after = 0;
        while (after < 90) {
          g.run(1 / 60, 0); g.render(); const t = g.top(), c = g.clip(), w = Math.sign(t - was); if (w && w !== way_) { turns.push(w); way_ = w; } was = t;
          if (S.state === 6) stood += t === home; if (c && c[0].name === "midnight") { shown++; cut += !(t <= d[1] - 6 && t + 200 >= d[3] + 6); } if (S.state !== 6 && S.state !== 7) after++;
        }
        out.push([turns.join(""), stood > 70, shown ? cut / shown < .2 : "-"].join("/"));
      }
      return out;
    });
    ok(r.slice(0, 9).every(x => x === "1/true/-") && r.slice(9).every(x => x === "1-11/true/true"), "the ball in the music box, three ways in and four kinds of hold: the view goes down once, stands with the box and the display's top half in it, and goes on down with the ball; for the fifth job midnight's display first, and up to the box once: " + r.join(" "));
    // 6.1: several to a job. A lamp half lit for one begun; she passes over what must wait; and the pages say why
    r = await p.evaluate(() => {
      const g = flip.game, out = [], E = ESCAPE, lamp = i => { const seen = [], L = () => (g.lamps("jobs")(i) ? "L" : "-") + (g.lamps("jobs")(i + 5) ? "U" : "-"); for (let k = 0; k < 40; k++) { go(1 / 60.5); if (!seen.includes(L())) seen.push(L()); } return seen.sort().join("+"); };      // which halves, lower and upper, over a turn of the blink
      const same = i => { const r = g.run_.jobs, at = 3 * r.start, is = (c, j) => [0, 1, 2].every(k => g.pal[at + 3 * j + k] === c[3 * j + k]); g.colours(); return is(r.on, i) && is(r.off, i + 5); };      // the lower half in its lit colour, the upper in its dark one
      play(); g.setNight(3); let S = g.S; S.ask = 2; S.dest = 0; out.push(lamp(2), lamp(0)); g.intoBox(); go(4, () => S.state === 6); go(1.2);
      out.push(g.page, S.did[2], S.ask, lamp(2)); go(4, () => S.state === 0); go(.2); out.push(g.page, g.values().DID, same(2)); S.ask = 2; g.msg = null; g.say("job", 1, 9); go(.1); out.push(g.page, lamp(2), /when this song is over.* 1 of 2/.test(Escapement.goal(g)));
      play(); g.setNight(3); S = g.S; S.loose(200 * 256, 300 * 307, 0, 0); S.ask = 3; S.did[3] = 2; S.drops = 4; g.raise(S => { S.board_t = 0; S.emit(E.EV.TARGET, 11); E.erules(S); }); go(.2);
      out.push(g.page, g.msg.v.DID + "/" + g.msg.v.NEED, S.ask, lamp(3)); const stay = s => { for (let k = 0; k < 4; k++) { S.loose(200 * 256, 300 * 307, 0, 0); go(s / 4); } }; stay(2); out.push(g.page); stay(2); out.push(g.page); S.ask = 3; g.msg = null; g.say("job", 1, 9); go(.1); out.push(g.page, /they are away.* 3 of 4/.test(Escapement.goal(g))); S.did[3] = 4; out.push(lamp(3));
      return out;
    });
    ok(r.join() === "--+LU,--,begun,1,3,L-,job4,0,true,begun,L-+LU,true,away,3/4,4,L-,latched,job5,away,true,LU", "several to a job: a bulb's lower half lit once it is begun, and the rest of it blinks when she asks; she asks for what can be done, and the pages say what must wait: " + r.join());
    r = await p.evaluate(() => {
      const g = flip.game, out = [], E = ESCAPE, hit = n => S => { S.emit(E.EV.TARGET, n); E.erules(S); };
      const ways = {key: [0, 3, hit(3)], lever: [1, 2, hit(7)], box: [2, 0, hit(9)], board: [3, 2, hit(11)], run: [3, 2, null], strike: [4, 1, hit(10)], round: [4, 1, S => { S.emit(E.EV.ROUND, 0); E.erules(S); }], ride: [4, 1, null]};
      for (const [name, [i, did, f]] of Object.entries(ways)) for (const over of ["", "again", "latched"]) {
        play(); const S = g.S; S.did[i] = did; if (name === "lever") S.levs = 5; if (i === 3) S.drops = 2; S.loose(200 * 256, 300 * 307, 0, 0);
        if (name === "run") { S.loose(30 * 256, 262 * 307, 0, -500); } if (name === "ride") { S.dest = S.points = 1; S.state = 5; S.seg = S.T.segs.length - 1; S.s = 7000; S.v = 3000; }
        g.msg = null; if (over) g.say(over, 3, 9, {SECS: 9}); if (f) g.raise(f);
        let n = 0; while (!S.done && n++ < 120) go(1 / 60.5); const at = S.t; n = 0; while (!/^(oclock|awake)/.test(g.page) && S.t - at < 420) go(1 / 60.5);
        const t = (S.t - at) / 140, one = S.done === 1; let up = 0; while (/^(oclock|awake)/.test(g.page) && up < 200) { go(1 / 60.5); up++; }
        out.push([name + (over && " under " + over), one && t <= 1 && up >= 55, t.toFixed(2), up]);
      }
      return out;
    });
    ok(r.length === 24 && r.every(x => x[1]), "every way a job is done is said within a second, over whatever page or clip is up, and for a second: " + r.filter(x => !x[1] || x[2] > .1).map(x => x[0] + " " + x[2] + (x[1] ? "" : " NOT SO, up " + x[3])).join(", "));
    // the job she asks for pays double; at midnight what gives a stroke flashes, and nothing else does
    r = await p.evaluate(() => { const g = flip.game, out = []; for (const [i, ask, song] of [[0, 0, 0], [0, 3, 0], [4, 4, 2]]) { play(); const S = g.S; S.ask = ask; S.song = song; S.song_t = song ? 300 : 0; const was = S.score; g.job(i); go(.1); out.push(g.page, g.msg.v.POINTS, S.score - was); } return out; });
    ok(r.join("|") === "oclock|20,000|20000|oclock|10,000|10000|oclock|40,000|40000", "the job she asks for pays 20,000 and any other 10,000, twice that in a song, and the display says which: " + r.join(" "));
    r = await p.evaluate(() => {
      const g = flip.game; play(); const S = g.S; S.drops = 2; S.mice_t = 150; g.toMidnight(); go(4, () => S.state !== 7); go(.3); const up = S.drops, on = {}, off = {}, white = [0, 0, 0], dark = [0, 0, 0]; g.at.CUP0 = S.t;
      for (let i = 0; i < 90; i++) { g.now += 1 / 60; if (i < 5) g.at.CUP0 = S.t; for (const [n, k] of [["levers", 3], ["keys", 6], ["wish", 3], ["jobs", 10], ["cups", 3]]) for (let j = 0; j < k; j++) (g.lamps(n)(j) ? on : off)[n + j] = 1; for (let m = 0; m < 3; m++) (g.pose("mouse" + m) === 3 ? white : dark)[m] = 1; }
      const both = n => Object.keys(on).filter(k => k.startsWith(n) && off[k]).length; return [up, both("levers"), both("keys"), both("wish"), white.join(""), dark.join(""), Object.keys(on).filter(k => /jobs|cups/.test(k)).length, (flip.words(), document.getElementById("goal").textContent)];
    });
    ok(r.slice(0, 7).join() === "7,3,6,3,111,111,0" && /^Midnight\. Hit the lights/.test(r[7]), "midnight: the mice are all out, and they, the levers, the winding keys and her three eyes flash; the cups and the night's work are dark: " + r.join());
    // every page a player can see has been up, or is put up now by its own event
    r = await p.evaluate(() => {
      const g = flip.game; play(); const S = g.S; S.score = 9999999; S.vx = S.vy = 0;
      for (const [n, a] of [["LEVER", 0], ["LEVER", 1], ["LEVER", 2], ["SLIP", 0], ["HOOT", 0], ["UP", 0], ["ROUND", 0], ["TRAP", 1], ["HUNT", 1], ["HUNT", 5], ["STRIKE", 7], ["UNDER", 0], ["MOUSE", 1], ["MICE", 0], ["BIRD", 0], ["FORWARD", 0], ["SAVED", 0]]) { S.state = 0; g.msg = null; g.event(n, a); g.render(); }
      for (const q of [6.5, 14.5]) { g.msg = null; g.turn = q; S.song = 0; g.render(); } g.say("oclock2", 1, 9, {HOUR: 11, POINTS: "20,000"}); g.render(); for (let i = 0; i < 5; i++) { g.msg = null; S.ask = i; g.say("job", 1, 9); g.render(); } for (let i = 0; i < 3; i++) { S.state = 6; S.clip = 4; S.timer = 5; S.pick = i; g.render(); }
      return [Object.keys(g.seen.clips).length, Object.keys(g.D.pages.pages).filter(n => !g.seen.pages[n]).join(), Object.keys(g.wide || {}), Object.keys(g.seen.looks).length, cut, showed];
    });
    ok(r[0] === 10 && r[1] === "atitle,atplay,athelp" && !r[2].length && r[3] === 5, `ten clips and every page but the show's own three (${r[1]}: see below) have been up, none too wide ${r[2]}; ${r[3]} looks`);
    ok(r[4] <= r[5] * 0.15, `with a clip up a third of a second, no display was whole in view on ${r[4]} of ${r[5]} images`);
    for (const [name, f] of [["wait", "flip.start(false);go(2.6)"], ["job", "play();flip.game.job(0);go(.8)"], ["midnight", "play();flip.game.toMidnight();go(7)"], ["back", "play();go(2);flip.game.turnBack();go(1)"]]) { await p.evaluate(f => { eval(f); }, f); await shot(p, "esc-" + name, "#view"); }
    await p.evaluate(() => { const g = flip.game; delete g.render; });
    const R = python("eref", "escapement", JSON.stringify(await p.evaluate(() => { let k; const g = flip.game, o = g.openHelp; g.openHelp = q => { k = q; o.call(g, q); }; flip.help(true); flip.help(false); delete g.openHelp; return k; })));
    await p.evaluate(R => { window.R = R; window.fresh = () => { flip.start(true); flip.game.show = flip.game.coming = null; flip.game.cam.at = flip.game.cam.foot; flip.game.enter(); }; }, R);
    // THE SHOW, image by image
    r = await p.evaluate(() => {
      const g = flip.game, A = g.D.show, bad = [], seen = {}, looks = {}, hours = [], out = new Uint32Array(320 * 640), black = {};
      for (const high of [0, 700000]) {
        g.board.list = []; fresh(); g.best = high; hours.length = 0; let last = -1;
        R.show.images.forEach(([cam, leg, page, lit], i) => {
          g.image(); g.now += 1 / 35; g.render();
          const w = g.show, now = page === "high" && !high ? "atitle" : page, say = t => { if (bad.length < 9) bad.push("image " + (i + 1) + ": " + t); };
          if (w.cam !== cam) say(`the view is at ${w.cam}, not ${cam}`);
          if (g.S.hour !== 7 + leg || g.S.done !== leg || g.S.back !== Math.min(3, leg) || g.pose("hand") !== (7 + leg) % 12) say("the hour is " + g.S.hour); if (leg !== last) { last = leg; hours.push(g.S.hour); if (i && cam && cam !== 440) say("the hour changed as the view moved"); }
          if (g.page !== now) say(`${g.page} is up, not ${now}`);
          seen[g.page] = 1; looks[g.look()] = 1;
          A.lamps.forEach(([n, k], j) => { if (+!!g.lamps(n)(k) !== +lit[j]) say("lamp " + R.show.lamps[j]); });
          for (const n of ["cups"]) for (let k = 0; k < 3; k++) if (g.lamps(n)(k)) say("a cup is lit");
          if (g.pose("cuckoo") || g.pose("latch") || [0, 1, 2].some(m => !g.pose("mouse" + m)) || g.ballSeen()) say("what is to rest does not");
          if (i % 90 === 0) { g.paint(out); const c = new Set(out.subarray(cam * 320, (cam + 200) * 320)); if (c.size < 60) black[i] = c.size; }
        });
      }
      return [bad, R.show.images.length, hours.join(), Object.keys(seen).join(), Object.keys(looks).join(), Object.keys(black).length];
    });
    ok(!r[0].length && !r[5] && r[2] === "7,8,9,10,11,12,7,8,9" && r[3] === "atitle,atplay,open1,open2,open3,athelp,high" && r[4] === "work,midnight", `the show, twice ${r[1]} images: the view, the hours ${r[2]}, the pages (${r[3]}), the 26 lamps, the looks (${r[4]}) are the rule's ${r[0].join("; ")}`);
    r = await p.evaluate(() => {                   // the pace, the song, the end of a game, and the robot after it
      const g = flip.game; told = []; fresh(); let jump = 0, was = g.cam.at; for (let i = 0; i < 60 * 20; i++) { g.run(1 / 60, 0); jump = Math.max(jump, Math.abs(g.cam.at - was)); was = g.cam.at; } const at = g.show.at, song = told.filter(m => m[0] === "song").pop().join();
      flip.start(false); go(3); flip.start(true); play(); g.S.score = 4321; g.robot = true; g.S.ball = g.S.balls; g.S.save_t = g.S.back = 0; g.S.loose(160 * 256, 625 * 307, 0, 300); go(2, () => g.ended()); told = []; let t = 0, n = 0; const h = new Set(); for (; t < 60 * 12 && !g.show; t++) flip.tick(1 / 60); const a = [t / 60, g.score(), told.join()]; for (; n < 60 * 60 && g.show; n++) { flip.tick(1 / 60); if (g.show) h.add(g.S.hour); }
      return [at, +jump.toFixed(2), song, a[0] >= 5 && a[0] < 8, a[1], /song/.test(a[2]), h.size, +(n / 60).toFixed(0), g.robot && !g.show];
    });
    ok(Math.abs(r[0] - 700) < 2 && r[1] < 2 && r[2] === "song,eattract,0" && r[3] && r[4] === 4321 && !r[5] && r[6] === 6 && r[8], "35 images a second with nothing jumping, the quiet song; after a game five seconds and the show over its score, every hour, and then a game that plays itself: " + r.join());
    r = await p.evaluate(() => {                   // a game asked for from each hour: nothing of the dream is in it
      const bad = [], g = flip.game; let least = 99, most = 0;
      for (let leg = 0; leg < 6; leg++) for (const extra of [0, 60, 150]) {
        fresh(); while (g.show.leg < leg) g.image(); for (let i = 0; i < extra; i++) g.image(); g.cam.at = g.show.cam; told = []; flip.start(false);
        const S = g.S; if (S.hour !== 7 || S.done || S.back !== 1 || S.phase || g.look() !== "work" || g.show || g.ballSeen()) bad.push("hour " + (7 + leg) + ": it is in the game as the view leaves"); let n = 0, early = 0; for (; n < 200 && g.coming; n++) { g.run(1 / 60, 0); if (S.t) early = 1; } least = Math.min(least, n); most = Math.max(most, n);
        if (early || Math.abs(g.cam.at - 426) > 0.01 || told.filter(m => m[0] === "song").map(m => m.join()).join("|") !== "song,clock,0") bad.push("hour " + (7 + leg) + ": " + [early, g.cam.at, told.join("|")]); go(.2); if (g.S.state !== 1) bad.push("no ball is served");
      }
      return [bad, least, most];
    });
    ok(!r[0].length && r[1] >= 20 && r[2] < 100, `a game asked for in every hour, moving or at rest: seven o'clock as the view leaves, and the ball after ${(r[1] / 60).toFixed(2)} to ${(r[2] / 60).toFixed(2)} s, with its song ${r[0].slice(0, 3).join("; ")}`);
    r = await p.evaluate(() => { const g = flip.game, out = [], b = document.getElementById("attract"), look = n => out.push(n + (g.show && g.robot && !g.help && !flip.paused && g.S.hour === 7 ? "" : " NO")); flip.start(false); go(3); b.click(); look("playing"); flip.start(false); go(3); flip.pause(true); b.click(); look("paused"); play(); g.S.ball = 3; g.S.save_t = g.S.back = 0; g.S.loose(160 * 256, 625 * 307, 0, 300); go(2, () => g.ended()); b.click(); look("over"); play(); flip.help(true); b.click(); look("help"); play(); g.toMidnight(); b.click(); look("midnight"); g.run(.1, 0); flip.help(true); const t = g.show.at; g.run(.5, 0); out.push(g.show.at === t); b.click(); look("help in the show"); return [b.hidden, ...out].join(); });
    ok(r === "false,playing,paused,over,help,midnight,true,help in the show", "Attract goes to the show from a game that is on, a paused one, a game over, a page of help and midnight: " + r);
    // THE HELP PAGES, pixel by pixel, from places in a game
    r = await p.evaluate(() => {
      const g = flip.game, bad = [], out = new Uint32Array(320 * 200), whole = new Uint32Array(320 * 640), had = [], turned = [], froms = {
        "a new game": () => { flip.start(false); go(3); }, "a ball in play": () => { play(); go(.5); }, "a riding ball": () => { play(); g.intoBox(); go(.05); }, "Mountain King": () => { play(); g.S.song = 2; g.S.song_t = 300; go(.2); }, midnight: () => { play(); g.toMidnight(); go(4); }, "time running back": () => { play(); go(2); g.turnBack(); go(.5); }, "the show": () => { fresh(); go(34); }};
      for (const [from, f] of Object.entries(froms)) {
        g.helpAt = 0; f(); g.render(); if (g.ballSeen()) had.push(from); const t = JSON.stringify([g.S.t, g.S.x, g.S.phase, g.look(), g.show && g.show.at, g.cam.at]); flip.help(true);
        R.help.pages.forEach((h, n) => {
          flip.tick(.3); g.render(); g.paint(whole); const up = g.paintTube(out), l = h.end === 2 ? g.lutTop : g.lutLow; let off = 0, end = 0;
          h.map.forEach((q, i) => { if (out[i] !== (q < 0 ? l[R.help.ink[-1 - q]] : l[g.buf[q]])) off++; if (q >= 0 && out[i] !== whole[q] && (q < 200 * 320 || q >= 424 * 320)) end++; });
          const ball = g.buf.some(v => v > 63 && v < 80); if (!up || g.help.page !== n || off || end || ball) bad.push(`${from}, page ${n + 1}: ${off} pixels, ${end} in the other end's colours${ball ? ", a ball" : ""}`);
          if (from === "a ball in play") { const was = out.slice(); for (let k = 0; k < 12; k++) flip.tick(1 / 60); g.render(); g.paintTube(out); let d = 0; for (let i = 0; i < was.length; i++) if (was[i] !== out[i]) d++; turned.push(d); }
          g.turnHelp(1);
        });
        const round = g.help.page; flip.help(false); if (round || t !== JSON.stringify([g.S.t, g.S.x, g.S.phase, g.look(), g.show && g.show.at, g.cam.at]) || g.paintTube(out)) bad.push(from + ": the game did not stand still");
      }
      const items = g.book.pages.flatMap(q => q.items).filter(i => i.k === 4);
      return [bad, Object.keys(froms).length, R.help.pages.length === g.book.pages.length && g.book.pages.length, had.length, Math.min(...turned), String.fromCharCode(...g.book.pages[0].items.filter(i => i.k === 4 && i.row >= g.D.help.rows[0] && i.row <= g.D.help.rows[1]).flatMap(i => i.s.filter(c => c > 31).concat(32))), items.filter(i => i.col + Math.max(...i.s.reduce((a, c) => c === 10 ? [...a, 0] : (a[a.length - 1] += c > 31, a), [0])) > 40).length];
    });
    ok(!r[0].length && r[2] && r[3] > 2 && !r[6], `the ${r[2]} help pages from ${r[1]} places in a game: every pixel is ffhelp.py's, each page in its end's colours, no ball in them (${r[3]} had one), and the game stands ${r[0].slice(0, 4).join("; ")}`);
    ok(r[4] > 40, `and the colours turn while a page stands: at least ${r[4]} pixels of each in a fifth of a second. The first says: ${r[5]}`);
    if (dir) for (let n = 0; n < Math.max(6, R.help.pages.length); n++) {
      if (n < 6) { await p.evaluate(n => { fresh(); while (flip.game.show.leg < n) flip.game.image(); for (let i = 0; i < 100; i++) { flip.game.image(); flip.game.idle(1 / 35); } flip.game.cam.at = flip.game.show.cam; flip.game.render(); }, n); await shot(p, "esc-show" + (n + 1), "#view"); }
      if (n < R.help.pages.length) { await p.evaluate(n => { play(); flip.game.helpAt = n; flip.help(true); flip.tick(.4); }, n); await shot(p, "esc-help" + (n + 1), "#view"); await p.evaluate(() => flip.help(false)); }
    }
    await p.evaluate(() => { flip.game.sound = told0; flip.game.helpAt = 0; flip.start(true); flip.hold(false); });
    quiet("stage");
  }

  if (on("scores")) for (const id of DO) {         // THE THREE BEST, THEIR LETTERS, THE BONUS COUNTED, THE OPTIONS (FLIPPER-SPEC 95)
    console.log("scores: " + id);
    const eh = id === "event-horizon", lines = [], c = n => String(n).replace(/\B(?=(\d{3})+$)/g, ","), pad = (n, w) => c(n).padStart(w), J = JSON.stringify;
    // a display that was up, and what the game's own drawing is to be asked for: the big line, the two under the rule, or a small one on top
    const drawn = (what, got, big, a, b, top = null) => { lines.push([what, got, [big, a, b, top]]); }, row = (i, [n, name]) => i + " " + (name || "---") + " " + pad(n, 10);
    const fresh = async (o, keep) => {             // the table with that in the browser's storage, its time in the check's hands
      const q = await open("#" + id, o);
      await q.evaluate(keep => { flip.hold(true); localStorage.clear(); for (const k in keep) localStorage.setItem("flipper." + k, keep[k]); }, keep);
      await q.reload(); await q.waitForFunction(() => window.flip && flip.game);
      await q.evaluate(() => {
        flip.hold(true);
        window.go = (s, f) => { for (let i = 0; i < Math.round(s * 60); i++) { flip.tick(1 / 60); if (f && f()) return true; } return !f; };
        window.dots = () => { const g = flip.game; g.render(); return Array.from(g.dots.d || g.dots).join(""); };
        window.begin = () => { flip.start(false); go(9, () => !flip.game.coming); go(.5); };
        window.lose = (score, last = true, more = {}) => { const g = flip.game, S = g.S; if (last) S.ball = S.balls; S.score = score; Object.assign(S, more); own(flip.id).lose(g); return go(3, () => S.state === 3 || g.ended()); };       // the ball in play goes down the drain
        window.board = () => flip.game.board; window.list = () => flip.three(flip.id).map(r => [r.n, r.name]); window.asked = () => go(12, () => board().on === "name");
      });
      return q;
    };
    if (eh) {                                      // the bonus, image by image: 23 x 100 x 3 is two hundreds a tick, twelve ticks, twelve a second from a quarter of a second on, and the page until the 26th
      const q = await fresh(DESK, {});
      for (const last of [false, true]) {
        const r = await q.evaluate(last => {
          begin(); const g = flip.game, S = g.S, out = [], was = g.sound; let heard = 0; g.sound = (...m) => { if (m[0] === "fx" && m[1] === g.D.sound.sfx.indexOf("bonus")) heard++; };
          lose(40000, last, {bonus: 23, mult: 3}); const t0 = S.t;
          for (let i = 0; i < 200 && board().on === "count"; i++) { out.push([S.score - board().left, board().left, S.t - t0, dots()]); go(1 / 60); }
          g.sound = was; const gone = S.t - t0; go(3, () => S.state === 0); return {out, heard, gone, served: (S.t - t0) / 140, state: S.state};
        }, last);
        const n = [...new Map(r.out.map(o => [o[1], o])).values()], shown = r.out.map(o => o[0]); if (!n.length) { ok(false, `the bonus of ${last ? "the last ball" : "a ball"} is not counted`); continue; }
        for (const [v, left, , d] of n) drawn("the count with " + left + " left", d, c(v), "BALL " + (last ? 3 : 1) + " OVER", left ? "BONUS " + pad(left / 3, 7) + " X3" : "BONUS" + pad(6900, 11));
        ok(r.out[0][1] === 6900 && shown.every((v, i) => !i || v >= shown[i - 1]) && shown.at(-1) === 46900 && n.length === 13 && r.heard === 12 && Math.abs((r.out.find(o => o[1] < 6900) || [0, 0, 999])[2] - 47) <= 4 && Math.abs(r.gone - 339) <= 4,
          `the bonus of ${last ? "the last ball" : "a ball"}: from ${shown[0]} to ${shown.at(-1)}, never back, in ${n.length - 1} steps with ${r.heard} ticks to hear, and gone after ${(r.gone / 140).toFixed(2)} s`);
        if (!last) ok(r.state === 0 && Math.abs(r.served - 2.5) < .1, `the next ball is served when it always was, ${r.served.toFixed(2)} s on`);
      }
      let s = await q.evaluate(() => { begin(); lose(50000, false, {bonus: 20, mult: 3}); go(.7); return board().left > 0; }); await q.keyboard.down("ShiftRight"); await q.evaluate(() => go(.1)); await q.keyboard.up("ShiftRight");
      s = J([s, ...await q.evaluate(() => [flip.game.S.state, board().on, board().left])]); ok(s === '[true,0,"",0]', "a flipper ends the count: the ball is served and the score is whole at once: " + s);
      s = await q.evaluate(() => { begin(); lose(300, true, {bonus: 20, mult: 3}); go(.7); return [board().on, board().left > 0]; }); await q.keyboard.press("ArrowLeft");
      s = J([...s, ...await q.evaluate(() => [board().on, flip.game.ended()])]); ok(s === '["count",true,"",true]', "and the last ball's too, and begins no game: " + s);
      ok(await q.evaluate(() => { begin(); lose(300, false, {bonus: 0}); return board().on === ""; }), "no bonus, no count");
      // the table's own words, each in the middle whatever its length (FLIPPER-SPEC 107), under scores of every length
      for (const [n, a, b] of [[0, "GAME OVER", "0"], [40, "TILT", "BALL IS LOST"], [700, "KICKBACK", "TARGETS RELIGHT"], [9300, "BALL SAVED", "SHOOT AGAIN"], [40000, "HORIZON COMPLETE", "LOCK IS LIT"], [612340, "GET READY", "BALL 2"], [1234567, "RIGHT ORBIT", "JACKPOT 10000"]])
        drawn("the words " + a, await q.evaluate(([n, a, b]) => { const g = flip.game; begin(); g.S.score = n; g.S.state = 3; g.clip = null; g.msg = {l: [a, b], left: 1}; g.render(); return Array.from(g.dots.d).join(""); }, [n, a, b]), c(n), a, b);
      await q.close();
    }

    // --- a name, by the keys
    const q = await fresh(DESK, {["best." + id]: 5000}), K = q.keyboard, list = async () => J(await q.evaluate(() => list())), panel = () => q.evaluate(() => { flip.words(); return document.querySelector("#three").innerText.replace(/\s+/g, " ").trim(); });
    const key = async (k, s = .06) => { await K.down(k); await q.evaluate(s => go(s), s); await K.up(k); await q.evaluate(() => go(.03)); }, keys = async (...l) => { for (const k of l) await key(k); }, lit = () => q.evaluate(() => { if (board().on === "name") go(1, () => board().e.time & 8); return dots(); });
    const lose = n => q.evaluate(n => { begin(); lose(n); if (board().on === "count") board().stop(); return flip.game.score(); }, n), asked = () => q.evaluate(() => asked());
    let s = await list(), t = await panel();
    ok(s === '[[5000,""]]' && t === "Best 5,000" && /Best 5,000/.test(await q.locator("#tables [aria-current]").innerText()), `a best score from before there were three is the first of them, with no name: ${s}, "${t}"`);
    const one = await lose(60000), place = "1ST" + pad(one, 13);
    ok(await list() === J([[one, "A  "], [5000, ""]]), "a game over: its score goes in at once, best first, and the old one is kept: " + await list());
    await key("Enter"); await key("KeyX"); s = await q.evaluate(() => [board().on, flip.game.ended()].join());
    ok(s === "wait,true", "GAME OVER first, and a key then begins nothing"); s = await q.evaluate(() => { const t = flip.game.S.t; asked(); return [board().on, +!!flip.game.busy()].join(); });
    ok(s === "name,0", "then the letters, when no clip is up"); drawn("the letters as they come", await lit(), "A - -", "ENTER INITIALS", place);
    ok(/^Initials for your best score/.test(await q.evaluate(() => { flip.words(); return document.querySelector("#goal").textContent; })), "and the line under the picture says what to do");
    await keys("ShiftRight", "ShiftRight"); drawn("two taps of a flipper", await lit(), "C - -", "ENTER INITIALS", place);
    s = await q.evaluate(() => { const on = new Set(), b = board(); for (let i = 0; i < 40; i++) { go(1 / 60); const d = dots(); on.add(d); if (!(b.e.time & 8)) window.off = d; } return on.size; }); ok(s === 2, "the letter being chosen blinks"); drawn("...and is dark by turns", await q.evaluate(() => off), "_ - -", "ENTER INITIALS", place);
    await keys("Space", "ShiftLeft", "ArrowLeft", "ShiftLeft"); drawn("round the ring to the 9", await lit(), "C 9 -", "ENTER INITIALS", place);
    await key("ArrowDown"); await key("Slash", 40 / 35); s = JSON.parse(await list())[0][1];
    ok(/^C9[HIJ]$/.test(s), "a key held goes on, after a third of a second and then nine a second: " + s);
    await key("ArrowRight"); await key("ArrowLeft"); await key("Space"); s = await q.evaluate(() => [board().on, flip.game.ended()].join()); ok(s === ",true", "the third letter taken ends it");
    ok(/^Best C9[HIJ] [\d,]+ 2nd 5,000$/.test(await panel()), "the panel lists them: " + await panel());
    const who = JSON.parse(await list())[0][1];

    // --- typed, with letters that are keys in a game; and what is held as it begins or ends is nobody's
    const two = await q.evaluate(() => { begin(); lose(75000); if (board().on === "count") board().stop(); go(.2); return flip.game.score(); }); await K.down("ShiftLeft"); await asked(); await q.evaluate(() => go(1));
    drawn("the last name stands ready, a flipper held since before it", await lit(), [...who].join(" "), "ENTER INITIALS", "1ST" + pad(two, 13)); await K.up("ShiftLeft");
    await keys("KeyZ", "KeyM", "Backspace", "KeyH", "KeyP"); s = await q.evaluate(() => [board().on, !!flip.game.help, flip.paused].join());
    ok(await list() === J([[two, "ZHP"], [one, who], [5000, ""]]) && s === "name,false,false", "Z, M, Backspace, H, P typed are ZHP: no flipper, no help, no pause, and it waits for the third to be taken: " + await list());
    await keys("Backspace", "Backspace", "Backspace"); drawn("back to the first letter", await lit(), "A - -", "ENTER INITIALS", "1ST" + pad(two, 13)); await keys("KeyZ", "Digit4", "KeyQ");
    await K.down("Enter"); await q.evaluate(() => go(3)); await K.down("Enter"); s = [await q.evaluate(() => [board().on, flip.game.ended()].join())]; await K.up("Enter"); ok(s[0] === ",true", "Enter ends it, and held begins no game"); await q.evaluate(() => go(.1));
    // --- a lower score, a tie, one that is none of the three
    const mid = await lose(70000); await asked(); await keys("KeyM", "KeyI", "KeyD"); drawn("the second", await lit(), "M I D", "ENTER INITIALS", "2ND" + pad(mid, 13)); await key("Enter"); s = await q.evaluate(() => { go(1); const a = flip.game.ended(); return a; }); await key("KeyX"); ok(s && await q.evaluate(() => flip.game.ended()), "a key within a second and a half of the name begins no game"); await q.evaluate(() => go(.7)); await key("KeyX"); ok(await q.evaluate(() => !flip.game.ended() && !flip.game.robot), "and one after it does");
    ok(await list() === J([[two, "Z4Q"], [mid, "MID"], [one, who]]), "a lower score goes in under the best, and the last is gone: " + await list());
    await q.evaluate(n => { begin(); lose(n); if (board().on === "count") board().stop(); flip.game.S.score = n; }, one); await q.evaluate(() => go(5)); ok(await q.evaluate(() => !board().on) && await list() === J([[two, "Z4Q"], [mid, "MID"], [one, who]]), "one no better than the third asks nothing");
    // --- between games: the page of the three behind the table's last
    const [show, own_] = await q.evaluate(() => {
      const g = flip.game, seen = []; begin(); lose(10); if (board().on) board().stop(); let last = ""; const isThree = d => { const e = new Uint8Array(1536); board().three(e); return d === e.join(""); };
      for (let i = 0; i < 60 * 40 && !(g.robot && !g.show); i++) { flip.tick(1 / 60); if (g.enter && !g.show || i % 6) continue; const d = dots(); const k = isThree(d) ? "three" : flip.id === "event-horizon" ? d.slice(512) : g.page; if (k !== last) { seen.push([k, i, d]); last = k; } }
      return [seen, flip.id === "event-horizon" ? g.D.attract.display.length : g.D.show ? g.D.show.pages.length : 2];
    });
    const at = show.findIndex(x => x[0] === "three"), clip = +/^clip/.test(show[0][0]);
    ok(at >= 0 && at - clip === own_ && show[at + 1][0] === show[clip][0], `between games the three have a page behind the table's own ${at - clip}, and then the first again, for ${((show[at + 1]?.[1] - show[at]?.[1]) / 60).toFixed(1)} s`);
    drawn("the page of the three", show[at]?.[2], null, row(2, [mid, "MID"]), row(3, [one, who]), row(1, [two, "Z4Q"]));
    // --- nobody there; Esc; the table left, the page shut in the middle; and whose score is nobody's
    await lose(80000); await asked(); await key("KeyN"); await q.evaluate(() => go(29.5)); s = await q.evaluate(() => board().on); await q.evaluate(() => go(1)); ok(s === "name" && await q.evaluate(() => !board().on) && JSON.parse(await list())[0][1] === "N  ", "thirty seconds with no key end it, with what is there: " + await list());
    await lose(90000); await asked(); await keys("KeyE", "Escape"); ok(await q.evaluate(() => !board().on && !flip.paused) && JSON.parse(await list())[0][1] === "E  ", "so does Esc");
    await lose(100000); await asked(); await keys("KeyO", "KeyU"); const other = TABLES.find(i => i !== id); await to(q, other); await to(q, id); await q.evaluate(() => go(.5)); s = await q.evaluate(() => [board().on, flip.game.ended()].join()); ok(s === ",true" && JSON.parse(await list())[0][1] === "OU ", "a table left in the middle of a name keeps the score, and does not ask or count it again: " + await list());
    const four = await lose(110000); await asked(); await key("KeyR"); const kept = await list(); await q.reload(); await q.waitForFunction(() => window.flip && flip.game); s = J(await q.evaluate(() => { flip.hold(true); return flip.three(flip.id).map(r => [r.n, r.name]); })); ok(s === kept && s.startsWith(J([[four, "R  "]]).slice(0, -1)), "and a page shut in the middle: " + s);
    await q.close();
    const r = await fresh(DESK, {["three." + id]: '[[900,"ABC"],[800,"<b>"],["x"', ["best." + id]: 700}), some_ = () => r.evaluate(() => J_ = JSON.stringify(list()));
    s = await some_(); ok(s === '[[700,""]]', "a list that cannot be read is no list, and the best score is there still: " + s);
    s = await r.evaluate(() => { flip.start(true); const g = flip.game; go(9, () => !g.coming); go(1); lose(5e6); go(4); const a = [board().on, list().length]; begin(); document.querySelectorAll("details").forEach(d => { d.open = true; }); const T = document.querySelector(".t"); T.touched(); lose(6e6); if (board().on === "count") board().stop(); go(4); return [...a, board().on, list().length, flip.touched].join(); });
    ok(s === ",1,,1,true", "the robot's score is nobody's, nor one helped from the panel for testing: " + s);
    s = await r.evaluate(() => { begin(); flip.game.S.score = 1200; flip.tick(1 / 60); dispatchEvent(new Event("pagehide")); const a = JSON.stringify(list()); flip.game.S.score = 1300; begin(); return a + JSON.stringify(list()); });
    ok(s === '[[1200,""],[700,""]][[1300,""],[700,""]]', "a best score left in the middle of its game is kept, once, with no name: " + s);

    // --- the options, against the model
    const plays = async () => { await r.evaluate(() => { begin(); }); if (!eh) { await r.evaluate(() => { const g = flip.game; for (let i = 0; i < 30; i++) g.run(1 / 60, 4); go(12, () => g.S.state === 0); }); } };
    s = await r.evaluate(() => { begin(); const g = flip.game, S = g.S, K = flip.id === "640k" ? g.D.K[140] : g.D.K, F = {"event-horizon": () => new FFSim.Sim(g.D.table, K, g.D.TAB), "640k": () => new K640.KSim(g.D.table, K, g.D.TAB), escapement: () => new ESCAPE.ESim(g.D.table, K, g.D.TAB)}[flip.id]; flip.start(false); const A = g.S, B = F(); let x = 7; for (let i = 0; i < 30000; i++) { if (i % 40 === 0) x = Math.imul(x, 1103515245) + 12345 & 0x7FFFFFFF; const k = i % 900 < 100 ? 4 : x >> 9 & 3 | (x >> 12 & 31 ? 0 : 8); A.step(k); B.step(k); if (JSON.stringify([A.snapshot(), A.ev]) !== JSON.stringify([B.snapshot(), B.ev])) return "step " + i; } return A.K === K && A.balls === 3 ? "" : "the constants are touched"; });
    ok(!s, "with every option as it was the model is the table's own, 30,000 steps " + s);
    for (const [balls, tilt, n] of [["3", "normal", 3], ["5", "strict", 2], ["5", "loose", 4]]) {
      await r.locator(`[data-opt=balls][data-to="${balls}"]`).click(); await r.locator(`[data-opt=tilt][data-to=${tilt}]`).click();
      if (balls === "5" && tilt === "strict") ok(/keeps the ones it began with/.test(await r.locator("#optsay").innerText()) && await r.evaluate(() => flip.game.S.balls === 3), "an option waits for the next game, and says so");
      await plays();
      s = await r.evaluate(() => { const g = flip.game, S = g.S, base = (flip.id === "640k" ? g.D.K[140] : g.D.K).TILT_MAX; let n = 0; S.tilt_m = S.nudge_cool = 0; while (n < 7 && !S.tilted) { n++; S.step(n & 1 ? 8 : 16); for (let i = 0; i < 41 && !S.tilted; i++) S.step(0); } const at = [n, S.K.TILT_MAX, base]; S.tilted = S.tilt_m = 0; begin(); if (flip.game.S.balls === 5) flip.game.S.ball = 3; flip.words(); const said = document.querySelector("#stats").innerText.replace(/\s+/g, " "); return [...at, flip.game.S.balls, said]; });
      ok(s[0] === n && s[1] === {strict: s[2] >> 1, normal: s[2], loose: s[2] + (s[2] >> 1)}[tilt] && s[3] === +balls && new RegExp("Ball \\d of " + balls).test(s[4]), `${balls} balls, tilt ${tilt}: nudge ${s[0]} tilts, at ${s[1]} of the table's ${s[2]}; ${s[4]}`);
    }
    s = await r.evaluate(() => { const out = []; for (const b of [3, 4, 5]) { begin(); const g = flip.game; g.S.ball = b; lose(5, false, {bonus: 0}); out.push(g.ended() ? "over" : g.S.ball); } return out.join(); }); ok(s === "4,5,over", "of five balls the third and the fourth are not the last: " + s);
    if (id === "escapement") { s = await r.evaluate(() => { begin(); const g = flip.game; g.S.ball = 4; g.S.charge = 1; g.wide = null; const a = dots(), was = g.D.pages.pages.hold; g.dots.page({...was, elements: was.elements.map(e => e.s ? {...e, s: e.s.replace("OF 3", "OF 5")} : e)}, g.D.fonts, g.D.pages.sprites, g.values(), !(Math.floor(g.now / .164) & 1)); return g.page === "hold" && a === g.dots.d.join(""); }); ok(s, "and the display says ball 4 of 5"); }
    await r.reload(); await r.waitForFunction(() => window.flip && flip.game); s = await r.evaluate(() => [...document.querySelectorAll("[data-opt][aria-pressed=true]")].map(b => b.dataset.to).join() + " " + flip.game.S.balls); ok(s === "5,loose 5", "the options are remembered: " + s);
    quiet("desk"); await r.close();

    // --- by touch
    const f = await fresh(PHONE, {["three." + id]: '[[900000,"DEF"],[250000,"GHI"]]'}); await f.evaluate(() => { begin(); lose(500000); if (board().on === "count") board().stop(); asked(); }); await f.evaluate(() => { flip.words(); flip.draw(); scrollTo(0, 0); });
    const box = await f.locator("#view").boundingBox(), mine = () => f.evaluate(() => { go(.05); return board().e.name.join("") + board().e.pos + board().on; }), tap = async x => { await f.touchscreen.tap(box.x + box.width * x, box.y + box.height * .5); return mine(); };
    s = [await tap(.9), await tap(.8), await tap(.1), await tap(.5), await tap(.05)].join(" "); ok(s === "B  0name C  0name B  0name BA 1name B< 1name", "the right side of the picture is the next letter, the left the one before, and the middle takes it: " + s);
    s = [await tap(.95), await tap(.95)].join(" "); const cdp = await f.context().newCDPSession(f); await cdp.send("Input.dispatchTouchEvent", {type: "touchStart", touchPoints: [{x: box.x + box.width * .9, y: box.y + 40}]}); await f.evaluate(() => go(1)); await cdp.send("Input.dispatchTouchEvent", {type: "touchEnd", touchPoints: []}); const h = await mine(); await f.evaluate(() => go(1));
    ok(s === "BA 1name BB 1name" && h[1] > "F" && h === await mine(), "a touch held goes on until it is let go: " + h);
    const pad_ = await f.locator("#pads .actname").innerText(); await f.locator("#pads .actname").tap(); await f.locator("#pads [data-hold='2']").tap(); await f.locator("#pads [data-hold='1']").tap(); s = await mine(); await f.locator("#pads .actname").tap(); t = await f.evaluate(() => { go(.1); flip.words(); return [board().on, JSON.stringify(list()[1]), document.querySelector("#pads .actname").textContent, document.documentElement.scrollWidth <= innerWidth].join(); });
    ok(pad_ === "Take letter" && s.endsWith("A2name") && t.startsWith(`,[${await f.evaluate(() => list()[1][0])},"B${h[1]}A"],`) && !/Take/.test(t) && t.endsWith("true"), "the three buttons do the same, and the middle one says so while it does: " + pad_ + ", " + s + ", " + t);
    quiet("phone"); await f.close();

    const spec = path.join(tmp, "lines.json"); fs.writeFileSync(spec, J(lines.map(l => l[2]))); const want_ = python("boardref", spec), off = lines.filter((l, i) => l[1] !== want_[i]).map(l => l[0]);
    ok(!off.length && lines.length > 7, `${lines.length} displays are the game's own to the dot (tests/flipper/ffhs.py's canvas): the letters, the three${eh ? ", the bonus" : ""} ${off.join("; ")}`);
  }

  if (on("page")) {
    const wait = (q, ms) => q.waitForTimeout(ms), state = q => q.evaluate(() => ({id: flip.id, robot: flip.game.robot, show: !!flip.game.show, paused: flip.paused, t: flip.game.S.t, score: flip.game.score(), hash: location.hash, title: document.title, cur: document.querySelector("#tables [aria-current]")?.hash}));
    for (const [size, o] of [["desk", DESK], ["phone", PHONE]]) {
      console.log("page: " + size);
      const q = await open("#640k", o);
      let s = await state(q);
      ok(s.id === "640k" && s.cur === "#640k" && /^640K/.test(s.title), "the address opens its table: " + s.title);
      ok(await q.evaluate(() => performance.getEntriesByType("resource").filter(e => /\/[\w-]+\.js$/.test(e.name)).length <= 1 && Object.keys(flip.data).join() === "640k"), "and only that table's file is loaded");
      for (const id of [...TABLES, ...TABLES]) {   // there and back, and there again
        await q.locator(`#tables a[href="#${id}"]`).click();
        await q.waitForFunction(i => flip.id === i && flip.game, id);
        const a = await state(q); await wait(q, 500); const b = await state(q), g = await q.locator("#goal").textContent();
        ok(a.cur === "#" + id && a.hash === "#" + id && (b.t > a.t || b.show) && g.length > 5, `the picker opens ${id}: ${g}`);
      }
      await q.evaluate(() => { location.hash = "#nothing-of-the-kind"; }); await wait(q, 400);
      ok((await state(q)).id === TABLES[0], "an address that is no table's opens the first");
      await q.goBack(); await wait(q, 400); ok((await state(q)).id === TABLES[TABLES.length - 1], "Back goes to the table before");
      ok(await q.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "nothing runs off the side");
      for (const id of TABLES) {
        await to(q, id);
        await q.locator("#auto").click(); await wait(q, 1500); s = await state(q);
        ok(s.robot && !s.show && s.t > 100, `${id}: the robot plays: ${s.t} steps`);
        if (await q.evaluate(() => !!flip.game.enter)) {                            // ATTRACT, from a game that is on and stands still
          const best = await q.evaluate(i => { flip.start(false); flip.tick(1 / 60); const g = flip.game, n = flip.best(i) + 5000; g.S.score = n; return n; }, id);
          await q.locator("#pause").click(); await wait(q, 100); await q.locator("#attract").click(); await wait(q, 700);
          const r = await q.evaluate(i => ({show: !!flip.game.show, robot: flip.game.robot, best: flip.best(i), on: document.getElementById("attract").getAttribute("aria-pressed")}), id), p = await state(q);
          ok(r.show && r.robot && r.on === "true" && !p.paused && r.best === best, `${id}: Attract goes to the show from a game that is paused, and its score is kept: ${JSON.stringify(r)}`);
          await q.keyboard.press("KeyX"); await wait(q, 300); s = await state(q);
          ok(!s.robot && !s.show, `${id}: ...and a key plays`);
          await q.locator("#auto").click(); await wait(q, 300);
        } else ok(await q.locator("#attract").isHidden(), `${id}: no show yet, and no button for one`);
        await q.evaluate(() => scrollTo(0, 0)); const box = await q.locator("#view").boundingBox();
        ok(box.y >= 0 && box.y + box.height <= o.viewport.height, `its picture is ${Math.round(box.width)} by ${Math.round(box.height)}, all of it on the first screen`);
        if (size === "phone") {
          await q.touchscreen.tap(box.x + 40, box.y + 60); await wait(q, 300);
          ok(!(await state(q)).robot, "a touch takes over");
          await wait(q, 2600);
          const act = await q.locator("#pads .actname").boundingBox(), c = await q.context().newCDPSession(q), at = [{x: act.x + act.width / 2, y: act.y + act.height / 2}];
          await c.send("Input.dispatchTouchEvent", {type: "touchStart", touchPoints: at}); await wait(q, 300);
          ok(await q.evaluate(() => flip.keys === 4), "the middle button is held while it is touched");
          await c.send("Input.dispatchTouchEvent", {type: "touchEnd", touchPoints: []}); await wait(q, 900);
          ok(await q.evaluate(() => flip.keys === 0 && own(flip.id).sent(flip.game)), "and let go, it sends the ball");
        } else {
          await q.keyboard.press("KeyQ"); await wait(q, 300);
          ok(!(await state(q)).robot, "any key takes over");
          await wait(q, 2600);
          await q.keyboard.down("Space"); await wait(q, 350); await q.keyboard.up("Space"); await wait(q, 900);
          ok(await q.evaluate(() => flip.id === "event-horizon" ? flip.game.at.PLUNGE > 0 : own(flip.id).sent(flip.game)), "Space sends the ball");
          for (const [set, L, R] of [["flip", "ArrowLeft", "ArrowRight"], ["nudge", "KeyZ", "Slash"]]) {
            await q.locator(`[data-set=${set}]`).click();
            const got = [];
            for (const [k, bit] of [[L, 1], [R, 2], ["ShiftLeft", 1], ["ShiftRight", 2], ["KeyA", 8], ["KeyD", 16], ["KeyW", 32], ...(set === "nudge" ? [["ArrowLeft", 8], ["ArrowRight", 16], ["ArrowUp", 32], ["KeyM", 2]] : [])]) { await q.keyboard.down(k); if (await q.evaluate(() => flip.keys) !== bit) got.push(k); await q.keyboard.up(k); }
            const table = await q.locator("#keys").innerText();
            ok(!got.length && await q.evaluate(() => flip.keys === 0) && (set === "flip" ? /←\s*Z/.test(table) : /←\s*→\s*↑/.test(table)), `with "${set}" every key does what the list says ${got}`);
          }
          await q.locator("[data-set=flip]").click();
          await q.keyboard.press("KeyP"); const t = (await state(q)).t; await wait(q, 200); s = await state(q); ok(s.paused && s.t === t, "P pauses"); await q.keyboard.press("KeyP"); await wait(q, 200); ok((await state(q)).t > t, "and goes on");
          if (id === "event-horizon") {
            await q.keyboard.press("KeyH"); await wait(q, 100); const a = await q.evaluate(() => [flip.game.help.page, flip.game.S.t]); await q.keyboard.press("ArrowRight"); await wait(q, 100); const b = await q.evaluate(() => [flip.game.help.page, flip.game.S.t]); await q.keyboard.press("Escape"); await wait(q, 100);
            ok(b[0] === a[0] + 1 && a[1] === b[1] && await q.evaluate(() => !flip.game.help && !flip.paused), "H opens the help, an arrow turns it, the game stands still, Esc shuts it");
          }
        }
        s = await q.evaluate(async () => { const m = document.getElementById("mute"), says = [m.textContent]; m.click(); says.push(m.textContent); m.click(); says.push(m.textContent); await new Promise(r => setTimeout(r, 500)); return [flip.snd.how, !!flip.snd.send, flip.snd.ctx.state, says.join(" / ")]; });
        ok(s[1] && s[3] === "Sound is on / Sound is off / Sound is on", "the sound is on, and its button says what is so: " + s.join(" "));
      }
      // a player's game is there when they come back, and what it had scored is kept
      await to(q, TABLES[0]); await q.locator("#play").click(); await wait(q, 1500);
      await q.evaluate(() => { flip.game.S.score = 123400; }); await to(q, TABLES[1]); await wait(q, 300);
      ok(/123,400/.test(await q.locator("#tables").innerText()), "a score is kept when the table is left in the middle of a game");
      await to(q, TABLES[0]); s = await state(q); ok(s.paused && !s.robot && s.score >= 123400, "and the game waits, paused");
      await q.locator("#play").click(); await wait(q, 300); await q.evaluate(() => { flip.game.S.score = 125000; flip.start(false); });
      ok(await q.evaluate(i => flip.best(i), TABLES[0]) === 125000, "a game started again keeps the best of the one it ends");
      await q.evaluate(() => { flip.start(true); flip.game.S.score = 9e6; }); await wait(q, 200); ok(await q.evaluate(i => flip.best(i), TABLES[0]) === 125000, "the robot's score is nobody's");
      await q.evaluate(() => { flip.start(false); document.querySelectorAll("details").forEach(d => { d.open = true; }); }); await q.locator(".t button").first().click(); await q.evaluate(() => { flip.game.S.score = 9e6; }); await wait(q, 200);
      ok(await q.evaluate(i => flip.touched && flip.best(i) === 125000, TABLES[0]), "nor is one helped from the panel for testing");
      ok(await q.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "with the panels open nothing runs off the side");
      await q.reload(); await q.waitForFunction(() => flip.game); ok(/125,000/.test(await q.locator("#tables").innerText()), "the best score is remembered");
      quiet(size);
      if (dir) for (const id of TABLES) for (const scheme of ["light", "dark"]) {
        await q.emulateMedia({colorScheme: scheme}); await to(q, id); await q.evaluate(id => { flip.hold(true); flip.start(true); if (id === "640k") { for (let i = 0; i < 5; i++) flip.game.setCard(i, 3); } const g = flip.game; for (let i = 0; i < 1100 && !(i > 500 && g.S.state === 0 && !g.msg); i++) { g.run(1 / 60, 0); } }, id);
        await shot(q, `${id}-${size}-${scheme}`); if (size === "phone") await q.screenshot({path: path.join(dir, `${id}-${size}-${scheme}-all.png`), fullPage: true}); await q.evaluate(() => flip.hold(false));
      }
      // ten tables, and as many pictures
      await q.evaluate(() => { const n = document.getElementById("tables"), a = [...n.children]; ["Clockwork", "No Carrier", "Night Shift", "Deep Dive", "Spelunk", "Paper Round", "Thunder Alley", "Zero Hour"].slice(a.length - 2).forEach((t, i) => { const c = a[i % a.length].cloneNode(true); c.removeAttribute("aria-current"); c.querySelector("b").textContent = t; c.querySelector("span").textContent = i % 3 ? "Best 1,234,560" : "Not played yet"; n.append(c); }); });
      const ten = await q.evaluate(() => { scrollTo(0, 0); const n = document.getElementById("tables"), v = document.getElementById("view").getBoundingClientRect(); return [document.documentElement.scrollWidth <= innerWidth, n.children.length, Math.round(n.getBoundingClientRect().height), v.bottom <= innerHeight, [...n.querySelectorAll("b")].filter(b => b.scrollWidth > b.clientWidth + 1).length]; });
      ok(ten[0] && ten[1] === 10 && ten[3] && !ten[4], "ten tables in the picker: no name cut, the picture still on the first screen: " + ten.join()); await shot(q, "ten-" + size);
      quiet(size + ", ten tables"); await q.close();
    }
    // a file that does not come: said, and asked for again
    let no = true;
    const q = await (await browser.newContext(DESK)).newPage(); await q.route(/^https?:/, r => r.fulfill({status: 200, contentType: "text/css", body: ""})); await q.route(/640k\.js$/, r => no ? r.abort() : r.continue());
    await q.goto(URL_ + "#640k"); await q.waitForSelector("#note button");
    ok(/640K did not load/.test(await q.locator("#note").innerText()), "a table whose file does not come says so"); no = false;
    await q.locator("#note button").click(); await q.waitForFunction(() => flip.game); ok(await q.evaluate(() => flip.id === "640k"), "and Try again gets it");
    // two chosen in a breath: the last one wins
    const f = await open("", DESK); await f.evaluate(async () => { location.hash = "#640k"; await new Promise(r => setTimeout(r, 1)); location.hash = "#event-horizon"; }); await f.waitForTimeout(1200); ok((await state(f)).id === "event-horizon" && !(await f.locator("#note").isVisible()), "two tables chosen in a breath: the last is the one that opens"); quiet("page");
  }
  await browser.close();
  fs.rmSync(tmp, {recursive: true, force: true});
  console.log(bad ? bad + " FAILED" : "all of it holds; " + fs.readdirSync(SITE).map(f => f + " " + fs.statSync(path.join(SITE, f)).size).join(", ") + " bytes");
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
