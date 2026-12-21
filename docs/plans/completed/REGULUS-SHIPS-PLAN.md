# REGULUS RUN - ships, the hold, credits and the save slots (Phase 4a)

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Waves H0-H7 are BUILT; H9 (the final pass) is the release's. Carried as polish: the title's DEBUG corner (H-S11), the inventory's several-cell marking and icons (H-S18), SHIP's call-outs, the dockmaster's art. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status (2026-12-07): REVISED with the owner's answers of 2026-12-07 (section
8). Wave H0 (contracts and host references) is built; Wave H2 (the ships in
the guest's simulation, `RR_SIMVER` 23, `RR_ABI` 38) is built - EIGHT
classes now, LANTERN and MAGPIE in (the owner), and a reserved armour
PIERCE in the weapon record. The eight hulls are WIRED (`RR_SIMVER` 26,
`RR_ABI` 58, SPEC 11.6.1 and 19.9.1): PROPS ids 30-37, the five classes
fly their own, and CUTTER, PICKET and FRIGATE are enemies promoted from
an encounter's fighter and gunship by faction and tier.** Written against `RR_ABI` 36 and `RR_SIMVER` 21 at `10b88f83e`;
H0 moves the reference to `RR_SIMVER` 22 (section 6). The whole-game plan is
[REGULUS-PLAN.md](../REGULUS-PLAN.md) (sections 9 and 10, *Owed*). The contract
is [../REGULUS-SPEC.md](../../REGULUS-SPEC.md), cited `SPEC n`; **this phase's
contract is SPEC 19**, written in H0. Where this plan and the SPEC differ, the
SPEC is right. The model for how a phase plan is written is
[REGULUS-GALAXY-PLAN.md](REGULUS-GALAXY-PLAN.md).

**Where it stands late on 2026-12-07 (`9fba4e30b`, `RR_ABI` 81,
`RR_SIMVER` 36):** every wave H0 to H7 is BUILT, with the breach applied,
the stations (services, OUTFIT, a market), the dock and launch flying the
derived ship, and the hulls wired; only H9 (the final pass) is NOT STARTED.
What is left in the stories is small (section 6.3): the title's DEBUG corner
and H on the title, the inventory's several-cell marking and icons, SHIP's
call-outs, the owner's own words and the dockmaster's art. Side tracks grew
out of this phase and are rows of section 6, all BUILT. **The owner is
play-testing and has asked for the NEW RUN screens to be redesigned** (a
New Run hub, a Crown Store with items, a pilot picker, a perk select:
REGULUS-PLAN 16.1, *Open work* row 25). Every question still open for the
owner is in [REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md);
[REGULUS-PLAN.md](../REGULUS-PLAN.md)'s *Open work, in order* is everything
left, in order, with the weapons plan's waves beside it.

This phase moves a step back from the overall plan's Phase 4 (Stations: trade,
outfitting, the economy). It builds what a station, salvage and trade will
need to make sense: **ships that differ, a hold, credits, and a front end of
save slots and a new-run flow**, and the menus around them, stubbed where
their content belongs to a later phase. Phase 4 proper (the market, prices,
part purchases, factions) becomes Phase 4b and starts from what this leaves.

**The owner's direction (2026-12-07), which orders everything below:**

> You had suggested 'The core loop: salvage, credits, and a station menu.';
> I like this, but lets move a step further back even and implement the
> requirements for those things to make sense with a pass at ships - and, we
> can do some of the menus/work surrounding those. I'm thinking the end goal
> for starting a new run is something like:
> The front splash says which Save Slot you have selected. Change slots with
> 1-9. If no save exists, one gets created. A slot can be deleted with D and
> a confirmation. So the front screen shows the save slot off to the side,
> and lets you pick between option 1 (continue run/new run) and option 2
> (Quick Skirmish).
> If you pick the first option and its a new run, you get the meta store -
> not implemented in this phase - where you can unlock things to help your
> run. Things are unlocked forever/upgraded, so you can get better and better
> starts, the core roguelite loop.
> You pick your ship type, character/background story, and any run specific
> perks/options. (We'll have perks in the meta store for you to buy, and perk
> slots - how many you can have per run - as another thing to spend meta
> credits on). The ship type selection we can do in this phase.
> After that, you are shown your galaxy seed (we'll set entering a seed to be
> a debug mode thing), and then you spawn into the galaxy. On your very first
> run of a slot, you get a few 'tutorial' screens - controls and an
> introduction to the gameplay loop, inside the viewscreen. Something that
> can also be accessed by 'H'.
> Then, on non-first runs or after the help screens, you are at a station and
> get your current character's backstory/purpose - a few lines of text in a
> conversation about why you are going to regulus. Then you are dropped into
> the station and can spend your starter credits - upgrade your ship, take
> initial missions, fill your cargo hold, etc.
> So, for these to work - ships need a cargo hold/inventory, and way to
> view/manage it. 'i' to open an inventory screen. You see a grid over a view
> of your class of ship, and what each grid square is filled with. You can
> select and eject cargo. Later, this view can be used at stations too, when
> buying things, so its on the right 3/4ths of the screen, leaving room for a
> menu in the stations on the left side. For the normal inv screen outside a
> station, that shows ship stats and state.
> Credits - You need a bank, and a way to view it (shown in the inv screen).
> And finally, we need a few more ships and to work on ships. This can come
> with outfitting. I'm thinking 6 flyable ships total, with only one unlocked
> at the start (the rest unlock with merits - though we might rename merits;
> I'm thinking story wise this is not military for most of the backgrounds).
> Different playstyle for each, not necessarily better than others but
> different.

**The owner's answers (2026-12-07)** are section 8, in their words, each
beside what it moved. The ones that reshape the plan: the class names (WREN,
KITE, CORSAIR, MASTIFF, PILGRIM, ATLAS); the out-of-run currency is
**CROWNS**; the inventory, station and parts screens draw **inside the
cockpit's viewscreen**; a hold cell holds one item TYPE and a **count**;
ejecting leaves a **pod**, and pods are picked up INTO the hold; debris
salvages into SCRAP (later); a **hull breach** loses a hold section; hull
**repair costs credits**; a **parts** model; enemies get their own, larger
table scaled by the galaxy's danger tier; the text store must **grow**.

**The standing decisions this plan obeys** (REGULUS-PLAN 16.1):

- a normal station is probably a menu in the viewscreen;
- one big item per area (a pod is a small THING, not the area's item);
- 16 debris pieces, with room for a future cargo canister;
- the keyboard layout will be reworked later;
- death UPDATES the save and pays the meta currency (CROWNS);
- F9 is the recording's save and F10 save-now;
- "take what memory it needs, grow automatically, warn early about 64KB";
- nothing is shipped until the game merges (bump formats, regenerate, no legacy readers);
- the simulation is deterministic and the host references are normative (`rrsim.py`, `rrnav.py`, `rrgal.py` and, new here, `rrship.py` first; the guest equal to them);
- **the loadout never reaches the simulation directly**: a derivation makes the stat block, and combat reads only that.

Every figure is labelled. **Measured** is quoted from the SPEC (MartyPC's
4.77 MHz 8088). **Predicted** is arithmetic from measured unit costs.
**Proposed** is a number this plan chooses, for the owner to accept or
change: every stat, size, cost, price and constant below that is not marked
measured is proposed **for balance**, and `rrship.py` holds each in one place.

---

## 1. Scope

### 1.1 What this phase delivers

- **The front screen** shows the selected save SLOT (1-9) off to the side. Each slot is one pilot: its own META (CROWNS, unlocks) and its own run.
- **Slots** are changed with 1-9, created at their first NEW RUN, and deleted with D and a confirmation.
- **Two choices** sit on the front screen, chosen with the arrows and Enter as on the options screen: RUN (CONTINUE and ABANDON RUN on a live slot, NEW RUN otherwise) and QUICK SKIRMISH.
- **NEW RUN is a sequence of pages:** the meta store (a stub), ship select, background (one background), perks (a stub), and the galaxy seed (typed only in debug mode).
- **The first run of a slot** opens tutorial pages in the viewscreen, and H reopens them.
- **Every new run** opens the backstory conversation at the home station. You start DOCKED with starter credits, and you LAUNCH from the dock (the owed launch).
- **Six ship classes** fly differently, from a stat block extended by ARMOUR (hull only, after shields), the POWER PLANT with three-way ROUTING (P), the JUMP DRIVE's charge, and MASS, which the cargo slows (top speed and turn).
- **The HOLD** is an 8 x 4 lattice of cells over the ship's outline (ATLAS 28 cells, the most the viewscreen holds); a cell holds one item type and a count. I opens the INVENTORY **inside the viewscreen**: the grid in the right three quarters, the **ship status panel** in the left quarter. You select cells and EJECT them, which leaves a **pod** you can fly into to take it back.
- **A hull breach** (the hull falling past a threshold) loses one hold section until it is repaired.
- **The station screen** is the same view with a menu in the left quarter: HOLD, REPAIR (credits), PARTS (stub), MARKET and MISSIONS (stubs), LAUNCH.
- **The contracts for what comes next** are pinned now so they move no format: parts, the enemy table scaled by tier, the text store by topic, the pod's scan, mission cargo.

### 1.2 What is NOT in this phase, and what each gets now

| not built | what this phase leaves so the later phase moves no format |
|---|---|
| the META STORE's contents | a STUB page first in NEW RUN; META's `unlocked` class mask, `store` 16 bytes and `perks_owned` per slot (SPEC 19.6); unlock costs in `rrship.py` as constants |
| PERKS and perk slots | a STUB page (`PERK SLOTS 0`); META `perk_slots`, `perks_owned`; RUN `run_perks` (4 ids, 0) |
| backgrounds beyond one | the background page with ONE background; RUN `run_bg`, META `bg_unlocked` |
| missions | the station menu's MISSIONS line, a stub; RUN `run_hooks` (32 bytes) kept; `ITF_MISSION` items, eject cancels (SPEC 19.4) |
| trade, prices, the market | the menu's MARKET line, a stub; the item table's `value`; credits exist, only REPAIR spends them |
| part purchases and the PARTS screen | the menu's PARTS line, a stub; the parts model (SPEC 19.3: six part slots per ship, a part is an item that can sit in the hold, the derivation reads the fitted parts) and a starter parts table in `rrship.py` |
| SALVAGE (debris to SCRAP) | SCRAP in the item table; the debris field's `TF_SALV`/`TF_CARGO` rolls (SPEC 12.10) unchanged; `hold_put` is the one way anything enters the hold; MAGPIE named as the class that will salvage more |
| enemy classes beyond today's three | the ENEMY table and its tier scaling (SPEC 19.9), with today's three as its first rows at tier 0 equal to today |
| LANTERN and MAGPIE | named future classes (3.6), slots 6 and 7 of the class table reserved |
| the memorial screen (G-S12) | untouched; RESULT's award line becomes `CROWNS +n` |
| the keyboard rework | new keys are chosen from the free ones and listed in SPEC 19.12 |

---

## 2. The stories

Every story is a user-visible outcome with how it is verified. *Verify* names
the host check first and then the guest row. Rows marked **(new)** are for
the trailing test agent (6.2); **(exists)** rows change their expectations.
A box is ticked when the story is BUILT on `claude/space-combat-sim-plan-ghcnlx`;
a story that is partly built says what is missing in a *Status* line, and
section 6.3 has every story's status in one table.

### 2.1 Slots and the front screen

- [x] **H-S1 The front screen shows the selected slot.** *Built in H1
  (SPEC 19.7.1): the box is four lines of 19 cells - `SLOT 3`, the state
  (`RUN AT NOMAR`, `NEW PILOT`, `LAST RUN: ...`, `EMPTY`, `SLOT DAMAGED`),
  `JUMPS 3  WREN` on a live slot or `SHIPS 1/8` (of the class count)
  otherwise, `CROWNS 140` - beside the two choices; a slot
  key redraws the box's changed cells and the choices (`regulus-slots`,
  `regulusnavkeys`' title counts).* Beside the title,
  a SLOT box says `SLOT 3` and the pilot's state: `EMPTY`, `NEW PILOT`,
  `RUN AT NOMAR  JUMPS 3`, `LAST RUN: KILLED`, `LAST RUN: ABANDONED`,
  `LAST RUN: REGULUS` or `SLOT DAMAGED`. Under it `CROWNS 140` and
  `SHIPS 2/6`. **1-9** select a slot and redraw only the box and the RUN
  line. The choice is remembered in `REGULUS.CFG` (`RRO_SLOT`). *Verify:*
  `rrship.py slots FILE` prints the box lines (`t_regulus_ship`); one boot
  per adapter by keys (`regulus-slots` (new)).
- [x] **H-S2 An empty slot becomes a pilot at its first NEW RUN** *(built:
  written in the run's first SYSTEM frames, once NAV has made the block -
  SPEC 19.7.1; `regulus-slots` does it in slot 3, then slot 5)* (agreed).
  Browsing slots never writes the disk. `REGULUS.SAV` is created the first
  time any slot is. *Verify:* `regulus-slots`: an empty volume, slot 4, NEW
  RUN through to the seed's Enter; the file equals `rrship.save_bytes`,
  slot 4 LIVE and the other eight zero.
- [x] **H-S3 Delete a slot with D and a confirmation.** *(built; the
  question reads `ANY KEY KEEPS` - `ANY OTHER KEY` is past the CGA's 40
  cells)* `DELETE SLOT 3?  Y
  DELETES  ANY OTHER KEY KEEPS`. Y zeroes that slot's record; its META and
  its unlocks go with it (a slot is a save and a save has its own
  progression). D on an empty slot says `SLOT 3 IS EMPTY`. *Verify:*
  `rrship.delete_slot`; `regulus-slots`.
- [x] **H-S4 Two choices, by the arrows and Enter as on the options
  screen.** *(built; `regulus-run-new` re-pathed, and every row that went
  title -> SETUP now presses Down first)* The first line depends on the slot: a LIVE run offers
  `CONTINUE` and `ABANDON RUN` (Left/Right flip them); no live run offers
  `NEW RUN`. The second line is `QUICK SKIRMISH`. ABANDON RUN asks
  `ABANDON THE RUN AT NOMAR?  Y/N`; Y ends the run `ABANDONED`, pays its
  award as a death, and the line becomes NEW RUN. There is no NEW RUN over
  a live run. O is the options page and Esc quits, as today. The title's C
  and N hotkeys are retired. *Verify:* `regulus-slots`; `regulus-run-new`
  (exists) re-pathed.
- [x] **H-S5 A slot's run saves into that slot, in place.** *(built:
  `regulus-save-exact`, `regulus-run-save` in slot 1, `regulus-slots`;
  measured in SPEC 19.7.2)* F10, Esc out of
  a run, death and REGULUS write the SELECTED slot only, through
  `OSAPI_FILE_WRITE_AT` (SPEC 19.7.3). A damaged slot is refused alone.
  *Verify:* `regulus-save-exact` (exists) widened to the per-slot fence;
  `regulus-run-save` (exists) with two live slots continued in turn.

### 2.2 The new-run flow (SHL's pages, Esc steps back one page)

*Wave H5 (2026-12-07, `RR_ABI` 56): H-S6 to H-S10 BUILT as one page of
five steps (REGULUS-SPEC 15.10, `regulus-newrun`); H-S11 in part.*

- [x] **H-S6 The meta store page (stub).** *Built: THE EXCHANGE, the
  coin and CROWNS, two lines of the SHIPS topic.* `THE CROWN EXCHANGE` (placeholder
  name, text topic), `CROWNS 140` and `NOTHING FOR SALE YET`.
- [x] **H-S7 Ship select.** *Built for EIGHT classes: name, role, three
  lines, the plate's bars and the class turning; LOCKED with its price,
  Enter refused but in debug mode (RRRNF_DEBUG then). The CONTINUE
  checkerboard is not used: the header says LOCKED.* The six classes in CLASS order; the selected
  one turns in the view with its stat bars and the owner's one-line intent.
  A LOCKED class is greyed (the CONTINUE checkerboard, SPEC 18.22) with
  `LOCKED  400 CROWNS`; Enter on it says `LOCKED - THE STORE UNLOCKS IT`.
  Only WREN is unlocked in a new slot. In debug mode a locked class can be
  taken and the run is marked `RUNF_DEBUG`. *Verify:* `regulus-newrun`
  (new): bars equal `rrship.bars(class)`.
- [x] **H-S8 Background (stub).** *Built as YOUR PILOT: VANCE with his
  portrait and two lines (in SHIPS, not STORY: one topic for the pages),
  and an empty card for the pilots to come; the pick is `run_bg`.* One background, its name and three lines
  from the STORY text topic (placeholder words).
- [x] **H-S9 Perks (stub).** `PERK SLOTS 0` and `THE STORE SELLS PERKS AND
  PERK SLOTS`.
- [x] **H-S10 The galaxy seed, shown.** *Built; the save writes
  rrship.new_run's pilot, 500 credits, arrival step and cargo
  (`regulus-newrun`).* `GALAXY 2A17` and `ENTER
  LAUNCHES`; rolled off the tick counter when the page is first entered;
  editable only in debug mode. Enter: `GENERATING...`, the slot is saved
  (FRESH becomes LIVE), and the run begins. *Verify:* the slot's RUN part
  equals `rrship.new_run(class, bg, gseed)` byte for byte.
- [ ] **H-S11 Debug mode** (agreed as recommended). *Part built (H5): with
  `RRO_DEBUG` the seed is typed and not rolled, a locked class is taken.
  H7: Shift+F10 turns it on for the session in a debug package (`make
  RRDEBUG=1`; a release package has no DBG and no Shift+F10), and H works
  in contact too (SPEC 19.13.1). Not built: the title's DEBUG corner (SHL's
  slot had 34 bytes idle), SETUP's KESTREL.* ON for the session once
  Shift+F10 has opened the debugger, or while `REGULUS.CFG` carries
  `RRO_DEBUG`. The title shows `DEBUG` in a corner. It allows: the seed
  page's typing (SPEC 18.17's rule), locked classes, SETUP's KESTREL and
  `SYS <seed>` areas, H anywhere.

### 2.3 The six ships

- [x] **H-S12 Six classes fly differently.** Section 3's table is
  `rrship.CLASSES`, derived into STAT blocks and emitted into `rrship.inc`.
  Quick Skirmish's YOU row cycles all six, locked ones too ("lets them try
  it out first"), against the enemy table. *Verify:* `rrship --selfcheck`,
  `rrsim --selfcheck`; `regulusexact`/`regulusflight` per class.
  **Built (H2):** EIGHT classes (LANTERN, MAGPIE added, the owner); SETUP's
  YOU row cycles all eight (default CORSAIR); FLT's presets are
  `rrship.derive_fields`; `regulusflight` 3c flies each against a tiered
  enemy equal to the reference every step. The enemy TIER rule is built
  (the spawn record's faction byte, bits 5-7).
- [x] **H-S13 Armour.** Hull damage, after the shields have taken what they
  can, is reduced: `rem -= (rem x armour) >> 8`, at least 1. The ship
  status panel shows it as a percentage. *Verify:* `rrsim` lockstep with
  FLT over hits on every class. **The rule is built (H2)**: `regulusflight`
  3c hits both hulls of every class equal to the reference, with a red arm
  without armour; PIERCE reserved (SPEC 19.2.1). Open: the panel's
  percentage (H4). *Status (end of 2026-12-07): BUILT - the panel's `ARM
  n%` is the fitted ship's (SPEC 19.14), and the cockpit shows ARMOUR as a
  third gauge (SPEC 13.2.1).*
- [x] **H-S14 Power plant and routing.** The plant feeds shield recharge
  and weapon energy; **P** cycles BALANCED -> SHIELDS -> WEAPONS. The NOTE
  says `POWER TO SHIELDS` etc., and a three-cell HUD field shows `BAL`,
  `SHD` or `WPN`. RECORDED (`EVT_ROUTE`), saved in the ship record.
  *Verify:* `regulus-route` (new): F9 after three P presses replayed.
  **Built (H2):** P in every flying mode (SHL, ranked with an F key), the
  link's `RRSL_ROUTE`, FLT's EVT_ROUTE, the NOTE, the cockpit's `TS_ROUTE`
  field on three adapters; `regulus-route` (four presses, F9 replayed).
  Open: "saved in the ship record" and CONTINUE's restore (H1/H5's v3
  record). *Status (end of 2026-12-07): BUILT - the routing is saved in the
  ship record (`RRSH_ROUTE`) and restored at CONTINUE (SPEC 19.7.1).*
- [x] **H-S15 The jump drive by class.** The spool, the escape spool and
  the drop-out recharge follow the class's `drive`: the KITE escapes in
  1.5 s, the MASTIFF and ATLAS in 4.0 s. *Verify:* `rrnav --selfcheck`;
  `regulus-nav-*` unchanged for CORSAIR, whose drive is today's 109.
  **Built (H2):** NAV reads `pstat.drive` at the hit, the engage, the
  drop-out and the lane's end; the recordings regenerated.
- [x] **H-S16 Cargo slows the ship** *(built, `RR_ABI` 72: 6.3)* - top speed and turn rate (the
  owner). The derivation scales `speed_max`, `rev_max` and `turn_rate` by
  the load factor; the status panel shows `SPD 78%  TRN 78%`. *Verify:*
  `rrship.derive` against the guest's include under unicorn
  (`regulus-hold-exact` (new)).
  *Status (end of 2026-12-07): PARTLY - the rule is FLT's (H2), STN hands
  FLT the loaded block after every eject and sale, and the panel shows SPD
  and TRN in the warning ink; missing: `rrderive.inc` (a fitted part's
  effects) and the load applied at CONTINUE and a run's start (H5).*

### 2.4 The hold, credits, the inventory and the station

- [x] **H-S17 Credits: the run's bank.** *(built: the starter 500, spent and earned at stations; 6.3)* `run_credits` is 32 bits, shown
  to 9,999,999. A new run starts with its background's starter credits
  (500). Credits are a run's currency and are lost with the run; CROWNS
  are the currency outside a run (the owner). *Verify:* `rrship.new_run`.
  *Status (end of 2026-12-07): PARTLY - `run_credits` is in the RUN block
  v3 and saved, shown in the cockpit's top strip, spent by REPAIR and
  earned by SELL; missing: the starter credits - a guest NEW RUN starts
  with 0, `rrship.new_run` with 500 (H5's background page).*
- [ ] **H-S18 The INVENTORY, inside the viewscreen (I).** In a run, in
  `SYSTEM` out of contact, **I** opens it. The cockpit frame is KEPT: the
  screen is drawn inside the view only (the concept's layout A in the
  cockpit), which also makes opening and closing cheaper. It pauses as any
  dialog does (no tick, no render). The right three quarters: the ship's
  outline and its hold cells, each with its item's glyph, 3-letter label and
  count. The left quarter is **the ship status panel**: class, ARMOUR %, the
  power routing, guns and rounds, SPD and TRN as a percentage of unladen,
  cargo mass, CREDITS, and the run line (galaxy, jumps, kills) - the
  cockpit's own gauges already show hull, shields, energy and speed. The
  title row names the class and `HOLD 5/6`; the foot strip holds the keys.
  Arrows move over usable cells; Enter marks. I or Esc close. In contact,
  or outside a run, I says `NOT IN CONTACT` / `NO HOLD`. *Verify:*
  `regulus-hold` (new) on three adapters; the cells equal
  `rrship.hold_view` (`regulus-hold-exact`).
  *H4's first half (2026-12-07): BUILT in STN against a poked RUN block -
  the screen, the panel, the cursor, I and Esc, I's refusals; `regulus-hold`
  and `regulus-hold-exact` hold it. Not yet: Enter's marking (E takes the
  cursor's stack), the items' glyphs (no icon font), a real run's hold (the
  join, after H1), the cheap exit (`CKPT`, SPEC 19.13). The open costs
  0.76-1.7 s, over the budgets (SPEC 19.14's table).*
  *Status (end of 2026-12-07): PARTLY - BUILT and joined to the real run
  (H1's join), with the cheap close, the tabs and the panel's final rows;
  missing: Enter's marking of several cells, the items' icons (no icon
  font), SHIP's call-outs, and the open's time - after the third speed
  round 375 / 514 / 368 ms for the WREN on CGA / Hercules / VGA and about
  twice the budgets for the ATLAS, against 0.3 / 0.5 / 0.3 s (SPEC
  19.14.3).*
- [x] **H-S19 Eject leaves a pod.** *(built, H6: 6.3)* **E** ejects the marked cells (or the
  cursor's) after `EJECT 3 CELLS?  Y/N`; a mission item asks again and
  CANCELS its mission. The cells empty, the mass falls (`EVT_PSTAT`), and a
  **POD** is left behind the ship holding what was ejected (`EVT_POD`): one
  pod per eject, a small area thing, not the area's one big item. "Not so
  much for dump to run, but if they dump on accident, and we can use this
  for dead drop missions." *Verify:* `rrsim play` of F9 after an eject.
  *H4's first half: E and its questions, the cell emptied, the loot record
  and `RRSL_POD` (the REQUEST), and the lighter block through `RRSL_PSTAT`
  are built; the pod is H6's.*
  *The owner, 2026-12-07: "If they eject multiple things in one area, just
  put them in the existing pod" - ONE POD AN AREA of up to 4 stacks (a
  group of loot records, SPEC 19.10), a fifth eject refused; E takes the
  cursor's stack ("this is probably fine"). Built in STN; the pod is H6's.*
  *Status (end of 2026-12-07): PARTLY - STN's half built; the pod in the
  world is H6 (NOT STARTED).*
  *H6 (`RR_ABI` 73, SPEC 19.10.1): BUILT - the area's pod made by FLT's
  tick from `RRSL_POD` (`EVT_POD`, one pod an area), drawn as object 0
  (R3D's own model 4), its HERE kept by SCR; a kill whose field rolled
  cargo leaves a pod too. `pod-wren-s3.rrc`, `regulus-pod`.*
- [x] **H-S20 Pick a pod up INTO the hold.** *(built, H6: 6.3)* Flying into a pod (inside its
  radius, under the docking speed) takes its cargo into the hold by
  `hold_put` when it fits (`EVT_PICK`), else `HOLD FULL`. **S** on a pod
  near you scans it: `CARGO POD  4 ORE  8T`. *Verify:* `regulus-pod` (new).
  *Status (H6, `RR_ABI` 73): BUILT - SCR's pick-up (stacks taken whole, one
  at a time: `CARGO TAKEN`, else `HOLD FULL` and the pod stays), FLT's
  re-derive (`RRSL_PSTAT` 2, the dock's `rd_derive`), S's scan in the
  console form; `regulus-pod` on CGA, Hercules and VGA.*
- [x] **H-S21 Hull breach loses a section.** *(built, `RR_ABI` 75: 6.3)* Each time the hull falls past
  two thirds and past one third of its maximum, one hold cell (a SECTION) is
  BREACHED: its contents are lost and it cannot be used until repaired. The
  NOTE says `HULL BREACH - 4 ORE LOST`; the inventory draws the cell as a
  hatch (`DMG`). "You should protect your hull." *Verify:* `rrship.breach`
  host proofs; `regulus-hold`.
  *H4's first half: the inventory draws a breached cell (`DMG`, a hatch)
  and REPAIR mends it; the breach's APPLICATION (SCR, outside the tick) is
  the join's.*
  *Status (end of 2026-12-07): PARTLY - the hull's fall still loses no
  section: the application in SCR is not built.*
  *`RR_ABI` 75 (SPEC 19.5.1): BUILT - SCR loses a section at each threshold
  (`rrship.breach_run`), the note `HULL BREACH` (what was lost is seen on
  the HOLD tab: the line has 20 cells), FLT re-derives the load.*
- [x] **H-S22 The station screen.** *(built but MISSIONS, Phase 5: 6.3, SPEC 19.18)* Docked at a STATION, the same view with
  a menu in the left quarter: `HOLD`, `REPAIR`, `PARTS`, `MARKET`,
  `MISSIONS`, `PILOT`, `LAUNCH`. REPAIR mends the hull and breached sections
  for credits (`rrship.repair_cost`; shields recharge free). PARTS, MARKET
  and MISSIONS show a stub line. LAUNCH (or Esc) leaves. *Verify:*
  `regulus-hold` docked.
  *H4's first half: built with the approved concept's menu (`BUY`, `SELL`,
  `REPAIR`, `REARM`, `OUTFIT`, `MISSIONS`, `LEAVE`): REPAIR and SELL live
  with the bank before and after, the other four greyed with a fact, LEAVE
  back to SYSTEM; entered by the mailbox until NAV's dock opens it.*
  *Status (end of 2026-12-07): PARTLY - the screen and the per-station
  service mask (`RRSL_SVC`, SPEC 19.13) are built; docking still opens
  Phase 2's placeholder (H7), and BUY, REARM, OUTFIT and MISSIONS are
  greyed until the weapons' A4, fuel's F1 and Phases 4b and 5.*
- [x] **H-S23 Tabs.** The view's title row is a tab strip (`HOLD  SHIP
  PARTS`, Tab cycles) where a screen needs more than one page ("can do
  different screens in tabs if needed"); the PARTS tab is reserved and shows
  the fitted parts read-only in this phase. *Built (H4's first half): HOLD
  the grid, SHIP the fitted ship's numbers, PARTS the six slots read-only
  (`rrship.ship_page`, `parts_page`; `regulus-hold-exact`).*

### 2.5 Arriving: the tutorial, the backstory, the dock

- [x] **H-S24 First-run tutorial pages, and H.** *Built (H7, `RR_ABI` 76,
  SPEC 19.13.1): STN's pages, six (a STATIONS page added for the station's
  keys); at a NEW RUN's first station, then H in a run's SYSTEM, the hold
  and the station. The row is `regulus-arrival`. Not built: H on the title.*
  On a slot whose META has
  not seen them, the TUTORIAL opens in the viewscreen: five pages (FLYING,
  NAVIGATING, FIGHTING with P, THE SHIP with I, H and F10, THE RUN). The
  flag is set in META at the NEW RUN save. **H** reopens them in `SYSTEM`
  out of contact. The words are the TUTOR text topic. *Verify:*
  `regulus-intro` (new).
- [x] **H-S25 The backstory conversation**, once per NEW RUN, at the home
  station (the STORY topic; placeholder words: the owner writes them).
  *Built (H7, SPEC 19.13.1): stepped by Enter, skipped by Esc, once a run
  (`run_intro` 2 -> 0), again with T at a station; VANCE's portrait on the
  player's side, the dockmaster a framed placeholder that takes art later
  - since 2026-12-09 a face of the station's faction out of the pilot
  store, picked per station (SPEC 21.8.1, `12f3302b9`). The words are
  still the first draft's.*
- [x] **H-S26 Start docked, and launch.** NEW RUN and CONTINUE start in the
  STATION screen; LAUNCH puts the ship 1 km from the station, facing away,
  at half speed (`rrnav.launch`), RECORDED (`EVT_LAUNCH`). Docking by the
  offer opens the station screen too. Closes *Owed*'s "the dock's launch".
  *BUILT (`RR_ABI` 72, SPEC 17.10, 18.22, 19.18.6): docking in a run (the
  offer or a hail's REQUEST DOCKING) opens STATION on that station; LEAVE
  launches (NAV's `nv_launch`, `EVT_LAUNCH`), applies a refit (`EVT_PSTAT`,
  `EVT_REFIT`) and saves; NEW RUN starts docked at home's first station
  with full tanks; CONTINUE resumes docked when the save was made docked
  (the run's DOCK byte), else in flight - the owner's "NEW RUN and
  CONTINUE start in the STATION screen" read as "where the save says" (a
  save in flight resumes in flight). `regulus-dock` on three adapters.*
- [x] **H-S27 The hulls and the six outlines.** *(built: the outlines drawn by STN, the hulls wired; 6.3)* Authored and proved
  (REGULUS-SHIPS-ART, merged 2026-12-07); **the hulls WIRED** (2026-12-07,
  `RR_SIMVER` 26, `RR_ABI` 58: PROPS ids 30-37, SPEC 11.6.1; the classes'
  `model` bytes; the three enemy hulls as enemy rows 3-5, SPEC 19.9.1;
  per-model frame costs measured on MartyPC, three adapters). Left: STN's
  outline table (H4). WREN, PILGRIM and ATLAS get
  their own hulls (`apps/regulus/models/ships/`), plus three enemy hulls;
  LANTERN and MAGPIE were finished from sketches into flyable hulls with
  masks (4 and 12 cells) in a second pass (REGULUS-SHIPS-ART 1.1). Each class's mask is `rrship.CLASSES`', equal to
  `rrshipart.pick_mask` (`rrship --selfcheck` asserts it); the outlines are
  per-adapter pixel polygons (SPEC 19.14). Wiring them (prop ids, STN's
  outline table) is H5's and H4's.

---

## 3. The six ships

### 3.1 The owner's intent, ship by ship

| class | model | the owner's words |
|---|---|---|
| **WREN** - the starter | `wren` (new hull, REGULUS-SHIPS-ART) | "The only ship worse than other ships (not balanced against them ... It should be a challenge to actually win in this ship). Balanced, but tends towards fights. Low cargo space. Acceptable, but not great controls, power plant ... Low armor ... Middle hull." |
| **KITE** - light, fast | `raider` (R3D's own, 2) | "Light ship. Medium light weapons, top speed much higher than other ships, quick charging jump drive. Tiny cargo. Tiny armor. Tiny shields. Fragile hull. Turns super quickly. You dodge and run more than fight" |
| **CORSAIR** - all-round fighter | `fighter` (R3D's own, 0) | "A mid range fighting ship. Tiny cargo, good all around fighting stats. The ship you want to take to a fight where you don't know what you are up against." |
| **MASTIFF** - gunship | `gunship` (R3D's own, 1) | "Heavy hard hitting weapons (boost to all dmg output). Slow, turns slow. Heavy armor. Low cargo." |
| **PILGRIM** - cargo runner | `pilgrim` (new hull, REGULUS-SHIPS-ART) | "Medium cargo. Can still dogfight, but not as well as any of the fighter ships. Decent armor/shields." |
| **ATLAS** - freighter | `atlas` (new hull, REGULUS-SHIPS-ART) | "Large cargo. Heavy armor. Slow. Doesn't want to dogfight." |
| **LANTERN** - sensor scout (H2) | `lantern` (new hull, wired: PROPS 33) | "sounds like an avoidance Kite, but could work" |
| **MAGPIE** - salvager (H2) | `magpie` (new hull, wired: PROPS 34) | "Magpie salvages more." |

**Added in Wave H2** (the owner: "You can also add the other two ships to
this pass, please; no reason not to have all we plan to in"): LANTERN and
MAGPIE are classes 6 and 7, proposed below in the same style; WREN and
MAGPIE showed R3D's fighter, PILGRIM and ATLAS its gunship, LANTERN its
raider until their hulls were wired (`RR_SIMVER` 26: PROPS 30-34).

### 3.2 The stat table (FINAL for H0, every number proposed for balance)

Units are `rrsim`'s: speed `speed_max`; turn `turn_k`/`turn_rate`, degrees a
second for one held axis = `turn_rate`/256 x 2086 / 2^(`turn_k`+1); armour
in 1/256 of hull damage removed; plant in units a phase-2 tick; drive the
escape spool in ticks (36.41 a second); mass in tonnes; the hold in cells
of the 8 x 4 lattice. `W(dmg, cool, energy, range ...)` is rrsim's.

| | WREN | KITE | CORSAIR | MASTIFF | PILGRIM | ATLAS |
|---|---|---|---|---|---|---|
| speed_max / rev_max | 2700 / 700 | **4200** / 1000 | 3100 / 800 | 2000 / 600 | 2600 / 700 | 1800 / 500 |
| accel | 36 | 72 | 48 | 24 | 32 | 18 |
| turn_k, turn_rate (deg/s) | 4, 140 (35.6) | **3, 160 (81.5)** | 4, 171 (43.5) | 5, 171 (21.8) | 4, 128 (32.6) | 5, 128 (16.3) |
| shield_max / delay | 110 / 120 | 80 / 80 | 150 / 110 | 220 / 130 | 180 / 120 | 200 / 140 |
| hull_max | **150** | 80 | 120 | 240 | 180 | 300 |
| armour (/256) | 26 (10%) | 13 (5%) | 26 (10%) | 90 (35%) | 51 (20%) | 90 (35%) |
| plant (BALANCED: energy/s, shield/s) | 4 (24, 6) | 6 (36, 9) | 5 (36, 6) | 7 (49, 9) | 6 (36, 9) | 6 (36, 9) |
| energy_max | 320 | 360 | 400 | 600 | 440 | 360 |
| hit_radius / bump | 20 / 75 | 16 / 70 | 20 / 75 | 30 / 80 | 26 / 85 | 34 / 90 |
| gun | beam W(2, 14, 9, 20, area 14) | beam W(2, 10, 8, 20, area 16) | beam W(2, 12, 8, 22, area 16) | bolt W(18, 24, 20, 40, 32, 150, 5) | beam W(2, 14, 9, 20, area 14) | beam W(2, 16, 10, 18, area 12) |
| alt | missile, 2 rounds | bolt W(10, 32, 22, 34, 40, 110, 5) | missile, 3 rounds | missile, 4 rounds | bolt W(12, 36, 24, 36, 36, 120, 5) | bolt W(12, 44, 24, 32, 30, 140, 5) |
| damage bonus (/256) | 0 | 0 | 0 | **64 (+25%)** | 0 | 0 |
| flares | 2 | 6 | 3 | 4 | 4 | 8 |
| drive (escape / spool / recharge, s) | 130 (3.6 / 1.2 / 3.6) | **55 (1.5 / 0.6 / 1.5)** | 109 (3.0 / 1.0 / 3.0) | 145 (4.0 / 1.2 / 4.0) | 109 (3.0 / 1.0 / 3.0) | 145 (4.0 / 1.2 / 4.0) |
| mass (t) | 40 | 25 | 45 | 90 | 70 | 120 |
| hold cells (mask, 8 x 4) | 6 (`00000707h`) | 3 (`00000103h`, the claws) | 4 (`00000303h`) | 6 (`00000707h`) | 16 (`001F3F1Fh`) | **28 (`7F7F7F7Fh`, 7 x 4)** |
| unlock cost, CROWNS (Phase 6) | 0, unlocked | 300 | 400 | 600 | 350 | 500 |

- **CORSAIR is today's player fighter** with 10% armour added: the same
  speed, turn, shields, hull, energy, plant 5 (= today's recharge, 3.3.2)
  and mounts.
- **MASTIFF's bonus** is applied by the derivation to each mount's `dmg`
  (bolt 18 -> 22, missile 40 -> 50).
- **ATLAS's 28 cells (7 x 4) are the most the viewscreen holds legibly**
  inside the 8 x 4 format on CGA, EGA and VGA (3.7); 32 does not fit there.
- **The award**, as measured today, is roughly 40-120 CROWNS for a short
  run, so an unlock is three to ten runs: a guess, set by Phase 6.

**LANTERN and MAGPIE (Wave H2, proposed for balance, `rrship.CLASSES`):**

| | LANTERN | MAGPIE |
|---|---|---|
| speed_max / rev_max | 3800 / 900 | 2900 / 750 |
| accel | 60 | 40 |
| turn_k, turn_rate (deg/s) | 3, 144 (73.3) | 4, 150 (38.2) |
| shield_max / delay | 100 / 90 | 140 / 120 |
| hull_max | 90 | 160 |
| armour (/256) | 13 (5%) | 38 (15%) |
| plant / energy_max | 5 / 380 | 5 / 420 |
| hit_radius / bump | 18 / 72 | 24 / 80 |
| gun | beam W(2, 16, 9, 18, area 12) - the weakest | beam W(2, 12, 8, 20, area 14) |
| alt | bolt W(8, 40, 22, 30, 36, 110, 5) | missile, 2 rounds |
| flares | 8 | 3 |
| drive (escape, s) | 70 (1.9) | 120 (3.3) |
| mass (t) | 30 | 60 |
| hold cells (mask) | 4 (`00000303h`, the art's) | 12 (`000F0F0Fh`, the art's) |
| `sensor` (a map stat) | **2**: a lane's danger before the jump, scans two lanes out - consumed by the map's later wave | 0 |
| `salvage` (/256 more yield) | 0 | **128 (+50%)** - consumed when salvage into SCRAP is built |
| unlock, CROWNS | 450 | 400 |

**PIERCE** (the owner: weapons "that negate/pierce some amount of armor",
"ballistics that have their own ammo count"): every weapon record carries
a `pierce` (/256 of the target's armour a hit ignores), 0 on every weapon
today - reserved, SPEC 19.2.1.

### 3.3 The new stats, defined (SPEC 19.2 is the contract)

#### 3.3.1 ARMOUR (`armour`, u8, in STAT)

Hull damage only, after the shields: `rem = dmg - shield; rem -= (rem x
armour) >> 8; rem at least 1`. For every shot alike; a bump's shield loss
is untouched. `ARMOUR_MAX` 192 (75%). **Hull points cost credits to
repair and shields recharge free** (the owner), so armour is what makes a
low-shield tank viable.

#### 3.3.2 The POWER PLANT and ROUTING (`plant`, u8, in STAT; `proute` in the block)

`plant` REPLACES `shield_rech` and `energy_rech`. With `P = plant` and `q =
ROUTE_Q[proute]` (BALANCED 0 -> 2, SHIELDS 1 -> 3, WEAPONS 2 -> 1):

    s = (P x q) >> 2          shield points every 12 ticks (as today's shield_rech)
    w = P - s                 energy every phase-2 tick (as today's energy_rech)

At BALANCED a plant of 5 gives s 2, w 3 - today's fighter and raider
exactly - and 7 gives 3 and 4, today's gunship. So the rule needs **no
accumulator** (the earlier draft's `psacc`/`esacc` are gone) and today's
fights are unchanged bit for bit: `rrsim --selfcheck` proves it by flying
the same fights under the old and the new layout. There is **no spill**
(power the full shield cannot take is not sent to the guns), because a
spill would change today's fights; it is a balance lever for later (Q2).
The enemy flies BALANCED always (`proute` is the player's). The routing is
recorded (`EVT_ROUTE`), kept in the ship record and restored by CONTINUE.
Default BALANCED (0, so a zeroed block is balanced).

#### 3.3.3 The JUMP DRIVE (`drive`, u8, in STAT; read by NAV's tick)

`ESCAPE_SPOOL` = `drive`; `JT_SPOOL` = (`drive` >> 2) + 9 (36 at 109,
today's); `CHARGE_T` = `drive`.

#### 3.3.4 MASS and the load (`mass` in the CLASS table; not in STAT)

The simulation never sees mass; the DERIVATION does:

    cargo = sum over cells of count x item mass          (tonnes, a word)
    f = (mass << 8) / (mass + (cargo >> 2))              8.8; one DIV
    f = max(f, F_MIN 128)
    speed_max, rev_max, turn_rate  x f >> 8;  turn_rate at least 32

Top speed and turn rate, as the owner said; acceleration is not loaded. A
full ATLAS of SCRAP (280 t) flies at 63%; a full PILGRIM of FOOD (160 t) at
63%; a full WREN of SCRAP (60 t) at 73%.

#### 3.3.5 The damage bonus (`dmg_bonus` in the CLASS table)

The derivation applies `dmg + ((dmg x dmg_bonus) >> 8)` to each mount
(at most 255). No field in the tick.

### 3.4 Models

WREN, PILGRIM and ATLAS have their own hulls (REGULUS-SHIPS-ART 1-2: the
artist judged the corvette a warship and the freighter too small for the
largest hold; both stay props, and enemies). KITE, CORSAIR and MASTIFF are
R3D's raider, fighter and gunship. A player's model is drawn only on the
title and on ship select (R3D's guest slot) and as the inventory's OUTLINE
(polygons, no R3D) - **never in the cockpit view** - so a prop-class hull
costs one guest-slot load when the class changes, and in flight the guest
slot is the world's. **No R3D growth in this phase.** Open ART question
(not a contract): the KITE and CORSAIR wear the pirates' red and dark; a
player livery (steel and glass, as the three new hulls) would tell friend
from foe once the player flies them among pirates.

### 3.5 Enemies: a larger table, scaled by the galaxy's danger tier

The owner: *"the plan is for more enemy ships to exist than player ships
anyway, to provide variety in what they fight. And for enemy ships to have
varying stats, increasing as they go through the galaxy."* So:

- **The ENEMY table is its own** (`rrship.ENEMIES`), larger than the
  player's six and independent of them. Its first three rows are today's
  enemy fighter, gunship and raider, unchanged. More rows come with their
  models.
- **Stats scale with the node's danger tier** (rrgal's tier, 0..7), by a
  rule applied when the enemy is SPAWNED (SPEC 19.9): hull and shield
  `v + ((v x tier) >> 3)` (+87.5% at tier 7), weapon damage `d + ((d x
  tier) >> 4)` (+44%), armour `+ 8 x tier` (to `ARMOUR_MAX`). **Tier 0 is
  the table unchanged**, so today's fights (all at tier 0) do not move. One
  rule rather than per-tier rows: eight times fewer bytes, and one place to
  tune. The spawn record carries the tier (H2).
- **Nine hulls to draw from** once wired: today's three, the authored
  `cutter`, `picket` and `frigate`, and the props `corvette`, `freighter`
  and `lancer`.
- **The constraint is R3D's ONE GUEST SLOT** (SPEC 11.6): a prop-model enemy
  in front of a prop station would reload the slot every frame. The
  contract (SPEC 19.9): the slot is the WORLD's (the local object or the
  enemy), never the player's, whose hull the cockpit never draws; an
  interception is in open space, so one prop-hull enemy is alone in it even
  when the player flies a prop-class hull. Lifting it
  costs either a second guest slot (about 1KB of R3D bss and 150 bytes of
  code in each of four builds; recommended: the cheaper and the general one)
  or moving enemy models into R3D's own (about 560 bytes each in all four
  builds, which takes R3DK past 39KB and so plans R3D's split first). This
  phase only records the choice; the first non-R3D enemy model makes it.
  *As built (`RR_SIMVER` 26, SPEC 19.9.1):* CUTTER, PICKET and FRIGATE are
  enemy rows 3-5 on the art's hulls, promoted at the spawn from an
  encounter row's fighter (pirates, lane guard: tier 2) and lane-guard
  gunship (tier 3) - no draw - and spawned only by interceptions, in open
  space, so the ONE slot still holds (SPEC 11.6.1). The props `corvette`,
  `freighter` and `lancer` are not enemy rows yet.

### 3.6 Two classes for later: LANTERN and MAGPIE

Named now, built after this phase; the class table reserves ids 6 and 7, and
META's `unlocked` byte has their bits. **Superseded in Wave H2** (the owner:
"no reason not to have all we plan to in"): both are classes 6 and 7 now,
their stats in 3.2; what is still later is what CONSUMES their two new
stats - LANTERN's `sensor` (the map) and MAGPIE's `salvage` (salvage) - and
their hulls and fitted holds (the art pass).

- **LANTERN, the sensor scout**: the owner, "sounds like an avoidance Kite,
  but could work". Scans further on the galaxy map, sees an interception's
  zone before the jump, weak guns, a small hold.
- **MAGPIE, the salvager**: "Magpie salvages more." A better salvage yield
  from debris (SCRAP) and a medium hold. Arrives with salvage.

### 3.7 What the viewscreen holds: the hold lattice

The art pass measured it (REGULUS-SHIPS-ART 3; `rrshipart.py`). Inside the
viewscreen, the concept's layout A leaves a **grid area of 185 x 104
pixels on CGA, EGA and VGA and 320 x 160 on Hercules**. A legible cell is
24 x 18 inside a shared one-pixel frame (three 8x8 glyphs across; an 8x8
icon and its count over a 3-letter label): a pitch of 25 x 19.

| adapter | grid area | legible most | inside the 8 x 4 format |
|---|---|---|---|
| CGA, EGA, VGA (320 x 200) | 185 x 104 | 7 x 5 | **7 x 4 = 28** (eight columns need 201 px) |
| Hercules (720 x 348) | 320 x 160 | 12 x 8 | 8 x 4 = 32 |

So the lattice is **8 columns x 4 rows (32 cells, cell = row x 8 + col,
a dword mask)** - the shape a long hull wants, and the art's - and
**ATLAS is 7 x 4 = 28**, the most that fits legibly on every adapter.
(Before the art pass this plan proposed a 6 x 5 lattice at a 28 x 20
pitch for 30 cells; the art's smaller legible cell and the hulls' long
plan views make 8 x 4 the better format, and the two cells are not worth
a lattice that fits no hull.) A smaller hold draws its cells larger: each
class's layout (zoom and pitch) is `rrshipart.py`'s. The 29th to 32nd
cells stay for a hold upgrade that only Hercules - or a later full-screen
form - can show.

**Outlines are per adapter form, in pixels** (the art: a single 2:1
lattice stretched a hull 35% on CGA and 55% on Hercules): for each class
and each of the two screen forms, the grid's origin and pitch and the
hull's polygons in the grid area's pixels, about 60 bytes a class a form,
**about 720 bytes**, generated by `rrshipart.py outline` into STN's image
- read with the inventory's module, never resident (SPEC 19.14).

### 3.8 Stacks

One item TYPE per cell, with a count ("keeps it simple, so ok; though we
will need a stack counter"). Each item has a STACK limit (1 to 99; SPEC
19.4). `hold_put` tops up a cell of the same type first, then takes the first
usable empty cell in index order. Eject takes the whole cell.

---

## 4. Contracts (Wave H0 writes them into SPEC 19)

H0 writes **SPEC 19 "Ships, the hold, credits and the save slots"** with
amends lines for 12, 13, 15, 17.5, 17.10, 17.12.1, 17.13, 17.14, 18.17 and
18.22. `tools/rrship.py` (new) is normative for the CLASS, ENEMY, ITEM, PART
and BACKGROUND tables, the derivation, the hold, the breach, repair, the
slot record, the save file, `new_run` and the enemy tier rule. `rrsim.py`
stays normative for the tick (STAT, power, armour, the new events) and
`rrnav.py` for the drive and the launch. The section numbers below are
SPEC 19's.

- **19.2 The stat block** (`rrsim.STAT` 43 -> 44 bytes): out `shield_rech`,
  `energy_rech`; in `plant`, `armour`, `drive`. The block's spare byte
  `espare2` becomes `proute` (no new byte). The block 364 -> 366.
- **19.3 The derivation and parts**: `rrship.derive(class, parts, cargo)
  -> STAT`, the ONE way a player's block is made in a run. A ship has SIX
  PART SLOTS (GUN, ALT, PLANT, DRIVE, ARMOUR, SHIELD); 0 in a slot is the
  class's STOCK part; a fitted part replaces a mount or adds to a stat and
  to the mass. A part is an ITEM (`ITF_PART`, stack 1) so it can sit in the
  hold. The PARTS screen (swap and fit at a station, buy in 4b) is a tab of
  the station screen, stubbed here.
- **19.4 The hold and the items**: 32 cells of (db item, db count) on the
  8 x 4 lattice; the masks; the item table (20 bytes an item) with SCRAP,
  mission cargo, the background's effects and the starter parts;
  `hold_put`, eject.
- **19.5 Breach and repair**: the thresholds (`BREACH_AT` 171 and 85 of
  256 of hull_max), the cell chosen by a pure function of the hold and the
  run, the ship record's breach mask and count; `repair_cost` (2 credits a
  hull point, 40 a section, proposed), partial repair hull first.
- **19.6 The RUN block**: the saved part 138 -> 228 bytes (`run_ship` 32,
  `run_credits`, `run_bg`, `run_intro`, `run_hold` 64, `run_perks`).
- **19.7 The save file v3**: nine 512-byte slot records, the per-slot
  fence, META per slot with `unlocked`, CROWNS; the in-place write.
- **19.8 Events**: `EVT_ROUTE` 5, `EVT_PSTAT` 6, `EVT_LAUNCH` 7, `EVT_POD`
  8, `EVT_PICK` 9.
- **19.9 The enemy table and the tier rule.**
- **19.10 The pod**: a `TK_POD` area thing, its loot record, pick-up into
  the hold, its scan.
- **19.11 The text store by topic** (4.2 below).
- **19.12 Keys**, conflicts resolved.
- **19.13 Modes, slots, the link.**
- **19.14 The view screens' contract** (inventory, station, tabs, the ship
  status panel).

### 4.1 The slot save's partial write: `OSAPI_FILE_WRITE_AT`, which exists

The owner: *"We should have this from our dos work a long time ago."* We
do: **`OSAPI_FILE_WRITE_AT`** (door 0x5E, SPEC.md 18.4.7) writes inside a
file's existing clusters, and its INSIDE arm touches no FAT and no
directory entry; DOS's write window uses the same body (SPEC.md 96.11.6).
`apps/os88data.inc`'s `od_write` already uses it at offset 0. Its rule is
the one to design to: **the OFFSET must be a multiple of the volume's
CLUSTER** (1KB on 360KB and 720KB floppies, 2KB on the 128KB machine's
720KB disk) and the COUNT a multiple of 512 unless it reaches the end. So a
512-byte slot at `(n-1) x 512` cannot be written alone on a 360KB disk; the
spine writes **the cluster that holds the slot** from its in-memory image of
the whole file (`OSAPI_VOL_STAT` gives sectors a cluster), which carries the
neighbouring slot's unchanged bytes with it.

The SDK addition is therefore **no kernel cell and no ABI change**: one
entry in the shared include, `od_write_at` in `apps/os88data.inc` (SI the
name, ES:BX the WHOLE file image, CX its length, DX:AX the offset of the
changed bytes, DI the state byte): it rounds the offset down to the cluster,
the end up to the cluster or the file's end, and calls WRITE_AT, with
`od_write`'s rules kept (the first write of a session is full, a banked
folder that refuses falls back to the walk and a full write, kern_small has
no WRITE_AT and writes the whole file). Five other packages carry the
include and none moves (`%ifdef OD_WRITE_AT`, as `OD_READONLY` removes a
symbol). kern_mega's real-mode bracket keeps `RRSV_DEFER`.

### 4.2 The text store, planned to GROW

The owner: *"We'll probably need a good amount more text ... We haven't
even gotten into factions yet, and their pilots/taunts/station text, or
missions, etc."* So the new text does NOT go into the one TEXT part:

- **The resident TEXT part stays what flight needs** - the scans, the hails,
  the generator's templates - read at the door into MODELS `[0, 6,144)` as
  today (4,455 of 4,608).
- **Everything else is a TOPIC part**, one package part per subject, in the
  same entry form (`rrtext.py`'s, SPEC 17.13): `TUTOR` (the five pages),
  `STORY` (backgrounds and backstories), `SHIPS` (the classes' intents, the
  store's stub lines), `STATION` (the menus, the stubs, repair's lines);
  later `FACTION`, `TAUNT`, `MISSION`. Each is at most 8,704 bytes.
- **A topic is read at a DOOR into the TOPIC WINDOW** - MODELS `[6,144,
  16,384)`, the region the console form's save-under uses - by the module
  manager, as a mode row names its modules: a mode row gains a `topic`
  byte (19.13). The two users are exclusive by construction: the console
  form is open only in flight modes, and a topic is named only by modes
  where no console form exists (the new-run pages, HOLD, STATION, HELP,
  STORY). The spine remembers the topic held (`rr_topic`) and reads nothing
  when it already holds it; opening the console form clears it.
- **Cost: 0 bytes of MODELS** (no re-pin of its size: 28KB stays 28KB),
  about 120 bytes of spine code, and one part read (about 0.4 s on the
  5150, predicted from today's door reads) when a mode with a new topic is
  entered; a mode re-entered with the same topic reads nothing. The disk
  being out is K5's prompt, as for a module.

### 4.3 Modules and memory: small modules loaded when needed

The owner: *"keep space as tight as possible (in modules, but in total
too)."* Slots are derived by the build (SPEC 2.1), so the design spends
nothing resident on what only a screen uses:

| piece | module | why |
|---|---|---|
| the front screen, slots, D, the two choices, NEW RUN's pages | **SHL** (M1) | the title's own |
| the save file, slot read and write, the fence | **the spine** | every kernel call is the spine's |
| power, routing, armour, events 5-9, the pod thing | **FLT** (W1) | the tick |
| the drive, the launch, the spawn's tier | **NAV** (M2) | its tick |
| the routing field | **VID** x3, `rrpanel.py` | the cockpit |
| I and H's requests, the breach's application, the pod's scan | **SCR** (M3) | SYSTEM's typed keys and the panel are its own |
| the INVENTORY, the STATION screen, eject, repair, the derivation in flight | **STN** (new, slot M4, `RRMC_KEEP`) | named only by the HOLD and STATION rows: a Skirmish never loads it |
| the tutorial and backstory pages | **STN** (mode `HELP`/`STORY`) | the same view-screen drawing; no second module |
| the derivation | `rrderive.inc` in SHL and STN | shared as SOURCE (SPEC 3) |

**Predicted bytes** (against `rrlayout.inc`, measured today): SHL 18,663 ->
about 21,800 (slots and box 0.8KB, menu and confirmations 0.4, the five
pages 1.4 with their words now in topics, bars 0.2, derivation 0.3); STN
new about 7,700 (image 6.5KB with the outlines' 720 bytes + bss 1.2KB;
its slot 8KB and the cache row it rides); SCR 17,716 -> about 18,200 (I, H, breach, pod scan); NAV +200;
FLT +350 (power, armour, events 5-9, the pod); VID x3 +60 each; the spine
9,842 -> about 14,700 (+4,610 of bss for the file image, +250 code for the
slots and topics); STATE's RUN block 1,690 -> 1,780 + `RRST_DSTAT` 44;
MODELS unchanged (4.2). **Launch claim + spine: about 270 -> 286KB of 454.**
No segment comes near the 40KB WATCH line.

---

## 5. Screen costs on the 8088 (predicted)

A text cell is about 900 us (CLAUDE.md, a real 5150); the module writers are
direct to the card, so these are ceilings. **Another agent is reworking
text drawing in SHL's and SCR's page code now**: these figures are today's
cell cost and will fall with it.

| operation | predicted | budget |
|---|---|---|
| a slot change: the box (4 x 16 cells) and the RUN line (20) | about 76 ms | 133 ms |
| a confirmation line (36 cells) | about 32 ms | - |
| a NEW RUN page entered whole | 0.3 s CGA/VGA, 0.5 s Hercules | 0.6 s |
| the INVENTORY opened in the view (no cockpit redraw: the view clear 4KB CGA / 11.6KB Hercules, outline, cells, the panel's ~110 cells) | about 0.2 s CGA, 0.25 s VGA, 0.4 s Hercules | 0.3 / 0.3 / 0.5 s |
| closing it (the view redrawn by the next frame, as MAP's leaving) | one frame | - |
| a cursor move: two cells and the detail line | about 32 ms | 50 ms, no flash |
| an eject: the cells, three panel lines, the confirmation | about 60 ms | 133 ms |
| the per-slot save (one or two sectors, `od_write_at`) | about 0.33-0.46 s (today's in-place save, measured) | - |

The tick: the power rule costs nothing more than today's two adds (the
split is a table lookup per routing, computed at P and at `EVT_PSTAT`,
SPEC 19.2); armour one MUL on a hull hit; the drive a shift and an add at a
spool's start. To be measured in H2 with `rrbench`'s worst tick.

---

## 6. Waves

The project's pattern holds (CLAUDE.md *Building an app or game in waves*):
one branch, one draft PR, a wave at a time, the diary kept. A wave verifies
on the host with the references and ONE boot to look, names its rows and
writes none; the trailing test agent writes them. The soak union and
`test-full` run once, at H9.

**Re-planned for what is now known to be coming**: the station menu with
repair and parts, pods and (later) salvage into SCRAP, missions, many enemy
classes, a lot of text, and the text-drawing rework another agent is doing
now in SHL's and SCR's page code. So the TEXT TOPICS come early (every
screen after them draws words), the station is built with the hold
(one module, STN), and SHL's page work starts after the drawing rework lands.

| wave | delivers | stories | can start | parallel with |
|---|---|---|---|---|
| **H0 contracts** (BUILT 2026-12-07) | SPEC 19 and its amends; `rrship.py`; `rrsim.py` (STAT 22 behind `LAYOUT`, power, armour, events 5-9), `RR_SIMVER` 22; `rrnav.py` (drive, `launch`); `rrgal.py` (RUN v3 layout behind `RUN_V`, save through `rrship`); `t_regulus_ship` | - | now | - |
| **H1 the slots** (BUILT, `RR_ABI` 40) | **flips `rrgal.RUN_V` to 3** (`rrabi.inc`'s `RRRN_*`, `RRRS_*`); the spine: `REGULUS.SAV`, the per-slot fence, `RRSV_RUN` 3-6, `od_write_at`, the file image; SHL's title: the slot box, 1-9, D and Y, the two choices, ABANDON, `RRO_SLOT`, `CROWNS` | H-S1 to H-S5 | after H0 **and after the SHL/SCR text-drawing rework lands** | H2, H3 |
| **H2 six ships in the simulation** (BUILT 2026-12-07: eight classes, `RR_SIMVER` 23, `RR_ABI` 38) | **flips `rrsim.LAYOUT` to 22** (FLT: STAT, power, routing, armour, events 5-6; NAV: the drive and the spawn's tier; the enemy tier rule); VID x3 and `rrpanel.py` (`TS_ROUTE`); recordings regenerated, `RR_SIMVER` 23 | H-S12 to H-S15 | after H0 | H1, H3 |
| **H3 text topics** (BUILT 2026-12-07, `RR_ABI` 55: SPEC 19.11.1) | `rrtext.py` topics (TUTOR, STORY, SHIPS, STATION), the spine's topic read at a door, the mode rows' `topic` byte; first-draft words for the eight ships, five tutorial pages, VANCE's backstory talk, the station's stubs; +4,451 bytes packed (164 -> 168 clusters) | - | after H0 (spine edits after H1's) | H1, H2 |
| **H4 STN: the hold and the station** (BUILT: the screens `RR_ABI` 39-49 - the inventory, the tabs, the station screen, eject into one pod an area, the cheap close; the breach applied in SCR `RR_ABI` 75; `rrderive.inc` and the station reached by docking `RR_ABI` 72; the stations' services, OUTFIT and the market `RR_ABI` 62, SPEC 19.18. Left: the open over budget, REGULUS-OPEN-QUESTIONS Q50) | the new module (slot M4), rows HOLD and STATION, `RRMF_KEYM4`; the inventory in the view, eject, the breach (SCR), the station menu with REPAIR, PARTS stub, tabs; SCR's I; writes the v3 fields H1's layout made room for | H-S16 to H-S19, H-S21 to H-S23 | STN's file after H0 against a poked RUN block; the joining after H1, H2 and H3 | H5 |
| **H5 the new-run flow** (BUILT 2026-12-07, `RR_ABI` 56: SPEC 15.10 - the five pages, ship select with locks, the pilot page, the seed, the save's new-run fields, the topic store 19.11.2; `rrderive.inc` and CONTINUE's parts and load BUILT with the dock, `RR_ABI` 72, SPEC 12.7.13; NOT built: debug mode's other halves) | SHL's pages, ship select with locks, debug mode; `rrderive.inc`; the RUN block's new fields; the NEW RUN save; CONTINUE applies class, routing, parts and `RRST_DSTAT` | H-S6 to H-S11 | after H1, H2, H3 | H4 |
| **H6 pods** (BUILT, `RR_ABI` 73, `RR_SIMVER` 33: SPEC 19.10.1) | `EVT_POD`, `EVT_PICK`, the `TK_POD` thing in FLT, pick-up into the hold, the pod's scan | H-S19 (the pod), H-S20 | after H2 and H4 | H7 |
| **H7 the arrival** (BUILT, `RR_ABI` 72, 76, 78: the dock opening STATION, LAUNCH with `EVT_LAUNCH`, NEW RUN and CONTINUE docked - SPEC 17.10, 18.22; the tutorial and the talk as STN's pages, H, T, `run_intro`'s steps - SPEC 19.13.1; NEW RUN and the link through a return door. Not built: H on the title, the owner's words; the dockmaster's face BUILT 2026-12-09, SPEC 21.8.1) | modes HELP and STORY (STN), H, `run_intro`; NEW RUN and CONTINUE start docked; NAV's launch (`EVT_LAUNCH`) | H-S24 to H-S26 | after H4 and H5 | H6 |
| **H-art** | DONE: the hulls, masks and outlines (REGULUS-SHIPS-ART; the outlines and masks drawn by STN) and the hulls WIRED into the flight (`RR_ABI` 58, SPEC 11.6.1, 19.9.1); left: the topics' first-draft words, a player livery (Q6); the dockmaster's portrait BUILT (SPEC 21.8.1: its faction's existing faces) | H-S27 | now | all |
| **H9 the pass** (NOT STARTED; meanwhile the owner's rule: an agent runs no soak it did not just write, REGULUS-PLAN 16.1) | the regulus soak union, `test-full`, kern_mega (a slot saved in a real-mode bracket), every screen's cost against section 5 on three adapters, the owner's look | every story's last box | last | - |

**The side tracks** that grew out of these waves, each from an owner's
request during them (REGULUS-PLAN 16.1 has the words):

| side track | delivers | status (end of 2026-12-07) | left |
|---|---|---|---|
| **Cockpit part 1** | a cockpit for each class in one layout, stored as ops and composed at run entry (SPEC 13.2.1); ARMOUR a third gauge, the routing as three words, the top strip (credits, place, cargo), the HIT lamp, FPS on F7 | BUILT (`RR_ABI` 41, follow-up measured) | run entry 1.3-5.1 s against 0.4-1.5 predicted |
| **Run entry** | `LOADING...` while the composer runs, the sound serviced through it and NAV's generators; NEW RUN's first save under it; the FAST COMPOSER (SPEC 13.2.1) | BUILT (`RR_ABI` 50 the save) | the whole entry about 6.2 / 8.4 / 7.7 s with STN read back (REGULUS-OPEN-QUESTIONS Q2, Q47) |
| **The shared gauge** | one bar, one source: `JMP`, `CHG` (NAV's), `DRW`, `HOT` (FLT's, the weapons') (SPEC 13.3.1) | BUILT (`RR_ABI` 45; `DRW` and `HOT` with A3, `RR_ABI` 67; looked at when it moves) | up to 6-7 frames behind on two pages (Q48) |
| **VGA portraits' edges** | the portraits no longer cut the view's outline on mode 0Dh (SPEC 13.2.1) | BUILT | - |
| **The front screen, Layout A** | the licence card, the centred title and crowns, the planet behind the ship (R3D's KEEP rule and the dust's exclusion box), the plate's stats, colour on VGA, a run of several colours, the plate's flash after a demo fixed (SPEC 15.9, 11.3.5) | BUILT (`RR_ABI` 42 on) | the open 417 / 584 / 623 ms against ~300; ~222 transient pixels on VGA's open; a lone Hercules' idle title 6.8k cycles over the ship alone |
| **A flight is what it is** | EMPTY, SKIRMISH and SYSTEM flights set up as themselves, the pilot an id per spawned enemy (`RRSX_TPILOT`), the music and START lines right at a run's start (SPEC 12.8.1, 13.5.2) | BUILT (`RR_ABI` 43, `RR_SIMVER` 24) | pilots per faction (one pilot, KRAG) |
| **The tabs rebuilt** | HOLD, SHIP, PARTS with one frame and one panel, PARTS' cursor, the station's service mask, the cargo load back on HOLD, the hull filled whole, the open on the page on the glass (SPEC 19.14.1, 19.14.2) | BUILT (`RR_ABI` 44 on) | the open's time |
| **The disk and RAM** | R3D's and VID's other builds and SCR as deltas, NAV and SCR resident, DBG in a debug package only (SPEC 7.5, 16); then the module cache removed, STN resident in M4 (`RR_ABI` 70, SPEC 7.4) | BUILT (`RR_ABI` 49: 163 of 354 clusters, 275KB of 454; `RR_ABI` 70: 284KB) | 193 clusters and about 299KB at `RR_ABI` 81; slot X2 (Q69), the first-person mode's memory (Q8) |
| **The hulls wired** | the five new classes fly their own models; CUTTER, PICKET and FRIGATE as enemies; the civil hull rows | BUILT (`RR_ABI` 58, `RR_SIMVER` 26) | - |
| **Cockpit fuel** | the two fuels' instruments, placement C, every cockpit's art reworked round them; NEW RUN's first save under `LOADING...`; a fix to the top strip's place name | BUILT (`RR_ABI` 50; live with F1, `RR_ABI` 77) | the SUB bar after a purchase (the owner's bug, in progress) |
| **Cockpit part 2, the scans** | the compact scan in the right block alone, the S rule, the full scan's return redrawing the view and the message slot only, Hercules' routing no longer over the scan (SPEC 17.12.2) | BUILT; the strip's `KESKESKESK` FIXED (VID's centring, SPEC 13.1.1) | combat Form B and questions Q8-Q10 (REGULUS-OPEN-QUESTIONS Q3, Q45, Q46) |
| **The inventory's speed, round 3** | the hull's rows from sorted active edges and a filler of its own, the text in one pass, solid and whole-column puts, no page copy (SPEC 19.14.3) | BUILT (STN +1,622 bytes, the claim +4KB) | the opens still over budget; SHIP's call-outs; question Q11 |
| **Weapons A0** and after | STATE re-laid, the weapon and utility table, the fitted ship v4, the save v4 (WEAPONS-PLAN 9.4, 12.8); then A1-A5 and F1 | BUILT (WEAPONS-PLAN 13) | A4's kits, swaps and the passives' readers; F2; A6 |

**What can run in parallel next (after H0):** H2 (FLT, NAV, VID, VP,
`rrpanel.py`: no file of H1's) and H3's host half (`rrtext.py` topics) at
once; H1 as soon as the text-drawing rework is in SHL; STN's file (H4) beside
them against a poked RUN block. H2's two SHL edits (P in `sh_keys`, SETUP's
YOU row over six classes) go on top of H1.

### 6.1 How the tree stays green until H2 (and H1/H4)

The guest does not change in H0, and every exact row compares the guest to
the references. So the references carry the new rules **behind a layout
switch whose default is today's bytes**:

- `rrsim.LAYOUT = 21` (default): STAT and STATE are today's (43 and 364
  bytes), `emit` writes today's `FSS_*`/`FS_*`, and the tick computes the
  power split from `shield_rech`/`energy_rech`, armour 0 and the drive's
  today's constants - **the SAME rules as layout 22**, which `rrsim
  --selfcheck` proves by flying today's three ships in both layouts and
  comparing every common field every tick. `RR_SIMVER` is 22 in both (the
  rules are 22's; FLT's `FL_VER` picks the number up through `FSIM_VER`),
  and every `tests/regulus/*.rrc` was regenerated under it.
- `rrgal.RUN_V = 2` (default): the RUN block, `REGULUS.RUN` and its fence
  are today's; the v3 RUN layout (`rrgal.run_layout(3)`) and the slot file
  are `rrship`'s, which uses them explicitly (`rrgal.save_slot`,
  `load_slots`).
- **H2 flips `rrsim.LAYOUT` to 22** in the same commit as FLT, NAV and VID,
  regenerates the recordings and the attract demo, and bumps `RR_SIMVER` to
  23 so that an H0-era recording (22 in the old layout) is refused rather
  than misread. **H1 flips `rrgal.RUN_V` to 3** with the spine's file and
  `rrabi.inc`'s `RRRN_*`/`RRRS_*`; H4 and H5 write the new fields.
- **As built (H0):** the recordings regenerated under `RR_SIMVER` 22 differ
  from the 21 files in byte 6 (the version) ALONE, and `rrsim --selfcheck`
  passes whole in either layout - today's behaviour is measured unchanged.

### 6.2 Rows named for the trailing test agent

| row | asserts |
|---|---|
| `t_regulus_ship` (H0, built) | `rrship.py --selfcheck`: the stock derivation equals the class preset, the masks fit the lattice, the hold rules, the breach and repair, the slot fence over bit flips, `new_run` bytes, tier 0 equal to the enemy table; red arms |
| `regulus-slots` (new) | 1-9, the box per state, create on NEW RUN, D and Y, ABANDON, the file's records, a damaged slot alone refused |
| `regulus-newrun` (new) | the five pages, locks, debug mode, the seed, the slot's RUN bytes |
| `regulus-route` (new) | P three times in a fight, the HUD field, F9 replayed |
| `regulus-hold-exact` (new) | STN's view, derive, hold and breach equal `rrship` under unicorn |
| `regulus-hold` (new) | the inventory by keys, eject and `EVT_PSTAT` replayed, the station menu, REPAIR, LAUNCH |
| `regulus-pod` (new) | eject, the pod, its scan, pick-up into the hold, F9 replayed |
| `regulus-intro` (new) | the tutorial once a slot, H, the story once a run, docked start, launch replayed |
| `regulus-save-exact`, `regulus-run-save`, `regulus-run-new`, `regulus-gen-setup`, `regulusexact`, `regulusflight`, `regulusnavkeys`, `t_regulus_sim`, `regulusmega` (exist) | re-pathed for the menu, the slot file, the six classes |

### 6.3 Where each story stands (late 2026-12-07, `9fba4e30b`)

| story | status | what is missing |
|---|---|---|
| H-S1 to H-S5 the slots and the front screen | BUILT (H1; the box became Layout A's licence card, SPEC 15.9) | - |
| H-S6 the meta store page (stub) | BUILT as a stub (THE EXCHANGE, SPEC 15.10) | the Crown Store itself, REDESIGNED with the New Run hub (REGULUS-PLAN *Open work* row 25; REGULUS-OPEN-QUESTIONS Q1) |
| H-S7 ship select | BUILT (the eight classes, the locked ones priced, the ship turning in the view) | - (the owner: "very good") |
| H-S8 background (stub) | BUILT as the PILOT page (VANCE, and a card waiting for art); the licence card shows the last run's pick | more pilots and their art; a pilot picker in the redesign |
| H-S9 perks (stub) | BUILT as a stub (`PERK SLOTS 0`) | the perks themselves and a perk select (the redesign; REGULUS-OPEN-QUESTIONS Q1) |
| H-S10 the galaxy seed shown | BUILT (THE GALAXY step; typed only in debug mode) | - |
| H-S11 debug mode | PARTLY | the title's DEBUG corner, SETUP's KESTREL (Shift+F10 and H anywhere built, H7) |
| H-S12 the classes fly differently | BUILT (H2, eight classes) | - |
| H-S13 armour | BUILT | - |
| H-S14 power plant and routing | BUILT | - |
| H-S15 the jump drive by class | BUILT | - |
| H-S16 cargo slows the ship | BUILT (`RR_ABI` 72: `rrderive.inc`, the load at CONTINUE and after every hold change) | - |
| H-S17 credits | BUILT (the starter 500, SPEC 15.10; credits spent and earned at stations, 19.18) | by background or class: Q1 below |
| H-S18 the inventory | PARTLY | marking several cells, icons, SHIP's call-outs, the open's time |
| H-S19 eject leaves a pod | BUILT (H6) | - |
| H-S20 pick a pod up | BUILT (H6) | - |
| H-S21 hull breach | BUILT (`RR_ABI` 75) | - |
| H-S22 the station screen | BUILT in STN: the station record, REPAIR, REARM, REFUEL, OUTFIT, BUY, SELL (SPEC 19.18), opened by docking (`RR_ABI` 72) | MISSIONS (Phase 5) |
| H-S23 tabs | BUILT (rebuilt to the owner's recommended set, SPEC 19.14.1; the PARTS tab names the slots, SPEC 19.18.5) | - (read-only in flight; a station's OUTFIT is where parts change) |
| H-S24 tutorial pages and H | BUILT (H7, SPEC 19.13.1; six pages) | H on the title |
| H-S25 the backstory | BUILT (H7) | the owner's words (the dockmaster's face: BUILT, SPEC 21.8.1) |
| H-S26 start docked, and launch | BUILT (`RR_ABI` 72) | - |
| H-S27 the hulls and outlines | BUILT (the outlines and masks drawn by STN; the hulls wired, `RR_ABI` 58) | a player livery (Q6) |

---

## 7. Open questions for the owner, each with a recommendation

**All of the owner's open questions, this plan's among them, are gathered
and numbered in [REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md)**
(the number there is given beside each list below). This section is kept
as the record of where each came from.

Answered on 2026-12-07 and moved to section 8: the class names, the
currency's name (CROWNS), armour, routing recorded, stacks, the inventory
pausing, eject (a pod), slot creation, slots not sharing META, NEW RUN over
a live run (ABANDON RUN), Skirmish with locked ships, debug mode, credits at
death, the layout (in the viewscreen), tabs, parts, mission dump, breach,
repair, enemies, text, the file write, modules, the dock.

Still open (REGULUS-OPEN-QUESTIONS: Q1 is its Q35, Q2 Q20, Q3 Q67, Q4
Q37, Q5 Q55, Q6 Q62, Q7 Q66; Q3, Q4 and Q7 are BUILT as recommended, Q5
as the slot's class rather than its classes in turn):

- **Q1 Starter credits by background or by class?** Recommend by
  background (500 for the one stub); the class is already the trade-off.
- **Q2 A power SPILL?** Should the plant's shield share go to the guns
  while the shield is full? Recommend not yet: it changes every fight
  (today's included) and is a lever for the balance pass.
- **Q3 Breach thresholds.** Recommend two (below 2/3 and 1/3 of the hull),
  a breached section empty or not (losing capacity is part of the cost).
  The alternative is breaching only filled cells.
- **Q4 Repair prices.** Recommend 2 credits a hull point and 40 a section,
  so a WREN's full repair is 300 credits of its 500.
- **Q5 What turns on the title?** Recommend the slot's unlocked classes in
  turn; an empty slot shows the WREN.
- **Q6 A player livery** (an art question from the hull pass): KITE and
  CORSAIR wear the pirates' colours; recommend steel and glass for every
  flyable hull once the player meets pirates flying the same models.
- **Q7 A pod's life.** Recommend a pod stays in its area until it is picked
  up or the ship leaves the area; its loot record survives the departure
  (for dead drops), so Phase 5 can put it back on a return.

Raised during the side tracks (2026-12-07), still open
(REGULUS-OPEN-QUESTIONS: Q8 is its Q45, Q9 Q3, Q10 Q46, Q11 Q49, Q12 Q9,
Q14 Q54). **Q13 is CLOSED**: the guns were built in wave A2, so no interim
nose gun was needed.

- **Q8 The full scan in a fight.** The second S pauses the fight in a full
  scan (SPEC 17.12.2): should it stay off inside escape range?
- **Q9 Combat Form B.** Build the four-line form that leaves the readout
  row live, so that a lock or a missile no longer closes the small scan?
- **Q10 Closing a small scan.** Is Esc the only way to close a small scan
  that S opened?
- **Q11 STN's unrolled text loops.** The third speed round's +1.6KB of
  STN's image (576 bytes of it the unrolled text loops) for its open's
  speed (SPEC 19.14.3): keep, or roll some back?
- **Q12 STARLING's ammunition** (WEAPONS-PLAN 10.3): a rack of 8 and a
  reserve of 16?
- **Q13 An interim nose gun**: WARDEN as the nose gun until wave A2
  builds the guns (WEAPONS-PLAN 12.8)?
- **Q14 Topics in RAM?** *PROVISIONALLY DECIDED by the manager
  (2026-12-07), open for the owner: yes - THE TOPIC STORE, SPEC 19.11.2,
  5KB derived by rrbudget with a WATCH past 12KB; HOLD and STATION name
  STATION.* (Wave H3, SPEC 19.11.1) A topic read inside the
  bracket is a RETURN DOOR (2.8-4.1 s measured), not the 0.4 s this plan
  predicted in 4.2: the window is shared with SCR's save-under, so any
  scan in a run clears it. As built, misses are kept off the common paths
  (the title reads SHIPS at every door; HOLD and STATION name no topic
  yet). Holding the four topics in the module cache (about 5.4KB of the
  launch claim, unpacked) would make every topic a copy at any mode change.
  Recommend: decide when STN's screens (H4/H7) and the arrival (H7) start
  reading topics - that is when misses would become common.

Q12 and Q13 are the weapons plan's; they were listed here while that
plan's question list was being extended on wave A0's branch.

---

## 8. Decided by the owner (2026-12-07)

The direction (top of this plan) first:

| decided | where it lands |
|---|---|
| save slots 1-9 on the front screen, shown off to the side; created if none; D deletes with a confirmation | H-S1 to H-S3; SPEC 19.7 |
| the front screen offers RUN and QUICK SKIRMISH | H-S4 |
| NEW RUN: the meta store (not this phase), ship type, background, perks; the seed shown; seed entry debug-only | H-S6 to H-S11 |
| first run of a slot: tutorial pages in the viewscreen; H reopens them | H-S24 |
| every new run: the backstory, then the station with starter credits | H-S25, H-S26, H-S17 |
| a hold, an inventory on I, select and eject, the right three quarters, the left quarter for ship stats or a station menu | H-S18 to H-S22 |
| credits in a bank, shown on the inventory | H-S17 |
| six flyable ships, one unlocked, each a different playstyle, the starter weaker | section 3 |
| armour; the power plant with three-way routing | 3.3.1, 3.3.2 |

Then the answers of 2026-12-07, in the owner's words:

| the owner | what it moved |
|---|---|
| CLASS NAMES: "Wren, Kite, Corsair, Mastiff, Pilgrim, Atlas I think sound good." | WREN, KITE, CORSAIR (was HALBERD), MASTIFF, PILGRIM (was DROVER), ATLAS (was CARAVEL): 3.1, `rrship.CLASS_NAMES` |
| LANTERN: "sounds like an avoidance Kite, but could work"; MAGPIE: "Magpie salvages more." | two named future classes, ids 6 and 7 reserved: 3.6 |
| THE CURRENCY: "Crowns is perfect, yes, fits the theme" (Regulus means "little king"); earlier: "credits are a run's currency - 'Merits' or whatever we end up calling them are the currency outside a run." | the META currency is **CROWNS**: earned at a run's end, spent between runs on unlocks; one text constant (`rrship.CURRENCY`; on the guest SHL's `sh_s_merit`, renamed `sh_s_crowns` and reading `CROWNS +` in H1); the file field stays a number (`pts`), so no format moves; credits stay the run's and are lost with it |
| "Towing pods - I think pods are towed into cargo hold, but it can still have salvage advantages. Pods are things we'll sometimes spawn, but we always spawn Debris, and debris can be 'salvaged' into scrap, which can be sold. Magpie salvages more." and "Towing - I think is 'tow it into the cargo hold'. (We need a scan pod too)" | no towed-behind pod: a pod is picked up INTO the hold (H-S20, SPEC 19.10); SCRAP in the item table now, salvage later; a pod can be scanned |
| "Cargo mass slows the ship - yes, turn rate and top speed." | 3.3.4: speed_max, rev_max, turn_rate; accel not |
| "Ejecting pops out a pod - yes. Not so much for dump to run, but if they dump on accident, and we can use this for 'dead drop' missions." | H-S19, wave H6 IN (the earlier Q7's recommendation overruled); a pod is a small thing, not the area's one big item |
| "Tabs - can do different screens in tabs if needed." / "'Ship parts' can be another screen, like inv, but for upgrading ship parts at a station (or swapping out parts - if you loot/acquire a part/weapon, or buy one)." | H-S23 tabs; the parts model, SPEC 19.3; the PARTS screen a station tab, stubbed (read-only list) here, swapping in 4b |
| "Mission cargo dump would cancel the mission, yes." | SPEC 19.4: ejecting an `ITF_MISSION` item asks twice and cancels its mission |
| "I like the idea of a 'hull breach section loss' - you should protect your hull." | H-S21, SPEC 19.5 with `BREACH_AT` tunable |
| ARMOUR: "Yes, that sounds like a good implementation of armor; this can be better than 'give them more hull' because hull points should cost credits to fix. This makes tank ships with low shields viable." | hull only, after shields (3.3.1); REPAIR costs credits at a station, shields recharge free (H-S22, SPEC 19.5) |
| Quick Skirmish may use locked ships: "lets them try it out first" | H-S12 |
| "Unlocks are per slot - a slot is a save, and a save has its own progression." | META per slot with `unlocked` (SPEC 19.7) |
| "Surprisingly, I like the viewscreen A better than fullscreen. And it lets us redraw less to get in/out of the screen." | the inventory, station and parts screens draw INSIDE the viewscreen with the cockpit frame kept; the hold lattice sized to it: 8 x 4 with ATLAS at 7 x 4 = 28 (3.7) |
| STACKS: one item type per cell "keeps it simple, so ok; though we will need a stack counter" | (item, count) cells, a per-type STACK limit (3.8, SPEC 19.4) |
| The inventory "pauses in the same sense opening any dialog does, yes, it stops the render work we don't need to be doing" | HOLD and STATION tick nothing and render no world (SPEC 19.13) |
| Front screen: arrows and Enter "as on the options screen today" | H-S4 |
| "If the option is changed based on the state, then that means they have to abandon a run to even have a new run option, but yes abandoning a run should be an option." | a live slot offers CONTINUE and ABANDON RUN (confirmed, paid as a death); NEW RUN only without one (H-S4) |
| A slot is created at its first NEW RUN (agreed); debug mode as recommended (agreed) | H-S2, H-S11 |
| ENEMIES: "We can make models for these; the plan is for more enemy ships to exist than player ships anyway, to provide variety in what they fight. And for enemy ships to have varying stats, increasing as they go through the galaxy." | the ENEMY table and the tier rule (3.5, SPEC 19.9) |
| TEXT: "We'll probably need a good amount more text, yes. We haven't even gotten into factions yet, and their pilots/taunts/station text, or missions, etc." | text topics read at a door into a window shared with the console save-under (4.2, SPEC 19.11); MODELS' size unchanged |
| FILE OFFSET WRITE: "We should have this from our dos work a long time ago, at least, kernel wise; dos programs needed the same 'write part of a file'." | `OSAPI_FILE_WRITE_AT` (SPEC.md 18.4.7) through a new `od_write_at` include entry, cluster-aligned (4.1) |
| MODULES AND MEMORY: "I'll let you figure out how to best organize it. We do still have our ram constraints, so keep space as tight as possible (in modules, but in total too)." | STN as a KEEP module named only by its rows; topics in a shared window; predicted bytes in 4.3 |
| The dock: "Will need a station dock, yes. I'll let you plan the order from what we know, and what we know is coming up." | the wave order of section 6 |
| (the ship art pass, merged 2026-12-07) | WREN, PILGRIM, ATLAS on their own hulls; the 8 x 4 lattice with the art's masks and ATLAS at 28 (3.7); outlines per adapter form (SPEC 19.14); three enemy hulls (3.5) |
| "status column" was not clear | renamed **the ship status panel** (the left quarter of the inventory screen); what it shows is H-S18 |

And during Wave H4 and its follow-ups (2026-12-07). Rows marked
*(relayed)* were given to a re-sync rather than found in the record's own
words:

| the owner | what it moved |
|---|---|
| "If they eject multiple things in one area, just put them in the existing pod, unless we can afford to draw multiple pods at once"; E takes the cursor's stack: "Yes, this is probably fine" | ONE POD AN AREA, a group of loot records of up to four stacks, a fifth eject refused (SPEC 19.10); built in STN |
| "Yes, go ahead with the optimizations" | the cheap close: no mode set on leaving the inventory (SPEC 19.13) |
| "we can drop the total displays here" (once the cockpit's top strip shows them) | the panel's rows became HULL, FIX and DRV; credits and cargo in the strip (SPEC 19.14) |
| ATLAS keeps its 28-cell hold: aligned cells were measured and did not pay *(relayed)* | the holds unchanged (SPEC 19.14's byte-aligned cells) |
| "Recommended set looks good" (the tab designs) *(relayed; the record has "recommended set")* | HOLD, SHIP (the schematic) and PARTS (the list), one frame and one panel (SPEC 19.14.1) |
| Repair, rearm and refuel are a STATION's services only, never flight's; stations offer varying sets; the parts list may be reused at a station *(relayed)* | the service mask `RRSL_SVC` (SPEC 19.13), the greyed entry's fact (19.14.1) |
| An open slower than about a quarter second draws on the visible page, as its progress *(relayed)*; "draw each pixel once" means to the SCREEN (REGULUS-PLAN 16.1) | STN draws on the page on the glass, the hull's rows filled whole (SPEC 19.14.1, 19.14.2) |
| CGO in the cockpit's top strip may give way to fuel; the cargo total back on the cargo screen *(relayed)* | the cargo load on HOLD's title (SPEC 19.14.1) |

---

## 9. What this changes in the overall plan

- Phase 4 becomes **4a (this plan)** and **4b (stations proper: the market,
  prices, part purchases and swapping, factions)**. `RRM_STN`, reserved for
  Phase 4, is built here in slot M4 and extended by 4b.
- *Owed* loses "the dock's launch" (H-S26). "Salvage, loot records, the
  cargo pod and towing" becomes "salvage into SCRAP" (pods and pick-up are
  built here).
- META becomes per slot, its currency CROWNS.
- Phase 6 gains what is reserved here: META's `unlocked`, `perk_slots`,
  `perks_owned`, `store`, and the class unlock costs.
- Phase 5 (missions) gains the dead drop (a pod's loot record kept by node)
  and mission cargo that an eject cancels.
