#!/usr/bin/env python3
"""regulussong - Regulus Run's MUSIC: the source analysed on the host, and
two songs played by the guest's SND equal to tools/rrsong.py's Player
register pair for register pair, on an AdLib and on the speaker
(docs/REGULUS-SPEC.md 14.4-14.6).

  * HOST: `rrsong.check` over every apps/regulus/music/*.rrs - every song
    in its key, whole beats a bar, no stuck note, the loop point on a bar
    line - with no finding; every song the emitted rrsnd.inc numbers
    (SONG_*) is one `check` analysed (none skipped). RED ARM: the same
    source with one note of a song in a key moved a semitone OUT of it is
    a finding - so `check` can fail;
  * GUEST, AdLib (os8088_5150_herc_sb_gla): tools/rrsongguest.py's PARITY
    for `title` and `combat` - the game at SETUP, the host's song request,
    Player set to SND's own state, two breakpoints in SND (its SERVICE and
    its OPL write batch), every service made again by Player and its
    register pairs the guest's, pair for pair, over SECS guest seconds;
  * GUEST, the speaker (os8088_5150_herc_gla): the same for `title` and
    `system`, the tone calls compared.

  * THE LONG IDLE RUN (REGULUS-SPEC 14.2's THE CLOCK, 14.5), HOST:
    `rrsong.idle` - every song, and every sting with the song that follows
    it in play, left alone for ten minutes on both backends from SND's clock
    at 0 and just short of each of its turns: it never ends, never holds a
    key past its longest written chain, and plays the same service for
    service whatever the clock read. RED ARM: Player deciding "still to
    come?" by the operands (the module before SN_DIFF, the owner's "hung up
    on a note, and stopped") is refused;
  * THE CLOCK, GUEST, one leg a backend (the AdLib on the Hercules 5150, the
    speaker on the CGA 5150): rrsongguest's `clock` - `system` across SND's
    clock's turn at 8000h EQUAL to Player, the old compare DIFFERING over the
    same services (the leg reaches the defect), then a DOOR - out of the
    game and in again - and the title song from its top on a clock from 0.

  * NAV'S TONES (REGULUS-SPEC 14.3, `RR_ABI` 21), HOST: SND's view of the
    NAV block (its SN_NVB_*, SN_NM_*, SN_NVF_OVERLAY) is rrnav.py's, the
    cues RRCUE_* are rrnav's RF_* number for number, sn_cuefx gives each of
    the four drive refusals an effect of its own, every NAV tone is keyed
    for 300 ms at most, and the `lane` piece LOOPS (Player past its end is
    in its loop bar, still keying notes) in E minor. RED ARM: SND's
    selection offset moved by one is refused;
  * NAV'S TONES, GUEST, BY KEYS, on the CGA 5150 (the speaker) and the
    Hercules 5150 with its AdLib (the chip): SETUP's SYSTEM row at REGULUS (dangers poked to 0),
    then J with nothing selected (NO DESTINATION's effect), N (the
    selection's tick), Tab to QUARRY, J (the spool) and the jump - its
    departure the drive's whoosh on the speaker, the `jump` song on the
    chip - J at once after the arrival (DRIVE CHARGING), J once the drive
    is charged (ALREADY THERE: the destination is HERE), Tab, J and J (the
    spool given up), and J with the drive's jam counter poked (DRIVE
    JAMMED) - each read off SND's control block (RRSNC_LAST, cleared before
    each key, RRSNC_NFX, the song) and the NAV block, logged step by step.

  * THE DEPARTURE (14.3): host, a hail then the jump at 0 to 90 periods -
    `jump` six periods in and 2 s on, every offset (red arm: the jump
    wanted as any mode change leaves `hail`); guest, rrsongguest's
    `departure` on the AdLib - a hail poked into SCENE 0, 4, 18, 40 and
    80 periods before the mailbox's JUMP, `jump` each time.

`python3 tests/regulussong.py [parity] [clock] [departure] [cga] [adlib]` runs the host half and
the guest legs named (all of them with none).

The guest half IS rrsongguest's parity (a measurement tool, run here as a
row): this file points its build/ reads at the run's tree
(os88build.at) and asserts that each song was compared and came out EQUAL.
"""
import io
import os
import re
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import struct                                               # noqa: E402
import os88build                                            # noqa: E402
import rrsong                                               # noqa: E402
from os88fixture import need                                # noqa: E402

SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
MUSIC = os.path.join(ROOT, "apps", "regulus", "music")
SECS = 6.0
GUEST = (("os8088_5150_herc_sb_gla", "fm", ("title", "combat")),
         ("os8088_5150_herc_gla", "speaker", ("title", "system")))
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulussong: FAIL %s" % msg, flush=True)
    return cond


def source():
    src = rrsong.Source()
    for f in sorted(os.listdir(MUSIC)):
        if f.endswith(".rrs"):
            src.load(os.path.join(MUSIC, f))
    return src


def host():
    src = source()
    buf = io.StringIO()
    with redirect_stdout(buf):
        n = rrsong.check(src)
    out = buf.getvalue()
    names = [s.name for s in src.ordered_songs()]
    shown = re.findall(r"^(\w+)\s+(?:loop|sting)\s", out, re.M)
    check(n == 0, "rrsong check: %d finding(s):\n%s" % (n, out[-1500:]))
    inc = open(os88build.at("build/rrgen/rrsnd.inc")).read()
    emitted = sorted(x.lower() for x in re.findall(r"^SONG_(\w+) equ", inc, re.M))
    check(len(names) >= 10 and sorted(shown) == sorted(names)
          and set(emitted) <= set(names),
          "every song analysed: check printed %s; the source has %s; rrsnd.inc "
          "numbers %s" % (sorted(shown), sorted(names), emitted))
    # RED ARM: one note moved a semitone out of its song's key
    red = source()
    for song in red.ordered_songs():
        if not song.key:
            continue
        for pname, tr in song.order:
            for ch, ev in song.patterns[pname].items():
                if song.chans[ch][1]:
                    continue
                for k, (kind, a, ln) in enumerate(ev):
                    if kind in "nl" and (a + tr + 1) % 12 not in song.key[1]:
                        ev[k] = (kind, a + 1, ln)
                        with redirect_stdout(io.StringIO()):
                            nr = rrsong.check(red)
                        check(nr > 0, "RED ARM: %s with a note moved out of %s "
                              "passes check" % (song.name, song.key[0]))
                        return len(names)
    check(False, "RED ARM: no song had a note to move out of its key")
    return len(names)


def idle_host():
    """THE LONG IDLE RUN on the host, and its red arm"""
    src = source()
    buf = io.StringIO()
    with redirect_stdout(buf):
        n = rrsong.idle(src)
    out = buf.getvalue()
    runs = len(re.findall(r"^idle ", out, re.M))
    check(n == 0 and runs == 2 * len(src.songs),
          "rrsong idle: %d finding(s) over %d runs:\n%s" % (n, runs, out[-1500:]))
    s16 = lambda x: ((x & 0xFFFF) ^ 0x8000) - 0x8000
    good = rrsong.Player.later
    rrsong.Player.later = lambda self, due: s16(due) > s16(self.now)
    try:
        with redirect_stdout(io.StringIO()):
            nr = rrsong.idle(src, 120.0)
    finally:
        rrsong.Player.later = good
    check(nr > 0, "RED ARM: the operands' compare across 8000h passes rrsong idle")
    return runs


CLOCK = (("os8088_5150_herc_sb_gla", "fm"), ("os8088_5150_cga_gla", "speaker"))


def departure_host():
    """THE DEPARTURE (14.3) on the host: `system` playing, a HAIL taken,
    then the jump wanted 0 to 90 periods later - six periods into the jump
    the song is `jump` at every offset, and 2 s on still `jump`. RED ARM:
    the jump wanted as any other mode change (the sting plays to its end)
    leaves `hail` at the offsets inside the sting"""
    src = source()

    def run(off, depart):
        p = rrsong.Player(src)
        p.play("system")
        for _ in range(40):
            p.service(1)
        p.service(1, sting="hail")
        for _ in range(off):
            p.service(1)
        p.service(1, want="jump", depart=depart)
        out = []
        for t in range(1, 80):
            p.service(1)
            if t in (6, 73):
                out.append(p.song.name if p.song else None)
        return out
    bad = [off for off in range(91) if run(off, True) != ["jump", "jump"]]
    check(not bad, "the departure: a hail then the jump at offsets %r does not play "
          "jump" % bad)
    red = [off for off in range(91) if run(off, False)[0] == "hail"]
    check(len(red) >= 50, "RED ARM: without the departure's rule a hail is heard over "
          "the jump at only %d offsets" % len(red))
    return len(red)


# --- NAV'S TONES -------------------------------------------------------------
NAVTONES = ("refuse", "nodest", "there", "charge", "jammed", "select",
            "spool", "spooldn")
CUE_MACHINES = (("cga", "os8088_5150_cga_gla"), ("adlib", "os8088_5150_herc_sb_gla"))


def snd_view(text):
    """SND's NAV-block equates out of rrsnd.asm's source"""
    return {k: int(v, 0) for k, v in
            re.findall(r"^(SN_NVB_\w+|SN_NM_\w+|SN_NVF_\w+)\s+equ\s+(\S+)", text, re.M)}


def snd_view_ok(text):
    import rrnav as N
    import rrsim as S
    e, off = snd_view(text), S.nvb()
    return (e.get("SN_NVB_MODE") == off["MODE"] and off["FLAGS"] == off["MODE"] + 1
            and e.get("SN_NVB_SEL") == off["SEL"]
            and (e.get("SN_NM_AREA"), e.get("SN_NM_SPOOL"), e.get("SN_NM_JUMP"))
            == (N.NM_AREA, N.NM_SPOOL, N.NM_JUMP)
            and e.get("SN_NVF_OVERLAY") == N.NVF_OVERLAY), e


def nav_host():
    """SND's NAV block against rrnav.py; the cues; the tones' lengths; the
    lane piece."""
    import rrnav as N
    asm = open(os.path.join(ROOT, "apps", "regulus", "rrsnd.asm")).read()
    abi = open(os.path.join(ROOT, "apps", "regulus", "rrabi.inc")).read()
    ok, e = snd_view_ok(asm)
    check(ok, "SND's view of the NAV block %r is not rrnav.py's" % e)
    # RED ARM: the selection's offset moved by one is refused
    red = re.sub(r"^(SN_NVB_SEL\s+equ\s+)(\d+)",
                 lambda m: m.group(1) + str(int(m.group(2)) + 1), asm, flags=re.M)
    check(not snd_view_ok(red)[0], "RED ARM: SND's selection offset moved by one passes")
    cues = {k: int(v) for k, v in re.findall(r"^RRCUE_(\w+)\s+equ\s+(\d+)", abi, re.M)}
    rf = {"NODEST": N.RF_NODEST, "JAMMED": N.RF_JAMMED, "CHARGING": N.RF_CHARGING,
          "THERE": N.RF_THERE, "OFFLINE": N.RF_OFFLINE, "NOCRED": N.RF_NOCRED,
          "NOREPLY": N.RF_NOREPLY}
    check(all(cues.get(k) == v for k, v in rf.items())
          and cues.get("N") == max(rf.values()),
          "RRCUE_* %r are not rrnav's RF_* %r" % (cues, rf))
    m = re.search(r"^sn_cuefx:\s*\n((?:\s+db [^\n]*\n)+)", asm, re.M)
    fx = re.findall(r"SFX_(\w+)", m.group(1)) if m else []
    want = ["NODEST", "JAMMED", "CHARGE", "THERE"]
    check(fx[:4] == want and len(fx) == len(rf),
          "sn_cuefx %r: the four drive refusals want %r, each its own" % (fx, want))
    src = source()
    src.check()
    t_ms = 1000.0 / rrsong.TICK_HZ
    for sfx in src.sfx:
        if sfx.name in NAVTONES:
            fm = sum(t for t, _ in sfx.fmc) * t_ms
            sp = sum(t for t, _ in sfx.spkc) * t_ms
            check(fm <= 310 and sp <= 310, "the NAV tone %s is keyed %.0f ms on "
                  "the chip, %.0f on the speaker (300 at most)" % (sfx.name, fm, sp))
    check(sorted(n for n in NAVTONES if n in [x.name for x in src.sfx]) == sorted(NAVTONES),
          "NAV's tones defined: %r" % [x.name for x in src.sfx])
    lane = [x for x in src.songs if x.name == "lane"]
    if check(lane and lane[0].loop not in (rrsong.LOOP_ONESHOT, 0),
             "the lane piece: a looping song whose loop point is past its top"):
        song = lane[0]
        pats, order = rrsong.song_patterns(song)
        total = sum(pats[o][0] for o in order)
        head = sum(pats[o][0] for o in order[:song.loop])
        check(3 * rrsong.TICK_HZ <= head <= 8 * rrsong.TICK_HZ,
              "the lane piece rises for %.1f s before its loop (a lane is 6 to 9 s since "
              "REGULUS-SPEC 18.25.2: the longer ones hear its loop)"
              % (head / rrsong.TICK_HZ))
        pl = rrsong.Player(src)
        pl.play("lane")
        keyed = 0
        for t in range(total + 2 * (total - head)):
            out, _ = pl.tick()
            if t >= total:
                keyed += sum(1 for r, v in out if 0xB0 <= r < 0xB5 and v & 0x20)
        check(pl.song is not None and pl.song.name == "lane" and keyed > 0,
              "the lane piece past its end: song %s, %d key-ons in its loop"
              % (pl.song and pl.song.name, keyed))
        check(song.key and song.key[0] == "E-minor",
              "the lane piece keeps E minor (it resolves into arrive)")


def cue_guest(tag, machine):
    """NAV'S TONES BY KEYS: every step's SND state logged."""
    import os88marty as M
    import os88ui
    import rrprobe
    import rrnav as N
    import rrsim as S
    K = rrprobe.K
    inc = open(os88build.at("build/rrgen/rrsnd.inc")).read()
    SFX = {n.lower(): int(v) for n, v in re.findall(r"^SFX_(\w+) equ (\d+)", inc, re.M)}
    SONG = {int(v): n.lower() for n, v in re.findall(r"^SONG_(\w+) equ (\d+)", inc, re.M)}
    FXN = {v: k for k, v in SFX.items()}
    SY = N.REGULUS              # SETUP's default SYSTEM (REGULUS-SPEC 18.26.5)
    dest = next(i for i, q in enumerate(SY["pois"]) if q["name"] == "QUARRY")
    nvb = S.nvb()
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait_ticks(9)

        def ctl(mm):
            seg, mid = p.block()["slots"]["S"]
            if not seg or mid != K["RRM_SND"]:
                raise rrprobe.ProbeError("slot S holds module %d, not SND" % mid)
            hdr = bytes(mm.read(seg << 4, 16))
            return (seg << 4) + struct.unpack_from("<H", hdr, K["RRH_CTX"])[0] + K["RRC_SIZE"]

        def snd():
            def rd(mm):
                b = bytes(mm.read(ctl(mm), K["RRSNC_SIZE"]))
                seg = p.block()["segs"]["STATE"]
                nv = bytes(mm.read((seg << 4) + K["RRST_NAV"], 16))
                return b, nv
            b, nv = M.heap_read(m, rd, "SND's control block")
            return {"be": b[K["RRSNC_BE"]], "last": b[K["RRSNC_LAST"]],
                    "nfx": b[K["RRSNC_NFX"]], "song": b[K["RRSNC_SONG"]],
                    "cue": b[K["RRSNC_CUE"]], "nmode": nv[nvb["MODE"]],
                    "flags": nv[nvb["FLAGS"]], "sel": nv[nvb["SEL"]],
                    "here": nv[nvb["HERE"]], "charge": nv[nvb["CHARGE"]]}

        def log(step, st):
            print("regulussong: %s: %-30s row %d  NAV mode %d flags %02X sel %3d "
                  "here %3d charge %3d | SND effect %-8s (%3d started) song %s"
                  % (tag, step, p.block()["mode"], st["nmode"], st["flags"],
                     st["sel"], st["here"], st["charge"],
                     FXN.get(st["last"], st["last"]), st["nfx"],
                     SONG.get(st["song"], st["song"])), flush=True)

        def forget():
            M.heap_read(m, lambda mm: mm.write(ctl(mm) + K["RRSNC_LAST"], b"\xff"),
                        "RRSNC_LAST")

        def press(name, want, step, extra=None, guest=6.0):
            """`name` held until SND's last effect - set to none first - is
            `want` and extra(state) holds; then released"""
            forget()
            box = {}

            def ok(mm):
                box["s"] = snd()
                return box["s"]["last"] == SFX[want] and (extra is None or extra(box["s"]))
            m.key(name, down=True, up=False)
            try:
                M.until(m, ok, "%s: %s" % (step, want), guest=guest, poll=0.05)
            except M.MartyError:
                pass
            finally:
                m.key(name, down=False, up=True)
            st = box.get("s") or snd()
            log(step, st)
            check(st["last"] == SFX[want] and (extra is None or extra(st)),
                  "%s: %s: SND's last effect %s, not %s (NAV mode %d, sel %d, "
                  "charge %d)" % (tag, step, FXN.get(st["last"], st["last"]), want,
                                  st["nmode"], st["sel"], st["charge"]))
            p.wait_ticks(3)
            return st

        def tab_off(sel):
            m.key("Tab", down=True, up=False)
            try:
                M.until(m, lambda mm: snd()["sel"] != sel, "Tab to move the "
                        "selection off %d" % sel, guest=6.0, poll=0.05)
            finally:
                m.key("Tab", down=False, up=True)
            p.wait_ticks(12)            # (past SN_SELGAP: each one a tick)

        def key(name, what):
            M.key_taken(m, name, ui=False, tail=0.1, what=what)

        key("ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        key("Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        key("ArrowDown", "the ENEMY row")
        key("ArrowDown", "the SYSTEM row")
        key("ArrowRight", "the SYSTEM row: REGULUS")   # (its default a fight: 18.26.5)
        key("Enter", "SETUP -> fly")
        d = p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_FLIGHT"])
                   and d["bracket"], "the flight to start", 40.0)
        if not check(d["mode"] == K["RRMO_SYSTEM"], "%s: SETUP's SYSTEM row gave "
                     "mode %d, not SYSTEM" % (tag, d["mode"])):
            return
        p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
        p.wait_ticks(4)
        import regulusnavkeys as NK     # (every jump in REGULUS crosses a
        NK.calm(m, p)                   # zone: dangers 0, so the arrival is certain)
        p.wait_ticks(8)
        st = snd()
        log("REGULUS, at LASTPORT", st)
        be = {K["RRSNB_SPK"]: "speaker", K["RRSNB_FM"]: "fm"}.get(st["be"], "none")
        check(be == ("speaker" if tag == "cga" else "fm"),
              "%s: SND's backend is %s" % (tag, be))
        check(st["sel"] == 0xFF, "%s: a selection (%d) at the start: J would not "
              "be refused" % (tag, st["sel"]))
        press("KeyJ", "nodest", "J, nothing selected")
        press("KeyN", "select", "N: the overlay, a selection",
              extra=lambda s: s["flags"] & N.NVF_OVERLAY and s["sel"] != 0xFF)
        for _ in range(len(SY["pois"]) + 2):    # Tab round to QUARRY: its
            if snd()["sel"] == dest:            # arrival is certain (calm:
                break                           # regulusnavkeys)
            forget()
            tab_off(snd()["sel"])
        st = snd()
        log("Tab to QUARRY", st)
        check(st["sel"] == dest and st["last"] in (SFX["select"], 0xFF),
              "%s: Tab to QUARRY: sel %d, SND's last effect %s (want select)"
              % (tag, st["sel"], FXN.get(st["last"])))
        press("KeyJ", "spool", "J: the spool",
              extra=lambda s: s["nmode"] in (N.NM_SPOOL, N.NM_JUMP))
        forget()
        p.wait(lambda d: d["mode"] == K["RRMO_JUMP"], "the jump", 20.0)
        p.wait_ticks(6)
        st = snd()
        log("the departure", st)
        if tag == "cga":
            check(st["last"] == SFX["jump"], "%s: the departure on the speaker: "
                  "SND's last effect %s, not the drive's whoosh"
                  % (tag, FXN.get(st["last"])))
        else:
            check(SONG.get(st["song"]) == "jump" and st["last"] == 0xFF,
                  "%s: the departure on the chip: the song %s, the last effect "
                  "%s (want jump, none)" % (tag, SONG.get(st["song"]),
                                            FXN.get(st["last"])))
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "the arrival", 60.0)
        M.until(m, lambda mm: snd()["nmode"] == N.NM_AREA, "the drop-out's end",
                guest=10.0, poll=0.05)
        st = snd()
        log("arrived", st)
        check(st["here"] == dest and SONG.get(st["song"]) in ("arrive", "system"),
              "%s: the arrival: here %d, song %s"
              % (tag, st["here"], SONG.get(st["song"])))
        press("KeyJ", "charge", "J at once: DRIVE CHARGING",
              extra=lambda s: s["charge"] > 0)
        # host: the deadline is guest= seconds; poll is only how often guest state is read
        M.until(m, lambda mm: snd()["charge"] == 0, "the drive to charge",
                guest=8.0, poll=0.1)
        press("KeyJ", "there", "J, charged: ALREADY THERE",
              extra=lambda s: s["sel"] == s["here"])
        m.key("KeyN", down=True, up=False)     # (the arrival put the overlay
        try:                                    # off: 17.6)
            M.until(m, lambda mm: snd()["flags"] & N.NVF_OVERLAY, "N: the "
                    "overlay on again", guest=6.0, poll=0.05)
        finally:
            m.key("KeyN", down=False, up=True)
        p.wait_ticks(3)
        tab_off(snd()["sel"])
        press("KeyJ", "spool", "N, Tab, J: the spool",
              extra=lambda s: s["nmode"] == N.NM_SPOOL)
        press("KeyJ", "spooldn", "J again: given up",
              extra=lambda s: s["nmode"] == N.NM_AREA)

        def jam(mm):
            seg = p.block()["segs"]["STATE"]
            mm.write((seg << 4) + K["RRST_NAV"] + nvb["JAM"], bytes([100]))
        M.heap_read(m, jam, "the jam counter")
        press("KeyJ", "jammed", "J, the jam counter poked")
        st = snd()
        check(st["cue"] == 0, "%s: the cue byte left at %d" % (tag, st["cue"]))


def guest():
    """rrsongguest's parity, its build/ reads pointed at the run's tree."""
    import rrsongguest as G
    with tempfile.TemporaryDirectory() as farm:
        # rrsongguest reads ROOT/build/<x> and ROOT/apps/...: a ROOT whose
        # build/ is the tree os88build.at answers for
        os.symlink(os.path.dirname(os.path.abspath(os88build.at("build/rrsnd.lst"))),
                   os.path.join(farm, "build"))
        os.symlink(os.path.join(ROOT, "apps"), os.path.join(farm, "apps"))
        G.ROOT = farm
        for machine, kind, songs in GUEST:
            G.FAILS[:] = []
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    rc = G.main(["parity", "-m", machine, "-s", ",".join(songs),
                                 "--secs", str(SECS)])
            except SystemExit as e:
                rc = e.code
            out = buf.getvalue()
            got = dict(re.findall(r"parity (\w+)\s+\w+: .*?, (EQUAL|\w+)$", out, re.M))
            check(rc == 0 and all(got.get(s) == "EQUAL" for s in songs)
                  and ("backend FM" in out) == (kind == "fm"),
                  "%s (%s): rrsongguest parity rc %s, songs %r:\n%s"
                  % (machine, kind, rc, got, out[-1500:]))
            for ln in out.split("\n"):
                if ln.startswith("rrsongguest: parity"):
                    print("regulussong: %s" % ln[len("rrsongguest: "):], flush=True)


def clock_guest():
    """rrsongguest's `clock` on each backend, build/ reads pointed at the
    run's tree"""
    import rrsongguest as G
    with tempfile.TemporaryDirectory() as farm:
        os.symlink(os.path.dirname(os.path.abspath(os88build.at("build/rrsnd.lst"))),
                   os.path.join(farm, "build"))
        os.symlink(os.path.join(ROOT, "apps"), os.path.join(farm, "apps"))
        G.ROOT = farm
        for machine, kind in CLOCK:
            G.FAILS[:] = []
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    rc = G.main(["clock", "-m", machine])
            except SystemExit as e:
                rc = e.code
            out = buf.getvalue()
            check(rc == 0 and re.search(r"parity system\s+\w+: .*EQUAL$", out, re.M)
                  and re.search(r"the old compare .* DIFFERS in \d+ services", out)
                  and "rrsongguest: door: " in out
                  and ("backend FM" in out) == (kind == "fm"),
                  "%s (%s): rrsongguest clock rc %s:\n%s" % (machine, kind, rc, out[-1500:]))
            for ln in out.split("\n"):
                if re.match(r"rrsongguest: (parity|clock|door)", ln):
                    print("regulussong: %s: %s" % (kind, ln[len("rrsongguest: "):]), flush=True)


def departure_guest():
    """rrsongguest's `departure` on the AdLib: a hail poked into SCENE at
    0 to 80 periods before the mailbox's JUMP - `jump` each time"""
    import rrsongguest as G
    with tempfile.TemporaryDirectory() as farm:
        os.symlink(os.path.dirname(os.path.abspath(os88build.at("build/rrsnd.lst"))),
                   os.path.join(farm, "build"))
        os.symlink(os.path.join(ROOT, "apps"), os.path.join(farm, "apps"))
        G.ROOT = farm
        G.FAILS[:] = []
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                rc = G.main(["departure", "-m", "os8088_5150_herc_sb_gla"])
        except SystemExit as e:
            rc = e.code
        out = buf.getvalue()
        n = len(re.findall(r"departure: a hail .*: jump at its start, jump 2 s on", out))
        check(rc == 0 and n == len(G.DEPART_AT),
              "rrsongguest departure rc %s, %d of %d offsets jump:\n%s"
              % (rc, n, len(G.DEPART_AT), out[-1500:]))
        for ln in out.split("\n"):
            if ln.startswith("rrsongguest: departure"):
                print("regulussong: %s" % ln[len("rrsongguest: "):], flush=True)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:]
    n = host()
    print("regulussong: rrsong check: %d songs, no finding; the red arm "
          "refused" % n, flush=True)
    runs = idle_host()
    print("regulussong: the long idle run, host: %d runs of ten minutes, every "
          "song and sting on both backends from three clocks, no finding; the "
          "red arm refused" % runs, flush=True)
    nr = departure_host()
    print("regulussong: the departure, host: a hail then the jump at 0-90 periods "
          "plays jump each time; the red arm holds hail at %d offsets" % nr, flush=True)
    nav_host()
    print("regulussong: NAV's tones, host: SND's NAV block is rrnav's, the "
          "cues its RF_*, %d tones keyed 300 ms at most, lane loops; the red "
          "arm refused" % len(NAVTONES), flush=True)
    if not only or "parity" in only:
        guest()
    if not only or "clock" in only:
        clock_guest()
    if not only or "departure" in only:
        departure_guest()
    import os88marty as M
    import os88ui
    import rrprobe
    for tag, machine in CUE_MACHINES:
        if only and tag not in only:
            continue
        try:
            cue_guest(tag, machine)
        except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
            check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulussong: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulussong: ok")


if __name__ == "__main__":
    main()
