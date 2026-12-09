# ESS sound change: screenshots

Captured from actual MartyPC guests on 2026-11-13, cropped to the window and
scaled 2× with nearest-neighbor sampling. None is a host-rendered mockup.

| adapter | machine | captures |
|---|---|---|
| VGA | `os8088_xt_vga` | `vga-before.png`, `vga-after.png`: Control Panel → Drivers |
| CGA | `os8088_5150_sb_gla` | `cga-before.png`, `cga-after.png`: Control Panel → Drivers |
| Hercules | `os8088_5150_herc_sb_gla` | `herc-before.png`, `herc-after.png`: Control Panel → Drivers |

The before captures use the original main checkout's build and the after
captures this branch's build. The Sound playing-memory estimate changes
26.5KB → 27KB to include the larger transient driver image. These pictures
show the accounting change; they do not establish ESS playback.

`vga-dma3.png`, `cga-dma3.png` and `herc-dma3.png` show Sound Debug's
selected-channel report. The `snddiag*` tests first finish their real
ten-second **DMA-1** tone, then inject **3 into the guest driver's reported
DMA byte**, ask the real program to refresh, and take the screenshot.
The card remains the emulator's Sound Blaster, **not an ESS**. Those pictures
prove the text can show DMA 3 / `D3`; they do not prove audio on DMA 3.

Their machines are `os8088_xt_vga_sb`, `os8088_5150_sb_gla`, and
`os8088_5150_herc_sb_720_gla`, respectively. The tests then inject a refused
route, check `DMA none` and no BLASTER line, and restore the original byte.
See [the research](../ESS-SOUND.md) and SPEC.md §34.5.8 / §127.3.

`vga-refused.png`, `cga-refused.png` and `herc-refused.png` are the same
three machines after the review's fix: the real tone finished, then **FFh
(refused)** injected into the reported DMA byte. The DSP row reads
`DMA none`, there is no BLASTER line, and the verdict names the DMA route
rather than an IRQ. The card is still the emulator's Sound Blaster, so the
ESS identity row reads `no ESS id`; a real refusal happens only after that
row has identified an ES1868/ES1869.

## Mixer's Aux B row (2026-12-09)

`mixer-auxb-before.png` and `mixer-auxb-after.png` are 86Box's **ESS
ES1868** (`vm/pentium-ess`, OTI-067 VGA), main's build and this branch's,
cropped to Mixer and scaled 2×. Before, the list stops at Treble and the
card offers mask 3Fh. After, it has ten rows and **Aux B** (mixer 3Ah) is
live: mask 023Fh, kind still 2. The same run read `mpu_base` after the
System menu's Restart, an `int 19h` that leaves the MPU-401 in UART mode:
main's driver found **no MPU** (0), and this branch's found **330h**.

`mixer-{cga,herc,vga}-{before,after}.png` are the `mixercga`, `mixerherc`
and `mixervga` rows' own MartyPC captures (`os8088_5150_sb_gla`,
`os8088_5150_herc_sb_gla`, `os8088_xt_vga_sb`), unscaled. MartyPC's card is
a Sound Blaster 2.0 with the CT1335 bank, so Aux B is greyed there. The
pictures show the ten rows at the new 12-pixel pitch fitting each adapter,
the 200-line CGA included.
