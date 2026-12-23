"""emlab - emusic.py's measurements, renders and listen.html (EMUSIC.md says what each found).
Not a module to run: `python3 emusic.py measure|wav|page`."""
import base64
import json
import os
import re
import subprocess
import tempfile

import numpy as np

import __main__ as E
M = E.M
FPS = 35


def lufs(y):
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
    M.write_wav(f, y)
    e = subprocess.run(["ffmpeg", "-nostats", "-i", f, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    os.unlink(f)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1])


def db(y):
    return 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9)


def peak(y, w=0.05):
    """the loudest 50 ms, dB"""
    k = int(w * M.RATE)
    p = np.convolve(np.asarray(y, float) ** 2, np.ones(k) / k, "valid")
    return 10 * np.log10(p.max() + 1e-12)


def secs(parts, s):
    return M.song_ticks(parts[s.id]) / M.TICK_HZ


def fx_play(snd, i, arm, t, song=None, strength=0):
    return M.play(snd, song, arm, t, FPS, {2: [(i, strength, 0)]})


def fx_secs(bank, nm, arm):
    x = bank.sfx[nm]
    g = x.spk if arm == "spk" and x.spk is not None else x.segs
    return sum(s[0] for s in g) / M.TICK_HZ


def measure(a):
    bank, songs, snd, parts = E.load()
    fxn = list(bank.sfx)
    print("THE SONGS, one pass at 35 a second. AdLib: LUFS, loudest 50 ms, the tune on pitch (its voice "
          "alone), what is under it; speaker: tones a second, sounding, on pitch")
    lev = {}
    for s, f, nm in E.every(songs):
        t = secs(parts, s)
        with E.at(f):
            fa, sa = M.play(snd, parts[s.id], "fm", t, FPS), M.play(snd, parts[s.id], "spk", t, FPS)
        y = M.render_fm(fa, t)[0]
        solo = {k: M.render_fm(fa, t, c)[0] for k, c in (("tune", {0}), ("bass", {1}), ("chords", {2, 3, 4}), ("5", {5}), ("6", {6}))}
        lv = {k: db(v) for k, v in solo.items()}
        lev[nm] = lufs(y if t > 3.5 else np.tile(y, 3))
        g = M.measure(solo["tune"], M.RATE, M.fm_segments(fa, t, 0))
        z = M.render_spk(sa, t, cone=False)
        seg = M.spk_segments(sa, t)
        gs = M.measure(z, M.RATE, seg, minlen=.1)
        n = [b - x for x, b, _ in seg]
        print("  %-15s %6.1f LUFS %6.1f dB  %3d/%-3d %s | %4.1f a second, %2.0f%%, %d/%d" % (
            nm, lev[nm], peak(y), sum(abs(x[3]) < 5 for x in g), len(g),
            " ".join("%s %+.0f" % (k, v - lv["tune"]) for k, v in lv.items() if k != "tune" and v > -80),
            len(n) / t, 100 * sum(n) / t, sum(abs(x[3]) < 8 for x in gs), len(gs)))
    # 640K's line through Event Horizon's measured songs (k640/music/kmusic.py cost): clocks a frame
    print("WHAT IT COSTS, an estimate: clocks a frame at 35 a second, speaker / AdLib (Gravity Well, measured: 4,577 / 7,953)")
    for s, f, nm in E.every(songs):
        if s.id in E.STINGS:
            continue
        t, c = secs(parts, s), []
        for arm, k0, k1 in (("spk", 2174, 2553), ("fm", 2355, 2331)):
            with E.at(f):
                ac, q, _ = M.play(snd, parts[s.id], arm, t, FPS, want_seq=True)
            c.append(k0 + k1 * (sum(v.nkeys for v in q.v) + (len(ac) if arm == "spk" else sum(len(b) for _, b in ac)))
                     / (t * M.PIT_HZ / M.FPS_PERIOD[FPS]))
        print("  %-15s %5.0f / %5.0f" % (nm, *c))
    print("THE EFFECTS on the AdLib: the loudest 50 ms of each, dB")
    r = {nm: peak(M.render_fm(fx_play(snd, i, "fm", fx_secs(bank, nm, "fm") + .5), fx_secs(bank, nm, "fm") + .5)[0]) for i, nm in enumerate(fxn)}
    print("  " + "  ".join("%s %.0f" % (k, v) for k, v in sorted(r.items(), key=lambda x: -x[1])))
    print("STING AGAINST SONG: the notes a sting holds, and those of them no song's scale has")
    al = {s.id: s.scale for s in songs}
    for s in songs:
        if s.id in E.STINGS:
            pc = {n % 12 for x in M.timeline(s, bank)[0] if x[2] < 5 for n in [x[3]]}
            print("  %-9s %-28s outside: %s" % (s.id, " ".join(M.PC_NAME[p] for p in sorted(pc)), ", ".join(
                "%s %s" % (k, " ".join(M.PC_NAME[p] for p in sorted(pc - al[k]))) for k in ("clock", "king", "green") if pc - al[k]) or "none"))
    # the effects' notes against midnight and the songs' chords
    odd = {}
    for nm, x in bank.sfx.items():
        for sg in x.segs + (x.spk or []):
            n = sg[1] & 127
            if n and not sg[2] and n % 12 not in (7, 9, 11, 2, 4):
                odd.setdefault(nm, set()).add(M.PC_NAME[n % 12])
    print("effects with a held note outside G A B D E: " + (", ".join("%s (%s)" % (k, " ".join(sorted(v))) for k, v in odd.items()) or "none"))


def all_renders(bank, songs, snd, parts):
    """(kind, key, name, seconds, {arm: acts})"""
    for s, f, nm in E.every(songs):
        t = secs(parts, s) + (1.2 if s.id in E.STINGS else 0)
        ac = {}
        for arm in ("fm", "spk"):
            with E.at(f):
                if s.id in E.STINGS:                 # once, then nothing
                    q0 = {0: [("sting", parts[s.id])]}
                    ac[arm] = M.play(snd, None, arm, t, FPS, q0)
                else:
                    ac[arm] = M.play(snd, parts[s.id], arm, t, FPS)
        yield "song", nm, s.name, t, ac
    for i, nm in enumerate(bank.sfx):
        ring = 1.6 if nm.startswith("stro") or nm == "strike" or nm == "stopped" else .45
        t = max(fx_secs(bank, nm, "fm"), fx_secs(bank, nm, "spk")) + ring
        yield "fx", nm, nm, t, {arm: fx_play(snd, i, arm, t) for arm in ("fm", "spk")}


def wav(a):
    bank, songs, snd, parts = E.load()
    os.makedirs(a.o, exist_ok=True)
    for kind, key, _, t, ac in all_renders(bank, songs, snd, parts):
        if a.args and not any(key.startswith(x) for x in a.args):
            continue
        for arm in ac:
            y = M.render_fm(ac[arm], t)[0] if arm == "fm" else M.render_spk(ac[arm], t)
            M.write_wav(os.path.join(a.o, "%s-%s-%s.wav" % (kind, key, arm)), y)
    print("written to " + a.o)


# ------------------------------------------------------------------ listen.html
WORDS = {
    "clock": ("Grandfather's Clock", "Henry Clay Work, 1876. Warm and steady. When the clock stops, short, everything stops, the tick too."),
    "king": ("In the Hall of the Mountain King", "Grieg, 1875. On tiptoe, and faster bar by bar until it is running."),
    "green": ("Greensleeves", "Before 1580. Cool, and lilting in six, over a bowed bass."),
}
STING = [("sjob", "A job is done", "the hour is struck; the cuckoo sings in its first half bar"), ("sruns", "The tower runs", "3.5 s, its clip's length"),
         ("smissed", "Midnight missed", "from twelve down to seven"), ("slost", "Ball lost", "the box runs down"),
         ("sover", "Game over", "the last line of Grandfather's Clock"), ("sbest", "A new best", "eight bells in rounds"),
         ("stilt", "Tilt", "with the mainspring's own effect"), ("sback0", "Turn back: Grandfather's Clock", "the tune backwards"),
         ("sback1", "Turn back: Mountain King", "the tune backwards"), ("sback2", "Turn back: Greensleeves", "the tune backwards")]
GROUPS = [
    ("Flippers and launch", "flipl:Left flipper flipr:Right flipper fliptop:Top_flipper flipclaw:Her_claw flipup:Key_let_go wind:Winding launch:Thrown stopped:First_ball:_the_tower_stops serve:Next_ball nudge:Nudge"),
    ("What the ball hits", "wheel0:Left_wheel wheel1:Right_wheel cup0:Cup_1 cup1:Cup_2 cup2:Cup_3 bob:The_pendulum spin:Spinner vane:Weather_vane key0:Key_1 key1:Key_2 key2:Key_3 key3:Key_4 key4:Key_5 key5:Key_6 strike:The_great_clock lever0:Lever:_music_box lever1:Lever:_owl lever2:Lever:_clock"),
    ("The rail", "rail:Onto_the_rail railjoint:A_joint_under_it points:The_points rollback:Rolled_back trap0:Trapdoor:_box trap1:Trapdoor:_claw home:Home up:Up_to_the_clock round:Round_the_clock hunt1:The_siding,_once hunt2:twice hunt3:three_times hunt4:four_times hunt5:five_times slip:The_signal_slips"),
    ("Who lives there", "hoot:The_owl cuckoo:The_cuckoo bird:The_cuckoo_is_hit mouse0:Mouse_1 mouse1:Mouse_2 mouse2:Mouse_3 mice:The_mice_come_out latched:All_three:_the_latch unlatched:The_latch_opens under:The_mouse_run popup:Out_of_the_run"),
    ("The music box", "grab:The_lid pick0:Pick:_Grandfather's_Clock pick1:Pick:_Mountain_King pick2:Pick:_Greensleeves throw:Thrown_out songend:The_song_is_over"),
    ("Midnight's twelve strokes", " ".join("stroke%d:%d" % (k, k) for k in range(1, 13))),
    ("Kept and lost", "outlane:Outlane caught1:The_catch:_a_save caught2:The_catch:_a_turn_back spring:Sprung_back forward:Time_goes_on saved:Ball_saved tiltwarn:Tilt_warning tilt:The_mainspring"),
]


def page(a):
    bank, songs, snd, parts = E.load()
    by = {s.id: s for s in songs}
    out, tot = {}, 0
    LEAD = 0.75                     # past the loop's first bar line, where the page's loop is cut
    for kind, key, name, t, ac in all_renders(bank, songs, snd, parts):
        o = {}
        if kind == "song" and key[0] != "s":
            s = by[key.split("-")[0]]
            f = E.DRESS[s.id].index(key.split("-")[1]) if "-" in key else 0
            full, loop = M.song_ticks(parts[s.id]) / M.TICK_HZ, M.song_ticks(parts[s.id], True) / M.TICK_HZ
            t = full + LEAD + .3
            with E.at(f):
                ac = {arm: M.play(snd, parts[s.id], arm, t, FPS) for arm in ("fm", "spk")}
            o = dict(loop=[full - loop + LEAD, full + LEAD], bar=M.song_ticks(parts[s.id]) / len(s.orders[0]) / M.TICK_HZ)
        y = M.render_fm(ac["fm"], t)[0] * 1.4
        with tempfile.TemporaryDirectory() as d:
            M.write_wav(d + "/a.wav", y)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", d + "/a.wav", "-ac", "1", "-ar", "32000", "-b:a",
                            "56k" if kind == "song" else "48k", d + "/a.mp3"], check=True)
            b = open(d + "/a.mp3", "rb").read()
        tot += len(b)
        o.update(t=round(t, 3), fm=base64.b64encode(b).decode(),
                 spk=[[round(x, 4), round(z - x, 4), round(h, 1)] for x, z, h in M.spk_segments(ac["spk"], t)])
        if kind == "song" and key[0] == "s":
            o["len"] = secs(parts, by[key])
        out[key] = o
    seen = {w.split(":")[0] for _, g in GROUPS for w in re.sub(r"flipl:Left flipper flipr:Right flipper", "flipl:Left_flipper flipr:Right_flipper", g).split()}
    miss = set(bank.sfx) - seen
    if miss:
        raise SystemExit("emlab: listen.html has no button for " + " ".join(sorted(miss)))
    groups = [[t, [[w.split(":")[0], w.split(":", 1)[1].replace("_", " ")] for w in
                   g.replace("Left flipper", "Left_flipper").replace("Right flipper", "Right_flipper").split()]] for t, g in GROUPS]
    html = open(os.path.join(E.HERE, "listen.src.html"), encoding="utf-8").read()
    html = html.replace("/*DATA*/", "const S=%s,WORDS=%s,STING=%s,GROUPS=%s;" % tuple(
        json.dumps(x, separators=(",", ":")) for x in (out, WORDS, STING, groups)))
    p = os.path.join(E.HERE, "listen.html")
    open(p, "w", encoding="utf-8").write(html)
    print("listen.html: %d pieces, %d effects, %.2f MB (%.2f of it MP3)" % (
        sum(k not in bank.sfx for k in out), len(bank.sfx), os.path.getsize(p) / 1e6, tot / 1e6))
