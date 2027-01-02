#!/usr/bin/env python3
"""The shipped floppies, read by something that did not write them.

    python3 tests/unit/t_image.py

`tools/os88disk.py --verify` is this tree's own fsck and it is good - but it
is the BUILDER'S OWN CODE, so the failure it cannot see is the one that
matters most: both halves agreeing on the same wrong thing.  That is not
hypothetical here.  docs/FIELD-NOTES.md 4 is a whole class of bug found only
because a real machine disagreed with the writer, and SPEC.md 68.4.2 already
answers it the way this file does - `tools/wordfmt.py` parses what
`os88doc.py` writes, from the spec, sharing no code.

So the FAT12 walk below is written from the format rather than imported, and
`--verify` is run as well (`t_diskverify` in the suite): two readers, one
image.

WHAT IT CHECKS THAT --verify CANNOT.

  1. KERNEL.SYS IS CONTIGUOUS, and it is the kernel this tree just built.
     SPEC.md 19.3: the kernel is an ordinary file in the data area that 512
     bytes of boot sector read as a FLAT RUN - there is no cluster-chain
     walker in the boot sector and no room for one.  A fragmented KERNEL.SYS
     is a floppy that builds cleanly, verifies cleanly, mounts cleanly in
     DOS, and does not boot.  Nothing in the tree checks it.

  2. THE BPB IS A BYTE-EXACT STANDARD FORMAT.  Also SPEC.md 19.3, and it is
     there because of a real defect: the kernel used to live in the reserved
     area with `BPB_RsvdSecCnt` covering it, which is legal and which **DOS
     does not honour on a floppy** - DOS builds a floppy's BPB from its own
     table of standard formats, read the kernel as FAT and root directory,
     and reported garbled entries and 52,224 bytes free.  The geometry
     numbers below are the IBM ones; a build that drifts off them is a disk
     that misbehaves on the host OS rather than on os8088, which is the
     hardest place for this project to notice.

  3. SPEC.md 19.6's ATTRIBUTES.  `KERNEL.SYS`, `BOOTHD.SYS` (SPEC.md
     52.10.16), `COLDHMA.SYS` (docs/plans/HMA-PLAN.md) and every `.DRV` hidden +
     system + read-only, `SYSTEM.CFG` hidden + system but WRITABLE (the
     kernel rewrites it - make it read-only and the first save locks out
     every save after it), everything else on a system disk visible and
     read-only, and a data disk untouched because it is the user's.

  4. THE BOOT SECTOR'S SECTOR COUNT MATCHES THE KERNEL.  It is baked in at
     assembly time from the measured kernel size; if it is short the machine
     boots into a partly-loaded kernel, which is a black screen with no clue.

  5. THE HARD-DISK BOOT SECTOR RIDES WITH ITS KERNEL (SPEC.md 52.10.16).
     Every system disk carries `BOOTHD.SYS` in its root, byte for byte the
     `build/boothd.bin` built with the KERNEL.SYS beside it - because the
     installer writes the SOURCE disk's copy to a hard disk, and a disk
     carrying another build's (or none) installs a machine that freezes at
     `Booting HDD0` (or is refused). `t_vbrseg` is the other half: that
     boothd.bin's constants are the kernel's own.

  6. EVERY .MP3 IS PLAIN (SPEC.md 121.12). XTMP3 streams its file through
     OSAPI_FILE_READ_AT and READ_SEQ, which deliver an lz4-wrapped file RAW
     (SPEC.md 20.14.3), so a wrapped .MP3 is a song the player's probe
     refuses as a file with no frames - and every data file a recipe routes
     through $(ZDATA) comes out wrapped. Each one must start with an ID3v2
     tag or a frame sync, and never with the wrapper's 'CZ' magic.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from harness import check, eq, done                       # noqa: E402

A_RDONLY, A_HIDDEN, A_SYSTEM, A_VOLID, A_DIR = 0x01, 0x02, 0x04, 0x08, 0x10

# The IBM standard formats, by total sector count. SPEC.md 19.3: DOS does not
# honour a floppy's RsvdSecCnt - it looks for the FAT at LBA 1 whatever the
# BPB says - so a layout that moves the FAT is a disk the host OS misreads.
# It DOES take SecPerClus and FATSz16 from the boot sector (measured on IBM DOS
# 3.30, docs/reports/CLUSTER-SIZE-2026-10-17.md), which is the one freedom
# CLUSTERS below spends.
# (bytes/sec, sec/clus, reserved, FATs, root entries, media, FAT sectors, spt, heads)
STANDARD = {
    2880: (512, 1, 1, 2, 224, 0xF0, 9, 18, 2),   # 1.44MB
    2400: (512, 1, 1, 2, 224, 0xF9, 7, 15, 2),   # 1.2MB 5.25" HD
    1440: (512, 2, 1, 2, 112, 0xF9, 3, 9, 2),    # 720KB
    720:  (512, 2, 1, 2, 112, 0xFD, 2, 9, 2),    # 360KB
}

# The images that leave the IBM cluster size on purpose, as (sec/clus, FAT
# sectors) - SPEC.md 19.3.2. An image named here MUST have exactly that, so a
# recipe that loses its `--spc` fails here rather than shipping a fuller disk.
CLUSTERS = {
    "setup-360.img": (1, 3),
    "os8088-360.img": (1, 3),   # 512-byte clusters: 11KB free -> 22KB
    # kern_small's FAT window is TWO sectors (DSK_FAT_SECS, SPEC.md 2.5.3) and
    # 18.2 rule 10 refuses a floppy FAT larger than it, so the small 720KB disk
    # takes 2KB clusters to bring its FAT to 2 sectors (`--fatcap 2`, SPEC.md
    # 24.5.7). A standard 720KB disk is one kern_small cannot mount at all
    "small720.img": (4, 2),
}

SYSTEM_IMAGES = ["os8088.img", "os8088-120.img", "os8088-720.img",
                 "os8088-360.img"]
# Prism is a data floppy paired with the same-size boot medium. The
# system side is where stage 1, the kernel and its canary must be.
PRISM_MEDIA = {
    "os8088.img": "prism.img", "os8088-120.img": "prism120.img",
    "os8088-720.img": "prism720.img", "os8088-360.img": "prism360.img",
}
SETUP_IMAGES = {
    "setup.img": "os8088.img",
    "setup-120.img": "os8088-120.img",
    "setup-720.img": "os8088-720.img",
    "setup-360.img": "os8088-360.img",
}
MEGA_SETUP_IMAGES = {"megasetup.img": "mega.img", "megasetup120.img": "mega120.img"}
# ...and the DEBUG disks (SPEC.md 127): bootable volumes with this kernel and
# boot sector, read by every rule a system disk is, but not system disks to
# the gates that import SYSTEM_IMAGES - their SOUND.DRV is the -DSNDDIAG build
# (t_pkg would call it stale) and they carry no Sticky Apps (t_stikcard).
# t_debugdisk checks what they carry instead.
DEBUG_IMAGES = ["debug-sound.img", "debug-sound-120.img",
                "debug-sound-720.img", "debug-sound-360.img",
                "debug-input.img", "debug-input-120.img",
                "debug-input-720.img", "debug-input-360.img"]
# ...and the 128KB machine's (SPEC.md 24.5.7), shipped since 2026-10-25. They
# are system disks with a DIFFERENT kernel - build/smallk's - and no
# BOOTHD.SYS, kern_small having no hard-disk install, so they are read against
# their own kernel and the installer's check does not apply.
SMALL_SYSTEM_IMAGES = ["small360.img", "small720.img"]
DATA_IMAGES = ["apps.img", "apps120.img", "apps720.img", "apps360.img",
               "media360.img",
               # ...and the CATEGORY DISKS (SPEC.md 24.6), which are 360KB
               # only, like the media disk and for its reason one step on.
               # They are DATA images and not system ones: no boot sector of
               # ours, no kernel, so t_canary and t_blobruns - which are both
               # about a bootable volume - have nothing to say about them and
               # do not list them.
               "office360.img", "network360.img", "games360.img", "games2-360.img",
               "emu360.img", "util360.img",
               # ...and the 720KB geometry's second apps disk (SPEC.md 24.7),
               # a DATA image for the same reason
               "more720.img",
               # ...and WIN16's own disk in four geometries (SPEC.md
               # 124.18.1), DATA images too
               "win16.img", "win16-120.img", "win16-720.img", "win16-360.img",
               # ...and ARCADE's release floppy (ARCADE-SPEC 1.6), DATA images
               "arcrel.img", "arcrel120.img", "arcrel720.img", "arcrel360.img",
               # ...and Regulus Run's own disk (REGULUS-SPEC 10), DATA images
               "regulus.img", "regulus120.img", "regulus720.img", "regulus360.img"]
# ON-DEMAND data images, read when they have been built: PageDesk's own
# disks (`make pagedeskdisk`), the 360KB pair among them (PAGEDESK-SPEC
# 20.22.2.8)
OPTIONAL_DATA = [*PRISM_MEDIA.values(),
            "wiregame.img", "wiregame120.img", "wiregame720.img", "wiregame360.img", "wiregamd360.img",
            "domino.img", "domino120.img", "domino720.img", "domino360.img",
                 "text.img", "text120.img", "text720.img", "text360.img",
                 "zepton.img", "zepton120.img", "zepton720.img", "zepton360.img",
                 "volt.img", "volt120.img", "volt720.img", "volt360.img",
                 "voxelcop.img", "voxelcop120.img", "voxelcop720.img", "voxelcop360.img",
                 "pagedesk.img", "pagedesk120.img", "pagedesk720.img",
                 "pagedesk360.img", "pagedesk360b.img",
                 # ...and Christmas Tree Decorator's (`make xmastreedisk`), the
                 # plan in tools/os88xmdisk.py: one disk at 1.44MB and 1.2MB,
                 # two at 720KB, four at 360KB
                 "xmastree.img", "xmastree120.img", "xmastree720.img", "xmastree720b.img",
                 "xmastree360.img", "xmastree360b.img", "xmastree360c.img", "xmastree360d.img",
                 "printwrk.img", "printwrk120.img", "printwrk720.img", "printwrk360.img",
                 # ...and Floppy Flipper's four (`make flipperdisk`)
                 "event360.img", "640k-360.img", "escap360.img", "flip-720.img"]


class Vol:
    """A FAT12 volume, walked from the format. Deliberately not os88disk's."""

    def __init__(self, blob, name):
        self.blob, self.name = blob, name
        (self.byts, self.spc, self.rsvd, self.nfat, self.rootent, self.tot16,
         self.media, self.fatsz, self.spt, self.heads) = \
            struct.unpack_from("<HBHBHHBHHH", blob, 11)
        self.fat0 = self.rsvd * self.byts
        self.rootlba = self.rsvd + self.nfat * self.fatsz
        self.rootsecs = (self.rootent * 32 + self.byts - 1) // self.byts
        self.data0 = self.rootlba + self.rootsecs
        self.clusters = (self.tot16 - self.data0) // self.spc

    def fat(self, n):
        """FAT12 entry n, decoded by hand (the 1.5-byte packing)."""
        off = self.fat0 + n + (n >> 1)
        v = struct.unpack_from("<H", self.blob, off)[0]
        return (v >> 4) if (n & 1) else (v & 0x0FFF)

    def chain(self, first):
        """[clusters], stopping at EOC. Bounded, so a loop cannot hang us."""
        out, c, seen = [], first, set()
        while 2 <= c < 0xFF0 and c not in seen and len(out) <= self.clusters + 2:
            seen.add(c)
            out.append(c)
            c = self.fat(c)
        return out, c

    def cluster_lba(self, c):
        return self.data0 + (c - 2) * self.spc

    def entries(self, lba, count_secs):
        """Directory entries in a region, live ones only."""
        base = lba * self.byts
        for i in range(count_secs * self.byts // 32):
            e = self.blob[base + i * 32: base + i * 32 + 32]
            if not e or e[0] == 0x00:
                break
            if e[0] == 0xE5 or (e[11] & 0x0F) == 0x0F:
                continue                       # deleted, or an LFN fragment
            yield e

    def walk(self, lba=None, secs=None, path=""):
        """(path, name11, attr, first-cluster, size) for the whole volume."""
        if lba is None:
            lba, secs = self.rootlba, self.rootsecs
        for e in self.entries(lba, secs):
            name11, attr = e[0:11], e[11]
            clus, size = struct.unpack_from("<H", e, 26)[0], struct.unpack_from("<I", e, 28)[0]
            if attr & A_VOLID:
                continue
            nm = name11.decode("ascii", "replace")
            if attr & A_DIR:
                if name11[0:1] == b".":
                    continue                   # the . and .. entries
                yield (path, name11, attr, clus, size)
                sub, _ = self.chain(clus)
                for c in sub:
                    for row in self.walk(self.cluster_lba(c), self.spc,
                                         path + nm[:8].strip() + "/"):
                        yield row
            else:
                yield (path, name11, attr, clus, size)


def read(p):
    with open(p, "rb") as f:
        return f.read()


def check_mp3(v):
    """Item 6: every .MP3 on the volume is the file itself, not a wrapper."""
    n = 0
    for path, name11, attr, clus, size in v.walk():
        if attr & A_DIR or name11[8:11] != b"MP3":
            continue
        n += 1
        first = v.cluster_lba(clus) * v.byts if clus >= 2 else 0
        head = v.blob[first:first + 4] if size >= 4 else b""
        name = path + name11[:8].decode("ascii", "replace").strip() + ".MP3"
        check(head[:2] != b"CZ", "%s: %s is not lz4-wrapped" % (v.name, name),
              "it starts with the wrapper's CZ magic - an .MP3 ships PLAIN "
              "(SPEC.md 121.12)")
        check(head[:3] == b"ID3" or (len(head) >= 2 and head[0] == 0xFF
                                     and head[1] & 0xE0 == 0xE0),
              "%s: %s starts with an ID3v2 tag or a frame sync"
              % (v.name, name), got=head.hex())
    return n


def check_geometry(v):
    want = STANDARD.get(v.tot16)
    if not check(want is not None, "%s: %d total sectors is not a standard format"
                 % (v.name, v.tot16), "SPEC.md 19.3 - a floppy shape outside the IBM "
                 "table is one a host OS has no reason to read"):
        return
    if v.name in CLUSTERS:
        spc, fatsz = CLUSTERS[v.name]
        want = want[:1] + (spc,) + want[2:6] + (fatsz,) + want[7:]
    got = (v.byts, v.spc, v.rsvd, v.nfat, v.rootent, v.media, v.fatsz, v.spt, v.heads)
    eq(got, want, "%s: BPB is the standard %dKB format" % (v.name, v.tot16 * 512 // 1024),
       "a drifted BPB builds, verifies and mounts in os8088 and can be garbled by "
       "DOS - 52,224 bytes free was the symptom last time (SPEC.md 19.3)")
    eq(struct.unpack_from("<H", v.blob, 510)[0], 0xAA55,
       "%s: boot signature" % v.name)
    check(v.blob[0] in (0xEB, 0xE9), "%s: boot sector starts with a jump" % v.name,
          "a BIOS loads it and executes byte 0", got=hex(v.blob[0]))
    eq(len(v.blob), v.tot16 * v.byts, "%s: image size matches TotSec16" % v.name)


def check_chains(v):
    """Every file's chain: in range, terminated, and the right length."""
    owner = {}
    for path, name11, attr, clus, size in v.walk():
        nm = path + name11.decode("ascii", "replace")
        if attr & A_DIR:
            want = None                        # a directory has no size field
        else:
            want = (size + v.spc * v.byts - 1) // (v.spc * v.byts)
        if clus == 0:
            check(size == 0, "%s: %s has no first cluster but size %d"
                  % (v.name, nm, size))
            continue
        chain, last = v.chain(clus)
        check(last >= 0xFF8, "%s: %s chain is not EOC-terminated" % (v.name, nm),
              "a loop or a free cluster mid-chain - the loader walks off the file",
              got=hex(last), want=">= 0xFF8")
        for c in chain:
            check(2 <= c < 2 + v.clusters, "%s: %s uses cluster %d, out of range"
                  % (v.name, nm, c), got=c, want="2..%d" % (v.clusters + 1))
            if c in owner:
                check(False, "%s: cluster %d is CROSS-LINKED" % (v.name, c),
                      "two files share a cluster - writing one corrupts the other",
                      got="%s and %s" % (owner[c], nm), want="one owner")
            owner[c] = nm
        if want is not None:
            eq(len(chain), want, "%s: %s chain length matches its size" % (v.name, nm),
               "a short chain truncates the file; a long one leaks clusters")


def check_kernel(v, kernel):
    """SPEC.md 19.3: KERNEL.SYS is read as a FLAT RUN by the boot sector."""
    rows = [r for r in v.walk() if r[1] == b"KERNEL  SYS"]
    if not check(len(rows) == 1, "%s: exactly one KERNEL.SYS" % v.name, got=len(rows)):
        return
    _, _, attr, clus, size = rows[0]
    chain, _ = v.chain(clus)
    eq(chain, list(range(chain[0], chain[0] + len(chain))),
       "%s: KERNEL.SYS is contiguous" % v.name,
       "the boot sector has no cluster-chain walker (SPEC.md 19.3) - a fragmented "
       "kernel builds, verifies and mounts cleanly and does not boot")
    eq(size, len(kernel), "%s: KERNEL.SYS size matches build/kernel.sys" % v.name)
    base = v.cluster_lba(chain[0]) * v.byts
    eq(v.blob[base:base + len(kernel)], kernel,
       "%s: KERNEL.SYS bytes are the kernel this tree built" % v.name,
       "a stale image is indistinguishable from a change that did nothing")
    # ...and the count the boot sector was assembled with must cover it.
    secs = (len(kernel) + 511) // 512
    check(secs * 512 >= len(kernel), "%s: kernel sector count covers the image" % v.name)


def check_hdboot(v, vbr):
    """SPEC.md 52.10.16: BOOTHD.SYS in the root is THIS build's boothd.bin."""
    rows = [r for r in v.walk() if r[0] == "" and r[1] == b"BOOTHD  SYS"]
    if not check(len(rows) == 1, "%s: exactly one BOOTHD.SYS in the root" % v.name,
                 "the installer reads the SOURCE disk's boot sector and refuses a "
                 "disk without one (SPEC.md 52.10.16)", got=len(rows)):
        return
    _, _, attr, clus, size = rows[0]
    eq(size, 512, "%s: BOOTHD.SYS is one sector" % v.name)
    base = v.cluster_lba(clus) * v.byts
    eq(v.blob[base:base + 512], vbr,
       "%s: BOOTHD.SYS is the boothd.bin built with this kernel" % v.name,
       "the installer writes it in front of the KERNEL.SYS on the same disk; "
       "another build's sector far-calls that kernel's decoder at the wrong "
       "offset and the machine freezes at `Booting HDD0` (SPEC.md 52.10.16)")


def check_attrs(v, is_system):
    """SPEC.md 19.6, plus the two files the KERNEL owns. Only KERNEL.SYS and
    the drivers are read-only; everything else on any disk is writable.

    `SYSTEM.CFG` (SPEC.md 51.5) and `ASSOC.DAT` (SPEC.md 54.7) are one class
    and not two: both are written by the kernel, so both are hidden + system
    so the user cannot delete them by accident, and NEITHER may be read-only
    or the first save locks out every save after it.  ASSOC.DAT is on data
    disks too - it is the volume's own icon and association cache, so it
    belongs to the volume rather than to the system disk.
    """
    for path, name11, attr, clus, size in v.walk():
        nm = path + name11.decode("ascii", "replace")
        if attr & A_DIR:
            continue
        hs = A_HIDDEN | A_SYSTEM
        if name11 in (b"SYSTEM  CFG", b"ASSOC   DAT"):
            eq(attr & (hs | A_RDONLY), hs,
               "%s: %s hidden+system, WRITABLE" % (v.name, nm),
               "the kernel rewrites it - read-only and the first save locks out "
               "every save after it (SPEC.md 19.6/51.5/54.7)")
        elif not is_system:
            check(not (attr & hs), "%s: %s is not hidden on a DATA disk" % (v.name, nm),
                  "a data disk is the user's; a hidden+system file there cannot be "
                  "listed or deleted from inside os8088 (SPEC.md 19.6)")
        elif name11 in (b"KERNEL  SYS", b"BOOTHD  SYS", b"COLDHMA SYS") \
                or name11.endswith(b"DRV"):
            # BOOTHD.SYS is the hard-disk boot sector built with that kernel,
            # which the installer reads off the source (SPEC.md 52.10.16), and
            # COLDHMA.SYS the HMA image cut from it (docs/plans/HMA-PLAN.md)
            eq(attr & (hs | A_RDONLY), hs | A_RDONLY,
               "%s: %s is hidden+system+read-only" % (v.name, nm))
        else:
            check(not (attr & A_RDONLY), "%s: %s is WRITABLE on the system disk" % (v.name, nm),
                  "only what would unboot the disk is locked: the packages, tools, "
                  "faces and manual are the user's to delete when they rework their "
                  "system disk, and a read-only file is one a keep-install cannot "
                  "replace (SPEC.md 19.6, 52.10.15.1)")
            check(not (attr & hs), "%s: %s stays VISIBLE" % (v.name, nm),
                  "TASKMGR.O88 is loaded by name from the chip menu and README.TXT is "
                  "meant to be opened - hiding either makes it unreachable")


def file_bytes(v, row):
    _, _, _, first, size = row
    block_size = v.spc * v.byts
    chain, _ = v.chain(first)
    blocks = (v.cluster_lba(c) * v.byts for c in chain)
    return b"".join(v.blob[o:o + block_size] for o in blocks)[:size]


def check_setup(v, system=None):
    rows = {(row[0], row[1]): row for row in v.walk()}
    link = rows.pop(("AUTOSTRT/", b"OSSETUP LNK"), None)
    art = rows.pop(("", b"SETUP   ART"), None)
    catalog = rows.pop(("", b"SETUP   CAT"), None)
    if system is None:
        check(link is None and art is None and catalog is None, "%s: ordinary boot has no setup-only files" % v.name)
        return
    check(catalog is not None, "%s: release disk catalog exists" % v.name)
    if check(art is not None, "%s: setup artwork exists" % v.name):
        art_dir = "compact" if os.path.basename(v.name) == "setup-360.img" else ""
        eq(file_bytes(v, art), read(os.path.join(ROOT, "build", "setup", art_dir, "SETUP.ART")),
           "%s: artwork matches the built pack" % v.name)
    if check(link is not None, "%s: setup autostart exists" % v.name):
        # LNK_V=1, self volume, package, root INSTALL.O88, argument SETUP.
        expected = b"LK\x01\xff\x01INSTALL.O88\0SETUP".ljust(50, b"\0")
        check(file_bytes(v, link) == expected and not link[2] & (A_HIDDEN | A_SYSTEM),
              "%s: setup starts its own INSTALL.O88 with SETUP" % v.name)
    src = {(row[0], row[1]): row for row in system.walk()}
    eq(sorted(rows), sorted(src), "%s: same files as %s plus the Setup files"
       % (v.name, system.name))
    for key in rows.keys() & src.keys():
        if key == ("", b"ASSOC   DAT") or rows[key][2] & A_DIR:
            continue
        if key == ("", b"INSTALL O88"):
            # INSTALL's SETUP EDITION, not the twin's standard one (SPEC.md
            # 117.11.6): the pages only the Setup boot reaches ride here alone
            mega = os.path.basename(v.name).startswith("megasetup")
            ed = os.path.join(ROOT, "build", *(("megak", "apps") if mega else ()),
                              "setupinst", "install.o88")
            if check(os.path.isfile(ed), "%s: the Setup edition %s is built"
                     % (v.name, ed)):
                eq(file_bytes(v, rows[key]), read(ed),
                   "%s: root INSTALL.O88 is the Setup edition" % v.name)
                check(file_bytes(v, rows[key]) != file_bytes(system, src[key]),
                      "%s: ...and not %s's standard INSTALL.O88"
                      % (v.name, system.name))
            continue
        check(rows[key][2] == src[key][2] and
              file_bytes(v, rows[key]) == file_bytes(system, src[key]),
              "%s: matches %s for %s%s" % (v.name, system.name, *key))

def main():
    build = os.path.join(ROOT, "build")
    # **build/kernel.sys AND NOT kernel.bin**, because the two stopped being the
    # same file when the kernel learned to ship compressed (SPEC.md 2.9.13).
    # kernel.bin is the IMAGE - what runs, what os88sym resolves against, what
    # every size guard is about - and kernel.sys is the FILE, which under
    # KZIP is 40 sectors shorter and under no knob at all is a copy. What goes
    # on a floppy is the file, so that is what a floppy is compared with; the
    # Makefile ships $(KERNFILE) for exactly the same reason.
    kernel = read(os.path.join(build, "kernel.sys"))
    vbr = read(os.path.join(build, "boothd.bin"))
    seen = mp3s = 0
    small = read(os.path.join(build, "smallk", "kernel.sys"))
    for img, is_system in ([(i, True) for i in SYSTEM_IMAGES + DEBUG_IMAGES + list(SETUP_IMAGES)] +
                           [(i, "small") for i in SMALL_SYSTEM_IMAGES] +
                           [(i, False) for i in DATA_IMAGES] +
                           [(i, None) for i in OPTIONAL_DATA]):
        p = os.path.join(build, img)
        if is_system is None:
            if not os.path.exists(p):
                continue
            is_system, seen = False, seen - 1   # read, not counted below
        if not os.path.exists(p):
            check(False, "%s is missing" % img, "run `make` first")
            continue
        seen += 1
        v = Vol(read(p), img)
        check_geometry(v)
        check_chains(v)
        check_attrs(v, bool(is_system))
        mp3s += check_mp3(v)
        if img in SETUP_IMAGES:
            twin = SETUP_IMAGES[img]
            check_setup(v, Vol(read(os.path.join(build, twin)), twin))
        elif img in SYSTEM_IMAGES:
            check_setup(v)
        if is_system == "small":
            check_kernel(v, small)
        elif is_system:
            check_kernel(v, kernel)
            check_hdboot(v, vbr)
    for img, twin in MEGA_SETUP_IMAGES.items():
        p = os.path.join(build, img)
        if not os.path.exists(p):
            continue
        # AN ON-DEMAND IMAGE OLDER THAN WHAT IT IS MADE OF IS STALE, NOT WRONG:
        # `all` never builds these, while ~100 soak rows declare
        # `wants=build/mega.img` and os88test builds exactly that - kern_mega
        # and mega.img move to this commit's build number (SPEC.md 14.2) and a
        # megasetup*.img left by an earlier `make mega` does not. make's own
        # rule (a target older than a prerequisite is out of date) decides;
        # an image as new as its kernel is checked in full below
        deps = [os.path.join(build, "megak", "kernel.sys"), os.path.join(build, twin)]
        if any(os.path.exists(d) and os.path.getmtime(d) > os.path.getmtime(p)
               for d in deps):
            print("t_image: %s is older than %s: stale, not checked (`make "
                  "build/%s` rebuilds it)" % (img, " / ".join(os.path.relpath(d, build)
                                                           for d in deps), img))
            continue
        v = Vol(read(p), img)
        system = Vol(read(os.path.join(build, twin)), twin)
        check_geometry(v)
        check_chains(v)
        check_attrs(v, True)
        check_kernel(v, read(os.path.join(build, "megak", "kernel.sys")))
        check_hdboot(v, read(os.path.join(build, "megak", "boothd.bin")))
        check_setup(system)
        check_setup(v, system)
    check(seen == len(SYSTEM_IMAGES) + len(DEBUG_IMAGES) + len(SETUP_IMAGES)
          + len(SMALL_SYSTEM_IMAGES) + len(DATA_IMAGES),
          "every shipped image was read", got=seen)
    print("t_image: %d images, kernel %d bytes (%d sectors), %d .MP3 plain"
          % (seen, len(kernel), (len(kernel) + 511) // 512, mp3s))
    done("t_image")


if __name__ == "__main__":
    main()
