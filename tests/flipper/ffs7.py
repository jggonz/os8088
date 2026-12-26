#!/usr/bin/env python3
"""ESCAPEMENT's WHEELS MARCH TO MOUNTAIN KING on the VGA (FLIPPER-SPEC 114.9; docs/plans/floppy-flipper/esc/ROUND7.md, 10).

A ball is put before the music box, Mountain King is chosen, and then the ball is held where it is while the song plays to its
end, thirty seconds: every image, what the sequencer has reached (the package's own [fs_ord], [fs_row]) against the frame each of the
five runs shows. The bars are reckoned from the song's source here (esc/music/emusic.py king()), not read from the engine.
  while the song is heard in its full dress, each of the five is on the frame its beat says, a tooth a beat; never a step back
  before it and after it, and with a sting over it, the clock has them, and they go on from where they were
  every colour on the glass is one of its run's (one image in five)
It counts the late images, how long a group of colours waits, and how far the frame is from the sound.

    python3 tests/flipper/ffs7.py [vga] [--silent]        with the music off: by the song's own seconds
"""
import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
import ffs3                 # noqa: E402  (before the others: it sets their table)
import ffs1                 # noqa: E402

ffesc, T = ffs1.ffesc, ffs3.T
A = ffesc.A
RUNS = dict(train=(5, 3), works=(4, 2), clockrim=(8, 4), floor=(4, 0), barrel=(5, 0))      # steps a beat, the frame on it
ROW = 21845 / 1193182                              # a row's seconds


def bars():
    """[[rows of a bar] a pattern], from the song's own arithmetic."""
    out = []
    D0, D1 = [12.8, 12.6, 11.0, 9.2, 8.0, 7.0, 6.67], [12.2, 11.4, 9.0, 8.0, 7.0, 6.4, 6.67]
    for p, h in enumerate([4, 5, 6, 7, 8, 9, 9]):
        n, room = 4 * h, 240 - 40 * (p == 0)
        d = [D0[p] + (D1[p] - D0[p]) * (i + .5) / n for i in range(n)]
        k, t, cum = room / sum(d), 0., [0]
        for x in d:
            t += x * k
            cum.append(int(round(t)))
        out.append([cum[4 * b + 4] - cum[4 * b] for b in range(h)])
    return out


BARS = bars()


def beat(ordr, row):
    ordr = min(ordr, 6)                            # (another song's place: nobody asks)
    b, r = sum(map(len, BARS[:ordr])), row - 40 * (ordr == 0)
    for i, n in enumerate(BARS[ordr]):
        if r < n or i == len(BARS[ordr]) - 1:
            return 2 * (b + i + r / n)
        r -= n


def run(silent, glass=5):
    card = "vga"
    rate = T.RATES[card]
    bad, late0, marched, shown, judged, wrong = [], 0, 0, {n: set() for n in RUNS}, 0, 0
    waits, ages, was, off, stung = {}, {}, None, 0, 0
    don = ffs3.donors(card)["GRAB"]
    with ffs3.boot(card) as ui:
        r = ffs3.Rig(ui, card)
        g, m = r.g, r.m
        pic = ffs1.Picture(card)
        r.put("ffe_tin", b"\0\0")
        r.put("ffe_tgo", b"\3")
        m.bp_exec(r.heard)
        m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec(r.end)
        if silent:
            m.write(g.at("ff_nomus"), b"\1")
        for _ in range(4):
            r.image(0)
        # (a song is offered after the one that was)
        r.stage(dict(don, did=[0] * 5, pick=0, dest=0, song=0, song_t=0, save_t=0, back=1, mid=0, hoot_t=0, board_t=0))
        i, held, older, after = 0, None, None, 0
        zrn, gw = g.vat("ffv_zrn"), g.vat("ffv_zgw")
        head = lambda n: ord(m.read(g.at(n), 1))       # noqa: E731
        while after < 60 and i < 1800:
            if held:                               # the ball stands: the song's thirty seconds are play's
                for n, v in held.items():
                    r.put("ffs_" + n, struct.pack("<i" if n in ("x", "y") else "<h", v))
            m0 = g.state()["miss"] if i == 0 else None
            if m0 is not None:
                late0 = m0
            if held is None and r.w("ffs_state")[0] == 0 and r.w("ffs_song")[0] == 2 and r.w("ffs_song_t")[0] < 285:
                held = dict(x=r.w("ffs_x", "i")[0], y=r.w("ffs_y", "i")[0], vx=0, vy=0)
            r.image(0)                             # (held at the frame's end: the sound's own words are still what this image was made by)
            i += 1
            place = head("fs_ord"), head("fs_row"), head("fs_fitn"), head("fs_stg"), head("fs_live")
            on = m.read(g.eat("ffz_mch"), 1)[0]
            rec = m.read(zrn, 10 * A["FFZ_NCYC"])
            src = m.read(gw, 8 * A["FFZ_NG"])
            fr = {}
            for n in RUNS:
                k = ffesc.CYCLERUNS.index(n)
                step, first = struct.unpack_from("<hH", rec, 10 * k + 6)[0], struct.unpack_from("<H", rec, 10 * k + 4)[0]
                fr[n] = (struct.unpack_from("<H", src, 8 * (A["FFZ_GCYC"] + k) + 2)[0] - first) // step if step > 0 else None
            song = r.w("ffs_song")[0]
            if silent:
                t = (300 - r.w("ffs_song_t")[0]) / 10 + .1 - r.w("ffs_tenth")[0] / rate
                rows = t / ROW
                want = song == 2 and r.w("ffs_state")[0] not in (A["FFST_FREEZE"], A["FFST_BACK"])
                at = [beat(min(6, int(q // 240)), q % 240) for q in (rows - 1.5, rows - .5, rows + .5, rows + 1.5)]
            else:
                want = place[2] == 1 and not place[3] and place[4] and struct.unpack("<H", m.read(g.at("fs_mseg"), 2))[0] == struct.unpack(
                    "<H", m.read(g.at("ff_songs") + 2, 2))[0]
                at = [beat(place[0], max(0, place[1] - 1) + d) for d in (.9, 1.1)]
            if bool(on) != bool(want):
                bad.append("image %d: they march %s, the song says %s (%s)" % (i, on, want, place))
            stung += bool(place[3]) and marched > 400
            if marched == 400 and on and not silent:   # a sting over the song: they are let go, and come back in step
                m.write(g.eat("ffe_mus"), bytes([ffs3.SH.N["FFZM_BEST"]]))
            if on:
                marched += 1
                for n, (s, a) in RUNS.items():
                    N = len(ffesc.runs_by_name()[n]["frames"])
                    ok = {int(b * s + a + 960) % N for b in at} | {int(b * s + a + 960 - .02) % N for b in at}
                    shown[n].add(fr[n])
                    if fr[n] not in ok and not m.read(g.eat("ffe_long"), 1)[0]:
                        bad.append("image %d: %s on frame %s, not %s (pattern %d, row %d)" % (i, n, fr[n], sorted(ok), place[0], place[1]))
                    if was and was[n] is not None and (fr[n] - was[n]) % N > N - 2:
                        bad.append("image %d: %s a step back, %d to %d" % (i, n, was[n], fr[n]))
            was = fr if on else None
            # how long a group of colours waits
            h, t_ = g.word(g.vat("ffv_pwh")), g.word(g.vat("ffv_pwt"))
            q, l = m.read(g.vat("ffv_pwq"), 128), []
            while h != t_ and len(l) < 70:
                l.append((struct.unpack_from("<H", q, h)[0] - g.v["ffv_zgw"]) // 8)
                h = (h + 2) % 128
            for k in list(ages):
                if k not in l:
                    if on:
                        waits[ages[k]] = waits.get(ages[k], 0) + 1
                    del ages[k]
            for k in l:
                ages[k] = ages.get(k, 0) + 1
            if on:
                off = max([off] + [ages[k] for k in ages])
            st = g.state()
            pic.note(st)
            if i % glass == 0 and older:
                w, _ = pic.either(pic.observed(m), st, older)
                judged += 1
                if w:
                    wrong += 1
                    print("     image %d: %d pixels of the glass wrong, %s" % (i, w, pic.where))
            older = st
            if marched and not on and song != 2:
                after += 1
        lates = g.state()["miss"] - late0
        m.bp_exec()
        m.run()
    print("==== vga%s: %d images, %d of them in step, %d under a sting, %d late; frames met %s" % (
        ", no music" if silent else "", i, marched, stung, lates, {n: len(v) for n, v in shown.items()}))
    print("     a group of colours waits, images: %s; at most %d; %d glasses, %d wrong; %d against the rule" % (sorted(waits.items()), off, judged, wrong, len(bad)))
    for b in bad[:14]:
        print("     " + b)
    return not bad and not wrong and marched > 900 and (silent or stung > 10) and all(len(v) == len(ffesc.runs_by_name()[n]["frames"]) for n, v in shown.items())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*")            # (the VGA alone)
    ap.add_argument("--silent", action="store_true")
    a_ = ap.parse_args()
    ffs1.build()
    sys.exit(0 if run(a_.silent) else 1)
