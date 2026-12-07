# vsp1 / p-net - the network packages' size pass (PACKAGES: disk bytes first)

Branch `vsp1-p-net`, cut at `15e31dc81`; two commits, `4410c3a66` and
`27d3df4d3`. Owns `apps/browser/`, `apps/telnet/`, `apps/ftpd/`,
`apps/wirechat/`, `apps/thewire/` and the Weave family (`apps/weave/`,
`apps/loom/`). The judge is the PACKED `.o88`; every figure below is
assembled and packed by the build, never estimated. `make` (fast tier: 59
passed, 0 failed) green at both commits. No row was run (brief section 1).

## BASE AND TIP

| file | packed base | packed tip | delta | 512 B / 1 KB clusters | image base -> tip |
|---|---:|---:|---:|---|---|
| `BROWSER.O88` | 114,161 | **114,097** | **-64** | 223 / 112, unchanged | main 50,583 -> **50,506** (-77); part 1 35,075 -> 35,071 (-4); part 0 13,934 |
| `FTPD.O88` | 11,585 | **11,574** | **-11** | 23 / 12 | 14,102 -> 14,086 (-16) |
| `WIRECHAT.O88` | 16,495 | **16,464** | **-31** | 33 / 17 | 22,822 -> 22,777 (-45) |
| `THEWIRE.O88` | 8,656 | 8,656 | 0 | 17 / 9 | 11,772 -> 11,761 (-11) |
| `WEAVE.O88` | 40,607 | **40,575** | **-32** | 80 / 40 | resident 43,958 -> 43,956; `WEAVE.WSM` 5,093 -> 5,091 |
| `TELNET.O88` | 10,712 | 10,712 | 0 | 21 / 11 | 15,082 |
| `LOOM.O88`, `LOOM.WPV` | 49,468, 11,530 | same | 0 | - | - |

Disks (`disks.py` at the tip): `apps.img` 2,844 of 2,847 (3 free, as at the
base), `apps120.img` 12 free, `network360.img` 180 of 354, `os8088-360.img`
26 free, `setup-360.img` 10 free - no cluster moved either way. The Browser
needs -433 more packed bytes (113,664) before `apps.img` gets a cluster back
from it; nothing short of WANTS THE OWNER 1 below gets there.

**The Browser's 64KB segment** (SPEC.md 20.1.1, image + bss + the parts
runtime against `APP_MAX_SIZE` 65,024): the image is 77 bytes smaller, so
the headroom brsize left at 82 bytes (69 at this base, image 50,583) is
**146** at the tip. That is the second measure the brief names, and for the
Browser the one with an edge.

No package has a `PKG_MEGA` arm here; kern_mega's builds are the same bytes
as the shipped ones. Kernels are not reached.

## TAKEN

* **Browser main image** (`4410c3a66`), -77 image, -48 packed:
  `br_s_nomem` is the parts runtime's `op_s_mem` (`os88partsbody.inc`,
  assembled because `OP_HAS_READ`: the same 18 bytes); nine short strings
  are the TAILS of longer ones, written as the longer string's last `db`
  so an edit to either cannot drift silently - `Reload` (`br_sh6`), `Browser`
  (the title suffix), `html` (`text/html`), `name` (a Download Manager
  refusal), `file`, `image`, `middle` (`absmiddle`), `submit` (`br_sh2`),
  `color` (`bgcolor`). Every user is a label; none of them is in a table
  walked by position. Two `cmp reg, 0` became `test reg, reg` (one of them in
  the source-window scan loop, `test` is a cycle faster there).
* **Browser part 1** (`27d3df4d3`), -4 image, file -16 (the part's lz4
  stream +5; the paragraph layout gives back 16): `bri_isdep`'s `clc` is
  `test`'s own; `bri_dput` keeps the byte in DI across the `MUL` and stores
  at `[es:di+1280]`.
* **FTPD**, -16 image, -11 packed: `fd_xferpath` had no caller; `fd_do_list`'s
  two stage-fill tails are one, and its fit test is `cmp di, imm`. The shift
  is EVEN past both (rdiff: 0 routines at an odd shift), so every hot routine
  the set-B parity pad protects keeps its parity.
* **WireChat**, -45 image, -31 packed: seven string folds (`Rooms`,
  `Friends` the legend's tails, ` in #` the mention's, the config keys
  `nick`/`friend` the tails of a status word and a help line, `ONLINE` once,
  `Chat` the header name's tail at `wc_ttl + 4`), and one `cmp bx, 0`. The
  eighth fold was measured out, below.
* **The Wire**, -11 image, 0 packed: the default host `os8088.com` is the
  floppy refusal's tail.
* **WEAVE**, -2 image, -32 packed: `wui.inc`'s two `call`/`ret` pairs are
  jumps; `wfx.inc` and `wcanvas.asm` one `test` each (`WEAVE.WSM` -2).

No hot path is slower: every change is cold code, or (`test` for `cmp`) a
cycle faster. No `int 13h` is added anywhere.

## REFUSED (measured: each packs LARGER)

* **Tail calls in the Browser and WireChat** (20 and 4 `call X / ret` pairs
  -> `jmp X`): Browser -20 image but **+82 packed**, WireChat -4 image but
  **+11 packed**. The near-call filter (SPEC.md 20.13.9) turns a CALL's
  target into an absolute that repeats and packs; a JMP's does not. WEAVE's
  image is packed without the filter, and there the same change pays.
* **`br_im_r_icdrop`** (part 1's vector to `br_icdrop`, which part 1 never
  calls: -8 image): **+32 packed**. Part 1 imports ~75 main-image addresses
  (`brimage_part_symbols.inc`), so any main-image change before them
  reshuffles part 1's lz4 stream by tens of bytes. **Every Browser main-image
  item must be judged on the FILE**; small ones are a lottery.
* **`br_mapquery`'s compare as an immediate** (-1 image): +16 packed, same
  reason.
* **WireChat `wc_s_brand equ wc_ttl`** (the header name, -9 image): a full
  2^8 subset search over the eight folds - the other seven together are the
  smallest file (16,464); with this one as well 16,466, all eight 16,520.
* **The Wire `wr_ttl equ 16`, and ` program` as the memory refusal's tail**
  (-9, -9 image): +2 and +6 packed alone, +7 to +40 in combinations.
* **Telnet**: no item found; its largest single object is the shared CP437
  face (`con_glyf`, 2,048 bytes, `os88cp437.inc` - p-sdk's).

## DEFERRED

1. **Browser `br_tag`'s compare chain** (eleven `cmp al, TA_x / jne / call /
   ret` cases) as a (tag, near address) table: ~-40 image. Runs once per tag
   while parsing; needs a count against the parse (H3/H4) before taking.
2. **~170 single-caller routines in the Browser** (a call-graph scan:
   `br_base`, `br_frameset`, `br_tag`'s cases, the `br_t*` table layout
   family...): ~-4 image each written in at the call. Packed result
   unpredictable per item (above); do them as a batch and judge the file.
3. **A 35-byte routine twice**: `br_imgput.emit` (main) and
   `bri_urecord.write` (part 1) are the same bytes; part 1 could far-call
   the main one through `br_im_rtab` (+8 there): ~-25 image.
4. `bri_dpix`/`bri_convdepth` share the depth copy's address arithmetic
   (`(bord + row) * stride + bord + x + 1280`): a shared helper ~-10 in part 1.
5. Telnet `tz_end` marks the screen twice on the no-post arm (set B's
   finding, still open): one call is the order-sensitive half of a
   worker/UI hand-off (`tz_pan` cleared between), so not taken without a
   row: -3.
6. Zero-filled tables in the middle of part 1 (`bri_rowbuf` and its
   neighbours, ~0x86xx-0x88xx) and of `brcolor.bin` (~0x3dxx): moved to the
   part's end, `zfill_cut` would drop them from the file: a few packed bytes
   each, and the unpacked file bytes.

## WANTS THE OWNER

1. **The Browser's eight parts packed LZB instead of LZ4**
   (`--part-compress lzb` on its rule; the part table's format byte already
   says which, `OSAPI_DECOMP` takes both - SPEC.md 96.44.18 is the
   precedent): **114,161 -> 103,869, -10,292 bytes, -20 clusters on
   `apps.img`** (which has 3 free), -10 on `network360.img`. Per part, LZ4 ->
   LZB: 0 downloads/cold UI 10,627 -> 9,154; 1 pictures 17,992 -> 15,734; 2
   PNG 9,486 -> 8,203; 3 JPEG 13,998 -> 12,222; 4 extra 10,100 -> 8,653; 5
   simple 8,629 -> 7,469; 6 XBM 609 -> 583; 7 colour 6,897 -> 6,045. The
   price is SPEC.md 20.13.5's trade (~64 cycles an output byte against ~191 on
   the 5150): part 1's 35,075 bytes cost ~+0.9 s at the session's first
   picture, all eight ~+3.4 s if every one is fetched. SPEC.md 20.12's
   DrMarco record declined the same trade for its parts ("the owner's, and
   not taken"). A per-part choice (LZB for the rare parts 0, 3, 4, 5, 7
   alone: ~-6,800) needs `os88pkg.py` to take a format per part (p-sdk's).
2. **FTPD packed LZB** (into `LZBPKGS`): 11,574 -> 9,991, **-1,583**, 12 ->
   10 1KB clusters (it passes `lzbclust`'s test); ~+0.4 s a launch.
3. **WEAVE and LOOM packed LZB, image and parts**: 40,575 -> 34,411
   (**-6,164**) and 49,468 -> 41,766 (**-7,702**); on-demand disks only;
   ~+1.5 s a launch each.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

* `apps/os88partsbody.inc` (p-sdk): the Browser now names `op_s_mem` for its
  own "Not enough memory" (`br_s_nomem equ op_s_mem`). A rewording of
  `op_s_mem`, or `OP_HAS_READ` turned off, moves the Browser's string with it
  (the second fails the build, which is the intent).
* `apps/os88cp437.inc` / `os88con.inc` (p-sdk): Telnet's 2,048-byte
  `con_glyf` is most of what is left there; set B's "box rows by arithmetic"
  item (~120 packed a carrier) still stands.
* `tools/os88pkg.py` (p-sdk): a per-part `--part-compress` would let WANTS THE
  OWNER 1 be taken in halves.

## ROWS TO RUN (named, not run)

* Browser: `brtest`, `brfetch`, `brnav`, `brlink`, `brclick`, `brtoolbar`
  (Reload), `br14`, `brmap` (ismap), `brcolor` (`color`/`bgcolor`),
  `brimages`, `brgif`, `brgifcga`, `brgifreload`, `brgifems`, `brgifdisk`,
  `brmegaimg`, `brtabimg`, `brpx`, `browserdepth` (the depth arm's
  `bri_dput`/`bri_isdep`), `brdownload`, `brdownload-failexit` /
  `-failclose` / `-cancel` (the folded refusals), `brautosave`,
  `brbookmarks` (fast tier: passed), `pkgmove-browser`.
* FTPD: `ftpd`, `ftpdflick`, `ftpdpix`, `ftpdfocus` (and `mega-ftpdfocus`,
  `tests/megaport.txt`) - LIST of a directory bigger than one stage.
* WireChat: `wirechat`, `wcclaim`, `wcdraw`, `wcdrawcga`, `wcdrawvga`,
  `wcdrawwired` (menus Chat/Rooms/Friends, the F-key legend, ONLINE).
* The Wire: `thewire`, `thewirexms`.
* WEAVE: `weavesmoke`, `weavecanvas`, `weavegrid`, `weaveone`, `weavegame`.
* Telnet: none (unchanged).

## DEFECTS FOUND

None new. (Telnet `tz_end`'s double mark is set B's, still open: DEFERRED 5.)
