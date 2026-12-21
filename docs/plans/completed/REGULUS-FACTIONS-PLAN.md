# Regulus Run: factions and pilots - a proposal

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** BUILT: the factions, their areas, hulls and liveries, the station talks and parleys, the eighteen pilots and their faces - and F6's met pilots since (the meetings' `unlock`, all six backgrounds in `rrship.BACKGROUNDS`, SPEC 23.18). Q108-Q110 go to the owner's open-questions triage. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

Status: **APPROVED (the owner, 2026-12-08) and PARTLY BUILT** - REGULUS-SPEC
21 is the contract for what was built. Built (`RR_ABI` 101, `RR_SIMVER` 43,
`GENVER` 3, `GALVER` 2): the faction table (`tools/rrfac.py`), the six
station talks and six parleys in the game (topics HAILS and PARLEY, the
hail by the station's hash, the re-hail by faction), every faction's
fighters and raiders parleying, the 18 pilots' ids and names, the pilot
picked by faction and the seed (both of a faction's met), the sixteen new
portraits (`tools/rrfacegen.py`), THE PILOT STORE - each pilot's own face
and lines in the cockpit, the hail and the conversation box, the player's
by the run's card (SPEC 21.8) - BRAKA's card, six sectors. *Re-synced
2026-12-08 (`7bd0f1d6f`, `RR_ABI` 111):* **since built** - the faction
AREAS in every system and the node's second faction (F4/F5: `GENVER` 6,
`GALVER` 3, `RR_ABI` 104, SPEC 21.5, 21.10), every faction's hulls and
liveries (`RR_ABI` 99, SPEC 11.6.2), the galaxy scan's lines (21.11) and
the facts of the systems seen (`RR_ABI` 110, 21.14). NOT built: the met
talks' `unlock` (F6, drafted). The wave table (5.7) was written before the
areas landed: where it says PART or PREPARED for F4 and F5, SPEC 21.5 and
21.12 are the built state. Open from building it: REGULUS-OPEN-QUESTIONS
Q108-Q110. The owner's answers to section 7 are under it.

The owner, 2026-12-08: *"Then lets start on pilots and factions. Factions
will be present in generated systems, in overlapping areas within the
system. They determine the ships you fight when interdicted (or in the
future, the encounters you get), and which pilots you are fighting. The
pilots have their own lines. A station's faction determines the hail text.
... the universe is full of twobit knockoffs. ... I want 6 factions, each
with 2 pilots. Player pilots will appear in universe later as meetable
characters you can unlock - so I think this means a total of 18 pilots.
Give me a space estimate on that."*

What it replaces: the four placeholder factions (`rrnav.FACTIONS`:
MERIDIAN, GORSE CO, PIRATES, LANE GUARD; `rrgal.OWN_FACTIONS`,
`FACTION_STATION`, `SECTOR_FACTIONS`), the two voice pools that stand in
for factions (`comms.txt`'s RAIDER and MILITARY), the one enemy pilot
(KRAG, REGULUS-SPEC 13.5.2), the placeholder player pilots
(`rrship.PILOTS`) and the station's one hail (`talks/station.txt`).
REGULUS-PLAN *Open work* row 21 and Phase 4b's "factions" are what it
serves; rows 22 (encounters), missions, trading and scanning hang off it
(section 5.6).

**Contents**: 1 the six factions - 2 station hails - 3 the twelve faction
pilots - 4 the six player pilots - 5 the mechanics and the waves - 6 the
space estimate - 7 open questions.

## 1. The six factions

Every faction is a two-bit knockoff of a trope everybody knows, with its
own name - THE ORG is the model. **The WORD** is what `{FACTION}` expands
to in the scan and hail templates (`rrgal.FACTION_WORDS`) and what the
galaxy map's line shows: at most 10 cells.

| # | name (WORD) | alternates | the knockoff | voice |
|---|---|---|---|---|
| 1 | **THE ORG** (THE ORG) | ORG PLUS, MEGAMART PRIME, THE COLLECTIVE DEAL | the assimilating cube-dwelling cyborg hive, run as a supermarket loyalty scheme | "WE", ad copy, everything a DEAL; resistance voids the warranty |
| 2 | **THE FEEDERATION** (THE FEDS) | LANE GUARD (today's), UNITED TOLLWAYS, STARFEE COMMAND | the utopian star federation in pyjama uniforms, reduced to toll cops: *"to boldly charge"* | captain's-log grandeur, regulation numbers, forms in triplicate |
| 3 | **SCALLYWAGS LOCAL 9** (SCALLYWAGS) | THE BLACK FLAG CO, THE JOLLY RODGERS, BUCCANEERS UNION | space pirates (eyepatch, skull flag) who are also a trade union | pirate brag plus union rules: tea breaks, overtime, "union rates apply" |
| 4 | **GORSE CO** (GORSE CO) | GORSE HEAVY INDUSTRIES, WAYLAID MINING, DIGCORP | the faceless mining megacorp of the haunted-freighter films: company town, company scrip, "crew expendable" | safety posters and memos; "DAYS WITHOUT AN INCIDENT: 0" |
| 5 | **THE MERIDIAN GUILD** (MERIDIAN) | THE FREIGHT GUILD, THE LOGISTICATE, THE SPACING-ISH GUILD | the desert epic's mystic navigators' guild - *the spice must flow* becomes **THE CARGO MUST FLOW** | serene prophecy about tracking numbers and delivery windows |
| 6 | **THE KLANG** (THE KLANG) - *recommended* | HONOURBOUND, THE GRAWR, THE BLOODWINE CLANS | the ridged-forehead honour-warrior race: opera, duels, blood wine, "a good day to die" | shouting, poetry, third-person boasts; never takes coin |

**The sixth slot, the options** (recommendation: **THE KLANG**):

| option | the knockoff | for | against |
|---|---|---|---|
| **THE KLANG** (recommended) | honour warriors | the only faction that cannot be BOUGHT - a parley it answers with a duel or a FEAST (your cargo), never credits: a different choice for the player; a loud voice nobody else has | none of weight |
| THE UPRISING (*BY YOUR COMMAND LINE*) | the robot rebellion, still on a free trial and nagging to update | the existing PICKET hull is a drone interceptor; a great deadpan voice | a second hive beside THE ORG: two "we are many" factions blur |
| THE ORDER OF THE GLOWSTICK | laser-sword monks with flashlights | a mystic voice | THE MERIDIAN GUILD is already the mystic one |

**What each is, and how it treats you**:

| faction | military / civil | stations (model: `rrgal` today, the hull agent's later) | treats the player | colours, materials (NPC hulls only: SPEC 13.2.1 keeps the cockpit unmarked) | hull character (for the hull agent) |
|---|---|---|---|---|---|
| THE ORG | military, and SELLS | one kind: a CUBE "megastore" (today M_HUB) | hostile salesmen: interdicts to sell a MEMBERSHIP (pay and it leaves, refuse and it fights); stations dock anyone and upsell | lurid green on black, glossy plastic, price-tag orange | a box: a crate with fins, slab sides, a glowing "SALE" strip |
| THE FEDS | military | forts - TOLLHOUSES (M_BASTION, as LANE GUARD's today) | TOLLS: interdicts to FINE you (pay, have the hold impounded, or fight); stations neutral | white and pale blue, gold piping, decals and stencils everywhere | a saucer with two nacelles, on a budget: a dish on struts |
| SCALLYWAGS | military (raiders) | hidden havens: OUTPOST, HOLDFAST by the word | hostile: pay, hand over the cargo, or fight (today's PIRATE talk) | violet (the raiders' channel ground already), rust, bone white, patches | the raider's wedge, bolted-on scrap, a figurehead |
| GORSE CO | **civil** (miners, haulers), a few COMPANY SECURITY gunships | REFINERY, FOUNDRY, YARDS (M_REFINERY) | neutral; security INSPECTS (a fee, or the hold confiscated "for safety"); sells ore, buys salvage | hazard yellow and black chevrons, scuffed grey steel | a tug: a cab on a frame of girders, a big claw |
| MERIDIAN | **civil** (freighters), courier escorts | HUB, MARKET, DEPOT, HAVEN (M_HUB, M_SPINDLE) | neutral traders: the best market; escorts charge a ROUTING FEE only for a lane you block | cream, saffron and gold, round cargo pods, pinstripes | a long spine of round pods, a navigator's blister |
| THE KLANG | military | forts - MEAD HALLS (M_BASTION) | hostile but honourable: a CHALLENGE - fight, or feed them (your cargo); credits are an insult | blood red, bronze, dark leather brown | a bird of prey on a budget: swept wings, a beak, spikes |

**Relations** (who fights whom when two areas meet; `rep` later reads the
same table - section 5.6). `++` allied, `+` friendly, `0` indifferent,
`-` rivals, `--` war:

| | ORG | FEDS | SCALLYWAGS | GORSE | MERIDIAN | KLANG |
|---|---|---|---|---|---|---|
| **ORG** | | - (fined for false advertising) | + (buys stolen goods for points) | - (hostile takeover pending) | -- (price war) | -- (honour cannot be bought) |
| **FEDS** | - | | -- | + (bribes, called "fees") | ++ (tolls are trade) | - (a treaty nobody reads) |
| **SCALLYWAGS** | + | -- | | -- (prey) | -- (prey) | + (worthy foes, drinking partners) |
| **GORSE** | - | + | -- | | + (ships its ore) | 0 |
| **MERIDIAN** | -- | ++ | -- | + | | 0 |
| **KLANG** | -- | - | + | 0 | 0 | |

## 2. The station hails

**The format and its limits** (REGULUS-SPEC 20.3, 20.4; `tools/rrtalk.py`):
a talk is NODES; a node's text wraps to **25 cells** on the 320-wide cards
and **42** on Hercules; a page holds **16 rows** narrow (the title row, a
blank, the text with a blank row between paragraphs, a blank, the
choices); a choice label is **at most 23 cells**; the font is **upper case
only** (ASCII 32-95, SPEC 13.4); `{NAME}` is the speaker's name (a
station's: 8 cells). The text TYPES at 36 characters a second, so THE
ORG's row of dots is a real half-second pause on the glass.

**The shape**: one talk per faction - today's STNHAIL nodes (HAIL, OFFER,
CLEARED, BYE) with **three HAIL variants** sharing one OFFER, CLEARED and
BYE, the opener picking the variant from the station's POI hash (section
5.4). A **REFUSED** node is drafted for each faction for when standing
exists (`rep`, Phase 4b): it needs a condition the guest does not have
(`ifrep`, section 5.5), so it is not in the shipped graph until then.
**The re-hail** is the viewfinder's line when you press C at a station you
have already docked at (`rrgal.HAIL_TEMPLATE`, a paragraph of at most 240
characters; today one template, *"{NAME} CONTROL. A {FACTION} STATION
..."*) - one per faction.

Every block below is in `rrtalk.py`'s source format and passed its page
and width checks (section 6.1).

### 2.1 THE ORG

```rrtalk
talk STNORG

node HAIL1
who station
text WE ARE THE ORG.
para
text YOU WILL BE INTEGRATED ..................
para
text INTO OUR REWARDS PROGRAM!
para
text DENIAL IS POINTLESS. PREPARE TO SAVE!
choice REQUEST DOCKING -> CLEARED
choice BROWSE THE DEALS -> OFFER
choice NO THANK YOU -> BYE

node HAIL2
who station
text {NAME} WELCOMES YOU, VALUED GUEST. YOU HAVE BEEN PRE-APPROVED.
para
text YOUR DISTINCTIVENESS WILL BE ADDED TO OUR MAILING LIST.
choice REQUEST DOCKING -> CLEARED
choice BROWSE THE DEALS -> OFFER
choice NO THANK YOU -> BYE

node HAIL3
who station
text ATTENTION, SHOPPER. RESISTANCE IS FUTILE. SO IS READING THE TERMS.
para
text DOCK NOW AND RECEIVE ONE (1) FREE AIRLOCK.
choice REQUEST DOCKING -> CLEARED
choice BROWSE THE DEALS -> OFFER
choice NO THANK YOU -> BYE

node OFFER
who station
text TODAY ONLY, EVERY DAY:
services
choice REQUEST DOCKING -> CLEARED
choice NO THANK YOU -> BYE

node CLEARED
who station
text BERTH ASSIGNED. KEEP YOUR LOYALTY CARD VISIBLE AT ALL TIMES.
para
text YOU ARE ONE OF US NOW. *ONE OF OUR CUSTOMERS.
choice DOCK : dock -> END

node BYE
who station
text WE WILL REMEMBER YOU. WE REMEMBER EVERYONE. IT IS IN THE TERMS.
choice CLOSE CHANNEL -> END

node REFUSED
who station
text YOUR MEMBERSHIP HAS BEEN SUSPENDED. PLEASE PROCEED TO THE EXIT.
para
text THE EXIT IS SPACE.
choice CLOSE CHANNEL -> END
```

Re-hail: `{NAME} CONTROL. WELCOME BACK, VALUED MEMBER. YOUR POINTS HAVE EXPIRED. DOCKING IS OPEN AND SO ARE WE, ALWAYS.`

### 2.2 THE FEEDERATION

```rrtalk
talk STNFED

node HAIL1
who station
text THIS IS {NAME} TOLLHOUSE, FOR THE COLLECTIVE FEEDERATION OF WORLDS.
para
text STATE YOUR NAME, PURPOSE AND PREFERRED METHOD OF PAYMENT.
choice REQUEST CLEARANCE -> CLEARED
choice LIST YOUR SERVICES -> OFFER
choice JUST PASSING -> BYE

node HAIL2
who station
text SPACE. THE FINAL FRONTIER. TOLLS APPLY.
para
text THIS IS {NAME}. OUR MISSION: TO BOLDLY CHARGE WHERE NO ONE HAS CHARGED BEFORE.
choice REQUEST CLEARANCE -> CLEARED
choice LIST YOUR SERVICES -> OFFER
choice JUST PASSING -> BYE

node HAIL3
who station
text {NAME} TO UNKNOWN VESSEL. YOU ARE IN A NO-HOVER ZONE.
para
text HAVE YOUR PAPERWORK, ITS PAPERWORK AND A PEN READY.
choice REQUEST CLEARANCE -> CLEARED
choice LIST YOUR SERVICES -> OFFER
choice JUST PASSING -> BYE

node OFFER
who station
text SERVICES UNDER SECTION 9, SUBJECT TO FORM 9-A:
services
choice REQUEST CLEARANCE -> CLEARED
choice JUST PASSING -> BYE

node CLEARED
who station
text CLEARANCE GRANTED, BAY TWO. MIND THE LINE. NOT THAT LINE. THE OTHER LINE.
para
text WELCOME TO {NAME}.
choice DOCK : dock -> END

node BYE
who station
text NOTED. YOUR DEPARTURE IS LOGGED, STAMPED AND FILED IN TRIPLICATE. FLY WITHIN THE LINES.
choice CLOSE CHANNEL -> END

node REFUSED
who station
text DOCKING DENIED: FINES OUTSTANDING. PLEASE TAKE A NUMBER.
para
text THE NUMBER IS NEVER.
choice CLOSE CHANNEL -> END
```

Re-hail: `{NAME} TOLLHOUSE. RETURNING VESSEL ON FILE. YOUR FILE IS ALSO ON FILE. CLEARANCE IS OPEN; THE FEES ARE POSTED.`

### 2.3 SCALLYWAGS LOCAL 9

```rrtalk
talk STNSCW

node HAIL1
who station
text OI! THIS IS {NAME}. WHO ARE YOU, AND WHAT'S IN YOUR HOLD?
para
text DON'T LIE. WE'LL CHECK. WE ALWAYS CHECK.
choice WANT TO DOCK -> CLEARED
choice WHAT YOU GOT? -> OFFER
choice NEVER MIND -> BYE

node HAIL2
who station
text AHOY, {NAME} HERE. SCALLYWAGS LOCAL 9, PROUDLY UNION.
para
text NO FEDS, NO ORG, NO QUESTIONS. WELL. A FEW QUESTIONS.
choice WANT TO DOCK -> CLEARED
choice WHAT YOU GOT? -> OFFER
choice NEVER MIND -> BYE

node HAIL3
who station
text YOU FOUND {NAME}. NOBODY FINDS {NAME}.
para
text ...RIGHT. KEEP YOUR GUNS COLD AND YOUR WALLET WARM.
choice WANT TO DOCK -> CLEARED
choice WHAT YOU GOT? -> OFFER
choice NEVER MIND -> BYE

node OFFER
who station
text WE GOT WHAT WE GOT. DON'T ASK WHERE IT CAME FROM:
services
choice WANT TO DOCK -> CLEARED
choice NEVER MIND -> BYE

node CLEARED
who station
text BERTH THREE. THE ONE WITHOUT THE BODY IN IT.
para
text WELCOME TO {NAME}, MATEY. MANDATORY TEA BREAK AT SIX.
choice DOCK : dock -> END

node BYE
who station
text SUIT YOURSELF. YOU NEVER SAW US. WE SAW YOU, THOUGH.
choice CLOSE CHANNEL -> END

node REFUSED
who station
text NOT TODAY, GRUB. YOUR FACE IS ON OUR WALL. THE DARTBOARD WALL.
choice CLOSE CHANNEL -> END
```

Re-hail: `{NAME}. OH, IT'S YOU. FINE. COME IN, WIPE YOUR FEET, DON'T TOUCH THE LOOT.`

### 2.4 GORSE CO

```rrtalk
talk STNGOR

node HAIL1
who station
text {NAME}, A GORSE CO FACILITY.
para
text THIS STATION HAS GONE 0 DAYS WITHOUT AN INCIDENT. PLEASE DO NOT BE THE INCIDENT.
choice REQUEST A PAD -> CLEARED
choice COMPANY STORE? -> OFFER
choice JUST PASSING -> BYE

node HAIL2
who station
text GORSE CO WELCOMES VISITORS. VISITORS ARE NOT EMPLOYEES. EMPLOYEES ARE NOT VISITORS.
para
text PLEASE CONFIRM WHICH YOU ARE.
choice REQUEST A PAD -> CLEARED
choice COMPANY STORE? -> OFFER
choice JUST PASSING -> BYE

node HAIL3
who station
text {NAME} DISPATCH. SHIFT CHANGE IN FOUR MINUTES.
para
text IF YOU'RE DOCKING, DOCK. IF YOU'RE A ROCK, WE'LL MINE YOU.
choice REQUEST A PAD -> CLEARED
choice COMPANY STORE? -> OFFER
choice JUST PASSING -> BYE

node OFFER
who station
text COMPANY STORE IS OPEN. SCRIP ACCEPTED, CREDITS TOLERATED:
services
choice REQUEST A PAD -> CLEARED
choice JUST PASSING -> BYE

node CLEARED
who station
text PAD SIX. HARD HAT AREA. HARD HATS ARE EXTRA.
para
text WELCOME TO {NAME}.
choice DOCK : dock -> END

node BYE
who station
text ROGER. KEEP OUT OF THE BLAST ZONE. THE BLAST ZONE IS WHEREVER WE SAY.
choice CLOSE CHANNEL -> END

node REFUSED
who station
text ACCESS DENIED. YOUR BADGE HAS EXPIRED. YOU NEVER HAD A BADGE.
choice CLOSE CHANNEL -> END
```

Re-hail: `{NAME} DISPATCH. PAD OPEN. DAYS WITHOUT AN INCIDENT: STILL 0.`

### 2.5 THE MERIDIAN GUILD

```rrtalk
talk STNMER

node HAIL1
who station
text THE CARGO MUST FLOW.
para
text {NAME} HAS FORESEEN YOUR ARRIVAL, IN A WINDOW BETWEEN EIGHT AND NEVER.
choice REQUEST A BERTH -> CLEARED
choice WHAT DO YOU PROVIDE? -> OFFER
choice I'LL BE ON MY WAY -> BYE

node HAIL2
who station
text WELCOME, TRAVELLER. THE GUILD SEES ALL ROUTES. YOURS IS... INEFFICIENT.
para
text WE CAN HELP. FOR A FEE.
choice REQUEST A BERTH -> CLEARED
choice WHAT DO YOU PROVIDE? -> OFFER
choice I'LL BE ON MY WAY -> BYE

node HAIL3
who station
text {NAME} RECEIVING. YOUR TRACKING NUMBER IS BEING FOLDED THROUGH SPACE.
para
text HOLD STILL WHILE WE SCAN YOUR DESTINY.
choice REQUEST A BERTH -> CLEARED
choice WHAT DO YOU PROVIDE? -> OFFER
choice I'LL BE ON MY WAY -> BYE

node OFFER
who station
text THE GUILD PROVIDES. THE GUILD INVOICES:
services
choice REQUEST A BERTH -> CLEARED
choice I'LL BE ON MY WAY -> BYE

node CLEARED
who station
text YOUR BERTH WAS CHOSEN BEFORE YOU WERE BORN. IT IS BAY FIVE.
para
text WELCOME TO {NAME}.
choice DOCK : dock -> END

node BYE
who station
text THE ROUTE PARTS. MAY YOUR HOLD STAY FULL AND YOUR SIGNATURE LEGIBLE.
choice CLOSE CHANNEL -> END

node REFUSED
who station
text THE GUILD HAS FORESEEN YOU. IT DID NOT ENJOY IT. TURN AWAY.
choice CLOSE CHANNEL -> END
```

Re-hail: `{NAME}. THE GUILD KNEW YOU WOULD RETURN. IT ALWAYS KNOWS. A BERTH IS OPEN; THE CARGO MUST FLOW.`

### 2.6 THE KLANG

```rrtalk
talk STNKLA

node HAIL1
who station
text WHO APPROACHES THE MEAD HALL OF {NAME}?!
para
text SPEAK YOUR NAME, YOUR DEEDS AND YOUR SHOE SIZE!
choice I SEEK A BERTH -> CLEARED
choice WHAT HAS THE HALL? -> OFFER
choice I PASS BY -> BYE

node HAIL2
who station
text HAH! A STRANGER! {NAME} GREETS YOU WITH A HEADBUTT OF WELCOME.
para
text IT IS CEREMONIAL. MOSTLY.
choice I SEEK A BERTH -> CLEARED
choice WHAT HAS THE HALL? -> OFFER
choice I PASS BY -> BYE

node HAIL3
who station
text TODAY IS A GOOD DAY TO DOCK! {NAME} HAS SONGS, MEAT AND A REPAIR BAY.
para
text THE REPAIR BAY ALSO SINGS.
choice I SEEK A BERTH -> CLEARED
choice WHAT HAS THE HALL? -> OFFER
choice I PASS BY -> BYE

node OFFER
who station
text THE HALL OFFERS, AS THE ANCESTORS DECREED:
services
choice I SEEK A BERTH -> CLEARED
choice I PASS BY -> BYE

node CLEARED
who station
text ENTER, AND BE LOUD! THE BERTH OF THE THIRD AXE. WIPE YOUR BOOTS ON THE ENEMY.
para
text WELCOME TO {NAME}.
choice DOCK : dock -> END

node BYE
who station
text YOU PASS BY?! ...FINE. GO. WE WILL SING ABOUT HOW YOU LEFT. IT WILL BE A SHORT SONG.
choice CLOSE CHANNEL -> END

node REFUSED
who station
text YOU HAVE NO HONOUR IN THIS HALL! COME BACK WITH A SCAR.
choice CLOSE CHANNEL -> END
```

Re-hail: `{NAME}! THE STRANGER RETURNS! WE SAVED YOU SOME MEAT. DO NOT ASK WHAT KIND.`

### 2.7 The interdiction hails: a parley per faction

Today only the PIRATES parley (SPEC 20.8: `rrnav.PARLEY`, the PIRATE
talk). Each faction gets its own parley talk, which is how "how it treats
you" reaches the player. Only ops the guest has today (`ifcr`, `takecr`,
`ifcargo`, `takecargo`, `fight`, `leave`); `{NAME}` is the PILOT's name,
`{0}` the demand by tier (`rrnav.DEMAND`, the economy pass's to tune).
SCALLYWAGS keep today's PIRATE talk's graph with the words in voice.

```rrtalk
talk PARORG

node OFFER
who pilot
text {NAME} OF THE ORG. CONGRATULATIONS! YOU ARE PRE-SELECTED FOR PLATINUM MEMBERSHIP.
para
text ONE EASY PAYMENT OF {0} CREDITS. RESISTANCE VOIDS THE WARRANTY.
choice JOIN FOR {0} CR : ifcr $0; takecr $0 -> JOINED
choice UNSUBSCRIBE -> REFUSED

node JOINED
who pilot
text WELCOME, VALUED MEMBER! YOUR CARD WILL ARRIVE IN SIX TO EIGHT LIGHT YEARS.
choice CLOSE CHANNEL : leave -> END

node REFUSED
who pilot
text YOUR CALL IS IMPORTANT TO US. PLEASE HOLD... FOR WEAPONS.
choice WEAPONS FREE : fight -> END

talk PARFED

node FINE
who pilot
text THIS IS {NAME}, FEEDERATION LANE PATROL. YOU ARE IN VIOLATION OF REGULATION 47-B: EXISTING WITHOUT A PERMIT.
para
text THE FINE IS {0} CREDITS.
choice PAY {0} CR : ifcr $0; takecr $0 -> PAID
choice IMPOUND MY CARGO : ifcargo -> IMPOUND
choice CONTEST IT -> APPEAL

node PAID
who pilot
text PAYMENT LOGGED. HAVE A REGULATED DAY.
choice CLOSE CHANNEL : leave -> END

node IMPOUND
who pilot
text OPEN YOUR HOLD FOR IMPOUNDING. YOU MAY APPLY FOR ITS RETURN ON FORM 6. FORM 6 IS ALSO IMPOUNDED.
choice OPEN THE HOLD : ifcargo; takecargo -> TAKEN
choice CONTEST IT -> APPEAL

node TAKEN
who pilot
text CARGO IMPOUNDED. YOU ARE FREE TO GO. FREE IS A FIGURE OF SPEECH.
choice CLOSE CHANNEL : leave -> END

node APPEAL
who pilot
text APPEAL RECEIVED. APPEAL DENIED. ENFORCEMENT WILL NOW BEGIN.
choice WEAPONS FREE : fight -> END

talk PARSCW

node DEMAND
who pilot
text {NAME}, SCALLYWAGS LOCAL 9. THIS LANE'S UNION TERRITORY, AND PASSAGE IS {0} CREDITS.
para
text PAY UP OR WE TAKE IT OFF YOUR WRECK. UNION RATES.
choice PAY {0} CR : ifcr $0; takecr $0 -> PAID
choice HAND OVER CARGO : ifcargo -> CARGO
choice NO DEAL -> REFUSED

node PAID
who pilot
text PLEASURE. THE LANE'S YOURS. DON'T LET US SEE YOU TWICE.
choice CLOSE CHANNEL : leave -> END

node CARGO
who pilot
text OPEN YOUR HOLD AND KEEP YOUR HANDS OFF THE TRIGGER. WE TAKE THE LOT.
choice OPEN THE HOLD : ifcargo; takecargo -> TAKEN
choice NO DEAL -> REFUSED

node TAKEN
who pilot
text LOVELY DOING BUSINESS. FLY SAFE, NOW.
choice CLOSE CHANNEL : leave -> END

node REFUSED
who pilot
text YOUR FUNERAL. STRIKE'S OVER, LADS!
choice WEAPONS FREE : fight -> END

talk PARGOR

node INSPECT
who pilot
text {NAME}, GORSE CO SECURITY. RANDOM SAFETY INSPECTION. HOLD STILL AND DO NOT LICK ANYTHING.
para
text THE INSPECTION FEE IS {0} CREDITS.
choice PAY {0} CR : ifcr $0; takecr $0 -> PASSED
choice SHOW THE HOLD : ifcargo -> HOLD
choice REFUSE -> HAZARD

node PASSED
who pilot
text INSPECTION PASSED. YOUR STICKER IS IN THE POST.
choice CLOSE CHANNEL : leave -> END

node HOLD
who pilot
text THIS CARGO IS A HAZARD. WE WILL CONFISCATE IT FOR YOUR SAFETY.
choice HAND IT OVER : ifcargo; takecargo -> TAKEN
choice REFUSE -> HAZARD

node TAKEN
who pilot
text CONFISCATED. SAFETY IS OUR NUMBER ONE PRODUCT.
choice CLOSE CHANNEL : leave -> END

node HAZARD
who pilot
text NONCOMPLIANCE NOTED. YOU ARE NOW THE INCIDENT.
choice WEAPONS FREE : fight -> END

talk PARMER

node ROUTE
who pilot
text THE CARGO MUST FLOW, AND YOU ARE IN ITS WAY. I AM {NAME}, GUILD ESCORT.
para
text A ROUTING FEE OF {0} CREDITS WILL UNBLOCK YOUR DESTINY.
choice PAY {0} CR : ifcr $0; takecr $0 -> PAID
choice I WILL NOT MOVE -> REFUSED

node PAID
who pilot
text THE FLOW IS RESTORED. YOUR RECEIPT WAS FORESEEN.
choice CLOSE CHANNEL : leave -> END

node REFUSED
who pilot
text THEN YOU WILL BE REROUTED. FORCIBLY.
choice WEAPONS FREE : fight -> END

talk PARKLA

node CHALLENGE
who pilot
text I AM {NAME} OF THE KLANG! YOUR SHIP OFFENDS MY EYES. WE DUEL!
para
text UNLESS... YOU HAVE SNACKS.
choice ACCEPT THE DUEL -> DUEL
choice OFFER A FEAST : ifcargo -> FEAST
choice OFFER CREDITS -> INSULT

node FEAST
who pilot
text A FEAST! YOU HAVE HONOUR AFTER ALL. OPEN YOUR HOLD; WE EAT EVERYTHING. EVEN THE CRATES.
choice OPEN THE HOLD : ifcargo; takecargo -> FED
choice ACCEPT THE DUEL -> DUEL

node FED
who pilot
text WE WILL SING OF YOUR PANTRY! GO IN GLORY, FULL OF NOTHING.
choice CLOSE CHANNEL : leave -> END

node INSULT
who pilot
text COIN?! YOU OFFER A WARRIOR COIN?! NOW IT IS PERSONAL.
choice WEAPONS FREE : fight -> END

node DUEL
who pilot
text HAH! TODAY IS A GOOD DAY TO DIE! YOURS, SPECIFICALLY.
choice WEAPONS FREE : fight -> END
```

## 3. The twelve faction pilots

**The pilot's line set** is `comms.txt`'s target voice, by the triggers the
game speaks today (SPEC 13.5, `rrface.COMM_MAP`): the TARGET's pools are
**START, TOOK_HIT, GAVE_HIT, MY_SHIELDS, YOUR_SHIELDS, MISSILE, FLARE_OK,
FLEE, KILL** (the enemy won) and **DEATH** - ten triggers (INCOMING and
THEY_FLEE are the computer's and the player pilot's). **A line is at most
20 cells** (the message line, SPEC 13.3), upper case and `! " # $ % & ' (
) * + , - . / : ; < = > ? @ [ ] ^ _`. **Twelve lines a pilot**: one a
trigger and a second START and KILL, the two always spoken. **A name is
at most 8 cells** (`{NAME}`'s widest in a talk, rrtalk `TOKW`). The pilot
also speaks his faction's parley (2.7) with his own name and portrait.

**The portrait** (SPEC 13.5, `.face`): 24 x 28 pixels on CGA and mode 0Dh
(Regulus-16 roles; CGA's four inks by a per-pilot map), 48 x 44 1bpp on
Hercules in 8x4 tone patterns, an EYES box and a MOUTH box, eight frames
(neutral, left, right, blink, grimace, talka, talkb, taunt), light from
the upper left. At that size a face reads by its SILHOUETTE and one or two
props, so each concept below names the silhouette first. **The channel
ground is the faction's** (KRAG's violet is the raiders'): on Hercules a
ground PATTERN per faction, since there is no colour.

| faction | ground: VGA / CGA / Hercules pattern |
|---|---|
| THE ORG | green / cyan / **vertical bars** - a barcode |
| THE FEDS | pale blue / cyan / **horizontal lines** |
| SCALLYWAGS | violet / magenta / sparse dot (KRAG's `d`, as today) |
| GORSE CO | yellow / white / **diagonal hazard stripes** |
| MERIDIAN | gold / white / **fine checker** |
| THE KLANG | red / magenta / **cross-hatch** |

| faction | pilot | one line | portrait concept (silhouette first) |
|---|---|---|---|
| THE ORG | **2-FOR-1** | a relentlessly cheerful sales drone; every hit is a discount | a cube head with a headset mic, one eye a red scanner LENS (left), a fixed retail grin; a price tag hanging off one ear |
| THE ORG | **QUOTA** | the regional manager drone, burned out, speaks in meeting | the SAME cube head (a shared base: 6.4), half-lidded eyes, a lanyard and a sagging tie; the mouth a flat line |
| THE FEDS | **TOLLIVER** | the pompous captain who... pauses... for... effect | a heroic wave of hair, a square jaw, one raised eyebrow, a gold collar badge; a "smug" taunt frame |
| THE FEDS | **SPORK** | the logical science officer for whom fining you is simply correct | pointed ears, a bowl haircut with a straight fringe, one eyebrow up, a high collar; never smiles (taunt = the eyebrow) |
| SCALLYWAGS | **KRAG** | (kept) the loud, greedy brute who runs when it turns | as drawn: tall red crest, cyber-eye plate, scar, ring, spiked pauldron |
| SCALLYWAGS | **DUCHESS** | a posh pirate of the old school: "darling", "pet", impeccable manners while robbing you | a huge plumed tricorn, a monocle, a beauty mark, pearls; a fan in the taunt frame (mouth box) |
| GORSE CO | **DOZER** | the veteran foreman who has seen every accident and caused some | a dented hard hat with a lamp, a walrus moustache, a stubbled square face, ear defenders round the neck |
| GORSE CO | **TEMP** | the day-three intern nobody trained, sorry about everything | an oversized hard hat down over the eyes, a visitor badge on a lanyard, big round eyes, a wobbly mouth |
| MERIDIAN | **WAYBILL** | a serene guild navigator who sees delivery windows in a tank of very strong coffee | a bald, elongated head behind a curved glass visor with bubbles, wide all-blue eyes, a small calm mouth |
| MERIDIAN | **RUSH** | a frantic courier, always late, swears it is next-day | a winged courier cap backwards, a scanner clipped to one ear, sweat drops, a wide panicked mouth |
| THE KLANG | **THROGG** | a boastful warrior-poet who reviews every fight as a performance | a ridged forehead, a wild mane and a braided beard, bared teeth, a big bronze shoulder plate |
| THE KLANG | **OLD MAW** | the clan grandmother: scolds, feeds and then kills you | a ridged forehead under a grey bun with a dagger through it, squinting eyes, a toothy grin, a shawl over armour |

**Their lines** (`comms.txt`'s format: one pool a pilot; every line
measured at 20 cells or fewer - section 6.1):

```rrcomms
voice 2-FOR-1
START         YOU QUALIFY! ACT NOW
START         LIMITED TIME OFFER!
TOOK_HIT      OW! RETURNS DESK!
GAVE_HIT      THAT'S 10% OFF HULL
MY_SHIELDS    SHIELDS NOT INCLUDED
YOUR_SHIELDS  UPGRADE YOUR SHIELD?
MISSILE       FREE GIFT INBOUND!
FLARE_OK      COUPON EXPIRED!
FLEE          STORE CLOSING!
KILL          YOU'VE BEEN SAVED!
KILL          THANKS FOR SHOPPING
DEATH         2-FOR-1... 1-FOR-0

voice QUOTA
START         LET'S CIRCLE BACK.
START         THIS IS A SYNERGY.
TOOK_HIT      I'LL FILE A TICKET.
GAVE_HIT      NUMBERS ARE UP.
MY_SHIELDS    BUDGET CUTS.
YOUR_SHIELDS  RIGHTSIZING YOU.
MISSILE       ACTION ITEM: YOU.
FLARE_OK      NOT MY DEPARTMENT.
FLEE          TAKING MY LUNCH.
KILL          QUOTA MET.
KILL          THAT'S Q3 SORTED.
DEATH         FINALLY. A BREAK.

voice TOLLIVER
START         I. WILL. FINE. YOU.
START         CAPTAIN'S LOG: FINES
TOOK_HIT      MY... BEAUTIFUL SHIP
GAVE_HIT      THAT'S A CITATION!
MY_SHIELDS    SHIELDS... FAILING!
YOUR_SHIELDS  SHIELDS... REVOKED!
MISSILE       FIRE THE... SUMMONS!
FLARE_OK      NOT... TODAY!
FLEE          TACTICAL... EXIT!
KILL          CASE... CLOSED.
KILL          FINE... PAID.
DEATH         TELL MY... LAWYER...

voice SPORK
START         FINING YOU: LOGICAL
START         YOU ARE ILLOGICAL.
TOOK_HIT      FASCINATING. OW.
GAVE_HIT      AS CALCULATED.
MY_SHIELDS    SHIELDS AT 0. NOTED.
YOUR_SHIELDS  YOUR ODDS: POOR.
MISSILE       LAUNCHING. LOGICAL.
FLARE_OK      PREDICTABLE.
FLEE          RETREAT IS REASON.
KILL          THE FINE IS FINAL.
KILL          LIVE LONG AND PAY.
DEATH         I HAVE... FEELINGS

voice KRAG
START         NICE SHIP. MINE NOW.
START         CUT ENGINES, GRUB.
TOOK_HIT      MY PAINT! YOU'LL PAY
TOOK_HIT      LUCKY SHOT, GRUB!
GAVE_HIT      HOW'S THAT FEEL?
GAVE_HIT      OPEN WIDE!
MY_SHIELDS    WHO NEEDS SHIELDS?
YOUR_SHIELDS  NAKED AS A BABY NOW
MISSILE       HAVE A PRESENT!
FLARE_OK      HAH! MISSED ME!
FLEE          THIS AIN'T OVER!
KILL          SALVAGE IS MINE.
KILL          SCRAP. GRAB THE LOOT
DEATH         NOT LIKE THIS--!

voice DUCHESS
START         STAND, DELIVER, DEAR
START         YOUR PURSE, DARLING.
TOOK_HIT      HOW DREADFULLY RUDE
GAVE_HIT      DO FORGIVE ME.
MY_SHIELDS    MY SHIELDS! MY HAIR!
YOUR_SHIELDS  OH, YOU'RE EXPOSED.
MISSILE       A LITTLE GIFT, PET.
FLARE_OK      MISSED, POOR LAMB.
FLEE          I MUST DASH! MWAH!
KILL          SPLENDID. LOOT IT.
KILL          UNION RATES APPLY.
DEATH         DIE... FABULOUS...

voice DOZER
START         YOU'RE A HAZARD.
START         HARD HATS ON, CREW.
TOOK_HIT      FILE AN INCIDENT.
GAVE_HIT      THAT'S PRODUCTIVITY
MY_SHIELDS    SHIELDS? NOT BUDGET
YOUR_SHIELDS  CRACK IT OPEN!
MISSILE       FIRE IN THE HOLE!
FLARE_OK      ROCK SOLID.
FLEE          END OF SHIFT!
KILL          DAYS SINCE: ZERO.
KILL          HAUL IT TO SCRAP.
DEATH         TELL 'EM... OVERTIME

voice TEMP
START         IS THIS MY JOB NOW?
START         UM. HALT? PLEASE?
TOOK_HIT      NOBODY TRAINED ME!
GAVE_HIT      SORRY! WAS THAT OK?
MY_SHIELDS    WHICH BUTTON IS...
YOUR_SHIELDS  IS THAT GOOD?
MISSILE       OOPS. MISSILE.
FLARE_OK      IT WORKED?!
FLEE          I QUIT! I QUIT!
KILL          DO I GET A BADGE?
KILL          WAIT TILL MUM HEARS
DEATH         IT'S MY THIRD DAY!

voice WAYBILL
START         I FORESAW YOU.
START         THE CARGO MUST FLOW.
TOOK_HIT      UNFORESEEN.
GAVE_HIT      AS WAS WRITTEN.
MY_SHIELDS    THE VEIL THINS.
YOUR_SHIELDS  YOUR FUTURE IS BRIEF
MISSILE       YOUR PARCEL ARRIVES.
FLARE_OK      IT WAS NOT YOUR ETA
FLEE          I SEE AN EXIT.
KILL          DELIVERED. SIGNED.
KILL          RETURN TO SENDER.
DEATH         I DID NOT SEE THIS

voice RUSH
START         OUTTA MY LANE!
START         NO TIME, NO TIME!
TOOK_HIT      I'M ON A DEADLINE!
GAVE_HIT      EXPRESS DELIVERY!
MY_SHIELDS    SHIELDS? NO TIME!
YOUR_SHIELDS  MARKED FRAGILE!
MISSILE       NEXT-DAY MISSILE!
FLARE_OK      MISSED THE DROP!
FLEE          GOTTA RUN!
KILL          PACKAGE DROPPED.
KILL          ON TIME. FOR ONCE.
DEATH         TELL 'EM IT'S LATE

voice THROGG
START         THROGG SINGS OF YOU!
START         TODAY WE DUEL!
TOOK_HIT      A WORTHY STING!
GAVE_HIT      FEEL THROGG'S VERSE!
MY_SHIELDS    SHIELDS ARE COWARDLY
YOUR_SHIELDS  NOW FACE ME BARE!
MISSILE       A STANZA OF FIRE!
FLARE_OK      YOUR VERSE MISSED!
FLEE          A TACTICAL ENCORE!
KILL          A GOOD DAY TO WIN!
KILL          I SHALL WRITE AN ODE
DEATH         REVIEW ME KINDLY...

voice OLD MAW
START         EAT FIRST. THEN DIE.
START         SIT UP STRAIGHT!
TOOK_HIT      IN MY DAY WE DODGED
GAVE_HIT      THAT'S FOR SASSING!
MY_SHIELDS    SHIELDS ARE SOFT.
YOUR_SHIELDS  LOOK AT YOU. SO THIN
MISSILE       CATCH, DEARIE!
FLARE_OK      NICE TRY, PUP.
FLEE          MY HIP! ANOTHER DAY!
KILL          NOW CALL YOUR MOTHER
KILL          TOO SKINNY ANYWAY.
DEATH         TELL THE CLAN... EAT
```

**The faction pools** (`comms.txt` rule 1: pilot, then faction, then
generic) are **not needed** once every pilot covers every trigger: RAIDER
and MILITARY retire, and the GENERIC pool stays as the fallback for a
pilot id past the table (13.5.2's clamp). That is the cheaper shape - the
pilot pools ARE the faction's voice.

## 4. The six player pilots

The player's pilots are today's NEW RUN cards (SPEC 15.10, `rrship.PILOTS`:
VANCE met, five *met in a run*). The proposal keeps five and replaces one:

| was | now | why |
|---|---|---|
| VANCE, DRIFTER - OWED | **kept** | the default; unaligned, the backstory's |
| KRAG, RAIDER - TURNED | **replaced by BRAKA** | KRAG is an enemy pilot of SCALLYWAGS (section 3); one person on both sides makes 17, not the owner's 18. *(Open question 4: keep him as a sixth instead.)* |
| ODA, SALVAGE HAND | kept, **leans GORSE CO** (ex-employee) | her salvage story fits the company that owns the wrecks |
| MOREL, LANE PILOT | kept, **leans MERIDIAN** (a navigator who quit) | "never runs dry" is a navigator's |
| TALIA, DESERTER | kept, **leans THE FEDS** - she left them | her "they want it back" is a fine that keeps growing |
| ISKRA, CARTOGRAPHER | kept, **leans THE ORG** - she escaped it | "she has seen Regulus" because the Org's map shows everything it plans to buy |

So five factions have a player pilot from them and SCALLYWAGS, the most
hostile, has none - by design: their man is KRAG, who stays an enemy.

| pilot | card title (14) | card story (3 lines of 18 on the hub, SPEC 15.10) | faction / ship class lean | start (`rrship` op, today's) | met later as an NPC |
|---|---|---|---|---|---|
| **VANCE** | DRIFTER - OWED | (the backstory talk is his) | none; WREN | 500 credits | - (always met) |
| **ODA** | SALVAGE HAND | EX-GORSE CO. SHE CAN PRICE A WRECK BY ITS SMELL. | GORSE CO; ATLAS (the hauler) | +200 credits | at a GORSE station's yards, or a wreck you both want |
| **MOREL** | LANE PILOT | EX-GUILD. HE SAW HIS DEATH IN THE COFFEE, AND QUIT. | MERIDIAN; PILGRIM | jump tank +1 | stranded in a lane, out of fuel (REGULUS-PLAN row 22's ship) |
| **TALIA** | DESERTER | SHE DESERTED THE FEDS. HER FINE IS STILL GROWING. | THE FEDS; MASTIFF | MANTLE fitted | in a FEDS system, running from a patrol you can take on |
| **ISKRA** | CARTOGRAPHER | SHE ESCAPED THE ORG WITH ITS MAP TO REGULUS. | THE ORG; KITE | none yet (a scan perk when scanning lands) | at an ORG megastore, hiding from her own loyalty card |
| **BRAKA** | KLANG EXILE | EXILED FOR SAYING SORRY. SHE SAYS IT EVERY SHOT. | THE KLANG; CORSAIR | QUIVER fitted (KRAG's card's) | in a KLANG system, a duel she would rather apologise for |

**Their flight lines** (the game speaks the OWN pilot's pool today: START,
TOOK_HIT, GAVE_HIT, YOUR_SHIELDS, FLARE_OK, THEY_FLEE, KILL, DEATH - eight
triggers, ten lines; VANCE's existing PILOT pool is kept as it is):

```rrcomms
voice ODA
START         LOOKS LIKE SALVAGE.
START         YOU'LL STRIP NICELY.
TOOK_HIT      THAT'S MY RESALE!
GAVE_HIT      PRICED AND TAGGED.
YOUR_SHIELDS  SHELL'S CRACKED!
FLARE_OK      NICE TRY, SCRAP.
THEY_FLEE     RUN. I'LL WAIT.
KILL          SALVAGE RIGHTS!
KILL          I'LL TAKE THE PIPES.
DEATH         DON'T SELL MY BITS!

voice MOREL
START         STEADY. STEADY.
START         I'VE FLOWN WORSE.
TOOK_HIT      HULL'S OLD. SO AM I.
GAVE_HIT      RIGHT ON THE LINE.
YOUR_SHIELDS  SHIELDS ARE GONE.
FLARE_OK      OLDEST TRICK.
THEY_FLEE     MIND THE LANE, KID.
KILL          CLEARED THE LANE.
KILL          LOG IT AND MOVE.
DEATH         NEVER RAN DRY...

voice TALIA
START         WEAPONS HOT.
START         NOT MY FLEET NOW.
TOOK_HIT      DAMAGE REPORT! OH.
GAVE_HIT      ON TARGET.
YOUR_SHIELDS  THEIR SHIELDS FELL.
FLARE_OK      DECOY TOOK IT.
THEY_FLEE     NO PURSUIT. LOG IT.
KILL          NO FINE FOR THAT.
KILL          TARGET DOWN.
DEATH         NOT... GOING BACK...

voice ISKRA
START         NOT ON MY CHARTS.
START         YOU'RE OFF THE MAP.
TOOK_HIT      THAT LEFT A MARK.
GAVE_HIT      X MARKS THE SPOT.
YOUR_SHIELDS  BORDERS ARE OPEN.
FLARE_OK      WRONG HEADING.
THEY_FLEE     I'LL CHART YOUR RUN.
KILL          ERASED FROM THE MAP
KILL          HERE BE NOTHING.
DEATH         REGULUS... WAS...

voice BRAKA
START         SORRY. WE FIGHT NOW.
START         FORGIVE MY BLADE.
TOOK_HIT      I DESERVED THAT.
GAVE_HIT      PARDON ME!
YOUR_SHIELDS  SORRY, NO SHIELDS!
FLARE_OK      EXCUSE ME, MISSILE.
THEY_FLEE     GO WITH HONOUR!
KILL          THANK YOU. GOODBYE.
KILL          I'LL SEND A CARD.
DEATH         MY APOLOGIES...
```

**Met as an NPC** (a later wave: the meeting that sets the card's met bit,
META `bg_unlocked`). Two pages each, `who pilot`; the unlock itself is an
op that does not exist yet (`unlock`, section 5.5), so these end with
`leave` here:

```rrtalk
talk METODA

node HELLO
who pilot
text {NAME}. I DID SIX YEARS ON GORSE CO SALVAGE. THEY PAID ME IN SCRIP AND PROMISES.
para
text THAT WRECK YOU'RE EYEING IS MINE. HALVES?
choice HALVES -> DEAL
choice IT'S MINE -> DEAL

node DEAL
who pilot
text FINE. YOU FLY, I STRIP. IF YOU EVER NEED A HAND WHO KNOWS WHERE THE GOOD BITS ARE, YOU KNOW WHERE TO FIND ME.
choice CLOSE CHANNEL : leave -> END

talk METMOREL

node HELLO
who pilot
text {NAME}, EX-GUILD. MY TANKS ARE DRY AND THE COFFEE TOLD ME YOU WOULD COME.
para
text IT ALSO TOLD ME YOU WOULD BE LATE.
choice HOW CAN I HELP? -> DEAL
choice I'M NOT STOPPING -> DEAL

node DEAL
who pilot
text TWENTY YEARS ON THESE LANES. FLY WITH ME ONCE AND YOU WILL NEVER RUN DRY AGAIN.
choice CLOSE CHANNEL : leave -> END

talk METTALIA

node HELLO
who pilot
text THIS IS {NAME}. FORMERLY LIEUTENANT, FEEDERATION LANE PATROL. CURRENTLY: WANTED.
para
text THERE'S A TOLLHOUSE CUTTER ON MY TAIL.
choice I'LL COVER YOU -> DEAL
choice NOT MY PROBLEM -> DEAL

node DEAL
who pilot
text I KEPT THEIR BEST SHIELD GEAR. YOU KEEP ME OFF THEIR BOOKS AND IT'S YOURS TO FLY WITH.
choice CLOSE CHANNEL : leave -> END

talk METISKRA

node HELLO
who pilot
text {NAME}. KEEP YOUR VOICE DOWN; THE ORG TRACKS MY LOYALTY CARD AND I CAN'T CUT IT OUT.
para
text I HAVE THEIR MAP. ALL OF IT. REGULUS TOO.
choice SHOW ME -> DEAL
choice WHY TELL ME? -> DEAL

node DEAL
who pilot
text BECAUSE YOU'RE GOING THERE ANYWAY. TAKE ME ALONG AND I'LL SHOW YOU THE WAY THEY HAVEN'T BOUGHT YET.
choice CLOSE CHANNEL : leave -> END

talk METBRAKA

node HELLO
who pilot
text I AM {NAME}, ONCE OF THE KLANG. I AM SORRY TO INTERRUPT YOUR FLIGHT.
para
text THEY EXILED ME FOR APOLOGISING. I APOLOGISE FOR THAT TOO.
choice APOLOGY ACCEPTED -> DEAL
choice THAT'S IT? -> DEAL

node DEAL
who pilot
text YOU ARE KIND. FORGIVE ME IN ADVANCE: I WILL FIGHT VERY HARD FOR YOU, AND SAY SORRY EACH TIME.
choice CLOSE CHANNEL : leave -> END
```

## 5. The mechanics

### 5.1 The faction ids and the one table

Ids 1-6 in the spawn record's 5-bit faction field (`rrsim.SPAWN_FMASK`; 0
"the system's own"/nobody as today): **1 THE ORG, 2 THE FEDS, 3
SCALLYWAGS, 4 GORSE CO, 5 MERIDIAN, 6 THE KLANG**. *Keeping 3 = the
pirates* means `rrnav.PARLEY = {3: ...}`, the promotion table's row 3 and
every pirate recording keep their faction byte. The ids of MERIDIAN (1 ->
5), GORSE CO (2 -> 4) and LANE GUARD (4 -> 2) move; that is a `GENVER`
bump anyway (5.2).

**`rrfac.py`** (new, the single source like `rrship.py`): one row per
faction, generated into `build/rrgen/rrfac.inc` for NAV, SCR and FLT:

| field | bytes | what |
|---|---|---|
| word | 10 | `{FACTION}`'s word (the TEXT part's list 4, `FACTION_WORDS`) |
| station model | 1 | `FACTION_STATION` (0: by the word) |
| station words | 2 | a mask over `STATION_WORDS` it builds (MERIDIAN: DEPOT, MARKET, HAVEN, ANCHOR) |
| ship ladder | 4 x 2 | four ROWS (light, heavy, fast, signature) x (base class, the tier it is promoted at) - replaces `ENEMY_UP` |
| pilots | 2 | the two pilot ids (5.3) |
| parley | 2 | the rows that parley, the odds (`PARLEY`, `PARLEY_ODDS` per faction) |
| demand scale | 1 | V0 = `DEMAND[tier] x scale / 8` (the Feds' fine half the pirates', the Org's membership 1.5x) |
| relations | 6 x 2 bits | 5's table |
| hail talk | 1 | the station talk's first node (`RRTK_STN<f>`) |
| parley talk | 1 | the parley's (`RRTK_PAR<f>`) |
| colour | 3 | the NPC hull tint by adapter (the hull agent's) |

About 33 bytes a faction, **~200 bytes** for six, plus `ENEMY_UP`'s 30
retired.

### 5.2 Areas in a generated system - no per-system storage

> **Built, by a different route (`GENVER` 6, `GALVER` 3; REGULUS-SPEC
> 21.5, 21.10, 21.11).** The owner (2026-12-08): *"a system is primarily
> one faction, but may have other factions in it. Each system is randomly
> a faction primary... we don't have enough map for there to be sets of
> factions in a row."* So the sectors are gone: every node rolls a
> PRIMARY and none, one or two SECONDARIES. Areas are the zones as point 3
> says (the belt the first secondary's, the gate lane the FEDS' where
> present, a station's patrol its station's), but no CONTESTED zone is
> added: a secondary's table carries a fourth row of the primary's
> fighters, so where a secondary's area lies - always inside the
> primary's system - either faction interdicts. Both open items below are
> closed: no galaxy lacks a faction (30 galaxies measured), and the gate
> lane is the FEDS' where present. The map's per-zone outlines are not
> built. The `HELD BY` line is (`98a4da099`, 2026-12-08): the short scan
> says `HELD BY` and the faction's name in words (SCR's `nv_mheld`, POI
> byte 10), and the list rows' faction letter was withdrawn at the owner's
> word that it was too busy to read. The text below is the proposal as
> written.

The owner's *"present in generated systems, in overlapping areas"*, built
from what the generator already makes (REGULUS-SPEC 18.4 step 8: up to 8
ZONES, first match, each naming one of up to 4 ENCOUNTER TABLES of 4
rows `(weight, faction, ship, profile)`). The system record is GENERATED
from the node's seed every time, so anything put in it is still "no
per-system storage" - the save keeps only the seed.

1. **Presence** (the galaxy, 5.5): a node names a HOLDER and a SECOND
   faction (and, one node in four, a THIRD, by the node's hash).
2. **Stations** are the holder's; a second station (where there is one)
   is the second faction's with 1-in-2 odds. The station's WORD is drawn
   from its faction's mask, so MERIDIAN builds MARKETs and THE KLANG WATCHes.
3. **Areas are the zones the generator already makes**, each given an
   OWNER: a station's patrol disc is its station's faction; the BELT ring
   is SCALLYWAGS (or GORSE CO where GORSE holds: miners in the belt); the
   GATE LANE is the FEDS where they are present, else the holder; open
   space and INNER are the holder's.
4. **Overlap**: where two areas meet the generator adds a CONTESTED zone
   (a disc at the midpoint between two owners' anchors, radius their gap
   over 3), placed FIRST so first-match picks it, whose table MIXES both
   factions' rows by weight (128 + 128; a third faction 64 of it). One
   zone and one table - inside the record's 8 and 4 (today a system uses
   5-6 zones and 3 tables).
5. **The tables** are each owner's LADDER (5.1) by tier: row 0 light, 1
   heavy, 2 fast, 3 signature (from tier 3, the new hulls), weights
   shifted by tier as `ENC_BASE` is today. Civil factions' rows are their
   escorts (GORSE CO SECURITY, MERIDIAN couriers) and, once encounters
   land, their CIVIL rows (row 22: haulers you meet, not fight).

**An interdiction rolls** exactly what it rolls today - no new draw:
decision 1 (is there one: the zone's danger), 2 (who: the zone's table
row, which now carries the faction), 3 (where); then, from the row, **the
class** (the faction's ladder at this tier: was `ENEMY_UP`), **the pilot**
(`pilot_for`, 5.3), **the parley** (the faction's rows and odds, on the
low byte as today) and **the parley talk** (the faction's). The map
(17.6's overlay) draws each zone's outline in its owner's tint on VGA and
a dotted/solid/dashed edge on CGA and Hercules, and the area's name names
the faction (`GORSE YARDS`, `CONTESTED`); the panel's zone line gains
`HELD BY {FACTION}`.

**Open items for the area wave** (found 2026-12-08 by the faction ships'
reach work, REGULUS-SPEC 19.9.4). *Both are CLOSED by `GALVER` 3 above:
there are no sectors, and the gate lane is the FEDS' where present. Kept
as written:*

- **A sector with no system.** Sectors are nearest to six seeded centres
  (rrgal step 4), and **71 of 586 galaxy seeds (12%) leave a sector with
  no node**: in such a run that faction holds no system, so its ladder,
  pilots and parley are never met (SCALLYWAGS still is - the open and the
  belt are theirs). The fix is a `GALVER` step in rrgal and the guest's
  generator together: a centre with no node takes its nearest node from a
  sector of two or more. Areas (point 1's second and third faction) would
  also make every faction reachable without it, so decide it with them.
- **The gate lane today** (`GENVER` 4): `ENC_BASE`'s lane rows are faction
  0, "the system's own" (NAV resolves it to the sector's holder,
  `rrnav.row_faction`). Point 3's rule - THE FEDS where present, else the
  holder - replaces that when areas own the zones.

### 5.3 Pilots by faction

`rrnav.pilot_for(faction, tier)` becomes `PILOT_TABLE[faction][k]`, k =
**the table row's parity** (rows 0, 2 the faction's first pilot; 1, 3 its
second) - so both pilots of a faction turn up at every tier, still without
a draw (13.5.2: the pick is what the table says). Pilot ids: 1 KRAG (kept
- every recording's byte 10 stays right), 2-12 the other eleven, 13-18
the player pilots as NPCs (met later), 0 nobody. `rrsim.PILOT_NAMES`,
`rrtalk.PILOTS` and `rrship.PILOTS` read one list.

### 5.4 The hail by station

SCR's `nv_tkstn` opens the station's FACTION talk (`RRTK_STN<f>`, from the
system record's POI faction byte) at **node HAIL<1 + hash mod 3>** (the
POI's own hash, `rrgal.mix(seed, i + 1)`, as the scan templates choose
theirs) - the talk block's `RRTB_NODE` already names the node to open, so
the engine needs nothing; `rrtalk.py` needs one source key, `start NODE`,
so `--check` walks every entry point. The viewfinder's re-hail is
`HAIL_TEMPLATE` per faction (six rows of the TEXT part's `TK_TPL`).

### 5.5 The galaxy, and what the versions move

- **Sectors** (`rrgal.SECTOR_FACTIONS`, `G_SECTORS` 4): each sector a
  HOLDER - west to east MERIDIAN, GORSE CO, THE FEDS, SCALLYWAGS (as
  today, renumbered) - and every node's SECOND from its hash among the
  holder's neighbours in the relations table; **THE ORG spreads**: its
  odds of being a node's second rise with the node's tier (it is buying
  the road to Regulus), and **THE KLANG** hold the border nodes between
  two sectors. The node table's faction byte becomes `holder | second <<
  4` (4 bits each), no new byte.
- **Versions**: `GENVER` +1 (stations' factions and words, zones' owners,
  the tables); `RR_SIMVER` +1 (interceptions spawn new rows, pilots and
  promotions: every recording with an interception re-recorded, as 26
  and 36 did); `RR_ABI` +1 for the ART's pilot table (6.3) and the new
  topic; `rrface` `RRA` version 2; `rrtalk` gains `start`.
- **New ops** (rrtalk `OPS`, reserved until their wave): `ifrep faction,
  min` (0Ah: the REFUSED nodes), `unlock pilot` (35h: the met talks),
  and `rep` (30h, already reserved).
- **SPEC sections**: 13.5 / 13.5.2 (the pilot table in the ART), 17.6 and
  17.12 (the map's areas, the panel's line), 18.4 step 3 and 8, 18.5,
  18.7 (`FACTION_STATION`), 18.9 (`FACTION_WORDS`, `HAIL_TEMPLATE`), 18.17
  (the node byte), 19.9 / 19.9.1 (`ENEMY_UP` -> the ladders), 19.11 (the
  FACTION topic), 20.7 / 20.8 (the hails), and a new **REGULUS-SPEC 21,
  Factions and pilots**.

### 5.6 Hooks for the later phases

| phase | what it reads from factions |
|---|---|
| **galaxy scanning** | a scanned node shows its HOLDER and SECOND (the node byte) and its tier; unscanned, the holder only, from the sector |
| **system scanning** | the zones' owners and outlines on the map (5.2), and which pilots fly here ("2-FOR-1 AND QUOTA SEEN") |
| **encounters** (row 22) | a CIVIL table row per civil faction: GORSE haulers, MERIDIAN freighters to trade with, the stranded ship (MOREL's meeting); parleys already per faction |
| **missions** | the giver is the station's faction; a mission's target is a rival's area; `rep` moves standing |
| **trading** | a faction's price multiplier and stock bias (MERIDIAN buy everything, GORSE sell ore cheap, SCALLYWAGS fence the hold, THE ORG "member prices" after a paid parley, THE FEDS tax the sale) |
| **standing** | `rep` (30h) and `ifrep` (0Ah) over a 6-byte standing table in the RUN block's reserved `run_hooks` (230-235: exactly six bytes) |

### 5.7 The waves

Each wave is a commit on one branch and one draft PR (CLAUDE.md, *Building
an app or game in waves*). Verification names the rows; the soak union and
`test-full` run once after the last wave.

| wave | stories | verification |
|---|---|---|
| **F0 the contract** (DONE) | REGULUS-SPEC 21 written; `rrfac.py` with the six rows; the ids renumbered; this plan's open questions answered | `rrfac.py --selfcheck`; `checkdocs` |
| **F1 the words** (DONE: two topics, HAILS and PARLEY - one outgrew the window; the re-hail is a talk node, not a template) | the six station talks and six parleys in `talks/`, `rrtalk.py`'s `start` key; the FACTION topic (or STORY grown: 6.2); `HAIL_TEMPLATE` per faction; `FACTION_WORDS` | `rrtalk.py --check` (every page, every width, every entry); `t_regulus_text`; one look at a hail on CGA, Hercules and VGA |
| **F2 the pilots' lines** (DONE, `RR_ABI` 101: a voice per pilot and the COMPUTER's, the comm table by trigger cell, SPEC 21.8) | `comms.txt` per pilot (18 pools), RAIDER/MILITARY retired, the GENERIC fallback; `rrface` COMM table by pilot | `rrface.py --selfcheck`; `regulus-run-new`'s comm watch |
| **F3 the portraits** (DONE, `RR_ABI` 101: the sixteen faces, THE PILOT STORE per adapter in TABLES, `vid_ptsel` by id, the OWN well by the run's card, NAV's and STN's boxes by id, SPEC 21.8) | sixteen `.face` files (KRAG and VANCE exist), the ART's pilot table and its store (6.3), `vid_ptsel` by id, the OWN well by the run's pilot | `rrface.py --selfcheck`; `reguluscockpit` on all three adapters; a portrait contact sheet for the owner |
| **F4 the system** (PART: `pilot_for` by faction and the seed, `RR_SIMVER` 43; parley by faction, every faction's; stations' models; areas and contested zones PREPARED, SPEC 21.5) | `GENVER`: stations, areas, CONTESTED zones, tables by ladder; `pilot_for` by row; parley by faction; the map's outlines | `rrgal.py --selfcheck` (every proof of 18.8 over the seed sweep); `regulus-gal-map`; the parley recordings re-made (`RR_SIMVER`) |
| **F5 the galaxy** (PART: six sectors, one a faction; the second faction PREPARED, SPEC 21.5) | the node byte (holder, second), the ORG's spread, the KLANG borders; the map line `TIER n FACTION` | `rrgal.py` galaxy sweep; `regulus-gal-map` |
| **F6 the player pilots** (DONE but the meetings: drafts, `unlock` reserved) | `rrship.PILOTS`' new cards, BRAKA, the met talks drafted (their `unlock` op reserved) | `rrnewrun.py --check`; `regulus-newrun` |

## 6. The space estimate

**Measured** means packed by the repo's own packer (`tools/os88lz.py
compress`, LZ4, the format every part of `REGULUS.O88` uses) or compiled
by the game's own tools (`rrtalk.node_bytes`, `rrface.art_asset`) from
this document's blocks. **Estimated** means scaled from a measured one.
The script was a scratch file and is not in the tree; section 6.1 says what
it did.

### 6.1 What was measured, and how

A scratch script (not committed) took every `rrtalk` and `rrcomms` block of
this file and:

- **talks**: loaded each through `rrtalk.load`, compiled every node with
  `rrtalk.node_bytes` (the STORY topic's NODE entry, +4 its index row) and
  checked every page with `rrtalk.rows_needed` and every wrapped line
  against 25 / 42 cells - **all 17 talks, 78 nodes pass** (the fullest
  page is 15 of 16 rows on CGA); labels at most 23, titles at most 30;
- **lines**: every one at most 20 cells and inside ASCII 32-95, every name
  at most 8; the bytes in `rrface`'s pool form (a pool db n, then db
  length and the characters a line) plus a 2-byte index a pool;
- **portraits**: KRAG's and VANCE's runtime assets (`rrface.art_asset`,
  REGULUS.ART's RFA) per adapter, and the whole ART (`rrface.art_file`);
- **packing**: everything through `os88lz.compress` (LZ4, the parts' own
  packer); the cards wrapped to the hub's 3 lines of 18.

The build it is measured against (this tree, `make regulus regulusdisk`):
`REGULUS.O88` **208,567 bytes**, **207 of the 360KB disk's 354 clusters**
(1KB clusters) - **147 free**; TABLES holds the ART's **6,303 bytes** with
**1,377 free**; the TOPIC STORE 6KB (STORY 1,632, 1,279 packed); the
launch claim **334KB of the 454KB ceiling, 120KB headroom**.

### 6.2 The measured units

| thing | raw | LZ4 | basis |
|---|---|---|---|
| one portrait, CGA | 368 | 298-310 | KRAG, VANCE (`art_asset`) |
| one portrait, Hercules | 570-594 | 443-487 | " |
| one portrait, mode 0Dh (VGA/EGA) | 840 | 681-710 | " |
| **one portrait, all three** | **1,778-1,802** | **1,381-1,429** | " |
| of which the BASE (shareable) | 168 + 264 + 448 = **880** | - | " |
| the whole ART today (2 pilots, blanks, comms) | 6,303 | 3,625 | `art_file` |
| an enemy pilot's 12 lines | 235-263 | - | the blocks above |
| a player pilot's 10 lines | 192-209 | - | " |
| **all 17 new or moved line sets** | **4,026** | **3,060** | " (short strings pack poorly: 76%) |
| the six station talks (no REFUSED) | 5,111 | 3,065 | " - about 850 a faction |
| the six parley talks | 3,005 | 1,963 | " |
| the five met talks | 1,511 | 1,205 | " |
| **every talk above** (no REFUSED) | **9,399** | **5,415** | " |
| the two talks they replace (PIRATE, STNHAIL) | 924 | 726 | today's `talks/` |
| the RAIDER and MILITARY pools they retire | ~515 | - | `comms.txt` |

### 6.3 Where it lives (RAM)

Today the ART - both pilots, **every adapter's** rendition - is read whole
into TABLES. Eighteen pilots x three adapters (~32KB) cannot go there, and
need not: a machine draws ONE adapter and the cockpit shows TWO faces.
The proposal (13.5.2's own *"art route"*, made concrete):

- **On the disk**: a PILOTS part per ADAPTER (three parts: a machine reads
  only its own), each 18 portraits + every pilot's lines + a table of
  offsets by pilot id.
- **The PILOT STORE** (in RAM for the run, like the TOPIC STORE: an
  `OP_ZERO` row of the launch claim, filled at the first door): this
  adapter's 18 portraits and the 17 line sets. **Not in flight's hot
  path**: nothing reads it per frame.
- **TABLES** keeps what VID draws: the OWN pilot's and the TARGET's
  portrait for this adapter, this adapter's blanks, and those two pilots'
  pools - copied out of the store at the mode set and when a new pilot
  arrives (an interception's spawn, 13.5.2's one event: one copy of under
  1KB). The ART in TABLES shrinks from 6,303 to about 1,600 (CGA) to
  3,000 (VGA).
- **The words**: the station talks and parleys in a new **FACTION topic**
  (id 5; 8,116 bytes - inside `TOPIC_MAX` 8,704 but tight), STORY keeps the
  backstory and the met talks (2,207); both in the TOPIC STORE.

| RAM (launch claim) | CGA | Hercules | VGA / EGA | resident when |
|---|---|---|---|---|
| pilot store: 18 portraits | 6,624 | ~10,480 | 15,120 | the whole run (filled at the first door) |
| pilot store: 17 line sets + index | ~4,100 | ~4,100 | ~4,100 | " |
| topic store growth (5,541 -> ~14,000) | +8,475 | +8,475 | +8,475 | " (`RR_TOPICS_KB` 6 -> 14: **passes rrbudget's 12KB WATCH**) |
| names, cards, faction tables, area code (NAV, SCR, VID x3, FLT) | ~2,200 | ~2,200 | ~2,200 | in their slots (derived; NAV in M2, flight) |
| TABLES (fixed 8KB: not the claim) | frees ~4,700 | frees ~4,100 | frees ~3,300 | - |
| **total, expected** | **~21.4KB** | **~25.3KB** | **~29.9KB** | of 120KB headroom |

A store sized at BUILD time is sized for the worst adapter (VGA's) on
every machine; claiming it by adapter at launch is a spine change of a few
bytes (Q6 below).

### 6.4 The estimate

Disk is `REGULUS.O88` on the 360KB disk (1KB clusters, 147 free today);
LZ4 is what the file grows by. **Low** = the savings levers below taken
(shared bases, 8 lines, two hail variants, met talks deferred, a
per-system "cast" store). **Expected** = this document as written.
**High** = busier faces (+20%), 16 lines a pilot, a fourth hail variant
and the REFUSED nodes in.

| item | measured / estimated | disk raw | disk LZ4: low / **expected** / high | RAM (VGA worst): low / **expected** / high |
|---|---|---|---|---|
| **portraits**, 16 new (KRAG, VANCE exist) | est. from the two measured | 28,640 | 18.3K / **22.5K** / 27.0K | 5.9K / **15.1K** / 18.1K |
| **pilot lines**, 17 sets (net of the two pools retired) | measured | 3,511 | 1.9K / **2.7K** / 3.9K | 1.5K / **4.1K** / 6.0K |
| **station hails**, 6 talks x 6 nodes | measured | 5,111 | 2.6K / **3.1K** / 3.8K | in the topic store, below |
| **parleys**, 6 talks | measured | 3,005 | 2.0K / **2.0K** / 2.4K | " |
| **met talks**, 5 | measured | 1,511 | 0 / **1.2K** / 1.2K | " |
| less the 2 talks replaced | measured | -924 | **-0.7K** | " |
| talks' RAM (the topic store's growth) | measured | - | - | 3.5K / **8.5K** / 10.5K |
| **names, cards** (18 names, 5 cards, 6 re-hails) | est. | ~1,050 | 0.7K / **0.8K** / 0.9K | 0.3K / **0.5K** / 0.5K |
| **faction tables** (5.1, ~200) | est. | ~200 | **0.2K** | **0.2K** |
| **code**: areas in GEN, the hail pick, the pilot table, the store fill | est. | ~1,500 | 0.8K / **1.1K** / 1.8K | 1.0K / **1.5K** / 2.5K |
| **TOTAL** | | **~43.6KB** | **25.8K / 32.9K / 40.5K** | **12.4K / 29.9K / 37.8K** |
| **clusters on the 360KB disk** | | | **26 / 33 / 41 of 147 free** - leaves **121 / 114 / 106** | **of 120KB headroom** - leaves 108K / 90K / 82K |

(CGA's RAM is ~8.5KB under VGA's, Hercules' ~4.6KB: the portraits; the
rest is the same on every adapter. Raw: 28,640 + 3,511 + 5,111 + 3,005 +
1,511 - 924 + ~1,050 + ~200 + ~1,500 = ~43.6KB.)

**The levers** (each measured or derived from 6.2):

| lever | saves on the disk (LZ4) | saves in RAM (VGA) | costs |
|---|---|---|---|
| **two pilots of a faction share a BASE face** (different eyes, mouth and props in the overlays only) | ~4.1K (6 pairs x 880 raw) | 2.7K | the faces look related - right for THE ORG's drones and the KLANG's clan; a choice per faction (Q5) |
| **8 lines a pilot** instead of 12 / 10 (one a trigger, two triggers silent) | ~0.9K | 1.3K | less variety; the shuffle bag repeats sooner |
| **16 lines a pilot** (two a trigger) | costs ~1.2K | costs 1.9K | - |
| **two hail variants** instead of three | ~0.5K | 0.9K | a station's greeting repeats across a run more |
| **defer the met talks** to the meeting wave | 1.2K | 1.5K | none now |
| **a "cast" store**: only the own pilot and the present factions' pilots (at most 3 x 2 + 1), refilled when the system changes | 0 | 9.2K | a read when a lane arrives at a system with other factions - only if the lane's arrival is already a door, else a return door (Q6) |
| **only this system's factions' talks** in the topic store | 0 | ~5K | the same door question |
| claim the pilot store **by adapter** at launch | 0 | CGA 8.5K, Hercules 4.6K | a few bytes of spine |

**What it does to the plan's other budgets**: the disk goal (Q68, *the
whole game on one 360KB disk*) holds with ~110 clusters still free for
galaxy and system scanning, encounters, missions, trading and the
first-person mode. The topic store passing 12KB is the one WATCH line it
trips - the line exists for exactly this revisit (19.11.2).

## 7. Open questions for the owner

| # | question | recommended answer |
|---|---|---|
| 1 | The sixth faction: THE KLANG (honour warriors), THE UPRISING (robots on a free trial) or THE ORDER OF THE GLOWSTICK? | **THE KLANG**: the one faction money cannot buy off - a different choice in a parley, and a voice nobody else has |
| 2 | The names: THE FEEDERATION (word THE FEDS), SCALLYWAGS LOCAL 9, THE MERIDIAN GUILD, GORSE CO kept? | **yes**; the alternates are in 1's table |
| 3 | Is the "two-bit knockoff" line where you want it - recognisable tropes (the hive, the federation's intro, *the cargo must flow*, the honour warriors) with no real names? | **yes**: every name and line is our own; the parodies are of archetypes |
| 4 | KRAG: an enemy pilot only (BRAKA takes his player card), or ALSO a player pilot (17 people, his card kept)? | **enemy only** - 18 distinct people as you asked; KRAG's card perk (QUIVER) moves to BRAKA |
| 5 | Share a base face between a faction's two pilots? | **THE ORG yes** (the drones are the joke), **the KLANG yes** (a family); the other four each their own face |
| 6 | The pilot store: all 18 for the run (~15KB on VGA, simple), or only the present cast refilled per system (~6KB, a read at an arrival)? | **all 18** now; revisit with the first-person mode's memory plan |
| 7 | The topic store past its 12KB WATCH (to ~14KB): accept, or hold only this system's factions' talks? | **accept** for now (120KB headroom); revisit with missions' text |
| 8 | Lines a pilot: 12 (enemy) and 10 (player) as written? | **yes** - about 250 bytes a pilot; 16 would add only ~1.2KB if fights feel repetitive in play |
| 9 | Should GORSE CO and MERIDIAN (civil) interdict at all, or only once encounters land? | **rarely now** (their security and escorts, low odds), **mostly civil** when row 22's encounters land |
| 10 | THE KLANG's parley: duel, or hand over your cargo as a FEAST; credits insult them - keep that rule? | **yes**: it is what makes the sixth faction play differently |
| 11 | Pilot pick by encounter ROW (both pilots everywhere) or by TIER (the junior early, the senior deep)? | **by row** - you meet both of a faction's pilots in any system it holds |
| 12 | Faction ids: keep the pirates at 3 so today's parley recordings keep their faction byte? | **yes** (the GENVER and RR_SIMVER bumps of 5.5 happen anyway) |

**The owner's answers (2026-12-08)**: 1-3 *"The factions sound great; good
style! Klang is fine."*; 4 *"KRAG is enemy only"*; 5 *"As long as the end
result looks good and distinct, this is ok."* and, for THE ORG, *"Business
suits cyborgs."*; 6 all 18 in RAM for the run - *"No, as then we have to
read a disk during normal play"* (no per-arrival read); 7 *"We're going to
have a lot of text. The 14kb is made up."* - the WATCH was re-derived from
the store's real ceiling (SPEC 21.7). 8-12 as recommended (built so: by
row, ids kept).
