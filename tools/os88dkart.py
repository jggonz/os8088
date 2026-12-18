#!/usr/bin/env python3
"""os88dkart: Desk CD Sticky App's 5x7 glyphs and transport bitmaps (SPEC.md 110.18).

    python3 tools/os88dkart.py --out build/dkart.inc
    python3 tools/os88dkart.py --selfcheck

Deterministic host-generated art emitted as an asm include for
apps/deskcd/dkdraw.inc (prefix `dkart_`):
  - 5x7 small-caps & LCD font (43 glyphs: A-Z, 0-9, space, '%', '/', ':', '-', '.', '^')
  - 11x11 transport button icons (prev, play, pause, stop, next, eject)
  - 9x9 compact transport & open-CDRack icons
  - 7x7 LCD play/pause/stop status markers
"""
import argparse
import os
import sys

CAPS = {
    ' ': ['.....'] * 7,
    '%': ['##..#', '##..#', '...#.', '..#..', '.#...', '#..##', '#..##'],
    '-': ['.....', '.....', '.....', '#####', '.....', '.....', '.....'],
    '.': ['.....', '.....', '.....', '.....', '.....', '.##..', '.##..'],
    '/': ['....#', '....#', '...#.', '..#..', '.#...', '#....', '#....'],
    ':': ['.....', '.##..', '.##..', '.....', '.##..', '.##..', '.....'],
    '0': ['.###.', '#...#', '#..##', '#.#.#', '##..#', '#...#', '.###.'],
    '1': ['..#..', '.##..', '..#..', '..#..', '..#..', '..#..', '.###.'],
    '2': ['.###.', '#...#', '....#', '...#.', '..#..', '.#...', '#####'],
    '3': ['####.', '....#', '....#', '.###.', '....#', '....#', '####.'],
    '4': ['...#.', '..##.', '.#.#.', '#..#.', '#####', '...#.', '...#.'],
    '5': ['#####', '#....', '####.', '....#', '....#', '#...#', '.###.'],
    '6': ['.###.', '#....', '#....', '####.', '#...#', '#...#', '.###.'],
    '7': ['#####', '....#', '...#.', '..#..', '.#...', '.#...', '.#...'],
    '8': ['.###.', '#...#', '#...#', '.###.', '#...#', '#...#', '.###.'],
    '9': ['.###.', '#...#', '#...#', '.####', '....#', '....#', '.###.'],
    'A': ['.###.', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'B': ['####.', '#...#', '#...#', '####.', '#...#', '#...#', '####.'],
    'C': ['.###.', '#...#', '#....', '#....', '#....', '#...#', '.###.'],
    'D': ['####.', '#...#', '#...#', '#...#', '#...#', '#...#', '####.'],
    'E': ['#####', '#....', '#....', '####.', '#....', '#....', '#####'],
    'F': ['#####', '#....', '#....', '####.', '#....', '#....', '#....'],
    'G': ['.###.', '#...#', '#....', '#.###', '#...#', '#...#', '.####'],
    'H': ['#...#', '#...#', '#...#', '#####', '#...#', '#...#', '#...#'],
    'I': ['.###.', '..#..', '..#..', '..#..', '..#..', '..#..', '.###.'],
    'J': ['..###', '...#.', '...#.', '...#.', '...#.', '#..#.', '.##..'],
    'K': ['#...#', '#..#.', '#.#..', '##...', '#.#..', '#..#.', '#...#'],
    'L': ['#....', '#....', '#....', '#....', '#....', '#....', '#####'],
    'M': ['#...#', '##.##', '#.#.#', '#.#.#', '#...#', '#...#', '#...#'],
    'N': ['#...#', '#...#', '##..#', '#.#.#', '#..##', '#...#', '#...#'],
    'O': ['.###.', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'P': ['####.', '#...#', '#...#', '####.', '#....', '#....', '#....'],
    'Q': ['.###.', '#...#', '#...#', '#...#', '#.#.#', '#..#.', '.##.#'],
    'R': ['####.', '#...#', '#...#', '####.', '#.#..', '#..#.', '#...#'],
    'S': ['.####', '#....', '#....', '.###.', '....#', '....#', '####.'],
    'T': ['#####', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..'],
    'U': ['#...#', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
    'V': ['#...#', '#...#', '#...#', '#...#', '#...#', '.#.#.', '..#..'],
    'W': ['#...#', '#...#', '#...#', '#.#.#', '#.#.#', '#.#.#', '.#.#.'],
    'X': ['#...#', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '#...#'],
    'Y': ['#...#', '#...#', '.#.#.', '..#..', '..#..', '..#..', '..#..'],
    'Z': ['#####', '....#', '...#.', '..#..', '.#...', '#....', '#####'],
    '^': ['.....', '.####', '...##', '..#.#', '.#..#', '#....', '.....'],
}
CAPS_ORDER = sorted(CAPS.keys())
CAPS_FIRST = 32
CAPS_LAST = 94

ICONS_11 = {
    'prev11': [
        '...........',
        '.##.....##.',
        '.##....###.',
        '.##...####.',
        '.##..#####.',
        '.##.######.',
        '.##..#####.',
        '.##...####.',
        '.##....###.',
        '.##.....##.',
        '...........',
    ],
    'play11': [
        '...........',
        '..##.......',
        '..###......',
        '..####.....',
        '..#####....',
        '..#######..',
        '..#####....',
        '..####.....',
        '..###......',
        '..##.......',
        '...........',
    ],
    'pause11': [
        '...........',
        '..###.###..',
        '..###.###..',
        '..###.###..',
        '..###.###..',
        '..###.###..',
        '..###.###..',
        '..###.###..',
        '..###.###..',
        '..###.###..',
        '...........',
    ],
    'stop11': [
        '...........',
        '..#######..',
        '..#######..',
        '..#######..',
        '..#######..',
        '..#######..',
        '..#######..',
        '..#######..',
        '...........',
        '...........',
        '...........',
    ],
    'next11': [
        '...........',
        '.##.....##.',
        '.###....##.',
        '.####...##.',
        '.#####..##.',
        '.######.##.',
        '.#####..##.',
        '.####...##.',
        '.###....##.',
        '.##.....##.',
        '...........',
    ],
    'eject11': [
        '...........',
        '.....#.....',
        '....###....',
        '...#####...',
        '..#######..',
        '.#########.',
        '...........',
        '.#########.',
        '.#########.',
        '...........',
        '...........',
    ],
}

ICONS_9 = {
    'prev9': [
        '.........',
        '.#....##.',
        '.#...###.',
        '.#..####.',
        '.#.#####.',
        '.#..####.',
        '.#...###.',
        '.#....##.',
        '.........',
    ],
    'play9': [
        '.........',
        '..##.....',
        '..###....',
        '..####...',
        '..######.',
        '..####...',
        '..###....',
        '..##.....',
        '.........',
    ],
    'pause9': [
        '.........',
        '..##.##..',
        '..##.##..',
        '..##.##..',
        '..##.##..',
        '..##.##..',
        '..##.##..',
        '..##.##..',
        '.........',
    ],
    'stop9': [
        '.........',
        '..#####..',
        '..#####..',
        '..#####..',
        '..#####..',
        '..#####..',
        '.........',
        '.........',
        '.........',
    ],
    'next9': [
        '.........',
        '.##....#.',
        '.###...#.',
        '.####..#.',
        '.#####.#.',
        '.####..#.',
        '.###...#.',
        '.##....#.',
        '.........',
    ],
    'eject9': [
        '.........',
        '....#....',
        '...###...',
        '..#####..',
        '.#######.',
        '.........',
        '.#######.',
        '.#######.',
        '.........',
    ],
    'open9': [
        '.........',
        '..######.',
        '....####.',
        '...##.##.',
        '..##...#.',
        '.##....#.',
        '#........',
        '.........',
        '.........',
    ],
}

STATUS_7 = {
    'st_play7': [
        '.#.....',
        '.###...',
        '.#####.',
        '.######',
        '.#####.',
        '.###...',
        '.#.....',
    ],
    'st_pause7': [
        '.##.##.',
        '.##.##.',
        '.##.##.',
        '.##.##.',
        '.##.##.',
        '.##.##.',
        '.##.##.',
    ],
    'st_stop7': [
        '.......',
        '.#####.',
        '.#####.',
        '.#####.',
        '.#####.',
        '.#####.',
        '.......',
    ],
}


def pack_rows_msb(rows, w):
    """Pack rows of '.'/'#' (width w <= 16) into MSB-left bytes: 1 byte if w<=8 else 2."""
    stride = 1 if w <= 8 else 2
    out = []
    for r in rows:
        v = 0
        for k, ch in enumerate(r):
            if ch == '#':
                v |= 1 << (15 - k if stride == 2 else 7 - k)
        if stride == 1:
            out.append(v & 0xFF)
        else:
            out.append((v >> 8) & 0xFF)
            out.append(v & 0xFF)
    return out


def emit():
    lines = [
        "; GENERATED by tools/os88dkart.py - do not edit (SPEC.md 110.18)",
        "; 5x7 glyphs (7 B each), 11x11 & 9x9 transport icons (2 B/row), 7x7 status markers.",
        "",
        "DKART_CAPS_FIRST equ %d" % CAPS_FIRST,
        "DKART_CAPS_LAST  equ %d" % CAPS_LAST,
        "DKART_CAPS_COUNT equ %d" % len(CAPS_ORDER),
        "DKART_SYM_ARROW  equ '^'",
        "",
        "dkart_caps_ix:",
    ]
    ix = []
    for c in range(CAPS_FIRST, CAPS_LAST + 1):
        ch = chr(c)
        ix.append(CAPS_ORDER.index(ch) + 1 if ch in CAPS else 0)
    for j in range(0, len(ix), 16):
        lines.append("    db " + ", ".join(str(v) for v in ix[j:j + 16]))
    lines.append("dkart_caps:")
    for ch in CAPS_ORDER:
        bs = pack_rows_msb(CAPS[ch], 5)
        lines.append("    db " + ", ".join("0x%02X" % v for v in bs) + "  ; %r" % ch)

    lines.append("")
    for name, rows in ICONS_11.items():
        bs = pack_rows_msb(rows, 11)
        lines.append("dkart_ic_%s:" % name)
        lines.append("    db " + ", ".join("0x%02X" % v for v in bs))

    lines.append("")
    for name, rows in ICONS_9.items():
        bs = pack_rows_msb(rows, 9)
        lines.append("dkart_ic_%s:" % name)
        lines.append("    db " + ", ".join("0x%02X" % v for v in bs))

    lines.append("")
    for name, rows in STATUS_7.items():
        bs = pack_rows_msb(rows, 7)
        lines.append("dkart_%s:" % name)
        lines.append("    db " + ", ".join("0x%02X" % v for v in bs))

    return "\n".join(lines) + "\n"


def byte_count():
    return ((CAPS_LAST - CAPS_FIRST + 1) + len(CAPS_ORDER) * 7
            + len(ICONS_11) * 22 + len(ICONS_9) * 18 + len(STATUS_7) * 7)


def selfcheck():
    bad = 0
    seen_caps = {}
    for ch, rows in CAPS.items():
        if not (CAPS_FIRST <= ord(ch) <= CAPS_LAST):
            print("glyph %r outside %d..%d" % (ch, CAPS_FIRST, CAPS_LAST))
            bad += 1
        if len(rows) != 7 or any(len(r) != 5 or any(c not in '.#' for c in r) for r in rows):
            print("glyph %r is not 5x7 of . and #" % ch)
            bad += 1
            continue
        if ch != ' ':
            if not any('#' in r for r in rows):
                print("glyph %r is empty" % ch)
                bad += 1
            key = tuple(rows)
            if key in seen_caps:
                print("glyph %r duplicates %r" % (ch, seen_caps[key]))
                bad += 1
            seen_caps[key] = ch

    for group, w, h in ((ICONS_11, 11, 11), (ICONS_9, 9, 9), (STATUS_7, 7, 7)):
        seen_ic = {}
        for name, rows in group.items():
            if len(rows) != h or any(len(r) != w or any(c not in '.#' for c in r) for r in rows):
                print("icon %s is not %dx%d of . and #" % (name, w, h))
                bad += 1
                continue
            if not any('#' in r for r in rows):
                print("icon %s is empty" % name)
                bad += 1
            key = tuple(rows)
            if key in seen_ic:
                print("icon %s duplicates %s" % (name, seen_ic[key]))
                bad += 1
            seen_ic[key] = name

    text = emit()
    if text != emit():
        print("os88dkart: two runs differ")
        bad += 1
    for req in ("dkart_caps_ix:", "dkart_caps:", "dkart_ic_prev11:",
                "dkart_ic_open9:", "dkart_st_play7:"):
        if req not in text:
            print("os88dkart: missing label %s" % req)
            bad += 1
    print("os88dkart: selfcheck %s (%d glyphs, %d icons, %d bytes)" % (
        "FAILED" if bad else "ok", len(CAPS_ORDER),
        len(ICONS_11) + len(ICONS_9) + len(STATUS_7), byte_count()))
    return 1 if bad else 0


def main():
    if "--selfcheck" in sys.argv[1:]:
        sys.exit(selfcheck())
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out_dir = os.path.dirname(os.path.abspath(a.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    text = emit()
    with open(a.out, "w") as f:
        f.write(text)
    print("os88dkart: %s - %d glyphs, %d icons, %d bytes" % (
        a.out, len(CAPS_ORDER), len(ICONS_11) + len(ICONS_9) + len(STATUS_7), byte_count()))


if __name__ == "__main__":
    main()
