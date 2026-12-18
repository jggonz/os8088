# Regulus Run: what is still outstanding before the first release

**Re-synced 2026-12-18 to the tree at `f31787c08` and this round's fixes
(`RR_ABI` 196, `RR_SIMVER` 83, REGULUS.SAV v22).** This top part is the
CURRENT pre-release list; the survey of 2026-12-09 that this file used to
be is kept below it, unchanged, as the HISTORICAL record of how the work
was sized (its "now" is `RR_ABI` 115, and nearly every MUST it lists has
since been built: missions (REGULUS-SPEC 24), encounters (23), trade and
contraband (28), fuel in units (27), perks and the Crown Store (15.10),
the pilots' end missions (25), the END fights (26.18), standing (24.10)).
The open questions' file ([REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md))
and the overall plan's status ([REGULUS-PLAN.md](REGULUS-PLAN.md)) were last
re-synced on 2026-12-08 and are historical in the same way; where they
and this list differ, this list and REGULUS-SPEC are right.

## Where it stands (MEASURED, 2026-12-18)

| | now | limit |
|---|---:|---:|
| RAM: REGULUS NEEDS (`t_regulus_budget`) | **447 KB** (the carve 428 + the spine 19) | 454 KB ceiling |
| Disk: `regulus360.img` (`REGULUS.O88` 339,657 bytes) | **335 clusters** | 354 |
| the topic store | 14,736 bytes, 7 topics | 65,536 |
| THE MISSION SEGMENT | 47,051 of 55,296 bytes | - |

## The pre-release list

**Owner-directed, in flight or last:**

- [ ] **THE WATCHDOG** (`RRWATCH`, REGULUS-SPEC 19.10.10, docs/FIELD-NOTES.md
      entry 74): ON while the Regulus freeze is open. Switch the Makefile's
      default to `RRWATCH=0` when the freeze is found or before the release,
      whichever comes first - **the LAST item before the release** (the
      owner, 2026-12-18: not yet reproduced with it in).
- [ ] **The behaviour audit** (the owner, 2026-12-18): every weapon,
      utility, pilot bonus, ship ability and mission outcome checked to do
      in the game what its words say - running as its own agent; its
      findings land as fixes or as rows here.
- [x] **Own SHIELD and HULL on a slow frame rate** (the owner, on
      Hercules): THE OWN WELL out of turn - SHD and HUL looked at in every
      pass their values moved (REGULUS-SPEC 13.3, `85101046a`). Owed: the
      owner's look on the 5150.
- [x] **This round's pre-release fixes** (2026-12-18): a release build
      ignores REGULUS.CFG's debug byte (19.7's note on `RRO_DEBUG`; `regulus-save-exact`);
      the HUD's target tier shows `TS` for the END tier (13.3,
      `regulus-tier`); `rrship --selfcheck` no longer drops its own
      failures (four stale expectations corrected); `rrecon --selfcheck`'s
      salvage attribution (a fight's breach loss inside a site booked as
      LOST, not as negative salvage); `t_regulus_play` accepts a death in
      the home system as a played run; the END skirmish kept on its flag
      (`RRDBG_ENDSKIRM`, off by default, the shipped SHL and NAV
      byte-identical with its blocks removed).

**The release itself** (CLAUDE.md, the `release-os8088` skill):

- [ ] `make budget-check`: every budgeted kernel EXACTLY in budget (the
      branch's `KERN_GRACE` ends at the release).
- [ ] The final pass, once: the deduplicated union of the Regulus soak rows
      this branch's work reaches - including the pilots plan's owed rows
      (`regulussys`, `regulus-newrun`, `regulustitle`,
      `regulus-mission-site`, `regulus-mission-flown`, `regulusdockface`,
      `regulusgatehail`, `regulus-system`, `regulus-run-save`,
      `regulus-enc-exact`), kern_mega's (`regulusmega`) - then `test-full`.
      The whole soak tier only if the owner asks for it.
- [ ] The installer, the release inventory and the manual: `regulus360.img`
      is in `$(SHIPIMGS)`; the Install manual, Imager's entries and the
      release archive name it; the guide page (`REGULUS_O88`) re-stamped
      2026-12-18.
- [ ] A run on the owner's 5150 (docs/FIELD-MACHINES.md) with the release
      candidate: the start's read time is still MODELLED (the mission
      region's two reads and ~30 sectors more, ~+1.3 s DERIVED, from the
      mission-split plan) and has not been measured on the glass.

**Balance - workable, the owner's (2026-12-18: two runs played):** not a
release blocker. The open knobs are the credits plan's R3.6 and R4 (the
re-balance against the honest player, the fuel-scarcity pass, TRADE toward
15%, ENCOUNTERS toward 20%), the economy plan's final rebalance, the
encounters plan's balance line, and the END fights' tuning - for which the
END skirmish stays on its flag (`make regulusendskirm`) for a balancing
round before the second release.

**Known NOT built, and not release blockers** (kept so nobody re-discovers
them; the plans that recorded them are in `completed/`):

- CIVIL TRAFFIC: the civil hull rows have no traffic hook and the freighter
  prop flies nowhere (completed/REGULUS-FACTION-SHIPS.md,
  completed/REGULUS-PROPS.md); the WASP's kill spawning two pickets is a
  "later".
- THE UPGRADE KIT as loot (12.7.5's "a looted kit installs for 10% of its
  value"): no kit item exists; and the deferred PERK UPGRADE (a perk's
  rank of its own) has no reserved row (completed/REGULUS-PERKS-UPGRADES.md).
- A PLAYER LIVERY (KITE and CORSAIR wear the pirates' colours; Q62,
  completed/REGULUS-SHIPS-ART.md).
- THE MISSION POOL is a byte (~28 indices free; the lift is a header index
  space of the mission segment's own, 23.20.8) and `RRE_MSEG` can rise
  toward 65,536 (~21 more missions) - headroom for content, not work
  (completed/REGULUS-MSN-SPLIT-PLAN.md).
- Out of "finished" by the owner's own words: the first-person mode, Tier
  B, moons as places, the demo inside the title's view, the joystick,
  locked playback.

---

# HISTORICAL: the survey of 2026-12-09

## Regulus Run: everything still outstanding, and what it costs (2026-12-09)

**A survey and cost estimate, not a contract.** Taken 2026-12-09 on the
Regulus branch at `3dcb0b3cb` (`RR_ABI` 115, REGULUS.SAV v11, `GENVER` 8),
by building `make && make regulusdisk` in a Linux container and reading
every Regulus plan, REGULUS-SPEC, the reports, the code and data under
`apps/regulus/`, the `tools/rr*.py` models and the git log. No emulator
was run. It answers the owner, 2026-12-08: *"Do an in depth survey of what
is left in total outstanding. Perks list I know is only a prototype. Cost
estimate it so we know what we are working towards."* Linked from
[REGULUS-PLAN.md](REGULUS-PLAN.md); the open questions themselves stay in
[REGULUS-OPEN-QUESTIONS.md](REGULUS-OPEN-QUESTIONS.md), and section 4 here
lists only the design decisions this survey found that gate whole areas.

Every number says what it is:

- **MEASURED** - read off this build (`rrbudget`'s table, `rrtalk.py
  --check`, `os88disk.py --verify`, `os88lz` on the built members) or
  quoted from a report or REGULUS-SPEC section that measured it;
- **DERIVED** - arithmetic on measured figures, the arithmetic shown;
- **GUESS** - a judgement with the comparable it leans on named.

Plans go stale by design (CLAUDE.md); where a plan and the code differ,
this survey follows the code.

**Merged under it before delivery: CIVIL SHIPS and sites SPENT at the take**
(`RR_ABI` 116, `RR_SIMVER` 49, REGULUS-SPEC 22.15 and 22.16). That is item
C1 and most of C5 below, now BUILT. Its own measurement: +476 bytes of
image, slot W1 25 -> 26KB, **the claim 409KB of 454 (headroom 45KB)**,
group 1 **314 bytes** short of a second read, the disk still 275 of 354
clusters. Section 2's C rows keep their estimates; C1's likely figure,
+1KB of claim, is what it measured. Every other number here is the
`RR_ABI` 115 build's.

---

## 1. The summary

### 1.1 What "finished" means here

The owner's roadmap, in his order: **content -> galaxy scanning -> system
scanning (BUILT) -> sites + intel (BUILT) -> encounters, missions, trading
-> balance.** The game's own definition (REGULUS-PLAN 1): *"You fight,
trade, take missions and outfit the ship ... Then you die. A run's death
earns starting perks, hulls and upgrades ... A short storyline runs
through an otherwise open galaxy."* So **finished** is, in three
milestones:

1. **FEATURE COMPLETE** - every system the game's description names
   exists: missions, non-combat encounters, a trading economy, faction
   standing, fuel's outcomes (F2), the rest of the arms (A4, A6), the real
   Crown Store and perks, pilots met and unlocked in play, a Regulus that
   is an ending rather than a stub, and the content to fill them (the
   owner's scale: on the order of **200 missions and encounters, about 2.5
   dialogs each**).
2. **BALANCED** - the playbot's starting line moved to where the owner
   wants it: every hull winnable by a careful player, credits that EARN as
   well as drain, upgrades bought, hauling that pays, fuel stranding a
   choice rather than a die roll.
3. **RELEASED** - one 360KB disk, the manual, the installer and release
   inventory exercised, kern_mega on every adapter, the final pass, and at
   least one run on the owner's real 5150.

**Not in "finished"** unless the owner says otherwise (his own words where
they exist): the first-person mode (Q8: *"may not exist at all, and is
unlikely to fit"*), Tier B (Phase 7), moons as places (galaxy plan 3.12,
*"Maybe later"*), the demo inside the title's view (*"we may do it or
not"*), the joystick, locked playback (Q82).

### 1.2 Where the game stands (MEASURED, this build)

| | now | limit | margin |
|---|---:|---:|---:|
| **RAM**: launch claim 385KB + spine 23KB | **408KB** | 454KB ceiling (REGULUS-SPEC 2.3) | **46KB** |
| **Disk**: `regulus360.img` (REGULUS.O88 278,110 bytes) | **275 clusters** | 354 | **79 clusters (79KB)** |
| the topic store (every talk and topic, RESIDENT) | 21,712 bytes, 6 of 8 topics | one segment, 64KB | 43,824 bytes |
| group 1, the flight half (one read at the first door) | 63,844 packed | a second read at 64,513 | **669 bytes** |
| group 2, the shell half | 64,583 packed | already two reads | - |
| slot M4, STN (the talk engine's home) | 50,898 | 64KB segment | 302 idle in its slot; WATCH (being split) |
| slot M1, SHL | 49,239 | 64KB | 937 idle; WATCH |
| slot W1, FLT | 25,593 | - | **7** idle: any growth is +1KB of claim |

### 1.3 The total outstanding, by area

Low / likely / high. RAM is growth of the resident claim (what the 454KB
ceiling sees); disk is packed bytes on `regulus360.img`; effort in agent
WAVES (section 2.0 defines the yardstick). Section 2 has every row's basis.

| area | RAM KB | disk KB packed | waves | must / planned / nice |
|---|---:|---:|---:|---|
| A. Missions engine (incl. talk paging) | 7 / 12 / 23 | 8 / 13.5 / 19 | 7 / 11 / 14 | MUST |
| B. Mission and encounter TEXT (the owner's scale) | 0 if paged | **43 / 105 / 149** | 10 / 15 / 25 | MUST (the scale is the owner's to set) |
| C. Encounters (civil ship, seller, stranded ship, spawns) | 3 / 4 / 6 | 2.5 / 3.3 / 5 | 3 / 5 / 6 | MUST |
| D. Trading economy | 1.5 / 2.5 / 4 | 1.2 / 2 / 3.3 | 2 / 3 / 4 | MUST |
| E. Factions: standing, refused docks, pilots met | 1 / 4 / 6.5 | 1.8 / 4.7 / 6.1 | 2 / 3 / 4 | MUST (pilots met: the owner's plan) |
| F. Fuel F2 (BUILT 2026-12-09), the arms' rest (A4, A6), MASTHEAD | 2.5 / 4 / 6 | 2 / 3.2 / 4.9 | 3 / 5 / 7 | F1 BUILT, rest PLANNED |
| G. Perks and the Crown Store | 2 / 4 / 7 | 1.5 / 3 / 5 | 4 / 5 / 7 | MUST (Q1, after missions) |
| H. Endgame: Regulus, the ending, the story's beats | 2 / 6 / 12 | 4 / 9.5 / 16.5 | 4 / 6 / 9 | MUST (not designed) |
| I. UI, tutorial, memorial, art, sound | 3.8 / 8 / 13.7 | 3.2 / 7.6 / 13 | 4 / 6 / 8 | mixed |
| J. Contingency: fixes, polish, slot rounding | 3 / 6 / 12 | 2.5 / 5 / 10 | (in the rows) | - |
| K. Performance | 0 | 0 | 2 / 4 / 6 | PLANNED (Q47-Q78) |
| L. Memory work (the RAM audit, STN split) | **-25 / -31 / -37** | 0 / +1 / +2 | 3 / 5 / 8 | MUST if the rest is to fit |
| M. Tests, tools, the playbot | 0 | 0 | 3 / 4 / 6 | MUST (the balance instrument) |
| N. Balance | 0 | 0 | 3 / 5 / 8 (+ the owner's play) | MUST |
| O. Docs, manual, installer, release, hardware | 0 | 0 | 2 / 3 / 4 (+ a field run) | MUST |
| **total, before area L** | **26 / 50 / 90** | **70 / 156 / 231** | **52 / 80 / 116** | |

### 1.4 Does it fit? The headline

**RAM fits; the 360KB disk does not, at the owner's planned content scale
and today's dialog size.**

| | RAM (ceiling 454KB) | disk (354 clusters) |
|---|---|---|
| now | 46KB headroom (MEASURED) | 79 free (MEASURED) |
| after the RAM audit's Part B (no visible change, ~31KB) | ~77KB (DERIVED) | 79 (Part B is RAM only) |
| after Part B + C1 + C2 (CONTINUE +0.5 s; a run's entry +2-3 s) | ~93KB (DERIVED) | 79 |
| after Part B + all of Part C (C3b pre-composed cockpits) | ~111KB (DERIVED) | **47 free**: C3b costs +32 clusters |
| **everything outstanding, low / likely / high** | **needs 26 / 50 / 90KB** | **needs 70 / 156 / 231KB** |
| **margin after Part B** | **+51 / +27 / -13KB** | **+9 / -77 / -152KB** |
| margin after Part B + C1 + C2 | +67 / +43 / +3KB | the same |

What that table rests on:

- **RAM fits only if mission and encounter text is PAGED from the disk,
  not resident.** The topic store holds every talk in RAM today. The
  likely text is 175KB raw (section 2, B). That is three times the
  headroom even after Part B, and nearly three times the topic store's own
  one-segment limit of 64KB. Paging means a read at a dock or a lane's
  arrival. On kern_big that read can ride as a prefetch. **On kern_mega a
  read inside the bracket is a return door, 2.8-4.1 s** (MEASURED,
  REGULUS-SPEC 6.3, RAM audit C.0). Section 4 lists that as decision D2.
- **The disk is the binding constraint.** Everything outstanding except the
  mission text costs about 27 / 51 / 82KB packed. That leaves **52 / 28 /
  -3KB of today's 79 free for all the mission and encounter text**.
- **How many missions fit**, at the owner's 2.5 dialogs each and every
  other area at its likely cost. That leaves 28KB for mission text.
  | dialog size | text per mission | missions that fit |
  |---|---:|---:|
  | one page (143 bytes raw) | 0.21KB | ~130 |
  | a short talk (351 bytes raw, a site talk's size) | 0.53KB | ~53 |
  | a parley-sized talk (497 bytes raw) | 0.75KB | ~37 |

  All three are DERIVED: raw size x 2.5 dialogs x 60% LZ4, against 28KB.
- **The RAM audit's C3b trades the wrong way for this game.** It saves 18KB
  of RAM by spending 32 clusters of disk. Disk is the scarce resource, so
  the recommendation is not to take it.

**The choices if it does not fit**, each costed against the likely case.
The likely case is 77KB over.

| lever | saves (disk) | basis | what it costs |
|---|---:|---|---|
| Write ~20 mission TEMPLATES ({PLACE}, {GOOD}, {N} filled in at run time, as `rrgal.expand` already does for panel text). Author ~60 missions by hand and generate ~140 from the templates. That makes 80 x 2.5 = 200 authored dialogs, not 500 | **~63KB** | DERIVED | sameness; templates need a generator (part of A) |
| Shorter dialogs: one page each on average, not a short talk | **~62KB** | DERIVED (105 -> 43) | less story per mission |
| Pack the text with LZB, not LZ4. LZB is 46% on HAILS against LZ4's 57% (RAM audit B3) | ~20-25KB | MEASURED ratio, DERIVED KB | the spine carries an LZB decoder (~0.3KB) |
| A word dictionary for talk text: 64 glyphs, uppercase, the same few hundred words | 10-25% of the text, ~10-25KB | GUESS | a tool and a decoder; untested here |
| Fewer missions: every 10 missions at the likely size | ~5.3KB | DERIVED | content |
| Drop or shrink the windowed title's pictures (the colour one is part 26: 30,736 -> 5,891 bytes) | ~6-8KB | MEASURED part size | the launch window loses its picture |
| A SECOND 360KB disk (a "story disk", +354 clusters) | everything | - | the owner's own rule: *"Swapping back and forth every time they want to do a mission won't be practical"* (REGULUS-PLAN 16.1). Workable only if it is read at a run's START |
| A single 720KB disk (713 clusters) as the release format; the 360KB disk takes a shorter content set | everything | - | 5.25" 360KB drives (the owner's 5150) get less game |
| Not taking the RAM audit's C3b | keeps 32 clusters | MEASURED | 18KB of RAM not saved |

**The recommended shape** (the owner decides: D1-D4 in section 4): keep
ONE 360KB disk; templates plus about 60 authored missions; dialogs of
1-2 pages; text packed with LZB and PAGED; the RAM audit's Part B, C1 and
maybe C2 taken; C3b not taken. On those terms the likely case comes to
about 95KB of new disk against 79 free, so about 16KB short. That gap
closes with **LZB on the text plus dropping one title picture**, or with
about 30 fewer authored missions. RAM is left with about +40KB of margin.

### 1.5 The three biggest risks to the total

1. **The content does not fit the disk.** The owner's scale, read as
   short talks, is about twice what one 360KB disk can take. The shape of
   missions (templates or authored, dialog length) is the decision that
   moves the total most, and nobody has made it yet. It must be made
   before the first mission is written.
2. **Where the mission engine and its text LIVE.** STN (the talk engine)
   has 302 bytes idle and is being split. SHL has 937. FLT has 7. Group 1
   is 669 bytes short of a second read at the door. The topic store is
   resident and capped at one segment. A read inside a bracket is not
   allowed (REGULUS-SPEC 6.3), and on kern_mega it becomes a door. Missions
   need a new module, or the room the RAM audit's C2 frees in a run, plus a
   paging rule. Getting that wrong costs a re-plan of the memory map.
3. **Balance is structural, and slow to close.** It is not a matter of
   tuning numbers:
   - Trading cannot pay between neighbours. A station pays 75% of its own
     price and prices vary +-12%, so **0.4% of lanes (6 of 1,566, both
     directions, 20 galaxies) have any profitable good, and none reaches
     20%**. Over every pair of systems, 10.6% have any profit (MEASURED
     here, `rrship.key_prices`).
   - Heavy hulls win 10-25% of runs. Credits only drain, and 17 of 640
     runs bought an upgrade (MEASURED, the playbot's baseline).
   - Each answer waits on the owner's play.
   - Meanwhile the resident claim grew **109KB in about a day and a
     half**: 299KB at `RR_ABI` 81 to 408KB at 115 (MEASURED, REGULUS-PLAN).
     The "likely" RAM row assumes the growth slows to what the features
     below need.

---

## 2. The full inventory

### 2.0 How the costs were made

**Per-unit sizes this survey leans on** (MEASURED unless marked):

| unit | bytes | source |
|---|---:|---|
| a talk NODE (a page), structure + words | **143** average (13,868 / 97 shipped nodes; 79% words) | `rrtalk.py --check` |
| a site talk (2.2 nodes) | **351** average | `rrtalk.py --check`, SITE* |
| a parley (3-5 nodes) | **497** average | PAR* |
| a station hail set (9 nodes) | **1,347** average | STN* |
| a faction's talks (hail + parley) | ~1,845 | DERIVED |
| a met-pilot talk (draft, 2 nodes) | 304 average | `talks/drafts/met.txt` |
| a REFUSED node (draft) | 102 average | `talks/drafts/refused.txt` |
| the backstory talk (5 nodes) | 696 | STORY0 |
| a tutorial page | ~300 (TUTOR 2,404 / 8) | DERIVED |
| text packing, LZ4 (as shipped) | 57% (HAILS, 8KB) to 77% (TUTOR, 2KB): **60% assumed** for an 8KB page of mission text | `os88lz` on `build/rrgen/rrtopic*.bin` |
| text packing, LZB | 46% (HAILS) | RAM audit B3 |
| module code, LZ4 + E8 | 75-85% of image | `rrbudget` group lines (FLT 76%, NAV 84%, SHL 74%, STN 80%) |
| a feature wave's code: SITES | +3,159 image (NAV 2,505, SCR 595, STN 59), +16 bss, RUN +80, talks +1,872 | REGULUS-SPEC 22.12 |
| a feature wave's code: INTEL | +2,138 image (NAV 297, SCR 980, STN 861), +20 bss | REGULUS-SPEC 21.15.10 |
| the conversation engine | +2,228 image, +140 bss (STN) | REGULUS-SPEC 20.11 |
| a catalogue entry (store, perk) | 10 (`RRCE_SIZE`) + name and two description lines ~80 + a 16 x 16 icon 32 = **~122** | `rrshipf.inc`, `rrship.CATALOGUE`, `rrnrart.py` |
| a portrait, by adapter's pilot store | Hercules ~515, CGA ~345, mode 0Dh ~782 (stores 9,769 / 6,560 / 14,862 for 19 faces) | DERIVED from `rrbudget` |
| a song / a sting | 316-698 / 41-120 | REGULUS-SPEC 14.5 |
| a hull's model in PROPS | ~577 (the civil hauler's) | REGULUS-SPEC 11.6.2 |
| a cockpit's ops (per ship) | ~650 (CGA/VGA) / ~950 (Hercules) | the disk and RAM report 1 |

**Effort, in WAVES.** One wave is one agent session that lands one
reviewable commit: a contract, a build, a join or a fix round. Most take
1-3 hours on this branch. The yardstick is this branch's own history
(MEASURED, git log):

- SITES: 3 waves (contract 17:21, built 18:20, the INTEL join 19:10 on
  2026-12-08).
- INTEL: 2 waves.
- Conversations: 6 waves (the format, the engine, the parley,
  requirements, things, installs).
- The factions: 7 waves (F0-F6).
- The arms A0-A5 and F1: about 9 waves.
- The branch made 467 non-merge commits in four days (43 / 113 / 152 /
  159, 2026-12-05 to 08), about 15-25 waves a day with parallel agents.

**S** = 1 wave, **M** = 2-3, **L** = 4-6, **XL** = 7 or more. **The real
clock is the owner**: every area below has a design question in front of
it (section 4), and every number in the balance area waits on his play.

**Class**: **MUST** - the game's own description or the owner's stated
roadmap needs it to ship; **PLANNED** - in a plan or the SPEC, not
essential to the description; **NICE** - the owner's "maybe later", or
weighed and parked. *(inferred)* marks a class this survey assigned where
the owner has not said.

Columns of every table below: **RAM** resident claim growth (and
transient, where it differs), **disk** packed, **effort**, **risk and
unknowns**, **basis**.

### 2.A Missions: the engine (Phase 5; MUST)

**The design (2026-12-09)**: [REGULUS-MISSIONS-PLAN.md](REGULUS-MISSIONS-PLAN.md)
covers A1-A5, A7-A9 and the endgame's host. Its main points:
- missions are records in the encounter sets;
- a 10-byte log entry, with 6 slots plus 1 for the endgame;
- 80 bytes appended to the RUN block, which takes STATE to 11 KB;
- waves M1-M7.

It also has five worked missions in
[regulus-missions/](regulus-missions/), MEASURED at 5,092 bytes packed in
all.

**Today**:
- No mission exists. The station's MISSIONS row is greyed
  (REGULUS-PLAN row 17).
- The conversation ops a mission uses are BUILT: requirements, things
  granted, installs, ship upgrades (REGULUS-SPEC 20.13, `RR_ABI`
  103-109).
- A site can be PLACED by a talk (`site`, 37h, REGULUS-SPEC 22.14).
- `learn` grants intel (REGULUS-SPEC 21.15).
- The mission ops are RESERVED codes: `mission`/`mstep` 31h/32h, `note`
  2Eh, `spawn` 33h, `ifplace`/`setplace` 09h/2Dh, `branch` 34h
  (REGULUS-SPEC 20.5).
- Run state for talks is ONE WORD of flags (`RRRN_TFLAGS`, 16 flags).
- MISSION CARGO's second question on eject is built in STN; the mission
  record is not (REGULUS-SPEC 19.4).
- `MIS` was planned for slot M1 beside SHL (REGULUS-SPEC 7.4).
- The RUN block has 6 bytes before FLT's scratch (STATE idle 70). The
  saved slot record has 340 zero bytes (RAM audit A.4).

| item | missing | depends on | RAM | disk | effort | risk / unknowns | basis |
|---|---|---|---|---|---|---|---|
| A1 the contract | REGULUS-SPEC section: mission record, kinds, objectives, offers, rewards, failure, save bytes; `rrmission.py` as the normative reference (the pattern of `rrsite.py`) | D3-D6 (section 4) | 0 | 0 | S (1) | the shape decides A2-A6 | the SITES pattern |
| A2 the mission record and its state | active missions (3-4 x ~12-16 bytes), done bits (200 missions -> 25 bytes), the RUN block and the slot record | A1 | ~0.1KB of STATE (70 bytes from its KB line: the next KB is in J's rounding) | 0 | (in A3) | STATE's next KB; the slot record's room is there (340 zero bytes) | DERIVED |
| A3 the ops and the tracking | `mission`, `mstep`, `note`, `spawn`, `ifplace`/`setplace`, `branch` in the talk engine; NAV hooks for "arrived at node/site", "killed X", "docked at Y", "carrying Z"; the reward and the failure | A1, A2; STN's split (the engine is STN's) | 2.5 / 4 / 6KB | 2 / 3.3 / 5 | M (3) | `branch` must draw from the recorded stream (20.9); NAV is M2, 239 idle | DERIVED: SITES 3.2KB, INTEL 2.1KB |
| A4 the offers | stations offer missions (the MISSIONS row, a board page); a site or encounter talk offers one; offers drawn from the run's seed; mission kinds by faction and tier | A1; C (encounters) for site-given ones | 1.5 / 2.5 / 3.5KB (STN or its split part) | 1.2 / 2 / 3 | M (2) | STN has 302 idle: needs the split | GUESS: a station page ~ the detail panel |
| A5 the mission log | a page listing the active missions, their next step, the target on the map (SCR's map marks a target node or site) | A2 | 1 / 1.5 / 2KB | 0.8 / 1.2 / 1.6 | S (1) | SCR has 731 idle | GUESS: the intel page (SCR +980) |
| A6 talk PAGING | mission and encounter text read in from a pack on the disk (not the resident topic store): a talk directory (~4 bytes a talk: 500 talks -> 2KB), the read at a moment the rules allow (kern_big: a prefetch riding a dock or a lane's arrival; kern_mega: a return door, or a pack read once at the run's start), the decode into MODELS' topic window (10KB, exists) | D2 | 1 / 3 / 10KB (high: a window of its own) + transient: the window | 1.5 / 2.5 / 3.5 (code + directory) | M (2-3) | **a design decision** (D2); kern_mega's door is 2.8-4.1 s; the read rule of REGULUS-SPEC 6.3 | DERIVED: the topic window, the audit's C.0 |
| A7 templates | the mission generator: kinds x giver x target, `{PLACE}`, `{GOOD}`, `{N}`, `{FACTION}` filled from the run (the panel's `rrgal.expand` is the precedent) | A1, D4 | 0.5 / 1 / 1.5KB | 0.5 / 1 / 1.5 | M (2) | sameness; balance of rewards | GUESS |
| A8 mission definitions (data) | ~16-24 bytes a mission: kind, giver rule, objective, target rule, reward, talk ids | A1 | 0 if paged with the text; else 3-5KB | 1.5 / 2.5 / 3.5 | (in B) | - | GUESS from a site's table row and a catalogue row |
| A9 jump-fuel missions | the owner's way to make fuel rarity a choice: a fuel run (deliver to a dry station, be paid in jump fuel), a tanker's errand | A3, F1 (F2) | (in A3) | (in B) | (in B) | the playbot's stranding numbers (Q4) set how many | the owner (Q4 deferred to this) |
| **A total** | | | **7 / 12 / 23KB** | **8 / 13.5 / 19KB** | **XL: 7 / 11 / 14** | | |

Where its code goes is part of the decision. There are three choices:

- (a) a new module `MIS` in a slot of its own: the claim grows by its
  size;
- (b) in the room the RAM audit's **C2** frees in a run (SHL's title half,
  ~18KB, dead from a run's entry to its end): no claim growth, but C2 is
  a large change and needs a read at the run's end;
- (c) inside STN's split.

The table counts (a).

### 2.B Mission and encounter TEXT (MUST; the scale is the owner's)

**Today**: 19 shipped talks, 97 nodes, 13,868 bytes. The six site talks
are PLACEHOLDERS: *"placeholder words in the game's voice; the owner
writes the real ones"* (`art/talks/sites.txt`, REGULUS-SPEC 22.10). Every
topic text is a first draft (Q61). The owner's scale is about 200 missions
and encounters, about 2.5 dialogs each, so about **500 dialogs**.

| reading of "a dialog" | raw | LZ4 60% | LZB 46% | basis |
|---|---:|---:|---:|---|
| low: one PAGE (143 bytes) | 71.5KB | **43KB** | 33KB | DERIVED |
| likely: a short TALK (351 bytes: a site talk) | 175KB | **105KB** | 81KB | DERIVED |
| high: a parley-sized talk (497 bytes) | 248KB | **149KB** | 114KB | DERIVED |

- **RAM**: 0 resident if paged (A6), with 8-10KB transient in the topic
  window. Without paging it cannot fit: 72-248KB raw against 43KB left in
  the topic store's segment and 46KB of headroom.
- **Effort**: XL.
  - An agent drafts 12 talks in one wave (F1, the factions' words) or 6
    in part of one (the sites), so about **25-50 talks a wave** is a fair
    rate for templated or short ones: 500 dialogs is 10 / 15 / 25 waves.
  - If the owner writes or rewrites the words himself (Q61), his time is
    the clock, not the waves.
  - `rrtalk.py --check` holds every page to the two widths, at no cost.
- **Risk**: this is the item that does not fit the disk (1.4).

### 2.C Encounters: ships that are not a fight (MUST; REGULUS-PLAN row 22)

**Today**:
- The parley is BUILT: `AI_HOLD`, which holds, hails, then pays off or
  engages (REGULUS-SPEC 20.8, 20.12). Every faction parleys.
- A CIVILIAN site is its hail only. **The civil SHIP is a CONTRACT**: a
  spawn flag FLT honours (holding, never firing) and a second guest slot
  for "1-2" ships (REGULUS-SPEC 22.13).
- *In progress by another agent* (the brief): civil ships and spent
  sites.
- `iffuel`, `takefuel` and `givefuel` (the stranded ship that buys fuel)
  are RESERVED.
- Spawns do not come from what the system generates (the owner,
  REGULUS-PLAN 16.1: *"'what spawns' is going to depend on what the system
  generates"*).

| item | missing | depends | RAM | disk | effort | risk | basis |
|---|---|---|---|---|---|---|---|
| C1 the civil ship (**BUILT** at `RR_ABI` 116, 22.15: +1KB of claim, measured) | FLT's never-firing spawn flag (`RR_SIMVER`), traffic hulls by faction (the rows exist, REGULUS-SPEC 19.9.4) | - | 0.5 / 1 / 1.5KB (FLT 7 idle: +1KB of slot) | 0.4 / 0.8 / 1.2 | S-M (in flight) | every recording with a spawn re-recorded | REGULUS-SPEC 22.13 |
| C2 a second ship in an area | the second guest slot (1KB bss, `r3_guest` is 1,024) in all four R3D builds, a second enemy record | the owner (one big item per area) | 1 / 1.5 / 2KB (W2's slot) | 0.3 / 0.5 / 1 (R3D's deltas) | M | the frame budget (scene E already misses) | `rrbudget` R3D bss |
| C3 the seller and the stranded ship | the ops `iffuel`/`takefuel`/`givefuel`; the talk is the shop (as the CHART is, 21.15.7) | C1 | 0.3 / 0.5 / 0.8KB | 0.3 / 0.5 / 0.8 | S | - | DERIVED from an op's size |
| C4 spawns from the system | a spawn table by the system's factions, areas and danger (the zones exist, REGULUS-SPEC 21.5); civil traffic by faction | C1 | 1 / 1 / 1.5KB (NAV) | 1 / 1.2 / 1.5 | M (2) | `GENVER`, `RR_SIMVER`; the playbot's fight table refits | GUESS |
| C5 SPENT on salvage, the derelict's pod, RICH ROCK's doubled take, `SITE FOUND`, a site's own S scan | the rest of REGULUS-SPEC 22.13 | - | 0.2 / 0.3 / 0.5KB | (in the rows) | S (part in flight) | `RR_SIMVER` | REGULUS-SPEC 22.13 |
| **C total** | | | **3 / 4 / 6KB** | **2.5 / 3.3 / 5** | **M-L: 3 / 5 / 6** (one of them its contract) | | |

### 2.D Trading (MUST)

**Today** (REGULUS-SPEC 19.18):
- BUY, SELL, the recycling yard at 150% for scrap.
- Prices: an item's value x the tier's level (100-130%) +- 12% per
  station; a station PAYS 75% of its own price (`STN_NUM`).
- The intel page shows PAYS and SELLS of known nodes (21.15.4).
- `BETTER AT` and `HAUL` are *"proposed and not built"*.

**Measured here** (`rrship.key_prices` over galaxies 1-20, a market's
lowest ask against a neighbour's highest bid):
- **6 of 1,566 directed lanes (0.4%)** have any profitable good, and
  **none reaches 20%**. The median best margin is -18%.
- Over every ordered pair of systems (galaxies 1-10), **10.6%** have a
  profit.
- So "hauling barely pays" is structural. Selling at 75% of a price that
  varies only +-12% means a trade can only pay across a tier gap of three
  or more.

| item | missing | depends | RAM | disk | effort | risk | basis |
|---|---|---|---|---|---|---|---|
| D1 the price model | supply and demand: a station's goods PRODUCED and CONSUMED, by system kind and faction (the factions plan 5.6's biases: MERIDIAN buy everything, GORSE sell ore cheap, SCALLYWAGS fence, THE ORG member prices, THE FEDS tax) | D7 | 0.5 / 1 / 1.5KB (STN, NAV's key) | 0.4 / 0.8 / 1.2 | M (2) | the intel key stays the cache only if prices stay a pure function | GUESS |
| D2 `BETTER AT`, `HAUL` | the detail panel's line, the intel page's | D1 | 0.5 / 0.8 / 1.2KB | 0.4 / 0.6 / 1 | S | ~2 ms a key, 32 keys worst at a page's open (21.15.4) | REGULUS-SPEC 21.15.4 |
| D3 price memory / restocking | stock that moves when you sell (today: run records of 12 stations) | D1 | 0.3 / 0.5 / 1KB | 0.3 / 0.4 / 0.8 | S | the station run record's room | GUESS |
| D4 trade missions | delivery is a mission kind (A) | A | - | - | - | - | - |
| **D total** | | | **1.5 / 2.5 / 4KB** | **1.2 / 2 / 3.3** | **M: 2 / 3 / 4** + balance (N) | | |

### 2.E Factions: standing, refused docks, pilots met (MUST for pilots; standing *inferred* MUST)

**Today**:
- Six factions, eighteen pilots, hulls, liveries, areas, hails and
  parleys are BUILT (REGULUS-SPEC 21).
- **Standing does not exist.** `rep` (30h) and `ifrep` (0Ah) are
  RESERVED. A 6-byte table is reserved in `run_hooks` (factions plan 5.6).
- The six REFUSED nodes, the Klang's among them, are DRAFTS, not shipped
  (`talks/drafts/refused.txt`).
- The only planned standing fact is *"fired on a civil"* (the brief).
- **Pilots met**: `unlock` (35h) is RESERVED. The five meeting talks are
  DRAFTS (`talks/drafts/met.txt`, 1,521 bytes). Nothing opens them.
- Pilots 1-5 have no BACKGROUND (`rrship.PILOTS`, `bg=None`), so only
  STORY0's backstory exists.
- The station speaker is a PLACEHOLDER frame with a `?` (`rrstnpg.inc`
  361, 482; Q60).
- KRAG is enemy only.

| item | missing | depends | RAM | disk | effort | risk | basis |
|---|---|---|---|---|---|---|---|
| E1 standing | the 6-byte table, `rep`/`ifrep`, its readers (docking refused, prices, parley odds), FIRED ON A CIVIL as a fact (FLT/NAV hook), a standing line (map or licence) | C1 for civils | 0.5 / 0.8 / 1.2KB | 0.5 / 0.8 / 1 | M (2) | what standing changes is undesigned (D8) | DERIVED: two ops + readers |
| E2 the REFUSED nodes shipped | `ifrep` on every station hail's choices | E1 | 0.6KB (resident HAILS) | 0.4 | (in E1) | - | MEASURED drafts 614 bytes |
| E3 pilots met | `unlock` (~60 bytes), the meeting opened by an encounter or a mission (a rare PILOT site kind, or a mission step), the NEW RUN card unlocked | C, A | 0.1KB + 1.5KB of resident STORY (or paged: 0) | 1 | S-M (1-2) | the met talks are drafts; the owner writes or approves | MEASURED drafts |
| E4 the five backgrounds | credits and cargo per pilot, a backstory talk each (STORY1-5) | E3 | 3.5KB resident STORY (0 if paged) | 2.5 | S (content) | - | DERIVED: STORY0's 696 x 5 |
| **E total** | | | **1 / 4 / 6.5KB** (low: paged) | **1.8 / 4.7 / 6.1** | **M: 2 / 3 / 4** | | |

### 2.F Fuel F2, the arms' rest, MASTHEAD (PLANNED)

| item | today | missing | RAM | disk | effort | risk | basis |
|---|---|---|---|---|---|---|---|
| F1 **F2, running out of subspace fuel** | the `nv_sdry` hook, the interim guard; specified in WEAPONS-PLAN 12.2 | the roll (DRIFT, DISTRESS, GAS CLOUD), ADRIFT, the beacon, the TANKER (a POI kind, STN's REFUEL row in space), the pirate's fuel drop, `EVT_FUEL`, two RESULT states | 1 / 1.5 / 2KB (NAV ~0.5KB predicted, STN, SHL, text ~250 bytes) | 0.8 / 1.2 / 1.6 | M (2) | `RR_SIMVER`; Q39, Q44 | WEAPONS-PLAN 12.2 (predicted) |
|  | **BUILT 2026-12-09 (REGULUS-SPEC 17.8.2, RR_SIMVER 51, RR_ABI 128)**: the jump past the tank starts; the roll on NAV's draw; DRIFT ends the run ADRIFT (slot state 7); the GAS CLOUD fills the tank; DISTRESS's beacon brings the TANKER (a local object, STN on `RRSL_TANKER`: REFUEL 3x, SELL 50%) or the PIRATE (10-20 units at its kill). No POI kind and no `EVT_FUEL` were needed (EVT_REFIT carries the tanker's sale). Measured, before the branch's merges: NAV +609 bytes, SCR -400 (NAV-only tables out of it), STN +37, STC +63, SHL +66. The final tree, after the merges and the second guard (`nv_ftank`, `nv_galt`, `nv_atan`, `nv_lbump` and `nv_mbump` out of SCR): group 1 64,406 bytes packed (one read, 107 short of a second); TLK 14,257 (its ratchet +1: `st_tnk`); the launch claim 393 KB | | | | | | |
| F2 A4's rest | kits (no kit item exists), parts swapped, the passives' readers (WARHORN, HUSH, PRIESTHOLE, PANNIER; GLEANER's built), the 8 km scan's tiers (Q19) | each in its module; kits are items + an install | 1 / 1.5 / 2.5KB (STN, NAV, SCR) | 0.8 / 1.2 / 2 | M (2-3) | STN full until split | GUESS |
| F3 A6, the rare weapons | in the table and the simulation | CORONA's own look (R3D, all four builds), LODESTONE's round back a jump (NAV/FLT) | 0.3 / 0.6 / 1KB | 0.3 / 0.6 / 1 | S-M (1-2) | R3D's W2 slot (911 idle on the worst build) | GUESS |
|  | **BUILT 2026-12-18 (`RR_SIMVER` 85, REGULUS-SPEC 19.10.3.3, 12.7.11.2-3)**: the owner made both RARE KILL LOOT (tier 5 up, d 30: 1 in 64 a late kill; measured 27 of 100 honest runs see one), a value of 600 each; LODESTONE's round back at a lane's entry (NAV +20); CORONA's look the death burst's lines at PD_Z (FLT +97, no R3D change). SCR +1 (paid for), STN +38 (the panels' +1 A JUMP) | | | | | | |
| F4 MASTHEAD sold | `UF_LATER` keeps it out of shops (`rrship.py` 294, 324), although its effect, scan reach +1, is BUILT (21.11) | clear the flag; its price | 0 | 0 | S (a line) | balance of scan reach | MEASURED: the flag |
| **F total** | | | **2.5 / 4 / 6KB** | **2 / 3.2 / 4.9** | **M-L: 3 / 5 / 7** | | |

### 2.G Perks and the Crown Store (MUST; Q1 deferred by the owner to after missions and encounters)

Section 3 scopes the perk system. Its costs here:

| item | RAM | disk | effort | basis |
|---|---|---|---|---|
| G1 the perk system's effects (stat and rule modifiers, their readers) | 1 / 2 / 3.5KB | 0.8 / 1.6 / 2.8 | M (2-3) | GUESS: ~40-150 bytes an effect, 15-25 effects |
| G2 the catalogue's real stock (perks, upgrades, unlocks, backgrounds) | 1 / 2 / 3.5KB (SHL's title half: dead in a run, the RAM audit's C2) | 0.7 / 1.4 / 2.2 | (content in G3) | DERIVED: ~122 bytes an entry x 8 / 16 / 28 new entries |
| G3 design, content and balance | 0 | 0 | M-L (2 / 2 / 3) incl. the playbot's per-perk sweep | the factions' F0 contract wave |
| **G total** | **2 / 4 / 7KB** | **1.5 / 3 / 5** | **L: 4 / 5 / 7** | |

### 2.H The endgame: Regulus, the ending, the story (MUST; not designed)

**Today**:
- REGULUS is a stub: arriving there shows RESULT's `REGULUS`, a WIN, and
  pays 100 CROWNS (REGULUS-SPEC 18.22, galaxy plan G7).
- The DYSON SWARM backdrop is BUILT and reserved as *"Regulus' own"*.
  It is never generated (REGULUS-SPEC 11.7, `RRBD_DYSON`).
- The backstory is one first-draft talk (STORY0, *"A MAN IN THE BAR SAYS
  REGULUS PAYS ANY PILOT WHO GETS THERE"*).
- The plan's *"story beats placed onto the generated graph by a
  director"* (REGULUS-PLAN 9) is not built: *"No story director yet"*.
- The memorial screen (Q83) is not built.

| item | missing | RAM | disk | effort | risk | basis |
|---|---|---|---|---|---|---|
| H1 the design | what Regulus IS, what happens there, what a win is and pays, how the story is told (beats, a director, the pilots' arcs) | 0 | 0 | S-M (1-2) + the owner | the largest undesigned piece | - |
| H2 the Regulus system | an authored or special generated system: the dyson, its stations or none, a final encounter (a boss hull? a choice?) | 1 / 2 / 4KB (NAV, FLT) + a model 0.5-1.5KB in PROPS | 1.5 / 3 / 5.5 | M (2-3) | the frame budget near the dyson (its FULL kind measured dear, REGULUS-SPEC 6.5.1) | GUESS |
| H3 the ending | ending talks (2-3 outcomes), a win screen, credits, a song | 0.5 / 1.5 / 3KB (or read at the last lane: a door is acceptable once a run) | 2 / 4 / 6 | M (1-2) | - | GUESS; songs 316-698 bytes |
| H4 the story's beats | 3-8 beats placed on the graph (sites or missions on the critical path), their talks | 0.5 / 2.5 / 5KB if resident (0 if paged) | 0.5 / 2.5 / 5 | M (1-2) | needs A and the paging rule | GUESS |
| **H total** | | **2 / 6 / 12KB** | **4 / 9.5 / 16.5** | **L: 4 / 6 / 9** | | |

### 2.I UI, tutorial, memorial, art, sound (mixed)

| item | today | missing | class | RAM | disk | effort | basis |
|---|---|---|---|---|---|---|---|
| I1 the tutorial | 8 pages: flying, system, scanning, fighting, ship, galaxy, run, stations (TUTOR 2,404 bytes); FUEL 3 mentions, SALVAGE 2, TRADE 1, **INTEL and SITES none** (MEASURED, grep) | pages for intel, sites, salvage and pods, the fuel shortage and how to read FUEL SOLD, missions, standing (4-6 pages) | MUST | 1.2 / 1.5 / 1.8KB (resident TUTOR) | 0.9 / 1.1 / 1.3 | S (1) | DERIVED: ~300 bytes a page |
| I2 the station's speaker | **BUILT** (SPEC 21.8.1, 2026-12-09): one of the station's faction's existing faces, by the station's seed; the `?` frame only at a station of no faction | - | DONE (Q60) | 0: no new art; TLK's table and code, ~80 bytes | 0 | - | MEASURED (21.8.1) |
| I3 the memorial | a `CROWNS +n` line on RESULT | the META screen (runs, deaths, best run, pilots met) | PLANNED (Q83: maybe the Crown Store's) | 0.5 / 1 / 1.5KB (SHL's title half) | 0.4 / 0.8 / 1.2 | S (1) | GUESS |
| I4 small UI owed | the scan's `BUYS SCRAP` line, the spool marker, the Hercules map's KNOWN SYSTEMS column, VGA tier colours, marking several hold cells | each | PLANNED | 0.8 / 1.5 / 2.2KB | 0.6 / 1.2 / 1.8 | M (2) | REGULUS-PLAN *Owed* |
| I5 sound | `title`, `combat`, `system`, `jump`, `lane`, `station` and 5 stings | a Regulus or ending song (~600), a mission-complete sting (~100), a salvage sound, THISTLE's cue and the utility lamps' (Q14, Q15) | PLANNED | 0.5 / 1.5 / 2.5KB (SND: 649 idle) | 0.4 / 1.2 / 2 | S (1) | REGULUS-SPEC 14.5 |
| I6 Skirmish | any of 8 classes against an enemy by tier | what "complete" is is undefined: choosing the enemy's faction and hull (22 rows fly), a backdrop | NICE *(inferred)* | 0 / 0.3 / 0.5KB | 0 / 0.3 / 0.5 | S | GUESS |
| I7 save and CONTINUE edges | built; v11 refuses older saves | kern_mega's deferred write (with the RAM audit's B1); a miss on a machine whose disk is really out (never run); a policy for saves across versions at the release | MUST | 0 / 0.2 / 0.5KB | 0 / 0.2 / 0.5 | S (1) | REGULUS-PLAN *Never run*; RAM audit B1 |
| **I total** | | | | **3.8 / 8 / 13.7KB** | **3.2 / 7.6 / 13** | **L: 4 / 6 / 8** | |

### 2.J Contingency

The resident claim grew 109KB from `RR_ABI` 81 to 115 (MEASURED). Much
of that was deliberate (the two groups, the composer's home +18KB, the
pilot store 15KB, the topic store). Fixes, polish and each slot's rounding
to a KB will add more. **3 / 6 / 12KB of RAM and 2.5 / 5 / 10KB of disk**
(GUESS: about 15% of the new code, plus half a KB for each of about six
slots touched).

### 2.K Performance (PLANNED; Q47-Q78)

No bytes are costed here: each lever is a byte trade the owner has been
asked about. The open frames (MEASURED, REGULUS-PLAN):

- a nebula misses 15 fps on every adapter;
- the dock approach misses on Hercules, by 2k cycles;
- a fight in front of a planet runs 8-11 fps (no three levers fit it);
- the gate passage runs 5-7 fps (accepted);
- the viewfinder's first frame is 1.4-1.6M cycles.

The open screens:

| screen | measured | budget |
|---|---|---|
| a run's entry | 4.0 / 6.1 / 6.0 s (CGA / Hercules / VGA) | - |
| the front screen's open | 417-623 ms | ~300 ms |
| the inventory's open | ATLAS about twice its budget | 300-500 ms |
| NEW RUN's pages | 0.70-1.28 s | 0.3-0.8 s |
| the galaxy map's worst step | 210 / 225 / 294 ms (mean 57-71) | - |

The game's own rules (Part 5 of PERFORMANCE.md) also apply to every new
screen: the mission board, the log and paging's read.

**Effort M-L, 2 / 4 / 6 waves**: one measured round per lever group,
taken in the final pass.

### 2.L Memory work (MUST if the rest is to fit)

| item | saves | effort | basis |
|---|---|---|---|
| RAM audit Part B: B1 SHL's black-box buffer (6), B4 MODELS derived (4), B5 X1's row (1), B7 the demo's recording packed (2), B3 topics packed (6, 8 with LZB), B2 the adapter's block (8), B6 NAV + SCR as one module (4) | **~31KB** (25 measured/exact, 6 estimated) | S x4, M, L, L | the RAM audit, D.1 |
| C1 the chosen save slot and the heads | 6KB (CONTINUE +0.5 s) | M | the RAM audit, C |
| C2 SHL's title half out of M1 in a run | ~10KB off the claim, or ~18KB of in-run room for MIS | L | the RAM audit, C (estimated) |
| C3b pre-composed cockpits | 18KB of RAM **for +32 clusters of disk**: NOT recommended here | M-L | the RAM audit, C |
| STN's split (in progress) | no claim change by itself; the room missions and the talk engine need | (in flight) | REGULUS-SPEC 21.15.10 |
| the 32KB margin under the ceiling | 32KB, kept by the owner's own measure of free heap | - | REGULUS-SPEC 2.3: not proposed |

Area L counts as **-25 / -31 / -37KB** of claim. That is Part B's 31,
minus or plus its estimated part, and the 1.4 table shows C1 and C2
separately. **Effort 3 / 5 / 8 waves.**

### 2.M Tests and tools (MUST)

- **The playbot** (`tools/rrplay.py`) has no model yet of missions,
  encounters, sites, intel, trading, debris-field salvage, wreck pods,
  ejects, the Crown Store, or fleeing an interception (REGULUS-PLAYBOT,
  *Known gaps*). Each mechanic needs its decision point (that document's
  five steps) **in the same wave as the mechanic**, or balance has no
  instrument. GUESS: +1 wave in four on the mechanic waves; already
  counted inside each area's waves as half a wave.
- **Stale or failing**:
  - `rrsongguest.py modes` fails;
  - the R3D/`rrrender` dust disagreement after two YAWs is not
    investigated;
  - the plans' row names are stale against `tests/suite.py`;
  - `rrship.box_lines` is dead.
- **Never built**: K1 (the shared symbol helper), locked playback and
  `RRBENCH.TXT` (Q82).
- **Never run**: the H9 final pass (the regulus soak union of 42 named
  rows, the 25 `t_regulus_*` unit modules, `test-full`), and a whole
  15-minute bracket.
- **Effort 3 / 4 / 6 waves**, with the final pass's emulator time on top.

### 2.N Balance (MUST)

The playbot's first baseline (REGULUS-PLAYBOT, 640 runs, the scripted
pilot):

| result | figure |
|---|---|
| careful wins: LANTERN, PILGRIM, MAGPIE, CORSAIR | 77-88% |
| careful wins: WREN | 42% |
| careful wins: ATLAS, MASTIFF | 10-25% |
| WREN galaxies unwinnable on fuel, with perfect play | 8% |
| WREN stranded, reading only the map | 23% |
| runs that bought an upgrade | 17 of 640 |
| per run, mean | spend ~260 CR on rearm and repair against 839 CR earned from sales |

On top of that, about 40 balance questions are open in
REGULUS-OPEN-QUESTIONS (Q9-Q110, *Balance*), every one built on numbers
*"INVENTED for the play test"*.

**Effort 3 / 5 / 8 waves** of playbot sweeps and fixes, plus the owner's
play test as the calibration (*"the owner's own play is the
calibration"*). It cannot start before A, C and D exist (Q4: *"Current
balance of getting to regulus thus barely matters, until we have those
systems"*).

### 2.O Docs, manual, installer, release, hardware (MUST)

| item | today | missing | effort |
|---|---|---|---|
| the manual | a SHORT page (`tools/guide/manuals/REGULUS_O88.md`, 37 lines) | the full page (Q184) | S |
| the installer and release | `regulus*.img` in `$(SHIPIMGS)`, the live media, the zip, the Setup catalogue (Q70, Q121) | **the Setup wizard's install and the release zip never exercised**; the Install manual's entry; CLAUDE.md *Keep the installer current* | S |
| kern_mega | runs on VGA in both brackets (Bochs, 2026-12-08) | CGA, Hercules and EGA on 86Box's mr286, `regulus-lane` on kern_mega's disks, a 286 with 640KB alone (Q80); every new module checked in both brackets | S-M |
| real hardware | nothing has ever run on a physical machine | a field run on the owner's 5150 (Hercules beside CGA, the machine the RAM audit's B2 binds on); an EGA; the disk-out miss | the owner's time (docs/FIELD-MACHINES.md) |
| the diary | entries to 2026-12-08; no pictures in the repository | its pictures | S |

**Effort 2 / 3 / 4 waves** plus the field run.

---

## 3. The perks: what exists, and what a real perk system needs

**The prototype** (`tools/rrship.py` `CATALOGUE`, REGULUS-SPEC 15.10).
The code says of itself: *"EVERY NAME, PRICE AND EFFECT BELOW BUT THE
CLASSES' UNLOCK PRICES IS A PLACEHOLDER."*

| page | entries | effect op |
|---|---|---|
| PERKS (picked per run, one slot each) | IRON HULL (a HAUBERK fitted, 250), FLARE RACK (a QUIVER, 150), STEADY BEAM (a SQUIRE, 300), MANTLE (350), WIDE HOLD (a PANNIER, 200), NEST EGG (+300 credits, 200) | `OP_UTIL` (a utility fitted at the start) or `OP_CREDITS`. An assertion allows NO other op for a perk |
| UPGRADES (permanent, the slot's) | JUMP TANK I-IV (+10 jump fuel each, 150-600), PERK SLOT 2 (300) and 3 (700), STARTER PURSE (+250 credits, 200) | `OP_JTANK`, `OP_PSLOT`, `OP_CREDITS` |
| SHIPS | the eight classes' unlocks | `OP_CLASS` |

The framework is BUILT:

- META's `perks_owned` (a DWORD: **at most 32 perks**), `perk_slots`
  (1-3) and `store` (the jump tank's level, upgrade flags).
- The run's picks: `run_perks`, 3 bytes and the tank level.
- The combined buy-and-pick pages, with greying of a utility perk a hull
  has no free slot for (KITE, LANTERN: `NO FREE UTILITY SLOT`).

So today **a perk is a free utility or some credits**. Two of eight hulls
cannot take four of the six. No perk changes a rule.

**What a real perk system needs** (scoped, not designed):

1. **Design questions for the owner** (section 4, D12-D14):
   - What a perk IS: a passive modifier, an ability with a key, a rule
     change, a trade-off?
   - Its axes: combat, economy, fuel and navigation, information, social
     and standing, the run's rules.
   - How many: 16-24 is a common roguelite count, and META allows 32.
   - How one is gained: CROWNS only, or also from missions, pilots met
     and achievements.
   - Does each pilot have a signature perk?
   - Do perks level?
   - How do perks and permanent UPGRADES differ (today: a perk is per run
     and takes a slot; an upgrade is forever)?
2. **Data**: a catalogue row each (~122 bytes with its words and icon,
   DERIVED). 24 perks are about 2.9KB in SHL's title half, which is dead
   during a run (the RAM audit's C2).
3. **Code: new effect ops**, each read where its rule lives:
   - **stat modifiers**, applied in the derived ship. `rrderive.inc` is
     assembled into FLT, SHL and STN, so each costs three times
     (RAM audit A.5) unless the derivation is made one service first;
   - **economy**: prices, sale rates, repair (STN);
   - **navigation**: fuel use, interception odds, scan reach (NAV, SCR,
     `rrgal`);
   - **salvage yield** (FLT, NAV);
   - **social**: parley demand, standing (the talk engine);
   - **once a run**: a REPRIEVE (FLT, NAV, SHL).
   GUESS: 40-150 bytes an effect.
4. **UI**: the pages exist. A perk's effect shown in a run (the licence
   card, or the inventory's SHIP tab), a reason when it greys, its icon.
5. **Save**: `run_perks` and META exist. Perk LEVELS or more than 32
   perks need META bytes (the slot record has the room: 340 zero bytes).
6. **Balance hooks**: the playbot reads `rrship.new_run` exactly today.
   Each effect needs its knob, and a sweep "this perk vs none" over the
   classes is the measure. CROWNS' earning rate (the META award, 18.22)
   and the store's prices are the other half.

**Order**: after A (missions), C (encounters) and E (standing), as the
owner asked (Q1). Many good perks act on those systems.

---

## 4. The roadmap

### 4.1 The design decisions that gate whole areas

Each has a recommended default. Where it differs, the owner's word
replaces it. These are not in REGULUS-OPEN-QUESTIONS yet; the 84 already
open there (balance, performance, details) are not repeated.

| # | decision | gates | recommended default |
|---|---|---|---|
| D1 | **The content's disk policy**: one 360KB disk for everything, at what content scale? | A, B, H, every byte | ONE 360KB disk; size the content to it (about 60 authored missions and templates; 1.4); 720KB is not the answer for the owner's own 5150 |
| D2 | **Where talk text lives**: resident (today) or PAGED, and when a page is read (kern_big's prefetch at a dock or a lane's arrival; kern_mega's door, or the whole pack at a run's start) | A6, B, H4, E4 | PAGED for missions, encounters and story; read at a lane's ARRIVAL (a natural pause) on kern_big; kern_mega reads a run's pack at the start door. HAILS, PARLEY, TUTOR and STATION stay resident |
| D3 | **What a "dialog" is, and its length** | B | one talk of 1-2 pages (at most ~300 bytes) |
| D4 | **Authored or templated**: how many missions are written, how many generated | A7, B | ~60 authored (story beats, pilots met, faction arcs); ~20 templates for the rest |
| D5 | **The mission kinds for 1.0** | A1 | deliver, fetch from a site, bounty, rescue (distress), a fuel run, survey (intel). Escort deferred: it needs a second ship in the area (C2) |
| D6 | **How many missions at once; givers** | A2, A4 | 3 active; stations (the MISSIONS row) and site or encounter talks |
| D7 | **The trading model** | D | goods produced and consumed by system kind and faction (factions plan 5.6). The sale rate raised so a neighbour's haul pays 15-30% on about a quarter of lanes |
| D8 | **Standing**: what it changes | E | 6 bytes (one a faction), moved by missions, kills and firing on civils. Refused docking low, better prices high, parley odds |
| D9 | **Regulus and the ending**: what it is, what a win is | H | an authored REGULUS system round the dyson; one final encounter; an ending talk with 2-3 outcomes; the win pays CROWNS and unlocks something visible |
| D10 | **The story's beats** | H4 | 3-5 beats along the critical path, placed as sites or missions by the run's seed (the plan's "director", small) |
| D11 | **How a pilot is met** | E3 | a rare PILOT site or encounter by faction, and a mission reward; once met, on the NEW RUN card for good |
| D12 | **What a perk is** | G | a per-run passive on stats OR rules, 16-24 of them, 3 slots, bought with CROWNS; one signature perk a pilot |
| D13 | **The Crown Store's stock** (Q1) | G | WEAPONS-PLAN 12.4's candidates, jump tank first (as built), a third utility slot, backgrounds |
| D14 | **Perk levels** | G save | no levels for 1.0 |
| D15 | **The station speaker's portrait** (Q60) | I2 | DECIDED by the owner (2026-12-09): a face from the faction's existing art, picked per station - BUILT, SPEC 21.8.1, no new art and no store bytes |
| D16 | **The RAM audit's levers**: Part B, C1, C2; C3b | L | B (all) and C1 yes; C2 only if MIS takes its room; **C3b no** (disk) |
| D17 | **The first-person mode**: formally out? | disk, RAM | out of 1.0. It needs 45-61KB packed and 99-121KB of RAM (the FPS memory report), and the disk cannot hold it with missions |
| D18 | **Saves across versions** at release | I7 | refuse older versions (as now) until 1.0; from 1.0, bump only with a migration |
| D19 | **Skirmish: what is "complete"** | I6 | add choosing the enemy's faction and hull; nothing else |
| D20 | **F2 as specified** (WEAPONS-PLAN 12.2) | F1 | yes, after encounters (the tanker shares the civil ship's rules) |

### 4.2 What must come before what

```
in flight now: STN split | RAM Part B (B1 B4 B5 B7) | civil ship + spent sites
        |
D1-D6 decided --> A1 missions contract --> A6 paging --+--> A3 ops+tracking --> A4 offers, A5 log --> A7 templates
                                                       |                                         |
C1 civil ship --> C3 seller/stranded, C4 spawns --+    |                                         v
        |                                         +----+--> E1 standing --> E2 refused   B mission CONTENT waves
        +--> F1 (F2: tanker)                      |                                         |
D7 --> D1 prices --> D2 BETTER AT / HAUL ---------+--> E3 pilots met, E4 backgrounds         |
D9-D10 --> H1 design --> H2 Regulus, H3 ending, H4 beats (needs A6) ------------------------+
                                                                                            v
                                                                            FEATURE COMPLETE
                                                                                            |
D12-D14 --> G perks + Crown Store --> N balance (playbot per mechanic) --> K performance --> BALANCED
                                                                                            |
O manual, installer, kern_mega mr286, H9 final pass (soak union + test-full), the 5150 --> RELEASED
```

**Can run in parallel**:

- Once A1 exists: A, C, D and F in four lanes. Their modules overlap only
  at STN, so the split must land first.
- I1, I3, I5 and the art at any time.
- Memory work L beside everything. B6 (NAV + SCR) should wait for the
  encounters' NAV changes.

**Serial**:

- the paging rule (D2) before the first mission talk is written;
- STN's split before A3 and A4;
- perks after missions (the owner's Q1);
- balance after A, C and D;
- the final pass once, last (CLAUDE.md's testing rule).

### 4.3 A suggested sequence of waves

| stage | waves (likely) | what lands |
|---|---:|---|
| 0. In flight | (counted elsewhere) | STN split; RAM Part B's small four; civil ship and spent sites |
| 1. Decisions | 0 waves, the owner | D1-D11 (one sitting with mock-ups: a mission offer page, a log page, the paging moment) |
| 2. Contracts | 2 | the missions contract (A1) with paging (D2) and the template format; the encounters' and trading's contract additions |
| 3. Engines, four lanes | 24 | A3-A7 (10); C1-C5 (4); D1-D3 (3); F (5: F2 after C1); E1-E2 (2) |
| 4. Content I | 7 | the first 20-30 authored missions and the template texts; the site talks' real words (5); pilots met (E3, E4: 1); tutorial pages (I1: 1) |
| 5. Endgame | 7 | H1-H4 (6); the Regulus song; the memorial (I3: 1) |
| 6. Content II | 10 | the rest of the authored missions and encounters, to the disk's line |
| **FEATURE COMPLETE** | **~50** | |
| 7. Perks and the store | 5 | G |
| 8. Balance | 9 | playbot sweeps per mechanic (N: 5); the playbot's new decision points and the stale rows (M: 4); the owner's play test |
| 9. Performance and memory | 9 | K's levers (4); RAM audit B2, B3, C1, C2 if MIS wants it (L: 5) |
| **BALANCED** | **~23 more** | |
| 10. Release | 7 | the manual, the installer exercised, kern_mega on mr286, the final pass (the soak union, `test-full`) (O: 3); the UI owed, sound, the speaker's face, save edges (I: 4) |
| + the field run | the owner | the 5150 |
| **RELEASED** | **~80 waves in all (likely)** | |

---

## 5. Totals

| | low | likely | high | basis |
|---|---:|---:|---:|---|
| **RAM needed** (claim growth, every area but L) | 26KB | 50KB | 90KB | DERIVED and GUESS (section 2) |
| RAM headroom now / after Part B / after B + C1 + C2 | 46 / 77 / 93KB | | | MEASURED / DERIVED (the RAM audit) |
| **RAM margin after Part B** | **+51KB** | **+27KB** | **-13KB** | DERIVED |
| **disk needed** (packed, every area) | 70KB | 156KB | 231KB | DERIVED and GUESS |
| ... of which mission and encounter TEXT | 43KB | 105KB | 149KB | DERIVED from MEASURED talk sizes |
| disk free now | 79KB (79 clusters) | | | MEASURED |
| **disk margin** | **+9KB** | **-77KB** | **-152KB** | DERIVED |
| disk margin, likely, with the recommended shape (templates, ~60 authored, 1-2 page dialogs) | | about -16KB, closed by LZB on the text and one title picture | | DERIVED |
| **waves** | 52 | 80 | 116 | the branch's history as the yardstick |

**The three biggest risks**: the content's size against one 360KB disk;
where the mission engine and its paged text live, in a memory map whose
busiest modules are at their slots' edges; and balance that is structural
(trading cannot pay between neighbours, credits only drain) and bound to
the owner's play. Section 1.5 has each with its number.

**What this survey did not do**:

- No emulator was booted. Every time quoted is the SPEC's or a report's.
- No row of the suite was run beyond `make`'s fast tier.
- The talk-paging read's cost is PREDICTED from the owner's ~400 ms an
  `int 13h` call and the RAM audit's 2.8-4.1 s kern_mega door.
- The trading figures are `rrship`'s reference model over 20 and 10
  galaxies, not a play.
