#!/usr/bin/env python3
"""regulusskirmrun.py - QUICK SKIRMISH AFTER A RUN (REGULUS-SPEC 18.26.5; the
row `regulus-skirmish-after-run`).

    python3 tests/regulusskirmrun.py

The owner, on real images (2026-12-10): "Quick Skirmish in Regulus goes to
the desktop for a moment, before loading me into regulus at last port (not
into a skirmish, the station hails me)". SETUP's flight is REGULUS by design
(18.26.5) and LASTPORT hails there on a fresh launch too; what was wrong is
that the flight carried the RUN the player had just left - STATE's RUN block
stays when a run goes to the title (it is saved, and CONTINUE copies it in
again), and the cockpit's CR and CGO fields, STN and NAV read it whatever
the scenario's flags say: CR 500 and CGO 2/4 at LASTPORT, the player's run.

And the owner again (2026-12-11, a brand-new regulus360, no save): "I just
tried to start a skirmish, and I'm spawned at LASTPORT - no skirmish" - the
title's FIRST action QUICK SKIRMISH, KITE against PICKET; and, of the fix
that put the prototype fight areas back on SETUP's row, "That is wrong, we
should have taken those out of the game ... The current, final state should
be a fight in a random position inside either REGULUS, or a generated
system" (REGULUS-SPEC 18.26.5, the ruling).

One boot, the 5150's CGA, by keys throughout (two pokes where named):

  0. THE OWNER'S PATH, cold: QUICK SKIRMISH first, YOU Left (KITE), T x3
     (the PLAYER TIER 3: SHL's sh_ptier, the YOU row's hint 'TIER 3' -
     REGULUS-SPEC 18.26.5.1), ENEMY
     Right x3 (PICKET), T x2 (its TIER 2: SHL's sh_tier, the ENEMY row's
     hint 'TIER 2' - REGULUS-SPEC 26.11, RR_ABI 170), Enter: mode SYSTEM in REGULUS with RRSNF_SKIRM (no
     RUN, no GEN), KITE v PICKET in the scenario; NAV in OPEN SPACE (here
     FFh, no local object) at `rrnav.skirm_place(REGULUS, the scenario's
     seed)` - not LASTPORT, not any POI; FLT's flags SYS | SKIRM | ENEMY,
     the enemy a PICKET AT TIER 2 (the scenario's RRSN_AREA bits 5-7, the
     block's etier, its hull and speed rrsim.new_state's 'picket.t2')
     inside 3 km, hostile; the player's ship rrsim.new_system('kite',
     ptier=3)'s (turn, speed, shield, hull, energy, JINK, the gun) and the
     RUN block rrship.skirm_run's (the record, JINK - no run: no magic, no
     CROWNS). FS_result poked WON: RESULT (the fight's
     end FROZEN, FSF_SKIRM - a SYSTEM flight's would dissolve), Enter:
     SETUP; Enter again: another skirmish, at ANOTHER place (another
     seed), the PLAYER TIER still 3; Esc: SETUP, Up to the YOU row and T
     on to TIER 5 and once more: STOCK again (sh_ptier 0; 12.7.5.3); G on the
     KITE (STOCK: nothing else fits), Right (CORSAIR), G through its guns
     and back to STOCK, a class change resets it (18.26.5.1's GUN,
     2026-12-16: gun_keys); Esc: the title;
     Between the first skirmish's check and the poke: the fight flown
     546 ticks (15 s) - SCR's hail (nv_hk) empty and the message line free
     of C:ANSWER throughout (REGULUS-SPEC 18.26.5 5, the owner 2026-12-13:
     "I'm getting HAILED in QUICK SKIRMISH");
  1. NEW RUN (WREN, VANCE, the hub's START RUN): docked; its arrival's pages
     by Esc, LEAVE (the launch, the run's first save) - SYSTEM;
  2. Esc, Y: the title. The positive control - STATE's RUN block is the
     run's ('RN', its CROWNS not 0), so the check below is not vacuous;
  3. Down, Enter: SETUP; Enter: the SETUP flight (the skirmish, SYSTEM |
     SKIRM): the scenario no run (RRSNF_RUN clear) and EVERY byte of the RUN block 0 - what a
     fresh launch's SETUP flight has. And NO RETURN DOOR on the way (the
     owner, 2026-12-10: the desktop for 2.8-4.1 s): the run lent the
     composer's home (13.2.2; the control: 'RX' there at the title), and
     the SETUP flight's other ship RECLAIMS it INSIDE the bracket - the
     composer read there under LOADING... ('RR' in the home after) - so
     the bracket's entry count (RRI_DOORS) is the title's;
  4. Esc (SETUP), Esc (the title), CONTINUE: the run again from its save -
     'RN', the same CROWNS: the flight took nothing from the slot.

Red (by hand, 2026-12-13): SCR's two RRSNF_SKIRM tests in nv_hupd taken
out - step 0's watch reads nv_hk RRT_TK_PIRATE at its first look and
'<NAME> C:ANSWER' on the line from ~36 ticks.

Red (by hand, 2026-12-11): the tree before 40779d21e (SHL's Enter a
SYSTEM flight from the first station, no RRSNF_SKIRM) - step 0 reads NAV at
LASTPORT, no enemy, flags 09.

Red (by hand, 2026-12-10): SHL's `call sh_runz` in SETUP's Enter taken out -
step 3 reads the run's block ('RN', 500 CROWNS) in the SETUP flight. And
`rr_ckpose`'s `call rr_sinrm` made `stc` (every kernel takes the old return
door for the composer): step 3's door check fails, one door more.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, HERE)
os.chdir(REPO)
import os88ui            # noqa: E402
import os88marty as M    # noqa: E402
import rrprobe           # noqa: E402
import regulusnavkeys as NK  # noqa: E402
import rrnav as N        # noqa: E402
import rrsim as S        # noqa: E402

K = rrprobe.K
FAILS = []
CREDITS = K["RRRN_CREDITS"]


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok


def key(p, k, ticks=10):
    M.keystroke(p.m, k)
    p.wait_ticks(ticks)


def run_block(m, p):
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return bytes(mm.read((seg << 4) + K["RRST_RUN"], K["RRRN_SIZE"]))
    return M.heap_read(m, rd, "STATE's RUN block")


def scen_flags(m, p):
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return mm.read((seg << 4) + K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
    return M.heap_read(m, rd, "STATE's scenario")


def shl_byte(m, p, sym):
    import regulusgen as RG
    name, _, add = sym.partition("+")   # ('label+n': n bytes past it)
    off = RG._maps()[1][name] + int(add or 0)

    def rd(mm):
        seg = p.block()["slots"]["M1"][0]
        return mm.read((seg << 4) + off, 1)[0]
    return M.heap_read(m, rd, "SHL's " + sym)


def ck_head(m, p):
    """the composer's home's first two bytes: 'RR' the composer, 'RX'
    (RRCK_LENT) THE RUN'S RAM (REGULUS-SPEC 13.2.2)"""
    import regulusgen as RG
    ck = RG.bss_off("build/regulus.lst", r"\[rr_ckds\]")
    m.pause()
    try:
        seg = struct.unpack("<H", p.spine_read(ck, 2))[0]
        return bytes(m.read(seg << 4, 2))
    finally:
        m.run()


def magic_credits(rb):
    return rb[K["RRRN_MAGIC"]:K["RRRN_MAGIC"] + 2], struct.unpack_from("<I", rb, CREDITS)[0]


def in_mode(p, mode, what, guest=60.0):
    try:
        p.wait(lambda d: d["bracket"] and d["mode"] == mode, what, guest)
    except M.MartyError:
        pass
    return check(p.block()["mode"] == mode and p.block()["bracket"],
                 "%s (mode %d)" % (what, p.block()["mode"]))


TIER = 2                            # (26.11) SETUP's ENEMY TIER, by T twice
PTIER = 3                           # (18.26.5.1) SETUP's PLAYER TIER, by T x3


def skirmish(m, p, what):
    """SETUP's Enter has started a flight: STATE at a frame's end checked as
    REGULUS-SPEC 18.26.5's SKIRMISH in REGULUS, KITE v PICKET -> its place"""
    if not in_mode(p, K["RRMO_SYSTEM"], what + ": mode SYSTEM"):
        return None
    p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
    p.wait_ticks(20)
    st, nv, d, raw = NK.whole(m, p)
    sc = raw[K["RRST_SCEN"]:K["RRST_SCEN"] + 8]
    fl = sc[K["RRSN_FLAGS"]]
    seed = struct.unpack_from("<H", sc, K["RRSN_SEED"])[0]
    want = N.skirm_place(N.REGULUS, seed)
    pois = [N.ppos(q) for q in N.REGULUS["pois"]]
    lp = pois[[q["name"] for q in N.REGULUS["pois"]].index("LASTPORT")]
    check(sc[K["RRSN_PLAYER"]] == 1 and sc[K["RRSN_ENEMY"]] & 0x1F == 4
          and fl & (K["RRSNF_SYS"] | K["RRSNF_SKIRM"]) == K["RRSNF_SYS"] | K["RRSNF_SKIRM"]
          and not fl & (K["RRSNF_RUN"] | K["RRSNF_GEN"]),
          "%s: the scenario KITE v PICKET (player %d, enemy %d: want 1, 4), flags %02X "
          "(want SYS | SKIRM, no RUN, no GEN)" % (what, sc[K["RRSN_PLAYER"]],
                                                   sc[K["RRSN_ENEMY"]] & 0x1F, fl))
    P = tuple(nv.P)
    check(nv.here == 0xFF and P == want and P not in pois and not st.lkind,
          "%s: in REGULUS in OPEN SPACE - NAV here %d, P %r (want FFh, rrnav.skirm_place "
          "of seed %04X %r; LASTPORT is %r), the local object kind %d (want none)"
          % (what, nv.here, P, seed, want, lp, st.lkind))
    tier = sc[K["RRSN_AREA"]] >> K["RRSNA_TSH"]
    check(tier == TIER and st.etier == TIER,
          "%s: SETUP's TIER - the scenario's area byte %02X (bits 5-7 %d), the enemy's "
          "etier %d (want %d: REGULUS-SPEC 26.11)" % (what, sc[K["RRSN_AREA"]], tier,
                                                    st.etier, TIER))
    ref = S.new_state("kite", "picket.t%d" % TIER, seed)
    check(st.flags & (S.SF_SYS | S.SF_SKIRM | S.SF_ENEMY | S.SF_CIVIL)
          == S.SF_SYS | S.SF_SKIRM | S.SF_ENEMY and st.ehull == ref.ehull
          and st.estat.speed_max == ref.estat.speed_max
          and st.pstat.hull_max == ref.pstat.hull_max and 0 < st.range < 6000,
          "%s: the fight BEGUN - flags %02X (want SYS | SKIRM | ENEMY, not CIVIL), the "
          "enemy's hull %d top speed %d (a PICKET's: %d, %d), the player's hull %d (a "
          "KITE's: %d), range %d hu (want inside 3 km)"
          % (what, st.flags, st.ehull, st.estat.speed_max, ref.ehull,
             ref.estat.speed_max, st.pstat.hull_max, ref.pstat.hull_max, st.range))
    import rrship as R
    rb = run_block(m, p)
    want = R.skirm_run(1, PTIER, len(rb))
    nz = sum(1 for a, b in zip(rb, want) if a != b)
    check(nz == 0, "%s: no run - the RUN block is rrship.skirm_run's (the PLAYER TIER %d's "
          "record): %d bytes differ" % (what, PTIER, nz))
    pr = S.new_system("kite", ptier=PTIER).pstat
    f = lambda ps: (ps.turn_rate, ps.speed_max, ps.shield_max, ps.hull_max, ps.energy_max,
                    ps.profile, ps.w[0].dmg, ps.w[0].cool, ps.w[1].dmg)
    check(f(st.pstat) == f(pr), "%s: the player flies the PLAYER TIER %d - turn, speed, "
          "shield, hull, energy, profile, the gun's damage and cool, the missile's damage "
          "%r (rrsim.new_system('kite', ptier=%d): %r)" % (what, PTIER, f(st.pstat), PTIER,
                                                           f(pr)))
    return P


def gun_keys(m, p):
    """(18.26.5.1's GUN, 2026-12-16) the YOU row's G: on a KITE (whose GUN
    mount takes nothing but its stock FLINT) G stays STOCK and the hint
    names FLN; Right x1 (CORSAIR): G steps rrship.skirm_gunsel's guns in
    order (sh_pgun, the hint's label), the last G back to STOCK; and a class
    change (Left) puts the GUN back to STOCK. (Its flight: t_regulus_save's
    shl_ptier runs SETUP's Enter on every class, gun and three tiers.)"""
    import rrship as R
    lab = lambda: bytes(shl_byte(m, p, "sh_s_shyou+%d" % k) for k in (7, 8, 9)).decode()
    key(p, "KeyG", 8)
    check(shl_byte(m, p, "sh_pgun") == 0 and lab() == "FLN",
          "0. G on a KITE: sh_pgun %d (want 0: nothing else fits), the hint's gun %r (FLN)"
          % (shl_byte(m, p, "sh_pgun"), lab()))
    key(p, "ArrowRight", 8)             # KITE -> CORSAIR
    want = R.skirm_gunsel(R.CLASS_NAMES.index("CORSAIR"))
    got = []
    for w in want[:3]:
        key(p, "KeyG", 8)
        got.append((shl_byte(m, p, "sh_pgun"), lab()))
    check(got == [(w, R.WEAPONS[w]["label"]) for w in want[:3]],
          "0. G x3 on a CORSAIR: %r (want %r)"
          % (got, [(w, R.WEAPONS[w]["label"]) for w in want[:3]]))
    for _ in want[3:]:
        key(p, "KeyG", 8)
    key(p, "KeyG", 8)
    check(shl_byte(m, p, "sh_pgun") == 0 and lab() == "FLN",
          "0. G past the CORSAIR's last gun: STOCK (sh_pgun %d, the hint %r)"
          % (shl_byte(m, p, "sh_pgun"), lab()))
    key(p, "KeyG", 8)
    key(p, "ArrowLeft", 8)              # CORSAIR -> KITE: the GUN STOCK again
    check(shl_byte(m, p, "sh_pgun") == 0,
          "0. a class change puts the GUN back to STOCK: sh_pgun %d" % shl_byte(m, p, "sh_pgun"))


def no_hail(m, p, what, ticks=546):
    """REGULUS-SPEC 18.26.5 5 (the owner, 2026-12-13: "I'm getting HAILED in
    QUICK SKIRMISH"): the skirmish flown on `ticks` ticks (15 s, a hail's
    whole life) - every ~half second SCR's held hail (nv_hk) empty and the
    message line free of C:ANSWER. Red before the fix: SCR raised the
    pirate's hail on CONTACT's rise, the skirmish's first tick (nv_hk
    RRT_TK_PIRATE, the line '<NAME> C:ANSWER' 36 ticks on)"""
    import regulusgen as RG
    hk = RG.bss_off("build/rrscr.lst", r"mov \[nv_hk\], bx")
    seen, bad, t, res = 0, [], 0, 0
    while t < ticks:
        if p.block()["mode"] != K["RRMO_SYSTEM"]:
            break                       # (the fight over: RESULT)
        k = RG.scr_read(m, p, hk, 2)
        line = RG.note(m, p)
        if k is not None:
            seen += 1
            if k != b"\0\0" or b"C:ANSWER" in line:
                bad.append("tick +%d: nv_hk %s, the line %r" % (t, k.hex(), line.rstrip(b"\0")))
        p.wait_ticks(18)
        t += 18
    res = M.heap_read(m, lambda mm: mm.read((p.block()["segs"]["STATE"] << 4)
                                             + S.offs_of("result"), 1)[0], "FS_result")
    check(not bad and seen >= 6 and t >= 72,
          "%s: flown %d ticks (%d looks; the fight %s): no hail held or on the line - "
          "a skirmish is its fight (REGULUS-SPEC 18.26.5 5)%s"
          % (what, t, seen, S.RES_NAMES[res] if res < len(S.RES_NAMES) else res,
             "" if not bad else ": " + "; ".join(bad[:3])))


def main():
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img",
                     machine="os8088_5150_cga_gla", quick=True, verbose=False) as ui:
        m = ui.m
        w = ui.path("B:/REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"], "TITLE", 60.0)
        p.wait_ticks(20)
        # 0. the owner's path, cold: QUICK SKIRMISH first, KITE against PICKET
        if shl_byte(m, p, "sh_tsel") == 0:
            key(p, "ArrowDown")
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_SETUP"], "0. QUICK SKIRMISH, cold: SETUP"):
            return
        p.wait_ticks(12)
        key(p, "ArrowLeft", 8)          # YOU: CORSAIR -> KITE
        for _ in range(PTIER):          # (18.26.5.1) T: the PLAYER TIER
            key(p, "KeyT", 8)
        check(shl_byte(m, p, "sh_ptier") == PTIER
              and shl_byte(m, p, "sh_s_shyou+5") == ord("0") + PTIER,
              "0. T x%d on the YOU row: SHL's sh_ptier %d, the hint's digit %r (want 'TIER %d')"
              % (PTIER, shl_byte(m, p, "sh_ptier"), chr(shl_byte(m, p, "sh_s_shyou+5")), PTIER))
        key(p, "ArrowDown", 8)          # ENEMY: GUNSHIP -> PICKET
        for _ in range(3):
            key(p, "ArrowRight", 8)
        for _ in range(TIER):           # (26.11) T: the ENEMY's TIER
            key(p, "KeyT", 8)
        check(shl_byte(m, p, "sh_tier") == TIER
              and shl_byte(m, p, "sh_s_shtier") == ord("T")
              and shl_byte(m, p, "sh_s_shtier+5") == ord("0") + TIER,
              "0. T x%d on the ENEMY row: SHL's sh_tier %d, the hint's digit %r (want %d, "
              "'TIER %d')" % (TIER, shl_byte(m, p, "sh_tier"),
                              chr(shl_byte(m, p, "sh_s_shtier+5")), TIER, TIER))
        M.keystroke(m, "Enter")
        p1 = skirmish(m, p, "0. QUICK SKIRMISH")
        if p1 is None:
            return
        no_hail(m, p, "0. QUICK SKIRMISH")
        if p.block()["mode"] != K["RRMO_SYSTEM"]:   # (killed while it flew:
            check(False, "0. the skirmish ended in the hail's watch (mode %d): the "
                  "rest of the row needs it flying" % p.block()["mode"])
            return
        M.heap_read(m, lambda mm: mm.write(
            (p.block()["segs"]["STATE"] << 4) + S.offs_of("result"),
            bytes([S.RES_WON])), "FS_result")
        if not in_mode(p, K["RRMO_RESULT"], "0. the fight won: RESULT (FROZEN, not "
                       "dissolved: FSF_SKIRM)", 30.0):
            return
        p.wait_ticks(10)
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_SETUP"], "0. RESULT's Enter: SETUP"):
            return
        p.wait_ticks(12)
        M.keystroke(m, "Enter")
        p2 = skirmish(m, p, "0. QUICK SKIRMISH again")
        if p2 is None:
            return
        check(p2 != p1, "0. the second skirmish at another place: %r, the first %r"
              % (p2, p1))
        M.keystroke(m, "Escape")        # (a SYSTEM flight's Esc: SETUP)
        if not in_mode(p, K["RRMO_SETUP"], "0. Esc: SETUP"):
            return
        p.wait_ticks(12)
        for _ in range(3):              # (18.26.5.1) the YOU row, T: STOCK
            if shl_byte(m, p, "sh_row") == 0:
                break
            key(p, "ArrowUp", 8)
        import rrship as _RS            # (12.7.5.3: the PLAYER TIER 0 STOCK..5)
        seen = []
        for _ in range(_RS.SKIRM_TIER_MAX - PTIER + 1):
            key(p, "KeyT", 8)
            seen.append(shl_byte(m, p, "sh_ptier"))
        check(seen == list(range(PTIER + 1, _RS.SKIRM_TIER_MAX + 1)) + [0],
              "0. the YOU row's T after TIER %d: %s, then STOCK (sh_ptier %r)"
              % (PTIER, ', '.join('TIER %d' % g for g in range(PTIER + 1, _RS.SKIRM_TIER_MAX + 1)), seen))
        gun_keys(m, p)
        M.keystroke(m, "Escape")
        if not in_mode(p, K["RRMO_TITLE"], "0. Esc: the title"):
            return
        p.wait_ticks(20)
        if shl_byte(m, p, "sh_tsel") != 0:
            key(p, "ArrowUp")
        # 1. a run: NEW RUN as WREN with VANCE, START RUN on the hub
        for k in ("Enter", "Tab", "Enter", "ArrowDown", "ArrowDown"):
            key(p, k, 12)
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_STATION"], "1. NEW RUN docked"):
            return
        for _ in range(4):              # the arrival's pages, then LEAVE
            key(p, "Escape", 10)
            if p.block()["mode"] == K["RRMO_SYSTEM"]:
                break
        if not in_mode(p, K["RRMO_SYSTEM"], "1. LEAVE: the run flying"):
            return
        p.wait_ticks(30)
        # 2. the title: the run's block is still STATE's (the control)
        M.keystroke(m, "Escape")        # LEAVE? Y/N (the flight paused)
        M.keystroke(m, "KeyY")
        if not in_mode(p, K["RRMO_TITLE"], "2. Esc, Y: the title"):
            return
        p.wait_ticks(20)
        mg, cr = magic_credits(run_block(m, p))
        if not check(mg == b"RN" and cr != 0, "2. the control: STATE's RUN block at the title "
                     "is the run's (magic %r, %d CROWNS)" % (mg, cr)):
            return
        hd = ck_head(m, p)
        check(hd == struct.pack("<H", K["RRCK_LENT"]), "2. the control: the composer's "
              "home is THE RUN'S RAM at the title (%r, want 'RX'), so the next "
              "composition must reclaim it" % hd)
        # 3. QUICK SKIRMISH: SETUP, and its flight
        if shl_byte(m, p, "sh_tsel") == 0:
            key(p, "ArrowDown")
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_SETUP"], "3. QUICK SKIRMISH: SETUP"):
            return
        p.wait_ticks(12)
        doors0 = p.cache()["doors"]
        M.keystroke(m, "Enter")
        if not in_mode(p, K["RRMO_SYSTEM"], "3. SETUP's Enter: the flight"):
            return
        p.wait_ticks(40)
        doors1 = p.cache()["doors"]
        hd = ck_head(m, p)
        check(doors1 == doors0 and hd == b"RR", "3. SETUP's Enter took NO return "
              "door - the composer read inside the bracket (doors %d -> %d, the "
              "home %r: want 'RR')" % (doors0, doors1, hd))
        fl = scen_flags(m, p)
        check(not fl & K["RRSNF_RUN"] and fl & K["RRSNF_SYS"] and fl & K["RRSNF_SKIRM"],
              "3. the SETUP flight is a SKIRMISH in a system and no run (flags %02X)" % fl)
        rb = run_block(m, p)
        mg2, cr2 = magic_credits(rb)
        nz = sum(1 for b in rb if b)
        check(nz == 0, "3. the SETUP flight's RUN block is empty, as a fresh launch's: "
              "%d of %d bytes not 0 (magic %r, %d CROWNS)" % (nz, len(rb), mg2, cr2))
        # 4. the run is still the slot's: CONTINUE flies it again
        key(p, "Escape", 12)            # (a SYS flight's Esc: SETUP at once)
        if not in_mode(p, K["RRMO_SETUP"], "4. Esc: SETUP"):
            return
        M.keystroke(m, "Escape")
        if not in_mode(p, K["RRMO_TITLE"], "4. Esc: the title"):
            return
        p.wait_ticks(20)
        if shl_byte(m, p, "sh_tsel") != 0:
            key(p, "ArrowUp")
        M.keystroke(m, "Enter")         # CONTINUE (the slot is live)
        try:
            p.wait(lambda d: d["bracket"] and d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_STATION"]),
                   "CONTINUE flying", 60.0)
        except M.MartyError:
            pass
        p.wait_ticks(20)
        mg3, cr3 = magic_credits(run_block(m, p))
        check(mg3 == b"RN" and cr3 == cr,
              "4. CONTINUE: the run again (magic %r, %d CROWNS, was %d)" % (mg3, cr3, cr))


if __name__ == "__main__":
    main()
    print("regulusskirmrun: %s" % ("OK" if not FAILS else "%d FAILED" % len(FAILS)))
    sys.exit(1 if FAILS else 0)
