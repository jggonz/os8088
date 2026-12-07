#!/usr/bin/env python3
"""pw_escp_decode.py - Independent Epson ESC/P (.PRN) and PBM (P4) verifier &
image reconstructor for PrintWorks XT (PWX-16, PWX-17).

Independently parses the ESC/P subset:
  ESC @            Initialize / reset printer
  ESC 3 n          Set line spacing to n/216 inch (expects 24 = 8/72")
  ESC K nL nH ...  60 DPI 8-pin graphics (nL + 256*nH vertical pin bytes)
  ESC L nL nH ...  120 DPI 8-pin graphics
  CR (0x0D) / LF (0x0A) / FF (0x0C)

Validates exact payload lengths, non-zero ink coverage, page counts, copy counts,
and continuous-paper Form Feed omission, and optionally renders reconstructed
PNGs for visual inspection!
"""
import argparse, os, sys


def decode_escp(path):
    data = open(path, "rb").read()
    i, n = 0, len(data)
    resets = 0
    line_spacings = []
    pages = [[]]       # list of pages; each page is list of (cmd, col_bytes)
    cur_rows = []
    cur_pass = None
    max_w = 0

    while i < n:
        b = data[i]
        i += 1
        if b == 0x1B:
            assert i < n, f"{path}: truncated ESC at {i}"
            cmd = chr(data[i]); i += 1
            if cmd == "@":
                resets += 1
            elif cmd == "3":
                assert i < n, f"{path}: truncated ESC 3"
                line_spacings.append(data[i]); i += 1
            elif cmd in ("K", "L"):
                assert i + 2 <= n, f"{path}: truncated ESC {cmd} length"
                cnt = data[i] | (data[i + 1] << 8)
                i += 2
                assert i + cnt <= n, f"{path}: truncated ESC {cmd} payload ({cnt} bytes)"
                cur_pass = (cmd, data[i:i + cnt])
                if cnt > max_w:
                    max_w = cnt
                i += cnt
            else:
                raise AssertionError(f"{path}: unexpected ESC {cmd!r} at {i}")
        elif b == 0x0D:
            pass
        elif b == 0x0A:
            cur_rows.append(cur_pass if cur_pass is not None else ("K", b""))
            cur_pass = None
        elif b == 0x0C:
            if cur_pass is not None:
                cur_rows.append(cur_pass)
                cur_pass = None
            pages[-1] = cur_rows
            cur_rows = []
            pages.append([])
        else:
            raise AssertionError(f"{path}: unexpected byte 0x{b:02X} at {i-1}")

    if cur_rows:
        pages[-1] = cur_rows
    elif len(pages) > 1 and not pages[-1]:
        pages.pop()

    ink_bits = 0
    for pg in pages:
        for _, cols in pg:
            for col in cols:
                ink_bits += bin(col).count("1")

    return {
        "bytes": n,
        "resets": resets,
        "line_spacings": line_spacings,
        "pages": pages,
        "num_pages": len(pages),
        "max_w": max_w,
        "ink_bits": ink_bits,
    }


def render_escp_png(info, page_idx, out_png):
    from PIL import Image
    rows = info["pages"][page_idx]
    w = max(1, info["max_w"])
    h = max(1, len(rows) * 8)
    img = Image.new("1", (w, h), 1)  # 1 = white paper
    px = img.load()
    for ri, (_, cols) in enumerate(rows):
        y0 = ri * 8
        for x, col in enumerate(cols):
            for bit in range(8):
                if col & (0x80 >> bit):
                    px[x, y0 + bit] = 0  # black ink
    img.save(out_png)


def verify_pbm(path, out_png=None):
    data = open(path, "rb").read()
    assert data[:3] == b"P4\n", f"{path}: not P4 PBM"
    nl = data.index(b"\n", 3)
    w, h = map(int, data[3:nl].decode("ascii").split())
    payload = data[nl + 1:]
    stride = (w + 7) // 8
    assert len(payload) == stride * h, f"{path}: expected {stride*h} bytes, got {len(payload)}"
    ink = sum(bin(b).count("1") for b in payload)
    assert ink > 200, f"{path}: too few ink pixels ({ink})"
    if out_png:
        from PIL import Image
        img = Image.new("1", (w, h), 1)
        px = img.load()
        for y in range(h):
            for x in range(w):
                if payload[y * stride + (x >> 3)] & (0x80 >> (x & 7)):
                    px[x, y] = 0
        img.save(out_png)
    return w, h, ink


def selfcheck(d, render_dir=None):
    # 1. Birthday card quarter-fold ESC/P
    b = decode_escp(os.path.join(d, "birthday.prn"))
    assert b["resets"] == 2, b
    assert b["line_spacings"] == [24], b
    assert b["num_pages"] == 1, b
    assert b["ink_bits"] > 5000, f"birthday.prn ink too low: {b['ink_bits']}"
    print(f"escp OK: birthday.prn pages={b['num_pages']} max_w={b['max_w']} passes={len(b['pages'][0])} ink={b['ink_bits']}")

    # 2. Banner 3-page continuous ESC/P (1 continuous strip -> 1 final FF!)
    bn = decode_escp(os.path.join(d, "banner.prn"))
    assert bn["num_pages"] == 1, f"continuous banner should not emit intermediate FF: {bn['num_pages']}"
    assert len(bn["pages"][0]) > 180, f"expected 3 continuous banner strips, got {len(bn['pages'][0])} passes"
    assert bn["ink_bits"] > 3000
    print(f"escp OK: banner.prn continuous passes={len(bn['pages'][0])} max_w={bn['max_w']} ink={bn['ink_bits']}")

    # 3. Certificate 120 DPI High Quality x 2 copies
    c2 = decode_escp(os.path.join(d, "cert2x.prn"))
    assert c2["num_pages"] == 2, f"expected 2 copies, got {c2['num_pages']}"
    assert c2["pages"][0] == c2["pages"][1], "copy 1 and copy 2 must be identical!"
    assert any(cmd == "L" for cmd, _ in c2["pages"][0]), "120 DPI must use ESC L"
    print(f"escp OK: cert2x.prn copies={c2['num_pages']} max_w={c2['max_w']} ink={c2['ink_bits']}")

    if render_dir:
        os.makedirs(render_dir, exist_ok=True)
    # 4. PBMs
    for fn in ("birthday.pbm", "labels.pbm", "calendar.pbm"):
        p = os.path.join(d, fn)
        png = os.path.join(render_dir, fn.replace(".pbm", "_pbm.png")) if render_dir else None
        w, h, ink = verify_pbm(p, png)
        print(f"pbm  OK: {fn} {w}x{h} ink={ink}")

    if render_dir:
        render_escp_png(b, 0, os.path.join(render_dir, "birthday_escp.png"))
        render_escp_png(c2, 0, os.path.join(render_dir, "cert_escp.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", metavar="DIR")
    ap.add_argument("--render", metavar="OUT_DIR")
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck(a.selfcheck, a.render)


if __name__ == "__main__":
    main()
