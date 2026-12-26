# The mice's holes and their post

**The clock-case pillar is in the table** (2026-12-24, with the box and the rail: `../box/BOXES.md`). This is the record of
how it was chosen, and "today" in it is the table before. Open `choose.html`.
`out/options.png` is every option on real 320 x 200 screens at the tube's shape, `out/empty-holes.png` the
empty holes before and after in all five looks, `out/cards-cga.png` and `out/cards-herc.png` the small cards
(left to right: as it is, mended, step, pillar, beam, pigeon-holes, housing; top: nobody home).

## What was wrong

- **The "mouse feet" are a tail.** `escapement.py`'s `mice` paints a pink tail into the floor under each hole, on
  purpose ("always there: his, or somebody's inside"). At this size it breaks up into eight or nine separate
  pink and gold pixels. It was never the palette. The CGA and the Hercules have it too, in the mouse's `in` pose.
- **The black square is what the mouse is drawn on.** A mouse is five colours being written, so each of its pixels has
  to be a colour already when he is away. All of them were made black, in the hole and out on the floor alike.

## The mending, the same in every option

A mouse is cut where the wood ends. Behind that line he is in the hole: one colour, black when he is gone. In front of
it he stands on a shelf of ONE flat colour, and his fur, shade, pink and whiskers are that colour when he is gone.

| | before | now |
|---|---|---|
| palette entries for three mice | 15 common | **15 common** |
| his picture | | the same, two pixels further out, so that his whole ear is past the wood |
| his outline inside the hole | grey | the hole's own dark, and what is inside is a shade darker |
| his leap | white, with 23 cream sparks | white, no sparks: that was the entry the hole needed |
| a step coming and going | none | a fifth pose, `stir`: only a dim shape in the hole. The engine may leave it out |

The eye is the shelf showing through, so a shelf has to be dark.

**The proof** (`sheet.py` prints it): each option is built twice, with its mice and with none ever painted, and the two
pictures compared in RGB over the whole table.

| | pixels that differ |
|---|---|
| mice away, each of the five looks, each of the six builds | **0** |
| `stir`, `look`, `sniff`, `leap`, and a mix of them: outside the mice's own 636 pixels | **0** |
| the rest of the table against today's: the plate outside x 143 to 183, y 150 to 245, and every other run in every look | **0** |

So nothing is left over, and there is no list of what remains.

## The options

All of them keep the walls and the holes where they are, cost no entry, and make the plate about 0.2 to 0.3KB smaller
(zlib-9). The shelf also takes the edge of the pendulum's pit round it, where the pit used to run under the mice.

| option | what it is | how far it goes | for and against |
|---|---|---|---|
| Mended only | the same strip of wood; slate runs on in front of it | least | clean, but the post is still a strip |
| **Clock-case pillar** | a turned oak pillar, a brass ring between each hole and the next, a brass cap and foot, the slate screwed down | modest | reads as a thing that stands there, and its brass is the pendulum's and the rail's. The rail covers most of the foot |
| The tower's beam | the end of one of the tower's timbers, strapped to the floor with iron, running on under the rail | modest | tied to the floor best of all; the straps are nearly the floor's colour, so it is quiet, and in the far looks a little lost |
| Skirting and step | a moulded skirting between two blocks, an oak tread in front | further | the mice stand out best on its warm brown; it is a box again, though a small one |
| The wheels' housing | riveted iron casing, brass-lipped ports | further | goes with the cup's iron rim beside it; the coldest |
| Pigeon-holes | three pigeon-holes let into the floor, a card in a holder over each | furthest | the funniest; the cards are small bright things that mean nothing in play |

**My pick: the clock-case pillar. Runner-up: the tower's beam.**

At midnight every one of them nearly goes out, as the post does today: only what is brass keeps an edge.

## The small cards

The tail goes from the `in` pose and the two loose green lines round each hole go with it. Every option is drawn in
`ecards.py`'s manner and keeps the mouse a stamp, 152 to 176 by 164 to 185, one picture at three places, so each repeats
every 22 lines; the four poses and their sizes stay. These are crops, not packed plates: no bytes were measured.

## Putting one in

1. VGA: `mice.py`'s painter for the option in place of `mice` in `escapement.py` (it stands in for it here already).
2. Cards: `micecards.py`'s board and stamp in place of `board` and `mouse` in `ecards.py`, then `ecards.py` and `eprops.py` again.
3. `stir` for about 0.15 s either side, if the engine wants it.

To make all this again: `mice.py SCRATCH`, `micecards.py SCRATCH`, `sheet.py SCRATCH`.
