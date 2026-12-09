# Regulus Run: encounter counts (2026-12-09)

A dated MEASUREMENT of one tree, for docs/REGULUS-SPEC.md 23 (the
ENCOUNTER contract). It goes stale by design; the contract and
`tools/rrenc.py` are the authority. Reproduce with:

    python3 tools/rrenc.py counts -n 60 -j 4 --json build/rrenc/counts60.json
    python3 tools/rrenc.py text

**What was measured.** `tools/rrplay.py`'s playbot (policy `careful`,
ship class WREN) over galaxies 1-60, one run each, with a recorder
subclass that notes every place it ARRIVES at. `rrenc.py` then applies
REGULUS-SPEC 23.5's arrival roll to those arrivals. The playbot goes only
where play takes it: stations, gates, salvage. A second player, the
EXPLORER, is modelled as having one first arrival at EVERY place of every
system the playbot entered. That is the upper bound on what an
event-hungry player meets.

**What was not measured.** No guest code exists. Read and decode times
are PREDICTED from the 5150 table (about 400 ms an int 13h call) and
19.11.5's measured LZB rate. Packs are SYNTHETIC: the 19 shipped talks
reused in rotation at 2.5 talks an encounter, with an authored-like
place-class mix (`rrenc.SYNTH_MIX`, a guess). Sites count as places
whether or not the playbot found them, which overcounts the explorer
slightly.

## The runs

60 runs. Ends: REGULUS 29, stranded 15, killed 9, broke 7. Systems
entered: mean 8.5 (3-14).

## Places, by class

| class | per galaxy (27 nodes) | in the systems entered | first arrivals a run (bot) | all arrivals a run (bot) | odds |
|---|---|---|---|---|---|
| SUN | 28.1 | 8.5 | 0 | 0 | 80% |
| PLANET | 83.7 | 26.3 | 0 | 0 | 80% |
| NEBULA | 17.1 | 4.7 | 0 | 0 | 80% |
| STATION | 46.9 | 15.4 | 6.95 | 7.28 | 10% |
| GATE | 78.7 | 25.8 | 15.10 | 15.83 | 10% |
| BELT | 23.2 | 6.9 | 2.65 | 2.65 | 10% |
| BEACON | 10.0 | 3.4 | 0 | 0 | 10% |
| WRECK | 14.6 | 3.9 | 1.13 | 1.13 | 10% |
| COMET | 7.9 | 2.2 | 0 | 0 | 80% |
| SITE | 42.6 | 12.3 | 0 | 0 | 10% |

A galaxy has about 353 places, 13.1 a system. NOTHING-TO-DO places are
136.8 of them (39%) and SOMETHING-TO-DO places 216 (61%).

**Events a run (expected, at the owner's odds):**
- **playbot**: 25.8 first arrivals, **2.52 events**. All of them come at
  10%, because it never goes to a planet.
- **explorer**: 109.3 places, **40.3 events**, about 4.7 a system. About
  80% of those land on NOTHING-TO-DO places.

## Repeats: how many encounters are in memory, and how often one comes back

"loaded" is the number of records in memory for a run. "in-run repeat" is
the share of a run's events that met a record already met in that run.
"met before" is the share of run 10's events whose record was met in runs
1-9 (a returning player). The budgets:
- runram: THE RUN'S RAM's 17,488 bytes;
- +24K: that plus a 24 KB headroom row;
- all: the whole pack.

| pack (encounters) | pack bytes | budget | loaded | bot events | bot in-run repeat | explorer events | explorer in-run repeat | met before (bot / explorer) |
|---|---|---|---|---|---|---|---|---|
| 20 | 20,317 | runram | 14 | 3.0 | 0.475 | 40.3 | 0.833 | 0.962 / 0.994 |
| 20 | 20,317 | +24K, all | 20 | 3.0 | 0.339 | 40.3 | 0.768 | 0.977 / 0.996 |
| 50 | 49,191 | runram | 15.5 | 2.7 | 0.280 | 37.8 | 0.816 | 0.696 / 0.937 |
| 50 | 49,191 | +24K | 38.7 | 3.0 | 0.136 | 40.3 | 0.668 | 0.794 / 0.981 |
| 50 | 49,191 | all | 50 | 3.0 | 0.096 | 40.3 | 0.616 | 0.814 / 0.978 |
| 100 | 96,604 | runram | 17.5 | 2.6 | 0.308 | 39.7 | 0.791 | 0.452 / 0.720 |
| 100 | 96,604 | +24K | 42 | 2.9 | 0.170 | 40.3 | 0.629 | 0.543 / 0.920 |
| 100 | 96,604 | all | 100 | 3.0 | 0.073 | 40.3 | 0.408 | 0.678 / 0.955 |
| 200 | 193,003 | runram | 17.3 | 2.2 | 0.331 | 38.8 | 0.761 | 0.274 / 0.463 |
| 200 | 193,003 | +24K | 41.9 | 2.9 | 0.216 | 40.1 | 0.571 | 0.386 / 0.798 |
| 200 | 193,003 | all | 200 | 3.0 | 0.051 | 40.3 | 0.220 | 0.525 / 0.895 |

At the run's-RAM budget, a roll that finds no eligible record wastes 0.3-0.7
events a run for the bot and 0.6-2.5 for the explorer. With more loaded,
that falls to about 0.

## The text

| | figure |
|---|---|
| the shipped talks | 19 talks, 97 nodes, 13,485 bytes of node entries, 710 bytes a talk |
| a site's talk | 173-597 bytes |
| LZB by chunk cap (unpacked) | 2,048: 0.620; 4,096: 0.547; 6,144: 0.521; 8,704: 0.502 |
| an encounter at 2.5 dialogs, packed with its set | about 965 bytes |
| a set (6 records, about 2 chunks) | about 5.6 KB |

| pack | bytes | 1 KB clusters | regulus360 (280/354 today) |
|---|---|---|---|
| 20 encounters (50 dialogs) | 20,317 | 20 | 300: fits |
| 80 encounters (200 dialogs) | 78,106 | 77 | 357: 3 over |
| 200 encounters (500 dialogs) | 193,003 | 189 | 469: does not fit |

## What follows from it

1. THE RUN'S RAM holds 14-18 encounters. An explorer meeting 40 events a
   run will see repeats in most of them. A 24 KB headroom row cuts the
   explorer's in-run repeat rate from about 0.77 to about 0.60 and more
   than doubles the encounters in memory.
2. Authoring should go to NOTHING-TO-DO places first (planets, suns,
   nebulae, comets): 80% of an explorer's events land there. The playbot
   meets none of them, so it is a floor, not a typical player.
3. The owner's scale (about 200 encounters at 2.5 dialogs) is about 189
   clusters at today's talk length. That does not fit the one 360 KB disk
   alongside the game.
