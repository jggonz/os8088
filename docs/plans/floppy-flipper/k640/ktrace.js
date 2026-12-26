/* Replay ktrace.json (python3 ktrace.py) in ksim.js, every step's snapshot and events against ksim.py's.
 *     node docs/plans/floppy-flipper/k640/ktrace.js          exit 0 when all match */
"use strict";
var fs = require("fs"), path = require("path");
var K640 = require("./ksim.js").K640;
var stem = path.join(__dirname, "k640.table");
var table = JSON.parse(fs.readFileSync(stem + ".json", "utf8")), raw = fs.readFileSync(stem + ".bin");
table.data = {};
Object.keys(table.blobs).forEach(function (k) {
  table.data[k] = new Uint8Array(raw.buffer, raw.byteOffset + table.blobs[k][0], table.blobs[k][1]);
});
var tr = JSON.parse(fs.readFileSync(path.join(__dirname, "ktrace.json"), "utf8"));
var names = ("x y vx vy state timer fp0 fp1 fp2 fp3 pch pcv bug score drops gate ball mode mode_t cards lit turbo heat clip " +
  "progs kb found parts").split(" ");
tr.traces.forEach(function (a) {
  var S = new K640.KSim(table, a.K, tr.TAB), F = a.fields, ne = 0, t, i, snap;
  for (t = 0; t < a.keys.length; t++) {
    if (S.state === K640.ST_OVER && !(S.fp[0] | S.fp[1] | S.fp[2] | S.fp[3])) S.reset();
    S.step(a.keys[t]);
    snap = S.snapshot();
    for (i = 0; i < F; i++) {
      if (snap[i] !== a.snaps[t * F + i]) {
        console.log("MISMATCH at step " + (t + 1) + ", rate " + a.rate + ": " + names[i] + " is " + snap[i] + ", ksim.py has " + a.snaps[t * F + i]);
        process.exit(1);
      }
    }
    if (JSON.stringify(S.ev) !== JSON.stringify(a.events[t])) {
      console.log("MISMATCH at step " + (t + 1) + ", rate " + a.rate + ": events " + JSON.stringify(S.ev) + ", ksim.py has " + JSON.stringify(a.events[t]));
      process.exit(1);
    }
    ne += S.ev.length;
  }
  console.log("ksim.js reproduces ksim.py at " + a.rate + " steps a second: " + a.keys.length + " steps, " +
    a.keys.length * F + " values and " + ne + " events identical");
});
