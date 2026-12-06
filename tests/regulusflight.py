#!/usr/bin/env python3
"""regulusflight - Regulus Run on the emulated 5150, Hercules and CGA: the
door, the shell's screens, a fight whose simulation equals the reference
tick for tick, the way out, and the memory back (docs/REGULUS-SPEC.md 6, 9,
12, 15).

For each adapter (os8088_5150_herc_gla, os8088_5150_cga_gla):

  1. boot (quick), open B:/REGULUS.O88 through os88ui, note the heap claims
     and the screen, press Enter in the window: the door takes the bracket,
     and the debug block (tools/rrprobe.py) says TITLE, the adapter's FSX
     mode (FSXM_HERC / FSXM_CGA320) and the guest tick counter moving;
  2. Enter, Enter: SETUP, then FLIGHT - every wait on RRDB_MODE and the
     guest's own RRDB_TICKS, never the host's clock;
  3. the HOST takes the simulation (RRMB_HOST 1), sets a scenario in STATE
     (RRST_SCEN: fighter v gunship, seed 7, RRSNF_SET | RRSNF_NEW), and steps
     it with RRMB_STEP through a fixed script of input words (turns on every
     axis, thrust both ways, both mounts, flares; the enemy's missiles, a
     decoy and a hit, REGULUS-SPEC 12.7) for 300 ticks. After EVERY step the
     guest's simulation block (STATE[0:FSIM_SIZE]) is compared byte for byte
     with tools/rrsim.py's `pack()` of the same ticks, and at the end FLT's
     own checkpoint (RRST_CKTICK, RRST_CKCRC, RRST_CKN) must say tick 256 and
     rrsim's `checksum()` of the block at tick 256 (REGULUS-SPEC 12.2-12.3);
  4. Esc, Esc, Esc: FLIGHT -> SETUP -> TITLE -> out of the bracket. The
     block says out (RRDF_BRACKET clear, RRDB_FSXM = RRG_NOMODE, every slot
     empty), the kernel's [fsx_task] is FFh again, and the rendered screen is
     the one captured before the door, pixel for pixel - the desktop is back;
  5. close the window: every heap claim the launch made is gone, and the
     claim table is the one captured before the launch.

Out of scope while it is moving (the trailing-agent brief): the 16-colour
path (VGA/EGA), the debug overlay (DBG, slot X1), and the recorder's
ring-full segment switch.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88sym                                              # noqa: E402
import os88ui                                               # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim                                                # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
ADAPTERS = (("herc", "os8088_5150_herc_gla", "FSXM_HERC"),
            ("cga", "os8088_5150_cga_gla", "FSXM_CGA320"))
FSXM = {n: int(v) for n, v in re.findall(      # SPEC.md 53.4, read not copied
    r"^(FSXM_\w+)\s+equ\s+(\d+)", open(os.path.join(ROOT, "apps",
                                                    "os88api.inc")).read(),
    re.M)}
SCEN = ("fighter", "gunship", 7)
I = rrsim
# (input word, ticks): every axis both ways, thrust, both mounts, flares,
# idle. RR_SIMVER 7: in these 300 ticks the gunship locks and launches both
# its missiles, a flare decoys one (the draw), it fizzles on the flare, the
# other hits; the alt key without a lock and the flare key with none left
# are refused (EV2_NOLOCK, EV2_DRY) - `rrsim.py` says so, tick by tick
SCRIPT = ((I.IN_FIRE2, 24), (I.IN_THR_UP | I.IN_FLARE, 25),
          (I.IN_YAW_R | I.IN_PITCH_UP, 37),
          (I.IN_FIRE1, 24), (I.IN_ROLL_L | I.IN_THR_DN, 30),
          (I.IN_YAW_L | I.IN_PITCH_DN | I.IN_FIRE2, 45),
          (I.IN_ROLL_R | I.IN_FIRE1 | I.IN_FIRE2 | I.IN_FLARE, 51), (0, 64))
NTICKS = sum(n for _, n in SCRIPT)
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusflight: FAIL %s" % msg, flush=True)
    return cond


def claims(m):
    """[(seg, paras, owner)] off mem_tab, on a paused, compactor-idle guest."""
    E = os88sym.equates()
    raw = m.read(os88sym.linear("mem_tab"), E["MEM_MAX"] * E["MC_SIZE"])
    out = []
    for i in range(E["MEM_MAX"]):
        seg, para, own = struct.unpack_from("<HHH", raw, i * E["MC_SIZE"])
        if seg:
            out.append((seg, para, own))
    return out


def state_block(m, p):
    """(debug block, STATE[0:1024]) in one paused, compactor-idle snapshot."""
    def rd(mm):
        d = p.block()
        seg = d["segs"]["STATE"]
        return d, bytes(mm.read(seg << 4, 1024)) if seg else b""
    return M.heap_read(m, rd, "the Regulus STATE segment")


def mailbox(p, cmd, arg0=0, arg1=0, guest=30.0):
    return p.command(cmd, arg0, arg1, guest=guest)


def key(p, name, mode, what):
    """A key to the bracket's own loop, then the mode it should lead to."""
    M.key_taken(p.m, name, ui=False, what="Regulus to take %s" % name)
    return p.wait(lambda d: d["mode"] == mode and d["bracket"],
                  what, guest=20.0)


def fight(m, p, tag):
    """Step the guest and the reference together; compare after each step."""
    pl, en, seed = SCEN
    r0, r1 = mailbox(p, K["RRMB_HOST"], 1)
    check(r0 == 0, "%s: RRMB_HOST answered %04X" % (tag, r0))
    check(p.block()["flags"] & K["RRDF_HOST"], "%s: RRDF_HOST is not set "
          "after RRMB_HOST 1" % tag)
    d, st0 = state_block(m, p)
    ckn0 = struct.unpack_from("<H", st0, K["RRST_CKN"])[0]
    scen = bytes([I.SHIP_NAMES.index(pl), I.SHIP_NAMES.index(en)]) + \
        struct.pack("<H", seed) + bytes([K["RRSNF_SET"] | K["RRSNF_NEW"]])
    _poke(m, d["segs"]["STATE"], K["RRST_SCEN"], scen)
    mailbox(p, K["RRMB_STEP"], 0, 1)         # this tick sets the fight up
    ref = rrsim.new_state(pl, en, seed)
    n = rrsim.STATE_SIZE
    _, st = state_block(m, p)
    ok = check(st[:n] == rrsim.pack(ref), "%s: after the RRSNF_NEW tick the "
               "guest block is not rrsim.new_state%r (first difference at %s)"
               % (tag, SCEN, _diff(st[:n], rrsim.pack(ref))))
    at256 = None
    done = 0
    for inp, cnt in SCRIPT:
        if not ok:
            break
        mailbox(p, K["RRMB_STEP"], inp, cnt, guest=60.0)
        for _ in range(cnt):
            rrsim.tick(ref, inp)
            done += 1
            if ref.tick == 256:
                at256 = rrsim.checksum(ref)
        _, st = state_block(m, p)
        want = rrsim.pack(ref)
        ok = check(st[:n] == want,
                   "%s: after %d ticks (input %04X x %d) the guest block "
                   "differs from rrsim's at offset %s: guest CRC %04X, "
                   "rrsim %04X" % (tag, done, inp, cnt, _diff(st[:n], want),
                                   rrsim.crc16(st[:n]), rrsim.checksum(ref)))
    if not ok:
        return
    check(ref.result == 0, "%s: the scripted fight ENDED in rrsim (result "
          "%d): FLT would restart it and the script compares nothing past "
          "that - change the script" % (tag, ref.result))
    ckt, ckc, ckn = struct.unpack_from("<HHH", st, K["RRST_CKTICK"])
    check(at256 is not None and ckt == 256 and ckc == at256
          and ckn == ckn0 + 1,
          "%s: FLT's checkpoint: tick %d CRC %04X count %d; rrsim at tick "
          "256: %s, count %d" % (tag, ckt, ckc, ckn,
                                 "%04X" % at256 if at256 is not None
                                 else "never reached", ckn0 + 1))
    print("regulusflight: %s: %d ticks stepped, block equal after every "
          "step, checkpoint at 256 = %04X" % (tag, done, ckc), flush=True)
    mailbox(p, K["RRMB_HOST"], 0)


def _poke(m, seg, off, data):
    m.pause()
    try:
        m.write((seg << 4) + off, data)
    finally:
        m.run()


def _diff(a, b):
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return "%d (guest %02X, rrsim %02X)" % (i, a[i], b[i])
    return "none" if len(a) == len(b) else "length"


def one(tag, machine, fsxm):
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        before = M.heap_read(m, claims, "the claims before launch")
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        desk = m.fbuf()
        launched = M.heap_read(m, claims, "the claims after launch")
        ui.press("Enter", done=False)
        d = p.wait(lambda d: d["bracket"] and d["fsxm"] != K["RRG_NOMODE"]
                   and d["frames"] > 0, "the door to take the bracket", 40.0)
        check(d["mode"] == K["RRMO_TITLE"], "%s: the door entered mode %d, "
              "not TITLE" % (tag, d["mode"]))
        check(d["fsxm"] == FSXM[fsxm], "%s: FSX mode %d, want %s (%d)"
              % (tag, d["fsxm"], fsxm, FSXM[fsxm]))
        check(d["err"] == 0, "%s: RRDB_ERR %d at the title" % (tag, d["err"]))
        p.wait_ticks(9)
        key(p, "Enter", K["RRMO_SETUP"], "TITLE -> SETUP")
        key(p, "Enter", K["RRMO_FLIGHT"], "SETUP -> FLIGHT")
        d = p.wait(lambda d: d["slots"]["W1"][1] == K["RRM_FLT"],
                   "FLT in slot W1", 10.0)
        fight(m, p, tag)
        # the control for the desktop compare below: the fight's screen is
        # NOT the desktop, so an fbuf that stopped following the card fails
        check(m.fbuf() != desk, "%s: the screen in FLIGHT equals the desktop "
              "- the restore check below would compare nothing" % tag)
        key(p, "Escape", K["RRMO_SETUP"], "FLIGHT -> SETUP")
        key(p, "Escape", K["RRMO_TITLE"], "SETUP -> TITLE")
        M.key_taken(m, "Escape", ui=False, what="Regulus to take Escape")
        d = p.wait(lambda d: not d["bracket"], "Esc at the title to leave "
                   "the bracket", 30.0)
        check(d["fsxm"] == K["RRG_NOMODE"], "%s: RRDB_FSXM %d after the "
              "bracket" % (tag, d["fsxm"]))
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots still occupied after the bracket: %s"
              % (tag, d["slots"]))
        M.until(m, lambda mm: mm.read(mm.sym("fsx_task"), 1) == b"\xff",
                "the kernel to close the FSX bracket", guest=20.0)
        ui.still()
        back = m.fbuf()
        check(back == desk, "%s: the desktop after the bracket is not the "
              "one before it (%dx%d against %dx%d, %d of %d bytes differ)"
              % (tag, back[0], back[1], desk[0], desk[1],
                 sum(a != b for a, b in zip(back[2], desk[2])), len(desk[2])))
        new = [c for c in launched if c not in before]
        check(new, "%s: the launch made no heap claim - the memory check "
              "below would be vacuous" % tag)
        ui.close(ui.window("Regulus Run"))
        owners = set(o for _, _, o in new)
        box = {}

        def freed(mm):
            box["after"] = M.heap_read(mm, claims, "the claims after close")
            return not any(c[2] in owners for c in box["after"])
        try:        # the frees land with the close; a few guest seconds' grace
            M.until(m, freed, "the closed game's claims to be freed",
                    guest=5.0)
        except M.MartyError:
            pass    # reported below, with what is still held
        after = box["after"]
        left = [c for c in after if c[2] in owners]
        check(not left, "%s: claims of the closed game's owner(s) %s are "
              "still held: %s" % (tag, sorted(owners), left))
        # what is left is what was there before: a purgeable claim the
        # launch evicted may stay gone, nothing new may stay
        extra = [c for c in after if c not in before]
        check(not extra, "%s: claims held after close that were not held "
              "before launch: %s" % (tag, extra))
        if not left and not extra:
            print("regulusflight: %s: launch claimed %d paragraphs in %d "
                  "claims, all returned" % (tag, sum(c[1] for c in new),
                                            len(new)), flush=True)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in ADAPTERS]
    for tag, machine, fsxm in ADAPTERS:
        if tag in only:
            try:
                one(tag, machine, fsxm)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusflight: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusflight: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
