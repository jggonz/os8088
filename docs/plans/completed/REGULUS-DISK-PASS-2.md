# Regulus Run: disk pass 2

**LANDED 2026-12-13.** This is how the pass was planned and what it did;
it is not the contract. REGULUS-SPEC 19.11.7 describes what was built.

## Result (MEASURED, `make build/regulus360.img`)

| | before | after |
|---|---:|---:|
| `REGULUS.O88` | 351,878 bytes | **337,222** |
| `regulus360.img`, free clusters of 354 | 7 | **21** |
| `REGULUS.ENC` | 93,126 | 80,950 |
| THE TOPIC STORE, resident | 16,464 | 14,736 |
| launch claim + spine, of the 454 KB ceiling | 430 KB | **425 KB** |
| module images (FLT, NAV, SCR, SHL, STN, SND) | 179,286 | 175,919 |

- **Wave 1 landed** as planned, in the spine (19.11.7): 13,648 bytes off
  the package with the chunk fill and the base rebuilt from list-free
  text; the spine +254 bytes. Because the store keeps its topics packed,
  the resident saving came without touching a page drawer.
- **Wave 2: two of four items landed** with wave 1 (chunk fill, the base).
  Packing the records (2,254 measured) and NUL-ended mission names (about
  500) were NOT done: both change the spine's set read and code three
  modules share, and the disk no longer needed them. They remain options.
- **Wave 3 landed as a RAM pass.** Four agents, one worktree each: about
  3.4KB off the module images, about 1KB off the package. The estimate
  above (0.7 packed bytes an image byte) was wrong for this kind of cut:
  MEASURED 0.3 to 0.4 for removed logic, and a helper with few call sites
  makes the package LARGER. R3D cuts are a coin flip on disk (a shifted
  byte changes its three deltas).
- **Tried and taken back:** STN's bss on a 256-byte boundary (about 65
  packed bytes for about 270 bytes of bss and slot M4's whole KB).
- **Looked at, not done:** a range-checked near-call filter, 162 bytes
  over the six modules (measured).

**Verification.** `t_regulus_kexp` runs the spine's own code on an
emulated 8086 over every topic and chunk. The scoped pass
(`os88soak.py start -k 'regulus*' -k 't_regulus*'`): 87 ok of 93, 1 skip
(`regulusmega`: no Bochs on the box). `regulus-ttk` fails the same way on
the tree before the pass. `regulus-fuel-events`, `regulus-gal-map`,
`regulus-system` and `regulus-gen-setup` failed in that parallel pass and
`regulus-fuel-events` then passed 2 of 2 at the same commit and package
(`os88bisect.py sample`); the owner left them to the balance session's own
soak. NOT measured: the chunk-open time and `fl_steer` on the emulated XT,
and kern_mega's row.

---

*The plan as written before the work:*

Started 2026-12-13. Nothing below was built when this was written. It records what
was measured on the tree at `13494c60`, what is proposed, and what is only
estimated. `docs/REGULUS-SPEC.md` stays the contract and is amended before
each wave lands. The first disk plan is
[REGULUS-DISK-PLAN.md](../REGULUS-DISK-PLAN.md); the RAM size pass is
[REGULUS-SIZE-PASS.md](REGULUS-SIZE-PASS.md).

## The ask

The owner (2026-12-13): `regulus360.img` is filling up. Free about 10KB more,
so the player has room for saves and recordings and there is room for
bugfixes. Code size passes are in scope, as the kernel's are.

## Where the disk stands (MEASURED, `make build/regulus360.img`)

`REGULUS.O88` is **351,878 bytes**, 344 of the disk's 354 clusters. With
`ASSOC.DAT` and the two folders the disk has **7 clusters free**.

Each 1,024 bytes off the package frees one cluster. The targets:

| free clusters | package at most | cut needed |
|---:|---:|---:|
| 17 (the ask: +10) | 342,016 | 9,862 |
| 25 (stretch) | 333,824 | 18,054 |

| piece | bytes on disk | share |
|---|---:|---:|
| THE IMAGE: FLT, NAV, SCR, SHL, STN, SND as one stream (203,323 unpacked) | 127,151 | 36.1% |
| **the encounter pack `regulus.enc`** | **93,126** | **26.5%** |
| section A: the R3D base 21,787, the topics 16,427, the PROPS 13,424, the VID base 7,798, the ART 3,860, the panel TEXT 2,058, its table 236 | 65,590 | 18.6% |
| THE KITS: R3D and VID deltas 14,854, pilot stores 15,863, cockpit composers 13,689 | 44,478 | 12.6% |
| the spine | 12,403 | 3.5% |
| the window pictures (three, LZ4) | 9,074 | 2.6% |

The package was 236,143 bytes when the everything part landed. Of the
115,735 bytes added since, 93,126 are the encounter pack, which did not
exist then. So the pack is where this plan looks first.

## The encounter pack, opened (MEASURED)

42 sets, 419 records, 66 text chunks and the 4,096-byte base.

| part of the pack | bytes |
|---|---:|
| text chunks, LZB against the base (172,332 unpacked) | 82,323 |
| the encounter records, 16 bytes each, stored plain | 6,704 |
| the base, packed | 1,927 |
| mission names, 16 padded bytes each (76 of them) | 1,216 |
| set heads, chunk rows, the directory, the pack's head | 956 |

**The finding: 11,451 of the unpacked text bytes are word-wrap line lists.**
Every paragraph stores its line lengths twice, once for the 25-cell column
and once for the 42-cell one (REGULUS-SPEC 20.3). They are near-random bytes,
so LZB gets nothing from them. Repacking every chunk without them, same
chunking and same base, gives **70,962 bytes: 11,361 saved**.

The topic store (section A's `Z` streams) uses the same form and holds
2,065 more wrap bytes. Those are resident RAM as well as disk.

Other measurements on the same data:

| experiment | result |
|---|---:|
| Each set's records LZB-packed alone | 6,704 -> 4,450 (2,254 saved) |
| One chunk a set instead of up to three, wraps already out | 70,951 -> 68,846 (2,105 saved), but the largest set unpacks to 9,052 bytes against today's 4,608-byte chunk room |
| Static Huffman for the chunks' literals (16,141 literals, 6.49 bits each) | about 2.9KB (estimated from the entropy), for a new decoder |
| Deflate with the base as preset dictionary, a chunk at a time | 80,805: no better than LZB here |

## The plan

### Wave 1: the wrap moves to the guest (about 13KB)

**What changes.** `rrtalk.node_bytes` and `rrtext.topic_entry` stop emitting
the two line lists. The guest computes them when a chunk or a packed topic
is opened.

**Where (recommended).** The spine already unpacks an encounter chunk behind
the base and then moves it down to `RRK_WIN` (`regulus.asm` near line 5225).
That move becomes an EXPANDING move: it copies each node and writes the two
line lists after each paragraph, producing today's in-RAM form byte for
byte. The source sits 4,096 bytes above the destination and the growth is
bounded by the builder, so the copy never overtakes itself; `rrenc.py`
refuses a chunk where it would. A packed topic's open (`regulus.asm` near
line 1887) takes the same routine.

Because RAM holds today's form, STN's talk page, SHL's and SCR's topic pages
and every drawing test are untouched. STN has 5.2KB left in its segment and
gains nothing.

**The alternative**, wrapping in each page drawer at draw time, also saves
the topic store's 2KB of resident RAM. It touches three modules and their
row-count logic. Take it only if the owner wants the RAM.

**The wrap itself** is `rrtext.wrap`: greedy at spaces, a word longer than
the width split, and a token byte (01h to 06h) counted at its widest
(`rrtalk.TOKW`). A paragraph that is `RRTK_SVC` alone is one line.

**Costs (ESTIMATED).** 120 to 180 resident bytes in the spine. About 0.1 to
0.2 s more at a chunk's open on the 4.77 MHz machine: one pass over at most
4.6KB of text at roughly 30 to 40 cycles a byte. The final pass measures it
in MartyPC cycles.

**Savings.** 11,361 bytes in the encounter pack (measured by repacking).
About 2KB in the topic store (estimated: its wrap bytes pack about 1:1, as
the encounter pack's do).

**Add-on, to measure first:** the expander can also rebuild each chunk's
4-byte index rows (1,099 nodes, 4,396 unpacked bytes). Estimated 1 to 2KB.

**Proof.** The last pass's lesson applies: a Python model matching the old
data does not test new guest code. A host harness runs the guest routine
itself over every paragraph of every chunk and topic at both widths and
compares with `rrtalk.wrap`. The expanded chunk must equal today's chunk
byte for byte, which the current build provides as the reference.

**Contract changes, written first.** REGULUS-SPEC 19.11 (*the guest page
draws lines and never wraps* becomes *the spine wraps at the open*), 20.3
(the node entry on disk), 23.6 (the pack: version byte 1 -> 2), 19.11.5 (a
packed topic). One `RR_ABI` bump for the whole pass.

### Wave 2: the rest of the pack (about 3 to 5KB)

Each item is independent and is taken only if its measured saving holds.

| item | saving | note |
|---|---:|---|
| Records packed a set | 2,254 (measured, LZB a set) | NAV reads a set's records into its pool. Check first whether it reads them straight off the disk; if so the read gains an unpack. A field-packed record (the masks repeat heavily) may beat LZB and is worth one try |
| Mission names NUL-ended | about 500 (estimated) | 76 names, 16 padded bytes each |
| Chunks filled to the room the wraps free | up to 2,105 (measured bound) | With the wraps out, more talks fit under the 4,608-byte cap. No window growth |
| The base rebuilt from wrap-free text | to measure | Today's base was chosen from text that had the lists in it |

### Wave 3: a code size pass, measured in PACKED bytes (about 4KB, estimated)

THE IMAGE is 36% of the disk, and code packs badly, so a byte of code
removed is worth more on disk than a byte of most data:

| module | image | packed alone | ratio |
|---|---:|---:|---:|
| STN | 51,067 | 36,879 | 0.72 |
| NAV | 34,626 | 26,119 | 0.75 |
| SCR | 32,053 | 23,885 | 0.75 |
| SHL | 29,759 | 21,112 | 0.71 |
| FLT | 24,074 | 16,472 | 0.68 |
| R3D base | 33,293 | 21,787 | 0.65 |
| VID base | 9,808 | 7,798 | 0.80 |
| SND | 7,707 | 5,760 | 0.75 |

The kernel passes' method fits: many small cuts in small routines, one
agent a module in its own worktree, as the RAM pass did. Three rules differ
from that pass:

- **The metric is the package's bytes**, not the module's. Merging two
  copies of a block saves RAM but little disk, because the packer had
  already found the second copy. `tools/rrdups.py` shows 1,469 bytes of
  source held in two modules; that is a RAM item, not a disk one.
- **Target logic, not duplicates**: dead paths, constants a register
  already holds, flag tricks, tail calls, tables a loop can make, strings
  that repeat a word the panel TEXT has.
- **Any change that moves work from data to code** gets a host harness that
  runs the guest routine.

A 3% cut of the 222KB of module images is about 6.6KB unpacked and about
4.5KB on disk. That is an estimate; the RAM pass took 38KB off the claim but
only 4.4KB off the package, because most of it was bss and layout.

R3D counts once on disk (three of its four builds are deltas), but a change
to it must keep the deltas small: check all five delta sizes after each cut.

### Held in reserve (already measured; each costs load time)

| item | saving | cost |
|---|---:|---|
| `RRCGAD=1`: CGA portraits derived from mode 0Dh's | 1,520 | built and gated off; +1.2 s at the CGA door, +1,739 resident bytes |
| The low cockpit composer as a delta against the high one | 1,939 | about +0.6 s at a CGA or VGA door |
| Face normals computed at load | about 5,500 | +3.2 s at the door, or hitches in play |
| The window pictures in LZB | about 1,600 | about +0.8 s at every window read |

None is needed if waves 1 and 2 land as measured.

### Looked at and not proposed

- **Huffman literals for the text**: about 2.9KB for a second decoder and a
  slower open. The matches, not the literals, are 78% of the chunk bytes.
- **Deflate**: no gain over LZB a chunk at a time.
- **A solid text stream**: LZMA over all of it is 59KB, but a talk must
  open without reading its neighbours, so this is not available.

## What it adds up to

| wave | saving | basis | clusters free after |
|---|---:|---|---:|
| today | | | 7 |
| 1: wraps to the guest | about 13,300 | 11,361 measured, 2,000 estimated | 20 |
| 2: records, names, chunk fill | 3,000 to 5,000 | 2,254 measured, the rest estimated | 23 to 25 |
| 3: code pass | about 4,500 | estimated | 27 to 29 |

Wave 1 alone meets the ask. Wave 2 is cheap once wave 1 has the builder and
the format open. Wave 3 is the bugfix margin and can run in parallel, since
it touches modules and wave 1 touches the spine and host tools.

## Verification

Per the testing rules, each wave verifies on the host and names its rows;
the emulator rows run once after the last wave.

- **Host, each wave:** `make` (the fast tier), `make KERN_SMALL=1`,
  `rrbudget`'s gate, `rrenc.py --selfcheck`, `rrtalk.py --check`,
  `rrtext.py`'s topic selfcheck, the new wrap harness, and the unit rows
  `t_regulus_*`.
- **Final pass, once:** the `regulus*` soak rows that open a talk, a topic
  page and an encounter on each adapter (named from `tests/suite.py` when
  the waves are written), the door times on the 5150 CGA and Hercules, the
  chunk-open time, and kern_mega's Regulus rows beside kern_big's. Then
  `test-full`.
- **Disk:** all four `regulus*.img` geometries build; `os88fat.py ls` on
  the 360KB one gives the free-cluster count this plan is judged by.

## Decisions for the owner

1. **Wrap at the open, in the spine** (recommended), or wrap in the page
   drawers and take the 2KB of topic RAM as well?
2. **Run wave 3 now**, or keep it for when the disk next fills?
3. **A free-cluster floor**: should `rrbudget` or a unit row fail the build
   when `regulus360.img` has fewer than N clusters free, so the disk cannot
   fill silently again? N = 16 would hold what this pass buys.
