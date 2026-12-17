# WIN16 / WordPerfect round: screenshots of our own fixtures

Only our own test programs are shown (WPCTL.EXE, tests/win16/wpctl.c; WPMBOX.EXE,
tests/win16/wpmbox.c). Real-mode WIN16 (build/win16.o88), 1.44 MB system disk, program
run from B:. Each PNG is cropped to the program's window and zoomed 2x
(nearest neighbour). "AFTER" is feat 03f19f826.

| File | Adapter | Emulator | Commit | Shows |
|---|---|---|---|---|
| wpctl-vga.png | VGA 640x480 | QEMU (kernel `VIDEO` auto) | 03f19f826 | AFTER: one scroll bar per list box; the selected edit text is inverted (the edit draws in the System font, so the dialog fonts' `*` fix does not show here) |
| wpctl-ega.png | EGA 640x350 | QEMU, `make BUILD=build-ega VIDEO=ega` kernel | 03f19f826 | AFTER, same |
| wpctl-cga.png | CGA 640x200 mono | QEMU, `VIDEO=cga` kernel (dump 640x400 line-doubled, every second row dropped) | 03f19f826 | AFTER, same. The 292-row window is taller than the 200-row screen, so its lower part (the clipped document child) is off screen |
| wpctl-herc.png | Hercules 720x348 | QEMU, `VIDEO=herc HERCSEG=0x7000` kernel, framebuffer read from guest RAM | 03f19f826 | AFTER, same (software renderer only; QEMU has no Hercules card) |
| wpctl-vga-before.png | VGA 640x480 | QEMU | e4e879925 (wpctl.c and its Makefile name copied in; it predates the fixture) | BEFORE: a second, non-client scroll bar beside each list box's own |
| wpmbox-vga.png | VGA | QEMU | 03f19f826 | AFTER: the system-modal Error box in front, text wrapped to its measured width, OK button |
| wpmbox-cga.png | CGA | QEMU, `VIDEO=cga` kernel | 03f19f826 | AFTER, same |
