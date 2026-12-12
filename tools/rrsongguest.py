#!/usr/bin/env python3
"""rrsongguest.py - Regulus Run's music IN THE GUEST, against tools/rrsong.py's
Player (docs/REGULUS-SPEC.md 14.5, 14.6). A MEASUREMENT, not a suite row:
minutes a machine.

    python3 tools/rrsongguest.py parity  [-m MACHINE] [-s title,combat,...] [--secs S]
    python3 tools/rrsongguest.py modes   [-m MACHINE]
    python3 tools/rrsongguest.py cost    [-m MACHINE] [-s ...] [--secs S]
    python3 tools/rrsongguest.py all     [-m MACHINE]          # the three, one boot
    python3 tools/rrsongguest.py clock   [-m MACHINE] [-s system] [--secs S] [--before S]
    python3 tools/rrsongguest.py departure [-m MACHINE]

PARITY: the game at its SETUP screen (the title would start the attract
demo after 20 s, a fight with effects), the host's song request (RRSNC_REQ, 14.4)
first STOPS the title song, then Player is set to the module's own state -
SND's clock, the shadows of every channel's A0h, B0h, both levels and patch
(read out of its bss) - and each song is requested in turn. Two breakpoints
in SND's segment: SERVICE's entry (AX = the periods it covers) and the
batch's RRSV_OPLW (`..@sn_oplw`: CX pairs at DS:SI) - or, on the speaker,
`sp_tk` (BX = Hz, CX = kernel ticks). Every service the guest makes is made
again by Player with the same AX, and its register pairs (its tone calls)
must be the guest's, pair for pair, service for service. A sting is
requested as a sting and runs on into the song wanted after it (none here),
so its END is checked too.

CLOCK (`clock [-s system] [--secs 25] [--before 10]`): PARITY across the
turn of SND's 16-bit clock at 8000h - SND's clock (`sn_now`) set to --before
seconds short of it as the song is requested, Player set to the same - and
the RED ARM in the same pass: a Player deciding "still to come?" as the
module did before SN_DIFF (the due and NOW compared as signed numbers) must
DIFFER from the guest over that stretch, or the leg cannot see the defect
(REGULUS-SPEC 14.2, THE CLOCK). Then THE DOOR: Esc to the title, Esc out of
the game, Enter in again - the title song from its top, SND's clock from 0,
its order list moving and its writes coming.

DEPARTURE (`departure`): a HAIL poked into SCENE's RRSP_STING in SYSTEM, the
mailbox's JUMP 0, 4, 18, 40 and 80 periods later - the jump's song (nothing,
on the speaker) six periods in and 2 s on, never `hail` (REGULUS-SPEC 14.3,
the departure).

MODES: the mailbox's mode rows (RRMB_MODE) and RRSNC_SONG after each: SYSTEM
plays `system`, JUMP `jump`, JUMP -> SYSTEM the `arrive` sting and then
`system`, MAP and PANEL go on with `system` (no restart: the song's position
moves on), DOCK `station`; and a fight's result: the host holds the
simulation, writes FS_result and steps a tick - `victory`, `death`.

COST: DBG loaded (16.3) and each song requested at SETUP, alone; DBG's
totals over --secs guest seconds give SND's share of the machine (the
service point, PIT-timed), its cycles a frame, and the control block's
counters the register pairs and batches a second.

MACHINE: os8088_5150_herc_sb_gla (the AdLib) by default;
os8088_5150_herc_gla is the speaker alone (the host's RRSNCF_SPKMUS lets the
speaker play anywhere; SETUP has RRMF_SPKMUS anyway).
"""
import argparse
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import rrprobe                                              # noqa: E402
import rrsong                                               # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
MUSIC = [os.path.join(ROOT, "apps", "regulus", "music", f) for f in
         ("sfx.rrs", "title.rrs", "combat.rrs", "system.rrs", "jump.rrs",
          "station.rrs", "stings.rrs")]
HZ = 4772727.0
FAILS = []


def fail(msg):
    FAILS.append(msg)
    print("rrsongguest: FAIL %s" % msg, flush=True)


def lst_labels(path, names=("sn_service", "..@sn_oplw", "sp_tk", "..@sn_ret")):
    """{label: offset} off SND's listing: the label's line, then the first
    line after it that carries an address and bytes"""
    L = open(path, errors="replace").read().split("\n")
    out = {}
    for name in names:
        for i, l in enumerate(L):
            if re.search(r"(^|\s)%s:" % re.escape(name), l):
                for l2 in L[i:]:
                    mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                    if mm:
                        out[name] = int(mm.group(1), 16)
                        break
                break
        if name not in out:
            raise SystemExit("rrsongguest: no %s in %s" % (name, path))
    return out


def bss_map():
    """SND's bss: {name: offset past the image} off its SNV lines"""
    src = open(os.path.join(ROOT, "apps", "regulus", "rrsnd.asm")).read()
    env = {"SN_BUFN": 96, "NCH_MUS": 5, "NGROUP": 3}
    for n, v in re.findall(r"^(SN_BUFN|NCH_MUS|NGROUP)\s+equ\s+(\d+)", src, re.M):
        env[n] = int(v)
    out, at = {}, 0
    for name, expr in re.findall(r"^SNV (\w+), ([^;\n]+)", src, re.M):
        out[name] = at
        at += int(eval(expr.strip(), {"__builtins__": {}}, env))
    return out


def song_nums():
    inc = open(os.path.join(ROOT, "build", "rrgen", "rrsnd.inc")).read()
    return {n.lower(): int(v) for n, v in re.findall(r"^SONG_(\w+) equ (\d+)", inc, re.M)}


class Snd(object):
    """SND in the guest: its segment, its labels, its control block"""

    def __init__(self, m, p):
        self.m, self.p = m, p
        self.lab = lst_labels(os.path.join(ROOT, "build", "rrsnd.lst"))
        self.bss = bss_map()
        self.refresh()

    def refresh(self):
        seg, mid = self.p.block()["slots"]["S"]
        if not seg or mid != K["RRM_SND"]:
            raise SystemExit("rrsongguest: slot S holds module %d, not SND" % mid)
        self.seg = seg
        hdr = self.m.read(seg << 4, 16)
        self.image = struct.unpack_from("<H", hdr, K["RRH_IMAGE"])[0]
        self.ctl = struct.unpack_from("<H", hdr, K["RRH_CTX"])[0] + K["RRC_SIZE"]

    def rd(self, off, n):
        return bytes(self.m.read((self.seg << 4) + off, n))

    def var(self, name, n):
        return self.rd(self.image + self.bss[name], n)

    def ctlb(self, f, n=1):
        return self.rd(self.ctl + K[f], n)

    def poke_ctl(self, f, data):
        self.m.write((self.seg << 4) + self.ctl + K[f], bytes(data))

    def song(self):
        return self.ctlb("RRSNC_SONG")[0]


def enter(ui):
    """the game opened off B: and its door taken: the title"""
    m = ui.m
    ui.open_drive("B")
    ui.still()
    w = ui.open("REGULUS.O88")
    p = rrprobe.Probe(m, w)
    ui.still()
    ui.press("Enter", done=False)
    p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"] and d["frames"] > 0,
           "the door to the title", 40.0)
    p.wait_ticks(9)
    p.mode("SETUP")                 # (the title starts the attract demo, and
    p.wait_ticks(9)                 # its fight's effects, after 20 s)
    return p


def request(s, num, guest_ticks=4):
    """the host's song request, and a wait until SND took it"""
    s.m.pause()
    s.poke_ctl("RRSNC_REQ", [num])
    resume(s.m)
    t0 = time.time()
    while s.ctlb("RRSNC_REQ")[0] != 0xFF:
        if time.time() - t0 > 30:
            raise SystemExit("rrsongguest: SND never took the request %d" % num)
        time.sleep(0.05)
    s.p.wait_ticks(guest_ticks)


def player_from_guest(src, s, spk):
    """a Player in the module's state: stopped, its shadows the guest's"""
    pl = rrsong.Player(src, spk=spk)
    rb = lambda n, k: list(s.var(n, k))
    b0, a0, tlm, tlc, pat = (rb("ch_b0", 8), rb("ch_a0", 8), rb("ch_tlm", 8),
                             rb("ch_tlc", 8), rb("ch_pat", 8))
    pl.b0, pl.a0 = b0, a0
    pl.cpatch = [None if x == 0xFF else x for x in pat]
    # a level the module never wrote is 0 in its shadow (bss) - for Player,
    # whose `None` means "unknown", the same value
    pl.tlm, pl.tlc = tlm, tlc
    pl.now = struct.unpack("<H", s.var("sn_now", 2))[0]
    pl.wrote = bool(s.var("sn_wrote", 1)[0])
    mch = s.var("sp_mch", 1)[0]
    pl.sp_mch = None if mch == 0xFF else mch
    return pl


def resume(m):
    """the guest running again, whatever stopped it (a pause, a breakpoint):
    until the status says so"""
    for _ in range(50):
        m.run()
        if m.status().get("state") == "running":
            return
        time.sleep(0.02)
    raise SystemExit("rrsongguest: the guest will not resume")


def between_services(s):
    """the guest stopped at a SERVICE'S END (..@sn_ret), not wherever a pause
    lands: a pause inside a service clones SND's state half-updated into the
    Player (the speaker's channel read before the service that changes it
    finished - a first service then differs by an off call), and the rest of
    that service runs uncaptured"""
    m = s.m
    m.pause()
    m.breakpoints([{"type": "execseg", "seg": s.seg, "off": s.lab["..@sn_ret"]}])
    try:
        mark = m.go()
        if m.wait_stop(30.0, since=mark) is None:
            raise SystemExit("rrsongguest: no service's end in 30 s")
    finally:
        m.breakpoints([])


def capture(s, spk, on_service):
    """run the guest service by service: on_service(AX, the request byte it
    found, its pairs - or its tone calls) for each, until it answers True"""
    m = s.m
    lab = s.lab
    bps = [{"type": "execseg", "seg": s.seg, "off": lab["sn_service"]},
           {"type": "execseg", "seg": s.seg, "off": lab["sp_tk" if spk else "..@sn_oplw"]}]
    m.pause()
    m.breakpoints(bps)
    cur = None
    try:
        while True:
            mark = m.go()
            st = m.wait_stop(30.0, since=mark)
            if st is None:
                raise SystemExit("rrsongguest: no service in 30 s")
            r = m.regs()
            ip = r["ip"]
            if ip == lab["sn_service"]:
                if cur is not None and on_service(*cur):
                    return
                cur = (r["ax"], s.ctlb("RRSNC_REQ")[0], [])
            elif cur is not None:
                if spk:
                    cur[2].append((r["bx"], r["cx"]))
                else:
                    cx, si, ds = r["cx"], r["si"], r["ds"]
                    raw = bytes(m.read((ds << 4) + si, 2 * cx))
                    cur[2].extend((raw[i], raw[i + 1]) for i in range(0, 2 * cx, 2))
    finally:
        m.breakpoints([])
        resume(m)


def operands_later(pl):
    """a Player that decides "still to come?" as rrsnd.asm did before SN_DIFF:
    the due and NOW compared as signed numbers (JG / JLE after a bare SUB) -
    wrong while the two straddle 8000h (REGULUS-SPEC 14.2, THE CLOCK)"""
    s16 = lambda x: ((x & 0xFFFF) ^ 0x8000) - 0x8000
    pl.later = lambda due: s16(due) > s16(pl.now)
    return pl


def parity(src, s, spk, songs, secs, clock=None):
    nums = song_nums()
    names = {v: k for k, v in nums.items()}
    nloop = sum(1 for x in src.songs if x.loop != rrsong.LOOP_ONESHOT)
    if spk:
        s.m.pause()
        s.poke_ctl("RRSNC_FLAGS", [K["RRSNCF_SPKMUS"]])
        resume(s.m)
    request(s, 0xFE, 12)                        # the title song stopped
    for name in songs:
        song = [x for x in src.songs if x.name == name][0]
        oneshot = song.loop == rrsong.LOOP_ONESHOT
        ticks = rrsong.song_ticks(song)[0]
        target = int((secs or (ticks / rrsong.TICK_HZ + (1.5 if oneshot else 0))) * rrsong.TICK_HZ)
        between_services(s)
        if clock is not None:           # SND's clock set: the song starts at
            s.m.write((s.seg << 4) + s.image + s.bss["sn_now"],   # it
                      struct.pack("<H", clock & 0xFFFF))
        pl = player_from_guest(src, s, spk)
        old = operands_later(player_from_guest(src, s, spk)) if clock is not None else None
        s.poke_ctl("RRSNC_REQ", [nums[name]])
        st = dict(k=0, bad=0, pairs=0, per=0)
        fmt = (lambda x: "%d/%d" % x) if spk else (lambda x: "%02X=%02X" % x)

        def svc(n, req, out):
            kw = {}
            if req != 0xFF:
                kw["sting" if nums[name] >= nloop else "want"] = name
            pairs, tones, _ = pl.service(n, **kw)
            mine = tones if spk else pairs
            if old is not None:         # (the RED ARM: the old compare, the
                op, ot, _ = old.service(n, **kw)    # same services)
                if [tuple(x) for x in (ot if spk else op)] != [tuple(x) for x in out]:
                    st["old"] = st.get("old", 0) + 1
            st["k"] += 1
            st["per"] += n
            st["pairs"] += len(out)
            if [tuple(x) for x in mine] != [tuple(x) for x in out]:
                st["bad"] += 1
                if st["bad"] <= 3:
                    fail("%s %s: service %d (AX %d): guest %s | Player %s"
                         % (name, "spk" if spk else "fm", st["k"], n,
                            " ".join(fmt(x) for x in out) or "-",
                            " ".join(fmt(x) for x in mine) or "-"))
            return st["per"] >= target
        capture(s, spk, svc)
        print("rrsongguest: parity %-9s %s: %d services, %d periods (%.1f s), %d %s, %s%s"
              % (name, "spk" if spk else "fm", st["k"], st["per"], st["per"] / rrsong.TICK_HZ,
                 st["pairs"], "tone calls" if spk else "register pairs",
                 "EQUAL" if not st["bad"] else "%d services DIFFER" % st["bad"],
                 (", the sting over: song %s" % (pl.song.name if pl.song else "none")) if oneshot else ""),
              flush=True)
        if clock is not None:
            print("rrsongguest: clock %-9s %s: from %04Xh to %04Xh; the old compare "
                  "(operands, not the difference) %s" % (name, "spk" if spk else "fm",
                  clock & 0xFFFF, pl.now, "DIFFERS in %d services" % st["old"]
                  if st.get("old") else "plays the same"), flush=True)
            if not (clock & 0xFFFF) < 0x8000 <= pl.now:
                fail("%s: the stretch %04Xh-%04Xh does not cross 8000h"
                     % (name, clock & 0xFFFF, pl.now))
            if not st.get("old"):
                fail("%s: RED ARM - the old compare plays the same across 8000h, so "
                     "the leg cannot see the defect" % name)
        if oneshot and pl.song is not None:
            fail("%s: Player still plays %s after the sting" % (name, pl.song.name))
        if oneshot and s.song() != 0xFF:
            fail("%s: the guest's song is %d after the sting" % (name, s.song()))
        request(s, 0xFE, 6)
    return names


# rrsnd.asm's song header: the order list's word (10 until the size pass
# dropped the header's padding, REGULUS-SPEC 14.5) - read off the source
SNG_ORD = int(re.search(r"^SNG_ORD\s+equ\s+(\d+)", open(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "apps", "regulus", "rrsnd.asm")).read(),
    re.M).group(1))


def door(ui, s, spk):
    """THE DOOR (REGULUS-SPEC 7.4: SND is RESIDENT, its bss zeroed and its
    INIT run at every door): from SETUP out of the game to its window and in
    again - the title song from its top on SND's clock from 0, and playing
    (register pairs or tone calls, and its order list moving)"""
    m, p = s.m, s.p
    nums = song_nums()
    for name, what, want in (("Escape", "SETUP -> TITLE", lambda d: d["mode"] == K["RRMO_TITLE"]),
                             ("Escape", "out", lambda d: not d["bracket"])):
        M.key_taken(m, name, ui=False, tail=0.1, what=what)
        p.wait(want, what, 30.0)
    M.until(m, lambda mm: mm.read(mm.sym("fsx_task"), 1) == b"\xff",
            "the kernel to close the FSX bracket", guest=20.0)
    ui.still()
    m.key("Enter")
    p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"] and d["frames"] > 0,
           "the door again", 40.0)
    s.refresh()
    u = lambda n: struct.unpack("<H", s.var(n, 2))[0]
    cnt = lambda: struct.unpack("<H", s.ctlb("RRSNC_NCALL" if spk else "RRSNC_NPAIR", 2))[0]
    now0, c0 = u("sn_now"), cnt()
    p.wait_ticks(int(5 * rrsong.TICK_HZ), guest=30.0)
    hdr = u("sn_song")
    top = struct.unpack("<H", s.rd(hdr + SNG_ORD, 2))[0] if hdr else 0
    ent, c1 = u("sn_ord") - top, cnt()
    print("rrsongguest: door: song %d (title %d), SND's clock %d at the door's "
          "first look, order entry %d and %d %s 5 s on"
          % (s.song(), nums["title"], now0, ent, (c1 - c0) & 0xFFFF,
             "tone calls" if spk else "register pairs"), flush=True)
    if s.song() != nums["title"] or now0 > 10 * rrsong.TICK_HZ or ent < 2 or c1 == c0:
        fail("door: the title song after a door: song %d, clock %d, entry %d, %d new"
             % (s.song(), now0, ent, (c1 - c0) & 0xFFFF))


# THE DEPARTURE (REGULUS-SPEC 14.3): a NAV sting asked for (RRSP_STING) this
# many periods before the jump begins - 0: on the same look, so the request
# is still unread; then while its 1.8 s plays; then after it
DEPART_AT = (0, 4, 18, 40, 80)


def departure(src, s, spk):
    """a HAIL raised in SYSTEM at each of DEPART_AT before the mode turns to
    JUMP: the jump's own song must sound 6 periods into the jump, whatever
    the hail was doing - never `hail` - and then go on playing (on the
    speaker, whose JUMP row plays no music: nothing)"""
    m, p = s.m, s.p
    nums = song_nums()
    inv = {v: k for k, v in nums.items()}
    fsph = int(dict(re.findall(r"^(\w+) equ (\S+)", open(os.path.join(
        ROOT, "build", "rrgen", "rrsimeq.inc")).read(), re.M))["FS_phull"], 0)
    for before in DEPART_AT:                # its hull kept, so no death sting)
        p.mode("SYSTEM")
        s.refresh()
        p.wait_ticks(int(4 * rrsong.TICK_HZ), guest=30.0)   # (arrive, intercept over)
        sc = p.block()["segs"]["SCENE"]
        st = p.block()["segs"]["STATE"]
        m.pause()                       # (the mailbox's SYSTEM brings an
        m.write((st << 4) + fsph, struct.pack("<H", 0x7000))    # interception:
        m.write((sc << 4) + K["RRSP"] + K["RRSP_STING"], bytes([K["RRSTG_HAIL"]]))
        resume(m)
        if before:
            p.wait_ticks(before, guest=20.0)
        p.mode("JUMP")
        s.refresh()
        p.wait_ticks(6, guest=20.0)
        got = inv.get(s.song(), s.song())
        p.wait_ticks(int(2 * rrsong.TICK_HZ), guest=30.0)
        later = inv.get(s.song(), s.song())
        print("rrsongguest: departure: a hail %2d periods before the jump: %s at its "
              "start, %s 2 s on" % (before, got, later), flush=True)
        want = 0xFF if spk else "jump"
        if got != want or later != want:
            fail("departure: a hail %d periods before the jump: %s, then %s - want %s"
                 % (before, got, later, want))
    p.mode("SETUP")
    s.refresh()


def modes(src, s):
    nums = song_nums()
    inv = {v: k for k, v in nums.items()}
    p = s.p

    def song_is(want, what, guest=10.0):
        t0 = time.time()
        while time.time() - t0 < guest * 3:
            got = s.song()
            if got == nums.get(want, 0xFF):
                print("rrsongguest: modes %-34s -> %s" % (what, want), flush=True)
                return
            time.sleep(0.1)
        fail("%s: the song is %s, want %s" % (what, inv.get(s.song(), s.song()), want))

    for row, want in (("SYSTEM", "system"), ("JUMP", "jump")):
        p.mode(row)
        s.refresh()
        song_is(want, "mode %s" % row)
    p.mode("SYSTEM")
    s.refresh()
    song_is("arrive", "JUMP -> SYSTEM (the sting)")
    song_is("system", "...and after it")
    # NO RESTART: the order list's next entry (sn_ord) at the third bar or
    # later must not go back to the top across MAP, PANEL and SYSTEM
    def ordpos():
        hdr = struct.unpack("<H", s.var("sn_song", 2))[0]
        top = struct.unpack("<H", s.rd(hdr + SNG_ORD, 2))[0]
        return struct.unpack("<H", s.var("sn_ord", 2))[0] - top
    t0 = time.time()
    while ordpos() < 3 and time.time() - t0 < 60:
        time.sleep(0.2)
    for row in ("MAP", "PANEL", "SYSTEM"):
        at = ordpos()
        p.mode(row)
        s.refresh()
        song_is("system", "mode %s (no restart)" % row)
        if ordpos() < at:
            fail("mode %s: the system song went back to its top (entry %d, was %d)"
                 % (row, ordpos(), at))
        else:
            print("rrsongguest: modes   the order list at entry %d, was %d" % (ordpos(), at))
    p.mode("DOCK")
    s.refresh()
    song_is("station", "mode DOCK")
    p.mode("SYSTEM")
    s.refresh()
    # a fight's result: the host holds the simulation, writes FS_result, steps
    eq = dict(re.findall(r"^(\w+) equ (\S+)", open(os.path.join(ROOT, "build", "rrgen",
                                                                   "rrsimeq.inc")).read(), re.M))
    fsres = int(eq["FS_result"], 0)
    p.mode("FLIGHT")
    s.refresh()
    song_is("combat", "mode FLIGHT")
    for res, want in ((int(eq["FRES_WON"], 0), "victory"), (int(eq["FRES_LOST"], 0), "death")):
        p.command("host", 1)
        st = p.block()["segs"]["STATE"]
        for r in (0, res):              # a live tick first: the result's
            s.m.pause()                 # sting is heard on the tick it
            s.m.write((st << 4) + fsres, bytes([r]))   # APPEARS (14.3)
            resume(s.m)
            p.command("step", 0, 1)
            f0 = p.block()["frames"]    # SND's services see that tick (the
            p.wait(lambda d: d["frames"] - f0 >= 8, "8 frames", 30.0)  # host
                                        # holds the clock: frames, not ticks)
        song_is(want, "the fight's result %d" % res)
        p.command("host", 0)
        p.mode("SETUP")
        s.refresh()
        p.mode("FLIGHT")
        s.refresh()
    p.mode("SETUP")
    s.refresh()


def cost(src, s, songs, secs):
    nums = song_nums()
    p = s.p
    p.command("load", K["RRM_DBG"])
    p.wait_ticks(80)
    dseg = p.block()["slots"]["X1"][0]
    dimg = struct.unpack_from("<H", bytes(s.m.read(dseg << 4, 16)), K["RRH_IMAGE"])[0]

    def totals():
        def rd(mm):
            raw = bytes(mm.read((dseg << 4) + dimg, 44))
            ctl = bytes(mm.read((s.seg << 4) + s.ctl, K["RRSNC_SIZE"]))
            return raw, ctl
        raw, ctl = M.heap_read(s.m, rd, "DBG's totals")
        acc = struct.unpack_from("<8I", raw, 0) + struct.unpack_from("<I", raw, 32)
        nf, nt = struct.unpack_from("<II", raw, 36)     # (the ninth: DBG's own)
        npair, ncall = struct.unpack_from("<HH", ctl, K["RRSNC_NPAIR"])
        nsvc = struct.unpack_from("<H", ctl, K["RRSNC_NSVC"])[0]
        return acc, nf, nt, npair, ncall, nsvc
    rows = []
    for name in songs:
        request(s, nums[name] if name != "none" else 0xFE, 40)
        a0, f0, t0, p0, c0, s0 = totals()
        p.wait_ticks(int(secs * rrsong.TICK_HZ), guest=secs * 4 + 60)
        a1, f1, t1, p1, c1, s1 = totals()
        d = [y - x for x, y in zip(a0, a1)]
        wall = sum(d)                   # every category and DBG's own: the machine
        frames = f1 - f0
        gsecs = wall * 4 / HZ if wall else 0
        sndc = d[6] * 4
        rows.append(name)
        print("rrsongguest: cost %-9s SND %6.3f%% of the machine, %6.0f cycles/s, %5.0f a frame "
              "(%d frames, %.1f fps); %4.1f pairs/s, %4.1f calls/s, %4.1f services/s"
              % (name, 100.0 * d[6] / wall if wall else 0, sndc / gsecs if gsecs else 0,
                 sndc / frames if frames else 0, frames, frames / gsecs if gsecs else 0,
                 ((p1 - p0) & 0xFFFF) / gsecs, ((c1 - c0) & 0xFFFF) / gsecs,
                 ((s1 - s0) & 0xFFFF) / gsecs), flush=True)
    request(s, 0xFE, 4)
    p.command("unload", 5)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("parity", "modes", "cost", "all", "clock",
                                       "departure"))
    ap.add_argument("-m", "--machine", default="os8088_5150_herc_sb_gla")
    ap.add_argument("-s", "--songs", default="")
    ap.add_argument("--secs", type=float, default=0.0)
    ap.add_argument("--before", type=float, default=10.0,
                    help="clock: the song starts this many seconds before 8000h")
    a = ap.parse_args(argv)
    src = rrsong.Source()
    for f in MUSIC:
        src.load(f)
    src.check()
    songs = [x.name for x in src.ordered_songs()]
    if a.songs:
        songs = a.songs.split(",")
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=a.machine, quick=True,
                     verbose=False) as ui:
        m, p = ui.m, enter(ui)
        s = Snd(m, p)
        spk = s.ctlb("RRSNC_BE")[0] == K["RRSNB_SPK"]
        print("rrsongguest: %s, backend %s, SND at %04X (image %d, control block +%d)"
              % (a.machine, "speaker" if spk else "FM", s.seg, s.image, s.ctl), flush=True)
        if a.what in ("parity", "all"):
            parity(src, s, spk, songs, a.secs)
        if a.what == "clock":
            parity(src, s, spk, a.songs.split(",") if a.songs else ["system"],
                   a.secs or 25.0, clock=0x8000 - int(a.before * rrsong.TICK_HZ))
            door(ui, s, spk)
        if a.what == "departure":
            departure(src, s, spk)
        if a.what in ("modes", "all") and not spk:
            modes(src, s)
        if a.what in ("cost", "all"):
            s.refresh()
            cost(src, s, ["none"] + [x for x in songs
                                     if x in ("title", "combat", "system", "jump", "lane", "station")],
                 a.secs or 20.0)
    print("rrsongguest: %s" % ("OK" if not FAILS else "%d FAILURES" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
