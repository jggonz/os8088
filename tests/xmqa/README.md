# tests/xmqa - Christmas Tree Decorator QA probes

These are the QA reviewers' drivers for XMASTREE.O88 and XMASCGA.O88 (MartyPC, QEMU and 86Box sessions from the installed disk sets, with disk swaps); their screenshots are in `docs/xmastree/evidence/`.
They are MANUAL PROBES, not gates: no suite row runs them, and a run is judged by a person reading its output and shots.
Run one from the repository root after `make xmastree xmascga xmastreedisk`, e.g. `python3 tests/xmqa/xmastreeqa_adapt.py --env vga --steps place,save,quit` (each script's docstring lists its environments and steps).
