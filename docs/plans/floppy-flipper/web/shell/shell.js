/* THE PAGE round any table: which table, the loop, keys and touch, the sound's plumbing, the words beside the picture.
 *
 * It knows nothing of any one table. A table is a file of its own, <id>.js, loaded by a script tag when it is chosen (so it
 * works from a folder and from a server alike); it calls Flip.table(id, what it is) and Flip.data(id, its data), and
 * README.md says what the page asks of it.
 */
(function () {
  "use strict";
  const {W, H, VIEW, commas, b64} = window.FlipKit, $ = i => document.getElementById(i), make = (t, o, ...kids) => { const e = Object.assign(document.createElement(t), o); e.append(...kids); return e; };
  const defs = {}, data = {}, games = {};
  window.Flip = {table(id, def) { defs[id] = def; }, data(id, d) { data[id] = d; }};
  const store = {get: (k, d) => { try { const v = localStorage.getItem("flipper." + k); return v === null ? d : v; } catch { return d; } }, set: (k, v) => { try { localStorage.setItem("flipper." + k, v); } catch { /* a private window */ } }};
  const links = [...document.querySelectorAll("#tables a")], IDS = links.map(a => a.hash.slice(1)), NAME = id => links[IDS.indexOf(id)].querySelector("b").textContent;
  let id = null, def = null, game = null, paused = false, keys = 0, last = 0, over = 0, shown = 0, handled = false, touched = false, panel = null, turn = 0;

  const TOUCH = matchMedia("(pointer:coarse)").matches, hand = t => TOUCH ? t.replace(/Press a(ny)? key/, "Touch the picture").replace("first key", "first touch") : t;      // a phone has no keys

  // ---- the best scores: a player's own, kept as they are made ---------------------------------------------------------
  const best = i => +store.get("best." + i, 0) || 0;
  function keep() {                                // a best score is written as soon as it is one: a game left half way loses nothing
    if (!game || game.robot || touched) return;
    const n = game.score();
    if (n > best(id)) { store.set("best." + id, n); marks(); }
  }
  function marks() { links.forEach((a, i) => { const n = best(IDS[i]); a.querySelector("span").textContent = n ? "Best " + commas(n) : "Not played yet"; }); }

  // ---- the sound: silent until the first key or button, as a browser asks ----------------------------------------------
  const snd = {ctx: null, how: "", node: null, send: null, on: store.get("sound", "1") === "1", arm: store.get("card", "fm") === "spk" ? "spk" : "fm",
    async wake() {
      if (this.ctx) { this.ctx.resume?.(); says(); return; }
      const A = window.AudioContext || window.webkitAudioContext;
      if (!A) return;
      const ctx = this.ctx = new A({latencyHint: "interactive"});
      ctx.resume?.();
      says();
      const src = "const L=(" + window.FlipSoundLib + ")();registerProcessor('flip',class extends AudioWorkletProcessor{constructor(o){super();this.e=new L.Engine(sampleRate,o.processorOptions);this.port.onmessage=m=>{if(m.data[0]==='end')this.z=1;else this.e.op(m.data)}}process(i,o){this.e.render(o[0][0]);return !this.z}})";
      try {
        try { await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([src], {type: "text/javascript"}))); }
        catch { await ctx.audioWorklet.addModule("data:text/javascript;base64," + btoa(src)); }
        this.how = "worklet";
      } catch { this.how = "script"; }             // where a page may make no worklet: the same engine on the page's own thread
      this.plug();
    },
    plug() {                                       // the chosen table's bank and songs, and the tune its game is in now
      if (!this.how) return;
      if (this.node) { this.send(["end"]); this.node.disconnect(); this.node = this.send = null; }
      if (!game) return;
      const m = data[id].music, o = {snd: b64(m.snd), songs: Object.fromEntries(Object.entries(m.songs).map(([k, v]) => [k, b64(v)]))}, ctx = this.ctx;
      if (this.how === "worklet") { const n = this.node = new AudioWorkletNode(ctx, "flip", {numberOfInputs: 0, outputChannelCount: [1], processorOptions: o}); this.send = q => n.port.postMessage(q); }
      else { const e = new (window.FlipSoundLib().Engine)(ctx.sampleRate, o), n = this.node = ctx.createScriptProcessor(1024, 0, 1); n.onaudioprocess = ev => e.render(ev.outputBuffer.getChannelData(0)); this.send = q => { if (q[0] !== "end") e.op(q); }; }
      this.node.connect(ctx.destination);
      for (const q of [["on", this.on], ["arm", this.arm], ...game.tune()]) this.send(q);
      if (still()) this.send(["pause", true]);
    }};
  function says() {                                // what is so, in words: silent till the first key, on, or off
    $("mute").textContent = !snd.on ? "Sound is off" : snd.ctx ? "Sound is on" : hand("Sound starts with the first key");
    $("mute").setAttribute("aria-pressed", snd.on && !!snd.ctx);
    for (const a of ["fm", "spk"]) $(a).setAttribute("aria-pressed", a === snd.arm);
  }
  function mute() { if (snd.ctx || !snd.on) { snd.on = !snd.on; store.set("sound", snd.on ? "1" : "0"); } snd.wake(); snd.send?.(["on", snd.on]); says(); }
  function card(a) { snd.arm = a; store.set("card", a); snd.wake(); snd.send?.(["arm", a]); says(); }

  // ---- a game ----------------------------------------------------------------------------------------------------------
  const still = () => paused || !!(game && game.help);
  function start(robot) {
    if (!game) return;
    keep();
    if (game.help) game.closeHelp();
    game.best = best(id); touched = false; game.start(robot);
    paused = false; over = shown = 0; let_go(); snd.send?.(["pause", false]); said();
  }
  function pause(p) { if (!game) return; paused = p; let_go(); snd.send?.(["pause", still()]); said(); }
  function help(on) {
    if (!game || !game.openHelp) return;
    if (on) game.openHelp(rows().filter(r => r.short).map(r => [r.short, r.codes.map(c => LABEL[c] || c.slice(3)).join(", ") + (r.tip || "")])); else game.closeHelp();
    let_go(); snd.send?.(["pause", still()]); said();
  }
  function said() {
    const mine = game && !game.robot;
    $("auto").setAttribute("aria-pressed", !!game && game.robot && !game.show); $("play").setAttribute("aria-pressed", !!mine); $("play").textContent = mine ? "Start again" : "Play";
    $("pause").setAttribute("aria-pressed", paused); $("help").setAttribute("aria-pressed", !!(game && game.help)); words();
  }

  // ---- which table: the address says ------------------------------------------------------------------------------------
  const fetched = {};
  function fetchTable(i) {                         // its file, once; a failure is forgotten, so that it can be asked for again
    return fetched[i] || (fetched[i] = new Promise((yes, no) => {
      const s = make("script", {src: i + ".js"});
      s.onload = () => defs[i] && data[i] ? yes() : no(Error("the file holds no table"));
      s.onerror = () => no(Error("the file did not load"));
      document.head.append(s);
    }).catch(e => { delete fetched[i]; throw e; }));
  }
  function note(t, ...more) { $("note").hidden = !t; $("note").replaceChildren(...(t ? [t, ...more] : [])); }
  async function open(i) {
    if (i === id) return;
    const mine = ++turn;
    keep();
    if (game) { if (game.help) game.closeHelp(); if (!game.robot && !game.ended()) game.waits = true; }       // a game you leave waits for you
    id = i; def = game = panel = null; paused = false; over = shown = 0; let_go(); snd.plug();
    links.forEach((a, k) => { if (IDS[k] === i) { a.setAttribute("aria-current", "page"); a.scrollIntoView({block: "nearest", inline: "nearest"}); } else a.removeAttribute("aria-current"); });
    $("name").textContent = NAME(i); document.title = NAME(i) + " - Floppy Flipper"; store.set("table", i);
    for (const c of [vx, wx]) { c.fillStyle = "#000"; c.fillRect(0, 0, W, c.canvas.height); }
    for (const e of ["goal", "who"]) $(e).textContent = "";
    note("Loading " + NAME(i) + "…");
    try { await fetchTable(i); if (!games[i]) { const g = await defs[i].load(data[i]); games[i] = games[i] || g; } }
    catch (e) {
      if (mine !== turn) return;
      console.error(e);
      id = null;
      note(NAME(i) + " did not load.", make("button", {type: "button", textContent: "Try again", onclick: () => open(i)}));
      return;
    }
    if (mine !== turn) return;                     // another was chosen while this one came
    def = defs[i]; game = games[i]; size(game.height || H); note("");
    game.sound = (...m) => { if (game === games[i] && snd.send) snd.send(m); };
    if (game.robot) game.best = best(i);
    if (game.waits) { game.waits = false; paused = true; }
    touched = !!game.touched;
    dress(); snd.plug(); said(); draw(); keep();
  }
  function hash() { const i = location.hash.slice(1); open(IDS.includes(i) ? i : IDS.includes(store.get("table")) && !i ? store.get("table") : IDS[0]); }

  /* the table's own words, keys and panels */
  function dress() {
    const r = document.documentElement.style, [a, b] = def.accent;
    r.setProperty("--on", a); r.setProperty("--onedge", b);
    document.querySelectorAll(".actname").forEach(e => { e.textContent = def.act.name; });
    $("about").innerHTML = def.about; $("howto").replaceChildren(...def.play.map(t => make("li", {textContent: t})));
    $("touch").textContent = "On a touch screen, use the big buttons, or press the left or right half of the picture." + (def.touch ? " " + def.touch : "");
    $("help").hidden = !game.openHelp;
    $("stats").replaceChildren(...[...def.stats(game), ["Best", ""]].map(([k]) => make("div", {}, make("dt", {textContent: k}), make("dd"))));
    $("more").replaceChildren();
    const g = game, section = t => { const d = make("details", {}, make("summary", {textContent: t})); $("more").append(d); return d; };
    if (def.extras) def.extras(section, g, {get: (k, d) => store.get(id + "." + k, d), set: (k, v) => store.set(id + "." + k, v)});
    if (def.test) {
      const box = section("For testing");
      box.className = "t"; box.touched = () => { touched = g.touched = true; snd.wake(); if (paused) pause(false); };
      box.append(make("p", {textContent: "A game helped from here keeps no best score."}));
      panel = def.test(box, g, (title, items) => {
        if (title) box.append(make("h3", {textContent: title}));
        box.append(make("div", {className: "row"}, ...items.map(q => Array.isArray(q) ? make("button", {type: "button", textContent: q[0], onclick: () => { if (g.show) start(true); box.touched(); q[1](); said(); }}) : q)));
      }) || null;
    }
    keyTable();
  }

  // ---- keys and touch ------------------------------------------------------------------------------------------------
  /* TWO SETS, as the game has: with one the arrows are the flippers, with the other they nudge and every key is the game's.
   * The table under "Keys", the help pages' first page and what a key does are all read from rows(). */
  const SETS = {flip: {left: ["ArrowLeft", "KeyZ", "ShiftLeft"], right: ["ArrowRight", "Slash", "ShiftRight"], nudge: [["KeyA"], ["KeyD"], ["KeyW"]], mute: "KeyM"},
    nudge: {left: ["KeyZ", "ShiftLeft"], right: ["Slash", "KeyM", "ShiftRight"], nudge: [["ArrowLeft", "KeyA"], ["ArrowRight", "KeyD"], ["ArrowUp", "KeyW"]], mute: "KeyN"}};
  const LABEL = {ArrowLeft: "←", ArrowRight: "→", ArrowUp: "↑", ArrowDown: "↓", ShiftLeft: "left Shift", ShiftRight: "right Shift", Slash: "/", Space: "Space", Escape: "Esc", Enter: "Enter"};
  const CMD = {pause: () => pause(!paused), mute, help: () => help(true)};
  let set = store.get("keys") === "nudge" ? "nudge" : "flip", KEY = {}, PAGE = {};
  const down = {}, pads = {};
  function rows() {
    const s = SETS[set], act = set === "nudge" && def.act.game || def.act.keys, n = s.nudge;
    return [{codes: s.left, bit: 1, does: def.flippers[0], short: / and /.test(def.flippers[0]) ? "LEFT FLIPPERS" : "LEFT FLIPPER"}, {codes: s.right, bit: 2, does: def.flippers[1], short: "RIGHT FLIPPERS"},
      {codes: act, bit: def.act.bit, does: def.act.does, short: def.act.short, tip: def.act.tip},
      {codes: n[0].map((q, i) => [n[0][i], n[1][i], n[2][i]]).flat(), bits: [8, 16, 32], does: "nudge left, right, up. Too much is a tilt", short: "NUDGE"},
      {codes: ["KeyP"], cmd: "pause", does: "pause", short: "PAUSE"}, ...(game.openHelp ? [{codes: ["KeyH"], cmd: "help", does: "help pages", short: "THESE PAGES"}] : []), {codes: [s.mute], cmd: "mute", does: "sound", short: "SOUND"}];
  }
  function keyTable() {
    KEY = {}; PAGE = {Escape: "pause"};
    const list = rows();
    for (const r of list) r.codes.forEach((c, i) => { if (r.cmd) PAGE[c] = r.cmd; else KEY[c] = r.bits ? r.bits[i % 3] : r.bit; });
    $("keys").replaceChildren(...list.map(r => make("tr", {}, make("td", {}, ...r.codes.map(c => make("kbd", {textContent: LABEL[c] || c.slice(3)}))), make("td", {textContent: r.does}))));
    document.querySelectorAll("[data-set]").forEach(b => b.setAttribute("aria-pressed", b.dataset.set === set));
  }
  function rekey() { let k = 0; for (const c in down) k |= down[c]; for (const c in pads) k |= pads[c]; keys = k; }
  function let_go() { for (const c in down) delete down[c]; for (const c in pads) delete pads[c]; keys = 0; }
  function press(bit) {                            // true: the press was spent, on going on, on a new game or on a page of help
    snd.wake();
    if (!game) return true;
    if (game.help) { if (bit & 3) game.turnHelp(bit & 1 ? -1 : 1); else help(false); return true; }
    if (paused) { pause(false); return true; }
    if (game.robot) { start(false); return true; }
    if (game.ended()) { if (over > 1.5) start(false); return true; }
    game.tap(bit);
    return false;
  }
  addEventListener("keydown", e => {
    const c = e.code, t = e.target.tagName;
    if (!game || e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(t)) return;
    if (/^(BUTTON|A|SUMMARY)$/.test(t) && (c === "Space" || c === "Enter")) return;
    if (game.help) {                               // every key is help's while it is open
      const by = {ArrowLeft: -1, ArrowRight: 1}[c] || {1: -1, 2: 1}[KEY[c]];
      if (by || c === "KeyH" || c === "Escape") { e.preventDefault(); if (!e.repeat) { if (by) game.turnHelp(by); else help(false); } }
      return;
    }
    if (PAGE[c]) { if (!e.repeat) { snd.wake(); CMD[PAGE[c]](); } e.preventDefault(); return; }
    let k = KEY[c];
    if (!k && /^(Key|Digit|Enter|Numpad|Period|Comma|Semicolon|Quote)/.test(c)) k = game.robot || paused || game.ended() ? 64 : def.any ? def.any(game) : 0;       // any key begins a game, or goes on with one
    if (!k) return;
    e.preventDefault();
    if (e.repeat || down[c]) return;
    if (!press(k)) { down[c] = k; rekey(); }
  });
  addEventListener("keyup", e => { delete down[e.code]; if (e.shiftKey === false) { delete down.ShiftLeft; delete down.ShiftRight; } rekey(); });
  addEventListener("blur", let_go);
  addEventListener("pagehide", keep);
  document.addEventListener("visibilitychange", () => { if (document.hidden) { keep(); if (game && !game.robot && !paused && !game.ended()) pause(true); } if (snd.ctx) document.hidden ? snd.ctx.suspend() : snd.ctx.resume(); });
  const view = $("view"), whole = $("whole"), focus = () => view.focus({preventScroll: true});
  function holds(e, bit) {                         // an element that is a key while it is pressed
    e.addEventListener("pointerdown", ev => { ev.preventDefault(); try { e.setPointerCapture(ev.pointerId); } catch { /* it has gone already */ } const k = typeof bit === "function" ? bit(ev) : bit; if (!press(k)) { pads[ev.pointerId] = k; rekey(); } });
    for (const t of ["pointerup", "pointercancel"]) e.addEventListener(t, ev => { delete pads[ev.pointerId]; rekey(); });
    e.addEventListener("contextmenu", ev => ev.preventDefault());
  }
  holds(view, ev => { focus(); const r = view.getBoundingClientRect(); return ev.clientX < r.left + r.width / 2 ? 1 : 2; });
  document.querySelectorAll("[data-hold]").forEach(b => {
    const k = +b.dataset.hold;
    holds(b, k);
    b.addEventListener("keydown", e => { if ((e.code === "Space" || e.code === "Enter") && !e.repeat) { e.preventDefault(); if (!press(k)) { pads.key = k; rekey(); } } });
    b.addEventListener("keyup", () => { delete pads.key; rekey(); });
  });
  const button = (i, f) => $(i).addEventListener("click", e => { f(); if (e.detail) focus(); });       // after the mouse, the keys are the game's again
  button("play", () => { snd.wake(); start(false); }); button("auto", () => { snd.wake(); start(true); }); button("pause", () => { snd.wake(); if (game && game.help) help(false); else pause(!paused); }); button("help", () => { snd.wake(); help(!game?.help); });
  button("mute", mute); button("fm", () => card("fm")); button("spk", () => card("spk"));
  document.querySelectorAll("[data-set]").forEach(b => b.addEventListener("click", () => { set = b.dataset.set; store.set("keys", set); let_go(); if (def) keyTable(); }));
  links.forEach(a => a.addEventListener("click", () => { snd.wake(); }));
  addEventListener("hashchange", hash);

  // ---- the words beside the picture ----------------------------------------------------------------------------------
  const text = (e, t) => { t = hand(t); if (e.textContent !== t) e.textContent = t; };
  function words() {
    if (!game) return;
    text($("goal"), game.help ? TOUCH ? "Help. Left and Right turn the page; " + def.act.name + " goes back." : "Help. The arrows or the flippers turn the page; H goes back." : paused ? "Paused. Press a key to go on." : def.goal(game));
    text($("who"), game.show ? "A script plays when nobody does." : game.robot ? "A script is playing. Press a key to take over." : touched ? "You are playing, with help: this game keeps no best score." : "You are playing.");
    const v = [...def.stats(game).map(s => s[1]), commas(best(id))];
    $("stats").querySelectorAll("dd").forEach((e, i) => text(e, v[i]));
    if (panel) panel();
  }

  // ---- the loop ------------------------------------------------------------------------------------------------------
  const vx = view.getContext("2d"), wx = whole.getContext("2d"), tube = new ImageData(W, VIEW), tout = new Uint32Array(tube.data.buffer);
  let img, out;
  function size(h) {                               // a table's own height, in lines; a line is 1.2 pixels wide
    whole.height = h; whole.style.aspectRatio = W + " / " + h * 1.2;
    img = new ImageData(W, h); out = new Uint32Array(img.data.buffer);
  }
  function draw() {
    if (!game) return;
    game.render(); game.paint(out);
    const top = game.top(), sx = game.sway ? game.sway() : 0;
    if (game.paintTube && game.paintTube(tout)) vx.putImageData(tube, 0, 0);
    else { vx.putImageData(img, sx, -top); if (sx) { vx.fillStyle = "#000"; vx.fillRect(sx > 0 ? 0 : W + sx, 0, Math.abs(sx), VIEW); } }
    wx.putImageData(img, 0, 0); wx.strokeStyle = "#fff"; wx.lineWidth = 2; wx.strokeRect(1, top + 1, W - 2, VIEW - 2);
  }
  function tick(dt) {
    if (!paused) game.run(dt, keys);
    if (game.ended() && !paused && !game.help) {    // between games: the table's show, if it has one, and then a game that plays itself
      over += dt;
      if (game.enter ? over > 5 : over > (game.robot ? 9 : 60)) { keep(); if (game.enter) { game.enter(); over = 0; said(); } else start(true); }
    } else over = 0;
    if (game.show && !game.help) { shown += dt; if (shown > (game.showFor || 26)) start(true); } else if (!game.show) shown = 0;
  }
  let n = 0;
  function loop(now) {
    requestAnimationFrame(loop);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (handled || !game) return;
    if (dt > 0) tick(dt);
    draw();
    if (++n % 4 === 0) { keep(); words(); }
  }
  marks(); says(); hash();
  requestAnimationFrame(t => { last = t; loop(t); });
  window.flip = {get game() { return game; }, get id() { return id; }, get paused() { return paused; }, get keys() { return keys; }, get touched() { return touched; }, snd, defs, data, games, start, pause, help, draw, words, tick, rows, best, hold: h => { handled = h; }};      // for webcheck.js
})();
