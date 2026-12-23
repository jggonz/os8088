/* Replay etrace.py's traces in esim.js, every step's snapshot and events against esim.py's.
 *     node docs/plans/floppy-flipper/esc/etrace.js          exit 0 when all match */
"use strict";
var fs = require("fs"), path = require("path"), os = require("os");
var E = require("./esim.js").ESCAPE;
var stem = path.join(__dirname, "escapement.table");
var table = JSON.parse(fs.readFileSync(stem + ".json", "utf8")), raw = fs.readFileSync(stem + ".bin");
table.data = {};
Object.keys(table.blobs).forEach(function (k) {
  table.data[k] = new Uint8Array(raw.buffer, raw.byteOffset + table.blobs[k][0], table.blobs[k][1]);
});
var tr = JSON.parse(fs.readFileSync(path.join(os.tmpdir(), "escapement-etrace.json"), "utf8"));
tr.traces.forEach(function (a) {
  var S = new E.ESim(table, a.K, tr.TAB), F = tr.fields.length, ne = 0, t, i, snap;
  function begin(put) {
    S.reset();
    S.night = a.night;
    E.nightfall(S);
    if (put) S.loose(put[0] * 256 + 128, put[1] * 307, 0, 0);
  }
  begin(a.put);
  for (t = 0; t < a.keys.length; t++) {
    if (S.state === E.ST_OVER && !(S.fp[0] | S.fp[1] | S.fp[2] | S.fp[3])) begin();
    S.step(a.keys[t]);
    snap = S.snapshot();
    if (snap.length !== F) { console.log("the snapshots are not alike: " + snap.length + " values, esim.py has " + F); process.exit(1); }
    for (i = 0; i < F; i++) {
      if (snap[i] !== a.snaps[t * F + i]) {
        console.log("MISMATCH at step " + (t + 1) + ", rate " + a.rate + ": " + tr.fields[i] + " is " + snap[i] + ", esim.py has " + a.snaps[t * F + i]);
        process.exit(1);
      }
    }
    if (JSON.stringify(S.ev) !== JSON.stringify(a.events[t])) {
      console.log("MISMATCH at step " + (t + 1) + ", rate " + a.rate + ": events " + JSON.stringify(S.ev) + ", esim.py has " + JSON.stringify(a.events[t]));
      process.exit(1);
    }
    ne += S.ev.length;
  }
  console.log("esim.js reproduces esim.py at " + a.rate + " steps a second: " + a.keys.length + " steps, " +
    a.keys.length * F + " values and " + ne + " events identical");
});
