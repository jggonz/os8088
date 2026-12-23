/* 640K's page: keys, touch, buttons, the loop and the sound's plumbing. The game is kpage.js's. */
(async function () {
  "use strict";
  const $ = i => document.getElementById(i), DATA = JSON.parse($("data").textContent), P = window.K640Page, M = window.K640;
  const store = {get: (k, d) => { try { const v = localStorage.getItem("k640." + k); return v === null ? d : v; } catch { return d; } }, set: (k, v) => { try { localStorage.setItem("k640." + k, v); } catch { /* a private window */ } }};
  const game = await P.Game.load(DATA);
  let paused = false, keys = 0, last = 0, over = 0, handled = false;

  // ---- the sound: silent until the first key or button, as a browser asks ------------------------------------------
  const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const snd = {ctx: null, send: null, on: store.get("sound", "1") === "1", arm: store.get("card", "fm"),
    data: () => ({snd: b64(DATA.music.snd), songs: Object.fromEntries(Object.entries(DATA.music.songs).map(([k, v]) => [k, b64(v)]))}),
    async wake() {
      if (this.ctx) { this.ctx.resume?.(); muteSays(); return; }
      const A = window.AudioContext || window.webkitAudioContext;
      if (!A) return;
      const ctx = this.ctx = new A({latencyHint: "interactive"});
      ctx.resume?.();
      muteSays();
      try {
        const src = "const L=(" + K640SoundLib + ")();registerProcessor('k640',class extends AudioWorkletProcessor{constructor(o){super();this.e=new L.Engine(sampleRate,o.processorOptions);this.port.onmessage=m=>this.e.op(m.data)}process(i,o){this.e.render(o[0][0]);return true}})";
        try { await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([src], {type: "text/javascript"}))); }
        catch { await ctx.audioWorklet.addModule("data:text/javascript;base64," + btoa(src)); }
        const n = new AudioWorkletNode(ctx, "k640", {numberOfInputs: 0, outputChannelCount: [1], processorOptions: this.data()});
        n.connect(ctx.destination);
        this.send = m => n.port.postMessage(m);
        this.how = "worklet";
      } catch (e) {                                // where a page may make no worklet: the same engine on the page's own thread
        const eng = new (K640SoundLib().Engine)(ctx.sampleRate, this.data()), n = ctx.createScriptProcessor(1024, 0, 1);
        n.onaudioprocess = ev => eng.render(ev.outputBuffer.getChannelData(0));
        n.connect(ctx.destination);
        this.node = n; this.send = m => eng.op(m); this.how = "script";
      }
      this.sync();
    },
    sync() {                                       // the tune the game is in now
      const S = game.S;
      this.send(["on", this.on]); this.send(["arm", this.arm]); this.send(["fit", S.cards[1]]);
      this.send(["song", S.state === M.ST_OVER ? "kattract" : "turnkey"]);
      if (S.mode) this.send(["cut", ["", "kdebug", "kmemtest", "kbench", "krecalc", "ksaver", "kboot"][S.mode], 2]);
      if (paused) this.send(["pause", true]);
    }};
  game.sound = (...m) => { if (snd.send) snd.send(m); };
  game.high = Math.max(640000, +store.get("high", 0) || 0);
  game.onHigh = n => store.set("high", n);

  function start(robot) {
    game.reset(game.rate, robot); paused = false; keys = 0; over = 0; snd.send?.(["pause", false]);
    $("auto").setAttribute("aria-pressed", robot); $("play").setAttribute("aria-pressed", !robot); $("play").textContent = robot ? "Play" : "Start again";
  }
  function pause(p) { paused = p; snd.send?.(["pause", p]); $("pause").setAttribute("aria-pressed", p); }

  // ---- keys and touch ------------------------------------------------------------------------------------------------
  const KEY = {ArrowLeft: 1, KeyZ: 1, ShiftLeft: 1, ArrowRight: 2, Slash: 2, ShiftRight: 2, Space: 4, ArrowUp: 4, KeyA: 8, KeyD: 16, KeyW: 32}, down = {}, pads = {};
  function rekey() { let k = 0; for (const c in down) k |= down[c]; for (const c in pads) k |= pads[c]; keys = k; }
  function press(bit) {                            // true: the press was spent on taking over
    snd.wake();
    if (paused) { pause(false); return true; }
    if (game.robot) { start(false); return true; }
    if (game.S.state === M.ST_OVER) { if (over > 1.5) start(false); return true; }
    game.latch |= bit;
    return false;
  }
  addEventListener("keydown", e => {
    if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|SELECT|TEXTAREA|SUMMARY)$/.test(e.target.tagName)) return;
    if (e.target.tagName === "BUTTON" && (e.code === "Space" || e.code === "Enter")) return;
    if (e.code === "KeyP" || e.code === "Escape") { if (!e.repeat) { snd.wake(); pause(!paused); } return; }
    if (e.code === "KeyM") { if (!e.repeat) mute(); return; }
    let k = KEY[e.code];
    if (!k && !paused && (game.robot || game.S.state === M.ST_WAIT || game.S.state === M.ST_OVER) && /^(Key|Digit|Enter|Period|Comma|Semicolon)/.test(e.code)) k = 4;       // it does say ANY key
    if (!k) return;
    e.preventDefault();
    if (e.repeat || down[e.code]) return;
    if (!press(k)) { down[e.code] = k; rekey(); }
  });
  addEventListener("keyup", e => { delete down[e.code]; if (e.shiftKey === false) { delete down.ShiftLeft; delete down.ShiftRight; } rekey(); });
  addEventListener("blur", () => { for (const c in down) delete down[c]; for (const c in pads) delete pads[c]; rekey(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden && !game.robot && !paused) pause(true); if (snd.ctx) document.hidden ? snd.ctx.suspend() : snd.ctx.resume(); });
  const view = $("view"), whole = $("whole");
  view.onpointerdown = e => {
    e.preventDefault(); view.focus({preventScroll: true});
    const r = view.getBoundingClientRect(), k = e.clientX < r.left + r.width / 2 ? 1 : 2;
    if (!press(k)) { pads[e.pointerId] = k; rekey(); }
    view.setPointerCapture(e.pointerId);
  };
  view.onpointerup = view.onpointercancel = e => { delete pads[e.pointerId]; rekey(); };
  view.oncontextmenu = e => e.preventDefault();
  document.querySelectorAll("[data-hold]").forEach(b => {          // the two big flipper buttons of a touch screen
    const k = +b.dataset.hold;
    b.onpointerdown = e => { e.preventDefault(); b.setPointerCapture(e.pointerId); if (!press(k)) { pads[e.pointerId] = k; rekey(); } };
    b.onpointerup = b.onpointercancel = e => { delete pads[e.pointerId]; rekey(); };
    b.oncontextmenu = e => e.preventDefault();
  });
  document.querySelectorAll("[data-key]").forEach(b => {           // the buttons that are keys: Turbo and the nudges
    const k = +b.dataset.key, go = () => { if (game.robot) { snd.wake(); game.latch |= k; } else press(k); };
    b.onpointerdown = e => { e.preventDefault(); go(); };
    b.onkeydown = e => { if ((e.code === "Space" || e.code === "Enter") && !e.repeat) { e.preventDefault(); go(); } };
  });
  function muteSays() {                            // what is so, in words: silent till the first key, on, or off
    $("mute").textContent = !snd.on ? "Sound is off" : snd.ctx ? "Sound is on" : "Sound starts with the first key";
    $("mute").setAttribute("aria-pressed", snd.on && !!snd.ctx);
  }
  function mute() { if (snd.ctx || !snd.on) { snd.on = !snd.on; store.set("sound", snd.on ? "1" : "0"); } snd.wake(); snd.send?.(["on", snd.on]); muteSays(); }
  function card(a) { snd.arm = a; store.set("card", a); snd.wake(); snd.send?.(["arm", a]); $("fm").setAttribute("aria-pressed", a === "fm"); $("spk").setAttribute("aria-pressed", a === "spk"); }
  $("mute").onclick = mute; $("fm").onclick = () => card("fm"); $("spk").onclick = () => card("spk");
  muteSays(); $(snd.arm).setAttribute("aria-pressed", true); $(snd.arm === "fm" ? "spk" : "fm").setAttribute("aria-pressed", false);
  $("play").onclick = () => { snd.wake(); start(false); view.focus({preventScroll: true}); };
  $("auto").onclick = () => { snd.wake(); start(true); };
  $("pause").onclick = () => { snd.wake(); pause(!paused); };

  // ---- the ball's chooser --------------------------------------------------------------------------------------------
  const BALLS = [{id: "duo", label: "Bit and phosphor", note: "The bit. In Turbo it lights up as phosphor and reddens as the machine heats. It is phosphor through SCREEN SAVER too."}].concat(DATA.balls.list);
  function chooseBall(id) { const b = BALLS.find(q => q.id === id) || BALLS[0]; game.pick = b.id; store.set("ball", b.id); $("ballsay").textContent = b.note; $("balls").querySelectorAll("button").forEach(e => e.setAttribute("aria-pressed", e.dataset.b === b.id)); }
  for (const b of BALLS) {
    const e = document.createElement("button"), c = document.createElement("canvas"), src = b.id === "duo" ? DATA.balls.list[0] : b, x = c.getContext("2d"), im = x.createImageData(16, 13), p = src.glow.vga.idle.frames[0], f = new P.Rolling(src.start).frame(0);
    e.dataset.b = b.id; c.width = 16; c.height = 13; c.setAttribute("aria-hidden", "true"); e.append(c, b.label); e.onclick = () => chooseBall(b.id);
    for (let i = 0; i < 208; i++) { const v = src.frames[f * 208 + i]; if (v === 255) continue; for (let q = 0; q < 3; q++) im.data[i * 4 + q] = p[v * 3 + q]; im.data[i * 4 + 3] = 255; }
    x.putImageData(im, 0, 0); $("balls").append(e);
  }
  chooseBall(store.get("ball", "duo"));

  // ---- the panel for testing -----------------------------------------------------------------------------------------
  const picks = M.CARD_NAMES.map((n, i) => {
    const l = document.createElement("label"), s = document.createElement("select");
    for (let k = 0; k < 4; k++) s.add(new Option(k, k));
    s.onchange = () => { game.setCard(i, +s.value); s.blur(); };
    l.append(n, s); $("tcards").append(l);
    return s;
  });
  const act = (id, f) => { $(id).onclick = () => { snd.wake(); f(); }; };
  M.PROGRAM_NAMES.slice(1, 6).forEach((n, i) => { const b = document.createElement("button"); b.textContent = n; b.onclick = () => { snd.wake(); game.program(i + 1); }; $("tprog").append(b); });
  act("tparts", () => game.parts(3));
  act("tboot", () => game.lightBoot());
  act("tdisk", () => game.disk());
  $("theat").oninput = () => game.setHeat($("theat").value / 100);
  document.querySelectorAll("[data-rate]").forEach(b => { b.onclick = () => { game.rate = +b.dataset.rate; start(game.robot); document.querySelectorAll("[data-rate]").forEach(q => q.setAttribute("aria-pressed", q === b)); }; });

  // ---- the words beside the picture ----------------------------------------------------------------------------------
  const DO = {run1: "DEBUG: catch the bug.", run2: "MEMTEST: knock out the memory chips.", run3: "BENCHMARK: hit the ball in the processor, hard.", run4: "RECALC: send the ball through any three different slots.", run5: "SCREEN SAVER: touch anything.",
    bootrun: "os8088 is up. Everything scores ten times, and a lost ball comes back.", sysdisk: "The system disk is in. Shoot the drive.", drivelit: "The drive is lit. Shoot it to run a program.", findparts: "Earn parts: the bug, the chips, the processor, a disk."};
  function goal() {
    const S = game.S, st = S.state, n = M.CARD_NAMES[S.lit];
    if (paused) return "Paused.";
    if (st === M.ST_OVER) return "Game over. Press a key to play again.";
    if (S.tilted || game.tiltBall) return "Tilted. The flippers are dead until the next ball.";
    if (st === M.ST_WAIT) return "Press any key to send the ball up the wire.";
    if (st === M.ST_BUS) return n ? "On the bus. Flip to drop into a slot; " + n + " is lit." : "On the bus. Flip to drop into a slot.";
    const o = game.objective();
    return o === "next" ? "Shoot the " + n + " slot from the upper flipper." : DO[o];
  }
  const text = (id, t) => { if ($(id).textContent !== t) $(id).textContent = t; };
  let statOf, tick = 0;
  function words() {
    const S = game.S, b = game.last;
    text("goal", goal());
    text("who", game.robot ? "A script is playing. Press a flipper key to take over." : "You are playing.");
    text("score", P.commas(S.score)); text("ballno", Math.min(3, S.ball) + " of 3"); text("nparts", String(S.parts)); text("best", P.commas(game.high));
    picks.forEach((s, i) => { if (document.activeElement !== s && +s.value !== S.cards[i]) s.value = S.cards[i]; });
    if (document.activeElement !== $("theat")) $("theat").value = Math.round(100 * S.heat / S.K.HEAT_MAX);
    if (b !== statOf) {
      statOf = b;
      $("tlast").textContent = b ? `Ball ${b.n}: ${b.time.toFixed(0)} s in play, ${P.commas(b.score)} points with a bonus of ${P.commas(b.bonus)} (${b.kb}K). Flips ${b.flips}, slots ${b.slots}, cards ${b.cards}, chips ${b.chips}, bugs ${b.bugs}, best on the processor ${b.best < 0 ? "none" : ["NOP", "ADD", "MUL", "JMP", "HLT"][b.best]}. Longest time with nothing touched: ${b.quiet.toFixed(1)} s.` : "No ball has ended yet.";
    }
  }

  // ---- the loop ------------------------------------------------------------------------------------------------------
  const vx = view.getContext("2d"), wx = whole.getContext("2d"), img = new ImageData(P.W, P.H), out = new Uint32Array(img.data.buffer);
  function draw() {
    game.render(); game.paint(out);
    const top = Math.round(game.cam), s = game.shake, sx = s ? Math.round(Math.sin(game.now * 55) * s) + (game.shakeWay || 0) * Math.round(s / 2) : 0;
    vx.putImageData(img, sx, -top);
    if (sx) { vx.fillStyle = "#000"; vx.fillRect(sx > 0 ? 0 : P.W + sx, 0, Math.abs(sx), P.VIEW); }
    wx.putImageData(img, 0, 0); wx.strokeStyle = "#fff"; wx.lineWidth = 2; wx.strokeRect(1, top + 1, P.W - 2, P.VIEW - 2);
  }
  function loop(now) {
    requestAnimationFrame(loop);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (handled) return;
    if (!paused && dt > 0) game.run(dt, keys);
    if (game.S.state === M.ST_OVER) { over += dt; if (over > (game.robot ? 9 : 60)) start(true); } else over = 0;
    draw();
    if (++tick % 4 === 0) words();
  }
  words(); draw();
  requestAnimationFrame(t => { last = t; loop(t); });
  window.k640 = {game, snd, start, pause, draw, words, hold: h => { handled = h; }, keys: () => keys};         // for kwebcheck.js
})();
