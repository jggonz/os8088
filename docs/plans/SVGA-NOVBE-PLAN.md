# Non-VBE SVGA Support — Delivery Plan

Binding contract: `SPEC.md` §120.28.

## Goal

Give `VESA.DRV`'s 800x600 and 1024x768 (plus 640x400 / 640x480) desktops — in 8bpp, 15bpp and 16bpp — on nine SVGA chip families that lack a VBE 1.2+ BIOS (ISA, VLB and MCA forms), with direct hardware bank-switching code per family and full resolution + colour-depth switching in both Control Panel faces.

## Chip families

1. **Tseng ET3000 / ET4000 / ET4000W32** (ISA `et3000ax`, `et4000ax`, MCA `et4000mca`, VLB `et4000w32i_vlb`)
2. **Paradise / WD90Cxx** (ISA `pvga1a`, `wd90c11`, `wd90c30`, `wd90c31`)
3. **Oak OTI** (ISA `oti037c` negative control, `oti067`, `oti077`)
4. **Trident TVGA / TGUI** (ISA `tvga8900` [`tvga8900b` no-VBE], `tvga9000b` [`nec_sv9000` no-VBE], VLB `tgui9400cxi_vlb` / `tgui9440_vlb`)
5. **ATI 18800 / 28800 / VGA Edge / Mach8 / Mach32** (ISA `ati18800`, `ati18800w`, `ati28800_5`, `ati28800_wonder1024d_xl_plus`, `mach8_vga_isa`, VLB `mach32_vlb`, MCA `mach32_mca`)
6. **Video 7 / Headland HT2xx** (ISA `v7_vga_1024i`, `v7_vram_2_ergo`, `ht216`, VLB `ht216_32`, MCA `radius_mc`)
7. **Cirrus GD54xx** (ISA `cl_gd5401_isa` negative control, `cl_gd5402_isa`, `cl_gd5428_isa`, VLB `cl_gd5428_migrated_vlb`, MCA `replymcasvga` / `ibm1mbsvga`)
8. **S3 86C911 – Vision968** (ISA `s3_86c911_isa`, `s3_86c924_isa`, `s3_86c928_isa`, VLB `s3_vision864_vlb`, `s3_vision968_vlb`)
9. **Realtek RTG31xx** (ISA `rtg3105`, `rtg3106`)

## Stories

- [x] **S1 Contract & ABI.** `SPEC.md` §120.28, `kernel/vxabi.inc` (`VXC_D15`, additive `VXV_INFO` native SVGA chip name in `DI` when `AX == 0`), `tools/abi.lock.json` updated.
- [x] **S2 Native SVGA probe, mode set and bank switching in `VESA.DRV`.** `drivers/vesa/svgabank.inc`, `drivers/vesa/svgaprob.inc`, `drivers/vesa/vesa.asm`: all 9 families across ISA, VLB and MCA on both `kern_big`/`kern_emu` (`12,018` B image / `7,400` B LZ4) and `kern_mega` (`12,733` B image / `7,932` B LZ4), safe non-destructive detection, VRAM & SC11487 RAMDAC probing, per-family bank writers preserving VGA index ports, `VXV_FSX` refusal in native mode.
- [x] **S3 Control Panel, Hibernate, Catalog & Setup.** Independent 8/15/16bpp resolution & depth selection in `kernel/cpw_vid.inc` (`CPWIDE.DRV` 28,862 B, fixed missing `mov si, cpv_s_t8` so `256` / `32,768` / `65,536` filter tabs render) and `kernel/ctrl.inc` (`cp_vid_vxlabel`), SVGA chip name in Running Mode box, `kernel/hiber.inc` (`hbm_vxchk` non-VBE wake check), `DRVM_IMG_VESA = 24`, `drivers/catalog.toml`, `apps/install/drivers.inc`.
- [x] **S4 86Box Verification across all 9 families (ISA, VLB, MCA) + Control Panel switching.** `tests/svganovbe.py` verified 29 hardware configs + 3 live multi-depth Control Panel sessions (`et4000ax`, `oti077`, `wd90c31`: 1024×768×8 → 800×600/640×480×16 → ×15 → 800×600×8) + 3 `kern_mega` protected-mode non-VBE boots (`et4000ax`, `oti077`, `s3_911`) + 3 negative controls (`vga`, `oti037c`, `gd5401`) + MCA (`radius_mc`, `mach32_mca`, `ibm1mbsvga` on IBM PS/2 Model 55SX).
- [x] **S5 Build, budget and unit gates.** `kern_big` +0 B, `kern_small` +0 B (unchanged), `kern_mega` resident 61,952/68,096 B, `make budget-check`, `tests/vesamodel.py`, `tests/unit/t_drvmem.py`, `tests/unit/t_cpwdat.py`, `tests/unit/t_vidext.py`, `tests/unit/t_abilock.py`, `tests/unit/t_asmrules.py`, `tools/checkdocs.py`, `tools/os88index.py`.
