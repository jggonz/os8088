#!/usr/bin/env python3
"""muslink: Music Wire's desktop link follows the network card (SPEC.md 146.9).

    python3 tests/muslink.py                 # both boots
    MUSLINK_BREAK=1 python3 tests/muslink.py # the deliberate failure

ETHER.DRV adds a PACKAGE link ('N', OSAPI_NET_MARK) naming
SYSTEM\\MUSWIRE.O88 after it registers the Wire's zone. Read straight out of
the kernel's shortcut claim over QMP, on two QEMU machines with an NE2000:

  1. build/muswire.img (`make muswiretest`: 1.44MB, ETHER.DRV on, the package
     in SYSTEM\\), its SYSTEM.CFG given a shortcut trailer that carries a
     STALE 'N' row and an ordinary one. The Wire's zone is up, exactly ONE
     'N' row is live - the stale one was dropped by the boot reader
     (ovl_sc_load) and the driver's added - on the boot volume, kind 1, with
     the path and caption the driver sent; the ordinary row survives.
  2. build/thewire360.img (360KB, ETHER.DRV on, NO MUSWIRE.O88), with the
     same trailer: the Wire's zone is up and no 'N' row is live - the add was
     refused quietly because the file is not on the boot volume, and the
     stale row stayed dropped, since here nothing adds it again.

MUSLINK_BREAK=1 runs boot 1's checks against boot 2's disk, which has no
package, so the "exactly one 'N' row" assertion must fail.
"""
import atexit
import os
import shutil
import struct
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))       # tools/heapmap's Qmp
import heapmap                                                # noqa: E402
import os88build                                              # noqa: E402
import os88qemu                                               # noqa: E402
import os88sym                                                # noqa: E402

NIC = ["-netdev", "user,id=n0",
       "-device", "ne2k_isa,netdev=n0,iobase=0x300,irq=3"]
SC_REC = 128
PATH = b"SYSTEM\\MUSWIRE.O88"
FAILS = []


def check(ok, what):
    print("  %s %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def row(mark, cap):
    """One package-half record (SPEC.md 26.9.6) with a checker picture."""
    r = bytearray(SC_REC)
    r[0], r[1], r[2], r[3] = 0, 0xFF, 1, mark
    r[4:4 + len(PATH)] = PATH
    r[49:49 + len(cap)] = cap
    r[62], r[63] = 1, 16
    for i in range(16):
        r[64 + 2 * i:66 + 2 * i] = b"\xff\xff"
        r[96 + 2 * i:98 + 2 * i] = b"\xaa\x55" if i % 2 else b"\x55\xaa"
    return bytes(r)


def with_trailer(img):
    """SYSTEM.CFG plus a shortcut trailer (SPEC.md 26.8.6): two rows, the
    zone table all unplaced, 'SC', version 2, the count."""
    cfg = os88fat_cat(img, "SYSTEM.CFG")
    trailer = (row(ord("N"), b"Stale") + row(0, b"Normal")
               + b"\xff" * 9 + b"SC" + bytes([2, 2]))
    run_fat(["del", img, "SYSTEM.CFG"])
    tmp = os.path.join(os.path.dirname(img), "SYSTEM.CFG")
    with open(tmp, "wb") as f:
        f.write(cfg + trailer)
    run_fat(["add", img, tmp])


def run_fat(args):
    import subprocess
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "os88fat.py")]
                   + args, check=True, stdout=subprocess.DEVNULL)


def os88fat_cat(img, name):
    import subprocess
    return subprocess.run([sys.executable,
                           os.path.join(ROOT, "tools", "os88fat.py"),
                           "cat", img, name],
                          check=True, stdout=subprocess.PIPE).stdout


def boot(img, tmp):
    sock, pid = os88qemu.launch_test(tmp, sysimg=img,
                                     apps="build/thewiredata.img",
                                     extra=NIC, card=False)
    q = heapmap.Qmp(sock)
    q.pidfile, q.sock = pid, sock
    S = os88sym.linear
    ok = os88qemu.acted(q, lambda: struct.unpack(
        "<H", q.read(S("desk_svc_seg"), 2))[0] != 0, secs=60,
        what="the Wire's zone")
    return q, S, ok


def rows(q, S):
    seg = struct.unpack("<H", q.read(S("sc_seg"), 2))[0]
    n = q.read(S("sc_nrows"), 1)[0]
    if not seg:
        return []
    raw = q.read(seg * 16, n * SC_REC)
    return [raw[i * SC_REC:(i + 1) * SC_REC] for i in range(n)]


def live(r):
    return r[0] != 0xFF         # a FREE row is volume 0xFF (ovl_sc_load's .kill
                                # leaves its path and caption where they were)


def main():
    breaking = bool(os.environ.get("MUSLINK_BREAK"))
    work = tempfile.mkdtemp(dir=os88build.at("build"))
    atexit.register(shutil.rmtree, work, True)

    print("muslink: 1. ETHER.DRV and SYSTEM\\MUSWIRE.O88 on a 1.44MB disk"
          + (" (BROKEN: the 360KB disk instead)" if breaking else ""))
    d1 = os.path.join(work, "one")
    os.mkdir(d1)
    img = os.path.join(d1, "src.img")
    shutil.copyfile(os88build.at("build/thewire360.img" if breaking
                                 else "build/muswire.img"), img)
    with_trailer(img)
    q, S, ok = boot(img, d1)
    check(ok, "the Wire's service zone is registered")
    os88qemu.ui_done(q, S, cap=3.0)
    rs = [r for r in rows(q, S) if live(r)]
    net = [r for r in rs if r[3] == ord("N")]
    check(len(net) == 1, "exactly one 'N' row is live (found %d: the stale "
          "one dropped, the driver's added)" % len(net))
    if net:
        r = net[0]
        boot_vol = q.read(S("dsk_bootvol"), 1)[0]
        check(r[0] == boot_vol, "its volume is the boot volume (%d, row %d)"
              % (boot_vol, r[0]))
        check(r[2] == 1, "its kind is a package")
        check(r[4:4 + len(PATH) + 1] == PATH + b"\0", "its path is %r (%r)"
              % (PATH, r[4:4 + len(PATH)]))
        check(r[49:60] == b"Music Wire\0", "its caption is 'Music Wire' (%r)"
              % r[49:60])
        check(r[49:54] != b"Stale", "it is the driver's row, not the stale one")
    check(any(r[49:56] == b"Normal\0" for r in rs),
          "the ordinary shortcut beside it survived the boot")
    os88qemu.kill(q.pidfile, q.sock)

    print("muslink: 2. ETHER.DRV on the 360KB system disk (no MUSWIRE.O88)")
    d2 = os.path.join(work, "two")
    os.mkdir(d2)
    img = os.path.join(d2, "src.img")
    shutil.copyfile(os88build.at("build/thewire360.img"), img)
    with_trailer(img)           # ...the stale 'N' row too: nothing re-adds it
    q, S, ok = boot(img, d2)
    check(ok, "the Wire's service zone is registered")
    os88qemu.ui_done(q, S, cap=3.0)
    net = [r for r in rows(q, S) if live(r) and r[3] == ord("N")]
    check(not net, "no 'N' row: the add was refused (the file is not there) "
          "and the stale one in SYSTEM.CFG was dropped")

    if FAILS:
        print("muslink: %d FAILED" % len(FAILS))
        return 1
    print("muslink: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
