#!/bin/sh
# mkdisk.sh VARIANT - the slice's test disk (runtime lane): the package, its
# help, the art lane's real packs (make xmastreepacks) and SYSTEM/APPDATA.
# VARIANT = good | damaged | stamp | missing picks how XMROOM1.XPK (London)
# is broken; the broken ones come from tests/xmrt/xmsynth.py over the real one.
# VARIANT = starter: the program disk of the 360KB set - the package and
# XMSTART.XPK only (the alternates rule: R01/T01 come from the starter).
set -e
cd "$(dirname "$0")/../.."
V=${1:-good}
S=build/xmsynth
P=build/xmastree
python3 tests/xmrt/xmsynth.py $S $P >/dev/null
R1=$P/XMROOM1.XPK
[ "$V" = damaged ] && R1=$S/real-damaged/XMROOM1.XPK
[ "$V" = stamp ] && R1=$S/real-stamp/XMROOM1.XPK
mkdir -p $S/disk-$V
rm -f $S/disk-$V/*
if [ "$V" = starter ]; then
    cp build/xmastree.o88 apps/xmastree/HELP.TXT $P/XMSTART.XPK $S/disk-$V/
    python3 tools/os88disk.py -o $S/xmtest-$V.img --size 1440 $S/disk-$V/* --folder SYSTEM/APPDATA
    exec python3 tools/os88disk.py --verify $S/xmtest-$V.img
fi
cp build/xmastree.o88 apps/xmastree/HELP.TXT $P/XMBASE.XPK $P/XMROOM2.XPK $P/XMMONO.XPK $S/disk-$V/
[ "$V" = missing ] || cp $R1 $S/disk-$V/XMROOM1.XPK
python3 tools/os88disk.py -o $S/xmtest-$V.img --size 1440 $S/disk-$V/* --folder SYSTEM/APPDATA
python3 tools/os88disk.py --verify $S/xmtest-$V.img
