# Building six Parlor games

[Plan](plans/PARLOR-PLAN.md) · [ImageGen prompts](parlor/prompts.md)

We started with a sheet of six mockups and a separate atlas of illustrations.
The right panel gives each game a recognizable landmark. Separating the
landmark from the board lets a turn leave the expensive picture alone.
The design sheet is a sketch. The live boards follow the rules in §153.

![Concepts, before implementation](parlor/design.png)

## From images to a window

The desktop probe opened a 546 by 275 window on a MartyPC VGA XT.
The scene and title travel together as a 192 by 132 sprite. The host
build stores four planes, a monochrome image and a half-height CGA band.
Each image carries its own stride and plane size. The blitter can walk
overlapping window clips. A refusal expands one scanline at a time for
the packed blitter. Live text uses the kernel face. The panel remembers
the previous five lines so an unchanged instruction costs no glyphs.

The six programs share source through inclusion. The C entry points
and private graphics code travel in each package, so a single game can
be copied away from the disk. The live payload lists them under PARLOR.
The data disk has no boot sector of its own to exercise in the system
canary or loader run tests.

## First XT measurement

The one early design measurement was a single S from the opening rack
in LexiBay on MartyPC's 4.77 MHz VGA XT. Breakpoints at the shipping C
keyboard callback and its near return measured 192,470 cycles (40.33 ms).
That includes validation, the chart and tray updates, and the status lines.
The old renderer walked the status strings in generated C and rebuilt
several arguments for each sprite.

We replaced that loop and the blitter dispatch with small 8086 routines.
They skip unchanged prefixes, erase shortened tails and keep the packed
fallback outside the normal path. Unaligned and non-planar output expands
four pixels with a 16-entry table. Running the assembled routines in
Unicorn against a reference verified 500 random scanlines and 1,058
string transitions including empty and full-length strings.
