# VESA bank switches on kern_mega, per chip family: before and after

**This is a measurement and it is not maintained.** Taken on 2026-12-05 on
branch `vc/bank2`. It extends `VESA-MEGA-BANK-DIRECT-2026-12-05.md` (the
Cirrus) to the other VBE 1.2 chips 86Box models. **Every time is an 86Box
time**, not a cycle count; the ratios on one machine are what is claimed.
Method as the Cirrus report: VESABENCH's `SAME 2x fill 8x1` / `ACROSS 2x fill
8x1` rows on kern_mega, a switch = (ACROSS - SAME) / 2. "Before" is the shipped
`build/vesa.drv` (reflected `4F05h`), "after" is `build/megak/vesa.drv`.

| chip (86Box device) | machine | before | after | speed-up |
|---|---|---|---|---|
| Cirrus GD5428 (`cl_gd5428_isa`) | 386DX-25 | 188.1 us | 6.9 us | 27x |
| Trident TVGA 8900D (`tvga8900`) | 386DX-25 | 175.2 us | 4.8 us | 36x |
| Trident TVGA 9000B (`tvga9000b`) | 386DX-25 | 176.7 us | 8.4 us | 21x |
| S3 86C928 (`s3_86c928_isa`) | 386DX-25 | 204.9 us | 10.5 us | 19x |
| Trident TGUI 9440 (`tgui9440_vlb`) | **486DX2-66 (`vm/486-vlb`)** | 40.2 us | 0.86 us | 47x |
| Cirrus | 286-16 | 470.2 us | 14.3 us | 33x |
| Trident 8900D | 286-16 | 446.3 us | 10.6 us | 42x |
| Trident 9000B | 286-16 | 449.1 us | 15.9 us | 28x |
| S3 928 | 286-16 | - | - | no picture on the 286 profile (black screen: the BIOS wants a 386) |

The `4F05h` row itself reads 172.6 (Trident 8900D), 174.5 (9000B), 191.7 (S3)
and 38.95 us (486) on the machines above. The 486 figure is the first VLB/486
number this tree has had from 86Box: a reflected `4F05h` is 39 us there.

## Which families 86Box has, and what each BIOS carries

`VBE` is read by a boot sector that calls `4F00h`/`4F01h` and prints the
result (scratch tool; a card is "served" only if its ROM carries VBE >= 1.2
and a packed mode with window A readable and writable, SPEC.md 120.2.2).

| family | VBE in ROM | served |
|---|---|---|
| Tseng ET4000AX, all seven BIOSes | none (`4F00h` returns AX unchanged) | no |
| Tseng ET4000/W32, W32i (ISA/VLB) | 1.2, **window A write-only** (A=05, B=03, both A000h) | no |
| Trident 8900B | boots to a blank text screen here | no |
| Trident 8900CL/D, 8900DR, 9000B, NEC SV9000 | 1.2 | **yes** |
| Trident TGUI 9400CXi, 9440AGi (VLB) | 1.2 | **yes** |
| S3 86C911, 86C924 (all BIOSes) | 1.0 | no |
| S3 86C801, 86C805, 86C928 (all BIOSes) | 1.2 | **yes** |
| ATI 28800 (all), 18800, Mach8, Mach32 (ISA/VLB) | none | no |
| ATI Mach64GX (ISA/VLB) | 1.2, **window A write-only** (A=05, B=03 at A000h) | no |
| Oak OTI-037/067/077, Paradise PVGA1A, Headland HT216/HT208/HT209, G2 | none | no |
| Paradise WD90C30/31 | 1.1 | no |

Two findings the owner can act on: the **ET4000/W32 and Mach64 BIOSes report a
write-only window A and a read-only window B on the same segment**. They are
refused by the driver's mode filter, not by the hardware: a driver that sets A
and B to the same bank on every switch would serve them, and it would be a
change to the shipped filter and to `vx_setwin`, not to the arm. PCI/VLB
Vision/Trio S3 cards (bank in CRTC 6Ah) and the ET4000/W32p were not tried.

## How each was proved

`tests/megabank.py --chip NAME` boots kern_mega twice on 86Box with the card
(the arm, and the same arm built `-DVXNOBANK`), reads `vx_chip`/`vx_dispi` out
of the driver's data above 1MB, opens B: and drags the Disk window top to
bottom, and compares the screenshots below the menu bar: **0 differing pixels
in every row** (desktop-open and drag), at each card's own largest mode
(Trident 1024x768x8, 9000B 800x600x8, TGUI 1024x768x8, S3 1024x768x16,
Cirrus 1024x768x16 and 800x600x8). RED, recorded: `--red formula` -> `vx_dispi`
0 for every chip (the self-check fell back; S3's red needed the "highest bit
alone" window - the first design's windows hid a missing shift); `--red both`
(self-check compares removed) -> 39,344 (Cirrus), 39,404 (Trident 8900D and
TGUI), 52,997 (9000B), 40,880 (S3) wrong pixels.

Sizes: the arm's image 8,711 bytes (4,821 packed) against the shipped
7,689 / 4,104 (byte-identical to the base build); 18 loader units of 512 on
kern_mega. `MEGA_RESIDENT` 61,952 unchanged.
