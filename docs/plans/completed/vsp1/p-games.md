# vsp1 p-games: the games' packages, disk bytes first

Agent `p-games`, branch `vsp1-p-games`, base `15e31dc81` (the brief's commit
on `5a9028e81`). Owns `apps/1942/`, `apps/excitebike/`, `apps/drmario/`, the
`apps/wire*/` games, `apps/isotron/`, `apps/redline/`, `apps/lemmings/` and
every other game. Everything below is ASSEMBLED and PACKED with the tree's own
`tools/os88pkg.py`; nothing is estimated unless it says so.

## BASE AND TIP

| package | base packed | tip packed | delta | base image + bss | tip image + bss |
|---|---|---|---|---|---|
| `1942.O88` | 226,438 | **201,526** | **-24,912** | 38,097 + 6,454 = 44,551 | 36,444 + 7,926 = 44,370 (**-181**) |
| `REDLINE.O88` | 39,476 | **39,456** | **-20** | 40,892 + 23,196 (part `.modi` 20,272) | 40,892 + 23,196 (part `.modi` 20,252, -20) |

Every other package is byte-identical (cyclone and excitebike were tried and
reverted, REFUSED below).

1942's parts, packed (lz4, each its own stream):

| part | base | tip |
|---|---|---|
| `SEA.V42` | 41,188 | 33,818 |
| `REEF.V42` | 41,169 | 33,934 |
| `PORT.V42` | 36,780 | 29,865 |
| `1942L.GFX` | 6,410 | 4,076 |
| the image (1942.bin) | 38,097 unpacked | 36,444 unpacked |
| every other part | unchanged | unchanged |

Disks (1942 rides no shipped disk - `1942disk` and the `allapps` set):

| disk | base | tip |
|---|---|---|
| `1942-360.img` (360KB, 1KB clusters) | 229 / 354 | **204 / 354** (-25) |
| `1942.img` (1.44MB, 512 B clusters) | 456 / 2,847 | **407 / 2,847** (-49) |
| `allapps*` | - | not built (on demand, needs SmallerC); 1942 is 24,912 bytes shorter there |

REDLINE rides `os8088.img`, `os8088-120.img`, `util360.img`, `more720.img` and
kern_mega's system disks: 39,476 -> 39,456 crosses no cluster on any of them.
No shipped disk's cluster count moved.

No kernel, module or driver was touched.

## TAKEN

1. **1942: the three VGA scenes ship ROW-MAJOR** (`tools/1942assets.py`
   `scene`, `apps/1942/video.inc` `n_scenecheck`): -21,520 packed (119,137 ->
   97,617 over SEA/REEF/PORT .V42). They were four 64x240 planes end to end;
   lz4 finds the terrain's horizontal repeats in pixel order and not across a
   plane's every-fourth pixels. The copy into the latch area now takes plane p
   as every fourth byte from p (8-byte groups of `mov al,[si+d]` /
   `mov ah,[si+d+4]` / `stosw`, `loop` per group, `sub si,61439` between
   planes): image +37. **Speed** (8088 hand count, `max(clocks, 4 x bytes)`):
   ~26.6 clocks a byte against `rep movsw`'s ~12.5, so **~+0.18 s per VGA scene
   load at 4.77 MHz** (61,440 bytes), behind `1942  LOADING GRAPHICS`, once per
   four stages and on resume; against it, each scene is ~7.2 KB (14 sectors)
   less read off the floppy (~0.3 s at 250 kbit/s) and a stream with fewer
   literals to expand. Not on a frame path. CGA/MCGA never read a V42. Equivalence:
   a unicorn harness ran the assembled loop against SEA's committed pixels and
   compared all four planes x 240 rows with the old layout's (`copy ok True`).
   CGA's C42 in column order would pack 1,005 bytes shorter over three scenes
   but costs a strided copy on the CGA XT itself - REFUSED below.
2. **1942: the latch cache part `1942L.GFX` ships its four planes
   INTERLEAVED** (`vga_cache`, `n_loadgfx`): -2,334 packed (6,410 -> 4,076).
   The copy is word pairs `[si]`,`[si+4]` per `stosw`, `add si,8`, `loop`
   (cache plane 4,078 bytes, even - the generator refuses an odd one). ~33
   clocks a byte against `rep movsb`'s ~17: **~+55 ms per FSX bracket entry
   on a VGA** at 4.77 MHz, against ~2.3 KB less read. Image +13. Unicorn
   harness against the part's bytes: all four planes identical.
3. **1942: `n_yv`, `n_yc`, `n_xc` built in bss at entry** (`n_entry`,
   generator no longer emits them): -1,008 packed, image -1,472, bss +1,472
   (RAM neutral; the loop is the +57 in image). Values byte-identical (unicorn
   run of the assembled loop against the generator's formulas: all three
   tables equal). Entry cost ~63k clocks, ~13 ms at 4.77 MHz, once a launch.
   The readers' `[n_yv+si]` keep their disp16 form: no cycle moves in the
   draw paths.
4. **1942: identical splash bands emitted once** (`tools/1942front.py`):
   18 of the 60 lz4 bands (the blank rows round the title, all three
   adapters) are named by the table instead of repeated. Image -288, packed
   -64. The bands are only read (`n_frontsources`).
5. **REDLINE: the inspector's two "has a video BIOS / answers 1A00h"
   predicates** (`ri_p_vid`, `ri_c_mem`'s ROM walk) as a range test (kind <=
   MCGA and not Hercules/CGA) instead of four compare-and-branch pairs each:
   `.modi` -20 unpacked and packed, file -20. Same answer for every VID_*
   value 0-255 (by reading: 0,3,4,5 ask, 1,2 and >5 do not, as before). DX is
   no one's in the ROM loop (`ri_umbline.open` saves it). Not on a measured
   path: the two compares the VESA work changed in `workloads.inc` are
   untouched, so `redlinehost`'s shape hash and `--calibrate` see the same
   bytes.

SPEC.md 101.2 says the new V42 and 1942L layouts and the tables' move.

## REFUSED

- **Cyclone `cy_pal`** (the VESA work's +7): reordering it and merging the
  `mov al`/`mov ah` pairs is image -4 but **LZB-packed +14** (9,506 ->
  9,520); the two halves alone pack +8 and +0. The packed file is the judge.
- **Excitebike's MCGA presenter** (`mcga.inc`: `mov ds,[xm_rseg]`, `inc bp`,
  the bank toggle as one `xor word [xm_par],2000h` - faster and -17 bytes):
  **packed +64** (49,580 -> 49,644). Probing showed it is not the code but
  the IMAGE END: the same edits with 17 bytes of pad pack 8 bytes SMALLER
  than the base, and with 1 byte of pad +1 - every bss address moves with the
  image end and the lz4 parse swings by ~70 bytes. Not taken (a pad is not a
  saving). Note for `p-sdk` below.
- **CGA scenes column-major**: -1,005 packed, but the CGA machine (the real
  XT target) would pay a stride-80 transpose on every scene load (~+0.1 s)
  for ~2 sectors of read. Slower on the slowest machine.
- **CGA scenes derived from the V42s at load**: -16 KB packed, but a CGA would
  read and expand 61 KB a scene instead of 16 KB.

## DEFERRED (next pass's list)

- **SKIES "ships unpacked" - it does not.** `pkgs.py` reports image = file
  because `image_unwrap` returns the whole file for a parted package whose
  image is not compressed. Part 0 (the program, 61,681) is lz4+E8 to 33,693
  and `csw.z` is packed stream by stream (OP_SELF). Only the 1,698-byte
  LOADER image is plain, because `os88pkg` refuses: *"lz4 saves 122 bytes but
  its in-place layout needs 2088 of the 2048-byte region"*. Packing it is
  -122 bytes = **one 512-byte cluster on `apps.img`** (44,656 is 112 past a
  boundary). It needs either the loader's packed body 40 bytes shorter (it is
  almost all `os88partsbody.inc`, p-sdk's) or the region 512 B larger for the
  loader's lifetime only (bss pad; the region is freed at the re-home) - the
  second is a transient +512 RAM at launch: owner's call if anyone wants it.
- **Near-boundary packages on `apps.img`** (512 B clusters; bytes past the
  last boundary): Missile 93, WireFleet 105, SKIES 112, Arkanoid 146. Each
  that many packed bytes is a cluster on the 3-free disk.
- **1942's sprite banks** (`1942C.GFX` 26,730 packed, `1942V.GFX` 12,239):
  four horizontal phases of each sprite are stored; a record order or a
  phase layout lz4 likes better is unexplored. The CGA compiled programs are
  the fast path and stay compiled.
- **1942's display lists** (`n_cacheN_*` in 1942art.inc, resident) and the
  campaign tables: not looked at.
- **Lemmings' pointer map** (`ovl_mouse_map`): the two `lem_dw >= 32` /
  `lem_dh >= 8` guards cannot be false on any desktop os8088 has; dropping
  them is a few bytes of C. Not built here (Lemmings' data is fetched).
- **WireArena, DrMarco, PXSTEIN, WireFleet, isoTron**: not reached. WireArena
  is LZB with delta-coded tables already; DrMarco's front art is its own row
  codec; PXSTEIN's parts pack to 49%/23%.

## WANTS THE OWNER

- **1942's parts as LZB** (`--part-compress lzb`; the kernel decodes it,
  SPEC.md 20.13.5): measured on the base parts, SEA.V42 41,188 -> 35,869,
  1942C.GFX 26,730 -> 22,632, 1942V.GFX 12,239 -> 9,650, 1942.SFX 7,724 ->
  7,632 (~13-20% per part), at ~4x the decode time per scene and per bracket
  entry (SPEC.md 20.13.5's ~+26 ms per KB of image off a 360KB floppy).
  1942 rides no shipped disk, so the trade is the owner's as for the other
  eighteen LZB builds.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

- **p-sdk / `tools/os88pkg.py`**: a package's lz4 size moves by tens of bytes
  when its image end moves (excitebike: -17 image -> +64 packed; +17 bytes of
  pad -> -8). A small code saving in a package is therefore often not
  measurable as a packed saving, and the reverse. Worth knowing before the
  next per-package pass judges small items; an `os88pkg` parse that is less
  sensitive to the bss base is p-sdk's question.
- **`/home/user/vc-logs/vsp1/pkgs.py`**: `image_unwrap` returns the whole
  file for a parted package with a plain image (SKIES, PXSTEIN's 3,258 is the
  loader), so "image = packed" there does not mean unpacked.

## ROWS TO RUN (named, not run)

- 1942: `1942`, `1942front`, `1942sound`, `1942mcga`, `pkgmove-1942`
  (tests/n1942.py checks the scene pixels against `apps/1942/art/*.idx`
  through the guest loader, and the part rows' lengths).
- REDLINE: `redlineinspcga`, `redlineinspherc`, `redlineinspvga` (the
  inspector's video and memory pages), `redlinehost`.
- The packing gates every package change reaches: `lzbclust`.

## DEFECTS FOUND

None in the packages. The brief's "SKIES ships UNPACKED" is a measuring
artefact (above).

## Gates run

`nice make -j1` twice (fast tier: 59 passed, 0 failed, 1 skipped on the
second), `checkdocs`, `make build/1942.o88 build/1942-360.img`, the unicorn
harnesses named above. No emulator was started.
