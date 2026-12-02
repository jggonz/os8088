"""xmastreeqa1_lib.py - MANUAL PROBE - not a gate. qa1's helpers for driving XMASTREE on MartyPC.

Builds on the runtime lane's tests/xmrt/xmdrive.py (widget table, symbols)
and tools/os88ui.py. Every position comes from the package's own widget
table (xu_w*) or layout rects (xt_lr[]); every step is confirmed by reading
package state (xu_scr, xu_dlg, the scene arrays).

    with session() as (ui, D):
        D.to_editor(1, 1)
        D.shot("vga-initial")             # docs/xmastree/evidence/vga-initial.png
        print(D.scene())
"""
import contextlib
import os
import struct
import sys
import zlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests", "xmrt")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
import xmdrive  # noqa: E402
from xmdrive import Drive, symbols  # noqa: E402

EVID = os.path.join(ROOT, "docs", "xmastree", "evidence")
CAP = os.environ.get("XMQA_CAPTURES") or os.path.join(ROOT, "build", "xmqa-captures")
SHOTS = os.path.join(CAP, "qa1", "shots")


def qa1_out(name):
    """where a qa1 probe writes its JSON / scratch: $XMQA_CAPTURES/qa1 (default
    build/xmqa-captures/qa1, as docs/xmastree/qa-probes/xmastreeqa_lib.py)"""
    d = os.path.join(CAP, "qa1")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name)

S_WELCOME, S_SPACE, S_TREE, S_EDIT, S_CELEB = 0, 1, 2, 3, 4
D_NONE, D_SAVE, D_LOAD, D_SET, D_HELP, D_ASK, D_DISK = range(7)
(A_NONE, A_NEW, A_CONT, A_LOAD, A_SETT, A_HELP, A_QUIT, A_CARD, A_PPREV, A_PNEXT,
 A_BACK, A_USE, A_RPREV, A_RPLAY, A_RNEXT, A_TAB, A_CELL, A_PALPREV, A_PALNEXT,
 A_SWATCH, A_FIRE, A_SNOW, A_LIGHTS, A_UNDO, A_REDO, A_CLEAR, A_SAVE, A_CELEB,
 A_ROOM, A_SLOT, A_FIELD, A_OK, A_CANCEL, A_ANS, A_HPREV, A_HNEXT, A_HPAGE,
 A_OPT, A_PAGE, A_RETRY, A_DELETE) = range(41)
F_DIS, F_ON, F_PRESS, F_FOC, F_PRIM, F_FOCUS = 1, 2, 4, 8, 16, 32
K_NAMES = {1: "PANEL", 2: "FILL", 3: "LABEL", 4: "SPR", 5: "BTN", 6: "TAB", 7: "CELL",
           8: "SWATCH", 9: "TOGGLE", 10: "CARD", 11: "METER", 12: "SLOT", 13: "FIELD",
           14: "ROOM", 15: "TEXTBAR", 16: "IBTN", 17: "COLS"}
A_NAMES = {v: k for k, v in globals().items() if k.startswith("A_") and isinstance(v, int)}

ROOMS = ["Kyiv", "Lviv", "Paris", "London", "Berlin", "Prague", "Amsterdam", "Stockholm",
         "New York", "Miami", "San Francisco", "Seattle", "Barcelona", "Tokyo", "Rome",
         "Istanbul"]
TREES = ["Classic Fir", "Noble Fir", "Blue Spruce", "Scotch Pine", "Slim Fir", "Snowy Fir",
         "Silver Tinsel", "Little Pine", "Scrawny Spruce", "Crooked Pine", "One-Sided Fir",
         "Long-Legged Fir", "Potted Spruce", "Twin-Top Fir", "Droopy Pine", "Tabletop Tree"]


def guest(m, secs):
    m.advance(cycles=int(M.GUEST_HZ * secs))
    m.run()


def png_crop(path, w, h, px, box=None, zoom=1):
    """write rgb24 `px` (w x h) cropped to box=(x,y,bw,bh), zoomed by an integer"""
    x0, y0, bw, bh = box or (0, 0, w, h)
    x0, y0 = max(0, x0), max(0, y0)
    bw, bh = min(bw, w - x0), min(bh, h - y0)
    rows = []
    for y in range(y0, y0 + bh):
        r = px[(y * w + x0) * 3:(y * w + x0 + bw) * 3]
        if zoom > 1:
            r = b"".join(r[i:i + 3] * zoom for i in range(0, len(r), 3))
        for _ in range(zoom):
            rows.append(b"\0" + r)
    raw = b"".join(rows)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", bw * zoom, bh * zoom, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    return path


_TX = {}


def text(h):
    """a UI text handle (xt_uitx.h: 1000h + (record << 9) + line) -> its string"""
    import os88xmui
    r, n = (h - 0x1000) >> 9, h & 0x1FF
    if r not in _TX:
        _TX[r] = [t for _, t in os88xmui.read_tx(r)[0]]
    return _TX[r][n] if n < len(_TX[r]) else "<tx %X>" % h


class QA(Drive):
    """xmdrive.Drive plus scene/UI state reads, keys, shots."""

    def __init__(self, ui, win, syms, mouse):
        Drive.__init__(self, ui, win, syms, mouse)
        self.log = []

    # ---- state ---------------------------------------------------------
    def b(self, name, n=1, off=0):
        return M.pkg_read(self.m, self.win, self.S[name] + off, n)

    def u8(self, name):
        return self.b(name)[0]

    def cstr(self, ptr, n=64):
        if 0x1000 <= ptr < 0x1000 + 3 * 512:
            return text(ptr)
        raw = M.pkg_read(self.m, self.win, ptr, n)
        return raw.split(b"\0")[0].decode("latin-1")

    def scene(self):
        room, tree, anc, fx, n = (self.u8("_xt_room"), self.u8("_xt_tree"), self.u8("_xt_anchor"),
                                   self.u8("_xt_fx"), self.u8("_xt_nitems"))
        raw = self.b("_xt_item", 128 * 8)
        items = []
        for i in range(128):
            d, v, x, y, at, sq = struct.unpack_from("<BBhhBB", raw, i * 8)
            if d:
                items.append(dict(slot=i, def_=d, var=v, x=x, y=y, attach=at, seq=sq))
        rev, srev = self.word("_xt_rev"), self.word("_xt_saved_rev")
        name = self.b("_xt_name", 16).split(b"\0")[0].decode("latin-1")
        return dict(room=room, tree=tree, anchor=anc, fx=fx, fire=fx & 1, snow=(fx >> 1) & 1,
                    lights=(fx >> 2) & 3, n=n, items=items, rev=rev, saved=srev, name=name,
                    ro=self.u8("_xt_readonly"))

    def dlg(self):
        return self.word("_xu_dlg")

    def widgets(self):
        """the package's widget table (xmdrive's copy stops at 64; since fix
        round A the table is 96 entries - qa1-04)"""
        nw = self.word("_xu_nw")
        if not 0 < nw <= 96:
            return []
        x, y = self.words("_xu_wx", nw), self.words("_xu_wy", nw)
        w, h = self.words("_xu_ww", nw), self.words("_xu_wh", nw)
        k, a = self.bytes_("_xu_wk", nw), self.bytes_("_xu_wa", nw)
        n, f = self.bytes_("_xu_wn", nw), self.bytes_("_xu_wf", nw)
        return [dict(i=i, x=x[i], y=y[i], w=w[i], h=h[i], k=k[i], a=a[i], n=n[i], f=f[i])
                for i in range(nw)]

    def labels(self):
        out = []
        for wd in self.widgets():
            p = self.words("_xu_wl", 1, wd["i"])[0] & 0xFFFF
            wd["label"] = self.cstr(p, 48) if p else ""
            wd["kind"] = K_NAMES.get(wd["k"], wd["k"])
            wd["act"] = A_NAMES.get(wd["a"], wd["a"])
            out.append(wd)
        return out

    def msg(self):
        p = self.word("_xu_msg") & 0xFFFF
        return self.cstr(p, 64) if p else ""

    def status(self):
        return self.b("_xu_sb", 64).split(b"\0")[0].decode("latin-1")

    def question(self):
        """the open question's two lines (xu_dq; xu_sq is the selector's scratch)"""
        nm = "_xu_dq" if "_xu_dq" in self.S else "_xu_sq"
        return [self.b(nm, 64, i * 64).split(b"\0")[0].decode("latin-1") for i in range(2)]

    def focus(self):
        return self.word("_xu_fa"), self.word("_xu_fn")

    # ---- input ---------------------------------------------------------
    def click_at(self, x, y, settle=1.0, drain=True):
        self.mo.to(x, y)
        guest(self.m, 0.2)
        self.mo.click(x, y)
        guest(self.m, min(settle, 0.3))
        if drain:
            self.drain()

    def key(self, name, settle=0.3, drain=True):
        self.ui.press(name, done=False)
        guest(self.m, settle)
        if drain:
            self.drain()

    def chord(self, mod, name, settle=0.6, hold=0.25):
        """mod down, `hold` guest s, a tap of `name`, mod up. Since qa2-16 the
        package takes Shift from its tick sample BEFORE the arrow, so the
        modifier is held 0.25 s first (xmastreeqa_rf_shift.py measures how
        short a hold still works)"""
        m = self.m
        m.key(mod, down=True, up=False)
        guest(m, hold)
        m.key(name)
        guest(m, 0.2)
        m.key(mod, down=False, up=True)
        guest(m, settle)
        self.drain()

    def slow_drag(self, x0, y0, x1, y1, steps=6, dwell=0.25):
        """a player's drag: press, move in steps with guest time between them
        (the package polls the pointer from its timer), release"""
        mo, m = self.mo, self.m
        mo.to(x0, y0)
        guest(m, 0.3)
        mo._sep()
        mo._edge(True)
        guest(m, dwell)
        for k in range(1, steps + 1):
            mo.to(x0 + (x1 - x0) * k // steps, y0 + (y1 - y0) * k // steps, l=True)
            guest(m, dwell)
        mo._edge(False)
        guest(m, 0.5)
        self.drain()

    def wait(self, cond, what, secs=60):
        M.until(self.m, lambda _: cond(), what, guest=secs)

    def wait_dlg(self, want, what, secs=30):
        self.wait(lambda: self.dlg() == want, what, secs)

    def idle(self, strict=False):
        """nothing queued, nothing loading - or, with an effect animating
        (its cells are queued every step), no more than a few cells queued.
        strict: the queue EMPTY whatever the effects - for a picture
        compare (final pass: with Lights Steady the loose test called a
        5.3 s whole-window repaint idle with its last rects still queued)"""
        qn = self.word("_xt_qn")
        if self.word("_xu_locked") or self.word("_xt_loading"):
            return False
        return qn == 0 or (not strict and self.u8("_xt_fx") != 0 and qn <= 6)

    def drain(self, secs=60, strict=False):
        """until the render queue is empty (or, loose, effects-only) and
        nothing is loading, twice 0.3 s apart"""
        guest(self.m, 0.5)
        ok = lambda: self.idle(strict)  # noqa: E731
        for _ in range(3):
            self.wait(ok, "the package to go idle%s" % (" (queue empty)" if strict else ""), secs)
            guest(self.m, 0.3)
            if ok():
                return

    # ---- pictures ------------------------------------------------------
    def frame(self):
        self.m.pause()
        try:
            return self.m.fbuf()
        finally:
            self.m.run()

    def shot(self, name, box=None, zoom=1, evidence=False):
        w, h, px = self.frame()
        if box == "win":
            box = self.winbox()
        elif box == "room":
            rx, ry, rw, rh = self.room()
            box = (rx, ry, rw, rh)
        d = EVID if evidence else SHOTS
        p = png_crop(os.path.join(d, name + ".png"), w, h, px, box, zoom)
        return p

    def room_meta(self):
        raw = self.b("_xt_rmbuf", 68)
        nanc = raw[2]
        anchors = [struct.unpack_from("<hh", raw, 4 + 4 * i) for i in range(nanc)]
        heat = struct.unpack_from("<hhhh", raw, 16)
        glass = struct.unpack_from("<hhBBh", raw, 24)
        shelves = [struct.unpack_from("<hhh", raw, 32 + 6 * i) for i in range(raw[3])]
        return dict(id=raw[0], flags=raw[1], anchors=anchors, heat=heat, glass=glass, shelves=shelves)

    def tree_meta(self):
        raw = self.b("_xt_tmbuf", 26)
        w, h, px, py, sy = struct.unpack_from("<hhhhh", raw, 2)
        tops = [struct.unpack_from("<hh", raw, 16 + 4 * i) for i in range(raw[12])]
        return dict(id=raw[0], flags=raw[1], w=w, h=h, pivx=px, pivy=py, stand_y=sy,
                    ntop=raw[12], ndrape=raw[13], nstring=raw[14], tops=tops)

    def surface(self):
        """the room's 56 x 42 surface grid: rows of 0 none / 1 wall / 2 floor"""
        raw = self.b("_xt_rmbuf", 588, 68)
        g = []
        for cy in range(42):
            row = []
            for cx in range(56):
                i = cy * 56 + cx
                row.append((raw[i >> 2] >> ((i & 3) * 2)) & 3)
            g.append(row)
        return g

    def canopy(self):
        """the tree's canopy grid: set of (cx, cy) 4-px foliage cells, tree-local"""
        tm = self.b("_xt_tmbuf", 26)
        gw, gh = tm[24], tm[25]
        raw = self.b("_xt_tmbuf", (gw * gh + 7) // 8, 26)
        return gw, gh, set((i % gw, i // gw) for i in range(gw * gh) if raw[i >> 3] >> (i & 7) & 1)

    def tree_xy(self):
        rm, tm = self.room_meta(), self.tree_meta()
        ax, ay = rm["anchors"][self.u8("_xt_anchor")]
        return (ax - tm["pivx"] + 4) & ~7, ay - tm["pivy"]

    def disp(self, lx, ly):
        """room logical -> screen (FULL VGA layout: R = 336, no decimation)"""
        rx, ry, rw, rh = self.room()
        rows = self.word("_xt_rows")
        return rx + lx, ry + (ly * rows) // 336

    def pick(self, def_):
        """click the palette cell of decoration `def_` (walks tabs and pages)"""
        for tab in (0, 1, 2):
            self.click(A_TAB, tab)
            for _ in range(4):
                cpp, page, npal = self.word("_xu_cpp"), self.word("_xu_ppage"), self.word("_xu_npal")
                pal = self.words("_xu_pal", 24)
                here = pal[page * cpp:min(npal, page * cpp + cpp)]
                if def_ in here:
                    self.click(A_CELL, here.index(def_))
                    return
                nxt = self.find(A_PALNEXT)
                if nxt is None or nxt["f"] & F_DIS:
                    break
                self.click(A_PALNEXT)
            while self.word("_xu_ppage") and self.find(A_PALPREV):
                self.click(A_PALPREV)
        raise SystemExit("decoration %d is on no palette page" % def_)

    def tool(self):
        return self.word("_xu_tool")

    def preview(self):
        return dict(on=self.word("_xt_pv_on"), def_=self.word("_xt_pv_def"), x=self.word("_xt_pv_x"),
                    y=self.word("_xt_pv_y"), valid=self.word("_xt_pv_valid"))

    def winbox(self):
        """the whole window on screen, frame included (from xt_lr / screen)"""
        lr = [self.words("_xt_lr", 4, i * 4) for i in range(1)]
        x, y, w, h = lr[0]
        return (max(0, x - 6), max(0, y - 22), w + 12, h + 28)


@contextlib.contextmanager
def session(apps="build/xmastree.img", machine="os8088_xt_vga_144", system="build/os8088.img",
            launch=True, **kw):
    os.chdir(ROOT)
    syms = symbols()
    with os88ui.boot(system, apps=apps, machine=machine, **kw) as ui:
        ui.open_drive("B")
        win = ui.open("XMASTREE.O88") if launch else None
        mo = Mouse(marty=ui.m)
        D = QA(ui, win, syms, mo)
        yield ui, D


# ---- identity: the guest's room picture against the committed art sources ----
ART = os.path.join(ROOT, "apps", "xmastree", "art")
EGA = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0),
       (170, 170, 170), (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255), (255, 85, 85),
       (255, 85, 255), (255, 255, 85), (255, 255, 255)]


def to_index(w, h, px, box):
    """the guest framebuffer's box as an EGA index array (nearest colour)"""
    import numpy as np
    a = np.frombuffer(px, dtype=np.uint8).reshape(h, w, 3).astype(np.int32)
    x, y, bw, bh = box
    a = a[y:y + bh, x:x + bw]
    pal = np.array(EGA, dtype=np.int32)
    d = ((a[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(-1)
    return d.argmin(-1).astype(np.uint8)


def src(kind, id_, mono=False):
    import numpy as np
    from PIL import Image
    p = os.path.join(ART, "rooms" if kind == "R" else "trees", "%s%02d%s.png" % (kind, id_, "-m" if mono else ""))
    return np.array(Image.open(p))


def identify(idx, room_id=None, tree_id=None, anchors=()):
    """idx: the guest's 336 x 448 room as EGA indices (a bare scene).
    Answers {room: (best id, match fraction outside the tree, own-id fraction),
             tree: (best id, x, y, match fraction over its opaque pixels)}."""
    import numpy as np
    H, W = idx.shape
    out = {}
    # the tree first: every candidate at every x (step 1) with its bottom on
    # any row 200..335; scored over its opaque pixels
    best_t = None
    for t in range(1, 17):
        s = src("T", t)
        h, w = s.shape
        op = s != 13
        nop = op.sum()
        ys = sorted(set(ay - (h - 1) + d for ax, ay in anchors for d in (-1, 0, 1)
                        if 0 <= ay - (h - 1) + d <= H - h)) or range(0, H - h + 1)
        for y in ys:
            for x in range(0, W - w + 1, 8):
                sc = (idx[y:y + h, x:x + w][op] == s[op]).sum() / nop
                if best_t is None or sc > best_t[3]:
                    best_t = (t, x, y, sc)
    out["tree"] = best_t
    t, tx, ty, _ = best_t
    s = src("T", t)
    mask = np.ones_like(idx, dtype=bool)
    h, w = s.shape
    mask[ty:ty + h, tx:tx + w] &= (s == 13)
    scores = {}
    for r in range(1, 17):
        rs = src("R", r)
        scores[r] = (idx[mask] == rs[mask]).sum() / mask.sum()
    br = max(scores, key=scores.get)
    out["room"] = (br, round(scores[br], 4), round(scores.get(room_id, 0), 4) if room_id else None,
                   round(sorted(scores.values())[-2], 4))
    out["tree"] = (t, tx, ty, round(best_t[3], 4))
    return out


def thumb_src(kind, id_):
    import numpy as np
    from PIL import Image
    return np.array(Image.open(os.path.join(ART, "thumbs", "%s%02d.png" % (kind, id_))))


def find_thumb(idx, kind):
    """idx: a selector card's pixels as EGA indices. Every thumbnail of `kind`
    ('R' or 'T') tried at every position: (best id, its score, runner-up score)."""
    H, W = idx.shape
    scores = {}
    for t in range(1, 17):
        s = thumb_src(kind, t)
        h, w = s.shape
        best = 0
        if h > H or w > W:
            scores[t] = 0
            continue
        op = s != 13
        n = op.sum()
        for y in range(0, H - h + 1):
            for x in range(0, W - w + 1):
                sc = (idx[y:y + h, x:x + w][op] == s[op]).sum() / n
                if sc > best:
                    best = sc
        scores[t] = best
    order = sorted(scores, key=scores.get, reverse=True)
    return order[0], round(scores[order[0]], 4), round(scores[order[1]], 4)


_DECO = None


def deco(id_):
    """the def's catalog entry plus its sprite size (w, h of one frame) and pivot (px, py)"""
    global _DECO
    if _DECO is None:
        import tomllib
        from PIL import Image
        cat = tomllib.load(open(os.path.join(ART, "deco.toml"), "rb"))
        _DECO = {}
        for d in cat["def"]:
            w, h = Image.open(os.path.join(ART, "sprites", d["sprite"] + ".png")).size
            h //= d.get("frames", 1)
            pv = d.get("pivot", "bottom")
            px, py = {"bottom": (w // 2, h - 1), "top": (w // 2, 0), "centre": (w // 2, h // 2)}.get(
                pv if isinstance(pv, str) else "", tuple(pv) if isinstance(pv, list) else (w // 2, h - 1))
            _DECO[d["id"]] = dict(d, w=w, h=h, px=px, py=py)
    return _DECO[id_]


def item_centre(D, it):
    """screen point inside placed item `it` (a scene() item): its sprite's middle"""
    dd = deco(it["def_"])
    x, y = it["x"], it["y"]
    if (it["attach"] & 15) >= 4:            # tree-local
        tx, ty = D.tree_xy()
        x, y = x + tx, y + ty
    cx = x - dd["px"] + dd["w"] // 2
    cy = y - dd["py"] + dd["h"] // 2
    return D.disp(cx, cy)
