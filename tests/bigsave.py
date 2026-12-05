#!/usr/bin/env python3
"""A raise cache past 64KB is banked in BANDS and comes back right (SPEC.md 11.96.19)

    make && python3 tests/bigsave.py [--machine os8088_xt_vga]

The raise cache stopped at 64,512 bytes: gfx_save advances a 16-bit DI inside
one segment, so wm_su_take refused any layout past a segment's worth - and a
Disk window maximised on a VGA is ~134KB at four planes, so the windows the
cache exists for were the ones it never held. SPEC.md 11.96.19 lays the claim
out in row BANDS, each an ordinary gfx_save buffer, back to back in 64KB
WINDOWS of one claim and never across the end of one.

  BANK    maximise a Disk window and open the Calculator over it: the Disk
          window holds a cache, the claim is PAST 64KB, its header is the
          window's content rect, and its size is the band layout's - worked
          out here independently of wm_su_band, from the header alone.
          On a kernel with the ceiling there is no cache at all: red.
  SAME    move the Calculator down over rows held in the claim's SECOND and
          THIRD windows, close it, and the glass equals a forced full repaint:
          bands put back from the wrong window, or a wrong offset inside one,
          is a stripe of somebody else's rows.
  POISON  ...and that reveal really came OFF THE CACHE, from the band each row
          lives in: every band's image is overwritten with a colour of its
          own window's (1, 2, 3), the Calculator is closed over the same rows
          again, and every revealed row must be its window's colour. SAME
          alone cannot tell a correct restore from a fallback repaint; this
          cannot be passed by a repaint, and a layout that disagrees with the
          kernel's - or a restore that reads every band out of window 0 -
          comes back in the wrong colour.

THE DISK WINDOW IS THE SUBJECT because it promises (SPEC.md 22.14) and has
colour icons, so it banks at FOUR planes - 80 bytes x 416 rows x 4 maximised
on a VGA, three windows of the claim. The cover is the Calculator, which the
same window opens, so nothing else is on the desktop.

A cache is TAKEN AT XT SPEED: ~134KB of gfx_save. `held` is read only after
the guest's own state says the take has published (`wm_su_segs`, written LAST),
never on a clock.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.dirname(__file__))
import os88ui, os88marty, os88geom, heapmap, dispcorner

MACHINE = "os8088_xt_vga"
for i, a in enumerate(sys.argv):
    if a == "--machine":
        MACHINE = sys.argv[i + 1]

WF_SAVEU = 0x20
WSU_IMG = 14                    # kernel/wm.inc: the header, then the bands
WSU_PW = 12
fails = []


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


def layout(x1, y1, x2, y2, pw):
    """SPEC.md 11.96.19, written out again from the text rather than read off
    the kernel: rows of (window, offset, first row, rows), and the claim's KB.
    One fragment - a Disk window names no band (11.96.11)."""
    bpr = (x2 >> 3) - (x1 >> 3) + 1
    rowb = (bpr + 2) * pw                   # the image row and its two
    bw, bo, y, out = 0, WSU_IMG, y1, []     # scratch columns, every plane
    while y <= y2:
        r = (0xFFFF - bo) // rowb
        if not r:
            bw, bo = bw + 1, 0
            continue
        r = min(r, y2 - y + 1)
        out.append((bw, bo, y, r))
        bo += r * rowb
        y += r
    return out, bpr, bw * 64 + (bo - 1) // 1024 + 1


with os88ui.boot("build/os8088-360.img", apps="build/apps360.img",
                 machine=MACHINE) as ui:
    m = ui.m
    S = m.sym

    def held(i):
        return u16(m.read(S("wm_su_segs") + i * 2, 2))

    def claim(seg):
        """the claim `seg` names: (paragraphs, owner, where). Through
        heapmap.Map, which knows a kern_mega claim's name is its LDT selector
        and reads kern_mega's POOL above 1MB, which mem_tab never sees"""
        mp = heapmap.Map(m, {n: S(n) for n in ("mem_base", "mem_top",
                                                "spl_live", "mem_tab")})
        for c in mp.pool:
            if c.sel == seg:
                return c.para, c.own, "pool"
        for c in mp.claims:
            if c.sel == seg or c.seg == seg:
                return c.para, c.own, "conventional"
        return None, None, None

    def bank(slot, what):
        try:
            os88marty.until(m, lambda _: held(slot) != 0, what, guest=60)
        except os88marty.MartyError:
            print("\nFAIL  BANK: no cache after 60 guest seconds - %s never "
                  "happened. A kernel that stops at 64,512 bytes refuses this "
                  "window outright (SPEC.md 11.96.19)" % what)
            sys.exit(1)
        os88marty.settle(m, limit=120)
        return held(slot)

    def repaint():
        """every window drawn the ordinary way: the promise lifted for one
        pass (zoomsave's forced repaint)"""
        saved = []
        for w in ui.windows():
            a = S("wm_wins") + w.i * os88geom.WIN_SIZE + os88geom.W_FLAGS
            f = m.read(a, 2)
            saved.append((a, f))
            m.write(a, bytes([f[0] & ~WF_SAVEU & 0xFF, f[1]]))
        m.write(S("cp_dirty"), b"\x01")
        os88marty.settle(m, limit=120)
        for a, f in saved:
            m.write(a, f)

    def crop(fb, cw, r):
        x, y, w, h = r
        return [fb[(yy * cw + x) * 3:(yy * cw + x + w) * 3]
                for yy in range(y, y + h)]

    # --- SETUP -------------------------------------------------------------
    B = ui.open_drive("B")
    for _ in range(3):                          # the ZOOM, retried on the rect
        ui.mo.dblclick(B.x + 60, B.y + 9)
        os88marty.settle(m, limit=120)
        big = [w for w in ui.windows() if w.i == B.i][0]
        if (big.w, big.h) != (B.w, B.h):
            break
    print("SETUP   : the Disk window %r -> maximised %r"
          % ((B.x, B.y, B.w, B.h), (big.x, big.y, big.w, big.h)))
    if (big.w, big.h) == (B.w, B.h):
        sys.exit("SETUP: the Disk window would not maximise")

    # --- BANK --------------------------------------------------------------
    C = ui.path("B:/APPS/CALC.O88")
    seg = bank(B.i, "the maximised Disk window's cache to publish")
    paras, own, where = claim(seg)
    hdr = m.read(m.lin(seg), WSU_IMG)
    x1, y1, x2, y2 = (u16(hdr, k) for k in (0, 2, 4, 6))
    pw = u16(hdr, WSU_PW)
    bands, bpr, kb = layout(x1, y1, x2, y2, pw)
    wins = bands[-1][0] + 1
    print("BANK    : cache %04X, %s bytes (%s, %s), header %r x%d planes -> "
          "%d bands in %d windows, %dKB by the layout"
          % (seg, paras and paras * 16, paras and heapmap.owner(own), where,
             (x1, y1, x2, y2), pw, len(bands), wins, kb))
    # SPEC.md 11.96.19: kern_mega takes a cache ABOVE 1MB first, at any
    # size, and conventional memory only when the pool refuses - which on a
    # machine with no pool (OS88_BOCHS_MEGS=1, mega-bigsave-1m) it always does
    if getattr(m, "bochs", False):
        pooled = int.from_bytes(m.read(S("xm_kb"), 2), "little") != 0
        want = "pool" if pooled else "conventional"
        print("        : kern_mega, %s - the cache belongs in %s memory"
              % ("a pool of %dKB above 1MB"
                 % int.from_bytes(m.read(S("xm_kb"), 2), "little")
                 if pooled else "no pool", want))
        if where != want:
            fails.append("BANK: the cache is %s and belongs in %s memory "
                         "(SPEC.md 11.96.19)" % (where, want))
        run = []
        if where:                           # a RUN, from either heap
            b0 = m.selector(seg)            # (mem_claim_x's arm): selector
            for k in range(wins):           # k at 8 a window, its base 64KB
                                            # x k on, the last ending at the
                                            # claim's end
                d = m.selector(seg + 8 * k)
                run.append(d)
                end = min(65536, paras * 16 - 65536 * k) - 1
                if not d or not b0 or d != (b0[0] + 65536 * k, end):
                    fails.append("BANK: the run's selector %04X is %r and "
                                 "window %d of a block at %r wants (%#x, %#x)"
                                 % (seg + 8 * k, d, k, b0,
                                    (b0 or (0,))[0] + 65536 * k, end))
    if paras is None:
        fails.append("BANK: wm_su_segs names %04X and no claim has that base"
                     % seg)
    elif paras * 16 <= 65536:
        fails.append("BANK: the cache is %d bytes - not past 64KB, so this "
                     "row is not testing SPEC.md 11.96.19" % (paras * 16))
    elif paras != kb * 64:
        fails.append("BANK: the claim is %d paragraphs and SPEC.md 11.96.19's "
                     "layout of this header wants %dKB = %d"
                     % (paras, kb, kb * 64))
    if hdr[8:12] != b"\0\0\0\0":
        fails.append("BANK: the header names band extents %s - a Disk window "
                     "has none, and this row's layout assumes one fragment"
                     % hdr[8:12].hex())
    if wins < 3:
        fails.append("BANK: %d window(s) of the claim - the reveals below are "
                     "aimed at the second and third" % wins)

    # Over rows the SECOND and THIRD windows hold: the first window's rows
    # end at `split`, the second's at `split2`.
    split = bands[0][2] + bands[0][3]
    split2 = split + sum(r for bw, _, _, r in bands if bw == 1)
    ty = min(split + (split2 - split) * 2 // 3, 470 - C.h)
    C = ui.move_window(C, C.x, ty)
    os88marty.settle(m, limit=120)
    hole = (C.x, C.y, C.w, C.h)
    rows = (max(C.y, y1), min(C.y + C.h - 1, y2))
    print("        : the Calculator at %r - content rows %d..%d, the first "
          "window ends at %d and the second at %d"
          % (hole, rows[0], rows[1], split - 1, split2 - 1))
    if not (rows[0] < split2 <= rows[1]):
        fails.append("SETUP: the Calculator does not straddle the second and "
                     "third windows' rows, so neither leg below reaches both")

    # --- SAME --------------------------------------------------------------
    if held(B.i) != seg:
        fails.append("SAME: the cache moved %04X -> %04X under the "
                     "Calculator's move" % (seg, held(B.i)))
    ui.close(C)
    ui.mo.to(*dispcorner.PARK)                  # the arrow off the reveal
    os88marty.settle(m, limit=120)
    cw, _, after = m.fbuf()
    repaint()
    _, _, honest = m.fbuf()
    full = (big.x, big.y, big.w, big.h)
    diff = sum(1 for a, b in zip(b"".join(crop(after, cw, full)),
                                 b"".join(crop(honest, cw, full))) if a != b)
    print("SAME    : %d subpixels of the Disk window differ from a forced "
          "full repaint" % diff)
    if diff:
        fails.append("SAME: %d subpixels differ - the rows put back off the "
                     "second and third windows are not this window's"
                     % diff)

    # --- POISON ------------------------------------------------------------
    C = ui.open("CALC.O88", win=[w for w in ui.windows() if w.i == B.i][0])
    seg = bank(B.i, "the cache to be held again")
    C = ui.move_window(C, hole[0], hole[1])
    os88marty.settle(m, limit=120)
    seg = held(B.i)
    hdr2 = m.read(m.lin(seg), WSU_IMG)
    if hdr2 != hdr:
        fails.append("POISON: the header moved %s -> %s, so the layout "
                     "below is not this cache's" % (hdr.hex(), hdr2.hex()))
    m.pause()
    for bw, bo, y, r in bands:
        colour = bw + 1                         # 1, 2, 3: one per window
        img = bytearray()
        for p in range(pw):
            img += bytes([0xFF if colour >> p & 1 else 0]) * (r * bpr)
        # a window past the first is the claim's base + 64KB per window
        # (a SEG_SUB of the claim on kern_mega: the same linear bytes)
        m.write(m.lin(seg) + (bw << 16) + bo, bytes(img))
    m.run()
    ui.close(C)
    ui.mo.to(*dispcorner.PARK)
    os88marty.settle(m, limit=120)
    _, _, poisoned = m.fbuf()
    # The Calculator's rect, inside the content and clear of the content's
    # two edge byte columns (11.96.2's merge writes the SCREEN's bits there)
    lx = max(hole[0], (x1 | 7) + 1)
    rx = min(hole[0] + hole[2] - 1, (x2 & ~7) - 1)
    seen = {}
    for yy in range(rows[0], rows[1] + 1):
        bw = [b[0] for b in bands if b[2] <= yy < b[2] + b[3]][0]
        line = poisoned[(yy * cw + lx) * 3:(yy * cw + rx + 1) * 3]
        px = {line[k:k + 3] for k in range(0, len(line), 3)}
        seen.setdefault(bw, set()).update(px)
        if os.environ.get("BIGSAVE_DEBUG") and len(px) > 1:
            xs = [lx + k // 3 for k in range(0, len(line), 3)
                  if line[k:k + 3] != line[0:3]]
            print("   row %d: %s, odd x %d..%d" % (yy, sorted(p.hex() for p in px), min(xs), max(xs)))
    print("POISON  : rows %d..%d of the reveal, by window: %s"
          % (rows[0], rows[1],
             {k: sorted(v.hex() for v in s) for k, s in seen.items()}))
    for bw, px in seen.items():
        if len(px) != 1:
            fails.append("POISON: the rows of window %d came back in %d "
                         "colours - not off the cache, or not off THAT "
                         "window's bands" % (bw, len(px)))
    colours = [next(iter(px)) for px in seen.values() if len(px) == 1]
    if len(seen) < 2:
        fails.append("POISON: the reveal reached %d window(s) of the claim"
                     % len(seen))
    elif len(set(colours)) != len(colours):
        fails.append("POISON: two windows' rows came back the SAME colour, "
                     "so the restore read one window for both")
    repaint()                                   # ...and the glass honest again

    # --- FREED (kern_mega) -----------------------------------------------------
    # The run is the claim's: closing the window frees the cache (wm_su_drop
    # -> mem_free: mega_hifree -> mx_unsel above 1MB, mega_mpfreef below),
    # and every selector of it goes with the claim. A run that outlived it would leak an LDT entry a window
    # past the first for every big window ever covered
    if getattr(m, "bochs", False) and where:
        # (the repaint above lifted the promise, so the cache is taken
        # afresh: the Calculator over the Disk window once more)
        ui.open("CALC.O88", win=[w for w in ui.windows() if w.i == B.i][0])
        seg = bank(B.i, "the cache to be held a third time")
        run = [m.selector(seg + 8 * k) for k in range(wins)]
        if None in run:
            fails.append("FREED: the run under %04X has a hole before the "
                         "close: %r" % (seg, run))
        ui.close([w for w in ui.windows() if w.i == B.i][0])
        os88marty.settle(m, limit=120)
        mp = heapmap.Map(m, {n: S(n) for n in ("mem_base", "mem_top",
                                                "spl_live", "mem_tab")})
        left = [k for k in range(wins)
                if m.selector(seg + 8 * k) == run[k]]
        held_on = any(c.sel == seg for c in mp.pool + mp.claims)
        print("FREED   : the Disk window closed - its %s claim %s, the "
              "run's selectors still live: %s"
              % (where, "STILL HELD" if held_on else "gone", left or "none"))
        if held_on:
            fails.append("FREED: the claim outlived its window")
        if left:
            fails.append("FREED: window(s) %s of the run kept their "
                         "selectors after the block was freed" % left)

print()
if fails:
    for f in fails:
        print("FAIL  " + f)
    sys.exit(1)
print("PASS  a cache past 64KB is banked in bands and put back from them")
