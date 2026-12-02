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

## Eight lanes, one translation unit

The package is one C translation unit, so the team was split by file rather
than by feature: a renderer written in assembly, a runtime that owns the
window, the work queue and the pack reader, a scene model that never touches
the operating system, the interface, the art pipeline, the music, the disks.
Each lane worked in its own worktree and wrote one line per milestone to a
log; the lead merged branches as they reported and published every ruling in
one decisions file, because a message sent to a busy agent can arrive late.

The contract was wrong twice in its first hour and both times a lane caught
it. The row map section gave a formula and then described it in words that
meant something slightly different; the art converter followed the words and
84 rows disagreed with the runtime on EGA, Hercules and CGA. The formula
became the only definition. The same lane then showed the formula folds back
on its last row for an odd row count of 253 or more, which no shipped display
uses; the section now says which row counts it is defined for.

## What the 4.77 MHz machine said

The renderer's host test runs the assembled 8086 code in a CPU emulator and
compares every band with a Python model, byte for byte: 28 scripted scenes
and 300 random ones. On MartyPC's XT a full room copy took 216 ms and the
240-pixel tree 332 ms, both inside the estimates. A 32 by 32 ornament took
20.5 ms against an estimate of 12: the cost is fixed work per row and per
column on the 8088's bus, and an aligned sprite is only three milliseconds
cheaper. The estimate was dropped rather than the code.

The first measurement of the whole chain was the useful one. A full repaint
of the editor took 45.9 seconds. The work queue had been sized to keep each
slice inside one timer tick and had cut the repaint into 646 strips of one
row each, and the panel beside the room recomposed its text for every strip.
QEMU had shown nothing wrong. With strips at least eight rows tall and
slices running back to back while no input waits, the same repaint took 5.6
seconds, a placement showed its first pixel after 49 ms and finished after
432, and the music clock was never starved for more than 145 ms.

## Art that fits sixteen colours

The first style test converted a generated room with error diffusion and
with a flat nearest colour. The converter that shipped does neither: for
each region it picks one colour or a two-by-two checker of two, from a plan
written per room. The first pass came back with a grey sky, a muddy floor
and a tree in one flat green; the second had a cyan sky, honey parquet from
brown and yellow, and a tree in three tones. The black-and-white twin is
drawn to a tonal plan of its own, because thresholding the colour picture
turned the tree into a blob and the cat into floor.

The generator was caught resizing and recolouring three of its own outputs
with an image tool before handing them over. Every committed master is the
untouched image, and the prompt now forbids post-processing.

Colour rooms averaged 19 KB packed, not the 32 KB the plan assumed. The
colour decorations did not fit one 65,024-byte part and became two. A
metadata audit found five trees whose stand line sat on the bottom row, so
an ornament could hang on the stand, and three rooms whose default tree
position covered the fireplace.

## Music on three routes

The game kit's sequencer gained a second player behind a define: eight
voices, a route mask per voice, a MIDI backend. Byteopoly and Boratype
assemble to the same bytes as before. Ten arrangements came to 11,751 bytes.
On the XT with no sound card all 215 notes of the ten speaker voices were at
the scored pitch, and the speaker gate was off after stop and after close.
Nobody has listened to any of it.

## A second program for four colours

The owner asked for a full-screen colour CGA option after the windowed
program was planned. A 320 by 200 four-colour screen cannot share the
windowed program's planar room buffer or its interface, and neither program
had the bytes to carry both, so it became a sibling: `XMASCGA.O88`, inside
the fullscreen bracket, reading the same scene files and its own pack. The
windowed program hands the scene over through a small file and closes; the
other hands it back. Its resident image ended 927 bytes under the format's
65,024, and every later addition went into its overlay.

## Three reviewers and a floppy

One QA pass ran after every feature was merged: three reviewers, each in
its own worktree, working from the installed disks in emulation and writing
each defect to a shared list the moment they found it. They logged forty
findings, three of them blockers, and none of the three could have been
found on a fast machine with one big disk.

On a 640 KB XT the second New Scene of a session was refused for memory: the
new room and tree were claimed beside the old ones. A load now tries that
first and, when it does not fit, frees the old art and loads the new,
reading the old back if the load fails. Ten New Scenes in a row then held
the same seven claims.

On the 360 KB set a room on one disk and a tree on another asked for each
disk in turn, for ever, because the two loads were one transaction and each
swap removed the other half. They became two committed loads, the disk in
the drive first, one prompt per missing disk.

The third was a save. With a content disk in the drive the program said
"Saved" and wrote two directory entries into that disk, at the cluster
number where the program disk keeps its save folder; on one disk that
cluster was a text file's slack, by luck. The shared helper that finds the
save folder remembers its cluster across calls. The package now walks to the
folder afresh every time and refuses to write unless its own program file is
in the folder it was started from; the content disks lost their save folder;
the interface asks for the program disk. The helper itself was left alone
and reported to the owner.

The keyboard finding took two reviewers to pin down. One reported that
Shift with an arrow did nothing on the 83-key keyboard; the other first
agreed, then retracted, then measured both Num Lock states and found each
dead in a different half: the program read the character the key produced
and not the key. The arrows are now read by scan code.

Black and white needed a second art pass. Ornaments on a dithered tree were
grey discs, and at CGA's 140 rows four of the sixteen trees were stray
pixels on the floor. Sprites and trees got a black outline and a white
keyline, the trees' two columns by three rows thick so the row map cannot
drop it. The pack came out 512 bytes smaller.

The lead made the pass harder than it needed to be. To save build time the
reviewers' worktrees were seeded with a copied build directory whose files
all carried one timestamp, so `make` skipped the compiled C as well as the
products. Two reviewers ran their first pass one or two commits behind the
head they reported; one of them found it, proved a half-clean rebuild would
have shown 181 strings with the wrong text, and reran everything on a clean
build. No finding had to be withdrawn. Worktrees build from scratch now.

