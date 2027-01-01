# How Prism was built

[Delivery plan](plans/PRISM-PLAN.md) · [Prism in the specification](../SPEC.md#152-prism--a-gallery-of-moving-geometry-and-ray-tracing-appsprism-prismo88)

## A workbench for the XT

Wireframe (§78) already puts a spinning object in a desktop window.
Fractal (§40) keeps the last picture while a worker computes more of it.
Prism borrows both ideas. A scene describes geometry in logical pixels.
The viewer takes care of colour planes, the shape of a pixel on each
display, and which part of a finished picture to put back on the desktop.

The shared drawing calls let three collections grow independently while
keeping every demonstration available from a single floppy file. All
pictures are computed on the guest.
