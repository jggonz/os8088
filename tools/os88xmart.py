#!/usr/bin/env python3
"""os88xmart.py - the Christmas Tree Decorator's art pipeline (XMASTREE).

Two halves, like tools/os88bpart.py:

  AUTHORING (run by hand; Pillow allowed, never run by make)
    gen      NAME BODY            compose the exact prompt and run the codex
                                  CLI's image generation in a scratch dir
    draft    ASSET [...]          master PNG -> exact-size INDEXED PNG source
                                  (colour + designed mono twin)
    preview  [ASSET ...]          contact sheets + row-mapped previews

  BUILD (stdlib only; this is what make runs)
    build    [--report FILE]      validate every committed source, emit the
                                  size report (and, once XMASTREE-SPEC pins
                                  them, the runtime records)
    selftest                      unit checks (rowmap, PNG round trip)

Sources live in apps/xmastree/art/:
  rooms/Rnn.png      448x336 indexed, the 16 EGA colours (index 13 unused)
  rooms/Rnn-m.png    448x336 indexed 2 colours (0 black, 1 white)
  trees/Tnn.png      WxH indexed, the 16 EGA colours, index 13 = key
  trees/Tnn-m.png    WxH indexed 3 colours (0 black, 1 white, 2 key)
  sprites/...        the same shape as trees
  MANIFEST.json      provenance (schema "xmart/1")
  draft.json         per-asset conversion overrides (crop, adjust, pairs)
  rooms.toml         room metadata (anchors, zones, glass, heat source)
  trees.toml         tree metadata (stand top, topper anchors)
"""

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ART = os.path.join(ROOT, 'apps', 'xmastree', 'art')
GEN = os.path.expanduser('~/Repos/xmastree-intake/gen')
REFS = os.path.join(GEN, 'refs')

# The fixed EGA palette in index order (tools/os88bbart.py:38-43).
EGA = [(0x00, 0x00, 0x00), (0x00, 0x00, 0xAA), (0x00, 0xAA, 0x00),
       (0x00, 0xAA, 0xAA), (0xAA, 0x00, 0x00), (0xAA, 0x00, 0xAA),
       (0xAA, 0x55, 0x00), (0xAA, 0xAA, 0xAA), (0x55, 0x55, 0x55),
       (0x55, 0x55, 0xFF), (0x55, 0xFF, 0x55), (0x55, 0xFF, 0xFF),
       (0xFF, 0x55, 0x55), (0xFF, 0x55, 0xFF), (0xFF, 0xFF, 0x55),
       (0xFF, 0xFF, 0xFF)]
KEY = 13
ROOM_W, ROOM_H = 448, 336
# Mono sources: index 0 black ink, 1 white paper, 2 key.
MONO_PAL = [(0, 0, 0), (255, 255, 255), (0xFF, 0x55, 0xFF)]
MONO_KEY = 2

# Row counts per display class (COMMON.md "Row map").
ROWS = {'vga': 336, 'ega': 245, 'herc': 217, 'cga': 140}


# ---------------------------------------------------------------- row map

def rowmap(rows, src=ROOM_H):
    """XMASTREE-SPEC 3.3, bit for bit: display row d shows logical row
        t = ((2d + 1) * (src/2)) // rows   (the row under d's centre)
        s = t if t and d have the same parity, else t + 1 (t - 1 at the end)
    Strictly increasing, s(d) == d (mod 2): 2x2 patterns survive."""
    half = src // 2
    out = []
    for d in range(rows):
        t = ((2 * d + 1) * half) // rows
        if (t ^ d) & 1:
            t = t + 1 if t < src - 1 else t - 1
        out.append(t)
    return out


def rowmap_check(rows, src=ROOM_H):
    m = rowmap(rows, src)
    assert len(m) == rows
    for d, s in enumerate(m):
        assert s % 2 == d % 2, (rows, d, s)
        assert 0 <= s < src, (rows, d, s)
        assert abs(s - (d + 0.5) * src / rows) <= 1.5, (rows, d, s)
        if d:
            assert s > m[d - 1], (rows, d, s)
    return m


# ---------------------------------------------------------------- PNG I/O
# stdlib only: indexed (colour type 3) and RGB/RGBA 8-bit, non-interlaced.

def _chunks(data):
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a PNG')
    p = 8
    while p < len(data):
        n, = struct.unpack('>I', data[p:p + 4])
        tag = data[p + 4:p + 8]
        body = data[p + 8:p + 8 + n]
        crc, = struct.unpack('>I', data[p + 8 + n:p + 12 + n])
        if zlib.crc32(tag + body) & 0xffffffff != crc:
            raise ValueError('PNG CRC error in %r' % tag)
        yield tag, body
        p += 12 + n


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _unfilter(raw, h, stride, bpp):
    out = []
    prev = bytearray(stride)
    p = 0
    for _ in range(h):
        f = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                c = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(a, prev[i], c)) & 255
        elif f != 0:
            raise ValueError('bad PNG filter %d' % f)
        out.append(bytes(line))
        prev = line
    return out


def read_indexed(path):
    """-> (w, h, palette[(r,g,b)], rows[bytes of indices])."""
    with open(path, 'rb') as f:
        data = f.read()
    ihdr = None
    pal = None
    idat = []
    for tag, body in _chunks(data):
        if tag == b'IHDR':
            ihdr = struct.unpack('>IIBBBBB', body)
        elif tag == b'PLTE':
            pal = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif tag == b'IDAT':
            idat.append(body)
    w, h, depth, ctype, _cm, _fm, inter = ihdr
    if ctype != 3:
        raise ValueError('%s: not an indexed PNG (colour type %d)' % (path, ctype))
    if inter:
        raise ValueError('%s: interlaced PNG' % path)
    if depth not in (1, 2, 4, 8):
        raise ValueError('%s: bit depth %d' % (path, depth))
    stride = (w * depth + 7) // 8
    lines = _unfilter(zlib.decompress(b''.join(idat)), h, stride, 1)
    rows = []
    per = 8 // depth
    mask = (1 << depth) - 1
    for ln in lines:
        if depth == 8:
            rows.append(ln[:w])
            continue
        r = bytearray(w)
        for x in range(w):
            b = ln[x // per]
            sh = 8 - depth * (x % per + 1)
            r[x] = (b >> sh) & mask
        rows.append(bytes(r))
    return w, h, pal, rows


def write_indexed(path, w, h, pal, rows, depth=None):
    """Deterministic indexed PNG (no time/text chunks, filter 0, zlib 9)."""
    if depth is None:
        n = len(pal)
        depth = 1 if n <= 2 else 2 if n <= 4 else 4 if n <= 16 else 8
    per = 8 // depth
    raw = bytearray()
    for r in rows:
        raw.append(0)
        if depth == 8:
            raw += bytes(r)
            continue
        line = bytearray((w * depth + 7) // 8)
        for x in range(w):
            line[x // per] |= (r[x] & ((1 << depth) - 1)) << (8 - depth * (x % per + 1))
        raw += line

    def chunk(tag, body):
        return (struct.pack('>I', len(body)) + tag + body +
                struct.pack('>I', zlib.crc32(tag + body) & 0xffffffff))
    out = b'\x89PNG\r\n\x1a\n'
    out += chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, depth, 3, 0, 0, 0))
    out += chunk(b'PLTE', b''.join(bytes(c) for c in pal))
    out += chunk(b'IDAT', zlib.compress(bytes(raw), 9))
    out += chunk(b'IEND', b'')
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(out)
    os.replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 16), b''):
            h.update(blk)
    return h.hexdigest()


# ---------------------------------------------------------------- gen

def parse_body(path):
    """A prompt body: 'key: value' header lines, '---', then the text."""
    with open(path) as f:
        text = f.read()
    head, _, body = text.partition('\n---\n')
    meta = {'ref': []}
    for ln in head.splitlines():
        if not ln.strip():
            continue
        k, _, v = ln.partition(':')
        k = k.strip()
        v = v.strip()
        if k == 'ref':
            name, _, why = v.partition('|')
            meta['ref'].append((name.strip(), why.strip()))
        else:
            meta[k] = v
    return meta, body.strip()


def compose_prompt(body_path):
    meta, body = parse_body(body_path)
    kind = meta.get('kind', 'sprite')
    with open(os.path.join(ART, 'prompts', 'preamble-%s.txt' % kind)) as f:
        pre = f.read().strip()
    lines = ['Use your built-in image generation tool (image_gen) to create ONE '
             'image and save it in the current directory as `out.png`. Do not '
             'write any code other than what is needed to save/copy the '
             'generated file here, and copy it UNCHANGED: do not resize, '
             'resample, recolour, remap or quantise it in any way (a later '
             'tool does the conversion). When done, print the file name and '
             'its pixel size.', '']
    if meta['ref']:
        lines.append('Attached reference images, in order:')
        for i, (name, why) in enumerate(meta['ref'], 1):
            lines.append('%d. %s' % (i, why))
        lines.append('')
    lines.append('Image to generate - %s:' % meta.get('canvas', 'square (1024x1024)'))
    lines.append('')
    if kind == 'room':
        lines += [pre, '', body]
    else:
        lines += [body, '', pre]
    return meta, '\n'.join(lines) + '\n'


def fetch_raw(d):
    """Copy the image generator's UNTOUCHED output into <run>/raw.png.
    codex sometimes 'helpfully' resamples and remaps out.png to the palette
    with ImageMagick; the master is the raw image in
    ~/.codex/generated_images/<session id>/, never out.png."""
    co = os.path.join(d, 'codex.out')
    if not os.path.exists(co):
        return None
    sid = None
    with open(co, errors='replace') as f:
        for ln in f:
            if ln.startswith('session id:'):
                sid = ln.split(':', 1)[1].strip()
                break
    gd = os.path.expanduser('~/.codex/generated_images/%s' % sid)
    if not sid or not os.path.isdir(gd):
        return None
    pngs = sorted(x for x in os.listdir(gd) if x.endswith('.png'))
    if not pngs:
        return None
    raw = os.path.join(d, 'raw.png')
    with open(os.path.join(gd, pngs[-1]), 'rb') as fi, open(raw, 'wb') as fo:
        fo.write(fi.read())
    with open(os.path.join(d, 'raw.txt'), 'w') as f:
        f.write('%s\n' % os.path.join(gd, pngs[-1]))
    return raw


def cmd_gen(a):
    meta, prompt = compose_prompt(a.body)
    d = os.path.join(GEN, a.name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'PROMPT.md'), 'w') as f:
        f.write(prompt)
    refs = []
    for name, _ in meta['ref']:
        src = os.path.join(REFS, name)
        dst = os.path.join(d, name)
        with open(src, 'rb') as fi, open(dst, 'wb') as fo:
            fo.write(fi.read())
        refs += ['-i', dst]
    if a.dry:
        print(prompt)
        return 0
    cmd = ['codex', 'exec', '--skip-git-repo-check', '--sandbox',
           'workspace-write', '-C', d] + refs
    with open(os.path.join(d, 'PROMPT.md')) as fi, \
            open(os.path.join(d, 'codex.out'), 'w') as fo:
        rc = subprocess.call(cmd, stdin=fi, stdout=fo, stderr=subprocess.STDOUT, cwd=d)
    out = fetch_raw(d) or os.path.join(d, 'out.png')
    ok = os.path.exists(out)
    print('%s: rc=%d out=%s' % (a.name, rc, out if ok else 'MISSING'))
    return 0 if ok else 1


# ---------------------------------------------------------------- draft
# Authoring only (numpy + Pillow).  Every decision is a pure function of the
# master bytes and draft.json, so a re-run is byte-identical.

DRAFT_JSON = os.path.join(ART, 'draft.json')

# Pairs that are always allowed as a 2x2 checker even past the contrast
# limit (warm wood, cream, sky, stone): hand-picked, by index.
PAIR_ALLOW = {(6, 14), (6, 4), (4, 12), (7, 15), (14, 15), (8, 7), (0, 8),
              (1, 9), (3, 11), (11, 15), (2, 10), (2, 0), (6, 7), (6, 8),
              (4, 6), (7, 14), (9, 15), (7, 11), (9, 7), (1, 0),
              (3, 7), (2, 3), (4, 0), (6, 0), (8, 9), (10, 14)}
PAIR_DE_MAX = 40.0          # pair_contrast() limit for an automatic pair


def _np():
    import numpy
    return numpy


def srgb_to_lin(c):
    np = _np()
    c = np.asarray(c, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_lab(lin):
    np = _np()
    m = np.array([[0.4124, 0.3576, 0.1805],
                  [0.2126, 0.7152, 0.0722],
                  [0.0193, 0.1192, 0.9505]])
    xyz = lin @ m.T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    e = 216 / 24389
    f = np.where(xyz > e, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    L = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def load_draft_cfg():
    if not os.path.exists(DRAFT_JSON):
        return {}
    with open(DRAFT_JSON) as f:
        return json.load(f)


class Quant:
    """The candidate set: 15 single colours + the sane 2x2 checker pairs."""

    def __init__(self, cfg):
        np = _np()
        self.np = np
        lin = srgb_to_lin(EGA)
        lab = lin_to_lab(lin)
        forbid = {tuple(sorted(p)) for p in cfg.get('forbid', [])}
        allow = {tuple(sorted(p)) for p in cfg.get('allow', [])} | \
            {tuple(sorted(p)) for p in PAIR_ALLOW}
        noc = set(cfg.get('no_colour', []))
        singles = [i for i in range(16) if i != KEY and i not in noc]
        cands = [(i, i) for i in singles]
        demax = cfg.get('pair_de_max', PAIR_DE_MAX)
        if not cfg.get('no_pairs'):
            for ii, i in enumerate(singles):
                for j in singles[ii + 1:]:
                    p = (i, j)
                    if p in forbid:
                        continue
                    d = self.pair_contrast(lab[i], lab[j])
                    if d <= demax or p in allow:
                        cands.append(p)
        if cfg.get('palette'):
            # an asset's colour PLAN: exactly these singles and pairs
            cands = []
            for e in cfg['palette']:
                e = tuple(sorted(e)) if len(e) == 2 else (e[0], e[0])
                if e not in cands:
                    cands.append(e)
        self.cands = cands
        mix = np.array([(lin[i] + lin[j]) / 2 for i, j in cands])
        self.clab = lin_to_lab(mix)
        self.contrast = np.array([self.pair_contrast(lab[i], lab[j])
                                  for i, j in cands])
        self.lab = lab
        self.lam = cfg.get('pair_penalty', 0.15)
        self.black_bias = cfg.get('black_bias', 0.7)
        self.single_bonus = cfg.get('single_bonus', 5.0)
        self.w_L = cfg.get('w_L', 1.3)
        self.w_gain = cfg.get('w_gain', 0.4)
        self.w_loss = cfg.get('w_loss', 2.0)
        self.w_H = cfg.get('w_H', 1.4)

    def add(self, pair):
        """Append a candidate (a relabel target outside the plan)."""
        np = self.np
        lin = srgb_to_lin(EGA)
        i, j = pair
        self.cands.append(pair)
        self.clab = np.vstack([self.clab, lin_to_lab(((lin[i] + lin[j]) / 2)[None])])
        self.contrast = np.append(self.contrast, self.pair_contrast(self.lab[i], self.lab[j]))

    @staticmethod
    def pair_contrast(p, q):
        """How visible a 2x2 checker of p and q is: luminance difference
        dominates (a yellow/white checker reads as cream, black/white as
        noise)."""
        dL = p[0] - q[0]
        dab = (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2
        return float((dL * dL + 0.12 * dab) ** 0.5)

    def dist(self, t, c):
        """Perceptual distance from target colour(s) t to candidate(s) c,
        both Lab.  Lightness and hue matter most; a candidate MORE saturated
        than the target is cheap (the generator paints muted, the EGA 16 are
        saturated), one LESS saturated is dear (a teal wall must not turn
        grey)."""
        np = self.np
        dL = t[..., 0] - c[..., 0]
        Ct = np.hypot(t[..., 1], t[..., 2])
        Cc = np.hypot(c[..., 1], c[..., 2])
        dC = Cc - Ct
        da = t[..., 1] - c[..., 1]
        db = t[..., 2] - c[..., 2]
        dH2 = np.maximum(da * da + db * db - dC * dC, 0)
        wC = np.where(dC >= 0, self.w_gain, self.w_loss)
        return np.sqrt((self.w_L * dL) ** 2 + (wC * dC) ** 2 + self.w_H ** 2 * dH2)

    def cost(self, meanlab):
        """meanlab (H,W,3) -> label (H,W) index into self.cands."""
        np = self.np
        d = self.dist(meanlab[..., None, :], self.clab[None, None])
        d = d + self.lam * self.contrast[None, None]
        single = np.array([i == j for i, j in self.cands])
        d = d - self.single_bonus * single[None, None]
        k0 = self.cands.index((0, 0)) if (0, 0) in self.cands else None
        if k0 is not None:
            d[..., k0] *= self.black_bias
        return np.argmin(d, axis=-1), d


def area_mean(lin, alpha, w, h, box):
    """Box-filter a linear-light RGB master (and its opacity) to w x h.
    Returns (mean_lin (h,w,3), coverage (h,w))."""
    np = _np()
    from PIL import Image
    x0, y0, x1, y1 = box

    def rs(a):
        im = Image.fromarray(a.astype(np.float32), mode='F')
        return np.asarray(im.resize((w, h), Image.BOX, box=(x0, y0, x1, y1)),
                          dtype=np.float64)
    cov = rs(alpha)
    ch = [rs(lin[..., c] * alpha) for c in range(3)]
    mean = np.stack(ch, axis=-1) / np.maximum(cov, 1e-6)[..., None]
    return mean, cov


def vote(src_idx, alpha, w, h, box, ks):
    """Fraction of each target pixel's source block nearest to EGA k."""
    np = _np()
    from PIL import Image
    x0, y0, x1, y1 = box
    out = []
    for k in ks:
        a = ((src_idx == k) & (alpha > 0.5)).astype(np.float32)
        im = Image.fromarray(a, mode='F')
        out.append(np.asarray(im.resize((w, h), Image.BOX, box=(x0, y0, x1, y1))))
    return np.stack(out, axis=-1)


def bilateral(lab, valid, cfg):
    """Edge-preserving smoothing of the downscaled Lab image, so a flat
    wall or a plank picks ONE label instead of flickering between two
    near-equal candidates; small high-contrast details are kept."""
    np = _np()
    r = cfg.get('bil_r', 2)
    ss = cfg.get('bil_space', 1.5)
    sr = cfg.get('bil_range', 10.0)
    it = cfg.get('bil_iter', 2)
    h, w, _ = lab.shape
    for _ in range(it):
        p = np.pad(lab, ((r, r), (r, r), (0, 0)), mode='edge')
        pv = np.pad(valid, r)
        acc = np.zeros_like(lab)
        wsum = np.zeros((h, w))
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                nb = p[r + dy:r + dy + h, r + dx:r + dx + w]
                v = pv[r + dy:r + dy + h, r + dx:r + dx + w]
                d2 = ((nb - lab) ** 2).sum(-1)
                wt = np.exp(-(dy * dy + dx * dx) / (2 * ss * ss) - d2 / (2 * sr * sr)) * v
                acc += nb * wt[..., None]
                wsum += wt
        lab = np.where(valid[..., None], acc / np.maximum(wsum, 1e-9)[..., None], lab)
    return lab


def quantise(master_rgb, alpha, w, h, box, cfg):
    """-> (labels (h,w) into q.cands, opaque (h,w) bool, q)."""
    np = _np()
    q = Quant(cfg)
    lin = srgb_to_lin(master_rgb)
    mean, cov = area_mean(lin, alpha, w, h, box)
    meanlab = lin_to_lab(np.clip(mean, 0, 1))
    meanlab = bilateral(meanlab, cov >= 0.5, cfg)
    labels, _ = q.cost(meanlab)
    # crisp areas: a source block that is mostly one EGA colour keeps it
    srclab = lin_to_lab(lin)
    singles = [i for i, j in q.cands if i == j]
    sl = q.lab[singles]
    # nearest single per source pixel (chunked to bound memory)
    H = srclab.shape[0]
    idx = np.empty(srclab.shape[:2], dtype=np.int16)
    for r0 in range(0, H, 128):
        blk = srclab[r0:r0 + 128]
        dd = np.linalg.norm(blk[..., None, :] - sl[None, None], axis=-1)
        best = np.argmin(dd, axis=-1)
        near = np.take_along_axis(dd, best[..., None], -1)[..., 0]
        best = np.array(singles)[best]
        best[near > cfg.get('vote_de', 14.0)] = -1
        idx[r0:r0 + 128] = best
    fr = vote(idx, alpha, w, h, box, singles)
    covs = np.maximum(cov, 1e-6)[..., None]
    fr = fr / covs
    bi = np.argmax(fr, axis=-1)
    bf = np.take_along_axis(fr, bi[..., None], -1)[..., 0]
    keep = bf >= cfg.get('vote_min', 0.62)
    vd = np.linalg.norm(meanlab - q.lab[np.array(singles)[bi]], axis=-1)
    keep &= vd < cfg.get('vote_mean_de', 12.0)
    single_lab = np.array([q.cands.index((s, s)) for s in singles])
    labels = np.where(keep, single_lab[bi], labels)
    opaque = cov >= cfg.get('alpha_min', 0.5)
    # art-direction relabels: {"from": [i(,j)], "to": [i(,j)], "Lmin": .., "Lmax": ..}
    for r in cfg.get('relabel', []):
        fr = tuple(sorted(r['from'])) if len(r['from']) == 2 else (r['from'][0],) * 2
        to = tuple(sorted(r['to'])) if len(r['to']) == 2 else (r['to'][0],) * 2
        if fr not in q.cands:
            continue
        if to not in q.cands:
            q.add(to)
        L = meanlab[..., 0]
        m = (labels == q.cands.index(fr)) & (L >= r.get('Lmin', -1)) & (L < r.get('Lmax', 101))
        if 'box' in r:
            sx, sy = _xy_scale(cfg)
            bx0, bx1 = (int(round(v * sx)) for v in (r['box'][0], r['box'][2]))
            by0, by1 = (int(round(v * sy)) for v in (r['box'][1], r['box'][3]))
            bm = np.zeros_like(m)
            bm[by0:by1, bx0:bx1] = True
            m &= bm
        if r.get('region') == 'wall':
            # the wall band: above the skirting, outside every glass opening
            # (grown by 3 px so a window's own reveal keeps its colour)
            rm = cfg['_meta']
            sx, sy = _xy_scale(cfg)
            bm = np.zeros_like(m)
            bm[:int(rm['skirting_y'] * sy), :] = True
            for gx, gy, gw, gh in rm.get('glass', []):
                gx, gw = int(round(gx * sx)), int(round(gw * sx))
                gy, gh = int(round(gy * sy)), int(round(gh * sy))
                g3 = max(1, int(round(3 * min(sx, sy))))
                bm[max(0, gy - g3):gy + gh + g3, max(0, gx - g3):gx + gw + g3] = False
            m &= bm
        labels = np.where(m, q.cands.index(to), labels)
    return labels, opaque, q


def _xy_scale(cfg):
    sc = cfg.get('_scale', 1.0)
    return tuple(sc) if isinstance(sc, (tuple, list)) else (sc, sc)


def despeckle(labels, opaque, q, cfg):
    np = _np()
    h, w = labels.shape
    thr = cfg.get('despeckle_de', 22.0)
    out = labels.copy()
    pad = np.pad(labels, 1, mode='edge')
    padop = np.pad(opaque, 1, mode='constant', constant_values=False)
    for y in range(h):
        for x in range(w):
            if not opaque[y, x]:
                continue
            me = labels[y, x]
            nb = [pad[y + dy, x + dx] for dy in (0, 1, 2) for dx in (0, 1, 2)
                  if (dy, dx) != (1, 1) and padop[y + dy, x + dx]]
            if not nb or me in nb:
                continue
            vals, cnt = np.unique(nb, return_counts=True)
            rep = vals[np.argmax(cnt)]
            if np.linalg.norm(q.clab[me] - q.clab[rep]) < thr:
                out[y, x] = rep
    return out


def smooth(labels, opaque, q, cfg):
    """Mode filter with a contrast guard: a pixel takes its 3x3 majority
    label when that majority holds >= 5 of 9 and the two colours are close
    (so texture noise inside a plank goes, a black seam or a 1-px mullion
    stays)."""
    np = _np()
    passes = cfg.get('smooth', 2)
    thr = cfg.get('smooth_de', 30.0)
    h, w = labels.shape
    for _ in range(passes):
        p = np.pad(labels, 1, mode='edge')
        S = np.stack([p[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3)])
        cnt = (S[:, None] == S[None, :]).sum(axis=1)       # (9,h,w)
        k = np.argmax(cnt, axis=0)
        maj = np.take_along_axis(S, k[None], 0)[0]
        mc = np.take_along_axis(cnt, k[None], 0)[0]
        de = np.linalg.norm(q.clab[labels] - q.clab[maj], axis=-1)
        take = opaque & (maj != labels) & (mc >= 5) & (de < thr)
        labels = np.where(take, maj, labels)
    return labels


def flatten(labels, q, f):
    """Large-window majority filter inside f['box'] (x0,y0,x1,y1): a
    blotchy wall or floor (generator texture sitting on a decision
    boundary) becomes one or two calm areas.  Only labels within f['de']
    (Lab) of the window majority are replaced, so seams and trim stay.
    Repeated f.get('iter', 2) times with window f.get('size', 9)."""
    np = _np()
    x0, y0, x1, y1 = f['box']
    r = f.get('size', 9) // 2
    sub = labels[y0:y1, x0:x1].copy()
    h, w = sub.shape
    for _ in range(f.get('iter', 2)):
        present = np.unique(sub)
        best = np.zeros((h, w), dtype=np.int64)
        bestc = np.full((h, w), -1.0)
        for k in present:
            m = (sub == k).astype(np.float64)
            ii = np.pad(m, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
            ya = np.clip(np.arange(h) - r, 0, h)
            yb = np.clip(np.arange(h) + r + 1, 0, h)
            xa = np.clip(np.arange(w) - r, 0, w)
            xb = np.clip(np.arange(w) + r + 1, 0, w)
            c = (ii[yb][:, xb] - ii[ya][:, xb] - ii[yb][:, xa] + ii[ya][:, xa])
            up = c > bestc
            best = np.where(up, k, best)
            bestc = np.where(up, c, bestc)
        de = np.linalg.norm(q.clab[sub] - q.clab[best], axis=-1)
        sub = np.where(de < f.get('de', 30.0), best, sub)
    out = labels.copy()
    out[y0:y1, x0:x1] = sub
    return out


def clean_alpha(opaque):
    """Drop lone opaque pixels and fill lone holes (hard 1-bit edges)."""
    np = _np()
    op = opaque.copy()
    p = np.pad(op, 1)
    n = sum(p[1 + dy:1 + dy + op.shape[0], 1 + dx:1 + dx + op.shape[1]]
            for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0))
    op[(op) & (n <= 1)] = False
    op[(~op) & (n >= 7)] = True
    return op


def render_labels(labels, opaque, q):
    """Labels -> EGA index rows (pairs as a globally phased 2x2 checker,
    darker half on the even phase)."""
    np = _np()
    h, w = labels.shape
    L = q.lab[:, 0]
    a = np.array([i if L[i] <= L[j] else j for i, j in q.cands])
    b = np.array([j if L[i] <= L[j] else i for i, j in q.cands])
    yy, xx = np.mgrid[0:h, 0:w]
    even = ((xx + yy) & 1) == 0
    idx = np.where(even, a[labels], b[labels])
    idx = np.where(opaque, idx, KEY)
    return idx.astype(np.uint8)


def keep_thin_rows(pat, lev, opaque, minrun=6):
    """A horizontal line 1-2 rows thick (skirting, sill, mullion, an
    outline) vanishes on a display whose row map skips both rows: CGA's 140
    rows step 2-3 logical rows, Hercules' 217 step 1-2.  Every such run of
    solid black (pat 0) or solid white (level 4) at least minrun wide is
    grown by one row toward a row each map shows, until both show it."""
    np = _np()
    h, w = pat.shape
    shown = [set(rowmap(ROWS[k])) for k in ('herc', 'cga')]
    out = pat.copy()
    solid = [(pat == 0) & opaque, (lev == 4) & (pat == 1) & opaque]
    val = [0, 1]
    for m, v in zip(solid, val):
        for y in range(h):
            for t in (1, 2):
                if y + t > h:
                    continue
                band = np.ones(w, dtype=bool)
                for k in range(t):
                    band &= m[y + k]
                if y > 0:
                    band &= ~m[y - 1]
                if y + t < h:
                    band &= ~m[y + t]
                if not band.any():
                    continue
                rows = set(range(y, y + t))
                x = 0
                while x < w:
                    if not band[x]:
                        x += 1
                        continue
                    x0 = x
                    while x < w and band[x]:
                        x += 1
                    if x - x0 < minrun:
                        continue
                    for S in shown:
                        if rows & S:
                            continue
                        for r in (y - 1, y + t, y - 2, y + t + 1):
                            if 0 <= r < h and r in S:
                                lo, hi = min(r, y), max(r, y + t - 1)
                                for rr in range(lo, hi + 1):
                                    out[rr, x0:x] = np.where(opaque[rr, x0:x], v, out[rr, x0:x])
                                    rows.add(rr)
                                break
    return out


MONO_PLAN = {
    # rooms: light walls white, mid surfaces a LIGHT texture, darks 50%
    'room': [[14, 0], [40, 2], [80, 3], [101, 4]],
    # trees: black shadow, 50% body, white lit tips
    'tree': [[50, 0], [76, 2], [101, 4]],
    # sprites: black outline (the ring), mostly white with a little pattern
    # decorations: a 1-bit ICON - black outline, white body, a 50% body
    # only for mid-dark colours (a red bauble, a wreath), black line work
    # between colour regions; no 25%/75% texture
    'sprite': [[22, 0], [42, 2], [101, 4]],
}


def mono_twin(labels, opaque, q, cfg):
    """A DESIGNED 1bpp twin: per-region luminance level -> a 2x2 pattern
    (white / 75 / 50 / 25 / black), black outlines where two regions of
    clearly different colour would otherwise share a pattern."""
    np = _np()
    h, w = labels.shape
    Lc = q.clab[:, 0]
    if 'mono_cuts' in cfg:
        lev = np.searchsorted(np.array(cfg['mono_cuts']), Lc[labels])
    else:
        # the tonal PLAN: [[L* upper bound, level], ...] (level 0 black,
        # 1 25% white, 2 50%, 3 75% white = a light texture, 4 white)
        plan = cfg.get('mono_plan', MONO_PLAN['room'])
        lev = np.full(labels.shape, plan[-1][1], dtype=np.int64)
        for Lmax, lv in reversed(plan):
            lev = np.where(Lc[labels] < Lmax, lv, lev)
    # explicit per-candidate levels: {"i,j": level}
    for key, lv in cfg.get('mono_map', {}).items():
        ij = tuple(sorted(int(v) for v in key.split(',')))
        if len(ij) == 1:
            ij = (ij[0], ij[0])
        if ij in q.cands:
            lev = np.where(labels == q.cands.index(ij), lv, lev)
    # force pure black / white singles
    if (0, 0) in q.cands:
        lev = np.where(labels == q.cands.index((0, 0)), 0, lev)
    if (15, 15) in q.cands and not cfg.get('mono_keep_white_level'):
        lev = np.where(labels == q.cands.index((15, 15)), 4, lev)
    # window glass: a light pattern, the view as black line work
    gl = cfg.get('_glass')
    if gl is not None:
        Lp = Lc[labels]
        glev = np.where(Lp >= 62, 3, np.where(Lp >= 30, 2, 0))
        lev = np.where(gl, glev, lev)
    edge_de = cfg.get('mono_edge_de', 30.0)
    edge = np.zeros((h, w), dtype=bool)
    if edge_de > 0:
        for dy, dx in ((0, 1), (1, 0)):
            A = labels[:h - dy, :w - dx]
            B = labels[dy:, dx:]
            la = lev[:h - dy, :w - dx]
            lb = lev[dy:, dx:]
            oa = opaque[:h - dy, :w - dx] & opaque[dy:, dx:]
            de = np.linalg.norm(q.clab[A] - q.clab[B], axis=-1)
            tol = cfg.get('mono_edge_lev', 0)
            if gl is not None:          # skyline as line work inside glass
                tol = np.where(gl[:h - dy, :w - dx], 1, tol)
            hit = oa & (A != B) & (np.abs(la - lb) <= tol) & (de > edge_de)
            darkA = Lc[A] <= Lc[B]
            ea = hit & darkA
            eb = hit & ~darkA
            edge[:h - dy, :w - dx] |= ea
            edge[dy:, dx:] |= eb
    # sprite silhouettes: the boundary ring becomes black where the inside
    # is light (so the shape reads on a white wall)
    if cfg.get('mono_outline', True) and not opaque.all():
        p = np.pad(opaque, 1)
        ring = opaque & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
        edge |= ring
    yy, xx = np.mgrid[0:h, 0:w]
    ex, ey = (xx & 1) == 0, (yy & 1) == 0
    pat = np.empty((h, w), dtype=np.uint8)
    # 1 = white paper, 0 = black ink
    pat[:] = 1
    pat = np.where(lev == 0, 0, pat)
    pat = np.where(lev == 1, (ex & ey).astype(np.uint8), pat)            # 25% white
    pat = np.where(lev == 2, (((xx + yy) & 1) == 1).astype(np.uint8), pat)  # 50%
    pat = np.where(lev == 3, (~(ex & ey)).astype(np.uint8), pat)         # 75% white
    pat = np.where(edge & (lev >= 1), 0, pat)
    if cfg.get('mono_thin', True):
        pat = keep_thin_rows(pat, lev, opaque)
    if cfg.get('mono_outline', True) and not opaque.all():
        # the silhouette ring stays black whatever a thin row grew into it
        p = np.pad(opaque, 1)
        ring = opaque & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
        pat = np.where(ring, 0, pat)
    pat = np.where(opaque, pat, MONO_KEY)
    if cfg.get('mono_halo', not opaque.all()):
        # a 1-px WHITE keyline outside the silhouette (not below it: the
        # pivot row stands on the floor) so a mono sprite reads over any
        # pattern; the runtime 1bpp mask covers it, the colour twin has none
        p = np.pad(opaque, 1)
        near = (p[:-2, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] |
                p[:-2, :-2] | p[:-2, 2:])
        halo = ~opaque & near
        pat = np.where(halo, 1, pat)
    return pat.astype(np.uint8), lev


def load_master(path, cfg):
    np = _np()
    from PIL import Image, ImageEnhance
    im = Image.open(path).convert('RGB')
    adj = cfg.get('adjust', {})
    if 'brightness' in adj:
        im = ImageEnhance.Brightness(im).enhance(adj['brightness'])
    if 'contrast' in adj:
        im = ImageEnhance.Contrast(im).enhance(adj['contrast'])
    if 'saturation' in adj:
        im = ImageEnhance.Color(im).enhance(adj['saturation'])
    return np.asarray(im, dtype=np.float64)


def key_alpha(rgb, cfg):
    """Opacity at master resolution: 0 on the FF55FF key and its fringe."""
    np = _np()
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    tol = cfg.get('key_tol', 90.0)
    d = np.sqrt((r - 255) ** 2 + (g - 85) ** 2 * 1.0 + (b - 255) ** 2)
    # magenta-dominant fringe: R and B both well above G
    fringe = (r - g > cfg.get('fringe', 70)) & (b - g > cfg.get('fringe', 70)) & \
        (np.abs(r - b) < 60)
    a = ~((d < tol) | fringe)
    # drop speckle: keep only opaque pixels with >=3 opaque 4-neighbours
    from PIL import Image, ImageFilter
    im = Image.fromarray((a * 255).astype(np.uint8))
    im = im.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    return (np.asarray(im) > 127).astype(np.float64)


def frames_of(alpha, n):
    """Split a horizontal strip into n frames at the widest key gaps."""
    np = _np()
    col = alpha.sum(axis=0) > 0
    runs = []
    x = 0
    W = len(col)
    while x < W:
        if col[x]:
            s = x
            while x < W and col[x]:
                x += 1
            runs.append([s, x])
        else:
            x += 1
    # merge runs separated by small gaps until n remain
    while len(runs) > n:
        gaps = [runs[i + 1][0] - runs[i][1] for i in range(len(runs) - 1)]
        i = int(np.argmin(gaps))
        runs[i][1] = runs[i + 1][1]
        del runs[i + 1]
    return runs


def bbox(alpha):
    np = _np()
    ys, xs = np.nonzero(alpha > 0.5)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def ceil8(v):
    return (v + 7) // 8 * 8


def write_pair(base, idx, mono):
    np = _np()
    h, w = idx.shape
    write_indexed(base + '.png', w, h, EGA, [bytes(r) for r in idx.astype(np.uint8)])
    keyed = (mono == MONO_KEY).any()
    pal = MONO_PAL if keyed else MONO_PAL[:2]
    write_indexed(base + '-m.png', w, h, pal, [bytes(r) for r in mono.astype(np.uint8)])


ROOM_DEFAULTS = {'bil_range': 14.0, 'bil_iter': 3}


def with_defaults(cfg, defaults):
    out = dict(defaults)
    out.update(cfg)
    out['adjust'] = dict(defaults.get('adjust', {}), **cfg.get('adjust', {}))
    return out


def draft_room(aid, cfg, master):
    np = _np()
    cfg = with_defaults(cfg, ROOM_DEFAULTS)
    rgb = load_master(master, cfg)
    H, W = rgb.shape[:2]
    box = cfg.get('crop')
    if not box:
        cw = H * 4 // 3
        x0 = (W - cw) // 2
        box = [x0, 0, x0 + cw, H]
    alpha = np.ones((H, W))
    meta = load_toml(os.path.join(ART, 'rooms.toml')).get(aid, {})
    cfg = dict(cfg, _meta=meta)
    labels, opaque, q = quantise(rgb, alpha, ROOM_W, ROOM_H, box, cfg)
    if meta.get('glass'):
        idx0 = render_labels(labels, opaque, q)
        gx, gy, gwb, gh, gm = glass_mask([bytes(r) for r in idx0], meta)
        g = np.zeros((ROOM_H, ROOM_W), dtype=bool)
        bits = np.unpackbits(np.frombuffer(gm, dtype=np.uint8)).reshape(gh, gwb * 8)
        w = min(gwb * 8, ROOM_W - gx)
        g[gy:gy + gh, gx:gx + w] = bits[:, :w].astype(bool)
        cfg = dict(cfg, _glass=g)
    labels = despeckle(labels, opaque, q, cfg)
    labels = smooth(labels, opaque, q, cfg)
    for f in cfg.get('flatten', []):
        labels = flatten(labels, q, f)
    idx = render_labels(labels, opaque, q)
    mono, _ = mono_twin(labels, opaque, q, cfg)
    if cfg.get('brick'):
        idx, mono = brick_wall(idx, mono, meta, cfg['brick'])
    out = os.path.join(ART, 'rooms', aid)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_pair(out, idx, mono)
    return {'crop': list(map(int, box)), 'size': [ROOM_W, ROOM_H]}


def brick_wall(idx, mono, meta, b):
    """Redraw a brick wall as bricks (art direction: the generator's
    bricks blur into flat red at 448 x 336).  Inside the wall band (above
    the skirting, outside the glass openings and `keep` boxes) every pixel
    whose colour is in `from` - or black with such a pixel within 2 px -
    becomes a running bond: `h` x `w` bricks, `mortar`-px black joints,
    the brick body a checker of `body`.  The mono twin gets white bricks
    with the same black joints."""
    np = _np()
    h, w = idx.shape
    src = set(b['from'])
    band = np.zeros((h, w), dtype=bool)
    band[b.get('top', 0):meta['skirting_y'], :] = True
    for gx, gy, gw, gh in meta.get('glass', []):
        band[max(0, gy - 3):gy + gh + 3, max(0, gx - 3):gx + gw + 3] = False
    for x0, y0, x1, y1 in b.get('keep', []):
        band[y0:y1, x0:x1] = False
    red = np.isin(idx, list(src - {0}))
    near = red.copy()
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            near |= np.roll(np.roll(red, dy, 0), dx, 1)
    m = band & (red | ((idx == 0) & near))
    yy, xx = np.mgrid[0:h, 0:w]
    bh, bw, mt = b.get('h', 8), b.get('w', 16), b.get('mortar', 2)
    off = ((yy // bh) % 2) * (bw // 2)
    joint = ((yy % bh) < mt) | (((xx + off) % bw) < mt)
    c0, c1 = b.get('body', [4, 6])
    body = np.where(((xx + yy) & 1) == 0, c0, c1)
    idx = np.where(m, np.where(joint, 0, body), idx).astype(np.uint8)
    mono = np.where(m, np.where(joint, 0, 1), mono).astype(np.uint8)
    return idx, mono


def draft_sprite(aid, cfg, master, folder, cga=False):
    """Trees and sprites: key, size, hard edge, width a multiple of 8,
    bottom-centre pivot.  A strip ('frames': n) becomes n frames on one
    shared canvas, stacked vertically in the source PNG."""
    np = _np()
    rgb = load_master(master, cfg)
    alpha = key_alpha(rgb, cfg)
    if cfg.get('crop'):
        x0, y0, x1, y1 = cfg['crop']
        m = np.zeros_like(alpha)
        m[y0:y1, x0:x1] = 1
        alpha = alpha * m
    nfr = cfg.get('frames', 1)
    if nfr > 1:
        runs = frames_of(alpha, nfr)
        boxes = []
        for s, e in runs:
            sub = np.zeros_like(alpha)
            sub[:, s:e] = alpha[:, s:e]
            boxes.append(bbox(sub))
    else:
        boxes = [bbox(alpha)]
    # one scale for every frame: from the tallest frame's content height
    ch = max(b[3] - b[1] for b in boxes)
    cw = max(b[2] - b[0] for b in boxes)
    th = cfg['height']
    scale = th / ch
    tw = int(round(cw * scale))
    sx = scale
    if 'width' in cfg:          # an explicit content width stretches x only
        tw = cfg['width']
        sx = tw / cw
    W = ceil8(tw + 2)          # room for the mono halo at both sides
    frames_idx = []
    frames_mono = []
    Wo, tho = W, th
    if cga:
        # the colour-CGA form: the same box at x * 5/7, y * 25/42, its
        # own four-colour plan (XMASTREE-SPEC 14.2)
        Wo, tho = cga_w(W), cga_h(th)
        cfg = cga_cfg(cfg)
    for (x0, y0, x1, y1) in boxes:
        # bottom-centre pivot: content bottom at the canvas bottom, centred
        cx = (x0 + x1) / 2.0
        sw = W / sx
        sh = th / scale
        box = [cx - sw / 2, y1 - sh, cx + sw / 2, y1]
        # pad the master so the box may extend past it (key outside)
        P = int(max(0, -box[0], -box[1], box[2] - rgb.shape[1], box[3] - rgb.shape[0])) + 2
        prgb = np.pad(rgb, ((P, P), (P, P), (0, 0)), mode='edge')
        palpha = np.pad(alpha, P)
        box = [box[0] + P, box[1] + P, box[2] + P, box[3] + P]
        labels, opaque, q = quantise(prgb, palpha, Wo, tho, box, cfg)
        opaque = clean_alpha(opaque)
        labels = despeckle(labels, opaque, q, cfg)
        labels = smooth(labels, opaque, q, dict(cfg, smooth=cfg.get('smooth', 1)))
        idx = render_labels(labels, opaque, q)
        if folder == 'sprites' and not cfg.get('holes'):
            idx = fill_pinholes(idx, KEY)
        if cga:
            frames_idx.append(idx)
            frames_mono.append(idx)
            continue
        mono, _ = mono_twin(labels, opaque, q, dict({'mono_plan': MONO_PLAN[
            'tree' if folder == 'trees' else 'sprite']}, **cfg))
        mono = np.where((mono == MONO_KEY) & (idx != KEY), 1, mono)  # a filled pinhole
        frames_idx.append(idx)
        frames_mono.append(mono)
    fl = cfg.get('flicker')
    if fl:
        # a second frame: every flame pixel (colours `colours`, above row
        # `rows`) also drawn one row higher - the flame stretches and
        # shrinks back; no pixel is uncovered
        cols = set(fl['colours'])
        f0, m0 = frames_idx[0], frames_mono[0]
        f1, m1 = f0.copy(), m0.copy()
        for y in range(1, fl['rows']):
            for x in range(f0.shape[1]):
                if f0[y, x] in cols:
                    f1[y - 1, x] = f0[y, x]
                    m1[y - 1, x] = m0[y, x]
        frames_idx.append(f1)
        frames_mono.append(m1)
        nfr += 1
    idx = np.concatenate(frames_idx, axis=0)
    mono = np.concatenate(frames_mono, axis=0)
    if cga:
        out = os.path.join(CGA_DIR, aid)
        os.makedirs(CGA_DIR, exist_ok=True)
        h_, w_ = idx.shape
        write_indexed(out + '.png', w_, h_, EGA, [bytes(r) for r in idx.astype(np.uint8)])
        return {'size': [Wo, tho], 'frames': nfr}
    out = os.path.join(ART, folder, aid)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_pair(out, idx, mono)
    return {'size': [W, th], 'frames': nfr, 'scale': round(scale, 5),
            'boxes': [list(map(int, b)) for b in boxes]}


# Procedural stamps: tiny effect sprites drawn as pixel art in code (a
# generator adds nothing at 4-8 px).  Each is a list of frames; a frame is
# rows of characters: '.' key, 'D' dark, 'L' light, 'W' white, 'K' black,
# 'G' wire green.  Colour comes from a scheme (D, L); mono from the same
# drawing: K/D -> black, L/W -> white, with the sprite plan's black ring.
PROC = {
    # a tinsel tuft, stamped along a drape path
    'tinsel': {'scheme': (6, 14), 'frames': [[
        '..L.W.L.',
        '.LDLLDL.',
        'LDLWLDLD',
        '.DLDLDL.',
        '..D.L.D.']]},
    # a round bead with a highlight
    'bead': {'scheme': (4, 12), 'frames': [[
        '.LL.....',
        'LWLD....',
        'LLDD....',
        '.DD.....']]},
    # a light bulb on its wire: frame 0 dim, frame 1 lit (a glow ring)
    'bulb': {'scheme': (4, 12), 'frames': [[
        '........',
        '...K....',
        '..GKG...',
        '..DDD...',
        '..DDD...',
        '..DDD...',
        '...D....',
        '........'], [
        '........',
        '...K....',
        '.LGKGL..',
        '.LLWLL..',
        '.LWWWL..',
        '.LLWLL..',
        '..LLL...',
        '...L....']]},
    # one snowflake dot (glass only)
    'snowdot': {'scheme': (15, 15), 'frames': [[
        '.W......',
        'WWW.....',
        '.W......']]},
}


# Palette icons for the stamped path defs (SPEC 4.3 icons): their own
# sprite is one path stamp, not a picture of the item, so the toolbox cell
# shows a short swag built from the SAME stamps along a parabola.  40 x 30,
# inside the 48 x 40 icon limit and the ~40 x 32 cell.  Extra characters:
# per-bulb schemes for the light string (r/R red, y/Y warm white, g/H green,
# b/B blue: dim body, lit body).
ICON_SWAG_W, ICON_SWAG_H = 40, 30


def _swag(stamp, step, dy, wire=None, hang=None, sag=14, top=6, W=None, H=None):
    """A swag: `stamp` (rows) placed every `step` px of ARC LENGTH along a
    parabola between the cell's top corners (so the steep ends are as full
    as the middle); `wire` draws a 1-px line first; `hang` is a list of
    (stamp, x) hung below the curve."""
    W, H = W or ICON_SWAG_W, H or ICON_SWAG_H
    g = [['.'] * W for _ in range(H)]
    half = (W - 1) / 2.0

    def cyf(x):
        t = (x - half) / half
        return top + sag * (1 - t * t)

    def put(rows, x0, y0):
        for yy, r in enumerate(rows):
            for xx, c in enumerate(r):
                if c != '.' and 0 <= y0 + yy < H and 0 <= x0 + xx < W:
                    g[y0 + yy][x0 + xx] = c
    if wire:
        prev = None
        for x in range(W):
            y = int(round(cyf(x)))
            lo, hi = (y, y) if prev is None else (min(y, prev), max(y, prev))
            for yy in range(lo, hi + 1):
                g[yy][x] = wire
            prev = y
    if stamp:
        sw = len(stamp[0])
        xs, last, x = [], None, 0.0
        while x <= W - sw:
            p = (x, cyf(x + sw / 2.0))
            if last is None or ((p[0] - last[0]) ** 2 + (p[1] - last[1]) ** 2) ** 0.5 >= step:
                xs.append(p)
                last = p
            x += 0.25
        if xs[-1][0] < W - sw:
            xs.append((W - sw, cyf(W - sw / 2.0)))
        for px_, py_ in xs:
            put(stamp, int(round(px_)), int(round(py_)) + dy)
    for rows, x in hang or []:
        put(rows, x - len(rows[0]) // 2, int(round(cyf(x))) + 1)
    return [''.join(r) for r in g]


_BULB_ICON = ['.KK.', 'GKKG', 'LWLL', 'LWLL', 'LLLL', '.LL.']
_BULB_CGA = ['.K.', 'LLL', 'LLL', '.L.']
_TINSEL_ICON = ['.L.W.L.', 'LDLLDLD', 'DLWLDLD', '.DLDLD.']
_BEAD_ICON = ['LL.', 'WLD', 'LDD']


def _bulbs(shape, chars, xs):
    return [([r.replace('L', c) for r in shape], x) for c, x in zip(chars, xs)]


CW, CH = 32, 18                 # cga_w(40), cga_h(30)
PROC_ICONS = {
    'icon-tinsel': {'scheme': (6, 14), 'ring': True, 'frames': [
        _swag(_TINSEL_ICON, 3, -2)],
        'cga': [_swag(['LDL', 'DLD', 'LDL'], 2, -1, W=CW, H=CH, sag=8, top=3)]},
    'icon-beads': {'scheme': (4, 12), 'ring': True, 'frames': [
        _swag(_BEAD_ICON, 4, -1)],
        'cga': [_swag(['LL', 'LD'], 3, -1, W=CW, H=CH, sag=8, top=3)]},
    # red, warm white, green, blue, as the string's four schemes; on the
    # four-colour CGA blue has no colour, so red, yellow, green, red
    'icon-lights': {'scheme': (4, 12), 'ring': True,
                    'cmap': {'R': (12, 1), 'Y': (14, 1), 'H': (10, 1), 'B': (9, 1)},
                    'frames': [_swag(None, 0, 0, wire='G', sag=10, top=3, hang=
                                     _bulbs(_BULB_ICON, 'RYHB', (6, 15, 24, 33)))],
                    'cga': [_swag(None, 0, 0, wire='G', W=CW, H=CH, sag=6, top=2, hang=
                                  _bulbs(_BULB_CGA, 'RYHR', (5, 12, 19, 26)))]},
}
def _fit_icons():
    """Trim each icon to its last drawn row (the bottom row must stand) and
    fit its drawn CGA form to cga_h of that height: its own empty bottom
    rows trimmed, then key rows added (or rows taken) at the TOP."""
    for spec in PROC_ICONS.values():
        fr = spec['frames'][0]
        while fr and set(fr[-1]) == {'.'}:
            fr.pop()
        g = spec['cga'][0]
        while g and set(g[-1]) == {'.'}:
            g.pop()
        want = cga_h(len(fr))
        if len(g) > want:
            del g[:len(g) - want]
        while len(g) < want:
            g.insert(0, '.' * len(g[0]))


PROC.update(PROC_ICONS)


def draw_proc(name):
    """-> (colour rows, mono rows) for every frame, stacked."""
    spec = PROC[name]
    dk, lt = spec['scheme']
    cmap = {'.': KEY, 'D': dk, 'L': lt, 'W': 15, 'K': 0, 'G': 2}
    mmap = {'.': MONO_KEY, 'D': 0, 'L': 1, 'W': 1, 'K': 0, 'G': 0}
    for ch, (cv, mv) in spec.get('cmap', {}).items():
        cmap[ch], mmap[ch] = cv, mv
    crow, mrow = [], []
    for fr in spec['frames']:
        crow += [bytes(cmap[c] for c in r) for r in fr]
        h = len(fr)
        w = len(fr[0])
        op = [[c != '.' for c in r] for r in fr]
        for y, r in enumerate(fr):
            out = []
            for x, c in enumerate(r):
                v = mmap[c]
                if c != '.':
                    edge = any(not (0 <= y + dy < h and 0 <= x + dx < w and op[y + dy][x + dx])
                               for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                    if edge and v == 1 and (name in ('bulb', 'bead', 'snowdot') or spec.get('ring')):
                        v = 0
                out.append(v)
            mrow.append(bytes(out))
    return crow, mrow


def cmd_proc(a):
    man = load_manifest()
    for name in a.ids or sorted(PROC):
        crow, mrow = draw_proc(name)
        w, h = len(crow[0]), len(crow)
        base = os.path.join(ART, 'sprites', name)
        write_indexed(base + '.png', w, h, EGA, crow)
        write_indexed(base + '-m.png', w, h, MONO_PAL, mrow)
        rec = man['assets'].setdefault(name, {})
        rec.clear()
        rec.update({'generator': 'procedural (os88xmart.py PROC[%r])' % name,
                    'size': [w, len(PROC[name]['frames'][0])],
                    'frames': len(PROC[name]['frames']),
                    'source': os.path.relpath(base + '.png', ART),
                    'source_sha256': sha256_file(base + '.png'),
                    'mono': os.path.relpath(base + '-m.png', ART),
                    'mono_sha256': sha256_file(base + '-m.png')})
        print('%s: %dx%d' % (name, w, h))
    save_manifest(man)
    return 0


def master_path(cfg):
    d = os.path.join(GEN, cfg['master'])
    raw = os.path.join(d, 'raw.png')
    if not os.path.exists(raw):
        fetch_raw(d)
    return raw if os.path.exists(raw) else os.path.join(d, 'out.png')


def asset_folder(aid):
    if aid[0] == 'R' and aid[1:].isdigit():
        return 'rooms'
    if aid[0] == 'T' and aid[1:].isdigit():
        return 'trees'
    return 'sprites'


def commit_master(aid, mp):
    """The committed copy of a 1536x1024 generator master: palette-
    quantised to 256 colours (the original is ~2 MB; its SHA-256 is in the
    manifest and the original stays in the generation scratch)."""
    from PIL import Image
    out = os.path.join(ART, 'masters', aid + '.png')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im = Image.open(mp).convert('RGB')
    for n in (256, 128, 64, 32):        # the first under 500 KB
        q = im.quantize(n, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        q.save(out, optimize=True)
        if os.path.getsize(out) <= 500 * 1024:
            break
    return os.path.relpath(out, ART), sha256_file(out)


def cmd_draft(a):
    allcfg = load_draft_cfg()
    ids = a.ids or sorted(allcfg)
    man = load_manifest()
    for aid in ids:
        cfg = allcfg[aid]
        mp = master_path(cfg)
        folder = asset_folder(aid)
        if folder == 'rooms':
            info = draft_room(aid, cfg, mp)
        else:
            info = draft_sprite(aid, cfg, mp, folder)
        rec = man['assets'].setdefault(aid, {})
        rec.update(provenance(aid, cfg, mp))
        rec.update(info)
        base = os.path.join(ART, folder, aid)
        rec['source'] = os.path.relpath(base + '.png', ART)
        rec['source_sha256'] = sha256_file(base + '.png')
        rec['mono'] = os.path.relpath(base + '-m.png', ART)
        rec['mono_sha256'] = sha256_file(base + '-m.png')
        rec['overrides'] = {k: v for k, v in cfg.items() if k != 'master' and not k.startswith('_')}
        # sprites cut from one generated sheet share one committed master
        mname = cfg['master'] if folder == 'sprites' else aid
        rec['master'], rec['master_committed_sha256'] = commit_master(mname, mp)
        print('%s: %s %s' % (aid, rec['source'], info['size']))
    save_manifest(man)
    return 0


# ---------------------------------------------------------------- preview

PREVIEW_DIR = os.path.expanduser('~/Repos/xmastree-logs/art-preview')


def load_src(path):
    """Indexed source -> (index array (h,w) uint8, palette list)."""
    np = _np()
    w, h, pal, rows = read_indexed(path)
    return np.frombuffer(b''.join(rows), dtype=np.uint8).reshape(h, w), pal


def to_rgb(idx, pal, keycol=None):
    np = _np()
    p = np.array(pal, dtype=np.uint8)
    rgb = p[idx]
    if keycol is not None:
        rgb[idx == keycol] = (128, 128, 128)
    return rgb


def apply_rowmap(img, rows):
    """img (336, ...) -> (rows, ...) through rowmap."""
    return img[rowmap(rows, img.shape[0])]


def show(img, w, h):
    """Nearest-neighbour stretch (how a display with tall pixels shows it)."""
    np = _np()
    from PIL import Image
    return np.asarray(Image.fromarray(img).resize((w, h), Image.NEAREST))


def sheet(panels, cols, pad=8, bg=(40, 40, 60)):
    """panels: list of (h,w,3) arrays -> one image, row-major."""
    np = _np()
    rows = [panels[i:i + cols] for i in range(0, len(panels), cols)]
    W = max(sum(p.shape[1] for p in r) + pad * (len(r) + 1) for r in rows)
    H = sum(max(p.shape[0] for p in r) + pad for r in rows) + pad
    out = np.zeros((H, W, 3), dtype=np.uint8)
    out[:] = bg
    y = pad
    for r in rows:
        x = pad
        for p in r:
            out[y:y + p.shape[0], x:x + p.shape[1]] = p
            x += p.shape[1] + pad
        y += max(p.shape[0] for p in r) + pad
    return out


def save_png(arr, path):
    from PIL import Image
    Image.fromarray(arr).save(path, optimize=True)


def room_views(colour, mono, scale=2):
    """The four ways a room is seen: colour on VGA (336 rows) and EGA (245),
    mono on Hercules (217) and CGA (140), each stretched back to 4:3."""
    W, H = colour.shape[1] * scale, colour.shape[0] * scale
    return [show(apply_rowmap(colour, ROWS['vga']), W, H),
            show(apply_rowmap(colour, ROWS['ega']), W, H),
            show(apply_rowmap(mono, ROWS['herc']), W, H),
            show(apply_rowmap(mono, ROWS['cga']), W, H)]


def composite(room_idx, items, mono=False):
    """Place keyed sprites (idx arrays) at (x, bottom y) on a room copy.
    Sprite x is rounded down to a multiple of 8 (byte-aligned), as the
    runtime will place a tree."""
    out = room_idx.copy()
    key = MONO_KEY if mono else KEY
    for spr, x, yb in items:
        h, w = spr.shape
        y0 = yb - h
        for yy in range(h):
            ry = y0 + yy
            if not 0 <= ry < out.shape[0]:
                continue
            row = spr[yy]
            for xx in range(w):
                rx = x + xx
                if 0 <= rx < out.shape[1] and row[xx] != key:
                    out[ry, rx] = row[xx]
    return out


def frame(spr, i, n):
    h = spr.shape[0] // n
    return spr[i * h:(i + 1) * h]


def cmd_preview(a):
    np = _np()
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    man = load_manifest()
    meta_r = load_toml(os.path.join(ART, 'rooms.toml'))
    meta_t = load_toml(os.path.join(ART, 'trees.toml'))
    ids = a.ids or sorted(man['assets'])
    pre = a.prefix
    sprites = []
    for aid in ids:
        rec = man['assets'][aid]
        c, _ = load_src(os.path.join(ART, rec['source']))
        m, _ = load_src(os.path.join(ART, rec['mono']))
        if asset_folder(aid) == 'rooms':
            crgb = to_rgb(c, EGA)
            mrgb = to_rgb(m, MONO_PAL)
            views = room_views(crgb, mrgb)
            ov = overlay_room(crgb, meta_r.get(aid, {}))
            panels = views + [show(ov, ov.shape[1] * 2, ov.shape[0] * 2)]
            save_png(sheet(panels, 2), os.path.join(PREVIEW_DIR, '%s-room-%s.png' % (pre, aid)))
        else:
            n = rec.get('frames', 1)
            for i in range(n):
                cf, mf = frame(c, i, n), frame(m, i, n)
                crgb = to_rgb(cf, EGA, KEY)
                mrgb = to_rgb(mf, MONO_PAL, MONO_KEY)
                h, w = cf.shape
                ps = [show(crgb, w * 2, h * 2), show(mrgb, w * 2, h * 2)]
                if asset_folder(aid) == 'trees':
                    ps.append(overlay_tree(cf, meta_t.get(aid, {}), 2))
                sprites.append(sheet(ps, len(ps), pad=4, bg=(60, 60, 90)))
    if sprites:
        save_png(sheet(sprites, a.cols), os.path.join(PREVIEW_DIR, '%s-sprites.png' % pre))
    for spec in a.composite or []:
        render_composite(spec, man, pre)
    print('previews in', PREVIEW_DIR)
    return 0


def render_composite(spec, man, pre):
    """spec: 'NAME=ROOM,TREE[,sprite@x@ybottom...]' -> NAME colour+mono at
    VGA, EGA, Hercules and CGA row maps, 2x."""
    np = _np()
    name, _, rest = spec.partition('=')
    parts = rest.split(',')
    room = parts[0]
    meta_r = load_toml(os.path.join(ART, 'rooms.toml')).get(room, {})
    ld = lambda aid, k: load_src(os.path.join(ART, man['assets'][aid][k]))[0]
    items_c, items_m = [], []
    for p in parts[1:]:
        f = p.split('@')
        aid = f[0]
        fr = 0
        if ':' in aid:
            aid, fr = aid.split(':')
            fr = int(fr)
        n = man['assets'][aid].get('frames', 1)
        sc, sm = frame(ld(aid, 'source'), fr, n), frame(ld(aid, 'mono'), fr, n)
        if len(f) == 1:             # a tree: at the room's anchor
            anc = (meta_r.get('tree') or [{'cx': 160, 'floor_y': 312}])[0]
            x = tree_left(anc['cx'], sc.shape[1])
            yb = anc['floor_y']
        else:
            x, yb = int(f[1]), int(f[2])
        items_c.append((sc, x, yb))
        items_m.append((sm, x, yb))
    cc = composite(ld(room, 'source'), items_c)
    mm = composite(ld(room, 'mono'), items_m, mono=True)
    crgb, mrgb = to_rgb(cc, EGA), to_rgb(mm, MONO_PAL)
    W, H = ROOM_W * 2, ROOM_H * 2
    panels = [show(crgb, W, H),
              show(apply_rowmap(crgb, ROWS['ega']), W, H),
              show(apply_rowmap(mrgb, ROWS['herc']), W, H),
              show(apply_rowmap(mrgb, ROWS['cga']), W, H)]
    save_png(sheet(panels, 2), os.path.join(PREVIEW_DIR, '%s-%s.png' % (pre, name)))
    # the same at 1:1 for a true-size look
    save_png(sheet([crgb, show(apply_rowmap(mrgb, ROWS['cga']), ROOM_W, ROOM_H)], 2),
             os.path.join(PREVIEW_DIR, '%s-%s-1x.png' % (pre, name)))


def overlay_room(rgb, meta, grid=True):
    """Draw the room metadata over a colour room: floor polygon (green),
    walls (blue), shelves (yellow), glass (cyan), heat (red), tree box."""
    np = _np()
    from PIL import Image, ImageDraw
    im = Image.fromarray(rgb).convert('RGBA')
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for poly in meta.get('floor', []):
        d.polygon([tuple(p) for p in poly], fill=(0, 255, 0, 50), outline=(0, 255, 0, 255))
    for poly in meta.get('wall', []):
        d.polygon([tuple(p) for p in poly], fill=(80, 80, 255, 50), outline=(80, 80, 255, 255))
    for r in meta.get('glass', []):
        d.rectangle((r[0], r[1], r[0] + r[2] - 1, r[1] + r[3] - 1), outline=(0, 255, 255, 255))
    for s in meta.get('shelf', []):
        d.line((s['x1'], s['y'], s['x2'], s['y']), fill=(255, 255, 0, 255), width=1)
    heat = meta.get('heat', {})
    if heat.get('kind', 'none') != 'none':
        r = heat['opening']
        d.rectangle((r[0], r[1], r[0] + r[2] - 1, r[1] + r[3] - 1), outline=(255, 0, 0, 255))
    if meta.get('glass'):
        rows = [bytes(r) for r in _idx_of(rgb)]
        gx, gy, gwb, gh, gm = glass_mask(rows, meta)
        for yy in range(gh):
            for xx in range(gwb * 8):
                if gm[yy * gwb + xx // 8] & (0x80 >> (xx & 7)) and (xx + yy) % 4 == 0:
                    d.point((gx + xx, gy + yy), fill=(255, 0, 255, 255))
    for k, t in enumerate(meta.get('tree', [])[:1] if isinstance(meta.get('tree'), list) else []):
        cx, fy = t['cx'], t['floor_y']
        x = tree_left(cx, 256)
        d.rectangle((x, fy - t.get('clear_h', 280), x + 255, fy), outline=(255, 128, 0, 255))
        d.line((cx - 6, fy, cx + 6, fy), fill=(255, 0, 0, 255))
        d.line((cx, fy - 6, cx, fy + 6), fill=(255, 0, 0, 255))
    if grid:
        for gx in range(0, rgb.shape[1], 16):
            d.line((gx, 0, gx, 3 if gx % 64 else 7), fill=(255, 0, 255, 255))
        for gy in range(0, rgb.shape[0], 16):
            d.line((0, gy, 3 if gy % 64 else 7, gy), fill=(255, 0, 255, 255))
    return np.asarray(Image.alpha_composite(im, ov).convert('RGB'))


def _idx_of(rgb):
    """EGA indices back from an RGB room picture (previews only)."""
    np = _np()
    pal = np.array(EGA)
    d = ((rgb[..., None, :].astype(int) - pal[None, None]) ** 2).sum(-1)
    return np.argmin(d, -1).astype(np.uint8)


def tree_left(cx, w):
    """A tree's left edge for a floor anchor: byte-aligned (x % 8 == 0)."""
    return max(0, (cx - w // 2 + 4) // 8 * 8)


# Foliage colours by default (a tree's trees.toml may override): greens,
# teals and the flocking/tinsel greys and whites - not trunk brown or black.
_FOLIAGE = [2, 10, 3, 11, 7, 15, 9, 1]


def tree_meta(idx, meta):
    """Fill in what trees.toml leaves out, from the art: stand_top (the row
    below the lowest foliage row), topper (the tip: the top opaque row's
    centre), foliage colours.  Pure list code (build uses it too)."""
    rows = [bytes(r) for r in idx]
    h = len(rows)
    fol = set(meta.get('foliage', _FOLIAGE))
    out = dict(meta)
    out.setdefault('foliage', sorted(fol))
    if 'stand_y' in out:
        out.setdefault('stand_top', out['stand_y'])
    if 'stand_top' not in out:
        # scanning up from the bottom, the stand or pot ends where the
        # silhouette first narrows to a trunk; failing that, the lowest
        # row of real canopy (>= 30% of the widest foliage row)
        w = len(rows[0])
        narrow = max(10, w // 9)
        for y in range(h - 1, h - h * 2 // 5, -1):
            xs = [x for x, v in enumerate(rows[y]) if v != KEY]
            if xs and xs[-1] - xs[0] + 1 <= narrow:
                out['stand_top'] = y + 1
                break
    if 'stand_top' not in out:
        cnt = [sum(1 for v in r if v in fol) for r in rows]
        lim = max(4, max(cnt) * 3 // 10)
        st = h
        for y in range(h - 1, -1, -1):
            if cnt[y] >= lim:
                st = y + 1
                break
        out['stand_top'] = st
    out['stand_y'] = out['stand_top']
    if 'topper' not in out:
        for y in range(h):
            xs = [x for x, v in enumerate(rows[y]) if v != KEY]
            if xs:
                e = xs[0]
                while e + 1 in xs:          # the first contiguous run
                    e += 1
                out['topper'] = [[(xs[0] + e) // 2, y]]
                break
    return out


def overlay_tree(idx, meta, scale):
    np = _np()
    from PIL import Image, ImageDraw
    rgb = to_rgb(idx, EGA, KEY)
    h, w = idx.shape
    im = Image.fromarray(rgb).resize((w * scale, h * scale), Image.NEAREST).convert('RGBA')
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    meta = derive_tree([bytes(r) for r in idx], meta)
    st = meta['stand_top']
    fol = meta['foliage']
    gw, gh, gl = canopy_bits([bytes(r) for r in idx], st, fol)
    for cy in range(gh):
        for cx in range(gw):
            if gl[cy * gw + cx]:
                d.rectangle((cx * 4 * scale, cy * 4 * scale, (cx + 1) * 4 * scale - 1,
                             (cy + 1) * 4 * scale - 1), outline=(255, 255, 0, 110))
    d.line((0, st * scale, w * scale, st * scale), fill=(255, 0, 0, 255))
    for pth, col in [(p, (255, 255, 0, 255)) for p in meta.get('drape', [])] + \
            [(p, (0, 255, 255, 255)) for p in meta.get('string', [])]:
        pts = [(x * scale + scale // 2, y * scale + scale // 2) for x, y in pth]
        d.line(pts, fill=col, width=2)
        for x, y in pts:
            d.rectangle((x - 2, y - 2, x + 2, y + 2), outline=col)
    px, py = meta['pivot']
    d.line((px * scale - 8, py * scale, px * scale + 8, py * scale), fill=(255, 0, 0, 255), width=2)
    for tp in meta.get('topper', []):
        x, y = tp
        d.ellipse((x * scale - 5, y * scale - 5, x * scale + 5, y * scale + 5), outline=(255, 0, 0, 255), width=2)
    return np.asarray(Image.alpha_composite(im, ov).convert('RGB'))


def canopy_grid_sel(idx, stand_top, foliage, cell=4, minfrac=0.5):
    np = _np()
    h, w = idx.shape
    fol = np.isin(idx, foliage)
    gh, gw = (h + cell - 1) // cell, (w + cell - 1) // cell
    g = np.zeros((gh, gw), dtype=bool)
    lim = (stand_top + cell - 1) // cell
    for cy in range(min(gh, lim)):
        for cx in range(gw):
            blk = fol[cy * cell:(cy + 1) * cell, cx * cell:(cx + 1) * cell]
            if blk.size:
                g[cy, cx] = blk.mean() >= minfrac
    return g


# ---------------------------------------------------------------- toml

def load_toml(path):
    if not os.path.exists(path):
        return {}
    import tomllib
    with open(path, 'rb') as f:
        return tomllib.load(f)


# ---------------------------------------------------------------- manifest

MANIFEST = os.path.join(ART, 'MANIFEST.json')


def load_manifest():
    if os.path.exists(MANIFEST):
        with open(MANIFEST) as f:
            m = json.load(f)
    else:
        m = {}
    m.setdefault('schema', 'xmart/1')
    m.setdefault('palette', ['%02X%02X%02X' % c for c in EGA])
    m.setdefault('key_index', KEY)
    m.setdefault('room_size', [ROOM_W, ROOM_H])
    m.setdefault('assets', {})
    return m


def save_manifest(m):
    m['assets'] = dict(sorted(m['assets'].items()))
    tmp = MANIFEST + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(m, f, indent=1, sort_keys=False)
        f.write('\n')
    os.replace(tmp, MANIFEST)


def provenance(aid, cfg, mp):
    if asset_folder(aid) == 'sprites':
        aid = cfg['master']         # one sent prompt per generated sheet
    gdir = os.path.dirname(mp)
    rec = {'master_run': cfg['master'],
           'master_sha256': sha256_file(mp)}
    pp = os.path.join(gdir, 'PROMPT.md')
    if os.path.exists(pp):
        rec['prompt_sha256'] = sha256_file(pp)
        sent = os.path.join(ART, 'prompts', 'sent', aid + '.txt')
        os.makedirs(os.path.dirname(sent), exist_ok=True)
        with open(pp, 'rb') as fi, open(sent, 'wb') as fo:
            fo.write(fi.read())
        rec['prompt'] = os.path.relpath(sent, ART)
    co = os.path.join(gdir, 'codex.out')
    if os.path.exists(co):
        with open(co, errors='replace') as f:
            for ln in f:
                if ln.startswith('OpenAI Codex v'):
                    rec['generator'] = 'codex-cli ' + ln.split('v', 1)[1].strip()
                elif ln.startswith('model:'):
                    rec['model'] = ln.split(':', 1)[1].strip()
                    break
    return rec


# ---------------------------------------------------------------- build
# stdlib only from here down to main: make runs this half.

ROOM_IDS = ['R%02d' % i for i in range(1, 17)]
TREE_IDS = ['T%02d' % i for i in range(1, 17)]
ROOM_NAMES = {
    'R01': ('Kyiv', 'Balcony Apartment'), 'R02': ('Lviv', 'Old Town Flat'),
    'R03': ('Paris', 'Attic Apartment'), 'R04': ('London', 'Bay Window Flat'),
    'R05': ('Berlin', 'Altbau Apartment'), 'R06': ('Prague', 'Rooftop Loft'),
    'R07': ('Amsterdam', 'Canal House'), 'R08': ('Stockholm', 'Nordic Studio'),
    'R09': ('New York', 'Brick Loft'), 'R10': ('Miami', 'Oceanfront Condo'),
    'R11': ('San Francisco', 'Victorian Flat'),
    'R12': ('Seattle', 'Rainy City Studio'),
    'R13': ('Barcelona', 'Eixample Apartment'),
    'R14': ('Tokyo', 'Compact Studio'), 'R15': ('Rome', 'Courtyard Flat'),
    'R16': ('Istanbul', 'Bosphorus Apartment')}
TREE_NAMES = {
    'T01': 'Classic Fir', 'T02': 'Noble Fir', 'T03': 'Blue Spruce',
    'T04': 'Scotch Pine', 'T05': 'Slim Fir', 'T06': 'Snowy Fir',
    'T07': 'Silver Tinsel', 'T08': 'Little Pine', 'T09': 'Scrawny Spruce',
    'T10': 'Crooked Pine', 'T11': 'One-Sided Fir', 'T12': 'Long-Legged Fir',
    'T13': 'Potted Spruce', 'T14': 'Twin-Top Fir', 'T15': 'Droopy Pine',
    'T16': 'Tabletop Tree'}


def planes_of(rows, w, nplanes, key=None, mask=False):
    """Plane-major bitplanes (bit 7 = leftmost pixel).  With mask=True a
    leading opacity plane (1 = drawn) is emitted and key pixels are 0 in
    the colour planes: the pre-masked sprite layout."""
    out = bytearray()
    if mask:
        for r in rows:
            for x0 in range(0, w, 8):
                b = 0
                for i in range(8):
                    b = (b << 1) | (r[x0 + i] != key)
                out.append(b)
    for k in range(nplanes):
        for r in rows:
            for x0 in range(0, w, 8):
                b = 0
                for i in range(8):
                    v = r[x0 + i]
                    if key is not None and v == key:
                        v = 0
                    b = (b << 1) | ((v >> k) & 1)
                out.append(b)
    return bytes(out)


def lz4_size(data, opt=False):
    sys.path.insert(0, HERE)
    import os88lz
    if opt:
        return len(os88lz.lz4_compress(data))
    return len(os88lz._lz4_lazy(data))


class BuildError(Exception):
    pass


def check_source(path, kind, want_w=None, want_h=None):
    """Validate one committed source.  kind: 'room', 'room-m', 'spr',
    'spr-m'.  Returns (w, h, rows)."""
    if not os.path.exists(path):
        raise BuildError('%s: missing' % path)
    w, h, pal, rows = read_indexed(path)
    rel = os.path.relpath(path, ROOT)
    if want_w is not None and (w, h) != (want_w, want_h):
        raise BuildError('%s: %dx%d, want %dx%d' % (rel, w, h, want_w, want_h))
    if w % 8:
        raise BuildError('%s: width %d is not a multiple of 8' % (rel, w))
    if kind in ('room', 'spr'):
        if [tuple(c) for c in pal[:16]] != EGA:
            raise BuildError('%s: palette is not the 16 EGA colours in order' % rel)
        top = 15
    else:
        # a sprite with no transparent pixel (a framed picture) is written
        # with the two-colour palette
        want = MONO_PAL if kind == 'spr-m' and len(pal) > 2 else MONO_PAL[:2]
        if [tuple(c) for c in pal[:len(want)]] != want:
            raise BuildError('%s: mono palette must be black, white%s' %
                             (rel, ', key' if kind == 'spr-m' else ''))
        top = len(want) - 1
    for y, r in enumerate(rows):
        m = max(r)
        if m > top:
            raise BuildError('%s: row %d uses index %d' % (rel, y, m))
    if kind == 'room' and any(KEY in r for r in rows):
        raise BuildError('%s: a room uses the key colour 13' % rel)
    if kind == 'room-m' and False:
        pass
    if kind in ('spr', 'spr-m'):
        key = KEY if kind == 'spr' else MONO_KEY
        # a lone opaque pixel in the key is conversion garbage
        for y in range(h):
            for x in range(w):
                if rows[y][x] == key:
                    continue
                lone = True
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if (dy or dx) and 0 <= y + dy < h and 0 <= x + dx < w \
                                and rows[y + dy][x + dx] != key:
                            lone = False
                if lone:
                    raise BuildError('%s: lone opaque pixel at %d,%d' % (rel, x, y))
        if all(v == key for v in rows[-1]):
            raise BuildError('%s: bottom row is empty (the pivot row must stand)' % rel)
    return w, h, rows


def cmd_build(a):
    man = load_manifest()
    assets = man['assets']
    rmeta = load_toml(os.path.join(ART, 'rooms.toml'))
    tmeta = load_toml(os.path.join(ART, 'trees.toml'))
    errs = []
    report = []
    for aid in sorted(assets):
        rec = assets[aid]
        folder = asset_folder(aid)
        try:
            src = os.path.join(ART, rec['source'])
            mon = os.path.join(ART, rec['mono'])
            for p, k in ((src, 'source_sha256'), (mon, 'mono_sha256')):
                if os.path.exists(p) and sha256_file(p) != rec.get(k):
                    raise BuildError('%s: changed since the manifest recorded it '
                                     '(hand touch-up? run os88xmart.py record %s)'
                                     % (os.path.relpath(p, ROOT), aid))
            if folder == 'rooms':
                w, h, crow = check_source(src, 'room', ROOM_W, ROOM_H)
                _, _, mrow = check_source(mon, 'room-m', ROOM_W, ROOM_H)
                craw = planes_of(crow, w, 4)
                mraw = planes_of(mrow, w, 1)
                check_room_meta(aid, rmeta.get(aid), crow)
                for pr in audit_room(aid, rmeta[aid], crow)[1]:
                    raise BuildError('%s: %s (os88xmart.py audit)' % (aid, pr))
            else:
                w, h, crow = check_source(src, 'spr')
                _, _, mrow = check_source(mon, 'spr-m', w, h)
                for y in range(h):          # mono covers at least the colour
                    for x in range(w):
                        if crow[y][x] != KEY and mrow[y][x] == MONO_KEY:
                            raise BuildError('%s: mono twin is transparent at %d,%d '
                                             'where the colour is not' % (aid, x, y))
                craw = planes_of(crow, w, 4, key=KEY, mask=True)
                mraw = planes_of(mrow, w, 1, key=MONO_KEY, mask=True)
                if folder == 'trees':
                    if w > 240 or h > 272:
                        raise BuildError('%s: %dx%d, over 240 x 272 (SPEC 4.6)' % (aid, w, h))
                    # (a tree's small gaps between needles are real: no
                    # pinhole rule here, unlike a decoration)
                    check_tree_meta(aid, tmeta.get(aid), crow)
                    for pr in audit_tree(aid, tmeta.get(aid, {}), crow)[1]:
                        raise BuildError('%s: %s (os88xmart.py audit)' % (aid, pr))
            report.append({'id': aid, 'w': w, 'h': h,
                           'colour_raw': len(craw), 'colour_lz4': lz4_size(craw, a.opt),
                           'mono_raw': len(mraw), 'mono_lz4': lz4_size(mraw, a.opt)})
        except BuildError as e:
            errs.append(str(e))
    errs += check_manifest(man)
    for ids, what in ((ROOM_IDS, 'room'), (TREE_IDS, 'tree')):
        missing = [i for i in ids if i not in assets]
        if missing and a.strict:
            errs.append('missing %s sources: %s' % (what, ' '.join(missing)))
    stamp = None
    if not errs and (a.out or a.ids):
        missing = [i for i in ROOM_IDS + TREE_IDS if i not in assets]
        if missing:
            errs.append('packs need every room and tree; missing %s' % ' '.join(missing))
        else:
            sys.path.insert(0, HERE)
            import os88xmpack
            os88xmpack.CACHE = os.path.join(a.out or os.path.join(ROOT, 'build', 'xmastree'), '.lz4cache')
            recs = build_records(man, rmeta, tmeta)
            outdir = a.out or os.path.join(ROOT, 'build', 'xmastree')
            stamp, sizes = write_packs(outdir, recs)
            deco = None
            try:
                deco = build_deco(man)
            except BuildError as e:
                errs.append(str(e))
            if deco:
                files = [(COLOUR_BANKS[k] + '.BIN', b_, 0) for k, b_ in enumerate(deco[0])]
                files += [('XTDECM.BIN', deco[1], 1), ('XTDEC4.BIN', deco[2].pop('_CGA_BANK'), 2)]
                for fname, data, mono in files:
                    if len(data) > P_BANK_MAX:
                        errs.append('%s: %d bytes, over the %d-byte bank limit (SPEC 4.3)'
                                    % (fname, len(data), P_BANK_MAX))
                    with open(os.path.join(outdir, fname), 'wb') as f:
                        f.write(data)
                    sizes[fname] = len(data)
                try:
                    os88xmpack.read_bank_set(*[os.path.join(outdir, n + '.BIN')
                                               for n in ('XTDECC', 'XTDECR', 'XTDECM')])
                    os88xmpack.read_bank_cga(os.path.join(outdir, 'XTDEC4.BIN'),
                                             os.path.join(outdir, 'XTDECM.BIN'))
                except os88xmpack.PackError as e:
                    errs.append(str(e))
            try:
                for name, data in build_thumbs(man).items():
                    if len(data) > P_BANK_MAX:
                        errs.append('%s.BIN: %d bytes, over %d' % (name, len(data), P_BANK_MAX))
                    with open(os.path.join(outdir, name + '.BIN'), 'wb') as f:
                        f.write(data)
                    sizes[name + '.BIN'] = len(data)
                    try:
                        os88xmpack.read_thumbs(os.path.join(outdir, name + '.BIN'))
                    except os88xmpack.PackError as e:
                        errs.append(str(e))
            except BuildError as e:
                errs.append(str(e))
            if a.ids and deco:
                write_ids(a.ids, stamp, man, deco)
                write_decnames(os.path.join(os.path.dirname(a.ids), 'xt_decnames.h'), deco)
            if not a.quiet:
                for n, sz in sizes.items():
                    print('%-11s %7d bytes' % (n if '.' in n else n + '.XPK', sz))
                print('XT_CONTENT_STAMP 0x%04X' % stamp)
    for e in errs:
        print('os88xmart: ' + e, file=sys.stderr)
    if a.report:
        with open(a.report, 'w') as f:
            json.dump({'schema': 'xmart-report/1', 'lz4': 'opt' if a.opt else 'lazy',
                       'assets': report}, f, indent=1)
            f.write('\n')
    if not a.quiet:
        print_report(report)
    return 1 if errs else 0


def print_report(report):
    print('%-8s %9s %8s %8s %8s %8s' % ('id', 'size', 'col raw', 'col lz4', 'mono raw', 'mono lz4'))
    tot = [0, 0, 0, 0]
    for r in report:
        print('%-8s %4dx%-4d %8d %8d %8d %8d' % (r['id'], r['w'], r['h'], r['colour_raw'],
                                               r['colour_lz4'], r['mono_raw'], r['mono_lz4']))
        for i, k in enumerate(('colour_raw', 'colour_lz4', 'mono_raw', 'mono_lz4')):
            tot[i] += r[k]
    print('%-8s %9s %8d %8d %8d %8d' % ('total', '', *tot))


def _inside(x, y, w, h):
    return 0 <= x < w and 0 <= y < h


def check_room_meta(aid, m, rows):
    if m is None:
        raise BuildError('%s: no [%s] in rooms.toml' % (aid, aid))
    want = ROOM_NAMES[aid]
    if (m.get('name'), m.get('label')) != want:
        raise BuildError('%s: name/label must be %r / %r' % (aid, *want))
    ts = m.get('tree')
    if not ts or not 1 <= len(ts) <= 3:
        raise BuildError('%s: 1..3 tree anchors' % aid)
    for t in ts:
        if not _inside(t['cx'], t['floor_y'], ROOM_W, ROOM_H):
            raise BuildError('%s: tree anchor off the room' % aid)
        if t['floor_y'] - t.get('clear_h', 0) < 0:
            raise BuildError('%s: tree clear_h runs off the top' % aid)
        if t['floor_y'] < m.get('skirting_y', 0):
            raise BuildError('%s: tree anchor above the skirting' % aid)
    if len(m.get('shelf', [])) > 6:
        raise BuildError('%s: at most 6 shelves' % aid)
    gx, gy, gwb, gh, _ = glass_mask(rows, m)
    if gwb * gh > 8192:
        raise BuildError('%s: glass mask %d x %d bytes > 8,192' % (aid, gwb, gh))
    for poly in m.get('floor', []) + m.get('wall', []):
        if len(poly) < 3:
            raise BuildError('%s: a polygon needs 3 points' % aid)
        for x, y in poly:
            if not _inside(x, y, ROOM_W, ROOM_H):
                raise BuildError('%s: polygon point %d,%d off the room' % (aid, x, y))
    for r in m.get('glass', []):
        x, y, w, h = r
        if w <= 0 or h <= 0 or not _inside(x, y, ROOM_W, ROOM_H) or \
                not _inside(x + w - 1, y + h - 1, ROOM_W, ROOM_H):
            raise BuildError('%s: glass rect %r off the room' % (aid, r))
    if not m.get('glass'):
        raise BuildError('%s: every room has a window (no glass rect)' % aid)
    for s in m.get('shelf', []):
        if not (0 <= s['x1'] < s['x2'] < ROOM_W and 0 <= s['y'] < ROOM_H):
            raise BuildError('%s: shelf %r off the room' % (aid, s))
    heat = m.get('heat', {'kind': 'none'})
    if heat.get('kind') not in ('none', 'fireplace', 'stove'):
        raise BuildError('%s: heat kind %r' % (aid, heat.get('kind')))
    if heat.get('kind') != 'none':
        x, y, w, h = heat['opening']
        if w <= 0 or h <= 0 or not _inside(x + w - 1, y + h - 1, ROOM_W, ROOM_H):
            raise BuildError('%s: heat opening off the room' % aid)


def glass_mask(rows, m):
    """The snow mask (XMASTREE-SPEC 4.5): opening rects AND NOT the
    glass_frame colours, in a box whose x is a multiple of 8.  Returns
    (x, y, wb, h, bytes) - bit 7 = leftmost pixel, LOGICAL rows."""
    rects = m.get('glass', [])
    if not rects:
        return 0, 0, 0, 0, b''
    frame = set(m.get('glass_frame', []))
    x0 = min(r[0] for r in rects) // 8 * 8
    y0 = min(r[1] for r in rects)
    x1 = max(r[0] + r[2] for r in rects)
    y1 = max(r[1] + r[3] for r in rects)
    wb = (x1 - x0 + 7) // 8
    h = y1 - y0
    out = bytearray(wb * h)
    for (rx, ry, rw, rh) in rects:
        for y in range(ry, ry + rh):
            row = rows[y]
            for x in range(rx, rx + rw):
                if row[x] in frame:
                    continue
                bx = x - x0
                out[(y - y0) * wb + bx // 8] |= 0x80 >> (bx & 7)
    return x0, y0, wb, h, bytes(out)


def _in_poly(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xc:
                inside = not inside
    return inside


def _in_poly_closed(x, y, poly):
    # authoring polygons are pixel-inclusive rectangles or shapes: test the
    # point and treat the max edge as inside
    if _in_poly(x, y, poly):
        return True
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    if len(poly) == 4 and len(set(xs)) == 2 and len(set(ys)) == 2:
        return min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys)
    return False


def surface_grid(m):
    """56 x 42 cells of 8 px, 0 none / 1 wall / 2 floor: a cell is a
    surface when its centre is inside a polygon of that kind (floor wins)."""
    g = []
    for cy in range(42):
        for cx in range(56):
            px, py = cx * 8 + 4, cy * 8 + 4
            v = 0
            if any(_in_poly_closed(px, py, p) for p in m.get('wall', [])):
                v = 1
            if any(_in_poly_closed(px, py, p) for p in m.get('floor', [])):
                v = 2
            g.append(v)
    return g


def check_tree_meta(aid, m, rows):
    if aid not in TREE_NAMES:
        return
    if m is None:
        raise BuildError('%s: no [%s] in trees.toml' % (aid, aid))
    if m.get('name') != TREE_NAMES[aid]:
        raise BuildError('%s: name must be %r' % (aid, TREE_NAMES[aid]))
    tm = tree_meta(rows, m)
    h, w = len(rows), len(rows[0])
    if not 0 < tm['stand_top'] <= h:
        raise BuildError('%s: stand_top %d' % (aid, tm['stand_top']))
    for x, y in tm['topper']:
        if not _inside(x, y, w, h):
            raise BuildError('%s: topper %d,%d off the tree' % (aid, x, y))


# ---------------------------------------------------------------- packs

def canopy_bits(rows, stand_y, foliage, cell=4, minfrac=None):
    """Stdlib canopy grid (4.6): gw x gh cells above stand_y.  A cell is
    set when ANY foliage pixel falls in it and trunk colours are not half
    of it; then every clear cell the outside cannot reach through clear
    cells (the shadow between tiers) is set too, unless it is trunk.  So a
    dense tree is solid inside its outline; trunk, stand and pot stay
    clear (lead, 2026-12-01)."""
    h, w = len(rows), len(rows[0])
    gw, gh = (w + cell - 1) // cell, (h + cell - 1) // cell
    fol = set(foliage)
    g = [0] * (gw * gh)
    trunk = [False] * (gw * gh)
    for cy in range(gh):
        for cx in range(gw):
            if cy * cell >= stand_y:
                trunk[cy * gw + cx] = True      # never filled
                continue
            n = t = b = 0
            for y in range(cy * cell, min(h, (cy + 1) * cell, stand_y)):
                r = rows[y]
                for x in range(cx * cell, min(w, (cx + 1) * cell)):
                    t += 1
                    n += r[x] in fol
                    b += r[x] in TRUNK
            trunk[cy * gw + cx] = t > 0 and b * 2 >= t
            g[cy * gw + cx] = 1 if n and not trunk[cy * gw + cx] else 0
    # flood the outside through clear cells from the grid edge
    out = [False] * (gw * gh)
    st = [i for i in range(gw * gh) if not g[i] and
          (i < gw or i >= gw * (gh - 1) or i % gw in (0, gw - 1))]
    for i in st:
        out[i] = True
    while st:
        i = st.pop()
        cx, cy = i % gw, i // gw
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < gw and 0 <= ny < gh:
                j = ny * gw + nx
                if not g[j] and not out[j]:
                    out[j] = True
                    st.append(j)
    for i in range(gw * gh):
        if not g[i] and not out[i] and not trunk[i]:
            g[i] = 1
    return gw, gh, g


TRUNK = {4, 6, 12, 14}       # brown/orange/tan: trunks, stands, pots


def _snap(rows, fol, x, y, reach=8):
    h = len(rows)
    for dy in [0] + [d for k in range(1, reach + 1) for d in (k, -k)]:
        yy = y + dy
        if 0 <= yy < h and rows[yy][x] in fol:
            return yy
    return None


def tree_paths(rows, tm):
    """First-pass drape (garland) and string (light) paths across the
    canopy, every point ON foliage (a sparse tree's garland follows its
    whorls instead of hanging in a gap).  Returns (drapes, strings)."""
    h, w = len(rows), len(rows[0])
    fol = set(tm['foliage'])
    st = tm['stand_y']
    rowext = []
    for y in range(h):
        xs = [x for x in range(w) if rows[y][x] in fol] if y < st else []
        rowext.append((xs[0], xs[-1], len(xs)) if xs else None)
    ys = [y for y in range(h) if rowext[y]]
    if not ys:
        return [], []
    top, bot = ys[0], ys[-1]
    span = bot - top
    nd = max(1, min(5, span // 44))

    def path(y0, y1, sag):
        # the widest foliage band near y0 gives the ends
        cands = [y for y in range(max(top, y0 - 6), min(bot, y0 + 6) + 1) if rowext[y]]
        if not cands:
            return None
        yb = max(cands, key=lambda y: rowext[y][2])
        L, R, _ = rowext[yb]
        L, R = L + 2, R - 2
        if R - L < 12:
            return None
        n = min(40, max(3, (R - L) // 6 + 1))
        pts = []
        for i in range(n):
            t = i / (n - 1)
            x = int(round(L + (R - L) * t))
            y = int(round(y0 + (y1 - y0) * t + sag * (1 - (2 * t - 1) ** 2)))
            yy = _snap(rows, fol, x, min(max(y, 0), st - 1))
            if yy is None or (pts and pts[-1][0] == x):
                continue
            if pts and abs(yy - pts[-1][1]) > 5:
                continue            # a jump: the garland would zigzag
            pts.append((x, yy))
        return pts if len(pts) >= 3 else None

    drapes, strings = [], []
    for k in range(nd):
        y = top + int(span * (0.28 + 0.62 * (k + 0.5) / nd))
        p = path(y, y, min(10, max(3, (rowext[y][1] - rowext[y][0]) // 14)) if rowext[y] else 6)
        if p:
            drapes.append(p)
    ns = min(4, nd)
    for k in range(ns):
        y = top + int(span * (0.22 + 0.64 * k / max(1, ns)))
        p = path(y, min(st - 1, y + max(8, span // (ns * 3))), 2)
        if p:
            strings.append(p)
    return drapes, strings


def derive_tree(rows, m):
    """Everything 4.6 needs, from the art + trees.toml overrides."""
    tm = tree_meta(rows, m)
    h, w = len(rows), len(rows[0])
    bot = [x for x in range(w) if rows[h - 1][x] != KEY]
    tm['pivot'] = [(bot[0] + bot[-1]) // 2, h - 1]
    tm['small'] = m.get('small', h < 140)
    tm['topper'] = [list(t) for t in tm['topper']][:2]
    if 'drape' not in m or 'string' not in m:
        d, s = tree_paths(rows, tm)
        tm.setdefault('drape', d)
        tm.setdefault('string', s)
    return tm


STARTER = [('R', 1), ('T', 1), ('T', 5), ('T', 8), ('T', 16)]

PACKS = [('XMBASE', [('R', 1, 0)] + [('T', i, 0) for i in range(1, 17)]),
         ('XMROOM1', [('R', i, 0) for i in range(2, 9)]),
         ('XMROOM2', [('R', i, 0) for i in range(9, 17)]),
         ('XMMONO', [('R', i, 1) for i in range(1, 17)] + [('T', i, 1) for i in range(1, 17)]),
         ('XMCGA', [('R', i, 2) for i in range(1, 17)] + [('T', i, 2) for i in range(1, 17)]),
         # the starter pack (dist, 2026-12-01): on the program disk, so that
         # disk alone is a whole game on colour and mono displays; every
         # record here is ALSO in its primary pack above, byte for byte
         ('XMSTART', [(k, i, d) for d in (0, 1) for k, i in STARTER])]


# Mono TREE keyline (QA qa2-09, DECISIONS 2026-12-01 batch 5): on a 1-bpp
# display a small or sparse tree vanished into a busy room's dither at
# R = 140, which keeps about 2 logical rows in 5. The pack's mono tree gets
# the sprites' treatment, sized to SURVIVE the row map: a BLACK outline
# round the colour silhouette, then a WHITE keyline outside it, each an
# ellipse TREE_RING = (columns, rows) thick - 2 px across a vertical edge
# (columns are never resampled), 3 logical rows across a horizontal edge
# (the row map's step is 1 or 3, so 3 rows always leave one on screen). The
# mono art inside the silhouette is kept; the 1-px halo of Tnn-m.png is
# replaced. Everything is clipped to the tree's own w x h, so the pivot, the
# stand line, anchors and bounding metadata do not move.
TREE_RING = (2, 3)


def _dilate(mask, rx, ry):
    """mask grown by an ellipse of radii rx (columns) and ry (rows)."""
    np = _np()
    h, w = mask.shape
    out = mask.copy()
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            if (dx / (rx + 0.5)) ** 2 + (dy / (ry + 0.5)) ** 2 > 1.0:
                continue
            sy0, sy1 = max(0, -dy), min(h, h - dy)
            sx0, sx1 = max(0, -dx), min(w, w - dx)
            out[sy0 + dy:sy1 + dy, sx0 + dx:sx1 + dx] |= mask[sy0:sy1, sx0:sx1]
    return out


def tree_mono_keyline(crow, mrow, ring=None):
    """-> mono rows (0 black, 1 white, MONO_KEY) of a tree with its black
    outline and white keyline, inside the same w x h."""
    np = _np()
    rx, ry = ring or TREE_RING
    c = np.array([list(r) for r in crow])
    m = np.array([list(r) for r in mrow])
    sil = c != KEY
    outl = _dilate(sil, rx, ry)
    key = _dilate(outl, rx, ry)
    out = np.full(c.shape, MONO_KEY, dtype=np.uint8)
    out[key] = 1
    out[outl] = 0
    inner = np.where(m == MONO_KEY, 1, m)
    out[sil] = inner[sil]
    return [bytes(r) for r in out.astype(np.uint8)]


def build_records(man, rmeta, tmeta):
    """-> {(kind, id, depth): record bytes} for every room and tree."""
    sys.path.insert(0, HERE)
    import os88xmpack as P
    recs = {}
    for aid in ROOM_IDS:
        rec = man['assets'][aid]
        m = rmeta[aid]
        rid = int(aid[1:])
        crow = read_indexed(os.path.join(ART, rec['source']))[3]
        mrow = read_indexed(os.path.join(ART, rec['mono']))[3]
        gx, gy, gwb, gh, gm = glass_mask(crow, m)
        meta = P.room_meta(rid, m, (gx, gy, gwb, gh), surface_grid(m))
        col = P.planes_of(crow, ROOM_W, 4)
        recs[('R', rid, 0)] = P.record(meta, [col[k * P.PLANE:(k + 1) * P.PLANE] for k in range(4)] + [gm])
        recs[('R', rid, 1)] = P.record(meta, [P.planes_of(mrow, ROOM_W, 1), gm])
        _, _, grow = cga_src(man, aid, CGA_W, CGA_H)
        recs[('R', rid, 2)] = P.record(meta, [P.cga_picture(grow), gm])
    for aid in TREE_IDS:
        rec = man['assets'][aid]
        tid = int(aid[1:])
        crow = read_indexed(os.path.join(ART, rec['source']))[3]
        mrow = read_indexed(os.path.join(ART, rec['mono']))[3]
        tm = derive_tree(crow, tmeta.get(aid, {}))
        gw, gh, grid = canopy_bits(crow, tm['stand_y'], tm['foliage'])
        meta = P.tree_meta(tid, len(crow[0]), len(crow), tm, grid, gw, gh)
        recs[('T', tid, 0)] = P.record(meta, [P.sprite_record(crow, KEY, False)])
        recs[('T', tid, 1)] = P.record(meta, [P.sprite_record(tree_mono_keyline(crow, mrow),
                                                              MONO_KEY, True)])
        _, _, grow = cga_src(man, aid, cga_w(len(crow[0])), cga_h(len(crow)))
        recs[('T', tid, 2)] = P.record(meta, [P.sprite_record_cga(grow, KEY)])
    return recs


def write_packs(outdir, recs):
    sys.path.insert(0, HERE)
    import os88xmpack as P
    h = hashlib.sha256()
    for name, ents in PACKS:
        for k, i, dpt in ents:
            h.update(recs[(k, i, dpt)])
    stamp = int(h.hexdigest(), 16) & 0xFFFF
    sizes = {}
    os.makedirs(outdir, exist_ok=True)
    for name, ents in PACKS:
        path = os.path.join(outdir, name + '.XPK')
        sizes[name] = P.write_pack(path, P.PACK_IDS[name], stamp, [
            (P.KIND_ROOM if k == 'R' else P.KIND_TREE, i, dpt, recs[(k, i, dpt)])
            for k, i, dpt in ents])
        P.read_pack(path, P.PACK_IDS[name], stamp)      # the second reader
    P.check_alternates([os.path.join(outdir, n + '.XPK') for n, _ in PACKS])
    return stamp, sizes


def write_ids(path, stamp, man, deco=None):
    where = {}                  # the PRIMARY pack of each asset
    for name, ents in PACKS:
        if name == 'XMSTART':
            continue
        for k, i, dpt in ents:
            where.setdefault((k, i, dpt), PACKS.index((name, ents)) + 1)
    L = ['/* xt_ids.h - GENERATED by tools/os88xmart.py build from',
         ' * apps/xmastree/art/ (XMASTREE-SPEC 4.4, 5.1, 5.2).  Do not edit. */',
         '#ifndef XT_IDS_H', '#define XT_IDS_H', '',
         '#define XT_CONTENT_STAMP 0x%04X' % stamp,
         '#define XT_NROOMS 16', '#define XT_NTREES 16', '',
         '/* pack ids (XMASTREE-SPEC 4.4) and their file names */']
    for n, (name, _) in enumerate(PACKS, 1):
        L.append('#define XT_PACK_%s %d    /* "%s.XPK" */' % (name[2:], n, name))
    L.append('')
    for aid in ROOM_IDS:
        n, l = ROOM_NAMES[aid]
        L.append('#define XT_ROOM_%s %2d    /* %s - %s */' % (aid, int(aid[1:]), n, l))
    L.append('')
    for aid in TREE_IDS:
        L.append('#define XT_TREE_%s %2d    /* %s */' % (aid, int(aid[1:]), TREE_NAMES[aid]))
    L += ['', '/* [id-1] = pack id holding the colour / mono record; every colour-CGA',
          ' * record (depth 2) is in XT_PACK_CGA */',
          'static const unsigned char xt_room_pack[16][2] = {']
    L.append('    ' + ', '.join('{%d,%d}' % (where[('R', i, 0)], where[('R', i, 1)])
                                for i in range(1, 17)) + '};')
    L.append('static const unsigned char xt_tree_pack[16][2] = {')
    L.append('    ' + ', '.join('{%d,%d}' % (where[('T', i, 0)], where[('T', i, 1)])
                                for i in range(1, 17)) + '};')
    rm = sum(1 << (i - 1) for k, i in STARTER if k == 'R')
    tm = sum(1 << (i - 1) for k, i in STARTER if k == 'T')
    L += ['', '/* the starter pack XT_PACK_START (on the program disk) also holds these',
          ' * assets at depths 0 and 1, byte-identical to their primary pack\'s',
          ' * record: try it first, prompt for the PRIMARY pack\'s disk.  Bit id-1. */',
          '#define XT_START_ROOMS 0x%04X    /* %s */' % (rm, ' '.join('R%02d' % i for k, i in STARTER if k == 'R')),
          '#define XT_START_TREES 0x%04X    /* %s */' % (tm, ' '.join('T%02d' % i for k, i in STARTER if k == 'T')),
          '#define XT_START_DEPTHS 0x03     /* bit0 colour, bit1 mono (not CGA) */',
          '#define XT_IN_START(isroom, id, depth) \\',
          '    ((((isroom) ? XT_START_ROOMS : XT_START_TREES) >> ((id) - 1) & 1) && \\',
          '     (XT_START_DEPTHS >> (depth) & 1))']
    if deco:
        names, recs = deco[2], deco[3]
        L += ['', '/* decoration defs (XMASTREE-SPEC 5.3) - the def records are in the',
              ' * bank; these name them for code and tests */']
        for did in sorted(recs):
            d = recs[did]['d']
            L.append('#define XT_DEC_%s %2d' % (cname(d), did))
        L += ['', '/* sprite indices, global and the same at both depths (SPEC 4.3):',
              ' * colour sprites below XT_SPR_BANK2 are in XTDECC.BIN, the rest in',
              ' * XTDECR.BIN; mono all in XTDECM.BIN.  An effect\'s frames follow',
              ' * its first; a topper\'s _SMALL forms follow its variants. */']
        for k, v in sorted(names.items(), key=lambda kv: kv[1]):
            L.append('#define XT_SPR_%s %d' % (k, v))
    L += ['', '#endif', '']
    text = '\n'.join(L)
    if os.path.exists(path):
        with open(path) as f:
            if f.read() == text:
                return False
    with open(path, 'w') as f:
        f.write(text)
    return True


# ---------------------------------------------------------------- colour CGA (SPEC 14)

CGA_DIR = os.path.join(ART, 'cga')
CGA_W, CGA_H = 320, 200
# palette 0, high intensity: 0 black, 1 light green, 2 light red, 3 yellow,
# held in the sources as the EGA indices of those colours
CGA_EGA = [0, 10, 12, 14]
CGA_OF = {0: 0, 10: 1, 12: 2, 14: 3, KEY: None}
CGA_PLAN = [[0], [10], [12], [14], [0, 10], [0, 12], [0, 14], [10, 14], [12, 14], [10, 12]]
CGA_DROP = ('relabel', 'palette', 'no_colour', 'allow', 'forbid', 'flatten', 'flicker_cga', 'brick')


def cga_w(w):
    """A logical width at x * 5 / 7, rounded up to whole 2bpp bytes."""
    return (w * 5 + 6) // 7 + 3 & ~3


def cga_h(h):
    return (h * 25 + 21) // 42


def cga_cfg(cfg):
    c = {k: v for k, v in cfg.items() if k not in CGA_DROP and k != 'cga'}
    c['palette'] = CGA_PLAN
    # four colours: a dither pair is the only way to a mid tone, so pairs
    # are not penalised against singles as they are in 16
    c.update({'single_bonus': 3.0, 'pair_penalty': 0.1, 'black_bias': 0.8})
    c.update({k: v for k, v in cfg.get('cga', {}).items() if k != 'brick'})
    return c


def cga_room(aid, cfg, master):
    np = _np()
    cfg = with_defaults(cfg, ROOM_DEFAULTS)
    rgb = load_master(master, cfg)
    H, W = rgb.shape[:2]
    box = cfg.get('crop')
    if not box:
        cw = H * 4 // 3
        x0 = (W - cw) // 2
        box = [x0, 0, x0 + cw, H]
    meta = load_toml(os.path.join(ART, 'rooms.toml')).get(aid, {})
    c = dict(cga_cfg(cfg), _meta=meta, _scale=(CGA_W / ROOM_W, CGA_H / ROOM_H))
    labels, opaque, q = quantise(rgb, np.ones((H, W)), CGA_W, CGA_H, box, c)
    labels = despeckle(labels, opaque, q, c)
    labels = smooth(labels, opaque, q, c)
    idx = render_labels(labels, opaque, q)
    if cfg.get('cga', {}).get('brick'):
        # the drawn brick wall at CGA scale: meta scaled to 320 x 200
        sx, sy = CGA_W / ROOM_W, CGA_H / ROOM_H
        cm = {'skirting_y': int(meta['skirting_y'] * sy),
              'glass': [[int(gx * sx), int(gy * sy), int(gw * sx + 1), int(gh * sy + 1)]
                        for gx, gy, gw, gh in meta.get('glass', [])]}
        idx, _ = brick_wall(idx, idx.copy(), cm, cfg['cga']['brick'])
    os.makedirs(CGA_DIR, exist_ok=True)
    write_indexed(os.path.join(CGA_DIR, aid + '.png'), CGA_W, CGA_H, EGA,
                  [bytes(r) for r in idx.astype(np.uint8)])
    return {'size': [CGA_W, CGA_H]}


def cmd_cga(a):
    """Draft the colour-CGA form of rooms, trees and decorations."""
    allcfg = load_draft_cfg()
    man = load_manifest()
    ids = a.ids or [k for k in sorted(allcfg) if k in man['assets']]
    for aid in ids:
        if aid not in allcfg:
            continue                # a procedural stamp: below
        cfg = allcfg[aid]
        mp = master_path(cfg)
        folder = asset_folder(aid)
        if folder == 'rooms':
            info = cga_room(aid, cfg, mp)
        else:
            info = draft_sprite(aid, cfg, mp, folder, cga=True)
        rec = man['assets'][aid]
        pth = os.path.join(CGA_DIR, aid + '.png')
        rec['cga'] = os.path.relpath(pth, ART)
        rec['cga_sha256'] = sha256_file(pth)
        print('%s: cga/%s.png %s' % (aid, aid, info['size']))
    for name in sorted(PROC):
        if a.ids and name not in a.ids:
            continue
        crow = cga_proc(name)
        pth = os.path.join(CGA_DIR, name + '.png')
        os.makedirs(CGA_DIR, exist_ok=True)
        write_indexed(pth, len(crow[0]), len(crow), EGA, crow)
        rec = man['assets'][name]
        rec['cga'] = os.path.relpath(pth, ART)
        rec['cga_sha256'] = sha256_file(pth)
        print('%s: cga/%s.png (procedural)' % (name, name))
    save_manifest(man)
    return 0


def cga_src(man, aid, want_w=None, want_h=None):
    """A committed colour-CGA source: EGA-indexed PNG using only black,
    light green, light red, yellow (and the key in a sprite)."""
    rec = man['assets'][aid]
    if 'cga' not in rec:
        raise BuildError('%s: no colour-CGA form (run os88xmart.py cga %s)' % (aid, aid))
    pth = os.path.join(ART, rec['cga'])
    if not os.path.exists(pth) or sha256_file(pth) != rec['cga_sha256']:
        raise BuildError('%s: missing or changed since the manifest recorded it'
                         % os.path.relpath(pth, ROOT))
    w, h, pal, rows = read_indexed(pth)
    if want_w is not None and (w, h) != (want_w, want_h):
        raise BuildError('%s: cga form %dx%d, want %dx%d' % (aid, w, h, want_w, want_h))
    if w % 4:
        raise BuildError('%s: cga width %d is not a multiple of 4' % (aid, w))
    ok = set(CGA_EGA) | ({KEY} if asset_folder(aid) != 'rooms' else set())
    for y, r in enumerate(rows):
        bad = set(r) - ok
        if bad:
            raise BuildError('%s: cga form row %d uses %s, outside palette 0' % (aid, y, sorted(bad)))
    return w, h, rows


def cga_proc(name):
    """The procedural stamps in four colours: each frame sampled to
    cga_w x cga_h (nearest pixel), each EGA colour taken to its nearest
    palette-0 colour."""
    if 'cga' in PROC[name]:                 # drawn at CGA size (icons)
        spec = PROC[name]
        dk, lt = spec['scheme']
        cmap = {'.': KEY, 'D': dk, 'L': lt, 'W': 15, 'K': 0, 'G': 2}
        cmap.update({ch: cv for ch, (cv, _) in spec.get('cmap', {}).items()})
        near = {c: cga_near(c) for c in range(16)}
        near[KEY] = KEY
        return [bytes(near[cmap[c]] for c in r) for fr in spec['cga'] for r in fr]
    crow, _ = draw_proc(name)
    nfr = len(PROC[name]['frames'])
    fh = len(crow) // nfr
    w = len(crow[0])
    wo, ho = cga_w(w), cga_h(fh)
    near = {c: cga_near(c) for c in range(16)}
    near[KEY] = KEY
    out = []
    for f in range(nfr):
        for y in range(ho):
            r = crow[f * fh + min(fh - 1, y * 42 // 25)]
            out.append(bytes(near[r[min(w - 1, x * 7 // 5)]] for x in range(wo)))
    return out


def cga_near(c):
    """The CGA palette-0 colour (as its EGA index) nearest EGA colour c."""
    sys.path.insert(0, HERE)
    if c == KEY:
        return KEY
    lab = lin_to_lab(srgb_to_lin([EGA[c]] + [EGA[i] for i in CGA_EGA]))
    d = [sum((lab[0][k] - lab[j + 1][k]) ** 2 for k in range(3)) for j in range(4)]
    return CGA_EGA[d.index(min(d))]


# ---------------------------------------------------------------- audit

HEAT_ROOMS = {'R02': 'stove', 'R03': 'fireplace', 'R04': 'fireplace',
              'R06': 'stove', 'R08': 'stove', 'R11': 'fireplace'}


def audit_room(aid, m, rows):
    """The metadata facts a reviewer checks, and the problems: -> (facts,
    problems).  Shared by `audit` (with pictures) and `build` (FAILS)."""
    sys.path.insert(0, HERE)
    import os88xmpack as P
    probs = []
    gx, gy, gwb, gh, gm = glass_mask(rows, m)
    grid = surface_grid(m)
    meta = P.room_meta(int(aid[1:]), m, (gx, gy, gwb, gh), grid)
    if len(meta) != 656:
        probs.append('room meta %d bytes, not 656' % len(meta))
    nwall = grid.count(1)
    nfloor = grid.count(2)
    if not nwall:
        probs.append('no WALL surface cell (wreath, picture, window star need one)')
    if not nfloor:
        probs.append('no FLOOR surface cell')
    glass_px = sum(bin(b).count('1') for b in gm)
    if not glass_px:
        probs.append('glass mask is empty (no snow)')
    heat = m.get('heat', {'kind': 'none'})
    want = HEAT_ROOMS.get(aid, 'none')
    if heat.get('kind', 'none') != want:
        probs.append('heat %s, the art has %s' % (heat.get('kind', 'none'), want))
    sk = m.get('skirting_y', 0)
    for sh in m.get('shelf', []):
        if sh['y'] >= sk:
            probs.append('shelf %r at or below the skirting %d' % (sh, sk))
        if sh.get('kind') not in ('sill', 'mantel', 'stove', 'ledge'):
            probs.append('shelf kind %r' % sh.get('kind'))
    for t in m.get('tree', []):
        if not any(_in_poly_closed(t['cx'], t['floor_y'], q) for q in m.get('floor', [])):
            probs.append('tree anchor %d,%d is not on the floor' % (t['cx'], t['floor_y']))
        if t.get('clear_h', 0) < 280:
            probs.append('tree anchor %d,%d clears only %d rows' % (t['cx'], t['floor_y'],
                                                                   t.get('clear_h', 0)))
    # no anchor's tree may cover the heat opening; checked with the widest
    # tree (T01) and the slimmest tall one (T05), and the widest tree must
    # fit the room at every anchor (lead, 2026-12-01)
    hr = heat.get('opening') if heat.get('kind', 'none') != 'none' else None
    for k, t in enumerate(m.get('tree', [])):
        for tid in ('T01', 'T05'):
            tw, th, px = _tree_sil(tid)
            if tid == 'T01' and not tw // 2 <= t['cx'] <= ROOM_W - tw // 2:
                probs.append('anchor %d (cx %d): %s does not fit the room' % (k, t['cx'], tid))
            if hr:
                # the tree's ENVELOPE (its bounding box), not its pixels:
                # the lead's rule, so no tree in the catalog can cover it
                x0, y0 = tree_left(t['cx'], tw), t['floor_y'] - th + 1
                if x0 < hr[0] + hr[2] and hr[0] < x0 + tw and y0 < hr[1] + hr[3] and hr[1] < y0 + th:
                    probs.append('anchor %d (cx %d): %s envelope covers the %s opening'
                                 % (k, t['cx'], tid, heat['kind']))
    facts = {'anchors': len(m.get('tree', [])), 'wall_cells': nwall, 'floor_cells': nfloor,
             'shelves': ' '.join('%s@%d' % (q['kind'], q['y']) for q in m.get('shelf', [])) or '-',
             'glass_px': glass_px, 'glass_bytes': gwb * gh, 'heat': heat.get('kind', 'none'),
             'meta': len(meta)}
    return facts, probs


_SIL = {}


def _tree_sil(tid):
    """(w, h, opaque pixels) of a committed tree source."""
    if tid not in _SIL:
        man = load_manifest()
        w, h, _, rows = read_indexed(os.path.join(ART, man['assets'][tid]['source']))
        _SIL[tid] = (w, h, [(x, y) for y, r in enumerate(rows) for x, v in enumerate(r) if v != KEY])
    return _SIL[tid]


def audit_tree(aid, m, rows):
    sys.path.insert(0, HERE)
    import os88xmpack as P
    probs = []
    tm = derive_tree(rows, m)
    h, w = len(rows), len(rows[0])
    gw, gh, grid = canopy_bits(rows, tm['stand_y'], tm['foliage'])
    meta = P.tree_meta(int(aid[1:]), w, h, tm, grid, gw, gh)
    if len(meta) > 1280:
        probs.append('tree meta %d bytes > 1,280' % len(meta))
    if not tm['topper']:
        probs.append('no topper anchor')
    for x, y in tm['topper']:
        if rows[y][x] == KEY:
            probs.append('topper %d,%d is not on the tree' % (x, y))
    if not tm.get('drape'):
        probs.append('no drape path')
    if not tm.get('string'):
        probs.append('no string path')
    for kind in ('drape', 'string'):
        for pth in tm.get(kind, []):
            if len(pth) < 2:
                probs.append('%s path of %d points' % (kind, len(pth)))
            off = sum(1 for x, y in pth if rows[y][x] == KEY)
            if off > len(pth) // 4:
                probs.append('%s path has %d of %d points off the tree' % (kind, off, len(pth)))
            if max(y for _, y in pth) >= tm['stand_y']:
                probs.append('%s path dips to the stand' % kind)
    ncan = sum(1 for v in grid if v)
    if ncan < 20:
        probs.append('only %d canopy cells' % ncan)
    span = max(x for x, _ in sum(tm.get('drape', []) + tm.get('string', []), [])) - \
        min(x for x, _ in sum(tm.get('drape', []) + tm.get('string', []), [])) \
        if tm.get('drape') else 0
    facts = {'size': '%dx%d' % (w, h), 'stand_y': tm['stand_y'], 'toppers': len(tm['topper']),
             'canopy_cells': ncan, 'drapes': len(tm.get('drape', [])),
             'strings': len(tm.get('string', [])), 'path_span': span,
             'small': int(bool(tm['small'])), 'meta': len(meta)}
    return facts, probs


def cmd_audit(a):
    """Every room and tree: an overlay picture under art-preview/audit/ and
    a table of facts and problems; rc 1 on any problem."""
    np = _np()
    from PIL import Image, ImageDraw
    out = os.path.join(PREVIEW_DIR, 'audit')
    os.makedirs(out, exist_ok=True)
    rmeta = load_toml(os.path.join(ART, 'rooms.toml'))
    tmeta = load_toml(os.path.join(ART, 'trees.toml'))
    man = load_manifest()
    bad = 0
    for aid in ROOM_IDS:
        rows = read_indexed(os.path.join(ART, man['assets'][aid]['source']))[3]
        m = rmeta[aid]
        facts, probs = audit_room(aid, m, rows)
        rgb = to_rgb(np.array([list(r) for r in rows], dtype=np.uint8), EGA)
        im = Image.fromarray(overlay_room(rgb, m, grid=False)).convert('RGBA')
        ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        g = surface_grid(m)
        for i, v in enumerate(g):
            if v:
                cx, cy = (i % 56) * 8, (i // 56) * 8
                d.rectangle((cx + 3, cy + 3, cx + 4, cy + 4),
                            fill=(80, 80, 255, 255) if v == 1 else (0, 255, 0, 255))
        for t in m.get('tree', []):
            cx, fy = t['cx'], t['floor_y']
            d.line((cx - 8, fy, cx + 8, fy), fill=(255, 0, 0, 255), width=2)
            d.line((cx, fy - 8, cx, fy + 8), fill=(255, 0, 0, 255), width=2)
            d.line((cx, fy - t.get('clear_h', 0), cx, fy), fill=(255, 128, 0, 160))
        for sh in m.get('shelf', []):
            d.text((sh['x1'] + 1, sh['y'] - 10), sh['kind'], fill=(255, 255, 0, 255))
        heat = m.get('heat', {})
        if heat.get('kind', 'none') != 'none':
            r = heat['opening']
            d.text((r[0], r[1] - 10), heat['kind'], fill=(255, 64, 64, 255))
        im = Image.alpha_composite(im, ov).convert('RGB').resize((896, 672), Image.NEAREST)
        im.save(os.path.join(out, 'audit-%s.png' % aid))
        bad += bool(probs)
        print('%s %-14s %s%s' % (aid, ROOM_NAMES[aid][0], ' '.join('%s=%s' % kv for kv in facts.items()),
                                 ''.join('\n    PROBLEM: ' + p for p in probs)))
    tiles = []
    for aid in TREE_IDS:
        rows = read_indexed(os.path.join(ART, man['assets'][aid]['source']))[3]
        m = tmeta.get(aid, {})
        facts, probs = audit_tree(aid, m, rows)
        idx = np.array([list(r) for r in rows], dtype=np.uint8)
        im = Image.fromarray(overlay_tree(idx, derive_tree(rows, m), 2))
        im.save(os.path.join(out, 'audit-%s.png' % aid))
        tiles.append(im)
        bad += bool(probs)
        print('%s %-16s %s%s' % (aid, TREE_NAMES[aid], ' '.join('%s=%s' % kv for kv in facts.items()),
                                 ''.join('\n    PROBLEM: ' + p for p in probs)))
    W = 8 * 490
    sheet = Image.new('RGB', (W, 2 * 560), (40, 40, 60))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 8) * 490, (i // 8) * 560 + 560 - t.height))
    sheet.save(os.path.join(out, 'audit-trees.png'))
    print('audit pictures: %s' % out)
    return 1 if bad else 0


# ---------------------------------------------------------------- thumbnails

THUMB_ROOM = (128, 96)          # XMASTREE-SPEC 4.7
THUMB_TREE = (96, 96)
THUMB_BG = 1                    # trees stand on navy (EGA 1) in colour
THUMB_DIR = os.path.join(ART, 'thumbs')


def thumb_room(aid, cfg, master):
    """A room thumbnail from the FINAL converted room (so it is the same
    design, drawn fixes such as R09's brick included): the 448 x 336
    colour source averaged in linear light to 128 x 96 and re-quantised
    with the room's plan (its checker mixes come back as the same pairs);
    the mono twin from the final mono room, each 3.5 x 3.5 area's white
    coverage drawn as the nearest of the five 2x2 levels."""
    np = _np()
    cfg = with_defaults(cfg, ROOM_DEFAULTS)
    W, H = THUMB_ROOM
    man = load_manifest()
    rec = man['assets'][aid]
    _, _, _, crow = read_indexed(os.path.join(ART, rec['source']))
    _, _, _, mrow = read_indexed(os.path.join(ART, rec['mono']))
    rgb = np.array([[EGA[v] for v in r] for r in crow], dtype=np.float64)
    c = {k: v for k, v in cfg.items() if k not in ('relabel', 'flatten', 'brick', 'cga')}
    c.update(bil_iter=0, vote_min=2.0)          # no smoothing, no crisp vote
    labels, opaque, q = quantise(rgb, np.ones((ROOM_H, ROOM_W)), W, H,
                                 [0, 0, ROOM_W, ROOM_H], c)
    idx = render_labels(labels, opaque, q)
    # mono: coverage of white per thumbnail pixel -> a 2x2 level
    m = np.array([list(r) for r in mrow], dtype=np.float64)
    cov = np.zeros((H, W))
    sx, sy = ROOM_W / W, ROOM_H / H
    for ty in range(H):
        y0, y1 = int(ty * sy), int((ty + 1) * sy + 0.999)
        for tx in range(W):
            x0, x1 = int(tx * sx), int((tx + 1) * sx + 0.999)
            cov[ty, tx] = m[y0:y1, x0:x1].mean()
    yy, xx = np.mgrid[0:H, 0:W]
    ex, ey = (xx & 1) == 0, (yy & 1) == 0
    lev = np.clip(np.rint(cov * 4), 0, 4)
    mono = np.ones((H, W), dtype=np.uint8)
    mono = np.where(lev == 0, 0, mono)
    mono = np.where(lev == 1, (ex & ey).astype(np.uint8), mono)
    mono = np.where(lev == 2, (((xx + yy) & 1) == 1).astype(np.uint8), mono)
    mono = np.where(lev == 3, (~(ex & ey)).astype(np.uint8), mono)
    return idx, mono


THUMB_FLOOR = 2          # px between a tree's stand and the thumbnail's bottom
THUMB_BOOST = {'T16': 1.5}   # tree id -> zoom over the common scale (at most 1.5):
                             # T16 at the common scale is 22 x 27 and its pot is a smudge


def thumb_tree_scale(man):
    """The ONE scale every tree thumbnail is drawn at: the tallest (or
    widest) tree fills 92 px, so small trees stay small in their cards."""
    big = 0
    for tid in TREE_IDS:
        w, h = man['assets'][tid]['size']
        big = max(big, h, w)
    return 92.0 / big


def thumb_tree(aid, cfg, master):
    """A tree thumbnail from the FINAL converted tree (trees/Tnn.png): drawn
    at the common scale (thumb_tree_scale, times THUMB_BOOST for a tree too
    small to read), centred and standing on a common floor line THUMB_FLOOR
    px above the bottom, averaged in linear light and re-quantised with the
    tree's own plan, on navy; mono on white with the tree plan and its black
    outline."""
    np = _np()
    W, H = THUMB_TREE
    man = load_manifest()
    rec = man['assets'][aid]
    _, _, _, crow = read_indexed(os.path.join(ART, rec['source']))
    h, w = len(crow), len(crow[0])
    rgb = np.array([[EGA[v] if v != KEY else (0, 0, 0) for v in r] for r in crow],
                   dtype=np.float64)
    alpha = np.array([[v != KEY for v in r] for r in crow], dtype=np.float64)
    boost = THUMB_BOOST.get(aid, 1.0)
    if not 1.0 <= boost <= 1.5:
        raise BuildError('%s: thumbnail boost %.2f is outside 1..1.5' % (aid, boost))
    sc = thumb_tree_scale(man) * boost
    sw, sh = W / sc, H / sc
    cx = w / 2.0
    box = [cx - sw / 2, h + THUMB_FLOOR / sc - sh, cx + sw / 2, h + THUMB_FLOOR / sc]
    P = int(max(0, -box[0], -box[1], box[2] - w, box[3] - h)) + 2
    prgb = np.pad(rgb, ((P, P), (P, P), (0, 0)), mode='edge')
    palpha = np.pad(alpha, P)
    box = [box[0] + P, box[1] + P, box[2] + P, box[3] + P]
    c = {k: v for k, v in cfg.items() if k not in ('relabel', 'flatten', 'cga')}
    c.update(bil_iter=0, vote_min=2.0)
    labels, opaque, q = quantise(prgb, palpha, W, H, box, c)
    opaque = clean_alpha(opaque)
    labels = despeckle(labels, opaque, q, c)
    idx = render_labels(labels, opaque, q)
    idx = np.where(idx == KEY, THUMB_BG, idx).astype(np.uint8)
    mono, _ = mono_twin(labels, opaque, q, dict({'mono_plan': MONO_PLAN['tree']}, **c,
                                                 mono_halo=False, mono_thin=False))
    mono = np.where(mono == MONO_KEY, 1, mono).astype(np.uint8)
    return idx, mono


def cmd_thumbs(a):
    np = _np()
    allcfg = load_draft_cfg()
    man = load_manifest()
    os.makedirs(THUMB_DIR, exist_ok=True)
    for aid in a.ids or (ROOM_IDS + TREE_IDS):
        cfg = allcfg[aid]
        mp = master_path(cfg)
        idx, mono = (thumb_room if aid[0] == 'R' else thumb_tree)(aid, cfg, mp)
        base = os.path.join(THUMB_DIR, aid)
        h, w = idx.shape
        write_indexed(base + '.png', w, h, EGA, [bytes(r) for r in idx])
        write_indexed(base + '-m.png', w, h, MONO_PAL[:2], [bytes(r) for r in mono])
        rec = man['assets'][aid]
        rec['thumb_from'] = [rec['source_sha256'], rec['mono_sha256']]
        rec['thumb'] = os.path.relpath(base + '.png', ART)
        rec['thumb_sha256'] = sha256_file(base + '.png')
        rec['thumb_mono'] = os.path.relpath(base + '-m.png', ART)
        rec['thumb_mono_sha256'] = sha256_file(base + '-m.png')
        print('%s: thumbs/%s.png %dx%d' % (aid, aid, w, h))
    save_manifest(man)
    return 0


THUMB_PARTS = [('XTTHR1', [('R', i) for i in range(1, 9)], 0),
               ('XTTHR2', [('R', i) for i in range(9, 17)], 0),
               ('XTTHT1', [('T', i) for i in range(1, 9)], 0),
               ('XTTHT2', [('T', i) for i in range(9, 17)], 0),
               ('XTTHM', [('R', i) for i in range(1, 17)] + [('T', i) for i in range(1, 17)], 1)]


def build_thumbs(man):
    """-> {part name: bytes} (XMASTREE-SPEC 4.7): a word-offset directory,
    then per picture db wb, db 0, dw h and its planes, plane-major."""
    sys.path.insert(0, HERE)
    import os88xmpack as P
    out = {}
    for name, ents, mono in THUMB_PARTS:
        pics = []
        for k, i in ents:
            aid = '%s%02d' % (k, i)
            rec = man['assets'][aid]
            key = 'thumb_mono' if mono else 'thumb'
            if key not in rec:
                raise BuildError('%s: no thumbnail (run os88xmart.py thumbs %s)' % (aid, aid))
            pth = os.path.join(ART, rec[key])
            if sha256_file(pth) != rec[key + '_sha256']:
                raise BuildError('%s: changed since the manifest recorded it'
                                 % os.path.relpath(pth, ROOT))
            if rec.get('thumb_from') != [rec['source_sha256'], rec['mono_sha256']]:
                raise BuildError('%s: the thumbnail is older than its %s source '
                                 '(run os88xmart.py thumbs %s)'
                                 % (aid, 'room' if k == 'R' else 'tree', aid))
            want = THUMB_ROOM if k == 'R' else THUMB_TREE
            w, h, rows = check_source(pth, 'room-m' if mono else 'room', *want)
            pics.append(P.thumb_record(rows, w, 1 if mono else 4))
        out[name] = P.thumb_part(pics)
    return out


# ---------------------------------------------------------------- 4.3 banks

SURF_BITS = {'WALL': 0, 'SHELF': 1, 'FLOOR': 2, 'FLOORBACK': 3, 'TREE': 4,
             'TOPPER': 5, 'DRAPE': 6, 'STRING': 7}
FLAG_BITS = {'unique': 0, 'hangs': 1, 'snaps': 2, 'stamped': 3}
TAB_CELLS = (12, 12, 12)        # cells per palette page, per tab
ICON_W, ICON_H = 48, 40
P_BANK_MAX = 65024           # SPEC 4.3: a bank is one lazy part
COLOUR_BANKS = ['XTDECC', 'XTDECR']   # the colour bank's two parts (SPEC 4.3)


def _remap(rows, spec, where):
    m = {}
    for tok in spec.split():
        a_, b_ = (int(v) for v in tok.split(':'))
        if KEY in (a_, b_) or not (0 <= a_ < 16 and 0 <= b_ < 16):
            raise BuildError('%s: remap %s touches the key or leaves the palette'
                             % (where, tok))
        m[a_] = b_
    return [bytes(m.get(v, v) for v in r) for r in rows]


def _sprite_src(man, name, where):
    rec = man['assets'].get(name)
    if rec is None:
        raise BuildError('%s: sprite source %r is not in the manifest' % (where, name))
    src = os.path.join(ART, rec['source'])
    mon = os.path.join(ART, rec['mono'])
    for pth, k in ((src, 'source_sha256'), (mon, 'mono_sha256')):
        if sha256_file(pth) != rec.get(k):
            raise BuildError('%s: changed since the manifest recorded it'
                             % os.path.relpath(pth, ROOT))
    w, h, crow = check_source(src, 'spr')
    _, _, mrow = check_source(mon, 'spr-m', w, h)
    for y in range(h):
        for x in range(w):
            if crow[y][x] != KEY and mrow[y][x] == MONO_KEY:
                raise BuildError('%s: mono twin is transparent at %d,%d where the '
                                 'colour is not' % (name, x, y))
    ph = [] if name in HOLES_OK else pinholes(crow, KEY)
    if ph:
        raise BuildError('%s: %d pinhole(s) in the colour form, first at %d,%d'
                         % (name, len(ph), *ph[0]))
    if w > 255 or h > 255 * 3:
        raise BuildError('%s: %dx%d is too large for a decoration' % (name, w, h))
    _, _, grow = cga_src(man, name)
    if len(grow[0]) != cga_w(w):
        raise BuildError('%s: cga form is %d wide, want %d' % (name, len(grow[0]), cga_w(w)))
    return w, h, crow, mrow, grow


def _frames(rows, n, where):
    if len(rows) % n:
        raise BuildError('%s: %d rows do not split into %d frames' % (where, len(rows), n))
    fh = len(rows) // n
    return [rows[i * fh:(i + 1) * fh] for i in range(n)]


def fill_pinholes(idx, key):
    """Close enclosed transparent specks (see pinholes) with the most
    common opaque neighbour colour."""
    np = _np()
    rows = [bytes(r) for r in idx.astype(np.uint8)]
    out = idx.copy()
    h, w = idx.shape
    for x0, y0 in pinholes(rows, key):
        st = [(x0, y0)]
        seen = {(x0, y0)}
        comp = []
        while st:
            x, y = st.pop()
            comp.append((x, y))
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) not in seen and 0 <= nx < w and 0 <= ny < h and rows[ny][nx] == key:
                    seen.add((nx, ny))
                    st.append((nx, ny))
        nb = {}
        for x, y in comp:
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                v = rows[ny][nx]
                if v != key:
                    nb[v] = nb.get(v, 0) + 1
        fill = max(sorted(nb), key=lambda v: nb[v])
        for x, y in comp:
            out[y, x] = fill
    return out


def pinholes(rows, key, maxpx=3):
    """Enclosed transparent specks inside a sprite: key pixels that no
    4-connected path of key pixels joins to the canvas edge, in a group of
    at most `maxpx` (a wreath's or tree skirt's real opening is larger).
    Conversion garbage: the backdrop would show through a pinhole."""
    h, w = len(rows), len(rows[0])
    seen = [[False] * w for _ in range(h)]
    out = []
    for y0 in range(h):
        for x0 in range(w):
            if rows[y0][x0] != key or seen[y0][x0]:
                continue
            comp = []
            edge = False
            st = [(y0, x0)]
            seen[y0][x0] = True
            while st:
                y, x = st.pop()
                comp.append((x, y))
                if y in (0, h - 1) or x in (0, w - 1):
                    edge = True
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < h and 0 <= nx < w and not seen[ny][nx] and rows[ny][nx] == key:
                        seen[ny][nx] = True
                        st.append((ny, nx))
            if not edge and len(comp) <= maxpx:
                out.append(comp[0])
    return out


def check_manifest(man):
    """F: the manifest and the tree agree - every committed picture is
    recorded and every recorded one exists."""
    errs = []
    recorded = set()
    for aid, rec in man['assets'].items():
        for k in ('source', 'mono', 'thumb', 'thumb_mono', 'cga', 'master', 'prompt'):
            if k in rec:
                recorded.add(rec[k])
                if not os.path.exists(os.path.join(ART, rec[k])):
                    errs.append('MANIFEST.json: %s %s -> %s is missing' % (aid, k, rec[k]))
    for sub in ('rooms', 'trees', 'sprites', 'thumbs', 'cga', 'masters'):
        d = os.path.join(ART, sub)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.endswith('.png') and '%s/%s' % (sub, f) not in recorded:
                errs.append('art/%s/%s is not in MANIFEST.json' % (sub, f))
    return errs


def _cga_frames(rows, nfr, fh, where):
    if len(rows) != nfr * cga_h(fh):
        raise BuildError('%s: cga form has %d rows, want %d frames of %d'
                         % (where, len(rows), nfr, cga_h(fh)))
    g = cga_h(fh)
    return [rows[i * g:(i + 1) * g] for i in range(nfr)]


def _cga_remap(rows, spec):
    """An EGA variant remap carried to four colours: a:b becomes
    near(a):near(b), so a green variant of a red bauble is green on CGA
    too where palette 0 has the colour, and the same sprite where not."""
    m = {}
    for tok in spec.split():
        a_, b_ = (int(v) for v in tok.split(':'))
        na, nb = cga_near(a_), cga_near(b_)
        if na != nb and na not in m:
            m[na] = nb
    return [bytes(m.get(v, v) for v in r) for r in rows]


def _pivot(kind, rows):
    w, h = len(rows[0]), len(rows)
    if isinstance(kind, list):
        return kind
    if kind == 'centre':
        return [w // 2, h // 2]
    if kind == 'top':
        for y, r in enumerate(rows):
            xs = [x for x, v in enumerate(r) if v != KEY]
            if xs:
                return [(xs[0] + xs[-1]) // 2, y]
    xs = [x for x, v in enumerate(rows[-1]) if v != KEY]
    return [(xs[0] + xs[-1]) // 2, h - 1]


# Mono HALO (QA qa2-05, DECISIONS 2026-12-01): a 1-bpp ornament on the
# tree's 50% dither, or on a dithered floor/wall, must read on white, black
# and any dither. Every mono sprite of a halo def is: the mask grown by one
# pixel all round (8-neighbour) as WHITE ink, inside it the 1-px black
# outline, then a mostly white body - its 50% checker cleared to white, its
# solid black features kept. A light bulb: lit = solid white body, dim = a
# black dot. The colour and CGA forms are only re-framed (key around) so
# every depth keeps one size and one pivot: the def grows by 2 rows and by
# 0 or 8 columns (a shift inside the existing width when it has the room),
# the pivot by the same offset. Sprite INDICES never move.
HALO_TABS = (0, 2)               # tree and lights tabs: on the tree
HALO_ROOM = True                 # room tab too: mono floors and walls are dithered
                                 # (Barcelona's patterned floor lost the cat)
HALO_SKIP = ('FLOORBACK',)       # flat floor coverings (rug, tree skirt) ARE floor


def halo_def(d):
    if d['tab'] in HALO_TABS:
        return True
    return HALO_ROOM and d['tab'] == 1 and not any(s in HALO_SKIP for s in d['surfaces'])


def halo_frame_box(frames):
    """-> (new w, shift x): the columns the halo needs, from the union of
    every frame's opaque columns (colour rows, KEY transparent)."""
    w = len(frames[0][0])
    used = [x for x in range(w) if any(r[x] != KEY for f in frames for r in f)]
    left, right = used[0], w - 1 - used[-1]
    if left >= 1 and right >= 1:
        return w, 0
    if left + right >= 2:
        return w, (1 - left) if left < 1 else -(1 - right)
    return w + 8, 1


def _reframe(rows, w2, sx, key):
    """rows moved right by sx (may be negative) into width w2, one key row
    added above and below."""
    out = [bytes([key]) * w2]
    for r in rows:
        nr = bytearray([key]) * w2
        for x, v in enumerate(r):
            if v != key and 0 <= x + sx < w2:
                nr[x + sx] = v
        out.append(bytes(nr))
    out.append(bytes([key]) * w2)
    return out


def halo_mono(crow, mrow, bulb=None):
    """the haloed mono form of a reframed sprite (crow/mrow already have the
    key margin): -> rows of 0 black / 1 white / MONO_KEY."""
    h, w = len(crow), len(crow[0])
    op = [[crow[y][x] != KEY for x in range(w)] for y in range(h)]

    def o(y, x):
        return 0 <= y < h and 0 <= x < w and op[y][x]
    out = []
    for y in range(h):
        r = bytearray()
        for x in range(w):
            if not op[y][x]:
                ring = any(o(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
                r.append(1 if ring else MONO_KEY)
                continue
            edge = not all(o(y + dy, x + dx) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            v = mrow[y][x]
            if v == MONO_KEY:
                v = 1
            if edge:
                v = 0
            elif bulb == 'lit':
                v = 1
            elif bulb == 'dim':
                v = 0
            elif v == 0:
                # keep solid black (a feature), clear the checker (a tone)
                nb = sum(1 for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))
                         if o(y + dy, x + dx) and mrow[y + dy][x + dx] == 0)
                v = 0 if nb >= 1 else 1
            r.append(v)
        out.append(bytes(r))
    return out


# SOLID mono ornaments (QA qa2-05 round B, DECISIONS 2026-12-01): on CGA's
# 140 rows a white-bodied ornament merged with a snowy canopy. A tree-tab
# ornament's MONO form is now a solid BLACK silhouette (black shows on
# snow) with a 2-px WHITE halo (white shows on shadow; 3 rows deep so the
# row map keeps it), the body scaled
# down inside the def's EXISTING frame so w, h and pivot do not move, plus
# one small white highlight where the body has room (the silhouette carries
# the type). Colour and CGA forms, bulbs, path stamps, toppers and room
# items are unchanged.
SOLID_TABS = (0,)
SOLID_RING = (2, 3)      # 2 px across, 3 logical rows top and bottom: at R = 140
                         # a 2-row ring dropped out on the canopy's shadow bands


def solid_mono(crow, ring=None):
    """-> mono rows: the colour silhouette (KEY transparent) shrunk into the
    frame less the ring, hung from the frame's top, black, haloed white."""
    np = _np()
    rx, ry = ring or SOLID_RING
    c = np.array([list(r) for r in crow])
    h, w = c.shape
    sil = c != KEY
    ys, xs = np.nonzero(sil)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    sw, sh = x1 - x0, y1 - y0
    iw, ih = w - 2 * rx, h - 2 * ry
    sc = min(1.0, iw / float(sw), ih / float(sh))
    nw, nh = max(1, int(round(sw * sc))), max(1, int(round(sh * sc)))
    cx = (x0 + x1) / 2.0
    bx = int(round(cx - nw / 2.0))
    bx = max(rx, min(w - rx - nw, bx))
    by = max(ry, min(h - ry - nh, y0))
    body = np.zeros((h, w), dtype=bool)
    for ty in range(nh):
        sy = y0 + min(sh - 1, int((ty + 0.5) / sc))
        for tx in range(nw):
            sx = x0 + min(sw - 1, int((tx + 0.5) / sc))
            body[by + ty, bx + tx] = sil[sy, sx]
    out = np.full((h, w), MONO_KEY, dtype=np.uint8)
    out[_dilate(body, rx, ry)] = 1
    out[body] = 0
    # one highlight: the largest of 2x3, 2x2, 1x2 (cols x rows) that fits
    # with a black border, nearest a third of the way into the body's box
    core = body.copy()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        core &= np.roll(np.roll(body, dy, 0), dx, 1)
    bys, bxs = np.nonzero(body)
    tx_, ty_ = bxs.min() + (bxs.max() - bxs.min()) * 0.33, bys.min() + (bys.max() - bys.min()) * 0.33
    for hw, hh in ((2, 3), (2, 2), (1, 2)):
        best = None
        for yy in range(h - hh + 1):
            for xx in range(w - hw + 1):
                if core[yy:yy + hh, xx:xx + hw].all():
                    dd = (xx - tx_) ** 2 + (yy - ty_) ** 2
                    if best is None or dd < best[0]:
                        best = (dd, xx, yy)
        if best:
            out[best[2]:best[2] + hh, best[1]:best[1] + hw] = 1
            break
    return [bytes(r) for r in out]


def halo_cga(g, w2, h2, sx):
    """the CGA form re-framed to cga_w(w2) x cga_h(h2), shifted with the
    colour form (sx logical px, 1 row down), key elsewhere."""
    W, H = cga_w(w2), cga_h(h2)
    ox = max(0, min(W - len(g[0]), int(round(sx * 5 / 7.0))))
    oy = max(0, min(H - len(g), (H - len(g) + 1) // 2))
    out = [bytearray([KEY]) * W for _ in range(H)]
    for y, r in enumerate(g):
        for x, v in enumerate(r):
            if v != KEY:
                out[y + oy][x + ox] = v
    return [bytes(r) for r in out]


def cname(d):
    import re
    return re.sub('[^A-Z0-9]+', '_', d['name'].upper()).strip('_')


HOLES_OK = set()        # deco.toml holes_ok: sprites whose small enclosed gaps are drawn


# Four-colour KEYLINE (QA qa2-12): a red gift on London's red carpet was red
# on red. Every XTDEC4 sprite (not the effects - flames sit in a black
# opening, snow dots are a pixel - and not the path stamps: a bead or a bulb
# is a pixel or two on the tree's green, and a keyline left it a black box)
# gets a 1-px black keyline: the key pixels
# 8-touching the body turn black, and a body pixel on the sprite's own edge
# turns black where there is no room outside it. Size and pivot unchanged.
def cga_keyline(rows):
    h, w = len(rows), len(rows[0])
    out = [bytearray(r) for r in rows]
    for y in range(h):
        for x in range(w):
            v = rows[y][x]
            if v == KEY:
                if any(0 <= y + dy < h and 0 <= x + dx < w and rows[y + dy][x + dx] != KEY
                       for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                    out[y][x] = 0
            elif y in (0, h - 1) or x in (0, w - 1):
                out[y][x] = 0
    return [bytes(r) for r in out]


def build_deco(man):
    """-> (colour bank, mono bank, sprite names {XT_SPR_x: index}, defs)
    from deco.toml (XMASTREE-SPEC 4.3, 5.3)."""
    sys.path.insert(0, HERE)
    import os88xmpack as P
    cat = load_toml(os.path.join(ART, 'deco.toml'))
    HOLES_OK.clear()
    HOLES_OK.update(cat.get('holes_ok', []))
    defs = cat.get('def', [])
    ids = [d['id'] for d in defs]
    if len(set(ids)) != len(ids):
        raise BuildError('deco.toml: duplicate def id')
    want = list(range(1, 16)) + list(range(20, 39))
    if sorted(ids) != want:
        raise BuildError('deco.toml: defs %s, want 1-15 and 20-38 (SPEC 5.3)' % sorted(ids))
    order = ([d for d in defs if d['tab'] == 0] + [d for d in defs if d['tab'] == 2])
    room = [d for d in defs if d['tab'] == 1]
    sprites = []            # (colour rows, mono rows, name)
    names = {}

    def add(crow, mrow, label, grow):
        sprites.append((crow, mrow, label, grow))
        return len(sprites) - 1

    recs = {}
    icon_of = {}

    def place(d):
        where = 'deco.toml def %d' % d['id']
        nfr = d.get('frames', 1)
        w, h, crow, mrow, grow = _sprite_src(man, d['sprite'], where)
        fh = h // nfr
        cfr = _frames(crow, nfr, where)
        mfr = _frames(mrow, nfr, where)
        gfr = _cga_frames(grow, nfr, fh, where)
        spr0 = len(sprites)
        halo = halo_def(d)
        piv_rows = cfr[0]
        hw, hsx = w, 0
        if halo:
            allf = list(cfr)
            for v in d['variants']:
                if v.startswith('@'):
                    allf += _frames(_sprite_src(man, v[1:], where)[2], nfr, where)
            hw, hsx = halo_frame_box(allf)
        # a def that fits the 40-row palette cell only without the halo's two
        # rows, and has no icon, keeps its height: the halo's top and bottom
        # ring rows are trimmed (the side rings, which every display row
        # shows, stay; the row map drops a 1-row ring often anyway)
        vpad = 1
        if halo and 'icon' not in d and fh <= ICON_H < fh + 2 and w <= ICON_W:
            vpad = 0

        def hframes(cf, mf, gf):
            """reframe/halo one variant's frames when the def has a halo"""
            if not halo:
                return cf, mf, gf
            c2 = [_reframe(f, hw, hsx, KEY) for f in cf]
            m2 = []
            for k, f in enumerate(mf):
                mm = _reframe(f, hw, hsx, MONO_KEY)
                b = None
                if d['sprite'] == 'bulb':
                    b = 'lit' if k == 1 else 'dim'
                if d['tab'] in SOLID_TABS:
                    m2.append(solid_mono(c2[k]))
                else:
                    m2.append(halo_mono(c2[k], mm, b))
            if not vpad:
                c2 = [f[1:-1] for f in c2]
                m2 = [f[1:-1] for f in m2]
            g2 = [halo_cga(f, hw, fh + 2 * vpad, hsx) for f in gf]
            return c2, m2, g2
        for vi, v in enumerate(d['variants']):
            if v.startswith('@'):
                w2, h2, c2, m2, g2 = _sprite_src(man, v[1:], where)
                if (w2, h2) != (w, h):
                    raise BuildError('%s: variant %s is %dx%d, not %dx%d' % (where, v, w2, h2, w, h))
                vc, vm = _frames(c2, nfr, where), _frames(m2, nfr, where)
                vg = _cga_frames(g2, nfr, fh, where)
            else:
                vc = [_remap(f, v, where) for f in cfr] if v else cfr
                vm = mfr
                vg = [_cga_remap(f, v) for f in gfr] if v else gfr
            vc, vm, vg = hframes(vc, vm, vg)
            for f in range(nfr):
                add(vc[f], vm[f], '%s v%d f%d' % (d['sprite'], vi, f), vg[f])
        if 'small' in d:
            if 'TOPPER' not in d['surfaces']:
                raise BuildError('%s: small forms are for toppers' % where)
            ws, hs, cs, ms, gs = _sprite_src(man, d['small'], where)
            if halo:
                sw2, ssx = halo_frame_box([cs])
                cs2 = _reframe(cs, sw2, ssx, KEY)
                ms = halo_mono(cs2, _reframe(ms, sw2, ssx, MONO_KEY))
                gs = halo_cga(gs, sw2, hs + 2, ssx)
                cs = cs2
            for vi, v in enumerate(d['variants']):
                add(_remap(cs, v, where) if v else cs, ms, '%s v%d' % (d['small'], vi),
                    _cga_remap(gs, v) if v else gs)
        if halo:
            w, fh = hw, fh + 2 * vpad
        surf = 0
        for sname in d['surfaces']:
            surf |= 1 << SURF_BITS[sname]
        fl = 0
        for f in d.get('flags', []):
            fl |= 1 << FLAG_BITS[f]
        if w > 255 or fh > 255:
            raise BuildError('%s: %dx%d is over 255 (two defs)' % (where, w, fh))
        px, py = _pivot(d.get('pivot', 'bottom'), piv_rows)
        if halo:
            px, py = px + hsx, py + vpad
        if d['slot'] >= 3 * TAB_CELLS[d['tab']]:
            raise BuildError('%s: slot %d' % (where, d['slot']))
        recs[d['id']] = {'d': d, 'spr0': spr0, 'nvar': len(d['variants']), 'nfr': nfr,
                         'w': w, 'h': fh, 'surf': surf, 'flags': fl, 'pivot': (px, py),
                         'icon': 0xFFFF}
        names[cname(d)] = spr0
        if 'small' in d:
            names[cname(d) + '_SMALL'] = spr0 + len(d['variants']) * nfr

    for d in order:
        place(d)
    first_effect = len(sprites)
    for e in cat.get('effect', []):
        where = 'deco.toml effect %s' % e['name']
        w, h, crow, mrow, grow = _sprite_src(man, e['sprite'], where)
        n = e.get('frames', 1)
        first = None
        gfr = _cga_frames(grow, n, h // n, where)
        for f, (c, m) in enumerate(zip(_frames(crow, n, where), _frames(mrow, n, where))):
            i = add(c, m, '%s f%d' % (e['sprite'], f), gfr[f])
            first = i if first is None else first
        names[e['name']] = first
    effects = set(range(first_effect, len(sprites)))
    for r in recs.values():         # path stamps: a pixel or two, on the tree's green
        if 'stamped' in r['d'].get('flags', []):
            effects.update(range(r['spr0'], r['spr0'] + r['nvar'] * r['nfr']))
    for d in defs:
        if d.get('icon') == '@small':
            # the def's own small form (variant 0) is its palette icon: an
            # existing sprite, so no index moves (the angel after its halo)
            r = recs[d['id']]
            icon_of[d['id']] = r['spr0'] + r['nvar'] * r['nfr']
            continue
        if 'icon' in d:
            w, h, crow, mrow, grow = _sprite_src(man, d['icon'], 'icon of def %d' % d['id'])
            if w > ICON_W or h > ICON_H:
                raise BuildError('icon %s is %dx%d, over %dx%d' % (d['icon'], w, h, ICON_W, ICON_H))
            i = add(crow, mrow, d['icon'], _cga_frames(grow, 1, h, d['icon'])[0])
            names['ICON_' + cname(d)] = i
            icon_of[d['id']] = i
    names['BANK2'] = len(sprites)
    for d in room:
        place(d)
    for d in defs:
        r = recs[d['id']]
        r['icon'] = icon_of.get(d['id'], 0xFFFF)
        if r['icon'] == 0xFFFF and (r['w'] > ICON_W or r['h'] > ICON_H):
            raise BuildError('def %d (%s) is %dx%d and has no palette icon'
                             % (d['id'], d['name'], r['w'], r['h']))
        if (r['icon'] != 0xFFFF and r['w'] <= ICON_W and r['h'] <= ICON_H
                and 'stamped' not in d.get('flags', [])):
            raise BuildError('def %d (%s) fits a cell; drop its icon' % (d['id'], d['name']))
    names['COUNT'] = len(sprites)
    cells = {}
    for d in defs:
        k = (d['tab'], d['slot'])
        if k in cells:
            raise BuildError('defs %d and %d share tab %d cell %d' % (cells[k], d['id'], *k))
        cells[k] = d['id']
    defrecs = []
    for did in sorted(recs):
        r = recs[did]
        d = r['d']
        defrecs.append(struct.pack('<BBBBBBHBBBBBBH', did, d['category'], r['surf'],
                                   r['flags'], r['nvar'], r['nfr'], r['spr0'], r['w'],
                                   r['h'], r['pivot'][0], r['pivot'][1], d['tab'],
                                   d['slot'], did))
    icons = [recs[did]['icon'] for did in sorted(recs)]
    # colour: two parts at the room tab (SPEC 4.3); mono: one bank
    def pack(lo, hi, mono, with_defs, cga=False):
        uniq = {}
        records = []
        tab = []
        for k, (crow, mrow, label, grow) in enumerate(sprites[lo:hi], lo):
            if cga:
                rb = P.sprite_record_cga(grow if k in effects else cga_keyline(grow), KEY)
            else:
                rb = P.sprite_record(mrow if mono else crow, MONO_KEY if mono else KEY, mono)
            if rb not in uniq:
                uniq[rb] = len(records)
                records.append(rb)
            tab.append(uniq[rb])
        return P.bank(defrecs if with_defs else [], records, tab,
                      icons if with_defs else [], mono)

    n = len(sprites)
    b2 = names['BANK2']
    try:
        colour = [pack(0, b2, False, True), pack(b2, n, False, False)]
        mono = pack(0, n, True, True)
        names['_CGA_BANK'] = pack(0, n, False, True, cga=True)
    except P.PackError as e:
        raise BuildError('decoration bank: %s' % e)
    banks = [colour, mono]
    return banks[0], banks[1], names, recs, sprites


def write_decnames(path, deco):
    """The decoration names: a def's name text id is its def id, an index
    into this table (only the UI includes it)."""
    recs = deco[3]
    L = ['/* xt_decnames.h - GENERATED by tools/os88xmart.py build from',
         ' * apps/xmastree/art/deco.toml.  Do not edit.  A def\'s name text id',
         ' * (XMASTREE-SPEC 5.3 +14) is its def id: xt_dec_name[id]. */',
         '#ifndef XT_DECNAMES_H', '#define XT_DECNAMES_H', '',
         'static const char *const xt_dec_name[39] = {']
    for i in range(39):
        nm = recs[i]['d']['name'] if i in recs else None
        L.append('    %s,%s' % ('"%s"' % nm if nm else '0', '   /* %d */' % i))
    L += ['};', '', '#endif', '']
    text = '\n'.join(L)
    if os.path.exists(path):
        with open(path) as f:
            if f.read() == text:
                return False
    with open(path, 'w') as f:
        f.write(text)
    return True


# ---------------------------------------------------------------- selftest

def cmd_selftest(a):
    # the SPEC 3.3 formula holds for the row counts in use (it is NOT
    # monotonic for every R: R = 253 ends 335, 334)
    for rows in ROWS.values():
        rowmap_check(rows)
    assert rowmap(336) == list(range(336))
    assert rowmap(336) == list(range(336))
    # PNG round trip, every depth
    import tempfile
    for depth, n in ((1, 2), (2, 3), (4, 16), (8, 200)):
        pal = [(i, i, i) for i in range(n)]
        rows = [bytes((x * 7 + y * 3) % n for x in range(37)) for y in range(11)]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 't.png')
            write_indexed(p, 37, 11, pal, rows, depth)
            w, h, pal2, rows2 = read_indexed(p)
            assert (w, h, pal2, rows2) == (37, 11, pal, rows), depth
    # planar layout: pixel 0 is bit 7
    assert planes_of([bytes([1, 0, 0, 0, 0, 0, 0, 2])], 8, 2) == b'\x80\x01'
    assert planes_of([bytes([13, 1, 0, 0, 0, 0, 0, 0])], 8, 1, key=13, mask=True) == b'\x7f\x40'
    # a bank round trip through the independent reader
    sys.path.insert(0, HERE)
    import os88xmpack as P
    import tempfile
    spr = P.sprite_record([bytes([13, 4, 4, 13, 13, 13, 13, 13])] * 3, KEY, False)
    d = struct.pack('<BBBBBBHBBBBBBH', 1, 0, 1 << 4, 0, 1, 1, 0, 8, 3, 1, 0, 0, 0, 1)
    with tempfile.TemporaryDirectory() as td:
        bp = os.path.join(td, 'b.bin')
        with open(bp, 'wb') as f:
            f.write(P.bank([d], [spr], [0], [0xFFFF], False))
        hdr, defs, sp = P.read_bank(bp, 0)
        assert hdr['nsprites'] == 1 and defs[0]['w'] == 8 and sp[0] == (1, 3, 0)
    print('os88xmart selftest: ok (rowmap R=%s, PNG depths 1/2/4/8, planes, bank)'
          % '/'.join(str(r) for r in ROWS.values()))
    return 0


# ---------------------------------------------------------------- record

def cmd_record(a):
    """Re-hash sources after a recorded hand touch-up."""
    man = load_manifest()
    for aid in a.ids:
        rec = man['assets'][aid]
        rec['source_sha256'] = sha256_file(os.path.join(ART, rec['source']))
        rec['mono_sha256'] = sha256_file(os.path.join(ART, rec['mono']))
        rec.setdefault('touchups', []).append(a.note)
    save_manifest(man)
    return 0


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    g = sub.add_parser('gen')
    g.add_argument('name')
    g.add_argument('body')
    g.add_argument('--dry', action='store_true')
    g.set_defaults(fn=cmd_gen)
    d = sub.add_parser('draft')
    d.add_argument('ids', nargs='*')
    d.set_defaults(fn=cmd_draft)
    cg = sub.add_parser('cga')
    cg.add_argument('ids', nargs='*')
    cg.set_defaults(fn=cmd_cga)
    au = sub.add_parser('audit')
    au.set_defaults(fn=cmd_audit)
    th = sub.add_parser('thumbs')
    th.add_argument('ids', nargs='*')
    th.set_defaults(fn=cmd_thumbs)
    pr = sub.add_parser('proc')
    pr.add_argument('ids', nargs='*')
    pr.set_defaults(fn=cmd_proc)
    p = sub.add_parser('preview')
    p.add_argument('ids', nargs='*')
    p.add_argument('--prefix', default='art')
    p.add_argument('--cols', type=int, default=4)
    p.add_argument('--composite', action='append',
                   help='NAME=ROOM,TREE,sprite@x@ybottom,...')
    p.set_defaults(fn=cmd_preview)
    b = sub.add_parser('build')
    b.add_argument('--report')
    b.add_argument('--out', help='write the XM*.XPK packs here')
    b.add_argument('--ids', help='write the generated xt_ids.h here')
    b.add_argument('--opt', action='store_true', help='optimal LZ4 parse (slow)')
    b.add_argument('--strict', action='store_true', help='every room and tree present')
    b.add_argument('--quiet', action='store_true')
    b.set_defaults(fn=cmd_build)
    s = sub.add_parser('selftest')
    s.set_defaults(fn=cmd_selftest)
    r = sub.add_parser('record')
    r.add_argument('ids', nargs='+')
    r.add_argument('--note', required=True)
    r.set_defaults(fn=cmd_record)
    a = ap.parse_args(argv)
    return a.fn(a)


_fit_icons()


if __name__ == '__main__':
    sys.exit(main())
