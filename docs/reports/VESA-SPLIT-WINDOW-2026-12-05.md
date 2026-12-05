# VESA.DRV serves split-window VBE cards (ET4000/W32, Mach64GX)

**A measurement, not maintained.** 2026-12-05, branch `vc/splitwin`. Every time
is an **86Box** time (386DX-25, `vm/386-mega-cdrom`), not a cycle count; ratios
on one machine are what is claimed. Contract: SPEC.md 120.2.2, 120.11.1,
120.16, 120.20.

Both cards' VBE 1.2 BIOS reports window A write-only (05h) and window B
read-only (03h) at A000h. The driver now offers such modes (`vx_offer`) and
sets both windows to one page per switch (`vx_setwin`: `4F05h` BL=0 then 1).
Window B at another segment stays refused.

| card | 86Box device | modes served | switch real mode (pair / single call) | switch kern_mega (reflected pair -> direct) |
|---|---|---|---|---|
| Tseng ET4000/W32 | `et4000w32` (`et4000w32i`, `et4000w32_vlb` attach too) | 10: 640x400..1024x768 x8, 640x480/800x600 x16 | 43.8 / 23.2 us | 354.8 -> 7.1 us |
| ATI Mach64GX | `mach64gx_isa` (`mach64gx_vlb` attaches too) | 4: 640x400/480 x8, 640x480 x15/16 | 31.0 / 16.8 us | 342.1 -> 6.6 us |

`et4000w32i_vlb` boots to VGA (not investigated). Direct registers: ET4000
3CDh (write nibble | read nibble<<4) + 3CBh bits 0/4; Mach64 MEM_VGA_WP_SEL /
RP_SEL (I/O 56ECh/56EEh, 5AECh/5AEEh, pages 2W, 2W+1), both read off the BIOS's
own calls and proven at run time by `vx_bkchk` against the BIOS pair.

**Pixel evidence (real mode, kern_big):** on each card the 640x480x8 VESA
desktop (menu dropped/closed, folder opened and scrolled, window dragged,
arrow swept) is 0 pixels different from the SAME card's own VGA mode 12h render
of the same actions. Across cards the 8x8 glyph pixels differ (each BIOS ROM
has its own font; true in plain VGA too), so no cross-card compare is made.
kern_mega direct vs BIOS pair: 0 differing pixels both cards.

**Rows:** `vesamodel` (split leg: separately modelled banks; RED when the
second 4F05h is removed), `vesasplit` (RED `--red pair`: 1,851 / 1,859 /
14,865 wrong pixels W32), `megabank-w32`, `megabank-mach64` (RED formula:
vx_dispi 0; RED both: wrong pixels 89+22,283 W32, 24 Mach64).

**Not done:** the arrow cursor's read is not in the model (covered on the
glass); hardware never run; `_vlb` W32i unexplained.
