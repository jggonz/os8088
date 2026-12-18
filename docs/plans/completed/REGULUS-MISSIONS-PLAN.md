# REGULUS RUN - MISSIONS: the chain, the log and the board

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** BUILT: the chain, the log and the board (SPEC 24), mission sites, standing (24.10) and the later batches written in [regulus-missions/](regulus-missions/); M2, M4 and MS were flown in the owner's two full runs (2026-12-18). Mission-pool headroom and more content are listed in the next round. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status (2026-12-09): APPROVED by the owner with seven decisions (21
below), which override this plan where they differ; the contract is now
[REGULUS-SPEC 24](../../REGULUS-SPEC.md), and the story checklist (22) says
what is built.** The text below is the design as it was approved. Every name,
code, offset and number that does not exist in the tree today is marked
**PROPOSED**. Each figure is labelled:
- **MEASURED**: read off this tree (`make regulus`, rrbudget, the
  prototype below);
- **DERIVED**: arithmetic on measured figures;
- **GUESS**: an estimate by analogy with something built.

This plan is the item [REGULUS-OUTSTANDING 2.A](../REGULUS-OUTSTANDING.md)
(the engine) together with A9 (jump-fuel missions). It builds on things
already built:
- ENCOUNTERS (REGULUS-SPEC 23, [REGULUS-ENCOUNTERS-PLAN.md](REGULUS-ENCOUNTERS-PLAN.md));
- SITES (22);
- INTEL (21.15);
- the talk engine (20);
- the hold (19).

Where this plan cites `SPEC n`, it means REGULUS-SPEC n.

The worked examples are in [regulus-missions/](regulus-missions/): five
missions written in talk source. `tools/rrproto_missions.py` measures
them; it is a design prototype like `tools/rrproto_basetext.py`, and
`make` does not run it.

**Where the contract lives.** Sections 4-6 and 8-12 below are the draft
of a REGULUS-SPEC section **24 "Missions"** (PROPOSED). The draft is here
rather than in REGULUS-SPEC.md, for two reasons:
- REGULUS-SPEC's header says that every section in it is **pinned**, and
  each one names the `RR_ABI` it last changed at. A section full of
  PROPOSED codes would read as a contract that the guest does not keep.
- Its codes would collide in the SPEC's own tables. For example, 23.8
  says `mission`/`mstep` "stay RESERVED".

Wave M1 moves the text into REGULUS-SPEC 24 when it builds the first
piece, and amends 20.5 and 23.8 at the same time.

---

## 1. The owner's direction (binding)

**What a mission is**
- A mission is a CHAIN of encounters: at least 2, most 3-4.
- Some steps are a talk of 2-3 pages.
- Steps are placed at or near the system's defined spots.
- Each step is a HAIL or an EVENT.
- One ship or one big item per encounter.

**Visited bits**
- A place's visited bit means RESOLVED: it cannot be redone.

**The log, givers and factions**
- **Six missions open at a time**: about 2 in-system and 4 cross-system.
- The core loop, and a PAGE of accepted missions showing each one's next
  step, with its target marked on the map.
- Givers are station boards (the MISSIONS row) and talks at sites and
  encounters.
- The giver is the faction of the place that gives the mission. Targets
  are often in a rival's area. Standing (reputation) moves.

**Fuel, cargo and the endgame**
- Fuel scarcity becomes a choice: fuel runs and tanker errands.
- Ejecting mission cargo cancels its mission.
- The ENDGAME mission (one per pilot) spawns on entering REGULUS. This
  system must host it; its content is not part of this plan.

**Writing and content**
- Comedy lives in the writing. There are no comedy ships and no comedy
  props.
- Text budgets are soft.
- Old saves do not matter.
- Sets are rolled at the run's start, and repeats are accepted. No "seen"
  bits unless they are nearly free.

**Costs**
- Count BYTES, not rungs.
- kern_mega is a shipped kernel.
- SHL's slot M1 has 636 idle bytes. The RAM audit's C2 may be cited as an
  option only.
- Planets have no landing.
- Unused models should start being used.

---

## 2. What exists today, and what complicates the design

### 2.1 What exists (MEASURED, this tree)

**Encounter records**
- The 16-byte encounter record (SPEC 23.3).
- Its trigger field `ER_TRIG` holds ROUTE 0, SHORT 1, ARRIVE 2 and DRY 3.
- STEP 4 is RESERVED: `rec_ok` accepts it, and nothing fires it.
- The flags are `EF_PLACED` 08h, `EF_ATONCE` 10h and `EF_CORE` 20h.

**Text sets**
- REGULUS.ENC holds the sets: an 8-byte head, the records, a chunk table,
  and LZB chunks under topic `RRK_ENC` 0FEh.
- A set is read by `RRSV_ENCRD` 31. On kern_mega the read goes through
  the RETURN DOOR, `rr_edload`.
- `roll_sets` and `place_records` choose the run's sets at the run's
  start. A PLACED record's ordinal is resolved at the node's entry
  (`ne_entry`).

**Firing and the recording**
- Firing a record sets the place's bit in `RRRN_VMAP` (RUN block offset
  586, 64 bytes, one word per node).
- That bit is the only record of a resolved place.
- A fire marks the recording segment LOST. `RR_SIMVER` does not move.

**NAV's live state**
- NAV's live encounter state `NE` is 28 bytes at NAV block +132. It sits
  outside the checkpoint CRC.

**Talks**
- A talk page holds 16 rows narrow, or 26 on Hercules.
- A choice label is at most 23 cells.
- The value tokens are `{0}`/`{1}`, and `$0`/`$1` are the record's values.
- `{PLACE}` (05h) names the last `learn`'s node.

**Talk ops**
- RESERVED, with meanings pinned: `mission` 31h, `mstep` 32h, `rep` 30h,
  `ifrep` 0Ah, `ifplace`/`setplace` 09h/2Dh.
- Free codes: 0Eh-1Fh, and 3Ah up.
- `branch` 34h is re-pinned by 23.8 as a PLACE-HASH chance:
  `hash(gseed,node,poi)&255 < P`.

**The INTEL WHERE byte (21.15.3)**
- The byte is `rel<<5|arg`. Its relations are route 0, near N 1,
  faction F 2, goal 3 and here 4; fuel 5 is reserved.
- Relations 6 and 7 are FREE.
- The resolver `in_resolve` (rrintel.inc) is already included in NAV,
  SCR, TLK and STN's stnc.

**Sites (SPEC 22)**
- The SITE TABLE `RRRN_SITES` has 8 records of 6 bytes each and is
  saved.
- Site kinds 1-11 are used; **12-15 are reserved**.
- A site's POI byte 8 is its MODEL, and the map draws a site as a
  diamond (`nv_g_site`).

**The hold (SPEC 19)**
- Item 8 is CRATE: label `MSN`, mass 2, stack 1, `ITF_MISSION`.
- STN's eject already asks "CANCELS ITS MISSION! Y/N" (`st_s_cmsn`).
- The MISSIONS row of the station menu (`M_MISSIONS` 6) is greyed
  "NO MISSIONS YET".

**Factions**
- `rrfac` ids: MERIDIAN 1, GORSE 2, SCALLYWAGS 3, FEDS 4, ORG 5, KLANG 6.
- `rrfac.RELATIONS` exists, but nothing reads it.
- **Standing does not exist.**

**The pilot**
- `RRRN_BG` (RUN block offset 70) is the run's PILOT card, 0..5:
  VANCE, BRAKA, ODA, MOREL, TALIA, ISKRA.
- `sh_nrun3` copies it from `RRST_NPIL` at NEW RUN.

**The REGULUS system**
- Its POIs are fixed: REGULUS 0, KEYSTONE 1 (the end), QUARRY 2,
  TAILINGS 3, LASTPORT 4, WAYMARK 5, SPALL 6.

**Free keys**
- U, V, K, O and L are free on the screens ([REGULUS-KEYMAP.md](REGULUS-KEYMAP.md)).

**Slot idle bytes (MEASURED, `make regulus`, rrbudget):**

| slot | module | idle |
|---|---|---:|
| M1 | SHL | 636 |
| M2 | NAV | 334 |
| M3 | SCR | 643 |
| M4 | STN | 291 |
| M5 | TLK | 82 |
| M6 | STC | 63 |
| - | STATE (10,240) | 6 |
| - | SCENE | 452 |

**The launch claim and other totals (MEASURED)**
- The launch claim plus the spine is 422 of 454 KB: **32 KB of
  headroom**.
- MODELS is full: 41,984 of 41,984.

**The RUN block and the slot record (MEASURED)**
- The RUN block's saved part is 650 bytes.
- The slot record is 1,024 bytes, with the RUN part at 96..745 and the
  checksum at 1022. That leaves **276 free bytes**.
- `SL_VER` is 13.

### 2.2 Complications found in today's code

1. **Trade goods include the crate and the keepsake.** `is_goods`
   (host) and `st_tcargo` (guest) treat items 1..9 (`STN_IGOODS`) as
   trade goods.
   - That range includes CRATE (`ITF_MISSION`) and EFFECTS (`ITF_KEEP`).
   - So a pirate's `takecargo` ("HAND OVER YOUR CARGO") can take a
     mission's crate, and `ifcargo` counts it.
   - **Fix in M1 (PROPOSED):** both skip `ITF_MISSION|ITF_KEEP`. This
     costs about 8 bytes in STN and TLK (GUESS).
   - The fix moves the `rrship` reference, so `regulus-hold-exact` has to
     agree.
2. **One CRATE item cannot tell six missions apart.** PROPOSED: seven
   mission item ids, `I_MSN0..I_MSN6`, one per log slot.
   - The ITEMS lookup maps all seven to CRATE's row, so there are
     0 bytes of table and about 12 bytes of code (GUESS).
   - The ids themselves are an OPEN decision (D7).
3. **A "(NEED ..)" label does not fit.** The row tag is "(NEED n RES)",
   and a resource name is up to 16 characters wide, so labels go over 23
   cells.
   - So MCARGO (below) greys with a FOOT-STRIP reason instead: PROPOSED
     "CARGO NOT ABOARD". It adds nothing to the row.
4. **There is no room for standing where the factions plan put it.**
   - [REGULUS-FACTIONS-PLAN.md](REGULUS-FACTIONS-PLAN.md) 5.6 put a
     6-byte table in `RRRN_HOOKS`.
   - `run_hooks` now has 5 bytes, and 23.6.7 spends one of them.
   - So standing moves into the mission block (5.2).
5. **STATE has 6 idle bytes.** Any mission state grows STATE from 10 KB
   to 11 KB. STATE's size is DERIVED from its contents, so this is a
   1,024-byte step in the claim. The design's own bytes are 80 (5.2).
6. **A ship cannot sit AT a prop place on ARRIVE.** The HELD place is not
   built (`HELD_BUILT` False), and `rec_ok` refuses that case.
   - So a step whose encounter is a ship uses a non-prop class (PLANET,
     SUN, NEBULA, STATION, GATE), or SHORT.
   - A step whose encounter is a big ITEM uses a MISSION SITE (8.3),
     which carries its own model.

---

## 3. What the system does, in plain words

### 3.1 The player's view

**Taking a mission**
- A station's **MISSIONS** row opens the station's **board**: 3 offers,
  and each one opens a short talk.
- A mission can also be offered in the middle of an encounter's talk at
  a site, a planet or a gate. In that case the talk is the offer.
- Accepting puts the mission in your **LOG** (up to 6) and names where
  its first step is.

**Finding the target**
- The target is marked on both maps: a `!` in the system map's list,
  and a diamond on the galaxy map.
- `L` opens the log from the system map, the galaxy map or flight. The
  log shows each mission's next step, the place, the lanes left, and the
  pay.

**Steps**
- Each step is an ENCOUNTER at its place:
  - a hail from a ship;
  - an event at a mission site (a barge, a dead tanker);
  - a talk on docking.
- The step's talk decides what happens next: a later step, done, or
  failed. Factions remember: standing moves with the choices.

**How a mission can end**

| ending | when |
|---|---|
| DONE | you finish it, and are paid |
| FAILED | you chose badly, or let its target die or escape |
| LAPSED | its lane limit ran out |
| CANCELLED | you ejected its cargo |
| ABANDONED | you dropped it from the log |

**Cargo**
- Mission cargo is a crate in the hold. It has mass, takes a hold cell,
  and cannot be sold or stolen.

**The endgame**
- When you enter REGULUS, your pilot's own mission is given at once and
  goes to the top of the log.

### 3.2 Mission TYPES

A mission's type is one byte: it decides the log's verb and the board's
icon letter. The STEPS decide the actual behaviour. Two cells of the
table below are filled in by example:
- *(deliver)* is **m1** (THE SPARE PUMP, GORSE: a crate to a planet in
  this system);
- *(retrieve)* is **m2** (THE AUDITOR'S BAGS, MERIDIAN: bags from a
  barge site, with a rival's ambush on the way home).

| type | PROPOSED id | log verb | typical chain | uses |
|---|---|---|---|---|
| DELIVERY | 1 | DELIVER | a crate given at accept; ARRIVE or DOCK at the target | MCARGO |
| RETRIEVE | 2 | FETCH | ARRIVE at a SITE (pick up); DOCK at the giver | a mission site, a prop model |
| BOUNTY | 3 | HUNT | SHORT/ARRIVE with a FIGHT ship, flag KILL; DOCK to claim | rival space |
| ESCORT/MEET | 4 | MEET | ARRIVE with a CIVIL/HOLD ship; then a GONE step | a civil ship |
| FUEL RUN | 5 | REFUEL | given at a DRY station; collect cells; deliver; paid in JUMP FUEL | JFUEL |
| CHAIN | 6 | (the step's) | 3-4 steps, a branch by choice or by the place's chance | anything |
| SURVEY | 7 | SCAN | ARRIVE at an unvisited place of a class; a `learn` | INTEL |
| ENDGAME | 0 | (the pilot's) | REGULUS's fixed POIs; given on entry | 14 |

### 3.3 STYLES: who gives a mission, and where it goes

| style | giver | where | slots |
|---|---|---|---|
| in-system | a board | WHERE `here`; the 3 lanes of the limit let you leave and come back | about 2 of the 6 |
| cross-system | a board | WHERE `near N`, `faction F`, `rival`, `goal` | about 4 of the 6 |
| encounter-given | a pool encounter's talk (`mission N`) | anything | counts in either group |
| site-given | a site's talk (a SITE record's chunk) | anything | likewise |
| endgame | entering REGULUS (`EF_PLACED` on the header) | REGULUS's POIs | slot 7, of its own |

The 2/4 split is a **board rule** and not a limit on the log. The board
offers 1 in-system and 2 cross-system missions (11.1). Any 6 can be open
at once.

---

## 4. The DEFINITION: where a mission lives, and its records (PROPOSED)

### 4.1 Where definitions live: in the encounter SETS

A mission is **records in an encounter set**: a MISSION header, then its
STEP records, in order.
- Its talks are chunks of the same set, read the way an encounter's are.
- A set may hold encounters and missions together (example m5).

**Why sets:**
- They are already rolled at the run's start (`roll_sets`).
- They are already resident in THE RUN'S RAM, and already read through
  the door on kern_mega.
- They already carry chunks, V0/V1, a faction mask and a tier mask.
- Building a second store would duplicate all of that.

**What a set gains**
- A set flag `SF_MSN` 02h (PROPOSED) means the set carries a NAME table:
  16 bytes for each mission header, after the records.
- A set flag `SF_PILOT` 04h (PROPOSED) means the set is the endgame set
  for the pilot in the head's `weight` byte. `roll_sets` loads it
  *always*, and *first*, for that run's pilot (14).

### 4.2 The MISSION header record (16 bytes; `TRIG_MISSION` 5, PROPOSED)

The same 16-byte frame as the encounter record. `rec_ok` learns
trigger 5.

| off | encounter field | as a MISSION header (PROPOSED) |
|---|---|---|
| 0 | `ER_TRIG` | bits 0-2 = 5. `EF_PLACED` means the mission is GIVEN AUTOMATICALLY (the endgame). `EF_ATONCE` is unused. `EF_CORE` keeps its meaning |
| 1 | `ER_STAND` | `MD_STEPS`: bits 0-2 are the number of steps (2-7). Bits 4-6 are the TYPE (3.2) |
| 2 | `ER_PLACES` (dw) | `MD_GIVERS`: the classes of place that GIVE it. Bit STATION means a BOARD. The other bits mean "may be given by an encounter of that class". 0 means only a talk's `mission N` gives it |
| 4 | `ER_FACS` | `MD_FACS`: the giving factions, as a mask (the same as 23.3's) |
| 5 | `ER_TIERS` | `MD_TIERS`: the tiers it is offered at |
| 6 | `ER_WEIGHT` | `MD_WEIGHT`: the board's draw weight (0 means never on a board) |
| 7 | `ER_SPAWN` | `MD_LIMIT`: lanes until it LAPSES (0 means no limit; the endgame has none) |
| 8 | `ER_SHIP` | `MD_SCOPE`: bit 0 = cross-system (the board's group); bit 1 = DRY, offered only where the station sells no jump fuel; bits 4-7 = the endgame's pilot card + 1 (0 = any) |
| 9 | `ER_SFAC` | `MD_RIVAL`: the faction a step's `rival` means, or 0 for the giver's RELATIONS-table rival (8.1) |
| 10 | `ER_CHUNK` | the OFFER talk's chunk (0FFh = no offer, for an encounter-given mission) |
| 11 | `ER_NODE` | the OFFER talk's first node |
| 12 | `V0` | the PAY, before the tier scale (10) |
| 14 | `V1` | the second value: a toll, a fee, a bribe, lanes of fuel (`$1`/`{1}`) |

### 4.3 The STEP record (16 bytes; `TRIG_STEP` 4, the reserved trigger)

| off | encounter field | as a STEP (PROPOSED) |
|---|---|---|
| 0 | `ER_TRIG` | bits 0-2 = 4. `EF_ATONCE` means the talk opens on arrival (as 23.4). `EF_PLACED` is unused |
| 1 | `ER_STAND` | `MS_KIND`: 0 = ARRIVE; 1..127 = SHORT, with stand-off n×64 su (23.4.3); 0FFh = DOCK (the talk opens at the docking hail) |
| 2 | `ER_PLACES` (dw) | the CLASSES of place the step may be put on (POI kind bits 0-8). Bit 9 SITE means "a MISSION SITE always". Bit 10 OPEN means "or open space at the node" |
| 4 | `ER_FACS` | `MS_WHERE`: the INTEL WHERE byte (21.15.3), plus two new relations: **6 `giver`** (the giving node; arg 0, or 1 = the giver's own station) and **7 `rival`** (the nearest node held by `MD_RIVAL`'s faction) |
| 5 | `ER_TIERS` | `MS_FLAGS`: SITE 01h, ANY 02h (the first arrival at ANY place of the classes at the node fires it), KILL 04h, GONE 08h, FIXED 10h (`MS_MODEL` is a fixed POI index: REGULUS), NOVIS 20h (a DOCK step that fires again on every dock until the step changes) |
| 6 | `ER_WEIGHT` | `MS_MODEL`: a mission site's MODEL id (a PROP, 16 up), or the FIXED POI index |
| 7 | `ER_SPAWN` | as 23.3: SP_NONE / FIGHT / HOLD / CIVIL / CIVIL-FIGHTS / ITEM, with the profile |
| 8 | `ER_SHIP` | as 23.3 |
| 9 | `ER_SFAC` | as 23.3. 0FFh means "the giver's rival" and 0FEh means "the giver's own faction" (PROPOSED) |
| 10 | `ER_CHUNK` | the step's talk chunk |
| 11 | `ER_NODE` | the step's first node |
| 12 | `V0` | the step's `$0` (0 = the mission's own V0, scaled) |
| 14 | `V1` | the step's `$1` (0 = the mission's own V1, scaled) |

The arrival pool never draws a STEP or MISSION record. `pick` and
`entry_table` skip triggers 4 and 5, at a cost of about 6 bytes in NAV
(GUESS).

### 4.4 The NAME table

The set holds 16 bytes for each mission header, padded with spaces. The
names are drawn on the board and in the log. All five examples fit in 16
characters.

### 4.5 Example: m1 as records

    H  05 | 2 steps, DELIVERY | STATION | GORSE | 0FFh | 16 | 3 | 00 | 0 | MG1OFFER | 220 | 0
    S1 04 | ARRIVE           | PLANET  | here  | 00   | -  | CIVIL | GORSE hull | GORSE | MG1CREW | 0 | 0
    NAME "THE SPARE PUMP  "

---

## 5. THE RUN'S STATE (PROPOSED)

### 5.1 A LOG ENTRY: 10 bytes

| off | field | meaning |
|---|---|---|
| 0 | `ML_SET` | the set's id ('E' head byte 1). **0 means the slot is free** |
| 1 | `ML_REC` | the header's record index in that set |
| 2 | `ML_STATE` | bits 0-2 the current STEP (1..7); bit 3 CARGO (crates were given: eject asks, and the end sweeps them); bit 4 SITE (the step owns a site record); bit 5 RESOLVED (the step's place has been resolved to a POI at this node's entry); bit 6 FIRED (an ARRIVE step's talk has opened: 9.1's fail rule); bit 7 spare |
| 3 | `ML_GNODE` | the giver's node |
| 4 | `ML_GPOI` | the giver's POI (0FFh = an encounter, not a station) |
| 5 | `ML_TNODE` | the step's target node |
| 6 | `ML_TPOI` | before RESOLVED: the ordinal among the candidate places. After: the POI index |
| 7 | `ML_LANES` | lanes left (0FFh = no limit) |
| 8 | `ML_PAY` (dw) | V0, scaled by the giver's tier and fixed at acceptance (10) |

V1 is scaled again at each use from the giver's tier. The giver node
gives the tier, so V1 does not need its own bytes.

### 5.2 The block: `RRRN_MSN`, 80 bytes (PROPOSED), appended to the RUN block's saved part

| off | bytes | what |
|---|---:|---|
| 0 | 70 | `RRRN_MLOG`: 7 log entries. Slots 0-5 are the player's; **slot 6 is reserved for the endgame** (14) |
| 70 | 6 | `RRRN_STAND`: standing, one signed byte per faction id 1..6, clamped to -16..+15 |
| 76 | 1 | `RRRN_MFLAGS`: bit 0 = the endgame has been given this run; bit 1 = the endgame is DONE |
| 77 | 1 | `RRRN_MDONE`: missions DONE this run (the run's summary) |
| 78 | 2 | spare (0) |

### 5.3 Where the bytes come from

**The RUN block** (DERIVED)
- The saved part grows from 650 to 730 bytes.
- In the slot record it ends at 96 + 730 = 826. The checksum is at 1022,
  so **196 free bytes remain**.

**`SL_VER` and the ABI**
- `SL_VER` goes 13 -> 14. The owner's rule is that old saves do not
  matter, so there is no conversion: an old slot reads as EMPTY, as a
  version bump does today.
- One `RR_ABI` step (the RUN layout).

**STATE**
- STATE had 6 bytes idle (MEASURED). It now needs 74 more, which takes
  it from **10 KB to 11 KB**: +1,024 bytes of the claim.
- That KB is the cost of the step, not of this design. The design uses
  80 bytes of it and leaves 950 for whoever comes next.

**What stays as it is**
- The NAV block: `NE` gains one byte, `NE_MSN`, the log slot of a step
  being run (0FFh = none). It goes into the 28 bytes' spare, or at +160,
  inside `RRNV_MAX` 256. It is not saved, as `NE` is not.
- The talk block `RRST_TALK` stays full (8 bytes). The talk's current
  slot goes in TLK's own bss as `tk_msn`, and is set by the opener
  (6.0).
- **No seen-bits.** Nothing remembers a mission across runs. Inside a
  run, the board hides the headers that are already in the log (11.2),
  so the only "seen" state is the log itself.

---

## 6. The talk ops (PROPOSED; the exact semantics)

### 6.0 Which mission a talk is about: `tk_msn`

TLK sets `tk_msn` when it opens a talk, in one of three ways:
- **a step's talk**: `tk_msn` = `NE_MSN` (NAV) or the docking step's
  slot (STN);
- **a board offer's talk**: a PENDING offer with no slot yet. The offer's
  set and header index are kept in `tk_moff` (2 bytes);
- **any other talk**: `tk_msn` = 0FFh, with `tk_moff` empty.

`mission N` changes `tk_msn` to the slot it has just taken. Every op below
that names "the mission" means `tk_msn`.

Each op below gives its code, its operands and its kind (condition C or
effect E).

### 6.1 `canmsn N` (0Eh, b, C)

True when all three hold:
- (a) one of log slots 0-5 is free;
- (b) mission N is not already in the log;
- (c) its step 1 resolves to a node: the WHERE resolution (8.1) is not
  empty.

**Which mission N means**
- N = 0 is the pending offer (`tk_moff`).
- N >= 1 is the Nth MISSION header of the talk's own set, counting
  from 1.

**The greys**, in the foot strip (no "(NEED ..)" in the row):
- PROPOSED LOG FULL, for (a);
- ALREADY TAKEN, for (b);
- NO PLACE FOR IT, for (c).

### 6.2 `mission N` (31h, b, E)

**What it does**
1. Takes the lowest free slot 0-5.
2. Writes `ML_SET`, `ML_REC`, the giver (the talk's place), `ML_LANES`
   from `MD_LIMIT`, and `ML_PAY` (10).
3. Places step 1 (8.2), and sets `tk_msn` to the new slot.
4. Sets `{PLACE}` (05h) to step 1's node, and `{0}`/`{1}` to the scaled
   V0/V1, so the confirmation page can say where.

**When the condition was not met**
- If no slot is free, or N cannot resolve, `mission` does nothing. The
  talk's `canmsn` is the author's guard.
- `rrtalk --check` (PROPOSED) refuses a `mission` that has no `canmsn`
  in its choice.

### 6.3 `mstep S` (32h, b, E): the mission in `tk_msn`

**S = 1..7: the step becomes S**
- Step S is placed (8.2).
- `{PLACE}` names its node.
- If the step S is about to leave owned a mission site, the site record
  is released.

**S = 0: DONE**
- The slot is cleared, after any `givecr`/`give` in the same choice has
  run (effects run in order, so authors put `mstep` before the pay, and
  the pay still lands).
- Any mission site it owns is released.
- `RRRN_MDONE` += 1.
- **The cargo sweep**: every item `I_MSN<slot>` leaves the hold.

**S = 0FFh: FAILED**
- The same as DONE, without the count.
- The talk's other effects (a `rep`, a `give`) still apply.

### 6.4 `rep F D` (30h, bb, E)

- `RRRN_STAND[F-1]` += D, where D is signed and the result is clamped
  to -16..+15.
- In source: `rep GORSE -1`. rrtalk resolves the faction by name, and
  `rrfac` holds the ids.

### 6.5 `ifrep F N` (0Ah, bb, C)

- True when `RRRN_STAND[F-1] >= N`, where N is signed.
- Its grey is PROPOSED "NOT TRUSTED".

### 6.6 `branch P NODE` (34h, bb, E)

- **As 23.8 pins it**: the talk goes to NODE when
  `hash(gseed, node, poi) & 255 < P`. P is out of **256**, not 100.
- For a step at a MISSION SITE, the hash's poi is the site's own
  POI index.
- The examples use 102 (40%) and 128 (50%).

### 6.7 MCARGO, a RESOURCE (0FDh, PROPOSED)

- It is a pseudo-resource for `has`, `need`, `room`, `give` and `take`.
- It resolves to item `I_MSN<tk_msn>`: the item of the slot the talk is
  about.

**Rules**
- **`give MCARGO n` sets `ML_STATE.CARGO`.**
- If `tk_msn` is 0FFh, a `has`/`need` is false and a `give`/`take` does
  nothing.
- The grey is the foot-strip reason "CARGO NOT ABOARD" (2.2.3). The row
  has no tag.

### 6.8 Ops that are already built and that missions lean on

- `has JFUEL n` and `take JFUEL n` (23.8 says jump fuel goes through the
  JFUEL resource; `give JFUEL` is built, and these two are not yet).
- `givecr`/`takecr`/`ifcr` with `$0`/`$1`.
- `learn` (it sets `{PLACE}`).
- `site`, `fight`, `dock`, `leave`.

### 6.9 Reserved codes

- **Still reserved**: `ifplace` 09h, `setplace` 2Dh, `note` 2Eh,
  `spawn` 33h, `unlock` 35h.
- **Not needed**: the step's spawn is the step record's own `ER_SPAWN`,
  as 23.4 already does for a pool encounter.

---

## 7. The five WORKED missions, MEASURED

The five missions are in [regulus-missions/](regulus-missions/). Each one
is written in rrtalk's source format:
- under the DRAFTS rules;
- with the PROPOSED vocabulary of section 6 taught to rrtalk for the
  measurement only.

Every page and label passes `rrtalk.check`:
- 16 rows narrow and 26 on Hercules;
- labels within 23 cells;
- every node reachable;
- every page with an unconditional way out.

The bytes are a SET's:
- its 8-byte head;
- 16 bytes for each record;
- a 16-byte NAME for each mission;
- the chunk table;
- the chunk, LZB-packed by `rrenc.lzb` (REGULUS.ENC's own coder).

`python3 tools/rrproto_missions.py` (**MEASURED**):

| mission | giver | type and style | talks | nodes | records | raw | packed | set |
|---|---|---|---:|---:|---:|---:|---:|---:|
| m1 THE SPARE PUMP | GORSE board | DELIVERY, in-system | 2 | 7 | 2 | 1,190 | 789 | 849 |
| m2 THE AUDITOR'S BAGS | MERIDIAN board | CHAIN of 4 (site, intercept, branch) | 5 | 15 | 5 | 2,349 | 1,312 | 1,420 |
| m3 WANTED: ONE PIRATE | FEDS board | BOUNTY in a rival's space | 3 | 8 | 3 | 1,295 | 869 | 945 |
| m4 THE DRY FEAST | KLANG board, DRY | FUEL RUN, paid in jump fuel | 3 | 9 | 3 | 1,548 | 935 | 1,011 |
| m5 PREFERRED CUSTOMER | an ORG encounter | CHAIN into a rival's station, a double-cross | 3 | 11 | 4 | 2,001 | 1,187 | 1,279 |
| **all five** | | | 16 | 50 | 17 | 8,383 | **5,092** | **5,504** |

**What this gives (DERIVED)**
- About **1,100 bytes** of disk per mission, and **318 bytes packed per
  talk**.
- The base-text report's figure for a mission encounter was 353 bytes,
  a GUESS. These real talks measure 10% under it.
- A pack of **60 missions is about 66 KB** of REGULUS.ENC on disk.
  - It is resident only as the rolled sets: 23.6.4's THE RUN'S RAM,
    whose size is the sets' and not the pack's.
  - REGULUS-DISK-PLAN owns where that pack goes.
- The base-text report's 4 KB preset dictionary would save another
  21-29% (its figure; not re-measured here).

The models these examples use:
- the derelict freighter 51 (m2's barge);
- the **corvette 28**, which no generator uses today (m4's tanker).

The lancer 27 is free for the next one. Section 8.3 says how a mission
site turns unused models into content.

---

## 8. Placement, triggers and completion

### 8.1 The node: WHERE

- A step's `MS_WHERE` is resolved by `in_resolve`, the code that already
  resolves intel lines in NAV, SCR, TLK and STN.
- Its origin is the giver's node for step 1, and the previous step's
  node after that.
- The draw is `mix(gseed, origin<<8 | where) ^ slot`. It is a pure
  function, so the same mission placed twice lands in the same place,
  and the recording does not see it.

**The two new relations**
- **6 `giver`** is the giver's node. With arg 1, the step is a DOCK at
  the giver's POI.
- **7 `rival`** is the nearest node held by the rival faction:
  `MD_RIVAL`, or else the faction the giver's row of `rrfac.RELATIONS`
  marks most hostile. This is the RELATIONS table's first reader.
  - The examples' rivals: MERIDIAN->SCALLYWAGS, FEDS->SCALLYWAGS,
    ORG->MERIDIAN, GORSE->ORG, KLANG->FEDS, SCALLYWAGS->FEDS.
  - These are read from RELATIONS in M1. This list is the example
    files' reading of it, not a pin.

**The cost**
- `in_resolve` grows by the two relations: about 40 bytes, in every
  module that includes it (GUESS).

### 8.2 The place: an unvisited POI, resolved at the node's entry

- A node's POIs exist only once its system is generated, at entry. So a
  step at another node keeps an **ordinal** `ML_TPOI`: the k-th
  candidate.
- `k = mix(gseed, slot, step, node) mod 16`, taken modulo the number of
  candidates at entry. This is the same mechanism `place_records` uses
  for a PLACED encounter (23.6).
- At the node's entry (`ne_entry`, which already resolves PLACED
  ordinals), NAV takes each log entry whose `ML_TNODE` is this node and
  whose RESOLVED bit is clear, and resolves it.

**The candidates**
- The candidates are the node's POIs whose class is in the step's
  classes and whose `RRRN_VMAP` bit is clear (**unvisited**).
- **A resolved place cannot be redone**, so a step never lands where the
  bit is set.

**A step `here`**
- A step at this node is resolved immediately.

**When no POI qualifies**
- If no POI qualifies and the step's SITE bit or OPEN bit is set, the
  step makes a MISSION SITE (8.3).
- If no POI qualifies and neither bit is set, the step falls back to the
  node's SUN with the ANY flag: it fires on the first arrival anywhere
  in the system.

**DOCK steps**
- These take the WHERE node's first station of the right faction, or the
  giver's POI for `giver` arg 1.
- They ignore the visited bit: docking is not an encounter's
  resolution.

### 8.3 MISSION SITES (site kind 12, `SK_MSN`; BUILT at `RR_ABI` 150 - SPEC 24.4.5 is the contract, and where it differs from this section it wins: the state is KNOWN, not 0; the seed's low byte is `MS_MODEL`)

A mission site is a site record (SPEC 22.4):

| field | value |
|---|---|
| node | the step's node |
| kind | 12, with state 0 |
| faction | the giver's |
| payload | the log slot |
| seed | `MS_MODEL` |

**What it shares with any site**
- It is ANCHORED near a planet or belt (22.6), as any site is.
- It is drawn with the map's diamond.
- R3D draws its model from the props part through the guest slot, as
  every prop is drawn.

**How it differs from other sites**
- It is **known at once**: it needs no INTEL and no discovery.
- It does **not** take part in `node_sites` generation.
- It is released when its step moves on or its mission ends.

**When the table is full**
- The table has 8 records. If none is free, `canmsn` greys NO PLACE FOR
  IT at offer time.
- In the middle of a chain, the step falls back to SUN-ANY (8.2).

**Unused models**
- `MS_MODEL` is how unused models become content: the corvette 28 and
  lancer 27 (no generator path), and the derelicts 50-52 outside the
  wreck's DERELICT form.
- rock1 16 and rock3 20 stay refused: `PICK_CEILING` is about drawn
  cost, and a mission site is drawn like any other prop.
- The `rrsite` check (PROPOSED) applies `pickable` to `MS_MODEL`.

### 8.4 Triggers: how a step fires

**ARRIVE, at a resolved POI**
- On arrival at the POI (or, with ANY, at any candidate of the node),
  NAV fires the step's record **instead of** the arrival roll.
- The 205/26/26 odds of 23.5 are not drawn for that arrival: a step is
  certain.
- It sets the VMAP bit, as any fire does, and `NE_MSN` = the slot.

**SHORT n**
- The jump to the target POI ends short, as 23.4.3 does: the ARMED
  state, then the fire. All of it is built, and the step only supplies
  the record.

**DOCK**
- STN's dock opens the step's talk before the station menu, the way the
  docking hail is opened.
- "NOT YET" leaves the step open. The step fires again at every dock
  until an `mstep` moves it on.

**Order of precedence on arrival**
- endgame step, then other steps, then a PLACED pool record, then the
  roll.
- Only one encounter happens per arrival, as today.

### 8.5 Completion, per step

| a step's talk ends... | result |
|---|---|
| with an `mstep` | that step, DONE or FAILED |
| without an `mstep`, ARRIVE/SHORT, no flag | **FAILED**: the place is resolved, so it cannot be redone |
| without an `mstep`, flag KILL | waits for the ship: killed means the next step (or DONE if it was the last); escaped, left behind, or you jump away means FAILED |
| without an `mstep`, flag GONE | the ship gone by any end (killed, escaped, left behind) means the next step |
| without an `mstep`, DOCK | the step stays open |

NAV watches the step's ship through the NE state that already tracks an
encounter's ship (23.13). The KILL/GONE test is one compare on NE's
ship-gone path (GUESS: 30 bytes).

---

## 9. Failure, abandon, cancel and lapse

1. **FAILED** comes from `mstep fail`, or 8.5's rules.
   - The log entry is cleared, crates are swept, and its site is
     released.
   - A toast reads **"MISSION FAILED"**, as a `TOASTSTR` (CLAUDE.md:
     24 cells).
2. **LAPSED** comes from NAV, which decrements `ML_LANES` at every lane
   jump.
   - At 0, the entry is cleared and swept.
   - A toast reads **"MISSION LAPSED"**.
   - The endgame's 0FFh never counts down.
3. **CANCELLED** comes from STN's eject of an `I_MSN<k>` item.
   - The second question (built, `st_s_cmsn`) is now real: Y clears slot
     k.
   - **The crate is destroyed, with no pod.** That makes it a choice,
     not a way to stash cargo.
4. **ABANDONED** comes from the log page (12): `Del` on an entry, then
   "ABANDON? Y/N".
   - The same as CANCELLED.
   - Standing does not move: abandoning is honest; failing is a choice
     in a talk.
   - The endgame entry cannot be abandoned.

**Death ends the run, and the run is the log's lifetime.** Nothing
crosses runs.

---

## 10. Rewards

**Pay**
- `ML_PAY = V0 × (4 + tier) / 4`, using the giver node's tier (0..7).
  That is ×1.0 at tier 0 and ×2.75 at tier 7 (PROPOSED; D5).
- A step's own V0/V1, when they are not 0, are scaled the same way at
  use.
- Credits go through `givecr $0`, so the pay is the author's choice
  (some missions pay half up front).

**Items and fuel**
- Items come through `give`, including the loot-only utilities (m5 gives
  a GOVERNOR: the first source of one that is not loot).
- Jump fuel comes through `give JFUEL n`: the fuel-run type's currency
  (m4).

**Standing**
- `rep` moves standing.
- Until a later wave reads standing (prices, board access, `ifrep`
  offers), its only reader is the log's line and `ifrep`. The owner
  asked for reputation to move; what it buys is D6.

**Intel**
- `learn` gives intel, so a SURVEY mission pays in map knowledge.

---

## 11. Offers and the board refresh

### 11.1 The board

STN's MISSIONS row (`M_MISSIONS` 6) stops being greyed "NO MISSIONS YET".
It opens the BOARD: **3 offers**.

**Which headers are eligible**
- `MD_GIVERS` has the STATION bit.
- `MD_FACS` includes the station's faction.
- `MD_TIERS` includes the node's tier.
- `MD_WEIGHT` > 0.
- If `MD_SCOPE`'s DRY bit is set, the station must sell no jump fuel
  (`ifsvc`'s test).
- The header is not already in the log.

**How the offers are drawn**
- Eligible headers are drawn from all the sets the run has resident.
- Offer 1 is drawn from the in-system headers; offers 2-3 are drawn
  from the cross-system ones, falling back to the other group when one
  is empty.
- The draw is weighted by `MD_WEIGHT` with
  `mix(gseed, node<<8|poi) ^ epoch`, without repeats.

**What a row shows**
- The type letter, the NAME, the faction, and the scaled pay.
- Choosing a row opens its OFFER talk (`tk_moff` = the header).
- If no header is eligible, the row is greyed with PROPOSED
  **"NO WORK TODAY"**, a fact rather than a guess (§47).

### 11.2 Refresh

- `epoch = run_jumps >> 2`, so the board changes every 4 lanes.
  `run_jumps` is saved already, so this costs **0 bytes of state**.
- Inside an epoch, the same station always shows the same board.
- A mission you take leaves the board, because of the "not in the log"
  rule.
- An offer you decline stays. Repeats are accepted (the owner), and no
  seen-bit is kept.

### 11.3 Encounter-given and site-given missions

- These come from a pool encounter's or a site's talk, through
  `canmsn N` / `mission N`, where N >= 1 is the set's Nth header.
- The header's `MD_GIVERS` can be 0 (no board), as in m5.

---

## 12. The LOG page and map marking

### 12.1 The page

- **Module: SCR (M3)**, a full-screen SCR page like the intel page and
  the galaxy map. SCR draws both maps the log marks, and has the most
  idle bytes of the M modules (643).
- **Key: `L`** (free) opens it from the system map, the galaxy map and
  flight. The keymap plan (REGULUS-KEYMAP) gains a row.
  - In flight, `L` opens the page the way the maps do: through the
    `RRST_PGREQ` page request.
  - `Esc` returns to where you came from.

**Layout: the 8x8 text grid (MEASURED: 40×25 on CGA, EGA and VGA; 90×43
on Hercules)**

| rows | CGA/EGA/VGA, 40 columns | Hercules, 90 columns |
|---|---|---|
| 0 | `MISSIONS  n/6   CR nnnnn` | the same, plus the run's DONE count |
| 1 | rule | rule |
| 2-4 | an entry: `NAME (16)  FACTION(3)` / `> VERB PLACE-NAME` / `  NODE-NAME  nL  nnnnCR` | one entry per 2 rows: `NAME  FACTION  VERB  PLACE  NODE  LANES  PAY` / standing for that faction |
| ... | 7 entries × 3 rows = 21 rows: rows 2-22 | 7 × 2 = 14 rows, plus a STANDING block of 6 rows below |
| 24 | `ENTER MAP  DEL ABANDON  ESC` | the same |

**Colour and the 1bpp adapters**
- The selected entry is drawn reversed.
- The endgame entry is always first, with a `*`.
- On 1bpp adapters, CGA 640 and Hercules, the selection is reversed
  text and not colour (§39.4).

**Text**
- The text is drawn with `font_run`, never transparent text (CLAUDE.md
  §6.1).
- Only the rows that changed are redrawn on a move of the selection:
  two entries' rows (PERFORMANCE rule 1).

**Keys**
- Up and Down select an entry.
- **Enter** opens the galaxy map with the target node selected, or the
  system map with the target POI selected when the target is in this
  system.
- **Del** abandons the entry (9.4).

### 12.2 Map marks

**The system map**
- The list's first cell (today `+` for here, a centred dot for been
  there) shows **`!`** for a target POI of any log entry.
- A target that is a mission site is drawn with the site diamond, as
  any site is.

**The galaxy map**
- A target node gets a **diamond ring**: the `nv_g_site` glyph, drawn
  around the node's dot.
- The endgame's REGULUS is drawn in the same way.

**The cost and the source of the marks**
- The test is one walk of the 7 entries per drawn node or POI. That is
  7 compares, fine against a glyph cell's ~900 us.
- The marks read the log's RESOLVED target. An unresolved ordinal marks
  only the node.

---

## 13. How missions meet what is already built

**Visited bits (`RRRN_VMAP`)**
- A step only places on unvisited places, and its fire sets the bit. So
  "resolved cannot be redone" holds for missions with no new bits.
- DOCK steps are the deliberate exception: a station is not resolved by
  a talk.

**Arrival odds (23.5)**
- An arrival at a step's place does not roll.
- An arrival anywhere else rolls as today.
- The pool cannot draw a STEP or MISSION record (4.3).

**Fuel events (23.4, the DRY trigger; row `regulus-fuel-events`)**
- These are unchanged: a mission step takes precedence on its own
  arrival, so a fuel event cannot fire at a step's place.
- The FUEL RUN type reads the same `ifsvc` jump-fuel test as the DRY
  trigger, so a fuel run is offered exactly where the player is likely
  to be short.

**Recordings and `RR_SIMVER`**
- `RR_SIMVER` **does not move**:
  - mission state is RUN-block state;
  - a step's fire is an encounter fire, which already marks the segment
    LOST (23.5.7);
  - the combat simulation is not touched.
- The KILL/GONE result reads the NE ship state *after* the fight. The
  fight itself is a recorded fight, as any intercept's is.

**The hold (19)**
- Mission items have CRATE's mass and stack, and count against the
  hold.
- They are not trade goods (2.2.1). They cannot be sold, and `takecargo`
  skips them.

**Intel (21.15)**
- A step's `{PLACE}` is a node, as `learn`'s is.
- The log's target is not an intel line, and does not consume one.

**Sites (22)**
- A mission site uses one of the 8 site records while it lives.
- At most 7 can exist (one per log slot). In practice there are 1-2.
- The generator's sites keep the rest. D3 is whether to raise the table
  to 12 records: +24 bytes.

---

## 14. The ENDGAME mission: hosting it (its content is not this plan)

**Where it comes from**
- Each pilot has a set with `SF_PILOT` and its card in the head
  (`RRRN_BG`, RUN +70, 0..5, MEASURED).
- `roll_sets` loads the set for the run's pilot first and always: one
  set of about 1-2 KB in THE RUN'S RAM (GUESS).

**How it is given**
- On **entering REGULUS** (the node's entry, `ne_entry`), if
  `RRRN_MFLAGS` bit 0 is clear, NAV writes the set's `EF_PLACED` header
  into **slot 6** and sets the bit.
- There is no offer talk. The first step's talk opens as an `EF_ATONCE`
  step would.

**Its steps**
- They use FIXED (`MS_FLAGS` 10h): `MS_MODEL` is the POI index of
  REGULUS's fixed POIs (0..6, MEASURED: KEYSTONE 1, QUARRY 2, ...).
- They bypass the ordinal: the place is known.

**What the existing end test becomes**
- The run's end test today is `sh_runtk`'s KEYSTONE test.
- That test becomes "slot 6 DONE": `RRRN_MFLAGS` bit 1, set by its
  `mstep done`.
- The hook in [REGULUS-SYSTEM-PLAN.md](REGULUS-SYSTEM-PLAN.md) 8 is this
  one.

**What the pilot's set may do**
- Anything a mission does: its own talks, a FIGHT step, KILL, a branch.
- Slot 6 cannot be abandoned and never lapses.

---

## 15. The playbot (`tools/rrplay.py`, row `t_regulus_play`)

The playbot gains a mission policy (PROPOSED, wave M5):
- At each dock, take the board's first offer while the log has room.
- Set the ROUTE goal to the nearest log target.
- In a step's talk, take the first enabled choice that leads to an
  `mstep` that is not `fail`, or to `fight`.

**What it reports**
- Missions taken, DONE, FAILED and LAPSED per run.
- Lanes per mission.
- **Stranding**: runs that end with 0 jump fuel and no station that
  sells it. That is OUTSTANDING Q4's number.

**Why it matters**
- This is what sizes the FUEL RUN weight: how often a dry station should
  offer one.
- It also sizes `MD_LIMIT` (D4): a limit the playbot lapses more than a
  third of the time is too short.

---

## 16. kern_mega

Nothing new in kind. Each piece works on kern_mega as follows:

**STATE and the save**
- STATE is a selector on kern_mega, and the log is RUN-block bytes
  inside it.
- The save already goes through the return door. It carries 80 more
  bytes of the same block.

**The sets and their records**
- The sets come through `RRSV_ENCRD`, which on kern_mega defers to the
  return door (`rr_edload`).
- The pilot's set is one more set in that same read at the run's start.
  There is no new service, and no new door.
- Mission headers and steps are records in THE RUN'S RAM, which is a
  claim like every other: a selector, read with the same segment loads.
  There is no address arithmetic on it.

**The log page and the board**
- They are SCR and STN code inside their slots. They hold no far
  pointers and derive no segments.

**Mission sites**
- They are site records, so kern_mega's site rows already cover the
  table.
- The prop model is drawn through R3D's guest slot as on kern_big.

**Rows**
- `regulusmega` gains the log page and a docked board as steps
  (M3, M4).

---

## 17. Bytes, per module

Code estimates are a **GUESS**. Each one is taken from the nearest built
feature, and the idle figure beside it is **MEASURED**.

| where | adds | from what | idle now | slot effect |
|---|---:|---|---:|---|
| TLK (M5) | 550-800 | ops `canmsn`, `mission`, `mstep`, `rep`, `ifrep`, MCARGO, `tk_msn`/`moff`; `has`/`take JFUEL` (the INTEL ops were about 600) | 82 | 14 -> 15 KB |
| NAV (M2) | 600-900 | step firing, `ne_entry` resolution, ANY/KILL/GONE, the lane countdown, the endgame give, the pool skip (ENCOUNTERS E1-E2 were about 1.5 KB) | 334 | 30 -> 31 KB |
| SCR (M3) | 900-1,300 | the log page (the intel page was +980), map marks, the abandon prompt | 643 | 29 -> 30 or 31 KB |
| STN (M4) | 700-1,000 | the board page and its draw, DOCK steps, eject's real cancel, the trade-goods fix | 291 | 38 -> 39 KB |
| `in_resolve` (everywhere) | about 40 each | relations 6 and 7 | - | in the rows above |
| spine | 0 | - | - | - |
| STATE | 80 used | the block (5.2) | 6 | **10 -> 11 KB** |
| THE RUN'S RAM | 1-2 KB | the pilot's set | - | grows by its size |
| slot record | 80 | the block | 276 | fits: 196 left |

**Totals (DERIVED)**
- The launch claim grows by about **+5 KB**: 4 slot KBs and 1 STATE KB,
  of the **32 KB of headroom** (MEASURED). About 27 KB remains.
- **Bytes, not rungs**: the code itself is about 2.8-4.0 KB. The KB
  steps are what the claim moves by, and the slots' idle bytes absorb
  some of the code.

**Alternatives**
- Option: the RAM audit's **C2**. SHL's title half (about 18 KB) is dead
  in a run, and could host TLK's or STN's growth with no claim growth.
  It is cited only as an option, per the owner, and is not assumed.
- SHL's 636 idle bytes cannot host mission code: SHL is not resident
  with NAV/SCR/STN in a run's frames.

**Disk**
- About 1.1 KB per mission (MEASURED: 7), plus the code above packed
  (about 60% of its size, GUESS).
- Group 1's packed size moves only by NAV's part (66,578 bytes,
  MEASURED).

---

## 18. Waves

Each wave has these parts:
- a host model first: `tools/rrmsn.py`, PROPOSED, the normative
  reference, as `rrsite.py`/`rrenc.py` are;
- its checks;
- then the guest code;
- the rows it names.

Under CLAUDE.md's rule, rows are named per wave and run once after the
last.

| wave | outcome the player sees | work | rows |
|---|---|---|---|
| **M1 the contract and the state** | nothing visible yet | REGULUS-SPEC 24 written (moved from here); 20.5 and 23.8 amended; `rrmsn.py` (records, log, placement, ops, pay); `rrenc` packs trigger 4/5 and names; `rrtalk` builds the ops; the RUN block +80, `SL_VER` 14, STATE 11 KB, `RR_ABI` step; the trade-goods fix (2.2.1); the `I_MSN` ids | `t_regulus_msn` (NEW, fast: the `rrmsn` selfcheck and the five examples), `t_regulus_enc`, `t_regulus_talk`, `regulus-save-exact`, `regulus-run-save`, `regulus-hold-exact`, `t_regulus_ship` |
| **M2 the step engine** | a talk-given mission (m5's shape) is taken, its step fires at its place, it completes; eject cancels; lanes lapse | TLK ops; NAV firing, resolution, KILL/GONE, the countdown; STN eject; mission sites (kind 12) | `regulus-msn-exact` (NEW, soak: the guest's log against `rrmsn` after scripted steps), `regulus-enc-exact`, `regulus-event`, `regulus-intercept-hail`, `regulus-site-exact`, `regulus-fuel-events`, `regulus-lane`, `regulus-hold` |
| **M3 the log and the marks** | `L` shows the log; Enter goes to the target; `!` and the diamond on the maps; Del abandons | SCR page and marks; keymap row | `regulus-mission-log` (NEW, soak: on CGA, Hercules and VGA, via `os88ui`), `regulus-gal-map`, `regulus-intel`, `regulusmega` |
| **M4 the board** | MISSIONS lists 3 offers that change every 4 lanes; DOCK steps; a full chain m1-m4 plays | STN board; DOCK steps; DRY offers | `regulus-mission` (NEW, soak: m1 and m3 end to end, MartyPC), `regulus-dock`, `regulus-talk`, `regulusmega` |
| **M5 the playbot and balance** | fuel runs appear where fuel is short; pay feels right | the `rrplay` policy; weights, limits, pay scale from its numbers | `t_regulus_play` |
| **M6 the endgame host** | entering REGULUS gives your pilot's mission; finishing it ends the run | `SF_PILOT` sets, slot 6, FIXED steps, `sh_runtk`'s test | `regulus-mission` (a REGULUS leg), `t_regulus_msn` |
| **M7 content** | 20-60 missions | the owner's words; the five examples rewritten or kept | `t_regulus_msn` (every set's `--check`), `t_regulus_budget` |

Every wave also does these:
- **kern_mega**: `regulusmega` named in M3 and M4, and the door read
  covered by the existing `regulus-enc-exact`.
- **`tools/kernsize.py`**: not touched. This is package-only work, so no
  kernel byte moves.

---

## 19. OPEN DECISIONS (with a recommendation each)

| # | decision | options | recommendation |
|---|---|---|---|
| D1 | where the contract lives | REGULUS-SPEC 24 now, as DRAFT; or here until M1 | **here until M1** (the SPEC's header says pinned; 23.8's RESERVED would be contradicted) |
| D2 | log size | 6 + endgame (7 × 10 = 70 bytes); or 6 with the endgame taking a player slot | **7**: the endgame must never be refused by a full log |
| D3 | the site table | stay at 8 records; or grow to 12 (+24 bytes saved) | **stay at 8** until the playbot shows the table full; mission sites are short-lived |
| D4 | the lapse limit | in lanes (`MD_LIMIT`, saved for free in `run_jumps`); in time; or none | **lanes**, because a lane is the game's clock and costs nothing to count. M5 sets the values |
| D5 | the pay scale | ×(4+tier)/4; a table of 8; or flat | **×(4+tier)/4**: no table, 3 shifts and an add |
| D6 | what standing buys | nothing yet (log and `ifrep` only); prices; board access; hostile stations | **`ifrep` offers first** (a faction's better missions need standing ≥ 4); prices later with FACTIONS 5.6 |
| D7 | mission item ids | `I_MSN0..6` = 240..246; or a tag byte on a hold cell | **ids 240..246** if the ITEMS lookup can range-map them in about 12 bytes; a tag grows every hold cell |
| D8 | DOCK step talks | before the station menu (a hail); or a menu row "MISSION: ..." | **before the menu**, so it cannot be missed. "NOT YET" makes it cheap to defer |
| D9 | the board's group split | 1 in-system + 2 cross-system; or 3 drawn freely | **1 + 2**, the owner's 2:4 ratio |
| D10 | encounter-given offers with a full log | grey (LOG FULL); or hide the choice | **grey**: the player learns the log is full, and a fact greys (§47) |
| D11 | where the log code goes if SCR cannot take +1 KB | SCR; STC (63 idle); or C2 | **SCR**, taking its KB step |
| D12 | a step's talk ending with no `mstep` | FAILED (as 8.5); or the step stays | **FAILED for ARRIVE/SHORT**: the place is resolved and cannot be met again, so an open step would hang |

---

## 20. What this plan is NOT

- It is not the TEXT. The owner writes or approves the words (OUTSTANDING
  2.B). The five examples are a first draft in the game's voice.
- It is not the endgame's content.
- It is not the paging of text from disk (OUTSTANDING A6). Missions ride
  the sets, which are already rolled and resident. A6 decides how many
  sets a run can hold.
- It is not a change to the kernel: no `kernel/` file, no `OSAPI_*`
  slot.

---

## 21. THE OWNER'S DECISIONS (2026-12-09, binding; they override the plan above)

*"I think all of this works, lets build the mission system out"* - with:

1. **The board is at a station, and CROSS-SYSTEM offers reroll per
   station visit.** (*"need to refresh pretty much per station, because you
   might well roll a bad one (not on your route). That doesn't mean we need
   infinite mission types loaded, just that they reroll the where they
   are/go"*.) The loaded mission types stay the run's rolled sets; which
   are offered and WHERE they go is a pure function of the run seed, the
   station and `RRRN_JUMPS` (so a recording replays it) - 11.2's
   `epoch = run_jumps >> 2` is replaced by `run_jumps` itself. *"They
   should almost never try to move you backwards; and if they do, they give
   much bigger rewards"*: BACKWARD is a target deeper than the origin
   (lanes to REGULUS); a draw under `BACK_P` 16/256 picks one, and it pays
   x `BACK_MULT` 2 (both PROPOSED) - REGULUS-SPEC 24.4.1.
2. **IN-SYSTEM missions FAIL if the player leaves the system**;
   CROSS-SYSTEM missions LAPSE by lanes counted from the next target
   (`MD_LIMIT` is slack past the shortest way, counted again at each new
   target) - 24.7.
3. **Pay scales by tier WITH randomness inside the tier**, seeded and fixed
   at acceptance: `scale(V0) x (28 + r) / 32`, r 0..7 - 24.8.
4. **Reputation**, built cheaply and LAST, as its own wave **M4R**: 6 bytes
   (`RRRN_STAND`), moved by `rep`, read by (a) a station price modifier,
   (b) docking refused at or below a floor, recoverable by a fine that
   only that faction's stations ask, (c) TRUSTED faction offers and
   `ifrep`. Its bytes are reported apart; past about 600 bytes of code it
   stops at the design - 24.10.
5. **DOCK step talks open before the station menu** (D8 as recommended).
6. **A full log greys an encounter's offer**, and *"the
   abandoned/failed/finished don't count against this. They can push
   out"*: only ACTIVE missions count toward the six. Built as: every
   ending frees its slot at once (24.7), so there is nothing ended to push.
7. **A step talk that ends without `mstep` at an ARRIVE/SHORT step is
   FAILED** (*"How would this happen? But ok"*): the packer REFUSES a step
   talk with a path to END and no `mstep` unless the talk says `failend`,
   so it is an authoring error caught at build time; the run-time rule is
   the backstop - 24.2, 24.6.

Also (from before): 6 active + a 7th slot for the endgame; no per-mission
seen bits; mission cargo ejected = cancelled; planets are just event
places; comedy in the writing only.

**Departures found while building** (each is in REGULUS-SPEC 24):
- the log entry's `ML_REC` is the header's POOL INDEX (`ML_HDR`), its set
  id the check - one multiply instead of a set walk in every module;
- mission crates are items 232..238 (D7's 240..246 are the armoury's
  instances);
- the NAME table sits at the END of a set, reversed, so nothing that reads
  a set's front moves;
- `SF_MSN` is 04h (02h is THE BASE's `SF_BASE`);
- the rivals are RELATIONS' most hostile, lowest id of a tie (GORSE ->
  SCALLYWAGS and KLANG -> ORG, where 8.1's example list read ORG and FEDS);
- `MS_WHERE` is the missions' own six relations (24.4.1), not INTEL's WHERE
  with two added: INTEL's candidates must LACK a kind, a mission's must
  not;
- NAV's notes go through `RF_LOST`'s link text: the 31 numbered notes are
  full.

---

## 22. THE STORIES (checked = built and seen; the rest planned)

- [x] M1: SPEC 24 written; `rrmsn.py` the reference; the pack takes
  triggers 4 and 5 and names; `rrtalk` builds the ops; the RUN block +80,
  SAV v14, STATE 11 KB, `RR_ABI` 138; trade goods a flag test; `I_MSN`.
  BUILT host-side (t_regulus_msn). The ops stay RESERVED in `rrtalk` (a
  shipped talk may not name them) until M2's guest code, so the MISSIONS
  set (`rrenc.MSN_SET`, art/encounters/missions.txt) is built by the host
  row in drafts mode and is NOT in REGULUS.ENC yet.
- [x] M2 *(ticked at the wrap-up, 2026-12-18: built, and played in the owner's two full runs)*: a talk-given mission (m5's shape) is taken, its step fires at its
  place, it completes; eject cancels; lanes lapse; leaving fails an
  in-system one. **BUILT, held exact on the host, NOT YET SEEN IN PLAY**:
  the guest's ops (TLK), firing, resolution, KILL/GONE and the lanes
  (NAV), the eject's cancel (STN) and the MISSIONS set in REGULUS.ENC;
  `regulus-msn-exact` holds the assembled code to `rrmsn`. m5's first step
  is a DOCK, so "it completes" waits on M4. The DEPARTURE (SITE steps
  waiting at ANY place of their classes) is CLOSED by MS below.
- [x] M3: `L` shows the log; Enter goes to the target; `!` and the diamond;
  Del abandons. **Seen in play** on CGA, Hercules and VGA by
  `regulus-mission-log` (the log poked, not taken: a real take waits on
  M4's DOCK steps). SCR +1,453 bytes, against 900-1,300 planned.
- [x] M4: MISSIONS lists up to 3 offers that change every visit; DOCK
  steps; m1-m4 play. **BUILT; the board and the DOCK step SEEN IN PLAY**
  on CGA, Hercules and VGA by `regulus-mission` (SPEC 24.9 changed first:
  the board is TLK's BOARD talk, not an STN page). A take off the board,
  its log entry and crate, and a DOCK step's talk before the menu that
  pays and frees the slot are seen; a whole chain FLOWN (m3's hunt, m1's
  ARRIVE) is NOT - held exact on the host only. *(2026-12-10: m1 and m3
  are now FLOWN end to end on CGA, Hercules and VGA by
  `regulus-mission-flown` - taken off a board, the step fired at its
  place, completed, paid, the slot freed, every log byte rrmsn's; it
  found the at-once talk of a step WITH A SHIP never opened, fixed in
  SCR's ne_scr. m2, m4 and m5 are not flown.)* TLK +1,202 (slot M5 18
  KB), STN +358, SCR +9.
- [x] M4R: standing moves prices, refuses docking (a fine reopens), gates
  TRUSTED offers. BUILT at RR_ABI 143 (SPEC 24.10 amended first: PAY's
  `unbar` turns the talk's way back to the station, no `dock`). Prices
  held exact on the host (`t_regulus_stn`, random standing in a run) and
  the level read on the glass; BARRED, its LEAVE launch, the fine and the
  docked menu SEEN on CGA, Hercules and VGA by `regulus-mission`. TRUSTED
  rows and `ifrep` were built in M4 and M2. 150 bytes of code (core +46,
  STN +73, TLK +31) and 112 of talk; launch headroom 20 KB.
- [x] MS: a mission step names a SPECIFIC place made for it - a MISSION
  SITE (SPEC 24.4.5, the owner 2026-12-10: "it should be a thing ... marked
  in the system map"). BUILT at `RR_ABI` 150, held exact on the host
  (`regulus-msn-exact`: the site table, the spend, the full-table refusal,
  NAV's fire at that POI only, five red arms; `regulus-site-exact`,
  `regulus-intel-sites`): kind 12 made KNOWN in a run-time record at
  placement, its POI WRECK-kind standing as the step's model, fired there
  and only there, released when the step moves on or the mission ends.
  m2's barge (a derelict, 51) and m4's tanker (the corvette, 28) are
  converted. The map's mark (the FILLED diamond in `NVC_HOT`, and `!` in
  the list) is LOOKED AT on CGA, Hercules and VGA in one boot each; a
  whole chain flown to the site is NOT yet seen - that is the mission
  rows' (`regulus-mission`). NAV +291, SCR +130, STN +208 bytes; bss and
  the launch claim unchanged.

