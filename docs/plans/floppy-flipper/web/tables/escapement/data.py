"""ESCAPEMENT's data file for the page: the picture and its runs, the ball, the clips and pages of the display, the music.

All of it is what the game's own tools read: the picture ../../../clockwork/tower/out/escapement.json, everything else
../../../esc/. The colours of the runs, in the five looks, are one blob, `rgb`, and each run says where its own begin.
"""
import base64
import json
import os
import re
import sys
import zlib

from pagelib import PLAN, ROOT, SIM, TOOLS, b64, rd, thumb, unlz, z

UP = os.path.join(PLAN, "esc")
TOWER = os.path.join(PLAN, "clockwork", "tower", "out", "escapement.json")
NAME = "Escapement"
CODE = [os.path.join(UP, "esim.js"), "table.js"]
W, H = 320, 640
RUNS = ["owl", "cuckoo", "points", "trapbox", "trapclaw", "hand", "mouse0", "mouse1", "mouse2", "arms", "rods", "well", "latch", "pendulum",
        "wish", "levers", "dest", "jobs", "songs", "back", "keys", "cups", "barrel", "vane"]      # what table.js asks for by name


def art():
    a = json.loads(rd(TOWER))
    assert (a["w"], a["h"]) == (W, H)
    return a


def plate(a, table):
    """The index picture with the displays' glass dark: the preview's words are painted in it."""
    px = bytearray(zlib.decompress(base64.b64decode(a["idx"])))
    assert len(px) == W * H
    for x0, y0, x1, y1 in table["displays"]:
        for y in range(y0, y1):
            px[y * W + x0:y * W + x1] = bytes([80]) * (x1 - x0)
    return bytes(px)


def picture(a):
    """The table as the VGA shows it at rest, both ends' colours in their own lines: 640 x 320 x (r, g, b)."""
    import numpy as np
    top = np.frombuffer(base64.b64decode(a["pal"]), np.uint8).reshape(256, 3).copy()
    low = top.copy()
    low[48:64] = np.frombuffer(base64.b64decode(a["low_art"]), np.uint8).reshape(16, 3)
    for r in a["runs"]:
        c = np.frombuffer(base64.b64decode(r["frames"][7 if r["name"] == "hand" else 0]), np.uint8).reshape(-1, 3)
        for p, end in ((top, "top"), (low, "low")):
            if r["zone"] in (None, end):
                p[r["start"]:r["start"] + r["n"]] = c
    px = np.frombuffer(zlib.decompress(base64.b64decode(a["idx"])), np.uint8).reshape(H, W)
    out = top[px]
    out[312:] = low[px[312:]]
    return out


def card():
    """The picker's picture: the clock, stopped at seven."""
    return thumb(picture(art()), 163, 47, 118)


def colours(a):
    """Every run in every look, its frames in one blob, and what the picture says of each."""
    blob = bytearray()

    def put(frames, n):
        at = len(blob)
        for f in frames:
            c = base64.b64decode(f)
            assert len(c) == 3 * n
            blob.extend(c)
        return at
    runs = []
    for r in a["runs"]:
        rec = dict(name=r["name"], start=r["start"], n=r["n"], ms=r["ms"], k=len(r["frames"]), at=put(r["frames"], r["n"]), zone=r["zone"], kind=a["kinds"][r["name"]])
        if r.get("on"):
            rec.update(on=put([r["on"]], r["n"]), off=put([r["off"]], r["n"]))
        assert r["start"] >= 96 and (r["zone"] is None) == (r["start"] < 192), r["name"]
        runs.append(rec)
    names = {r["name"]: r for r in runs}
    assert names["jobs"]["n"] == 10, "a lamp of the night's work is two halves: table.js asks for ten"
    assert set(RUNS) <= set(names), "the picture has no run " + " ".join(set(RUNS) - set(names))
    looks = {}
    for s in a["scenes"]:
        assert set(s["runs"]) <= set(names) and not s.get("remap")
        looks[s["id"]] = dict(art=s["art"], low=s["art_low"], runs={n: dict(ms=r["ms"], k=len(r["frames"]), at=put(r["frames"], names[n]["n"])) for n, r in s["runs"].items()})
    assert list(looks) == ["work", "king", "green", "back", "midnight"], list(looks)
    ring = next(e for e in a["events"] if e["id"] == "strike")["runs"]
    assert list(ring) == ["rings"]
    ring = ring["rings"]
    return dict(runs=runs, looks=looks, strike=dict(ms=ring["ms"], k=len(ring["frames"]), at=put(ring["frames"], names["rings"]["n"])), rgb=z(blob))


def flippers(a, table):
    """Each flipper's drawn poses, rest first, in the model's order. 255 is nothing (the picture's own 0 is)."""
    by, out = {q["key"]: q["poses"] for q in a["flippers"]}, []
    for f in table["flippers"]:
        out.append([dict(x=p["x"], y=p["y"], w=p["w"], h=p["h"], px=z(bytes(c or 255 for c in base64.b64decode(p["px"])))) for p in by[f["name"]]])
    return out


def plunger(a):
    """The plunger's poses, whole boxes over the picture, and how far down the ball lies on each: at rest, a pull's sixths, let go."""
    p = next(q for q in a["props"] if q["key"] == "plunger")
    assert len(p["poses"]) == len(p["ball_dy"]) == 8
    return dict(ball_dy=p["ball_dy"], poses=[dict(x=q["x"], y=q["y"], w=q["w"], h=q["h"], px=z(base64.b64decode(q["px"]))) for q in p["poses"]])


def ball():
    d = json.loads(rd(UP, "ball", "out", "esc-ball-earthshine.json"))    # the owner's (../../../esc/ball/EBALLS.md)
    g = d["glow"]["states"]["vga"]
    assert (d["w"], d["h"], d["bw"], d["bh"], d["glow"]["start"]) == (16, 13, 20, 16, 64)
    return dict(frames=z(unlz(d["frames"]["z"], d["frames"]["n"])), blur=z(unlz(d["blur"]["z"], d["blur"]["n"])), poles=d["poles"], bhot=d["bhot"], start=d["start"],
                pal=g["idle"]["frames"][0], flare=g["flare"])


def clips(names, frames):
    blob, out = bytearray(), []
    for name, n in zip(names, frames):
        m = json.loads(rd(UP, "clips", name + ".json"))
        with open(os.path.join(UP, "clips", name + ".raw"), "rb") as f:
            raw = f.read()
        assert (m["w"], m["h"], m["levels"], m["fps"], m["frames"]) == (64, 24, 4, 12, n) and len(raw) == n * 1536 and max(raw) < 4, name
        blob += bytes(raw[i] | raw[i + 1] << 2 | raw[i + 2] << 4 | raw[i + 3] << 6 for i in range(0, len(raw), 4))
        out.append([name, n])
    return dict(px=z(blob), list=out)


def pages():
    d = json.loads(rd(UP, "clips", "escenes.json"))
    return dict(sprites=d["sprites"], pages={p["name"]: dict(name=p["name"], elements=p["elements"]) for p in d["pages"]})


def fonts():
    import ffdmd
    return {"3x5": dict(ffdmd.FONT3), "5x7": {chr(c): "/".join("".join(str(r >> (4 - i) & 1) for i in range(5)) for r in ffdmd.glyph(chr(c))) for c in range(32, 91)}}


def music():
    """The bank and the songs, and sfx.map: an event's effect by its number, `fam` the argument it is for when it is the first
    of a family, and what the music does."""
    sys.path.insert(0, os.path.join(UP, "music"))
    import emusic
    bank, _songs, snd, parts = emusic.load()
    fx = list(bank.sfx)
    events = {name: dict(fx=None if e is None else fx.index(e), fam=fam, does=what) for name, _no, e, fam, prio, what in emusic.load_map(bank)}
    assert not any(r[4] for r in emusic.load_map(bank)), "an event has a priority of its own now: table.js does not read it"
    return dict(snd=b64(snd), songs={k: b64(v) for k, v in parts.items()}), dict(events=events, sfx=fx, prio=[bank.sfx[n].prio for n in fx])


def model():
    sys.path[:0] = [UP, SIM, TOOLS]
    import esim
    import ffsim
    t = json.loads(rd(UP, "escapement.table.json"))
    return esim, t, esim.build_constants(140, t), ffsim.tables()


LAMP = dict(lever=("levers", 0), dest=("dest", 0), wish=("wish", 0), song=("songs", 0), back=("back", 0), job=("jobs", 0), keyl=("keys", 0), keyr=("keys", 3))
WAIT = 12                                            # images a game waits for the show to be out of the way (../../../esc/ATTRACT.md)


def show():
    """The show between games (../../../esc/ATTRACT.md): eshow.py's bytes, what each of its lamps is here - a run of the picture's, and
    which of it - its pages and its legs. Its pace is the player's, every table's. The engine's own file is asked too, when it is there."""
    import eshow
    import ffattract
    inc = os.path.join(ROOT, "apps", "flipper", "ffescq.inc")
    if os.path.exists(inc):
        s = rd(inc)
        n = {m[1]: int(m[2]) for m in re.finditer(r"^FFZQ_(\w+)\s+equ\s+(\d+)", s, re.M)}
        names = [w.lower() for w in re.search(r"^ffzq_pages:\s*db\s+(.*)$", s, re.M)[1].replace("FFWP_", "").replace(" ", "").split(",")]
        assert (n["LEGS"], n["WAIT"], names) == (eshow.LEGS, WAIT, list(eshow.PAGES)), "apps/flipper/ffescq.inc has another show than esc/eshow.py"
    lamps = []
    for name in eshow.LAMPS:
        run, first = LAMP[name[:-1]]
        lamps.append([run, first + int(name[-1])])
    pace = ffattract.page_data()
    return dict(chunk=b64(eshow.chunk()), lamps=lamps, pages=list(eshow.PAGES), legs=eshow.LEGS, wait=WAIT, speed=pace["speed"], hold=pace["hold"], page=pace["page"])


def help_():
    """The game's own pages (../../../esc/ehelp.py), as the engine gets them, and the rows of the first that its list of keys has:
    those are the page's to say."""
    import ehelp
    import ffhelp
    font, raw = ffhelp.tallx(), ehelp.chunk()
    rows = [it[2] for it in ffhelp.decode(raw)["pages"][0]["items"] if it[0] == ffhelp.I_TEXT and it[1] == 17]
    return dict(chunk=b64(raw), rows=[min(rows), max(rows)], font=b64(bytes(v for c in range(32, 127) for v in font[c])))


def build():
    esim, t, K, TAB = model()
    a = art()
    tune, sound = music()
    with open(os.path.join(UP, "escapement.table.bin"), "rb") as f:
        raw = f.read()
    return dict(
        table=t, tablebin=z(raw), K=K, TAB=TAB, plate=z(plate(a, t)), cover=z(base64.b64decode(a["over"])), pal=a["pal"], low=a["low_art"], colours=colours(a),
        flippers=flippers(a, t), plunger=plunger(a), ball=ball(), clips=clips(esim.CLIP_NAMES[1:], esim.CLIP_FRAMES[1:]), pages=pages(), fonts=fonts(), music=tune, sound=sound, show=show(), help=help_())
