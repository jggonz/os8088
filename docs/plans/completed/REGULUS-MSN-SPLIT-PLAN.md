# REGULUS RUN - THE SPLIT: a mission segment and an encounter segment

**Status (2026-12-14): BUILT - waves 0-3 on one branch, `RR_ABI` 189.**
REGULUS-SPEC 23.20 is the contract (cited as `SPEC n`); where this plan and
the SPEC differ, the SPEC is right. The diary entry is in
[../HOW-REGULUS-WAS-BUILT.md](../../HOW-REGULUS-WAS-BUILT.md). What is left
open is the last section; when the owner signs it off this plan moves to
`completed/`.

## The brief (the owner, 2026-12-13)

Two segments of THE RUN'S RAM - missions and encounters - out of the launch
claim's headroom (REGULUS NEEDS 416 of 454 KB). Mission sets and encounter
sets each in a contiguous region of `REGULUS.ENC`; a giver encounter in its
mission's set; one pool table with a segment bit a row; THE BASE reachable
from both; fewer disk regions so fewer `int 13h` calls; kern_mega's second
segment a second selector. The aim: missions repeat less.

## The decisions (the owner, 2026-12-14, on wave 0's numbers)

1. **Way B**: mission STEPS leave THE POOL (a step is its header's record +
   16 x k).
2. **All missions, one region, one read**: no balanced split, no mission
   roll - every mission every run, one `READ_AT`.
3. **The home 36 KB, the mission segment 54 KB**, the latter one build
   constant (`RRE_MSEG`) to raise toward 64 KB later; the build fails
   clearly past it; `rrbudget` prints its use.

## Measurements

Method: `rrenc.ram_load` over galaxies 0-199, nobody known; the reads by
23.19.13's span rule over the rows' file offsets (MODELLED - the guest's
algorithm in Python); the bytes off this tree's build.

| | before (`RR_ABI` 188) | after (`RR_ABI` 189) |
|---|---|---|
| missions a run (headers, END excluded) | 42-56, mean **49.4** of 78 | 78-80, mean **79.2** (every one, and the meetings') |
| encounter records a run | 91-127, mean **109.0** | 133-147, mean **140.1** |
| THE POOL | 247-255, mean **252.9** of 255 | 214-227, mean **220.3** |
| `READ_AT`s a run | 5-8, mean **6.2** (galaxies 0-59) | **2** |
| sectors read | 115-162, mean 138.6 | 167-169, mean 168.5 |
| REGULUS NEEDS | 416 KB of 454 | **443 KB** (headroom 11) |
| THE ADAPTER'S BLOCK | 151 KB | 177 KB |
| `REGULUS.ENC` | 85,153 bytes | 86,161 |
| the mission segment | - | 55,296: the region 42,501 in 25 sets, used 43,524, **spare 11,772** |

A station's eligible board headers per faction (galaxies 0-199, every node),
in-system / cross-system: MERIDIAN 12.6 / 3.2 -> **14.5 / 5.3**, GORSE CO
13.6 / 1.6 -> **16.7 / 2.8**, SCALLYWAGS 12.2 / 2.5 -> **14.0 / 3.9**, THE
FEDS 12.7 / 2.6 -> **14.6 / 4.1**, THE ORG 12.1 / 1.0 -> **13.8 / 1.7**, THE
KLANG 12.6 / 3.5 -> **14.6 / 6.2**.

Bytes (images): NAV 33,758 -> 34,028 (+270), SCR 31,896 -> 31,941 (+45),
STN 49,419 -> 49,490 (+71), SHL 0, the spine 16,211 -> 16,302 (+91).

**Wave 0's finding** (kept: it is why the design changed): THE POOL was
already full, so a second segment alone would only have moved records -
three mission sets with steps in the pool left 68.7 encounters a run (-37%).

## The waves

### Wave 0 - the contract and the measurements
- [x] Measure today: missions, encounters, pool, reads, per-faction offers.
- [x] Measure the split: mission vs encounter bytes and records per group.
- [x] Model the two segments under A, B and C; find what binds (the pool).
- [x] SPEC 23.20 and this plan; the owner's decisions.

### Wave 1 - the host model
- [x] `rrenc.split_groups`: each mixed group's ENCOUNTER part (id + 128,
  rolled) and MISSION part (`SF_MREG`, the pack's last rows, even); talk
  filters; a giver found by `MG<n>PITCH`.
- [x] `ram_load` -> two images; the pool without steps, bit 0 the segment;
  `pool_rec`; the headers' `sraw`; `enc_stage` the home's reserve.
- [x] `emit_dir`: `ENC_MDIR`, `ENC_MOFF`, `ENC_MBYTES`, `ENC_MROWS`,
  `ENC_MCHG`, `ENC_SCR`; the stop past `RRE_MSEG`; `ENC_BOARDB` one
  station's (22 of 64); `roll_minimums` with the region (78 / 65).
- [x] `rrbudget`: `RUNRAM_TARGET` the home's, `RUNRAM_M`, the block for
  both, the mission segment's used / spare.
- [x] `rrmsn` (a step through `sraw`), `rrplay`, selfchecks green; RED ARMS:
  the region past `RRE_MSEG`, a giver left in an encounter part, a mission
  row read out of the home.
- [x] Measured (the table above).

### Wave 2 - the guest
- [x] The spine: `rr_mseg` (the home + `RRE_ESEG` / 16, `rr_bsub0`, in
  `rr_rlist`); `RRSV_RUNRAM` DX and CX; `rr_encrd` stages through the
  mission segment and reads the region in one span in place;
  `rr_sv_enctop` on `RRNV_ECHK`'s bit 15.
- [x] NAV: the region's rows (`ne_mdir`), the two-pass table without steps,
  `ne_aseg`, `ne_recs` / `ne_rece`, the walk, `ne_placed`, the placement,
  the fire's descriptor; `NE_MSEG`.
- [x] `rrmsnc.inc` (NAV, SCR, STN): `ms_seg`, `ms_load` (AH the step),
  `ms_name`, `ms_chunk`, `ms_accept`, `ms_adv`; STN's step loads and
  `st_tmoff`.
- [x] Lockstep, each with a RED ARM: `t_regulus_save` (`spine_encrd`,
  `spine_runram`), `t_regulus_encmod` (`ne_aseg`), `t_regulus_msnmod`
  (`ms_seg`).

### Wave 3 - saves, docs, ratchets
- [x] Saves: `ENC_PKEY` moved, the content fence (23.19.10) resets a save's
  open missions once; `RRRS_V` not moved.
- [x] SPEC 23.20 as built, `rrabi.inc`, the writer's guide 4.8, the diary.
- [x] Ratchets: `BLK_KB` 177, `STN_BYTES` 58,446, held-twice `rrmsnc.inc`
  946.
- [x] The final pass: `regulus-newrun`, `regulus-mission`, `regulus-dock`
  and kern_mega's `regulusmega` (results in the branch's report).

## Open

*(Moved to completed/ 2026-12-18: the three lines below are carried in
[REGULUS-OUTSTANDING.md](../REGULUS-OUTSTANDING.md) - the read time in its release
final pass, the pool and `RRE_MSEG` as headroom.)*

- The start's read time on the glass (MartyPC, 5150): MODELLED at 2 reads
  and ~30 sectors more (~+1.3 s DERIVED); not yet measured.
- THE POOL is a byte: ~28 indices free. The lift, should content need it,
  is a header index space of the mission segment's own (SPEC 23.20.8).
- `RRE_MSEG` can rise toward 65,536 when the claim has the room
  (11 KB headroom today): ~21 more missions fit as it stands.
