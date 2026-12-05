; =============================================================================
; os8088 - snd.inc
;
; The sound layer (SPEC.md 34), and all of it: the tone tier's
; owner/priority/generation router, the PC speaker driver (tone + PWM
; exclusive clips), snd_tick (the one scheduler touch-point), and the os8088
; API slot targets - caps, tone, play, FM and stream (SOUND.DRV's, reached
; through drv_svc) and the bracket's OSAPI_FSX_SPK.
;
; THE PC SPEAKER IS THE ONLY RESIDENT SINK. The card tiers - OPL2, Sound
; Blaster, MPU-401, Covox - are SOUND.DRV's (SPEC.md 34, 51), and with them
; went the 64KB SND_SEG the resident cards needed for DMA buffers, a record
; ring and a staging pool. What stays resident is the tone router, the
; speaker, the clip and bracket doors, and the places the driver is reached:
; DSV_CAPS, DSV_FM and DSV_STREAM, DSV_TONE (snd_tone_out), DSV_TICK and
; DSV_RELINST. The clip needs no buffer at all: osapi_snd_play takes the
; caller's ES:SI and paces it out of the caller's own memory - the samples
; are the app's problem, not the kernel's.
;
; Speaker PCM (SPEC.md 34.4): ch2 in mode 0 lobyte-only is the modulator -
; one `out 42h, AL` per sample emits a low pulse of AL PIT-cycles and the
; cone integrates the train; the pacer READS the scheduler's ch0 by
; latching, one atomic latch+read triple per poll (SPEC.md 34.1, binding),
; and ch0 is never written. The clip runs to completion on the caller's
; task under sch_lock (disk_read's contract, SPEC.md 7) with IF=1; a
; mouse click always aborts it (the release-folding baseline below).
;
; Concurrency (SPEC.md 34.3, binding): every grant, steal and release updates
; the owner record (generation, priority, expiry) AND its ports inside one
; pushf/cli..popf window - snd_tick runs at IF=0 between any two task-context
; instructions, and the generation guard on tone expiry is only sound because
; task-side writers are atomic with respect to the tick.
;
; Boot gate (SPEC.md 34.7, binding): int 08h is hooked seconds before
; snd_init runs, when .bss holds only the load's zeros, so snd_tick's first
; instruction tests snd_live - a db 0 in initialised .text data, set to 1 as
; snd_init's LAST act. Every byte snd_tick can read is either initialised
; .text data or sits behind that gate.
;
; Port ownership (SPEC.md 34.1): PIT channel 2 + port 61h have one owner and
; one mode at a time (snd_ch2mode: 0 free / 1 tone / 2 PWM); every 61h access
; is read-modify-write under pushf/cli..popf because the upper bits belong to
; the XT's keyboard/parity logic. snd_init saves the boot state of bits 0-1;
; snd_unhook restores it. PIT channel 0 is touched only by the
; bracket door (OSAPI_FSX_SPK, SPEC.md 34.11): it trims the bracket's own
; divisor at open, and spk_off puts it back and reloads the channel.
; =============================================================================

; --- capability bits (SPEC.md 34.2) ------------------------------------------
; Two survive the sound-card removal, because the PC speaker is the only sink
; there is: a square voice, and the CPU-paced clip contract of SPEC.md 34.4.
; The FM / background-PCM / input bits went with the hardware that had them.
SND_CAP_TONE     equ 01h        ; square voice: freq on/off
SND_CAP_PCM_EXCL equ 08h        ; CPU-paced PCM out - exclusive clip contract
SNDV_MIXICON    equ 10         ; sndpkg.inc, held equal by t_mirror
SNDV_MIXPOP     equ 11         ; kernel-private mixer UI verbs (34.15)
SNDV_MIXICON_THEME equ 12      ; themed icon, legacy verb 10 remains available
SND_CAP_MIXER    equ 0200h      ; physical mixer, independent of sound tier
%if SND_CAP_MIXER & 0FFh
  %error "menu_sound (menu.inc) takes DL - this bit's low byte - as a zero"
%endif
SND_CAP_LPTDAC   equ 0100h      ; a Covox, announced by the user's tier -
                                ; the driver's bit, read by the Sound page's
                                ; dot (ctrl.inc) and nothing resident (34.14)

; --- which sound hardware the machine uses (SPEC.md 34.8), a user setting ---
; Three tiers, not two, and the middle one is the point: an AdLib is an OPL2
; and nothing else, and EVERY Sound Blaster carries an OPL2 - so an SB owner
; who picks AdLib gets FM with no DMA buffer, no IRQ and no worker task. On a
; 128KB machine that is 12KB of a 55KB heap back for a tier they were not
; using. It is a CHOICE and not a probe result, which is why it persists.
SND_RT_AUTO equ 0               ; unset (a fresh SYSTEM.CFG): the best tier
                                ; that actually answered at boot
SND_RT_SPK  equ 1               ; the PC speaker, whatever else is loaded
SND_RT_FM   equ 2               ; AdLib: FM only - no streams, no 12KB
SND_RT_SB   equ 3               ; Sound Blaster: FM and streams both
SND_RT_LPT  equ 4               ; Covox on LPT1; + 1 LPT2, + 2 LPT3: FM, no
                                ; streams, and that parallel port's DAC
                                ; (SPEC.md 34.14) - SIBLINGS of SND_RT_FM, not
                                ; rungs above SND_RT_SB, so they are compared
                                ; for as `>= SND_RT_LPT` and never in the
                                ; ladder's own `>= SND_RT_SB`. No
                                ; resident byte reads it: snd_rt_card already
                                ; sends a tone to the driver for anything but
                                ; SND_RT_SPK, which is the AdLib here
%if SND_RT_LPT != 4
  %error "ctrl.inc's Sound page numbers a Covox port CPS_NROW + n = 4 + n, and that is its tier SND_RT_LPT + n"
%endif
SND_RT_CARD equ SND_RT_FM       ; the old two-value name, kept so a SYSTEM.CFG
                                ; written before the split still reads as "a
                                ; card" - and reads as the CHEAP card, which
                                ; is the safe way to be wrong

SND_PRI_UI  equ 0C0h            ; kernel UI beeps (SPEC.md 34.3)
SND_PRI_PKG equ 040h            ; documented package default priority

SND_PATCH_N equ 11              ; bytes in an OPL patch (SPEC.md 34.2) - the
                                ; length osapi_snd_fm_x stages, and the length
                                ; the driver reads back
%if SND_PATCH_N != 11
  %error "SND_PATCH_N is the OPL patch's length (SPEC.md 34.2) and the driver is NOT told it: drivers/sound/sound.asm's opl_patch reads 5 modulator bytes, 5 carrier bytes and 1 feedback byte out of the staging buffer and stops. Changing this changes what is staged and not what is read"
%endif

; =============================================================================
; Initialised .text data (SPEC.md 34.7): everything snd_tick or an early
; caller could read before snd_init has stored the .bss state.
; =============================================================================

snd_live:      db 0             ; the boot gate: set LAST by snd_init (34.7)
snd_excl_ok:   db 1             ; policy: exclusive clips allowed (34.4)

snd_route:     db SND_RT_AUTO   ; where tones go (SPEC.md 34.8). Initialised
                                ; .text, not .bss: snd_tone_out reads it on
                                ; the machine's first beep, and SYSTEM.CFG
                                ; may not exist at all

; =============================================================================
; The PC speaker tone driver (SPEC.md 34.2)
; =============================================================================

; -----------------------------------------------------------------------------
; snd_tone_out - the tone tier's current sink (SPEC.md 34.2/51.4)
;
; in:       AX = frequency Hz (0 = off), DL = voice
; out:      CF = 0 done, CF = 1 unsupported voice/frequency
; clobbers: nothing else (flags)
;
; One test decides where a tone goes. A loaded driver that publishes DSV_TONE
; TAKES the tier - which is what an OPL2 does, and the reason it does is that
; an FM note costs two register writes and then no CPU at all, so tones move
; off the speaker and leave it for the exclusive-clip tier that has nowhere
; else to go (SPEC.md 34.4). With no driver, or one that publishes no tone op
; (a Sound Blaster), the answer is the speaker exactly as before.
;
; Reached from snd_tick's expiry path, so this can run INSIDE IRQ0 at IF=0.
; That is sanctioned and bounded: the driver's key-off is one register write
; (SPEC.md 8.2).
; -----------------------------------------------------------------------------
snd_tone_out:
%ifdef OS88_SNDCARD
    call snd_rt_card
    jc spk_tone                 ; tail call: the speaker, and CF is its own
    push bp
    mov bp, [drv_svc+DSV_TONE]
    call drv_svc_call
    pop bp                      ; POP leaves the driver's CF alone
    ret
%endif                          ; SPEC.md 34.0: there is no other sink on
                                ; kern_small, so the test above has one
                                ; answer - and it FALLS INTO spk_tone, which
                                ; is why this sits directly above it (the
                                ; jc is a short jump for the same reason)


; -----------------------------------------------------------------------------
; spk_tone - the speaker row's tone op
;
; in:       AX = frequency in Hz (19..20000), or 0 = off; DL = voice (0 only)
; out:      CF = 0 done, CF = 1 unsupported voice/frequency
; clobbers: nothing else (flags)
;
; On: divisor = 1193182/AX, then the mode-3 quad (0B6h -> 43h, divisor lo/hi
; -> 42h, 61h |= 03h) under pushf/cli..popf. Off: 61h &= 0FCh, same window.
; The 61h upper bits are preserved - they belong to the XT's keyboard and
; parity logic (SPEC.md 34.1).
; -----------------------------------------------------------------------------
spk_tone:
    push ax
    push bx
    push dx
    or dl, dl                   ; the speaker has exactly one voice
    jnz .bad
    or ax, ax
    jz .off
    cmp ax, 19                  ; divisor must fit 16 bits (SPEC.md 34.2)
    jb .bad
    cmp ax, 20000
    ja .bad
    xchg ax, bx                 ; divisor = 1193182 / freq. xchg, not mov: AX
                                ; is dead here - the next two instructions
                                ; load the dividend into DX:AX
    mov dx, 0x0012              ; 1193182 = 0x1234DE
    mov ax, 0x34DE
    div bx                      ; AX = divisor (freq >= 19 keeps it 16-bit)
    xchg ax, bx                 ; BL/BH = divisor lo/hi; AX is dead again -
                                ; `mov al, 0xB6` is the next write and AH is
                                ; never read
    pushf
    cli
    cmp byte [snd_ch2mode], 1   ; ...AND ONLY WHEN A TONE IS NOT ALREADY
    je .count                   ; SOUNDING (SPEC.md 34.1.1): the control word
    mov al, 0xB6                ; RESTARTS the wave, so writing it on every
    out 0x43, al                ; change makes a glide wobble instead of glide.
.count:                         ; Mode 3 takes a new count at the end of the
    mov al, bl                  ; current half-cycle, which is a clean retune,
    out 0x42, al                ; and mode 3 is this chip's resting state -
                                ; spk_pcm_idle latches it back (34.4)
    mov al, bh
    out 0x42, al
%ifdef KERN_BIG
    call spk_gate_on            ; gate + speaker data on; upper bits kept
    jmp short .pf
%else                           ; (kern_small: spk_gate_on's one caller, so
    in al, 0x61                 ; written here, and the arms share the `out`
    or al, 0x03                 ; - kernel size pass 20, -6)
    jmp short .out61
%endif
.off:
    pushf
    cli
    in al, 0x61
    and al, 0xFC
.out61:
    out 0x61, al                ; both arms end in the popf that closes
.pf:                            ; SPEC.md 34.1's window and the CF=0 answer
    popf
    CLC_OR_STC .bad             ; CF = 0 done, or (.bad) CF = 1 refused
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; spk_pwm_on - channel 2 as SPEC.md 34.4's PWM: mode 0, lobyte only, then the
; gate and the speaker data high (spk_gate_on, which spk_tone enters for the
; second half alone). IF = 0 by the caller: 61h is read-modify-write and its
; upper bits are the XT's keyboard and parity logic (34.1). A clip and the
; speaker door both open the PWM here.
; clobbers: AL
; -----------------------------------------------------------------------------
%ifdef KERN_BIG                 ; (kern_small plays no PWM at all: SPEC.md
spk_pwm_on:                     ; 34.4.1 - only the tone's second half is its,
    mov al, 0x90                ; and spk_tone writes that out itself)
    out 0x43, al
spk_gate_on:
    in al, 0x61
    or al, 0x03
    out 0x61, al
    ret
%endif

%ifdef KERN_BIG                 ; the clip is kern_big's (SPEC.md 34.4.1)
; =============================================================================
; The PC speaker PWM clip driver (SPEC.md 34.4, Phase 2)
; =============================================================================

; -----------------------------------------------------------------------------
; spk_pcm_idle - restore ch2 to tone-idle and release the PWM grant
;
; in:       nothing
; out:      nothing; ch2 gate low, mode 3 latched, snd_ch2mode = 0,
;           snd_pcm_busy = 0
; clobbers: nothing (flags)
;
; The whole release - the ports AND the ownership record - sits in a single
; pushf/cli..popf window (SPEC.md 34.3, binding: a release is one unit, so
; a tick can never see idle ports with a still-armed mode byte or the
; reverse). The bare mode-3 control word leaves ch2 programmed but silent,
; awaiting a divisor from the next spk_tone; the gate is already low.
; -----------------------------------------------------------------------------
spk_pcm_idle:
    push ax
    pushf
    cli
    in al, 0x61                 ; gate + speaker data low, upper bits kept
    and al, 0xFC
    out 0x61, al
    mov al, 0xB6                ; ch2 back to mode-3 idle (SPEC.md 34.4)
    out 0x43, al
    xor ax, ax                  ; mode 0 and busy 0, the pair as one word
    mov [snd_ch2mode], ax       ; (AX is banked above)
    popf
    push dx                     ; ...and tell the other tier the machine is
    xor dl, dl                  ; its own again (SPEC.md 34.9). Outside the
    call snd_str_busy           ; IF=0 window: this is a far call into a
    pop dx                      ; driver, not a port write
    pop ax
    ret
%endif

; =============================================================================
; The tone tier router (SPEC.md 34.3): one logical channel, single owner,
; priority steal, generation-guarded expiry.
; =============================================================================

; -----------------------------------------------------------------------------
; snd_tone_req - request (or release) the tone channel
;
; in:       AX = frequency Hz (0 = off), CX = duration ticks (0 = until off),
;           DL = priority, DH = requesting instance slot (0xFF = kernel)
; out:      CF = 1 refused (higher-priority owner, bad frequency, or ch2 held
;           by a PWM clip); CF = 0 granted, AL = owner generation
; clobbers: nothing else (flags)
;
; The whole request - priority compare, port programming, record stamp - runs
; in a single pushf/cli..popf window (SPEC.md 34.3, binding): a tick landing
; between the generation stamp and the expiry store could otherwise silence a
; just-granted tone. Tone-off obeys the same priority compare, so background
; audio cannot silence an alert.
; -----------------------------------------------------------------------------
snd_tone_req:
    push bx                     ; BX and SI only: nothing here writes CX, and
    push si                     ; DX comes back as it came, the one write to
    pushf                       ; it (DL, for the sink) banked round its call
                                ; (kernel size pass 17, -4)
    cli
    cmp byte [snd_live], 0      ; not initialised: .bss is garbage - refuse
    je .refuse
    cmp byte [snd_town_act], 0  ; steal policy: >= takes the channel,
    je .free                    ; < is refused (SPEC.md 34.3)
    cmp dl, [snd_town_pri]
    jb .refuse
.free:
    or ax, ax
    jz .off

    ; --- tone on ------------------------------------------------------------
    cmp byte [snd_ch2mode], 2   ; a PWM clip holds ch2: tone refused (34.1).
    je .refuse                  ; Asked even when the tone is going to an
                                ; OPL2 - the clip owns the machine's one
                                ; exclusive tier and a tone under it would
                                ; sound over a frozen desktop
    push dx
    xor dl, dl                  ; voice 0
    call snd_tone_out           ; the tier's sink: a loaded driver's, else
    pop dx                      ; the speaker's. CF = bad frequency
    jc .refuse                  ; nothing changed: the old owner still sounds
    mov [snd_town_pri], dx      ; stamp the owner record - same IF=0 window
                                ; as the port writes (SPEC.md 34.3). DL the
                                ; priority, DH the instance: one word
                                ; (adjacent - the %if under the .bss)
    mov [snd_town_exp], cx
    mov al, 1                   ; one immediate for both bytes (AL is the
    mov [snd_town_act], al      ; generation's below - kernel size pass 16, -2)
    mov [snd_ch2mode], al
.granted:                       ; ...and a release updates the record too
    inc byte [snd_gen]          ; (34.3): the generation, which is AL, the
    mov al, [snd_gen]           ; answer to both
    popf
    SKIPF2                      ; CF = 0 over .refuse's popf/stc (kernel size
                                ; pass 16: -2 against clc and a jump)
.refuse:
    popf
    stc
.out:
    pop si
    pop bx
    ret

.off:                           ; --- tone off: release the channel ----------
    call snd_town_off
    jmp short .granted          ; same window close, same CF=0 answer, same
                                ; AL = the generation

; -----------------------------------------------------------------------------
; snd_town_off - silence the owning tone and free the channel (internal)
;
; in:  IF = 0 (the caller's grant/release window - this is part of it)
; out: nothing; owner inactive, expiry cleared, ch2 mode free if it was tone
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
snd_town_off:
    push ax
    push bx
    push dx
    push si
    xor ax, ax                  ; AX is banked: the zero every store below
    cmp [snd_town_act], al      ; is made of, and the off frequency
    je .clear
    xor dl, dl
    call snd_tone_out           ; whichever sink granted it, silences it
    xor ax, ax                  ; (a driver's sink need not keep AX)
    mov [snd_ch2mode], al
.clear:
    mov [snd_town_act], al
    mov [snd_town_exp], ax
    pop si
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; snd_rt_card - do tones go to the driver's hardware right now? (SPEC.md 34.8)
; out:      CF = 0 yes; CF = 1 no, the speaker has the tier
; clobbers: nothing (flags)
;
; One answer, so the router, osapi_snd_caps and the Control Panel's Sound page
; cannot disagree about where a tone is about to come out. SND_RT_CARD with no
; driver FALLS BACK to the speaker rather than going silent - the page refuses
; that selection and says why, but a setting kept on a disk that later moves
; to a machine with no card must not take the beep away with it.
; -----------------------------------------------------------------------------
snd_rt_card:
%ifdef OS88_SNDCARD
    cmp byte [snd_route], SND_RT_SPK
    je .no
    cmp word [drv_svc+DSV_TONE], 1  ; CF = 1 exactly when no driver has a
    ret                             ; tone verb - and CF = 0 is the card
.no:
%endif
    stc                         ; SPEC.md 34.0: always the speaker, and the
    ret                         ; Control Panel's page reads the same answer

; -----------------------------------------------------------------------------
; snd_beep - the kernel UI beep (SPEC.md 34.3): menu error, refused clicks
;
; in:       nothing
; out:      nothing (a refusal by a higher-priority owner is fine - the alert
;           that outranks a beep is already sounding)
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
snd_beep:
    push ax
    push cx
    push dx
    mov ax, 880                 ; 3 ticks of 880 Hz at kernel priority
    mov cx, 3
    mov dx, 0FF00h | SND_PRI_UI ; DH = 0xFF (kernel), DL = priority
    call snd_tone_req           ; no snd_live test here: snd_tone_req opens
                                ; its own pushf/cli window and refuses on
                                ; exactly that byte, and a refusal is already
                                ; this routine's normal answer
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; snd_tick - per-tick sound duties (SPEC.md 8.2/34, Phase 1: tone expiry)
;
; Called from sch_isr immediately after sch_account - a leaf, never part of
; the sch_isr -> sch_switch fall-through. Entered at IF=0 with DS=KERNEL_SEG
; and a complete saved frame, so AX/CX/DX/BP are free - sch_isr's one call
; site reads none of them after it and its resume restores the frame. First instruction is the
; snd_live gate (SPEC.md 34.7, binding): until snd_init publishes, every
; .bss byte below is garbage and this routine reads none of it.
;
; Duty: count a duration-limited tone down and, at zero, silence it on the
; sink it is sounding on. A tick can never silence a tone granted after the
; one whose expiry it is retiring, because a grant writes the owner record
; and the expiry in ONE IF=0 window (SPEC.md 34.3) - so the expiry counting
; down is always the current owner's. That is also why there is no
; generation compare here any more: the two bytes it compared were written
; together, in that window, from the same register, and so were equal on
; every tick that ever read them (kernel size pass 10).
; -----------------------------------------------------------------------------
snd_tick:
    cmp byte [snd_live], 0      ; the boot gate - nothing else is readable
    je .done
%ifdef OS88_SNDCARD
    cmp word [drv_svc+DSV_TICK], 0
    je .tone                    ; a loaded driver may want the tick too; it
    mov bp, [drv_svc+DSV_TICK]  ; runs here, inside IRQ0, at IF=0 - and
    call drv_svc_call           ; banks nothing: AX and BP are sch_isr's
.tone:                          ; scratch here like the rest (see above).
                                ; NOT `mov bp / or bp, bp / jz` (3 bytes
                                ; less): on the machine with no driver - the
                                ; common one - that is ~6 cycles a tick MORE
                                ; on an 8088 (the 2-byte `or` pays its fetch),
                                ; and this is inside IRQ0 (size pass 9)
%endif                          ; SPEC.md 34.0: no driver, so nothing else
                                ; wants the tick and the expiry test is the
                                ; whole of it. The one gate here that is on a
                                ; path INSIDE IRQ0, so it is cycles saved 18.2
                                ; times a second as well as four bytes
    cmp word [snd_town_exp], 0
    je .done
    dec word [snd_town_exp]
    jz snd_town_off             ; (a TAIL call since size pass 9: its ret is
                                ; ours) IF is already 0: the tick IS the window.
                                ; No push bx/si: snd_town_off banks both in
                                ; its own frame, on its one exit
.done:
    ret

; -----------------------------------------------------------------------------
; snd_release_inst - force-release every sound grant an instance holds
;
; in:       AL = instance slot
; out:      nothing
; clobbers: nothing (flags)
;
; Called from the SPEC.md 29.4 teardown (app_close_win's task-less path,
; which a worker's close also ends in since BR-4). Releases the tone channel and flags down a clip
; the instance owns - the whole of what a speaker-only layer can hold. The
; release ignores priority: the owner is gone.
; -----------------------------------------------------------------------------
snd_release_inst:
    pushf
    cli
    cmp byte [snd_live], 0
    je .done
%ifdef OS88_DRIVERS             ; (kern_small: no driver, so no grants)
    push ax                     ; a loaded driver's grants go first: its FM
    push bp                     ; channels and streams are stamped with the
    push dx                     ; same instance slot ours are (SPEC.md 34.3)
    mov bp, [drv_svc+DSV_RELINST]
    call drv_svc_call           ; ...which refuses a BP of 0 itself (CF = 1,
                                ; AX = 0), and this routine puts back AX and
                                ; the flags: no test of its own (kernel size
                                ; pass 10)
    pop dx
    pop bp
    pop ax
%endif
.spk:                           ; (no clip to flag down: a clip holds the
                                ; lock on its owner's own UI callback from
                                ; GRANT to RELEASE, so nothing can release
                                ; the instance while one plays - SPEC.md 34.4)
    cmp byte [snd_town_act], 0
    je .done
    cmp al, [snd_town_inst]
    jne .done
    call snd_town_off           ; banks BX and SI itself (one exit)
    inc byte [snd_gen]          ; a release updates the record (SPEC.md 34.3)
.done:
    popf
    ret

; snd_release_rec USED TO BE HERE, and its three SPEC.md 29.4 teardown sites
; now call instance.inc's inst_rel_rec instead: the sound release and the
; extended-memory one were always called as an adjacent PAIR, in that order,
; at all three, and each separately converted the same DI into the same slot.
; One caller-side helper does the conversion once and tail-jumps into
; xm_release_rec, reached by the same sweep for a reserved entry abort.
; The helper is in instance.inc because the record is instance.inc's and the
; pair is what SPEC.md 29.4 asks for, not something sound owns.

; -----------------------------------------------------------------------------
; snd_disp_set - stamp the instance a window callback is dispatched for
;
; in:  DI = instance record ptr, or 0 = none (kernel)
; out: nothing; [snd_inst] = the instance slot (0xFF for none) in the low
;      byte, the stamping task in the high byte
; clobbers: nothing (flags)
;
; Called at the same dispatch sites that bill I_CYC (SPEC.md 34.3): the site
; brackets the callback with `push word [snd_inst]` / call snd_disp_set /
; callback / `pop word [snd_inst]`, so nested dispatches (a click handler
; that triggers repaints) restore the outer stamp correctly. Sound grants
; made inside the callback are stamped with this slot, which is what lets
; snd_release_inst find them at teardown.
; -----------------------------------------------------------------------------
snd_disp_set:
    push ax
    mov al, 0xFF                ; the default first, so the common path loses
    or di, di                   ; a taken jump (15 clocks) for a mov (4)
    jz .store
    call inst_idx               ; AL = instance slot; CX comes back ours
.store:
    mov ah, [sch_cur]           ; ...and WHICH TASK stamped it, so that a
    mov [snd_inst], ax          ; worker pre-empting this callback mid-flight
    pop ax                      ; cannot inherit the stamp (SPEC.md 34.3)
    ret

; =============================================================================
; Boot and teardown (SPEC.md 34.7)
; =============================================================================

; -----------------------------------------------------------------------------
; snd_init - initialise the sound layer (kmain, after drv_init)
;
; in:       nothing
; out:      nothing
; clobbers: flags
;
; Saves the boot state of 61h bits 0-1, stores every .bss byte the layer
; reads (stored, not assumed from the load's zero) - it runs no probe: the
; card probes are SOUND.DRV's attach (SPEC.md 51) - and sets snd_live LAST:
; the publish that arms snd_tick and the public
; entry points (SPEC.md 34.7, the 29.2 publish-last idiom).

%ifndef KERN_SMALL
section .ovl                   ; kern_big: the WINDOW half (SPEC.md 2.5.3),
                                ; whose window has room to spare
%else
B3SECT                          ; ...and kern_small: `.boot3` (BOOT3-PLAN wave 1;
                                ; it was the BLOB half until then)
                                ; (SPEC.md 2.5.3.2, mouse_init's shape). The
                                ; deadline is the same either way - kmain runs
                                ; this long before drv_boot - so the choice is
                                ; only about WHOSE bytes. On that kernel
                                ; `.ovl` is read onto the FAT window and the
                                ; mount buffers, and SPEC.md 22.6.3 has just
                                ; taken the LISTING out of that region: the
                                ; 800 bytes it gave back are only 288 of heap
                                ; while the overlay still needs the rest, so
                                ; every body moved here turns one more of them
                                ; into heap. `B3SECT` is written LAST on
                                ; purpose: tools/os88ovlchk.py reads SOURCE
                                ; and cannot evaluate the %ifdef, so it files
                                ; this block by the arm below - which is the
                                ; build the check exists to protect
%endif
                                ; 61h bits and publishing snd_live happens
                                ; once. snd_unhook below is the shutdown
                                ; path and stays resident. Nothing here
                                ; calls out of the overlay at all
; -----------------------------------------------------------------------------
snd_init:
    push ax
    push cx

    in al, 0x61                 ; the boot state of the gate/data bits -
    and al, 0x03                ; snd_unhook restores exactly these
    mov [snd_61boot], al

    mov byte [snd_ch2mode], 0
    mov word [snd_inst], 0xFFFF ; no stamp, owned by no task: a word because
    mov byte [snd_gen], 0
    mov byte [snd_town_act], 0
    mov byte [snd_town_inst], 0xFF
    mov byte [snd_town_pri], 0
    mov word [snd_town_exp], 0

    mov byte [snd_pcm_busy], 0  ; the PWM clip's grant (SPEC.md 34.4)

    mov byte [snd_live], 1      ; publish-last (SPEC.md 34.7, binding)

    pop cx
    pop ax
    retf                        ; FAR, and the shim that used to own this
                                ; return is deleted (SPEC.md 2.6.1, 2.5.2):
                                ; kmain names this body directly through
                                ; SPLGATE1 and nothing near-calls it

; -----------------------------------------------------------------------------
; snd_unhook - quiesce the sound hardware for reboot (SPEC.md 34.7)
;
; in:       nothing
; out:      nothing
; clobbers: nothing (flags)
;
; Called by sched_unhook beside mouse_unhook: 61h bits 0-1 go back to their
; saved boot state (upper bits preserved), leaving ch2 quiescent. That is the
; whole of it - the speaker owns no vector, no IRQ and no DMA channel.

section .text
; -----------------------------------------------------------------------------
snd_unhook:
    push ax
    cmp byte [snd_live], 0      ; never initialised: nothing to restore
    je .out
    pushf
    cli
    in al, 0x61
    and al, 0xFC
    or al, [snd_61boot]
    out 0x61, al
    popf
.out:
    pop ax
    ret

; =============================================================================
; The API slot targets (SPEC.md 20.3) - caps, tone and the exclusive clip,
; FM and stream (live while SOUND.DRV is: drv_svc_call), and the bracket's
; speaker door OSAPI_FSX_SPK (SPEC.md 34.11). The tier is snd_route's.
; =============================================================================

; -----------------------------------------------------------------------------
; osapi_snd_caps - what can this machine's sound hardware do?
;
; out:      AX = capability bits (SND_CAP_*), plus whatever a loaded sound
;           driver adds; BL = where a tone goes right now, 0 the speaker /
;           1 the driver's sink (snd_rt_card, SPEC.md 34.8); DX bit 0 = the
;           speaker is present (always), bit 1 = a sound driver is loaded
; clobbers: nothing else (flags)
;
; Without OS88_SNDCARD (kern_small) the answer is a constant - SND_CAP_TONE,
; BL = 0, DX = 1 - because that build can drive nothing else, and plays no
; PWM clip (SPEC.md 34.4.1).
; -----------------------------------------------------------------------------
osapi_snd_caps:
%ifdef OS88_SNDCARD
    mov dx, [drv_svc+DSV_CAPS]  ; ONE read of the driver's word, for both
    mov ax, SND_CAP_TONE | SND_CAP_PCM_EXCL
    or ax, dx                   ; ...plus whatever a loaded driver adds
    call snd_rt_card            ; BL = where a tone would go RIGHT NOW: 0 the
    sbb bl, bl                  ; speaker (CF = 1: -1 + 1), 1 the driver's
    inc bl                      ; own sink (CF = 0) - the setting and the
                                ; hardware, folded (34.8). BH untouched, and
                                ; DX too (snd_rt_card reads two bytes)
    neg dx                      ; CF = 1: a sound driver is loaded
    sbb dx, dx                  ; 0 or 0FFFFh...
    and dx, 2                   ; ...bit 1 = a driver (CF = 0 out, as the
    inc dx                      ; compare left it); bit 0 = the speaker,
                                ; always present (kernel size pass 18: the
                                ; second read, its compare and the jump, -2)
%else
    mov ax, SND_CAP_TONE        ; ...and no PCM_EXCL here: kern_small plays no
    xor bl, bl                  ; clip (SPEC.md 34.4.1). SPEC.md 34.0: the
    mov dx, 1                   ; speaker, and only ever the speaker. The SHAPE
%endif                          ; a package reads is the same - it just cannot
    ret                         ; vary

; -----------------------------------------------------------------------------
; osapi_snd_fm - the public FM request (slot 0x00C5, SPEC.md 20.3/34.2)
;
; in:       AL = verb, and the verb's own registers. Verb 2's patch pointer
;           has ALREADY been staged into the kernel by the slot's X stub, so
;           what reaches the driver is ES:SI in kernel memory.
; out:      CF = 1 no FM sink, or the driver refused
; clobbers: nothing else (flags)
;
; The requesting instance is stamped here, not in the driver: snd_req_inst
; reads [snd_inst] and the running task's T_INST, both of which are kernel
; state, and a driver that had to ask for them would need an API slot of its
; own to do it. DH is the grant-stamping rule (SPEC.md 34.3) crossing the
; segment boundary as an argument.
; -----------------------------------------------------------------------------
%ifndef OS88_SNDCARD
; SPEC.md 34.0: FM is an OPL2 and an OPL2 is a driver, so on this build there
; is nothing behind either slot. THE SLOTS STAY - a slot's OFFSET is the ABI
; (SPEC.md 20.4), so a gated feature refuses rather than moving the table
; under every package built against it - and each refuses in ITS OWN
; vocabulary, which is what the two live bodies below were careful about: CF
; alone for FM, and AX = 4 "no streaming sink" for a stream verb, because
; AX = 0 is how every stream verb says OK and a phantom grant is what handed
; Recorder a buffer that did not exist.
osapi_snd_fm_x:
osapi_snd_fm:                   ; ALSO xm_free's and osapi_vol_stat's kern_small
    stc                         ; body (xmem.inc, kernel.asm): three cells,
    ret                         ; one `stc` / `ret`

osapi_snd_stream:
    mov ax, 4
    stc
    ret

; ...and the interlock the exclusive-clip tier asks before it takes the
; speaker (SPEC.md 34.9): with no streaming sink there is never one to
; collide with, so the answer is a constant "not busy". kern_big's clip is
; its only asker, so a kern_small, which plays no clip, carries none (kernel
; size pass 20, -2)
%ifdef KERN_BIG
snd_str_busy:
    clc
    ret
%endif
%else
osapi_snd_fm_x:
    cmp al, 2
    jne osapi_snd_fm            ; every verb but patch-load carries no pointer
    push si                     ; verb 2: stage the caller's 11 bytes into
    push di                     ; the kernel, the dsk_get_dir idiom - the
    push cx                     ; driver runs with DS = its own segment and
    mov di, snd_patch           ; cannot reach the caller's
    mov cx, SND_PATCH_N
.stage:
    mov ah, [es:si]
    mov [di], ah
    inc si
    inc di
    loop .stage
    pop cx                      ; CL = THE CHANNEL AGAIN, before the driver
    pop di                      ; sees it (SPEC.md 34.2.2): the `loop` leaves
    mov si, snd_patch           ; CX = 0, and every patch-load on every
    call osapi_snd_fm           ; channel used to land on channel 0
    pop si
    ret

osapi_snd_fm:
    push bp
    push dx
    push es
    push ds
    pop es                      ; the driver reads a staged patch through ES
    call snd_req_inst           ; DH = the requester
    mov bp, [drv_svc+DSV_FM]
    call drv_svc_call
    pop es
    pop dx
    pop bp
    ret

%endif                          ; OS88_SNDCARD - the FM slot's live body ends

; -----------------------------------------------------------------------------
; osapi_snd_stream - the public stream request (slot 0x00CC, SPEC.md 34.5)
; in:       AL = verb, and the verb's own registers
; out:      AX = the verb's answer; DX = bytes consumed ON VERB 3 ONLY;
;           CF = 1 no streaming sink, or the driver refused
; clobbers: nothing else (flags)
;
; DX IS BOTH AN INPUT AND AN OUTPUT OF THIS SLOT, on different verbs, and the
; stub has to know which. On the two OPEN verbs it is the RATE coming in, and
; `snd_req_inst` writes DH - the top half of a 4,000..44,100 Hz rate - so the
; kernel banks it into BX before stamping. On verb 3 it is the CONSUMED COUNT
; going out, and banking it means restoring it, which threw the answer away:
; every poller got its own stale DX back, read it as "consumed < total", and
; sat on a finished stream forever saying PLAYING. Recorder is what found it
; (sbtest showed the same garbage in its c: field and it read as plausible).
;
; So verb 3 takes a path that never pushes DX at all, rather than a test
; after the call - a `cmp` there would eat the CF the call just answered
; with, and the verb is known before the call anyway.
; -----------------------------------------------------------------------------
%ifdef OS88_SNDCARD
osapi_snd_stream:
    cmp word [drv_svc+DSV_STREAM], 0
    jne .have
    mov ax, 4                   ; NO STREAMING SINK, said in the stream verbs'
    stc                         ; own vocabulary. drv_svc_call's generic
    ret                         ; refusal answers AX = 0 - which is a fine
                                ; "nothing happened" for the FM and tone
                                ; slots, whose contract is CF alone, and is
                                ; exactly WRONG here, because AX = 0 is how
                                ; every stream verb says OK. A driverless
                                ; machine handed Recorder a phantom grant
                                ; that way: verb 7 reported success, SI was
                                ; never written, and the app staged a demo
                                ; into a buffer that did not exist.
.have:
%ifdef KERN_MEGA
    test al, ~4 & 0xFF          ; kern_mega: an EXTERNAL ring (verb 0 or 4)
    jnz .ringok                 ; in a POOL block - an OS88_HIGHMEM claim -
    test ah, 2                  ; is above 1MB and refused there unless it
    jz .ringok                  ; is a DMA door's pinned block (KERN-MEGA-
    cmp byte [mega_on], 0       ; PLAN 14.160): a plain one may move under
    je .ringok                  ; the chip (SND_OPENF_EXT = 2). ASKED
    call MEGA_SEL_CODE:snd_ringhif ; OF THE DESCRIPTOR'S BASE (snd_ringhif,
    jnc .ringok                 ; below). In real mode DI is a paragraph and
    ret                         ; nothing is asked. CF = 1, AX = 2: refused
.ringok:
%endif
    push bx
    push bp
    mov bx, es                  ; BX = the CALLER'S SEGMENT, which verbs 5 and
                                ; 6 copy to and from: the X stub put the
                                ; caller's DS in ES, and ES is KERNEL_SEG by
                                ; the time the driver runs (drv_call), so BX
                                ; is the only way it can reach them
    cmp al, 3
    je .status
    cmp al, 9                   ; verb 9 answers in DX as verb 3 does (SPEC.md
    je .status                  ; 34.5.1)
    push dx                     ; every other verb gets its DX back
    test al, ~4 & 0xFF          ; (ZF = 1 for verbs 0 and 4 alone)
    jnz .go
                                ; ...except on the two OPEN verbs, where BX is
    mov bx, dx                  ; unused and the RATE needs somewhere to be
                                ; (see above). The kernel is what stamps,
                                ; so the kernel is what banks DX
                                ; (SPEC.md 34.5).
.go:
    call .svc
    pop dx                      ; ...only the main path owes this one
.pops:
    pop bp
    pop bx
    ret
.status:                        ; verb 3: DX is the ANSWER, so nothing banks
    call .svc                   ; it and nothing puts it back
    jmp short .pops             ; jmp does not touch the CF just answered with
.svc:                           ; THE CALL ITSELF, once for both paths (size
    call snd_req_inst           ; pass 5): stamp, select, and tail into
    mov bp, [drv_svc+DSV_STREAM]    ; drv_svc_call, whose `ret` is ours - so
    jmp drv_svc_call            ; its CF comes back through the `call .svc`

%endif                          ; OS88_SNDCARD - the stream slot's live body

; -----------------------------------------------------------------------------
; osapi_snd_tone - the public tone request (slot 0x00B5, SPEC.md 20.3)
;
; in:       AX = frequency Hz (0 = off), CX = duration ticks (0 = until off),
;           DL = priority
; out:      CF = 1 refused (higher-priority owner), else CF = 0 and
;           AL = owner generation
; clobbers: nothing else (flags)
;
; The requesting instance is the one whose window callback is being
; dispatched ([snd_inst], stamped at the I_CYC billing sites, SPEC.md 34.3);
; outside a dispatch it falls back to the running task's T_INST, so a
; task-owned caller is stamped correctly too. 0xFF = kernel.
; -----------------------------------------------------------------------------
osapi_snd_tone:
    push dx
    call snd_req_inst           ; DH = the requesting instance (SPEC.md 34.3)
    call snd_tone_req
    pop dx
    ret

; -----------------------------------------------------------------------------
; snd_req_inst - who is asking? (SPEC.md 34.3, the grant-stamping rule)
;
; out:      DH = requesting instance slot: the dispatched callback's stamp
;           ([snd_inst], set at the I_CYC billing sites), else the running
;           task's T_INST. 0xFF = kernel.
; clobbers: nothing else (flags)
;
; The stamp is only the answer for a caller running INSIDE that callback, and
; the callback runs on one task. A worker that pre-empts it is a different
; task, and honouring the stamp there bills its tone to - and releases it at
; the teardown of - whichever app happened to be dispatching. So the stamp
; carries the task that wrote it and is spent only by that task; everyone
; else falls through to their own T_INST. Arkanoid's worker calls SND_TONE
; while UI callbacks run, which is what makes this reachable rather than
; theoretical.
;
; **The body is inst_caller's now** (instance.inc). Nothing about this
; contract changed - the reasoning above is still exactly why it is written
; the way it is - but the question stopped being the sound tier's alone when
; the file API needed the same answer to stand the volume in the calling
; app's own directory (SPEC.md 19.2.1). Two copies of "who is asking?" is
; the kind of pair that drifts silently, so there is one - and since size pass
; 5 it is not even a jump: `snd_req_inst` is a second LABEL on inst_caller's
; first instruction (instance.inc), so its callers reach the body directly.
; -----------------------------------------------------------------------------

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; osapi_snd_play - slot 0x00BD (SPEC.md 34.4): the PWM CLIP'S DOOR. The clip
; itself - the rate, the rescale table, the pacer, the click-abort - is
; apps/os88pcm.inc's, a library in the one package that plays clips, because
; the whole player here was ~630 resident bytes on both kernels (a 256-byte
; table among them) for a caller that ships on the live media alone. What
; stays is what must be the kernel's: channel 2's grant and its release, the
; scheduler lock, the fsx sub-tick parked across the clip, and the drain of
; an aborting click - all one raise of sch_lock, from GRANT to RELEASE.
;
; in:  AL = 0 GRANT. UI task only (a callback); CF = 1 AX = 1 busy (a clip,
;           or a PCM_BG stream, SPEC.md 34.9) / 3 disabled by the user / 4
;           nothing can sound. CF = 0: channel 2 is the PWM (mode 0,
;           lobyte, gate and speaker high) and the caller's, a lower tone
;           stolen; sch_lock is RAISED and the fsx sub-tick parked; BX = the
;           offset in KERNEL_SEG of the mouse button byte the click-abort
;           reads. AX spent
;      AL = 1 RELEASE, the clip played out; AL = 2 RELEASE after a click
;           abort, the event ring drained first - the aborting press and
;           everything queued while the desktop was frozen - so the skip
;           gesture fires nothing under the cursor. Channel 2 back to tone
;           idle, the sub-tick back, the lock dropped. AX spent
; out: as above; every other register preserved
; -----------------------------------------------------------------------------
osapi_snd_play:
    cmp al, 1
    jae .rel
    mov ax, 4                   ; THE CODE FIRST, then the test: AL is the
    cmp byte [snd_live], 0      ; answer of every refusal it reaches (4: not
    je .err                     ; initialised, nothing can sound; 3: the
    dec ax                      ; user said no, SPEC.md 34.4)
    cmp byte [snd_excl_ok], 0
    je .err
    push dx
    call snd_req_inst           ; DH = the requesting instance (SPEC.md 34.3)
    mov dl, 1                   ; the OTHER tier, asked BEFORE the grant
    call snd_str_busy           ; window opens (SPEC.md 34.9)
    jc .busyd
    pushf                       ; --- the grant window (SPEC.md 34.3) ------
    cli
    cmp byte [snd_pcm_busy], 0  ; one clip at a time, no queue
    jne .busyw
    cmp byte [snd_town_act], 0  ; the clip and the tone share channel 2
    je .own
    mov al, SND_PRI_PKG         ; clip priority: the package default;
    cmp dh, 0xFF                ; kernel callers steal at UI priority
    jne .pcmp
    mov al, SND_PRI_UI
.pcmp:
    cmp al, [snd_town_pri]      ; PWM start steals + silences a lower-
    jb .busyw                   ; priority tone; a higher one refuses the
    call snd_town_off           ; clip (SPEC.md 34.1/34.3)
.own:
    inc byte [snd_gen]          ; ch2 mode, generation and the silencing
    mov word [snd_ch2mode], 0x0102 ; above are one unit (SPEC.md 34.3): mode
                                ; 2 and busy 1, the pair as one word
    inc byte [sch_lock]         ; the clip owns the CPU (SPEC.md 34.4/7),
                                ; held to the RELEASE and across its drain
    mov al, [sch_fast]          ; an fsx sub-tick (SPEC.md 53.2.1) divides
    mov [snd_pcm_fast], al      ; ch0's period, and 65536 is the radix the
    call sch_fast_off           ; pacer's deadline wraps on - so it is parked
                                ; for the clip and handed back at the release
    call spk_pwm_on             ; ...and then ch2 as the PWM, under IF = 0
    popf                        ; --- granted ------------------------------
    pop dx
    mov bx, mouse_btn           ; the click-abort's byte (SPEC.md 34.4)
    clc
    ret
.busyw:
    popf
.busyd:
    pop dx
    mov al, 1                   ; busy
.err:                           ; AH IS ALREADY 0 on all three arms: `mov ax,
    stc                         ; 4` above wrote it, and nothing between
    ret                         ; writes AH - snd_req_inst is DH's, snd_str_busy
                                ; and snd_town_off bank AX, and the priority is
                                ; built in AL (kernel size pass 18: the
                                ; `xor ah, ah` here was 2 bytes)
.rel:
    jbe .idle                   ; AL = 1: played out
    push di                     ; AL = 2: the aborting click, and everything
    mov di, snd_evtmp           ; queued while the screen was frozen, before
    call evq_drain              ; the lock drops (SPEC.md 34.4, binding) -
    pop di                      ; OUR OWN buffer, for evq_drain's reason
.idle:
    call spk_pcm_idle           ; ports + ownership, one IF=0 window
    mov al, [snd_pcm_fast]      ; the sub-tick back: sch_fast_on refuses AL <
    call sch_fast_on            ; 2 as the no-op a parked 0 wants
    dec byte [sch_lock]
    ret
%else                           ; kern_small CANNOT PLAY A CLIP, and no
osapi_snd_play equ osapi_snd_stream ; shipped caller can reach it there: the one
                                ; package that plays clips is Recorder, which
                                ; ships on the live media alone - a kern_big
                                ; image - and whose clips come out of a sound
                                ; DRIVER's grant, which kern_small cannot load
                                ; (SPEC.md 34.4.1). So the door refuses as
                                ; `mov ax, 4 / stc / ret` - "nothing can
                                ; sound", the grant's own code 4 - which is
                                ; osapi_snd_stream's kern_small body to the
                                ; byte, and os88pcm_play hands that on
%endif

section .text

%ifdef KERN_BIG
; =============================================================================
; THE SPEAKER AT A SAMPLE RATE, IN A BRACKET (SPEC.md 34.11). The kernel's
; half is only what must be the kernel's: channel 0 re-rated to one IRQ0 a
; sample - legal inside the caller's own FSXF_RATE bracket and nowhere else,
; because there 34.1's objections (the scheduler's radix, the tick constants)
; are answered already by the rate's accumulator (53.2.2) - channel 2 set up
; as 34.4's PWM and owned, IRQ0 handed to the PACKAGE'S sample ISR, and all of
; it put back on every way out. What the ISR plays, from where, is the
; package's: apps/os88spk.inc is the ring player, a library the way
; os88ui.inc is, because the whole of it measured 554 resident bytes against
; the ~400 the owner set for a kernel call.
; =============================================================================
; The pulse's range - 74..255 PIT counts on an 8088, 48..255 on a 286 or
; better (34.11.8) - is the LIBRARY's to hold to (os88spk_init), and the
; door does not re-check it: packages are trusted (34.11.1).

; -----------------------------------------------------------------------------
; spk_off - the sample ISR released: IRQ0 back to sch_isr, channel 0 back at
; the bracket's own rate, channel 2 idle. The door's close (AL = 1 jumps
; here), and fsx_restore's on every way out of a bracket - which is why the
; teardown stays the kernel's while the set-up is the library's (34.11.1).
; out: nothing - harmless with nothing open, and nobody asks which it was
; clobbers AX, the flags
; -----------------------------------------------------------------------------
spk_off:
    cmp word [spk_seg], 1       ; CF = 1: segment 0, nothing open
    jb .out
    pushf
    cli
    push ds
    xor ax, ax
    mov [spk_seg], ax
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; protected mode: IRQ0 is IDT gate 20h, and
    je .rmv                     ; the IVT's cell is the BIOS's, for a
    call MEGA_SEL_CODE:spk_gate0kf ; reflection - so the GATE goes back to
    jmp short .vdone            ; sch_isr (the door wrote it, 34.11.1.1)
.rmv:
    MEGA_SEG0 ds                  ; segment 0 is the NULL selector
%else
    mov ds, ax                  ; IRQ0 back to sch_isr
%endif
    mov word [0x20], sch_isr
    mov [0x22], cs
%ifdef KERN_MEGA
.vdone:
%endif
    pop ds
    mov ax, [spk_rdsv]          ; ...and channel 0 to the bracket's rate
    mov [sch_rdiv], ax
    call sch_pit0
    popf
    jmp spk_pcm_idle            ; ch2's ports and its ownership, one window -
                                ; a TAIL, its `ret` ours (kernel size pass 21,
                                ; -1: the `ret` here and .err's are one)
.err:                           ; osapi_fsx_spk's refusals, AX = the code
    stc
.out:                           ; ...and nothing open: CF = 1 from the
    ret                         ; `cmp`, as it always answered

; -----------------------------------------------------------------------------
; osapi_fsx_spk - slot 0x020D (SPEC.md 34.11.1): a THIN door. The kernel does
; only what is the kernel's - the arbitration of channel 2, the divisor it
; banks and trims so [ticks] stays exact, and the open flag spk_off tears
; down by. The IRQ0 vector and channel 0's count are the CALLER'S to write,
; after this returns and before its IF = 0 window ends (apps/os88spk.inc).
; in:  IF = 0, held by the caller from before this call until IRQ0's vector
;      is its ISR and channel 0 counts N
;      AL = 0 OPEN: DX = N, the PIT counts a sample (the library's range,
;           34.11.8 - not checked here: packages are trusted), BX = the
;           ISR's segment (your CS), non-zero
;      AL = 1 CLOSE
; out: OPEN CF = 0: AX = K, the samples in one rate period, which is now K x
;      N PIT counts exactly. CF = 1: AX = 1 not in a rate bracket (53.2.2), 3
;      the speaker is taken. CLOSE: nothing, harmless with nothing open.
;      clobbers BX, DX; IF untouched
; -----------------------------------------------------------------------------
osapi_fsx_spk:
    cmp al, 1
    je spk_off
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; kern_mega in protected mode: IRQ0 is IDT
    je .rm                      ; gate 20h and the IVT's cell is the BIOS's,
    cmp al, 2                   ; so the caller cannot write its own vector.
    mov ax, 1                   ; AL = 2 asks the DOOR to (34.11.1.1); AL = 0
    jne spk_off.err             ; there is the real-mode contract, refused
    call .open                  ; as before so an older library falls back
    jc .pmo
    call MEGA_SEL_CODE:spk_gate0f ; IRQ0's gate: the caller's ISR, its CODE
.pmo:                           ; selector BX banked in [spk_seg] by .open,
    ret                         ; and CX:DX the chain (spk_gate0f, `.mega`)
.rm:
.open:
%endif
    mov ax, 1                   ; SPK_E_NOTRATE
    cmp byte [sch_fast], SCH_RATE ; a rate bracket's own divisor to trim
    jne spk_off.err
    mov al, 3                   ; SPK_E_BUSY
    cmp byte [snd_pcm_busy], 0  ; a clip (34.4) - or this door, which sets
    jne spk_off.err             ; the same byte for as long as it is open
    mov [spk_seg], bx           ; the open flag, and the ISR's CS
    call snd_town_off           ; a tone of the caller's own: channel 2 is
    mov word [snd_ch2mode], 0x0102 ; the ISR's now (mode 2, busy 1), and a
                                ; clip or a tone is refused while it is (34.1)
    call spk_pwm_on             ; ch2 as the PWM (34.4), gate and speaker on
    mov bx, dx                  ; BX = N
%ifdef KERN_MEGA
    mov [spk_n], dx             ; ...for a reflection to put back (mega_svc)
%endif
    mov ax, [sch_rdiv]          ; the bracket's own divisor, banked for the
    mov [spk_rdsv], ax          ; close...
    xor dx, dx
    div bx                      ; ...and AX = K, DX = the remainder: K x N is
    sub [sch_rdiv], dx          ; the divisor less DX, the period exactly -
    ret                         ; and CF = 0, the remainder never exceeding
                                ; the divisor it came from
%else                           ; kern_small has no FSXF_RATE (53.2.2), so
osapi_fsx_spk equ xm_copy       ; there is never a bracket of the caller's own
                                ; rate to play one in: AX = 1 (SPK_E_NOTRATE),
                                ; CF = 1, the rest preserved - which is
                                ; xmem.inc's kern_small xm_copy to the byte
                                ; (`mov ax, 1 / stc / ret`), so the cell names
                                ; that body rather than a second copy of it
%endif

; -----------------------------------------------------------------------------
; snd_str_busy - the two tiers that must never overlap (SPEC.md 34.9)
;
; in:  DL = 1 a PCM_EXCL clip is about to start, 0 it has finished
; out: CF = 1 a background stream is open, so the clip must be refused
; clobbers: nothing (flags)
;
; **The kernel is the only side that can see both.** An exclusive clip raises
; sch_lock for its whole duration, which would freeze a loaded driver's refill
; worker and force its stream through the underrun path; and a stream's block
; IRQ arriving mid-clip is a DMA transfer the clip's busy loop cannot pace
; around. But the clip's state is ours and the stream's is the DRIVER'S, so
; neither module can answer alone. Stream verb 8 is the question and the
; answer in one call: it takes our half and returns theirs.
;
; With no driver loaded there is no stream to collide with, and drv_svc_call
; says so by refusing - which is the same answer, arrived at for free.
; -----------------------------------------------------------------------------
%ifdef OS88_SNDCARD
snd_str_busy:
    push ax
    push bp
    mov al, 8
    mov bp, [drv_svc+DSV_STREAM]
    call drv_svc_call
    jnc .ask                    ; no driver, no stream: AX = 0, and say so
    xor ax, ax                  ; without leaning on drv_svc_call's refusal
.ask:                           ; also answering AX = 0
    neg ax                      ; CF = (AX != 0) on 8086 - which IS the two
    pop bp                      ; epilogues' answer. pop does not touch flags
    pop ax
    ret
%endif


section .text

%ifdef KERN_MEGA
section .mega                   ; protected mode only (KERN-MEGA-SEGMENTS-PLAN)
cpu 286                         ; (a 286 at least: `.mega` runs in protected
                                ; mode alone - kern_mega size pass 3)
; -----------------------------------------------------------------------------
; spk_gate0f / spk_gate0kf - FAR, protected mode: IRQ0's IDT gate (20h) to
; [spk_seg]:SI (the speaker door's open, osapi_fsx_spk), with CX:DX = the
; chain it hands back, the kernel's own IRQ0 (KERNEL_SEG:sch_isr - a code
; selector there) / back to that sch_isr (spk_off). spk_gate0kf keeps every
; register, spk_gate0f all but CX and DX (kern_mega size pass 1: the two
; writes were inline in .text; pass 2: and the open's tail with them)
; -----------------------------------------------------------------------------
spk_gate0kf:
    push ax
    push si
    mov ax, KERNEL_SEG
    mov si, sch_isr
    call spk_gate0
    pop si
    pop ax
    retf
spk_gate0f:
    push ax
    mov ax, [spk_seg]
    call spk_gate0
    pop ax
    mov cx, KERNEL_SEG
    mov dx, sch_isr
    retf
spk_gate0:
    push es
    push word MEGA_SEL_IDT
    pop es
    mov [es:MEGA_PIC_BASE*8], si
    mov [es:MEGA_PIC_BASE*8+2], ax
    pop es
    ret
; -----------------------------------------------------------------------------
; snd_ringhif - FAR, protected mode: is the external ring DI ABOVE 1MB and
; not a DMA door's pinned pool block? CF = 1 and AX = 2 (refused) when its
; descriptor's base is above 1MB and the pool block starting there is not
; MX_FDMA | MX_FPIN, else CF = 0 and every register kept. ASKED OF THE BASE,
; not of DI's TI bit: since KERN-MEGA-MEMORY-PLAN MC7.4 EVERY claim is an LDT
; selector, so the bit test refused the conventional DMA ring MIDIRack hands
; over. A plain pool claim may MOVE under the chip (the pool compacts), so it
; stays refused; a DMA door's (KERN-MEGA-PLAN 14.160) is born pinned and the
; pool is all below 16MB, so the 8237 reaches it through the base the driver
; reads (sbl_ring_phys, SEG_LIN) and nothing moves it while it plays. No
; descriptor leaves DX = 0 and the driver judges the ring (osapi_snd_stream,
; SND_OPENF_EXT = 2)
; -----------------------------------------------------------------------------
snd_ringhif:
    push dx
    push ax
    push si
    push es
    mov ax, di
    xor dx, dx
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = the base
    cmp dx, 0x10                ; below 1MB: the driver judges it
    jb .r                       ; (CF = 1 from the compare: cleared at .r)
    push word MEGA_SEL_MXT      ; (the tables' tail)
    pop es
    call mx_rel                 ; AX = its KB from the pool's base
    jc .no
    mov si, mx_tab_end - MX_BLKSZ ; (from the end: one live block starts
.l:                             ; there, so the order is free)
    cmp word [es:si+MX_KB], 0
    je .n
    cmp [es:si+MX_OFF], ax
    jne .n
    mov al, [es:si+MX_FL]
    and al, MX_FDMA | MX_FPIN
    cmp al, MX_FDMA | MX_FPIN
    je .ok                      ; (a DMA door's, pinned: taken - CF = 0 from
    jmp short .no               ; the compare, past .r's inversion: kern_mega
                                ; size pass 3)
.n:
    sub si, MX_BLKSZ
    jnz .l
.no:
    clc                         ; (refused: inverted at .r)
.r:
    cmc                         ; CF = 1 refused
.ok:
    pop es
    pop si
    pop ax
    pop dx
    jnc .o
    mov ax, 2
.o:
    retf
cpu 8086
section .text
%endif

; =============================================================================
; state (SPEC.md 34.7) - all stored by snd_init, unreadable until snd_live
; =============================================================================
section .bss

snd_61boot:    resb 1           ; boot state of 61h bits 0-1 (34.1)
snd_ch2mode:   resb 1           ; PIT ch2 owner mode: 0 free / 1 tone / 2 PWM
snd_pcm_busy:  resb 1           ; a PCM_EXCL clip is running (34.3) - or the
                                ; speaker door is open (34.11). DIRECTLY after
                                ; snd_ch2mode: a grant and a release write the
                                ; pair as ONE word (the %if below)
snd_gen:       resb 1           ; grant generation counter (34.3)
snd_town_act:  resb 1           ; tone owner record: 1 = channel owned
snd_town_pri:  resb 1           ;   owner priority
snd_town_inst: resb 1           ;   owning instance slot (0xFF = kernel) -
                                ;   DIRECTLY after the priority: a grant
                                ;   stores the pair from DX as one word
snd_town_exp:  resw 1           ;   remaining ticks, 0 = no self-expiry
snd_inst:      resw 1           ; low byte: instance slot being dispatched
                                ; (0xFF = none). HIGH byte: the task that
                                ; stamped it, so snd_req_inst can tell a
                                ; caller inside that callback from a worker
                                ; that pre-empted it. A word for both reasons:
                                ; the dispatch sites push/pop it whole

%ifdef KERN_BIG
snd_evtmp:     resb 8           ; the click-abort drain's scratch (evq_pop
                                ; copies each record into DS memory); it was
                                ; overlaid on the clip's 256-byte rescale
                                ; table, which is the library's now (34.4)
snd_pcm_fast:  resb 1           ; the fsx sub-tick parked across a clip
                                ; (SPEC.md 53.2.1), GRANT to RELEASE
%endif
%ifdef KERN_BIG
spk_seg:       resw 1           ; THE SAMPLE ISR's segment (34.11) - the
                                ; caller's, while IRQ0's vector is its ISR;
                                ; 0 none. Its offset is written to the
                                ; vector and read back by nothing, so it is
                                ; not kept
spk_rdsv:      resw 1           ;   the bracket's own divisor, back at close
%ifdef KERN_MEGA
spk_n:         resw 1           ; kern_mega: the sample's PIT count, so a
                                ; reflected BIOS call can run channel 0 at
                                ; the ROM's rate and put it back (mega_svc)
%endif
%endif
%if snd_town_inst - snd_town_pri != 1
  %error "snd_town_inst must follow snd_town_pri: snd_tone_req stores DL:DH as one word"
%endif
%if snd_pcm_busy - snd_ch2mode != 1
  %error "snd_pcm_busy must follow snd_ch2mode: the PWM grant and release store both bytes as one word"
%endif
%ifdef OS88_SNDCARD
snd_patch:     resb SND_PATCH_N ; a package's SND_PATCH_N-byte FM patch, staged
                                ; into the kernel so the driver can read it
                                ; (34.2). The guard above ties the reservation
                                ; to the staging loop's own count
%endif

section .text
