# Regulus Run - the encounter CATALOGUE (wave E6, the twenty-five, the good twenty-five and the sixty-four, REGULUS-SPEC 23.17)

**GENERATED** by `python3 tools/rrenc.py catalogue` out of `tools/rrenc.py`'s
records and the talks in `apps/regulus/art/encounters/`: regenerate the table, do
not edit it. One row per standalone pool record the shipped REGULUS.ENC
holds - the four of ARRIVALS (`CORE` before REGULUS-SPEC 23.19), the three
SHORT intercepts that were HAILS until REGULUS-SPEC 23.19.9 (ENCTRAD in
GUILD, ENCPROS in MINE, ENCPATR in TOLLS), wave E6's forty-three and the
twenty-five short ones of 23.17.5 (WAYSIDE, LANES, and two more in each
faction set) and the good twenty-five of 23.17.6 (FINDS, CROSSINGS, and
two GOODWILL encounters in each faction's second group, LEDGER to SAGAS)
and the sixty-four of 23.17.7 (m41-m54's five groups, BAZAAR to WAYPOST,
and m55-m68's six, PERMITS to SHIPWRIGHT) - 164 standalone encounters -
and the three MEETINGS
that are rare encounters (23.18: MEET ODA, MOREL and BRAKA, the last rows;
a galaxy PICKS up to three meeting sets, loaded after the always-loaded
sets, none whose pilot the slot has met). Every set but the meetings and
the end missions is a CONTENT GROUP a run may or may not load
(REGULUS-SPEC 23.19); the twenty-three faction groups are MIXED and carry their
faction's missions too (23.19.9). The mission records (headers and steps,
REGULUS-SPEC 24.14), the missions' giving encounters, the two meeting
MISSIONS (MEET TALIA, MEET ISKRA) and the six pilots' END MISSIONS (sets
27-32, one loaded per run, REGULUS-SPEC 25.4-25.6,
`apps/regulus/art/encounters/end*.txt`) are not in it.

**BALANCE IS NOT SET.** Every V0 / V1 is a placeholder for a tier-0 place;
the fire scales it by (4 + tier) / 4 (23.16.1), and a `reward` column's
value is nudged by the run's standing with the faction when that is
positive (23.16.2: `ne_rep` reads `RRRN_STAND`, 24.10).
`places` *any* is `PCM_SHORT` (every place but a station). `ship` is the
record's own hull row (`rrsim.SHIP_NAMES`); *the faction's* is the
ladder's or civil table's pick. `outcomes` is what the talk's choices can
do, read off its ops - *flavour* when none.

| # | set | talk | faction | trigger | places | spawn | ship | V0 / V1 (tier 0) | reward | outcomes |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ARRIVALS | `ENCSUN` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | intel |
| 2 | ARRIVALS | `ENCNEB` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | goods: MEDICINE |
| 3 | ARRIVALS | `ENCCOM` | - | ARRIVE (at once) | comet | NONE | - | 0 / 0 | - | jump fuel |
| 4 | ARRIVALS | `ENCSURV` | MERIDIAN | ARRIVE | planet | CIVIL-FIGHTS | the faction's | 90 / 0 | - | cost: credits, intel |
| 5 | SKIES | `EVFLARE` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | subspace fuel |
| 6 | SKIES | `EVCORONA` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | subspace fuel |
| 7 | SKIES | `EVPROBE` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | intel |
| 8 | SKIES | `EVPOD` | - | ARRIVE (at once) | planet, nebula | NONE | - | 120 / 0 | - | credits |
| 9 | SKIES | `EVRING` | - | ARRIVE (at once) | planet | NONE | - | 2 / 0 | - | goods: ICE |
| 10 | SKIES | `EVGIANT` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | subspace fuel |
| 11 | SKIES | `EVGHOST` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a site |
| 12 | SKIES | `EVSTORM` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | cost: subspace fuel, a roll, cost: hull, cost: a jam |
| 13 | SKIES | `EVTAIL` | - | ARRIVE (at once) | comet | NONE | - | 0 / 0 | - | intel |
| 14 | SKIES | `EVHERMIT` | - | ARRIVE (at once) | comet | NONE | - | 90 / 0 | - | cost: food, credits |
| 15 | DEBRIS | `EVMINES` | - | SHORT (at once) | gate, belt, beacon, wreck | NONE | - | 0 / 0 | - | cost: subspace fuel, a roll, cost: hull, cost: jump fuel |
| 16 | DEBRIS | `EVSPILL` | - | SHORT (at once) | planet, gate, belt, wreck, comet | NONE | - | 2 / 0 | - | goods: ALLOYS |
| 17 | DEBRIS | `EVLOCKER` | - | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | goods: MEDICINE |
| 18 | DEBRIS | `EVSAFE` | - | ARRIVE (at once) | wreck | NONE | - | 180 / 0 | - | a roll, item: REPRIEVE, credits |
| 19 | DEBRIS | `EVLOOP` | - | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel, item: MASTHEAD |
| 20 | DEBRIS | `EVVEIN` | - | ARRIVE (at once) | belt | NONE | - | 0 / 0 | - | a site |
| 21 | DEBRIS | `EVNOTICE` | - | ARRIVE (at once) | gate | NONE | - | 0 / 0 | - | intel |
| 22 | GUILD (E) | `MERCOUR` | MERIDIAN | SHORT | any | CIVIL | wren | 150 / 0 | V0 | cost: subspace fuel, credits |
| 23 | GUILD (E) | `MERAUDIT` | MERIDIAN | SHORT | any | HOLD | lantern | 25 / 40 | - | cost: credits |
| 24 | GUILD (E) | `MERSEER` | MERIDIAN | SHORT | any | CIVIL | pilgrim | 30 / 0 | - | cost: credits, intel, a roll, cost: a tracker |
| 25 | GUILD (E) | `MERCRATE` | MERIDIAN | ARRIVE | planet | CIVIL | bulker | 40 / 1 | - | cost: credits, goods: CIRCUITS |
| 26 | GUILD (E) | `MERPURSE` | MERIDIAN | SHORT | any | CIVIL | liner | 120 / 0 | - | cost: credits, item: GOVERNOR |
| 27 | GUILD (E) | `MERTITHE` | MERIDIAN | SHORT | any | HOLD | the faction's | 20 / 0 | - | cost: credits, cost: standing |
| 28 | GUILD (E) | `MERWEIGH` | MERIDIAN | ARRIVE | gate | HOLD | the faction's | 35 / 0 | - | a roll, cost: credits, cost: standing |
| 29 | GUILD (E) | `ENCTRAD` | MERIDIAN | SHORT | any | CIVIL | the faction's | 665 / 490 | - | cost: credits, jump fuel |
| 30 | GUILD (E) | `ENCPATM` | MERIDIAN | SHORT | any | HOLD | lantern | 40 / 40 | - | cost: credits, a roll, cost: a tracker, a fight, cost: a debt |
| 31 | MINE (E) | `GORSAFE` | GORSE CO | ARRIVE | belt | HOLD | warden | 30 / 0 | - | cost: credits, a fight |
| 32 | MINE (E) | `GORSTRK` | GORSE CO | SHORT | any | CIVIL-FIGHTS | mattock | 40 / 3 | - | cost: credits, goods: ORE |
| 33 | MINE (E) | `GORLOST` | GORSE CO | ARRIVE | planet | CIVIL | skip | 105 / 0 | V0 | credits |
| 34 | MINE (E) | `GORTUSK` | GORSE CO | SHORT | any | CIVIL | dropvan | 150 / 0 | - | cost: credits, item: TUSK, cost: munitions |
| 35 | MINE (E) | `GORDRILL` | GORSE CO | ARRIVE (at once) | belt | NONE | - | 90 / 0 | V0 | goods: SCRAP, credits |
| 36 | MINE (E) | `GORBLAST` | GORSE CO | ARRIVE (at once) | belt | NONE | - | 0 / 0 | - | a roll, cost: hull, cost: subspace fuel |
| 37 | MINE (E) | `GORSTICK` | GORSE CO | SHORT | any | HOLD | warden | 25 / 0 | - | cost: credits, cost: a debt, cost: standing |
| 38 | MINE (E) | `ENCPROS` | GORSE CO | SHORT | belt, wreck, comet | CIVIL-FIGHTS | the faction's | 180 / 0 | V0 | cost: food, credits, a site |
| 39 | LOCAL9 (E) | `SCWTEA` | SCALLYWAGS | SHORT | any | HOLD | jalopy | 105 / 0 | V0 | cost: food, credits, cost: bootleg |
| 40 | LOCAL9 (E) | `SCWTIP` | SCALLYWAGS | SHORT | any | HOLD | magpie | 45 / 0 | - | cost: credits, a roll, a site |
| 41 | LOCAL9 (E) | `SCWDUES` | SCALLYWAGS | ARRIVE | belt | HOLD | prowler | 30 / 0 | - | cost: credits, a fight |
| 42 | LOCAL9 (E) | `SCWPRIEST` | SCALLYWAGS | SHORT | any | HOLD | jerrycan | 140 / 0 | - | cost: credits, item: PRIESTHOLE |
| 43 | LOCAL9 (E) | `SCWRAFFLE` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 10 / 360 | V1 | cost: credits, a roll, credits, cost: standing |
| 44 | LOCAL9 (E) | `SCWLEVY` | SCALLYWAGS | ARRIVE | wreck | HOLD | the faction's | 30 / 0 | - | cost: credits, cost: ammunition, a fight |
| 45 | LOCAL9 (E) | `ENCSMUG` | SCALLYWAGS | SHORT | any | CIVIL | magpie | 600 / 1800 | - | cost: credits, goods: GIGGLEGAS, cost: hot_goods, credits, intel |
| 46 | TOLLS (E) | `FEDFORM` | THE FEDS | ARRIVE (at once) | sun | NONE | - | 60 / 0 | V0 | credits |
| 47 | TOLLS (E) | `FEDCENS` | THE FEDS | SHORT | any | HOLD | picket | 45 / 0 | V0 | credits, a fight |
| 48 | TOLLS (E) | `FEDSPEED` | THE FEDS | SHORT | gate | HOLD | cutter | 30 / 45 | - | cost: credits, cost: a debt, a roll, cost: standing, a fight |
| 49 | TOLLS (E) | `FEDREPR` | THE FEDS | SHORT | any | HOLD | frigate | 130 / 0 | - | cost: credits, item: REPRIEVE |
| 50 | TOLLS (E) | `FEDQUAR` | THE FEDS | ARRIVE (at once) | planet | NONE | - | 25 / 0 | - | cost: credits, a roll, cost: a tracker |
| 51 | TOLLS (E) | `FEDLOST` | THE FEDS | SHORT | any | CIVIL | picket | 0 / 0 | - | intel |
| 52 | TOLLS (E) | `ENCPATR` | THE FEDS | SHORT | any | HOLD | the faction's | 40 / 40 | - | cost: credits, a roll, cost: a tracker, a fight, cost: a debt |
| 53 | PROGRAMME (E) | `ORGSURV` | THE ORG | SHORT | any | HOLD | atlas | 60 / 0 | V0 | credits |
| 54 | PROGRAMME (E) | `ORGSAMP` | THE ORG | SHORT | any | HOLD | bigbox | 50 / 2 | - | goods: LUXURIES, cost: credits |
| 55 | PROGRAMME (E) | `ORGRECALL` | THE ORG | ARRIVE | planet | HOLD | gunship | 135 / 0 | V0 | cost: machines, credits |
| 56 | PROGRAMME (E) | `ORGUPG` | THE ORG | SHORT | any | HOLD | the faction's | 160 / 0 | - | cost: credits, an upgrade |
| 57 | PROGRAMME (E) | `ORGPOINTS` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | subspace fuel |
| 58 | PROGRAMME (E) | `ORGSCAN` | THE ORG | ARRIVE | nebula | HOLD | the faction's | 0 / 0 | - | a roll, cost: a jam, cost: standing |
| 59 | PROGRAMME (E) | `ENCPATO` | THE ORG | SHORT | any | HOLD | atlas | 40 / 30 | - | cost: credits, a roll, cost: a tracker, a fight, cost: a debt |
| 60 | HALL (E) | `KLAPOET` | THE KLANG | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 61 | HALL (E) | `KLAWRECK` | THE KLANG | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | item: QUIVER |
| 62 | HALL (E) | `KLADUEL` | THE KLANG | SHORT | any | HOLD | talon | 0 / 0 | - | cost: food, a roll, a fight |
| 63 | HALL (E) | `KLAFEAST` | THE KLANG | ARRIVE | comet | HOLD | raider | 0 / 0 | - | cost: food, jump fuel |
| 64 | HALL (E) | `KLAMEAD` | THE KLANG | ARRIVE (at once) | sun | NONE | - | 2 / 0 | - | a roll, goods: BOOTLEG, cost: a tracker |
| 65 | HALL (E) | `KLABOAST` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | a roll, cost: standing |
| 66 | WAYSIDE | `EVWIND` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | a roll, subspace fuel, cost: hull |
| 67 | WAYSIDE | `EVSAIL` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | goods: LUXURIES |
| 68 | WAYSIDE | `EVCAIRN` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | a site |
| 69 | WAYSIDE | `EVDUST` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | a roll, cost: hull, cost: food, cost: subspace fuel |
| 70 | WAYSIDE | `EVECHO` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a roll, intel, cost: a jam |
| 71 | WAYSIDE | `EVSOUP` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a roll, subspace fuel, cost: subspace fuel |
| 72 | WAYSIDE | `EVCAPSULE` | - | ARRIVE (at once) | comet | NONE | - | 135 / 0 | - | a roll, credits |
| 73 | LANES | `EVCALVE` | - | SHORT (at once) | comet | NONE | - | 0 / 0 | - | a roll, cost: hull, cost: subspace fuel |
| 74 | LANES | `EVHONEST` | - | ARRIVE (at once) | beacon | NONE | - | 25 / 0 | - | cost: credits, intel, a roll, cost: a tracker |
| 75 | LANES | `EVTUMBLE` | - | ARRIVE (at once) | belt | NONE | - | 3 / 0 | - | a roll, goods: ORE, cost: hull |
| 76 | LANES | `EVBLADDER` | - | ARRIVE (at once) | wreck | NONE | - | 1 / 0 | - | a roll, jump fuel, cost: subspace fuel |
| 77 | LANES | `EVGATEFIX` | - | ARRIVE (at once) | gate | NONE | - | 180 / 0 | - | cost: machines, credits |
| 78 | LANES | `EVQUEUE` | - | SHORT (at once) | gate | NONE | - | 20 / 0 | - | cost: credits, a roll, cost: subspace fuel |
| 79 | LEDGER (E) | `MERFAIR` | MERIDIAN | SHORT | any | CIVIL | bulker | 300 / 840 | V1 | cost: credits, goods: MEDICINE, cost: luxuries, credits |
| 80 | LEDGER (E) | `MERAPPR` | MERIDIAN | SHORT | any | HOLD | pilgrim | 180 / 0 | V0 | credits |
| 81 | SHAFT (E) | `GORPINNED` | GORSE CO | ARRIVE | belt | HOLD | mattock | 360 / 0 | V0 | cost: subspace fuel, credits |
| 82 | SHAFT (E) | `GORISSUE` | GORSE CO | SHORT | any | CIVIL | dropvan | 0 / 0 | - | item: PLATING, item: HAUBERK |
| 83 | UNION (E) | `SCWFUND` | SCALLYWAGS | SHORT | any | HOLD | jalopy | 540 / 0 | V0 | cost: medicine, credits |
| 84 | UNION (E) | `SCWDO` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 0 / 0 | - | item: QUIVER, cost: bootleg |
| 85 | BUREAU (E) | `FEDCLAIM` | THE FEDS | ARRIVE (at once) | gate | NONE | - | 2 / 270 | V1 | a roll, goods: MUNITIONS, credits |
| 86 | BUREAU (E) | `FEDMEDAL` | THE FEDS | SHORT | any | HOLD | picket | 225 / 0 | V0 | credits |
| 87 | REWARDS (E) | `ORGSILVER` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | subspace fuel, intel |
| 88 | REWARDS (E) | `ORGREFUND` | THE ORG | SHORT | any | HOLD | the faction's | 750 / 0 | - | item: FETCH, credits |
| 89 | SAGAS (E) | `KLADEBT` | THE KLANG | SHORT | any | HOLD | raider | 0 / 0 | - | jump fuel |
| 90 | SAGAS (E) | `KLAJUDGE` | THE KLANG | ARRIVE | planet | HOLD | talon | 2 / 0 | - | a roll, goods: MUNITIONS, a site |
| 91 | FINDS | `EVRACE` | - | ARRIVE (at once) | sun | NONE | - | 240 / 0 | - | a roll, credits, cost: hull |
| 92 | FINDS | `EVORCHARD` | - | ARRIVE (at once) | planet | NONE | - | 2 / 6 | - | goods: FOOD, cost: machines |
| 93 | FINDS | `EVCOLONY` | - | ARRIVE (at once) | planet | NONE | - | 180 / 390 | - | cost: credits, goods: MEDICINE, cost: machines, credits |
| 94 | FINDS | `EVLAMP` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a site, intel |
| 95 | FINDS | `EVCHOIR` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a roll, an upgrade, cost: a jam |
| 96 | FINDS | `EVPILGRIM` | - | ARRIVE (at once) | comet | NONE | - | 0 / 0 | - | cost: food, jump fuel, cost: medicine |
| 97 | FINDS | `EVASTRO` | - | ARRIVE (at once) | comet | NONE | - | 120 / 360 | - | credits |
| 98 | CROSSINGS | `EVCASTAWAY` | - | ARRIVE (at once) | wreck | NONE | - | 180 / 0 | - | credits, intel, item: MASTHEAD |
| 99 | CROSSINGS | `EVSWAP` | - | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | cost: scrap, goods: MACHINES, cost: ore, goods: MEDICINE |
| 100 | CROSSINGS | `EVPODS` | - | ARRIVE (at once) | belt | NONE | - | 2 / 0 | - | a roll, goods: CIRCUITS |
| 101 | CROSSINGS | `EVKEEPER` | - | ARRIVE (at once) | gate | NONE | - | 0 / 0 | - | intel, cost: food, jump fuel |
| 102 | CROSSINGS | `EVARMOUR` | - | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | a roll, item: HAUBERK, cost: hull |
| 103 | CROSSINGS | `EVCONVOY` | - | SHORT (at once) | gate | NONE | - | 3 / 0 | - | goods: FOOD |
| 104 | BAZAAR (E) | `MERTALLY` | MERIDIAN | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 105 | BAZAAR (E) | `EVSTALL` | MERIDIAN | ARRIVE (at once) | planet, comet | NONE | - | 0 / 0 | - | cost: food, goods: MEDICINE |
| 106 | BAZAAR (E) | `EVBOTTLE` | MERIDIAN | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | intel |
| 107 | BAZAAR (E) | `MERTASTE` | MERIDIAN | SHORT | any | CIVIL | wren | 2 / 0 | - | goods: LUXURIES |
| 108 | BAZAAR (E) | `MERFUEL` | MERIDIAN | SHORT | any | HOLD | jerrycan | 710 / 0 | - | cost: credits, jump fuel |
| 109 | BAZAAR (E) | `MERAUCT` | MERIDIAN | SHORT | any | HOLD | bulker | 90 / 620 | - | cost: credits, intel, jump fuel |
| 110 | BAZAAR (E) | `MERCLERK` | MERIDIAN | SHORT | any | CIVIL | wren | 270 / 0 | V0 | credits |
| 111 | STRATA (E) | `GORSURVEY` | GORSE CO | ARRIVE (at once) | belt | NONE | - | 0 / 0 | - | intel, a site |
| 112 | STRATA (E) | `EVGEODE` | GORSE CO | ARRIVE (at once) | belt, comet | NONE | - | 2 / 0 | - | goods: ALLOYS |
| 113 | STRATA (E) | `EVSOLAR` | GORSE CO | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | subspace fuel |
| 114 | STRATA (E) | `GORCANTEEN` | GORSE CO | SHORT | any | HOLD | dropvan | 3 / 0 | - | subspace fuel, goods: FOOD |
| 115 | STRATA (E) | `GORQUIZ` | GORSE CO | SHORT | any | HOLD | the faction's | 0 / 0 | - | jump fuel |
| 116 | STRATA (E) | `GORSPARE` | GORSE CO | SHORT | any | CIVIL | dropvan | 3 / 0 | - | goods: ALLOYS |
| 117 | STRATA (E) | `GORBONUS` | GORSE CO | SHORT | any | HOLD | the faction's | 360 / 0 | V0 | jump fuel, credits |
| 118 | CHAPEL (E) | `EVWELL` | SCALLYWAGS | ARRIVE (at once) | planet | NONE | - | 3 / 0 | - | goods: ICE |
| 119 | CHAPEL (E) | `EVNUMBERS` | SCALLYWAGS | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | intel |
| 120 | CHAPEL (E) | `SCWFUEL` | SCALLYWAGS | SHORT | any | HOLD | jerrycan | 755 / 490 | - | cost: credits, jump fuel |
| 121 | CHAPEL (E) | `SCWMEET` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 0 / 0 | - | goods: FOOD |
| 122 | CHAPEL (E) | `SCWBANNER` | SCALLYWAGS | SHORT | any | CIVIL | jalopy | 240 / 0 | V0 | credits |
| 123 | CHAPEL (E) | `SCWLEAF` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 0 / 0 | - | intel |
| 124 | CHAPEL (E) | `SCWRETIRE` | SCALLYWAGS | SHORT | any | HOLD | prowler | 0 / 0 | - | item: PLATING |
| 125 | FAIRWAY (E) | `EVSALVAGE` | MERIDIAN | ARRIVE (at once) | wreck | NONE | - | 2 / 0 | - | intel, item: MASTHEAD, jump fuel, goods: MACHINES |
| 126 | FAIRWAY (E) | `EVGARDEN` | MERIDIAN | ARRIVE (at once) | planet | NONE | - | 3 / 0 | - | goods: FOOD, goods: MEDICINE |
| 127 | FAIRWAY (E) | `EVCELL` | MERIDIAN | ARRIVE (at once) | belt, wreck | NONE | - | 0 / 0 | - | jump fuel |
| 128 | FAIRWAY (E) | `EVTANKER` | MERIDIAN | SHORT | any | CIVIL | jerrycan | 800 / 0 | - | cost: credits, jump fuel |
| 129 | FAIRWAY (E) | `EVFERRY` | MERIDIAN | ARRIVE | gate | CIVIL | pilgrim | 0 / 0 | - | intel |
| 130 | WAYPOST (E) | `EVPOSTBOX` | GORSE CO | ARRIVE (at once) | beacon | NONE | - | 180 / 0 | - | credits |
| 131 | WAYPOST (E) | `EVMOTHS` | GORSE CO | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | subspace fuel |
| 132 | WAYPOST (E) | `EVLOGBOOK` | GORSE CO | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | intel |
| 133 | WAYPOST (E) | `EVGLASS` | GORSE CO | ARRIVE (at once) | comet | NONE | - | 2 / 5 | - | a roll, goods: ICE, cost: hull |
| 134 | WAYPOST (E) | `EVSMITH` | GORSE CO | SHORT | any | CIVIL | magpie | 150 / 0 | - | cost: credits, item: PLATING |
| 135 | WAYPOST (E) | `EVRACERS` | GORSE CO | ARRIVE | sun | CIVIL | wren | 0 / 0 | - | jump fuel |
| 136 | PERMITS (E) | `FEDFUEL` | THE FEDS | ARRIVE (at once) | gate | NONE | - | 400 / 0 | - | cost: credits, jump fuel |
| 137 | PERMITS (E) | `FEDCHART` | THE FEDS | SHORT | any | HOLD | picket | 0 / 0 | - | intel |
| 138 | PERMITS (E) | `FEDEXAM` | THE FEDS | SHORT | any | HOLD | cutter | 180 / 0 | V0 | credits |
| 139 | PERMITS (E) | `FEDREBATE` | THE FEDS | ARRIVE (at once) | beacon | NONE | - | 210 / 0 | V0 | credits |
| 140 | PERMITS (E) | `EVBOWSER` | THE FEDS | ARRIVE (at once) | nebula, comet | NONE | - | 490 / 0 | - | cost: credits, jump fuel |
| 141 | CHECKPOINT (E) | `FEDTOPUP` | THE FEDS | SHORT | any | HOLD | cutter | 0 / 0 | - | jump fuel |
| 142 | CHECKPOINT (E) | `FEDWITNESS` | THE FEDS | SHORT | any | HOLD | picket | 150 / 0 | V0 | credits |
| 143 | CHECKPOINT (E) | `FEDDETOUR` | THE FEDS | ARRIVE (at once) | gate | NONE | - | 0 / 0 | - | intel |
| 144 | CHECKPOINT (E) | `FEDSURPLUS` | THE FEDS | SHORT | any | CIVIL | frigate | 140 / 60 | - | cost: credits, item: GOVERNOR, goods: MUNITIONS |
| 145 | CHECKPOINT (E) | `FEDTRAIN` | THE FEDS | SHORT | any | HOLD | cutter | 120 / 0 | V0 | credits |
| 146 | CHECKPOINT (E) | `EVOLDNAV` | THE FEDS | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 147 | CONCOURSE (E) | `ORGFUEL` | THE ORG | SHORT | any | HOLD | the faction's | 535 / 0 | - | cost: credits, jump fuel |
| 148 | CONCOURSE (E) | `ORGQUIZ` | THE ORG | SHORT | any | HOLD | the faction's | 180 / 0 | V0 | credits |
| 149 | CONCOURSE (E) | `ORGTASTE` | THE ORG | ARRIVE | planet | CIVIL | magpie | 2 / 0 | - | goods: LUXURIES |
| 150 | CONCOURSE (E) | `ORGCACHE` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | a site |
| 151 | CONCOURSE (E) | `EVCOURIER` | THE ORG | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | jump fuel |
| 152 | LOUNGE (E) | `ORGGOLD` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | an upgrade |
| 153 | LOUNGE (E) | `ORGREDEEM` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | jump fuel |
| 154 | LOUNGE (E) | `ORGBIRTH` | THE ORG | SHORT | any | HOLD | the faction's | 240 / 0 | V0 | credits, goods: MUNITIONS |
| 155 | LOUNGE (E) | `ORGAUCTION` | THE ORG | SHORT | any | CIVIL | bigbox | 160 / 0 | - | cost: credits, item: COURSER |
| 156 | LOUNGE (E) | `ORGTOUR` | THE ORG | ARRIVE | planet, gate | CIVIL | liner | 0 / 0 | - | intel |
| 157 | LOUNGE (E) | `EVMEDDROP` | THE ORG | ARRIVE (at once) | planet | NONE | - | 2 / 0 | - | goods: MEDICINE |
| 158 | LONGHOUSE (E) | `KLARIDDLE` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | jump fuel |
| 159 | LONGHOUSE (E) | `KLAFUEL` | THE KLANG | SHORT | any | HOLD | raider | 445 / 0 | - | cost: food, jump fuel, cost: credits |
| 160 | LONGHOUSE (E) | `KLAGIFT` | THE KLANG | SHORT | any | HOLD | the faction's | 3 / 0 | - | goods: FOOD |
| 161 | LONGHOUSE (E) | `KLATALE` | THE KLANG | ARRIVE | planet, comet | CIVIL | raider | 0 / 0 | - | intel |
| 162 | LONGHOUSE (E) | `EVSHRINE` | THE KLANG | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | a roll, jump fuel |
| 163 | SHIPWRIGHT (E) | `KLASMITH` | THE KLANG | SHORT | any | HOLD | the faction's | 150 / 0 | - | cost: credits, an upgrade |
| 164 | SHIPWRIGHT (E) | `KLAWAKE` | THE KLANG | ARRIVE | nebula, wreck | CIVIL | raider | 2 / 0 | - | goods: MUNITIONS |
| 165 | SHIPWRIGHT (E) | `KLATOAST` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | flavour |
| 166 | SHIPWRIGHT (E) | `KLAWAGER` | THE KLANG | SHORT | any | HOLD | talon | 180 / 0 | V0 | a roll, credits |
| 167 | SHIPWRIGHT (E) | `KLABARD` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | a roll |
| 168 | MEET ODA | `METODA` | GORSE CO | ARRIVE (at once) | belt, wreck | CIVIL | the faction's, flown by ODA | 0 / 0 | - | a pilot |
| 169 | MEET MOREL | `METMOREL` | MERIDIAN | ARRIVE (at once) | gate | CIVIL | the faction's, flown by MOREL | 0 / 0 | - | a pilot |
| 170 | MEET BRAKA | `METBRAKA` | THE KLANG | ARRIVE (at once) | planet, nebula | CIVIL | the faction's, flown by BRAKA | 0 / 0 | - | a pilot |
