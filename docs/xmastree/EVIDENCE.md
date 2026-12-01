# Christmas Tree Decorator: evidence

What was actually built, booted, measured and seen, per story of
[the plan](../plans/XMASTREE-PLAN.md). A row here names the instrument and
the build it ran on. Nothing is listed before it happened.

## Gate A

| what | instrument | result |
|---|---|---|
| baseline `make` at main `3e8378e86` | host | green |
| skeleton package builds and passes the fast tier | host, `make` | 59 passed, 0 failed, 1 skipped |
| skeleton window, Help > About, fullscreen and back, Quit | QEMU VGA, one look | seen; screenshots kept outside the repository until the acceptance pass |

## Gate B: the vertical slice

Instrument: MartyPC, the 4.77 MHz VGA XT profile, 1.44 MB drives, real art
from the packs, music on the PC speaker. Build: the runtime lane's branch at
`b1cda87fa`, with its temporary panel in place of the interface.

| what | result | target |
|---|---|---|
| first visible feedback for a placement | 49 ms | about 100 ms: met |
| placement fully repainted | 432 ms | none set |
| full window repaint | 5.61 s (panel 2.50 s, waits 1.35 s) | 3 s: missed |
| longest work slice | 125-143 ms | about one tick, 55 ms: missed |
| longest gap between music ticks in a repaint | 145 ms | none set |
| room change | 2.5 s to the first slice, 4.4 s drained | none set |
| app-owned heap in the editor | 303.5 KB in 7 claims | 400 KB: met |
| resident image + bss | 56,331 B | 60,000 B: met |

Before the strip fix the same repaint took 45.9 s in 646 one-row strips.

The renderer alone (MartyPC, 5150 CGA and VGA XT; 28 bands byte-identical to
the host model on both): room base copy 216 ms, the 240 x 272 tree 332 ms,
a shifted 32 x 32 sprite 20.5 ms (estimate 12 ms: missed and explained).

Seen on QEMU VGA with the real packs: Kyiv and the Classic Fir, a bauble, a
gift and the cat placed, a light string and tinsel along the tree, snow
behind the glass, London with its fireplace lit, a starter-only disk loading
Kyiv and asking for the rooms disk for London. Seen only on synthetic packs:
undo across a room change, a save and load round trip, and the three
bad-pack answers.

Music (MartyPC, the jukebox fixture): all ten speaker voices, 215 of 215
notes at the scored pitch, silence after mute and stop, gate off at close.
FM and MIDI smoke runs passed on the first arrangement. Not auditioned.

## Integration head

`make xmastree xmastreedisk` and plain `make` (59 passed, 0 failed, 1
skipped) on the branch with every lane merged: package 188,921 B; resident
image 42,468 + bss 14,439; overlay 51,319. Free clusters: 1.44 MB 883;
1.2 MB 407; 720 KB 175 and 263; 360 KB 100, 20, 40 and 202.
