# Parlor games • §155

[Build diary](../HOW-PARLOR-WAS-BUILT.md) · [Designs](../parlor/design.png)

- [x] Foundation. Establish rules, source images and adapter layouts.
- [x] Open each game directly from the Parlor disk. Check four geometries.
- [x] Lexical. Cross a word, score a bonus and reject a disconnected play.
- [x] Checkers. Jump, crown and end a blocked game.
- [x] Star Hop. Move, chain jumps and reach the far camp.
- [x] Reef Line. Drop pieces, block and win in any direction.
- [x] Hangman. Use keys and mouse, repeat a guess, win and lose.
- [x] Mahjong. Match open pairs, reject buried tiles and recover a deal.
- [x] Compare redraws on a 4.77 MHz XT, inspect color and mono captures,
      check teardown, run relevant rows and the final suite.
- [x] Redesign Lexical around the supplied reference and pair two PCs.
- [x] Redesign Checkers with a move hint, recent moves and save/load.

## Guest QA

Each of the six games has its own development branch under `parlor/`.
Three builders worked on two rounds of independent worktrees. The first
round covered Lexical, Mahjong and Star Hop. The second covered Checkers,
Reef Line and Hangman. Later rounds split the serial link,
word rules and five board designs. The integration branch kept the
shared renderer and built and tested each merge. The plan moved to §155 after Prism,
Cuban Dominoes and teXT landed on main.

| Test | Result |
|---|---|
| [Lexical](../parlor/shots/lexical-vga.png) | A crossing scores 28 and 16. The game refuses a disconnected tile. A scratch assertion expecting 29 failed. |
| [Checkers](../parlor/shots/checkers-herc.png) | Select the compulsory capture, take it and undo. Crowning, chains, draw and blocked endings have host cases. |
| [Star Hop](../parlor/shots/starhop-cga.png) | Red plays a suggested jump. The five opponents reply. Restore the saved round after Undo and check local play. |
| [Reef Line](../parlor/shots/reefline.gif) | Eleven drops produce a highlighted diagonal win. Host cases cover the other directions, a draw and timer refusal. |
| [Hangman](../parlor/shots/hangman-ega.png) | Mask KEYBOARD, repeat E for free and solve after four misses. The host checks wins and losses. |
| [Mahjong](../parlor/shots/mahjong-vga.png) | Hint, remove a pair, undo and hint again. The host solves and unwinds 256 deals and checks blocked positions. |

The 128 KB CGA test initially clicked beside drive B. Its symbol reader knew
about the small kernel but its geometry helper had selected the big kernel's
window layout. The test now sets `KERN_SMALL` before loading that helper.
All six games opened, played and closed with the correct layout. The EGA
runner also refused a stale emulator patch set before launch. We rebuilt
the pinned 86Box interpreter and used its XT EGA profile.

The [host](../parlor/shots/lexical-link-0.png) and
[joiner](../parlor/shots/lexical-link-1.png) agreed on turns after
retransmission. A deliberate wrong port assertion failed. The
[Checkers save](../parlor/shots/checkers-vga-kings.png) reloaded with
both kings and twelve undo positions. The small kernel played all five
redesigned games locally and declined the serial link as expected.

Both soak rows, `parlor` and `lexicallink`, passed. The fast tier
passed 59 checks and the full tier passed 83. Both skipped the optional
PageDesk row. All four kernel budgets passed.
See the [integration checks](../HOW-PARLOR-WAS-BUILT.md#integration-checks)
for commands and conditions.

## Star Hop redesign • §155.3

[Supplied design](../parlor/starhop-reference.png)

- [x] Fit the wooden star and all 121 holes on each display. Inspect the
      highlights and six distinct teams on color and monochrome screens.
- [x] Show all five computer opponents. Verify chaining, hints, the
      round undo and every local seating option.
- [x] Save and restore a game. Reject a damaged record before changing play.
- [x] Exercise the action button, help and keyboard strip. Check XT repaint
      cost, 128 KB local play and the four disk sizes. Update the PR gallery.

The [eleven-round replay](../parlor/shots/starhop.gif) ends with a jump
over Aqua. In the 4.77 MHz VGA test the Tab handler took 101,417 cycles,
including the board update. The final package occupies 19,574 bytes on
disk. F3 and F4 use a single sector on the Parlor disk.

## Reef Line redesign • §155.4

[Supplied design](../parlor/reefline-reference.png)

- [x] Fit seven columns, a landing guide and the score rail on four displays.
      Inspect disk patterns and action labels on monochrome screens.
- [x] Play and undo scoring drops, draws and a best-of-five match. Verify
      hints, local and computer turns, and the timer refusal path.
- [x] Save and resume a match with history and reject damaged records.
- [x] Exercise controls, measure an animated drop on an XT and check the
      small kernel and four disk sizes. Replace the PR captures.

## Hangman redesign • §155.5

[Supplied design](../parlor/hangman-reference.png)

- [x] Show the sunset, six figure stages and readable color and monochrome
      letter states on the keyboard. Measure a single guess on an XT.
- [x] Test five-round scoring, repeated guesses, Hint, Solve and masked duels.
- [x] Check solo save and load with a shuffled bag and damaged records.
- [x] Test four video adapters, the small kernel and disk sizes. Update
      the screenshots and show the progression of a round.


### Guest results for the two new boards

Both games passed in MartyPC on VGA, Hercules, CGA and 128 KB CGA, and
in 86Box on EGA. The [Reef Line replay](../parlor/shots/reefline.gif)
shows a diagonal win. A direct drop initially drew an unnecessary second
landing guide. Combining the old heading and arrow erase and shortening
the first update reduced a VGA XT callback from 51.61 to 37.27 ms.

The first [Hangman](../parlor/shots/hangman-vga.png) miss row used only
part of the panel. It now fits four full-sized keycaps and switches to
a compact row for the fifth and sixth misses. The same seven guesses
produce a [replay](../parlor/shots/hangman.gif) after loading a test
save. A host pause interrupted an early small-kernel run and 15 fast
checks. Both passed on rerun.

The QEMU VGA end-of-match check caught the Solve prompt persisting after
the last correct solution. The revised painter tracks the current action.
A check of the prompt pixels failed before the fix and passed on all four
adapters afterwards. The [final word](../parlor/shots/hangman-vga-won.png)
and [winning disk](../parlor/shots/reefline-vga-won.png) both offer a
fresh match. Enter resets the score.

## Mahjong redesign • §155.6

[Supplied design](../parlor/mahjong-reference.png)

- [ ] Show a framed green table, carved suit and honour tiles, mountain
      pavilion and two matching previews on four adapters.
- [ ] Play a deal to completion, undo a match, replay and recover with
      Shuffle. Check the 100-point score and elapsed time.
- [ ] Restore a saved game including its remaining path and undo history.
      Reject damaged records without touching the board.
- [ ] Verify keyboard, mouse, timer fallback and four floppy geometries.
      Measure the XT redraw and replace the PR gallery and play kit.
