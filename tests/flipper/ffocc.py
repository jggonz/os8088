#!/usr/bin/env python3
"""Floppy Flipper: THE COVER - a ball on the floor is drawn UNDER the ramp's
rails (FLIPPER-SPEC 60) - counted, checked, looked at and priced.

    python3 tests/flipper/ffocc.py --count
    python3 tests/flipper/ffocc.py [vga|cga|herc ...] --check [--places N]
    python3 tests/flipper/ffocc.py [vga|cga|herc ...] --price [--images N]

    --count   the table's cover layer as tools/fftable.py packs it (host
              only): each card's block unpacked the way the video module
              unpacks it and compared with the layer, bit for bit; the near
              map against every place a ball's frame can be; an autoplayed
              game's images by where the ball is
    --check   THE PICTURE CHECK, a ball PUT at places where its frame lies on
              cover, once on the floor and once as on the ramp: the finished
              frame against tests/flipper/ffe1.py's Picture, which leaves a
              floor ball's pixels out where the layer has a bit and draws a
              ramp ball whole. One pixel of a floor ball over a rail, or one
              cut out of a ramp ball, is a wrong image. Pictures of the first
              place, both ways, go to build/flipper/occ-<card>-{under,over}.png
              (the played game's own check is ffe2.py --played, which uses the
              same Picture and counts its images on cover)
              And A BALL THAT MOVES SIX ADDRESSES (FLIPPER-SPEC 105.4; the
              CGA, the Hercules): its old box and its new meet in one word and
              the box round both is wider than a buffer. The new ball is whole
    --price   the replayed game of ffe8.py through the real frame: clocks in
              the cover's code by where a call ended, the compose, the
              retraces missed - and the same game with the cover SWITCHED OFF
              in the running module ([ffv_cvmask] = 0), the same boot

The guest is the TEST engine (make FFTEST=1, build/fftest/): it lets the host
put the ball somewhere. MartyPC's VGA charges no ISA wait states: the VGA's
clocks are floors. Suite rows flipper-cover-<card> (soak) run --check; --count
and --price are run by hand.
"""
import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffe8                # noqa: E402

T = ffe1.T
A = T.A
PER = {"vga": 4, "cga": 4, "herc": 8}


# ------------------------------------------------------------------- host --
def unpack(card):
    """The card's block as the module unpacks it (ffcov.inc ffv_covinit).
    -> (the module's map bytes, the near map a row every 4 lines of the
    table, its zones as the module keeps them, fftable's account)."""
    blk, info = T.cover_block(card)
    ny0, nyh, rows, nz = struct.unpack_from("<HHHH", blk, 0)
    part = np.frombuffer(blk[A["FFCV_ZONE"] + max(nz, A["FFCV_MAXZ"]) * A["FFCZ_SIZE"]:rows], np.uint8).reshape(-1, A["FFCV_NEARB"])
    assert ny0 % 4 == 0 and len(part) == nyh // 4
    near = np.zeros((T.cover_bits(card).shape[0] // 4, A["FFCV_NEARB"]), np.uint8)
    near[ny0 // 4:ny0 // 4 + len(part)] = part
    room = bytearray(A["FFCV_FINE" + card[0].upper()])
    at, base, zones = rows, A["FFCV_PAD"], []
    for i in range(nz):
        y0, lines, stride, xl, mid, split, xr = struct.unpack_from("<HHHHHHH", blk, A["FFCV_ZONE"] + i * A["FFCZ_SIZE"])
        zones.append(dict(y0=y0, y1=y0 + lines, stride=stride, xl=xl, mid=mid, split=split, xr=xr, base=base))
        line = base
        for _ in range(lines):
            n = blk[at]; at += 1
            if n == A["FFCV_AGAIN"]:               # (the line above, again)
                room[line:line + stride] = room[line - stride:line]
                n = 0
            for _ in range(n):
                a, k = blk[at], blk[at + 1]
                room[line + a:line + a + k] = blk[at + 2:at + 2 + k]
                at += 2 + k
            line += stride
        base = line
    assert base <= len(room)
    return bytes(room), near, zones, info


def reads(room, zones, want):
    """Every read the module can make of its map - a box's six bytes from
    every first address, on every line of every zone, by the zone's own rule
    (left of the middle, the middle, right of it) - against the layer's
    bytes there. -> (reads made, reads that are not the layer's)."""
    h = want.shape[0]
    wide = np.zeros((h, 80 + 12), np.uint8)
    wide[:, 6:86] = want                           # (addresses -6 .. 85)
    r = np.frombuffer(room, np.uint8)
    n = bad = 0
    cols = wide.any(0)
    for z in zones:
        for y in range(z["y0"], z["y1"]):
            rowp = z["base"] + (y - z["y0"]) * z["stride"]
            for a in range(0, 80 - 5):
                if not cols[a + 6:a + 12].any():   # (no line has cover there: the near map never sends it)
                    continue
                box = wide[y, a + 6:a + 12]
                n += 1
                at = a - (z["xl"] if a < z["mid"] else z["xr"])
                if z["mid"] <= a < z["split"] or not 0 <= at + A["FFCV_PAD"] < z["stride"]:
                    bad += bool(box.any())         # (the middle, or beside all that the zone holds: laid plain)
                    continue
                p = rowp + at
                bad += not np.array_equal(r[p:p + 6], box)
    return n, bad


def frames_of(card):
    """Each kind of the card's ball: (its opaque pixels - any frame of the
    kind - as a bool array, its hot spot in the card's pixels and lines)."""
    roll, blur, rhot, bhot = T.ball_pixels(card)
    xs = 2 if card == "herc" else 1
    arr = lambda fs: np.stack([np.array([list(r) for r in f], np.uint8) != 255 for f in fs]).any(0)   # noqa: E731
    out = [(arr(roll), (rhot[0] * xs, rhot[1]))]
    for k in range(len(blur) // 3):
        out.append((arr(blur[3 * k:3 * k + 3]), (bhot[k][0] * xs, bhot[k][1])))
    return out


def count():
    for card in T.CARDS:
        cov = T.cover_bits(card)
        room, near, zones, info = unpack(card)
        h, w = cov.shape
        per = PER[card]
        wt = {"vga": [1, 2, 4, 8], "cga": [0xC0, 0x30, 0x0C, 0x03],
              "herc": [0x80 >> p for p in range(8)]}[card]
        want = (cov.reshape(h, 80, per) * np.array(wt, np.uint16)).sum(2).astype(np.uint8)
        nread, badread = reads(room, zones, want)
        covered = np.zeros(h, bool)
        for z in zones:
            covered[z["y0"]:z["y1"]] = True
        ok = badread == 0 and not want[~covered].any()
        # the near map against every box a frame can make: no box that holds
        # cover may be missed (the reverse costs clocks, not pixels)
        anyb = want != 0
        miss = extra = hits = 0
        for f, (hx, hy) in frames_of(card):
            fh, fw = f.shape
            for sh in range(per if card != "herc" else 4):       # the frame's shift in its first address
                step = 1 if card != "herc" else 2
                cols = np.zeros(6, bool)
                for x in np.nonzero(f.any(0))[0]:
                    cols[(int(x) + sh * step) // per] = True
                rowsf = f.any(1)
                # a box at (address a, line y) truly holds cover where a
                # frame column's address and a frame row meet a cover byte
                true = np.zeros((h, 80), bool)
                for dy in np.nonzero(rowsf)[0]:
                    for dx in np.nonzero(cols)[0]:
                        true[:h - dy, :80 - dx] |= anyb[dy:, dx:]
                said = np.repeat(np.unpackbits(near, axis=1, bitorder="little").astype(bool)[:, :80], 4, axis=0)[:h]
                miss += int((true & ~said).sum())
                extra += int((said & ~true).sum())
                hits += int(true.sum())
        print("%-4s the layer %d pixels in %d addresses; the block %d bytes; the map unpacked %d of %d bytes in "
              "%d zone(s) (%d as one); every read a box can make of it (%d) IS the layer's bytes: %s"
              % (card, info["pixels"], info["addresses"], info["block"], info["unpacked"], len(room),
                 len(zones), info["whole"], nread, "yes" if ok else "NO (%d)" % badread))
        print("     the near map: %d of %d cells set; boxes on cover it misses: %d (must be 0); "
              "set with no cover under the frame: %.0f%% of its looks"
              % (info["near_set"], info["near_cells"], miss, 100.0 * extra / max(1, extra + hits)))
        assert ok and miss == 0
    # an autoplayed game, by where the ball is (VGA's grid: the model's)
    rec = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
S = checks.new_sim(K=ffsim.build_constants(140))
A = checks.Auto(S, seed=11)
out = []
for i in range(6144):
    k = A.keys()
    for j in range(4):
        S.step(k)
    out.append((S.x, S.y, S.level, S.state == ffsim.ST_PLAY))
json.dump(out, sys.stdout)
"""
    o = json.loads(subprocess.run([sys.executable, "-c", rec, str(ffe2.SIM)], check=True,
                                  capture_output=True, text=True).stdout)
    cov = T.cover_bits("vga")
    _, near, _, _ = unpack("vga")
    f, (hx, hy) = frames_of("vga")[0]
    n = up = hit = said = 0
    for x, y, level, play in o:
        if not play:
            continue
        n += 1
        up += level != 0
        px, ln = (x >> 8) - hx, int(y / 256 / 1.2) - hy
        if level or px < 0 or ln < 0 or ln + f.shape[0] > 600 or px + f.shape[1] > 320:
            continue
        hit += bool((cov[ln:ln + f.shape[0], px:px + f.shape[1]] & f).any())
        said += bool(near[ln >> 2, px >> 5] >> ((px >> 2) & 7) & 1)
    print("the autoplayed game, 6,144 images, a ball in play on %d: on the ramp %d (%.1f%%); on the floor and "
          "the near map says look %d (%.1f%%); its frame on cover %d (%.1f%%)"
          % (n, up, 100.0 * up / n, said, 100.0 * said / n, hit, 100.0 * hit / n))


def places(card, want):
    """Places (x in world pixels, card line) where a floor ball's roll frame
    lies on cover: free floor (the level-0 map), spread over the table, the
    ones with the most cover under the ball first in each band of lines."""
    _, tab = T.simmods()
    free = np.kron(np.frombuffer(bytes(tab["data"]["map0"]), np.uint8).reshape(300, 160) == 0,
                   np.ones((2, 2), bool)).astype(bool)
    cov = T.cover_bits(card)
    f, (hx, hy) = frames_of(card)[0]
    xs = 2 if card == "herc" else 1
    lines = cov.shape[0]
    cand = []
    for wy in range(0, 600, 3):
        for wx in range(0, 320, 3):
            if not free[wy, wx]:
                continue
            ln = wy * lines // 600
            x0, y0 = wx * xs - hx, ln - hy
            if x0 < 0 or y0 < 0 or y0 + f.shape[0] > lines or x0 + f.shape[1] > cov.shape[1]:
                continue
            c = int((cov[y0:y0 + f.shape[0], x0:x0 + f.shape[1]] & f).sum())
            if c:
                cand.append((c, wx, ln))
    out = []
    bands = max(1, want)
    for b in range(bands):
        lo, hi = lines * b // bands, lines * (b + 1) // bands
        v = sorted((t for t in cand if lo <= t[2] < hi), reverse=True)
        left = [t for t in v if t[1] < 160][:1]
        right = [t for t in v if t[1] >= 160][:1]
        out += left + right
    out = out[:want]
    # ...and balls that lie ACROSS the line two zones meet on (FLIPPER-SPEC
    # 60.7): left, middle and right of the table
    zs = unpack(card)[2]
    for z in zs[1:]:
        v = [t for t in cand if t[2] - hy < z["y0"] < t[2] - hy + f.shape[0] - 1]
        for lo, hi in ((0, 107), (107, 214), (214, 320)):
            out += sorted(t for t in v if lo <= t[1] < hi)[-1:]
    return sorted(set(out), key=lambda t: t[2])


# ------------------------------------------------------------------ guest --
def crop(m, pic, st, name, card):
    """The glass round the ball, enlarged (a CGA and a Hercules pixel are
    taller than wide: more lines' worth of zoom down than across)."""
    wd, ht, rgb = m.fbuf()
    a = np.frombuffer(rgb, dtype=np.uint8).reshape(ht, wd, 3)
    top = pic.top(st)
    if card == "vga":
        x, y, hw, hh, kx, ky = st["bx"] * 2, (st["by"] - top) * 2, 80, 56, 3, 3
    elif card == "cga":
        sx = wd // 320
        x, y, hw, hh, kx, ky = st["bx"] * sx, st["by"] - top + (ht - pic.d["view"]) // 2, 40 * sx, 28, 6 // sx, 7
    else:
        yo, xo = pic.yoff or (0, 0)
        x, y, hw, hh, kx, ky = st["bx"] * 2 + xo, st["by"] - top + yo, 80, 44, 3, 4
    part = a[max(0, y - hh):y + hh, max(0, x - hw):x + hw]
    big = np.kron(part, np.ones((ky, kx, 1), np.uint8))
    M.write_png_rgb(str(ffe1.OUT / name), big.shape[1], big.shape[0], big.tobytes())
    return ffe1.OUT / name


def check(g, card, want):
    """The ball put at each place, on the floor and as on the ramp."""
    m = g.m
    pic = ffe1.Picture(card)
    end = g.eat("..@ffe_t_end")
    spots = places(card, want)
    m.pause()
    seta = g.eat("ffe_set")
    m.write(seta, bytes([m.read(seta, 1)[0] | A["FFS_STILL"]]))
    m.run()
    bad = n = hidden = 0
    shots = {}
    yk = pic.d["yk"] / 65536.0
    for i, (c, wx, ln) in enumerate(spots):
        for level in (0, 1):
            g.stop(g.eat("..@ffe_t_keys")); m.bp_exec()
            wy = int((ln + 0.5) / yk * 256)
            m.write(g.eat("ffs_x"), struct.pack("<iihhHH", wx << 8, wy, 0, 0, level, A["FFST_PLAY"]))
            m.write(g.eat("ffe_tjk"), b"\1")
            # until the view stands, then three images to find one that is
            # the picture (a prop may change pose in one)
            m.bp_exec(end)
            prev, cam, still, w, tries = None, None, 0, None, 0
            for _ in range(200):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                st = g.state()
                still = still + 1 if st["cam"] == cam and not st["hide"] else 0
                cam = st["cam"]
                if still >= 3 and prev is not None:
                    obs = pic.observed(m)
                    if card == "herc" and pic.yoff is None:
                        pic.wrong(obs, pic.expect(prev), False)
                    o, e = pic.undisplay(obs.copy(), pic.expect(prev), pic.top(prev))
                    w = pic.wrong(o, e, False)
                    under = pic.under
                    tries += 1
                    if w == 0 or tries >= 4:
                        break
                prev = st
            m.bp_exec()
            assert w is not None, "the view never stood at place %d" % i
            n += 1
            oc = pic.on_cover(prev)
            good = w == 0 and prev["floor"] == (level == 0) and (under > 0) == (level == 0) and oc > 0
            hidden += under
            if not good:
                bad += 1
                M.write_png_rgb(str(ffe1.OUT / ("occ-%s-wrong%d.png" % (card, bad))), *m.fbuf())
                print("     WRONG at place %d (%d, line %d) level %d: %d pixels wrong; the ball at (%d, %d) frame %d, "
                      "sent as on the floor %d, %d of its pixels on cover, %d left out by the picture"
                      % (i, wx, ln, level, w, prev["bx"], prev["by"], prev["bfr"], prev["floor"], oc, under))
            if i == 0:
                shots[level] = crop(m, pic, prev, "occ-%s-%s.png" % (card, "over" if level else "under"), card)
            m.run()
    m.pause()
    m.write(seta, bytes([m.read(seta, 1)[0] & ~A["FFS_STILL"]]))
    m.run()
    print("     %d places where a ball's frame lies on cover (%d to %d of its pixels), each on the floor and as "
          "on the ramp: %d images, %d wrong; %d pixels in all left to the table under floor balls"
          % (len(spots), min(s[0] for s in spots), max(s[0] for s in spots), n, bad, hidden))
    for level, name in sorted(shots.items()):
        print("     the first place %s: %s" % ("as on the ramp" if level else "on the floor", name))
    return bad


def meet(g, card):
    """A blur frame drawn six addresses left of the last, from an odd one: the two boxes
    share a word and their union, 14 bytes, is no buffer's. The old place's box, written
    second, once put the table back over what the new ball has there: 2 pixels gone in
    640K's played game, one image in a few thousand. The place is given at the compose,
    over the engine's own, with the model still; the picture must be right at once."""
    m, pic = g.m, ffe1.Picture(card)
    comp, end, wide = g.eat("..@ffe_t_comp"), g.eat("..@ffe_t_end"), 4      # (world pixels an address)
    px, nroll = PER[card], A["FFB_NROLL"]
    m.pause()
    seta = g.eat("ffe_set")
    m.write(seta, bytes([m.read(seta, 1)[0] | A["FFS_STILL"]]))
    m.bp_exec(comp, end); m.run()

    def image(at):
        """One image with the ball at (x, line, frame) -> its state at its end."""
        while True:
            assert m.wait_stop(60) == "breakpoint"
            st = m.status()
            if m.lin(st["cs"], st["ip"]) == comp:
                m.write(g.eat("ffe_bcx"), struct.pack("<H", at[0])); m.write(g.eat("ffe_bcy"), struct.pack("<H", at[1]))
                m.write(g.eat("ffe_bfr"), struct.pack("<H", at[2])); m.write(g.eat("ffe_hide"), b"\0")
                m.run()
                continue
            s_ = g.state()
            m.run()
            return s_
    for _ in range(4):
        st = image((160, 400, nroll))
    top, bad, n = pic.top(st), 0, 0
    if card == "herc":
        m.pause(); pic.wrong(pic.observed(m), pic.expect(st), False); m.run()
    # (a place in the view that neither display is by, nor the other flipping things)
    deep = 72 if card == "herc" else 48
    line, ad = next((ln, ad_) for ln in range(top + 60, top + pic.d["view"] - 60, 4) for ad_ in range(15, 60, 2)
                    if all(ln + 40 < by or ln - 40 > by + deep or ad_ + 16 < bx or ad_ > bx + 32 for bx, by in pic.d["disp"]))
    for k in range(A["FFB_NBLUR"]):
        f = pic.frames[nroll + k]
        hx, hy = pic.bhot[k // 3]
        for sh in range(4):
            # what the frame has in its sixth address at this shift, and from which row
            col = 5 * px - sh * (px // 4)
            rows = np.nonzero((f[:, col:] != 255).any(axis=1))[0]
            if not len(rows) or rows[-1] < 9:
                continue
            x = 4 * ad + sh + hx
            old, new = (x + 6 * wide, line + 8, nroll + k), (x, line, nroll + k)
            image(old); image(old); image(new)
            st = image(new)
            m.pause()
            o, e = pic.undisplay(pic.observed(m).copy(), pic.expect(st), pic.top(st))
            w = pic.wrong(o, e, False)
            n += 1
            if w:
                bad += 1
                if bad <= 3:
                    M.write_png_rgb(str(ffe1.OUT / ("meet-%s-wrong%d.png" % (card, bad))), *m.fbuf())
                    print("     WRONG: frame %d at shift %d, the ball from %s to %s: %d pixels at %s"
                          % (nroll + k, sh, old[:2], new[:2], w, pic.bbox(o, e)))
            m.run()
    m.bp_exec(); m.pause()
    m.write(seta, bytes([m.read(seta, 1)[0] & ~A["FFS_STILL"]]))
    m.run()
    print("     a ball that moves six addresses, its two boxes meeting in one word: %d images, %d wrong%s"
          % (n, bad, "" if n >= 8 else "   <- TOO FEW TO SAY"))
    return bad + (n < 8)


def price(g, card, images=768, order=(True, False)):
    m = g.m
    out = subprocess.run([sys.executable, "-c", ffe8.RECORD, str(ffe2.SIM), str(ffe2.RATE[card]), str(images),
                          "4", "11"], check=True, capture_output=True, text=True).stdout
    inputs, _ = json.loads(out)
    names = ffe1.mark_names(g)
    for on in order:
        m.pause()
        m.write(g.vat("ffv_cvmask"), bytes([A["FFG_FLOOR"] if on else 0]))
        m.run()
        g.setting("Digit1", A["FFS_RATE2"], False)
        m.pause()
        m.write(g.eat("ffe_tn"), struct.pack("<H", 0)); m.write(g.eat("ffe_tgo"), b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec()
        s0, hits = g.state(), []
        for i in range(0, len(inputs), ffe2.RUN):
            chunk = inputs[i:i + ffe2.RUN]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk)); m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_ti"), struct.pack("<H", 0)); m.write(g.eat("ffe_tgo"), b"\3")
            with M.bp_trace(m, *names.keys(), log=True, cap=2000000) as tr:
                m.run()
                while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                    m.advance(frames=20)
            m.pause()
            hits += [(names[h["addr"]], h["cycles"]) for h in tr.hits if h["addr"] in names]
        s1 = g.state()
        m.write(g.eat("ffe_tgo"), b"\0"); m.run()
        f = lambda v: "%4d calls, mean %5d, median %5d, 95th %5d, worst %5d" % (    # noqa: E731
            len(v), sum(v) // len(v), v[len(v) // 2], v[int(len(v) * 0.95)], v[-1]) if v else "none"
        look = sorted(ffe1.spans(hits, "v_near0", "v_near1"))
        # the cover's own work: on the VGA ffv_cover, from its call to its
        # return; on the ring cards the blit, apart by whether it laid rows
        # under cover (the mark at their loop) - the cover's cost there is
        # the difference between the two kinds
        a_, b_ = ("v_cov0", "v_cov1") if card == "vga" else ("v_blit0", "v_blit1")
        calls, t0, cov = [], None, False
        for n_, c in hits:
            if n_ == a_:
                t0, cov = c, False
            elif n_ == "v_cov2":
                cov = True
            elif n_ == b_ and t0 is not None:
                calls.append((c - t0, cov))
                t0 = None
        plain = sorted(v for v, cv in calls if not cv)
        under = sorted(v for v, cv in calls if cv)
        comp = sorted(ffe1.spans(hits, "comp", "mid"))
        ncomp = len(comp)
        what = "ffv_cover" if card == "vga" else "the ball's blit"
        print("  the cover %s, %d images (clocks):" % ("ON" if on else "switched off", images))
        print("    the look (every compose with a ball)    %s" % f(look))
        print("    %-16s no row under cover   %s" % (what + ",", f(plain)))
        print("    %-16s rows under cover     %s" % ("", f(under)))
        if card == "vga":
            print("    the cover in all, a frame over the run  %d" % ((sum(look) + sum(plain) + sum(under)) // images))
        elif under and plain:
            print("    the cover in all, a frame over the run  about %d (the look, and the covered blits over the "
                  "plain blit's mean)" % ((sum(look) + sum(under) - len(under) * (sum(plain) // len(plain))) // images))
        else:
            print("    the cover in all, a frame over the run  %d (the look)" % (sum(look) // images))
        print("    the compose (FFV_BALLC), %4d            mean %d, 95th %d, worst %d"
              % (ncomp, sum(comp) // ncomp, comp[int(ncomp * 0.95)], comp[-1]))
        print("    retraces missed %d in %d frames" % (s1["miss"] - s0["miss"], s1["frames"] - s0["frames"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--price", action="store_true")
    ap.add_argument("--places", type=int, default=24)
    ap.add_argument("--images", type=int, default=768)
    ap.add_argument("--off-first", action="store_true", help="--price: the run with the cover off before the one with it")
    a = ap.parse_args()
    if a.count or not (a.check or a.price):
        count()
    bad = 0
    if a.check or a.price:
        ffe2.build()
        ffe1.OUT.mkdir(parents=True, exist_ok=True)
        for card in a.cards:
            with ffe2.boot(card) as ui:
                g = ffe1.Game(ui, card)
                g.start()
                ffe2.normals(g)
                print("==== %s: the cover%s" % (card, " (floors: MartyPC charges no ISA wait states)"
                                                if card == "vga" else ""))
                if a.check:
                    bad += check(g, card, a.places)
                    if card != "vga":
                        bad += meet(g, card)
                if a.price:
                    price(g, card, a.images, (False, True) if a.off_first else (True, False))
                g.m.run(); g.m.key("Escape"); g.m.advance(frames=30)
    sys.exit(1 if bad else 0)
