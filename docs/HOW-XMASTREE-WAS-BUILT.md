# How Christmas Tree Decorator was built

A diary kept while the work happened. Observations are things that were
measured or seen; intentions are marked as such. The contract is
[XMASTREE-SPEC](XMASTREE-SPEC.md), the story list is
[the plan](plans/XMASTREE-PLAN.md), and what passed is in
[the evidence file](xmastree/EVIDENCE.md).

## The brief

The owner supplied a build prompt and seven VGA concept boards on
2026-12-01: two pages of sixteen trees, two pages of sixteen city rooms, a
bare room, and the same room fully decorated. The request was a whole-room
decorating game, written in C, built by a team of agents with one lead, and
carried through to floppy images. Work began from main `3e8378e86` in a
separate worktree; the owner's checkout was left alone.

## Reading before designing

Four scouts read the checkout in parallel, one each for the C toolchain and
package anatomy, rendering and the art pipeline, audio, and build and
distribution. [The discovery note](xmastree/DISCOVERY.md) is the short form.
The facts that shaped everything after:

- One translation unit, 65,024 bytes of resident image and bss, one overlay
  segment, a 512-byte UI stack, eight heap claims.
- A fixed 16-colour palette in a window, so fire, snow and twinkling lights
  are redraws and room art has to be drawn for those sixteen colours.
- The existing sprite call walks pixels one at a time; a room with a tree
  and a hundred ornaments needed a new pre-masked sprite format.
- A full repaint stops the music unless the sequencer is serviced between
  strips. Boratype had measured about seven seconds of silence.
- A file cannot span two floppies and nothing checks which disk is in the
  drive, so the rooms and trees became separate pack files with their own
  headers and checksums.

## Decisions taken in the first hour

The room is 448 by 336 logical pixels on every adapter. Displays with tall
pixels show fewer rows of it, chosen so that each display row keeps the
parity of its source row: a checkerboard dither stays a checkerboard on EGA,
Hercules and CGA, and the art exists once in colour and once in black and
white.

The owner added three things while the scouts were still reading: speaker
music for machines with no sound card, MIDI arrangements as the source of
the music, and AdLib-compatible FM as the automatic choice on any sound card.
A fourth followed: a full-screen four-colour CGA mode.

## A first picture

The first generated room came back from the image tool in about a minute.
Converted naively to the sixteen colours with error diffusion it was noisy
and three times the size on disk of a flat conversion. The converter was
written to choose, per region, one colour or a checkerboard of two.

The package skeleton opened its window on QEMU's VGA forty minutes after
the scouts reported: 13,336 bytes resident, a 16,525-byte package file,
21 clusters of a 360 KB floppy.
