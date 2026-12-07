# msp3 agent "pmsvc" - the reflection, the #GP fixups, the package call and the huge claims

kern_mega size pass 3 (`docs/plans/completed/msp3/BRIEF.md`). Range:
`kernel/mega.inc` lines 3063-7160 at the base `33356f648`. That covers the
reflection (`mega_svc*`, `mega_rfclk`, `mega_svc_lo`), the package call's
kern_mega halves (`mega_pcin_n`/`mega_pcout_n`), the `#GP` fixups
(`mega_gpfix`, `mega_gpw`, `mega_strfix`, `mega_strcal*`, `mega_db`), the API
cell stubs, `mega_s2segc`, `mega_gdtaim`/`mega_hzmap`, `mega_rmaskf`/`mega_vrm`/
`mega_vback`, `mega_hibnc` and the huge-claim code (`mega_huge*`, `mega_hg*`,
`mega_xmrunf`). Branch `msp3-pmsvc`.

The brief also names `mega_k09`, `mega_i16` and the fault reporter, but they
sit at base lines 1659-2236 and 2448+, which is pmsw's range. They are
untouched here; what was seen in them is under CROSS-FILE.

Figures are ASSEMBLED bytes at ONE build number:
`tools/os88rdiff.py kernel 33356f648 . -D KERN_BIG -D KERN_MEGA -D KERN_KNOB
--build build/megak`. The coordinator's `/tmp/msp3/base-mega.json` reads
`.text` 45,219, but rdiff's base is 45,231. The difference is the build number
(the JSON came from a different commit count), not this diff.

## BASE AND TIP

Base `33356f648`. The code commit is `c6cd557d2`; this note is the commit
after it.

| | base | tip | delta |
|---|---:|---:|---:|
| kern_mega `.text` (conventional, for ever) | 45,231 | 45,225 | **-6** |
| kern_mega `.cold` (above 1MB after the switch) | 52,576 | 52,424 | **-152** |
| kern_mega `.mega` (above 1MB) | 24,848 | 24,560 | **-288** |
| kern_mega `.bss` / `.lowbss` / `.vgabuf` / `.boot2` / `.ovl` | | | 0 |
| **kern_mega total** | | | **-446** |
| kern_mega `KERN_SIZE` at boot | 141,312 | 140,800 | -512 (one boot-time rung) |
| kern_mega `mres` (footprint after the switch) | 61,952 | 61,952 | 0 |
| kern_big | | | every `kernsize --json` field **identical** to `/tmp/msp3/base-big.json` |
| kern_small / kern_emu | | | `mega.inc` is inside `%ifdef KERN_MEGA`: not assembled |
| modules / drivers | | | no module or driver source touched |

## TAKEN

Clock counts are 286 clocks, protected mode.

- **143 redundant SS prefixes** off `[ss:bp+...]` (`36h`), throughout the
  range. BP-based addressing defaults to SS already. 1 byte each, 0 clocks;
  each just leaves one byte less to fetch. Two prefixes were deliberately
  KEPT as parity bytes (see Parity below).
- **`mega_pcin_n`** (82 -> 61 bytes). It now pushes the frame's own words
  (lock, SI) instead of five placeholders it then overwrote, and keeps the
  catch with `add bp,10` / `mov [pcj],bp` instead of `add word [mem],10`.
  The frame comes out word for word as before. About 105 -> 90 clocks a
  package call.
- **`mega_pcout_n`** (65 -> 39 bytes).
  - No `pushf`/`popf`: no instruction in it writes FLAGS.
  - It moves three words instead of five, because BP's slot is the one
    `pop bp` reads.
  - About 84 -> 60 clocks a package return.
- **`mega_svc`**, -24 bytes net and faster:
  - The lent-stack arm (`mega_svc_lend`) is inlined, which saves a call and a
    ret on that path.
  - Two `push es`/`pop es` pairs are gone (the BDA tick read and the `rsseg`
    test). `mega_svc_lo` reloads ES on both ways down, so they guarded
    nothing. That is up to -46 clocks a reflection; each pair is about 23.
- **`mega_svc_back`** -5 and **`mega_rfclk`** -2. rfclk loses its push/pop
  es; every caller loads its own ES after it (`mega_rseg`, `mega_fdjudge`,
  `m33go`, `sch_rhook` were checked). About -23 clocks a reflection.
- **`mega_vrm`** (-8): `.live` swaps with `xchg`, about 26 -> 18 clocks.
- **`mega_s2segc`** (-9): the GDT and LDT arms share one `push es`/`push bx`
  path, and the LDT arm loses a taken jmp.
- **`mega_gdtaim`** (-3) writes the descriptor with four `stosw`. About
  +20 clocks an aim, which is not on a per-call path.
- **`mega_hzmap`** (-1): the `.lin` shift is done as `shr dx,1`/`rcr ax,1`.
- **`mega_gpfix`** (602 -> 506 bytes):
  - The refusals now go through `jmp mega_report` stubs within short reach,
    instead of NASM's synthesized `jNcc +3 / jmp` pairs (5 bytes each).
  - The `.pairq`/`.stale` arms are laid out under the entry, so its test is
    a short `jz .gp1`.
  - The opcode ladder tests 9A/EA/CB/CA, then falls into `.ff` for FF.
  - `.stale` loads ES by `push imm`/`pop es` (a cold path).
  - The `mega_gpop` `.text` byte is replaced by BH.
- **`mega_gpw`** (526 -> 442 bytes):
  - DI carries the CS-prefix index+1, so `mega_tcs` is no longer reset twice.
  - The prefix test is one `and E7h`/`cmp 26h` for 26/2E/36/3E.
  - `.rep`/`.rep3` stubs; A2/A3 are tested inside the group ladder.
  - The modrm and test arms work in CL/AH instead of push/pop bx.
- **`mega_strfix`** (175 -> 146 bytes): the same prefix mask; AH replaces
  the `mega_sdtmp` `.text` byte; the redundant `mov ch,0` is gone.
  **`mega_strcal_gp`** sits next to `mega_gpw` so gpw's branch to it stays
  short.
- **`mega_db`** (-9) shares `mega_null0.no`.
- **Huge claims** (all cold claim and regrow paths):
  - `mega_hugebf` 329 -> 300: refusals laid out within short reach, the
    success path jumps straight to `mega_hugef.o`, and `[bp+8]` replaces
    `[ss:di+8]`.
  - `mega_hugergf` 181 -> 167: the epilogue sits after the first exit, and
    `.bcno` merges with `.bcok` (CF is the jc's or the jnc's).
  - `mega_xmrunf` 196 -> 181: the failure tail is laid out at the top,
    shared with `.full`'s `jmp .one`.
  - `mega_hugecrgf` 145 -> 142: `pop di / push di` replaces
    `mov di,sp / mov di,[ss:di]`.
  - `mega_hgfill` 67 -> 57: a `stosw` loop.
  - `mega_hgfill16` is gone, and `mega_hgfillx` sits beside its targets.
  - `mega_hgcntx` sits ahead of `mega_hgcnt`, and xmrunf enters
    `mega_hgcntx.c32`.
  - `mega_hgchk`/`mega_hugek` exit with `pop cx` instead of `add sp`.
  - ES is loaded with `push imm`/`pop es` in hugef, hugebf, hugec and
    xmrunf.
- **`mega_hibnc`** (-14): the prefixes, plus the int 13h error path's
  status store as `mov si,sp / mov [ss:si+17],ah` (popa restores SI).
  This is one byte, taken for parity.
- **`mega_csdata`** (-4) and **`mega_dsimg`** (0; prefix kept).

**Parity.** Every section's tail ends at an even shift: `.text` -6, `.cold`
-152 (from `mega_rung` on), `.mega` -284 for the native floppy and -288 for
`rms_lo`. Every unchanged hot routine keeps its base parity:
`mega_lincopy`, `wm_pkgcall`, `dsk_xfer`/`dsk_runcap`/`dsk_next_clus_x`,
`mega_rmaskf`, `mega_vback`, `mega_fd*`, `rms_lo..`. Three bytes buy that:

- the `ss:` kept in `mega_dsimg` and in `mega_rmaskf`, so both stay
  byte-identical;
- the hibnc error-path byte above;
- `mega_hugecrgf`'s `pop/push`, which closes `.cold`.

`mega_rfclk`'s entry is odd now, but its body is even: the byte that moved
it was its own `push es`. The rewritten routines' internal parity changed
with their bytes. Each of them now fetches fewer bytes and executes no more
instructions, except `mega_gdtaim` (above).

## REFUSED

- `mega_pcout_n` as a copy LOOP: smaller by a few bytes, but slower on every
  package return.
- `mega_svc`'s `.refl2` as a loop: -2 bytes, not cycle-neutral on the
  reflection.
- `mega_fkivt` with ES = LOW0: +5 bytes.
- `mega_r286`'s `jne mega_rland` / `jmp mega_svc_lo.rm`. Both targets are
  far, and the inverted form is the same 13 bytes.
- Turning a ladder into a table where the table plus its loop cost more than
  the jumps.

## DEFERRED

- `mega_svc`'s ES/DS conversion as a loop: bytes, but it touches the
  reflection's clock count and needs a measurement first.
- `mega_gpfix`'s entry `jz mega_gpw` stays a synthesized 5-byte pair.
  Making it short means laying gpfix's body out after its entry (a second
  global label for the body). That is possible, but not worth the label
  churn at 3 bytes.
- `mega_hgcnt`/`mega_hgcntx` tail sharing (a `.c` entry for all three
  shapes), about 4 bytes.
- `mega_hugef`'s flag selection (`.met`/`.n32`): 20 bytes; no form found
  smaller.
- `mega_frames_fix`, `mega_mods_fix` and `mega_strcal` are boot-once code
  and are bootonce's question (`.boot2`/overlay), not this range's.

## WANTS THE OWNER

None. Nothing user-visible changed.

## WANTS AN ABI BREAK

None.

## CROSS-FILE

- **pmsw** (`mega.inc` outside 3063-7160) has 39 `[ss:bp` sites left, and
  more elsewhere: `megados.inc` 13, `memory.inc` 2, `winmod.inc` 3, `fsx.inc`
  1, `mouse.inc` 1, `wm.inc` 1, `kernel.asm` 2. Each is a redundant prefix
  (1 byte) unless a site is a parity byte.

  pmsw also has synthesized `jNcc +3 / jmp` pairs (5 bytes each, 3 over a
  short jump to a local stub):
  - `mega_k09`: 19, its `.eoi`/`.shift`/`.toggle`/`.store` ladder;
  - `mega_fkill`: 16, its `.ret` ladder;
  - `mega_fault`: `je mega_gpfix` and `je mega_db`;
  - `mega_fown`: `jz mega_fown.no`.
- **pmmem**: `mega_codesel` loads ES by `mov bx,LOW_SEG / mov es,bx` (cold:
  `push imm`/`pop es` is 1 byte less).
- **shmem and every module owner**: on kern_mega `CSEG` is `%define CSEG
  ds:` (kernel.asm). That puts a REDUNDANT DS prefix on every non-BP
  `[CSEG x]`: about 377 sites in the kern_mega listing, mostly in the
  module images. A kern_mega definition of `CSEG` as empty, for the
  non-BP sites, is worth hundreds of bytes. It is shmem's macro.
- **fsx owner**: `fsx_rlist` relaxed by 3 bytes (an assembler-chosen short
  jump; its mega.inc target moved closer). That leaves `fsx_rsvcf..fsx_rupf`
  at an odd shift. They are bracket setup and teardown, not per-frame, so
  no pad was put in. The per-frame twins (`rms_lo..`) are at -288, even.
- **everyone**: the kern_mega listing still has about 380 synthesized
  `jNcc +3 / jmp` pairs outside this range. `awk '$3 ~ /^7[0-9A-F]03E9/'`
  over an rdiff `--keep` listing finds them.

## ROWS TO RUN

The reflection (`mega_svc*`, `mega_svc_lo`, `mega_rfclk`, `mega_vrm`/
`mega_vback`, `mega_s2segc`): **megarmb, megarmb286, megarmbext,
megarmbref, megahddtick, megapmmouse, megavidtier, megavidbig, megapiclose,
megasbgap, megasbhold**.

The package call (`mega_pcin_n`/`mega_pcout_n`) and `mega_dsimg`/
`mega_csdata`: **megapkg, megapaint, megasheet, megamod, megamodcache**.

The fixups (`mega_gpfix`, `mega_gpw`, `mega_strfix`, `mega_strcal*`,
`mega_db`): **megaflt, megatrap0, megaweavetrap, megapixel,
megapixelship, megainst, megahw, megahw86**.

The huge claims: **megahuge, megapxhuge, megapxhugez, megabrdg,
megabrdg86, megaaltrdg, megargw, megargw86, megaxmove, megahigh, megahma,
megarehome**.

The floppy bounce (`mega_hibnc`): **megafdnat, megahigh, megakbtrip**.

The fast tier's hotpar (kern_big is identical, so it is a formality).

On 86Box: the `286-mega` profile, and `vm/at286-picomem1` for
`mega_rmaskf`/the reflection with a PicoMEM's IRQs.

## DEFECTS FOUND

- **big-review megacore mc-1 (HIGH) is still OPEN at this base.** On the
  `SEG_LEND` lent stack, the reflection still reads `.lowbss` through SS:
  - `mega_s2segc` (now in this diff without the fix): `cmp byte
    [ss:mega_pm],0`;
  - `mega_p2d`: `[ss:si+MC_SEG]`;
  - `mega_hibnc`'s landing: `mov ax, ss` for `dsk_secbuf`.

  A size pass may not change behaviour, so it is reported, not fixed.
- None introduced. `tools/stkbalance.py kernel/mega.inc`: 0 unbalanced
  (same as the base).

## GATES RUN

- `nice make -j1 mega` passed.
- `nice make -j1` passed: the fast tier, 56 passed, 0 failed, 4 skipped.
- `tools/os88ovlchk.py` and `tools/checkdocs.py`: clean.
- The kern_mega knob arms assemble under `-w+error`: `MEGA_DIAG`,
  `MEGA_TRAPLOG`, `PIC_LOSE`, `MEGA_E9`, `MEGA_FDMASK`, and all four at once.
- No emulator row was run (the brief).
