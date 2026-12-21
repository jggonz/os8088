# PC1 and Amstrad mouse driver

`PC1MOUSE.DRV` adds support for the built-in mouse on an Olivetti Prodest PC1, and for the mouse port on an Amstrad PC1512 or PC1640. It uses the normal os8088 pointer and clicks.

## Using the mouse

Boot from any os8088 system disk: every one carries this driver. Open the **Control Panel**, choose **Drivers**, and tick **PC1 Mouse**. Close the Control Panel to save the choice for the next boot. Until the driver is on, the arrow keys move the pointer.

The driver checks which computer it is on, so the same tick works on all three machines. It shares the mouse-driver slot with **USB Mouse**, so only one of those drivers can be loaded at a time. Leave **USB Mouse** unticked.

On an Olivetti PC1, the PC1 keeps sending its mouse buttons as special keys until you restart. If you untick the driver, or run a DOS program, a click may arrive as a key press until the next restart.

On an Amstrad, a joystick plugged into the keyboard keeps working as arrow keys while the mouse driver is on. In a DOS program the Amstrad's own ROM handles the mouse buttons, as it does without os8088.

The driver is optional on other computers. If neither machine is detected, it stays unloaded and the other available mouse continues to work.
