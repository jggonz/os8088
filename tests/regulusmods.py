#!/usr/bin/env python3
"""regulusmods - Regulus Run's MODULE CACHE in the guest against the build
gate's model of it, and the RETURN DOOR with a flight going on, on the
emulated 5150 with CGA and with a lone Hercules (docs/REGULUS-SPEC.md 7.4,
6, 17.17; the nav plan's `regulus-nav-mods`).

tools/rrbudget.py is the gate `make regulus` runs, and it gates the build on
a MODEL of the door's fill (its Cache: first fit over the rows in the
directory's order, KEEP images evicted least recently loaded first, a row
closed up over an eviction); tests/unit/t_regulus_budget.py holds that
model to its rules on the host. This row holds the GUEST to the model:

  1. the first door: one door, no miss, no eviction, and the cache
     directory (RRDB_CDIR) holds EXACTLY what rrbudget.Cache.fill gives for
     this machine's KEEP and FRESH modules (rrbudget.cached, MACHINES),
     module by module - held or not, its row, its paragraph in the row -
     with every image length the built module's header's; NO PIN MODULE is
     in the cache (RR_ABI 34: each lives in its slot; R3D's build too since
     RR_ABI 36) and each is in its slot; and every PIN slot's IMAGE, as INIT left it, is snapshotted at
     the bracket's entry (a breakpoint on rr_main);
  2. SYSTEM (NAV from the cache: a copy, no part read, no miss); the game
     on its OWN clock for a while - the sim tick T and NAV's place read at
     a frame's end;
  3. a FORCED MISS: slot M2 emptied and NAV evicted (RRMB_EVICT: the
     eviction counted, NAV no longer held - and the directory again the
     model's, NAV taken out and its row CLOSED UP); RRMB_EVICT of a PIN
     module (FLT) REFUSED with RRE_NOMOD;
  4. SYSTEM again: RRE_AGAIN, THE RETURN DOOR - one miss, a second door,
     ONE part read, NAV back in M2 and the directory the model's after its
     store; RRDF_RESUME clear in the bracket, RRDB_ERR 0; and the flight
     CONTINUED: the sim tick past T (a fresh setup is tick 1), NAV's place
     and the station still where they were;
  5. Esc out of the bracket and Enter again: a door that reads NO part,
     misses nothing, answers every PIN module from its slot (RRI_CRES) -
     and whose PIN images after INIT are byte for byte the first door's
     (bar the spine's own ds_cell and context block): INIT on the image a
     used EXIT left is INIT on a pristine one, the rule that lets a PIN
     module be resident (REGULUS-SPEC 7.4) - R3D's build's image among them
     (RR_ABI 36), on CGA, a lone Hercules and VGA: the flight drew with
     it, and its EXIT (r3_exit, tools/rrsites.py's table) put back every
     site it patched. Red: r3_exit's walk skipped fails R3D's image.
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
RRMODS = ("rrvid", "rr3dh", "rrdbg", "rrflt", "rrsnd", "rrshl", "rrvp",
          "rr3dc", "rr3dp", "rr3dk", "rrnav", "rrvidc", "rrscr", "rrstn")
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusmods: FAIL %s" % msg, flush=True)
    return cond


def images():
    """{module id: image bytes} off the built modules' headers."""
    out = {}
    for n in RRMODS:
        b = open(os88build.at("build/%s.bin" % n), "rb").read(16)
        if b[:4] == b"RRM1":
            out[b[K["RRH_ID"]]] = struct.unpack_from("<H", b, K["RRH_IMAGE"])[0]
    return out


class Model(object):
    """rrbudget's Cache for this machine, over the guest's own directory."""

    def __init__(self, label, c, imgs):
        pair = dict(rrbudget.MACHINES)[label]
        pick = {K[n] for n in pair}
        self.mine = [(e["id"], (imgs[e["id"]] + 15) // 16, e["keep"])
                     for e in c["dir"] if (e["keep"] or e["fresh"])
                     and (not e["alt"] or e["id"] in pick)]
        self.cache = rrbudget.Cache(c["caps"])
        self.cache.fill(self.mine)

    def place(self):
        """{id: (row, paragraph)} of every held module."""
        out = {}
        for r, row in enumerate(self.cache.rows):
            at = 0
            for mid, paras, _stamp, _keep in row:
                out[mid] = (r, at)
                at += paras
        return out


def guest_place(c):
    return {e["id"]: (e["row"], e["para"]) for e in c["dir"] if e["held"]}


def same(tag, what, c, model, imgs):
    g, w = guest_place(c), model.place()
    lens = [(rrprobe.MODS.get(e["id"]), e["len"], imgs.get(e["id"]))
            for e in c["dir"] if e["held"] and e["len"] != imgs.get(e["id"])]
    return check(g == w and not lens, "%s: %s: the guest's cache %s, rrbudget's "
                 "model %s%s" % (tag, what, named(g), named(w),
                                 "; image lengths (guest, built) %s" % lens
                                 if lens else ""))


def named(d):
    return {rrprobe.MODS.get(k, k): v for k, v in sorted(d.items())}


PINSLOTS = ("V", "W1", "W2", "M1", "S")


def pin_images(m, p, c):
    """{slot: (id, image bytes)} of every slot holding a PIN module."""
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


def differ(a, b):
    """{slot: [offsets]} where two PIN images differ, the spine's own words
    (ds_cell, the context block) aside."""
    out = {}
    for s, (mid, ia) in a.items():
        if s not in b or b[s][0] != mid or len(b[s][1]) != len(ia):
            out[s] = ["another module"]
            continue
        ib = b[s][1]
        ctx = struct.unpack_from("<H", ia, K["RRH_CTX"])[0]
        d = [i for i in range(len(ia)) if ia[i] != ib[i]
             and not K["RRH_DS"] <= i < K["RRH_DS"] + 2
             and not ctx <= i < ctx + K["RRC_SIZE"]]
        if d:
            out[s] = ["%04X" % i for i in d[:12]] + (["..."] if len(d) > 12
                                                     else [])
    return out


def one(tag, machine, label):
    imgs = images()
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        img0 = at_entry(m, p, lambda: m.key("Enter"))
        d = p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        c = p.cache()
        check(c["doors"] == 1 and c["misses"] == 0 and c["evicts"] == 0,
              "%s: the first door: doors %d, misses %d, evictions %d"
              % (tag, c["doors"], c["misses"], c["evicts"]))
        pin = [e for e in c["dir"] if e["pin"]]
        check(pin and not [e for e in pin if e["held"]],
              "%s: a PIN module in the cache: %s (REGULUS-SPEC 7.4: it lives "
              "in its slot)" % (tag, [rrprobe.MODS.get(e["id"]) for e in pin
                                      if e["held"]]))
        check(len(img0) == 5, "%s: the PIN slots at the bracket's entry: %s "
              "(V, W1, W2, M1, S: R3D is resident since RR_ABI 36)"
              % (tag, sorted(img0)))
        model = Model(label, c, imgs)
        same(tag, "after the first door", c, model, imgs)
        reads0 = c["reads"]
        # 2 SYSTEM, from the cache, on the game's own clock
        p.wait_ticks(5)
        NK.key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        NK.key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        NK.key(p, "ArrowDown", "the ENEMY row")
        NK.key(p, "ArrowDown", "the AREA row")
        for _ in range((S.FA_NPUBLIC - S.FA_DEFAULT) % (S.FA_NPUBLIC + 1)):
            NK.key(p, "ArrowRight", "the area choice")
        NK.key(p, "Enter", "SETUP -> SYSTEM")
        d = p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["slots"]["M2"][1]
                   == K["RRM_NAV"], "SYSTEM with NAV in M2", 40.0)
        c = p.cache()
        check(c["reads"] == reads0 and c["misses"] == 0,
              "%s: SYSTEM from the cache: parts read %d -> %d, misses %d"
              % (tag, reads0, c["reads"], c["misses"]))
        p.wait_ticks(60)
        st0, nv0, _, _ = NK.whole(m, p)
        # 3 the forced miss
        r = p.command("unload", K["RRS_M2"])
        r = p.command("evict", K["RRM_NAV"])
        c = p.cache()
        nav = [e for e in c["dir"] if e["id"] == K["RRM_NAV"]][0]
        check(r[0] == 0 and c["evicts"] == 1 and not nav["held"],
              "%s: RRMB_EVICT NAV answered %04X; evictions %d, NAV held %d"
              % (tag, r[0], c["evicts"], nav["held"]))
        for row in model.cache.rows:            # the model: out, closed up
            row[:] = [e for e in row if e[0] != K["RRM_NAV"]]
        same(tag, "NAV evicted", c, model, imgs)
        r = p.command("evict", K["RRM_FLT"])
        check(r[0] == K["RRE_NOMOD"], "%s: RRMB_EVICT of FLT (PIN) answered "
              "%04X, not RRE_NOMOD" % (tag, r[0]))
        # 4 the return door
        r = p.mode("SYSTEM", guest=60.0)
        d = p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["bracket"]
                   and d["slots"]["M2"][1] == K["RRM_NAV"], "back in SYSTEM", 60.0)
        c = p.cache()
        check(r == K["RRE_AGAIN"] and c["misses"] == 1 and c["doors"] == 2
              and c["reads"] == reads0 + 1,
              "%s: the return door: RRMB_MODE answered %04X; misses %d, doors %d, "
              "parts read %d -> %d (want RRE_AGAIN, 1, 2, ONE part)"
              % (tag, r, c["misses"], c["doors"], reads0, c["reads"]))
        nk = [x for x in model.mine if x[0] == K["RRM_NAV"]][0]
        model.cache.store(nk[0], nk[1], nk[2], True)
        same(tag, "NAV stored again by the miss", c, model, imgs)
        check(not d["resume"] and d["err"] == 0, "%s: in the bracket after "
              "the return door: RRDF_RESUME %d, RRDB_ERR %d"
              % (tag, d["resume"], d["err"]))
        p.wait_ticks(4)
        st1, nv1, _, _ = NK.whole(m, p)
        check(st1.tick > st0.tick and nv1.here == nv0.here and st1.lkind == st0.lkind
              and not st1.flags & S.SF_ENEMY,
              "%s: the flight did not CONTINUE through the return door: tick %d "
              "-> %d, here %d -> %d, the local object %d -> %d"
              % (tag, st0.tick, st1.tick, nv0.here, nv1.here, st0.lkind, st1.lkind))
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
        print("regulusmods: %s: the cache is rrbudget's model at the door, "
              "after an eviction and after the miss, and holds no PIN module; "
              "the return door read one part and the flight went on (tick %d "
              "-> %d); a later door read nothing and its %d PIN images were "
              "the first door's\n%s" % (tag, st0.tick, st1.tick, len(img1),
                                        p.cache_text(c)), flush=True)
        NK.key(p, "Escape", "out")
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in ADAPTERS]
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
