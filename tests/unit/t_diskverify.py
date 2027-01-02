#!/usr/bin/env python3
"""`os88disk.py --verify` over every image the default build produces.

    python3 tests/unit/t_diskverify.py

The tool has had a structural fsck since SPEC.md 18.4 and `make` runs it on
the C, Word and RunCPM disks - and on NONE of the seven the default build
ships.  That is the whole of this file: the check exists, it is good, and it
was pointed at the on-demand images and not at the ones every user boots.

It is the SECOND reader of these volumes.  `tests/unit/t_image.py` walks them
from the format with an independent implementation and checks the os8088
rules - contiguity, the BPB, SPEC.md 19.6's attributes; this one runs the
tree's own fsck, which knows things a re-implementation should not have to
(the free-count, the FAT copies agreeing).  Neither subsumes the other and
they disagree in different directions, which is the point of having two.
"""
import os
from pathlib import Path
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
from os88flush import vhd_volume                         # noqa: E402
from harness import check, done                           # noqa: E402
from t_image import SETUP_IMAGES, MEGA_SETUP_IMAGES, PRISM_MEDIA       # noqa: E402
from t_livefull import Hdd                               # noqa: E402

IMAGES = ["os8088.img", "os8088-120.img", "os8088-720.img", "os8088-360.img",
          "apps.img", "apps120.img", "apps720.img", "apps360.img",
          "media360.img",
          # the category disks (SPEC.md 24.6) - three more 360KB volumes,
          # and the first shipped ones with PACKAGES AT THE ROOT, so the
          # root-directory arithmetic they exercise is arithmetic no other
          # image in this list reaches.
          "office360.img", "network360.img", "games360.img", "games2-360.img", "emu360.img",
          "util360.img",
          # ...and the 720KB geometry's second apps disk (SPEC.md 24.7)
          "more720.img",
          # ...and the 128KB machine's system disks (SPEC.md 24.5.7)
          "small360.img", "small720.img",
          # ...and WIN16's own disk in four geometries (SPEC.md 124.18.1)
          "win16.img", "win16-120.img", "win16-720.img", "win16-360.img",
          # ...and ARCADE's release floppy in four (ARCADE-SPEC 1.6)
          "arcrel.img", "arcrel120.img", "arcrel720.img", "arcrel360.img",
          # ...and Regulus Run's own disk in four (REGULUS-SPEC 10, Q70)
          "regulus.img", "regulus120.img", "regulus720.img", "regulus360.img",
          # ...and the sound debug disk in four geometries (SPEC.md 127)
          "debug-sound.img", "debug-sound-120.img", "debug-sound-720.img",
          "debug-sound-360.img",
          "debug-input.img", "debug-input-120.img", "debug-input-720.img",
          "debug-input-360.img"]
# ON-DEMAND images, verified when they have been built: PageDesk's own disks
# (`make pagedeskdisk`), the 360KB pair among them (PAGEDESK-SPEC 20.22.2.8)
OPTIONAL = [*PRISM_MEDIA.values(),
            "wiregame.img", "wiregame120.img", "wiregame720.img", "wiregame360.img", "wiregamd360.img",
            "domino.img", "domino120.img", "domino720.img", "domino360.img",
            "text.img", "text120.img", "text720.img", "text360.img",
            "zepton.img", "zepton120.img", "zepton720.img", "zepton360.img",
            "volt.img", "volt120.img", "volt720.img", "volt360.img",
            "voxelcop.img", "voxelcop120.img", "voxelcop720.img", "voxelcop360.img",
            *MEGA_SETUP_IMAGES, "pagedesk.img", "pagedesk120.img", "pagedesk720.img",
            "pagedesk360.img", "pagedesk360b.img",
            # ...and Christmas Tree Decorator's (`make xmastreedisk`)
            "xmastree.img", "xmastree120.img", "xmastree720.img", "xmastree720b.img",
            "xmastree360.img", "xmastree360b.img", "xmastree360c.img", "xmastree360d.img",
            "printwrk.img", "printwrk120.img", "printwrk720.img", "printwrk360.img",
            # ...and Floppy Flipper's four (`make flipperdisk`)
            "event360.img", "640k-360.img", "escap360.img", "flip-720.img"]


FIXED_SETUP = {"setup-usb.img": "setup.iso", "megasetup-usb.img": "megasetup.iso"}
CD_BLOCK = 2048


def check_setup_iso(path, raw):
    """The BIOS catalog and ISO directory point to the same complete image."""
    iso = path.read_bytes()
    pvd = iso[16 * CD_BLOCK:17 * CD_BLOCK]
    brvd = iso[17 * CD_BLOCK:18 * CD_BLOCK]
    if not check(len(brvd) == CD_BLOCK and pvd[:7] == b"\x01CD001\x01" and
                 brvd[:7] == b"\x00CD001\x01" and
                 brvd[7:39].rstrip(b"\0") == b"EL TORITO SPECIFICATION",
                 f"{path.name} has ISO9660 and El Torito descriptors"):
        return
    catalog_lba, = struct.unpack_from("<I", brvd, 0x47)
    offset = catalog_lba * CD_BLOCK
    catalog = iso[offset:offset + 64]
    if not check(len(catalog) == 64 and catalog[:2] == b"\x01\x00" and
                 catalog[30:32] == b"\x55\xaa" and
                 sum(struct.unpack_from("<16H", catalog)) & 0xFFFF == 0 and
                 catalog[32:34] == b"\x88\x04",
                 f"{path.name} has a valid bootable x86 hard-disk catalog entry"):
        return
    image_lba, = struct.unpack_from("<I", catalog, 40)
    data = memoryview(iso)[image_lba * CD_BLOCK: image_lba * CD_BLOCK + len(raw)]
    check(data == raw, f"{path.name} boots the matching USB image byte for byte")

    root_lba, = struct.unpack_from("<I", pvd, 158)
    size, = struct.unpack_from("<I", pvd, 166)
    directory = iso[root_lba * CD_BLOCK:root_lba * CD_BLOCK + size]
    offset = 0
    while offset < len(directory) and directory[offset] >= 34:
        entry = directory[offset:offset + directory[offset]]
        if entry[33:33 + entry[32]] == b"OS8088HD.IMG;1":
            extent, = struct.unpack_from("<I", entry, 2)
            length, = struct.unpack_from("<I", entry, 10)
            check((extent, length) == (image_lba, len(raw)),
                  f"{path.name} lists the catalog's USB image in its root")
            return
        offset += len(entry)
    check(False, f"{path.name} lists OS8088HD.IMG in its root")


def check_fixed_setup(usb, iso):
    r = subprocess.run([sys.executable, "tools/os88disk.py", "--verify-hdd", usb],
                       cwd=ROOT, capture_output=True, text=True)
    if not check(r.returncode == 0, f"{usb.name} passes hard-disk fsck",
                 got=r.stderr, want="verify-hdd OK"):
        return
    raw = usb.read_bytes()
    check(raw[446] == 0x80 and raw[450] == 0x04,
          f"{usb.name} has an active FAT16 partition")
    volume = Hdd(raw)
    files = dict(volume.walk())
    for name in ("KERNEL.SYS", "INSTALL.O88", "BOOTHD.SYS", "AUTOSTRT/OSSETUP.LNK"):
        check(name in files, f"{usb.name} carries {name}")
    check("SETUP.CAT" not in files, f"{usb.name} uses the built-in library")
    library = Hdd(usb.with_name("os8088-usb.img").read_bytes())
    expected = {path for path, _ in library.walk() if "/" in path}
    missing = sorted(expected - files.keys())
    check(not missing, f"{usb.name} includes every live library path", got=missing)
    for name in ("VBATTLE/VBATTLE.O88", "VBATTLE/VBATTLED.O88", "VBATTLE/BATTLE.VBT",
                 "VBATTLE/BATTLEV.VBT", "VBATTLE/BATTLEH.VBT", "BORATYPE/HELP.TXT",
                 "DOCS/1942/README.TXT", "MEDIA/CREDITS.TXT", "WEAVE/CATALOG.TXT"):
        check(files.get(name, 0) > 0, f"{usb.name} carries {name}")
    if usb.name == "megasetup-usb.img":
        disk = vhd_volume(usb)
        for name in ("APPS/XTMP3.O88", "WIN16/WIN16.O88", "ARCADE/ARCADE.O88"):
            variant = usb.parent / "megak" / "apps" / Path(name).name.lower()
            check(disk.read(name) == variant.read_bytes(), f"{usb.name} uses the 286+ {name}")
    if iso.exists():
        check_setup_iso(iso, raw)


def main():
    seen = 0
    for img in IMAGES + OPTIONAL:
        p = os.path.join(ROOT, "build", img)
        if img in OPTIONAL and not os.path.exists(p):
            continue
        if not check(os.path.exists(p), "%s exists" % img, "run `make` first"):
            continue
        r = subprocess.run([sys.executable, "tools/os88disk.py", "--verify", p],
                           cwd=ROOT, capture_output=True, text=True)
        check(r.returncode == 0, "%s passes the structural fsck" % img,
              "a volume os8088 is happy with and a volume that is COHERENT are "
              "two different claims (docs/FIELD-NOTES.md 4)",
              got=(r.stdout + r.stderr).strip().splitlines()[-1:] or "no output",
              want="verify OK")
        seen += 1
    for usb, iso in FIXED_SETUP.items():
        p = Path(ROOT, "build", usb)
        cd = p.with_name(iso)
        if p.exists():
            check_fixed_setup(p, cd)
        elif cd.exists():
            check(False, f"{iso} has its corresponding USB image {usb}")
    print("t_diskverify: %d floppy images" % seen)
    done("t_diskverify")


if __name__ == "__main__":
    main()
