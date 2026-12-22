/* Replay sim/trace.json (python3 make_trace.py) in ffsim.js and compare every
 * step with what ffsim.py recorded: the 13 snapshot integers and the events.
 *
 *     node docs/plans/floppy-flipper/sim/trace_check.js
 *
 * Exit status 0 when every step matches. */
"use strict";
var fs = require("fs");
var path = require("path");
var here = __dirname;
var FF = require(path.join(here, "ffsim.js")).FFSim;

var table = JSON.parse(fs.readFileSync(path.join(here, "eh.table.json"), "utf8"));
var raw = fs.readFileSync(path.join(here, "eh.table.bin"));
table.data = {};
Object.keys(table.blobs).forEach(function (k) {
  var o = table.blobs[k][0], n = table.blobs[k][1];
  table.data[k] = new Uint8Array(raw.buffer, raw.byteOffset + o, n);
});
var tr = JSON.parse(fs.readFileSync(path.join(here, "trace.json"), "utf8"));
var S = new FF.Sim(table, tr.K, tr.TAB);
var names = ["x", "y", "vx", "vy", "level", "state", "flipper0", "flipper1", "flipper2", "score", "drops", "gate", "ball", "mode", "locks", "mult"];
var n = tr.inputs.length, F = tr.fields, bad = 0, evs = 0;
for (var t = 0; t < n && !bad; t++) {
  S.step(tr.inputs[t]);
  var snap = S.snapshot();
  for (var i = 0; i < F; i++) {
    if (snap[i] !== tr.snapshots[t * F + i]) {
      console.log("MISMATCH at step " + (t + 1) + ": " + names[i] + " is " + snap[i] + ", ffsim.py has " +
        tr.snapshots[t * F + i]);
      bad = 1;
    }
  }
  var ev = tr.events[t];
  evs += ev.length;
  if (ev.length !== S.ev.length || ev.some(function (e, j) { return e !== S.ev[j]; })) {
    console.log("MISMATCH at step " + (t + 1) + ": events " + JSON.stringify(S.ev) + ", ffsim.py has " + JSON.stringify(ev));
    bad = 1;
  }
}
if (bad) {
  console.log("FAILED: ffsim.js does not reproduce ffsim.py");
  process.exit(1);
}
console.log("ffsim.js reproduces ffsim.py: " + n + " steps, " + (n * F) + " values and " + evs +
  " events identical; final score " + S.score);
