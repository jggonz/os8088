# REGULUS RUN - TALK ROLLS: a choice with several outcomes, and the minor costs it can land

**Status (2026-12-10): COMPLETED - moved to `completed/` by wave R5.
Waves R1-R4 are BUILT (REGULUS-SPEC 20.14-20.16 are the contract and
record how each differs from this plan); R5's row `regulus-roll` sees a
roll and its hurt on the glass. This file is how it was built, not what it
does now: read the SPEC for that.** (The plan as revised to the owner's
decisions of that day, section 8, follows.) Whatever is not in the tree is **PROPOSED**. Figures are **MEASURED** (this tree: rrbudget, `rrtalk.py
--check`, grep, nasm on the routine), **DERIVED** or **GUESS**.

`SPEC n` means [REGULUS-SPEC](../../REGULUS-SPEC.md) section n: the talk
engine is SPEC 20 (20.13's requirements, 23.8's encounter ops, 24.11's
mission ops); encounters are SPEC 23, listed in
[regulus-encounters/CATALOGUE.md](../regulus-encounters/CATALOGUE.md).

**Where the code lives.** TLK is slot M5 today; the owner has decided it
is **to be merged into STN (one module, slot M4)**, and that co-resident
modules may call each other. TLK's figures below stay TLK's part of the
merged module; the merged budget is the merge's work.

## 1. The owner's direction (binding)

The owner, 2026-12-10: *"Make the ability to roll when a choice is made
and have multiple possible outcomes for a dialog choice. Then suggest more
minor 'negative' outcomes that can happen (hull damage; suggest others.
Adding small systems to support them is ok, it's just a plan so far.)"*
Two standing rules bind it:
- *"fuel stranding a choice rather than a die roll"*
  ([REGULUS-OUTSTANDING](../REGULUS-OUTSTANDING.md) 1). No roll may take the
  last lane of jump fuel (6.3).
- *"once resolved it can't be redone"* (SPEC 23.5.5). A roll must not be
  re-rollable by reloading or by reopening a talk (4.3).

## 2. The talk system TODAY (MEASURED: `RR_ABI` 143, `RR_SIMVER` 54, REGULUS.SAV v14)

### 2.1 The model, and how a choice runs (`apps/regulus/rrtalk.inc`)

A talk is a graph of NODES (SPEC 20.2), each with **1-4 CHOICES**:

    choice LABEL [: OP ARGS; OP ARGS ...] -> NODE|END

compiled (SPEC 20.3) as `LABEL\0`, the ops (`db op, operands...`, lengths
from `rrtalk.OPS`, the guest's `rrtk_olen`), `db 0`, `db next`. Codes
01h-1Fh are CONDITIONS (they grey a choice with a REASON), 20h up ACTIONS;
free: **12h-1Fh** and **3Ch on** (SPEC 24.11). `st_ttake` passes the
conditions, runs each action through `st_tact` (carry set ends the talk:
`dock`/`fight`/`leave`/`fillsub`, `EVT_TALK` through `RRSL_TALK`), then
goes to `st_tgoto` if a `branch` set it, else the choice's node;
`st_tleft`'s bits make the foot strip say `SHIP FULL: SOME LEFT` and the
like.

**`branch P NODE` (34h) is the one chance op, and it is not a roll**: it
changes only WHERE the talk goes, every later action runs on both paths,
and its draw is a pure function of the place. It is used twice, each asking
a FACT about a place: `MG2BARGE` (`art/encounters/missions.txt:110`,
`branch 102 FOUND -> EMPTY`) and `MG5CUSTOMS` (`:366`, `branch 128 CARD ->
TRACKER`), neither with any other op.

### 2.2 Sizes and state (MEASURED)

| what | figure |
|---|---|
| TLK (to be merged into STN) | `rrtlk` **17,692** bytes (image + bss); `RRS_M5_KB` 18, so 740 idle while it is its own slot |
| `st_tbranch` + its dispatch | **26 bytes** (22 + `cmp al, RRTO_BRANCH; je`, nasm on the routine as written) |
| `rrtalk.py --check` | 11 STORY talks, 16 nodes, 2,135 bytes; a node is ~24 bytes of structure plus its words |
| `REGULUS.O88` / `regulus360.img` | 257,370 bytes packed / 253 of 354 clusters |
| the link | `RRSL_SIZE` 70 |
| `RRRN_JUMPS` | RUN block offset 16, a **saved** dw, "lanes crossed": `inc`ed only in `rrlane.inc:360`, in the same step that writes the new `RRRN_NODE`. The mission board already mixes it into `in_hash` (`rrtalk.inc:2095`, `:2385`) |

A modifier can honestly read standing, credits, hold and fuel (as talks
do today) and, newly, the fitted UTILITIES (`RRSH_UTIL`; a PERK is a
utility fitted at the start), the class, kills and the node's danger tier.
There is **no crew and no pilot skill** (SPEC 18.22); this plan invents
neither.

### 2.3 What the fifty wanted

| talk | where | today | as a roll |
|---|---|---|---|
| `EVMINES` | `encounters/debris.txt:19` | THREAD THE FIELD: 3 fuel, always fine | clean / scraped (hull) / holed (hull + a lane); MASTHEAD helps |
| `EVSTORM` | `encounters/skies.txt:142-143` | PUNCH THROUGH costs fuel; WAIT IT OUT promises "time", costs nothing | punch: fuel, sometimes hull. Wait: subspace fuel burned holding station |
| `EVLOCKER` | `encounters/debris.txt:61` | always 3 MEDICINE | medicine / spoiled / booby-trapped (hull) |
| `EVSAFE` | `encounters/debris.txt:80` | always a REPRIEVE | the box / empty |
| `GORDRILL` | `encounters/mine.txt:18` | TAKE IT AS SCRAP: no consequence | unseen / seen (`rep SPK -1`) |
| `FEDSPEED` | `encounters/tolls.txt:73` | the hidden sign always costs more | sometimes waived; standing helps |
| `PARFED` | `talks/parley.txt:57`, `:68` | CONTEST IT always a fight | upheld (leave) / denied (fight); standing helps |
| `PARSCW`, `PARGOR`, `PARMER` | `talks/parley.txt:89`, `:121`, `:152` | refusing always fights | a BLUFF: leave or engage (kills, class, tier) |
| `SCWTIP` | `encounters/local9.txt:50` | the bearing always good | a stash / stale (credits gone) |
| `MERSEER` | `encounters/guild.txt:69` | I'LL RISK IT just ends | a learn, or a TRACKER (6.6) |
| `KLADUEL` | `encounters/hall.txt:73` | WE DUEL always fights | sometimes a boast is accepted (kills) |
| `SITEDIS` | `talks/sites.txt:58` | HELP always saves them | saved / too late |

Twelve of about seventy talks; none needs more than three outcomes.

## 3. The design in one paragraph

A choice can end in **`-> ROLL`**: two to four OUTCOMES follow, each a
base WEIGHT, up to two MODIFIERS ("+/-D when CONDITION holds"), its own
ACTIONS and NEXT node. The dice are `in_hash` of the place and node, mixed
with the saved `RRRN_JUMPS` unless the roll is **`PLACE`**: nothing new is
stored, a visit always rolls the same, a later visit can differ, and a
`PLACE` roll is exactly `branch`, which folds into it. Odds are **hidden**.
What moves the simulation rides an event, so the black box replays the
OUTCOME, never the draw.

## 4. THE ROLL (PROPOSED)

### 4.1 Authoring

    choice THREAD THE FIELD : takefuel 3 -> ROLL
    roll 50 -> THREADED
    roll 35 [-20 fitted MASTHEAD] : hurt 10 -> SCRAPED
    roll 15 [-10 fitted MASTHEAD] : hurt 20; lose JFUEL 1 -> HOLED

    choice SEARCH THE HOLD -> ROLL PLACE
    roll 102 -> FOUND
    roll 154 -> EMPTY

- `-> ROLL [PLACE]` ends the choice line; the next 2..4 lines are `roll`
  lines.
- `roll W [MOD]... [: OPS] -> NODE|END`: W 0..255; a MOD is `[+D COND
  ARGS]` or `[-D COND ARGS]`, D 1..255, at most two an outcome, COND any
  condition op (or a `has`); OPS are actions only, and may END the talk as
  a choice's may.
- The choice's own ops keep today's meaning: its conditions grey it, its
  actions run BEFORE the roll whatever the outcome (the fuel spent to try).
- **Outcome 1 is the intended one**: an all-zero roll falls to it.

### 4.2 The bytes (`rrtalk.compile`)

One new action, **`roll` 3Ch**, with a new operand kind **`L`** (a length
byte, then that many bytes). It is the choice's LAST op. The choice keeps
its `db 0, db next` tail with next = outcome 1's node, so a reader that
ignores the roll still has a legal edge.

The body: `db 3Ch, db len` (at most 255); `db n | flags` (n = 2..4, **bit
7 `PLACE`**); per outcome `db weight, db next, db nmods`, then per mod `db
delta` (signed, -128..+127) and the condition's `db op` plus its normal
operands, then the outcome's actions and `db 0`, as a choice's.

EVMINES above costs **27 bytes** of roll against 4 today (DERIVED). Twelve
converted talks at about two new pages each: **~3.9 KB** across the topic
store and `REGULUS.ENC` (GUESS: 150 bytes of words a page). Both absorb it;
the wave reports the bytes.

### 4.3 The draw (NORMATIVE in `rrtalk.roll`)

    w[i] = clamp(base[i] + sum(delta of each mod of i whose COND holds), 0, 255)
    T    = sum(w)                                   (0 .. 1020)
    k    = HERE << 8 | NODE                         ; RRRN_NODE, this node's id
    if not PLACE: k = k XOR (RRRN_JUMPS << 3)       ; the board's mix (rrtalk.inc:2095)
    t    = (hi(in_hash(k)) x T) >> 8                (0 .. T-1)
    pick the first i with t < w[0] + .. + w[i];  T = 0 -> outcome 1

`in_hash` is the routine `branch`, the board and the intel already use
(`apps/regulus/rrhops.inc`). Mods are tested by the existing `st_tcond`;
the picked outcome's actions run through the existing `st_tact` loop and
its node becomes `st_tgoto`.

**Why `RRRN_JUMPS` (checked).** It is saved, changes only at a lane
crossing (`rrlane.inc:360`, the same step that moves `RRRN_NODE`), and is
already an `in_hash` input. So with no new byte, CONTINUE, reopening a
station's talk and quitting before a save all roll the same (the visit is
stable, as SPEC 23.5.5 wants); a PARLEY or re-hail met in a later visit can
differ; re-rolling costs a lane crossing, and the owner is indifferent to
that much save-scumming (8 T2). Accepted: two rolls at the same node index
of different talks in one visit share a draw.

**`PLACE` is `branch`, exactly.** With two outcomes whose bases sum to
256, `t = hi(x)`, so outcome 1 is taken when `hi(in_hash(HERE << 8 |
NODE)) < W1`: `branch`'s own test, bit for bit. MG2BARGE (102/154) and
MG5CUSTOMS (128/128) keep their facts unchanged.

**The draw never enters a recording.** A talk runs in mode HOLD, outside
the tick; its run-block edits are not events (SPEC 20.9). What an outcome
does to the SIMULATION rides `EVT_TALK` or section 5's one new event.

**Versions.** The roll moves `RR_ABI` one step (an op, an operand kind, the
conditions; `branch` retired). No `RR_SIMVER` (R2 moves it), no `GENVER`,
no save version: there is no new stored state.

### 4.4 `branch` folds into the roll (the T8 verdict)

| | bytes |
|---|---|
| `st_tbranch` + dispatch, removed | **-26** (MEASURED) |
| `st_troll`'s `PLACE` test (skip the JUMPS mix) | +6 (GUESS) |
| the two converted talks' data (11-byte roll against 3-byte `branch`) | +16 (DERIVED), topic store / `REGULUS.ENC` |

Net about **-20 bytes resident**, +16 on the disk, one chance mechanism
instead of two, and `--check`'s branch-only node walk goes. **Fold it**:
`branch` 34h returns to the reserved list (SPEC 24.11 amended), its
`rrtalk.py` op and `branch_hash` go, and the two talks are re-authored as
`-> ROLL PLACE`.

### 4.5 The engine (TLK, to be merged into STN; GUESS from SPEC 20.13's measured spans)

| routine | what | bytes |
|---|---|---|
| `st_topnd` | operand kind `L` (`rrtk_olen` 0FFh: a length follows) | +10 |
| `st_troll` (new) | weights with each mod's `st_tcond`, T, the key with JUMPS or PLACE, `in_hash`, multiply and pick | ~160 |
| `st_ttake` | continue the action loop at the outcome's ops | +14 |
| the four new conditions (4.6) | `fitted`, `ifclass`, `iftier`, `ifkills` | ~60 |
| `HELPED` (8, T6) | the foot names a `fitted` mod that raised the picked outcome: `HUSH HELPED` | ~60 |
| `st_tbranch` removed | | -26 |
| **total** | | **~280** |

The wave reports each routine's span (`rrbudget`, `os88rdiff`). A package
module: kern_mega carries the same bytes, no `PKG_MEGA` arm.

### 4.6 Four new CONDITIONS (usable as plain conditions too)

| op | code | operands | true when | grey reason |
|---|---|---|---|---|
| `fitted U` | 12h | u (utility by name) | `RRSH_UTIL` holds U (stock fits too, `rrship.util_ids`) | `NOT FITTED` |
| `ifclass C` | 13h | b | `RRSH_CLASS` is C | `WRONG SHIP` |
| `iftier N` | 14h | b | HERE's danger tier >= N | `NOT HERE` |
| `ifkills N` | 15h | v | `RRRN_KILLS` >= N | `NOT NOW` |

A PERK is a fitted utility, so `fitted HUSH` covers the perk. `ifhull` is
left out: in flight FLT's block holds the hull and TLK cannot read it.

### 4.7 The reference and `--check` (`tools/rrtalk.py`)

- `parse_ops`/`compile` learn `-> ROLL [PLACE]`, `roll` lines and `[...]`
  mods; `play()` takes `jumps=`; `--play NAME 1 roll=2` forces an outcome;
  `--show` prints every outcome's page.
- **`--check` refuses**: a roll not last, or with fewer than 2 or more
  than 4 outcomes; a mod that is not a condition; an outcome op that is a
  condition; outcome 1 with base 0 and no positive mod; an outcome `take`
  (write `lose`, 6.3: an outcome cannot be greyed); an outcome that ends
  the talk giving an item unless the CHOICE carries the `room`; a body
  over 255 bytes; and each rule of section 6 marked `--check`.
- `--check` prints each roll's base distribution; `rrenc.py catalogue`
  writes `roll: <kinds>`; the playbot (`tools/rrplay.py`) plays rolls.

### 4.8 The page (SPEC 20.4)

**No new drawing**: an outcome's node draws as any node does, on every
adapter, and the choice row is unchanged (no odds). A negative outcome
SAYS itself in the foot strip of the node it goes to, through `st_tleft`'s
next bits, as `SHIP FULL: SOME LEFT` does. The strip's 20 cells bound every
phrase: `HULL -20%`, `SHIELDS DOWN`, `3 FOOD LOST`, `STANDING: FEDS -1`,
`TRACKER ON THE HULL`, `HUSH HELPED`.

## 5. The one new simulation path: `EVT_HURT` (PROPOSED; id 16, `db kind, db amount`)

A talk cannot write FLT's block (SPEC 23.16.4), so damage goes the way a
talk outcome already reaches the simulation: TLK adds to a new link field
**`RRSL_HURT`** (kind, amount, saturating; `RRSL_SIZE` 70 -> 72), and FLT's
next tick takes it as it takes `RRSL_TALK`, records `EVT_HURT` and applies
`rrsim.apply_hurt`.

| kind | applies |
|---|---|
| 1 HULL | `hull -= min(amount% x hull_max / 100, hull - 1)`: **never lethal**. It **may breach a hold cell**: SCR's `nv_breach` breaches by the existing rule (SPEC 19.5.1) on the next SYSTEM frame |
| 2 SHIELD | `shield -= amount% x shield_max / 100`, floor 0; only ever with a `fight` (6.2) |
| 3 TRACK | the tracker's in-flight effect on NAV's interception odds (6.6) |
| 4 JAM | an active utility's slot offline in flight (6.7) |

- **Docked** (`RRRN_DOCK` non-zero) the ship record is ahead of the flight
  (SPEC 20.13.1): TLK writes `RRSH_HULL` directly with the same floor;
  SHIELD docked is a no-op.
- `--check` refuses `hurt` in a talk that can reach `dock` after it (a
  pending link value would be dropped at the mode change).
- When `fight` ends the same choice, FLT records `EVT_HURT` before
  `EVT_TALK` in the same tick: you are ambushed already damaged.
- **`RR_SIMVER` 54 -> 55**, by precedent (`EVT_TALK` 38, `EVT_SALVAGE` 39,
  `EVT_PODBACK` 45, `fillsub` 53). No recording carries id 16, so none
  moves; `tests/regulus/hurt-wren-s1.rrc` pins the new one. Kinds 3 and
  4 are new sim rules too: R4 steps `RR_SIMVER` again (55 -> 56).
- Bytes (GUESS): FLT +45, TLK +40, and `rrsim`'s apply.

## 6. MINOR NEGATIVE OUTCOMES (PROPOSED)

**"Minor"**, as `--check` and review hold it: recoverable at the next dock
for less than about one encounter's reward at that tier; never lethal;
never strands the run; never soft-locks; never touches MISSION CARGO;
always SAID in the strip. Severity sits in the op's amount, with a
source-level cap (**placeholders under the balance pass**, 8 T7).

| # | outcome | op | rides on | bytes (GUESS) | the player sees | cap |
|---|---|---|---|---|---|---|
| 6.1 | **HULL** | `hurt N` 3Dh (N% of max) | 5's kind 1; breach and REPAIRS as today | TLK 40, FLT 45 | `HULL -N%`; a breach note if one is crossed | 30% |
| 6.2 | **SHIELD DRAIN, with a fight** | `drain N` 3Eh | 5's kind 2 | TLK 12, FLT 15 | `SHIELDS DOWN`, then the fight | 100% |
| 6.3 | **CARGO OR FUEL LOST** | `lose RES N` 3Fh | `st_tgood`'s take (bare first); `RRSL_PSTAT` for the mass; `takefuel` for subspace | TLK 40 | `3 FOOD LOST`, `1 LANE OF FUEL LOST`, `NOTHING TO LOSE` | goods 999, things 1 |
| 6.4 | **STANDING** | `rep F -D`, plus `F` = `SPK` (0FFh): the speaker's faction | `RRRN_STAND`, prices, BARRED (SPEC 24.10) | TLK 15 | `STANDING: FEDS -1` | -2 |
| 6.5 | **CREDITS** | existing `takecr` (floors at 0) | - | 0 | the text names the figure | V0 |
| 6.6 | **TRACKER** | `track` 40h | NAV's interception `odds` x5/4 (WARHORN's path, SPEC 17.8); in flight 5's kind 3 | NAV 25, lane 12, TLK 15, HUD 15 | HUD status `T`; `TRACKER ON THE HULL` | 2 lanes |
| 6.7 | **JAM** | `jam SLOT` 41h | derive skips the slot (`rrderive.inc`); NAV's terms read at launch; FLT's active ones 5's kind 4 | derive 15, TLK 25, OUTFIT/HUD `OFF` 30, FLT 30, dock clear 10 | `MASTHEAD OFFLINE` | until a dock |
| 6.8 | **DEBT** | `debt V` 42h | collected at the next dock of the creditor's faction | TLK 20, STN 55, strip 10 | `DEBT 120 CR` in that station's foot | V0 |
| 6.9 | **STOLEN ITEM** | `pinch` 43h | `st_tgood`'s take by rank, reversed | TLK 40 | `TUSK STOLEN` | 1 thing |
| 6.10 | **AMMUNITION** | `unrack N` 44h | the ship record's `rsv` | TLK 30 | `12 ROUNDS LOST` | half the reserve |

**6.2 shield drain only with a fight.** `--check` refuses a `drain` whose
op list (choice or outcome) has no `fight` after it. The words must say
what is coming (*"THEIR FIRST VOLLEY TAKES YOUR SHIELDS"*): a review rule
in SPEC 20.14's author's guide, since no check reads intent.

**6.3 floors and mission cargo.** `lose` takes as many as held up to N.
**JFUEL leaves 1 lane, SFUEL 2 units** (placeholder). **Mission cargo is
never lost**, twice over: `--check` refuses `lose MCARGO` and any
`I_MSN<n>` item, and the engine's take skips the `I_MSN0..` range (~4
bytes); `pinch` (6.9) shares the skip.

**6.6 tracker.** Auto-disposes: a 2-bit count, set to **X = 2** by
`track`, decremented where `RRRN_JUMPS` is `inc`ed (`rrlane.inc:360`). So
it rides the rest of this system and the next one, then falls off by
itself, with no REPAIRS SWEEP row (STN 50 bytes saved). Clearing on
leaving the system is a few bytes simpler but makes a tracker placed just
before a jump cost nothing.

**6.7 jam** clears free at the next dock, so no REPAIRS row either.

**6.8 debt - priced at ~85 bytes resident plus 3 saved: cheap; last in
R4.** Collected ONCE, at the next dock at a station of the creditor's
faction: `min(credits, debt)` is taken, any remainder FORGIVEN at `rep -1`,
and the debt is gone. No interest and no second collection, so it can
never ratchet a faction into BARRED.

**6.9 stolen item, rarely**: the most valuable UNFITTED, non-mission thing
in the hold (`rrship.up_value`). `--check` counts `pinch` across the whole
corpus (topic store and `REGULUS.ENC`) and refuses more than **2** talks.

**6.10 ammunition - priced at ~30 bytes, no event: cheap; keep.** It takes
`min(N, rsv / 2)` from the first mount with a reserve and never touches
the RACK or the flares, so it can never reach zero rounds; the floor is
one shift. It is cheap only because the reserve is the ship record's `rsv`
in flight too (SPEC 12.7.8, refilled into the rack by `EVT_RELOAD`); R4
checks that first, and **if an in-flight write needs an event kind, 6.10
is dropped**, as the owner allowed.

**Not proposed**: a DELAY (dropped, 8 T5); crew injury or morale (no
crew); sensor jamming of its own (`jam` on MASTHEAD); a WANTED flag
(`REP_BAR` and the tracker cover it); a tracker raising ARRIVAL-event
odds (SPEC 23.5.2 makes that roll a pure function of the place).

**State.** 6.1-6.5 and 6.9-6.10 need none. 6.6-6.8 need one new field,
**`RRRN_TALKX`** (4 bytes): `db` bits 0-1 the tracker's lanes, bits 2-3 the
jammed utility slots, bits 4-6 the creditor faction; `db 0`; `dw` the
debt. Per the owner (8 T4) it is laid out properly in the RUN block's
saved part at **REGULUS.SAV v15** rather than squeezed into `RRRN_HOOKS`,
which stays reserved. The offset is fixed in R4 against the RUN block as
it then stands (REGULUS-SHARED-RAM-PLAN may move it).

## 7. Waves and stories (PROPOSED)

Per CLAUDE.md's Testing rule: each wave verifies on the HOST (`make`,
`make regulus`, `make mega`, `rrtalk.py --check`/`--selfcheck`,
`rrenc.py --selfcheck`, `tools/rrbudget.py`'s spans) and NAMES its rows;
the emulator rows run **once, after the last wave**, as one deduplicated
union. Every new check has a **red arm**, a deliberate break that must
turn it red.

### Wave R1 - THE ROLL (BUILT, `RR_ABI` 144: SPEC 20.14)
- [x] SPEC 20.14 written (4.1-4.8 as built). 20.5, 20.9, 20.10, 23.8 and
  24.11 amended: `roll` 3Ch, kind `L`, `PLACE`, conditions 12h-15h,
  `branch` 34h back to reserved.
  **As built, against section 4**: the body is per outcome `db w, db
  nmods`, the mods, its actions, `db 0, db next` - the outcome laid out as
  a choice's tail, so `st_ttake`'s loop runs it - not `w, next, nmods`; a
  mod's D is 1..127 (a signed byte), not 1..255; the key's NODE is outcome
  1's node (the choice's own next), which is what makes PLACE the old
  `branch` (its NODE) exactly; HELPED is said through `st_tleft` bit 4 and
  `st_s_tlrn`, a learn's word's bit and buffer.
- [x] `rrtalk.py`: source, bytes, `roll()` (`roll_weights`, `roll_key`,
  `roll_index`, each doctorable), `ctx_new(jumps=, kills=, tier=,
  force=)`, `--play NAME ... roll=N`, the `--check` rules (each per-choice
  rule run per outcome), the base-odds print; `branch` and `branch_hash`
  removed. `rrenc.py catalogue` writes `a roll` among a talk's outcomes
  (CATALOGUE.md regenerated); `rrplay.py` plays a parley's roll with the
  run's seed, node, lanes and kills.
- [x] TLK (to be merged into STN): `st_troll` (302), `st_tcone` (18, the
  one condition the mods and `st_tconds` share), `st_topnd`'s `L`,
  `st_ttake`'s dispatch, the four conditions, `HELPED`; `st_tbranch`
  removed. `RR_ABI` 143 -> 144. **MEASURED: TLK 17,692 -> 18,118 (+426),
  slot M5 still 18 KB**; the topic store +352 (14,784), `REGULUS.ENC` +282
  (18,068).
- [x] Content on EXISTING ops: PARFED, FEDSPEED, the three bluffs (PARSCW,
  PARGOR, PARMER), KLADUEL, SCWTIP (`takecr` before the roll), SITEDIS,
  EVSAFE; MG2BARGE and MG5CUSTOMS re-authored as `-> ROLL PLACE`.
- [x] Checks:
  - **`rrtalk --selfcheck`**: round trip and the refusals. Red arms: a
    roll not last; a mod that is an action; an outcome op a condition;
    an outcome `take`; outcome 1 all-zero; one outcome.
  - **`t_regulus_talk`**: every outcome of every roll played (`paths()`
    forces each); the pick over all 256 `hi(x)` gives each outcome exactly
    its ceil share, within one of `w x 256 / T`. **PLACE equals the old
    `branch`** on MG2BARGE and MG5CUSTOMS for every HERE, three seeds and
    four lane counts. Red arms: the pick's `<` written `<=`; `PLACE`
    ignored; the help forgotten.
  - **`t_regulus_stn`** (row `regulus-hold-exact`): `st_troll` against
    `rrtalk.roll` over 600 random rolls and states (utilities stock and
    fitted, class, kills, tier, HERE, seed, JUMPS, PLACE, credits, T = 0):
    the picked outcome's actions, the help's bit and words equal. Red arms:
    JUMPS not mixed; a mod's delta never added; T = 0 not picking outcome
    1; a help unsaid; a class's stock utility not fitted; the kills
    uncounted.
  - **`t_regulus_enc`** / `regulus-enc-exact`: the converted chunks round
    trip and the run's RAM still loads (host half run in R1; the row in
    the final pass).

### Wave R2 - HULL, and SHIELD WITH A FIGHT (BUILT, `RR_ABI` 148, `RR_SIMVER` 55: SPEC 12.12, 20.15)
- [x] SPEC 12.12 (the event) and 20.15 (the ops): `RRSL_HURT`, the docked
  write, the floor, the breach by the existing rule, the drain-with-fight
  rule. *As built*: `RRSL_HURT` is SCENE's link bytes 53-54 (hull %,
  shields %), the spare after `RRSL_INTEL`, so `RRSL_SIZE` stays 70.
- [x] `rrsim` (`EVT_HURT` 16, `apply_hurt`, `system_fight`'s `hurt=`);
  FLT's `fl_hlink`/`fl_hurt` (take, record, apply, before `fl_tlink`);
  SHL's black box writes it; STN's `hurt`, `drain` and the word. (`rrnav`
  needed nothing: it replays through `rrsim.apply_event`.)
- [x] Content: EVMINES (a roll: clean, `hurt 10`, `hurt 25`; MASTHEAD
  shifts it), EVSTORM's punch (clean, `hurt 15`), PARSCW's NO DEAL third
  outcome AMBUSHED (`drain 100; fight`). EVLOCKER's trap was left for the
  balance pass (content modest).
- [x] Checks:
  - **`t_regulus_sim`**: `hurt-wren-s1.rrc` replays to its CRC. Red arms:
    the floor removed (hull 0); the event applied a tick late.
  - **`t_regulus_civil`** (not `t_regulus_talk`, where FLT is): `fl_hlink`
    against `apply_hurt` and `ring_events`; red arm the floor's `dec`.
  - **`t_regulus_stn`** (where the engine is): docked `hurt` writes the
    record, in flight only the link. Red arm: an in-flight record write.
  - **`--check`** refuses `hurt` before a reachable `dock`, and `drain` with
    no `fight`. Red arms: a fixture with each, passing.

### Wave R3 - LOSE, STANDING, CREDITS (BUILT, `RR_ABI` 148: SPEC 20.15)
- [x] `lose` with its floors and the mission-goods skip; `rep SPK`; the
  strip's words (`NAME -n`, `NOTHING TO LOSE`, `STANDING -n`). `takecr`
  exists; a FORCED loss is `takecr` in a roll's outcome (`--check` asks
  `ifcr` of the choice's own ops only). `SFUEL` (0FCh) is a resource of
  `lose`'s alone.
- [x] Content: EVMINES' lane (GO AROUND `lose JFUEL 1`), EVSTORM's wait
  (`lose SFUEL 3`), FEDSPEED's CONTEMPT (`takecr $0; rep SPK -1`).
  EVLOCKER's spoiled medicine and GORDRILL were left for the balance pass.
- [x] Checks:
  - **`rrtalk --selfcheck`**: `lose` takes what is there, `NOTHING TO LOSE`
    on an empty hold, JFUEL stops at 1 lane, SFUEL at 2; `lose MCARGO`
    refused. Red arms: the JFUEL floor removed strands a fixture run; `lose
    MCARGO` passes.
  - **`t_regulus_stn`**: `lose` against the reference over random holds that
    include `I_MSN` crates, CRATE and EFFECTS. Red arm: the engine's skip
    removed takes a crate; either floor removed.

### Wave R4 - TRACKER, JAM, then DEBT, STOLEN, AMMUNITION (BUILT, `RR_ABI` 149, `RR_SIMVER` 56, REGULUS.SAV v15: SPEC 12.13, 20.16)
- [x] `RRRN_TALKX` at v15 (4 bytes at 730, the saved part 730 -> 734);
  SPEC 20.16.6 and 24.3 amended.
- [x] TRACKER, JAM, DEBT, `pinch` (with the corpus count), `unrack`.
  *As built, against the story above*: the tracker CLEARS ON LEAVING THE
  SYSTEM (section 9.1), at a lane's arrival, not after 2 crossings - it is
  NAV's odds byte's bit 7, x5/4 after the fit's (`RR_SIMVER` 56: a rule,
  not an event kind). Neither the tracker nor the jam has a sim EVENT
  (5's kinds 3 and 4 were not needed): a talk in flight writes NAV's odds
  bit or FLT's `putil` nibble and marks the segment LOST. Their status is
  on the HOLD panel (`TRK ON`, `JAM` + the utility, section 9), not a HUD
  letter. `unrack` KEPT: the reserve is the ship record's in flight too,
  so it needs no event. The jam's targets are the JAMMABLE utilities
  (SPEC 20.16.2), `jam U|ANY`.
- [x] Content: MERSEER's tracker (a roll), MG5CUSTOMS' TRACKER node,
  EVSTORM's FRIED (`jam ANY`), FEDSPEED's BILL ME (`debt`), ENCPATR's
  SEIZED (`pinch`, the corpus's one) and PAY IN ROUNDS (`unrack 12`).
- [x] Checks, one red arm each:
  - **`t_regulus_save`**: `RRRN_TALKX` survives save and CONTINUE. Red arm:
    the field outside the saved part.
  - **`t_regulus_lanemod`** / **`t_regulus_navmod`**: the tracker gone at
    the arrival (red arm: the mask); its x5/4 (red arm: the test skipped).
  - **`t_regulus_stn`**: a jammed slot not counted by derive (red arm:
    counted) and cleared at the dock (red arm: still set); the debt
    collected once and forgiven at `rep -1` (red arms: the creditor kept,
    `ms_rep` gone); `unrack` never reaches zero (red arm: the halving
    removed); `pinch` never a CRATE (red arm: the skip gone); the
    tracker's odds bit in flight (red arm: unset).
  - **`--check`**: a third `pinch` talk refused (red arm: it passes).
- *Bytes*: STN 57,213 -> 58,069 (+856); slot M4 56 -> 57 KB, **PENDING
  THE OWNER'S APPROVAL**. NAV +42, SCR +15. `REGULUS.ENC` +427.

### Wave R5 - the final pass (once)
- [ ] `make`, `make mega`, `make regulusdisk`; `regulus360.img`'s clusters
  reported. *(`make` built and its fast tier passed at R5; `make mega`
  and the clusters are the integration's, not run by R5's agent.)*
- [x] A **new row `regulus-roll`** (`tests/regulusroll.py`, soak, MartyPC on
  CGA, Hercules and VGA, through `os88ui`): a converted PARFED at a forced
  JUMPS, its outcome node equal to `rrtalk.page` with each cell written
  once; EVMINES' SCRAPED, the HUD's hull after the talk equal to
  `rrsim.apply_hurt`. Red arm: JUMPS forced to the other outcome.
  *As built* (2026-12-10, 126 s for the three adapters): PARFED's CONTEST
  IT forced to UPHELD (the rarer, 56 of 256) and EVMINES' THREAD THE
  FIELD to SCRAPED; the draw is `rrtalk.play`'s with the run's seed, HERE,
  JUMPS, kills, ship and standing (an `ifrep` shim reads the guest's
  standing: `rrtalk.cond` answers True with no mission model). "Each cell
  written once" is 20.4's rule as the guest keeps it - each cell once as
  the node's PAPER and once TYPED; the foot `HULL -10%` checked too. Red
  arms seen: ROLLRED=1 (APPEAL: node, page, FIGHT - 8 fails) and ROLLRED=2
  (THREADED: node, page, foot, hull - 10 fails).
- [ ] The union, once: `os88test.py soak -k regulus-roll -k regulus-talk -k
  regulus-feast -k regulus-enc-fifty -k regulus-enc-exact -k
  regulus-hold-exact -k regulus-msn-exact -k t_regulus_talk -k t_regulus_sim
  -k t_regulus_save`. kern_mega legs are the rows' own where they have them.
- [x] CATALOGUE regenerated (byte-identical: R2-R4 kept it current);
  SPEC 23.16.4's "hull damage: not done" and 23.17.4 point here; this
  plan moves to `completed/`.

## 8. Decided (the owner, 2026-12-10)

- **T1 odds: HIDDEN.** *"Since the roll could be 'outcome1' vs 'outcome2'
  and not just 'good outcome, bad outcome' - we'd have to show both
  possible results to be worth showing a percent."* `SHOW`, its ~70 bytes
  and its `--check` rule are gone; the choice's words convey the risk.
- **T2 dice: place-tied, no new stored counter.** Place-tied is "fine and
  free"; a stored counter only makes save-scumming easier, and he is
  indifferent to it. `RRRN_DICE` is dropped; JUMPS is mixed in (4.3).
- **T3: talk damage MAY breach a hold cell** by the existing rule; never
  lethal stays.
- **T4: save versions do not matter** (no saves exist yet): new state is
  laid out properly at REGULUS.SAV v15 (6, State).
- **T5: the second set** is the owner's list (section 6): hull; shield
  drain only with a fight, said in the text; cargo and fuel loss with fuel
  floors and *never* mission cargo; standing; credits; tracker,
  auto-disposing; jam; debt only if cheap; stolen item, rarely; ammunition,
  never to zero. **Delay dropped**: *"it might make missions
  uncompletable"*; the lanes-past rule clears old missions, it does not
  penalise.
- **T6: a fitted utility or perk that helped MAY be named** (`HUSH
  HELPED`). Taken (4.5).
- **T7: the caps are placeholders.**
- **T8 (left to this plan, decided by bytes): `branch` folds into the
  roll** as `PLACE` (4.4): ~20 bytes saved.

## 9. Decided (the owner, 2026-12-10, second round)

1. **The tracker clears on leaving the system** (not after X lanes): *"the
   locals are tracking you, once you leave, they don't get the signal."*
   It needs a STATUS line on the hold screen while it is on.
2. **Jam clears free at the next dock.** It also needs a STATUS line on the
   hold screen while it is on.
3. **Debt is collected once, the rest forgiven at `rep -1`.** Accepted.
