#!/usr/bin/env python3
"""What the page's models and words are held to, straight from the sources: a game a table as the PYTHON model plays it (the
key byte, the snapshot and the events of every step), and the words, the event map and the bank as the game's own tools
have them now.   traces.py event-horizon|640k OUT.json"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
from pagelib import PLAN, SIM  # noqa: E402


def eh():
    sys.path.insert(0, SIM)
    import make_trace
    S, keys, snaps, events = make_trace.record(24000)
    r = make_trace.record_rattle()
    runs = [dict(name="a game", K=S.K, keys=keys, snaps=snaps, events=events), dict(name=r["name"], K=r["K"], keys=r["inputs"], snaps=r["snapshots"], events=r["events"])]
    spec = importlib.util.spec_from_file_location("data_eh", os.path.join(HERE, "tables", "event-horizon", "data.py"))
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
    *_, music, _sim, game = d.modules()
    tune, sound = d.music(music)
    import ffhelp
    return dict(runs=runs, now=dict(words=d.words(game), sound=sound, music=tune, help=ffhelp.page_data(), TAB=_sim.tables(), K=_sim.build_constants(140)))


def k640():
    sys.path.insert(0, os.path.join(PLAN, "k640"))
    import ktrace
    runs = []
    for n, seed, rate in ((14000, 8, 140), (5000, 382, 120), (5000, 8, 100)):
        S, keys, snaps, events, _kinds = ktrace.record(n, seed, rate)
        runs.append(dict(name="%d steps a second" % rate, rate=rate, K=S.K, keys=keys, snaps=snaps, events=events))
    sys.path.insert(0, os.path.join(PLAN, "k640", "music"))
    import base64
    import kmusic
    bank, _songs, snd, parts = kmusic.load()
    b = lambda x: base64.b64encode(bytes(x)).decode()                   # noqa: E731
    return dict(runs=runs, now=dict(map={r[0]: [r[2], r[3]] for r in kmusic.load_map(bank)}, sfx=list(bank.sfx), music=dict(snd=b(snd), songs={k: b(v) for k, v in parts.items()})))


if __name__ == "__main__":
    json.dump({"event-horizon": eh, "640k": k640}[sys.argv[1]](), open(sys.argv[2], "w"))
