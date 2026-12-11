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
| 8 | SKIES | `EVPOD` | - | ARRIVE (at once) | planet, nebula | NONE | - | 40 / 0 | - | credits |
| 9 | SKIES | `EVRING` | - | ARRIVE (at once) | planet | NONE | - | 2 / 0 | - | goods: ICE |
| 10 | SKIES | `EVGIANT` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | subspace fuel |
| 11 | SKIES | `EVGHOST` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a site |
| 12 | SKIES | `EVSTORM` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | cost: subspace fuel, a roll, cost: hull, cost: a jam |
| 13 | SKIES | `EVTAIL` | - | ARRIVE (at once) | comet | NONE | - | 0 / 0 | - | intel |
| 14 | SKIES | `EVHERMIT` | - | ARRIVE (at once) | comet | NONE | - | 30 / 0 | - | cost: food, credits |
| 15 | DEBRIS | `EVMINES` | - | SHORT (at once) | gate, belt, beacon, wreck | NONE | - | 0 / 0 | - | cost: subspace fuel, a roll, cost: hull, cost: jump fuel |
| 16 | DEBRIS | `EVSPILL` | - | SHORT (at once) | planet, gate, belt, wreck, comet | NONE | - | 2 / 0 | - | goods: ALLOYS |
| 17 | DEBRIS | `EVLOCKER` | - | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | goods: MEDICINE |
| 18 | DEBRIS | `EVSAFE` | - | ARRIVE (at once) | wreck | NONE | - | 60 / 0 | - | a roll, item: REPRIEVE, credits |
| 19 | DEBRIS | `EVLOOP` | - | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 20 | DEBRIS | `EVVEIN` | - | ARRIVE (at once) | belt | NONE | - | 0 / 0 | - | a site |
| 21 | DEBRIS | `EVNOTICE` | - | ARRIVE (at once) | gate | NONE | - | 0 / 0 | - | intel |
| 22 | GUILD | `MERCOUR` | MERIDIAN | SHORT | any | CIVIL | wren | 50 / 0 | V0 | cost: subspace fuel, credits |
| 23 | GUILD | `MERAUDIT` | MERIDIAN | SHORT | any | HOLD | lantern | 25 / 40 | - | cost: credits |
| 24 | GUILD | `MERSEER` | MERIDIAN | SHORT | any | CIVIL | pilgrim | 30 / 0 | - | cost: credits, intel, a roll, cost: a tracker |
| 25 | GUILD | `MERCRATE` | MERIDIAN | ARRIVE | planet | CIVIL | bulker | 40 / 1 | - | cost: credits, goods: CIRCUITS |
| 26 | GUILD | `MERPURSE` | MERIDIAN | SHORT | any | CIVIL | liner | 120 / 0 | - | cost: credits, item: GOVERNOR |
| 27 | GUILD | `MERTITHE` | MERIDIAN | SHORT | any | HOLD | the faction's | 20 / 0 | - | cost: credits, cost: standing |
| 28 | GUILD | `MERWEIGH` | MERIDIAN | ARRIVE | gate | HOLD | the faction's | 35 / 0 | - | a roll, cost: credits, cost: standing |
| 29 | GUILD | `ENCTRAD` | MERIDIAN | SHORT | any | CIVIL | the faction's | 150 / 110 | - | cost: credits, jump fuel |
| 30 | MINE | `GORSAFE` | GORSE CO | ARRIVE | belt | HOLD | warden | 30 / 0 | - | cost: credits, a fight |
| 31 | MINE | `GORSTRK` | GORSE CO | SHORT | any | CIVIL-FIGHTS | mattock | 40 / 3 | - | cost: credits, goods: ORE |
| 32 | MINE | `GORLOST` | GORSE CO | ARRIVE | planet | CIVIL | skip | 35 / 0 | V0 | credits |
| 33 | MINE | `GORTUSK` | GORSE CO | SHORT | any | CIVIL | dropvan | 150 / 0 | - | cost: credits, item: TUSK, cost: munitions |
| 34 | MINE | `GORDRILL` | GORSE CO | ARRIVE (at once) | belt | NONE | - | 30 / 0 | V0 | goods: SCRAP, credits |
| 35 | MINE | `GORBLAST` | GORSE CO | ARRIVE (at once) | belt | NONE | - | 0 / 0 | - | a roll, cost: hull, cost: subspace fuel |
| 36 | MINE | `GORSTICK` | GORSE CO | SHORT | any | HOLD | warden | 25 / 0 | - | cost: credits, cost: a debt, cost: standing |
| 37 | MINE | `ENCPROS` | GORSE CO | SHORT | belt, wreck, comet | CIVIL-FIGHTS | the faction's | 60 / 0 | V0 | cost: food, credits, a site |
| 38 | LOCAL9 | `SCWTEA` | SCALLYWAGS | SHORT | any | HOLD | jalopy | 35 / 0 | V0 | cost: food, credits, cost: bootleg |
| 39 | LOCAL9 | `SCWTIP` | SCALLYWAGS | SHORT | any | HOLD | magpie | 45 / 0 | - | cost: credits, a roll, a site |
| 40 | LOCAL9 | `SCWDUES` | SCALLYWAGS | ARRIVE | belt | HOLD | prowler | 30 / 0 | - | cost: credits, a fight |
| 41 | LOCAL9 | `SCWPRIEST` | SCALLYWAGS | SHORT | any | HOLD | jerrycan | 140 / 0 | - | cost: credits, item: PRIESTHOLE |
| 42 | LOCAL9 | `SCWRAFFLE` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 10 / 120 | V1 | cost: credits, a roll, credits, cost: standing |
| 43 | LOCAL9 | `SCWLEVY` | SCALLYWAGS | ARRIVE | wreck | HOLD | the faction's | 30 / 0 | - | cost: credits, cost: ammunition, a fight |
| 44 | TOLLS | `FEDFORM` | THE FEDS | ARRIVE (at once) | sun | NONE | - | 20 / 0 | V0 | credits |
| 45 | TOLLS | `FEDCENS` | THE FEDS | SHORT | any | HOLD | picket | 15 / 0 | V0 | credits, a fight |
| 46 | TOLLS | `FEDSPEED` | THE FEDS | SHORT | gate | HOLD | cutter | 30 / 45 | - | cost: credits, cost: a debt, a roll, cost: standing, a fight |
| 47 | TOLLS | `FEDREPR` | THE FEDS | SHORT | any | HOLD | frigate | 130 / 0 | - | cost: credits, item: REPRIEVE |
| 48 | TOLLS | `FEDQUAR` | THE FEDS | ARRIVE (at once) | planet | NONE | - | 25 / 0 | - | cost: credits, a roll, cost: a tracker |
| 49 | TOLLS | `FEDLOST` | THE FEDS | SHORT | any | CIVIL | picket | 0 / 0 | - | intel |
| 50 | TOLLS | `ENCPATR` | THE FEDS | SHORT | any | HOLD | the faction's | 40 / 0 | - | a roll, cost: a theft, cost: credits, cost: ammunition, a fight |
| 51 | PROGRAMME | `ORGSURV` | THE ORG | SHORT | any | HOLD | atlas | 20 / 0 | V0 | credits |
| 52 | PROGRAMME | `ORGSAMP` | THE ORG | SHORT | any | HOLD | bigbox | 50 / 2 | - | goods: LUXURIES, cost: credits |
| 53 | PROGRAMME | `ORGRECALL` | THE ORG | ARRIVE | planet | HOLD | gunship | 45 / 0 | V0 | cost: machines, credits |
| 54 | PROGRAMME | `ORGUPG` | THE ORG | SHORT | any | HOLD | the faction's | 160 / 0 | - | cost: credits, an upgrade |
| 55 | PROGRAMME | `ORGPOINTS` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | subspace fuel |
| 56 | PROGRAMME | `ORGSCAN` | THE ORG | ARRIVE | nebula | HOLD | the faction's | 0 / 0 | - | a roll, cost: a jam, cost: standing |
| 57 | HALL | `KLAPOET` | THE KLANG | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 58 | HALL | `KLAWRECK` | THE KLANG | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | item: QUIVER |
| 59 | HALL | `KLADUEL` | THE KLANG | SHORT | any | HOLD | talon | 0 / 0 | - | cost: food, a roll, a fight |
| 60 | HALL | `KLAFEAST` | THE KLANG | ARRIVE | comet | HOLD | raider | 0 / 0 | - | cost: food, jump fuel |
| 61 | HALL | `KLAMEAD` | THE KLANG | ARRIVE (at once) | sun | NONE | - | 2 / 0 | - | a roll, goods: BOOTLEG, cost: a tracker |
| 62 | HALL | `KLABOAST` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | a roll, cost: standing |
| 63 | WAYSIDE | `EVWIND` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | a roll, subspace fuel, cost: hull |
| 64 | WAYSIDE | `EVSAIL` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | goods: LUXURIES |
| 65 | WAYSIDE | `EVCAIRN` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | a site |
| 66 | WAYSIDE | `EVDUST` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | a roll, cost: hull, cost: food, cost: subspace fuel |
| 67 | WAYSIDE | `EVECHO` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a roll, intel, cost: a jam |
| 68 | WAYSIDE | `EVSOUP` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a roll, subspace fuel, cost: subspace fuel |
| 69 | WAYSIDE | `EVCAPSULE` | - | ARRIVE (at once) | comet | NONE | - | 45 / 0 | - | a roll, credits |
| 70 | LANES | `EVCALVE` | - | SHORT (at once) | comet | NONE | - | 0 / 0 | - | a roll, cost: hull, cost: subspace fuel |
| 71 | LANES | `EVHONEST` | - | ARRIVE (at once) | beacon | NONE | - | 25 / 0 | - | cost: credits, intel, a roll, cost: a tracker |
| 72 | LANES | `EVTUMBLE` | - | ARRIVE (at once) | belt | NONE | - | 3 / 0 | - | a roll, goods: ORE, cost: hull |
| 73 | LANES | `EVBLADDER` | - | ARRIVE (at once) | wreck | NONE | - | 1 / 0 | - | a roll, jump fuel, cost: subspace fuel |
| 74 | LANES | `EVGATEFIX` | - | ARRIVE (at once) | gate | NONE | - | 60 / 0 | - | cost: machines, credits |
| 75 | LANES | `EVQUEUE` | - | SHORT (at once) | gate | NONE | - | 20 / 0 | - | cost: credits, a roll, cost: subspace fuel |
| 76 | LEDGER | `MERFAIR` | MERIDIAN | SHORT | any | CIVIL | bulker | 300 / 280 | V1 | cost: credits, goods: MEDICINE, cost: luxuries, credits |
| 77 | LEDGER | `MERAPPR` | MERIDIAN | SHORT | any | HOLD | pilgrim | 60 / 0 | V0 | credits |
| 78 | SHAFT | `GORPINNED` | GORSE CO | ARRIVE | belt | HOLD | mattock | 120 / 0 | V0 | cost: subspace fuel, credits |
| 79 | SHAFT | `GORISSUE` | GORSE CO | SHORT | any | CIVIL | dropvan | 0 / 0 | - | item: PLATING, item: HAUBERK |
| 80 | UNION | `SCWFUND` | SCALLYWAGS | SHORT | any | HOLD | jalopy | 180 / 0 | V0 | cost: medicine, credits |
| 81 | UNION | `SCWDO` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 0 / 0 | - | item: QUIVER, cost: bootleg |
| 82 | BUREAU | `FEDCLAIM` | THE FEDS | ARRIVE (at once) | gate | NONE | - | 2 / 90 | V1 | a roll, goods: MUNITIONS, credits |
| 83 | BUREAU | `FEDMEDAL` | THE FEDS | SHORT | any | HOLD | picket | 75 / 0 | V0 | credits |
| 84 | REWARDS | `ORGSILVER` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | subspace fuel, intel |
| 85 | REWARDS | `ORGREFUND` | THE ORG | SHORT | any | HOLD | the faction's | 250 / 0 | - | item: FETCH, credits |
| 86 | SAGAS | `KLADEBT` | THE KLANG | SHORT | any | HOLD | raider | 0 / 0 | - | jump fuel |
| 87 | SAGAS | `KLAJUDGE` | THE KLANG | ARRIVE | planet | HOLD | talon | 2 / 0 | - | a roll, goods: MUNITIONS, a site |
| 88 | FINDS | `EVRACE` | - | ARRIVE (at once) | sun | NONE | - | 80 / 0 | - | a roll, credits, cost: hull |
| 89 | FINDS | `EVORCHARD` | - | ARRIVE (at once) | planet | NONE | - | 2 / 6 | - | goods: FOOD, cost: machines |
| 90 | FINDS | `EVCOLONY` | - | ARRIVE (at once) | planet | NONE | - | 180 / 130 | - | cost: credits, goods: MEDICINE, cost: machines, credits |
| 91 | FINDS | `EVLAMP` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a site, intel |
| 92 | FINDS | `EVCHOIR` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a roll, an upgrade, cost: a jam |
| 93 | FINDS | `EVPILGRIM` | - | ARRIVE (at once) | comet | NONE | - | 0 / 0 | - | cost: food, jump fuel, cost: medicine |
| 94 | FINDS | `EVASTRO` | - | ARRIVE (at once) | comet | NONE | - | 40 / 120 | - | credits |
| 95 | CROSSINGS | `EVCASTAWAY` | - | ARRIVE (at once) | wreck | NONE | - | 60 / 0 | - | credits, intel |
| 96 | CROSSINGS | `EVSWAP` | - | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | cost: scrap, goods: MACHINES, cost: ore, goods: MEDICINE |
| 97 | CROSSINGS | `EVPODS` | - | ARRIVE (at once) | belt | NONE | - | 2 / 0 | - | a roll, goods: CIRCUITS |
| 98 | CROSSINGS | `EVKEEPER` | - | ARRIVE (at once) | gate | NONE | - | 0 / 0 | - | intel, cost: food, jump fuel |
| 99 | CROSSINGS | `EVARMOUR` | - | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | a roll, item: HAUBERK, cost: hull |
| 100 | CROSSINGS | `EVCONVOY` | - | SHORT (at once) | gate | NONE | - | 3 / 0 | - | goods: FOOD |
| 101 | BAZAAR | `MERTALLY` | MERIDIAN | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 102 | BAZAAR | `EVSTALL` | MERIDIAN | ARRIVE (at once) | planet, comet | NONE | - | 0 / 0 | - | cost: food, goods: MEDICINE |
| 103 | BAZAAR | `EVBOTTLE` | MERIDIAN | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | intel |
| 104 | BAZAAR | `MERTASTE` | MERIDIAN | SHORT | any | CIVIL | wren | 2 / 0 | - | goods: LUXURIES |
| 105 | BAZAAR | `MERFUEL` | MERIDIAN | SHORT | any | HOLD | jerrycan | 160 / 0 | - | cost: credits, jump fuel |
| 106 | BAZAAR | `MERAUCT` | MERIDIAN | SHORT | any | HOLD | bulker | 90 / 140 | - | cost: credits, intel, jump fuel |
| 107 | BAZAAR | `MERCLERK` | MERIDIAN | SHORT | any | CIVIL | wren | 90 / 0 | V0 | credits |
| 108 | STRATA | `GORSURVEY` | GORSE CO | ARRIVE (at once) | belt | NONE | - | 0 / 0 | - | intel, a site |
| 109 | STRATA | `EVGEODE` | GORSE CO | ARRIVE (at once) | belt, comet | NONE | - | 2 / 0 | - | goods: ALLOYS |
| 110 | STRATA | `EVSOLAR` | GORSE CO | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | subspace fuel |
| 111 | STRATA | `GORCANTEEN` | GORSE CO | SHORT | any | HOLD | dropvan | 3 / 0 | - | subspace fuel, goods: FOOD |
| 112 | STRATA | `GORQUIZ` | GORSE CO | SHORT | any | HOLD | the faction's | 0 / 0 | - | jump fuel |
| 113 | STRATA | `GORSPARE` | GORSE CO | SHORT | any | CIVIL | dropvan | 3 / 0 | - | goods: ALLOYS |
| 114 | STRATA | `GORBONUS` | GORSE CO | SHORT | any | HOLD | the faction's | 120 / 0 | V0 | jump fuel, credits |
| 115 | CHAPEL | `EVWELL` | SCALLYWAGS | ARRIVE (at once) | planet | NONE | - | 3 / 0 | - | goods: ICE |
| 116 | CHAPEL | `EVNUMBERS` | SCALLYWAGS | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | intel |
| 117 | CHAPEL | `SCWFUEL` | SCALLYWAGS | SHORT | any | HOLD | jerrycan | 170 / 110 | - | cost: credits, jump fuel |
| 118 | CHAPEL | `SCWMEET` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 0 / 0 | - | goods: FOOD |
| 119 | CHAPEL | `SCWBANNER` | SCALLYWAGS | SHORT | any | CIVIL | jalopy | 80 / 0 | V0 | credits |
| 120 | CHAPEL | `SCWLEAF` | SCALLYWAGS | SHORT | any | HOLD | the faction's | 0 / 0 | - | intel |
| 121 | CHAPEL | `SCWRETIRE` | SCALLYWAGS | SHORT | any | HOLD | prowler | 0 / 0 | - | item: PLATING |
| 122 | FAIRWAY | `EVSALVAGE` | MERIDIAN | ARRIVE (at once) | wreck | NONE | - | 2 / 0 | - | intel, jump fuel, goods: MACHINES |
| 123 | FAIRWAY | `EVGARDEN` | MERIDIAN | ARRIVE (at once) | planet | NONE | - | 3 / 0 | - | goods: FOOD, goods: MEDICINE |
| 124 | FAIRWAY | `EVCELL` | MERIDIAN | ARRIVE (at once) | belt, wreck | NONE | - | 0 / 0 | - | jump fuel |
| 125 | FAIRWAY | `EVTANKER` | MERIDIAN | SHORT | any | CIVIL | jerrycan | 180 / 0 | - | cost: credits, jump fuel |
| 126 | FAIRWAY | `EVFERRY` | MERIDIAN | ARRIVE | gate | CIVIL | pilgrim | 0 / 0 | - | intel |
| 127 | WAYPOST | `EVPOSTBOX` | GORSE CO | ARRIVE (at once) | beacon | NONE | - | 60 / 0 | - | credits |
| 128 | WAYPOST | `EVMOTHS` | GORSE CO | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | subspace fuel |
| 129 | WAYPOST | `EVLOGBOOK` | GORSE CO | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | intel |
| 130 | WAYPOST | `EVGLASS` | GORSE CO | ARRIVE (at once) | comet | NONE | - | 2 / 5 | - | a roll, goods: ICE, cost: hull |
| 131 | WAYPOST | `EVSMITH` | GORSE CO | SHORT | any | CIVIL | magpie | 150 / 0 | - | cost: credits, item: PLATING |
| 132 | WAYPOST | `EVRACERS` | GORSE CO | ARRIVE | sun | CIVIL | wren | 0 / 0 | - | jump fuel |
| 133 | PERMITS | `FEDFUEL` | THE FEDS | ARRIVE (at once) | gate | NONE | - | 90 / 0 | - | cost: credits, jump fuel |
| 134 | PERMITS | `FEDCHART` | THE FEDS | SHORT | any | HOLD | picket | 0 / 0 | - | intel |
| 135 | PERMITS | `FEDEXAM` | THE FEDS | SHORT | any | HOLD | cutter | 60 / 0 | V0 | credits |
| 136 | PERMITS | `FEDREBATE` | THE FEDS | ARRIVE (at once) | beacon | NONE | - | 70 / 0 | V0 | credits |
| 137 | PERMITS | `EVBOWSER` | THE FEDS | ARRIVE (at once) | nebula, comet | NONE | - | 110 / 0 | - | cost: credits, jump fuel |
| 138 | CHECKPOINT | `FEDTOPUP` | THE FEDS | SHORT | any | HOLD | cutter | 0 / 0 | - | jump fuel |
| 139 | CHECKPOINT | `FEDWITNESS` | THE FEDS | SHORT | any | HOLD | picket | 50 / 0 | V0 | credits |
| 140 | CHECKPOINT | `FEDDETOUR` | THE FEDS | ARRIVE (at once) | gate | NONE | - | 0 / 0 | - | intel |
| 141 | CHECKPOINT | `FEDSURPLUS` | THE FEDS | SHORT | any | CIVIL | frigate | 140 / 60 | - | cost: credits, item: GOVERNOR, goods: MUNITIONS |
| 142 | CHECKPOINT | `FEDTRAIN` | THE FEDS | SHORT | any | HOLD | cutter | 40 / 0 | V0 | credits |
| 143 | CHECKPOINT | `EVOLDNAV` | THE FEDS | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 144 | CONCOURSE | `ORGFUEL` | THE ORG | SHORT | any | HOLD | the faction's | 120 / 0 | - | cost: credits, jump fuel |
| 145 | CONCOURSE | `ORGQUIZ` | THE ORG | SHORT | any | HOLD | the faction's | 60 / 0 | V0 | credits |
| 146 | CONCOURSE | `ORGTASTE` | THE ORG | ARRIVE | planet | CIVIL | magpie | 2 / 0 | - | goods: LUXURIES |
| 147 | CONCOURSE | `ORGCACHE` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | a site |
| 148 | CONCOURSE | `EVCOURIER` | THE ORG | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | jump fuel |
| 149 | LOUNGE | `ORGGOLD` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | an upgrade |
| 150 | LOUNGE | `ORGREDEEM` | THE ORG | SHORT | any | HOLD | the faction's | 0 / 0 | - | jump fuel |
| 151 | LOUNGE | `ORGBIRTH` | THE ORG | SHORT | any | HOLD | the faction's | 80 / 0 | V0 | credits, goods: MUNITIONS |
| 152 | LOUNGE | `ORGAUCTION` | THE ORG | SHORT | any | CIVIL | bigbox | 160 / 0 | - | cost: credits, item: COURSER |
| 153 | LOUNGE | `ORGTOUR` | THE ORG | ARRIVE | planet, gate | CIVIL | liner | 0 / 0 | - | intel |
| 154 | LOUNGE | `EVMEDDROP` | THE ORG | ARRIVE (at once) | planet | NONE | - | 2 / 0 | - | goods: MEDICINE |
| 155 | LONGHOUSE | `KLARIDDLE` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | jump fuel |
| 156 | LONGHOUSE | `KLAFUEL` | THE KLANG | SHORT | any | HOLD | raider | 100 / 0 | - | cost: food, jump fuel, cost: credits |
| 157 | LONGHOUSE | `KLAGIFT` | THE KLANG | SHORT | any | HOLD | the faction's | 3 / 0 | - | goods: FOOD |
| 158 | LONGHOUSE | `KLATALE` | THE KLANG | ARRIVE | planet, comet | CIVIL | raider | 0 / 0 | - | intel |
| 159 | LONGHOUSE | `EVSHRINE` | THE KLANG | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | a roll, jump fuel |
| 160 | SHIPWRIGHT | `KLASMITH` | THE KLANG | SHORT | any | HOLD | the faction's | 150 / 0 | - | cost: credits, an upgrade |
| 161 | SHIPWRIGHT | `KLAWAKE` | THE KLANG | ARRIVE | nebula, wreck | CIVIL | raider | 2 / 0 | - | goods: MUNITIONS |
| 162 | SHIPWRIGHT | `KLATOAST` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | flavour |
| 163 | SHIPWRIGHT | `KLAWAGER` | THE KLANG | SHORT | any | HOLD | talon | 60 / 0 | V0 | a roll, credits |
| 164 | SHIPWRIGHT | `KLABARD` | THE KLANG | SHORT | any | HOLD | the faction's | 0 / 0 | - | a roll |
| 165 | MEET ODA | `METODA` | GORSE CO | ARRIVE (at once) | belt, wreck | CIVIL | the faction's, flown by ODA | 0 / 0 | - | a pilot |
| 166 | MEET MOREL | `METMOREL` | MERIDIAN | ARRIVE (at once) | gate | CIVIL | the faction's, flown by MOREL | 0 / 0 | - | a pilot |
| 167 | MEET BRAKA | `METBRAKA` | THE KLANG | ARRIVE (at once) | planet, nebula | CIVIL | the faction's, flown by BRAKA | 0 / 0 | - | a pilot |
