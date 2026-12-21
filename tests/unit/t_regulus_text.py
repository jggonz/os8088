#!/usr/bin/env python3
"""t_regulus_text - Regulus Run's TEXT TOPICS (docs/REGULUS-SPEC.md 19.11,
Wave H3): the host reference every guest page is held to.

Host only:

  * `rrtext.py --selfcheck` passes: the TEXT part as before, and each of the
    four topics loaded, packed, read back by the reference reader
    (unpack_topic: the guest's walk) and equal to its source - every title,
    sub, paragraph and option; every line of both wrap widths inside its
    width and the lines joined giving the paragraph; every class has its
    SHIPS page, every background its STORY talk, five TUTOR pages; each
    topic under the window's TOPIC_MAX;
  * the KEY NAMES come out of the spine's own rr_keys: every held name
    rrtext.py shows is the scancode regulus.asm binds to that bit;
  * what the build packed (build/rrgen/rrtopic<id>.bin, when built) is the
    reference's bytes;
  * RED ARMS: a length list one short (a corrupted part) is refused by the
    reader; a key moved in rr_keys moves the tutorial's words; a wrap that
    overruns its width is seen.

THE SHIPS' SCANS (REGULUS-SPEC 19.11.3, RR_ABI 102) - host, and the guest's
routines as ASSEMBLED in a private tree, run under unicorn's 8086:

  * every hull in rrtext.SHIPS - DERIVED from rrsim.SHIP_NAMES, every row a
    spawn record can name, the classes' hulls 30-34 among them (19.11.4) -
    has its SHIPS `SCAN` entry, the TEXT part's entry form, equal to
    scantext.txt's block - and no FACTION, PILOT, WEAPONS or THREAT field
    (they are live); the TEXT part carries no ship; every block's CLASS,
    SPEED, tier-0 WEAPONS and THREAT agree with rrsim's table
    (rrtext.ship_facts) - RED: a row's block taken away, a speed moved;
  * the spine's rr_sv_tentry hands out every entry of every topic out of a
    store laid as rrtext.store_offsets says, byte for byte; CF=1 for an
    entry it has not got, a topic the store lacks (RRI_TOK), a room one
    byte short;
  * SCR's nv_tfind for TK_SHIP asks RRSV_TENTRY for SHIPS' SCAN into
    MODELS' RRT_SHIPBUF with RRT_SHIPROOM, and answers SI there;
  * SCR's nv_live writes the live fields rrtext.ship_live says (19.11.4):
    FACTION (rrnav.scan_faction), PILOT (the id's name, the drone's
    `(REMOTE)`), WEAPONS (the mounts' kinds, the rounds and flares left),
    THREAT (the hull at its tier's band) - every model, every livery and
    pilot, every tier, a spread of mounts - and none with no enemy; a
    CIVIL ship's (RR_ABI 116, 22.15.6) with HULL and SHIELD and the THREAT
    `NONE - CIVIL`, every model;
  * RED ARMS: a pack that keeps a ship's `faction` line is seen; a spine
    that copies from the topic's start (`add si, bx` gone) differs; an
    nv_live reading the livery one shift short differs; an nv_spil naming
    the next pilot, and an nv_sarm counting the wrong mount's rounds,
    differ.

    python3 tests/unit/t_regulus_text.py [--host]   (--host: no tree, no guest)
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrtext as X                                          # noqa: E402
import struct                                               # noqa: E402
import tempfile                                             # noqa: E402

TSSEG, MODELS, SPINE = 0x9000, 0x8000, 0x6000


def mapped(src, gen, want):
    """`src` assembled again with a [map] -> ({label: offset}, {equ: value});
    the image must be the tree's `want`"""
    import os88sym
    with tempfile.TemporaryDirectory() as d:
        w, mp, out = (os.path.join(d, n) for n in ("w.asm", "w.map", "w.bin"))
        open(w, "w").write("[map symbols %s]\n%%include \"%s\"\n" % (mp, os.path.join(ROOT, src)))
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I" + os.path.join(ROOT, "apps") + "/",
                        "-I" + os.path.join(ROOT, "apps", "regulus") + "/",
                        "-I" + os.path.join(ROOT, "drivers", "sound") + "/", "-I" + gen + "/",
                        "-o", out, w], check=True)
        if open(out, "rb").read() != want:
            raise SystemExit("t_regulus_text: %s assembled here is not the tree's" % src)
        off, _s, equ = os88sym._parse_map(mp)
    return off, equ


def ship_scans(pack_live=False):
    """-> what differs between SHIPS' SCAN entries and scantext.txt's ship
    blocks (pack_live: a pack that keeps the `faction` line - the red arm)"""
    keep = X.SHIP_LIVE
    if pack_live:
        X.SHIP_LIVE = ()
    try:
        es = X.ship_entries()
        sc = X.unpack_topic(X.topic_bytes("SHIPS"))["entries"]
    finally:
        X.SHIP_LIVE = keep
    sk = X.TOPICS["SHIPS"][1].index("SCAN") + 1
    bad = []
    for e in es:
        g = sc.get((sk, X.SHIPS[e["name"]]))
        if g is None:
            bad.append("%s: no SCAN entry" % e["name"])
        elif "faction" in dict(g["fields"]):
            bad.append("%s: a FACTION field packed (it is live)" % e["name"])
        elif g["title"] != e["name"] or g["para"] != e["para"]:
            bad.append("%s: not its block" % e["name"])
    if sorted(i for (k, i) in sc if k == sk) != sorted(X.SHIPS.values()):
        bad.append("the SCAN ids are not rrtext.SHIPS'")
    return bad


def store():
    """THE TOPIC STORE as the door fills it: every part at its offset"""
    offs = X.store_offsets()
    b = bytearray(offs["_end"])
    for name in X.TOPIC_ORDER:
        p = X.stored_bytes(name)          # (a record, SHIPS' with its entry table: 19.11.5.2)
        b[offs[X.TOPICS[name][0]]:offs[X.TOPICS[name][0]] + len(p)] = p
    return bytes(b)


def ref_entry(tid, kind, i):
    """The reference's bytes of a topic's entry (index order: to the next row)"""
    if not 1 <= tid <= len(X.TOPIC_ORDER):
        return None
    p = X.topic_bytes(X.TOPIC_ORDER[tid - 1])
    n = p[6]
    rows = [struct.unpack_from("<BBH", p, X.TOPIC_HEAD + 4 * k) for k in range(n)]
    for k, (kk, ii, off) in enumerate(rows):
        if (kk, ii) == (kind, i):
            end = rows[k + 1][2] if k + 1 < n else len(p)
            return p[off:end]
    return None


def guest():
    """The spine's rr_sv_tentry and SCR's nv_tfind and nv_live as assembled"""
    import os88build
    import rrnav as N
    from t_regulus_save import Near, MOD, STATE, STK, CALLER
    from unicorn import UC_HOOK_INTR
    from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DI,
                                   UC_X86_REG_ES, UC_X86_REG_FLAGS, UC_X86_REG_SI)
    t = os88build.tree(targets=("regulus.o88",))
    gen = os.path.join(t.dir, "rrgen")
    spimg = open(os.path.join(t.dir, "regulus.bin"), "rb").read()
    scimg = open(os.path.join(t.dir, "rrscr.bin"), "rb").read()
    S, SE = mapped("apps/regulus/regulus.asm", gen, spimg)
    C, CE = mapped("apps/regulus/rrscr.asm", gen, scimg)
    st = store()
    bp = 0xE000
    sk = X.TOPICS["SHIPS"][1].index("SCAN") + 1
    tid = X.TOPICS["SHIPS"][0]
    allt = (1 << len(X.TOPICS)) - 1

    def spine(img):
        sp = Near(img)
        sp.wr(TSSEG, 0, st)
        sp.wr(MOD, S["rr_tsseg"], struct.pack("<H", TSSEG))
        sp.wr(MOD, S["rr_tokb"], bytes([allt]))
        return sp

    def tentry(sp, t_, kind, i, room):    # (into RRT_SHIPBUF, THE TEXT below
        sp.wr(STK, bp - 14, struct.pack("<H", kind | i << 8))   # it: 19.11.5.2)
        sp.wr(STK, bp - 12, struct.pack("<H", room))
        sp.wr(CALLER, 0, X.shipbuf_prefix(0x33))
        sp.wr(CALLER, X.SHIPBUF, bytes(room + 16))
        _ax, cf = sp.call(S["rr_sv_tentry"], ax=t_, bp=bp, es=CALLER, di=X.SHIPBUF)
        n = struct.unpack("<H", sp.rd(STK, bp - 12, 2))[0]
        return None if cf else sp.rd(CALLER, X.SHIPBUF, n)

    def spine_all(img):
        sp, bad, n = spine(img), [], 0
        for name in X.TOPIC_ORDER:
            p = X.topic_bytes(name)
            for k in range(p[6]):
                kind, i, _o = struct.unpack_from("<BBH", p, X.TOPIC_HEAD + 4 * k)
                w = ref_entry(X.TOPICS[name][0], kind, i)
                if name not in X.ENTRY_PACKED or \
                        kind != X.TOPICS[name][1].index(X.ENTRY_PACKED[name]) + 1:
                    w = None                  # (only an ENTRY_PACKED kind: 19.11.5.2)
                got = tentry(sp, X.TOPICS[name][0], kind, i, 2048)
                n += 1
                if got != w:
                    bad.append("%s %d %d: %s" % (name, kind, i, "none" if got is None else "differs"))
        return bad, n, sp
    bad, n, sp = spine_all(spimg)
    w = ref_entry(tid, sk, 0)
    if tentry(sp, tid, sk, 29, 2048) is not None:
        bad.append("model 29 (no row): an entry the store has not got")
    if tentry(sp, tid, sk, 0, len(w) - 1) is not None:
        bad.append("a room one byte short: copied")
    if tentry(sp, tid, sk, 0, len(w)) != w:
        bad.append("a room exactly the entry's: refused")
    if tentry(sp, 0, sk, 0, 2048) is not None or tentry(sp, len(X.TOPICS) + 1, sk, 0, 2048) is not None:
        bad.append("a topic past the table: answered")
    sp.wr(MOD, S["rr_tokb"], bytes([allt & ~(1 << (tid - 1))]))
    if tentry(sp, tid, sk, 0, 2048) is not None:
        bad.append("SHIPS not in the store (rr_tokb): answered")
    check(not bad, "rr_sv_tentry as assembled: all %d entries of the %d topics - SHIPS' out of "
          "the store byte for byte, a PACKED topic's refused (19.11.5); refused - no entry, a room "
          "one short, no topic, a topic the store lacks" % (n, len(X.TOPICS)),
          "REGULUS-SPEC 19.11.3: " + "; ".join(bad[:4]))

    # THE PACKED STORE (19.11.5): rr_tpcopy - rr_unlzb, the guest's own
    # decoder - puts every topic into MODELS' window as its 'RRK' bytes
    # (the TEXT below the window its dictionary, 19.11.5.1 - the bytes between
    # the TEXT's end and the window any filler)
    def tpcopy_all(img, st_=None):
        sp_ = spine(img)
        if st_ is not None:
            sp_.wr(TSSEG, 0, st_)
        segd = S["rr_segd"] + (SE["RR_ROW_SEG"] + SE["RRSEG_MODELS"]) * 2
        sp_.wr(MOD, segd, struct.pack("<H", MODELS))
        sp_.wr(MODELS, 0, X.window_prefix(0x77))   # (the TEXT the door put there,
        bad_ = []                                   # its dictionary: 19.11.5.1)
        for name in X.TOPIC_ORDER:
            raw = X.window_bytes(name)        # (SHIPS less its SCANs: 19.11.5.2)
            sp_.wr(MODELS, X.TOPIC_WIN, bytes(X.TOPIC_MAX + 2))
            ax, cf = sp_.call(S["rr_tpcopy"], ax=X.TOPICS[name][0])
            got = sp_.rd(MODELS, X.TOPIC_WIN, len(raw) + 2)
            if cf or ax & 255 != X.TOPICS[name][0]:
                bad_.append("%s: refused" % name)
            elif got[:len(raw)] != raw:
                bad_.append("%s: differs at %d" % (name, next(
                    k for k in range(len(raw)) if got[k] != raw[k])))
            elif sp_.rd(MODELS, X.TOPIC_WIN + X.TOPIC_ROOM, 2) != bytes(2):
                bad_.append("%s: wrote past the window" % name)     # (19.11.7: a stored
                # image is moved to the window's TOP and made whole from there,
                # so the window past the topic is scratch - nothing past IT is)
        return bad_
    bad = tpcopy_all(spimg)
    npk = len([t for t in X.TOPIC_ORDER if t not in X.UNPACKED])
    check(not bad, "rr_tpcopy as assembled (rr_unlzb, rrunpk.inc): the %d PACKED topics' records "
          "unpack into MODELS' window to their 'RRK' bytes exactly, nothing past them; SHIPS "
          "(its SCANs in its entry table) too" % npk, "REGULUS-SPEC 19.11.5: " + "; ".join(bad[:4]))
    red = bytearray(st)                   # RED: one stream byte of HAILS' record moved
    hid = X.TOPICS["HAILS"][0]
    red[X.store_offsets()[hid] + X.RRZ_HEAD + 40] ^= 0x10
    check(any(b_.startswith("HAILS") for b_ in tpcopy_all(spimg, bytes(red))),
          "RED ARM: a record with one stream byte changed does not unpack to its topic")
    at = spimg.index(b"\x01\xde", S["rr_sv_tentry"])        # add si, bx
    red = bytearray(spimg)
    red[at:at + 2] = b"\x90\x90"
    check(spine_all(bytes(red))[0], "RED ARM: rr_sv_tentry without `add si, bx` (the entry "
          "taken from the topic's start) differs from the reference")

    # SCR: nv_tfind's call, and nv_live's FACTION
    ctx = struct.unpack_from("<H", scimg, CE["RRH_CTX"])[0]

    def bind(img):              # (a fresh machine an image: unicorn keeps
        m = Near(img)           # what it translated, so no patch in place)
        for off, v in ((CE["RRC_STATE"], STATE), (CE["RRC_MODELS"], MODELS), (CE["RRC_SVC"], 0),
                       (CE["RRC_SVC"] + 2, SPINE), (CE["RRC_SDS"], SPINE)):
            m.wr(MOD, ctx + off, struct.pack("<H", v))
        m.wr(SPINE, 0, bytes([0xCD, 0x80, 0xCA, 0x02, 0x00]))   # int 80h; retf 2
        return m
    sc = bind(scimg)
    asked = []

    def svc(uc, intno, ud):
        ax, bx = uc.reg_read(UC_X86_REG_AX), uc.reg_read(UC_X86_REG_BX)
        es, di, cx = uc.reg_read(UC_X86_REG_ES), uc.reg_read(UC_X86_REG_DI), uc.reg_read(UC_X86_REG_CX)
        asked.append((ax >> 8, ax & 255, bx & 255, bx >> 8, es, di, cx))
        e = ref_entry(ax & 255, bx & 255, bx >> 8) if ax >> 8 == CE["RRSV_TENTRY"] else None
        fl = uc.reg_read(UC_X86_REG_FLAGS) & ~1
        if e is None or len(e) > cx:
            fl |= 1
        else:
            uc.mem_write((es << 4) + di, e)
        uc.reg_write(UC_X86_REG_FLAGS, fl)
    sc.mu.hook_add(UC_HOOK_INTR, svc)
    bad = []
    for name, mdl in sorted(X.SHIPS.items(), key=lambda kv: kv[1]):
        del asked[:]
        _ax, cf = sc.call(C["nv_tfind"], bx=CE["RRT_TK_SHIP"] | mdl << 8)
        si, es = sc.mu.reg_read(UC_X86_REG_SI), sc.mu.reg_read(UC_X86_REG_ES)
        want = (CE["RRSV_TENTRY"], CE["RRK_SHIPS"], CE["RRK_SHIPS_SCAN"], mdl, MODELS,
                CE["RRT_SHIPBUF"], CE["RRT_SHIPROOM"])
        e = ref_entry(tid, sk, mdl)
        if cf or asked != [want] or (es, si) != (MODELS, CE["RRT_SHIPBUF"]) \
                or sc.rd(MODELS, si, len(e)) != e:
            bad.append("%s: CF %d, asked %r, ES:SI %04X:%04X" % (name, cf, asked, es, si))
    _ax, cf = sc.call(C["nv_tfind"], bx=CE["RRT_TK_SHIP"] | 29 << 8)
    if not cf:
        bad.append("model 29 (no row): an entry")
    check(not bad, "SCR's nv_tfind for TK_SHIP: RRSV_TENTRY asked for SHIPS' SCAN of the "
          "hull into MODELS' RRT_SHIPBUF (room RRT_SHIPROOM), SI there, the entry the "
          "reference's - every one of the %d hulls; none for model 29 (no row)" % len(X.SHIPS),
          "REGULUS-SPEC 19.11.3: " + "; ".join(bad[:4]))
    npil = len(N._F.PILOT_FAC) + 2
    import rrship
    import rrsim as RS
    arms = set()                        # (kinds, rounds, flares): every row's
    for row in range(len(RS.SHIP_NAMES)):   # mounts at every tier, full and
        for tier in range(8):           # spent
            recs = rrship.enemy_trecs(row, tier)
            k = tuple(r["kind"] for r in recs)
            fl = RS.ENEMY_SHIPS[RS.SHIP_NAMES[row]]["flares"]
            arms.add((k, tuple(r["ammo"] for r in recs), fl))
            arms.add((k, (0, 1), 0))
            arms.add((k, (1, 0), 1))
    arms = sorted(arms) + [((0, 0), (0, 0), 0), ((0, 0), (0, 0), 12), ((3, 3), (9, 1), 2)]
    models = sorted(X.SHIPS.values()) + [29]
    cases = [(0, m, 1, 1, 0, 0) for m in models]           # no enemy: nothing
    for i, m in enumerate(models):      # every model x every pilot, the tier,
        for pil in range(npil):         # livery and arms rotating under them
            cases.append((1, m, (i * 5 + pil * 3) & 15, pil, (i + pil) & 7,
                          (i * 7 + pil) % len(arms)))
    for i, m in enumerate(models):      # (22.15.6) every model CIVIL: HULL,
        cases.append((2, m, i & 15, i % npil, i & 7, (i * 11) % len(arms)))   # SHIELD, NONE - CIVIL
    for liv in range(16):               # every livery x every pilot
        for pil in range(npil):
            cases.append((1, models[(liv + pil) % len(models)], liv, pil, liv & 7,
                          (liv * 3 + pil) % len(arms)))

    def live(img):
        sc = bind(img)
        out = []
        for enemy, mdl, liv, pil, tier, a in cases:
            kinds, rounds, fl = arms[a]
            civ = enemy == 2                # (22.15.6) a CIVIL ship: 2
            sc.wr(STATE, CE["FS_flags"], bytes([(CE["FSF_ENEMY"] if enemy else 0)
                                                | (CE["FSF_CIVIL"] if civ else 0)]))
            sc.wr(STATE, CE["NV"] + CE["NVB_FLAGS"], b"\x00")
            sc.wr(STATE, CE["FS_elivery"], bytes([liv << 2]))
            sc.wr(STATE, CE["FS_epilot"], bytes([pil]))
            sc.wr(STATE, CE["FS_etier"], bytes([tier]))
            for m in (0, 1):
                sc.wr(STATE, CE["FS_estat"] + CE["FSS_w"] + m * CE["FSW_SIZE"] + CE["FSW_kind"],
                      bytes([kinds[m]]))
            sc.wr(STATE, CE["FS_eammo"], bytes(rounds))
            sc.wr(STATE, CE["FS_eflare"], bytes([fl]))
            sc.wr(MOD, C["nv_pkind"], bytes([CE["RRT_TK_SHIP"]]))
            sc.wr(MOD, C["nv_pkid"], bytes([mdl]))
            sc.call(C["nv_live"])
            n = struct.unpack("<H", sc.rd(MOD, C["nv_lvn"], 2))[0]
            got = sc.rd(MOD, C["nv_lvb"], n)
            w = X.ship_live(mdl, enemy, liv << 2, pil, tier, kinds, rounds, fl, civil=civ)
            if got != w:
                out.append("enemy %d model %d livery %d pilot %d tier %d arms %r: %r, not %r"
                           % (enemy, mdl, liv, pil, tier, arms[a], got, w))
        return out
    bad = live(scimg)
    check(not bad, "SCR's nv_live: a ship's live fields are rrtext.ship_live's - FACTION, "
          "PILOT, WEAPONS, THREAT - for %d cases: every model, livery and pilot, every tier, "
          "%d fits of mounts, rounds and flares; none with no enemy" % (len(cases), len(arms)),
          "REGULUS-SPEC 19.11.4: " + "; ".join(bad[:4]))
    at = scimg.index(b"\xd0\xe8\xd0\xe8\x75", C["nv_live"])     # shr al, 1 (twice); jnz
    red = bytearray(scimg)
    red[at + 2:at + 4] = b"\x90\x90"
    check(live(bytes(red)), "RED ARM: nv_live reading the livery one shift short differs")
    at = scimg.index(b"\x48", C["nv_spil"])                    # dec ax (the id's index)
    red = bytearray(scimg)
    red[at] = 0x90
    check(live(bytes(red)), "RED ARM: nv_spil naming the pilot after the target's differs")
    at = scimg.index(b"\x26\x8a\x26", C["nv_sarm"])           # mov ah, [es:FS_eammo]
    red = bytearray(scimg)
    red[at + 3:at + 5] = struct.pack("<H", CE["FS_eammo"] + 1)  # ...the other mount's
    check(live(bytes(red)), "RED ARM: nv_sarm counting the other mount's rounds differs")


def main():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "rrtext.py"), "--selfcheck"],
                       capture_output=True, text=True)
    check(r.returncode == 0 and "%d topics" % len(X.TOPICS) in r.stdout,
          "rrtext.py --selfcheck (rc %d)" % r.returncode, r.stdout + r.stderr)
    # the key names against the spine's table, line by line
    src = open(X.SPINE).read()
    for name, bits in X.HELD.items():
        scs = [int(m.group(1), 0) for b in bits for m in
               re.finditer(r"RRKEY\s+(0x[0-9A-Fa-f]+)\s*,\s*RRIN_%s\b" % b, src)]
        check(scs and all(X.SCAN_NAME[sc] in X.keys()[name] for sc in scs),
              "%s reads %r: rr_keys' %s" % (name, X.keys()[name], [hex(s) for s in scs]))
    # the build's parts are the reference's
    for name in X.TOPIC_ORDER:
        tid = X.TOPICS[name][0]
        f = os.path.join(ROOT, "build", "rrgen", "rrtopic%d.bin" % tid)
        if os.path.exists(f):
            eq(open(f, "rb").read(), X.topic_bytes(name), "build's topic %d is %s's pack" % (tid, name))
    # red arm 1: a part whose first length list is one short is refused
    b = bytearray(X.topic_bytes("TUTOR"))
    t = X.unpack_topic(bytes(b))
    off = X.struct.unpack_from("<H", b, X.TOPIC_HEAD + 2)[0]
    at = b.index(0, off + 2) + 1          # the title's NUL...
    at = b.index(0, at) + 1               # ...the sub's
    at = b.index(0, at + 1) + 1           # the first paragraph's text
    b[at + 1] = max(0, b[at + 1] - 1)     # its first narrow line one short
    try:
        X.unpack_topic(bytes(b))
        refused = False
    except AssertionError:
        refused = True
    check(refused and t["entries"], "red arm: a corrupted length list is refused by the reader")
    # red arm 2: a key moved in the spine's table moves the words
    keep = X.spine_keys
    X.spine_keys = lambda path=X.SPINE: [(0x2D if sc == 0x11 else sc, bit) for sc, bit in keep()]
    try:
        moved = X.keys()["THRUST"]
    finally:
        X.spine_keys = keep
    eq(moved, "X AND S", "red arm: THR_UP moved from W to X reads 'X AND S'")
    eq((X.keys()["THRUST"], X.keys()["STOP"], X.keys()["FULL"], X.keys()["SCAN"]),
       ("W AND S", "A", "D", "X"), "WASD (REGULUS-SPEC 19.12.1): W/S the throttle, A 0, D "
       "the top, X the scan")
    keeps = X.spine_settings
    X.spine_settings = lambda path=X.SPINE: dict(keeps(), RRK_FULL=0x2C)
    try:
        moved = X.keys()["FULL"]
    finally:
        X.spine_settings = keeps
    eq(moved, "Z", "red arm: RRK_FULL moved to Z in the spine reads 'Z'")
    # red arm 3: a wrap that overruns is seen by the width check
    keepw = X.wrap
    X.wrap = lambda text, width: [len(text)] if text else [0]
    try:
        try:
            X.topic_selfcheck()
            seen = False
        except AssertionError:
            seen = True
    finally:
        X.wrap = keepw
    check(seen, "red arm: a wrap past its width fails the selfcheck")
    # THE SHIPS' SCANS (19.11.3)
    bad = ship_scans()
    check(not bad, "SHIPS' SCAN: every hull of rrtext.SHIPS (%d) has its entry, its block's "
          "title and paragraph, no FACTION field" % len(X.SHIPS), "; ".join(bad[:4]))
    tx = X.unpack(X.pack(X.load()))
    check(not [k for k in tx if k[0] == X.TK_SHIP], "the TEXT part carries no ship's scan")
    import rrsim as RS
    want = {RS.ENEMY_SHIPS[n]["model"] for n in RS.SHIP_NAMES}
    check(want == set(X.SHIPS.values()) and set(range(30, 35)) <= want,
          "rrtext.SHIPS is every row a spawn record can name (%d), the classes' hulls "
          "30-34 among them (19.11.4)" % len(want))
    bad = X.ship_facts()
    check(not bad, "every hull's block: CLASS, SPEED, tier-0 WEAPONS and THREAT agree with "
          "rrsim's table, and every spawnable row has one (19.11.4)", "; ".join(bad[:4]))
    keep = X.load                       # RED: a row's block gone, a speed moved
    X.load = lambda path=X.TEXTFILE: [e for e in keep(path) if e.get("name") != "MAGPIE"]
    try:
        gone = X.ship_facts()
    finally:
        X.load = keep
    check(any("MAGPIE" in b and "no scan" in b for b in gone),
          "RED ARM: MAGPIE's block taken away - a hull that can spawn with no scan is seen")

    def moved(path=X.TEXTFILE):
        es = keep(path)
        for e in es:
            if e.get("name") == "WREN":
                e["fields"] = [(k, "255 M/S" if k == "speed" else v) for k, v in e["fields"]]
        return es
    X.load = moved
    try:
        sp = X.ship_facts()
    finally:
        X.load = keep
    check(any("WREN: SPEED" in b for b in sp), "RED ARM: WREN's speed one step off is seen")
    check(ship_scans(pack_live=True), "RED ARM: a pack keeping a ship's `faction` line is seen")
    if "--host" not in sys.argv:
        guest()
    done("t_regulus_text")


if __name__ == "__main__":
    main()
