"""Build the matching Setup checklist from the release packer's disk inventory."""
import argparse
from pathlib import Path
import runpy
import struct

from os88fat import Fat12
from os88lz import cz_wrap, cz_unwrap

PACKER = Path(__file__).resolve().parents[1] / ".claude/skills/release-os8088/mkzip.py"
RECORD = struct.Struct("<4s32s32s13s")
SIZES = {"144": "1.44MB", "120": "1.2MB", "720": "720KB", "360": "360KB"}


def catalog(build, edition, inventory):
    mega = edition.startswith("mega")
    size = SIZES[edition.removeprefix("mega")]
    rows = []
    companion = None
    for item in inventory["ITEMS"]:
        group, title, _, _, files = item
        same = [note for _, geometry, note in files if geometry == size]
        for name, geometry, note in files:
            if geometry != size:
                continue
            # Several disks of this size under one title (Floppy Flipper's, a
            # table each) are told apart by their notes, where both fit a row
            label = f"{title}: {note}" if len(same) > 1 and note else title
            if len(label) >= 32:
                label = title
            if name.startswith("@") and group == "all" and not mega:
                listing = build / name[1:]
                if listing.exists():
                    images = (line.strip() for line in listing.read_text().splitlines())
                    for i, image in enumerate(filter(None, images), 1):
                        image = Path(image).name
                        path = inventory["SETS"][listing.name] % i
                        rows.append((image, f"Everything disk {i}", path))
                continue
            path = inventory["dest_of"](item, name, size)
            if not path or not (build / name).is_file():
                continue
            if group in ("mega", "start") and path.split("/")[-1].startswith("APPS-"):
                if mega == (group == "mega"):
                    companion = (name, "Companion apps disk", path)
                continue
            if mega:
                if group != "mega" or "/PROGRAMS/" not in path:
                    continue
            elif group not in ("progs", "xt", "x720"):
                continue
            rows.append((name, label, path))
    if companion is None:
        raise ValueError(f"missing companion apps disk for {edition}")
    rows.insert(0, companion)
    if len(rows) > 48:
        raise ValueError("Setup catalog exceeds 48 disks")
    data = bytearray(b"SLC1")
    for name, title, path in rows:
        with (build / name).open("rb") as floppy:
            boot = floppy.read(512)
        if len(boot) != 512 or boot[38] != 0x29 or boot[510:] != b"\x55\xaa":
            raise ValueError(f"{name}: missing FAT volume serial")
        folder, filename = path.rsplit("/", 1)
        if len(title) >= 32 or len(folder) >= 32 or len(filename) >= 13:
            raise ValueError(f"{name}: title or release path too long for Setup")
        data.extend(RECORD.pack(boot[39:43], title.encode("ascii"),
                                folder.encode("ascii"), filename.encode("ascii")))
    return bytes(data)


def verify_setup(build, inventory):
    for item in inventory["ITEMS"]:
        if item[0] != "setup":
            continue
        for name, size, _ in item[-1]:
            if size not in inventory["SIZE_TAG"]:
                continue
            edition = ("mega" if name.startswith("mega") else "") + inventory["SIZE_TAG"][size]
            actual = cz_unwrap(Fat12(build / name).read("SETUP.CAT"))
            if actual != catalog(build, edition, inventory):
                raise ValueError(f"{name} has a stale application disk catalog")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("edition")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data, _ = cz_wrap(catalog(args.build, args.edition, runpy.run_path(str(PACKER))))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not args.output.exists() or args.output.read_bytes() != data:
        args.output.write_bytes(data)


if __name__ == "__main__":
    main()
