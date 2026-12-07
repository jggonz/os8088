# vsp1 / p-sdk: the shared SDK and the packer

Branch `vsp1-p-sdk`, from `15e31dc81` (the brief). PACKAGES pass, disk
bytes first. The one item taken is the PACKER (`tools/os88lz.py`, called by
`tools/os88pkg.py` and `cz_wrap`). It reaches every packed file at once,
adds no guest bytes and leaves the kernel unchanged. The `OS88_PREFER_GROW`
shrink was built, measured LARGER packed, and refused.

## BASE AND TIP

Assembled and packed. Base: this tree's own repack at `15e31dc81`, the
same figures as `/home/user/vc-logs/vsp1/base-*.txt`. Tip: `fbf0c8b26`
plus this note.

* **Kernels: byte-identical.** The packer does not touch `kernel.sys`
  (`os88kz.py` keeps `tail=False`, the classic block). kern_big reads
  `text 39,946  bss 5,006  cold 37,396  vga 2,213`, KERN_SIZE 95,744, as at
  the base. kern_mega's `make mega` stops on `os88megaseg` at **3,394**, the
  base's figure. Everything before that check is built.
* **Packages (`pkgs.py build`)**: 49 of 73 packages are smaller and none
  grew. The packed total is **-973 bytes**, and no unpacked image changed.
  The largest drops: Browser -197, Sheet -149, WireArena -128, 1942 -53,
  Arcade -34, WIN16 -34, WireChat -32, TeXPad -28, Dot Delirium -26,
  WireBall -26, ArtfulType -25, PiXEL -21, XTMP3 -21, DrMarco -18,
  Scribe -18, Gorillas -17. The rest are -1 to -14 (Word -1, DOS -2,
  Note Pad -2).
* **kern_mega's package arm (`build/megak/apps`)**: -339 packed. Sheet
  -149, WIN16 -50, PiXEL -37, Arcade -34, XTMP3 -21, Video -17, Audio -9,
  Install -8, WaveRack -5, Wall Import -4, MIDIRack -3, Tracker -2.
* **Drivers and modules (packed file; no image changed)**: 29 files, -155
  bytes in all. HDDTOOL -23, ETHER -17, SOUND -6, and -5 each for CPWIDE,
  DISKOPS, DOCK, FORMAT, HIBER, KEYBOARD, STIKMENU, WALL, WIN95, SERIAL,
  VESA, SAVER, ZIP, HDD, HTTPFS, HTTPPAGE, THMPAL and USBMOUSE.
  CTRL.DRV is unchanged: m-ctrl's item ships it unpacked. LIGHTPEN.DRV
  312 -> 311: it now packs by one byte where it did not before, under
  `cz_wrap`'s existing rule.
* **Disks (`disks.py`)**: `debug-sound.img` and `debug-sound-120.img` each
  free one cluster. Every other image keeps its cluster count. The tight
  disks (`apps.img` 3 free, `apps120` 12, `setup-360` 10, `small360` 10,
  `os8088-360` 26) do not move, because no file crossed a cluster boundary
  on them. That is the honest size of a 0.07% encoder gain.
* **Build time**: the encoder's own CPU is the measure, because 17 agents
  share four cores and wall time means nothing. Over every input a `make`
  repack hands `compress()`, LZ4 took 237.7 s at the base and 236.9 s at
  the tip, and LZB took 69.1 s and 69.2 s. That is unchanged.

## TAKEN

1. **The packagers' LZ4 can end on a match (`lz4_compress(tight=True)`).**
   It is passed by `os88pkg.py` (image, part, `OP_ZFILL` streams) and by
   `cz_wrap` (`os88drv`, `os88mod`, `os88wall`, `os88setupcat`,
   `os88lz --wrap`).
   * **What changed.** MFLIMIT (12) and LASTLITS (5) are dropped. They are
     the reference decoder's wildcopy margins, and `kernel/lz.inc` never
     needed them: it copies with `rep movsb` and finds the end of the
     symbols at the tail's offset (SPEC.md 20.13.7). The DP now prices the
     end of a stream as the raw tail it really is, `rem` bytes with no
     closing literal token. So the symbols may end on a match and T may
     be 0.
   * **Result.** Over the 477 LZ4 inputs of a repack (filtered twins
     included), **-1,349 bytes, none longer**.
   * **Format.** It is unchanged. Both `lz.inc` arms check for the tail
     only at a token, which is where a stream cut after a match already
     ended.
   * **Equivalence.** I assembled `kernel/lz.inc` standalone, both
     `KHP_LZ` and plain (`/tmp/vsp1-psdk/h/lzh.asm`), and ran
     `lz_decomp_x` under unicorn on every captured input, compressed tight
     and with the new LZB. Each stream ran from a separate segment and in
     place (source at `image - file` above the base, as the loader places
     it): **2,324 decodes, 0 wrong, 0 refused**. The edge cases (T = 0, a
     match on the last byte, files of 1-12 bytes) are in that set.
   * **Not read under unicorn:** kern_mega's arm. Its end-of-stream test
     is the same shared `.seq` compare, and its `KERN_MEGA` code only moves
     segments, so I checked it by reading.
   * **Other callers.** Every other `lz4_compress` caller is untouched:
     the package-own generators (`os88vid`, `1942front`, `wbfront`,
     `gbaot`, `csworlds`, `os88pdfont`, `os88xmart`) and the boot blob.
     `t_lzfmt` now round-trips the tight form over its corpus and asserts
     a zero margin.
2. **LZB costs every nearer match (`Chains.find_all`).**
   * **What changed.** LZB's high offset byte is gamma-coded, so a nearer,
     shorter match can be the cheaper symbol. `find_all` makes the same
     chain walk as `find` but returns every match longer than all the
     nearer ones. Each is costed only at lengths the nearer ones cannot
     reach.
   * **Result.** Over the 90 LZB inputs, **-2,285 bytes, none longer**, at
     the same CPU.
   * **Unaffected.** `lzb_compress_machine`, the 8088's mirror that
     `tests/lzcomp.py` compares byte for byte, is a separate function and
     does not change.
3. **`readme.txt`.** The phrase "says when to switch off" now reads "says
   when you may switch off". The better packer took the manual to 8,086
   packed bytes, and `t_readme8088` pins it at 8,088. The fix is in the
   prose, as that row asks. `checkreadme` reports the widest line at 28,
   unchanged.

`readme.txt` was free; I note it here as TAKEN. SPEC.md 20.13 now has a
paragraph on both encoder facts.

## REFUSED

* **`OS88_PREFER_GROW` without `push si`/`pop si`** (-2 code bytes in each
  of its 6 users). OSAPI_VIDEO's outputs are AX, BX, CX and DX, so SI
  needs no saving. I built it and measured it with the new packer:
  * Note Pad +7, TeXPad +4, **Sheet +131**, PiXEL -32, Word +16, Scribe
    -2: a net **+124 packed**.
  * It also needs an ABI-lock fingerprint refresh (no bump).
  * The brief makes the packed size the judge, so it is not taken.
  * The rest of the macro is at its floor on an 8086. That is 57 bytes:
    the pushes/pops and pushf/popf are its contract, plus a 5-byte far
    call, two 8-byte clamps and two stores.
  * **Making it one shared routine does not help.** Each package uses it
    exactly once, so a routine inside the package costs a `call` and a
    `ret` more. A routine in the kernel is a new cell, which is an ABI
    change.
* **What made Scribe, Note Pad, TeXPad and Word each grow 47-77 bytes.**
  This is the macro (57 bytes) plus each package's own lines around it
  (p-office's files). The only shared-source code the VESA/MCGA work added
  to `apps/` is this macro. Its other additions are equates and comments
  (`FS_FPG`, `FSXM_VBE8`, `FSIF_WINDOW`, `OS88_VID_VESA` in `os88.h`).
  `os88ui.inc`, `os88gfx.inc`, `os88rgb.inc` and `os88img.inc` did not
  change between `33356f648` and the base.
* **Packing the loader image of Word, Scribe and SKIES** (image = file).
  It saves 120-122 bytes each. But the in-place layout needs 2,086-2,093
  bytes of the 2,048-byte region, so the loader would claim one more
  sector-rounded region at launch. That is the kernel's placement rule
  (SPEC.md 21 step 4), and the same rule refuses Timer (91 bytes), Bounce
  (69) and Hello (43). No cluster comes back: each file's sector count is
  unchanged except by chance at the parted packages' paragraph shift. Not
  pursued; listed again under WANTS THE OWNER.

## DEFERRED (the next pass's list)

1. **LZ4 match-finder depth.** Depth 8,192 against 512, on a third of the
   corpus, gave **-358 bytes** (about -1 KB extrapolated, 0.02%). It costs
   more encoder CPU, which I did not measure cleanly under this load. Worth
   it only with a cache.
2. **LZB tail-awareness in the DP.** A trailing literal costs 9 bits in
   the DP but 8 as raw tail. `_cut` already recovers most of that.
   Estimate: under 1 byte a stream.
3. **The Makefile's package rules do not depend on `tools/os88lz.py`.**
   Only on `os88pkg.py` (see DEFECTS). Adding it to `$(PKGZSTAMP)`'s
   inputs is one line. It forces a full repack whenever the encoder moves,
   which is correct.
4. **`os88sock.inc`, `net_call` as a shared verb-only helper.** About 3
   bytes a call in Browser, Telnet, FTPD and The Wire, but it is
   package-side work (p-net). Measure it packed first; this pass shows a
   repeated idiom often packs smaller than its removal.
5. **`apps/cc/` (crt0, os88thunk).** Every thunk is already gated per use
   (`CC_U_*`). I made no read deep enough to find a byte. HANDOFF-APPS-
   SHARED 4's C peephole items (A.1-A.4) are still the lever there:
   `tools/cc8086.py`, kilobytes per C package.
6. **`os88ui.inc` (85 includers).** I swept it only at the level of
   HANDOFF-APPS-SHARED 3.6's list. The About-card `dw 0`s, `bfind` over a
   generator, and the scroll bar's ~600 B are still open. **Price each one
   PACKED across all includers before building:** the PREFER_GROW result
   above is the warning, -12 image and +124 file.

## WANTS THE OWNER

* **Let a package loader whose packed image saves bytes claim one more
  512 B of region at launch.** That is Word, Scribe and SKIES (about 120 B
  of file each) and Timer, Bounce and Hello (43-91 B). It is a transient
  heap claim at launch, against disk bytes that do not cross a cluster
  today.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

* `apps/os88api.inc`'s OS88_PREFER_GROW header says "Costs 47 bytes", but
  the macro assembles to 57. SPEC.md 120.18 now says 57. Changing the
  comment means refreshing the ABI-lock fingerprint, so I left it for
  whoever next records the lock.
* p-office: the size growth of Note Pad, TeXPad, Sheet and Word follows
  any code change near the macro. Measure packed.

## ROWS TO RUN (named, not run)

* `lzfmt` (fast, ran green in `make`).
* `lzfmt-all` (soak: `os88lz --selfcheck` over every binary).
* `lzcomp` (the machine's LZB compressor against its mirror; unchanged,
  but it shares `_cut`).
* `lzfence`.
* `readme8088` (fast, green).
* `lzbclust` (LZB packages still save their cluster).
* `lzship`.
* `abicompat`.
* Any boot row that launches packages and loads modules and drivers off
  each geometry, since every packed file changed: `dispapps`, `appsmall`,
  `smallreq`, `movable`, `mega*` package launches (`tests/megaport.txt`).
* The CZ readers: whichever rows in `tests/suite.py` open a face, a
  wallpaper or Setup's catalog, or run `OS88CZ.COM`. Grep `cz`, `face`,
  `wall` and `setup`.

## DEFECTS FOUND

* **Package `.o88` rules do not depend on `tools/os88lz.py`.** An encoder
  change does not repack a single package until `os88pkg.py` is touched,
  so a tree can ship streams from two encoders. Only the kernel, the
  wallpapers, faces, `readme.txt` and a few test drivers list it. Not
  fixed: it touches the Makefile's ~200 package rules (or
  `$(PKGZSTAMP)`). See DEFERRED 3.
* `OS88_PREFER_GROW`'s byte count is misstated (see CROSS-FILE).
