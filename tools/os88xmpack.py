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
  4.7 thumbnails      word-offset directory, then db wb, db 0, dw h + planes
  4.3 sprite bank     'XB' header, 16-byte defs, sprite table, icons table,
                      then sprite records (XTDECC.BIN colour, XTDECM.BIN mono)

    python3 tools/os88xmpack.py bank build/xmastree   # XTDECC/XTDECR/XTDECM together
    python3 tools/os88xmpack.py thumbs build/xmastree/XTTH*.BIN   # 4.7 parts
"""

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

MAGIC = b'XMPK'
FORMAT = 1
PACK_IDS = {'XMBASE': 1, 'XMROOM1': 2, 'XMROOM2': 3, 'XMMONO': 4, 'XMCGA': 5, 'XMSTART': 6}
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
        if kind not in (KIND_ROOM, KIND_TREE) or not 1 <= iid <= 16 or depth not in (0, 1, 2) \
                or (depth == 2) != (pid == PACK_IDS['XMCGA']):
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
                                          e['id'], ('colour', 'mono', 'cga')[e['depth']])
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
        nplanes = (4, 1, 1)[e['depth']]
        if len(chunks) != nplanes + 1:
            raise PackError(where + ': chunk count')
        for c in chunks[:nplanes]:
            if len(c) != (CGA_PIC if e['depth'] == 2 else PLANE):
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
        if e['depth'] == 2:
            if wb * 4 != cga_w(w) or sh != cga_h(h) or fl != 2:
                raise PackError(where + ': cga sprite header')
        elif wb * 8 != w or sh != h or (fl & 1) != e['depth']:
            raise PackError(where + ': sprite header')
        h = sh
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


# ---------------------------------------------------------------- 14.2 colour CGA

CGA_PIC = 80 * 200          # 16,000: 320 x 200 at 2 bits a pixel, linear rows
CGA_OF = {0: 0, 10: 1, 12: 2, 14: 3}     # source EGA index -> palette-0 colour


def cga_w(w):
    return (w * 5 + 6) // 7 + 3 & ~3


def cga_h(h):
    return (h * 25 + 21) // 42


def _cga_byte(vals):
    b = 0
    for v in vals:
        b = (b << 2) | v
    return b


def cga_picture(rows):
    """A 320 x 200 room: 2 bits a pixel, leftmost pixel in bits 7-6,
    linear rows (the CGA interleave is applied when the picture is put on
    the screen, SPEC 14.2)."""
    if len(rows) != 200 or len(rows[0]) != 320:
        raise ValueError('a CGA room is 320 x 200')
    out = bytearray()
    for r in rows:
        for x0 in range(0, 320, 4):
            out.append(_cga_byte(CGA_OF[r[x0 + i]] for i in range(4)))
    return bytes(out)


def sprite_record_cga(rows, key):
    """The 2bpp twin of 4.1: db wb, db flags (bit1), dw h; per row wb mask
    bytes (two bits a pixel, both set where drawn) then wb colour bytes,
    pre-masked."""
    h = len(rows)
    w = len(rows[0])
    if w % 4 or not 1 <= w // 4 <= 80 or not 1 <= h <= 200:
        raise ValueError('cga sprite %dx%d out of range' % (w, h))
    wb = w // 4
    out = bytearray(struct.pack('<BBH', wb, 2, h))
    for r in rows:
        m = bytearray()
        c = bytearray()
        for x0 in range(0, w, 4):
            px = r[x0:x0 + 4]
            m.append(_cga_byte(0 if v == key else 3 for v in px))
            c.append(_cga_byte(0 if v == key else CGA_OF[v] for v in px))
        out += m + c
    return bytes(out)


# ---------------------------------------------------------------- 4.3 banks

BANK_MAX = 65024
DEF_SIZE = 16
BANK_HDR = 12


def bank(defs, records, sprtab, icons, mono):
    """4.3: defs = [16-byte def records sorted by id], records = [unique
    sprite record bytes], sprtab = [record index per sprite], icons =
    [sprite index or 0xFFFF per def].  Identical records are stored once
    and shared through the sprite table.  XTDECR.BIN is a bank with no
    defs (and so no icons) whose sprite table starts at XT_SPR_BANK2."""
    ndefs = len(defs)
    defs_off = BANK_HDR
    sprtab_off = defs_off + DEF_SIZE * ndefs
    icons_off = sprtab_off + 2 * len(sprtab)
    p = icons_off + 2 * ndefs
    offs = []
    body = bytearray()
    for r in records:
        if (p + len(body)) & 1:
            body.append(0)
        offs.append(p + len(body))
        body += r
    if p + len(body) > 0xFFFF:
        raise PackError('bank would be %d bytes' % (p + len(body)))
    out = bytearray(b'XB' + bytes([1, ndefs]))
    out += struct.pack('<HHHH', len(sprtab), defs_off, sprtab_off, icons_off)
    for d in defs:
        assert len(d) == DEF_SIZE
        out += d
    for i in sprtab:
        out += struct.pack('<H', offs[i])
    for i in icons:
        out += struct.pack('<H', i)
    out += body
    return bytes(out)


def read_bank(path, mono=None, first=0, total=None):
    """Independent reader for 4.3: header, every def's fields against the
    sprite table, every record pre-masked, every icon in a 48 x 40 cell.
    `first` is the global index of the bank's sprite 0 (XT_SPR_BANK2 for
    XTDECR.BIN) and `total` the count over every bank of this depth.
    Returns (header dict, [def dicts], [sprite (wb, h, mono) per index])."""
    with open(path, 'rb') as f:
        b = f.read()
    if len(b) > BANK_MAX:
        raise PackError('%s: %d bytes, over %d' % (path, len(b), BANK_MAX))
    if b[:2] != b'XB' or b[2] != 1:
        raise PackError('%s: bad magic/version' % path)
    ndefs = b[3]
    nspr, doff, soff, ioff = struct.unpack_from('<HHHH', b, 4)
    if doff != BANK_HDR or soff != doff + 16 * ndefs or ioff != soff + 2 * nspr:
        raise PackError('%s: table offsets' % path)
    total = first + nspr if total is None else total
    if first and ndefs:
        raise PackError('%s: a second colour bank carries no defs' % path)
    if first + nspr > total:
        raise PackError('%s: sprites %d+%d past the total %d' % (path, first, nspr, total))
    end_tables = ioff + 2 * ndefs
    sprites = []
    for i in range(nspr):
        o = struct.unpack_from('<H', b, soff + 2 * i)[0]
        if o < end_tables or o + 4 > len(b):
            raise PackError('%s: sprite %d offset %d' % (path, i, o))
        wb, fl, h = struct.unpack_from('<BBH', b, o)
        m = 2 if fl & 2 else fl & 1
        if mono is not None and m != mono:
            raise PackError('%s: sprite %d depth flag %d' % (path, i, m))
        per = wb * (5 if m == 0 else 2)
        if not 1 <= wb <= 64 or not 1 <= h <= 255 or o + 4 + per * h > len(b):
            raise PackError('%s: sprite %d %dx%d runs out' % (path, i, wb * 8, h))
        for y in range(h):
            r = b[o + 4 + y * per:o + 4 + (y + 1) * per]
            mk = r[:wb]
            for k in range(1, per // wb):
                pl = r[k * wb:(k + 1) * wb]
                if any(pl[j] & ~mk[j] & 0xFF for j in range(wb)):
                    raise PackError('%s: sprite %d row %d not pre-masked' % (path, i, y))
        if not any(b[o + 4 + y * per + j] for y in range(h) for j in range(wb)):
            raise PackError('%s: sprite %d is empty' % (path, i))
        sprites.append((wb, h, m))
    defs = []
    last = 0
    for k in range(ndefs):
        d = b[doff + 16 * k:doff + 16 * (k + 1)]
        (did, cat, surf, fl, nvar, nfr, spr0, w, h, px, py, tab, slot,
         tx) = struct.unpack('<BBBBBBHBBBBBBH', d)
        where = '%s: def %d' % (path, did)
        if did <= last:
            raise PackError(where + ': ids not ascending')
        last = did
        if cat > 2 or not surf or fl & 0xF0 or nvar < 1 or nfr < 1:
            raise PackError(where + ': category/surfaces/flags/counts')
        top = spr0 + nvar * nfr * (2 if surf & 0x20 else 1)
        if top > total:
            raise PackError(where + ': sprites %d..%d past %d' % (spr0, top - 1, total))
        for s_ in range(spr0, spr0 + nvar * nfr):
            if not first <= s_ < first + nspr:
                continue
            s_ -= first
            if (sprites[s_][2] == 2 and (sprites[s_][0] * 4, sprites[s_][1]) != (cga_w(w), cga_h(h))) \
                    or (sprites[s_][2] != 2 and (sprites[s_][0] * 8 != w or sprites[s_][1] != h)):
                raise PackError(where + ': sprite %d is %dx%d, def says %dx%d' %
                                (s_, sprites[s_][0] * 8, sprites[s_][1], w, h))
        if px >= w or py >= h:
            raise PackError(where + ': pivot %d,%d outside %dx%d' % (px, py, w, h))
        if tab > 2:
            raise PackError(where + ': tab %d' % tab)
        ic = struct.unpack_from('<H', b, ioff + 2 * k)[0]
        if ic == 0xFFFF:
            if w > 48 or h > 40:
                raise PackError(where + ': %dx%d needs a palette icon' % (w, h))
        elif ic >= total or (first <= ic < first + nspr and (
                (sprites[ic - first][2] != 2 and (sprites[ic - first][0] * 8 > 48 or
                                                  sprites[ic - first][1] > 40)) or
                (sprites[ic - first][2] == 2 and (sprites[ic - first][0] * 4 > cga_w(48) or
                                                  sprites[ic - first][1] > cga_h(40))))):
            raise PackError(where + ': icon sprite %d' % ic)
        defs.append({'id': did, 'category': cat, 'surfaces': surf, 'flags': fl,
                     'nvar': nvar, 'nframes': nfr, 'spr0': spr0, 'w': w, 'h': h,
                     'pivot': (px, py), 'tab': tab, 'slot': slot, 'name_tx': tx,
                     'icon': ic})
    cells = set()
    for d in defs:
        if (d['tab'], d['slot']) in cells:
            raise PackError('%s: two defs in tab %d cell %d' % (path, d['tab'], d['slot']))
        cells.add((d['tab'], d['slot']))
    return {'ndefs': ndefs, 'nsprites': nspr, 'first': first, 'total': total,
            'size': len(b)}, defs, sprites


def read_bank_set(cpath, rpath, mpath):
    """The three decoration banks together (SPEC 4.3): XTDECC's defs are
    checked against the sprites of both colour parts, XTDECM's against its
    own; both depths have the same sprite count and the same defs."""
    with open(rpath, 'rb') as f:
        nr = struct.unpack_from('<H', f.read(6), 4)[0]
    with open(cpath, 'rb') as f:
        nc = struct.unpack_from('<H', f.read(6), 4)[0]
    total = nc + nr
    hc, dc, sc = read_bank(cpath, 0, 0, total)
    hr, dr, sr = read_bank(rpath, 0, nc, total)
    hm, dm, sm = read_bank(mpath, 1, 0, None)
    if hm['nsprites'] != total:
        raise PackError('%s: %d sprites, the colour parts %d' % (mpath, hm['nsprites'], total))
    if dc != dm:
        raise PackError('%s and %s: the def tables differ' % (cpath, mpath))
    allc = sc + sr
    for d in dc:
        for i in range(d['spr0'], d['spr0'] + d['nvar'] * d['nframes']):
            if allc[i][:2] != (d['w'] // 8, d['h']):
                raise PackError('def %d: colour sprite %d is %dx%d' % (
                    d['id'], i, allc[i][0] * 8, allc[i][1]))
    for i, (a, m) in enumerate(zip(allc, sm)):
        if a[:2] != m[:2]:
            raise PackError('sprite %d: colour %dx%d, mono %dx%d' % (
                i, a[0] * 8, a[1], m[0] * 8, m[1]))
    return hc, hr, hm


def read_bank_cga(path, defs_from):
    """XTDEC4.BIN: the whole catalog at depth 2, the same defs and sprite
    count as XTDECM.BIN."""
    hm, dm, sm = read_bank(defs_from, 1)
    h4, d4, s4 = read_bank(path, 2)
    if d4 != dm or h4['nsprites'] != hm['nsprites']:
        raise PackError('%s: defs or sprite count differ from %s' % (path, defs_from))
    return h4


# ---------------------------------------------------------------- 4.7 thumbs

THUMB_SIZES = {('XTTHR1', 0): (128, 96, 4, 8), ('XTTHR2', 0): (128, 96, 4, 8),
               ('XTTHT1', 0): (96, 96, 4, 8), ('XTTHT2', 0): (96, 96, 4, 8)}


def thumb_record(rows, w, nplanes):
    """db wb, db 0, dw h, then nplanes planes of wb x h (plane-major,
    bit 7 = leftmost): an opaque picture."""
    h = len(rows)
    out = bytearray(struct.pack('<BBH', w // 8, 0, h))
    out += planes_of(rows, w, nplanes)
    return bytes(out)


def thumb_part(pics):
    n = len(pics)
    off = 2 * n
    d = bytearray()
    body = bytearray()
    for pic in pics:
        d += struct.pack('<H', off + len(body))
        body += pic
    return bytes(d + body)


def read_thumbs(path):
    """Independent reader for 4.7: the part's name says what it holds
    (XTTHR1/2: 8 rooms 128 x 96 colour; XTTHT1/2: 8 trees 96 x 96 colour;
    XTTHM: 16 rooms then 16 trees, mono)."""
    with open(path, 'rb') as f:
        b = f.read()
    name = os.path.basename(path).split('.')[0].upper()
    if name == 'XTTHM':
        want = [(128, 96, 1)] * 16 + [(96, 96, 1)] * 16
    elif name in ('XTTHR1', 'XTTHR2'):
        want = [(128, 96, 4)] * 8
    elif name in ('XTTHT1', 'XTTHT2'):
        want = [(96, 96, 4)] * 8
    else:
        raise PackError('%s: not a thumbnail part' % path)
    if len(b) > BANK_MAX:
        raise PackError('%s: %d bytes, over %d' % (path, len(b), BANK_MAX))
    n = len(want)
    end = 2 * n
    for i, (w, h, npl) in enumerate(want):
        o = struct.unpack_from('<H', b, 2 * i)[0]
        if o != end:
            raise PackError('%s: picture %d at %d, want %d (packed in order)' % (path, i, o, end))
        wb, z, hh = struct.unpack_from('<BBH', b, o)
        if wb * 8 != w or z or hh != h:
            raise PackError('%s: picture %d is %dx%d' % (path, i, wb * 8, hh))
        end = o + 4 + wb * h * npl
        if end > len(b):
            raise PackError('%s: picture %d runs out' % (path, i))
    if end != len(b):
        raise PackError('%s: %d trailing bytes' % (path, len(b) - end))
    return n


def check_alternates(paths):
    """An asset that is in more than one pack (the starter pack XMSTART
    repeats R01, T01, T05, T08, T16 at depths 0 and 1) must be the SAME
    record in each: the runtime may load either.  `paths`: every pack."""
    seen = {}
    with_stamp = set()
    for p in paths:
        hdr, ents = read_pack(p)
        with_stamp.add(hdr['stamp'])
        with open(p, 'rb') as f:
            data = f.read()
        for e in ents:
            key = (e['kind'], e['id'], e['depth'])
            rec = data[e['sector'] * 512:e['sector'] * 512 + e['length']]
            if key in seen and seen[key][1] != rec:
                raise PackError('%s and %s: %s %02d depth %d differ' % (
                    seen[key][0], p, 'room' if e['kind'] == KIND_ROOM else 'tree',
                    e['id'], e['depth']))
            seen.setdefault(key, (p, rec))
    if len(with_stamp) != 1:
        raise PackError('the packs carry different stamps: %s' %
                        ' '.join('%04X' % s_ for s_ in sorted(with_stamp)))
    return len(seen)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2 or argv[0] not in ('check', 'dump', 'bank', 'thumbs'):
        print(__doc__)
        return 2
    rc = 0
    if argv[0] == 'thumbs':
        for p in argv[1:]:
            try:
                n = read_thumbs(p)
            except (PackError, OSError) as e:
                print('os88xmpack: %s' % e, file=sys.stderr)
                rc = 1
                continue
            print('%s: ok (%d pictures, %d bytes)' % (p, n, os.path.getsize(p)))
        return rc
    if argv[0] == 'bank':
        # bank DIR: XTDECC.BIN, XTDECR.BIN and XTDECM.BIN in DIR, together
        for dd in argv[1:]:
            ps = [os.path.join(dd, n + '.BIN') for n in ('XTDECC', 'XTDECR', 'XTDECM')]
            try:
                hs = read_bank_set(*ps)
                ps.append(os.path.join(dd, 'XTDEC4.BIN'))
                hs = hs + (read_bank_cga(ps[-1], ps[2]),)
            except (PackError, OSError) as e:
                print('os88xmpack: %s' % e, file=sys.stderr)
                rc = 1
                continue
            for p_, h_ in zip(ps, hs):
                print('%s: ok (%d defs, %d sprites, %d bytes)' % (
                    p_, h_['ndefs'], h_['nsprites'], h_['size']))
        return rc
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
    if argv[0] == 'check' and len(argv) > 2 and not rc:
        try:
            n = check_alternates(argv[1:])
            print('all packs: one stamp, %d distinct assets, alternates identical' % n)
        except PackError as e:
            print('os88xmpack: %s' % e, file=sys.stderr)
            rc = 1
    return rc


if __name__ == '__main__':
    sys.exit(main())
