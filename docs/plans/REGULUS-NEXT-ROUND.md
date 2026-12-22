# Regulus Run: the next development round (after the first release)

**Compiled 2026-12-18, at the wrap-up of the plan documents before Regulus
Run's FIRST RELEASE** (the owner: *"Lets wrap up the plan docs, complete
them, and then head for a first release."*). This is the ONE list of what
is deliberately left for the next round. Every line names its source; the
source documents moved to [completed/](completed/) on the same day with a
note pointing here, so a line here is the live copy and the plan behind it
is the record of how it got that far. [../REGULUS-SPEC.md](../REGULUS-SPEC.md)
is the contract for everything already built.

What is still owed for the release itself (the budget check, the final
pass, the installer and inventory) is NOT here: it is
[REGULUS-OUTSTANDING.md](REGULUS-OUTSTANDING.md), which stays in
`docs/plans/` until the release is cut.

**Decisions already made for the first release** (the owner, 2026-12-18):
the freeze (docs/FIELD-NOTES.md entry 75) ships OPEN with the watchdog OFF
(`RRWATCH ?= 0`); the candidate music is held for later; the debug END
skirmish stays on its flag (`RRDBG_ENDSKIRM`, `make regulusendskirm`) for
balancing before the second release; balance is *"not perfect but
workable"*.

**Two live documents stay beside this one in `docs/plans/`:**
[REGULUS-GATE-PLAN.md](REGULUS-GATE-PLAN.md) (the lane gate's passage,
PROPOSED, nothing built - its options are the next round's to pick from)
and [REGULUS-PERF-PLAN.md](REGULUS-PERF-PLAN.md) (the combat frame-rate
plan, which another session was still building on 2026-12-18 - its
section 6 holds the owner's open decisions and section 7 what is built).
The whole-game plan [REGULUS-PLAN.md](REGULUS-PLAN.md) also stays, as the
design record.

## 1. Bugs

- [ ] **The freeze** (docs/FIELD-NOTES.md entry 75; REGULUS-SPEC 19.10.9,
      19.10.10, 19.10.10.1): a hard freeze on I (the inventory) after a
      pick-up or a purchase, the AdLib holding one note; not reproduced in
      emulation. Shipped open.
      2026-12-22: a divide overflow gives this exact picture on the
      owner's ROM, and INT 0 is now guarded (19.10.11) - no divide was
      ever seen to fault, so this stays open.
- [ ] **Turn the watchdog back ON** for the round (`RRWATCH=1`, the
      Makefile's default set back; REGULUS-SPEC 19.10.10 - 384 bytes of
      package, the spine 16,793 -> 16,364 without it,
      [completed/REGULUS-DISK-PLAN.md](completed/REGULUS-DISK-PLAN.md)'s
      release pass), and off again for the next release unless the freeze
      is found.
- [ ] REGULUS-SPEC 23.18.6 (*"a met pilot is not playable"*) reads as
      open, but `rrship.BACKGROUNDS` now carries all six cards (VANCE to
      ISKRA) - check the meeting's unlock in play and correct the section.
      (Found by this wrap-up, not verified on the glass.)
- [ ] Housekeeping carried from REGULUS-PLAN's *Owed* list (2026-12-08,
      not re-checked since): `rrsongguest.py modes`' stale expectations
      (SPEC 14.6); R3D against `rrrender` on one respawned dust particle
      on Hercules (SPEC 11.3.5); `rrship.box_lines` no longer describing
      the guest's card (SPEC 15.9.1).

## 2. Balance

The END skirmish (`make regulusendskirm`) is the instrument for the END
tier; `tools/rrecon.py`, `rrsim.py ttk` and the playbot
(docs/REGULUS-PLAYBOT.md) are the host's.

- [ ] **Fuel scarcity** - the path player still buys every unit it lacks
      at the base price (`jf_grant`, `sf_grant`); R4.4's findings
      (completed/REGULUS-CREDITS-PLAN.md, ROUND 3 *next* and R4 *next*).
- [ ] **Trade and encounters toward the target split**: TRADE toward 15%
      (WANTS within a road's reach, a gentler bid fall - A.3; the WREN's
      trade share 8%, R4.5) and ENCOUNTERS toward 20% with their losses
      cut (parley prices, rearm), then the ladder or `PAY_R` re-priced by
      the measured gain - and the owner's call on `PAY_R` 20 against 24
      (C2) (completed/REGULUS-CREDITS-PLAN.md).
- [ ] **The ATLAS trade run** (~60% trade): a hauling policy, not a road
      (completed/REGULUS-CREDITS-PLAN.md).
- [ ] A BUYING path player (outfits along the way in `END_ORDER`) to price
      the upgrades' own payback; the END MISSION and REGULUS itself priced
      (both left out of every column so far) (completed/REGULUS-CREDITS-PLAN.md).
- [ ] **END tier balance with the END skirmish** - the END fights after
      steps 1-3 (REGULUS-SPEC 26.18), and `ttk --check` where a band still
      misses `TTK_TARGET` (MID's 90th and LATE at A2; re-measure under the
      PERSON pilot, 26.17) (completed/REGULUS-END-FIGHTS-PLAN.md,
      completed/REGULUS-ECONOMY-PLAN.md A2).
- [ ] The economy's final rebalance across waves A, B and C, and its
      knobs: `DOCK_ODDS`, `FINE_PCT`, `SCAN_REP`, `SCAN_STAND`, the `BR_*`
      table, `PRH_VALUE` against `SMUGGLE_TARGET` and `BR_EV`,
      `SURF_STOCK`, `SKIM_U` / `SKIM_PASSES` (TRADE_TARGET and
      SMUGGLE_TARGET measured, not met: SPEC 28.13)
      (completed/REGULUS-ECONOMY-PLAN.md).
- [ ] The encounters' amounts (placeholders by design, SPEC 23.17) against
      play (completed/REGULUS-ENCOUNTERS-PLAN.md, wave E6).

## 3. Features

- [ ] **Turrets for the heavies** - END-FIGHTS step 4 (c): only a turret
      shoots what stays behind a heavy (SPEC 26.18.1); today only the
      PICKET's WARDEN from tier 4 (completed/REGULUS-END-FIGHTS-PLAN.md).
- [ ] **The lane gate's passage** - pick among the options of
      [REGULUS-GATE-PLAN.md](REGULUS-GATE-PLAN.md) (recommended: option 2,
      approach lights, LANE LOCK and the gate flat on the line).
- [ ] **The title's demo from a generated system** - G-S5's guest half: the
      attract demo still replays a recorded Skirmish fight (SPEC 15.3)
      (completed/REGULUS-GALAXY-PLAN.md G-S5). The demo INSIDE the title's
      view stays a "maybe" (SPEC 15.9.4, the owner).
- [ ] **The memorial screen** - G-S12: META's award is a `CROWNS +n` line on
      RESULT; no memorial screen (SPEC 18.22, 19.15)
      (completed/REGULUS-GALAXY-PLAN.md G-S12).
- [ ] **Economy leftovers**: the encounter region's records packed a set
      at a time (~1.1KB, measured not built - completed/REGULUS-DISK-PLAN.md);
      the UPGRADE KIT as loot (12.7.5's "a looted kit installs for 10%";
      no kit item exists) and the deferred PERK UPGRADE
      (completed/REGULUS-PERKS-UPGRADES.md); a player LIVERY (Q62,
      completed/REGULUS-SHIPS-ART.md).
- [ ] **Weapons-plan leftovers** (completed/REGULUS-WEAPONS-PLAN.md section
      13): A4's KITS (as above); the 8 km scan's tiers either side of
      16,000 hu (SPEC 12.7.8, Q19 - specified, not confirmed built); a known
      destination's jump-fuel stock on the galaxy map. (Parts swapped, the
      passives' readers, ADRIFT, and the rares' looks - CORONA's burst,
      LODESTONE's round back a jump, `RR_SIMVER` 85 - are BUILT.)
- [ ] **Civil traffic**: the civil hulls have no traffic hook and the
      freighter, lancer and corvette props fly nowhere; the WASP's kill
      spawning two pickets (completed/REGULUS-FACTION-SHIPS.md,
      completed/REGULUS-PROPS.md).
- [ ] **A4 / A6 rests**: what was left of the arms waves before shops -
      the kits (above) and the rares' own looks beyond CORONA and LODESTONE
      (completed/REGULUS-WEAPONS-PLAN.md section 13).
- [ ] **Encounter engine leftovers**: the `ROUTE` hail intercept (E4 -
      moves `RR_SIMVER` and every recording, SPEC 23.4.1, 23.16.4); the
      talk op `branch` (34h, no talk wants it yet); a formless place (a
      gate, most generated belts and wrecks) shows no backdrop while a ship
      is held there (SPEC 23.16.5) (completed/REGULUS-ENCOUNTERS-PLAN.md).
- [ ] **Ships-plan polish** (completed/REGULUS-SHIPS-PLAN.md 6.3, not
      re-checked since 2026-12-07): the title's `DEBUG` corner (H-S11);
      the inventory's several-cell marking and item icons (H-S18); SHIP's
      call-outs; the dockmaster's art.
- [ ] Presentation items from REGULUS-PLAN's *Owed* list (2026-12-08):
      the galaxy map's KNOWN SYSTEMS column on Hercules and VGA's tier
      colours (SPEC 18.19); the spool's destination marker with the
      overlay off.
- [ ] **Performance**: the open decisions of
      [REGULUS-PERF-PLAN.md](REGULUS-PERF-PLAN.md) section 6; the N8
      design levers not pulled (SPEC 17.9.3, 17.9.4 -
      completed/REGULUS-NAV-PLAN.md 10.3); the other accepted costs in
      REGULUS-PLAN's *Owed* / Performance (the viewfinder's opening frame,
      the prop conversion frame, the worst tick).
- [ ] **Size options held in reserve** (each costs load time, so not taken
      for the release - completed/REGULUS-DISK-PLAN.md): face normals
      computed at load (~5.5KB, +3.2 s at the door), the low cockpit
      composer as a delta (1,939 bytes, +0.6 s), `RRCGAD=1` (1,520, +1.2 s
      at the CGA door), the window pictures in LZB (1.6KB, +0.8 s a read),
      the base's pieces ranked by match bytes (460 bytes).

## 4. Content

- [ ] **Encounters past what ships** - authoring beyond the current
      library, to the library's rule (SPEC 23.15.4) - the fifty
      standalone encounters (E6), the faction sets, the missions and the
      pilots' meetings are in the rolled pack (523 records at the release
      pass) (completed/REGULUS-ENCOUNTERS-PLAN.md, [completed/regulus-encounters/CATALOGUE.md](completed/regulus-encounters/CATALOGUE.md)).
      Headroom: the mission pool's ~28 free indices and `RRE_MSEG` toward
      65,536 (~21 more missions, completed/REGULUS-MSN-SPLIT-PLAN.md).
- [ ] **The talk text drafts**: 51 talk sources under `apps/regulus/art/`
      still say FIRST DRAFTS / drafts (the SIDE topic, the stories and
      sites, the pilots' meetings and END talks, many encounter sets) -
      the owner's or a writer's edit (docs/REGULUS-WRITERS-GUIDE.md).
- [ ] **The manual's full page** - a short page ships
      (`tools/guide/manuals/REGULUS_O88.md`, ~2KB, re-stamped 2026-12-18);
      the full page was owed (Q184, REGULUS-PLAN *Owed*).

## 5. Music

- [ ] **The candidates** in `apps/regulus/music/candidates/` and the
      owner's verdicts in its `PICKS.md` (2026-12-18): System 2 "Cold
      Reach" and System 4 "Far Shore" liked on AdLib; the station songs,
      one per faction, good (MERIDIAN a maybe); Standoff 2 "Countdown" ok
      (needs SND to read FLT's `AI_HOLD`); Combat 3 "Redline" and Contact 2
      "Hailing Frequencies" possibilities. Each pick is resident in SND's
      slot, so it is a RAM decision against the headroom.
- [ ] **The PC-speaker intro fixes**: Systems 2 and 4 hold the intro's
      notes too long (break the second speaker line into quarters or a
      moving line); Hailing Frequencies' speaker intro needs a rework
      (PICKS.md).

## 6. Release follow-ups

- [ ] **A run on the owner's 5150** (docs/FIELD-MACHINES.md) with the
      release: the start's read time is still MODELLED (~+1.3 s DERIVED for
      the mission region, completed/REGULUS-MSN-SPLIT-PLAN.md), the own
      SHIELD and HULL wells' fix owes the owner's look on real iron
      (REGULUS-OUTSTANDING.md), and no physical machine has run the game
      (REGULUS-PLAN *Owed*, *Never run on real hardware*).
- [ ] **kern_mega beyond VGA**: Phases 2 to 4a ran on Bochs (VGA) in both
      brackets; still owed - CGA, Hercules and EGA on 86Box's mr286,
      `regulus-lane` on kern_mega's disks, and a 286 with 640KB alone
      (SPEC 6.3; REGULUS-PLAN *Owed*; completed/REGULUS-NAV-PLAN.md 9.7,
      completed/REGULUS-GALAXY-PLAN.md G8).
- [ ] **The owner's triage of the open questions**:
      [completed/REGULUS-OPEN-QUESTIONS.md](completed/REGULUS-OPEN-QUESTIONS.md)
      (84 marked open at its last re-sync, 2026-12-08; many since built
      round or answered by later plans) - close, answer or carry each.
- [ ] Never exercised (REGULUS-PLAN *Owed*): the Setup wizard's install of
      Regulus and the release zip's copy; a miss on a machine whose disk is
      really out (K5's prompt); a whole 15-minute bracket played through.

## Dropped at the wrap-up, and why

- **Locked playback, `REGULUS.DBS` and `RRBENCH.TXT`, the frame dump**
  (combat plan 6.2, 6.3, 7): out of "finished" by the owner's own words
  (REGULUS-OUTSTANDING.md) - the debugger's mailbox commands and
  `rrbench.py` cover the benches.
- **The REC module and slot X2**: RETIRED already (Q69, `RR_ABI` 108).
- **The first-person mode, Tier B, moons as places, the joystick**: out of
  "finished" by the owner's words (REGULUS-OUTSTANDING.md).
- **The shared-RAM plan's remainders**: STN's `stn_stats` NOT taken (~376
  bytes against four host emulations of the derivation - REGULUS-SPEC
  3.2 records the decision); the crossing counter in SCR's emulation (the
  crossings are counted from the call sites, SPEC 17.21.1, which is
  enough); the comments restating the old rule 2 (rewritten or gone with
  their files) (completed/REGULUS-SHARED-RAM-PLAN.md).
- **"A choice's outcome that changes the run"** (nav plan): met by the
  encounters and missions (SPEC 23, 24) - the talks' ops move credits,
  cargo, standing and fuel.
- **The mission screen's concept B** (completed/REGULUS-MISSION-SCREEN-CONCEPT.md):
  the owner's rule is "B only if the page keeps gaining things to show"
  - not a work item until it does.
- **The plans' stale suite-row lists, K1, K3a's kernel bytes, the D1-D5
  names, diary pictures** (REGULUS-PLAN *Owed* / Housekeeping): records
  of how the work was reported, not work on the game.
