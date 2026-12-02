#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_endure.py - qa3: one long session on the 4.77 MHz XT, captured.

    python3 docs/xmastree/qa-probes/xmastreeqa_endure.py [--minutes 15] [--high-minutes 5] [--recheck DIR]

MartyPC's VGA XT with NO sound card (os8088_xt_vga_144: the radio plays on
the PC speaker, MARTYPC_WAV captures it), XMASTREE from the 1.44 MB disk.
One continuous session of at least --minutes GUEST minutes, in cycles:

  place three decorations, select one and Del it, Ctrl+Z, N (next track),
  snow on + fire on (6 s) and off, open+close Settings / Help / Load,
  20 s idle (the room-row counter must not move: no room work at idle),
  and every third cycle the music-under-load set: F (full-screen repaint)
  and F back, a selector page change and back, a room change (Change
  Space, a room on the same disk), six rapid placements.

Every load event is MARKED with the capture's sample count. After the run:
  * memory: the package's claims (count, sizes) and the arena's free bytes
    at minute 1 and at the end must match;
  * the speaker after close: port 61h gate off;
  * the capture, per 55 ms frame (RMS + dominant pitch): the longest
    silence and the longest unchanged pitch while the radio plays, overall
    and inside each marked load window, against the longest rest and the
    longest note any track's speaker voice has (tools/os88xmmus.py Player).
After the cycles (FINAL PASS): --high-minutes guest minutes with Effect
quality = High and Snow + Fire ON, placing two decorations a minute (the
music, the room-row counter and the placements are marked), then both off
and the quality back to Auto before the end heap is read.
Not auditioned: nobody listens to the capture here.
"""
import argparse
import json
import os
import struct
import sys
import time
import traceback
from pathlib import Path

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, dump, CAP, BUILD, ROOT,  # noqa: E402
                            S_EDIT, S_WELCOME, S_SPACE, D_NONE, D_ASK, D_SET, D_HELP, D_LOAD, A, open_app, quit_app,
                            copy_img)
import heapmap  # noqa: E402
import os88xmmus as X  # noqa: E402
from xmjuke_target import wav_samples, finish_wav, load_wav, dominant  # noqa: E402

OUT = os.path.join(CAP, "endure")


def heap(ui):
    return M.heap_read(ui.m, lambda _: heapmap.Map(
        ui.m, {n: ui._S(n) for n in ("mem_base", "mem_top", "spl_live", "mem_tab")}))


def summary(h, h0):
    old = set((c.seg, c.para, c.own) for c in h0.claims)
    mine = [c for c in h.claims if (c.seg, c.para, c.own) not in old]
    owners = {}
    for c in mine:
        owners.setdefault("%04X" % c.own, []).append(c.para * 16)
    free = sum(p for _, p in h.runs()) * 16
    return {"claims": len(mine), "bytes": sum(c.para * 16 for c in mine),
            "sizes": sorted(c.para * 16 for c in mine), "owners": owners, "free": free,
            "free_if_shed": sum(p for _, p in h.runs(drop_purgeable=True)) * 16}


class Run:
    def __init__(self, a):
        self.a = a
        self.marks = []
        self.cap = Path(OUT) / "audio"
        self.rep = {"machine": "os8088_xt_vga_144", "listening": "not auditioned"}

    def mark(self, q, name):
        wavs = {p.name: wav_samples(p) for p in self.cap.parent.glob(self.cap.name + ".*.wav")}
        it = {"name": name, "cycles": q.m.status()["cycles"], "gkm_cur": q.w("gkm_cur"),
              "pz": q.b("gkm_pz"), "xa_st": q.w("_xa_st"), "rrows": q.w("_xt_pf_rrows"),
              "items": q.b("_xt_nitems"), "samples": wavs}
        self.marks.append(it)
        return it

    def gsecs(self, q):
        return (q.m.status()["cycles"] - self.c0) / M.GUEST_HZ

    def esc(self, q):
        if getattr(self, "busy_ui", False):
            q.m.key("Escape")                   # raw: with effects at High the UI task is never idle
            guest(q.m, 1)
        else:
            q.press("Escape")

    def place(self, q, n, fast=False):
        cell, gift = q.gift_cell()
        q.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 1 if fast else 2)
        rx, ry, rw, rh = q.room()
        for k in range(n):
            x = rx + rw * (2 + (k * 3 + len(self.marks)) % 7) // 10
            y = ry + rh * 13 // 16
            q.mo.to(x, y)
            guest(q.m, 0.2 if fast else 0.6)
            q.mo.click(x, y)
            guest(q.m, 0.3 if fast else 2)
        self.esc(q)
        guest(q.m, 1)

    def remove_one(self, q):
        """select the first placed item by clicking its centre, then Del"""
        n = q.b("_xt_nitems")
        if not n:
            return
        raw = M.pkg_read(q.m, q.win, q.S["_xt_item"], 8 * 128)
        for i in range(128):                    # XMASTREE-SPEC 6.1: def, var, x, y (room logical)
            if raw[i * 8] and not raw[i * 8 + 6]:   # a floor item (no tree attachment)
                x, y = struct.unpack_from("<hh", raw, i * 8 + 2)
                break
        else:
            return
        rx, ry, rw, rh = q.room()
        rows = q.w("_xt_rows") if "_xt_rows" in q.S else rh
        px, py = rx + x, ry + (y - 6) * rh // 336
        q.mo.to(px, py)
        guest(q.m, 0.5)
        q.mo.click(px, py)
        guest(q.m, 1.5)
        q.press("Delete")
        guest(q.m, 2)

    def dialogs(self, q):
        q.press("F1")
        guest(q.m, 4)
        if q.word("_xu_dlg") == D_HELP:
            q.press("Escape")
            guest(q.m, 3)
        if q.find(A["SETT"]) is not None:
            q.click(A["SETT"], settle=4)
        else:
            q.ui.menu_pick("File", "Settings...") if False else None
        if q.word("_xu_dlg") == D_SET:
            q.click(A["OK"], settle=3)
        q.press("F3")
        guest(q.m, 4)
        if q.word("_xu_dlg") == D_ASK:          # unsaved changes: Cancel
            q.answer(2, settle=2)
        if q.word("_xu_dlg") == D_LOAD:
            q.click(A["CANCEL"], settle=3)
        if q.word("_xu_dlg"):
            q.press("Escape")
            guest(q.m, 2)

    def load_set(self, q, cyc):
        m = q.m
        self.mark(q, "repaint-start")
        q.press("KeyF")
        guest(m, 14)
        q.press("KeyF")
        guest(m, 14)
        self.mark(q, "repaint-end")
        room = 2 + (cyc // 3) % 6
        self.mark(q, "roomchange-start")
        q.menu("Decorate", "Change Space...")
        q.wait_scr(S_SPACE, "selector", 60)
        guest(m, 4)
        self.mark(q, "pagechange-start")
        q.click(A["PNEXT"], settle=5)
        q.click(A["PPREV"], settle=5)
        self.mark(q, "pagechange-end")
        q.pick(room)
        for _ in range(60):
            if q.word("_xu_dlg") == D_ASK:
                q.answer(0, settle=2)       # keep what fits
            if q.word("_xu_scr") == S_EDIT and q.w("_xt_loading") == 0 and q.w("_xu_pend") == 0:
                break
            guest(m, 1)
        guest(m, 12)
        self.mark(q, "roomchange-end")
        self.mark(q, "rapid-start")
        self.place(q, 6, fast=True)
        guest(m, 6)
        self.mark(q, "rapid-end")

    def cycle(self, q, cyc):
        m = q.m
        self.place(q, 3)
        self.remove_one(q)
        m.ctrl("KeyZ")
        guest(m, 2)
        q.press("KeyN")
        guest(m, 3)
        self.mark(q, "effects-start")
        for act in ("SNOW", "FIRE"):
            if q.find(A[act]) is not None:
                q.click(A[act], settle=2)
        guest(m, 6)
        for act in ("SNOW", "FIRE"):
            if q.find(A[act]) is not None:
                q.click(A[act], settle=2)
        self.mark(q, "effects-end")
        self.dialogs(q)
        # idle: no room work
        guest(m, 3)
        a = self.mark(q, "idle-start")
        guest(m, 20)
        b = self.mark(q, "idle-end")
        self.rep.setdefault("idle", []).append({"cycle": cyc, "rrows": [a["rrows"], b["rrows"]]})
        if cyc % 3 == 2:
            self.load_set(q, cyc)
        if q.b("_xt_nitems") > 100:
            q.click(A["CLEAR"], settle=3)
            if q.word("_xu_dlg") == D_ASK:
                q.answer(0, settle=3)

    def quality(self, q, ui, v):
        """Settings > Effect quality: 0 Auto, 1 Low, 2 Normal, 3 High"""
        ui.menu_pick("File", "Settings...")
        q.wait_dlg(D_SET, "Settings", 40)
        M.until(q.m, lambda _: q.find(A["OPT"], 5 * 8 + v) is not None, "the quality row", guest=40)
        q.click(A["OPT"], 5 * 8 + v, settle=2)
        q.click(A["OK"], settle=3)

    def effects(self, q, on):
        if q.find(A["SNOW"]) is None:
            q.click(A["TAB"], 1, settle=2)      # the Room tab holds the effect switches
        for act in ("SNOW", "FIRE"):
            wd = q.find(A[act])
            if wd is not None and bool(wd["f"] & 2) != on:
                q.click(A[act], settle=2)

    def high(self, q, ui):
        m = q.m
        self.quality(q, ui, 3)
        self.effects(q, True)
        self.busy_ui = True
        h = {"room": q.b("_xt_room"), "start_s": round(self.gsecs(q), 1), "snow_fire": [bool((q.find(A[a]) or {}).get("f", 0) & 2)
                                                             for a in ("SNOW", "FIRE")]}
        a = self.mark(q, "high-start")
        t_end = self.gsecs(q) + self.a.high_minutes * 60
        placed = []
        k = 0
        while self.gsecs(q) < t_end:
            n0 = q.b("_xt_nitems")
            self.mark(q, "high-place-%d" % k)
            self.place(q, 2)
            placed.append(q.b("_xt_nitems") - n0)
            guest(m, 25)
            k += 1
        b = self.mark(q, "high-end")
        h.update(end_s=round(self.gsecs(q), 1), placements=placed, rrows=[a["rrows"], b["rrows"]],
                 track=[a["gkm_cur"], b["gkm_cur"]], xa_st=b["xa_st"])
        q.shot(os.path.join(OUT, "high.png"))
        self.effects(q, False)
        self.busy_ui = False
        guest(m, 5)
        self.quality(q, ui, 0)
        self.rep["high"] = h
        print("high stretch:", h, flush=True)

    def main(self):
        os.makedirs(OUT, exist_ok=True)
        for old in Path(OUT).glob("audio.*.wav"):
            old.unlink()
        os.environ["MARTYPC_WAV"] = str(self.cap)
        syms = symbols()
        img = copy_img(os.path.join(BUILD, "xmastree.img"), "endure")
        t0 = time.time()
        try:
            with os88ui.boot(os.path.join(BUILD, "os8088.img"), apps=img, machine="os8088_xt_vga_144",
                             quick=True) as ui:
                h0 = heap(ui)
                win = open_app(ui)
                q = QA(ui, win, syms, Mouse(marty=ui.m), [])
                self.c0 = ui.m.status()["cycles"]
                q.wait_scr(S_WELCOME, "Welcome", 120)
                M.until(ui.m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
                q.click(A["NEW"])
                q.wait_scr(1, "space")
                q.pick(self.a.room)
                q.wait_scr(2, "tree")
                q.pick(1)
                q.settle_dlg(150)
                self.mark(q, "editor")
                guest(ui.m, max(0, 60 - self.gsecs(q)))
                self.rep["heap_min1"] = summary(heap(ui), h0)
                self.rep["heap_min1"]["guest_s"] = round(self.gsecs(q), 1)
                cyc = 0
                try:
                    while self.gsecs(q) < self.a.minutes * 60:
                        self.cycle(q, cyc)
                        cyc += 1
                        print("cycle %d done at %.0f guest s, items %d, track %d" % (
                            cyc, self.gsecs(q), q.b("_xt_nitems"), q.w("gkm_cur")), flush=True)
                except BaseException as e:
                    self.rep["error"] = repr(e)
                    self.rep["traceback"] = traceback.format_exc()
                    print(traceback.format_exc(), flush=True)
                    q.shot(os.path.join(OUT, "zz-error.png"))
                self.rep["cycles"] = cyc
                self.rep["guest_s_cycles"] = round(self.gsecs(q), 1)
                if self.a.high_minutes and "error" not in self.rep:
                    try:
                        self.high(q, ui)
                    except BaseException as e:
                        self.rep["error"] = repr(e)
                        self.rep["traceback"] = traceback.format_exc()
                        print(traceback.format_exc(), flush=True)
                        q.shot(os.path.join(OUT, "zz-error-high.png"))
                self.rep["guest_s"] = round(self.gsecs(q), 1)
                # settle every dialog, then the heap again: same screen as minute 1
                while q.word("_xu_dlg"):
                    q.press("Escape")
                    guest(ui.m, 2)
                guest(ui.m, 10)
                self.rep["heap_end"] = summary(heap(ui), h0)
                self.mark(q, "end")
                q.shot(os.path.join(OUT, "end.png"))
                self.rep["alive"] = {"scr": q.word("_xu_scr"), "items": q.b("_xt_nitems"),
                                     "gkm_cur": q.w("gkm_cur"), "port61": ui.m.inb(0x61)}
                quit_app(q, ui)
                guest(ui.m, 2)
                if q.word("_xu_dlg") if False else False:
                    pass
                # an unsaved-changes question may hold the close
                for _ in range(3):
                    if not [w for w in ui.windows() if "Decorator" in str(w)]:
                        break
                    try:
                        if q.word("_xu_dlg") == D_ASK:
                            q.answer(1, settle=3)   # Don't save
                    except Exception:
                        break
                    guest(ui.m, 3)
                self.rep["after_close"] = {"windows": [str(w) for w in ui.windows()],
                                           "port61": ui.m.inb(0x61),
                                           "heap": summary(heap(ui), h0)}
        finally:
            os.environ.pop("MARTYPC_WAV", None)
            for p in Path(OUT).glob("audio.*.wav"):
                finish_wav(p)
            self.rep["host_s"] = round(time.time() - t0, 1)
            self.rep["marks"] = self.marks
            dump(os.path.join(OUT, "report.json"), self.rep)
        analyse(self.rep)
        dump(os.path.join(OUT, "report.json"), self.rep)


def score_limits():
    """the longest rest and the longest note (ticks) any track's speaker voice has"""
    songs, bank_bytes, fx, rep, rows = X.build_all(X.MUSIC_DIR)
    bank = X.Bank(bank_bytes)
    rest = note = 0
    for k in range(len(songs)):
        p = X.Player(bank, k, True, X.RT_SPK).run(146 * 12)
        sp = sorted(p.spk)
        for i, (t, hz, lease) in enumerate(sp):
            note = max(note, lease)
            if i + 1 < len(sp):
                rest = max(rest, sp[i + 1][0] - (t + lease))
    return rest, note


def analyse(rep):
    import numpy as np
    wavs = sorted(Path(OUT).glob("audio.*.wav"))
    spk = [w for w in wavs if "speaker" in w.name]
    if not spk:
        rep["audio"] = "no speaker capture among %s" % [w.name for w in wavs]
        return
    d, rate = load_wav(spk[0])
    spt = int(rate / 18.2065)
    n = len(d) // spt
    rms = np.sqrt(np.mean(d[:n * spt].reshape(n, spt) ** 2, axis=1))
    silent = rms < 0.003
    rest, note = score_limits()
    rep["score_longest_rest_ticks"] = rest
    rep["score_longest_note_ticks"] = note
    marks = rep["marks"]
    key = spk[0].name

    def frame(mk):
        return mk["samples"].get(key, 0) // spt

    def longest(a, b):
        best_sil = cur = 0
        for i in range(a, min(b, n)):
            cur = cur + 1 if silent[i] else 0
            best_sil = max(best_sil, cur)
        # pitch runs: dominant per frame where sounding
        best_held, run, last = 0, 0, None
        for i in range(a, min(b, n)):
            if silent[i]:
                run, last = 0, None
                continue
            f = dominant(d[i * spt:(i + 1) * spt], rate)
            if last and f and abs(f / last - 1) < 0.02:
                run += 1
            else:
                run = 1
            last = f
            best_held = max(best_held, run)
        return best_sil, best_held

    win = {}
    for i, mk in enumerate(marks):
        if mk["name"].endswith("-start"):
            base = mk["name"][:-6]
            end = next((m2 for m2 in marks[i + 1:] if m2["name"] == base + "-end"), None)
            if end:
                s, h = longest(frame(mk), frame(end))
                w = win.setdefault(base, {"windows": 0, "longest_silence_ticks": 0, "longest_held_ticks": 0})
                w["windows"] += 1
                w["longest_silence_ticks"] = max(w["longest_silence_ticks"], s)
                w["longest_held_ticks"] = max(w["longest_held_ticks"], h)
    ed = next((m for m in marks if m["name"] == "editor"), None)
    endm = next((m for m in marks if m["name"] == "end"), None)
    if ed and endm:
        s, h = longest(frame(ed), frame(endm))
        win["whole_session"] = {"longest_silence_ticks": s, "longest_held_ticks": h,
                                "frames": frame(endm) - frame(ed),
                                "silent_fraction": round(float(np.mean(silent[frame(ed):frame(endm)])), 3)}
        # after close: silence
    rep["audio"] = {"capture": str(spk[0]), "rate": rate, "windows": win,
                    "after_end_rms": float(np.sqrt(np.mean(d[-int(rate):] ** 2))) if len(d) > rate else None}
    print(json.dumps(rep["audio"], indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=15.0)
    ap.add_argument("--high-minutes", type=float, default=5.0)
    ap.add_argument("--room", type=int, default=1, help="the scene's room (3, Paris, has a fireplace)")
    ap.add_argument("--out", default="endure", help="capture folder under qa3-captures/")
    ap.add_argument("--recheck", action="store_true")
    a = ap.parse_args()
    global OUT
    OUT = os.path.join(CAP, a.out)
    if a.recheck:
        rep = json.load(open(os.path.join(OUT, "report.json")))
        analyse(rep)
        dump(os.path.join(OUT, "report.json"), rep)
        return
    r = Run(a)
    r.main()
    rep = r.rep
    print("cycles", rep.get("cycles"), "guest_s", rep.get("guest_s"), "error", rep.get("error"))
    print("heap min1", rep.get("heap_min1"))
    print("heap end ", rep.get("heap_end"))
    print("idle rrows", rep.get("idle"))
    print("alive", rep.get("alive"), "after_close", rep.get("after_close"))


if __name__ == "__main__":
    main()
