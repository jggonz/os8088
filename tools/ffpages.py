#!/usr/bin/env python3
"""A table's PAGES for the displays: whole pictures of 64 x 24 dots, of words,
boxes, pictures and figures (docs/FLIPPER-SPEC.md 86).

    from ffpages import pack, draw          a table's tool calls pack()
    python3 tools/ffpages.py --selfcheck    640K's 54 pages against kclips.py's
                                            own drawing of them

A page is a list of OPS, drawn by apps/flipper/ffpages.inc in the table's code
into a canvas of 24 rows of 16 bytes, 2 bits a dot. Ops that show a value or
blink are DYNAMIC: once the page stands, each is drawn again when what it shows
changes, and nothing else is.

THE BLOB (offsets from its first byte, little-endian):
    words       a page each, where its ops begin
    then ops, sprites and the bank's rows, wherever the words of them say

    an op: byte its length (0 ends the page), byte its kind | 80h dynamic |
    40h it blinks | 20h it shows a value, byte y, then
      1, 2 TEXT (3 x 5, 5 x 7)  x | 80h centred | 81h right; shades (blink on
                    << 4 | off); with a value: the first byte column and how many
                    are cleared first, the value; the characters, 80h up a value's
      3 BOX         x; w; h; shades (the blink chooses, or the value); with a
                    value: it, and the step from which the box has the first shade
      4 SPRITE      byte column; h; w in bytes; word, the picture (rows of bytes,
                    opaque); when it blinks, a word: the other half's
      5 BAR         x; w; h; shades (lit << 4 | ground); value; word the most;
                    dots on, dots off of a cell
      6 BANK        byte column; bytes a row; word its nine rows (0 to 8 lit);
                    value
      7 BALL        word its four phases, two bytes a row; 0; 0; value
      8 SLOT        which; byte column; bytes a row; dots of its first byte and of
                    its last that are a neighbour's; word its picture: three
                    looks (not lit, lit, lit in the dark half) of 10 rows, then
                    for each look a row for each level, the pips, which goes
                    twice after the eighth
      9 (no y)      word: ops that several pages have, 0 ends them
    (a value is byte 7 of its op, whatever the kind)
"""
import re
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ffdmd                                       # noqa: E402

W, H, ROWB = 64, 24, 16
TEXT3, TEXT5, BOX, SPRITE, BAR, BANK, BALL, SLOT, SAME = range(1, 10)
DYN, BLINK, VAL = 0x80, 0x40, 0x20
CENTER, RIGHT = 0x80, 0x81
BALL5 = [".333.", "32333", "33333", "33331", ".331."]


def packed(rows, x, under=()):
    """Rows of digits ('.' see-through on `under`, else dark) at dot x -> (byte
    column, bytes a row, bytes)."""
    w = max(len(r) for r in rows)
    b0, b1 = x // 4, (x + w - 1) // 4
    out = bytearray()
    for j, r in enumerate(rows):
        d = [under[j] if j < len(under) else 0] * (4 * (b1 - b0 + 1))
        for i, c in enumerate(r):
            if c != ".":
                d[x - 4 * b0 + i] = int(c)
        out += bytes(d[4 * k] << 6 | d[4 * k + 1] << 4 | d[4 * k + 2] << 2 | d[4 * k + 3] for k in range(b1 - b0 + 1))
    return b0, b1 - b0 + 1, bytes(out)


def place(n, big, align, x):
    w = 6 * n - 1 if big else 4 * n - 1
    return x if align is None else 63 - w if align == "right" else (W - w) // 8 * 4


def over(rows, text, x, y, level):
    """Small letters baked into a picture."""
    rows = [list(r) for r in rows]
    for k, ch in enumerate(text):
        g = small(ch)
        for j in range(5):
            for i in range(3):
                if g[j][i]:
                    rows[y + j][x + 4 * k + i] = str(level)
    return ["".join(r) for r in rows]


def small(ch):
    dots = [[0] * W for _ in range(H)]
    ffdmd.small_onto(dots, ch, 0, 3)
    return [[bool(v) for v in row[:3]] for row in dots[:5]]


def merged(els):
    """The two halves of a blink as one element, `on` and `off` its shades."""
    out = []
    for e in els:
        e = dict(e)
        b, lv = e.pop("blink", None), e.pop("level", 3)
        if e["op"] == "bar":
            out.append(dict(e, on=lv, off=e["ground"], lit=False))
            continue
        if e["op"] == "sprite":
            twin = next((o for o in out if b and o["op"] == "sprite" and (o["x"], o["y"]) == (e["x"], e["y"])), None)
            if twin:
                twin["name_" + b] = e["name"]
            else:
                out.append(dict(e, lit=bool(b), **{"name_" + (b or "on"): e["name"]}))
            continue
        key = {k: v for k, v in e.items() if k not in ("upto", "step")}
        twin = next((o for o in out if (b or "upto" in e) and all(o.get(k) == v for k, v in key.items())), None)
        if "upto" in e:                            # (lit from a step up, over what stands there)
            assert twin and not twin["lit"], e
            twin.update(upto=e["upto"], step=e["step"], off=twin["on"], on=lv)
        elif twin:
            twin[b] = lv
        else:
            out.append(dict(e, on=lv if b != "off" else 0, off=lv if b != "on" else 0, lit=bool(b)))
    # (letters over a blinking picture are the picture's)
    pics = [o for o in out if o["op"] == "sprite" and "name_off" in o]
    for p in pics:
        for o in [o for o in out if o["op"] == "text" and o["lit"] and o["x"] is not None
                  and p["x"] <= o["x"] < p["x"] + 14 and p["y"] <= o["y"] < p["y"] + 9]:
            p.setdefault("words", []).append(o)
            out.remove(o)
    return out


def pack(data, order, values, widest, constant=(), rename=None, room=(144, 12), slots="VSMDT", both=None):
    """data: kscenes.json's; order: the pages' names by number; values: name ->
    code (80h up); widest: name, or (page, name) -> its most
    characters; constant: values that
    stand while a page does; rename(page, element) -> its text or None;
    room: FFG_OPS and FFG_NDYN of ffpages.inc;
    slots: a letter each; both: {(two values' names): the code of a WORD that is another when either of them is}. An op looks
    at one value to see whether what it shows has changed: words with two that move want such a code, and with `both` given
    are refused without."""
    byname = {p["name"]: p for p in data["pages"]}
    assert sorted(byname) == sorted(order), sorted(set(byname) ^ set(order))
    tail, where, lists = bytearray(), {}, []

    def lay(b):
        if b not in where:
            where[b] = len(tail)
            tail.extend(b)
        return where[b]

    for name in order:
        els = merged(byname[name]["elements"])
        ops = []
        for e in els:
            k = e["op"]
            dy = BLINK | DYN if e.get("lit") else 0
            shades = e.get("on", 3) << 4 | e.get("off", 3)
            if k == "text":
                s = (rename and rename(name, e)) or e["s"]
                big, codes, code, i = e["font"] == "5x7", bytearray(), 0, 0
                most, dyn = 0, False
                while i < len(s):
                    if s[i] == "{":
                        j = s.index("}", i)
                        n = s[i + 1:j]
                        codes.append(values[n])
                        most += widest.get((name, n)) or widest[n]
                        if n not in constant:
                            dyn = True
                            code = code or values[n]
                        i = j + 1
                    else:
                        codes.append(ord(s[i]))
                        most, i = most + 1, i + 1
                moving = tuple(dict.fromkeys(n for n in re.findall(r"{(\w+)}", s) if n not in constant))
                if both is not None and len(moving) > 1:
                    code = both[moving]
                align = e.get("align")
                c0 = cn = 0
                assert not big or align != "right"
                if dyn:                            # every place its letters can be, at any length
                    dots = {d for n in range(1, most + 1) for x in [place(n, big, align, e["x"])] if x >= 0
                            for d in (x, min(63, x + (6 * n if big else 4 * n) - 2))}
                    c0, cn = min(dots) // 4, max(dots) // 4 - min(dots) // 4 + 1
                    dy |= DYN
                x = e["x"] if align is None else RIGHT if align == "right" else CENTER
                if not dyn and "{" not in s:       # (nothing in it moves: placed here)
                    x = place(len(s), big, align, e["x"])
                assert align or not big or x % 2 == 0
                ops.append((dy, (TEXT5 if big else TEXT3) | dy | (VAL if dyn else 0), e["y"],
                            [x, shades, *([c0, cn, code] if dyn else []), *codes], ()))
            elif k in ("box", "frame"):
                v, st = (values[e["upto"]], e["step"]) if "upto" in e else (0, 0)
                r = [(e["x"], e["y"], e["w"], e["h"])]
                if k == "frame":
                    x, y, w, h = r[0]
                    r = [(x, y, w, 1), (x, y + h - 1, w, 1), (x, y + 1, 1, h - 2), (x + w - 1, y + 1, 1, h - 2)]
                for x, y, w, h in r:
                    ops.append((dy or v, BOX | dy | (DYN | VAL if v else 0), y, [x, w, h, shades] + [v, st] * bool(v), ()))
            elif k == "sprite":
                pics = []
                for half in ("on", "off"):
                    rows = data["sprites"][e.get("name_" + half) or e["name_on"]]
                    for t in e.get("words", ()):
                        rows = over(rows, t["s"], t["x"] - e["x"], t["y"] - e["y"], t[half])
                    b0, wb, raw = packed(rows, e["x"])
                    pics.append(lay(raw))
                n = 1 + bool(dy)
                ops.append((dy, SPRITE | dy, e["y"], [b0, len(rows), wb] + [0, 0] * n, [(6, pics[0]), (8, pics[1])][:n]))
            elif k == "bar":
                on, off = e.get("seg", [e["w"], 0])
                ops.append((1, BAR | DYN | VAL, e["y"], [e["x"], e["w"], e["h"], shades, values[e["value"]], *struct.pack("<H", e["max"]), on, off], ()))
            elif k == "bank":
                raw = b""
                for lit in range(9):
                    b0, wb, r = packed(["".join(("33" if i < lit else "11") + "." for i in range(8))[:-1]], e["x"])
                    raw += r
                ops.append((1, BANK | DYN | VAL, e["y"], [b0, wb, 0, 0, values[e["value"]]], [(5, lay(raw))]))
            elif k == "ball":
                raw = b"".join(packed([r.ljust(8 - p, ".") for r in BALL5], p, under=(0, 0, 1))[2] for p in range(4))
                assert len(raw) == 40
                ops.append((1, BALL | DYN | VAL, e["y"], [0, 0, 0, 0, values[e["value"]]], [(3, lay(raw))]))
            elif k == "slots":
                for i in range(5):
                    looks, pips = b"", b""
                    for edge, fill, ink, on, off in ((2, 0, 2, 3, 1), (3, 3, 0, 0, 2), (3, 1, 3, 3, 0)):
                        d = [[edge] + [fill] * 9 + [edge] for _ in range(12)]
                        d[0], d[11] = [edge] * 3 + [0] * 5 + [edge] * 3, [edge] * 11
                        for j, row in enumerate(small(slots[i])):
                            for q in range(3):
                                if row[q]:
                                    d[2 + j][4 + q] = ink
                        b0, wb, r = packed(["".join(map(str, row)) for row in d[:8] + d[10:]], 13 * i)
                        looks += r
                        for lv in range(4):
                            row = list(d[8])
                            for q in range(3):
                                for z in range(1 + (q < 2)):
                                    row[2 + 3 * q + z] = on if q < lv else off
                            pips += packed(["".join(map(str, row))], 13 * i)[2]
                    mine = [any(4 * b <= c < 4 * b + 4 for q in range(5) if q != i for c in range(13 * q, 13 * q + 11)) for b in (b0, b0 + wb - 1)]
                    keep = [sum(3 << 6 - 2 * z for z in range(4) if hit and not 13 * i <= 4 * b + z < 13 * i + 11)
                            for hit, b in zip(mine, (b0, b0 + wb - 1))]
                    ops.append((1, SLOT | DYN, e["y"], [i, b0, wb, *keep, 0, 0], [(8, lay(looks + pips))]))
            else:
                raise SystemExit("ffpages: no op %r" % k)
        # (an op as its bytes and the places in them of the tail's offsets)
        lists.append([(bytes([3 + len(rest), kind, y, *rest]), tuple(words))
                      for _, kind, y, rest, words in sorted(ops, key=lambda o: bool(o[0]))])
    # WHAT SEVERAL PAGES HAVE is there once: runs of ops, the dearest first
    shared = []
    while True:
        runs = {}
        for ops in lists:
            seen = set()
            for i in range(len(ops)):
                for j in range(i + 1, len(ops) + 1):
                    if any(o[0][1] == SAME for o in ops[i:j]):
                        break
                    r = tuple(ops[i:j])
                    if r not in seen:
                        seen.add(r)
                        runs[r] = runs.get(r, 0) + 1
        gain = {r: (n - 1) * sum(len(o[0]) for o in r) - 4 * n - 1 for r, n in runs.items()}
        best = max(gain, key=lambda r: (gain[r], len(r)), default=None)
        if best is None or gain[best] <= 0:
            break
        for ops in lists:
            for i in range(len(ops) - len(best) + 1):
                if tuple(ops[i:i + len(best)]) == best:
                    ops[i:i + len(best)] = [(bytes([4, SAME, len(shared), 0]), "same")]
                    break
        shared.append(best)
    names = [sum(len(o[0]) if o[1] != "same" else sum(len(q[0]) for q in shared[o[0][2]]) for o in ops) + 1 for ops in lists]
    dyn = [sum(bool(o[0][1] & DYN) for r in ops for o in (shared[r[0][2]] if r[1] == "same" else [r])) for ops in lists]
    big = [sum(o[0][1] & 15 == TEXT5 and bool(o[0][1] & VAL) for r in ops for o in (shared[r[0][2]] if r[1] == "same" else [r])) for ops in lists]
    if max(big) > 1:                               # (ffpages.inc keeps what one says, to draw what differs)
        raise SystemExit("ffpages: a page has two figures in the big letters")
    if max(names) > room[0] or max(dyn) > room[1]:
        raise SystemExit("ffpages: a page has %d bytes of ops and %d that may change; ffpages.inc has room for %d and %d"
                         % (max(names), max(dyn), *room))
    head = 2 * len(order)
    at, out = [], bytearray(head)
    size = head + sum(sum(len(o[0]) for o in ops) + 1 for ops in lists + shared)
    for ops in lists + shared:
        at.append(len(out))
        for b, words in ops:
            b = bytearray(b)
            for p, o in () if words == "same" else words:
                struct.pack_into("<H", b, p, size + o)
            out += b
        out.append(0)
    assert len(out) == size
    for k, ops in enumerate(lists):
        p = at[k]
        for b, words in ops:
            if words == "same":
                struct.pack_into("<H", out, p + 2, at[len(lists) + b[2]])
            p += len(b)
    struct.pack_into("<%dH" % len(order), out, 0, *at[:len(order)])
    return bytes(out + tail)


def draw(blob, page, value, lit, slot=None):
    """The reference decoder: 24 rows of 64 dots. value(code) -> a number or
    text; slot(i) -> (level, look: 0 not lit, 1 the lit one)."""
    d = [[0] * W for _ in range(H)]
    p = struct.unpack_from("<H", blob, 2 * page)[0]

    def box(x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                d[j][i] = c

    def rows(at, b0, wb, y, h):
        for j in range(h):
            for k in range(wb):
                v = blob[at + j * wb + k]
                d[y + j][4 * (b0 + k):4 * (b0 + k) + 4] = [v >> 6, v >> 4 & 3, v >> 2 & 3, v & 3]

    def words(s, x, y, c, big=False):
        t = [[0] * (W + 8) for _ in range(H)]
        for k, ch in enumerate(s):
            u = [[0] * W for _ in range(H)]
            (ffdmd.text_onto(u, ch, 0, 0, 3) if big else ffdmd.small_onto(u, ch, 0, 3))
            for j in range(7 if big else 5):
                for i in range(5 if big else 3):
                    if u[j][i]:
                        t[j][x + (6 if big else 4) * k + i] = 1
        for j in range(7):
            for i in range(W):
                if t[j][i]:
                    d[y + j][i] = c

    back = 0
    while blob[p] or back:
        if not blob[p]:
            p, back = back, 0
            continue
        n, kind, y = blob[p:p + 3]
        if kind == SAME:
            p, back = struct.unpack_from("<H", blob, p + 2)[0], p + n
            continue
        r = blob[p + 3:p + n]
        k = kind & 15
        if k in (TEXT3, TEXT5):
            s = "".join(chr(c) if c < 128 else str(value(c)) for c in r[5 if kind & VAL else 2:])
            c = r[1] >> 4 if lit or not kind & BLINK else r[1] & 15
            al = {CENTER: "center", RIGHT: "right"}.get(r[0])
            if kind & VAL:
                box(4 * r[2], y, 4 * r[3], 7 if k == TEXT5 else 5, 0)
            if s:
                words(s, place(len(s), k == TEXT5, al, r[0]), y, c, k == TEXT5)
        elif k == BOX:
            on = value(r[4]) >= r[5] if kind & VAL else lit or not kind & BLINK
            box(r[0], y, r[1], r[2], r[3] >> 4 if on else r[3] & 15)
        elif k == SPRITE:
            rows(struct.unpack_from("<H", r, 3 if lit or not kind & BLINK else 5)[0], r[0], r[2], y, r[1])
        elif k == BAR:
            most, on, off = struct.unpack_from("<HBB", r, 5)
            m = (2 * r[1] * min(value(r[4]), most) + most) // (2 * most)
            if off:
                m = (m + (on + off) // 2) // (on + off) * (on + off)
            for i in range(r[1]):
                if i % (on + off) < on:
                    box(r[0] + i, y, 1, r[2], r[3] >> 4 if i < m else r[3] & 15)
        elif k == BANK:
            at, v = struct.unpack_from("<H", r, 2)[0], value(r[4])
            for j in range(5):
                lit8 = max(0, min(8, v - 8 * j))
                for q in range(3):
                    rows(at + lit8 * r[1], r[0], r[1], y + 4 * j + q, 1)
        elif k == BALL:
            at, x = struct.unpack_from("<H", r, 0)[0], value(r[4]) - 2
            for j in range(5):
                box(0, y + j, W, 1, 1 if j == 2 else 0)
            rows(at + 10 * (x & 3), x // 4, 2, y, 5)
        elif k == SLOT:
            lv, look = slot(r[0])
            look = 0 if not look else 1 if lit else 2
            at, wb = struct.unpack_from("<H", r, 5)[0], r[2]
            for j in range(12):
                o = at + 30 * wb + (4 * look + lv) * wb if j in (8, 9) else at + (10 * look + (j if j < 8 else j - 2)) * wb
                for q in range(wb):
                    keep = (r[3] if q == 0 else 0) | (r[4] if q == wb - 1 else 0)
                    v = blob[o + q]
                    for z in range(4):
                        if not keep >> (6 - 2 * z) & 3:
                            d[y + j][4 * (r[1] + q) + z] = v >> (6 - 2 * z) & 3
        p += n
    return d


def selfcheck():
    import ffk640
    sys.path.insert(0, str(ffk640.DIR / "clips"))
    import kclips
    blob = ffk640.pages_blob()
    names = ffk640.PAGE_ORDER
    code = {v: k for k, v in ffk640.PAGE_VALUES.items()}
    data = {p["name"]: p for p in json.loads((ffk640.DIR / "clips/kscenes.json").read_text())["pages"]}
    n = 0
    for card in ("vga", "cga", "herc"):
        for i, name in enumerate(names):
            for turn in range(3):
                for lit in (True, False):
                    ex = dict(data[name]["example"])
                    if turn:                       # (other figures: other lengths, other bars)
                        for k in ex:
                            if k in ("SECS", "HEAT", "KB", "SLOTS", "CHIPS", "STEP", "LIT", "LEFT", "NEXT", "BALL", "BALLS", "MULT", "N"):
                                ex[k] = (3 * turn if k in ("SECS", "HEAT", "CHIPS") else turn)
                            elif k in ("SCORE", "HIGH", "TOTAL", "POINTS"):
                                ex[k] = ("0", "9,999,999")[turn - 1]
                        if "BALLX" in ex:
                            ex["BALLX"] = 5 + 13 * turn + turn
                        if "LEVELS" in ex:
                            ex["LEVELS"] = [3, 2, 1, 0, 3]
                    if "HEAT" in ex:
                        ex["HEAT"] = (62, 9, 100)[turn]
                    if "PAST" in ex:               # (kclips.py rounds a half to the even dot, the page and
                        ex.update(KB=640 + 180, PAST=180)      # the guest up: none here)
                    p = json.loads(json.dumps(data[name]))
                    vid = kclips.VIDEO_ON.get(card)
                    if name.startswith("video") and vid:
                        for e in p["elements"]:
                            if e.get("y") == 11:
                                e["s"] = vid[int(name[5]) - 1]
                    want = [[int(v) for v in row] for row in kclips.page_dots(p, lit, **ex)]
                    if name == "bug":
                        ex["LITWORD"] = "SWITCH LIT"
                    if name == "high":
                        ex["ENOUGH"] = "640K IS ENOUGH"
                    if name.startswith("video"):
                        ex["VWORD"] = next(e["s"] for e in p["elements"] if e.get("y") == 11)
                    got = draw(blob, i, lambda c: ex[code[c]], lit,
                               lambda k: (ex["LEVELS"][k], ex["LIT"] == k))
                    n += 1
                    if got != want:
                        for a, b in zip(got, want):
                            print("".join(" .+#"[v] for v in a) + "|" + "".join(" .+#"[v] for v in b))
                        raise SystemExit("ffpages: page %s (lit %d, %s) is not kclips.py's" % (name, lit, ex))
    print("ffpages: %d pages, %d bytes; %d drawings of them are kclips.py's" % (len(names), len(blob), n))


if __name__ == "__main__":
    if sys.argv[1:] != ["--selfcheck"]:
        sys.exit(__doc__)
    selfcheck()
