#!/usr/bin/env python3
"""xmastreeqa_pause.py - qa3-09 (round B): the radio across disk work, judged
from the guest AND the speaker capture, on the 4.77 MHz VGA XT (1.44 MB disk).

    python3 tests/xmastreeqa_pause.py

Sampled every STEP_MS guest ms (m.advance): the radio state (_xa_st: PLAY 1,
PAUSE 2), the speaker gate (port 61h bits 0-1), the FDC's read count, and,
while paused, the sequencer's voice records (gkm_v .. gkm_rt) and gkm_cur.
The PC speaker is captured (MARTYPC_WAV) and mapped to the samples by cycles.

  A  no-disk screen changes: the palette tabs x6, Settings open + Done, Help
     open + close - the radio must NEVER pause, the FDC must not read
  B  Change Space, 3 s on the selector, pick room 9 (another pack): the load
  C  Change Tree, pick tree 12: the load
  D  F3 Load, Cancel (a disk read of the slots)

For B, C, D:
  - notes off BEFORE the first read: at the first sample whose FDC count has
    moved, the radio is PAUSED and the gate is off; the capture is silent
    from the pause onward
  - NO note-on inside a pause: the gate never on, and the capture's RMS is 0
    over every paused stretch (an effect sound would show here too - each
    sounding frame is listed with what was sounding)
  - one pause per operation (no PLAY run under BLIP_MS between two pauses)
  - resume at position: the voice records and the track at the last paused
    sample equal those at the first
The LENGTH of the pause is round C's (DECISIONS 23:00); it is reported.
"""
import os
import struct
import sys
import time
import traceback
from pathlib import Path

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_WELCOME, S_SPACE, S_TREE, S_EDIT, D_NONE, D_SET, D_HELP, D_LOAD, A, open_app)
from xmjuke_target import wav_samples, finish_wav, load_wav  # noqa: E402

OUT = os.path.join(CAP, "pause-B")
PLAY, PAUSE = 1, 2
STEP_MS = 10
BLIP_MS = 600


class Sampler:
    def __init__(self, q, wav):
        self.q, self.m, self.wav = q, q.m, wav
        S = q.S
        self.vlen = S["gkm_rt"] - S["gkm_v"]
        self.cyc = int(M.GUEST_HZ * STEP_MS / 1000)

    def run(self, name, secs, act=None, until=None):
        """sample for secs guest s; `act` runs (between samples) at sample
        index 0; `until()` ends the run 3 s after it first holds"""
        q, m = self.q, self.m
        m.disk(reset=True)
        st0 = m.status()["cycles"]
        w0 = wav_samples(Path(self.wav)) if os.path.exists(self.wav) else 0
        rows = []
        n = int(secs * 1000 / STEP_MS)
        i = 0
        if act:
            act()
        while i < n:
            m.advance(cycles=self.cyc)
            xs = q.word("_xa_st") & 0xFF
            gate = m.inb(0x61) & 3
            d = m.disk()
            reads = d.get("reads", 0) if isinstance(d, dict) else 0
            row = {"i": i, "cyc": m.status()["cycles"], "st": xs, "gate": gate, "reads": reads}
            if xs == PAUSE:
                row["v"] = M.pkg_read(m, q.win, q.S["gkm_v"], self.vlen).hex()
                row["cur"] = q.w("gkm_cur")
                row["fx"] = q.w("gkm_fptr")
            rows.append(row)
            i += 1
            if until and i % 25 == 0 and until():
                until = None
                n = i + int(3000 / STEP_MS)
        m.run()
        return {"name": name, "rows": rows, "c0": st0, "w0": w0}


def judge(rec, expect_pause, rate=None, data=None):
    rows = rec["rows"]
    out = {"name": rec["name"], "samples": len(rows), "secs": round(len(rows) * STEP_MS / 1000, 1)}
    runs = []
    for r in rows:
        if runs and runs[-1][0] == r["st"]:
            runs[-1][1] += 1
        else:
            runs.append([r["st"], 1])
    pauses = [ln * STEP_MS for s, ln in runs if s == PAUSE]
    inner_play = [ln * STEP_MS for k, (s, ln) in enumerate(runs) if s == PLAY and 0 < k < len(runs) - 1]
    blips = [x for x in inner_play if x < BLIP_MS]
    first_read = next((r for r in rows if r["reads"] > 0), None)
    out.update(pauses_ms=pauses, play_runs_between_ms=inner_play, blips=blips,
               reads=rows[-1]["reads"] if rows else 0, ends=rows[-1]["st"] if rows else None)
    paused = [r for r in rows if r["st"] == PAUSE]
    out["gate_on_in_pause"] = sum(1 for r in paused if r["gate"] == 3)
    if first_read:
        prev = rows[first_read["i"] - 1] if first_read["i"] else None
        out["at_first_read"] = {"i": first_read["i"], "st": first_read["st"], "gate": first_read["gate"],
                                "st_before": prev and prev["st"]}
    # resume at position: compare the voice records across each pause stretch
    pos = []
    k = 0
    while k < len(rows):
        if rows[k]["st"] == PAUSE:
            j = k
            while j + 1 < len(rows) and rows[j + 1]["st"] == PAUSE:
                j += 1
            pos.append({"from": k, "to": j, "same_voices": rows[k]["v"] == rows[j]["v"],
                        "same_track": rows[k]["cur"] == rows[j]["cur"], "track": rows[k]["cur"]})
            k = j + 1
        else:
            k += 1
    out["pause_position"] = pos
    # the capture over the paused stretches
    if data is not None and paused:
        import numpy as np
        sounding = []
        for p in pos:
            a = rec["w0"] + int((rows[p["from"]]["cyc"] - rec["c0"]) * rate / M.GUEST_HZ)
            b = rec["w0"] + int((rows[p["to"]]["cyc"] - rec["c0"]) * rate / M.GUEST_HZ)
            seg = data[a:b]
            spt = int(rate / 100)
            for f in range(0, max(0, len(seg) - spt), spt):
                if np.sqrt(np.mean(seg[f:f + spt] ** 2)) >= 0.003:
                    sounding.append(round((a + f - rec["w0"]) / rate, 2))
        out["capture_sounding_in_pause_s"] = sounding[:40]
        out["capture_sounding_in_pause_frames"] = len(sounding)
    if expect_pause is None:
        ok = not pauses and out["ends"] == PLAY
        out["note"] = "no disk read in this stage"
    elif expect_pause:
        ok = (len(pauses) >= 1 and not blips and out["gate_on_in_pause"] == 0 and out["ends"] == PLAY and
              first_read is not None and first_read["st"] == PAUSE and first_read["gate"] != 3 and
              all(p["same_voices"] and p["same_track"] for p in pos) and
              not out.get("capture_sounding_in_pause_frames"))
    else:
        ok = not pauses and out["ends"] == PLAY
    out["pass"] = ok
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.startswith("audio."):
            os.unlink(os.path.join(OUT, old))
    os.environ["MARTYPC_WAV"] = os.path.join(OUT, "audio")
    syms = symbols()
    recs, res = [], {}
    t0 = time.time()
    try:
        with os88ui.boot(os.path.join(BUILD, "os8088.img"), apps=copy_img(os.path.join(BUILD, "xmastree.img"),
                                                                         "pauseB"),
                         machine="os8088_xt_vga_144", quick=True) as ui:
            m = ui.m
            q = QA(ui, open_app(ui), syms, Mouse(marty=m), [])
            try:
                q.wait_scr(S_WELCOME, "Welcome", 120)
                M.until(m, lambda _: q.find(A["NEW"]) is not None, "New", guest=60)
                q.click(A["NEW"])
                q.wait_scr(S_SPACE, "space")
                q.pick(2)
                q.wait_scr(S_TREE, "tree")
                q.pick(3)
                q.settle_dlg(200)
                guest(m, 12)
                wav = [os.path.join(OUT, f) for f in os.listdir(OUT) if "speaker" in f]
                wav = wav[0] if wav else os.path.join(OUT, "audio.pc_speaker.wav")
                smp = Sampler(q, wav)
                # A: no-disk screen changes
                def tabs():
                    for k in (1, 2, 0, 1, 2, 0):
                        q.click(A["TAB"], k, settle=0.3)
                recs.append(smp.run("A-tabs", 12, act=tabs))
                def settings():
                    ui.menu_pick("File", "Settings...")
                recs.append(smp.run("A-settings-open", 10, act=settings))
                recs.append(smp.run("A-settings-done", 8, act=lambda: q.click(A["OK"], settle=0.3)))
                recs.append(smp.run("A-help-open", 8, act=lambda: q.press("F1")))
                recs.append(smp.run("A-help-close", 8, act=lambda: q.press("Escape")))
                guest(m, 4)
                # B: Change Space, select room 1 (XMBASE, another pack), Use
                editor_idle = lambda: (q.word("_xu_scr") == S_EDIT and q.w("_xu_pend") == 0 and  # noqa: E731
                                       q.w("_xt_loading") == 0 and (q.word("_xa_st") & 0xFF) == PLAY)

                def card(n):
                    wd = q.find(A["CARD"], n)
                    q.mo.click(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2)

                def use():
                    wd = q.find(A["USE"])
                    q.mo.click(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2)
                recs.append(smp.run("B-selector-open", 15,
                                    act=lambda: ui.menu_pick("Decorate", "Change Space...")))
                recs.append(smp.run("B-select-room-1", 4, act=lambda: card(0)))
                recs.append(smp.run("B-use-room-1", 150, act=use, until=editor_idle))
                res["after_B"] = q.state()
                q.shot(os.path.join(OUT, "after-B.png"))
                guest(m, 4)
                # C: Change Tree, select tree 4 (XMBASE record), Use
                recs.append(smp.run("C-tree-selector-open", 15,
                                    act=lambda: ui.menu_pick("Decorate", "Change Tree...")))
                recs.append(smp.run("C-select-tree-4", 4, act=lambda: card(3)))
                recs.append(smp.run("C-use-tree-4", 150, act=use, until=editor_idle))
                res["after_C"] = q.state()
                guest(m, 4)
                # D: Load dialog, Cancel
                recs.append(smp.run("D-load-dialog", 15, act=lambda: q.press("F3")))
                recs.append(smp.run("D-load-cancel", 10, act=lambda: q.click(A["CANCEL"], settle=0.3)))
                q.shot(os.path.join(OUT, "end.png"))
            except BaseException:
                res["error"] = traceback.format_exc()
                print(res["error"], flush=True)
    finally:
        os.environ.pop("MARTYPC_WAV", None)
        for f in os.listdir(OUT):
            if f.startswith("audio.") and f.endswith(".wav"):
                finish_wav(Path(os.path.join(OUT, f)))
        dump(os.path.join(OUT, "raw.json"), recs)
    data = rate = None
    sp = [f for f in os.listdir(OUT) if "speaker" in f and f.endswith(".wav")]
    if sp:
        data, rate = load_wav(Path(os.path.join(OUT, sp[0])))
    verdicts = []
    for rec in recs:
        # the selectors' pictures and the loads read the disk; selecting a card
        # alone must not pause; the Load dialog reads the slots
        exp = rec["name"] in ("B-selector-open", "B-use-room-1", "C-tree-selector-open", "C-use-tree-4",
                              "D-load-dialog")
        if rec["rows"] and rec["rows"][-1]["reads"] == 0 and exp:
            exp = None                          # no read in this stage: nothing to pause for
        v = judge(rec, exp, rate, data)
        v["expect_pause"] = exp
        verdicts.append(v)
        print("%-22s %s  pauses %s ms, between %s, gate-on in pause %d, first read %s, position %s, "
              "capture in pause %s, ends %s" % (
                  v["name"], "PASS" if v["pass"] else "FAIL", v["pauses_ms"], v["play_runs_between_ms"],
                  v["gate_on_in_pause"], v.get("at_first_read"),
                  [(p["same_voices"], p["same_track"]) for p in v["pause_position"]],
                  v.get("capture_sounding_in_pause_frames"), v["ends"]), flush=True)
    res["verdicts"] = verdicts
    res["host_s"] = round(time.time() - t0)
    res["listening"] = "not auditioned"
    dump(os.path.join(OUT, "report.json"), res)


if __name__ == "__main__":
    main()
