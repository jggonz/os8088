/* Replay sim/trace.json (python3 make_trace.py) in ffsim.js and compare every
 * step with what ffsim.py recorded: the snapshot integers and the events.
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
var names = ["x", "y", "vx", "vy", "level", "state", "flipper0", "flipper1", "flipper2", "score", "drops", "gate", "ball", "mode", "locks", "mult", "fin", "fin_v"];
var F = tr.fields;

/* one trace: its own constants, inputs, snapshots and events -> the sim at its end, or null */
function replay(a, what) {
  var S = new FF.Sim(table, a.K, tr.TAB);
  var n = a.inputs.length, bad = 0;
  S.evs = 0;
  for (var t = 0; t < n && !bad; t++) {
    if (a.put && a.put.at === t) Object.keys(a.put.state).forEach(function (k) { S[k] = a.put.state[k]; });   // (a staged state)
    S.step(a.inputs[t]);
    var snap = S.snapshot();
    for (var i = 0; i < F; i++) {
      if (snap[i] !== a.snapshots[t * F + i]) {
        console.log("MISMATCH" + what + " at step " + (t + 1) + ": " + names[i] + " is " + snap[i] + ", ffsim.py has " +
          a.snapshots[t * F + i]);
        bad = 1;
      }
    }
    var ev = a.events[t];
    S.evs += ev.length;
    if (ev.length !== S.ev.length || ev.some(function (e, j) { return e !== S.ev[j]; })) {
      console.log("MISMATCH" + what + " at step " + (t + 1) + ": events " + JSON.stringify(S.ev) + ", ffsim.py has " + JSON.stringify(ev));
      bad = 1;
    }
  }
  return bad ? null : S;
}

var S = replay(tr, ""), n = tr.inputs.length;
if (!S) {
  console.log("FAILED: ffsim.js does not reproduce ffsim.py");
  process.exit(1);
}
console.log("ffsim.js reproduces ffsim.py: " + n + " steps, " + (n * F) + " values and " + S.evs +
  " events identical; final score " + S.score);
(tr.also || []).forEach(function (a) {                // short traces for a branch the game does not reach
  var S2 = replay(a, " (" + a.name + ")");
  if (!S2) {
    console.log("FAILED: ffsim.js does not reproduce ffsim.py in: " + a.name);
    process.exit(1);
  }
  console.log("  and: " + a.inputs.length + " steps identical, " + a.name + " (score " + S2.score + ")");
});
