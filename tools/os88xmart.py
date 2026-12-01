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
    """Parity-preserving row decimation: destination row d shows source row
    s(d), s nearest to d*src/rows with s == d (mod 2), strictly increasing.

    Exactness: the nearest same-parity row to t = d*src/rows is within 1.0
    of t; monotonicity can force a step of 2 past it, so the bound is 1.5.
    """
    out = []
    prev = -1
    for d in range(rows):
        t = d * src / rows
        # nearest integer with parity d to t
        s = int(round((t - (d & 1)) / 2.0)) * 2 + (d & 1)
        while s <= prev:
            s += 2
        if s > src - 1:
            s -= 2
        out.append(s)
        prev = s
    return out


def rowmap_check(rows, src=ROOM_H):
    m = rowmap(rows, src)
    assert len(m) == rows
    for d, s in enumerate(m):
        assert s % 2 == d % 2, (rows, d, s)
        assert 0 <= s < src, (rows, d, s)
        assert abs(s - d * src / rows) <= 1.5, (rows, d, s, d * src / rows)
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
              (4, 6), (12, 14), (7, 14), (9, 15), (7, 11), (9, 7), (1, 0),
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
        self.cands = cands
        mix = np.array([(lin[i] + lin[j]) / 2 for i, j in cands])
        self.clab = lin_to_lab(mix)
        self.contrast = np.array([self.pair_contrast(lab[i], lab[j])
                                  for i, j in cands])
        self.lab = lab
        self.lam = cfg.get('pair_penalty', 0.15)
        self.black_bias = cfg.get('black_bias', 0.7)
        self.single_bonus = cfg.get('single_bonus', 4.0)

    @staticmethod
    def pair_contrast(p, q):
        """How visible a 2x2 checker of p and q is: luminance difference
        dominates (a yellow/white checker reads as cream, black/white as
        noise)."""
        dL = p[0] - q[0]
        dab = (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2
        return float((dL * dL + 0.12 * dab) ** 0.5)

    def cost(self, meanlab):
        """meanlab (H,W,3) -> label (H,W) index into self.cands."""
        np = self.np
        d = np.linalg.norm(meanlab[..., None, :] - self.clab[None, None], axis=-1)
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
    return labels, opaque, q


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


def mono_twin(labels, opaque, q, cfg):
    """A DESIGNED 1bpp twin: per-region luminance level -> a 2x2 pattern
    (white / 75 / 50 / 25 / black), black outlines where two regions of
    clearly different colour would otherwise share a pattern."""
    np = _np()
    h, w = labels.shape
    Lc = q.clab[:, 0]
    cuts = cfg.get('mono_cuts', [22, 42, 60, 80])
    lev = np.searchsorted(np.array(cuts), Lc[labels])   # 0 black .. 4 white
    # force pure black / white singles
    k0 = q.cands.index((0, 0))
    lev = np.where(labels == k0, 0, lev)
    if (15, 15) in q.cands:
        lev = np.where(labels == q.cands.index((15, 15)), 4, lev)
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
            hit = oa & (A != B) & (np.abs(la - lb) <= cfg.get('mono_edge_lev', 0)) & (de > edge_de)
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


def draft_room(aid, cfg, master):
    np = _np()
    rgb = load_master(master, cfg)
    H, W = rgb.shape[:2]
    box = cfg.get('crop')
    if not box:
        cw = H * 4 // 3
        x0 = (W - cw) // 2
        box = [x0, 0, x0 + cw, H]
    alpha = np.ones((H, W))
    labels, opaque, q = quantise(rgb, alpha, ROOM_W, ROOM_H, box, cfg)
    labels = despeckle(labels, opaque, q, cfg)
    labels = smooth(labels, opaque, q, cfg)
    idx = render_labels(labels, opaque, q)
    mono, _ = mono_twin(labels, opaque, q, cfg)
    out = os.path.join(ART, 'rooms', aid)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_pair(out, idx, mono)
    return {'crop': list(map(int, box)), 'size': [ROOM_W, ROOM_H]}


def draft_sprite(aid, cfg, master, folder):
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
    if 'width' in cfg:          # an explicit width stretches (rarely wanted)
        tw = cfg['width']
    W = ceil8(tw + 2)          # room for the mono halo at both sides
    frames_idx = []
    frames_mono = []
    for (x0, y0, x1, y1) in boxes:
        # bottom-centre pivot: content bottom at the canvas bottom, centred
        cx = (x0 + x1) / 2.0
        sw = W / scale
        sh = th / scale
        box = [cx - sw / 2, y1 - sh, cx + sw / 2, y1]
        # pad the master so the box may extend past it (key outside)
        P = int(max(0, -box[0], -box[1], box[2] - rgb.shape[1], box[3] - rgb.shape[0])) + 2
        prgb = np.pad(rgb, ((P, P), (P, P), (0, 0)), mode='edge')
        palpha = np.pad(alpha, P)
        box = [box[0] + P, box[1] + P, box[2] + P, box[3] + P]
        labels, opaque, q = quantise(prgb, palpha, W, th, box, cfg)
        opaque = clean_alpha(opaque)
        labels = despeckle(labels, opaque, q, cfg)
        labels = smooth(labels, opaque, q, dict(cfg, smooth=cfg.get('smooth', 1)))
        idx = render_labels(labels, opaque, q)
        mono, _ = mono_twin(labels, opaque, q, dict({'mono_cuts': [22, 66, 84, 97]}, **cfg))
        frames_idx.append(idx)
        frames_mono.append(mono)
    idx = np.concatenate(frames_idx, axis=0)
    mono = np.concatenate(frames_mono, axis=0)
    out = os.path.join(ART, folder, aid)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_pair(out, idx, mono)
    return {'size': [W, th], 'frames': nfr, 'scale': round(scale, 5),
            'boxes': [list(map(int, b)) for b in boxes]}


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
        rec['overrides'] = {k: v for k, v in cfg.items() if k != 'master'}
        rec['master'], rec['master_committed_sha256'] = commit_master(aid, mp)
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
            anc = meta_r.get('tree', {'cx': 160, 'floor_y': 312})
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
    t = meta.get('tree')
    if t:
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
    if 'stand_top' not in out:
        # the lowest row of real canopy: >= 30% of the widest foliage row
        # (a green metal stand is foliage-coloured but narrow)
        cnt = [sum(1 for v in r if v in fol) for r in rows]
        lim = max(4, max(cnt) * 3 // 10)
        st = h
        for y in range(h - 1, -1, -1):
            if cnt[y] >= lim:
                st = y + 1
                break
        out['stand_top'] = st
    if 'topper' not in out:
        for y in range(h):
            xs = [x for x, v in enumerate(rows[y]) if v != KEY]
            if xs:
                out['topper'] = [[(xs[0] + xs[-1]) // 2, y]]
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
    meta = tree_meta(idx, meta)
    st = meta['stand_top']
    fol = meta['foliage']
    g = canopy_grid_sel(idx, st, fol)
    for cy in range(g.shape[0]):
        for cx in range(g.shape[1]):
            if g[cy, cx]:
                d.rectangle((cx * 4 * scale, cy * 4 * scale, (cx + 1) * 4 * scale - 1,
                             (cy + 1) * 4 * scale - 1), outline=(255, 255, 0, 110))
    d.line((0, st * scale, w * scale, st * scale), fill=(255, 0, 0, 255))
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
        want = MONO_PAL if kind == 'spr-m' else MONO_PAL[:2]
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
                    check_tree_meta(aid, tmeta.get(aid), crow)
            report.append({'id': aid, 'w': w, 'h': h,
                           'colour_raw': len(craw), 'colour_lz4': lz4_size(craw, a.opt),
                           'mono_raw': len(mraw), 'mono_lz4': lz4_size(mraw, a.opt)})
        except BuildError as e:
            errs.append(str(e))
    for ids, what in ((ROOM_IDS, 'room'), (TREE_IDS, 'tree')):
        missing = [i for i in ids if i not in assets]
        if missing and a.strict:
            errs.append('missing %s sources: %s' % (what, ' '.join(missing)))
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
    t = m.get('tree')
    if not t:
        raise BuildError('%s: no tree anchor' % aid)
    if not _inside(t['cx'], t['floor_y'], ROOM_W, ROOM_H):
        raise BuildError('%s: tree anchor off the room' % aid)
    if t['floor_y'] - t.get('clear_h', 0) < 0:
        raise BuildError('%s: tree clear_h runs off the top' % aid)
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


# ---------------------------------------------------------------- selftest

def cmd_selftest(a):
    for rows in list(ROWS.values()) + list(range(100, 337)):
        rowmap_check(rows)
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
    print('os88xmart selftest: ok (rowmap for %d row counts, PNG depths 1/2/4/8, planes)'
          % (len(ROWS) + 237))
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
    p = sub.add_parser('preview')
    p.add_argument('ids', nargs='*')
    p.add_argument('--prefix', default='art')
    p.add_argument('--cols', type=int, default=4)
    p.add_argument('--composite', action='append',
                   help='NAME=ROOM,TREE,sprite@x@ybottom,...')
    p.set_defaults(fn=cmd_preview)
    b = sub.add_parser('build')
    b.add_argument('--report')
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


if __name__ == '__main__':
    sys.exit(main())
