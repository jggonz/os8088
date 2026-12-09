; =============================================================================
; apps/roboches/rcsound.inc - RobotChess's sound (SPEC.md 142.5, 142.6)
;
; Three routes, chosen at entry from OSAPI_SND_CAPS and what the heap holds:
;
;   SOUND BLASTER  the mixer is up (apps/os88sbmix.inc, SPEC.md 143.4): the
;                  voices and the sampled effects (rcsfx, the second lazy
;                  part) play through the DSP by DMA, SUMMED, and nothing
;                  freezes - a battle keeps animating while its robot talks.
;   ADLIB / FM     no mixer, or no room for the effects bank: the effects are
;                  FM instruments on one claimed OPL2 channel. The voices are
;                  the speaker's (or the mixer's, when only the effects bank
;                  was refused).
;   SPEAKER        the tones and the blocking speaker clips (SPEC.md 34.4),
;                  exactly as before.
;
; A cue (RC_CUE_*) is asked for from ANY task with rc_cue. A card's cue is
; parked as a bit in [rc_cue_req] and the window woken, because verb 0 and
; the FM verbs belong to the UI task; W_ONWAKE (rc_onwake) plays it. A
; speaker cue is a tone, which is worker-safe, and plays at once. The voices
; keep their own parked word, [rc_say_req] (SPEC.md 142.5).
; =============================================================================

RC_CUE_SELECT  equ 0                ; a robot is picked up
RC_CUE_WALK    equ 1                ; it sets off
RC_CUE_STEP    equ 2                ; a footfall (every other walk frame)
RC_CUE_ATTACK  equ 3                ; the attacker [rc_cue_atk] strikes
RC_CUE_HIT     equ 4                ; the blow lands
RC_CUE_SHATTER equ 5                ; the loser breaks apart
RC_CUE_CHECK   equ 6
RC_CUE_MATE    equ 7
RC_CUES        equ 8

; -----------------------------------------------------------------------------
; rc_snd_init - entry (UI task): pick the route, fetch what it needs
; preserves: every register
; -----------------------------------------------------------------------------
rc_snd_init:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov byte [rc_fmch], 0FFh
    call OSAPI_SND_CAPS
    mov [rc_caps], ax
    test ax, SND_CAP_FM
    jz .mixer
    mov byte [rc_fm], 1             ; FM verbs answer (a driver is loaded)
.mixer:
    mov ax, SPK_RATE                ; both banks are at the voices' rate
    call sbmix_init                 ; CF=1: no card stream, or no 8.5KB
    jc .vox
    mov byte [rc_sbm], 1
.vox:
    ; The voices, when something can say them: the speaker's clip player
    ; (not on kern_small, SPEC.md 34.4.1) or the mixer
    cmp byte [rc_sbm], 0
    jne .getvox
    test word [rc_caps], SND_CAP_PCM_EXCL
    jz .out
.getvox:
    mov al, RC_P_VOX
    call op_fetch                   ; CF=1: no room - a toast said so
    jc .sfx
    mov al, RC_P_VOX
    call op_seg
    mov [rc_vox_seg], ax
    mov al, RC_P_VOX
    call op_movable                 ; rc_parts_moved re-reads [rc_vox_seg]
.sfx:
    ; The effects bank: the mixer's only, and only from a heap that keeps
    ; room for the scene cache beside it (SPEC.md 142.1.2) - a machine short
    ; of memory plays FM effects or tones instead, and is not told
    cmp byte [rc_sbm], 0
    je .out
    call op_clbget
    jc .out
    mov al, RC_P_SFX
    call op_row
    call op_lazyp                   ; AX = paragraphs to fetch it
    jc .out
    add ax, RC_SFX_SPARE
    jc .out
    xchg ax, dx                     ; (not BX: MEMP_AVAIL answers there)
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P                ; AX = the largest run
    jc .out
    cmp ax, dx
    jb .out
    mov al, RC_P_SFX
    call op_fetch
    jc .out
    mov al, RC_P_SFX
    call op_seg
    mov [rc_sfx_seg], ax
    mov al, RC_P_SFX
    call op_movable
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
RC_SFX_SPARE equ 64 * 64            ; paragraphs left free beside it: the
                                    ; cache and its own 32KB spare

; rc_parts_moved - OP_ONMOVE: a bank's claim moved; ask for both again
rc_parts_moved:
    mov al, RC_P_VOX
    call op_seg
    mov [rc_vox_seg], ax
    mov al, RC_P_SFX
    call op_seg
    mov [rc_sfx_seg], ax
    ret

; rc_sb_lost - the card refused a clip for good (unloaded, its tier turned
; off): the mixer and the effects bank go, and the speaker route is back
rc_sb_lost:
    push ax
    call sbmix_free
    mov byte [rc_sbm], 0
    mov al, RC_P_SFX
    call op_drop
    mov word [rc_sfx_seg], 0
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_cue - AL = RC_CUE_* (for RC_CUE_ATTACK, AH = the attacker's piece byte).
; Any task. Silent when Sound is off. Preserves every register.
; -----------------------------------------------------------------------------
rc_cue:
    cmp byte [rc_sound], 0
    je .ret
    push ax
    push bx
    push cx
    cmp al, RC_CUE_ATTACK
    jne .route
    mov [rc_cue_atk], ah
.route:
    xor bh, bh
    mov bl, al
    cmp word [rc_sfx_seg], 0
    jne .post                       ; sampled: every cue has a clip
    cmp byte [rc_fm], 0
    je .tone
    shl bx, 1
    cmp word [rc_cue_fm + bx], 0
    je .tone                        ; no instrument for it: the tone
.post:
    mov cl, al
    mov ax, 1
    shl ax, cl
    or [rc_cue_req], ax             ; one instruction: no task can split it
    mov bx, [rc_win]
    call OSAPI_WM_WAKE
    jmp short .out
.tone:
    call rc_cue_tone
.out:
    pop cx
    pop bx
    pop ax
.ret:
    ret

; rc_cue_tone - AL = cue: its tone, the speaker route's (SPEC.md 142.5)
rc_cue_tone:
    push ax
    push bx
    push cx
    push dx
    xor bh, bh
    mov bl, al
    mov cl, [rc_cue_tks + bx]
    xor ch, ch
    shl bx, 1
    mov ax, [rc_cue_hz + bx]
    cmp bl, RC_CUE_ATTACK * 2
    jne .hz
    mov bl, [rc_cue_atk]
    and bx, TYPE_MASK
    shl bx, 1
    mov ax, [rc_sfx_atk + bx]
.hz:
    or ax, ax
    jz .out                         ; (a footfall has no tone)
    mov dl, 40h                     ; normal game priority
    call OSAPI_SND_TONE
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_onwake - W_ONWAKE (UI task, lock not held): the parked voice, the parked
; cues, and the mixer's stream closed once it has gone quiet
; -----------------------------------------------------------------------------
rc_onwake:
    push ax
    push cx
    xor ax, ax
    xchg ax, [rc_say_req]
    test ax, ax
    jz .cues
    dec ax
    call rc_say_now
.cues:
    xor ax, ax
    xchg ax, [rc_cue_req]
    mov cx, ax
    xor al, al
.cue:
    shr cx, 1
    jnc .next
    call rc_cue_play
.next:
    inc al
    or cx, cx
    jnz .cue
    xor al, al
    xchg al, [rc_sb_quiet]
    or al, al
    jz .out
    call sbmix_idle                 ; still quiet (nothing asked since)?
    jnc .out
    call sbmix_stop                 ; give the card back
.out:
    pop cx
    pop ax
    ret

; rc_cue_play - AL = cue, on the UI task: the clip, else the instrument, else
; the tone
rc_cue_play:
    cmp byte [rc_sound], 0
    je .ret
    push ax
    push bx
    push dx
    push si
    xor bh, bh
    mov bl, al
    cmp word [rc_sfx_seg], 0
    je .fm
    push ax
    shl bx, 1
    mov ax, [rc_cue_clip + bx]
    cmp bl, RC_CUE_ATTACK * 2
    jne .clip
    mov bl, [rc_cue_atk]
    mov si, rc_sfx_rowatk
    xchg ax, bx
    call rc_vox_type                ; AX = the attacker's clip
.clip:
    mov dx, [rc_sfx_seg]
    call sbmix_play
    pop bx                          ; BL = the cue again
    jnc .out
    cmp ax, 1
    je .fmb                         ; another program has the card
    cmp ax, SPK_ENOBANK
    je .fmb
    call rc_sb_lost
.fmb:
    mov al, bl
.fm:
    call rc_fm_cue
    jnc .out
    call rc_cue_tone
.out:
    pop si
    pop dx
    pop bx
    pop ax
.ret:
    ret

; -----------------------------------------------------------------------------
; rc_fm_cue - AL = cue: its FM instrument on our one channel (UI task).
; out CF=1 = no instrument, or no FM (then [rc_fm] = 0: tones from now on)
; -----------------------------------------------------------------------------
rc_fm_cue:
    cmp byte [rc_fm], 0
    je .none
    push ax
    push bx
    push cx
    push si
    xor bh, bh
    mov bl, al
    cmp bl, RC_CUE_ATTACK
    jne .patch
    mov bl, [rc_cue_atk]            ; an attack is its robot's instrument
    and bl, TYPE_MASK
    add bl, RC_CUES - 1             ; rows RC_CUES.. : pawn..king
.patch:
    shl bx, 1
    mov si, [rc_cue_fm + bx]
    or si, si
    jz .fail
    mov cl, [rc_fmch]
    cmp cl, 0FFh
    jne .load
    xor cl, cl                      ; first time: claim a free channel
.claim:                             ; (8 is the tone tier's, SPEC.md 34.8)
    mov al, 2
    call OSAPI_SND_FM
    jnc .got
    inc cl
    cmp cl, 8
    jb .claim
    jmp short .lost
.got:
    mov [rc_fmch], cl
    jmp short .on
.load:
    mov al, 1
    call OSAPI_SND_FM               ; the last effect off
    mov al, 2
    call OSAPI_SND_FM               ; this one's instrument
    jc .lost
.on:
    mov bx, [si + 11]               ; its note, Hz
    xor al, al
    call OSAPI_SND_FM
    jc .lost
    clc
    jmp short .out
.lost:
    mov byte [rc_fm], 0             ; the driver is gone or took it back
    mov byte [rc_fmch], 0FFh
.fail:
    stc
.out:
    pop si
    pop cx
    pop bx
    pop ax
    ret
.none:
    stc
    ret

; rc_snd_hush - Sound turned off (UI task): silence now, the card given back
rc_snd_hush:
    push ax
    push cx
    mov word [rc_cue_req], 0
    mov word [rc_say_req], 0
    call sbmix_stop
    cmp byte [rc_fmch], 0FFh
    je .out
    mov al, 3
    call OSAPI_SND_FM               ; every channel of ours off and released
    mov byte [rc_fmch], 0FFh
.out:
    pop cx
    pop ax
    ret

; rc_snd_poll - the worker, once a frame: when the mixer's stream has gone
; quiet, wake the UI task to close it (verb 2 is the UI task's)
rc_snd_poll:
    cmp byte [rc_sbm], 0
    je .out
    cmp byte [rc_sb_quiet], 0
    jne .out                        ; asked already
    call sbmix_idle
    jnc .out
    push bx
    mov byte [rc_sb_quiet], 1
    mov bx, [rc_win]
    call OSAPI_WM_WAKE
    pop bx
.out:
    ret

; -----------------------------------------------------------------------------
; VOICES (SPEC.md 142.5)
; -----------------------------------------------------------------------------

; rc_vox_type - AL = piece byte, SI = a per-type clip row -> AX = clip
rc_vox_type:
    push bx
    mov bl, al
    and bx, TYPE_MASK
    mov ax, 0FFFFh
    jz .out
    dec bx
    shl bx, 1
    mov ax, [si + bx]
.out:
    pop bx
    ret

; rc_say_now - say clip AX from the UI task (a callback or W_ONWAKE). On the
; mixer it returns at once; on the speaker it blocks for the clip, the
; desktop frozen (SPEC.md 34.4). Silent when Sound is off, there is no bank,
; or AX = 0FFFFh. Preserves every register.
rc_say_now:
    cmp ax, 0FFFFh
    je .ret
    cmp byte [rc_sound], 0
    je .ret
    push ax
    push bx
    push dx
    mov dx, [rc_vox_seg]
    cmp byte [rc_sbm], 0
    je .speaker
    push ax
    call sbmix_play
    pop bx
    jnc .out
    cmp ax, 1
    je .out                         ; another program has the card
    cmp ax, SPK_ENOBANK
    je .out
    call rc_sb_lost                 ; the card is gone: the speaker says it
    mov ax, bx
.speaker:
    test word [rc_caps], SND_CAP_PCM_EXCL
    jz .out
    mov bx, rc_pcm_tab
    call os88speak_say
.out:
    pop dx
    pop bx
    pop ax
.ret:
    ret

; rc_say_post - ask the UI task to say clip AX (the worker may not play one,
; SPEC.md 34.4): the clip is parked and the window woken. Preserves all.
rc_say_post:
    cmp ax, 0FFFFh
    je .ret
    cmp byte [rc_sound], 0
    je .ret
    cmp word [rc_vox_seg], 0
    je .ret
    push ax
    push bx
    inc ax
    mov [rc_say_req], ax
    mov bx, [rc_win]
    call OSAPI_WM_WAKE
    pop bx
    pop ax
.ret:
    ret

; Per-type clip rows (pawn, knight, bishop, rook, queen, king): rcvox.inc
rc_vox_select: SPK_ROW_SELECT
rc_vox_attack: SPK_ROW_ATTACK
rc_sfx_rowatk: SFX_ROW_ATTACK

; -----------------------------------------------------------------------------
; THE CUES' TABLES, in RC_CUE_* order
; -----------------------------------------------------------------------------
; The speaker's tones: Hz (0 = none) and ticks. An attack's Hz is its robot's
rc_cue_hz:  dw 880, 330, 0, 0, 220, 130, 740, 523
rc_cue_tks: db 1, 1, 0, 2, 2, 3, 3, 4
rc_sfx_atk: dw 440, 1200, 520, 1500, 140, 980, 110     ; by piece type 0..6

; The sampled clips (rcsfx.inc); an attack's comes from SFX_ROW_ATTACK
rc_cue_clip:
    dw SFX_BOARD_SELECT, SFX_BOARD_WALK, SFX_BOARD_STEP, 0
    dw SFX_BOARD_HIT, SFX_BOARD_SHATTER, SFX_BOARD_CHECK, SFX_BOARD_MATE

; The FM instruments: one per cue (0 = the tone instead), then one per robot
; for RC_CUE_ATTACK (rows RC_CUES - 1 + type, pawn = 1). The ATTACK row
; itself only says the cue has instruments. Every patch is percussive (20h
; bit 5 clear), so each sound decays by itself with the key still down.
rc_cue_fm:
    dw rc_fm_select, rc_fm_walk, rc_fm_step, rc_fm_pawn
    dw rc_fm_hit, rc_fm_shatter, 0, 0
    dw rc_fm_pawn, rc_fm_knight, rc_fm_bishop, rc_fm_rook, rc_fm_queen, rc_fm_king
%if ($ - rc_cue_fm) != (RC_CUES + 6) * 2
  %error "rc_cue_fm: one row per cue, then one per robot"
%endif

; 5 modulator registers (20h 40h 60h 80h E0h), 5 carrier, C0h; then the note.
; 20h's EG-type bit is clear (a struck sound), so a note is its attack and
; then its RELEASE: 80h's low nibble sets how long each one rings. Each rate
; halves the time to -96 dB (8: 0.3 s, 7: 0.6, 6: 1.2, 5: 2.5), and a sound
; is heard for about its first -30 dB, a third of that. Rate 15 is a click.
; The modulator releases one rate faster, so the tone darkens as it dies.
rc_fm_select:  db 04h,1Ch,0F5h,09h,0, 02h,00h,0F6h,08h,0, 06h
               dw 1047
rc_fm_walk:    db 01h,14h,086h,18h,0, 01h,04h,085h,17h,0, 0Eh
               dw 196
rc_fm_step:    db 00h,08h,0F7h,09h,0, 00h,00h,0F7h,08h,0, 0Eh
               dw 82
rc_fm_hit:     db 07h,08h,0F5h,08h,0, 03h,00h,0F5h,07h,0, 08h
               dw 523
rc_fm_shatter: db 0Fh,00h,0F2h,06h,0, 00h,00h,0F2h,05h,0, 0Eh
               dw 147
rc_fm_pawn:    db 01h,00h,0F3h,07h,0, 01h,00h,0F5h,06h,0, 08h    ; zap
               dw 880
rc_fm_knight:  db 03h,10h,0A4h,07h,0, 01h,00h,095h,06h,0, 0Ah    ; lance
               dw 392
rc_fm_bishop:  db 0Fh,00h,0F4h,07h,0, 01h,00h,0F4h,06h,0, 0Eh    ; lightning
               dw 1568
rc_fm_rook:    db 00h,00h,0F3h,06h,0, 00h,00h,0F3h,05h,0, 0Eh    ; cannon
               dw 55
rc_fm_queen:   db 47h,10h,0F2h,07h,0, 41h,00h,0F2h,06h,0, 0Ch    ; beam
               dw 988
rc_fm_king:    db 00h,04h,0F5h,06h,0, 01h,00h,0F4h,05h,0, 0Eh    ; crush
               dw 65

section .text
