#!/usr/bin/env python3
"""regulusroute - Regulus Run's POWER ROUTING by keys, on the glass, and
recorded (docs/REGULUS-SPEC.md 19.2, 19.8, 19.12; REGULUS-SHIPS-PLAN H-S14).

For each adapter - the 5150's CGA, the 5150's lone Hercules (VID's two
pages) and the XT's VGA (mode 0Dh, two pages) - boot, open B:/REGULUS.O88,
and from then on only keys, the game on its own clock:

  1. Enter, Down, Enter, Enter: the door, QUICK SKIRMISH's SETUP, a Skirmish (SETUP's default:
     a CORSAIR in THE REGULUS SYSTEM - a SYSTEM flight since GENVER 9,
     REGULUS-SPEC 18.26.5, where it was a FLIGHT against a gunship); the
     routing is BALANCED (FS_proute 0, RRSX_ROUTE 0);
  2. Z (P until REGULUS-SPEC 19.12.2) four times, each waited for in the GUEST's state: the routing walks
     the HUD's NEXT, BAL -> WPN -> SHD -> BAL -> WPN (a press is two steps of
     proute since 2026-12-16; it walked BAL -> SHD -> WPN, the HUD's PREVIOUS) (FLT took the link's press at a tick's
     end, RRSL_ROUTE back to 0), the NOTE says POWER TO SHIELDS / WEAPONS /
     BALANCED, and RRSX_ROUTE follows it;
  3. THE HUD FIELD (TS_ROUTE, rrpanel.py's place for this adapter): after
     each press, SIX consecutive rendered frames (so both pages where VID
     flips two) show the same cells; the three routings' cells differ from
     each other and are not blank, and BAL's after the round trip are BAL's
     before it - the field is drawn on every page and only redrawn when the
     routing moves;
  4. F9: FLIGHT00.RRC off B: replays (rrnav.play_system: rrsim with NAV,
     the record the file carries) to its final
     CRC, and its stream holds the four EVT_ROUTE events with the routings
     2, 1, 0, 2 - a recording carries the player's choice.

RED (break it on purpose): a FLT that ignores RRSL_ROUTE fails 2; a VID
without the TS_ROUTE branch draws the WARN field's text there (blank) and
fails 3; a ring without EVT_ROUTE fails 4's replay at its next checkpoint.
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusflight as RF                                  # noqa: E402
import rrpanel                                              # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
MACHINES = (("cga", "os8088_5150_cga_gla", "cga", 320, 200),
            ("herc", "os8088_5150_herc_gla", "herc", 720, 348),
            ("vga", "os8088_xt_vga", "p16", 320, 200))
NOTES = ("POWER BALANCED", "POWER TO SHIELDS", "POWER TO WEAPONS")
PRESSES = 4
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusroute: FAIL %s" % msg, flush=True)
    return cond


def field(adapter):
    """TS_ROUTE's instrument (x, y, cells) in the adapter's screen pixels."""
    _c, inst, _l = rrpanel.build(adapter)
    i = next(i for i in inst if i["type"] in (rrpanel.IT_TEXT, rrpanel.IT_STEXT)
             and i["src"] == rrpanel.TS_ROUTE)
    return i["x"], i["y"], rrpanel.TEXTLEN[rrpanel.TS_ROUTE]


def crop(fb, sw, sh, x, y, n):
    w, h, data = fb
    sx, sy = w // sw, h // sh
    out = bytearray()
    for r in range(8 * sy):
        a = ((y * sy + r) * w + x * sx) * 3
        out += data[a:a + n * 8 * sx * 3]
    return bytes(out)


def route_now(m, p):
    def rd(mm):
        d = p.block()
        st = bytes(mm.read(d["segs"]["STATE"] << 4, S.STATE_SIZE))
        sc = bytes(mm.read((d["segs"]["SCENE"] << 4) + K["RRSX"], K["RRSX_SIZE"]))
        lk = bytes(mm.read((d["segs"]["SCENE"] << 4) + K["RRSL"] + K["RRSL_ROUTE"], 1))
        nt = bytes(mm.read((d["segs"]["SCENE"] << 4) + K["RRSI"] + K["RRSI_NOTET"],
                           K["RRSI_NOTEN"]))
        return st[S.offs_of("proute")], sc[K["RRSX_ROUTE"]], lk[0], \
            nt.split(b"\0")[0].decode("ascii", "replace").strip()
    return M.heap_read(m, rd, "the routing")


def frames(m, n):
    """n consecutive rendered frames (the guest stopped between them)."""
    out = []
    for _ in range(n):
        # host: a capture cadence - the guest stepped to each completed frame to photograph it, nothing waits on it
        m.advance(frames=1)
        out.append(m.fbuf())
    m.run()
    return out


def key(p, name, what):
    M.key_taken(p.m, name, ui=False, tail=0.1, what="Regulus to take %s (%s)"
                % (name, what))


def one(tag, machine, adapter, sw, sh):
    fx, fy, fn = field(adapter)
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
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
        key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        import regulusnavkeys as NK     # (SETUP's Enter is a skirmish, 18.26.5:
        NK.station_flight(m, p)         # the station flight poked)
        p.wait_ticks(40)
        # the flight starts beside LASTPORT, and the station's HAIL is raised
        # NVP_HDELAY after (17.21: 'LASTPORT C:ANSWER' on the message line) -
        # a line that would replace a press's NOTE if it landed between the
        # press and the read (it did: Z 2 on CGA and Hercules, 2026-12-09). So
        # the hail is let RAISE first; a press's note then stands over it
        scene = p.block()["segs"]["SCENE"]

        def hail_settled(mm):
            hl = bytes(mm.read((scene << 4) + K["RRSL"] + K["RRSL_HK"], 3))
            return hl[0] == 0 or hl[2] != 0
        M.until(m, hail_settled, "the station's hail raised", guest=30.0)
        p.wait_ticks(4)
        r0 = route_now(m, p)
        check(r0[:3] == (0, 0, 0), "%s: a fresh Skirmish's routing %r, not BAL" % (tag, r0))
        crops = [frames(m, 6)]
        want = [0]
        lag = []
        for k in range(1, PRESSES + 1):
            kk = (2 * k) % 3            # a press is TWO steps since 2026-12-16
            key(p, rrprobe.keyname(K["RRKY_ROUTE"]), "Z: the routing (P until REGULUS-SPEC 19.12.2)")
            box = {}

            def took(mm, k=k):
                box["r"] = route_now(mm, p)
                return box["r"][0] == (2 * k) % 3 and box["r"][2] == 0
            try:
                M.until(m, took, "FLT to take P %d" % k, guest=5.0)
            except M.MartyError:
                pass
            r = box.get("r") or route_now(m, p)
            check(r[0] == kk and r[2] == 0 and r[3] == NOTES[kk],
                  "%s: Z %d: routing %d (want %d), the link %d, the NOTE %r"
                  % (tag, k, r[0], kk, r[2], r[3]))
            r = route_now(m, p)
            check(r[1] == kk or r[1] == (2 * (k - 1)) % 3, "%s: P %d: RRSX_ROUTE %d"
                  % (tag, k, r[1]))
            # VID looks at one instrument a pass (13.3's round robin): the
            # field changes within a lap of them - waited for, frame by frame
            prev = crop(crops[-1][0], sw, sh, fx, fy, fn)
            for n in range(300):
                f = frames(m, 1)[0]
                if crop(f, sw, sh, fx, fy, fn) != prev:
                    break
            lag.append(n + 1)
            crops.append(frames(m, 6))
            want.append(kk)
            RF.shot(m, tag, "route-%d" % k)
        cells = []
        for k, fs in enumerate(crops):
            cs = [crop(f, sw, sh, fx, fy, fn) for f in fs]
            check(len(set(cs)) == 1, "%s: routing %s: the field differs across "
                  "six frames (%d versions) - a page without it, or a flicker"
                  % (tag, S.ROUTE_NAMES[want[k]], len(set(cs))))
            check(len(set(cs[0][i:i + 3] for i in range(0, len(cs[0]), 3))) > 1,
                  "%s: routing %s: the field is blank" % (tag, S.ROUTE_NAMES[want[k]]))
            cells.append(cs[0])
        check(len({cells[0], cells[1], cells[2]}) == 3 and cells[3] == cells[0]
              and cells[4] == cells[1], "%s: the field's cells do not follow the "
              "routing (BAL SHD WPN BAL SHD: %s)" % (
                  tag, [cells.index(c) for c in cells]))
        # F9: the flight with its four presses, replayed
        key(p, "F9", "F9: save")
        p.wait_ticks(120)
        d = p.block()
        check(d["err"] == 0, "%s: F9: RRE %d" % (tag, d["err"]))
        with tempfile.TemporaryDirectory() as td:
            img, rrc = os.path.join(td, "b.img"), os.path.join(td, "f.rrc")
            m.pause()
            try:
                m.flush(1, path=img)
            finally:
                m.run()
            r = subprocess.run(["mcopy", "-o", "-i", img, "::FLIGHT00.RRC", rrc],
                               env=dict(os.environ, MTOOLS_SKIP_CHECK="1"),
                               capture_output=True, text=True)
            if not check(r.returncode == 0, "%s: F9 wrote no FLIGHT00.RRC (%s)"
                         % (tag, r.stderr.strip())):
                return
            data = open(rrc, "rb").read()
        evs = []
        ok, msg, _ = N.play_system(data, events=evs)
        got = [e[2][0] for e in evs if e[1] == S.EVT_ROUTE]
        check(ok and got == [2, 1, 0, 2], "%s: F9's flight: %s, EVT_ROUTE %r "
              "(want [2, 1, 0, 2])" % (tag, msg, got))
        print("regulusroute: %s: P x%d walked BAL SHD WPN BAL SHD in the block, "
              "RRSX and the NOTE; the field at (%d, %d) on every frame, redrawn "
              "%r frames after each press; F9 replays: %s" % (tag, PRESSES, fx, fy,
                                                             lag, msg), flush=True)


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in MACHINES]
    for tag, machine, adapter, sw, sh in MACHINES:
        if tag in only:
            try:
                one(tag, machine, adapter, sw, sh)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusroute: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusroute: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
