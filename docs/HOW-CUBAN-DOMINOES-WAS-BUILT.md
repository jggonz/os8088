# How Cuban Dominoes was built

The contract is SPEC.md §153, the stories are in
[the plan](plans/CUBAN-DOMINOES-PLAN.md), the code is `apps/domino/`.

## The brief

A mockup, *La Esquina*: a Havana street over a green felt table, a winding line
of dominoes, three racks, a hand, a score plate. With it came four requests: more
room for the board, a black-and-white layout and pictures on CGA and Hercules, double
nine, and two players on a null modem.

![VGA](domino/shots/table-vga.png)

## Room for the board

The mockup gives the street about half the screen. Here it has 104 of 480 rows, and the
racks stand on the street's pavement, so the felt between the table's edge and the hand is
all for the line.

Every tile half is a 24-pixel cell on a fixed track of four rows. That makes each half
three bytes wide and byte-aligned. A tile that crosses a corner turns by itself because it
owns two consecutive cells. Over 19,289 simulated hands the longest line was 37 tiles,
which the track always holds. When one end reaches the track's end, the line is laid again, centred.

## Pictures

`codex` generated six sheets from the mockup: street, title and props, once in colour
and once as black-and-white ink drawings. The exact prompts are
[PROMPT-COLOR.md](../apps/domino/art/PROMPT-COLOR.md) and
[PROMPT-MONO.md](../apps/domino/art/PROMPT-MONO.md), beside the originals.
`tools/os88domino.py convert` fits them to each card, and the results are committed.

- VGA has 16 colours of its choice. A plain palette search lost the teal house and the pink car to
  greens and greys, so those colours, the sky and the sign's red have reserved slots.
- EGA chooses 16 of 64, so the felt is greener and the table's edge darker.
- Hercules and CGA use the ink drawings, never a dithered copy of the colour ones.

Tiles, pips, arrows and racks are not pictures. The build draws them as shapes for each card's
pixel shape, so a pip stays round on CGA's tall pixels.

| EGA | Hercules | CGA |
|---|---|---|
| ![](domino/shots/table-ega.png) | ![](domino/shots/table-herc.png) | ![](domino/shots/table-cga.png) |

## Speed on an XT

Measured on MartyPC, 4.77 MHz 8088, in milliseconds:

| | VGA | CGA |
|---|---|---|
| The whole table | 924 | 230 |
| Move the selection | 81 | 17 |
| Play a tile, with its flight | 366 | 287 |
| The help page | 427 | 230 |
| The title, from the floppy (before it faded in) | 6945 | 766 |

- **Text.** The first version wrote each letter to all four planes. Now the planes where
  ink and paper agree are filled once, and only the others take letters.
- **The title.** Esc used to go back to it, seven seconds each time on VGA. Esc now opens the same menu in
  a box over the table.
- **The letters.** The first font had a dotted zero that read as an eight. It was replaced.

## Two computers

Both machines run the same match from one seed, computer players included, so only the two
people's plays cross the cable. Each side repeats its last play until the other's count
has passed it. `hosttest/t_link.c` plays 60 matches over a wire that loses up to 40% of the
frames, doubles and delays others, and is unplugged for a fifth of the time. The tables
agreed at all 10,668 counts. `tests/domino_link.py` then does it with two guests, with bytes
damaged on the way.

Writing that test showed one bug. A machine that had been told of a new match, but had not yet dealt it,
reported its old table under the new match's number.

## A window with pictures, and friends at one computer

The first window was three little dominoes, a Play button and a Cable menu somebody
had to find. The second asks the one question that matters, *who is playing?*, with three pictures.
The panel below belongs to the answer: whose chair is whose, or how to join two
computers, with the step you are at marked and the cable drawn whole once the other machine is heard.

| VGA | CGA |
|---|---|
| ![](domino/shots/window-here-vga.png) | ![](domino/shots/window-here-cga.png) |

The prompts are in [PROMPT-WINDOW.md](../apps/domino/art/PROMPT-WINDOW.md). On a 4.77 MHz VGA XT the
window paints in 288 ms and changes card in 148 to 183 ms.

Dominoes at one screen has a problem cards on a real table do not: everybody sees your
hand. So every play turns the tiles face down, and the next person's stay down until they
ask. The line stays in view, and only names, racks and hand change, 562 ms on VGA and 207 ms on CGA.

The first test for this passed with the tiles deliberately left face up. It
now wants to see them go down after every play, and looks for ivory on the screen.

## The title fades in

The title took 6.9 s off the floppy with nothing to do but wait. Now the menu comes first and the
picture is filed as eight interlaced passes, one read between two looks at the keyboard. The
first lines show about 1.4 s after the menu and the picture is whole after 9.7 s: a little longer, because
each pass is a seek, but nobody has to wait for it. Four passes were a second quicker
and left keys unanswered for two. A press of the mouse button during a read is lost, so
the reads hold off for three seconds whenever the mouse moves.

![The title fading in](domino/title-fade.gif)

## Not done

- No real hardware, and no real EGA card: EGA was checked on a VGA under a kernel that takes it for an EGA.
- kern_mega plays the match and the shared table under Bochs, which faults where a real 386 would.
  Its cable match ran under QEMU only, which does not. The game itself needed no change there.
- Sound is the PC speaker.
