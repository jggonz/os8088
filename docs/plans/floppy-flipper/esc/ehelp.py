#!/usr/bin/env python3
"""ESCAPEMENT's HELP PAGES: the words, and which piece of the table goes beside them
(FLIPPER-SPEC 66.8, 116). Eight pages.

    python3 docs/plans/floppy-flipper/esc/ehelp.py [--ascii]

The bytes, the grid and the page's items are Event Horizon's (../sim/HELP.md) and so is the
code that makes them (../sim/ffhelp.py: Page, compile_chunk), as they are 640K's. What is this
table's is here: the features, by their names in out/esc-props.json and elayout.py's; the words,
which are DESIGN.md's rules; and two things a table of 640 lines with a split palette asks:

  NO PICTURE IS OF A LINE FROM 619 DOWN: on the VGA the page itself lies there (116.1). LAST below.
  A PAGE'S PICTURES ARE OF ONE END of the table, or of what lies between the ends: entries 192 to
  255 and 48 to 63 are one thing in lines 0 to 199 and another from 424 (111), and a page has the
  one bank. Each page's look says which (END); a page that has both is refused.

A page's four colours are ENTRIES OF THE TABLE'S OWN PALETTE that both ends have. The CGA's are its
colours 0, 3 and 1, in the set the table begins with, whatever set the game is in; a Hercules has none.
No page lists a lamp: which are lit is the table's code's to say, and they stand as the game has them.

tools/ffescshow.py calls chunk() at every build; nothing is kept.
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAST = 619                                         # the first line no picture may have
TOP1, LOW0 = 200, 424                              # the ends: `top` above the one, `low` from the other
LOW, TOP = 1, 2                                    # (apps/flipper/ffabi.inc FFZ_LOW, FFZ_TOP)
GROUND, WORDS, ACCENT, MARK = 0, 20, 39, 31        # black; cream, amber, verdigris


def _ffhelp():
    spec = importlib.util.spec_from_file_location("ffhelp", HERE.parent / "sim/ffhelp.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.H = LAST                                     # (Page.pict keeps a picture above it, and refuses one that loses its subject)
    return m


class Features:
    """A name -> its box in world pixels and lines."""

    def __init__(self):
        spec = importlib.util.spec_from_file_location("elayout", HERE / "elayout.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.L = m.build()
        self.by = {p["id"]: p for p in json.loads((HERE / "out/esc-props.json").read_text())["props"]}

    def pts(self, ps, pad=2):
        return (min(p[0] for p in ps) - pad, min(p[1] for p in ps) - pad, max(p[0] for p in ps) + pad, max(p[1] for p in ps) + pad)

    def one(self, n):
        L = self.L
        if n == "clock":
            (x, y), r = L["clock"], L["clock_r"]
            return (x - r, y - r / 1.2, x + r, y + r / 1.2)
        if n == "over clock":                      # the way round, between the clock and the dome
            (x, y), r = L["clock"], L["clock_r"]
            return (x - r, y - L["dome_r"] / 1.2, x + r, y - r / 1.2)
        if n == "head":
            return self.pts(L["owl"][:3])
        if n in ("box", "owl", "frame"):
            return self.pts(L[n])
        if n in ("keys left", "keys right"):
            k = L["keys"][:3] if n[5:] == "left" else L["keys"][3:]
            return self.pts([p for q in k for p in q], 4)
        if n == "levers":
            return self.pts([p for q in L["levers"] for p in q], 4)
        if n == "mice":
            return self.pts([p for q in L["mice"] for p in q] + list(L["board"]), 4)
        if n == "mouth":
            return self.pts([p for q in L["mouth"] for p in q])
        if n == "siding":
            x0, y0, x1, y1 = L["zones"]["siding"]
            return (x0, y0, x1, y1)
        if n == "catch":
            x, y = L["catch"]
            return (x - 12, y - 8, x + 12, y + 12)
        x, y, w, h = self.by[n]["box"]
        at = self.by[n].get("places") or [(0, 0)]
        return (x + min(q[0] for q in at), y + min(q[1] for q in at), x + w + max(q[0] for q in at), y + h + max(q[1] for q in at))

    def box(self, *names):
        b = [self.one(n) for n in names]
        return (min(q[0] for q in b), min(q[1] for q in b), max(q[2] for q in b), max(q[3] for q in b))

    def ids(self, name):
        return [name]


def pages(H, F):
    out = []

    p = H.Page(F, "ESCAPEMENT: THE KEYS")
    p.pict(0, 1, 40, 8, ["flip_left", "flip_right"])
    p.tag("1", "flip_left", "t", dy=8)
    p.tag("2", "flip_right", "t", dy=8)
    for i, k in enumerate((("<1>", "LEFT AND TOP", "Left Shift or Z"), ("<2>", "RIGHT AND CLAW", "Right Shift, / or M"),
                           ("", "LAUNCH", "either, or Space: hold,"), ("", "", "let go"), ("", "NUDGE", H.LEFT + " " + H.RIGHT + " " + H.UP), None,
                           ("", "PAUSE", "P"), ("", "THESE PAGES", "H"), ("", "QUIT", "Esc or F"), None,
                           ("", "SOUND, MUSIC", "N, U"), ("", "BALL RATE", "1 or 2"))):
        if k:
            if k[0]:
                p._text(0, 9 + i, H.markup(k[0]))
            if k[1]:
                p._text(2, 9 + i, H.markup("{" + k[1] + "}"))
            p._text(17, 9 + i, k[2])
    p.text(0, 21, 40, """One key works two flippers: {TOP} is under the cuckoo, {CLAW} under the owl.""")
    out.append((p, LOW))

    p = H.Page(F, "THE NIGHT'S WORK")
    p.pict(0, 1, 13, 14, ["owl"])
    p.tag("1", "owl", "l")
    p.text(14, 1, 26, """The tower's clock stands at {SEVEN}. Five jobs take it to {MIDNIGHT}: each one
        done moves it on an hour.""")
    p.text(14, 6, 26, """Do them in any order. The one the {OWL} <1> asks for pays {DOUBLE}, 20,000: the
        displays name it. Knock on her head and she asks for another.""")
    p.text(14, 12, 26, """A job hands you a {TURN BACK} too, and the {CUCKOO} comes out: hit it, 10,000, and
        the ball save is set.""")
    p.text(0, 18, 40, """Later nights want more of each. A lamp {HALF LIT} is a job begun, and
        the displays say how far: 1 OF 4.""")
    out.append((p, LOW))

    p = H.Page(F, "THE JOBS: SPRING, SIGNALS, MUSIC")
    p.pict(0, 1, 8, 9, ["keys left"])
    p.tag("1", "keys left", "r", dx=2)
    p.pict(32, 1, 8, 8, ["keys right"])
    p.tag("1", "keys right", "l", dx=-1)
    p.text(9, 1, 22, """<1> {WIND THE SPRING}. Hit the brass {WINDING KEYS} in both side walls, three on
        the left and three on the right.""")
    p.pict(0, 11, 12, 5, ["levers"], up=8)
    p.tag("2", "levers", "r")
    p.text(0, 17, 26, """<2> {SET THE SIGNALS}. Hit each of the three {LEVERS} over the great wheel.""")
    p.pict(28, 10, 12, 10, ["box"])
    p.tag("3", "box", "c")
    p.text(0, 20, 40, """<3> {WAKE THE MUSIC}. The rail takes a ball into the {MUSIC BOX}; the next, when
        its song is over.""")
    out.append((p, LOW))

    p = H.Page(F, "THE JOBS: MICE AND CLOCK")
    p.pict(0, 1, 22, 15, ["clock", "over clock"])
    p.tag("5", "over clock", "t", dy=14)
    p.pict(23, 1, 17, 10, ["mice", "pendulum"])
    p.tag("5", "pendulum", "r")
    p.tag("4", "mice", "l")
    p.text(23, 12, 17, """<4> {CATCH THE MICE}. A shot from the owl's claw at""")
    p.text(0, 16, 40, """their board. All three: 5,000, the left drop is shut a while, and later they come back.""")
    p.text(0, 19, 40, """<5> {START THE CLOCK}. Send the ball over it, by the rail or past its left side; or
        hit it from below, past the {PENDULUM}: more points the later the hour.""")
    out.append((p, TOP))

    p = H.Page(F, "THE RAIL AND THE LEVERS")
    p.pict(0, 1, 24, 19, ["box", "levers", "mouth", "points"])
    p.tag("1", "mouth", "c", dy=8)
    p.tag("2", "levers", "b", dy=4)
    p.tag("3", "points", "r")
    p.tag("4", "box", "c")
    p.text(25, 1, 15, """Shoot the {RAMP} <1> and the ball rides the {RAIL}.""")
    p.text(25, 6, 15, """The {LEVER} <2> you hit last says where to: the music box, the owl's claw, or
        round the clock.""")
    p.text(25, 14, 15, """On the rail a flipper key throws the {POINTS} <3>.""")
    p.text(0, 20, 40, """{THE MUSIC BOX} <4>: the flippers choose one of three songs. While it plays,
        30 seconds, every score is {DOUBLED}.""")
    out.append((p, LOW))

    p = H.Page(F, "THE CATCH AND TURNING BACK")
    p.pict(0, 1, 13, 12, ["watch"], up=22)
    p.tag("1", "catch", "c", dy=-4)
    p.tag("2", "watch", "r")
    p.text(14, 1, 26, """The {CATCH} <1> is at the foot of the left drop. With the ball save on it throws
        the ball back up.""")
    p.text(14, 6, 26, """With no save but a {TURN BACK} held it is the watch's <2>: time runs backwards for
        some five seconds, and the ball goes back the way it came.""")
    p.text(0, 14, 40, """A ball lost down the middle turns time back as well. So with a turn back held no
        ball is lost, but by a tilt.""")
    p.text(0, 17, 40, """{GET READY}: when time runs on again the ball is yours, where it was, at half its
        speed.""")
    p.text(0, 20, 40, """You begin with one; three at most. The {BALL SAVE} is on for a new ball's first
        ten seconds.""")
    out.append((p, LOW))

    p = H.Page(F, "MIDNIGHT")
    p.pict(0, 1, 17, 13, ["clock"])
    p.text(18, 1, 22, """The fifth job makes it {MIDNIGHT}. All stops for a moment, and then the clock has
        to strike {TWELVE}.""")
    p.text(18, 6, 22, """{HIT THE LIGHTS}: levers, winding keys, mice, the ramp and the siding, the music
        box, the clock. Each is a stroke, 5,000.""")
    p.text(0, 15, 40, """You have 45 seconds the first night, five fewer each night after. The display counts
        them, and the strokes.""")
    p.text(0, 18, 40, """All twelve: {100,000}, the turn backs filled, and THE TOWER RUNS. The next night
        begins, a little harder.""")
    p.text(0, 21, 40, "Too late, and the hands fall back to seven: the work is to do again.")
    out.append((p, TOP))

    p = H.Page(F, "SHOTS WORTH KNOWING")
    p.pict(0, 1, 40, 11, ["siding", "spin", "head"])
    p.tag("1", "siding", "r")
    p.tag("2", "spin", "r")
    p.tag("3", "head", "t", dy=-2)
    p.text(0, 13, 40, """<1> {THE SIDING}, from the owl's claw, is a way on to the rail. Again in nine
        seconds: twice the points. Up to x5.""")
    p.text(0, 16, 40, """<2> The left alley leads to the {MOUSE RUN}: 2,000, a mouse, and the ball comes up
        by the top flipper.""")
    p.text(0, 19, 40, "<3> Hit the owl from above only when you want another job.")
    p.text(0, 21, 40, "Nudge gently: too much {TILTS} the table, and nothing gives that ball back.")
    out.append((p, LOW))
    return out


def ends(H, raw):
    """The ends each page's pictures show, off the bytes."""
    got = []
    for pg in H.decode(raw)["pages"]:
        s = set()
        for it in pg["items"]:
            if it[0] == H.I_PICT:
                y, h = it[4], it[6]
                assert y + h <= LAST, "a picture of lines the page itself lies on"
                s |= {TOP} if y < TOP1 else set()
                s |= {LOW} if y + h > LOW0 else set()
        got.append(s)
    return got


def chunk():
    H = _ffhelp()
    pgs = pages(H, Features())
    raw = bytearray(H.compile_chunk([p for p, _ in pgs]))
    for i, (s, (_, end)) in enumerate(zip(ends(H, bytes(raw)), pgs)):
        if s - {end}:
            raise SystemExit("ehelp: page %d is of end %d and shows a picture of the other" % (i + 1, end))
    raw[3] = 2
    raw[4:16] = len(raw).to_bytes(2, "little") + bytes(10)
    return bytes(raw) + b"".join(bytes([end << 4, GROUND, WORDS, ACCENT, MARK]) for _, end in pgs)


if __name__ == "__main__":
    H_, raw_ = _ffhelp(), chunk()
    print("ESCAPEMENT's help: %d pages, %d bytes" % (raw_[1], len(raw_)))
    if "--ascii" in sys.argv:
        print(H_.ascii_pages(H_.decode(raw_)))
