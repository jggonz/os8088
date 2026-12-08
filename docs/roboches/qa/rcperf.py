#!/usr/bin/env python3
"""rcperf.py - RobotChess animation timing and profile on MartyPC (XT, 4.77 MHz).

Not a suite row: the measuring instrument behind the XT speed work in
docs/HOW-ROBOTCHESS-WAS-BUILT.md. Run from the repo root:

    python3 docs/roboches/qa/rcperf.py --adapter vga
    python3 docs/roboches/qa/rcperf.py --adapter cga --top 30

It plays e2-e4 (a walk), d7-d5, then e4xd5 (a walk and a Battle Stage), or
with --game long a line in which every robot walks and every robot captures
(pawn, knight, queen, bishop, king, rook: all six attacks), and reports, from guest CYCLES only (never host time):

  * the length of every walk and battle frame, and their means;
  * a sampling profile: the guest is stopped at pseudo-random cycle
    intervals and its flat IP is bucketed by the nearest label in the
    package's NASM map (package code), or as `kernel` / `other`;
  * with --frames DIR, every COMPLETED animation frame (the frame counter
    moved, the gfx lock was taken and came free again) as DIR/<move>_<mode>
    _<frame>.png, the board canvas only, plus DIR/frames.txt of their md5s.
    `--compare A B` diffs two such runs: a speed change that keeps quality
    reports every frame identical. Every piece's idle phase is pinned to 0
    before each move so both runs draw the same robots.

The adapter table, symbols and helpers are rcqa.py's.
"""
import argparse, os, re, sys, collections, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rcqa  # noqa: E402
from rcqa import os88ui, os88marty, sq, MODE_IDLE, MODE_WALK, MODE_BATTLE  # noqa: E402

XT_HZ = 4772728.0

# every robot walks (knights arc) and every robot captures once
GAMES = {
    "short": ["e2e4", "d7d5", "e4d5"],
    "long": ["e2e4", "d7d5", "e4d5", "g8f6", "b1c3", "f6d5", "c3d5", "d8d5",
             "f1c4", "c8g4", "c4d5", "g4d1", "e1d1", "b7b5", "a2a4", "b5a4",
             "a1a4"],
}


def code_labels(path):
    """(offset, name) of every label in the package map, sorted."""
    out = []
    for line in open(path):
        m = re.match(r"\s+([0-9A-F]+)\s+([0-9A-F]+)\s+([A-Za-z_][\w.]*)\s*$", line)
        if m:
            out.append((int(m.group(1), 16), m.group(3)))
    out.sort()
    return out


def bucket(labels, off, top_only):
    import bisect
    i = bisect.bisect_right(labels, (off, "\xff")) - 1
    if i < 0:
        return "?"
    name = labels[i][1]
    if top_only:
        name = name.split(".")[0]
    return name


class Perf:
    def __init__(self, rc, labels, top_only, frames_dir=None):
        self.rc, self.m = rc, rc.m
        self.frames_dir = frames_dir
        self.watch = []
        self.dump = None
        self.vga = False
        self.manifest = []
        self.lockf = self.m.sym("gfx_lock_flag")
        self.labels, self.top_only = labels, top_only
        self.hits = collections.Counter()
        self.phase_hits = {"walk": collections.Counter(),
                           "battle": collections.Counter(),
                           "end": collections.Counter()}
        self.seed = 12345
        self.frames = {"walk": [], "battle": [], "end": []}

    def step(self):
        """Run 15..45K cycles (pseudo-random), stop, return (cycles, flat_ip)."""
        self.seed = (self.seed * 1103515245 + 12345) & 0x7FFFFFFF
        self.m.advance(cycles=15000 + (self.seed >> 8) % 30000)
        st = self.m.status()
        return st["cycles"], st["flat_ip"]

    def sample(self, ip, seg, phase):
        base = seg << 4
        if base <= ip < base + 0x10000:
            b = bucket(self.labels, ip - base, self.top_only)
        elif 0x600 <= ip < 0x600 + 0x10000:
            b = "kernel"
        else:
            b = "other"
        self.hits[b] += 1
        if phase:
            self.phase_hits[phase][b] += 1

    def u16(self, name):
        return os88marty._u16(self.rc.rd(name, 2))

    def s16(self, name):
        v = self.u16(name)
        return v - 0x10000 if v & 0x8000 else v

    def region(self, mode):
        """The canvas rows the ORIGINAL renderer repaints for the frame just
        drawn: a walk frame its span, a battle frame the stage's rows, the
        rest (a battle's first frame, the final position) everything."""
        bh = self.u16("rc_bh")
        if mode == MODE_WALK:
            y0, y1 = self.s16("rc_wk_y0"), self.s16("rc_wk_y1")
            lo = min(y0, y1) - self.s16("rc_wk_sy0") - 36
            hi = max(y0, y1) + 8
        elif mode == MODE_BATTLE and self.rc.rd("rc_bat_frm") > 0:
            lo = self.u16("rc_bat_y0")
            hi = lo + self.u16("rc_bat_h")
        else:
            lo, hi = 0, bh - 1
        return max(0, lo), min(bh - 1, hi)

    def grab(self, tag, mode):
        """Save the board canvas as it is on screen now."""
        from PIL import Image
        x0, y0 = self.u16("rc_bx0"), self.u16("rc_cy0")
        bw, bh = self.u16("rc_bw"), self.u16("rc_bh")
        if self.vga:
            # VIDEO MEMORY, not `fbuf`: that is the card's last SCANOUT, so
            # rows a blit wrote below the beam still show the frame before -
            # a torn capture that differs run to run. Plane 0 is the board's
            # 1bpp ink (BLIT1 pens white 15 / black 0) at 80 bytes a row (12h, 10h).
            raw = self.m.planes(offset=y0 * 80, length=bh * 80, planes=(0,))[0]
            img = Image.frombytes("1", (640, bh), bytes(raw)).convert("RGB")
            img = img.crop((x0, 0, x0 + bw, bh))
        else:
            # A 1bpp card's video memory, for the same reason
            w, h, rows = self.m.vram()
            px = bytes(b"".join(bytes(rows[y][x0:x0 + bw])
                                for y in range(y0, y0 + bh)))
            img = Image.frombytes("L", (bw, bh), px).point(
                lambda v: 255 if v else 0).convert("RGB")
        md5 = hashlib.md5(img.tobytes()).hexdigest()
        img.save(os.path.join(self.frames_dir, tag + ".png"))
        lo, hi = self.region(mode)
        self.manifest.append("%s %s %d %d" % (tag, md5, lo, hi))

    def lock_free(self, polls=3):
        """The gfx lock free across `polls` samples a few ms apart: a frame
        is done (the worker then sleeps two ticks), not between two calls."""
        for _ in range(polls):
            if self.m.read(self.lockf, 1)[0]:
                return False
            self.m.advance(cycles=8000)
        return True

    def keys(self, a, b):
        rc = self.rc
        rc.goto(sq(a))
        rc.key("Enter")
        rc.goto(sq(b))
        # pin every robot's idle phase so two builds draw the same frames
        os88marty.pkg_write(self.m, rc.win, rc.sym["rc_idle_ph"], b"\0")
        os88marty.pkg_write(self.m, rc.win, rc.sym["rc_idle_cnt"], b"\1")
        # taken, not finished: the walk starts on the worker at once and a
        # wait for an idle UI would let its first frames go by unseen
        self.m.run()
        rc.ui.press("Enter", done=False)
        return self.m.status()["cycles"]

    def repaints(self, n):
        """N whole-window repaints, each the I key's (invert on, then off):
        timed from the key to the lock coming free for good."""
        rc = self.rc
        self.frames["repaint"] = []
        self.phase_hits["repaint"] = collections.Counter()
        for i in range(n):
            want = 1 - rc.rd("rc_invert")
            self.m.run()
            rc.ui.press("KeyI", done=False)
            t0 = self.m.status()["cycles"]
            while True:
                cyc, ip = self.step()
                self.sample(ip, os88marty.pkg_seg(self.m, rc.win), "repaint")
                if rc.rd("rc_invert") == want and self.lock_free(4):
                    break
            dt = (self.m.status()["cycles"] - t0) / XT_HZ
            self.frames["repaint"].append(dt)
            print("rcperf: repaint %d %.3f s" % (i, dt))
        self.m.run()

    FRAME_DONE = ("rc_worker_redraw_walk.unlk", "rc_worker_redraw_battle.unlk",
                  "rc_worker_redraw_all.unlk")

    def move_frames(self, a, b):
        """One move with every frame the worker finishes saved: a breakpoint
        just past the OSAPI_GFX_UNLOCK (a 5-byte far call) that ends each of
        its three redraws - after the last pixel, before the next frame's
        first - so neither build's speed decides what is caught."""
        rc, m = self.rc, self.m
        turn = rc.rd("rc_turn")
        seg = os88marty.pkg_seg(m, rc.win)
        targets = [(seg << 4) + rcqa.symbols_from(rcqa.MAP)[n] + 5
                   for n in self.FRAME_DONE]
        st = {"last": None, "t": None, "final": False, "started": False}

        def on_hit(m, rec):
            mode = rc.rd("rc_mode")
            fr = (mode, rc.rd("rc_wk_frm"), rc.rd("rc_bat_frm"))
            cyc = m.status()["cycles"]
            if st["last"] is not None and st["last"][0] in (MODE_WALK, MODE_BATTLE):
                kind = "walk" if st["last"][0] == MODE_WALK else "battle"
                self.frames[kind].append((cyc - st["t"]) / XT_HZ)
            st["last"], st["t"] = fr, cyc
            if mode == MODE_WALK:
                tag = "%s%s_walk_%02d" % (a, b, fr[1])
                st["started"] = True
            elif mode == MODE_BATTLE:
                tag = "%s%s_battle_%02d" % (a, b, fr[2])
                st["started"] = True
            else:
                tag = "%s%s_final" % (a, b)
                st["final"] = rc.rd("rc_turn") != turn
            extra = ""
            for name in self.watch:
                w2 = rc.rd(name, 2)
                v = w2[0] | w2[1] << 8
                extra += " %s=%d" % (name, v - 65536 if v & 0x8000 else v)
            print("rcperf: t=%7.2fs %s%s" % (cyc / XT_HZ, tag, extra))
            if self.dump and mode == MODE_WALK:
                w2 = rc.rd("rc_cseg", 2); cseg = w2[0] | w2[1] << 8
                w2 = rc.rd("rc_cstr", 2); cstr = w2[0] | w2[1] << 8
                y0, y1, c0, c1 = self.dump
                for y in range(y0, y1 + 1):
                    row = m.read((cseg << 4) + y * cstr + c0, c1 - c0 + 1)
                    print("cache %3d %s" % (y, "".join(
                        format(bb, "08b") for bb in row).replace("0", "#").replace("1", ".")))
            self.grab(tag, mode)

        for attempt in range(3):
            with os88marty.bp_trace(m, *targets, on_hit=on_hit):
                self.keys(a, b)
                try:
                    os88marty.until(m, lambda _: st["started"], guest=30,
                                    what="the %s-%s walk to start" % (a, b))
                except os88marty.MartyError:
                    print("rcperf: %s-%s did not start; keys again" % (a, b))
                    continue
                os88marty.until(m, lambda _: st["final"], guest=900,
                                what="the %s-%s move to finish" % (a, b))
            return
        raise SystemExit("rcperf: move %s-%s never started" % (a, b))

    def move(self, a, b):
        if self.frames_dir:
            return self.move_frames(a, b)
        rc = self.rc
        turn = rc.rd("rc_turn")
        t_keys = self.keys(a, b)
        tries, started = 1, False
        last, t_last = None, None
        locked, saved = False, set()
        free = 0
        seg = os88marty.pkg_seg(self.m, rc.win)
        for _ in range(400000):
            cyc, ip = self.step()
            seg = os88marty.pkg_seg(self.m, rc.win)
            mode = rc.rd("rc_mode")
            fr = (mode, rc.rd("rc_wk_frm"), rc.rd("rc_bat_frm"))
            phase = {MODE_WALK: "walk", MODE_BATTLE: "battle"}.get(mode)
            if phase is None and started:
                phase = "end"           # the move's last redraw
            self.sample(ip, seg, phase)
            if fr != last:
                if last is not None and last[0] in (MODE_WALK, MODE_BATTLE):
                    kind = "walk" if last[0] == MODE_WALK else "battle"
                    self.frames[kind].append((cyc - t_last) / XT_HZ)
                print("rcperf: t=%7.2fs mode %d walk %d battle %d ph %d" % (
                    cyc / XT_HZ, fr[0], fr[1], fr[2], rc.rd("rc_idle_ph")))
                last, t_last = fr, cyc
                locked = False
            if self.frames_dir and phase and fr not in saved:
                lk = self.m.read(self.lockf, 1)[0]
                if lk:
                    locked = True
                elif locked and self.lock_free():
                    saved.add(fr)
                    self.grab("%s%s_%s_%02d" % (a, b, phase,
                              fr[1] if mode == MODE_WALK else fr[2]), mode)
            if mode != MODE_IDLE:
                started = True
            if (not started and mode == MODE_IDLE and rc.rd("rc_turn") == turn
                    and (cyc - t_keys) / XT_HZ > 30 and tries < 3):
                # a key the guest never took (a robot was speaking): the
                # move did not start, so give it again
                print("rcperf: %s-%s did not start; keys again" % (a, b))
                t_keys = self.keys(a, b)
                tries += 1
                continue
            if mode == MODE_IDLE and rc.rd("rc_turn") != turn:
                if self.m.read(self.lockf, 1)[0]:
                    free = 0
                    continue
                free += 1
                if free < 4:
                    continue
                self.frames["end"].append((cyc - t_last) / XT_HZ)
                if self.frames_dir:
                    while not self.lock_free():
                        pass
                    self.grab("%s%s_final" % (a, b), mode)
                self.m.run()
                return
        raise SystemExit("rcperf: move %s-%s never finished" % (a, b))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", choices=sorted(rcqa.MACHINES), default="vga")
    ap.add_argument("--boot")
    ap.add_argument("--disk")
    ap.add_argument("--map")
    ap.add_argument("--out", default="build/rcperf")
    ap.add_argument("--tag")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--locals", action="store_true",
                    help="bucket by local labels too (.lp etc.)")
    ap.add_argument("--walk-only", action="store_true",
                    help="stop after e2-e4")
    ap.add_argument("--game", choices=sorted(GAMES), default="short")
    ap.add_argument("--repaints", type=int, default=0,
                    help="instead of a game: time and profile N whole-window "
                         "repaints (the I key, twice per pair)")
    ap.add_argument("--frames", help="save every completed frame here")
    ap.add_argument("--dump-cache", help="y0,y1,col0,col1: print those cache rows at every walk frame")
    ap.add_argument("--watch", default="",
                    help="comma-separated words to print at every saved frame")
    ap.add_argument("--strict", action="store_true",
                    help="--compare whole frames (two frame-exact builds)")
    ap.add_argument("--compare", nargs=2, metavar=("A", "B"),
                    help="diff two --frames directories and exit")
    a = ap.parse_args()
    if a.compare:
        raise SystemExit(compare(*a.compare, strict=a.strict))
    if a.map:
        rcqa.MAP = a.map
    machine, boot, disk = rcqa.MACHINES[a.adapter]
    boot = a.boot or boot
    disk = a.disk or disk
    if not boot:
        raise SystemExit("rcperf: --adapter ega needs --boot")
    os.makedirs(a.out, exist_ok=True)
    tag = a.tag or a.adapter
    labels = code_labels(rcqa.MAP)

    with os88ui.boot(os.path.join(rcqa.ROOT, boot),
                     apps=os.path.join(rcqa.ROOT, disk), machine=machine) as ui:
        ui.open_drive("B")
        win = ui.open("ROBOCHES.O88")
        ui.still()
        rc = rcqa.RC(ui, win, a.out, tag)
        ui.menu_pick("Game", "2 Players")
        ui.still()
        if a.frames:
            os.makedirs(a.frames, exist_ok=True)
        p = Perf(rc, labels, not a.locals, a.frames)
        p.watch = [w for w in a.watch.split(",") if w]
        p.vga = a.adapter in ("vga", "ega")   # planar, 80 bytes a row
        if a.dump_cache:
            p.dump = [int(v) for v in a.dump_cache.split(",")]
        if a.repaints:
            p.repaints(a.repaints)
        else:
            for mv in (GAMES[a.game][:1] if a.walk_only else GAMES[a.game]):
                p.move(mv[:2], mv[2:])
        rc.shot("perf_end")
    if a.frames:
        with open(os.path.join(a.frames, "frames.txt"), "w") as f:
            f.write("\n".join(p.manifest) + "\n")

    def stats(xs):
        if not xs:
            return "none"
        return "%d frames, mean %.3f s, min %.3f, max %.3f, total %.2f s" % (
            len(xs), sum(xs) / len(xs), min(xs), max(xs), sum(xs))
    print("rcperf[%s]: walk   %s" % (tag, stats(p.frames["walk"])))
    print("rcperf[%s]: battle %s" % (tag, stats(p.frames["battle"])))
    if "repaint" in p.frames:
        print("rcperf[%s]: repaint %s" % (tag, stats(p.frames["repaint"])))
    if p.frames.get("end"):
        print("rcperf[%s]: end    %s" % (tag, stats(p.frames["end"])))
    for phase in ("walk", "battle", "end", "repaint"):
        if phase not in p.phase_hits:
            continue
        h = p.phase_hits[phase]
        n = sum(h.values())
        if not n:
            continue
        print("rcperf[%s]: %s profile, %d samples" % (tag, phase, n))
        for name, k in h.most_common(a.top):
            print("  %5.1f%%  %s" % (100.0 * k / n, name))


def compare(da, db, strict=False):
    """0 when B keeps A's quality. Per frame, the rows A's renderer repaints
    (its manifest's region) must be pixel-identical in B, and every other
    pixel must be unchanged from B's own previous frame of the same move: a
    renderer that leaves a stale pixel anywhere fails one or the other. The
    first walk frame's other rows are left out - they still show the
    selection, drawn at whatever idle phase the two runs' timing gave it.
    `strict` (two -DRC_FREEZE_IDLE builds, rcbuild.sh) wants every frame
    whole: nothing idles, and no robot depends on where a band falls."""
    from PIL import Image, ImageChops

    def load(d):
        out = {}
        for line in open(os.path.join(d, "frames.txt")):
            f = line.split()
            if f:
                out[f[0]] = (int(f[2]), int(f[3]))
        return out

    def img(d, tag):
        return Image.open(os.path.join(d, tag + ".png")).convert("RGB")

    def diff(x, y, box):
        return ImageChops.difference(x.crop(box), y.crop(box)).getbbox()

    fa, fb = load(da), load(db)
    order = list(fa)
    bad = 0
    prev = {}
    for tag in order:
        mv = tag.split("_")[0]
        if tag not in fb:
            print("compare: %-22s missing from %s" % (tag, db))
            bad += 1
            continue
        ia, ib = img(da, tag), img(db, tag)
        w, h = ia.size
        lo, hi = fa[tag]
        if strict:                      # frame-exact builds: the whole board
            lo, hi = 0, h - 1
        got = diff(ia, ib, (0, lo, w, hi + 1))
        if got:
            print("compare: %-22s DIFFERS in rows %d..%d at %s" % (tag, lo, hi, got))
            bad += 1
        p = prev.get(mv)
        if p is not None and not tag.endswith("_01") and (lo, hi) != (0, h - 1):
            for box in ((0, 0, w, lo), (0, hi + 1, w, h)):
                if box[3] > box[1]:
                    st = diff(p, ib, box)
                    if st:
                        print("compare: %-22s CHANGED outside rows %d..%d at %s"
                              % (tag, lo, hi, st))
                        bad += 1
        prev[mv] = ib
    extra = sorted(set(fb) - set(fa))
    print("compare: %d frames, %d differ%s" % (len(order), bad,
          (", %d only in %s" % (len(extra), db)) if extra else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    main()
