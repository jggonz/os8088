"""Exercise the shipped CGA pen driver through MartyPC's optical input."""
import shutil
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import os88build
import os88marty
import os88ui
from os88fat import Fat12


def disk_with_pen(directory):
    image = directory / "pen.img"
    shutil.copyfile(os88build.at("build/os8088-360.img"), image)
    volume = Fat12(image)
    if volume.find("SYSTEM.CFG")[2] is not None:
        volume.delete("SYSTEM.CFG")
    cfg = directory / "SYSTEM.CFG"
    # Request the RAM disk (bit 2) and the pen (bit 15) on a private disk.
    cfg.write_bytes(b"O88CFG\0\0\x03\0DW\x01\x02\x04\x80\0\0")
    volume.add(cfg, "SYSTEM.CFG")
    volume.save()
    return str(image)


def exercise(ui):
    m = ui.m
    row = m.read(ui.sym("pen_row"), 16)
    assert int.from_bytes(row[2:4], "little") and row[14] == 0, row.hex()
    mouse = ui.sym("mouse_x")
    menu = ui.sym("menu_dropd")

    def pointer():
        return struct.unpack("<HHB", m.read(mouse, 5))

    def wait_pointer(x, y, down):
        ui._wait(lambda: pointer() == (x, y, down), "pen at (%d,%d,%d)" %
                 (x, y, down), 5, pointer)

    def wait_polls(what):
        tick = ui._word("ticks")
        ui._wait(lambda: ((ui._word("ticks") - tick) & 0xffff) >= 3, what, 2)

    def pen(down, **pos):
        m.cmd(cmd="lightpen", down=down, **pos)

    # A switch by itself must not pick up the attach probe's test strobe.
    before = pointer()
    pen(True)
    wait_polls("three input polls without light")
    assert pointer() == before, pointer()
    assert not before[2]
    assert ui._byte("mou_ptr") == 0, "switch alone retired the keypad"
    # Pick a representable point inside a real menu title, then drag off
    # the open menu while its tracker owns the UI task.
    title, left, right, _ = next(item for item in ui.menus() if item[0] == "File")
    x = ((left + 15) // 16) * 16
    assert x <= right, (title, left, right)
    pen(True, x=x + 7, y=5)
    wait_pointer(x, 4, 1)
    ui._wait(lambda: m.read(menu, 1)[0], "File menu opened by pen", 8)
    pen(True, x=345, y=151)
    wait_pointer(336, 150, 1)
    wait_polls("three polls while held without light")
    assert pointer() == (336, 150, 1), pointer()
    # No new optical pulse is needed for a release over a dark target.
    pen(False)
    wait_pointer(336, 150, 0)
    ui._wait(lambda: not m.read(menu, 1)[0], "drag off File dismissed it", 8)
    # Light with the switch open must not cause another click or move.
    pen(False, x=40, y=51)
    wait_polls("open-switch sample acknowledged")
    wait_pointer(336, 150, 0)
    assert ui._byte("mou_ptr") == 0, "keypad stayed disabled after release"
    ui.press("ArrowRight")
    ui._wait(lambda: pointer()[0] > 336, "keyboard pointer moved after pen-up", 5)

    # A serial mouse can still win its usual probe after the pen has lifted.
    for _ in range(50):
        if ui._byte("mou_seen"):
            break
        m.mouse(4, 0)
        os88marty.pace(m, 0.1)
    assert ui._byte("mou_seen"), "the pen retired the serial mouse probe"
    pen(True, x=511, y=181)
    wait_pointer(496, 180, 1)
    pen(False)
    wait_pointer(496, 180, 0)
    assert ui._byte("mou_ptr"), "pen-up disabled the settled mouse"

    # Restart unloads the RAM disk before the pen. Its row must be freed
    # even though the pen worker is still alive when that detach runs.
    ram_segment = ui.sym("drv_tab") + 3 * 16 + 2
    assert m.read(ram_segment, 2) != bytes(2), "RAM disk was never loaded"
    go = ui.sym("dsk_rb_go")
    m.bp_exec(go)
    m.write(ui.sym("ui_rebootq"), bytes([2]))  # UI_RBQ_NOFLUSH
    m.run()
    assert m.wait_stop(60), "restart did not reach the BIOS handoff"
    regs = m.regs()
    assert (regs["cs"] << 4) + regs["ip"] == go
    assert m.read(ram_segment, 2) == bytes(2), "RAM disk worker wait timed out"
    assert m.read(ui.sym("pen_row") + 2, 2) == bytes(2)
    assert ui._byte("drv_wcnt") == 0, "pen worker survived detach"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        image = disk_with_pen(Path(tmp))
        with os88ui.boot(image, machine="os8088_5150_cga", quick=True) as ui:
            exercise(ui)
        with os88ui.boot(image, machine="os8088_5150_herc", quick=True) as ui:
            row = ui.m.read(ui.sym("pen_row"), 16)
            assert row[2:4] == bytes(2) and row[14] == 5, row.hex()
    print("lightpen: CGA menu drag, dark release, keypad and serial input, "
          "driver cleanup and Hercules refusal passed")


if __name__ == "__main__":
    main()
