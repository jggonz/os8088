#!/usr/bin/env python3
"""Floppy Flipper: a launch timed, and what it leaves in memory held to another build's
(FLIPPER-SPEC 102).

    python3 tests/flipper/ffload.py [eh|k640|esc ...] [vga|cga|herc ...] [--tree DIR] [--ready]
                                    [--save DIR] [--against DIR] [--twice]

--tree: where the disks, the maps and the table files are (build/). A build kept aside is a
directory with the tables' 360KB disks, the .map files and the .FFT files in it.

It boots a 360KB game disk, presses Enter as the window comes up (or, --ready, 24 s after
that), and says in guest seconds the launch, its reads, its unpacking and how many int 13h
calls were made. --twice: out by Esc and in again.

THE BYTES the game begins with - all of it loaded, FFE_INIT not yet called (after that attract
has begun, by the clock, and two runs of one build differ): every inline chunk where the link block says it is, the table's
code as linked, the two maps with the sound, the clips, the balls' frames as they were
shifted, the poses, the picture; the VGA's four planes of video memory. --save writes them,
--against holds them to the ones saved there, and exits 1 on a byte that differs. A chunk's
size is its table file's own word for it, so two files packed in two ways can be compared.
"""
import argparse
import os
import pickle
import shutil
import struct
import sys
from pathlib import Path

os.environ.setdefault("OS88_BOOTCACHE", "0")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import fftable as T        # noqa: E402

A = T.A
TABLES = {"eh": ("flipper360.img", "EVENTHZN.FFT", "ffeh"), "k640": ("640k-360.img", "640K.FFT", "ffk640"),
          "esc": ("escape-360.img", "ESCAPE.FFT", "ffesc")}
OLD = "escape-t720.img"            # (what a build before FLIPPER-SPEC 117 has in its place: a 720KB disk and its drives)
BIG = {"vga": "os8088_xt_vga_720b", "cga": "os8088_5150_cga_720b_gla", "herc": "os8088_5150_herc_720_gla"}
FFTH_LEN = 4                       # apps/flipper/ffthead.inc: the linked program's bytes
INLINE = dict(DESC="DESC", POLE="POLE", PATH="PATH", KONST="KONST", PROPS="PROPS", TRIG="TRIG", FLIP="FLIP", SFX="SFX",
              SCENES="TEXT", MUSIC="MUS", PAL="PAL")


def sizes(f, card):
    """{(chunk, which): its unpacked bytes} as this card reads the file."""
    n, = struct.unpack_from("<H", f, A["FFT_NCHUNK"])
    out = {}
    for i in range(n):
        cid, c, _, seq, _, _, ulen = struct.unpack_from("<BBBBIHH", f, A["FFT_DIR"] + A["FFD_SIZE"] * i)
        if c in (A["FFK_" + card.upper()], A["FFK_ALL"]):
            out.setdefault((T.NAMES[cid], seq), ulen)
    return out


def memory(g, card, f):
    """{what: its bytes}, the machine standing at ff_main.start."""
    m, link = g.m, g.at("ff_link")
    word = lambda n: g.word(link + A["FFL_" + n])                 # noqa: E731
    size, out = sizes(f, card), {}

    def far(name, n, seg):
        if seg and n:
            out[name] = m.read(m.lin(seg, 0), n)
    for c, l in INLINE.items():
        if (c, 0) in size and word(l):
            out[c] = m.read(g.ebase + word(l), size[c, 0])
    head = g.word(g.at("ff_ehead"))                # (the show has no link word: off the directory)
    for i in range(g.word(g.ebase + head + A["FFT_NCHUNK"])):
        e = struct.unpack("<BBBBIHH", m.read(g.ebase + head + A["FFT_DIR"] + A["FFD_SIZE"] * i, 12))
        if e[0] == A["FFC_ATTRACT"]:
            out["ATTR"] = m.read(g.ebase + head + e[4], e[6])
    out["the code"] = m.read(g.eat("ffe_tab"), g.word(g.eat("ffth") + FFTH_LEN))
    far("the first map", size["COLL", 0], word("MAP0"))
    far("the second map", size["COLL", 1], word("MAP1"))
    far("the clips", size.get(("SCENES", 1), 0), word("CLIPS"))
    if card == "vga":
        far("the ball", size["BALL", 0], word("BALL0"))
        far("the second ball", size.get(("BALL", 1), 0), word("BALL1"))
        for p, b in enumerate(m.planes(0, 65536)):
            out["plane %d" % p] = bytes(b)
        return out
    b0 = word("BALL0")
    head = m.read(m.lin(b0, 0), A["FFB_HEAD"])
    roll = A["FFB_HEAD"] + (A["FFB_NROLL"] + 1) * 4 * A["FFB6_ROWB"] * head[A["FFB_RH"]]
    blur = A["FFB_NBLUR"] * 8 * A["FFB6_ROWB"] * head[A["FFB_BH"]]
    if word("BALL1") == b0:
        far("the ball", roll + blur, b0)
    else:
        far("the ball", roll, b0)
        far("the blur", blur, word("BALL1"))
    far("the picture", size["ART", 0], word("IMG0"))
    if card == "herc":
        far("the picture's second band", size["ART", 1], word("IMG1"))
        far("the poses", size["ART", 2], word("POSE"))
    else:
        far("the poses", size["ART", 1], word("POSE"))
    return out


def start(g, card, f):
    """Enter, and stopped at the first frame. -> ((seconds, in reads, unpacking, reads, int 13h
    calls), memory() at ff_main.start)"""
    m = g.m
    b = m.read(0x13 * 4, 4)
    int13 = m.lin(struct.unpack_from("<H", b, 2)[0], struct.unpack_from("<H", b)[0])
    marks = {g.at(k): k for k in ("..@ff_t_read0", "..@ff_t_read1", "..@ff_t_decomp0", "..@ff_t_decomp1")}
    marks[int13] = "int 13h"
    begin, got = g.at("ff_main.start"), {}
    marks[begin] = "start"
    ends = {g.at("..@ff_t_loaded"): "loaded", g.at("ff_unload"): "unload"}

    def look(m, rec):                              # (the machine stands while it is read)
        if rec["addr"] == begin:
            g.ebase, g.vbase = (m.lin(g.word(g.at(n)), 0) for n in ("ff_eds", "ff_vds"))
            got.update(memory(g, card, f))
    t0 = m.status()["cycles"]
    with M.bp_trace(m, *marks, *ends, log=[k for k in marks if k != begin], cap=4000, on_hit=look) as tr:
        m.key("Enter")
        M.until(m, lambda _: [h for h in tr.hits if h["addr"] in ends], "the first frame", poll=0.05, guest=120)
        hits = [(marks.get(h["addr"]) or ends[h["addr"]], h["cycles"]) for h in tr.hits]
    hits = hits[:next(i for i, h in enumerate(hits) if h[0] in ends.values()) + 1]
    assert hits[-1][0] == "loaded", "the launch answered error %d" % m.read(g.at("ff_err"), 1)[0]
    rd, un = (ffe1.spans(hits, "..@ff_t_%s0" % n, "..@ff_t_%s1" % n) for n in ("read", "decomp"))
    return ((hits[-1][1] - t0) / M.GUEST_HZ, sum(rd) / M.GUEST_HZ, sum(un) / M.GUEST_HZ, len(rd), sum(
        n == "int 13h" for n, _ in hits)), got


def compare(was, got):
    bad = 0
    for k in sorted(set(was) | set(got)):
        x, y = was.get(k, b""), got.get(k, b"")
        if x != y:
            bad += 1
            n = sum(p != q for p, q in zip(x, y)) + abs(len(x) - len(y))
            i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            print("     %-28s %6d bytes, %d differ, the first at %d" % (k, len(y), n, i))
    print("     what the launch loaded: %d places, %d bytes, %s" % (
        len(got), sum(map(len, got.values())), "the same" if not bad else "%d places DIFFER" % bad), flush=True)
    return bad


def one(table, card, a):
    img, fft, code = TABLES[table]
    tree = Path(a.tree)
    ffe1.B, ffe1.Game.TABLE = tree, code
    out = ROOT / "build/flipper"
    out.mkdir(parents=True, exist_ok=True)
    machine, system = ffe1.MACHINE[card], "build/os8088-360.img"
    if table == "esc" and not (tree / img).exists():
        img, machine = OLD, BIG[card]
        system = "build/os8088-720.img" if card == "herc" else system
    home = out / ("load-%s-%s-%d.img" % (table, card, os.getpid()))
    shutil.copy(tree / img, home)
    f, bad = (tree / fft).read_bytes(), 0
    try:
        with os88ui.boot(system, apps=str(home), machine=machine, quick=True) as ui:
            g = ffe1.Game(ui, card)
            m, made = g.m, ""
            t0 = m.status()["cycles"]
            if a.ready:
                M.until(m, lambda _: (g.rebase(), m.read(g.at("ff_pre"), 1)[0])[1] >= 5, "the window ready", guest=90)
                s = (m.status()["cycles"] - t0) / M.GUEST_HZ
                made = "; the window was ready in %.1f" % s
                M.guest_sleep(m, max(0.5, 24 - s))
                g.rebase()
            for go in range(2 if a.twice else 1):
                t, got = start(g, card, f)
                print("%-4s %-4s %-8s %6.2f s: reads %.2f (%d, int 13h %d), unpacking %.2f%s%s" % (
                    table, card, "ready" if a.ready else "at once", t[0], t[1], t[3], t[4], t[2],
                    made, "; the second launch" if go else ""), flush=True)
                if a.save or a.against:
                    name = "%s-%s.mem" % (table, card)
                    if a.save and not go:
                        Path(a.save).mkdir(parents=True, exist_ok=True)
                        (Path(a.save) / name).write_bytes(pickle.dumps(got))
                    if a.against:
                        bad += compare(pickle.loads((Path(a.against) / name).read_bytes()), got)
                m.run()
                if a.twice and not go:
                    M.guest_sleep(m, 1)
                    m.key("Escape")
                    M.guest_sleep(m, 0.3)
                    ui._ui_done("the window again", limit=60)
                    M.guest_sleep(m, 24 if a.ready else 0.2)
                    g.rebase()
    finally:
        home.unlink(missing_ok=True)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", nargs="*")
    ap.add_argument("--tree", default=str(ROOT / "build"))
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--twice", action="store_true")
    ap.add_argument("--save")
    ap.add_argument("--against")
    a = ap.parse_args()
    os.chdir(ROOT)
    if set(a.what) - set(TABLES) - set(T.CARDS):
        ap.error("a table is %s, a card %s" % (" or ".join(TABLES), ", ".join(T.CARDS)))
    return 1 if sum(one(t, c, a) for t in TABLES if t in a.what or not set(a.what) & set(TABLES)
                    for c in T.CARDS if c in a.what or not set(a.what) & set(T.CARDS)) else 0


if __name__ == "__main__":
    sys.exit(main())
