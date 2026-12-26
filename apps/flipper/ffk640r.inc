; =============================================================================
; os8088 - apps/flipper/ffk640r.inc - 640K's RULES: ksim.py's krules, relight,
; earn, fit, program and turbo_off, ported line for line (FLIPPER-SPEC 74).
; Part of the table's own code (ffk640.asm); ffp_step calls ffp_rules once a
; step, after the ball.
;
; The step's events are the list ([ffs_ev]), and what the rules raise joins
; its end and is read in its turn, as the model's is. The points of a step
; add up in [ffp_add] (32 bits) and are multiplied once.
; =============================================================================

; points: DX:AX + [ffp_add]. FFK_ADD n for a constant that fits a word
%macro FFK_ADD 1
    add word [ffp_add], %1
    adc word [ffp_add + 2], 0
%endmacro

; -----------------------------------------------------------------------------
; ffk_relight - the lit slot: the cheapest card that can be bought now, and of
; two at one price the first of LIT_ORDER. Asked only when the parts or the
; cards change. Clobbers AX, BX, CX, SI
; -----------------------------------------------------------------------------
ffk_relight:
    mov word [ffs_lit], FFK_NOLIT
    mov cx, [ffs_parts]
    inc cx                      ; CX = best: a price it cannot pay
    xor si, si
.i:
    mov bl, [ffk_order + si]
    xor bh, bh
    shl bx, 1
    mov ax, [ffs_cards + bx]
    cmp ax, 3
    jae .n
    inc ax
    cmp ax, cx
    jae .n
    mov cx, ax
    shr bx, 1
    mov [ffs_lit], bx
.n:
    inc si
    cmp si, 5
    jb .i
    ret
ffk_order:  db FFKD_VIDEO, FFKD_SOUND, FFKD_DISK, FFKD_TURBO, FFKD_MEMORY

; ffk_earn - AX parts earned below; past nine they are lost. Clobbers AX, BX,
; CX, SI
ffk_earn:
    mov bx, [ffs_parts]
    cmp bx, FFK_PARTSMAX
    jae .r
    add bx, ax
    cmp bx, FFK_PARTSMAX
    jbe .s
    mov bx, FFK_PARTSMAX
.s:
    mov [ffs_parts], bx
    mov al, bl
    FP_EMIT FFEV_PART, al
    jmp short ffk_relight
.r:
    ret

; -----------------------------------------------------------------------------
; ffk_fit - slot CL used, from the bus (CH = 0) or shot up through (1): its next
; card, if there are the parts. -> AX = the points. Clobbers BX, CX, DX, SI
; -----------------------------------------------------------------------------
ffk_fit:
    mov bl, cl
    xor bh, bh
    shl bx, 1
    mov dx, [ffs_cards + bx]    ; DX = c
    cmp dx, 3
    jne .buy
    mov al, cl
    FP_EMIT FFEV_CARDFULL, al
    mov ax, 1000
    jmp short .below
.buy:
    cmp [ffs_parts], dx
    ja .has
    mov al, dl                  ; how many are missing, in bits 4 to 7
    inc al
    sub al, [ffs_parts]
    shl al, 1
    shl al, 1
    shl al, 1
    shl al, 1
    or al, cl
    FP_EMIT FFEV_NEEDPARTS, al
    mov ax, 500
    jmp short .recalc
.has:
    mov ax, 1000
    push dx
    mov dl, cl
    xor dh, dh
    cmp dx, [ffs_lit]
    pop dx
    jne .p
    mov ax, 5000
.p:
    push ax
    push cx
    inc dx
    sub [ffs_parts], dx
    mov [ffs_cards + bx], dx
    mov al, cl
    FP_EMIT FFEV_CARD, al
    cmp cl, FFKD_DISK
    jne .nd
    mov word [ffs_gate], 1      ; the drive opens, and is lit
    mov word [ffp_sg1], 0
    mov word [ffs_dlit], 1
.nd:
    call ffk_relight
    pop cx
    pop ax
.below:
    or ch, ch
    jz .recalc
    shl ax, 1
.recalc:
    cmp word [ffs_mode], FFKP_RECALC ; (RECALC lights all five)
    jne .r
    mov ax, 5000
    or ch, ch
    jz .r
    shl ax, 1
.r:
    ret

; ffk_program - AX = the program to run. Clobbers AX
ffk_program:
    push bx
    mov bx, ax
    mov [ffs_mode], ax
    xor ax, ax
    mov [ffs_debug_n], ax
    mov [ffs_recalc], ax
    mov [ffs_pc_best], ax
    mov ax, [ffq + FFQ_MODE_T]
    cmp bl, FFKP_BOOTED
    jne .n
    mov ax, [ffq + FFQ_BOOT_T]
    mov [ffs_mode_t], ax
    pop bx
    FP_EMIT FFEV_BOOT
    ret
.n:
    mov [ffs_mode_t], ax
    lea ax, [bx + 1]
    cmp bl, 5
    jb .m
    mov ax, 1
.m:
    mov [ffs_next_mode], ax
    cmp bl, FFKP_MEMTEST
    jne .e
    mov word [ffs_drop_t], 1    ; (the ball is in the drive: clear of the bank)
.e:
    mov al, bl
    pop bx
    FP_EMIT FFEV_PROGRAM, al
    ret

; ffk_turbo_off. Clobbers AX
ffk_turbo_off:
    mov word [ffs_turbo], 0
    mov word [ffq + FFQ_STEPS], FFK_STEPS
    FP_EMIT FFEV_TURBOOFF
    ret

; ffk_score - DX:AX points more, and the score stops at 9,999,999. Clobbers AX, DX
ffk_score:
    add ax, [ffs_score]
    adc dx, [ffs_score + 2]
    cmp dx, 9999999 >> 16
    jb .sc
    ja .top
    cmp ax, 9999999 & 0FFFFh
    jbe .sc
.top:
    mov ax, 9999999 & 0FFFFh
    mov dx, 9999999 >> 16
.sc:
    mov [ffs_score], ax
    mov [ffs_score + 2], dx
    ret

; =============================================================================
; ffp_rules - krules(S, keys)
; =============================================================================
ffp_rules:
    cmp word [ffs_state], FFST_PLAY ; the play clocks run only while a ball is
    jne .held                   ; loose
    cmp word [ffs_mode_t], 0
    jne .mode
.m1:
    cmp word [ffs_save_t], 0
    je .m2
    dec word [ffs_save_t]
.m2:
    mov ax, [ffs_heat]          ; (0 with Turbo off and the bar empty)
    or ax, [ffs_turbo]
    jnz .heat
.held:
    cmp word [ffs_tilt_m], 0
    je .h1
    dec word [ffs_tilt_m]
.h1:
    test byte [ffs_keys], FFI_PLUNGE
    jnz .space
.h2:
    cmp word [ffs_nev], 0
    jne .evj
    ret
.evj:
    jmp .ev
.mode:
    dec word [ffs_mode_t]
    jnz .m1
    mov al, [ffs_mode]
    FP_EMIT FFEV_PROGEND, al
    mov cl, [ffs_mode]
    mov word [ffs_mode], 0
    cmp cl, FFKP_BOOTED
    jne .run
    mov word [ffs_progs], 0     ; the counts start over, the cards are kept
    mov word [ffs_next_mode], 1
    jmp short .m1
.run:
    dec cl                      ; run to its end: only then does it count
    mov ax, 1
    shl ax, cl
    or [ffs_progs], ax
    jmp short .m1
.heat:
    mov ax, [ffs_heat]
    cmp word [ffs_turbo], 0
    je .cool
    mov bx, [ffs_cards + 2 * FFKD_TURBO]
    shl bx, 1
    add ax, [ffq + FFQ_HEAT_UP + bx]
    cmp ax, [ffq + FFQ_HEAT_MAX]
    jae .trip
    mov [ffs_heat], ax
    jmp short .held
.trip:
    mov ax, [ffq + FFQ_HEAT_MAX]
    mov [ffs_heat], ax
    mov word [ffs_hot], 1
    FP_EMIT FFEV_HOT
    call ffk_turbo_off
    jmp .held
.cool:
    mov dx, [ffq + FFQ_HEAT_DN]
    cmp word [ffs_hot], 0       ; (tripped, it cools by the card, and slowly)
    je .cl
    mov bx, [ffs_cards + 2 * FFKD_TURBO]
    shl bx, 1
    mov dx, [ffq + FFQ_HOT_DN + bx]
.cl:
    sub ax, dx
    ja .c1
    xor ax, ax
    mov [ffs_hot], ax
.c1:
    mov [ffs_heat], ax
    jmp .held
.space:
    test byte [ffs_lastkeys], FFI_PLUNGE
    jnz .h2
    cmp word [ffs_cards + 2 * FFKD_TURBO], 0
    je .h2
    cmp word [ffs_tilted], 0
    jne .h2
    mov ax, [ffs_state]
    cmp al, FFST_PLAY
    je .sp1
    cmp al, FFST_BUS
    jne .h2
.sp1:
    cmp word [ffs_turbo], 0
    je .sp2
    call ffk_turbo_off
    jmp .h2
.sp2:
    cmp word [ffs_hot], 0
    jne .h2
    mov word [ffs_turbo], 1
    mov word [ffq + FFQ_STEPS], FFK_TURBO ; (five steps for four, from the next image)
    FP_EMIT FFEV_TURBOON
.ev:                            ; (a flipper's strike alone has no line in ffk_rt:
    cmp word [ffs_nev], 2       ; nothing is read, nothing is scored)
    jne .events
    cmp byte [ffs_ev + 1], FFEV_FLIP
    jne .events
    ret
.events:
    ; --- the step's events, and those they raise --------------------------------
    xor ax, ax
    mov [ffp_add], ax
    mov [ffp_add + 2], ax
    mov [ffk_touch], al
    cmp word [ffs_mode], FFKP_SAVER ; (a program that ends on this step still
    jne .sv                     ; pays for it)
    inc ax
.sv:
    mov [ffk_saver], al
    mov al, 1
    cmp word [ffs_mode], FFKP_BOOTED
    jne .ml
    mov al, 10
.ml:
    cmp word [ffs_turbo], 0
    je .ml1
    shl al, 1
.ml1:
    mov [ffk_mul], ax
    xor di, di                  ; DI = the event, 2 i
.e:
    mov ax, [ffs_ev + di]       ; AH = its code, AL = its argument
    inc di
    inc di
    mov bl, ah
    xor bh, bh
    cmp bl, FFEV_LAST
    ja .end
    shl bx, 1
    jmp [ffk_rt + bx]
.touch:
    mov byte [ffk_touch], 1
.end:
    cmp byte [ffk_saver], 0
    je .next
    cmp byte [ffk_touch], 0
    je .next
    FFK_ADD 1500
    mov byte [ffk_touch], 0
.next:
    cmp di, [ffs_nev]
    jb .e
    ; --- the points --------------------------------------------------------------
    cmp word [ffs_tilted], 0
    jne .r
    mov ax, [ffp_add]
    or ax, [ffp_add + 2]
    jz .r
    mov ax, [ffp_add + 2]       ; n = add x mul
    mul word [ffk_mul]
    mov cx, ax
    mov ax, [ffp_add]
    mul word [ffk_mul]
    add dx, cx
    cmp word [ffs_hot], 0       ; OVERHEATED: a quarter, until the bar is empty
    je .whole
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
.whole:
    jmp ffk_score
.r:
    ret

; --- the events: AL = the argument, DI kept -------------------------------------------
.chip:
    mov ax, 500
    cmp word [ffs_mode], FFKP_MEMTEST
    jne .ch1
    mov ax, 2000
.ch1:
    FFK_ADD ax
    mov byte [ffk_touch], 1
    inc word [ffs_found]
    cmp word [ffs_tilted], 0
    jne .cht
    inc word [ffs_kb]
    inc word [ffs_chipn]
    cmp word [ffs_chipn], 8
    jne .ch2
    mov word [ffs_chipn], 0
    mov word [ffs_dlit], 1
    FP_EMIT FFEV_BANK
    mov ax, 1
    call ffk_earn
.ch2:
    cmp word [ffp_sb1], 0       ; (no chip stands)
    jne .end1
    cmp word [ffs_drop_t], 0
    jne .end1
    FFK_ADD 64000
    mov ax, [ffq + FFQ_DROP_RESET]
    mov [ffs_drop_t], ax
    inc word [ffs_fulls]
    cmp word [ffs_fulls], 1
    jne .ch3
    mov word [ffs_xlit], 1
.ch3:
    mov ax, [ffq + FFQ_HOLD_MEMFULL]
    mov dx, FFKC_MEMFULL
    call ffp_freeze
    FP_EMIT FFEV_MEMFULL
.end1:
    jmp .end
.cht:                           ; in a tilt it earns nothing; but the last to stand, and
    mov ax, [ffp_sb1]           ; the bank fills again: no other chip is left to ask it
    or ax, [ffs_drop_t]
    jnz .ch4
    mov ax, [ffq + FFQ_DROP_RESET]
    mov [ffs_drop_t], ax
.ch4:
    jmp .next
.cap:
    FFK_ADD 100
    jmp .touch
.sling:
    FFK_ADD 10
    jmp .touch
.panel:                         ; the inherited stand-up: which one is told
    or al, al                   ; apart here
    jz .shut
    FFK_ADD 50
    FP_EMIT FFEV_FAN
    jmp .touch
.shut:
    FFK_ADD 100
    FP_EMIT FFEV_DRIVESHUT
    jmp .touch
.slot:
    cmp word [ffs_tilted], 0
    je .sl0
    jmp .next
.sl0:
    mov cl, al
    and cl, 7
    mov ch, al
    shr ch, 1
    shr ch, 1
    shr ch, 1
    push cx
    push word [ffs_cards + 2 * FFKD_VIDEO]
    call ffk_fit
    FFK_ADD ax
    pop ax
    pop cx
    cmp ax, [ffs_cards + 2 * FFKD_VIDEO]
    je .sl2
    mov ax, [ffq + FFQ_HOLD_VIDEO]
    or ch, ch
    jz .sl1
    mov [ffs_bus_lock], ax      ; it is on its way up: the bus keeps it for the
    jmp short .sl2              ; clip
.sl1:
    mov dx, FFKC_VIDEO
    call ffp_freeze
.sl2:
    cmp word [ffs_mode], FFKP_RECALC
    jne .end1
    mov ax, 1
    shl ax, cl
    or ax, [ffs_recalc]
    mov [ffs_recalc], ax
    xor bx, bx                  ; how many different slots
    mov cx, 5
.bits:
    shr ax, 1
    adc bx, 0
    loop .bits
    cmp bx, 3
    jne .end1
    mov word [ffs_recalc], 0
    FFK_ADD 30000
    FP_EMIT FFEV_RECALC
    jmp .end
.onbus:
    or al, al
    jz .end2
    FFK_ADD 1000
.end2:
    jmp .end
.offbus:
    cmp word [ffs_fresh], 0     ; the ball's own save runs from its first drop
    je .end2
    mov word [ffs_fresh], 0
    xor ax, ax
    cmp [ffs_saved], ax
    jne .ob
    mov ax, [ffq + FFQ_SAVE_T]
.ob:
    mov [ffs_save_t], ax
    jmp .end
.pc:
    xor ah, ah
    mov bx, ax
    shl bx, 1
    add bx, ffk_pcpts
    cmp word [ffs_mode], FFKP_BENCHMARK
    jne .pc1
    add bx, 10
.pc1:
    mov dx, [bx]
    FFK_ADD dx
    cmp ax, [ffs_pc_best]
    jle .pc2
    mov [ffs_pc_best], ax
.pc2:
    cmp al, 2
    jb .end2
    cmp word [ffs_tilted], 0
    jne .end2
    push ax
    cmp al, 4
    mov ax, 1
    jne .pc3
    inc ax
.pc3:
    call ffk_earn
    pop ax
    cmp al, 4
    jne .end2
    FP_EMIT FFEV_HALT
    cmp word [ffs_xlit], 0
    je .pc4
    mov word [ffs_xlit], 0
    inc word [ffs_extra]
    FP_EMIT FFEV_EXTRA
.pc4:
    cmp word [ffs_state], FFST_PLAY
    jne .end2
    mov ax, [ffq + FFQ_HOLD_HALT]
    mov dx, FFKC_HALT
    call ffp_freeze
    jmp .end
.speaker:
    mov ax, 300
    cmp word [ffs_cards + 2 * FFKD_SOUND], 2
    jb .spk1
    mov ax, 600
    je .spk1
    mov ax, 900
.spk1:
    FFK_ADD ax
    jmp .touch
.disk:
    mov ax, 3000
    cmp word [ffs_cards + 2 * FFKD_DISK], 2
    jb .dk1
    mov ax, 6000
.dk1:
    FFK_ADD ax
    mov ax, 1
    call ffk_earn
    cmp word [ffs_mode], 0
    jne .end3
    cmp word [ffs_dlit], 0
    jne .dk2
    cmp word [ffs_cards + 2 * FFKD_DISK], 3
    jne .end3
.dk2:
    mov word [ffs_dlit], 0
    mov ax, [ffs_next_mode]
    cmp word [ffs_progs], 31
    jne .dk3
    cmp word [ffs_cards + 2 * FFKD_VIDEO], 3
    jne .dk3
    mov ax, [ffq + FFQ_HOLD_BOOT]
    mov [ffs_timer], ax
    mov word [ffs_clip], FFKC_BOOT
    mov ax, FFKP_BOOTED
.dk3:
    call ffk_program
.end3:
    jmp .end
.bug:
    mov byte [ffk_touch], 1
    mov ax, 2500
    xor dx, dx
    cmp word [ffs_mode], FFKP_DEBUG
    jne .bg1
    inc word [ffs_debug_n]      ; 10,000, then 2,000 more each time
    mov ax, 2000
    mul word [ffs_debug_n]
    add ax, 8000
    adc dx, 0
.bg1:
    add [ffp_add], ax
    adc [ffp_add + 2], dx
    inc word [ffs_bugn]
    mov ax, [ffs_bugn]
    cmp ax, [ffq + FFQ_BUG_PART]
    jl .bg2
    cmp word [ffs_tilted], 0
    jne .bg2
    mov word [ffs_bugn], 0
    mov ax, 1
    call ffk_earn
.bg2:
    cmp word [ffs_kickback], 0
    jne .end3
    mov word [ffs_kickback], 1
    FP_EMIT FFEV_SWITCHLIT
    jmp .end
.lane:
    FFK_ADD 100
    jmp .end
.outlane:
    FFK_ADD 500
    jmp .end
.nudge:
    mov ax, [ffs_tilt_m]
    add ax, [ffq + FFQ_TILT_ADD]
    mov [ffs_tilt_m], ax
    cmp ax, [ffq + FFQ_TILT_MAX]
    jle .nd1
    cmp word [ffs_tilted], 0
    jne .end3
    mov word [ffs_tilted], 1
    cmp word [ffs_turbo], 0
    je .nd0
    call ffk_turbo_off
.nd0:
    FP_EMIT FFEV_TILT
    jmp .end
.nd1:
    cmp ax, [ffq + FFQ_TILT_ADD]
    jle .end3
    FP_EMIT FFEV_TILTWARN
    jmp .end
.drain:
    cmp word [ffs_turbo], 0
    je .dr0
    call ffk_turbo_off
.dr0:
    cmp word [ffs_tilted], 0
    jne .lost
    cmp word [ffs_mode], FFKP_BOOTED
    je .dr1                     ; (while os8088 runs a lost ball is served again)
    cmp word [ffs_save_t], 0
    je .lost
    mov word [ffs_save_t], 0
    mov word [ffs_saved], 1
.dr1:
    FP_EMIT FFEV_SAVED
    jmp .end
.lost:
    xor ax, ax                  ; the bonus: 100 a K found, times the MEMORY card
    xor dx, dx
    cmp word [ffs_tilted], 0
    jne .bn
    mov ax, 1600
    mul word [ffs_kb]
.bn:
    mov cx, [ffs_cards + 2 * FFKD_MEMORY]
    mov si, ax
    mov bx, dx
    jcxz .bn2
.bn1:
    add ax, si
    adc dx, bx
    loop .bn1
.bn2:
    mov [ffs_last_bonus], ax
    mov [ffs_last_bonus + 2], dx
    call ffk_score
    mov ax, [ffq + FFQ_BONUS_T]
    mov [ffs_timer], ax
    mov dx, ax
    sub ax, [ffq + FFQ_BONUS_MIN]
    cmp word [ffs_tilted], 0
    je .bh
    mov word [ffs_clip], FFKC_PARITY
    mov ax, dx
    sub ax, [ffq + FFQ_HOLD_PARITY]
.bh:
    mov [ffs_bonus_hold], ax
    xor ax, ax
    mov [ffs_kb], ax
    mov [ffs_saved], ax
    mov [ffs_tilted], ax
    mov [ffs_tilt_m], ax
    mov [ffs_mode], ax
    mov [ffs_mode_t], ax
    mov [ffs_heat], ax
    mov [ffs_hot], ax
    inc ax
    mov [ffs_fresh], ax
    mov [ffs_kickback], ax
    mov al, [ffs_ball]
    FP_EMIT FFEV_BALL_END, al
    cmp word [ffs_extra], 0
    je .bx
    dec word [ffs_extra]
    jmp short .bz
.bx:
    mov ax, [ffe_balls]
    cmp [ffs_ball], ax
    je .over
    inc word [ffs_ball]
    jmp short .bz
.over:
    mov word [ffs_state], FFST_OVER
    mov word [ffs_clip], FFKC_GAMEOVER
    FP_EMIT FFEV_OVER
.bz:
    xor ax, ax
    mov [ffp_add], ax
    mov [ffp_add + 2], ax
    mov [ffk_touch], al
    jmp .end

ffk_pcpts:  dw 100, 500, 2000, 8000, 20000      ; PC_PTS
            dw 1000, 2000, 5000, 10000, 25000   ; PC_BENCH
; what each event's code does, 0 to FFEV_LAST
ffk_rt:
    dw ffp_rules.end, ffp_rules.end, ffp_rules.cap, ffp_rules.sling     ; 0-3
    dw ffp_rules.panel, ffp_rules.chip                                  ; 4, 5
    times FFEV_INLANE - 6 dw ffp_rules.end
    dw ffp_rules.lane, ffp_rules.outlane, ffp_rules.end, ffp_rules.drain ; 15-18
    dw ffp_rules.end, ffp_rules.end, ffp_rules.next, ffp_rules.end      ; 19-22: FLIP
    dw ffp_rules.nudge                                                  ; 23
    times FFEV_ONBUS - 24 dw ffp_rules.end
    dw ffp_rules.onbus, ffp_rules.offbus, ffp_rules.slot                ; 40-42
    times FFEV_PCHIT - 43 dw ffp_rules.end
    dw ffp_rules.touch, ffp_rules.pc, ffp_rules.end, ffp_rules.speaker  ; 47-50
    dw ffp_rules.disk, ffp_rules.end, ffp_rules.end, ffp_rules.end      ; 51-54
    dw ffp_rules.bug, ffp_rules.end, ffp_rules.lane                     ; 55-57: SLIDE
    times FFEV_LAST + 1 - 58 dw ffp_rules.end
%if ($ - ffk_rt) != 2 * (FFEV_LAST + 1) || FFEV_BUMPER != 2 || FFEV_DROP != 5 || FFEV_INLANE != 15
 %error "ffk_rt is by the events' codes"
%endif
%if FFEV_FLIP != 21 || FFEV_NUDGE != 23 || FFEV_DRAIN != 18 || FFEV_PCHIT != 47 || FFEV_BUG != 55 || FFEV_SLIDE != 57
 %error "ffk_rt is by the events' codes"
%endif
