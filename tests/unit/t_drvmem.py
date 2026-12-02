#!/usr/bin/env python3
"""The Drivers page's memory column still says what a driver actually costs.

    python3 tests/unit/t_drvmem.py

SPEC.md 31.6.2 puts a figure beside every driver on the Control Panel's
Drivers page - roughly the memory that driver holds while it is doing its job
- and the figure is a COMPILE-TIME CONSTANT, `drv_memk` in kernel/driver.inc.
That is the right shape for it (three of the five rows cannot answer the
question before they attach, and none of them can answer it about a machine
whose card is absent), and it is also exactly the shape that goes quietly
wrong.  Both of its terms drift on their own:

  * THE IMAGE.  A driver's image is a heap claim like any other (`DRVR_PARA` is
    the file size to the heap's 512-byte granule, in paragraphs), and it is the biggest single term on the row a
    256KB machine most needs to be right about - ETHER.DRV is 16KB of the 52
    its row claims.  A commit that adds a feature to a driver moves that
    number and touches nothing in the kernel.  There is no linker here
    (SPEC.md 1), so nothing notices.

  * THE CLAIMS.  `SBL_POOLKB`, `SK_RXMAX`, `RD_TABMAXKB` and the rest live in
    the drivers' own sources, which the kernel cannot `%include` - they are
    assembled into separate flat binaries.  So the kernel's arithmetic is a
    COPY of theirs, which is t_mirror's failure mode with the two halves too
    far apart for t_mirror to see them.

Both halves are re-derived here from the primary source: the image from the
`.drv` the build just produced, each claim term from the constant in the
driver that takes it.  A wrong figure is not a crash - it is a number on
screen that stops being true, which is the kind of defect that survives for
releases because nobody can tell by looking.

WHAT IS NOT CHECKED, and cannot be: whether the SET of claims named below is
the complete set a driver takes.  A driver that grows a SIXTH claim and does
not declare it here passes.  That is a real hole and the mitigation is where
the hole is - `OSAPI_MEM_CLAIM` in a driver is rare enough that adding one is
a deliberate act, and SPEC.md 31.6.2 is what it is supposed to send you to.
This row narrows the drift to that one case rather than closing it.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from harness import check, eq, done                        # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88drv                                            # noqa: E402

BUILD = os.path.join(ROOT, "build")

# Where the constants live. Every file that spells out a term of any figure.
SOURCES = [
    "kernel/driver.inc",
    "drivers/os88drv.inc",
    "drivers/sound/sb.inc",
    "drivers/hdd/hddabi.inc",
    "drivers/ether/tcp.inc",
    "drivers/net/netpkg.inc",
    "drivers/ramdisk/rdabi.inc",
    "drivers/httpfs/hfidx.inc",
    "kernel/memory.inc",            # MEM_GRAN, for a claim in paragraphs
]

# ...and PCIETHER.DRV's, which only exist where its driver does: the row is
# kern_mega's (SPEC.md 125.5) and its claim terms live in its own sources. A
# tree WITHOUT drivers/pciether/ (the kernel row landed before the driver)
# skips that one row's claim check and says so; a tree with it must resolve.
PCIETH_SOURCES = [
    "drivers/pciether/rtl8139.inc",     # RT_RING, RT_CLAIM: rt_claim's claim
    "drivers/pciether/pciether.asm",    # NIC_RINGSZ, SK_RINGSLK: sk_cardcap's
]

# row -> (the DRVM_ constant, the DRVM_IMG_ term, the built image). The ORDER
# is drv_tab's, and it is checked against drv_tab below rather than trusted.
ROWS = [
    ("Sound",      "DRVM_SND", "DRVM_IMG_SND", "sound.drv"),
    ("Hard Drive", "DRVM_HDD", "DRVM_IMG_HDD", "hdd.drv"),
    ("Ethernet",   "DRVM_ETH", "DRVM_IMG_ETH", "ether.drv"),
    ("Ram Disk",   "DRVM_RAM", "DRVM_IMG_RAM", "ramdisk.drv"),
    ("os88net",    "DRVM_NET", "DRVM_IMG_NET", "net.drv"),
    # SPEC.md 9.11's absolute pointer. THE ONE DRVC_OVL ROW IN drv_tab, so
    # unlike the five above it publishes nothing - but it is a row, it has a
    # SYSTEM.CFG bit and the Drivers page prices it, so it is in drv_memk and
    # therefore here
    ("Absolute mouse", "DRVM_VMM", "DRVM_IMG_VMM", "vmmouse.drv"),
    # SPEC.md 9.12's CH375 USB mouse: DRVC_POINT, last on kern_big and after
    # the absolute mouse on kern_emu
    ("USB Mouse", "DRVM_USBM", "DRVM_IMG_USBM", "usbmouse.drv"),
    # SPEC.md 107's EMS.DRV: DRVC_EMS, after the USB mouse on both big builds
    ("EMS", "DRVM_EMS", "DRVM_IMG_EMS", "ems.drv"),
    # SPEC.md 119's CDROM.DRV: DRVC_CD, after EMS on both big builds
    ("CD-ROM", "DRVM_CD", "DRVM_IMG_CD", "cdrom.drv"),
    # SPEC.md 122's HTTPFS.DRV: DRVC_HTTP, after the CD-ROM on both big builds
    ("HTTP Drive", "DRVM_HTTP", "DRVM_IMG_HTTP", "httpfs.drv"),
    # SPEC.md 120's VESA.DRV: the second DRVC_OVL row, LAST on both big
    # builds, with a SYSTEM.CFG bit (8) and a Drivers-page price like the rest
    ("VESA Display", "DRVM_VESA", "DRVM_IMG_VESA", "vesa.drv"),
    # SPEC.md 125's PCIETHER.DRV: DRVC_NET like ETHER.DRV, LAST and on
    # kern_mega ALONE (the rest of this table is kern_big's superset, which the
    # %ifdef-blind regexes above read whole), SYSTEM.CFG bit 11
    ("PCI Ethernet", "DRVM_PCIETH", "DRVM_IMG_PCIETH", "pciether.drv"),
    # SPEC.md 9.15's PC1 mouse: another DRVC_POINT row after all optional rows
    ("PC1 Mouse", "DRVM_PC1", "DRVM_IMG_PC1", "pc1mouse.drv"),
    ("CGA Light Pen", "DRVM_PEN", "DRVM_IMG_PEN", "lightpen.drv"),
    # SPEC.md 137's game port: DRVC_JOY, on every big build but kern_emu
    ("Joystick", "DRVM_JOY", "DRVM_IMG_JOY", "joystick.drv"),
    # SPEC.md 138's ZIP.DRV: DRVC_ZIP, the last row on every big build
    ("Zip Drive", "DRVM_ZIP", "DRVM_IMG_ZIP", "zip.drv"),
]

EQU = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s+equ\s+(.+?)\s*(?:;.*)?$", re.M)


def symbols(sources=None, known=None):
    """Every `NAME equ EXPR` in SOURCES, resolved to an int where it is one.

    NASM's expressions here are arithmetic over other equs, so they are
    evaluated rather than pattern-matched: RD_TABMAXKB is `RD_MAXEXT * 2 /
    1024` and reading it as a literal would read it as nothing.
    """
    raw = {}
    for rel in SOURCES if sources is None else sources:
        with open(os.path.join(ROOT, rel), errors="replace") as f:
            for name, expr in EQU.findall(f.read()):
                raw.setdefault(name, expr)          # first spelling wins
    out, pending = dict(known or {}), True
    while pending:
        pending = False
        for name, expr in raw.items():
            if name in out:
                continue
            v = evaluate(expr, out)
            if v is not None:
                out[name] = v
                pending = True
    return out


def evaluate(expr, known):
    """One NASM expression as an int, or None while a name is still unknown."""
    e = re.sub(r"\b([0-9A-Fa-f]+)h\b", lambda m: "0x" + m.group(1), expr)
    e = e.replace("/", "//")                        # NASM's / is integer
    names = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", e))
    for n in names:
        if n.lower().startswith("0x"):
            continue
        if n not in known:
            return None
        e = re.sub(r"\b%s\b" % re.escape(n), str(known[n]), e)
    try:
        v = eval(e, {"__builtins__": {}}, {})       # arithmetic over ints only
    except Exception:
        return None
    return v if isinstance(v, int) else None


def kb(n):
    """Bytes -> HALF-KB, the way drv_load rounds a driver image up (SPEC.md
    50.2.1: an image is claimed to 512 bytes, and drv_memk counts halves)."""
    return int(math.ceil(n / 512.0))


def main():
    s = symbols()
    for n in ("DRVM_PLUS", "DRV_MAX"):
        if n not in s:
            check(False, "%s is defined in the sources this reads" % n,
                  "the figure's own machinery moved - point SOURCES at its new "
                  "home rather than letting this row pass on an empty table")
            done("t_drvmem")

    plus = s["DRVM_PLUS"]

    # --- 1. drv_memk is drv_tab's order, row for row ------------------------
    # nasm's own %if checks the LENGTH. Nothing checks that row 2's figure is
    # row 2's driver, and a table read by index is exactly the kind that gets
    # re-ordered correctly in one place and not the other.
    src = open(os.path.join(ROOT, "kernel/driver.inc"), errors="replace").read()
    tab = re.findall(r"^\s*dw\s+drv_f_(\w+),\s*DRVT_(\w+)", src, re.M)
    memk = re.search(r"^drv_memk:(.*?)^%if \(\$ - drv_memk\)", src,
                     re.M | re.S)          # ...and NOT the first ^%if:
                                           # the %ifdef KERN_BIG is INSIDE
                                           # the table and stopping there
                                           # reads three rows of five
    order = re.findall(r"^\s*dw\s+(DRVM_\w+)", memk.group(1), re.M) if memk else []
    eq(len(order), len(tab), "drv_memk has one word per drv_tab row",
       "nasm's %if catches a SHORT table on the build it is assembling; this "
       "catches one that lost a row under an %ifdef the build did not take")
    eq(order, [r[1] for r in ROWS][:len(order)],
       "drv_memk's rows are drv_tab's, in order",
       "the table is read by INDEX (cp_drv_mem1 shifts the row number), so a "
       "figure in the wrong slot prices the wrong driver and nothing refuses it")

    # --- 2. every image term is the image the build just made ---------------
    seen = 0
    for title, total, img, drv in ROWS:
        p = os.path.join(BUILD, drv)
        if not os.path.exists(p):
            continue                                # not built: t_pkg's job
        seen += 1
        # THE RESIDENT SIZE, WHICH IS NO LONGER THE FILE SIZE. A driver's
        # trailing zeros are stripped by os88drv.py and re-made by drv_bss, so
        # what the loader claims is file + bss (byte +31, in paragraphs) -
        # docs/plans/O88-COMPRESSION-PLAN.md 12.6. ether.drv is 13,602 bytes on the
        # floppy and 17,666 in memory, and the column is the second number.
        # ...AND THE FILE IS NO LONGER THE IMAGE EITHER (SPEC.md 20.13.2).
        # Every shipped driver is LZ4 on the disk now, and every term below -
        # the bss arithmetic, the KB column, DRV_MAX_KB - is about what
        # drv_load CLAIMS, which is the unpacked size. Reading the file here
        # under-reports all three at once, which is a column that is wrong in
        # the safe direction and therefore the kind nobody notices.
        blob = os88drv.image_unwrap(open(p, "rb").read())
        # ...and the stripping is LOSSLESS. os88drv.py takes whole paragraphs
        # of TRAILING ZEROS off the file and drv_bss puts them back at load, so
        # the two together must reproduce the assembler's own output byte for
        # byte. Rounding that count UP instead of down is what this catches:
        # the first version did, and took seven bytes of real code off
        # sound.drv with nine trailing zeros.
        src = os.path.join(ROOT, "build", drv.replace(".drv", ".bin"))
        if os.path.exists(src):
            orig = open(src, "rb").read()
            rebuilt = blob[:8] + orig[8:10] + blob[10:31] + b"\0" \
                      + blob[32:] + b"\0" * (blob[31] * 16)
            eq(rebuilt, orig, "%s: stripped + bss is the assembled image"
               % title, "os88drv.py takes only whole paragraphs of trailing "
               "zeros; anything else and drv_bss restores the wrong bytes")
        want = kb(len(blob) + blob[31] * 16)
        eq(s.get(img), want, "%s: %s is ceil((%s + its bss) / 512)"
           % (title, img, drv),
           "a driver's image IS a heap claim (drv_load rounds the file up to 512 "
           "and claims that), so the column is wrong by the difference the "
           "moment the driver grows - and nothing else in the tree compares "
           "these two numbers")
        check(want <= 2 * s.get("DRV_MAX_KB", 40),
              "%s: %s fits DRV_MAX_KB" % (title, drv),
              "drv_load refuses an image over DRV_MAX_KB, so this driver no "
              "longer loads at all - the column is the least of it",
              got=want, want="<= %s" % s.get("DRV_MAX_KB"))
    check(seen > 0, "the drivers are built",
          "run `make` first - this row reads build/*.drv, and with none of them "
          "there it would pass by checking nothing")

    # --- 3. ...and every claim term is the driver's own constant ------------
    # Each expression is re-derived from the source that TAKES the claim, so a
    # pool that doubles or a ring that grows fails here rather than on screen.
    # A claim whose size is a BYTE count is taken in PARAGRAPHS (OSAPI_MEM_P,
    # SPEC.md 50.3.7), which the heap rounds to its granule and not to a KB:
    # n bytes, granted to MEM_GRAN paragraphs, in halves rounded up (a 256-
    # byte granule's odd quarter is still a half the column has to show). It
    # was ceil(n / 1024) * 2 while those claims went through a KB door, and
    # that read the Ethernet pool's 16,896 bytes as 34 halves where the heap
    # grants 33
    gran = 16 * s["MEM_GRAN"]
    ceil_gran = lambda n: (((n + gran - 1) // gran) * gran + 511) // 512
    want = {
        "DRVM_SND": s["DRVM_IMG_SND"]                       # its image...
                    + 2 * s["SBL_PLAYKB"],                  # ...and the ring a
                                                            # player's pool is
        # NO CLAIM AT ALL. This was `+ HD_MAXVOL * HDD_LISTKB`, a 6KB listing
        # buffer per mounted volume, and SPEC.md 22.6 retired the donation -
        # the kernel lists every volume into its own `.lowbss` now. HD_MAXVOL
        # must NOT come back here: a mounted partition is a row of the
        # driver's bss, which ships inside the image and is already counted.
        "DRVM_HDD": s["DRVM_IMG_HDD"],
        # **THE POOL, NOT ONE RING A SLOT** (SPEC.md 72.21). This was
        # NET_SOCKS * (rx + tx), which is exactly the arithmetic the ring pool
        # exists to break: a slot is 128 bytes of bss and a ring pair is 9,216
        # of the claim, and multiplying them together is what made two more
        # handles cost 18KB. NET_SOCKS must NOT appear here - if it comes back,
        # the weld is back.
        "DRVM_ETH": s["DRVM_IMG_ETH"]
                    + ceil_gran(s["SK_RXMAX"] + s["SK_TXMAX"]        # the bulk pair
                              + s["SK_NLEAN"] * (s["SK_LEANRX"]      # ...and the lean
                                                 + s["SK_LEANTX"])), # ones beside it
        "DRVM_RAM": (s["DRVM_IMG_RAM"]
                     + ceil_gran(s["RD_TABMAXB"])           # the chain table
                     + 2 * s["RD_EXTMAXKB"]) | plus,        # ...and the bounce
        "DRVM_NET": s["DRVM_IMG_NET"],                      # no heap claim at all
        # ...and nor does the absolute mouse: it hooks no vector, owns no port
        # and keeps no buffer, so the image IS the whole footprint
        "DRVM_VMM": s["DRVM_IMG_VMM"],
        # ...nor does the CH375 USB mouse (SPEC.md 9.12): its one buffer is
        # the 64-byte descriptor, which is in the image, and its worker runs
        # on SCH_DRV_STK of the KERNEL's stack rather than on a claim.
        #
        # THE ROW ARRIVED WITHOUT THIS LINE and every run of this file died on
        # a KeyError before reaching section 4 - a gate that does not fail, it
        # CRASHES, so nothing after it was checked at all.  `ROWS` is derived
        # from drv_memk and this table is written by hand, so a new driver
        # takes the file out until somebody adds its term.
        "DRVM_USBM": s["DRVM_IMG_USBM"],
        # ...nor does EMS.DRV (SPEC.md 107): its tables are its bss, and the
        # memory it hands out is the BOARD's, not the heap's
        "DRVM_EMS": s["DRVM_IMG_EMS"],
        # ...nor does CDROM.DRV (SPEC.md 119): its sector buffer, TOC and
        # handle cache are its bss, inside the image's claim
        "DRVM_CD": s["DRVM_IMG_CD"],
        # HTTPFS.DRV (SPEC.md 122): its image, and the index it holds while
        # a drive is mounted - the largest HF_MAXREC allows, one claim
        "DRVM_HTTP": s["DRVM_IMG_HTTP"] + 2 * s["HF_IDXKB"],
        # ...nor does VESA.DRV (SPEC.md 120): its probe buffers, mode table
        # and the arrow's save-under are bss, inside the image
        "DRVM_VESA": s["DRVM_IMG_VESA"],
        # ZIP.DRV claims nothing: its transfers go into the caller's buffer
        # and its state is bss (SPEC.md 138.3, 138.9)
        "DRVM_ZIP": s["DRVM_IMG_ZIP"],
    }
    # PCIETHER.DRV (SPEC.md 125.4, 125.5) shares ETHER.DRV's stack as source,
    # and claims TWO things: rt_claim's ring + transmit buffer, from attach to
    # detach, and the socket pool - at the largest rung sk_cardcap lets the
    # card's ring hold (NIC_RINGSZ - SK_RINGSLK), which on the RTL8139's 8KB
    # ring is NOT the pool's top. Pricing it at SK_RXMAX, as ETHER.DRV's row
    # is, both counts a rung the card never takes and leaves out the ring.
    pcieth = os.path.isdir(os.path.join(ROOT, "drivers/pciether"))
    if pcieth:
        p = symbols(PCIETH_SOURCES, s)
        cap = p["NIC_RINGSZ"] - p["SK_RINGSLK"]
        rung = [rx for rx in (s["SK_RXMAX"], s["SK_RXMID"], s["SK_RXCAP0"])
                if rx <= cap]
        check(bool(rung), "PCIETHER.DRV's ring holds at least the floor rung",
              "sk_cardcap refuses every rung, so the pool is never claimed")
        rx = rung[0] if rung else s["SK_RXCAP0"]
        want["DRVM_RT_PCIETH"] = ceil_gran(p["RT_CLAIM"])
        want["DRVM_SK_PCIETH"] = ceil_gran(rx + rx // 2
                                           + s["SK_NLEAN"] * (s["SK_LEANRX"]
                                                              + s["SK_LEANTX"]))
        want["DRVM_PCIETH"] = (s["DRVM_IMG_PCIETH"] + want["DRVM_RT_PCIETH"]
                               + want["DRVM_SK_PCIETH"])
        for n in ("DRVM_RT_PCIETH", "DRVM_SK_PCIETH"):
            eq(s.get(n), want[n], "PCI Ethernet: %s is the driver's own claim" % n,
               "kernel/driver.inc copies drivers/pciether/'s arithmetic "
               "(SPEC.md 31.6.2, 125.5): the ring is RT_CLAIM at the heap's "
               "granule and the pool is the rung sk_cardcap allows")
    else:
        print("t_drvmem: no drivers/pciether/ in this tree - PCI Ethernet's "
              "claim terms are not re-derived")
    for title, total, _img, _drv in ROWS:
        if total not in want:
            continue
        eq(s.get(total), want[total],
           "%s: %s is its image plus the claims it works with" % (title, total),
           "the kernel cannot %include a driver's source - they are separate "
           "flat binaries - so this arithmetic is a COPY of the driver's. "
           "SPEC.md 31.6.2 says which claims count and which do not")

    # --- 4. the flag is a flag ----------------------------------------------
    for title, total, _img, _drv in ROWS:
        v = s.get(total, 0)
        check(0 < (v & ~plus) < 10000,
              "%s: %s is a plausible number of half-KB" % (title, total),
              "the figure is drawn as decimal digits with the top bit masked "
              "off (cp_drv_memstr); a five-digit one runs the column into the "
              "scroll arrows and a zero one draws nothing at all",
              got=v & ~plus, want="1..9999")
    check(s["DRVM_RAM"] & plus,
          "the RAM disk's figure carries DRVM_PLUS",
          "its arena is [rd_kb] - the USER's number, not the driver's - so its "
          "row prices the driver and says '+' for the store (SPEC.md 31.6.2)")
    for title, total, _img, _drv in ROWS:
        if total == "DRVM_RAM":
            continue
        check(not (s.get(total, 0) & plus),
              "%s: no '+' - its ceiling is a real one" % title,
              "'+' means the user sizes the rest on another page. Every other "
              "row's largest claim is bounded by the driver or the machine, so "
              "a '+' here would be telling the user the number is open-ended "
              "when it is not")

    # --- 5. a CLASS total, which is what the caption QUOTES -----------------
    # SPEC.md 51.12.1: the ceiling a caption prints - `Hard drives (Up to
    # 32K)` - is the sum of drv_memk over the rows of that class, and every
    # term of it is fixed at assembly time.  So it is not a call any more; it
    # is DRVM_CEIL_DISK / DRVM_CEIL_NET, an `equ` in kernel/driver.inc
    # mirrored into apps/os88api.inc.  This file is the one that can check the
    # SUM, which nasm cannot: a %if in driver.inc pins each constant to its
    # one drv_memk row, and what it CANNOT see is a SECOND row of the same
    # class being added - which would move the real ceiling and leave both the
    # kernel's constant and the SDK's agreeing with each other and wrong.
    #
    # ...and the same sum still has to fit the caption's fixed TWO-character
    # hole.  dos_mem_numn writes the digits backwards and stops when the field
    # is full, so a three-digit total does not overflow the label, it prints
    # the LOW TWO DIGITS: 132 reads as 32.  A wrong number that looks right,
    # on the one page whose whole job is telling the user how much memory they
    # will get.
    #
    # The field was three wide for exactly this fear, which cost a blank
    # column on every machine against a driver that has not been written.  A
    # bound is better than padding, and this is the file that can state it:
    # the sum is over the same terms re-derived above, so it moves when a
    # driver moves.  ONLY the two classes the page captions - DRVC_FILE is not
    # on it, and asserting a class nobody prints would be a rule about nothing.
    # ...re-read, because `src` was re-bound to a path inside section 2's loop
    dsrc = open(os.path.join(ROOT, "kernel/driver.inc"), errors="replace").read()
    rows = re.search(r"^drv_tab:(.*?)^(?:thmv_row|drv_memk):", dsrc, re.M | re.S)  # thmv_row follows the table, outside DRV_MAX (SPEC.md 76.14.14)
    klass = re.findall(r"^\s*db\s+(DRVC_\w+)\b", rows.group(1), re.M) \
        if rows else []
    eq(len(klass), len(ROWS), "every drv_tab row names a class",
       "the sum below is per CLASS, so a row whose class this cannot see is a "
       "row silently left out of it")
    api = os.path.join(ROOT, "apps/os88api.inc")
    asrc = open(api, errors="replace").read()
    # The row kern_small does not have (SPEC.md 125.5: PCIETHER.DRV is on
    # every big build - kern_big, kern_emu and kern_mega), and so a ceiling
    # PER KERNEL: DRVM_CEIL_NET_PCI is what DOS.O88 quotes (every kernel DOS
    # runs on has the row), DRVM_CEIL_NET is kern_small's, held to the rows
    # that kernel has. ETHER.DRV and PCIETHER.DRV are ALTERNATIVES in one
    # publication slot (drv_load_at refuses whichever attaches second,
    # DRVE_CLASS), so with the row DRVC_NET's ceiling is the LARGER of the
    # two, not their sum.
    mega_only = {"DRVM_PCIETH"}
    for want_cls, width, ceil, mega in (("DRVC_DISK", 2, "DRVM_CEIL_DISK", False),
                                        ("DRVC_NET", 2, "DRVM_CEIL_NET", False),
                                        ("DRVC_NET", 2, "DRVM_CEIL_NET_PCI", True)):
        total = 0
        for (title, memk, _img, _drv), cls in zip(ROWS, klass):
            if cls != want_cls or (memk in mega_only and not mega):
                continue
            if mega and want_cls == "DRVC_NET":
                total = max(total, s.get(memk, 0) & ~plus)
            else:
                total += s.get(memk, 0) & ~plus
        total = (total + 1) // 2        # drv_memk is half-KB; a ceiling is
                                        # KB, rounded UP
        for where, src in (("kernel/driver.inc", dsrc),
                           ("apps/os88api.inc", asrc)):
            m = re.search(r"^%s\s+equ\s+(\d+)" % ceil, src, re.M)
            eq(int(m.group(1)) if m else -1, total,
               "%s in %s is %s's ceiling" % (ceil, where, want_cls),
               "SPEC.md 51.12.1: the caption quotes this constant instead of "
               "walking drv_memk at run time, so it has to BE the sum. "
               "driver.inc's own %if pins it to one row and t_mirror keeps "
               "the two files level; this is the check that sees a SECOND "
               "row of the class, which neither of those can")
        check(0 < total < 10 ** width,
              "%s sums to %d KB, which fits the caption's %d digits"
              % (want_cls, total, width),
              "apps/dos/dos.asm draws this into a %d-wide hole and "
              "dos_mem_numn DROPS the high digits rather than refusing - widen "
              "dos_mhddk/dos_mnetk, DOS_MCKW and dos_mem_num%d together, or the "
              "page quotes a number that is wrong and looks fine (SPEC.md "
              "96.36.7.1)" % (width, width),
              got=total, want="1..%d" % (10 ** width - 1))

    print("t_drvmem: %d rows, %d images re-measured, %d constants resolved"
          % (len(ROWS), seen, len(s)))
    done("t_drvmem")


if __name__ == "__main__":
    main()
