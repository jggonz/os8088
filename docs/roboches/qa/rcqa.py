#!/usr/bin/env python3
"""rcqa.py - RobotChess QA on MartyPC: open, play, capture, panel buttons.

Not a suite row: the evidence driver behind docs/roboches/shots/ (ad hoc
drivers stay beside their evidence, not under tests/). Run from the repo root:

    python3 docs/roboches/qa/rcqa.py --adapter vga --out build/rcqa
    python3 docs/roboches/qa/rcqa.py --adapter herc --out build/rcqa
    python3 docs/roboches/qa/rcqa.py --adapter cga --out build/rcqa
    python3 tools/os88build.py build VIDEO=ega robochesdisk      # prints T
    OS88_BUILD=$T OS88_DEFINES="VID_FORCE=4 KERN_BIG KERN_KNOB" \
      python3 docs/roboches/qa/rcqa.py --adapter ega --boot $T/os8088-360.img \
      --disk $T/roboches360.img --map build/roboches.map --out build/rcqa

The EGA tree's kernel is not build/'s, so the symbol reader needs its tree and
defines (tools/os88build.py); without them the menu bar reads as garbage.
`--wav W` records the PC speaker to W.pc_speaker.wav (the robots' voices).

Every wait is on guest state ([rc_mode], [rc_turn], [rc_cur_sq]) read through
build/roboches.map, never on host time.
"""
import argparse, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88ui, os88marty  # noqa: E402

MACHINES = {
    "vga": ("os8088_xt_vga_144", "build/os8088.img", "build/roboches.img"),
    "ega": ("os8088_xt_vga_144", None, "build/roboches.img"),
    "herc": ("os8088_5150_herc_gla", "build/os8088-360.img", "build/roboches360.img"),
    "cga": ("os8088_5150_cga_gla", "build/os8088-360.img", "build/roboches360.img"),
}
MODE_IDLE, MODE_WALK, MODE_BATTLE = 0, 1, 2


MAP = os.path.join(ROOT, "build/roboches.map")


def symbols():
    return symbols_from(MAP)


def symbols_from(path):
    """Every rc*/rcv*/rcr* label in a package map, local ones included."""
    out = {}
    for line in open(path):
        m = re.match(r"\s+([0-9A-F]+)\s+([0-9A-F]+)\s+(rc[\w.]+)\s*$", line)
        if m:
            out[m.group(3)] = int(m.group(2), 16)
    return out


class RC:
    def __init__(self, ui, win, out, tag):
        self.ui, self.m, self.win, self.out, self.tag = ui, ui.m, win, out, tag
        self.sym = symbols()

    def rd(self, name, n=1):
        b = os88marty.pkg_read(self.m, self.win, self.sym[name], n)
        return b[0] if n == 1 else b

    def shot(self, name):
        from PIL import Image
        w, h, rgb = self.m.fbuf()
        path = os.path.join(self.out, "%s_%s.png" % (self.tag, name))
        Image.frombytes("RGB", (w, h), rgb).save(path)
        print("shot:", path)
        return path

    def run_until(self, pred, frames=6, limit=400):
        for _ in range(limit):
            if pred():
                return True
            self.m.advance(frames=frames)
        raise SystemExit("rcqa: timed out waiting on guest state")

    def settled(self, name, want):
        """Wait for a setting to reach `want`, then for the UI to go idle.
        ui.still alone can return before the click is even delivered, and a
        read then pauses the guest mid-repaint (board done, panel not)."""
        self.run_until(lambda: self.rd(name) == want)
        self.m.run()
        self.ui.still()

    def key(self, name):
        self.m.run()                    # a pkg_read leaves the guest paused
        self.ui.press(name)

    def goto(self, sq):
        """Walk the keyboard cursor to square sq (0 = a8 .. 63 = h1)."""
        cur = self.rd("rc_cur_sq")
        r0, c0, r1, c1 = cur // 8, cur % 8, sq // 8, sq % 8
        for _ in range(abs(r1 - r0)):
            self.key("ArrowDown" if r1 > r0 else "ArrowUp")
        for _ in range(abs(c1 - c0)):
            self.key("ArrowRight" if c1 > c0 else "ArrowLeft")
        got = self.rd("rc_cur_sq")
        if got != sq:
            raise SystemExit("rcqa: cursor at %d, wanted %d" % (got, sq))

    def move(self, a, b, shots_in_battle=()):
        turn = self.rd("rc_turn")
        self.goto(sq(a))
        self.key("Enter")
        self.goto(sq(b))
        self.key("Enter")
        seen = {}
        last = None
        # walk, then (captures) the battle, then idle with the turn passed
        for _ in range(6000):
            mode = self.rd("rc_mode")
            fr = (mode, self.rd("rc_wk_frm"), self.rd("rc_bat_frm"))
            if fr != last:
                print("rcqa: t=%.2fs mode %d walk %d battle %d" % (
                    self.m.status()["cycles"] / 4772728.0, *fr))
                last = fr
            if mode == MODE_BATTLE:
                f = self.rd("rc_bat_frm")
                for want in shots_in_battle:
                    if want not in seen and f >= want:
                        seen[want] = self.shot("battle_f%02d" % want)
            if mode == MODE_IDLE and self.rd("rc_turn") != turn:
                return seen
            self.m.advance(frames=2)
        self.shot("fail_%s%s" % (a, b))
        print("rcqa: regs", self.m.regs(), "bat_frm", self.rd("rc_bat_frm"),
              "pkg seg %04x" % os88marty.pkg_seg(self.m, self.win))
        raise SystemExit("rcqa: move %s-%s never finished: mode %d turn %d "
                         "sel %d cur %d players %d" % (
                             a, b, self.rd("rc_mode"), self.rd("rc_turn"),
                             self.rd("rc_sel_sq"), self.rd("rc_cur_sq"),
                             self.rd("rc_players")))


def sq(name):
    return (8 - int(name[1])) * 8 + (ord(name[0]) - ord("a"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", choices=sorted(MACHINES), default="vga")
    ap.add_argument("--boot")
    ap.add_argument("--out", default="build/rcqa")
    ap.add_argument("--tag")
    ap.add_argument("--disk", help="B: image (default: the adapter's roboches disk)")
    ap.add_argument("--map", help="the package's NASM map (default build/roboches.map)")
    ap.add_argument("--wav", help="record the machine's sound: MARTYPC_WAV=WAV "
                    "writes WAV.pc_speaker.wav")
    ap.add_argument("--moves-only", action="store_true",
                    help="stop after the capture (timing runs)")
    a = ap.parse_args()
    global MAP
    if a.map:
        MAP = a.map
    machine, boot, disk = MACHINES[a.adapter]
    boot = a.boot or boot
    disk = a.disk or disk
    if not boot:
        raise SystemExit("rcqa: --adapter ega needs --boot <VIDEO=ega tree's image>")
    os.makedirs(a.out, exist_ok=True)
    tag = a.tag or a.adapter
    if a.wav:
        os.environ["MARTYPC_WAV"] = os.path.abspath(a.wav)

    with os88ui.boot(os.path.join(ROOT, boot), apps=os.path.join(ROOT, disk),
                     machine=machine) as ui:
        ui.open_drive("B")
        win = ui.open("ROBOCHES.O88")
        ui.still()
        rc = RC(ui, win, a.out, tag)
        rc.shot("open")

        ui.menu_pick("Game", "2 Players")
        ui.still()
        rc.move("e2", "e4")
        rc.move("d7", "d5")
        rc.shot("opening")
        rc.move("e4", "d5", shots_in_battle=(4, 9, 14, 19))
        ui.m.run()
        ui.still()
        rc.shot("after_capture")
        if a.moves_only:
            print("rcqa: %s moves OK" % tag)
            return

        # panel buttons by click: INV on, then off
        x, y = button_xy(rc, 4)
        ui.m.run()
        ui.mo.click(x, y)
        rc.settled("rc_invert", 1)
        rc.shot("inverted")
        ui.m.run()
        ui.mo.click(x, y)
        rc.settled("rc_invert", 0)

        # full screen via F, then back with Esc
        rc.key("KeyF")
        rc.settled("rc_fs", 1)
        rc.shot("fullscreen")
        rc.key("Escape")
        rc.settled("rc_fs", 0)
        rc.shot("windowed")
    print("rcqa: %s OK" % tag)


def button_xy(rc, i):
    """Screen centre of panel button i, from the package's own layout."""
    hx = os88marty._u16(rc.rd("rc_hud_x", 2))
    cy = os88marty._u16(rc.rd("rc_cy0", 2))
    by = os88marty._u16(rc.rd("rc_h_btn_y", 2))
    col, row = i % 3, i // 3
    return hx + 4 + col * 40 + 18, cy + by + row * 20 + 7


if __name__ == "__main__":
    main()
