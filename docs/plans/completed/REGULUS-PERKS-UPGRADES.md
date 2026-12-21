# REGULUS: the real list of perks and upgrades (BUILT 2026-12-13)

*Moved to completed/ 2026-12-18; what it leaves open - the UPGRADE KIT loot and the deferred perk upgrade - is carried in [REGULUS-OUTSTANDING.md](../REGULUS-OUTSTANDING.md)'s* Known NOT built.

The owner, 2026-12-12: *"We can start coming up with a 'real list' of perks
and upgrades. We know at least one final perk: giving them 1, or maybe 2,
jump fuel when starting. And an upgrade is 'another perk slot'. I think the
rest were prototypes, though some might be worth keeping; I haven't looked
in a while."*

**BUILT 2026-12-13** (`RR_ABI` 183, `RRRS_V` 21, `RR_SIMVER` 72, `GALVER` 6):
the owner's final list - ten perks, ten upgrades - is REGULUS-SPEC
15.10.2-15.10.6, which is now the contract; this file is the design record
and the inventory it started from. Where they differ, the SPEC wins. As
built, the decisions this file left open:

- **The list** (15.10.3, 15.10.4): RESERVE CAN, HAGGLER, NEST EGG,
  SMUGGLER, FRIENDS IN PORT, CONTRACTOR (+25% pay; an ABANDON costs 1
  standing with the giver's faction), WIDE HOLD, SPARE HARDPOINT, KEEPSAKE,
  JINK; PERK SLOT 2/3, JUMP TANK I-III, RESERVE CAN II, MEMORIAL FUND I-II,
  FUEL ATLAS, STARTER PURSE. IRON HULL, FLARE RACK, STEADY BEAM and MANTLE
  are gone; BRAKA's and TALIA's kits are utilities, fitted first.
- **Names**: the list's name column is 13 cells, so FRIENDS IN PORT shows
  as PORT FRIENDS, SPARE HARDPOINT as HARDPOINT, RESERVE CAN II as RESERVE
  II, MEMORIAL FUND I/II as MEMORIAL I/II (each description says the full
  name).
- **SPARE HARDPOINT** gives a one-slot hull a second slot that takes what
  its first takes; two is the most (the record's two utility bytes), so it
  greys on the four two-slot hulls rather than being sold as nothing.
- **JINK** doubles the evasion term (`e >> ev_sh`), base miss and `ev_max`
  unchanged; carried in the derived block's `profile` bit 7.
- **FUEL ATLAS**: the scan's FUEL odds move a quarter of the way to the
  node's truth (a fuel node up towards 100, any other down towards 0).
- **The tanks**: 3, 3, 4, 4, 5, 6, 5, 5 (WREN .. MAGPIE); `RP_TANK` 3.
- **Icons**: the own-glyph table had room for one new icon (`star`,
  KEEPSAKE); HAGGLER shares NEST EGG's coins, CONTRACTOR the perk-slot
  icon, FUEL ATLAS HARDPOINT's sight.

- **Bytes**: SHL +925, STN +67, SCR +141, FLT +9, the spine +11, NAV 0
  (REGULUS-SPEC 15.10.6's costs).

- **Prices: the CROWNS balance pass 1** (2026-12-13, `RR_ABI` 186,
  REGULUS-SPEC 15.10.7): every price below and in sections 1-3 is the
  FIRST pass. The award went to 50 a system, 30 a lane, 8 a kill, 500 for
  REGULUS (section 3.5's arithmetic assumed 10/5/3/100), and the store to
  a ladder - perks RESERVE CAN 100, NEST EGG 100, PORT FRIENDS 150, WIDE
  HOLD 150, HAGGLER 200, CONTRACTOR 200, KEEPSAKE 200, SMUGGLER 250,
  HARDPOINT 300, JINK 300; upgrades JUMP TANK I-III 150/300/500, STARTER
  PURSE 150, RESERVE II 250, PERK SLOT 2/3 400/1,200, FUEL ATLAS 400,
  MEMORIAL I/II 500/1,200; ships KITE 250, PILGRIM 300, CORSAIR 350, MAGPIE
  350, LANTERN 450, ATLAS 600, MASTIFF 800. A run 1 now pays a novice about
  500 CROWNS and a competent player about 740 - a ship and one or two items -
  and the whole store is some 15-21 runs (section 3.5 aimed at 30-50).

The deferred perk-upgrade (section 0's "one of the weaker perks should get
an upgrade of its own") is NOT built and has no reserved row: the owner
kept the upgrade page at exactly ten (2026-12-13).

*The rest of this file is the design as it stood before the build.*

**DESIGN ONLY: nothing below is built** except what section 1 says is.
Section 1 is the inventory as the tree has it today
(`claude/space-combat-sim-plan-ghcnlx` at `394bd1186`). Section 2 specifies
the owner's two decided items. Section 3 is the proposed list. Section 4
is the open questions. REGULUS-OPEN-QUESTIONS Q1 ("the Crown Store's
stock and the perks", deferred until after missions and encounters) is the
question this answers. REGULUS-OUTSTANDING 2.G and 3 scoped the system;
this file designs it.

Every price below is a FIRST PASS in CROWNS. Every effect number is a host
knob for the balance pass. "Guest bytes" are estimates (GUESS) unless the
row says MEASURED.

---

## 0. The owner's answers (2026-12-12) - these override section 3 where they differ

Everything in the catalogue today is a PLACEHOLDER: nothing has shipped, so
nothing is refunded and no old entry has to be kept for a save's sake.

**Upgrades**
- JUMP TANK: keep, but **three levels at most**, and ships' own jump tanks
  come DOWN to make room for it: it is a "stock up ahead of time" upgrade,
  and a ship that already carries 8 upgraded to 12 holds two thirds of a run,
  which makes fuel scarcity pointless.
- SPARE HARDPOINT: better as a PERK than an upgrade, and it must work on
  every ship (not a chosen few).
- FUEL ATLAS: could work, but marking the guaranteed fuel nodes is too
  strong. Rework it as "the galaxy scan's FUEL odds are more accurate" -
  better information, still not certainty.
- MEMORIAL FUND: could work.
- PERK SLOT (another perk slot): decided (section 2).

**Perks**
- "Fits a utility at the start" is not a model for many perks - keep it for
  two or three at most (WIDE HOLD and one or two other useful ones).
- RESERVE CAN (start jump fuel): decided (section 2).
- Keep / like: HAGGLER (liked), NEST EGG (good), SMUGGLER (ok), FRIENDS IN
  PORT (ok), CONTRACTOR (ok), WIDE HOLD (yes).
- Maybe: JINK, KEEPSAKE ("interesting, maybe").
- Drop: FUEL CONTACTS (too powerful); LANE SENSE (it is the LANTERN's and a
  utility's job already); HARDENED HULL (there are already several ways to
  get hull); QUIET DRIVE (a utility covers it); COUNTERMEASURES (flares are
  limited by their cost, not by how many are mounted); SCAVENGER (a ship and
  a utility already do it).

**Second round (2026-12-13)**
- KEEPSAKE: in ("seems fine").
- The list stays at 10 or fewer, so no scrolling store page is needed:
  RESERVE CAN, HAGGLER, NEST EGG, SMUGGLER, FRIENDS IN PORT, CONTRACTOR,
  WIDE HOLD, SPARE HARDPOINT, KEEPSAKE, and ONE of JINK or HAUBERK
  (pending the owner's pick; JINK "seems very powerful").
- CONTRACTOR's downside (more standing lost on a FAILED mission) is OK in
  principle, but an ABANDON costs no standing (24.7), so failures that do
  not end the run are rare: the downside may need to cover abandons too.
- RESERVE CAN II: yes (room on the upgrade page) - and one of the weaker
  perks should get an upgrade of its own too (which one: pending).
- A test cheat at the hub (+5000 CROWNS) is being built so the owner can
  try perks and upgrades.

**Rounding to nothing** (the POWER grade on a FLINT, 2 damage, changed
nothing - "spending 200/600/1000+ credits on something that SAYS it does
something, then does nothing, is not good"): every purchased grade must
change the stat it names. DECIDED and BUILT 2026-12-12: a MINIMUM STEP per grade
(REGULUS-SPEC 12.7.5.1, `RR_SIMVER` 68) - every grade at least a unit past the one
below it, as flown, proved for every weapon and part by `rrship.minstep_problems`.

## 1. The inventory: what exists today, exactly as built

### 1.1 Where it lives

| piece | host (normative) | guest |
|---|---|---|
| the catalogue: every ship, perk and upgrade, one 10-byte row each (`RRCE_*`: kind, op, price, arg, prerequisite, flag, bit, fit) | `tools/rrship.py` `CATALOGUE` (`_ce`), `cat_buy`, `cat_owned`, `cat_open` | generated `build/rrgen/rrshipf.inc` (`rrshp_cat`); words and icons in `build/rrgen/rrnewrun.inc` |
| the effect ops | `OP_CLASS` 1, `OP_PSLOT` 2, `OP_JTANK` 3, `OP_CREDITS` 4, `OP_UTIL` 5, `OP_JFUEL` 6 | `RROP_*` |
| NEW RUN's pages (SHIPS, PILOT, UPGRADES, PERKS, the HUB), buying and fitting | `tools/rrnewrun.py` (`page_store`, `nofit`, `entry_state`) | `apps/regulus/rrshlnr.inc` (`nr_buy`, `nr_fit`, `nr_nofit`, `nr_picked`, `nr_jtank`, `nr_pslots`, `nr_store`, `nr_fitting`) |
| what a run starts with | `rrship.run_start_terms`, `new_run`, `pilot_kit` | `apps/regulus/rrshl.asm` `sh_nrun3`, `sh_nperk`, `sh_nset` |
| the run's level read in flight and docked | `rrship.jtank_of` | `rrabi.inc` `RR_JTANK` (fenced at 4), `RR_JROW`; `rrnav.asm` `nv_tanks`; `rrstn.asm`'s class row |
| META (per save slot) | `rrship.META`: `pts` (the CROWNS), `perk_slots` (1..3), `perks_owned` (a dword, a bit a perk), `store[0]` the jump tank's level, `store[1]` upgrade flags (`UPF_PURSE` 01h), `store[2..15]` and `resv[20]` free | `RRMS_PTS`, `RRMS_PERKS`, `RRMS_POWNED`, `RRMS_STORE` |
| the run's picks | `run_perks` (4 bytes: three picks as perk index + 1, then the tank level) | `RRRN_PERKS` 136; NEW RUN's picks in STATE `RRST_NPICK` (a word, **three picks of 3 bits**) |
| how CROWNS are earned | `rrgal.meta_award`: 10 a system visited, 5 a lane, 3 a kill, 100 for REGULUS; x120/100 when the EFFECTS reach REGULUS (REGULUS-SPEC 19.7.1) | SHL's `sh_award`, `sh_efx` |

REGULUS-SPEC 15.10 is the contract for the pages and the store, 27.5 and
27.13 for RESERVE CAN, 19.4.1 for PANNIER's cells and 25.2 for the pilots'
kits.

### 1.2 The PERKS (picked per run, one perk slot each)

The code calls all of them placeholders (`# PERKS (placeholders)`).

| # | perk | price | op | effect at the run's start | works? |
|---|---|---|---|---|---|
| 1 | IRON HULL | 250 | UTIL | a HAUBERK fitted (+40 hull) | yes, where a utility slot is free. **Dead on KITE and LANTERN** (no free slot) |
| 2 | FLARE RACK | 150 | UTIL | a QUIVER fitted (+4 flares) | the same. **BRAKA's kit points at this row** |
| 3 | STEADY BEAM | 300 | UTIL | a SQUIRE fitted (+12 beam/gun area) | the same; worth something only with a beam or a gun fitted |
| 4 | MANTLE | 350 | UTIL | a MANTLE fitted (+40 shield on demand) | the same. **TALIA's kit points at this row** |
| 5 | WIDE HOLD | 200 | UTIL | a PANNIER fitted (+2 cells) | the same, **and refused on the ATLAS** (no PANNIER cells, 19.4.1) |
| 6 | NEST EGG | 200 | CREDITS | +300 credits | yes, on every class |
| 7 | RESERVE CAN | 150 | JFUEL | the jump tank starts at 1 (`perk_jfuel`) instead of empty | **yes** - the one perk built for the game as it is now (27.13) |

Where each utility perk can go (the class's stock fills a slot first;
`util_ok` decides the rest):

| class | utility slots | stock | free slots for a utility perk |
|---|---|---|---|
| WREN, CORSAIR, MASTIFF | 1 | none | 1 |
| KITE | 1 | COURSER | **0** |
| PILGRIM, ATLAS | 2 | THISTLE | 1 |
| LANTERN | 2 | FETCH, COURSER | **0** |
| MAGPIE | 2 | GLEANER | 1 |

### 1.3 The UPGRADES (permanent, the slot's, bought for CROWNS)

| upgrade | price | op | effect | works? |
|---|---|---|---|---|
| JUMP TANK I | 150 | JTANK 1 | +1 unit of jump tank capacity, every class | yes (NAV and STN read the level) |
| JUMP TANK II | 250 | JTANK 2 | +1 more (prerequisite I) | yes |
| JUMP TANK III | 400 | JTANK 3 | +1 more | yes |
| JUMP TANK IV | 600 | JTANK 4 | +1 more (ATLAS 12, the pip field's 12) | yes |
| PERK SLOT 2 | 300 | PSLOT 2 | a second perk slot | yes |
| PERK SLOT 3 | 700 | PSLOT 3 | a third (prerequisite 2); `PERK_SLOTS_MAX` 3 | yes |
| STARTER PURSE | 200 | CREDITS 250, flag `UPF_PURSE` | +250 credits every run | yes |

The SHIPS page sells the seven class unlocks (KITE 300, CORSAIR 400,
MASTIFF 600, PILGRIM 350, ATLAS 500, LANTERN 450, MAGPIE 400; the WREN is
always owned). Those are real and outside this plan.

**Totals**: every perk 1,600 CROWNS, every upgrade 2,600, every ship 3,000.

### 1.4 The run-time upgrades (credits, at stations)

These are the IN-RUN half and are not CROWNS purchases. They are listed so
the meta list does not duplicate them.

| kind | what | how it is got | built? |
|---|---|---|---|
| OUTFIT GRADES | a byte `(stat << 4) \| grade`, grades 1-3, two a slot (`RRSH_UPG`, 8 bytes). A weapon's 12 stats (RATE, POWER, SHIELD-/HULL-BREAKER, EFFICIENCY, MAGAZINE, PIERCING, RANGE, VELOCITY, SEEKER, FOCUS, COOLANT); the SHIELD part's CAPACITY and REGULATOR; the PLANT's OUTPUT and STORE (REGULUS-SPEC 12.7.5) | bought at OUTFIT: `UP_VALUE` 200 x (2g - 1) at the station's level (200 / 600 / 1,000 at level 100). A weapon's grades belong to that weapon (an UPGRADED INSTANCE in the ARMOURY, 8 entries) and sell at half their value | yes (19.18.5) |
| TALK GRANTS | `upgrade U` / `canup U` for the four ship upgrades (SHIELD_CAPACITY, SHIELD_REGULATOR, PLANT_OUTPUT, PLANT_STORE), free, one grade, at once | an author's choice in a talk | yes (20.13.2) |
| PARTS | PLATING, QUICK DRV and the other parts fitted into SHIELD, PLANT, DRIVE, ARMOUR at OUTFIT for a fee | bought or looted | yes (19.18.5.1) |
| UPGRADE KIT (loot) | *"a looted upgrade KIT installs for 10% of its value"* (12.7.5) | loot | **NOT BUILT**: no kit item exists (`ITEM_N` 47 has none) |
| THE DERIVATION | `rd_derive` (`rrderive.inc`, 589 lines) folds class, parts, upgrades, utilities and cargo into the flown stats. Since `RR_ABI` 147 one copy, STN's, which FLT far-calls; SHL assembles only `rd_reprieve` | - | yes (12.7.13, 12.7.13.1) |

### 1.5 The pilots' kits (REGULUS-SPEC 25.2)

| card | pilot | background | start credits | kit | how the kit is applied |
|---|---|---|---|---|---|
| 0 | VANCE | DRIFTER | 500 | credits (shown) | the background's credits |
| 1 | BRAKA | EXILE | 250 | QUIVER | **FLARE RACK's perk row**, fitted as a 4th pick |
| 2 | ODA | SALVAGER | 450 | credits | background |
| 3 | MOREL | LANE PILOT | 300 | JUMP TANK +1 level | added to `run_perks[3]` |
| 4 | TALIA | DESERTER | 250 | MANTLE | **MANTLE's perk row**, a 4th pick |
| 5 | ISKRA | CARTOGRAPHER | 350 | none | - |

Every background also carries one EFFECTS in the hold.

### 1.6 What is wrong with it today (found in this pass)

| # | finding | kind |
|---|---|---|
| F1 | **Two utility perks on a one-slot hull: the second is silently lost.** WREN with IRON HULL + FLARE RACK fits the HAUBERK and nothing else; the FLARE RACK's slot is spent and the page never says so (`nr_nofit` and `rrnewrun.nofit` test a pick ALONE). Checked on the host: `run_start_terms(WREN, 0, picks=[IRON HULL, FLARE RACK])` gives `utils [8, 0]`, flares +0 | BROKEN |
| F2 | **A pilot's utility kit is lost the same way.** BRAKA on a WREN with IRON HULL picked: the kit's QUIVER finds no free slot and is dropped (checked on the host) | BROKEN |
| F3 | **Five of seven perks do nothing on KITE and LANTERN** (no free utility slot); WIDE HOLD nothing on the ATLAS. They grey with a reason, so this is not a bug, but it is why "a perk is a free utility" does not work as a design | DESIGN |
| F4 | MOREL's +1 tank level is lost on a slot that owns JUMP TANK IV: `run_perks[3]` = 5, which `RR_JTANK` fences to 4. The host's `jtank_of` does not fence, so a host caller handed level 5 disagrees with the guest by one unit | MINOR, host/guest mismatch |
| F5 | **The pick encoding holds 7 perks at most.** `RRST_NPICK` is three picks of 3 bits (perk index + 1, 0 none), and the catalogue is at 7. An eighth perk needs the encoding widened first | LIMIT |
| F6 | **The PERKS and UPGRADES pages do not scroll.** A row is two grid lines from line 2, so about ten entries fit; UPGRADES is at 7, four of them JUMP TANK's levels | LIMIT |
| F7 | The utility perks are the same gear an outfitter sells for credits. None changes a rule, and none touches fuel, trade, standing or salvage, the systems the game has now | DESIGN (prototype) |
| F8 | Stale text: REGULUS-SPEC 15.10 still says "six PERKS", "+10 jump fuel a level" and lists WIDE HOLD as refused on the WREN and PILGRIM (both take a PANNIER since `RR_ABI` 162 and 176). REGULUS-OUTSTANDING 3's table has the same three errors | DOCS |

**Overlaps**: FLARE RACK, MANTLE and the pilots BRAKA and TALIA are one
mechanism (`OP_UTIL`), so a retired perk row takes a kit with it unless the
kit is re-pointed (3.6). NEST EGG and STARTER PURSE are the same op, one
per run and one forever. MOREL's kit and JUMP TANK are the same level.

**Verdict**: RESERVE CAN is real. PERK SLOT 2/3, JUMP TANK and STARTER
PURSE are real mechanisms whose prices are placeholders. NEST EGG is real
but plain. The five utility perks are prototypes.

---

## 2. The owner's two decided items

### 2.1 START JUMP FUEL: the perk RESERVE CAN, with a second rank

It exists (1.2, #7). What changes is a second rank, and its price.

| | rank I (the perk) | rank II |
|---|---|---|
| what it is | the PERKS page's RESERVE CAN, picked into a perk slot | an UPGRADES row, **RESERVE CAN II**, prerequisite: the RESERVE CAN perk owned |
| effect | the jump tank starts at **1** unit | the same perk, once picked, starts it at **2** |
| needs a perk slot | yes | no: it improves the perk, it does not fit anything |
| price (first pass) | 150 (today's) | 300 |
| applied by | `sh_nperk`'s `RROP_JFUEL` arm (built) | the same arm: `test byte [sh_meta + RRMS_STORE + 1], RRSHP_UPFCAN2` / `jz` / `inc` |

**Why a rank as an upgrade and not a second perk.** It uses what is
built: an UPGRADES row whose op is none and whose flag is a `store[1]`
bit is what STARTER PURSE already is, and `cat_buy` / `nr_buy` already set
the flag for any such row. Rank I costs a slot; rank II costs CROWNS once.
That gives the player a real choice early (spend a slot on the safe
start) and something to buy later (make the slot worth more). The same
pattern can rank any other perk later (3.4).

**What it does to the game.** A run starts docked at the home system's
first station, which sells `jhome` = 2 units (27.5). Today a WREN (tank 4)
can buy 2 and leave with 2: one lane of 1-2, or not one of 3. With rank I
it leaves with 3 (any single lane), with rank II with 4 (a full WREN
tank). The cost is the slot, and credits not spent on fuel at 90 a unit.

*Amended 2026-12-12 by REGULUS-SPEC 27.6.1 (the owner's "every starting
station has sold jump fuel"):* the first station now sells NONE - the
home's `jhome` units are at its other stations, a flight of ~5.5 subspace
units away - so rank I at 1 unit would leave home at once only where the
home's cheapest lane costs 1 (84.6% of galaxies). To keep "the perk skips
the flight", `perk_jfuel` was built as **3** - and the owner set it back to
**1** (2026-12-13): "RESERVE CAN is to give them a slight boost, not skip
trips to POIs or stations." Rank II's +1 would make it 2.

**Guest cost**: rank I 0 (built). Rank II about 9 bytes in SHL plus one
catalogue entry (about 122 bytes of SHL's image with its words and icon,
REGULUS-OUTSTANDING's DERIVED figure). No save version: `store[1]` has 7
free bits.

**The balance pass must set**: `perk_jfuel` (1) and rank II's +1; both
prices; and `rrgal.py fuelcheck`'s `minimal` must run with a start of 0,
1 and 2 so that the guarantee (27.6) holds without the perk and the perk
does not make the first stations' 2 units irrelevant.

*The alternative, if the owner prefers one row*: a single RESERVE CAN
that gives 2, priced about 300. It is simpler and loses the "buy the
upgrade later" step. Open question 1.

### 2.2 ANOTHER PERK SLOT: the upgrades PERK SLOT 2 and PERK SLOT 3

They exist (1.3). What this specifies is that they stay as they are, at
new prices, and that **three is the most**.

| | PERK SLOT 2 | PERK SLOT 3 |
|---|---|---|
| effect | a second perk fitted to every run | a third |
| prerequisite | none | PERK SLOT 2 |
| price (first pass) | **400** (today 300) | **900** (today 700) |

**Why three is the ceiling.** NEW RUN's picks are three fields of
`RRST_NPICK` (one word of STATE) and three bytes of `run_perks`; the
fourth byte of `run_perks` is the tank level, and a pilot's utility kit
rides a fourth "pick" that is never stored. A fourth slot means a STATE
word moved and a save version. Three is also the common roguelite count
for a list of 10-15 perks: a third of the list per run.

**Why the price rises.** A slot multiplies the value of every perk owned,
so it is the strongest upgrade in the store. The second slot should come
after a player has bought two or three perks (about two to four runs of
award, 3.5); the third should be a mid-game goal.

**Guest cost**: 0 (built); the prices are catalogue data.

---

## 3. The proposed real list

### 3.1 What a perk is, and what an upgrade is

| | a PERK | an UPGRADE |
|---|---|---|
| lasts | one run: fitted at NEW RUN into a perk slot | forever, for the save slot |
| shape | **a rule changed**, mostly with a cost or a playstyle attached: a choice of how to play this run | **broadens** the player: more slots, more capacity, more information, a rank of a perk |
| bought | once for CROWNS, then free to fit in any later run | once (or once a level) for CROWNS |
| not | free gear the outfitter sells (F7) | a duplicate of an in-run OUTFIT grade |

Rules for the list:

1. **Every perk works on every class**, so no perk greys on a hull (F3).
   WIDE HOLD is the one exception kept, and it says why.
2. **Every perk touches a system the game has now**: jump fuel, trade and
   contraband, standing and missions, combat by tier and evasion,
   salvage and skimming, the hold, the EFFECTS rule.
3. **Each perk is one knob or two**, read where its rule already lives.

### 3.2 How a perk reaches the modules (the shared mechanism)

Today only SHL reads the picks, once, at NEW RUN. A rule-changing perk is
read by NAV, STN, SCR or FLT during the run. Proposed:

- **`RRST_NPICK` widened to three 5-bit picks** (15 bits, still one word;
  room for 31 perks, matching `perks_owned`'s 32 bits). `sh_nperk`'s and
  `nr_picked`'s shift and mask move from 3 to 5 bits (about 10 bytes). F5
  is then closed.
- **A PERK FLAGS word, `RRRN_PFLAGS`, in the RUN block's UNSAVED part**,
  made by SHL from `run_perks[0..2]` at NEW RUN and at CONTINUE (one
  table, a bit a perk; about 25 bytes of SHL). A reader tests one bit
  (`test byte [es:RRST_RUN + RRRN_PFLAGS], PF_x`: 5-6 bytes). Nothing is
  saved that is not saved today, so **no save version moves**.
- **A perk that changes a flight rule** (JINK, HARDENED HULL,
  COUNTERMEASURES, SCAVENGER) is read by `rd_derive` (STN's one copy) and
  carried in the DERIVED block, the way a utility's terms are. FLT never
  reads the flags word, so the black box replays from what it already
  records. Those that change `rrsim`'s tick bump `RR_SIMVER`.
- **The PERKS page scrolls** (F6): a window of 9 entries over the list,
  the cursor kept on screen (about 80-120 bytes of SHL, GUESS). Needed
  for anything past about ten perks.
- **The pilots' utility kits re-pointed** (F2, F3): `rrshp_pkit` names a
  UTILITY id rather than a perk row, so retiring FLARE RACK and MANTLE
  does not take BRAKA's and TALIA's kits with them, and the kit is fitted
  FIRST, before any pick, so it is never dropped (about 10 bytes of SHL).
- **A utility perk refused when its slot is already spoken for** (F1):
  `nofit` counts the picks and the kit against the free slots, so a
  second utility perk on a one-slot hull greys `SLOT TAKEN` (about 20
  bytes of SHL). With 3.6's retirements this applies to WIDE HOLD alone.

**Catalogue data**: about 122 bytes an entry (REGULUS-OUTSTANDING's
DERIVED figure: a 10-byte row, a name, two description lines, a 16 x 16
icon). The list below is 14 perks and 10 upgrade rows against today's 7
and 7, about **+1.2 KB of SHL's image**, in the title half that is dead
during a run (the RAM audit's C2). Slot M1 had little idle at the last
measure, so `make regulus`'s `rrbudget:` line decides whether the words
need packing first.

### 3.3 The PERKS (14)

Prices are first passes against today's award (3.5). Guest bytes exclude
the catalogue entry (about 122 each) and 3.2's shared mechanism.

#### Jump fuel and the route

| perk | what it does | the choice it makes | price | guest: where, ~bytes | the balance pass sets |
|---|---|---|---|---|---|
| **RESERVE CAN** (kept; 2.1) | the jump tank starts at 1; 2 with RESERVE CAN II | a slot spent on a safe first lane, or on something that pays later | 150 | built; rank II SHL ~9 | `perk_jfuel`, rank II's +1, against `jhome` |
| **FUEL CONTACTS** (new) | every station that sells jump fuel has **one more unit** for you (the stock's nibble +1, still never restocked) | the strongest answer to scarcity, but only where fuel is sold: it rewards a route through fuel nodes and does nothing in a dry stretch | 300 | the station stock read (`rrstnrec.inc`'s stock, assembled in NAV, SCR and STN) ~10 each, ~30 | the +1; `fuelcheck`'s strand rate with and without it; may need +1 at fuel NODES only if it is too strong |
| **LANE SENSE** (new) | the galaxy scan reaches **one lane further** (MASTHEAD's term with no utility), so lane costs and node facts are seen a ring sooner | information instead of power: plan the route before committing fuel. Pairs with a MASTHEAD found in a run (does it stack? a cap at +2) | 200 | `rrgal.scan_reach`'s guest (SCR) ~15 | the reach and the cap; the galaxy map's digit coverage at that reach (27.4) |

#### Trade and contraband

| perk | what it does | the choice it makes | price | guest: where, ~bytes | the balance pass sets |
|---|---|---|---|---|---|
| **HAGGLER** (new) | trade goods cost **10% less** to buy and fetch **10% more** sold, at stations and surface markets (not parts, weapons, utilities or fuel) | the trader's perk: it only pays if the run is spent hauling, and the hold size of the class decides how much | 250 | STN's market price (`role_price`'s guest) ~20. The INTEL page and galaxy scan keep showing LIST prices | the two percentages against `ROLE_PCT`; tradecheck's "no in-system loop beats PRODUCES -> TRADES" must still hold |
| **SMUGGLER** (new) | docking scans find contraband **half as often** (`dock_odds` >> 1) and a back room's sting odds are halved | makes contraband a plan rather than a gamble; worthless to a player who never carries it, and a PRIESTHOLE in the run makes it partly redundant | 300 | STN's customs roll and the talk op `scan` ~25; the back room's sting ~10 | the two halvings; `fine_pct` untouched (a caught smuggler pays in full) |
| **NEST EGG** (kept) | +300 credits at the start | the plain safe pick: credits buy fuel (3 units), repairs or an OUTFIT grade - the baseline every other perk is measured against | 200 | built | the amount, against `price_j` 90 and repair prices |

#### Standing and missions

| perk | what it does | the choice it makes | price | guest: where, ~bytes | the balance pass sets |
|---|---|---|---|---|---|
| **FRIENDS IN PORT** (new) | the run starts at standing **+4 (TRUSTED)** with the PILOT's own faction (each player pilot leans to one, `rrfac`) | ties the perk to the pilot picked: cheaper prices (x15/16) and TRUSTED board missions with one faction, but nothing with the others | 250 | SHL at NEW RUN writes one standing byte from a 6-byte pilot-to-faction table ~15 | the +4; what TRUSTED unlocks on the board (24.9) |
| **CONTRACTOR** (new) | mission pay **+25%**; a failed or lapsed mission costs **twice** the standing | mission runners earn more and must finish what they take: one board mission a system a visit (24.9.1) already limits farming | 250 | the pay op after `ms_scale` (STN) ~15; the failure's `rep` doubled ~10 | the +25% and x2; must not move `ms_scale` itself, which the encounters' tier scaling shares |

#### Combat

| perk | what it does | the choice it makes | price | guest: where, ~bytes | the balance pass sets |
|---|---|---|---|---|---|
| **HARDENED HULL** (replaces IRON HULL) | hull max **+25%**, drive **-10%** (heavier) | a fighter's perk that costs speed: slower to run from a fight, slower to evade (the evasion term is speed) | 250 | `rd_derive` (STN) ~20; `RR_SIMVER` untouched (derived stats) | the +25% / -10% against 26.13's evasion and the ttk bands |
| **JINK** (new) | evasion counts **double** (`evade_ch`'s shift one less, still capped at `ev_max`) | rewards flying: a parked or straight-flying ship gains nothing, a ship that turns and keeps speed is missed more | 300 | FLT's `evade_ch` reads a derived-block bit ~10; `rrsim` the same; **`RR_SIMVER` +1** | the shift and `ev_max`; `ttk --check` per band must still meet `TTK_TARGET` with JINK (it should not make END trivial) |
| **QUIET DRIVE** (replaces nothing; HUSH without the slot) | interceptions **x3/4** (the NAV odds byte's 12 sixteenths; with a HUSH fitted, the HUSH alone counts) | fewer fights is fewer kills, fewer pods and less salvage: a trader's or a fuel-starved runner's choice, and a loss for a fighter | 200 | NAV's `nv_tanks` sets the odds byte ~15 | the factor; no stacking with HUSH keeps the byte's sixteenths exact |
| **COUNTERMEASURES** (replaces FLARE RACK) | flare capacity **+50%** (rounded up) | missiles appear by tier; a perk for the mid game, weak early | 150 | `rd_derive` (STN) ~12 | the +50% against the missile tiers (19.9.2) |

#### Salvage, the hold and the EFFECTS

| perk | what it does | the choice it makes | price | guest: where, ~bytes | the balance pass sets |
|---|---|---|---|---|---|
| **SCAVENGER** (new) | salvage yield **+64/256** (GLEANER's term, on any hull; stacks with the MAGPIE's class bonus, not with a GLEANER) | turns wrecks and belts into income; needs fights or fields and a hold with room | 200 | `rd_derive`'s salvage term (STN) ~10 | the +64 against SALV_FIELD's yields |
| **WIDE HOLD** (kept, the one utility perk) | a PANNIER fitted at the start: +2 cells | the hold is the trade and salvage economy; a PANNIER costs credits and a utility slot in a run, and the perk saves the credits only. **Refused on the ATLAS** (no cells) and on KITE and LANTERN (no free slot) - said on the page | 200 | built; 3.2's `SLOT TAKEN` | the price only |
| **KEEPSAKE** (new) | the EFFECTS bonus at REGULUS is **+40%** instead of +20% | a pure bet on winning: worth nothing on a death, and the EFFECTS must survive breaches, pirates and the cell it takes | 250 | SHL's `sh_award` (`RRMT_EFX` 120 or 140) ~10; RESULT's `+40%` text ~8 | 140 against how often a win carries the EFFECTS |

### 3.4 The UPGRADES (10 rows, 7 kinds)

Levelled upgrades should show as **one row** with the next level's price
(`JUMP TANK 2/4  250`): today's four JUMP TANK rows become one, which is
what lets the page hold this list without scrolling (about 40 bytes of
SHL to show a level in place of four rows; F6).

| upgrade | effect | price (first pass) | status | guest: where, ~bytes | the balance pass sets |
|---|---|---|---|---|---|
| **PERK SLOT 2 / 3** | a second, then third perk slot (2.2) | 400 / 900 | built (reprice) | 0 | prices |
| **RESERVE CAN II** | the RESERVE CAN perk gives 2 (2.1) | 300 | new | SHL ~9 | price |
| **JUMP TANK I-IV** | +1 unit of jump capacity a level (one row) | 150 / 250 / 400 / 600 | built | 0 (and F4: fence the host's `jtank_of` at 4) | prices and level count; capacity is NOT starting fuel (a run still starts empty), so its worth is the second purchase at a fuel station |
| **STARTER PURSE I-II** | +250, then +500 credits every run (one row; II a second flag) | 200 / 400 | I built, II new | SHL ~10 | amounts |
| **SPARE HARDPOINT** | the four one-slot hulls (WREN, KITE, CORSAIR, MASTIFF) get a **second utility slot**. The ship record already holds two utility bytes and FLT two `putil` nibbles, so no layout moves; `uslots` becomes `uslots` + 1 for those classes under the flag | 800 | new | STN's `slot_list` / `util_ok` / OUTFIT and `rd_derive`'s slot count, SHL's start fit; ~60-120 (GUESS) plus each class's second-slot acceptance table | price; which utilities each new slot takes (the hull art decides where a PANNIER can go, 19.4.1) |
| **FUEL ATLAS** | the galaxy map marks every guaranteed fuel node (`NF_JFUEL`) from the start of a run, instead of learning them | 500 | new | SCR's `rrgmap.inc` mark ~30-50 | whether it also marks `NF_JCACHE` |
| **MEMORIAL FUND I-II** | the CROWNS award on ANY ending **+10%**, then **+20%** (after the EFFECTS bonus, before saturation) | 600 / 1,200 | new | SHL's `sh_award` ~15 | the percentages; it speeds the whole meta loop, so it is priced last |

The **rank pattern** (2.1) is available for later: a perk's rank II as an
UPGRADES row with that perk as its prerequisite and a `store[1]` flag.
`store[1]` has 7 free bits and `store[2..15]` 14 free bytes, so ranks
cost no save version until there are more than seven.

**Not proposed** (and why): a fourth perk slot (2.2); a third utility slot
on two-slot hulls (the record has two bytes; that IS a layout move); a
locker carrying an item between runs (META would hold an item and the
fence would have to admit it - a design of its own); a REPRIEVE at every
start (LAST STAND below covers it as a perk, if wanted).

### 3.5 What the prices are measured against

The award (`rrgal.meta_award`), worked by arithmetic, not measured:

| run | systems | lanes | kills | REGULUS | CROWNS |
|---|---|---|---|---|---|
| an early death | 5 | 4 | 6 | - | 50 + 20 + 18 = **88** |
| a mid-game death | 12 | 11 | 20 | - | 120 + 55 + 60 = **235** |
| a win | 20 | 19 | 35 | +100 | 200 + 95 + 105 + 100 = 500; **600** with the EFFECTS |

Proposed store: 14 perks about 3,350, upgrades about 6,000, ships 3,000 -
**about 12,000 CROWNS**, some 30-50 runs of play for everything. The first
purchase (a perk at 150-250) should come after one or two runs, the second
slot after three or four. **The playbot's per-perk sweep ("this perk
against none", over the classes) is the measure** (REGULUS-OUTSTANDING
3, item 6); the CROWNS award rates are the other half of the balance.

### 3.6 Keep, rework, retire

| today | verdict | why |
|---|---|---|
| RESERVE CAN | **KEEP** (+ rank II) | the owner's decided perk; built for the game as it is |
| NEST EGG | **KEEP** | the baseline pick; works on every class |
| WIDE HOLD | **KEEP**, with `SLOT TAKEN` (F1) | the hold is a real economy lever and a PANNIER is worth a slot |
| IRON HULL | **REWORK** -> HARDENED HULL | a rule with a cost instead of a free HAUBERK; works on every hull |
| FLARE RACK | **REWORK** -> COUNTERMEASURES | the same; re-point BRAKA's kit to the QUIVER utility first (3.2) |
| MANTLE | **RETIRE** as a perk | free gear, dead on two hulls; TALIA's kit keeps its MANTLE (3.2) |
| STEADY BEAM | **RETIRE** | worth something only with a beam or gun, dead on two hulls, and the weakest of the seven |
| JUMP TANK I-IV | **KEEP** as one levelled row; reprice | real, and the owner's way out of early stranding |
| PERK SLOT 2/3 | **KEEP**; reprice (2.2) | the owner's decided upgrade |
| STARTER PURSE | **KEEP**; add a level II | real |

**Saves.** `perks_owned` holds a bit per catalogue POSITION among the
perks, and `run_perks` the perk's index + 1. Reordering or deleting a row
re-means both. Proposed: **new perks are appended; a retired perk's row
stays as a hidden tombstone** (its bit kept, never shown, never fitted),
so no slot changes meaning and no save version moves. A slot that owned
a retired perk is refunded its price once at load (a META write; open
question 3). A LIVE run that picked one keeps what it was given at its
start (the HAUBERK stays fitted; the run reads nothing from the pick
after that except 3.2's flags, where a tombstone has no bit).

### 3.7 Later candidates (not in the 14)

| perk | idea | why not yet |
|---|---|---|
| LAST STAND | once a run, the killing blow leaves 1 hull (REPRIEVE's rule without the slot) | REPRIEVE is spent through its `putil` nibble; a slot-less one needs a sim bit, a saved "spent" bit and FLT, STN and SHL readers (~40-60 bytes, GUESS) and `RR_SIMVER`. A strong staple if the owner wants it |
| LEAN BURN | subspace jumps cost x3/4 | SUB fuel is rarely the binding constraint (skimming, 30-80 tanks); ADRIFT is the risk it would cut |
| BORROWED CREDIT | +600 credits at the start, a 900 debt to the home faction collected at its next fresh dock (20.16.3's debt) | the debt rules forgive the shortfall for -1 standing, which makes it nearly free; the run starts docked, so "the next fresh dock" needs defining. A curse-shaped perk, if the owner wants that kind |
| GAS RUNNER | a third skimming pass a giant | small; competes with LEAN BURN for the same rare need |

### 3.8 The order, if approved

1. The mechanism (3.2): the 5-bit picks, `RRRN_PFLAGS`, the pilots' kits
   re-pointed, `SLOT TAKEN`, the levelled row, the scroll. Fixes F1, F2,
   F4, F5, F6. Host: `rrship`, `rrnewrun --check`; guest: SHL.
2. The catalogue: retirements as tombstones, the reworks, the new rows,
   prices. Host first (`run_start_terms`, the new effects' reference
   functions in `rrship` / `rrnav` / `rrsim` / `rrmsn`), then each
   reader.
3. The flight-rule perks (JINK; HARDENED HULL, COUNTERMEASURES,
   SCAVENGER through `rd_derive`) with `RR_SIMVER`, recordings restamped.
4. The balance pass: the playbot sweep per perk and per class, the award
   rates, `fuelcheck` and `tradecheck` with each relevant perk on.
5. REGULUS-SPEC 15.10 rewritten (F8) and REGULUS-OUTSTANDING 3 pointed
   here.

kern_mega: every perk reads STATE or the derived block, which are the
same bytes there; no selector work is expected.

---

## 4. Open questions for the owner

1. **Start jump fuel**: RESERVE CAN 1 with an upgrade to 2 (recommended),
   or one perk that gives 2?
2. **Perk slots**: is three the most (recommended: a fourth is a STATE
   and save move)?
3. **Retired perks**: refund the CROWNS to slots that bought them, or
   leave them owned and hidden?
4. **Perk count**: 14 needs the PERKS page to scroll (~100 bytes of
   SHL). Or cut to the ten that fit without one - which four go?
5. **Trade-off perks**: are perks with a built-in cost (HARDENED HULL's
   drive, CONTRACTOR's standing) the style you want, or should perks be
   pure upsides?
6. **LAST STAND**: worth its bytes as a perk?
7. **Signature perks**: should each pilot's card unlock or discount one
   perk (FRIENDS IN PORT is already pilot-shaped)?
8. **SPARE HARDPOINT**: a second utility slot on the four small hulls -
   acceptable that the WREN stops being quite so bad?
