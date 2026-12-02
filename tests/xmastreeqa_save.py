#!/usr/bin/env python3
"""xmastreeqa_save.py - qa1: save several named scenes, overwrite, load, the
unsaved-changes prompts, then export the guest-written disk and COLD REBOOT
from it (US-10), on the 640 KB VGA XT with the installed 1.44 MB disk.

Session A writes:
  slot 1 "London Fire"  London + Classic Fir, ornaments, topper, gift, wreath, fire on, lights steady
  slot 2 "Pine Snow"    London + Little Pine (tree changed, decorations removed), snow on, twinkle
  slot 3 "Kyiv Bare"    Kyiv (room changed, start bare) + Little Pine, a cat and a rug
  slot 4 "Spare"        slot 3's scene plus a gift - then REPLACED (confirmation) by itself plus one more
and exercises the unsaved prompts (Load / New / Quit / window close: Cancel
each time), Load of slot 1 (Don't save), settings (quality High). It quits
and exports B: (Flush). Session B boots the exported disk cold (no boot
cache), checks Continue and the Load list, loads each slot in its own
instance and compares the scene with what session A saved, field by field,
and that the setting survived.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xmastreeqa_lib import *  # noqa
from xmastreeqa_tour import choose  # noqa
from xmastreeqa_place import place, check, rep  # noqa
from xmastreeqa_edit import ask, answer, change  # noqa
from xmastreeqa_fx import set_quality  # noqa
from os88flush import Flush, Volume  # noqa

OUT = os.path.expanduser("~/Repos/xmastree-logs/qa1-save.json")
EXPORT = os.path.expanduser("~/Repos/xmastree-logs/qa1-export")


def snap(D):
    sc = D.scene()
    return dict(room=sc["room"], tree=sc["tree"], anchor=sc["anchor"], fx=sc["fx"], name=sc["name"],
                items=sorted((i["def_"], i["var"], i["x"], i["y"], i["attach"], i["seq"]) for i in sc["items"]))


def save(D, slot, name, expect_replace=False, replace_answer="Replace"):
    D.drain(180)
    D.click(A_SAVE)
    try:
        D.wait_dlg(D_SAVE, "the Save dialog", 20)
    except Exception:                   # a click lost to a busy guest: the key instead
        D.chord("ControlLeft", "KeyS")
        D.wait_dlg(D_SAVE, "the Save dialog (Ctrl+S)", 60)
    D.drain()
    trace = [("open", D.dlg(), D.focus())]
    D.click(A_SLOT, slot - 1)
    D.drain()
    trace.append(("slot", D.dlg(), D.focus(), D.word("_xu_dslot") if "_xu_dslot" in D.S else None))
    # clear the name field and type ours, one key at a time, each shown in
    # the field before the next: with snow at High a key takes seconds on the
    # XT (qa1-14) and a faster typist loses keys (the kernel's queue drains
    # the BIOS ring at once; the package's side is what falls behind)
    def nm():
        return bytes(D.b("_xu_name", 16)).split(b"\0")[0]

    def one(fn, want):
        fn()
        try:
            M.until(D.m, lambda _: nm() == want, "the key shown", guest=30)
        except Exception:
            trace.append(("key not shown in 30 s", want, nm()))
    cur = nm()
    c0 = int(D.m.status()["cycles"])
    for i in range(len(cur)):
        one(lambda: D.m.key("Backspace"), cur[:len(cur) - i - 1])
    for i, ch in enumerate(name):
        one(lambda: D.m.type_text(ch), name[:i + 1].encode())
    trace.append(("typing took s", round((int(D.m.status()["cycles"]) - c0) / M.GUEST_HZ, 1), len(cur) + len(name)))
    D.drain()
    # the guest takes the typed keys at its own pace (fire + snow at High on
    # the XT is slow to read the keyboard): wait until the field shows them
    c0 = int(D.m.status()["cycles"])
    want = name.encode()
    try:
        M.until(D.m, lambda _: bytes(D.b("_xu_name", 16)).split(b"\0")[0] == want, "the name typed", guest=60)
    except Exception:
        pass
    trace.append(("caught up s", round((int(D.m.status()["cycles"]) - c0) / M.GUEST_HZ, 2)))
    trace.append(("typed", D.dlg(), D.b("_xu_name", 16)))
    rep.setdefault("save_trace", []).append(trace)
    print("SAVE TRACE", trace, flush=True)
    if D.dlg() != D_SAVE:
        D.shot("save-lost-%d" % slot, box=(0, 38, 640, 416))
    rep.setdefault("typed", []).append((name, D.b("_xu_name", 16) if "_xu_name" in D.S else None))
    field = D.find(A_FIELD)
    D.click(A_OK, settle=2)
    if expect_replace:
        q, ans = ask(D)
        rep.setdefault("replace_q", []).append([q, ans])
        D.shot("vga-replace-confirm", box=(0, 38, 640, 416), evidence=True)
        answer(D, replace_answer)
        if replace_answer.lower().startswith("cancel"):
            return None
    M.until(D.m, lambda _: D.dlg() == D_NONE and D.idle(), "the save to finish", guest=120)
    sc = D.scene()
    check("saved %r to slot %d: clean, named" % (name, slot), sc["rev"] == sc["saved"] and sc["name"] == name,
          (sc["rev"], sc["saved"], sc["name"], D.msg()))
    return snap(D)


def unsaved(D, how, label):
    """cause a prompt, answer Cancel, confirm nothing happened"""
    before = snap(D)
    how()
    try:
        q, ans = ask(D)
    except Exception as e:
        check("%s on a changed scene asks first" % label, False, e)
        return
    rep.setdefault("unsaved_q", {})[label] = [q, ans]
    check("%s on a changed scene asks first" % label, True, q)
    answer(D, "Cancel")
    D.drain()
    check("%s > Cancel keeps editing, nothing lost" % label, D.scr() == S_EDIT and snap(D) == before and
          "Christmas Tree Decorator" in D.ui.titles(), D.scr())


def session_a():
    saved = {}
    with session() as (ui, D):
        m = D.m
        D.wait_scr(S_WELCOME, "welcome")
        D.drain()
        D.click(A_NEW, settle=1.5)
        choose(D, 4, S_TREE)
        choose(D, 1, S_EDIT)
        D.drain(180)
        tx, ty = D.tree_xy()
        tm = D.tree_meta()
        gw, gh, cells = D.canopy()
        mid = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 2))
        place(D, 1, tx + mid[0][0] * 4 + 2, ty + mid[0][1] * 4 + 1, var=3)
        place(D, 6, tx + mid[30][0] * 4 + 2, ty + mid[30][1] * 4 + 1)
        place(D, 10, tx + tm["tops"][0][0], ty + tm["tops"][0][1] + 2)
        grid = D.surface()
        fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(34, 41) for cx in range(36, 54) if grid[cy][cx] == 2]
        wl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(4, 14) for cx in range(30, 52) if grid[cy][cx] == 1]
        place(D, 22, *fl[0], var=4)
        place(D, 25, *wl[len(wl) // 2])
        D.key("Escape")
        D.click(A_TAB, 1)
        D.click(A_FIRE)
        D.click(A_TAB, 2)
        D.click(A_LIGHTS, 1)
        q = set_quality(D, 3)                          # a setting to survive the reboot
        check("quality set to High", q == 3, q)
        check("the scene is marked unsaved", D.scene()["rev"] != D.scene()["saved"])
        st = [w["label"] for w in D.labels() if w["kind"] == "TEXTBAR"]
        rep["unsaved_status"] = st
        check("the status bar says it is not saved", any("not saved" in s.lower() or "unsaved" in s.lower() for s in st), st)
        saved[1] = save(D, 1, "London Fire")
        D.shot("vga-saved-status", box=(0, 438, 640, 16), zoom=2, evidence=True)
        # slot 2: the tree changes, decorations removed
        change(D, "Tree", 7)
        guest(m, 3)
        if D.dlg() == D_ASK:
            answer(D, "Remove")
        D.wait_scr(S_EDIT, "editor", 120)
        D.drain(180)
        D.click(A_TAB, 1)
        D.click(A_FIRE)                                # fire off
        D.click(A_SNOW)
        D.click(A_TAB, 2)
        D.click(A_LIGHTS, 2)
        tx, ty = D.tree_xy()
        gw, gh, cells = D.canopy()
        c = sorted(cells, key=lambda c: abs(c[0] - gw / 2) + abs(c[1] - gh / 2))
        place(D, 2, tx + c[0][0] * 4 + 2, ty + c[0][1] * 4 + 1)
        place(D, 15, tx + 40, ty + 50)
        D.key("Escape")
        saved[2] = save(D, 2, "Pine Snow")
        # slot 3: the room changes, start bare
        change(D, "Space", 0)
        guest(m, 3)
        if D.dlg() == D_ASK:
            answer(D, "Start bare")
        D.wait_scr(S_EDIT, "editor", 120)
        D.drain(180)
        grid = D.surface()
        fl = [(cx * 8 + 4, cy * 8 + 4) for cy in range(34, 41) for cx in range(2, 54)
              if grid[cy][cx] == 2 and not (D.tree_xy()[0] - 30 < cx * 8 < D.tree_xy()[0] + 120)]
        place(D, 24, *fl[0], var=1)
        place(D, 31, *fl[len(fl) // 2])
        D.key("Escape")
        saved[3] = save(D, 3, "Kyiv Bare")
        place(D, 20, *fl[-1])
        D.key("Escape")
        saved[4] = save(D, 4, "Spare")
        place(D, 21, *fl[len(fl) // 3])
        D.key("Escape")
        # overwrite: slot 3 is used and not current -> confirmation; Cancel, then slot 4 again and Replace
        r = save(D, 3, "Kyiv Bare", expect_replace=True, replace_answer="Cancel")
        if D.dlg() == D_SAVE:
            D.click(A_CANCEL)
            D.wait_dlg(D_NONE, "save dialog closed")
        check("Replace > Cancel left slot 3 alone and the scene unsaved",
              D.scene()["rev"] != D.scene()["saved"], (D.scene()["rev"], D.scene()["saved"]))
        saved[4] = save(D, 4, "Spare v2")             # current slot: no question expected
        place(D, 23, *fl[len(fl) // 4])
        D.key("Escape")
        # unsaved prompts, Cancel each time
        unsaved(D, lambda: D.ui.menu_pick("File", "Load Scene..."), "File > Load")
        unsaved(D, lambda: D.ui.menu_pick("File", "New Scene..."), "File > New Scene")
        unsaved(D, lambda: D.chord("ControlLeft", "KeyQ"), "Ctrl+Q")
        def closebox():
            import os88geom as geom
            w = D.ui.window("Christmas Tree Decorator")
            x, y = geom.close_xy(w.x, w.y, w.w, m, D.ui.sym)
            D.mo.to(x, y)
            guest(m, 0.3)
            D.mo.click(x, y)
            guest(m, 1)
        try:
            unsaved(D, closebox, "the window's close box")
        except Exception as e:
            check("the window's close box on a changed scene asks first", False, e)
        # Load slot 1, Don't save
        D.ui.menu_pick("File", "Load Scene...")
        ask(D)
        answer(D, "Don't")
        D.wait_dlg(D_LOAD, "the Load dialog")
        D.drain()
        D.shot("vga-load", box=(0, 38, 640, 416), evidence=True)
        rep["load_slots"] = [(w["n"], w["f"]) for w in D.labels() if w["a"] == A_SLOT]
        D.click(A_SLOT, 0)
        D.click(A_OK, settle=2)
        guest(m, 3)
        if D.dlg() in (D_DISK, D_ASK):
            rep["load1_refusal"] = [D.question(), D.msg()]
            D.shot("load1-refusal", box=(0, 38, 640, 416))
            check("Load slot 1 (London/Classic Fir from Kyiv/Little Pine) in the same instance", False, D.question())
            D.key("Escape")
        else:
            D.wait_scr(S_EDIT, "editor", 120)
            D.drain(180)
            check("Load slot 1 restores 'London Fire' exactly", snap(D) == saved[1], (snap(D), saved[1]))
        # quit (clean now, or Don't save) and export
        D.chord("ControlLeft", "KeyQ")
        guest(m, 2)
        if D.dlg() == D_ASK:
            answer(D, "Don't")
        M.until(m, lambda _: "Christmas Tree Decorator" not in ui.titles(), "the window to close", guest=60)
        os.makedirs(EXPORT, exist_ok=True)
        path = os.path.join(EXPORT, "apps-after-save.img")
        Flush(marty=m).save(1, path)
        sysp = os.path.join(EXPORT, "system-after-save.img")
        Flush(marty=m).save(0, sysp)
    return saved, path, sysp


def host_read(path):
    """the exported disk's slot files, decoded by an independent reader (XMASTREE-SPEC 10.2)"""
    vol = Volume(open(path, "rb").read(), "exported apps disk")
    out = {}
    names = [e.path for e in vol.walk()]
    rep["exported_files"] = [n for n in names if "APPDATA" in n.upper()]
    for slot in range(1, 5):
        best = None
        for ab in "AB":
            p = "SYSTEM/APPDATA/XMAS%d%s.XMS" % (slot, ab)
            if p not in names:
                continue
            raw = vol.read(p)
            if raw[:4] != b"XMS1":
                continue
            ver, ln, gen = struct.unpack_from("<HHH", raw, 4)
            a = b = 0
            for byte in raw[:ln - 2]:
                a = (a + byte) % 255
                b = (b + a) % 255
            ok = struct.unpack_from("<H", raw, ln - 2)[0] == (b << 8 | a)
            room, tree, anchor, fx = raw[10:14]
            name = raw[14:30].split(b"\0")[0].decode("latin-1")
            count = raw[30]
            items = sorted(struct.unpack_from("<BBhhBB", raw, 32 + 8 * i) for i in range(count))
            rec = dict(file=p, gen=gen, ok=ok, room=room, tree=tree, anchor=anchor, fx=fx, name=name, items=items)
            if ok and (best is None or ((gen - best["gen"]) & 0xFFFF) < 0x8000):
                best = rec
        out[slot] = best
    return out


def session_b(saved, path, sysp, slots=(1, 2, 3, 4)):
    prev = os.environ.get("OS88_BOOTCACHE")
    os.environ["OS88_BOOTCACHE"] = "0"
    try:
        for slot in slots:
            with session(apps=path, system=sysp) as (ui, D):
                m = D.m
                D.wait_scr(S_WELCOME, "welcome")
                D.drain()
                if slot == 1:
                    cont = D.find(A_CONT)
                    check("after the cold reboot Continue is enabled", cont and not cont["f"] & F_DIS, cont)
                    check("the quality setting survived the reboot (High)", D.word("_xt_quality") == 3, D.word("_xt_quality"))
                D.click(A_LOAD)
                D.wait_dlg(D_LOAD, "Load")
                D.drain()
                if slot == 1:
                    D.shot("vga-load-after-reboot", box=(0, 38, 640, 416), evidence=True)
                    names = [D.b("_xt_dir_name", 16, 16 * k).split(b"\0")[0].decode("latin-1") for k in range(4)] \
                        if "_xt_dir_name" in D.S else None
                    rep["reboot_slot_names"] = names
                    check("the Load list shows the four names", names == ["London Fire", "Pine Snow", "Kyiv Bare", "Spare v2"], names)
                D.click(A_SLOT, slot - 1)
                guest(m, 1)
                if D.dlg() == D_LOAD:           # a click on the already-selected slot opens it
                    D.click(A_OK, settle=2)
                else:
                    rep.setdefault("load_by_click_on_selected", []).append(slot)
                D.wait_scr(S_EDIT, "editor", 180)
                D.drain(180)
                got = snap(D)
                check("cold reboot: slot %d is what was saved" % slot, got == saved[slot],
                      {"got": got, "saved": saved[slot]})
                D.shot("reboot-slot%d" % slot, box=(0, 38, 640, 416), evidence=False)
                if slot == 1:
                    D.shot("vga-reboot-london-fire", box=(0, 38, 640, 416), evidence=True)
    finally:
        if prev is None:
            os.environ.pop("OS88_BOOTCACHE", None)
        else:
            os.environ["OS88_BOOTCACHE"] = prev


def main():
    if "--reboot-only" in sys.argv:
        # the cold-reboot half again, from the disks the last full run
        # exported; the expectation is the independent host decode of them
        path = os.path.join(EXPORT, "apps-after-save.img")
        sysp = os.path.join(EXPORT, "system-after-save.img")
        files = host_read(path)
        slots = tuple(int(x) for x in sys.argv[sys.argv.index("--reboot-only") + 1].split(","))
        saved = {k: {kk: (list(map(tuple, v[kk])) if kk == "items" else v[kk])
                     for kk in ("room", "tree", "anchor", "fx", "name", "items")} for k, v in files.items() if v}
        rep["reboot_only"] = dict(slots=slots, expected_from="host decode of the exported disk")
        try:
            session_b(saved, path, sysp, slots)
        finally:
            json.dump(rep, open(OUT.replace(".json", "-reboot.json"), "w"), indent=1, default=str)
            fails = [c for c in rep["checks"] if not c[1]]
            print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
        return
    saved, path, sysp = session_a()
    rep["saved"] = saved
    files = host_read(path)
    rep["host_read"] = files
    for slot in (1, 2, 3, 4):
        f, s = files.get(slot), saved.get(slot)
        ok = f and s and f["room"] == s["room"] and f["tree"] == s["tree"] and f["fx"] == s["fx"] and f["name"] == s["name"] \
            and len(f["items"]) == len(s["items"])
        check("exported disk: slot %d decodes (independent reader) to what was saved" % slot, ok, (f, s))
    session_b(saved, path, sysp)
    json.dump(rep, open(OUT, "w"), indent=1, default=str)
    fails = [c for c in rep["checks"] if not c[1]]
    print("%d checks, %d failed" % (len(rep["checks"]), len(fails)))
    for f in fails:
        print("FAILED", f)


if __name__ == "__main__":
    main()
