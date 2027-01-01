# Building six Parlor games

[Plan](plans/PARLOR-PLAN.md) · [ImageGen prompts](parlor/prompts.md)

We started with a sheet of six mockups and a separate atlas of illustrations.
Four of the finished games use a scene as a landmark. The word game and
Checkers went through a second design pass using the supplied references.
The design sheet is a sketch. The live boards follow the rules in §154.

![Concepts, before implementation](parlor/design.png)

## From images to a window

Star Hop, Reef Line, Hangman and Mahjong have a 352 by 256 play surface.
Their illustrated titles are 192 by 132 sprites, each with four colour
planes, a monochrome image and a half-height CGA band. A turn leaves the
illustration alone. The blitter can walk overlapping window clips. When
a display declines the native blit the fallback unpacks one row at a time.
Live text uses the system face. The panel compares each line against its
previous value to avoid drawing unchanged glyphs.

The [Lexical](parlor/lexical-reference.png) and
[Checkers](parlor/checkers-reference.png) references asked for the extra
space for the board, move history and controls. Those two windows use
600 by 304 logical pixels. We packed portraits and small objects from
the supplied artwork alongside the game pieces. A 200-line screen halves
the vertical coordinates. The package contains its own pictures, including
the separate one-bit artwork, and opens without an art disk.

## The first renderer

Before either redesign we timed the opening S in the word-game prototype
on a 4.77 MHz MartyPC VGA XT. The first implementation used generated C
for its status comparisons and sprite dispatch. The handler took 192,470
cycles (40.33 ms). Replacing those loops with small 8086 routines brought
the same key to 163,112 cycles (34.18 ms). That saved 29,358 cycles or 15.3%.
The resulting 352 by 220 chart was pixel-identical.

The new text comparison skips unchanged prefixes and clears shortened
tails. The packed fallback uses a 16-entry table to expand four pixels.
We tested the 8086 routines against a reference in Unicorn using 500 random
scanlines and 1,058 string transitions including empty and full strings.

## Six boards

Each game had its own worktree and a host harness around the same C file
that runs on the 8088. We kept the layout, display selection, sound and
window callbacks in the common package. The rules and pictures travel in
the executable. Checkers needs the game disk for its save slot.

| Game | What to try | How a move is drawn |
|---|---|---|
| [Lexical](parlor/shots/lexical-vga.png) | Play PIXEL from H8 and cross the L with LOGIC. The scores are 28 and 16. | A queue holds changed squares and the tray tracks the last image in each slot. |
| [Checkers](parlor/shots/checkers-vga.png) | Press H to see the required jump. Enter plays it. | Compare 32 dark squares with the last set of stamped pieces. |
| [Star Hop](parlor/shots/starhop-vga.png) | Press M four times for six players. Tab and Enter mark the first legal moves. | A list of changed holes includes the old and new targets. Patterns distinguish the six teams on a monochrome screen. |
| [Reef Line](parlor/shots/reefline-vga.png) | In local play, drop 12234334464 for a diagonal. | Each timer step replaces the previous shell or pearl and stamps its next position. |
| [Hangman](parlor/shots/hangman-vga.png) | Type a masked word in Duel. A duplicate guess is free. | A miss adds one part of the puppet. The alphabet and answer remember which letters have changed. |
| [Mahjong](parlor/shots/mahjong-vga.png) | Press H to highlight a match, Enter to take it and U to put it back. | Removing a pair reveals the new faces and ledges in the two stacks. |

![A diagonal win in Reef Line on the VGA XT](parlor/shots/reefline.gif)

The animation uses 54 captures from the running VGA game. The test samples
every two display frames during later drops and holds each distinct picture
for 95 ms in the GIF. Playback is slowed down to show the path of a piece.
The guest uses a timer for motion. If a timer is unavailable the piece lands
immediately. The computer turns in Checkers and Star Hop have the same
fallback. Every game asks for short sound effects and can continue in silence.

### Two ends of the cable

The [host](parlor/shots/lexical-link-0.png) and
[joiner](parlor/shots/lexical-link-1.png) show the same position with
different racks. Each PC dealt the same bag from a shared seed. Shuffling
a rack uses separate randomness so it cannot change the bag. Each program
checks proposed moves locally. Only the committed move, exchange or pass
needs to travel. A turn number and acknowledgement make retransmission safe.

The two QEMU guests in `tests/lexical_link.py` use the serial bridge shared
with WireFleet. They found COM2 and COM1 automatically. We cut delivery
during PIXEL, restored the wire and injected the lost traffic again.
Both boards reached the same 28–16 score. A swap and two passes finished
the test. F9 on one machine and closing the window on the other released
both ports. We verified that the serial mice still worked.

### Two kings and a required jump

![Checkers on the VGA XT with both kings](parlor/shots/checkers-vga-kings.png)

We played eighteen steps, including consecutive captures, in local play,
then switched the opponent to the computer and pressed H. Red has a forced
jump from F8 to H6. Eight pieces remain on each side. F3 saved the game,
F2 reset it and F4 brought back the jump with twelve turns of undo history.

## Final measurements

On the redesigned Lexical board we timed P in PIXEL. Sampling the following
I with `flicker()` showed three changing frames and at most 37 transient
pixels before the screen settled. On the second Reef Line drop, `pace()`
saw 14 changing frames, the last at index 17 of 55.

These are single measurements on MartyPC's 4.77 MHz VGA XT. The interval
starts at the C keyboard callback and ends at its return. It includes game
logic and the synchronous redraw. Keyboard delivery, later animation frames,
computer turns and floppy access are outside that interval.

| Game | Input | Cycles | ms | Package bytes |
|---|---|---:|---:|---:|
| Lexical | P | 137,717 | 28.85 | 15,202 |
| Checkers | Tab | 159,467 | 33.41 | 16,364 |
| Star Hop | Tab | 112,308 | 23.53 | 17,117 |
| Reef Line | 1, begin drop | 106,143 | 22.24 | 20,102 |
| Hangman | S in SHERIFF | 114,079 | 23.90 | 19,698 |
| Mahjong | H | 231,885 | 48.59 | 17,646 |

## Repeating the checks

Run `make marty parlorhost parlordisk build/os8088-360.img`. Put the system
disk in A and `build/parlor360.img` in B. Open B and double-click any game.
The [on-disk guide](../apps/parlor/README.TXT) lists the controls.

```sh
python3 tests/parlor_play.py --bench --shots build/evidence
python3 tests/parlor_play.py --adapter cga --shots build/evidence
python3 tests/parlor_play.py --adapter herc --shots build/evidence
OS88_EMU=86box python3 tests/parlor_play.py --adapter ega --shots build/evidence
make small
python3 tests/parlor_play.py --small
```

The [screen gallery](parlor/shots/) shows the full desktop on each adapter.
MartyPC provided the VGA framebuffer and the native one-bit CGA and Hercules
screens. EGA used the XT machine in [86Box](86BOX.md). A second VGA pass
ran under QEMU. The 128 KB check used the small kernel with a CGA and both
360 KB disks. The tests check each package's instance slot after closing its
window. In scratch copies we changed the expected opening score from
28 to 29 and required the wrong serial port. Both failed at the
intended assertions.

### Integration checks

The rule harnesses in `tests/parlor/` also passed with Clang's address
and undefined behavior sanitizers. Regenerating the six sets of art in an
empty directory gave byte-identical picture data, tables and icons. We
read the six executables back from each size of FAT12 data disk and
compared them with the packages that passed the build.

We kept `OS88_BUILDNUM=477` across the final app and documentation
commits so the guest symbols continued to match the tested kernel.
No kernel source changed. The two soak rows ran with boot caches off.

```sh
export OS88_BUILDNUM=477 OS88_BOOTCACHE=0 OS88_MARTY_JOBS=2
make parlorhost parlordisk
python3 tools/os88test.py soak -k parlor -k lexicallink
make -j3
make test-full
make budget-check
```

The two game rows passed. The fast tier passed 59 checks and skipped
`pd360` because the optional PageDesk build was absent.
The full tier passed 82 rows and skipped the same optional row on its
first run. Its `hostwait` check asked for a reason for the fixed sampling
interval in the Reef Line GIF recorder. We annotated that line and
confirmed that the parsed Python program was unchanged. The failed row
passed on its own with `python3 tools/os88test.py full -k hostwait`.
All four kernel budgets passed. Physical hardware remains untested.
