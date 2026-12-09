; =============================================================================
; os8088 - sndsb.inc
;
; The Sound Blaster driver (SPEC.md 34.5/34.6, Phase 4 of docs/history/SOUND-PLAN.md):
; snd_drv row 2. The only self-clocked PCM tier - DMA paces itself, one IRQ
; per 2KB block (256ms at 8kHz) - so this is the only tier where "samples
; play while the GUI runs" is promised (SND_CAP_PCM_BG).
;
; Detection (far, behind the SDRV_PROBE FARSHIM): reset scan over the base
; list with a bounded poll budget per base, DSP version via E1h, auto-init
; strategy gate at DSP >= 2.00. All of it, and the IRQ discovery, runs ONCE
; at the driver's attach and is not resident after it (SBL_ONCE, SPEC.md
; 34.5.7). The discovery has two tiers: a DSP >= 4.00 reads the line straight from
; CT1745 mixer register 80h (deterministic, nothing fired); older DSPs hook
; candidates {7,5,3,2} onto the .text stubs below, F2h triggers an 8-bit
; IRQ, and the candidate that fires is accepted (retried once; 2xEh bit 7
; is NOT a confirm - it means "response byte waiting" and F2h queues none
; outside QEMU); every candidate is unhooked again, and sbl_attach hooks the
; winner mouse_init-style (save old vector, install while masked, unmask)
; onto sbl_isr, staying hooked until sbl_unhook.
;
; sbl_isr (mou_isr discipline: IF=0 throughout, DS=KERNEL_SEG, no BIOS,
; never sti, own EOI): the spurious-IRQ-7 guard first - the interrupt is
; SB's only if sbl_expect is set AND 2xEh bit 7 confirms; an unexpected
; IRQ 7 asks the 8259's in-service register (OCW3 0Bh) whether it is real
; - ISR bit 7 set gets an EOI (the SB's factory default IS line 7), clear
; is truly spurious and gets none; a non-7 stray is always EOId so the
; line cannot wedge. The 2xEh confirm read IS the SB-side ACK. Then the
; half-swap: the finished half is flagged for the refill task; if the next
; half was never refilled the ISR pauses output (D0h) and marks the stream
; underrun-paused - bounded silence and a visible status, NEVER stale audio
; looping (SPEC.md 34.5, binding). Single-cycle DSPs (< 2.00) re-arm DMA +
; 14h for the other half here; auto-init DSPs have nothing to re-arm.
;
; DMA recipe (SPEC.md 34.5/34.5.8): channel 1, or ESS channel 3.
; Never DMA 2 (floppy) or 0 (XT refresh). Mask 0Ah = channel | 4;
; flip-flop clear via 0Ch before each low/high byte pair; address/count
; ports = 2*channel / 2*channel+1; page port 83h / 82h for channel 1 / 3;
; mode = 48h single / 58h auto-init plus channel (memory -> card);
; unmask 0Ah = channel. Byte addresses are never doubled. Every cycle
; stays within one physical 64KB page, guaranteed by the DMA allocator.
;
; The kernel owns stream pacing (SPEC.md 34.5): verb 0 spawns a TRANSIENT
; kernel task from the 12-slot pool that copies grant -> double-buffer
; halves as the ISR flags them consumed, resumes an underrun-paused stream
; (D4h) once data reappears, and exits at close, teardown, watchdog stop or
; a superseding open. Packages never hold an ES pointer into SND_SEG: data
; crosses through the verb-6 staging copy (the dsk_get_dir idiom).
;
; ...UNLESS THE STREAM IS DIRECT (SPEC.md 34.5.2). A ring stream whose ring the
; 8237 can reach - auto-init, two halves or more, no 64KB page crossed - is
; played where it lies: the DMA cycle IS the ring, there is no double buffer,
; no refill task and no copy, the ISR asks the counters rather than a valid
; flag, verb 1 resumes an underrun, and verb 0 pins the pool for the stream's
; life. The double buffer is claimed per stream for everything else and freed
; with it, so an idle card holds its image and nothing more.
;
; Verbs 1/3/5/6/7 are ANY-TASK (SPEC.md 20.3's per-verb context rule): a
; package's worker may feed, poll, read, stage and hold grants. Every
; check-then-act those verbs run is one pushf/cli window (SPEC.md 34.3),
; the verb-5/6 caller segment arrives per-call in BX from the slot wrapper,
; and grant attribution rides the task-qualified [snd_inst] stamp
; (snd_req_inst). Verbs 0/2/4 stay UI-callback-only - the open busy check
; and the act=1 publish are many IF=1 instructions apart.
;
; RING MODE (SPEC.md 34.5; verb 0, AH bit 0 = SND_OPENF_RING): the same
; total/fed/consumed become free-running 16-bit counters, the physical
; offset of stream byte n is str_off + (n & sbl_rmask), fills are whole
; 2048-byte halves only and never pad, and the feed bounds are the two
; subtractions of SPEC.md 20.3 verb 1. What it buys: endless playback out
; of a small grant with no close+reopen seam - a worker mixes, verb-6
; stages at ringbase + (total & rmask), and verb-1 feeds, forever.
;
; Recording (SPEC.md 34.6, Phase 5) is the mirror image on the same stream
; record: verb 4 opens an input stream (DSP 24h single-cycle / 2Ch
; auto-init per the version gate, DMA modes 45h/55h) capturing into the
; 8KB record ring at SND_SEG:0x1000 (2 x 4KB halves); a transient kernel
; DRAIN task moves completed ring halves into the caller's grant - in
; act+gen-guarded IF=0 chunks, the teardown fence (SPEC.md 34.6) - until
; its stated capacity fills, then stops the DSP - the stream reads paused(1)
; with DX = capacity, the input mirror of data exhaustion. The ISR's input
; leg flags captured halves and, if the drain starved (the half it must
; capture into next is still un-drained), pauses input - bounded loss and
; a visible status, never silent overwrite. Half-duplex with playback is
; the ROUTER'S owner record: one stream record with a direction byte, so
; open-in while an out-stream is open (and vice versa) is AX = 1 busy by
; construction. Consumers read captured bytes via the verb-5 staging copy
; (grant -> caller DS:DI - the verb-6 idiom in reverse); verb 1 feed on an
; input stream is err 7 (a record stream has no valid length to extend).
; The snd_tick watchdog covers input identically: block IRQs that stop
; arriving halt the stream as ended(2).
;
; ...OR INTO THE CALLER'S OWN RING (SPEC.md 34.6.4, verb 4 with
; SND_OPENF_EXT): the 8237's auto-init cycle IS the package's ring, there is
; no record ring, no drain task and no grant, and the block IRQ only counts
; the block and writes the count into the package's SND_EXT_CONS word. It
; never pauses for an overrun: the reader owns the ring and its own lag.
;
; Known bound, recorded: on single-cycle DSPs the re-arm programs the 8237
; from the ISR, and the 8237's byte-pair flip-flop is shared with the BIOS's
; channel-2 programming inside int 13h - a floppy read concurrent with a
; single-cycle stream can interleave the pairs. Auto-init hardware (every
; DSP >= 2.00, the QEMU-verified path) never programs DMA from the ISR and
; has no such window. The single-cycle branch is 86Box/real-hardware work
; (SPEC.md 34.5's pinned fallback covers refusing < 2.00 if it fails there).
; The same window is why a DIRECT ring's block IRQ reads the 8237's count
; (SPEC.md 34.5.2.1) on kern_mega only: there the line is masked across every
; BIOS call. On a real-mode kernel it interrupted the ST11M BIOS v2.0's
; channel-3 pairs, which run with IF = 1, and the disk's DMA landed wrong
; (SPEC.md 34.5.2.2).
; =============================================================================

; --- geometry and states -----------------------------------------------------
SBL_HALF     equ 2048           ; double-buffer half size (SPEC.md 2.2)
SBL_RHALF    equ 2048           ; a record ring's default BLOCK: the
                                ; external ring's block is this >> AH bits
                                ; 6-7 (SPEC.md 34.6.4), and the capture
                                ; watchdog is sized for it
SBL_DMASZ    equ 0x2000         ; the DMA-visible claim: the playback double
                                ; buffer, 8KB - was 12KB. THE ONLY PART
                                ; THE 8237 ADDRESSES, and so the only part
                                ; that has to obey its 64KB page rule, which
                                ; a smaller claim is strictly easier to place
                                ; against. The wide-rate double buffer is
                                ; 2 x 4KB and so fills this exactly. A
                                ; record stream claims none of it: it is
                                ; the caller's ring (SPEC.md 34.6.4)
SBL_POOLKB   equ 20             ; the staging pool's CEILING, in KB: a
                                ; SEPARATE claim taken on the first grant and
                                ; released with the last (SPEC.md 51.4). Grant
                                ; offsets are relative to ITS base. It is sized
                                ; to what the first grant asks for (SPEC.md
                                ; 34.6.3) and grows toward this - it used to
                                ; take all 20KB whatever the ask, so a Tracker
                                ; playing an 8KB ring held 12KB for nothing
SBL_PLAYKB   equ 16             ; what the driver holds while it does its
                                ; JOB, playing - the 16KB ring Tracker and
                                ; Audio both ask for, played in place
                                ; (SPEC.md 34.5.2), so it is the pool and
                                ; nothing else. The Drivers page prices it
                                ; (DRVM_SND); recording adds the 8KB buffer
SBL_POOLMIN  equ 4              ; the smallest pool worth holding: a tiny
                                ; first grant still leaves room for a scratch
                                ; one beside it (sbtest's verb 5/6 round trip)
%if SBL_POOLMIN > SBL_POOLKB
  %error "SBL_POOLMIN above the pool's ceiling"
%endif
SBL_POOLMAX  equ 0xD000         ; the biggest grant the offset arithmetic can
                                ; express. The live bound is [sbl_poolsz],
                                ; which is 0 until the pool is claimed
SBL_GMAX     equ 8              ; staging-grant records
; SBL_MOVS - the copy every pool/ring move uses: WORDS, then the odd byte.
; `rep movsw` is 13.3 clocks a byte on an 8088 (PERFORMANCE.md Set 117.2)
; against `rep movsb`'s 17,
; and these copies are two passes over every byte a stream plays - 8.3% of a
; 4.77 MHz machine at 11 kHz by sample, and each is inside a cli window that
; gets shorter by the same factor. In: CX bytes, DS:SI -> ES:DI, DF = 0.
; Out: CX = 0, SI/DI advanced as `rep movsb` would. Flags: CF, not preserved.
%macro SBL_MOVS 0
    shr cx, 1
    rep movsw
    adc cx, cx                  ; the odd byte: CX is 0 here, so it is CF
    rep movsb
%endmacro

SBL_DCHUNK   equ 512            ; drain-copy chunk: one act+gen-guarded
                                ; IF=0 write unit (SPEC.md 34.6, ~2ms of
                                ; rep movsb on a 4.77MHz 8088)

; --- derived from the geometry above, and that is the whole point ------------
; The watchdog fires at 2 block periods + 3 ticks, so its dividend is
; 2 * block * 18.2 - three magic numbers (74,547 / 149,094 / 149,095) that
; were computed by hand and had no link to the constants they came from. A
; block size changed without them is a watchdog that fires at the wrong time
; and says nothing about it, which is the failure this whole block exists to
; make impossible. 182/10 keeps NASM's integer division on the value the
; original three were derived from.
SBL_WD_OUT   equ (2 * SBL_HALF * 182) / 10        ; legacy playback
SBL_WD_WIDE  equ (2 * (2*SBL_HALF) * 182) / 10    ; wide-rate playback
SBL_WD_IN    equ (2 * SBL_RHALF * 182) / 10       ; capture

; --- and the layout rules the comments used to state and nothing enforced ----
; A resize that breaks one of these would break it silently, so they are
; assembly-time failures rather than prose.
%if 2 * (2 * SBL_HALF) > SBL_DMASZ
  %error "a wide-rate double buffer does not fit SBL_DMASZ"
%endif
%if SBL_WD_WIDE != 2 * SBL_WD_OUT
  %error "the wide watchdog is no longer twice the legacy one - sbl_v_open's .wdcalc shifts"
%endif
%if ((SBL_HALF & 0xFF) != 0) || (((2*SBL_HALF) >> 8) == (SBL_HALF >> 8))
  %error "sbl_v_open's .wdcalc tells the two halves apart by their high byte"
%endif

SBL_ST_PLAY  equ 0              ; stream states (verb 3, SPEC.md 20.3):
                                ;   out = playing, in = recording
SBL_ST_UNDER equ 1              ;   out = underrun-paused (resumable by
                                ;   feed); in = paused (grant capacity
                                ;   full, or the drain task starved)
SBL_ST_END   equ 2              ;   stopped by the snd_tick watchdog
%if SBL_ST_PLAY != 0 || SBL_ST_UNDER != 1 || SND_OPENF_RING != 1
  %error "the record stores PLAY as a zero register and RING as a 0/1 byte"
%endif

SBL_POLLS    equ 4096           ; DSP handshake poll budget (bounded even
                                ; from ISR context: ~4-8ms of ISA reads)

; --- detection tables (.text data - far code reads them through DS) ----------

sbl_hpage:    db 0x8B, 0x89, 0x8A   ; DMA 5/6/7's page registers (34.5.5)
; =============================================================================
; DSP handshake primitives (.text - ISR-adjacent, SPEC.md 34.7). Every poll
; carries a timeout (SPEC.md 34.5, binding).
; =============================================================================

; -----------------------------------------------------------------------------
; sbl_tc_out - DSP 40h and [sbl_tc]: the time constant, both starts' first
; command (sbl_hw_start's legacy regime, sbl_hw_start_in). FALLS INTO
; sbl_dsp_wr with the second byte, so CF is that write's; AL clobbered
; -----------------------------------------------------------------------------
sbl_tc_out:
    mov al, 0x40                ; time constant
    call sbl_dsp_wr
    mov al, [sbl_tc]
                                ; FALLS THROUGH
; -----------------------------------------------------------------------------
; sbl_dsp_wr - write one byte to the DSP command/data port
; in:       AL = byte; [sbl_base] set
; out:      CF = 1 the DSP never went ready (timeout)
; clobbers: nothing else (flags)
;
; The FIRST status read is taken alone: a DSP is ready at once nearly every
; time (an XT's next write is tens of microseconds away), and then the poll
; budget's register is never touched - no CX bank, no load. The loop after it
; reads the SBL_POLLS - 1 the budget has left, so a DSP that never goes
; ready is asked exactly as often as it was. Every DSP byte comes through
; here: the single-cycle ISR's re-arm sends three.
; -----------------------------------------------------------------------------
sbl_dsp_wr:
    push ax
    push dx
    mov ah, al                  ; park the byte
    mov dx, [sbl_base]
    add dx, 0x0C                ; 2xCh: write-buffer status
    in al, dx
    test al, 0x80               ; bit 7 clear = ready for a write
    jnz .busy
.ok:                            ; (CF = 0: the TEST cleared it)
    SDG_DSPHOOK 0
    mov al, ah
    out dx, al                  ; 2xCh is also the write port
.out:
    pop dx
    pop ax
    ret
.busy:
    push cx
    mov cx, SBL_POLLS - 1
.poll:
    in al, dx
    test al, 0x80
    jz .okc
    loop .poll
    pop cx
    SDG_DSPHOOK 1               ; snddiag.inc: the debug disk's log (nothing
    stc                         ; in a shipped build)
    jmp short .out
.okc:
    pop cx
    jmp short .ok

; =============================================================================
; Selected 8-bit DMA channel + DSP transfer control (.text)
; =============================================================================

; -----------------------------------------------------------------------------
; sbl_arm_half - program a single-cycle transfer of one half (DSP < 2.00)
;
; in:       AL = half (0/1); rate already set via 40h
; out:      nothing
; clobbers: nothing (flags)
;
; The DMA byte pairs run under pushf/cli (the 8237 flip-flop is shared
; state); the DSP 14h + length writes are bounded polls. Called from verb-0
; start and from sbl_isr's re-arm branch - the ~40-instruction audible-gap
; mitigation on 1.x DSPs (SPEC.md 34.5), so its every cycle is a gap's.
; -----------------------------------------------------------------------------
sbl_arm_half:
    push ax
    push bx
    push cx
    neg al                      ; AX = half * SBL_HALF: the offset INSIDE
    cbw                         ; our buffer. A half is 0 or 1, so 0 or
    and ax, SBL_HALF            ; FFFFh masked by the stride, with no branch
                                ; - DERIVED, so a change to the geometry
                                ; cannot leave it behind
    add ax, [sbl_dmaoff]        ; ...and this is where that buffer sits in
                                ; its 8237 page, computed at its claim
                                ; (sbl_dma_get). Nothing is doubled - address
                                ; doubling is a 16-bit-channel concept the XT
                                ; does not have
    mov bx, SBL_HALF-1
    mov cl, 0x49
    mov ch, [sbl_page]
    call sbl_dma_auto           ; (keeps DX and AH)
    mov al, 0x14                ; DSP 14h, 8-bit single-cycle out, then the
    call sbl_dsp_wr             ; length
    mov al, (SBL_HALF-1) & 0xFF
    call sbl_dsp_wr
    mov al, (SBL_HALF-1) >> 8
    call sbl_dsp_wr
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_hw_start - program the card and start the opened stream's playback
;
; in:       [sbl_tc], [sbl_auto], the double buffer filled; task context
; out:      nothing
; clobbers: nothing (flags)
;
; Time constant (40h), speaker on (D1h), then the mode split: auto-init
; programs the DMA once for the whole cycle (59h) plus the DSP block size
; (48h, one half) and 1Ch; single-cycle arms half 0 (SPEC.md 34.5). The
; cycle is [sbl_xoff]/[sbl_xpage]/[sbl_xcnt]: the double buffer, or - a
; DIRECT stream (SPEC.md 34.5.2) - the package's own ring in the pool.
; -----------------------------------------------------------------------------
sbl_hw_start:
    push ax
    push bx
    push cx
    cmp byte [sbl_wide], 0      ; the wide-rate regime (SPEC.md 34.5, DSP
    je .tc                      ; >= 4.00): 41h takes the rate in Hz,
    mov bx, [sbl_rate]          ; big-endian, in place of the TC
    xchg bl, bh
    mov al, 0x41
    call sbl_dsp_wr3
    jmp short .spk
.tc:
    call sbl_tc_out             ; 40h and the time constant
.spk:
    mov al, 0xD1                ; speaker (DAC) on
    call sbl_dsp_wr
    cmp byte [sbl_auto], 0
    je .single
    cmp byte [sbl_wide], 0      ; an SB Pro STEREO stream (SPEC.md 34.5.5):
    jne .dma                    ; the mixer's stereo switch, then the one-byte
    test byte [sbl_fmt], SND_FMT_STEREO ; primer that puts the first byte on
    jz .dma                     ; the left. An SB16 stereo stream is wide and
    call sbl_pro_st             ; says it in its mode byte instead
.dma:
    mov ax, [sbl_xoff]          ; the cycle: the double buffer's 2*half, or
    mov bx, [sbl_xcnt]          ; a DIRECT ring's RL (SPEC.md 34.5.2); verb 0
    mov cl, 0x59                ; set all three. Auto-init, read (the channel
                                ; is sbl_dma_auto's: 59h on 1, 5Bh on 3)
    mov ch, [sbl_xpage]
    test byte [sbl_fmt], SND_FMT_16
    jz .dma8
    call sbl_hdma_auto          ; ...or the 16-bit channel (SPEC.md 34.5.5)
    jmp short .dmad
.dma8:
    call sbl_dma_auto
.dmad:
    mov bx, [sbl_half]          ; BX = DSP block length - 1
    dec bx
    cmp byte [sbl_wide], 0      ; (wide and high-speed never both: verb 0
    jne .wide                   ; sets one of the two, or neither)
    mov ah, 0x1C                ; the 48h regime: block size (one half - 1)
    cmp byte [sbl_hisp], 0      ; then ONE start byte, and that byte is the
    je .block                   ; whole difference between legacy auto-init
    mov ah, 0x90                ; (1Ch) and SB Pro high-speed (90h). After
                                ; 90h the DSP takes NO command until a reset
                                ; - so sbl_halt masks the 8237 and
                                ; sbl_stop_stream resets, never D0h/DAh
.block:
    mov al, 0x48                ; DSP block size = one half
    call sbl_dsp_wr3
    cmp byte [sbl_adpcm], 0     ; ...or 7Dh, auto-init 4-bit ADPCM with its
    je .start                   ; reference byte (SPEC.md 34.5.3), which
    mov ah, 0x7D                ; only the legacy regime on a DSP < 4.00
                                ; reaches (the open refuses it otherwise)
.start:
    mov al, ah                  ; 1Ch legacy / 90h high-speed / 7Dh ADPCM4
    call sbl_dsp_wr
    jmp short .out
.wide:
    mov ah, [sbl_fmt]           ; wide start: C6h, mode 00h (8-bit mono
    mov al, 0xC6                ; unsigned), block length - 1 lo/hi. A
    test ah, SND_FMT_16         ; format (SPEC.md 34.5.5) is B6h for 16 bits,
    jz .w8                      ; whose length counts WORDS, and a mode of
    mov al, 0xB6                ; 20h stereo | 10h signed: fmt x 8 puts 16-bit
    shr bx, 1                   ; on 10h and stereo on 08h, which + 18h moves
.w8:                            ; to 20h. Mono 8-bit sends the same four
    call sbl_dsp_wr             ; bytes it always did
    mov al, ah
    mov cl, 3
    shl al, cl
    test al, 0x08
    jz .wm
    add al, 0x18
.wm:
    call sbl_dsp_wr3
    jmp short .out
.single:
    mov al, 0
    call sbl_arm_half           ; half 0 (always 2KB: a DSP < 2.00 can
                                ; never open wide); the ISR re-arms
.out:
    pop cx
    pop bx
    pop ax
    ret
; -----------------------------------------------------------------------------
; sbl_hw_start_in - program the card and start the opened stream's capture
;
; in:       [sbl_tc], [sbl_xoff]/[sbl_xpage]/[sbl_rmask]/[sbl_half]; task
;           context
; out:      nothing
; clobbers: nothing (flags)
;
; The input mirror of sbl_hw_start: speaker (DAC) OFF first - a live DAC
; feeds the output back into the capture path on real hardware - then the
; time constant, then one auto-init write cycle (55h) over the caller's
; whole ring, the DSP block size (48h) and 2Ch. There is no other capture:
; a record stream is the external ring and auto-init (SPEC.md 34.6.4).
; -----------------------------------------------------------------------------
sbl_hw_start_in:
    push ax
    push bx
    push cx
    mov al, 0xD3                ; speaker (DAC) off for the capture path
    call sbl_dsp_wr
    call sbl_tc_out             ; 40h and the time constant
    mov ax, [sbl_xoff]          ; the caller's ring, where verb 4 found it
    mov bx, [sbl_rmask]         ; (SPEC.md 34.6.4): count RL - 1
    mov ch, [sbl_xpage]
    mov cl, 0x55                ; auto-init, write (card -> memory); the
                                ; channel bits are sbl_dma_auto's
    call sbl_dma_auto
    mov bx, [sbl_half]          ; ...and its block
    dec bx
    mov al, 0x48
    call sbl_dsp_wr3
    mov al, 0x2C                ; auto-init 8-bit DMA input
    call sbl_dsp_wr
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_dma_auto - program the selected 8-bit DMA channel: both starts'
;                one recipe (SPEC.md 34.5, binding)
; in:       AX = the address inside the page, BX = the count - 1, CL = the
;           mode byte FOR CHANNEL 1 (59h playback, 55h capture, 49h single:
;           every caller's ends in 01, the lab's forced so), CH = the page
; out:      nothing; clobbers AL (flags)
;
; Mask, flip-flop, address lo/hi, flip-flop, count lo/hi, mode, page, unmask,
; under one pushf/cli: the flip-flop is shared state. Called from task
; context at a start, or from the single-cycle ISR re-arm (sbl_arm_half).
; The mode byte's channel bits are OR'd with the selected channel: 01 | 1
; is 1 and 01 | 3 is 3, so no mask is owed first.
; -----------------------------------------------------------------------------
sbl_dma_auto:
    push dx
    pushf
    cli
    xchg ax, dx                 ; DX = the address while AL masks
    mov al, [sbl_dma]
    or al, 4
    out 0x0A, al                ; mask the selected 8-bit channel
    out 0x0C, al                ; flip-flop clear (any value)
    xchg ax, dx                 ; AX = the address again (AH is the caller's)
    mov dx, [sbl_dmaport]       ; (a word: its high byte is 0)
    out dx, al                 ; address lo
    mov al, ah
    out dx, al                 ; address hi
    inc dx                     ; count = address port + 1
    out 0x0C, al
    mov al, bl
    out dx, al
    mov al, bh
    out dx, al
    mov al, cl
    or al, [sbl_dma]            ; direction/auto-init plus channel
    out 0x0B, al
    mov dl, [sbl_pageport]
    mov al, ch
    out dx, al
    mov al, [sbl_dma]
    or al, [sbl_drqmask]        ; PicoMEM may keep the hardware DMA masked
    out 0x0A, al
    popf
    pop dx
    ret

; -----------------------------------------------------------------------------
; sbl_hdma_auto - sbl_dma_auto for the 16-BIT channel [sbl_hdma] (SPEC.md
;                 34.5.5): the second 8237, at C0h-DFh, which counts words
; in:       AX = the cycle's BYTE address inside its 64KB page, even; BX =
;           its byte count - 1 (odd); CH = the page. CL is not read: the
;           mode is 58h + the channel, auto-init, read, like 59h on channel 1
; out:      nothing; clobbers nothing (flags)
;
; The controller addresses WORDS: the address register is the physical
; address shifted right one, so its bit 15 is A16 - the page's bit 0, which
; the page register then ignores - and the count is words - 1, which is the
; odd byte count - 1 shifted right one. A cycle inside one 64KB page is inside
; one 128KB block, so the 16-bit channel's boundary needs nothing more.
; -----------------------------------------------------------------------------
sbl_hdma_auto:
    push ax
    push bx
    push cx
    push dx
    push si
    shr bx, 1
    mov si, bx                  ; SI = words - 1
    mov bl, ch                  ; BL = the page, for the page register
    shr ch, 1                   ; CF = A16...
    rcr ax, 1                   ; ...into bit 15 of the word address
    mov cl, [sbl_hdma]
    and cx, 3                   ; CX = the channel's index on its 8237 (1..3)
    pushf
    cli
    push ax
    mov al, [sbl_hdma]          ; its index | 4, which for 5, 6 and 7 IS the
    out 0xD4, al                ; channel number: mask it
    out 0xD8, al                ; flip-flop clear (any value)
    mov dx, cx
    shl dl, 1
    shl dl, 1
    add dl, 0xC0                ; C4h/C8h/CCh: its address register (DH = 0:
    pop ax                      ; CH was)
    out dx, al                  ; address lo
    mov al, ah
    out dx, al                  ; address hi
    inc dx
    inc dx                      ; C6h/CAh/CEh: its count register
    mov ax, si
    out dx, al                  ; count lo
    mov al, ah
    out dx, al                  ; count hi
    mov al, cl
    or al, 0x58                 ; single, auto-init, read (memory -> card)
    out 0xD6, al
    mov al, bl                  ; the page
    mov bx, cx
    mov dl, [sbl_hpage+bx-1]    ; 8Bh/89h/8Ah (DH is still 0)
    out dx, al
    mov al, cl
    out 0xD4, al                ; unmask
    popf
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- SBL_PRO: MIXER-ONLY (SPEC.md 34.15.1) ------------------------------
; An SB Pro stereo stream's open and close: the only code in this file that
; touches the CT1345, and reached only through a stream verb 11 accepted as
; stereo - which it does only against SND_CAP_STEREO, which snd_sb_pub gives
; a DSP 3.xx only with [mix_kind] = 2. So it lives in the MIXER's run (sound.asm
; expands it after mixer.inc, between snd_keep and snd_keepmix) and a machine
; with no mixer hands it back with the rest. sbl_hw_start and sbl_stop_stream
; are its two doors, and t_sndonce names them.
%macro SBL_PRO 0
; -----------------------------------------------------------------------------
; sbl_pro_st - an SB Pro STEREO stream's two preliminaries (SPEC.md 34.5.5)
; in:  the TC already sent; [sbl_xoff]/[sbl_xpage] = the cycle; IF = 1, and
;      [sbl_expect] = 1 (verb 0 armed it)
; out: nothing; [sbl_m0e] = mixer 0Eh as it was, [sbl_pst] = 1. Clobbers
;      nothing (flags)
;
; Mixer 0Eh's stereo switch (bit 1) and output-filter bypass (bit 5), then
; ONE byte single-cycle - the ring's own first, 14h with length 0 - so the
; DSP's left/right toggle starts on the left. Nobody EXPECTS its IRQ: the
; ISR's spurious leg acknowledges it when [sbl_prime] says so, and this waits
; for that at most three ticks. A card that never raises it is acknowledged
; here instead, so the first block's IRQ still finds the line free.
; -----------------------------------------------------------------------------
sbl_pro_st:
    push ax
    push bx
    push cx
    push dx
    mov ah, 0x0E
    pushf
    cli
    call mix_rd
    mov [sbl_m0e], al
    or al, 0x22                 ; stereo, filter OFF
    call mix_wr
    popf
    mov byte [sbl_pst], 1       ; ...and close puts the byte back
    mov byte [sbl_expect], 0    ; the primer's IRQ is not a block's
    mov byte [sbl_prime], 1
    mov ax, [sbl_xoff]
    xor bx, bx                  ; one byte: count 0
    mov cl, 0x49                ; single-cycle, read (channel: sbl_dma_auto)
    mov ch, [sbl_xpage]
    call sbl_dma_auto
    mov al, 0x14                ; 8-bit single-cycle out, length 0 (1 byte)
    call sbl_dsp_wr3            ; (BX = 0: both length bytes)
    call OSAPI_GET_TICKS
    mov bx, ax
.wait:
    cmp byte [sbl_prime], 0
    je .done
    call OSAPI_GET_TICKS
    sub ax, bx
    cmp ax, 3
    jb .wait
    mov dx, [sbl_ackp]          ; never came: acknowledge it ourselves
    in al, dx
    mov byte [sbl_prime], 0
.done:
    mov byte [sbl_expect], 1
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; sbl_pro_end - mixer 0Eh back to the byte sbl_pro_st found, at an SB Pro
; stereo stream's close (sbl_stop_stream, behind [sbl_pst]). Clobbers AX
sbl_pro_end:
    mov byte [sbl_pst], 0
    mov ah, 0x0E
    mov al, [sbl_m0e]
    pushf                       ; (an index/data pair: the volume popup's
    cli                         ; writes must not land between the two)
    call mix_wr
    popf
    ret
sbl_m0e:      db 0              ; mixer 0Eh as sbl_pro_st found it
%endmacro

; sbl_dsp_wr3 - AL, then BL, then BH, to the DSP: a command and its 16-bit
; operand low byte first. Every register preserved (flags not)
sbl_dsp_wr3:
    push ax
    call sbl_dsp_wr
    mov al, bl
    call sbl_dsp_wr
    mov al, bh
    call sbl_dsp_wr
    pop ax
    ret
; -----------------------------------------------------------------------------
; sbl_halt - pause DSP DMA requests (D0h, bounded write-poll)
; in/out: nothing; clobbers nothing (flags)
;
; High-speed (SB Pro, SPEC.md 34.5): the DSP ignores D0h once 90h has run, so
; mask the selected channel at the 8237 instead - one OUT, ISR-safe.
; The DSP sees its requests dry up. sbl_go_on unmasks; the transfer picks up from the
; 8237's live address/count with the DSP never having left high-speed mode.
; -----------------------------------------------------------------------------
sbl_halt:
    push ax
    cmp byte [sbl_hisp], 0
    je .cmd
    mov al, [sbl_dma]
    or al, 4                   ; mask the selected 8-bit channel
    out 0x0A, al
    pop ax
    ret
.cmd:
    mov al, 0xD0
    test byte [sbl_fmt], SND_FMT_16
    jz .c8
    mov al, 0xD5                ; ...the 16-bit side's own (SPEC.md 34.5.5)
.c8:
    call sbl_dsp_wr
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_resume - take a paused stream back to PLAYING and restart the card
; in:  a paused stream, IF = 0 - the caller's own window, which has verified
;      act and generation first (SPEC.md 34.3)
; out: nothing; clobbers AX (flags)
;
; The one body behind the three resumes - verb 1 (a DIRECT stream fed again),
; the refill task and the drain task: flags, expectation and watchdog, then
; sbl_go_on. The expectation is armed BEFORE the card restarts, for the
; first-IRQ race sbl_v_open describes.
; -----------------------------------------------------------------------------
sbl_resume:
    xor ax, ax
    mov [sbl_paused], al
    mov [sbl_str_state], al     ; SBL_ST_PLAY
%ifdef PICOMEM
    mov byte [pm_rchk], PM_RCHK ; pm_runaway asks again (SPEC.md 34.10.5)
%endif
    inc ax
    mov [sbl_expect], al
    mov ax, [sbl_wd_rst]
    mov [sbl_wd], ax
    ; FALLS THROUGH into sbl_go_on

; -----------------------------------------------------------------------------
; sbl_go_on - continue a paused stream: D4h on auto-init hardware, a fresh
;             half arm on single-cycle (nothing was in flight there)
; in:  [sbl_play] = the half to sound (or capture into) next; [sbl_str_dir]
; out: nothing; clobbers nothing (flags)
; -----------------------------------------------------------------------------
sbl_go_on:
    push ax
    cmp byte [sbl_hisp], 0
    je .noths
    mov al, [sbl_dma]          ; high-speed: unmask our channel (the DSP
    or al, [sbl_drqmask]       ; never left high-speed mode - no D4h; still
    out 0x0A, al               ; masked where DRQ1 runs free)
    jmp .out
.noths:
    cmp byte [sbl_auto], 0
    je .single
    mov al, 0xD4                ; continue 8-bit DMA, either direction...
    test byte [sbl_fmt], SND_FMT_16
    jz .c8
    mov al, 0xD6                ; ...or 16-bit (SPEC.md 34.5.5)
.c8:
    call sbl_dsp_wr
    jmp .out
.single:                        ; (playback only: a record stream is
    mov al, [sbl_play]          ; auto-init, SPEC.md 34.6)
    call sbl_arm_half
.out:
    pop ax
    ret

; =============================================================================
; sbl_isr - the SB block-IRQ handler (SPEC.md 34.5, binding)
;
; mou_isr discipline: push used regs + DS + ES, DS = the DRIVER's own
; segment (CS - this ISR lives in a loaded image, not the kernel), IF=0
; throughout, no BIOS, never sti, own EOI (out 20h, 20h - the BIOS does not
; handle this IRQ). Never touches VGA, gfx_lock or the switch path.
;
; Guard first: the interrupt is SB's only if sbl_expect is set AND 2xEh
; bit 7 confirms - and that confirm read IS the SB-side ACK. An unexpected
; IRQ on line 7 may be either spurious (the 8259 sets no ISR bit) or REAL
; (an SB on line 7 - the factory default - e.g. a block IRQ latched just
; before a close): the 8259's in-service register decides (OCW3 0Bh, then
; read 20h) - ISR bit 7 set is EOId, clear irets with no EOI. A non-7
; stray is always EOId, because a real unacknowledged ISR bit would block
; its whole priority level forever (a non-specific EOI from a higher-
; priority handler always retires the higher bit, never this one).
;
; Then the half-swap: consumed += one block (capped at the valid length),
; the finished half is invalidated and left for the refill task, the
; watchdog rewinds. If the next half was refilled: auto-init hardware needs
; nothing, single-cycle re-arms it (sbl_arm_half). If it was NOT refilled -
; data ran out or the refill task starved - pause (D0h on auto-init; a
; single-cycle DSP simply is not re-armed), bump sbl_under, mark the
; stream underrun-paused and stop expecting IRQs; the refill task resumes
; with sbl_go_on once data reappears (SPEC.md 34.5, the underrun contract).
; =============================================================================
; SBL_DSCS reg16, reg8low - DS = this image's DATA segment, derived from CS
; at the moment of the interrupt. On every real-mode kernel that is CS itself
; (`push cs / pop ds`'s value: a heap claim is 512-aligned, so bit 2 is clear,
; and an image COLDHMA placed in the HMA - F400h and up, PARAGRAPH-granular, so
; bit 2 is anything - is caught first by the F000h test); on kern_mega CS is
; the CODE half of the image's allocator pair, wherever it lies, and the data
; half is CS + 8 (KERN-MEGA-MEMORY-PLAN MC7.4; until MC7 an image below 1MB
; ran through a static LDT alias, (S >> 2) | 4, which is gone). DERIVED
; and never banked: the compactor may move a hooked, idle image and rewrite the
; IRQ vectors to follow it (SPEC.md 66.6.3.1) without telling the driver, so a
; segment banked at the hook would send the next block's ISR into freed memory
; (KERN-MEGA-PLAN 10.3 item 57's correction). Clobbers reg16 and flags
%macro SBL_DSCS 2
    mov %1, cs
    cmp %1, 0xF000              ; the HMA (SPEC.md 2.10.8): a paragraph, never
    jae %%rm                    ; a selector - kern_mega's stop below 4000h
    test %2, 4
    jz %%rm
    add %1, 8                   ; kern_mega: every image runs in an allocator
%%rm:                           ; PAIR, whose data half is the code half + 8
    mov ds, %1                  ; (KERN-MEGA-MEMORY-PLAN MC7.4)
%endmacro

sbl_isr:
    push ax
    push bx
    push dx
    push ds
    push es
    SBL_DSCS ax, al             ; DS = OUR segment: an ISR that lives in a
    cld                         ; driver has to point DS at itself, and every
                                ; byte it touches below is ours (SPEC.md 51.2)

    cmp byte [sbl_expect], 0 ; the spurious guard (SPEC.md 34.5, binding)
    je .spur
    mov dx, [sbl_ackp]          ; 2xEh, or 2xFh while a 16-bit stream is open
    in al, dx                   ; (SPEC.md 34.5.5) - the mandatory ACK, and
    SDG_ISRHOOK                 ; ONLY that (snddiag.inc counts it):
                                ; bit 7 is "response byte waiting", which a
                                ; block IRQ never sets on real DSPs/86Box
                                ; (SPEC.md 34.5; gating on it wedged every
                                ; stream outside QEMU)
    mov ax, [sbl_wd_rst]        ; the block IRQ arrived: rewind the watchdog.
    mov [sbl_wd], ax            ; ONCE, for all three paths below - each of
                                ; them did it, and nothing between here and
                                ; there reads it (IF=0 throughout)
    cmp byte [sbl_str_dir], 0   ; input streams take the mirror half-swap
    jne .input
    cmp byte [sbl_direct], 0    ; the card reads the package's own ring
    jne .direct                 ; (SPEC.md 34.5.2): no halves to swap

    mov ax, [sbl_half]          ; the mode's block size (SPEC.md 34.5 -
    cmp byte [sbl_ring_on], 0   ; wide streams play 4KB halves)
    je .lincons                 ; ring: counters are free-running and a
    add [sbl_consumed], ax      ; half only plays after being filled WHOLE
    jmp .consd                  ; (consumed+half <= fed <= total by
                                ; construction - SPEC.md 34.5), so no cap
.lincons:
    add ax, [sbl_consumed]      ; one block played (cap at the valid length:
                                ; the tail of the last half is silence pad)
    cmp ax, [sbl_total]
    jbe .cons
    mov ax, [sbl_total]
.cons:
    mov [sbl_consumed], ax
.consd:

    mov bl, [sbl_play]          ; the half that just finished...
    xor bh, bh
    mov [sbl_valid+bx], bh      ; ...needs a refill (BH = 0: a register
                                ; store, a byte shorter than the immediate)
    xor bl, 1
    mov [sbl_play], bl          ; the DSP is on the other half now

    cmp [sbl_valid+bx], bh      ; was the next half ever refilled?
    je .under
    cmp byte [sbl_auto], 0      ; yes: auto-init needs nothing; single-cycle
    jne .eoi                    ; re-arms for the half now sounding
    mov al, bl
    call sbl_arm_half
    jmp .eoi

                                ; THE LAYOUT FOLLOWS THE COMMON PATH (kernel
                                ; size pass 11): .input sits straight after
                                ; the output body and falls into .eoi, so
                                ; `jne .input` is SHORT - it was a relaxed
                                ; 5-byte pair whose skip every playback block
                                ; IRQ took, 12 cycles - and .direct and .under
                                ; follow .done, jumping back up to it. No path
                                ; takes a jump it did not take before. `je
                                ; .spur` stays a relaxed pair: moving .spur up
                                ; as well pushes .direct out of short range
.input:                         ; THE RECORD RING (SPEC.md 34.6.4): one
    mov ax, [sbl_half]          ; block captured, and the DMA has gone on
    add ax, [sbl_consumed]      ; into the next by itself. Count it and
    mov [sbl_consumed], ax      ; publish the count in the caller's word -
    les bx, [sbl_extctl]        ; and NOTHING ELSE: no flag, no pause. The
    mov [es:bx+SND_EXT_CONS], ax    ; reader owns the ring and judges its
                                ; own lag; the card never waits for it.
                                ; Falls into .eoi

.eoi:                           ; own EOI - nothing chains behind us. ONE
    mov al, 0x20                ; copy, the stray's below included: every
    out 0x20, al                ; path that EOIs falls or jumps here
.done:
    pop es
    pop ds
    pop dx
    pop bx
    pop ax
    iret

.direct:                        ; DIRECT (SPEC.md 34.5.2): the blocks of the
    push cx                     ; ring played, and the DMA has already gone on
    mov ax, [sbl_half]          ; into the next - ONE an IRQ, unless the line
    cmp byte [sbl_dpm], 0       ; is masked across BIOS calls (kern_mega):
    je .dblk                    ; only there may an ISR touch the 8237's
                                ; flip-flop (SPEC.md 34.5.2.2) - a disk ROM
                                ; that programs its channel with IF = 1 is
                                ; misprogrammed by the clear below
    call sbl_dleft              ; HOW MANY is the 8237's to
    mov bx, [sbl_rmask]         ; say, not this IRQ's (SPEC.md 34.5.2.1): a
    lea ax, [bx+1]              ; block end that came while the line was
    sub ax, cx                  ; masked - kern_mega's reflected int 13h,
    and ax, bx                  ; a long cli - latched the SAME edge as the
    xchg ax, [sbl_dpos]         ; next, and counting one an IRQ lost it for
    cmp ax, [sbl_dpos]          ; good. AX = the offset the chip reads next;
    mov ax, [sbl_half]          ; a count that has not moved since the last
    je .dblk                    ; IRQ is no count at all: one block, as ever
    mov ax, [sbl_dpos]
    mov cx, [sbl_consumed]      ; ...else the whole blocks it is past
    and cx, bx                  ; consumed's own offset, the one it started
    sub ax, cx                  ; the finished block at
    and ax, bx
    inc bx
    dec bh                      ; past it by RL - 256 or more is BEHIND it -
    cmp ax, bx                  ; a count read ahead of the 128-byte copy
    jb .dfl                     ; that moves it (a PicoMEM 1.x), with room
    xor ax, ax                  ; to spare - and nothing
.dfl:
    mov cx, [sbl_half]          ; (a power of two)
    neg cx
    and ax, cx                  ; 0 too: a block the count has not reached
.dblk:                          ; yet is the next IRQ's
    pop cx
    add [sbl_consumed], ax
    cmp byte [sbl_ext], 0       ; EXTERNAL (SPEC.md 34.5.3): the package's
    je .dfed                    ; total is ITS word and the consumed count is
    les bx, [sbl_extctl]        ; published back, so a producer that may call
    mov ax, [es:bx+SND_EXT_TOTAL]   ; nothing feeds by writing memory
    mov [sbl_total], ax
.dfed:                          ; whether that block was all fed. Same answer
                                ; as the double buffer's valid flag, asked of
    mov ax, [sbl_total]         ; the counters: total - consumed >= half. No
    sub ax, [sbl_consumed]      ; is the underrun contract below, word for
    mov dx, [sbl_rmask]         ; word, and verb 1 is what resumes it - there
    inc dx                      ; is no refill task to do it. A whole ring
    cmp ax, dx                  ; fed is verb 1's bound; MORE than the
    jbe .dpub                   ; ring is NEGATIVE: the chip passed the total
    add [sbl_consumed], ax      ; in a masked stretch, and what it played
    xor ax, ax                  ; past it was stale - consumed stops at the
.dpub:                          ; total, and the next IRQ's count takes it on
    cmp byte [sbl_ext], 0
    je .dchk
    push ax
    mov ax, [sbl_consumed]
    mov [es:bx+SND_EXT_CONS], ax
    pop ax
.dchk:
    cmp ax, [sbl_half]
    jae .eoi
.under:                         ; the underrun contract (SPEC.md 34.5)
    cmp byte [sbl_auto], 0
    je .nohalt                  ; single-cycle: nothing in flight to halt
    call sbl_halt               ; D0h, bounded write-poll
.nohalt:
    mov al, 1                   ; (AL: three register stores beat three
    mov [sbl_paused], al        ; immediate ones in bytes AND cycles)
    mov [sbl_str_state], al     ; SBL_ST_UNDER
    dec ax
    mov [sbl_expect], al
    inc word [sbl_under]
    jmp .eoi                    ; back up: .eoi sits after .input

.spur:
    SDG_LABHOOK                 ; snddiag.inc: a lab run's IRQ (nothing in a
    SDG_SPURHOOK                ; shipped build)
    cmp byte [sbl_irq], 7       ; line 7: real or spurious? only the 8259
    jne .prime                  ; knows - a REAL IRQ 7 (the SB's factory
    mov al, 0x0B                ; default line) sets ISR bit 7. OCW3: the
    out 0x20, al                ; next read of 0x20 returns the ISR
    in al, 0x20
    test al, 0x80               ; bit 7 clear = truly spurious: no EOI
    jz .done                    ; (SPEC.md 34.5, binding)
.prime:                         ; a real stray, any line: EOI or it wedges -
    cmp byte [sbl_prime], 0     ; and if it is the SB Pro stereo primer's
    je .eoi                     ; one byte (SPEC.md 34.5.5), expected by
    mov dx, [sbl_ackp]          ; nobody, ACK it SB-side (an 8-bit transfer,
    in al, dx                   ; so 2xEh) and tell verb 0, which is waiting
    mov byte [sbl_prime], 0     ; on this byte
    jmp .eoi

; =============================================================================
; The staging-grant allocator (SPEC.md 34.6): first-fit over the SND_SEG
; pool, occupancy derived from the records (the package-pool idiom), every
; grant stamped with the owning instance and force-freed at teardown.
; =============================================================================

; -----------------------------------------------------------------------------
; sbl_grant_alloc - claim CX bytes of the staging pool for an instance
;
; in:       CX = bytes (1..SBL_POOLMAX), DH = owning instance (0xFF kernel)
; out:      CF = 0, SI = grant offset in SND_SEG; CF = 1, AX = 7 bad size /
;           8 no space
; clobbers: nothing else (flags)
;
; The scan and the claim are one pushf/cli..popf unit so two tasks cannot
; both win the same bytes (the SPEC.md 34.3 single-window rule).
; -----------------------------------------------------------------------------
sbl_grant_alloc:
    push bx
    push di
    push bp                     ; BP = grown once already (a register: this
                                ; verb is ANY-TASK, so no shared byte)
    push si                     ; SI is only an output on success: the
                                ; refusals restore the caller's
    mov ax, cx                  ; 1..ceiling, one unsigned test: CX = 0
    dec ax                      ; wraps to 0FFFFh. Past the pool's ceiling
    cmp ax, SBL_POOLKB * 1024 - 1   ; no pool this driver will hold can take
    ja .e7                      ; it, so it is a bad size, not "no space"
    call sbl_pool_get           ; sized to THIS grant if it is the first
    jc .e8n                     ; (SPEC.md 34.6.3)
    xor bp, bp
.scan:
    pushf
    cli
    xor si, si                  ; SI = candidate base: offsets are relative
                                ; to the POOL's own claim now, not to the
                                ; DMA buffer it used to sit above
.rescan:
    mov ax, cx
    dec ax
    add ax, si                  ; AX = candidate's last byte
    jc .e8f                     ; ran off the top of the segment...
    cmp ax, [sbl_poolsz]        ; ...or off the top of the POOL we claimed
    jae .e8f
    xor bx, bx
.g:
    cmp word [sbl_gr_act+bx], 0
    je .next
    mov di, [sbl_gr_off+bx]
    add di, [sbl_gr_size+bx]
    dec di                      ; DI = this grant's last byte
    cmp di, si
    jb .next                    ; grant ends before the candidate: no clash
    cmp ax, [sbl_gr_off+bx]
    jb .next                    ; candidate ends before the grant: no clash
    mov si, di                  ; overlap: skip past this grant, rescan all
    inc si
    jz .e8f                     ; wrapped off 0xFFFF: pool exhausted
    jmp .rescan
.next:
    add bx, 2
    cmp bx, SBL_GMAX*2
    jb .g
    xor bx, bx                  ; fits at SI: find a free record
.f:
    cmp word [sbl_gr_act+bx], 0
    je .claim
    add bx, 2
    cmp bx, SBL_GMAX*2
    jb .f
    jmp .e8f                    ; every record in use
.claim:
    mov [sbl_gr_off+bx], si
    mov [sbl_gr_size+bx], cx
    mov al, dh                  ; in use, and whose: the owner in the low
    mov ah, 1                   ; byte, 1 in the high so the word is never 0
    mov [sbl_gr_act+bx], ax     ; (the kernel's own 0xFF included)
    popf
    pop ax                      ; discard the saved SI: the grant offset is
    clc                         ; the output (AX is dead on CF = 0)
    jmp .out
.e8f:
    or bp, bp                   ; no room: GROW the pool, once, and scan
    jnz .e8p                    ; again - never with a stream open, which is
    cmp byte [sbl_str_act], 0   ; reading from it (SPEC.md 34.6.3). The test
    jne .e8p                    ; and the grow stay in the scan's IF=0
    inc bp                      ; window: a direct open between them would
    call sbl_pool_grow          ; pin the pool by MC_RLOC alone, which
    jc .e8p                     ; OSAPI_MEM_REGROW does not consult
    popf
    jmp .scan
.e8p:
    popf
.e8n:                           ; ...and the same refusal from OUTSIDE the
    mov ax, 8                   ; window, where the pool claim happens
    jmp .err
.e7:
    mov ax, 7
.err:
    push ax                     ; a refusal AFTER sbl_pool_get succeeded -
    call sbl_pool_put           ; a bad size, or no room in a pool we just
    pop ax                      ; claimed - must not strand the 20KB. It is
                                ; a no-op when any grant is live, so this is
                                ; safe on every refusal path
    pop si                      ; refused: the caller's SI comes back
    stc
.out:
    pop bp
    pop di
    pop bx
    ret

; -----------------------------------------------------------------------------
; sbl_grant_find - find the caller's grant record starting at an offset
; in:  SI = grant offset, DH = calling instance
; out: CF = 0, BX = record index (word-scaled); CF = 1 no such grant
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
sbl_grant_find:
    xor bx, bx
.g:
    cmp word [sbl_gr_act+bx], 0
    je .next
    cmp [sbl_gr_off+bx], si
    jne .next
    cmp [sbl_gr_act+bx], dh
    jne .next
    ret                         ; (CF = 0: an EQUAL compare)
.next:
    add bx, 2
    cmp bx, SBL_GMAX*2
    jb .g
    stc
    ret

; -----------------------------------------------------------------------------
; sbl_grant_chk - is [SI, SI+CX-1] inside one grant the caller owns?
;
; in:       SI = start offset, CX = length (>= 1), DH = calling instance
; out:      CF = 0, AX = bytes from SI to the grant's end (the feed bound);
;           CF = 1 refused
; clobbers: nothing else (flags)
;
; The bounds math runs in DI, never DX: DH is this loop's own instance
; operand, and an earlier record that passes the instance compare but
; fails the range checks must not poison the compare for the records
; after it (the Phase 5 gate caught exactly that with two live grants).
; -----------------------------------------------------------------------------
sbl_grant_chk:
    push bx
    push di
    mov ax, cx
    dec ax
    add ax, si                  ; AX = the range's last byte
    jc .bad                     ; wraps: never inside a grant
    xor bx, bx
.g:
    cmp word [sbl_gr_act+bx], 0
    je .next
    cmp [sbl_gr_act+bx], dh
    jne .next
    mov di, [sbl_gr_off+bx]
    cmp si, di
    jb .next                    ; starts before this grant
    add di, [sbl_gr_size+bx]
    dec di                      ; DI = the grant's last byte
    cmp ax, di
    ja .next                    ; ends past it
    mov ax, di                  ; inside: AX = grant end - SI + 1. CF = 0:
    sub ax, si                  ; DI >= the range's last byte >= SI (CX >= 1,
    inc ax                      ; no wrap), so the SUB cannot borrow, and INC
    pop di                      ; keeps CF
    pop bx
    ret
.next:
    add bx, 2
    cmp bx, SBL_GMAX*2
    jb .g
.bad:
    stc
    pop di
    pop bx
    ret

; =============================================================================
; The stream surface: slot 0x00CC's live body (SPEC.md 20.3/34.5/34.6).
; osapi_snd_stream (snd.inc) tail-jumps here. AL = verb, AH = handle or
; sub-op; every verb preserves all registers except its documented outputs.
; =============================================================================
sbl_stream_op:
    cmp byte [sbl_up], 0        ; no card attached: nothing can stream
    je .e4
    cmp al, SBL_NVERB - 1
    ja .e7                      ; anything higher: bad verb
    mov bp, ax                  ; A TABLE, through BP: the kernel's call into
    and bp, 0x00FF              ; a driver proc takes BP as the proc and both
    shl bp, 1                   ; stream sites bank it, and every verb reads
    jmp [ds:sbl_vtab+bp]        ; AH and BX, so neither is ours to index with.
                                ; Verb 1 (the feed every stream makes) costs
                                ; what the compare chain charged it, ~43
                                ; cycles; every verb past it costs less
.e7:
    mov ax, 7
    stc
    ret
.e4:
    mov ax, 4
    stc
    ret
sbl_vtab:
    dw sbl_v_open, sbl_v_feed, sbl_v_close, sbl_v_status, sbl_v_open_in
    dw sbl_v_read, sbl_v_stage, sbl_v_grant, sbl_v_busy, sbl_v_ppos
    dw sbl_v_pause, sbl_v_fmt
SBL_NVERB    equ ($ - sbl_vtab) / 2
%if SBL_NVERB - 1 != SND_V_FMT
  %error "verb 11 is the last row of sbl_vtab"
%endif

; -----------------------------------------------------------------------------
; sbl_v_fmt - verb 11: the FORMAT of this instance's next verb 0 (SPEC.md
;             34.5.5)
; in:       AH = SND_FMT_* bits, DH = the instance (the kernel's stamp)
; out:      AX = 0 held / 2 the card cannot play it / 7 a bit we do not
;           know; CF mirrors. A refusal holds nothing
; clobbers: nothing else (flags)
;
; The test IS the caps word the package was told, read the same way: each
; format bit, shifted to its cap's bit in DSV_CAPS's high byte, must be
; published, so verb 11 and OSAPI_SND_CAPS can never disagree about a card.
; -----------------------------------------------------------------------------
%if SND_CAP_STEREO != (SND_FMT_STEREO << 10) || SND_CAP_PCM16 != (SND_FMT_16 << 10)
  %error "sbl_v_fmt reads a format bit's cap at the bit 10 places above it"
%endif
sbl_v_fmt:
    mov byte [sbl_nfmt], 0      ; whatever the answer, the old one is gone
    test ah, ~(SND_FMT_STEREO | SND_FMT_16) & 0xFF
    jnz sbl_stream_op.e7
    mov al, [snd_services+DSV_CAPS+1]
    not al                      ; the caps NOT published, each moved down to
    shr al, 1                   ; its format bit: a bit asked AND in this is
    shr al, 1                   ; a bit the card cannot play
    and al, ah
    jnz .e2
    mov [sbl_nfmt], ah
    mov [sbl_nfinst], dh
    xor ax, ax
    ret                         ; (CF = 0 from the XOR)
.e2:
    mov ax, 2
    stc
    ret

; -----------------------------------------------------------------------------
; sbl_v_busy - verb 8: the KERNEL asking whether a stream is open
;
; in:  DL = 1 the kernel is starting a PCM_EXCL clip, 0 it has finished one
; out: AX = 1 a stream is open (and the clip must be refused), else 0. CF = 0.
;
; NOT IN THE PACKAGE SDK - it is the kernel's half of a two-way exclusion it
; is the only side that can see. An exclusive speaker clip raises sch_lock for
; its whole duration, which would freeze this driver's refill worker and force
; its stream through the underrun path; and a stream's block IRQ arriving
; mid-clip is a DMA transfer the clip's busy loop cannot pace around. So the
; two tiers must never overlap - but the STREAM side lives here and the CLIP
; side lives in snd.inc, and neither can read the other's state. This is the
; kernel telling us its half and asking ours in one call.
; -----------------------------------------------------------------------------
sbl_v_busy:
    mov [sbl_clip], dl          ; what the kernel is about to do...
    mov al, [sbl_str_act]       ; ...and what we already are: the byte is
    cbw                         ; 0 or 1 (every store to it is one of the
    ret                         ; two), so it IS the answer. CF = 0 from
                                ; sbl_stream_op's dispatch, whose SHL shifted
                                ; a byte

; -----------------------------------------------------------------------------
; sbl_live - is the stream DH serves still the open one? (module-internal)
; in:  DH = a generation (a worker's, or a resume's)
; out: ZF = 1 yes: open, and that generation; ZF = 0 closed or superseded
;
; The task-side checks only. The per-chunk ones inside sbl_fill_guard and
; sbl_refill's stay inline: they run once per 512 bytes copied, and a call
; there would be a cost on the path that moves every sample.
; -----------------------------------------------------------------------------
sbl_live:
    cmp byte [sbl_str_act], 1
    jne .r
    cmp dh, [sbl_gen]
.r:
    ret

; -----------------------------------------------------------------------------
; sbl_hcheck - validate a stream handle (module-internal)
; in:  AH = handle
; out: CF = 1 stale (no open stream, or the generation moved on)
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
sbl_hcheck:
    cmp byte [sbl_str_act], 1
    jne .st
    cmp ah, [sbl_gen]
    je .r                       ; (an EQUAL compare leaves CF = 0)
.st:
    stc
.r:
    ret

; -----------------------------------------------------------------------------
; sbl_v_open - verb 0: open a playback stream (SPEC.md 20.3/34.5)
;
; in:       DX = rate Hz (4000..22222), SI = grant offset, CX = valid bytes
;           staged so far (> 0; CX short of the grant is the caller
;           explicitly accepting progressive-feed risk - the staged rule),
;           AH = open flags (verb 0 carries no handle, so the byte is
;           free): bit 0 = SND_OPENF_RING - ring mode (SPEC.md 34.5): the
;           ring length RL = grant end - SI must be a power of two in
;           4096..32768 and CX must be SBL_HALF..RL, else err 7. A FORMAT
;           held by verb 11 for this instance (SPEC.md 34.5.5) is spent
;           here: a ring only, the SB16's 4KB half or the SB Pro's doubled
;           byte rate, a 16-bit ring's base even
; out:      AL = 0 ok with AH = handle, else AX = 1 busy / 2 rate / 4 no
;           sink (the dispatcher's: no card attached) / 6 no task slot / 7
;           bad grant or ring;
;           CF mirrors the error
; clobbers: nothing else (flags)
;
; sbl_isr is already on the line: sbl_attach hooked it (SPEC.md 34.5.7). The
; record publishes act=1 before the refill task spawns,
; so neither the tick nor the ISR can see a half-built stream (the
; publish-last idiom) - but sbl_expect arms BEFORE sbl_hw_start, the
; same order sbl_refill's resume uses: the first block IRQ can beat the
; opener's next instruction, and an unexpected real IRQ never reads 2xEh,
; leaving the DSP INT latched and the stream permanently silent.
;
; One serialization assumption, pinned (SPEC.md 20.3, per-verb): the OPEN
; verbs run only from window callbacks on the single UI task, so the busy
; check here and the eventual act=1 publish - ~60 IF=1 instructions apart,
; and IRQ discovery can even sleep on ticks in between - never race a
; second open. The any-task verbs (1/3/5/6/7) carry their own pushf/cli
; windows instead (SPEC.md 34.3); a future task-context OPEN would have to
; claim the record under pushf/cli first (the sbl_grant_alloc standard).
; -----------------------------------------------------------------------------
sbl_v_open:
    push bx
    push cx
    push dx
    push si
    mov [sbl_oflags], ah        ; latch the open flags before AH dies - a
                                ; TEMP, not the live record: the busy refusal
                                ; below must not disturb an OPEN stream's
                                ; [sbl_ring_on]. RING, EXT, ADPCM4 and the
                                ; ring size code (SPEC.md 34.5.3)
    xor al, al                  ; ...and the FORMAT verb 11 held for this
    xchg al, [sbl_nfmt]         ; instance (SPEC.md 34.5.5) - SPENT here,
    cmp dh, [sbl_nfinst]        ; whatever this answers, and not ours to
    je .fmine                   ; use if another instance held it
    xor al, al
.fmine:
    mov [sbl_ofmt], al          ; a TEMP, like the flags
    cmp byte [sbl_str_act], 0   ; (no [sbl_up] test: sbl_stream_op, the
                                ; only way in, has just made it)
    jne .e1n                     ; one stream per card (SPEC.md 34.3)
    cmp byte [sbl_clip], 0
    jne .e1n                     ; an exclusive clip holds the machine
    or al, al                   ; (a format is held only on an auto-init
    jz .mono                    ; card: verb 11 takes no format whose cap
                                ; is unpublished, and snd_sb_pub publishes
                                ; SND_CAP_STEREO and _PCM16 only with
                                ; [sbl_auto], settled before it at the
                                ; attach - SPEC.md 34.5.9)
    mov ah, [sbl_oflags]        ; A FORMAT (SPEC.md 34.5.5): a ring only -
    and ah, SND_OPENF_RING | SND_OPENF_ADPCM4   ; a linear stream's tail
    cmp ah, SND_OPENF_RING      ; pads with 8-bit silence - and never
    jne .e7x                    ; ADPCM4, which is a format of its own
    cmp bx, 4000
    jb .e2n
    cmp byte [sbl_verhi], 4
    jb .fpro
    cmp bx, 5000                ; SB16: 41h's range, the FRAME rate (the card
    jb .e2n                     ; interleaves), and the 4KB half at every rate
    cmp bx, 44100
    ja .e2n
    mov bp, 2*SBL_HALF
    jmp short .ratok
.fpro:                          ; SB Pro: 8-bit stereo - verb 11 published
    cmp bx, 22050               ; nothing else here - whose DSP takes the two
    ja .e2n                     ; channels byte by byte. The TC and the regime
    shl bx, 1                   ; are for that BYTE rate, doubled, and the
.mono:                          ; mono gate below then picks them as ever
    cmp bx, 4000                ; TC = 256 - 1e6/rate must fit a byte. THE
    jb .e2n                     ; RATE ARRIVES IN BX, not DX: DH carries the
    mov bp, SBL_HALF            ; requesting instance (SPEC.md 34.3) and
    cmp bx, 22222               ; would otherwise be the rate's top half, so
    jbe .ratok                  ; the kernel banks it for us on the way in
    cmp bx, 44100               ; above 22,222 Hz needs one of two regimes -
    ja .e2n                      ; err 2 above 44,100, never a clamp
    cmp byte [sbl_auto], 0      ; ...and both are auto-init: not where the
    je .e2n                     ; 8237 cannot wrap (SPEC.md 34.5.9)
    cmp byte [sbl_verhi], 3     ; below DSP 3.00 there is neither wide (41h,
    jb .e2n                      ; SB16) nor high-speed (90h, SB Pro): err 2,
    mov bp, 2*SBL_HALF          ; never a clamp. WHICH of the two is not
                                ; decided here - both use the 4KB half, and
                                ; .irqchk reads the version back. BP IS THE
                                ; HALF WIDTH UNTIL .irqchk COMMITS IT: a TEMP,
                                ; because the busy refusal above must not
                                ; disturb a live stream's [sbl_half], and a
                                ; register because the kernel banks BP round
                                ; every driver call (it names the proc)
.ratok:
    jcxz .e7x                   ; nothing staged at all
    test byte [sbl_oflags], SND_OPENF_EXT
    jz .pool
    test byte [sbl_oflags], SND_OPENF_RING
    jz .e7x                     ; an EXTERNAL ring (SPEC.md 34.5.3) is a ring:
    push cx                     ; DI:SI, RL = 4096 << the size code, and no
    mov al, [sbl_oflags]        ; grant - the package claimed it itself
    call sbl_xrl
    pop cx
    jmp short .grantok
.e7x:                           ; the refusals' trampolines, within short
    jmp .e7                     ; reach of every test above and of the
.e1n:                           ; ones below: the real exits are at
    jmp .e1                     ; the far end, where sbl_v_open_in shares
.e2n:                           ; them
    jmp .e2
.pool:
    call sbl_grant_chk          ; the range must sit in the caller's grant;
    jc .e7x                     ; out AX = bytes to the grant's end (BX is
.grantok:                       ; still the rate, see above)
    mov [sbl_str_max], ax       ; the feed bound (linear; ring uses the mask)
    mov [sbl_str_inst], dh
    test byte [sbl_oflags], SND_OPENF_RING  ; ring validation (SPEC.md 20.3
    jz .irqchk                  ; verb 0 / 34.5): RL = AX = bytes SI..grant end
    cmp ax, 4096                ; power of two, 4096..32768...
    jb .e7x
    cmp ax, 32768
    ja .e7x
    mov dx, ax
    dec dx                      ; DX = candidate mask
    test ax, dx
    jnz .e7x                    ; not a power of two
    cmp cx, ax                  ; ...and one half <= CX <= RL: a ring never
    ja .e7x                     ; pads, so the DSP may not start on a half
    cmp cx, bp                  ; no fill can complete (SPEC.md 34.5 rule 3;
    jb .e7x                     ; the WIDE half when the rate widened it)
    mov [sbl_rmask], dx         ; RL-1: the ring mask
.irqchk:
    mov ax, bp                  ; commit the half width, then DERIVE the
    mov [sbl_half], ax          ; regime from it and [sbl_verhi] - the two
    mov word [sbl_wide], 0      ; facts the rate gate already checked. Past
                                ; every refusal, so no TEMP is owed (safe
    cmp ax, SBL_HALF            ; pre-publish: sbl_str_act == 0 held at .e1,
    je .tcrate                  ; so nothing live reads these). The word is
                                ; sbl_wide and sbl_hisp
    cmp byte [sbl_verhi], 4     ; the half widened, so it is one of the two:
    jb .hsreg                   ; DSP >= 4.00 wide, 3.xx SB Pro high-speed
    mov byte [sbl_wide], 1      ; wide (SPEC.md 34.5): 41h wants the rate
    mov [sbl_rate], bx          ; in Hz; the watchdog is the shared .wdcalc
    jmp .wdcalc                 ; below - it spans the wide blocks either way
.e2x:                           ; (in short reach of the ADPCM4 tests below)
    jmp .e2
.hsreg:
    mov byte [sbl_hisp], 1      ; high-speed: 4KB half but a TC byte, not 41h
    mov ax, bx                  ; ...and ROUNDED: rate/2 added to the dividend.
    shr ax, 1                   ; Truncation puts 44,100 on TC 234 = 45,454
    jmp short .tcadd            ; Hz, half a semitone sharp and 3% short; 233
.tcrate:                        ; = 43,478 Hz is the nearest the byte can say
    xor ax, ax                  ; legacy: truncate, as it always has
.tcadd:
    xor dx, dx                  ; TC = 256 - 1,000,000/rate (SPEC.md 34.5)
    add ax, 0x4240
    adc dx, 0x000F
.tcdiv:
    div bx                      ; AX = 1e6/rate (45..250 in the TC range,
    neg al                      ; ~22 at 44.1kHz for the high-speed regime)
    mov [sbl_tc], al
    ; watchdog dividend: the blocks the half is actually made of. SBL_WD_WIDE
    ; is exactly 2*SBL_WD_OUT (%if-guarded above), so the wide/high-speed case
    ; is a doubling and not a second constant - and the half itself says which
    ; it is, so this arm serves all three regimes (BX is still the rate).
.wdcalc:
    mov ax, SBL_WD_OUT & 0xFFFF
    mov dx, SBL_WD_OUT >> 16
    cmp byte [sbl_half+1], SBL_HALF >> 8
    je .wddiv
    shl ax, 1
    rcl dx, 1
    cmp byte [sbl_wide], 0      ; an SB16 FORMAT (SPEC.md 34.5.5): BX is the
    je .wddiv                   ; FRAME rate and a 4KB half is fewer frames -
    push cx                     ; half as many per stereo or 16-bit, a quarter
    mov cl, [sbl_ofmt]          ; for both: the shift is the format's two
    shr cl, 1                   ; bits counted (an SB Pro's BX is the byte
    adc cl, 0                   ; rate already, and it is never wide)
    jz .wdsh0
.wdsh:
    shr dx, 1
    rcr ax, 1
    dec cl
    jnz .wdsh
.wdsh0:
    pop cx
.wddiv:
    call sbl_wdset
    xor ax, ax
    mov [sbl_direct], ax        ; ...and sbl_ext, the byte after it
    mov [sbl_adpcm], al
    ; DIRECT OR DOUBLE-BUFFERED (SPEC.md 34.5.2). A ring the 8237 can reach
    ; is played where it lies: the ring IS a double buffer already, halves
    ; and all, so copying it into another one bought nothing but the copy and
    ; the 8KB it lands in. Three facts decide it and all three are known now:
    ; auto-init (a single-cycle DSP re-arms per half from the ISR, which this
    ; path does not carry), a ring of at least two halves (one is a block the
    ; producer could never write ahead of), and a ring whose physical span
    ; does not cross a 64KB page - which sbl_pool_get asks the allocator for,
    ; so it is the case and not the hope, and the fallback is the copy path
    test byte [sbl_oflags], SND_OPENF_ADPCM4
    jz .noad                    ; ADPCM4 (SPEC.md 34.5.3): the 7Dh start is
    cmp byte [sbl_auto], 0      ; auto-init only, and the TC regime only -
    je .e2x                     ; the card decodes it at the SAMPLE rate
    cmp word [sbl_half], SBL_HALF
    jne .e2x
    cmp byte [sbl_verhi], 4     ; ...and DSP 2.00-3.xx only: an SB16's DSP
    jb .adok                    ; 4.xx dropped Creative's ADPCM commands, so
                                ; 7Dh there is no sound rather than a refusal
    test byte [sbl_oflags], SND_OPENF_FORCE
    jz .e2x                     ; ...UNLESS THE CALLER ASKS: compatible cards
.adok:                          ; that answer 4.xx and decode it do exist, and
    mov byte [sbl_adpcm], 1     ; the user is the one who can hear which
                                ; (SPEC.md 34.5.3.1)
.noad:
    mov al, [sbl_oflags]        ; AN EXTERNAL RING'S BLOCK (SPEC.md 34.5.3):
    test al, SND_OPENF_EXT      ; the half shifted right by the code in AH
    jz .blk                     ; bits 6-7, so a slow stream's block is not
    push cx                     ; seconds long. After the watchdog and the
    mov cl, SND_OPENF_BLKSH     ; ADPCM4 test, which read the full half.
    shr al, cl                  ; CX IS THE TOTAL, stored at .dset: without
    mov cl, al                  ; the push its low byte became the code, and
    shr word [sbl_half], cl     ; a verb 1 before the first block IRQ re-read
    pop cx                      ; the package's word was refused (SPEC.md
.blk:                           ; 143.4: 0D00h opened, 0D03h held)
    mov ax, [sbl_poolseg]       ; where the ring is: the pool...
    test byte [sbl_oflags], SND_OPENF_EXT
    jz .rseg
    mov ax, di                  ; ...or the package's own claim
.rseg:
    mov [sbl_rseg], ax
    test byte [sbl_oflags], SND_OPENF_RING
    jz .dbuf
    cmp byte [sbl_auto], 0
    je .dbuf
    mov ax, [sbl_half]
    shl ax, 1
    dec ax                      ; AX = 2 halves - 1, against RL - 1
    cmp ax, [sbl_rmask]
    ja .dbuf
    call sbl_ring_phys          ; SI = the ring: [sbl_xoff]/[sbl_xpage]
    jc .dbuf                    ; straddles a page: the copy path
    test byte [sbl_ofmt], SND_FMT_16
    jz .even                    ; a 16-bit ring is played as WORDS, so its
    test al, 1                  ; physical base must be even (SPEC.md 34.5.5)
    jnz .e7x2
.even:
    mov ax, [sbl_rmask]         ; the DMA cycle IS the ring
    mov [sbl_xcnt], ax
    mov byte [sbl_direct], 1
    test byte [sbl_oflags], SND_OPENF_EXT
    jz .pin
    mov byte [sbl_ext], 1       ; EXTERNAL (SPEC.md 34.5.3): the control words
    call sbl_xctl               ; sit after the ring, in the package's claim,
                                ; which THE PACKAGE keeps still until close
                                ; (SND_OPENF_EXT, os88api.inc; the kernel no
                                ; longer pins MC_DMA, SPEC.md 66.6.4) - and
                                ; there is no pool of ours to pin
    jmp short .dset
.e7x2:
    jmp .e7
.pin:                           ; ...and the pool may not move under the chip
    mov dx, [sbl_poolseg]       ; now: PIN it (AX = 0) until sbl_stop_stream
    xor ax, ax                  ; declares it again. [drv_wcnt] used to be
    call OSAPI_MEM_MOVABLE      ; what kept the chip's memory still, and a
    jmp short .dset             ; direct stream has no task to count (DX is
                                ; dead here: the exit restores it)
.dbuf:
    test byte [sbl_oflags], SND_OPENF_EXT
    jnz .e7x2                   ; an external ring is played in place or not
                                ; at all: there is no grant to copy it from
    call sbl_dma_get            ; the double buffer, claimed for this stream
    jnc .dgot                   ; and freed with it
    jmp .e8
.dgot:
    mov ax, [sbl_dmaoff]
    mov [sbl_xoff], ax
    mov al, [sbl_page]
    mov [sbl_xpage], al
    mov ax, [sbl_half]
    shl ax, 1
    dec ax
    mov [sbl_xcnt], ax          ; 2 halves - 1
.dset:
    mov [sbl_total], cx         ; the stream record (not yet published)
    call OSAPI_CPU_INFO         ; AH = the flags: under CPU_F_PM the line is
    and ah, CPU_F_PM            ; masked across every BIOS call, so the
    mov [sbl_dpm], ah           ; block IRQ may read the 8237 (34.5.2.2)
    xor ax, ax
    mov [sbl_dpos], ax          ; the chip starts at the ring's offset 0
    mov [sbl_play], al
    mov [sbl_valid], ax         ; both halves
    mov ah, [sbl_oflags]        ; commit the ring flag into the record
    and ah, SND_OPENF_RING      ; (SPEC.md 34.5; sbl_rmask was set above)
    call sbl_rec                ; AL = 0: an OUTPUT stream (SPEC.md 34.6) -
                                ; and PUBLISHED, on both paths, before
                                ; anything acts: nothing can act on a
                                ; published record yet - the ISR and the tick
                                ; both wait on sbl_expect, armed only at
                                ; .start, and no caller holds the new handle
    cmp byte [sbl_direct], 0    ; DIRECT: nothing to prime and nobody to
    jne .start                  ; pace - verb 0's CX >= one half is already
                                ; the first block, and verb 1 is the rest
    mov dh, [sbl_gen]           ; double-buffered: the priming fills are the
    xor bx, bx                  ; refill task's own sbl_fill_guard - act +
    call sbl_fill_guard         ; this generation are what it verifies. Half
    inc bx                      ; 0 always has data (ring: CX >= one half,
    call sbl_fill_guard         ; validated; linear: CX > 0, a short half
                                ; pads); half 1 takes what remains by the
                                ; guard's own rule - ring fills whole halves
                                ; only, never padded (SPEC.md 34.5 rule 1),
                                ; linear any remainder (+ pad)
    mov ax, sbl_refill_task     ; ...then pace: the DRIVER owns pacing (SPEC.md
    call OSAPI_DRV_TASK         ; 51.7). DH reaches the worker's own DH -
                                ; per-task, so a close-and-reopen between here
                                ; and its first instruction cannot leave two
                                ; workers alive. It runs in this segment with
                                ; T_INST = 0xFF, so it bills to System: a
                                ; driver has no instance
    jc .nospawn
.start:
    mov al, [sbl_ofmt]          ; THE FORMAT, committed only now that nothing
    mov [sbl_fmt], al           ; can refuse (SPEC.md 34.5.5) - verb 4 never
    and byte [sbl_ackp], 0xFE   ; comes here and stream close clears it, so a
    test al, SND_FMT_16         ; record stream is always 8-bit mono - with
    jz .ack8                    ; the ACK the block IRQ will take: 2xEh, or
    inc byte [sbl_ackp]         ; 2xFh for the 16-bit side
.ack8:
    mov byte [sbl_expect], 1    ; arm BEFORE the hardware starts (the
    SDG_OPENHOOK
    call sbl_hw_start           ; sbl_refill resume order): if the opener
                                ; is preempted right after 1Ch and stays
                                ; off-CPU a whole block period, the first
                                ; block IRQ must not ride the spurious
                                ; path - unconfirmed via 2xEh, the DSP
                                ; would keep its INT latched and the edge-
                                ; triggered line could never re-fire.
                                ; Arming early is safe: sbl_wd is already
                                ; loaded, so sbl_tick cannot underflow it
.opened:
    mov ah, [sbl_gen]           ; out: AH = handle, AL = 0
    mov al, 0
    clc
    jmp short .out
.nospawn:
    mov byte [sbl_str_act], 0   ; unwind: nothing started
    call sbl_dma_put            ; ...and the buffer it would have played
    mov al, 6                   ; the documented clean pool-full error
    db 0x3D                     ; THE SKIP: `cmp ax, imm16`, whose immediate
.e1:                            ; is the next `mov al, n` (B0 nn) - so each
    mov al, 1                   ; code falls past the ones below it to .err,
    db 0x3D                     ; writing only flags, which .err's STC
.e2:                            ; overwrites (driver size pass 1: three
    mov al, 2                   ; `jmp short .err`, a byte each)
    db 0x3D
.e8:
    mov al, 8                   ; no page-safe 8KB for the double buffer
    db 0x3D                     ; (SPEC.md 34.5.2) - verb 7's "no space"
.e7:
    mov al, 7
.err:
    mov ah, 0                   ; AX = the code (verb 4's exits too)
    stc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; sbl_v_open_in - verb 4: open a record stream (SPEC.md 20.3/34.6, Phase 5)
;
; in:       DX = rate Hz (4000 up to the input ceiling: 13,000 on a
;           single-cycle DSP, 15,000 on auto-init - SPEC.md 34.5),
;           SI = grant offset, CX = capture capacity in bytes (> 0, inside
;           the caller's grant)
; out:      AL = 0 ok with AH = handle, else AX = 1 busy (half-duplex: any
;           open stream, or an exclusive clip) / 2 rate / 4 no sink (the
;           dispatcher's) / 6 no task slot / 7 bad grant / 8 no page-safe 8KB
;           for the record ring; CF mirrors the error
; clobbers: nothing else (flags)
;
; AH = SND_OPENF_EXT (SPEC.md 34.6.4) records into the CALLER'S ring
; instead: DI:SI, RL = 4096 << AH bits 4-5, the control words after it, the
; block SBL_RHALF >> AH bits 6-7. CX and SI's grant are not read, there is no
; drain task and no 8KB buffer, the card writes the ring in place by
; auto-init DMA and the block IRQ writes the free-running count of bytes
; captured to [DI:SI+RL+SND_EXT_CONS]. A single-cycle DSP, or a ring whose
; span crosses a 64KB page, answers 7.
;
; The mirror of sbl_v_open: same record, direction = in, sbl_isr already on
; the line (sbl_attach hooked it, SPEC.md 34.5.7), the same publish-then-pace
; order (act = 1 before the
; drain task spawns, sbl_expect armed BEFORE sbl_hw_start_in for the
; same first-IRQ race). sbl_total holds the capture CAPACITY; the drain
; task advances sbl_consumed as ring halves land in the grant, so verb 3
; reads {state, bytes captured} with no direction branch. Half-duplex is
; enforced HERE, by the router's one owner record - the driver never sees
; an in/out conflict (SPEC.md 34.3). The busy check -> act=1 publish gap
; rests on sbl_v_open's pinned serialization assumption (SPEC.md 20.3:
; stream verbs are UI-task/window-callback context only).
; -----------------------------------------------------------------------------
sbl_v_open_in:
    push bx
    push cx
    push dx
    push si
    cmp byte [sbl_str_act], 0   ; ([sbl_up]: sbl_stream_op tested it)
    jne sbl_v_open.e1           ; half-duplex: one stream record, either
                                ; direction (SPEC.md 34.3/34.6)
    cmp byte [sbl_clip], 0
    jne sbl_v_open.e1           ; an exclusive clip holds the machine
    cmp bx, 4000                ; the rate is in BX here too (see sbl_v_open)
    jb sbl_v_open.e2
    cmp bx, 15000               ; ...and the INPUT ceiling is honoured: 15k
    ja sbl_v_open.e2            ; in auto-init's normal mode (SPEC.md 34.5)
                                ; - err 2, never a clamp
    test ah, SND_OPENF_EXT      ; THE CALLER'S RING (SPEC.md 34.6.4) is the
    jz .e7                      ; only capture there is...
    cmp byte [sbl_auto], 0      ; ...captured in place by auto-init DMA:
    je .e7                      ; a DSP 1.x has no 2Ch
    mov [sbl_str_inst], dh      ; (DH dies in sbl_ring_phys below)
    mov ch, ah                  ; CH = the flags (CX is not read here)
    mov al, ah
    call sbl_xrl                ; AX = RL
    dec ax
    mov [sbl_rmask], ax         ; RL - 1, the DMA cycle's count
    mov cl, SND_OPENF_BLKSH
    shr ch, cl
    mov cl, ch
    mov ax, SBL_RHALF
    shr ax, cl
    mov [sbl_half], ax          ; the block, as verb 0's external ring takes
    call sbl_xctl               ; it; the control words after the ring
    mov [sbl_rseg], di
    call sbl_ring_phys          ; SI = the ring: [sbl_xoff]/[sbl_xpage]...
    jc .e7                      ; ...unless it straddles a 64KB page
    mov ax, 0x4240              ; TC = 256 - 1,000,000/rate (SPEC.md 34.5)
    mov dx, 0x000F
    div bx                      ; AX = 1e6/rate (66..250 by the range check)
    neg al                      ; AL = 256 - AX (mod 256)
    mov [sbl_tc], al
    mov ax, SBL_WD_IN & 0xFFFF  ; watchdog: 2 block periods in ticks + 3
    mov dx, SBL_WD_IN >> 16     ; = (2*SBL_RHALF*18.2)/rate + 3, derived
    call sbl_wdset              ; (sized for SBL_RHALF: a smaller block
                                ; only makes it more patient)
    push es                     ; the caller's count starts at 0 with ours
    les bx, [sbl_extctl]        ; (BX: the rate is spent)
    mov word [es:bx+SND_EXT_CONS], 0
    pop es
    mov word [sbl_direct], 0x0101   ; DIRECT and EXTERNAL: sbl_unpin frees
                                ; nothing, sbl_v_pause answers 7 (a record
                                ; stream), and the ISR's input leg counts
    mov ax, 1                   ; an INPUT stream (SPEC.md 34.6), and input
    call sbl_rec                ; has no ring mode (SPEC.md 34.5); consumed
                                ; = bytes captured, free-running. PUBLISHED;
                                ; there is no pace to keep - the reader owns
                                ; the ring (SPEC.md 34.6.4)
    mov byte [sbl_expect], 1    ; arm BEFORE the hardware starts - the
    call sbl_hw_start_in        ; sbl_v_open first-IRQ order, same race
    jmp sbl_v_open.opened       ; out: AH = handle, AL = 0
.e7:
    jmp sbl_v_open.e7

; -----------------------------------------------------------------------------
; sbl_rec - the stream record both opens share, then PUBLISHED (act = 1, a
;           new generation) - the store every open makes last
; in:  AL = sbl_str_dir (0 output, 1 input), AH = sbl_ring_on, SI = the
;      stream's offset; out: nothing; clobbers AX (flags)
; -----------------------------------------------------------------------------
sbl_rec:
    mov [sbl_str_off], si
    mov [sbl_str_dir], al
    mov [sbl_ring_on], ah
    xor ax, ax
    mov [sbl_fed], ax
    mov [sbl_consumed], ax
    mov [sbl_paused], al
    mov [sbl_str_state], al     ; SBL_ST_PLAY
%ifdef PICOMEM
    mov byte [pm_rchk], PM_RCHK ; pm_runaway asks again (SPEC.md 34.10.5)
%endif
    inc byte [sbl_gen]
    mov byte [sbl_str_act], 1   ; PUBLISH
    ret

; -----------------------------------------------------------------------------
; sbl_v_feed - verb 1: extend a progressively staged stream (SPEC.md 20.3)
;
; in:       AH = handle, CX = new total valid length. Linear: >= the old,
;           and within the grant. Ring (SPEC.md 34.5): free-running mod
;           65536 - new - old < 0x8000 (monotonic forward) and new - fed
;           <= RL (never overwrite bytes the refill has not copied out)
; out:      AX = 0 ok / 7 bad length or an input stream (SPEC.md 34.6) /
;           0FFFFh stale; CF set on both errors
; clobbers: nothing else (flags)
;
; ANY-TASK (SPEC.md 20.3's per-verb context rule), so the hcheck, the
; direction check, both bound checks and the [sbl_total] store are ONE
; pushf/cli..popf window (SPEC.md 34.3): a caller preempted between a
; stale-handle check and the store, across a close+reopen on another
; task, must never validate against one stream and store into its
; successor. Bounded: a dozen compares and one word store - ISR-legal.
; An underrun-paused stream resumes on the refill task's next wake; a
; watchdog-stopped stream does not (its task is gone - the owner closes).
; -----------------------------------------------------------------------------
sbl_v_feed:
    pushf
    cli
    call sbl_hcheck
    jc .stale
    cmp byte [sbl_str_dir], 0   ; a record stream has no valid length to
    jne .e7                     ; extend (SPEC.md 34.6): err 7
    cmp byte [sbl_ring_on], 0
    jne .ring
    cmp cx, [sbl_total]
    jb .e7                      ; the valid length never shrinks
    cmp cx, [sbl_str_max]
    ja .e7                      ; past the grant's end
    jmp .store
.ring:
    mov ax, cx                  ; free-running bounds, both subtractions
    sub ax, [sbl_total]         ; (SPEC.md 34.5 rule 2)
    test ax, ax
    js .e7                      ; delta >= 0x8000: not monotonic forward
    mov ax, cx
    cmp byte [sbl_direct], 0    ; DIRECT (SPEC.md 34.5.2): nothing is copied
    je .fedb                    ; out, so the bytes not yet PLAYED are what a
    sub ax, [sbl_consumed]      ; feed must not lap - consumed stands where
    jmp short .bound            ; fed stood
.fedb:
    sub ax, [sbl_fed]           ; outstanding bytes after this feed
.bound:
    jz .store                   ; nothing outstanding is trivially fine
    dec ax
    cmp ax, [sbl_rmask]         ; <= RL  <=>  (outstanding - 1) <= RL-1
    ja .e7
.store:
    mov [sbl_total], cx
    cmp byte [sbl_paused], 0    ; ...and a DIRECT stream the ISR paused
    je .ok                      ; resumes HERE, the moment a whole block is
    cmp byte [sbl_direct], 0    ; fed again: this was the refill task's job,
    je .ok                      ; and a direct stream has none. The same
    mov ax, cx                  ; flags, watchdog and ports as sbl_refill's
    sub ax, [sbl_consumed]      ; resume, in this one window (SPEC.md 34.3)
    cmp ax, [sbl_half]
    jb .ok
    call sbl_resume             ; D4h (SPEC.md 34.5)
.ok:
    popf
    xor ax, ax                  ; (CF = 0)
    ret
.e7:
    popf
    mov ax, 7
    stc
    ret
.stale:
    popf
.stale0:                        ; (sbl_v_close's, which holds no window)
    mov ax, 0xFFFF
    stc
    ret

; -----------------------------------------------------------------------------
; sbl_v_pause - verb 10: PAUSE an external ring's stream now (SPEC.md 34.5.4)
; in:       AH = handle
; out:      AX = 0 ok / 7 not an external output ring / 0FFFFh stale; CF
;           set on both errors
; clobbers: nothing else (flags)
;
; The underrun contract's pause, taken on request instead of for want of
; data: the DSP halted where it is (D0h, or the 8237 masked in high speed),
; state underrun-paused, and verb 1 resumes it exactly as it resumes an
; underrun. An external ring's producer (98.3.1) keeps the ring full, so
; waiting for it to run dry would be up to a ring's worth of sound late.
; sbl_expect stays SET: a block that ended just before the D0h still has
; its IRQ coming, and the ISR must take it as ours - ack, count - rather
; than as a stray. The watchdog skips any state but PLAY, so a pause may
; be as long as the user likes.
; -----------------------------------------------------------------------------
sbl_v_pause:
    pushf
    cli
    call sbl_hcheck
    jc sbl_v_feed.stale         ; (verb 1's refusals: the same three words)
    cmp byte [sbl_ext], 0
    je sbl_v_feed.e7
    cmp byte [sbl_str_dir], 0
    jne sbl_v_feed.e7
    cmp byte [sbl_str_state], SBL_ST_PLAY
    jne sbl_v_feed.ok           ; already paused, or ended: nothing to stop
    call sbl_halt
    mov al, 1
    mov [sbl_paused], al
    mov [sbl_str_state], al     ; SBL_ST_UNDER
    jmp short sbl_v_feed.ok

; -----------------------------------------------------------------------------
; sbl_v_close - verb 2: close the stream (SPEC.md 20.3)
;
; in:       AH = handle
; out:      AX = 0 ok / 0FFFFh stale (CF mirrors)
; clobbers: nothing else (flags)
;
; The refill task notices act = 0 (or the next open's new generation) at
; its next wake and exits - ending the task is the record teardown's job,
; never the ISR's.
; -----------------------------------------------------------------------------
sbl_v_close:
    call sbl_hcheck
    jc sbl_v_feed.stale0
    call sbl_stop_stream
    xor ax, ax                  ; (CF = 0)
    ret

; -----------------------------------------------------------------------------
; sbl_stop_stream - halt playback and free the stream record (internal)
;
; in:       an open stream ([sbl_str_act] = 1)
; out:      nothing; the DSP is silent, sbl_expect clear, act = 0
; clobbers: nothing (flags)
;
; One pushf/cli window covers the ports AND the ownership bytes (the
; SPEC.md 34.3 release rule): halt DMA requests (D0h), leave auto-init mode
; (DAh) so a dangling ring cannot restart, speaker off (D3h), and a 2xEh
; read to retire any block IRQ the card had already latched - a stray
; delivered after popf lands on the ISR's spurious path, which EOIs it.
;
; High-speed (SB Pro): the DSP takes no command until a reset, so the cli
; window masks the selected channel (sbl_halt) and retires the IRQ. The reset
; that actually leaves high-speed mode - a few ms of ISA polling - runs
; AFTER popf, on the task, with the stream already dead (act/expect clear).
; -----------------------------------------------------------------------------
sbl_stop_stream:
    push ax
    push cx                     ; CX: sbl_f_reset's poll budget
    push dx
    pushf
    cli
    call sbl_halt               ; D0h (or, high-speed, mask DMA ch 1)
    cmp byte [sbl_hisp], 0
    jne .hs_ports
    cmp byte [sbl_auto], 0
    je .noda
    mov al, 0xDA                ; exit auto-init at the block edge
    test byte [sbl_fmt], SND_FMT_16
    jz .da8
    mov al, 0xD9                ; ...the 16-bit side's (SPEC.md 34.5.5)
.da8:
    call sbl_dsp_wr
.noda:
    mov al, 0xD3                ; speaker (DAC) off
    call sbl_dsp_wr
.hs_ports:
    mov al, [sbl_dma]           ; MASK the channel: the memory it was
    or al, 4
    out 0x0A, al                ; pointed at is about to be freed or let move
    test byte [sbl_fmt], SND_FMT_16 ; (below), and every start unmasks it
    jz .m8                      ; again - the 16-bit channel too, when that
    mov al, [sbl_hdma]          ; is the one it was: its index on the second
    out 0xD4, al                ; 8237 | 4, which for 5, 6 and 7 is the number
.m8:
    mov dx, [sbl_ackp]
    in al, dx                   ; retire a latched block IRQ SB-side (2xFh
    and byte [sbl_ackp], 0xFE   ; for 16 bits) - and the ACK is 2xEh again
    xor ax, ax
    mov [sbl_fmt], al           ; ...as every stream after this one is 8-bit
    mov [sbl_expect], al        ; mono until its own verb 11 says otherwise
    mov [sbl_str_act], al       ; handles are stale from here
    mov [sbl_rseg], ax          ; ...and the RING FORGOTTEN (SPEC.md 34.5.3,
    mov [sbl_extctl+2], ax      ; KERN-MEGA-PLAN 14.182): two SNDV_RMODE
                                ; words, which kern_mega's door asks for a
                                ; real segment - left naming a freed claim,
                                ; the selector answered for whichever claim
                                ; took its LDT entry next, and a later play
                                ; was refused real mode (FSXR_DRV)
    popf
    cmp byte [sbl_pst], 0       ; an SB Pro stereo stream: mixer 0Eh back to
    je .nopst                   ; the byte it held (SPEC.md 34.5.5) - in the
    call sbl_pro_end            ; mixer's run, which [sbl_pst] proves is here
.nopst:
    call sbl_unpin              ; the pool movable again, or the buffer freed
    cmp byte [sbl_hisp], 0
    je .out
    mov cx, SBL_POLLS           ; the only way out of high-speed mode is the
    call sbl_f_reset            ; probe's own reset (SPEC.md 34.5) - same
    jnc .reset_ok               ; ports, same 0AAh handshake, bounded
    mov cx, SBL_POLLS
    call sbl_f_reset            ; once more; a DSP still in 90h swallows
.reset_ok:                      ; every later open's commands (silence)
    mov al, 0xD3               ; speaker off now that the DSP takes commands
    call sbl_dsp_wr
    mov byte [sbl_hisp], 0
.out:
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_unpin - give back what the stream held of the heap (SPEC.md 34.5.2)
; in:  a stream just stopped ([sbl_str_act] = 0, the channel masked)
; out: nothing; clobbers nothing (flags)
;
; A DIRECT stream pinned the pool (verb 0) and gets it declared movable again:
; the chip is masked, so the compactor may have it. A double-buffered one
; claimed the 8KB buffer and frees it here - freeing is safe with the worker
; still alive, because its every write is an act+gen-verified IF=0 chunk and
; act is already 0. Outside every cli window: both are kernel calls.
; -----------------------------------------------------------------------------
sbl_unpin:
    push ax
    push dx
    mov ax, [sbl_direct]        ; AL = direct, AH = ext (the next byte)
    or al, al
    jz .buf
    mov word [sbl_direct], 0
    or ah, ah                   ; an external ring pinned nothing of ours
    jnz .out                    ; (SPEC.md 34.5.3)
    mov dx, [sbl_poolseg]
    mov ax, sbl_reloc
    call OSAPI_MEM_MOVABLE
    jmp short .out
.buf:
    call sbl_dma_put
.out:
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_v_status - verb 3: poll a stream (SPEC.md 20.3 - THE notification
;                mechanism; there are no sound events)
;
; in:       AH = handle
; out:      AX = 0 playing / 1 underrun-paused / 2 ended (watchdog-stopped)
;           with DX = bytes consumed (ring mode: free-running mod 65536 -
;           the owner works in deltas, SPEC.md 34.5); or AX = 0FFFFh stale
;           (CF = 1, DX = 0)
; clobbers: nothing else (flags)
;
; ANY-TASK (SPEC.md 20.3): the hcheck and the two loads are one pushf/cli
; window (SPEC.md 34.3) - a stale handle must read STALE, never the
; successor stream's {state, consumed} through a close+reopen it was
; preempted across.
; -----------------------------------------------------------------------------
sbl_v_status:
    pushf
    cli
    call sbl_hcheck
    jc .stale
    mov al, [sbl_str_state]
    mov ah, 0
    mov dx, [sbl_consumed]
    popf
    clc
    ret
.stale:
    popf
    mov ax, 0xFFFF
    xor dx, dx
    stc
    ret

; -----------------------------------------------------------------------------
; sbl_v_ppos - verb 9: verb 3 with DX = the bytes PLAYED, exactly (SPEC.md
;              34.5.1)
; in/out:   as verb 3
;
; Verb 3's count advances one whole block per block IRQ, so between IRQs it
; says where the card WAS - 93 ms of 22 kHz, 372 ms of XT mode's 5.5 kHz -
; and a display that wants where the card IS had to estimate the rest from
; ticks, guessing when the report was raised. The 8237 knows: channel 1's
; count is how far the DMA has got into the block playing now, so this is
; verb 3's count plus that, under the same cli window, and no estimate.
;
; ONE RACE, and it is the IRQ this cli is holding off: the DMA can already be
; in the NEXT half while the ISR that counts the last one is pending. Then the
; half the count names is not [sbl_play], and the finished block is added
; here as the ISR is about to add it. A record stream, a paused or ended one
; and a stream with no IRQ armed answer verb 3's count unchanged.
; -----------------------------------------------------------------------------
sbl_v_ppos:
    pushf
    cli
    call sbl_hcheck
    jc sbl_v_status.stale
    push bx
    push cx
    mov al, [sbl_str_state]
    mov ah, 0
    mov dx, [sbl_consumed]
    cmp byte [sbl_str_dir], 0
    jne .out                    ; recording: verb 3's count is the answer
    cmp al, SBL_ST_PLAY
    jne .out
    cmp byte [sbl_expect], 0
    je .out
    push ax
    call sbl_dleft              ; CX = bytes left in this DMA cycle
    cmp byte [sbl_direct], 0
    je .dbuf
    mov bx, [sbl_rmask]         ; DIRECT (SPEC.md 34.5.2): the cycle is the
    lea ax, [bx+1]              ; ring, so AX = RL - left is the ring offset
    sub ax, cx                  ; the chip reads next, and the bytes played
    mov cx, dx                  ; are consumed plus how far that is past
    and cx, bx                  ; consumed's own ring offset - which is right
    sub ax, cx                  ; with the IRQ pending too, where the double
    and ax, bx                  ; buffer below needs a case for it
    jmp short .add
.dbuf:
    mov bx, [sbl_half]
    cmp byte [sbl_auto], 0
    je .single
    mov ax, bx                  ; auto-init: one cycle is BOTH halves
    shl ax, 1
    sub ax, cx                  ; AX = bytes into the double buffer
    cmp ax, bx
    jb .h0
    sub ax, bx                  ; the second half is playing
    cmp byte [sbl_play], 1
    je .add
    jmp short .fin              ; ...and the ISR has not flipped to it yet
.h0:
    cmp byte [sbl_play], 0
    je .add
.fin:
    add dx, bx                  ; the finished block the pending ISR counts
    jmp short .add
.single:
    mov ax, bx                  ; single-cycle: one cycle is one half, and a
    sub ax, cx                  ; terminal count (CX = 0 after the inc) is
.add:                           ; the whole half, not yet counted
    add dx, ax
    pop ax
.out:
    pop cx
    pop bx
    popf
    clc
    ret

; sbl_dleft - CX = the bytes left in the open stream's DMA cycle, off the
; 8237's selected 8-bit count register, bytes left - 1 (FFFFh at
; terminal count), or THE 16-BIT CHANNEL's (SPEC.md 34.5.5), which counts
; WORDS - its register, at C2h + 4 x its index, is words left - 1. IF = 0:
; the flip-flop is shared state (verb 9, and the block IRQ's direct ring).
; Clobbers AL
sbl_dleft:
    test byte [sbl_fmt], SND_FMT_16
    jnz .w16
    push dx
    mov dx, [sbl_dmaport]       ; (a word: its high byte is 0)
    inc dx
    out 0x0C, al                ; flip-flop clear (any value)
    in al, dx                  ; selected channel's count: lo...
    mov cl, al
    in al, dx                  ; ...hi
    mov ch, al
    inc cx
    pop dx
    ret
.w16:
    push dx
    out 0xD8, al                ; flip-flop clear (any value)
    mov dl, [sbl_hdma]          ; DX = C6h/CAh/CEh, the channel's count:
    shl dl, 1                   ; C2h + 4 x (channel - 4)
    shl dl, 1
    add dl, 0xC2 - 4 * 4
    mov dh, 0
    in al, dx
    mov cl, al
    in al, dx
    mov ch, al
    inc cx
    shl cx, 1
    pop dx
    ret

; -----------------------------------------------------------------------------
; sbl_v_read - verb 5: copy recorded (or staged) bytes out of a grant
;
; in:       SI = source offset in SND_SEG (inside a grant the caller owns),
;           CX = bytes, DI = destination offset in the CALLER's segment
;           (BX, threaded per-call by slot 0x00CC's wrapper - SPEC.md 20.3)
; out:      AX = 0 ok / 7 refused (range not inside the caller's grant);
;           CF mirrors
; clobbers: nothing else (flags; ES restored per SPEC.md 1)
;
; The kernel-staged copy OUT - verb 6's exact mirror (SPEC.md 34.6):
; packages never hold an ES pointer into SND_SEG. No handle: the grant
; owns the bytes, so captured data stays readable after the stream that
; recorded it closes, until the grant is freed. Works on every machine,
; like verbs 6-7 - the pool exists wherever SND_SEG does. ANY-TASK
; (SPEC.md 20.3): the segment arriving in a register is what made it so -
; a parked .bss word could be overwritten by the next caller's wrapper
; while this caller sat preempted right here, and the rep movsb below
; would then WRITE into the wrong package's segment.
;
; sbl_v_stage - verb 6: copy caller data into a grant (SPEC.md 34.6)
;
; in:       SI = source offset in the CALLER's segment (BX, threaded
;           per-call by slot 0x00CC's wrapper - SPEC.md 20.3), CX = bytes,
;           DI = destination offset in SND_SEG (inside a grant the caller
;           owns)
; out:      AX = 0 ok / 7 refused (range not inside the caller's grant);
;           CF mirrors
; clobbers: nothing else (flags; ES restored per SPEC.md 1)
;
; The kernel-staged copy in: packages never hold an ES pointer into
; SND_SEG (SPEC.md 2.2, the dsk_get_dir idiom). ANY-TASK (SPEC.md 20.3) -
; the sbl_v_read register rationale, in the read direction. A worker's own
; teardown cannot free the grant under this copy (deferred to
; OSAPI_TASK_ALIVE, SPEC.md 34.6); the residual same-package race is the
; SPEC.md 34.6 author rule: never verb-7-free a grant your worker may be
; mid-stage into.
; -----------------------------------------------------------------------------
sbl_v_stage:
    mov bp, 1                   ; BP = 1: the pool is the DESTINATION. BP is
    jmp short sbl_v_rw          ; ours: the kernel banks it round every
                                ; driver call, and sbl_stream_op spent it
sbl_v_read:
    xor bp, bp                  ; BP = 0: the pool is the SOURCE
; sbl_v_rw - verbs 5 and 6 are one body: the range check is on the pool's
; side (SI for a read, DI for a stage) and the copy runs the other way.
; DX is not touched, so it is not saved
sbl_v_rw:
    push cx
    push si
    push di
    push es
    jcxz .ok                    ; nothing to copy is trivially fine
    push si
    or bp, bp
    jz .chk                     ; a read range-checks the SOURCE...
    mov si, di                  ; ...a stage the DESTINATION
.chk:
    call sbl_grant_chk
    pop si
    jc .e7
    cld
.copy:                          ; IN CHUNKS, THE POOL SEGMENT RE-DERIVED PER
    jcxz .ok                    ; CHUNK UNDER IF=0 (SPEC.md 66.5.5): the pool
    mov ax, SBL_DCHUNK          ; is movable and this runs on the CALLER's
    cmp cx, ax                  ; task, which the compactor's park handshake
    jae .csz                    ; never asks - a worker preempted mid-copy
    mov ax, cx                  ; would resume through a stale segment. A
.csz:                           ; chunk cannot be preempted; between chunks
    sub cx, ax                  ; the word is read again, and a compaction is
    pushf                       ; atomic against this task (sch_lock)
    cli
    push cx
    mov cx, ax
    mov es, [sbl_poolseg]       ; a stage: ES:DI = the grant, in the POOL
    push ds                     ; claim, and DS:SI the caller's (the segment
    mov ds, bx                  ; the slot wrapper threaded in BX - the
    or bp, bp                   ; staging copy IS the v3 boundary, SPEC.md
    jnz .go                     ; 20.3/34.6) - a read, the two exchanged:
    push ds                     ; DS:SI the pool, ES:DI the caller's own
    push es                     ; segment (a package's DI is an offset in
    pop ds                      ; its OWN segment, never the kernel's)
    pop es
.go:
    SBL_MOVS
    pop ds
    pop cx
    popf
    jmp .copy
.ok:
    xor ax, ax                  ; (CF = 0)
    jmp short .out
.e7:
    mov ax, 7
    stc
.out:
    pop es
    pop di
    pop si
    pop cx
    ret

; -----------------------------------------------------------------------------
; sbl_v_grant - verb 7: staging-pool grants (SPEC.md 20.3/34.6)
;
; in:       AH = 0 alloc (CX = bytes; out SI = grant offset) or 1 free
;           (SI = grant offset)
; out:      AX = 0 ok (alloc: SI = offset) / 7 bad size, unknown sub-op,
;           not the caller's grant, or an open stream still reads from the
;           grant being freed (close it first) / 8 no space; CF mirrors
; clobbers: nothing else (flags)
;
; ANY-TASK (SPEC.md 20.3): alloc's scan+claim was always one pushf/cli
; unit inside sbl_grant_alloc; the FREE path's find -> live-stream-overlap
; check -> clear is now one window too (SPEC.md 34.3) - lock-free, a free
; racing an open on another task could clear a grant the just-opened
; stream reads from, exactly what the overlap check exists to refuse.
; -----------------------------------------------------------------------------
sbl_v_grant:
    push bx
    push dx
    or ah, ah
    jz .alloc
    cmp ah, 1
    jne .e7
                                ; read - outside the window is fine)
    pushf
    cli
    call sbl_grant_find
    jc .e7f
    cmp byte [sbl_str_act], 1   ; refused while an open stream reads from
    jne .fok                    ; this grant (SPEC.md 20.3 verb 7): the
    mov ax, [sbl_str_off]       ; refill task would copy unowned bytes -
    cmp ax, [sbl_gr_off+bx]     ; and a later alloc's, once re-granted
    jb .fok
    mov dx, [sbl_gr_off+bx]
    add dx, [sbl_gr_size+bx]
    dec dx                      ; DX = the grant's last byte (off+size can
    cmp ax, dx                  ; be 0x10000 exactly: compare last bytes)
    jbe .e7f                    ; live stream inside: close it first
.fok:
    mov word [sbl_gr_act+bx], 0
    popf
    call sbl_pool_put           ; ...and the pool itself if that was the last
    jmp short .ok               ; grant. OUTSIDE the window: this frees
                                ; through the kernel, which takes its own
.e7f:
    popf
.e7:
    mov ax, 7
.err:
    stc
    jmp short .out
.alloc:
    call sbl_grant_alloc        ; with (force-freed at teardown, 34.3)
    jc .err                     ; AX already 7/8
.ok:
    xor ax, ax                  ; (CF = 0)
.out:
    pop dx
    pop bx
    ret

; =============================================================================
; The refill machinery (SPEC.md 34.5): the transient kernel task and the
; grant -> double-buffer copies.
; =============================================================================

; -----------------------------------------------------------------------------
; sbl_fill_guard - one buffer half, act+gen-guarded: the refill task's fill,
;                  and verb 0's priming fills (which publish act first)
;
; in:       BX = half (0/1), DH = the stream generation this task serves;
;           [sbl_str_off]/[sbl_fed]/[sbl_total] current
; out:      nothing; on success [sbl_fed] is advanced and the half's valid
;           flag published (linear: 0x80 tail pad; ring: one whole half,
;           never padded - SPEC.md 34.5 rule 1)
; clobbers: nothing (flags)
;
; The plain fill with a per-chunk act+gen teardown rule - and since
; verb 0's priming publishes the record before it fills, the ONLY fill: the
; un-guarded sbl_fill_half it once primed with is gone. The refill
; task runs with IF=1 and can be preempted anywhere across a close+reopen
; on the UI task; the un-guarded fill validated availability against one
; stream and then advanced the SUCCESSOR's [sbl_fed] (ring: to fed >
; total, making total - fed read ~0xF800 and flooding unstaged ring bytes
; through both availability checks) and could scribble a half the
; successor had already primed. So: the availability check, the counter
; reads and the [sbl_fed] advance are ONE pushf/cli window that verifies
; act + generation FIRST (advancing fed inside that window is safe - only
; the same-generation refill task reads it, and a gen that moves later
; means open rewrote it anyway); the grant -> half copy and the linear
; silence pad run in SBL_DCHUNK pieces, each its own act+gen-verified
; window (the destination half is the successor's too - a mismatch stops
; at the chunk edge); and the valid flag is published only under a final
; verified window, so a half is never published against a moved
; generation. Both source and destination live in SND_SEG (DS = ES =
; SND_SEG for the movs); kernel state is read before each switch.
; -----------------------------------------------------------------------------
sbl_fill_guard:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov es, [sbl_seg]
    xor di, di                  ; DI = half * [sbl_half]: the destination
    or bx, bx                   ; ([sbl_half] already carries the wide case,
    jz .dsh                     ; verb 0 having committed it)
    mov di, [sbl_half]
.dsh:
    add di, [sbl_sbase]         ; ...from the buffer's first offset
    pushf
    cli
    cmp byte [sbl_str_act], 1   ; verify INSIDE the window, before any
    jne .bail                   ; counter is read or advanced: a task
    cmp dh, [sbl_gen]           ; parked here across a close+reopen must
    jne .bail                   ; never touch the successor's counters
    mov ax, [sbl_total]
    sub ax, [sbl_fed]           ; AX = available (free-running-safe in
    jz .bail                    ; BOTH modes; <= RL in ring mode by the
    cmp byte [sbl_ring_on], 0   ; feed bound)
    je .lin
    cmp ax, [sbl_half]          ; ring: whole halves only, never pad -
    jb .bail                    ; short of one half is the normal underrun
    mov si, [sbl_fed]           ; path (SPEC.md 34.5 rule 1)
    and si, [sbl_rmask]         ; physical = str_off + (fed & (RL-1))
    add si, [sbl_str_off]
    mov cx, [sbl_half]
    xor bp, bp                  ; BP = silence pad: none in ring mode
    add [sbl_fed], cx
    jmp short .claimed
.bail:                          ; the first window's refusals, within reach
    jmp .dead                   ; of a SHORT jump: the four tests above fall
                                ; through on the path every fill takes
.lin:
    mov si, [sbl_str_off]       ; SI = grant + progress: the source
    add si, [sbl_fed]
    mov cx, ax
    cmp cx, [sbl_half]
    jbe .cok
    mov cx, [sbl_half]
.cok:
    mov bp, [sbl_half]          ; BP = silence pad after the data
    sub bp, cx
    add [sbl_fed], cx
.claimed:
    popf                        ; counters are claimed under this gen; the
    cld                         ; copy itself runs in guarded chunks
.copy:
    jcxz .pad
    mov ax, SBL_DCHUNK          ; AX = this chunk's size
    cmp cx, ax
    jae .csz
    mov ax, cx
.csz:
    sub cx, ax                  ; CX = remaining after this chunk
    pushf
    cli
    cmp byte [sbl_str_act], 1   ; re-verify per chunk (IF=0 excludes the
    jne .dead                   ; switch): a close+reopen on another task
    cmp dh, [sbl_gen]           ; must not see this copy scribble a half
    jne .dead                   ; the successor primed
    push cx
    mov cx, ax
    push ds
    mov ds, [sbl_poolseg]       ; DS = the POOL: the grant is there now, the
    SBL_MOVS                    ; destination half is in the DMA claim (ES)
    pop ds
    pop cx
    popf
    jmp .copy
.pad:
    mov cx, bp                  ; CX = pad remaining (linear short data)
.padc:
    jcxz .publish
    mov si, SBL_DCHUNK          ; SI's source duty is done: chunk size now
    cmp cx, si
    jae .psz
    mov si, cx
.psz:
    sub cx, si
    pushf
    cli
    cmp byte [sbl_str_act], 1   ; the pad writes the same shared half, so
    jne .dead                   ; it carries the same per-chunk guard
    cmp dh, [sbl_gen]
    jne .dead
    push cx
    mov cx, si
    mov al, 0x80                ; 8-bit unsigned silence
    rep stosb
    pop cx
    popf
    jmp .padc
.publish:
    pushf
    cli
    cmp byte [sbl_str_act], 1   ; publish only if every chunk landed under
    jne .dead                   ; this generation - a half must never go
    cmp dh, [sbl_gen]           ; valid after the generation moved
    jne .dead
    mov byte [sbl_valid+bx], 1
.dead:                          ; (first-window refusals fall out the same
                                ; way: nothing claimed, nothing published)
    popf
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_refill - one refill pass (task context)
;
; in:       DH = the stream generation this task serves
; out:      nothing
; clobbers: nothing (flags)
;
; Fills the half the DSP needs next first, then the other - both through
; sbl_fill_guard, whose act+gen-verified windows keep a pass preempted
; across a close+reopen from acting on the successor stream. Then the
; resume check: an underrun-paused stream whose next half is now valid
; continues - flags, expectation, watchdog and ports in ONE pushf/cli
; window (SPEC.md 34.3), which RE-CHECKS act and generation first: a close
; (or teardown) that ran between the checks above and the window must not
; see D4h/14h re-arm a stream it already stopped, nor the ISR scribble a
; released record.
; -----------------------------------------------------------------------------
sbl_refill:
    push ax
    push bx
    mov bl, [sbl_play]          ; the half the DSP wants next, first
    xor bh, bh
    call .half
    xor bl, 1
    call .half
    cmp byte [sbl_paused], 0
    je .done
    mov bl, [sbl_play]          ; paused: can we continue?
    xor bh, bh
    cmp byte [sbl_valid+bx], 0
    je .done                    ; still starved
    pushf
    cli
    call sbl_live               ; re-verify under IF=0: closed since the
    jne .skip                   ; checks above, or superseded by a newer open?
    call sbl_resume             ; D4h / re-arm (SPEC.md 34.5)
.skip:
    popf
.done:
    pop bx
    pop ax
    ret
.half:                          ; fill half BX if invalid and data exists:
    cmp byte [sbl_valid+bx], 0  ; availability, the counter ops, the copy
    jne .hout                   ; and the valid publish all run act+gen-
    call sbl_fill_guard         ; guarded (sbl_fill_guard's rule) - a
.hout:                          ; task parked here across a close+reopen
    ret                         ; must never act on the successor stream

; -----------------------------------------------------------------------------
; sbl_refill_task - the transient stream-pacing task (SPEC.md 34.5)
;
; Spawned by verb 0 (task_spawn arg: DL = owning instance -> T_INST,
; DH = the stream generation it serves). Copies grant -> double-buffer
; halves as the ISR flags them consumed, resumes an underrun-paused stream,
; and exits - via task_exit, never ret - when the stream is closed, torn
; down, superseded by a newer open, or stopped by the watchdog. No resident
; sound task exists (rejected, SPEC.md 34.5): this slot and its stack come
; from the ordinary dynamic pool and return to it with the stream.
; -----------------------------------------------------------------------------
; The loop is sbl_refill_task, below; this is one pass of it.
sbl_refill_pass:
    call OSAPI_TASK_PARK        ; ...and the heap compactor waits on THIS
                                ; (SPEC.md 66.5.5). Here, at the head of the
                                ; pass, is the one point in this task that
                                ; provably holds no pointer into the pool:
                                ; sbl_refill loads [sbl_poolseg] itself and
                                ; returns before we come back round, and its
                                ; every window re-verifies act + generation,
                                ; so a close while parked here is seen there.
                                ; Without the call no claim this driver owns
                                ; could ever be compacted
    jmp sbl_refill

; -----------------------------------------------------------------------------
; sbl_refill_task - the refill loop, the driver's one worker (SPEC.md 34.5).
; A record stream has none: the card writes the caller's ring and the caller
; reads it (SPEC.md 34.6.4), so this paces playback and nothing else.
; -----------------------------------------------------------------------------
sbl_refill_task:
    mov byte [sbl_wtask], 1     ; detach waits on this (SPEC.md 51.7): our
.loop:
    call sbl_live               ; closed / torn down, or superseded by a
    jne .die                    ; newer stream?
    cmp byte [sbl_str_state], SBL_ST_END
    je .die                     ; watchdog-stopped: nothing left to pace
    call sbl_refill_pass
    mov ax, 1                   ; a block is >= 1.7 ticks at the 22kHz
    call OSAPI_TASK_SLEEP       ; ceiling: one-tick pacing always keeps up
    jmp .loop
.die:
    mov byte [sbl_wtask], 0     ; ...and clears it as its last act but one
    xor ax, ax                  ; AX = 0: this worker is exiting (SPEC.md
    call OSAPI_DRV_TASK         ; 51.7). NEVER RETURNS

; =============================================================================
; Tick, teardown and boot glue (called from snd.inc, SPEC.md 34.5/34.7)
; =============================================================================

; -----------------------------------------------------------------------------
; sbl_tick - the stream watchdog (SPEC.md 34.5), a snd_tick leaf
;
; in:       IF = 0, DS = this image, ES = KERNEL_SEG, behind the snd_live
;           gate; AX/DX/BP free; DF is the interrupted code's
; out:      nothing
; clobbers: AX, DX
;
; A block IRQ that fails to arrive within ~2x the block period stops the
; stream instead of hanging the owner: halt, stop expecting, state = ended.
; The refill task exits on seeing the state; the owner sees it via verb 3
; and closes. Idle cost: one compare and a branch.
; -----------------------------------------------------------------------------
sbl_tick:
    cmp byte [sbl_str_act], 1
    jne .out
    cmp byte [sbl_expect], 0 ; only while a transfer is armed (paused /
    je .out                     ; ended streams expect nothing)
    cmp byte [sbl_str_state], SBL_ST_PLAY
    jne .out
%ifdef PICOMEM
    cmp byte [pm_up], 0         ; only a card pm_init configured: pm_runaway
    je .nopm                    ; is in the PicoMEM's run, which a machine
    call pm_runaway             ; without one hands back (SPEC.md 34.15.1).
.nopm:                          ; A channel 1 racing at bus speed: mask it
%endif                          ; (SPEC.md 34.10.5)
    dec word [sbl_wd]
    jnz .out
    SDG_WDOGHOOK
    call sbl_halt               ; the IRQ never came: stop the stream
    mov byte [sbl_expect], 0
    mov byte [sbl_str_state], SBL_ST_END
.out:
    ret

; -----------------------------------------------------------------------------
; sbl_release_inst - force-release every SB grant an instance holds
;
; in:       AL = instance slot
; out:      nothing
; clobbers: nothing (flags)
;
; snd_release_inst's SB leg (SPEC.md 34.3): closes a live stream the dying
; instance owns (its refill task exits at the next wake) and frees every
; staging grant stamped with it. A closed package can never leave a
; dangling stream or a leaked grant.
; -----------------------------------------------------------------------------
sbl_release_inst:
    push bx
    cmp al, [sbl_nfinst]        ; a format it held and never spent (SPEC.md
    jne .nofmt                  ; 34.5.5): its slot's next owner must not
    mov byte [sbl_nfmt], 0      ; open with it
.nofmt:
    cmp byte [sbl_str_act], 1
    jne .grants
    cmp al, [sbl_str_inst]
    jne .grants
    call sbl_stop_stream
.grants:
    xor bx, bx
.g:
    cmp word [sbl_gr_act+bx], 0
    je .next
    cmp [sbl_gr_act+bx], al
    jne .next
    mov word [sbl_gr_act+bx], 0
.next:
    add bx, 2
    cmp bx, SBL_GMAX*2
    jb .g
    call sbl_pool_put           ; a dying instance may have held the last one
    pop bx
    ret

; =============================================================================
; Attach and detach - the driver half of what used to be boot-time kernel
; wiring (SPEC.md 51.4)
; =============================================================================

;SBL_WANT: the double buffer's claim in KB, and all of it the chip's
SBL_WANT   equ SBL_DMASZ / 1024

; -----------------------------------------------------------------------------
; sbl_attach - bring the card sbl_find found up as the DSP tier
; in:  nothing (DRVV_ATTACH after sbl_find, or DRVV_TIER's "on")
; out: CF = 0 attached; CF = 1 and AL = DRVE_HW (no card) or DRVE_TWICE -
;      and in either case NOTHING is hooked and NOTHING is held (SPEC.md 51.2)
; clobbers: AX (flags)
;
; IT CLAIMS NOTHING (SPEC.md 34.5.2). The 8KB double buffer was claimed here
; and held for the session, whether or not anything ever played - and the
; streams that matter now play straight out of their own ring and never touch
; it. A double-buffered stream claims it at open and frees it at close, so an
; idle card costs the heap its image and not a byte more, and DRVE_MEM moved to
; where memory is actually wanted: verb 0 and verb 4 answer 8.
;
; IT SCANS NOTHING EITHER: the six-base scan and the IRQ discovery ran once,
; in sbl_find, at the driver's attach (SBL_ONCE). What a tier change re-does
; is the DSP reset at the base that scan settled, then the hook on the line
; the discovery settled. A card that has stopped answering is refused as
; DRVE_HW, as the scan would have refused it - and so is a card with NO usable
; line (none confirmed, or IRQ 5 refused on an XT, 34.5.6): the DSP tier is
; then not published, the OPL2 still is, and a Control Panel that turns the
; tier on reports the refusal as it reports any other. No toast: the machine
; boots working, on FM.
; -----------------------------------------------------------------------------
sbl_attach:
    cmp byte [sbl_up], 0
    jne .twice                  ; ALREADY ATTACHED, so somebody attached twice
                                ; and that is a bug in the CALLER - not a fact
                                ; about the machine, and not something to
                                ; recover from quietly. Refuse before the state
                                ; reset and before the first port write, so a
                                ; live stream, the hooked vector and the running
                                ; DSP are all exactly as they were
    cmp word [sbl_base], 0
    je .nohw                    ; sbl_find found no card at the attach...
    cmp byte [sbl_irq], 0xFF
    je .nohw                    ; ...or no line it can use (SPEC.md 34.5.6)
    call sbl_state_init         ; before any port write: a re-attach starts clean
    push cx
    call sbl_f_reset0           ; 65536 polls: the scan's slow-DSP allowance
    pop cx
    jc .nohw
    mov ax, [sbl_base]          ; the block IRQ's ACK port: 2xEh, and 2xFh
    add ax, 0x0E                ; only while a 16-bit stream plays (SPEC.md
    mov [sbl_ackp], ax          ; 34.5.5). EVEN, so that is bit 0
    call sbl_hook               ; sbl_isr on the line sbl_find settled
    mov byte [sbl_up], 1        ; publish LAST (SPEC.md 29.2): the stream
    clc                         ; verbs test this and nothing else
    ret
.nohw:
    mov al, DRVE_HW
    stc
    ret
.twice:
    mov al, DRVE_TWICE
    stc
    ret

; -----------------------------------------------------------------------------
; sbl_dma_get - claim the double buffer, if it is not already held
; in:  nothing
; out: CF = 0 and [sbl_seg]/[sbl_page]/[sbl_dmaoff] set; CF = 1 the heap has
;      nothing page-safe, and nothing changed
; clobbers: nothing (flags)
;
; **The 8237 has no register for address bits 16..19.** Port 83h holds them
; for channel 1 and the chip never carries into them, so a transfer that
; would cross a 64KB PHYSICAL boundary wraps to the start of its page and
; plays the wrong memory. OSAPI_MEM_CLAIM_DMA_HI moves that test inside the
; allocator's own scan (SPEC.md 50.3), and CX = AX because the chip addresses
; all 8KB. From the TOP (SPEC.md 50.3.2), the door for a buffer the hardware
; holds the address of.
;
; NOT DECLARED MOVABLE, and it does not need to be: it lives exactly as long
; as one double-buffered stream (sbl_unpin frees it), and for all of that the
; chip may be pointed at it. So sbl_ring_reloc is gone - SPEC.md 66.6.4's
; three words are recomputed at every claim instead.
; -----------------------------------------------------------------------------
sbl_dma_get:
    cmp word [sbl_seg], 0
    jne .ok                     ; a watchdog-ended stream's, still held
    push ax
    push cx
    push dx
    mov ax, SBL_DMASZ           ; THE HMA FIRST (SPEC.md 2.10.8): on a 286 with
    call OSAPI_MEM_HMA          ; `.cold` up there, 8KB the heap never sees -
    jnc .got                    ; one 64KB physical page, as the chip needs
    mov ax, SBL_WANT * 64       ; (paragraphs), all of it the page-safe
    mov cx, ax                  ; head, from the top
    push bx
    mov bl, MEMP_CLAIM_HI + MEMP_CONV
    call OSAPI_MEM_P            ; out CF, DX = base segment
    pop bx
    jc .fail
    xor ax, ax                  ; (a heap claim starts at its offset 0)
.got:
    mov [sbl_seg], dx
    mov [sbl_sbase], ax         ; ...and every CPU access is from AX on
    push bx
    push ax
    mov bl, SEG_LIN             ; ...and the two words the base decides: the
    call OSAPI_SEG              ; buffer's offset inside its 64KB physical
    pop cx                      ; page (the low 16 bits of base x 16) and
    pop bx                      ; which page that is - asked, because under
                                ; kern_mega DX is a selector (MC7)
    add ax, cx                  ; ...from the block's first offset, which
    adc dl, 0                   ; carries into the page above 1MB
    mov [sbl_dmaoff], ax
    mov [sbl_page], dl
    clc
.fail:                          ; (CF = 1 from the claim)
    pop dx
    pop cx
    pop ax
.ok:                            ; (CF = 0: `jne` after a compare with 0)
    ret

; sbl_dma_put - free the double buffer if it is held. Clobbers nothing.
; Never from inside a cli window: it frees through the kernel.
sbl_dma_put:
    push dx
    mov dx, [sbl_seg]
    or dx, dx
    jz .out
    push ax
    xor ax, ax                  ; an HMA block: AX = 0 gives DX back - and
    call OSAPI_MEM_HMA          ; CF = 1 for anything that is not one, a heap
    pop ax                      ; claim's segment being below F000 and no
    jnc .gone                   ; block's ever (SPEC.md 2.10.8): the heap's
    call OSAPI_MEM_FREE         ; free is then the answer
.gone:
    mov word [sbl_seg], 0
.out:
    pop dx
    ret

; -----------------------------------------------------------------------------
; sbl_xrl - an external ring's length from its size code (SPEC.md 34.5.3)
; in:  AL = the open flags; out: AX = RL = 4096 << AL bits 4-5; clobbers CL
; sbl_xctl - its control words' far pointer: [sbl_extctl] = DI:SI + RL
; in:  DI:SI = the ring, [sbl_rmask] = RL - 1; out: nothing; clobbers AX
; sbl_wdset - the watchdog's period: [sbl_wd_rst] = [sbl_wd] = DX:AX / BX + 3
; in:  DX:AX = the dividend, BX = the rate; out: AX = the period; clobbers DX
; Verb 0 and verb 4 each had a copy of all three.
; -----------------------------------------------------------------------------
sbl_xrl:
    mov cl, SND_OPENF_RLSH
    shr al, cl
    and al, 3
    mov cl, al
    mov ax, 4096
    shl ax, cl
    ret

sbl_xctl:
    lea ax, [si+1]
    add ax, [sbl_rmask]
    mov [sbl_extctl], ax
    mov [sbl_extctl+2], di
    ret

sbl_wdset:
    div bx
    add ax, 3
    mov [sbl_wd_rst], ax
    mov [sbl_wd], ax
    ret

; -----------------------------------------------------------------------------
; sbl_ring_phys - where the 8237 would see a ring in the pool (SPEC.md 34.5.2)
; in:  SI = the ring's offset in [sbl_rseg] - the pool, or an external ring's
;      own claim (SPEC.md 34.5.3) - and [sbl_rmask] = RL - 1
; out: CF = 0 the whole ring is inside one 64KB physical page, AX = its offset
;      in that page and DL = the page; CF = 1 it straddles one. Either way
;      [sbl_xoff]/[sbl_xpage] = AX/DL - both callers wanted them there, and
;      a refused open has published nothing that reads them
; clobbers: DH (flags)
; -----------------------------------------------------------------------------
sbl_ring_phys:
    push cx
    push bx
    mov dx, [sbl_rseg]
    mov bl, SEG_LIN             ; the pool's base, low 16 bits and its page:
    call OSAPI_SEG              ; asked, a selector under kern_mega (MC7)
    pop bx
    add ax, si                  ; + the ring's offset in the pool, carrying
    adc dl, 0                   ; into the page
    push ax
    add ax, [sbl_rmask]         ; the ring's last byte: a carry out of the
    pop ax                      ; low 16 bits is a page crossed (pop, pop
    pop cx                      ; and mov leave the flags alone)
    mov [sbl_xoff], ax
    mov [sbl_xpage], dl
    ret

; -----------------------------------------------------------------------------
; sbl_reloc - THE HEAP COMPACTOR MOVED THE STAGING POOL (SPEC.md 66.2/66.5.5)
; in:  BX = the base segment it WAS at, DX = the base it is at NOW.
;      DS = CS = ours, ES = KERNEL_SEG. The bytes have already moved.
; out: nothing; every register preserved
;
; ONE WORD, and that is a property of the design rather than luck. A grant is
; an OFFSET into the pool, never a segment - sbl_grant_alloc hands out spans
; and sbl_grant_chk bounds them - and no client ever sees the pool at all,
; because the staging copy IS the v3 boundary (SPEC.md 20.3/34.6): a package's
; DI is an offset in its OWN segment and the driver `rep movsb`s across. So
; nothing outside this file derives anything from [sbl_poolseg], and nothing
; inside it keeps a copy.
;
; ...EXCEPT THE 8237, while a DIRECT stream plays out of the pool (SPEC.md
; 34.5.2) - and that is why verb 0 pins the pool for such a stream and
; sbl_unpin declares this proc again only once the channel is masked. So the
; compactor never calls this with the chip pointed at the pool.
; -----------------------------------------------------------------------------
sbl_reloc:
    cmp bx, [sbl_poolseg]
    jne .out
    mov [sbl_poolseg], dx
.out:
    ret

; -----------------------------------------------------------------------------
; sbl_pool_get - claim the staging pool, if it is not already held
;
; in:  CX = the grant about to be asked of it (1..SBL_POOLKB KB)
; out: CF = 0 and [sbl_poolseg]/[sbl_poolsz] usable; CF = 1 the heap could
;      not fund it and NOTHING changed
; clobbers: nothing (flags)
;
; SIZED TO THE ASK (SPEC.md 34.6.3). It was a flat SBL_POOLKB, walking down
; in 4KB tiers when the heap would not fund it - so a Tracker playing an 8KB
; ring held a 20KB pool, and a 16KB one held 4KB it never touched. Now the
; first grant decides: its size in PARAGRAPHS (it was whole KB until SPEC.md
; 50.3.7's door), at least SBL_POOLMIN KB so a small first grant leaves room
; beside it. A later grant that does not fit GROWS the
; pool (sbl_pool_grow). And the tiers are gone because they cannot help: a
; pool smaller than the grant it was claimed for is a refusal either way, and
; the callers that can live with less - Tracker, Audio, the Recorder - already
; tier their own grant and ask again.
;
; PAGE-SAFE WHEN IT CAN BE (SPEC.md 34.5.2): OSAPI_MEM_P's MEMP_CLAIM_HI with
; the whole pool as the head (OSAPI_MEM_CLAIM_DMA_HI's claim, in paragraphs),
; so a ring granted out of it is one the 8237 can play in place - which is
; what spares the 8KB double buffer. From the TOP, the door
; for memory a chip is pointed at (SPEC.md 50.3.2); movable all the same, the
; compactor honouring the head (SPEC.md 66.4.2). When the heap has no such run
; the plain claim is the fallback: the pool still works, and a stream out of
; it takes the copy path as every stream used to.
; -----------------------------------------------------------------------------
sbl_pool_get:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp word [sbl_poolseg], 0
    jne .ok                     ; already held: grants share one claim
    call sbl_para               ; AX = CX in PARAGRAPHS (SPEC.md 50.3.7): a
    cmp ax, SBL_POOLMIN * 64    ; grant is a package's BYTE count, so a
    jae .min                    ; whole KB of it was half a granule more on
    mov ax, SBL_POOLMIN * 64    ; average for as long as the pool is held
.min:
    mov si, ax                  ; SI = the ask, across both asks (DX is the
    mov cx, ax                  ; door's output either way). The whole pool
    mov bl, MEMP_CLAIM_HI + MEMP_CONV       ; is the chip's HEAD, and the head in
    call OSAPI_MEM_P            ; paragraphs is exactly the ask. What is
    jnc .got                    ; GRANTED past it - the granule's slack - is
                                ; page-safe too, with no head to say so: the
                                ; base is 512-aligned (the DISK class, no
                                ; MEMP_CPU) and a page edge is a multiple of
                                ; 512, so an edge the ask's last byte does
                                ; not reach is at least a granule further on.
                                ; The pool keeps going top-down (SPEC.md
                                ; 50.3.2), and on kern_mega a head takes it
                                ; bottom-up, as the KB door did (14.55)
    mov ax, si
    xor cx, cx                  ; not page-safe, but a pool all the same
    call OSAPI_MEM_P            ; (BL is still MEMP_CLAIM_HI: kept)
    jc .fail
.got:
    call sbl_pool_set           ; the base, and [sbl_poolsz] = what was GRANTED
    mov ax, sbl_reloc           ; ...and it is MOVABLE (SPEC.md 66.5.5): a
    call OSAPI_MEM_MOVABLE      ; LATE claim, so it lands wherever the heap
                                ; is by then (docs/FIELD-NOTES.md 2)
.ok:
    clc
.fail:                          ; (both refusals arrive with CF = 1)
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_pool_grow - make room in a held pool for one more grant of CX bytes
; in:  CX = the grant that did not fit; no stream open
; out: CF = 0 the pool is bigger now (and may have moved); CF = 1 it is at its
;      ceiling or the heap refused, and nothing changed
; clobbers: nothing (flags)
;
; OSAPI_MEM_P's MEMP_REGROW (OSAPI_MEM_REGROW in paragraphs), which extends in
; place when it can and moves otherwise,
; the page-safe head re-honoured either way (SPEC.md 50.3). It adds the WHOLE
; grant at the top rather than the shortfall, because a pool with room that is
; not contiguous is the case this is reached in as often as a small one. Never
; with a stream open: a direct one is playing out of this very claim, and a
; double-buffered one has a worker copying from it.
; -----------------------------------------------------------------------------
sbl_pool_grow:
    push ax
    push bx
    push cx
    push dx
    call sbl_para               ; AX = the grant in PARAGRAPHS...
    mov dx, [sbl_poolsz]        ; DX = the pool in paragraphs: always what a
    mov cl, 4                   ; claim GRANTED, so a whole number of them
    shr dx, cl                  ; (sbl_pool_set)
    add ax, dx                  ; ...plus the pool
    cmp ax, SBL_POOLKB * 64
    jbe .ask
    mov ax, SBL_POOLKB * 64     ; the ceiling (a recording holds up to it)
    cmp ax, dx
    jbe .fail                   ; ...and the pool is already there
.ask:
    mov dx, [sbl_poolseg]
    mov bl, MEMP_REGROW         ; out CF, DX = the base NOW, AX = the
    call OSAPI_MEM_P            ; paragraphs granted (SPEC.md 50.3.7)
    jc .fail
    call sbl_pool_set           ; 1,280 paragraphs at the ceiling, 20,480
    CLC_OR_STC .fail
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; sbl_pool_set - the pool's claim is DX, AX paragraphs of it GRANTED: both
; words stored, [sbl_poolsz] in BYTES - at most SBL_POOLKB's 1,280
; paragraphs, so a word holds it, and the slack is the pool's. The tail
; sbl_pool_get and sbl_pool_grow shared. Clobbers AX, CL (flags)
sbl_pool_set:
    mov [sbl_poolseg], dx
    mov cl, 4
    shl ax, cl
    mov [sbl_poolsz], ax
    ret

; sbl_para - AX = CX bytes in PARAGRAPHS, rounded up (CX up to 0xFFFF): the
; same 17-bit sum the KB helper it replaced took, shifted 4 rather than 10.
; Flags.
sbl_para:
    push cx
    mov ax, cx
    add ax, 15                  ; the carry is bit 16 of the sum...
    rcr ax, 1                   ; ...and comes back in as bit 15
    mov cl, 3
    shr ax, cl                  ; 17 bits >> 4 in all
    pop cx
    ret


; -----------------------------------------------------------------------------
; sbl_pool_put - release the staging pool once the last grant has gone
;
; in:  nothing
; out: nothing; a no-op while any grant record is live
; clobbers: nothing (flags)
;
; Called from the two places a grant record is cleared, and from detach.
; **Never from inside their pushf/cli windows** - this frees through the
; kernel's API, and the claim table takes its own critical section.
; -----------------------------------------------------------------------------
sbl_pool_put:
    push ax
    push bx
    push dx
    cmp word [sbl_poolseg], 0
    je .out                     ; nothing held
    xor bx, bx
.g:
    cmp word [sbl_gr_act+bx], 0
    jne .out                    ; somebody still holds bytes in it
    add bx, 2
    cmp bx, SBL_GMAX*2
    jb .g
    mov dx, [sbl_poolseg]
    call OSAPI_MEM_FREE
    xor ax, ax
    mov [sbl_poolseg], ax
    mov [sbl_poolsz], ax
.out:
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_detach - stop everything, unhook, and give the memory back
; in:  nothing
; out: nothing. CANNOT FAIL (SPEC.md 51.2), and MUST NOT RETURN until the
;      refill/drain worker is gone - the kernel frees our image next.
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
sbl_detach:
    push ax
    push cx
    push dx
    push di
    cmp byte [sbl_up], 0
    je .out
    mov byte [sbl_up], 0        ; no new stream can open from here on
    cmp byte [sbl_str_act], 0
    je .quiet
    call sbl_stop_stream        ; halt the DSP and clear the record; the
                                ; worker's own loop test is sbl_str_act, so
                                ; this is what tells it to die
.quiet:
    mov cx, 40                  ; ...and WAIT for it, bounded in real TICKS
.wait:                          ; (~2s): 40 bare yields pass in microseconds
    call OSAPI_GET_TICKS        ; against a worker that sleeps a tick between
    mov dx, ax                  ; passes, and timed out with it still asleep.
.tk:                            ; This wait is best-effort ordering - the
    cmp byte [sbl_wtask], 0     ; worker's last card touch before the DSP
    je .gone                    ; reset below - not the survival guarantee:
    call OSAPI_TASK_YIELD       ; the KERNEL waits for the death itself
    call OSAPI_GET_TICKS        ; ([drv_wcnt], cleared inside task_exit) in
    cmp ax, dx                  ; drv_unload, before the image is freed
    je .tk                      ; (SPEC.md 51.7). Same tick still: yield again
    loop .wait
.gone:
    call sbl_unhook             ; vector, mask and DSP back as we found them
    mov di, sbl_gr_act          ; every grant is void once the card is gone,
    mov cx, SBL_GMAX * 2        ; so the pool can go with it
    xor al, al
    call snd_fill
    call sbl_pool_put
    call sbl_dma_put            ; ...and the buffer LAST, after the vector is
.out:                           ; gone: freeing it first would leave a live
    pop di                      ; IRQ pointing into the next claim
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_unhook - quiesce the card for reboot (SPEC.md 34.7)
;
; in:       nothing (snd_unhook calls this after the speaker restore)
; out:      nothing
; clobbers: nothing (flags)
;
; The mirror image of the discovery hook: mask the IRQ at the 8259, reset
; the DSP (silences any transfer and returns it to its power-on state),
; restore the saved vector. A never-hooked card needs nothing.
; -----------------------------------------------------------------------------
sbl_unhook:
    push ax
    push bx
    push cx
    push es
    cmp byte [sbl_hooked], 0
    je .out
    call sbl_cell               ; mask the line first: no IRQ mid-teardown
    mov cx, 2000                ; DSP reset - the probe's own routine, the
    call sbl_f_reset            ; scan's per-base budget (~10ms of ISA reads)
    pushf                       ; restore the saved vector (ES:BX still
    cli                         ; sbl_cell's: sbl_f_reset keeps both)
    mov ax, [sbl_oldvec]
    mov [es:bx], ax
    mov ax, [sbl_oldvec+2]
    mov [es:bx+2], ax
    popf
    mov byte [sbl_hooked], 0
.out:
    pop es
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_state_init - store the module's .bss before the services publish
;
; in:       nothing (called from sbl_attach)
; out:      sbl_zb..sbl_ze zeroed, then [sbl_str_inst] = 0xFF and
;           [sbl_half] = SBL_HALF. NOT the card's facts - [sbl_base], the
;           version, [sbl_irq] - which sbl_find settles once a load
; clobbers: nothing (flags)
;
; ONE FILL over the run SBL_STATE lays out for it, rather than a store per
; cell - the cells were already one record in all but their order, and the
; run is exactly the cells an attach must start from zero.
; -----------------------------------------------------------------------------
sbl_state_init:
    push ax
    push cx
    push di
    mov di, sbl_zb
    mov cx, sbl_ze - sbl_zb
    xor ax, ax
    call snd_fill
    dec ax                      ; AL = 0xFF
    mov [sbl_str_inst], al
    mov word [sbl_half], SBL_HALF
    pop di
    pop cx
    pop ax
    ret

; =============================================================================
; The DSP reset (the scan's, sbl_unhook's and a tier change's)
; =============================================================================

; -----------------------------------------------------------------------------
; sbl_f_reset - reset the DSP at [sbl_base] and wait for 0AAh (far-local)
;
; in:       [sbl_base], CX = poll budget (0 = 65536) - or sbl_f_reset0,
;           which sets CX = 0 itself
; out:      CF = 0 a DSP answered; CF = 1 nothing there
; clobbers: AL, CX (flags)
; -----------------------------------------------------------------------------
sbl_f_reset0:                   ; ...with CX = 0: the 65,536-poll budget,
    xor cx, cx                  ; the attach's and the slow-DSP allowance
sbl_f_reset:
    push dx
    mov dx, [sbl_base]
    add dx, 6                   ; 2x6h: reset
    mov al, 1
    out dx, al
    push cx
    add dx, 8                   ; hold >= 3us: 8 ISA reads of 2xEh
    mov cx, 8
.dly:
    in al, dx
    loop .dly
    sub dx, 8
    pop cx
    xor al, al
    out dx, al
    add dx, 8                   ; 2xEh: data-available status
.poll:
    in al, dx
    test al, 0x80
    jz .next
    sub dx, 4                   ; 2xAh: read the identity byte
    in al, dx
    add dx, 4
    cmp al, 0xAA
    je .ret                     ; (an EQUAL compare: CF = 0)
.next:
    loop .poll
    stc
.ret:
    pop dx
    ret                         ; near: called from sbl_f_probe (same CS)


; =============================================================================
; The line's hook (SPEC.md 34.5). Discovery ran at the attach (sbl_f_irqdisc,
; SBL_ONCE); this puts sbl_isr on the line it found, at every sbl_attach.
; =============================================================================

; -----------------------------------------------------------------------------
; sbl_hook - put sbl_isr on [sbl_irq] (mouse_init order: mask, save the old
;            vector and install, unmask). It stays until sbl_unhook.
; in:       [sbl_irq] a line, [sbl_hooked] = 0
; clobbers: nothing
; -----------------------------------------------------------------------------
sbl_hook:
    push ax
    push bx
    push cx
    push es
    call sbl_cell               ; mask...
    pushf                       ; ...save the old vector + install sbl_isr
    cli
    mov ax, sbl_isr
    xchg ax, [es:bx]
    mov [sbl_oldvec], ax
    mov ax, cs                  ; sbl_isr lives in this driver's segment
    xchg ax, [es:bx+2]
    mov [sbl_oldvec+2], ax
    popf
    mov byte [sbl_hooked], 1
    not ch                      ; ...and unmask
    in al, 0x21
    and al, ch
    out 0x21, al
    pop es
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_cell - ES = 0, BX = [sbl_irq]'s IVT cell, CH = its 8259 mask bit, and
; the line MASKED at the 8259 - the first thing both its callers do with it
; clobbers: AL, CL (flags) - sbl_hook's and sbl_unhook's one computation
; -----------------------------------------------------------------------------
sbl_cell:
    xor bx, bx
    mov es, bx
    mov cl, [sbl_irq]
    mov ch, 1
    shl ch, cl
    mov bl, cl
    add bl, 8                   ; IRQ n -> int 8+n
    shl bx, 1
    shl bx, 1
    in al, 0x21
    or al, ch
    out 0x21, al
    ret


; =============================================================================
; SBL_ONCE - THE SOUND BLASTER'S ATTACH-ONLY HALF (SPEC.md 34.5, 34.15.1):
; the reset scan, the IRQ discovery with its IRQ 5 test, the candidate stubs
; and their tables. sound.asm expands it past snd_keepmix through sbl_find,
; once a load, so none of it is resident after the attach. A tier change
; re-uses what it settled ([sbl_base], the version, [sbl_irq]) - whether a
; card is in the machine, and on which line, cannot change until a reload.
; =============================================================================
%macro SBL_ONCE 0

; ESS setup is discarded with the other attach-only code (SPEC.md 34.5.8).
; This is the card's direct configuration interface, as used by Linux es18xx,
; not the bus-wide ISA PnP address/write/read-data protocol. No LDN is written.
; in: DSP/version found, default DMA 1; out: selected DMA/ports, or DMA FFh
; clobbers AX/flags; keeps every other register. All DSP waits are bounded.
; FFh only on evidence: Audio 1 read back on 0/2 (or the XT disk's 3) with
; no usable channel to move, or a route write that did not read back. A part
; or port that cannot be confirmed keeps DMA 1, as before 34.5.8.
sbl_ess_setup:
    cmp word [sbl_verhi], 0x0103    ; DSP 3.01 ([sbl_verlo] follows)
    jne .done
    push bx
    push cx
    push dx
    push si
    mov al, 0xE7
    call sbl_dsp_wr
    jc .reset
    call sbl_dsp_rd
    jc .reset
    cmp al, 0x68
    jne .reset
    call sbl_dsp_rd
    jc .reset
    and al, 0xF0
    cmp al, 0x80
    jne .reset
    mov byte [sbl_essid], 1     ; an AudioDrive (ES688 through ES1869): its
                                ; mixer has AuxB at 3Ah (mix_probe, 34.15)
    call sbl_f_reset0           ; drain/reset before any resource changes
    jc .out                     ; unanswered: sbl_attach's own reset decides
    push es
    xor ax, ax
    mov es, ax
    call sbl_irq5_taken         ; CF = 1: an XT disk controller on IRQ 5 - the
    pop es                      ; IBM/Xebec/ST11 class, whose DMA is 3
    sbb si, si                  ; SI = FFFFh: DMA 3 is the disk's (34.5.8)
    mov dx, [sbl_base]
    add dx, 4
    pushf
    cli
    mov al, 0x40
    out dx, al
    inc dx
    call sbl_ess_din
    cmp al, 0x18
    jne .unlock                ; 688/1688 or another part: no config writes
    call sbl_ess_din
    or al, 1                    ; 68h (ES1868) or 69h (ES1869)
    cmp al, 0x69
    jne .unlock
    call sbl_ess_din
    mov ah, al
    call sbl_ess_din            ; AX = the configuration port
    test al, 7
    jnz .unlock
    cmp ax, 0x100
    jb .unlock
    cmp ax, 0xFF8
    ja .unlock
    xchg ax, dx
    mov cx, [sbl_base]
    mov al, 0x60
    call sbl_ess_rd
    cmp al, ch
    jne .unlock
    mov al, 0x61
    call sbl_ess_rd
    cmp al, cl
    jne .unlock                ; floating/misdirected config port
    mov al, 0x74
    call sbl_ess_rd
    mov bl, al                 ; original Audio 1 route
    mov al, 0x75
    call sbl_ess_rd
    mov bh, al                 ; original Audio 2 route
    mov cl, bl
    call sbl_ess_ok
    je .route
    mov cl, bh                 ; e.g. BIOS 0,3: move the allocated 3 to Audio 1
    call sbl_ess_ok
    je .second
    cmp bl, 3                  ; Audio 1 on 0 or 2, or the XT disk's 3 with
    jbe .refuse                ; nothing to move (never 1: that is usable);
                               ; not 0..3 (4 = none or unreadable): DMA 1
.unlock:                       ; as before
    popf
    jmp short .out
.second:
    mov ax, 0x7504             ; disconnect Audio 2 before assigning its DMA
    call sbl_ess_wr
    mov al, 0x75
    call sbl_ess_rd
    cmp al, 4
    jne .undo
.route:
    mov ah, 0x74
    mov al, cl
    call sbl_ess_wr
    mov al, 0x74
    call sbl_ess_rd
    cmp al, cl
    jne .undo
    cmp cl, 1                   ; publish only the route that read back:
    je .unlock                  ; DMA 1 is what sbl_find's cells say already
    mov word [sbl_dma], 0x0603  ; DMA 3, address port 06h...
    mov byte [sbl_pageport], 0x82   ; ...and page register 82h
    jmp short .unlock
.undo:
    mov ah, 0x74
    mov al, bl
    call sbl_ess_wr
    mov ah, 0x75
    mov al, bh
    call sbl_ess_wr             ; a refused tier leaves the firmware routes
.refuse:
    mov byte [sbl_dma], 0xFF
    jmp short .unlock
.reset:
    call sbl_f_reset0           ; 65536 polls, as sbl_attach's reset: a slow
.out:                           ; non-ESS DSP clears its unknown E7h state, and
    pop si                      ; a dead one is refused there, not guessed here
    pop dx
    pop cx
    pop bx
.done:
    ret

; CL = a route, SI = FFFFh when DMA 3 is the XT disk's. ZF = 1 usable: 1, or
; 3 when the disk does not own it. Nothing else changed.
sbl_ess_ok:
    cmp cl, 1
    je .ret
    cmp cl, 3
    jne .ret
    test si, si
.ret:
    ret

; DX = configuration index port. AL = index -> AL = value; DX kept.
sbl_ess_rd:
    out dx, al
    inc dx
    in al, dx
    dec dx
    ret

; DX = configuration index port, AH = index, AL = value; AX/DX kept.
sbl_ess_wr:
    xchg al, ah
    out dx, al
    inc dx
    xchg al, ah
    out dx, al
    dec dx
    ret

; At least 10 us, then AL = a read of DX: the identity's sequential reads,
; with ISA I/O cycles between them, not a CPU-speed-dependent delay loop,
; on fast hosts too. AH/CX/DX kept.
sbl_ess_din:
    push cx
    mov cx, 32
.delay:
    in al, 0x80
    loop .delay
    pop cx
    in al, dx
    ret

sbl_essid:  db 0                ; 1: E7h named an ESS AudioDrive. Attach-only
                                ; like its one reader, mix_probe: each load
                                ; reads it from the file as 0
sbl_bases:                      ; the pinned scan order (SPEC.md 34.2)
    dw 0x220, 0x240, 0x210, 0x230, 0x250, 0x260, 0

sbl_dsc_irqn: db 7, 5, 3, 2     ; IRQ candidates, pinned order (SPEC.md 34.5)
sbl_dsc_t:                      ; per candidate, in the same order: the IVT
    dw 0x3C, sbl_stub7, 0       ; byte offset (int 0Fh/0Dh/0Bh/0Ah), then a
    dw 0x34, sbl_stub5, 0       ; FAR POINTER that sbl_f_irqdisc's .swap
    dw 0x2C, sbl_stub3, 0       ; exchanges with the vector: the stub goes
    dw 0x28, sbl_stub2, 0       ; in and the old vector lands here, and the
SBL_DSC_N    equ 4              ; second swap puts both back. The segment
                                ; words are stamped with our CS first


; =============================================================================
; The IRQ-discovery candidate stubs (.text - interrupt handlers, so SPEC.md
; 33 bars them from far even though discovery itself is cold). Each records
; its candidate index in sbl_dsc_fired ONLY after the 2xEh bit-7 read
; confirms the DSP asserted the line. A confirm-failed interrupt is still
; a real one when the 8259 holds its in-service bit - the candidates are
; force-unmasked for the window, so an unrelated device on 2/3/5 can fire
; - and gets an EOI; only line 7 can be truly spurious, decided by the
; OCW3 0Bh in-service read exactly as in sbl_isr (SPEC.md 34.5).
; =============================================================================
sbl_stub7:
    push ax
    mov al, 0
    jmp short sbl_stub_c
sbl_stub5:
    push ax
    mov al, 1
    jmp short sbl_stub_c
sbl_stub3:
    push ax
    mov al, 2
    jmp short sbl_stub_c
sbl_stub2:
    push ax
    mov al, 3
sbl_stub_c:
    push dx
    push ds
    mov ah, al                  ; AH = candidate index (AL becomes scratch)
    SBL_DSCS dx, dl             ; DS = ours, like sbl_isr's
    or ah, ah                   ; candidate 0 (IRQ 7) first proves it is not
    jnz .accept                 ; the 8259's spurious-IRQ-7 artifact:
    mov al, 0x0B                ; OCW3 - the next 0x20 read returns the
    out 0x20, al                ; in-service register
    in al, 0x20
    test al, 0x80               ; ISR bit 7 clear = spurious: no ack, no
    jz .out                     ; EOI, no record (sbl_isr's split, 34.5)
.accept:
    mov dx, [sbl_base]          ; accept-on-fire: 2xEh is read as the SB-
    add dx, 0x0E                ; side ACK and nothing else - its bit 7
    in al, dx                   ; means "response byte waiting" and F2h
                                ; queues none on real DSPs or 86Box
                                ; (SPEC.md 34.5 - the QEMU-only 0xAA is
                                ; why a bit-7 "confirm" once shipped)
    mov [sbl_dsc_fired], ah     ; the discovery loop reads this
    mov al, 0x20                ; a stray from an unrelated device on
    out 0x20, al                ; 2/3/5 still needs its EOI either way,
                                ; or its whole priority level wedges
.out:
    pop ds
    pop dx
    pop ax
    iret


; -----------------------------------------------------------------------------
; sbl_find - the reset scan, then the IRQ discovery (DRVV_ATTACH only)
; out: [sbl_base] (0 = none), the version, [sbl_auto], [sbl_irq] (0FFh = no
;      usable line), [sbl_hdma]; clobbers: AX (flags)
; -----------------------------------------------------------------------------
sbl_find:
    mov word [sbl_dma], 0x0201  ; DMA 1, address port 02h (the port's high
    mov byte [sbl_pageport], 0x83   ; byte is never written), page 83h
    call sbl_f_probe
    or al, al
    jz .ret
    call sbl_ess_setup
    cmp byte [sbl_dma], 0xFF
    jne .irq
    mov byte [sbl_irq], 0xFF     ; identified ESS with unusable resources
    ret
.irq:
    call sbl_f_irqdisc
    call sbl_f_aiprobe          ; does the channel's auto-init WRAP? (34.5.9)
    cmp byte [sbl_verhi], 4     ; a DSP 4.xx: its 16-bit channel too
    jb .ret                     ; (SPEC.md 34.5.5)
    call sbl_hdma_find
.ret:
    ret

; -----------------------------------------------------------------------------
; sbl_hdma_find - an SB16's 16-bit DMA channel, IF ONE CAN BE PROGRAMMED
;                 (SPEC.md 34.5.5)
; in:  a DSP 4.xx found ([sbl_base]) - sbl_find asks, once a load, and
;      snd_sb_pub reads [sbl_hdma] at every tier-on
; out: [sbl_hdma] = 5, 6 or 7, or 0 - and no flag means anything: sbl_find,
;      the one caller, reads the byte
; clobbers: nothing (flags)
;
; Two facts, both asked of the hardware. CT1745 mixer register 81h names the
; card's DMA channels (bits 5-7 = 5-7), and an SB16 jumpered with none of
; them high has no 16-bit path here. Then the second 8237 itself: the
; channel is masked and its address register written and read back, because
; an SB16 in an XT's 8-bit slot reports DMA 5 and there is no controller at
; C0h-DFh to answer - the bus floats FFh. The register is the channel's own,
; masked and reprogrammed at every start, so the pattern left in it is
; harmless.
; -----------------------------------------------------------------------------
sbl_hdma_find:
    push ax
    push cx
    push dx
    mov dx, [sbl_base]          ; ([sbl_hdma] is 0 already: the image's zero
                                ; state, and this runs once, at the attach a
                                ; freshly loaded image gets first)
    add dx, 4
    mov al, 0x81
    pushf
    cli
    out dx, al
    inc dx
    in al, dx                   ; bits 5-7: DMA 5, 6, 7
    popf
    mov cl, 5
    shr al, cl
    jz .no                      ; no high channel at all
    mov ah, 4
.bit:                           ; the lowest one named
    inc ah
    shr al, 1
    jnc .bit
    mov al, ah                  ; AL = the mask byte, its index on the second
                                ; 8237 | 4 - which for 5, 6 and 7 IS the
                                ; channel number again
    mov dl, ah
    shl dl, 1
    shl dl, 1
    add dl, 0xC0 - 4 * 4        ; DX = C4h/C8h/CCh, its address register:
    mov dh, 0                   ; C0h + 4 x (channel - 4)
    pushf
    cli
    out 0xD4, al                ; masked
    out 0xD8, al                ; flip-flop clear
    mov al, 0x5A
    out dx, al
    mov al, 0xA5
    out dx, al
    out 0xD8, al
    in al, dx
    mov cl, al                  ; CL = the low byte read back...
    in al, dx
    mov ch, al                  ; ...CH the high
    popf
    cmp cx, 0xA55A
    jne .no
    mov [sbl_hdma], ah
.no:
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; sbl_f_aiprobe - does the 8-bit channel's AUTO-INIT reload its count?
;                 (SPEC.md 34.5.9, docs/FIELD-NOTES.md 70)
; in:  sbl_find, after the discovery: [sbl_auto], [sbl_base], [sbl_irq]
; out: [sbl_auto] = 0 when the 8237 shows the STPC signature, so every
;      stream takes the single-cycle path (14h, re-armed per block)
; clobbers: AX (flags) - sbl_find's, the one caller, which clobbers it too
;
; An STPC 486's integrated 8237 reloads channel 1's ADDRESS at an auto-init
; terminal count and not its COUNT: from the first TC on it reads base/0000
; for good and moves one byte over and over, while the card's own block
; counter raises IRQs as if it were playing. Every auto-init regime froze at
; the first wrap there (1Ch, 90h, demand mode, any order, any cycle, any
; buffer); 14h re-armed per block played. So it is ASKED, once a load: a
; 16-byte auto-init cycle of SILENCE (80h, sbl_aip_sil in this attach-only
; tail - the card PLAYS what it reads, and "speaker off" mutes nothing on an
; SB16 or in 86Box's SB 2.0: a cycle of the BIOS data area was the first
; sound of the session, and the DAC held its last byte after), the card's
; line masked, then 2,048 samples of the channel ([sbl_dma], its own ports
; and status bit) after its first TC. A sample anywhere
; but {base, 0000} is a reload, and auto-init stays; all of them there is
; the signature, and it goes. No TC at all is no answer, and changes
; nothing - the conservative way round, because a false "broken" costs a
; working card its auto-init regimes and a missed one costs what it cost.
; Not on a PicoMEM, whose DMA is its own (SPEC.md 34.10).
; -----------------------------------------------------------------------------
SBL_AIP_LEN  equ 16             ; the cycle, a paragraph: aligned, so it
                                ; never crosses a 64KB page
sbl_aip_sil: times 2 * SBL_AIP_LEN - 1 db 0x80  ; the paragraph inside it
sbl_f_aiprobe:
    mov ax, [sbl_auto]          ; AL = [sbl_auto], AH = [sbl_irq] (the next
    or al, al                   ; byte): auto-init and a line found, or
    jz .ret                     ; nothing to ask. AX is sbl_find's to clobber
    inc ah
    jz .ret
%ifdef PICOMEM
    cmp byte [pm_up], 0
    jne .ret
%endif
    push bx
    push cx
    push dx
    push si
    mov cl, [sbl_irq]           ; the card's line, masked for the probe: the
    mov ah, 1                   ; master 8259's, as every line sbl_dsc_irqn
    shl ah, cl                  ; offers is
    in al, 0x21
    push ax                     ; the mask as it was (AL)
    or al, ah
    out 0x21, al
    call sbl_f_reset0
    jc .rest
    mov al, 0x40                ; the stream's own time constant
    call sbl_dsp_wr
    mov al, 0xD3
    call sbl_dsp_wr
    in al, 0x08                 ; status: retire a stale TC bit
    mov dx, ds                  ; the silence's linear address: asked, a
    mov bl, SEG_LIN             ; selector under kern_mega (MC7)
    call OSAPI_SEG
    add ax, sbl_aip_sil + 15    ; up to its first paragraph...
    adc dl, 0
    and al, 0xF0
    mov si, ax                  ; SI = the base the samples compare with
    mov ch, dl                  ; ...CH its page, CL auto-init read (the
    mov cl, 0x59                ; channel is sbl_dma_auto's)
    mov bx, SBL_AIP_LEN - 1
    call sbl_dma_auto
    mov al, 0x48                ; one block = the cycle, then 1Ch
    call sbl_dsp_wr3
    mov al, 0x1C
    call sbl_dsp_wr
    mov cl, [sbl_dma]
    mov ah, 1                   ; AH = the channel's TC bit in the status
    shl ah, cl
    mov dx, [sbl_dmaport]       ; DX = its address port, the count's next
    mov cx, 0xFFFF              ; the first terminal count, bounded
.tc:
    in al, 0x08
    test al, ah
    jnz .got
    loop .tc
%ifdef SNDDIAG
    mov al, 3                   ; none: no answer, auto-init stays
%endif
    jmp short .done
.got:
    mov cx, 2048
.s:
    pushf
    cli
    out 0x0C, al                ; flip-flop clear (any value)
    in al, dx
    mov bl, al
    in al, dx
    mov bh, al                  ; BX = the address
    inc dx
    in al, dx
    mov ah, al
    in al, dx                   ; AL:AH = the count
    dec dx
    popf
    cmp bx, si
    jne .ok
    or ah, al                   ; (AL is the next flip-flop clear's, as it
    jnz .ok                     ; always was)
    loop .s
    mov byte [sbl_auto], 0      ; the signature, every sample: single-cycle
%ifdef SNDDIAG
    mov al, 2
    jmp short .done
%endif
.ok:
%ifdef SNDDIAG
    mov al, 1                   ; a reload: auto-init stays
%endif
.done:
    SDG_SET sdg_aip, al         ; (AL above is the record's alone)
    mov al, [sbl_dma]
    or al, 4
    out 0x0A, al                ; the channel masked, as every start expects
    mov al, 0xD0                ; stop; then 14h of ONE byte the masked
    call sbl_dsp_wr             ; channel never serves, which hands the
    xor bx, bx                  ; card a new transfer and so DROPS what the
    mov al, 0x14                ; cycle buffered (Bochs's SB16 passes a
    call sbl_dsp_wr3            ; flushed buffer to its resampler, whose
                                ; state then bent the first stream's
                                ; phase); then DAh, ending the transfer
    mov al, 0xDA                ; (sbl_stop_stream's D0h DAh), then the
    call sbl_dsp_wr             ; reset that leaves 1Ch. Never a reset over
                                ; a live transfer: Bochs ends it with a
                                ; block IRQ the reset then forgets, its line
                                ; left HIGH - no edge, no IRQ, for good
                                ; (SPEC.md 34.5.9)
    call sbl_f_reset0
    mov dx, [sbl_base]
    add dx, 0x0E
    in al, dx                   ; retire the card's IRQ SB-side
.rest:
    pop ax
    out 0x21, al                ; the line's mask as it was
    pop si
    pop dx
    pop cx
    pop bx
.ret:
    ret

sbl_dsc_fired: db 0             ; discovery: confirmed candidate index
sbl_dsc_mask: db 0              ; discovery: saved 8259 mask

; -----------------------------------------------------------------------------
; sbl_dsp_rd - read one byte from the DSP (the scan's E1h answer is the only
;              byte this driver reads, so it is attach-only too)
; in:       [sbl_base] set
; out:      CF = 0, AL = byte; CF = 1 nothing arrived (timeout, AL trash)
; clobbers: CX, DX - sbl_f_probe, the one caller, banks both (AH is kept)
; -----------------------------------------------------------------------------
sbl_dsp_rd:
    mov dx, [sbl_base]
    add dx, 0x0E                ; 2xEh: read-buffer status
    mov cx, SBL_POLLS
.poll:
    in al, dx
    test al, 0x80               ; bit 7 set = data available
    jnz .ok
    loop .poll
    stc
    jmp .out
.ok:
    sub dx, 4                   ; 2xAh: read data (CF = 0: 2xEh less 4 does
    in al, dx                   ; not borrow)
.out:
    ret


; -----------------------------------------------------------------------------
; sbl_f_probe - the SB reset scan + version gate (far body; SPEC.md 34.2)
;
; in:       nothing (DS = the driver's segment; attach-time, from the
;           DRVV_ATTACH probe)
; out:      AL = 1 present - [sbl_base] set, DSP version read via E1h,
;           [sbl_auto] decided (>= 2.00); AL = 0 absent
; clobbers: AH (the attach probe holds nothing in it); nothing else
;
; Scan order pinned: {220h,240h,210h,230h,250h,260h}, a bounded poll budget
; per base (an absent bus floats FFh and fails the 0AAh compare fast); one
; slow retry on 220h for a present-but-slow DSP (SPEC.md 34.2). Presence is
; published by the caller AFTER this returns - publish-last.
; -----------------------------------------------------------------------------
sbl_f_probe:
    push bx
    push cx
    push dx
    push si
    cld
    mov si, sbl_bases
.base:
    lodsw
    or ax, ax
    jz .retry                   ; list exhausted: one slow retry on 220h
    mov [sbl_base], ax
    mov cx, 2000                ; ~10ms of ISA status reads per base
    call sbl_f_reset
    SDG_SCANHOOK
    jc .base                    ; (.retry is past the answer: one jump here)
.found:
    mov al, 0xE1                ; DSP version: the auto-init strategy gate
    call sbl_dsp_wr
    jc .no
    call sbl_dsp_rd
    jc .no
    mov ah, al                  ; (sbl_dsp_rd keeps AH)
    call sbl_dsp_rd
    jc .no
    xchg al, ah                 ; AL = major, AH = minor...
    mov [sbl_verhi], ax         ; ...and [sbl_verlo] follows [sbl_verhi]
    cmp al, 2                   ; >= 2.00: auto-init DMA (SPEC.md 34.5). CF =
    sbb al, al                  ; below 2.00... AL = 0FFh below, 0 at or
    inc ax                      ; above... AL = 0 below, 1 at or above
    mov [sbl_auto], al
    mov al, 1                   ; [sbl_base] is the base the scan accepted
    jmp short .out
.retry:
    mov word [sbl_base], 0x220
    call sbl_f_reset0           ; 65536 polls: the ~100ms slow-DSP allowance
    SDG_SCANHOOK
    jnc .found
.no:
    xor ax, ax                  ; AL = 0, the answer...
    mov [sbl_base], ax          ; **AND THE SCAN'S OWN SCRATCH WITH IT** (SPEC.md
                                ; 51.11.2.1). This cell is the scan's cursor as
                                ; well as its answer - `.retry` above writes
                                ; 0x220 into it to make one slow attempt at the
                                ; head of the list - so a machine with no DSP
                                ; anywhere left this routine having REFUSED and
                                ; still naming a base. `sbl_attach` reads AL and
                                ; is not fooled; `snd_hwinfo` reads this WORD and
                                ; was, so an AdLib-only machine - where the OPL
                                ; attaches, the driver stays mounted and the
                                ; suspend therefore asks - published
                                ; `BLASTER=A220 D1 T1`: a Sound Blaster at 220h,
                                ; on DMA 1, that is not in the machine.
                                ; `sbl_state_init` cannot cover this, running
                                ; BEFORE the probe rather than after it
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret                         ; near: .fartext is retired here

; -----------------------------------------------------------------------------
; sbl_f_irqdisc - IRQ discovery orchestration (far body; SPEC.md 34.5)
;
; in:       nothing (DRVV_ATTACH, by way of sbl_find: IF = 1 and the tick
;           live - the wait needs it, and pm_wait's header has the
;           measurement that it is)
; out:      AL = 1 - [sbl_irq] = the line; AL = 0 - [sbl_irq] = 0FFh, no
;           candidate confirmed (retried once) or IRQ 5 refused (34.5.6).
;           NOTHING is left hooked: sbl_attach hooks the line
; clobbers: nothing else (flags)
;
; ATTACH-ONLY (SBL_ONCE, past snd_keepmix): it ran at the first stream open
; until 2026-10-30, which kept it - and the IRQ 5 test, the stubs and the
; candidate tables - resident on every machine for the life of the session.
; Run once a load, its answer is a fact a tier change re-uses.
;
; Hook all four candidates onto the .text stubs, open their mask bits,
; issue F2h (trigger-8-bit-IRQ, supported by every DSP), and wait ~3 ticks
; for a stub to CONFIRM via 2xEh bit 7 - a coincidental spurious IRQ 7
; fails the confirm and is ignored. Losers are unhooked and the saved PIC
; mask restored before the winner is re-hooked properly.
; -----------------------------------------------------------------------------
sbl_f_irqdisc:
    push bx
    push cx
    push dx
    push si
    push es
    xor ax, ax
    mov es, ax
%ifdef PICOMEM
    cmp byte [pm_up], 0         ; a PicoMEM WE configured (SPEC.md 34.10.1):
    je .nopm                    ; the line is the one we told it, and the F2h
    mov bl, 7                   ; probe below would swap the card's own
    sub bl, [pm_irq]            ; multiplexer vector for a stub and take its
    shr bl, 1                   ; request as the SB's - so no probe at all.
    SDG_SET sdg_imeth, 1
    jmp short .mwin             ; [pm_irq] is 7, 5 or 3 (picomem.inc's
.nopm:                          ; pm_irqs), candidates 0, 1 and 2 of {7,5,3,2}
%endif                          ; - so (7 - n) / 2 is the index outright
    cmp byte [sbl_verhi], 4     ; SB16-class DSP: the CT1745 mixer reads
    jb .probe                   ; the configured line back - register 80h
    mov dx, [sbl_base]          ; via index 2x4h / data 2x5h, magic bits
    add dx, 4                   ; 1 = IRQ2, 2 = IRQ5, 4 = IRQ7, 8 = IRQ10
    mov al, 0x80                ; (QEMU and 86Box agree; SPEC.md 34.5).
    out dx, al                  ; Deterministic: no F2h, nothing hooked or
    inc dx                      ; unmasked until the winner is.
    in al, dx
    SDG_SET sdg_m80, al
    SDG_SET sdg_imeth, 2
    mov bl, 3                   ; IRQ2 -> candidate 3 of {7,5,3,2}
    cmp al, 1
    je .mwin
    mov bl, 1                   ; IRQ5 -> candidate 1
    cmp al, 2
    je .mwin
    mov bl, 0                   ; IRQ7 -> candidate 0
    cmp al, 4
    jne .probe                  ; IRQ10 (slave PIC) or garbage: fall back
.mwin:                          ; to the firing probe below
    jmp .win                    ; (one long jump for the three short ones)
.probe:
    SDG_SET sdg_imeth, 3
    xor si, si                  ; hook the 4 candidates onto the stubs: the
.cs:                            ; stubs are OURS, not the kernel's, and this
    mov [sbl_dsc_t+si+4], cs    ; image may have moved since the last time
    add si, 6
    cmp si, 6 * SBL_DSC_N
    jb .cs
    call .swap                  ; stubs in, the old vectors kept
    in al, 0x21                 ; open the candidates' mask bits
    mov [sbl_dsc_mask], al
    and al, 0x53                ; ~(80h|20h|08h|04h)
    out 0x21, al
    mov byte [sbl_dsc_fired], 0xFF
    mov cx, 2                   ; F2h, retried once (SPEC.md 34.5)
.try:
%ifdef SNDDIAG
    inc byte [sdg_ftry]
%endif
    mov al, 0xF2                ; trigger 8-bit IRQ
    call sbl_dsp_wr
    jc .settle                  ; DSP wedged: nothing will fire
    call OSAPI_GET_TICKS
    mov bx, ax
.wait:
    cmp byte [sbl_dsc_fired], 0xFF
    jne .settle
    call OSAPI_GET_TICKS
    sub ax, bx
    cmp ax, 3                   ; ~165ms per attempt
    jb .wait
    loop .try
.settle:
    mov al, [sbl_dsc_mask]      ; restore the PIC mask...
    out 0x21, al
    call .swap                  ; ...and every candidate's vector
    mov bl, [sbl_dsc_fired]
    cmp bl, 0xFF
    je .none
.win:
    xor bh, bh                  ; the winner: BX = candidate index
    mov al, [sbl_dsc_irqn+bx]
    SDG_SET sdg_iwin, al
    cmp al, 5                   ; IRQ 5 on an XT whose fixed disk (or any
    jne .free                   ; other ROM or driver) already owns it is
    call sbl_irq5_taken         ; REFUSED (SPEC.md 34.5.6): the card would
    jc .taken                   ; play one block and fall silent
.free:
    mov [sbl_irq], al           ; the line: sbl_attach hooks it, and a tier
    mov al, 1                   ; change re-uses it
    jmp short .out
.taken:                         ; (no toast: sbl_attach refuses the DSP
.none:                          ; tier and the OPL2 attaches - 34.5.6)
    mov byte [sbl_irq], 0xFF    ; no usable line, for the session
    xor al, al
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    ret                         ; near: .fartext is retired here
.swap:                          ; ES = 0: every candidate's vector exchanged
    xor si, si                  ; with its far pointer in sbl_dsc_t, each
.sw:                            ; under its own pushf/cli
    mov bx, [sbl_dsc_t+si]
    pushf
    cli
    mov ax, [es:bx]
    xchg ax, [sbl_dsc_t+si+2]
    mov [es:bx], ax
    mov ax, [es:bx+2]
    xchg ax, [sbl_dsc_t+si+4]
    mov [es:bx+2], ax
    popf
    add si, 6
    cmp si, 6 * SBL_DSC_N
    jb .sw
    ret


; -----------------------------------------------------------------------------
; sbl_irq5_taken - is IRQ 5 already someone else's? (SPEC.md 34.5.6)
;
; in:       ES = 0, sbl_f_irqdisc's view of the IVT on every path to .win
; out:      CF = 1 taken: an XT-class machine - OSAPI_CPU_INFO's CPU_8086
;           tier, an 8088/8086/V20 with no slave PIC, whose fixed disk is on
;           IRQ 5 - whose IRQ 5 vector (int 0Dh) points below the system ROM
;           at E000h: into a disk controller's option ROM (the IBM/Xebec
;           ST-506 card hooks it at C800h) or a driver in RAM. Nothing in
;           os8088 hooks IRQ 5, and an unused line's vector is the BIOS's own
;           dummy in its ROM, so a hooked vector is a claim. A 286 or better
;           (an AT, its disk on IRQ 14) is never refused - and kern_mega,
;           which needs one, never reaches the vector read.
;           CF = 0 free
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
sbl_irq5_taken:
    push ax
    call OSAPI_CPU_INFO         ; AL = the tier; every register but AX kept
    cmp al, CPU_8086
    clc                         ; (CLC keeps ZF)
    jne .out                    ; a 286 or better: an AT, the disk on 14
%ifdef SNDDIAG
    push ax
    mov ax, [es:0x0D * 4 + 2]
    mov [sdg_i5seg], ax
    pop ax
%endif
    cmp word [es:0x0D * 4 + 2], 0xE000  ; CF = 1 below E000h: claimed,
.out:                           ; CF = 0 still the system ROM's - nobody's
    pop ax
    ret

; =============================================================================
%endmacro


; =============================================================================
; state (SPEC.md 34.7) - stored by sbl_state_init at attach, before the
; services publish; unreadable until they do. sbl_expect and sbl_under keep
; the names SPEC.md 34.5 pins for them.
;
; A MACRO, EXPANDED BY sound.asm AT THE VERY END OF THE IMAGE, and every cell
; is `db 0`/`dw 0`: os88drv.py takes a driver's trailing zero paragraphs off
; the file and the kernel zeroes them at load (drivers/os88drv.inc), so state
; that sat in the middle of the code shipped on every disk and this does not.
; The cells that start at 0xFF or SBL_HALF are stored by sbl_state_init,
; which every attach runs before anything reads them.
;
; ORDER IS LOAD-BEARING IN ONE PLACE: sbl_zb..sbl_ze is the run sbl_state_init
; clears in one fill, so a cell belongs inside it exactly when an attach must
; start it from zero. Outside it are the claims and the flags an attach must
; NOT reset - [sbl_wtask] (a worker detach timed out on still owns it) and
; [sbl_clip] (the kernel's half of the clip exclusion) among them.
; =============================================================================
%macro SBL_STATE 0
                                ; --- settled ONCE a load by sbl_find ---------
sbl_base:     dw 0              ; DSP base port (220h..260h), 0 = none
sbl_verhi:    db 0              ; DSP version from E1h: major
sbl_verlo:    db 0              ;   minor - FOLLOWS sbl_verhi: sbl_f_probe
                                ;   stores the two as one word
sbl_auto:     db 0              ; 1 = auto-init strategy (DSP >= 2.00, 34.5)
sbl_irq:      db 0              ; discovered IRQ line, 0xFF = none usable
sbl_dma:      db 0              ; 8-bit channel 1 or 3; FFh = ESS refused
sbl_dmaport:  dw 0              ; 2 * channel (address); count is the next
                                ; port. A WORD whose high byte nothing
                                ; writes, so `mov dx, [sbl_dmaport]` is the
                                ; port with no zero-extension - and
                                ; sbl_pageport, the third byte the three
                                ; channel cells were, is at the END of this
                                ; block, so every hot word cell below keeps
                                ; the alignment it had
sbl_hdma:     db 0              ; the SB16's 16-bit DMA channel (5..7), 0 =
                                ; none or no second 8237 (sbl_hdma_find)
sbl_zb:                         ; --- cleared at every attach ----------------
sbl_drqmask:  db 0              ; 4 = keep DMA channel 1 MASKED at every
                                ; start: it races at bus speed while the DSP
                                ; plays (a PicoMEM 1.x on a 286, whose card
                                ; copies without it - picomem.inc's
                                ; pm_runaway sets it). OR'd into the unmask
sbl_hooked:   db 0              ; sbl_isr installed on [sbl_irq]'s vector
sbl_expect:   db 0              ; a block IRQ is legitimate (SPEC.md 34.5)
sbl_under:    dw 0              ; underrun-pause count (debug, cumulative)

sbl_str_act:  db 0              ; stream record: 1 = open
sbl_gen:      db 0              ;   generation = the handle (staleness)
sbl_str_inst: db 0              ;   owning instance (0xFF = kernel)
sbl_str_state: db 0             ;   SBL_ST_* (verb 3)
sbl_str_dir:  db 0              ;   0 = output, 1 = input (SPEC.md 34.6)
sbl_str_off:  dw 0              ;   grant offset the stream reads from
                                ;   (input: captures into)
sbl_str_max:  dw 0              ;   bytes from there to the grant's end
sbl_total:    dw 0              ;   valid bytes (grows via verb 1);
                                ;   input: the capture capacity
sbl_fed:      dw 0              ;   bytes copied into the double buffer
sbl_consumed: dw 0              ;   bytes played (capped at sbl_total);
                                ;   input: bytes drained into the grant
sbl_dpos:     dw 0              ;   DIRECT: the ring offset the 8237 read
                                ;   next at the last block IRQ (34.5.2.1)
sbl_dpm:      db 0              ;   DIRECT: CPU_F_PM at the open - the
                                ;   ISR counts by the 8237 only then
                                ;   (34.5.2.2), else one block an IRQ
sbl_play:     db 0              ;   the half the DSP sounds (input:
                                ;   captures into) next
sbl_valid:    db 0, 0           ;   per-half: refilled since last consumed
                                ;   (input: captured, awaiting drain)
sbl_paused:   db 0              ;   D0h issued; sbl_go_on owed
sbl_tc:       db 0              ;   DSP time constant for the open rate
sbl_ring_on:  db 0              ;   1 = ring mode (SPEC.md 34.5): the three
                                ;   counters are free-running mod 65536 and
                                ;   fills are whole unpadded halves
sbl_rmask:    dw 0              ;   ring: RL-1 (RL = power of two 4096..
                                ;   32768); physical offset of stream byte
                                ;   n = sbl_str_off + (n & sbl_rmask)
sbl_wd:       dw 0              ;   watchdog countdown (snd_tick, 34.5)
sbl_wd_rst:   dw 0              ;   its reload: ~2 block periods in ticks
sbl_half:     dw 0              ;   the open's half size: 2048, or 4096 in
                                ;   the wide-rate regime (SPEC.md 34.5 -
                                ;   the 2x4KB buffer annexes the record
                                ;   ring's first 4KB, idle by half-duplex)
sbl_wide:     db 0              ;   1 = wide: rate via 41h, start via C6h
sbl_hisp:     db 0              ;   1 = SB Pro high-speed: TC + 90h, and
                                ;   sbl_halt masks DMA / sbl_stop_stream resets
sbl_rate:     dw 0              ;   wide: the open rate in Hz (41h operand)
sbl_direct:   db 0              ;   1 = DIRECT (SPEC.md 34.5.2): the card
                                ;   plays the ring in the pool, no double
                                ;   buffer and no refill task
sbl_ext:      db 0              ;   1 = EXTERNAL ring (SPEC.md 34.5.3). MUST
                                ;   follow sbl_direct: verb 0 clears the two
                                ;   with one word store
sbl_adpcm:    db 0              ;   1 = ADPCM4: 7Dh starts it
sbl_oflags:   db 0              ;   verb 0's AH - a TEMP of the same kind:
                                ;   bit 0 (SND_OPENF_RING) is committed into
                                ;   sbl_ring_on only with the rest of the
                                ;   record
sbl_ofmt:     db 0              ;   verb 0's format, a TEMP (SPEC.md 34.5.5)
sbl_fmt:      db 0              ;   the open stream's SND_FMT_* bits: 0 for
                                ;   every stream verb 11 did not shape
sbl_nfmt:     db 0              ; verb 11's held format, for...
sbl_nfinst:   db 0              ; ...this instance's next verb 0
sbl_prime:    db 0              ; 1 = the SB Pro stereo primer's IRQ is owed
sbl_pst:      db 0              ; 1 = mixer 0Eh holds our stereo bits
                                ; (and sbl_m0e, in SBL_PRO, the byte to put back)
sbl_ackp:     dw 0              ; the block IRQ's ACK port (sbl_attach)
sbl_gr_act:   times SBL_GMAX dw 0   ; grants in use (occupancy IS these): 0
                                ; free, else 100h + the owning instance - a
                                ; byte compare against the low half is the
                                ; owner test, behind the word's own
sbl_ze:                         ; --- end of the attach-time clear -----------
%if sbl_ext - sbl_direct != 1 || sbl_hisp - sbl_wide != 1 || sbl_verlo - sbl_verhi != 1
  %error "sbl_v_open clears sbl_direct/sbl_ext and sbl_wide/sbl_hisp as words, and sbl_f_probe stores sbl_verhi/sbl_verlo as one"
%endif
%if sbl_dma - sbl_irq != 1 || sbl_dmaport - sbl_dma != 1
  %error "snd_hwinfo reads sbl_irq/sbl_dma as one word, and sbl_find and sbl_ess_setup store sbl_dma/sbl_dmaport as one"
%endif

sbl_oldvec:   dw 0, 0           ; the winner's saved vector (off, seg)
sbl_rseg:     dw 0              ;   the ring's segment for sbl_ring_phys
sbl_extctl:   dw 0, 0           ;   external: the control words (off, seg)
sbl_xpage:    db 0              ;   the auto-init DMA cycle hw_start
sbl_xoff:     dw 0              ;   programs: page, offset in it, and
sbl_xcnt:     dw 0              ;   length - 1 (verb 0 sets all three)

; --- where our DMA buffer landed (SPEC.md 51.4) ------------------------------
; It was a pinned 64KB segment whose page and offset were constants. A
; driver's is a heap claim, so all three are computed by sbl_dma_get whenever
; it is claimed, and read by every 8237 programming site.
sbl_seg:      dw 0              ; the double buffer and record ring, page-
                                ;   safe, held only while a stream that is
                                ;   NOT direct is open (SPEC.md 34.5.2)
sbl_sbase:    dw 0              ; ...and its first OFFSET there: 0 in the
                                ;   heap, DRV_HMA_ORG in the HMA (SPEC.md
                                ;   2.10.8), whose blocks have no offset 0
sbl_poolseg:  dw 0              ; the STAGING POOL's own claim, 0 = not held.
                                ;   Taken on the first grant, released with
                                ;   the last (sbl_pool_get/put)
sbl_page:     db 0              ; the 8237 page it landed in (address bits
                                ; 16..19 - the XT's 8237 has no register for
                                ; them, which is what 83h is)
sbl_dmaoff:   dw 0              ; ...and its offset inside that page
sbl_poolsz:   dw 0              ; staging pool bytes actually claimed
sbl_up:       db 0              ; 1 = attached: a card was found and hooked
sbl_wtask:    db 0              ; 1 = a refill/drain worker is on the run
                                ; queue. Detach spins on this, because the
                                ; kernel frees our image the moment detach
                                ; returns (SPEC.md 51.7)
sbl_clip:     db 0              ; 1 = the kernel says a PCM_EXCL clip owns
                                ; the machine (SPEC.md 34.4). The kernel
                                ; arbitrates BOTH directions of the
                                ; exclusion, because it is the only side
                                ; that can see both tiers

sbl_gr_off:   times SBL_GMAX dw 0     ; staging grants (SPEC.md 34.6): offset,
sbl_gr_size:  times SBL_GMAX dw 0     ;   size in bytes (the owner is in
                                      ;   sbl_gr_act's low byte)
sbl_pageport: db 0              ; 83h for channel 1, 82h for channel 3 -
                                ; settled by sbl_find, with sbl_dma
%endmacro
