/* The tuning round's switches (mktune.py): every combination's table and picture is in the page, as what differs from the
 * table as it is; a switch puts one in and starts a new game. */
(async function () {
  "use strict";
  const T = JSON.parse(document.getElementById("tune").textContent), M = window.K640, $ = i => document.getElementById(i);
  while (!window.k640) await new Promise(r => setTimeout(r, 30));
  const G = window.k640.game, D = G.D, NAMES = Object.keys(T.changes), on = new Set();
  const inflate = async s => new Uint8Array(await new Response(new Blob([Uint8Array.from(atob(s), c => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());
  const base = {table: D.table, K: D.K, plate: G.plate, props: D.props, raw: null}, made = {};
  base.raw = await inflate(D.tablebin);
  G.high = 0; G.onHigh = null;                       // nothing is remembered: a score here is not k640.html's
  const nameOf = () => NAMES.filter(n => on.has(n)).join("+") || "now";
  const over = (a, b) => { const c = b.slice(); for (let i = 0; i < c.length; i++) c[i] ^= a[i]; return c; };
  async function make(name) {
    if (made[name]) return made[name];
    const key = NAMES.filter(n => on.has(n) && !T.changes[n].rule).join("+") || "now", V = T.sets[key];
    const t = Object.assign({}, base.table, V ? V.table : {}), raw = V ? over(base.raw, await inflate(V.bin)) : base.raw, K = {};
    t.data = {};
    for (const k in t.blobs) t.data[k] = raw.slice(t.blobs[k][0], t.blobs[k][0] + t.blobs[k][1]);
    for (const n of on) if (T.changes[n].rule) Object.assign(t, T.changes[n].rule);
    for (const r in base.K) K[r] = Object.assign({}, base.K[r], V ? V.K[r] : {});
    const mine = V ? V.props : [];
    for (const p of mine) if (!p.data) p.data = await inflate(p.px);
    return made[name] = {table: t, K, plate: V ? over(base.plate, await inflate(V.idx)) : base.plate, props: base.props.map(p => mine.find(q => q.id === p.id) || p)};
  }
  async function put() {
    const v = await make(nameOf());
    D.table = v.table; D.K = v.K; D.props = v.props; G.plate = v.plate; G.pmap = null; G.dropsWas = undefined; G.high = 0;
    window.k640.start(G.robot);
    show();
    window.k640.draw();
  }
  function show() {
    for (const b of $("tunes").children) {
      const n = b.dataset.n, c = T.changes[n], why = T.clash.filter(q => q.pair.includes(n) && q.pair.some(m => m !== n && on.has(m)))[0];
      b.setAttribute("aria-pressed", on.has(n));
      b.disabled = !!why && !on.has(n);
      b.querySelector("small").textContent = b.disabled ? why.why : c.more;
    }
    $("tuned").textContent = on.size ? "Playing with " + [...NAMES].filter(n => on.has(n)).join(", ") + "." : "Playing the table as it is.";
  }
  for (const n of NAMES) {
    const b = document.createElement("button"), c = T.changes[n], t = document.createElement("b"), l = document.createElement("span"), m = document.createElement("small");
    b.dataset.n = n; t.textContent = n; l.textContent = c.what; b.append(t, l, m);
    b.onclick = () => { if (on.has(n)) on.delete(n); else on.add(n); put(); b.blur(); };
    $("tunes").append(b);
  }
  show();
  window.ktune = {on, put, names: NAMES, T, nameOf, set: async a => { on.clear(); a.forEach(n => on.add(n)); await put(); }};
})();
