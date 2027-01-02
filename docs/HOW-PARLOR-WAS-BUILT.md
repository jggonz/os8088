# Building six Parlor games

[Plan](plans/PARLOR-PLAN.md) · [ImageGen prompts](parlor/prompts.md)

We started with a sheet of six mockups and a separate atlas of illustrations.
We redesigned five games using supplied references. Mahjong retains its
illustrated panel from the original atlas.
The design sheet is a sketch. The live boards follow the rules in §155.

![Concepts, before implementation](parlor/design.png)

## From images to a window

Mahjong has a 352 by 256 play surface. Its 192 by 132 title sprite has
four colour planes, a monochrome image and a half-height CGA band. A turn leaves the
illustration alone. The blitter can walk overlapping window clips. When
a display declines the native blit the fallback unpacks one row at a time.
Live text uses the system face. The panel compares each line against its
previous value to avoid drawing unchanged glyphs.

The larger boards in [Lexical](parlor/lexical-reference.png),
[Checkers](parlor/checkers-reference.png),
[Star Hop](parlor/starhop-reference.png), [Reef Line](parlor/reefline-reference.png)
and [Hangman](parlor/hangman-reference.png) each use
600 by 304 logical pixels. We packed portraits and small objects from
the supplied artwork alongside the game pieces. A 200-line screen halves
the vertical coordinates. The package contains its own pictures, including
the separate one-bit artwork, and opens without an art disk.

## The first renderer

Before the redesigns we timed the opening S in the word-game prototype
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
the executable. Checkers, Star Hop, Reef Line and solo Hangman use the
same single-sector disk routine with a separate file per game. Leave a
writable Parlor disk in the drive for F3 and F4.

| Game | What to try | How a move is drawn |
|---|---|---|
| [Lexical](parlor/shots/lexical-vga.png) | Play PIXEL from H8 and cross the L with LOGIC. The scores are 28 and 16. | A queue holds changed squares and the tray tracks the last image in each slot. |
| [Checkers](parlor/shots/checkers-vga.png) | Press H to see the required jump. Enter plays it. | Compare 32 dark squares with the last set of stamped pieces. |
| [Star Hop](parlor/shots/starhop-vga.png) | Press H for a jump and Enter to play it. U takes back a round against five opponents. | A list of changed holes includes the old and new targets. Patterns distinguish the six teams on a monochrome screen. |
| [Reef Line](parlor/shots/reefline-vga.png) | In local play, drop 12234334464 for a diagonal. | Each timer step replaces the previous shell or pearl and stamps its next position. |
| [Hangman](parlor/shots/hangman-vga.png) | Type a masked word in Duel. A duplicate guess is free. | A miss adds one part of the puppet. The alphabet and answer remember which letters have changed. |
| [Mahjong](parlor/shots/mahjong-vga.png) | Press H to highlight a match, Enter to take it and U to put it back. | Removing a pair reveals the new faces and ledges in the two stacks. |

![A diagonal win in Reef Line on the VGA XT](parlor/shots/reefline.gif)

The animation uses 58 captures from the running VGA game. The test samples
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

### Star Hop against five opponents

![Eleven rounds of Star Hop in MartyPC](parlor/shots/starhop.gif)

The [reference](parlor/starhop-reference.png) shows a red marble hopping
over aqua into the middle of the star. We reached the same jump by
playing eleven rounds against five opponents. The replay has one frame
per human turn, starting with the opening hint. The [last VGA frame](parlor/shots/starhop-vga.png)
and the replay end on the same pixels. Press Enter to play the jump.
H suggests a continuation and Enter without a target ends a chain.

The art converter samples the portrait, computer, wood and corner details.
There are four versions of each cell because a 14-pixel horizontal offset
can put its centre at four different positions inside a byte. Each version
restores its own wood. A changed hole takes one aligned 24 by 16 stamp.
The roster repeats the patterns on the one-bit marbles so players can
identify each team on [Hercules](parlor/shots/starhop-herc.png) and
[CGA](parlor/shots/starhop-cga.png). The title, controls and board all
fit the 200-line desktop.

The first Tab on the earlier board took 112,308 cycles (23.53 ms). The
larger board took 101,417 cycles (21.25 ms) for the same keyboard action.
Both are single samples. The positions and artwork differ. An ordinary
selection leaves the roster and static board alone.

The first CGA test caught the game clearing its busy flag at the start
of each computer move. The test could read it before all five replies
had landed. The revised game keeps it set across the whole computer round.
All four adapters and the small kernel then played the opening round,
saved, undid all six moves, reloaded the same marbles and switched to local
play. A host test also tries invalid holes, broken undo entries and bad
checksums. A failed load leaves the game intact.

### Reef Line on a seven-column board

![The third round against the computer](parlor/shots/reefline-vga.png)

The [design](parlor/reefline-reference.png) shows a tied match and the next
landing in column four. We played two complete rounds against the computer,
then twenty more drops to reach a legal position with that same score and
guide. The player inputs were `1362354`, `11377` and `1257345372`, pressing
Enter between rounds. In the local replay above, Undo takes back the winning
point and Hint finds the diagonal again. Loading a save reconstructs the
columns in scratch space, rejecting drops above a full column or after a win.

On the first pass the opening 1 took 246,308 cycles (51.61 ms). The final
build stamps the old heading and its empty arrow area together. A direct
drop in another column skips a new landing preview, and the side token
updates on the next timer tick. The first callback took 177,888 cycles
(37.27 ms), 27.8% fewer. Motion normally changes just the two adjacent holes.
Red has an open centre and gold a solid one in [mono](parlor/shots/reefline-herc.png).

### Hangman at sunset

![Guessing a word in Retro Tech](parlor/shots/hangman.gif)

The [reference](parlor/hangman-reference.png) provides the desert, portrait,
arrows and letter shapes. We split the sky behind the figure into its own
strip. A miss adds one part and a new round restores the strip. All 49
transitions between zero and six misses matched a full repaint in host
checks. The first four miss keys use the large keyboard artwork. Five and
six use a closer spacing to keep every miss visible.

Each letter costs 48 bytes for the tall and half-height one-bit masks.
A small 8086 routine tints one letter at a time into a reusable 176-byte
tile. This saves 3,328 bytes of stored colour planes. The full game fits
a 128 KB PC with the small kernel. Five solo rounds draw from 240 words
across 12 categories. The score includes a bonus for unused tries. A duel
masks the setter's input and never saves the secret.

To reproduce the illustration, `--showcase` stages a disposable disk with
a valid third-round save. The game loads it using F4, then the test enters
the letters by keyboard and mouse. The word is KEYBOARD, the score is
240 and I, N, S and T are the four misses. The normal disk contains no
prefilled save. The seven frames in the animation are settled guest screens.

In a second pass on QEMU VGA we saved the fifth miss, lost the word,
reloaded and solved it with one try left. The prompt still asked for a
solution after scoring. Both states hide the selection tile, so comparing
the tile alone missed the transition. The painter now compares the action
too. A regression test compares the prompt pixels before and after Enter.
It failed on the old build and passed after the fix. We played through
[round five](parlor/shots/hangman-vga-won.png) and restarted at zero.
We also [won three rounds](parlor/shots/reefline-vga-won.png) of Reef
Line, saved the final board, restored it and undid the winning disk.

## Final measurements

On the redesigned Lexical board we timed P in PIXEL. Sampling the following
I with `flicker()` showed three changing frames and at most 37 transient
pixels before the screen settled. On the second Reef Line drop, `pace()`
saw 16 changing frames, the last at index 19 of 55.

These are single measurements on MartyPC's 4.77 MHz VGA XT. The interval
starts at the C keyboard callback and ends at its return. It includes game
logic and the synchronous redraw. Keyboard delivery, later animation frames,
computer turns and floppy access are outside that interval.

| Game | Input | Cycles | ms | Package bytes |
|---|---|---:|---:|---:|
| Lexical | P | 137,717 | 28.85 | 15,202 |
| Checkers | Tab | 159,467 | 33.41 | 16,364 |
| Star Hop | Tab | 101,417 | 21.25 | 19,574 |
| Reef Line | 1, begin drop | 177,888 | 37.27 | 16,625 |
| Hangman | K in KEYBOARD | 144,582 | 30.29 | 29,419 |
| Mahjong | H | 231,885 | 48.59 | 17,646 |

## Repeating the checks

Run `make marty parlorhost parlordisk build/os8088-360.img`. Put the system
disk in A and `build/parlor360.img` in B. Open B and double-click any game.
The [on-disk guide](../apps/parlor/README.TXT) lists the controls.

```sh
python3 tests/parlor_play.py --bench --shots build/evidence
python3 tests/parlor_play.py --bench --showcase --shots build/evidence starhop reefline hangman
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
The full suite passed 83 rows with the same optional skip. All four
kernel budgets passed. Physical hardware remains untested.

A clean compile after integrating InPort support reproduced all six compressed
packages byte for byte. We also used a temporary host harness to send
150,000 mixed inputs across all six Star Hop modes. It checked that
every team retained ten marbles. Across 9,359 save and reload pairs,
the board, active player and history length were unchanged.
