"""xmdrive.py - drive XMASTREE's real UI from its own widget table.

Runtime lane harness helper for xmperf.py and xmstack.py. Every position is
read from the package (xu_w* - the table its clicks are hit-tested against,
xt_ui.h - and xt_lr[], the layout's absolute display rects), and every step
is confirmed against package state (xu_scr, xu_dlg, xt_nitems), so a moved
widget fails loudly instead of clicking the wrong pixel.
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import os88marty as M  # noqa: E402
import os88build  # noqa: E402

# The shipped 1.44 MB disk (make xmastreedisk): the package, HELP.TXT, every
# pack and SYSTEM/APPDATA in the root - the same files tests/xmrt/mkdisk.sh's
# "good" test disk carries, so a registered row needs nothing made by hand.
APPS = "build/xmastree.img"
WANTS = ("build/xmastree.img", "build/xmastree.bin", "build/os8088.img")


def out_dir():
    """where a script's JSON and pictures go: $XMRT_OUT when it names a
    folder, else build/xmrt in the run's tree (created) - never outside
    the build tree, so a registered row runs on any machine"""
    d = os.environ.get("XMRT_OUT") or os.path.join(ROOT, os88build.at("build/xmrt"))
    os.makedirs(d, exist_ok=True)
    return d


def out_path(name):
    return os.path.join(out_dir(), name)


def need(*paths):
    """the row's fixtures, declared in tests/suite.py `wants=` (a no-op under
    the runner; built through make when a script is run by hand)"""
    from os88fixture import need as _need
    for p in paths or WANTS:
        _need(p)

def _xu_wmax():
    """The widget table's size, from the package's own header: a copy here
    went stale when the table grew (qa3: widgets() answered [] at 66)."""
    with open(os.path.join(ROOT, "apps", "xmastree", "xt_ui.h")) as f:
        m = re.search(r"^#define\s+XU_WMAX\s+(\d+)", f.read(), re.M)
    if not m:
        raise SystemExit("xmdrive: XU_WMAX is not in apps/xmastree/xt_ui.h")
    return int(m.group(1))


XU_WMAX = _xu_wmax()
S_WELCOME, S_SPACE, S_TREE, S_EDIT = 0, 1, 2, 3
A_NEW, A_CARD, A_USE, A_TAB, A_CELL, A_SNOW, A_FIRE = 1, 7, 11, 15, 16, 21, 20
TAB_ROOM = 1
XT_LR_ROOM = 1
GIFTS = (20, 21, 22, 23)            # XT_DEC_GIFT_BOX .. XT_DEC_GIFT_BAG


def symbols():
    """NASM's map of the exact build/xmastree.bin (proved byte-identical),
    both read from the run's tree (os88build.at: a soak's frozen copy)"""
    built = os.path.join(ROOT, os88build.at("build/xmastree.bin"))
    with tempfile.TemporaryDirectory() as tmp:
        mp, binary = os.path.join(tmp, "map"), os.path.join(tmp, "x.bin")
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", "apps/",
                        "-I", os.path.dirname(built) + "/",
                        "--before", "[map all %s]" % mp, "-o", binary,
                        "apps/xmastree/xmastree.asm"], cwd=ROOT, check=True)
        with open(binary, "rb") as a, open(built, "rb") as b:
            if a.read() != b.read():
                raise SystemExit("xmdrive: the map describes a different %s - rebuild "
                                 "(make xmastree xmastreedisk)" % built)
        out = {}
        for line in open(mp).read().splitlines():
            m = re.fullmatch(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\w+)\s*", line)
            if m:
                out[m[3]] = int(m[1], 16)
    return out


def guest(m, secs):
    m.advance(cycles=int(M.GUEST_HZ * secs))
    m.run()


class Drive:
    def __init__(self, ui, win, syms, mouse):
        self.ui, self.m, self.win, self.S, self.mo = ui, ui.m, win, syms, mouse

    def words(self, name, n=1, off=0):
        raw = M.pkg_read(self.m, self.win, self.S[name] + off * 2, 2 * n)
        return list(struct.unpack("<%dh" % n, raw))

    def bytes_(self, name, n):
        return M.pkg_read(self.m, self.win, self.S[name], n)

    def word(self, name):
        return self.words(name)[0]

    def scr(self):
        return self.word("_xu_scr")

    def widgets(self):
        nw = self.word("_xu_nw")
        if not 0 < nw <= XU_WMAX:
            return []
        x, y = self.words("_xu_wx", nw), self.words("_xu_wy", nw)
        w, h = self.words("_xu_ww", nw), self.words("_xu_wh", nw)
        k, a = self.bytes_("_xu_wk", nw), self.bytes_("_xu_wa", nw)
        n, f = self.bytes_("_xu_wn", nw), self.bytes_("_xu_wf", nw)
        return [dict(i=i, x=x[i], y=y[i], w=w[i], h=h[i], k=k[i], a=a[i], n=n[i], f=f[i])
                for i in range(nw)]

    def find(self, action, n=None):
        for wd in self.widgets():
            if wd["a"] == action and (n is None or wd["n"] == n):
                return wd
        return None

    def click_at(self, x, y, settle=1.0):
        """`settle` is GUEST seconds after the click (m.advance), not
        os88ui's host-paced settle; a caller that wants another wait passes
        settle=0 and waits with guest() itself (tests/unit/t_hostwait.py)"""
        self.mo.to(x, y)
        guest(self.m, 0.3)
        self.mo.click(x, y)
        guest(self.m, settle)

    def click(self, action, n=None, settle=1.0):
        wd = self.find(action, n)
        if wd is None:
            raise SystemExit("no widget with action %d n %s on screen %d: %s" %
                             (action, n, self.scr(), self.widgets()))
        self.click_at(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2, settle)
        return wd

    def wait_scr(self, want, what, secs=120):
        M.until(self.m, lambda _: self.scr() == want, what, guest=secs)

    def room(self):
        return self.words("_xt_lr", 4, XT_LR_ROOM * 4)

    def choose(self, card_id, scr_after):
        """a selector on its first page: select the card if it is not the
        selected one, then click it again - a second click uses it"""
        cur = self.word("_xu_selroom" if self.scr() == S_SPACE else "_xu_seltree")
        if cur != card_id:
            self.click(A_CARD, card_id - 1)
        self.click(A_CARD, card_id - 1, settle=0)
        guest(self.m, 0.5)
        self.wait_scr(scr_after, "the screen after the selector")

    def to_editor(self, room=1, tree=1):
        self.wait_scr(S_WELCOME, "the Welcome screen")
        M.until(self.m, lambda _: self.find(A_NEW) is not None, "the New Scene button", guest=60)
        self.click(A_NEW)
        self.wait_scr(S_SPACE, "the space selector")
        self.choose(room, S_TREE)
        self.wait_scr(S_TREE, "the tree selector")
        self.choose(tree, S_EDIT)
        self.wait_scr(S_EDIT, "the editor")

    def gift_cell(self):
        """the Room tab's first gift: (widget, def)"""
        self.click(A_TAB, TAB_ROOM)
        cpp, page = self.word("_xu_cpp"), self.word("_xu_ppage")
        pal = self.words("_xu_pal", 24)
        for wd in self.widgets():
            if wd["a"] == A_CELL and pal[page * cpp + wd["n"]] in GIFTS:
                return wd, pal[page * cpp + wd["n"]]
        raise SystemExit("no gift on the Room tab's page: pal=%s" % pal)

    def floor(self):
        rx, ry, rw, rh = self.room()
        return rx + rw * 3 // 4, ry + rh * 7 // 8
