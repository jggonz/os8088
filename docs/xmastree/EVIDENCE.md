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

## The colour CGA program

Instrument: MartyPC, the 5150 CGA XT profile at 4.77 MHz, 360 KB drives,
`tests/xmascga4.py`, the colour CGA lane's branch at `fdf0b8427`.

| what | result | bar |
|---|---|---|
| colours on the glass | black, light green, light red, yellow | palette 0 high: met |
| leaving the mode | the desktop restored | met |
| full editor repaint | 567 ms | none set |
| Welcome full repaint | 434 ms | none set |
| placement | 54 ms to first feedback, 85 ms done | 100 ms: met |
| largest work slice | 57.3 ms | 60 ms: met |
| largest music poll gap in a repaint | 82.5 ms | 110 ms: met |
| room and tree load from floppy | 1.09 s, music paused | none set |
| heap | 187,392 B in 7 claims | 8 claims: met |

Seen on QEMU: both pickers with previews, placement with the valid and
invalid frames, fire and snow, a named save, settings, help, the insert-disk
prompt, and the scene handed to the windowed program and back. Not tested:
the Hercules refusal, kern_small, kern_mega, EGA. Music not auditioned.

## Gate E: the QA pass, four fix rounds and the final pass

Three reviewers, each in its own worktree, worked from the installed disks
in emulation: the windowed program on the 4.77 MHz VGA XT (MartyPC) and
QEMU; every adapter and the colour CGA program (MartyPC CGA and Hercules,
86Box EGA and a 286 with the protected-mode kernel, QEMU VGA and VESA);
media, storage, audio and endurance (MartyPC with 1.44 MB, 720 KB and 360 KB
sets, a hard disk, a Sound Blaster and an MPU-401). Every round was verified
on a rebuild from nothing of one announced commit whose two package hashes
matched the lead's. Their reports, with every step, are the reviewers'; the
screenshots are in [evidence/](evidence/) and the drivers in
[qa-probes/](qa-probes/) (manual probes, not gates).

Shipping code: `6e1fe3663`. `XMASTREE.O88` sha256 `33f7b9575c804610...`,
`XMASCGA.O88` `ebd0972edb5cb1ad...`. Resident image + bss 63,481 B and
overlay 63,640 B (`XMASTREE`); 63,851 B and 29,680 B (`XMASCGA`); the format
allows 65,024 B of each.

### Findings

62 findings were logged (5 as blockers, 23 major, 25 minor, 9 polish;
several are one defect seen by two reviewers). The blockers are four
distinct defects and all four are fixed and re-verified: a second New Scene refused for memory on a 640 KB XT; a room
and a tree on different 360 KB disks asked for in turn for ever; a save
written into a content disk left in the drive; a saved scene that could not
be opened in the colour CGA program on the 360 KB set (and, on the way
back, a scene lost). One major reported in the final pass was a harness
artefact and was withdrawn by its reviewer. Left open, by ruling, are the
minors and polish listed in the plan's open items.

### Stories, on the final pass

| story | verdict | instrument and evidence |
|---|---|---|
| US-01 start or resume | pass | VGA XT: Welcome, New Scene through both selectors to the editor, Cancel back, Continue and Load |
| US-02 choose a space | pass | VGA XT: 16 rooms on two pages, all pixel-matched to their art; highlight 65 ms; a page turn's first pixel 288-293 ms. Open: a second page key during the read is queued |
| US-03 choose a tree | pass | VGA XT: 16 trees pixel-matched; small toppers on the two small trees; Change Tree asks when something is placed |
| US-04 decorate the tree | pass | VGA XT: every tree surface and its refusals; a click shows in 60-76 ms; Enter at the keyboard cursor reaches the status bar in about 340 ms |
| US-05 decorate the room | pass | VGA XT: floor, wall and mantel rules, the 128-item limit, an item wholly behind the tree refused, no trail after a drag |
| US-06 fire, snow, atmosphere | pass | VGA XT: fire inside the opening, snow behind the glass at three densities, exact restore; no whole-window repaint at any quality |
| US-07 edit without losing work | pass | VGA XT: undo, redo, clear, move, a 24-step history; keyboard nudges drawn at once. Open: Shift within 0.3 s of the last step moves 1 px |
| US-08 music | pass | PC speaker 15 of 16 checks (the sixteenth is the designed hold while a save uses the disk), FM / Auto 5 of 5, MIDI on the MPU-401 machine 5 of 5 with no held note; 17 guest minutes without a stop. Not listened to |
| US-09 sound effects | pass | each effect inside the score's own rests |
| US-10 save and reopen | pass | four slots, the prompts, a cold reboot with the saves decoded on the host; seven fault cases on real FAT12 volumes (missing folder, full, read-only, two generations, truncated, bit flip, newer version) |
| US-11 celebrate | pass | VGA XT: the chrome hidden, the scene unchanged, Esc returns pixel-exact |
| US-12 displays and sound hardware | pass | CGA, Hercules, EGA, VGA, VESA 800 and 1024, the 286 protected-mode kernel; the 128 KB kernel refuses both programs. Limit: on black-and-white CGA small ornaments are shapes, not detail |
| US-13 install | pass | every disk set covers all 96 art records; 720 KB 17 of 17 rows, 360 KB 22 of 22, 360 KB black and white 15 of 15, 360 KB with two drives 13 of 13; a hard disk through the Disk window; the Wire archive verifies |

The first and third reviewers' last checks ran on `0d8b10ed2`, one
expression before the shipping code; that expression changes the page a
selector opens on in the mid-size layout only (Hercules and EGA), which the
second reviewer verified on the shipping code.

### The 4.77 MHz XT, VGA, at the freeze

| what | measured | target |
|---|---|---|
| placement, first pixel | 91 ms (first item), 76 ms (next) | 100 ms: met |
| placement, fully drawn, the program's stopwatch | 563 ms (first item), 397 ms (next) | 600 ms: met |
| the same, timed on the glass from the mouse packet | 702 ms (first item), 410-490 ms (next) | first item over |
| selector highlight | first pixel 65 ms, finished 65-197 ms | 100 / 200 ms: met |
| a typed letter with snow at its highest | visible by 100 ms, drained by 186 ms; one letter in eight 204 ms | 150 ms: met but for that one |
| snow and fire at their highest, 12 s | 26 steps, no whole-window repaint, longest gap 0.62 s | no freeze: met (it was 7.3 s) |
| music across disk work | one pause per operation, back 0.7-1.5 s after the last read | clean pause: met |
| a dialog over a repainting screen | complete at 1.3 s and unchanged after | first: met |
| held arrow | 61-85 px per second | 40: met |
| stack, repaint / placement / load | 284 / 248 / 360 B | 368 B: met |
| heap | 7 claims of the package's | 8: met |
| full window repaint | 5.30 s (full screen 4.64 s) | 3.5 s: MISSED |
| longest music-tick gap in a repaint | about 180 ms | 110 ms: MISSED |
| one widget drawn (plain look) | button 80-197 ms, cell 74-117, tab 38-62, text bar 40-176 | 12-25 ms: MISSED |
| Enter at the keyboard cursor to the status bar | about 340 ms | 100 ms: MISSED, recorded |

### Suite rows

Sixteen rows are registered for the package. Ten were there before the
freeze (`xmdisk`, `xmjukespk`, `xmjukefm`, `xmjukemidi`, `xaudio`, `xmmus`,
`xmastreedraw`, `xmascga4`, `xmastreehost`, `xmastreefiles`). Six were added
at the freeze, each with a run that proves it can fail: `xmastreemem` (ten
New Scenes at 640 KB), `xmastreesplit` (loads across disks on the 360 KB
set), `xmastreefx` (snow at its highest, and full screen and back equal to a
whole repaint), `xmastreeperf` (placement time, stack, claims),
`xmastreetype` (typing under snow), `xmastreepause` (the music pause).

### The suite, once, on the shipping code

Run by the lead in the integration worktree (MartyPC staged there), the app
at `6e1fe3663`:

| run | result |
|---|---|
| soak union, 19 rows (the sixteen above, `gkmus`, `gkscene`, `artpath`) | 19 passed, 0 failed, 0 skipped |
| `make test-full`, first run | 79 passed, 4 failed, 1 skipped (`pd360`, which needs PageDesk) |
| the four failures | `hostwait` (the QA probes and twenty waits in `tests/xmrt` written in the host-paced form), `toast` (one run-time toast unregistered), `pins` (three claims unregistered), `guidelock-full` (two guide pages not re-read since the fix rounds): none a behaviour of the program |
| after the fixes: the changed emulator rows again | 10 passed, 0 failed |
| after the fixes: `make test-full` | 83 passed, 0 failed, 1 skipped (`pd360`) |

The probes moved out of `tests/` to [qa-probes/](qa-probes/); the twenty
waits became explicit waits on the guest's clock; the toast and the three
claims have their lines in `tests/toastdyn.txt` and `tests/pins.txt`; both
guide pages were read against the frozen program and stamped unchanged.

