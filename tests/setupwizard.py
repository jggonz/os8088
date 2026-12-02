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
import os88geom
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
    choices = cfg_choices(vol)
    mask = SOUND | ETHER
    assert choices[DW] & mask == SOUND, f"wrong startup drivers enabled: {choices}"
    assert choices[DA] & mask == (mask if network else SOUND), (
        f"wrong startup drivers answered: {choices}")
    return next(cluster for name, _, cluster, _ in vol.entries(0) if name == "SYSTEM")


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
    enter(ui, wiz, "P_DRIVE", "after selecting installation media", limit=120)
    expect(wiz, "in_ndev", 1, "one disposable target disk")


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
    label = "NIC and apps disk" if network else "no NIC, setup disk only"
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
        select_media(ui, wiz, network)
        select_drivers(ui, wiz, network)
        ui.press("Enter", done=False)
        wiz.ended("after confirming the install", limit=240)
        assert wiz.byte("in_lnext") == P["P_DONE"], wiz.caption()
        enter(ui, wiz, "P_WIRE" if network else "P_DONE", "after the copy log")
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
