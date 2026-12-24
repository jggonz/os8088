#!/usr/bin/env python3
"""ffdmd - the host half of Floppy Flipper's LED display (apps/flipper/ffdmd.inc;
docs/plans/completed/FLOPPY-FLIPPER-PLAN.md section 11; probe P6,
docs/reports/FLIPPER-PROBE-P6-2026-12-22.md).

    python3 tools/ffdmd.py pack OUT.BIN CLIP.json... [--codec auto|lists|raw]
                           [--max-units N] [--max-bytes N] [--max-rows N]
                           [--max-decode CLOCKS] [--budget B --game-fps G]
    python3 tools/ffdmd.py stat CLIP.json...        (the same table, no file)
    python3 tools/ffdmd.py gen DIR                  (three test clips)
    python3 tools/ffdmd.py font                     (the font as NASM, for
                                                     ffdmd.inc's fd_font)
    python3 tools/ffdmd.py font3                    (the small font, fd_font3)
    python3 tools/ffdmd.py --selfcheck

THE DISPLAY is 64 x 24 dots, 2 bits a dot (0 off, 1 dim, 2 mid, 3 bright),
held by the guest as ONE canvas of 384 bytes: 16 bytes a row, the leftmost
dot of a byte in its top two bits. One stream serves every card; the guest
expands the canvas rows a frame touched into the card's own bytes.

A CLIP COMES IN as <name>.json = {"name", "fps", "frames", "w": 64,
"h": 24, "levels": 4} beside <name>.raw = frames x 1536 bytes, a byte a dot,
0..3, row-major.

THE BLOB (one per table; it becomes a chunk of the table file, and is held
whole in RAM - nothing streams from disk). Little-endian:

    +0  'F' 'D'          magic
    +2  u8   1           version
    +3  u8   clips
    +4  u16  bytes       the whole blob
    +6  clips x 8        the directory:
          +0 u16  the clip's stream, from the blob's first byte
          +2 u16  frames
          +4 u8   frames a second
          +5 u8   id (its place in the directory; <OUT>.inc names them)
          +6 u16  the stream's bytes
    ...the streams, a clip after a clip

    a stream = a frame record a frame. Frame 0 is applied to a canvas of
    zeroes; every other to the frame before.

    frame record:
        u8 x 3   the rows it changes: bit (r & 7) of byte (r >> 3)
        u8       flags: bit 0 FDF_RAW
        a row it changes, top down:
            u8   its span: first canvas byte << 4 | last canvas byte
            RAW: the span's bytes, as they are to be
        not RAW, and a row changes:
            u16  the list map, then the lists that are there

THE LISTS ARE THE VIDEO PLAYER'S (SPEC.md 98.1.3, and 98.1.3.2.4 for the
map): P1..P6, SLICE and RUN over canvas offsets 0..383, written by
tools/os88vid.py's own to_lists() - used here as a library, unmodified.
SLICEL and RUNL (spans of 256 bytes and up) never appear: a longer change
is cut before it is listed, so the guest carries eight lists and not ten.
What is NOT the Video Player's is the record's head: a row mask and a span
a row where a .V88 record has len, y0 and y1, because here the canvas is
not the screen - the guest writes the screen from the rows and spans.

RAW is this display's own: at 384 bytes a busy frame is cheaper copied than
listed (P6's figures; the report has them), so each frame takes whichever
the cost model says is fewer clocks. `--codec lists` and `--codec raw`
force one, which is how the probe measured the two.

THE BUDGET. A frame's cost on the guest is what it WRITES: the span bytes
of the rows it changes (a canvas byte is two screen bytes a line on every
card) and the rows themselves - a row costs what 8 bytes do, on every card
(P6), so a frame is counted in UNITS: span bytes + 8 x rows. That is the
unit of ffdmd.inc's fd_write budget too. `--max-units`, `--max-bytes` and
`--max-rows` bound a frame; `--max-decode` bounds the clocks its decode is
modelled to take. A clip with a frame over any of them is REFUSED, the
frame named. `--budget B --game-fps G` derives --max-units from what the
engine gives fd_write a game frame: B x (G / the clip's fps - 1) - the "- 1"
because a game frame that decodes writes nothing. Frame 0 is not judged: it
replaces whatever was there, so the guest repaints the display whole, spread
by its own budget.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88vid as V     # noqa: E402  (to_lists: the lists' one writer)

W, H, ROWB, CANVAS = 64, 24, 16, 384
FDF_RAW = 1
MAGIC, VERSION = b"FD", 1
CUT = 248                       # a change is cut here: no SLICEL, no RUNL
ROWC = 8                        # FD_ROWC: what a row costs to write, in bytes

# What a frame costs the guest to DECODE, in 4.77 MHz clocks, for the codec
# choice: FITTED to tests/ffprobe/ffp3.py's measurement of 570 frames on
# MartyPC's 5150 (rms miss 630 clocks). A frame, its head and the walk of
# its rows; a RAW row, and a byte of it; and the lists, which cost 0.93 of
# what the Video Player's own table says (VIDEO-PLAN 2.2: its figures are
# into CGA memory, and these go to RAM).
C_EMPTY = 1155                  # a frame that changes nothing
C_RAWFIX, C_RAWROW, C_RAWBYTE = 1884, 368, 17.4
C_LFIX, C_LROW, C_LSCALE = 2305, 254, 0.93
C_LISTS = 330                   # the list map and eight gates
C_SEG, C_ABS = 215, 14          # a skip segment's set-up; an absolute entry
C_P = (50, 65, 89, 105, 126, 146)
C_SLICE, C_SLICEB = 90, 13
C_RUN, C_RUNB = 110, 7


# --------------------------------------------------------------- the font ----
# 5 x 7, ASCII 32..90: five column bytes a character, bit 0 the top row -
# the classic HD44780-style dot-matrix letterforms.
FONT_COLS = [
    0x00, 0x00, 0x00, 0x00, 0x00,  0x00, 0x00, 0x5F, 0x00, 0x00,
    0x00, 0x07, 0x00, 0x07, 0x00,  0x14, 0x7F, 0x14, 0x7F, 0x14,
    0x24, 0x2A, 0x7F, 0x2A, 0x12,  0x23, 0x13, 0x08, 0x64, 0x62,
    0x36, 0x49, 0x55, 0x22, 0x50,  0x00, 0x05, 0x03, 0x00, 0x00,
    0x00, 0x1C, 0x22, 0x41, 0x00,  0x00, 0x41, 0x22, 0x1C, 0x00,
    0x14, 0x08, 0x3E, 0x08, 0x14,  0x08, 0x08, 0x3E, 0x08, 0x08,
    0x00, 0x50, 0x30, 0x00, 0x00,  0x08, 0x08, 0x08, 0x08, 0x08,
    0x00, 0x60, 0x60, 0x00, 0x00,  0x20, 0x10, 0x08, 0x04, 0x02,
    0x3E, 0x51, 0x49, 0x45, 0x3E,  0x00, 0x42, 0x7F, 0x40, 0x00,
    0x42, 0x61, 0x51, 0x49, 0x46,  0x21, 0x41, 0x45, 0x4B, 0x31,
    0x18, 0x14, 0x12, 0x7F, 0x10,  0x27, 0x45, 0x45, 0x45, 0x39,
    0x3C, 0x4A, 0x49, 0x49, 0x30,  0x01, 0x71, 0x09, 0x05, 0x03,
    0x36, 0x49, 0x49, 0x49, 0x36,  0x06, 0x49, 0x49, 0x29, 0x1E,
    0x00, 0x36, 0x36, 0x00, 0x00,  0x00, 0x56, 0x36, 0x00, 0x00,
    0x08, 0x14, 0x22, 0x41, 0x00,  0x14, 0x14, 0x14, 0x14, 0x14,
    0x00, 0x41, 0x22, 0x14, 0x08,  0x02, 0x01, 0x51, 0x09, 0x06,
    0x32, 0x49, 0x79, 0x41, 0x3E,  0x7E, 0x11, 0x11, 0x11, 0x7E,
    0x7F, 0x49, 0x49, 0x49, 0x36,  0x3E, 0x41, 0x41, 0x41, 0x22,
    0x7F, 0x41, 0x41, 0x22, 0x1C,  0x7F, 0x49, 0x49, 0x49, 0x41,
    0x7F, 0x09, 0x09, 0x09, 0x01,  0x3E, 0x41, 0x49, 0x49, 0x7A,
    0x7F, 0x08, 0x08, 0x08, 0x7F,  0x00, 0x41, 0x7F, 0x41, 0x00,
    0x20, 0x40, 0x41, 0x3F, 0x01,  0x7F, 0x08, 0x14, 0x22, 0x41,
    0x7F, 0x40, 0x40, 0x40, 0x40,  0x7F, 0x02, 0x0C, 0x02, 0x7F,
    0x7F, 0x04, 0x08, 0x10, 0x7F,  0x3E, 0x41, 0x41, 0x41, 0x3E,
    0x7F, 0x09, 0x09, 0x09, 0x06,  0x3E, 0x41, 0x51, 0x21, 0x5E,
    0x7F, 0x09, 0x19, 0x29, 0x46,  0x46, 0x49, 0x49, 0x49, 0x31,
    0x01, 0x01, 0x7F, 0x01, 0x01,  0x3F, 0x40, 0x40, 0x40, 0x3F,
    0x1F, 0x20, 0x40, 0x20, 0x1F,  0x3F, 0x40, 0x38, 0x40, 0x3F,
    0x63, 0x14, 0x08, 0x14, 0x63,  0x07, 0x08, 0x70, 0x08, 0x07,
    0x61, 0x51, 0x49, 0x45, 0x43,
]
FONT_N = len(FONT_COLS) // 5    # 59: ' ' .. 'Z'


def glyph(ch):
    """A character's seven rows, five bits each, bit 4 the leftmost dot."""
    c = ord(ch.upper())
    c = c - 32 if 32 <= c <= 90 else 0
    cols = FONT_COLS[c * 5:c * 5 + 5]
    return [sum(((cols[x] >> y) & 1) << (4 - x) for x in range(5)) for y in range(7)]


def font_nasm():
    """fd_font as ffdmd.inc holds it: a row's five bits TWICE over (so a
    byte is the offset of its word in the widening table)."""
    out = []
    for c in range(FONT_N):
        g = glyph(chr(c + 32))
        ch = chr(c + 32)
        out.append("    db %s ; %s" % (", ".join("%2d" % (v * 2) for v in g),
                                       "space" if ch == " " else ch))
    return "\n".join(out)


# THE SMALL FONT, 3 x 5 on a pitch of 4: a character is ONE canvas byte a
# row, so a line of sixteen fills the display's 64 dots and a character is
# five bytes stored whole - no pairs, nothing read back (FLIPPER-SPEC 29).
# The letterforms are the table's (docs/plans/floppy-flipper/ehart.py F3, the
# page's font3: `ffdmd.py --selfcheck` holds this table to it); the few it
# has not got are drawn here.
FONT3 = {
    " ": "000/000/000/000/000", "!": "010/010/010/000/010", '"': "101/101/000/000/000",
    "'": "010/010/000/000/000", "(": "001/010/010/010/001", ")": "100/010/010/010/100",
    "*": "000/101/010/101/000", "+": "000/010/111/010/000", ",": "000/000/000/010/100",
    "-": "000/000/111/000/000", ".": "000/000/000/000/010", "/": "001/001/010/100/100",
    "0": "010/101/101/101/010", "1": "010/110/010/010/111", "2": "110/001/010/100/111",
    "3": "110/001/010/001/110", "4": "101/101/111/001/001", "5": "111/100/110/001/110",
    "6": "011/100/110/101/010", "7": "111/001/010/010/010", "8": "010/101/010/101/010",
    "9": "010/101/011/001/110", ":": "000/010/000/010/000", "<": "001/010/100/010/001",
    "=": "000/111/000/111/000", ">": "100/010/001/010/100", "?": "110/001/010/000/010",
    "A": "010/101/111/101/101", "B": "110/101/110/101/110", "C": "011/100/100/100/011",
    "D": "110/101/101/101/110", "E": "111/100/110/100/111", "F": "111/100/110/100/100",
    "G": "011/100/101/101/011", "H": "101/101/111/101/101", "I": "111/010/010/010/111",
    "J": "001/001/001/101/010", "K": "101/101/110/101/101", "L": "100/100/100/100/111",
    "M": "101/111/111/101/101", "N": "110/101/101/101/101", "O": "111/101/101/101/111",
    "P": "110/101/110/100/100", "Q": "010/101/101/110/011", "R": "110/101/110/101/101",
    "S": "011/100/010/001/110", "T": "111/010/010/010/010", "U": "101/101/101/101/111",
    "V": "101/101/101/101/010", "W": "101/101/111/111/101", "X": "101/101/010/101/101",
    "Y": "101/101/010/010/010", "Z": "111/001/010/100/111",
}


def glyph3(ch):
    """A character's five rows of the small font AS CANVAS BYTES: three dots
    of two bits each (both set: the shade is masked in when it is drawn) and
    a dot of space."""
    c = ch.upper()
    rows = FONT3.get(c if 32 <= ord(c) <= 90 else " ", FONT3[" "]).split("/")
    return [sum(3 << (6 - 2 * x) for x in range(3) if r[x] == "1") for r in rows]


def font3_nasm():
    """fd_font3 as ffdmd.inc holds it: five canvas bytes a character."""
    out = []
    for c in range(FONT_N):
        ch = chr(c + 32)
        out.append("    db %s ; %s" % (", ".join("0x%02X" % v for v in glyph3(ch)),
                                       "space" if ch == " " else ch))
    return "\n".join(out)


def small_onto(dots, s, row, shade=3):
    """What the guest's fd_small draws: a line of sixteen from canvas byte 0,
    a character a byte, opaque. `dots` is rows of lists."""
    for k, ch in enumerate(s[:16]):
        g = glyph3(ch)
        for y in range(5):
            for x in range(4):
                dots[row + y][k * 4 + x] = shade if (g[y] >> (6 - 2 * x)) & 3 else 0
    return dots


def text_onto(dots, s, col, row, shade=3):
    """What the guest's fd_text draws: pairs of characters, 12 dots a pair,
    from canvas byte `col` (4 dots each), opaque. `dots` is rows of lists."""
    if len(s) & 1:
        s += " "
    for i in range(0, len(s), 2):
        if col > 13:
            break
        for k, ch in enumerate(s[i:i + 2]):
            g = glyph(ch)
            for y in range(7):
                for x in range(6):
                    on = x < 5 and (g[y] >> (4 - x)) & 1
                    dots[row + y][col * 4 + k * 6 + x] = shade if on else 0
        col += 3
    return dots


# A LINE IN THE MIDDLE, AS THE OWNER WANTS IT (FLIPPER-SPEC 107), for every table: by its
# own width in dots, with the figures it has now. middle() is the rule, and the engine's
# lines, the page runner (tools/ffpages.py), the tables' own drawers and the browser page
# are held to it. The rows are the frame of a page with a score. Nothing here is read
# from the engine (apps/flipper/ffabi.inc FFW_Y*, ffdmd.inc fd_place).
Y_SCORE, Y_TOP, Y_RULE, Y_A, Y_B, Y_CLOCK = 1, 2, 9, 11, 17, 23
BANDS = {"score": (1, 8), "rule": (9, 10), "line A": (11, 16), "line B": (17, 22), "clock": (23, 24)}


def middle(n, pitch):
    """The first dot of n characters, `pitch` dots each and the last of them a gap: as many
    dots free on one side as on the other but for one, and of two such places the even one."""
    free = 64 - (pitch * n - 1)
    x = free // 2 + free // 2 % 2
    assert free < 0 or abs(x - (free - x)) <= 1, (n, pitch)
    return x


def line_onto(dots, s, row, shade=3, big=False):
    """One of the engine's lines, in the middle. The blanks round it are not its; '_' is one that is."""
    s, pitch, high = s.strip(" "), 6 if big else 4, 7 if big else 5
    assert len(s) <= (10 if big else 16), s
    x0 = 4 if big and len(s) == 10 else middle(len(s), pitch)     # (a score from 10,000,000 up: a dot and a half off)
    for k, ch in enumerate(s):
        g = glyph(ch) if big else [sum(1 << (4 - x) for x in range(3) if r >> (6 - 2 * x) & 3) for r in glyph3(ch)]
        for y in range(high):
            for x in range(pitch - 1):
                if g[y] >> (4 - x) & 1:
                    dots[row + y][x0 + pitch * k + x] = shade
    return dots


def page(big="", a="", b="", clock=0, top=None):
    """The engine's display as 24 rows of dots: the score or the letters (or `top`, small, in their
    place), the rule, two lines of words, so many dots of the mode's clock."""
    d = [[0] * 64 for _ in range(24)]
    line_onto(d, big, Y_SCORE, 3, True) if top is None else line_onto(d, top, Y_TOP)
    d[Y_RULE][2:62] = [1] * 60
    line_onto(d, a, Y_A, 3)
    line_onto(d, b, Y_B, 2)
    d[Y_CLOCK][2:2 + clock] = [3] * clock
    return d


# ------------------------------------------------------------- the canvas ----
def pack(dots):
    """1536 dots (0..3, row-major) -> the 384-byte canvas."""
    c = bytearray(CANVAS)
    for i, v in enumerate(dots):
        c[i >> 2] |= (v & 3) << (6 - 2 * (i & 3))
    return bytes(c)


def unpack(canvas):
    return [(canvas[i >> 2] >> (6 - 2 * (i & 3))) & 3 for i in range(W * H)]


def load(path):
    """A clip's json -> (meta, [canvas a frame])."""
    path = Path(path)
    meta = json.loads(path.read_text())
    if (meta.get("w"), meta.get("h"), meta.get("levels")) != (W, H, 4):
        raise SystemExit("%s: not a 64 x 24 clip of four levels" % path)
    raw = path.with_suffix(".raw").read_bytes()
    n = meta["frames"]
    if len(raw) != n * W * H:
        raise SystemExit("%s: %d bytes of dots, and %d frames want %d"
                         % (path.with_suffix(".raw"), len(raw), n, n * W * H))
    if max(raw) > 3:
        raise SystemExit("%s: a dot above 3" % path.with_suffix(".raw"))
    return meta, [pack(raw[f * W * H:(f + 1) * W * H]) for f in range(n)]


# ------------------------------------------------------------ the encoder ----
def changes(prev, cur):
    """The stretches of the canvas a frame changes, as os88vid's ops. Two
    changes one unchanged byte apart are one (a P3 is cheaper than two P1s
    and no longer), and nothing is longer than CUT."""
    ops, i = [], 0
    while i < CANVAS:
        if cur[i] == prev[i]:
            i += 1
            continue
        k = i + 1
        while k < CANVAS and k - i < CUT and (
                cur[k] != prev[k] or (k + 1 < CANVAS and cur[k + 1] != prev[k + 1]
                                      and k + 1 - i < CUT)):
            k += 1
        ops.append((i, bytes(cur[i:k]), False))
        i = k
    return ops


def spans(prev, cur):
    """{row: (first, last) canvas byte it changes}."""
    out = {}
    for r in range(H):
        x = [b for b in range(ROWB) if cur[r * ROWB + b] != prev[r * ROWB + b]]
        if x:
            out[r] = (x[0], x[-1])
    return out


def lists_cost(ops):
    """The cost model's clocks for a frame's lists (no head, no rows)."""
    c = C_LISTS
    kinds = {}
    for a, bs, run in V.hidden_runs(ops):
        k = V.classify(a, bs, run)
        kinds.setdefault(k, []).append((a, len(bs)))
    for k, ents in kinds.items():
        ents.sort()
        clusters, cur, end = [], 0, None
        for a, n in ents:
            if cur and a - end > 255:
                clusters.append(cur)
                cur = 0
            cur += 1
            end = a + n
            c += (C_P[k] if k <= V.L_P6 else
                  C_SLICE + C_SLICEB * n if k == V.L_SLICE else C_RUN + C_RUNB * n)
        clusters.append(cur)
        for n in clusters:
            c += n * C_ABS if (k <= V.L_P6 and n < V.ABS_BELOW) else C_SEG
    return c


def encode_frame(prev, cur, codec="auto"):
    """-> (record bytes, stats). Lossless: every changed byte."""
    sp = spans(prev, cur)
    mask = 0
    for r in sp:
        mask |= 1 << r
    head = struct.pack("<I", mask)[:3]
    nspan = sum(b - a + 1 for a, b in sp.values())
    st = dict(rows=len(sp), span=nspan, units=nspan + ROWC * len(sp),
              changed=sum(1 for i in range(CANVAS) if cur[i] != prev[i]))
    if not sp:
        st.update(codec="-", bytes=4, clk=C_EMPTY, entries=0, segments=0)
        return head + b"\0", st
    ops = changes(prev, cur)
    body, ents, segs = V.to_lists(ops, mapped=True)
    lmap = struct.unpack_from("<H", body)[0]
    assert lmap < 0x100, "a SLICEL or RUNL got through"
    lrec = head + b"\0" + bytes(a << 4 | b for a, b in (sp[r] for r in sorted(sp))) + body
    lclk = int(C_LFIX + C_LROW * len(sp) + C_LSCALE * lists_cost(ops))
    rrec = bytearray(head + bytes([FDF_RAW]))
    for r in sorted(sp):
        a, b = sp[r]
        rrec.append(a << 4 | b)
        rrec += cur[r * ROWB + a:r * ROWB + b + 1]
    rclk = int(C_RAWFIX + C_RAWROW * len(sp) + C_RAWBYTE * nspan)
    raw = codec == "raw" or (codec == "auto" and (rclk, len(rrec)) < (lclk, len(lrec)))
    st.update(codec="raw" if raw else "lists", bytes=len(rrec) if raw else len(lrec),
              clk=rclk if raw else lclk, entries=ents, segments=segs)
    return (bytes(rrec) if raw else lrec), st


def encode(frames, codec="auto"):
    """A clip's canvases -> (stream, [stats a frame])."""
    out, stats, prev = bytearray(), [], bytes(CANVAS)
    for cur in frames:
        rec, st = encode_frame(prev, cur, codec)
        out += rec
        stats.append(st)
        prev = cur
    return bytes(out), stats


# ----------------------------------------------- the reference decoder ------
def decode_frame(canvas, s, i):
    """What ffdmd.inc's fd_dframe must do to `canvas` (a bytearray) with the
    record at s[i:]. -> (the offset past it, {row: (first, last)}). Written
    apart from the encoder and from os88vid's decode_lists: a second reader."""
    mask = s[i] | s[i + 1] << 8 | s[i + 2] << 16
    flags = s[i + 3]
    i += 4
    sp = {}
    for r in range(H):
        if not mask >> r & 1:
            continue
        a, b = s[i] >> 4, s[i] & 15
        i += 1
        assert a <= b, "a span that ends before it starts"
        sp[r] = (a, b)
        if flags & FDF_RAW:
            canvas[r * ROWB + a:r * ROWB + b + 1] = s[i:i + b - a + 1]
            i += b - a + 1
    if flags & FDF_RAW or not mask:
        return i, sp
    lmap = s[i] | s[i + 1] << 8
    i += 2
    assert lmap < 0x100
    for k in range(8):
        if not lmap >> k & 1:
            continue
        while True:
            n = s[i]
            i += 1
            if n == 0:
                break
            absolute, n = n & 0x80, n & 0x7F
            if not absolute:
                di = s[i] | s[i + 1] << 8
                i += 2
            for _ in range(n):
                if absolute:
                    di = s[i] | s[i + 1] << 8
                    i += 2
                else:
                    di += s[i]
                    i += 1
                if k < 6:
                    ln, val = k + 1, None
                elif k == 6:
                    ln, val = s[i], None
                    i += 1
                else:
                    ln, val = s[i], s[i + 1]
                    i += 2
                assert di + ln <= CANVAS, "a write outside the canvas"
                if val is None:
                    canvas[di:di + ln] = s[i:i + ln]
                    i += ln
                else:
                    canvas[di:di + ln] = bytes([val]) * ln
                di += ln
    return i, sp


def decode(stream, n):
    """-> [canvas a frame], and it must end exactly at the stream's end."""
    c, i, out = bytearray(CANVAS), 0, []
    for _ in range(n):
        i, _sp = decode_frame(c, stream, i)
        out.append(bytes(c))
    assert i == len(stream), "the stream is %d bytes and its frames %d" % (len(stream), i)
    return out


# --------------------------------------------------------------- the blob ----
def blob(clips):
    """[(meta, stream)] -> the blob."""
    assert len(clips) < 256
    at = 6 + 8 * len(clips)
    head = bytearray()
    body = bytearray()
    for i, (meta, stream) in enumerate(clips):
        head += struct.pack("<HHBBH", at + len(body), meta["frames"], meta["fps"], i, len(stream))
        body += stream
    total = at + len(body)
    if total > 0xFFF0:
        raise SystemExit("the blob is %d bytes: more than a segment holds" % total)
    return MAGIC + struct.pack("<BBH", VERSION, len(clips), total) + bytes(head) + bytes(body)


def unblob(b):
    """-> [(meta, stream)] - the directory read the way the guest reads it."""
    assert b[:2] == MAGIC and b[2] == VERSION
    out = []
    for i in range(b[3]):
        at, frames, fps, cid, n = struct.unpack_from("<HHBBH", b, 6 + 8 * i)
        out.append((dict(frames=frames, fps=fps, id=cid), b[at:at + n]))
    return out


# ------------------------------------- what each card shows for a canvas ----
# The same patterns ffdmd.inc builds its tables from (fd_d_*), written out
# again here so that the probe's frame check is a second opinion.
VGA_SHADE = (80, 85, 90, 95)            # PALETTE.md: 80-95 are the display's
CGA_LINE = (((0, 0), (2, 0), (2, 2), (3, 3)),       # a dot's two pixels, by
            ((0, 0), (0, 2), (2, 2), (3, 3)))       # level, on each of its lines
HERC_A = ((0, 0, 0, 0), (0, 0, 0, 0), (0, 1, 1, 0), (1, 1, 1, 1))   # no dim
HERC_B = ((0, 0, 0, 0), (0, 1, 1, 0), (0, 1, 1, 0), (1, 1, 1, 1))   # dim too
HERC_W = ((0, 0, 0, 0), (0, 1, 0, 0), (0, 1, 1, 0), (1, 1, 1, 1))   # width only
HERC_LINES = {0: (HERC_A, HERC_B, HERC_A), 1: (HERC_B, HERC_A), 2: (HERC_W,)}
MODES = {"vga": (0, 1), "cga": (0, 1), "herc": (0, 1, 2)}
MODE_NAME = {0: "every line", 1: "every other line", 2: "one line in three"}


def render(card, canvas, mode, dark=0):
    """The display as the card shows it: rows of pixel values. VGA: 48 lines
    of 128 palette indices. CGA: 48 x 128 of 0..3. Hercules: 72 x 256 of
    0/1. A line the mode never writes is `dark` throughout."""
    d = unpack(canvas)
    out = []
    for r in range(H):
        row = d[r * W:(r + 1) * W]
        if card == "vga":
            line = [VGA_SHADE[v] for v in row for _ in (0, 1)]
            out += [line, line if mode == 0 else [dark] * 128]
        elif card == "cga":
            out.append([p for v in row for p in CGA_LINE[0][v]])
            out.append([p for v in row for p in CGA_LINE[1][v]] if mode == 0 else [dark] * 128)
        else:
            lines = HERC_LINES[mode]
            for t in lines:
                out.append([p for v in row for p in t[v]])
            out += [[dark] * 256] * (3 - len(lines))
    return out


# ------------------------------------------------------------- test clips ----
def gen(outdir):
    """Three clips in the interchange format: a wipe (whole rows change), a
    bouncing blob (a few bytes of a few rows) and a scroller (text rows)."""
    import math
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    def save(name, fps, frames):
        (outdir / (name + ".json")).write_text(json.dumps(
            dict(name=name, fps=fps, frames=len(frames), w=W, h=H, levels=4)) + "\n")
        (outdir / (name + ".raw")).write_bytes(b"".join(bytes(sum(f, [])) for f in frames))

    blank = lambda: [[0] * W for _ in range(H)]     # noqa: E731
    fr = []
    for f in range(24):                              # the wipe: a bright edge, mid behind it
        d = blank()
        x = (f + 1) * 64 // 16 if f < 16 else 64
        for r in range(H):
            for c in range(min(x, 64)):
                d[r][c] = 2 if c < x - 3 else 3
            if f >= 16:                              # ...then it empties from the top
                if r < (f - 15) * 3:
                    d[r] = [0] * W
        fr.append(d)
    save("twipe", 12, fr)
    fr = []
    for f in range(40):
        d = blank()
        bx = 6 + abs((f * 3) % 100 - 50)
        by = 3 + abs((f * 2) % 28 - 14)
        for r in range(H):
            for c in range(W):
                q = math.hypot((c - bx) / 5.0, (r - by) / 3.5)
                d[r][c] = 3 if q < 0.55 else 2 if q < 0.85 else 1 if q < 1.1 else 0
        fr.append(d)
    save("tblob", 15, fr)
    fr = []
    msg = "   FLOPPY FLIPPER  P6   "
    wide = [[0] * (len(msg) * 6) for _ in range(7)]
    for i, ch in enumerate(msg):
        g = glyph(ch)
        for y in range(7):
            for x in range(5):
                wide[y][i * 6 + x] = 3 if (g[y] >> (4 - x)) & 1 else 0
    for f in range(40):
        d = blank()
        for y in range(7):
            for c in range(W):
                d[8 + y][c] = wide[y][(c + f * 2) % len(wide[0])]
        for c in range(W):
            d[1][c] = d[22][c] = 1
        fr.append(d)
    save("tscroll", 10, fr)
    return [outdir / (n + ".json") for n in ("twipe", "tblob", "tscroll")]


# ------------------------------------------------------------------- main ----
def report(meta, stats, stream, out=sys.stdout):
    rest = stats[1:] or stats
    pc = lambda v, q: sorted(v)[min(len(v) - 1, int(len(v) * q))]     # noqa: E731
    col = lambda k: [s[k] for s in rest]                              # noqa: E731
    m3 = lambda k: "%.0f / %d / %d" % (sum(col(k)) / float(len(rest)), pc(col(k), .95), max(col(k)))  # noqa: E731
    secs = meta["frames"] / float(meta["fps"])
    out.write("%-9s %3d frames at %2d a second: %5d bytes, %4.0f a second, %5.1f a frame; "
              "%d frames raw, %d listed\n" % (meta["name"], meta["frames"], meta["fps"],
                                              len(stream), len(stream) / secs,
                                              len(stream) / float(meta["frames"]),
                                              sum(1 for s in stats if s["codec"] == "raw"),
                                              sum(1 for s in stats if s["codec"] == "lists")))
    out.write("          frame 0: %d rows, %d span bytes. After it, mean / 95th / worst: rows %s, "
              "span bytes %s, units %s, changed bytes %s, decode clocks (model) %s\n"
              % (stats[0]["rows"], stats[0]["span"], m3("rows"), m3("span"), m3("units"),
                 m3("changed"), m3("clk")))


def build(paths, codec="auto", max_bytes=None, max_rows=None, budget=None, game_fps=None,
          quiet=False, max_units=None, max_decode=None):
    """-> (the blob, [(meta, stream, stats)]). Raises SystemExit on a clip
    over a limit, naming its first frame over and how many are."""
    clips = []
    for p in paths:
        meta, frames = load(p)
        stream, stats = encode(frames, codec)
        assert decode(stream, len(frames)) == frames, "%s does not decode to itself" % p
        if not quiet:
            report(meta, stats, stream)
        mu = max_units
        if budget and game_fps:
            mu = min(mu if mu is not None else 1 << 30,
                     int(budget * (game_fps / float(meta["fps"]) - 1)))
        lim = (("units", mu), ("span", max_bytes), ("rows", max_rows), ("clk", max_decode))
        over = [(f, s) for f, s in enumerate(stats)
                if f and any(v is not None and s[k] > v for k, v in lim)]
        if over:
            f, s = over[0]
            raise SystemExit(
                "%s is OVER THE BUDGET: frame %d changes %d rows and %d span bytes (%d units; its "
                "decode about %d clocks), and the limits are %s (%d of its %d frames are over)"
                % (meta["name"], f, s["rows"], s["span"], s["units"], s["clk"],
                   ", ".join("%s %s" % (n, v) for n, v in zip(
                       ("units", "span bytes", "rows", "decode clocks"), (v for _, v in lim))
                       if v is not None),
                   len(over), meta["frames"]))
        clips.append((meta, stream, stats))
    return blob([(m, s) for m, s, _ in clips]), clips


def selfcheck():
    import random
    rnd = random.Random(6)
    for trial in range(60):
        frames, cur = [], bytearray(CANVAS)
        for f in range(12):
            for _ in range(rnd.choice((0, 1, 3, 20, 200))):
                a = rnd.randrange(CANVAS)
                n = rnd.choice((1, 1, 2, 5, 9, 40, 300))
                v = rnd.randrange(256)
                for i in range(a, min(CANVAS, a + n)):
                    cur[i] = v if rnd.random() < 0.7 else rnd.randrange(256)
            frames.append(bytes(cur))
        for codec in ("auto", "lists", "raw"):
            stream, stats = encode(frames, codec)
            assert decode(stream, len(frames)) == frames, (trial, codec)
    assert unpack(pack([i % 4 for i in range(W * H)])) == [i % 4 for i in range(W * H)]
    b = blob([(dict(frames=1, fps=12), b"\0\0\0\0"), (dict(frames=2, fps=10), b"\0" * 8)])
    u = unblob(b)
    assert [m["frames"] for m, _ in u] == [1, 2] and u[1][1] == b"\0" * 8
    assert len(render("herc", bytes(CANVAS), 0)) == 72 and len(render("vga", bytes(CANVAS), 1)) == 48
    # the small font is the table's where the table has the character, and
    # ffdmd.inc's fd_font3 is this file's
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/plans/floppy-flipper"))
    import ehart
    for ch, rows in ehart.F3.items():
        assert FONT3[ch] == rows, "the small font's %r is not the table's" % ch
    inc = (Path(__file__).resolve().parents[1] / "apps/flipper/ffdmd.inc").read_text()
    body = inc[inc.index("fd_font3:"):]
    have = [ln.split(";")[0].strip() for ln in body.splitlines()[1:FONT_N + 1]]
    want = [ln.split(";")[0].strip() for ln in font3_nasm().splitlines()]
    assert have == want, "apps/flipper/ffdmd.inc's fd_font3 is not `ffdmd.py font3`"
    print("ffdmd: selfcheck passed (180 random clips through three codecs, the blob, the font's %d glyphs)"
          % FONT_N)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--selfcheck", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("pack", "stat"):
        p = sub.add_parser(name)
        if name == "pack":
            p.add_argument("out")
        p.add_argument("clips", nargs="+")
        p.add_argument("--codec", choices=("auto", "lists", "raw"), default="auto")
        p.add_argument("--max-units", type=int, help="most units a frame may cost: span bytes + 8 a row")
        p.add_argument("--max-bytes", type=int, help="most span bytes a frame may change")
        p.add_argument("--max-rows", type=int, help="most rows a frame may change")
        p.add_argument("--max-decode", type=int, help="most clocks a frame's decode may be modelled at")
        p.add_argument("--budget", type=int, help="units the engine gives fd_write a GAME frame")
        p.add_argument("--game-fps", type=int, default=25, help="with --budget (25: the Hercules)")
    p = sub.add_parser("gen")
    p.add_argument("dir")
    sub.add_parser("font")
    sub.add_parser("font3")
    a = ap.parse_args()
    if a.selfcheck:
        return selfcheck()
    if a.cmd == "gen":
        for p in gen(a.dir):
            print(p)
    elif a.cmd == "font":
        print(font_nasm())
    elif a.cmd == "font3":
        print(font3_nasm())
    elif a.cmd in ("pack", "stat"):
        b, clips = build(a.clips, a.codec, a.max_bytes, a.max_rows, a.budget, a.game_fps,
                         max_units=a.max_units, max_decode=a.max_decode)
        print("the blob: %d bytes, %d clips" % (len(b), len(clips)))
        if a.cmd == "pack":
            out = Path(a.out)
            out.write_bytes(b)
            inc = ["; %s - clip ids, written by tools/ffdmd.py" % out.name]
            inc += ["FDC_%-10s equ %d" % (m["name"].upper(), i) for i, (m, _, _) in enumerate(clips)]
            out.with_suffix(".inc").write_text("\n".join(inc) + "\n")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
