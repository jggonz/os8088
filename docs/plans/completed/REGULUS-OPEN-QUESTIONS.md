# Regulus Run: the open questions for the owner

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** The owner's TRIAGE of the entries still marked open (84 at the last re-sync, many since built round or answered by later plans) is carried to the next round as a release follow-up; this file is the record of what was asked and answered. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**HISTORICAL (marked 2026-12-18).** This list was last re-synced on
2026-12-08 (`RR_ABI` 111); many of its *Open now* entries have since been
built round, answered in later plans, or left as built while the owner
played (two full runs by 2026-12-18, balance judged workable). It is kept
as the record of what was asked and answered. **What is still owed before
the release is [REGULUS-OUTSTANDING.md](../REGULUS-OUTSTANDING.md)'s top
part**; a new question goes there, or to the live plan it belongs to.

**Re-synced 2026-12-08 at `7bd0f1d6f` (`RR_ABI` 111, `RR_SIMVER` 48,
REGULUS.SAV v8, `GENVER` 7, `GALVER` 3).** First compiled 2026-12-07 at
`9fba4e30b` (`RR_ABI` 81) for the owner's play test - *"Started testing
... please compile a list of questions you hit."* - and added to by every
wave since. **146 entries: 145 questions and one reminder (Q184). 57 are
ANSWERED, 4 DEFERRED or PARKED by the owner, 84 OPEN** (the list just
below, one line each; the entries further down carry the detail).

## Open now

**Decisions that are not balance**

- Q10 the ARC guns (WARDEN, SCEPTRE) hold their fire outside the arc - keep, or fire on the key and miss?
- Q13 a jammed slower runner that runs again restarts its jump countdown in full - keep?
- Q14 THISTLE has no sound or cue of its own - give it one?
- Q15 the utility lamps and notes are silent - should they sound?
- Q16 THISTLE and TUSK as utilities, not weapons (built so) - keep?
- Q18 the shared gauge's priority (the spool over heat and draw; MANTLE off the gauge) - keep?
- Q19 the scan's tiers either side of 8 km - specified, not built: confirm before it is.
- Q21 the rest of the first weapon list (the message was cut off after "a gatling").
- Q30 upgrading a stock mount makes it that weapon, with its own rack - keep?
- Q32 launching clears the utilities' cooldowns - keep?
- Q33 should a station hail you again after a launch?
- Q36 GLEANER kept out of the shops until salvage exists - salvage exists now: sell it?
- Q38 should having no credits beside a stocking station count as STRANDED?
- Q39 the interim guard (until F2): CLOSED by F2 (2026-12-09) - the guard is gone, every jump starts.
- Q40 the `!` after the jump pips at one lane of fuel or none - the right threshold?
- Q41 the SUB bar's LOW state is a reverse pattern, not a blink - keep?
- Q45 the full scan in a fight pauses it - keep it off inside escape range (2.5 km)?
- Q46 closing a small scan: built as Esc or the scan key (X since 19.12.1) - confirm.
- Q55 what turns on the title is the selected slot's class - keep, or the slot's unlocked classes in turn?
- Q56 T at the station replays the talk and is not on the menu - fine as a key only?
- Q57 H and F1 are refused outside a run (the title included) - acceptable?
- Q58 the tutorial's sixth page, STATIONS - keep?
- Q59 Esc in the arrival's tutorial goes on to the talk - should it skip both?
- Q60 the talk has no closing words of yours - wanted? (the dockmaster's portrait: built, SPEC 21.8.1)
- Q61 every topic text is a first draft - rewrite them yourself, or review ours?
- Q62 a player livery (KITE and CORSAIR wear the pirates' colours)?
- Q63 the demo inside the title's view - still wanted?
- Q68 any disk limit to hold for the space game alone (264 of the 360KB disk's 354 clusters today)?
- Q81 the test rule: which rounds run the soaks?
- Q82 locked playback, the debug script file and `RRBENCH.TXT` - still wanted, or drop?
- Q83 the memorial screen - fold it into the Crown Store's design?
- Q86 REFUEL's page steps (a lane, 5 units, F fills both, opens filled) - keep?
- Q108 faction 0's stations talk as SCALLYWAGS - a neutral voice, or no station without a faction?
- Q109 the pilot pick (by the interception's seed since `RR_SIMVER` 43) - fine, or by tier?
- Q130 the cockpit lost after a return door (fixed): was any kern_big run outside a test reaching it?
- Q131 rule 3 and FLT's `cs:` reads: amend "nothing through CS" to forbid only writes, or take the reads out?

*Performance accepted for now, each waiting on your word:* Q47 the
cockpit composer's time; Q48 the shared gauge's lag on two-page adapters;
Q49 STN's unrolled text loops; Q50 the inventory's open over budget; Q51
the front screen's open; Q52 VGA's title open's transient pixels; Q53 the
New Run pages' opens over 0.8 s on Hercules and VGA; Q64 a near pod on
CGA; Q71 the N8 frame levers (interlace pulled; the rest); Q72 the gate
fly-through; Q73 the eye-line turn; Q74 the worst tick; Q75 the Skirmish
with a backdrop; Q76 the viewfinder's first frame; Q77 a prop's conversion
frame; Q78 the debris field near.

**Balance (to be done with the economy pass)**

- Q9 STARLING's ammunition (a rack of 8, a reserve of 16).
- Q11 CRESSET's shield split rounds to nothing.
- Q12 PALL's EMP (7 s, 100 energy).
- Q17 the aim cap (FOCUS +8, SQUIRE +12, +20 stacked).
- Q20 a power spill to the guns while the shield is full.
- Q22 the enemies' fits by tier.
- Q23 MANTLE on the enemy's heavy hulls.
- Q24 a kill's weapon drop odds.
- Q25 an enemy VIGIL rarely overheats.
- Q27 the promotion tiers (cutter, picket, frigate).
- Q28 a parley's wait (`PARLEY_T`, about 20 s); the demand by tier is already deferred here.
- Q29 the station price and odds table (`rrship.STN_NUM`).
- Q35 starter credits by background or by class.
- Q37 repair prices.
- Q42 a lane costs 10 jump fuel.
- Q43 the tanks by class.
- Q44 F2's numbers - BUILT (2026-12-09) as the weapons plan 12.2 set them; still the owner's to tune.
- Q67 the breach thresholds (2/3 and 1/3).
- Q84 jump fuel's stock amounts.
- Q87 salvage's first numbers.
- Q88 the recycling yard's rate and frequency.
- Q102 a wreck's pod, 1 in 4.
- Q103 a wreck's and a belt's yield (and the bonus on mining).
- Q105 ROCK's name, icon and price.
- Q110 how often each faction parleys (every faction does since `RR_ABI` 101).

**Deferred or parked by the owner**: Q1 the Crown Store's stock and the
perks (after missions and encounters); Q4 how often a WREN is stranded
(until missions, salvage and encounters have outcomes); Q8 the
first-person mode's memory (the space game first - the mode may not exist
at all, and is unlikely to fit); Q150 a mode 13h build for MCGA.

**Owed work (not questions)**

- The full manual page (Q184) and the Install manual's entry (Q121), nearer the release.
- kern_mega on CGA, Hercules and EGA - 86Box's mr286 (Bochs is a VGA and a 386) - and a 286 with 640KB alone (Q80).
- The Setup wizard's install of the game and the release zip's entry: built (Q121), never exercised.
- Nothing has run on real hardware: no 5150, no EGA, no 286 (Q79: when, and whose time).

---

## About this list

**How to read an entry.** Each is numbered once (Q1 to Q184, with gaps
where a wave reserved a block) and says what the game does TODAY (the
default if nothing is decided), the manager's recommendation where one was
made, and where it is written (`SPEC n` is REGULUS-SPEC section n; `SHIPS
Qn`, `WEAPONS Q-xn` the plans' own numbers). An answer is a bullet under
its question: **ANSWERED** with the date and the owner's words where they
were written down, then **AND BUILT** or **NO CHANGE**. "Built as
proposed" means the game already does the recommended thing and the
question is only whether to keep it. Every balance number is the host's
BOT (it does not aim like a person) or invented for the play test.

**Where they came from**: the plans' own question lists
([REGULUS-SHIPS-PLAN.md](REGULUS-SHIPS-PLAN.md) 7,
[REGULUS-WEAPONS-PLAN.md](REGULUS-WEAPONS-PLAN.md) 11.8 and 12.8,
[REGULUS-PLAN.md](../REGULUS-PLAN.md)'s *Owed*), the disk and RAM study's
questions ([../reports/REGULUS-DISK-RAM-2026-12-07.md](../../reports/REGULUS-DISK-RAM-2026-12-07.md)
8), the diary's and the SPEC's "for the owner" notes
([../HOW-REGULUS-WAS-BUILT.md](../../HOW-REGULUS-WAS-BUILT.md),
[../REGULUS-SPEC.md](../../REGULUS-SPEC.md)), and the waves' reports.

**Not questions** (so not here): reported bugs, which are fixed as they
come, and work that is decided and simply not built yet (REGULUS-PLAN's
*Open work, in order*).

**Answered before this list, so not numbered**: the disk and RAM study's
1, 2, 4 and 5 (the renderer deltas built, the module cache gone, one 360KB
disk, DBG a debug build's only), SHIPS Q13 (an interim nose gun: the guns
were built, wave A2), and REGULUS-SPEC 18.22's "death deletes the save"
(the owner: death UPDATES the save).

---

## Decide first

These were the eight that changed what got built next when the list was
compiled; all but Q1, Q4 and Q8 are answered now.

- **Q1 The Crown Store's stock and the perks.** The New Run screens are
  being redesigned now (a New Run hub, a Crown Store with item tiles, a
  pilot picker, a perk select). Nothing yet says what the store SELLS or
  what a PERK is: today the Exchange and PERKS pages are stubs (`PERK SLOTS
  0`), and the only priced thing is a class unlock (`LOCKED 300 CROWNS`),
  which nothing can buy yet.
  The candidates are WEAPONS-PLAN 12.4's: class unlocks, perk slots and
  perks, jump-fuel capacity +10 (four levels; "first", as the stranding's
  way out), a third utility slot, starter credits, a background, a starting
  upgrade or utility, subspace capacity, a REPRIEVE at the start, galaxy
  scan +1, the WREN's own improvements. Which go in the first store, and
  which perks exist? (SPEC 15.10; WEAPONS-PLAN 12.4.)
  - **DEFERRED** (the owner, 2026-12-08): *"This will be its own set of
    design and balance work; not ready for it quite yet (likely comes after
    missions/encounters)."* Meanwhile the New Run screens are being built
    with a PLACEHOLDER catalogue, as a framework the real stock drops into.
  - **NARROWED** (2026-12-08): the framework is decided and drawn - one
    catalogue table (`rrship.CATALOGUE`: kind, name, price, prerequisite,
    effect op and operand), the walk, the combined buy-and-pick pages
    (REGULUS-PLAN 16.1). What is left of Q1 is WHICH items and perks: the
    placeholders are six perks (fitted utilities and credits), four jump
    tank levels, two perk slots and a starter purse.
- **Q2 Run entry: time or memory.** Starting a run took about **6.2 / 8.4
  / 7.7 s** (CGA / Hercules / VGA, a WREN), because the inventory module
  was read back off the disk under `LOADING...` after the cockpit was
  composed - which saved 24KB of RAM. The alternative weighed: give the
  composer a home of its own, saving 13KB instead of 24 and costing **no
  time** (about 1.5-1.9 s off the entry). Which? (SPEC 7.4, 13.2.1; the
  diary, *The module cache goes*.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 87): neither; a
    new disk structure. *"I have what I think is a better disk structure to
    solve many problems. Right now we do, if I'm counting my bars on game
    load right, ~14 individual disk reads. We always load everything except
    the individual renderer type and the cockpit art, so we can store the
    rest as one 'part' on disk. Or two parts (if FPS only needs half our
    ram, see below). Inventory isn't some special consideration is it? It
    can load along with everything else."* Built as two parts, the flight
    half and the shell half, a read each (SPEC 7.6), the composer in a home
    of its own (SPEC 13.2.1): a run's entry **4.0 / 6.1 / 6.0 s** (CGA /
    Hercules / VGA, a WREN; 6.9 / 8.9 / 8.7 on the same harness before), the
    first door 26-27 reads where it made 30-31 (it reads STN too now), the
    launch claim +14KB (297KB). (SPEC 7.4, 7.6, 13.2.1; the diary, *Two
    parts*.)
- **Q3 Combat Form B for the small scan.** In a fight a lock or a missile
  warning CLOSES the small scan today. Build the four-line Form B that
  leaves the readout row live, so the scan stays up? (SPEC 17.12.2; SHIPS
  Q9.)
  - **ANSWERED, mock-ups IN PROGRESS** (the owner, 2026-12-08): *"Having
    the scan not close because you got a missile lock would be good. Get me
    prototype art if we are changing the way anything looks and not just
    behavior, though."* Build the behaviour; anything that LOOKS different
    goes to the owner as prototype art first.
  - **ANSWERED AND BUILT** (the owner, 2026-12-08, from the mock-ups'
    design B3): *"B3 will help make a missile more noticeable everywhere, so
    lets do that. For their own lock - they can take the scan down to see
    that. With the scan up they are reading about them, knowingly covering
    their own panel."* A lock (either side's) or a missile no longer closes
    the fight's compact scan; a hit, 8 s, the contact gone, S and Esc still
    do. `MSL! MISSILE ON YOU` is the message line's while a missile chases
    you, over every other line, scan or no scan (SPEC 17.12.2, 13.3.5).
    **Left open:** the ENEMY'S lock (the readout's `LKD!`) is covered by the
    scan too and is not on the message line - should it be (below the
    missile)? And should a hit still close the fight's scan?
  - **The leftovers ANSWERED AND BUILT** (the owner, 2026-12-08): the
    enemy's lock on the message line - *"No, they can close the scan to get
    more data back."*; should a hit still close the fight's scan - *"No"*.
    No threat closes it now; it closes after 8 s (kept - not a threat; the
    owner may object), with the contact gone, at a mode set, by S or Esc
    (SPEC 17.12.2).
- **Q4 Fuel: is a stranded WREN too common?** With today's numbers a WREN
  with the starter 500 CR and NO income is STRANDED in **143 of 300**
  galaxies on the way to REGULUS (the bot; 31 inside its first three
  lanes). The stocking odds are 224, 224, 176, 176, 128, 128, 80, 80 of
  256 by tier (the home's first station and refineries always stock), the
  tanks Q43's. Play-test first, or soften now (better odds, a
  bigger WREN tank, the Crown Store's tank first)? (SPEC 19.18.2,
  18.20.1; WEAPONS Q-F3; the diary, *Fuel, wave F1*.) *Since `RR_ABI` 83
  a station's jump fuel is also LIMITED and sells out (SPEC 19.18.10, the
  owner's): the same bot's rows barely move (its 500 CR buys less than a
  station's stock) - see Q84 for the amounts to tune.*
  - **DEFERRED** (the owner, 2026-12-08): *"We don't have
    missions/salvage/encounters with outcomes yet. Current balance of
    getting to regulus thus barely matters, until we have those systems."*
    The numbers stand until those systems exist.
- **Q5 A pod during a fight.** A pod is NOT drawn while an enemy is alive:
  the scene has two object places and the enemy takes the pod's. A third
  object place would draw both - renderer bytes in all four R3D builds.
  Worth it? (SPEC 19.10.1.)
  - **ANSWERED: keep** (the owner, 2026-12-08): *"This is fine, pods can
    hide themselves during a fight."* No third object place.
- **Q6 The guns' tracer dots look like stars** on CGA and Hercules. A
  different ink on CGA and a short dash on Hercules? And four dots a gun or
  eight (eight costs renderer memory in four builds)? Today: four
  two-pixel dots, the beams' ink. (SPEC 12.7.10; WEAPONS-PLAN 9.5.)
  - **IN PROGRESS: videos** (the owner, 2026-12-08): *"Get me videos of
    options; the game isn't really in a state I can acquire these naturally
    to test."* The options are being recorded as videos for him to choose
    from.
  - **ANSWERED AND BUILT** (the owner, 2026-12-08, from the videos):
    *"Cyan plus streak on CGA, streak on Hercules looks best, if that is
    performant enough."* Built (SPEC 12.7.10.3): the tracer ink cyan on CGA
    (the beams stay white), a streak an eighth of the path long on CGA and
    Hercules, mode 0Dh's cyan dots kept; four dots, as before. **Performant
    enough?** Measured with THRESHER, a whole frame costs **+12.4k cycles
    (3.4%) on CGA** and **+11.2k (2.8%) on Hercules** (FOWLER +3.7k both),
    over the 10k line set for it. **Left open:** (a) take the cheaper
    SIXTEENTH-of-the-path streak (+8.0k / +7.4k, measured), or keep the
    eighth? (b) one tracer look on VGA too (a streak there costs +5.8k a
    frame and saves 8 bytes; today VGA keeps its dots)? (c) enemy guns as
    tracers walking toward you, instead of today's beam line (not built)?
  - **The owner on the leftovers** (2026-12-08): (a) *"Show me the 16th in
    a video please"* - built behind an assembly switch (`FL_STREAK16`, the
    eighth stays the default), clips recorded; (c) *"Cost it; probably
    yes."* - built behind a switch (`FL_ETRACE`), costed and recorded; he
    decides. (b) not answered.
  - **CLOSED** (the owner, 2026-12-08): *"The 16th is cheaper right? They
    look just fine."* and *"Yes"* - the sixteenth streak and the enemy's
    guns as tracers SHIP (SPEC 12.7.10.4); the fight scan's 8 s timer stays:
    *"That is fine, lets it close after a decent amount of time if they just
    start fighting and forget it."* One look on VGA (its dots) was not
    asked again: VGA keeps its dots.
- **Q7 A weapon fitted at a station arrives with an EMPTY rack.** (SPEC
  19.18.11.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 88): *"Buying a
    weapon should include its first set of ammo (no extra charge)"*. A
    weapon's ammunition is ATTACHED to it - bought with its first rack
    free, kept when it is removed to the hold, brought back when it is
    fitted, sold with it; OUTFIT can SELL or REMOVE what a slot holds. A
    looted weapon still arrives empty (REARM).
- **Q8 The first-person mode's memory**: its own slot (RAM, no door), or
  swapped into the flight's and renderer's slots (a return door reading
  ~35KB on the way back to the ship)? It decides how RAM is planned for
  everything after. Headroom today: about 155KB of the 454KB ceiling.
  (The disk and RAM study's question 3; REGULUS-PLAN 16.1.)
  - **STUDY DONE, decision open** (the owner, 2026-12-08): *"Set an agent to
    do a study on what our version of wire arena (aka no network,
    multiplier, desktop interface) would take in ram. FPS is still a 'maybe'
    - but my guess is we're going to need to free and reload that
    'everything part' - or the 'half of everything part' at least. Wire
    Arena may be 60k on disk with some amount of that not applying to us,
    but its not 60k in ram."* The study is
    [../reports/REGULUS-FPS-MEMORY-2026-12-08.md](../../reports/REGULUS-FPS-MEMORY-2026-12-08.md).
    - Wire Arena: 127-132KB in RAM against 59.7KB on the disk.
    - Our version: 99-121KB of RAM and 45-61KB packed.
    - The mode in its own slots fits today but not the plan's forecast.
    - "Half of everything" (the space half: FLT, R3D, NAV, SCR, the panel
      text) holds the whole mode for 0-5KB more. It costs 3.3-5.6 s going in
      and 7-12 s coming back (PREDICTED).
    - The middle way, the renderer over FLT's and R3D's slots, is +44-57KB
      and 4-7.5 s back.
    - On the 360KB disk it is between 26 clusters short and 20 to spare.
    - Wire Arena draws in TEXT mode, so a graphics look is a decision of
      its own.
  - **DEFERRED** (the owner, 2026-12-08, as relayed): the space game takes
    priority over the first-person mode existing at all, and the mode is
    unlikely to fit. Q8 waits on whether the mode is built; nothing is
    planned for it (REGULUS-PLAN, *Where we are*). Headroom today is 61KB
    of the 454KB ceiling, not the 155KB above.

---

## Flight and weapons

- **Q9 STARLING's ammunition**: a rack of 8 (four pairs) and a reserve of
  16 (two racks). Built as proposed. (SHIPS Q12; WEAPONS-PLAN 10.3; SPEC
  12.7.3.)
- **Q10 The ARC guns hold their fire** outside their arc. WARDEN and
  SCEPTRE fire only when the target is inside the arc and range, so no
  round is spent on nothing. The other reading: they fire on the key and
  miss. Today: hold. (SPEC 12.7.10; the diary, *wave A2*.)
- **Q11 CRESSET's shield split does nothing**: +2 against shields on a
  3-damage beam rounds back to 3 (`3 x 10 >> 3`). Raise its damage, its
  split, or leave it? (SPEC 12.7.11; the diary, *wave A3*.)
- **Q12 PALL's EMP**: it holds the target's shield recharge off for 7 s and
  costs 100 energy. Right numbers? (SPEC 12.7.11.)
- **Q13 A jammed runner's escape countdown.** A slower runner caught by the
  jammer turns to fight and gives up fleeing; if it runs again its jump
  countdown starts again IN FULL (a faster one's is only paused while
  inside 4 km). Keep? (SPEC 12.7.12.)
- **Q14 THISTLE's cue**: it fires itself, with its lamp winking and
  FOWLER's spray drawn, and has no sound of its own. Give it a sound or a
  cue? (SPEC 12.7.12, 13.3.4.)
- **Q15 The utility lamps and notes are silent** (`MANTLE UP`, `JAMMER
  ON`, `THEY TURN TO FIGHT` ...). Should they sound? (SPEC 13.3.4.)
- **Q16 THISTLE and TUSK as UTILITIES**, not weapons. Built so; the
  recommendation was utilities (they need no key and no mount). (WEAPONS
  Q-U9, 11.5.)
- **Q17 The aim cap**: FOCUS to grade 2 (+8), SQUIRE +12, +20 stacked.
  Built; the owner's play test. (WEAPONS Q-U10, 11.6, 12.1.)
- **Q18 The shared gauge's priority**: the drive's spool shows over a
  weapon's heat or draw, and MANTLE is kept off the gauge. Built so.
  (WEAPONS Q-G1, 12.5.)
- **Q19 The scan's tiers either side of 8 km**: beyond it CONTACT, the
  class and the tier; inside, the weapons by name, the utility, hull and
  shields. Specified, not built (A4's SCR half): confirm before it is.
  Today any ship in contact scans at any range. (WEAPONS Q-U11, 11.3; SPEC
  12.7.8, 17.12.2.)
- **Q20 A power SPILL?** Should the plant's shield share go to the guns
  while the shield is full? Recommended: not yet (it changes every fight;
  a balance lever). (SHIPS Q2.)
- **Q21 The rest of the first weapon list**, which was cut off after "a
  gatling": anything else you had in mind? (WEAPONS Q8.)

## Enemies

- **Q22 The enemies' fits by tier** (all INVENTED for the play test):
  fighter VIGIL from tier 2, STARLING from 5; gunship SERPENTINE from 4
  (standing in for CULVERIN), ROOK from 5; raider PALL from 3, THRESHER
  from 6; cutter VIGIL from 4, STARLING from 6; picket WARDEN from 4;
  frigate ROOK from 5, THRESHER from 6. (SPEC 19.9.2.)
- **Q23 MANTLE on the enemy**: the gunship from tier 4 and the frigate
  from tier 3, pressed by the AI under a quarter shields. On the host
  those fights outlast 6,000 ticks. Keep, move up a tier, or weaken?
  (SPEC 19.9.2.)
- **Q24 Weapon drops**: a kill's pod holds one of the dead ship's weapons
  at 1 in 8 (tier 0) rising to 1 in 4 (tier 7); SCEPTRE 1 in 32 from tier
  5. (SPEC 19.10.3.)
- **Q25 An enemy VIGIL rarely overheats**: at its own fire rate it locks
  only in a long stream. Fire it faster (which starves its missile mount)
  or accept? (The diary, *wave A5*.)
- **Q26 The enemy's guns are drawn as a beam line**, not tracer dots.
  Dots for enemies too? (SPEC 12.7.14.)
  - **ANSWERED AND BUILT** with Q6's leftover (c) (the owner, 2026-12-08):
    *"Cost it; probably yes."*, then *"Yes"* - the enemy's guns are tracers
    walking toward you (SPEC 12.7.10.4).
- **Q27 The promotion tiers are placeholders**: an encounter's fighter or
  gunship becomes a cutter, a picket from tier 2, a frigate from 3, by
  faction. Fine until spawns are reworked from what a system generates?
  (SPEC 19.9.1; REGULUS-PLAN 16.1.)
- **Q28 Civil traffic and non-combat encounters need a design of their
  own** (an NPC state besides attack; a hail with outcomes; a pirate who
  takes payment; a seller; a stranded ship that buys fuel). Start that
  plan now, after the New Run screens, or after F2? Not planned today; the
  civil hull rows exist. (REGULUS-PLAN *Open work* row 22.)
  - **STARTED** (2026-12-08, SPEC 20): conversations with outcomes, and the
    first non-attack NPC state - a pirate that HOLDS and hails (`AI_HOLD`),
    paid off or refused.
  - **ANSWERED IN PART** (the owner, 2026-12-08, REGULUS-PLAN 16.1):
    **which interceptions parley** - SOMETIMES: about half of the pirate
    rows' (`rrnav.PARLEY_ODDS`, SPEC 20.8) - CLOSED; **whether paying marks
    the pirate** - no, each interdiction is its own event - CLOSED; **what
    HAND OVER CARGO takes** - trade goods only, no selection - CLOSED;
    **the demand by tier** (`rrnav.DEMAND`, the one table: 150 CR at tier 0
    to 1,500 at 7) - "probably too high", DEFERRED TO THE ECONOMY PASS.
  - **Still open (balance)**: **how long it waits** (`PARLEY_T`: 240
    decisions, about 20 s). A ship present with NO fight (a seller, a
    stranded ship) is the next state; its ops (`iffuel`, `givefuel`, ...)
    are reserved (SPEC 20.10) - work, not a question.

## Stations and economy

- **Q29 The station price and odds table** to tune (`rrship.STN_NUM`, every
  number in one place): a hull point 2 CR, a breached section 40, a flare
  30, jump / subspace fuel 5 / 2 CR a unit; the price level 100-130% by
  tier, +-12% per station; a station pays 75% of its price; a fit or swap
  10% of the value, at least 25 CR; an upgrade's grade g 200 x (2g - 1)
  CR; services offered REPAIR 94%, REARM 81%, OUTFIT 63%, MARKET 88%.
  (SPEC 19.18.2.)
- **Q30 Upgrading a stock mount makes it that weapon**, with the weapon's
  own rack from then on (a WREN's stock LURCHER rack of 2 becomes 3).
  Keep? (SPEC 19.18.5.)
- **Q31 LEAVE saves every time** you launch from a station (a floppy
  write each time). Keep, or save only when something changed? (SPEC
  19.18.6.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 106): *"Keep
    the save - its a 'you left a thing' interaction point that makes sense
    to the user. However, it does mean we can take out the 'run started'
    save - because they have to exit the station on a run start, and that
    saves."* LEAVE keeps its save; NEW RUN writes nothing at its start (its
    set-up only, docked) and the launch's save is the run's first, the one
    that writes the slot (SPEC 18.22.1). Every path a new run takes docks
    first - the home always has a station - so none skips it.
- **Q32 Launching clears the utilities' cooldowns** (MANTLE ready again
  after a dock). Keep? (SPEC 19.18.6.)
- **Q33 Should the station hail you again after a launch** (its name and
  range back in the TGT well, the hail panel)? (SPEC 13.5.1, 19.18.6.)
- **Q34 CONTINUE resumes where the save says** - docked if it was saved
  docked, in flight if saved in flight. Or always docked? (SPEC 19.18.6;
  the diary, *The dock*.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 106): *"they
    should be at the same system coords they saved at (though exact
    position inside the area doesn't matter). I kept getting shunted to
    'Anchor' - not every system needs an 'Anchor' and that is a free
    teleport we don't want to give them."* Every save keeps NAV's HERE and
    P (`run_place`); CONTINUE resumes at that POI, or in open space at that
    P, docked if saved docked (SPEC 18.22.1). The shunt was NAV putting
    every CONTINUE at the system's first station, and ANCHOR is only one of
    the sixteen words a station's name is made of.
- **Q35 Starter credits by background or by class?** Today 500 for every
  start. Recommended: by background (the class is already the trade-off).
  (SHIPS Q1.)
- **Q36 GLEANER is not sold** until salvage exists. Keep it out of the
  shops until then? (WEAPONS Q-U6.) *Salvage exists since `RR_ABI` 95
  (GLEANER's bonus is read by it, SPEC 12.10.9), so the question is now
  whether to sell it.*
- **Q37 Repair prices** (2 CR a hull point, 40 a section, so a WREN's full
  repair is 300 of its 500). Built as proposed. (SHIPS Q4.)
- **Q115 A NEW RUN quit before its first launch is not saved** (2026-12-08,
  `RR_ABI` 106): the run's first save is LEAVE's, so a player who quits
  the game from the home station never wrote the slot - it shows what it
  held (EMPTY, or the last run's end) and the pilot's choices are gone.
  As built (the owner's rule: the launch saves), or save on quit too?
  (SPEC 18.22.1.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): keep it - the launch is
    the first save.
- **Q116 A save in a LANE resumes at the gate it was entered from**, in the
  system left (the run's node: the lane is not crossed until its arrival,
  18.22). As built, or at the far gate of the system it was bound for?
  (SPEC 18.22.1.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): keep it - a lane save
    resumes at the entry gate.

## Fuel

- **Q38 No credits at a stocking station**: STRANDED today means "no
  station here stocks jump fuel"; a ship with no money beside a station
  that sells it is NOT stranded (it could sell cargo). Should no credits
  count too? (SPEC 18.20.1.)
- **Q39 The interim guard** (until F2): an empty subspace tank may still
  jump to a STATION in the system. Should it also let a short tank reach a
  GATE? (WEAPONS Q-F5, 12.8; SPEC 17.8.1.) **CLOSED by F2 (2026-12-09,
  SPEC 17.8.2):** the owner's word - every jump starts, the place's row
  still in warning ink, and the tank running dry rolls one of the events.
- **Q40 The `!` after the jump pips** shows at one lane of fuel or none.
  Right threshold? (SPEC 13.3.2.)
- **Q41 The SUB bar's LOW state** is drawn as an alternate (reverse)
  pattern, not a blink, because a blink costs a redraw every few frames.
  Keep? (SPEC 13.3.2.)
- **Q42 A lane costs 10** jump fuel. (SPEC 18.20.1; WEAPONS-PLAN 12.2.)
- **Q43 The tanks** (jump / subspace, WREN, KITE, CORSAIR, MASTIFF,
  PILGRIM, ATLAS, LANTERN, MAGPIE): jump 30 / 30 / 40 / 40 / 60 / 80 / 50
  / 50, subspace 40 / 30 / 40 / 40 / 60 / 80 / 60 / 50. (SPEC 19.18.2,
  13.3.2; WEAPONS-PLAN 12.2.)
- **Q44 F2's numbers** for when it is built: the subspace roll's odds
  (DRIFT, ADRIFT), the TANKER's 3x price and its cargo-for-fuel trade, the
  pirate's 10-20 units. (WEAPONS Q-F4, 12.2.) **BUILT (2026-12-09, SPEC
  17.8.2)** with 12.2's numbers, all in `rrship.FUEL`: DRIFT 48/20/8 of 256
  by density +4 a tier, GAS 8, the tanker 192 less 12 a tier, its arrival
  10 s, REFUEL 3x, SELL 50%, the pirate 10-20 units. Chosen in the build,
  not in the plan: the pirate's fuel goes into the tank at the kill (not
  the pod), its row SCALLYWAGS slot 2 profile 2, the tanker the
  `freighter` prop (model 26), the note texts. Still the owner's to tune.
- **Q84 The stock amounts** (SPEC 19.18.10, built as proposed): a stocking
  station holds 5-8 lanes at tiers 0-1, 4-7 at 2-3, 3-6 at 4-5, 2-5 at 6-7;
  a refinery 6 more; the home's first station 15; at most 15. A WREN tank
  is 3 lanes, an ATLAS's 8. Forgiving enough early, scarce enough late?
  (`rrship.FUEL`'s `jamt`, `jref`, `jhome`.)
- **Q85 The stations' run records keep 12 stations** (24 bytes); the
  thirteenth drops the oldest, which then has its stock back and would
  hail again. Enough? (SPEC 19.18.10.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 106): *"Lets
    double to 24, or if its only a few bytes, 36 since we're going to have
    to add a good chunk of things (like comets, rock fields, etc)."* **36**
    (72 bytes, 48 more): the save's slot record had the room, so the file
    did not grow (SPEC 19.18.10's amendment).
- **Q86 REFUEL's page steps**: a lane of jump fuel, 5 units of subspace a
  Left / Right, F fills both, and it opens filled (Enter at once is the old
  REFUEL ALL). Keep? (SPEC 19.18.10.)

## Cockpit and HUD

- **Q45 The full scan in a fight**: the second S (X since 19.12.1) opens
  the full scan and PAUSES the fight. Should it stay off inside escape range (2.5 km)?
  (SPEC 17.12.2; SHIPS Q8.)
- **Q46 Closing a small scan**: is Esc the only way to close a small scan
  that S opened, or should S close it too? (SPEC 17.12.2; SHIPS Q10.)
  *As built since: the scan key (X since 19.12.1) closes a scan as Esc
  does (17.12.2; REGULUS-KEYMAP 1's rule 4). No answer of the owner's is
  written down: confirm.*
- **Q47 The cockpit composer's time**: 1.3-3.3 s against a 0.4-1.5 s
  target after two speed rounds, and +1 cluster on the disk for the last
  one. Accept, or spend more (disk or RAM) on it? (SPEC 13.2.1.)
- **Q48 The shared gauge lags** up to 6-7 frames on the two-page adapters
  (a lone Hercules, VGA). Closing it costs about 6k cycles a frame on
  Hercules. Accept the lag? (SPEC 13.3.1; the diary, *The gauge on two
  pages*.)

## Inventory

- **Q49 STN's unrolled text loops**: +1.6KB of STN for the inventory's
  open speed (576 bytes of it the unrolled loops). Keep, or roll some
  back? (SHIPS Q11; SPEC 19.14.3.)
- **Q50 The inventory's open is over budget**: WREN 375 / 514 / 368 ms,
  ATLAS about 650 / 800 / 650 ms (CGA / Hercules / VGA) against 0.3 / 0.5
  / 0.3 s. The page draws in on the glass. Acceptable, or another round?
  (SPEC 19.14.3; REGULUS-PLAN 16.1's draw-once row.)

## Title, new run and the arrival

- **Q51 The front screen's open**: 417 / 584 / 623 ms (CGA / Hercules /
  VGA) against about 300. Accept? (SPEC 15.9.5, 15.9.7.)
- **Q52 VGA's title open shows ~222 transient pixels** (a 16-cell scanline
  between its planes). Accept? (SPEC 15.9.7.)
- **Q53 A New Run page's open is 0.4-0.6 s** (a step between pages 115-243
  ms). Accept, or hold it to the redesign? (SPEC 15.10.)
  - **ANSWERED** (the owner, 2026-12-08, of the redesign's storyboards):
    *"0.3-0.8 is better than 1-1.8. So faster drawing as the first try."*
    The redesigned pages are held to 0.3-0.8 s (REGULUS-PLAN 16.1).
  - **BUILT, PART MET** (2026-12-08, `RR_ABI` 93): the redesigned pages open
    in 0.70-0.74 s on CGA, 0.85-1.05 s on VGA and 1.11-1.30 s on Hercules
    (MartyPC); a cursor step 0.09-0.41 s. Hercules and VGA are over 0.8 s;
    SPEC 15.10 has where the time goes and the levers not yet built (panel
    edges as fills, a doubling table SHL's slot has no room for). Accept
    for now, or hold the pages to the work?
  - **STILL OPEN** (2026-12-08, after the owner's lines and highlight): the
    edges as lines made no difference (CGA 0.70-0.75 s, VGA 0.87-1.11 s,
    Hercules 1.06-1.28 s an open); what is left is per-run and per-glyph-row
    cost (SPEC 15.10).
- **Q54 The topics kept in RAM** (a 12KB warning for the topic store).
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): kept in RAM, no disk
    read in normal play - *"We're going to have a lot of text. The 14kb is
    made up."* The invented 12KB warning is gone; the store's real ceiling
    (one segment, 8 topics) and the next step (a packed store) are SPEC
    21.7.
- **Q55 What turns on the title**: the selected slot's class (an empty
  slot's WREN). Recommended was the slot's unlocked classes in turn. Keep
  the built form? (SHIPS Q5; SPEC 15.9.)
- **Q56 T at the station replays the talk**, and is not on the menu: the
  menu is full on the 320-wide screens (fifteen lines). Fine as a key
  only? (SPEC 19.12, 19.13.1.)
- **Q57 H is refused outside a run** (`HELP IN A RUN ONLY`; F1 too since
  19.12.2), the title included: SHL has no room for a second copy of the pages. Acceptable?
  (SPEC 19.13.1.)
- **Q58 The tutorial's sixth page, STATIONS**: added beside the five
  planned. Keep? (SPEC 19.13.1.)
- **Q59 Esc in the arrival's tutorial goes on to the talk** (the talk is
  then once a run). Should Esc skip both? (SPEC 19.13.1.)
- **Q60 The dockmaster has no portrait** (a frame and a `?`) and the talk
  has no closing words of yours. Art and words wanted? (SPEC 19.13.1.)
  **The portrait: ANSWERED and BUILT** (the owner, 2026-12-09: "pick a
  random pilot from that faction's art for this station") - SPEC 21.8.1,
  no new art; the closing words stay open.
- **Q61 All topic text is a first draft** (ship descriptions, the tutorial,
  VANCE's talk, the station's words). Rewrite yourself, or review ours?
  (SPEC 19.11.1.)
- **Q62 A player livery**: KITE and CORSAIR wear the pirates' colours.
  Recommended: steel and glass for every flyable hull once pirates fly the
  same models. (SHIPS Q6.)
- **Q63 The demo inside the title's view**: recorded as an option "we may
  do or not". Still wanted? (SPEC 15.9.4.)

## Factions and pilots (2026-12-08, `RR_ABI` 98)

The factions plan's twelve questions are answered (its section 7). Open
from building it:

- **Q108 Faction 0's stations talk as SCALLYWAGS** (NOBODY has no talk of
  its own). A neutral voice, or no station without a faction? (SPEC 21.3.)
- **Q109 The pilot pick is by the row's SHIP's low bit**: fighters and
  raiders fly the first pilot, gunships the second. Fine, or by tier? (SPEC
  21.2.) *Overtaken since (`RR_SIMVER` 43, SPEC 21.2's THE PICK): the pick
  is bit 5 of the interception's seed, so both of a faction's pilots are
  met in every hull. No answer of the owner's is written down: the
  question is now whether the seed's pick is right, or by tier.*
- **Q110 Only SCALLYWAGS' rows parley** (`rrnav.PARLEY`): the other five
  parleys are written but no interception reaches them. Which factions
  hail before fighting, and how often? (SPEC 21.3; plan Q9.) *Since
  `RR_ABI` 101 every faction's fighter and raider rows parley (SPEC 21.3),
  each at the parley's odds (`rrnav.PARLEY_ODDS`, 20.8); what is left is
  how often, by faction - a balance number.*

## Pods and breach

- **Q64 A near pod is expensive on CGA**: 134k cycles a frame (28 ms) with
  a pod 150 m ahead beside a station, nearly all the pod's faces. A
  smaller model? (SPEC 19.10.2.)
- **Q65 The breach note cannot say what was lost**: the message line has
  20 cells, so it reads `HULL BREACH`; the HOLD tab shows the `DMG` cell.
  A second note, or fine? (SPEC 19.5.1.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 107): *"Flash
    breach, then flash what was lost longer?"* `HULL BREACH` for 40 ticks,
    then `4 ORE LOST` (or `EMPTY SECTION LOST`, `2 SECTIONS LOST`) for 220
    (SPEC 19.5.2). The lengths are Q120.
- **Q120 The breach's two notes' lengths**: `HULL BREACH` 40 ticks (about
  1.1 s), then what it lost 220 (about 6 s); every other note stays 110
  (3 s). Chosen as first values, not measured on anybody's eyes; and the
  missile warning still covers both (a loss that runs out under it is not
  seen). Longer, shorter, or should the loss wait for the warning to go?
  (SPEC 19.5.2, 13.3.5.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"Do 1s for hull
    breach, 4s for the cargo lost. That is plenty of time to read it. And
    other messages may come in anyway - if they are losing cargo, they are
    in a fight."* `rrnav.NOTE_BREACH_T` 36 ticks, `NOTE_LOST_T` 146 (36.41
    a second, `rrnav.TICK_HZ`).
- **Q66 A pod does not come back** when you return to its area (its loot
  record survives for Phase 5's dead drops). Recommended: as built. (SHIPS
  Q7; SPEC 19.10.1.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 106, `RR_SIMVER`
    45): *"Can we easily persist it just while they are in the current
    system? Aka, one list of pods, limited total count?"* One list of six
    pods for the current system, saved, cleared by a lane, the oldest
    dropped: each the POI it lies at and the thing's own bytes, so a pod
    left at an area is PUT BACK when the ship returns and is scanned and
    taken as a fresh one (SPEC 19.10.5). Pods in open space are not listed
    (Q114).
- **Q67 Breach thresholds**: a section lost below 2/3 and 1/3 of the hull,
  empty or not. Built as recommended (the alternative: only filled cells).
  (SHIPS Q3; SPEC 19.5.1.)
- **Q111 An eject's loot records outlive its listed pod.** A pod's
  stacks are loot records (16 in a run, 15 groups); when its list entry is
  dropped (a seventh pod, a lane) the records stay LIVE and unreachable -
  19.10.1's "dead drops" for Phase 5 - so a run that ejects and leaves
  enough pods meets NO LOOT RECORD FREE. Free them when the entry goes
  (recommended, until the dead drops have a design), or as built? (SPEC
  19.10.5.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"I don't know what full
    list loot record means but if you can't see the pod it doesn't need
    records?"* A LIVE | POD record whose pod neither stands nor is listed is
    FREED (`rrship.here_sweep`, SCR's `nv_psweep`): the seventh pod's
    dropped entry, the fence or a displacement at a POI, a lane, an
    open-space pod left behind - each now frees its records; a pick-up
    always did, a new run zeroes them, a CONTINUE keeps a listed pod's
    (SPEC 19.10.6, `RR_SIMVER` 48).
- **Q112 Six pods a system**, the oldest dropped by a seventh. Enough, or
  more (5 bytes each, the slot record has 52 to spare)? (SPEC 19.10.5.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): *"6 is fine."*
- **Q113 Two pods put back in one area lie together**, 60 m behind the
  ship: the pick-up takes one, and the second waits until the ship has
  left both and come back in (one answer a pod a visit). Spread them
  (FLT bytes: its slot has 15 left), or as built? (SPEC 19.10.5.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"Do slightly spread them
    out or they will look weird."* A pod put back into thing 1 lies
    `POD_SPREAD` 192 hu (96 m) to the right of thing 0's place - by the
    thing's index, no draw - so the two pick-up spheres are 32 m apart and
    both are taken on one visit (SPEC 19.10.6, `RR_SIMVER` 48; FLT's room
    made by sharing its one-record events, W1 idle 1 -> 7).
- **Q114 A pod in OPEN SPACE is not listed** (an interception's drop, an
  abort): no jump goes back to a point that is no POI, so it is lost when
  you jump away, as before. Most kills happen there. List it under the
  nearest POI instead, or as built? (SPEC 19.10.5.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): as built. (Since Q111
    its loot records are freed when the area is left: SPEC 19.10.6.)

## Earning credits (2026-12-08, `RR_ABI` 95 and 96)

- **Q87 Salvage's first numbers**: a load is 2 or 3 SCRAP by the field's
  size (+1 on a seed bit), times 1.25 with GLEANER, 1.5 for a MAGPIE
  (1.75 with its stock GLEANER); a field holds 1-3 loads (a fighter's 1-2,
  a gunship's or raider's 2-3). So a kill's salvage is about 4-9 SCRAP, 22-
  52 CR at a station - under one lane's fuel (50 CR); a kill's POD, when
  there is one, is worth 130-280 CR. More scrap, a dearer scrap (its value
  8), or as built? (SPEC 12.10.9, 19.18.12; `python3 tools/rrship.py earn`.)
- **Q88 The recycling yard**: a station named YARDS (about one station
  word in sixteen, a few a galaxy) pays 150% of the ordinary price for
  scrap, and always has a market. More of them (FOUNDRY too?), a better
  rate, or as built? (SPEC 19.18.12.)
- **Q89 Salvage is automatic** (slow down inside a field, out of contact:
  as the pod's pick-up) rather than a key. A key instead (the rework's),
  or as built? (SPEC 12.10.9.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 97, built as
    96): *"Salvage should be a key"* - R (SPEC 12.10.10): the line offers
    it (`R:SALVAGE DEBRIS`, `R:SALVAGE <WRECK>`, `R:MINE <BELT>`), a press
    a load.
- **Q90 The pod beats the station on the scanner** (it is the one contact
  lost if it is left): after an eject beside a station RNG is the pod's
  until it is taken. As built, or the station first? (SPEC 13.5.1.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): *"pod first is
    fine"* - as built, and S now follows the same order (17.12.3).
- **Q91 A pod on the scanner during a fight**: not built (one dot is the
  enemy's); a second dot is about 150 bytes in each of the three cockpit
  builds. Wanted? (SPEC 13.5.1.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"We could use this in a
    rescue mission. Pick up an escape pod while in a fight. Might be worth
    450b? Try it, see if it doesn't kill performance."* Built as one
    scanner with two masks (SPEC 17.12.4): VIDH +118 bytes of image and +25
    of bss, VIDC +118 / +25, VP +126 / +25 - 362 of image across the three,
    under the 450 asked; the frame cost in 17.12.4.1.
- **Q92 A debris field has no scan.** S out of nav mode scans a pod, else
  the POI you are at; a wreck's field (the scanner's contact after the
  station) is passed over - there is no DEBRIS entry. Want one (its loads
  left, the SCRAP to expect), or is RNG and the salvage enough? (SPEC
  17.12.3.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"if nothing else is
    there, yes"* - out of nav mode, with no pod and no local POI, S scans
    the field: `DEBRIS FIELD`, its LOADS left and the SCRAP to expect
    (SPEC 17.12.5).
- **Q93 In nav mode a pod comes before the selection too**: with the
  overlay on and no POI form up, S scans the pod the scanner shows rather
  than the selection's full scan (the crosshair dwell still brings a POI's
  form up, and S on it is its full scan). Or should nav mode keep S for the
  selection? (SPEC 17.12.3.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"nav is a chosen mode,
    so it has precedent"* - in nav mode S scans the selection again; the pod
    first only out of nav mode (SPEC 17.12.5).
- **Q94 The pod scan's value is the LISTED value** (`4 FOD  4T  100CR`: 4 x
  FOOD's 25), not what a station pays (75% by default, more for scrap at a
  yard), and an upgraded weapon shows its bare value. The listed value, a
  "sells for about" figure, or no value? (SPEC 17.12.3.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): the base (listed)
    value is fine.
- **Q95 The local scan's RANGE reads `0K KM`** for the POI you are at (its
  range is in thousands of km). Show the station's true range in km there
  instead (the RNG readout's), or drop the line for HERE? (SPEC 17.12.3.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"Show the actual
    distance"* - `120M` under 1 km, `2.3KM` from 1 km, a body's `300KM`
    (SPEC 17.12.5).
- **Q96 What else is a second dot in a fight?** Only a cargo pod is. A
  debris field (the wreck you just made) or the station you are fighting
  beside could use the same mechanism at no new bytes for the drawing - a
  few for the choice. Wanted, and in which order? (SPEC 17.12.4.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): no other second dots.

- **Q180 The salvage REACH** (`RR_SIMVER` 46, SPEC 12.10.10.1): a load is
  in reach inside the radius the field is DRAWN with - a fighter's 64 m at
  the kill growing to 95 m as its pieces drift, a raider's 80-111 m, a
  gunship's 96-127 m - stopped (under the docking speed) and out of
  contact. Wider (say +32 m, so "beside it" counts), or as built?
  *Recommend: as built - what you see is what you can take, and R now says
  TOO FAR TO SALVAGE outside it.*
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): as built.
- **Q181 An empty kill leaves NO field** (the owner's rule, *"If it visually
  shows it, there should be an action you can take on it"*: built as
  option (a)): the explosion plays and the pieces go with it, so 3 fighter
  kills in 8 (1 gunship in 8, 1 raider in 4) leave nothing to salvage - the
  economy is unchanged. The other choice was (b): every field at least one
  load (the roll then one load or more), which pays more for kills. (a) as
  built, or (b)?
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"Empty kills: let's
    always give at least one (that way they never get nothing for the
    effort)."* - (b): every kill's field has a load; the draw decides the
    whole field against ONE load, the chances re-set to 32/203/149 so a
    kill pays about what it did (a fighter +14%) (`RR_SIMVER` 47, SPEC
    12.10.10.2).
- **Q182 The dead pilot's hail.** After a kill, the pilot's `C:ANSWER`
  stands on the line for the rest of its 15 s (`KRAG C:ANSWER` over the
  wreck he left). The salvage offer now comes before a hail, so it is no
  longer hidden; should a kill also drop its pilot's hail? (Comms, 20.x; not
  changed here.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"Yes killing them
    clears a hail lol. They are not there to hail."* - the kill drops the
    pilot's hail, raised or pending, and shuts a console form showing it;
    a station's hail stands (SPEC 12.10.10.2).
- **Q183 Say it before R?** The line offers `R:SALVAGE DEBRIS` only when R
  would take; too fast or too far, it says nothing until R is pressed (then
  TOO FAST/TOO FAR TO SALVAGE). A standing hint (`SLOW DOWN TO SALVAGE`
  inside a field at speed) would cost NAV ~30 bytes. Wanted?
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): no standing hint.

## The station's detail panel (2026-12-08, `RR_ABI` 96)

- **Q97 SELL has no panel yet.** (SPEC 19.18.14.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"We probably need a
    way to view stats in inv mode. Maybe a key to overlay stats in a
    'popup'? That benefits looting too. 'I looted this, what is it?'"* The
    same panel as a popup on the inventory's HOLD and PARTS tabs (in flight
    and docked) and on the station's SELL grid. Opened by D when built;
    since the keymap (Q164, 19.12.2) by ENTER, D gone, and on SELL the
    popup's Enter sells.
- **Q98 The icons.** (SPEC 19.18.13.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"As long as they are
    decent it will work. An art pass that doesn't make things bigger
    wouldn't hurt. I thought everything that went into a cargo bay already
    had an icon."* An art pass was made at the same size (16 x 16, 22
    icons, 704 bytes). What the hold drew before, plainly: each hold cell
    shows its item's 3-LETTER LABEL (`ORE`, `SKR`, `MNT`...) over its count
    - letters, never a picture; no item icon existed before the panel
    (19.4's glyph byte named one nobody drew). The cells are unchanged; the
    icons are the panel's and the popup's.
- **Q99 The panel's words and numbers.** (SPEC 19.18.13.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"Dps would be nice if
    there is room."* `DPS n.n` (damage x the rate) at the right of a
    weapon's sixth line, beside its FX word (the words shortened to fit).
- **Q100 OUTFIT's layout. ANSWERED (2026-12-08), no change:** *"you don't see prices until you go to the screen you can actually upgrade/sell them in? That is fine and good."* Asked first as: the owner did not follow
  the question; OUTFIT stays as built. What changed, shown: before, the
  slots had the FORM of the cursor's slot under them (its SELL, REMOVE,
  UPGRADES rows, read-only until Enter); now the slots have the DETAIL
  PANEL under them instead (what the slot holds, its stats), and the form
  appears only after Enter. Two screenshots show it side by side
  (the stnpanel2 look, `q100-outfit-before-top-after-bottom.png`). Is
  seeing the slot's stats worth not seeing its upgrade prices until Enter?
- **Q101 What it costs: where the panel's words live.** (SPEC 19.18.14.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): *"given we'd like to
    view them from inv in general stations probably isn't the place for
    them."* STN IS what draws the in-flight inventory (mode HOLD is STN's
    screen, 19.14), so the words and the panel code stay in STN: one copy
    serves the station pages and the inventory. TABLES (where the icons
    are) had 671 bytes free and the words are 889, so they do not fit
    there.

## Salvage by key: wrecks and belts (2026-12-08, `RR_ABI` 97, built as 96)

- **Q102 A wreck's pod, 1 in 4**: a salvaged wreck leaves a
  cargo pod when its place key's bits 12-13 are 0 - one wreck in four,
  fixed by the place (the same wreck always does or never does). The pod
  is a tier-0 kill pod's (a stack of cargo, 1 in 8 a fighter's weapon),
  60 m behind the ship as an eject's. Another chance, better contents (by
  the danger tier?), or as built? (SPEC 12.10.10.)
- **Q103 A wreck's and a belt's yield**: a wreck 4-7 SCRAP (times the
  salvage bonus: MAGPIE, GLEANER), a belt 6-9 ROCK (no bonus - GLEANER is
  salvage gear, mining is not salvage). About 33 CR a wreck at a station
  (50 at a yard) and 22 CR a belt, once a run each. More, the bonus on
  mining too, or as built? (`python3 tools/rrship.py earn`.)
- **Q104 Once a run, in 12 records shared with the stations**: a worked
  wreck or belt is remembered in the stations' run records (node and POI,
  the record's spare bit), which hold 12; a thirteenth place drops the
  oldest record - a station then re-stocks its jump fuel and hails again,
  or a wreck can be worked again. A bigger table (a save version), a
  separate one, or as built? (SPEC 12.10.10, 19.18.10.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08, with Q85; `RR_ABI`
    106): *"Lets double to 24, or if its only a few bytes, 36 since we're
    going to have to add a good chunk of things (like comets, rock fields,
    etc)."* The shared table is 36 records (REGULUS.SAV v7).
- **Q105 ROCK** (item 9, `RCK`): mass 2, stack 10, value 5 (3 CR a unit at a
  station; SCRAP is 8, ORE 30); ORE's icon, no yard's rate. A different
  name or icon, a better price, a buyer that pays more (a refinery, as a
  yard does for scrap), or as built? (SPEC 12.10.10.)
- **Q106 The key is R** (for recover; the rework will move it): R is no
  flight key and no other typed key in SYSTEM. And R works one field load
  a press (a gunship's field is three presses), a wreck or a belt one
  press. A press for the whole field instead? (SPEC 12.10.10, 17.5.)
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08, as relayed; his words
    are not written down elsewhere): one load a press - keep. R stayed R
    in the keymap (REGULUS-KEYMAP 1).
- **Q107 A planet you are at hides a wreck from S.** Out of nav mode the
  POI that is HERE comes before a debris field (17.12.5: "if nothing else
  is there"), so after a kill beside a planet S scans the planet, not the
  wreck. Should a field beat a BODY that is HERE (a planet, a sun, a
  nebula) and give way only to a station-like local object? (SPEC
  17.12.5.)
  - **ANSWERED: MOOT, NO CHANGE** (the owner, 2026-12-08, as relayed): a
    fight cannot happen at a place with a large object, so the case does
    not arise (SPEC 17.12.5's note).

## The windowed title (2026-12-08, REGULUS-SPEC 15.11)

- **Q140 Which picture?** Three compositions are built and kept: A "the
  limb" (the CORSAIR over a blue planet's limb - wired in), B "the station"
  (the station against a violet nebula), C "the giant" (a ringed gas
  giant's crescent, the name at the left). `COMPOSITION` at the top of
  `tools/rrwintitle.py` is the one constant; `--png DIR --all` draws all
  three for every adapter. A, B or C - or a scene of your own to describe?
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): A stays.
- **Q141 Colour costs 30KB while the window is up** (the four planes; Hercules
  7.7KB, CGA 3.5KB), never during play. Acceptable, or a smaller colour
  picture (and a black border round it), or the mono TALL picture on VGA
  too (~2KB on the disk less, 23KB less in the window)?
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): colour stays - *"the VGA color
    picture will be an option to drop"* if space runs out later (SPEC
    15.11.5.1 records it).
- **Q142 The return costs a read**: the picture is given back at every door
  and read again when the window comes back - about 1.2 s on the 5150
  (1.7 s on the XT's VGA) of the window's black ground before it shows.
  Keep it (no memory held during play), or hold it across the bracket on a
  machine whose heap has room?
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): keep it - no holding
    the picture across the game.
- **Q143 The About text** stays the package's own white-on-black page of
  five lines (the keys among them). The system's About CARD (`os88ui_about`,
  SPEC.md 12.2, Bounce's) would centre a framed card over the picture
  instead, for about 300 bytes of shared code in the spine. Move to the card?
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"Yes, about card to
    its normal spot. 'Contributed by Elendilon'"*. The spine +142 bytes
    net (no bytes came back: the card is shared code the spine did not
    carry; SPEC 15.11.5.1).

## Memory and disk

- **Q68 The whole game on one 360KB disk** is the goal (decided); it is
  193 of 354 clusters when asked (`RR_ABI` 81) and **264 today** (`RR_ABI`
  111, `REGULUS.O88` 269,822 bytes), with missions, trading and F2 still to
  come (factions came; the first-person mode is deferred, Q8). Any limit you want held for the space game alone
  before they land? (REGULUS-PLAN 16.1, *Where we are*.)
- **Q69 Retire slot X2** (REC, never built; 1KB)? It renumbers slots M2-M4
  in every tool and the debug block for one kilobyte. The study recommends
  retiring it; the module-cache wave left it. (SPEC 2; the study's item 6.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08; `RR_ABI` 108): *"unused
    1kb is 1kb back - so worth doing."* Retired: M2, M3 and M4 keep their
    names and are slots 6, 7 and 8; the launch claim 367 -> 366KB (SPEC 2).
- **Q70 Does `REGULUS.O88` join the shipped image set** (`$(SHIPIMGS)`),
  or stay an on-demand disk until the merge? (REGULUS-PLAN 13.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"We won't merge until
    we're done (to integration), so it can be 'shipped' now."* The four
    `regulus*.img` are `$(SHIPIMGS)` members, `REGULUS.O88` rides the live
    media and is off `apps/RETIRED.txt`; the Setup catalog, the release zip
    and the everything floppies are not touched (SPEC 10, Q121; since
    answered there: the zip and the Setup catalog yes, the everything
    floppies no, the manual nearer the release - Q184).
- **Q121 The rest of shipping**: Regulus Run is on its own disks and the
  live media, but not on the everything floppies (`$(ALLAPPSARGS)`, a
  245KB package against their cluster budgets), in the Setup catalog or in
  the release zip's inventory. Which of them, and when - at the
  integration merge? (SPEC 10; CLAUDE.md, *Keep the installer current*.)
  - **ANSWERED AND BUILT** (the owner, 2026-12-08): *"We won't merge till
    its ready so you can fill these in. everything floppies: No, this is
    going to be 350ishk on its own. We can fill in the manual when we get
    closer to release."* In the release zip's inventory (`mkzip.py`) and
    so in every Setup disk's catalog; NOT on the everything floppies.
    **Still owed**: the Install manual's entry and the full manual page
    (Q184), nearer the release; the Setup wizard's install of the game and
    the release zip's entry, built, have never been exercised.
- **Q184 The guide's full manual page.** `REGULUS.O88` has a short page
  in the project guide (`tools/guide/manuals/REGULUS_O88.md`: what the
  game is, how it starts, the front screen's keys, a handful of run keys
  and its files), written so the shipped-set guide gate is paid while the
  game changes daily. The owner (Q121): *"We can fill in the manual when
  we get closer to release."* So the full page - every screen, the keys of
  REGULUS-KEYMAP 1, shots per tools/guide/MANUALS.md - is owed before the
  release, beside the Install manual's entry. Not a question: a reminder.

## Tests, performance and hardware

- **Q71 The N8 frame-budget levers**, none pulled: interlace by default,
  the planet ceiling 900, `BIG_SCALE`, the body held at the fight band's
  ceiling, NAV's marks on alternate frames, the face set-up. A fight before
  a planet misses 15 fps on every adapter. Which, if any? (SPEC 17.9.3,
  17.9.4.) *Interlace by default is PULLED on an 8088-class machine, every
  adapter (2026-12-08, the owner; SPEC 5.3); a 286 or later keeps it on
  Hercules alone.*
- **Q72 The gate fly-through** runs at about 5-7 fps for a second or two
  ("still fine as it is, probably"). Old-minus-new erasing and span
  coherence were weighed, not built. Still fine? (SPEC 11.3.3.)
- **Q73 The eye-line turn's cost**: 3.75k cycles an object (2.9k in a
  fight) against the 1.5k you had in mind, under which an exact turn
  cannot go. Accept? (SPEC 11.3.4.)
- **Q74 The worst tick**: you accepted "~14.2k" against a 13,000 budget,
  but the guest's measured worst is ~20,400. Still accepted? (SPEC
  12.5.3.)
- **Q75 The Skirmish with a backdrop**: after the speed pass a planet
  misses 15 fps only on CGA and a nebula on all three (F4 FAST NEBULA is
  the opt-in cut; F5 FAST BACKDROPS since 19.12.2). Accept, or the
  gunship's model economy you declined?
  (SPEC 6.5.)
- **Q76 The viewfinder's first frame** costs 1.4-1.6M cycles: "a design
  question, not waste" (a view not drawn whole when it opens). Accept?
  (SPEC 17.9.4.)
- **Q77 A prop's conversion frame** (~170-325k cycles when S opens the
  viewfinder on it): moving it earlier needs an `RR_ABI` step. Worth it?
  (SPEC 17.9.4, 11.6.)
- **Q78 The debris field near**: 24.5k on CGA against 20k, accepted then.
  Still? (SPEC 12.10.7.)
- **Q79 Nothing has run on a real machine**: not the 5150, not an EGA, not
  a 286 with 640KB under kern_mega. Ask for a field run now (whose time, on
  which machine), or after the New Run screens? (docs/FIELD-MACHINES.md;
  REGULUS-PLAN *Owed*.)
- **Q80 kern_mega's session**: Phases 2-4a never run in a protected-mode
  bracket, STN's screens never on kern_mega. Before the merge, or now?
  (REGULUS-PLAN *Owed*.) *Run 2026-12-08 (SPEC 6.3, diary): on Bochs, the
  whole `regulusmega` session - flight, SYSTEM, the jump, the HOLD and a
  STATION (STN in M4) through return doors, NEW RUN, a lane, the deferred
  saves - passes in a real-mode bracket AND in a protected-mode one (a test
  build), no fault. Two spine fixes, 0 `.text` bytes: a Hercules page-1
  sum and the cockpit lost after a return door (Q130). No `PKG_MEGA` arm
  is needed. Still owed: Phases 2-4a on 86Box's mr286 (CGA, Hercules, EGA:
  Bochs is a VGA and a 386), a 286 with 640KB alone, and the
  protected-mode Hercules message itself.* The question of WHEN is
  answered by the run; what is left is owed work (*Open now*).
- **Q81 The test rule**: agents run no soak they did not just write; soaks
  find regressions, fixed every few rounds (your rule). Which rounds -
  after the New Run screens, or a fixed count? (REGULUS-PLAN 16.1.)
- **Q82 Locked playback, the debug script file and `RRBENCH.TXT`** were
  planned and not built (DBG has two mailbox commands). Still wanted, or
  drop? (REGULUS-PLAN 6.2, 6.3, 7.)
- **Q83 The memorial**: META's award is a `CROWNS +n` line on RESULT; the
  stub META screen G-S12 asked for is not built. Fold it into the Crown
  Store redesign? (SPEC 18.22, 19.15.)
- **Q130 A return door into a CKPT mode drew no cockpit** (found on
  kern_mega's row, true on every kernel): the HOLD resumed by a return door
  had its video set with no cockpit, and `I` to SYSTEM sets none after a
  CKPT mode, so the view stood in black. Fixed (the door's mode set treats
  `RRMF_CKPT` as `RRMF_VSET`; `regulusmega` 9 checks it). Was any kern_big
  run seeing it - is there a return door into the HOLD or a panel there
  outside a test's `RRMB_EVICT`? (SPEC 6.3.)
- **Q131 Rule 3 and FLT's `cs:` reads**: rule 3 says no `cs:` read or
  write anywhere, and FLT reads 13 times through CS (`rr_eutil`, `fl_nuv`,
  `fl_n6`, `fl_jcap`, `fl_ssrc`, its geometry), `rrfuel.inc` twice (in NAV
  and SCR). They are legal on kern_mega - a module's code selector is a
  readable one (9Ah) over the module's image - and ran in both brackets.
  Amend rule 3 to "no write through CS; a read of the module's own image
  is legal", or take them out? (SPEC 3.)

## MCGA (2026-12-08)

- **Q150 A mode 13h build for MCGA.** **PARKED** (the owner, 2026-12-08):
  *"12KB is too much to pay on disk for the 13h renderer; I was hoping 1-3k ... This is
  low priority though. I know it already can run in CGA."* MCGA stays on
  the CGA build. The study's figure was 9-12KB packed (an estimate, not a
  build; the pixel format differs from the planar VGA build's, so it is not
  expected under about 7KB). (docs/reports/REGULUS-MCGA-2026-12-08.md.)
- **Q151 A Model 25 at its standard 512KB** (the MCGA report's question
  3): should it run the game?
  - **ANSWERED, NO CHANGE** (the owner, 2026-12-08): *"no"* - a 512KB
    Model 25 need not run the game; the ceiling stays the 640KB machine's.

## The keymap (2026-12-08)

The owner's *"start the keymap"*: WASD and X-for-scan are built (REGULUS-SPEC
19.12.1); the rest was a proposal in `docs/plans/completed/REGULUS-KEYMAP.md`, and
these were its hard choices. **All ten ANSWERED AND BUILT (the owner,
2026-12-08; REGULUS-SPEC 19.12.2, `RR_ABI` 111).**

- **Q160 F1 = HELP, the graphics options one F key on (F2-F5)?**
  **ANSWERED AND BUILT:** *"Ok"*. F1 opens the tutorial pages in every mode
  of a run (H stays); the four options are F2-F5 (`sh_otab`, 0 bytes).
- **Q161 F6 SOUND and F8 PAUSE?** **ANSWERED AND BUILT:** *"I think this
  works; P can also pause, it seems free in the new map."* F6 flips
  `RRO_SOUND` (SND mutes every voice; MUSIC stays a page row). F8 or P
  PAUSES a flying mode: the spine's `RRDF_PAUSE` (a new service,
  `RRSV_PAUSE`) runs no tick and no sound service, SND hushed, `PAUSED`
  held on the message line; any key resumes and does nothing else; a mode
  change clears it; nothing bursts on resume (19.12.2).
- **Q162 Utilities and routing onto 1, 2, 3 (from U, V, P)?** **ANSWERED AND
  BUILT:** *"Z might work for this, leaving 1-2 as the utility."* Utilities
  1 and 2, routing Z; U and V free, P the pause.
- **Q163 Esc in a run's flight: one confirmation?** **ANSWERED AND BUILT:**
  *"Sure, though have a second press of esc also be 'y' in the
  confirmation"*. `LEAVE? Y/N`, the flight paused while it is asked; Y,
  Enter or a second Esc leaves (saved, as before); N or any other key
  stays.
- **Q164 INFO stays on D?** **ANSWERED AND BUILT:** *"Enter only is fine, as
  long as you can get to the info screen"*. D is gone; Enter opens the
  popup on HOLD and PARTS (as built) and on the station's SELL grid, where
  the popup's own Enter SELLS (`ENTER:SELL ESC:BACK`) - the grid answers as
  the hold's grid does, and a sale takes a look first. A cell with nothing
  to show sells at once.
- **Q165 One answer rule: Y or Enter = yes, N or Esc = no, everywhere?**
  **ANSWERED AND BUILT:** *"Same thing everywhere is good"*. Every question
  (delete, abandon, eject, NEW RUN's buy): Y or Enter yes, anything else
  no - except LEAVE?, where a second Esc is yes (the one exception, and why,
  in 19.12.2).
- **Q166 Arrows read by SCANCODE in every screen (Num Lock)?** **ANSWERED AND
  BUILT:** *"Consistent, and compatible is good"*. SCR's viewfinder, map and
  galaxy map and STN's every screen read AH; the title's slots are the TOP
  ROW's scancodes (keypad Up is Up); the seed pages' hex digits refuse the
  keypad.
- **Q167 NEW RUN's hub: drop S = START?** **ANSWERED AND BUILT:** *"Keys
  could have double meanings (in separate screens, like 1-9 is slot on the
  front page). But no real reason for 'S' here when its a menu with an item
  to select."* Gone, and its foot with it.
- **Q168 F keys answer in EVERY mode?** **ANSWERED AND BUILT:** *"Yes,
  though you don't need to save 'they were in this menu at this spot'"*.
  One handler: the screens' rows run SHL's TICK verb (`sh_skeys`) for F2-F6,
  F9 and F10; F10 saves the RUN in place (docked at a station); F1 is the
  owner's (STN takes it as H; SCR leaves to SYSTEM with the help owed).
  Refusals kept: `SAVE AFTER THE LANE`, `NO RUN`.
- **Q169 Ctrl as the only alt-mount key?** **ANSWERED AND BUILT:** *"Hmm,
  sure, if its not expensive to check."* Not checked as Ctrl codes at all:
  every typed command key is compared by SCANCODE (`rrkeys.inc`), which
  Ctrl does not change - X, C, R, I, H, M, G, F1 in SYSTEM, Z, 1, 2, P in
  every flying mode. Cost: none to speak of - a scancode compare is a byte
  longer than a letter's, but drops the `and al, 0DFh` before it, and SCR's
  image as a whole came out 7 bytes SMALLER after this wave.

**New, from building it (2026-12-08).** Q170 is answered; Q171-Q174 are
OPEN - no answer of the owner's to them is written down anywhere.

- **Q170 The screens' F keys say nothing on the screen.** PART BUILT
  (the coordinator, 2026-12-08: *"at least F10 must answer on the station,
  hold and map screens"*): a SAVE (F10, F9) made in the hold, the station,
  the pages or the system map now says its NOTE there - STN on the foot
  strip, SCR on the map's foot (REGULUS-SPEC 19.12.2). Still open: the
  options' F2-F6 notes there, and a save's on the galaxy map, the dock
  screen and the viewfinder, which show when the flight is back.
  - **ANSWERED AND BUILT for the saves** (the owner, 2026-12-08): *"if the
    text bar is visible then it should show if it is not too expensive in
    code size."* All three have a text line, so a save's note (F10, F9, NO
    RUN) shows there: the galaxy map's foot line, the dock screen's and the
    viewfinder's message slot under the view - SCR +58 bytes for the three,
    about 19 a screen (REGULUS-SPEC 19.12.3). The options' F2-F6 notes are
    not held notes and still show when the flight is back.
- **Q171 ANSWERED (2026-12-08): *"Ok" - as built.* F1 from the maps and the dock screen goes back to the flight
  first.** STN's screens open the pages in place (the hold, the station,
  where H always worked); SCR's screens leave to SYSTEM and open the
  tutorial from there, so the map is not where you come back to. Opening
  the pages over the map would need the map to be a return place for
  STN's pages (a mode the pages go back to); worth it?
- **Q172 ANSWERED (2026-12-08): *"Yes, fine" - as built.* F1 in a TALK does nothing.** A talk is STN's pages mode; H means
  nothing in a talk, so neither does F1. Leave it, or have F1 open the
  tutorial and come back to the talk?
- **Q173 ANSWERED (2026-12-08): *"Yes, its a single player game, this is fine" - pause stays allowed in a fight.* PAUSE in a fight.** Pausing stops everything, so it is also a
  "think about it" key mid-fight. Fine for a roguelite on a 4.77 MHz
  machine, or should a fight refuse it (NOT IN A FIGHT) the way the map
  is refused?
- **Q174 ANSWERED (2026-12-08): *"Probably fine" - as built.* Typed keys by scancode are POSITIONAL.** On a keyboard whose
  letters are not QWERTY (an AZERTY XT, a Dvorak remap in the BIOS) the
  typed keys now sit where the held keys always did (W A S D by place),
  not on the letters printed on the keys; the tutorial names the US
  letters. Acceptable (the held keys were already this way), or name keys
  by position on such machines?

---

**Counts by area** (entries; answered; deferred or parked; open):

| area | numbers | entries | answered | deferred | open |
|---|---|---|---|---|---|
| Decide first | Q1-Q8 | 8 | 5 | 3 (Q1, Q4, Q8) | 0 |
| Flight and weapons | Q9-Q21 | 13 | 0 | 0 | 13 |
| Enemies | Q22-Q28 | 7 | 1 | 0 | 6 |
| Stations and economy | Q29-Q37, Q115, Q116 | 11 | 4 | 0 | 7 |
| Fuel | Q38-Q44, Q84-Q86 | 10 | 1 | 0 | 9 |
| Cockpit and HUD | Q45-Q48 | 4 | 0 | 0 | 4 |
| Inventory | Q49-Q50 | 2 | 0 | 0 | 2 |
| Title, new run and the arrival | Q51-Q63 | 13 | 1 | 0 | 12 |
| Factions and pilots | Q108-Q110 | 3 | 0 | 0 | 3 |
| Pods and breach | Q64-Q67, Q111-Q114, Q120 | 9 | 7 | 0 | 2 |
| Earning credits | Q87-Q96, Q180-Q183 | 14 | 12 | 0 | 2 |
| The station's detail panel | Q97-Q101 | 5 | 4 | 0 | 1 |
| Salvage by key | Q102-Q107 | 6 | 3 | 0 | 3 |
| The windowed title | Q140-Q143 | 4 | 4 | 0 | 0 |
| Memory and disk | Q68-Q70, Q121, Q184 | 5 | 3 | 0 | 1 (Q184 a reminder) |
| Tests, performance and hardware | Q71-Q83, Q130, Q131 | 15 | 0 | 0 | 15 |
| MCGA | Q150, Q151 | 2 | 1 | 1 (Q150) | 0 |
| The keymap | Q160-Q174 | 15 | 15 | 0 | 0 |
| **all** | | **146** | **57** | **4** | **84 + the reminder** |

**146 entries in all: 145 questions and one reminder.** The numbers are
unique; the gaps (Q117-Q119, Q122-Q129, Q132-Q139, Q144-Q149, Q152-Q159,
Q175-Q179) are blocks waves reserved and did not use. A new question takes
the next free number after the highest (Q185), never a gap's.
