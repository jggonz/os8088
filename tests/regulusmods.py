#!/usr/bin/env python3
"""regulusmods - Regulus Run's RESIDENT MODULES, the RETURN DOOR with a
flight going on, and the renderer DELTAS, on the emulated 5150 with CGA and
with a lone Hercules and on the XT's VGA (docs/REGULUS-SPEC.md 7.4, 7.5, 6,
17.17; the nav plan's `regulus-nav-mods`).

Every module lives in its own SLOT since RR_ABI 70 (the module cache is
gone), read by the door's fill and resident from then on: this machine's
alternates a part each, and since RR_ABI 87 (7.6) FLT, NAV, SCR and SHL,
SND, STN as the two GROUPS - the flight half and the shell half, a read
each - STN with them (the cockpit composer has a home of its own, so
nothing displaces STN and no run's entry reads it back). This row holds
the guest to that:

  0. THE LOADS AS READ (RR_ABI 49, 7.5, 87): at the first door every module
     the spine puts into a slot (a breakpoint where rr_cread, DBG's, or
     rr_gread, THE DOOR's reads' - a base, a delta added to it, THE IMAGE's
     modules, 7.6 - has the image at ES:0, CX bytes) is the BUILT module
     byte for byte:
     this machine's VID and R3D builds - on these three machines DELTAS
     against VIDH and R3DH (`rr3dh`), the base - FLT, NAV, SCR, SHL, SND,
     STN, DBG;
  1. the first door: one door, no miss, no eviction; every module of
     this machine RESIDENT in its slot (RRDB_SRES), STN too; every PIN
     slot's IMAGE, as INIT left it, snapshotted at the bracket's entry (a
     breakpoint on rr_main);
  2. SYSTEM (NAV and SCR RESIDENT in M2 and M3: no part read, no miss), DBG
     loaded into X1 and out again; the HOLD: STN RESIDENT, no door, no part
     read (RR_ABI 87); an INVENTORY session (the cursor
     moved, I closes) and a STATION session (RRSL_HOLD 2, the menu's cursor
     moved, Esc leaves), neither reading a part;
     after them STN's image in M4 is its BUILT image byte for byte (the
     spine's ds_cell and context block aside): STN writes nothing into
     itself, so INIT on the image EXIT left is INIT on a pristine one, the
     PIN rule (RR_ABI 70); the game on its OWN clock for a while - the sim
     tick T and NAV's place read at a frame's end;
  3. a FORCED MISS: slot M4 emptied and STN evicted (RRMB_EVICT: the
     eviction counted, STN no longer resident); RRMB_EVICT of an alternate
     (this machine's VID and R3D builds) REFUSED with RRE_NOMOD;
  4. the HOLD again: RRE_AGAIN, THE RETURN DOOR - a miss, a door, ONE part
     read (the shell half: SHL, SND and STN with it), STN back in M4 and
     resident; RRDF_RESUME clear in the bracket,
     RRDB_ERR 0; and back in SYSTEM the flight CONTINUED: the sim tick past
     T (a fresh setup is tick 1), NAV's place and the station still where
     they were;
  5. Esc out of the bracket and Enter again: a door that reads NO part,
     misses nothing, answers every PIN module from its slot (RRI_CRES) -
     and whose PIN images after INIT are byte for byte the first door's
     (bar the spine's own ds_cell and context block): INIT on the image a
     used EXIT left is INIT on a pristine one, the rule that lets a module
     be resident (REGULUS-SPEC 7.4) - R3D's build's image among them
     (RR_ABI 36), on CGA, a lone Hercules and VGA: the flight drew with
     it, and its EXIT (r3_exit, tools/rrsites.py's table) put back every
     site it patched. Red: r3_exit's walk skipped fails R3D's image;
  6. (between 4 and 5) after the return door - a flight, every EXIT, a
     door, INIT again - and DBG loaded again: NAV's, SCR's, STN's and
     DBG's images in their slots are their BUILT images byte for byte (the
     spine's ds_cell and context block aside), and nothing was read for DBG.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrbudget                                             # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
ADAPTERS = (("cga", "os8088_5150_cga_gla", "CGA"),
            ("herc", "os8088_5150_herc_gla", "lone Hercules"),
            ("vga", "os8088_xt_vga", "VGA, EGA"))
RRMODS = ("rrvid", "rrvidc", "rrvp", "rr3dh", "rr3dc", "rr3dp", "rr3dk",
          "rrflt", "rrsnd", "rrshl", "rrdbg", "rrnav", "rrscr", "rrstn")
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusmods: FAIL %s" % msg, flush=True)
    return cond


def resident(tag, what, c, mine):
    """Every module of this machine RESIDENT in its slot (RR_ABI 87: STN
    too - nothing displaces it)."""
    bad = [(rrprobe.MODS.get(e["id"]), e["held"]) for e in c["dir"]
           if e["id"] in mine and not e["held"]]
    return check(not bad, "%s: %s: residency wrong (module, resident): %s - "
                 "slots %s" % (tag, what, bad, c["sres"]))


PINSLOTS = ("V", "W1", "W2", "M1", "S")


def pin_images(m, p, c):
    """{slot: (id, image bytes)} of every PIN slot holding a PIN module."""
    pin = {e["id"] for e in c["dir"] if e["pin"]}
    d = p.block()
    out = {}
    for s in PINSLOTS:
        seg, mid = d["slots"][s]
        if seg and mid in pin:
            image = struct.unpack_from("<H", bytes(m.readseg(seg, K["RRH_IMAGE"],
                                                             2)))[0]
            out[s] = (mid, bytes(m.readseg(seg, 0, image)))
    return out


def at_entry(m, p, press):
    """`press`, then stop at the bracket's entry (rr_main: every INIT of
    the door done, no frame run) -> the PIN images there."""
    off = rrbench_lstoff(os88build.at("build/regulus.lst"), "rr_main")
    m.breakpoints([{"type": "execseg", "seg": M.pkg_seg(m, p.win),
                    "off": off}])
    press()
    st = m.wait_stop(limit=180.0)
    try:
        if not check(st == "breakpoint", "the door never reached rr_main "
                     "(%r)" % st):
            return {}
        return pin_images(m, p, p.cache())
    finally:
        m.breakpoints([])
        m.run()


def rrbench_lstoff(lst, label):
    import rrbench
    return rrbench.lstoff(lst, label)


def local_off(lst, proc, label):
    """The offset of `proc`'s local `label` (".st") in the spine's listing."""
    import re
    Ls = open(lst, errors="replace").read().split("\n")
    i = [n for n, ln in enumerate(Ls) if re.search(r"(^|\s)%s:" % proc, ln)][0]
    for j in range(i + 1, len(Ls)):
        if re.search(r"(^|\s)%s:" % re.escape(label), Ls[j]):
            for l2 in Ls[j:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(proc + label)


def built():
    """{module id: its built image} off build/rr*.bin."""
    out = {}
    for n in RRMODS:
        pth = os88build.at("build/%s.bin" % n)
        if not os.path.exists(pth):
            continue                            # (rrdbg: a debug build's)
        b = open(pth, "rb").read()
        if b[:4] == b"RRM1":
            out[b[K["RRH_ID"]]] = b
    return out


def first_door(m, p, press, tag):
    """`press`, and every part rr_cread reads into a slot captured where
    its image is whole (rr_cread's .st: ES:0, CX bytes - a DELTA's runs
    added), then on to the bracket's entry (rr_main) -> (the loads as
    read {id: bytes}, the PIN images there)."""
    lst = os88build.at("build/regulus.lst")
    seg = M.pkg_seg(m, p.win)
    st = local_off(lst, "rr_cread", ".st")
    gres = local_off(lst, "rr_gread", ".res")
    entry = rrbench_lstoff(lst, "rr_main")
    m.breakpoints([{"type": "execseg", "seg": seg, "off": st},
                   {"type": "execseg", "seg": seg, "off": gres},
                   {"type": "execseg", "seg": seg, "off": entry}])
    press()
    loads = {}
    try:
        while True:
            w = m.wait_stop(limit=180.0)
            if not check(w == "breakpoint", "%s: the door never reached "
                         "rr_main (%r)" % (tag, w)):
                return loads, {}
            r = m.regs()
            if r["ip"] == entry:
                return loads, pin_images(m, p, p.cache())
            img = bytes(m.readseg(r["es"], 0, r["cx"]))
            loads[img[K["RRH_ID"]] if len(img) > 8 else 0] = img
            m.run()
    finally:
        m.breakpoints([])
        m.run()


def same_as_built(tag, what, got, want):
    """`got` an image in a slot, `want` the built one: equal but for the
    spine's ds_cell and context block -> the offsets that differ. (STN's
    and TLK's bss PART A, zeros in their images, is gone with THE FRONT:
    REGULUS-SPEC 19.13.4, all of STN's bss past its image.)"""
    if len(got) != len(want):
        return ["length %d, built %d" % (len(got), len(want))]
    ctx = struct.unpack_from("<H", want, K["RRH_CTX"])[0]
    d = ["%04X" % i for i in range(len(want)) if got[i] != want[i]
         and not K["RRH_DS"] <= i < K["RRH_DS"] + 2
         and not ctx <= i < ctx + K["RRC_SIZE"]]
    return d[:12] + (["..."] if len(d) > 12 else [])


def shl_templates():
    """The image offsets of the '?' placeholders in SHL's SETUP hint templates
    (sh_s_shyou, sh_s_shtier, sh_s_shseed: REGULUS-SPEC 7.4's PIN rule, the
    note of 2026-12-18) - sh_f_shint writes EVERY one of them before every
    draw of the bar, so what an EXIT leaves there is never read: INIT on that
    image gives what it gives on a pristine one. Only those bytes; any other
    byte of SHL's that differs is still the failure. Read off SHL's listing."""
    import re
    out = set()
    pat = re.compile(r"^\s*\d+ ([0-9A-F]{8}) \S+\s+(sh_s_sh(?:you|tier|seed)): "
                     r"db '([^']*)'")
    for ln in open(os88build.at("build/rrshl.lst")):
        mm = pat.match(ln)
        if mm:
            base = int(mm.group(1), 16)
            out.update(base + i for i, ch in enumerate(mm.group(3)) if ch == "?")
    if len(out) != 4 + 1 + 4:
        raise SystemExit("regulusmods: SHL's hint templates' placeholders: %d "
                         "found in rrshl.lst (want 9)" % len(out))
    return out


def differ(a, b):
    """{slot: [offsets]} where two PIN images differ, the spine's own words
    (ds_cell, the context block) aside - and SHL's hint templates'
    placeholders (shl_templates)."""
    out = {}
    tpl = shl_templates()
    for s, (mid, ia) in a.items():
        if s not in b or b[s][0] != mid or len(b[s][1]) != len(ia):
            out[s] = ["another module"]
            continue
        ib = b[s][1]
        ctx = struct.unpack_from("<H", ia, K["RRH_CTX"])[0]
        skip = tpl if mid == K["RRM_SHL"] else ()
        d = [i for i in range(len(ia)) if ia[i] != ib[i]
             and not K["RRH_DS"] <= i < K["RRH_DS"] + 2
             and not ctx <= i < ctx + K["RRC_SIZE"] and i not in skip]
        if d:
            out[s] = ["%04X" % i for i in d[:12]] + (["..."] if len(d) > 12
                                                     else [])
    return out


def stn_built(tag, what, m, p, bins):
    """STN's image in slot M4 (after its EXIT) against its BUILT image."""
    b = bins[K["RRM_STN"]]
    c = p.cache()
    if not check(c["sres"]["M4"] == K["RRM_STN"], "%s: %s: STN is not "
                 "resident in M4 (slots %s)" % (tag, what, c["sres"])):
        return
    got = bytes(m.readseg(p.m4seg, 0, len(b)))
    bad = same_as_built(tag, "STN", got, b)
    check(not bad, "%s: STN in M4 %s is not its built image: %s "
          "(REGULUS-SPEC 7.4: a resident module's INIT must take the image "
          "its EXIT left - no state in initialised data, no self-patch "
          "left behind)" % (tag, what, bad))


def hold_by_link(m, p, which):
    """RRSL_HOLD (what STN opens: 1 the hold, 2 the station), as SCR's I and
    a dock write it."""
    sc = p.block()["segs"]["SCENE"] << 4
    m.pause()
    m.write(sc + K["RRSL"] + K["RRSL_HOLD"], bytes([which]))
    m.run()


def one(tag, machine, label):
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        bins = built()
        loads, img0 = first_door(m, p, lambda: m.key("Enter"), tag)
        mine = {K[n] for n in dict(rrbudget.MACHINES)[label]} | {
            K[n] for n in ("RRM_FLT", "RRM_SND", "RRM_SHL", "RRM_NAV",
                           "RRM_SCR", "RRM_STN") + (("RRM_DBG",) if DEBUG
                                                    else ())}
        want = mine
        check(set(loads) == want, "%s: the first door read %s, not %s (STN "
              "with the shell half: RR_ABI 87; the pages and the core STN's own again: 146)"
              % (tag, sorted(rrprobe.MODS.get(i, i) for i in loads),
                 sorted(rrprobe.MODS.get(i, i) for i in want)))
        for mid, img in sorted(loads.items()):
            bad = img != bins.get(mid)
            check(not bad, "%s: %s as read into its slot is not its built "
                  "image (%d bytes, built %d; first difference at %s) - a "
                  "DELTA that does not rebuild it (REGULUS-SPEC 7.5)"
                  % (tag, rrprobe.MODS.get(mid, mid), len(img),
                     len(bins.get(mid, b"")),
                     next(("%04X" % i for i in range(min(len(img), len(
                         bins.get(mid, b"")))) if img[i] != bins[mid][i]),
                          "the end")))
        print("regulusmods: %s: the first door read %d parts, each its built "
              "module byte for byte: %s" % (tag, len(loads), ", ".join(
                  rrprobe.MODS.get(i, str(i)) for i in sorted(loads))),
              flush=True)
        d = p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        c = p.cache()
        check(c["doors"] == 1 and c["misses"] == 0 and c["evicts"] == 0,
              "%s: the first door: doors %d, misses %d, evictions %d"
              % (tag, c["doors"], c["misses"], c["evicts"]))
        resident(tag, "after the first door", c, mine)
        check(len(img0) == 5, "%s: the PIN slots at the bracket's entry: %s "
              "(V, W1, W2, M1, S: R3D is resident since RR_ABI 36)"
              % (tag, sorted(img0)))
        reads0 = c["reads"]
        # 2 SYSTEM, NAV and SCR resident, on the game's own clock
        p.wait_ticks(5)
        NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        # (SETUP's Enter is a skirmish, REGULUS-SPEC 18.26.5: the station
        # flight poked)
        d = NK.station_flight(m, p)
        c = p.cache()
        check(c["reads"] == reads0 and c["misses"] == 0,
              "%s: SYSTEM with NAV and SCR resident: parts read %d -> %d, "
              "misses %d" % (tag, reads0, c["reads"], c["misses"]))
        if DEBUG:                               # DBG used, then out (F10's)
            r = p.command("load", K["RRM_DBG"])
            p.wait_ticks(10)
            r2 = p.command("unload", K["RRS_X1"])
            check(r[0] == 0 and r2[0] == 0, "%s: DBG loaded (%04X) and "
                  "unloaded (%04X)" % (tag, r[0], r2[0]))
        else:                                   # a release package: no DBG
            check(K["RRM_DBG"] not in [e["id"] for e in c["dir"]],
                  "%s: the release package's directory has a DBG row - it "
                  "is a debug package's alone (REGULUS-SPEC 16)" % tag)
        # the HOLD: STN RESIDENT since the first door (RR_ABI 87: the
        # composer has a home of its own) - no door, nothing read
        hold_by_link(m, p, 1)
        r = p.mode("HOLD", guest=60.0)
        d = p.wait(lambda d: d["mode"] == K["RRMO_HOLD"] and d["bracket"]
                   and d["slots"]["M4"][1] == K["RRM_STN"], "STN in M4", 60.0)
        p.m4seg = d["slots"]["M4"][0]
        c = p.cache()
        check(r == 0 and c["misses"] == 0 and c["doors"] == 1
              and c["reads"] == reads0,
              "%s: the first HOLD: RRMB_MODE answered %04X; misses %d, doors "
              "%d, parts read %d -> %d (want 0, 0, 1, nothing: STN resident, "
              "RR_ABI 87)" % (tag, r, c["misses"], c["doors"], reads0,
                              c["reads"]))
        resident(tag, "after the first HOLD", c, mine)
        reads1 = c["reads"]
        p.wait_ticks(5)                         # AN INVENTORY SESSION
        for k in ("ArrowRight", "ArrowDown", "ArrowLeft"):
            NK.key(p, k, "the hold's cursor")
            p.wait_ticks(3)
        NK.key(p, "KeyI", "I closes the hold")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(5)
        stn_built(tag, "after an inventory session", m, p, bins)
        hold_by_link(m, p, 2)                   # A STATION SESSION
        r = p.mode("STATION")
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1]
               == K["RRM_STN"], "the STATION", 30.0)
        p.wait_ticks(5)
        for k in ("ArrowDown", "ArrowDown", "ArrowUp"):
            NK.key(p, k, "the station's cursor")
            p.wait_ticks(3)
        NK.key(p, "Escape", "Esc leaves the station")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(5)
        c = p.cache()
        check(r == 0 and c["reads"] == reads1 and c["misses"] == 0,
              "%s: the STATION from STN's slot (still loaded there: SYSTEM "
              "leaves M4 as it is): RRMB_MODE answered %04X, parts read %d -> "
              "%d, misses %d" % (tag, r, reads1, c["reads"], c["misses"]))
        stn_built(tag, "after a station session", m, p, bins)
        p.wait_ticks(60)
        st0, nv0, _, _ = NK.whole(m, p)
        # 3 the forced miss
        r = p.command("unload", K["RRS_M4"])
        r = p.command("evict", K["RRM_STN"])
        c = p.cache()
        stn = [e for e in c["dir"] if e["id"] == K["RRM_STN"]][0]
        check(r[0] == 0 and c["evicts"] == 1 and not stn["held"],
              "%s: RRMB_EVICT STN answered %04X; evictions %d, STN resident %d"
              % (tag, r[0], c["evicts"], stn["held"]))
        for n in dict(rrbudget.MACHINES)[label]:
            r = p.command("evict", K[n])
            check(r[0] == K["RRE_NOMOD"], "%s: RRMB_EVICT of %s (an "
                  "alternate) answered %04X, not RRE_NOMOD" % (tag, n[4:],
                                                             r[0]))
        reads2 = c["reads"]
        # 4 the return door
        hold_by_link(m, p, 1)
        r = p.mode("HOLD", guest=60.0)
        d = p.wait(lambda d: d["mode"] == K["RRMO_HOLD"] and d["bracket"]
                   and d["slots"]["M4"][1] == K["RRM_STN"], "in the HOLD",
                   60.0)
        c = p.cache()
        check(r == K["RRE_AGAIN"] and c["misses"] == 1 and c["doors"] == 2
              and c["reads"] == reads2 + 1,
              "%s: the return door: RRMB_MODE answered %04X; misses %d, doors %d, "
              "parts read %d -> %d (want RRE_AGAIN, 1, 2, ONE part: the shell "
              "half)"
              % (tag, r, c["misses"], c["doors"], reads2, c["reads"]))
        resident(tag, "STN read again by the miss", c, mine)
        check(not d["resume"] and d["err"] == 0, "%s: in the bracket after "
              "the return door: RRDF_RESUME %d, RRDB_ERR %d"
              % (tag, d["resume"], d["err"]))
        p.wait_ticks(5)
        NK.key(p, "KeyI", "I closes the hold")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
        p.wait_ticks(4)
        st1, nv1, _, _ = NK.whole(m, p)
        check(st1.tick > st0.tick and nv1.here == nv0.here and st1.lkind == st0.lkind
              and not st1.flags & S.SF_ENEMY,
              "%s: the flight did not CONTINUE through the return door: tick %d "
              "-> %d, here %d -> %d, the local object %d -> %d"
              % (tag, st0.tick, st1.tick, nv0.here, nv1.here, st0.lkind, st1.lkind))
        # 6 NAV, SCR, STN (and a debug package's DBG) after a flight, an
        # EXIT and a door: their BUILT images
        res = (("M2", "RRM_NAV"), ("M3", "RRM_SCR"))
        d = p.block()
        if DEBUG:
            res += (("X1", "RRM_DBG"),)
            p.command("load", K["RRM_DBG"])
            d = p.wait(lambda d: d["slots"]["X1"][1] == K["RRM_DBG"],
                       "DBG in X1", 20.0)
        c2 = p.cache()
        check(c2["reads"] == c["reads"] and c2["misses"] == c["misses"],
              "%s: NAV, SCR (DBG) after a door: parts read %d -> %d, misses "
              "%d -> %d (resident)" % (tag, c["reads"], c2["reads"],
                                       c["misses"], c2["misses"]))
        for s, n in res:
            seg, mid = d["slots"][s]
            b = bins[K[n]]
            got = bytes(m.readseg(seg, 0, len(b))) if mid == K[n] else b""
            bad = same_as_built(tag, n, got, b)
            check(mid == K[n] and not bad, "%s: %s in %s after a flight, an "
                  "EXIT and a door is not its built image: %s (REGULUS-SPEC "
                  "7.4: a resident module's INIT must take the image its EXIT "
                  "left)" % (tag, n[4:], s, bad))
        stn_built(tag, "after the return door and a hold", m, p, bins)
        p.command("unload", K["RRS_X1"])
        # 5 out, and a door that reads nothing
        NK.key(p, "Escape", "SYSTEM -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        NK.key(p, "Escape", "out")
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        M.until(m, lambda mm: mm.read(mm.sym("fsx_task"), 1) == b"\xff",
                "the kernel to close the FSX bracket", guest=20.0)
        ui.still()
        c0 = p.cache()
        img1 = at_entry(m, p, lambda: m.key("Enter"))
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the next door", 40.0)
        c = p.cache()
        check(c["doors"] == c0["doors"] + 1 and c["reads"] == c0["reads"]
              and c["misses"] == c0["misses"]
              and c["resident"] == c0["resident"] + len(img0),
              "%s: a door with everything where it lives: doors %d -> %d, "
              "parts read %d -> %d, misses %d -> %d, resident loads %d -> %d "
              "(want one more door, nothing read, %d PIN modules from their "
              "slots)" % (tag, c0["doors"], c["doors"], c0["reads"],
                          c["reads"], c0["misses"], c["misses"],
                          c0["resident"], c["resident"], len(img0)))
        bad = differ(img0, img1)
        check(img1 and not bad, "%s: a PIN module's INIT on the image its "
              "EXIT left is not its INIT on a pristine one - the images at "
              "the bracket's entry differ (first door, later door): %s"
              % (tag, {rrprobe.MODS.get(img0[s][0], s): v
                       for s, v in bad.items()}))
        print("regulusmods: %s: every module resident from the first door, "
              "STN with its half and no door at its first HOLD (an inventory "
              "and a station session: its built image); the "
              "forced miss's return door read one part and the flight went "
              "on (tick %d -> %d); a later door read nothing and its %d PIN "
              "images were the first door's; NAV, SCR, STN and DBG used and "
              "their images the built ones\n%s"
              % (tag, st0.tick, st1.tick, len(img1), p.cache_text(c)),
              flush=True)
        NK.key(p, "Escape", "out")
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)


DEBUG = False


def main():
    global DEBUG
    args = sys.argv[1:]
    if "--debug" in args:               # THE DEBUG PACKAGE (make RRDEBUG=1,
        args.remove("--debug")          # REGULUS-SPEC 16): DBG in X1 too
        DEBUG = True
        rrprobe.debug_package()
    need(SYSIMG)
    need(GAMEIMG)
    only = args or [a[0] for a in ADAPTERS]
    for tag, machine, label in ADAPTERS:
        if tag in only:
            try:
                one(tag, machine, label)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusmods: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusmods: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
