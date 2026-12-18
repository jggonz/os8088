# Regulus Run: the disk plan

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Every DECIDED item and the release pass of 2026-12-18 LANDED (`REGULUS.O88` 335 clusters of 354). The items *Held in reserve* (they cost load time) and the encounter region's records packed a set at a time are carried as size options; the watchdog's 384 bytes leave the release build with `RRWATCH ?= 0`. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

Started 2026-12-09 from a fresh inventory of `REGULUS.O88` (283,998 bytes,
278 clusters of a 360KB disk's 354). This is a plan: it records what was
measured, what the owner decided, and what is held in reserve. It is not
the contract; `docs/REGULUS-SPEC.md` is.

Every time below is on the 4.77 MHz 8088, measured in MartyPC cycles on a
5150 with CGA unless it says estimated.

## Where the bytes were (2026-12-09)

| category | on disk | share |
|---|---:|---:|
| code | 158,348 | 55.8% |
| tables | 29,341 | 10.3% |
| text | 27,706 | 9.8% |
| portraits | 19,265 | 6.8% |
| 2D art | 16,764 | 5.9% |
| 3D models | 15,006 | 5.3% |
| window title picture | 9,068 | 3.2% |
| music and effects | 4,228 | 1.5% |
| container | 3,328 | 1.2% |
| demo recording, zero fill | 943 | 0.4% |

Per-adapter variants a given machine never uses were 46,424 of those bytes.
The first door took 22.23 s: about 17.5 s of disk I/O in 38 int 13h calls
and 11 file reads, 3.4 s of decoding.

## Decided

| item | state |
|---|---|
| Same offsets in every R3D and VID build | landed, REGULUS-SPEC 7.5.1: 9,840 bytes |
| The everything part: one LZB stream of everything every machine loads, and one kit part per adapter | LANDED (RR_ABI 135, REGULUS-SPEC 7.6). REGULUS.O88 283,998 -> 236,143 bytes. First door on the 5150 CGA, measured: 25.18 s (was 22.23), 7 progress bars (was 11), 25 int 13h calls (was 38) |
| Each machine reads only its own portrait store | part of the kit |
| R3D's maths tables generated at INIT | landed, REGULUS-SPEC 11.4.1: 2,192 bytes, +32 resident bytes a build. NAV, SCR, SND and STN's tables were skipped: each needs bss and RAM its slot does not have |
| CGA portraits derived from the 16-colour store | BUILT, GATED OFF behind `make RRCGAD=1` (RR_ABI 137, REGULUS-SPEC 21.8.2; the owner, 2026-12-09: LZB left more room than estimated and it costs ~2 s, so keep it as a switch). Under the knob: no CGA store on the disk, VIDC's INIT derives it byte-identical (`t_regulus_cgad`, which builds the option's VIDC in a private tree while it is off); 1,520 package bytes (1,536 on the tree that gated it) and one 360KB cluster saved; +1,739 resident bytes on CGA; `RR_RUNRAM_LEAST` 49,888 -> 47,632; the converter 1.167 s on the 5150, the CGA door 25.18 -> 27.20 s. Untried speed-up: skip overlay bytes equal to the base's (60% of them) |
| Window picture stored chunky | DROPPED after measuring: chunky needs BLIT4 on dithered art, about 1.38 s a paint against BLITP's 106 ms; LZB alone saves 1.6KB over three parts and adds about 0.8 s to every window read |

## The release pass (2026-12-18)

The owner, before the first release: *"there are 8-9kb free, and I'd like
to have ~15kb free; a little more room for bugfixes, and then enough for
their savegames and a recording ... without compromising load times or
performance."* `REGULUS.O88` was 350,781 bytes, 343 clusters, 8 free of the
360KB disk's 354.

Where the bytes were, by part of the package:

| part | on disk | what |
|---|---:|---|
| the everything part | 187,874 | THE IMAGE 129,558 (FLT, NAV, SCR, SHL, STN, SND: 177,739 of code and tables); section A 58,316 (the VID and R3D bases 29,084, the props 8,358, the art 3,860, the panel text 2,058, the seven topics 14,720, its table 236) |
| the encounter pack | 95,533 | 76 chunks of talk text 82,120, the base 1,910, 523 records 8,368, heads, rows and names 3,135 |
| the kits | 45,083 | five deltas 15,499, three pilot stores 15,863, two cockpit composers 13,646 |
| the spine | 13,156 | LZB |
| three window pictures | 9,074 | LZ4 |

| item | state |
|---|---|
| The encounters' base chosen from the shipped sets' own chunks | **LANDED** (REGULUS-SPEC 23.15.8). `REGULUS.ENC` 95,533 -> 86,722, `REGULUS.O88` 350,781 -> 341,954 (**-8,827**), 17 clusters free. No guest code, no RAM; a run's start reads 82,180 -> 76,247 bytes on average. Three quarters of the old base was a library no shipped encounter uses. The trade: library-written text no longer packs better than natural words |
| The mission region's records and names packed on the disk | **LANDED** (REGULUS-SPEC 23.20.9, 2026-12-18; the owner: *"check that the missions are also optimally packed"*). The missions' talk text was packed against the new base already (34 of its 76 chunks; the base is chosen over all of them) - a base of the missions' own measured 568 bytes better on their chunks and costs a second 2.3KB packed base and 4KB of RAM, so no. What was not packed was each mission set's 16-byte RECORDS and NAMES, 6,496 bytes raw: now LZB streams packed against the region already unpacked in front of them, 3,324 bytes with their length words. The mission region on the disk 46,028 -> 42,995, `REGULUS.O88` 342,514 -> 339,529 (**-2,985**), regulus360.img 16 -> 19 clusters free. RAM: THE MISSION SEGMENT's layout and spare (8,245) unchanged; the spine +59 resident bytes. Load: 6 fewer sectors read (~-0.27 s) against ~0.2 s of unpacking and ~0.1 s of copying, DERIVED, not re-timed |
| THE MODULE BLOCK's order chosen for THE IMAGE's stream | **LANDED** (REGULUS-SPEC 7.6, 2026-12-18): W1 M2 **M4 M3 M1** S - STN behind NAV, SHL last before SND. All 120 orders of the five modules before SND were packed; the shipped order was 600 bytes from the best. THE IMAGE 130,120 -> 129,520, `REGULUS.O88` 339,870 -> 339,262 (**-608**). No module byte, no RAM, no decode time; the stream is under two 65,024-byte reads now (129,520 of 130,048), so a door makes one `READ_AT` fewer (`rrbudget`'s door lines: 5 -> 4) until it grows 528 bytes |
| The encounter region's records the same way | measured, not built: 3,472 raw -> 2,340 a set at a time (no region in front of them: the rolled sets land in the home in roll order), about 1.1KB; it changes the coalesced read's move into an unpack per set |
| The topics against a shared base | DROPPED after measuring: they are packed against THE TEXT already (19.11.5.1); a 2KB cover of the other topics in front saves 428 bytes of 12,748 before its own ~1KB is paid for, and the window has no room for it behind HAILS' 8,019 |
| The watchdog out of the release build (`RRWATCH=0`) | the owner's call at the release, already planned (19.10.10): 384 bytes of package measured (the spine 16,793 -> 16,364) |
| LZB's deeper parse (`os88lz` `deep`) on the door's streams | DROPPED after measuring: 53 bytes over the whole everything part. The default parse already costs every nearer match |
| The base's pieces ranked by the match bytes the parse takes from them | held in reserve: 460 bytes more, for some 5 s in every process that builds the base |

Everything under *Held in reserve* below still costs load time for its
bytes and was not taken: the normals (5.5KB, +3.2 s at the door), the low
composer as a delta (1,939, +0.6 s), `RRCGAD=1` (1,520, +1.2 s at the CGA
door), the window pictures in LZB (1.6KB, +0.8 s a window read).

## Evictions (checked 2026-12-09)

The only thing evicted in play is the cockpit composer: in a run its home is lent as THE RUN'S RAM (13.2.2). It is a kit member with a stream of its own and is read back ALONE (`rr_ckrd`, one READ_AT of 8 to 9KB), never the kit and never THE IMAGE. No module of THE IMAGE is evicted by anything but a test's `RRMB_EVICT`; topics are held in RAM; encounter sets are read from their own part. A window moved to another adapter's display is a first door again, as it was before.

## Held in reserve

Both are sound and measured. Neither is taken now because each costs load
time for its bytes. They stay legitimate options for a later size pass.

### Face normals computed when a model loads

Normals are about a third of the model bytes. Computing them on the guest
saves about 5.5KB packed (estimated; 4.0KB measured on the props alone).

- The guest routine (Newell's method with byte products, a gcd by `div`,
  the shade by a three-step 32-bit search) reproduces the shipped normals
  byte for byte on all 1,220 faces.
- It costs 13,643 cycles a face. All at the door that is +3.49 s, net
  +3.2 s after the smaller read.
- Per prop at first use it is +0.094 s a prop and +0.46 s at R3D's INIT,
  which shows as hitches in play.
- The host generator would have to use the same integer algorithm, held
  exact by a host proof.

### The low cockpit composer as a delta against the high one

`rrckl` and `rrckh` are one source built twice. Shipping `rrckl` as an
`rrdelta` against `rrckh` saves 1,939 bytes packed (measured).

- It costs about +0.6 s at a CGA or VGA door: the base must be read and
  decoded first (+0.13 s decode, +0.03 s to apply, and one more read).
- Inside a per-adapter kit the extra read may disappear, so re-measure it
  there before deciding.

## Looked at and dropped

- **Globals through a pinned base register.** Up to 5KB packed with
  today's per-member streams, but about zero once the modules share one
  stream, and every version buildable without freeing a register grows the
  file. No register is free.
- **Merging the flight and shell groups without merging their streams.**
  8 bytes.
- **Splitting code into opcode and operand streams.** 2 to 5% worse.

## Codecs (measured over everything the OS ships)

| codec | size against LZ4 | decode time on code against LZ4 | decoder bytes |
|---|---:|---:|---:|
| LZ4 as shipped | 0 | 1.00 | 175 |
| LZSA1, token-priced parse | −5.6% | 1.07 to 1.10 | 221 |
| LZSA2 | −13.6% | 2.20 to 2.34 | 342 |
| LZB as shipped | −12.8% | 3.00 to 3.14 | 156 |

The codec work is not Regulus work and is handed off in
[LZ-CODEC-HANDOFF.md](../LZ-CODEC-HANDOFF.md). In short: a point between LZ4 and LZB exists but is small. Adopting LZSA1 OS-wide
would need a package-header format change, because all eight flag bits are
taken. Two cheaper findings came out of the same work: a token-priced LZ4
parse decodes 3 to 11% faster for +0.1% bytes with no format change, and
LZSA2 matches LZB's size at about 0.7 of its decode time.
