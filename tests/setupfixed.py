#!/usr/bin/env python3
"""Boot combined setup media and exercise the whole-disk source guard.

Boot via SeaBIOS from a UHCI USB storage device and a read-only El Torito
CD. Both install legs write an independent disposable IDE disk and boot
the installed system.
"""
import hashlib
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, "tools")
import instdeep
import instwiz
import os88build
import os88ui
from setupwizard import DA, DW, P, SETUP_LINK, SOUND, cfg_choices, enter, expect

USB = Path(os88build.at("build/setup-usb.img")).resolve()
ISO = Path(os88build.at("build/setup.iso")).resolve()
API = Path("apps/os88api.inc").read_text()
SETUP_API = Path("apps/install/drvchoice.inc").read_text()
DEVICE_SIZE = instwiz.const("HDIV_SIZE", API)
DEVICE_STATE = instwiz.const("HDIV_GEOM", API)
PROTECTED = instwiz.const("HDIV_SOURCE", SETUP_API)
COPY_FILES = ("KERNEL.SYS", "BOOTHD.SYS", "INSTALL.O88", "SOUND.DRV",
              "SYSTEM/THEWIRE.O88", "MEDIA/AFTERHRS.MP3")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def watch_install(ui, deny):
    window = ui.wait_window("Install os8088")
    wiz = instwiz.Wizard(ui.m, ui.mo.click, window.i, window.x, window.y)
    expect(wiz, "in_setup", 2, "the combined media path")
    expect(wiz, "in_full", 1, "fullscreen Setup")
    enter(ui, wiz, "P_MEDIA", "local combined source")
    enter(ui, wiz, "P_LIBRARY", "optional application disks")
    enter(ui, wiz, "P_DRIVE", "after choosing installation media", limit=120)
    expect(wiz, "in_ndev", 2, "both the source and the new disk to be seen")

    states = [wiz.mem("in_devs", DEVICE_SIZE, i * DEVICE_SIZE) for i in range(2)]
    protected = [i for i, row in enumerate(states) if row[DEVICE_STATE] == PROTECTED]
    assert len(protected) == 1, f"wrong protected drive records: {states!r}"
    assert wiz.word("in_dev") == 1 - protected[0], "Setup chose its own source disk"

    enter(ui, wiz, "P_SLOT", "independent hard disk")
    enter(ui, wiz, "P_MODE", "free partition slot")
    enter(ui, wiz, "P_DRIVERS", "after choosing how to install")
    assert wiz.byte("in_drvavail") & 1, "driver files unavailable on fixed media"
    ui.press("KeyT")
    expect(wiz, "in_drvchoice", 1, "Sound On")
    enter(ui, wiz, "P_CONFIRM", "with a separate destination selected")

    if deny:
        # Bypass the disabled radio row. HDDTOOL must also refuse even when
        # a caller supplies this device directly at confirmation.
        offset = wiz.seg * 16 + instwiz.SYM["in_dev"]
        ui.m.write(offset, struct.pack("<H", protected[0]))
    ui.press("Enter", done=False)
    wiz.ended("combined medium copy", limit=240)
    expected = P["P_STOP" if deny else "P_DONE"]
    assert wiz.byte("in_lnext") == expected, wiz.caption()
    if deny:
        assert "separate from Setup" in wiz.caption(), wiz.caption()
    enter(ui, wiz, "P_STOP" if deny else "P_DONE", "after the copy log")


def run_case(root, source, cd=False, deny=False):
    label = "CD install" if cd else "USB source refused" if deny else "USB install"
    print(f"Setup fixed media: {label}", flush=True)
    target = root / "target.img"
    with target.open("wb") as f:
        f.truncate(32 * 1024 * 1024)
    empty = digest(target)

    args = ("--mount", f"hd:0:{target}")
    if cd:
        local = source
        args += ("-drive", f"file={local},format=raw,if=ide,index=2,media=cdrom,readonly=on",
                 "-boot", "d")
    else:
        local = root / source.name
        shutil.copyfile(source, local)
        args += ("-usb", "-boot", "strict=on", "-drive",
                 f"file={local},if=none,id=setupmedia,format=raw",
                 "-device", "usb-storage,drive=setupmedia,bootindex=1")
    original = digest(local)
    boot = {"machine": "os8088_xt_vga", "saver": True, "quick": True}
    with os88ui.boot(None, extra=args, **boot) as ui:
        watch_install(ui, deny)
    assert digest(local) == original, f"{label}: source image changed"
    if deny:
        assert digest(target) == empty, "a refused install changed the target"
        print(f"  PASS {label}", flush=True)
        return

    installed = instdeep.partition(target)
    expected = instdeep.partition(USB)
    for name in COPY_FILES:
        data = expected.read(name)
        assert data and data == installed.read(name), f"{label}: wrong bytes for {name}"
    assert installed.read(SETUP_LINK) is None, "setup link leaked to the destination"
    assert expected.read("SETUP.ART") and installed.read("SETUP.ART") is None, (
        "dedicated installer artwork must stay on the source")
    choices = cfg_choices(installed)
    assert choices[DW] & choices[DA] & SOUND, "driver selection was not persisted"

    with os88ui.boot(None, extra=("--mount", f"hd:0:{target}"), **boot) as ui:
        assert ui.m.read(ui.m.sym("dsk_bootvol"), 1)[0] >= 2, "the new disk did not boot"
        assert "Install os8088" not in ui.titles(), "the installed system ran Setup"
    print(f"  PASS {label}", flush=True)


def main():
    os.environ["OS88_EMU"] = "qemu"
    for source, cd, deny in ((USB, False, True), (USB, False, False),
                            (ISO, True, False)):
        with tempfile.TemporaryDirectory(prefix="setupfixed-") as path:
            run_case(Path(path), source, cd=cd, deny=deny)


if __name__ == "__main__":
    main()
