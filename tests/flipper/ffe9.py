#!/usr/bin/env python3
"""Floppy Flipper, E13: WHAT THE TWO DISPLAYS SHOW IS WHAT THE GAME WANTS
(FLIPPER-SPEC 55).

    python3 tests/flipper/ffe9.py [vga|cga|herc ...] [--only PHASE] [--pic]

The owner, playing the VGA: "After showing a video, they don't clear their
last state, so the last frame of the video keeps showing... The displays also
don't go back to their correct state, if there has not been a change to them
- it will draw a line and nothing else. Or it will draw 'Time Dilation' and
'The hole is open' and then stay that way the entire Time Dilation mode time.
The upper/lower displays often are out of sync." This is the check that says
so, image by image.

THE MODEL (class Model) is the host's: for the game's state as the guest
holds it at the end of an image - the score, the rules' words, the mode's
clock, the message showing and its time, the clip showing and the model's
step clock - the 384 bytes the display's canvas must hold: the score's line,
the rule, the two lines of words with their figures, the mode's bar; or the
clip's frame. The words are tools/fftable.py's and the clips tools/ffdmd.py's
own blob, decoded by its reference decoder; the objective is sim/RULES.md's
table (sim/ffui.js G.objective). It reads NOTHING of the display's own
book-keeping - not the engine's signatures or pending bits, not the module's
copies of its lines, its layers or its spans.

THE GLASS is the emulator's finished frame, and beside it each display's own
bytes where they are kept: the VGA's planes, the CGA's and the Hercules's RAM
picture. Both displays are read every image, in view or not.

A GAME IS PLAYED through the real frame (the TEST engine's replay, a key
byte an image, flippers by the model's own autoplayer looking at the guest's
ball): the ball served and `launch` left to play to its end; plunged and
played; into each wormhole (a clip that does not end dark, cut by the ball
coming out, the view going from one display to the other); a mode started in
the hole and played for its whole time, its seconds counting down, its end
announced and the objective back; a ball saved, served and plunged ten
images into `launch` (a clip cut short); a pause.

WHAT MUST HOLD. Each of the canvas's bands (the score, the rule, each line
of words, the bar, the rows between) is judged on its own: its lines on the
glass must be the lines of the model's canvas AS IT IS NOW OR WAS AT SOME
IMAGE IN THE LAST `CATCH` - the time the display is given to catch up: one
second (35, 30, 25 images on the VGA, the CGA, the Hercules). An image with
a band that is none of those is counted - but a band caught in the one
refresh it is written in (right in the display's own bytes, right on the
image before and the image after) is counted apart. When the view comes to
the other display it must be the model's in the first image it shows. THE
DISPLAY THAT IS NOT IN VIEW is judged by its own bytes, a dot row at a time
(nobody sees a line of it half made; it may hold the words while a clip
shows on the other): it is never behind the model's of the last `CATCH` for
`CATCH` images running.

Every miss is put down to one of (for the report alone - no verdict reads
the display's book-keeping): the engine has the line still to send (its
pending bits); the module has the rows still to write (its spans); the
display is not the one the module is pointed at; the rows are in the
display's own bytes and not on the glass; or NOTHING IS OWED - the
book-keeping says done and the bytes say otherwise.

    --half        A LINE NEVER COMES INTO VIEW HALF MADE (FLIPPER-SPEC 105.5), alone:
                  a pause that ends as the view sets off for the other display, over
                  and over, with less and less time for the displays. Whatever a
                  line shows it shows whole: how old it is is not asked here
    --dump FILE   a line an image (% is the card)
    --dres N      PIT counts added to the display's reserve: a slower card

It boots MartyPC. Suite rows flipper-displays-<card> (soak).
"""
import argparse
import struct
import sys
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffe7                # noqa: E402
import ffdmd               # noqa: E402

T = ffe1.T
A = T.A
COLS = A["FFW_COLS"]
# the canvas's rows in the bands the module writes whole (ffvdisp.inc ffv_dgs)
BANDS = ((0, 7), (7, 8), (8, 9), (9, 10), (10, 15), (15, 16), (16, 21), (21, 22), (22, 24))
BNAME = {0: "score", 2: "rule", 4: "line A", 6: "line B", 8: "bar"}
PEND = {0: 1, 4: 2, 6: 4, 8: 8}                     # ffeng.asm [ffe_dpend], by band
PTEXT = (b"     PAUSED     ", b"   P RESUMES    ")  # ffeng.asm ffe_ptext
PAGE_CATCH = 5                                      # images the skill shot's page may be behind its own
                                                    # model (a blink is 1/6 s: 6, 5 and 4 images)


def commas(n):
    s, out = str(n), ""
    while len(s) > 3:
        out = "," + s[-3:] + out
        s = s[:-3]
    return s + out


class Model:
    """What the canvas must hold for a state of the game."""

    def __init__(self, card):
        self.card, self.rate = card, T.RATES[card]
        chunk = T.text_chunk()
        o_obj, o_msg, o_ev, self.warn = struct.unpack_from("<HHHH", chunk, 0)
        rec = 2 * COLS
        self.obj = [chunk[o_obj + i * rec:o_obj + (i + 1) * rec] for i in range(A["FFOB_N"])]
        self.msg = [chunk[o_msg + i * rec:o_msg + (i + 1) * rec] for i in range((o_ev - o_msg) // rec)]
        self.clips = []
        for meta, stream in ffdmd.unblob(T.clip_blob(card)):
            self.clips.append(ffdmd.decode(stream, meta["frames"]) if meta["frames"] else [])
        self.cache = {}
        self.skill = T.skill_art()               # the page's pictures, a digit a dot (sim/ffui.js)

    @staticmethod
    def held(s):
        """sim/ffui.js ballHeld: no ball moves."""
        if s["state"] != A["FFST_PLAY"]:
            return True
        return bool(s["gate"]) and s["y"] > s["rest_y"] - s["pl_rest"] and -64 < s["vy"] < 64

    @staticmethod
    def pull(s):
        """sim/ffui.js plungerPull: 0 to 8."""
        if s["state"] != A["FFST_PLAY"] or s["reg"] != s["r_plunger"] or not s["charge"]:
            return 0
        return (2 * s["charge"] + s["pl_step"] - 1) // s["pl_step"]

    def clip(self, s):
        """The clip showing, or 0FFh: the guest's - but A PLUNGER BEING DRAWN
        ENDS IT (sim/CLIPS-RULE.md 4b), which is the model's to say."""
        if s["clip"] != 0xFF and s["state"] == A["FFST_PLAY"] and s["charge"] > 0:
            return 0xFF
        return s["clip"]

    def page(self, s):
        """THE SKILL SHOT'S PAGE IS UP (sim/DISPLAY-SKILL.md): no clip shows
        and the ball lies at rest on the plunger."""
        return self.clip(s) == 0xFF and s["state"] == A["FFST_PLAY"] and self.held(s)

    def objective(self, s):
        """sim/RULES.md's table, the first row that applies (ffui.js G.objective)."""
        st = s["state"]
        if st == A["FFST_OVER"]:
            return A["FFOB_OVER"]
        if s["bonus_hold"] and st == A["FFST_DRAINED"]:
            return A["FFOB_BONUS"]
        if s["tilted"]:
            return A["FFOB_TILT"]
        if st == A["FFST_PLAY"] and s["reg"] == s["r_plunger"] and s["gate"]:
            return A["FFOB_PLUNGE"]
        if s["mode"]:
            return A["FFOB_MODE"] + s["mode"] - 1
        if s["lock_lit"]:
            return A["FFOB_LOCK"]
        if s["hole_lit"]:
            return A["FFOB_HOLE"]
        if st == A["FFST_PLAY"] and s["skill_t"] > s["owed"]:
            return A["FFOB_SKILL"]
        return A["FFOB_RAMP"]

    def seconds(self, s):
        if not s["mode"]:
            return 0
        left = max(0, s["mode_t"] - s["owed"])
        return (left + self.rate - 1) // self.rate

    def line(self, raw, s):
        """A line of words with its figures filled in (ffabi.inc FFWC_*)."""
        out = bytearray()
        for i, c in enumerate(raw):
            if c < 0x80:
                out.append(c)
            elif c >= A["FFWC_NUM"]:
                v = {A["FFWC_BONUS"]: s["last_bonus"], A["FFWC_HIGH"]: s["hi"]}.get(c, s["score"])
                room = COLS - i
                out += commas(v).encode()[:room].ljust(room)
                break
            else:
                secs = self.seconds(s)
                v = {A["FFWC_BALL"]: s["ball"], A["FFWC_BALL1"]: s["ball"] - 1, A["FFWC_LOCKS"]: s["locks"],
                     A["FFWC_MULT"]: s["mult"], A["FFWC_SEC1"]: secs % 10}.get(c)
                if v is None:                    # the seconds' tens: blank for none
                    v = secs // 10
                    out.append(0x30 + v if v else 0x20)
                else:
                    out.append((0x30 + v) & 0xFF)
        return bytes(out[:COLS]).decode("latin1")

    def words(self, s):
        """-> (the score's ten, line A, line B, the bar's dots)."""
        fig = commas(s["score"])[-A["FFW_LINE"]:]
        left = (A["FFW_LINE"] - len(fig)) // 2
        score = (" " * left + fig).ljust(A["FFW_LINE"])
        if s["still"]:
            a, b = PTEXT[0].decode(), PTEXT[1].decode()
        elif self.page(s):
            # the page: its words, the wanted lane, the blink (the lamps' own
            # turn: they pulse together) and the pull
            return "skill", score, s["skill_lane"], s["bk"], self.pull(s)
        else:
            if s["msgt"]:
                raw = self.msg[s["msg"]]
            else:
                ob = self.objective(s)
                if s["rot4"] <= s["rot"] < s["rot6"]:    # the status page's turn
                    ob = A["FFOB_STAT"]
                raw = self.obj[ob]
            a, b = self.line(raw[:COLS], s), self.line(raw[COLS:], s)
        return score, a, b, min(3 * self.seconds(s), A["FFW_BAR"])

    def canvas(self, s, words=False):
        """words: what the display holds with no clip on it - the display
        that is NOT in view need not be given a clip's frames."""
        if self.clip(s) != 0xFF and not words:
            fr = self.clips[s["clip"]]
            k = min(((s["t"] - s["clipt0"]) & 0xFFFF), 2048) * 12 // self.rate
            return fr[min(k, len(fr) - 1)], ("clip", s["clip"], min(k, len(fr) - 1))
        key = self.words(s)
        if key not in self.cache and key[0] == "skill":
            _, score, lane, lit, pull = key
            dots = [[0] * 64 for _ in range(24)]
            ffdmd.text_onto(dots, score, 0, 0, 3)
            for x in range(2, 2 + A["FFW_BAR"]):
                dots[8][x] = 1
            ffdmd.small_onto(dots, "   PLUNGE FOR   ", 10, 3)
            aim = 2 - ((pull - 1) >> 1) if pull else -2      # the cell aimed at; -1: the arrow
            for k in range(3):
                cell = self.skill["hollow" if k != lane else "bright" if lit else "dim"]
                mark = self.skill["hole" if k == lane else "ball"]
                for r in range(8):
                    for c in range(16):
                        v = int(cell[r][c])
                        if k == aim and 2 <= r < 6 and 6 <= c < 10:
                            v = int(mark[r - 2][c - 6])
                        dots[16 + r][8 + 16 * k + c] = v
            if aim == -1:
                for r in range(8):
                    for c in range(8):
                        dots[16 + r][c] = int(self.skill["past"][r][c])
            self.cache[key] = ffdmd.pack([v for row in dots for v in row])
        if key not in self.cache:
            score, a, b, bar = key
            dots = [[0] * 64 for _ in range(24)]
            ffdmd.text_onto(dots, score, 0, 0, 3)
            for x in range(2, 2 + A["FFW_BAR"]):
                dots[8][x] = 1
            ffdmd.small_onto(dots, a, 10, 3)
            ffdmd.small_onto(dots, b, 16, 2)
            for x in range(2, 2 + bar):
                dots[22][x] = dots[23][x] = 3
            if len(self.cache) > 4000:
                self.cache.clear()
            self.cache[key] = ffdmd.pack([v for row in dots for v in row])
        return self.cache[key], key


# what is read of the engine at the end of every image, in one block
EWORDS = ("ffs_state", "ffs_ball", "ffs_locks", "ffs_mult", "ffs_t", "ffs_reg", "ffs_gate", "ffs_tilted",
          "ffs_bonus_hold", "ffs_skill_t", "ffs_mode", "ffs_mode_t", "ffs_lock_lit", "ffs_hole_lit",
          "ffs_level", "ffs_vy", "ffs_timer", "ffp_tleft", "ffp_tdue0", "ffe_msgt", "ffe_rot", "ffe_rot4",
          "ffe_rot6", "ffe_clipt0", "ffe_clipn", "ffe_clipk", "ffe_dleft", "ffe_dbud", "ffe_frames",
          "ffe_cam", "ffs_skill_lane", "ffs_charge")
EBYTES = ("ffe_msg", "ffe_clip", "ffe_set", "ffe_long", "ffe_dpend", "ffe_dheld", "ffe_hide", "ffe_bk")
EDWORDS = ("ffs_score", "ffs_last_bonus", "ffe_hi", "ffs_x", "ffs_y")


class Watch:
    def __init__(self, g, card, catch=None):
        import numpy as np
        self.np, self.g, self.m, self.card = np, g, g.m, card
        self.model, self.pic = Model(card), ffe1.Picture(card)
        self.fps = T.FPS[card]
        self.catch = catch or self.fps
        self.d = T.card_desc(card)
        self.n, self.px = (72, 8) if card == "herc" else (48, 4)
        self.per = self.n // 24
        names = EWORDS + EBYTES + EDWORDS
        self.e0 = min(g.e[k] for k in names)
        self.e1 = max(g.e[k] for k in names) + 4
        m = self.m
        self.r_plunger = m.read(g.eat("ffo") + A["FFO_R_PLUNGER"], 1)[0]
        self.rest_y = struct.unpack("<i", m.read(g.eat("ffo") + A["FFO_PL_RESTY"], 4))[0]
        self.pl_rest = g.word(g.eat("ffq") + A["FFQ_PL_REST"])
        self.pl_step = g.word(g.eat("ffq") + A["FFQ_PL_STEP"])
        self.hist5 = deque(maxlen=PAGE_CATCH + 1)
        self.bss = g.vat("ffv_dbss")
        self.rend = {}
        self.hist = deque(maxlen=self.catch + 1)
        self.histw = deque(maxlen=self.catch + 1)
        self.recs, self.phase_, self.i = [], "start", 0
        self.states = deque(maxlen=3)
        self.shade = None
        if card != "vga":
            self.img = (g.word(g.vat("ffv_img0")), g.word(g.vat("ffv_img1")), g.word(g.vat("ffv_split")))

    # --- reading ---------------------------------------------------------------
    def state(self):
        g, m = self.g, self.m
        raw = m.read(g.ebase + self.e0, self.e1 - self.e0)
        s = {}
        for k in EWORDS:
            s[k[4:]] = struct.unpack_from("<H", raw, g.e[k] - self.e0)[0]
        for k in EBYTES:
            s[k[4:]] = raw[g.e[k] - self.e0]
        for k in EDWORDS:
            s[k[4:]] = struct.unpack_from("<i" if k in ("ffs_x", "ffs_y") else "<I", raw, g.e[k] - self.e0)[0]
        s["vy"] = s["vy"] - 65536 if s["vy"] >= 32768 else s["vy"]
        s["owed"] = (s["tdue0"] - s["tleft"]) & 0xFFFF
        s["still"] = bool(s["set"] & A["FFS_STILL"])
        s["r_plunger"] = self.r_plunger
        s["rest_y"], s["pl_rest"], s["pl_step"] = self.rest_y, self.pl_rest, self.pl_step
        mod = m.read(g.vat("fd_play"), 2)
        s["play"], s["nd"] = mod[0], mod[1]
        s["nd2"] = m.read(g.vat("fd_nd2"), 1)[0]
        s["src"] = g.word(g.vat("fd_src"))
        s["dcur"], s["dnone"], s["dmode"] = (m.read(g.vat(k), 1)[0] for k in ("ffv_dcur", "ffv_dnone", "ffv_dmode"))
        sp = m.read(self.bss + 768, 48)
        s["dirty"] = [sp[2 * r + 1] != 0xFF for r in range(24)]
        st = g.state()
        s.update(bx=st["bx"], by=st["by"], bfr=st["bfr"], pose=st["pose"], miss=st["miss"], per=st["per"])
        return s

    def drawn(self, canvas, dmode):
        key = (canvas, dmode)
        if key not in self.rend:
            if len(self.rend) > 3000:
                self.rend.clear()
            self.rend[key] = self.np.array(ffdmd.render(self.card, canvas, dmode, 80 if self.card == "vga" else 0),
                                           dtype=self.np.int32)
        return self.rend[key]

    def store(self, d):
        """Display d's own bytes, as pixels: the VGA's planes (palette
        indices), the picture's (0..3, 0/1)."""
        np, m, g = self.np, self.m, self.g
        bx, by = self.d["disp"][d]
        if self.card == "vga":
            pl = m.planes(offset=by * 80 + bx, length=47 * 80 + 32)
            out = np.zeros((48, 128), dtype=np.int32)
            for p in range(4):
                a = np.frombuffer(bytes(pl[p]) + bytes(48), dtype=np.uint8)[:48 * 80].reshape(48, 80)[:, :32]
                out[:, p::4] = a
            return out
        seg0, seg1, split = self.img
        seg, y = (seg0, by) if by < split else (seg1, by - split)
        raw = m.read((seg << 4) + y * 80 + bx, (self.n - 1) * 80 + 32)
        a = np.frombuffer(raw + bytes(48), dtype=np.uint8)[:self.n * 80].reshape(self.n, 80)[:, :32]
        if self.card == "cga":
            return np.stack([(a >> sh) & 3 for sh in (6, 4, 2, 0)], axis=-1).reshape(self.n, 128).astype(np.int32)
        return np.unpackbits(a, axis=1).astype(np.int32)

    def ballbox(self, s, d, margin=2):
        """The ball's box over display d, in the display's own pixels and
        lines: (x0, y0, x1, y1) or None."""
        if s["hide"]:
            return None
        bx, by = self.d["disp"][d]
        xs = 2 if self.card == "herc" else 1
        x0 = (s["bx"] - 14) * xs - bx * self.px - margin
        x1 = (s["bx"] + 14) * xs - bx * self.px + margin
        h = 20 if self.card == "herc" else 13
        y0, y1 = s["by"] - h - by - margin, s["by"] + h - by + margin
        if x1 <= 0 or y1 <= 0 or x0 >= 32 * self.px or y0 >= self.n:
            return None
        return max(x0, 0), max(y0, 0), min(x1, 32 * self.px), min(y1, self.n)

    def bands(self, got, a, b, masks, rows=False):
        """Lines a..b of a display as `got` has them (an array of n lines;
        only a..b are real): -> the bands that are NOT the lines of any canvas
        of the last CATCH images. A band wholly outside a..b is not judged.
        rows: each dot row on its own (the display that is not in view is
        written a row at a time: nobody sees a line of it half made) - the
        answer is still by band, a band with such a row."""
        np = self.np
        ok = np.ones(got.shape, dtype=bool)
        for bb in masks:
            if bb:
                ok[bb[1]:bb[3], bb[0]:bb[2]] = False
        bad, seen = [], []
        if rows:
            for bi, (ra, rb) in enumerate(BANDS):
                for r in range(ra, rb):
                    la, lb = r * self.per, (r + 1) * self.per
                    o, k = got[la:lb], ok[la:lb]
                    if not any(bool(((o == e[la:lb]) | ~k).all()) for e in self.hexp):
                        bad.append(bi)
                        break
            return bad, list(range(len(BANDS)))
        for bi, (ra, rb) in enumerate(BANDS):
            la, lb = max(ra * self.per, a), min(rb * self.per, b)
            if la >= lb:
                continue
            seen.append(bi)
            o, k = got[la:lb], ok[la:lb]
            if not any(bool(((o == e[la:lb]) | ~k).all()) for e in self.hexp):
                bad.append(bi)
        return bad, seen

    def look(self, s):
        """One image: the model, the glass, both displays' own bytes."""
        np, m, pic, card = self.np, self.m, self.pic, self.card
        canvas, what = self.model.canvas(s)
        self.hist.append((canvas, s["dmode"]))
        self.histw.append((self.model.canvas(s, words=True)[0], s["dmode"]))
        hexp = [self.drawn(c, dm) for c, dm in dict.fromkeys(self.hist)]
        hboth = [self.drawn(c, dm) for c, dm in dict.fromkeys(list(self.hist) + list(self.histw))]
        self.states.append(s)
        rec = dict(i=self.i, phase=self.phase_, what=what, frames=s["frames"], cam=s["cam"], clip=s["clip"],
                   state=s["state"], long=s["long"], dpend=s["dpend"], nd=s["nd"], dirty=s["dirty"],
                   dbud=s["dbud"], dleft=s["dleft"], dcur=s["dcur"], dnone=s["dnone"], src=s["src"],
                   play=s["play"], msgt=s["msgt"], secs=self.model.seconds(s), mode=s["mode"], t=s["t"],
                   miss=s["miss"], held=s["dheld"], nd2=s["nd2"])
        # (for the report's "put down to" alone - no verdict reads it: is the
        # layer the module shows the model's, band by band?)
        shown = m.read(self.g.vbase + s["src"], 384)
        rec["cv"] = [shown[16 * a:16 * b] == canvas[16 * a:16 * b] for a, b in BANDS]
        # --- each display's own bytes ---------------------------------------
        # (the display not in the view may hold the words while a clip shows)
        top0 = pic.top(s)
        rec["store"] = []
        for d, (bx, by) in enumerate(self.d["disp"]):
            got = self.store(d)
            masks = [self.ballbox(x, d) for x in self.states] if card == "vga" else []
            vis = max(by - top0, 0) < min(by + self.n - top0, self.d["view"])
            self.hexp = hexp if vis else hboth
            bad, _ = self.bands(got, 0, self.n, masks, rows=not vis)
            rec["store"].append(bad)
        self.hexp = hexp
        # --- the glass ---------------------------------------------------------
        obs = pic.observed(m)
        # (where the Hercules's field sits is found off the glass - and found
        # AGAIN a few images on: the fine scroll is on at a launch and
        # Game.start turns it off by a write, so the first image or two may
        # still sit a line or two lower. Found once at image 0, a run began
        # with every band "not on the glass" for good)
        if card == "herc" and (pic.yoff is None or self.i == 12):
            pic.yoff = None
            st = dict(s, canvas=None)
            pic.wrong(obs, pic.expect(st), False)
        y0, x0 = pic.yoff if card == "herc" and pic.yoff is not None else (0, 0)
        if card == "vga" and self.shade is None:
            self.shade = self.shades()
        def glass():
            best = None
            for st in reversed(self.states):         # (the frame on the glass is this image's or one before)
                top = pic.top(st)
                res = []
                for d, (bx, by) in enumerate(self.d["disp"]):
                    a, b = max(by - top, 0), min(by + self.n - top, self.d["view"])
                    if a >= b:
                        continue
                    o = obs[y0 + a:y0 + b, x0 + bx * self.px:x0 + bx * self.px + 32 * self.px]
                    if o.shape != (b - a, 32 * self.px):
                        continue
                    if card == "vga":
                        idx = np.full(o.shape, -1, dtype=np.int32)
                        for v, rgb in self.shade.items():
                            idx[o == rgb] = v
                        o = idx
                    else:
                        o = o.astype(np.int32)
                    la = a - (by - top)
                    got = np.full((self.n, o.shape[1]), -9, dtype=np.int32)
                    got[la:la + (b - a)] = o
                    masks = [self.ballbox(x, d, 3) for x in self.states]
                    bad, seen = self.bands(got, la, la + (b - a), masks)
                    res.append((d, bad, seen, b - a))
                n = sum(len(r[1]) for r in res)
                if best is None or n < best[0]:
                    best = (n, res, top)
            return best
        best = glass()
        # THE SKILL SHOT'S PAGE is held to its own model, PAGE_CATCH images
        # back at most: a second's history has both halves of its blink and
        # every place of a pull in it
        self.hist5.append((canvas, s["dmode"]))
        rec["page"] = None
        if what[0] == "skill":
            self.hexp = [self.drawn(c, dm) for c, dm in dict.fromkeys(self.hist5)]
            rec["page"] = [(d, [bi for bi in bad if bi >= 4], seen) for d, bad, seen, _ in glass()[1]]
            self.hexp = hexp
        rec["glass"], rec["top"] = best[1], best[2]
        self.recs.append(rec)
        self.i += 1
        return rec

    def shades(self):
        """The VGA's four display colours as the emulator's frame has them:
        DAC entries 80, 85, 90, 95, read off the DAC."""
        m, dac = self.m, {}
        for v in ffdmd.VGA_SHADE:
            m.outb(0x3C7, v)
            dac[v] = tuple(m.inb(0x3C9) & 63 for _ in range(3))
        way = lambda c: (c << 2) | (c >> 4)      # noqa: E731 (MartyPC's 6 bits to 8; checked: 26 -> 105)
        return {v: (way(c[0]) << 16) | (way(c[1]) << 8) | way(c[2]) for v, c in dac.items()}


class Script:
    """The game: a key byte an image, the ball put where an event happens."""

    def __init__(self, w, R):
        self.w, self.R, self.g, self.m = w, R, w.g, w.m
        sim, tab = T.simmods()
        self.sim = sim
        self.S = sim.Sim(tab, sim.build_constants(R.rate))
        self.S.step(0)
        self.r = 3 * 2654435761 & 0xFFFFFFFF
        self.hold, self.rest = [0, 0, 0], [0, 0, 0]
        self.thr = [self.rnd(6, 20) * 256 for _ in range(3)]
        self.worms = [struct.pack("<ii", k["x"], k["y"]) for k in tab["worms"]]
        self.drain = R.place["DRAIN"]
        self.lane_t = 0
        self.keep = False                        # the ball saver kept up
        self.s = None

    def poke(self, **kw):
        self.R.poke(**kw)

    def keys(self, plunge=True):
        """The autoplayer's flippers for the guest's ball; a ball at rest in
        the lane is plunged after a second."""
        s, S, sim = self.s, self.S, self.sim
        S.x, S.y, S.state, S.reg, S.gate, S.level = s["x"], s["y"], s["state"], s["reg"], s["gate"], s["level"]
        k = self.flip() if s["state"] == A["FFST_PLAY"] else 0
        if s["state"] == A["FFST_PLAY"] and s["reg"] == s["r_plunger"] and s["gate"]:
            self.lane_t += 1
            if plunge and self.w.fps < self.lane_t <= 2 * self.w.fps:
                k |= sim.K_PLUNGE
        else:
            self.lane_t = 0
        if self.keep:
            self.poke(save_t=20000)
        return k

    def rnd(self, a, b):
        self.r = (self.r * 1103515245 + 12345) & 0x7FFFFFFF
        return a + (self.r >> 8) % (b - a + 1)

    def flip(self):
        """sim/checks.py's Auto, its flippers: flip when the ball comes into
        a zone over a flipper (the same code, an image a call)."""
        S, sim, k = self.S, self.sim, 0
        for i in range(3):
            F = S.FL[i]
            if self.hold[i]:
                self.hold[i] -= 1
                k |= F["key"]
                if self.hold[i] == 0:
                    self.rest[i] = 4
                    self.thr[i] = self.rnd(4, 22) * 256
                continue
            if self.rest[i]:
                self.rest[i] -= 1
                continue
            rx, ry = S.x - F["px"], S.y - F["py"]
            if abs(rx) > 70 * 256 or abs(ry) > 70 * 256 or S.level:
                continue
            a = F["rest"] & 1023
            c, s_ = sim.COS[a], sim.SIN[a]
            u = (rx * c + ry * s_) >> 14
            top = ((ry * c - rx * s_) >> 14) * F["dir"]
            if 4 * 256 < u < F["len"] + 5 * 256 and 0 < top < F["rb"] + self.thr[i]:
                k |= F["key"]
                self.hold[i] = 8
        return k

    def play(self, images, until=None, plunge=True):
        for i in range(images):
            if until is not None and until(self.s):
                return
            yield self.keys(plunge)

    def run(self, only=None):
        w, R, fps = self.w, self.R, self.w.fps
        PLAY, HOLE, WORM = A["FFST_PLAY"], A["FFST_HOLE"], A["FFST_WORM"]
        launch, wormc = T.CLIPS.index("launch"), T.CLIPS.index("wormhole")
        want = lambda n: only is None or only == n      # noqa: E731

        w.phase_ = "serve"                       # `launch` plays to its end, by itself
        yield from self.play(5 * fps, plunge=False)
        w.phase_ = "play"
        self.keep = True
        yield from self.play(8 * fps)
        if want("worm"):
            for a in (0, 1):
                # a wormhole: its clip for its hold (it does not end dark),
                # the view to the display by the exit, the ball out
                w.phase_ = "wormhole %s" % "AB"[a]
                self.poke(timer=1, state=PLAY)
                R.ball_to(self.worms[a])
                yield from self.play(2, plunge=False)
                yield from self.play(8 * fps, until=lambda s: s["state"] == PLAY and s["clip"] == 0xFF)
                w.phase_ = "after wormhole %s" % "AB"[a]
                yield from self.play(4 * fps)
        if want("mode"):
            # a mode, whole: started in the hole (its clip, its words after
            # the clip), its seconds counted down, its end said, the objective
            w.phase_ = "mode: the hole"
            self.poke(lock_lit=0, hole_lit=1, next_mode=1, mode=0, mode_t=0, timer=1, state=PLAY)
            R.ball_to(R.hole)
            yield from self.play(2, plunge=False)
            yield from self.play(8 * fps, until=lambda s: s["state"] == PLAY)
            w.phase_ = "mode: running"
            yield from self.play(40 * fps, until=lambda s: s["mode"] == 0)
            w.phase_ = "mode: over"
            yield from self.play(6 * fps)
        if want("cut"):
            # a ball saved and served: `launch` starts, and ten images into it
            # the plunger is pulled - a clip cut short by the ball moving
            w.phase_ = "saved"
            self.poke(save_t=20000)
            R.ball_to(self.drain, vy=128)
            yield from self.play(8 * fps, until=lambda s: s["clip"] == launch, plunge=False)
            w.phase_ = "launch, cut"
            yield from self.play(10, plunge=False)
            for _ in range(fps // 2):
                yield self.sim.K_PLUNGE
            yield from self.play(4 * fps, plunge=False)
        if want("skill"):
            # THE SKILL SHOT'S PAGE (FLIPPER-SPEC 58.5): a ball saved and
            # served, `launch` left to its end, the page standing for a
            # second and a half (its blink), then the plunger drawn and HELD
            # through all four notches to the stop (the aim in each lane,
            # then the arrow), and let go
            w.phase_ = "skill: served"
            self.poke(save_t=20000)
            R.ball_to(self.drain, vy=128)
            yield from self.play(8 * fps, until=lambda s: s["clip"] == launch, plunge=False)
            yield from self.play(8 * fps, until=lambda s: s["clip"] == 0xFF, plunge=False)
            w.phase_ = "skill: the page"
            yield from self.play(3 * fps // 2, plunge=False)
            w.phase_ = "skill: the pull"
            for _ in range(w.pl_step + fps // 2):             # (PL_MAX steps, 4 an image, and half a second)
                yield self.sim.K_PLUNGE
            w.phase_ = "skill: let go"
            yield from self.play(4 * fps, plunge=False)
        if want("pause"):
            w.phase_ = "pause"
            self.m.key("KeyP", down=True, up=False)
            yield from self.play(4)
            self.m.key("KeyP", down=False, up=True)
            yield from self.play(2 * fps)
            self.m.key("KeyP", down=True, up=False)
            yield from self.play(4)
            self.m.key("KeyP", down=False, up=True)
            w.phase_ = "after the pause"
            yield from self.play(3 * fps)


HALF = tuple(range(9000, 21000, 600))      # PIT counts kept back of each image, a round each


def halves(w, R):
    """--half's script. The ball is sent up the plunger's lane and the game paused:
    both displays say so, whole. As it goes on their words change and the view is
    on its way to the other display, which has them a dot row at a time if at all."""
    m, g, fps = w.m, w.g, w.fps

    def press():
        m.key("KeyP", down=True, up=False)
        for _ in range(3):
            yield 0
        m.key("KeyP", down=False, up=True)

    own, res = R.w("ffe_dlmarg"), R.w("ffe_dres")
    yield 0
    w.phase_ = "launch"
    for _ in range(5 * fps):
        yield 0
    for keep in HALF:
        w.phase_ = "sent up"
        R.poke(save_t=20000)
        R.ball_to(R.lane, vy=-2600)
        for _ in range(7):
            yield 0
        w.phase_ = "paused"
        yield from press()
        for _ in range(fps):
            yield 0
        w.phase_ = "on, %d kept" % keep
        # ONE image of the way has time for the displays, more or less of it by the
        # round, and no other: a line that was begun in it stands as it was left
        m.write(g.eat("ffe_dres"), struct.pack("<H", 0xFFFF))     # (nor what a frame is given before its compose)
        go = press()
        for k in range(12):
            m.write(g.eat("ffe_dlmarg"), struct.pack("<H", keep if k == 2 else 0xFFFF))
            m.write(g.eat("ffe_dage"), b"\0")   # (nor is a line's half second ever up)
            yield next(go, 0)
        w.phase_ = "after it"
        m.write(g.eat("ffe_dlmarg"), struct.pack("<H", own))
        m.write(g.eat("ffe_dres"), struct.pack("<H", res))
        for _ in range(fps):
            yield 0


def kept(g, card):
    """A ROW THAT IS OWED AS THE VIEW LEAVES IT is right when the view is back
    (FLIPPER-SPEC 105.7). The view stands with the lower display's first card row at its
    foot, that display's score changes while its page is kept back from the glass
    ([ffv_dhold]), the view goes up a row and comes back. The ring said it held the
    row and it stood with the old figures for as long as it was in view."""
    m, desc = g.m, T.card_desc(card)
    w = Watch(g, card, 4)
    rowl, by = desc["rowl"], desc["disp"][1][1]
    at = (by // rowl + 1) * rowl - desc["view"]
    pose, end, keys = g.eat("..@ffe_t_pose"), g.eat("..@ffe_t_end"), g.eat("..@ffe_t_keys")
    m.bp_exec(pose, end, keys)

    def image(cam, **mod):
        while True:
            m.run()
            assert m.wait_stop(60) == "breakpoint", "the frame never ended"
            st = m.status()
            a = m.lin(st["cs"], st["ip"])
            if a == keys:                        # (a ball on the move, well away from either display)
                m.write(g.eat("ffs_x"), struct.pack("<iihhHH", 160 << 8, int((at + desc["view"] // 2) * 65536 / desc["yk"]) << 8,
                                                    0, 300, 0, A["FFST_PLAY"]))
                m.write(g.eat("ffe_tjk"), b"\1")
            elif a == pose:
                m.write(g.eat("ffe_cam"), struct.pack("<H", cam))
                for k, v in mod.items():
                    m.write(g.vat(k), v)
            else:
                return w.look(w.state())
    for _ in range(40):
        image(at)
    bad = looked = 0
    for turn in range(8):
        m.write(g.eat("ffs_score"), struct.pack("<I", 1000 + 1111 * turn))
        image(at, ffv_dhold=b"\x08", ffv_dmore=b"\1", ffv_dhv=struct.pack("<H", at))
        for _ in range(1 + turn % 3):
            image(at)
        for _ in range(3):
            image(at - rowl, ffv_dmore=b"\0")
        for k in range(12):
            r = image(at)
            if k >= 8:                           # (its figures are a third of a second old: they are these)
                looked += bool(r["glass"])
                bad += any(q[1] for q in r["glass"])
    m.bp_exec()
    print("     A ROW OWED AS THE VIEW LEFT IT is right when the view is back: %d looks %s"
          % (looked, "yes" if not bad and looked else "NO: %d wrong" % bad))
    return not bad and looked >= 24


def judge_half(w):
    """Every line in view is the line of ONE canvas the model has held since the game
    began, on every image but the one it is written in."""
    recs, bad = w.recs, []
    miss = lambda i, d, bi: 0 <= i < len(recs) and any(q[0] == d and bi in q[1] for q in recs[i]["glass"])     # noqa: E731
    for i, r in enumerate(recs):
        if not r["phase"].startswith(("on,", "after it")):
            continue
        for d, bb, _, _ in r["glass"]:
            for bi in bb:
                if bi in r["store"][d] or miss(i - 1, d, bi) or miss(i + 1, d, bi):
                    bad.append((r["i"], r["phase"], r["cam"], "upper" if not d else "lower", BNAME.get(bi, "a row between")))
    seen = [r["glass"][0][0] if r["glass"] else None for r in recs]
    seen = [d for d in seen if d is not None]
    came = sum(a != b for a, b in zip(seen, seen[1:]))
    owed = sum(bool(r["glass"]) and r["nd"] > 0 and r["phase"].startswith("on,") for r in recs)
    ok = not bad and came >= len(HALF) and owed >= 20
    print("     A LINE IN VIEW IS WHOLE, whatever it says: over %d images %s; the view came to the other display %d times, "
          "and rows of the one in view waited on %d images%s" % (
              len(recs), "yes" if not bad else "NO: on %d images" % len(set(b[0] for b in bad)), came, owed,
              "" if came >= len(HALF) and owed >= 20 else "   <- IT DID NOT BITE"))
    print("       waited, by phase: %s" % dict(Counter(r["phase"] for r in recs if r["glass"] and r["nd"] > 0)))
    if w.dump:
        with open(w.dump, "w") as f:
            for r in recs:
                f.write("%5d %-16s cam %3d nd %2d of the other %2d store %s glass %s\n" % (r["i"], r["phase"], r["cam"], r["nd"], r["nd2"], r["store"], [q[:2] for q in r["glass"]]))
    for b in bad[:24]:
        print("       image %d (%s), the view at %d: the %s display's %s is a mixture" % b)
    return ok


def run(card, only=None, pictures=False, catch=None, dres=None, dump=None, half=False):
    with os88ui.boot("build/os8088-360.img", apps=str(ffe2.TEST / "flipper360.img"),
                     machine=ffe1.MACHINE[card], quick=True) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        R = ffe7.Run(g, card, long_hold=False)
        m = g.m
        m.pause()
        if dres is not None:                     # (a slower card: more is kept back of every frame)
            m.write(g.eat("ffe_dres"), struct.pack("<H", R.w("ffe_dres") + dres))
        w = Watch(g, card, 10 ** 6 if half else catch)     # (--half: every canvas there ever was)
        w.dump = dump and dump.replace("%", card)
        sc = Script(w, R)
        end = g.eat("..@ffe_t_end")
        m.write(g.eat("ffe_tin"), bytes(256))
        m.write(g.eat("ffe_tn"), struct.pack("<H", 255))
        m.write(g.eat("ffe_ti"), struct.pack("<H", 0))
        m.write(g.eat("ffe_tgo"), b"\3")
        m.bp_exec(end)
        half or print("==== %s: the displays against the model (FLIPPER-SPEC 55); time to catch up %d images (%.2f s)%s"
              % (card, w.catch, w.catch / w.fps, "" if dres is None else "; the reserve raised %d counts" % dres))
        script = None
        shots = 0
        while True:
            m.run()
            assert m.wait_stop(120) == "breakpoint", "the frame never ended"
            s = w.state()
            sc.s = s
            rec = w.look(s)
            if pictures and shots < 12 and any(r[1] for r in rec["glass"]) and rec["i"] % 9 == 0:
                shots += 1
                M.write_png_rgb(str(ffe1.OUT / ("e13-%s-miss%d.png" % (card, shots))), *m.fbuf())
            if script is None:
                script = halves(w, R) if half else sc.run(only)
            try:
                key = next(script)
            except StopIteration:
                break
            m.write(g.eat("ffe_tin"), bytes([key]) * 4)
            m.write(g.eat("ffe_ti"), struct.pack("<H", 0))
        m.write(g.eat("ffe_tgo"), b"\0")
        m.bp_exec()
        whole = kept(g, card) if half else True
        m.run()
        m.key("Escape")
        m.advance(frames=30)
    if half:
        print("==== %s: a line that comes into view (FLIPPER-SPEC 105.5)" % card)
        return judge_half(w) and whole
    return judge(w)


def why(rec, d, bi):
    """What a band's miss on the glass is put down to."""
    if rec["dnone"] or rec["dcur"] != d:
        return "not the display pointed at"
    lo, hi = BANDS[bi]
    if rec["clip"] == 0xFF and rec["play"]:
        return "the module still shows the clip"
    if not rec["cv"][bi]:
        if rec["clip"] != 0xFF:
            return "the clip's frame not decoded"
        if rec["dpend"] & PEND.get(bi, 0):
            return "the line not yet sent"
        return "THE CANVAS IS NOT THE MODEL'S AND NOTHING IS PENDING"
    if any(rec["dirty"][lo:hi]):
        return "rows waiting in the module"
    if bi not in rec["store"][d]:
        return "in the display's own bytes, not on the glass"
    return "NOTHING OWED: the canvas is right, no row waits, the bytes are wrong"


def judge(w):
    recs, fps, card = w.recs, w.fps, w.card
    ok = True

    def say(what, v, got=None):
        nonlocal ok
        ok = ok and bool(v)
        print("     %-74s %s%s" % (what, "yes" if v else "NO", "" if v or got is None else "   <- %s" % (got,)))

    # (the first CATCH images are the watch's own: it has no history yet)
    for r in recs[:w.catch]:
        r["glass"] = [(d, [], seen, n) for d, _, seen, n in r["glass"]]
        r["store"] = [[], []]
    # A BAND CAUGHT IN THE REFRESH IT IS WRITTEN IN: on the glass it is none of
    # the model's, in the display's own bytes it is right, and the image
    # before and the image after have it right. One refresh of it; counted
    # apart (ffe7.py's words check lets a line be caught so too)
    caught = 0
    for i, r in enumerate(recs):
        keep = []
        for d, bb, seen, n in r["glass"]:
            left = []
            for bi in bb:
                before = i and any(g_[0] == d and bi in g_[1] for g_ in recs[i - 1]["glass"])
                after = i + 1 < len(recs) and any(g_[0] == d and bi in g_[1] for g_ in recs[i + 1]["glass"])
                if bi not in r["store"][d] and not before and not after:
                    caught += 1
                else:
                    left.append(bi)
            keep.append((d, left, seen, n))
        r["glass0"], r["glass"] = r["glass"], keep
    phases = list(dict.fromkeys(r["phase"] for r in recs))
    # --- the display in view, on the glass ---------------------------------------
    inview = [r for r in recs if r["glass"]]
    bad = [r for r in inview if any(g_[1] for g_ in r["glass"])]
    runs, cur = [], 0
    for r in recs:
        if r["glass"] and any(g_[1] for g_ in r["glass"]):
            cur += 1
        else:
            if cur:
                runs.append(cur)
            cur = 0
    if cur:
        runs.append(cur)
    cause = Counter()
    byband = Counter()
    for r in bad:
        for d, bb, _, _ in r["glass"]:
            for bi in bb:
                cause[why(r, d, bi)] += 1
                byband[BNAME.get(bi, "a row between")] += 1
    say("THE GLASS: of %d images with a display in view, none has a band that is not the model's of the last "
        "%.2f s" % (len(inview), w.catch / fps), not bad,
        "%d images; the longest run %d (%.1f s)" % (len(bad), max(runs or [0]), max(runs or [0]) / fps))
    print("       by phase (images in view / with a miss): %s"
          % ", ".join("%s %d/%d" % (p, sum(r["phase"] == p for r in inview), sum(r["phase"] == p for r in bad))
                      for p in phases))
    if bad:
        print("       bands missed: %s" % ", ".join("%s %d" % kv for kv in byband.most_common()))
        print("       put down to:  %s" % ", ".join("%s %d" % kv for kv in cause.most_common()))
        first = bad[0]
        print("       the first: image %d (%s), the view at %d, the model %s, bands %s"
              % (first["i"], first["phase"], first["cam"], first["what"],
                 [(d, [BNAME.get(b, b) for b in bb]) for d, bb, _, _ in first["glass"]]))
    # --- a clip's end -------------------------------------------------------------
    ends = [i for i in range(1, len(recs)) if recs[i]["clip"] == 0xFF and recs[i - 1]["clip"] != 0xFF]
    lag = []
    for i in ends:
        n = 0
        for r in recs[i:]:
            if r["clip"] != 0xFF:
                break
            miss = any(g_[1] for g_ in r["glass"]) if r["glass"] else None
            if miss is None:
                n += 1
                continue
            if not miss:
                break
            n += 1
        lag.append((recs[i - 1]["what"][1] if recs[i - 1]["what"][0] == "clip" else -1, recs[i]["phase"], n))
    say("A CLIP'S END: after each of %d the glass is the words (every band the model's) with no miss"
        % len(ends), all(r["glass"] is not None for r in recs) and not any(
            any(g_[1] for g_ in recs[j]["glass"]) for i in ends for j in range(i, min(i + 3 * fps, len(recs)))
            if recs[j]["clip"] == 0xFF),
        [(T.CLIPS[c] if c >= 0 else "?", p) for c, p, n in lag])
    # --- the skill shot's page ------------------------------------------------------
    # (held to PAGE_CATCH from the page's own first second on: coming up, it
    # is a display's worth of rows after a clip, and the second it is given
    # for that is THE GLASS's verdict above)
    run_ = 0
    for r in recs:
        run_ = run_ + 1 if r["page"] is not None else 0
        r["pagen"] = run_
    page = [r for r in recs[w.catch:] if r["page"] is not None]
    pview = [r for r in page if r["page"] and r["pagen"] > w.catch]
    pbad = [r for r in pview if any(bb for _, bb, _ in r["page"])]
    keys = set(r["what"][2:] for r in page)
    aims = set((2 - ((k[2] - 1) >> 1)) if k[2] else None for k in keys)
    if page:
        runs, cur = [0], 0
        for r in recs:
            cur = cur + 1 if (r["page"] and r["pagen"] > w.catch and any(bb for _, bb, _ in r["page"])) else 0
            runs.append(cur)
        say("THE SKILL SHOT'S PAGE: the model has it up on %d images (%d in view after its first second): its words and "
            "its picture are the model's of the last %d images, but for single images" % (len(page), len(pview), PAGE_CATCH),
            max(runs) <= 1, "%d images; the longest run %d" % (len(pbad), max(runs)))
        print("       (a band of it caught in the one image it is written in - right before and after - is "
              "counted, not failed: %d such images)" % len(pbad))
        print("       seen: the wanted lane %s, its blink %s, the pull %s, the aim in cells %s%s"
              % (sorted(set(k[0] for k in keys)), sorted(set(k[1] for k in keys)), sorted(set(k[2] for k in keys)),
                 sorted(a for a in aims if a is not None and a >= 0), " and the arrow" if -1 in aims else ""))
        if any(r["phase"].startswith("skill") for r in recs):
            say("  ...and the run had the blink's two halves, the aim in each lane and the arrow",
                set(k[1] for k in keys) == {0, 1} and {0, 1, 2, -1} <= aims, sorted(keys))
    # --- a mode's seconds ----------------------------------------------------------
    mode = [r for r in recs if r["phase"] == "mode: running" and r["glass"]]
    if mode:
        mbad = [r for r in mode if any(bi in (4, 6, 8) for g_ in r["glass"] for bi in g_[1])]
        secs = sorted(set(r["secs"] for r in mode))
        say("A MODE: over %d images of it in view (seconds %d down to %d in the model) its two lines and its "
            "bar are the model's" % (len(mode), max(secs), min(secs)), not mbad,
            "%d images" % len(mbad))
    # --- the view comes to a display -------------------------------------------------
    arr = []
    seen = None
    for i, r in enumerate(recs):
        dv = r["glass"][0][0] if r["glass"] else None
        if dv is not None and dv != seen:
            n = 0
            for q in recs[i:]:
                if not q["glass"] or q["glass"][0][0] != dv or not q["glass"][0][1]:
                    break
                n += 1
            arr.append((i, dv, n, r["phase"]))
        if dv is not None:
            seen = dv
    late = [a for a in arr[1:] if a[2]]
    say("THE VIEW COMES TO THE OTHER DISPLAY %d times: it is the model's in the first image it shows"
        % max(0, len(arr) - 1), len(arr) > 2 and not late,
        "%d times not, for %s images" % (len(late), [a[2] for a in late]) if len(arr) > 2 else "the view never changed display")
    # --- both displays' own bytes ------------------------------------------------------
    for d, name in ((0, "upper"), (1, "lower")):
        vis = lambda r: any(g_[0] == d for g_ in r["glass0"])       # noqa: E731
        sb = [r for r in recs if r["store"][d]]
        seen_bad = [r for r in sb if vis(r)]
        # (in view its bytes are judged with the glass, above: a band caught
        # in its own refresh is right here by definition)
        run = worst = 0
        for r in recs:
            run = run + 1 if (r["store"][d] and not vis(r)) else 0
            worst = max(worst, run)
        hidden = sum(1 for r in sb if not vis(r))
        say("THE %s DISPLAY OUT OF VIEW (%d images): its own bytes are never behind the model's of the last "
            "%.2f s for as long again" % (name.upper(), sum(not vis(r) for r in recs), w.catch / fps),
            worst <= w.catch, "%d images behind, the longest run %d (%.1f s)" % (hidden, worst, worst / fps))
        print("       behind on %d images out of view (the longest run %d); in view its bytes were not the model's "
              "on %d" % (hidden, worst, len(seen_bad)))
    if w.dump:
        with open(w.dump, "w") as f:
            for r in recs:
                gl = ";".join("%d:%s" % (d, ",".join("%s(%s)" % (BNAME.get(b, "r%d" % BANDS[b][0]), why(r, d, b)[:28])
                                                      for b in bb)) for d, bb, _, _ in r["glass"])
                f.write("%5d %-18s cam %3d st %d clip %3d long %d pend %x nd %2d bud %3d left %5d cur %3d none %d "
                        "play %d msgt %3d secs %2d held %d store %s/%s | %s | %s\n"
                        % (r["i"], r["phase"], r["cam"], r["state"], r["clip"], r["long"], r["dpend"], r["nd"],
                           r["dbud"], r["dleft"], r["dcur"], r["dnone"], r["play"], r["msgt"], r["secs"],
                           r["held"], len(r["store"][0]), len(r["store"][1]), r["what"], gl))
    print("       bands caught in the one refresh they were written in (right in the display's own bytes, right on "
          "the image before and after): %d" % caught)
    miss = recs[-1]["miss"] - recs[0]["miss"]
    longs = sum(r["long"] != 0 for r in recs)
    print("       %d images, %d long, %d retraces missed; a display in view on %d; phases: %s"
          % (len(recs), longs, miss, len(inview), ", ".join("%s %d" % (p, sum(r["phase"] == p for r in recs))
                                                              for p in phases)))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--only", default=None, help="worm, mode, cut, skill or pause: that part alone, after the serve")
    ap.add_argument("--half", action="store_true", help="no line comes into view half made, alone")
    ap.add_argument("--pic", action="store_true", help="pictures of the first misses, in build/flipper/")
    ap.add_argument("--catch", type=int, default=None, help="images the display is given to catch up")
    ap.add_argument("--dump", default=None, help="a line an image, to this file (%% is the card)")
    ap.add_argument("--dres", type=int, default=None, help="PIT counts added to the display's reserve")
    a = ap.parse_args()
    ffe2.build()
    ffe1.OUT.mkdir(parents=True, exist_ok=True)
    res = {}
    for card in a.cards or ["vga", "cga", "herc"]:
        res[card] = run(card, a.only, a.pic, a.catch, a.dres, a.dump, a.half)
    print("==== %s" % ", ".join("%s: %s" % (c, "holds" if v else "DOES NOT HOLD") for c, v in res.items()))
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
