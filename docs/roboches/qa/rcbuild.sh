#!/bin/sh
# rcbuild.sh - a RobotChess package and 1.44 MB floppy from any source revision,
# for rcperf.py's before/after comparisons. Run from the repo root:
#
#     sh docs/roboches/qa/rcbuild.sh OUT [REV] [-DNAME ...]
#
# REV (default: the working tree) is a git revision whose apps/roboches/ is
# built, or a folder of its sources; -D defines go to NASM - rcperf's frame-exact runs use
# -DRC_FREEZE_IDLE, which holds every robot's idle phase at 0 so that two
# builds whose timing differs still draw the same robots. Writes OUT/roboches.o88,
# OUT/roboches.map and OUT/roboches.img. Needs `make build/rcvox.bin` first.
set -e
out=$1; shift
rev=
case "$1" in -*|'') ;; *) rev=$1; shift ;; esac
mkdir -p "$out/src"
if [ -d "$rev" ]; then                  # a source folder (a variant to bisect)
    cp "$rev"/*.asm "$rev"/*.inc "$out/src/"
elif [ -n "$rev" ]; then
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
# ...and the band reject by the robot's whole box, the fix that makes the
# renderer's output independent of where its bands fall (without it the
# reference clips crowns at band edges, so no other banding can match it)
if ! grep -q "Band reject by the robot's whole box" "$out/src/rcdraw.inc"; then
    python3 - "$out/src/rcdraw.inc" <<'PY'
import sys, re
p = sys.argv[1]
s = open(p).read()
pat = re.compile(r"    ; Quick Y band reject for this robot: covers \[by - rcr_sy - 4 \.\. by \+ 2\]\n"
                 r"    mov dx, \[rcr_by\]\n    add dx, 2\n    cmp dx, \[rcv_y0\]\n    jl (\S+)\n"
                 r"    mov dx, \[rcr_by\]\n    sub dx, \[rcr_sy\]\n    sub dx, 4\n"
                 r"    cmp dx, \[rcv_y1\]\n    jg \S+\n")
def fix(m):
    lab = m.group(1)
    return ("    ; Band reject by the robot's whole box\n"
            "    mov dx, [rcr_by]\n    add dx, 6\n    cmp dx, [rcv_y0]\n    jl %s\n"
            "    push ax\n    push cx\n    mov ax, [rcr_sy]\n    mov cx, 72\n    mul cx\n"
            "    mov cl, 6\n    shr ax, cl\n    add ax, 4\n    mov dx, [rcr_by]\n    sub dx, ax\n"
            "    pop cx\n    pop ax\n    cmp dx, [rcv_y1]\n    jg %s\n" % (lab, lab))
s, n = pat.subn(fix, s)
assert n == 1, "rcbuild: no single band reject to fix (%d)" % n
open(p, "w").write(s)
PY
fi
nasm -f bin -w+error "$@" -I "$out/src/" -I apps/ -I build/ \
    -l "$out/roboches.lst" --before "[map all $out/roboches.map]" \
    -o "$out/roboches.bin" "$out/src/roboches.asm"
python3 tools/os88pkg.py --compress-if=lz4 "$out/roboches.bin" -o "$out/roboches.o88" \
    --part build/rcvox.bin --part-compress lz4 > /dev/null
python3 tools/os88disk.py -o "$out/roboches.img" --size "${RCSIZE:-1440}" "$out/roboches.o88" \
    apps/roboches/README.md --folder SYSTEM/APPDATA > /dev/null
echo "rcbuild: $out/roboches.img"
