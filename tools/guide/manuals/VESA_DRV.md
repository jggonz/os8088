# VESA display driver

`VESA.DRV` puts the desktop on a VGA card's high-resolution screen - up to
1024 by 768 pixels, in 256, 32,768 or 65,536 colours - when the card has a
VESA BIOS (VBE 1.2+) or a supported SVGA chipset (Tseng ET3000/ET4000/W32,
Paradise/WD90Cxx, Oak OTI-067/077, Trident TVGA/TGUI, ATI 18800/28800/Mach8/Mach32,
Video 7/Headland HT2xx, Cirrus GD54xx, S3 86C911-Vision968 or Realtek RTG31xx).
The desktop keeps its own sixteen colours at any size; a program such as PiXEL
can show a picture in the card's full colour.

The 360 KB system disk does not carry it: a VESA or SVGA card lives in a 286 or
better, which starts from a 720 KB, 1.2 MB or 1.44 MB disk or a hard disk.

Keep this hidden system file beside the other system files on the disk
you booted. Load it from the Control Panel's **Drivers** page by ticking
**VESA Display**. The driver loads at once, with no restart, and the
desktop stays on the screen it has; choose VESA on the **Display** page to
move to it. While the tick is set, every start moves the desktop to the
largest screen the card offers. An unsupported card refuses the driver and
the desktop stays as it was.

Choose a resolution and colour depth on the Control Panel's **Display** page:
pick any listed mode and click **Apply** (or **Test...**), or on the compact
panel click the **Vesa** row to cycle modes and click **Set Primary**.

The driver needs a computer with a 386 or better; it is not loaded on an
XT. Full-screen programs and games work as on the VGA and return to the
high-resolution desktop.
