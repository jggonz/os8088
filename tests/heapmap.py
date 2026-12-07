#!/usr/bin/env python3
"""What the claim heap looks like when the boot is over (SPEC.md 50, 66).

    make && python3 tests/heapmap.py [--json out.json]

**THIS ONE IS QEMU'S, and it is on CLAUDE.md's short list twice over.** It
wants every driver attached at once on a machine that HAS memory above 1MB,
and MartyPC is an 8088 with no NIC - so it can host neither ETHER.DRV nor
XMEM.DRV, which are two of the six images this measures. What QEMU costs is
what it always costs: no number here is a time, and every assertion is about
geography.

WHY IT EXISTS. Anything that wants to hand memory back after the boot - stage
2's blob, which is the loader, the loading screen and the boot overlay together
(SPEC.md 2.9.5/2.9.6) - can only do so usefully if the space it releases
REJOINS the main free run. Whether it
does is decided by what else was claimed while it stood, and whether those
claims can be compacted (SPEC.md 66). `MC_RLOC` answers the second half as a
machine-readable fact: 0 is PINNED. So this reads the map rather than reasoning
about it, and prints the ORDER as well as the outcome, because the order is
what decides who is walled in behind whom.

FOUR ASSERTIONS, all structural:

1. No two claims overlap, and every one lies inside [mem_base, mem_top). A map
   that fails this is a heap bug, not a layout finding.
2. MEM_K_OVL (0xFF0B) is claimed at NO moment of the boot. The boot overlay
   used to take 4KB of it at MARK 12 and give it back after drv_boot; since
   SPEC.md 2.9.6 it rides stage 2's blob, is not a claim at all, and the tag is
   retired and deliberately unused - so anything wearing it is a reuse nobody
   wrote down.
3. Every driver the settings asked for is either loaded or freed - no image
   claim outlives a refused attach.
4. The arena is reported: free runs, the largest, and how much is stranded
   outside it. `--expect-largest` turns that into a ratchet for a change that
   claims to improve it.

The disk is built here: the shipped image carries no SYSTEM.CFG, so nothing is
wanted and there is no driver to map (SPEC.md 51.3).
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import heapmap                                              # noqa: E402
import os88fixture                                       # noqa: E402
import os88build                                         # noqa: E402
import os88qemu                                              # noqa: E402
import os88sym                                               # noqa: E402

# THIS PROCESS'S pair and scratch (tests/os88qemu.py RUNDIR), never
# build/qmp.sock or a shared image, so the row shares the soak's emulator lane
# (docs/plans/SOAK-PARALLEL.md 17)
SOCK, PIDFILE = os88qemu.paths("heapmap")
IMG = os.path.join(os88qemu.RUNDIR, "heapmap.img")
ALLBITS = 0x1F          # sound, hard disk, RAM disk, parallel link, Ethernet
MEM_K_OVL = 0xFF0B


def cfgfile():
    """A SYSTEM.CFG that wants every driver there is.

    It MUST be named system.cfg on disk - os88disk.py takes the 8.3 name from
    the basename, and a SYSTEM2.CFG is a file the kernel never looks for, so
    the machine boots perfectly and wants nothing.
    """
    d = os.path.join(os88qemu.RUNDIR, "heapcfg")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "system.cfg")
    with open(p, "wb") as f:
        f.write(b"O88CFG\0\0" + (3).to_bytes(2, "little")
                + b"DW" + bytes([1, 2]) + ALLBITS.to_bytes(2, "little") + b"\0\0")
    return p


def image():
    """build/os8088.img's own recipe, with that settings file in it.

    --always-make, because a plain `make -n` on an UP-TO-DATE tree prints
    "`build/os8088.img' is up to date." and no recipe at all - and the tree is
    up to date every time, since `make` is what you run before you test.  This
    row therefore only ever passed on a tree where the image was missing.  The
    cost of -B is that the whole chain is printed rather than one rule, so the
    one line that builds the image is picked out by name instead of the stdout
    being run whole.
    """
    # THROUGH os88fixture.make, which puts build/buildnum.inc back. `make -n`
    # is not a dry run of the PARSE: `BUILDNUM` is a `:=` shell assignment and
    # regenerates that file whatever the goal and whatever -n says. Lifting a
    # recipe out is the only thing this row wants from make, and with the
    # stamp restored it leaves build/ exactly as it found it.
    cmd, goal = os88fixture.recipe("build/os8088.img", "tools/os88disk.py")
    assert "--folder SYSTEM/APPDATA" in cmd, cmd
    cmd = (cmd.replace("-o " + goal, "-o " + IMG)
              .replace("--folder SYSTEM/APPDATA",
                       cfgfile() + " --folder SYSTEM/APPDATA"))
    subprocess.run(cmd, cwd=ROOT, shell=True, check=True,
                   stdout=subprocess.DEVNULL)
    return IMG


def kill_stale():
    """By PIDFILE, never by pkill -f: `-f` matches the killing shell's own
    command line, and a script that mentions the emulator kills itself -
    exit 144, nothing dead, every command after it skipped (CLAUDE.md)."""
    if os.path.exists(PIDFILE):
        try:
            pid = int(open(PIDFILE).read().strip())
            os.kill(pid, signal.SIGTERM)
            os88qemu.gone(pid)
        except Exception:
            pass
    for f in (SOCK, PIDFILE):
        if os.path.exists(f):
            os.unlink(f)


def launch(hdd_mb=32, hdd=True):
    # A BLANK DISK OF ITS OWN, where it used to be the shared build/hdd.img
    # that every HDD= launch keeps and formats - so this row's "a disk the
    # driver finds" depended on what the last row left there, and two rows
    # on it at once fought over its write lock. Sparse, so it costs nothing.
    hdimg = os.path.join(os88qemu.RUNDIR, "hdd.img")
    if hdd and not os.path.exists(hdimg):
        with open(hdimg, "wb") as f:
            f.truncate(hdd_mb * 1024 * 1024)
    hdarg = (" -drive file=%s,format=raw,if=ide,index=0,media=disk" % hdimg) if hdd else ""
    em = "qemu" + "-system-i386"        # never on a command line whole: see kill_stale
    cmd = (em + " -S -machine pc,vmport=off"   # vmport off: the msserial mouse
                                               # is what this drives (SPEC.md 9.11)
           " -drive file=%s,format=raw,if=floppy -boot a"
           " -chardev msmouse,id=m0 -serial chardev:m0"
           " -drive file=%s,format=raw,if=floppy,index=1,snapshot=on"
           "%s"
           " -display none -qmp unix:%s,server,nowait -daemonize -pidfile %s"
           " -audiodev none,id=snd -device sb16,audiodev=snd"
           " -netdev user,id=n0 -device ne2k_isa,netdev=n0,iobase=0x300,irq=3"
           % (IMG, os88build.at("build/apps.img"), hdarg, SOCK, PIDFILE))
    os88qemu.start(cmd, cwd=ROOT, shell=True, check=True)
    # ...and it is DAEMONISED, so it outlives this script unless
    # somebody kills it - and the somebody is us (os88qemu).
    os88qemu.own(PIDFILE, SOCK)


def sample(limit=40.0):
    """Every DISTINCT map from instruction zero to the desktop."""
    q = heapmap.Qmp(SOCK)
    for _ in range(200):
        try:
            q.hmp("info status")
            break
        except OSError:
            time.sleep(0.1)
    sym = heapmap.symbols()
    q.hmp("cont")
    # `limit` and every t= below are GUEST seconds, off the BIOS tick count
    # (tests/os88qemu.py): a loaded box gives the guest less of a host second.
    clk = os88qemu.Clock(q)
    seen, keys = [], set()
    # NOTHING IS READ UNTIL THE KERNEL IS WHOLE. Under a packed kernel the
    # `.bss` words below lie in the in-place LZ4 stream until stage 2 expands
    # it (SPEC.md 2.9.13), and a packed byte can pass the plausibility test
    # further down - it did once, at t=0.22, as 32 claims across the whole
    # 1MB. Stage 2 publishes [spl_fseg] only after the expansion, so its first
    # non-zero reading is the line; it is LATCHED because mem_unblob puts the
    # word back to 0 when the blob is given back.
    fseg = os88sym.linear("spl_fseg")
    whole = inited = False
    while True:
        t = clk.secs()
        if t >= limit or clk.stalled():
            break
        if not whole:
            try:
                whole = q.read(fseg, 2) != b"\0\0"
            except Exception:
                pass
            if not whole:
                continue
        try:
            m = heapmap.Map(q, sym)
        except Exception:
            continue
        # a heap whose ends are not yet written, or wrapped, is mem_init not
        # having run: skip rather than record a map that never existed
        if not (m.top and m.base and m.top > m.base and m.top - m.base < 0x10000):
            continue
        # ...and a heap whose TOP is not yet int 12h's answer is the same: the
        # words read here lie in LOW_SEG, which holds the loader's bytes until
        # mem_init clears mem_tab and writes [mem_base]/[mem_top] - and once,
        # at t=0.27 under load, those bytes passed every test above as 32
        # claims at base 8C8B0. mem_init's last store is [mem_top] = the BDA's
        # KB x 64 (a guest fact, not a time), so nothing before it is a heap.
        if not inited:
            kb = q.read(0x413, 2)
            inited = m.top == (kb[0] | kb[1] << 8) * 64
            if not inited:
                continue
        k = m.key()
        if k not in keys:
            keys.add(k)
            seen.append((t, m))
        if len(seen) > 3 and not m.live and t > 15:
            break
    return q, seen


def sample_mega(limit=60.0):
    """kern_mega's boot under Bochs (docs/BOCHS.md): the same samples off a
    MegaBochs, which heapmap.Map reads as it reads QMP - and whose Map also
    carries the POOL above 1MB (tools/heapmap.py's pool(), mx_tab). The
    machine is Bochs's own: its SB16, an NE2000 on slirp and an ATA disk, and
    A: is mega.img with this row's SYSTEM.CFG (the launch's `cfg`). There is
    no XMEM.DRV to want - kern_mega's pool IS the memory above 1MB - so what
    this maps is every driver kern_mega loads. `limit` and the 25 s the
    caches get to rejoin are GUEST seconds, off the shim's clock: Bochs's
    guest runs at real time at most and at a fraction of it on a loaded box
    (docs/BOCHS.md, *The clock*), so a host window held less of the boot
    there. Ten times `limit` of host time is the backstop."""
    import os88megabochs
    os.environ["OS88_BOCHS_NE2K"] = "1"     # ...and the NE2000 (no MartyPC
    m = os88megabochs.launch("build/os8088.img", apps="build/apps.img",
                              machine="os8088_xt_vga_hdd_sb", boot=False,
                              cfg=ALLBITS, label="heapmap")   # machine has one)
    sym = {n: m.sym(n) for n in ("mem_base", "mem_top", "spl_live",
                                 "mem_tab")}
    fseg = os88sym.linear("spl_fseg")
    m.run()
    t0, c0 = time.time(), m.status()["cycles"]
    seen, keys = [], set()
    whole = False
    while True:
        t = (m.status()["cycles"] - c0) / os88megabochs.GUEST_HZ
        # host: a backstop 10x out; the window is guest time (t)
        if t >= limit or time.time() - t0 >= 10 * limit:
            break
        if not whole:
            whole = m.read(fseg, 2) != b"\0\0"
            if not whole:
                time.sleep(0.2)
                continue
        try:
            mp = heapmap.Map(m, sym)
        except Exception:
            continue
        if not (mp.top and mp.base and mp.top > mp.base
                and mp.top - mp.base < 0x10000):
            continue
        k = (mp.key(), tuple((c.seg, c.para, c.own) for c in mp.pool))
        if k not in keys:
            keys.add(k)
            seen.append((t, mp))
        if len(seen) > 3 and not mp.live and t > 25:
            break
        time.sleep(0.1)
    return m, seen


def check_pool(seen):
    """kern_mega's POOL, the other half of its heap: no two blocks overlap
    (mx_tab's MX_OFF/MX_KB, which Map.pool stands in for as seg/para), at
    any sample - and the pool must exist on a 16MB machine at all"""
    bad = []
    if not any(m.pool for _, m in seen):
        bad.append("kern_mega's pool held nothing at any sample - no mx_tab "
                   "block on a 16MB machine is the pool not being read")
    for t, m in seen:
        last = None
        for c in m.pool:
            if last is not None and c.seg < last.end:
                bad.append("t=%.2f: pool block %r OVERLAPS %r"
                           % (t, c, last))
            last = c
    return bad


def check(seen):
    bad = []
    if not seen:
        return ["no claim map was ever read - did the guest boot?"]
    final = seen[-1][1]
    if final.live:
        bad.append("the splash never handed the screen over")

    for t, m in seen:
        last = None
        for c in m.claims:
            if c.seg < m.base or c.end > m.top:
                bad.append("t=%.2f: %s lies outside [%05X,%05X)"
                           % (t, repr(c), m.base << 4, m.top << 4))
            if last is not None and c.seg < last.end:
                bad.append("t=%.2f: %s OVERLAPS %s" % (t, repr(c), repr(last)))
            last = c

    for t, m in seen:
        if any(c.own == MEM_K_OVL for c in m.claims):
            bad.append("t=%.2f: 0xFF0B is claimed. That was MEM_K_OVL, the "
                       "relocated boot overlay; SPEC.md 2.9.6 retired the tag "
                       "when the overlay joined stage 2's blob and left it "
                       "unused on purpose, so a claim wearing it is a reuse "
                       "nobody wrote down or a stale kernel." % t)
            break
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the final map here")
    ap.add_argument("--no-hdd", action="store_true",
                    help="no IDE disk in the machine - which claims does that "
                         "take away?")
    ap.add_argument("--expect-largest", type=float,
                    help="fail if the largest free run is under this many KB")
    a = ap.parse_args()

    mega = bool(os.environ.get("OS88_MEGA"))
    if mega:                            # kern_mega: Bochs (see sample_mega)
        q, seen = sample_mega()
    else:
        kill_stale()
        image()
        launch(hdd=not a.no_hdd)
        q, seen = sample()
    try:
        print("\n%d distinct claim maps" % len(seen))
        prev = None
        for t, m in seen:
            now = {(c.seg, c.own) for c in m.claims}
            if prev is None:
                print("  t=%5.2fs  splash=%d  base=%05X  (first: %d claim(s))"
                      % (t, m.live, m.base << 4, len(m.claims)))
            else:
                bits = ["+%s %.1fK @%05X %s"
                        % (heapmap.owner(c.own), c.kb, c.seg << 4,
                           "PIN" if c.pinned else "mov")
                        for c in m.claims if (c.seg, c.own) not in prev]
                bits += ["-%s @%05X" % (heapmap.owner(o), s << 4)
                         for s, o in sorted(prev - now)]
                if bits:
                    print("  t=%5.2fs  splash=%d  %s" % (t, m.live, "  ".join(bits)))
            prev = now
        final = seen[-1][1]
        final.report("FINAL")

        bad = check(seen)
        if mega:
            bad += check_pool(seen)
            for c in final.pool:
                print("  pool %07X %7.1fK  %-14s %s"
                      % ((c.seg - 0x10000) * 16 + 0x100000, c.kb,
                         heapmap.owner(c.own),
                         "PINNED" if c.pinned else "movable"))
        runs = final.runs()
        largest = max((p for _, p in runs), default=0) / 64.0

        # SPEC.md 66.10: a cache is no longer a BARRIER, so the room a claimant
        # can actually be handed is the arena with the caches dissolved and the
        # movable claims packed down through what they leave. It has to be ONE
        # run - a second one means something pinned is standing between a cache
        # and the free middle, which is precisely the island the ceiling
        # placement used to leave above the region arena (50.6.1).
        cp = final.compacted()
        if len(cp) > 1:
            bad.append("compaction + shed leaves %d runs, largest %.1fK of "
                       "%.1fK free: a cache's room is NOT rejoining the middle. "
                       "SPEC.md 66.10 is what makes it one run, and 50.6.1 is "
                       "the placement that lets it - the failure this catches "
                       "is a purgeable claim stranded behind something pinned"
                       % (len(cp), max(p for _, p in cp) / 64.0,
                          sum(p for _, p in cp) / 64.0))
        if a.expect_largest and largest < a.expect_largest:
            bad.append("largest free run %.1fK is under the expected %.1fK"
                       % (largest, a.expect_largest))
        if a.json:
            with open(a.json, "w") as f:
                json.dump({"base": final.base, "top": final.top,
                           "largest_kb": largest,
                           "claims": [{"seg": c.seg, "para": c.para,
                                       "own": c.own, "dma": c.dma,
                                       "rloc": c.rloc,
                                       "owner": heapmap.owner(c.own)}
                                      for c in final.claims]}, f, indent=1)
        if bad:
            for b in bad:
                print("FAIL", b)
            return 1
        print("\nheapmap: %d claims, largest free run %.1fK of %.1fK free in "
              "%d run(s)" % (len(final.claims), largest,
                             sum(p for _, p in runs) / 64.0, len(runs)))
        return 0
    finally:
        if mega:
            q.close()
        else:
            try:
                q.hmp("quit")
            except Exception:
                pass
            kill_stale()


if __name__ == "__main__":
    sys.exit(main())
