# Regulus Run: what is claimed against what is built (2026-12-09)

**A dated MEASUREMENT of one tree, not a plan.** It answers the owner,
2026-12-09: *"we're starting to hit a lot of the 'the agent didn't actually
finish it, and we didn't catch that and get it actually done' ... we need to
identify these and clean them up"*, and *"I would not trust plan docs"*. So
the CODE is the only evidence here. Every claim was collected from
REGULUS-SPEC, the Regulus plans, REGULUS-OUTSTANDING, the diary, the
branch's commit messages and the owner's own messages in this session's
transcript, and then looked for in `apps/regulus/`, the generated tables in
`build/rrgen/` and the `tools/rr*.py` references the guest is held to.

Tree: `claude/space-combat-sim-plan-ghcnlx` at `40eff06e4` (`RR_ABI` 124),
built with `make` (fast tier 56 passed). One MartyPC boot was made to look
at one finding, LAND on a planet (section 3), using a scratch script built on
`tests/regulushailarr.py`'s steps. No soak row ran, and nothing in the game
was changed.

**Two of the owner's three reports are being fixed by other agents now
and are listed here only**: the dockmaster's `?` box and the out-of-SUB-fuel
events. The third, the station that never hailed an arrival, was fixed at
`3f26bea69` and is checked below.

## Summary

| class | count |
|---|---:|
| BUILT AND REACHABLE (claims checked and true; the notable ones are listed) | 21 |
| PARTLY BUILT: what the player is told is more than what happens | 8 |
| BUILT BUT UNREACHABLE OR DISCONNECTED | 9 |
| STUB OR PLACEHOLDER | 6 |
| NOT BUILT (and documented as not built) | 14 |
| DOC SAYS NOT BUILT (or describes an older state), BUT IT IS | 8 |

**The top findings a player would hit:**

1. **PANNIER does nothing.** Every station's OUTFIT sells it (600 CR,
   shop tier 0), and NEW RUN sells it as the perk **WIDE HOLD** (200
   CROWNS). Both say *"2 MORE HOLD CELLS"*. No code adds a cell: the hold
   is the class's mask alone, on the host and the guest.
2. **WARHORN and HUSH do nothing.** Both are sold everywhere. They say *"MORE
   / FEWER FIGHTS FIND YOU, THE ODDS X5/4 (X3/4)"*. NAV's interception roll
   reads the zone's danger and nothing else.
3. **Planets that offer LAND lead to a stub.** About 40% of generated planets
   offer `ENTER: LAND <name>`, and 72% of systems have at least one (5
   galaxies measured). Enter opens wave N1's placeholder, `LANDING NOT YET
   AVAILABLE`. No plan, survey or Owed list names this.
4. **DERELICT and RICH ROCK sites are listed as HIGH VALUE but pay like an
   ordinary wreck or belt.** The derelict has no guaranteed pod and the rich
   vein does not pay double. This is known and owed (REGULUS-SPEC 22.13). The
   scan word still promises the difference.
5. **Four utilities have their effects built but cannot be obtained in a
   run:** GOVERNOR, TUSK, REPRIEVE (all loot-only), and MASTHEAD (`UF_LATER`,
   never sold). Nothing drops, grants or sells them. MASTHEAD is the
   owner's *"three [scan lanes] if it also has the utility scanner"*, so
   that request is unreachable. A fifth, PRIESTHOLE, is loot-only and its
   effect is not built either.
6. The two being fixed now: the dockmaster's `?` portrait, and SUB fuel
   running out, which still goes through F1's stopgap.

**Stranded work:** none for Regulus. Every agent worktree branch is merged
into the Regulus branch. Four local prototype branches hold one commit each,
deliberately unpushed (below). One worktree (`ram-d`) has uncommitted
edits, and its agent appears to be still working.

---

## 1. PARTLY BUILT: the player is told more than happens

Most player-visible first.

| what | where claimed | verdict | evidence | fix size | test would catch? |
|---|---|---|---|---|---|
| **PANNIER: "2 MORE HOLD CELLS"** (sold, and the NEW RUN perk WIDE HOLD) | `rrship.UTIL_DESC` (the item's detail text); `CATALOGUE` perk WIDE HOLD *"TWO MORE CELLS IF THE HULL HAS ROOM"*; SPEC 5.2/12.7 *"PANNIER +2 cells"*; WEAPONS-PLAN A4 *"the passives' derive terms (PANNIER...)"* | **ITEM AND SHOP BUILT, EFFECT NOT.** It is sold at every tier and fits. The cells are computed only in `util_terms`, and nothing calls that for `cells`. | `tools/rrship.py:315` (row, no `UF_LATER`), `:3309-3311` (`shop_utils` sells it), `:712-713` (perk), `:4671` (text), `:1153` (computed), `:2179-2182` and `:2296` (the hold uses the class `mask` only); `util_terms` callers: `rrgal.py:2497` (sensor), `rrplay.py:779` and `rrship.py:2519` (salvage). The guest has no PANNIER reader: `RRSH_UTIL` is read only in `rrderive.inc` (HAUBERK, QUIVER, SQUIRE, REPRIEVE), `rrpod.inc:418` (GLEANER), `rrgmap.inc:1671` (MASTHEAD), `rrstnc.inc:1140`, and the fence | medium: the hold mask widened by class (STN's hold, the pod pick-up, `hold_put`/`room`, the save fence, the playbot) ~200-350 bytes, `RR_ABI`; or the honest small fix: `UF_LATER` on PANNIER and the perk withdrawn (~0 bytes) | no: no test names PANNIER |
| **WARHORN / HUSH: "MORE / FEWER FIGHTS FIND YOU"** | `UTIL_DESC` (`THE ODDS X5/4`, `X3/4`); SPEC 12.7 (*"WARHORN odds x5/4; HUSH x3/4"*); WEAPONS-PLAN A4 *"NAV's HUSH and WARHORN"* | **ITEM AND SHOP BUILT, EFFECT NOT.** NAV's decision 1 compares a draw with the zone's danger, and nothing scales it. | `tools/rrship.py:313-314` (sold: no flag, tier 0), `:1156-1157` (computed, never read); `apps/regulus/rrnav.asm:2272-2281` (`.roll`: `nv_zone` -> `nv_draw` -> `cmp al, [NP_W3]`, no utility); the playbot's interception (`rrnav.Jump`) has no odds term either | small-medium: NAV scales the danger byte by a class-and-slot table ~40-80 bytes; `RR_SIMVER` (a tick change: recordings remade) and `rrnav.nav_tick` | no |
| **DERELICT: "a POD every time" / RICH ROCK: "the MINE take, doubled"** (HIGH VALUE kinds) | SPEC 22.2's kind table; the owner's *"high value points of interest"* (2026-12-08) | **PARTLY.** The sites generate, show, scan as `DERELICT SHIP` / `RICH ORE` and are SPENT at the take, but the take is a plain WRECK's or BELT's. This is known and owed (SPEC 22.10, 22.13). | `tools/rrship.py:2648-2673` (`work_take`: no site kind, `work_units(kind, ...)` by POI kind only); `tools/rrsite.py:96-98` (both generate, weights 3/2-3) | small: the site's kind into the take's units (x2) and a pod flag ~40-80 bytes SCR; no `RR_SIMVER` (SCR's take) | no |
| **Talk grants of weapons, parts, utilities; install or hold; `SHIP FULL`; ship-upgrade grants** (the owner, 2026-12-08: *"moreso for grants, that will be how missions end up giving them"*) | SPEC 20.13, 20.13.2; commits `3c7149926`, `0759df9b5` | **ENGINE BUILT, NO CONTENT.** The guest ops exist, but no shipped talk gives a weapon, part or utility, or uses `upgrade`. Only `give JFUEL`/`LUXURIES`/`FOOD` and `givecr` ship. Reachable only by the rows' test talks. | `tools/rrtalk.py:163, 179` (guest True); a census of `apps/regulus/art/talks/*.txt`: `give` x4 (JFUEL, LUXURIES, FOOD), `upgrade` x0 | content (with missions) | yes for the engine (`regulustalk`), not for content |
| **Civil ships** (the owner, 2026-12-08: *"go ahead with them"*) | SPEC 22.15 | **BUILT for one ship at a TRAFFIC or CONTACT site.** Not built: *"1-2"* ships (the second guest slot), a civil hail on the message line, civil traffic anywhere but a site, and any reader of the "fired on a civil" fact. | `tools/rrnav.py:894-933` (`CIVIL_SHIPS`, `civil_spawn`); SPEC 23697-23700 (`RRRN_CIVF`: *"nothing reads the byte yet"*), 23746-23748 | medium per item | partly (`t_regulus_*` for the spawn) |
| **The playbot plays "fully"** (the owner, 2026-12-08: *"it will move through systems ... gathering fuel"*) | REGULUS-PLAYBOT.md | **PARTLY.** It flies no sites, so no FUEL CACHE, STASH, DEPOT or DERELICT. It buys no CHART and learns no intel. Its stranding and credit numbers therefore leave out the ways the game now has to get fuel and goods. Documented in its own docstring. | `tools/rrplay.py:769-774` (*"the bot's systems carry no sites yet (rrplay flies to none)"*); `docs/REGULUS-PLAYBOT.md:60` | medium: a `site` decision point and the intel/chart buy | n/a |
| **The tutorial covers the game** | SPEC 19.11; the owner asked for the fuel shortage in it (done) | **PARTLY.** Its 8 pages say nothing of sites, intel, beacons and charts, mining, pods, civil ships, factions or parleys, or the market. Salvage and hails get one line each. | `apps/regulus/art/topics/tutor.txt` (a word census: PARLEY 0, FACTION 0, POD 0, MINE 0, CHART 0, INTEL 0, BEACON 0, SITE 0, CIVIL 0, MARKET 0) | small: 3-5 pages, ~300 bytes each, resident TUTOR | no |
| **System features have effects** (the owner: *"Hazards/things in the system currently have no effect, right? We could give them one"*) | SPEC 21.10 | **3 of 9 BUILT** (NEBULA more interceptions, ROCK FIELD fewer, PULSAR jams scans). The other six (binary, black hole, ringed/moons, comet, derelict, shattered) are "proposed, not built". The SPEC is accurate. | SPEC 22202-22240 | per feature, small-medium | `t_regulus_galmap` for the three |

## 2. BUILT BUT UNREACHABLE OR DISCONNECTED

| what | where claimed | verdict | evidence | fix size | test would catch? |
|---|---|---|---|---|---|
| **MASTHEAD: +1 galaxy scan lane** (the owner: *"one base, two for the one special ship, or three if it also has the utility scanner"*) | SPEC 21.11 (`scan_reach`); `t_regulus_galmap` holds the guest's reach with a MASTHEAD | **EFFECT BUILT, ITEM UNREACHABLE.** It is `UF_LATER`, so no shop sells it. It is not a perk, not loot, not a class's stock, and no talk grants it. | effect: `apps/regulus/rrgmap.inc:1662-1677`, `tools/rrgal.py:2497`; unreachable: `tools/rrship.py:324` (`flags=UF_LATER`), `:3309-3311` (`shop_utils` excludes it) | **one line**: drop `UF_LATER`, keep the price (REGULUS-OUTSTANDING F4) | the effect yes (`t_regulus_galmap:768-785`), the reach no |
| **GOVERNOR, TUSK, REPRIEVE** (taken in A3u, effects in the tick) | WEAPONS-PLAN 8 (*"loot"*, *"loot (rare)"*); SPEC 12.7 | **EFFECTS BUILT, NO SOURCE IN A RUN.** `UF_LOOT` keeps them out of shops. A kill's pod drops only WEAPONS. Salvage yields SCRAP or ROCK only. No class carries them as stock, no perk fits them, and no talk grants them. | effects: `tools/rrsim.py:3574` (GOVERNOR), `:3623` (REPRIEVE), `UT_TUSK`; no source: `tools/rrship.py:316,321,323` (`UF_LOOT`), `:2419-2430` (`kill_drop` returns a weapon id only), class stock `:375-425` (COURSER, THISTLE, FETCH, GLEANER only) | small: a utility branch in `kill_drop` (or a derelict's RARE PART table, SPEC 22.13) ~40-100 bytes FLT/SCR, `RR_SIMVER` | no |
| **CORONA and LODESTONE** (the rare weapons) | WEAPONS-PLAN A6; `WF_RARE` *"a mission chain's reward"* | **IN THE TABLE AND THE SIMULATION, UNREACHABLE.** There are no missions and no talk grants them. Their own looks (A6) are not built. This is documented. | `tools/rrship.py:110, 170, 173`; `shop_weapons` `:3304-3306` | with missions | n/a |
| **Five PROPS models shipped and drawn by nothing**: rock3 (20), freighter (26), lancer (27), corvette (28), the pod prop (29) | REGULUS-PLAN *Owed* (*"2,754 bytes of the PROPS part"*) | **DEAD DATA, RESIDENT.** No spawn row, civil row or generator names them. The civil ships use liner, bulker, mattock and the rest. RAM is now the tight resource. | `build/rrgen/rrprops.txt` (ids 20, 26-29: 543+572+476+604+559 = 2,754 bytes); `tools/rrsim.py:1515-1518` (`SHIP_NAMES`: none of them); `tools/rrgal.py:215-219` (rock3 over the cost ceiling) | small: drop them from `rrmodel props` (MODELS -2.7KB), or give them a use | no (`rrbudget` counts the bytes, not their use) |
| **"Fired on a civil" (`RRRN_CIVF`)** | SPEC 22.15.4 | **WRITTEN, NEVER READ.** Documented: *"No reputation is built and nothing reads the byte yet"*. | SPEC 23692-23700 | with standing (E1) | n/a |
| **The faction relations table** (2 allied .. -2 war) | SPEC 21 | **DATA, NO READER.** Documented. | SPEC 21835-21838 | with standing | n/a |
| **CRATE, "SEALED: DELIVER IT", and the eject's MISSION CARGO question** | SPEC 19.4 | **AN ITEM AND A QUESTION WITH NO SOURCE.** No kill, site or market yields a CRATE, because missions do not exist. | `tools/rrship.py:593, 2399` (`KILL_ITEMS` has no CRATE), `:4689`; `apps/regulus/rrstnpan.inc:1009` | with missions | n/a |
| **The pilots' NEW RUN cards 1-5** (BRAKA, ODA, MOREL, TALIA, ISKRA) | the owner: *"We'll meet and unlock playable pilots during the game"*; SPEC 21.6 | **CARDS, FACES AND PERKS BUILT; THEY CANNOT BE UNLOCKED.** `unlock` (35h) is RESERVED, and `pilot_met` needs a background that is `None` for all five. The meeting talks are drafts. Documented. | `tools/rrship.py:822-829`, `:836-837`; `tools/rrtalk.py:177`; `art/talks/drafts/met.txt` | S-M (REGULUS-OUTSTANDING E3) | n/a |
| **REFUSED station nodes and standing ops** (`ifrep`, `rep`) | factions plan 5.6 | **DRAFTS ONLY.** Documented. | `tools/rrtalk.py:171, 187`; `art/talks/hails.txt:17` | M (E1, E2) | n/a |

## 3. STUB OR PLACEHOLDER

| what | where claimed | verdict | evidence | fix size | test would catch? |
|---|---|---|---|---|---|
| **LAND on a planet** | `rrnav.INTERACTIONS` (`'LAND'`, `IH_DOCK`); the generator gives `IA_LAND` to a planet under radius 80 that fails a coin flip | **STUB, PLAYER-VISIBLE, IN NO LIST OF OWED WORK.** Arrive at such a planet and the line offers `ENTER: LAND <NAME>`. Enter opens wave N1's placeholder screen, `LANDING NOT YET AVAILABLE`. A run's station is the only `IH_DOCK` with a real screen (`nv_dstn`). Measured over galaxies 1-5: 167 of 422 planets are `IA_LAND`, and 100 of 139 systems have one. **Seen on the glass** (MartyPC, `os8088_xt_vga`, NEW RUN 2A17): the FIRST system has three such planets (POIs 1, 3, 5). A jump to DUNOS reads `ENTER:LAND DUNOS`. Enter opens mode DOCK, titled `DOCK DUNOS`, with `KIND PLANET`, `FACTION MERIDIAN`, `LANDING NOT YET AVAILABLE` and `ENTER OR ESC: LEAVE`. | `tools/rrgal.py:511-512`; `tools/rrnav.py:2043, 2313-2314`; `build/rrgen/rrnav.inc:338`; `apps/regulus/rrnavp3.inc:118-137` (`nv_fdock`: not a station -> the placeholder entry) | small: give those planets `IA_SCAN` (`GENVER`, every generated recording) ~0 bytes; or design landing (with missions) | no: no row lands |
| **The dockmaster's portrait** (*"pick a random pilot from that faction's art for this station"*) | SPEC 19.14, 21.8; Q60 | **PLACEHOLDER `?` box. BEING FIXED (dock-face agent).** | `apps/regulus/rrstnpg.inc:355-358, 524` | in flight | `regulusarrival` checks the box's cells only |
| **Out of SUB fuel: drop out, DRIFT/ADRIFT, DISTRESS -> TANKER or PIRATE, GAS CLOUD** | WEAPONS-PLAN 12.2; SPEC 18.20, 12.7.8 (`SS_ADRIFT`) | **HOOK ONLY; F1's stopgap still runs. BEING FIXED (fuel-events agent).** **Note for that agent**: two rows ASSERT the stopgap and must change with it. | `apps/regulus/rrnav.asm:2258, 2469-2475` (`nv_sdry`: `NVRF_SDRY`, the note only); `tests/regulusfuel.py:17, 248`, `tests/unit/t_regulus_navmod.py:338` (*"reach a station dry"*) | in flight | the rows pin the OLD behaviour |
| **The sites' talks** | SPEC 22.10 | **PLACEHOLDER WORDS**, labelled so. | `apps/regulus/art/talks/sites.txt:8-9` | content | n/a |
| **Perks and upgrades in NEW RUN's Exchange** | SPEC 15.10; the owner: *"Perks list I know is only a prototype"* | **PLACEHOLDER CATALOGUE**: 6 perks, 7 upgrades. Each one works as written, apart from WIDE HOLD (section 1). | `tools/rrship.py:702-730` | design (G) | n/a |
| **The station menu's MISSIONS row** | REGULUS-PLAN row 17 | **GREYED.** Planned. | `tools/rrship.py:2124`; `apps/regulus/rrstn.asm:7635` | missions | n/a |

## 4. NOT BUILT, and documented as not built

These are correct in the docs and listed so that the count is complete.
REGULUS-OUTSTANDING costs them.

| what | evidence that it is absent |
|---|---|
| Missions (engine, offers, log, paging) | `rrtalk.py:172-175` (`mission`, `mstep`, `spawn`, `branch` RESERVED) |
| Trading's supply and demand, `BETTER AT`, `HAUL` | SPEC 20734-20738 |
| Faction standing, refused docks | `rrtalk.py:171, 187` |
| Pilots met and unlocked (`unlock`) | `rrtalk.py:177` |
| The endgame: Regulus is a stub WIN | SPEC 18.22; `RRBD_DYSON` never generated |
| The memorial (META) screen | REGULUS-PLAN *Owed*; Q83 |
| The real Crown Store and the perk system | the owner's Q1 |
| A4's kits, part swaps, the 8 km scan's tiers | WEAPONS-PLAN status, line 16 |
| PRIESTHOLE's effect (a hidden cell; loot-only too) | `rrship.py:1158-1159` (computed, no reader) |
| The ADRIFT slot state | SPEC 5403-5404 (`SS_ADRIFT` refused by the fence) |
| `SITE FOUND`, a site's own S scan, `EVT_SITE` | SPEC 22.13 |
| The scan's `BUYS SCRAP` line; a salvage sound; utility cues (THISTLE, the lamps) | SPEC 7101, 20734; REGULUS-PLAN row 26; Q14/Q15 |
| The galaxy map's Hercules KNOWN SYSTEMS column and VGA tier colours | SPEC 15340; galaxy plan 711 |
| A second ship in an area (the second guest slot) | SPEC 17965 |

## 5. BUILT AND REACHABLE (claims checked and true)

Listed so the next audit need not repeat them. Each was checked in the
guest code. The test named is the one that holds it.

| what | evidence |
|---|---|
| **A station hails an in-system jump's ARRIVAL** (the owner, 2026-12-09) | fixed at `3f26bea69` (`nv_hupd`: `NM_DROP` keeps the hail); row `regulus-hail-arrival` (`tests/regulushailarr.py`), red before the fix on three adapters |
| A beacon's offer names X, not Enter (the owner, 2026-12-09) | `40eff06e4`; the same row's step 4 |
| Station hails per faction (six talks), re-hail by faction, parleys for every faction | `art/talks/hails.txt` (STNORG .. STNKLA), `parley.txt` (PAR*) |
| The Klang feast: a generic requirement (`need FOOD 3`) | `art/talks/parley.txt:172`; `regulusfeast` |
| CHART: learn stats, prices and a site within 2 lanes, at every faction's station | `hails.txt:70, 143, 216, 289, 362, 435` |
| Faction AREAS: a random primary a system, plus secondaries | `GALVER` 3 (`rrgal.py:1010-1011`) |
| Ladders: every faction flies; player hulls as enemies (wren, pilgrim, atlas, lantern, magpie) | `rrnav.py:849-876` |
| Civil hulls by faction (one at a site) | `rrnav.py:894-901` |
| The galaxy scan: primary faction, danger, FUEL SOLD odds, services as odds, salvage, hazards; facts of a visited system | SPEC 21.11, 21.14; `t_regulus_galmap` |
| Scan reach 1 lane, the LANTERN 2 (MASTHEAD: section 2) | `rrgmap.inc:1662-1677` |
| PULSAR jams scans; NEBULA adds danger; ROCK FIELD halves the belt's | SPEC 21.10; `nv_jammed` |
| Sites: 11 kinds generated, placed, discovered, talks opened, SPENT at the take | `rrsite.py:96-98`; SPEC 22.3-22.16 |
| INTEL: heard nodes, the intel page, beacons | SPEC 21.15, 22.14 |
| Pods: on the scanner (in a fight too), the pick-up, eject | SPEC 19.10, 17.12.4 |
| Salvage by R: wrecks (SCRAP), belts (ROCK), kill fields, the recycling yard at 150% | SPEC 12.10.9-12.10.10 |
| The kill's weapon drop (loot-only weapons SCEPTRE, ROOK, PALL ... enter this way) | `rrship.py:2419-2430` |
| Jump fuel: the lane's cost, REFUEL that sells out, STRANDED with its RESULT | SPEC 18.20.1 |
| Options: every one of the six has a reader (interlace, dust, sound, music, faces, FAST BACKDROPS); interlace and FAST on by default on an 8088 | `rrshl.asm` `sh_otab`; `fl_optap`, `sn_optap`, `vid_optap` |
| Save, CONTINUE and the launch save; nine slots | SPEC 19.7 |
| The windowed title; the short manual page | SPEC 15.11; `tools/guide/manuals/REGULUS_O88.md` (its keys agree with `rrkeys.inc`) |
| kern_mega: both brackets run the game on VGA | `900f885ea`; SPEC 6.3 (other adapters: section 7) |

## 6. Stranded branches and uncommitted work

Checked: `git worktree list` (34 agent worktrees), every local branch and
every `origin` head, as `git rev-list --no-merges
origin/claude/space-combat-sim-plan-ghcnlx..<branch>`; and each worktree's
Regulus files (`apps/regulus/`, `tools/rr*.py`, `tests/regulus*.py`,
REGULUS-SPEC) compared with its HEAD for uncommitted edits.

- **Every agent worktree branch is merged.** That includes `work-factions`,
  `work-arrive`, `work-sites`, `work-intel`, `work-join`, `civil-ships`,
  `stn-split`, `ram-b`, `ram-c`, `work-playbot`, `work-talkreq`,
  `work-colour`, `work-galmap`, `fix-soak3`, and the rest. None has a commit
  that the Regulus branch lacks. **Nothing was "told it was in" and left on
  a branch.**
- **Unpushed prototypes, one commit each, deliberately local** (the
  owner chose otherwise, or they were option screenshots):
  `colour-station-optB` (`6d37e795f`, station spacing option B: the owner
  kept A), `proto-galmap-1/2/3` (`589604bb3`, `cd4567f3f`, `c069d7a8c`,
  the galaxy map's layout options: the chosen one is `4f5d425bd`). A
  `PROTOTYPE (not for push)` commit, `f1f5f9c6d` (colour for the shell's
  one-colour pages), IS on the branch. Its colour was adopted by
  `9fbdd289b`.
- **Uncommitted**: `agent-ac6f09dac10dc4d84` (`ram-d`, at the tip) has
  edits to `rrabi.inc`, `regulus.asm`, `tools/rrbudget.py` and the SPEC.
  The worktree is locked, so it looks like an agent still at work (the RAM
  plan's next item). `dock-face`, `fuel-events` and `fix-hail` are at the
  tip with no Regulus edits yet on disk, or none at all.
- No other `origin` branch with work not on the Regulus branch touches
  Regulus (`origin/elendilon` is one DOS commit ahead; the rest are older
  unrelated projects).

## 7. Stale doc notes to correct (a list; the SPEC was not edited)

| where | says | the code |
|---|---|---|
| REGULUS-SPEC 19.3 (line ~17093) | *"On the guest the derivation is not built yet (H4/H5's `rrderive.inc`)"* | built: `rrderive.inc` is included by `rrflt.asm:8256`, `rrshl.asm:4182`, `rrstc.asm:81` |
| REGULUS-SPEC 17 intro (line ~10817) | *"Not built: the map and the dock screens ..., the panel, NAV's sounds, props and a second system"* | all built (17.12, 17.18-17.20, 18) - a wave N1 statement in the present tense |
| REGULUS-SPEC 17.19 (line ~13833) | *"the dock's launch (not built)"* | built: `RRSL_LAUNCH`, `rrnav.launch` (SPEC 17.10's own later paragraph) |
| REGULUS-SPEC 19.9.4 (line ~17927) and REGULUS-FACTIONS-PLAN 5.2 (line ~1154) | *"71 of 586 galaxy seeds leave a sector with no node ... not built"* | sectors are gone: `GALVER` 3, every node rolls its primary (`rrgal.py:1010-1011`) |
| REGULUS-FACTIONS-PLAN 5.2 (line ~1108) | *"The map's ... `HELD BY` line are not built; the list rows carry the faction's letter"* | `HELD BY` is built in words (`rrnavp.inc:140`, `98a4da099`) and the letter was withdrawn |
| `tools/rrship.py:294-296` and `UF_WORD` (`:4656`) | `UF_LATER`: *"fitted, it is inert"*, the word `INERT` | MASTHEAD's sensor IS read (`rrgmap.inc:1671`); only its sale is withheld |
| REGULUS-SPEC 12.7 (line ~5903) | MASTHEAD's sensor among *"numbers for the waves that read them ... No tick reads them"* | MASTHEAD's is read by SCR's galaxy map (21.11); PANNIER, WARHORN, HUSH and PRIESTHOLE are still unread (section 1) |
| docs/HOW-REGULUS-WAS-BUILT.md | last entry 2026-12-08 17:53 (`28f4ff3a0`) | no entries for the faction areas and galaxy scan, INTEL, SITES and their join, the playbot, civil ships, the station split, the RAM work (B1-B7, C3a, the STC core) or the hail fix. CLAUDE.md's wave rule 6 asks for the diary as the work happens |

## 8. What this audit did NOT check

- **Pixels.** The three adapters were compared in code and docs only. EGA
  has never run on an EGA (REGULUS-PLAN). kern_mega on CGA, Hercules and EGA
  has never run.
- **Each talk's every path.** `rrtalk.py --check` does that at every build.
  I read the shipped talks for which ops they use, not their wording.
- **Balance and numbers**: prices, odds, fight results. The playbot owns
  that.
- **The rrsim/rrnav reference against the guest, tick for tick.** The
  `t_regulus_*` rows hold it, and none were run.
- **Sound, cue by cue.** I took SPEC 14.3 and the survey's I5 list as
  given. No AdLib or speaker walk was made.
- **The NEW RUN pages' every key, SETUP's Skirmish choices, and the
  attract demo.**
- **Sessions before 2026-12-08.** The transcript holds only this session,
  from 2026-12-08 03:51. Earlier requests were taken from the plans, the
  SPEC and the commit log. The commit log was read as headlines (700
  Regulus commits); each headline's claim was checked only where it fell
  in the scope above.
- **Worktrees other than my own were read as files.** `git status` cannot
  be run in them from here, so uncommitted edits were found by comparing
  file contents with each worktree's HEAD.
