"""A physical circle on the CGA, across a drag, a cached chart and its BMP (§5.12.10)."""
import io
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import os88fat
import os88marty
import os88sheetfmt
import os88ui
from paintmove import pkg_syms


def glass(ui):
    ui.mo.to(5, 30)
    os88marty.ui_done(ui.m)
    width, height, rows = ui.m.vram("cga")
    return Image.frombytes("L", (width, height), b"".join(rows))


def ink_box(image, region):
    patch = image.crop(region)
    background = Image.new(patch.mode, patch.size, patch.getpixel((0, 0)))
    return ImageChops.difference(patch, background).getbbox()


def check_pie(ui, tmp):
    chart = ui.path("B:/CHART.O88")
    ui.raise_window(chart)
    ui.menu_pick("File", "Open...")
    ui.chooser_open("SLICE.SLK")
    ui.menu_pick("Gallery", "Pie", limit=120)
    os88marty.ui_done(ui.m, limit=180)
    # Exclude the legend on the right and the sidebar outside the canvas.
    x, y = chart.content[:2]
    box = ink_box(glass(ui), (x + 30, y + 8, x + 193, y + 145))
    assert box and box[2] - box[0] in range(137, 140) and box[3] - box[1] in range(57, 60), box

    ui.menu_pick("File", "Export as BMP...")
    ui.chooser_save("PIE.BMP")
    ui.wait_toast(says="Chart exported", limit=220)
    ui.m.pause()
    try:
        back = str(tmp / "saved.img")
        ui.m.flush(1, back)
        bmp = Image.open(io.BytesIO(os88fat.Fat12(back).read("PIE.BMP")))
        box = ink_box(bmp.convert("RGB"), (30, 0, 193, 160))
        assert box and box[2] - box[0] in range(137, 140) and box[3] - box[1] in range(137, 140), box
    finally:
        ui.m.run()
    ui.close(chart)


def check_tools(ui):
    paint = ui.path("B:/PAINT.O88")
    ui.raise_window(paint)
    syms = pkg_syms(str(ROOT / "apps/paint/paint.asm"))
    package = os88marty.pkg_live(ui.m, paint, ui.sym)
    px, py = (int.from_bytes(package.read(syms[k], 2), "little") for k in ("pt_cx0", "pt_cy0"))
    ox, oy = paint.content[:2]
    # A width-limited oval, a height-limited rectangle dragged up and left,
    # and a free oval. Check the whole drag area for stray ink or XOR trails.
    cases = [
        (4, "ShiftLeft", (18, 10), (89, 81), (18, 10, 90, 40)),
        (3, "ShiftRight", (175, 78), (101, 64), (140, 64, 176, 79)),
        (4, None, (190, 22), (268, 51), (190, 22, 269, 52)),
    ]
    for tool, key, (x0, y0), (x1, y1), expected in cases:
        ui.mo.click(ox + (11 if tool % 2 == 0 else 32), oy + 11 + 21 * (tool // 2))
        os88marty.ui_done(ui.m)
        if key:
            ui.m.key(key, up=False)
        ui.mo.drag(px + x0, py + y0, px + x1, py + y1)
        if key:
            ui.m.key(key, down=False)
        x, y = min(x0, x1) - 2, min(y0, y1) - 2
        box = ink_box(glass(ui), (px + x, py + y, px + max(x0, x1) + 3, py + max(y0, y1) + 3))
        actual = (box[0] + x, box[1] + y, box[2] + x, box[3] + y) if box else None
        assert actual == expected, (key, actual, expected)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="cgashapes-") as name:
        tmp = Path(name)
        data = tmp / "SLICE.SLK"
        data.write_bytes(os88sheetfmt.write_sylk({(i, 0): v for i, v in enumerate((10, 30, 60))}))
        disk = os88marty.scratch_disk(str(tmp / "apps.img"), "build/chart.o88", "build/paint.o88", str(data))
        with os88ui.boot("build/os8088-360.img", apps=disk, machine="os8088_5150_cga_gla", quick=True) as ui:
            check_pie(ui, tmp)
            check_tools(ui)
    print("cgashapes: fitted and free drags, the pie on CGA and its square-pixel export passed")
