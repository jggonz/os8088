#!/usr/bin/env python3
"""reguluspod - Regulus Run's CARGO POD by keys (the row `regulus-pod`;
docs/REGULUS-SPEC.md 19.10, Wave H6, RR_ABI 73) on the emulated 5150's CGA,
its lone Hercules and the XT's VGA, the game on its own clock.

A NEW RUN (2A17, the WREN, the background's FOOD 4 and EFFECTS 1), the home
station LEFT; then:

  1. I, E, Y, I: the cursor's stack EJECTED (STN) - the loot record LIVE |
     POD | HERE of group 1, and at FLT's next tick the AREA'S POD: a TK_POD
     thing of tloot 1, model RRMDL_POD;
  1a. THE SYSTEM'S PODS (RR_ABI 104, 19.10.5; the owner: "one list of
     pods, limited total count"): the pod listed IN at the station's POI
     (run_pods); a JUMP by the map to the nearest other POI - the entry
     OUT, no pod there; a jump BACK - the pod PUT BACK (SCR's RRSL_PODB,
     FLT's EVT_PODBACK: a TK_POD of tloot 1 again), the entry IN, the loot
     record HERE again; F9's FLIGHT00.RRC replayed by rrnav.play_system
     (the EVT_PODBACK in it, the replay's pod the guest's). Every step after
     this one - the scanner, S, the pick-up - is on the POD PUT BACK;
  1b. THE POD ON THE SCANNER (RR_ABI 95, 13.5.1): beside the home station
     the contact is the POD (it wins over the local object) - FLT's block
     NOTGT | FIELD | POD, RANGE the pod's trange; VID's caches on every page
     the TGT well 'POD', RNG its range, the scanner's dot in the pod's own
     style (bit 14 of its display key); after the pick-up (4) the contact
     is the station again and the dot the enemy-style one;
  1c. TWO PODS BACK IN ONE AREA (RR_SIMVER 48, Q113; run after 4b, the
     hold having room): two kills' pods listed OUT at HERE (a paused write
     of run_pods), put back one a frame - FLT's second, thing 1, POD_SPREAD
     (192 hu, 96 m) to the right of the first; both moved alike so the
     first is 150 m ahead, flown through: taken, the ship never inside the
     second (TF_IN clear - with them together it would be, and the
     latch would keep it to the next visit); the second then taken on the
     same visit, the list empty, the hold rrship.pod_take's;
  2. the pod put 350 m AHEAD and the ship stopped (one paused write - the
     harness's, not the game's) and a POI SELECTED, out of nav mode: FRAME
     draws it as object 0 (RRMDL_POD), the glass shot;
  3. S (17.12.3: the pod the scanner shows comes first - before 2026-12-08 S
     scanned the SELECTION's full scan here, and the pod only with none):
     the console form's CARGO POD scan, its CARGO line with its value,
     '4 FOD  4T  100CR' (rrship.pod_lines); S again puts it away;
  4. the ship eased forward under the docking speed: SCR's PICK-UP - the
     note CARGO TAKEN, the stack back in the hold (rrship.pod_take), the
     record freed, the thing gone;
  2b. NAV MODE KEEPS ITS S (17.12.5, Q93): the overlay on with the pod
     there and a selection - S is the SELECTION's full scan (mode PANEL,
     SCAN_DEEP, not CARGO POD); S closes it, N puts the overlay away;
  4b. S OUT OF NAV MODE beside the station, the pod taken (17.12.3): the
     LOCAL thing's COMPACT scan - the situation POI, the console form, the
     POI that is HERE, its title the station's name (before: the
     selection's full scan), its RANGE the REAL distance (17.12.5:
     rrnav.here_range of the local object's range, metres or km - within
     the ship's drift of FS_lrange read after); a second S its FULL scan
     (mode PANEL); S back to the compact; Esc puts it away;
  5. RED: a second visit while the hold cannot take the stack (the hold
     filled by a poke) says HOLD FULL and leaves the pod;
  6. TWO DOTS (17.12.4): that pod still there, a gunship spawned in contact
     and pinned - VID's scanner on every page holds the enemy's dot (RPC_D)
     AND the pod's (RPC_E, the pod's style: bit 14); the pod taken away by a
     poke, the second dot goes (0FFFFh) and the enemy's stays;
  7. THE DEBRIS FIELD's scan (17.12.5, Q92): that gunship killed (hull 1,
     the player's fire), any pod of the kill poked away and HERE poked to
     none (a field with nothing else there is a drop-out's: one paused
     write) - S is the field's compact scan, DEBRIS, its LOADS and
     SCRAP rrship.field_lines of the field and the run.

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
import rrnav as N                                           # noqa: E402
F_RANGE, F_LOADS, F_SCRAP = (int(re.search(r"^RRT_F_%s equ (\d+)" % k, open(os88build.at(
    "build/rrgen/rrtext.inc")).read(), re.M).group(1)) for k in ("RANGE", "LOADS", "SCRAP"))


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
                        range=struct.unpack_from("<H", t, Q["FST_trange"])[0],
                        seed=struct.unpack_from("<H", t, Q["FST_tseed"])[0],
                        T=tuple(int.from_bytes(t[Q["FST_T"] + 3 * i:Q["FST_T"] + 3 * i + 3],
                                               "little", signed=True) for i in range(3))))
    return out


def run_part(m, p):
    return rd(m, p, "STATE", K["RRST_RUN"], R.RUN_SAVED)


def hold_of(run):
    hb = R.run3_at("run_hold")
    return [(run[hb + 2 * i], run[hb + 2 * i + 1]) for i in range(R.CELLS)]


def loot_of(run):
    lo = R.run3_at("run_loot")
    return [tuple(run[lo + 4 * k:lo + 4 * k + 4]) for k in range(R.LOOT_N)]


def pods_of(run):
    return R.pods_list(run)


def jump_to(m, p, tag, sy, target):
    """M, Down to POI `target`, J (Enter on VGA), the jump to its end"""
    npoi = len(sy["pois"])
    # CALM first (RG.calm: every danger 0, every encounter's weight 0). The
    # jump crosses 2A17's zones and, since the encounters (REGULUS-SPEC 23),
    # an arrival or a SHORT can fire one: it was INTERCEPTED on the way to
    # POI 1 (2026-12-09: NAV AREA in open space, here FFh, the fight's
    # breach note EMPTY SECTION LOST) - the game right, and this row is
    # about the pods, not interceptions (regulusnavkeys' is)
    RG.calm(m, p, sy)
    M.until(m, lambda mm: NK.nav_now(mm, p).charge == 0 and NK.nav_now(mm, p).mode
            == N.NM_AREA, "the drive to charge", guest=20.0)
    NK.key(p, "KeyM", "M: the map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    nv = NK.nav_now(m, p)
    sel = nv.sel if nv.sel != 0xFF else (nv.here if nv.here != 0xFF else 0)
    for _ in range((target - sel) % npoi):
        NK.key(p, "ArrowDown", "Down: the map's choice")
    p.wait_ticks(4)
    NK.key(p, "KeyJ" if tag == "cga" else "Enter", "engage from the map")
    p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]), "back to flight", 20.0)
    M.until(m, lambda mm: NK.nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP, N.NM_DROP),
            "J to spool", guest=10.0)
    M.until(m, lambda mm: NK.nav_now(mm, p).mode == N.NM_AREA and NK.nav_now(mm, p).here
            == target, "the jump to %d" % target, guest=120.0)
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
    p.wait_ticks(6)


def list_round(m, p, tag):
    """1a: the pod left at the station's POI and found again (19.10.5)"""
    import subprocess
    import tempfile
    import rrgal as G
    # the home's record AS THE GUEST HOLDS IT: since the SITES (RR_ABI 114,
    # REGULUS-SPEC 22.9) the entry appends its known sites, so 2A17's NOMAR
    # lists 12 POIs, not the generator's 11 (its CONTACT last) - the map's
    # Down count wraps on the record's count, and a site is not a jump
    # target here (arriving at one opens its talk, 22.10)
    _g, _blk, rec = G.new_run(0x2A17)
    sy = G.parse_record(rec)
    h = NK.nav_now(m, p).here
    run = run_part(m, p)
    check(pods_of(run) == [(1, h, True, 0, 0)], "%s: the eject's pod listed: %r (want "
          "[(1, %d, IN, 0, 0)])" % (tag, pods_of(run), h))
    ph = N.ppos(sy["pois"][h])
    far = min((i for i in range(len(sy["pois"]))
               if i != h and "sid" not in sy["pois"][i]),
              key=lambda i: sum((a - b) ** 2 for a, b in zip(N.ppos(sy["pois"][i]), ph)))
    jump_to(m, p, tag, sy, far)
    run = run_part(m, p)
    check(pods_of(run) == [(1, h, False, 0, 0)]
          and not any(t["kind"] == S.TK_POD for t in things(m, p)),
          "%s: at POI %d: the list %r, things %r (want the entry OUT, no pod)"
          % (tag, far, pods_of(run), things(m, p)))
    shot(m, tag, "1a-away")
    jump_to(m, p, tag, sy, h)
    try:
        M.until(m, lambda mm: any(t["kind"] == S.TK_POD for t in things(mm, p)),
                "the pod put back", guest=6.0)
    except M.MartyError:
        pass
    run = run_part(m, p)
    th = things(m, p)
    lt = [r for r in loot_of(run) if r[3] & R.LF_LIVE]
    check(pods_of(run) == [(1, h, True, 0, 0)]
          and [t["loot"] for t in th if t["kind"] == S.TK_POD] == [1]
          and lt and lt[0][3] == R.LF_LIVE | R.LF_POD | R.LF_HERE | 1 << R.LF_GSH,
          "%s: back at POI %d: the list %r, things %r, loot %r (want the pod put back "
          "IN, a TK_POD of group 1, its record HERE)" % (tag, h, pods_of(run), th, lt))
    shot(m, tag, "1a-back")
    NK.key(p, "F9", "F9: the flight with the pod put back")
    p.wait_ticks(120)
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
        if not check(r.returncode == 0, "%s: F9 wrote no FLIGHT00.RRC on B: (%s)"
                     % (tag, r.stderr.strip())):
            return
        data = open(rrc, "rb").read()
    evs = []
    try:
        ok, msg, fin = N.play_system(data, events=evs)
    except AssertionError as e:
        ok, msg, fin = False, "rrnav parted: %s" % e, None
    pb = [e for e in evs if e[1] == S.EVT_PODBACK]
    check(ok and pb and pb[-1][2] == bytes((1, 0, 0, 0)) and fin
          and [t.tloot for t in fin.thing if t.tkind == S.TK_POD] == [1],
          "%s: F9's flight replayed by rrnav.play_system: %s, EVT_PODBACK %r, the "
          "replay's pods %r (want (1, 0, 0, 0) and the pod of group 1)"
          % (tag, msg, pb, fin and [(t.tkind, t.tloot) for t in fin.thing]))
    print("reguluspod: %s: the pod left at POI %d, gone at POI %d, PUT BACK on the return "
          "(the list IN, its record HERE); F9's EVT_PODBACK replays on the host: %s"
          % (tag, h, far, msg), flush=True)


def pod_ahead(m, p, n, z, sel=None):
    """The pod `n` put z hu ahead, the ship stopped - one paused write;
    sel: a POI written as the selection too."""
    st = p.block()["segs"]["STATE"] << 4
    t = st + Q["FS_thing"] + n * Q["FST_SIZE"]
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(t + Q["FST_T"], bytes([0, 0, 0, 0, 0, 0]) + struct.pack("<i", z << 8)[:3])
        if sel is not None:
            m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], bytes([sel]))
    finally:
        m.run()


def panel(m, p):
    """SCENE's panel record: (form, situation, the text's first 200 bytes)."""
    sp = rd(m, p, "SCENE", K["RRSP"], K["RRSP_TEXT"] + 200)
    return sp[K["RRSP_FORM"]], sp[K["RRSP_SIT"]], sp[K["RRSP_TEXT"]:]


def cons(m, p):
    """RRSI_CONS: 1 while a console form holds the right block (17.12.2)."""
    return rd(m, p, "SCENE", K["RRSI"] + K["RRSI_CONS"], 1)[0]


def local_scan(m, p, tag, ck):
    """4b (17.12.3): S out of nav mode beside the station - the LOCAL
    thing's compact scan, a second S its full scan, S back, Esc down."""
    nv = NK.nav_now(m, p)
    if not check(not nv.flags & NK.N.NVF_OVERLAY and nv.mode == NK.N.NM_AREA
                 and nv.here != 0xFF and nv.sel != nv.here,
                 "%s: before the local scan: overlay %d, mode %d, here %d, sel %d (want out "
                 "of nav mode in an area with a HERE)" % (
                     tag, nv.flags & NK.N.NVF_OVERLAY, nv.mode, nv.here, nv.sel)):
        return
    _, _, _, pg = ck.read(2)
    name = pg[0]["name"].strip().encode()
    NK.key(p, "KeyX", "X: the local thing's scan")
    p.wait_ticks(8)
    fm, sit, txt = panel(m, p)
    check(fm == K["RRPF_CONSOLE"] and sit == K["RRPS_POI"] and txt.startswith(name + b"\0"),
          "%s: S out of nav mode: form %d situation %d text %r (want CONSOLE, POI, %r - the "
          "station that is HERE)" % (tag, fm, sit, txt[:24], name))
    # its RANGE: the real distance (17.12.5)
    lr = struct.unpack("<H", rd(m, p, "STATE", Q["FS_lrange"], 2))[0]
    mm = re.search(rb"%c([0-9.]+)(M|KM)\0" % F_RANGE, txt)
    got = None if not mm else (float(mm.group(1)) * (1000 if mm.group(2) == b"KM" else 1))
    check(got is not None and abs(got - (lr >> 1)) <= 120
          and mm.group(0)[1:-1].decode() == N.metres_text(int(got)) if got is not None else False,
          "%s: the local scan's RANGE %r (want the real distance, about %s - rrnav.here_range "
          "of FS_lrange %d)" % (tag, mm and mm.group(0), N.here_range(1, lr, 0), lr))
    shot(m, tag, "4b-local-scan")
    NK.key(p, "KeyX", "X: its full scan")
    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the full scan (PANEL)", 20.0)
    p.wait_ticks(4)
    fm, sit, txt = panel(m, p)
    check(sit == K["RRPS_SCAN_DEEP"] and txt.startswith(name + b"\0"),
          "%s: the second S: situation %d text %r (want SCAN_DEEP, %r)" % (
              tag, sit, txt[:24], name))
    shot(m, tag, "4c-local-full")
    NK.key(p, "KeyX", "X: the full scan closed")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
    p.wait_ticks(6)
    fm, sit, txt = panel(m, p)
    check(fm == K["RRPF_CONSOLE"] and sit == K["RRPS_POI"] and cons(m, p),
          "%s: back from the full scan: form %d situation %d CONS %d (want the compact "
          "again)" % (tag, fm, sit, cons(m, p)))
    NK.key(p, "Escape", "Esc: the compact down")
    p.wait_ticks(6)
    check(not cons(m, p), "%s: Esc: RRSI_CONS %d (want 0: the compact down)" % (
        tag, cons(m, p)))
    print("reguluspod: %s: S out of nav mode scans the LOCAL thing (%s): compact, full, "
          "compact, down" % (tag, name.decode()), flush=True)


RPC_E = 14                                  # (rrvidhud.inc: the scanner's second dot)


def dots(ck):
    """At frame ends: every page's scanner dots - (D, D2, E, E2)."""
    m, p = ck.m, ck.p
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": RC.frame_end()}])
    try:
        for _ in range(3):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
        vseg = p.block()["slots"]["V"][0] << 4
        out = []
        for base in ck.sets:
            a = vseg + base + ck.i_scan * RC.RP_CACHE
            out.append(struct.unpack("<HH", bytes(m.read(a + RC.RPC_D, 4)))
                       + struct.unpack("<HH", bytes(m.read(a + RPC_E, 4))))
    finally:
        m.breakpoints([])
        m.run()
    return out


def nav_s(m, p, tag, other):
    """2b (17.12.5, Q93): nav mode with the pod there - S scans the
    SELECTION (its full scan), not the pod."""
    NK.hold(m, p, "KeyN", lambda v: v.flags & NK.N.NVF_OVERLAY, "N: the overlay on")
    NK.key(p, "KeyX", "X in nav mode")
    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the selection's full scan", 20.0)
    p.wait_ticks(4)
    _, sit, txt = panel(m, p)
    check(sit == K["RRPS_SCAN_DEEP"] and not txt.startswith(b"CARGO POD"),
          "%s: S in nav mode with a pod there: situation %d text %r (want the "
          "selection's SCAN_DEEP, not the pod)" % (tag, sit, txt[:24]))
    shot(m, tag, "2b-nav-selection")
    NK.key(p, "KeyX", "X: closed")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
    p.wait_ticks(4)
    NK.hold(m, p, "KeyN", lambda v: not v.flags & NK.N.NVF_OVERLAY, "N: the overlay off")
    if cons(m, p):                  # (a POI's form the dwell put up: away)
        NK.key(p, "Escape", "Esc")
        p.wait_ticks(4)
    nv = NK.nav_now(m, p)
    if nv.sel != other:
        pod_ahead(m, p, [n for n, t in enumerate(things(m, p))
                         if t["kind"] == S.TK_POD][0], 700, sel=other)
    print("reguluspod: %s: in nav mode S scans the selection, the pod there or not" % tag,
          flush=True)


def debris(m, p, tag, ck):
    """7 (17.12.5, Q92): the pinned gunship killed - its field, nothing else
    there: S is the DEBRIS FIELD's scan."""
    stl = p.block()["segs"]["STATE"] << 4
    M.heap_read(m, lambda mm: mm.write(stl + S.offs_of("eshield"), struct.pack("<HH", 0, 1)),
                "the enemy's hull 1")
    m.key("Space", down=True, up=False)
    try:
        M.until(m, lambda mm: mm.read(stl + S.offs_of("thing"), 1)[0] == S.TK_FIELD
                and not mm.read(stl + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                "the kill: a field", guest=30.0)
    except M.MartyError:
        pass
    finally:
        m.key("Space", down=False, up=True)
    sz = Q["FST_SIZE"]
    check(any(t["kind"] == S.TK_FIELD and t["flags"] & S.TF_SALV for t in things(m, p)), "%s: the kill's field has no salvage "
          "(RR_SIMVER 47: every kill a load): %r" % (tag, things(m, p)))
    p.wait_ticks(10)
    for n, t in enumerate(things(m, p)):
        if t["kind"] == S.TK_POD:
            M.heap_read(m, lambda mm, n=n: mm.write(stl + Q["FS_thing"] + n * sz, bytes(sz)),
                        "the kill's pod away")
    M.heap_read(m, lambda mm: mm.write(stl + K["RRST_NAV"] + S.nvb()["HERE"], b"\xff"),
                "HERE none")
    p.wait_ticks(4)
    if cons(m, p):
        NK.key(p, "Escape", "Esc")
        p.wait_ticks(4)
    NK.key(p, "KeyX", "X: the debris field")
    p.wait_ticks(8)
    fm, sit, txt = panel(m, p)
    raw = bytes(m.read(stl + Q["FS_thing"], sz))
    th = S.unpack_into(S.Rec(S.THING), S.THING, raw)
    run = run_part(m, p)
    want = R.field_lines(run, th)
    ok = (fm == K["RRPF_CONSOLE"] and txt.startswith(b"DEBRIS\0")
          and (b"%c%s\0" % (F_LOADS, want[0].encode())) in txt
          and (b"%c%s\0" % (F_SCRAP, want[1].encode())) in txt)
    check(th.tkind == S.TK_FIELD and ok,
          "%s: S with only a field there: form %d text %r (want DEBRIS, LOADS %s, SCRAP "
          "%s; thing 0 kind %d)" % (tag, fm, txt[:60], want[0], want[1], th.tkind))
    shot(m, tag, "7-debris-scan")
    print("reguluspod: %s: S with only a debris field there: DEBRIS, LOADS %s, SCRAP %s"
          % (tag, want[0], want[1]), flush=True)


def two_dots(m, p, tag, ck):
    """6 (17.12.4): a pod and a pinned gunship in contact - two dots. The
    pod is put ahead, left and up of the ship, so its dot and the enemy's
    (dead ahead, the scope's centre) stand apart."""
    stl = p.block()["segs"]["STATE"] << 4
    pods = [n for n, t in enumerate(things(m, p)) if t["kind"] == S.TK_POD]
    if pods:
        t = stl + Q["FS_thing"] + pods[0] * Q["FST_SIZE"] + Q["FST_T"]
        M.heap_read(m, lambda mm: mm.write(t, b"".join(
            struct.pack("<i", v << 8)[:3] for v in (-500, 250, 400))), "the pod placed")
    o = K["RRST_NAV"] + S.nvb()["SPAWN"]
    M.heap_read(m, lambda mm: mm.write(
        stl + o, struct.pack(S.SPAWN_FMT, 1, 1, 0, 0, 0, 0, 900, S.PILOT_KRAG)),
        "the spawn record")
    M.until(m, lambda mm: mm.read(stl + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
            "the spawn taken", guest=10.0)

    def pin(mm):
        fl = mm.read(stl + S.offs_of("flags"), 1)[0]
        mm.write(stl + S.offs_of("flags"), bytes([fl | S.SF_FROZEN]))
        mm.write(stl + S.offs_of("espeed"), struct.pack("<hh", 0, 0))
        mm.write(stl + S.offs_of("E"), struct.pack("<3h", 0, 0, 0))
        mm.write(stl + Q["FS_pspeed"], struct.pack("<h", 0))
    M.heap_read(m, pin, "the enemy pinned")
    p.wait_ticks(20)
    pods = [n for n, t in enumerate(things(m, p)) if t["kind"] == S.TK_POD]
    dd = []
    for _ in range(30):
        dd = dots(ck)
        if all(d[0] != 0xFFFF and d[2] != 0xFFFF and d[3] & 0x4000 and not d[1] & 0x4000
               for d in dd):
            break
    check(pods and all(d[0] != 0xFFFF and d[2] != 0xFFFF and d[3] & 0x4000
                       and not d[1] & 0x4000 for d in dd),
          "%s: TWO DOTS in a fight with a pod: things %r, the dots by page %r (want the "
          "enemy's at RPC_D and the pod's - bit 14 - at RPC_E, on every page)" % (
              tag, things(m, p), dd))
    shot(m, tag, "6-two-dots")
    print("reguluspod: %s: in a fight the scanner shows the enemy AND the pod: %r" % (
        tag, dd), flush=True)
    if not pods:
        return
    sz = Q["FST_SIZE"]
    M.heap_read(m, lambda mm: mm.write(stl + Q["FS_thing"] + pods[0] * sz, bytes(sz)),
                "the pod taken away")
    p.wait_ticks(4)
    for _ in range(30):
        dd = dots(ck)
        if all(d[2] == 0xFFFF and d[0] != 0xFFFF for d in dd):
            break
    check(all(d[2] == 0xFFFF and d[0] != 0xFFFF and not d[1] & 0x4000 for d in dd),
          "%s: the pod gone in the fight: the dots by page %r (want the enemy's alone)" % (
              tag, dd))
    shot(m, tag, "6-one-dot")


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


SPREAD_SEEDS = (0x03E1, 0x03E8)     # two kills' pods (tier 0): 1 FOOD, 2 ORE


def spread(m, p, tag):
    """1c (RR_SIMVER 48; the owner on Q113, "Do slightly spread them out or
    they will look weird"): two pods of the system's list OUT at HERE, the
    area's things empty - SCR puts them back one a frame, and FLT's second
    (thing 1) lies POD_SPREAD (192 hu, 96 m) to the right of the first; flown
    through the first, the ship is never inside the second (its TF_IN clear
    when the first is taken - with no spread it would be, and the latch
    would hold it to the next visit); the second taken on the same visit."""
    h = NK.nav_now(m, p).here
    st = p.block()["segs"]["STATE"] << 4
    run0 = run_part(m, p)
    ents = [(R.LOOT_KILL, h, False, 0, sd) for sd in SPREAD_SEEDS]
    raw = R._pods_put(run0, ents)
    at = R.run3_at("run_pods")
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + K["RRST_RUN"] + at, raw[at:at + R.POD_LIST_N * R.POD_ENT])
    finally:
        m.run()
    try:
        M.until(m, lambda mm: sum(t["kind"] == S.TK_POD for t in things(mm, p)) == 2,
                "two pods put back", guest=8.0)
    except M.MartyError:
        pass
    m.pause()
    try:
        th = things(m, p)
    finally:
        m.run()
    if not check([t["seed"] for t in th if t["kind"] == S.TK_POD] == list(SPREAD_SEEDS),
                 "%s: two listed pods at POI %d: things %r (want both put back, in order)"
                 % (tag, h, th)):
        return
    d = [(b - a) >> 8 for a, b in zip(th[0]["T"], th[1]["T"])]
    dist = sum(v * v for v in d) ** 0.5
    check(abs(dist - S.POD_SPREAD) <= 2 and th[1]["range"] > th[0]["range"],
          "%s: the two pods put back lie %r hu apart (%.1f; want POD_SPREAD %d), ranges %d %d"
          % (tag, d, dist, S.POD_SPREAD, th[0]["range"], th[1]["range"]))
    shot(m, tag, "1c-two-back")
    off = (-th[0]["T"][0], -th[0]["T"][1], (300 << 8) - th[0]["T"][2])
    m.pause()                           # both moved alike: the first 150 m ahead
    try:
        for n in (0, 1):
            t = st + Q["FS_thing"] + n * Q["FST_SIZE"] + Q["FST_T"]
            m.write(t, b"".join((v + o).to_bytes(3, "little", signed=True)
                                for v, o in zip(th[n]["T"], off)))
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 900))
    finally:
        m.run()
    exp1, how1, _ = R.pod_take(run_part(m, p), R.LOOT_KILL, SPREAD_SEEDS[0], 0)
    try:
        M.until(m, lambda mm: [t["seed"] for t in things(mm, p) if t["kind"] == S.TK_POD]
                == [SPREAD_SEEDS[1]], "the first taken", guest=30.0)
    except M.MartyError:
        pass
    m.pause()
    try:
        th = things(m, p)
        note = RG.note(m, p)
    finally:
        m.run()
    left = [t for t in th if t["kind"] == S.TK_POD]
    if not check(len(left) == 1 and left[0]["seed"] == SPREAD_SEEDS[1]
                 and not left[0]["flags"] & S.TF_IN and left[0]["range"] >= S.POD_RAD << 4
                 and b"CARGO TAKEN" in note,
                 "%s: the first pod taken: things %r, note %r (want the second standing, "
                 "the ship NOT inside it, CARGO TAKEN)" % (tag, th, note)):
        return
    print("reguluspod: %s: two pods put back %d hu apart; the first taken, the ship %d hu "
          "from the second (outside its %d)" % (tag, round(dist), left[0]["range"],
                                               S.POD_RAD << 4), flush=True)
    exp2, how2, _ = R.pod_take(exp1, R.LOOT_KILL, SPREAD_SEEDS[1], 0)
    pod_ahead(m, p, 0, 300)
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 900))
    finally:
        m.run()
    try:
        M.until(m, lambda mm: not any(t["kind"] == S.TK_POD for t in things(mm, p)),
                "the second taken", guest=30.0)
    except M.MartyError:
        pass
    p.wait_ticks(4)
    run2 = run_part(m, p)
    check(not any(t["kind"] == S.TK_POD for t in things(m, p)) and not pods_of(run2)
          and how1 == how2 == R.PK_TAKEN and hold_of(run2) == hold_of(exp2),
          "%s: the second pod on the same visit: things %r, list %r, hold %r (want both "
          "taken, rrship.pod_take's hold %r)" % (tag, things(m, p), pods_of(run2),
                                                 hold_of(run2)[:6], hold_of(exp2)[:6]))
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
    finally:
        m.run()
    shot(m, tag, "1c-both-taken")
    print("reguluspod: %s: both pods taken on one visit, the list empty" % tag, flush=True)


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
        print("reguluspod: %s: ejected FOOD 4 - loot group 1, the pod thing %d born "
              "behind the ship" % (tag, pods[0]), flush=True)
        # 1a. the system's list: away and back - every step after is on the
        # pod PUT BACK
        list_round(m, p, tag)
        pods = [n for n, t in enumerate(things(m, p)) if t["kind"] == S.TK_POD]
        if not check(len(pods) == 1, "%s: no pod after the return: %r" % (tag, things(m, p))):
            return
        n = pods[0]
        run1 = run_part(m, p)
        # 1b. the pod on the scanner, beside the home station
        ck = RC.Cockpit(m, p, *CKP[tag])
        rng = radar(m, p, tag, True, ck)
        shot(m, tag, "1b-pod-radar")
        print("reguluspod: %s: the pod on the scanner: POD, RNG %s, its own blip" % (
            tag, RC.km_text(rng)), flush=True)
        # 2. the pod in view - a POI selected, out of nav mode (17.12.3)
        nv = NK.nav_now(m, p)
        other = 1 if nv.here == 0 else 0
        pod_ahead(m, p, n, 700, sel=other)
        p.wait_ticks(10)
        sc = rd(m, p, "SCENE", 0, 64)
        obj0 = sc[K["RRSC_OBJ"] + K["RRSO_MODEL"]]
        check(sc[K["RRSC_NOBJ"]] >= 1 and obj0 == K["RRMDL_POD"],
              "%s: FRAME's object 0 is model %d (want RRMDL_POD %d)" % (tag, obj0, K["RRMDL_POD"]))
        shot(m, tag, "2-pod-ahead")
        # 2b. nav mode keeps its S: the selection (17.12.5)
        nav_s(m, p, tag, other)
        # 3. S: the pod's scan - before the selection's (17.12.3)
        nv = NK.nav_now(m, p)
        check(nv.sel == other and not nv.flags & NK.N.NVF_OVERLAY,
              "%s: before S: the selection %d (want %d), overlay %d (want off)" % (
                  tag, nv.sel, other, nv.flags & NK.N.NVF_OVERLAY))
        NK.key(p, "KeyX", "X: scan the pod")
        p.wait_ticks(8)
        fm, sit, txt = panel(m, p)
        want = R.pod_lines(run1, 1, 0)
        check(fm == K["RRPF_CONSOLE"] and txt.startswith(b"CARGO POD\0")
              and all(w.encode() + b"\0" in txt for w in want) and "CR" in want[0],
              "%s: S's scan: form %d, %r (want CONSOLE, CARGO POD, %r)" % (
                  tag, fm, txt[:60], want))
        shot(m, tag, "3-pod-scan")
        NK.key(p, "KeyX", "X: put it away")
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
        p.wait_ticks(2)
        check(not pods_of(run_part(m, p)), "%s: the pod taken: still listed %r (19.10.5)"
              % (tag, pods_of(run_part(m, p))))
        check(hold_of(run2) == hold_of(exp) and loot_of(run2) == loot_of(exp)
              and how == R.PK_TAKEN and b"CARGO TAKEN" in note,
              "%s: the pick-up: hold %r loot %r note %r (want %r)" % (
                  tag, hold_of(run2)[:6], [r for r in loot_of(run2) if r[3]], note,
                  hold_of(exp)[:6]))
        shot(m, tag, "4-taken")
        radar(m, p, tag, False, ck)
        print("reguluspod: %s: the pod scanned (%s) and taken: CARGO TAKEN, the hold "
              "rrship.pod_take's" % (tag, want[0]), flush=True)
        # 4b. S out of nav mode: the local thing (17.12.3)
        local_scan(m, p, tag, ck)
        # 1c. two pods put back in one area lie apart (RR_SIMVER 48, Q113)
        spread(m, p, tag)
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
        # 6. two dots: the second eject's pod and a gunship in contact (17.12.4)
        two_dots(m, p, tag, ck)
        # 7. the debris field's scan (17.12.5)
        debris(m, p, tag, ck)


def breach(m, p, tag):
    """THE BREACH (H-S21, REGULUS-SPEC 19.5, RR_ABI 75): the flight's hull
    put just under two thirds, then just under one third, of its maximum
    (a paused write): each time SCR loses ONE SECTION - the hold and the
    ship record become rrship.breach_run's, the note HULL BREACH, FLT's
    block re-derived (RRSL_PSTAT taken) - then (19.5.2, Q65) WHAT IT LOST,
    rrship.breach_note, NOTE_BREACH_T ticks after the breach and for
    NOTE_LOST_T (20 ticks' slack each: the harness sees the breach a few
    polls late), and the inventory draws the cell as DMG (the shots)."""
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
        t0 = p.ticks()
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
        # 19.5.2 (Q65): HULL BREACH for NOTE_BREACH_T ticks, then WHAT IT LOST
        # (rrship.breach_note) for NOTE_LOST_T, then the line is NAV's again
        loss = (R.breach_note(lost, R.armoury_of(exp)) or "").encode()
        ph = {}

        def said(want, gone=False):
            # (the line says the text while RRSI_NOTE holds a serial: NAV's
            # note off leaves the text and zeroes the serial, nv_nclr)
            def f(mm):
                sc = p.block()["segs"]["SCENE"] << 4
                on = mm.read(sc + K["RRSI"] + K["RRSI_NOTE"], 1)[0]
                t = RG.note(mm, p).split(b"\0")[0] if on else b""
                if (t != want) if gone else (t == want):
                    ph["t"] = p.ticks()
                    return True
                return False
            return f
        try:
            M.until(m, said(loss), "the loss %r" % loss, guest=8.0)
            t1 = ph["t"]
            p.wait_ticks(6)             # (the line drawn: VID's round robin)
            shot(m, tag, "6b-lost%d" % (k + 1))
            M.until(m, said(loss, True), "the loss's end", guest=12.0)
            t2 = ph["t"]
        except M.MartyError as e:
            check(False, "%s: breach %d: %s (the note %r)" % (tag, k + 1, e.args[0][:60], RG.note(m, p)))
            return
        nb, nl = t1 - t0, t2 - t1
        check(abs(nb - N.NOTE_BREACH_T) <= 20 and abs(nl - N.NOTE_LOST_T) <= 20,
              "%s: breach %d: HULL BREACH %d ticks (want %d), %r %d (want %d)"
              % (tag, k + 1, nb, N.NOTE_BREACH_T, loss, nl, N.NOTE_LOST_T))
        NK.key(p, "KeyI", "I: the inventory, the breached section")
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the HOLD", 20.0)
        p.wait_ticks(8)
        shot(m, tag, "7-hold-breach%d" % (k + 1))
        NK.key(p, "KeyI", "I: close")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(4)
        print("reguluspod: %s: breach %d at hull %d of %d: lost %r, HULL BREACH %d ticks, "
              "then %r %d" % (tag, k + 1, hull, hmax, lost, nb, loss, nl), flush=True)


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
