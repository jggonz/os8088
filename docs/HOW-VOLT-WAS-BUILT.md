# How Volt Rally was built

The 5150 sets the cost of moving the camera. A fixed circuit lets us draw
the scenery once and save the pixels under four small cars. WireBall's FSX
bracket and per-page damage tracking provided the starting point.

CGA's 640-pixel mode gives each pixel one bit. We split the XT editions
so the player can choose between four inks and fine outlines. Hercules
gets its own wireframe art. The 286 edition keeps the same racing rules
and uses a packed VGA framebuffer through the kernel's video selector.
