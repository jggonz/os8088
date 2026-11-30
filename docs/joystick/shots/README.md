# Joystick screenshots

Taken on the glass by the lead on 2026-11-24 and 2026-11-30. The Control Panel
shots are of the merged head after the fix round (`33a135e38` plus the Q7 icon
fix). The game shots are from the QA run on `0f47cadff`; since then the
games changed only in WireBall's read timing (Q3), which draws nothing different.

| file | adapter / machine | what it shows |
|---|---|---|
| `vgaxt-wide-stick.png` | VGA on an XT, MartyPC `os8088_xt_vga_joy`, booting `os8088-720.img` | **the final head** (after main's #415 and size pass 22): the WIDE page with a real stick - right 60 %, down 40 %, button 1 - X +73, Y +47 uncalibrated, 2.1 ms a read; the list row's icon is the deduplicated sheet's slot 26 |
| `vga-wide-640x480.png` | VGA 640x480, QEMU (no game port) | the wide page, its own header line (Q4), "Not connected" |
| `vga-wide-flightstick.png` | same | the Flight stick type: throttle and rudder bars on stick B's side |
| `vga-wide-drivers-row.png` | same | JOYSTICK.DRV on the Drivers page, Input tab, with its own icon (Q7) |
| `vesa-wide-1024x768.png` | VESA 1024x768x8, QEMU | the wide page on the VBE desktop |
| `ega-compact.png` | EGA 640x350, QEMU (`VIDEO=ega`) | the compact page, no stick |
| `herc-compact.png` | Hercules 720x348, MartyPC `os8088_5150_herc_gla` | the compact page, no stick |
| `cga-compact-stick.png` | CGA 640x200, MartyPC `os8088_5150_cga_gla_joy` | a stick moved with button 1 held |
| `vgaxt-compact-stick.png` | VGA on an XT, MartyPC `os8088_xt_vga_joy` | the colour compact face: blue dot, green lamp |
| `cga-calibration-steps.png` | CGA, MartyPC | the three calibration steps, then right, upper left and the settings (pre-fix head) |
| `cga-uncalibrated-and-calibrated.png` | CGA, MartyPC | top: uncalibrated right/left/up/down (Q1: -127..+124); bottom: calibrated, with right and the diagonal reading +125 whatever Y does (Q5) |
| `wireball-stick.png` | CGA, MartyPC | WireBall's paddle following Y |
| `arkanoid-stick.png` | CGA, MartyPC | the Vaus following X; button 1 serves |
| `1942-stick.png` | CGA, MartyPC, `1942-360.img` | the plane moving and firing on the stick |
| `arcade-pacman-stick.png` | VGA XT, MartyPC, `arcade360.img` (fetched ROMs, never committed) | Pac-Man turned to run right by the stick |
