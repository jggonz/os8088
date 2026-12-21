#!/usr/bin/env python3
"""rrproto_missions.py - MEASURES the five worked missions of
docs/plans/completed/REGULUS-MISSIONS-PLAN.md (docs/plans/completed/regulus-missions/*.txt).
A DESIGN PROTOTYPE like tools/rrproto_basetext.py: not in `make`, nothing
in the guest reads it, every op and record in it is PROPOSED.

    python3 tools/rrproto_missions.py            # the table (the plan's 7)
    python3 tools/rrtalk.py's checks run on every talk first (--check's,
    drafts rules): pages inside 16 / 26 rows, labels inside 23 cells

The talks are rrtalk's source under the DRAFTS rules, with the plan's
PROPOSED vocabulary taught to rrtalk for the measurement only:

    mstep S | done | fail   (32h, one byte: a step 1..7, 0 done, 0FFh fail)
    canmsn N                (0Eh, a condition: a log slot free and the
                             mission's first place resolvable)
    rep FACTION D           (30h, the faction's id and a signed byte)
    branch P NODE           (34h, 23.8's place-hash chance; its NODE is
                             walked as an entry by --check's reachability)
    MCARGO                  (a RESOURCE, 0FDh: the live mission's own
                             crates; its grey is a foot-strip reason, so
                             it puts no "(NEED ..)" in the row)

The bytes are a SET's (REGULUS-SPEC 23.6.1, 23.14.2): its 8-byte head, a
16-byte record a giving encounter, a mission header and each step (the
plan's 4), the PROPOSED 16-byte NAME a mission (4.4), the chunk table and
the chunk, LZB-packed by REGULUS.ENC's own coder (rrenc.lzb).
"""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import rrtalk as R      # noqa: E402
import rrenc as E       # noqa: E402

MDIR = os.path.join(ROOT, 'docs', 'plans', 'regulus-missions')
# file, (giving encounters, mission headers, steps): the records the set holds
MISSIONS = (
    ('m1-gorse-spare-pump.txt', 'THE SPARE PUMP', 0, 1, 1),
    ('m2-meridian-auditors-luggage.txt', "THE AUDITOR'S BAGS", 0, 1, 4),
    ('m3-feds-wanted.txt', 'WANTED: ONE PIRATE', 0, 1, 2),
    ('m4-klang-dry-feast.txt', 'THE DRY FEAST', 0, 1, 2),
    ('m5-org-preferred-customer.txt', 'PREFERRED CUSTOMER', 1, 1, 2),
)
FACS = {'MERIDIAN': 1, 'GORSE': 2, 'SCALLYWAGS': 3, 'FEDS': 4, 'ORG': 5, 'KLANG': 6}
R_MCARGO = 0xFD
NAME_BYTES = 16


def teach():
    """the PROPOSED vocabulary, for this measurement alone"""
    R.OPS['mstep'] = (0x32, 'b', False)
    R.OPS['canmsn'] = (0x0E, 'b', False)
    R.RES['MCARGO'] = (R_MCARGO, False)
    R.RESNAME[R_MCARGO] = 'MCARGO'
    R.REASON['canmsn'] = 'LOG FULL'
    R.BYCODE.clear()
    R.BYCODE.update({c: (n, k, g) for n, (c, k, g) in R.OPS.items()})
    old = R.label_cells

    def label_cells(lab, ops):
        return old(lab, [(n, v) for n, v in ops if not (n == 'has' and v[0] == R_MCARGO)])
    R.label_cells = label_cells


def preprocess(path):
    """-> (a temp file rrtalk can load, {talk: [branch targets]})"""
    out, branches, talk = [], {}, None
    for line in open(path):
        if line.startswith('talk '):
            talk = line.split()[1]
        line = re.sub(r'\bmstep done\b', 'mstep 0', line)
        line = re.sub(r'\bmstep fail\b', 'mstep 255', line)
        line = re.sub(r'\brep (\w+) (-?\d+)', lambda m: 'rep %d %d' % (FACS[m.group(1)], int(m.group(2)) & 255),
                      line)

        def br(m):
            branches.setdefault(talk, []).append(m.group(2))
            return 'branch %s 0' % m.group(1)
        line = re.sub(r'\bbranch (\d+) (\w+)', br, line)
        out.append(line)
    fd, tmp = tempfile.mkstemp(suffix='.txt')
    with os.fdopen(fd, 'w') as f:
        f.writelines(out)
    return tmp, branches


def load(fn):
    tmp, branches = preprocess(os.path.join(MDIR, fn))
    try:
        ts = R.load(tmp)
    finally:
        os.unlink(tmp)
    for t in ts:
        t['starts'] = list(t.get('starts', [])) + branches.get(t['name'], [])
    R.check(ts, quiet=True, drafts=True)
    return ts


def measure(quiet=False):
    teach()
    rows = []
    for fn, title, enc, hdr, steps in MISSIONS:
        ts = load(fn)
        raw = E.chunk_of(ts)
        packed = len(E.lzb(raw))
        recs = enc + hdr + steps
        sb = E.SET_HEAD + 16 * recs + NAME_BYTES * hdr + E.CHUNK_ROW + packed
        nodes = sum(len(t['nodes']) for t in ts)
        rows.append(dict(file=fn, title=title, talks=len(ts), nodes=nodes, encounters=len(ts),
                         records=recs, raw=len(raw), packed=packed, set=sb))
    if not quiet:
        print('%-20s %5s %5s %4s %6s %6s %6s' % ('mission', 'talks', 'nodes', 'recs', 'raw', 'packed', 'set'))
        for r in rows:
            print('%-20s %5d %5d %4d %6d %6d %6d' % (r['title'], r['talks'], r['nodes'], r['records'],
                                                      r['raw'], r['packed'], r['set']))
        t = {k: sum(r[k] for r in rows) for k in ('talks', 'nodes', 'records', 'raw', 'packed', 'set')}
        print('%-20s %5d %5d %4d %6d %6d %6d' % ('all five', t['talks'], t['nodes'], t['records'],
                                                  t['raw'], t['packed'], t['set']))
        print('a talk (an encounter of a mission) packed: %.0f bytes on average' % (t['packed'] / t['talks']))
    return rows


def main():
    measure()


if __name__ == '__main__':
    main()
