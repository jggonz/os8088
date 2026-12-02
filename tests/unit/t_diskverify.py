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
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from harness import check, done                           # noqa: E402
from t_image import SETUP_IMAGES, MEGA_SETUP_IMAGES       # noqa: E402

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
          # ...and the sound debug disk in four geometries (SPEC.md 127)
          "debug-sound.img", "debug-sound-120.img", "debug-sound-720.img",
          "debug-sound-360.img",
          "debug-input.img", "debug-input-120.img", "debug-input-720.img",
          "debug-input-360.img"]
# ON-DEMAND images, verified when they have been built: PageDesk's own disks
# (`make pagedeskdisk`), the 360KB pair among them (PAGEDESK-SPEC 20.22.2.8)
OPTIONAL = [*MEGA_SETUP_IMAGES, "pagedesk.img", "pagedesk120.img", "pagedesk720.img",
            "pagedesk360.img", "pagedesk360b.img",
            # ...and Christmas Tree Decorator's (`make xmastreedisk`)
            "xmastree.img", "xmastree120.img", "xmastree720.img", "xmastree720b.img",
            "xmastree360.img", "xmastree360b.img", "xmastree360c.img", "xmastree360d.img"]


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
    print("t_diskverify: %d images" % seen)
    done("t_diskverify")


if __name__ == "__main__":
    main()
