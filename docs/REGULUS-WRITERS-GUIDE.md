# Regulus Run - the writer's guide: talks, encounters, events and missions

This guide is for **writing content**: hails, encounters, events and the
missions they make up. It does not cover the engine. Each rule below
points at the section of [REGULUS-SPEC](REGULUS-SPEC.md) that owns it, and
that section wins where the two disagree. The compilers are the final
word: `tools/rrtalk.py` (talks), `tools/rrenc.py` (encounters and the
pack) and `tools/rrmsn.py` (missions). Every example here was compiled
with those tools on 2026-12-10.

**What you write is DATA.** A new talk, encounter or mission is text and a
few records. It needs no assembly, no new code and no build knob. If what
you want needs an op that is not in the table in part 2.3, that is a
request to an engine programmer (REGULUS-SPEC §20.10 point 5). Do not work
around it.

## 1. Where things live, and how to build and check them

| what | file | compiled by | REGULUS-SPEC |
|---|---|---|---|
| talks the game always holds: station hails and re-hails, parleys, sites, the backstory, the gate | `apps/regulus/art/talks/*.txt` | `rrtalk.py`, into the TOPIC STORE (resident) | 20, 21.3 |
| draft talks that do not ship (ops still reserved) | `apps/regulus/art/talks/drafts/*.txt` | `rrtalk.py --check` (drafts rules) | 20.10 |
| ENCOUNTER talks, one file per SET | `apps/regulus/art/encounters/<set>.txt` | `rrenc.py pack`, into `REGULUS.ENC` | 23.6, 23.14 |
| ENCOUNTER RECORDS (what triggers a talk, where, who) | `tools/rrenc.py`: `CORE`, `FIFTY`, `E6_SETS`, `SETS` | `rrenc.py pack` | 23.3, 23.17 |
| MISSIONS (headers and steps) | `tools/rrenc.py`: `MSNS`, `MSNS2`, `MSNS3`, `MSNS4`, `MSNS5A`, `MSNS5B`, `MSNS6` (the generics), `MSNS7`; talks open their group's `encounters/*.txt` | `rrenc.py pack`, held to `rrmsn.check_mission` | 24.2, 24.14 |
| the stock-line LIBRARY (optional shorthand) | `apps/regulus/art/encounters/library.txt` | `rrenc.py` (expanded at pack time) | 23.15.4 |
| the generated table of every encounter | `docs/plans/completed/regulus-encounters/CATALOGUE.md` | `rrenc.py catalogue` | 23.17 |
| the worked missions as designed | `docs/plans/completed/regulus-missions/m1..m68-*.txt` | not built (design record) | 24.14 |

**New content goes in an ENCOUNTER SET, not the topic store.** The topic
store's talks are resident, and its HAILS topic is already 8,608 bytes of
the 8,704 a topic may hold. The sets are read from disk at a run's start,
and only the chunk being played is unpacked (REGULUS-SPEC §23.6).

### 1.1 The commands

```sh
python3 tools/rrtalk.py --check        # every talk in talks/ and drafts/, AND every
                                       # encounter set's talks (quietly), and the
                                       # corpus-wide `pinch` count
python3 tools/rrtalk.py --show PARSCW  # a topic-store talk's pages, both screen forms
python3 tools/rrtalk.py --play PARSCW 3 roll=2 1   # play it: choice 3, force outcome 2, choice 1
python3 tools/rrenc.py --selfcheck     # the records, the pack, the roll (about 5 s)
python3 tools/rrenc.py catalogue       # the encounter table's rows (paste into CATALOGUE.md)
python3 tools/rrmsn.py --selfcheck     # the mission model's laws
make regulus                           # the real build: REGULUS.O88 with REGULUS.ENC inside
```

`--show` and `--play` read only `talks/`. For an **encounter file**, check
it loudly (page costs and every roll's base odds) with:

```sh
python3 -c "import sys; sys.path.insert(0,'tools'); import rrtalk as R, rrenc as E; \
f='apps/regulus/art/encounters/debris.txt'; R.check(R.load(f, lines=E.expand(f)[0]))"
```

and look at one talk's pages as the cockpit will draw them:

```python
import sys; sys.path.insert(0, 'tools'); import rrtalk as R, rrenc as E
f = 'apps/regulus/art/encounters/debris.txt'
t = [x for x in R.load(f, lines=E.expand(f)[0]) if x['name'] == 'EVMINES'][0]
ids = R.number([t])
for nd in t['nodes']:
    r = R.read_node(R.node_bytes(t, nd, ids), 0)
    for form in R.FORMS:                      # 'lo' (CGA/EGA/VGA) and 'herc'
        rows, side, _, _ = R.page(r, form, R.ctx_new(v=[300, 0]))
        print('==', nd['name'], form, *('|%s|' % x for x in rows), sep='\n')
```

### 1.2 What the errors mean

The tools stop at the **first** error in a file. They name it with
`file:line` or `TALK.NODE: LABEL: why`. These are the ones a writer meets:

| message | meaning, and the fix |
|---|---|
| `a character with no glyph, or an unknown token` | lower case, or a `{`/`}` that is not a token. The font is UPPER CASE ASCII 32-95 |
| `a label is 1..23 cells` / `X and its (NEED ...) past 23 cells` | shorten the label. A `need` adds ` (NEED n RES)` to the row |
| `N rows on lo, 16 there` | the page is too long for CGA/EGA/VGA. Cut text, a paragraph or a choice (part 2.2) |
| `the conditions (and needs) come first` | conditions, then actions, inside one choice |
| `every choice has a condition (a dead end when all fail)` | give the node one unconditional choice |
| `no way to END` / `unreachable` / `-> X, no such node` | a graph error: a loop with no exit, an orphan node, or a typo |
| `leave ends the talk: -> END` | `dock`, `fight`, `leave` and `fillsub` must go `-> END` |
| `take ORE without its has (write need)` | write `need ORE 2`, not `take ORE 2` alone |
| `SELL spends FOOD twice (need already takes it)` | `need FOOD 1` already spends the food: drop the `take FOOD 1` (or `lose`) written after it |
| `NO THANKS leaves with no reply to an offer or a demand` | a node that ASKS (a sibling spends, takes or offers a mission) ends on a bare `leave`: send the decline to a page where the speaker says why they go (REGULUS-SPEC §20.10 point 8) |
| `takecr without ifcr` | a choice that spends credits must test them first (`ifcr`) |
| `PAY {0} CR pays credits and is the default beside a fight` | write `default` before the refusal (or a free way out): a choice that spends credits to avoid danger is never the default (REGULUS-SPEC §20.8.2) |
| `a pilot's words name KRAG: write {NAME}` / `a parley's entry does not name its speaker` | a pilot's line never names an enemy pilot by hand - the one speaking is `{NAME}` (REGULUS-SPEC §20.8.3) |
| `give X ends the talk without its room` | an ending choice that gives an item needs `room` for it (part 2.3) |
| `upgrade ends the talk without its canup` | likewise for `upgrade` |
| `learn ends the talk: no node to say it on` | a `learn` or `site` must lead to a node, where its result is said |
| `hurt 40, 1..30` / `drain with no fight after it` / `lose MCARGO` | the negative-outcome rules (part 2.4) |
| `debt where nobody speaks (who none)` / `rep SPK ...` | a debt or a standing change needs a speaker with a faction |
| `op spawn is RESERVED (no guest code)` | the op is not built. Put the talk in `drafts/` or ask for the op |
| `set S: record X breaks 23.3's rules` | an encounter record is wrong (part 4.6) |
| `a MISSION SITE's model 29 is not one of (18, ...)` | a SITE step's `model` must be one of the eight in part 5.6 |
| `no place classes (a SITE step's are where it waits ...)` | a SITE step still needs `places`: its fallback (part 5.6) |
| `set S: ... a chunk of N bytes unpacked` | one talk is over 4,608 bytes (about ten pages). Split it |

## 2. A talk from scratch

A TALK is a small graph of NODES. One node is one page: a speaker, typed
text, and one to four CHOICES (REGULUS-SPEC §20.2). This one compiles:

```
topic PARLEY                 # the speaker is a pilot; an event uses no topic line
talk MYPATROL                # a NAME, unique in its file. The first node is its START
esc last                     # Esc takes the node's LAST choice (default); `esc end` ends the talk

node STOP
who pilot                    # station | pilot | player | none
text THIS IS {NAME}, FEEDERATION LANE PATROL. STATE YOUR
text BUSINESS.               # `text` lines join into one paragraph
para                         # a new paragraph (a blank row between)
text THE FINE FOR SILENCE IS {0} CREDITS.
choice PAY {0} CR : ifcr $0; takecr $0; leave -> END
choice TRADE -> TRADE
default                      # the cursor starts here: a stray Enter fights, never pays
choice NONE OF YOURS : fight -> END

node TRADE
who pilot
text TRADE IS PERMITTED BETWEEN THE HOURS OF ALWAYS. CARRY ON.
choice THANK YOU : leave -> END
```

The keys (`rrtalk.py`'s docstring is the full list):

| key | meaning |
|---|---|
| `topic STORY\|HAILS\|PARLEY` | which topic the talks below go into. It applies to every `talk` after it. An encounter file puts its events first, then `topic PARLEY` before the talks a ship speaks (REGULUS-SPEC §23.17 (23.17.2)) |
| `talk NAME` | a talk. The opener names it (a record's `talk`, a mission step's `talk`) |
| `start NODE` | a second entry point (the station talks' HAIL2/HAIL3) |
| `esc end\|last` | what Esc does |
| `failend` | (mission step talks) "this talk may END without an `mstep`, and that is a FAILURE on purpose" (part 5.3) |
| `node NAME` | a page. `END` and `ROLL` are reserved names |
| `who` | the speaker's box: a `station` at the right (its dockmaster), a `pilot` at the right (the ship's pilot), the `player` at the left, `none` for no box. The default is `station` |
| `title TEXT` | the name row. The default is `{NAME}`, the speaker's name. Use a title for `who none` events (`title SOLAR FLARE`) |
| `text WORDS` / `para` | the text, typed out at 36 characters a second |
| `services` | a paragraph the game makes: the station's services, one a line. It takes 7 rows |
| `choice LABEL [: OPS] -> NODE\|END\|ROLL [PLACE]` | up to four. A node with one unconditional choice is a "continue" |
| `default` | the NEXT choice is where the cursor starts, so a bare Enter takes it (else the first). Once a node, never on the first choice (REGULUS-SPEC §20.8.2) |

**Tokens** in a text, title or label (each one counts at its widest):
`{NAME}` the speaker (8 cells); `{0}` and `{1}` the opener's two values,
V0 and V1, a price or an amount (5 cells each); `{PLACE}` the node the
last `learn` named or the mission's target (8 cells); `{B1}`-`{B3}` the
board's offers (22 cells, the BOARD talk only). Key names such as
`{THRUST}` are `rrtext.keys()`'s. In an op's operand, `$0` and `$1` are V0
and V1.

### 2.1 Text limits (REGULUS-SPEC §20.3, REGULUS-SPEC §20.4)

| | CGA, EGA, VGA (`lo`) | Hercules (`herc`) |
|---|---|---|
| the page | 16 rows x 32 cells | 26 rows x 56 cells |
| the text column | **25 cells** | 42 cells |
| a choice label | **23 cells**, with its ` (NEED n RES)` | the same (the narrow card binds) |
| a title | 30 cells | 30 cells |

The narrow card always binds. Write for **25 cells and 16 rows**.

### 2.2 How many lines fit

Rows on the narrow card = 2 (the name and a blank) + every text line + 1
blank between paragraphs + 1 blank + one row a choice. So **16 rows hold
10 text lines with 3 choices, or 9 with 4**, and fewer for each
paragraph break. A `services` paragraph is 7 rows by itself. The wrap is
the tool's, so check it rather than counting. A line with `{NAME}` or
`{0}` wraps early, because the token is counted at its widest.
`rrtalk --check` refuses any page past 16 rows (`lo`) or 26 (`herc`).

Shipped events run about two short paragraphs, about 120-200 characters
on the first page, with one or two lines on each outcome page.

### 2.3 Every op

The ops are owned by REGULUS-SPEC §20.5 and amended by REGULUS-SPEC §20.13
to REGULUS-SPEC §20.16, REGULUS-SPEC §21.15.3, REGULUS-SPEC §22.14.3,
REGULUS-SPEC §23.8 and REGULUS-SPEC §24.11. `rrtalk.OPS` is the one table.

Inside a choice, the **CONDITIONS** come first. Any that fails GREYS the
choice, and Enter on it shows the REASON in the 20-cell foot strip. The
**ACTIONS** follow, and run in order when the choice is taken. Every
example below compiles.

Resource names (`R`): the trade goods `SCRAP ORE FOOD MEDICINE MACHINES
LUXURIES ROCK ICE ALLOYS CIRCUITS MUNITIONS BOOTLEG`. The THINGS are every
part, weapon and utility by its item name, with `_` for a space:
`PLANT_MK2 QUICK_DRV PLATING SHIELD_MK2`, `FLINT` to `LODESTONE`, and
`MANTLE` to `MASTHEAD`. The run's own resources are `CR` (credits),
`JFUEL` (jump fuel, in lanes), `MCARGO` (this mission's crate) and `SFUEL`
(subspace fuel, `lose` only). Amounts: a good 1-999 or `$0`/`$1`; a thing
1-8 and never `$n`; CR 0-65,533 or `$0`/`$1`.

**Conditions** (they grey; the reason is in brackets):

| op | true when | example |
|---|---|---|
| `ifcr V` | credits >= V (NOT ENOUGH CREDITS) | `choice PAY {0} CR : ifcr $0; takecr $0; leave -> END` |
| `ifcargo` | the hold has trade goods (NO CARGO ABOARD) | `choice HAND OVER CARGO : ifcargo; takecargo; leave -> END` |
| `ifflag F` / `ifnot F` | run talk flag F (0-14) set / clear (NOT NOW). Flag 15 is reserved for the site takes | `choice FIRST TIME : ifnot 3; set 3 -> C` |
| `ifsvc S` | the speaking station offers every service bit of S: 1 repairs, 2 munitions, 4 subspace fuel, 8 jump fuel, 16 outfitting, 32 market, 64 recycling (NOT OFFERED HERE) | `choice REPAIRS? : ifsvc 1 -> JOB` |
| `has R N` | the run holds N of R, counted UNFITTED in the hold (NEED n R in the row) | `choice SHARED : has ORE 2; take ORE 2 -> G` |
| `need R N` | shorthand: `has R N` plus `take R N` as the first action. **Use this** | `choice FEED THEM : need FOOD 3; leave -> END` |
| `room R N [fit]` | the ship takes N more of item R now (SHIP FULL). With `fit`: a free slot too | `choice FIT IT : room LURCHER 1 fit; give LURCHER 1 fit -> D` |
| `canup U` | ship upgrade U can go one grade higher (AT ITS MAX). U: `SHIELD_CAPACITY SHIELD_REGULATOR PLANT_OUTPUT PLANT_STORE` | `choice TUNE IT : canup SHIELD_CAPACITY; upgrade SHIELD_CAPACITY -> D` |
| `iffuel N` | subspace fuel >= N units (NOT ENOUGH FUEL) | `choice FUEL : iffuel 4; takefuel 4 -> D` |
| `canlearn K W` | WHERE names a node the run lacks knowledge of (NOTHING NEW). Part 2.5 | `choice NEWS : canlearn stats near 1; learn stats near 1 -> E` |
| `cansite KIND W` | WHERE names a node with room for that site (NO ROOM THERE) | `choice MARK IT : cansite RICH_ROCK here; site RICH_ROCK here known -> E` |
| `fitted U` | a utility slot flies U; a class's stock fit counts (NOT FITTED) | `choice SCANNER : fitted MASTHEAD -> F` |
| `ifclass C` | the ship's class is C: `WREN KITE CORSAIR MASTIFF PILGRIM ATLAS LANTERN MAGPIE` (WRONG SHIP) | `choice BIG SHIP : ifclass MASTIFF -> F` |
| `iftier N` | this system's danger tier >= N, 0-7 (NOT HERE) | `choice DEEP : iftier 4; ifkills 10 -> F` |
| `ifkills N` | the run's kills >= N (NOT NOW) | (as above) |
| `ifrep F N` | standing with faction F >= N, -16..15 (NOT TRUSTED). F: `MERIDIAN GORSE SCALLYWAGS FEDS ORG KLANG` | `choice FRIEND : ifrep MERIDIAN 4; rep MERIDIAN 1 -> G` |
| `canmsn N` | mission N can be taken (LOG FULL / ALREADY TAKEN / NO PLACE FOR IT). Part 5 | `choice TAKE THE JOB : canmsn 0; room MCARGO 1; mission 0; give MCARGO 1 -> TAKEN` |
| `ifboard N` | the station board has offer N (NOTHING POSTED) | `choice {B1} : ifboard 1; board 1 -> END` |

**Actions that end the talk.** Each must go `-> END`:

| op | does | example |
|---|---|---|
| `dock` | greets, then opens the station screen | `choice REQUEST DOCKING : greet; dock -> END` |
| `fight` | the speaker engages; combat starts | `choice NONE OF YOURS : fight -> END` |
| `leave` | the speaker jumps away | `choice CLOSE CHANNEL : leave -> END` |
| `fillsub` | fills the subspace tank and ends the fuel event | `choice SKIM THE CORONA : fillsub -> END` |

**Actions: credits, goods, things.**

| op | does, and its limits | example |
|---|---|---|
| `takecr V` / `givecr V` | credits - V (floor 0) / + V (to 9,999,999). `takecr` needs an `ifcr`, except inside a roll outcome (a forced fine) | `choice ONWARD : givecr $0 -> END` |
| `takecargo` | hands over **every trade good**; weapons, parts, crates and EFFECTS stay | (with `ifcargo`, above) |
| `take R N` | spends N (always after its `has`; write `need`). Bare units go first, then the least upgraded instance | `choice SHARED : has ORE 2; take ORE 2 -> G` |
| `give R N [fit]` | grants N. What does not fit is LEFT BEHIND and the next node says `SHIP FULL: SOME LEFT`. `fit` installs a weapon or utility in a FREE slot, but only when docked; in flight it goes to the hold. **An ending choice may give one item, behind its `room`** | `choice NET THE ALLOYS : room ALLOYS $0; give ALLOYS $0 -> NETTED` |
| `upgrade U` | one free grade of ship upgrade U, at once. At its max, nothing, and it says so. An ending choice needs its `canup` | (with `canup`, above) |
| `give JFUEL N` / `need JFUEL N` | jump fuel in lanes | `choice TOP UP : need JFUEL 1; give JFUEL 2 -> TAKEN` |
| `takefuel N` / `givefuel N` | subspace fuel - N (floor 0) / + N (to the tank's capacity) | `choice ON : givefuel 6 -> D` |

**Actions: flags, knowledge, sites.**

| op | does | example |
|---|---|---|
| `set F` / `clear F` | a run talk flag (0-14), saved with the run | `choice ASK AGAIN : ifflag 3; clear 3 -> C` |
| `greet` | marks the station as greeted, so it does not hail again this run | (with `dock`) |
| `learn K W` | grants knowledge of the node WHERE names. Said in the foot (`CHART: NAME`); `{PLACE}` is that node | (with `canlearn`) |
| `site KIND W [known]` | makes a SITE at the node WHERE names; `known` marks it on the map and says so. Always behind its `cansite` | (with `cansite`) |
| `unlock P` | a player pilot MET (BRAKA, ODA, MOREL, TALIA, ISKRA): kept for the slot at the run's end, however it ends; said `NEW PILOT MET`. Only in that pilot's MEETING set, and never on a choice that ends the talk (part 4.7) | `choice SHAKE ON IT : unlock ODA -> MET` |

**Actions: missions and standing** (part 5, REGULUS-SPEC §24.11):

| op | does | example |
|---|---|---|
| `mission N` | the lowest free log slot takes mission N (0: the board's pending offer); step 1 is placed and `{PLACE}` names its node. Always behind its `canmsn` | `choice WE HAVE A DEAL : canmsn 0; mission 0 -> TAKEN` |
| `mstep S` / `mstep done` / `mstep fail` | this talk's mission: step S placed / DONE / FAILED | `choice ONWARD : mstep 2 -> ABOARD` |
| `board N` | offer N becomes the pending offer, and the talk goes on to its OFFER talk. Write it with its `ifboard` | (with `ifboard`, above) |
| `unbar` | pays the FINE: the speaking station's faction's standing becomes one above the bar, so it docks you again. No station faction: nothing | `choice PAY THE FINE : ifcr $0; takecr $0; unbar -> PAID` |
| `rep F D` | standing with faction F + D (D signed), clamped to -16..15. `rep SPK D` is the SPEAKER's faction, D >= -2 | `choice HAND IT OVER : rep MERIDIAN 1 -> G` |

**Not built** (`--check` refuses them in shipped files; put the talk in
`drafts/`): `ifplace`, `setplace`, `note`, `repair`, `spawn`.
`branch` is retired: write a `-> ROLL PLACE` (part 3).

### 2.4 The negative outcomes (REGULUS-SPEC §20.15, REGULUS-SPEC §20.16)

A talk can cost the player something besides credits. The design rule is
**minor and recoverable, never lethal, never stranding the run, never
touching MISSION CARGO, and always SAID** in the foot strip. Each cost
below is said in the words shown. Some limits are `--check`'s; others are
the engine's floors, which apply whatever you write.

| op | what it costs | limits and floors | example |
|---|---|---|---|
| `hurt N` | N% of the hull's maximum, never its last point (`HULL -N%`) | N 1..**30**; refused before any `dock` the choice can reach | `roll 75 : hurt 10 -> SCRAPED` |
| `drain N` | N% of the shields, as an ambush opens | N 1..100; **only with a `fight` after it**, and the text must warn (*"THEIR FIRST VOLLEY ... WILL TAKE YOUR SHIELDS"*). That second rule is a review rule: no check reads the words | `roll 32 : drain 100; fight -> END` |
| `lose R N` | up to N of R, as much as there is (`FOOD -3`) | `JFUEL` always leaves **1 lane**; `SFUEL` leaves **2 units**; a thing N <= 1; **never** `MCARGO`, `CR` (use `takecr`), crates or EFFECTS | `choice SPILL : lose JFUEL 1; lose SFUEL 3; lose FOOD 2 -> H` |
| `rep SPK D` | the speaker's faction's standing (`STANDING -n`) | D >= -2; refused on `who none` | `choice INSULT : rep SPK -1 -> G` |
| `takecr V` in a roll outcome | a forced fine | the text names the figure | `roll 64 : takecr $0; rep SPK -1 -> CONTEMPT` |
| `track` | a TRACKER: interceptions x5/4 until the player leaves the system (`TRACKER ON THE HULL`) | shown on the HOLD panel | `roll 80 : track -> MARKED` |
| `jam U` | one jammable utility offline until the next dock (`NAME OFFLINE`). U is `ANY` or one of `MANTLE PORTCULLIS HAUBERK GOVERNOR COURSER FETCH QUIVER THISTLE TUSK SQUIRE MASTHEAD` | the next dock mends it for nothing | `roll 36 : jam ANY -> FRIED` |
| `debt V` | owed to the speaker's faction, collected once at its next dock; if short, forgiven at standing -1 (`DEBT V CR`) | V > 0; refused on `who none` | `choice BILL ME : debt $0 -> BILLED` |
| `pinch` | the hold's most valuable THING, one unit (`NAME STOLEN`); never a mission good | **at most 2 talks in the whole corpus** (today 1, ENCPATR's SEIZED) | `roll 24 : pinch -> SEIZED` |
| `unrack N` | N rounds from the first reserve, at most half of it; the rack is never touched (`ROUNDS -k`) | N > 0 | `choice PAY IN ROUNDS : unrack 12 -> ROUNDS` |

A DELAY is not an outcome (REGULUS-SPEC §20.15). Do not write "you lose a
day".

### 2.5 Knowledge and sites: WHERE

A place in a talk is a **relation to where the player is**, because talks
are written without knowing the galaxy (REGULUS-SPEC §21.15.3):

| written | the node |
|---|---|
| `here` | this system |
| `near N` | a node 1..N lanes away (N 1..7), picked by a fixed draw |
| `route` | the first node on the shortest way to REGULUS |
| `faction F` | the nearest node held by F |
| `goal` | REGULUS |

KINDS for `learn`/`canlearn`: `stats`, `prices`, `site`, `sites`, joined
with `+` (`stats+prices+site near 2`). Site KINDS for `site`/`cansite`
(REGULUS-SPEC §22.2): `CIVILIAN DISCUSSION FIGHT SALVAGE MINE DISTRESS
DERELICT FUEL_CACHE STASH DEPOT RICH_ROCK`. The first five are ordinary;
6 and up are HIGH VALUE.

## 3. THE ROLL: a choice with several outcomes (REGULUS-SPEC §20.14)

```
choice NO DEAL -> ROLL
roll 160 [+48 iftier 4] -> REFUSED
roll 64 [+64 ifkills 10] [-32 fitted HUSH] : givecr 50 -> BLINKED
roll 32 : drain 100; fight -> END

choice SEARCH THE HOLD : takefuel 1 -> ROLL PLACE
roll 102 -> FOUND
roll 154 -> EMPTY
```

- **`-> ROLL`** ends the choice line. The next **2 to 4** lines are its
  outcomes. Each is `roll W [MOD] [MOD] [: ACTIONS] -> NODE|END`.
- **W**, the weight, is 0..255. A share is W divided by the sum of the
  weights: 160/64/32 is 62%, 25% and 12%. Use weights that sum to 256 so
  the numbers read as 256ths.
- **A MOD** is `[+D COND ARGS]` or `[-D COND ARGS]`: D (1..127) is added
  while that one condition holds. At most two mods an outcome. Any built
  condition works (`fitted`, `ifclass`, `iftier`, `ifkills`, `ifrep`,
  `has`, ...). The weight is clamped to 0..255.
- **The choice's own ops** keep their meaning. Its conditions grey it, and
  its actions run BEFORE the roll whatever the outcome (EVMINES burns the
  fuel either way). An outcome's ops are ACTIONS only, and an outcome may
  end the talk (`: leave -> END`).
- **Outcome 1 is the intended one**, the one a zero roll takes. It cannot
  be base 0 with no positive mod.
- **The draw is a fixed function of saved state**: the system, outcome 1's
  node, and the lanes crossed so far. Re-opening the talk, quitting
  without saving or CONTINUE all give the same result. A later visit can
  differ. **`PLACE`** leaves the lanes out, so the outcome is a fact of the
  place, alike on every visit (a cargo search, a customs check).
- **Odds are HIDDEN.** The choice row shows none. `--check` prints each
  roll's BASE odds (`*` marks an outcome a mod can move) so you can see
  them.
- **HELPED.** When the picked outcome had a `fitted U` mod with a positive
  D that applied, the next node's foot says `COURSER HELPED`. That is how
  the player learns that a utility matters. Make a utility help by
  raising the good outcome (`[+60 fitted MASTHEAD]`), not only by
  lowering the bad one.
- `--check` refuses: a roll that is not the choice's last op; fewer than 2
  or more than 4 outcomes; an ending action before the roll; a condition
  or a `take` in an outcome (a `need` goes on the choice); more than two
  mods; a body over 255 bytes.

**Writing a good gamble.**
1. Say the stakes in the TEXT, never the odds: *"THREADING THEM BURNS
   SUBSPACE FUEL, AND ONE MAY FIND THE HULL. THE LONG WAY ROUND COSTS A
   LANE OF JUMP FUEL."* The player chooses between a known cost and a
   described risk.
2. Give every gamble a safe alternative with a certain, smaller cost
   (`GO AROUND : lose JFUEL 1`, `WAIT IT OUT : lose SFUEL 3`).
3. Let the bad outcomes grade: clean, then a scratch (`hurt 10`), then a
   rare worse one (`hurt 25`). Keep the worst under about 15%.
4. Tie the mods to things the player can change: the fit (`fitted`), the
   ship (`ifclass`), reputation (`ifkills`, `ifrep`), and the danger of
   the region (`iftier`, usually against the player).
5. Every outcome gets a node of its own, so the result reads as a
   consequence and not a dice roll.

## 4. Encounters (REGULUS-SPEC §23)

An ENCOUNTER is one 16-byte RECORD (what happens, where, to whom) plus the
TALK it opens. The talks go in a set's `.txt` file. The records are
Python dicts in `tools/rrenc.py`.

### 4.1 Triggers

| trigger | what the player sees | write it as |
|---|---|---|
| `ARRIVE` (an EVENT) | the jump ends at the place, and the encounter is there | `_ev(...)`, or `_hail(..., places=...)` for a ship |
| `SHORT` (an INTERCEPT) | the jump to the place is pulled out `stand` x 64 su short of it; the place shows in the distance | `_hail(...)` with no `places`, or a dict with `trig=TRIG_SHORT` |
| `ROUTE`, `DRY` | the random interception and the fuel drop-outs | CORE records in NAV only; **not for writers** (`ROUTE` is not built, REGULUS-SPEC §23.16 (23.16.4)) |

**Once a place.** `ARRIVE` and `SHORT` fire at most once at a place a run.
The fire sets the place's visited bit, and leaving, failing or dying does
not bring the encounter back (REGULUS-SPEC §23.5 (23.5.5)). Nothing is
remembered across runs, so repeats between runs are expected
(REGULUS-SPEC §23.10).

**How often** (REGULUS-SPEC §23.5 (23.5.1)): the first arrival at a place with
NOTHING TO DO (a sun, an unsettled planet, a nebula, a comet or a beacon -
23.5.1.1) rolls about **80%**. A place with SOMETHING TO DO (a station,
gate, belt, wreck, settled planet, gas giant or site) rolls about **10%**,
and so does a gate arrived through. **80% of an explorer's events fall at
suns, planets, nebulae, comets and beacons, so write for those first.**

### 4.2 Places, factions, tiers

- `places`: which POI kinds the record may fire at, a bit for each: SUN,
  PLANET, NEBULA, STATION, GATE, BELT, BEACON, WRECK, COMET, and SITE.
  Use `_pl(_SUN, _PLA, ...)`. `PCM_SHORT` is every place but a station.
- `facs`: the factions whose nodes it may happen in (0 = any). A FACTION
  SET (`facs` on the set) rolls only in galaxies where that faction holds
  a node, so its records leave `facs` at 0.
- `tlo`/`thi`: the danger-tier window, 0..7.
- `weight`: 1..255, its share among the eligible records (shipped: 3 for
  rare ones, 6 normal, 8-12 common).

### 4.3 Spawns: one ship or one big item (REGULUS-SPEC §23.3, REGULUS-SPEC §23.16 (23.16.5))

| `spawn` | the ship |
|---|---|
| `SP_NONE` | nobody: an event with no ship; use `who none` |
| `SP_HOLD` | it comes to a stop and HAILS; it engages when ignored, refused or fired on (the parley's behaviour) |
| `SP_CIVIL` | it cruises past and never fires unless provoked |
| `SP_CIVFIGHT` | civil, but fights back when provoked |
| `SP_FIGHT` | it attacks |
| `SP_ITEM` | one big item, in open space only (not for writers) |

`ship` is a hull row (`rrsim.SHIP_NAMES`: 0 fighter, 1 gunship, 2 raider,
3 cutter, 4 picket, 5 frigate, 6 wren, 7 pilgrim, 8 atlas, 9 lantern,
10 magpie, 11 bigbox, 12 prowler, 13 warden, 14 jalopy, 15 talon, 16
dropvan, 17 mattock, 18 skip, 19 jerrycan, 20 liner, 21 bulker). 0 or
omitted is the faction's ladder pick. `sfac` is the ship's faction (1
MERIDIAN, 2 GORSE CO, 3 SCALLYWAGS, 4 THE FEDS, 5 THE ORG, 6 THE KLANG; 0
the node's holder). **Never a ship and a station together**, and never a
ship on an `ARRIVE` at a BEACON (it has no form to hold). A ship that
ARRIVEs at a belt, wreck, comet or site holds the place as background
until the ship is gone.

`EF_ATONCE` opens the talk at the drop-out. Without it the hail waits for
the player's C, as a parley's does. `_ev` sets it. `_hail` does not: the
ship hails and holds.

**What interdicts (REGULUS-SPEC §17.8 (17.8.3)).** A hostile ship that
has not yet come within 2.5 km of the player stops the player's jump drive
(`DRIVE INTERDICTED`). This applies to an `SP_FIGHT`, an `SP_HOLD` turned
hostile, every `SP_HOLD` while it hails (answered or not), and a provoked
`SP_CIVFIGHT`. A hail does not free the player: ignoring it does not
either. A ship whose talk ends in `leave` stops interdicting at once: it
is flying away. Once the ship has closed to 2.5 km, the ordinary jam
takes over. So a hail's only peaceful way out is a choice that ends in
`leave`, and a `fight` outcome is a fight the player cannot jump away
from at the start. Only a PILGRIM can jump through the interdiction. Do
not write a `fight` choice whose text promises that the player can run.
If you want an escape, give the player a choice that ends in `leave`. Lines such as *"BREAK OFF AND
JUMP"* are fine when the pilot answers by letting the player go (`leave`).

### 4.4 V0, V1, tier scaling, rewards and standing (REGULUS-SPEC §23.16)

`v0` and `v1` are written **for a tier-0 place**. The fire scales both:
**v x (4 + tier) / 4**, so x1.0 at tier 0 and x2.75 at tier 7. The talk
sees the scaled values as `{0}`/`{1}` and `$0`/`$1`. Credits, goods and
jump-fuel amounts all scale. A thing's count never does: write a number,
not `$0`. A `room` for a scaled give must use the same token
(`room ALLOYS $0; give ALLOYS $0`).

`rew=REW_V0` (or `REW_V1`, or both) marks a value as a REWARD from the
faction. It moves with the player's standing s with that faction, both
ways: **v + v x s / 64** after the tier's scale, so +23% at +15 and -25%
at -16 (REGULUS-SPEC §23.16 (23.16.2)). NAV reads the run's standing for
the record's ship faction (`sfac`), else for the node's holder. Standing
is clamped at -16, so a reward never falls below three quarters of its
scaled value: a reward of 1 stays 1 and nothing turns negative. Neutral
standing changes nothing. Never mark a COST as a reward: a cost is simply
not marked, and standing never discounts or raises it. **Balance is not
set**: every shipped value is a placeholder (the catalogue says so).

**A faction the player has crossed may not talk** (REGULUS-SPEC §23.16
(23.16.2.1)). Only an `SP_HOLD` record is moved, by the same faction's
standing:

| standing | the HOLD ship |
|---|---|
| -4 or better | holds and hails as written |
| -5, -6, -7 | comes in shooting 1, 2 or 3 times in 4 (the place's dice) |
| -8 or worse (barred from its stations) | always comes in shooting |

A ship that comes in shooting is placed as a FIGHT's, sends no hail (an
`EF_ATONCE` talk does not open by itself), and the cockpit's message line
says `HOSTILE` where it would say `INTERCEPTED`. Its talk is still the
record's: if the player presses C, the pilot answers with the HOLD talk as
written, and its rewards are already shrunk. So write a HOLD talk that
still reads sensibly when the faction dislikes the player, or test it
with `ifrep F N` and give the hostile reading its own node. A mission
step's ship is never turned hostile: the step's parley is part of the
mission. `SP_CIVIL`, `SP_CIVFIGHT` and `SP_FIGHT` records are not moved.
The roll is made once a place a run and is replayable: the same galaxy,
place and lanes crossed give the same answer.

### 4.5 Adding an encounter: the worked recipe

1. Write the talk in the set's file, for example `apps/regulus/art/encounters/skies.txt`
   (events first; `topic PARLEY` before the talks a ship speaks).
2. Add the record to that set's tuple in `FIFTY` in `tools/rrenc.py`:

```python
_ev('EVFLARE', _SUN),                                       # an event at a sun
_ev('EVPOD', _PLA, _NEB, v0=40),                            # planet or nebula, {0} = 40 x scale
_hail('MERCOUR', SP_CIVIL, FAC_MERIDIAN, 6, v0=50, rew=REW_V0),   # SHORT, a wren hails
_hail('KLAFEAST', SP_HOLD, FAC_KLANG, 2, places=_pl(_COM)),       # ARRIVE at a comet
dict(talk='EVMINES', trig=TRIG_SHORT, flags=EF_ATONCE, stand=STAND_SHORT,
     places=_pl(_GATE, _BELT, _WRK, _BCN), weight=4),       # a hazard, no ship
```

3. **A new set** - a new CONTENT GROUP (part 4.8) - is a new file plus a
   row in `E6_SETS` (a free `id`, 62 and up today; `facs` for a faction
   set) and `E6_BUILT` raised to match. The Makefile already picks up
   every `encounters/*.txt`.
4. Run the checks (part 7), then regenerate the catalogue rows.

### 4.6 THE AUTHORING RULES (REGULUS-SPEC §23.17 (23.17.2), REGULUS-SPEC §23.3)

- ONE ship OR one big item a record. No encounter depends on a ship and a
  station together, and a ship ARRIVEs only where the place can be held
  (never a beacon).
- A record with no spawn needs a talk. An `ARRIVE`/`SHORT` record names
  places and not open space.
- A faction set speaks in its faction's voice (part 8), UPPER CASE, inside
  the narrow card. A `$` amount counts as five digits.
- A ship's talks go under `topic PARLEY` (the pilot speaks), after the
  events.
- `need` is a condition plus a take. Never follow it with a `take` of the
  same goods (they would go twice); write `take` only after a bare `has`.
- Name only items and goods that exist (part 2.3's lists).
- The LIBRARY: write natural words. Use `{@KEY}` stock lines only where
  the meaning is exactly the stock line's; `use` a shared page only where
  it carries no story, at most once an encounter, and never twice in a
  set (the packer warns).
- One talk is at most 4,608 bytes unpacked (about ten pages). A set's
  talks are cut into chunks of 4,096.

### 4.7 Meetings: unlocking a player pilot (REGULUS-SPEC §23.18)

A MEETING is where the run meets one of the five player pilots (BRAKA,
ODA, MOREL, TALIA, ISKRA; VANCE is known from the start). Its talk's
`unlock P` marks the pilot MET for the slot: META keeps it at the end of
the run, even a run that ends in death a minute later.

- **One set a pilot.** A meeting is a set of its own in `MEET_SETS`
  (`tools/rrenc.py`): `meet=<card>` (`rrship.PILOTS`' index: BRAKA 1, ODA
  2, MOREL 3, TALIA 4, ISKRA 5), `facs` the faction the pilot leans to
  (a mission's: the board that offers it), never CORE. The packer refuses
  an `unlock` of any other pilot, and a meeting set that unlocks nobody.
- **The pilot flies her own ship.** Give the record (or the mission's
  meeting STEP) `pilot=1` and a ship spawn: the speaker is then the pilot,
  so `{NAME}` and the portrait are hers. `pilot` is refused outside a
  meeting set.
- **Rare, or a mission.** Three meetings are an `ARRIVE` at weight 3 (a
  rare one, part 4.2); two are a short mission whose last step is the
  pilot (part 5). A pool meeting is had once a run: once the pilot is met,
  the record fires as nothing.
- **Three a galaxy, picked, never one already met.** The run-start roll
  picks three meeting sets among the pilots the slot has not met and loads
  them right after the always-loaded sets, before any group is drawn
  (`rrenc.FORCED`, `MEET_MAX`; REGULUS-SPEC 23.18.3). Every run of a
  galaxy has them, so write each meeting to stand alone, and keep it
  small: its bytes come out of the room every other set is drawn into.
- **A meeting mission moves forward.** It never returns to a system it
  has been to, the giver's included: pay at the last step. Two systems,
  rarely three.
- **Say it on a node.** `unlock` may not sit on a choice that ends the
  talk: the foot says `NEW PILOT MET` on the next node. Write a short
  closing node after it (`-> MET`, then `CLOSE CHANNEL : leave`).
- **Every path to the unlock.** A meeting talk's choices all lead to the
  `unlock`; the declining choice is a different road there, not a way out.
  The player chose to fly there; the meeting is the reward.
- **Small.** A meeting set is about 250-600 bytes packed. Three of them
  share the run's RAM with everything else, so keep each to two or three
  short pages.

### 4.8 Content groups: what every run loads, and moving content between them (REGULUS-SPEC §23.19)

**Since REGULUS-SPEC §23.20 (2026-12-14) EVERY RUN LOADS EVERY MISSION.** You
still write a faction's missions in its group's file, beside its encounters,
exactly as below - but the build splits each mixed group in two: its
MISSIONS (the headers, steps, offer and step talks, and any `MG..PITCH`
giver encounter that `mission N`s them) go into THE MISSION REGION, read
whole into a segment of its own every run, and its ENCOUNTERS stay a group
the roll draws. Two consequences for a writer: a giver encounter must be
named `MG<n>PITCH` (the build finds givers by that name and refuses a
`mission N` left in an encounter part), and the mission region has a size
limit (`RRE_MSEG`, 54 KB; the build stops past it - `rrbudget` prints the
spare). `mission N` still counts the headers of the talk's own group.

The disk holds more content than a run's RAM. Every set is one of two
kinds:

- **ALWAYS LOADED**: THE BASE (generated), the run's pilot's END MISSION
  (part 5.7) and three MEETINGS (part 4.7). The TUTORIAL is not a set at
  all: it is the topic store's `TUTOR` topic, resident, and so are the
  station greetings.
- **CONTENT GROUPS**: everything else - `ARRIVALS` (set 1, the events at
  suns, nebulas, comets and planets; it was called CORE), the factionless
  SKIES, DEBRIS, WAYSIDE, LANES, FINDS and CROSSINGS, and the FACTION
  groups (two a faction, four for THE FEDS, THE ORG and THE KLANG), which
  are **MIXED**: each holds its faction's encounters AND its missions
  (REGULUS-SPEC §23.19 (23.19.9)):

  | group | faction | missions |
  |---|---|---|
  | GUILD | MERIDIAN | AUDITOR'S BAGS, FUTURES CONTRACT (and the trader ENCTRAD) |
  | MINE | GORSE CO | THE SPARE PUMP, DEAD AIR, THE TREMOR (and ENCPROS) |
  | LOCAL9 | SCALLYWAGS | THE PICKET LINE, HOT CARGO |
  | TOLLS | THE FEDS | WANTED: 1 PIRATE, CUTTER 9, FORM 1 (and ENCPATR) |
  | PROGRAMME | THE ORG | PREFERRED CLIENT, REPOSSESSION |
  | HALL | THE KLANG | THE DRY FEAST, THE THIN MEAD, THE LONG TABLE |
  | LEDGER | MERIDIAN | THE SAMPLE CASE, PRICE OF SALT, THE LOST LEDGER, A GOOD OMEN (its seer MG19PITCH; MERFAIR, MERAPPR) |
  | SHAFT | GORSE CO | CORE SAMPLES, THE CANARY, SHIFT CHANGE, SAFETY FIRST (its inspector MG23PITCH; GORPINNED, GORISSUE) |
  | UNION | SCALLYWAGS | THE UNION PICNIC, THE STRIKE FUND, SCAB WATCH, THE NEW MEMBER (its steward MG27PITCH; SCWFUND, SCWDO) |
  | BUREAU | THE FEDS | THE CENSUS, STAMP DUTY, LOST PROPERTY, SAFE CONDUCT (its clerk MG31PITCH; FEDCLAIM, FEDMEDAL) |
  | REWARDS | THE ORG | MYSTERY SHOPPER, THE GIFT BASKET, THE RECALL, PLATINUM TOP-UP (its concierge MG35PITCH; ORGSILVER, ORGREFUND) |
  | SAGAS | THE KLANG | THE BOAST, THE HONEY RUN, THE SAGA STONE, THE INVITATION, THE LOST HORN (its skald MG40PITCH; KLADEBT, KLAJUDGE) |
  | BAZAAR | MERIDIAN | THE SPICE COUNT, THE BRASS SCALES, THE CONSIGNMENT, MARKET DAY (MERTALLY, MERTASTE, MERFUEL, MERAUCT, MERCLERK; EVSTALL, EVBOTTLE) |
  | STRATA | GORSE CO | THE DRILL BIT, THE SAFETY DRILL, THE ASSAY (GORSURVEY, GORCANTEEN, GORQUIZ, GORSPARE, GORBONUS; EVGEODE, EVSOLAR) |
  | CHAPEL | SCALLYWAGS | THE RAFFLE PRIZE, THE BALLOT BOX, SOLIDARITY RUN (SCWFUEL, SCWMEET, SCWBANNER, SCWLEAF, SCWRETIRE; EVWELL, EVNUMBERS) |
  | FAIRWAY | all three | THE FORTUNE (MERIDIAN), THE LOST HELMET (GORSE CO), THE TEA URN (SCALLYWAGS) (EVSALVAGE, EVGARDEN, EVCELL, EVTANKER, EVFERRY) |
  | WAYPOST | GORSE CO | THE SURVEY LINE (EVPOSTBOX, EVMOTHS, EVLOGBOOK, EVGLASS, EVSMITH, EVRACERS) |
  | PERMITS | THE FEDS | THE SPEED TRAP, THE AUDIT TRAIL, FORM 7B (FEDFUEL, FEDREBATE, FEDCHART, FEDEXAM; EVBOWSER) |
  | CHECKPOINT | THE FEDS | DIPLOMATIC BAG, THE MANIFEST (its patrol MG59PITCH; FEDDETOUR, FEDTOPUP, FEDWITNESS, FEDSURPLUS, FEDTRAIN; EVOLDNAV) |
  | CONCOURSE | THE ORG | LOYALTY SURVEY, THE WELCOME PACK (ORGFUEL, ORGQUIZ, ORGTASTE, ORGCACHE; EVCOURIER) |
  | LOUNGE | THE ORG | THE LOST CARD, THE GRAND PRIZE (its concierge MG63PITCH; ORGGOLD, ORGREDEEM, ORGBIRTH, ORGAUCTION, ORGTOUR; EVMEDDROP) |
  | LONGHOUSE | THE KLANG | CHILL THE MEAD, DUEL OF SONGS, THE CHALLENGE (KLARIDDLE, KLAFUEL, KLAGIFT, KLATALE; EVSHRINE) |
  | SHIPWRIGHT | THE KLANG | THE LONGSHIP, THE FEAST ROAD (KLASMITH, KLAWAKE, KLATOAST, KLAWAGER, KLABARD) |
  | ODDJOBS | none (every station) | THE LOST PARCEL, BEACON SWEEP, THE DRIFTING POD, WORD IN PASSING, THE SKIMMER RUN (no encounters) |
  | ERRANDS | none (every station) | THE NIGHT SHIFT, SPARE PARTS, ROCK SURVEY, THE HOMING DRONE, THE SLOW TUG (no encounters) |

  The six after the first six (2026-12-11, m16-m40) are each faction's SECOND group: its
  newer missions, the one encounter that gives a mission and two GOODWILL
  encounters (each RECORD's `facs` its faction, so it fires only in nodes
  that faction holds; REGULUS-SPEC §23.17 (23.17.6)), so a roll
  that loads the faction's first group and not its second (or the
  reverse) still has missions and encounters of that faction. The five
  after them (2026-12-11, m41-m54, ids 48-52) are a third group for each
  of MERIDIAN, GORSE CO and the SCALLYWAGS, FAIRWAY (all three: a group
  rolls where ANY of its `facs` holds a node, and each of its missions is
  posted by one of them) and WAYPOST; each mixes its missions with
  faction and factionless encounters (REGULUS-SPEC §23.17 (23.17.7)). The
  six after those (2026-12-11, m55-m68, ids 56-61) are a third and fourth
  group for each of THE FEDS, THE ORG and THE KLANG, likewise mixed.
  The last two (2026-12-13, ids 62-63) are the GENERICS
  (REGULUS-SPEC §24.14 (24.14.5)): ten FACTIONLESS in-system missions (`facs` 0 on the
  header and the group), posted at every station of every faction as the
  board's filler, in the dockmaster's own voice (`{NAME} DOCK OFFICE.`,
  no faction named). They carry no encounters, roll at a weight of 240
  (`rrenc.GEN_WEIGHT`) so nearly every run loads both, and post at a board
  weight of 2 (`GEN_BOARDW`) so a station's own faction's in-system work
  stays row 1's likelier pick. A job that comes back to the posting desk
  is a `giver dock` step whose talk pays `rep SPK 1`: the speaker is the
  station, so the standing is the giver's faction's without naming it.

  At a run's start the galaxy seed DRAWS groups by their `weight` (only
  groups whose `facs` and tier window the galaxy has), each while it fits
  the run's RAM, and then the arrivals, placements and boards pick only
  among what loaded. Because every faction group carries both, any roll
  that loads a faction's group has missions and encounters: the build
  holds every roll on the least machine to at least 2 mission headers and
  4 encounters (`rrenc.py minroll`, the build step after the pack, stops under them).

So **write every group to stand alone**: a run may load it without any
other group, or not load it. An encounter that gives a mission
(`canmsn N; mission N`) and that mission must be in the SAME group - `N`
is the Nth mission header of the talk's own set.

**Moving content between groups is a data change.** Charges, the staging
room, the pool bound and the always-loaded check are recomputed by
`rrenc.py pack` on every build; no number is kept by hand.

1. **An encounter**: move its record dict from one set's `recs` to the
   other's in `tools/rrenc.py` (`CORE`, `FIFTY`, `SHORTS`, `MSN_ENC*`), and
   move its `talk NAME ... ` block (every node) from one `encounters/*.txt`
   file to the other. A ship's talk goes under that file's `topic PARLEY`.
2. **A mission**: the missions are written once, in `MSNS`, `MSNS2` and
   `MSNS3`; a group names the ones it carries in its `msns=_msns(...)`, by
   NAME, in order. Move the name between two groups' `_msns`, move its
   `# ---- mN-...` section (its OFFER and step talks) to the top of the
   other group's file - a group's file is its MISSIONS first (no topic
   line), then its encounters - and if a talk GIVES it (`givers=0`), move
   that giving encounter too and renumber the `canmsn N; mission N` of the
   talks in BOTH groups: N counts the group's `_msns` in order. The pack
   refuses an `N` past its set's headers (REGULUS-SPEC §23.19 (23.19.6)).
3. **A new group**: a new file and a set row (`id`, `name`, `file`,
   `flags=0`, `weight`, `tlo`/`thi`, `facs`, `recs`, and `msns` if it has
   missions). Ids are bytes: 1-255, each once (0 is the base, 22-26 the
   meetings, 27-32 the end missions).
4. **Splitting one group into two** is 3 and then 1-2. **Joining** is the
   reverse; keep a group under the largest set's 4.6 KB if you can - the
   staging room is sized off the LARGEST set, and every run pays it.
5. Run part 7's checks. `rrenc.py --selfcheck` and `t_regulus_enc` derive
   what they expect from `SETS`; the catalogue (`rrenc.py catalogue`) is
   regenerated.

**Never make a group `SF_CORE`** (`flags=1`) to "make sure it loads": the
always-loaded list is the owner's (the selfcheck pins it), and every byte
of it is taken from the groups' room on the least machine.

**Sizing groups.** A group's cost is its packed bytes + 8 + 6 a record.
Smaller groups make the roll finer but each LOADED group is one disk read
at NEW RUN and CONTINUE (about half a second on the XT); larger groups
are coarser and the largest one sizes the staging room. The limits a
re-split must stay inside: 128 sets in the directory and 64 loaded a
run. A run's pool holds 255 records at most (headers, steps and
encounters alike), but since 2026-12-11 that is the ROLL's limit, not
the pack's: a group whose records would pass it is skipped like one that
does not fit the RAM, so it limits how much a run LOADS, never how much
you can write (REGULUS-SPEC §23.19 (23.19.11)). Only the always-loaded
sets - the base, the largest end mission, the three largest meetings -
must fit inside it together (14 records today; the pack stops past 255).
A station's board offers
among every station-posted header loaded: the build stops when a roll
could load more than its 64 (`ST_BELN`; raise it with `rrmsn.BOARD_ELIG`
- 2 bytes of STN an entry, 46 used today). And every roll
on the least machine must still load 2 mission headers and 4 encounters.
`rrenc.py pack` stops on any of these limits (the last, the minimums, its `minroll` step after the layout).

**Any change to the pack is a new CONTENT VERSION** (REGULUS-SPEC §23.19
(23.19.10)): a saved run CONTINUEd on a build whose `REGULUS.ENC` moved
has its mission log emptied (the END MISSION given again) and says
MISSION LOG RESET, because the log's entries name records of the old
pack. The ship, standing and everything else are kept. So a release that
changes content costs players their missions in flight, not their run.

## 5. Missions (REGULUS-SPEC §24)

A MISSION is a chain of 1-6 STEPS. A HEADER record says who gives it,
where, the pay and the OFFER talk. Each STEP is an `ARRIVE`, a `SHORT` or
a `DOCK` at a station, with a talk. Headers and steps are written in
`MSNS`, `MSNS2`, `MSNS3`, `MSNS4`, `MSNS5A`, `MSNS5B`, `MSNS6` and `MSNS7` in
`tools/rrenc.py`; each mission ships in one of its faction's MIXED content
groups (part 4.8), named in that group's `msns` (`msns=_msns(...)`, or
`MSNS4`'s, `MSNS5A`'s and `MSNS5B`'s slices for the later groups; `MSNS7`'s
twelve are APPENDED to their groups' `msns`, so no `mission N` moves), the
factionless generics (`MSNS6`) in ODDJOBS and ERRANDS (`oddjobs.txt`,
`errands.txt`), and its talks open that group's file
(`apps/regulus/art/encounters/guild.txt`, `mine.txt`, `local9.txt`,
`tolls.txt`, `programme.txt`, `hall.txt`; `ledger.txt`, `shaft.txt`,
`union.txt`, `bureau.txt`, `rewards.txt`, `sagas.txt`; `bazaar.txt`,
`strata.txt`, `chapel.txt`, `fairway.txt`, `waypost.txt`; `permits.txt`,
`checkpoint.txt`, `concourse.txt`, `lounge.txt`, `longhouse.txt`,
`shipwright.txt`). A run whose roll does not load
a group offers none of its missions. A talk-given mission's `mission N`
counts headers in its
OWN set, so its giving encounter goes in that set. (Since
REGULUS-SPEC §23.20 every mission loads every run, whichever group it
rides.) The hundred missions
are the examples to copy (m6-m15 use rolls, MISSION SITES and the
negative outcomes; m16-m40 are the POSITIVE ones the owner asked for -
"generally positive, with negatives either rolled for at a low rate or
not present" - every negative a roll's outcome of 32/256 at most, beside
a safe road, and most missions with none at all; m41-m68 are the same,
mostly IN-SYSTEM - every step `here`, `scope` 0, part 5.2.2 - and m55-m68
show how a cross-system mission refunds its lane in jump fuel; m69-m80 and
the generics g11-g20 (REGULUS-SPEC §24.14 (24.14.6)) are the SHORT form - an
offer, one or two step talks, about 305 bytes a mission in the pack).

**A step talk needs an unconditional choice** (part 1.2's "every choice
has a condition"): `need MCARGO 1` is a condition, so a step whose every
choice hands the crate over has none. The crate is aboard for as long as
the mission is (an eject CANCELS it), and every ending removes it, so the
default delivery may simply omit the `need` (`HAND IT OVER : mstep done;
givecr $0 -> PAID`, m16-m40's form) rather than add a choice that fails
the mission.

### 5.1 The header

```python
dict(name="THE SPARE PUMP", type='DELIVER', givers=8, facs=1 << 1, tlo=0, thi=7, weight=16,
     limit=0, scope=0, offer='MG1OFFER', v0=220, steps=[...])
```

| field | meaning |
|---|---|
| `name` | 1-16 characters, UPPER CASE: the log and the board show it |
| `type` | DELIVER, FETCH, HUNT, MEET, REFUEL, CHAIN, SCAN (the log's verb, the board's letter) |
| `givers` | 8 = offered on station BOARDS; 0 = only a talk's `mission N` gives it |
| `facs` | the giving factions, a bit each (`1 << (f - 1)`); 0 any |
| `tlo`, `thi`, `weight` | the tiers it is offered at, and its board weight (0 = never on a board; at most 127 - the board keeps its CROSS flag beside it) |
| `scope` | 0 IN-SYSTEM (FAILS if the player leaves the system); 1 CROSS-SYSTEM; +2 DRY (offered only where jump fuel is not sold); +4 TRUSTED (only at standing >= 4) |
| `limit` | cross-system: lanes of SLACK past the shortest way to each target, else LAPSED |
| `rival` | the faction `rival` means (0: the giver's own rival) |
| `offer` | the OFFER talk (None: the talk that says `mission N` is the offer) |
| `v0`, `v1` | the PAY and a second value, both tier-scaled. The pay is fixed at acceptance with a little seeded spread (x0.875..x1.094), and doubled for a rare BACKWARD target |

### 5.2 Steps

```python
dict(kind=0, where='here', places=_PC(N.K_PLANET), spawn=SP_CIVIL, sfac=0xFE,
     talk='MG1CREW', atonce=True)
dict(kind=STAND_SHORT, where='rival', places=_NOSTN, mflags=4, spawn=SP_FIGHT,
     sfac=0xFF, talk='MG3TAUNT', atonce=True)
dict(kind=0xFF, where='here', places=_PC(N.K_STATION), talk='MG3CLAIM')
```

| field | meaning |
|---|---|
| `kind` | 0 ARRIVE; 1..127 SHORT (its stand-off x 64 su); 0xFF DOCK (the talk opens as the station's hail, before its menu) |
| `where` | `here`, `near N`, `faction F`, `rival`, `giver`, `giver dock` (`goal` is the endgame's). Counted from the previous step's node (the giver's for step 1). `near`, `faction` and `rival` MOVE to another system - never back to the giver's, never staying; `here` stays; a DOCK `here` is any station of that system. Part 5.2.1 is the rule they must keep |
| `places` | POI classes the step may land on; a DOCK's is STATION. **Not SUN** unless the text is about the star (part 5.2.3) |
| `mflags` | 1 SITE (part 5.6), 2 ANY place of the classes, 4 KILL (done when its ship dies; FAILED when it leaves alive), 8 GONE (done when its ship leaves). **A talk that can `fight` makes the step KILL** |
| `spawn`, `ship`, `sfac` | as an encounter's. `sfac` 0xFF is the mission's RIVAL, 0xFE the GIVER's faction |
| `v0`, `v1` | the step's own values (0: the mission's) |
| `atonce` | the talk opens at the drop-out |

#### 5.2.1 Forward only (REGULUS-SPEC §24.4.1.1)

The owner: *"Multi-system missions should only move forward (and usually
span 2 systems, or rarely 3)."* A mission's systems are a PATH:

- **Never back.** No step goes to a system the mission has left - the
  giver's included. So `giver` and `giver dock` only before the first
  move (a step in the giver's own system); after a `near`, `faction` or
  `rival` step, the next is `here` or another move. The game's draw does
  the rest: a move never lands on the giver's system or the one it is in.
- **Two systems, rarely three.** One move is the norm; two moves (three
  systems) at most, and rarely.
- **Pay at the end, where the work ended.** A delivery is paid where it
  is delivered: end with a DOCK `here` (every system has a station) and
  put `mstep done; givecr $0` in that talk. Do not send the player home
  to be paid - write the giver's office into the far system instead (the
  shipped ones: the Guild's desk "by charter", the Feds' treaty desk "in
  a cupboard", the Local's drop box, the Org's desk, the Klang towing the
  ovens to the fuel).
- The packer refuses `giver` after a move, a third move, `goal`, and a
  `givecr $0` without `mstep done` (in a step with no `v0` of its own).

#### 5.2.2 In-system and cross-system (REGULUS-SPEC §24.14 (24.14.2))

A mission's `scope` must say what its route does: **0 IN-SYSTEM** when no
step moves (every `where` is `here`, a `giver` before any move, or a
DOCK `here`), **1 CROSS-SYSTEM** when one does. The pack refuses the
mismatch: an in-system mission that moves would FAIL the moment the
player left. Write in-system text as such ("IN THIS SYSTEM", "AT
{PLACE}"), never "ONE LANE ON".

**The build keeps the balance.** Over the regular missions (not the
meetings', not the end missions) neither side may fall under
`rrmsn.BALANCE_MIN_PCT` of the whole, and every faction that gives
missions must give an in-system one (`BALANCE_WAIVED`, empty). The floor
is 40%, and 60 of the 100 are in-system, 40 cross-system - exactly the
floor. A new in-system mission needs a cross-system one beside it.

#### 5.2.3 Choosing `places` (REGULUS-SPEC §24.4 (24.4.4), REGULUS-SPEC §24.14 (24.14.4))

A step that is not a DOCK and not a SITE goes to one of the system's
places of its classes **that the player has not visited yet**, picked
when the player first arrives somewhere in that system. Every system has
exactly one sun and players rarely fly to it, so a mask that holds SUN
gets the sun more often the longer the player has been there - and once
they have come through the gate and docked it can be the only choice.
That is what the owner met in play: *"a lot of missions are sending me
to the sun."*

- **Leave SUN out by default.** Put it in only when the step's text is
  about the star (m67's "THE SUN'S BLESSING" is the one shipped). A step
  whose classes are the SUN alone must also be named in
  `rrmsn.SUN_MEANT`, and the build refuses a pack where more than
  `rrmsn.SUN_MAX_PCT` (5%) of the steps can resolve to the sun.
- **Choose classes the job names**, several of them, and lean on the ones
  most systems have: PLANET (every system, three on average), GATE
  (nearly three), BELT (four systems in five), WRECK (one in two); NEBULA,
  BEACON and COMET are in fewer. A mask of only rare classes falls back
  to ANY of its classes - and ANY waits for an unvisited place of them,
  which a small system may no longer have.
- **The shared masks** in `tools/rrenc.py`: `_PCN` PLANET/NEBULA/GATE (a
  ship waiting for you), `_PCG` BEACON/GATE/PLANET (a beacon SITE's
  fallback), `_PCJ` BELT/WRECK/PLANET (a hulk's), `_NOSTN` every place
  but a station and the star (a SHORT step's interception). Salvage and
  mining want WRECK/BELT, a delivery to a settlement PLANET, a survey
  BEACON/GATE, science COMET/NEBULA, a picket or a patrol GATE.
- The text should not name a class the mask does not hold ("the star",
  "the belt"); `{PLACE}` names the SYSTEM, not the place.

### 5.3 The talk ops and the failure rules (REGULUS-SPEC §24.6, REGULUS-SPEC §24.7, REGULUS-SPEC §24.11)

- **The offer**: `canmsn 0; mission 0` acts on the board's pending offer.
  A talk that GIVES a mission directly uses `canmsn N; mission N`, where N
  is the Nth header of the set the encounter came from. `mission` always
  needs its `canmsn` in the same choice. `{PLACE}` then names the target
  node, and `{0}` the pay.
- **Mission cargo**: `room MCARGO 1; give MCARGO 1` puts the crate
  aboard; `need MCARGO 1` hands it over. A crate can never be lost to a
  `lose`, a `pinch` or a pirate's `takecargo`. Ejecting it CANCELS the
  mission.
- **Moving the chain**: `mstep 2` places step 2; `mstep done` completes
  the mission; `mstep fail` fails it. Pay it in the same choice
  (`givecr $0`) and move standing (`rep GORSE 1`, or `rep GORSE -1` for
  the bad ending).
- **The packer's rule**: in an ARRIVE or SHORT step without KILL or GONE,
  **every way to END must pass an `mstep`**. A step's place cannot be met
  twice, so an end without one would strand the mission. If ending
  without a step is meant as a failure, say so with `failend` in the
  talk.
- **A fight must be WON to move on** (REGULUS-SPEC §24.6 (24.6.1)): a
  step whose talk can end in `fight` - in any choice or any roll outcome
  - is KILL, never GONE, and fleeing it FAILS the mission (the END
  MISSION's fight is fought again instead, 5.7). In a KILL step's talk,
  every peaceful way to END says where the mission goes with an `mstep`
  (`PAY THE TOLL : ...; mstep 3`), no choice both steps and fights, and a
  peaceful end that should fail says `failend`. GONE is for a ship that
  only has to go away, with no fight in its talk.
- A step after a KILL or GONE step must be `where='giver'` or `'here'`
  (and, by 5.2.1, `'here'` once the mission has moved).
- A DOCK step's talk that ends without an `mstep` leaves the step open; it
  opens again at the next dock.
- Endings: DONE, FAILED (`mstep fail`, or leaving the system on an
  in-system mission), LAPSED (the lanes ran out), CANCELLED (the crate
  was ejected), ABANDONED (Del on the log page). Every ending removes the
  mission's crates from the hold.

#### 5.3.1 Say the fight, and every risk, before the player says yes (REGULUS-SPEC §24.14 (24.14.7))

The owner (2026-12-14): a mission with a fight says so in its
description, "so the player chooses with eyes open", and a choice that
can go badly reads as one. Two rules, both review rules (no check reads
the words):

- **The OFFER names the fight.** A mission with a fight STEP (an ambush,
  `_AMB`) says on the offer's first page that there WILL be one; a
  mission whose fight is a choice or a roll says there MAY be one. Say it
  in the giver's voice rather than as a warning label: *"RUN IT OUT. {0}
  CR, WITH DANGER MONEY: A MAIL THIEF WILL FIGHT."*, *"SING HIM A VERSE,
  OR STEEL."*, *"COLLECTORS ARE ARMED."* A talk-given mission's pitch is
  its offer. The details (who, where, the joke) can go on the TAKEN page,
  which is also where `{PLACE}` now names the ambush's place, not the
  delivery's - the offer's `{PLACE}` is always STEP 1's.
- **A choice that can cost reads as one.** A choice whose ops, or any of
  whose roll outcomes, `fight`, `mstep fail`, lower standing, take credits
  or cargo, `hurt`, `drain`, `jam`, `track`, `unrack` or `lose` must say
  so in its label or in the text on the same page (*"THE PLATE MAY SPRING
  INTO THE HULL"*, *"MY GUNS ARE PAID UP"*, `TURN THE ORG IN`, `DUMP IT
  AND RUN`). Quitting a job (`LEAVE IT`, `WALK AWAY`) reads as quitting.
  Leave a line that already signals its risk alone: the risk goes INSIDE
  the voice, a wry aside or a risky-sounding label, not over the joke.

A fight pays: `rrmsn.FIGHT_PAY` is the floor of a fight mission's V0 (a
fight step 400 in-system, 650 cross-system; a possible fight 300 / 450),
and `t_regulus_msn` holds the shares (`FIGHT_POSSIBLE_PCT`,
`FIGHT_STEP_PCT`). An ambush step's place classes are `_NOSTN` (no
station, no star), and the step after it is `here` or `giver`.

### 5.4 The board, the log and standing (REGULUS-SPEC §24.9, REGULUS-SPEC §24.10, REGULUS-SPEC §24.13)

- **The board** is the HAILS talk `BOARD`: up to 3 offers (row 1
  in-system, rows 2-3 cross-system). It is redrawn each time a lane is
  crossed, so docking again shows the same board.
- **The log** (L) holds 6 missions. Each is three 40-cell rows: the NAME
  (16) with the faction, the verb with the target node, then the lanes
  left and the pay.
- **Standing** is -16..+15 for each faction, moved by `rep`. At >= 4 the
  board offers TRUSTED missions and `ifrep` passes. At <= -8 that
  faction's stations refuse docking until a FINE is paid. Standing also
  moves that faction's station prices (from +25% to -18.75%). Use `rep`
  with small deltas: +1 for a job done, -1 or -2 for a betrayal.

### 5.5 Rewards

Pay with `givecr $0` (the fixed pay) and, when you mean it, items:
`room GOVERNOR 1; give GOVERNOR 1` (a reward is the main use of `give`
for things, REGULUS-SPEC §20.13.1). Use jump fuel (`give JFUEL 2`) or an
`upgrade`. Put an install (`fit`) on a DOCK step: in flight it goes to
the hold.

### 5.6 MISSION SITES (REGULUS-SPEC §24.4 (24.4.5), REGULUS-SPEC §22.2)

A SITE step (`mflags=1`) does not wait at an existing place. When the
step is PLACED (the offer is accepted, or the step before it moves on), it
**makes a place of its own**: a MISSION SITE, a run-time site record of
kind 12 (`MISSION`) at the step's node. The record holds the giver's
faction and the mission's log slot, and its POI is drawn as the step's
`model`. Its position comes from a seed, so the same run makes the same
site in the same place.

What the player sees:

- The site is **known at once**. No intel or scan is needed. The SYSTEM
  map draws it as a FILLED diamond and marks it `!` in the list.
- The step **fires there and only there**: at that site's own POI, never
  at another place of the same class. Write `atonce=True`, so the talk
  opens at the drop-out.
- The site is **released** when its step moves on, and when the mission
  ends for any reason (DONE, FAILED, LAPSED, CANCELLED, ABANDONED). If the
  player is in that system, its POI turns SPENT on the map at once and
  can no longer be arrived at.
- No site is ever generated, scanned, learned or made by the `site` op
  with this kind. Only a mission's step makes one.

**The fallback.** A run has **8 run-time site records**, shared with the
sites that talks make (`site`, part 2.5). With all 8 in use, step 1 greys
`NO PLACE FOR IT` at the offer (on the board and in `canmsn`). A later
SITE step is placed as ANY place of its `places` instead, and waits there
like a `mflags=2` step. So a SITE step **must still carry `places`**, and
its text must also read well at an ordinary planet, belt or wreck.

**The model** is the step's `model` field, one of eight (`rrmsn.SITE_MODELS`):

| model | what it is |
|---|---|
| 18 | the beacon |
| 19 | a rock (rock2) |
| 21 | the wreck |
| 27 | the lancer |
| 28 | the corvette |
| 50, 51, 52 | the derelict hulks |

These are drawn at or under the built-in station's cost, which is why the
list is closed (REGULUS-SPEC §18.7). This is how unused hulls become
content: a dead tanker is the corvette, a lost barge is a derelict.

**The shipped examples** (`tools/rrenc.py`'s `MSNS`, talks in
`apps/regulus/art/encounters/hall.txt`):

```python
# THE DRY FEAST (m4), step 1: the Klang's dead tanker, one lane away
dict(kind=0, where='near 1', mflags=1, model=28, talk='MG4TANK', atonce=True,
     places=_PC(N.K_WRECK, N.K_GATE, N.K_PLANET)),   # (ANY of these when the table is full)
# AUDITOR'S BAGS (m2), step 1: the guild's barge, a derelict hulk
dict(kind=0, where='near 2', mflags=1, model=51, talk='MG2BARGE', atonce=True,
     places=_PC(N.K_BELT, N.K_WRECK, N.K_PLANET)),
```

Their talks are written with `who none` (nobody speaks: the player reads
the place) and every way to END passes an `mstep`, as part 5.3 requires:

```
talk MG4TANK

node TANKER
who none
title THE TANKER GURGLE
text THE TANKER DRIFTS, COLD AND QUIET. THREE FUEL CELLS STAND RACKED IN
text ITS BAY, STILL FULL. ON EACH, IN CHALK: "FEAST".
para
text THEY WOULD FIT YOUR OWN TANKS. NOBODY WOULD KNOW.
choice LOAD THE CELLS : room MCARGO 3; give MCARGO 3; mstep 2 -> LOADED
choice FILL MY OWN TANKS : give JFUEL 2; mstep fail; rep KLANG -2 -> BURNED
choice LEAVE THEM : mstep fail; rep KLANG -1 -> LEFT
```

The OFFER talk names the site's node with `{PLACE}`, which is set once the
offer is accepted (*"OUR TANKER DIED NEAR {PLACE} WITH THREE FUEL
CELLS."*). A site in the giver's OWN system names the body it lies near
instead (a planet or a belt: *"THE CAMERA IS NEAR {PLACE}."*), and on the
map the site itself is named by what it is - BEACON, ROCK, WRECK, LANCER,
CORVETTE or DERELICT, by its model. Either way a site is NEAR `{PLACE}`,
never AT it.

`rrmsn.check_mission` (run by `rrenc.py pack`, so by `make regulus`)
refuses a SITE step with a model outside the list, a SITE step with no
`places`, a DOCK step marked SITE, and `AT {PLACE}` in a talk that places
a SITE step (the offer for step 1, or a talk with its `mstep`). `tests/regulusmsite.py` (the row
`regulus-mission-site`) shows the mark on the glass on CGA, Hercules and
VGA, and its release at an ABANDON.

### 5.7 END MISSIONS: a pilot's last job, at REGULUS (REGULUS-SPEC §25)

Every player pilot has ONE end mission, and it is the run's goal: the
run is WON at REGULUS - the star in its swarm of collector plates, the
sphere the whole run has been heading for - and only once the mission is
done there (REGULUS-SPEC §25 (25.4, 25.8)). It is always loaded for a run flown as that
pilot and never otherwise, so it costs no roll and no board: SHL gives it
into log slot 6 on the run's first frames and the log page lists it last,
with no Delete.

**Where it lives.** One encounter set per pilot,
`apps/regulus/art/encounters/end<pilot>.txt`, and one row in
`tools/rrenc.py`'s `PILOT_SETS` (`_end(card, NAME, file, steps)`). The
row is the ROUTE; the file is the TALKS.

**The route** (`rrmsn.check_end`, which the pack runs - every rule below
fails the build):

- **step 1 is `_egate(talk)`**: `where goal`, an ARRIVE at a GATE - the
  player coming through ANY gate into REGULUS. Its talk is the arrival,
  usually `who player` in the pilot's own voice, and says where to go.
- **the middle steps are `_ebody(body, talk[, ship, faction])`**: `where
  here` with `MF_FIXED`, at one of REGULUS's bodies by NAME - `LASTPORT`,
  `WAYMARK` (the beacon), `KEYSTONE` (a station of nobody on the swarm,
  an ordinary waypoint), `QUARRY`, `TAILINGS`, `SPALL`. The body fires even
  when the player has been there already (placing the step clears its
  been-here mark).
- **the END IS THE SPHERE.** The last step is `_ebody('REGULUS', talk)`:
  an ARRIVE at the star, no ship, and its talk ends `mstep done` - that is
  the win, and the talk is the pilot's ending. The step before it MAY be
  `_eapproach(talk, ship, faction)`: the last fight, SHORT of the sphere
  (the ship drops the player out on the way in - the approach's guard).
  REGULUS appears nowhere else on a route.
- **the way in starts outside the swarm**: the body just before the
  REGULUS steps is not KEYSTONE or SPALL, which sit inside the star's
  stand - a jump from there to the star goes nowhere.
- **consecutive steps at different bodies** (but for the approach and
  the arrival, both at REGULUS), at most 6 steps in all, and give each
  pilot a DIFFERENT path: the selfcheck refuses two pilots on one.
- **three HARD fights at least**: a body with a ship of one of the hard
  hulls - gunship, frigate, atlas, bigbox, warden, jalopy, talon - and a
  faction. REGULUS is tier 7, so every one of them is an endgame enemy.
- **every fight must be WON** (§25.8): a step with a ship is a KILL step
  (`_ebody` and `_eapproach` set it), and the route moves on only when the
  ship is shot down. Lose it - flee, jump away, the ship leaves - and the
  step stays open at that body: come back and it is fought again. It never
  fails.
- **no ship at a station or the beacon** (LASTPORT, KEYSTONE, WAYMARK):
  those are talk steps.
- **no** SITE, GONE, DOCK, cargo, `mstep fail` or `failend`: an end
  mission cannot fail and does not end anywhere else. `goal` and FIXED are
  refused in every other mission.

**The talks.** A talk step's talk reaches END only through an `mstep`
(`esc last`, so Esc takes the last choice). A FIGHT step's talk is the
enemy's hail, `who pilot` - `{NAME}` is the ship's pilot - and it holds
NO `mstep`: its choice is `fight`, and the kill moves the route on (an
`mstep` there would move it on unwon, and the build refuses it):

```
talk EBRDUEL
esc last

node HAIL
who pilot
text {NAME}, CHAMPION OF KHAN VORL. THE APOLOGISER COMES! SAY SORRY,
text EXILE, AND I WILL MAKE IT QUICK.
choice SORRY. EN GARDE : fight -> END
```

The fight talk opens again on every retry, so write it to be read twice.
The player's own lines are `who player` with the pilot's name as
`title`: say it in their voice (the flight lines of
docs/plans/completed/REGULUS-FACTIONS-PLAN.md 4 are the voice's sample). The
ending, at the sphere, is the pilot's climax - the shipped six open on
the SWARM answering (`who none`, `title REGULUS`: the plates turn to the
ship) and close in the pilot's own voice:

```
talk EBREND
esc last

node SWARM
who none
title REGULUS
text THE BOX DRIFTS OUT OF VORL'S WRECK AND INTO THE LIGHT OF THE PLATES.
text ...
choice GO ON -> THANKS

node THANKS
who player
title BRAKA
text THE HONOUR WAS NEVER IN IT. ...
choice THANK YOU : mstep done -> END
```

A new pilot is a new card everywhere at once (REGULUS-SPEC §25 (25.1, 25.2)): an
`rrfac.PILOTS` row at `13 + card`, an `rrship.PILOTS` and `BACKGROUNDS`
row, a `STORY<card>` talk in `art/talks/story.txt`, and an end set at id
`27 + card` - `rrenc.emit_dir` checks the ids against rrabi.inc's
`RRE_PEND0`.

## 6. Budgets a writer must respect

| budget | figure today | where to read it |
|---|---|---|
| THE RUN'S RAM (every set a run loads, plus the base) | **65,519 bytes** - a whole segment - on every machine (REGULUS-SPEC 23.19.12; 49,872 on the least, VGA/EGA, before); the base set charges 6,046 and staging 5,632 | `RR_RUNRAM_LEAST` in `build/rrgen/rrlayout.inc`; `ENC_BCHG`, `ENC_STAGE` in `build/rrgen/rrencdir.inc` |
| what a run loads today | the always-loaded sets (**8,326 bytes** at their worst: the base, an end mission, three meetings - `ENC_ESSN`) and the CONTENT GROUPS the galaxy can use, as many as fit: since the twelve mission groups of REGULUS-SPEC §24 (24.14) and the good twenty-five (REGULUS-SPEC §23.17 (23.17.6)) the 30 weighted sets charge **83,310** bytes (55,720 before m41-m68) against the **51,545** the least machine has past the essentials and the staging room, so the run-start roll now CHOOSES among them (a group over budget is SKIPPED, never overflows) | the build (`rrenc.py minroll`, after the pack) stops if the worst roll would load fewer than 2 mission headers or 4 encounters (REGULUS-SPEC §23.19 (23.19.9)); the worst roll, over every set of factions a galaxy can hold, keeps 10 headers and 66 encounters (`ENC_MINMSN`, `ENC_MINENC` in `build/rrgen/rrencmin.inc`); galaxies 0-59 load 17-21 groups of the 26-30 they can use |
| a set | shipped 4-10 records, 0.9-2.1 KB packed (the six mixed faction groups 3.2-4.7 KB: keep each under 5,121, or the staging room, sized off the largest set, grows by 512) | its charge: its bytes + 8 + 6 per record |
| one talk | at most **4,608 bytes** unpacked (about ten pages); a chunk is cut at 4,096 | `rrenc.py pack` refuses past it |
| a page | 16 rows x 25 cells (narrow), labels 23 | `rrtalk --check` |
| a node | about 24 bytes of structure plus its words; 5 short nodes about 500 bytes | `rrtalk --check`'s table (bytes, words, structure) |
| the disk | `REGULUS.ENC` 89,620 bytes for 416 records (179 encounters) and 68 missions (60,999 before m41-m68 and REGULUS-SPEC §23.17 (23.17.7)'s sixty-four encounters), about **0.33 KB an encounter** packed (the two twenty-fives about 0.26 KB); `regulus360.img` 329 of 354 clusters (25 free). The pack's part row is `OP_BIG` since it passed 65,024 bytes (REGULUS-SPEC §23.17 (23.17.7)) | `make regulus`: `os88pkg: part 16 ... len N <- build/rrgen/regulus.enc` and `os88disk: build/regulus360.img ... N/354 clusters` |
| the TOPIC STORE (resident talks) | 14,896 bytes in 6 topics; **HAILS 8,608 of the 8,704 a topic may hold** | `make regulus`: `rrtext: topics [TUTOR, STORY, SHIPS, STATION, HAILS, PARLEY]` and `rrbudget: the topic store N bytes` |
| `pinch` | at most 2 talks in the whole corpus (1 used) | `rrtalk --check` |

The run-start roll spends THE RUN'S RAM less the 16-byte head and the
staging room: **59,871 bytes**, against **96,222**
for every set and the base together (REGULUS-SPEC §23.14 (23.14.1), REGULUS-SPEC §23.12). The older "17,488
bytes, 3 sets" is the budget before wave E3, and REGULUS-SPEC keeps it
only as history.

The 360 KB disk is the long-run limit: about 200 encounters at today's
talk length does not fit the one disk (REGULUS-SPEC §23.12). Short talks,
templated words (`{NAME}`, `{PLACE}`, `{0}`) and the library are the
levers.

## 7. Before committing content: the checklist

1. `python3 tools/rrtalk.py --check`: it must pass. It walks every graph,
   every page on both cards, every op, and the `pinch` count.
2. Look at your pages (the snippet in part 1.1). Is every label legible?
   Do `{0}`/`{NAME}` lines read well at 5 and 8 cells?
3. `python3 tools/rrenc.py --selfcheck` and `python3 tools/rrmsn.py
   --selfcheck` (missions).
4. `make regulus`. Read `rrenc: ... N sets and the base, N records, N
   bytes`, the `.enc` part's length, and `regulus360.img`'s clusters.
5. Regenerate `docs/plans/completed/regulus-encounters/CATALOGUE.md`'s rows with
   `python3 tools/rrenc.py catalogue`, and keep its header.
6. **Counts are pinned by tests.** `t_regulus_enc` expects 132
   standalone encounters (the fifty, REGULUS-SPEC §23.17 (23.17.5)'s twenty-five,
   REGULUS-SPEC §23.17 (23.17.6)'s good twenty-five and REGULUS-SPEC §23.17 (23.17.7)'s
   thirty-two), `t_regulus_msn` a hundred missions and the fight shares (33 that can fight, 21 with a
   fight step, REGULUS-SPEC §24.14 (24.14.7)), and the five
   meetings (REGULUS-SPEC §23.18: three encounters, two missions, at most three a galaxy). Adding or removing one turns that row red on
   purpose; the expectation is updated with the content, by an engineer.
7. Name the suite rows that cover the change, but do not run them per
   edit (CLAUDE.md, Testing): `t_regulus_talk`, `t_regulus_enc`,
   `t_regulus_msn`, `regulus-enc-exact`, `regulus-msn-exact`,
   `regulus-enc-fifty`. They run once, in the final pass.
8. Balance: say in the commit that values are placeholders, unless a
   balance pass set them.
9. The voice: read it aloud in the faction's register (part 8). Every risk
   is signalled in the text, every cost is said by the game, and no
   comedy ships or props.

## 8. Style, from the shipped talks

**Case and length.** Everything is UPPER CASE: the font has no lower case.
Sentences are short and declarative, about two short paragraphs a page.
The first page sets the scene and the stakes, and the outcome pages are
one or two lines.

**Deadpan, not slapstick.** The humour is in the WORDS, never in a comedy
ship or prop (the owner: *"No comedy ships or props"*). The texts end on
a dry beat: *"THE COFFEE IS NOW WARM AGAIN, WHICH IS SOMETHING."*, *"THE
SCOOP SAYS A LOT OF THINGS."*, *"SOMEWHERE A FREIGHTER IS HAVING A WORSE
DAY THAN YOU."*

**Faction voices** (`library.txt`'s stock lines are their catchphrases):

| faction | voice | sounds like |
|---|---|---|
| MERIDIAN | the trading guild, mercantile and prophetic | *"THE CARGO MUST FLOW."* *"THE GUILD FORBIDS HAGGLING."* |
| GORSE CO | the mining company, safety-board fatalism | *"DAYS WITHOUT AN INCIDENT: 0."* *"YOU BECOME THE INCIDENT."* |
| SCALLYWAGS | pirates organised as a union local | *"UNION RATES."* *"FLY SAFE, NOW."* |
| THE FEDS | the FEEDERATION, a tollhouse bureaucracy | *"STAMPED AND FILED IN TRIPLICATE."* *"HAVE A REGULATED DAY."* |
| THE ORG | a rewards programme with a dark side | *"DENIAL IS POINTLESS."* preferred customers, points |
| THE KLANG | a mead hall: feasts, duels, boasts | feast-or-duel, *"GO IN GLORY"* |

**Naming.** A TALK is UPPER CASE, at most about 9 characters, prefixed by
its set or kind: `EV*` factionless events, `ENC*` the first core
encounters, `MER*` `GOR*` `SCW*` `FED*` `ORG*` `KLA*` faction encounters,
`MG<n>*` mission talks, `PAR*` parleys and `STN*` station hails. NODES are
short words naming the moment: `HAIL`, `OFFER`, `PAID`, `LEFT`, `SEIZED`,
`HOLED`. A pilot introduces itself with `{NAME}` and its outfit (*"{NAME},
MERIDIAN GUILD, FREE TRADER."*).

**Labels are what the player DOES, in their voice**: `THREAD THE FIELD`,
`HAND OVER CARGO`, `NONE OF YOURS`, `I'LL RISK IT`. Put the price in a
paying label: `PAY {0} CR`, `BUY IT, {0} CR`. The decline is the LAST
choice, so Esc takes it (`NOT TODAY`, `CLOSE CHANNEL`, `FLY ON`).
**A choice that spends credits to avoid danger is never the default**
(the owner, 2026-12-16: *"paying at the wrong time with a wrong button
press might end your run, since you might not be able to buy fuel, where
as combat is just danger/time"*). Where a node offers PAY beside a fight -
a toll, a fine, a demand - write `default` before the refusal (`NO DEAL`,
`REFUSE`, `NOT PAYING`), or before a free way out the talk offers
(`LEAVE THE ZONE`), so a stray Enter fights or walks, never pays. Keep PAY
visible and priced; `--check` refuses a paying default beside a fight
(REGULUS-SPEC §20.8.2). The cursor never starts on a GREYED choice: it moves
on to the next one that is not (REGULUS-SPEC §20.8.4), so a demand's
default must have no condition, or `--check` asks you to make it so when a
PAY could inherit the cursor. A `NO ROOM, LEAVE IT` choice (`ifnoroom`,
always last) is marked `default`: a full hold starts on it, and while it is
hidden the cursor starts from the first choice.
**A decline is answered**: where the speaker asked for something (a price,
a fee, goods, a job), the decline goes to a short page of its own - one
to three lines in the speaker's voice saying why they go, and naming any
cost - whose one choice leaves. `--check` refuses a bare `leave -> END`
there (REGULUS-SPEC §20.10 point 8). A sign-off after a finished deal
(`SAFE TRAVELS` on the PAID page) stays a bare `leave`.

**Signalling risk when the odds are hidden.** The text says what CAN
happen and what the safe road costs. The player weighs words, not
percentages:
- name the danger and its object: *"ONE MAY FIND THE HULL"*, *"THE STORM
  MAY BITE THE HULL"*;
- price the alternative exactly: *"THE LONG WAY ROUND COSTS A LANE OF
  JUMP FUEL"*;
- a bluff's label carries the tone: `I'LL RISK IT`, `NO DEAL`;
- `drain` before a `fight` is always foreshadowed in the words;
- a utility that shifts the odds is hinted (*"THE SCANNER SAYS..."*), and
  HELPED confirms it afterwards.

**Never silent.** Every gain or loss is said in the foot strip by the game
(`HULL -10%`, `FOOD -3`, `CHART: NAME`, `SHIP FULL: SOME LEFT`). The text
should not repeat the number. Let the outcome page say what it FELT like.
