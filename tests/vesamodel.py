#!/usr/bin/env python3
"""VESA.DRV's own code against a MODEL of a VBE card no emulator here has.

    python3 tests/vesamodel.py [offer|...]

QEMU's and Bochs's VBE report one window, readable and writable, 64KB, at
A000h, and that is the only card this project can boot. Every refusal in
VESA.DRV's mode filter (SPEC.md 120.2.2, 120.11) is therefore invisible to
every other row. This one assembles drivers/vesa/vesa.asm AS IT SHIPS and
runs routines of it under an x86 core (unicorn) over a model of the card's
mode information block and of 4F05h's bank register, the way tests/picomem.py
does for the PicoMEM.

  offer  vx_offer against a mode information block built field by field:
         the window attributes (SPEC.md 120.11.1: exists, READABLE, writable
         must all be set - a split-window card's write-only window A is not
         offered), the window size, segment and granularity, the depth and
         model, and the geometry. One good block is offered; each field then
         broken alone is refused.

  blitp  VX_BLITP (SPEC.md 120.11.2) through vx_prim - the kernel's own hook
         shape, a far return onto a selector byte - against a BANKED
         framebuffer (4F05h modelled through the int 10h hook, 64KB and 32KB
         granularity, a stride that puts a window edge mid-row): random
         plane-major blocks at aligned and unaligned x, rows above and below
         the display, 8 and 16bpp, compared pixel for pixel with the colour
         index the four planes spell, and every pixel OUTSIDE the block
         untouched.

  rows   the wallpaper's shape (SPEC.md 120.3.4): 800x600x16, one-row
         VX_BLITD calls down every row in the ground's piece order, the
         window never reset, 32KB and 64KB granularity, on a BIOS that keeps
         BP and on one whose 4F05h hands it back changed (Bochs's 916Dh) -
         every byte of the screen asserted. Red: vx_int10 without its
         `push bp` on the stack-hop path (each row opening with a bank switch
         reads its source through [bp+F_ES] and draws the window).

  split  the SPLIT-WINDOW pair (SPEC.md 120.11.1): a BIOS whose window A is
         write-only (05h) and window B read-only (03h), both at A000h, with
         the two banks MODELLED SEPARATELY - a write lands through A's bank and
         a read answers from B's. The offer leg proves such a block is offered
         (and sets vx_split), a B at ANOTHER segment, an unreadable B and an
         unwritable A are not; the legs then run the bodies that READ through
         the window - VX_SAVE, VX_SCROLL and the XOR VX_FILL - across window
         edges mid-row and compare with the card's memory: right ONLY when
         vx_setwin set both windows. A control with vx_split forced to 0 must
         FAIL (the model really separates the banks).

  blitd  VX_BLITD (SPEC.md 120.7, 120.11.4) through the same model: 16bpp rows
         copied as the package wrote them, 8bpp bytes, and on a 15bpp mode
         (vx_depth 15, published to the kernel as 16) the package's RGB565
         words converted to 5:5:5 - clipped on every side, the window edge
         crossed mid-row, nothing outside the block touched.

Broken on purpose (each measured): removing the second 4F05h (BL = 1) from
vx_setwin makes every "split" leg FAIL; taking the readable bit out of vx_offer's
mask (`and al, 0x05 / cmp al, 0x05`, the old test) makes the "window A not
readable" cases FAIL - the mode is offered; swapping two planes in vxp_blitp's
.px composition makes every blitp case FAIL.

Needs nasm and the `unicorn` Python module (pip install unicorn).
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INSN, \
        UC_HOOK_INTR, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
    from unicorn.x86_const import UC_X86_REG_SP, UC_X86_REG_CS, \
        UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS, UC_X86_REG_AX, \
        UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX, UC_X86_REG_SI, \
        UC_X86_REG_DI, UC_X86_REG_BP
except ImportError:
    print("SKIP: the unicorn module is not installed (pip install unicorn)")
    sys.exit(0)

SEG = 0x1000                    # the image's CS=DS=ES=SS: org 0 at SEG:0
BASE = SEG << 4
FAILS = []
DEBUG = bool(os.environ.get('VESAMODEL_DEBUG'))


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def assemble(tmp):
    mapf = os.path.join(tmp, "vesa.map")
    out = os.path.join(tmp, "vesa.bin")
    wrap = os.path.join(tmp, "vesa_w.asm")
    with open(wrap, "w") as f:
        f.write("[map symbols %s]\n%%include \"%s\"\n"
                % (mapf, os.path.join(ROOT, "drivers", "vesa", "vesa.asm")))
    subprocess.run(["nasm", "-f", "bin", "-w+error",
                    "-I", os.path.join(ROOT, "drivers") + "/",
                    "-I", os.path.join(ROOT, "apps") + "/",
                    "-I", os.path.join(ROOT, "kernel") + "/",
                    "-o", out, wrap], check=True)
    syms = {}
    for line in open(mapf):
        m = re.match(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\S+)\s*$", line)
        if m:
            syms[m.group(3)] = int(m.group(2), 16)
    return open(out, "rb").read(), syms


class Card:
    """The driver image in memory with CS=DS=ES=SS=SEG, and a way to call a
    near routine of it and read its state back."""

    def __init__(self, image, syms):
        self.syms = syms
        self.mu = Uc(UC_ARCH_X86, UC_MODE_16)
        self.mu.mem_map(0, 0x200000)
        self.mu.mem_write(BASE, image)
        self.mu.hook_add(UC_HOOK_INTR, lambda uc, n, ud: None)

    def call(self, name, **regs):
        mu = self.mu
        for r in (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
            mu.reg_write(r, SEG)
        sp = 0xFF00
        stop = 0xFFF0               # a `hlt` the routine's `ret` lands on
        mu.mem_write(BASE + stop, b"\xf4")
        mu.mem_write(BASE + sp, stop.to_bytes(2, "little"))
        mu.reg_write(UC_X86_REG_SP, sp)
        for k, v in regs.items():
            mu.reg_write({"ax": UC_X86_REG_AX, "bx": UC_X86_REG_BX,
                          "cx": UC_X86_REG_CX, "dx": UC_X86_REG_DX,
                          "si": UC_X86_REG_SI, "di": UC_X86_REG_DI,
                          "bp": UC_X86_REG_BP}[k], v)
        mu.emu_start(BASE + self.syms[name], BASE + stop, count=2_000_000)

    def b(self, name, off=0):
        return self.mu.mem_read(BASE + self.syms[name] + off, 1)[0]

    def w(self, name, off=0):
        return int.from_bytes(
            self.mu.mem_read(BASE + self.syms[name] + off, 2), "little")

    def put(self, name, data, off=0):
        self.mu.mem_write(BASE + self.syms[name] + off, bytes(data))


# --- the mode information block ------------------------------------------------
def minfo(**kw):
    """A good 1024x768x8 block, with any field overridden."""
    f = dict(attr=0x009B, wina=0x07, gran=64, wsize=64, sega=0xA000,
             bpsl=1024, x=1024, y=768, bpp=8, model=4, winb=0, segb=0)
    f.update(kw)
    blk = bytearray(256)

    def w(o, v):
        blk[o:o + 2] = int(v).to_bytes(2, "little")
    w(0, f["attr"])
    blk[2] = f["wina"]
    blk[3] = f["winb"]
    w(10, f["segb"])
    w(4, f["gran"])
    w(6, f["wsize"])
    w(8, f["sega"])
    w(16, f["bpsl"])
    w(18, f["x"])
    w(20, f["y"])
    blk[25] = f["bpp"]
    blk[27] = f["model"]
    return bytes(blk)


def offered(card, mode=0x105, **kw):
    card.put("vx_minfo", minfo(**kw))
    card.put("vx_split", b"\x00")
    card.put("vx_nmodes", b"\x00")
    card.call("vx_offer", cx=mode)
    return card.b("vx_nmodes")


def leg_offer(card):
    check(offered(card) == 1, "a good 1024x768x8 block is offered")
    check(offered(card, wina=0x07, bpp=16, model=6, bpsl=2048) == 1,
          "a good 1024x768x16 block is offered")
    # SPEC.md 120.11.1: window A exists + readable + writable, all three
    for wina, what in ((0x05, "not readable (write-only: a split-window card)"),
                       (0x03, "not writable"),
                       (0x01, "exists only"),
                       (0x06, "does not exist"),
                       (0x00, "absent")):
        check(offered(card, wina=wina) == 0,
              "window A attributes %02Xh (%s) is refused" % (wina, what))
    check(offered(card, wina=0x0F) == 1,
          "window A attributes 0Fh (extra bits: relocatable) is offered")
    check(card.b("vx_split") == 0, "a read/write window A leaves vx_split 0")
    # SPEC.md 120.11.1 (amended): the split pair at ONE segment is offered
    sp = dict(wina=0x05, winb=0x03, segb=0xA000)
    check(offered(card, **sp) == 1 and card.b("vx_split") == 1,
          "split pair (A 05h write-only, B 03h read-only, both A000h) is "
          "offered and sets vx_split")
    check(offered(card, **dict(sp, bpp=16, model=6, bpsl=2048)) == 1 and
          card.b("vx_split") == 1, "the split pair is offered at 16bpp too")
    check(offered(card, **dict(sp, winb=0x07)) == 1,
          "split pair with B read/write (07h) is offered")
    check(offered(card, **dict(sp, winb=0x0B)) == 1,
          "split pair with B 0Bh (extra bits) is offered")
    check(offered(card, **dict(sp, segb=0xB800)) == 0,
          "split pair with window B at ANOTHER segment (B800h) is refused "
          "(the stated remainder)")
    check(offered(card, **dict(sp, segb=0xA800)) == 0,
          "split pair with window B at A800h is refused")
    check(offered(card, **dict(sp, winb=0x01)) == 0,
          "split pair whose B cannot be read (01h) is refused")
    check(offered(card, **dict(sp, winb=0x05)) == 0,
          "split pair whose B is write-only (05h) is refused")
    check(offered(card, **dict(sp, winb=0x00)) == 0,
          "write-only A with no window B is refused")
    check(offered(card, **dict(sp, wina=0x03)) == 0,
          "A read-only with a readable B is refused (A must write)")
    check(offered(card, **dict(sp, wina=0x01)) == 0,
          "A exists only, B readable: refused")
    check(offered(card, **dict(sp, wsize=32)) == 0,
          "a split pair with 32KB windows is refused")
    check(offered(card, **dict(sp, gran=48)) == 0,
          "a split pair whose granularity is not a power of two is refused")
    check(offered(card, **dict(sp, gran=32)) == 1 and card.b("vx_split") == 1,
          "a split pair at 32KB granularity is offered")
    # a refused mode must not light the flag
    offered(card, **dict(sp, x=1028))
    check(card.b("vx_split") == 0,
          "a refused split mode leaves vx_split 0")
    # the rest of the filter, each field broken alone
    check(offered(card, wsize=32) == 0, "a 32KB window is refused")
    check(offered(card, gran=48) == 0, "a granularity that is not a power of "
          "two is refused")
    check(offered(card, gran=32) == 1, "a 32KB granularity is offered")
    # SPEC.md 120.11.4: the granularity is a power of two, 1..64KB, and the
    # window shift stored is 6 - log2(granularity): a 64KB page's number
    # shifted up is the window number 4F05h wants
    for g in (1, 2, 4, 8, 16, 32, 64):
        n = offered(card, gran=g)
        wsh = card.b("vx_modes", 9)       # VM_WSH of the record just kept
        check(n == 1 and wsh == 6 - g.bit_length() + 1,
              "granularity %dKB is offered with window shift %d" % (g, 6 -
              g.bit_length() + 1))
    for g in (0, 3, 6, 12, 24, 48, 96, 128, 65):
        check(offered(card, gran=g) == 0,
              "granularity %dKB (not a power of two, or 0, or past 64) is "
              "refused" % g)
    # ...the window's own geometry: only a 64KB window at A000h is drawn
    for sega in (0xB000, 0xA800, 0x0000, 0xC000):
        check(offered(card, sega=sega) == 0,
              "window A at segment %04Xh is refused (SPEC.md 120.11.4)" % sega)
    for ws in (16, 32, 48, 128):
        check(offered(card, wsize=ws) == 0,
              "a %dKB window is refused (SPEC.md 120.11.4)" % ws)
    check(offered(card, attr=0x0083) == 0, "a text mode (no graphics bit) "
          "is refused")
    check(offered(card, x=1028) == 0, "a width off the 8px grid is refused")
    check(offered(card, bpsl=512) == 0, "a stride shorter than a row is "
          "refused")


# =============================================================================
# a banked framebuffer: 4F05h through the int 10h hook
# =============================================================================
WIN = 0xA0000


class Fb:
    """The card's memory behind window A (64KB at A000h). The window IS the
    CPU's memory at A0000h; a bank switch writes it back and loads the new
    page, which is what the hardware's address decode does."""

    def __init__(self, card, gran_kb=64, size=4 << 20, bp_out=None):
        self.card, self.gran = card, gran_kb
        self.bp_out = bp_out            # BP as the BIOS hands it back
        self.mem = bytearray(size)
        self.cur = 0
        self.switches = 0
        card.mu.mem_write(WIN, bytes(self.mem[0:0x10000]))
        self.h = card.mu.hook_add(UC_HOOK_INTR, self.hint)

    def hint(self, uc, intno, ud):
        if intno != 0x10:
            return
        ax = uc.reg_read(UC_X86_REG_AX)
        bx = uc.reg_read(UC_X86_REG_BX)
        if ax == 0x4F05 and (bx >> 8) == 0:
            self.flush()
            self.cur = uc.reg_read(UC_X86_REG_DX) * self.gran * 1024
            uc.mem_write(WIN, bytes(self.mem[self.cur:self.cur + 0x10000]))
            self.switches += 1
            if self.bp_out is not None:     # Bochs's vgabios: 916Dh
                uc.reg_write(UC_X86_REG_BP, self.bp_out)
        uc.reg_write(UC_X86_REG_AX, 0x004F)

    def close(self):
        self.card.mu.hook_del(self.h)

    def flush(self):
        self.mem[self.cur:self.cur + 0x10000] = \
            bytes(self.card.mu.mem_read(WIN, 0x10000))


def prime(card, fb, w=1024, h=768, bpp=8, bpsl=1100, gran=64):
    """The driver's state as an attach to that mode would have left it."""
    wsh = 6 - gran.bit_length() + 1      # log2(64 / gran): 64KB -> 0 ... 1KB -> 6
    card.put("vx_x", w.to_bytes(2, "little"))
    card.put("vx_y", h.to_bytes(2, "little"))
    card.put("vx_bpsl", bpsl.to_bytes(2, "little"))
    card.put("vx_bpp", bytes([bpp]))
    card.put("vx_wsh", bytes([wsh]))
    card.put("vx_win", (0).to_bytes(2, "little"))
    card.put("vx_stktop", (0xE000).to_bytes(2, "little"))
    card.put("vx_pal16", b"".join((0x1000 + i * 0x111).to_bytes(2, "little")
                                  for i in range(16)))


def prim(card, sel, ds_seg, **regs):
    """Enter vx_prim the way the kernel's `call far [vx_ep] / db sel` does."""
    mu = card.mu
    mu.mem_write(BASE + 0xF000, bytes([sel | 0x80, 0xF4]))
    sp = 0xFF00
    mu.mem_write(BASE + sp, (0xF000).to_bytes(2, "little") +
                 SEG.to_bytes(2, "little"))
    for r in (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_SS):
        mu.reg_write(r, SEG)
    mu.reg_write(UC_X86_REG_ES, ds_seg)
    mu.reg_write(UC_X86_REG_SP, sp)
    for k, v in regs.items():
        mu.reg_write({"ax": UC_X86_REG_AX, "bx": UC_X86_REG_BX,
                      "cx": UC_X86_REG_CX, "dx": UC_X86_REG_DX,
                      "si": UC_X86_REG_SI, "di": UC_X86_REG_DI,
                      "bp": UC_X86_REG_BP}[k], v)
    mu.emu_start(BASE + card.syms["vx_prim"], BASE + 0xF001,
                 count=20_000_000)


def pix(fb, bpp, bpsl, x, y):
    o = y * bpsl + x * (1 if bpp == 8 else 2)
    return fb.mem[o] if bpp == 8 else fb.mem[o] | fb.mem[o + 1] << 8


def leg_blitp(card):
    import random
    rnd = random.Random(88)
    SRC = 0x3000                          # the caller's planes
    for bpp, gran, bpsl in ((8, 64, 1100), (16, 64, 2100), (8, 32, 1100),
                            (16, 16, 2100), (8, 1, 1100), (16, 4, 2048)):
        fb = Fb(card, gran)
        prime(card, fb, bpp=bpp, bpsl=bpsl, gran=gran)
        bad = 0
        bg = 0x5A if bpp == 8 else 0xA5A5
        for t in range(40):
            # a fresh card each time: every byte a known ground
            fb.mem[:] = (bytes([bg]) if bpp == 8 else
                         bg.to_bytes(2, "little")) * (len(fb.mem) //
                                                      (1 if bpp == 8 else 2))
            fb.cur = 0
            card.mu.mem_write(WIN, bytes(fb.mem[0:0x10000]))
            card.put("vx_win", (0).to_bytes(2, "little"))
            x = rnd.choice([0, 8, 16, 24, 3, 5, 13, 1000, 1017])
            w = rnd.choice([1, 3, 7, 8, 9, 16, 21, 40, 129])
            w = min(w, 1024 - x)
            h = rnd.choice([1, 2, 5, 17])
            y = rnd.choice([0, 10, 700, 764, -1, -3, 30, 31, 32, 760, 766])
            ph = x & 7
            cols = (ph + w + 7) // 8
            stride = cols + rnd.choice([0, 3, 17])
            step = stride * h + rnd.choice([0, 5])
            planes = [bytes(rnd.randrange(256) for _ in range(step))
                      for _ in range(4)]
            blob = b"".join(planes)
            card.mu.mem_write((SRC << 4), blob + bytes(64))
            prim(card, 17, SRC, ax=x, bx=y & 0xFFFF, cx=w, dx=h, si=0,
                 di=step, bp=stride)
            fb.flush()
            drawn = 0
            for r in range(h):
                for c in range(1024 if False else w):
                    bit = ph + c
                    idx = 0
                    for k in range(4):
                        idx |= ((planes[k][r * stride + bit // 8]
                                 >> (7 - bit % 8)) & 1) << k
                    yy = y + r
                    if 0 <= yy < 768:
                        want = idx if bpp == 8 else 0x1000 + idx * 0x111
                        got = pix(fb, bpp, bpsl, x + c, yy)
                        if got != want:
                            bad += 1
                            if bad == 1:
                                print("    first bad: pixel %d,%d (row %d "
                                      "col %d) got %X want %X" %
                                      (x + c, yy, r, c, got, want))
                        drawn += 1
            # nothing outside the block moved: count non-ground bytes
            nonbg = 0
            unit = 1 if bpp == 8 else 2
            for yy in range(max(0, y - 1), min(768, y + h + 1)):
                for xx in range(max(0, x - 8), min(1024, x + w + 8)):
                    inside = (y <= yy < y + h) and (x <= xx < x + w)
                    if not inside and pix(fb, bpp, bpsl, xx, yy) != \
                            (bg if bpp == 8 else bg):
                        nonbg += 1
            if bad or nonbg:
                check(False, "blitp %dbpp gran %d x=%d y=%d w=%d h=%d: %d "
                      "pixels wrong, %d outside moved" %
                      (bpp, gran, x, y, w, h, bad, nonbg))
                fb.close()
                break
        else:
            check(True, "blitp %dbpp, %dKB granularity, stride %d: 40 random "
                  "blocks pixel-exact, none outside (%d bank switches)" %
                  (bpp, gran, bpsl, fb.switches))
        fb.close()



# =============================================================================
# the split-window card: two banks, one aperture (SPEC.md 120.11.1)
# =============================================================================
class FbSplit:
    """A card whose window A (BL = 0) is write-only and window B (BL = 1) is
    read-only, both over A0000h. The CPU's memory at A0000h is only scratch:
    the card's memory is `mem`, a WRITE lands at mem[wbank + offset] and a
    READ is answered (by fixing the scratch before the load) from
    mem[rbank + offset]. A driver that sets one window leaves the other on
    the page it had, which is exactly the fault the pair prevents."""

    def __init__(self, card, gran_kb=64, size=4 << 20, bp_out=None):
        self.card, self.gran = card, gran_kb
        self.bp_out = bp_out            # BP as the BIOS hands it back
        self.mem = bytearray(size)
        self.wbank = self.rbank = 0
        self.switches = 0
        self.hs = [card.mu.hook_add(UC_HOOK_INTR, self.hint),
                   card.mu.hook_add(UC_HOOK_MEM_READ, self.hread,
                                    begin=WIN, end=WIN + 0xFFFF),
                   card.mu.hook_add(UC_HOOK_MEM_WRITE, self.hwrite,
                                    begin=WIN, end=WIN + 0xFFFF)]

    @property
    def cur(self):
        return self.wbank

    @cur.setter
    def cur(self, v):
        self.wbank = self.rbank = v

    def hint(self, uc, intno, ud):
        if intno != 0x10:
            return
        ax = uc.reg_read(UC_X86_REG_AX)
        bx = uc.reg_read(UC_X86_REG_BX)
        if ax == 0x4F05 and (bx >> 8) == 0:
            bank = uc.reg_read(UC_X86_REG_DX) * self.gran * 1024
            if bx & 0xFF == 0:
                self.wbank = bank
            elif bx & 0xFF == 1:
                self.rbank = bank
            self.switches += 1
            if self.bp_out is not None:     # Bochs's vgabios: 916Dh
                uc.reg_write(UC_X86_REG_BP, self.bp_out)
        uc.reg_write(UC_X86_REG_AX, 0x004F)

    def hread(self, uc, access, addr, size, value, ud):
        o = addr - WIN
        uc.mem_write(addr, bytes(self.mem[self.rbank + o:
                                          self.rbank + o + size]))

    def hwrite(self, uc, access, addr, size, value, ud):
        o = addr - WIN
        self.mem[self.wbank + o:self.wbank + o + size] = \
            (value & ((1 << (8 * size)) - 1)).to_bytes(size, "little")

    def close(self):
        for h in self.hs:
            self.card.mu.hook_del(h)

    def flush(self):
        pass


KPN, KINK, KXORM, KSCR = 0xF200, 0xF210, 0xF211, 0xF300


def split_prime(card, bpp, bpsl, gran, split):
    card.put("vx_kseg", SEG.to_bytes(2, "little"))
    card.put("vx_p_pn", KPN.to_bytes(2, "little"))
    card.put("vx_p_color", KINK.to_bytes(2, "little"))
    card.put("vx_p_xorm", KXORM.to_bytes(2, "little"))
    card.put("vx_p_scroll", KSCR.to_bytes(2, "little"))
    card.put("vx_p_kret", (0xF010).to_bytes(2, "little"))
    card.put("vx_split", bytes([1 if split else 0]))
    card.mu.mem_write(BASE + KPN, bytes([bpp]))
    card.mu.mem_write(BASE + 0xF010, b"\xcb")     # a retf for the kret


def split_run(card, bpp, gran, bpsl, split, seed=11, per=14):
    """The three reading bodies on a split card. Returns (bad, switches)."""
    import random
    rnd = random.Random(seed)
    unit = 1 if bpp == 8 else 2
    fb = FbSplit(card, gran)
    prime(card, fb, bpp=bpp, bpsl=bpsl, gran=gran)
    split_prime(card, bpp, bpsl, gran, split)
    rnd2 = random.Random(seed + 1)
    pal = [0x1000 + i * 0x111 for i in range(16)]
    nb = 768 * bpsl + 4096
    if bpp == 8:
        fb.mem[:nb] = bytes(rnd2.randrange(16) for _ in range(nb))
    else:
        w = bytearray()
        for _ in range(nb // 2):
            w += pal[rnd2.randrange(16)].to_bytes(2, "little")
        fb.mem[:nb] = bytes(w)
    ref = bytes(fb.mem)
    bad = 0

    def pixel(src, x, y):
        o = y * bpsl + x * unit
        return src[o] if bpp == 8 else src[o] | src[o + 1] << 8

    BUF = 0x3000
    # --- VX_SAVE: the rect read back through the window ----------------------
    for t in range(per):
        fb.wbank = fb.rbank = 0
        card.put("vx_win", (0).to_bytes(2, "little"))
        x1 = rnd.choice([0, 8, 40, 96, 200, 456]) & ~7
        w = rnd.choice([8, 24, 64, 120, 330, 520])
        x2 = min(x1 + w, 1024) - 1
        x2 |= 7
        y1 = rnd.choice([0, 3, 20, 60, 127, 300, 500, 700])
        y2 = min(y1 + rnd.choice([1, 4, 13, 40, 200]), 767)
        while (x2 - x1 + 1) * (y2 - y1 + 1) * unit > 60000:
            y2 = y1 + (y2 - y1) // 2      # the buffer stays inside 64KB
        card.mu.mem_write(BUF << 4, bytes(0x40000))
        prim(card, 3, BUF, ax=x1, bx=y1, cx=x2, dx=y2, di=0)
        end = card.mu.reg_read(UC_X86_REG_DI)
        got = bytes(card.mu.mem_read((BUF << 4), end))
        want = bytearray()
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                v = pixel(ref, x, y)
                want += bytes([v]) if bpp == 8 else v.to_bytes(2, "little")
        if got != bytes(want):
            bad += 1
            if DEBUG:
                print("   save bad", x1, y1, x2, y2, len(got), len(want))
    # --- VX_SCROLL: rows copied inside the card (read, bounce, write) --------
    for t in range(per):
        fb.mem[:] = ref
        fb.wbank = fb.rbank = 0
        card.put("vx_win", (0).to_bytes(2, "little"))
        col = rnd.choice([0, 1, 5, 20])
        nbc = rnd.choice([2, 8, 30, 60])
        sdy = rnd.choice([8, 16, 20])
        ydst = rnd.choice([0, 30, 100, 300, 500])
        rows = rnd.choice([10, 40, 120])
        if ydst + sdy + rows > 768:
            rows = 768 - ydst - sdy
        if col * 8 + nbc * 8 > 1024:
            nbc = (1024 - col * 8) // 8
        card.mu.mem_write(BASE + KSCR, b"".join(
            v.to_bytes(2, "little") for v in (col, nbc, sdy, ydst, 1, rows)))
        prim(card, 13, BUF)
        want = bytearray(ref)
        for r in range(rows):
            for x in range(col * 8, col * 8 + nbc * 8):
                o = (ydst + r) * bpsl + x * unit
                so = (ydst + r + sdy) * bpsl + x * unit
                want[o:o + unit] = ref[so:so + unit]
        if bytes(fb.mem[:nb]) != bytes(want[:nb]):
            bad += 1
            if DEBUG:
                print("   scroll bad", col, nbc, sdy, ydst, rows)
    # --- the XOR fill: read, XOR, write --------------------------------------
    for t in range(per):
        fb.mem[:] = ref
        fb.wbank = fb.rbank = 0
        card.put("vx_win", (0).to_bytes(2, "little"))
        x1 = rnd.choice([0, 5, 100, 333, 900])
        x2 = min(x1 + rnd.choice([1, 17, 90, 400]), 1023)
        y1 = rnd.choice([0, 9, 63, 64, 200, 600])
        y2 = min(y1 + rnd.choice([0, 3, 30, 100]), 767)
        ink, xm = rnd.randrange(1, 16), rnd.randrange(1, 16)
        card.mu.mem_write(BASE + KINK, bytes([ink, xm]))
        prim(card, 0, BUF, ax=x1, bx=y1, cx=x2, dx=y2)
        want = bytearray(ref)
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                o = y * bpsl + x * unit
                if bpp == 8:
                    want[o] = ref[o] ^ xm
                else:
                    ix = pal.index(ref[o] | ref[o + 1] << 8)
                    want[o:o + 2] = pal[ix ^ xm].to_bytes(2, "little")
        if bytes(fb.mem[:nb]) != bytes(want[:nb]):
            bad += 1
            if DEBUG:
                print("   xor bad", x1, y1, x2, y2, ink, xm)
    sw = fb.switches
    fb.close()
    return bad, sw


def leg_split(card):
    for bpp, gran, bpsl in ((8, 64, 1100), (16, 64, 2100), (8, 32, 1100),
                            (16, 16, 2100), (8, 64, 1024)):
        bad, sw = split_run(card, bpp, gran, bpsl, split=True)
        check(bad == 0, "split card, %dbpp %dKB granularity, stride %d: "
              "save, scroll and XOR fill read the page they wrote (%d "
              "window calls)" % (bpp, gran, bpsl, sw))
    # the control: the same card and bodies with vx_split forced to 0 (what
    # round 1's driver would do if it offered the mode) MUST read garbage
    bad, sw = split_run(card, 8, 64, 1100, split=False)
    check(bad > 0, "control: with vx_split = 0 the same split card reads "
          "the wrong bank (%d of 42 bodies wrong)" % bad)

def leg_blitd(card):
    import random
    rnd = random.Random(15)
    SRC = 0x3000
    for depth, gran, bpsl in ((16, 64, 2100), (15, 64, 2100), (8, 32, 1100),
                              (15, 32, 2048), (16, 8, 2100), (8, 2, 1100)):
        bpp = 8 if depth == 8 else 16
        unit = 1 if bpp == 8 else 2
        fb = Fb(card, gran)
        prime(card, fb, bpp=bpp, bpsl=bpsl, gran=gran)
        card.put("vx_depth", bytes([depth]))
        bg = 0x5A if bpp == 8 else 0xA5A5
        bad = 0
        for t in range(40):
            fb.mem[:] = (bytes([bg]) if bpp == 8 else
                         bg.to_bytes(2, "little")) * (len(fb.mem) // unit)
            fb.cur = 0
            card.mu.mem_write(WIN, bytes(fb.mem[0:0x10000]))
            card.put("vx_win", (0).to_bytes(2, "little"))
            x = rnd.choice([0, 7, 100, 1000, -5, -40, 1010, 1023, 1030])
            w = rnd.choice([1, 3, 16, 33, 130, 300])
            h = rnd.choice([1, 2, 9, 40])
            y = rnd.choice([0, 10, 31, 32, 33, 700, 760, 767, -2, -20, 770])
            stride = w * unit + rnd.choice([0, 6])
            src = bytes(rnd.randrange(256) for _ in range(stride * h))
            card.mu.mem_write(SRC << 4, src + bytes(64))
            prim(card, 16, SRC, ax=x & 0xFFFF, bx=y & 0xFFFF, cx=w, dx=h,
                 si=0, bp=stride)
            fb.flush()
            for r in range(h):
                for c in range(w):
                    xx, yy = x + c, y + r
                    o = r * stride + c * unit
                    if bpp == 8:
                        want = src[o]
                    else:
                        v = src[o] | src[o + 1] << 8
                        want = v if depth == 16 else \
                            ((v >> 1) & 0x7FE0) | (v & 0x1F)
                    if 0 <= xx < 1024 and 0 <= yy < 768:
                        if pix(fb, bpp, bpsl, xx, yy) != want:
                            bad += 1
                    # untouched: the ground just outside the clipped block
            # the ground beside the block
            for yy in range(max(0, y - 1), min(768, y + h + 1)):
                for xx in range(max(0, x - 3), min(1024, x + w + 3)):
                    if (y <= yy < y + h) and (x <= xx < x + w):
                        continue
                    if pix(fb, bpp, bpsl, xx, yy) != bg:
                        bad += 1
            if bad:
                check(False, "blitd depth %d gran %d x=%d y=%d w=%d h=%d: "
                      "%d pixels wrong" % (depth, gran, x, y, w, h, bad))
                break
        else:
            check(True, "blitd depth %d, %dKB granularity, stride %d: 40 "
                  "random clipped blocks exact (%d bank switches)" %
                  (depth, gran, bpsl, fb.switches))
        fb.close()
        card.put("vx_depth", bytes([8]))


def leg_rows(card):
    """The wallpaper's shape (SPEC.md 120.3.4, fix-mega F2): 800x600x16, a
    1,600-byte row, ONE-ROW VX_BLITD calls down every row of the screen in
    the order the ground's pieces come (the window left wherever the last
    call put it, never reset), on a BIOS whose 4F05h hands BP back changed,
    as Bochs's vgabios does (916Dh). Every byte of every row is asserted:
    a row that opens with a bank switch read its source through [bp+F_ES]
    until vx_int10 kept BP on its stack-hop path, and drew the window."""
    SRC = 0x3000
    pieces = ((698, 32, 799, 77), (0, 20, 799, 31), (0, 32, 697, 77),
              (0, 78, 799, 91), (0, 138, 799, 599), (0, 92, 697, 137),
              (698, 92, 799, 137), (0, 0, 799, 19))
    for gran in (32, 64):
        for bp_out in (None, 0x916D):
            fb = Fb(card, gran, bp_out=bp_out)
            prime(card, fb, w=800, h=600, bpp=16, bpsl=1600, gran=gran)
            card.put("vx_depth", bytes([16]))
            fb.mem[:] = bytes(len(fb.mem))
            fb.cur = 0
            card.mu.mem_write(WIN, bytes(0x10000))

            def want(x, y):
                return (y * 811 + x * 13) & 0xFFFF | 1
            for x1, y1, x2, y2 in pieces:
                w = x2 - x1 + 1
                for y in range(y1, y2 + 1):
                    card.mu.mem_write(SRC << 4, b"".join(
                        want(x, y).to_bytes(2, "little")
                        for x in range(x1, x2 + 1)) + bytes(64))
                    prim(card, 16, SRC, ax=x1, bx=y, cx=w, dx=1, si=0,
                         bp=w * 2)
            fb.flush()
            bad = sorted({y for y in range(600) for x in range(800)
                          if pix(fb, 16, 1600, x, y) != want(x, y)})
            check(not bad, "rows: 800x600x16, %dKB granularity, BIOS BP %s: "
                  "600 one-row blits exact%s (%d bank switches)" %
                  (gran, "kept" if bp_out is None else "%04Xh" % bp_out,
                   "" if not bad else " - rows %s wrong" % bad[:12],
                   fb.switches))
            fb.close()
    card.put("vx_depth", bytes([8]))


# =============================================================================
# the Display page's walk on a card with 15bpp AND 16bpp twins (qa-ext D4)
# =============================================================================
# 86Box's Cirrus GD5428 VBE 1.2 BIOS, as the attach read it off the machine
# (drivers/vesa's vx_modes dumped on 386-mega-cdrom, 2026-12-05): the deep twin
# (111h, 114h) listed BEFORE the 15bpp one (110h, 113h), and 1024x768 at 8
# and 16 only. QEMU lists 15 before 16, which is why tests/vesacp.py never saw
# the walk loop. (mode, x, y, bpp, granularity KB)
CIRRUS = ((0x103, 800, 600, 8, 64), (0x101, 640, 480, 8, 64),
          (0x105, 1024, 768, 8, 64), (0x111, 640, 480, 16, 64),
          (0x114, 800, 600, 16, 64), (0x110, 640, 480, 15, 64),
          (0x113, 800, 600, 15, 64), (0x117, 1024, 768, 16, 16))


class Vbe:
    """A VBE 1.2 BIOS answering 4F00h and 4F01h from a mode list."""
    LIST = 0x30000                      # the BIOS's mode list, 3000:0000

    def __init__(self, card, modes):
        self.card, self.modes = card, {m[0]: m for m in modes}
        lst = b"".join(m[0].to_bytes(2, "little") for m in modes) + b"\xff\xff"
        card.mu.mem_write(self.LIST, lst)
        self.h = card.mu.hook_add(UC_HOOK_INTR, self.hint)

    def hint(self, uc, intno, ud):
        if intno != 0x10:
            return
        ax = uc.reg_read(UC_X86_REG_AX)
        es = uc.reg_read(UC_X86_REG_ES)
        di = uc.reg_read(UC_X86_REG_DI)
        if ax == 0x4F00:
            blk = bytearray(512)
            blk[0:4] = b"VESA"
            blk[4:6] = (0x0102).to_bytes(2, "little")
            blk[14:18] = (0).to_bytes(2, "little") + \
                (self.LIST >> 4).to_bytes(2, "little")
            blk[18:20] = (32).to_bytes(2, "little")   # 2MB
            uc.mem_write((es << 4) + di, bytes(blk))
            uc.reg_write(UC_X86_REG_AX, 0x004F)
        elif ax == 0x4F01:
            m = self.modes.get(uc.reg_read(UC_X86_REG_CX))
            if not m:
                uc.reg_write(UC_X86_REG_AX, 0x014F)
                return
            mode, x, y, bpp, gran = m
            uc.mem_write((es << 4) + di, minfo(
                x=x, y=y, bpp=bpp, model=4 if bpp == 8 else 6, gran=gran,
                bpsl=x * (1 if bpp == 8 else 2)))
            uc.reg_write(UC_X86_REG_AX, 0x004F)
        else:
            uc.reg_write(UC_X86_REG_AX, 0x004F)

    def close(self):
        self.card.mu.hook_del(self.h)


def name(cl):
    if not cl:
        return "Auto"
    bpp = 15 if cl & 0x20 else (16 if cl & 0x10 else 8)
    return "%dx%dx%d" % ((640, 720, 800, 1024)[cl & 3],
                         (400, 480, 600, 768)[(cl >> 2) & 3],
                         bpp)


def attach(image, syms, want=0, modes=CIRRUS):
    """A FRESH image (the kernel frees a detached one and loads it again),
    ATTACHed on the model card (MODES' list) asking for class WANT: the Card,
    the record count and the chosen record's (x, y, bpp)."""
    card = Card(image, syms)
    vbe = Vbe(card, modes)
    card.call("vx_attach", cx=want)
    vbe.close()
    n = card.b("vx_nmodes")
    cur = card.w("vx_cur")
    o = cur - syms["vx_modes"]
    return card, n, (card.w("vx_modes", o + 4), card.w("vx_modes", o + 6),
                     card.b("vx_modes", o + 8))


def walk(card):
    """VXV_NEXT from Auto until it comes back to Auto (or 40 steps)."""
    seq, cl = [], 0
    for _ in range(40):
        card.call("vx_next_x", cx=cl)
        cl = card.mu.reg_read(UC_X86_REG_CX) & 0xFF
        seq.append(cl)
        if cl == 0:
            break
    return seq


def leg_cycle(image, syms):
    for k in (1, 2):                    # attach, detach, attach again
        card, n, cur = attach(image, syms)
        check(n == len(CIRRUS), "attach %d: all %d of the Cirrus' modes "
              "offered (got %d)" % (k, len(CIRRUS), n))
        check(cur == (1024, 768, 16), "attach %d: Auto chooses the largest "
              "mode, deepest at that size - 1024x768x16 (got %r)" % (k, cur))
        seq = walk(card)
        names = [name(c) for c in seq]
        print("        walk: Auto -> " + " -> ".join(names))
        want = ["800x600x8", "640x480x8", "1024x768x8", "640x480x16",
                "800x600x16", "640x480x15", "800x600x15", "1024x768x16", "Auto"]
        check(names == want, "attach %d: the Display page's cycle offers "
              "every class ONCE, in the card's order, and comes back to Auto "
              "(SPEC.md 120.6, 120.28)" % k)
        # every class the walk names picks the record the walk meant
        for cl in seq[:-1]:
            card.put("vx_want", bytes([cl]))
            card.call("vx_select")
            o = card.w("vx_cur") - syms["vx_modes"]
            got = (card.w("vx_modes", o + 4), card.w("vx_modes", o + 6),
                   card.b("vx_modes", o + 8))
            check("%dx%dx%d" % got == name(cl), "attach %d: class %s selects "
                  "%dx%dx%d" % ((k, name(cl)) + got))
    # the class SYSTEM.CFG remembers survives a fresh attach (16bpp and 15bpp)
    card, n, cur = attach(image, syms, want=0x80 | 2 | (2 << 2) | 0x10)
    check(cur == (800, 600, 16), "an attach asking 800x600x16 gets the 16bpp "
          "twin, not 113h's 15 (got %r)" % (cur,))
    card, n, cur = attach(image, syms, want=0x80 | 2 | (2 << 2) | 0x20)
    check(cur == (800, 600, 15), "an attach asking 800x600x15 gets the 15bpp "
          "twin (got %r)" % (cur,))
    # ...and on a card with ONE of the two depths, the other's class runs the
    # twin at the same size (vx_find's fallback, SPEC.md 120.28.3): a 16bpp
    # class saved before VXC_D15 on a 15bpp-only card (a Sierra HiColor DAC),
    # and a 15bpp class carried to a 16bpp-only one - not Auto's 1024x768
    for only, want, got in ((15, 0x10, (800, 600, 15)),
                            (16, 0x20, (800, 600, 16))):
        modes = tuple(m for m in CIRRUS if m[3] in (8, only))
        card, n, cur = attach(image, syms, want=0x80 | 2 | (2 << 2) | want,
                              modes=modes)
        check(cur == got, "a %dbpp-only card asked for %s runs %dx%dx%d "
              "(got %r)" % ((only, name(0x80 | 2 | (2 << 2) | want)) + got
                            + (cur,)))


def main():
    which = sys.argv[1:] or ["offer", "split", "blitp", "blitd", "cycle", "rows"]
    with tempfile.TemporaryDirectory() as tmp:
        image, syms = assemble(tmp)
    card = Card(image, syms)
    if "offer" in which:
        print("leg offer")
        leg_offer(card)
    if "split" in which:
        print("leg split")
        leg_split(card)
    if "blitp" in which:
        print("leg blitp")
        leg_blitp(card)
    if "blitd" in which:
        print("leg blitd")
        leg_blitd(card)
    if "rows" in which:
        print("leg rows")
        leg_rows(card)
    if "cycle" in which:
        print("leg cycle")
        leg_cycle(image, syms)
    if FAILS:
        print("FAIL: %d check(s)" % len(FAILS))
        sys.exit(1)
    print("vesamodel: ok")


if __name__ == "__main__":
    main()
