#!/usr/bin/env python3
"""Boot combined setup media and exercise the whole-disk source guard.

Boot via SeaBIOS from a UHCI USB storage device and a read-only El Torito
CD. Both install legs write an independent disposable IDE disk and boot
the installed system.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

# instwiz and the kernel symbol reader pick the edition at import time.
MEGA = "--mega" in sys.argv
if MEGA:
    os.environ["OS88_MEGA"] = "1"
sys.path.insert(0, "tools")
import instdeep
import instwiz
import os88build
instwiz.SYM = instwiz.symmap(setup=True)   # the Setup disks' edition (117.11.6)
from os88flush import vhd_volume
import os88qemuapi
import os88ui
from setupwizard import DA, DW, P, SETUP_LINK, SOUND, cfg_choices, enter, expect

EDITION = "megasetup" if MEGA else "setup"
USB = Path(os88build.at(f"build/{EDITION}-usb.img")).resolve()
ISO = USB.with_name(f"{EDITION}.iso")
API = Path("apps/os88api.inc").read_text()
SETUP_API = Path("apps/install/drvchoice.inc").read_text()
DEVICE_SIZE = instwiz.const("HDIV_SIZE", API)
DEVICE_STATE = instwiz.const("HDIV_GEOM", API)
PROTECTED = instwiz.const("HDIV_SOURCE", SETUP_API)
SOURCE_ONLY = {SETUP_LINK, "SETUP.ART", "ASSOC.DAT"}


class MegaSetupQemu(os88qemuapi.ApiQemu):
    """Read Setup's package window through its live protected-mode selector."""

    def lin(self, seg, off=0):
        if not seg & 4:
            return super().lin(seg, off)
        table = int.from_bytes(self.read(self.sym("mega_ldtlin"), 4), "little")
        desc = self.read(table + (seg & ~7), 8)
        return int.from_bytes(desc[2:5], "little") + (desc[7] << 24) + off

    def readseg(self, seg, off, length):
        return self.read(self.lin(seg, off), length)


@contextmanager
def boot_target(target, extra=()):
    machine = "os8088_xt_vga"
    if MEGA:
        # SeaBIOS provides both USB-HDD and El Torito hard-disk emulation.
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="setup286-") as tmp:
            with MegaSetupQemu(tmp, None, None, machine, hd=target, extra=extra) as guest:
                ui = os88ui.UI(guest)
                ui.up()
                yield ui
    else:
        args = ("--mount", f"hd:0:{target}", *extra)
        with os88ui.boot(None, machine=machine, saver=True, quick=True, extra=args) as ui:
            yield ui


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def watch_install(ui, deny):
    window = ui.wait_window("Install os8088")
    wiz = instwiz.Wizard(ui.m, ui.mo.click, window.i, window.x, window.y)
    expect(wiz, "in_setup", 2, "the combined media path")
    expect(wiz, "in_full", 1, "fullscreen Setup")
    enter(ui, wiz, "P_MEDIA", "local combined source")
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
        offset = ui.m.lin(wiz.seg, instwiz.SYM["in_dev"])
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
    print(f"{EDITION}: {label}", flush=True)
    target = root / "target.img"
    with target.open("wb") as f:
        f.truncate(32 * 1024 * 1024)
    empty = digest(target)

    if cd:
        local = source
        args = ("-drive", f"file={local},format=raw,if=ide,index=2,media=cdrom,readonly=on",
                 "-boot", "d")
    else:
        local = root / source.name
        shutil.copyfile(source, local)
        args = ("-usb", "-boot", "strict=on", "-drive",
                 f"file={local},if=none,id=setupmedia,format=raw",
                 "-device", "usb-storage,drive=setupmedia,bootindex=1")
    original = digest(local)
    with boot_target(target, args) as ui:
        watch_install(ui, deny)
    assert digest(local) == original, f"{label}: source image changed"
    if deny:
        assert digest(target) == empty, "a refused install changed the target"
        print(f"  PASS {label}", flush=True)
        return

    installed = instdeep.partition(target)
    expected = instdeep.partition(USB)
    directories = {e.path for e in vhd_volume(target).walk() if e.is_dir}
    for entry in vhd_volume(USB).walk():
        if entry.is_dir:
            assert entry.path in directories, f"{label}: missing folder {entry.path}"
            continue
        if entry.path in SOURCE_ONLY:
            continue
        assert installed.read(entry.path) == expected.read(entry.path), (
            f"{label}: wrong bytes for {entry.path}")
    assert installed.read(SETUP_LINK) is None, "setup link leaked to the destination"
    assert expected.read("SETUP.ART") and installed.read("SETUP.ART") is None, (
        "dedicated installer artwork must stay on the source")
    choices = cfg_choices(installed)
    assert choices[DW] & choices[DA] & SOUND, "driver selection was not persisted"

    with boot_target(target) as ui:
        assert ui.m.read(ui.m.sym("dsk_bootvol"), 1)[0] >= 2, "the new disk did not boot"
        assert "Install os8088" not in ui.titles(), "the installed system ran Setup"
    print(f"  PASS {label}", flush=True)


def main():
    os.environ["OS88_EMU"] = "qemu"
    for source, cd, deny in ((USB, False, True), (USB, False, False),
                            (ISO, True, False)):
        with tempfile.TemporaryDirectory(prefix="setupfixed-") as path:
            run_case(Path(path), source, cd=cd, deny=deny)
    if not MEGA:
        subprocess.run([sys.executable, __file__, "--mega"], check=True)


if __name__ == "__main__":
    main()
