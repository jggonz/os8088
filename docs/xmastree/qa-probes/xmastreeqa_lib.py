"""MANUAL PROBE - not a gate. xmastreeqa_lib.py - shared helpers for the qa3 QA pass on XMASTREE.

Media, storage, audio and endurance (the QA brief's scope 3). Built on the
runtime lane's tests/xmrt/xmdrive.py: every position comes from the
package's own widget table, every step is confirmed against package state.

Nothing here is a suite row; each tests/xmastreeqa_*.py is a QA script that
writes its evidence under build/xmqa-captures/ (or $XMQA_CAPTURES).
"""
import json
import os
import re
import shutil
import struct
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests", "xmrt"), os.path.join(ROOT, "tests")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
from xmdrive import Drive, symbols, guest  # noqa: E402,F401
import xmdrive  # noqa: E402

# the widget table's size from the package's own header (64 before round A,
# 96 after): xmdrive's copy of the constant is the runtime lane's
_m = re.search(r"#define XU_WMAX\s+(\d+)", open(os.path.join(ROOT, "apps/xmastree/xt_ui.h")).read())
XU_WMAX = int(_m[1]) if _m else 64
xmdrive.XU_WMAX = XU_WMAX

CAP = os.environ.get("XMQA_CAPTURES") or os.path.join(ROOT, "build", "xmqa-captures")
EVID = os.path.join(ROOT, "docs", "xmastree", "evidence")
BUILD = os.path.join(ROOT, "build")

S_WELCOME, S_SPACE, S_TREE, S_EDIT, S_CELEB = 0, 1, 2, 3, 4
D_NONE, D_SAVE, D_LOAD, D_SET, D_HELP, D_ASK, D_DISK = range(7)
A = dict(NEW=1, CONT=2, LOAD=3, SETT=4, HELP=5, QUIT=6, CARD=7, PPREV=8, PNEXT=9, BACK=10,
         USE=11, RPREV=12, RPLAY=13, RNEXT=14, TAB=15, CELL=16, PALPREV=17, PALNEXT=18,
         SWATCH=19, FIRE=20, SNOW=21, LIGHTS=22, UNDO=23, REDO=24, CLEAR=25, SAVE=26,
         CELEB=27, ROOM=28, SLOT=29, FIELD=30, OK=31, CANCEL=32, ANS=33, OPT=37, PAGE=38,
         RETRY=39, DELETE=40)


def texts():
    """text id -> words, from the generated xt_uitx.h comments"""
    out = {}
    for line in open(os.path.join(ROOT, "apps/xmastree/xt_uitx.h")):
        m = re.search(r"XT_T\((0x[0-9A-Fa-f]+)\)\s*/\*\s*\"(.*)\"\s*\*/", line)
        if m:
            out[int(m[1], 16)] = m[2]
    return out


TX = texts()


def mkdirs():
    os.makedirs(CAP, exist_ok=True)
    os.makedirs(EVID, exist_ok=True)


def copy_img(src, tag):
    """a private copy of a shipped image (the emulator uses a mount in place)"""
    mkdirs()
    dst = os.path.join(CAP, "disks", tag + ".img")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src if os.path.isabs(src) else os.path.join(ROOT, src), dst)
    return dst


class QA(Drive):
    """Drive + the reads a QA pass needs."""

    def __init__(self, ui, win, syms, mouse, log):
        Drive.__init__(self, ui, win, syms, mouse)
        self.log = log

    def b(self, name, off=0):
        return M.pkg_read(self.m, self.win, self.S[name] + off, 1)[0]

    def w(self, name, off=0):
        return struct.unpack("<H", M.pkg_read(self.m, self.win, self.S[name] + off, 2))[0]

    def cstr(self, name, off=0, n=64):
        raw = M.pkg_read(self.m, self.win, self.S[name] + off, n)
        return raw.split(b"\0", 1)[0].decode("latin-1")

    def msg(self):
        v = self.w("_xu_msg")
        if v in TX:
            return TX[v]
        if 0x1000 <= v < 0x8000:
            return "<text %04X>" % v
        try:
            return self.cstr_at(v)
        except Exception:
            return "<%04X>" % v

    def cstr_at(self, off, n=64):
        raw = M.pkg_read(self.m, self.win, off, n)
        return raw.split(b"\0", 1)[0].decode("latin-1")

    def state(self):
        return dict(scr=self.word("_xu_scr"), dlg=self.word("_xu_dlg"),
                    room=self.b("_xt_room"), tree=self.b("_xt_tree"),
                    items=self.b("_xt_nitems"), rev=self.w("_xt_rev"), saved=self.w("_xt_saved_rev"),
                    slot=self.b("_xt_cur_slot"), ro=self.b("_xt_readonly"),
                    base_room=self.w("_xt_base_room"), tree_id=self.w("_xt_tree_id"),
                    xp_err=self.w("_xp_err"), xp_pack=self.w("_xp_err_pack"),
                    pend=self.w("_xu_pend"), msg=self.msg(),
                    dq=[self.cstr("_xu_dq", 0), self.cstr("_xu_dq", 64)])

    def note(self, what, **kw):
        st = self.state()
        st.update(kw)
        rec = {"step": what, "state": st}
        self.log.append(rec)
        print("  %-40s scr=%d dlg=%d room=%d tree=%d items=%d rev=%d/%d msg=%r dq=%r" % (
            what, st["scr"], st["dlg"], st["room"], st["tree"], st["items"], st["rev"], st["saved"],
            st["msg"], st["dq"] if st["dlg"] in (D_ASK, D_DISK) else ""), flush=True)
        return st

    def wait_dlg(self, want, what, secs=60):
        M.until(self.m, lambda _: self.word("_xu_dlg") == want, what, guest=secs)

    def wait_cond(self, cond, what, secs=60):
        M.until(self.m, lambda _: cond(), what, guest=secs)

    def answer(self, n, settle=1.0):
        return self.click(A["ANS"], n, settle=settle)

    def shot(self, path, crop=None):
        self.m.pause()
        try:
            fw, fh, px = self.m.fbuf()
            if crop:
                x0, y0, cw, ch = crop
                rows = []
                for yy in range(y0, min(fh, y0 + ch)):
                    rows.append(px[(yy * fw + x0) * 3:(yy * fw + min(fw, x0 + cw)) * 3])
                px, fw, fh = b"".join(rows), min(fw, x0 + cw) - x0, len(rows)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            M.write_png_rgb(path, fw, fh, px)
        finally:
            self.m.run()
        return path

    def dlg_rect(self):
        """the open dialog's panel, from the widget table (its first PANEL)"""
        d0 = self.word("_xu_dlg0")
        ws = self.widgets()
        if 0 <= d0 < len(ws):
            wd = ws[d0]
            return (max(0, wd["x"] - 4), max(0, wd["y"] - 4), wd["w"] + 8, wd["h"] + 8)
        return None

    def cpp(self):
        """cards a selector page: 8 FULL, 4 COMPACT (the cards on screen now)"""
        return max(1, len([w for w in self.widgets() if w["a"] == A["CARD"]]))

    def pick(self, cid, use=True):
        """on a selector: page to card `cid`, select it, and (use) click it
        again so it is used. Does NOT wait for the next screen."""
        M.until(self.m, lambda _: any(w["a"] == A["CARD"] for w in self.widgets()),
                "the selector's cards", guest=60)
        guest(self.m, 1)
        cpp = self.cpp()
        want = (cid - 1) // cpp
        for _ in range(4):
            pg = self.word("_xu_spage")
            if pg == want:
                break
            self.click(A["PNEXT"] if pg < want else A["PPREV"], settle=1.5)
        cur = self.word("_xu_selroom" if self.scr() == S_SPACE else "_xu_seltree")
        if cur != cid:
            self.click(A["CARD"], (cid - 1) % cpp, settle=1.0)
        if use:
            self.click(A["CARD"], (cid - 1) % cpp, settle=0.5)

    def settle_dlg(self, secs=90):
        """wait until a disk/question dialog is up or the editor is idle"""
        def done():
            return self.word("_xu_dlg") in (D_ASK, D_DISK) or \
                (self.word("_xu_scr") == S_EDIT and self.w("_xu_pend") == 0 and self.w("_xt_loading") == 0)
        M.until(self.m, lambda _: done(), "a dialog or the editor", guest=secs)

    def menu(self, menu, item):
        self.ui.menu_pick(menu, item)

    def press(self, key):
        self.ui.press(key)


def quit_app(q, ui, secs=90):
    """Ctrl+Q; answer an unsaved-changes question with Don't save; wait until
    the window is gone. Returns the question's lines if one was asked."""
    asked = None
    q.m.ctrl("KeyQ")
    guest(q.m, 2)
    gone = lambda: not [w for w in ui.windows() if "Decorator" in str(w)]  # noqa: E731
    for _ in range(int(secs)):
        if gone():
            break
        try:
            if q.word("_xu_dlg") == D_ASK:
                asked = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
                q.answer(1, settle=2)           # Don't save
                continue
        except Exception:
            pass
        guest(q.m, 1)
    return asked


def open_app(ui, name="B:/XMASTREE.O88", limit=180):
    ui.open_drive(name[0])
    return ui.path(name, limit=limit)


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=str)


def stamp():
    return time.strftime("%H:%M:%S")
