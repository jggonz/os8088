# Regulus Run - the encounter CATALOGUE (wave E6, REGULUS-SPEC 23.17)

**GENERATED** by `python3 tools/rrenc.py catalogue` out of `tools/rrenc.py`'s
records and the talks in `apps/regulus/art/encounters/`: regenerate the table, do
not edit it. One row per pool record the shipped REGULUS.ENC holds - the
seven of E1-E2 (CORE, HAILS) and wave E6's forty-three - fifty standalone
encounters. The MISSIONS set (id 3, REGULUS-SPEC 24.14) is not in it.

**BALANCE IS NOT SET.** Every V0 / V1 is a placeholder for a tier-0 place;
the fire scales it by (4 + tier) / 4 (23.16.1), and a `reward` column's
value is nudged by the run's standing with the faction when that is
positive (23.16.2: `ne_rep`, neutral until it reads `RRRN_STAND`).
`places` *any* is `PCM_SHORT` (every place but a station). `ship` is the
record's own hull row (`rrsim.SHIP_NAMES`); *the faction's* is the
ladder's or civil table's pick. `outcomes` is what the talk's choices can
do, read off its ops - *flavour* when none.

| # | set | talk | faction | trigger | places | spawn | ship | V0 / V1 (tier 0) | reward | outcomes |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | CORE | `ENCSUN` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | intel |
| 2 | CORE | `ENCNEB` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | goods: MEDICINE |
| 3 | CORE | `ENCCOM` | - | ARRIVE (at once) | comet | NONE | - | 0 / 0 | - | jump fuel |
| 4 | CORE | `ENCSURV` | MERIDIAN | ARRIVE | planet | CIVIL-FIGHTS | the faction's | 90 / 0 | - | cost: credits, intel |
| 5 | HAILS | `ENCTRAD` | MERIDIAN | SHORT | any | CIVIL | the faction's | 150 / 110 | - | cost: credits, jump fuel |
| 6 | HAILS | `ENCPATR` | THE FEDS | SHORT | any | HOLD | the faction's | 40 / 0 | - | a roll, cost: a theft, cost: credits, cost: ammunition, a fight |
| 7 | HAILS | `ENCPROS` | GORSE CO | SHORT | belt, wreck, comet | CIVIL-FIGHTS | the faction's | 60 / 0 | V0 | cost: food, credits, a site |
| 8 | SKIES | `EVFLARE` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | subspace fuel |
| 9 | SKIES | `EVCORONA` | - | ARRIVE (at once) | sun | NONE | - | 0 / 0 | - | subspace fuel |
| 10 | SKIES | `EVPROBE` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | intel |
| 11 | SKIES | `EVPOD` | - | ARRIVE (at once) | planet, nebula | NONE | - | 40 / 0 | - | credits |
| 12 | SKIES | `EVRING` | - | ARRIVE (at once) | planet | NONE | - | 2 / 0 | - | goods: ICE |
| 13 | SKIES | `EVGIANT` | - | ARRIVE (at once) | planet | NONE | - | 0 / 0 | - | subspace fuel |
| 14 | SKIES | `EVGHOST` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | a site |
| 15 | SKIES | `EVSTORM` | - | ARRIVE (at once) | nebula | NONE | - | 0 / 0 | - | cost: subspace fuel, a roll, cost: hull, cost: a jam |
| 16 | SKIES | `EVTAIL` | - | ARRIVE (at once) | comet | NONE | - | 0 / 0 | - | intel |
| 17 | SKIES | `EVHERMIT` | - | ARRIVE (at once) | comet | NONE | - | 30 / 0 | - | cost: food, credits |
| 18 | DEBRIS | `EVMINES` | - | SHORT (at once) | gate, belt, beacon, wreck | NONE | - | 0 / 0 | - | cost: subspace fuel, a roll, cost: hull, cost: jump fuel |
| 19 | DEBRIS | `EVSPILL` | - | SHORT (at once) | planet, gate, belt, wreck, comet | NONE | - | 2 / 0 | - | goods: ALLOYS |
| 20 | DEBRIS | `EVLOCKER` | - | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | goods: MEDICINE |
| 21 | DEBRIS | `EVSAFE` | - | ARRIVE (at once) | wreck | NONE | - | 60 / 0 | - | a roll, item: REPRIEVE, credits |
| 22 | DEBRIS | `EVLOOP` | - | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 23 | DEBRIS | `EVVEIN` | - | ARRIVE (at once) | belt | NONE | - | 0 / 0 | - | a site |
| 24 | DEBRIS | `EVNOTICE` | - | ARRIVE (at once) | gate | NONE | - | 0 / 0 | - | intel |
| 25 | GUILD | `MERCOUR` | MERIDIAN | SHORT | any | CIVIL | wren | 50 / 0 | V0 | cost: subspace fuel, credits |
| 26 | GUILD | `MERAUDIT` | MERIDIAN | SHORT | any | HOLD | lantern | 25 / 40 | - | cost: credits |
| 27 | GUILD | `MERSEER` | MERIDIAN | SHORT | any | CIVIL | pilgrim | 30 / 0 | - | cost: credits, intel, a roll, cost: a tracker |
| 28 | GUILD | `MERCRATE` | MERIDIAN | ARRIVE | planet | CIVIL | bulker | 40 / 1 | - | cost: credits, goods: CIRCUITS |
| 29 | GUILD | `MERPURSE` | MERIDIAN | SHORT | any | CIVIL | liner | 120 / 0 | - | cost: credits, item: GOVERNOR |
| 30 | MINE | `GORSAFE` | GORSE CO | ARRIVE | belt | HOLD | warden | 30 / 0 | - | cost: credits, a fight |
| 31 | MINE | `GORSTRK` | GORSE CO | SHORT | any | CIVIL-FIGHTS | mattock | 40 / 3 | - | cost: credits, goods: ORE |
| 32 | MINE | `GORLOST` | GORSE CO | ARRIVE | planet | CIVIL | skip | 35 / 0 | V0 | credits |
| 33 | MINE | `GORTUSK` | GORSE CO | SHORT | any | CIVIL | dropvan | 150 / 0 | - | cost: credits, item: TUSK, cost: munitions |
| 34 | MINE | `GORDRILL` | GORSE CO | ARRIVE (at once) | belt | NONE | - | 30 / 0 | V0 | goods: SCRAP, credits |
| 35 | LOCAL9 | `SCWTEA` | SCALLYWAGS | SHORT | any | HOLD | jalopy | 35 / 0 | V0 | cost: food, credits, cost: bootleg |
| 36 | LOCAL9 | `SCWTIP` | SCALLYWAGS | SHORT | any | HOLD | magpie | 45 / 0 | - | cost: credits, a roll, a site |
| 37 | LOCAL9 | `SCWDUES` | SCALLYWAGS | ARRIVE | belt | HOLD | prowler | 30 / 0 | - | cost: credits, a fight |
| 38 | LOCAL9 | `SCWPRIEST` | SCALLYWAGS | SHORT | any | HOLD | jerrycan | 140 / 0 | - | cost: credits, item: PRIESTHOLE |
| 39 | TOLLS | `FEDFORM` | THE FEDS | ARRIVE (at once) | sun | NONE | - | 20 / 0 | V0 | credits |
| 40 | TOLLS | `FEDCENS` | THE FEDS | SHORT | any | HOLD | picket | 15 / 0 | V0 | credits, a fight |
| 41 | TOLLS | `FEDSPEED` | THE FEDS | SHORT | gate | HOLD | cutter | 30 / 45 | - | cost: credits, cost: a debt, a roll, cost: standing, a fight |
| 42 | TOLLS | `FEDREPR` | THE FEDS | SHORT | any | HOLD | frigate | 130 / 0 | - | cost: credits, item: REPRIEVE |
| 43 | PROGRAMME | `ORGSURV` | THE ORG | SHORT | any | HOLD | atlas | 20 / 0 | V0 | credits |
| 44 | PROGRAMME | `ORGSAMP` | THE ORG | SHORT | any | HOLD | bigbox | 50 / 2 | - | goods: LUXURIES, cost: credits |
| 45 | PROGRAMME | `ORGRECALL` | THE ORG | ARRIVE | planet | HOLD | gunship | 45 / 0 | V0 | cost: machines, credits |
| 46 | PROGRAMME | `ORGUPG` | THE ORG | SHORT | any | HOLD | the faction's | 160 / 0 | - | cost: credits, an upgrade |
| 47 | HALL | `KLAPOET` | THE KLANG | ARRIVE (at once) | beacon | NONE | - | 0 / 0 | - | intel |
| 48 | HALL | `KLAWRECK` | THE KLANG | ARRIVE (at once) | wreck | NONE | - | 0 / 0 | - | item: QUIVER |
| 49 | HALL | `KLADUEL` | THE KLANG | SHORT | any | HOLD | talon | 0 / 0 | - | cost: food, a roll, a fight |
| 50 | HALL | `KLAFEAST` | THE KLANG | ARRIVE | comet | HOLD | raider | 0 / 0 | - | cost: food, jump fuel |
