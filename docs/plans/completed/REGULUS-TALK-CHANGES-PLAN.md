# Regulus Run: the talk LEDGER - saying what a choice gave and took

**Status: SHIPPED (2026-12-14), REGULUS-SPEC 20.17 - always on, the
`RRTLOG` knob gone.** The owner, of the pictures: *"I think that looks
good, for the ledger. Simple, and clear."* The decisions on the open
questions below: the wording and the `LEDGER` title as shown; the page
AFTER the choice (not inline); faction order kept; the value colour for
every line; the foot's duplicate words DROPPED where the ledger says them
(a `lose`'s `NAME -n`, a `rep SPK` loss's `STANDING -n`); hull damage,
charts and prices, debt, jams and trackers stay in the foot strip as
before. What follows is the prototype as it was written; REGULUS-SPEC
20.17 is the contract now, with the shipped bytes (+737 on STN's image,
the dropped foot words netted).

The owner's ask: *"When credits/items/faction are awarded or taken in a
dialog, show that the player got or lost something. It can be '+555
CREDITS' and/or '+1 PLATE' and '-1 ORG FACTION' type lines; since fitting
that on screen in the dialog might be tight, it can be a screen that comes
AFTER the change happens."*

## What it shows

A choice whose actions moved anything the ledger can say opens a page of
its own **after the actions and before the choice's next node** (or
before the talk ends, when an action like `dock` or `leave` ends it):

```
 LEDGER

+900 CREDITS                      [the speaker's box,
-1 SCALLYWAGS STANDING             kept where it was]
+1 THE FEDS STANDING

> CONTINUE
```

- **The kinds**: credits (`+n CREDITS`), things in the hold (`+1 CRATE`,
  `-2 FOOD`, the item's own 10-cell name; a mission crate is CRATE), jump
  fuel (`+2 JUMP FUEL`), sub fuel (`+5 SUB FUEL`) and standing with each
  of the six factions (`+1 THE FEDS STANDING`, rrfac's `WORDS`).
- **The order**: credits; things (by first appearance in the hold before,
  then after); jump fuel; sub fuel; standings by faction id (1 MERIDIAN ..
  6 THE KLANG). Eight lines at most (16 view rows: title, blank, 8, blank,
  CONTINUE).
- **Merged by construction**: two `givecr` are one line; a give and a take
  of the same thing in one choice is its net, or nothing.
- **Nothing moved, nothing shown**: a choice that changes none of them goes
  straight to its next node as today.
- **Any key** goes on (the foot says `ENTER:ON`). The page's choice row
  `> CONTINUE` is the talk UI's own form, so the page reads as a talk page.

## How

**A diff, not a hook per op** (`apps/regulus/rrtlog.inc`). `st_ttake`
copies what the ledger can say out of STATE before the first action -
the hold's 32 cells, the credits, the six standings, jump and sub fuel
(`st_tlcp 0`) - and again after the last (`st_tlcp 1`); `st_tlbld` writes
one entry per thing that moved: `db kind` (bit 7 a loss), `db id`,
`dw |amount|` (saturating at 65,535). So every way a choice moves those
things is caught - `givecr`/`takecr`, `give`/`take`/`lose`/`pinch`/
`takecargo`, `mission`/`mstep` crates, a `roll`'s outcome's actions,
`rep`, `unbar` (the barred fine's standing back to REP_BAR + 1) - with no
code in any op handler, and the merging is free.

**The page** (`st_tlpage`) is put the way a node's step is (REGULUS-SPEC
20.4): every row over the cells it held (`st_plen`) in the text column
the speaker's box left; the box is not redrawn, the title row is the
node's title row, and the next node's draw puts each row over what the
ledger left. Each pixel once, `st_tput` (one pass, ground and glyph). The
foot strip is redrawn with `ENTER:ON`.

**The flow** in `st_ttake`: the next node (or RRTK_END) and the outcome
are kept (`st_tlnx`, `st_tlout`); the key path `st_ktalk` routes any key
to `st_tlgo`, which goes on at `st_ttake.go` (the next node, its foot
words: `SHIP FULL: SOME LEFT`, `STANDING -1`, ...) or `st_tfin` with the
outcome. A new geometry while it is up draws the ledger again (`st_tdraw`'s
end).

**The host model** (`tools/rrtalk.py`): `ledger_state(ctx)`,
`ledger(before, after)` - the same walk in the same order -
`ledger_bytes` (the guest's buffer), `ledger_words` / `ledger_rows` (the
page), and `play()` records each choice's ledger as `ctx["ledger"]`.
`ledger_selfcheck()` (in `rrtalk --selfcheck`) holds the merge, the order,
the 65,535 saturation and the 8-line cap, with a red arm (an un-merged
ledger differs).

**The lockstep** is `tests/regulustlog.py` (not a registered row yet: a
prototype's driver): regulusmission's road on CGA, Hercules and VGA - the
crate (TAKE THE JOB), the bounty (CLAIM THE BOUNTY: `givecr $0; rep FEDS
1; rep SCALLYWAGS -1`) and the fine (BARRED's PAY: `takecr $0; unbar`) -
the guest's `st_tlog` equal to `rrtalk.ledger_bytes(rrtalk.ledger(before,
after))` of the run's state read before and after, and the page's rows
equal to `rrtalk.ledger_rows`. `TLOGRED=1` is the red arm (the state
before read a credit high: the lockstep FAILS).

## Bytes

STN's image **+782 bytes** with the knob (49,490 -> 50,272): 724 in
`rrtlog.inc` (about 610 of code, 114 of words: `LEDGER`, `CONTINUE`,
`ENTER:ON` and the six faction words, which STN did not carry) and 58 of
hooks in `rrtalk.inc`. **No bss**: the ledger's 188 bytes lie over
`st_cpg` past the pages' own fields, as those do (the screens' tab-page
cache, unused while the pages' stage holds the screen). STN's slot M4
grows from 58,448 to 59,232; the carve stays inside its KB (800 bytes to
it before). STN is already a WATCH module (57.8KB of its 64KB with the
knob). Shipping it would want a size pass of its own: the faction words
could be read from a shared table, the two hold walks folded, and
`st_tlpage`'s row loop shares most of `st_tdraw`'s `.put`.

## Open questions for the owner

1. **Wording.** `+900 CREDITS` (the owner's) or the HUD's `+900 CR`?
   Standing as `-1 SCALLYWAGS STANDING` (built), or the owner's
   `-1 ORG FACTION`, or `SCALLYWAGS -1`? The title `LEDGER` - or
   `RECEIPT`, `TALLY`, the speaker's name kept?
2. **Screen after, or inline?** The prototype is the page after. An inline
   form would put the same lines in the next node's text column under its
   text; a CGA node is often 12+ of its 16 rows already, so it would need
   a cap and a fallback to the page.
3. **Which kinds.** Built: credits, things, jump fuel, sub fuel, standing.
   Not built: the hull (`hurt` already says `HULL -n%` in the foot), a
   learned chart or prices (`learn` says `CHART: NAME` in the foot), a
   debt (`debt` says `DEBT n CR`), a jammed utility, a tracker. Should
   those join the ledger (and the foot words go), or stay in the foot?
4. **Order.** Faction order puts `-1 SCALLYWAGS` before `+1 THE FEDS`
   (ids 3, 4). Gains first, then losses?
5. **Loss colour.** All lines are the value colour; a loss could be the
   label colour or inverse. (Grey is out: a checkerboard on 1bpp.)
6. **The foot words.** With the ledger, `STANDING -1` (a `rep SPK` loss)
   and `NAME -n` (a `lose`) are said twice - on the ledger and in the
   next node's foot. Drop the foot's when the ledger said it?

## Screenshots

The prototype's `shots/ledger/` (2x, not committed;, full screen and `-view` the view cropped), per
adapter `cga`, `herc`, `vga` and moment `crate`, `bounty`, `fine`:
`-before` the shipped game right after the choice, `-ledger` the ledger
page, `-next` the node after it; `bounty-choice` and `fine-choice` the
choice being taken.
