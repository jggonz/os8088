"""os88readme - README.TXT on a scratch copy of a system disk that lacks it.

The 360KB system disk stopped carrying README.TXT (the owner's D17, SPEC.md
136.10.3). A row whose subject is README.TXT on the SYSTEM disk asks for it
here. This module never runs `make` and builds nothing: it copies the shipped
bytes off a sibling system disk that `make` already built, which is why it is
not in os88fixture (importing that marks a row as one that builds -
tests/unit/t_registry.py's _invokes_make)."""

import os
import sys


def with_readme(image, tag="readme"):
    """`image` itself when README.TXT is at its root, otherwise a scratch copy
    of it with README.TXT added, deleted when the process exits.

        sysimg = os88fixture.with_readme(os88build.at("build/os8088-360.img"))

    The 360KB system disk stopped carrying README.TXT when the owner's D17
    (SPEC.md 136.10.3) moved it to util360.img's root, to make room for the
    wallpaper's DESKWALL.WAL and SYSTEM.CFG; the 720KB, 1.2MB and 1.44MB system
    disks still have it. A row whose subject is README.TXT on the SYSTEM disk
    (an association, a CZ container, a Note Pad scroll) asks for it here and
    still exercises the shipped disk plus that one file.

    The file is the SHIPPED one, byte for byte: os88disk.py packs it into a
    'CZ' container as it writes a disk (PKGZ, SPEC.md 20.13.5) and stamps the
    compression hint into its directory entry (cells 12, 13 and 20-21,
    SPEC.md 20.14.1), so the bytes and those hint cells are taken from
    build/os8088-720.img (any shipped system disk that has it) and written
    onto the copy with tools/os88fat.py, which moves no cluster already in
    use. Both are asserted equal to the donor's after the write. The shipped
    image is never written. The copy sits beside `image` and is named for this
    process, so two rows do not share one."""
    import atexit
    import shutil
    import tempfile
    if os.environ.get("OS88_MEGA"):     # mega.img (1.44MB) carries it, and
        return image                    # os88megabochs swaps shipped names only
    import os88fat
    v = os88fat.Fat12(image)
    if v.find("README.TXT")[2] is not None:
        return image
    here = os.path.dirname(os.path.abspath(image))
    donor = None
    for n in ("os8088-720.img", "os8088.img", "os8088-120.img"):
        d = os.path.join(here, n)
        if os.path.exists(d) and os88fat.Fat12(d).find("README.TXT")[2]:
            donor = d
            break
    if donor is None:
        raise SystemExit("os88readme: no shipped system disk beside %s "
                         "carries README.TXT to copy (make builds them)"
                         % image)
    dv = os88fat.Fat12(donor)
    body = dv.read("README.TXT")
    de = bytes(dv.img[dv.find("README.TXT")[1]:][:32])
    out = os.path.join(here, "%s-%d-%s" % (tag, os.getpid(),
                                           os.path.basename(image)))
    shutil.copyfile(image, out)
    atexit.register(lambda: os.path.exists(out) and os.remove(out))
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "README.TXT")
        with open(f, "wb") as fh:
            fh.write(body)
        w = os88fat.Fat12(out)
        w.add(f, "README.TXT")
        o = w.find("README.TXT")[1]
        for k in (12, 13, 20, 21):      # the hint cells, as the donor has them
            w.img[o + k] = de[k]
        w.save()
    chk = os88fat.Fat12(out)
    ce = bytes(chk.img[chk.find("README.TXT")[1]:][:32])
    if chk.read("README.TXT") != body or any(ce[k] != de[k]
                                             for k in (12, 13, 20, 21, 28, 29,
                                                       30, 31)):
        raise SystemExit("os88readme: README.TXT on the scratch copy is not "
                         "the shipped file")
    return out


def with_logo(image, tag="logo"):
    """with_readme's twin for MEDIA/OS8088.GIF: `image` itself when the logo
    is in its MEDIA/, otherwise a scratch copy with it there, deleted when
    the process exits.

    The 360KB system disk stopped carrying it when the owner's decision of
    2026-12-19 (SPEC.md 24.3.1.8) moved it to apps360.img's MEDIA/ and took
    the empty folder away. A row whose SCENE opens it from the system disk's
    window (deskbench: Paint through the association) asks for it here. The
    file is the shipped one, $(SYSLOGO) out of $OS88_BUILD, written with
    mtools (the folder is not the root, which tools/os88fat.py writes); the
    shipped image is never written."""
    import atexit
    import shutil
    import subprocess
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import os88build
    if os.environ.get("OS88_MEGA"):     # mega.img carries it (as README.TXT)
        return image
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    if not subprocess.run(["mdir", "-i", image, "::/MEDIA/OS8088.GIF"], env=env,
                          stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode:
        return image
    logo = os88build.at("build/OS8088.GIF")
    here = os.path.dirname(os.path.abspath(image))
    out = os.path.join(here, "%s-%d-%s" % (tag, os.getpid(),
                                           os.path.basename(image)))
    shutil.copyfile(image, out)
    atexit.register(lambda: os.path.exists(out) and os.remove(out))
    subprocess.run(["mmd", "-D", "s", "-i", out, "::/MEDIA"], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["mcopy", "-o", "-i", out, logo, "::/MEDIA/OS8088.GIF"],
                   env=env, check=True)
    return out
