#!/usr/bin/env python3
"""os88xmui.py - Christmas Tree Decorator's core UI art and sound parts
(SPEC.md 140, docs/XMASTREE-SPEC.md).

THE TEXT IS THE SOURCE. The fonts are WIN16's committed font art
(apps/win16/fonts/*.txt, shared as source the way Byteopoly and Breadboard XT
use it), the sprites are apps/xmastree/art/ui/sprites.txt (one character per
EGA colour), and the music and effects are gkmus score text under
apps/xmastree/music/. The packers are tools/os88bbart.py's and
tools/os88gkmus.py's, imported as libraries (the os88bpart.py / os88btart.py
pattern), so the record formats are the band core's and the game kit's own.

    build -o XTCORE.BIN        part 0: fonts + core sprites      (make)
    build-sound -o XTSOUND.BIN part 1: song bank + effects bank  (make)
    header                     rewrite apps/xmastree/xt_art.h and xt_uitx.h from the sources
    check                      the committed headers match; every source parses

THE UI TEXT (ui lane) is apps/xmastree/art/ui/tx-*.txt, one INDEXED text
record each (SPEC.md 131.10.7): a C string is a TEXT HANDLE, 1000h + (r << 9)
+ line, resolved by the band core where it is read (bx_text, bx_twidth,
gk_*, bx_str), so not one UI string is a literal in the package's segment.
Record r is art ID BX_TXID + r, BX_TXID read from the shim: below 256 the
records are built into XTCORE.BIN, from 256 into XTSOUND.BIN at index
BX_TXID - 256 + r. A line is `NAME "text"` (a named handle), `N "text"` (a
numbered line, tx-cat.txt: line N exactly) or `"text"` (anonymous), and
`page NAME` starts a run of lines (NAME = its first line, NAME_N = its count).

XTCORE.BIN is art IDs 0..255 (bx_setup's art segment), XTSOUND.BIN is IDs
256..511 (bx_setart2, BX_ART2). Both are `magic, count, count word offsets,
records word aligned`, which is all bx_art_at reads (apps/breadxt/draw.inc).
`build` refuses when xt_art.h is stale, so the C and the part cannot drift.
Standard library only: make needs nothing but python3.
"""
import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import os88bbart as bb                      # noqa: E402  (fonts, sprites, palette)
import os88gkmus as mus                     # noqa: E402  (song and effects banks)

ROOT = os.path.dirname(HERE)
APP = os.path.join(ROOT, "apps", "xmastree")
HEADER = os.path.join(APP, "xt_art.h")
SPRITES = os.path.join(APP, "art", "ui", "sprites.txt")
MUSIC = os.path.join(APP, "music", "placeholder-music.txt")
SFX = os.path.join(APP, "music", "placeholder-sfx.txt")

# Part 0's fonts, first and in this order: the WIN16 dialog (MS Sans Serif
# bold) and System strikes Byteopoly and Breadboard XT ship.
FONTS = [("XT_F_TEXT13", "dlg13"), ("XT_F_TEXT10", "dlg10"), ("XT_F_TEXT08", "dlg08"),
         ("XT_F_BIG16", "sys16"), ("XT_F_BIG12", "sys12")]
# Part 1 (IDs 256..): record 0 the song bank, 1 the effects bank. 258..271
# are reserved to the Music lane (speaker voices, a MIDI arrangement bank).
A2_BASE = 256
A2 = [("XT_A2_MUSIC", 0), ("XT_A2_SFX", 1)]
A2_RESERVED = (258, 271)
PARTMAX = 65024                             # OP_PARTMAX, tools/os88pkg.py
SHIM = os.path.join(APP, "xmastree.asm")
UITX_H = os.path.join(APP, "xt_uitx.h")
TX_FILES = ["ui", "cat", "help"]            # record r = BX_TXID + r
TX_LIMIT = 63                               # bx_str's ring slot: 63 characters and a NUL
TX_LINES = 512                              # a handle's line field is nine bits
TX_HANDLE = 0x1000
SPRITE_MAXW = 120                           # bx_srow under BX_ART2 (os88bpart.py)


def fail(msg):
    sys.exit(f"os88xmui: {msg}")


def read_sprites(path=SPRITES):
    """`sprite XT_NAME W H` then H rows; order is preserved (it is the ID)."""
    out, lines = [], open(path).read().split("\n")
    seen, i = set(), 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"sprite (XT_S_\w+) (\d+) (\d+)", line)
        if not m:
            fail(f"{path}:{i}: expected `sprite XT_S_NAME W H`, got {line!r}")
        name, w, h = m.group(1), int(m.group(2)), int(m.group(3))
        if name in seen:
            fail(f"{path}:{i}: {name} twice")
        if not (1 <= w <= SPRITE_MAXW and 1 <= h <= 255):
            fail(f"{path}:{i}: {name} is {w}x{h}; at most {SPRITE_MAXW} wide")
        seen.add(name)
        rows = []
        for r in range(h):
            if i >= len(lines):
                fail(f"{path}: {name} ends early")
            row = lines[i].rstrip()
            i += 1
            if len(row) != w or any(c not in bb.CHARS for c in row):
                fail(f"{path}:{i}: {name} row {r} is {row!r}, want {w} of {bb.CHARS!r}")
            rows.append([bb.CHARS.index(c) for c in row])
        if all(p == bb.KEY for row in rows for p in row):
            fail(f"{path}: {name} is empty")
        out.append((name, w, h, rows))
    return out


def txid():
    """BX_TXID from the shim: the art ID of text record 0."""
    m = re.search(r"^%define BX_TXID (\d+)", open(SHIM).read(), re.M)
    if not m:
        fail(f"{os.path.relpath(SHIM, ROOT)} defines no BX_TXID")
    v = int(m.group(1))
    if not (0 < v <= 256 - len(TX_FILES) or 256 + 4 <= v <= 512 - len(TX_FILES)):
        fail(f"BX_TXID {v} leaves no room for {len(TX_FILES)} text records")
    return v


def c_unescape(s, where):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        n = s[i + 1:i + 2]
        if n in "\\\"'":
            out.append(n)
            i += 2
        else:
            fail(f"{where}: unknown escape \\{n}")
    return "".join(out)


DECO = os.path.join(APP, "art", "deco.toml")
SWATCH_LINE = 112          # xt_ui.h XU_CAT_SWATCH
NAME_LINE = 224            # xt_ui.h XU_CAT_NAME


DISKS = os.path.join(APP, "xt_disks.txt")   # the distribution lane's generated disk words


def disk_lines():
    """{catalog line: text} from apps/xmastree/xt_disks.txt (tools/os88xmdisk.py
    text writes it): the insert-disk dialog's words for each pack, lines
    208 + (pack id - 1). ONE source - tx-cat.txt must not carry them too."""
    out = {}
    if not os.path.exists(DISKS):
        return out
    for k, raw in enumerate(open(DISKS).read().split("\n"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r'(\d+) "((?:[^"\\]|\\.)*)"', line)
        if not m:
            fail(f"apps/xmastree/xt_disks.txt:{k}: expected `N \"text\"`, got {line!r}")
        out[int(m.group(1))] = c_unescape(m.group(2), f"xt_disks.txt:{k}")
    return out


def deco_lines():
    """{catalog line: text} from the art lane's deco.toml: each def's full
    name at NAME_LINE + id (the bank's name text id is the def id), and its
    swatches at SWATCH_LINE + id - one hex EGA colour per variant, so a
    palette swatch shows the colour the variant IS. Variant
    "" shows the colour the first remap changes (its second pair's source,
    else its first's); a remap "a:b c:d" shows that pair's target; "@name"
    (another drawing) shows '?' and the UI writes its number instead."""
    if not os.path.exists(DECO):
        return {}
    import tomllib
    with open(DECO, "rb") as f:
        defs = tomllib.load(f).get("def", [])
    out = {}
    for d in defs:
        out[NAME_LINE + int(d["id"])] = d["name"]
        vs = d.get("variants", [""])
        if len(vs) < 2:
            continue
        remaps = [v for v in vs if v and not v.startswith("@")]
        pick = lambda v: v.split()[1 if len(v.split()) > 1 else 0].split(":")
        s = ""
        for v in vs:
            if v.startswith("@"):
                s += "?"
            elif not v:
                s += "%X" % int(pick(remaps[0])[0]) if remaps else "?"
            else:
                s += "%X" % int(pick(v)[1])
        out[SWATCH_LINE + int(d["id"])] = s
    return out


def read_tx(r):
    """[(name or None, text)] in line order, and the page runs [(NAME, first, n)]."""
    path = os.path.join(APP, "art", "ui", f"tx-{TX_FILES[r]}.txt")
    if not os.path.exists(path):
        return [], []
    lines, numbered, pages, page = [], {}, [], None
    for k, raw in enumerate(open(path).read().split("\n"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        where = f"{os.path.relpath(path, ROOT)}:{k}"
        m = re.fullmatch(r"page (T[A-Z]_\w+)", line)
        if m:
            if page:
                pages.append((page[0], page[1], len(lines) - page[1]))
            page = (m.group(1), len(lines))
            continue
        m = re.fullmatch(r'(?:(T[A-Z]_\w+|\d+) )?"((?:[^"\\]|\\.)*)"', line)
        if not m:
            fail(f"{where}: expected `NAME \"text\"`, `N \"text\"` or `\"text\"`, got {line!r}")
        text = c_unescape(m.group(2), where)
        if len(text) > TX_LIMIT or any(not 32 <= ord(c) < 127 for c in text):
            fail(f"{where}: printable ASCII, {TX_LIMIT} characters at most: {text!r}")
        name = m.group(1)
        if name and name.isdigit():
            n = int(name)
            if n in numbered or n >= TX_LINES:
                fail(f"{where}: line {n} twice or past {TX_LINES - 1}")
            numbered[n] = text
            continue
        lines.append((name, text))
    if page:
        pages.append((page[0], page[1], len(lines) - page[1]))
    if TX_FILES[r] == "cat":
        for n, text in disk_lines().items():
            if n in numbered:
                fail(f"tx-cat.txt line {n}: the disk words come from apps/xmastree/xt_disks.txt only")
            numbered[n] = text
        for n, text in deco_lines().items():
            numbered.setdefault(n, text)
    if numbered:
        if lines:
            fail(f"tx-{TX_FILES[r]}.txt mixes numbered and named lines")
        lines = [(None, numbered.get(n, "")) for n in range(max(numbered) + 1)]
    if len(lines) > TX_LINES:
        fail(f"tx-{TX_FILES[r]}.txt: {len(lines)} lines, over {TX_LINES}")
    return lines, pages


def tx_records():
    """{r: indexed text record bytes} (bbart's pack_itext layout)."""
    out = {}
    for r in range(len(TX_FILES)):
        lines, _ = read_tx(r)
        n = len(lines)
        head = bytearray(struct.pack("<H", n))
        body = bytearray()
        for _, t in lines:
            head += struct.pack("<H", 2 + 2 * n + len(body))
            body += t.encode("ascii") + b"\0"
        out[r] = bytes(head + body)
    return out


def uitx_text():
    out = ["/* xt_uitx.h - GENERATED by `python3 tools/os88xmui.py header` from",
           " * apps/xmastree/art/ui/tx-*.txt; do not edit. A UI string is a TEXT HANDLE",
           " * (SPEC.md 131.10.7): 1000h + (record << 9) + line, record r being art ID",
           " * BX_TXID + r. bx_text, bx_twidth, gk_* and bx_str resolve it. */",
           "#ifndef XT_UITX_H", "#define XT_UITX_H",
           "#define XT_T(h) ((const char *)(h))",
           "#define XT_TXN(r, n) ((const char *)(0x1000 + ((r) << 9) + (n)))"]
    seen = set()
    for r in range(len(TX_FILES)):
        lines, pages = read_tx(r)
        out.append(f"#define XT_TX_{TX_FILES[r].upper()} {r}")
        for k, (name, text) in enumerate(lines):
            if not name:
                continue
            if name in seen:
                fail(f"text name {name} twice")
            seen.add(name)
            out.append(f"#define {name} XT_T(0x{TX_HANDLE + (r << 9) + k:04X})   /* \"{text}\" */")
        for name, first, n in pages:
            if name in seen:
                fail(f"text name {name} twice")
            seen.add(name)
            out.append(f"#define {name} 0x{TX_HANDLE + (r << 9) + first:04X}")
            out.append(f"#define {name}_N {n}")
    out += ["#endif", ""]
    return "\n".join(out)


def check_uitx():
    want = uitx_text()
    have = open(UITX_H).read() if os.path.exists(UITX_H) else ""
    if have != want:
        fail(f"{os.path.relpath(UITX_H, ROOT)} is stale: run `python3 tools/os88xmui.py header`")


def ids():
    """[(name, id)] for part 0 in record order, then part 1's."""
    core = [n for n, _ in FONTS] + [s[0] for s in read_sprites()]
    if len(core) > 256:
        fail(f"part 0 has {len(core)} records; the band core addresses 256")
    return [(n, k) for k, n in enumerate(core)], [(n, A2_BASE + k) for n, k in A2]


def header_text():
    core, a2 = ids()
    out = ["/* xt_art.h - GENERATED by `python3 tools/os88xmui.py header`; do not edit.",
           " * Art IDs of XMASTREE's eager parts (SPEC.md 140, docs/XMASTREE-SPEC.md):",
           " * 0..255 are XTCORE.BIN (fonts, then art/ui/sprites.txt in order), 256..",
           " * XTSOUND.BIN (bx_setart2). tools/os88xmui.py build refuses a stale copy. */",
           "#ifndef XT_ART_H", "#define XT_ART_H"]
    out += [f"#define {n} {k}" for n, k in core]
    out.append(f"#define XT_ART_COUNT {len(core)}")
    out += [f"#define {n} {k}" for n, k in a2]
    out.append(f"#define XT_A2_RESERVED_LO {A2_RESERVED[0]}   /* Music lane's, unused yet */")
    out.append(f"#define XT_A2_RESERVED_HI {A2_RESERVED[1]}")
    out += ["#endif", ""]
    return "\n".join(out)


def check_header():
    want = header_text()
    have = open(HEADER).read() if os.path.exists(HEADER) else ""
    if have != want:
        fail(f"{os.path.relpath(HEADER, ROOT)} is stale: run `python3 tools/os88xmui.py header`")


def art_part(magic, blobs):
    """bx_art_at's directory: magic, count, a word offset per record. `blobs`
    is a list or {id: bytes}; an ID with no record has offset 0 (absent)."""
    if isinstance(blobs, dict):
        blobs = [blobs.get(k) for k in range(max(blobs) + 1)]
    out = bytearray(magic + struct.pack("<H", len(blobs)) + bytes(2 * len(blobs)))
    for k, blob in enumerate(blobs):
        if blob is None:
            continue
        if len(out) & 1:
            out.append(0)
        if len(out) > 0xFFFF:
            fail("a record starts past a 16-bit offset")
        struct.pack_into("<H", out, 4 + 2 * k, len(out))
        out += blob
    for k, blob in enumerate(blobs):       # read the directory back
        if blob is None:
            continue
        off, = struct.unpack_from("<H", out, 4 + 2 * k)
        if bytes(out[off:off + len(blob)]) != blob:
            fail("directory validation failed")
    if len(out) > PARTMAX:
        fail(f"{len(out)} bytes; one part is at most {PARTMAX}")
    return bytes(out)


def build(path):
    check_header()
    check_uitx()
    blobs = [bb.pack_font(f) for _, f in FONTS]
    blobs += [bb.pack_sprite(w, h, rows) for _, w, h, rows in read_sprites()]
    fonts = sum(len(b) for b in blobs[:len(FONTS)])
    recs = dict(enumerate(blobs))
    text = 0
    tid = txid()
    if tid < 256:
        if tid < len(blobs):
            fail(f"BX_TXID {tid} overlaps the {len(blobs)} font and sprite records")
        for r, rec in tx_records().items():
            recs[tid + r] = rec
            text += len(rec)
    data = art_part(b"XT", recs)
    with open(path, "wb") as f:
        f.write(data)
    print(f"os88xmui: {path}: {len(data)} bytes, {len(recs)} records "
          f"({fonts} font, {text} text at ID {tid}, {len(data) - fonts - text} sprite and directory)")


def build_sound(path, music=MUSIC, sfx=SFX):
    check_header()
    try:
        records = {0: mus.compile_music(music), 1: mus.compile_sfx(sfx)}
    except mus.GkmError as e:
        fail(str(e))
    tid = txid()
    if tid >= 256:                          # the UI's text records live here
        check_uitx()
        for r, rec in tx_records().items():
            if tid - 256 + r in records:
                fail(f"BX_TXID {tid} collides with a sound record")
            records[tid - 256 + r] = rec
    data = mus.art_part(records)
    with open(path, "wb") as f:
        f.write(data)
    print(f"os88xmui: {path}: {len(data)} bytes (song bank {len(records[0])}, "
          f"effects {len(records[1])})")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["build", "build-sound", "header", "check"])
    ap.add_argument("-o", "--out")
    ap.add_argument("--music", default=MUSIC)
    ap.add_argument("--sfx", default=SFX)
    a = ap.parse_args()
    if a.cmd in ("build", "build-sound") and not a.out:
        fail(f"{a.cmd} needs -o")
    if a.cmd == "build":
        build(a.out)
    elif a.cmd == "build-sound":
        build_sound(a.out, a.music, a.sfx)
    elif a.cmd == "header":
        with open(HEADER, "w") as f:
            f.write(header_text())
        with open(UITX_H, "w") as f:
            f.write(uitx_text())
        print(f"os88xmui: wrote {os.path.relpath(HEADER, ROOT)} and {os.path.relpath(UITX_H, ROOT)}")
    else:
        check_header()
        check_uitx()
        for _, f in FONTS:
            bb.read_font(f)
        mus.compile_music(a.music)
        mus.compile_sfx(a.sfx)
        print("os88xmui: header current, fonts, sprites and scores parse")


if __name__ == "__main__":
    main()
