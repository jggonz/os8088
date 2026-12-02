; =============================================================================
; boot/boot2.asm - STAGE 2, THE LOADER (SPEC.md 2.9)
;
; The 512-byte sector relocates itself, finds the data area and reads the
; first BOOT2_SECS sectors of KERNEL.SYS to a scratch segment. Those sectors
; are this file. Everything the sector could not afford is here: read_run's
; bounds, the 286 head-cross gate (18.93.2), 18.93.1's canary and its
; shorten-and-reload. (The int 1Eh table is stage 1's since SPEC.md 2.9.8,
; and only stage 1's: the idempotent second copy this file kept went with
; the big review's boot-7, 41 bytes of blob.)
;
; It is assembled INTO THE KERNEL, which buys it the kernel's own constants -
; the image's sector count falls out of MODC_START rather than being measured
; and injected - and costs it the one thing the sector had for free: A KERNEL
; IS ONE BINARY FOR THREE GEOMETRIES. So SPT and HEADS are RUNTIME values
; here, handed over by stage 1 out of the volume's own BPB, where the sector
; had them as immediates and could shift instead of divide.
;
; ENTRY, at offset 0 of `.boot2`:
;   CS = HEAP_SEG, IP = 0, SS:SP = stage 1's stack. We are read STRAIGHT to
;   the heap's floor (SPEC.md 2.9.5), so everything below runs at the bottom
;   of the claim heap and the top of conventional RAM is free from the first
;   claim onward.
;   DL = boot drive     DH = heads          CX = sectors per track
;   SI = the data area's LBA (KERNEL.SYS's first sector)
;   BP = the BIOS tick stage 1 read before it loaded anything (SPEC.md 15.4)
;   DI = SPEC.md 18.93.1's KSIG, or 0 for "no canary on this image"
;
; DI IS WHY THE SIGNATURE IS A REGISTER AND NOT A CONSTANT. KSIG is read out
; of the BUILT kernel, so a kernel that contained it would have to be
; assembled twice to reach a fixed point. Stage 1 is built after the kernel
; and already carries measured constants, so it carries this one too.
; =============================================================================

; --- BOOTSTOP=2 IS THE ONE WITHOUT THE SPLASH, and this is what says so ------
; The knob moved down here with the loader (SPEC.md 2.9.4) and this derivation
; did not come with it, so `2` compiled to exactly `1`: the splash still ran,
; and the halt left a screen the splash owned rather than a text screen with a
; mark on it. Both halves are the point of `2` - a fault INSIDE the splash
; cannot be reached, and a machine that goes round instead of halting leaves
; something legible behind.
%ifdef BOOT_STOP
 %if BOOT_STOP == 2
  %define BOOT_NOSPLASH        ; BOOTSTOP=2: the load, with NO splash call at
 %endif                        ; all - so a fault inside the splash cannot be
%endif                         ; reached and read_run is on its own

; --- what stage 2 needs of the world it is assembled into --------------------
B2_STACK    equ 0x7C00          ; stage 1's STACK_TOP, which is still ours
BS_CYLASK   equ 509             ; boot/boot.asm's: the Floppy page's Cylinder
                                ; byte in the boot sector, which stage 1's
                                ; relocated copy still holds at SS:7C00 here
%include "ksig.inc"             ; KSIG_OFF: SPEC.md 18.93.1's probe, as a
                                ; MEMORY offset from KERNEL_SEG. GENERATED per
                                ; build arm by tools/os88ksig.py into
                                ; $(BUILD)/ksig.inc (found by -I $(BUILD)/,
                                ; like buildnum.inc), between the two KZIP
                                ; passes - the big review's boot-10. It was
                                ; typed here and in the Makefile, with per-arm
                                ; arithmetic in both, and every move of it was
                                ; a hand re-derivation.
                                ;
                                ; THE RULE IS ABOUT THE RUN, NOT THE SECTOR
                                ; (SPEC.md 18.93.1, 2.9.13.3). A run reads
                                ; correctly up to the head flip and only goes
                                ; wrong after it, so the probe must sit at or
                                ; after a flip INSIDE A RUN THAT BEGAN BEFORE
                                ; IT. Where runs begin is stage 2's business,
                                ; not the geometry's: read_run cuts at the
                                ; cylinder and the DMA page, and under KZIP the
                                ; load restarts twice more - at `.text` (the
                                ; plain head, in runs of its own) and at
                                ; `.text` + KZ_HEADSEC (the packed tail). So
                                ; the generator walks those runs on every
                                ; system disk the arm ships on, with the arm's
                                ; own blob, head, length and R, and writes the
                                ; LOWEST offset that is in the tail, read after
                                ; a flip on every one of them, and distinct
                                ; from both neighbours - or fails the build.
                                ; File sector 21, where this sat from
                                ; 2026-09-05 to BR-1, was inert on the 360KB
                                ; and 720KB disks for two months under a
                                ; hand-typed number. tests/unit/t_canary.py is
                                ; the independent second reader: its own walk,
                                ; over the BPBs the images really carry.
B2_KSECS    equ ((MODC_START + 511) / 512) - BOOT2_SECS  ; what is left to read

; --- A COMPRESSED KERNEL (SPEC.md 2.9.13), behind KZIP=1 ----------------------
; The image past the blob is [ KZ_HEADSEC sectors plain ][ one LZ4 stream ], and
; the three numbers below come from tools/os88kz.py on the command line because
; none of them can be computed from anything this file can see: they are
; properties of the COMPRESSED file, and the file is made after this is
; assembled. Without KZIP they are absent and every path below assembles away.
;
;   KZ_SECS    what stage 2 reads, in place of B2_KSECS
;   KZ_HEADSEC how many of those are plain - max(SPL_RESIDENT, the
;              Makefile's KZ_HEADMIN), which kernel.asm's foot checks, and
;              for its reason: spl_tick far-calls viddet.inc while the rest is
;              still landing, so those sectors have to be at their linked
;              addresses DURING the read and not after it
;   KZ_RPARA   how far UP the packed tail lands, in paragraphs, so expanding it
;              downwards can never overtake the source (SPEC.md 20.13's trick,
;              one level down)
%ifdef KZIP
  %ifndef KZ_SECS
    %error "KZIP without KZ_SECS: tools/os88kz.py --defines is what supplies it"
  %endif
KZ_MARGIN   equ 64              ; what os88kz.py refuses a kernel over. This
                                ; stream is the CLASSIC LZ4 block - no raw
                                ; tail (SPEC.md 20.13.7) - because kz_expand
                                ; below is its own copy of the arm and reads
                                ; the standard ending, so it is the one stream
                                ; on the machine that still needs an in-place
                                ; margin; kernel/lz.inc has none
; os88kz reads this symbol from this build's map for BOTH packing passes.
; Shorter big/emu blocks leave more of the 64 KB segment for the dictionary
; and keep the 720 KB disk's stage-2 reads within their transfer budget.
%ifdef KERN_SMALL
KZ_BLK      equ 0xF000
%elifdef KERN_MEGA
KZ_BLK      equ 0xF000
%else
KZ_BLK      equ 0x7000
%endif
%endif

boot2_entry:
    ; --- WE ARE ALREADY AT THE HEAP'S FLOOR (SPEC.md 2.9.5) -----------------
    ; Stage 1 reads us straight here. It used to read us to the TOP of
    ; conventional RAM, below its own stack, and this routine began by
    ; `rep movsw`-ing itself down - because the top was the only address the
    ; sector could compute, HEAP_SEG falling out of the kernel's section sizes
    ; and the sector having none of them. It is TOLD HEAP_SEG now (SPEC.md
    ; 2.7.1), so the copy is gone and with it the second BOOT2_PAD its own
    ; survival cost the .nomem bound.
    ;
    ; WHY THE FLOOR AND NOT THE TOP, which is the part that has not changed:
    ; a transient at either END of the heap strands what it leaves behind, and
    ; every claim above the blob's eventual hole is one mem_compact cannot
    ; pack past, so the freed bytes never rejoin the long run and the machine
    ; ends the boot already fragmented. At the FLOOR they do rejoin it -
    ; mem_init raises [mem_base] over us for the duration, kmain lowers it
    ; again after spl_finish and compacts, and the arena closes up (SPEC.md
    ; 50.6.3).
    ;
    ; HEAP_SEG IS ABOVE THE LOAD, ALWAYS: the image stops at MODC_START and
    ; `.lowbss` + `.vgabuf` are nobits, so there are LOW_PARA + VGABUF_PARA
    ; paragraphs of nothing between the last sector to land and us. And it is
    ; below the top of RAM by stage 1's own .nomem refusal (SPEC.md 2.7.1).
    ;
    ; CX, SI and DI are stage 1's handover and the first thing below wants
    ; CX, so the six of them are written down before anything can clobber one.
    push cs
    pop ds                      ; DS = us; the stack stays stage 1's
    cld                         ; ...and DF=0 for every string op below
    mov [b2_drive], dx          ; ...and DH = the heads into [b2_heads], the
                                ; byte after it: one word store (kernel size
                                ; pass 18, -4; the %if at the foot says so)
    mov [b2_spt], cx
    mov [b2_lba0], si
    mov [b2_ksig], di
    mov [b2_t0], bp
    dec byte [b2_cylok]         ; FF -> FE: a FLOPPY boot, not yet known to
                                ; cross a head (SPEC.md 31.14). The canary's
                                ; pass takes it back; a hard-disk boot never
                                ; comes this way and keeps FF

    ; --- the text screen stage 1 used to set (SPEC.md 2.9.8) ----------------
    ; It was in the sector, and the sector spent its last bytes on SPEC.md
    ; 18.92's parameter table instead - which has to be patched before the
    ; first multi-sector read and is therefore stage 1's now. What moving it
    ; costs is that POST's own screen stays up for the blob's read rather than
    ; the kernel's first nine sectors: about 300 ms more, on a boot that is
    ; nine seconds, before anything of ours is on the glass either way.
    ;
    ; **AFTER THE HANDOVER IS STASHED, NOT BEFORE IT.** `int 10h AH=01h` sets
    ; the cursor shape from CX, so setting it up costs a `mov cx, 0x2000` -
    ; and CX is stage 1's SECTORS PER TRACK. Putting this block where it sat
    ; in the sector, at the top of this routine, made every geometry divide
    ; below use 0x2000 sectors a track. The boot got as far as a splash that
    ; never finished, which is what a load reading the wrong sectors looks
    ; like from outside.
    int 0x11                    ; clean, cursorless text screen while the
    and al, 0x30                ; sectors land; the loading screen takes over
    cmp al, 0x30                ; in graphics the moment it is resident. A
    mov ax, 0x0003              ; monochrome card has no mode 3 - equipment
    jne .tmode                  ; word bits 5:4 = 11b means mode 7 instead.
    mov al, 0x07
.tmode:
    int 0x10
    mov ah, 0x01
    mov cx, 0x2000
    int 0x10

    ; --- how far ONE int 13h may run (SPEC.md 18.91.1) ----------------------
    ; The cylinder, not the track, which on a two-headed floppy doubles it.
    ; It works because the BIOS issues READ DATA with the MULTI-TRACK bit set,
    ; so at the sector numbered EOT the FDC flips head and carries on from
    ; sector 1 of the same cylinder - and EOT is the byte stage 1 patched
    ; into the parameter table. TRACKRUN=1 puts the bound back at the track.
    ;
    ; **OUT OF [b2_spt] AND [b2_heads], NEVER OUT OF CX AND DH.** They are the
    ; same numbers, and the registers holding them are three instructions from
    ; a routine that eats one: the block above sets the cursor shape, `int 10h
    ; AH=01h` takes it in CX, and this multiply read CX for one cycle of this
    ; branch (SPEC.md 18.93.3). A run bound of 0x2000 sectors is not a bound -
    ; read_run's second bound, the sectors still wanted, wins every time - so
    ; the FIRST call of the boot asks for the rest of the kernel in one int
    ; 13h, and what happens next is the BIOS's business rather than ours: this
    ; emulator errors it and 18.93's shorten-and-reload quietly rescues the
    ; boot, which is why it took a field report to find. The stash above is
    ; three words away; use it.
    mov ax, [b2_spt]            ; the LIVE bound starts at the TRACK,
    mov [b2_runmax], ax         ; which the gate below widens on an 8088. That
                                ; direction is not arbitrary and reversing it
                                ; is silent: a 286 left on the cylinder bound
                                ; still boots, and an 8088 left on the track
                                ; bound still boots - it just takes twice the
                                ; calls and the canary then compares equal and
                                ; never runs, so boot_cylrun stays 0 and
                                ; dsk_xfer spends the rest of the session
                                ; being careful for nothing

    ; --- the diskette parameter table is STAGE 1's (SPEC.md 2.9.8, 18.92) ---
    ; EOT has to be this disk's SPT before the first run that reaches the end
    ; of a track, and stage 1's blob read is that run, so boot/boot.asm copies
    ; the ROM's table to 0000:0580, patches EOT and points int 1Eh at it
    ; before it reads anything (DPTROM=1 leaves the ROM's table alone, there
    ; and only there). This file copied it again for as long as it lived in
    ; the boot sector; once stage 1 did it first, the copy here copied our own
    ; patched table over itself, and the big review's boot-7 took it out (41
    ; bytes of blob). Nothing else enters boot2_entry: FLAT_PAYLOAD jumps to
    ; KERNEL_SEG and the hard disk calls kz_hd alone (SPEC.md 2.9.13.5), and
    ; the kernel takes its own copy in dsk_dpt_init_x either way.

%ifndef TRACK_RUN
    ; --- may this machine's FDC cross a head? (SPEC.md 18.93.2) -------------
    ; `push sp` is the entire test: the 8086 and 8088 push SP as it is AFTER
    ; the decrement, every later part pushes it as it was before.
    ;
    ; It is a bet about a POPULATION, not a fact about this machine - which is
    ; why the canary below still runs and can still lower the bound. What the
    ; gate buys is that a 286 never PAYS for the discovery: it takes the track
    ; bound from the start instead of loading the whole kernel wrong and then
    ; loading it again.
    ;
    ; ...UNLESS THE USER SAID OTHERWISE (SPEC.md 31.14). The Floppy page's
    ; Cylinder sets one byte of the boot sector, and stage 1's copy of it is
    ; still at SS:7C00 - we run on its stack. A 286 that is asked takes the
    ; cylinder bound too, and the canary below decides exactly as it does on
    ; an 8088: a ROM that cannot cross a head pays one reload and is told so.
    push sp
    pop ax
    sub ax, sp                  ; 0 on a 286 and up, FFFE on an 8086/8088
    or al, [ss:0x7C00 + BS_CYLASK]
    jz .trkbound                ; 286 and up, not asked: the TRACK
    mov al, [b2_heads]          ; 8086/8088, or asked: the CYLINDER, which is
    cbw                         ; what the canary below then has to verify.
    mul word [b2_spt]           ; COMPUTED HERE and not above, because this is
    mov [b2_runmax], ax         ; the only branch that wants it - b2_run was a
.trkbound:                      ; word that carried it ten instructions, and
%endif                          ; under TRACKRUN=1 was written and never read

; -----------------------------------------------------------------------------
; The load. Both ways in - here, and the canary's shorten-and-reload below -
; re-establish the destination and the LBA, so neither carries a copy.
; -----------------------------------------------------------------------------
.reload:
    mov word [b2_dest], KERNEL_SEG
    mov ax, [b2_lba0]
    add ax, BOOT2_SECS          ; ...past ourselves: `.text` begins at the file
    mov [b2_lba], ax            ; sector after this one (SPEC.md 2.9)
%ifdef KZIP
    ; --- THE PLAIN HEAD, ITS OWN RUNS, AT THE TRACK (SPEC.md 2.9.13.1) -----
    ; Its own runs because the tail lands R paragraphs further up, so the two
    ; cannot share one; what that costs is an int 13h where the head does not
    ; end on a run boundary, and what it buys is that viddet.inc is at its
    ; linked address for the whole of the read that follows, the long one.
    ;
    ; AT THE TRACK BOUND, whatever the gate above chose (the big review's
    ; BR-1, part 2). The splash's first tick runs code out of these sectors
    ; - vid_setmode, gfx_rowbase - BEFORE the canary has looked at anything,
    ; so a head read across a flip on a BIOS that flips at the wrong sector
    ; would run the other head's bytes as the kernel's: on kern_big's 1.2MB
    ; disk `.text` sectors 3..8 are past the flip, on kern_small's 360KB and
    ; 720KB disks sectors 4..8. A track bound is a GEOMETRY read_run can
    ; divide by (it is .rerun's own), unlike the borrowed head count the
    ; first version put in [b2_runmax], which redefined the geometry instead
    ; of shortening a read. What it costs is one more int 13h on an 8088
    ; where the head crosses a track (kern_big 1.2MB and 1.44MB, kern_small's
    ; two disks) and nothing where it does not (kern_big 360KB and 720KB).
    ;
    ; XCHG/PUSH/POP AND NO GUARD, because .rerun's one-shot guarantee rests on
    ; [b2_runmax]: the pop puts back exactly what the gate (or .rerun) left,
    ; so a second pass restores the TRACK and widens nothing, and .rerun's own
    ; `mov sp, B2_STACK` discards the word if a head read exhausts its retries
    ; - which, at the track bound, read_run answers with its halt and not with
    ; .rerun. Under TRACKRUN=1 the bound is the track already.
    ;
    ; NOTHING ELSE BOUNDS IT: [b2_left] is read_run's second bound.
%ifndef TRACK_RUN
    mov ax, [b2_spt]
    xchg ax, [b2_runmax]        ; the TRACK for the head...
    push ax                     ; ...and the gate's bound banked for the tail
%endif
    mov word [b2_left], KZ_HEADSEC
.head_next:
    call read_run               ; the run, and [b2_lba]/[b2_left]/[b2_dest]
    jne .head_next              ; moved past it: ZF = nothing left
%ifndef TRACK_RUN
    pop word [b2_runmax]        ; ...and back, for the tail and the canary
%endif
%ifndef BOOT_NOSPLASH
    ; --- THE FIRST TICK, AS SOON AS THE HEAD IS ABOARD (BOOT3-PLAN item E) --
    ; It needs the SPL_RESIDENT sectors, and under KZIP KZ_HEADSEC is at least
    ; that (kernel.asm's foot), so it can run here rather than after the first
    ; tail run:
    ; the packed tail is not expanded until kz_all, so nothing the first tick
    ; may use is in it. The splash, the adapter probe and the bar at 0 come
    ; one tail run sooner on every disk. After the pop and outside the bound
    ; above, so .rerun is untouched: its second pass ticks 0 here again, the
    ; bar's "climbs from 0" (SPEC.md 18.93.1). spl_tick preserves every
    ; register, and clamps and stores whatever count it is given
    xor ax, ax                      ; AX = 0 tail sectors done...
    mov dx, KZ_SECS - KZ_HEADSEC    ; ...of the tail, the bar's whole
    call spl_tick
%endif
    add word [b2_dest], KZ_RPARA    ; ...and the packed tail lands R up, which
                                    ; os88kz.py rounds to a SECTOR: read_run's
                                    ; DMA-page bound divides the destination's
                                    ; address by 512 and rests on it being
                                    ; 512-aligned (SPEC.md 2.9.13.1)
    mov word [b2_left], KZ_SECS - KZ_HEADSEC
%else
    mov word [b2_left], B2_KSECS
%endif

.load_next:
    call read_run               ; ZF = [b2_left] reached 0 (BX its own business)
    pushf                       ; the loop test, banked past the splash call

%ifndef BOOT_NOSPLASH
%ifdef KZIP
    mov dx, KZ_SECS - KZ_HEADSEC    ; the bar measures the TAIL, which is the
    mov ax, dx                      ; only thing this loop reads - the head is
    sub ax, [b2_left]               ; already aboard, and SPL_RESIDENT's test
                                    ; below would be a tautology here because
                                    ; KZ_HEADSEC is at least SPL_RESIDENT
%else
    mov dx, B2_KSECS            ; tick the splash once it is fully resident:
    mov ax, dx                  ; AX = sectors done, DX = total (SPEC.md 15).
    sub ax, [b2_left]           ; DERIVED from what is left rather than counted
    cmp ax, SPL_RESIDENT        ; alongside it - and a load asked for a SECOND
    jb .no_tick                 ; time re-arms the bar with [b2_left] and
%endif
    call spl_tick               ; climbs from 0 again (SPEC.md 18.93.1).
                                ; NEAR: the loading screen is in this section
                                ; (SPEC.md 2.9.4), so the pinned 0060:0008 far
                                ; entry it used to answer at is gone. What the
                                ; gate still measures is `.text`: the first
                                ; tick probes the adapter, and those routines
                                ; are the KERNEL's
%endif
.no_tick:
    popf                        ; ...and the flags `sub [b2_left], ax` set
    jne .load_next

    ; --- hand off ------------------------------------------------------------
    mov ax, KERNEL_SEG          ; the boot timer's t=0, into the fixed word the
    mov es, ax                  ; kernel keeps for it (SPEC.md 15.4). AFTER the
    mov bx, [b2_t0]             ; load, or the sectors landing here would
    mov [es:0x000C], bx         ; overwrite it

    mov ax, cs                  ; ...and WHERE WE ARE, so the kernel can reach
    mov [es:spl_fseg], ax       ; the loading screen for the rest of the boot
                                ; (SPEC.md 2.9.4). spl_step is on dsk_xfer's
                                ; per-sector path and spl_finish is kmain's
                                ; last word to it; both are far calls through
                                ; this word now, and until it is written they
                                ; refuse through COLD_SEG:mod_gone rather than
                                ; jumping into whatever offset 0 happens to be

%ifndef TRACK_RUN
    ; --- THE CANARY (SPEC.md 18.93.1) ---------------------------------------
    ; int 13h answered CF=0 and the full count for every run above. That is
    ; NOT the same as the right BYTES: a run bounded by the CYLINDER only
    ; lands in LBA order because the FDC's multi-track bit carries it onto the
    ; other head at EOT, and EOT is the byte stage 1 patched into the
    ; parameter table. A BIOS that keeps its own table ignores that patch, flips at 8
    ; instead of 9, and returns the other head's sectors - silently.
    ;
    ; So verify the TRANSFER, never the table: reading our own patch back
    ; proves only that our own write to our own RAM worked, which it always
    ; does. Failing it costs a whole second load, and that is the right price:
    ; a boot that is 2.2s slower beats a kernel that is quietly wrong.
    ; THE SIGNATURE IS THE SECTOR'S SUM, NOT ONE WORD OF IT. KSIG is the
    ; 16-bit sum of the 256 words of the canary sector (the Makefile's
    ; KSIGDEF2) and this adds them up again. It was the sector's FIRST WORD,
    ; and on kern_mega that word is 0 - a `ret`'s padding - and so was the
    ; first word of the wrong sector a 286 ROM that cannot cross a head
    ; delivered there: 495 of 512 bytes wrong and the canary PASSED, after a
    ; Cylinder save (tests/megacz.py's third boot; the decoder then spun on
    ; the wrong bytes for ever). It also read 0 as "no canary", which no image
    ; that enters stage 2 can be: FLAT_PAYLOAD never comes this way and
    ; KSIGDEF2 refuses a kernel too short to have the sector. A wrong sector
    ; now passes one time in 65,536, whatever its first word holds
    mov ax, [b2_runmax]
    cmp ax, [b2_spt]
    je .nocross                 ; already track-bounded: no run crossed a head
    mov bx, [b2_ksig]
%ifdef KZIP
    ; THE CANARY IS IN THE PACKED TAIL, AND ITS ADDRESS IS ONE IMMEDIATE
    ; (SPEC.md 2.9.13.3). What it verifies is the TRANSFER, and the Makefile
    ; sums the PACKED file's sector at KSIG_OFF + BOOT2_PAD (os88ksig.py's
    ; choice: file sector 57 on kern_big at the 2026-11-08 build), tail
    ; sector KSIG_OFF/512 - KZ_HEADSEC, which landed at KERNEL_SEG +
    ; KZ_HEADSEC*512 + R + that many sectors: KSIG_OFF + R, the head's bytes
    ; and the offset inside the tail cancelling. That is inside the 64KB the
    ; handoff's ES already names on every kernel (40,960 on kern_big at the
    ; 2026-11-08 build), so the ES bump this replaced - an arm that undid the
    ; tail's lift only to add it back as a segment, 11 bytes on kern_small -
    ; is gone, and the three fences below say where the immediate is legal.
    ; KZ_RPARA is 0 on pass 1 (SPEC.md 2.9.13.4), which moves the value of a
    ; `mov si, imm16` and never its length.
  %if KSIG_OFF < KZ_HEADSEC * 512
    %error "KSIG_OFF is in the KZIP plain head: the canary must sit in the packed tail, where `+ KZ_RPARA*16` names it - tools/os88ksig.py chose it, so the generator or $(BUILD)/ksig.inc is wrong (SPEC.md 18.93.1)"
  %endif
  %if KSIG_OFF + KZ_RPARA * 16 + 512 > 0x10000
    %error "the canary's sector at KSIG_OFF + KZ_RPARA*16 leaves the 64KB the handoff's ES names - it needs the segment arm back (SPEC.md 2.9.13.3)"
  %endif
  %if KZ_SECS
    %if KSIG_OFF + 512 > KZ_SECS * 512
      %error "the canary's sector is past the end of the packed tail stage 2 reads (KZ_SECS) - move it lower (SPEC.md 18.93.1)"
    %endif
  %endif
    mov si, KSIG_OFF + KZ_RPARA * 16
%else
    mov si, KSIG_OFF
%endif
    mov cx, 256
.ksum:
    sub bx, [es:si]             ; BX ends 0 exactly when the sector sums to
    inc si                      ; KSIG
    inc si
    loop .ksum
    or bx, bx
    jne .rerun
    inc byte [b2_cylok]         ; FE -> FF: this boot SAW a head crossed right
    mov [es:0x0004], ax         ; ...and tell the kernel what we learned, so
                                ; dsk_xfer needs no probe of its own. Written
                                ; ONLY here, on the one path that has seen a
                                ; head crossed and come back right: every other
                                ; way out leaves the image's own ZERO, which is
                                ; what makes the kernel's test `!= 0`
.nocross:
%endif
%ifdef KZIP
    ; --- EXPAND THE TAIL (SPEC.md 2.9.13) -----------------------------------
    ; AFTER the canary, and that ordering is the whole safety argument for an
    ; unbounded decoder: the one failure that actually happens to this read is
    ; a BIOS returning the other head's sectors, and 18.93.1 has already
    ; verified the TRANSFER by the time a byte is expanded.
    ;
    call kz_all                 ; ...and it is a routine because the HARD DISK
    push cs                     ; calls it too (2.9.13.5)
    pop ds                      ; DS back to us; ES is re-loaded below
    mov ax, KERNEL_SEG
    mov es, ax
%endif
    call spl_unhook             ; GIVE INT 08h BACK (SPEC.md 15.3.8.2). Not
                                ; tidiness: leave it and sched_init saves OUR
                                ; handler as sch_old08 and goes on calling it,
                                ; while spl_finish gives the whole blob back to
                                ; the heap (2.9.5) - so the chain would end in a
                                ; far call into freed memory. From here to
                                ; sched_init the animation is spl_paint's
                                ; fail-safe again, which is the notch
    mov dl, [b2_drive]          ; the kernel may want to know the boot drive
%ifdef BOOT_STOP
%ifdef BOOT_NOSPLASH
    mov ax, 0x0E2A              ; '*' on the text screen the splash never took
    mov bx, 7                   ; over, so a HALT is legible where a machine
    int 0x10                    ; that went round leaves nothing behind
%endif
    cli                         ; STOP one instruction short of the handoff
.stop:
    hlt
    jmp short .stop
%endif
    jmp KERNEL_SEG:0x0000

%ifndef TRACK_RUN
; --- shorten the run and load the whole kernel again (SPEC.md 18.93) --------
; ONE block, TWO ways in, and they are the two ways a crossing run can be
; wrong. The canary above catches a BIOS that flipped heads at the wrong
; sector and answered CF=0 anyway; read_run's exhausted retry catches the
; other kind - a controller that refuses a multi-track read outright and
; ERRORS. Both want the same thing: the bound the FDC cannot get wrong, and a
; second pass.
;
; ONE-SHOT by construction, because it can only be entered while [b2_runmax]
; is still wider than a track - so a genuinely dead drive reaches read_run's
; halt on the second pass instead of retrying for ever.
;
; SP is re-established rather than unwound: read_run reaches here with its own
; return address still on the stack, and stage 1 left SP at its own STACK_TOP.
.rerun:
    mov ax, [b2_spt]
    mov [b2_runmax], ax
    mov sp, B2_STACK
    jmp .reload
%endif

%ifdef KZIP
; THE PACKED TAIL'S READ MAY NOT REACH THE BLOB (docs/plans/ROM-PLAN.md 3.4).
; The tail lands KZ_RPARA up from the head and is read in whole sectors, so it
; ends past the image it expands to; the blob sits at BLOB_SEG_AT. Asked only
; on the pass that has the packed file's numbers (KZ_SECS != 0). It held by a
; margin on every kernel until ROM_COLD put `.cold` on the top rung, and the
; first ROM_COLD build ran stage 2 over its own code; this is that, at `make`.
%if KZ_SECS
  %if KERNEL_SEG*16 + KZ_HEADSEC*512 + KZ_RPARA*16 + (KZ_SECS - KZ_HEADSEC)*512 > BLOB_SEG_AT*16
    %error "the packed kernel's tail is read over stage 2's blob - raise BLOB_LIFT (kernel.asm)"
  %endif
%endif
%endif

; --- THE BOUNCE'S GUARDS (SPEC.md 2.9.13.7) ----------------------------------
; read_run reads a run the 64KB DMA page would cut to P, the page boundary it
; straddles, and copies it down - so [P, P + n*512) is written, and the part
; above the run's own end is either this read's not-yet-read remainder or the
; RAM past the read's end. Past the end it must stay under the blob, which is
; the first thing above the load that is LIVE at stage 2 (the image's nobits
; rungs, `.lowbss`, `.vgabuf` and `.boot3`'s scratch, are the kernel's, and
; the kernel has not started; stage 1's sector and stack are above the blob,
; and the IVT, the BIOS data area and the 0x580 DPT copy are under
; KERNEL_SEG, below every P). The worst case is a run of B2_BMAXSEC sectors
; at the HIGHEST page boundary the read crosses, so that is what is asserted,
; per read, in bytes of linear address. A read that crosses no page cannot
; bounce, and asserts nothing: kern_small's whole load is under its blob at
; 0x10000.
;
; B2_BMAXSEC is kernel.asm's (BLOB_LIFT carries the same term): the largest
; CYLINDER of any geometry a system disk is built in - 1.44MB's 18 x 2 - since
; a run is never longer than the cylinder (bound 1). tests/unit/t_canary.py
; reads it out of each kernel's map and refuses a shipped disk whose BPB
; says more.
%ifdef KZIP
%if KZ_SECS
B2_HLO      equ KERNEL_SEG*16                       ; the plain head's read
B2_HHI      equ B2_HLO + KZ_HEADSEC*512
B2_TLO      equ B2_HHI + KZ_RPARA*16                ; ...and the packed tail's
B2_THI      equ B2_TLO + (KZ_SECS - KZ_HEADSEC)*512
B2_HPHI     equ ((B2_HHI - 1) >> 16) << 16          ; the highest page each
B2_TPHI     equ ((B2_THI - 1) >> 16) << 16          ; one reaches
  %if B2_HPHI > B2_HLO
    %if B2_HPHI + B2_BMAXSEC*512 > BLOB_SEG_AT*16
      %error "the plain head's DMA bounce can reach stage 2's blob - see read_run's bound 3 (SPEC.md 2.9.13.7)"
    %endif
  %endif
  %if B2_TPHI > B2_TLO
B2_BNEND    equ B2_TPHI + B2_BMAXSEC*512            ; the bounce's worst end
    %if B2_BNEND > BLOB_SEG_AT*16
      %error "the packed tail's DMA bounce can reach stage 2's blob - BLOB_LIFT's bounce term (kernel.asm) should have prevented this (SPEC.md 2.9.13.7)"
    %endif
  %else
B2_BNEND    equ 0                                   ; no page crossed: none
  %endif
%endif
%else
B2_PLO      equ KERNEL_SEG*16                       ; NOKZIP: one plain read
B2_PHI      equ ((B2_PLO + B2_KSECS*512 - 1) >> 16) << 16
  %if B2_PHI > B2_PLO
B2_BNEND    equ B2_PHI + B2_BMAXSEC*512
    %if B2_BNEND > BLOB_SEG_AT*16
      %error "NOKZIP: the plain read's DMA bounce can reach stage 2's blob - BLOB_LIFT's bounce term (kernel.asm) should have prevented this (SPEC.md 2.9.13.7)"
    %endif
  %else
B2_BNEND    equ 0
  %endif
%endif
%ifdef KZIP

; -----------------------------------------------------------------------------
; kz_all - expand every block of the tail, in place (SPEC.md 2.9.13)
; in:  the packed tail at KERNEL_SEG + KZ_HEADSEC*512/16 + KZ_RPARA, which is
;      where BOTH loaders put it
; out: the kernel, whole, at KERNEL_SEG
; clobbers: AX BX CX DX SI DI BP DS ES, flags
;
; Block i's bytes are at (head + R) paragraphs up plus what the blocks before
; it occupy; block i lands at (head + i * KZ_BLK). Both walk by whole
; PARAGRAPHS - os88kz.py pads each block to one - so neither pointer needs an
; offset. Each block's 6-byte header is `packed, D + unpacked, D/16`, and the
; decoder starts it at offset D of a segment D bytes below the landing, so
; its matches reach back into the blocks already expanded (SPEC.md
; 2.9.13.6). D + unpacked is under 64KB by os88kz.py's cap, so DI never wraps.
;
; A ROUTINE and not the straight line it began as, because the hard disk's
; boot sector calls it too (2.9.13.5) and a second copy of a decoder's driver
; loop is the shape that drifts. It is entered with DS meaning nothing.
; -----------------------------------------------------------------------------
kz_all:
    mov bx, KERNEL_SEG + (KZ_HEADSEC * 512) / 16    ; where block 0 lands...
    mov ax, bx
    add ax, KZ_RPARA                                ; ...and where its bytes are
    mov cx, KZ_NBLK
.blk:
    push cx
    push ax
    mov ds, ax
    xor si, si
    lodsw                       ; the block's packed length...
    xchg bp, ax
    lodsw                       ; ...where its output ENDS, D + its length...
    xchg dx, ax
    lodsw                       ; ...and D/16, its DICTIONARY (2.9.13.6) in
    push bx                     ; paragraphs: the final bytes below the
    sub bx, ax                  ; landing its matches may reach. ES goes D
    mov es, bx                  ; below the landing and DI starts at D, so
    mov cl, 4                   ; a match reaching back D bytes is still at
    shl ax, cl                  ; a non-negative offset. 0 on block 0, whose
    xchg di, ax                 ; dictionary would be the plain head stage 2
    push bp                     ; has written into (os88kz.py)
    call kz_expand              ; DS:SI -> ES:DI..DX, and DS:SI is left
    pop bp                      ; past the stream
    pop bx
    pop ax
    add bp, 6 + 15              ; the header, and up to the next paragraph
    mov cl, 4
    shr bp, cl
    add ax, bp                  ; ...the next block's bytes
    add bx, KZ_BLK / 16         ; ...and where they go
    pop cx
    loop .blk                   ; (pass 18: `dec cx / jnz`, a byte longer)
    ret

; -----------------------------------------------------------------------------
; kz_hd - the HARD DISK's way in (SPEC.md 2.9.13.5)
; in:  the WHOLE tail - the plain head AND the packed blocks - at
;      KERNEL_SEG + KZ_RPARA, which is where boot/boothd.asm read it
; out: the kernel, whole, at KERNEL_SEG. Every register but the flags is as it
;      was; DS and ES included, because the caller reads its own variables
;      after this returns and hands the kernel a BP it must not lose
;
; **THE HARD DISK NEVER ENTERS STAGE 2**, and that is the whole reason this
; exists. boot/boothd.asm is a volume boot record with its own reader: it
; loads the blob to BLOB_SEG, loads `.text` to KERNEL_SEG and jumps there,
; never touching boot2_entry (2.9.9). So a packed kernel arriving that way
; would be jumped INTO, and the sector had the spare bytes to do something
; about it in (it has seven left).
;
; What makes it fit in five of them is the ARITHMETIC AGREEING. The floppy
; reads the head to KERNEL_SEG and the blocks to KERNEL_SEG + head/16 + R; the
; hard disk reads one run to KERNEL_SEG + R, which puts the head at the bottom
; of it and the blocks at KERNEL_SEG + R + head/16 - THE SAME PLACE. So the
; whole of the difference is moving the head down, and kz_all is then the
; identical call on identical addresses. The move cannot overlap: R is
; KZ_RPARA*16 from os88kz.py (21,504 on kern_big and 10,752 on kern_small at
; BOOT3-PLAN 16.18) and the head is 2,560 (3,072 on kern_mega). The blocks'
; dictionaries (2.9.13.6) need nothing here: they reach only into blocks
; kz_all has already expanded, never into the head this moves.
; -----------------------------------------------------------------------------
kz_hd:
    push bp                     ; the caller's boot timer, which it writes into
    push ds                     ; the kernel AFTER this returns
    push es
    cld
    mov ax, KERNEL_SEG + KZ_RPARA
    mov ds, ax
    mov ax, KERNEL_SEG
    mov es, ax
    xor si, si
    xor di, di
    mov cx, (KZ_HEADSEC * 512) / 2
    rep movsw                   ; the plain head, down to where it belongs
    call kz_all
    pop es
    pop ds
    pop bp
    retf

; -----------------------------------------------------------------------------
; kz_expand - one LZ4 block (SPEC.md 2.9.13.2)
; in:  DS:SI = the block's stream, ES:DI = where it expands to, DX = where it
;      stops (DI + its length). DI is the block's DICTIONARY, D (2.9.13.6):
;      ES:0 .. ES:DI-1 are final bytes its matches may copy from
; out: DS:SI one past the stream, DI = DX
; clobbers: AX, BX, CX, DI, BP, flags
;
; **UNBOUNDED, AND THAT IS A DECISION RATHER THAN AN OMISSION.** Every other
; decoder in this system is bounds-checked because every byte off a disk is
; hostile (SPEC.md 19); this one produces THE KERNEL, and the alternative to
; expanding it wrongly is jumping into it wrongly - a bound cannot make that
; safe. What can, and does, is 18.93.1's canary, which has already verified
; the transfer before this runs. So there is no offset test, no source-end
; test and no output-overflow test: the loop stops when it has produced DX
; bytes, which is what the block header said.
;
; It is a COPY of kernel/lz.inc's LZ4 arm minus those tests, and the copy is
; the point: lz.inc lives in `.cold`, which is inside the bytes being expanded.
; This one is in the blob and mem_unblob gives it back to the heap at the end
; of kmain, so it costs the running machine nothing at all.
;
; ONE SEGMENT, because os88kz.py caps a block at KZ_BLK - so none of
; SPEC.md 20.14.5's crossing machinery is here, and the whole of what that
; simplification costs is two sectors of the forty it saves.
; -----------------------------------------------------------------------------
kz_expand:
.seq:
    lodsb                       ; the token: literal length in the high nibble,
    mov bl, al                  ; match length - 4 in the low one
    mov cl, 4
    shr al, cl
    cbw                         ; AL <= 15, so AH = 0 in one byte
    mov cx, ax
    cmp al, 15
    jne .lits
.lx:
    lodsb                       ; ...and its extension bytes, 255 at a time:
    add cx, ax                  ; AH is still the cbw's 0 (lodsb writes AL
                                ; alone), so no `xor ah, ah` (pass 18, -2)
    cmp al, 255
    je .lx
.lits:
    rep movsb                   ; CX = 0 is legal and moves nothing
    cmp di, dx
    jae .done                   ; a well-formed block ENDS on a literal run
    lodsw                       ; the match offset
    mov bp, ax                  ; ...banked while its length is read, which
    mov al, bl                  ; comes out of the SOURCE and so has to happen
    and al, 0x0F                ; before DS stops being the source
    cbw                         ; AL <= 15: AH = 0
    mov cx, ax
    cmp al, 15
    jne .mat
.mx:
    lodsb                       ; AH = 0 from the cbw above, as at .lx
    add cx, ax
    cmp al, 255
    je .mx
.mat:
    add cx, 4                   ; the minimum match, which the token omits
    push ds
    push si
    mov si, di
    sub si, bp
    push es
    pop ds                      ; a match reads what we have already written
    rep movsb
    pop si
    pop ds
    jmp short .seq
.done:
    ret
%endif

; -----------------------------------------------------------------------------
; read_run - read as many sectors from [b2_lba] to ES:0000 as one int 13h may
;            carry (SPEC.md 18.93). Retries three times, resetting the
;            controller between attempts, because floppy reads fail spuriously
;            often enough to matter.
; in:  [b2_dest] = destination segment, [b2_left] = sectors still wanted
; out: the run ACCOUNTED: [b2_lba] and [b2_dest] advanced past it and
;      [b2_left] less it, with ZF = 1 when that left nothing - the two loops'
;      shared bookkeeping, written once here since both callers did it word
;      for word (kernel size pass 18, -21 of the full blob)
; clobbers: ax, bx, cx, dx, si, di, es
;
; A run stops at the first of three bounds, and the third is the one that is
; easy not to think of:
;   1. [b2_runmax] - the end of the cylinder, or with TRACKRUN=1 the end of
;      the track (SPEC.md 18.91.1). Either way EOT stays SPT.
;   2. the sectors still wanted
;   3. the 64KB DMA page - a single 512-aligned sector cannot cross one, a run
;      can, and the controller answers a straddle with error 09h. That one
;      no longer SHORTENS the run: the run is read whole to the next page's
;      start and copied down (SPEC.md 2.9.13.7), so a run is bounds 1 and 2
; -----------------------------------------------------------------------------
read_run:
    mov es, [b2_dest]
    ; --- 1 and 2: the run bound, and what is left to read --------------------
    mov di, [b2_left]           ; bound 2 first, so bound 1 only has to beat it
    mov ax, [b2_lba]
    xor dx, dx
    mov bx, [b2_runmax]
    div bx                      ; div spends AX and DX and leaves BX, so the
    sub bx, dx                  ; distance to the end of the run costs one
    cmp bx, di                  ; subtract and no reload
    jae .page
    mov di, bx

    ; --- 3: the 64KB DMA page - a BOUNCE, not a bound (SPEC.md 2.9.13.7) ---
    ; A run the page would cut is read WHOLE to the start of the page above
    ; - P, which no run of 64KB or less can straddle - and `.out` below copies
    ; it down to [b2_dest]. It used to be cut in two there, and that is a
    ; whole int 13h, 1-2 revolutions, to move what one call could
    ; (PERFORMANCE.md Part 2): one call a page, every boot.
    ;
    ; THE BOUNCE IS INSIDE THE LOAD, so it costs the boot floor nothing. The
    ; run is [dest, dest + n*512) with dest < P < its end, so [P, P + n*512)
    ; is the run's own top half plus at most n-1 sectors above it - which is
    ; the part of this same read not yet read, or past the read's end and
    ; under the blob, where nothing is live at stage 2. The guard at the foot
    ; of the KZIP section asserts that, from the highest page boundary any
    ; read crosses plus B2_BMAXSEC, on every kernel; kernel.asm's BLOB_LIFT
    ; carries the same term so that it holds by construction. The copy runs
    ; UP the address space with the source above the destination, so the
    ; overlap is the safe direction for a forward `rep movsw`.
.page:
%ifdef FLOPPY_ONE
    mov di, 1                   ; FLOPPY1=1: one sector a call, the transfer
%else                           ; as it was before any of this - and one
                                ; 512-aligned sector straddles no page
    mov ax, es
    mov dx, di
    mov cl, 5
    shl dx, cl                  ; the run in paragraphs...
    add dx, ax                  ; ...and the segment it ends at
    or ax, 0x0FFF
    inc ax                      ; P: the next page's segment (an aligned ES
    cmp dx, ax                  ; names the page after it, which no run
    jbe .have                   ; reaches, so it never bounces)
    mov es, ax                  ; the run would straddle P: read it there
%endif
.have:
    mov [b2_runsz], di
    mov si, 3                   ; attempts

.attempt:
    ; LBA -> CHS, rebuilt every attempt because a controller reset owes us
    ; nothing.  sector = lba % spt + 1, head = (lba / spt) % heads,
    ;                                cylinder = (lba / spt) / heads
    ;
    ; BOTH divides are general, where the sector had `%if HEADS == 2` and a
    ; shift: one kernel serves every geometry (see the header), so the head
    ; count is a variable and cannot be tested at assembly time.
    mov ax, [b2_lba]
    xor dx, dx
    div word [b2_spt]
    inc dx
    mov cl, dl                  ; CL = sector (1-based)
    div byte [b2_heads]         ; a BYTE divide: the track over the heads is
                                ; the cylinder, under 256 on any floppy, so
                                ; AL cannot overflow - six bytes under the
                                ; word divide and its two clears
    mov ch, al                  ; CH = cylinder (low 8 bits; never over 255)
    mov dh, ah                  ; DH = head
    xor bx, bx                  ; ES:BX - the offset is always zero
    mov dl, [b2_drive]
    mov ax, [b2_runsz]          ; AL = the run...
    mov ah, 0x02                ; ...AH = 02 read
    int 0x13
    jnc .done

%ifdef BOOT_DIAG
    mov [b2_diag], ah           ; BOOTDIAG=1: the reset below destroys the
%endif                          ; status, and the status IS the diagnosis
    xor ah, ah                  ; reset and try again
    mov dl, [b2_drive]
    int 0x13
    dec si
    jnz .attempt

%ifndef TRACK_RUN
%ifndef FLOPPY_ONE
    mov ax, [b2_runmax]         ; three attempts at a run that CROSSES a head,
    cmp ax, [b2_spt]            ; then the whole load again at the track bound
    jne boot2_entry.rerun       ; (SPEC.md 18.93). A controller that will not
%endif                          ; do a multi-track read at all ERRORS rather
%endif                          ; than lying, and the canary cannot see that -
                                ; it only ever runs after a load in which every
                                ; call answered CF=0
%ifdef BOOT_DIAG
    ; Two hex digits and nothing else: 0C is a media type the drive could not
    ; identify (a 360KB disk in a 1.2MB drive), 04 a sector the FDC never found
    ; (EOT / the multi-track flip), 09 a transfer that crossed a 64KB DMA page,
    ; 80 a drive that never answered. aam splits the byte in one instruction.
    ;
    ; IT KEEPS THE CANARY NOW. This knob existed because 510 bytes would not
    ; hold both and the sector gave 18.93.1 up to pay for the digits; down here
    ; there are hundreds of bytes spare and nothing has to be traded (2.9).
    mov al, [b2_diag]
    aam 0x10
    push ax
    mov al, ah
    call .nib
    pop ax
    call .nib
    jmp short .stop
.nib:
    add al, 0x90                ; the classic six bytes: 0..15 -> '0'..'F'
    daa
    adc al, 0x40
    daa
    mov ah, 0x0E
    mov bx, 7
    int 0x10
    ret
%endif
    mov si, b2_msg_err
.halt:                          ; write the NUL-terminated string at DS:SI via
    mov bx, 0x000F              ; BIOS teletype and STOP. BL carries the colour
.pnext:                         ; so it stays legible if the splash already
    lodsb                       ; switched us into mode 12h
    test al, al
    jz .stop
    mov ah, 0x0E
    int 0x10
    jmp short .pnext
.stop:
    cli
    hlt
    jmp short .stop

.done:
    ; CF=0 IS the BIOS saying the whole request completed, and AL is not - the
    ; same reading dsk_xfer takes (SPEC.md 18.91). On the IBM 5150 a
    ; nine-sector read MOVES ALL NINE and answers AL = 1, and trusting AL took
    ; a 16KB read from 8.29 s to 2.09 when it was fixed.
    ;
    ; `make DISKAL=1` restores the old reading, in both loops together.
%ifdef DISK_TRUST_AL
    xor ah, ah
    cmp al, 1                   ; 0 with CF=0 is trusted for one, so the loop
    adc al, 0                   ; always progresses
    cmp ax, [b2_runsz]
    jbe .out
%endif
    mov ax, [b2_runsz]          ; the whole run: CF=0 is the contract
.out:
%ifndef FLOPPY_ONE
    mov dx, es                  ; a BOUNCED run (bound 3 above) is at P and
    cmp dx, [b2_dest]           ; not at its destination: copy what the BIOS
    je .placed                  ; moved - AX sectors, with DISK_TRUST_AL's
    mov es, [b2_dest]           ; short count as with the contract's - down
    push ds                     ; to it. ES FIRST: [b2_dest] is a DS-relative
    mov ds, dx                  ; word, and DS is P after this. AH is 0 (a
    mov ch, al                  ; run is under 256 sectors), so CH:CL = AL:0
    mov cl, ah                  ; is AL * 256 words. DF is 0, as kz_expand's
    xor si, si                  ; `rep movsb` takes it to be after an int 13h
    xor di, di
    rep movsw
    pop ds
.placed:
%endif
    add [b2_lba], ax            ; AX = the sectors it moved
    sub [b2_left], ax
    pushf                       ; the loop test, banked past the shift: three
    mov cl, 5                   ; bytes under a `cmp word [b2_left], 0`
    shl ax, cl                  ; 0x20 paragraphs a sector...
    add [b2_dest], ax           ; ...so the destination follows the run
    popf
    ret

b2_msg_err:  db 'Disk error', 0
b2_drive:    db 0
b2_heads:    db 0
%if b2_heads - b2_drive != 1
  %error "boot2_entry stores DL:DH into b2_drive:b2_heads as one word"
%endif
b2_spt:      dw 0
b2_runmax:   dw 0
b2_runsz:    dw 0
b2_lba0:     dw 0
b2_lba:      dw 0
b2_left:     dw 0
b2_dest:     dw 0
b2_ksig:     dw 0
b2_cylok:    db 0xFF            ; SPEC.md 31.14: FF = Cylinder may apply. A
                                ; floppy boot takes it to FE on entry and the
                                ; canary's PASS takes it back, so it is FE on
                                ; a fallback AND on a 286 that never looked -
                                ; boot_cylrun's 0 cannot tell those from each
                                ; other, and neither may be forced. A hard-disk
                                ; boot calls only KZ_HD here, never
                                ; boot2_entry, so it keeps FF and Cylinder is
                                ; the user's word there. A MASK, read `cs:` -
                                ; the blob is one segment until mem_unblob -
                                ; with one AND, by ovl_fdd_cylok (driver.inc),
                                ; ovl_fdd_apply's blob door since it went to
                                ; `.boot3` (BOOT3-PLAN wave 2), which may not
                                ; name this label: it moves between passes.
                                ; In the blob and not the image, because
                                ; .rerun's second load overwrites the image
b2_t0:       dw 0
%ifdef BOOT_DIAG
b2_diag:     db 0
%endif
