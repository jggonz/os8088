#!/usr/bin/env python3
"""xmpause.py - qa3-09: the radio across disk work, on the 4.77 MHz VGA XT.

The radio's state (xa_st: PLAY 1 / PAUSE 2) is sampled every 5 guest ms
while the editor:
  1. changes nothing on disk - switches the palette tabs, opens and closes
     Settings: the radio must never pause;
  2. opens Change Space (the thumbnail read) and, 3 s later, picks a room
     (the load after the choice): one pause, no "blip" - no PLAY run shorter
     than BLIP_MS between two pauses - and the radio back at the end;
  3. does the same with a dawdle (the selector left open 20 s): the
     thumbnail read pauses, the radio resumes once the selector has sat
     about 2 s idle (DECISIONS: the dawdle adjustment), and the pick pauses
     it once more for the load - two pauses with music between.
DECISIONS qa3-09: clean pause, no blips, resume at position, no pause on a
no-disk screen change.

    python3 tests/xmrt/xmpause.py [--out JSON]
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]
import os88marty as M  # noqa: E402
import os88ui  # noqa: E402
from os88mouse import Mouse  # noqa: E402
from xmdrive import Drive, symbols, guest, A_TAB, S_SPACE, S_EDIT  # noqa: E402

PLAY, PAUSE = 1, 2
busy = []                               # per sample: drawing or loading (the dawdle check)
STEP_MS = 5
BLIP_MS = 600


def sample(D, m, secs, log, until=None):
    """xa_st every STEP_MS for secs guest seconds - or until `until()` holds
    (checked every 40 samples, then 2 s more) - with no unsampled gap"""
    cyc = int(M.GUEST_HZ * STEP_MS / 1000)
    n = int(secs * 1000 / STEP_MS)
    t0 = len(log)
    i = 0
    while i < n:
        m.advance(cycles=cyc)
        log.append(D.word("_xa_st") & 0xFF)
        busy.append(D.word("_xt_qn") != 0 or D.word("_xt_loading") != 0)
        i += 1
        if until and i % 40 == 0 and until():
            until = None
            n = i + int(2000 / STEP_MS)
    m.run()
    return log[t0:]


def click_card(D, mo, n):
    """a selector card, by the mouse alone (no settle: the sampler runs the guest)"""
    wd = D.find(7, n)
    mo.click(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2)


def runs(seq):
    """[(state, length_ms)] of consecutive samples"""
    out = []
    for s in seq:
        if out and out[-1][0] == s:
            out[-1][1] += STEP_MS
        else:
            out.append([s, STEP_MS])
    return out


def verdict(name, seq, expect_pause):
    r = runs(seq)
    pauses = sum(1 for s_, _ in r if s_ == PAUSE)
    inner = [ln for i, (s_, ln) in enumerate(r) if s_ == PLAY and 0 < i < len(r) - 1]
    blips = [ln for ln in inner if ln < BLIP_MS]
    end = seq[-1] if seq else None
    ok = (pauses >= 1 if expect_pause else pauses == 0) and not blips and end == PLAY
    print("  %-26s pauses %d, play runs between pauses %s ms, blips %s, ends %s: %s"
          % (name, pauses, inner, blips, {1: "PLAY", 2: "PAUSE"}.get(end, end), "OK" if ok else "FAIL"))
    return dict(runs=r, pauses=pauses, blips=blips, end=end, ok=ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--out", default=os.path.expanduser("~/Repos/xmastree-logs/rt-pause.json"))
    a = ap.parse_args()
    os.chdir(ROOT)
    S = symbols()
    rep = {}
    with os88ui.boot("build/os8088.img", apps="build/xmsynth/xmtest-good.img", machine=a.machine) as ui:
        m = ui.m
        ui.open_drive("B")
        w = ui.open("XMASTREE.O88")
        mo = Mouse(marty=m)
        D = Drive(ui, w, S, mo)
        D.to_editor(1, 1)
        M.until(m, lambda _: D.word("_xa_st") & 0xFF == PLAY and D.word("_xt_qn") == 0, "the radio", guest=120)
        guest(m, 3)
        # 1. no disk: tabs and a dialog
        log = []
        for t in (1, 2, 0):
            D.click(A_TAB, t, settle=0.2)
            sample(D, m, 1.5, log)
        ui.menu_pick("File", "Settings...")
        sample(D, m, 3, log)
        m.key("Escape")
        sample(D, m, 3, log)
        rep["no_disk"] = verdict("no disk (tabs, Settings)", log, False)
        # 2. Change Space, a choice 3 s later: the thumbnail read and the load
        log = []
        ui.menu_pick("Decorate", "Change Space...")
        sample(D, m, 30, log, until=lambda: D.scr() == S_SPACE and D.find(7, 0) is not None)
        cur = D.word("_xu_selroom")
        card = 2 if cur != 3 else 3
        click_card(D, mo, card)
        sample(D, m, 0.3, log)
        click_card(D, mo, card)
        sample(D, m, 120, log, until=lambda: D.scr() == S_EDIT and D.word("_xt_qn") == 0)
        sample(D, m, 3, log)
        rep["change_quick"] = verdict("Change Space, quick pick", log, True)
        # 3. a dawdle: the selector open 20 s, then a pick
        log = []
        del busy[:]
        ui.menu_pick("Decorate", "Change Space...")
        sample(D, m, 20, log)
        if D.word("_xu_selroom") == 1:
            click_card(D, mo, 1)              # (room 1 is current: pick another)
            sample(D, m, 0.3, log)
            click_card(D, mo, 1)
        else:
            click_card(D, mo, 0)
            sample(D, m, 0.3, log)
            click_card(D, mo, 0)
        sample(D, m, 120, log, until=lambda: D.scr() == S_EDIT and D.word("_xt_qn") == 0)
        sample(D, m, 3, log)
        v = verdict("Change Space, a dawdle", log, True)
        r = v["runs"]
        # a browse: the selector's thumbnail read pauses, the radio resumes
        # once the selector has sat 2 s (36 ticks) idle after its repaint,
        # the pick pauses it once more for the load
        b = busy[len(busy) - len(log):]
        k = next((i for i in range(1, len(log)) if log[i - 1] == PAUSE and log[i] == PLAY), None)
        idle_ms = None
        if k is not None:
            j = k - 1
            while j >= 0 and not b[j]:
                j -= 1
            idle_ms = (k - 1 - j) * STEP_MS
        play = next((ln for s_, ln in r[1:-1] if s_ == PLAY), 0)
        v["resume_after_idle_ms"], v["browse_play_ms"] = idle_ms, play
        v["browse_ok"] = v["pauses"] == 2 and idle_ms is not None and 1800 <= idle_ms <= 2600 and play >= 5000
        print("  %-26s resumed %s ms after the selector went idle, music while browsing %d ms, 2 pauses: %s"
              % ("", idle_ms, play, v["browse_ok"]))
        v["ok"] = v["ok"] and v["browse_ok"]
        rep["change_dawdle"] = v
        m.pause()
    fails = [k for k, v in rep.items() if not v["ok"]]
    rep["fails"] = fails
    json.dump(rep, open(a.out, "w"), indent=1)
    print("fails:", fails, "wrote", a.out)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
