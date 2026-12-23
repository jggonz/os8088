#!/usr/bin/env python3
"""What shell/sound.js is held to: the game's own sequencer (tools/ffmusic.py, and for 640K ../k640/music/kmusic.py)
plays a made-up session - songs, cuts, stings, effects, and 640K's fittings and hang - and every batch of registers and
every tone is written down.   soundref.py event-horizon|640k OUT.json"""
import base64
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.dirname(HERE)
sys.dont_write_bytecode = True


def eh():
    sys.path.insert(0, os.path.join(PLAN, *[".."] * 3, "tools"))
    import ffmusic as M
    bank, songs = M.load_all()
    parts = {os.path.splitext(f)[0]: M.build_song(s, bank) for f, s in zip(M.SONGS, songs) if f not in ("eh1.bmu", "eh2.bmu", "eh4.bmu")}
    return M, bank, M.build_snd(bank), parts, M.MAIN, [n for n in parts if n[0] in "ema"], [n for n in parts if n[0] == "s"], False


def k640():
    sys.path.insert(0, os.path.join(PLAN, "k640", "music"))
    import kmusic as K
    bank, _songs, snd, parts = K.load()
    K.KSeq.START = 0
    return K.M, bank, snd, parts, "turnkey", [n for n in parts if n[0] == "k"], K.STINGS, True


def session(M, bank, snd, parts, main, tunes, stings, fits, arm, frames=70 * 150):
    r = random.Random(7 if arm == "fm" else 8)
    q = M.Seq(snd, None, arm)
    chip = M.Chip(q) if arm == "fm" else None
    ops, log, names = [], [], list(bank.sfx)
    for n in range(frames):
        now = [("song", main)] if n == 0 else []
        if fits and n % 700 == 350:
            now.append(("fit", (n // 700 + 1) % 4))
        x = r.random()
        if x < .03:
            now.append(("fx", r.randrange(len(names))))
        elif x < .032:
            now.append(("sting", r.choice(stings)))
        elif x < .034:
            now.append(("cut", r.choice(tunes), r.choice([0, 1, 2, 3])))
        elif x < .036 and q.hseg is not None:
            now.append(("back", r.choice([0, 1, 4, 5])))
        elif x < .037 and fits:
            now.append(("hang", 91))
        for o in now:
            p = [parts[a] if isinstance(a, str) else a for a in o[1:]]
            M.apply_op(q, (o[0], *(p if o[0] != "fx" else [p[0], 0, 0])), chip)
            ops.append([n, *o])
        q.frame(17025)
        log.append(chip.frame() if chip else q.spk_out())
    return ops, log


if __name__ == "__main__":
    a = {"event-horizon": eh, "640k": k640}[sys.argv[1]]()
    b = lambda x: base64.b64encode(bytes(x)).decode()                   # noqa: E731
    out = dict(snd=b(a[2]), songs={k: b(v) for k, v in a[3].items()})
    for arm in ("fm", "spk"):
        ops, log = session(*a, arm)
        out[arm] = dict(ops=ops, log=log)
    json.dump(out, open(sys.argv[2], "w"))
