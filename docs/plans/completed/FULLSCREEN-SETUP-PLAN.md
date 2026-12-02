# Fullscreen setup

The contract is §117.11. Record screenshots and observations in the existing
[installer diary](../../HOW-INSTALL-WAS-BUILT.md).

- [x] Boot either setup disk directly into INSTALL and keep setup-only startup off the destination.
- [x] Enter fullscreen before the first visible paint on Setup media and interactive desktop launches.
- [x] Navigate setup on CGA, Hercules, EGA, VGA and VESA using live geometry, graphical step cues and keyboard controls.
- [x] Review observed hardware, select drivers and see the outcome on the installed system.
- [x] Choose local media or available network sources and install optional software from The Wire.
- [x] Verify disposable-disk installation, actual guest screenshots, release packing and installer upkeep.
- [x] Build USB and El Torito CD installers for both editions, protect the running source drive, and create media through Imager.

The guest captures, tested modes and disk verification are in the
[installer diary](../../HOW-INSTALL-WAS-BUILT.md#dedicated-setup-floppies-2026-12-02).
The structural gates compare each Setup floppy with its ordinary system
disk. The `setupwizard` QEMU row exercises both media choices and verifies
the installed files, settings and boot. The `setupfixed` row installs from USB and CD, boots the result and forces a source-device write refusal.

## Appearance revision

- [x] Give headings and controls readable sizes appropriate to each screen.
- [x] Ship color artwork on color surfaces and retain the original contrast on monochrome screens.
- [x] Group choices with their help, align the page and navigation, and verify keyboard and mouse controls from CGA through VESA.

The [appearance measurements and guest captures](../../HOW-INSTALL-WAS-BUILT.md#type-color-and-spacing-on-the-installer-screens) cover all five adapters.
