#!/usr/bin/env python3
"""regulusfevt - Regulus Run's OUT OF SUBSPACE FUEL EVENTS (the fuel wave
F2; REGULUS-SPEC 17.8.2) on the emulated 5150 with CGA, a lone Hercules and
an XT's VGA, each played end to end in a real run from NEW RUN 0005 (typed
on the seed page, debug mode). A J on an EMPTY subspace tank starts and runs
dry on its first tick: the roll is made there, on NAV's draw. Each leg
pokes THE ROLL's odds (nv_fdrift in NAV's image: DRIFT by density, the GAS
CLOUD's, the TANKER's - regulusfuel.roll_force) so it reaches the event it
is about whatever the draw; the odds themselves are rrship.FUEL's and
t_regulus_navmod holds the guest's roll equal to rrnav's:

  1. THE GAS CLOUD (RR_SIMVER 53): a drop-out in open space (here 0FFh),
     fstate GAS, the tank 0, and the talk GAS opened at once (mode HOLD, the
     talk block's node rrtalk.START("GAS")); Enter through its two pages
     takes THANK THE GAS - the outcome FILL, back in SYSTEM, the tank FULL,
     fstate none;
  2. DISTRESS -> THE TANKER: the tank poked to HALF the jump's cost, so the
     jump starts and runs for a while: the note SUB FUEL TOO LOW still on
     the line 20 ticks into JUMP (a timed note the mode change cut off is
     said again - RR_SIMVER 52's tree; it was 0.3 s on VGA), then a drop-out
     in open space (here 0FFh) with SUB FUEL EMPTY on the line in the AREA
     (it was never seen), then the offer ENTER:LIGHT BEACON; Enter lights it (BEACON
     LIT, fstate TANKER); ten seconds on THE TANKER ARRIVES (the local
     object K_TANKER, the freighter prop); near it (the object poked 300 hu
     ahead) the offer ENTER:DOCK TANKER and Enter's DOCK opens STN on THE
     TANKER (RRSL_STN 0FFh): its subspace unit 3x the station's, REFUEL
     fills the record's tank and takes 3x the credits; Esc LEAVEs - no
     launch, the ship still in open space, NAV's tank the record's;
  3. DISTRESS -> THE PIRATE: the beacon lit with the tanker's odds 0 - the
     pirate's spawn (SF_ENEMY, fstate PIRATE); pinned at hull 1 and killed
     by the player's fire: a FUEL POD stands (19.10.7, RR_SIMVER 52: a thing
     TK_POD of tloot LOOT_FUEL, 10-20 units in tseed), the tank still 0,
     fstate none; the encounter over, A FULL TANK first (poked): the ship
     put inside the pod - SUB TANK FULL, the pod still there, the tank
     unchanged; out and the tank 0 again, inside it - FUEL RECOVERED, the
     tank exactly the pod's units, the pod gone;
  4. DRIFT -> ADRIFT: the drop-out, the note LOST IN SUBSPACE on the line
     (the beat), fstate ADRIFT and NVF_STRAND; SHL ends
     the run - RESULT, the head ADRIFT, the first line LOST IN SUBSPACE
     (rrgal.result_lines(adrift=True)), the slot written ADRIFT (7) as
     rrship.run_end(SS_ADRIFT) writes it.

RFSHOTS=dir keeps the glass of every event. RFRED is the red arm, by name
(a comma list): `roll` - NAV's nv_sdry made `ret` in the guest (no roll:
the jump flies on dry) - GAS and every tanker check FAIL and the guest then
stops, so the pirate and DRIFT legs are never reached; `zombie` - SF_ENEMY written
back over the pirate's dissolve (the torn write a LIVE re-pin made, the
soak of 2026-12-13): "the encounter over" FAILS; `pod` - FLT's
fl_plink blind to LOOT_FUEL (the pod taken as cargo): the take's tank check
FAILS; `note` - NAV's nv_note says no cut-off note again: SUB FUEL TOO LOW
and SUB FUEL EMPTY FAIL.

    python3 tests/regulusfevt.py [--only cga|herc|vga]
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusdock as RD                                    # noqa: E402
import regulusfuel as RFU                                   # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
import rrtalk as TK                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
FAILS = []
RFU.FAILS = FAILS
GSEED = RFU.GSEED
NVO = S.nvb()


def check(cond, msg):
    print(("regulusfevt:   ok   " if cond else "regulusfevt: FAIL ") + msg, flush=True)
    if not cond:
        FAILS.append(msg)
    return cond


def shot(m, tag, name):
    RG.RF.shot(m, tag, name)


def stl(p):
    return p.block()["segs"]["STATE"] << 4


def note_wait(m, p, text, what, guest=20.0):
    """The message line's text holding `text` (a note or an offer) -> it was"""
    try:
        M.until(m, lambda mm: text in RG.note(mm, p), what, guest=guest)
    except M.MartyError:
        pass
    return text in RG.note(m, p)


def hold_until(m, p, name, pred, what, guest=10.0):
    """A HELD key (NAV takes a rising edge once a tick: a tap can fall
    between two samples) until pred(m) holds, then released -> it held.

    HELD ON THE GUEST'S CLOCK: pressed on the paused machine, stepped a tick
    at a time until pred holds, released before it runs on. Held while the
    host polled, the key stayed down for however long the host took to see
    the state change, and the beacon's leg read PIRATE about one run in five
    with the tanker's odds at 255 (the soak of 2026-12-20, and alone); held
    for exactly as many ticks as the roll takes, twenty runs in twenty read
    TANKER."""
    del what
    step = int(M.GUEST_HZ / 18.2065)
    m.pause()
    m.key(name, down=True, up=False)
    ok = False
    try:
        for _ in range(int(guest * 18.2065) + 1):
            m.advance(cycles=step)
            if pred(m):
                ok = True
                break
    finally:
        m.key(name, down=False, up=True)
        m.run()
    p.wait_ticks(3)
    return ok


def dry_jump(m, p, tag, sy, what, half=False):
    """The subspace tank poked EMPTY (`half`: half the jump's cost, so it
    runs dry part of the way), the map's J to the farthest place from where
    the ship is -> the POI chosen. Empty, the jump's first tick is dry."""
    nv = NK.nav_now(m, p)
    pois = sy["pois"]
    if nv.here != 0xFF:
        P = N.ppos(pois[nv.here])
    else:
        P = nv.P
    far = max((i for i in range(len(pois)) if i != nv.here),
              key=lambda i: N.stop_point(sy, P, i)[1])
    RFU.nv_poke(m, p, "SFUEL", R.sub_cost(N.stop_point(sy, P, far)[1]) // 2 if half else 0)
    RFU.map_jump_go(m, p, tag, sy, far)
    return far


def lst_line(lst, pat):
    """The offset of the first listing line whose source matches pat"""
    import re
    for ln in open(os.path.join(ROOT, lst)):
        mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", ln)
        if mm and re.search(pat, ln):
            return int(mm.group(1), 16)
    raise SystemExit("regulusfevt: %r is not in %s" % (pat, lst))


def red_arm(m, p, arms):
    """RFRED: `roll` nv_sdry's first byte `ret` (NAV, M2); `pod` fl_plink's
    LOOT_FUEL compare made against 0 (FLT, W1); `note` nv_note's re-say
    test `cmp ax, 0020h` made against 0 (NAV); `zombie` (applied after the
    kill, not here) SF_ENEMY put back on the despawned pirate"""
    pokes = []
    nav = p.block()["slots"]["M2"][0] << 4
    if "roll" in arms:
        pokes.append((nav + RG.label_off("build/rrnav.lst", "nv_sdry"), b"\xc3"))
    if "note" in arms:
        pokes.append((nav + lst_line("build/rrnav.lst", r"cmp ax, 0020h.*SUB FUEL TOO LOW") + 2,
                      b"\x00"))
    if "pod" in arms:
        flt = p.block()["slots"]["W1"][0] << 4
        pokes.append((flt + lst_line("build/rrflt.lst", r"FST_tloot\], FLOOT_FUEL") + 3,
                      b"\x00"))
    m.pause()
    try:
        for a, b in pokes:
            m.write(a, b)
    finally:
        m.run()


def things(m, p):
    """FLT's area things -> [(tkind, tloot, tseed, T bytes)]"""
    raw = bytes(m.read(stl(p) + S.offs_of("thing"), S.TH_N * 20))
    return [(raw[i * 20], raw[i * 20 + 16], struct.unpack_from("<H", raw, i * 20 + 4)[0],
             raw[i * 20 + 6:i * 20 + 15]) for i in range(S.TH_N)]


def fuel_pod(m, p):
    """-> the index of the standing FUEL POD, or None"""
    for i, t in enumerate(things(m, p)):
        if t[0] == S.TK_POD and t[1] == S.LOOT_FUEL:
            return i
    return None


def put_in_pod(m, p, i, away=False):
    """The ship put inside thing i (its T, the player's frame, 0) and still -
    or `away`, 4000 hu off it - then FLT's phase 0 to see it"""
    a = stl(p) + S.offs_of("thing") + i * 20 + 6

    def w(mm):
        mm.write(a, bytes(9) if not away else bytes(7) + struct.pack("<h", 4000))
        mm.write(stl(p) + S.offs_of("pspeed"), b"\0\0")
    M.heap_read(m, w, "the ship at the pod")
    p.wait_ticks(8)


def one(tag, machine):
    SP, SH = RG._maps()
    nf = len(FAILS)
    g = G.galaxy(GSEED)
    home = g["home"]
    sy = G.generate(G.node_context(g, home))
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RFU.new_run_typed(m, p, SH, tag):
            return
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        RG.intro_past(m, p)
        RD.leave(m, p, tag, "the docked start")
        p.wait_ticks(20)
        RG.calm(m, p, sy)
        p.wait_ticks(4)
        if os.environ.get("RFRED"):
            red_arm(m, p, os.environ["RFRED"].split(","))
        tier = RG.state_read(m, p, K["RRST_SYS"] + 13, 1)[0]
        # 1. THE GAS CLOUD (RR_SIMVER 53): a drop-out and its talk
        RFU.roll_force(m, p, drift=0, gas=255)
        dry_jump(m, p, tag, sy, "the GAS CLOUD")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the GAS talk", 40.0)
        except M.MartyError:
            pass
        p.wait_ticks(30)
        nv = NK.nav_now(m, p)
        node = RG.state_read(m, p, K["RRST_TALK"] + K["RRTB_NODE"], 1)[0]
        check(p.block()["mode"] == K["RRMO_HOLD"] and node == TK.START("GAS")
              and nv.here == 0xFF and nv.fstate == N.FE_GAS and nv.sfuel == 0,
              "%s: GAS CLOUD: mode %d, the talk's node %d, here %d, fstate %d, the tank %d "
              "(want HOLD, GAS's %d, open space 0FFh, GAS, 0)"
              % (tag, p.block()["mode"], node, nv.here, nv.fstate, nv.sfuel, TK.START("GAS")))
        shot(m, tag, "e1-gas-talk")
        for k in range(8):              # (Enter: the text out, then the choice)
            if p.block()["mode"] != K["RRMO_HOLD"]:
                break
            NK.key(p, "Enter", "Enter: the GAS talk")
            p.wait_ticks(20)
            shot(m, tag, "e1-gas-talk-%d" % k)
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the talk", 20.0)
            M.until(m, lambda mm: NK.nav_now(mm, p).fstate == N.FE_NONE, "the tank filled",
                    guest=5.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        nv = NK.nav_now(m, p)
        out = RG.state_read(m, p, K["RRST_TALK"] + K["RRTB_OUT"], 1)[0]
        check(p.block()["mode"] == K["RRMO_SYSTEM"] and out == K["RRTE_FILL"]
              and nv.sfuel == nv.scap and nv.fstate == N.FE_NONE and nv.here == 0xFF,
              "%s: THANK THE GAS: mode %d, the outcome %d, the tank %d of %d, fstate %d, here "
              "%d (want SYSTEM, FILL %d, full, none, still open space)"
              % (tag, p.block()["mode"], out, nv.sfuel, nv.scap, nv.fstate, nv.here,
                 K["RRTE_FILL"]))
        shot(m, tag, "e1-gas-filled")
        # 2. DISTRESS -> THE TANKER
        RFU.roll_force(m, p, drift=0, gas=0, tanker=255)
        dry_jump(m, p, tag, sy, "DISTRESS", half=True)
        try:
            M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_JUMP, "the jump",
                    guest=30.0)
        except M.MartyError:
            pass
        p.wait_ticks(20)
        low = RG.note(m, p)
        check(b"SUB FUEL TOO LOW" in low and NK.nav_now(m, p).mode == N.NM_JUMP,
              "%s: 20 ticks into a jump on half its cost: NAV mode %d, the line %r (want JUMP, "
              "SUB FUEL TOO LOW)" % (tag, NK.nav_now(m, p).mode, low))
        shot(m, tag, "e2-sub-fuel-too-low")
        try:
            M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA, "the drop-out",
                    guest=60.0)
        except M.MartyError:
            pass
        p.wait_ticks(10)
        empty = RG.note(m, p)
        check(b"SUB FUEL EMPTY" in empty, "%s: 10 ticks after the drop-out: the line %r (want "
              "SUB FUEL EMPTY)" % (tag, empty))
        shot(m, tag, "e2-sub-fuel-empty")
        offer = note_wait(m, p, b"ENTER:LIGHT BEACON", "the beacon's offer")
        nv = NK.nav_now(m, p)
        check(offer and nv.here == 0xFF and nv.fstate == N.FE_BEACON and nv.sfuel == 0,
              "%s: DISTRESS: here %d, fstate %d, the tank %d, the line %r (want open space "
              "0FFh, BEACON, 0, ENTER:LIGHT BEACON)" % (tag, nv.here, nv.fstate, nv.sfuel,
                                                        RG.note(m, p)))
        shot(m, tag, "e2-distress-beacon")
        hold_until(m, p, "Enter", lambda mm: NK.nav_now(mm, p).fstate != N.FE_BEACON,
                   "Enter: the beacon lit")
        lit = b"BEACON LIT" in RG.note(m, p)
        nv = NK.nav_now(m, p)
        check(nv.fstate == N.FE_TANKER and nv.ftime > 0,
              "%s: the beacon lit: fstate %d, ftime %d (want TANKER, counting); the note "
              "BEACON LIT: %s" % (tag, nv.fstate, nv.ftime, lit))
        shot(m, tag, "e2-beacon-lit")
        arr = note_wait(m, p, b"TANKER ARRIVED", "the tanker", guest=20.0)
        st, nv, d, raw = NK.whole(m, p)
        check(arr and nv.fstate == N.FE_TANKED and st.lkind == N.K_TANKER
              and st.lmodel == R.FUEL["tanker_mdl"],
              "%s: the tanker: the note %s, fstate %d, the local object kind %d model %d "
              "(want TANKER ARRIVED, TANKED, %d, %d)" % (tag, arr, nv.fstate, st.lkind,
                                                         st.lmodel, N.K_TANKER,
                                                         R.FUEL["tanker_mdl"]))
        shot(m, tag, "e2-tanker-arrived")

        def near(mm):           # (the dock's rule: near and slow - put there)
            a = stl(p)
            mm.write(a + S.offs_of("L"), bytes(9))
            mm.write(a + S.offs_of("L") + 7, struct.pack("<h", N.DOCK_HU // 2))
            mm.write(a + S.offs_of("pspeed"), b"\0\0")
        M.heap_read(m, near, "the tanker near")
        dk = note_wait(m, p, b"ENTER:DOCK TANKER", "the dock offer", guest=5.0)
        check(dk, "%s: near the tanker: the line %r (want ENTER:DOCK TANKER)"
              % (tag, RG.note(m, p)))
        shot(m, tag, "e2-dock-offer")
        RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_credits"), struct.pack("<I", 1000))
        hold_until(m, p, "Enter", lambda mm: RD.link(mm, p, "RRSL_STN") == K["RRSL_TANKER"],
                   "Enter: DOCK at the tanker")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1]
                   == K["RRM_STN"], "STATION on the tanker", 30.0)
        except M.MartyError:
            pass
        p.wait_ticks(8)
        stn_ok = p.block()["mode"] == K["RRMO_STATION"]
        lk = RD.link(m, p, "RRSL_STN")
        seg = p.block()["slots"]["M4"][0]
        lst = RH.Lst()
        usf = struct.unpack("<H", bytes(m.read((seg << 4) + lst.bss("st_usf"), 2)))[0]
        rec = R.station_rec(sy["seed"], R.NO_POI, tier, tanker=True)
        want_u = R.price(rec, R.STN_NUM["sfuel"]) * R.FUEL["tanker_x"]
        check(stn_ok and lk == K["RRSL_TANKER"] and usf == want_u,
              "%s: DOCK: mode STATION %s, the link's RRSL_STN %02X, the subspace unit %d "
              "(want STATION, 0FFh, %d: 3x the station's)" % (tag, stn_ok, lk, usf, want_u))
        shot(m, tag, "e2-tanker-station")
        sel = lst.bss("st_sel")
        for _ in range(8):
            if m.read((seg << 4) + sel, 1)[0] == R.M_REFUEL:
                break
            RD.stn_key(p, "ArrowDown", "to REFUEL")
        RD.stn_key(p, "Enter", "REFUEL: its page")
        shot(m, tag, "e2-tanker-refuel")
        RD.stn_key(p, "Enter", "buy what it filled")
        p.wait_ticks(4)
        rb = RG.run_block(m, p)
        sh = R.run_ship(rb)
        cr = struct.unpack_from("<I", rb, R.run3_at("run_credits"))[0]
        check(sh["sfuel"] > 0 and cr == 1000 - sh["sfuel"] * usf,
              "%s: REFUEL at the tanker: the record's tank %d, credits %d (want more than 0, "
              "1000 less %d x %d)" % (tag, sh["sfuel"], cr, sh["sfuel"], usf))
        shot(m, tag, "e2-tanker-refueled")
        RD.stn_key(p, "Escape", "the menu")
        NK.key(p, "Escape", "LEAVE the tanker")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        except M.MartyError:
            pass
        p.wait_ticks(6)
        nv = NK.nav_now(m, p)
        check(p.block()["mode"] == K["RRMO_SYSTEM"] and nv.here == 0xFF
              and nv.sfuel == sh["sfuel"] and RD.link(m, p, "RRSL_STN") == 0,
              "%s: LEAVE the tanker: mode %d, here %d, NAV's tank %d, the link's STN %d (want "
              "SYSTEM, open space 0FFh - no launch -, the record's %d, 0)"
              % (tag, p.block()["mode"], nv.here, nv.sfuel, RD.link(m, p, "RRSL_STN"),
                 sh["sfuel"]))
        shot(m, tag, "e2-tanker-left")
        # 3. DISTRESS -> THE PIRATE
        RFU.roll_force(m, p, drift=0, gas=0, tanker=0)
        dry_jump(m, p, tag, sy, "DISTRESS again")
        note_wait(m, p, b"ENTER:LIGHT BEACON", "the beacon's offer", guest=30.0)
        hold_until(m, p, "Enter", lambda mm: NK.nav_now(mm, p).fstate != N.FE_BEACON,
                   "Enter: the beacon lit")
        try:
            M.until(m, lambda mm: mm.read(stl(p) + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                    "the pirate's spawn taken", guest=10.0)
        except M.MartyError:
            pass
        nv = NK.nav_now(m, p)
        a = stl(p)
        check(nv.fstate == N.FE_PIRATE and m.read(a + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
              "%s: the beacon lit, the tanker's odds 0: fstate %d, flags %02X (want PIRATE, "
              "SF_ENEMY)" % (tag, nv.fstate, m.read(a + S.offs_of("flags"), 1)[0]))
        shot(m, tag, "e3-pirate")

        def pin(mm):
            fl = mm.read(a + S.offs_of("flags"), 1)[0]
            mm.write(a + S.offs_of("flags"), bytes([fl | S.SF_FROZEN]))
            mm.write(a + S.offs_of("espeed"), struct.pack("<hh", 0, 0))
            mm.write(a + S.offs_of("E"), struct.pack("<3h", 0, 0, 0))
            mm.write(a + S.offs_of("P"), b"".join(b"\0" + struct.pack("<h", v)
                                                    for v in (0, 0, 900)))  # (450 m ahead)
            mm.write(a + S.offs_of("eshield"), struct.pack("<HH", 0, 1))
            mm.write(a + S.offs_of("pspeed"), struct.pack("<h", 0))
        M.heap_read(m, pin, "the pirate pinned")
        m.key("Space", down=True, up=False)

        # The look and the re-pin are ONE PAUSED read (heap_read): `until`
        # calls its condition with the guest RUNNING, and pin's flags byte is a
        # read and a write. Done live, the kill's tick, NAV's fuel pod and the
        # next tick's dissolve could all land between that read and that
        # write, and the write then put SF_ENEMY back on a despawned pirate
        # whose result was already cleared - a zombie that never ended the
        # encounter (the soak of 2026-12-13: flags 27, result 0, the pod
        # standing, at the kill; 1 run in 12 on a loaded box)

        def killed(mm):
            def look(mm):
                if b"FUEL RECOVERED" in RG.note(mm, p) \
                        or NK.nav_now(mm, p).fstate != N.FE_PIRATE:
                    return True
                if mm.read(a + S.offs_of("flags"), 1)[0] & S.SF_ENEMY:
                    pin(mm)             # (held where the fire meets it)
                return False
            return M.heap_read(mm, look, "the kill looked at")
        try:
            M.until(m, killed, "the kill's fuel", guest=30.0)
        except M.MartyError:
            pass
        finally:
            m.key("Space", down=False, up=True)
        p.wait_ticks(4)
        nv = NK.nav_now(m, p)
        F = R.FUEL
        pi = fuel_pod(m, p)
        units = things(m, p)[pi][2] if pi is not None else -1
        check(pi is not None and F["pfuel"] <= units <= F["pfuel"] + F["pfuel_n"] - 1
              and nv.fstate == N.FE_NONE and nv.sfuel == 0
              and b"FUEL RECOVERED" not in RG.note(m, p),
              "%s: the pirate killed: a fuel pod %s of %d units, fstate %d, the tank %d, the "
              "line %r (want a pod of %d to %d, none, 0 - unchanged until the take)"
              % (tag, pi, units, nv.fstate, nv.sfuel, RG.note(m, p), F["pfuel"],
                 F["pfuel"] + F["pfuel_n"] - 1))
        shot(m, tag, "e3-pirate-killed-pod")
        # The pin's SF_FROZEN is the test's, not the game's: let it go, so
        # the wreck's own clock can end the encounter (on Hercules a frozen
        # wreck held SF_ENEMY past fifteen guest seconds) - a take is out of
        # contact

        def unpin(mm):
            fl = mm.read(a + S.offs_of("flags"), 1)[0]
            mm.write(a + S.offs_of("flags"), bytes([fl & ~S.SF_FROZEN & 0xFF]))
        M.heap_read(m, unpin, "the pin released")
        if "zombie" in os.environ.get("RFRED", "").split(","):
            # RED: the torn write the live re-pin used to make, on purpose -
            # SF_ENEMY back on the despawned pirate at hull 1, no result
            def zombie(mm):
                fl = mm.read(a + S.offs_of("flags"), 1)[0]
                mm.write(a + S.offs_of("flags"), bytes([fl | S.SF_ENEMY]))
                mm.write(a + S.offs_of("eshield"), struct.pack("<HH", 0, 1))
            M.heap_read(m, zombie, "the zombie made")
        try:
            M.until(m, lambda mm: not mm.read(stl(p) + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                    "the encounter over", guest=30.0)
        except M.MartyError:
            b = stl(p)
            fl = m.read(b + S.offs_of("flags"), 1)[0]
            res = m.read(b + S.offs_of("result"), 1)[0]
            eh = struct.unpack("<HH", m.read(b + S.offs_of("eshield"), 4))
            tk = struct.unpack("<H", m.read(b + S.offs_of("tick"), 2))[0]
            check(False, "%s: the encounter over: flags %02X thirty guest seconds after the "
                  "kill (want SF_ENEMY clear); result %d, eshield/ehull %r, tick %d, the "
                  "block %05X (at the kill %05X), mode %d, fstate %d"
                  % (tag, fl, res, eh, tk, b, a, p.block()["mode"],
                     NK.nav_now(m, p).fstate))
            print("regulusfevt: at the failure: ai %d range %d epilot %d edisp %02X things %r note %r"
                  % (m.read(b + S.offs_of("ai"), 1)[0],
                     struct.unpack("<H", m.read(b + S.offs_of("range"), 2))[0],
                     m.read(b + S.offs_of("epilot"), 1)[0],
                     m.read(b + S.offs_of("edisp"), 1)[0],
                     things(m, p), RG.note(m, p)), flush=True)
            shot(m, tag, "e3-not-over")
            raise
        p.wait_ticks(10)
        pi = fuel_pod(m, p)
        check(pi is not None, "%s: the fuel pod outlives the encounter: %r"
              % (tag, things(m, p)))
        if pi is not None:
            # A FULL TANK first: SUB TANK FULL, the pod left standing
            RFU.nv_poke(m, p, "SFUEL", NK.nav_now(m, p).scap)
            put_in_pod(m, p, pi)
            full = note_wait(m, p, b"SUB TANK FULL", "SUB TANK FULL", guest=5.0)
            nv = NK.nav_now(m, p)
            check(full and fuel_pod(m, p) is not None and nv.sfuel == nv.scap,
                  "%s: a full tank in the fuel pod: the line %r, the pod %s, the tank %d of %d "
                  "(want SUB TANK FULL, still there, full)"
                  % (tag, RG.note(m, p), fuel_pod(m, p), nv.sfuel, nv.scap))
            shot(m, tag, "e3-pod-tank-full")
            put_in_pod(m, p, pi, away=True)     # (out: the latch re-arms)
            RFU.nv_poke(m, p, "SFUEL", 0)
            put_in_pod(m, p, pi)
            rec = note_wait(m, p, b"FUEL RECOVERED", "FUEL RECOVERED", guest=5.0)
            p.wait_ticks(6)
            nv = NK.nav_now(m, p)
            check(rec and nv.sfuel == units and fuel_pod(m, p) is None,
                  "%s: the empty tank in the fuel pod: the line %r, the tank %d, the pod %s "
                  "(want FUEL RECOVERED, its %d units, gone)"
                  % (tag, RG.note(m, p), nv.sfuel, fuel_pod(m, p), units))
            shot(m, tag, "e3-pod-taken")
        # 4. DRIFT -> ADRIFT
        RFU.roll_force(m, p, drift=255 - R.FUEL["drift_tier"] * min(tier, S.TIER_MAX), gas=0)
        dry_jump(m, p, tag, sy, "DRIFT")
        lost = note_wait(m, p, b"LOST IN SUBSPACE", "the beat's note", guest=20.0)
        check(lost and p.block()["mode"] == K["RRMO_SYSTEM"],
              "%s: DRIFT: the line %r, mode %d before RESULT (want LOST IN SUBSPACE, SYSTEM: "
              "the beat)" % (tag, RG.note(m, p), p.block()["mode"]))
        shot(m, tag, "e4-adrift-beat")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_RESULT"], "RESULT: ADRIFT", 40.0)
        except M.MartyError:
            pass
        p.wait_ticks(30)
        nv = NK.nav_now(m, p)
        why, rec = RG.rrec(p)
        dead = RG.run_block(m, p)
        meta = R.load_slot(rec, RG.selected(p))[1]["meta"] if why == R.SW_OK else {"last": 0}
        l1 = RG.shl_str(m, p, SH["sh_rl1"])
        w1, _ = G.result_lines(dead, meta["last"], adrift=True)
        fl = struct.unpack_from("<H", dead, G.run_at("run_flags"))[0]
        check(p.block()["mode"] == K["RRMO_RESULT"] and nv.fstate == N.FE_ADRIFT
              and nv.flags & N.NVF_STRAND and rec[K["RRRS_STATE"]] == R.SS_ADRIFT
              and fl & R.RUNF_ADRIFT and l1 == w1,
              "%s: DRIFT: mode %d, fstate %d, NAV flags %02X, the slot's state %d, the run's "
              "flags %04X, RESULT's first line %r (want RESULT, ADRIFT, NVF_STRAND, %d, "
              "RUNF_ADRIFT, %r)" % (tag, p.block()["mode"], nv.fstate, nv.flags,
                                    rec[K["RRRS_STATE"]], fl, l1, R.SS_ADRIFT, w1))
        shot(m, tag, "e4-adrift-result")
        NK.key(p, "Enter", "RESULT -> TITLE")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
            p.wait_ticks(6)
        except M.MartyError:
            pass
        shot(m, tag, "e4-adrift-title")
    if len(FAILS) == nf:
        print("regulusfevt: %s: the GAS CLOUD's talk filling the tank, SUB FUEL TOO LOW and "
              "SUB FUEL EMPTY seen, DISTRESS and the TANKER docked and refuelled, the PIRATE's "
              "FUEL POD taken (full tank: left), DRIFT's beat ending the run ADRIFT" % tag,
              flush=True)


def main():
    need(RG.RF.SYSIMG, RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for tag, machine in RG.MACHINES:
        if only and tag != only:
            continue
        one(tag, machine)
    if FAILS:
        print("regulusfevt: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusfevt: ok")


if __name__ == "__main__":
    main()
