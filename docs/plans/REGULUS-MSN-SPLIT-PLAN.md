# REGULUS RUN - THE SPLIT: a mission segment and an encounter segment

**Status (2026-12-14): WAVE 0 DONE - the measurements and the contract
draft (REGULUS-SPEC 23.20). STOPPED for the owner's decision**: measured,
the design as written does not raise what a run offers, because THE POOL
(255 records a run, a byte's index) is already full on the mean galaxy
(252.9 of 255) - see *The finding* below. Waves 1-3 are planned against
way B of SPEC 23.20.3 and wait on the owner's choice.

Where this plan and REGULUS-SPEC differ, the SPEC is the contract (cited
as `SPEC n`). The diary entry is in
[../HOW-REGULUS-WAS-BUILT.md](../HOW-REGULUS-WAS-BUILT.md).

## The brief (the owner, 2026-12-13)

Two segments of THE RUN'S RAM - missions ~55 KB, encounters ~25 KB - out
of the launch claim's headroom (REGULUS NEEDS 416 of 454 KB). Mission
sets and encounter sets each in a contiguous region of `REGULUS.ENC`;
3-4 mission sets of ~20 missions, each balanced over the six factions and
the generics, 2-3 loaded a run; a giver encounter in its mission's set.
One pool table with a segment bit a row; THE BASE reachable from both;
fewer disk regions so fewer `int 13h` calls. kern_mega's second segment a
second selector. The aim: missions repeat less.

## Measurements (wave 0, this tree: `RR_ABI` 188, `REGULUS.ENC` 85,153 bytes)

Method: `rrenc.ram_load` at `RUN_BUDGET` (65,519) over galaxies 0-199,
nobody known; each mixed group split by building its mission part
(headers, steps, the giver encounter, the talks they name) and its
encounter part as sets of their own against THE BASE; the read count by
23.19.13's span rule over the rows' file offsets and the free room. The
two-segment figures come from a model of the plan's layout (the
encounter roll as `roll_sets`'; the mission sets drawn by the seed).
Scratch scripts, not committed; wave 1 makes them `rrenc` functions.

| | MEASURED today |
|---|---|
| missions a run (headers; END MISSION excluded) | 42-56, mean **49.4** of 78 |
| encounter records a run | 91-127, mean **109.0** |
| THE POOL | 247-255, mean **252.9** of 255 |
| sets a run | 22-27, mean 25.0 |
| `READ_AT`s a run | 5-8, mean **6.2**; 115-162 sectors, mean 138.6 |
| board missions per faction (galaxies 0-59, means) | MER 5.6/11, GOR 6.0/10, SCW 5.3/9, FED 6.2/10, ORG 3.5/6, KLA 6.5/12 |
| REGULUS NEEDS | 416 KB of 454 (headroom 38 KB) |

| bytes | MEASURED |
|---|---|
| the 78 missions' parts (229 records: 78 headers, 139 steps, 12 givers) | 42,340 - **~543 a mission** |
| the mixed groups' encounter parts (120 records) | 25,154 |
| the encounter-only groups (47 records) | 10,259 |
| the essentials (charged) | 8,062 |

### The finding

THE POOL binds, not RAM. Under the design as written (one pool, steps in
it) three mission sets leave **68.7** encounters a run (from 109: -37%),
four leave 11.6. The fix measured best is **B: steps out of the pool** (a
step is its header's record + 16 x k; 139 rows freed): three sets give
58.5 missions and 119.3 encounters (pool 200.8), all four give **78.0
missions and 119.3 encounters** (pool 223.3). C (two index spaces) gives
the same counts but needs a bit the event entry lacks. SPEC 23.20.3 has
the table.

### Sizes proposed (B; SPEC 23.20.4)

`RUNRAM_E` 36 KB (the home: head, list, base, END set, meetings, pool
table, ~26.5 KB of encounter groups) + `RUNRAM_M` 54 KB (the four mission
sets, 42,340 bytes, ~12.9 KB to grow). The block +26 KB: REGULUS NEEDS
**~442 of 454** (DERIVED; wave 2 measures it).

### Reads proposed (B; SPEC 23.20.7)

The encounter region read through the still-empty mission segment (one
span, 82-85 sectors), then the mission region in place (one span, 84
sectors): **2 `READ_AT`s a run** against 6.2, ~169 sectors against 139 -
~+1.3 s of rotation on the 360 KB XT (DERIVED) for 58% more missions.

## The waves (B; each a commit on one branch)

### Wave 0 - the contract and the measurements
- [x] Measure today: missions, encounters, pool, reads, per-faction offers.
- [x] Measure the split: mission vs encounter bytes and records per group.
- [x] Model the two segments under A, B and C; find what binds.
- [x] Write SPEC 23.20 (PLANNED) and this plan.
- [ ] **The owner chooses A, B or C, the sizes and three-vs-four sets** (SPEC 23.20.9).

### Wave 1 - the host model
Outcome: `rrenc.py pack` builds the two regions and `ram_load` the two
segments; `rrplay`, `rrmsn`, `rrtalk` read them.
- [ ] `rrenc`: mission sets built from groups' mission parts, several
  files a set, a giver's `mission N` renumbered by the builder; the pack's
  two regions; `SF_MREG`.
- [ ] `rrenc.roll_sets`/`ram_load` -> two images; the pool without steps,
  bit 0 of the record word the segment; `pool_take`, `essential_*`,
  `roll_minimums`, `ENC_BOARDB` per station.
- [ ] `rrenc.guest_open` and the talk readers with two segments; `rrmsn`'s
  step as (header, k); `rrplay` on the new pool.
- [ ] Balance the sets: >= 2 of each faction and >= 2 generics a set,
  ~20 missions; the selfcheck holds it. RED ARMS: an unbalanced set, a
  step given a pool row, a giver's N not renumbered, a set past `RUNRAM_M`.
- [ ] Measure, galaxies 0-199: missions a run and per faction, in-system
  and cross-system offers per station, encounters a run, the pool, reads -
  before and after, written here.
- Verify: `rrenc/rrmsn/rrplay --selfcheck`, `rrtalk --check`, `make`,
  `t_regulus_enc`, `t_regulus_msn*`, `t_regulus_talk`.

### Wave 2 - the guest
Outcome: a run loads the two segments in two reads; every reader follows
the row's bit.
- [ ] `rrbudget`: `RUNRAM_TARGET` = E + M, the block, `RRSV_RUNRAM`'s DX/SI;
  the composer's need under E; REGULUS NEEDS measured.
- [ ] The spine: the mission segment's paragraph (kern_big) / selector
  (kern_mega, `OSAPI_SEG`); `rr_encrd` reads the encounter region through
  the mission segment, then the mission region in place.
- [ ] NAV: the roll in two segments; the pool table without steps, the
  bit; `ne_rec` with (index, step); `ne_mfind`, `ne_mgone`, the walk, the
  placement, `ne_fire`'s descriptor.
- [ ] STN SCR SHL: `ms_load`/`ms_name` with the bit and the step; the
  board, the log page, slot 6.
- [ ] Lockstep (Unicorn), each with a RED ARM: `t_regulus_save`
  (`spine_encrd` two segments), `t_regulus_encmod`, `t_regulus_msnmod`,
  `t_regulus_stn`, `t_regulus_talk`, kern_mega's selector arm.
- [ ] `RR_ABI` 189; bytes per module counted (`rrbudget`,
  `t_regulus_budget`).

### Wave 3 - saves, docs, ratchets
- [ ] `ENC_PKEY` moved: the content fence ends a save's open missions once
  (no `RRRS_V` move); SPEC 23.20 rewritten AS BUILT with measured figures.
- [ ] Budget ratchets; the writer's guide's part 4.8 for mission sets; the
  diary.
- [ ] The final pass, at most three emulator rows and kern_mega's:
  `regulus-newrun`, `regulus-mission`, `regulus-dock`, `regulusmega`.
