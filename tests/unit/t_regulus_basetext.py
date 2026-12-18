#!/usr/bin/env python3
"""t_regulus_basetext - Regulus Run's BASE (REGULUS-SPEC 23.15, wave E5):
the prototype corpus's saving holds in the REAL packer.

docs/reports/REGULUS-BASE-TEXT-2026-12-09.md measured the preset dictionary
with a prototype (tools/rrproto_basetext.py). The base the build SHIPS is
not the prototype's: since 23.15.8 it is the bytes THE SHIPPED SETS' own
chunks share the most (until then the library and the store's talks, never
the sets' words - 23.15.2). The prototype's corpus is in neither, so it is
text this base has never seen. This row packs it - never shipped content -
through rrenc's own path (chunk_talks, chunk_of, set_bytes with the shipped
base_build() as the prefix, base_set, pack_build) and holds:

  * the 33-encounter NATURAL corpus (7 sets: the lone encounters six to a
    set, each mission a set) packs at least 20% smaller with the base - the
    base set's own bytes counted once - and every prefixed chunk opens
    through rrenc.guest_open (the spine's open, statement for statement) to
    its own bytes;
  * the 6 HELD-OUT encounters save at least 20% too;
  * the REUSE corpus through rrenc.expand (the packer's own library
    expansion) is the prototype's expansion byte for byte, and saves at
    least 20% as well - but NO MORE than the natural words do: the library
    is no part of this base by right (23.15.8), only where the shipped
    chunks make its bytes shared text, and they use none of it. If the
    reuse-written corpus ever packs SMALLER than the natural one, the
    shipped sets have taken the library up: measure 23.15.8 again;
  * RED ARM, watched go red: a base of zeros (a base made of nothing the
    talks share) saves under 2%.

    python3 tests/unit/t_regulus_basetext.py [-v]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrenc as E                                           # noqa: E402
import rrtalk as R                                          # noqa: E402

PDIR = os.path.join(ROOT, "docs", "plans", "completed", "regulus-base-text")
VERBOSE = "-v" in sys.argv
MISSIONS = ("XM1", "XM2", "XM3")


def corpus(kind, files):
    """the corpus's talks: natural (rrtalk.load) or reuse-written (rrenc's
    library expansion first), held to rrtalk's drafts rules"""
    ts = []
    for fn in files:
        p = os.path.join(PDIR, kind, fn)
        lines = E.expand(p)[0] if kind == "reuse" else None
        t = R.load(p, lines=lines)
        R.check(t, quiet=True, drafts=True)
        ts += t
    return ts


def sets_of(ts):
    lone = [t for t in ts if t["name"][:3] not in MISSIONS]
    out = [lone[i:i + 6] for i in range(0, len(lone), 6)]
    return out + [[t for t in ts if t["name"].startswith(m)] for m in MISSIONS
                  if any(t["name"].startswith(m) for t in ts)]


def pack(sets, base):
    """REGULUS.ENC of `sets` (a record a talk) through rrenc's own packer,
    every chunk against `base` (b'': none; the base set first when there is
    one) -> (the pack's bytes, the chunks' opens all equal)"""
    blobs, ok = [], True
    for k, ts in enumerate(sets):
        chunks = E.chunk_talks(ts)
        raws = [E.chunk_of(ch) for ch in chunks]
        recs = []
        for ci, ch in enumerate(chunks):
            ids = E.chunk_ids(ch)
            for t in ch:
                recs.append(dict(trig=E.TRIG_ARRIVE, flags=E.EF_ATONCE, stand=0, places=2, facs=0,
                                 tlo=0, thi=7, weight=8, spawn=E.SP_NONE, prof=0, ship=0, sfac=0,
                                 chunk=ci, node=ids[(t["name"], t["nodes"][0]["name"])], v0=0, v1=0))
        blobs.append(E.set_bytes(k + 1, recs, raws, prefix=base))
        # every chunk opened as the guest opens it: the base staged in front
        if base:
            sb = blobs[-1]
            ram = bytearray(16) + bytearray(base) + sb
            for c, want in enumerate(raws):
                p, pl, rl = E.chunk_at(sb, c)
                ok &= E.guest_open(bytes(ram), (16 + len(base) + p, pl, rl), 16) == want
    if base:
        blobs.insert(0, E.base_set(base))
    return E.pack_build(blobs), ok


def saving(name, sets, base, floor):
    plain, _ = pack(sets, b"")
    based, ok = pack(sets, base)
    n = sum(len(s) for s in sets)
    bset = len(E.base_set(base)) + E.DIR_ROW
    chunks = len(based) - bset            # the encounters' own bytes with the base
    share = 1 - chunks / len(plain)
    check(ok, "%s: every chunk packed against the base opens through rrenc.guest_open to its "
          "own bytes" % name, "REGULUS-SPEC 23.15.3: the spine's open")
    check(share >= floor, "%s: %d encounters, %d bytes of REGULUS.ENC without the base, %d with "
          "it (%.0f an encounter -> %.0f, %.1f%% less; the base set's %d bytes once, on top)"
          % (name, n, len(plain), chunks, len(plain) / n, chunks / n, 100 * share, bset),
          "the report's saving (21-29%%) must hold in the real packer: at least %.0f%%" % (100 * floor))
    return dict(n=n, plain=len(plain), based=chunks, share=share, bset=bset)


def main():
    base = E.base_build()
    nat = corpus("corpus", ("lone.txt", "missions.txt"))
    reu = corpus("reuse", ("lone.txt", "missions.txt"))
    check(len(nat) == 33 and len(reu) == 33, "the corpus: 33 encounters, natural and reuse-written",
          "docs/plans/completed/regulus-base-text/ moved", got=(len(nat), len(reu)))
    f_nat = saving("NATURAL corpus", sets_of(nat), base, 0.20)
    hn = corpus("corpus", ("heldout.txt",))
    hr = corpus("reuse", ("heldout.txt",))
    f_ho = saving("HELD-OUT six, natural", [hn], base, 0.20)
    f_hr = saving("HELD-OUT six, reuse-written", [hr], base, 0.20)
    f_reu = saving("REUSE corpus (the library expanded by the packer)", sets_of(reu), base, 0.20)
    # (23.15.8) the library is in the base only where the SHIPPED chunks use
    # it, and they use none: writing to it no longer beats the natural words
    # (it did, 26.4% and 28.9% under them, while the library was the base's
    # nearest 3.2 KB by right - 23.15.7)
    check(f_nat["based"] <= f_reu["based"], "the natural words pack no larger than the "
          "reuse-written ones against a base of the shipped chunks: %d and %d bytes"
          % (f_nat["based"], f_reu["based"]),
          "if not, the shipped sets use the library now: measure REGULUS-SPEC 23.15.8 again")
    check(f_ho["based"] <= f_hr["based"], "held out, the same: %d and %d"
          % (f_ho["based"], f_hr["based"]),
          "if not, the shipped sets use the library now: measure REGULUS-SPEC 23.15.8 again")
    # the packer's expansion is the prototype's
    try:
        import rrproto_basetext as P
        pr, _ = P.load_corpus("reuse", P.load_library())
        ids = E.chunk_ids(pr)
        ids2 = E.chunk_ids(reu)
        check([R.node_bytes(t, nd, ids) for t in pr for nd in t["nodes"]] ==
              [R.node_bytes(t, nd, ids2) for t in reu for nd in t["nodes"]],
              "rrenc.expand is the prototype's expansion: the reuse corpus's node entries equal")
    except ImportError:
        check(False, "tools/rrproto_basetext.py imports")
    # RED ARM: a base of zeros saves nothing
    plain, _ = pack(sets_of(nat), b"")
    zero, _ = pack(sets_of(nat), bytes(E.BASE_BYTES))
    zs = 1 - (len(zero) - len(E.base_set(bytes(E.BASE_BYTES))) - E.DIR_ROW) / len(plain)
    check(zs < 0.02, "RED ARM: a base of zeros saves %.1f%% (want under 2%%: the saving is the "
          "base's words)" % (100 * zs), "if not, the saving is not the base's")
    if VERBOSE:
        for k, v in (("natural", f_nat), ("held-out", f_ho), ("held-out reuse", f_hr),
                     ("reuse", f_reu)):
            print(k, v)
        print("zero base", zs)
    done("t_regulus_basetext")


if __name__ == "__main__":
    main()
