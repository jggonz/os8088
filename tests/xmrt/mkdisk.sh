#!/bin/sh
# mkdisk.sh VARIANT - the slice's test disk (runtime lane): the package, its
# help, the synthetic packs and SYSTEM/APPDATA. VARIANT = good | damaged |
# stamp | missing picks how XMROOM1.XPK (London) is broken.
set -e
cd "$(dirname "$0")/../.."
V=${1:-good}
S=build/xmsynth
R1=$S/XMROOM1.XPK
[ "$V" = damaged ] && R1=$S/bad-damaged/XMROOM1.XPK
[ "$V" = stamp ] && R1=$S/bad-stamp/XMROOM1.XPK
mkdir -p $S/disk-$V
rm -f $S/disk-$V/*
cp build/xmastree.o88 apps/xmastree/HELP.TXT $S/XMBASE.XPK $S/XMMONO.XPK $S/disk-$V/
[ "$V" = missing ] || cp $R1 $S/disk-$V/XMROOM1.XPK
python3 tools/os88disk.py -o $S/xmtest-$V.img --size 1440 $S/disk-$V/* --folder SYSTEM/APPDATA
python3 tools/os88disk.py --verify $S/xmtest-$V.img
