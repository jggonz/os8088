/* 640K's displays as the page has them (docs/plans/floppy-flipper/k640/k640.html, which the owner has played), an
 * image at a time: what tests/flipper/ffk2.py --displays holds the guest's to.
 *
 *     node ffkpage.js < {"card", "rate", "per" (4), "images", "seed", "stage": [[image, {field: value}], ...],
 *                        "hold": [[first, last, keys], ...]}  > JSON
 *
 * The page's own scripts run as they are, without a browser: its model steps, its player holds the keys, its
 * event(), tickPages() and drawDots() say what the display shows. For each image: the keys, the page's name and
 * its dots in both halves of the blink, the model's state, and the clip over it with its frame and dots, two bits a dot. A stage's fields are written into the
 * model before that image's steps, as the test writes them into the guest's ("to": an event's name, or name:argument - the ball where a
 * game played before found it an image before that event); `hold`: keys instead of the player's. */
"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm");
const html = fs.readFileSync(path.join(__dirname, "../../docs/plans/floppy-flipper/k640/k640.html"), "utf8");
const parts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)];
const data = parts.find(p => /id="data"/.test(p[1]))[2], code = parts.filter(p => !/id="data"/.test(p[1])).map(p => p[2]);
globalThis.window = globalThis;
for (const c of code.slice(0, -1)) vm.runInThisContext(c);          // (all but the last: the DOM)
(async () => {
  const q = JSON.parse(fs.readFileSync(0, "utf8")), M = globalThis.K640;
  const g = await globalThis.K640Page.Game.load(JSON.parse(data));
  g.reset(q.rate, false);
  const own = JSON.parse(fs.readFileSync(path.join(__dirname, "../../docs/plans/floppy-flipper/k640/clips/kscenes.json"))).video_card_words[q.card];  // (what a VIDEO card brings on a CGA and a Hercules)
  if (own) for (const k of [1, 2, 3]) g.pages["video" + k].elements.find(e => e.y === 11).s = own[k - 1];
  const Bot = g.bot.constructor, out = [], frames = [], at = new Map();
  g.bot = new Bot(g.S, q.seed);
  const pack = () => {
    const b = Buffer.alloc(384);
    for (let i = 0; i < 1536; i++) b[i >> 2] |= (g.dots[i] & 3) << (6 - 2 * (i & 3));
    const h = b.toString("hex");
    if (!at.has(h)) { at.set(h, frames.length); frames.push(h); }
    return at.get(h);
  };
  // where the ball is an image before each event a stage wants
  const want = new Set(q.stage.map(s => s[1].to).filter(Boolean)), found = {};
  if (want.size) {
    const S = new M.KSim(g.D.table, g.D.K[q.rate], g.D.TAB), bot = new Bot(S, 4);
    let left = want.size;
    for (let i = 0; i < 400000 && left; i++) {
      if (S.state === M.ST_OVER) S.reset();
      S.cards[3] = S.gate = (i >> 11) + 1 & 1; S.save_t = 0;      // (the drive open, or shut; a ball that is lost is lost)
      const k = bot.keys() & 7, was = {x: S.x, y: S.y, vx: S.vx, vy: S.vy, state: S.state, bug_i: S.bug_i, fp: S.fp.join()};
      for (let j = 0; j < q.per; j++) {
        S.step(k);
        for (const e of S.ev) {
          for (const n of [M.EV_NAMES[e >> 8], M.EV_NAMES[e >> 8] + ":" + (e & 7)]) if (want.has(n) && !found[n] && was.state === M.ST_PLAY && (was.fp === "0,0,0,0" || was.y < 45000)) {
            found[n] = Object.assign({}, was, n === "CHIP" ? {drops: 1 << (e & 255)} : {}); delete found[n].fp; left--;
          }
        }
      }
    }
    if (left) throw Error("never met: " + [...want].filter(n => !found[n]));
  }
  const stage = q.stage.map(([i, f]) => { f = Object.assign({}, f.to ? found[f.to] : {}, f); delete f.to; return [i, f]; });
  g.now = 0;
  const said = [];                                 // the message that is up and the seconds it has left
  const heard = [];                                // what it asks of the sound, an image at a time
  let ops = [], drove = -1e9;
  g.sound = (...m) => { ops.push(m[0] === "fx" || m[0] === "fxlate" ? [m[0], g.D.sfx[m[1]]] : m); };
  for (let i = 0; i < q.images; i++) {
    ops = [];
    if (g.S.state === M.ST_DRIVE) drove = i;        // (a read the game began itself: a staged one waits till the ball could be back)
    for (const s of stage) if (s[0] === i && "next_mode" in s[1] && i - drove < q.rate / q.per) s[0]++;
    for (const [at, f] of stage) if (at === i) {
      for (const k in f) Array.isArray(f[k]) ? g.S[k].splice(0, 5, ...f[k]) : g.S[k] = f[k];
      if ("clip" in f && f.clip !== g.clip) { g.clip = f.clip; g.clip0 = g.S.t; g.clipK = -1; }   // (a hold a stage cuts short: step() sees a clip end only within a step, and the drive's noises ran on)
      if ("x" in f) { g.S.reg = 0; g.S.fside = [0, 0, 0, 0]; }
    }
    const h = q.hold.find(([a, b]) => i >= a && i < b), keys = h ? h[2] : g.bot.keys() & 7;
    // (a message whose last image is over is gone for this one's events, as in the engine: the page counts it off after them, and
    // what a hit in that very image says was not said there)
    if (g.msg && g.shown === g.msg && !g.halted && !g.queue.length && g.msg.left <= q.per / q.rate + 2e-9) g.msg = null;
    for (let j = 0, n = g.S.steps_a_frame(); j < n; j++) g.step(keys);              // (five in Turbo, as the image begins)
    const S = g.S, x = S.x;
    heard.push(ops);
    g.halted = S.state === M.ST_FREEZE && S.clip === 5;
    g.tickPages(q.per / q.rate + 1e-9);            // (the bonus's ticks are its; and 90 thirtieths are three seconds: without the hair a page stood 91)
    const both = () => [0, 1].map(lit => { g.now = lit * 0.164 + 0.001; g.drawDots(); return pack(); });
    let clip = 0;                                  // the clip's frame when one shows, and the page behind it
    const f = both(), on = g.clipOn(), shown = g.shown;
    if (on) { clip = g.page + " " + g.clipFrame(); g.clipOn = () => false; if (S.state === M.ST_CARRY && !S.path) { g.pageNow = () => "onbus"; S.x = 152 * 256; } }
    const p = on ? both() : f, page = g.page;      // (the launch: the guest has the bus's page ready there)
    if (on) { delete g.clipOn; delete g.pageNow; g.shown = shown; S.x = x; }
    g.now = 1e6; said.push(g.msg ? [g.msg.page, g.msg.left] : ["", 0]);
    out.push([keys, page, p[0], p[1], S.state, S.x, S.y, S.score, clip, f[0],
      [S.vx, S.vy, S.pch, S.pcv, S.bug_i, S.bug_on, S.band, S.kickback, S.gate, S.lit, S.drops, ...S.cards]]);
  }
  process.stdout.write(JSON.stringify({said, heard, images: out, frames, stage, pages: Object.keys(g.seen.pages), clips: g.seen.clips}));
})();
