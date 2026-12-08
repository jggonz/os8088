#!/bin/sh
# rcbuild.sh - a RobotChess package and 1.44 MB floppy from any source revision,
# for rcperf.py's before/after comparisons. Run from the repo root:
#
#     sh docs/roboches/qa/rcbuild.sh OUT [REV] [-DNAME ...]
#
# REV (default: the working tree) is a git revision whose apps/roboches/ is
# built; -D defines go to NASM - rcperf's frame-exact runs use
# -DRC_FREEZE_IDLE, which holds every robot's idle phase at 0 so that two
# builds whose timing differs still draw the same robots. Writes OUT/roboches.o88,
# OUT/roboches.map and OUT/roboches.img. Needs `make build/rcvox.bin` first.
set -e
out=$1; shift
rev=
case "$1" in -*|'') ;; *) rev=$1; shift ;; esac
mkdir -p "$out/src"
if [ -n "$rev" ]; then
    for f in $(git ls-tree --name-only "$rev" apps/roboches/ | grep -E '\.(asm|inc)$'); do
        git show "$rev:$f" > "$out/src/$(basename "$f")"
    done
else
    cp apps/roboches/*.asm apps/roboches/*.inc "$out/src/"
fi
# a revision from before the knob gets it: the one line it guards
if ! grep -q RC_FREEZE_IDLE "$out/src/roboches.asm"; then
    python3 - "$out/src/roboches.asm" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
line = "    inc byte [rc_idle_ph]\n"
assert s.count(line) == 1, "rcbuild: no single idle-phase step to guard"
s = s.replace(line, "%ifndef RC_FREEZE_IDLE\n" + line + "%endif\n")
open(p, "w").write(s)
PY
fi
nasm -f bin -w+error "$@" -I "$out/src/" -I apps/ -I build/ \
    -l "$out/roboches.lst" --before "[map all $out/roboches.map]" \
    -o "$out/roboches.bin" "$out/src/roboches.asm"
python3 tools/os88pkg.py --compress-if=lz4 "$out/roboches.bin" -o "$out/roboches.o88" \
    --part build/rcvox.bin --part-compress lz4 > /dev/null
python3 tools/os88disk.py -o "$out/roboches.img" --size 1440 "$out/roboches.o88" \
    apps/roboches/README.md --folder SYSTEM/APPDATA > /dev/null
echo "rcbuild: $out/roboches.img"
