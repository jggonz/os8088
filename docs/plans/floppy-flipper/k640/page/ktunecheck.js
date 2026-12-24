/* ../k640-tuning.html, proved in a real browser (kwebcheck.js is the pattern).
 *
 *     node ktunecheck.js [SHOTDIR]
 *
 *   every combination: switched to, its model held to ksim.py's on klayout.py's own table of that name for 3,000 steps
 *   (at 140, 120 and 100 by turns), then two minutes of the script; the clashing switches are grey and say why; the
 *   switches do it by hand; no best score is kept; no page error. Exit 1 when anything fails. */
"use strict";
const fs = require("fs"), os = require("os"), path = require("path"), {execFileSync} = require("child_process");
let pw; try { pw = require("playwright"); } catch { pw = require(path.join(execFileSync("npm", ["root", "-g"]).toString().trim(), "playwright")); }
const UP = path.join(__dirname, ".."), HTML = path.join(UP, "k640-tuning.html"), tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ktune-")), dir = process.argv[2];
let bad = 0;
const ok = (c, s) => { console.log((c ? "  ok    " : "  FAIL  ") + s); if (!c) bad++; };

(async () => {
  const browser = await pw.chromium.launch(), errors = [], p = await (await browser.newContext({viewport: {width: 1240, height: 1100}, colorScheme: "dark"})).newPage();
  await p.route(/^https?:/, r => r.abort());
  p.on("pageerror", e => errors.push(String(e.stack || e)));
  p.on("console", m => { if (m.type() === "error" && !/ERR_FAILED/.test(m.text())) errors.push(m.text()); });
  await p.goto("file://" + HTML);
  await p.waitForFunction(() => window.ktune && window.k640, null, {timeout: 20000}).catch(e => { throw Error("the page did not start: " + (errors[0] || e)); });
  await p.evaluate(() => k640.hold(true));
  ok(fs.statSync(HTML).size < 3 << 20, "the page is " + fs.statSync(HTML).size + " bytes");
  const T = await p.evaluate(() => ({sets: Object.keys(ktune.T.sets), names: ktune.names, clash: ktune.T.clash, rules: ktune.names.filter(n => ktune.T.changes[n].rule)}));
  const names = ["now"].concat(T.sets), all = names;
  const f = path.join(tmp, "traces.json");
  execFileSync("python3", ["-B", "-c", `import json,sys
import multiprocessing as mp
import kchecks, klayout, ktable, ktrace
def one(a):
    n, rate = a
    kchecks.TABLE = ktable.in_memory(klayout.layout(n))
    S, keys, snaps, ev, kinds = ktrace.record(3000, 8, rate)
    return n, dict(rate=rate, keys=keys, snaps=snaps, events=ev, fields=len(S.snapshot()))
if __name__ == "__main__":
    names = sys.argv[2].split(",")
    with mp.Pool(4) as p:
        json.dump(dict(p.map(one, [(n, (140, 120, 100)[i % 3]) for i, n in enumerate(names)], 1)), open(sys.argv[1], "w"))`, f, all.join(",")], {cwd: UP, maxBuffer: 1 << 28});
  const tr = JSON.parse(fs.readFileSync(f, "utf8"));
  for (const n of all) {
    const r = await p.evaluate(async ([n, a]) => {
      await ktune.set(n === "now" ? [] : n.split("+"));
      if (ktune.nameOf() !== n) return "the page calls it " + ktune.nameOf();
      const D = k640.game.D, S = new K640.KSim(D.table, D.K[a.rate], D.TAB);
      for (let t = 0; t < a.keys.length; t++) {
        if (S.state === K640.ST_OVER && !(S.fp[0] | S.fp[1] | S.fp[2] | S.fp[3])) S.reset();
        S.step(a.keys[t]);
        const s = S.snapshot();
        for (let i = 0; i < a.fields; i++) if (s[i] !== a.snaps[t * a.fields + i]) return "step " + t + ", field " + i;
        if (JSON.stringify(S.ev) !== JSON.stringify(a.events[t])) return "step " + t + ", events";
      }
      k640.start(true);
      for (let i = 0; i < 60 * 120; i++) { k640.game.run(1 / 60, 0); if (i % 40 === 0) k640.draw(); }
      return "";
    }, [n, tr[n]]);
    ok(!r, n + ": the model is ksim.py's for 3,000 steps, and two minutes of the script " + r);
    if (dir) {
      fs.mkdirSync(dir, {recursive: true});
      const png = await p.evaluate(() => {                 // the table alone, a dot a pixel, every card in
        const g = k640.game, c = document.createElement("canvas"), x = c.getContext("2d");
        k640.start(false); g.run(0.05, 0); [0, 1, 2, 3, 4].forEach(i => g.setCard(i, 3)); g.S.state = 1; g.render(); for (let i = 0; i < 90; i++) g.run(1 / 60, 0);
        c.width = 320; c.height = 600;
        const im = x.createImageData(320, 600);
        g.render(); g.paint(new Uint32Array(im.data.buffer)); x.putImageData(im, 0, 0);
        return c.toDataURL("image/png").split(",")[1];
      });
      fs.writeFileSync(path.join(dir, n + ".png"), Buffer.from(png, "base64"));
    }
  }
  for (const on of [[], ["E"], ["A2", "B", "C", "D", "E"]]) {       // RETRY: three straight falls by hand, the flippers down
    const r = await p.evaluate(async on => {
      await ktune.set(on);
      const S = k640.game.S, out = [], E = K640.EV, ends = [];
      S.balls = 9;
      for (let k = 0; k < 3; k++) {
        S.state = 0; S.x = 160 * 256; S.y = Math.floor(480 * 307.2); S.vx = 0; S.vy = 700; S.fresh = 0; S.save_t = 0; S.band = 0; S.reg = 0; S.T = Object.assign({}, S.T);
        for (let i = 0; i < 200 && S.state === 0; i++) { S.step(0); if (S.ev.some(e => e >> 8 === E.SAVED)) out.push("saved"); if (S.ev.some(e => e >> 8 === E.BALLEND)) out.push("lost"); }
      }
      return out.join(" ");
    }, on);
    if (!on.includes("D")) ok(r === (on.includes("E") ? "saved lost saved" : "lost lost lost"), (on.join("+") || "now") + ": three balls straight through: " + r);
    else { await p.evaluate(() => { k640.start(true); for (let i = 0; i < 60 * 120; i++) k640.game.run(1 / 60, 0); }); ok(true, on.join("+") + ": two minutes of the script"); }
  }
  await p.evaluate(() => ktune.set([]));
  for (const c of T.clash) {
    await p.click(`#tunes [data-n="${c.pair[0]}"]`);
    await p.waitForFunction(n => k640 && ktune.on.has(n), c.pair[0]);
    const g = await p.evaluate(n => { const b = document.querySelector(`#tunes [data-n="${n}"]`); return [b.disabled, b.querySelector("small").textContent]; }, c.pair[1]);
    ok(g[0] && g[1] === c.why, `with ${c.pair[0]} on, ${c.pair[1]} is grey: "${g[1]}"`);
    await p.click(`#tunes [data-n="${c.pair[0]}"]`);
  }
  ok(await p.evaluate(() => ktune.nameOf()) === "now", "switched off again it is the table as it is");
  ok(await p.evaluate(() => { const g = k640.game; k640.start(false); g.S.score = 2e6; g.S.state = 4; g.event(K640.EV.GAMEOVER, 0, {score: 0}); return localStorage.getItem("k640.high") === null; }), "a best score is not kept");
  if (dir) { await p.evaluate(() => { ktune.set([]); }); await p.screenshot({path: path.join(dir, "page.png")}); await p.setViewportSize({width: 390, height: 844}); await p.screenshot({path: path.join(dir, "phone.png")}); }
  ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "no sideways scroll at " + (dir ? 390 : 1240) + " wide");
  ok(!errors.length, "no page error " + errors.slice(0, 3).join(" | "));
  await browser.close();
  console.log(bad ? "FAILED: " + bad : "k640-tuning.html: all right");
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
