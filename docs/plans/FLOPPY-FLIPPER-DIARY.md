# How Floppy Flipper was built - the diary

The running record behind [FLOPPY-FLIPPER-PLAN.md](FLOPPY-FLIPPER-PLAN.md):
what was asked for, what was decided and why, what was found, and what was
actually measured. Observations and intentions are kept apart. Nothing here
authorises publishing it anywhere.

## 2026-12-21 - the brief, the research and the first decisions

**Tested this day: nothing.** No code exists. Every number quoted came from
another game's documents or from arithmetic.

### What was asked for

A pinball game for the 4.77 MHz 8088 with vertically scrolling tables, a wheel
of animated props, a smooth 30 fps, an LED display built into the table that
shows scores and short low-resolution videos, about five tables starting with
Event Horizon, an attract screen, and a windowed settings and table-select
menu. Designed for VGA colour with CGA and Hercules as conversions, and for
multiple parts and segments from the start.

### What the research found

- **Bounce Bonanza already scrolls by CRTC start address** on CGA, Hercules
  and VGA, with no copy. A vertical-only table is a simpler case of it.
- **Its fast-ball fault was temporal aliasing.** The ball texture repeats
  every 8 pixels, so 4 or more pixels a frame has no readable direction. It
  was found four times and never cured, only hidden by slowing the ball or
  capping the displayed spin.
- **Its "wheel" is a deadline scheduler** for small animated rectangles, paid
  from measured idle time, with the background model always holding the pose
  that is drawn.
- **Its VGA arm is the trap the owner named:** CGA's four colours as the
  master, converted at load.
- **A ghost or second ball did not fit there:** a second composed box
  measured +15-17k clk on CGA.
- **The fullscreen contract hands the video hardware to the package**
  (SPEC.md 53.7), and four shipped games already scroll by start address, so
  no kernel change is needed.
- **Regulus Run's parts lessons were all learned by retrofit:** hand-kept
  segment sizes re-tuned four times, a module split through shared code and
  merged back, about 15KB of duplicated source from a rule that modules never
  call each other.
- **The Video Player's decoder is separable** from its fullscreen presentation.

### What the owner decided, and why

- **The camera targets an area and does not track the ball.** Bonanza showed
  that tracking moves in stuttery steps on the cards with coarse scroll steps.
- **VGA is 320x200 in 256 colours.** It shares CGA's pixel grid and leaves
  more spare video memory, and palette changes can animate props cheaply - the
  owner's comparison was the cycling backgrounds of console platform games.
- **Palette animation also carries "extra" ambient animation on VGA** -
  gradients flowing through a bumper, an animated arrow, table-wide star
  chasers - that the other cards may not afford. A palette change costs per
  colour changed, whatever the pixel count.
- **CGA is 320x200 in four colours, as a reduction.**
- **Refresh-rate ball only if it reliably leaves room.** The owner expects
  first estimates to be generous and noted that a pinball table has more
  moving parts, packed closer, than Bonanza's levels.
- **Both ball approaches get prototyped and priced.** A recognisable pattern
  such as a globe of Earth is wanted; arbitrary decals are not required.
- **The display is 64x32 dots, with very few clips per table.**
- **No multiball is expected;** locked and reserve balls are.
- **Tables are sidecar files.** Regulus needed one disk because its loads fell
  inside play; a pinball table loads between games.
- **Concept art and table planning come before a prototype,** because what a
  prototype settles is expensive to change afterwards.

### A find from the owner

Register R5 of the 6845 (vertical total adjust) can move the picture by single
scan lines, giving fine scrolling between the coarse start-address steps. It
applies to CGA as well as Hercules. MartyPC's source models the register on
both cards; it has not been run. It is planned as an option behind a probe.
