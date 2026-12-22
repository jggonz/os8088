# PC1 and Amstrad mouse driver

`PC1MOUSE.DRV` lets you use the mouse of an Olivetti Prodest PC1, or of an Amstrad PC1512 or PC1640. These computers have a mouse port of their own built in. It is not a serial port, so the ordinary mouse driver cannot read it.

## Turning it on

Boot from any os8088 system disk except the one for 128KB machines, which loads no drivers. Open the **Control Panel**, choose **Drivers**, scroll the list down to **PC1 Mouse** and tick it. Close the Control Panel to load it at every start. Until the driver is on, the arrow keys move the pointer.

The driver checks which computer it is on, so the same tick works on all three machines. It and the USB mouse driver cannot both be on. Leave **USB Mouse** unticked.

## Without the hardware

On any other machine the row says **No hardware found** and nothing changes.

## Good to know

- On an Olivetti PC1, once the driver has been unticked, or set aside for a DOS session or a hibernation, a mouse click reaches the BIOS as a key press until you restart the machine.
- On an Amstrad, a joystick plugged into the keyboard keeps working as arrow keys while the mouse driver is on. In a DOS program the Amstrad's own ROM handles the mouse buttons, as it does without os8088.
- The Olivetti part was written by hufon, from Simone Riminucci's DOS driver.
