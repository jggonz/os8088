#!/usr/bin/env python3
"""rrproto_basetext.py - Regulus Run, the BASE TEXT PROTOTYPE (2026-12-09).

A PROTOTYPE, host-side only: NOT wired into `make`, no guest code. It
measures three ways an encounter's talk could REUSE text that other
encounters carry, on one corpus written for the purpose, and prints the
figures docs/reports/REGULUS-BASE-TEXT-2026-12-09.md is made of. Every
name, syntax and number it invents is PROPOSED.

    python3 tools/rrproto_basetext.py            the whole report's figures
    python3 tools/rrproto_basetext.py --show XGORSAFE [--natural]
                                                 an encounter's pages, rendered
    python3 tools/rrproto_basetext.py --source XGORSAFE
                                                 its source, natural vs reuse
    python3 tools/rrproto_basetext.py --json F   the figures as JSON too

THE CORPUS (docs/plans/completed/regulus-base-text/): `corpus/*.txt` the encounters as
an author writes them FIRST (rrtalk's source, the drafts rules); `reuse/*.txt`
the SAME encounters rewritten to the library; the library (since E5 a build
input: apps/regulus/art/encounters/library.txt) -
stock lines (`phrase`), stock choices (`schoice`) and shared nodes (`snode`).

THE REUSE SYNTAX (PROPOSED, expanded here into plain rrtalk source):
    {@KEY}              a stock line inline, in a text or a label
    text {@KEY}         alone in its paragraph: the line AS a paragraph
    choice @KEY -> N    a stock choice: its label and ops, the author's target
    use NODE KEY [P=V]  a node made from shared node KEY; P=V binds {%P} (a
                        `_` is a space) and `-> %P`

THE MECHANISMS MEASURED (the report says what each costs the guest):
    N0      the natural corpus, as rrenc packs a set today (LZB, one chunk a set)
    R0      the reuse corpus EXPANDED at build time (a stock line, a stock
            choice and a shared node are COPIES in the chunk: mechanism c1,
            no guest code) - what writing to a library buys LZB by itself
    A       a PRESET DICTIONARY: the chunk's LZB stream may copy out of a
            BASE of B bytes standing in front of it (os88lz `prefix`)
    B       PHRASE TOKENS: a stock line stored as one byte (inline) or a
            paragraph as a two-byte reference, the line in a resident table
    C2      SHARED NODES at run time: a node used by several talks stored once
            in a resident BASE TOPIC, a chunk's choice naming it by id
Standard library only.
"""
import argparse
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import rrtalk as R      # noqa: E402
import rrenc as E       # noqa: E402

PDIR = os.path.join(ROOT, 'docs', 'plans', 'completed', 'regulus-base-text')
LIBRARY = os.path.join(ROOT, 'apps', 'regulus', 'art', 'encounters', 'library.txt')  # (a build
                                                # input since E5, REGULUS-SPEC 23.15)
FILES = ('lone.txt', 'missions.txt')
HELDOUT = ('heldout.txt',)      # six more, written after the library and the base
TALKDIR = R.TALKDIR
ENCDIR = E.ENCDIR

# the corpus's SETS (rrenc's shape: a set's talks in one chunk of at most
# CHUNK_CAP): the lone encounters six to a set in file order, each mission a
# set of its own (a mission's encounters must load together)
LONE_SET = 6
MISSIONS = ('XM1', 'XM2', 'XM3')       # a mission's talks: XM<n>...
SET_HEAD, REC, CHUNK_ROW, DIR_ROW, NDIR_ROW = 8, 16, 4, 8, 12
LIST_ROW, POOL_ROW = 8, 6
RUNRAM = 49888          # THE RUN'S RAM, the least machine's (23.14.1, MEASURED)
STAGE = 2048            # ENC_STAGE (23.14.3)
WINDOW = 8704           # RRK_MAX: the topic window a chunk is unpacked into
CYC_LZB = 140           # LZB's cycles an output byte (19.11.5: 127-152, MEASURED)
CYC_MOVW = 25           # an 8088's rep movsw, a word (9 + 17 + the byte bus; ESTIMATED)
HZ = 4772727
SIZES = (1024, 2048, 4096, 4608)   # the bases tried: 4,608 = RRK_MAX less CHUNK_CAP, the
                                    # most a base staged in front of a chunk can be

# ------------------------------------------------------------ the library


def load_library(path=LIBRARY):
    """-> dict(phrase {key: text}, schoice {key: (label, ops)}, snode {key: [lines]})"""
    lib = dict(phrase={}, schoice={}, snode={})
    cur = None
    for raw in open(path):
        line = raw.rstrip('\n')
        if not line.strip() or line.lstrip().startswith('#'):
            cur = None if not line.strip() else cur
            continue
        key, _, val = line.partition(' ')
        if key == 'phrase':
            k, _, t = val.partition(' ')
            lib['phrase'][k] = t.strip()
            cur = None
        elif key == 'schoice':
            k, _, t = val.partition(' ')
            lab, _, ops = t.partition(':')
            lib['schoice'][k] = (lab.strip(), ops.strip())
            cur = None
        elif key == 'snode':
            cur = lib['snode'][val.strip()] = []
        elif cur is not None:
            cur.append(line)
        else:
            raise SystemExit('library: %r outside a shared node' % line)
    return lib


PH_RE = re.compile(r'\{@([A-Z0-9.]+)\}')


def expand_phrases(s, lib, uses):
    def f(m):
        uses.append(m.group(1))
        return lib['phrase'][m.group(1)]
    return PH_RE.sub(f, s)


def preprocess(path, lib):
    """a reuse-written file -> (plain rrtalk source, meta). meta: phr
    {(talk, node): [phrase keys used, in order]}, whole {(talk, node, para):
    key} a paragraph that is one stock line, inst {(talk, node): (snode,
    params)}"""
    out = []
    meta = dict(phr={}, whole={}, inst={}, schoice={})
    talk = node = None
    para = 0
    pending = []                  # the paragraph's text lines' raw sources

    def flush():
        if node and len(pending) == 1 and PH_RE.fullmatch(pending[0].strip()):
            meta['whole'][(talk, node, para)] = PH_RE.fullmatch(pending[0].strip()).group(1)
        pending.clear()

    for raw in open(path):
        line = raw.rstrip('\n')
        key, _, val = line.partition(' ')
        if key in ('node', 'use', 'talk', 'para', 'choice'):
            flush()
        if key == 'talk':
            talk, node = val.strip(), None
        elif key == 'node':
            node, para = val.strip(), 0
        elif key == 'para':
            para += 1
        elif key == 'use':
            parts = val.split()
            nname, tmpl, params = parts[0], parts[1], dict(p.split('=', 1) for p in parts[2:])
            meta['inst'][(talk, nname)] = (tmpl, params)
            node, para = nname, 0
            out.append('node ' + nname)
            for tl in lib['snode'][tmpl]:
                for p, v in params.items():
                    tl = tl.replace('{%%%s}' % p, v.replace('_', ' ')).replace('%' + p, v)
                out.append(tl)
            continue
        elif key == 'text' and node:
            pending.append(val)
            uses = meta['phr'].setdefault((talk, node), [])
            line = 'text ' + expand_phrases(val, lib, uses)
        elif key == 'choice' and node:
            uses = meta['phr'].setdefault((talk, node), [])
            m = re.match(r'@([A-Z0-9.]+)\s*->\s*(\S+)\s*$', val.strip())
            if m:
                k = m.group(1)
                if k in lib['schoice']:
                    lab, ops = lib['schoice'][k]
                    meta['schoice'].setdefault((talk, node), []).append(k)
                    line = 'choice %s%s -> %s' % (lab, ' : ' + ops if ops else '', m.group(2))
                else:
                    uses.append(k)
                    line = 'choice %s -> %s' % (lib['phrase'][k], m.group(2))
            else:
                line = 'choice ' + expand_phrases(val, lib, uses)
        out.append(line)
    flush()
    return '\n'.join(out) + '\n', meta


def load_corpus(kind, lib=None, files=FILES):
    """kind 'corpus' (natural) or 'reuse' -> (talks, meta)"""
    lib = lib or load_library()
    talks, meta = [], dict(phr={}, whole={}, inst={}, schoice={})
    for fn in files:
        p = os.path.join(PDIR, kind, fn)
        if kind == 'reuse':
            src, m = preprocess(p, lib)
            tmp = os.path.join(PDIR, '.expanded-' + fn)
            with open(tmp, 'w') as f:
                f.write(src)
            try:
                ts = R.load(tmp)
            finally:
                os.remove(tmp)
            for k in meta:
                meta[k].update(m[k])
        else:
            ts = R.load(p)
        R.check(ts, quiet=True, drafts=True)
        talks += ts
    return talks, meta


def sets_of(talks):
    """the corpus's sets: [[talk]] (lone six to a set, each mission one)"""
    lone = [t for t in talks if t['name'][:3] not in MISSIONS]
    out = [lone[i:i + LONE_SET] for i in range(0, len(lone), LONE_SET)]
    for m in MISSIONS:
        out.append([t for t in talks if t['name'].startswith(m)])
    return out


# ------------------------------------------------------------ the bytes


def node_bytes_tok(t, nd, ids, toks, whole):
    """rrtalk.node_bytes with PHRASE TOKENS (mechanism B, PROPOSED form): a
    paragraph that is one stock line is db T_PHR (06h), its index, NUL and
    no line lists (the table's); a stock line inside a text or a label is one
    byte 80h + its index (the lists are the expanded text's: counted as
    rrtalk's, a token's cells its line's)"""
    pic, picid = R.WHO[nd['who']]
    title = nd['title'] if nd['title'] is not None else (
        bytes([R.T_NAME]) if nd['who'] in ('station', 'pilot') else b'')
    b = bytearray([pic, picid]) + title + b'\0' + b'\0'
    paras = [p for p in nd['paras'] if p] or [b'']
    b.append(len(paras))

    def sub(s):
        for k, (pb, i) in sorted(toks.items(), key=lambda x: -len(x[1][0])):
            s = s.replace(pb, bytes([0x80 | i]))
        return s
    for k, p in enumerate(paras):
        if k in whole:
            b += bytes([6, toks[whole[k]][1]]) + b'\0'
            continue
        b += sub(p) + b'\0'
        for w in R.WIDTHS:
            ls = [1] if p == bytes([R.T_SVC]) else R.wrap(p, w)
            b.append(len(ls))
            b += bytes(ls)
    b.append(len(nd['choices']) | (R.E_END if t['esc'] == 'end' else 0))
    for c in nd['choices']:
        b += sub(c['label']) + b'\0'
        for name, vals in c['ops']:
            code, kinds, _ = R.OPS[name]
            b.append(code)
            for kk, v in zip(kinds, vals):
                b += bytes([v & 255, v >> 8]) if kk == 'v' else bytes([v])
        b.append(0)
        b.append(R.END if c['to'] == 'END' else ids[(t['name'], c['to'])])
    return bytes(b)


def chunk_ids_local(talks, skip=()):
    ids, n = {}, 0
    for t in talks:
        for nd in t['nodes']:
            if (t['name'], nd['name']) in skip:
                continue
            ids[(t['name'], nd['name'])] = n
            n += 1
    return ids


def set_chunks(ts, mode='plain', toks=None, meta=None, shared=None):
    """a set's chunk(s), unpacked -> [bytes]. mode plain (rrtalk's bytes),
    tok (mechanism B), c2 (mechanism C2: the shareable instances out, named
    by their base ids)"""
    skip = set(shared) if mode == 'c2' else set()
    # one chunk a set (the corpus's sets are all under CHUNK_CAP; asserted)
    ids = chunk_ids_local(ts, skip)
    if mode == 'c2':
        ids.update(shared)
    blobs = []
    for t in ts:
        bl = []
        for nd in t['nodes']:
            if (t['name'], nd['name']) in skip:
                continue
            if mode == 'tok':
                whole = {k: v for (tn, nn, k), v in meta['whole'].items()
                         if tn == t['name'] and nn == nd['name']}
                bl.append(node_bytes_tok(t, nd, ids, toks, whole))
            else:
                bl.append(R.node_bytes(t, nd, ids))
        blobs.append(bl)
    ch = E.chunk_topic(blobs)
    assert len(ch) <= E.CHUNK_CAP, 'a corpus set past CHUNK_CAP: %d' % len(ch)
    return [ch]


def pack_sets(sets, mode='plain', prefix=b'', prefixes=None, **kw):
    """-> per set dict(raw, packed, recs, chunks, disk, ram): disk the set's
    bytes in REGULUS.ENC (head, records, chunk table, streams) + its pack
    directory row; ram its CHARGE in THE RUN'S RAM (bytes, even, + its read
    list row + a pool row a record). prefixes[i]: set i's own dictionary"""
    out = []
    for i, ts in enumerate(sets):
        chs = set_chunks(ts, mode, **kw)
        pf = prefixes[i] if prefixes else prefix
        packed = 0
        for c in chs:
            z = E.lzb(c, prefix=pf)
            if pf:              # the decoder needs nothing new: the base in front
                import os88lz as L
                assert L.lzb_decompress(z, len(c), prefix=pf) == c, 'a prefixed chunk did not round-trip'
            packed += len(z)
        raw = sum(len(c) for c in chs)
        nb = SET_HEAD + REC * len(ts) + CHUNK_ROW * len(chs) + packed
        out.append(dict(raw=raw, packed=packed, recs=len(ts), chunks=len(chs),
                        disk=nb + DIR_ROW, ram=nb + (nb & 1) + LIST_ROW + POOL_ROW * len(ts),
                        nav=NDIR_ROW))
    return out


def totals(rows):
    n = sum(r['recs'] for r in rows)
    t = {k: sum(r[k] for r in rows) for k in ('raw', 'packed', 'disk', 'ram', 'nav')}
    t['enc'] = n
    t['disk_per'] = t['disk'] / n
    t['ram_per'] = t['ram'] / n
    return t


# ------------------------------------------------------------ the BASE (a dictionary)


def talk_blob(t, ids):
    return b''.join(R.node_bytes(t, nd, ids) for nd in t['nodes'])


def voices_blobs():
    """the shipped words: every talk of the store (the six factions' hails and
    parleys, the sites, the story) and of the shipped encounter sets"""
    store = R.load()
    ids = R.number(store)
    out = [talk_blob(t, ids) for t in store]
    for sd in E.SETS:
        ts = E.set_talks(sd)
        out += [talk_blob(t, E.chunk_ids(ts)) for t in ts]
    return out


def cover(docs, size, k=6, seg=32, step=4):
    """a dictionary of at most `size` bytes chosen from `docs` (zstd's COVER,
    simplified): k-grams scored by the number of DOCUMENTS holding them; a
    segment's score the sum (df - 1) of its k-grams not yet covered; greedy,
    lazily re-scored. The best segments are placed LAST (nearest the chunk:
    LZB's offset costs less the nearer it reaches)"""
    import heapq
    df = {}
    for d in docs:
        for g in {d[i:i + k] for i in range(len(d) - k + 1)}:
            df[g] = df.get(g, 0) + 1
    covered = set()

    def score(d, i):
        gs = {d[j:j + k] for j in range(i, min(i + seg, len(d)) - k + 1)}
        return sum(df[g] - 1 for g in gs if g not in covered)
    heap = []
    for di, d in enumerate(docs):
        for i in range(0, max(1, len(d) - seg + 1), step):
            s = score(d, i)
            if s > 0:
                heap.append((-s, di, i))
    heapq.heapify(heap)
    picked, total = [], 0
    while heap and total < size:
        s, di, i = heapq.heappop(heap)
        d = docs[di]
        s2 = score(d, i)
        if s2 <= 0:
            continue
        if heap and -heap[0][0] > s2:
            heapq.heappush(heap, (-s2, di, i))
            continue
        piece = d[i:i + seg]
        picked.append(piece)
        total += len(piece)
        for j in range(i, i + len(piece) - k + 1):
            covered.add(d[j:j + k])
    base = b''.join(reversed(picked))
    return base[-size:]


def library_bytes(lib):
    """the library as the bytes a chunk would copy: every shared node's entry
    (its parameters as written), every stock choice's label and ops and every
    stock line - the base's NEAREST part"""
    src = []
    for k, lines in lib['snode'].items():
        src.append('talk L%s' % k.replace('.', ''))
        src.append('node N')
        src += [ln.replace('{%TITLE}', 'A CRATE').replace('-> %OK', '-> END') for ln in lines]
    src.append('talk LCHOICES')
    src.append('node N')
    src.append('who pilot')
    src.append('text ' + ' '.join(v for v in lib['phrase'].values()))
    path = os.path.join(PDIR, '.library-expanded.txt')
    with open(path, 'w') as f:
        f.write('\n'.join(src) + '\n')
    try:
        ts = R.load(path)
    finally:
        os.remove(path)
    ids = {(t['name'], nd['name']): 0 for t in ts for nd in t['nodes']}
    out = b''.join(talk_blob(t, ids) for t in ts)
    for lab, ops in lib['schoice'].values():
        out += R.tokens(lab, 'lib') + b'\0'
        for name, vals in R.parse_ops(ops, 'lib'):
            code, kinds, _ = R.OPS[name]
            out += bytes([code])
            for kk, v in zip(kinds, vals):
                out += bytes([v & 255, v >> 8]) if kk == 'v' else bytes([v])
        out += b'\0'
    return out


# ------------------------------------------------------------ the measurements


def measure(quiet=False):
    lib = load_library()
    nat, _ = load_corpus('corpus', lib)
    reu, meta = load_corpus('reuse', lib)
    sn, sr = sets_of(nat), sets_of(reu)
    voices = voices_blobs()
    libb = library_bytes(lib)
    res = dict(corpus=dict(encounters=len(nat), nodes=sum(len(t['nodes']) for t in nat),
                           lone=sum(1 for t in nat if t['name'][:3] not in MISSIONS),
                           mission=sum(1 for t in nat if t['name'][:3] in MISSIONS),
                           sets=len(sn)),
               voices=sum(len(v) for v in voices), library=len(libb))
    rows = {}
    rows['N0'] = totals(pack_sets(sn))
    rows['R0'] = totals(pack_sets(sr))
    res['raw_nat'] = sum(len(talk_blob(t, chunk_ids_local([t]))) for t in nat)
    res['raw_reu'] = sum(len(talk_blob(t, chunk_ids_local([t]))) for t in reu)

    # A: the PRESET DICTIONARY, three ways of choosing the base
    a, loo = {}, {}
    for size in SIZES:
        vb = cover(voices, size)
        a[('voices', size)] = totals(pack_sets(sn, prefix=vb))
        # the corpus's own most-shared bytes, LEAVE ONE SET OUT: each set
        # packed against a base chosen from the shipped words and the
        # OTHER sets (a new set meets a base made before it)
        nblobs = [[talk_blob(t, chunk_ids_local([t])) for t in s] for s in sn]
        pfs = [cover(voices + [b for j, s in enumerate(nblobs) if j != i for b in s], size)
               for i in range(len(sn))]
        a[('corpus-loo', size)] = totals(pack_sets(sn, prefixes=pfs))
        # the reuse corpus against the LIBRARY (nearest) + the voices' cover
        lb = (cover(voices, max(0, size - len(libb))) + libb)[-size:] if size > len(libb) else libb[-size:]
        a[('library', size)] = totals(pack_sets(sr, prefix=lb))
        a[('library-natural', size)] = totals(pack_sets(sn, prefix=lb))
        rblobs = [[talk_blob(t, chunk_ids_local([t])) for t in s] for s in sr]
        pfr = [((cover(voices + [b for j, s in enumerate(rblobs) if j != i for b in s],
                       max(0, size - len(libb))) if size > len(libb) else b'') + libb)[-size:]
               for i in range(len(sr))]
        a[('library+loo', size)] = totals(pack_sets(sr, prefixes=pfr))
        loo[size] = (pfs, pfr)
    res['A'] = {'%s %d' % k: v for k, v in a.items()}

    # B: PHRASE TOKENS - the stock lines the reuse corpus uses, a table of them
    used = {}
    for (tn, nn), ks in meta['phr'].items():
        for k in ks:
            used[k] = used.get(k, 0) + 1
    for k in meta['whole'].values():
        used[k] = used.get(k, 0)
    keys = sorted(used)
    toks = {k: (R.tokens(lib['phrase'][k], k), i) for i, k in enumerate(keys)}
    btab = 0
    for k in keys:
        pb = toks[k][0]
        btab += 2 + len(pb) + 1
        if k in meta['whole'].values():
            btab += sum(1 + len(R.wrap(pb, w)) for w in R.WIDTHS)
    rows['B'] = totals(pack_sets(sr, mode='tok', toks=toks, meta=meta))
    res['B'] = dict(phrases=len(keys), uses=sum(used.values()), table=btab,
                    whole=len(meta['whole']))
    # B with the WHOLE library's stock lines and labels (a table authors grow)
    res['B']['library_table'] = sum(2 + len(R.tokens(v, 'x')) + 1 for v in lib['phrase'].values())

    # C2: SHARED NODES at run time - an instance with no TEXT parameter is
    # stored once in the BASE TOPIC (ids from C0h), every use a byte
    shareable = {}
    for (tn, nn), (tmpl, params) in meta['inst'].items():
        if any('{%%%s}' % p in ''.join(lib['snode'][tmpl]) for p in params):
            continue
        shareable.setdefault((tmpl, tuple(sorted(params.items()))), []).append((tn, nn))
    shared, base_nodes = {}, []
    byname = {t['name']: t for t in reu}
    for k, (key, uses) in enumerate(sorted(shareable.items())):
        tn, nn = uses[0]
        t = byname[tn]
        nd = [x for x in t['nodes'] if x['name'] == nn][0]
        base_nodes.append(R.node_bytes(t, nd, {(tn, c['to']): 0 for c in nd['choices']}))
        for u in uses:
            shared[u] = 0xC0 + k
    btopic = E.chunk_topic([base_nodes])
    rows['C2'] = totals(pack_sets(sr, mode='c2', shared=shared))
    res['C2'] = dict(nodes=len(base_nodes), uses=len(shared), topic=len(btopic),
                     topic_packed=len(E.lzb(btopic)),
                     inst=len(meta['inst']), copied=len(meta['inst']) - len(shared))

    # THE COMBINATIONS
    comb = {}
    for size in (2048, 4096, 4608):
        lb = (cover(voices, size - len(libb)) + libb)[-size:]
        comb['A+R0 %d' % size] = totals(pack_sets(sr, prefix=lb))      # = library 4096 above
        bt = (cover(voices, max(0, size - len(btopic))) + btopic)[-size:] if size > len(btopic) else btopic
        comb['A+C2 %d' % size] = dict(totals(pack_sets(sr, mode='c2', shared=shared, prefix=bt)),
                                      base=len(bt))
        comb['A+B %d' % size] = totals(pack_sets(sr, mode='tok', toks=toks, meta=meta, prefix=lb))
    res['comb'] = comb
    res['rows'] = rows
    res['bases'] = {size: dict(raw=size, packed=len(E.lzb((cover(voices, size - len(libb)) + libb)[-size:])))
                    for size in SIZES}
    # THE PROPOSED BASE (the recommendation): the library nearest, then the
    # most-shared bytes of the shipped words and the whole corpus, 4,096 bytes
    # - measured on the HELD-OUT six, which chose none of it
    fb = final_base(lib, voices, nat)
    res['final_base'] = dict(raw=len(fb), packed=len(E.lzb(fb)))
    hn, _ = load_corpus('corpus', lib, HELDOUT)
    hr, hmeta = load_corpus('reuse', lib, HELDOUT)
    ho = dict(N0=totals(pack_sets([hn])), R0=totals(pack_sets([hr])),
              A_nat=totals(pack_sets([hn], prefix=fb)), A_reu=totals(pack_sets([hr], prefix=fb)),
              A_voices=totals(pack_sets([hn], prefix=cover(voices, 4096))))
    res['heldout'] = ho
    # by kind: the lone sets and the mission sets
    for name, rset, pf in (('N0', sn, None), ('A natural, corpus-loo 4096', sn, loo[4096][0]),
                           ('A reuse, library+loo 4096', sr, loo[4096][1])):
        rr = pack_sets(rset, prefixes=pf)
        k = len([s for s in rset if s[0]['name'][:3] not in MISSIONS])
        res.setdefault('kind', {})[name] = dict(lone=totals(rr[:k]), mission=totals(rr[k:]))
    uses = {}
    for (tn, nn), (tmpl, params) in meta['inst'].items():
        uses[tmpl] = uses.get(tmpl, 0) + 1
    for (tn, nn), ks in meta['schoice'].items():
        for k in ks:
            uses['choice ' + k] = uses.get('choice ' + k, 0) + 1
    for (tn, nn), ks in meta['phr'].items():
        for k in ks:
            uses['line ' + k] = uses.get('line ' + k, 0) + 1
    res['uses'] = dict(sorted(uses.items(), key=lambda x: -x[1]))
    res['meta'] = dict(inline=sum(len(v) for v in meta['phr'].values()), whole=len(meta['whole']),
                       schoice=sum(len(v) for v in meta['schoice'].values()), inst=len(meta['inst']))
    if not quiet:
        report(res)
    return res


def final_base(lib, voices, nat, size=4096):
    libb = library_bytes(lib)
    docs = voices + [talk_blob(t, chunk_ids_local([t])) for t in nat]
    return (cover(docs, size - len(libb)) + libb)[-size:]


# the disk (MEASURED on this tree: regulus360.img 274 of 354 clusters; the
# brief's figure 285) and the owner's expected frees (13 KB + 22-30 KB)
DISK_FREE = ((354 - 285) * 1024, (354 - 274) * 1024)
DISK_MORE = (13 * 1024 + 22 * 1024, 13 * 1024 + 30 * 1024)


def project(per, n, fixed=0):
    return per * n + fixed


def secs(cycles):
    return 1000.0 * cycles / HZ


def report(res):
    c = res['corpus']
    print('THE CORPUS: %d encounters (%d lone, %d in 3 missions), %d nodes, %d sets' % (
        c['encounters'], c['lone'], c['mission'], c['nodes'], c['sets']))
    print('  node entries: natural %d bytes, reuse-written (expanded) %d' % (res['raw_nat'], res['raw_reu']))
    print('  the shipped words (store + sets) %d bytes; the library expanded %d' % (res['voices'], res['library']))
    m = res['meta']
    print('  the reuse corpus uses %d stock lines inline, %d as a paragraph, %d stock choices, %d shared-node '
          'instances' % (m['inline'], m['whole'], m['schoice'], m['inst']))
    n0 = res['rows']['N0']

    def line(name, t, extra=''):
        print('%-26s raw %6d packed %6d disk %6d (%5.0f/enc, %+5.1f%%) ram %6d (%5.0f/enc) %s' % (
            name, t['raw'], t['packed'], t['disk'], t['disk_per'], 100.0 * (t['disk'] / n0['disk'] - 1),
            t['ram'], t['ram_per'], extra))
    print()
    line('N0 natural, today', n0)
    line('R0 reuse, build-time copy', res['rows']['R0'])
    for k, v in res['A'].items():
        line('A ' + k, v)
    line('B phrase tokens', res['rows']['B'], '(table %d, %d phrases, %d uses; library table %d)' % (
        res['B']['table'], res['B']['phrases'], res['B']['uses'], res['B']['library_table']))
    line('C2 shared nodes', res['rows']['C2'], '(base topic %d raw %d packed: %d nodes for %d uses; %d copied)' % (
        res['C2']['topic'], res['C2']['topic_packed'], res['C2']['nodes'], res['C2']['uses'],
        res['C2']['copied']))
    for k, v in res['comb'].items():
        line(k, v)
    print()
    ho = res['heldout']
    hn0 = ho['N0']['disk']
    for k, v in ho.items():
        print('HELD-OUT %-9s raw %5d packed %5d disk %5d (%4.0f/enc, %+5.1f%%)' % (
            k, v['raw'], v['packed'], v['disk'], v['disk_per'], 100.0 * (v['disk'] / hn0 - 1)))
    print('library uses: ' + ', '.join('%s %d' % kv for kv in res['uses'].items() if kv[1] > 1))
    print('the PROPOSED base: %d bytes, %d packed' % (res['final_base']['raw'], res['final_base']['packed']))
    for k, v in res['kind'].items():
        print('by kind %-28s: lone %.0f/enc disk, missions %.0f/enc disk' % (
            k, v['lone']['disk_per'], v['mission']['disk_per']))
    print()
    print('PROJECTED (the corpus\'s mix, 2 lone : 1 mission encounter; its per-encounter averages; the')
    print('base or table once): disk bytes at 100 and 150 encounters, how many fit the disk, how many')
    print('THE RUN\'S RAM holds (%d less the head and the staging room, less a resident base)' % RUNRAM)
    fb = res['bases'][4096]['packed']
    cand = (('N0 natural, today', res['rows']['N0'], 0, 0),
            ('R0 library, copied', res['rows']['R0'], 0, 0),
            ('A natural, loo 4096', res['A']['corpus-loo 4096'], fb, 4096),
            ('A+R0 library, loo 4096', res['A']['library+loo 4096'], fb, 4096),
            ('B phrase tokens', res['rows']['B'], res['B']['library_table'], res['B']['library_table']),
            ('C2 shared nodes', res['rows']['C2'], res['C2']['topic_packed'], res['C2']['topic']),
            ('A+C2 4096', res['comb']['A+C2 4096'], fb, 4096))
    avail = RUNRAM - 16 - STAGE
    for name, t, fd, fr in cand:
        d, m = t['disk_per'], t['ram_per']
        fit = [int((f - fd) // d) for f in (DISK_FREE[0], DISK_FREE[0] + DISK_MORE[0], DISK_FREE[0] + DISK_MORE[1])]
        print('  %-24s %4.0f B/enc disk %4.0f ram | 100: %6.0f  150: %6.0f | fit %3d today, %3d-%3d after '
              'the frees | in RAM %3d' % (name, d, m, project(d, 100, fd), project(d, 150, fd), fit[0], fit[1],
                                          fit[2], (avail - fr) // m))
    print()
    for size, b in res['bases'].items():
        print('the base %d bytes: %d packed on the disk; staged in the window: a copy %.1f ms, the chunk '
              'moved down %.1f ms; unpacked instead %.0f ms' % (
                  size, b['packed'], secs(size / 2 * CYC_MOVW), secs(2048 * CYC_MOVW / 2),
                  secs(size * CYC_LZB)))


# ------------------------------------------------------------ rendering


def show(name, natural=False):
    lib = load_library()
    ts, _ = load_corpus('corpus' if natural else 'reuse', lib)
    t = [x for x in ts if x['name'] == name][0]
    ids = chunk_ids_local([t])
    c = R.ctx_new(v=[120, 90], name='VOSS', credits=500)
    for nd in t['nodes']:
        r = R.read_node(R.node_bytes(t, nd, ids), 0)
        rows, side, _, _ = R.page(r, 'lo', c)
        print('== %s.%s' % (name, nd['name']))
        for row in rows:
            print('   |%s|' % row.ljust(R.FORMS['lo']['cells']))


def source(name):
    for kind in ('corpus', 'reuse'):
        print('== %s (%s)' % (name, kind))
        on = False
        for fn in FILES:
            for line in open(os.path.join(PDIR, kind, fn)):
                if line.startswith('talk '):
                    on = line.split()[1] == name
                if on and line.strip():
                    print('   ' + line.rstrip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--show', metavar='NAME')
    ap.add_argument('--natural', action='store_true')
    ap.add_argument('--source', metavar='NAME')
    ap.add_argument('--json', metavar='FILE')
    a = ap.parse_args()
    if a.show:
        show(a.show, a.natural)
    elif a.source:
        source(a.source)
    else:
        res = measure()
        if a.json:
            with open(a.json, 'w') as f:
                json.dump(res, f, indent=1, default=str)


if __name__ == '__main__':
    main()
