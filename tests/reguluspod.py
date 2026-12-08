#!/usr/bin/env python3
"""reguluspod - Regulus Run's CARGO POD by keys (the row `regulus-pod`;
docs/REGULUS-SPEC.md 19.10, Wave H6, RR_ABI 73) on the emulated 5150's CGA,
its lone Hercules and the XT's VGA, the game on its own clock.

A NEW RUN (2A17, the WREN, the background's FOOD 4 and EFFECTS 1), the home
station LEFT; then:

  1. I, E, Y, I: the cursor's stack EJECTED (STN) - the loot record LIVE |
     POD | HERE of group 1, and at FLT's next tick the AREA'S POD: a TK_POD
     thing of tloot 1, model RRMDL_POD;
  1b. THE POD ON THE SCANNER (RR_ABI 95, 13.5.1): beside the home station
     the contact is the POD (it wins over the local object) - FLT's block
     NOTGT | FIELD | POD, RANGE the pod's trange; VID's caches on every page
     the TGT well 'POD', RNG its range, the scanner's dot in the pod's own
     style (bit 14 of its display key); after the pick-up (4) the contact
     is the station again and the dot the enemy-style one;
  2. the pod put 350 m AHEAD and the ship stopped (one paused write - the
     harness's, not the game's), no POI selected: FRAME draws it as object 0
     (RRMDL_POD), the glass shot;
  3. S: the console form's CARGO POD scan, its CARGO line '4 FOD  4T'
     (rrship.pod_lines); S again puts it away;
  4. the ship eased forward under the docking speed: SCR's PICK-UP - the
     note CARGO TAKEN, the stack back in the hold (rrship.pod_take), the
     record freed, the thing gone;
  5. RED: a second visit while the hold cannot take the stack (the hold
     filled by a poke) says HOLD FULL and leaves the pod.

The breach (19.5, H-S21) is reguluspod's second half (`breach`).

    python3 tests/reguluspod.py [cga|herc|vga ...]   (POD_SHOTS=DIR: the shots)
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusflight as RF                                  # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import reguluscockpit as RC                                 # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
MACHINES = (("cga", "os8088_5150_cga_gla"), ("herc", "os8088_5150_herc_gla"),
            ("vga", "os8088_xt_vga"))
CKP = {a[0]: a[2:] for a in RC.CONTACT}     # tag -> (adapter, VID's listing, pages)
FAILS = []
NK.FAILS = FAILS
RG.FAILS = FAILS


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("reguluspod: FAIL: " + msg, flush=True)
    return cond


def eqs():
    q = {}
    for ln in open(os88build.at("build/rrgen/rrsimeq.inc")):
        mm = re.match(r"^(\w+) equ (?:0x)?([0-9A-Fa-f]+)", ln)
        if mm:
            q[mm.group(1)] = int(mm.group(2), 16 if "0x" in ln else 10)
    return q


Q = eqs()


def shot(m, tag, name):
    d = os.environ.get("POD_SHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def rd(m, p, seg, off, n):
    return bytes(m.read((p.block()["segs"][seg] << 4) + off, n))


def things(m, p):
    b = rd(m, p, "STATE", Q["FS_thing"], Q["FTH_N"] * Q["FST_SIZE"])
    out = []
    for n in range(Q["FTH_N"]):
        t = b[n * Q["FST_SIZE"]:(n + 1) * Q["FST_SIZE"]]
        out.append(dict(kind=t[Q["FST_tkind"]], loot=t[Q["FST_tloot"]],
                        model=t[Q["FST_tmodel"]], flags=t[Q["FST_tflags"]],
                        range=struct.unpack_from("<H", t, Q["FST_trange"])[0]))
    return out


def run_part(m, p):
    return rd(m, p, "STATE", K["RRST_RUN"], R.RUN_SAVED)


def hold_of(run):
    hb = R.run3_at("run_hold")
    return [(run[hb + 2 * i], run[hb + 2 * i + 1]) for i in range(R.CELLS)]


def loot_of(run):
    lo = R.run3_at("run_loot")
    return [tuple(run[lo + 4 * k:lo + 4 * k + 4]) for k in range(R.LOOT_N)]


def pod_ahead(m, p, n, z):
    """The pod `n` put z hu ahead, the ship stopped, no POI selected - one
    paused write."""
    st = p.block()["segs"]["STATE"] << 4
    t = st + Q["FS_thing"] + n * Q["FST_SIZE"]
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(t + Q["FST_T"], bytes([0, 0, 0, 0, 0, 0]) + struct.pack("<i", z << 8)[:3])
        m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], b"\xff")
    finally:
        m.run()


def radar(m, p, tag, want_pod, ck):
    """THE CONTACT on the cockpit (13.5.1, RR_ABI 95): want_pod - the POD
    (flags NOTGT | FIELD | POD, RANGE a pod thing's trange, TGT 'POD', the
    dot's display key bit 14), else not the pod (the station, LOCAL)."""
    def ok(st, fl, rng, pg):
        if want_pod:
            return bool(fl & K["RRSIF_POD"]) and all(q["name"] == "POD     " and
                                                     q["dot"][1] & 0x4000 for q in pg)
        return not fl & K["RRSIF_POD"] and all(q["name"] != "POD     " and
                                               not q["dot"][1] & 0x4000 for q in pg)
    st, fl, rng, pg = RC.settle_read(ck, ok)
    pods = [t.trange for t in st.thing if t.tkind == S.TK_POD]
    if want_pod:
        check(ok(st, fl, rng, pg) and fl & K["RRSIF_NOTGT"] and fl & K["RRSIF_FIELD"]
              and pods and rng == pods[0],
              "%s: THE POD ON THE SCANNER: flags %02X (want NOTGT|FIELD|POD), RANGE %d "
              "(the pod's %r), TGT %r, RNG %r, the dot %r by page" % (
                  tag, fl, rng, pods, [q["name"] for q in pg], [q["rng"] for q in pg],
                  [q["dot"] for q in pg]))
    else:
        check(ok(st, fl, rng, pg) and fl & K["RRSIF_LOCAL"],
              "%s: the pod taken, the contact the station again: flags %02X (want LOCAL), "
              "TGT %r, the dot %r by page" % (tag, fl, [q["name"] for q in pg],
                                             [q["dot"] for q in pg]))
    return rng


def one(tag, machine):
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
        RG.nr_pages(m, p, "TITLE: NEW RUN")
        p.wait_ticks(2)
        m.key("Enter")
        if RG.fly_run(m, p, tag, 0x2A17, None) is None:
            return
        p.wait_ticks(8)
        run0 = run_part(m, p)
        h0 = hold_of(run0)
        check(h0[0] == (R.I_FOOD, 4), "%s: the run's hold starts %r (want FOOD 4 first)"
              % (tag, h0[:3]))
        # 1. the EJECT (STN), the pod born at FLT's next tick
        NK.key(p, "KeyI", "I: the inventory")
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the HOLD", 20.0)
        p.wait_ticks(6)
        NK.key(p, "KeyE", "E: eject the cursor's stack")
        p.wait_ticks(3)
        NK.key(p, "KeyY", "Y")
        p.wait_ticks(4)
        shot(m, tag, "1-ejected")
        NK.key(p, "KeyI", "I: close")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(6)
        run1 = run_part(m, p)
        lt = [r for r in loot_of(run1) if r[3] & R.LF_LIVE]
        th = things(m, p)
        pods = [n for n, t in enumerate(th) if t["kind"] == S.TK_POD]
        check(hold_of(run1)[0] == (0, 0) and lt and lt[0][1:3] == (R.I_FOOD, 4)
              and lt[0][3] == R.LF_LIVE | R.LF_POD | R.LF_HERE | 1 << R.LF_GSH,
              "%s: the eject: cell 0 %r, the loot %r" % (tag, hold_of(run1)[0], lt))
        if not check(len(pods) == 1 and th[pods[0]]["loot"] == 1
                     and th[pods[0]]["model"] == S.MDL_POD,
                     "%s: the area's pod: things %r" % (tag, th)):
            return
        n = pods[0]
        print("reguluspod: %s: ejected FOOD 4 - loot group 1, the pod thing %d born "
              "behind the ship" % (tag, n), flush=True)
        # 1b. the pod on the scanner, beside the home station
        ck = RC.Cockpit(m, p, *CKP[tag])
        rng = radar(m, p, tag, True, ck)
        shot(m, tag, "1b-pod-radar")
        print("reguluspod: %s: the pod on the scanner: POD, RNG %s, its own blip" % (
            tag, RC.km_text(rng)), flush=True)
        # 2. the pod in view
        pod_ahead(m, p, n, 700)
        p.wait_ticks(10)
        sc = rd(m, p, "SCENE", 0, 64)
        obj0 = sc[K["RRSC_OBJ"] + K["RRSO_MODEL"]]
        check(sc[K["RRSC_NOBJ"]] >= 1 and obj0 == K["RRMDL_POD"],
              "%s: FRAME's object 0 is model %d (want RRMDL_POD %d)" % (tag, obj0, K["RRMDL_POD"]))
        shot(m, tag, "2-pod-ahead")
        # 3. S: the pod's scan
        NK.key(p, "KeyS", "S: scan the pod")
        p.wait_ticks(8)
        txt = rd(m, p, "SCENE", K["RRSP"] + K["RRSP_TEXT"], 200)
        want = R.pod_lines(run1, 1, 0)
        check(txt.startswith(b"CARGO POD\0") and want[0].encode() in txt,
              "%s: S's scan: %r (want CARGO POD, %r)" % (tag, txt[:40], want))
        shot(m, tag, "3-pod-scan")
        NK.key(p, "KeyS", "S: put it away")
        p.wait_ticks(4)
        # 4. into it, under the docking speed: SCR's pick-up
        m.pause()
        try:
            m.write((p.block()["segs"]["STATE"] << 4) + Q["FS_pspeed"], struct.pack("<h", 900))
        finally:
            m.run()
        try:
            M.until(m, lambda mm: not any(t["kind"] == S.TK_POD for t in things(mm, p)),
                    "the pod taken", guest=30.0)
        except M.MartyError as e:
            check(False, "%s: %s - things %r, speed %d, note %r, the link POD/PICK/PSTAT %r"
                  % (tag, e.args[0][:40], things(m, p), struct.unpack(
                      "<h", rd(m, p, "STATE", Q["FS_pspeed"], 2))[0], RG.note(m, p),
                     rd(m, p, "SCENE", K["RRSL"] + K["RRSL_PSTAT"], 5)))
            shot(m, tag, "4-not-taken")
            return
        p.wait_ticks(3)
        run2 = run_part(m, p)
        note = RG.note(m, p)
        exp, how, _ = R.pod_take(run1, 1, 0)
        check(hold_of(run2) == hold_of(exp) and loot_of(run2) == loot_of(exp)
              and how == R.PK_TAKEN and b"CARGO TAKEN" in note,
              "%s: the pick-up: hold %r loot %r note %r (want %r)" % (
                  tag, hold_of(run2)[:6], [r for r in loot_of(run2) if r[3]], note,
                  hold_of(exp)[:6]))
        shot(m, tag, "4-taken")
        radar(m, p, tag, False, ck)
        print("reguluspod: %s: the pod scanned (%s) and taken: CARGO TAKEN, the hold "
              "rrship.pod_take's" % (tag, want[0]), flush=True)
        # 5. RED: the hold that cannot take it - HOLD FULL, the pod stays
        NK.key(p, "KeyI", "I: the inventory")
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the HOLD", 20.0)
        p.wait_ticks(6)
        NK.key(p, "KeyE", "E: eject the cursor's stack again")
        p.wait_ticks(3)
        NK.key(p, "KeyY", "Y")
        p.wait_ticks(4)
        NK.key(p, "KeyI", "I: close")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(6)
        run3 = run_part(m, p)
        h = hold_of(run3)
        mask = R.CLASSES[0]["mask"]
        full = bytearray()
        for i, (it, c) in enumerate(h):
            if mask >> i & 1 and not it:
                it, c = R.I_ORE, 10
            full += bytes([it, c])
        RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), full)
        pods = [n for n, t in enumerate(things(m, p)) if t["kind"] == S.TK_POD]
        if check(len(pods) == 1, "%s: the second eject's pod: %r" % (tag, things(m, p))):
            pod_ahead(m, p, pods[0], 300)
            p.wait_ticks(4)
            m.pause()
            try:
                m.write((p.block()["segs"]["STATE"] << 4) + Q["FS_pspeed"], struct.pack("<h", 900))
            finally:
                m.run()
            try:
                M.until(m, lambda mm: b"HOLD FULL" in RG.note(mm, p), "HOLD FULL", guest=20.0)
            except M.MartyError:
                pass
            shot(m, tag, "5-hold-full")
            th = things(m, p)
            check(b"HOLD FULL" in RG.note(m, p) and any(t["kind"] == S.TK_POD for t in th)
                  and loot_of(run_part(m, p)) == loot_of(run3),
                  "%s: a full hold: note %r, things %r (want HOLD FULL, the pod and its "
                  "record kept)" % (tag, RG.note(m, p), th))
            print("reguluspod: %s: a full hold says HOLD FULL and leaves the pod" % tag,
                  flush=True)
        if os.environ.get("POD_BREACH", "1") == "1":
            breach(m, p, tag)


def breach(m, p, tag):
    """THE BREACH (H-S21, REGULUS-SPEC 19.5, RR_ABI 75): the flight's hull
    put just under two thirds, then just under one third, of its maximum
    (a paused write): each time SCR loses ONE SECTION - the hold and the
    ship record become rrship.breach_run's, the note HULL BREACH, FLT's
    block re-derived (RRSL_PSTAT taken) - and the inventory draws the cell
    as DMG (the shots)."""
    hmax = struct.unpack("<H", rd(m, p, "STATE", Q["FS_pstat"] + Q["FSS_hull_max"], 2))[0]
    for k, t in enumerate(R.BREACH_AT):
        hull = ((hmax * t) >> 8) - 1
        run0 = run_part(m, p)
        m.pause()
        try:
            m.write((p.block()["segs"]["STATE"] << 4) + Q["FS_phull"], struct.pack("<H", hull))
        finally:
            m.run()
        try:
            M.until(m, lambda mm: run_part(mm, p) != run0
                    and rd(mm, p, "SCENE", K["RRSL"] + K["RRSL_PSTAT"], 1) == b"\0",
                    "the breach", guest=10.0)
        except M.MartyError as e:
            check(False, "%s: breach %d: %s" % (tag, k + 1, e.args[0][:60]))
            return
        p.wait_ticks(2)
        exp, lost = R.breach_run(run0, hull, hmax)
        got = run_part(m, p)
        sh = R.run3_at("run_ship")
        check(hold_of(got) == hold_of(exp) and got[sh + 18] == k + 1
              and got[sh + 20:sh + 24] == exp[sh + 20:sh + 24] and b"HULL BREACH" in RG.note(m, p),
              "%s: breach %d at hull %d/%d: hold %r brk %d hdmg %s note %r (want %r, lost %r)"
              % (tag, k + 1, hull, hmax, hold_of(got)[:11], got[sh + 18],
                 got[sh + 20:sh + 24].hex(), RG.note(m, p), hold_of(exp)[:11], lost))
        shot(m, tag, "6-breach%d" % (k + 1))
        NK.key(p, "KeyI", "I: the inventory, the breached section")
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the HOLD", 20.0)
        p.wait_ticks(8)
        shot(m, tag, "7-hold-breach%d" % (k + 1))
        NK.key(p, "KeyI", "I: close")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(4)
        print("reguluspod: %s: breach %d at hull %d of %d: lost %r, HULL BREACH" % (
            tag, k + 1, hull, hmax, lost), flush=True)


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    want = sys.argv[1:] or [t for t, _ in MACHINES]
    for tag, machine in MACHINES:
        if tag in want:
            one(tag, machine)
    if FAILS:
        print("reguluspod: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("reguluspod: OK")


if __name__ == "__main__":
    main()
