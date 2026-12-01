# XMASTREE - Christmas Tree Decorator

Binding package contract for XMASTREE.O88, SPEC.md §140, cited as
`XMASTREE-SPEC §N`. **The contract is being written by the lead** and will
replace this placeholder; until it is committed, the architecture section of
the team brief is the contract. What exists today is the package skeleton:
`apps/xmastree/` (shim, one C translation unit, the native bridges), the
core art part `XTCORE.BIN` and sound part `XTSOUND.BIN` built by
`tools/os88xmui.py`, and the `xmastree` / `xmastreedisk` make targets.
