"""Event Horizon's data file for the page: the plate and what moves on it, the ball, the clips, the words, the music.

Everything is the game's own: the picture is ehart.py's as tools/fftable.py packs it, the words and the clips an event
asks for are tools/fftable.py's tables, the lamp show and the help pages the chunks the engine gets, and the songs, the
bank and sfx.map what tools/ffmusic.py packs for it.
"""
import importlib.util
import json
import math
import os
import re
import sys

from pagelib import PLAN, SIM, TOOLS, b64, rd, thumb, z

NAME = "Event Horizon"
LINE = "A pinball table round a black hole."
CODE = ["table.js"]
NPOSE, CLEAR = 9, 255
PROPS = os.path.join(PLAN, "art", "props")
# two clips asked for in one step: the first of these is shown (sim/CLIPS-RULE.md)
CLIPS = ["singular", "jackpot", "lock", "blackhol", "wormhole", "launch", "tilt"]


def picture():
    import numpy as np
    from PIL import Image
    return np.array(Image.open(os.path.join(PLAN, "art", "eh-vga.png")).convert("RGB"))


def card():
    """The picker's picture: the hole and its disk."""
    return thumb(picture(), 92, 246, 120)


def modules():
    sys.path[:0] = [SIM, PLAN, os.path.join(PLAN, "ball"), TOOLS]
    import ehart
    import ehcollide
    import ffattract
    import ffball
    import ffhelp
    import ffmusic
    import ffsim
    spec = importlib.util.spec_from_file_location("gametable", os.path.join(TOOLS, "fftable.py"))   # (sim/ has a fftable too)
    game = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(game)
    return ehart, ehcollide, ffattract, ffball, ffhelp, ffmusic, ffsim, game


def crop(idx, mask, cx, cy, reach):
    """A sprite out of a render of the whole table: the box of `mask` near (cx, cy), its place from that point."""
    import numpy as np
    x0, y0 = max(0, int(cx - reach)), max(0, int(cy - reach))
    m = mask[y0:int(cy + reach), x0:int(cx + reach)]
    ys, xs = np.nonzero(m)
    a, b, c, d = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    px = np.where(m[c:d, a:b], idx[y0 + c:y0 + d, x0 + a:x0 + b], CLEAR).astype(np.uint8)
    return dict(dx=int(x0 + a - int(cx)), dy=int(y0 + c - int(cy)), w=int(b - a), h=int(d - c), px=px)


def flippers(ehart, L, table, K):
    """Each flipper in NPOSE poses from rest to up, one a render so that no box takes in another's tip."""
    import numpy as np
    from ehlayout import ASPECT, H, W
    out = []
    for i, f in enumerate(table["flippers"]):
        ln, px, py = f["len"] / 256.0, f["px"] / 256.0, f["py"] / 256.0
        out.append([])
        for k in range(NPOSE):
            a = (f["rest"] + f["dir"] * K["SWING"][i] * k / (NPOSE - 1.0)) * 2 * math.pi / 1024
            V = dict(L, flippers=[], upper_flipper=((px, py / ASPECT), (px + ln * math.cos(a), (py + ln * math.sin(a)) / ASPECT)))
            rgb, lab = np.zeros((ehart.MH, ehart.MW, 3), np.float32), np.zeros((H, W), np.uint8)
            mask = ehart.sprites(V, rgb, lab).reshape(H, ehart.S, W, ehart.S).mean((1, 3)) > 0.4
            out[i].append(crop(ehart.quantise(ehart.reduce2(rgb)), mask, px, py / ASPECT, ln + 12))
    return out


def props(plate):
    """art/props' records and their VGA strips. The moon is one loose thing, as the VGA's game has it (tools/fftable.py's
    moon_vga): moon0's two poses without the plate's pixels, and its eight places (the other strips have a neighbour in them)."""
    import numpy as np
    from PIL import Image
    out, moon, at = [], None, []
    for r in json.loads(rd(PROPS, "props.json"))["props"]:
        if r["kind"] == "moon":
            at.append(r["centre"])
            if moon:
                continue
        elif r["vga"] != "poses":
            continue
        px = np.array(Image.open(os.path.join(PROPS, r["id"] + "-vga.png")), np.uint8)
        assert px.shape == (r["h"], r["w"] * len(r["poses"])), (r["id"], px.shape)
        frames = max([e["frames"][0] for e in r.get("events", [])] or [0])
        rec = dict(id=r["id"], kind=r["kind"], n=int("".join(c for c in r["id"] if c.isdigit()) or 0), x=r["x"], y=r["y"], w=r["w"], h=r["h"],
                   poses=r["poses"], frames=frames, light=r.get("light"), ball_dy=r.get("ball_dy"))
        if r["kind"] == "moon":
            px[px == np.tile(px[:, :r["w"]], 3)] = CLEAR
            moon = rec
        else:
            out.append(rec)
        rec["px"] = z(px.tobytes())
    assert len(at) == 8 and moon["poses"] == ["away", "here", "hit"]
    moon["at"] = [[moon["x"] + round(c[0] - at[0][0]), moon["y"] + round(c[1] - at[0][1])] for c in at]
    return out, moon


def clips(game):
    import numpy as np
    blob, names = bytearray(), []
    assert sorted(CLIPS) == sorted(game.CLIPS), "tools/fftable.py's clips have changed: CLIPS here is their order of importance"
    for name in CLIPS:
        m = json.loads(rd(PLAN, "clips", name + ".json"))
        assert (m["w"], m["h"], m["levels"], m["fps"]) == (64, 24, 4, 12), m
        raw = np.fromfile(os.path.join(PLAN, "clips", name + ".raw"), np.uint8)
        assert raw.max() <= 3 and len(raw) == m["frames"] * 1536
        blob += (raw[::4] | raw[1::4] << 2 | raw[2::4] << 4 | raw[3::4] << 6).tobytes()
        names.append([name, m["frames"]])
    return dict(px=z(blob), list=names)


def ball(ffball):
    import numpy as np
    b = ffball.Ball(ffball.Probe(), "A")
    frames = np.stack(b.frames).astype(np.uint8)
    blur = np.stack([np.stack(v) for v in b.blur]).astype(np.uint8)
    assert frames.shape == (128, 13, 16) and blur.shape == (8, 3, 16, 20), (frames.shape, blur.shape)
    return dict(frames=z(frames.tobytes()), blur=z(blur.tobytes()), poles=[[round(float(v), 5) for v in p] for p in b.poles],
                bhot=[[int(p), int(q)] for p, q in b.bhot], pal=[[int(v) for v in c] for c in b.skin.pal])


def words(game):
    """What the display says, as the game's table file has it: the objectives by their numbers, an event's message (whether
    its argument picks the line, whether it is for argument 1 alone) and the clip it asks for, the tilt's warning, the skill
    shot's pictures."""
    msgs = {}
    for name, (flags, lines, clip) in game.MESSAGES.items():
        if flags == "down":
            msgs[name] = dict(down=1)
        else:
            f = flags or 0
            msgs[name] = dict(lines=lines, arg=f & game.FFWF["ARG"], one=f & game.FFWF["ARG1"], clip=clip)
    names = ["over", "bonus", "tilt", "plunge"] + ["mode%d" % i for i in range(1, 6)] + ["lock", "hole", "skill", "ramp"]
    names += (["finale", "finwait", "fintotal"] if "FINALE" in game.MESSAGES else []) + ["status"]
    assert len(names) == len(game.OBJECTIVES), "tools/fftable.py has other objectives now: name them here"
    return dict(objectives=dict(zip(names, game.OBJECTIVES)), messages=msgs, warning=game.WARNING, skill=game.skill_art())


def cold():
    """The disk's other colours, the finale's (FLIPPER-SPEC 94.2), as the engine has them; None where it has none."""
    s = rd(os.path.dirname(TOOLS), "apps", "flipper", "ffehd.inc")
    m = re.search(r"^ffe_cold:((?:\s+db [\d, ]+(?:;.*)?\n)+)", s, re.M)
    v = [int(x) * 255 // 63 for x in re.findall(r"\d+", re.sub(";.*", "", m.group(1)))] if m else None
    assert v is None or len(v) == 48, v
    return v


def music(M):
    bank, songs = M.load_all()
    parts = {os.path.splitext(f)[0]: M.build_song(s, bank) for f, s in zip(M.SONGS, songs)}
    events = {}
    for name, _no, fx, _prio, what in M.parse_sfxmap(bank):
        does = dict(w.partition("=")[::2] for w in what.split(",") if "=" in w)
        cut = does.get("cut")
        rec = dict(fx=fx, sting=does.get("sting"), song=cut if cut != "mode" else None)
        if rec["song"]:                              # an event's own song is wanted for one pass of it (FLIPPER-SPEC 28)
            s = songs[list(parts).index(rec["song"])]
            rec["secs"] = round(M.row_ticks(s.groove, s.rows)[-1] * len(s.order) / M.TICK_HZ)
        events[name.removeprefix("EV_")] = rec
    prio = {n: x.prio for n, x in bank.sfx.items()}
    modes = ["mdilate", "mgravity", "mlights", "mhawking", "mspag"]
    assert all(m in parts for m in modes + ["attract", M.MAIN])
    return dict(snd=b64(M.build_snd(bank)), songs={k: b64(v) for k, v in parts.items() if k not in ("eh1", "eh2", "eh4")}), \
        dict(events=events, sfx=list(bank.sfx), prio=prio, main=M.MAIN, attract="attract", modes=modes)


def build():
    import numpy as np
    ehart, ehcollide, ffattract, ffball, ffhelp, ffmusic, ffsim, game = modules()
    C = ehcollide.build()
    P = ehcollide.render_plate(C["L"])
    plate = np.asarray(P["plate"], np.uint8)
    assert plate.shape == (600, 320)
    t = json.loads(rd(SIM, "eh.table.json"))
    K = ffsim.build_constants(140)
    import ffcover
    cover, rec = ffcover.load("vga")
    assert rec["plate_md5"] == ffcover.md5(P["plate"]), "art/eh-cover-vga.png is not this plate's: run sim/ffcover.py"
    rules = {r["state"]: r["light"] for r in json.loads(rd(PROPS, "props.json"))["props"] if r["vga"] == "palette"}
    lamps = [dict(name=str(n), core=int(c), halo=int(h), on=[*map(int, on)], off=[*map(int, off)], hon=[*map(int, hon)], hoff=[*map(int, hoff)],
                  light=rules[str(n)]) for n, _g, c, h, on, off, hon, hoff in P["lamps"]]
    ps, moon = props(plate)
    fl = flippers(ehart, C["L"], t, K)
    for f in fl:
        for p in f:
            p["px"] = z(p["px"].tobytes())
    tune, sound = music(ffmusic)
    attract = ffattract.page_data()
    assert attract["names"] == [lm["name"] for lm in lamps], "the lamp show numbers the lamps another way"
    return dict(
        table=t, tablebin=z(open(os.path.join(SIM, "eh.table.bin"), "rb").read()), K=K, TAB=ffsim.tables(),
        plate=z(plate.tobytes()), pal=b64(bytes(int(v) for c in P["pal"] for v in c)), cover=z(np.packbits(cover, axis=1).tobytes()),
        lamps=lamps, cycles=[dict(name=str(n), start=int(a), len=int(ln), turn=int(tn)) for n, a, ln, tn in P["cycles"]], led0=int(ehart.LED0),
        flippers=fl, props=ps, moon=moon, ball=ball(ffball), clips=clips(game), words=words(game),
        fonts=[ehart.F3, ehart.F5], attract={k: attract[k] for k in ("chunk", "display", "page")}, help=ffhelp.page_data(),
        music=tune, sound=sound, cold=cold())
