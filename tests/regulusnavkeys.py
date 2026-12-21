#!/usr/bin/env python3
"""regulusnavkeys - Regulus Run's way into navigation BY KEYS, the owner's
way, on the emulated 5150 with CGA and the XT with VGA, the game on its own
clock (docs/REGULUS-SPEC.md 5, 17; the session REGULUS-SPEC 17 records "by
keys").

For each machine: boot, open B:/REGULUS.O88, and from then on only keys -

  1. Enter at the window: the door; the title (RRDB_MODE TITLE); O, the
     OPTIONS page: Down, Right, Right, Up each draw no more glyph cells
     than the rows or the value that changed (SHL's counter, 15.8), and an
     idle page none; Esc (page_redraw); the TITLE's own: Down, Up, a slot
     key, D on an empty slot and the next key draw only what changed
     (title_redraw, Wave H1);
  2. Down, Enter: QUICK SKIRMISH's SETUP; Down and Up: two rows, whose
     bars and the hint line's changed cells (the ENEMY row's TIER hint,
     REGULUS-SPEC 26.11), 76 cells each (setup_redraw); Down, Down to the SYSTEM row, at
     REGULUS (its default, REGULUS-SPEC 18.26.5); SETUP's Enter is a
     SKIRMISH since 2026-12-11 (`regulus-skirmish-after-run`), so the
     station flight is POKED (station_flight: the scenario RRSNF_SET | NEW |
     SYS, mode SYSTEM): the spine in mode SYSTEM with NAV in slot M2, the
     scenario RRSNF_SYS, NAV at LASTPORT (here 1) with the station as the
     local object, no enemy; RRST_SYS's dangers poked to 0 (calm: every
     jump in REGULUS crosses a zone, so no arrival is certain otherwise),
     put back before the fight; LASTPORT's hail;
  3. N (held): NAVF_OVERLAY on in the NAV block;
  4. Tab (held, released, again): the selection steps POI by POI (each
     Tab a new one) until it is the star, REGULUS (the nose starts on it);
     its console form up,
     M and M back: the form as it was on every frame, both pages
     (form_round_map); S: the FULL scan over the compact one, S: back -
     the compact scan standing, no mode set, the console as it was
     (scan_return);
  5. J (held): NAV spools (NM_SPOOL), the spine goes to mode JUMP, and with
     no key held the ship ARRIVES: the spine back in SYSTEM, NAV in
     NM_AREA, here = the star, the first area item the star pinned within
     110 of rrnav's pin (pin_t), still no enemy;
  6. Esc, Esc, Esc: SETUP, TITLE, out of the bracket - every slot empty,
     the kernel's [fsx_task] FFh, and the desktop the one before the door:
     on CGA the rendered raster pixel for pixel, on VGA the four planes and
     the card's registers byte for byte (desktop()'s note: MartyPC's VGA
     raster stays 400 lines high there). The CONTROL: in flight the same
     reading differs from the desktop's.

Every assertion reads guest state - the debug block (rrprobe) and the NAV
block in STATE read at a frame's end (the breakpoint
tests/regulusflight.py's scene() uses, so no half-written tick is read) -
never a pixel of the game.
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
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SY = N.REGULUS          # SETUP's default SYSTEM (REGULUS-SPEC 18.26.5);
DEST = 0                # the STAR, the sphere: the nose starts on it at LASTPORT
START = next(i for i, p in enumerate(SY["pois"]) if p["name"] == "LASTPORT")
MACHINES = (("cga", "os8088_5150_cga_gla"), ("vga", "os8088_xt_vga"))
FAILS = []
CLOCK_X, CLOCK_H = 560, 16      # the menu bar's clock, masked in desktop()


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusnavkeys: FAIL %s" % msg, flush=True)
    return cond


def fend():
    """The frame loop's end in the spine (regulusflight's scene())."""
    if not hasattr(fend, "off"):
        L = open(os88build.at("build/regulus.lst")).read().split("\n")
        k = next(n for n, ln in enumerate(L)
                 if "call rr_mailbox" in ln and "between frames" in ln)
        while not re.match(r"\s*\d+ ([0-9A-F]{8}) 30C0", L[k]):
            k -= 1
        fend.off = int(re.match(r"\s*\d+ ([0-9A-F]{8})", L[k]).group(1), 16)
    return fend.off


def whole(m, p):
    """STATE as a WHOLE frame left it (a breakpoint at the frame loop's end;
    the game's own clock: the next frame's ticks have not run) -> (the sim
    state, its NAV view, the debug block)."""
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": fend()}])
    try:
        for _ in range(2):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
        d = p.block()
        raw = bytes(m.read(d["segs"]["STATE"] << 4, 8192))
    finally:
        m.breakpoints([])
        m.run()
    st = S.unpack_into(S.Rec(S.STATE), S.STATE, raw[:S.STATE_SIZE])
    st.nav = bytearray(raw[K["RRST_NAV"]:K["RRST_NAV"] + S.nvb()["SIZE"]])
    return st, N.NavView(st.nav), d, raw


def pin_t(sy=None, dest=None):
    """The arrival's pin for DEST (the first area item's t) as rrnav makes
    it: a calm flight from the start, N, J - the planet's was
    T_PLANET_NEAR, the star's is its own (the sun's disc)"""
    import rrgal as G
    c = G.parse_record(G.system_bytes(sy or SY))
    c["danger"] = 0
    for z in c["zones"]:
        z["danger"] = 0
    sy = G.parse_record(G.system_bytes(c))
    dest = DEST if dest is None else dest
    st = N.new_flight(sy, "CORSAIR", 1)
    N.spine_step(st, sy, 0, 2)
    N.spine_step(st, sy, 0x1000, 1)
    N.spine_step(st, sy, 0, 80)
    while N.NavView(st.nav).sel != dest:
        N.spine_step(st, sy, 0x0400, 1)
        N.spine_step(st, sy, 0, 1)
    N.spine_step(st, sy, 0x2000, 1)
    for _ in range(4000):
        N.spine_step(st, sy, 0, 1)
        v = N.NavView(st.nav)
        if v.mode == N.NM_AREA and v.here == dest:
            return v.items()[0]["t"]
    raise AssertionError("no arrival at %d" % dest)


CALMED = []                     # calm()'s record as it stood, while calm


def calm(m, p):
    """RRST_SYS's record with every danger 0 (a poke before the first jump,
    so the arrival is certain whatever seed the real clock gave the start:
    every jump in REGULUS crosses a zone, 18.26.1) -> the record it held,
    for uncalm(). The F9 file carries the calm record, so it replays as
    the flight flew."""
    import rrgal as G
    raw = whole(m, p)[3][K["RRST_SYS"]:K["RRST_SYS"] + 512]
    c = G.parse_record(bytes(raw))
    c["danger"] = 0
    for z in c["zones"]:
        z["danger"] = 0
    poke_sys(m, p, G.system_bytes(c))
    real = G.system_bytes(G.parse_record(bytes(raw)))
    CALMED[:] = [real]
    return real


def poke_sys(m, p, b):
    M.heap_read(m, lambda mm: mm.write(
        (p.block()["segs"]["STATE"] << 4) + K["RRST_SYS"], bytes(b)), "RRST_SYS")


def nav_now(m, p):
    """The NAV block, cheaply (a paused read: for WAITING only - every
    assertion takes whole())."""
    def rd(mm):
        seg = p.block()["segs"]["STATE"]
        return bytes(mm.read((seg << 4) + K["RRST_NAV"], S.nvb()["SIZE"]))
    return N.NavView(bytearray(M.heap_read(m, rd, "the NAV block")))


def hold(m, p, name, cond, what, guest=10.0):
    """A HELD key (NAV samples the key map once a frame: a tap can fall
    between two samples) until cond(NavView) holds, then released."""
    m.key(name, down=True, up=False)
    try:
        box = {}

        def ok(mm):
            box["nv"] = nav_now(mm, p)
            return cond(box["nv"])
        M.until(m, ok, what, guest=guest, poll=0.05)
    finally:
        m.key(name, down=False, up=True)
    p.wait_ticks(3)
    return box["nv"]


def desktop(m, tag):
    """The desktop as the machine shows it: on CGA the card's rendered
    raster; on VGA its four planes (mode 12h's 38,400 bytes each) and its
    CRTC, sequencer and graphics registers and misc output, read back - NOT
    the raster, which MartyPC's VGA keeps at the game's 400 lines after the
    bracket although every one of those registers reads mode 12h's again
    (seen 2026-12-06: a FLIGHT, Esc out, fbuf 640x400 with the registers
    and the BIOS mode byte identical to the desktop's before the door)."""
    if tag != "vga":
        w, h, data = m.fbuf()
        data = bytearray(data)
        bpp = len(data) // (w * h)
        for y in range(CLOCK_H):        # the menu bar's CLOCK masked: the
            a = (y * w + CLOCK_X) * bpp     # fight's minutes can carry its
            data[a:(y + 1) * w * bpp] = bytes((y + 1) * w * bpp - a)  # minute
        return ("raster", w, h, bytes(data))
    m.pause()
    try:
        regs = []
        for idx, dat, n in ((0x3D4, 0x3D5, 0x19), (0x3C4, 0x3C5, 5),
                            (0x3CE, 0x3CF, 9)):
            i0 = m.inb(idx)
            for i in range(n):
                m.outb(idx, i)
                regs.append(m.inb(dat))
            m.outb(idx, i0)
        regs.append(m.inb(0x3CC))
    finally:
        m.run()
    pl = []
    for q in m.planes():
        q = bytearray(q)
        for y in range(CLOCK_H + 2):    # (mode 12h: 80 bytes a row)
            q[y * 80 + CLOCK_X // 8:(y + 1) * 80] = bytes(80 - CLOCK_X // 8)
        pl.append(bytes(q))
    return ("planes", bytes(regs), tuple(pl))


def differ(a, b):
    if a[0] == "raster":
        bd = [i for i, (x, y) in enumerate(zip(a[3], b[3])) if x != y]
        bpp = len(a[3]) // max(1, a[1] * a[2])
        xy = [((i // bpp) % a[1], (i // bpp) // a[1]) for i in bd]
        box = ((min(x for x, _ in xy), min(y for _, y in xy),
                max(x for x, _ in xy), max(y for _, y in xy)) if xy else None)
        return ("%dx%d, %d bytes, against %dx%d, %d bytes: %d differ, in %s"
                % (a[1], a[2], len(a[3]), b[1], b[2], len(b[3]), len(bd), box))
    return ("registers %s against %s; plane bytes differing %s"
            % (a[1].hex(), b[1].hex(), [sum(x != y for x, y in zip(p, q))
                                        for p, q in zip(a[2], b[2])]))


def snd_ctl(m, p):
    """SND's control block (REGULUS-SPEC 14.4): its linear address."""
    def rd(mm):
        seg, mid = p.block()["slots"]["S"]
        if not seg or mid != K["RRM_SND"]:
            return None
        hdr = bytes(mm.read(seg << 4, 16))
        return (seg << 4) + struct.unpack_from("<H", hdr, K["RRH_CTX"])[0] + K["RRC_SIZE"]
    return M.heap_read(m, rd, "SND's control block")


def songs():
    if not hasattr(songs, "n"):
        inc = open(os88build.at("build/rrgen/rrsnd.inc")).read()
        songs.n = {n.lower(): int(v) for n, v in
                   re.findall(r"^SONG_(\w+) equ (\d+)", inc, re.M)}
        songs.inv = {v: k for k, v in songs.n.items()}
    return songs.n


def song_now(m, p):
    a = snd_ctl(m, p)
    return m.read(a + K["RRSNC_SONG"], 1)[0]


def state_byte(m, p, off):
    return M.heap_read(m, lambda mm: mm.read(
        (p.block()["segs"]["STATE"] << 4) + off, 1)[0], "a STATE byte")


def intercept_seed(st0):
    """A seed under which a J now, at the selection, is intercepted (the
    reference decides, as t_regulus_navmod's), or None."""
    for sd in range(1, 600):
        st = S.unpack_start(S.pack_start(st0))
        st.seed = sd
        N.spine_step(st, SY, 0x2000, 1)
        for k in range(800):
            N.spine_step(st, SY, 0, 1)
            nv = N.NavView(st.nav)
            if nv.mode == N.NM_AREA and k > 8:
                return None
            if nv.mode == N.NM_DROP:
                if nv.here == 0xFF:
                    return sd
                break
    return None


def map_jump_saved(m, p, tag):
    """THE MAP's J, RECORDED (REGULUS-SPEC 17.14, EVT_SELECT), and F9 by
    keys: M (mode MAP), Down to the next POI (twice if that is here), J -
    the spine back in SYSTEM, NAV bound for that POI, the drive's jump to
    its end; F9; FLIGHT00.RRC flushed off B: and replayed by
    rrnav.play_system, and its stream carries the choice as an EVENT before
    the J. Nothing of the guest's state is poked before this (the fight
    below pokes): the file must replay as the flight flew. -> where NAV is"""
    npoi = len(SY["pois"])
    M.until(m, lambda mm: nav_now(mm, p).charge == 0 and nav_now(mm, p).mode
            == N.NM_AREA, "the drive to charge", guest=20.0)
    nv = nav_now(m, p)
    sel = nv.sel if nv.sel != 0xFF else (nv.here if nv.here != 0xFF else 0)
    downs = 1 if (sel + 1) % npoi != nv.here else 2
    pick = (sel + downs) % npoi
    key(p, "KeyM", "M: the map")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    # THE CHOICE TAKES ITS PATH WITH IT (the owner's report: Up and Down left
    # the dotted path to the old choice behind): Down then Up must give back
    # the map as it was, pixel for pixel - the old bracket and path XORed
    # away, the list's two lines and the info redrawn
    # (VGA: the four planes whole, so BOTH of mode 0Dh's pages - the map is
    # drawn on each - and not only the one on the glass)
    def grab():
        if tag == "vga":
            return b"".join(bytes(q) for q in m.planes())
        return bytes(m.fbuf(0)[2])
    f0 = grab()
    key(p, "ArrowDown", "Down: the map's choice (and back)")
    p.wait_ticks(3)
    mid = grab()
    key(p, "ArrowUp", "Up: the choice back")
    p.wait_ticks(3)
    f1 = grab()
    nd = sum(1 for a, b in zip(f0, f1) if a != b)
    check(mid != f0 and nd == 0, "%s: the map after Down and Up is not the "
          "map before it: %d bytes differ (Down changed %s) - the old "
          "choice's path or bracket was left on the screen" % (
              tag, nd, "something" if mid != f0 else "NOTHING"))
    for _ in range(downs):
        key(p, "ArrowDown", "Down: the map's choice")
    RF.shot(m, tag, "k4m-map")
    # J engages; so does Enter (17.12.1, the owner's ask): each leg one
    eng = "KeyJ" if tag == "cga" else "Enter"
    key(p, eng, "%s: engage from the map" % eng)
    p.wait(lambda d: d["mode"] in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]),
           "the map's J back to flight", 20.0)
    M.until(m, lambda mm: nav_now(mm, p).mode in (N.NM_SPOOL, N.NM_JUMP,
                                                  N.NM_DROP),
            "the map's J to spool", guest=10.0)
    nv = nav_now(m, p)
    check(nv.dest == pick, "%s: the map's J: NAV bound for %d, not the map's "
          "choice %d" % (tag, nv.dest, pick))
    box = {}

    def done(mm):
        box["nv"] = nav_now(mm, p)
        return box["nv"].mode == N.NM_AREA
    M.until(m, done, "the map's jump to end", guest=120.0)
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 20.0)
    key(p, "F9", "F9: save")
    p.wait_ticks(120)                   # (the save's disk work: guest time)
    d = p.block()
    check(d["err"] == 0, "%s: F9: RRE %d" % (tag, d["err"]))
    import subprocess
    import tempfile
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
        if not check(r.returncode == 0, "%s: F9 wrote no FLIGHT00.RRC on B: "
                     "(%s)" % (tag, r.stderr.strip())):
            return box["nv"].here
        data = open(rrc, "rb").read()
    h = S.parse_rrc(data)
    evs = []
    try:
        import rrgal as G
        ok, msg, fin = N._with_nav(G.parse_record(h["sysrec"]), S.play, data, events=evs)
    except AssertionError as e:         # NAV would change a recorded word:
        ok, msg, fin = False, "rrnav parted: %s" % e, None  # the jump went
                                        # elsewhere than the flight's
    sel_ev = [e for e in evs if e[1] == S.EVT_SELECT]
    check(ok and h["sysrec"] and sel_ev and sel_ev[-1][2] == bytes([pick])
          and fin and N.NavView(fin.nav).here == box["nv"].here,
          "%s: F9's flight (%d ticks, %d bytes) replayed by rrnav: %s, events "
          "%r, here %s (want the map's choice %d as an EVT_SELECT, and NAV "
          "where the guest's is, %d)" % (tag, h["ticks"], len(data), msg, evs,
                                        fin and N.NavView(fin.nav).here,
                                        pick, box["nv"].here))
    rec = bytes(h["sysrec"])
    if CALMED:                          # (the record carries calm()'s dangers:
        import rrgal as G               # the file is the calm record, which
        real = G.system_bytes(G.generate(G.regulus_context()))     # regenerates
        c = G.parse_record(real)        # from nothing - so: it is REGULUS'
        c["danger"] = 0                 # own with its dangers 0, and REGULUS'
        for z in c["zones"]:            # own regenerates)
            z["danger"] = 0
        ok2 = rec == G.system_bytes(c) and real == CALMED[0]
        msg2 = "the calm record is REGULUS' with its dangers 0, and REGULUS regenerates" \
            if ok2 else "the record is not REGULUS' calmed"
    else:
        try:
            ok2, msg2, _ = N.play_system(data)
        except AssertionError as e:
            ok2, msg2 = False, "rrnav parted: %s" % e
    check(ok2, "%s: rrnav.play_system: %s" % (tag, msg2))
    print("regulusnavkeys: %s: the map's Down/Up left it as it was; its %s to "
          "%d recorded as an EVENT; F9's FLIGHT00.RRC (%d ticks, %d bytes) "
          "replays: %s" % (tag, "J" if eng == "KeyJ" else "Enter", pick,
                           h["ticks"], len(data), msg), flush=True)
    return box["nv"].here


def fight_music(m, p, tag, at):
    """THE FIGHT IN A SYSTEM PLAYS combat (REGULUS-SPEC 14.3, the owner's
    report of 2026-12-06): from `at`, Tab to LANEGATE and back across the
    belt, J, until intercepted (a seed the reference says is intercepted
    poked before each J, so it is the first jump in practice); SND's song
    is `system` before, `combat` while the enemy is present (the intercept
    sting may come first), and `system` or `jump` again once the fight is
    won (the host writes FS_result, as regulussong does). On the speaker
    the host's RRSNCF_SPKMUS lets SYSTEM's music sound, so its song is
    there to read."""
    n = songs()
    a = snd_ctl(m, p)
    spk = m.read(a + K["RRSNC_BE"], 1)[0] == K["RRSNB_SPK"]
    if spk:
        M.heap_read(m, lambda mm: mm.write(snd_ctl(mm, p) + K["RRSNC_FLAGS"],
                                           bytes([K["RRSNCF_SPKMUS"]])), "SPKMUS")
    nm = lambda v: songs.inv.get(v, v)                      # noqa: E731

    def song_is(want, what, guest=20.0):
        box = {}

        def ok(mm):
            box["s"] = song_now(mm, p)
            return box["s"] in want
        try:
            # host: the deadline is guest= seconds; poll is only how often guest state is read
            M.until(m, ok, what, guest=guest, poll=0.1)
        except M.MartyError:
            pass
        return box.get("s")

    # Already intercepted (the jump before this leg met an enemy: in a
    # generated system whether it does hangs on the tick the keys landed
    # on) - that IS the fight; the rest of the leg holds as it stands.
    fought = bool(state_byte(m, p, S.offs_of("flags")) & S.SF_ENEMY)
    if fought:
        print("regulusnavkeys: %s: already intercepted on the way to POI %d: "
              "that fight is the leg's" % (tag, at), flush=True)
    else:
        got = song_is((n["system"],), "the system's song before the fight")
        check(got == n["system"], "%s: before the fight SND plays %s, not system"
              % (tag, nm(got)))
    lg = next((i for i, q in enumerate(SY["pois"]) if q["name"] == "LANEGATE"),
              None)                         # (a galaxy's system names its
    if lg is None:                          # gates for their nodes: its
        lg = next(i for i, q in enumerate(SY["pois"])   # first, then)
                  if q["kind"] == N.K_GATE)
    here = at
    for go in range(0 if fought else 6):
        dest = lg if here != lg else DEST
        nv = nav_now(m, p)
        if not nv.flags & N.NVF_OVERLAY:    # (out of subspace the overlay
            nv = hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY,  # is
                      "N: the overlay back on for Tab")     # off, 17.6)
        for _ in range(len(SY["pois"]) + 2):
            if nv.sel == dest:
                break
            b = nv.sel
            nv = hold(m, p, "Tab", lambda v, b=b: v.sel != b, "Tab to step on")
        if not check(nv.sel == dest, "%s: Tab never reached POI %d" % (tag, dest)):
            return
        M.until(m, lambda mm: nav_now(mm, p).charge == 0, "the drive to "
                "charge", guest=20.0)
        st, nv, d, _ = whole(m, p)
        sd = intercept_seed(st)
        if sd is not None:
            M.heap_read(m, lambda mm: mm.write(
                (p.block()["segs"]["STATE"] << 4) + S.offs_of("seed"),
                struct.pack("<H", sd)), "the seed")
        hold(m, p, "KeyJ", lambda v: v.mode in (N.NM_SPOOL, N.NM_JUMP), "J")
        box = {}

        def out(mm):
            box["f"] = state_byte(mm, p, S.offs_of("flags"))
            box["nv"] = nav_now(mm, p)
            return box["f"] & S.SF_ENEMY or (box["nv"].mode == N.NM_AREA
                                             and box["nv"].here == dest)
        M.until(m, out, "an interception or the arrival", guest=120.0)
        if box["f"] & S.SF_ENEMY:
            fought = True
            break
        here = dest
        check(not box["nv"].flags & N.NVF_OVERLAY and box["nv"].sel == dest,
              "%s: out of subspace at POI %d the overlay flags %02X, the "
              "selection %d: the overlay must be OFF and the selection "
              "latched (REGULUS-SPEC 17.6)" % (tag, dest, box["nv"].flags,
                                               box["nv"].sel))
        song_is((n["system"],), "the system's song after an arrival")
    if not check(fought, "%s: six jumps across the belt and no interception"
                 % tag):
        return
    got = song_is((n["combat"],), "combat in the fight", guest=30.0)
    # (an interception's tick sets SF_ENEMY in JUMP, and SND keys JUMP |
    # SN_FIGHT to combat at once; the mode row SYSTEM comes a tick or so
    # after - so the mode is read once it has come, and the song again)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM in the fight", 10.0)
    except rrprobe.ProbeError:
        pass
    d = p.block()
    got = song_is((n["combat"],), "combat in the fight, in SYSTEM", guest=5.0)
    check(got == n["combat"] and d["mode"] == K["RRMO_SYSTEM"],
          "%s: intercepted (mode %d) SND plays %s, not combat (REGULUS-SPEC "
          "14.3)" % (tag, d["mode"], nm(got)))
    RF.shot(m, tag, "k5-fight")
    st, fl, rng, lit = contact(m, p)        # the drop-out: the overlay off,
    nv = nav_now(m, p)                      # and the contact the ENEMY's
    check(not nv.flags & N.NVF_OVERLAY and fl & K["RRSIF_LIVE"]
          and not fl & (K["RRSIF_LOCAL"] | K["RRSIF_NOTGT"]),
          "%s: intercepted: the overlay flags %02X (want off), the "
          "instruments' flags %02X (want LIVE, the enemy's - not the local "
          "object's, REGULUS-SPEC 13.3)" % (tag, nv.flags, fl))
    M.heap_read(m, lambda mm: mm.write(
        (p.block()["segs"]["STATE"] << 4) + S.offs_of("result"),
        bytes([S.RES_WON])), "FS_result")
    M.until(m, lambda mm: not state_byte(mm, p, S.offs_of("flags")) & S.SF_ENEMY,
            "the encounter to dissolve", guest=20.0)
    got = song_is((n["system"], n["jump"]), "the mode's song after the fight",
                  guest=30.0)
    d = p.block()
    want = n["jump"] if d["mode"] == K["RRMO_JUMP"] else n["system"]
    check(got == want, "%s: the fight won (mode %d) SND plays %s, not %s"
          % (tag, d["mode"], nm(got), nm(want)))
    print("regulusnavkeys: %s: the fight's music (%s): system, combat in the "
          "fight, %s after it" % (tag, "speaker" if spk else "FM", nm(got)),
          flush=True)
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM again", 120.0)
    M.until(m, lambda mm: nav_now(mm, p).mode == N.NM_AREA, "NAV in AREA",
            guest=30.0)
    st, fl, rng, lit = contact(m, p)        # after the kill: the local
    loc = bool(fl & K["RRSIF_LOCAL"])       # object's again, if there is one
    check(loc == bool(st.lkind) and (not loc or rng == st.lrange),
          "%s: after the fight the instruments' flags %02X, RANGE %d, the "
          "area's local object kind %d (lrange %d): the contact must return "
          "to the local object iff there is one" % (tag, fl, rng, st.lkind,
                                                    st.lrange))
    print("regulusnavkeys: %s: out of subspace the overlay off; the contact "
          "the enemy's in the fight, then %s" % (
              tag, "the station's (%d hu)" % rng if loc else "none (open "
              "space: RNG dark)"), flush=True)


def lowers(m, p, n):
    """The lower console (the rows under the 3D view) at n frame ends in a
    row - on a two-page mode (VGA here) the pages alternate on the glass,
    so both are seen."""
    out = []
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": fend()}])
    try:
        for _ in range(n):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
            wd, ht, data = m.fbuf(0)
            out.append(bytes(data[int(ht * 0.70) * wd * 3:]))
    finally:
        m.breakpoints([])
        m.run()
    return out


def form_round_map(m, p, tag):
    """THE CONSOLE FORM ACROSS THE MAP (the owner's report: "when returning
    from map mode to flight mode, if a scan is up, the speed indicator is
    drawn over it"): REGULUS's POI form up (the overlay on, the crosshair
    on the selection - RRSI_CONS 1), M, M back; once the form is up again,
    the lower console on every frame end - both pages - is the form as it
    stood before M. VID's first pass on a mode set's SECOND page drew every
    instrument, the form's blocks included."""
    def cons(mm):
        seg = p.block()["segs"]["SCENE"]
        return mm.read((seg << 4) + K["RRSI"] + K["RRSI_CONS"], 1)[0]
    M.until(m, lambda mm: cons(mm) == 1, "REGULUS's console form", guest=10.0)
    p.wait_ticks(20)
    before = set(lowers(m, p, 4))
    key(p, "KeyM", "M: the map, the form up")
    p.wait(lambda d: d["mode"] == K["RRMO_MAP"], "the map", 20.0)
    p.wait_ticks(4)
    key(p, "KeyM", "M: back to flight")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the map", 20.0)
    M.until(m, lambda mm: cons(mm) == 1, "the form again", guest=10.0)
    f0 = p.block()["frames"]            # (FRAMES, not ticks: each page has
    p.wait(lambda d: d["frames"] >= f0 + 3, "three frames", 20.0)  # had one
    after = lowers(m, p, 6)
    bad = [k for k, a in enumerate(after) if a not in before]
    d = os.environ.get("RFSHOTS")
    if d and bad:                       # (for a person: what was over it)
        os.makedirs(d, exist_ok=True)
        wd = m.fbuf(0)[0]
        for k in bad[:2]:
            M.write_png_rgb(os.path.join(d, "%s-k2m-bad%d.png" % (tag, k)), wd,
                            len(after[k]) // (wd * 3), after[k])
        M.write_png_rgb(os.path.join(d, "%s-k2m-before.png" % tag), wd,
                        len(after[0]) // (wd * 3), sorted(before)[0])
    RF.shot(m, tag, "k2m-form-after-map")
    check(len(before) <= 2 and not bad, "%s: the console form after M and M "
          "back: %d of 6 frame ends show a lower console the form did not "
          "have before M (frames %r; %d distinct before) - an instrument "
          "drawn over the form" % (tag, len(bad), bad, len(before)))


def geom_gen(m, p):
    """The adapter geometry's GENERATION (RRG_GEN, bumped at every mode set:
    the whole cockpit drawn again) - SCR's context's copy, slot M3."""
    def rd(mm):
        seg = p.block()["slots"]["M3"][0]
        ctx = struct.unpack("<H", bytes(mm.read((seg << 4) + K["RRH_CTX"], 2)))[0]
        return mm.read((seg << 4) + ctx + K["RRC_GEOM"] + K["RRG_GEN"], 1)[0]
    return M.heap_read(m, rd, "the geometry's generation")


def panel(m, p):
    """(RRSI_CONS, RRSP_SIT, RRSP_FORM, the mode) now."""
    seg = p.block()["segs"]["SCENE"]
    return (m.read((seg << 4) + K["RRSI"] + K["RRSI_CONS"], 1)[0],
            m.read((seg << 4) + K["RRSP"] + K["RRSP_SIT"], 1)[0],
            m.read((seg << 4) + K["RRSP"] + K["RRSP_FORM"], 1)[0], p.block()["mode"])


def scan_return(m, p, tag):
    """THE S RULE and THE FULL SCAN'S RETURN (REGULUS-SPEC 17.12; the owner,
    2026-12-07: "returning from the full scan ... is redrawing the whole
    screen - not just the viewfinder and mini-scan"): REGULUS's COMPACT scan
    up by itself (the overlay, the crosshair on it), the FIRST S opens the
    FULL scan (mode PANEL) with the compact one standing (RRSI_CONS 1); S
    closes it: SYSTEM again, the compact scan the panel again (POI,
    CONSOLE), NO MODE SET (the geometry's generation as it was - the return
    redraws the view, not the cockpit: a second SYSTEM request made it a
    mode set) and the lower console on every frame end, both pages, as it
    stood before S."""
    M.until(m, lambda mm: panel(mm, p)[0] == 1, "REGULUS's compact scan", guest=10.0)
    p.wait_ticks(10)
    before = set(lowers(m, p, 4))
    g0 = geom_gen(m, p)
    key(p, "KeyX", "X: the full scan, the compact one up")
    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the full scan (PANEL)", 20.0)
    p.wait_ticks(6)
    c = panel(m, p)
    check(c[0] == 1, "%s: S on the compact scan opened the full one and took the "
          "compact one down (RRSI_CONS %d): it stands under the full scan" % (tag, c[0]))
    key(p, "KeyX", "X: the full scan down")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the full scan", 20.0)
    f0 = p.block()["frames"]
    p.wait(lambda d: d["frames"] >= f0 + 4, "four frames", 20.0)
    after = lowers(m, p, 6)
    g1 = geom_gen(m, p)
    c = panel(m, p)
    bad = [k for k, a in enumerate(after) if a not in before]
    RF.shot(m, tag, "k2s-full-scan-back")
    check(g1 == g0, "%s: the full scan's return was a MODE SET (generation %d -> %d): "
          "the whole cockpit drawn again, not the view alone" % (tag, g0, g1))
    check(c[:3] == (1, K["RRPS_POI"], K["RRPF_CONSOLE"]) and c[3] == K["RRMO_SYSTEM"],
          "%s: after the full scan the panel is (cons %d, situation %d, form %d, mode "
          "%d): want the compact scan back as it stood (1, POI, CONSOLE, SYSTEM)" % ((tag,) + c))
    check(len(before) <= 2 and not bad, "%s: after the full scan %d of 6 frame ends "
          "show a lower console the compact scan did not have before S (frames %r) - "
          "something redrawn over it, or the console drawn again" % (tag, len(bad), bad))
    if g1 == g0 and not bad:
        print("regulusnavkeys: %s: S on REGULUS's compact scan - the full scan over it, "
              "S back: the compact scan stands, no mode set, the console untouched"
              % tag, flush=True)


def contact(m, p):
    """At a frame's end: (the sim state, the instrument block's flags, its
    RANGE, the RNG readout's pixels on the glass)."""
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"], "off": fend()}])
    try:
        for _ in range(2):
            if m.stopped():
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end", guest=20.0)
        d = p.block()
        raw = bytes(m.read(d["segs"]["STATE"] << 4, S.STATE_SIZE))
        si = bytes(m.read((d["segs"]["SCENE"] << 4) + K["RRSI"], K["RRSI_SIZE"]))
        glass = rng_cells(m)
    finally:
        m.breakpoints([])
        m.run()
    st = S.unpack_into(S.Rec(S.STATE), S.STATE, raw)
    return st, si[K["RRSI_FLAGS"]], struct.unpack_from("<H", si, K["RRSI_RANGE"])[0], glass


def rng_cells(m):
    """The RNG readout's six cells on the glass (rrpanel's "lo" layout, the
    TS_RANGE text) - distinct pixel values: 1 is an empty well."""
    if not hasattr(rng_cells, "at"):
        import rrpanel as RP
        _, inst, _ = RP.build("cga")
        i = next(i for i in inst if i["type"] == RP.IT_TEXT and i["src"] == RP.TS_RANGE)
        rng_cells.at = (i["x"], i["y"], 6 * 8, 8)
    wd, ht, data = m.fbuf(0)
    sx, sy = wd // 320, ht // 200
    x0, y0, w, h = rng_cells.at
    px = set()
    for y in range(y0 * sy, (y0 + h) * sy):
        for x in range(x0 * sx, (x0 + w) * sx):
            q = (y * wd + x) * 3
            px.add(bytes(data[q:q + 3]))
    return len(px)


def song_is(m, p, want, what, guest=3.0):
    """SND's song becomes `want` within `guest` seconds -> what it was."""
    box = {}

    def ok(mm):
        box["s"] = song_now(mm, p)
        return box["s"] == want
    try:
        # host: the deadline is guest= seconds; poll is only how often guest state is read
        M.until(m, ok, what, guest=guest, poll=0.1)
    except M.MartyError:
        pass
    return box.get("s")


def station_legs(m, p, tag):
    """THE SONG UNDER EVERY EXIT (REGULUS-SPEC 14.3's table, the owner's
    "accepting a station's hail then selecting LEAVE leaves the station
    music playing") and THE CONTACT with no enemy (13.3, RR_ABI 19: the
    RNG readout is the local object's), at LASTPORT's start: the song
    `system` within 3 s of the start (it played `combat` for ~10 s: the
    enemy bit was looked at every SN_POLLT services); RNG lit with the
    station's range, the same STATE word NAV's DOCK offer tests, counting
    down under thrust; the hail answered (C), LEAVE: `system`; C again,
    REQUEST DOCKING: `station`; Esc: `system`."""
    n = songs()
    nm = lambda v: songs.inv.get(v, v)                      # noqa: E731
    got = song_is(m, p, n["system"], "the system's song at the start")
    check(got == n["system"], "%s: 3 s into a SYSTEM flight at LASTPORT "
          "SND plays %s, not system (no enemy is present)" % (tag, nm(got)))
    st, fl, rng, lit = contact(m, p)
    check(st.lkind and fl & K["RRSIF_NOTGT"] and fl & K["RRSIF_LOCAL"]
          and rng == st.lrange and rng > 0 and lit > 1,
          "%s: at LASTPORT with no enemy the instruments' contact: local "
          "object kind %d, flags %02X (want NOTGT|LOCAL), RANGE %d against "
          "the station's lrange %d, the RNG readout %d colours (want text)"
          % (tag, st.lkind, fl, rng, st.lrange, lit))
    m.key("KeyW", down=True, up=False)      # thrust at the station (W), then S
    p.wait_ticks(30)                        # back to a stop (thold: it
    m.key("KeyW", down=False, up=True)      # stops at 0 on the way through)
    m.key("KeyS", down=True, up=False)
    p.wait_ticks(60)
    m.key("KeyS", down=False, up=True)
    st2, fl2, rng2, lit2 = contact(m, p)
    check(fl2 & K["RRSIF_LOCAL"] and rng2 == st2.lrange and rng2 < rng
          and lit2 > 1, "%s: closing on LASTPORT the RNG readout's range "
          "went %d -> %d (lrange %d, flags %02X, %d colours): it must count "
          "down with the station's" % (tag, rng, rng2, st2.lrange, fl2, lit2))
    RF.shot(m, tag, "k1r-station-range")
    # the hail answered, LEAVE
    key(p, "KeyC", "C: answer LASTPORT's hail")
    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the viewfinder", 20.0)
    p.wait_ticks(20)
    key(p, "ArrowDown", "Down: LEAVE")
    for _ in range(3):
        key(p, "Enter", "Enter: LEAVE")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM", 6.0)
            break
        except M.MartyError:
            pass
    got = song_is(m, p, n["system"], "system after LEAVE", guest=6.0)
    check(p.block()["mode"] == K["RRMO_SYSTEM"] and got == n["system"],
          "%s: the station's hail answered, LEAVE: mode %d, SND plays %s "
          "(want SYSTEM and system)" % (tag, p.block()["mode"], nm(got)))
    # C again: the station hailed, REQUEST DOCKING, the dock screen, Esc
    key(p, "KeyC", "C: hail LASTPORT")
    p.wait(lambda d: d["mode"] == K["RRMO_PANEL"], "the viewfinder", 20.0)
    p.wait_ticks(20)
    for _ in range(3):
        key(p, "Enter", "Enter: REQUEST DOCKING")
        try:
            p.wait(lambda d: d["mode"] == K["RRMO_DOCK"], "DOCK", 6.0)
            break
        except M.MartyError:
            pass
    got = song_is(m, p, n["station"], "station docked", guest=6.0)
    check(p.block()["mode"] == K["RRMO_DOCK"] and got == n["station"],
          "%s: REQUEST DOCKING: mode %d, SND plays %s (want DOCK and "
          "station)" % (tag, p.block()["mode"], nm(got)))
    key(p, "Escape", "Esc: leave the dock screen")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM again", 20.0)
    got = song_is(m, p, n["system"], "system after the dock", guest=6.0)
    check(got == n["system"], "%s: the dock screen left by Esc: SND plays "
          "%s, not system - the station's song outlived its state"
          % (tag, nm(got)))
    print("regulusnavkeys: %s: the songs under every exit (start, LEAVE, "
          "the dock, Esc) and RNG on the station (%d -> %d hu)"
          % (tag, rng, rng2), flush=True)


def cells(m, p):
    """SHL's glyph-cell counter (sh_ncell in its bss, REGULUS-SPEC 15.8: it
    only grows; the word at sh_ncnt in its image says where), read paused."""
    if not hasattr(cells, "off"):
        L = open(os88build.at("build/rrshl.lst")).read().split("\n")
        k = next(n for n, ln in enumerate(L) if re.search(r"\ssh_ncnt:", ln))
        while not re.match(r"\s*\d+ ([0-9A-F]{8}) [\[0-9A-F]", L[k]):
            k += 1
        cells.off = int(re.match(r"\s*\d+ ([0-9A-F]{8})", L[k]).group(1), 16)

    def rd(mm):
        seg = p.block()["slots"]["M1"][0]
        at = struct.unpack("<H", bytes(mm.read((seg << 4) + cells.off, 2)))[0]
        return struct.unpack("<H", bytes(mm.read((seg << 4) + at, 2)))[0]
    return M.heap_read(m, rd, "SHL's cell counter")


def page_redraw(m, p, tag):
    """THE PAGES' REDRAW RULE (REGULUS-SPEC 15.8): on the title's OPTIONS
    page an arrow redraws the two rows whose colours changed and nothing
    else - two rows of SH_OROW glyphs - and a value redraws that value's
    changed characters; on SETUP Down redraws its two menu rows and the
    whose-line's changed characters. Counted by SHL's own counter of glyph
    cells drawn, before and after each key; the page left as it was."""
    orow = 29                           # "F1 BACKDROP INTERLACE  < ON  >"
    key(p, "KeyO", "the OPTIONS page")
    p.wait_ticks(8)
    steps = (("ArrowDown", 2 * orow, "Down: the two option rows"),
             ("ArrowRight", 1, "Right: STAR DUST 16 -> 12, one cell"),
             ("ArrowRight", 1, "Right: 12 -> 16 again"),
             ("ArrowUp", 2 * orow, "Up: the two rows again"))
    for k, want, what in steps:
        c0 = cells(m, p)
        key(p, k, what)
        p.wait_ticks(6)
        n = (cells(m, p) - c0) & 0xFFFF
        check(n == want, "%s: OPTIONS %s drew %d glyph cells (want %d: no "
              "more than what changed - 15.8)" % (tag, what, n, want))
    c0 = cells(m, p)
    p.wait_ticks(20)
    n = (cells(m, p) - c0) & 0xFFFF
    check(n == 0, "%s: OPTIONS with no key drew %d cells in 20 ticks" % (tag, n))
    key(p, "Escape", "OPTIONS -> the title")
    p.wait_ticks(8)
    print("regulusnavkeys: %s: OPTIONS - an arrow redraws its two rows (%d "
          "cells), a value its one cell, an idle page nothing" % (tag, 2 * orow),
          flush=True)


def title_redraw(m, p, tag):
    """THE FRONT SCREEN'S REDRAW (REGULUS-SPEC 15.8, 19.7.1; Wave H1), on a
    fresh disk: Down and Up redraw the two choices' fields (18 cells each,
    their colours swapped), a slot key the card's one changed digit (two
    empty slots: the same frame, the same WREN on the plate, 15.9), D on an
    empty slot the foot bar as SLOT 2 IS EMPTY - the 30 of its 40 cells
    that differ from the hint, the bar centred (15.9) - the next key the
    hint again (30), and an idle title nothing - the rows that changed and
    nothing else, by SHL's own counter."""
    steps = (("ArrowDown", 36, "Down: the two choices"),
             ("ArrowUp", 36, "Up: the two choices again"),
             ("Digit2", 1, "2: SLOT 1 -> SLOT 2, one cell"),
             ("KeyD", 30, "D on an empty slot: SLOT 2 IS EMPTY, the foot bar's cells "
              "that changed"),
             ("KeyX", 30, "X: the hint back"),
             ("Digit1", 1, "1: slot 1 again"))
    for k, want, what in steps:
        c0 = cells(m, p)
        key(p, k, what)
        p.wait_ticks(6)
        n = (cells(m, p) - c0) & 0xFFFF
        check(n == want, "%s: the TITLE's %s drew %d glyph cells (want %d: no "
              "more than what changed - 15.8)" % (tag, what, n, want))
    c0 = cells(m, p)
    p.wait_ticks(20)
    n = (cells(m, p) - c0) & 0xFFFF
    check(n == 0, "%s: the TITLE with no key drew %d cells in 20 ticks" % (tag, n))
    print("regulusnavkeys: %s: the TITLE - a choice redraws its two fields (36 "
          "cells), a slot its digit, the hint row its message, an idle title "
          "nothing" % tag, flush=True)


def _fbar(text, width):
    """SHL's sh_fbar: a FOOT BAR's (character, slot) cells - '|' toggles the
    key slot and takes no cell, the words centred in `width` (15.8.5)."""
    out, k = [], 0
    for ch in text:
        if ch == "|":
            k ^= 1
        else:
            out.append((ch, k))
    left = (width - len(out)) // 2
    return [(" ", 0)] * left + out + [(" ", 0)] * (width - len(out) - left)


def setup_hint_cells():
    """The hint line's changed cells between SETUP's YOU row and its ENEMY
    row (RR_ABI 171, REGULUS-SPEC 26.11: the ENEMY row's hint is its TIER and
    the T and L keys), each a cell whose character or slot differs - read out
    of SHL's own strings and L_FN, not copied, at tier 0 (SETUP's entry).
    The YOU row's hint is sh_s_shyou since 18.26.5.1's GUN (2026-12-16):
    TIER, the GUN's label - SETUP's entry class's STOCK gun (rrship's
    skirm_guns, the label rrshp_slab carries) - and the G key."""
    import rrship as R
    src = open(os.path.join(ROOT, "apps", "regulus", "rrshl.asm")).read()
    txt = {n: re.search(r"^%s: db '([^']*)'" % n, src, re.M).group(1)
           for n in ("sh_s_shyou", "sh_s_shtier")}
    width = int(re.search(r"^L_FN\s+equ\s+(\d+)", src, re.M).group(1))
    cls = int(re.search(r"mov word \[sh_pl\], 1 << 8 \| (\d+)", src).group(1))
    gun = R.WEAPONS[R.skirm_guns(cls)[R.PS_GUN]]["label"]
    you = txt["sh_s_shyou"]
    you = you[:5] + "0" + you[6:7] + gun + you[10:]
    a = _fbar(you, width)
    b = _fbar(txt["sh_s_shtier"].replace("?", "0"), width)
    return sum(x != y for x, y in zip(a, b))


def setup_redraw(m, p, tag):
    """SETUP's Down from YOU to ENEMY (REGULUS-SPEC 15.8): the two menu rows
    (18 glyphs each), the whose-line's nine changed characters (YOUR SHIP ->
    THE ENEMY) and the hint line's changed cells (the YOU row's TIER/GUN hint
    against the ENEMY row's TIER hint, 26.11, 18.26.5.1: setup_hint_cells);
    Up back the same."""
    hint = setup_hint_cells()
    want = 2 * 18 + 9 + hint
    for k, what in (("ArrowDown", "Down"), ("ArrowUp", "Up")):
        c0 = cells(m, p)
        key(p, k, "SETUP " + what)
        p.wait_ticks(6)
        n = (cells(m, p) - c0) & 0xFFFF
        check(n == want, "%s: SETUP %s drew %d glyph cells (want %d: its two "
              "rows, whose bars they are and the hint's %d changed cells - "
              "15.8, 26.11)" % (tag, what, n, want, hint))


def key(p, name, what):
    M.key_taken(p.m, name, ui=False, tail=0.1, what="Regulus to take %s (%s)"
                % (name, what))


def station_flight(m, p, gen=None):
    """From SETUP: a SYSTEM flight from the system's FIRST STATION with no
    enemy - what SETUP's Enter started until 2026-12-11. SETUP's Enter is a
    SKIRMISH now (REGULUS-SPEC 18.26.5: a random place of the system, the
    ENEMY row's ship a fight - `regulus-skirmish-after-run`), so a row about
    the station, the jump or the hold pokes this scenario (SETUP's default
    ships, CORSAIR v gunship; RRSNF_SET | NEW | SYS, REGULUS, or the
    generated system of seed `gen`) and asks for mode SYSTEM, as a fight's
    row pokes a Skirmish (regulusframe). -> the probe's block"""
    state = p.block()["segs"]["STATE"]
    fl = K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"] | (K["RRSNF_GEN"] if gen is not None else 0)
    m.pause()
    try:
        m.write((state << 4) + K["RRST_SCEN"],
                struct.pack("<BBHBBH", 2, 1, 1, fl, 0, gen or 0))
    finally:
        m.run()
    p.mode("SYSTEM")
    return p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["bracket"]
                  and d["slots"]["M2"][1] == K["RRM_NAV"], "SYSTEM with NAV in M2", 40.0)


def one(tag, machine):
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        desk = desktop(m, tag)
        ui.press("Enter", done=False)
        d = p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        check(d["mode"] == K["RRMO_TITLE"], "%s: the door entered mode %d, "
              "not TITLE" % (tag, d["mode"]))
        p.wait_ticks(9)
        a = snd_ctl(m, p)               # (on the speaker SYSTEM's music
        if m.read(a + K["RRSNC_BE"], 1)[0] == K["RRSNB_SPK"]:   # sounds, so
            M.heap_read(m, lambda mm: mm.write(                 # its song is
                snd_ctl(mm, p) + K["RRSNC_FLAGS"],             # there to read:
                bytes([K["RRSNCF_SPKMUS"]])), "SPKMUS")         # station_legs)
        page_redraw(m, p, tag)
        title_redraw(m, p, tag)
        key(p, "ArrowDown", "TITLE: QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        key(p, "Enter", "TITLE -> SETUP")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        p.wait_ticks(8)
        setup_redraw(m, p, tag)
        key(p, "ArrowDown", "the ENEMY row")
        key(p, "ArrowDown", "the SYSTEM row (REGULUS, its default: 18.26.5)")
        d = station_flight(m, p)        # (SETUP's Enter is a skirmish: 18.26.5)
        if not check(d["mode"] == K["RRMO_SYSTEM"], "%s: the station flight gave "
                     "mode %d, not SYSTEM" % (tag, d["mode"])):
            return
        p.wait(lambda d: d["slots"]["M2"][1] == K["RRM_NAV"], "NAV in M2", 20.0)
        p.wait_ticks(4)
        real = calm(m, p)               # (the fight below puts it back)
        st, nv, d, raw = whole(m, p)
        scen = raw[K["RRST_SCEN"] + K["RRSN_FLAGS"]]
        check(scen & K["RRSNF_SYS"] and nv.here == START and nv.mode == N.NM_AREA
              and st.lkind == N.K_STATION and not st.flags & S.SF_ENEMY,
              "%s: the SYSTEM flight's start: scenario %02X, NAV here %d mode %d, "
              "the local object kind %d, flags %02X (want RRSNF_SYS, LASTPORT "
              "%d, AREA, a station, no enemy)" % (tag, scen, nv.here, nv.mode,
                                                  st.lkind, st.flags, START))
        RF.shot(m, tag, "k1-system")
        # THE HAIL (17.12; the link, 17.21): LASTPORT hails NVP_HDELAY ticks
        # after the start - SCR raises it, NAV's message line says it
        box = {}

        def hailed(mm):
            seg = p.block()["segs"]["SCENE"]
            box["t"] = bytes(mm.read((seg << 4) + K["RRSI"] + K["RRSI_NOTET"],
                                     K["RRSI_NOTEN"]))
            return b"C:ANSWER" in box["t"]
        try:
            M.until(m, hailed, "LASTPORT's hail on the message line", guest=8.0)
        except M.MartyError:
            pass
        check(b"C:ANSWER" in box.get("t", b"") and b"LASTPORT" in box["t"],
              "%s: no hail on the message line 8 s after the start at "
              "LASTPORT: it reads %r (want LASTPORT C:ANSWER - SCR's hail "
              "through the link to NAV's note)" % (tag, box.get("t")))
        station_legs(m, p, tag)
        # N: the overlay
        nv = hold(m, p, "KeyN", lambda v: v.flags & N.NVF_OVERLAY,
                  "N to switch the overlay on")
        st, nv, d, _ = whole(m, p)
        check(nv.flags & N.NVF_OVERLAY and d["mode"] == K["RRMO_SYSTEM"],
              "%s: N: the overlay flag %02X, mode %d" % (tag, nv.flags, d["mode"]))
        # Tab round to REGULUS, one POI a press: at least once
        seen = []
        for _ in range(len(SY["pois"]) + 2):
            if nv.sel == DEST and seen:
                break
            before = nv.sel
            nv = hold(m, p, "Tab", lambda v, b=before: v.sel != b,
                      "Tab to move the selection off %d" % before)
            seen.append(nv.sel)
        st, nv, d, _ = whole(m, p)
        if not check(nv.sel == DEST and len(seen) >= 3
                     and len(set(seen)) == len(seen),
                     "%s: Tab stepped the selection %r and stopped at %d, not "
                     "REGULUS %d" % (tag, seen, nv.sel, DEST)):
            return
        RF.shot(m, tag, "k2-selected")
        form_round_map(m, p, tag)
        scan_return(m, p, tag)
        # J: the spool, the jump, the arrival
        nv = hold(m, p, "KeyJ", lambda v: v.mode in (N.NM_SPOOL, N.NM_JUMP),
                  "J to start the spool")
        d = p.wait(lambda d: d["mode"] == K["RRMO_JUMP"], "the spine in JUMP", 40.0)
        RF.shot(m, tag, "k3-jump")
        jumped = nav_now(m, p)
        check(jumped.mode == N.NM_JUMP and jumped.dest == DEST,
              "%s: in mode JUMP NAV is in mode %d bound for %d (want NM_JUMP, "
              "REGULUS %d)" % (tag, jumped.mode, jumped.dest, DEST))
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "the arrival (SYSTEM)", 120.0)
        box = {}

        def arrived(mm):
            box["nv"] = nav_now(mm, p)
            return box["nv"].mode == N.NM_AREA
        M.until(m, arrived, "NAV's drop-out to end", guest=20.0)
        st, nv, d, _ = whole(m, p)
        it0 = nv.items()[0] if nv.nitem else {}
        check(nv.here == DEST and it0.get("i") == DEST
              and it0.get("t", 0) >= pin_t() - 110
              and not st.flags & S.SF_ENEMY and d["mode"] == K["RRMO_SYSTEM"],
              "%s: the arrival: here %d, the first item %r, flags %02X, mode %d "
              "(want REGULUS %d pinned near %d, no enemy, SYSTEM)"
              % (tag, nv.here, it0, st.flags, d["mode"], DEST, pin_t()))
        RF.shot(m, tag, "k4-arrived")
        at = map_jump_saved(m, p, tag)
        poke_sys(m, p, real)            # REGULUS' own dangers: the fight
        CALMED[:] = []
        fight_music(m, p, tag, at)
        check(desktop(m, tag) != desk, "%s: the machine in flight shows what "
              "the desktop showed - the restore check below would compare "
              "nothing" % tag)
        print("regulusnavkeys: %s: by keys - SETUP's area row to the system, "
              "N, Tab x%d to REGULUS, J, arrived (here %d, planet t %d, sim "
              "tick %d)" % (tag, len(seen), nv.here, it0.get("t", -1), st.tick),
              flush=True)
        # out
        for k in range(3):              # (a POI's console form, 17.12, takes
            key(p, "Escape", "SYSTEM -> SETUP")     # an Esc of its own)
            try:
                p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 8.0)
                break
            except M.MartyError:
                if k == 2:
                    raise
        key(p, "Escape", "SETUP -> TITLE")
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"], "TITLE", 20.0)
        key(p, "Escape", "out")
        d = p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots occupied after the bracket: %s" % (tag, d["slots"]))
        M.until(m, lambda mm: mm.read(mm.sym("fsx_task"), 1) == b"\xff",
                "the kernel to close the FSX bracket", guest=20.0)
        ui.still()
        back = desktop(m, tag)
        RF.shot(m, tag, "k6-desktop")
        check(back == desk, "%s: the desktop after the bracket is not the one "
              "before it: %s" % (tag, differ(back, desk)))
        ui.close(ui.window("Regulus Run"))


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    only = sys.argv[1:] or [t for t, _ in MACHINES]
    for tag, machine in MACHINES:
        if tag in only:
            try:
                one(tag, machine)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusnavkeys: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusnavkeys: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
