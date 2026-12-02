#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_hddcopy.py - qa3 (round A): the hard-disk install done with the
Disk window itself, as docs/XMASTREE-GUIDE.md "Installing on a hard disk" and
HELP.TXT "HARD DISK" say.

    python3 docs/xmastree/qa-probes/xmastreeqa_hddcopy.py

MartyPC os8088_xt_hdd (XT-IDE, CGA 640x200). C: is an os8088 hard disk with
\\SYSTEM\\APPDATA and nothing else of the game. The 360 KB set goes through
B: one disk at a time. In the Disk window: C: > File > New Folder... XMASTREE;
then for each disk: B: window, Ctrl+A, Edit > Copy; the C:\\XMASTREE window,
Edit > Paste; "Replace XMDISK.TXT?" (and any other repeat) answered A (all).
Then XMASTREE.O88 is opened from C:\\XMASTREE, a scene in room 12 with tree 3
(both from XMMONO on CGA) starts with no prompt, and is saved to slot 1.
After the machine quits the VHD is read on the host: every file of the set
in C:\\XMASTREE byte-identical to build/, and the save in C:\\SYSTEM\\APPDATA.
"""
import os
import subprocess
import sys
import tempfile
import time
import traceback

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD, ROOT,  # noqa: E402
                            S_WELCOME, S_SPACE, S_TREE, S_EDIT, D_NONE, D_ASK, D_DISK, D_SAVE, A, quit_app)
from os88flush import vhd_volume, Volume  # noqa: E402

OUT = os.path.join(CAP, "hddcopy")
SET = ["xmastree360.img", "xmastree360b.img", "xmastree360c.img", "xmastree360d.img"]


def build_vhd():
    with tempfile.TemporaryDirectory() as tmp:
        img = os.path.join(tmp, "c.img")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools/os88disk.py"), "-o", img, "--hdd",
                        "--geometry", "615/4/26", "--mbr", os.path.join(BUILD, "mbr.bin"),
                        "--boot", os.path.join(BUILD, "boothd.bin"), "--kernel", os.path.join(BUILD, "kernel.sys"),
                        "--folder", "SYSTEM/APPDATA"], check=True, stdout=subprocess.DEVNULL)
        vhd = os.path.join(OUT, "c.vhd")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools/os88hdd.py"), "--wrap", img, "--out", vhd],
                       check=True, stdout=subprocess.DEVNULL)
    return vhd


def busy(m):
    return m.read(m.sym("fcp_busy"), 1)[0]


def paste_wait(m, ui, log, secs=900):
    """until the paste is over; a stall with the engine busy is the Replace
    question: answer A (all)"""
    t = 0.0
    quiet = 0.0
    last = None
    answered = 0
    while t < secs:
        if not busy(m):
            return answered
        d = m.disk()
        sig = (d.get("reads"), d.get("writes")) if isinstance(d, dict) else None
        if sig == last:
            quiet += 2
        else:
            quiet = 0
        last = sig
        if quiet >= 8:
            log.append("stall with fcp_busy: answered A (replace all)")
            ui.press("KeyA")
            answered += 1
            quiet = 0
        guest(m, 2)
        t += 2
    raise SystemExit("the paste did not finish in %d guest s" % secs)


def main():
    os.makedirs(OUT, exist_ok=True)
    vhd = build_vhd()
    disks = [copy_img(os.path.join(BUILD, d), "hddcopy-" + d[:-4]) for d in SET]
    res = {"log": [], "pastes": []}
    log = res["log"]
    syms = symbols()
    t0 = time.time()
    try:
        with os88ui.boot(os.path.join(BUILD, "os8088-360.img"), apps=disks[0], machine="os8088_xt_hdd",
                         quick=True, extra=["--mount", "hd:0:" + vhd]) as ui:
            m = ui.m
            try:
                wc = ui.open_drive("C")
                ui.menu_pick("File", "New Folder...")
                ui.type("XMASTREE")
                ui.press("Enter")
                guest(m, 4)
                log.append("made C:\\XMASTREE")
                wc = ui.open("XMASTREE")
                for i, d in enumerate(disks):
                    if i:
                        m.mount(1, d)
                        guest(m, 3)
                    wb = ui.open_drive("B")
                    ui.raise_window(wb)
                    guest(m, 2)
                    m.ctrl("KeyA")
                    guest(m, 2)
                    ui.menu_pick("Edit", "Copy")
                    guest(m, 2)
                    ui.raise_window(wc)
                    guest(m, 2)
                    m.disk(reset=True)
                    g0 = m.status()["cycles"]
                    ui.menu_pick("Edit", "Paste")
                    n = paste_wait(m, ui, log)
                    err = m.read(m.sym("fcp_err"), 1)[0]
                    secs = (m.status()["cycles"] - g0) / 4772727.0
                    res["pastes"].append({"disk": SET[i], "fcp_err": err, "replace_answers": n,
                                          "guest_s": round(secs, 1)})
                    print("pasted %s: fcp_err %d, %d replace answers, %.0f guest s" % (SET[i], err, n, secs),
                          flush=True)
                    ui.settle(limit=60)
                    q0 = QA(ui, wc, syms, Mouse(marty=m), [])
                    q0.shot(os.path.join(OUT, "paste-%d.png" % (i + 1)))
                    # the B: window goes, so the next disk's listing is fresh
                    try:
                        ui.close(wb)
                    except Exception as e:
                        log.append("close B: %s" % e)
                # play from C:\XMASTREE
                m.mount(1, disks[0])            # any disk; the game must not need it
                win = ui.path("C:/XMASTREE/XMASTREE.O88", limit=300)
                q = QA(ui, win, syms, Mouse(marty=m), [])
                q.wait_scr(S_WELCOME, "Welcome", 180)
                M.until(m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
                m.disk(reset=True)
                q.click(A["NEW"])
                q.wait_scr(S_SPACE, "space selector")
                q.pick(12)
                q.wait_scr(S_TREE, "tree selector")
                q.pick(3)
                q.settle_dlg(240)
                guest(m, 4)
                st = q.note("new scene from C:")
                fdc = m.disk()
                q.shot(os.path.join(OUT, "editor.png"))
                res["scene"] = {"pass": st["scr"] == S_EDIT and st["dlg"] == D_NONE and st["room"] == 12 and
                                st["tree"] == 3 and (fdc.get("reads", 0) if isinstance(fdc, dict) else 0) == 0,
                                "why": "%r; floppy fdc %s" % ({k: st[k] for k in ("scr", "dlg", "room", "tree",
                                                                                 "dq", "msg")}, fdc)}
                q.press("F2")
                q.wait_dlg(D_SAVE, "Save", 40)
                q.click(A["SLOT"], 0, settle=1)
                q.click(A["OK"], settle=3)
                for _ in range(40):
                    if q.word("_xu_dlg") != D_SAVE and q.w("_xt_saved_rev") == q.w("_xt_rev"):
                        break
                    if q.word("_xu_dlg") in (D_ASK, D_DISK):
                        break
                    guest(m, 1)
                guest(m, 4)
                st = q.note("saved")
                q.shot(os.path.join(OUT, "saved.png"))
                res["save"] = {"msg": st["msg"], "dlg": st["dlg"], "dq": st["dq"], "saved": st["saved"] == st["rev"]}
                quit_app(q, ui)
            except BaseException as e:
                res["error"] = traceback.format_exc()
                print(res["error"], flush=True)
                try:
                    M.write_png_rgb(os.path.join(OUT, "zz-error.png"), *m.fbuf())
                except Exception:
                    pass
    finally:
        res["host_s"] = round(time.time() - t0)
        dump(os.path.join(OUT, "report.json"), res)
    vol = vhd_volume(vhd)
    files = {e.path: e for e in vol.walk() if not e.is_dir}
    want = {}
    for d in SET:
        v = Volume(open(os.path.join(BUILD, d), "rb").read(), d)
        for e in v.walk():
            if not e.is_dir and "/" not in e.path:
                want[e.path] = v.read(e.path)
    got = {}
    for name, data in want.items():
        p = "XMASTREE/" + name
        got[name] = "missing" if p not in files else ("same" if vol.read(p) == data else "DIFFERENT")
    res["c_xmastree"] = got
    res["c_appdata"] = sorted(p for p in files if p.startswith("SYSTEM/APPDATA"))
    res["c_xmastree_extra"] = sorted(p for p in files if p.startswith("XMASTREE/") and p[9:] not in want)
    dump(os.path.join(OUT, "report.json"), res)
    print("pastes", res["pastes"])
    print("C:\\XMASTREE vs the set:", got)
    print("extra in C:\\XMASTREE:", res["c_xmastree_extra"])
    print("C:\\SYSTEM\\APPDATA:", res["c_appdata"])
    print("scene", res.get("scene"))
    print("save", res.get("save"))
    print("error", (res.get("error") or "")[-600:])


if __name__ == "__main__":
    main()
