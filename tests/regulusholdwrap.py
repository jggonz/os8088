#!/usr/bin/env python3
"""regulusholdwrap - Regulus Run's PICK-UP AND HOLD across EVERY 16-BIT
COUNTER'S TURN (the row `regulus-hold-wrap`; REGULUS-SPEC 19.10.9,
2026-12-16) on the emulated 5150's lone Hercules with its AdLib - the
owner's machine.

The owner's hard freeze (twice, each an hour and more into a session, each
on I just after a pick-up): nothing redraws, no key answers, the AdLib holds
ONE note. Regulus's music is serviced by the FOREGROUND (rr_sndpt; the rate
hook only counts periods), so the held note says the frame loop stopped, not
that IRQ0 did - and an hour into a session is two turns of the simulation's
tick word (36.4 Hz: 30 min) and one of a 32-bit PIT-count clock. This row
puts every counter the HOLD's way in reads just short of its turn - at 0FFFFh
and at 7FFFh (an unsigned and a signed compare's edge) - as CARGO TAKEN shows,
presses I, and asks that the game stays alive through the turn:

  * the kernel's [ticks] and [sch_subs] (fsx_wait's frame clock, the
    sleepers' wake), the spine's RRDB_TICKS and RRDB_FRAMES low words (every
    verb's DX and CX), rr_clk (rr_clock's periods, RRSV_LATCH's clock) and
    SND's own clock (sn_now);
  * then I: the HOLD opens, its frames run ON across every turn (RRDB_FRAMES
    and SND's SERVICE count both advance for two guest seconds: the frame
    loop and the music are alive), I closes it and the flight's frames run.

RED ARM (`python3 tests/regulusholdwrap.py red`): the spine's rr_hookon
cleared as I is pressed - the frame loop idles in FSX_WAIT for ever, the
freeze's own shape (music held, nothing drawn) - and the row must say so.

    python3 tests/regulusholdwrap.py [red]
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import os88build                                            # noqa: E402
import regulusflight as RF                                  # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusholdrace as H                                 # noqa: E402
import rrprobe                                              # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
MACHINE = "os8088_5150_herc_sb_gla"
FAILS = []
H.FAILS = FAILS
RG.FAILS = FAILS


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusholdwrap: FAIL: " + msg, flush=True)
    return cond


def lst_ref(lst, name):
    """The offset an instruction of build/<lst> addresses `name` at (nasm's
    listing prints a relocated operand as [lo hi]): a bss word's place."""
    pat = re.compile(r"^\s*\d+ [0-9A-F]{8} [0-9A-F]*\[([0-9A-F]{4})\][0-9A-F]*\s.*\[%s\]" % re.escape(name))
    for ln in open(os88build.at("build/" + lst), errors="replace"):
        mm = pat.match(ln)
        if mm:
            h = mm.group(1)
            return int(h[2:4] + h[0:2], 16)
    raise KeyError("%s in %s" % (name, lst))


def snd_ctl(m, p):
    seg = p.block()["slots"]["S"][0]
    hdr = bytes(m.read(seg << 4, 32))
    return seg, struct.unpack_from("<H", hdr, K["RRH_CTX"])[0] + K["RRC_SIZE"]


def alive(m, p, what, secs=2.0):
    """RRDB_FRAMES and SND's SERVICE count both move over `secs` guest
    seconds -> ok"""
    seg, ctl = snd_ctl(m, p)
    rd = lambda: (p.block()["frames"],                       # noqa: E731
                  struct.unpack_from("<H", bytes(m.read((seg << 4) + ctl + K["RRSNC_NSVC"], 2)))[0])
    f0, s0 = rd()
    try:
        M.until(m, lambda mm: False, "", guest=secs)
    except M.MartyError:
        pass
    f1, s1 = rd()
    return check(f1 - f0 >= 8 and (s1 - s0) & 0xFFFF >= 4,
                 "%s: frames %d -> %d, SND's services %d -> %d in %.1f guest s (want "
                 "the frame loop and the music running)" % (what, f0, f1, s0, s1, secs))


def counters(m, p):
    """(name, flat address, n short of the turn) of every counter poked"""
    sp = p.block()["spine"] << 4
    dbg = sp + K["RR_DBG_OFF"]
    sseg, _ = snd_ctl(m, p)
    return (("[ticks]", m.sym("ticks"), 20), ("[sch_subs]", m.sym("sch_subs"), 60),
            ("RRDB_TICKS", dbg + K["RRDB_TICKS"], 40), ("RRDB_FRAMES", dbg + K["RRDB_FRAMES"], 20),
            ("rr_clk", sp + lst_ref("regulus.lst", "rr_clk"), 50),
            ("sn_now", (sseg << 4) + lst_ref("rrsnd.lst", "sn_now"), 30))


def poke_all(m, p, edge, red):
    """every counter `edge - n` (n: a second or two short of the turn)"""
    cs = counters(m, p)
    m.pause()
    try:
        for _, a, n in cs:
            m.write(a, struct.pack("<H", (edge - n) & 0xFFFF))
        if red:
            m.write((p.block()["spine"] << 4) + lst_ref("regulus.lst", "rr_hookon"), b"\x00")
    finally:
        m.run()
    return cs


def crossed(m, cs, edge, what):
    """every counter past its turn (it ran on, not stood) -> ok"""
    ok = True
    for name, a, n in cs:
        v = struct.unpack("<H", bytes(m.read(a, 2)))[0]
        past = (v - edge) & 0xFFFF
        ok &= check(past < 0x4000, "%s: %s reads %04Xh - not past %04Xh (the turn never "
                    "came: the leg tested nothing)" % (what, name, v, edge & 0xFFFF))
    return ok


def leg(m, p, tag, edge, hold0, red):
    st = p.block()["segs"]["STATE"] << 4
    u0 = H.units(m, p, H.KC[0])
    done = H.SV.a_kill_field(0, 160, tage=200)
    m.pause()
    try:
        m.write(st + H.Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + H.Q["FS_thing"], H.rec_bytes(done) + H.rec_bytes(H.pod_rec(0, H.S.TF_IN)))
        m.write(st + K["RRST_NAV"] + H.S.nvb()["SEL"], b"\xff")
    finally:
        m.run()
    what = "%s, every counter short of %04Xh" % (tag, edge)
    try:
        M.until(m, lambda mm: b"CARGO TAKEN" in RG.note(mm, p), "CARGO TAKEN", guest=10.0,
                poll=0.002)
    except M.MartyError:
        return check(False, "%s: no CARGO TAKEN: note %r" % (what, RG.note(m, p)))
    cs = poke_all(m, p, edge, red)
    m.key("KeyI")
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the HOLD", 15.0)
    except (M.MartyError, rrprobe.ProbeError) as e:
        return check(False, "%s: I: %s (mode %d)" % (what, e, p.block()["mode"]))
    ok = alive(m, p, what + ", the HOLD open", 3.0)
    ok &= crossed(m, cs, edge, what)
    got = H.units(m, p, H.KC[0])
    ok &= check(got == u0 + H.KC[1], "%s: item %d x%d in the hold (want %d)" % (
        what, H.KC[0], got, u0 + H.KC[1]))
    if not ok:
        return False
    m.key("KeyI")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 15.0)
    ok &= alive(m, p, what + ", the flight again", 2.0)
    H.clear(m, p, hold0)
    return ok


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    red = "red" in sys.argv[1:]
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=MACHINE, quick=True,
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
        RG.nr_pages(m, p, "TITLE: NEW RUN")
        p.wait_ticks(2)
        m.key("Enter")
        if RG.fly_run(m, p, "herc", 0x2A17, None) is None:
            check(False, "the flight")
        else:
            p.wait_ticks(8)
            RG.calm(m, p, None)
            hold0 = RG.state_read(m, p, K["RRST_RUN"] + H.R.run3_at("run_hold"), 2 * H.R.CELLS)
            for edge in ((0x10000,) if red else (0x10000, 0x8000)):
                try:
                    leg(m, p, "herc", edge, hold0, red)
                except (M.MartyError, rrprobe.ProbeError) as e:
                    check(False, "edge %04Xh: %s" % (edge & 0xFFFF, e))
    if red:
        if FAILS:
            print("regulusholdwrap: RED ARM OK - the stopped frame loop is seen (%d)" % len(FAILS))
            return
        print("regulusholdwrap: RED ARM FAILED - a hook that counts nothing went unseen")
        sys.exit(1)
    if FAILS:
        print("regulusholdwrap: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusholdwrap: OK - the pick-up and the HOLD across every counter's turn, "
          "the frame loop and the music alive")


if __name__ == "__main__":
    main()
