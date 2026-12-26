"""What a table's data.py builds its file with (README.md, "A table's data")."""
import base64
import io
import os
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(PLAN, *[".."] * 3))
SIM = os.path.join(PLAN, "sim")
TOOLS = os.path.join(ROOT, "tools")


def rd(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return f.read()


def b64(b):
    return base64.b64encode(bytes(b)).decode()


def z(b):
    """Bytes for the page's kit.inflate()."""
    return b64(zlib.compress(bytes(b), 9))


def unlz(s, n):
    """An LZ4-style block in base64 (../ball's own files, ../k640/ball's): token, 255-runs, a 16-bit offset."""
    src, out, i = base64.b64decode(s), bytearray(), 0

    def run(v):
        nonlocal i
        if v == 15:
            while True:
                b = src[i]
                i += 1
                v += b
                if b != 255:
                    break
        return v
    while i < len(src):
        t = src[i]
        i += 1
        ll = run(t >> 4)
        out += src[i:i + ll]
        i += ll
        if i >= len(src):
            break
        off = src[i] | src[i + 1] << 8
        i += 2
        p = len(out) - off
        for k in range(run(t & 15) + 4):
            out.append(out[p + k])
    assert len(out) == n
    return bytes(out)


def thumb(rgb, x, y, w):
    """The picker's picture: a square of the glass, `w` pixels of the table wide from (x, y), as a data: URI."""
    from PIL import Image
    im = Image.fromarray(rgb).crop((x, y, x + w, y + round(w / 1.2))).resize((112, 112), Image.LANCZOS)
    f = io.BytesIO()
    im.quantize(64, dither=Image.Dither.NONE).save(f, "PNG", optimize=True)
    return "data:image/png;base64," + b64(f.getvalue())
