; =============================================================================
; os8088 - SOUND.DRV
;
; The loadable sound driver (SPEC.md 34/51.4): the AdLib/OPL2 tier, and the
; two API slots the resident kernel holds empty without it - OSAPI_SND_FM
; (0x00F8) and, when the Sound Blaster half lands, OSAPI_SND_STREAM (0x0100).
;
; WHAT STAYS IN THE KERNEL AND WHY. The PC speaker is resident: it is on
; every machine this OS boots, it is what `snd_beep` and Arkanoid use, and
; its whole driver is a handful of port writes. What is NOT on every machine
; - an OPL2, a Sound Blaster - is what costs kernel bytes to carry and what
; a 128KB machine with neither should not be paying for. So the speaker's
; tone and exclusive-clip tiers are kernel code (SPEC.md 34.2/34.4) and the
; card tiers are this file, loaded from the system disk only if the user
; asked for it (SPEC.md 51).
;
; FM is the real background-music tier: a note-on is two register writes,
; ~0.2-0.6ms on the floor machine, and then ZERO CPU while it sounds. That
; is why publishing DSV_TONE moves the tone tier here as well - with an
; AdLib present, tones leave the speaker for free and the speaker is left
; for the exclusive-clip tier that has nowhere else to go.
;
; Port ownership (SPEC.md 34.1, binding): ALL access to 388h/389h goes
; through opl_wr, whose atomicity is sized honestly - pushf/cli covers only
; the address select at 388h, its 6 counted status reads and the data write
; at 389h; the 35-read post-data delay runs at the caller's IF. The address
; register is stable across it, and same-tier interleaving is excluded by
; the kernel router's ownership, not by cli.
;
; The FM channel allocator (SPEC.md 34.3): a 9-bit claim bitmap plus a
; per-channel owner stamp. A channel is claimed by its first note-on or
; patch-load (the raw 0-8 index is the handle); a verb on a channel another
; requester holds is refused CF=1; verb 3 (all-off) and the kernel's
; instance teardown release every channel a requester holds. CHANNEL 8 IS
; RESERVED out of the bitmap, always, because this driver publishes DSV_TONE
; and channel 8 is the voice that tier sounds on - so a package grabbing
; every FM channel can never silence the system beep.
;
; There is no .bss and no far code: a driver's data ships zeroed inside its
; image (see drivers/os88drv.inc), and .fartext was retired (SPEC.md 33).
; The probe and the ~245-write init are ordinary code that happens to run
; once.
; =============================================================================

%define SND_SPLIT                ; the attach-only bodies (MPU_ONCE, CVX_ONCE,
                                ; PM_ONCE, MIX_ONCE) are expanded past
                                ; snd_keepmix, not where their files put them
%define OS88_DRV_HIGHOK          ; kern_mega may run this image above 1MB
                                ; (KERN-MEGA-PLAN item 82: no paragraph
                                ; arithmetic on its own segment, no BIOS or
                                ; DMA buffer in it)
%include "os88drv.inc"
%include "sndpkg.inc"           ; the package verbs: the FM chip, whole
                                ; (SPEC.md 34.12)
%include "snddiag.inc"          ; the debug disk's record and verb (SPEC.md
                                ; 127.3): every macro is empty unless SNDDIAG

OS88_DRIVER 'Sound', DRVC_SOUND, snd_entry
OS88_DRV_FOOT                   ; it cuts its HMA block at attach (the
                                ; MEMHMA_KEEP call below), so the tail puts
                                ; it at the pool's foot (SPEC.md 51.1.3.1)

OPL_NCH     equ 18              ; channels the allocator knows: an OPL3's
                                ; two banks of nine, of which an OPL2 has
                                ; the first

; =============================================================================
; The entry proc: the only thing the kernel calls by offset. Everything else
; it reaches through the service table this returns.
; =============================================================================

; -----------------------------------------------------------------------------
; snd_tier - DRVV_TIER: how much of ourselves the user wants (SPEC.md 34.8)
;
; in:  AH = SND_RT_* - anything below SND_RT_SB means "no Sound Blaster"
; out: CF = 0 and SI = the service table, which the kernel re-copies because
;      this changes it; CF = 1 and AL = DRVE_* - the SB tier was wanted and
;      could not be had
; clobbers: AH, DI (drv_tier_x saves both round the call, and reads neither)
;
; The FM half is never touched. It costs no memory beyond the driver image,
; and an AdLib is what remains when the DSP tier is off - so the two tiers
; are not alternatives to probe between, they are a subset relationship the
; user picks a point on.
;
; TURNING IT OFF CANNOT FAIL, which is why that leg does not test anything:
; sbl_detach halts the DSP, waits the worker out, unhooks the vector and
; frees both claims. TURNING IT ON IS A CLAIM AND SO CAN, and we simply try -
; there is nothing to pre-check with. mem_avail reports the largest free run,
; which says nothing about whether a 64KB-page-safe base exists inside it;
; only mem_claim_dma's own scan knows, so asking it IS the test. That is also
; why the Control Panel does not grey the Sound Blaster row on a full heap:
; the only honest test is the claim itself, so the page makes it and reports
; what came back (SPEC.md 34.8).
; -----------------------------------------------------------------------------
snd_tier:
    mov si, snd_services        ; the answer, and the cells' base (drv_tier_x
    push ax                     ; banks SI)
                                ; ...and the tier asked, for the Covox's
                                ; half at .table, which runs ONCE the DSP leg
                                ; has answered: a refused Sound Blaster (its
                                ; claim failed) must leave the Covox exactly
                                ; as it was, since the kernel does not
                                ; re-publish a refusal (SPEC.md 34.14). So it
                                ; waits on the stack, the DSP leg spending AH.
                                ; BX must come back: drv_tier_x reads the row
                                ; through it after the call
    cmp byte [drv_up], 0
    je .nohw                    ; nothing attached: no tier to move
    cmp ah, SND_RT_SB           ; A Covox tier is the AdLib's as far as the DSP
    je .want                    ; goes: SND_RT_LPT + n is 4..6, numerically
                                ; ABOVE the Sound Blaster and not a rung over
                                ; it, so the DSP is wanted for SND_RT_SB alone
                                ; - EQUAL, not `>=`, and that one compare is
                                ; the whole of keeping the Covox out
.off:
                                ; --- off ----------------------------------
    cmp word [si+DSV_STREAM], 0
    je .table                   ; already off
    call sbl_detach             ; cannot fail (SPEC.md 51.2)
    mov word [si+DSV_STREAM], 0
    and word [si+DSV_CAPS], ~(SND_CAP_PCM_BG | SND_CAP_PCM_IN | SND_CAP_PCM_HI | SND_CAP_ADPCM4Q | SND_CAP_EXTBLK | SND_CAP_STEREO | SND_CAP_PCM16)
    cmp word [si+DSV_TONE], 0
    je .table                   ; no OPL2 either: the name stays as it was
    mov word [si+DSV_NAME], snd_s_opl   ; the card is an AdLib now
    jmp short .table
.want:                          ; --- on -----------------------------------
    cmp word [si+DSV_STREAM], 0
    jne .table                  ; already on
    call sbl_attach             ; probe + the 12KB page-safe claim; AL is the
    jc .no                      ; DRVE_* saying which of the two failed
    call snd_sb_pub
.table:
    ; --- THE COVOX'S HALF (covox.inc's header has the device) -------------
    ; AH = SND_RT_LPT + n names LPTn+1, and when that port answered at attach
    ; it is the DAC - [cvx_port] - and SND_CAP_LPTDAC is published. Any other
    ; tier, or a port that did not answer, withdraws both. Cannot fail: a
    ; Covox tier whose port has gone is the AdLib tier, which is what the
    ; page's dot then shows (ctrl.inc's cp_snd_row). It was cvx_tier, a call
    ; of its own, until kernel size pass 10 made it this tail. CF = 0 on the
    ; way out: every path to the store comes from a JA taken, an OR, or a JZ
    ; after an OR, and none of the three leaves CF set
    pop ax                      ; AH = the tier asked
    and byte [si+DSV_CAPS+1], ~(SND_CAP_LPTDAC >> 8) & 0xFF
    mov al, ah
    sub al, SND_RT_LPT          ; AL = the port, LPT1..3 = 0..2...
    cmp al, 3
    jb .lpt
    mov al, -1                  ; ...or not a Covox tier (below wraps to big),
.lpt:                           ; which reads the word in front of cvx_ports,
    cbw                         ; never written (AL is 0..2 or -1)
    shl ax, 1
    xchg ax, di                 ; DI, and NOT BX: drv_tier_x reads the row
    mov ax, [cvx_ports+di]      ; through BX after this returns, and DI is
    or ax, ax                   ; one it saves round us and does not read
    jz .put                     ; ...or a port that did not answer
    or byte [si+DSV_CAPS+1], SND_CAP_LPTDAC >> 8
.put:
    mov [cvx_port], ax
    ret
%if SND_CAP_LPTDAC != 0x0100
  %error "snd_tier sets and clears SND_CAP_LPTDAC as bit 0 of DSV_CAPS's high byte"
%endif
.nohw:
    mov al, DRVE_HW             ; nothing attached at all, so there is no
.no:                            ; Sound Blaster here either
    pop di                      ; the tier's word (POP keeps AL, the reason;
                                ; DI and not BX, for the tail's reason)
    stc
    ret

; -----------------------------------------------------------------------------
; snd_hwinfo - DRVV_HWINFO: where this machine's Sound Blaster is (SPEC.md
;              51.11.2)
; out: CF=0 with AX = the DSP base port, BL = its IRQ, BH = its DMA channel,
;      CX = the DSP version (major in CH, minor in CL); CF=1 if there is none
;
; ASKED ON THE WAY PAST, by a drv_suspend that is about to unload this driver
; so a fullscreen program can have the card - and this is the last moment
; anything knows the answer. What a DOS program does with it is BLASTER=.
;
; AN ADLIB-ONLY MACHINE ANSWERS CF=1 and not a base of 0: there is an OPL at
; 388h and no DSP at all, and a BLASTER= naming a card that is not there sends
; a program to reset a DSP that will never answer - which is a hang where "no
; XMS" would have been a fallback (the shape SPEC.md 96.15.1 argues at one
; level down).
;
; **AND THAT SENTENCE WAS A CLAIM AND NOT A FACT UNTIL SPEC.md 51.11.2.1**:
; `[sbl_base]` is the scan's CURSOR as well as its answer, and a scan that
; found nothing used to leave `0x220` in it from its own slow retry - so this
; routine read a base, answered CF=0, and an AdLib machine published
; `BLASTER=A220 D1 T1`. It is `[sbl_base]` and not `[sbl_up]` on purpose: a
; card that is really there but whose DMA claim failed is still a card a DOS
; program can have, and `.nomem` must not hide it.
; -----------------------------------------------------------------------------
snd_hwinfo:
    mov ax, [sbl_base]
    or ax, ax
    jz .none
    mov bx, [sbl_irq]           ; BL = the line, BH = [sbl_dma], the next
                                ; byte: the ESS route and the 8237 agree
    or bh, bh                   ; (34.5.8) - 1, 3, or 0FFh (refused), the
    js .none                    ; one with bit 7: no usable resource, no
                                ; valid BLASTER string
    mov cx, [sbl_verhi]         ; CL = the major, CH = [sbl_verlo]...
    xchg cl, ch                 ; ...and the other way round
    CLC_OR_STC .none
    ret

; snd_tier and snd_hwinfo sit IN FRONT of snd_entry on purpose: its verb
; tests reach them with a short jump from there, and not from behind a
; 150-byte attach body

; -----------------------------------------------------------------------------
; snd_entry - attach / detach (SPEC.md 51.2)
; in:  AL = DRVV_*; DS = CS = ours, ES = KERNEL_SEG
; out: attach: CF = 0 and SI = the service table, or CF = 1 = no hardware
;      detach: nothing
;
; EVERY VERB IS NAMED AND ANYTHING ELSE REFUSES, which is hd_entry's shape and
; is not a style point. This tested DETACH and TIER and let everything else
; fall into the attach body - so DRVV_READY, which drv_load sends right after
; DRVV_ATTACH (SPEC.md 51.2.2), RAN A SECOND WHOLE ATTACH on every load: the
; OPL re-probed and re-initialised, the DSP reset again, and sbl_dma_map
; claiming a second 12KB page-safe ring while [sbl_seg] was overwritten with
; the new one. The first was then unreachable and unfreeable, charged to the
; driver's segment until detach swept it by owner - a silent 12KB of the claim
; heap, on every machine with a Sound Blaster in it, for the life of the
; session. Found by breakpointing OSAPI_MEM_CLAIM_DMA: two hits per load, both
; from this routine's attach body, one per drv_load call site.
;
; The fallthrough was invisible because a re-attach SUCCEEDS - the hardware is
; still there, so the second probe answers yes and the driver comes up looking
; perfectly correct. Only the heap knew.
; -----------------------------------------------------------------------------
snd_entry:
    cmp al, DRVV_DETACH
    je snd_detach
    cmp al, DRVV_TIER
    je snd_tier
    cmp al, DRVV_HWINFO
    je snd_hwinfo
    cmp al, DRVV_READY
    je snd_ready                ; nothing to do: this driver keeps no settings
                                ; blob (SPEC.md 51.9) and the probe already
                                ; ran at ATTACH, so READY just re-answers with
                                ; the table it built then. It went to .nosb
                                ; until kernel size pass 10, which was right
                                ; until the MPU-401 and the Covox probes were
                                ; written BELOW that label: every load then
                                ; re-ran both at READY - the MPU reset and
                                ; UART command sent a second time, the three
                                ; parallel ports' latches written again, and
                                ; [mpu_base] cleared and re-found - so READY
                                ; now jumps past the probes to the answer -
                                ; and past the port pin's read, which could
                                ; only agree (SPEC.md 34.13.2)
    cmp al, DRVV_ATTACH
    jne .no                     ; an unknown verb REFUSES rather than probing
                                ; hardware nobody asked about
    jmp snd_attach              ; ...and the attach is BELOW snd_keepmix: it
                                ; runs once, before the shrink, so its body is
                                ; handed back with the probes it calls
.no:
    stc
    ret
snd_ready:
    mov si, snd_services
    clc
    ret


; -----------------------------------------------------------------------------
; snd_sb_pub - publish the Sound Blaster tier: the stream verb, the tick, the
;              PCM caps and the card's name. The one body behind DRVV_ATTACH
;              and DRVV_TIER's "on". Preserves everything but the flags.
;
; SND_CAP_PCM_HI when the attached DSP can stream above 22,222 Hz (SPEC.md
; 34.2.1): THE SAME TEST sbl_v_open refuses on - DSP >= 3.00, the SB Pro's
; high-speed mode or the SB16's 41h - read the other way round, so a package
; can grey a rate the card cannot play instead of offering it and taking err
; 2. An SB 2.0 (DSP 2.01) is the card that caught this: Tracker offered 44 kHz
; on it.
; -----------------------------------------------------------------------------
snd_sb_pub:
    mov word [si+DSV_STREAM], sbl_stream_op
    mov word [si+DSV_TICK], sbl_tick
%ifdef PICOMEM
    call pm_tickpub             ; ...which ends in sbl_tick (SPEC.md 34.10.6)
%endif
    mov word [si+DSV_NAME], snd_s_sb
    or word [si+DSV_CAPS], SND_CAP_PCM_BG | SND_CAP_EXTBLK
    cmp byte [sbl_auto], 0      ; a record stream is an auto-init capture
    je .out                     ; into the caller's ring (SPEC.md 34.6.4): a
    or word [si+DSV_CAPS], SND_CAP_PCM_IN   ; DSP 1.x has no 2Ch, and is
    cmp byte [sbl_verhi], 3     ; below 3.00 anyway
    jb .out
    or word [si+DSV_CAPS], SND_CAP_PCM_HI
    cmp byte [sbl_verhi], 4     ; ...and a DSP 4.xx, whose ADPCM4 is a
    jb .pro                     ; question (SPEC.md 34.5.3.1): a package
                                ; asks the user - and which plays stereo
                                ; through its own mode byte, and 16 bits
                                ; where a high DMA channel can be programmed
                                ; (SPEC.md 34.5.5)
    or word [si+DSV_CAPS], SND_CAP_ADPCM4Q | SND_CAP_STEREO
    cmp byte [sbl_hdma], 0      ; found once a load, by sbl_find
    je .out
    or byte [si+DSV_CAPS+1], SND_CAP_PCM16 >> 8
    ret
.pro:                           ; an SB Pro's stereo switch is a CT1345 bit,
    cmp byte [mix_kind], 2      ; so only a mixer that answered (SPEC.md
    jne .out                    ; 34.15) gives it
    or byte [si+DSV_CAPS+1], SND_CAP_STEREO >> 8
.out:
    ret
%if (SND_CAP_STEREO | SND_CAP_PCM16) & 0x00FF
  %error "snd_sb_pub sets SND_CAP_STEREO / SND_CAP_PCM16 in DSV_CAPS's high byte"
%endif

; -----------------------------------------------------------------------------
; snd_detach - silence everything and give the hardware back
; in:  nothing
; out: nothing. Cannot fail (SPEC.md 51.2).
; -----------------------------------------------------------------------------
snd_detach:
    push ax
    push cx
    cmp byte [drv_up], 0
    je .out
    mov byte [mix_kind], 0      ; THE MIXER IS LEFT AS IT IS: its levels are
                                ; the user's, and DOS mode's suspend is this
                                ; detach, so a restore here took every level
                                ; back to the boot's for the DOS program and
                                ; the reload after it (SPEC.md 34.15)
    call mpu_detach             ; a module that was playing, silenced
    call sbl_detach             ; the Sound Blaster FIRST: it is the tier
                                ; with an interrupt vector and a worker task
                                ; in it, and neither may outlive this call -
                                ; the kernel frees our image the moment we
                                ; return (SPEC.md 51.7)
    cmp word [snd_services+DSV_TONE], 0
    je .done                    ; no OPL2 was ever found: nothing below is
                                ; ours to silence
    mov cx, 9 << 8              ; CL = 0, CH = the channels: nine...
    cmp byte [opl_kind], SND_OPL3
    jne .off
    mov ch, OPL_NCH             ; ...or an OPL3's second bank as well
.off:
    call opl_keyoff             ; every voice down, claimed or not
    inc cl
    cmp cl, ch
    jb .off
    cmp ch, OPL_NCH
    jne .two
    mov ax, 0x0500              ; 105h <- 0: OPL2 mode, as a cold chip is
    call opl_wr1
.two:
    call opl_tmrst              ; mask both timers, reset the flags: the
    mov ax, 0xBD00              ; state a cold AdLib is in
    call opl_wr
    call opl_state_init         ; forget every claim: a reload starts clean
.done:
    mov byte [drv_up], 0
    push di                     ; a reload rebuilds the table from what
    mov di, snd_services        ; answers THEN: DSV_CAPS..DSV_TIERS, every
    mov cx, DSV_TIERS + 2       ; cell this driver builds at attach, zeroed.
    xor al, al                  ; Detach is the ONE thing besides attach that
    call snd_fill               ; may clear DSV_TIERS - a tier change must not
    pop di
%if DSV_CAPS != 0 || DSV_TIERS != 14
  %error "snd_detach clears DSV_CAPS..DSV_TIERS as the first eight words"
%endif
.out:
    pop cx
    pop ax
    ret

; --- the service table (drivers/os88drv.inc) ---------------------------------
; BUILT AT ATTACH, not authored: the two tiers are independently present, so
; what this publishes is what actually answered. A machine with only an
; AdLib gets FM and a tone sink and no stream verb; one with only a Sound
; Blaster gets streams and leaves tones on the PC speaker, which is right -
; an SB's tone tier would be a DAC loop, and the speaker is free.
snd_services:
    dw 0                        ; DSV_CAPS
    dw 0                        ; DSV_FM
    dw 0                        ; DSV_STREAM
    dw 0                        ; DSV_TICK
    dw 0                        ; DSV_RELINST
    dw 0                        ; DSV_NAME
    dw 0                        ; DSV_TONE
    dw 0                        ; DSV_TIERS
    dw 0                        ; DSV_BLK    - a disk driver's, not ours
    dw 0                        ; DSV_CPNAME - no Control Panel page: the
    dw 0                        ; DSV_CPPAINT  Sound and Drivers pages the
    dw 0                        ; DSV_CPCLICK  kernel already has are this
                                ; driver's whole interface (SPEC.md 31.7)
    times DSV_PKGCALL - ($ - snd_services) db 0
    dw snd_pkg                  ; DSV_PKGCALL - the FM chip's register writes
                                ; (SPEC.md 34.12). Static, never cleared: with
                                ; no chip the verb itself says SNDE_NOFM
    times DSV_SIZE - ($ - snd_services) db 0

snd_s_opl:  db 'AdLib', 0
snd_s_sb:   db 'Sound Blaster', 0
snd_s_mpu:  db 'MPU-401', 0
snd_s_cvx:  db 'Covox', 0

; =============================================================================
; OPL2 geometry and data
; =============================================================================

opl_slotoff:                    ; channel n -> modulator operator offset;
    db 0x00, 0x01, 0x02         ; carrier = modulator + 3 (SPEC.md 34.2)
    db 0x08, 0x09, 0x0A
    db 0x10, 0x11, 0x12

opl_opregs:                     ; the 5 per-operator register bases, in
    db 0x20, 0x40, 0x60         ; patch-byte order (SPEC.md 34.2):
    db 0x80, 0xE0               ; char/level/attack-decay/sustain-release/wave

OPL_FMAX7   equ 6208            ; highest Hz whose F-Number fits 10 bits at
                                ; block 7: floor(1023*49716 / 2^13). Block
                                ; b's is floor(1023*49716 / 2^(20-b)), which
                                ; is exactly 6208 >> (7 - b) for every b -
                                ; 48, 97, 194, 388, 776, 1552, 3104 - so
                                ; opl_keyon halves it rather than reading an
                                ; eight-word table. It picks the SMALLEST
                                ; block that fits - maximum F-Number precision
%assign opl_b 0
%rep 8
  %if (OPL_FMAX7 >> (7 - opl_b)) != (1023 * 49716) / (1 << (20 - opl_b))
    %error "opl_keyon's halving no longer gives block opl_b's ceiling"
  %endif
  %assign opl_b opl_b + 1
%endrep

; The default patch, loaded onto all 9 channels by the init and the
; square-ish voice the routed tone tier sounds on channel 8 (SPEC.md 34.3):
; sustaining envelopes (instant attack, hold at peak, release 7 so key-off
; is prompt but unclicky), a lightly-driven 1:1 modulator for edge, and a
; half-sine carrier. Layout = opl_patch's contract: 5 modulator bytes, 5
; carrier bytes, then C0h.
opl_defpatch:
    db 0x21, 0x28, 0xF0, 0x07, 0x00     ; modulator: EGT|MULT1, -21dB, A=15
                                        ; D=0, SL=0 RR=7, sine
    db 0x21, 0x00, 0xF0, 0x07, 0x01     ; carrier: EGT|MULT1, full level,
                                        ; A=15 D=0, SL=0 RR=7, half-sine
    db 0x00                             ; C0h: FM connection, no feedback

; =============================================================================
; opl_wr - write one OPL2 register (SPEC.md 34.1, binding)
;
; in:       AH = register index, AL = value
; out:      nothing
; clobbers: nothing (flags)
;
; Select via 388h, 6 counted status reads (the chip's post-address window),
; data write to 389h - that much under one pushf/cli..popf - then 35 counted
; status reads at the caller's IF. An OPL3 takes 2 and 4 (SPEC.md 34.12.1). ~430-1,300 cycles ~= 90-280us per write on
; the floor machine, of which <= ~100us is this routine's own IF=0 window
; when it is entered at IF=1.
; =============================================================================
; opl_wr1 - the same, into an OPL3's SECOND bank (38Ah/38Bh, SPEC.md 34.12).
; On an OPL2 nothing answers there, or the decode aliases it onto 388h - which
; is exactly what opl_probe's OPL3 test reads
opl_wr1:
    push dx
    mov dx, 0x38A
    jmp short opl_wrp

opl_wr:
    push dx                     ; (popped by opl_wrp's tail, both entries)
    mov dx, 0x388               ; bank 0's address port
                                ; FALLS THROUGH: no call and no second ret on
                                ; the path every FM register write takes

; opl_wrp - the write, DX = the bank's address port, the caller's DX already
; pushed. The delays are status reads at 388h whichever bank is addressed:
; the status port is bank 0's
opl_wrp:
    push ax
    push cx
    pushf
    cli
    xchg al, ah                 ; AL = register (value parked in AH)
    out dx, al
    push dx
    mov dx, 0x388
    mov cx, 6                   ; an OPL2 wants 3.3 us after the address and
    cmp byte [cs:opl_fast], 0   ;   23 after the data; an OPL3 ~0.28 after
    je .post_addr               ;   either (SPEC.md 34.12.1): two reads and
    mov cl, 2                   ;   four, once the attach knows it is one -
.post_addr:                     ;   the flags are popf's to give
    in al, dx                   ;   back. Counted status reads: the address
    loop .post_addr             ;   window
    pop dx
    mov al, ah                  ; the value
    inc dx                      ; 389h / 38Bh
    out dx, al
    mov cx, 35
    cmp byte [cs:opl_fast], 0
    je .d
    mov cl, 4
.d:
    popf                        ; the long delay runs at the caller's IF
    mov dx, 0x388
.post_data:                     ; counted status reads: the data window
    in al, dx
    loop .post_data
    pop cx
    pop ax
    pop dx                      ; the entry's
    ret

; -----------------------------------------------------------------------------
; opl_keyon - sound a note on one channel (internal)
;
; in:       CL = channel 0..8 (validated by the caller), BX = frequency Hz
; out:      CF = 0 sounding; CF = 1 frequency unrepresentable (19..6208 -
;           block 7's 10-bit F-Number ceiling, SPEC.md 34.2)
; clobbers: nothing else (flags)
;
; F-Number = Hz * 2^(20-block) / 49716, block chosen smallest so F fits 10
; bits (the opl_fmax scan). The 32-bit numerator is built with a shl/rcl
; loop (Hz <= 6208 << up to 20 keeps DX < 49716, so the div cannot trap).
; Writes A0h+ch (F low) then B0h+ch (KEY-ON | block | F high), and stamps
; opl_b0[ch] so key-off is the single-write path.
; -----------------------------------------------------------------------------
opl_keyon:
    push ax
    push bx
    push cx
    push dx
    cmp bx, 19
    jb .bad
    mov ax, OPL_FMAX7           ; block 7's ceiling...
    cmp bx, ax
    ja .bad                     ; > 6208 Hz: no block fits (SPEC.md 34.2)
    mov ch, 7                   ; CH = block (CL still the channel)
.blk:
    shr ax, 1                   ; ...and block b-1's is block b's halved
    cmp bx, ax                  ; (opl_fmax's eight words were exactly
    ja .got                     ; 6208 >> (7 - b)): stop at the smallest
    dec ch                      ; block whose ceiling still holds BX
    jnz .blk
.got:
    push cx
    mov cl, 20
    sub cl, ch                  ; CL = 20 - b, the shift count
    mov ax, bx
    xor dx, dx
.shift:
    shl ax, 1                   ; DX:AX = Hz << (20-b)
    rcl dx, 1
    dec cl
    jnz .shift
    mov cx, 49716
    div cx                      ; AX = F-Number, <= 1023 by the block choice
    pop cx                      ; CL = channel, CH = block
    push ax
    mov ah, 0xA0
    add ah, cl
    call opl_wr                 ; A0h+ch <- F-Number low byte (AL)
    pop ax
    mov al, ah                  ; F-Number bits 9..8
    and al, 0x03
    mov dl, ch
    shl dl, 1
    shl dl, 1
    or al, dl                   ; | block << 2
    or al, 0x20                 ; | KEY-ON
    mov bl, cl
    xor bh, bh
    mov [opl_b0+bx], al         ; the single-write key-off's source
    mov ah, 0xB0
    add ah, cl
    call opl_wr                 ; B0h+ch: the note starts
    CLC_OR_STC .bad
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; opl_keyoff - silence one channel with a single register write (internal)
; in:       CL = channel 0..17 - 9..17 are an OPL3's second bank, whose B0h
;           images SNDV_OPLW keeps (SPEC.md 34.12)
; out:      nothing
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
opl_keyoff:
    push ax
    push bx
    mov bl, cl
    xor bh, bh
    mov al, [opl_b0+bx]
    and al, 0xDF                ; clear KEY-ON
    mov [opl_b0+bx], al
    mov ah, 0xB0
    add ah, cl
    cmp cl, 9
    jae .b1
    call opl_wr
    jmp short .out
.b1:
    sub ah, 9                   ; B0h + (channel - 9), in bank 1
    call opl_wr1
.out:
    pop bx
    pop ax
    ret

; =============================================================================
; opl_patch - load an 11-byte patch onto one channel (SPEC.md 34.2)
;
; in:       CL = channel 0..8, ES:SI -> 11 bytes: 5 modulator operator regs
;           (20h/40h/60h/80h/E0h values), 5 carrier, then C0h
; out:      nothing
; clobbers: nothing (flags)
;
; **ES:SI, not DS:SI, and that is the whole reason this reads with an
; override.** The patch bytes are the CALLER'S - a package's, staged into the
; kernel's own buffer by the API slot - while opl_slotoff and opl_opregs are
; OURS. Pointing DS at the caller to reach the bytes would have taken the
; two tables with it, and the register bases would come out of whatever sat
; at those offsets in the kernel. It did, briefly; the note still sounded,
; which is exactly how a bug like this survives a listening test.
; =============================================================================
opl_patch:
    push ax
    push bx
    push cx
    push dx
    push si
    pushf                       ; DF restored on exit; lodsb needs it clear
    cld
    mov bl, cl
    xor bh, bh
    mov dl, [opl_slotoff+bx]    ; DL = this operator's slot offset
    mov dh, 2                   ; two operators: modulator, then carrier
.op:
    xor bx, bx                  ; BX = opl_opregs index
.reg:
    mov ah, [opl_opregs+bx]
    add ah, dl                  ; register = base + slot offset
    es lodsb                    ; the patch byte, from the CALLER's segment
    call opl_wr
    inc bx
    cmp bx, 5
    jb .reg
    add dl, 3                   ; carrier = modulator slot + 3
    dec dh
    jnz .op
    mov ah, 0xC0
    add ah, cl                  ; C0h+ch: feedback/connection
    es lodsb
    call opl_wr
    popf
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; opl_tone - the tone tier's sink while this driver is loaded (DSV_TONE)
;
; in:       AX = frequency Hz (19..6208), or 0 = off; DL = voice (0 only)
; out:      CF = 0 done, CF = 1 unsupported voice/frequency
; clobbers: nothing else (flags)
;
; Channel 8, reserved out of the FM allocator, sounding the default
; square-ish patch the init loaded. Ownership, priority and expiry all live
; in the kernel's snd_tone_req above this; off is the single-write key-off,
; which is what snd_tick reaches on a duration-limited tone's expiry - one
; register write inside IRQ0, which is exactly the worst case SPEC.md 8.2
; sanctions. A frequency above block 7's ceiling is CF=1 and the router
; leaves the incumbent owner sounding, exactly like a bad speaker divisor.
; =============================================================================
opl_tone:
    push bx
    push cx
    or dl, dl                   ; one voice: the reserved channel 8
    jnz .bad
    mov cl, 8
    or ax, ax
    jz .off
    mov bx, ax
    call opl_keyon              ; CF: 19..6208 or refused
    jmp .out
.off:
    call opl_keyoff
    CLC_OR_STC .bad
.out:
    pop cx
    pop bx
    ret

; =============================================================================
; The FM channel allocator (SPEC.md 34.3): 9-bit claim bitmap + owner stamps
; =============================================================================

; -----------------------------------------------------------------------------
; opl_claim - claim a channel for a requester, first touch wins (internal)
;
; in:       CL = channel, DH = requester instance slot (0xFF = kernel)
; out:      CF = 0 claimed or already this requester's; CF = 1 refused -
;           channel out of range, reserved, or another requester's
; clobbers: nothing else (flags)
;
; The test-and-set and the owner stamp are one pushf/cli..popf unit
; (SPEC.md 34.3): two tasks claiming at once cannot both win. Channel 8 is
; always refused - it is the tone tier's, and this driver always publishes
; DSV_TONE.
; -----------------------------------------------------------------------------
opl_claim:
    push ax
    push bx
    cmp cl, 8
    jae .bad                    ; 8 is the tone voice; 9..17 are reached only
                                ; by SND_FM_CLAIM (SPEC.md 34.12), never here
    mov bl, cl
    xor bh, bh
    pushf
    cli
    mov al, [opl_own+bx]
    cmp al, 0xFF
    je .take
    cmp al, dh
    je .mine
    popf
.bad:
    stc
    jmp short .out
.take:
    mov [opl_own+bx], dh
.mine:
    popf                        ; (the caller's flags: CF is set after it)
    clc
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; opl_owned - is this channel already this requester's? (internal)
; in:       CL = channel, DH = requester instance slot
; out:      CF = 0 yes; CF = 1 no (unclaimed, someone else's, out of range)
; clobbers: nothing else (flags)
; -----------------------------------------------------------------------------
opl_owned:
    push bx
    cmp cl, OPL_NCH
    jae .no
    mov bl, cl
    xor bh, bh
    cmp [opl_own+bx], dh
    je .yes                     ; (an EQUAL compare: CF = 0)
.no:
    stc
.yes:
    pop bx                      ; (pop leaves the flags)
    ret

; -----------------------------------------------------------------------------
; opl_free - release one channel's claim (internal)
; in:       CL = channel
; out:      nothing
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
opl_free:
    push bx
    cmp cl, OPL_NCH
    jae .out
    mov bl, cl
    xor bh, bh
    mov byte [opl_own+bx], 0xFF
.out:
    pop bx
    ret

; =============================================================================
; opl_fm_op - the body behind OSAPI_SND_FM (slot 0x00C5, SPEC.md 34.2)
;
; in:       AL = verb - 0 note-on (CL = channel, BX = Hz), 1 note-off (CL),
;           2 patch-load (CL, ES:SI -> 11 bytes ALREADY STAGED BY THE KERNEL
;           into its own segment), 3 all-off. DH = the requesting instance
;           slot, stamped by the kernel (SPEC.md 34.3).
; out:      CF = 1 refused / no FM sink
; clobbers: nothing else (flags)
;
; Note-on and patch-load claim the channel on first touch; note-off leaves
; the claim standing (a melody keeps its channels between notes); all-off
; keys off and releases everything this requester holds. A note-on refused
; for its FREQUENCY rolls back a claim it just created - a requester probing
; frequencies must not accumulate silent claims - but leaves a pre-existing
; claim, including patch-load's, untouched. The port writes run OUTSIDE the
; claim's IF=0 window: once the channel is claimed, same-tier interleaving is
; excluded by ownership, not by cli (SPEC.md 34.1).
; =============================================================================
opl_fm_op:
    cmp al, SND_FM_INFO         ; the two verbs that ANSWER in AX (SPEC.md
    je opl_v_info               ; 34.12) leave before the pushes that would
    cmp al, SND_FM_CLAIM        ; restore it
    je opl_v_claim
    push ax                     ; AL becomes the rollback flag below and CL
    push cx                     ; the all-off loop's index; every callee keeps
                                ; the rest, and DS stays OURS throughout
    cmp al, 1
    jb .on
    je .off
    cmp al, 2
    je .patch
    cmp al, 3
    jne .bad
                                ; --- verb 3: all-off --------------------------
    mov al, dh                  ; exactly a teardown of this requester: every
    call opl_release_inst       ; channel it holds keyed off and freed, and
    jmp short .ok               ; the chip too if it had it
.on:                            ; --- verb 0: note-on --------------------------
    call opl_owned              ; CF = 1: not yet this requester's, so the
    sbb al, al                  ; claim below would be FRESH - AL remembers
                                ; (AL is dead: the verb is decoded)
    call opl_claim
    jc .bad
    call opl_keyon              ; CF = frequency out of 19..6208
    jnc .ok
    or al, al                   ; a refused note-on leaves no side effect:
    jz .bad                     ; roll back a claim THIS call created, but
    call opl_free               ; never one that predates it
    jmp .bad
.off:                           ; --- verb 1: note-off -------------------------
    call opl_owned              ; only the owner silences a channel
    jc .bad
    call opl_keyoff
    jmp .ok
.patch:                         ; --- verb 2: patch-load -----------------------
    call opl_claim
    jc .bad
    call opl_patch              ; ES:SI is the kernel's staging buffer, and
                                ; DS stays OURS - opl_patch's own tables are
                                ; in this segment
.ok:
    CLC_OR_STC .bad
.out:
    pop cx
    pop ax
    ret

;
; -----------------------------------------------------------------------------
; opl_v_info - SND_FM_INFO (SPEC.md 34.12): which chip, and what a claim gives
; out: CF=0, AL = SND_OPL2 / SND_OPL3, AH = 8 / 17. Reached only while DSV_FM
;      is published, which is only when a chip answered
; -----------------------------------------------------------------------------
opl_v_info:
    mov al, [opl_kind]
    mov ah, SND_FM_TONECH       ; 0..7
    cmp al, SND_OPL3
    jne .two
    mov ah, OPL_NCH - 1         ; ...and 9..17
.two:
    clc
    ret

; -----------------------------------------------------------------------------
; opl_v_claim - SND_FM_CLAIM (SPEC.md 34.12): every melodic channel, or none
; in:  CL = 0 OPL2 mode / 1 OPL3 mode where the chip has it; DH = the
;      requester, stamped by the kernel
; out: CF=0, AL = the mode granted, AH = the channels; CF=1 a channel is
;      somebody else's, and nothing was claimed
;
; The test and the claim are ONE pushf/cli window, opl_claim's rule (SPEC.md
; 34.3): two tasks asking at once cannot both win. Channel 8 is skipped by
; both loops - it is the tone voice and no claim ever covers it, which is
; what keeps the system beep alive under a package that holds the rest.
; -----------------------------------------------------------------------------
opl_v_claim:
    push bx
    push cx
    mov ch, cl                  ; CH = the mode asked for
    mov cl, 9                   ; CL = the channels to take
    cmp byte [opl_kind], SND_OPL3
    jne .scan
    mov cl, OPL_NCH
.scan:
    xor bx, bx
    pushf
    cli
.t:
    cmp bl, SND_FM_TONECH
    je .tn
    mov al, [opl_own+bx]
    cmp al, 0xFF
    je .tn
    cmp al, dh
    jne .busy
.tn:
    inc bl
    cmp bl, cl
    jb .t
    xor bl, bl
.c:
    cmp bl, SND_FM_TONECH
    je .cn
    mov [opl_own+bx], dh
.cn:
    inc bl
    cmp bl, cl
    jb .c
    mov [opl_xown], dh
    popf
    mov ax, (SND_FM_TONECH << 8) | SND_OPL2
    cmp cl, OPL_NCH
    jne .set                    ; the chip is an OPL2
    or ch, ch
    jz .set                     ; ...or OPL2 mode was asked for
    mov ax, 0x0501              ; 105h <- 1: NEW, the OPL3's own mode -
    call opl_wr1                ; 18 channels and their L/R bits
    mov ax, 0x0400              ; 104h <- 0: every channel 2-op
    call opl_wr1
    mov ax, 0xC830              ; THE TONE VOICE GOES ON SOUNDING: in NEW
    call opl_wr                 ; mode a channel with neither L nor R set is
                                ; silent, and the default patch's C0h is 0
    mov ax, ((OPL_NCH - 1) << 8) | SND_OPL3
.set:
    mov [opl_xmode], al
    pop cx
    pop bx
    clc
    ret
.busy:
    popf
    pop cx
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; opl_xrelease - the CHIP given back, if AL holds it (SPEC.md 34.12)
; in:  AL = an instance slot; its channels are already keyed off and freed
; out: nothing; every register preserved
;
; An OPL3 goes back to OPL2 mode with C8h as the init left it, and the eight
; low channels get the DEFAULT PATCH back - a package that only ever calls
; verb 0 must hear on channel 3 what it heard before a player sat on it.
; -----------------------------------------------------------------------------
opl_xrelease:
    cmp byte [opl_xown], 0xFF
    je .out
    cmp al, [opl_xown]
    jne .out
    push ax
    push cx
    mov byte [opl_xown], 0xFF
    cmp byte [opl_xmode], SND_OPL3
    jne .pat
    mov ax, 0x0500              ; 105h <- 0: OPL2 mode
    call opl_wr1
    mov ax, 0xC800
    call opl_wr
.pat:
    mov ch, SND_FM_TONECH       ; channels 0..7: the tone voice keeps its own
    call opl_defpat
    mov byte [opl_xmode], 0
    pop cx
    pop ax
.out:
    ret

; opl_tmrst - 04h <- 60h (mask both timers), then 04h <- 80h (reset the IRQ
; flags): the state a cold chip is in. Clobbers AX. RESIDENT:
; snd_detach calls it too, so it is not the probe's (SPEC.md 34.15.1)
opl_tmrst:
    mov ax, 0x0460
    call opl_wr
    mov ax, 0x0480
    jmp opl_wr

; opl_defpat - the default patch onto channels 0..CH-1 (opl_init's nine,
; opl_xrelease's eight). Every register preserved but CL
opl_defpat:
    push si
    push es
    push ds
    pop es                      ; opl_patch reads the patch through ES, and
    xor cl, cl                  ; OUR default one is in our own segment
.p:
    mov si, opl_defpatch
    call opl_patch
    inc cl
    cmp cl, ch
    jb .p
    pop es
    pop si
    ret

; =============================================================================
; snd_pkg - DSV_PKGCALL, a package calling us (SPEC.md 20.11, 34.12)
; in:  BL = the verb (sndpkg.inc), ES = the CALLER's segment, DS = ours
; out: per verb; CF=1 AX=0 for a verb we do not know
; =============================================================================
snd_pkg:
%ifdef SNDDIAG
    cmp bl, SNDV_DIAG           ; the debug disk's build only (SPEC.md 127.3)
    je sdg_verb
%endif
    cmp bl, SNDV_RMODE          ; (ahead of the mixer's gate: it is no mixer
    je snd_rmode                ; verb, and a machine without one has it)
    cmp bl, SNDV_MIXICON_THEME
    ja .bad
    cmp bl, SNDV_MIXINFO
    jae .mix
    cmp bl, SNDV_MIDINFO        ; ...and EVERY MPU-401 verb when there is no
    jb .go                      ; interface: its bodies are past snd_keeppm
    cmp bl, SNDV_MIDCLOSE       ; and the kernel may have dropped them too
    ja .go                      ; (SPEC.md 34.15.1). The answer they gave
    cmp word [mpu_base], 0      ; themselves, word for word
    jne .go
    mov ax, SNDE_NOMIDI
    stc
    ret
.mix:
    cmp byte [mix_kind], 0      ; EVERY mixer verb is refused HERE when there
    je .nomix                   ; is no mixer, before its body is reached:
.go:                            ; the body is past snd_keep and the kernel
    mov bp, bx                  ; may have dropped it (SPEC.md 34.15.1)                  ; a table through BP, which the kernel's
    and bp, 0x00FF              ; OSAPI_DRV_CALL banks: BX comes back as it
    shl bp, 1                   ; came, as it always did
    jmp [ds:snd_ptab+bp]        ; ...and EVERY VERB IS ENTERED AT CF = 0, the
                                ; SHL having shifted a byte: snd_ident
                                ; answers CF = 0 with no CLC of its own
                                ; (driver size pass 1)
.nomix:
    mov ax, SNDE_NOMIX          ; ...and SNDV_MIXPOP's CF = 1 is "not on the
    stc                         ; speaker", which is true: none is drawn
    ret
.bad:                           ; a verb we do not know: CF=1, AX=0
    xor ax, ax
    stc
    ret
snd_ptab:                       ; by verb number (sndpkg.inc)
    dw snd_ident, snd_pkg_oplw, mpu_v_info, mpu_v_open, mpu_v_write
    dw mpu_v_close, cvx_v_info, mix_info, mix_get, mix_set
    dw mix_icon_entry, volume_popup, mix_icon_theme_entry
%if SNDV_IDENT != 0 || SNDV_OPLW != 1 || SNDV_MIDINFO != 2 || SNDV_MIDOPEN != 3 || SNDV_MIDW != 4 || SNDV_MIDCLOSE != 5 || SNDV_DACINFO != 6
  %error "snd_ptab is indexed by the SNDV_* numbers"
%endif
; snd_rmode - SNDV_RMODE (sndpkg.inc, SPEC.md 53.2.3): the kernel carries
; this image into kern_mega's real-mode bracket (AL = 1) and back (AL = 0).
; The 8237 rule follows the mode - the block ISR may read the DMA count only
; where its line is masked across BIOS calls, which protected mode's
; reflections do and the bracket's native int 13h does not - and the kernel
; is handed the words that hold a SEGMENT, which it renames both ways.
; Nothing else of the driver knows which mode it runs in
snd_rmode:
    mov si, es                  ; the kernel's (KERNEL_SEG, or MEGA_SEL_KDATA
    cmp si, 0x60                ; in protected mode), as SNDV_MIXPOP asks
    ja snd_pkg.bad
    cmp al, 2                   ; AL = 2, THE DOOR: the list alone. It ran
    jae .list                   ; the Sound Blaster's deferred IRQ discovery
                                ; first until that became the ATTACH's
                                ; (SPEC.md 34.5.7): it is SBL_ONCE now, not
                                ; resident after the attach, so nothing here
                                ; may reach it - and the hook it would have
                                ; made is the attach's, which the drop points
                                ; at the low copy with every other cell
    xor al, 1
    mov [sbl_dpm], al           ; 1 back in protected mode, 0 in the bracket
.list:
    mov si, snd_rmlist          ; (CF = 0 from both ways here: the JAE taken,
    mov cx, (snd_rmlist_end - snd_rmlist) / 2   ; or the XOR)
    ret
snd_rmlist:
    dw sbl_rseg, sbl_extctl + 2, sbl_poolseg, sbl_seg
snd_rmlist_end:
snd_ident:
    mov ax, SND_SIG             ; (CF = 0: snd_pkg's dispatch)
    ret
SDG_VERB                        ; snddiag.inc: resident, above snd_keep
snd_pkg_oplw:                   ; SNDV_OPLW
    mov ax, SNDE_NOFM
    cmp byte [opl_kind], 0
    je .err
    mov ax, SNDE_NOCLAIM
    cmp byte [opl_xown], 0xFF
    je .err
    push bx
    push cx
    push si
    push di
    pushf
    cld
    xor di, di                  ; DI = entries written
    xor bl, bl                  ; BL = the bank, 0 until an entry says
    jcxz .done
.e:
    es lodsw                    ; AL = the register, AH = the value
    or al, al
    jnz .w
    mov bl, ah                  ; register 0: a BANK SELECT, not a write
    and bl, 1
    jmp short .nx
.w:
    call opl_regok              ; CF=1: not a claimer's register - skipped
    jc .nx
    xchg al, ah                 ; opl_wr's AH = register, AL = value
    or bl, bl
    jnz .w1
    call opl_wr
    jmp short .sh
.w1:
    call opl_wr1
.sh:
    cmp ah, 0xB0                ; a B0h write is the KEY-ON register: keep
    jb .cnt                     ; its image, so the teardown's single-write
    cmp ah, 0xB8                ; key-off (opl_keyoff) silences the note the
    ja .cnt                     ; package actually played
    push bx
    push ax
    mov al, ah
    sub al, 0xB0
    or bl, bl
    jz .b0
    add al, 9
.b0:
    xor ah, ah
    mov bx, ax
    pop ax
    mov [opl_b0+bx], al
    pop bx
.cnt:
    inc di
.nx:
    loop .e
.done:
    mov ax, di
    popf
    pop di
    pop si
    pop cx
    pop bx
    clc
    ret
.err:
    stc
    ret

; -----------------------------------------------------------------------------
; opl_regok - may a claimer write this register? (SPEC.md 34.12)
; in:  AL = the register, BL = the bank (0/1)
; out: CF=0 yes; CF=1 no. Every register preserved
;
; NO to: the second bank on an OPL2; 00h-1Fh (test, timers, CSM - and 104h/
; 105h, the OPL3's 4-op and mode registers, in bank 1); D0h-DFh and BDh (the
; rhythm mode, which would take channels 6..8 and the tone voice with them);
; and in bank 0, channel 8's A8h/B8h/C8h and its two operators, slots 12h
; and 15h - the tone voice is the system beep's and no claim covers it.
; -----------------------------------------------------------------------------
opl_regok:
    push ax
    or bl, bl
    jz .k
    cmp byte [opl_kind], SND_OPL3
    jne .no
.k:
    cmp al, 0x20
    jb .no
    cmp al, 0xA0
    jb .op
    cmp al, 0xE0
    jae .op
    cmp al, 0xD0
    jae .no
    and al, 0x0F                ; A0h..C8h: the channel is the low nibble
    cmp al, 8
    ja .no                      ; (BDh lands here: 0Dh)
    jb .yes
    or bl, bl
    jz .no                      ; channel 8, bank 0: the tone voice
    jmp short .yes
.op:
    and al, 0x1F                ; an operator register: the slot
    cmp al, 0x15
    ja .no
    or bl, bl
    jnz .yes
    cmp al, 0x12                ; channel 8's modulator...
    je .no
    cmp al, 0x15                ; ...and carrier
    je .no
.yes:
    CLC_OR_STC .no
    pop ax
    ret

; -----------------------------------------------------------------------------
; snd_release_both - the DSV_RELINST verb: give back EVERYTHING a dying
;                    instance holds, on BOTH halves of this driver
;
; in:       AL = instance slot
; out:      nothing
; clobbers: nothing (flags)
;
; The cell used to be `opl_release_inst` alone, which keys off FM channels and
; touches nothing of the Sound Blaster's - so a package that streamed and then
; closed left its staging grant behind, and with it the driver's 20KB staging
; POOL, which sbl_pool_put only releases once the last grant has gone. That is
; a 20KB claim stranded in the MIDDLE of the heap for the rest of the session
; (SPEC.md 50.3's warning about long-lived mid-heap claims), and the visible
; symptom was the next launch of the same app being refused its module buffer
; on a machine with room for it - reported from the field, reproduced here as
; System heap staying at 122K instead of returning to 102K after a close.
;
; Each half is gated on its own attach flag rather than on a published service
; word: snd_tier can take the DSP tier away and give it back all session
; (it clears DSV_STREAM to do it), and a teardown must still free memory for a
; card whose tier is currently parked.
; -----------------------------------------------------------------------------
snd_release_both:
    cmp byte [drv_up], 0        ; nothing attached at all
    je .out
    cmp byte [sbl_up], 0        ; the Sound Blaster's grants + staging pool
    je .fm
    call sbl_release_inst
.fm:
    cmp word [snd_services+DSV_FM], 0   ; the OPL's channels, if one attached
    je .out                             ; (DSV_FM is set once at attach and
    call opl_release_inst               ; never cleared, unlike DSV_STREAM)
.out:
    ret

; -----------------------------------------------------------------------------
; opl_release_inst - force-release every FM channel an instance holds
;                    (reached through snd_release_both, the DSV_RELINST cell)
; in:       AL = instance slot
; out:      nothing
; clobbers: nothing (flags)
;
; At most 9 single-write key-offs: bounded teardown work, and the dying
; instance can make no new claims.
; -----------------------------------------------------------------------------
opl_release_inst:
    push cx
    push dx
    mov dh, al
    mov cl, 0
.chan:
    call opl_owned
    jc .next
    call opl_keyoff
    call opl_free
.next:
    inc cl
    cmp cl, OPL_NCH
    jb .chan
    call opl_xrelease           ; AL = the instance: the chip too, if it had it
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; opl_state_init - the allocator's state, cleared
; in:       nothing
; out:      bitmap clear, owners 0xFF, key-off images 0
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
opl_state_init:
    push ax
    push cx
    push di
    mov di, opl_own             ; opl_own[] and opl_xown are one run of 0xFF
    mov cx, OPL_NCH + 1         ; (nobody holds a channel or the chip)...
    mov al, 0xFF
    call snd_fill
    mov cl, OPL_NCH             ; ...and opl_b0[] follows it, zeroed
    inc ax                      ; AL = 0
    call snd_fill
    pop di
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; snd_fill - store AL into CX bytes at DS:DI (ES = DS for the duration)
; out: DI past the run, CX = 0; every other register preserved; DF cleared
; -----------------------------------------------------------------------------
snd_fill:
    push es
    push ds
    pop es
    cld
    rep stosb
    pop es
    ret


%include "sb.inc"               ; the Sound Blaster half (SPEC.md 34.5/34.6)
%include "mpu.inc"              ; ...and the MPU-401's MIDI out (SPEC.md 34.13)
%include "covox.inc"            ; ...and the Covox's port (SPEC.md 34.14)

%ifdef PICOMEM
%include "picomem.inc"          ; ...and the PicoMEM's side of getting one to
                                ; exist at all (SPEC.md 34.10). In by default;
                                ; `make NOPICOMEM=1` is the driver without it
                                ; (SPEC.md 34.10.3)
%endif

; =============================================================================
; State - ALL OF IT, and all of it LAST and ZERO. A driver has no .bss of its
; own: os88drv.py strips the image's trailing zero paragraphs off the file and
; the kernel zeroes them again at load (drivers/os88drv.inc), so this whole
; block costs RAM and not disk. That is why no cell here starts non-zero: the
; ones that mean "nobody" as 0xFF (opl_own[], opl_xown, sbl_irq...) are stored
; by opl_state_init and sbl_state_init, which every attach runs first.
; =============================================================================

drv_up:     db 0                ; 1 = attached, so detach knows there is work
opl_own:    times OPL_NCH db 0  ; per-channel owner instance (0xFF = none).
                                ; 9..17 are an OPL3's second bank
opl_xown:   db 0                ; the instance holding the CHIP (SND_FM_CLAIM),
                                ; 0xFF = nobody - SNDV_OPLW's gate. MUST
                                ; follow opl_own[]: opl_state_init fills the
                                ; two as one run
opl_b0:     times OPL_NCH db 0  ; per-channel B0h image: the single-write
                                ; key-off's source (SPEC.md 8.2/34.3). Follows
                                ; opl_xown for the same fill
opl_kind:   db 0                ; 0 none / SND_OPL2 / SND_OPL3 (opl_probe)
opl_fast:   db 0                ; 1: an OPL3-class chip, its short delays
opl_xmode:  db 0                ; the mode it was granted: SND_OPL2 / SND_OPL3
%if (opl_xown - opl_own != OPL_NCH) || (opl_b0 - opl_xown != 1)
  %error "opl_state_init fills opl_own[], opl_xown and opl_b0[] as one run"
%endif
MPU_STATE
SBL_STATE
SDG_STATE                       ; snddiag.inc: the debug disk's record
mix_kind:   db 0                ; 0 = no mixer: 1/2/3 the CT1335/1345/1745.
                                ; It is the CORE's byte and not MIX_STATE's,
                                ; because it is what says whether anything
                                ; below snd_keep exists (SPEC.md 34.15.1)

; =============================================================================
; snd_keep - THE END OF WHAT A MACHINE WITH NOTHING BUT THE TIERS KEEPS
; (SPEC.md 34.15.1). Below it are FOUR runs, and the attach keeps the image up
; to the end of the LAST one it found a user for, writing that offset into
; the header's DRV_H_KEEP (the kernel shrinks the claim to it):
;
;   snd_keep:    [the PicoMEM's: pm_runaway, pm_tick]       - [pm_base]
;   snd_keeppm:  [the MPU-401's: mpu_put, mpu_hush, verbs]  - [mpu_base]
;   snd_keepmpu: [the mixer and the volume popup, + state]  - [mix_kind]
;   snd_keepmix: [attach-only]                              - nobody
;
; Each is reached only behind its own test in the runs above it: sbl_tick
; asks [pm_up] (and DSV_TICK is pm_tick only when pm_tickpub saw [pm_base]),
; snd_pkg refuses the MPU verbs without [mpu_base] and so does mpu_detach's
; road to mpu_leave, and the mixer's doors test [mix_kind] or rest
; on a cap only it grants. A run kept for a later one's sake costs nothing
; that was not kept before, so no machine keeps more than it did with two.
; None of this is the file's trailing zero run - the attach-only code past
; snd_keepmix is - so the state below ships on the disk as zeros.
; =============================================================================
snd_keep:
%ifdef PICOMEM
PM_RES                          ; picomem.inc
%endif
snd_keeppm:
MPU_RES                         ; mpu.inc
snd_keepmpu:
%include "volume.inc"           ; the loaded driver's quick-volume popup
%include "mixer.inc"            ; hardware mixer verbs (SPEC.md 34.15)
SBL_PRO                         ; sb.inc: an SB Pro stereo stream's mixer
                                ; half, which only [mix_kind] = 2 reaches

MIX_STATE                       ; (zero, and SHIPPED now: they are no longer
VOLUME_STATE                    ; the file's trailing run - see snd_keepmix)

; =============================================================================
; snd_keepmix - THE END OF WHAT A MACHINE WITH A MIXER KEEPS (SPEC.md 34.15.1).
; Everything below runs inside DRVV_ATTACH and never again - the probes, the
; OPL's one-time init, the PicoMEM's bring-up and the mixer's own probe - so
; the attach hands it back on EVERY machine: DRV_H_KEEP is this offset with a
; mixer and snd_keep without one. The Sound Blaster's scan and IRQ discovery
; are here too (sb.inc's SBL_ONCE, through sbl_find): DRVV_TIER re-runs
; sbl_attach all session, but that only resets the DSP at the base the scan
; settled, and the first open hooks the line the discovery settled - neither
; asks the hardware again. So is DRVV_ATTACH's own body, snd_attach. Nothing
; above may call down here after the attach returns, and t_sndonce is what
; says so.
; The price is that the state above is no longer the file's trailing zero
; run, so its zeros ship - ~240 bytes now (the core's state and the mixer's;
; ~1.3KB when the popup's slider band was still in it), a few bytes under
; PKGZ.
; =============================================================================
snd_keepmix:
; -----------------------------------------------------------------------------
; snd_attach - DRVV_ATTACH's body, entered from snd_entry (SPEC.md 51.2).
; BELOW snd_keepmix on purpose: it runs once, before the attach shrinks the
; claim, so every byte of it is handed back on every machine.
; -----------------------------------------------------------------------------
snd_attach:
    mov si, snd_services        ; the answer, and the base every cell below is
                                ; written through (drv_attach banks SI)
    ; --- attach ---------------------------------------------------------------
    ; TWO tiers, independently present. Either one alone is worth attaching
    ; for, so the refusal is only when NEITHER answers - and the service
    ; table is built from what actually replied, so a machine with an AdLib
    ; and no Sound Blaster publishes FM and no stream verb at all.
                                ; [drv_up] is 0 here without a store: the
                                ; image was loaded a moment ago and ATTACH is
                                ; the first verb it gets (os88drv.inc's
                                ; OS88_STATE) - a tier change re-runs
                                ; sbl_attach, never this
%ifdef PICOMEM
    call pm_init                ; a PicoMEM's AdLib and Sound Blaster do not
                                ; answer until the card is told to install
                                ; them, and on DOS that is PMINIT.EXE's job
                                ; (SPEC.md 34.10). HERE, three instructions
                                ; ahead of the probe that has to find them,
                                ; because this is the only point in the system
                                ; that is defined to be between drv_boot and
                                ; the first port read. It answers nothing: a
                                ; card that came up is found below because it
                                ; is now really there, and a machine with no
                                ; PicoMEM in it has had a hundred reads of
                                ; 2A3h and not one write anywhere
%endif
    call opl_probe              ; the timer-flag dance; a present chip is
    jc .nofm                    ; FULLY initialised before this returns
    inc byte [drv_up]           ; 0 -> 1: the first thing to attach
    mov word [si+DSV_FM], opl_fm_op
    mov word [si+DSV_TONE], opl_tone
    mov word [si+DSV_RELINST], snd_release_both
    or word [si+DSV_CAPS], SND_CAP_FM
    or word [si+DSV_TIERS], 1 << SND_RT_FM
    mov word [si+DSV_NAME], snd_s_opl
%ifdef PICOMEM
    call pm_tickpub             ; the card's AdLib wants a tick of its own
%endif                          ; (SPEC.md 34.10.6), with or without a DSP
.nofm:
    call sbl_find               ; the reset scan and the IRQ discovery, ONCE
                                ; a load (SPEC.md 34.5): both are below
                                ; snd_keepmix, and a tier change re-uses the
                                ; answer rather than asking again
    call sbl_attach             ; publish what sbl_find settled
    jnc .sbok
    cmp al, DRVE_TWICE
    je .bug                     ; NOT .nosb. Every other refusal here is a fact
                                ; about the machine and degrades to FM-only,
                                ; which is a real configuration; this one says
                                ; we attached twice, and swallowing it would
                                ; leave the driver up and looking fine with the
                                ; report thrown away - the exact silence the
                                ; code exists to break. It is a FUTURE
                                ; regression's guard: the DRVV_READY
                                ; fallthrough that used to reach here is fixed
                                ; above, so nothing should ever take this jump
    jmp short .nosb
.sbok:
    mov byte [drv_up], 1
    cmp byte [sbl_verhi], 4     ; a DSP 4 (an SB16 or a true compatible)
    jb .sbo                     ;   carries an OPL3-class chip: its short
    mov byte [opl_fast], 1      ;   write delays (SPEC.md 34.12.1), whatever
.sbo:                           ;   opl_kind_probe made of the second bank
    call mix_probe              ; save/test/restore; no mixer reset (34.15)
    call snd_sb_pub             ; the stream verb, the tick, the caps and the
                                ; card's name - what DRVV_TIER's "on" also
                                ; publishes - and then the two cells only an
                                ; attach writes
    mov word [si+DSV_RELINST], snd_release_both
                                ; ...and the release verb, which the OPL leg
                                ; above may already have published. It must be
                                ; set by EITHER half attaching, because it is
                                ; now the one entry that releases BOTH - a
                                ; card with no OPL still has grants and a
                                ; staging pool to give back
    or word [si+DSV_TIERS], 1 << SND_RT_SB
                                ; ...and THIS is the only place that bit is
                                ; ever set: snd_tier may take the DSP tier
                                ; away and give it back all session, but
                                ; whether a card is in the machine was
                                ; settled here and cannot change until the
                                ; driver is reloaded. That is what lets the
                                ; Control Panel grey the row instead of
                                ; running the six-base reset scan on a click
                                ;
                                ; DSV_NAME (snd_sb_pub) is what the Control Panel's Sound
                                ; page calls the CARD ROW, and the SOUND
                                ; BLASTER TAKES IT WHENEVER IT ATTACHES -
                                ; unconditionally, overwriting the OPL2's.
                                ;
                                ; It used to defer to whatever named itself
                                ; first, on the reasoning that the row is the
                                ; TONE sink and the tone comes out of the
                                ; OPL2. That is true and it is still the wrong
                                ; name, because EVERY Sound Blaster carries an
                                ; OPL2 of its own and that chip is probed
                                ; FIRST: the row therefore read 'AdLib' on
                                ; every real Sound Blaster ever made, and the
                                ; page's one statement about the machine's
                                ; hardware named the smaller half of it. The
                                ; tone still comes out of an OPL2 either way -
                                ; the SB's - so the new name is no less true
                                ; of the sink, and strictly more true of the
                                ; card. It doubles as the answer to "did the
                                ; DSP tier attach?", since nothing else can
                                ; put that string on the page.
.nosb:
    push si
    call mpu_find               ; (an ALS100+'s switched on: 34.13.4)
    pop si                      ; THE THIRD REASON TO ATTACH (SPEC.md 34.13):
    mov ax, snd_s_mpu           ; an MPU-401 alone is worth loading for - a
    call snd_upnm               ; module on the connector is a whole synth
                                ; the package reaches through DSV_PKGCALL
                                ; (attach only - READY jumps past both
                                ; probes to .ready - so SI is ours)
    call cvx_probe              ; THE FOURTH (SPEC.md 34.14): parallel ports
                                ; a Covox could be on. It says only that the
                                ; Sound page's Covox choices are live (their
                                ; DSV_TIERS bits) - the DAC is undetectable
                                ; and is never published here, only by the
                                ; tier the user picks (snd_tier's tail). It
                                ; ends in snd_upnm itself
    cmp byte [drv_up], 0
    je .nohw
    mov ax, snd_keepmix         ; WHAT THIS MACHINE KEEPS (SPEC.md 34.15.1):
    cmp byte [mix_kind], 0      ; never the attach-only code past snd_keepmix,
    jne .keep                   ; and of the three runs below it, everything
    mov ax, snd_keepmpu         ; up to the last one this machine has a user
    cmp word [mpu_base], 0      ; for - a mixer, an MPU-401, a PicoMEM - or
    jne .keep                   ; none of them. The kernel shrinks the claim
%ifdef PICOMEM                  ; to it
    mov ax, snd_keeppm
    cmp word [pm_base], 0
    jne .keep
%endif
    mov ax, snd_keep
.keep:
    mov [DRV_H_KEEP], ax        ; Settled HERE and only here: mix_probe runs
                                ; at attach alone, so a tier change cannot
                                ; bring a mixer into existence
    sub ax, strict word $$      ; ...and IN THE HMA, where there is no claim
    or ah, MEMHMA_KEEP >> 8     ; to shrink, the pool block is cut the same
    call OSAPI_MEM_HMA          ; (SPEC.md 51.1.3.1) - before HDD.DRV and
                                ; NET.DRV are placed above it, so the freed
                                ; run is the pool's free middle, not a hole.
                                ; CF = 1 in the heap: the kernel's shrink.
                                ; STRICT WORD: `$$` is 0 at org 0 and C000 at
                                ; DRV_HMA_ORG, and the two assemblies must be
                                ; byte-parallel for the relocation diff
.ready:
    jmp snd_ready
.nohw:
%ifdef PICOMEM
    call pm_undo                ; ...and if we turned a PicoMEM's DSP on and
                                ; then found nothing, put it back: SPEC.md
                                ; 51.2's attach is all-or-nothing, and a
                                ; refusal that left a port changed is exactly
                                ; what that rule forbids. NOT on the .bug path
                                ; below - DRVE_TWICE means an attach is
                                ; already live and owns the card
%endif
    mov al, DRVE_HW             ; the reason, explicitly: attach's refusal may
.bug:                           ; carry a DRVE_* now (SPEC.md 51.2) and the
    stc                         ; kernel reads whatever AL holds - so .bug
    ret                         ; joins here with DRVE_TWICE already in AL

; =============================================================================
; opl_probe - the OPL2 timer-flag dance (SPEC.md 34.2, binding)
;
; in:       nothing
; out:      CF = 0 present - and the chip is FULLY initialised (registers
;           zeroed, waveform select on, default patch on all 9 channels)
;           before this returns, the publish-last idiom; CF = 1 absent
; clobbers: nothing else (flags)
;
; Mask/reset via 04h<-60h/80h, read status s1; timer-1 count FFh + start
; 21h; wait >= 80us by counted status reads; read s2; present iff
; (s1 & E0h) == 00h and (s2 & E0h) == C0h; clean up 04h<-60h/80h.
; =============================================================================
opl_probe:
    push ax
    push bx
    push cx
    push dx
    call opl_state_init         ; before any write: a reload starts clean
    call opl_tmrst              ; mask both timers, reset the IRQ flags
    mov dx, 0x388
    in al, dx
    mov bl, al                  ; s1: the flags must read clear
    mov ax, 0x02FF              ; timer 1 count FFh (overflows in 80us)
    call opl_wr
    mov ax, 0x0421              ; start timer 1, timer 2 masked
    call opl_wr
    mov cx, 200                 ; >= 80us of counted status reads on any
.wait:                          ; bus (an ISA `in` is ~1-6us; QEMU: instant)
    in al, dx
    loop .wait
    in al, dx
    mov bh, al                  ; s2: overflow + timer-1 flags must be set
    call opl_tmrst              ; clean up: mask + reset, leaving the flags
    and bl, 0xE0                ; clear for the next reader
    jnz .absent
    and bh, 0xE0
    cmp bh, 0xC0
    jne .absent
    call opl_kind_probe         ; OPL2 or OPL3 (SPEC.md 34.12)
    call opl_init               ; present: configure FULLY, then say so
    CLC_OR_STC .absent          ; (snd_attach reads CF alone). .absent
                                ; stores no [opl_kind] = 0: it IS 0, the
                                ; image's zero state - ATTACH is the first
                                ; verb a freshly loaded image gets (the
                                ; [drv_up] note in snd_attach) and only
                                ; opl_kind_probe, past both tests, writes it
    pop dx
    pop cx
    pop bx
    pop ax
    ret


; -----------------------------------------------------------------------------
; opl_kind_probe - OPL2 or OPL3? (SPEC.md 34.12)
; in:  a chip that has just passed the timer dance, its flags reset
; out: [opl_kind] = SND_OPL2 / SND_OPL3; clobbers AX, BX, CX, DX - which
;      opl_probe, the one caller, banks (driver size pass 1)
;
; TWO TESTS, and an OPL3 must pass both. The first is the one every period
; driver used: an OPL2 reads 1s in BOTH status bits 1-2 (one alone is no
; OPL2's answer, and Linux takes it for an OPL3 too). It is not
; enough here, because an EMULATED OPL2 may read 0s there too (one that
; returns only the flag bits), and a player that then believed in a second
; bank would send half its voices nowhere. So the second asks the bank
; directly: timer 1 is programmed through 38Ah. On an OPL3 that is 102h/104h -
; unused, and the 4-op select, which is zeroed again below - and the timer
; never runs; on an OPL2 whose decode ALIASES 38Ah onto 388h it is 02h/04h,
; and it does.
;
; NEW (105h) IS SET FIRST. Out of NEW mode a YMF262 masks the bank bit of
; every register but 105h, so there 38Ah IS bank 0, the timer ran and every
; genuine OPL3 was called an OPL2 (an ALS100+, 86Box's SB16). An aliasing
; OPL2 has no register 05h and ignores the write.
; -----------------------------------------------------------------------------
opl_kind_probe:
    mov byte [opl_kind], SND_OPL2
    mov dx, 0x388
    in al, dx
    and al, 0x06
    cmp al, 0x06
    je .out                     ; 1s in bits 1-2: an OPL2
    mov ax, 0x0501              ; NEW, or the second bank is the first
    call opl_wr1
    mov ax, 0x02FF              ; timer 1 through the SECOND bank's ports
    call opl_wr1
    mov ax, 0x0421
    call opl_wr1
    mov cx, 200                 ; the same >= 80us the presence test waits
.wait:
    in al, dx
    loop .wait
    in al, dx
    mov bl, al
    mov ax, 0x0400              ; 104h <- 0 (or 04h on an alias: unmasked
    call opl_wr1                ; and stopped, then masked and reset below)
    mov ax, 0x0200
    call opl_wr1
    mov ax, 0x0500              ; OPL2 mode again, until a claim asks
    call opl_wr1
    call opl_tmrst
    and bl, 0xE0
    jnz .out                    ; the timer RAN: 38Ah is 388h, an OPL2
    mov byte [opl_kind], SND_OPL3
    mov byte [opl_fast], 1      ; (its short write delays, SPEC.md 34.12.1)
.out:
    ret

; -----------------------------------------------------------------------------
; opl_init - one-time chip init
; in:       nothing
; out:      registers 01h..F5h zeroed, 01h <- 20h (waveform select enabled),
;           BDh <- 0, the default patch on all 9 channels
; clobbers: AX, CX - opl_probe, the one caller, banks both
;
; ~245 writes ~= 25-70ms on the floor machine. Cold, once, at attach.
; -----------------------------------------------------------------------------
opl_init:
    mov ax, 0x0100              ; AL = 0 once: opl_wr keeps AX
.zero:
    call opl_wr
    inc ah
    cmp ah, 0xF6                ; 01h..F5h inclusive
    jb .zero
    mov ax, 0x0120              ; waveform select enable
    call opl_wr
    mov ax, 0xBD00              ; BDh <- 0: melodic mode, no drums
    call opl_wr
    cmp byte [opl_kind], SND_OPL3
    jne .one
    mov ax, 0x0501              ; an OPL3's SECOND bank too - in NEW mode,
    call opl_wr1                ; or these land in bank 0: a warm restart
    mov ax, 0x2000              ; inherits whatever the last program left
.zero1:                         ; there, and a player's claim reads it as
    call opl_wr1                ; silence until it writes it (SPEC.md 34.12)
    inc ah
    cmp ah, 0xF6
    jb .zero1
    mov ax, 0x0400              ; 104h <- 0: 2-op
    call opl_wr1
    mov ax, 0x0500              ; 105h <- 0: OPL2 mode until a claim asks
    call opl_wr1
.one:
    mov ch, 9                   ; the default voice on all nine channels
    jmp opl_defpat              ; (its RET is ours)

    SBL_ONCE                    ; sb.inc: the reset scan and the IRQ
                                ; discovery, through sbl_find (SPEC.md 34.5)
    MPU_ONCE                    ; mpu.inc: mpu_find, mpu_probe, helpers
    OS88_PIN                    ; ...and os88_pin, whose one caller is
                                ; mpu_probe (SPEC.md 51.9.2)
    CVX_ONCE                    ; covox.inc: cvx_probe, falling into snd_upnm
%ifdef PICOMEM
    PM_ONCE                     ; picomem.inc: the card's bring-up and undo
%endif
    MIX_ONCE                    ; mixer.inc: mix_probe

OS88_DRV_END
