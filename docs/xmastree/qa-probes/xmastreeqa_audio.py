#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_audio.py - qa3: the Holiday Radio inside XMASTREE itself, captured.

    python3 docs/xmastree/qa-probes/xmastreeqa_audio.py --route spk    # os8088_xt_vga, no card
    python3 docs/xmastree/qa-probes/xmastreeqa_audio.py --route fm     # os8088_xt_vga_sb + SOUND.DRV (mixer360.img)
    python3 docs/xmastree/qa-probes/xmastreeqa_audio.py --route midi   # os8088_5150_herc_mpu_720_gla + midisys720.img

The music lane proved the player in its jukebox gate (tests/xmjuke). This
drives the REAL package from its installed program disk and checks, from
guest state and the capture:

  spk   music ON at Welcome on the speaker; every track reachable by N (all
        distinct), P goes back; Space pauses (gate off, silence) and resumes;
        Settings Repeat/Shuffle change xa_rep/xa_shuf; M mutes (gate off,
        silence) and unmutes; the effects pick / place / invalid / remove /
        save / celebrate each sound and the melody is back after each (no
        silence or held pitch past the score's own longest rest/note);
        close leaves the gate off and the capture silent.
  fm    Auto = FM (gkm_rt 1); Settings FM -> Speaker -> Off -> FM in the
        middle of a song: after each, no OPL channel keyed when not on FM
        (SOUND.DRV's opl_b0), the speaker gate off when not on the speaker;
        MIDI greyed (no MPU); close: nothing keyed.
  midi  MIDI selectable on the MPU machine; the bytes the MPU received are
        scanned for a note held across a track change, pause, route change
        to the speaker and close; the MPU's owner is 0 after close.
Not auditioned: the WAV/MIDI captures are for a person to listen to.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, dump, CAP, BUILD, ROOT,  # noqa: E402
                            S_EDIT, S_WELCOME, S_CELEB, D_NONE, D_ASK, D_SET, D_SAVE, A, open_app, quit_app, copy_img)
import os88sym  # noqa: E402
import os88xmmus as X  # noqa: E402
from xmjuke_target import wav_samples, finish_wav, load_wav, dominant  # noqa: E402

CFG = {
    "spk": dict(machine="os8088_xt_vga", sysimg="os8088-360.img", prog="xmastree360.img"),
    "fm": dict(machine="os8088_xt_vga_sb", sysimg="mixer360.img", prog="xmastree360.img"),
    "midi": dict(machine="os8088_5150_herc_mpu_720_gla", sysimg="midisys720.img", prog="xmastree720.img"),
}
GKM = {0: "none", 1: "FM", 2: "speaker", 3: "MIDI"}


class Run:
    def __init__(self, a):
        self.a = a
        self.out = Path(CAP) / ("audio-" + a.route)
        self.out.mkdir(parents=True, exist_ok=True)
        self.cap = self.out / "audio"
        self.marks, self.res = [], {}
        self.stream = bytearray()

    def check(self, key, ok, why):
        self.res[key] = {"pass": bool(ok), "why": why}
        print("  %-28s %s  %s" % (key, "PASS" if ok else "FAIL", why), flush=True)

    def mark(self, q, name):
        it = {"name": name, "gkm_cur": q.w("gkm_cur"), "gkm_rt": q.b("gkm_rt"), "pz": q.b("gkm_pz"),
              "xa_st": q.w("_xa_st"), "xa_mus": q.w("_xa_mus"), "xa_fx": q.w("_xa_fx"),
              "cycles": q.m.status()["cycles"], "port61": q.m.inb(0x61),
              "samples": {p.name: wav_samples(p) for p in self.out.glob("audio.*.wav")}}
        self.marks.append(it)
        print("  mark %-22s cur %d rt %s pz %d st %d mus %d gate %02X" % (
            name, it["gkm_cur"], GKM.get(it["gkm_rt"], it["gkm_rt"]), it["pz"], it["xa_st"], it["xa_mus"],
            it["port61"]), flush=True)
        return it

    def opl(self, ui):
        D = __import__("os88drvsym").symbols("sound.bin")
        seg = ui._word("drv_fseg")
        org = os88sym.equates()["DRV_HMA_ORG"] if seg >= 0xF000 else 0
        return ui.m.read((seg << 4) + org + D["opl_b0"], 9)

    def midi(self, q):
        b = bytes.fromhex(q.m.cmd(cmd="midi", reset=True)["bytes"])
        self.stream += b
        return b

    def settings(self, q, picks, shot=None):
        q.press("Escape") if q.word("_xu_dlg") else None
        if q.find(A["SETT"]) is None and q.word("_xu_scr") == S_EDIT:
            q.ui.menu_pick("File", "Settings...")
        else:
            q.click(A["SETT"], settle=3)
        q.wait_dlg(D_SET, "Settings", 40)
        M.until(q.m, lambda _: q.find(A["OPT"], 0) is not None, "the Settings widgets", guest=40)
        guest(q.m, 2)
        out = {}
        for r, v in picks:
            wd = q.find(A["OPT"], r * 8 + v)
            out[(r, v)] = wd and wd["f"]
            if wd and not wd["f"] & 1:
                q.click(A["OPT"], r * 8 + v, settle=3)
        if shot:
            q.shot(str(self.out / (shot + ".png")), q.dlg_rect())
        flags = {(r, v): (q.find(A["OPT"], r * 8 + v) or {}).get("f") for r in range(7) for v in range(5)}
        if q.find(A["OK"]) is not None:
            q.click(A["OK"], settle=3)
        else:                               # qa3-06: no Done button in the editor's Settings
            self.res.setdefault("settings_without_done", 0)
            self.res["settings_without_done"] += 1
            q.press("Escape")
            guest(q.m, 3)
        return out, flags

    def editor(self, q):
        q.wait_scr(S_WELCOME, "Welcome", 120)
        M.until(q.m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
        guest(q.m, 4)
        self.mark(q, "welcome")
        q.shot(str(self.out / "welcome.png"))
        q.click(A["NEW"])
        q.wait_scr(1, "space")
        q.pick(1)
        q.wait_scr(2, "tree")
        q.pick(1)
        q.settle_dlg(150)
        guest(q.m, 4)
        return self.mark(q, "editor")

    # ---------------------------------------------------------------- spk
    def flow_spk(self, q, ui):
        m = q.m
        w = self.marks[-1] if self.marks else None
        st = self.editor(q)
        wel = self.marks[0]
        self.check("music_on_at_welcome_speaker", wel["gkm_cur"] != 0 and wel["gkm_rt"] == 2 and wel["xa_st"] == 1,
                   "Welcome: track %d route %s state %d" % (wel["gkm_cur"], GKM.get(wel["gkm_rt"]), wel["xa_st"]))
        seen = [q.w("gkm_cur")]
        for k in range(10):
            q.press("KeyN")
            guest(m, 4)
            seen.append(q.w("gkm_cur"))
            self.mark(q, "next%d" % k)
        self.check("every_track_by_next", len(set(seen)) == 10, "tracks seen %s" % seen)
        before = q.w("gkm_cur")
        q.press("KeyP")
        guest(m, 4)
        after = self.mark(q, "prev")["gkm_cur"]
        self.check("previous_goes_back", after != before and after == seen[-2], "%d -> %d (the one before was %d)" % (
            before, after, seen[-2]))
        q.press("Space")
        guest(m, 2)
        p = self.mark(q, "paused")
        guest(m, 3)
        self.mark(q, "paused-end")
        self.check("pause_silences", p["pz"] == 1 or p["xa_st"] == 2, "pz %d st %d gate %02X" % (
            p["pz"], p["xa_st"], p["port61"]))
        self.check("pause_gate_off", p["port61"] & 3 != 3, "port 61h %02X" % p["port61"])
        q.press("Space")
        guest(m, 3)
        r = self.mark(q, "resumed")
        self.check("resume_plays", r["xa_st"] == 1 and r["gkm_cur"] == p["gkm_cur"] and r["pz"] == 0,
                   "st %d track %d pz %d" % (r["xa_st"], r["gkm_cur"], r["pz"]))
        # repeat + shuffle from Settings
        self.settings(q, [(3, 0), (4, 0)], shot="settings-repeat-shuffle-on")
        rep_on, shuf_on = q.w("_xa_rep"), q.w("_xa_shuf")
        self.settings(q, [(3, 1), (4, 1)])
        self.check("repeat_shuffle_toggle", rep_on == 1 and shuf_on == 1 and q.w("_xa_rep") == 0 and
                   q.w("_xa_shuf") == 0, "on: rep %d shuf %d; off: rep %d shuf %d" % (
                       rep_on, shuf_on, q.w("_xa_rep"), q.w("_xa_shuf")))
        # shuffle actually picks: with shuffle on, N five times -> no immediate repeats
        self.settings(q, [(4, 0)])
        sh = [q.w("gkm_cur")]
        for k in range(5):
            q.press("KeyN")
            guest(m, 3)
            sh.append(q.w("gkm_cur"))
        self.settings(q, [(4, 1)])
        self.check("shuffle_next", all(a != b for a, b in zip(sh, sh[1:])) and sh != sorted(sh),
                   "shuffle order %s" % sh)
        # mute
        q.press("KeyM")
        guest(m, 2)
        mu = self.mark(q, "muted")
        guest(m, 3)
        self.mark(q, "muted-end")
        self.check("mute", mu["xa_mus"] == 0 and mu["port61"] & 3 != 3, "mus %d gate %02X" % (
            mu["xa_mus"], mu["port61"]))
        q.press("KeyM")
        guest(m, 3)
        um = self.mark(q, "unmuted")
        self.check("unmute", um["xa_mus"] == 1 and um["gkm_cur"] != 0, "mus %d cur %d" % (um["xa_mus"], um["gkm_cur"]))
        self.effects(q, ui)
        q.shot(str(self.out / "editor-after-effects.png"))
        quit_app(q, ui)
        guest(m, 3)
        if [w for w in ui.windows() if "Decorator" in str(w)]:
            try:
                if q.word("_xu_dlg") == D_ASK:
                    q.answer(1, settle=3)
            except Exception:
                pass
        guest(m, 3)
        g = m.inb(0x61)
        self.res["closed_windows"] = [str(w) for w in ui.windows()]
        self.check("close_gate_off", g & 3 != 3, "port 61h %02X after close" % g)

    def effects(self, q, ui):
        m = q.m
        self.mark(q, "fx-start")
        # pick + place
        cell, gift = q.gift_cell()
        self.mark(q, "fx-pick")
        q.click_at(cell["x"] + cell["w"] // 2, cell["y"] + cell["h"] // 2, 3)
        fx, fy = q.floor()
        q.mo.to(fx, fy)
        guest(m, 1)
        self.mark(q, "fx-place")
        n0 = q.b("_xt_nitems")
        q.mo.click(fx, fy)
        guest(m, 3)
        n1 = q.b("_xt_nitems")
        # invalid: the gift on the wall high up
        rx, ry, rw, rh = q.room()
        q.mo.to(rx + 30, ry + 20)
        guest(m, 1)
        self.mark(q, "fx-invalid")
        q.mo.click(rx + 30, ry + 20)
        guest(m, 3)
        n2 = q.b("_xt_nitems")
        q.press("Escape")
        guest(m, 2)
        # remove: click the placed gift, Del
        q.mo.to(fx, fy - 4)
        guest(m, 1)
        q.mo.click(fx, fy - 4)
        guest(m, 2)
        self.mark(q, "fx-remove")
        q.press("Delete")
        guest(m, 3)
        n3 = q.b("_xt_nitems")
        # save
        q.press("F2")
        q.wait_dlg(D_SAVE, "Save", 40)
        q.click(A["SLOT"], 0, settle=1)
        self.mark(q, "fx-save")
        q.click(A["OK"], settle=2)
        guest(m, 2)
        if q.word("_xu_dlg") == D_ASK:
            q.answer(0, settle=2)
        guest(m, 8)
        saved = q.w("_xt_saved_rev") == q.w("_xt_rev")
        # celebrate
        self.mark(q, "fx-celebrate")
        if q.find(A["CELEB"]) is not None:
            q.click(A["CELEB"], settle=6)
        cs = q.word("_xu_scr")
        q.shot(str(self.out / "celebrate.png"))
        q.press("Escape")
        guest(m, 6)
        self.mark(q, "fx-end")
        self.check("effect_actions_ran", n1 == n0 + 1 and n2 == n1 and n3 == n0 and saved and cs == S_CELEB,
                   "items %d->%d (place) ->%d (invalid) ->%d (remove); saved %s; celebrate screen %d" % (
                       n0, n1, n2, n3, saved, cs))

    # ---------------------------------------------------------------- fm
    def flow_fm(self, q, ui):
        m = q.m
        self.editor(q)
        wel = self.marks[0]
        self.check("auto_is_fm", wel["gkm_rt"] == 1 and wel["gkm_cur"] != 0,
                   "Welcome: route %s track %d" % (GKM.get(wel["gkm_rt"]), wel["gkm_cur"]))
        guest(m, 4)
        res = []
        for label, v, want in (("FM", 1, 1), ("Speaker", 2, 2), ("Off", 4, 0), ("FM again", 1, 1)):
            _, flags = self.settings(q, [(0, v)], shot="settings-%s" % label.replace(" ", "-"))
            guest(m, 3)
            mk = self.mark(q, "route-" + label)
            b0 = self.opl(ui)
            keyed = any(x & 0x20 for x in b0[:8])   # channel 8 is the tone tier's, never gkm's
            res_tone = bool(b0[8] & 0x20)
            gate = mk["port61"] & 3 == 3
            ok = (mk["gkm_rt"] == want or (want == 0 and mk["gkm_cur"] == 0)) and \
                (not keyed or want == 1) and (not gate or want == 2)
            res.append({"route": label, "gkm_rt": mk["gkm_rt"], "cur": mk["gkm_cur"], "opl_b0": b0.hex(),
                        "gate": mk["port61"], "tone_tier_on_card": res_tone, "ok": ok})
            print("   ", res[-1], flush=True)
            if label == "FM":
                midi_flag = flags.get((0, 3))
        self.res["routes"] = res
        self.check("route_switching", all(r["ok"] for r in res), "%s" % [(r["route"], r["ok"]) for r in res])
        self.check("midi_greyed_without_port", midi_flag is not None and midi_flag & 1 == 1,
                   "MIDI option flags %s" % midi_flag)
        q.press("KeyN")
        guest(m, 3)
        self.mark(q, "fm-next")
        quit_app(q, ui)
        guest(m, 3)
        if [w for w in ui.windows() if "Decorator" in str(w)]:
            try:
                if q.word("_xu_dlg") == D_ASK:
                    q.answer(1, settle=3)
            except Exception:
                pass
        guest(m, 3)
        b0 = self.opl(ui)
        self.check("close_nothing_keyed", not any(x & 0x20 for x in b0), "opl_b0 after close %s" % b0.hex())

    # ---------------------------------------------------------------- midi
    def flow_midi(self, q, ui):
        m = q.m
        self.editor(q)
        self.midi(q)
        _, flags = self.settings(q, [(0, 3)], shot="settings-midi")
        guest(m, 4)
        mk = self.mark(q, "midi-chosen")
        self.check("midi_selectable", not (flags.get((0, 3)) or 0) & 1 and mk["gkm_rt"] == 3,
                   "flags %s route %s" % (flags.get((0, 3)), GKM.get(mk["gkm_rt"])))
        got = self.midi(q)
        self.res["midi_first_bytes"] = got[:64].hex()
        held = {}
        for k in range(3):
            q.press("KeyN")
            guest(m, 4)
            self.mark(q, "midi-next%d" % k)
        self.midi(q)
        q.press("Space")
        guest(m, 2)
        self.mark(q, "midi-paused")
        pz_bytes = self.midi(q)
        h_pause = sum(len(v) for v in X.scan_held(bytes(self.stream), {}).values())
        q.press("Space")
        guest(m, 3)
        self.midi(q)
        self.settings(q, [(0, 2)])          # to the speaker
        guest(m, 3)
        self.mark(q, "midi-to-speaker")
        self.midi(q)
        h_route = sum(len(v) for v in X.scan_held(bytes(self.stream), {}).values())
        self.settings(q, [(0, 3)])          # back to MIDI
        guest(m, 4)
        self.midi(q)
        quit_app(q, ui)
        guest(m, 3)
        if [w for w in ui.windows() if "Decorator" in str(w)]:
            try:
                if q.word("_xu_dlg") == D_ASK:
                    q.answer(1, settle=3)
            except Exception:
                pass
        guest(m, 3)
        cl = self.midi(q)
        h_close = sum(len(v) for v in X.scan_held(bytes(self.stream), {}).values())
        D = __import__("os88drvsym").symbols("sound.bin")
        seg = ui._word("drv_fseg")
        org = os88sym.equates()["DRV_HMA_ORG"] if seg >= 0xF000 else 0
        own = int.from_bytes(m.read((seg << 4) + org + D["mpu_own"], 2), "little")
        (self.out / "midi-stream.bin").write_bytes(bytes(self.stream))
        self.res["midi_total_bytes"] = len(self.stream)
        self.check("midi_nothing_held_pause", h_pause == 0, "held after pause %d" % h_pause)
        self.check("midi_nothing_held_route", h_route == 0, "held after the route moved to the speaker %d" % h_route)
        self.check("midi_nothing_held_close", h_close == 0 and len(cl) > 0, "held after close %d; %d bytes at close" % (
            h_close, len(cl)))
        self.check("mpu_released", own == 0, "mpu_own %04X after close" % own)

    def main(self):
        c = CFG[self.a.route]
        for old in self.out.glob("audio.*.wav"):
            old.unlink()
        if self.a.route != "midi":
            os.environ["MARTYPC_WAV"] = str(self.cap)
        syms = symbols()
        prog = copy_img(os.path.join(BUILD, c["prog"]), "audio-" + self.a.route)
        t0 = time.time()
        try:
            with os88ui.boot(os.path.join(BUILD, c["sysimg"]), apps=prog, machine=c["machine"], quick=True) as ui:
                win = open_app(ui)
                q = QA(ui, win, syms, Mouse(marty=ui.m), [])
                try:
                    getattr(self, "flow_" + self.a.route)(q, ui)
                except BaseException as e:
                    self.res["error"] = repr(e)
                    self.res["traceback"] = traceback.format_exc()
                    print(traceback.format_exc(), flush=True)
                    try:
                        q.shot(str(self.out / "zz-error.png"))
                    except Exception:
                        pass
        finally:
            os.environ.pop("MARTYPC_WAV", None)
            for p in self.out.glob("audio.*.wav"):
                finish_wav(p)
            self.res["host_s"] = round(time.time() - t0, 1)
            self.res["marks"] = self.marks
            self.res["listening"] = "not auditioned"
            dump(str(self.out / "report.json"), self.res)
        if self.a.route == "spk":
            analyse_spk(self)
        elif self.a.route == "fm":
            analyse_fm(self)
        dump(str(self.out / "report.json"), self.res)


def frames(path):
    import numpy as np
    d, rate = load_wav(path)
    spt = int(rate / 18.2065)
    n = len(d) // spt
    rms = np.sqrt(np.mean(d[:n * spt].reshape(n, spt) ** 2, axis=1))
    return d, rate, spt, rms


def analyse_spk(r):
    import numpy as np
    from xmastreeqa_endure import score_limits
    spk = [w for w in r.out.glob("audio.*.wav") if "speaker" in w.name]
    if not spk:
        r.res["audio"] = "no speaker capture"
        return
    d, rate, spt, rms = frames(spk[0])
    key = spk[0].name
    mk = {m["name"]: m for m in r.marks}
    rest, note = score_limits()
    r.res["score_longest_rest_ticks"], r.res["score_longest_note_ticks"] = rest, note

    def seg_rms(a, b):
        fa, fb = mk[a]["samples"].get(key, 0), mk[b]["samples"].get(key, 0)
        return float(np.sqrt(np.mean(d[fa:fb] ** 2))) if fb > fa else None

    for a, b, what in (("paused", "paused-end", "pause"), ("muted", "muted-end", "mute")):
        v = seg_rms(a, b)
        r.check("%s_silent_capture" % what, v is not None and v < 0.002, "RMS %s between %s and %s" % (v, a, b))
    # each effect: the 3 s after it - sound present, no held pitch / silence past the score
    out = {}
    for name in ("fx-pick", "fx-place", "fx-invalid", "fx-remove", "fx-save", "fx-celebrate"):
        if name not in mk:
            continue
        f0 = mk[name]["samples"].get(key, 0) // spt
        f1 = min(len(rms), f0 + int(4 * 18.2))
        sil = held = cur = 0
        run, last = 0, None
        for i in range(f0, f1):
            if rms[i] < 0.003:
                cur += 1
                sil = max(sil, cur)
                run, last = 0, None
                continue
            cur = 0
            f = dominant(d[i * spt:(i + 1) * spt], rate)
            run = run + 1 if last and f and abs(f / last - 1) < 0.02 else 1
            last = f
            held = max(held, run)
        out[name] = {"longest_silence_ticks": sil, "longest_held_ticks": held,
                     "sounding_fraction": round(float(np.mean(rms[f0:f1] >= 0.003)), 2)}
    r.res["effects_audio"] = out
    bad = {k: v for k, v in out.items() if v["longest_silence_ticks"] > rest + 3 or v["longest_held_ticks"] > note + 3}
    r.check("melody_back_after_effects", not bad and out, "per effect %s (score: rest %d, note %d ticks)" % (
        out, rest, note))
    tail = float(np.sqrt(np.mean(d[-int(rate):] ** 2))) if len(d) > rate else None
    r.check("silent_after_close", tail is not None and tail < 0.002, "RMS of the last second %s" % tail)


def analyse_fm(r):
    import numpy as np
    fm = [w for w in r.out.glob("audio.*.wav") if "adlib" in w.name or "opl" in w.name]
    if not fm:
        r.res["audio"] = "no OPL capture among %s" % [w.name for w in r.out.glob("*.wav")]
        return
    d, rate, spt, rms = frames(fm[0])
    key = fm[0].name
    mk = {m["name"]: m for m in r.marks}
    out = {}
    for name in ("route-FM", "route-Speaker", "route-Off", "route-FM again"):
        if name in mk:
            f0 = mk[name]["samples"].get(key, 0) // spt
            out[name] = round(float(np.sqrt(np.mean(rms[f0 + 10:f0 + 40] ** 2))), 5) if f0 + 40 < len(rms) else None
    r.res["fm_rms_after_route"] = out
    # "Speaker" on a card whose driver takes the system's tones sounds through
    # the card's tone tier (OPL channel 8) - ruled right (DECISIONS, qa3-08)
    r.check("fm_capture_follows_route", out.get("route-FM", 0) and out["route-FM"] > 0.005 and
            (out.get("route-Speaker") or 0) > 0.005 and (out.get("route-Off") or 0) < 0.002 and
            (out.get("route-FM again") or 0) > 0.005, "OPL RMS 0.5-2.2 s after each switch %s" % out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", choices=sorted(CFG), required=True)
    a = ap.parse_args()
    r = Run(a)
    r.main()
    print(json.dumps({k: v for k, v in r.res.items() if k not in ("marks", "traceback")}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
