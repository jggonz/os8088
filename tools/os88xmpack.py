#!/usr/bin/env python3
"""os88xmpack.py - XMASTREE runtime records and pack files (stdlib only).

The writer half is a library for `tools/os88xmart.py build`; the reader
half is an INDEPENDENT second reader of the same bytes (XMASTREE-SPEC 4.4):

    python3 tools/os88xmpack.py check build/XMBASE.XPK [...]   # verify
    python3 tools/os88xmpack.py dump  build/XMBASE.XPK         # directory

Formats (XMASTREE-SPEC section 4, all little-endian):
  4.1 sprite record   db wb, db flags (bit0 mono), dw h, then per row:
                      colour: wb mask + 4 x wb planes; mono: wb mask + wb ink
  4.4 pack file       sector 0 header + directory, 512-aligned records
  4.5 room meta       656 bytes
  4.6 tree meta       <= 1,280 bytes
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

MAGIC = b'XMPK'
FORMAT = 1
PACK_IDS = {'XMBASE': 1, 'XMROOM1': 2, 'XMROOM2': 3, 'XMMONO': 4}
KIND_ROOM, KIND_TREE = 1, 2
DEPTH_COLOUR, DEPTH_MONO = 0, 1
REC_MAX = 65024
DIR_MAX = 62
ROOMMETA_MAX = 1024
TREEMETA_MAX = 1280
ROOM_W, ROOM_H = 448, 336
PLANE = 56 * 336            # 18,816


def fletcher16(data):
    """Fletcher-16: two running sums mod 255, result (s2 << 8) | s1."""
    s1 = s2 = 0
    for b in data:
        s1 = (s1 + b) % 255
        s2 = (s2 + s1) % 255
    return (s2 << 8) | s1


def _lz():
    sys.path.insert(0, HERE)
    import os88lz
    return os88lz


# ---------------------------------------------------------------- records

def sprite_record(rows, key, mono):
    """4.1 from index rows (colour: EGA indices, key 13; mono: 0 black,
    1 white, key 2).  Width must be a multiple of 8."""
    h = len(rows)
    w = len(rows[0])
    if w % 8 or not 1 <= w // 8 <= 56 or not 1 <= h <= 336:
        raise ValueError('sprite %dx%d out of range' % (w, h))
    wb = w // 8
    out = bytearray(struct.pack('<BBH', wb, 1 if mono else 0, h))
    for r in rows:
        mask = bytearray(wb)
        planes = [bytearray(wb) for _ in range(1 if mono else 4)]
        for x in range(w):
            v = r[x]
            if v == key:
                continue
            bit = 0x80 >> (x & 7)
            mask[x >> 3] |= bit
            if mono:
                if v == 1:
                    planes[0][x >> 3] |= bit
            else:
                for k in range(4):
                    if (v >> k) & 1:
                        planes[k][x >> 3] |= bit
        out += mask
        for p in planes:
            out += p
    return bytes(out)


def planes_of(rows, w, nplanes):
    """Opaque plane-major picture (3.5): plane k at k * wb * h."""
    out = bytearray()
    for k in range(nplanes):
        for r in rows:
            for x0 in range(0, w, 8):
                b = 0
                for i in range(8):
                    b = (b << 1) | ((r[x0 + i] >> k) & 1)
                out.append(b)
    return bytes(out)


def room_meta(rid, meta, glass_box, grid):
    """4.5: 656 bytes."""
    heat = meta.get('heat', {'kind': 'none'})
    flags = 0
    if heat.get('kind', 'none') != 'none':
        flags |= 1
        if heat['kind'] == 'stove':
            flags |= 2
    anchors = meta['tree']
    shelves = meta.get('shelf', [])
    out = bytearray(struct.pack('<BBBB', rid, flags, len(anchors), len(shelves)))
    for i in range(3):
        a = anchors[i] if i < len(anchors) else {'cx': 0, 'floor_y': 0}
        out += struct.pack('<HH', a['cx'], a['floor_y'])
    op = heat.get('opening', [0, 0, 0, 0]) if flags else [0, 0, 0, 0]
    out += struct.pack('<HHHH', *op)
    gx, gy, gwb, gh = glass_box
    out += struct.pack('<HHBBH', gx, gy, gwb, 0, gh)
    for i in range(6):
        s = shelves[i] if i < len(shelves) else {'x1': 0, 'x2': 0, 'y': 0}
        out += struct.pack('<HHH', s['x1'], s['x2'], s['y'])
    g = bytearray(588)
    for i, v in enumerate(grid):
        g[i >> 2] |= (v & 3) << ((i & 3) * 2)
    out += g
    assert len(out) == 656
    return bytes(out)


def tree_meta(tid, w, h, tm, grid, gw, gh):
    """4.6.  tm: pivot, stand_y, topper[], drape[], string[], small."""
    tops = tm['topper'][:2]
    drapes = tm.get('drape', [])[:5]
    strings = tm.get('string', [])[:4]
    out = bytearray(struct.pack('<BBHH', tid, 1 if tm.get('small') else 0, w, h))
    out += struct.pack('<HHH', tm['pivot'][0], tm['pivot'][1], tm['stand_y'])
    out += struct.pack('<BBBB', len(tops), len(drapes), len(strings), 0)
    for i in range(2):
        x, y = tops[i] if i < len(tops) else (0, 0)
        out += struct.pack('<HH', x, y)
    out += struct.pack('<BB', gw, gh)
    bits = bytearray((gw * gh + 7) // 8)
    for i, v in enumerate(grid):
        if v:
            bits[i >> 3] |= 1 << (i & 7)
    out += bits
    for path in drapes + strings:
        pts = path[:40]
        out.append(len(pts))
        for x, y in pts:
            out += struct.pack('<BB', x, y // 2)
    if len(out) > TREEMETA_MAX:
        raise ValueError('T%02d meta %d bytes > %d' % (tid, len(out), TREEMETA_MAX))
    return bytes(out)


CACHE = None        # a directory for packed chunks, keyed by SHA-256 of raw


def lz4_cached(raw):
    """The optimal-parse LZ4 block of raw (slow: ~3 s a plane), cached by
    content so a rebuild only packs what changed.  Deterministic either
    way: the cache holds exactly what lz4_compress returns."""
    import hashlib
    if CACHE:
        key = os.path.join(CACHE, hashlib.sha256(raw).hexdigest() + '.lz4')
        if os.path.exists(key):
            with open(key, 'rb') as f:
                return f.read()
    out = _lz().lz4_compress(raw)
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        with open(key + '.tmp', 'wb') as f:
            f.write(out)
        os.replace(key + '.tmp', key)
    return out


def record(meta, chunks):
    """4.4 record: checksum, meta length, chunk table, meta, LZ4 chunks."""
    packed = [lz4_cached(c) for c in chunks]
    if len(chunks) > 6:
        raise ValueError('too many chunks')
    body = bytearray(struct.pack('<HBB', len(meta), len(chunks), 0))
    for c, p in zip(chunks, packed):
        if len(c) > REC_MAX:
            raise ValueError('chunk %d bytes > %d' % (len(c), REC_MAX))
        body += struct.pack('<HH', len(p), len(c))
    body += meta
    for p in packed:
        body += p
    rec = struct.pack('<H', fletcher16(body)) + bytes(body)
    if len(rec) > REC_MAX:
        raise ValueError('record %d bytes > %d' % (len(rec), REC_MAX))
    return rec


def write_pack(path, pack_id, stamp, entries):
    """entries: [(kind, id, depth, record bytes)] in directory order."""
    if len(entries) > DIR_MAX:
        raise ValueError('%d entries > %d' % (len(entries), DIR_MAX))
    hdr = bytearray(512)
    hdr[0:4] = MAGIC
    hdr[4] = FORMAT
    hdr[5] = pack_id
    struct.pack_into('<HH', hdr, 6, stamp, len(entries))
    body = bytearray()
    sector = 1
    for i, (kind, iid, depth, rec) in enumerate(entries):
        struct.pack_into('<BBBBHH', hdr, 16 + 8 * i, kind, iid, depth, 0, sector, len(rec))
        pad = (-len(rec)) % 512
        body += rec + bytes(pad)
        sector += (len(rec) + pad) // 512
    struct.pack_into('<H', hdr, 10, fletcher16(hdr))
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(bytes(hdr) + bytes(body))
    os.replace(tmp, path)
    return 512 + len(body)


# ---------------------------------------------------------------- reader

class PackError(Exception):
    pass


def read_pack(path, want_id=None, want_stamp=None):
    """Independent reader: verifies everything 4.4 says a reader checks and
    decodes every chunk.  Returns (header dict, [entry dicts])."""
    lz = _lz()
    with open(path, 'rb') as f:
        data = f.read()
    if len(data) < 512 or len(data) % 512:
        raise PackError('%s: size %d is not whole sectors' % (path, len(data)))
    hdr = bytearray(data[:512])
    if bytes(hdr[0:4]) != MAGIC:
        raise PackError('%s: bad magic' % path)
    if hdr[4] != FORMAT:
        raise PackError('%s: format %d' % (path, hdr[4]))
    pid = hdr[5]
    stamp, n, ck = struct.unpack_from('<HHH', hdr, 6)
    if want_id is not None and pid != want_id:
        raise PackError('%s: pack id %d, want %d' % (path, pid, want_id))
    if want_stamp is not None and stamp != want_stamp:
        raise PackError('%s: stamp %04X, want %04X' % (path, stamp, want_stamp))
    z = bytearray(hdr)
    z[10:12] = b'\0\0'
    if fletcher16(z) != ck:
        raise PackError('%s: header checksum' % path)
    if n > DIR_MAX:
        raise PackError('%s: %d entries' % (path, n))
    ents = []
    for i in range(n):
        kind, iid, depth, _z, sec, ln = struct.unpack_from('<BBBBHH', hdr, 16 + 8 * i)
        if kind not in (KIND_ROOM, KIND_TREE) or not 1 <= iid <= 16 or depth not in (0, 1):
            raise PackError('%s: entry %d: kind %d id %d depth %d' % (path, i, kind, iid, depth))
        off = sec * 512
        if sec < 1 or off + ln > len(data) or ln > REC_MAX or ln < 6:
            raise PackError('%s: entry %d out of the file' % (path, i))
        rec = data[off:off + ln]
        if fletcher16(rec[2:]) != struct.unpack_from('<H', rec, 0)[0]:
            raise PackError('%s: entry %d record checksum' % (path, i))
        mlen, nch, _ = struct.unpack_from('<HBB', rec, 2)
        if nch > 6:
            raise PackError('%s: entry %d: %d chunks' % (path, i, nch))
        p = 6 + 4 * nch
        meta = rec[p:p + mlen]
        p += mlen
        chunks = []
        for c in range(nch):
            pl, ul = struct.unpack_from('<HH', rec, 6 + 4 * c)
            blk = rec[p:p + pl]
            if len(blk) != pl:
                raise PackError('%s: entry %d chunk %d truncated' % (path, i, c))
            raw = lz.lz4_decompress(blk, ul)
            if len(raw) != ul:
                raise PackError('%s: entry %d chunk %d decodes to %d' % (path, i, c, len(raw)))
            chunks.append(raw)
            p += pl
        if p != ln:
            raise PackError('%s: entry %d: %d trailing bytes' % (path, i, ln - p))
        e = {'kind': kind, 'id': iid, 'depth': depth, 'sector': sec, 'length': ln,
             'meta': meta, 'chunks': chunks}
        check_entry(path, i, e)
        ents.append(e)
    return {'id': pid, 'stamp': stamp, 'n': n}, ents


def check_entry(path, i, e):
    where = '%s: entry %d (%s %02d %s)' % (path, i, 'room' if e['kind'] == 1 else 'tree',
                                          e['id'], 'mono' if e['depth'] else 'colour')
    meta, chunks = e['meta'], e['chunks']
    if e['kind'] == KIND_ROOM:
        if len(meta) != 656 or meta[0] != e['id']:
            raise PackError(where + ': room meta')
        nanc, nsh = meta[2], meta[3]
        if not 1 <= nanc <= 3 or nsh > 6:
            raise PackError(where + ': anchors/shelves')
        gx, gy, gwb, _z, gh = struct.unpack_from('<HHBBH', meta, 24)
        if gx % 8 or gwb * gh > 8192:
            raise PackError(where + ': glass box')
        nplanes = 1 if e['depth'] else 4
        if len(chunks) != nplanes + 1:
            raise PackError(where + ': chunk count')
        for c in chunks[:nplanes]:
            if len(c) != PLANE:
                raise PackError(where + ': plane size %d' % len(c))
        if len(chunks[-1]) != gwb * gh:
            raise PackError(where + ': glass mask size')
    else:
        if len(meta) > TREEMETA_MAX or meta[0] != e['id']:
            raise PackError(where + ': tree meta')
        w, h = struct.unpack_from('<HH', meta, 2)
        if w % 8 or w > 240 or h > 272:
            raise PackError(where + ': tree size %dx%d' % (w, h))
        if len(chunks) != 1:
            raise PackError(where + ': chunk count')
        spr = chunks[0]
        wb, fl, sh = struct.unpack_from('<BBH', spr, 0)
        if wb * 8 != w or sh != h or (fl & 1) != e['depth']:
            raise PackError(where + ': sprite header')
        per = wb * (2 if e['depth'] else 5)
        if len(spr) != 4 + per * h:
            raise PackError(where + ': sprite size')
        # pre-masked: a plane/ink bit is 0 wherever the mask bit is 0
        for y in range(h):
            r = spr[4 + y * per:4 + (y + 1) * per]
            m = r[:wb]
            for k in range(1, per // wb):
                pl = r[k * wb:(k + 1) * wb]
                if any(pl[j] & ~m[j] & 0xFF for j in range(wb)):
                    raise PackError(where + ': row %d not pre-masked' % y)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2 or argv[0] not in ('check', 'dump'):
        print(__doc__)
        return 2
    rc = 0
    for p in argv[1:]:
        try:
            hdr, ents = read_pack(p)
        except PackError as e:
            print('os88xmpack: %s' % e, file=sys.stderr)
            rc = 1
            continue
        if argv[0] == 'dump':
            print('%s: pack %d stamp %04X, %d entries, %d bytes' %
                  (p, hdr['id'], hdr['stamp'], hdr['n'], os.path.getsize(p)))
            for e in ents:
                print('  %s %02d %-6s sector %4d  %6d B  meta %4d  chunks %s' % (
                    'room' if e['kind'] == 1 else 'tree', e['id'],
                    'mono' if e['depth'] else 'colour', e['sector'], e['length'],
                    len(e['meta']), [len(c) for c in e['chunks']]))
        else:
            print('%s: ok (%d entries)' % (p, hdr['n']))
    return rc


if __name__ == '__main__':
    sys.exit(main())
