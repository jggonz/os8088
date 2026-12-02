#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_hdd.py - qa3: XMASTREE installed on a hard disk by copying.

    python3 docs/xmastree/qa-probes/xmastreeqa_hdd.py [--variant guide|root|none ...]

The guide (docs/XMASTREE-GUIDE.md, "Installing on a hard disk") and HELP.TXT:
copy every file of every disk into a folder XMASTREE, double-click
XMASTREE.O88 there, and - to save - make SYSTEM in XMASTREE and APPDATA in
it. The C: volume is built on the host with the RESULT of that copy (the
files of the 1.44 MB set in C:\\XMASTREE: os88ui has no Disk-window copy verb,
so the copy itself is NOT exercised here), then MartyPC's XT with an XT-IDE
disk (os8088_xt_hdd, CGA 640x200: the black-and-white set) boots the system
floppy, opens C:\\XMASTREE\\XMASTREE.O88, starts a scene in a room from
XMROOM1/XMMONO with no prompt, changes to a room on the second page, and
saves to slot 1. The VHD is read back on the host after the machine quits.

  guide  C:\\XMASTREE\\SYSTEM\\APPDATA made as the guide says; no C:\\SYSTEM
  root   C:\\SYSTEM\\APPDATA (an installed os8088 hard disk), nothing in XMASTREE
  none   neither: the guide says play but no save
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import traceback

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, dump, CAP, BUILD, ROOT,  # noqa: E402
                            S_EDIT, S_WELCOME, S_SPACE, D_NONE, D_ASK, D_DISK, D_SAVE, A)
from os88flush import vhd_volume  # noqa: E402

FILES = [os.path.join(BUILD, "xmastree.o88"), os.path.join(ROOT, "apps/xmastree/HELP.TXT")] + \
    [os.path.join(BUILD, "xmastree", f) for f in ("XMBASE.XPK", "XMROOM1.XPK", "XMROOM2.XPK", "XMMONO.XPK",
                                                   "XMCGA.XPK", "XMSTART.XPK")] + \
    [os.path.join(BUILD, "xmascga.o88")]
OUT = os.path.join(CAP, "hdd")


def build_vhd(variant, tmp):
    img = os.path.join(tmp, variant + ".img")
    cmd = [sys.executable, os.path.join(ROOT, "tools/os88disk.py"), "-o", img, "--hdd",
           "--geometry", "615/4/26", "--mbr", os.path.join(BUILD, "mbr.bin"),
           "--boot", os.path.join(BUILD, "boothd.bin"), "--kernel", os.path.join(BUILD, "kernel.sys")]
    cmd += ["XMASTREE:" + f for f in FILES]
    if variant == "guide":
        cmd += ["--folder", "XMASTREE/SYSTEM/APPDATA"]
    elif variant == "root":
        cmd += ["--folder", "SYSTEM/APPDATA"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    vhd = os.path.join(OUT, variant + ".vhd")
    subprocess.run([sys.executable, os.path.join(ROOT, "tools/os88hdd.py"), "--wrap", img, "--out", vhd],
                   check=True, stdout=subprocess.DEVNULL)
    return vhd


def run(variant, syms):
    res = {"variant": variant}
    log = []
    with tempfile.TemporaryDirectory() as tmp:
        vhd = build_vhd(variant, tmp)
    before = sorted(e.path for e in vhd_volume(vhd).walk())
    res["c_before"] = before
    try:
        with os88ui.boot(os.path.join(BUILD, "os8088-360.img"), machine="os8088_xt_hdd", quick=True,
                         extra=["--mount", "hd:0:" + vhd]) as ui:
            ui.open_drive("C")
            win = ui.path("C:/XMASTREE/XMASTREE.O88", limit=300)
            q = QA(ui, win, syms, Mouse(marty=ui.m), log)
            try:
                q.wait_scr(S_WELCOME, "Welcome", 180)
                M.until(ui.m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
                q.shot(os.path.join(OUT, variant + "-welcome.png"))
                q.click(A["NEW"])
                q.wait_scr(S_SPACE, "space selector")
                q.pick(2)
                q.wait_scr(2, "tree selector")
                q.pick(3)
                q.settle_dlg(200)
                st = q.note("new scene Lviv + tree 3")
                q.shot(os.path.join(OUT, variant + "-editor.png"))
                res["load_no_prompt"] = {"pass": st["scr"] == S_EDIT and st["dlg"] == D_NONE and st["room"] == 2
                                         and st["base_room"] == 2 and st["tree_id"] == 3, "why": "%r" % st}
                q.menu("Decorate", "Change Space...")
                q.wait_scr(S_SPACE, "space selector")
                q.pick(12)
                for _ in range(90):
                    if q.word("_xu_dlg") == D_ASK:
                        q.answer(0, settle=2)
                    if q.word("_xu_scr") == S_EDIT and q.w("_xt_loading") == 0 and q.w("_xu_pend") == 0:
                        break
                    guest(ui.m, 1)
                guest(ui.m, 6)
                st = q.note("changed to room 12")
                res["room12_no_prompt"] = {"pass": st["room"] == 12 and st["base_room"] == 12 and st["dlg"] == D_NONE,
                                           "why": "room %d base %d dlg %d %r" % (st["room"], st["base_room"],
                                                                                st["dlg"], st["dq"])}
                q.press("F2")
                q.wait_dlg(D_SAVE, "Save", 40)
                guest(ui.m, 2)
                q.click(A["SLOT"], 0, settle=1)
                q.click(A["OK"], settle=3)
                for _ in range(30):
                    if q.word("_xu_dlg") != D_SAVE:
                        break
                    guest(ui.m, 1)
                guest(ui.m, 8)
                st = q.note("after Save")
                q.shot(os.path.join(OUT, variant + "-save.png"), q.dlg_rect() if st["dlg"] else None)
                res["save_result"] = {"msg": st["msg"], "dlg": st["dlg"], "dq": st["dq"],
                                      "saved": st["saved"] == st["rev"]}
                if st["dlg"]:
                    q.answer(0, settle=2)
                # quit (Don't save) so the VHD is settled
                from xmastreeqa_lib import quit_app
                quit_app(q, ui)
            except BaseException as e:
                res["error"] = repr(e)
                res["traceback"] = traceback.format_exc()
                print(traceback.format_exc(), flush=True)
                try:
                    q.shot(os.path.join(OUT, variant + "-zz-error.png"))
                    q.note("at the error")
                except Exception:
                    pass
    finally:
        pass
    after = sorted(e.path for e in vhd_volume(vhd).walk())
    res["c_after_new"] = sorted(set(after) - set(before))
    res["log"] = log
    print("%s: save %r; new on C: %s" % (variant, res.get("save_result"), res["c_after_new"]), flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", action="append", choices=("guide", "root", "none"))
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    syms = symbols()
    allr = []
    for v in a.variant or ("guide", "root"):
        allr.append(run(v, syms))
        dump(os.path.join(OUT, "report.json"), allr)
    for r in allr:
        print(r["variant"], {k: r.get(k) for k in ("load_no_prompt", "room12_no_prompt", "save_result",
                                                   "c_after_new", "error")})


if __name__ == "__main__":
    main()
