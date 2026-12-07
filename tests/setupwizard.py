#!/usr/bin/env python3
"""The shipped real-mode setup disk installs locally with and without a NIC.

The optional Wire handoff is a local launch from the installed SYSTEM
directory. The NIC gets DHCP from SLIRP with external traffic blocked. The
catalog and its downloads have their own tests.
"""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, "tools")
import instdeep
import instwiz
import os88build
instwiz.SYM = instwiz.symmap(setup=True)   # the Setup disks' edition (117.11.6)
import os88geom
import os88lz
import os88setupcat
import os88marty
import os88ui

SETUP = Path(os88build.at("build/setup.img")).resolve()
APPS = Path(os88build.at("build/apps.img")).resolve()
P = instwiz.P
MARKER = b"Dedicated setup apps disk\r\n"
MARKER_NAME = "PAIR.TXT"
WIRE = "SYSTEM/THEWIRE.O88"
SETUP_LINK = "AUTOSTRT/OSSETUP.LNK"
DW, DA = b"DW", b"DA"
SOUND, ETHER = 1 << 0, 1 << 4
AVAILABLE_SOUND, AVAILABLE_ETHER = 1 << 0, 1 << 1
NET_NONE = instwiz.const("NET_NONE")
NET_LOOK = instwiz.const("NET_LOOK")
NETWORK = ("-netdev", "user,id=setupnet,restrict=on",
           "-device", "ne2k_isa,netdev=setupnet,iobase=0x300,irq=3")


def expect(wiz, symbol, value, what, add=0):
    wiz.until(lambda: wiz.mem(symbol, 1, add)[0] == value, what, 30)


def enter(ui, wiz, page, what, limit=60):
    ui.press("Enter", done=False)
    wiz.wait(P[page], what, limit=limit)


def cfg_choices(volume):
    cfg = volume.read("SYSTEM.CFG")
    assert cfg and cfg[:10] == b"O88CFG\0\0\x03\0", "missing generation-3 settings"
    records = {}
    offset = 10
    while offset + 2 <= len(cfg):
        if cfg[offset:offset + 2] == b"\0\0":
            assert set(records) == {DW, DA}, f"missing driver records: {records}"
            return records
        assert offset + 4 <= len(cfg), "truncated settings record header"
        key, version, length = struct.unpack_from("<2sBB", cfg, offset)
        offset += 4
        assert offset + length <= len(cfg), f"truncated settings record: {key!r}"
        if key in (DW, DA) and (version, length) == (1, 2):
            records[key], = struct.unpack_from("<H", cfg, offset)
        offset += length
    raise AssertionError("missing SYSTEM.CFG record terminator")


def on_disk(target, source, network):
    vol = instdeep.partition(target)
    for name in ("KERNEL.SYS", "BOOTHD.SYS", "INSTALL.O88", "SOUND.DRV", WIRE):
        contents = source.read(name)
        assert contents, f"shipping setup has no {name}"
        assert vol.read(name) == contents, f"{name} differs on the installed disk"
    assert source.read("SETUP.ART") and vol.read("SETUP.ART") is None, (
        "dedicated installer artwork must stay on the source")
    assert source.read(SETUP_LINK), "shipping setup has no startup link"
    assert vol.read(SETUP_LINK) is None, "setup startup link leaked to destination"
    marker = MARKER if network else None
    assert vol.read(MARKER_NAME) == marker, "apps copy did not match the selected media"
    assert vol.read("SETUP.CAT") is None, "catalog leaked to installed disk"
    for _, image, sample in LIBRARY:
        expected = instdeep.Vol(Path(os88build.at("build/" + image)).read_bytes()).read(sample)
        assert expected and vol.read(sample) == (None if network else expected), sample
    choices = cfg_choices(vol)
    mask = SOUND | ETHER
    assert choices[DW] & mask == SOUND, f"wrong startup drivers enabled: {choices}"
    assert choices[DA] & mask == (mask if network else SOUND), (
        f"wrong startup drivers answered: {choices}")
    return next(cluster for name, _, cluster, _ in vol.entries(0) if name == "SYSTEM")


LIBRARY = (("WIN16144.IMG", "win16.img", "WIN16/WIN16.O88"),
           ("ARCAD144.IMG", "arcrel.img", "ARCADE.O88"))


def expect_title(wiz, field, expected, offset=0):
    at = wiz.seg * 16 + wiz.word(field, offset)
    assert bytes(wiz.m.read(at, len(expected) + 1)) == expected + b"\0", expected


def library_choices(ui, wiz):
    raw = os88lz.cz_unwrap(instdeep.Vol(SETUP.read_bytes()).read("SETUP.CAT"))
    assert raw[:4] == b"SLC1"
    records = list(os88setupcat.RECORD.iter_unpack(raw[4:]))
    names = [record[-1].rstrip(b"\0").decode("ascii") for record in records]
    indexes = [names.index(filename) for filename, _, _ in LIBRARY]
    assert indexes == sorted(indexes)
    for index in indexes:
        while index >= wiz.byte("in_libbase") + wiz.byte("in_librows"):
            while wiz.byte("in_libfocus") < wiz.byte("in_librows"):
                ui.press("KeyN")
            base = wiz.byte("in_libbase")
            ui.press("KeyT")
            expect(wiz, "in_libbase", base + 3, "next group of disks")
        while wiz.byte("in_libfocus") < index - wiz.byte("in_libbase"):
            ui.press("KeyN")
        _, title, _, filename = records[index]
        expected = title.rstrip(b"\0") + b" (" + filename.rstrip(b"\0") + b")"
        expect_title(wiz, "in_items", expected, 2 * wiz.byte("in_libfocus"))
        ui.press("KeyT")
        expect(wiz, "in_libchecked", 1, "library disk checked", add=index)
    return indexes


def copy_library(ui, wiz, root, indexes):
    enter(ui, wiz, "P_LIBDISK", "first checked disk")
    ui.press("Enter")
    expect(wiz, "in_libfailed", 1, "wrong disk rejected")
    assert "wrong" in wiz.caption().lower(), wiz.caption()
    for i, (filename, image, _) in enumerate(LIBRARY):
        expect(wiz, "in_libcurrent", indexes[i], "requested disk in catalog order")
        expect_title(wiz, "in_head", b"Insert " + filename.encode("ascii"))
        disk = root / image
        shutil.copyfile(os88build.at("build/" + image), disk)
        # Exercise both a second drive and swapping out the Setup floppy.
        reply = ui.m.qmp(f'change floppy{1-i} "{disk}" raw')
        assert not reply.strip(), reply
        ui.press("Enter")
        assert wiz.byte("in_libcurrent") > indexes[i], wiz.caption()
    wiz.wait(P["P_DONE"], "after the last checked disk")


def select_media(ui, wiz, network):
    wiz.wait(P["P_WELCOME"], "automatically started on boot")
    expect(wiz, "in_full", 1, "fullscreen setup")
    expect(wiz, "in_net", NET_NONE, "the network to be inactive initially")
    if network:
        ui.press("KeyN")
        expect(wiz, "in_src", 2, "the Ethernet probe row to be selected")
        enter(ui, wiz, "P_WELCOME", "after starting the Ethernet probe")
        expect(wiz, "in_triednic", 1, "the Ethernet probe to be attempted")
        expect(wiz, "in_isanic", 1, "the ISA card to be detected")
        wiz.until(lambda: wiz.byte("in_net") not in (NET_NONE, NET_LOOK),
                  "the NIC's source check to finish", 90)
    expect(wiz, "in_src", 1, "the local setup disk to be selected")
    enter(ui, wiz, "P_MEDIA", "after choosing the local source")
    if not network:
        ui.press("KeyN")
        expect(wiz, "in_onlysys", 1, "setup disk only to be selected")
    enter(ui, wiz, "P_LIBRARY", "release disk checklist")
    assert wiz.byte("in_libcount") >= 2
    if network:
        left, top, _, _ = struct.unpack("<4H", wiz.mem("in_rad", 8))
        for checked in (1, 0, 1):
            wiz.click(left + 4, top + 4)
            expect(wiz, "in_libchecked", checked, "toggle first checkbox by mouse", add=1)
        indexes = [1]
    else:
        indexes = library_choices(ui, wiz)
    enter(ui, wiz, "P_DRIVE", "after selecting installation media", limit=120)
    ui.press("KeyB")
    wiz.wait(P["P_LIBRARY"], "Back to the library")
    assert all(wiz.mem("in_libchecked", 1, i) == b"\x01" for i in indexes)
    enter(ui, wiz, "P_DRIVE", "checked choices retained", limit=120)
    expect(wiz, "in_ndev", 1, "one disposable target disk")
    return indexes


def select_drivers(ui, wiz, network):
    enter(ui, wiz, "P_SLOT", "after choosing the drive")
    enter(ui, wiz, "P_MODE", "after choosing the partition")
    enter(ui, wiz, "P_DRIVERS", "after choosing how to install")
    drivers = AVAILABLE_SOUND | AVAILABLE_ETHER
    assert wiz.byte("in_drvavail") & drivers == drivers, (
        "Setup could not find the shipped Sound and ISA Ethernet drivers")
    assert bool(wiz.byte("in_drvfound") & AVAILABLE_ETHER) == network, (
        "Setup confused an available ISA driver with a detected card")
    ui.press("KeyT")
    expect(wiz, "in_drvchoice", 1, "Sound On")
    if network:
        ui.keys("KeyN", "KeyT", "KeyT")
        expect(wiz, "in_drvchoice", 2, "ISA Ethernet Off", add=1)
    enter(ui, wiz, "P_CONFIRM", "after reviewing the driver choices")
    ui.press("KeyB", done=False)
    wiz.wait(P["P_DRIVERS"], "after going back to the choices")
    assert wiz.byte("in_drvchoice") == 1, "Back discarded the Sound choice"
    if network:
        assert wiz.mem("in_drvchoice", 1, 1)[0] == 2, "Back discarded Ethernet Off"
    enter(ui, wiz, "P_CONFIRM", "after returning to review")


def run_case(root, network):
    label = "NIC and apps disk" if network else "no NIC, core plus two library disks"
    print(f"Setup Wizard: {label}", flush=True)
    target = root / "target.img"
    with target.open("wb") as f:
        f.truncate(32 * 1024 * 1024)
    apps = root / "apps.img"
    shutil.copyfile(APPS, apps)
    marker = root / MARKER_NAME
    marker.write_bytes(MARKER)
    subprocess.run(["mcopy", "-i", str(apps), str(marker), "::" + MARKER_NAME],
                   check=True)

    source_bytes = SETUP.read_bytes()
    extra = ("--mount", f"hd:0:{target}") + (NETWORK if network else ())
    boot = {"machine": "os8088_xt_vga", "extra": extra, "saver": True,
            "quick": True}
    with os88ui.boot(str(SETUP), apps=str(apps), **boot) as ui:
        w = ui.wait_window("Install os8088")
        wiz = instwiz.Wizard(ui.m, ui.mo.click, w.i, w.x, w.y)
        indexes = select_media(ui, wiz, network)
        select_drivers(ui, wiz, network)
        ui.press("Enter", done=False)
        wiz.ended("after confirming the install", limit=240)
        assert wiz.byte("in_lnext") == P["P_DONE"], wiz.caption()
        if network:
            enter(ui, wiz, "P_LIBDISK", "after the checked companion was copied")
            expect(wiz, "in_libcurrent", 1, "optional disk prompt")
            ui.press("Escape")
            wiz.wait(P["P_WIRE"], "after skipping the selected disk")
            expect(wiz, "in_libskips", 1, "one skipped disk")
        else:
            copy_library(ui, wiz, root, indexes)
        if network:
            ui.press("KeyN")
            expect(wiz, "in_wirepick", 1, "Open The Wire to be selected")
            # This fixture has one fixed disk. Setup frees its package after
            # launching The Wire, so resolve the target before taking the handoff.
            assert os88geom.drive_ordinal(ui.m, "C") is not None, "target C: is missing"
            target_drive = ord("C") - ord("A")
            ui.press("Enter", done=False)
            wire = ui.wait_window("The Wire", limit=90)
            wiz.until(lambda: "Install os8088" not in ui.titles(),
                      "Setup to close after opening The Wire", 30)
            slot = ui.m.read(ui.m.sym("wm_owner") + wire.i, 1)[0]
            wire_drive = ui.m.read(ui.m.sym("inst_fdrv") + slot, 1)[0]
            wire_folder, = struct.unpack("<H", bytes(ui.m.read(
                ui.m.sym("inst_fcwd") + 2 * slot, 2)))
            assert wire_drive == target_drive, "Wire launched off the setup disk"
        assert Path(ui.m.flush()["path"]).read_bytes() == source_bytes, (
            "installation modified the running setup disk")

    if not network:
        for _, image, _ in LIBRARY:
            assert (root / image).read_bytes() == Path(os88build.at("build/" + image)).read_bytes()
    system_folder = on_disk(target, instdeep.Vol(source_bytes), network)
    if network:
        assert wire_folder == system_folder, "Wire did not open from installed SYSTEM"
    with os88ui.boot(None, **boot) as ui:
        assert ui.m.read(ui.m.sym("dsk_bootvol"), 1)[0] >= 2, (
            "the new fixed disk did not boot")
        assert "Install os8088" not in ui.titles(), "the installed system ran Setup"
    print(f"  PASS {label}", flush=True)


def main():
    os.environ["OS88_EMU"] = "qemu"
    for network in (False, True):
        with tempfile.TemporaryDirectory(prefix="setupwizard-") as path:
            run_case(Path(path), network)


if __name__ == "__main__":
    main()
