# InPort bus mouse

Use this driver for a Microsoft InPort bus mouse, which plugs into its own
card, or for the mouse SoftPC gives a PC on a Macintosh. In **Control Panel →
Drivers**, select **InPort Bus Mouse** and press **Load**. In the small Control
Panel, tick **InPort Mouse**. The mouse works at once. Close the Control Panel
to save the choice for the next boot.

There is no interrupt or port to set. The driver looks for the mouse at port
23Ch and finds its interrupt line by itself. If the page says the hardware is
not there, check that the card's interrupt jumper is on a line no other card
uses. Older bus mice without the InPort chip are not supported.

In SoftPC, turn on **Emulate PC Mouse** (Command-M) first. Until the driver is
loaded, move the pointer with the arrow keys and click with the space bar.

The driver shares its slot with **USB Mouse**, **PC1 Mouse** and **CGA Light
Pen**. Unload any of those before you load this one. The small kernel has no
loadable drivers.
