#!/usr/bin/env python3
"""xmastreeqa_cga4 - QA 2's session for XMASCGA.O88, the full-screen colour
CGA program (XMASTREE-SPEC 14), from the INSTALLED disk set.

    python3 tests/xmastreeqa_cga4.py --env cga|vga|mega|herc [--steps ...]

  launch     the Disk window opens XMASCGA.O88 (heap snapshot first); on
             Hercules the refusal toast is the whole run
  welcome    the SPEC.md 53 bracket in CGA 320x200, palette 0 high: the
             colours on the glass are checked against the four
  rooms      Enter: the space picker, page 1 and (PgDn) page 2, London's
             preview (an insert-disk prompt answered by inserting the disk
             that holds XMCGA.XPK, shot first)
  trees      the tree picker, both pages, a tree chosen -> the editor
  place      a bauble by KEYS (Enter on the strip, arrows, Enter), a gift by
             MOUSE (the strip's Room tab, the pointer moved by the mouse)
  effects    Scene tab: fire and snow on, 3 s, both off
  save       Ctrl+S, a typed name, Enter; then Esc to the Welcome and Open
             (the slot loaded back), Settings, Help
  leave      Ctrl+Q, Leave: the desktop back - compared with the picture
             taken before launch; claims after against claims before
  handoff    (env vga) from XMASTREE's Decorate > Colour CGA Screen and back

QA lane (qa2). Shots in DIR (default build/xmqa2/cga4-<env>).
"""
import argparse
import json
import os
import shutil
import struct
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests")]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
import xmascga4  # noqa: E402  (its symbols(): the map of build/xmascga.bin)
from xmastreeqa_adapt import heap, ours, SET360, SET144  # noqa: E402

CGA4 = {(0, 0, 0), (85, 255, 85), (255, 85, 85), (255, 255, 85)}
S_WELCOME, S_ROOMS, S_TREES, S_EDIT, S_CELEB, S_SLOTS, S_SETT, S_HELP, S_ASK = range(9)
ENVS = {
    "cga": dict(emu="marty", machine="os8088_5150_cga_gla", image="os8088-360.img", set=SET360),
    "herc": dict(emu="marty", machine="os8088_5150_herc_gla", image="os8088-360.img", set=SET360),
    "vga": dict(emu="qemu", machine="os8088_xt_vga", image="os8088.img", set=SET144),
    "mega": dict(emu="86box", machine="os8088_xt_vga", image="mega.img", set=SET144, mega=True),
}
T0 = time.monotonic()


class C:
    def __init__(self, ui, sym, out, dset, disks):
        self.ui, self.m, self.sym, self.out = ui, ui.m, sym, out
        self.dset, self.disks, self.inB = dset, disks, disks[dset["prog"]]
        self.win = None
        self.res, self.log = {}, []

    def say(self, msg):
        line = "%7.1f %s" % (time.monotonic() - T0, msg)
        print(line, flush=True)
        self.log.append(line)

    def word(self, name):
        return struct.unpack("<h", M.pkg_read(self.m, self.win, self.sym[name], 2))[0]

    def g(self, secs):
        M.guest_sleep(self.m, secs)

    def until(self, cond, what, secs=60.0):
        t = 0.0
        while t < secs:
            try:
                if cond():
                    return t
            except M.MartyError:
                pass
            self.g(0.2)
            t += 0.2
        self.shot("FAIL-" + what.replace(" ", "_")[:40])
        raise SystemExit("qa2 cga4: FAIL - %s not within %.0f guest s (screen %s ask %s)" % (
            what, secs, self.word("_xc_screen"), self.word("_xc_ask")))

    def drained(self, what, secs=90.0):
        self.until(lambda: self.word("_xc_qn") == 0 and (self.g(0.3) or self.word("_xc_qn") == 0),
                   what + " drained", secs)

    def key(self, name, n=1):
        for _ in range(n):
            self.ui.press(name, done=False)
            self.g(0.12)

    def ctrl(self, name):
        self.m.key("ControlLeft", up=False)
        self.ui.press(name, done=False)
        self.m.key("ControlLeft", down=False)
        self.g(0.2)

    def shot(self, name):
        try:
            w, h, data = self.m.fbuf()
            M.write_png_rgb(os.path.join(self.out, name + ".png"), w, h, data)
            cols = {tuple(data[i:i + 3]) for i in range(0, len(data), 3)}
            self.say("shot %s (%dx%d, %d colours)" % (name, w, h, len(cols)))
            return w, h, cols
        except Exception as e:
            self.say("shot %s FAILED: %s" % (name, e))
            return 0, 0, set()

    def swap_to(self, img):
        if self.inB == img:
            return
        self.m.pause()
        self.m.flush(1, self.inB)
        self.m.mount(1, img)
        self.m.run()
        self.say("swapped B: %s -> %s" % (os.path.basename(self.inB), os.path.basename(img)))
        self.inB = img
        self.g(2.5)

    def disk_prompt(self, tag):
        """the ask box is the insert-disk prompt: shoot, insert, Retry"""
        n = 0
        while self.word("_xc_ask") == 7 and n < 3:      # XC_A_DISK
            n += 1
            self.drained("the prompt")
            self.shot("disk-prompt-%s-%d" % (tag, n))
            self.say("insert-disk prompt (%s)" % tag)
            self.swap_to(self.disks[self.dset["XMCGA.XPK"]])
            self.key("Enter")                           # Retry (the first answer)
            self.g(2)
            self.until(lambda: self.word("_xt_loading") == 0 if "_xt_loading" in self.sym else True,
                       "the retried read", 120)
        return n

    def mouse_to(self, x, y):
        """a 320x200 point: the kernel's pointer space is the desktop's"""
        w, h = self.res["video"]
        self.ui.mo.to(x * w // 320 + w // 640, y * h // 200 + max(h // 400, 0))


def leave(c, ui, out, before_desk, h0, tag):
    c.ctrl("KeyQ")
    gone = False
    for _ in range(40):
        try:
            if c.word("_xc_ask") != 0:
                break
        except M.MartyError:
            gone = True
            break
        c.g(0.25)
    if not gone:
        try:
            if c.word("_xc_ask") != 0:
                c.drained("the leave box")
                c.shot("leave-ask" + tag)
                c.key("ArrowRight")             # "Leave"
                c.key("Enter")
        except M.MartyError:
            pass
    M.guest_sleep(ui.m, 5)
    w, h, data = ui.m.fbuf()
    M.write_png_rgb(os.path.join(out, "desktop-after%s.png" % tag), w, h, data)
    diff = sum(1 for i in range(0, min(len(data), len(before_desk)), 3)
               if data[i:i + 3] != before_desk[i:i + 3])
    c.res["desktop_pixels_changed" + tag] = diff
    c.say("desktop after leave %dx%d, %d pixels differ from before launch" % (w, h, diff))
    waited = 0
    while True:
        M.guest_sleep(ui.m, 2)
        waited += 2
        left = ours(h0, heap(ui))
        if not left or waited >= 20:
            break
    c.res["claims_after" + tag] = left
    c.say("claims left%s: %s" % (tag, left))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", required=True, choices=sorted(ENVS))
    ap.add_argument("--out")
    ap.add_argument("--steps", default="panels,rooms,trees,place,effects,save,leave,reload")
    a = ap.parse_args()
    cfg = ENVS[a.env]
    os.environ["OS88_EMU"] = "" if cfg["emu"] == "marty" else cfg["emu"]
    if cfg.get("mega"):
        os.environ["OS88_MEGA"] = "1"
        os.environ["OS88_MEGA_EMU"] = "86box"
    out = os.path.abspath(a.out or os.path.join(ROOT, "build", "xmqa2", "cga4-" + a.env))
    os.makedirs(out, exist_ok=True)
    os.chdir(ROOT)
    steps = a.steps.split(",")
    sym = xmascga4.symbols()
    dset = cfg["set"]
    disks = {}
    for img in sorted(set(dset.values())):
        disks[img] = os.path.join(out, img)
        shutil.copyfile(os.path.join(ROOT, "build", img), disks[img])
    res = {"env": a.env}
    try:
        with os88ui.boot(os.path.join(ROOT, "build", cfg["image"]), apps=disks[dset["prog"]],
                         machine=cfg["machine"], quick=True) as ui:
            c = C(ui, sym, out, dset, disks)
            c.res = res
            res["video"] = (ui._word("vid_w"), ui._word("vid_h"))
            ui.open_drive("B")
            M.guest_sleep(ui.m, 2)
            w, h, data = ui.m.fbuf()
            M.write_png_rgb(os.path.join(out, "desktop-before.png"), w, h, data)
            before_desk = data
            h0 = heap(ui)
            if a.env == "herc":
                try:
                    ui.open("XMASCGA.O88", expect="none")
                except Exception as e:
                    c.say("open: %s" % e)
                t = ui.wait_toast(limit=20)
                res["refusal_toast"] = ui.toast()
                c.say("toast: %r (%r)" % (res["refusal_toast"], t))
                ww, hh, dd = ui.m.fbuf()
                M.write_png_rgb(os.path.join(out, "refusal.png"), ww, hh, dd)
                M.guest_sleep(ui.m, 3)
                res["claims_after"] = ours(h0, heap(ui))
                return
            c.win = ui.open("XMASCGA.O88")
            c.until(lambda: c.word("_xc_vseg") == -0x4800 or (cfg.get("mega") and c.word("_xc_vseg") != 0),
                    "the CGA 320x200 bracket", 120)      # kern_mega: a selector, not B800
            res["vseg"] = "%04X" % (c.word("_xc_vseg") & 0xFFFF)
            c.until(lambda: c.word("_xc_screen") == S_WELCOME, "Welcome", 60)
            c.drained("Welcome")
            ww, hh, cols = c.shot("welcome")
            res["mode"] = "%dx%d" % (ww, hh)
            res["stray_colours"] = sorted(cols - CGA4)
            c.say("mode %s, colours off palette 0 high: %s" % (res["mode"], res["stray_colours"]))
            if "panels" in steps:
                c.key("ArrowDown", 2)                   # Settings (Continue is skipped)
                c.key("Enter")
                c.until(lambda: c.word("_xc_screen") == S_SETT, "Settings")
                c.drained("Settings")
                c.shot("settings")
                c.key("Escape")
                c.until(lambda: c.word("_xc_screen") == S_WELCOME, "Welcome after Settings")
                c.key("ArrowDown")                      # Help
                c.key("Enter")
                c.until(lambda: c.word("_xc_screen") == S_HELP, "Help")
                c.drained("Help")
                c.shot("help-1")
                c.key("PageDown")
                c.g(1)
                c.drained("Help 2")
                c.shot("help-2")
                c.key("Escape")
                c.until(lambda: c.word("_xc_screen") == S_WELCOME, "Welcome after Help")
                c.key("ArrowUp", 3)                     # back to New scene
                c.drained("Welcome")
            if "rooms" in steps:
                c.key("Enter")                          # New scene
                c.until(lambda: c.word("_xc_screen") == S_ROOMS, "the room picker")
                c.g(1.5)
                res["prompts_rooms"] = c.disk_prompt("rooms")
                c.drained("the room picker")
                c.shot("rooms-p1")
                c.key("PageDown")
                c.g(1.5)
                c.disk_prompt("rooms-p2")
                c.drained("room picker page 2")
                c.shot("rooms-p2")
                c.key("PageUp")
                c.key("ArrowDown", 3)                   # London
                c.until(lambda: c.word("_xc_pre_id") == 4, "London's preview", 60)
                c.drained("London's preview")
                c.shot("rooms-london")
                c.key("Enter")
                c.until(lambda: c.word("_xc_screen") == S_TREES or c.word("_xc_ask") == 7, "the tree picker")
                c.disk_prompt("trees")
                c.until(lambda: c.word("_xc_screen") == S_TREES, "the tree picker")
            if "trees" in steps:
                c.g(1.5)
                c.drained("the tree picker")
                c.shot("trees-p1")
                c.key("PageDown")
                c.g(1.5)
                c.drained("tree picker page 2")
                c.shot("trees-p2")
                c.key("PageUp")
                c.key("ArrowDown", 5)                   # Snowy Fir
                c.until(lambda: c.word("_xc_pre_id") == 6, "Snowy Fir's preview", 60)
                c.drained("the tree preview")
                c.shot("trees-snowy")
                c.key("Enter")
                c.until(lambda: c.word("_xc_screen") == S_EDIT or c.word("_xc_ask") == 7, "the editor", 120)
                c.disk_prompt("editor")
                c.until(lambda: c.word("_xc_screen") == S_EDIT, "the editor", 120)
                c.drained("the editor", 120)
                c.shot("editor-bare")
            if "place" in steps:
                c.shot("strip-tree")                    # the strip is up, focus on the bauble
                n0 = c.word("_xt_nitems") & 0xFF
                c.key("Enter")                          # pick: the strip hides
                c.drained("the strip hiding")
                px, py = c.word("_xc_px"), c.word("_xc_py")
                tx, ty = 104, 104                       # London's tree spot, Snowy Fir's canopy
                c.key("ArrowRight" if tx > px else "ArrowLeft", abs(tx - px) // 4)
                c.key("ArrowDown" if ty > py else "ArrowUp", abs(ty - py) // 4)
                c.drained("the pointer")
                c.shot("placing-bauble")
                c.key("Enter")
                c.drained("the placement")
                res["bauble_by_keys"] = (c.word("_xt_nitems") & 0xFF) - n0
                c.say("bauble by keys: %d placed at pointer %d,%d" % (
                    res["bauble_by_keys"], c.word("_xc_px"), c.word("_xc_py")))
                c.shot("placed-bauble")
                c.key("Escape")
                c.key("Digit2")                         # the Room tab: Box gift first
                c.drained("the Room tab")
                c.shot("strip-room")
                c.key("Enter")
                c.drained("the strip hiding")
                n0 = c.word("_xt_nitems") & 0xFF
                c.mouse_to(200, 168)
                c.g(0.8)
                c.drained("the pointer")
                c.shot("placing-gift")
                c.ui.mo.click(*c.ui.mo.where())
                c.g(1)
                c.drained("the gift placement")
                res["gift_by_mouse"] = (c.word("_xt_nitems") & 0xFF) - n0
                c.say("gift by mouse: %d placed" % res["gift_by_mouse"])
                c.key("Escape")
                c.shot("placed-gift")
            if "effects" in steps:
                c.key("Digit4")                         # the Scene tab
                c.drained("the Scene tab")
                c.shot("strip-scene")
                fx0 = c.word("_xt_fx") & 0xFF
                c.key("Enter")                          # Fire
                c.key("ArrowRight")
                c.key("Enter")                          # Snow
                c.g(1)
                res["fx_on"] = "%02X->%02X" % (fx0, c.word("_xt_fx") & 0xFF)
                c.key("Tab")                            # strip away
                c.g(3)
                c.shot("fire-snow")
                c.key("Tab")
                c.g(1)
                c.key("ArrowLeft")
                c.key("Enter")
                c.key("ArrowRight")
                c.key("Enter")
                c.g(1)
                res["fx_off"] = "%02X" % (c.word("_xt_fx") & 0xFF)
                c.say("effects: on %s, off %s" % (res["fx_on"], res["fx_off"]))
                c.key("Tab")
                c.drained("effects off", 120)
            if "save" in steps:
                c.ctrl("KeyS")
                c.until(lambda: c.word("_xc_screen") == S_SLOTS, "the save slots")
                c.drained("the save slots")
                for _ in range(16):
                    c.key("Backspace")
                c.m.type_text("QA2 CGA")
                c.g(1)
                c.drained("the name")
                c.shot("save-slots")
                c.key("Enter")
                c.g(4)
                if c.word("_xc_ask"):
                    c.shot("save-ask")
                    c.key("Enter")
                    c.g(3)
                c.drained("after save")
                c.shot("after-save")
                res["after_save_screen"] = c.word("_xc_screen")
                res["saved_rev"] = [c.word("_xt_rev"), c.word("_xt_saved_rev")]
                c.say("after save: screen %d rev %s" % (res["after_save_screen"], res["saved_rev"]))
                if c.word("_xc_screen") != S_EDIT:
                    c.key("Escape")
                    c.g(1)
                # back to Welcome via the Menu tab is long; use Esc from a picker? Ctrl+Q asks.
            if "leave" in steps:
                leave(c, ui, out, before_desk, h0, "")
            if cfg["emu"] == "marty":
                ui.m.pause()
                ui.m.flush(1, c.inB)
                ui.m.run()
                import os88flush
                res["appdata"] = {}
                for img, path in disks.items():
                    v = os88flush.Volume(open(path, "rb").read(), img)
                    try:
                        res["appdata"][img] = v.names("SYSTEM/APPDATA")
                    except Exception as e:
                        res["appdata"][img] = "unreadable: %s" % e
                    c.say("%s APPDATA %s" % (img, res["appdata"][img]))
            if "reload" in steps:
                M.guest_sleep(ui.m, 3)
                if cfg["emu"] == "marty":
                    c.swap_to(disks[dset["prog"]])      # the disk the program was started from
                ui.open_drive("B")
                c.win = ui.open("XMASCGA.O88")
                c.until(lambda: c.word("_xc_vseg") == -0x4800, "the bracket again", 120)
                c.until(lambda: c.word("_xc_screen") == S_WELCOME, "Welcome again", 60)
                c.drained("Welcome again")
                c.shot("welcome-2")
                c.key("ArrowDown", 1)                   # Open a saved scene (the cursor starts on Continue)
                c.key("Enter")
                c.until(lambda: c.word("_xc_screen") == S_SLOTS, "the open slots")
                c.drained("the open slots")
                c.shot("open-slots")
                c.key("Enter")                          # slot 1
                c.g(3)
                c.disk_prompt("reload")
                c.g(2)
                if c.word("_xc_screen") != S_EDIT:
                    c.shot("open-slot1-result")
                    res["reload"] = "slot 1 did not open (screen %d)" % c.word("_xc_screen")
                    c.say(res["reload"])
                    c.key("Escape")
                    c.g(1)
                    c.key("Escape")
                    leave(c, ui, out, before_desk, h0, "-2")
                    raise SystemExit(0)
                c.until(lambda: c.word("_xc_screen") == S_EDIT, "the loaded scene", 120)
                c.drained("the loaded scene", 120)
                res["reloaded_items"] = c.word("_xt_nitems") & 0xFF
                res["reloaded_room_tree"] = [c.word("_xt_room") & 0xFF, (c.word("_xt_room") >> 8) & 0xFF]
                c.say("reloaded: %d items, room/tree %s" % (res["reloaded_items"], res["reloaded_room_tree"]))
                c.shot("reloaded")
                leave(c, ui, out, before_desk, h0, "-2")
            res["log"] = c.log
            res["status"] = "COMPLETED"
    finally:
        with open(os.path.join(out, "result.json"), "w") as f:
            json.dump(res, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != "log"}, indent=1, default=str))


if __name__ == "__main__":
    main()
