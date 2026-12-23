#!/usr/bin/env python3
"""640K's HELP PAGES: the words and which piece of the table goes beside them
(FLIPPER-SPEC 66.8). A plain first set of five.

    python3 docs/plans/floppy-flipper/k640/khelp.py [--ascii]

The bytes, the grid and the page's items are Event Horizon's (../sim/HELP.md) and
so is the code that makes them (../sim/ffhelp.py: Page, compile_chunk). What is
this table's is here: the features, by their names in k640-props.json and
klayout's numbers in k640.table.json; the words, which are DESIGN.md's rules; and
EACH PAGE'S LOOK: MONO, CGA, EGA, VGA and Turbo's, one after another, whatever look
the game is in (byte 3 of the chunk 2; the word at 4 is where LOOKS are). A page's
four colours are ENTRIES OF THE TABLE'S OWN PALETTE, as that look has them: 640K has
none to spare. The CGA's are its colour 0, 3 and 1, in the look's own set, and there
Turbo's look is the VGA's; a Hercules has no colours. No page lists a lamp: which are lit is
this table's code's to say, and they stand as the game has them.

tools/ffk640.py help_chunk() calls chunk() at every build; nothing is kept.
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOOKS = [                              # a page: its look (FFPL_LOOK); ground, words, accent, mark (k640-build.json's art)
    (0, 0, 17, 19, 19),                # MONO: green, and its palest
    (1, 0, 19, 6, 22),                 # CGA: white, cyan, magenta
    (2, 0, 17, 31, 8),                 # EGA: grey, yellow, green
    (3, 0, 18, 31, 46),                # VGA: silver, gold, pale blue
    (4, 0, 26, 38, 42),                # Turbo: cream, orange, red
]


def _ffhelp():
    spec = importlib.util.spec_from_file_location("ffhelp", HERE.parent / "sim/ffhelp.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Features:
    """A name -> its box in world pixels and lines."""

    def __init__(self):
        d = json.loads((HERE / "out/k640-props.json").read_text())
        self.by = {p["id"]: p for p in d["props"]}
        self.t = json.loads((HERE / "k640.table.json").read_text())

    def one(self, n):
        t = self.t
        if n == "slots":
            x = [v / 256 for v in t["slots"]]
            return (min(x) - 12, 34, max(x) + 12, 126)
        if n == "bus":
            return (t["bus"]["x0"] / 256 - 8, 18, t["bus"]["x1"] / 256 + 8, 34)
        if n == "chips":
            return (12, 274, 160, 318)
        if n == "steps":
            return self.box("op0", "op4")
        if n == "pc":
            x = t["pc"]["x"] / 256
            return (x - 18, 246, x + 18, 322)
        x, y, w, h = self.by[n]["box"]
        at = self.by[n].get("places") or [(0, 0)]
        return (x + min(q[0] for q in at), y + min(q[1] for q in at),
                x + w + max(q[0] for q in at), y + h + max(q[1] for q in at))

    def box(self, *names):
        b = [self.one(n) for n in names]
        return (min(q[0] for q in b), min(q[1] for q in b), max(q[2] for q in b), max(q[3] for q in b))

    def ids(self, name):
        return [name]


def pages(H, F):
    out = []

    p = H.Page(F, "640K: THE KEYS")
    p.pict(0, 1, 40, 8, ["flip_left", "flip_right"], up=-6)
    p.tag("1", "flip_left", "t", dy=8)
    p.tag("2", "flip_right", "t", dy=8)
    for i, k in enumerate((("<1>", "LEFT FLIPPERS", "Left Shift or Z"), ("<2>", "RIGHT FLIPPERS", "Right Shift, / or M"),
                           ("", "TURBO", "Space, " + H.DOWN), ("", "NUDGE", H.LEFT + " " + H.RIGHT + " " + H.UP), None,
                           ("", "PAUSE", "P"), ("", "THESE PAGES", "H"), ("", "QUIT", "Esc or F"), None,
                           ("", "SOUND, MUSIC", "N, U"), ("", "BALL RATE", "1 or 2"))):
        if k:
            if k[0]:
                p._text(0, 10 + i, H.markup(k[0]))
            p._text(2, 10 + i, H.markup("{" + k[1] + "}"))
            p._text(17, 10 + i, k[2])
    p.text(0, 21, 40, "Any flipper key or Space sends a new ball up to the {BUS}.")
    out.append(p)

    p = H.Page(F, "THE BUS AND THE CARDS")
    p.pict(0, 1, 22, 17, ["bus", "slots", "parts"])
    p.box("bus", pad=0)
    p.tag("1", "bus", "r", dx=-3)
    p.box("parts", pad=1)
    p.tag("2", "parts", "r", dx=-3)
    p.text(23, 1, 17, """You build a computer. The ball rides the {BUS} <1>. A flipper key drops it in the
        slot under it.""")
    p.text(23, 8, 17, """A slot takes a {CARD}, if you have the {PARTS}: 1 for the first, then 2, then 3.""")
    p.text(23, 14, 17, "These lights <2> are the {PARTS} you have.")
    for i, (a, b) in enumerate((("VIDEO", "more colours"), ("SOUND", "better sound, the speaker"), ("MEMORY", "a bigger bonus"),
                                ("DISK", "opens the drive"), ("TURBO", "speed, and double scores"))):
        p._text(0, 18 + i, H.markup("{" + a + "}"))
        p._text(8, 18 + i, b)
    out.append(p)

    p = H.Page(F, "PARTS, AND WHERE THEY ARE")
    p.pict(0, 1, 40, 14, ["chips", "steps", "speaker"])
    p.tag("1", "chips", "t", dy=-2)
    p.tag("2", "steps", "l", dx=-1)
    p.tag("3", "speaker", "c")
    p.text(0, 15, 40, """<1> {MEMORY CHIPS}: hit one and it is out. Every 8 give a part and light the drive.""")
    p.text(0, 17, 40, """<2> {THE PROCESSOR}: strike the ball inside. MUL or JMP gives a part, HLT gives 2.""")
    p.text(0, 19, 40, """<3> {THE SPEAKER} throws the ball back up, once you have a SOUND card.""")
    p.text(0, 21, 40, """{THE BUG} walks the table. Catch it: a part, and the big red switch is set.""")
    out.append(p)

    p = H.Page(F, "THE DRIVE AND ITS PROGRAMS")
    p.pict(0, 1, 14, 17, ["drive_in", "door", "boot"], right=8)
    p.box("door", "disk", pad=0)
    p.tag("1", "drive_in", "r")
    p.text(15, 1, 25, """The {DRIVE} loads from its top <1>, and from its front once a {DISK} card opens the
        door. When it is lit it runs the next program, 25 seconds.""")
    for i, (a, b) in enumerate((("DEBUG", "catch the bug"), ("MEMTEST", "hit the chips"), ("BENCHMARK", "the processor"),
                                ("RECALC", "3 slots"), ("SCREEN SAVER", ""))):
        p._text(15, 9 + i, H.markup("{" + a + "}"))
        if b:
            p._text(25, 9 + i, b)
    p._text(28, 13, "hit all")
    p.text(15, 15, 25, "A disk read gives a part too.")
    p.text(0, 19, 40, """{BOOT}: run all five and have VIDEO at 3, and the drive takes the system disk. For 40
        seconds every shot scores ten times and a lost ball comes back.""")
    out.append(p)

    p = H.Page(F, "TURBO, THE SWITCH, TILT")
    p.pict(0, 1, 40, 14, ["switch", "turbo", "sling"], up=-6)
    p.tag("1", "turbo", "l")
    p.tag("2", "switch", "r")
    p.text(0, 15, 40, """<1> {TURBO}: with its card in, Space makes the machine faster and scores double. Turn it
        off in time: overheated, shots pay a {QUARTER} until it cools.""")
    p.text(0, 19, 40, "<2> {THE BIG RED SWITCH} saves one ball from the left side. The bug sets it again.")
    p.text(0, 21, 40, "Nudge too hard: {PARITY CHECK}, and the flippers are dead.")
    out.append(p)
    return out


def chunk():
    H = _ffhelp()
    pgs = pages(H, Features())
    raw = bytearray(H.compile_chunk(pgs))
    assert len(pgs) == len(LOOKS)
    raw[3] = 2
    raw[4:16] = len(raw).to_bytes(2, "little") + bytes(10)
    return bytes(raw) + b"".join(map(bytes, LOOKS))


if __name__ == "__main__":
    H_, raw_ = _ffhelp(), chunk()
    print("640K's help: %d pages, %d bytes" % (raw_[1], len(raw_)))
    if "--ascii" in sys.argv:
        print(H_.ascii_pages(H_.decode(raw_)))
