#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. qa1 exploration: boot, launch from the installed disk, Welcome -> editor; dump."""
import json, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa1_lib import *

t0 = time.time()
with session() as (ui, D):
    print("launched", time.time() - t0)
    D.wait_scr(S_WELCOME, "welcome")
    guest(D.m, 3)
    for wd in D.labels():
        print(wd)
    D.shot("explore-welcome")
    print("lr", [D.words("_xt_lr", 4, i * 4) for i in range(5)])
    D.to_editor(1, 1)
    D.drain(120)
    print("editor", time.time() - t0)
    print(json.dumps(D.scene()))
    for wd in D.labels():
        print(wd)
    D.shot("explore-editor")
    print("done", time.time() - t0)
