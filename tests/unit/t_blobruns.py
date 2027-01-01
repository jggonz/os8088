#!/usr/bin/env python3
"""How many int 13h calls does stage 1 spend on the blob - and stage 2 on the
kernel behind it? (SPEC.md 15.3.8.5, 2.9.14)

    python3 tests/unit/t_blobruns.py [--sectors N] [--tail N]

`--tail N` prices N more PACKED sectors in stage 2's tail - what a body moved
into `.boot3`, KERNEL.SYS's last section, costs after the bar (SPEC.md
2.9.15, BOOT3-PLAN 10.2). `--sectors N` prices a blob this file's kernel does not have, which is what
somebody about to spend a byte of `.boot2` wants to know: `--sectors 14` is
SPLSTARS' blob and shows the 720KB disk taking a third call for one sector.
It prices BOTH reads, because a longer blob moves every kernel sector behind
it and stage 2's read is cylinder-bounded: `--sectors 12` is free for stage 1
on every geometry and costs stage 2 a call on 720KB.

PERFORMANCE.md's rule is that disk work is priced in CALLS and not in sectors -
one int 13h is 1-2 disk revolutions whatever it moves, near enough 400 ms on
the field machine - and stage 1's read of stage 2 is the very first of them.

THE COUNT IS NOT A FUNCTION OF THE SECTOR COUNT ALONE, which is the whole
reason this file exists. boot/boot.asm bounds a run at the TRACK, and
KERNEL.SYS starts wherever the BPB puts the data area - so the same
BOOT2_SECS splits differently on each geometry, and the boundary is in a
different place on each:

    BOOT2_SECS   360KB          720KB          1.2MB        1.44MB
        13       6 + 7          4 + 9          1 + 12       3 + 10
        14       6 + 8          4 + 9 + 1      1 + 13       3 + 11
        19       6 + 9 + 4      4 + 9 + 6      1 + 15 + 3   3 + 16
        22       6 + 9 + 7      4 + 9 + 9      1 + 15 + 6   3 + 18 + 1
        23       6 + 9 + 8      4 + 9 + 9 + 1  1 + 15 + 7   3 + 18 + 2

**720KB is the tight one at 13 and 13 is exactly its last sector.** The 14th
costs a whole extra int 13h to move ONE sector, which is the worst shape a read
has. That was found by measuring SPLSTARS=1 (which took 14, SPEC.md 15.3.8.5)
after it had been asserted in a commit message that the sector was free, on
the strength of the 360KB arithmetic alone.

So this asserts a CALL COUNT PER GEOMETRY, not one number for all of them - the
table above is why, and one number was the shape of the original mistake.
SPEC.md 2.9.12 spent the third call on the two 9-sector geometries; 1.44MB is
still two and 21 is the last size that keeps it there. It is a ratchet rather
than a law: growing the blob past a boundary is a decision somebody may take,
and then THAT GEOMETRY's row moves with a reason beside it - what it may not be
is a thing nobody noticed.

Host-side and exact: it reads the images `make` just built, finds KERNEL.SYS
in the root directory, and walks the runs the way the sector does - bounded
at the track AND at the 64KB DMA page of the destination, which is the blob's
own segment (HEAP_PARA, the map's BLOB_SEG_AT: boot.asm's two bounds), and
for EACH KERNEL'S OWN blob length, read off its kernel.kz.json. Both were
missing until BOOT3-PLAN wave 0 moved this row to the FAST tier: it read the
literal 13 out of `BOOT2_SECS equ 13 + ...` for every kernel, so it priced
kern_small's 11-sector blob as 13, and it walked no page, so it reported
small360's blob - 0xF200..0x10800, across the page at 0x10000 - as two calls
where stage 1 makes three. No emulator
- and MartyPC cannot host a 720KB drive with the ROM sets in this tree anyway,
which is precisely how the boundary got missed.
"""
import os
import struct
import sys

from t_image import SETUP_IMAGES, MEGA_SETUP_IMAGES, COMPANIONS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))

# ...AND THE RATCHET IS PER GEOMETRY, because the four do not share an answer
# and never did - the paragraph above is the whole reason this file exists, and
# one number for all of them was the shape of the mistake it was written to
# catch. SPEC.md 2.9.12 took the blob from 13 sectors to 19 for the boot-only
# bodies in docs/plans/LAST-DROP-BYTES.md, which spends the third call on the two
# 9-sector geometries and none on the release one.
#
# **AND THEN SPEC.md 2.5.2 TOOK IT BACK TO 8**, by splitting the overlay by
# lifetime: the bodies that are dead at the first mount ride the kernel's own
# read into the FAT window instead, and only the 1,319 bytes that must outlive
# it stay in the blob. So the third call is given back on both 9-sector
# geometries and the ratchet closes behind it - all of them are TWO now, and
# the 1.44MB row has been two throughout.
#
# The numbers each row cites are the sizes at which its own count changes, and
# they are the reason to keep the rows apart rather than collapse them to one
# figure: 13 is the last two-call blob on 720KB, 15 on 360KB, 16 on 1.2MB and
# 21 on 1.44MB, so a growth that is free on the release geometry can still buy
# a call on the other three - and 720KB is still the one that binds.
#
# **BOOT3-PLAN WAVE 4 TOOK EVERY KERNEL'S BLOB TO SEVEN** (2026-11-08): `.boot2`
# back to the loader, the splash, the first tick's probe and the status line,
# everything else to `.boot3` (tests/blobbodies.txt keeps it there). Seven is
# two calls on every geometry - 4 + 3, 4 + 3, 1 + 6, 3 + 4 - so these rows do
# not move for kern_big; what moves is SEVEN FEWER SECTORS before the bar, and
# kern_small's third call (below).
IMAGES = {
    "os8088-360.img": (2, "4 + 3 at 7 sectors (4 + 9 at 13; 6 + 2 at 8 and "
                          "6 + 9 + 4 at 19); 13 is the last two-call blob"),
    "os8088-720.img": (2, "4 + 3 at 7 (4 + 9 at 13, this geometry's last "
                          "two-call blob: the 14th sector was the price)"),
    "os8088-120.img": (2, "1 + 6 at 7 - the data area starts one sector "
                          "short of a cylinder end here, so the first call "
                          "is a single sector and 16 is the last two-call "
                          "blob"),
    "os8088.img":     (2, "3 + 4 at 7, and 21 is the last size that is two "
                          "calls here - the next one is not free"),
    # the 128KB machine's (SPEC.md 24.5.7): kern_small's disks put KERNEL.SYS
    # at LBA 12, two sectors earlier than the 360KB and 720KB disks above
    # ...and at kern_small's OWN length, 11, with stage 1's page bound: its
    # blob is read to 0xF200 and the 64KB page ends at 0x10000, 7 sectors in,
    # so the second track's run splits - 6 + 1 + 4. The row read 2 while the
    # model priced a 13-sector blob and walked no page (BOOT3-PLAN 12, "found
    # on the way"); the model now walks what boot.asm does, and the count is
    # PREDICTED until os88boot on small360 confirms it (the final pass).
    # ...AND BOOT3-PLAN WAVE 4 GAVE IT BACK (2026-11-08): the blob is seven
    # sectors and kernel.asm's BLOB_LIFT rounds it up onto the page when it
    # would straddle one (its page term; at wave 4's lift it would have sat at
    # 0xF800 and read 4 + 2 + 1), so it is read at 0x10000 as 6 + 1
    "small360.img":   (2, "6 + 1 at 7, the blob at 0x10000 - on the DMA page "
                          "rather than across it (6 + 1 + 4 at 11, at "
                          "0xF600, was the third call)"),
    "small720.img":   (2, "6 + 1 at 7, the 360KB small disk's shape"),
    # the sound debug disk (SPEC.md 127): each geometry's system disk shape,
    # its kernel at the same LBA, so the same calls
    "debug-sound-360.img": (2, "os8088-360.img's shape"),
    "debug-sound-720.img": (2, "os8088-720.img's shape"),
    "debug-sound-120.img": (2, "os8088-120.img's shape"),
    "debug-sound.img":     (2, "os8088.img's shape"),
    # ...and the input debug disk (SPEC.md 127.5), the same shape again
    "debug-input-360.img": (2, "os8088-360.img's shape"),
    "debug-input-720.img": (2, "os8088-720.img's shape"),
    "debug-input-120.img": (2, "os8088-120.img's shape"),
    "debug-input.img":     (2, "os8088.img's shape"),
}
# ...whose kernel is build/smallk's, so its stage-2 read is priced off that
# kernel's own packed layout and not the big one's
KERNEL_TREE = {"small360.img": "smallk", "small720.img": "smallk",
               **dict.fromkeys(MEGA_SETUP_IMAGES, "megak")}
for image, system in SETUP_IMAGES.items():
    IMAGES[image] = IMAGES[system]
for image in MEGA_SETUP_IMAGES:
    IMAGES[image] = (2, "matches its protected-mode system floppy")


def boot2_secs(sub=""):
    """The blob's length IN THE KERNEL ON THAT DISK: kernel.kz.json's `blob`
    (BOOT2_PAD), which tools/os88kz.py writes off the assembly itself. It was
    the literal `13` read out of `BOOT2_SECS equ 13 + BOOT2_KNOBSEC -
    BOOT2_SMALLSEC`, which is kern_big's and was applied to kern_small's 11."""
    k = kz(sub)
    if k is None:
        raise SystemExit("t_blobruns: no build/%skernel.kz.json - run make "
                         "first" % (sub + "/" if sub else ""))
    if k["blob"] % 512:
        raise SystemExit("t_blobruns: %s's blob is %d bytes, not whole sectors"
                         % (sub or "build", k["blob"]))
    return k["blob"] // 512


def blobseg(sub=""):
    """Where stage 1 reads the blob - HEAP_PARA, the map's BLOB_SEG_AT - for
    its DMA-page bound."""
    import re
    path = os.path.join(ROOT, "build", sub, "kernel.map")
    m = re.search(r"^([0-9A-F]{8})\s+BLOB_SEG_AT\s*$",
                  open(path, errors="replace").read(), re.M)
    if not m:
        raise SystemExit("t_blobruns: no BLOB_SEG_AT in %s" % path)
    return int(m.group(1), 16)


def runs(path, nsec, dest=None):
    """The (cyl, head, sector, count) runs stage 1 asks for, off the image."""
    d = open(path, "rb").read()
    bps = struct.unpack("<H", d[11:13])[0]
    spc = d[13]
    res = struct.unpack("<H", d[14:16])[0]
    nfat = d[16]
    rootn = struct.unpack("<H", d[17:19])[0]
    fatsz = struct.unpack("<H", d[22:24])[0]
    spt = struct.unpack("<H", d[24:26])[0]
    heads = struct.unpack("<H", d[26:28])[0]
    rootlba = res + nfat * fatsz
    datalba = rootlba + (rootn * 32 + bps - 1) // bps

    start = None
    for i in range(rootn):
        off = rootlba * bps + i * 32
        e = d[off:off + 32]
        if e[0] == 0x00:
            break
        if e[0:11] == b"KERNEL  SYS":
            start = datalba + (struct.unpack("<H", e[26:28])[0] - 2) * spc
            break
    if start is None:
        raise SystemExit("t_blobruns: no KERNEL.SYS in %s" % path)
    if start != datalba:
        raise SystemExit("t_blobruns: KERNEL.SYS is not the first file in %s - "
                         "boot/boot.asm derives its LBA as the data area's and "
                         "would read somebody else's sectors" % path)

    out, lba, left = [], start, nsec
    while left:
        cyl, rem = divmod(lba, spt * heads)
        head, sec = divmod(rem, spt)
        run = min(spt - sec, left)          # sec is 0-based here
        if dest is not None:                # ...and boot.asm's second bound,
            page = (-((dest << 4) & 0xFFFF)) & 0xFFFF   # the 64KB DMA page
            if page:
                run = min(run, page >> 9)
            dest += run * 32
        out.append((cyl, head, sec + 1, run))
        lba += run
        left -= run
    return spt, out, (start, heads)


# --- STAGE 2's READ, which the blob's length MOVES (SPEC.md 2.9.14) ----------
# A longer blob pushes every kernel sector after it one sector along, and
# stage 2's read of the kernel is bounded at the CYLINDER (SPEC.md 18.91.1) -
# so a sector of blob that costs stage 1 nothing can still cost stage 2 a call,
# at the far end of the read where nobody looks. This walks the read exactly as
# boot/boot2.asm's read_run does: on an 8088 the run ends at the first of the
# cylinder's end and the sectors still wanted - with the packed kernel
# (SPEC.md 2.9.13) the plain head is read first, at the track, and the packed
# tail after it. The 64KB DMA page of the DESTINATION was a third bound until
# SPEC.md 2.9.13.7, which reads a run the page would cut whole to the next
# page's start and copies it down: a call a page boundary, given back.
KERNEL_SEG = 0x0060


def kz(sub=""):
    path = os.path.join(ROOT, "build", sub, "kernel.kz.json")
    if not os.path.exists(path):
        return None                         # NOKZIP: the plain read
    import json
    return json.load(open(path))


def stage2_calls(start, spt, heads, nsec_blob, k, tail=0):
    runmax = spt * heads                    # an 8088's bound: the cylinder
    lba = start + nsec_blob
    if k:
        # the plain head at the TRACK bound since the big review's BR-1 part 2
        # (boot2.asm: the splash's first tick runs those sectors before the
        # canary has looked at anything), the tail at the gate's cylinder
        parts = [(k["headsecs"], 0, spt),
                 (k["ksecs"] - k["headsecs"] + tail, k["rpara"], runmax)]
    else:
        return None
    calls = 0
    for left, rpara, bound in parts:
        while left:
            run = min(left, bound - lba % bound)
            calls += 1
            lba += run
            left -= run
    return calls


# ...AND THE RATCHET FOR IT IS PER GEOMETRY TOO, for the blob's own reason.
# The counts are the shipped build's at SPEC.md 2.9.14 (BOOT2_SECS 10, a
# 155-sector packed kernel read as a 9-sector plain head and a tail), and the
# model was checked against MartyPC's FDC rather than trusted: os88boot on the
# 360KB disk reads 165 sectors in 13 READ commands, which is the blob's 2 and
# these 11. The plain head costs a call of its own and the DMA pages one more,
# which is why it is not the cylinder count alone. 720KB is the tight one: an
# eleventh blob sector is free on every geometry and a twelfth costs 720KB a
# call (`--sectors 12`).
#
# **SPEC.md 26.10.5 TOOK THE BLOB TO ELEVEN SECTORS AND MOVED NONE OF THESE.**
# On the kernel it was written against the eleventh pushed 720KB's read over a
# cylinder (11 -> 12 calls, +213 ms measured, and the owner took it); on the
# kernel it landed on, the same sector costs no call anywhere - os88boot on
# os8088_5150_herc_sb_720_gla reads the loader in 14 int 13h either way, 5,889
# against 5,930 ms. Which way it falls is the KERNEL's length and not the
# blob's, so the next kernel that grows may move this row, with a reason.
#
# **THE BIG REVIEW'S BR-1 (part 2) SPENT ONE ON FOUR OF THE SIX, ON PURPOSE.**
# The plain head is read at the TRACK bound now, because the splash's first
# tick runs those sectors before the canary has checked anything, and on a
# BIOS that flips at the wrong sector a head read across a flip ran the other
# head's bytes as vid_setmode. Where the head crosses a track that is one call
# more - kern_big's 1.2MB (head LBA 42..50) and 1.44MB (46..54) disks and both
# kern_small disks (23..31) - and where it does not (kern_big 360KB and 720KB,
# 27..35, one track) it is nothing. PREDICTED, ~170-400 ms an 8088 boot on
# those four, until os88boot measures it in the final pass.
#
# **BOOT3-PLAN WAVE 4 GAVE THREE OF THEM BACK, AND ONE MORE** (2026-11-08). A
# 7-sector blob moves the plain head six sectors earlier on every disk, and
# the head is now the resident window itself (the Makefile's KZ_HEADMIN 0: 5
# sectors, 6 on kern_mega), chosen per disk off this model - so the 1.2MB and
# 1.44MB heads are one track run again and the tails start better placed:
# 1.2MB 9 -> 7, 1.44MB 8 -> 7, both small disks 8 -> 7. 360KB and 720KB stay
# at 11 and are now EXACTLY FULL: the packed tail ends on the cylinder at LBA
# 180, so ONE more packed sector of KERNEL.SYS costs those two disks a call
# after the bar (`--tail 1` shows it; 1.2MB has 15 to spare, 1.44MB 17, the
# small disks 5). That is where cylinders fall, not slack anybody spent; a
# head of 8 or 9 would buy 17 sectors of it for two calls more. PREDICTED,
# like the rest of this table, until os88boot measures it in the final pass.
#
# **THE ELENDILON MERGE SPENT THAT SECTOR AND BOOT3-PLAN 16.16 GOT IT BACK**
# (2026-11-09). 240 bytes of kern_big `.cold` (READ_SEQ's run and map) took
# KERNEL.SYS from 84,864 to 85,072, 80 past 166 sectors, and these two rows
# to 12; font_init back in the blob (its 236 bytes out of the packed file)
# and a 28-byte golf of the READ_SEQ wrapper put it at 84,848 - 166 sectors,
# 144 bytes under the 167th - and both rows at 11 again, still 0 sectors
# free. The 1.2MB and 1.44MB spares (15, 17) hold R FIXED, and R is fixed
# only while the tail's unpacked-less-packed + 64 stays in (20,480, 20,992]
# (20,820 at 16.16: 172 bytes of growth, 340 of shrink) - and 1.2MB reads 8
# at R 20,480 and at 21,504 alike, so its spare is not the 15 it looks.
#
# **SPEC.md 2.9.13.6 AND 2.9.13.7 TOOK ONE MORE OFF THREE OF THEM** (BOOT3-PLAN
# 16.18). The DMA page is a bounce in read_run now, not a third bound, so the
# run that crossed 0x10000 is one call where it was two - and the block
# dictionary packs kern_big's tail 464 bytes smaller (159 -> 158 sectors,
# R 20,992 -> 21,504). 360KB and 720KB 11 -> 10, 1.44MB 7 -> 6; 1.2MB stays 7
# and the small disks 7 (kern_small's read never reaches 0x10000). The
# dictionary ALONE would have cost 1.2MB a call (7 -> 8: the larger R moved the
# page cut into a run), which is the bounce's other virtue - a page boundary
# no longer decides where a run starts, so R cannot move a call by moving it.
# The dictionary's sector is 360KB's and 720KB's slack now: the tail ends at
# LBA 178, one short of the cylinder (`--tail 2` is their eleventh call);
# 1.2MB has 16 spare, 1.44MB 18, the small disks 9.
#
# **THE 2026-12-02 RE-CUT OF BOUNCE-BONANZA ONTO ELENDILON SPENT IT** - the
# merged kern_big (elendilon's kernel plus bounce-bonanza's KHP_FSXSOLO,
# SPEC.md 53.2.4, and lz_decomp_x's preset dictionary, 20.13.3) packs to
# 85,008 bytes, past LBA 179, so the 360KB and 720KB system disks (and the
# debug disks' 720KB twins) read the tail in 11 calls again. Recorded as the
# merge's cost for the owner to take or golf back; PREDICTED one call, ~170-400
# ms of an 8088 boot, until os88boot measures it.
#
# **SPEC.md 39.35 (VID_MCGA, 2026-12-03) SPENT IT AGAIN ON 360KB AND 720KB.**
# The MCGA's mode 11h desktop is +148 bytes of kern_big (the 1bpp arms of the
# depth tests, the mode set and its clear, fsx_kcard, the About line), +96
# packed: KERNEL.SYS 84,960 -> 85,056, one sector more, and that sector is the
# next cylinder's on the two 9-sector disks - 10 -> 11 calls, ONE int 13h
# after the bar, PREDICTED ~200-400 ms on an 8088. 1.2MB, 1.44MB and both
# small disks unchanged. The owner's to take or to send back for a golf; 64
# packed bytes is the distance.
STAGE2 = {
    "os8088-360.img": 11,   # head 5 at LBA 21..25, the tail 26..179: 0 free
    "os8088-720.img": 11,   # (the 360KB disk's shape)
    "os8088-120.img": 7,    # 9 at blob 13 / head 9 (BR-1's track-bound head)
    "os8088.img": 6,        # 8 at blob 13 / head 9; 7 until the bounce
    "small360.img": 7,      # kern_small, 98 sectors packed, after its OWN
    "small720.img": 7,      # 7-sector blob; 8 at blob 11
    "debug-sound-360.img": 11,  # each its system disk's
    "debug-sound-720.img": 11,
    "debug-sound-120.img": 7,
    "debug-sound.img": 6,
    "debug-input-360.img": 11,
    "debug-input-720.img": 11,
    "debug-input-120.img": 7,
    "debug-input.img": 6,
}

for image, system in SETUP_IMAGES.items():
    STAGE2[image] = STAGE2[system]
STAGE2.update({"megasetup.img": 8, "megasetup120.img": 9})


def main():
    argv = sys.argv[1:]
    asked = tail = None
    while argv:
        if argv[0] in ("--sectors", "--tail") and len(argv) > 1:
            if argv[0] == "--sectors":
                asked = int(argv[1])
            else:
                tail = int(argv[1])
            argv = argv[2:]
        else:
            raise SystemExit("usage: t_blobruns.py [--sectors N] [--tail N]")
    if asked is not None:
        print("  (asked for %d blob sectors, not each kernel's own)" % asked)
    if tail:
        print("  (and %d more packed sectors in stage 2's tail)" % tail)
    fail = []
    seen = []
    for img, (cap, why) in IMAGES.items():
        sub = KERNEL_TREE.get(img, "")
        path = os.path.join(ROOT, "build", img)
        if not os.path.exists(path):
            if img in MEGA_SETUP_IMAGES:
                continue
            # a FAILURE, not a skip: this row used to print "not built" and
            # pass, so a geometry nobody had built was a geometry whose
            # blob ratchet was never read at all
            fail.append("%s: not built - run make first; the ratchet for "
                        "this geometry (%s) cannot be read off a disk that "
                        "is not there" % (img, why))
            continue
        # On a data disk the expected number of blob reads is zero.
        # It must refuse boot before stage 1 can read the package as code.
        for disk in COMPANIONS.get(img, ()):
            data = os.path.join(ROOT, "build", disk)
            if os.path.exists(data):
                with open(data, "rb") as f:
                    if b"Not a bootable disk." not in f.read(512):
                        fail.append(f"{data}: missing the non-bootable floppy stub")
        nsec = asked if asked is not None else boot2_secs(sub)
        spt, r, (start, heads) = runs(path, nsec, blobseg(sub))
        seen.append(len(r))
        print("  %-16s SPT=%-2d  %d call(s) of %d for %d sectors: %s"
              % (img, spt, len(r), cap, nsec,
                 " + ".join("%d@C%dH%dS%d" % (n, c, h, s) for c, h, s, n in r)))
        if len(r) > cap:
            fail.append("%s: the blob takes %d int 13h calls and this "
                        "geometry's ratchet is %d (%s). One call is 1-2 "
                        "revolutions WHATEVER it moves (PERFORMANCE.md Part "
                        "2), so the last run here costs a whole one to move %d "
                        "sector(s). Either the blob fits again or THIS "
                        "geometry's row moves with a reason beside it "
                        "(SPEC.md 15.3.8.5, 2.9.12)"
                        % (img, len(r), cap, why, r[-1][3]))

        k = kz(sub)
        n2 = stage2_calls(start, spt, heads, nsec, k, tail or 0)
        if n2 is not None:
            cap2 = STAGE2[img]
            print("  %-16s stage 2 reads the kernel in %d call(s) of %d"
                  % ("", n2, cap2))
            if n2 > cap2:
                fail.append("%s: stage 2's kernel read takes %d int 13h calls "
                            "and this geometry's ratchet is %d. The blob's "
                            "length moves every kernel sector after it, and "
                            "the read is cylinder-bounded (SPEC.md 18.91.1, "
                            "2.9.14) - so either the kernel or the blob grew "
                            "past a cylinder, and that is a decision with a "
                            "reason beside this row, not a drift"
                            % (img, n2, cap2))

    for f in fail:
        print("FAIL: %s" % f)
    print("blobruns: %s" % ("FAILED" if fail else
                            "stage 1 calls per tested image: %s"
                            % "/".join(str(n) for n in seen)))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
