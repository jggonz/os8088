#!/bin/sh
# look.sh VARIANT [extra make args] - boot QEMU (own QMP socket) with the
# slice's test disk in B:, open B: and launch XMASTREE. Runtime lane.
cd "$(dirname "$0")/../.."
V=${1:-good}; shift
S=build/rtqmp.sock
[ -f build/rtqemu.pid ] && kill "$(cat build/rtqemu.pid)" 2>/dev/null; sleep 1
make test TESTAPPS=build/xmsynth/xmtest-$V.img QMP_SOCK=$S QEMU_PID=build/rtqemu.pid "$@" >/dev/null 2>&1 || exit 1
sleep 6
tests/xmrt/dclick.sh $S 592 105
sleep 2
tests/xmrt/dclick.sh $S 170 159
sleep 5
