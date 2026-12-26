#!/usr/bin/env python3
"""THE SCROLL IN HALF-STEPS on the glass (FLIPPER-SPEC 67), CGA and Hercules.

Not a suite row. A played game is replayed through the real frame (the TEST
engine, as ffe2.py --frames has it) with the fine scroll on, and THE FINISHED
FRAME OF EACH REFRESH is held to the table: at the image's own present the
half-view - the table from the half line, the ball halfway - and a refresh
later the whole step's, the ball at its place. A frame that is neither is a
torn one (or a wrong one) and fails. Counted: the images whose view moved,
those given a half-step, and the frames that ran late. Then attract's pan the
same way (whatever step an image it has), where no ball is drawn; and the
game again with the fine scroll off, where no image may be halved.

    python3 tests/flipper/ffe12.py [cga|herc ...] [--images N] [--from N]
    python3 tests/flipper/ffe12.py --every [cga|herc ...]

--every: THE SAME GAME AT EVERY REFRESH with the fine scroll (FLIPPER-SPEC 101.4):
each image is a refresh of its own and the view goes by lines. Each finished
frame is held to the table from the image's own line, with its ball, and the line to
the camera's rule (ffcam.py, its speeds by lines); the smallest
step met is a line on the CGA and two on the Hercules; attract's pan moves half a
row in each of a frame's two images; and the key that goes back to half refresh
leaves the view on a whole row.

A sprite that is changing pose is not judged in the frames round its change
(ffe2.py --played judges those), nor are the two displays (ffe9.py does).
"""
import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffcam               # noqa: E402
import os88marty as M      # noqa: E402

A = ffe1.T.A
BEHINDH = 2          # halved images of a run whose ball may stand a refresh at its last place


class Glass:
    """Finished frames against the table at a line, the ball at a place."""

    def __init__(self, g, pic):
        self.g, self.pic, self.said = g, pic, 0
        self.perb = 8 if g.card == "herc" else 4
        self.box = [None if "lamp" in f else (f["x"] * self.perb, f["y"], f["w"] * self.perb, f["h"])
                    for f in ffe1.T.sprites(g.card)]

    def wrong(self, obs, st, poses, balls=()):
        """Pixels of obs that are not state st's. poses: every pose tuple held
        round this frame; a sprite that differs among them is not judged, nor
        is a ball's box at any place of `balls`."""
        pic = self.pic
        top = pic.top(st, True)
        o, e = pic.undisplay(obs.copy(), pic.expect(st, True), top)
        h = e.shape[0]
        y0, x0 = pic.yoff if self.g.card == "herc" else (0, 0)
        for i, b in enumerate(self.box):
            if b is None or len({p[i] for p in poses}) < 2:
                continue
            a, z = max(b[1] - top, 0), min(b[1] + b[3] - top, h)
            if a < z:
                o[y0 + a:y0 + z, x0 + b[0]:x0 + b[0] + b[2]] = 0
                e[a:z, b[0]:b[0] + b[2]] = 0
        for b in balls:
            x, y = b["bx"] * pic.xs, b["by"] - top
            a, z = max(y - 24, 0), min(y + 25, h)
            l, k = max(x - 24 * pic.xs, 0), x + 25 * pic.xs
            if a < z:
                o[y0 + a:y0 + z, x0 + l:x0 + k] = 0
                e[a:z, l:k] = 0
        w = pic.wrong(o, e, True)
        self.at = pic.bbox(o, e) if w else None
        return w

    def tell(self, what, w, st, extra=""):
        self.said += 1
        if self.said <= 6:
            extra += " at %s of the view" % (self.at,) if w else ""
            name = "e12-%s-wrong%d.png" % (self.g.card, self.said)
            M.write_png_rgb(str(ffe1.OUT / name), *self.g.m.fbuf())
            print("     WRONG: image %d, %s: %d pixels; view %d, ball %d,%d%s (%s)"
                  % (st["frames"], what, w, st["cam"], st["bx"], st["by"], extra, name))


def follow(g, glass, n, hmax=0):
    """n images: the frame at P(N) + 1 refresh and at + 2. -> counts."""
    m = g.m
    end, wait = g.eat("..@ffe_t_end"), g.eat("..@ffe_t_wait")
    c = dict(images=0, moved=0, can=0, half=0, ball=0, frames=0, torn=0, behind=0, behindh=0, miss=g.state()["miss"])
    prev = None
    poses = []
    for i_ in range(n):
        # just after a present: the frame that has finished is the one before
        # it - the last image's second refresh, its whole step
        m.bp_exec(end)
        m.run()
        assert m.wait_stop(60) == "breakpoint", "image %d of %d never came" % (i_, n)
        obs, now = glass.pic.observed(m), g.state()
        poses = (poses + [now["pose"]])[-4:]
        if prev is not None:
            c["frames"] += 1
            w = glass.wrong(obs, prev, poses)
            if w:
                c["torn"] += 1
                glass.tell("the whole step", w, prev)
        moved = prev is not None and now["cam"] != prev["cam"]
        hf = m.read(g.eat("ffe_hf"), 1)[0] if moved and "ffe_hf" in g.e else 0
        h = dict(now)
        if hf:
            h["cam"] = g.word(g.vat("ffv_hline"))
            if not min(prev["cam"], now["cam"]) <= h["cam"] <= max(prev["cam"], now["cam"]) \
                    or abs(2 * h["cam"] - prev["cam"] - now["cam"]) > 1:
                c["torn"] += 1
                glass.tell("the half line %d is not halfway from %d" % (h["cam"], prev["cam"]), 0, now)
            if hf & 2:
                h["bx"], h["by"] = g.word(g.eat("ffe_mx")), g.word(g.eat("ffe_my"))
                if h["bx"] != (prev["bx"] + now["bx"]) // 2 or h["by"] != (prev["by"] + now["by"]) // 2:
                    c["torn"] += 1
                    glass.tell("the ball's halfway place is %d,%d, from %d,%d"
                               % (h["bx"], h["by"], prev["bx"], prev["by"]), 0, now)
        c["images"] += 1
        c["moved"] += moved
        c["can"] += moved and abs(now["cam"] - prev["cam"]) <= 2 * hmax
        c["half"] += bool(hf)
        c["ball"] += bool(hf & 2)
        # the wait for the next present: the first rise has gone, and the frame
        # that has finished is this image's first refresh
        m.bp_exec(wait)
        m.run()
        assert m.wait_stop(60) == "breakpoint", "image %d of %d never came" % (i_, n)
        obs, nx = glass.pic.observed(m), g.state()
        per = m.read(g.eat("ffe_kmid"), 1)[0]
        if prev is not None and (hf or not moved or per):
            c["frames"] += 1
            pp = poses + [nx["pose"]]
            w = glass.wrong(obs, h, pp)
            # (work past the second rise already: the frame finished is the
            # second refresh, whole)
            if w and hf and not per:
                w = min(w, glass.wrong(obs, now, pp))
            if w and not glass.wrong(obs, h, pp, (prev, h)):
                # right but for the ball's box, still or partly the last
                # image's: sprites' lines went first, or the image's work ran
                # past the first rise, and the beam was at the ball
                # (FLIPPER-SPEC 52: for one refresh, and the engine before the
                # half-steps does it too). Counted, and in halved images
                # BEHINDH at most: a second box written whatever the beam is
                # 19 of 109
                c["behind"] += 1
                c["behindh"] += bool(hf)
                w = 0
            if w:
                c["torn"] += 1
                glass.tell("the half-view" if hf else "the first refresh", w, h,
                           " (half %d, from %d to %d; the image before: %d; %s)"
                           % (hf, prev["cam"], now["cam"], prev.get("hf", 0),
                              "on time" if per else "its work past the first rise"))
        now["hf"] = hf
        prev = now
    m.bp_exec()
    c["late"] = g.state()["miss"] - c.pop("miss")
    return c


def follow1(g, glass, n, rule=False):
    """n images at every refresh: each one's frame, finished, at the next present -
    and (rule) its line, by the camera's rule in ffcam.py given what the guest's was"""
    m, word = g.m, lambda k: g.word(g.eat(k))
    d = ffe1.T.card_desc(g.card)
    cam = dict(cam=word("ffe_cam"), dir=(m.read(g.eat("ffe_cdir"), 1)[0] ^ 0x80) - 0x80, since=word("ffe_since"))
    c = dict(images=0, moved=0, torn=0, behind=0, rule=0, late=g.state()["miss"])
    steps, older, prev, poses = {}, None, None, []
    m.bp_exec(g.eat("..@ffe_t_end"))
    for i_ in range(n):
        m.run()
        assert m.wait_stop(60) == "breakpoint", "image %d of %d never came" % (i_, n)
        obs, now = glass.pic.observed(m), g.state()
        poses = (poses + [now["pose"]])[-4:]
        if rule:
            fl, vy = m.read(g.eat("ffe_tcf"), 1)[0], struct.unpack("<h", m.read(g.eat("ffe_tvy"), 2))[0]
            want = ffcam.step(d, cam, word("ffe_bmy"), abs(vy) * 2 * d["yk"] >> 16, vy < 0, bool(fl & 1),
                              word("ffe_tct") if fl & 2 else None, rate2=True, fine=True)
            if want != now["cam"]:
                c["rule"] += 1
                glass.tell("the rule's line is %d (%s)" % (want, cam["why"]), 0, now)
                cam["cam"] = now["cam"]
        if prev is not None:
            c["images"] += 1
            dy = now["cam"] - prev["cam"]
            steps[dy] = steps.get(dy, 0) + 1
            c["moved"] += bool(dy)
            w = glass.wrong(obs, prev, poses)
            if w and older is not None and not glass.wrong(obs, prev, poses, (older, prev)):
                c["behind"] += 1                   # (the ball's box alone, behind the beam: as in follow)
                w = 0
            if w:
                c["torn"] += 1
                glass.tell("at every refresh", w, prev, " (from %d; the next %d)" % (older["cam"] if older else -1, now["cam"]))
        older, prev = prev, now
    m.bp_exec()
    c["late"] = g.state()["miss"] - c["late"]
    return c, steps


def report(name, c):
    print("     %-28s %d images, the view moved on %d (%d by a step the card halves): halved on %d (%d%% of them), the ball with it on %d; "
          "%d frames read, %d wrong; the ball's box behind the beam at a present: %d (%d halved); %d late"
          % (name, c["images"], c["moved"], c["can"], c["half"], 100 * c["half"] // max(1, c["can"] or c["moved"]), c["ball"],
             c["frames"], c["torn"], c["behind"], c["behindh"], c["late"]))


def script(g, inputs):
    """The replay: inputs written, the engine let go (it holds at the end)."""
    m = g.m
    m.write(g.eat("ffe_tin"), bytes(inputs))
    m.write(g.eat("ffe_tn"), struct.pack("<H", len(inputs)))
    m.write(g.eat("ffe_ti"), struct.pack("<H", 0))
    m.write(g.eat("ffe_tgo"), b"\3")


def fine(g, on):
    cur = g.m.read(g.eat("ffe_set"), 1)[0]
    g.m.write(g.eat("ffe_set"), bytes([cur | A["FFS_FINE"] if on else cur & ~A["FFS_FINE"]]))


def every(card, images, first, attract=True):
    d = ffe1.T.card_desc(card)
    row = d["cam3"]["row"]
    with ffe2.boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        pic = ffe1.Picture(card)
        ffe1.check(g, pic, 4)
        glass = Glass(g, pic)
        ffe2.normals(g)
        out = subprocess.run([sys.executable, "-c", ffe2.RECORD2, str(ffe2.SIM), str(ffe2.RATE[card]),
                              str(first + images + 40), "4"], check=True, capture_output=True, text=True).stdout
        inputs, _ = json.loads(out)
        m.pause()
        m.write(g.eat("ffe_tn"), struct.pack("<H", 0))
        m.write(g.eat("ffe_tgo"), b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec()
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] | A["FFS_FINE"] | A["FFS_RATE2"]]))
        print("==== %s: every refresh, the view by lines: every finished frame" % card)
        tot, hist = None, {}
        for at in range(0, images, ffe2.RUN):
            k = min(ffe2.RUN, images - at)
            script(g, inputs[at:at + k])
            c, h = follow1(g, glass, 2 * k - 3, rule=True)
            while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                m.run(); m.advance(frames=4); m.pause()   # host: guest frames, counted
            tot = c if tot is None else {n: tot[n] + c[n] for n in c}
            for v, n in h.items():
                hist[v] = hist.get(v, 0) + n
        small = min(abs(v) for v in hist if v)
        print("     the game: %d images, the view moved on %d, %d wrong, %d not at the rule's line; the ball's box behind the beam %d; %d late (this machine's)\n"
              "       lines an image: %s" % (tot["images"], tot["moved"], tot["torn"], tot["rule"], tot["behind"], tot["late"],
                                           "  ".join("%d: %d" % v for v in sorted(hist.items()))))
        ok = not tot["torn"] and not tot["rule"] and tot["behind"] <= tot["images"] // 50 and small == row and any(v % d["rowl"] for v in hist)
        # the view between two rows, and back to half refresh by the key
        g.m.write(g.eat("ffe_tgo"), b"\0")
        a = g.eat("ffe_cam")
        cam = max(g.word(a) // d["rowl"], 1) * d["rowl"] - row
        m.write(a, struct.pack("<H", cam))
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] | A["FFS_STILL"]]))
        m.key("Digit1", down=True, up=False)
        m.run(); m.advance(frames=8); m.key("Digit1", down=False, up=True); m.advance(frames=8); m.pause()   # host: guest frames, counted
        now = g.word(a)
        print("     half refresh by its key, the view at line %d: at %d now" % (cam, now))
        ok &= now % d["rowl"] == 0 and not m.read(g.eat("ffe_set"), 1)[0] & A["FFS_RATE2"]
        if not attract:                            # (640K: ffk2.py --halves-every)
            m.run(); m.key("Escape"); m.advance(frames=30)   # host: guest frames, counted
            print("     %s: %s" % (card, "every frame is the table at its line" if ok else "FAILED"))
            return ok
        # attract's pan
        m.write(g.eat("ffe_set"), bytes([m.read(g.eat("ffe_set"), 1)[0] & ~A["FFS_STILL"] | A["FFS_RATE2"]]))
        m.write(g.eat("ffe_clip"), b"\xff")
        m.write(g.eat("ffs_state"), struct.pack("<H", A["FFST_OVER"]))
        m.write(g.eat("ffa_auto"), b"\1")
        m.write(g.eat("ffa_over"), struct.pack("<H", 1000))
        for _ in range(40):
            m.run(); m.advance(frames=4); m.pause()   # host: guest frames, counted
            if m.read(g.eat("ffe_attr"), 1)[0]:
                break
        else:
            assert False, "attract did not begin"
        m.run(); m.advance(frames=60); m.pause()   # host: guest frames, counted
        c, h = follow1(g, glass, 100)
        print("     attract's pan: %d images, %d wrong; lines an image: %s" % (c["images"], c["torn"], sorted(h.items())))
        ok &= not c["torn"] and set(h) <= {-row, 0, row} and h.get(row, 0) + h.get(-row, 0) > 60
        m.run(); m.key("Escape"); m.advance(frames=30)   # host: guest frames, counted
        print("     %s: %s" % (card, "every frame is the table at its line" if ok else "FAILED"))
        return ok


def run(card, images, first, attract=True, quick=False):
    with ffe2.boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        if quick:                                  # (what FFE_INIT does for a machine with time: 101.5)
            m.write(g.eat("ffe_k") + A["FFK_HMAX"], struct.pack("<H", 0x7FFF))
        hmax = g.word(g.eat("ffe_k") + A["FFK_HMAX"]) if "FFK_HMAX" in A and "ffe_hf" in g.e else 0
        pic = ffe1.Picture(card)
        ffe1.check(g, pic, 4)                      # (finds where the Hercules's field sits)
        glass = Glass(g, pic)
        ffe2.normals(g)
        out = subprocess.run([sys.executable, "-c", ffe2.RECORD2, str(ffe2.SIM), str(ffe2.RATE[card]),
                              str(first + images + 40), "4"], check=True, capture_output=True, text=True).stdout
        inputs, _ = json.loads(out)
        m.pause()
        fine(g, True)
        m.write(g.eat("ffe_tn"), struct.pack("<H", 0))       # a new game
        m.write(g.eat("ffe_tgo"), b"\2")
        m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
        assert m.wait_stop(60) == "breakpoint"
        m.bp_exec()
        print("==== %s: the scroll in half-steps, every refresh's finished frame" % card)
        ok, at = True, 0
        while at < first:                          # (to the part of the game asked for)
            k = min(ffe2.RUN, first - at)
            script(g, inputs[at:at + k])
            m.run()
            while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                m.advance(frames=20)
            m.pause()
            at += k
        tot = None
        while at < first + images:
            k = min(ffe2.RUN, first + images - at)
            script(g, inputs[at:at + k])
            c = follow(g, glass, k - 2, hmax)
            while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                m.run(); m.advance(frames=4); m.pause()
            tot = c if tot is None else {n: tot[n] + c[n] for n in c}
            at += k
        report("the game", tot)
        # (nine in ten of the steps a card halves; the CGA's 16 lines is two in three)
        ok &= tot["behindh"] <= BEHINDH
        ok &= not tot["torn"] and (quick or not tot["can"] or tot["ball" if attract else "half"] >= 0.6 * tot["can"])   # (640K's ball lies on the table as the view moves)
        # the option off: one step, as it always was
        fine(g, False)
        script(g, inputs[at:at + 40])
        hon = 0
        m.bp_exec(g.eat("..@ffe_t_end"))
        for _ in range(38):
            m.run()
            assert m.wait_stop(60) == "breakpoint"
            hon += "ffe_hf" in g.e and m.read(g.eat("ffe_hf"), 1)[0] != 0
        m.bp_exec()
        print("     the fine scroll off: %d of 38 images halved" % hon)
        ok &= not hon
        if not attract:                            # (640K has no show: ffk2.py --halves)
            m.run(); m.key("Escape"); m.advance(frames=30)
            print("     %s: %s" % (card, "every frame is the table at its line" if ok else "FAILED"))
            return ok
        # attract, which this engine does not open in: asked for
        fine(g, True)
        m.write(g.eat("ffe_tgo"), b"\0")
        m.write(g.eat("ffe_clip"), b"\xff")
        m.write(g.eat("ffs_state"), struct.pack("<H", A["FFST_OVER"]))
        m.write(g.eat("ffa_auto"), b"\1")
        m.write(g.eat("ffa_over"), struct.pack("<H", 1000))
        for _ in range(40):
            m.run(); m.advance(frames=4); m.pause()
            if m.read(g.eat("ffe_attr"), 1)[0]:
                break
        else:
            assert False, "attract did not begin"
        m.run(); m.advance(frames=20); m.pause()
        c = follow(g, glass, 60, hmax)
        report("attract's pan", c)
        ok &= not c["torn"] and c["half"] == c["moved"] and not c["late"]
        # ...and the pan made to go at 16 lines an image: no step of the model
        # is between a present and the next image's rows, so on the CGA they
        # are ready while the half-view still shows where they fall
        s1 = g.ebase + g.word(g.eat("ffe_l") + A["FFL_DESC"]) + A["FFP_CAM1"] + A["FFPC_S"]
        old = m.read(s1, 2)
        for sp in (16, 32):
            m.write(s1, struct.pack("<H", sp))
            m.bp_exec(g.eat("..@ffe_t_end"))
            cam = []
            for _ in range(20):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                cam.append(g.state()["cam"])
            if 16 in [abs(a - b) for a, b in zip(cam, cam[1:])]:
                break
        c = follow(g, glass, 90, hmax)
        m.write(s1, old)
        report("the pan at 16 lines an image", c)
        ok &= not c["torn"] and c["half"] == c["moved"] and not c["late"]
        m.run(); m.key("Escape"); m.advance(frames=30)
        print("     %s: %s" % (card, "every frame is the table at its line" if ok else "FAILED"))
        return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["cga", "herc"])
    ap.add_argument("--images", type=int, default=256)
    ap.add_argument("--from", dest="first", type=int, default=0, help="images of the game played unread first")
    ap.add_argument("--quick", action="store_true", help="every step may be halved, the Hercules's chase too")
    ap.add_argument("--every", action="store_true", help="the ball and the view at every refresh")
    a = ap.parse_args()
    ffe1.OUT.mkdir(parents=True, exist_ok=True)
    ffe2.build()
    ok = True
    for card in a.cards:
        ok = (every(card, a.images, a.first) if a.every else run(card, a.images, a.first, quick=a.quick)) and ok
    sys.exit(0 if ok else 1)
