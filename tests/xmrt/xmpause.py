#!/usr/bin/env python3
"""xmpause.py - qa3-09: the radio across disk work, on the 4.77 MHz VGA XT.

The radio's state (xa_st: PLAY 1 / PAUSE 2) is sampled every 5 guest ms
while the editor:
  1. changes nothing on disk - switches the palette tabs, opens and closes
     Settings: the radio must never pause;
  2. opens Change Space: the pictures' read is ONE pause, and the radio is
     back within ~0.3 s of the read's end (not after the repaint);
  3. picks a room: the load's reads are ONE pause - no "blip", no PLAY run
     shorter than BLIP_MS between two pauses - back within ~0.3 s of the
     last read (RT-QUEUE section 5).
DECISIONS qa3-09: clean pause, no blips, resume at position, no pause on a
no-disk screen change. And no note inside a pause: the radio's meter xa_bits (gkm_level's answer each
tick - low byte: the voices that struck a note on the route since the last
tick) must stay 0 for every tick the player steps INSIDE a pause (gkm_last
moved since the pause began). Positive control: the same meter must see
notes while the radio plays.

The row `xmastreepause` (tests/suite.py) runs it as it stands; --negative
un-pauses the sequencer under the selector's pause (gkm_pz = 0 while xa_st
still says PAUSE), so notes strike inside it and the row must go red.

    python3 tests/xmrt/xmpause.py [--negative] [--out JSON]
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
from xmdrive import Drive, symbols, out_path, guest, need, APPS, A_TAB, S_SPACE, S_EDIT  # noqa: E402

PLAY, PAUSE = 1, 2
busy = []                               # per sample: drawing or loading
owe = []                                # per sample: a resume is owed (the disk work ended)
ldg = []                                # per sample: a pack load runs
hit = []                                # per sample: the last tick's meter says a note struck
tks = []                                # per sample: gkm_last, the tick the player last stepped at
NEG = {"on": False, "done": False}      # --negative: un-pause the sequencer once
STEP_MS = 5
BLIP_MS = 600
LAG_MS = 800        # 3 ticks + the strip in flight (a selector card is ~380 ms on the XT)
                    # + one dispatch when input is queued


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
        owe.append(D.word("_xt_mus_wait") != 0)
        ldg.append(D.word("_xt_loading") != 0)
        hit.append(D.bytes_("_xa_bits", 1)[0] != 0)
        tks.append(D.word("gkm_last"))
        if NEG["on"] and not NEG["done"] and log[-1] == PAUSE:
            M.Pkg(m, D.win).write(D.S["gkm_pz"], b"\0")
            NEG["done"] = True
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


def verdict(name, seq, expect_pause, one=False):
    r = runs(seq)
    pauses = sum(1 for s_, _ in r if s_ == PAUSE)
    inner = [ln for i, (s_, ln) in enumerate(r) if s_ == PLAY and 0 < i < len(r) - 1]
    blips = [ln for ln in inner if ln < BLIP_MS]
    end = seq[-1] if seq else None
    ok = (pauses >= 1 if expect_pause else pauses == 0) and not blips and end == PLAY
    # the resume's lag behind the disk work's end: the start of the last owed
    # run to the first PLAY after it; and whether the music came back while
    # the repaint was still draining (RT-QUEUE section 5: not after it)
    lag, early = None, None
    o = owe[len(owe) - len(seq):]
    bz = busy[len(busy) - len(seq):]
    k = None
    for i in range(1, len(o)):
        if o[i] and not o[i - 1]:
            k = i
    if o and o[0] and k is None:
        k = 0
    if k is not None:
        j = next((i for i in range(k, len(seq)) if seq[i] == PLAY), None)
        if j is not None:
            lag = (j - k) * STEP_MS
            early = any(bz[j:])
    if one:
        ok = ok and pauses == 1 and lag is not None and lag <= LAG_MS and early
    h = hit[len(hit) - len(seq):]
    tk = tks[len(tks) - len(seq):]
    # xa_bits is the answer of the last tick that RAN, and no tick runs while
    # task 0 is blocked in a read - so it can be the last answer from before
    # the pause, seconds old. A sample counts only once the player has
    # stepped inside this pause (gkm_last moved since the pause began, as of
    # the sample before, so the tick's meter read has followed it).
    notes, s0 = 0, None
    for i in range(len(seq)):
        if seq[i] != PAUSE:
            s0 = None
            continue
        if s0 is None:
            s0 = i
            continue
        if h[i] and tk[i - 1] != tk[s0]:
            notes += 1
    played = sum(1 for i in range(len(seq)) if h[i] and seq[i] == PLAY)
    ok = ok and notes == 0
    print("  %-26s pauses %d, play runs between pauses %s ms, blips %s, ends %s, back %s ms after the disk work, "
          "notes struck inside a pause %d (samples with a note while playing %d): %s"
          % (name, pauses, inner, blips, {1: "PLAY", 2: "PAUSE"}.get(end, end),
             "%s (during the repaint: %s)" % (lag, early), notes, played, "OK" if ok else "FAIL"))
    bzr = runs([int(x) for x in bz])
    ow = runs([int(x) for x in o])
    lg = runs([int(x) for x in ldg[len(ldg) - len(seq):]])
    return dict(notes_in_pause=notes, notes_playing=played, runs=r, busy_runs=bzr, owe_runs=ow, load_runs=lg, during_repaint=early, pauses=pauses, blips=blips, end=end, resume_lag_ms=lag, ok=ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="os8088_xt_vga_144")
    ap.add_argument("--apps", default=APPS)
    ap.add_argument("--negative", action="store_true", help="un-pause the sequencer inside a pause: must FAIL")
    ap.add_argument("--out", default=out_path("xmpause.json"))
    a = ap.parse_args()
    os.chdir(ROOT)
    need()
    S = symbols()
    rep = {}
    with os88ui.boot("build/os8088.img", apps=a.apps, machine=a.machine, quick=True) as ui:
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
            D.click(A_TAB, t, settle=0)
            guest(D.m, 0.2)
            sample(D, m, 1.5, log)
        ui.menu_pick("File", "Settings...")
        sample(D, m, 3, log)
        m.key("Escape")
        sample(D, m, 3, log)
        rep["no_disk"] = verdict("no disk (tabs, Settings)", log, False)
        if not rep["no_disk"]["notes_playing"]:       # the positive control: the meter sees notes
            print("  FAIL the note meter (xa_bits) saw no note in %d s of play: the in-pause check is blind"
                  % (len(log) * STEP_MS // 1000))
            rep["no_disk"]["ok"] = False
        # 2. Change Space: the selector's pictures are one operation, one pause,
        #    and the radio is back within ~0.3 s of the read's end - not
        #    after the selector's repaint
        log = []
        del busy[:], owe[:], ldg[:], hit[:], tks[:]
        NEG["on"] = a.negative
        ui.menu_pick("Decorate", "Change Space...")
        sample(D, m, 30, log, until=lambda: D.scr() == S_SPACE and D.find(7, 0) is not None and D.word("_xt_qn") == 0)
        rep["selector_open"] = verdict("Change Space opens", log, True, one=True)
        # 3. the pick: the load's reads are one pause, back within ~0.3 s of
        #    the last read
        log = []
        del busy[:], owe[:], ldg[:], hit[:], tks[:]
        cur = D.word("_xu_selroom")
        card = 2 if cur != 3 else 3
        click_card(D, mo, card)                 # select (its stage read may pause)
        sample(D, m, 0.3, log)
        wd = D.find(7, card)
        mo.to(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2)
        mo._edge(True)                          # use: the press starts the load...
        sample(D, m, 120, log, until=lambda: D.scr() == S_EDIT and D.word("_xt_qn") == 0)
        mo._edge(False)                         # ...sampled, not inside a click's wait
        rep["pick_load"] = verdict("the pick's load", log, True, one=True)
        rep["pick_load"]["room"] = (cur, card, D.bytes_("_xt_room", 1)[0], D.scr(), D.word("_xu_dlg"))
        print("  room before/card/after/scr/dlg", rep["pick_load"]["room"])
        m.pause()
    fails = [k for k, v in rep.items() if not v["ok"]]
    rep["fails"] = fails
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=1)
    print("xmpause: fails %s:" % fails, "FAIL" if fails else "OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
