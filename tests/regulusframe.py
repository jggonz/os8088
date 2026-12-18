#!/usr/bin/env python3
"""regulusframe - Regulus Run's FRAME packet in a FIGHT, on the emulated
5150 with CGA and with Hercules: FLT stepped by the host one step a frame,
and after EVERY frame the simulation block, the packet's LINES, MARKS and
FLASH and the cockpit's RRSX block equal to tools/rrsim.py's frame_publish
(docs/REGULUS-SPEC.md 12.4, 12.7, 13.1.1 - "frame_publish is the rule, word
for word, and FrameState what FLT keeps between FRAMEs").

tests/regulusflight.py holds the BLOCK equal through a scripted fight; this
row's subject is what a frame PUBLISHES of it, which the block does not
show: a beam that MISSES drawn to the crosshair and one that hits drawn to
the target, the lock count and its LOCKED state, the rounds and flares by
mount, a missile as a MARK and a flare as one, the hit FLASH counting down,
the cockpit's flash, the warning bits, the COMM and its serial, and the
EV_*/EV2_* words ORed since the last packet - and THE LEAD PIP
(REGULUS-SPEC 13.7, RR_ABI 193): the MASTIFF's SAKER puts a mark of kind
RRMK_PIP last in the packet, fl_pip's point equal to rrsim.lead_pip's at
PIPS distinct places at least (each frame's MARKS compared), and
frame_publish without the pip (PIP_RULE) or without its lead (PIP_LEAD)
must part from the guest's. CORONA'S NOVA (REGULUS-SPEC 12.7.11.3,
RR_SIMVER 85): a CORSAIR with a CORONA on its GUN mount fires the NOVA in
the prelude; its frames draw the burst (rrsim.frame_nova, the death burst's
lines at PD_Z seeded by the tick) and no beam lines - "a nova's burst" must
be seen, and frame_publish without NOVA_LOOK must part from the guest's.

THE LOCKSTEP: a breakpoint at the spine's rr_mailbox, which the frame loop
calls after every FRAME - so exactly ONE frame separates two steps and the
reference's FrameState is advanced exactly as FLT's scratch is. At each
stop the guest is read, compared, and the next RRMB_STEP (the reference
bot's input, TPF ticks) is written while it is stopped.

The fights: per adapter, gunship v raider (seed 3) and fighter v gunship
(seed 7), each a FRESH FLT (loaded after the scenario is set, so its
scratch is a fresh FrameState), to the end of the fight or FRAMES frames:
the first NPRELUDE frames turn away firing the primary (beams that miss),
the rest are rrsim's Bot(1). RR_SIMVER 28 adds the ATLAS v fighter (seed 11:
WARDEN's ARC and its tracer DOTS) and a CORSAIR fitted with FOWLER v the
raider (seed 13: the BURST's spray), and the fights must show both.
Together they must have shown a player beam that missed AND one that hit,
the player's lock reaching LOCK_T and a player missile launched after it,
an enemy missile, an enemy missile DECOYED by a flare, a hit flash, and
both the enemy-missile warning and a COMM - or the fights compared less
than this row claims, and it fails saying which was never seen.

THE DEBRIS FIELD (REGULUS-SPEC 12.10.7): every frame RRSF_FIELD is set
exactly when frame_publish has a field, and RRSC_NFIELD's 14-byte records
equal its fields. A field is born only at a kill and neither fight kills in
FRAMES, so at frame WEAKEN of the first the enemy's hull is set to 1 and its
shields to 0 in the guest's block and the reference's alike; the fight goes
on past the result (frames of the explosion, then the field) until SHL's
result screen takes the mode or POST frames - "a debris field" must have
been seen. (2026-12-18, REGULUS-SPEC 12.10.9) After the first frame that
draws it the field is salvaged to its last load in both blocks (rrsim.salvage
until TF_SALV clears: its animation running) - and the next frame must have
NO field record while the thing stands ("an emptied field undrawn") - and
no contact (the owner: "Remove contact too"): with no enemy every frame's
RRSI contact equals rrsim.frame_contact ("a field contact" seen before,
"an emptied field no contact" the frame after). So that the FIELD is the
contact at all, at the first frame that draws the field the kill's pod
(which comes first) is dropped from both blocks and the dead ship
despawned (rrsim.despawn: the contact is FLT's with no enemy - a fight's
result keeps SF_ENEMY), and the field salvaged dry a frame later.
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
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
ADAPTERS = (("cga", "os8088_5150_cga_gla"), ("herc", "os8088_5150_herc_gla"))
LOOKS = (("vga", "os8088_xt_vga"),)     # (A4: named on the command line only -
                                        # mode 0Dh's cockpit, to look at)
FRAMES = 400
WEAKEN = 60                     # (a frame: the enemy's hull 1, shields 0 -
POST = 40                       # in the guest's block and the reference's
                                # alike: the kill, and POST frames of its
                                # debris FIELD after the result)
FIGHTS = (("MASTIFF", "jalopy", 59, None, 1),
          ("ATLAS", "talon", 2, None, 0),           # (RR_SIMVER 28: WARDEN's
          ("corsair.fwl", "frigate", 1, None, 0),   # dots; FOWLER's burst,
          ("corsair.vgl", "frigate", 1, None, 0),   # (RR_SIMVER 30: VIGIL's
          ("corsair.arb", "gunship", 1, None, 0),   # HEAT and lock, ARBALEST's
                                                    # DRAW - the shared gauge)
          ("pilgrim", "gunship", 1, None, 0),       # (A4, RR_ABI 79: THISTLE's
          ("lantern.x.x.prt", "raider", 8, None, 0, "jam"),  # lamp and spray;
          ("wren.x.x.mnt", "gunship", 1, None, 0, "mantle"),  # COURSER's and
                                                    # the jammer's lamps, the
                                                    # NOTES - the bot's U and V)
          ("corsair.thr", "raider", 21, None, 0, "etier6"),  # (12.7.10.4:
                                                    # a tier-6 raider's
                                                    # THRESHER at you, yours
                                                    # at it - the enemy's
                                                    # tracers in the shared
                                                    # four slots)
          ("corsair.cor", "gunship", 1, None, 0),   # (RR_SIMVER 85: CORONA's
                                                    # NOVA BURST - the prelude's
                                                    # primary fires it, four in
                                                    # 400 frames, the host's sweep)
          ("CORSAIR", "gunship", 7, WEAKEN, 6))     # a FITTED block poked)
# (RR_SIMVER 62, REGULUS-SPEC 26.10: the tier-0 enemy at 40% of its hull -
#  ATLAS v fighter s11, corsair.fwl v raider s13 and corsair.arb v gunship
#  s1 ended inside their 400 frames, and only the LAST fight may end: the
#  WARDEN's against a talon, the others' seeds the first that live 400)
# (RR_SIMVER 67, REGULUS-SPEC 26.13: the beam's miss and the tier-0 duty trim
#  ended five inside their 400 frames - ATLAS v talon s11 at 340, corsair.fwl
#  v raider s14 at 207, corsair.vgl v fighter s1 at 325, pilgrim v fighter s5
#  at 370, the jammed lantern's raider s1 at 268 - re-seeded to the first
#  that live 400: s4, s10, s7, s1, s2)
# (RR_SIMVER 73, REGULUS-SPEC 26.15: the duty trim and the miss ended ATLAS
#  v talon s4 at frame 354 and corsair.fwl v raider s10 at 191 on the host's
#  sweep (the prelude and the bot, two ticks a frame) - re-seeded to the
#  first that live 400 there: s1, s3)
# (RR_SIMVER 74, REGULUS-SPEC 26.16, COMBAT BALANCE PASS 2: the faster pitch
#  and the flatter curve ended ATLAS v talon s1 at frame 370, corsair.fwl v
#  raider s3 at 233 and corsair.arb v gunship s2 at 287 on the host's sweep -
#  re-seeded to the first that live 400 there, every WANT still shown: s2,
#  s1, s4)
# (RR_SIMVER 75, the turn retuned - REGULUS-SPEC 26.16's 2026-12-14 note:
#  the player's pitch x1.25 ended corsair.fwl v raider s1 at frame 258,
#  corsair.vgl v fighter s7 at 331 and corsair.arb v gunship s4 at 374 on
#  the host's sweep - re-seeded to the first that live 400 there: s4, s2, s1)
# (RR_SIMVER 76, REGULUS-SPEC 12.7.2.1, the missile cooldown: the player
#  WINS sooner - MASTIFF v raider s3 at frame 342, corsair.fwl v raider s4
#  at 197, corsair.vgl v fighter s2 at 288 on the host's sweep - and the
#  next fight met SHL's result screen (a planet backdrop, no lines, at its
#  frame 29). Re-seeded to the first that live 400 there: s1, -, s1; FOWLER
#  kills a raider inside 270 frames at every seed 1-59, so it faces the
#  gunship (s1) - its burst is the subject, not the target)
# (RR_SIMVER 78, REGULUS-SPEC 12.7.2.2, the LURCHER at 100 and an enemy's
#  flare 64/256: the player's opening volley ends seven of the nine on the
#  host's sweep - MASTIFF v raider s1 at frame 108, corsair.fwl v gunship s1
#  at 317, corsair.vgl v fighter s1 at 210, corsair.arb v gunship s1 at 324,
#  pilgrim v fighter s1 at 216, the jammed lantern's raider s2 at 184,
#  corsair.thr's tier-6 raider s4 at 211. No seed 1-40 lives 400 against
#  MASTIFF's raider or the fighters (two LURCHERs are a fighter's pool), so
#  those face a heavier hull - MASTIFF a frigate (s1), VIGIL a frigate (s1),
#  THISTLE's PILGRIM a gunship (s1): the weapon is the subject, not the
#  target; the rest re-seeded to the first that live 400 with every WANT
#  still shown (the lantern's COURSER lamp LIT: s7, not s6): fwl s20, arb
#  s20, lantern s7, thr s21)
# (RR_SIMVER 80, REGULUS-SPEC 26.16.2 and 26.19: the classes' slower turn and
#  the slow heavy that turns at you ended four on the host's sweep - MASTIFF
#  v frigate s1 at frame 341, corsair.fwl v gunship s20 at 166, corsair.arb
#  v gunship s20 at 291, the jammed lantern's raider s7 at 259. No seed 1-30
#  lives 400 for MASTIFF against a frigate, gunship, atlas or bigbox, nor for
#  FOWLER against a gunship, so they face a WARDEN (s1) and a FRIGATE (s1) -
#  the weapon the subject, not the target; arb and the lantern re-seeded to
#  the first that live 400: s1, s8)
# (RR_SIMVER 81, REGULUS-SPEC 12.7.5.4 and 26.16.3: the MASTIFF's faster
#  turn and its SAKER at 26, a fast bolt with a fuse of 24, kill every hull
#  inside 300 frames at seeds 1-8 on the host's sweep - the warden s1 at
#  269 - but for the JALOPY's s7 (it runs: 400 frames, 22 bolts, the pip
#  shown 574 of 800 ticks, three missiles). The bolt and the pip are the
#  subject, not the target: MASTIFF v jalopy s7)
# (RR_SIMVER 82, 26.16.3's note: the MASTIFF's turn 136 -> 123 ended the
#  jalopy s7 at frame 347; no hull of seeds 1-40 lives 400 - the jalopy's
#  s59 is the first of 41-120 that does, 21 bolts, the pip 670 of 800 ticks)
                                # (RR_SIMVER 23: the player a CLASS)
ROUTE_AT = 90                   # a frame: P's press in the link (RRSL_ROUTE),
                                # taken at the end of that step's first tick -
                                # RRSX_ROUTE then follows it (TS_ROUTE)
                                # (the last its AREA, RRSN_AREA: PLANET and 4
                                # PLNTS, so the turning fights carry planets
                                # across the view and FLT's NIGHT is compared
                                # every frame - REGULUS-SPEC 11.3, 17.9)
                                # (the kill LAST: SHL's result screen has a
                                # life of its own a next fight would meet)
PRELUDE, NPRELUDE = S.IN_YAW_R | S.IN_PITCH_UP | S.IN_FIRE1, 40
TPF = 2
FAILS = []


def shot(m, tag, name):
    """$RFSHOTS set: the glass now, for a person to look at (no assertion)."""
    d = os.environ.get("RFSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name.replace("'", ""))), wd, ht, data)


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusframe: FAIL %s" % msg, flush=True)
    return cond


def lstoff(label):
    """A spine label's offset off build/regulus.lst: its line, then the first
    line after it that carries an address and bytes."""
    L = open(os88build.at("build/regulus.lst"), errors="replace").read().split("\n")
    for i, ln in enumerate(L):
        if re.search(r"(^|\s)%s:" % re.escape(label), ln):
            for l2 in L[i:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(label)


def geometry(m, p):
    """((view w, view h, fx, fy), RRG_FMT) as the spine handed them to FLT:
    the RRG record in FLT's own context block (slot W1's module, RRH_CTX).
    The format is what the guns' tracers read: a streak, or on planar16 a
    dot (REGULUS-SPEC 12.7.10.3)."""
    def rd(mm):
        seg = p.block()["slots"]["W1"][0]
        ctx = struct.unpack("<H", bytes(mm.read((seg << 4) + K["RRH_CTX"], 2)))[0]
        return bytes(mm.read((seg << 4) + ctx + K["RRC_GEOM"], K["RRG_SIZE"]))
    g = M.heap_read(m, rd, "FLT's context block")
    return (tuple(struct.unpack_from("<H", g, K[n])[0]
                  for n in ("RRG_VW", "RRG_VH", "RRG_FX", "RRG_FY")), g[K["RRG_FMT"]])


def compare(sc, out, bd=None, seen=None):
    """-> [what differs] between the guest's SCENE and frame_publish's - and
    the AREA'S BACKDROP against rrsim.area_packet's `bd` (its kind; a
    planet's direction, radius, ink and NIGHT, which turns with the view
    only by a roll: rrsim.night_vec, 2026-12-07)."""
    errs = []
    b = K["RRSC_BD"]
    wk = {None: 0, "sun": 1, "planet": 2, "nebula": 3}[bd and bd["kind"]]
    if sc[b + K["RRSB_KIND"]] != wk:
        errs.append("backdrop kind %d, rrsim %d" % (sc[b + K["RRSB_KIND"]], wk))
    elif wk == 2:
        q = b + K["RRSB_BLOB"]
        got = (list(struct.unpack_from("<3h", sc, q + K["RRSD_DIR"])),
               struct.unpack_from("<H", sc, q + K["RRSD_RADIUS"])[0],
               list(struct.unpack_from("<bb", sc, b + K["RRSB_NIGHTX"])))
        want = (bd["dir"], bd["radius"], bd["night"])
        if got != want:
            errs.append("the planet %r, rrsim %r" % (got, want))
        elif seen is not None:          # (how many distinct nights: '_' is
            seen.setdefault("_nights", set()).add(tuple(bd["night"]))   # not printed)
            seen["planet nights"] = len(seen["_nights"])
    nl = sc[K["RRSC_NLINE"]]
    gl = [list(struct.unpack_from("<4hB", sc, K["RRSC_LINE"] + j * K["RRSC_LINESZ"]))
          for j in range(nl)]
    if gl != out["lines"]:
        errs.append("lines %s, rrsim %s" % (gl, out["lines"]))
    nm = sc[K["RRSC_NMARK"]]
    gm = [list(struct.unpack_from("<4hBB", sc, K["RRSC_MARK"] + j * K["RRSM_SIZE"]))
          for j in range(nm)]
    if gm != out["marks"]:
        errs.append("marks %s, rrsim %s" % (gm, out["marks"]))
    gf = list(sc[K["RRSC_FLASH"]:K["RRSC_FLASH"] + 2])
    if gf != out["flash"]:
        errs.append("flash %s, rrsim %s" % (gf, out["flash"]))
    # THE DEBRIS FIELDS (REGULUS-SPEC 12.10.7): RRSF_FIELD exactly when the
    # frame has one, RRSC_NFIELD of them and each 14-byte record (cx, cy,
    # rx, ry, seed, n, tick, two inks, the embers' ink, the roll) as fd_field made it
    wf = out.get("fields", [])[:K["RRSC_MAXFIELD"]]
    gflag = bool(sc[K["RRSC_FLAGS"]] & K["RRSF_FIELD"])
    if gflag != bool(wf):
        errs.append("RRSF_FIELD %d, rrsim %d fields" % (gflag, len(wf)))
    elif wf:
        gfd = [list(struct.unpack_from("<2hBBHBBBBBB", sc, K["RRSC_FIELD"] + j * K["RRSFD_SIZE"]))
               for j in range(sc[K["RRSC_NFIELD"]])]
        if gfd != wf:
            errs.append("fields %s, rrsim %s" % (gfd, wf))
    x = K["RRSX"]
    g = struct.unpack_from("<BBBBBBBBHHBBBBBBBBBBBB", sc, x)
    sx = out["sx"]
    w = (K["RRSIF_LIVE"], sx["lock"], sx["pammo"][0], sx["pammo"][1],
         sx["pflare"], sx["eflare"], sx["eammo"][0], sx["eammo"][1], sx["fev"],
         sx["fev2"], sx["comm"], sx["commn"], sx["pflash"], sx["warn"],
         sx["plock"], sx["lockt"], sx["route"], sx["parm"], sx["earm"], sx["tpilot"],
         sx["gauge"], sx["gval"])
    g = g + (sc[x + K["RRSX_UTIL"]], sc[x + K["RRSX_UNOTE"]])   # (A4, RR_ABI 79)
    w = w + (sx["util"], sx["unote"])
    if g != w:
        names = ("flags lock pammo0 pammo1 pflare eflare eammo0 eammo1 fev fev2 "
                 "comm commn pflash warn plock lockt route parm earm tpilot "
                 "gauge gval util unote").split()
        errs.append("RRSX %s" % ", ".join("%s %r/%r" % (n, a, b) for n, a, b
                                          in zip(names, g, w) if a != b))
    return errs


PIPS = 20                       # (13.7) distinct places the lead pip is seen at
POKE_AT = 30                    # (A4) a frame: a "jam" fight's raider hurt to
                                # under its flee line (it flees, the bot jams it), a
                                # "mantle" fight's shields 0 (the bot's MANTLE)
ARMS = ("HEAT_ONE", "THISTLE_SPRAY", "LAMP_RULE", "UNOTE_RULE",   # (A4's red
        "TRACER_STREAK", "TRACER_INK",  # arms: frame_publish with each rule
        "ETRACE", "EDOT_AFTER", "PIP_RULE", "PIP_LEAD",
        "NOVA_LOOK")            # (RR_SIMVER 85: the NOVA drawn as two lines)
                                # out, on the same block, must part from the
                                # guest's; the tracers' two, 12.7.10.3: the
                                # streak's only off mode 0Dh, which keeps dots)


def fight(m, p, tag, pl, en, seed, seen, weak=None, area=0, *mode):
    """One fight in lockstep; -> frames compared (or None on a difference).
    A FITTED player (rrsim.player_fit, RR_SIMVER 28) flies its class's
    scenario with the fit's stat block and racks poked into both blocks
    before the first step."""
    b = p.block()
    spine, state, scene = b["spine"], b["segs"]["STATE"], b["segs"]["SCENE"]
    p.command("mode", K["RRMO_FLIGHT"])
    p.wait(lambda d: d["mode"] == K["RRMO_FLIGHT"] and d["bracket"], "FLIGHT", 20.0)
    m.pause()
    try:
        m.write((state << 4) + K["RRST_SCEN"],
                struct.pack("<BBHBB", S.player_class(pl),
                            S.SHIP_NAMES.index(en), seed, K["RRSNF_SET"], area))
    finally:
        m.run()
    r = p.command("load", K["RRM_FLT"])        # INIT afresh: the scenario, and
    if not check(r[0] == 0, "%s: RRMB_LOAD FLT answered %04X" % (tag, r[0])):
        return None                            # a fresh FrameState
    g, gfmt = geometry(m, p)
    mb = (spine << 4) + K["RR_DBG_OFF"]
    fit = pl if S.player_fit(pl) else None
    ref = S.new_state(S.player_fit(pl)[0].upper() if fit else pl, en, seed)
    fs = S.FrameState()
    afs = {a: S.FrameState() for a in ARMS}
    bot = S.Bot(1)
    fev = fev2 = 0
    shots = []
    what = "%s: %s v %s seed %d" % (tag, pl, en, seed)
    m.breakpoints([{"type": "execseg", "seg": spine, "off": lstoff("rr_mailbox")}])
    f = 0
    try:
        first, post, emptied, fpod = True, None, None, None
        while f < FRAMES:
            m.run()
            M.until(m, lambda mm: mm.stopped(), "rr_mailbox (a frame's end)", guest=30.0)
            st = bytes(m.read(state << 4, S.STATE_SIZE))
            sc = bytes(m.read(scene << 4, 1024))
            if first:               # the frames since the load: the start
                first = False
                if not check(st == S.pack(ref), "%s: the block after FLT's "
                             "load is not rrsim.new_state's" % what):
                    return None
                fev = fev2 = 0
            else:
                if post is not None and p.block()["mode"] != K["RRMO_FLIGHT"]:
                    break               # (SHL's result screen: FLT frames no more)
                want = S.pack(ref)
                if st != want:
                    i = next(i for i in range(len(st)) if st[i] != want[i])
                    check(False, "%s: frame %d (tick %d): the BLOCK differs at "
                          "%d (guest %02X, rrsim %02X)" % (what, f, ref.tick, i,
                                                           st[i], want[i]))
                    return None
                out = S.frame_publish(ref, fev, fev2, fs, g, fmt=gfmt)
                errs = compare(sc, out, S.area_packet(area, [ref.WX, ref.WY, ref.WZ])[0],
                               seen)
                if errs:
                    check(False, "%s: frame %d (tick %d, fev %04X fev2 %04X): %s"
                          % (what, f, ref.tick, fev, fev2, "; ".join(errs)))
                    return None
                if not ref.flags & S.SF_ENEMY:  # (2026-12-18, 13.5.1) THE CONTACT
                    gc = contact(sc)            # with no enemy: rrsim.frame_contact's
                    wc = S.frame_contact(ref)
                    if gc != wc:
                        check(False, "%s: frame %d (tick %d): the contact %r, "
                              "rrsim.frame_contact %r" % (what, f, ref.tick, gc, wc))
                        return None
                    if wc and wc[0] == S.RRSIF_FIELD:
                        seen["a field contact"] = seen.get("a field contact", 0) + 1
                    if emptied == f - 1 and gc is None:
                        seen["an emptied field no contact"] = 1
                before = set(seen)
                note(seen, ref, fev, fev2, out, fs)
                if emptied == f - 1 and not out.get("fields") and any(
                        th.tkind == S.TK_FIELD and not th.tflags & S.TF_SALV
                        and th.tflags & S.TF_ANIM for th in ref.thing):
                    seen["an emptied field undrawn"] = 1    # (2026-12-18, 12.10.9)
                if fpod is None and out.get("fields"):
                    fpod = -f           # (the pokes below, after this frame:
                elif fpod == f - 1 and emptied is None:     # the kill's pod
                    emptied = -f        # dropped, the field the contact; a
                                        # frame later, salvaged dry)
                for k in set(seen) - before:    # ($RFSHOTS: the glass a few
                    if k.startswith(("note", "lamp", "thistle", "a heat", "a lead pip")):
                        shots.append((f + 3, k))                    # after it)
                for at, k in [x for x in shots if x[0] == f]:
                    shot(m, tag, "%s-%s" % (pl, k.replace(" ", "_")))
                for a, f2 in afs.items():   # (A4) each rule out: the same
                    setattr(S, a, False)    # block, its own FrameState
                    try:
                        o2 = S.frame_publish(ref, fev, fev2, f2, g, fmt=gfmt)
                    finally:
                        setattr(S, a, True)
                    if (o2["lines"] != out["lines"] or o2["sx"] != out["sx"]
                            or o2["marks"] != out["marks"]):    # (13.7: the pip)
                        seen["_arm " + a] = 1
                if ref.result:
                    post = (post or 0) + 1
                    if weak is None or post > POST:
                        break
            if fit and f == 0:          # the fit, in both blocks alike
                S.set_stat(ref.pstat, S.player_stat(fit))
                ref.pammo = [ref.pstat.w[0].ammo, ref.pstat.w[1].ammo]
                ref.putil = S.putil_of(S.player_utils(pl))     # (A4: its utilities)
                m.write(state << 4, S.pack(ref))
            if mode and mode[0] == "etier6" and f == 0:     # (12.7.10.4) the
                import rrship                   # enemy at TIER 6, as the spawn
                row = S.SHIP_NAMES.index(en)    # makes it (rrsim spawn_enemy):
                d = dict(S.ENEMY_SHIPS[en], w=rrship.enemy_trecs(row, 6))  # its
                S.set_stat(ref.estat, S.enemy_tier(d, 6))   # gun, both blocks
                ref.eammo = [ref.estat.w[0].ammo, ref.estat.w[1].ammo]
                ref.eenergy = ref.estat.energy_max
                ref.eutil, ref.etier = rrship.enemy_util(row, 6), 6
                m.write(state << 4, S.pack(ref))
            if mode and mode[0] in ("jam", "mantle") and f == POKE_AT:  # (A4)
                if mode[0] == "jam":    # (under the raider's FLEE LINE,
                    ref.estat.hull_max = max(ref.estat.hull_max, (    # (RR_SIMVER
                        S.ENEMY_SHIPS[en]["hull_max"]   # 62, 26.10: the hull the
                        * S.TIER_SCALE_FORMULA[0][0]) >> 6)     # old formula gave
                                                # it, or the jammed raider dies
                                                # before frame 400 and the next
                                                # fight meets SHL's result screen;
                                                # seed 1, s2's raider dies even so)
                    ref.ehull = (ref.estat.hull_max     # hull_max >> flee_shift -
                                 >> ref.prof.flee_shift) - 1    # a quarter since
                                                # RR_SIMVER 58 - so it flees and
                                                # the bot's PORTCULLIS jams it: a
                                                # third, the old line, flees no more)
                    ref.epress = max(ref.epress, S.ait_row(ref).resolve)   # (RR_SIMVER
                                                # 61, REGULUS-SPEC 26.3: and PRESSED
                                                # past its tier's resolve - the
                                                # flee line reads it)
                else:
                    ref.pshield = 0
                m.write(state << 4, S.pack(ref))
            if weak is not None and f == weak:  # the kill made near: both
                ref.ehull, ref.eshield = 1, 0   # blocks alike
                m.write(state << 4, S.pack(ref))
            if fpod is not None and fpod == -f and f:   # (2026-12-18) the
                n_ = 0                  # kill's POD dropped, both blocks alike:
                while n_ < len(ref.thing):  # the FIELD is the contact next frame
                    if ref.thing[n_].tkind == S.TK_POD:     # (13.5.1: a pod
                        S.thing_drop(ref, n_)               # comes first)
                    else:
                        n_ += 1
                S.despawn(ref)          # ...and the dead ship's flight dissolved
                m.write(state << 4, S.pack(ref))    # (a system flight's step 0):
                fpod = f                # the contact is FLT's with NO enemy
            if emptied is not None and emptied == -f and f:     # (2026-12-18,
                for n_, th in enumerate(ref.thing):     # 12.10.9) the field DRAWN
                    while th.tkind == S.TK_FIELD and th.tflags & S.TF_SALV:  # this
                        S.salvage(ref, n_)  # frame salvaged to its last load, both
                m.write(state << 4, S.pack(ref))    # blocks alike: the next FRAME
                emptied = f                 # draws no field, its pieces fly
            # the PRELUDE: the first frames turn away firing the primary -
            # the beam's misses, drawn to the crosshair; then the bot
            inp = PRELUDE if f < NPRELUDE else bot(ref) | (S.IN_BURN if S.bot_burn(ref) else 0)
            fev = fev2 = 0
            presses = (f // ROUTE_AT) if f and f % ROUTE_AT == 0 else 0
            if presses:                 # P (RR_ABI 38): FLT takes the link
                m.write((scene << 4) + K["RRSL"] + K["RRSL_ROUTE"], bytes([presses]))
            ukeys = [d[0] for e, d in (S.bot_utils(ref) if f >= NPRELUDE else [])
                     if e == S.EVT_UTIL]
            if ukeys:                   # (A4) the bot's U / V: the link's
                m.write((scene << 4) + K["RRSL"] + K["RRSL_UTIL"],    # RRSL_UTIL
                        bytes([sum(1 << k for k in set(ukeys))]))
            for t in range(TPF):
                done = ref.result       # (a finished fight's tick returns
                fev |= S.tick(ref, inp)     # at once and leaves events2 as
                if not done:                # the kill's tick wrote it)
                    fev2 |= ref.events2
                if t == 0 and presses:  # (at the end of the step's first tick)
                    S.apply_event(ref, S.EVT_ROUTE, bytes([(ref.proute + presses) % 3]))
                if t == 0:
                    for k in sorted(set(ukeys)):
                        S.apply_event(ref, S.EVT_UTIL, bytes([k]))
            m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", inp, TPF))
            m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
            f += 1
    finally:
        m.breakpoints([])
        if m.stopped():
            m.run()
    p.wait(lambda d: not d["cmd"], "the last step answered", 20.0)
    print("regulusframe: %s: %d frames equal (tick %d, %s)"
          % (what, f, ref.tick, S.RES_NAMES[ref.result] if ref.result
             else "still fighting"), flush=True)
    return f


def contact(sc):
    """The guest's contact (RRSI, 13.5.1) as rrsim.frame_contact gives it:
    (LOCAL | FIELD | POD of the flags, RANGE, POS), or None (RANGE 0)"""
    i = K["RRSI"]
    f = sc[i + K["RRSI_FLAGS"]] & (K["RRSIF_LOCAL"] | K["RRSIF_FIELD"] | K["RRSIF_POD"])
    rng = struct.unpack_from("<H", sc, i + K["RRSI_RANGE"])[0]
    if not f:
        return None if rng == 0 else ("no contact, RANGE", rng)
    return (f, rng, struct.unpack_from("<3H", sc, i + K["RRSI_POS"]))


def note(seen, ref, fev, fev2, out, fs):
    """What this frame showed, for the coverage check."""
    sx = out["sx"]

    def add(k):
        seen[k] = seen.get(k, 0) + 1
    if fev & S.EV_P_BEAM:
        add("player beam hit" if fev & S.EV_P_BEAM_HIT else "player beam miss")
    if sx["lock"] == 2:
        add("player locked")
        seen["_locked_at"] = ref.tick
    if fev2 & S.EV2_P_MSL and "_locked_at" in seen:
        add("player missile after a lock")
    if fev2 & S.EV2_E_MSL:
        add("enemy missile")
    if fev2 & S.EV2_DECOY:
        add("a missile decoyed")
    if out["flash"][0]:
        add("hit flash")
    if sx["pflash"]:
        add("cockpit flash")
    if sx["warn"] & 1:
        add("missile warning")
    if sx["comm"]:
        add("a COMM")
    if sx["pammo"][1] != 0xFF and sx["pammo"][1] < 255:
        add("alt rounds counted")
    if out.get("fields"):
        add("a debris field")
    if sx["route"]:
        add("a routing")
    if any(d[0] != 0xFF for d in fs.dots):
        add("gun dots")             # (RR_SIMVER 28: a GUN's tracers)
    if fs.burst != 0xFF:
        add("a burst")
    if any(d[0] != 0xFF and d[1] & 4 for d in fs.dots):
        add("enemy tracers")        # (12.7.10.4)
        if any(d[0] != 0xFF and not d[1] & 4 for d in fs.dots):
            add("both sides' tracers")
    for k in (0, 4):                # (A4, RR_ABI 79) the lamps and notes
        lm = (sx["util"] >> k) & 15
        if lm & 7:
            add("lamp " + S.ULAMP_NAMES[lm & 7] + (" lit" if lm & S.RRUL_LIT else ""))
    if sx["unote"]:
        add("note " + S.RRUN_TEXT[sx["unote"]])
    if fs.burst != 0xFF and S.thistle_slot(ref) >= 0:
        add("thistle spray")
    if (fev & S.EV_P_BEAM and len(ref.pstat.w) and all(
            S.fxof(w) == S.WK_FX_HEAT for w in ref.pstat.w
            if S.wk(w) == S.WK_BEAM and not w.kind & S.WK_GUN)
            and any(S.wk(w) == S.WK_BEAM and not w.kind & S.WK_GUN for w in ref.pstat.w)):
        add("a heat beam's one line")
    for mk in out["marks"]:         # (13.7, RR_ABI 193) THE LEAD PIP: a
        if mk[4] == S.RRMK_PIP:     # MASTIFF's SAKER, at PIPS places at least
            add("a lead pip")
            seen.setdefault("_pips", set()).add(tuple(mk[:2]))
            if len(seen["_pips"]) >= PIPS:
                seen["lead pip places"] = len(seen["_pips"])
    if (ref.tick - fs.ndt) & 0xFFFF < S.EXPL_T:     # (RR_SIMVER 85, 12.7.11.3)
        add("a nova's burst")       # CORONA's NOVA: the burst's lines, no beam's
    if sx["gauge"]:                 # (RR_SIMVER 30: the gauge weapon's)
        add({S.RRGA_DRW: "gauge DRW", S.RRGA_HOT: "gauge HOT",
             S.RRGA_HOTL: "gauge HOT locked"}[sx["gauge"]])


WANT = ("player beam miss", "player beam hit", "player locked",
        "player missile after a lock", "enemy missile", "a missile decoyed",
        "hit flash", "cockpit flash", "missile warning", "a COMM",
        "a debris field", "an emptied field undrawn", "a field contact",
        "an emptied field no contact", "a routing", "gun dots", "a burst",
        "gauge DRW", "gauge HOT", "gauge HOT locked",
        "lamp THS", "lamp JAM", "lamp JAM lit", "lamp BRN", "lamp BRN lit", "lamp MNT",
        "note MANTLE UP", "note JAMMER ON", "note THEY TURN TO FIGHT", "thistle spray",
        "a heat beam's one line", "enemy tracers", "both sides' tracers",
        "a lead pip", "lead pip places", "a nova's burst") + tuple("_arm " + a for a in ARMS)


def one(tag, machine):
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait_ticks(5)
        r = p.command("host", 1)
        check(r[0] == 0, "%s: RRMB_HOST answered %04X" % (tag, r[0]))
        seen = {}
        for i, (pl, en, seed, weak, area, *mode) in enumerate(FIGHTS):
            n = fight(m, p, tag, pl, en, seed, seen, weak, area, *mode)
            if n is None:
                return
            if i < len(FIGHTS) - 1 and not check(n >= FRAMES, "%s: %s v %s seed %d "
                    "ENDED at frame %d - only the last fight may end (SHL's result "
                    "screen would meet the next): re-seed it on the host's sweep"
                    % (tag, pl, en, seed, n)):
                return              # (RR_SIMVER 76: the next fight failed at
                                    # its frame 29 instead, naming nothing)
        want = [k for k in WANT if not (tag == "vga" and k == "_arm TRACER_STREAK")]
        missing = [k if not k.startswith("_arm") else "red arm: the reference without %s "
                   "frames the same" % k[5:] for k in want if not seen.get(k)]
        if tag == "vga" and seen.get("_arm TRACER_STREAK"):     # (mode 0Dh keeps
            missing.append("mode 0Dh's DOTS (the streak rule parted there)")    # its dots)
        if seen.get("planet nights", 0) < 8:    # (the turning fights carry
            missing.append("8 planet nights")   # planets across the view)
        check(not missing, "%s: the fights never showed %s - they compare less "
              "than the row claims (seen %s)" % (tag, missing, {
                  k: v for k, v in seen.items() if not k.startswith("_")}))
        print("regulusframe: %s: seen %s" % (tag, ", ".join(
            "%s %d" % (k, v) for k, v in sorted(seen.items())
            if not k.startswith("_"))), flush=True)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in ADAPTERS]
    for tag, machine in ADAPTERS + LOOKS:
        if tag in only:
            try:
                one(tag, machine)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusframe: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusframe: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
