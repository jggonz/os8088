#!/usr/bin/env python3
"""regulussalv - Regulus Run's SALVAGE KEY, WRECKS, BELTS and the RECYCLING
YARD by a real run (the row `regulus-salvage`; REGULUS-SPEC 12.10.9,
12.10.10 and 19.18.12; RR_ABI 96, RR_SIMVER 40) on the emulated 5150's CGA,
its lone Hercules and the XT's VGA, the game on its own clock.

A NEW RUN (2A17, the WREN), the home station LEFT; then:

  0. (RR_SIMVER 46, 12.10.10.1: the owner's report) WHAT A PLAYER MEETS
     AFTER A KILL - a fighter's field 200 m off: no offer, R says TOO FAR TO
     SALVAGE; 80 m off, among its drawn pieces and outside the old rule's
     radius: R:SALVAGE DEBRIS and R's load (RED: NOTHING TO SALVAGE, no
     offer);
  0b. (RR_SIMVER 47: the owner's Q181, Q182) A REAL KILL of a fighter whose
     pilot hailed: the hail goes with him (RED: KRAG C:ANSWER stood 15 s);
     the field has salvage whatever the draw - exactly field_born's flags,
     the WHOLE field or ONE load (RED: a miss left none and the field went
     with its explosion) - and R takes its loads until it is consumed;

  1. a gunship's DEBRIS FIELD with salvage put 50 m ahead and the ship
     stopped (one paused write - the harness's, not the game's: a kill's
     field is a draw away from holding salvage): the line offers R:SALVAGE
     DEBRIS and NOTHING is taken until R (RED: the automatic salvage of
     RR_ABI 95 would have); R: SCR's SALVAGE - the note SCRAP SALVAGED, the
     hold rrship.salvage_take's (SCRAP stacked), the field's load counted
     and its ANIMATION running; while it runs, the packet's salvage lines
     (ink INK_SALV) at frame ends equal rrsim.fx_salv for the state FLT drew
     from (SALV_SHOTS=dir keeps every second frame: the clip);
  2. the field's next loads, R each time the line offers one again, and the
     field CONSUMED at the last one's end; the hold the three loads' (11
     SCRAP);
  3. RED: a second field with the hold filled (a poke): R says HOLD FULL,
     and the field and its loads stay;
  3b. A WRECK (a POI of the record made a wreck, HERE, the local object
     250 m ahead - pokes): the line R:SALVAGE <NAME>, R: the hold
     rrship.work_take's (SCRAP), SCRAP SALVAGED, the TK_WORK thing's pieces
     equal to rrsim.fx_salv, its POD when the place's key leaves one; R
     again: NOTHING TO SALVAGE and the offer gone (the place WORKED in its
     run record). A BELT (another POI): R:MINE <NAME>, R: ROCK MINED, the
     hold work_take's (ROCK, no bonus);
  4. SELLING: the hold's first cell SCRAP 10 (a poke), STATION opened on
     the home station (the debug mailbox), SELL, Enter: the item's popup
     and nothing sold, Enter again: the credits up by 10 x
     rrship.sell_price there (19.12.2); then the cell ROCK 10 (a poke),
     Enter, Enter: 10 x ROCK's price; LEAVE; the station's name made YARDS in the system
     record (a poke), STATION again: STN's st_yard, the title's RECYCLER,
     and SELL pays 10 x the YARD's price for SCRAP - STN_NUM['yard']% of
     the ordinary - and ROCK's ordinary price.

    python3 tests/regulussalv.py [cga|herc|vga ...]   (SALV_SHOTS=DIR: the shots)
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
import regulusflight as RF                                  # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import regulusframe as RFR                                  # noqa: E402
import regulushold as RH                                    # noqa: E402
import reguluspod as RPOD                                   # noqa: E402
import reguluscockpit as RC                                 # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
Q = RPOD.Q
MACHINES = RPOD.MACHINES
FAILS = []
NK.FAILS = FAILS
RG.FAILS = FAILS
RPOD.FAILS = FAILS
FIELD = dict(trad=12, tseed=0x5A35, z=100)      # rrship.SALV_FIELD's, 50 m ahead


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulussalv: FAIL: " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("SALV_SHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        m.pause()                       # (the guest waits for the picture)
        try:
            wd, ht, data = m.fbuf(0)
        finally:
            m.run()
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def a_field(flags=S.TF_SALV):
    th = S.Rec(S.THING)
    th.tkind, th.tflags, th.tsrc, th.tage = S.TK_FIELD, flags, 1, 200
    th.trad, th.tseed = FIELD["trad"], FIELD["tseed"]
    th.T = [0, 0, FIELD["z"] << 8]
    th.tloot = th.tmodel = 0xFF
    th.trange = FIELD["z"]
    return th


def put_field(m, p, n):
    """Thing n made a salvage field 50 m ahead, the ship stopped, nothing
    selected - one paused write."""
    st = p.block()["segs"]["STATE"] << 4
    buf = bytearray()
    S._pack_into(buf, a_field(), S.THING)
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + Q["FS_thing"] + n * Q["FST_SIZE"], bytes(buf))
        m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], b"\xff")
    finally:
        m.run()


def put_thing(m, p, n, th, speed=0):
    """Thing n made `th` (rrsim's record), the ship at `speed`, nothing
    selected - one paused write."""
    st = p.block()["segs"]["STATE"] << 4
    buf = bytearray()
    S._pack_into(buf, th, S.THING)
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", speed))
        m.write(st + Q["FS_thing"] + n * Q["FST_SIZE"], bytes(buf))
        m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], b"\xff")
    finally:
        m.run()


def a_kill_field(flags, z, tage=255):
    """A FIGHTER's field (trad 8, rrsim.FIELD_RAD[0]) as a kill leaves it,
    aged `tage`, `z` hu ahead."""
    th = S.Rec(S.THING)
    th.tkind, th.tflags, th.tsrc, th.tage = S.TK_FIELD, flags, 0, tage
    th.trad, th.tseed = S.FIELD_RAD[0], 0x1234
    th.T = [0, 0, z << 8]
    th.tloot = th.tmodel = 0xFF
    th.trange = z
    return th


def edge_leg(m, p, tag):
    """0. (RR_SIMVER 46, 12.10.10.1; the owner's report, 2026-12-08: "R says
    nothing to salvage, even though I'm in front of a debris field - and no
    note for a key to press") WHAT A PLAYER MEETS AFTER A KILL. A fighter's
    field 80 m off (160 hu: among its drawn pieces, outside the old rule's
    trad << 4 = 128) with its salvage: the line offers R:SALVAGE DEBRIS and R
    takes a load (RED: the TF_IN rule said NOTHING TO SALVAGE and offered
    nothing); the same field 200 m off: R says TOO FAR TO SALVAGE and the
    line offers nothing; a kill's field that rolled NO salvage, still in its
    explosion: gone at EXPL_T (RED: it stood, drawn, a target, answering
    NOTHING TO SALVAGE)."""
    run0 = RPOD.run_part(m, p)
    put_thing(m, p, 0, a_kill_field(S.TF_SALV, 400))
    p.wait_ticks(8)
    check(not RG.note(m, p).startswith(b"R:"), "%s: a field 200 m off: the line offers %r"
          % (tag, RG.note(m, p)))
    press_r(m, p, tag, "R: 200 m off")
    try:
        M.until(m, lambda mm: b"TOO FAR TO SALVAGE" in RG.note(mm, p), "TOO FAR", guest=5.0)
    except M.MartyError:
        pass
    check(b"TOO FAR TO SALVAGE" in RG.note(m, p) and RPOD.hold_of(RPOD.run_part(m, p))
          == RPOD.hold_of(run0), "%s: R 200 m off: note %r (want TOO FAR TO SALVAGE, nothing "
          "taken)" % (tag, RG.note(m, p)))
    p.wait_ticks(10)
    shot(m, tag, "0a-too-far")
    p.wait_ticks(N_NOTE_T())
    th = a_kill_field(S.TF_SALV, 160)
    put_thing(m, p, 0, th)
    ok = offer(m, p, b"R:SALVAGE DEBRIS", tag)
    p.wait_ticks(12)
    shot(m, tag, "0b-offer-80m")
    press_r(m, p, tag, "R: 80 m off")
    try:
        M.until(m, lambda mm: RPOD.hold_of(RPOD.run_part(mm, p)) != RPOD.hold_of(run0),
                "the load at 80 m", guest=10.0)
    except M.MartyError:
        pass
    want, how, u = R.salvage_take(run0, th)
    check(ok and how == R.SV_TAKEN and RPOD.hold_of(RPOD.run_part(m, p)) == RPOD.hold_of(want),
          "%s: a fighter's field 80 m off: the hold %r (want rrship.salvage_take's %r: %d "
          "SCRAP), note %r" % (tag, RPOD.hold_of(RPOD.run_part(m, p))[:8],
                               RPOD.hold_of(want)[:8], u, RG.note(m, p)))
    shot(m, tag, "0c-salvaged-80m")
    try:
        M.until(m, lambda mm: not any(t["kind"] for t in things(mm, p)),
                "the one-load field consumed", guest=10.0)
    except M.MartyError:
        check(False, "%s: the field's last load taken, the field stands: %r" % (tag, things(m, p)))
    RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), bytes(R.hold_bytes(RPOD.hold_of(run0))))
    p.wait_ticks(N_NOTE_T())
    print("regulussalv: %s: a fighter's field 80 m off offered and salvaged (%d SCRAP), 200 m "
          "off TOO FAR TO SALVAGE" % (tag, u), flush=True)
    kill_leg(m, p, tag)


def lcg_back(s):
    """rrsim draw()'s LCG one step back: the seed before s."""
    return ((s - 13849) * pow(25173, -1, 0x10000)) & 0xFFFF


def kill_leg(m, p, tag):
    """0b. (RR_SIMVER 47, 12.10.10.2; the owner's Q181 and Q182) A REAL
    KILL. A fighter spawned 450 m ahead with KRAG flying it, pinned at hull
    1: its hail raised (KRAG C:ANSWER); the player's fire kills it, and
    (a) THE HAIL GOES with it - the line no longer offers C:ANSWER (RED: it
    stood its 15 s); (b) its field has SALVAGE whatever the draw - flags
    exactly field_born's for the seed the guest's draws left (tseed, the
    LCG stepped back: the salvage draw), the WHOLE field or ONE load (RED:
    a missed draw left no TF_SALV and the field went with its explosion);
    (c) put 80 m ahead, R takes its loads until it is CONSUMED, as many as
    rrsim.salv_loads less those born "taken"."""
    import rrtext
    stl = p.block()["segs"]["STATE"] << 4
    hka = (p.block()["segs"]["SCENE"] << 4) + K["RRSL"] + K["RRSL_HK"]

    def hk(mm):                     # THE HAIL HELD (SCR's link: kind, entry,
        return bytes(mm.read(hka, 3))   # raised) - the note's text is not
                                        # cleared when its key moves on
    o = K["RRST_NAV"] + S.nvb()["SPAWN"]
    M.heap_read(m, lambda mm: mm.write(
        stl + o, struct.pack(S.SPAWN_FMT, 1, 0, 0, 0, 0, 0, 900, S.PILOT_KRAG)),
        "the spawn record")
    M.until(m, lambda mm: mm.read(stl + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
            "the spawn taken", guest=10.0)

    def pin(mm):
        fl = mm.read(stl + S.offs_of("flags"), 1)[0]
        mm.write(stl + S.offs_of("flags"), bytes([fl | S.SF_FROZEN]))
        mm.write(stl + S.offs_of("espeed"), struct.pack("<hh", 0, 0))
        mm.write(stl + S.offs_of("E"), struct.pack("<3h", 0, 0, 0))
        mm.write(stl + S.offs_of("eshield"), struct.pack("<HH", 0, 1))
        mm.write(stl + Q["FS_pspeed"], struct.pack("<h", 0))
    M.heap_read(m, pin, "the enemy pinned")
    name = S.PILOT_NAMES[S.PILOT_KRAG].encode()
    try:
        M.until(m, lambda mm: hk(mm)[0] == rrtext.TK_PIRATE and hk(mm)[2]
                and RG.note(mm, p).startswith(name + b" C:ANSWER"), "the pilot's hail",
                guest=10.0)
    except M.MartyError:
        pass
    hail = RG.note(m, p).rstrip(b"\0")
    hailed = check(hk(m)[0] == rrtext.TK_PIRATE and hk(m)[2] and hail == name + b" C:ANSWER",
                   "%s: the fighter's pilot raised no hail: held %r, the line %r"
                   % (tag, hk(m), hail))
    shot(m, tag, "0d-hail")
    m.key("Space", down=True, up=False)
    try:
        M.until(m, lambda mm: mm.read(stl + S.offs_of("thing"), 1)[0] == S.TK_FIELD,
                "the kill: a field", guest=30.0)
    except M.MartyError:
        pass
    finally:
        m.key("Space", down=False, up=True)
    raw = bytes(m.read(stl + Q["FS_thing"], Q["FST_SIZE"]))
    if not check(raw[Q["FST_tkind"]] == S.TK_FIELD, "%s: the fighter killed: no field (%r)"
                 % (tag, things(m, p))):
        return
    th = S.Rec(S.THING)
    th.trad = raw[Q["FST_trad"]]
    th.tseed = struct.unpack_from("<H", raw, Q["FST_tseed"])[0]
    whole = (lcg_back(th.tseed) >> 8) < S.SALV_CH[0]
    want = S.TF_SALV | (S.TF_CARGO if th.tseed >> 8 < S.CARGO_CH[0] else 0) | \
        (0 if whole else (S.salv_loads(th) - 1) << 3)
    got = raw[Q["FST_tflags"]] & ~(S.TF_IN | S.TF_ANIM) & 0xFF
    check(got == want and th.trad == S.FIELD_RAD[0],
          "%s: the kill's field: flags %02Xh trad %d (want field_born's %02Xh for tseed "
          "%04Xh: the %s, trad %d)" % (tag, got, th.trad, want, th.tseed,
                                       "WHOLE field" if whole else "ONE load", S.FIELD_RAD[0]))
    p.wait_ticks(8)
    if hailed:
        check(hk(m) == bytes(3), "%s: the pilot killed, his hail (%r) stands: held %r"
              % (tag, hail, hk(m)))
    shot(m, tag, "0e-killed")
    try:
        M.until(m, lambda mm: not mm.read(stl + S.offs_of("flags"), 1)[0] & S.SF_ENEMY,
                "the encounter over", guest=10.0)
    except M.MartyError:
        pass
    n_loads = S.salv_loads(th) - ((want & S.TF_LOADS) >> 3)
    sz = Q["FST_SIZE"]
    for n, t in enumerate(things(m, p)):
        if t["kind"] == S.TK_POD:
            M.heap_read(m, lambda mm, n=n: mm.write(stl + Q["FS_thing"] + n * sz, bytes(sz)),
                        "the kill's pod away")
    M.heap_read(m, lambda mm: (
        mm.write(stl + Q["FS_thing"] + Q["FST_T"], b"".join(
            struct.pack("<i", v << 8)[:3] for v in (0, 0, 160))),
        mm.write(stl + Q["FS_pspeed"], struct.pack("<h", 0))), "the field 80 m ahead")
    took = 0
    for k in range(4):
        if not any(t["kind"] == S.TK_FIELD for t in things(m, p)):
            break
        if not offer(m, p, b"R:SALVAGE DEBRIS", tag, guest=10.0):
            break
        press_r(m, p, tag, "R: the kill's load %d" % (k + 1))
        try:
            M.until(m, lambda mm: things(mm, p)[0]["flags"] & S.TF_ANIM, "the load", guest=5.0)
        except M.MartyError:
            break
        took += 1
        try:
            M.until(m, lambda mm: not things(mm, p)[0]["flags"] & S.TF_ANIM
                    or things(mm, p)[0]["kind"] != S.TK_FIELD, "its animation", guest=10.0)
        except M.MartyError:
            break
        p.wait_ticks(3)
    check(took == n_loads and not any(t["kind"] == S.TK_FIELD for t in things(m, p)),
          "%s: the kill's field: %d loads taken, things %r (want %d and the field consumed)"
          % (tag, took, things(m, p), n_loads))
    shot(m, tag, "0f-kill-consumed")
    print("regulussalv: %s: a fighter killed - its pilot's hail (%r) gone, its field the %s "
          "(flags %02Xh), %d load(s) taken and the field consumed"
          % (tag, hail, "WHOLE field" if whole else "ONE load", got, took), flush=True)


def N_NOTE_T():
    import rrnav as N
    return N.NOTE_T + 4


def at_frame_end(m, p, frames=1):
    """STATE and SCENE at the frame loop's end (FRAME's packet is the state's)."""
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": RC.frame_end()}])
    try:
        for _ in range(frames):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
        d = p.block()
        raw = bytes(m.read(d["segs"]["STATE"] << 4, S.STATE_SIZE))
        sc = bytes(m.read(d["segs"]["SCENE"] << 4, 1024))
    finally:
        m.breakpoints([])
        m.run()
    return S.unpack_into(S.Rec(S.STATE), S.STATE, raw), sc


def anim_check(m, p, tag, g, frames=10, clip=None, name="clip"):
    """While a load's animation runs: the packet's INK_SALV lines equal
    rrsim.fx_salv's at each frame end. -> frames compared with pieces."""
    seen = 0
    for k in range(frames):
        st, sc = at_frame_end(m, p)
        nl = sc[K["RRSC_NLINE"]]
        gl = [list(struct.unpack_from("<4hB", sc, K["RRSC_LINE"] + j * K["RRSC_LINESZ"]))
              for j in range(nl)]
        got = [ln[:4] for ln in gl if ln[4] == S.INK_SALV]
        want = []
        for th in st.thing:
            if th.tkind in (S.TK_FIELD, S.TK_WORK) and th.tflags & S.TF_ANIM:
                S.fx_salv(st, th, g, lambda ln, ink: want.append(ln))
        room = 8 - sum(1 for ln in gl if ln[4] != S.INK_SALV)
        if not check(got == want[:room], "%s: the salvage's pieces at frame %d (tick %d): %r, "
                     "rrsim.fx_salv %r" % (tag, k, st.tick, got, want)):
            return seen
        seen += bool(want)
        if clip is not None and k % 2 == 0:
            shot(m, tag, "%s-%03d" % (name, clip[0]))
            clip[0] += 1
    return seen


def stn_addr(name):
    """A bss byte's offset as STN's listing assembled it into an instruction
    (`mov byte [st_yard], 0`: C6 06 lo hi)."""
    import re
    for ln in open(os.path.join(ROOT, "build", "rrstn.lst"), errors="replace"):
        mm = re.match(r"\s*\d+ [0-9A-F]{8} [0-9A-F]+\[([0-9A-F]{4})\]", ln)
        if mm and re.search(r"\[%s\]" % re.escape(name), ln):
            v = mm.group(1)
            return int(v[2:] + v[:2], 16)
    raise KeyError(name)


def things(m, p):
    return RPOD.things(m, p)


def press_r(m, p, tag, what):
    NK.key(p, "KeyR", what)


def offer(m, p, text, tag, guest=25.0):
    """The line reads `text` - after a station's raised hail, which comes
    first and stands 15 s (NVP_HLIFE)"""
    try:
        M.until(m, lambda mm: RG.note(mm, p).rstrip(b"\0").startswith(text), text.decode(),
                guest=guest)
    except M.MartyError:
        pass
    return check(RG.note(m, p).rstrip(b"\0").startswith(text),
                 "%s: the line %r (want %r)" % (tag, RG.note(m, p), text))


def place(m, p, tag, kind, poi):
    """POI `poi` of the system record made a `kind` (IA_SALVAGE), HERE, and
    the local object put 250 m ahead with no bump, the ship stopped - pokes."""
    import rrnav as N
    sy = K["RRST_SYS"] + 16 + 16 * poi
    RG.state_poke(m, p, sy + 5, bytes([kind]))
    RG.state_poke(m, p, sy + 12, bytes([N.IA_SALVAGE]))
    st = p.block()["segs"]["STATE"] << 4
    m.pause()
    try:
        m.write(st + Q["FS_pspeed"], struct.pack("<h", 0))
        m.write(st + Q["FS_L"], bytes([0, 0, 0, 0, 0, 0, 0, 500 & 0xFF, 500 >> 8]))
        m.write(st + Q["FS_lbump"], struct.pack("<H", 0))
        m.write(st + K["RRST_NAV"] + S.nvb()["HERE"], bytes([poi]))
        m.write(st + K["RRST_NAV"] + S.nvb()["SEL"], b"\xff")
    finally:
        m.run()


def work_leg(m, p, tag, g):
    """3b: a WRECK salvaged, its pod; a BELT mined."""
    import rrnav as N
    sy = bytes(RG.state_read(m, p, K["RRST_SYS"], 512))
    seed, npoi = struct.unpack_from("<H", sy, 10)[0], sy[3]
    hs = R.first_station(sy)
    cand = [j for j in range(npoi) if j != hs]
    wk = next((j for j in cand if R.work_pod(N.K_WRECK, R.work_key(seed, j))), cand[0])
    bl = next(j for j in cand if j != wk)
    nb = 16 + 16 * npoi + 8 * sy[4] + 16 * sy[5]
    for kind, j, word, note, it in ((N.K_WRECK, wk, b"SALVAGE", b"SCRAP SALVAGED", R.I_SCRAP),
                                    (N.K_BELT, bl, b"MINE", b"ROCK MINED", R.I_ROCK)):
        name = sy[nb + 8 * j:nb + 8 * j + 8].split(b"\0")[0]
        place(m, p, tag, kind, j)
        if not offer(m, p, b"R:" + word + b" " + name, tag):
            shot(m, tag, "7-%s-no-offer" % word.decode().lower())
            return
        p.wait_ticks(12)
        shot(m, tag, "7-%s-offer" % word.decode().lower())
        run0 = RPOD.run_part(m, p)
        pods0 = sum(1 for t in things(m, p) if t["kind"] == S.TK_POD)
        want, how, u, pod = R.work_take(run0, kind, seed, j)
        press_r(m, p, tag, "R: %s" % word.decode())
        try:
            M.until(m, lambda mm: note in RG.note(mm, p), note.decode(), guest=5.0)
        except M.MartyError:
            pass
        said = RG.note(m, p)
        seen = anim_check(m, p, tag, g, 10, [0], "8-%s-taken" % word.decode().lower())
        check(seen >= 3, "%s: %s: the animation drew in only %d frames" % (tag, word, seen))
        run1 = RPOD.run_part(m, p)
        th = things(m, p)
        check(how == R.SV_TAKEN and RPOD.hold_of(run1) == RPOD.hold_of(want)
              and note in said,
              "%s: %s: hold %r (want %r: %d %s), note %r" % (
                  tag, word, RPOD.hold_of(run1)[:8], RPOD.hold_of(want)[:8], u,
                  R.ITEMS[it]["name"], said))
        check(sum(1 for t in th if t["kind"] == S.TK_POD) - pods0 == int(pod),
              "%s: %s: things %r (want %s)" % (tag, word, th, "a POD" if pod else "no pod"))
        p.wait_ticks(64)
        th = things(m, p)
        check(not any(t["kind"] == S.TK_WORK for t in th),
              "%s: %s: the animation's thing still there: %r" % (tag, word, th))
        press_r(m, p, tag, "R again")
        p.wait_ticks(4)
        h2 = RPOD.hold_of(RPOD.run_part(m, p))
        check(h2 == RPOD.hold_of(run1) and b"NOTHING TO SALVAGE" in RG.note(m, p),
              "%s: %s again: note %r, the hold changed %r (want NOTHING TO SALVAGE)" % (
                  tag, word, RG.note(m, p), h2 != RPOD.hold_of(run1)))
        p.wait_ticks(80)
        check(not RG.note(m, p).startswith(b"R:"), "%s: %s worked, the line still offers: %r"
              % (tag, word, RG.note(m, p)))
        if kind == N.K_BELT:                    # the ROCK in the hold (I)
            NK.key(p, "KeyI", "the inventory")
            p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "HOLD", 20.0)
            p.wait_ticks(8)
            shot(m, tag, "9-hold-rock")
            NK.key(p, "KeyI", "back")
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
            p.wait_ticks(4)
        print("regulussalv: %s: %s %s: %d %s, %s; again NOTHING TO SALVAGE" % (
            tag, word.decode(), name.decode(), u, R.ITEMS[it]["name"],
            "a pod" if pod else "no pod"), flush=True)
    st = p.block()["segs"]["STATE"] << 4          # (HERE the station again)
    m.write(st + K["RRST_NAV"] + S.nvb()["HERE"], bytes([hs]))
    RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), bytes(2 * R.CELLS))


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
        g, _ = RFR.geometry(m, p)
        edge_leg(m, p, tag)
        # 1. the first load: offered, nothing taken without the key, then R
        run0 = RPOD.run_part(m, p)
        put_field(m, p, 0)
        offer(m, p, b"R:SALVAGE DEBRIS", tag)
        p.wait_ticks(12)            # (VID draws the line's cells over frames)
        shot(m, tag, "0-offer")
        p.wait_ticks(30)
        check(RPOD.hold_of(RPOD.run_part(m, p)) == RPOD.hold_of(run0),
              "%s: salvage taken with no key" % tag)
        press_r(m, p, tag, "R: salvage")
        try:
            M.until(m, lambda mm: b"SCRAP SALVAGED" in RG.note(mm, p), "SCRAP SALVAGED", guest=5.0)
        except M.MartyError:
            pass
        said = RG.note(m, p)        # (a timed note: the line offers the next load after it)
        clip = [0]
        seen = anim_check(m, p, tag, g, 12, clip)
        try:
            M.until(m, lambda mm: RPOD.hold_of(RPOD.run_part(mm, p)) != RPOD.hold_of(run0),
                    "the first load", guest=20.0)
        except M.MartyError as e:
            check(False, "%s: no salvage: %s - things %r, note %r, the link SALV %r" % (
                tag, e.args[0][:40], things(m, p), RG.note(m, p),
                RPOD.rd(m, p, "SCENE", K["RRSL"] + K["RRSL_SALV"], 1)))
            shot(m, tag, "1-not-salvaged")
            return
        exp, how, u = R.salvage_take(run0, a_field(S.TF_SALV | S.TF_IN))
        run1 = RPOD.run_part(m, p)
        th = things(m, p)
        check(how == R.SV_TAKEN and RPOD.hold_of(run1) == RPOD.hold_of(exp)
              and b"SCRAP SALVAGED" in said
              and (th[0]["kind"] != S.TK_FIELD or (th[0]["flags"] & S.TF_LOADS) >> 3 == 1),
              "%s: the first load (%d SCRAP): hold %r (want %r), note %r, the field %r" % (
                  tag, u, RPOD.hold_of(run1)[:8], RPOD.hold_of(exp)[:8], said, th[0]))
        check(seen >= 3, "%s: the animation drew in only %d frames" % (tag, seen))
        print("regulussalv: %s: a load of %d SCRAP, SCRAP SALVAGED, the animation equal to "
              "rrsim.fx_salv in %d frames" % (tag, u, seen), flush=True)
        # 2. the next loads, the field consumed (SALV_SHOTS: the clip goes on,
        # a frame in two, about ten seconds of the game)
        if os.environ.get("SALV_SHOTS"):
            for _ in range(70):
                st, _sc = at_frame_end(m, p, 2)
                shot(m, tag, "clip-%03d" % clip[0])
                clip[0] += 1
                if not st.thing[0].tkind:
                    break
        for _ in range(S.salv_loads(a_field()) - 1):      # R as the line offers
            offer(m, p, b"R:SALVAGE DEBRIS", tag, guest=20.0)
            press_r(m, p, tag, "R: the next load")
        try:
            M.until(m, lambda mm: not any(t["kind"] for t in things(mm, p)),
                    "the field consumed", guest=30.0)
        except M.MartyError as e:
            check(False, "%s: the field not consumed: %s - things %r" % (tag, e.args[0][:40],
                                                                     things(m, p)))
        want, fld = run0, a_field(S.TF_SALV | S.TF_IN)
        for k in range(S.salv_loads(fld)):
            want, how, _ = R.salvage_take(want, fld)
            fld.tflags += 8
        run2 = RPOD.run_part(m, p)
        check(RPOD.hold_of(run2) == RPOD.hold_of(want),
              "%s: three loads: hold %r (want %r)" % (tag, RPOD.hold_of(run2)[:8],
                                                      RPOD.hold_of(want)[:8]))
        shot(m, tag, "2-consumed")
        print("regulussalv: %s: the field's three loads in the hold, the field consumed" % tag,
              flush=True)
        # 3. RED: a full hold - HOLD FULL, the field stays
        h = RPOD.hold_of(run2)
        mask = R.CLASSES[0]["mask"]
        full = bytearray()
        for i, (it, c) in enumerate(h):
            if mask >> i & 1 and not it:
                it, c = R.I_ORE, 10
            elif it == R.I_SCRAP:
                c = 10
            full += bytes([it, c])
        RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), bytes(full))
        put_field(m, p, 0)
        offer(m, p, b"R:SALVAGE DEBRIS", tag)
        press_r(m, p, tag, "R: a full hold")
        try:
            M.until(m, lambda mm: b"HOLD FULL" in RG.note(mm, p), "HOLD FULL", guest=10.0)
        except M.MartyError:
            pass
        p.wait_ticks(20)
        th = things(m, p)
        check(b"HOLD FULL" in RG.note(m, p) and th[0]["kind"] == S.TK_FIELD
              and th[0]["flags"] & S.TF_SALV and not th[0]["flags"] & (S.TF_LOADS | S.TF_ANIM),
              "%s: a full hold: note %r, the field %r (want HOLD FULL, the field untouched)"
              % (tag, RG.note(m, p), th[0]))
        shot(m, tag, "3-hold-full")
        RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), bytes(2 * R.CELLS))
        st_ = p.block()["segs"]["STATE"] << 4      # (the field gone: a clean area)
        m.write(st_ + Q["FS_thing"], bytes(Q["FST_SIZE"] * 2))
        # 3b. A WRECK salvaged, a BELT mined
        work_leg(m, p, tag, g)
        # 4. SELLING at the home station, then at a YARD
        lst = RH.Lst()
        sel = lst.bss("st_sel")
        popu = lst.bss("st_popu")
        yard_at = stn_addr("st_yard")
        sold = []
        for yard in (False, True):
            if yard:
                sy = bytearray(RG.state_read(m, p, K["RRST_SYS"], 512))
                hs = R.first_station(bytes(sy))
                np_, nz, ne = sy[3], sy[4], sy[5]
                nb = 16 + 16 * np_ + 8 * nz + 16 * ne + 8 * hs
                sy[nb:nb + 8] = b"YARDS\0\0\0"
                RG.state_poke(m, p, K["RRST_SYS"] + nb, bytes(sy[nb:nb + 8]))
            hb = bytearray(RG.state_read(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), 2 * R.CELLS))
            c0 = R.inv_first(mask)
            c1 = R.inv_step(mask, c0, "right")
            hb[2 * c0:2 * c0 + 2] = bytes([R.I_SCRAP, 10])
            hb[2 * c1:2 * c1 + 2] = bytes([R.I_ROCK, 10])
            RG.state_poke(m, p, K["RRST_RUN"] + R.run3_at("run_hold"), bytes(hb))
            sc = p.block()["segs"]["SCENE"] << 4
            m.write(sc + K["RRSL"] + K["RRSL_HOLD"], b"\x02")
            m.write(sc + K["RRSL"] + K["RRSL_STN"], b"\x00")
            p.command("mode", K["RRMO_STATION"])
            p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
                   "STATION (the mailbox)", 20.0)
            p.wait_ticks(8)
            seg = p.block()["slots"]["M4"][0]
            sy = RG.state_read(m, p, K["RRST_SYS"], 512)
            node = RG.state_read(m, p, K["RRST_RUN"] + R._G().run_at("run_node"), 1)[0]
            home = RG.state_read(m, p, K["RRST_RUN"] + R._G().run_at("run_gal") + 1, 1)[0]
            stn = R.sys_station(sy, 0, node, home)
            gy = m.read((seg << 4) + yard_at, 1)[0]
            check(bool(gy) == yard and stn["yard"] == yard,
                  "%s: STN's st_yard %d, rrship's yard %r (want %r)" % (tag, gy, stn["yard"], yard))
            shot(m, tag, "4-%s-menu" % ("yard" if yard else "station"))
            while m.read((seg << 4) + sel, 1)[0] < R.M_SELL:
                NK.key(p, "ArrowDown", "to SELL")
                p.wait_ticks(2)
            while m.read((seg << 4) + sel, 1)[0] > R.M_SELL:
                NK.key(p, "ArrowUp", "to SELL")
                p.wait_ticks(2)
            NK.key(p, "Enter", "SELL: the cells")
            p.wait_ticks(6)
            shot(m, tag, "5-%s-sell" % ("yard" if yard else "station"))
            cr0 = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
            # (Moved by the keymap, REGULUS-SPEC 19.12.2: on SELL's grid
            # Enter opens the item's POPUP - its value on the glass - and
            # with it up a second Enter SELLS; one Enter sells nothing.)
            sell_two(m, p, tag, seg, popu, "the SCRAP", cr0)
            cr1 = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
            unit = R.sell_price(stn, R.I_SCRAP)
            sold.append(unit)
            check(cr1 - cr0 == 10 * unit, "%s: SELL 10 SCRAP at %s: credits %d -> %d (want +%d, "
                  "%d a unit)" % (tag, stn["name"], cr0, cr1, 10 * unit, unit))
            shot(m, tag, "6-%s-sold" % ("yard" if yard else "station"))
            NK.key(p, "ArrowRight", "the ROCK's cell")      # ROCK: the market's
            p.wait_ticks(4)
            shot(m, tag, "6r-%s-rock" % ("yard" if yard else "station"))
            sell_two(m, p, tag, seg, popu, "the ROCK", cr1)
            cr2 = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
            ur = R.sell_price(stn, R.I_ROCK)
            check(cr2 - cr1 == 10 * ur and ur == R.sell_price(dict(stn, yard=False), R.I_ROCK),
                  "%s: SELL 10 ROCK at %s: credits %d -> %d (want +%d, %d a unit, no yard's rate)"
                  % (tag, stn["name"], cr1, cr2, 10 * ur, ur))
            shot(m, tag, "6r-%s-sold" % ("yard" if yard else "station"))
            NK.key(p, "Escape", "the menu")
            p.wait_ticks(4)
            NK.key(p, "Escape", "LEAVE")
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
            p.wait_ticks(6)
        check(len(sold) == 2 and sold[1] == sold[0] * R.STN_NUM["yard"] // 100,
              "%s: the yard's unit %r against the station's (want %d%%)" % (
                  tag, sold, R.STN_NUM["yard"]))
        print("regulussalv: %s: SCRAP sold at %d CR a unit at the station, %d at the YARD; "
              "ROCK at its ordinary price at both" % (tag, *sold), flush=True)


def sell_two(m, p, tag, seg, popu, what, cr):
    """SELL's grid, the cursor on a stack (REGULUS-SPEC 19.12.2): Enter
    opens the item's popup and sells nothing; with it up Enter sells"""
    NK.key(p, "Enter", "%s: the popup" % what)
    p.wait_ticks(6)
    up = m.read((seg << 4) + popu, 1)[0]
    c = struct.unpack_from("<I", RG.run_block(m, p), R.run3_at("run_credits"))[0]
    check(up != 0 and c == cr, "%s: SELL's Enter on %s: the popup %d, credits %d -> %d "
          "(want the popup up, nothing sold yet)" % (tag, what, up, cr, c))
    shot(m, tag, "5p-popup-%s" % what.split()[-1].lower())
    NK.key(p, "Enter", "sell %s" % what)
    p.wait_ticks(6)
    up = m.read((seg << 4) + popu, 1)[0]
    check(up == 0, "%s: SELL's second Enter on %s left the popup %d up" % (tag, what, up))


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    want = sys.argv[1:] or [t for t, _ in MACHINES]
    for tag, machine in MACHINES:
        if tag in want:
            try:
                one(tag, machine)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulussalv: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulussalv: OK")


if __name__ == "__main__":
    main()
