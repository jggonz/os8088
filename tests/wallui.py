"""The desktop wallpaper's test harness (SPEC.md 136.11): what the rows
deskwall, wallbrowse, wallimp, wall360 and wallimpxt share.

WHY A LIBRARY. Every one of those rows has to answer the same three things
and none of them is a page's LOGIC (cpwide/dispcp/cpnames own that):

  * "is the wallpaper ON THE DESKTOP" - every ground pixel compared with the
    .WAL's own tile at its phase (136.2, 136.5: the tile is phased on the
    VIRTUAL desktop, so pixel (x, y) shows tile (x mod cw, y mod ch));
  * "what is on the flushed floppy" - DESKWALL.WAL, SYSTEM.CFG's 'WP' and the
    free clusters, read back on the HOST the way os88flush.py reads them;
  * "press the button the page draws" - the compact page's geometry is
    SPEC.md 136.8.2's and the wide page's is 136.7.2's, MIRRORED here and not
    read out of the kernel (a gate that derived its coordinates from the thing
    under test would test it against itself - tests/cpface.py's rule).

WHAT THE PICTURE MEANS HERE. VGA: `fbuf` is the card's own raster, 640x480,
one pixel a pixel, in the 16 palette RGBs of kernel/wallart/PROMPT.md. CGA and
Hercules: `vram` is the guest's 1bpp bits, exact (Hercules' RENDERED frame is
shifted (x-16, y+2) and would be an off-by-a-tile lie: docs/HERCULES-TESTING.md).

THE GROUND, honestly. A pixel is checked when it is below the menu bar, above
the dock, left of the desktop's icon column and outside every visible window's
rect (plus a 4 px margin for the frame's shadow). That leaves icons' column
unchecked: it is ~15% of the width, and `GROUND_MIN` makes a row refuse to
pass on a picture where fewer than that share of the screen was compared.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import os88drv                                              # noqa: E402
import os88geom                                             # noqa: E402
import os88marty                                            # noqa: E402
from os88geom import MBAR_H, TITLE_H                        # noqa: E402

PAL = [(0x00, 0x00, 0x00), (0x00, 0x00, 0xAA), (0x00, 0xAA, 0x00),
       (0x00, 0xAA, 0xAA), (0xAA, 0x00, 0x00), (0xAA, 0x00, 0xAA),
       (0xAA, 0x55, 0x00), (0xAA, 0xAA, 0xAA), (0x55, 0x55, 0x55),
       (0x55, 0x55, 0xFF), (0x55, 0xFF, 0x55), (0x55, 0xFF, 0xFF),
       (0xFF, 0x55, 0x55), (0xFF, 0x55, 0xFF), (0xFF, 0xFF, 0x55),
       (0xFF, 0xFF, 0xFF)]

CP_IWAL = 6                     # 136.8.1: the Wallpaper record in cp_items
ICON_COL = 110                  # the icon column's width, from the right edge
                                # (DESK_PX 102 + the label's overhang)
MARGIN = 4                      # around a window: its frame and shadow
GROUND_MIN = 0.55               # of the screen: below this a row compared
                                # too little to mean anything
WL_FMAX = 2612                  # 136.2: the active copy's fixed size (2,580 + 32: 120.25)

# 136.8.2, pane-relative (the pane is at content x CP_RX = 96)
CP_RX = 96
RADIO_X = 4 + 30                # inside row i's glyph and label
RADIO_Y0, RADIO_PITCH = 18 + 6, 16
BROWSE_X, BROWSE_Y = 138 + 38, 110 + 8      # the button's x 138..213, y 110..125


# --- the .WAL ---------------------------------------------------------------

class Wal(object):
    """One .WAL, parsed to the letter of SPEC.md 136.2."""

    def __init__(self, raw):
        raw = bytes(raw)
        if raw[:4] != b"WALP":
            raise ValueError("not a WALP file: %r" % raw[:8])
        self.cw, self.ch, self.mw, self.mh = raw[6], raw[7], raw[8], raw[9]
        self.name = raw[10:18].decode("latin-1").strip()
        o = 20
        n = self.ch * self.cw // 2
        self.colour = raw[o:o + n]
        o += n
        n = self.mh * self.mw // 8
        self.mono = raw[o:o + n]
        self.size = o + n
        if len(self.mono) != n:
            raise ValueError("%s is %d bytes, header says %d"
                             % (self.name, len(raw), o + n))
        self.raw = raw[:self.size]

    def idx(self, x, y):
        """The palette index of colour tile pixel (x mod cw, y mod ch)."""
        x %= self.cw
        y %= self.ch
        b = self.colour[y * (self.cw // 2) + x // 2]
        return b >> 4 if x % 2 == 0 else b & 15

    def lit(self, x, y):
        x %= self.mw
        y %= self.mh
        return (self.mono[y * (self.mw // 8) + x // 8] >> (7 - x % 8)) & 1

    def row_rgb(self, y, w):
        """A colour row `y` of a `w` wide desktop as rgb24 bytes."""
        out = bytearray()
        for x in range(w):
            out += bytes(PAL[self.idx(x, y)])
        return bytes(out)

    def row_bits(self, y, w):
        return bytes(self.lit(x, y) for x in range(w))


def load(path):
    """A .WAL from build/ (or anywhere), packed or not."""
    return Wal(os88drv.image_unwrap(open(path, "rb").read()))


def builtin(name):
    return load(os.path.join(HERE, "..", "build", "wall", name + ".WAL"))


# --- the picture ------------------------------------------------------------

def kind_of(ui):
    """0 VGA (planar, colour), 1 Hercules, 2 CGA: [vid_kind]."""
    return ui._byte("vid_kind")


def screen(ui):
    """(W, H, rows) of what the machine shows, `rows[y]` a bytes of W pixels
    on a 1bpp card (0/1) or of 3 W rgb bytes on VGA."""
    m = ui.m
    if kind_of(ui) == 0:
        w, h, px = m.fbuf()
        return w, h, [bytes(px[y * w * 3:(y + 1) * w * 3]) for y in range(h)]
    w, h, rows = m.vram()
    return w, h, [bytes(r) for r in rows]


def park(ui):
    """Put the pointer in the menu bar's clock, where no ground check looks."""
    w = ui._word("vid_w")
    ui.mo.to(w - 6, 4)
    os88marty.ui_done(ui.m)


def _dock_y0(ui):
    try:
        return ui._word("vid_dock_y0")
    except Exception:                                       # noqa: BLE001
        return ui._word("vid_h") - 24


def ground_check(ui, wal, label="", rects=None, skip=()):
    """Compare every ground pixel with `wal`'s tile. Returns
    (checked, bad, first_bad, share): `share` is the fraction of the screen
    compared, `first_bad` an (x, y) or None. `rects` overrides the windows
    (a list of (x, y, w, h)); `skip` adds more."""
    w, h, rows = screen(ui)
    col = kind_of(ui) == 0
    if rects is None:
        rects = [(win.x, win.y, win.w, win.h)
                 for win in ui.windows() if win.visible]
    rects = list(rects) + list(skip)
    y0, y1 = MBAR_H, _dock_y0(ui)
    x1 = w - ICON_COL
    checked = bad = 0
    first = None
    for y in range(y0, y1):
        spans = [(0, x1)]
        for (rx, ry, rw, rh) in rects:
            if ry - MARGIN <= y < ry + rh + MARGIN:
                a, b = rx - MARGIN, rx + rw + MARGIN
                nxt = []
                for (s, e) in spans:
                    if b <= s or a >= e:
                        nxt.append((s, e))
                        continue
                    if a > s:
                        nxt.append((s, a))
                    if b < e:
                        nxt.append((b, e))
                spans = nxt
        if col:
            exp = wal.row_rgb(y, w)
            for (s, e) in spans:
                got = rows[y][s * 3:e * 3]
                want = exp[s * 3:e * 3]
                checked += e - s
                if got != want:
                    for i in range(e - s):
                        if got[i * 3:i * 3 + 3] != want[i * 3:i * 3 + 3]:
                            bad += 1
                            first = first or (s + i, y)
        else:
            exp = wal.row_bits(y, w)
            for (s, e) in spans:
                got = rows[y][s:e]
                want = exp[s:e]
                checked += e - s
                if got != want:
                    for i in range(e - s):
                        if got[i] != want[i]:
                            bad += 1
                            first = first or (s + i, y)
    share = checked / float(w * h)
    return checked, bad, first, share


def ground_signature(ui, skip=()):
    """The ground's own bytes (same region as `ground_check`), for a row that
    compares two screens with each other (None came back = the first one)."""
    w, h, rows = screen(ui)
    y0, y1 = MBAR_H, _dock_y0(ui)
    x1 = w - ICON_COL
    bpp = 3 if kind_of(ui) == 0 else 1
    return b"".join(rows[y][:x1 * bpp] for y in range(y0, y1))


# --- the Control Panel --------------------------------------------------------

def open_compact(ui):
    """The compact panel on the Wallpaper page (dispcp pins the face)."""
    import dispcp
    dispcp.open_panel(ui.m, ui.mo, ui._S,
                      lambda *a, **k: os88marty.ui_done(ui.m), page=CP_IWAL)
    ui.still()


def cp_xy(ui):
    import dispcp
    w = dispcp._cp_win(ui.m, ui._S)
    if w is None:
        raise AssertionError("the Control Panel is not open")
    return w[0] + 1 + CP_RX, w[1] + TITLE_H + 1      # the pane's origin


def pick_radio(ui, row):
    """Press radio row `row` (0 None, 1.. the built-ins) of the compact page."""
    px, py = cp_xy(ui)
    ui.mo.click(px + RADIO_X, py + RADIO_Y0 + RADIO_PITCH * row, settle=0)
    os88marty.ui_done(ui.m)
    ui.still()


def press_browse_compact(ui):
    px, py = cp_xy(ui)
    ui.mo.click(px + BROWSE_X, py + BROWSE_Y, settle=0)
    return ui.chooser()


def close_panel(ui):
    import dispcp
    dispcp.close_panel(ui.m, ui.mo, ui._S,
                       lambda *a, **k: os88marty.ui_done(ui.m))
    os88marty.ui_done(ui.m)
    ui.still()


# --- the flushed floppy -------------------------------------------------------

def disk_state(ui, drive=0):
    """What the guest's disk `drive` holds: dict(free, wal (bytes or None),
    cfg (bytes or None), wp (the 'WP' value or None), vol)."""
    import os88flush
    f = os88flush.Flush(marty=ui.m)
    v = f.volume(drive)
    fat = v.fat

    def ent(n):
        o = n * 3 // 2
        x = fat[o] | fat[o + 1] << 8
        return x >> 4 if n & 1 else x & 0xFFF

    free = sum(1 for n in range(2, v.clusters + 2) if ent(n) == 0)
    names = [e.name.upper() for e in v.listdir("SYSTEM/APPDATA")]
    wal = v.read("SYSTEM/APPDATA/DESKWALL.WAL") if "DESKWALL.WAL" in names \
        else None
    cfg = v.read("SYSTEM.CFG") if "SYSTEM.CFG" in \
        [e.name.upper() for e in v.listdir("")] else None
    wp = None
    if cfg is not None:
        i = cfg.find(b"WP")
        if i >= 0:
            wp = cfg[i + 3]
    return dict(free=free, wal=wal, cfg=cfg, wp=wp, vol=v, flush=f)


def save_disk(ui, path, drive=0):
    """The guest's floppy written to `path` (the emulator's, so absolute)."""
    import os88flush
    os88flush.Flush(marty=ui.m).save(drive, os.path.abspath(path))
    return path


def toast_now(ui):
    t, on = ui.toast()
    return t if on else ""


# --- Browse... -----------------------------------------------------------------

def data_disk(tag, files, size=360):
    """A scratch B: holding `files` (host paths) at its root, built by
    tools/os88disk.py (deterministic) into the run's own tree."""
    import subprocess
    path = os88marty._build.at("build/wall-%s-%d.img" % (tag, os.getpid()))
    subprocess.check_call(
        [sys.executable, os.path.join(HERE, "..", "tools", "os88disk.py"),
         "-o", path, "--size", str(size)] + list(files),
        stdout=subprocess.DEVNULL)
    return path


def wal_named(src, name, out):
    """`src`'s .WAL with its display name changed to `name` (8 chars): a
    wallpaper no radio row owns, so the choice is visibly Browse's."""
    w = bytearray(Wal(open(src, "rb").read() if not isinstance(src, Wal)
                      else src.raw).raw)
    w[10:18] = name.ljust(8).encode("latin-1")
    open(out, "wb").write(bytes(w))
    return out


def to_drive_with(ui, w, name):
    """Step the chooser's drive button until `name` is listed (A: -> B:)."""
    names = []
    for _ in range(4):
        names = [r[0] for r in ui.listing(w)]
        if name in names:
            return names
        ui.chooser_button(ui.CH_DRIVE, w)
        os88marty.ui_done(ui.m)
        ui.still()
    raise AssertionError("%s is on no drive the chooser reaches: %r"
                         % (name, names))


def browse_pick(ui, name, face="compact"):
    """Browse... on the open Control Panel, then pick `name` from the drive
    that lists it."""
    w = press_browse_compact(ui) if face == "compact" \
        else press_browse_wide(ui)
    to_drive_with(ui, w, name)
    ui.chooser_open(name)
    os88marty.ui_done(ui.m)
    ui.still()


def free_bytes(img):
    """Free bytes of a FAT12 image, read by the host's own volume reader."""
    import os88flush
    v = os88flush.Volume(open(img, "rb").read(), img)
    fat = v.fat

    def ent(n):
        o = n * 3 // 2
        x = fat[o] | fat[o + 1] << 8
        return x >> 4 if n & 1 else x & 0xFFF
    return sum(1 for n in range(2, v.clusters + 2) if ent(n) == 0) * 512


# --- the wide face (136.7.2), mirrored from tests/cpwide.py's own mirror -------

CPW_LT0, CPW_HH, CPW_HG, CPW_RH, CPW_GG = 4, 13, 3, 20, 6   # cpw_lbuild's pitches
CPW_LW = 120
_LAY = [("head",), 0, 1, 9, 8, ("head",), 2, 3, 4, ("head",), 5, 6, 7]


def _wide_tops(hide):
    tops, y, first = {}, CPW_LT0, True
    for e in _LAY:
        if isinstance(e, tuple):
            if not first:
                y += CPW_GG
            first = False
            y += CPW_HH + CPW_HG
        elif e < 8 and hide & (1 << e):
            continue
        else:
            tops[e] = y
            y += CPW_RH
    return tops


def panel_win(ui):
    """The Control Panel's window record, or None."""
    for w in ui.windows():
        if w.visible and w.title.startswith("Control"):
            return w
    return None


def open_wide(ui):
    """Chip menu -> Control Panel with the face LEFT ALONE (a VGA desktop
    opens it wide, 135.2), then the Wallpaper row of the sidebar."""
    import dispcp
    from os88geom import MENU_ITEM_H
    ui.mo.menu(dispcp.SYS_X, dispcp.SYS_Y, dispcp.SYS_X,
               MBAR_H + 1 + MENU_ITEM_H + 8, settle=0)
    ui._wait(lambda: panel_win(ui) is not None, "the Control Panel to open",
             30.0)
    os88marty.ui_done(ui.m)
    ui.still()
    w = panel_win(ui)
    if w.w < 600:
        raise AssertionError("the Control Panel opened COMPACT (%d wide): "
                             "this is the wide face's row" % w.w)
    hide = ui._byte("cp_hide")
    tops = _wide_tops(hide)
    ui.mo.click(w.x + 1 + CPW_LW // 2,
                w.y + TITLE_H + 1 + tops[CP_IWAL] + CPW_RH // 2, settle=0)
    ui._wait(lambda: ui._byte("cp_sel") == CP_IWAL,
             "the Wallpaper row to be selected", 15.0)
    os88marty.ui_done(ui.m)
    ui.still()
    return w


def wide_xy(ui, dx=0, dy=0):
    """Browse...'s middle on the wide page: R - 123, BT + 9 (brw's report;
    R = content width - 9, BT = STY - 28, STY = 375 / 487, 136.7.2)."""
    w = panel_win(ui)
    cw = w.w - 2
    sty = 375 if cw < 700 else 487
    return (w.x + 1 + (cw - 9) - 123 + dx, w.y + TITLE_H + 1 + sty - 28 + 9 + dy)


def press_browse_wide(ui):
    x, y = wide_xy(ui)
    ui.mo.click(x, y, settle=0)
    return ui.chooser()


# --- the pictures the import rows feed it -------------------------------------

def _picture(w, h):
    """A deterministic test picture: gradients, a sine texture, a ring and a
    black patch - colour in every channel, an edge, a flat area."""
    import math
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h))
    for y in range(h):
        for x in range(w):
            im.putpixel((x, y), (int(255 * x / (w - 1)),
                                 int(255 * y / (h - 1)),
                                 int(128 + 127 * math.sin(x / 9.0)
                                     * math.cos(y / 7.0))))
    d = ImageDraw.Draw(im)
    d.ellipse((w // 4, h // 5, w * 3 // 4, h * 4 // 5),
              outline=(255, 255, 0), width=5)
    d.rectangle((w // 12, h // 10, w // 3, h * 3 // 10), fill=(0, 0, 0))
    return im


def make_png(path, w=128, h=96):
    _picture(w, h).save(path)
    return path


def make_jpg(path, w=128, h=96, quality=88):
    _picture(w, h).save(path, quality=quality)
    return path


def wait_toast_up(ui, says, limit=60.0):
    """Wait for a toast that is SHOWING and says `says` (a substring). The
    staged buffer is not cleared when the strip goes, so `ui.wait_toast`
    alone is satisfied by the PREVIOUS operation's text (SPEC.md 59: this is
    what `ui.toast()` documents) - an import row that waited on the buffer
    read the first picture's "Wallpaper set" as the second's and compared a
    desktop that had not changed."""
    box = {}

    def got():
        t, on = ui.toast()
        box["t"] = t
        return bool(on) and says.lower() in t.lower()
    ui._wait(got, "a toast saying %r to be SHOWN" % says, limit,
             snapshot=lambda: "toast_buf, toast_on = %r" % (ui.toast(),))
    return box["t"]


def make_photo_jpg(path, w=640, h=480, quality=93, seed=7):
    """A photograph-sized JPEG (about 100 KB): the gradient picture with
    seeded noise and soft blobs on it, so the entropy decoder has real work
    (a flat gradient packs into a few KB and times nothing)."""
    import random
    from PIL import Image, ImageFilter
    rnd = random.Random(seed)
    im = _picture(w, h)
    noise = Image.frombytes("RGB", (w, h), bytes(
        rnd.randrange(256) for _ in range(w * h * 3))).filter(
            ImageFilter.GaussianBlur(1.2))
    Image.blend(im, noise, 0.35).save(path, quality=quality)
    return path
