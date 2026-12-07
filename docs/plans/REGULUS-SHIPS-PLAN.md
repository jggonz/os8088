# REGULUS RUN - ships, the hold, credits and the save slots (Phase 4a)

**Status (2026-12-07): PROPOSED. Nothing in this plan is built.** It is
written against `RR_ABI` 36 and `RR_SIMVER` 21 at `10b88f83e` on
`claude/space-combat-sim-plan-ghcnlx`. The whole-game plan is
[REGULUS-PLAN.md](REGULUS-PLAN.md) (sections 9 and 10, *Owed*). The
contract is [../REGULUS-SPEC.md](../REGULUS-SPEC.md), cited `SPEC n`. Where
this plan and the SPEC differ, the SPEC is right. The model for how a phase
plan is written is [REGULUS-GALAXY-PLAN.md](REGULUS-GALAXY-PLAN.md).

This phase moves a step back from the overall plan's Phase 4 (Stations: trade,
outfitting, the economy). It builds what a station, salvage and trade will
need to make sense: **ships that differ, a hold, credits, and a front end of
save slots and a new-run flow**. It also builds the menus around them, stubbed
where their content belongs to a later phase. Phase 4 proper (the economy,
the market, outfitting purchases) becomes Phase 4b and starts from what this
leaves in place.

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

(The six ships' paragraphs are quoted in section 3.1, each beside its numbers.)

**The standing decisions this plan obeys** (REGULUS-PLAN 16.1):

- a normal station is probably a menu in the viewscreen;
- one big item per area;
- 16 debris pieces, with room for a future cargo canister;
- the keyboard layout will be reworked later;
- death UPDATES the save and pays the meta currency;
- F9 is the recording's save and F10 save-now;
- "take what memory it needs, grow automatically, warn early about 64KB";
- nothing is shipped until the game merges (bump formats, regenerate, no legacy readers);
- the simulation is deterministic and the host references are normative (`rrsim.py`, `rrgal.py` and, new here, `rrship.py` first; the guest equal to them);
- **the loadout never reaches the simulation directly**: a derivation makes the stat block, and combat reads only that.

Every figure is labelled. **Measured** is quoted from the SPEC (MartyPC's
4.77 MHz 8088). **Predicted** is arithmetic from measured unit costs and has
never been run. **Proposed** is a number this plan chooses, for the owner to
accept or change. A **budget** is a limit we gate. Every stat, size, cost,
price and constant below that is not marked measured is proposed. The working
names WREN, KITE, HALBERD, MASTIFF, DROVER and CARAVEL, and LEGACY for merit,
are proposals pending the owner (section 7).

---

## 1. Scope

### 1.1 What this phase delivers, in one paragraph

**The save is per-pilot, the ships differ, and a run starts docked.**

- **The front screen** shows the selected save SLOT (1-9) off to the side. Each slot is one pilot: its own META and its own run.
- **Slots** are changed with 1-9, created on first use, and deleted with D and a confirmation.
- **Two choices** sit on the front screen: RUN (CONTINUE or NEW RUN) and QUICK SKIRMISH.
- **NEW RUN is a sequence of pages:** the meta store (a stub), ship select, background (a stub with one background), perks (a stub), and the galaxy seed (typed only in debug mode).
- **The first run of a slot** opens tutorial pages in the viewscreen, and H reopens them.
- **Every new run** opens the backstory conversation at the home station. You start DOCKED with starter credits in the run's bank, and you LAUNCH from the dock, which is the owed launch.
- **Six ship classes** each fly differently, from a stat block extended by ARMOUR, the POWER PLANT with three-way ROUTING (P, shown on the HUD, recorded), the JUMP DRIVE's charge, and MASS, which the cargo slows.
- **The HOLD** is a grid of cells over the ship's outline. I opens the INVENTORY screen: the grid in the right three quarters, ship stats, state and credits in the left quarter. You select cells and EJECT cargo there.
- **The same screen's station form** (a menu in the left quarter) is the new station screen, with stubbed entries.

### 1.2 What is NOT in this phase, and what each gets now

| not built | what this phase leaves so the later phase moves no format |
|---|---|
| the META STORE's contents (unlocks for sale, upgrades) | a STUB page first in NEW RUN; META's `unlocked` class mask, `store` 16 bytes and `perks_owned` reserved per slot (4.5); unlock costs written in `rrship.py` as constants, unused |
| PERKS and perk slots | a STUB page in NEW RUN (`PERK SLOTS 0`); META `perk_slots`, `perks_owned`; RUN `run_perks` (4 ids, 0) |
| backgrounds beyond one | the background page with ONE background (stub text); RUN `run_bg`, META `bg_unlocked` |
| missions | the station menu's MISSIONS line, a stub; RUN `run_hooks` (32 bytes) kept; item flag `ITF_MISSION` defined |
| trade, prices, the economy, the market | the station menu's MARKET line, a stub; the item table's `value` field (a base price nothing reads); credits exist and nothing spends them |
| outfitting purchases, modules, slot layouts | the station menu's OUTFIT line, a stub; the ship record's 20 reserved bytes (Phase 4b's module ids); the derivation takes a class and a hold mass and is where modules will enter |
| SALVAGE, loot records' contents, towing | unchanged hooks (SPEC 12.10.4); `run_loot` kept; the hold's put rule (`hold_put`) is defined for them; the ejected POD as an area thing is H-S24, built only if the owner says yes (Q7) |
| the six classes as ENEMIES | the enemy presets stay today's three (3.5) |
| the memorial screen (G-S12) | untouched; RESULT's award line is renamed when merit is |
| the keyboard rework | new keys are chosen from the free ones and listed in 4.7 so the rework sees them |

---

## 2. The stories

Every story is a user-visible outcome with how it is verified. *Verify*
names the host check first and then the guest row. Rows marked **(new)** are
for the trailing test agent (6.2), and **(exists)** rows change their
expectations. Nothing here is ticked.

### 2.1 Slots and the front screen

- [ ] **H-S1 The front screen shows the selected slot.** Beside the title,
  a SLOT box says `SLOT 3` and the pilot's state: `EMPTY`, `NEW PILOT`,
  `RUN AT NOMAR  JUMPS 3`, `LAST RUN: KILLED`, `LAST RUN: REGULUS` or
  `SLOT DAMAGED`. Under it are `LEGACY 140` (the renamed merit) and
  `SHIPS 2/6`. **1-9** select a slot and redraw only the box and the RUN
  line. The choice is remembered in `REGULUS.CFG` (`RRO_SLOT`). *Verify:*
  `rrship.py slots FILE` prints the same box lines as the guest (`t_regulus_ship`
  (new)); one boot per adapter by keys (`regulus-slots` (new)).
- [ ] **H-S2 An empty slot becomes a pilot.** An empty slot shows `EMPTY`
  (`NEW PILOT` once created). It is CREATED - its record written with an
  empty META and state `FRESH` - when NEW RUN commits in it (the seed
  page's Enter, H-S10). Browsing slots never writes the disk. The file
  `REGULUS.SAV` is created the first time any slot is (Q8 asks the owner
  whether to create on selection instead). *Verify:* `regulus-slots`: an
  empty volume, slot 4, NEW RUN, Esc to the title; the file equals
  `rrship.save_bytes`, slot 4 LIVE and the other eight zero.
- [ ] **H-S3 Delete a slot with D and a confirmation.** D on the front
  screen with a non-empty slot shows `DELETE SLOT 3?  Y DELETES  ANY OTHER
  KEY KEEPS`, a modal line. Y zeroes that slot's sector on disk, and its
  META goes with it. D on an empty slot says `SLOT 3 IS EMPTY`. *Verify:*
  `rrship.delete_slot` on the host; `regulus-slots`: delete slot 4, the
  file's sector 3 zero, the others untouched, and the box `EMPTY`.
- [ ] **H-S4 Two choices: RUN and QUICK SKIRMISH.** Under the title are two
  lines, chosen with Up/Down and taken with Enter: `CONTINUE RUN` (a live
  run) or `NEW RUN` (none), and `QUICK SKIRMISH`. On a live slot, Left/Right
  on the first line flips CONTINUE and NEW RUN. NEW RUN over a live run asks
  `ABANDON THE RUN AT NOMAR?  Y/N` (an abandoned run ends `ABANDONED` and
  pays the award as a death: Q10). O is the options page and Esc quits, as
  today. QUICK SKIRMISH is today's SETUP (H-S12 gives it six classes). The
  title's C and N hotkeys are retired (4.7). *Verify:* `regulus-slots` by
  keys; `regulus-run-new` (exists) re-pathed through the menu.
- [ ] **H-S5 A slot's run saves into that slot.** F10, Esc out of a run,
  death and REGULUS write the SELECTED slot only: one sector in place (K7,
  5.6) or the whole file on its first write. CONTINUE takes that slot's run.
  A damaged slot is refused alone; the eight others still load. *Verify:*
  `regulus-save-exact` (exists) widened: the per-slot fence against
  `rrship.load_slot` over every single-bit flip of three records in each of
  three positions; `regulus-run-save` (exists) in slot 7 with slot 2 holding
  another live run, both continued in turn.

### 2.2 The new-run flow (SHL's pages, Esc steps back one page)

- [ ] **H-S6 The meta store page (stub).** The first page: the store's
  name (pending the merit rename), the slot's points (`LEGACY 140`) and
  `NOTHING FOR SALE YET`. Enter goes on. *Verify:* by keys in
  `regulus-newrun` (new).
- [ ] **H-S7 Ship select.** All six classes are listed in a fixed order.
  The selected one turns in the view, with its stat bars and the owner's
  one-line intent (3.1). A LOCKED class is shown greyed (the CONTINUE
  checkerboard, SPEC 18.22) with `LOCKED` and its proposed cost; Enter on it
  says `LOCKED - THE STORE UNLOCKS IT`. Only WREN is unlocked in a new slot.
  In debug mode (H-S11) a locked class can be taken and is marked `DEBUG`.
  *Verify:* `regulus-newrun`: the six pages' bars equal `rrship.bars(class)`,
  Enter on a locked class refused, and the debug flag takes it.
- [ ] **H-S8 Background (stub).** One background, its name and three lines
  of text from the TEXT part (placeholder words, 4.11). Enter goes on.
  *Verify:* `regulus-newrun`.
- [ ] **H-S9 Perks (stub).** `PERK SLOTS 0` and `THE STORE SELLS PERKS
  AND PERK SLOTS`. Enter goes on. *Verify:* `regulus-newrun`.
- [ ] **H-S10 The galaxy seed, shown.** `GALAXY 2A17` and `ENTER LAUNCHES`.
  The seed is rolled off the tick counter when the page is first entered
  (cosmetic: it is chosen BEFORE the run and recorded in it). Outside debug
  mode it cannot be edited. Enter: `GENERATING...`, the slot is saved
  (H-S2), and the run begins (H-S21 to H-S23). *Verify:* `regulus-newrun`:
  the slot's RUN part equals `rrship.new_run(class, bg, gseed)` byte for byte.
- [ ] **H-S11 Debug mode.** Proposed: debug mode is ON for the session once
  the debugger has been opened (Shift+F10), or while `REGULUS.CFG` carries
  `RRO_DEBUG` (set by `rrprobe`'s `RRMB_OPT`, so a row needs no keys). The
  title shows `DEBUG` in a corner. It allows four things: the seed page
  takes 0-9, A-F and R exactly as today's NEW RUN page does (SPEC 18.17);
  locked classes are selectable; QUICK SKIRMISH's area row offers KESTREL
  and `SYS <seed>` (outside debug mode, backdrop areas only, Q12); and H
  shows the tutorial pages even in contact. *Verify:* `regulus-newrun` with
  the option set by mailbox; `regulus-gen-setup` (exists) sets it first.

### 2.3 The six ships

- [ ] **H-S12 Six classes fly differently.** Section 3's table is in
  `rrship.py`, emitted into `rrsim.inc`. Quick Skirmish's YOU row cycles all
  six (Q11: locked ones too) against today's three enemies. *Verify:*
  `rrsim --selfcheck` and `rrship --selfcheck` (`t_regulus_sim`,
  `t_regulus_ship`); the bot fights of `regulusexact`/`regulusflight`
  (exists) run per class; one boot per adapter flying each class.
- [ ] **H-S13 Armour.** Hull damage, after the shields have taken what
  they can, is reduced by the class's armour: `rem -= (rem x armour) >> 8`,
  never below 1 (3.3.1). The inventory's left column shows it as a
  percentage. *Verify:* `rrsim` lockstep with FLT (`regulusexact`) over
  hits on every class; a host unit row on `damage()`.
- [ ] **H-S14 Power plant and routing.** The plant's output feeds both
  shield recharge and weapon energy. **P** cycles the routing SHIELDS ->
  BALANCED -> WEAPONS. The NOTE says `POWER TO SHIELDS`, `POWER
  BALANCED` or `POWER TO WEAPONS`, and a three-cell HUD field shows `SHD`,
  `BAL` or `WPN` for good. The change is RECORDED (`EVT_ROUTE`) and a
  recording replays it. The routing survives a save (ship record).
  *Verify:* `rrsim` (the rule, 3.3.2) against FLT in lockstep with routing
  changes mid-fight; F9 after three P presses replayed by `rrsim play`
  (`regulus-route` (new)); the field seen on CGA, Hercules and VGA.
- [ ] **H-S15 The jump drive by class.** The spool, the escape spool and
  the drop-out recharge scale with the class's `drive` (3.3.3): the KITE
  escapes an interception in 1.5 s, the MASTIFF and CARAVEL in 4.0 s.
  *Verify:* `rrnav --selfcheck` with the per-class rule; `regulus-nav-*`
  (exists) unchanged for HALBERD, whose drive is today's 109.
- [ ] **H-S16 Cargo slows the ship.** A full hold lowers the top speed,
  reverse, acceleration and turn through the derivation (3.3.4). The
  inventory shows `SPEED 1350/1800` (loaded/empty). *Verify:*
  `rrship.derive` against the guest's include under unicorn
  (`regulus-hold-exact` (new)); a flight with a full CARAVEL hold measured
  slower in `regulus-hold`.

### 2.4 The hold, credits and the inventory screen

- [ ] **H-S17 Credits: the run's bank.** `run_credits` is 32 bits. A new
  run starts with its background's starter credits (proposed 500). They
  show in the inventory's left column (`CR 500`) and on the station screen.
  Nothing spends them yet. They are saved with the run and lost with it
  (Q14 asks about carrying some into META). *Verify:* `rrship.new_run`
  bytes; `regulus-newrun`.
- [ ] **H-S18 The INVENTORY screen (I).** In a run, in `SYSTEM` out of
  contact, **I** opens it (mode `HOLD`, no tick, 4.8). The RIGHT THREE
  QUARTERS show the ship's outline with the hold's 8 x 4 lattice over it.
  The class's usable cells are drawn as boxes, and each filled cell shows
  its item's glyph. The LEFT QUARTER shows the ship's stats and state
  (4.9) and the credits. Arrows move the cursor over usable cells, and the
  cell under it is named in the left quarter (name, mass, base value).
  Enter MARKS or unmarks the cell. **I** or **Esc** go back (the cockpit
  is redrawn as MAP's leaving does). F10 saves on the way out (the
  `RRSL_SAVE` rule of SPEC 18.22). In contact, or outside a run, I says
  `NOT IN CONTACT` / `NO HOLD` (Q6). *Verify:* `regulus-hold` (new):
  open, move, mark, close on three adapters; the screen's cells equal
  `rrship.hold_view` under unicorn (`regulus-hold-exact`); the opening and
  a cursor move measured (5.4).
- [ ] **H-S19 Eject.** **E** in the inventory ejects the marked cells, or
  the cursor's cell if none is marked, after `EJECT 3 CELLS?  Y/N`. A cell
  with `ITF_MISSION` asks a second time. The cells empty, the hold mass
  falls, and the derived stat block is applied to the flight by
  `EVT_PSTAT`, so the ship is faster on the next tick and a recording
  replays it. In this phase the cargo is GONE (Q7; H-S24 is the
  alternative). *Verify:* `rrsim play` of F9 after an eject (`regulus-hold`);
  the block's `pstat` equals `rrship.derive(class, mass)`.
- [ ] **H-S20 The station form.** Docked at a STATION, the same screen has
  a MENU in the left quarter: `HOLD`, `MARKET`, `OUTFIT`, `MISSIONS`,
  `PILOT`, `LAUNCH`. Up/Down choose and Enter takes. `HOLD` moves the
  cursor into the grid (Esc back to the menu). MARKET, OUTFIT and MISSIONS
  show a stub line (`NO MARKET HERE YET`). PILOT shows the background's
  name and the credits. LAUNCH (or Esc on the menu) leaves (H-S23). Eject
  is not offered docked. Gates and other interactions keep SCR's dock
  screen (SPEC 17.12.1). *Verify:* `regulus-hold` docked.

### 2.5 Arriving: the tutorial, the backstory, the dock

- [ ] **H-S21 First-run tutorial pages, and H.** On a slot whose META has
  not seen them, a new run's first frame opens the TUTORIAL in the
  viewfinder (SCR's `RRPF_VIEW`, a new situation `RRPS_HELP`). There are
  five pages (proposed: FLYING, NAVIGATING, FIGHTING with P's routing, THE
  SHIP with I, H and F10, THE RUN: dock, trade, salvage, the lanes to
  REGULUS, death pays LEGACY). Left/Right page and Esc closes. The flag is
  set in META before the NEW RUN save. **H** reopens them in `SYSTEM` out
  of contact. *Verify:* `regulus-intro` (new): a fresh slot shows them, a
  second run does not, and H shows them; the pages' text equals
  `rrtext.py`'s entries.
- [ ] **H-S22 The backstory conversation.** After the tutorial, or first
  on a later run, the home station hails with the background's backstory
  (a `RRPS_STORY` situation in the viewfinder, the station's portrait, a
  few lines, one option `I'LL GO`). The text is the owner's to write: a
  placeholder ships (4.11). Shown once per NEW RUN, never on CONTINUE.
  *Verify:* `regulus-intro`.
- [ ] **H-S23 Start docked, and launch.** After the conversation the run
  is in the STATION screen of the home station. CONTINUE also starts
  docked at the saved node's station. LAUNCH puts the ship `LAUNCH_HU` (1
  km) from the station, facing away, at half speed: NAV's rule
  (`rrnav.launch`, written in H0), taken from the link and RECORDED
  (`EVT_LAUNCH`). This closes *Owed*'s "the dock's launch". Leaving SCR's
  docking screen at a station by the offer (`ENTER: DOCK`) now opens the
  STATION screen too. *Verify:* `rrnav --selfcheck` launch proofs (clear of
  the station's bump, facing away); `regulus-intro`: dock, launch, F9
  replayed.
- [ ] **H-S24 (owner-gated, Q7) An ejected pod stays in the area.** EJECT
  spawns a `TK_POD` area thing behind the ship, holding a `run_loot`
  record of the item and count, drawn as one steady MARK (no R3D change)
  until the canister polygon and towing exist. *Verify:* `rrsim` event
  `EVT_POD`; `regulus-hold`.
- [ ] **H-S25 The WREN's model and the six outlines.** A new prop model for
  the starter (`apps/regulus/models/props/wren.rrm`). Until it exists the
  lancer stands in. Each class gets the inventory outline and cell mask
  (4.3), generated by `rrship.py outline` from the model's plan view and
  adjustable once the concept art lands. *Verify:* `rrmodel`/`rrprops`
  proofs; `rrship --selfcheck` (every usable cell inside the outline).

---

## 3. The six ships

### 3.1 The owner's intent, ship by ship

| class (working name) | model | the owner's words |
|---|---|---|
| **WREN** - the starter | new prop (lancer until then) | "The only ship worse than other ships (not balanced against them ... It should be a challenge to actually win in this ship). Balanced, but tends towards fights. Low cargo space. Acceptable, but not great controls, power plant ... Low armor ... Middle hull." |
| **KITE** - raider | `raider` (R3D's own, 2) | "Light ship. Medium light weapons, top speed much higher than other ships, quick charging jump drive. Tiny cargo. Tiny armor. Tiny shields. Fragile hull. Turns super quickly. You dodge and run more than fight" |
| **HALBERD** - fighter | `fighter` (R3D's own, 0) | "A mid range fighting ship. Tiny cargo, good all around fighting stats. The ship you want to take to a fight where you don't know what you are up against." |
| **MASTIFF** - gunship | `gunship` (R3D's own, 1) | "Heavy hard hitting weapons (boost to all dmg output). Slow, turns slow. Heavy armor. Low cargo." |
| **DROVER** - cargo runner | `corvette` (prop 28) | "Medium cargo. Can still dogfight, but not as well as any of the fighter ships. Decent armor/shields." |
| **CARAVEL** - freighter | `freighter` (prop 26) | "Large cargo. Heavy armor. Slow. Doesn't want to dogfight." |

The five after WREN are balanced against one another. WREN is deliberately
weaker on every axis and middling on none but the hull.

### 3.2 The stat table (all proposed: a starting point for balance)

Units are `rrsim`'s:

- speed is `speed_max` (today's fighter 3,100);
- turn is `turn_k` / `turn_rate`, with degrees a second for one held axis = `turn_rate` / 256 x 2086 / 2^(`turn_k`+1);
- armour is in 1/256 of hull damage removed;
- plant is units a phase-2 tick (every 3 ticks);
- drive is the escape spool in ticks (36.41 a second);
- mass is tonnes;
- the hold is cells of the 8 x 4 lattice.

`W(kind, dmg, cool, energy, range ...)` is rrsim's.

| | WREN | KITE | HALBERD | MASTIFF | DROVER | CARAVEL | today's fighter / gunship / raider |
|---|---|---|---|---|---|---|---|
| speed_max / rev_max | 2700 / 700 | **4200** / 1000 | 3100 / 800 | 2000 / 600 | 2600 / 700 | 1800 / 500 | 3100/800, 2000/600, 3600/900 |
| accel | 36 | 72 | 48 | 24 | 32 | 18 | 48, 24, 60 |
| turn_k, turn_rate (deg/s) | 4, 140 (35.7) | **3, 160 (81.5)** | 4, 171 (43.5) | 5, 171 (21.8) | 4, 128 (32.6) | 5, 128 (16.3) | 43.5, 21.8, 32.6 |
| shield_max / shield_delay | 110 / 120 | 80 / 80 | 160 / 110 | 220 / 130 | 180 / 120 | 200 / 140 | 150, 220, 120 |
| hull_max | **150** (middle) | 80 | 140 | 240 | 180 | 300 | 120, 220, 100 |
| armour (/256, %) | 26 (10%) | 13 (5%) | 38 (15%) | 90 (35%) | 51 (20%) | 90 (35%) | (new) |
| plant (BAL: energy/s, shield/s) | 4 (24, 6) | 6 (36, 9) | 5 (36, 6) | 7 (49, 9) | 6 (36, 9) | 6 (36, 9) | (new; 5, 7, 5 equal today's rates, 3.3.2) |
| energy_max | 320 | 360 | 420 | 600 | 440 | 360 | 400, 600, 360 |
| hit_radius / bump | 20 / 75 | 16 / 70 | 20 / 75 | 30 / 80 | 26 / 85 | 34 / 90 | 20, 30, 18 / 75 |
| primary mount | beam W(2, 14, 9, 20, area 14) | beam W(2, 10, 8, 20, area 16) | beam W(2, 12, 8, 22, area 16) | bolt W(18, 24, 20, 40, 32, 150, 5) | beam W(2, 14, 9, 20, area 14) | beam W(2, 16, 10, 18, area 12) | |
| alt mount | missile, 2 rounds | bolt W(10, 32, 22, 34, 40, 110, 5) | missile, 3 rounds | missile, 4 rounds | bolt W(12, 36, 24, 36, 36, 120, 5) | bolt W(12, 44, 24, 32, 30, 140, 5) | |
| damage bonus (/256) | 0 | 0 | 0 | **64 (+25%)** | 0 | 0 | (new, derivation only) |
| flares | 2 | 6 | 3 | 4 | 4 | 8 | 3, 4, 5 |
| drive (escape / spool / recharge, s) | 130 (3.6 / 1.2 / 3.6) | **55 (1.5 / 0.6 / 1.5)** | 109 (3.0 / 1.0 / 3.0) | 145 (4.0 / 1.2 / 4.0) | 109 (3.0 / 1.0 / 3.0) | 145 (4.0 / 1.2 / 4.0) | 109 / 36 / 109 for all |
| mass (t) | 40 | 25 | 45 | 90 | 70 | 120 | (new) |
| hold cells (mask shape) | 6 (3 x 2) | 3 (3 x 1) | 4 (2 x 2) | 6 (3 x 2) | 16 (4 x 4) | 32 (8 x 4) | (new) |
| unlock cost, LEGACY (Phase 6) | 0, unlocked | 300 | 400 | 600 | 350 | 500 | |

What the table means in play:

- **HALBERD** is today's fighter with the new stats at neutral, so it flies as today.
- **MASTIFF's bonus** is applied by the derivation to its weapons' `dmg` (bolt 18 -> 22, missile 40 -> 50). A 2-point beam gains nothing from 25%, which is one reason the MASTIFF carries no beam.
- **The award**, as measured today, is roughly 40-120 LEGACY for a short run, so an unlock is three to ten runs: a guess, to be set by Phase 6.

### 3.3 The new stats, defined

#### 3.3.1 ARMOUR (`armour`, u8, in STAT)

It applies to **hull damage only, after the shields**. In `damage()`:

    rem = dmg - pshield (the part the shield did not stop)
    rem = rem - ((rem * armour) >> 8)
    rem at least 1

This holds for a bolt, a beam, a missile and the enemy's shots alike. A bump's
shield loss is untouched (it is shield-only). The enemy presets carry
armour 0 in this phase, so today's fights do not move (3.5). The cap is
`ARMOUR_MAX` 192 (75%). Shields reduced by armour is Q3, and the
recommendation is no: shields and armour stay distinct, and armour is what
makes a big hull worth flying with its shields down.

#### 3.3.2 The POWER PLANT and ROUTING (`plant`, u8, in STAT; `proute`, `psacc`, `esacc` in the block)

`plant` REPLACES `energy_rech` and `shield_rech`. On phase 2 (every 3
ticks), with `P = plant` and `q = ROUTE_Q[proute]` (SHIELDS 3, BALANCED 2,
WEAPONS 1):

    s = (P * q) >> 2          the shield share
    w = P - s                 the weapons share
    if the shield is full or its delay is running: w = P, s = 0   (spill)
    energy = min(energy_max, energy + w)
    psacc += s
    on phase 2 of a cycle with (cyc & 3) == 0 and the delay at 0:
        shield = min(shield_max, shield + (psacc >> SH_CONV)); psacc &= (1 << SH_CONV) - 1

`SH_CONV` is 2: four plant units a shield point. At BALANCED a plant of 5
gives energy +3 a phase-2 tick and shield +2 every 12 ticks, which is today's
fighter and raider exactly. A plant of 7 gives +4 and +3, today's gunship.
The enemy flies BALANCED always (its own `esacc`; no routing field). Routing
SHIELDS gives a plant of 5 shield 3 and energy 2. WEAPONS gives shield 1 and
energy 4. Default BALANCED at every setup. The routing is kept in the ship
record and restored by CONTINUE.

**The key** is P (typed, all flying modes, 4.7). SHL takes it and writes the
link's `RRSL_ROUTE` (the new routing + 1). FLT's next TICK takes it, writes
`proute` and puts `EVT_ROUTE` in its ring, as NAV's tick does with
`EVT_SELECT`. This keeps input-word bit 15 free (Q4).

**The HUD:** a three-cell text instrument `TS_ROUTE` (`SHD`, `BAL`, `WPN`)
from a new `RRSX_ROUTE` byte FLT's FRAME publishes. Its place in each
adapter's console art is `tools/rrpanel.py`'s, beside the energy gauge, to
be fixed with the concept art. The NOTE says the change for 110 ticks.

#### 3.3.3 The JUMP DRIVE (`drive`, u8, in STAT; read by NAV's tick)

`drive` is the escape spool in ticks. NAV's tick derives the other two:

- `JT_SPOOL` = (`drive` >> 2) + 9 (36 at 109, today's);
- `ESCAPE_SPOOL` = `drive`;
- `CHARGE_T` = `drive`.

NAV reads the player's `pstat.drive` out of STATE's simulation block (it
already reads that block). Lanes are unchanged (6-9 s by length).

#### 3.3.4 MASS, the hold, and what cargo does (`mass` in the CLASS table; not in STAT)

The simulation never sees mass. The DERIVATION does (4.2):

    f = (mass << 8) / (mass + (hold_mass >> 1))      8.8, at most 256; one DIV
    speed_max, rev_max, accel, turn_rate  x f >> 8
    accel at least 4, turn_rate at least 32

With an average 2.5 t a cell:

- a full CARAVEL (32 cells, 80 t) has f 0.75: top speed 1,800 -> 1,350;
- a full DROVER (16 cells, 40 t) has f 0.78;
- a full WREN has f 0.84.

`hit_radius` does not grow with cargo.

#### 3.3.5 The damage bonus (`dmg_bonus` in the CLASS table)

Applied by the derivation to each mount's `dmg`: `dmg + ((dmg *
dmg_bonus) >> 8)`. The tick has no new field and no new multiply.

### 3.4 Models

Three classes have R3D's own models (fighter, gunship, raider). DROVER and
CARAVEL use the shipped props `corvette` and `freighter` (REGULUS-PROPS 1,
8: "drawn by nothing"). WREN needs a new small prop (H-S25), with the
`lancer` standing in, so the lancer stays free for a future guard enemy.

A player's own model is drawn only on the title, on ship select and in the
inventory's outline, never in flight. So a prop model costs nothing here:
the title and ship select draw one object, and R3D's guest slot (SPEC 11.6)
holds it, at 60-75k cycles for one frame when the class changes (measured
for props at arrivals).

**No R3D growth in this phase.** R3DK is 37,507 bytes against the 40KB
WATCH (measured, `rrlayout.inc`).

### 3.5 Enemies

**The enemy presets stay today's three** (fighter, gunship, raider), with
armour 0 and a plant equal to today's recharge. A Skirmish or an
interception fights exactly as before. Making the six classes enemies is
Phase 4b or 5 (traffic, guards). It meets a real limit then: **R3D has one
guest slot**, so a prop-model enemy in front of a prop station would reload
the slot every frame. When that phase comes it must either move the three
prop classes into R3D's own models (about 560 bytes each across three
levels, measured from `rrmodels.txt`, in all four builds, which takes R3DK
past 39KB and so plans R3D's split first) or add a second guest slot (1KB of
bss and about 150 bytes a build). This plan only records the choice.

---

## 4. Contracts to pin in REGULUS-SPEC before code (Wave H0)

One new section, **SPEC 19 "Ships, the hold, credits and the save
slots"**, with "amends" lines for 12 (the stat block, the tick), 13 (the
HUD field), 15 (the shell, the modes), 17.5 (keys), 17.10 and 17.12.1 (the
launch, the station screen), 17.14 (events) and 18.17 and 18.22 (the RUN
block, the save). **`tools/rrship.py` (new) is normative** for:

- the CLASS table;
- the ITEM table;
- the derivation;
- the hold and its view;
- the slot record and the save file;
- `new_run`;
- the outlines and masks.

`rrsim.py` stays normative for the tick (STAT, power, armour, events).
`rrnav.py` stays normative for the drive and the launch. `rrgal.py`'s
`ship_record`, `ship_class`, `ship_apply`, `save_bytes` and `load_save`
move to `rrship.py` or call it. `rrship.py emit` generates `rrship.inc`
(the classes, items, masks, outlines), never committed.

### 4.1 The stat block (`rrsim.STAT`, 43 -> 44 bytes)

- **Out:** `shield_rech`, `energy_rech`.
- **In:** `plant` (u8), `armour` (u8), `drive` (u8).

The simulation block gains:

- `proute` (u8, the player's routing, 0-2);
- `psacc` and `esacc` (u8 each).

The block grows from 364 to 369 of its 384 bytes, measured at 364 with
`rrsim.STATE`. **Who reads what:**

- FLT's `damage()` reads `armour`;
- FLT's step 12 reads `plant`, `proute`, `psacc`, `esacc`;
- NAV's tick reads the player's `drive`;
- FLT's FRAME publishes `RRSX_ROUTE` (RRSX 18 -> 19 bytes, RRSA moving up one: `RR_ABI`).

The player presets become six (`fs_pship0..5`, CLASS order: WREN 0, KITE 1,
HALBERD 2, MASTIFF 3, DROVER 4, CARAVEL 5). The enemy presets stay three
(`fs_eship0..2`). `RRSN_PLAYER` is a class 0-5 and `RRSN_ENEMY` 0-2.
rrsim's `SHIP_NAMES` splits into `CLASS_NAMES` and `ENEMY_NAMES`. **`RR_SIMVER`
22**: every recording in `tests/regulus/` is regenerated, the attract
demo's included.

### 4.2 The derivation and `EVT_PSTAT`

`rrship.derive(class, hold_mass) -> STAT` is the ONE way a player's stat
block comes to be in a run. It takes the class preset, applies the damage
bonus (3.3.5) and the load (3.3.4), and returns 44 bytes. Phase 4b's
modules will enter here.

On the guest it is a shared SOURCE include, `rrderive.inc`, about 250 bytes
predicted, assembled into SHL (NEW RUN, CONTINUE) and STN (eject, the
dock). Its output is written:

- at a run's setup, into **`RRST_DSTAT`** (44 bytes of the RUN block's unsaved scratch), which FLT's `fl_setup` copies into `pstat` when `RRSNF_RUN` is set;
- in flight, through the link's **`RRSL_PSTAT`** flag with the block in `RRST_DSTAT`. FLT's next TICK takes it: copies `pstat`, clamps `phull`, `pshield` and `penergy` to the new maxima, and records **`EVT_PSTAT`** (44 bytes, the whole block - a recording never depends on the derivation's version, as `EVT_SYSREC` never depends on the generator's).

Quick Skirmish uses `derive(class, 0)`, which equals the preset
(`rrship --selfcheck` asserts it).

### 4.3 The hold and the item table

**The lattice** is 8 columns x 4 rows (32 cells, index `row x 8 + col`).
A class's **cell mask** (dd) marks its usable cells, laid over its outline.
Masked cells are never filled, and a later hold upgrade sets more bits
without moving the format.

**`run_hold`** is 64 bytes: 32 x (db item, db aux).

- **Positional**: an ejected cell stays a gap where it was.
- **One unit per cell, no stacks** (Q5). `aux` is reserved 0, so a later stack count moves no format.
- **`hold_put(item)`** fills the first usable empty cell in index order (for salvage and trade later).
- The **hold mass** is the sum of the cells' item masses.

**The ITEM table** (`rrship.ITEMS`, 12 bytes an item: name 8, db mass t,
db flags, dw base value; id 0 empty). The first eight are proposed:

| id | name | mass | value | flags |
|---|---|---|---|---|
| 1 | SCRAP | 2 | 20 | |
| 2 | PARTS | 2 | 60 | |
| 3 | ORE | 4 | 30 | |
| 4 | FOOD | 2 | 25 | |
| 5 | MEDICINE | 1 | 120 | |
| 6 | MACHINES | 3 | 90 | |
| 7 | LUXURIES | 1 | 200 | |
| 8 | EFFECTS | 1 | 0 | `ITF_KEEP` (the background's; eject asks twice) |

Flags: `ITF_MISSION` 1, `ITF_KEEP` 2, `ITF_CONTRA` 4 (reserved). The ids are
stable; Phase 4b appends. SCRAP and PARTS are SPEC 12.10.4's salvage
classes. The stub background starts with 2 FOOD and 1 EFFECTS, so the
first inventory is not empty.

**The outline** (`rrship.py outline`): per class, at most 48 segments in a
64 x 32 lattice, from the model's plan view (convex silhouette, then the
mask's cells proved inside it). It is drawn scaled to each adapter's grid
area. The concept art may replace the segments; the contract is the format.

### 4.4 Credits and the RUN block (amends SPEC 18.17)

The saved part `[0, run_nodes)` grows from 138 to 228 bytes. Everything
after it moves up 90 bytes. The block is 1,780 bytes (was 1,690), ending at
STATE 7,220, under `RRST_PRIV` 9,216.

| at | bytes | field |
|---|---|---|
| 0 .. 25 | | as today (magic, GALVER, GENVER, gseed, node, from, flags, clock, kills, jumps, visited, `run_gal`) |
| 26 | 32 | `run_ship` (was 16): SET, CLASS (0-5), HULL, SHIELD, ENERGY, AMMO x2, FLARES, **ROUTE**, 20 reserved (Phase 4b's modules) |
| 58 | 4 | **`run_credits`** (dd, shown to 9,999,999) |
| 62 | 1, 1 | **`run_bg`** (background id), **`run_intro`** (0 done, 1 tutorial due, 2 story due) |
| 64 | 64 | **`run_hold`** (4.3) |
| 128 | 4 | **`run_perks`** (reserved, 0) |
| 132 | 64, 32 | `run_loot`, `run_hooks` (as today) |
| 228 | ... | `run_nodes`, `run_names`, `run_lane`, `run_stage`, `run_work` (moved) |

`RRST_DSTAT` (44 bytes, 4.2) sits in the unsaved scratch after `run_work`.
`run_credits` and `run_hold` are written by STN and SHL only. NAV's tick
does not touch them.

### 4.5 The save file v3: nine slots (replaces SPEC 18.22's file)

**`SYSTEM\APPDATA\REGULUS.SAV`**, exactly 4,608 bytes: nine **slot
records** of 512 bytes, slot n at `(n - 1) x 512`. There is no file head:
every record fences itself. `REGULUS.RUN` is no longer read or written
(nothing is shipped; no legacy reader). An all-zero record is an EMPTY slot.

| at | bytes | field |
|---|---|---|
| 0 | 4 | `'RRSL'` |
| 4 | 1 | version **3** |
| 5 | 1 | the slot, 1-9; must equal its position |
| 6 | 1 | state: 1 LIVE, 2 KILLED, 3 WON, **4 FRESH** (a pilot with no run yet), **5 ABANDONED** |
| 7 | 1 | flags (reserved) |
| 8 | 2 | 512 |
| 10 | 8 | the node's name (the box's line) |
| 18 | 14 | reserved |
| 32 | 64 | **META** (below) |
| 96 | 228 | the RUN block's saved part (4.4) |
| 324 | 186 | reserved (growth) |
| 510 | 2 | checksum over the 255 words before it (today's `rol` sum) |

**META, per slot (64 bytes)**:

- `pts`, the renamed merit, saturating;
- `runs`, `deaths`, `wins`, best `systems`, best `jumps`, `last`;
- `mflags` (bit 0: the tutorial seen);
- **`unlocked`** (db, a bit a class; bit 0 WREN always set);
- `last_class`, `last_bg`;
- **`perk_slots`** (0), **`perks_owned`** (dd), `bg_unlocked` (dw);
- **`store`** (16 bytes reserved for Phase 6's upgrades);
- `abandons`;
- 20 reserved.

The award is today's `meta_award` (SPEC 18.22), paid into the slot's META.

**The fence, per record**:

- today's checks (magic, version, size, the state, the checksum, the RUN part's GALVER, GENVER, node and ALIVE rules);
- the slot equal to its position;
- the class under 6 and set in `unlocked`, unless the debug flag the run began with is set (`RUNF_DEBUG` 8 in `run_flags`);
- `run_bg` under the background count;
- the routing under 3;
- every hold cell's item under the item count, and no item outside the class's mask.

A refused record is that slot's alone: `SLOT DAMAGED`, treated as empty and
written over by its next use.

**In memory**:

- The spine holds the whole file at `RR_RUN_OFF`, 4,608 + 2 bytes of its bss, replacing the 174-byte record. A host still finds it with no symbol map.
- The read stays ONE `od_read` in the entry proc, outside every bracket (predicted to stay near today's 0.4 s: one call, 10 sectors).
- The selected slot is `RRO_SLOT` and debug mode `RRO_DEBUG`, two bytes of the options record's spare (`RRO_NOPT` 8, 6 used).

**`RRSV_RUN`** keeps AL 0-2 on the SELECTED slot (SAVE, END, CONT) and adds:

- AL 3 `RRRQ_SEL` (DL the slot): selected, no write;
- AL 4 `RRRQ_DEL`: the slot zeroed and written;
- AL 5 `RRRQ_NEW`: ES:DI -> a FRESH record's META, the slot written FRESH, then as SAVE.

**The write** is ONE SECTOR at the slot's offset through **K7**, a new
`od_write_at` in `apps/os88data.inc` (SPEC.md 18.4.7's INSIDE arm at an
offset inside a file whose size does not change). The file's first creation
is a full `od_write` of 4,608 bytes. Without K7, every save is the
whole-file full write, about 1.2 s (measured for today's first save).
**kern_mega**'s real-mode bracket keeps `RRSV_DEFER`: the spine writes the
whole file at the exit.

### 4.6 Events (amends SPEC 17.14)

| id | name | bytes | written by | applied |
|---|---|---|---|---|
| 5 | `EVT_ROUTE` | 1: the routing | FLT's tick taking `RRSL_ROUTE` | `proute` before the next tick |
| 6 | `EVT_PSTAT` | 44: a STAT | FLT's tick taking `RRSL_PSTAT` | `pstat`, then the clamp (4.2) |
| 7 | `EVT_LAUNCH` | 0 | NAV's tick taking `RRSL_LAUNCH` | `rrnav.launch` (H-S23) |
| 8 | `EVT_POD` | reserved for H-S24 | | |

`rrsim play` and `rrnav.play_system` apply all three. SHL's demo player still
reads no event (its Skirmish recording has none). F9's file grows by at
most the events in the ring. The opening of the tutorial, the conversation,
the inventory and the station screen tick nothing and record nothing.

### 4.7 Keys, against SPEC 17.5's table and SHL's

| key | where | does | conflict found, and its answer |
|---|---|---|---|
| **1-9** | the front screen | select a slot | none: today the title takes no digits. 0-9 and A-F stay the SEED page's and SETUP's `SYS` row's, which are other pages. **The owner's "option 1 / option 2" cannot also be digits**: the two choices are Up/Down and Enter |
| **D** | the front screen | delete the slot, after Y | D is a hex digit on the seed page in debug mode, another page: none |
| **Y** | a confirmation line (delete, abandon, eject) | confirms; any other key cancels | **N is today's title key for NEW RUN**: the confirmation is modal, so N cancels there. C and N as title hotkeys are RETIRED (the menu replaces them) |
| Up, Down, Left, Right, Enter | the front screen | the two choices; Left/Right flips CONTINUE / NEW RUN on a live slot | Enter on the title is SETUP today and becomes "take the choice" |
| **P** | `FLIGHT`, `SYSTEM`, `JUMP`, `LANE` | routing (typed; SHL; `EVT_ROUTE`) | P (19h) is in no `rr_keys` entry and is no typed key anywhere: none |
| **I** | `SYSTEM`, a run, out of contact | the INVENTORY (typed; SCR asks for `HOLD`) | free. In `FLIGHT` (Skirmish) and in contact it says why not |
| **H** | `SYSTEM` out of contact (anywhere in debug mode) | the tutorial pages (SCR, `RRPS_HELP`) | free |
| arrows, Enter, **E**, Y | `HOLD` | cursor, mark, eject, confirm | E is ROLL (held) and Enter bit 14 (held), but `HOLD` ticks nothing, which is SPEC 17.5's rule for the arrows; and "a screen entered by a held key does not leave by its repeat" holds |
| I, Esc | `HOLD` | back | |
| Up, Down, Enter, Esc | `STATION` | the menu; Esc = LAUNCH | |
| F10 | `HOLD`, `STATION` | save on the way out (STN writes `RRSL_SAVE`, as SCR does in MAP and DOCK) | as SPEC 18.22 |
| R, 0-F | the seed page, debug mode only | roll, type | today's NEW RUN page rule moved |
| Shift+F10 | everywhere | the debugger; also turns debug mode on for the session | as today |

The letters flight still holds are Q, E, A, Z, X, F; the typed ones are N,
J, M, S, C, G, and now P, I, H. All are recorded here for the keyboard
rework.

### 4.8 Modes, slots and the link (amends SPEC 2, 15.1, 17.21)

| row | `RRMO_*` | TICK | FRAME | flags | song |
|---|---|---|---|---|---|
| 11 | `HOLD` | - | `M4.FRAME` | `SPKMUS`, `KEYS`, **`KEYM4`** | `system`, not restarted |
| 12 | `STATION` | - | `M4.FRAME` | `SPKMUS`, `KEYS`, `KEYM4` | `station` |

- **A new slot M4** (number 9, appended so no slot's number moves) holds **STN** (`RRM_STN` 10, already reserved), class `RRMC_KEEP`. Only rows 11 and 12 name it, so a Skirmish never loads it.
- **`RRMF_KEYM4`** (32) makes M4 the key queue's owner.
- **The link** gains `RRSL_ROUTE`, `RRSL_PSTAT`, `RRSL_LAUNCH` and `RRSL_HOLD`. The last is SCR's request from I, which is how STN knows HOLD from STATION on INIT. With these, `RRSL_SIZE` goes from 14 to 18.

### 4.9 The inventory screen's contract (the look is the concept art's)

**Geometry.** The right three quarters hold the outline and the grid. The
left quarter holds:

- in flight, the STATS AND STATE;
- docked, the MENU and then, below it, the credits.

The bottom line is the keys. The screen is drawn whole on entry (the cockpit
is not kept) and afterwards only what changes.

**The left quarter in flight** shows, as fields (order and abbreviation are
the art's):

- the class;
- HULL and SHIELD now/max;
- ENERGY now/max;
- ARMOUR %;
- PLANT and ROUTE;
- SPEED loaded/empty;
- TURN degrees a second;
- DRIVE seconds;
- MASS hull+cargo;
- HOLD used/cells;
- MISSILES, FLARES;
- CREDITS;
- the cursor cell's item name, mass and value.

**On 320-pixel screens the quarter is 10 glyph cells wide** (80 pixels).
The fields there are label-over-value or abbreviated. On Hercules it is 22
cells. *Flagged for the concept art.*

**A cell** is a box with its item's 8x8 glyph (a glyph an item: the ITEM
table's), and the cursor and a mark are each a distinct frame. A move
redraws two cells and the item lines. Eject redraws the cells and the
mass, speed and hold lines.

### 4.10 Debug mode

H-S11's definition is `rr_debug` (the spine's byte, read by SHL and SCR),
set by the first Shift+F10 of a session or by `RRO_DEBUG`. It is never
saved in a slot. A run begun in debug mode carries `RUNF_DEBUG`, so its
locked class passes the fence and a reader knows the run was not earned.

### 4.11 Text

Every new text goes into the TEXT part in its existing entry form (SPEC
17.12: at most 240 characters a paragraph):

- the tutorial's five pages;
- the backstory;
- the four stubs' lines;
- the background's blurb;
- the six classes' one-line intents.

That is about 1.8KB predicted. **The TEXT part is 4,455 bytes of MODELS'
6,144** (measured, `rrtext.bin`), so it does not fit. H0 re-pins MODELS'
layout: the TEXT region to 8,192, the console form's save-under moved up
inside the 4,126 idle bytes below `RRP_OFF`. The words are placeholders
marked as such. The backstory and the background are the owner's to write.

---

## 5. Modules, memory and cost

### 5.1 Who owns what

| piece | module | why |
|---|---|---|
| the front screen, slots, D, the two choices | **SHL** (M1) | it is the title; it already owns the RUN row and the save's meaning |
| NEW RUN's pages (store stub, ship select, background, perks, seed) | **SHL** | shell screens round the view, with a ship turning; SETUP's bars are SHL's already |
| the save file, slot read and write, the fence | **the spine** | every kernel call is the spine's; it keeps bytes, SHL decides meaning |
| the stat rule, armour, power, routing, events 5-7 applied | **FLT** (W1) | the tick |
| the drive's spool, the launch | **NAV** (M2) | its tick |
| the routing field | **VID** x3 builds, `rrpanel.py` | the cockpit |
| I, H, the tutorial and backstory viewfinder, `run_intro`'s first two steps | **SCR** (M3) | the viewfinder and SYSTEM's typed keys are its own |
| the INVENTORY and the STATION screen, eject, the derivation in flight | **STN** (new, M4) | a full-screen, no-tick screen like the maps, which Phase 4b's market and outfitting will extend; neither SCR's nor SHL's slot needs to swap for it |
| the derivation | `rrderive.inc` in SHL and STN | shared as SOURCE (SPEC 3) |

**What must not be resident or loaded where it is not used.** STN is KEEP
and named only by `HOLD` and `STATION`, so a Skirmish and a flight that
never presses I pay only the cache row it lives in. Nothing new is PIN. R3D
does not grow (3.4). The tutorial text rides in the TEXT part read at the
door, not in a module.

### 5.2 Sizes (predicted, against today's build)

| | today (measured, `rrlayout.inc`) | this phase |
|---|---|---|
| SHL (M1) | 18,663 | about 23,000 (+4.4KB: slots and box 0.8, menu and confirmations 0.4, the five pages 2.4, six classes' bars 0.2, the derivation 0.3, save ops 0.3) |
| STN (M4, new) | - | about 9,000 (image 7.5KB + bss 1.5KB), slot about 9KB, the cache +9KB |
| SCR (M3) | 17,716 | about 18,500 (+0.8KB: I, H, two situations, `run_intro`) |
| NAV (M2) | 21,484 | about 21,700 (drive, launch, `EVT_LAUNCH`) |
| FLT (W1) | 18,111 | about 18,400 (power, armour, events 5-6) |
| VID / VIDC / VP | 14,277 / 11,183 / 13,018 | about +60 each |
| the spine | 9,842 image + bss | about 14,800 (+4.4KB of bss for the file image, +300 of code) |
| STATE | RUN 1,690 | RUN 1,780 + `RRST_DSTAT` 44 |
| SCENE | 1,550 | +5 (RRSX, the link) |
| MODELS | TEXT 4,455 of 6,144 | TEXT about 6,300 of 8,192 (re-pinned) |
| PROPS | 8,162 | + the WREN (about 600) |
| **launch claim + spine** | **253KB of 454** (measured, SPEC 2) | **about 275KB of 454** |

No segment comes near the 40KB WATCH line. The largest occupant remains
R3DK at 37,507, unchanged.

### 5.3 Disk and files

`REGULUS.O88` grows by about 9KB packed (STN, the text, the WREN), predicted
at 193 to 196 of the 360KB disk's 354 clusters (184 today, measured).
`REGULUS.SAV` is 4,608 bytes (9 sectors), replacing `REGULUS.RUN`'s one.

### 5.4 Screen costs on the 8088 (predicted)

The unit is a text cell at about 900 us (CLAUDE.md, a real 5150). The
module writers are direct to the card and probably cheaper, so these are
ceilings.

| operation | predicted | budget |
|---|---|---|
| a slot change: the box (4 lines x 16 cells) and the RUN line (20 cells) | about 76 ms | 2 frames at 15 fps is 133 ms |
| the delete or abandon confirmation line (36 cells) | about 32 ms | - |
| a NEW RUN page entered whole: the clear round the view (16KB on CGA, 30KB on Hercules, SPEC 15.6) and about 10 lines of 30 cells | 0.3 s CGA/VGA, 0.5 s Hercules | a pause screen: 0.6 s |
| ship select, Left/Right: the name, the intent and 8 bars (about 150 cells) and a prop's guest-slot load (60-75k cycles, about 15 ms, measured for props) | about 150 ms | 200 ms |
| the INVENTORY opened: the clear (16 / 31KB), the outline (48 segments at about 1.5 ms), 32 cells (about 2.5 ms each) and the left quarter (about 140 cells) and the key line | about 0.35 s CGA, 0.4 s VGA, 0.65 s Hercules (the galaxy map measured 452 / 468 / 885 ms) | 0.5 s CGA and VGA, 0.9 s Hercules |
| a cursor move: two cells and three item lines | about 32 ms | 50 ms, and no flash (`m.flicker` settled, PERFORMANCE Part 3.1) |
| an eject: the cells, four left-quarter lines, the confirmation line | about 70 ms | 133 ms |
| the routing field (3 cells, VID's round robin) | about 3 ms | - |
| the per-slot save (one sector, K7) | about 0.33-0.46 s (today's in-place save, measured) | - |

### 5.5 The tick's cost (predicted)

The power rule replaces two adds a phase-2 tick with a multiply by 1, 2 or 3
(a shift and an add), a spill test and an accumulator: about +60 cycles for
the player and +60 for the enemy, on phase 2 only. Armour is one MUL (about
130 cycles) on a hull hit only. The drive's spool is one shift and one add at
the spool's start. The worst tick is already the owed ~20.4k (SPEC 12.5.3);
this adds about 120 to phase 2, which is not the worst phase (SPEC 12.10.1).
The figure is to be measured in H2 with `rrbench`'s worst tick.

### 5.6 Kernel and SDK

**K7**, `od_write_at` in `apps/os88data.inc`: an offset write inside an
existing file of unchanged size, the INSIDE arm, refused past the end. Five
other packages use this include, so K7 adds an entry and changes no
existing one. It needs no kernel change if `OSAPI_FILE_WRITE_AT` takes an
offset (SPEC.md 18.4.7, to be confirmed in H0). Without it, see 4.5's
fallback. Nothing else is asked of the kernel. kern_mega: the read is at
entry, and a real-mode bracket's writes are deferred to the exit (the whole
file).

---

## 6. Waves

The project's pattern holds (REGULUS-PLAN 10.1, CLAUDE.md *Building an app
or game in waves*): one branch, one draft PR, a wave pushed at a time, the
diary kept. A wave verifies on the host with the references and with ONE
boot to look, names its rows and writes none. The trailing test agent
writes them. The soak union and `test-full` run once, at H7.

| wave | delivers | stories | verification | can start | agent |
|---|---|---|---|---|---|
| **H0 contracts** | SPEC 19 and its amends; `rrship.py` (classes, items, derive, hold, slot record, save file, `new_run`, outlines and masks, `--selfcheck`); `rrsim.py` STAT, power, armour, events 5-7, `RR_SIMVER` 22, recordings regenerated; `rrnav.py` drive and `launch`; `rrgal.py` RUN layout and save calling `rrship`; MODELS' layout re-pinned; K7 specified; `t_regulus_ship` | - | `rrship`, `rrsim`, `rrnav`, `rrgal --selfcheck`; `checkdocs` | **now** (documents and host only) | Fable |
| **H1 the slots** (small, visible) | the spine: `REGULUS.SAV`, the per-slot fence, `RRSV_RUN` 3-5, K7, the file image; SHL's title: the slot box, 1-9, D and Y, the two choices, `RRO_SLOT`; NEW RUN still goes to today's seed page; CONTINUE per slot | H-S1 to H-S5 | `regulus-save-exact` widened (unicorn); `regulus-slots` by keys on CGA, Hercules and VGA, the file read back; the slot change measured | after H0 | Fable (the spine, K7), Opus (SHL) |
| **H2 six ships in the simulation** | FLT (STAT, power, routing, armour, events 5-6); NAV (drive); VID x3 and `rrpanel.py` (`TS_ROUTE`); SHL's two small edits on top of H1: P in `sh_keys`, SETUP's YOU row over six classes with ARMOUR, PLANT and HOLD bars | H-S12 to H-S15 | `regulusexact` lockstep per class with routing changes; `regulus-route` (F9 replayed); `regulusflight`, `regulus-nav-*` (exist); one boot per adapter flying each class in Quick Skirmish; the worst tick re-measured | after H0; **parallel with H1** (only SHL's two edits wait for H1) | Opus |
| **H-art** | `wren.rrm` and its proofs; the six outlines and masks; the TEXT entries (placeholders) | H-S25 | `rrmodel`, `rrprops`, `rrship --selfcheck`, `rrtext --selfcheck` | **now, parallel to all** | Opus or the owner's art pass |
| **H3 the new-run flow** | SHL: the store, ship select with locks, background, perks and seed pages, debug mode; `rrderive.inc`; the RUN block's new fields written; the NEW RUN save (FRESH -> LIVE); CONTINUE applies class, routing and `RRST_DSTAT`; FLT's `fl_setup` copies `RRST_DSTAT` | H-S6 to H-S11, H-S16 (the setup half), H-S17 | `regulus-newrun` (new): every page by keys, the slot's bytes equal `rrship.new_run`; `regulus-run-new`, `regulus-run-save`, `regulus-gen-setup` (exist) re-pathed; the pages' open times | after H1 and H2 | Opus |
| **H4 STN: the hold and the station** | the new module (slot M4, KEEP), the spine's slot, `RRMF_KEYM4` and rows 11-12 (Fable), SCR's I, NAV's launch from the link, the eject's `EVT_PSTAT`, the station form replacing SCR's station dock | H-S16 (the eject half), H-S18 to H-S20, H-S23 (the launch) | `regulus-hold-exact` (new: STN's view, derive and hold against `rrship` under unicorn); `regulus-hold` (new: I, move, mark, eject, F9 replayed; docked, the menu, LAUNCH); the opening and a cursor move measured with `m.flicker` and `m.pace` | STN's file **after H0, parallel with H3** against a poked RUN block; the spine's part and the joining after H1 and H3 | Fable (spine, rows), Opus (STN) |
| **H5 the arrival** | SCR: `RRPS_HELP`, H, `RRPS_STORY`, `run_intro`'s sequence (SCR then STN); NEW RUN and CONTINUE start docked | H-S21, H-S22, H-S23 (the docked start) | `regulus-intro` (new): a fresh slot's tutorial, then the story, then the station; a second run without the tutorial; H; CONTINUE docked; launch and F9 replayed | after H3 and H4 | Opus |
| **H6 the pod** *(only if the owner answers Q7 "a pod")* | `EVT_POD`, the `TK_POD` thing and its loot record, its MARK | H-S24 | `rrsim` play; `regulus-hold` | after H4 | Opus |
| **H7 the pass** | the regulus soak union, `test-full`, kern_mega (`regulusmega`: a slot saved in a real-mode bracket), every screen's cost against 5.4's budgets on the three adapters, the owner's look | every story's last box | the rows below, once | last | Opus harness, Fable decisions |

**In parallel, without touching the same files:**

- H0 alone at first;
- then H1 (`regulus.asm`, `os88data.inc`, `rrshl.asm`'s title), H2 (`rrflt.asm`, `rrnav.asm`, `rrvid.asm`, `rrvp.asm`, `rrpanel.py`) and H-art (models, art, text sources);
- then H3 (`rrshl.asm`) beside H4's new `rrstn.asm`.

H2's two SHL edits are made on top of H1. H4's spine edits come after
H1's. **The first wave a person sees is H1**: the front screen with nine
slots, small and playable alone.

### 6.1 Rows named for the trailing test agent

| row | tier | asserts |
|---|---|---|
| `t_regulus_ship` (new) | soak, as every regulus row | `rrship.py --selfcheck`: derive(class, 0) = the preset, the masks inside the outlines, the slot fence over bit flips, `new_run` bytes |
| `regulus-slots` (new) | soak | 1-9, the box per state, create on NEW RUN, D and Y, the file's sectors, a damaged slot alone refused |
| `regulus-newrun` (new) | soak | the five pages, locks, debug mode, the seed, the slot's RUN bytes |
| `regulus-route` (new) | soak | P three times in a fight, the HUD field, F9 replayed by `rrsim play` |
| `regulus-hold-exact` (new) | soak | STN's view, derive and hold equal `rrship` under unicorn |
| `regulus-hold` (new) | soak | the inventory by keys, eject and `EVT_PSTAT` replayed, the station menu, LAUNCH |
| `regulus-intro` (new) | soak | the tutorial once a slot, H, the story once a run, docked start, launch replayed |
| `regulus-save-exact`, `regulus-run-save`, `regulus-run-new`, `regulus-gen-setup`, `regulusexact`, `regulusflight`, `regulusnavkeys`, `t_regulus_sim`, `regulusmega` (exist) | soak | re-pathed for the menu, the slot file, `RR_SIMVER` 22 and the six classes |

---

## 7. Open questions for the owner, each with a recommendation

- **Q1 Rename merit.** Not military. Candidates: **LEGACY**, RENOWN,
  STANDING, MARKS. **Recommend LEGACY** ("what your past pilots left
  you"). The field is `pts` in the file, so the name is text only.
- **Q2 The six class names.** Working names: WREN, KITE, HALBERD,
  MASTIFF, DROVER, CARAVEL (birds and old trades rather than ranks).
  **Recommend keeping them** unless the backgrounds suggest another family.
- **Q3 Does armour reduce shield damage?** **Recommend no**: hull only,
  after the shields (3.3.1). Shields and armour then stay two decisions.
- **Q4 Is routing a recorded input?** It must be recorded, because it
  changes the simulation. The question is how. **Recommend `EVT_ROUTE`** (a
  typed P turned into an event), keeping input bit 15 free for the keyboard
  rework. The alternative is bit 15 as a held key read on its edge.
- **Q5 One item per cell, or stacks?** **Recommend one unit per cell** for
  this phase: the grid shows the hold filling. `aux` is reserved so stacks
  can come later without moving the format. Multi-cell items: not now.
- **Q6 The inventory in combat?** **Recommend out of contact only**, as
  the maps are. Opening it pauses the game, and dumping cargo mid-fight to
  outrun something is a later, deliberate feature.
- **Q7 What does eject leave behind?** (a) **Gone** (H-S19 as written), or
  (b) **a pod** in the area (H-S24: a `TK_POD` thing holding a loot record,
  drawn as a mark until the canister and towing come). (b) obeys the
  one-big-item rule, since a pod is a small thing in the things table, not
  a POI, and takes a thing slot (two an area). **Recommend (a) now and (b)
  with towing**, so the pod arrives when it can be picked up again.
- **Q8 When is a slot created?** "If no save exists, one gets created."
  **Recommend at the slot's first NEW RUN** (no disk write while browsing).
  The alternative is writing a FRESH record the moment an empty slot is
  selected (a 1.2 s first write on the title).
- **Q9 Do slots share META?** **Recommend no: a slot is a pilot**, with
  its own META, unlocks and tutorial flag. That is what "your very first
  run of a slot" implies. A shared META would make slots only run slots.
- **Q10 NEW RUN over a live run.** **Recommend it asks to ABANDON**, and an
  abandoned run pays its award as a death. There is no exploit: a death
  pays the same.
- **Q11 May Quick Skirmish use locked ships?** **Recommend yes**: it pays
  nothing and lets a pilot try a class before saving for it. The
  alternative is only the selected slot's unlocked classes.
- **Q12 SETUP's KESTREL and `SYS <seed>`.** These are developer paths.
  **Recommend debug mode only**, Quick Skirmish then being a fight in an
  area.
- **Q13 What is "debug mode"?** **Recommend: on once Shift+F10 has opened
  the debugger in the session, or by `RRO_DEBUG`** (a test sets it by
  mailbox), shown as `DEBUG` on the title. A launch argument is the
  alternative, but the desktop gives a package none today.
- **Q14 Credits at death.** **Recommend they are lost with the run** in
  this phase. A share converted to LEGACY is a Phase 6 lever.
- **Q15 Starter credits by background or by class?** **Recommend by
  background** (500 for the one stub). The class is already the trade-off.
- **Q16 What turns on the title?** Today the three ships take turns.
  **Recommend the selected slot's unlocked classes in turn**; an empty
  slot shows the WREN.
- **Q17 More ship types** (the owner asked for suggestions; each a
  playstyle, none in this phase):
  - **LANTERN, a sensor scout**: scans two lanes out on the galaxy map, sees an interception's zone before the jump, weak guns, a small hold.
  - **QUIVER, a missile boat**: eight missile rounds, a fast lock, a light gun, thin shields; it wins at range or not at all.
  - **BULWARK, a blockade breaker**: very high shields and plant with SHIELDS routing doubled, slow guns, made to push through a gate under fire.
  - **TENDER, a salvage tug**: the best tow rating, salvage yields more, a medium hold, a slow, heavy, unarmed-looking hull.
  - **SHADE, a smuggler**: a small hold with hidden cells a scan does not see, a quick drive, average guns.
  - **PROSPECTOR, a mining cutter**: a mining beam that breaks belt rocks into ORE, a large hold for its size, poor in a fight.

---

## 8. Decided by the owner (2026-12-07, the direction above)

| decided | where it lands |
|---|---|
| save slots 1-9 on the front screen, shown off to the side; created if none; D deletes with a confirmation | H-S1 to H-S3; 4.5 |
| the front screen offers RUN (continue / new) and QUICK SKIRMISH | H-S4 |
| NEW RUN: the meta store (not this phase), ship type (this phase), background, perks; then the seed shown; seed entry is debug-only | H-S6 to H-S11 |
| first run of a slot: tutorial pages in the viewscreen; H reopens them | H-S21 |
| then (every new run) the backstory conversation at a station, then the station with starter credits | H-S22, H-S23, H-S17 |
| a hold, an inventory screen on I: a grid over the class's ship, select and eject, the right three quarters, the left quarter for ship stats and state, or a station menu | H-S18 to H-S20; 4.3, 4.9 |
| credits in a bank, shown on the inventory screen | H-S17; 4.4 |
| six flyable ships, one unlocked at the start, the rest by the meta currency; each a different playstyle; the starter deliberately weaker | section 3 |
| armour is a new stat; the power plant drives energy for shields and energy weapons with three-way routing | 3.3.1, 3.3.2 |
| the merit may be renamed | Q1 |

Answers to section 7 go here when they come, each with the constant or the
SPEC line it moved.

---

## 9. What this changes in the overall plan

- Phase 4 becomes **4a (this plan: ships, the hold, credits, slots, the
  new-run flow, the station screen as a stub)** and **4b (stations proper:
  the market, prices, outfitting purchases, factions)**. `RRM_STN`, reserved
  for Phase 4, is built here in slot M4 and extended by 4b.
- *Owed* loses "the dock's launch" (H-S23). "Salvage, loot records, the cargo
  pod and towing" gains the hold that receives them, but stays owed.
- META becomes per slot. The "two kinds of state" of REGULUS-PLAN 9 stand,
  in one file of nine pilots rather than one.
- The phase table's Phase 6 row gains what is reserved for it here: META's
  `unlocked`, `perk_slots`, `perks_owned`, `store`, and the class unlock
  costs.

