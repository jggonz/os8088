#!/usr/bin/env python3
"""rrwatch - Regulus Run's WATCHDOG paint, decoded (REGULUS-SPEC 19.10.10).

When the foreground stops for 3 s inside the game, the spine's rate hook
paints five rows of hex into the screen's top left corner. Type them in (from
the owner's photograph) and this says what they mean, against the listings
of the tree that built the disk:

    python3 tools/rrwatch.py "WD05 0705 8F 39D5 1668" \\
        "000E 32F6 0060 3567 3ECD 9078 0000" \\
        "0226 39D5 000A 0239 02EA 0000 0119" \\
        "3ECD F206 2112 9B60 9B60 0978 08E0" \\
        "000E 3B19 0060 9B60 0060 0000 000F"

Row 0: W and the MARK (REGULUS-SPEC 19.10.10.1) - D: the hook saw 3 s with no
sign of the foreground; T: 20 s of it over a disk transfer (rr_hush's
window: the kernel's file call or int 13h never came back); H: the FRAME LOOP
saw RR_WDP of its own idle waits in a row with no period counted - IRQ0 runs
and ends fsx_wait, but the rate hook has gone silent (sch_rhook skipping, or
rr_hookon 0), and rows 1-4 are then the frame loop's own stack, not an IRQ0
frame. No paint at all after 20 s: IRQ0 itself has stopped (fsx_wait never
returns) or the machine is in a loop at IF = 0. Then the mode row (RRMO_*), the last verb called (slot, verb; slot |
80h = it had returned), the last service (RRSV_*, | 80h = returned), the
frame stage list's place (rr_lp, a spine offset) and the hook's SP.
Rows 1-4: 28 stack words from that SP, RAW. On kern_big today (sch_rhook
through the package dispatcher) word 0 is the dispatcher's return, 1-2 the
far return into sch_rhook, 3 the return into sch_isr, 4-12 sch_isr's nine
pushes (DS ES BP DI SI BX DX CX AX), 13-15 the stopped code's IP CS FLAGS,
and 16 on the stopped code's own stack - its callers' return addresses. That
layout is the KERNEL's, not SPEC.md 53.2.2's contract: this tool reads it,
the guest never does.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rrprobe                                              # noqa: E402

K = rrprobe.K
LISTS = ("regulus", "rrflt", "rrnav", "rrscr", "rrshl", "rrstn", "rrsnd", "rrvid",
         "rrvidc", "rrvp", "rr3dh", "rr3dc", "rr3dp", "rr3dk", "rrckl", "rrckh")
# the slot -> the listings that can be in it
SLOTLST = {"V": ("rrvid", "rrvidc", "rrvp"), "W1": ("rrflt",),
           "W2": ("rr3dh", "rr3dc", "rr3dp", "rr3dk"), "M1": ("rrshl",), "S": ("rrsnd",),
           "M2": ("rrnav",), "M3": ("rrscr",), "M4": ("rrstn",), "X1": ()}


def names(prefix):
    return {v: k for k, v in K.items() if k.startswith(prefix)}


def labels(lst):
    """build/<lst>.lst -> sorted [(offset, label)], locals named proc.local"""
    path = os.path.join(ROOT, "build", lst + ".lst")
    if not os.path.exists(path):
        return []
    out, proc, pend = [], None, []
    for ln in open(path, errors="replace"):
        mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", ln)
        lab = re.match(r"\s*\d+(?: [0-9A-F]{8})?(?: [0-9A-F\[\]()]+)?\s+(\.?[A-Za-z_][\w.@]*):", ln)
        if lab:
            n = lab.group(1)
            if not n.startswith("."):
                proc = n
            elif proc:
                n = proc + n
            pend.append(n)
        if mm and pend:
            off = int(mm.group(1), 16)
            out += [(off, n) for n in pend]
            pend = []
    return sorted(out)


def near(tab, off):
    best = None
    for o, n in tab:
        if o <= off:
            best = (o, n)
        else:
            break
    return "%s+%X" % (best[1], off - best[0]) if best else None


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    rows = [r.split() for r in argv[1:]]
    h = rows[0]
    mark = h[0][1:2].upper() if h else ""
    if not h or not h[0].upper().startswith("W") or mark not in "DTH":
        print("rrwatch: row 0 starts WD, WT or WH (the watchdog's paint)")
        return 1
    mode = int(h[0][2:], 16)
    print("mark       W%s  %s" % (mark, {
        "D": "the foreground STOPPED (3 s, the rate hook saw it)",
        "T": "STOPPED INSIDE A DISK TRANSFER (20 s behind rr_hush)",
        "H": "the frame loop IDLES and the rate hook is SILENT - rows 1-4 "
             "are the frame loop's stack"}[mark]))
    wbc = int(h[1], 16)
    slot, verb = wbc >> 8, wbc & 0xFF
    svc, lp, sp = int(h[2], 16), int(h[3], 16), int(h[4], 16)
    words = [int(w, 16) for r in rows[1:] for w in r]
    modes, svcs = names("RRMO_"), names("RRSV_")
    slots = {K["RRS_" + n]: n for n in rrprobe.SLOTS if "RRS_" + n in K}
    sn = slots.get(slot & 0x7F, "?")
    print("mode row   %02X  %s" % (mode, modes.get(mode, "?")))
    print("last verb  slot %s (%d) verb %d  %s" % (
        sn, slot & 0x7F, verb, "had RETURNED" if slot & 0x80 else "STILL INSIDE IT"))
    print("last svc   %s (%d)  %s" % (svcs.get(svc & 0x7F, "?"), svc & 0x7F,
                                      "had returned" if svc & 0x80 else "STILL INSIDE IT"))
    sp_tab = labels("regulus")
    print("stage list rr_lp %04X  (%s)" % (lp, near(sp_tab, lp)))
    print("hook SP    %04X  (the stopped code's IP at SP+26, its own stack from SP+32)"
          % sp)
    if mark == "H":
        print("frame loop stack: " + " ".join("%04X" % w for w in words))
        return 0
    if len(words) >= 16:
        ip, cs, fl = words[13], words[14], words[15]
        print("stopped at %04X:%04X  flags %04X (IF %d)" % (cs, ip, fl, (fl >> 9) & 1))
        print("           its DS %04X ES %04X  AX %04X BX %04X CX %04X DX %04X"
              % (words[4], words[5], words[12], words[9], words[11], words[10]))
        cand = SLOTLST.get(sn, ()) + ("regulus",)
        for lst in cand:
            n = near(labels(lst), ip)
            if n:
                print("           = %s %s  (if CS is that module's)" % (lst, n))
        print("its stack (words 16 on, as return addresses in %s):" % "/".join(cand))
        for i, w in enumerate(words[16:], 16):
            hits = [lst + " " + (near(labels(lst), w) or "?") for lst in cand]
            print("  [%2d] %04X  %s" % (i, w, "; ".join(hits)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
