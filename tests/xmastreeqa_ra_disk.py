#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_ra_disk.py - qa1 fix round A: the two load-refusal cases rt did
not exercise, read ON THE GLASS (the dialog's widget labels and a capture).

  A. the FIRST scene from Welcome with its room on another disk: MartyPC
     os8088_xt_vga_144, B: (a 1.44 MB drive) = the 720 KB program disk (XMBASE: Kyiv and the
     colour trees). New Scene -> London (XMROOM1, on the rooms disk) ->
     Classic Fir: the insert-disk prompt; Cancel must leave a consistent,
     usable state (no half-loaded editor). Then Retry with the rooms disk in.
  B. a MEMORY refusal (qa1-02): desktop programs are opened from A: until the
     free heap is low enough that XMASTREE launches (it needs 140 KB) but the
     room and tree do not fit; the refusal's words on the glass must say
     memory, not disk.
"""
import json, os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose, goto_page  # noqa
from xmastreeqa_place import check, rep  # noqa
sys.path.insert(0, os.path.join(ROOT, "tests", "xmrt"))
from xmperf import heap  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-ra-disk.json")
tmp = tempfile.mkdtemp(prefix="qa1disk-", dir=os.path.expanduser("~/Repos/xmastree-logs"))


def glass(D):
    return dict(scr=D.scr(), dlg=D.dlg(), labels=[w["label"] for w in D.labels() if w["label"]][-14:],
                q=D.question(), msg=D.msg(), xp_err=D.word("_xp_err") if "_xp_err" in D.S else None)


def use_card(D, id_):
    D.wait(lambda: D.find(A_CARD) is not None, "cards", 60); D.drain()
    goto_page(D, (id_ - 1) // 8)
    scr = D.scr()
    D.click(A_CARD, (id_ - 1) % 8, settle=0.8)
    guest(D.m, 1)
    if D.scr() == scr and D.dlg() == D_NONE and D.find(A_CARD, (id_ - 1) % 8) is not None:
        D.click(A_CARD, (id_ - 1) % 8, settle=0.5)   # selected by the first click: the second uses it
    guest(D.m, 4)
    D.drain()


# ---------------- A: the first scene, its room on another disk ----------------
a = os.path.join(tmp, "xmastree720.img"); shutil.copy(os.path.join(ROOT, "build", "xmastree720.img"), a)
b = os.path.join(tmp, "xmastree720b.img"); shutil.copy(os.path.join(ROOT, "build", "xmastree720b.img"), b)
with session(apps=a, machine="os8088_xt_vga_144") as (ui, D):
    m = D.m
    D.wait_scr(S_WELCOME, "w"); D.drain()
    D.click(A_NEW, settle=1.5)
    use_card(D, 4)                                   # London
    st = glass(D); rep["A_after_space"] = st; print("A after space", st, flush=True)
    if D.scr() == S_TREE:
        use_card(D, 1)                               # Classic Fir
    D.wait(lambda: D.dlg() == D_DISK or D.scr() == S_EDIT, "the disk prompt", 120)
    st = glass(D); rep["A_prompt"] = st; print("A prompt", st, flush=True)
    check("A: the first scene with its room on another disk asks for that disk", st["dlg"] == D_DISK, st)
    D.mo.to(620, 470); guest(m, 1)
    D.shot("vga-ra-first-scene-disk-prompt", box=(0, 38, 640, 416), evidence=True)
    # Cancel
    cancel = [w for w in D.labels() if w["a"] == A_ANS and w["label"].lower().startswith("cancel")]
    if cancel:
        D.click(A_ANS, cancel[0]["n"], settle=2)
    else:
        D.key("Escape")
    guest(m, 3); D.drain()
    st = glass(D); sc = D.scene(); st["scene"] = {k: sc[k] for k in ("room", "tree", "n")}
    rep["A_after_cancel"] = st; print("A after cancel", st, flush=True)
    check("A: Cancel leaves no half-loaded editor (a selector or Welcome, no dialog)",
          st["dlg"] == D_NONE and st["scr"] in (S_WELCOME, S_SPACE, S_TREE), st)
    D.mo.to(620, 470); guest(m, 1)
    D.shot("vga-ra-first-scene-after-cancel", box=(0, 38, 640, 416), evidence=True)
    # still usable: Kyiv (on the program disk) + Classic Fir opens
    if D.scr() == S_WELCOME:
        D.click(A_NEW, settle=1.5)
    if D.scr() == S_TREE:
        D.click(A_BACK, settle=1.5)
    use_card(D, 1)
    if D.scr() == S_TREE:
        use_card(D, 1)
    D.wait_scr(S_EDIT, "Kyiv + Classic Fir from the program disk", 180); D.drain(180)
    sc = D.scene()
    check("A: after the Cancel, Kyiv + Classic Fir (program disk) opens normally", (sc["room"], sc["tree"], sc["n"]) == (1, 1, 0),
          {k: sc[k] for k in ("room", "tree", "n")})
    # and Retry: Change Space -> London, rooms disk in, Retry
    D.ui.menu_pick("Decorate", "Change Space...")
    use_card(D, 4)
    D.wait(lambda: D.dlg() == D_DISK or D.scr() == S_EDIT, "the disk prompt (2)", 120)
    if D.dlg() == D_DISK:
        m.mount(1, b); guest(m, 3)
        rt = [w for w in D.labels() if w["a"] in (A_ANS, A_RETRY) and w["label"].lower().startswith("retry")]
        if rt:
            D.click(rt[0]["a"], rt[0]["n"], settle=2)
        D.wait_scr(S_EDIT, "London after Retry", 180); D.drain(180)
    guest(m, 3); D.drain()
    # the room came off the rooms disk; the tree's parts live on the program
    # disk, so a one-drive user is asked for that one back - give it, Retry
    rep["A_second_prompt"] = glass(D) if D.dlg() == D_DISK else None
    if D.dlg() == D_DISK:
        print("A second prompt", rep["A_second_prompt"], flush=True)
        D.shot("vga-ra-first-scene-second-prompt", box=(0, 38, 640, 416), evidence=True)
        m.mount(1, a); guest(m, 3)
        rt = [w for w in D.labels() if w["a"] in (A_ANS, A_RETRY) and w["label"].lower().startswith("retry")]
        D.click(rt[0]["a"], rt[0]["n"], settle=2)
        guest(m, 5); D.drain(180)
    st = glass(D); rep["A_after_retry"] = st; print("A after retry", st, flush=True)
    D.shot("vga-ra-after-retry", box=(0, 38, 640, 416), evidence=False)
    sc = D.scene()
    check("A: Retry with the rooms disk in loads London", sc["room"] == 4 and D.dlg() == D_NONE, {k: sc[k] for k in ("room", "tree", "n")})

if os.environ.get("QA1_ONLY_A"):
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    print("%d checks, %d failed" % (len(rep["checks"]), len([c for c in rep["checks"] if not c[1]])))
    sys.exit(0)
# ---------------- B: a memory refusal on the glass ----------------
with session(launch=False) as (ui, D):
    m = D.m
    def free_kb():
        h = heap(ui)
        return round(sum(p for _, p in h.runs(drop_purgeable=True)) / 64.0, 1)
    rep["B_free_start"] = free_kb()
    print("free at start", rep["B_free_start"], flush=True)
    dB = ui.window("Disk")                      # session() opened B: already
    dA = ui.open_drive("A")
    opened = []
    try:
        ui.open("APPS", win=dA)
    except Exception as e:
        opened.append(("APPS", "failed: %s" % str(e)[:120]))
    for name in ("BROWSER.O88", "DOS.O88", "VIDEO.O88", "REDLINE.O88", "PAINT.O88", "NOTEPAD.O88", "TELNET.O88"):
        if free_kb() < 310:
            break
        try:
            ui.raise_window(dA)
            ui.open(name, win=dA)
            guest(m, 3)
            opened.append((name, free_kb()))
        except Exception as e:
            opened.append((name, "failed: %s" % str(e)[:160]))
        print("opened", opened[-1], flush=True)
    rep["B_opened"] = opened
    rep["B_free_before_launch"] = free_kb()
    # the B: Disk window, XMASTREE
    ui.raise_window(dB)
    try:
        D.win = ui.open("XMASTREE.O88", win=dB)
    except Exception as e:
        rep["B_launch"] = "refused: %s" % str(e)[:200]
        D.shot("vga-ra-memory-launch-refused", box=(0, 0, 640, 480), evidence=True)
        print("launch refused", rep["B_launch"], flush=True)
    else:
        D.wait_scr(S_WELCOME, "w", 60); D.drain()
        rep["B_free_at_welcome"] = free_kb()
        D.click(A_NEW, settle=1.5)
        use_card(D, 4)
        if D.scr() == S_TREE:
            use_card(D, 1)
        D.wait(lambda: D.dlg() in (D_DISK, D_ASK) or D.scr() == S_EDIT, "a refusal or the editor", 120)
        guest(m, 2); D.drain()
        st = glass(D); rep["B_result"] = st; print("B result", st, flush=True)
        D.mo.to(620, 470); guest(m, 1)
        D.shot("vga-ra-memory-refusal", box=(0, 38, 640, 416), evidence=True)
        words = " ".join(st["labels"] + st["q"]).lower()
        if st["scr"] == S_EDIT and st["dlg"] == D_NONE:
            check("B: the hog left too much memory - no refusal happened (inconclusive)", False, st)
        else:
            check("qa1-02: the memory refusal says memory", "memory" in words, st)
            check("qa1-02: ...and is not an insert-disk prompt", "insert" not in words and "disk" not in " ".join(st["labels"][:2]).lower(), st)
json.dump(rep, open(OUT, "w"), indent=1, default=str)
fails = [c for c in rep["checks"] if not c[1]]
print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
for f in fails:
    print("FAILED", f)
