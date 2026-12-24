#!/usr/bin/env python3
"""kingmid - options for MIDNIGHT when the Mountain King was the song last chosen.

Everything is ../emusic.py's and tools/ffmusic.py's; nothing outside this folder is written.
An option is a `.part`: phrases (named k..) and 16 `order` rows that take the MIDDLE place in
base.bmu, whose own king phrases go. What comes of it, midnight-NAME.bmu, is complete
and can stand where ../midnight.bmu stands; the other two dresses are held to it note for note.
`limp.bmu` is a song of its own: it has another bar. bank-add.bmb goes at the end of ../bank.bmb.

THE GIANT WAS CHOSEN (the owner, 2026-12-24: "it works well on both AdLib and PC speaker once it gets
going") and is in ../midnight.bmu note for note as they heard him. The others are kept in reserve;
base.bmu is `midnight` as it was when they were made, and all of them are made from it.

THE ONE THING TO COME BACK TO, IF THEY ASK, is the way in from the clip's bells: "the transition from
midnight bells is slightly weak compared to some of the others but I don't think I want to change it
because it breaks the good looping point it has". The round and its loop point are to stay.

TO TAKE ANOTHER: midnight-NAME.bmu becomes ../midnight.bmu, and the instruments of bank-add.bmb that it
names (`check` lists them) go at the end of ../bank.bmb, for `giant`'s. Nothing in the engine changes. For `limp`:
limp.bmu goes last in ../emusic.py's SONGS, `midnight`'s middle order row says the Clock's again, and
ffescs.inc's `.mid` asks for that song, fitting 0, when the song last chosen was the King.

    python3 kingmid.py build     # midnight-*.bmu
    python3 kingmid.py check     # the notes, the other dresses, lateness, the strokes over it, sizes, cost
    python3 kingmid.py why       # the three midnights as they are, counted
    python3 kingmid.py page      # listen.html
"""
import base64
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
sys.dont_write_bytecode = True
sys.path.insert(0, UP)
import emusic as E                                                      # noqa: E402
M = E.M
PARTS = ["chase", "crash", "giant", "mill"]
OPTS = PARTS + ["limp"]
NFIT = 3


def read(p):
    return open(p, encoding="utf-8").read()


def build():
    src = read(os.path.join(HERE, "base.bmu")).split("\n")
    for nm in PARTS:
        part = read(os.path.join(HERE, nm + ".part")).split("\n")
        title = part[0].split(" ", 1)[1]
        rows = [x[6:].strip() for x in part if x.startswith("order ")]
        note = [x for x in part if x.startswith(";")]
        body = [x for x in part[1:] if x and not x.startswith((";", "order "))]
        names = re.findall(r"^(?:lead|bass|chord|drum)\s+(\w+)", "\n".join(body), re.M)
        kinds = dict(lead=0, bass=1, chord=2, drum=3)
        assert len(rows) == 16, nm
        # a .part names a phrase once a KIND; a song has one namespace
        has = {(kinds[a], b) for a, b in re.findall(r"^(lead|bass|chord|drum)\s+(\w+)", "\n".join(body), re.M)}
        pre = ["K", "B", "C", "D"]
        body = [re.sub(r"^(lead|bass|chord|drum)(\s+)(\w+)", lambda m: m[1] + m[2] + pre[kinds[m[1]]] + "_" + m[3], x) for x in body]
        rows = [" ".join(pre[i] + "_" + w if (i, w) in has else w for i, w in enumerate(r.split())) for r in rows]
        out, n = [], 0
        for x in src:
            if re.match(r"^lead k\d", x):
                continue
            if x.startswith("; --- the king's hall"):
                out += ["; --- the king's hall: " + title] + note + body
                continue
            if x.startswith("order "):
                a, b, c = x[6:].split("/")
                if n >= 2:
                    b = " %s " % rows[n - 2]
                x = "order %s/%s/%s" % (a, b, c)
                n += 1
            out.append(x)
        open(os.path.join(HERE, "midnight-%s.bmu" % nm), "w", encoding="utf-8").write("\n".join(out))
        assert names


def bank_base():
    """../bank.bmb without what was taken from here (its last lines, from the heading on)"""
    return read(os.path.join(UP, "bank.bmb")).split("; --- MIDNIGHT'S KING (")[0].rstrip() + "\n"


def bank_for(songs_text):
    """../bank.bmb and, of bank-add.bmb, the instruments the song names"""
    add = re.split(r"(?=^inst )", read(os.path.join(HERE, "bank-add.bmb")), flags=re.M)
    want = [a for a in add[1:] if re.search(r"(@|voice \w+ )%s\b" % a.split()[1], songs_text)]
    f = tempfile.NamedTemporaryFile("w", suffix="-bank.bmb", delete=False)
    f.write(bank_base() + "\n" + "\n".join(want))
    f.close()
    try:
        return M.parse_bank(f.name), [a.split()[1] for a in want]
    finally:
        os.unlink(f.name)


def song(name, bank, where=HERE):
    here, E.HERE = E.HERE, where
    try:
        return E.load_song(name, bank)
    finally:
        E.HERE = here


def pieces():
    """{key: (song, its part, the bank's part, fitting, bank, new instruments)}: the options, then what is there"""
    out = {}
    for nm in OPTS:
        f = "limp" if nm == "limp" else "midnight-" + nm
        bank, new = bank_for(read(os.path.join(HERE, f + ".bmu")))
        s = song(f, bank)
        out[nm] = s, E.build_song(s, bank), M.build_snd(bank), 0 if nm == "limp" else 1, bank, new
    bank, _ = bank_for("")
    s = song("base", bank)
    for f, nm in ((1, "now"), (0, "clock"), (2, "green")):
        out[nm] = s, E.build_song(s, bank), M.build_snd(bank), f, bank, []
    return out


PACE = [2.0, 3.1, 1.6, 4.4, 2.7, 5.2, 1.2, 3.6, 2.2, 6.0, 3.3, 3.9]       # a player's: 39 s, seconds between strokes


def notes_of(part, snd, fit, ticks):
    with E.at(fit):
        q = E.ESeq(snd, part)
    q.keylog = []
    for _ in range(ticks):
        q.step()
    return q.keylog


def run(part, snd, fit, arm, secs, fps=35, strokes=(), first=0):
    ev = {int(t * M.PIT_HZ / M.FPS_PERIOD[fps]): [(first + i, 0, 0)] for i, t in enumerate(strokes)}
    with E.at(fit):
        return M.play(snd, part, arm, secs, fps, ev, want_seq=True)


def check():
    import numpy as np
    import emlab as L
    P = pieces()
    bad = []
    base = P["now"]
    snd0 = base[2]
    up = lambda x: (x + 15) // 16 * 16
    # (a song of its own leaves the king's own phrases in `midnight` for nobody: its middle table then
    # says the Clock's again)
    b = E.copy.copy(base[0])
    b.orders = [b.orders[0], b.orders[0], b.orders[2]]
    bare = up(len(E.build_song(b, base[4])))
    others = E.block(E.load()) - up(len(E.load()[2])) - up(len(E.load()[3]["midnight"]))
    print("SIZE and COST. the block: all the table's music with this one in it, of the %d bytes it may be" % E.ROOM)
    for nm in OPTS + ["now", "clock", "green"]:
        s, part, snd, f, bank, new = P[nm]
        ticks = M.song_ticks(part)
        # the part plays its source; the other dresses are untouched
        v = E.dressed(s, f)
        v.id = "midnight/" + nm
        want, n = M.source_notes(v, bank)
        if sorted(notes_of(part, snd, f, n)) != want:
            bad.append(nm + ": the part's notes are not the source's")
        if nm in PARTS:
            for g in (0, 2):
                if notes_of(part, snd, g, ticks * 2) != notes_of(base[1], snd0, g, ticks * 2):
                    bad.append("%s: dress %d of midnight has changed" % (nm, g))
                for arm in ("spk", "fm"):           # (...and so is every tone and register it sends)
                    if run(part, snd, g, arm, 26)[0] != run(base[1], snd0, g, arm, 26)[0]:
                        bad.append("%s: dress %d of midnight sends something else (%s)" % (nm, g, arm))
        E.M.Seq = E.STOCK
        bad += [x for x in M.check_song(v, M.build_song(v, bank), snd, bank, [35, 30, 25], False) if "late in" not in x and "never" not in x]
        E.M.Seq = E.ESeq
        # lateness on the second time round, and with the twelve strokes falling over it
        first = list(bank.sfx).index("stroke1")
        late, lost, cost = {}, 0, []
        secs = ticks / M.TICK_HZ
        at, t = [], 0
        for d in PACE:
            t += d
            at.append(t)
        for fps in (35, 25):
            for st in ((), at):
                _, q, chip = run(part, snd, f, "fm", 45, fps, st, first)
                q0 = ticks - M.song_ticks(part, True) + 90
                for vv, l, tt in chip.late:
                    if tt > q0 and vv < 6:
                        late[vv] = max(late.get(vv, 0), l)
                lost = max(lost, len([d for d in q.dropped if d[0] > q0]))
        for arm, k0, k1 in (("spk", 2174, 2553), ("fm", 2355, 2331)):
            a, q, _ = run(part, snd, f, arm, secs)
            cost.append(k0 + k1 * (sum(x.nkeys for x in q.v) + (len(a) if arm == "spk" else sum(len(b) for _, b in a)))
                        / (secs * M.PIT_HZ / M.FPS_PERIOD[35]))
        if lost > 12 or late.get(0, 0) > 2 or max(late.values()) > 9:
            bad.append("%s: %d key(s) lost, late by voice %s" % (nm, lost, late))
        grow = others + up(len(snd)) + (up(len(part)) + bare if nm == "limp" else up(len(part)))
        fa = run(part, snd, f, "fm", secs)[0]
        sa = run(part, snd, f, "spk", secs)[0]
        y = M.render_fm(fa, secs)[0]
        seg = M.spk_segments(sa, secs)
        g = M.measure(M.render_fm(fa, secs, {0})[0], M.RATE, M.fm_segments(fa, secs, 0), minlen=.07)
        lv = {k: L.db(M.render_fm(fa, secs, c)[0]) for k, c in (("tune", {0}), ("bass", {1}), ("chord", {2, 3, 4}), ("drum", {5}), ("tick", {6}))}
        print("  %-6s %5d bytes, loop %.1f s | block %5d%s | clocks a frame %d / %d | late %s, lost %d | %.1f LUFS, %s | tune on pitch %d/%d | speaker %.1f tones a second, %d%% | %s" % (
            nm, len(part), M.song_ticks(part, True) / M.TICK_HZ, grow, "" if grow <= E.ROOM else " NO ROOM", *cost,
            "".join(str(late.get(i, ".")) for i in range(6)), lost, L.lufs(y),
            " ".join("%s %+.0f" % (k, x - lv["tune"]) for k, x in lv.items() if k != "tune"), sum(abs(x[3]) < 8 for x in g), len(g),
            len(seg) / secs, 100 * sum(b - a for a, b, _ in seg) / secs, " ".join(new)))
        # the bells: how long, of a loop, some held note is a semitone from one of the five
        tl = [x for x in M.timeline(v, bank)[0] if x[2] < 5]
        span = max(x[1] for x in tl)
        clash = np.zeros(span, bool)
        for a, b, _, n, _ in tl:
            if n % 12 in (3, 5, 6, 8, 10, 0, 1):
                clash[a:b] = n % 12 not in (6, 0) or clash[a:b]
        print("         a note foreign to E minor sounds %d%% of the time" % (100 * clash.mean()))
    # what was taken: ../midnight.bmu and ../bank.bmb play `giant`, and pack to its very bytes
    bank, songs, snd, parts = E.load()
    for f, nm in ((1, "giant"), (0, "clock"), (2, "green")):
        for arm in ("spk", "fm"):
            for fps in (35, 30, 25):
                if run(parts["midnight"], snd, f, arm, 50, fps)[0] != run(P[nm][1], P[nm][2], P[nm][3], arm, 50, fps)[0]:
                    bad.append("../midnight.bmu's dress %d is not %s (%s)" % (f, nm, arm))
    mid = next(s for s in songs if s.id == "midnight")
    if E.plain(mid, bank) != E.plain(P["giant"][0], P["giant"][4]):
        bad.append("../midnight.bmu does not pack to midnight-giant.bmu's bytes")
    print("kingmid check: %d finding(s)" % len(bad))
    for x in bad:
        print("  " + x)
    return not bad




def why():
    P = pieces()
    print("today's three, the 16 bars that go round (a bar is 16 rows):")
    for nm in ("clock", "now", "green"):
        s, part, snd, f, bank, _ = P[nm]
        v = E.dressed(s, f)
        rows = v.order[s.loop:]
        ld = [[(e.row, e.rows, e.notes[0]) for e in v.phrases[r[0]][1] if e.notes] for r in rows]
        bs = [[e.notes[0] % 12 for e in v.phrases[r[1]][1] if e.notes] for r in rows]
        n = sum(map(len, ld))
        eighth = sum(1 for b in ld for x in b if x[1] == 2)
        on = lambda b: {x[0] for x in b}
        bassrows = {0, 2, 4, 6, 8, 10, 12, 14}
        same = sum(len(on(b) & bassrows) for b in ld)
        beats = sum(1 for b in ld for x in b if x[1] >= 4)
        roots = [M.PC_NAME[b[0]] for b in bs]
        ch = [r[2] for r in rows if r[2] != "-"]
        hi = [x[2] for b in ld[:8] for x in b]
        print("  %-6s %.1f notes a bar; %d%% are eighths, %.1f a bar are a beat or longer; rhythms in 16 bars: %d; the bass's bars stand on %s (%d changes); bars with a chord %d; first eight %s to %s" % (
            nm, n / 16, 100 * eighth / n, beats / 16, len({tuple(x[:2] for x in b) for b in ld}), " ".join(roots[:8]),
            sum(a != b for a, b in zip(roots, roots[1:])), len(ch), M.note_name(min(hi)), M.note_name(max(hi))))


def mp3(y, rate="56k"):
    with tempfile.TemporaryDirectory() as d:
        M.write_wav(d + "/a.wav", y)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", d + "/a.wav", "-ac", "1", "-ar", "32000", "-b:a", rate, d + "/a.mp3"], check=True)
        return base64.b64encode(open(d + "/a.mp3", "rb").read()).decode()


def page():
    P, out, LEAD, G = pieces(), {}, 0.75, 1.4
    segs = lambda a, t: [[round(x, 4), round(z - x, 4), round(h, 1)] for x, z, h in M.spk_segments(a, t)]
    for nm, (s, part, snd, f, bank, _) in P.items():
        full, loop = M.song_ticks(part) / M.TICK_HZ, M.song_ticks(part, True) / M.TICK_HZ
        t = full + LEAD + .3
        out[nm] = dict(t=round(t, 3), loop=[full - loop + LEAD, full + LEAD], fm=mp3(M.render_fm(run(part, snd, f, "fm", t)[0], t)[0] * G),
                       spk=segs(run(part, snd, f, "spk", t)[0], t))
    bank, songs, snd, parts = E.load()
    i0 = list(bank.sfx).index("stroke1")
    for i in range(12):
        t = 1.9
        ac = {arm: M.play(snd, None, arm, t, 35, {0: [(i0 + i, 0, 0)]}) for arm in ("fm", "spk")}
        out["stroke%d" % (i + 1)] = dict(t=t, fm=mp3(M.render_fm(ac["fm"], t)[0] * G, "48k"), spk=segs(ac["spk"], t))
    t = M.song_ticks(parts["sruns"]) / M.TICK_HZ + 1
    ac = {arm: M.play(snd, None, arm, t, 35, {0: [("sting", parts["sruns"])]}) for arm in ("fm", "spk")}
    out["sruns"] = dict(t=t, fm=mp3(M.render_fm(ac["fm"], t)[0] * G), spk=segs(ac["spk"], t))
    h = read(os.path.join(HERE, "listen.src.html")).replace("/*DATA*/", "const S=%s,PACE=%s;" % (json.dumps(out, separators=(",", ":")), PACE))
    p = os.path.join(HERE, "listen.html")
    open(p, "w", encoding="utf-8").write(h)
    print("listen.html: %.2f MB" % (os.path.getsize(p) / 1e6))


if __name__ == "__main__":
    build()
    ok = True
    for a in sys.argv[1:] or ["check"]:
        ok = {"build": lambda: True, "check": check, "why": why, "page": page}[a]() is not False and ok
    sys.exit(0 if ok else 1)
