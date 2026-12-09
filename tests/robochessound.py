#!/usr/bin/env python3
"""RobotChess's sound routes on MartyPC's 4.77 MHz XT (SPEC.md 142.5, 142.6).

    make robochesdisk && python3 tests/robochessound.py --route sb
    python3 tests/robochessound.py --route fm      # the same XT, DSP removed
    python3 tests/robochessound.py --route spk     # no card at all

SB, on os8088_xt_vga_sb (DSP 2.01 and an OPL2, SOUND.DRV from the system
disk): the mixer is up and both banks are fetched; a robot's select line
plays through the DSP and the desktop does NOT freeze for it - a key pressed
while the stream sounds moves the cursor at once (the speaker's clip would
hold the UI task for the clip's 0.63 s, SPEC.md 34.4); a capture's Battle
Stage frames advance while its attack line and effects play; the stream is
closed again once the board has been quiet SBMIX_LINGER ticks, giving the
card back; and the capture's Sound Blaster sink carries the sound, the
speaker's none of the voices.

FM, the same machine with its Sound Blaster removed (an AdLib alone): no
mixer and no effects bank; the select claims one OPL2 channel for the
effects' instruments, and the voices are the speaker's.

SPK, os8088_xt_vga: no card - no mixer, no FM, no effects bank, and the
voices still play through the speaker as they always did.

Every wait is on guest state read through build/roboches.map, never host time.
The deliberate failure: `--route sb --break-route` clears rc_sbm in the guest
once the route is chosen, so a Sound Blaster machine speaks through the
speaker. The key's latency, the battle's frames and the card's capture must
then fail.
"""
import argparse
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import os88ui, os88marty, sndcheck  # noqa: E402

MAP = ROOT / "build/roboches.map"
MODE_IDLE, MODE_WALK, MODE_BATTLE = 0, 1, 2
XT_HZ = 4772728.0
FRAME = 79545                   # one 60 Hz frame of the XT's clock, in cycles


def symbols():
    out = {}
    for line in open(MAP):
        m = re.match(r"\s+([0-9A-F]+)\s+([0-9A-F]+)\s+((?:rc|sbmix)[\w.]+)\s*$", line)
        if m:
            out[m.group(3)] = int(m.group(2), 16)
    return out


def sq(name):
    return (8 - int(name[1])) * 8 + (ord(name[0]) - ord("a"))


class RC:
    def __init__(self, ui, win):
        self.ui, self.m, self.win = ui, ui.m, win
        self.sym = symbols()

    def b(self, name):
        return os88marty.pkg_read(self.m, self.win, self.sym[name], 1)[0]

    def w(self, name):
        return os88marty._u16(os88marty.pkg_read(self.m, self.win, self.sym[name], 2))

    def t(self):
        return self.m.status()["cycles"] / XT_HZ

    def run_until(self, pred, what, frames=2, limit=3000):
        for _ in range(limit):
            if pred():
                return
            self.m.advance(cycles=frames * FRAME)   # the guest's clock
        diag = {n: self.b(n) for n in ("rc_sel_sq", "rc_cur_sq", "rc_sbm",
                                       "sbmix_live", "rc_sound", "rc_mode")}
        diag.update({n: hex(self.w(n)) for n in ("sbmix_tot", "sbmix_why", "rc_sfx_seg",
                                                 "rc_cue_req", "rc_say_req")})
        raise SystemExit("robochessound: timed out waiting for %s: %r" % (what, diag))

    def lat(self, name):
        """A key's latency, press to cursor moved, in guest ms. On this XT
        an idle board answers in about 800 ms (the harness's own press and
        the cell repaints): only a DIFFERENCE from that means anything."""
        before = self.b("rc_cur_sq")
        t0 = self.t()
        self.m.run()
        self.ui.press(name, done=False)
        self.run_until(lambda: self.b("rc_cur_sq") != before, "the cursor",
                       frames=1)
        return (self.t() - t0) * 1000

    def key(self, name):
        self.m.run()
        self.ui.press(name)

    def goto(self, s):
        cur = self.b("rc_cur_sq")
        r0, c0, r1, c1 = cur // 8, cur % 8, s // 8, s % 8
        for _ in range(abs(r1 - r0)):
            self.key("ArrowDown" if r1 > r0 else "ArrowUp")
        for _ in range(abs(c1 - c0)):
            self.key("ArrowRight" if c1 > c0 else "ArrowLeft")
        if self.b("rc_cur_sq") != s:
            raise SystemExit("robochessound: cursor at %d, wanted %d"
                             % (self.b("rc_cur_sq"), s))

    def move(self, a, z, watch=None):
        turn = self.b("rc_turn")
        self.goto(sq(a))
        self.key("Enter")
        self.goto(sq(z))
        self.m.run()
        self.ui.press("Enter", done=not watch)   # a watcher sees it happen
        for _ in range(8000):
            if watch:
                watch(self)
            if self.b("rc_mode") == MODE_IDLE and self.b("rc_turn") != turn:
                return
            self.m.advance(cycles=2 * FRAME)
        raise SystemExit("robochessound: move %s-%s never finished" % (a, z))


@contextmanager
def adlib_only():
    """A private copy of os8088_xt_vga_sb with its Sound Blaster removed
    (tests/drmario_audio.py's adlib_run, which this mirrors)."""
    base = Path(os88marty.base_run_dir())
    with tempfile.TemporaryDirectory(prefix="rc-adlib-", dir=ROOT / "build") as td:
        root = Path(td)
        for p in base.iterdir():
            if p.name not in ("configs", "media"):
                (root / p.name).symlink_to(p)
        shutil.copytree(base / "configs", root / "configs")
        for p in (root / "configs").rglob("*.toml"):
            text = p.read_text()
            start = text.find('name = "os8088_xt_vga_sb"')
            if start < 0:
                continue
            end = text.find("\n[[machine]]", start)
            end = len(text) if end < 0 else end
            section = re.sub(r'    \[\[machine.sound\]\]\n    type = "SoundBlaster"\n'
                             r'(?:    [^\n]*\n)*', "", text[start:end])
            p.write_text(text[:start] + section + text[end:])
        (root / "media").mkdir()
        (root / "media/hdds").mkdir()
        for p in (base / "media").iterdir():
            if p.name not in ("floppies", "hdds"):
                (root / "media" / p.name).symlink_to(p)
        yield dict(run_dir=str(root))


def sinks(prefix):
    """{sink: (peak, seconds active)} of MartyPC's captures."""
    out = {}
    for p in Path(prefix).parent.glob(Path(prefix).name + ".*.wav"):
        rate, mono, dur = sndcheck.load(str(p))
        # one OPL channel peaks near 0.12 in MartyPC's mix, so its gate is
        # -27 dB under that; the DSP and the speaker play at full scale
        gate = 0.005 if "adlib" in p.name else 0.02
        active = sum(1 for _, r in sndcheck.block_rms(mono, rate) if r > gate)
        out[p.name.split(".")[-2]] = (max(map(abs, mono), default=0.0),
                                      active * sndcheck.BLOCK_MS / 1000.0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", choices=("sb", "fm", "spk"), default="sb")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="print the capture's (time, mode, frame, stream) trace")
    ap.add_argument("--break-route", action="store_true",
                    help="the deliberate failure: the speaker's route on a card")
    a = ap.parse_args()
    machine = "os8088_xt_vga" if a.route == "spk" else "os8088_xt_vga_sb"
    out = ROOT / "build/robochessound"
    out.mkdir(parents=True, exist_ok=True)
    wav = out / ("rc-" + a.route)
    for old in out.glob(wav.name + ".*.wav"):
        old.unlink()
    os.environ["MARTYPC_WAV"] = str(wav)
    kw = {}
    ctx = adlib_only() if a.route == "fm" else None
    if ctx:
        kw = ctx.__enter__()
    try:
        run(a, machine, kw)
    finally:
        if ctx:
            ctx.__exit__(None, None, None)
    got = sinks(str(wav))
    print("robochessound: captures", {k: ("peak %.2f" % p, "%.1fs" % s)
                                      for k, (p, s) in got.items()})
    if a.route == "sb":
        sb = got.get("sound_blaster", (0, 0))
        assert sb[0] > 0.1 and sb[1] > 1.5, "the DSP sounded too little: %r" % (sb,)
        spk = got.get("pc_speaker", (0, 0))
        assert spk[1] < 0.3, "the voices went to the speaker: %r" % (spk,)
    elif a.route == "fm":
        fm = got.get("adlib_music_synthesizer", (0, 0))
        assert fm[0] > 0.05 and fm[1] > 1.0, "the FM effects sounded too little: %r" % (fm,)
        spk = got.get("pc_speaker", (0, 0))
        assert spk[1] > 0.4, "the voices did not play on the speaker: %r" % (spk,)
    else:
        spk = got.get("pc_speaker", (0, 0))
        assert spk[1] > 0.4, "the voices did not play on the speaker: %r" % (spk,)
    print("robochessound: %s OK" % a.route)


def run(a, machine, kw):
    img, disk = "build/os8088-360.img", "build/roboches360.img"
    with os88ui.boot(str(ROOT / img), apps=str(ROOT / disk), machine=machine,
                     **kw) as ui:
        ui.open_drive("B")
        win = ui.open("ROBOCHES.O88")
        ui.still()
        rc = RC(ui, win)
        route = dict(sbm=rc.b("rc_sbm"), fm=rc.b("rc_fm"),
                     vox=rc.w("rc_vox_seg"), sfx=rc.w("rc_sfx_seg"),
                     ring=rc.w("sbmix_seg"))
        print("robochessound: route", {k: hex(v) for k, v in route.items()})
        if a.route == "sb":
            assert route["sbm"] == 1 and route["ring"], "no mixer on a Sound Blaster"
            assert route["vox"] and route["sfx"], "a bank was not fetched"
        elif a.route == "fm":
            assert route["sbm"] == 0 and route["sfx"] == 0 and route["ring"] == 0
            assert route["fm"] == 1 and route["vox"], "no FM, or no voices"
        else:
            assert route["sbm"] == 0 and route["fm"] == 0 and route["sfx"] == 0
            assert route["vox"], "the voices were not fetched"

        if a.break_route:
            for n in ("rc_sbm", "rc_sfx_seg"):   # the cues route on the bank
                os88marty.pkg_write(rc.m, rc.win, rc.sym[n],
                                    b"\0" * (2 if n.endswith("seg") else 1))
            print("robochessound: --break-route: rc_sbm and rc_sfx_seg cleared "
                  "(meant to fail)")
        ui.menu_pick("Game", "2 Players")
        ui.still()
        idle = []
        for k in ("ArrowRight", "ArrowLeft"):  # the board's own latency
            idle.append(rc.lat(k))
            rc.m.run()
            ui.still()
        idle = max(idle)
        rc.goto(sq("e2"))
        rc.m.run()
        ui.press("Enter")                    # the Sentry Bot answers
        if a.route == "sb":
            rc.run_until(lambda: rc.b("sbmix_live") == 1, "the stream to open")
            dt = rc.lat("ArrowRight")           # while it speaks
            live = rc.b("sbmix_live") == 1
            print("robochessound: a key during the 630 ms line took %.0f ms, "
                  "idle %.0f ms; the stream still open: %s" % (dt, idle, live))
            # the speaker's clip would add the whole line (630 ms) to it
            assert live and dt < idle + 250, "the desktop waited for the clip"
            rc.m.run()
            ui.still()
            rc.key("ArrowLeft")
        elif a.route == "fm":
            rc.run_until(lambda: rc.b("rc_fmch") != 0xFF, "an FM channel")
            print("robochessound: FM channel %d" % rc.b("rc_fmch"))
        rc.m.run()
        ui.still()
        # e2-e4 (already selected: pick the target), d7-d5, e4xd5
        rc.goto(sq("e4"))
        rc.key("Enter")
        rc.run_until(lambda: rc.b("rc_mode") == MODE_IDLE and rc.b("rc_turn") != 0,
                     "e2-e4")
        rc.move("d7", "d5")
        seen = {"frames_while_live": 0}
        last = [None]

        trace = []

        def watch(r):
            st = (r.b("rc_mode"), r.b("rc_bat_frm"),
                  r.b("sbmix_live") if a.route == "sb" else 0,
                  r.w("rc_cue_req"), r.b("rc_say_req"), r.b("rc_sbm"),
                  r.w("sbmix_why") if a.route == "sb" else 0)
            if not trace or trace[-1][1:] != st:
                trace.append((round(r.t(), 2),) + st)
            f = r.b("rc_bat_frm") if r.b("rc_mode") == MODE_BATTLE else None
            if f is not None and f != last[0]:
                if last[0] is not None and a.route == "sb" and r.b("sbmix_live"):
                    seen["frames_while_live"] += 1
                last[0] = f
        rc.move("e4", "d5", watch=watch)
        print("robochessound: battle frames drawn while the stream played: %d"
              % seen["frames_while_live"])
        if a.verbose:
            print("robochessound: (t, mode, frame, live, cues, say, sbm, why)",
                  trace)
        if a.route == "sb":
            assert seen["frames_while_live"] >= 4, "the battle stood still for its sound"
            t0 = rc.t()
            rc.run_until(lambda: rc.b("sbmix_live") == 0, "the stream to close",
                         frames=6, limit=600)
            print("robochessound: stream closed %.2f s after the battle" % (rc.t() - t0))


if __name__ == "__main__":
    main()
