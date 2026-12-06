#!/usr/bin/env python3
"""os88pwart.py - PrintWorks XT asset, font, icon, and sample builder.

Pure Python stdlib for `build` and `--selfcheck` (no Pillow needed at make time).
Optional `preview DIR` uses Pillow to render visual contact sheets.

Outputs:
  build/PWCORE.BIN   - 'BA' part 0 (eager): UI fonts, 18 tool icons (col+mono),
                       9 project thumbs (col+mono), 16 border tiles (col+mono),
                       indexed UI string table (BX_TXID = 96).
  build/PWFONT.BIN   - 'PF' part 2 (lazy): 8 distinct document font families
                       (ASCII 32..126 bitmaps + advance widths, SIL OFL 1.1).
  build/PWCLIP1.BIN  - 'PC' part 3 (lazy): Clipart 0..31 (4bpp + explicit 1bpp).
  build/PWCLIP2.BIN  - 'PC' part 4 (lazy): Clipart 32..63 (4bpp + explicit 1bpp).
  build/PWTHUMB.BIN  - 'BA' part 5 (lazy): 64 thumbnails (col + mono) for
                       fast Art browser rendering via bx_setart2().
  apps/printwrk/icon.inc, assoc.inc, glyph.inc (package icon & .PWX assoc).
  apps/printwrk/pw_art_ids.h (generated dense ID header).
"""
import argparse, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import pw_clipart as pwc

WIN16_FONTS = os.path.join(ROOT, "apps", "win16", "fonts")
PD_FONTS = os.path.join(ROOT, "apps", "pagedesk", "fonts")
SYS_FACES = os.path.join(ROOT, "faces")

TOOL_ORDER = [
    "NEW", "OPEN", "SAVE", "UNDO", "CUT", "COPY", "PASTE",
    "TEXT", "ART", "BORDER", "PRINT", "SELECT", "LINE", "RECT",
    "ELLIPSE", "FILL", "ZOOM", "LOGO",
]

# 8 Document Font Families x 3 Optical Tiers (Small ~10px, Med ~16px, Large 24..34px HD)
# All sourced from committed SIL OFL 1.1 strikes in apps/pagedesk/fonts/ & faces/.
DOC_FONTS = [
    # (name, small_spec, med_spec, large_spec)
    # spec = (kind, filename, target_h_or_0_for_native)
    ("Roman",   ("pd", "serif-r-10.t88", 0), ("pd", "serif-r-16.t88", 0), ("pd", "serif-r-24.t88", 0)),
    ("Sans",    ("pd", "sans-r-10.t88",  0), ("pd", "sans-r-16.t88",  0), ("pd", "sans-r-24.t88",  0)),
    ("Courier", ("pd", "mono-r-10.t88",  0), ("pd", "mono-r-16.t88",  0), ("pd", "mono-r-24.t88",  0)),
    ("Script",  ("pd", "serif-i-14.t88", 10),("pd", "serif-i-14.t88", 0), ("pd", "serif-i-16.t88", 24)),
    ("Banner",  ("pd", "serif-b-10.t88", 0), ("pd", "serif-b-16.t88", 0), ("pd", "serif-b-24.t88", 34)),
    ("Poster",  ("pd", "sans-b-10.t88",  0), ("pd", "sans-b-16.t88",  0), ("pd", "sans-b-24.t88",  34)),
    ("Narrow",  ("face", "archivo.t88", 10), ("face", "archivo.t88",  0), ("face", "archivo.t88",  24)),
    ("Charter", ("face", "charter.t88", 10), ("face", "charter.t88",  0), ("face", "charter.t88",  24)),
]


# =============================================================================
# Packing helpers (compatible with apps/breadxt/draw.inc 'BA' format)
# =============================================================================

def pack_sprite_4bpp(canvas):
    """draw.inc sprite: db w, db h, packed 4bpp (hi nibble left), stride (w+1)//2."""
    w, h = canvas.w, canvas.h
    out = bytearray([w, h])
    for y in range(h):
        row = canvas.px[y]
        for x in range(0, w, 2):
            hi = row[x] & 0x0F
            lo = (row[x + 1] & 0x0F) if (x + 1 < w) else pwc.T
            out.append((hi << 4) | lo)
    return bytes(out)


def pack_mono_clip(canvas):
    """Explicit 1bpp clipart: db w, db h, mask rows + ink rows (MSB left)."""
    w, h = canvas.w, canvas.h
    mask, ink = canvas.to_mono_grid()
    stride = (w + 7) // 8
    out = bytearray([w, h])
    for grid in (mask, ink):
        for y in range(h):
            row = grid[y]
            for bx in range(stride):
                b = 0
                for bit in range(8):
                    x = bx * 8 + bit
                    if x < w and row[x]:
                        b |= (0x80 >> bit)
                out.append(b)
    return bytes(out)


def pack_win16_font(name):
    """Pack apps/win16/fonts/<name>.txt into draw.inc font record."""
    path = os.path.join(WIN16_FONTS, name + ".txt")
    lines = open(path).read().split("\n")
    height = ascent = 0
    glyphs = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        m = re.match(r"face (\d+) (\d+)", line)
        if m:
            height, ascent = int(m.group(1)), int(m.group(2))
            continue
        m = re.match(r"char (\d+) .* (\d+)$", line)
        if m:
            code, w = int(m.group(1)), int(m.group(2))
            rows = []
            for _ in range(height):
                row = lines[i] if i < len(lines) else ""
                i += 1
                rows.append([1 if c == "#" else 0 for c in row[:w].ljust(w, ".")])
            glyphs[code] = (w, rows)
    first, n = 32, 95
    widths = bytearray()
    gdata = bytearray()
    goffs = []
    hdr_sz = 4 + n + n * 2
    for c in range(first, first + n):
        w, rows = glyphs.get(c, (4, []))
        widths.append(min(16, w))
        nz = [r for r, bits in enumerate(rows) if any(bits)]
        if not nz:
            goffs.append(0)
            continue
        top, bot = nz[0], nz[-1]
        goffs.append(hdr_sz + len(gdata))
        gdata.append(top)
        gdata.append(bot - top + 1)
        for r in range(top, bot + 1):
            word = 0
            bits = rows[r]
            for x in range(min(16, len(bits))):
                if bits[x]:
                    word |= (0x8000 >> x)
            gdata.extend(struct.pack(">H", word))
    out = bytearray([height, ascent, first, n])
    out.extend(widths)
    for o in goffs:
        out.extend(struct.pack("<H", o))
    out.extend(gdata)
    return bytes(out)


def pack_ba_table(records, magic=b"BA"):
    """Pack list of bytes (or None) into draw.inc 'BA' offset table."""
    count = len(records)
    hdr_sz = 4 + count * 2
    body = bytearray()
    offs = []
    for rec in records:
        if rec is None:
            offs.append(0)
        else:
            off = hdr_sz + len(body)
            if off > 0xFFFF:
                sys.exit(f"os88pwart: {magic!r} part overflow ({off} > 65535)")
            offs.append(off)
            body.extend(rec)
    out = bytearray(magic)
    out.extend(struct.pack("<H", count))
    for o in offs:
        out.extend(struct.pack("<H", o))
    out.extend(body)
    return bytes(out)


def pack_tx_record(lines):
    """draw.inc BX_ART2 indexed text record: dw nlines, dw off[nlines], NUL strings."""
    n = len(lines)
    hdr_sz = 2 + n * 2
    body = bytearray()
    offs = []
    for s in lines:
        offs.append(hdr_sz + len(body))
        body.extend(s.encode("ascii", "replace")[:62])
        body.append(0)
    out = bytearray(struct.pack("<H", n))
    for o in offs:
        out.extend(struct.pack("<H", o))
    out.extend(body)
    return bytes(out)


# =============================================================================
# Document Font Bank ('PF') parser & packer (PageDesk .t88 + faces/*.t88)
# =============================================================================

def parse_pd_t88(path):
    """Parse apps/pagedesk/fonts/*.t88 -> (height, ascent, glyphs dict)."""
    lines = open(path).read().splitlines()
    size = ascent = descent = 0
    glyphs = {}
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        i += 1
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("size "):
            size = int(ln.split()[1])
        elif ln.startswith("ascent "):
            ascent = int(ln.split()[1])
        elif ln.startswith("descent "):
            descent = int(ln.split()[1])
        elif ln.startswith("glyph "):
            parts = ln.split()
            code = int(parts[1])
            w = int(parts[3])
            lb = int(parts[5])
            top_above = int(parts[7])
            rows = []
            while i < len(lines):
                s = lines[i].strip()
                if not s or not all(ch in ".#" for ch in s):
                    break
                rows.append(s)
                i += 1
            if 32 <= code <= 126:
                top_from_cell = max(0, ascent - top_above)
                adv = max(w + max(0, lb) + 1, size // 3 if code == 32 else w + 1)
                if code == 32:
                    adv = max(3, size // 3)
                glyphs[code] = (adv, w, lb, top_from_cell, rows)
    height = max(size, ascent + descent)
    return height, ascent, glyphs


def parse_face_t88(path):
    """Parse faces/*.t88 -> (height, ascent, glyphs dict)."""
    lines = open(path).read().splitlines()
    height = ascent = 0
    glyphs = {}
    i = 0
    in_reg = True
    while i < len(lines):
        ln = lines[i].strip()
        i += 1
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("rows "):
            height = int(ln.split()[1])
        elif ln.startswith("ascent "):
            ascent = int(ln.split()[1])
        elif ln.startswith("style "):
            in_reg = (ln.split()[1] == "regular")
        elif ln.startswith("char ") and in_reg:
            m = re.match(r'char (\d+) .* adv (\d+)', ln)
            if not m:
                continue
            code, adv = int(m.group(1)), int(m.group(2))
            raw = []
            for _ in range(height):
                if i < len(lines):
                    raw.append(lines[i].strip())
                    i += 1
            if 32 <= code <= 126:
                nz = [r for r, s in enumerate(raw) if "#" in s]
                if not nz:
                    glyphs[code] = (adv, 0, 0, 0, [])
                else:
                    r0, r1 = nz[0], nz[-1]
                    xs = [x for r in range(r0, r1 + 1) for x, ch in enumerate(raw[r]) if ch == "#"]
                    x0, x1 = min(xs), max(xs)
                    sub = [raw[r][x0:x1 + 1] for r in range(r0, r1 + 1)]
                    glyphs[code] = (adv, x1 - x0 + 1, x0, r0, sub)
    return height, ascent, glyphs


def _epx_scale2x(rows):
    """Pure-Python EPX / Scale2x smooth curve expansion on a 1bpp glyph bitmap."""
    h = len(rows)
    w = len(rows[0]) if h else 0
    if w == 0 or h == 0:
        return rows
    def px(x, y):
        if 0 <= x < w and 0 <= y < h:
            return rows[y][x] == "#"
        return False
    out = []
    for y in range(h):
        r0 = []
        r1 = []
        for x in range(w):
            p = px(x, y)
            a = px(x, y - 1)
            b = px(x + 1, y)
            c = px(x - 1, y)
            d = px(x, y + 1)
            e0 = c if (c == a and c != d and a != b) else p
            e1 = a if (a == b and a != c and b != d) else p
            e2 = d if (d == c and d != b and c != a) else p
            e3 = b if (b == d and b != a and d != c) else p
            r0.append("#" if e0 else ".")
            r0.append("#" if e1 else ".")
            r1.append("#" if e2 else ".")
            r1.append("#" if e3 else ".")
        out.append("".join(r0))
        out.append("".join(r1))
    return out


def _resample_glyph(rows, nw, nh, stroke_preserve=False):
    """High-quality area-resampled 1bpp glyph resize."""
    sh = len(rows)
    sw = len(rows[0]) if sh else 0
    if sw == 0 or sh == 0 or nw <= 0 or nh <= 0:
        return []
    out = []
    for dy in range(nh):
        y0 = (dy * sh) // nh
        y1 = max(y0 + 1, ((dy + 1) * sh + nh - 1) // nh)
        line = []
        for dx in range(nw):
            x0 = (dx * sw) // nw
            x1 = max(x0 + 1, ((dx + 1) * sw + nw - 1) // nw)
            hits = 0
            tot = 0
            for sy in range(y0, min(sh, y1)):
                srow = rows[sy]
                for sx in range(x0, min(sw, x1)):
                    tot += 1
                    if srow[sx] == "#":
                        hits += 1
            if stroke_preserve:
                on = (hits > 0) if tot <= 2 else (hits * 2 >= tot)
            else:
                on = (hits * 2 >= tot)
            line.append("#" if on else ".")
        out.append("".join(line))
    return out


def pack_doc_font(name, kind, filename, target_h=0):
    path = os.path.join(PD_FONTS if kind == "pd" else SYS_FACES, filename)
    if kind == "pd":
        height, ascent, glyphs = parse_pd_t88(path)
    else:
        height, ascent, glyphs = parse_face_t88(path)
    scale = 1.0
    if target_h > 0 and height > 0 and target_h != height:
        scale = target_h / float(height)
        out_h = target_h
        out_asc = max(1, int(round(ascent * scale)))
    else:
        out_h = height
        out_asc = ascent
    first, count = 32, 95
    hdr_sz = 4 + 12 + count + count * 2
    advs = bytearray()
    goffs = []
    gdata = bytearray()
    for code in range(first, first + count):
        adv, w, lb, top, rows = glyphs.get(code, (max(4, height // 3), 0, 0, 0, []))
        if scale != 1.0:
            adv = max(1, int(round(adv * scale)))
            lb = int(round(lb * scale))
            top = int(round(top * scale))
        adv = max(1, min(40, adv))
        advs.append(adv)
        if w <= 0 or not rows:
            goffs.append(0)
            continue
        assert len(rows) > 0, f"missing bitmap rows for char {code} in {filename}"
        if scale > 1.05:
            # Smooth EPX curve expansion before area resampling -> zero blocky stairs!
            hi = _epx_scale2x(rows)
            nw = max(1, min(40, int(round(w * scale))))
            nh = max(1, min(44, int(round(len(rows) * scale))))
            rows = _resample_glyph(hi, nw, nh, stroke_preserve=False)
            w = nw
        elif scale < 0.95:
            nw = max(1, min(40, int(round(w * scale))))
            nh = max(1, min(44, int(round(len(rows) * scale))))
            rows = _resample_glyph(rows, nw, nh, stroke_preserve=True)
            w = nw
        w = min(40, w)
        h = min(44, len(rows))
        goffs.append(hdr_sz + len(gdata))
        stride = (w + 7) // 8
        gdata.extend(struct.pack("<BBbb", w, h, max(-128, min(127, lb)), max(-128, min(127, top))))
        for r in range(h):
            s = rows[r]
            for bx in range(stride):
                b = 0
                for bit in range(8):
                    x = bx * 8 + bit
                    if x < len(s) and s[x] == "#":
                        b |= (0x80 >> bit)
                gdata.append(b)
    out = bytearray([min(255, out_h), min(255, out_asc), first, count])
    nb = name.encode("ascii")[:11]
    out.extend(nb + b"\x00" * (12 - len(nb)))
    out.extend(advs)
    for o in goffs:
        out.extend(struct.pack("<H", o))
    out.extend(gdata)
    return bytes(out)


def pack_font_bank_tiers(tiers):
    recs = []
    for tier in tiers:
        for fam in DOC_FONTS:
            name = fam[0]
            kind, fn, th = fam[1 + tier]
            recs.append(pack_doc_font(name, kind, fn, th))
    n = len(recs)
    hdr_sz = 4 + n * 2
    offs = []
    body = bytearray()
    for r in recs:
        off = hdr_sz + len(body)
        if off > 0xFFFF:
            sys.exit(f"os88pwart: font bank overflow ({off} > 65535)")
        offs.append(off)
        body.extend(r)
    out = bytearray(b"PF")
    out.extend(struct.pack("<H", n))
    for o in offs:
        out.extend(struct.pack("<H", o))
    out.extend(body)
    return bytes(out)


def pack_vec_bank():
    """'PV' bank: 'PV', u16 count (64), u16 off[count+1], PWV1 vector bytecode streams."""
    streams = []
    for _, _, fn in pwc.CLIPART_DEFS:
        c = fn()
        streams.append(c.to_pwv1())
    n = len(streams)
    hdr_sz = 4 + (n + 1) * 2
    offs = []
    body = bytearray()
    for st in streams:
        off = hdr_sz + len(body)
        if off > 0xFFFF:
            sys.exit(f"os88pwart: PWVEC.BIN overflow ({off} > 65535)")
        offs.append(off)
        body.extend(st)
    end_off = hdr_sz + len(body)
    if end_off > 0xFFFF:
        sys.exit(f"os88pwart: PWVEC.BIN end overflow ({end_off} > 65535)")
    offs.append(end_off)
    out = bytearray(b"PV")
    out.extend(struct.pack("<H", n))
    for o in offs:
        out.extend(struct.pack("<H", o))
    out.extend(body)
    return bytes(out)


def pack_clip_bank(start_idx, count):
    """'PC' bank: 'PC', u16 count, u16 col_off[count], u16 mono_off[count], data."""
    hdr_sz = 4 + count * 4
    col_offs = []
    mono_offs = []
    body = bytearray()
    for i in range(start_idx, start_idx + count):
        _, _, fn = pwc.CLIPART_DEFS[i]
        c = fn()
        # Cap native clipart to 32x32 (except Cake which is 40x40 -> 36x36)
        if c.w > 36 or c.h > 36:
            c = c.scale_nearest(36, 36)
        col_rec = pack_sprite_4bpp(c)
        mono_rec = pack_mono_clip(c)
        co = hdr_sz + len(body)
        col_offs.append(co)
        body.extend(col_rec)
        mo = hdr_sz + len(body)
        mono_offs.append(mo)
        body.extend(mono_rec)
        if hdr_sz + len(body) > 0xFFFF:
            sys.exit(f"os88pwart: PWCLIP bank overflow at item {i} ({hdr_sz + len(body)})")
    out = bytearray(b"PC")
    out.extend(struct.pack("<H", count))
    for o in col_offs:
        out.extend(struct.pack("<H", o))
    for o in mono_offs:
        out.extend(struct.pack("<H", o))
    out.extend(body)
    return bytes(out)


# =============================================================================
# Package Icon (16x16), Document Glyph (8x8), and .PWX Association
# =============================================================================

ICON_ART = [
    "................",
    ".##############.",
    ".#bbbbbbbbbbbb#.",
    ".#byyybbybbybb#.",
    ".#bybbybybbybb#.",
    ".#byyybbybbybb#.",
    ".#bybbbbybyybb#.",
    ".#bbbbbbbbbbbb#.",
    ".#wwwwwwwwwwww#.",
    ".#wrrwggggwwyw#.",
    ".#wrrwwwwwwyyw#.",
    ".#wwwwbbbbwwww#.",
    ".#wwbbbyybbbww#.",
    ".#wwwwwwwwwwww#.",
    ".##############.",
    "................",
]

GLYPH_ART = [
    ".######.",
    ".#....#.",
    ".#.##.#.",
    ".#.#..#.",
    ".#.###..",
    ".#....#.",
    ".######.",
    "........",
]


def write_pkg_includes(app_dir):
    # icon.inc: 16 mask dw + 16 data dw (bit 15 leftmost)
    mask_rows = []
    data_rows = []
    for row in ICON_ART:
        m = d = 0
        for x, ch in enumerate(row):
            bit = 0x8000 >> x
            if ch != ".":
                m |= bit
            if ch in ("#", "b", "r", "g"):
                d |= bit
        mask_rows.append(m)
        data_rows.append(d)
    lines = ["; PrintWorks XT 16x16 desktop icon (generated by tools/os88pwart.py)"]
    lines.append("; Mask rows")
    for i in range(0, 16, 4):
        lines.append("    dw " + ", ".join(f"0x{v:04X}" for v in mask_rows[i:i + 4]))
    lines.append("; Data rows")
    for i in range(0, 16, 4):
        lines.append("    dw " + ", ".join(f"0x{v:04X}" for v in data_rows[i:i + 4]))
    open(os.path.join(app_dir, "icon.inc"), "w").write("\n".join(lines) + "\n")

    # assoc.inc: .PWX document association
    open(os.path.join(app_dir, "assoc.inc"), "w").write(
        "; PrintWorks XT file association (generated by tools/os88pwart.py)\n"
        "    db 1\n"
        "    OS88_ASSOC_EXT 'PWX'\n"
    )

    # glyph.inc: 8x8 document glyph
    gbytes = []
    for row in GLYPH_ART:
        b = 0
        for x, ch in enumerate(row):
            if ch == "#":
                b |= (0x80 >> x)
        gbytes.append(b)
    open(os.path.join(app_dir, "glyph.inc"), "w").write(
        "; PrintWorks XT 8x8 document glyph (generated by tools/os88pwart.py)\n"
        "    db " + ", ".join(f"0x{v:02X}" for v in gbytes) + "\n"
    )


def write_ids_header(app_dir):
    lines = [
        "/* Generated by tools/os88pwart.py - do not edit by hand. */",
        "#ifndef PW_ART_IDS_H",
        "#define PW_ART_IDS_H",
        "",
        "/* Part 0 (PWCORE.BIN) art IDs */",
        "#define PW_F_DLG08   0",
        "#define PW_F_DLG10   1",
        "#define PW_F_DLG13   2",
        "#define PW_F_SYS12   3",
        "",
        "#define PW_IC_BASE   4",
        "#define PW_IC_MBASE  22",
    ]
    for i, name in enumerate(TOOL_ORDER):
        lines.append(f"#define PW_IC_{name:<7s} {4 + i}")
    lines += [
        "",
        "#define PW_BD_BASE   58   /* 16 border tiles (58..73 color, 74..89 mono) */",
        "#define PW_BD_MBASE  74",
        "#define PW_TX_BASE   96   /* BX_TXID = 96 */",
        "",
        "/* Part 5 (PWTHUMB.BIN via bx_setart2) art IDs */",
        "#define PW_TH_BASE   256  /* 64 color thumbs (256..319) */",
        "#define PW_TH_MBASE  320  /* 64 mono thumbs (320..383) */",
        "",
        "/* Part 6 (PWCHOOS.BIN via bx_setart2 while Project Chooser is open) */",
        "#define PW_CH_LG_BASE 256 /* 9 VGA large color cards (112x62) */",
        "#define PW_CH_MD_BASE 265 /* 9 EGA medium color cards (84x44) */",
        "#define PW_CH_MM_BASE 274 /* 9 Hercules medium mono cards (84x44) */",
        "#define PW_CH_LG_W    112",
        "#define PW_CH_LG_H    62",
        "#define PW_CH_MD_W    84",
        "#define PW_CH_MD_H    44",
        "",
        "#define PW_CLIP_COUNT 64",
        "#define PW_CAT_COUNT  8",
        "#define PW_FONT_COUNT 8",
        "#define PW_BDR_COUNT  16",
        "",
        "#endif",
    ]
    open(os.path.join(app_dir, "pw_art_ids.h"), "w").write("\n".join(lines) + "\n")


def build_all(build_dir, app_dir):
    os.makedirs(build_dir, exist_ok=True)
    os.makedirs(app_dir, exist_ok=True)

    # 1. PWCORE.BIN
    core = [None] * 100
    core[0] = pack_win16_font("dlg08")
    core[1] = pack_win16_font("dlg10")
    core[2] = pack_win16_font("dlg13")
    core[3] = pack_win16_font("sys12")

    tools = pwc.draw_tool_icons()
    for i, name in enumerate(TOOL_ORDER):
        c = tools[name]
        core[4 + i] = pack_sprite_4bpp(c)
        core[22 + i] = pack_sprite_4bpp(c.to_mono_4bpp())

    btiles = pwc.draw_border_tiles()
    for i, c in enumerate(btiles):
        core[58 + i] = pack_sprite_4bpp(c)
        core[74 + i] = pack_sprite_4bpp(c.to_mono_4bpp())

    # Indexed text records at 96 (names of categories, clipart, borders, fonts, help)
    tx_names = list(pwc.CATEGORIES) + [n for (n, _, _) in pwc.CLIPART_DEFS]
    core[96] = pack_tx_record(tx_names)
    core[97] = pack_tx_record(pwc.BORDER_NAMES)
    core[98] = pack_tx_record([f[0] for f in DOC_FONTS])

    core_bin = pack_ba_table(core, b"BA")
    open(os.path.join(build_dir, "PWCORE.BIN"), "wb").write(core_bin)

    # 2. PWFONT.BIN (tier 0: ~8 KB -> fits 256 KB XT!) & PWFONTHD.BIN (tiers 1+2: Med+Large HD!)
    font_bin = pack_font_bank_tiers((0,))
    fonthd_bin = pack_font_bank_tiers((1, 2))
    open(os.path.join(build_dir, "PWFONT.BIN"), "wb").write(font_bin)
    open(os.path.join(build_dir, "PWFONTHD.BIN"), "wb").write(fonthd_bin)

    # 3. PWVEC.BIN (all 64 clipart items as compact resolution-independent PWV1 vectors!)
    vec_bin = pack_vec_bank()
    open(os.path.join(build_dir, "PWVEC.BIN"), "wb").write(vec_bin)

    # 4. PWTHUMB.BIN (128 sprites: 64 color 24x20 + 64 mono 24x20)
    thumbs = []
    for _, _, fn in pwc.CLIPART_DEFS:
        thumbs.append(pack_sprite_4bpp(fn().scale_nearest(24, 20)))
    for _, _, fn in pwc.CLIPART_DEFS:
        thumbs.append(pack_sprite_4bpp(fn().scale_nearest(24, 20).to_mono_4bpp()))
    thumb_bin = pack_ba_table(thumbs, b"BA")
    open(os.path.join(build_dir, "PWTHUMB.BIN"), "wb").write(thumb_bin)

    # 5. PWCHOOS.BIN (lazy part 5: 9 VGA 112x62 color + 9 EGA 84x44 color + 9 Herc 84x44 mono)
    choos = []
    for c in pwc.draw_proj_thumbs(112, 62):
        choos.append(pack_sprite_4bpp(c))
    for c in pwc.draw_proj_thumbs(84, 44):
        choos.append(pack_sprite_4bpp(c))
    for c in pwc.draw_proj_thumbs(84, 44, solid_text=True):
        choos.append(pack_sprite_4bpp(c.to_mono_4bpp()))
    choos_bin = pack_ba_table(choos, b"BA")
    open(os.path.join(build_dir, "PWCHOOS.BIN"), "wb").write(choos_bin)

    # 6. Generated headers & package includes
    write_pkg_includes(app_dir)
    write_ids_header(app_dir)

    print(f"os88pwart: PWCORE={len(core_bin)} PWFONT={len(font_bin)} PWFONTHD={len(fonthd_bin)} "
          f"PWVEC={len(vec_bin)} PWTHUMB={len(thumb_bin)} PWCHOOS={len(choos_bin)} bytes")


def render_preview(out_dir):
    from PIL import Image
    os.makedirs(out_dir, exist_ok=True)
    EGA = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0),
           (170, 0, 170), (170, 85, 0), (170, 170, 170), (85, 85, 85),
           (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85),
           (255, 255, 255), (255, 255, 85), (255, 255, 255)]

    def blit_c(img, c, ox, oy, scale=2):
        px = img.load()
        for y in range(c.h):
            for x in range(c.w):
                col = c.px[y][x]
                if col == pwc.T:
                    continue
                rgb = EGA[col]
                for dy in range(scale):
                    for dx in range(scale):
                        if 0 <= ox + x * scale + dx < img.width and 0 <= oy + y * scale + dy < img.height:
                            px[ox + x * scale + dx, oy + y * scale + dy] = rgb

    # Sheet 1: 64 color clipart (8x8 grid)
    im = Image.new("RGB", (8 * 84, 8 * 84), (255, 255, 255))
    for i, (_, _, fn) in enumerate(pwc.CLIPART_DEFS):
        c = fn()
        blit_c(im, c, (i % 8) * 84 + 4, (i // 8) * 84 + 4, 2)
    im.save(os.path.join(out_dir, "clipart_color.png"))

    # Sheet 2: 64 mono clipart (8x8 grid)
    im2 = Image.new("RGB", (8 * 84, 8 * 84), (255, 255, 255))
    for i, (_, _, fn) in enumerate(pwc.CLIPART_DEFS):
        c = fn().to_mono_4bpp()
        blit_c(im2, c, (i % 8) * 84 + 4, (i // 8) * 84 + 4, 2)
    im2.save(os.path.join(out_dir, "clipart_mono.png"))

    # Sheet 3: Tools + Project thumbs + Borders
    im3 = Image.new("RGB", (600, 260), (220, 220, 220))
    tools = pwc.draw_tool_icons()
    for i, name in enumerate(TOOL_ORDER):
        blit_c(im3, tools[name], 8 + (i % 9) * 44, 8 + (i // 9) * 36, 2)
    for i, c in enumerate(pwc.draw_proj_thumbs()):
        blit_c(im3, c, 8 + (i % 5) * 96, 88 + (i // 5) * 66, 2)
    for i, c in enumerate(pwc.draw_border_tiles()):
        blit_c(im3, c, 8 + i * 32, 224, 2)
    im3.save(os.path.join(out_dir, "chrome_and_borders.png"))
    print(f"os88pwart: wrote previews to {out_dir}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "preview", "selfcheck"])
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build"))
    ap.add_argument("--app-dir", default=os.path.join(ROOT, "apps", "printwrk"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "pw_preview"))
    a = ap.parse_args()
    if a.cmd == "build":
        build_all(a.build_dir, a.app_dir)
    elif a.cmd == "preview":
        render_preview(a.out)
    elif a.cmd == "selfcheck":
        build_all(a.build_dir, a.app_dir)
        # Validate binary headers & sizes
        for fn, magic in [("PWCORE.BIN", b"BA"), ("PWFONT.BIN", b"PF"),
                          ("PWFONTHD.BIN", b"PF"), ("PWVEC.BIN", b"PV"),
                          ("PWTHUMB.BIN", b"BA"), ("PWCHOOS.BIN", b"BA")]:
            p = os.path.join(a.build_dir, fn)
            d = open(p, "rb").read()
            assert d[:2] == magic, f"{fn} bad magic {d[:2]!r}"
            assert len(d) <= 65000, f"{fn} too big: {len(d)}"
        print("os88pwart: selfcheck OK")


if __name__ == "__main__":
    main()
