#!/usr/bin/env python3
"""Pack the matching setup and apps floppies into one bootable FAT16 image."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from os88disk import name83
from os88httpdrv import tree_from_img
from os88lnk import make as make_link
from os88nettree import merge


def stage(tree, dest, folders, payload, folder=""):
    """Stage a tree for os88disk.py, including empty directories."""
    for name, body in tree.items():
        if name in (".", "..") or any(c in name for c in "/\\:"):
            raise ValueError(f"unsafe short name in source floppy: {name!r}")
        name83(name, set())
        path = dest / name
        if isinstance(body, dict):
            sub = f"{folder}/{name}" if folder else name
            path.mkdir()
            folders.extend(("--folder", sub))
            stage(body, path, folders, payload, sub)
        else:
            path.write_bytes(body)
            payload.append(f"{folder}:{path}" if folder else str(path))


def build(setup, apps, mbr, output):
    system = tree_from_img(setup)
    expected_link = make_link("INSTALL.O88", arg="SETUP")
    autostart = system.get("AUTOSTRT")
    if not isinstance(autostart, dict) or autostart.get("OSSETUP.LNK") != expected_link:
        raise ValueError(f"{setup}: missing the dedicated setup boot link")
    if not system.get("INSTALL.O88") or not system.get("BOOTHD.SYS"):
        raise ValueError(f"{setup}: missing INSTALL.O88 or BOOTHD.SYS")

    kernel = system.pop("KERNEL.SYS")
    software = tree_from_img(apps)
    if "KERNEL.SYS" in software:
        raise ValueError(f"{apps}: expected a companion apps disk")
    # The system copy wins duplicate paths, as in the release network tree.
    merge(system, software, "", [])
    system.pop("ASSOC.DAT", None)       # os88disk rebuilds the per-volume cache

    disk_tool = Path(__file__).with_name("os88disk.py")
    # Build beside the destination so a failed build cannot publish a partial image.
    with TemporaryDirectory(prefix="setup-disk-", dir=output.parent) as tmp:
        scratch = Path(tmp)
        files = scratch / "files"
        files.mkdir()
        folders, payload = [], []
        stage(system, files, folders, payload)
        kernel_path = scratch / "KERNEL.SYS"
        kernel_path.write_bytes(kernel)
        # The VBR is also part of the installed system payload.
        boot = files / "BOOTHD.SYS"
        image = scratch / output.name
        subprocess.run([
            sys.executable, str(disk_tool), "-o", str(image), "--hdd",
            "--mbr", str(mbr), "--boot", str(boot), "--kernel", str(kernel_path),
            "--dir-slots", "SYSTEM/APPDATA/NOTES=32", *folders, *payload,
        ], check=True)
        subprocess.run([sys.executable, str(disk_tool), "--verify-hdd", str(image)],
                       check=True)
        image.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", type=Path, required=True)
    parser.add_argument("--apps", type=Path, required=True)
    parser.add_argument("--mbr", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        build(args.setup, args.apps, args.mbr, args.output)
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"os88setupdisk: {exc}\n")


if __name__ == "__main__":
    main()
