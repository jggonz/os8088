# msp3 agent "pmfd" - the native floppy

This is kern_mega size pass 3. The brief is
`docs/plans/completed/msp3/BRIEF.md`.

- **Range:** `kernel/mega.inc` lines 7161-9198 at the base `33356f648`. That is the native floppy: `mega_fdisr`, `mega_fd13`, `mega_fdjudge`, `mega_fdgo`, `mega_fdseek`, `mega_fdirq`, both copies of `MEGA_FDIO`, `mega_selbase`, and the floppy state in `.text`.
- **Branch:** `msp3-pmfd`.

Figures are ASSEMBLED bytes:

- the map of `make -j1 mega`, read with `/tmp/msp3/secs.py` and `tools/kernsize.py --build build/megak --json`;
- per routine, `tools/os88rdiff.py kernel 33356f648 . -D KERN_MEGA`.

The whole of `mega.inc` is inside `%ifdef KERN_MEGA`, so kern_big, kern_emu and kern_small cannot move. They were not rebuilt for that reason. `make -j1` rebuilt kern_big's tree, and every one of its sections reads as `/tmp/msp3/base-secs.txt` does.

## BASE AND TIP

The brief's base `.text` is 45,219. I could not reproduce that figure. Assembling `33356f648`'s tree against this tree's generated `build/megak/` includes gives `.text` **45,231**. `os88rdiff` also gives 45,231, and so does the map below. The 12 bytes are in the generated includes, not in `mega.inc`. The deltas below are like for like.

| | base `33356f648` | tip | delta |
|---|---:|---:|---:|
| kern_mega `.text` | 45,231 | 45,195 | **-36** |
| kern_mega `.bss` | 5,217 | 5,217 | 0 |
| kern_mega `.cold` / `.lowbss` / `.vgabuf` | 52,576 / 5,602 / 336 | same | 0 |
| kern_mega `.mega` | 24,848 | 24,528 | **-320** (-310 mine; -10 is NASM re-relaxing two `fsx.inc` jumps that cross the shrunk range, see CROSS-FILE) |
| kern_mega `.mega` scratch | 1,510 | 1,510 | 0 |
| **kern_mega resident** (`secs.py`) | 133,810 | 133,454 | **-356** |
| kern_mega modules (every `.mod*` and its bss) | | | 0: no module image moved |
| kern_mega footprint after the switch (`mres`) / `KERN_SIZE` | 61,952 / - | 61,952 | 0 (no rung crossed; the rung is not the point) |
| `tests/megaseg.txt` overhead | 3,692 (brief) | 3,668 | -24: the gate prints it, and the file is not edited |
| kern_big / kern_emu / kern_small | | | 0, untouched |

## TAKEN

Everything is in `kernel/mega.inc`, in commit `d042a5eb5`.

| item | section | bytes | hot? |
|---|---|---:|---|
| **`[mega_fdstep]` stores only under `MEGA_E9`.** Eleven `mov byte [mega_fdstep], n` became `MEGA_FDSTEP n`, a macro that is empty unless `MEGA_E9` is defined. The byte has only three readers: the E9 fallback line, MEGADIAG=1's strip, and MEGADIAG=1's toast. With the stores gone, the byte itself is E9-only. The recalibrate's `mov [mega_fdres], ax` is also E9-only now; ST0 is read again by `.res` before anything ships it. | `.mega` -55, `.text` -1 | **faster**: 7 stores fewer per transfer (about 21 clocks) |
| **The command phase as two runs.** The bytes for READ/WRITE DATA (HD US, C, H, R and N=2) are now contiguous: `mega_fdhu mega_fdc mega_fdh mega_fds`, then `db 2`. `mega_fd13` stores them as two words, and `mega_fdgo` sends them with `lodsb / call mm_fdout / loop`. EOT, GPL and DTL are a second run straight out of `dsk_dpt+4`. `mega_fdseek` sends HD US from `[mega_fdhu]`. Pass 2 refused this because of the `.text` constant and the parity. Here N is the byte that `mega_fdstep` gave back. | `.mega` about -45 | per byte: lodsb (5) + loop (8) against `mov al, [m]` (5); see the cycle count below |
| **One write flag, `[mega_fdwr]`.** It is FFh for a write and 0 for a read, set by `shr dh,1 / dec dh / jnz .no / sbb dh,dh` on the function byte (02h/03h, and nothing else, passes). It replaces `[mega_fdop]` and three `cmp [mega_fdop], 3 / jne / mov` ladders. The DMA mode becomes `and al,4 / add al,46h` (46h/4Ah). The opcode becomes `and al,23h / xor al,0E6h` (E6h/C5h). 40:3F's write bit becomes `and al,80h`. `[mega_fdop]` remains only as MEGADIAG=1's NMI readout. | `.mega` about -25, `.text` 0 | faster: no taken branch |
| **The DMA count is computed at the point of use** (`FFh`, then `2N-1`), so `[mega_fdcnt]` and its store are gone | `.mega` -2, `.text` -2 | about +2 clocks per transfer |
| **`[mega_fdcmos]` is gone.** The drive's CMOS type is read with `out 70h / in 71h` on each 9-sector call. Those are the only calls that ask; 15-spt and 18-spt calls do not. The value cannot change under a running kernel, NMI stays as `mega_enter` left it (index 10h, bit 7 clear), and IF = 0. | `.mega` -8, `.text` -1 | 2 I/O cycles per 9-sector transfer (about 2 us on an ISA bus); the base's cached path was `mov / cmp / jne`, about 15 clocks |
| **`mega_fdtype`, `mega_fdtk` and `mega_fdms_wait` are inlined at their only callers.** This is pass 1's and pass 2's DEFERRED item. Changes made along the way: <br>- The spin-up wait keeps a deadline in SI and tests `cmp [ticks], si / jns`. That is the same wait for any count under 574 ticks; the largest is 255 eighths, about 117 ticks. <br>- The settle wait counts in DX and CX, which its caller has no use for, with no push or pop. | `.mega` -89 (32+19+38 gone; the inlined bodies are smaller) | spin-up and settle: waits, not hot |
| **`mega_fdgo` addresses the BDA through BP = 40h.** `mega_fd13` sets BP = 40h, and the drive goes in DI. So 40:3E/3F/40/8B/94+drive become `[es:bp-2]`, `[es:bp-1]`, `[es:bp+0]`, `[es:bp+4Bh]` and `[es:bp+di+54h]`, each with a disp8. The drive's 3E/3F bit stays in BH, and the CCR byte (the change line) stays in CH. `[mega_fddir]` is no longer read; see CROSS-FILE. | in `mega_fdgo` 532 -> 393, all rows | faster: shorter encodings, fewer memory operands |
| **`mega_fdgo` has one failure exit,** `..@mega_fdfall` in the middle of the routine (it marks 40:94+drive unknown, then `stc / ret`). `mega_fdlj` is `mov sp, [mega_fdsp] / jmp ..@mega_fdfall`. `mega_fdseek` comes after the macro, so every jump to them is short; this removed 8 synthesised 5-byte `jcc` forms. `mega_fd13` has a `.no: stc / ret` in the middle for the same reason. | in the rows above | - |
| **`mm_fdcmd`** (5 bytes, new) clears 3E's IRQ bit and falls into `mm_fdout`. It serves the three commands that end in an IRQ: RECALIBRATE, SEEK and READ/WRITE. | net about -6 | - |
| **The byte level (`MEGA_FDIO`, both copies).** <br>- `fdout` and `fdin` poll with `loopne` and keep no DX. <br>- Only the `.mega` copy keeps CX, because `mega_fdgo` counts in CX and `mega_r286` has no use for it. <br>- `.text`'s `fdin` time-out reuses the CF its compare left. | `.mega` -5, `.text` -12 | **faster**: per byte out, 43 clocks against 52 (286, ready on the first poll); per byte in, 37 against 46; per poll, 19 against 22 |
| **`fdrprobe`, both copies.** <br>- It keeps no registers. Neither caller reads them or CF: `mega_fd13` reloads everything after it, and `mega_r286` arrives from a CPU reset. <br>- The busy test stays only in `.text`'s copy, which is the one an IRQ reflected out of our own transfer can reach. `mega_fd13` now calls the `.mega` copy before it sets the flag, so that test was always false there (pass 2's DEFECT, made live by the coordinator). <br>- After MSR = 80h it writes SENSE straight to the data port, because that read is `fdout`'s own test. <br>- 3E and 3F are cleared with one `and word [3E], F070h` (IF = 0). <br>- `CL` (the `mega_fdrst` index) is read only under MEGA_DIAG, and the `mov cl, 1` in `mega_fd13` is now gated the same way. | `.mega` -28, `.text` -20 | once per transfer, and once per 286 reset: faster |
| **`mega_fd13`'s smaller pieces:** <br>- The gate is one `cmp word [mega_fdx], 1`, because `[mega_fdoff]` follows `[mega_fdx]`. Both bytes are only ever 0 or 1: `disk.inc`, `megados.inc` and `megacurdisk`'s poke write nothing else. <br>- `adc dl, 0 / jc` replaces `adc dx, 0 / or dh, dh / jnz`, since `mega_selbase` returns DH = 0. <br>- ES comes from `push MEGA_BDA / pop es`. <br>- The flag is set with `inc` / `dec` rather than a `mov` of 1. <br>- `[mega_fdfail]` is cleared from CL, which is 0 because `mega_fdgo`'s result loop ends with CX = 0. <br>- The E9 drive byte `[mega_fdd]` is E9-only. | `.mega` -22 (274 -> 252), `.text` -2 | per call: fewer instructions |
| **`mega_fdjudge`** counts fallbacks in `[mega_fdfail]`'s top three bits, 20h each. The eighth carries out, and `inc [mega_fdoff]` switches the path off. Its `push ax` is E9-only, because only the E9 and DIAG lines use AL. | `.mega` -9 | a fallback only |
| **Two more small items:** <br>- `mega_fdisr` loads DS with `push MEGA_BDA / pop ds` (-2). <br>- `mega_selbase` tests the null selector with `cmp ax, 1 / jb` and shares its `ret`, dropping its `.no: stc / ret` (-1). | `.mega` -3 | the ISR: the same |
| `tests/megafdnat.py`: its print decodes the 20h encoding as `(fail >> 5) + 8 * off`. Its test (`[mega_fdoff]` 0 and `[mega_fdfail]` 0) is unchanged and still means "no fallback". The `--break` patch (12 bytes at `mm_fdout`, which is 30 now) still fits and still breaks it. | - | - |

**The transfer path's cycles.** These are 286 clocks from the instruction tables, PREDICTED and not measured. They cover the common call: motor on, head placed, no seek.

- **Gains:**
  - SPECIFY and the command, 12 bytes out: -108.
  - The results, 7 bytes in: -63.
  - 7 step stores: -21.
  - Smaller items: about -10. They are the gate, the function test, the ladders, and the `[es:bp]` forms.
- **Costs:**
  - The two runs' `loop`s: about +64.
  - The DMA count: +2.
- **Net:** about **-136 clocks a transfer, faster**.
- **The CMOS read:** a 9-sector disk also pays 2 CMOS I/O cycles, about 2 us, against about 17 us saved at 8 MHz.
- No `int 13h` and no reflected interrupt was added. The 765 is polled exactly as often as before, because `loopne` runs the same 65,536 polls as `je / loop`.

**Parity.**

- **`.text`:** it moves by **-36** from `mega_xdesc` on. `mega_lincopy`, `wm_pkgcall`, `ui_task` and the rest are at an EVEN shift. For that, `fdrprobe`'s direct SENSE write took the 36th byte, and `toast_owner_gone`'s pad stays.
- **`.mega`:** it moves by **-310** from `mega_xminit` to `fsx_rlist`, which takes in every `mx_*` copy, and by -320 from `rms_lo` on. Both shifts are even. The spin-up's `cmp [ticks], si` took the 310th byte.
- **At an ODD shift now:**
  - `mega_fdgo` (-33);
  - `mm_fdin` (-181), `mm_fdsense` and `mm_fdrprobe` (-183);
  - `mega_fdlj` and `mega_fdirq` (-371): an I/O-bound poll, and a spin on a BDA bit;
  - `mega_selbase` (-309);
  - 25 routines of `fsx.inc`'s real-mode bracket, `fsx_rsvcf` .. `fsx_rupf` (-313).
- `mm_fdout` (-178) is even. `mm_fdout` and `mm_fdin` cannot both be even: the two of them are 59 bytes against the base's 64.
- None of these is on the brief's hot list.

**Equivalence, by reading.**

- **The failure exits.** Every exit of `mega_fdgo` that the base took through `.fall` now reaches `..@mega_fdfall`, with the same 40:94 write and CF = 1. `mega_fdlj` still restores SP first.
- **The command, DMA and opcode bytes** are the same values in the same order to the same ports. The E6h/C5h and 46h/4Ah forms were checked for both values of `[mega_fdwr]`.
- **The BDA bytes** are the same addresses, now reached through BP = 40h. `mega_fd13` keeps BP across the call by pushing it, and `[ss:bp+…]` frame reads come after the pop.
- **DF = 0** holds on entry. SPEC.md 1 puts it on every kernel routine, and `mega_fd13` is only `dsk_xfer`'s `int 13h`. So `lodsb` is safe.
- **The 286 reset path.** `mega_r286` runs `.text`'s `mega_fdrprobe` in real mode with every register undefined. The probe now reads none of them, except CL under MEGADIAG, which `mega_r286` still sets. It writes the same 3E/3F bits with one word AND, and it issues the same SENSE bytes. The 86Box check is `megafdnat` on `vm/286-mega`: green, and red with `--break`.

**Gates.** `tools/stkbalance.py` reports 93 at the base and 93 at the tip, with identical findings and none in `mega.inc`. Exemptions are one fewer, because `mega_fdirq`'s `STKBALANCE-OK` went with its `push bx`. MEGADIAG=1, MEGATRAP=1, MEGAFDMASK=1, and MEGADIAG plus MEGAFDMASK all assemble.

## REFUSED

- **Dropping the `jc`s in `fdsense` (`.text` copy).** Their failure path would then send SENSE's reads into a 765 that refused the command. The real-mode time-out timing would change. That is behaviour, for 3 bytes.
- **`[dsk_dpt+3]` as N.** The table's N is the BIOS's own and is 2 on every disk here, but N=2 is a fact of the 512-byte transfer, so the constant stays.
- **Overlaying `mega_fdres`'s C H R N with `mega_fdlin`.** The 8237 address is dead once the command is out. But MEGADIAG=1's NMI readout copies `[mega_fdlin]` while `[mega_fdbusy]` is set, so the overlay would show a result byte in its place. It would save 3 `.text` bytes in the shipped build, would need a DIAG arm, and would break `.text`'s parity.
- **Removing `[mega_fddir]` from `.bss`.** It is unread now, but its declaration is in pmclaim's range (CROSS-FILE).

## DEFERRED

- **MEGADIAG=1's floppy strip, capture stubs and `mega_fdhex`** (about 2.9KB of knob-only code). These still cost the shipped kernel nothing.
- **`mega_fdgo`'s `pushf` / `popf` around the motor-on test.** This was pass 2's item, and still no smaller form has been found.

## WANTS THE OWNER

- None as a behaviour change. One thing to note: per-call CMOS reads replace the session cache for 9-sector media. The value is the same, at 2 I/O cycles per call; veto it and it is 9 bytes back.

## WANTS AN ABI BREAK

- None from this range.

## CROSS-FILE

- **pmclaim** (`mega.inc`'s `.bss`, about line 16230): `mega_fddir resb 1` is no longer read or written. Deleting it saves -1 `.bss`. Doing so moves every later `.bss` byte by one, so whoever deletes it should weigh the parity of the result after the merge.
- **pmsvc** (`mega_r286`): the `mov cl, 0` before `call mega_fdrprobe` is only read under MEGA_DIAG now. Gate it to save -2 `.text`. The probe no longer preserves any register, and `mega_r286` relies on none.
- **shvid** (`fsx.inc`): NASM re-relaxed `fsx_rlist` (194 -> 191) and `fsx_rupf` (187 -> 180) because their jumps cross the shrunk floppy code. That is -10 `.mega` that belongs to nobody's edit, and it moves with every other agent's `.mega` delta. 25 routines from `fsx_rsvcf` to `fsx_rupf` are at an odd shift here.
- **docs:** `docs/plans/KERN-MEGA-PLAN.md` 14.125 still names `mega_fdtk` and `mega_fdms_wait` as the waits. The waits now live in `mega_fdgo`, and the `k` / `q` strip is unchanged. Earlier passes' plan text stays as written.

## ROWS TO RUN (named, not run)

- **`megafdnat`** (86Box, `vm/286-mega`): the whole native path with the 286 reset path, `mega_r286`'s changed `.text` probe included. It must be green, and **red with `--break`** (8 fallbacks, the path off). Its print now decodes the 20h encoding. It also covers a native WRITE (the Paste onto A:).
- **`megacurdisk`**: the path off (`[mega_fdoff]` 1, the `cmp word` gate).
- **`megaxmove`**, **`mega-uilayer`**, **`megahuge`**, **`megavidbig`**: every Bochs boot of `mega.img` reads through `mega_fd13` and `mega_fdgo`.
- **`megaflt`** and **`megatree`** (host).
- **The `box-*` floppy rows on kern_mega.** A 360KB disk in a 1.2MB drive (`286-525`) is the only case that takes the CMOS 300 kbps double-step branch.
- **A write-protected disk:** nothing here forces ST1 NW, so this one is still for a field machine.

Host checks run:

- `make -j1 mega`;
- `make -j1`: the fast tier, with `hotpar`;
- `tools/stkbalance.py`;
- `os88ovlchk`, which runs in `make`;
- the four knob assemblies above;
- `checkdocs`.

## DEFECTS FOUND

- None in the shipped behaviour.
- During the work, a draft `mm_fdin` popped CX between `inc dx` and its `jne`, and so lost ZF. It was caught by reading before any build.
