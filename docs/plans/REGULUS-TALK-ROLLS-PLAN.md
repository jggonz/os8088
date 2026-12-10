# REGULUS RUN - TALK ROLLS: a choice with several outcomes, and the minor costs it can land

**Status (2026-12-10): PLAN, not approved.** Nothing here is built. Every
name, op code, offset and number that does not exist in the tree today is
marked **PROPOSED**. Each figure is labelled:
- **MEASURED**: read off this tree (`make BUILD=<scratch> regulus`,
  rrbudget's `rrlayout.inc`, `rrtalk.py --check`, grep);
- **DERIVED**: arithmetic on measured figures;
- **GUESS**: an estimate by analogy with something built.

Where this plan cites `SPEC n`, it means [REGULUS-SPEC](../REGULUS-SPEC.md)
section n. The talk engine is SPEC 20 (with 20.13's requirements, 23.8's
encounter ops and 24.11's mission ops); encounters are SPEC 23 and the
fifty are listed in [regulus-encounters/CATALOGUE.md](regulus-encounters/CATALOGUE.md).

---

## 1. The owner's direction (binding)

The owner, 2026-12-10: *"The first 50 encounters made show a need for a
couple more talk system needs. Make the ability to roll when a choice is
made and have multiple possible outcomes for a dialog choice. Then suggest
more minor 'negative' outcomes that can happen (hull damage; suggest
others. Adding small systems to support them is ok, it's just a plan so
far.)"*

Two standing rules from earlier decisions bind the design:
- *"fuel stranding a choice rather than a die roll"*
  ([REGULUS-OUTSTANDING](REGULUS-OUTSTANDING.md) 1, BALANCED). So no roll
  may take the last lane of jump fuel (section 6.3).
- *"once resolved it can't be redone"* (SPEC 23.5.5). So a roll must not be
  re-rollable by reloading or by reopening a talk (section 4.4).

---

## 2. The talk system TODAY (MEASURED, this tree: `RR_ABI` 143, `RR_SIMVER` 54, REGULUS.SAV v14)

### 2.1 The model and the bytes

A talk is a graph of NODES (SPEC 20.2). A node is one page: a speaker, a
title, paragraphs, and **1-4 CHOICES**. A choice is a LABEL, an OP list,
and ONE next node (or `END`). The source is line-based (`tools/rrtalk.py`'s
docstring):

    choice LABEL [: OP ARGS; OP ARGS ...] -> NODE|END

The compiled choice (SPEC 20.3) is `LABEL\0`, then the ops as `db op,
operands...`, then `db 0`, then `db next` (`RRTK_END` 0FFh). Operand
lengths come from the one table `rrtalk.OPS`. The guest gets them as
`rrtk_olen` in the generated `build/rrgen/rrtalkd.inc`. `st_topnd` steps
over an op by that table, and `st_tskops` steps over a whole choice.

### 2.2 The ops (`rrtalk.OPS`; codes 01h-1Fh are CONDITIONS, 20h and up ACTIONS)

| kind | ops built |
|---|---|
| conditions (grey the choice with a REASON, SPEC 20.4) | `ifcr` 01, `ifcargo` 02, `ifflag`/`ifnot` 03/04, `ifsvc` 05, `has` 06, `room` 07, `iffuel` 08, `ifrep` 0A, `canup` 0B, `canlearn` 0C, `cansite` 0D, `canmsn` 0E, `ifboard` 11 |
| the run's purse and hold | `takecr`/`givecr` 20/21, `takecargo` 22, `take`/`give` 29/2A (RESOURCES: items, `CR`, `JFUEL`, `MCARGO`; `need` = `has` + `take`), `upgrade` 36 |
| fuel | `takefuel`/`givefuel` 2B/2C (subspace, SPEC 23.16.3), `fillsub` 39 (ends) |
| flags, places, knowledge | `set`/`clear` 23/24, `greet` 25, `learn` 38, `site` 37 |
| outcomes that END the talk | `dock` 26, `fight` 27, `leave` 28 (`EVT_TALK` 1/2 through `RRSL_TALK`), `fillsub` (`EVT_TALK` 3) |
| missions and standing | `mission` 31, `mstep` 32, `rep` 30, `board` 3A, `unbar` 3B |
| chance | `branch P NODE` 34: goes to NODE when `hi(in_hash(HERE << 8 \| NODE)) < P` (SPEC 24.11) |
| reserved, no guest code | `ifplace` 09, `setplace` 2D, `note` 2E, `repair` 2F, `spawn` 33, `unlock` 35 |

Free codes: conditions **12h-1Fh**, actions **3Ch on** (SPEC 24.11).

### 2.3 How a choice runs (`apps/regulus/rrtalk.inc`, TLK)

When a node is drawn, `st_tconds` tests each choice's conditions. A
failing condition greys the choice with its reason. When the player takes
a choice, `st_ttake` runs it:
1. `st_tchp` finds the choice.
2. `st_tconds` passes.
3. `st_tgoto` is set to `RRTK_END` and `st_tleft` to 0.
4. Each action runs through `st_tact`. A carry-set return means an
   outcome that ends the talk: `st_tfin` writes `RRTB_OUT` and, for
   fight/leave/fill, `RRSL_TALK`.
5. The next node is `st_tgoto`, if a `branch` set it, else the choice's
   own. `st_tdraw` draws it. Then, from `st_tleft`'s bits, the foot strip
   may say something: `SHIP FULL: SOME LEFT`, `UPGRADE AT ITS MAX`, or a
   learn.

**Why `branch` is not a roll.** `branch` changes only WHERE the talk goes.
Every action written after it still runs, so its two paths cannot have
different costs. Its draw is a pure function of the place. A talk met
twice at the same node (a faction PARLEY, a station's re-hail, a
mission's STEP talk) therefore takes the same path every time. Today
it is used twice: `MG2BARGE` (`apps/regulus/art/encounters/missions.txt:110`,
SEARCH THE HOLD) and `MG5CUSTOMS` (`missions.txt:366`, the scan). Both are
right for it: each asks a question whose answer is a FACT about the place.

### 2.4 Where it lives and what it costs (MEASURED)

| what | figure |
|---|---|
| TLK, slot M5 (SPEC 19.13.2): the engine, its pages, the board | `rrtlk` **17,692** bytes (image + bss, rrbudget). `RRS_M5_KB` **18**, so **740 bytes idle**. `rrtlk.bin` 17,524 |
| STN (slot M4), STC (M6), FLT (W1) | 39,565 / 7,213 / 25,696 |
| a station's or a parley's talk | the topic store (`RR_TOPICS_KB` 15, 14,432 bytes in RAM) |
| an encounter's talk | `REGULUS.ENC`'s chunks, decoded into THE RUN'S RAM (SPEC 23.6.4, 17,488-byte budget) |
| `rrtalk.py --check` | 11 STORY talks, 16 nodes, 2,135 bytes. A node is about 24 bytes of structure plus its words (SPEC 20.3) |
| `REGULUS.O88` | 257,370 bytes packed. `regulus360.img` 253 of 354 clusters (SPEC 23.17.1) |
| the RUN block's reserved bytes | `RRRN_HOOKS` (279), **5 bytes**. Grep finds no reader or writer |
| the link | `RRSL_SIZE` 70 |

### 2.5 State a roll's ODDS can honestly read (there are no skills and no crew)

| state | where | already read by a talk? |
|---|---|---|
| standing with each faction, -16..+15 | `RRRN_STAND` (SPEC 24.10) | yes, `ifrep F N` |
| credits, the hold's goods and things, jump and subspace fuel | `RRRN_CREDITS`, `RRRN_HOLD`, `RRSH_JFUEL`, `RRSH_SFUEL` | yes, `has`, `ifcr`, `ifcargo`, `iffuel` |
| the fitted UTILITIES (HUSH, WARHORN, MASTHEAD, TUSK, HAUBERK, ... and the PERKS, which are utilities fitted at the start: `rrship` CATALOGUE `OP_UTIL`) | `RRSH_UTIL` x2 | no |
| the ship's class | `RRSH_CLASS` | no |
| the hull as a share of its maximum | `RRSH_HULL` (docked). In flight, FLT's block is the truth (SPEC 20.13.1) | no |
| kills this run, lanes crossed | `RRRN_KILLS`, `RRRN_JUMPS` | no |
| the node's danger tier | `RRRN_NODES` byte 2 (tier), as `ms_scale` reads it | no |
| talk flags | `RRRN_TFLAGS` | yes, `ifflag` |

There is **no crew and no pilot skill**. A run has one pilot, and the pilot
only picks the portrait and the start (SPEC 18.22, `RRST_NPIL`). This plan
does not invent either. Crew injury and morale are therefore not
proposed (section 6.6).

### 2.6 What the fifty wanted (read off the sources)

These talks needed a gamble and wrote around it:

| talk | where | today | what a roll would say |
|---|---|---|---|
| `EVMINES` | `encounters/debris.txt:19` | THREAD THE FIELD costs 3 fuel and always succeeds | clean / scraped (hull) / holed (hull + more fuel); MASTHEAD helps |
| `EVSTORM` | `encounters/skies.txt:142-143` | PUNCH THROUGH costs fuel. WAIT IT OUT says it "will cost time" but costs nothing | punch: fuel, sometimes a shield-and-hull hit. Wait: a delay that has teeth (6.5) |
| `EVLOCKER` | `encounters/debris.txt:61` | OPEN THE LOCKER always gives 3 MEDICINE | medicine / half spoiled / a booby-trap (hull) |
| `EVSAFE` | `encounters/debris.txt:80` | TAKE THE BOX always gives a REPRIEVE | the box / an empty box |
| `GORDRILL` | `encounters/mine.txt:18` | TAKE IT AS SCRAP has no consequence, though the tag says *FINDERS ARE NOT KEEPERS* | unseen / seen: `rep GORSE -1` |
| `FEDSPEED` | `encounters/tolls.txt:73` | THE SIGN IS HIDDEN always costs more | sometimes the fine is waived; `ifrep FEDS` raises the odds |
| `PARFED` | `talks/parley.txt:57`, `:68` | CONTEST IT always ends *APPEAL DENIED* and a fight | upheld (leave) / denied (fight); standing helps |
| `PARSCW`, `PARGOR`, `PARMER` | `talks/parley.txt:89`, `:121`, `:152` | NO DEAL / REFUSE / I WILL NOT MOVE always fight | a BLUFF: they leave or engage; kills, class and tier move the odds |
| `SCWTIP` | `encounters/local9.txt:50` | BUY THE BEARING always charts a stash | a stash / a stale bearing (credits gone) |
| `MERSEER` | `encounters/guild.txt:69` | I'LL RISK IT ends the talk | *"PROFIT. OR PERIL. THE READING WAS SMUDGED"*: a learn or a tracker (6.7) |
| `KLADUEL` | `encounters/hall.txt:73` | WE DUEL always fights | the Klang sometimes accept a boast (kills) and leave |
| `SITEDIS` | `talks/sites.txt:58` | HELP always saves them | saved / too late (the medicine spent, no reward) |

Twelve talks out of about seventy want a roll. None of them needs more
than three outcomes.

---

## 3. The design in one paragraph

A choice can end in **`-> ROLL`** instead of a node. Under it, two to four
**`roll`** lines follow, one for each OUTCOME. An outcome has:
- a base WEIGHT (0..255);
- up to two MODIFIERS, each "+/-D when CONDITION holds", where the
  condition is one of the existing condition ops (or one of four new ones);
- its own ACTION list;
- its own NEXT node.

When the choice is taken, its own conditions and actions run first. Then
TLK works out each outcome's effective weight and draws one byte from
**THE RUN'S DICE**: the existing `in_hash` of the place and node, XORed
with a saved per-run counter. It picks an outcome, runs that outcome's
actions, and goes to its node. The draw is a run-block fact, like a
purchase. Anything that moves the simulation goes through an event, as
`fight`/`leave` already do. The black box therefore replays the OUTCOME,
never the draw. Odds are hidden by default; one flag shows the first
outcome's chance in the choice's row (an owner decision, 8.1).

---

## 4. THE ROLL (PROPOSED)

### 4.1 Authoring

    choice THREAD THE FIELD : takefuel 3 -> ROLL
    roll 50 -> THREADED
    roll 35 [-20 fitted MASTHEAD] : hurt 10 -> SCRAPED
    roll 15 [-10 fitted MASTHEAD] : hurt 20; lose JFUEL 1 -> HOLED

    choice CONTEST IT -> ROLL SHOW
    roll 20 [+30 ifrep FEDS 4] [+10 ifrep FEDS 8] : leave -> UPHELD
    roll 80 : rep FEDS -1 -> DENIED

- `-> ROLL [SHOW]` ends the choice line. The next 2..4 lines must be `roll`
  lines.
- `roll W [MOD]... [: OPS] -> NODE|END`:
  - `W` is 0..255.
  - A MOD is `[+D COND ARGS]` or `[-D COND ARGS]`, with D 1..255 and at
    most two per outcome. COND is any CONDITION op (01h-1Fh, with its
    source arguments) or a `need`'s `has`.
  - OPS are ACTIONS only.
  - An outcome's ops may END the talk (`fight`, `leave`, `dock`,
    `fillsub`), exactly as a choice's may.
- The choice's own ops (before `->`) keep today's meaning. Its CONDITIONS
  grey it. Its ACTIONS run BEFORE the roll, whatever the outcome (the fuel
  spent to try).
- **Outcome 1 is the "intended" one.** `SHOW` reports its chance (8.1),
  and an all-zero roll falls to it (4.3).

### 4.2 The bytes (PROPOSED; `rrtalk.compile`)

One new ACTION, **`roll` 3Ch**, with a new operand kind **`L`** (a length
byte, then that many bytes of body). It is the LAST op of the choice
(`--check`). The choice keeps its `db 0, db next` tail, with next =
outcome 1's node, so that any reader which ignores the roll still has a
legal edge.

| bytes | what |
|---|---|
| `db 3Ch, db len` | the op and the body's length (body at most 255) |
| `db n \| flags` | n = 2..4 outcomes. Bit 7 is `SHOW` |
| per outcome: `db weight, db next, db nmods` | the base weight, its node (`RRTK_END` 0FFh), modifiers 0..2 |
| per mod: `db delta, cond op bytes` | delta is signed (-128..+127 after the clamp, `--check`). The condition is `db op` plus its normal operands (`rrtk_olen`) |
| the outcome's actions, `db 0` | as a choice's |

The EVMINES example above costs **27 bytes** of roll, where the choice's
ops are 4 bytes today (DERIVED). Each outcome node adds about **24 bytes
of structure plus its words** (SPEC 20.3). Twelve converted talks at about
two new nodes each come to about **12 x (27 + 2 x 150) = 3.9 KB** across
the topic store and `REGULUS.ENC` (GUESS: 150 bytes for a short page's
words). The topic store's KB rounding and `regulus360.img`'s 101 free
clusters both absorb that. It is still bytes, and the wave reports them.

### 4.3 The draw and the pick (NORMATIVE in `rrtalk.roll`; PROPOSED)

    w[i] = clamp(base[i] + sum(delta of each mod of i whose COND holds), 0, 255)
    T    = sum(w)                                    (0 .. 1020)
    x    = in_hash((HERE << 8 | NODE) XOR (DICE x 9E37h))   ; HERE = RRRN_NODE,
                                                     ; NODE = this node's id,
                                                     ; DICE = RRRN_DICE
    t    = (hi(x) x T) >> 8                          (0 .. T-1)
    pick the first i with t < w[0] + .. + w[i];  T = 0 -> outcome 1
    DICE = (DICE + 1) & 0FFh

`in_hash` is the one routine `branch`, the board and the intel already use
(`apps/regulus/rrhops.inc`: one LCG step of `rrgal.mix(gseed, b)`). The
modifiers' conditions are tested by the existing `st_tcond`, with the same
operand decoding (`st_tdx`). An outcome's actions then run through the
existing `st_tact` loop, and its node becomes `st_tgoto`.

### 4.4 Determinism, the save and the black box

- **THE RUN'S DICE, `RRRN_DICE`** is PROPOSED as byte 279, the first of
  the five reserved `RRRN_HOOKS` bytes. The hooks move to 280-283. It
  starts at 0 in a new run and is saved with the run.
- A roll is a function of saved state: gseed, HERE, NODE, DICE and the
  modifiers' state. So:
  - CONTINUE from a save rolls the same at the same point.
  - Reopening a station's talk without saving, and quitting before a
    save, both roll the same again.
  - A PARLEY met again later rolls fresh, because DICE moved.
  - An encounter cannot be re-rolled anyway: its place is resolved at
    the fire (SPEC 23.5.5).
- **The draw never enters a recording.** A talk runs in mode HOLD,
  outside the tick. Its run-block edits are not events (SPEC 20.9), and an
  encounter's segment is LOST from the fire (SPEC 23.5.7). What a roll's
  outcome does to the SIMULATION rides the events that already carry
  talk outcomes (`EVT_TALK` for fight/leave), or the one new event in
  section 5. The recording replays the outcome and never re-draws.
- **Versions.**
  - The roll alone moves **`RR_ABI`** only, by one step: a new op, a new
    operand kind in `rrtalkd.inc`, and a run-block field.
  - It moves **no `RR_SIMVER`**: no tick rule changes.
  - It moves **no `GENVER`**: the galaxy is untouched.
  - It moves **no save version**: the byte was reserved, saved and zero,
    so an older save reads DICE 0.
  - `RR_SIMVER` moves once, in the wave that builds hull damage (5.1).
- **`branch` stays.** It answers a FACT about a place (the barge's hidden
  panel is there or it is not). The roll answers LUCK. `--check` keeps
  both.

### 4.5 The engine (TLK, slot M5; GUESS by analogy with SPEC 20.13's measured spans)

| routine | what | bytes |
|---|---|---|
| `st_topnd` | operand kind `L`: `rrtk_olen` 0FFh means "a length byte follows" | +10 |
| `st_troll` (new) | the weight loop with each mod's `st_tcond`, T, `in_hash`, the multiply and pick, DICE | ~150 |
| `st_ttake` | after `st_tact` returns from a roll, continue the action loop at the outcome's ops | +14 |
| `st_tch1` | `SHOW`: `" (NN%)"` after the label, in the same `st_tput` run | ~70 |
| the four new conditions (4.6) | `fitted`, `ifclass`, `iftier`, `ifkills` | ~60 |
| **total** | | **~300 (230 without `SHOW`)** |

The 740 idle bytes absorb it, but the measure is the bytes, not the KB
rung. The wave reports the span of each routine (`rrbudget`, `os88rdiff`).
Nothing is kernel-dependent: TLK is a package module, so kern_mega carries
the same bytes, and nothing here needs a `PKG_MEGA` arm.

### 4.6 Four new CONDITIONS for modifiers (PROPOSED; usable as plain conditions too)

| op | code | operands | true when | reason when it greys |
|---|---|---|---|---|
| `fitted U` | 12h | u (a UTILITY id by name) | `RRSH_UTIL` holds U in either slot (stock fits included, via `rrship.util_ids`) | `NOT FITTED` |
| `ifclass C` | 13h | b (a class by name) | `RRSH_CLASS` is C | `WRONG SHIP` |
| `iftier N` | 14h | b | HERE's danger tier >= N | `NOT HERE` (existing) |
| `ifkills N` | 15h | v | `RRRN_KILLS` >= N | `NOT NOW` (existing) |

A PERK *is* a fitted utility, so `fitted HUSH` also covers "picked the HUSH
perk". `ifhull` is left out of the first wave: in flight, FLT's block holds
the hull, and TLK cannot read it without a link field (section 5.1 adds
one only for writing).

### 4.7 The reference and `--check` (`tools/rrtalk.py`)

- `parse_ops` / `compile` learn `-> ROLL [SHOW]`, `roll` lines and `[...]`
  mods. `play()` takes a `dice=` (a run's state). `--play NAME 1 roll=2`
  forces an outcome. `--show` prints every outcome's page.
- **`--check` refuses**:
  - a roll that is not the choice's last op, or that has fewer than 2 or
    more than 4 outcomes;
  - a mod that is not a condition;
  - an outcome op that is a condition;
  - outcome 1 with base 0 and no positive mod;
  - an outcome `take` with no `has` of its own (write `lose`, 6.3), since
    an outcome cannot be greyed;
  - an outcome that ends the talk while giving an item, unless the CHOICE
    carries the `room` (20.13.1's rule, per outcome);
  - a body over 255 bytes;
  - `SHOW` whose label plus `" (NN%)"` passes 23 cells.
- Every outcome's node is an edge of the graph walk. **`--check` prints
  each roll's base distribution** beside the byte table.
- **`rrenc.py catalogue`** writes `roll: <outcome kinds>` in the outcomes
  column.
- The playbot (`tools/rrplay.py`) plays rolls through `rrtalk.roll`, so
  the balance numbers see the costs.

### 4.8 The page (SPEC 20.4; every adapter)

- **No new drawing.** The outcome's node draws as any node does.
- `SHOW` puts its suffix in the label's own run, so each pixel is still
  written once. That applies on CGA mode 0Dh's 25-cell column, Hercules'
  42 and VGA's, and a greyed row keeps `A_GREY`'s checker on 1bpp.
- The figure shown is the one the pick will use. Conditions are tested at
  draw time, and nothing moves between the draw and Enter (mode HOLD).
- A negative outcome SAYS itself in the foot strip of the node it goes to,
  through `st_tleft`'s next bits, exactly as `SHIP FULL: SOME LEFT` does
  (section 6). The strip's 20 cells bound every phrase: `HULL -20%`,
  `3 FOOD LOST`, `1 LANE OF FUEL LOST`, `MISSIONS DELAYED 2`.

---

## 5. The one new simulation path (PROPOSED)

### 5.1 `EVT_HURT` (id 16, 2 bytes: `db kind, db amount`)

Hull and shield damage happen to FLT's block in flight. SPEC 23.16.4 is
right that a talk cannot write that block. So damage goes the way a talk
outcome already reaches the simulation:
1. TLK adds to a new link field, **`RRSL_HURT`** (2 bytes: kind and
   amount, saturating; `RRSL_SIZE` 70 -> 72).
2. FLT's next tick takes it as it takes `RRSL_TALK`: it records
   `EVT_HURT` and applies `rrsim.apply_hurt`.

| kind | applies |
|---|---|
| 1 HULL | `hull -= min(amount% x hull_max / 100, hull - 1)`: **never lethal**. SCR's `nv_breach` then breaches by the existing rule (SPEC 19.5.1) on the next SYSTEM frame |
| 2 SHIELD | `shield -= amount% x shield_max / 100` (floor 0). Recharges free, so it bites only before a `fight` |
| 3.. | reserved for the second set (6.7-6.9) |

- **Docked** (`RRRN_DOCK` non-zero), the ship record is ahead of the
  flight (SPEC 20.13.1). TLK writes `RRSH_HULL` directly, with the same
  floor, as REPAIRS writes it upward. SHIELD docked is a no-op.
- `--check` refuses `hurt` in a talk that can reach `dock` after it.
  Otherwise a pending link value would be dropped at the mode change.
- Ordering: when `fight` ends the same choice, FLT records `EVT_HURT`
  before `EVT_TALK` in the same tick. You are ambushed already damaged.
- **`RR_SIMVER` 54 -> 55**, by precedent: `EVT_TALK` 38, `EVT_SALVAGE` 39,
  `EVT_PODBACK` 45 and `fillsub` 53 each stepped it. No existing
  recording's ticks move, because none carries id 16. A new recording,
  `tests/regulus/hurt-wren-s1.rrc`, pins it.
- **Bytes (GUESS)**:
  - FLT +45 (`fl_tlink` takes and records, the apply);
  - TLK +40 (the op, the docked branch, the foot);
  - `rrsim` the apply and its hook.

---

## 6. MINOR NEGATIVE OUTCOMES (PROPOSED)

**What "minor" means here**, as a rule `--check` and review hold:
- The cost is recoverable at the next dock for less than about one
  encounter's reward at that tier (`ms_scale`'s V0).
- It is never lethal.
- It never strands the run (jump fuel stays at 1 lane or more).
- It never soft-locks: a fine can always be paid or worked off.
- It is always SAID in the strip.

Severity sits in the op's amount, and each op has a source-level cap.

| # | outcome | op (PROPOSED) | rides on | new state | bytes (GUESS) | save | the player sees | cap |
|---|---|---|---|---|---|---|---|---|
| 6.1 | **HULL DAMAGE** | `hurt N` 3Dh (N% of max, 1..30) | 5.1's event; the existing breach and REPAIRS (2 CR a point, SPEC 19.5) | none (hull is saved) | TLK 40, FLT 45 | - | `HULL -N%`, then the HUD's hull bar; a breach note if it crosses a threshold | 30% |
| 6.2 | **SHIELD DRAIN** | `drain N` 3Eh | 5.1, kind 2 | none | TLK 12, FLT 15 | - | `SHIELDS DOWN`. Pairs with an outcome's `fight` (an ambush) | 100% |
| 6.3 | **CARGO OR FUEL LOST** (spoiled, jettisoned, a leak) | `lose RES N` 3Fh: `take` with a floor - as many as held, up to N, no `has` needed; `lose JFUEL` stops at 1 lane | `st_tgood`'s take (bare first, SPEC 20.13.1); `RRSL_PSTAT` for the mass; `takefuel` for subspace | none | TLK 35 | - | `3 FOOD LOST`, `1 LANE OF FUEL LOST`, `NOTHING TO LOSE` | goods 999, things 1, JFUEL leaves 1 |
| 6.4 | **STANDING LOSS** | existing `rep F -D`, plus `F` = `SPK` (0FFh): the speaker's faction (the station's, the pilot's, the encounter's `ER_SFAC`) | `RRRN_STAND`, prices and BARRED (SPEC 24.10) | none | TLK 15 (the `SPK` resolve) | - | `STANDING: FEDS -1` (the strip; it is silent today) | -2 a roll |
| 6.5 | **A DELAY** (the cost EVSTORM promises) | `delay N` 40h: every open CROSS-SYSTEM mission's `ML_LANES` less N (floor 1; NAV's arrival lapses it as now) | the missions' lapse count (SPEC 24.7) | none | TLK 35 | - | `MISSIONS DELAYED N`. With no mission open: `NO TIME LOST` | 3 |
| 6.6 | **A FINE YOU CANNOT REFUSE** | existing `takecr` (floors at 0) | - | none | 0 | - | the text names the figure | `$0` |
| 6.7 | **A TRACKER ON THE HULL** | `track` 41h, `untrack` 42h | NAV's interception `odds` byte (SPEC 17.8, 12.7.12: WARHORN's x5/4 path). In flight, 5.1's event kind 3 | 1 bit of `RRRN_TFX` (PROPOSED, byte 280) | NAV 25, TLK 20, STN REPAIRS row 50 | - | the HUD's status letter `T`; REPAIRS offers SWEEP for a fee; a Local 9 talk sells one | - |
| 6.8 | **A UTILITY KNOCKED OFFLINE** until repaired | `jam SLOT` 43h | derive skips the slot (`rrderive.inc`: HAUBERK, QUIVER, SQUIRE, MANTLE). NAV's terms (HUSH, WARHORN, MASTHEAD, GLEANER) are read at the launch. FLT's active ones (event kind 4) | 2 bits of `RRRN_TFX` | derive 15 (paid in each includer), TLK 25, STN REPAIRS 50, OUTFIT/HUD `OFF` 30, FLT 30 | - | `MASTHEAD OFFLINE`; OUTFIT shows the slot `OFF`; REPAIRS fixes it | until a dock |
| 6.9 | **A DEBT** (fined, cannot pay) | `debt v` 44h | collected at the next dock at a station of that faction: `min(credits, debt)`, the rest left owing and `rep -1` (the BARRED door, SPEC 24.10, `st_mbar`) | `RRRN_DEBT` dw + creditor nibble in `RRRN_TFX` | TLK 25, STN 80 | - | the station's foot `DEBT 120 CR`; the log page's last row | V0 |
| 6.10 | **AN ITEM STOLEN** | `pinch` 45h: the most valuable UNFITTED thing in the hold (the armoury's instance first; `rrship.up_value`) | `st_tgood`'s take by rank, reversed | none | TLK 40 | - | `TUSK STOLEN` | 1 thing |
| 6.11 | **AMMUNITION LOST** | `unrack` 46h: the ALT mount's ready rack emptied (the reserve stays); flares to 0 | docked: the record. In flight: 5.1, kind 5 (as `EVT_RELOAD`'s racks) | none | TLK 20, FLT 20 | - | `RACK JAMMED: 0 READY` | the rack, never the reserve |

**Not proposed.**
- **Crew injury and morale**: there is no crew (2.5).
- **Sensor jamming** as a system of its own: it is `jam` on MASTHEAD
  (6.8).
- **A WANTED flag** separate from standing: standing at `REP_BAR` already
  bars docking, and 6.7's tracker is the "they know where you are" half.
- **Raising ARRIVAL-event odds** with a tracker: SPEC 23.5.2 makes the
  arrival roll a pure function of the place, and the owner's
  "resolved"/repeat rules lean on that.

**State.**
- 6.1-6.6 need nothing new.
- 6.7-6.9 need the PROPOSED byte `RRRN_TFX` (280: bit 0 tracker, bits 1-2
  the jammed utility slots, bits 4-6 the debt's creditor faction) and
  `RRRN_DEBT` (281-282, a dw).
- With `RRRN_DICE` (279) that is four of the five reserved `RRRN_HOOKS`
  bytes, with **one left (283)**. Spending reserved bytes moves no save
  version (4.4). The alternative is to append to the saved part at
  REGULUS.SAV v15 (an owner decision, 8.4).

**RECOMMENDED FIRST SET: 6.1 HULL, 6.3 LOSE, 6.4 the speaker's STANDING,
6.5 DELAY** (and 6.2, which costs about 27 bytes on 6.1's event). Together
they cover the twelve talks of 2.6:

| talk | outcomes |
|---|---|
| EVMINES | hurt, lose JFUEL |
| EVSTORM | drain + hurt; delay |
| EVLOCKER | lose MEDICINE / hurt |
| GORDRILL | rep SPK |
| FEDSPEED, PARFED | rep, leave/fight |
| the bluffs | leave/fight |
| SCWTIP, SITEDIS, EVSAFE | the outcome's absence (no give) |
| MERSEER | learn / nothing |

They need one event and no new run state but the dice. Total, about
**TLK +430, FLT +60** (GUESS; 4.5 + 5.1 + 6.1-6.5).

The second set, **6.7 TRACKER, 6.8 JAM, 6.9 DEBT**, is the richer one.
Each needs a small system (state, a REPAIRS row, a HUD or OUTFIT mark) and
touches STN or NAV. 6.10 and 6.11 are cheap but thin. Take them when a
talk asks.

---

## 7. Waves and stories (PROPOSED)

Per CLAUDE.md's Testing rule:
- Each wave verifies on the HOST: `make`, `make regulus`, `make mega`,
  `rrtalk.py --check`/`--selfcheck`, `rrenc.py --selfcheck`, and the
  `tools/rrbudget.py` spans.
- Each wave NAMES its rows.
- The emulator rows run **once, after the last wave**, as one deduplicated
  `os88test.py soak -k ...` union.
- Every new check has a **red arm**, a deliberate break that must turn it
  red.

### Wave R1 - THE ROLL (no new negatives)
- [ ] SPEC 20.14 written first: 4.1-4.8 pinned. 20.5, 23.8 and 24.11's
      tables amended (`roll` 3Ch, kind `L`, conditions 12h-15h,
      `RRRN_DICE`).
- [ ] `rrtalk.py`: the source, the bytes, `roll()`, `play(dice=)`, the
      `--check` rules, the distribution print. `rrenc.py catalogue`'s
      `roll:` column.
- [ ] TLK: `st_troll`, `st_topnd`'s `L`, `st_ttake`'s continue, `SHOW`, the
      four conditions. `rrabi.inc`: `RRRN_DICE`. `RR_ABI` 143 -> 144.
- [ ] Content using only EXISTING ops:
      - PARFED's CONTEST IT (`ifrep FEDS` mods);
      - FEDSPEED's SIGN;
      - the three bluffs (`ifkills`, `ifclass`, `iftier` mods; leave or
        fight);
      - KLADUEL's boast;
      - SCWTIP, SITEDIS, EVSAFE (the empty outcome).
- [ ] Checks:
      - **`rrtalk --selfcheck`**: parse/compile round trip, every refusal
        of 4.7. Red arms: a roll not last, a mod that is an action, an
        outcome `take` with no `has`, outcome 1 all-zero.
      - **`t_regulus_talk`** (row `t_regulus_talk`): each converted talk
        played on every outcome forced. The pick over all 256 `hi(x)`
        values gives each outcome exactly its `w x 256 / T` share, by
        counting (no sampling). Red arm: the pick's `<` written `<=`.
      - **`t_regulus_stn`** (row `regulus-hold-exact`, which holds the
        assembled engine to the reference): `st_troll` against
        `rrtalk.roll` over 600 random states (standing, utilities,
        class, kills, tier, HERE, NODE, DICE). The outcome index, DICE
        after, and the outcome's actions applied must all be equal. Red
        arms: DICE not advanced; a mod tested against the wrong outcome;
        T = 0 not picking outcome 1.
      - **`t_regulus_save`**: DICE survives save and CONTINUE. Red arm:
        the byte outside the saved part.
      - **`t_regulus_enc`** / `regulus-enc-exact`: the converted
        encounter chunks round trip, and THE RUN'S RAM still loads within
        17,488 bytes.

### Wave R2 - HULL AND SHIELD (`EVT_HURT`, `RR_SIMVER` 55)
- [ ] SPEC 20.14 and 17.14 amended: the event, `RRSL_HURT`, the docked
      write, the floor.
- [ ] `rrsim` (`EVT_HURT`, `apply_hurt`), `rrnav`'s hook. FLT: take,
      record, apply. TLK: `hurt`, `drain`, the strip.
- [ ] Content: EVMINES, EVLOCKER, EVSTORM's punch.
- [ ] Checks:
      - **`t_regulus_sim`** (row `t_regulus_sim`): `hurt-wren-s1.rrc`
        replays to its CRC. Red arms: the floor removed (a hull of 0);
        the event applied a tick late.
      - **`t_regulus_talk`**: docked hurt writes the record. In flight
        it writes the link, never the record. Red arm: the in-flight
        record write.
      - `--check` refuses `hurt` before a reachable `dock`. Red arm: a
        fixture talk with one.
      - `rrbudget`'s FLT and TLK spans reported.

### Wave R3 - LOSE, STANDING, DELAY
- [ ] `lose` (with JFUEL's floor), `rep SPK`, `delay`. The strip's words.
- [ ] Content: EVMINES' lane, EVLOCKER's spoiled medicine, GORDRILL,
      EVSTORM's wait, MERSEER.
- [ ] Checks:
      - **`rrtalk --selfcheck`**: `lose` takes what is there and says
        `NOTHING TO LOSE` on an empty hold; JFUEL stops at 1 lane. Red
        arm: the floor removed strands a fixture run (`rrship` stranded
        rule).
      - **`t_regulus_stn`**: `lose` against the reference over random
        holds, `delay` against `rrmsn`'s log. Red arm: an in-system
        mission delayed.
      - **`t_regulus_msn`**: a delayed mission lapses at NAV's arrival
        as `rrmsn` says.

### Wave R4 - the second set (the owner picks which of 6.7-6.11)
- [ ] Each one: its SPEC rows, its state byte, its REPAIRS/HUD mark, and
      its own red arm (a tracker not cleared by the sweep; a jammed slot
      still counted by derive; a debt not collected at the dock).

### Wave R5 - the final pass (once)
- [ ] `make`, `make mega`, `make regulusdisk`. `regulus360.img`'s
      clusters reported.
- [ ] A **new row `regulus-roll`** (`tests/regulusroll.py`, soak, MartyPC
      on CGA, Hercules and VGA, through `os88ui`):
      - a converted PARFED taken at a forced DICE: the outcome node and
        the `SHOW` row equal to `rrtalk.page`, each row's cells written
        once;
      - EVMINES' SCRAPED: the HUD's hull after the talk closes equal to
        `rrsim.apply_hurt`.
      Red arm: DICE forced to the other outcome.
- [ ] The union, once:
  `os88test.py soak -k regulus-roll -k regulus-talk -k regulus-feast
  -k regulus-enc-fifty -k regulus-enc-exact -k regulus-hold-exact
  -k regulus-msn-exact -k t_regulus_talk -k t_regulus_sim`. The kern_mega
  legs are the rows' own where they have them.
- [ ] CATALOGUE regenerated. SPEC 23.16.4's "hull damage: not done"
      paragraph and 23.17.4 amended to point here. This plan moves to
      `completed/`.

---

## 8. Open decisions for the owner

1. **Show the odds?**
   - (a) Hidden, the text alone hinting. This is the default here.
   - (b) `SHOW`, per roll, `LABEL (60%)`: outcome 1's chance, with the
     modifiers in it.
   - (c) Words instead of a figure (`LIKELY`, `EVEN`, `RISKY`).

   The recommendation is (a) with (b) available for the gambles the text
   presents as gambles (CONTEST IT, a bluff).
2. **The dice.**
   - The run's counter (4.4, recommended): fresh each roll, not
     re-rollable by reloading.
   - The place hash `branch` uses: a parley at one node always ends the
     same.
   - The run clock: re-rollable by timing.
3. **Can talk damage breach a hold cell?** As proposed, yes, by the
   existing rule, after the talk. It is never lethal. A stricter version
   floors talk damage at the next breach threshold.
4. **Spend `RRRN_HOOKS`** (four of five bytes, no save version), or
   append the second set's state at **REGULUS.SAV v15**?
5. **Which second-set outcomes?** Tracker, jam, debt, stolen item,
   ammunition. Recommended order: TRACKER (the fiction already has one in
   `MG5CUSTOMS`), DEBT, then JAM.
6. **Modifier feedback**: should the result's strip name what helped
   (`HUSH HELPED`, ~60 bytes of TLK), or stay silent?
7. **The caps** of section 6: 30% hull a roll, 3 lanes of delay, -2
   standing a roll, JFUEL's 1-lane floor. These are placeholders under the
   balance pass, like every V0.
8. **`branch`** stays the place-fact chance (recommended). The
   alternative is to retire it into a two-outcome roll.
