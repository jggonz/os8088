# Regulus Run: the mission screen, a concept pass (2026-12-11)

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** DECIDED and BUILT: concept A and the STANDING strip (SPEC 24.13). Concept B is the owner's "only if the page keeps gaining things to show" - not carried as work. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status: DECIDED (the owner, 2026-12-11): Concept A now, B only if the page keeps gaining things to show; distance reads `n JUMPS`. A STANDING strip joins A (below). Concept A and the strip are BUILT (2026-12-11): REGULUS-SPEC 24.13.1 and 24.13.2 are the contract now, and this document stays in `docs/plans/` for Concept B and C, which are still open.** The build cost SCR +629 bytes (not the ~250 estimated below), so SCR's slot grew to 29 KB with the owner's leave. The page
today is REGULUS-SPEC 24.13. This document proposes what it could say
instead, and nothing in the SPEC changes until the owner picks.

## What the owner said

- Out of the target's system the row says `MEET ZANA`, and ZANA is the
  system (the star shares its name). It should say that it is a SYSTEM
  (`MEET IN ZANA`, `GO TO ZANA`, `SYSTEM: ZANA`), and name the place once
  it is known.
- `5 LANES` is confusing. It is `ML_LANES` (24.7): the lanes left before
  the mission LAPSES, slack past the shortest way. It exists to reap a
  mission nobody cleaned up and nobody can get back to, but on the page
  it reads as a timer, or as a distance, and says neither.
- A concept pass: what makes the page look better and read more clearly?

## The page today (CGA, EGA, VGA: 40 x 25; Hercules: the same 40 columns)

```
MISSIONS 2/6   DONE 0

THE SPARE PUMP   MERIDIAN
> DELIVER NOMAR: DUNOS
  IN SYSTEM  220 CR
WANTED: 1 PIRATE MERIDIAN
> HUNT RIDUS
  5 LANES  900 CR

ENTER MAP  DEL ABANDON  ESC
```

What a reader cannot tell from it:

1. **System or place?** `HUNT RIDUS` and `DELIVER NOMAR: DUNOS` use one
   form for a system and for a system plus a place.
2. **How far?** Nothing says the target is here or four lanes away.
3. **The two kinds of limit.** `IN SYSTEM` means *leaving fails this
   mission*, which is a real rule and a warning, but it is printed like a
   label. `5 LANES` is a quiet reaper, but it is printed like a rule.
4. **Progress.** A three-step mission shows only its current step: no
   `step 2 of 3`, and no sign that its cargo is aboard.
5. **Layout.** Three ragged rows an entry. The pay and the faction drift
   with the name's length, so nothing lines up down the page.

## Concept A: the same page, clearer words (recommended first)

The same three rows an entry and the same keys. Columns are fixed: text
on the left, a right-aligned field ending at column 39.

```
MISSIONS 2/6                    DONE 0

THE SPARE PUMP                MERIDIAN
> DELIVER TO DUNOS                HERE
  STAY IN SYSTEM                220 CR
WANTED: 1 PIRATE              MERIDIAN
> HUNT IN RIDUS                2 JUMPS
  STEP 1 OF 2                   900 CR
EXIT INTERVIEW                MERIDIAN
> MEET IN ZANA                 1 JUMP
  CARGO ABOARD  EXPIRES IN 2    300 CR

ENTER MAP   DEL ABANDON   ESC BACK
```

- **Row 1** (name and faction): unchanged, but the faction sits flush
  right, so the factions form a column.
- **Row 2** (what and where): the verb takes a preposition, chosen by
  whether a PLACE is known. While only the SYSTEM is known it reads
  `MEET IN ZANA`, `GO TO ZANA` or `DELIVER TO NOMAR`. Once 24.4.4 has
  resolved the place (in its system it resolves on the first tick, since
  2026-12-11), it reads `MEET AT KOVA II` or `DELIVER TO DUNOS` and the
  map shows its `!`.
  - The right field is the distance from where the player is now: `HERE`
    when the target is in this system, otherwise `n JUMPS` (the lanes on
    the shortest way, which SCR's galaxy map already knows). With jump
    fuel (REGULUS-SPEC 27), the same field can become the fuel the way
    costs.
  - The verb table:

    | verb | known place | known system only |
    |---|---|---|
    | GO | GO TO | GO TO |
    | DELIVER | DELIVER TO | DELIVER TO |
    | FETCH | FETCH AT | FETCH IN |
    | HUNT | HUNT AT | HUNT IN |
    | MEET | MEET AT | MEET IN |
    | REFUEL | REFUEL AT | REFUEL AT |
    | SCAN | SCAN AT | SCAN IN |
- **Row 3** (state and pay): the pay stays flush right. On the left, at
  most two short words, chosen in this order:
  - `STAY IN SYSTEM`, in the HOT role: an in-system mission fails on a
    lane departure, so this is the one warning the page must carry;
  - `CARGO ABOARD` when the CARGO bit is set (its crates are in the hold);
  - `STEP k OF n` for a mission of more than one step;
  - `EXPIRES IN n`, shown **only when `ML_LANES` <= 3**. Otherwise the
    reaper stays invisible, which is what it was always meant to be.
- **Keys**: `ESC BACK`, so Esc says what it does.
- **Cost**: about +150 SCR, which has about 340 bytes idle. It needs no
  save byte (everything comes from the log entry, the header's step
  count, the galaxy's lanes and HERE), no `RR_ABI` move and no new row,
  only `regulus-mission-log`'s strings, re-read.

## Concept B: a list and a detail panel

The list becomes one row a mission. The selected mission gets a detail
panel below it, in the spare rows (the page has 25 rows and uses 21).

```
MISSIONS 3/6                    DONE 0
 ! THE SPARE PUMP     DUNOS       HERE
   WANTED: 1 PIRATE   RIDUS    2 JUMPS
   EXIT INTERVIEW     ZANA      1 JUMP

----------------------------------------
THE SPARE PUMP                MERIDIAN
FROM  HIGHDOCK, NOMAR
DO    DELIVER TO DUNOS  (STEP 2 OF 2)
      STAY IN SYSTEM - LEAVING FAILS IT
HOLD  1 CRATE ABOARD
PAY   220 CR
----------------------------------------

ENTER MAP   DEL ABANDON   ESC BACK
```

- The list shows the whole log at a glance: name, target, distance, and a
  `!` for a target in this system.
- The panel spells out the mission: who gave it, what to do, every rule
  that bites, the cargo and the pay. A labelled field (`FROM`, `DO`,
  `HOLD`, `PAY`) needs no decoding.
- **Up/Down redraws one list row pair and the panel**. That is about the
  same number of cells as today's six-row put, so it costs the same.
- **Room for more later**: a briefing line out of the mission's own text
  (the offer's first sentence, read from run RAM where the name is
  read), an `EXPIRES` line, or `BACKWARD x2`.
- **Cost**: about +350-450 SCR, which is past SCR's idle bytes and likely
  crosses SCR's slot by a KB. It goes with the coming memory pass, or
  after it.

## Concept C: Hercules gets two columns (any time, either concept)

Hercules has 90 columns and the page uses 40. The detail panel of
Concept B could sit to the right of the list instead of under it. That
is about +60 bytes on top of B, and nothing on the other three adapters.

## Recommendation

1. **Build A now.** It answers every point the owner raised (`IN ZANA`,
   the lanes, the place once known), adds distance and progress, lines
   the page up, and fits in SCR's idle bytes. Its words are written so
   that B can reuse them.
2. **B after the memory pass**, if the page still feels thin once
   trading and jump fuel put more on it (fuel cost, a briefing line).
3. **The reaper itself**: keep `ML_LANES`, but make it generous (`hops +
   MD_LIMIT` with the limit raised in the balance pass), so that
   `EXPIRES IN n` is rare and true. *Alternative*: drop the countdown
   from the page entirely and reap silently. Not proposed, because a
   mission vanishing with no warning is worse than a three-lane notice.

## The STANDING strip (added to A, 2026-12-11)

Standing (REGULUS-SPEC 24.10) moves prices, docking, encounters and the
board, and no screen shows it. Two rows above the keys, three factions a
row, 13 cells each, the faction word and its band:

```
MERIDIAN  TRUSTED  GORSE     NEUTRAL
SCALLYWAGS BARRED  FEDS      WARY
ORG       NEUTRAL  KLANG     FRIENDLY
```

(the exact layout is the build's: three rows of two, or two of three,
whichever fits 40 cells with the longest word, SCALLYWAGS). The bands
come from the thresholds the game already uses: `REP_TRUST` 4 and up
TRUSTED, BARRED at `REP_BAR` -8 and under, HOSTILE -5..-7 (the HOLD
fire's dice, 23.16.2.1), and the words between them the build's. A
BARRED or HOSTILE band is in the HOT role. About +100 SCR.

## Open questions for the owner (answered 2026-12-11)

1. A, B, or A now and B later?
2. Distance as `n JUMPS`, or as `n LANES` (the map's own word)? The
   concept uses JUMPS because LANES is the word that confused.
3. When the reaper is near, `EXPIRES IN 2`, or `2 JUMPS LEFT`?
