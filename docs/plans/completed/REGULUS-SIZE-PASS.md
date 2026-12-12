# Regulus Run: the size pass (2026-12-12, `RR_ABI` 172)

How the RAM size pass was done. This is a record of the work, not the
contract: `docs/REGULUS-SPEC.md` is the authority, and each change below
names the section that now describes it.

## The ask

The owner (2026-12-12): a general size pass aimed at CODE, like the kernel
size passes, to take about **30KB** off the game's RAM. Every module, routine
and data format was in scope, and formats did not have to stay compatible.
Three things were ruled out:

- more than a few KB of disk growth;
- loading less content;
- any disk read during play.

## Result (MEASURED, `make regulus`)

| | before | after |
|---|---:|---:|
| launch claim | 436 KB (446,464 bytes) | **399 KB (408,528 bytes)** |
| claim + spine of the 454KB ceiling | 454 (headroom 0) | **417 (headroom 37)** |
| THE RUN'S RAM, the least machine | 60,399 | **65,519** (a whole segment again, the owner) |
| `REGULUS.O88` | 346,989 bytes | **342,541 bytes** |

That is **38,000 bytes** off the claim, with **5,120** of it spent giving THE
RUN'S RAM back its full segment (REGULUS-SPEC 28.15, *Given back*).

## How

Five agents worked at once, each in its own worktree on one area. Two more
followed for the items that cross areas: the cross-module duplicates, and the
Hercules-beside-colour pieces that came to bind THE ADAPTER'S BLOCK. The
integrator merged each branch and bumped `RR_ABI` once.

| area | main changes | about |
|---|---|---:|
| spine and data | one carve row cut at paragraphs (2.5); MODELS laid out in paragraphs; PROPS kept LZB-packed and unpacked by R3D (11.6.5); topics packed against the TEXT as dictionary (19.11.5.1-2) | 19 KB |
| SHL, SND | portrait tiles made from the pilot store (15.9.8); the row cache split, with NEW RUN's bodies over the black box (15.8.7); held rows indexed; SND's tables computed and the song format tightened (14.5) | 9 KB |
| flight and render | COMPOSE holds only the list and the frame, and the 'L' canvas lives in its home (8.2.1); R3D's by-x tables gone on 1bpp/2bpp (11.4.2); EXIT's sites stored as runs (11.4.3); FLT's turns looped (12.5.4) | 8 KB |
| STN | the outline scratch and the CGA popup save share one region; arms and parts rows trimmed; repeated code made into routines (19.13.4.1) | 3.2 KB |
| NAV, SCR | half `nv_ease`, packed `nv_cosq`, NAV's state rows for SCR (17.21.2), the directory rows 8 bytes, macros made into routines | 2.5 KB |
| cross-module | NAV's peer rows for SHL's `rg_name` and STN's `rrmsnc`, `rrstnrec`, `in_hash`; SCR's row 4 for `in_sent`; `RD_REPONLY`; `RRP_GUEST` 720 (17.21.3) | 1.8 KB |
| Hercules block | VIDH's two machines' tables in one place (8.4.1); R3D's format constants fixed per build and inks two bytes (11.4.4) | 1.3 KB |
| R3D's developer demo | removed, at the owner's word: no producer now draws nothing (11.2) | 0.26 KB |

## Defects the pass made, and how they were found

- **The props' `RRSV_UNLZB` call** left the wrong word for the service's
  `RETF 2` to drop, so the service ran with R3D's DS and R3D came back with a
  wrong DS. The fast tier's `stkapps` row caught it; the integration session
  reported it and the integrator fixed it.
- **Barred portraits in mode 0Dh**: `sh_tport` kept a byte in AH across a call
  whose `mul` writes AH. The owner saw it on the glass. The new soak row
  `regulus-ports` runs the guest's `sh_tport` against `rrtitle.port_compose`
  for all 252 portrait tiles, and fails on the broken code.

Lesson: a build-time proof that a Python model matches the OLD data does not
test the NEW guest code. Every change that moves work from data to code
needs a host harness that runs the guest routine itself.

## Trades the owner weighed

- **FLT's turn loop**: 984 bytes for about 0.2% of a frame in a normal fight
  (estimated; worst case about 0.6%, nothing with no enemy). Kept.
- **The packed cosine** (`nv_cos`): about 280 cycles a call, up to about
  0.5 ms a frame on the galaxy map only (estimated).
- **Packed props**: 100k to 150k cycles once per new prop load (estimated).

## Left for later (estimated)

- CGA's PARTS popup redraws its rows instead of saving pixels, so `st_cpg`
  joins THE UNION: 1.5 to 2 KB. It breaks 19.18.14's no-redraw rule, so it
  is the owner's decision.
- A VIDH split into composing and flipping builds: 600 to 800 bytes on the
  binding machine, for another delta on disk.
- `rd_reprieve` as an STN export, and packing `stn_stats`/`rd_part`: under
  200 bytes.
- SHL has 6 bytes of slack in its 40,128-byte slot; the spine is 48 bytes
  under its 17KB step.
