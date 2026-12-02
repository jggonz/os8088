#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_pause.py - qa3-09 (round B): the radio across disk work, judged
from the guest AND the speaker capture, on the 4.77 MHz VGA XT (1.44 MB disk).

    python3 docs/xmastree/qa-probes/xmastreeqa_pause.py

Sampled every STEP_MS guest ms (m.advance): the radio state (_xa_st: PLAY 1,
PAUSE 2), the speaker gate (port 61h bits 0-1), the FDC's read count, and,
while paused, the sequencer's voice records (gkm_v .. gkm_rt) and gkm_cur.
The PC speaker is captured (MARTYPC_WAV) and mapped to the samples by cycles.

  A  no-disk screen changes: the palette tabs x6, Settings open + Done, Help
     open + close - the radio must NEVER pause, the FDC must not read
  B  Change Space, 3 s on the selector, pick room 9 (another pack): the load
  C  Change Tree, pick tree 12: the load
  D  Save to slot 1; a change; F3, Don't save, slot 1 (a saved scene loaded)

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
Round C (DECISIONS 00:45): the hold ends with the disk work - every stage
with a read has ONE pause ending within LAG_MS of its last read command; a
stage with no read has none. D saves to slot 1 and loads it back with F3.
"""
import os
import struct
import sys
import time
import traceback
from pathlib import Path

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_WELCOME, S_SPACE, S_TREE, S_EDIT, D_NONE, D_SET, D_HELP, D_LOAD, D_SAVE, A, open_app)
from xmjuke_target import wav_samples, finish_wav, load_wav  # noqa: E402

OUT = os.path.join(CAP, "pause-C")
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


LAG_MS = 1250            # round C: the hold ends with the disk work (rt: 505-745 ms after the last read)


def judge(rec, expect_pause, rate=None, data=None):
    """round C: a stage that reads the disk has ONE pause, from before its
    first read to within LAG_MS of its last read, nothing sounding inside it
    and the music back where it stopped; a stage with no read has no pause"""
    rows = rec["rows"]
    out = {"name": rec["name"], "samples": len(rows), "secs": round(len(rows) * STEP_MS / 1000, 1)}
    spans = []
    k = 0
    while k < len(rows):
        if rows[k]["st"] == PAUSE:
            j = k
            while j + 1 < len(rows) and rows[j + 1]["st"] == PAUSE:
                j += 1
            spans.append((k, j))
            k = j + 1
        else:
            k += 1
    total = rows[-1]["reads"] if rows else 0
    first = next((r["i"] for r in rows if r["reads"] > 0), None)
    last = next((r["i"] for r in rows if r["reads"] == total), None) if total else None
    out.update(reads=total, first_read_ms=first and first * STEP_MS, last_read_ms=last and last * STEP_MS,
               pauses=[(a * STEP_MS, (b + 1) * STEP_MS) for a, b in spans], ends=rows[-1]["st"] if rows else None)
    paused = [r for r in rows if r["st"] == PAUSE]
    out["gate_on_in_pause"] = sum(1 for r in paused if r["gate"] == 3)
    out["pause_position"] = [{"same_voices": rows[a]["v"] == rows[b]["v"], "same_track": rows[a]["cur"] == rows[b]["cur"]}
                             for a, b in spans]
    if data is not None and paused:
        import numpy as np
        snd = 0
        for a, b in spans:
            wa = rec["w0"] + int((rows[a]["cyc"] - rec["c0"]) * rate / M.GUEST_HZ)
            wb = rec["w0"] + int((rows[b]["cyc"] - rec["c0"]) * rate / M.GUEST_HZ)
            seg = data[wa:wb]
            spt = int(rate / 100)
            snd += sum(1 for f in range(0, max(0, len(seg) - spt), spt)
                       if np.sqrt(np.mean(seg[f:f + spt] ** 2)) >= 0.003)
        out["capture_sounding_in_pause_frames"] = snd
    if total:
        a, b = spans[0] if spans else (None, None)
        out["lag_after_last_read_ms"] = (b + 1 - last) * STEP_MS if spans else None
        ok = (len(spans) == 1 and a <= first and (b + 1 - last) * STEP_MS <= LAG_MS and
              out["gate_on_in_pause"] == 0 and not out.get("capture_sounding_in_pause_frames") and
              all(p["same_voices"] and p["same_track"] for p in out["pause_position"]) and out["ends"] == PLAY)
    else:
        ok = not spans and out["ends"] == PLAY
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
                    q.mo.click(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2, settle=0)

                def use():
                    wd = q.find(A["USE"])
                    q.mo.click(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2, settle=0)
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
                # D: save to slot 1, change something, F3 > Don't save > slot 1
                def at(act, n=None):
                    wd = q.find(A[act], n)
                    q.mo.click(wd["x"] + wd["w"] // 2, wd["y"] + wd["h"] // 2, settle=0)
                recs.append(smp.run("D-save-dialog", 6, act=lambda: q.press("F2")))

                def save1():
                    at("SLOT", 0)
                    at("OK")
                saved = lambda: (q.word("_xu_dlg") == D_NONE and q.w("_xt_saved_rev") == q.w("_xt_rev") and  # noqa
                                 (q.word("_xa_st") & 0xFF) == PLAY)
                recs.append(smp.run("D-save-slot-1", 60, act=save1, until=saved))
                res["after_save"] = q.state()
                q.click(A["TAB"], 1, settle=2)         # the Room tab: the fire switch
                q.click(A["FIRE"], settle=3)
                q.click(A["FIRE"], settle=3)            # effects stay at Auto (qa1-17)
                res["changed"] = q.w("_xt_rev") != q.w("_xt_saved_rev")
                recs.append(smp.run("D-F3", 6, act=lambda: q.press("F3")))
                recs.append(smp.run("D-dont-save", 8, act=lambda: q.answer(1, settle=0.3)
                                    if q.word("_xu_dlg") == 5 else None))
                loaded = lambda: (q.word("_xu_dlg") == D_NONE and q.word("_xu_scr") == S_EDIT and  # noqa: E731
                                  q.w("_xu_pend") == 0 and (q.word("_xa_st") & 0xFF) == PLAY)
                recs.append(smp.run("D-load-slot-1", 120, act=lambda: at("SLOT", 0), until=loaded))
                res["after_load"] = q.state()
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
        v = judge(rec, None, rate, data)
        verdicts.append(v)
        print("%-20s %s  reads %d (first %s, last %s ms), pauses %s ms, lag %s ms, gate-on %d, capture %s, "
              "position %s, ends %s" % (
                  v["name"], "PASS" if v["pass"] else "FAIL", v["reads"], v["first_read_ms"], v["last_read_ms"],
                  v["pauses"], v.get("lag_after_last_read_ms"), v["gate_on_in_pause"],
                  v.get("capture_sounding_in_pause_frames"),
                  [(p["same_voices"], p["same_track"]) for p in v["pause_position"]], v["ends"]), flush=True)
    res["verdicts"] = verdicts
    res["host_s"] = round(time.time() - t0)
    res["listening"] = "not auditioned"
    dump(os.path.join(OUT, "report.json"), res)


if __name__ == "__main__":
    main()
