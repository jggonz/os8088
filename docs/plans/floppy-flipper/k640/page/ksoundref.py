#!/usr/bin/env python3
"""What ksound.js is held to: tools/ffmusic.py + ../music/kmusic.py play a made-up session (songs, cuts, stings,
fittings, the hang, effects) and every register batch and tone is written down.   ksoundref.py OUT.json [OUT.wav]"""
import base64
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "music"))
import kmusic as K                                                      # noqa: E402
M = K.M


def session(snd, parts, bank, arm, frames=70 * 150):
    r = random.Random(7 if arm == "fm" else 8)
    K.KSeq.START = 0
    q = M.Seq(snd, None, arm)
    chip = M.Chip(q) if arm == "fm" else None
    ops, log, acts = [], [], []
    names, tunes = list(bank.sfx), [n for n in parts if n[0] == "k"]
    for n in range(frames):
        now = [("song", "turnkey")] if n == 0 else []
        if n % 700 == 350:
            now.append(("fit", (n // 700 + 1) % 4))
        x = r.random()
        if x < .03:
            now.append(("fx", r.randrange(len(names))))
        elif x < .032:
            now.append(("sting", r.choice(K.STINGS)))
        elif x < .034:
            now.append(("cut", r.choice(tunes), r.choice([0, 1, 2, 3])))
        elif x < .036 and q.hseg is not None:
            now.append(("back", r.choice([0, 1, 4, 5])))
        elif x < .037:
            now.append(("hang", 91))
        for o in now:
            p = [parts[a] if isinstance(a, str) else a for a in o[1:]]
            M.apply_op(q, (o[0], *(p if o[0] != "fx" else [p[0], 0, 0])), chip)
            ops.append([n, *o])
        q.frame(17025)
        a = chip.frame() if chip else q.spk_out()
        log.append(a)
        if a:
            acts.append(((n + 1) * 17025 / M.PIT_HZ, a))
    return ops, log, acts


def data():
    bank, songs, snd, parts = K.load()
    return bank, snd, parts


if __name__ == "__main__":
    bank, snd, parts = data()
    b = lambda x: base64.b64encode(bytes(x)).decode()                   # noqa: E731
    out = dict(snd=b(snd), songs={k: b(v) for k, v in parts.items()})
    for arm in ("fm", "spk"):
        ops, log, acts = session(snd, parts, bank, arm)
        out[arm] = dict(ops=ops, log=log)
        if len(sys.argv) > 2:
            secs = 60
            y = M.render_fm([a for a in acts if a[0] < secs], secs)[0] if arm == "fm" else M.render_spk([a for a in acts if a[0] < secs], secs)
            M.write_wav(sys.argv[2] + "-" + arm + ".wav", y)
    json.dump(out, open(sys.argv[1], "w"))
