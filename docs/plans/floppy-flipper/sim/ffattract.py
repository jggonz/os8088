#!/usr/bin/env python3
"""Event Horizon's ATTRACT MODE as data: the lamp show, the display's pages, the figures.

    python3 docs/plans/floppy-flipper/sim/ffattract.py            # write sim/attract.json
    python3 docs/plans/floppy-flipper/sim/ffattract.py --check    # exit 1 if it would change

sim/ATTRACT.md is the rule this data feeds, written for the engine. This file is
the table's part of it: which lamps make a group, what each group does, how
often. It reads the lamps out of art/props/props.json by their ids and sorts a
group by where its lamps ARE, so a lamp that moves in the art keeps its place
in its sequence with nothing typed here.

A GROUP, AS IT IS WRITTEN HERE (GROUPS below):
    name     for people
    lamps    props.json ids, in any order
    sort     "x" or "y": the sequence runs left to right or top to bottom, by
             each lamp's box as it is now; "listed": as written
    kind     chase   one lamp lit (or `width` neighbours), going round
             bounce  one lamp lit, there and back
             fill    lit one by one until all are, then put out one by one
             alt     every other lamp, then the others
             blink   all, then none
    period   images between steps (an image is a game frame at half refresh:
             1/35 s on VGA, 1/30 on CGA, 1/25 on Hercules)

AS THE ENGINE RECEIVES IT a group has no kind: it is a list of lamp numbers
and a list of MASKS, one word a step, bit i = lamp i of the list lit. So there
is ONE interpreter, a table can do anything sixteen lamps can, and the kinds
above are this tool's business alone. `phase` is chosen here, so that as few
lamps as can be change on any one image; `pay` is the order groups are paid
in when a card that redraws lamps as rectangles is short (1 first).
"""
import base64
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(HERE)
PROPS = os.path.join(PLAN, "art", "props", "props.json")
OUT = os.path.join(HERE, "attract.json")

FPS = {"vga": 35, "cga": 30, "herc": 25}         # images a second at half refresh
VIEW = {"vga": 200, "cga": 192, "herc": 312}     # the view, in the card's lines
TABLE = {"vga": 600, "cga": 600, "herc": 936}    # the table, in the card's lines
SPEED = {"vga": 2, "cga": 2, "herc": 4}          # the camera's first speed, lines an image (FLIPPER-SPEC 49)
HOLD_MS = 500                                    # the view rests this long at the top and at the foot
OVER_MS = 5000                                   # GAME OVER stands this long before attract begins
PAGE_MS = 3000                                   # a page of the display's words

# The display in attract. Line 0 is the score line as the game has it (the last game's score, 0
# before the first); these are the two lines of words under it, sixteen columns, in the form
# tools/fftable.py's OBJECTIVES are written in ({HIGH} is FFWC_HIGH). `when` is the one test a
# page may have: "high" - shown only once a game has been played.
DISPLAY = [
    dict(a="EVENT HORIZON", b="FLOPPY FLIPPER", when=""),
    dict(a="PRESS ENTER", b="TO START A GAME", when=""),
    dict(a="LOCK 3 PROBES", b="FOR SINGULARITY", when=""),
    dict(a="BEST SCORE", b="{HIGH}", when="high"),
    dict(a="PRESS H", b="FOR HELP", when=""),
]

# THE LAMP SHOW. Each group's pattern suits its shape on the table; the fast ones step every 4
# images, the rest every 8 or 16, so that every image has at most one fast group and one slower
# one stepping (the phases below are searched for, not typed).
GROUPS = [
    dict(name="HORIZON", kind="fill", period=4, sort="y",
         lamps=["horizon_1__h_", "horizon_2__o_", "horizon_3__r_", "horizon_4__i_", "horizon_5__z_",
                "horizon_6__o_", "horizon_7__n_"],
         why="the word spells itself down the bank, then goes out letter by letter"),
    dict(name="shot arrows", kind="bounce", period=4, sort="x",
         lamps=["left_spinner_lamp", "left_orbit_arrow", "ramp_arrow", "right_orbit_arrow", "right_spinner_lamp"],
         why="one light sweeps across the table's five shots and back"),
    dict(name="lower lanes", kind="bounce", period=4, sort="x",
         lamps=["kickback", "left_outlane", "left_inlane", "shoot_again", "right_inlane", "right_outlane"],
         why="one light sweeps the lanes round the flippers, through SHOOT AGAIN, and back"),
    dict(name="modes", kind="chase", period=4, sort="x",
         lamps=["mode__time_dilation", "mode__gravity_shift", "mode__lights_out", "mode__hawking_radiation",
                "mode__spaghettification"],
         why="the five mode lamps chase along their arc under the hole"),
    dict(name="bonus ladder", kind="fill", period=8, sort="x",
         lamps=["bonus_2x", "bonus_3x", "bonus_4x", "bonus_5x", "bonus_6x"],
         why="2X to 6X climb, then empty from 2X up"),
    dict(name="top lanes", kind="bounce", period=8, sort="x",
         lamps=["top_lane_1", "top_lane_2", "top_lane_3"],
         why="the lane light walks across and back, as the flippers move it in a game"),
    dict(name="locks", kind="fill", period=8, sort="x",
         lamps=["lock_1", "lock_2", "lock_3"],
         why="one, two, three probes locked; then released one by one"),
    dict(name="bumpers", kind="chase", period=8, sort="listed",
         lamps=["bumper_1_flash", "bumper_2_flash", "bumper_3_flash"],
         why="the three flash in turn, round the cluster"),
    dict(name="stand-ups", kind="chase", width=2, period=8, sort="y",
         lamps=["stand_up_1", "stand_up_2", "stand_up_3", "stand_up_4"],
         why="two of the four lit, the pair moving down the right side"),
    dict(name="jackpot", kind="blink", period=8, sort="listed",
         lamps=["jackpot"],
         why="the one lamp under the upper display blinks slowly"),
    dict(name="wormholes", kind="alt", period=16, sort="y",
         lamps=["wormhole_a_lamp", "wormhole_b_lamp"],
         why="A, then B: the two ends of the passage take turns"),
]


# ------------------------------------------------------------------ the lamps --
def lamps():
    """Every lamp of the table, in the page's and the engine's numbers: props.json's records
    that are palette on VGA, in file order (sim/build_web.py lamp_rules, tools/fftable.py)."""
    with open(PROPS) as f:
        recs = [r for r in json.load(f)["props"] if r["vga"] == "palette"]
    return [dict(n=i, id=r["id"], name=r["state"], group=r.get("group", ""), x=r["x"], y=r["y"], w=r["w"], h=r["h"],
                 herc=r["herc"], bytes=r["bytes"]) for i, r in enumerate(recs)]


# ------------------------------------------------------------------ the masks --
def masks(kind, n, width=1):
    full = (1 << n) - 1
    if kind == "chase":
        return [sum(1 << ((k + j) % n) for j in range(width)) for k in range(n)]
    if kind == "bounce":
        return [1 << k for k in list(range(n)) + list(range(n - 2, 0, -1))] if n > 1 else [1, 0]
    if kind == "fill":
        return [(1 << (k + 1)) - 1 for k in range(n)] + [full & ~((1 << (k + 1)) - 1) for k in range(n)]
    if kind == "alt":
        even = sum(1 << i for i in range(0, n, 2))
        return [even, full & ~even]
    if kind == "blink":
        return [full, 0]
    raise ValueError(kind)


def changes(steps):
    """Lamps that change at each step of a cycle (the step INTO steps[k])."""
    return [bin(steps[k] ^ steps[k - 1]).count("1") for k in range(len(steps))]


def lcm(a, b):
    return a * b // math.gcd(a, b)


def timeline(groups, horizon):
    """What each image changes: per image, a list of lamp numbers (images 1..horizon; image 0
    is the entry, when every lamp is set)."""
    out = [[] for _ in range(horizon + 1)]
    for g in groups:
        p, ph, st, ls = g["period"], g["phase"], g["steps"], g["lamps"]
        for at in range(1, horizon + 1):
            if (at + ph) % p:
                continue
            k = ((at + ph) // p) % len(st)
            d = st[k] ^ st[k - 1]
            out[at] += [ls[i] for i in range(len(ls)) if (d >> i) & 1]
    return out


def choose_phases(groups):
    """Each group's phase (0..period-1: it steps on the images where (image + phase) is a
    multiple of its period), searched so that the worst image changes as few lamps as can be:
    the costliest groups are placed first, each where it adds least to the worst image and then
    to the sum of squares. Deterministic."""
    order = sorted(range(len(groups)), key=lambda i: (-max(changes(groups[i]["steps"])) / groups[i]["period"],
                                                      groups[i]["period"], i))
    span = 1
    for g in groups:
        span = lcm(span, g["period"])
    load = [0] * span                                  # the most lamps a group changes on a step, by image mod span
    for i in order:
        g = groups[i]
        c = max(changes(g["steps"]))
        best = None
        for ph in range(g["period"]):
            trial = list(load)
            for at in range(span):
                if (at + ph) % g["period"] == 0:
                    trial[at] += c
            key = (max(trial), sum(v * v for v in trial), ph)
            if best is None or key < best[0]:
                best = (key, ph, trial)
        g["phase"] = best[1]
        load = best[2]


def build():
    L = lamps()
    by = {lm["id"]: lm for lm in L}
    groups, used = [], {}
    for G in GROUPS:
        ls = [by[i] for i in G["lamps"]]
        if G["sort"] == "x":
            ls.sort(key=lambda lm: (lm["x"] + lm["w"] / 2.0, lm["y"]))
        elif G["sort"] == "y":
            ls.sort(key=lambda lm: (lm["y"] + lm["h"] / 2.0, lm["x"]))
        assert 1 <= len(ls) <= 16, G["name"]
        for lm in ls:
            assert lm["id"] not in used, "%s is in two groups" % lm["id"]
            used[lm["id"]] = G["name"]
        st = masks(G["kind"], len(ls), G.get("width", 1))
        assert len(st) <= 255 and 1 <= G["period"] <= 255
        groups.append(dict(name=G["name"], kind=G["kind"], width=G.get("width", 1), why=G["why"], period=G["period"],
                           phase=0, lamps=[lm["n"] for lm in ls], ids=[lm["id"] for lm in ls], steps=st))
    missing = [lm["id"] for lm in L if lm["id"] not in used]
    assert not missing, "lamps in no group: %s" % missing
    choose_phases(groups)
    # the order a rectangle card pays groups in when it is short: the cheapest to keep going
    # first. A group's cost is the bytes of pose it rewrites a second (CGA's strips).
    def cost(g):
        ch = changes(g["steps"])
        mean = sum(ch) / float(len(ch))
        size = sum(L[n]["bytes"]["cga"] for n in g["lamps"]) / (2.0 * len(g["lamps"]))   # one pose of a lamp
        return mean * size / g["period"]
    for rank, i in enumerate(sorted(range(len(groups)), key=lambda i: (cost(groups[i]), i))):
        groups[i]["pay"] = rank + 1
        groups[i]["cga_bytes_an_image"] = round(cost(groups[i]), 1)
    return L, groups


# ------------------------------------------------------------------ figures --
def figures(L, groups):
    span = 1
    for g in groups:
        span = lcm(span, g["period"] * len(g["steps"]))
    tl = timeline(groups, span)
    worst = max(len(c) for c in tl)
    mean = sum(len(c) for c in tl[1:]) / float(span)
    fig = dict(cycle_images=span, worst_lamps_an_image=worst, mean_lamps_an_image=round(mean, 2),
               worst_dac_entries_an_image=2 * worst, entry_lamps=len(L))
    for card in ("cga", "herc"):
        pose = {lm["n"]: lm["bytes"][card] // 2 for lm in L}
        box = {lm["n"]: ((lm["y"], lm["y"] + lm["h"]) if card == "cga" else
                         (lm["herc"]["y"], lm["herc"]["y"] + lm["herc"]["h"])) for lm in L}
        wb = max(sum(pose[n] for n in c) for c in tl)
        vw_n = vw_b = 0
        for cam in range(0, TABLE[card] - VIEW[card] + 1, SPEED[card]):
            for c in tl[1:]:
                if not c:
                    continue
                inv = [n for n in c if box[n][1] > cam and box[n][0] < cam + VIEW[card]]
                vw_n = max(vw_n, len(inv))
                vw_b = max(vw_b, sum(pose[n] for n in inv))
        fig[card] = dict(worst_bytes_an_image=wb, mean_bytes_an_image=round(sum(sum(pose[n] for n in c) for c in tl[1:]) / float(span), 1),
                         worst_lamps_in_view=vw_n, worst_bytes_in_view=vw_b,
                         entry_bytes=sum(pose.values()))
    cam = {}
    for card in ("vga", "cga", "herc"):
        dist = TABLE[card] - VIEW[card]
        hold = int(math.ceil(HOLD_MS * FPS[card] / 1000.0))
        pan = int(math.ceil(dist / float(SPEED[card])))
        cam[card] = dict(top=0, bottom=dist, speed=SPEED[card], pan_images=pan, pan_seconds=round(pan / float(FPS[card]), 2),
                         hold_images=hold, hold_ms=round(1000.0 * hold / FPS[card]),
                         cycle_images=2 * (pan + hold), cycle_seconds=round(2 * (pan + hold) / float(FPS[card]), 2),
                         over_images=int(round(OVER_MS * FPS[card] / 1000.0)),
                         page_images=int(round(PAGE_MS * FPS[card] / 1000.0)))
    return fig, cam


# ------------------------------------------------------------------ the bytes --
def compile_chunk(groups):
    """The lamp show as the engine receives it (sim/ATTRACT.md, "The bytes")."""
    out = bytearray([1, len(groups)])
    for g in groups:
        out += bytes([len(g["lamps"]), g["period"], g["phase"], len(g["steps"]), g["pay"]])
        out += bytes(g["lamps"])
        for m in g["steps"]:
            out += bytes([m & 255, m >> 8])
    return bytes(out)


def make():
    L, groups = build()
    fig, cam = figures(L, groups)
    blob = compile_chunk(groups)
    for d in DISPLAY:
        for line in (d["a"], d["b"]):
            w = len(line.replace("{HIGH}", "123456789"[:9]))
            assert w <= 16 and line == line.upper(), line
    return dict(
        note="written by sim/ffattract.py from art/props/props.json; do not edit. sim/ATTRACT.md is the rule.",
        table="EVENT HORIZON",
        images_a_second=FPS, hold_ms=HOLD_MS, over_ms=OVER_MS, page_ms=PAGE_MS,
        camera=cam, display=DISPLAY,
        lamps=[dict(n=lm["n"], id=lm["id"], name=lm["name"]) for lm in L],
        groups=groups, figures=fig,
        chunk=dict(bytes=len(blob), b64=base64.b64encode(blob).decode("ascii")),
    )


def text(d):
    return json.dumps(d, indent=1, sort_keys=True) + "\n"


def page_data():
    """What sim/build_web.py puts in the page (DATA.attract): the VGA's figures and the chunk."""
    d = make()
    return dict(chunk=d["chunk"]["b64"], names=[lm["name"] for lm in d["lamps"]], display=d["display"],
                speed=d["camera"]["vga"]["speed"], hold=d["camera"]["vga"]["hold_images"],
                over=d["camera"]["vga"]["over_images"], page=d["camera"]["vga"]["page_images"],
                worst=d["figures"]["worst_lamps_an_image"], groups=[g["name"] for g in d["groups"]])


def main():
    d = make()
    t = text(d)
    if "--check" in sys.argv:
        with open(OUT) as f:
            if f.read() != t:
                print("attract.json is stale: run sim/ffattract.py")
                sys.exit(1)
        print("attract.json is current")
        return
    with open(OUT, "w") as f:
        f.write(t)
    f_ = d["figures"]
    print("attract.json: %d groups, %d lamps, chunk %d bytes" % (len(d["groups"]), len(d["lamps"]), d["chunk"]["bytes"]))
    print("  lamps changed on one image: at most %d (%d DAC entries on VGA), %.2f on average; the pattern repeats every %d images" % (
        f_["worst_lamps_an_image"], f_["worst_dac_entries_an_image"], f_["mean_lamps_an_image"], f_["cycle_images"]))
    for card in ("cga", "herc"):
        c = f_[card]
        print("  %s: at most %d bytes of pose an image over the whole table (%.1f on average); in any one view at most %d lamps, %d bytes; "
              "the entry sets %d lamps, %d bytes" % (card, c["worst_bytes_an_image"], c["mean_bytes_an_image"], c["worst_lamps_in_view"],
                                                     c["worst_bytes_in_view"], f_["entry_lamps"], c["entry_bytes"]))
    for card in ("vga", "cga", "herc"):
        c = d["camera"][card]
        print("  %s camera: %d lines at %d an image = %d images (%.2f s); hold %d images (%d ms); a round trip %.2f s" % (
            card, c["bottom"], c["speed"], c["pan_images"], c["pan_seconds"], c["hold_images"], c["hold_ms"], c["cycle_seconds"]))
    for g in sorted(d["groups"], key=lambda g: g["pay"]):
        print("  pay %2d  %-12s %-6s period %2d phase %2d  %2d steps  lamps %s" % (
            g["pay"], g["name"], g["kind"], g["period"], g["phase"], len(g["steps"]), g["lamps"]))


if __name__ == "__main__":
    main()
