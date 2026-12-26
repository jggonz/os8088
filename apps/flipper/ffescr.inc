; =============================================================================
; os8088 - apps/flipper/ffescr.inc - ESCAPEMENT's RULES: esim.py's erules and what is
; under it - pts, nightfall, next_job, stroke, job, mouse, nearest_mouse, grab,
; clocks - ported line for line (FLIPPER-SPEC 113; esc/DESIGN.md section 3). ffp_step
; calls ffp_rules once a step, after the ball.
;
; The step's events are the list ([ffs_ev]), and what the rules raise joins its end and
; is read in its turn, as the model's is.
; =============================================================================
FFZ_SCOREMAX equ 9999999

; ffz_pts - AX points; ffz_pts2 - DX:AX. Double while a song plays. Clobbers AX, DX
ffz_pts:
    xor dx, dx
ffz_pts2:
    cmp word [ffs_song], 0
    je .one
    shl ax, 1
    rcl dx, 1
.one:
    add ax, [ffs_score]
    adc dx, [ffs_score + 2]
    cmp dx, FFZ_SCOREMAX >> 16
    jb .s
    ja .max
    cmp ax, FFZ_SCOREMAX & 0FFFFh
    jbe .s
.max:
    mov ax, FFZ_SCOREMAX & 0FFFFh
    mov dx, FFZ_SCOREMAX >> 16
.s:
    mov [ffs_score], ax
    mov [ffs_score + 2], dx
    ret

; ffp_nightfall - a night begins (or the same one again): seven o'clock, nothing done.
; Clobbers AX, BX, CX, DI, ES
ffp_nightfall:
    mov ax, [ffs_night]
    cmp ax, FFZ_NIGHTS
    jbe .n
    mov ax, FFZ_NIGHTS
.n:
    dec ax
    mov ah, FFZN_SIZE
    mul ah
    add ax, [ffe_l + FFL_KONST]
    add ax, FFQ_NIGHTS
    mov [ffz_night], ax         ; its numbers (ESim.row)
    mov bx, ax
    push ds
    pop es
    xor ax, ax
    mov di, ffs_did
    mov cx, 5
    rep stosw
    mov [ffs_done], ax
    mov [ffs_levs], ax
    mov [ffs_mid], ax
    mov [ffs_mid_t], ax
    mov [ffs_strokes], ax
    mov [ffs_ask], ax
    mov word [ffs_hour], 7
    cmp [ffs_dest], ax
    je .s
    mov ax, [bx + FFZN_SLIP]
.s:
    mov [ffs_slip_t], ax
    ret

; ffz_next - next_job: AX = a job -> AX = the next after it still to be done, round the
; five, itself last, and that can be gone on with now: not the music while a song plays or
; the box has a ball, not the mice while they are away. If none can, the last that is
; open; 5 for none. Clobbers BX, CX, DX, SI
ffz_next:
    mov si, [ffz_night]
    mov cx, 5
    mov dh, 5                   ; DH = the last that is open
.i:
    inc ax
    cmp al, 5
    jb .j
    xor ax, ax
.j:
    mov bx, ax
    shl bx, 1
    push dx
    mov dx, [ffs_did + bx]
    cmp dx, [bx + si + FFZN_NEED]
    pop dx
    jge .n
    mov dh, al
    cmp al, 2
    jb .r
    je .music
    cmp al, 3
    jne .r
    cmp word [ffs_drops], 0
    jne .r
    jmp short .n
.music:
    cmp word [ffs_song], 0
    jne .n
    cmp word [ffs_state], FFST_BOX
    jne .r
.n:
    loop .i
    mov al, dh
.r:
    ret

; ffz_pass - pass_over: AX = a job that is not done and cannot be gone on with from now: she
; asks for another, if that is the one. Clobbers AX, BX, CX, DX, SI
ffz_pass:
    cmp word [ffs_mid], 0
    jne .r
    cmp [ffs_ask], ax
    jne .r
    call ffz_next
    mov [ffs_ask], ax
.r:
    ret

; ffz_stroke - stroke(): at midnight, one of the twelve. Clobbers all but DS, BP
ffz_stroke:
    cmp word [ffs_stroke_t], 0
    jne ffz_job.r
    mov ax, [ffq + FFQ_STROKE_T]
    mov [ffs_stroke_t], ax
    inc word [ffs_strokes]
    mov ax, 5000
    call ffz_pts
    mov al, [ffs_strokes]
    FP_EMIT FFEV_STROKE, al
    cmp word [ffs_strokes], FFZ_STROKES
    jl ffz_job.r
    mov ax, 100000 & 0FFFFh
    mov dx, 100000 >> 16
    call ffz_pts2
    inc word [ffs_night]
    call ffp_nightfall
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_HOLD]
    mov [ffs_back], ax
    FP_EMIT FFEV_RUNS
    mov ax, [ffq + FFQ_HOLD_RUNS]
    mov cx, FFZC_RUNS
    jmp ffp_freeze

; ffz_job - job(i): AX = the job, one towards it; at midnight, a stroke. Clobbers all
; but DS, BP
FFZ_ASKED   equ 8               ; in JOB's argument, with the job: it was the one asked for
ffz_job:
    cmp word [ffs_mid], 0
    jne ffz_stroke
    mov bx, ax
    shl bx, 1
    mov si, [ffz_night]
    mov cx, [bx + si + FFZN_NEED]
    cmp [ffs_did + bx], cx
    jge .r
    inc word [ffs_did + bx]
    cmp [ffs_did + bx], cx
    jl .r
    push ax
    cmp [ffs_ask], ax           ; THE ONE SHE ASKS FOR PAYS DOUBLE (as it stands before
    mov ax, 10000               ; she asks for the next)
    jne .pay
    mov ax, 20000
.pay:
    call ffz_pts
    inc word [ffs_hour]
    inc word [ffs_done]
    cmp word [si + FFZN_BACKS], 1 ; an hour done is an hour handed back - every
    je .bk                      ; other one, later on
    test byte [ffs_done], 1
    jnz .nb
.bk:
    mov ax, [ffs_back]
    cmp ax, [si + FFZN_HOLD]
    jge .nb
    inc word [ffs_back]
.nb:
    pop ax
    push ax
    cmp [ffs_ask], ax
    jne .ev
    or al, FFZ_ASKED
.ev:
    FP_EMIT FFEV_JOB, al
    mov ax, [ffq + FFQ_BIRD_T]
    mov [ffs_bird_t], ax
    FP_EMIT FFEV_CUCKOO
    pop ax
    cmp word [ffs_done], 5
    jge .mid
    cmp [ffs_ask], ax
    jne .r
    mov ax, 4                   ; (the first there is)
    call ffz_next
    mov [ffs_ask], ax
.r:
    ret
.mid:
    mov word [ffs_mid], 1
    mov ax, [si + FFZN_MID]
    mov [ffs_mid_t], ax
    mov word [ffs_hour], 12
    cmp word [ffs_drops], 7     ; (at midnight the mice are out)
    je .out
    mov word [ffs_mice_t], 1
.out:
    FP_EMIT FFEV_MIDNIGHT
    mov ax, [ffq + FFQ_HOLD_MIDNIGHT]
    mov cx, FFZC_MIDNIGHT
    jmp ffp_freeze

; ffz_grab - grab(): the box takes the ball: the next song but for the flippers' say
ffz_grab:
    mov ax, [ffs_pick]
    inc ax
    cmp al, 3
    jb .p
    xor ax, ax
.p:
    mov [ffs_pick], ax
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_BOX
    mov ax, [ffq + FFQ_HOLD_BOX]
    mov [ffs_timer], ax
    mov word [ffs_clip], FFZC_LID
    FP_EMIT FFEV_GRAB
    push word [ffs_did + 2 * 2]
    mov ax, 2
    call ffz_job
    pop ax
    cmp [ffs_did + 2 * 2], ax
    jle .r                      ; (less: the twelfth stroke, and a new night)
    cmp word [ffs_mid], 0       ; (the night's fifth is midnight's to say)
    jne .r
    mov ax, [ffq + FFQ_HOLD_WAKE] ; IT COUNTED: held longer, for the display to say so
    add [ffs_timer], ax
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_NEED + 2 * 2]
    cmp [ffs_did + 2 * 2], ax
    jge .r
    mov ax, 2
    jmp ffz_pass
.r:
    ret

; ffz_line - AX = the ball's line, whole. Clobbers DX, CX
ffz_line:
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    mov dx, 54613
    mul dx
    mov ax, dx
    mov cl, 6
    shr ax, cl
    ret

; ffz_mdown - mouse AX (0..2) is caught: its bit, and the event. Clobbers AX
ffz_mdown:
    call ffz_dropdn
    FP_EMIT FFEV_DROP, al
    ret

; -----------------------------------------------------------------------------
; ffz_search - ball_search(): a loose ball that lies still with every flipper down has
; lodged. After a second and a half of it the table gives it a push
; -----------------------------------------------------------------------------
ffz_search:
    cmp word [ffs_state], FFST_PLAY
    jne .no
    mov ax, [ffs_vx]
    FP_ABS
    cmp ax, [ffq + FFQ_STILL_V]
    jg .no
    mov ax, [ffs_vy]
    FP_ABS
    cmp ax, [ffq + FFQ_STILL_V]
    jg .no
    xor bx, bx                  ; (ESim.fup: one is up, or has just come down)
    xor ax, ax
.f:
    or ax, [ffs_fp + bx]
    or ax, [ffs_fd + bx]
    inc bx
    inc bx
    cmp bl, 2 * FFT_NFL
    jb .f
    or ax, ax
    jnz .no
    inc word [ffs_still]
    mov ax, [ffs_still]
    cmp ax, [ffq + FFQ_STILL_T]
    jne .r
    mov ax, [ffq + FFQ_SHAKE_VX]
    test byte [ffs_phase + 1], 1
    jnz .x
    neg ax
.x:
    mov [ffs_vx], ax
    mov ax, [ffq + FFQ_SHAKE_VY]
    neg ax
    mov [ffs_vy], ax
.no:
    mov word [ffs_still], 0
.r:
    ret

; -----------------------------------------------------------------------------
; ffz_clocks - clocks(): the end of a tenth of a second of play. Those that only cool
; down say nothing
; -----------------------------------------------------------------------------
ffz_clocks:
    mov bx, ffs_cool            ; (save, hunt, stroke, hoot, board, bird: together)
    mov cx, 6
.c:
    cmp word [bx], 0
    je .n
    dec word [bx]
.n:
    inc bx
    inc bx
    loop .c
    cmp word [ffs_song_t], 0
    je .latch
    dec word [ffs_song_t]
    jnz .latch
    mov word [ffs_song], 0
    FP_EMIT FFEV_SONGEND
.latch:
    cmp word [ffs_latch_t], 0
    je .mice
    dec word [ffs_latch_t]
    jnz .mice
    mov word [ffs_gate], 1
    call ffz_rows
    FP_EMIT FFEV_UNLATCHED
.mice:
    cmp word [ffs_mice_t], 0
    je .slip
    dec word [ffs_mice_t]
    jnz .slip
    cmp word [ffs_state], FFST_PLAY ; they come back once the ball is clear of them
    jne .back
    mov ax, [ffs_x + 1]         ; (a loose ball is on the table: x under 320)
    shr ax, 1
    mov bx, [ffo + FFO_GATE + FFH_CX0]
    add ax, 2
    sub ax, bx
    jc .back
    mov bx, [ffo + FFO_GATE + FFH_CW]
    add bx, 4
    cmp ax, bx
    jae .back
    call ffz_line
    shr ax, 1
    add ax, 2
    sub ax, [ffo + FFO_GATE + FFH_CY0]
    jc .back
    mov bx, [ffo + FFO_GATE + FFH_CH]
    add bx, 4
    cmp ax, bx
    jae .back
    mov word [ffs_mice_t], 1
    jmp short .slip
.back:
    mov word [ffs_drops], 7
    call ffz_rows
    FP_EMIT FFEV_MICE
.slip:
    cmp word [ffs_slip_t], 0
    je .mid
    dec word [ffs_slip_t]
    jnz .mid
    cmp word [ffs_dest], 0
    je .mid
    mov word [ffs_dest], 0      ; the signal slips back to the music box
    FP_EMIT FFEV_SLIP
    cmp word [ffs_state], FFST_RAIL
    je .mid
    xor ax, ax
    call ffp_set_points
.mid:
    cmp word [ffs_mid_t], 0
    je .r
    dec word [ffs_mid_t]
    jnz .r
    FP_EMIT FFEV_MISSED
    call ffp_nightfall
    mov ax, [ffq + FFQ_HOLD_MISSED]
    mov cx, FFZC_MISSED
    jmp ffp_freeze
.r:
    ret

; =============================================================================
; ffp_rules - erules(): reads the step's events; writes the score, the story and a few
; commands. Clobbers everything but DS
; =============================================================================
ffp_rules:
..@ffp_t_rules0:
    mov ax, [ffs_state]
    cmp al, FFST_PLAY
    je .play
    cmp al, FFST_RAIL
    jne .nten
.play:
    dec word [ffs_tenth]
    jnz .nten
    mov ax, [ffq + FFQ_TENTH]
    mov [ffs_tenth], ax
    call ffz_search
    cmp word [ffs_tilted], 0
    jne .nten
    call ffz_clocks
.nten:
    cmp word [ffs_tilt_m], 0
    je .nt
    dec word [ffs_tilt_m]
.nt:
    xor bp, bp                  ; BP = the event, 2 x its place
.e:
    cmp bp, [ffs_nev]
    jae .r
    mov ax, [ds:bp + ffs_ev]
    inc bp
    inc bp
    mov bl, ah                  ; AL = its argument
    xor bh, bh
    xor ah, ah
    mov bl, [ffz_kind + bx]
    or bl, bl
    jz .e
    cmp bl, 2 * FFZK_TILTED     ; (a tilted table has no rule but the drain's)
    jb .do
    cmp word [ffs_tilted], 0
    jne .e
.do:
    push bp
    call [ffz_rule - 2 + bx]
    pop bp
    jmp short .e
.r:
..@ffp_t_rules1:
    ret

; the kinds an event is of, by its code: 2 x a place in ffz_rule, 0 for none
FFZK_DRAIN  equ 1
FFZK_TILTED equ 2               ; ...from here up, not while it is tilted
FFZK_TARGET equ 2
FFZK_MOUSE  equ 3
FFZK_P100   equ 4
FFZK_P50    equ 5
FFZK_P200   equ 6
FFZK_HEAD   equ 7
FFZK_RAIL   equ 8
FFZK_HUNT   equ 9
FFZK_TRAP   equ 10
FFZK_HOME   equ 11
FFZK_ROUND  equ 12
FFZK_UNDER  equ 13
FFZK_BIRD   equ 14
FFZK_NUDGE  equ 15
ffz_rule:
    dw ffz_e_drain, ffz_e_target, ffz_e_mouse, ffz_e_100, ffz_e_50, ffz_e_200, ffz_e_head, ffz_e_rail
    dw ffz_e_hunt, ffz_e_trap, ffz_e_home, ffz_e_round, ffz_e_under, ffz_e_bird, ffz_e_nudge
%macro FFZKIND 2                ; an event and its kind
 %if ffz_ev_ = FFEV_%1
  %assign ffz_kn_ 2 * FFZK_%2
 %endif
%endmacro
ffz_kind:
%assign ffz_ev_ 0
%rep FFEV_LAST + 1
 %assign ffz_kn_ 0
    FFZKIND DRAIN, DRAIN
    FFZKIND STANDUP, TARGET
    FFZKIND DROP, MOUSE
    FFZKIND BUMPER, P100
    FFZKIND BOB, P100
    FFZKIND WHEEL, P50
    FFZKIND SPIN, P200
    FFZKIND VANE, P200
    FFZKIND SLING, HEAD
    FFZKIND RAIL, RAIL
    FFZKIND HUNT, HUNT
    FFZKIND TRAP, TRAP
    FFZKIND HOME, HOME
    FFZKIND UP, ROUND
    FFZKIND ROUND, ROUND
    FFZKIND UNDER, UNDER
    FFZKIND BIRD, BIRD
    FFZKIND NUDGE, NUDGE
    db ffz_kn_
 %assign ffz_ev_ ffz_ev_ + 1
%endrep
    align 2, db 0

; --- a rule each: AX = the event's argument. They clobber all but DS --------------
ffz_e_drain:
    cmp word [ffs_tilted], 0
    jne .lost
    cmp word [ffs_save_t], 0
    je .back
    mov word [ffs_save_t], 0
    mov word [ffs_saved], 1
    FP_EMIT FFEV_SAVED
    ret
.back:
    cmp word [ffs_back], 0
    je .lost
    jmp ffp_turn_back
.lost:
    mov al, [ffs_ball]
    FP_EMIT FFEV_LOST, al
    xor ax, ax
    cmp [ffs_tilted], ax
    je .nt
    mov cx, [ffq + FFQ_HOLD_TILT]
    mov [ffs_timer], cx
    mov word [ffs_clip], FFZC_TILT
    cmp [ffs_drops], ax         ; (the last mouse went in the tilt, and no rule heard
    jne .nt                     ; it: they come back with the next ball)
    cmp [ffs_mice_t], ax
    jne .nt
    mov word [ffs_mice_t], 1
.nt:
    mov [ffs_tilted], ax
    mov [ffs_tilt_m], ax
    mov [ffs_saved], ax
    mov ax, [ffe_balls]         ; (the options': the model's game is of three)
    cmp [ffs_ball], ax
    jae .over
    inc word [ffs_ball]
    ret
.over:
    mov word [ffs_state], FFST_OVER
    mov word [ffs_clip], FFZC_GAMEOVER
    FP_EMIT FFEV_OVER
    ret

ffz_e_target:
    cmp al, 9
    je .box
    ja .far
    push ax
    mov ax, 500
    call ffz_pts
    pop ax
    cmp al, 6
    jae .lever
    FP_EMIT FFEV_KEY, al
    xor ax, ax
    jmp ffz_job
.lever:
    sub al, 6
    push ax
    FP_EMIT FFEV_LEVER, al
    pop ax
    mov [ffs_dest], ax
    or ax, ax
    jz .sl
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_SLIP]
.sl:
    mov [ffs_slip_t], ax
    mov ax, [ffs_dest]
    call ffp_set_points
    cmp word [ffs_mid], 0
    je .ls
    jmp ffz_stroke
.ls:
    mov bx, [ffs_dest]
    shl bx, 1
    mov ax, [ffz_bit + bx]
    test [ffs_levs], ax
    jnz .r
    or [ffs_levs], ax
    mov ax, 1
    jmp ffz_job
.box:
    cmp word [ffs_mid], 0
    je .b1
    jmp ffz_stroke
.b1:
    cmp word [ffs_song], 0
    jne .b2
    jmp ffz_grab
.b2:
    mov ax, 50
    jmp ffz_pts
.far:
    cmp al, 10
    jne .board
    mov ax, 500                 ; the clock struck: by the hour
    mul word [ffs_hour]
    call ffz_pts
    mov al, [ffs_hour]
    FP_EMIT FFEV_STRIKE, al
    mov ax, 4
    jmp ffz_job
.board:                         ; the board: the mouse nearest to the ball goes
    cmp word [ffs_board_t], 0
    jne .r
    call ffz_line
    mov si, ax
    mov cx, 9999                ; CX = the least way, DX = whose
    mov dx, -1
    xor bx, bx
.m:
    mov ax, [ffz_bit + bx]
    test [ffs_drops], ax
    jz .mn
    mov ax, [ffo + FFO_MICE + bx]
    sub ax, si
    jns .ma
    neg ax
.ma:
    cmp ax, cx
    jge .mn
    mov cx, ax
    mov dx, bx
.mn:
    inc bx
    inc bx
    cmp bl, 6
    jb .m
    mov ax, dx
    or ax, ax
    js .r
    shr ax, 1
    jmp ffz_mdown
.r:
    ret

ffz_e_mouse:                    ; mouse(k): it is down already
    mov ax, [ffq + FFQ_BOARD_T]
    mov [ffs_board_t], ax
    mov ax, 1000
    call ffz_pts
    mov ax, 3
    call ffz_job
    cmp word [ffs_drops], 0
    jne .r
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_NEED + 2 * 3]
    cmp [ffs_did + 2 * 3], ax
    jge .all
    mov ax, 3
    call ffz_pass
.all:
    mov ax, 5000
    call ffz_pts
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_LATCH]
    mov [ffs_latch_t], ax
    mov word [ffs_gate], 0
    call ffz_rows
    mov ax, 1                   ; (until midnight is over they come straight back)
    cmp word [ffs_mid], 0
    jne .soon
    mov ax, [ffq + FFQ_MICE_T]
.soon:
    mov [ffs_mice_t], ax
    FP_EMIT FFEV_LATCHED
.r:
    ret

ffz_e_100:
    mov ax, 100
    jmp ffz_pts
ffz_e_50:
    mov ax, 50
    jmp ffz_pts
ffz_e_200:
    mov ax, 200
    jmp ffz_pts

ffz_e_head:
    cmp word [ffs_hoot_t], 0
    jne .r
    mov ax, [ffq + FFQ_HOOT_T]
    mov [ffs_hoot_t], ax
    mov ax, 250
    call ffz_pts
    FP_EMIT FFEV_HOOT
    cmp word [ffs_mid], 0
    jne .r
    mov ax, [ffs_ask]           ; she thinks again
    call ffz_next
    mov [ffs_ask], ax
.r:
    ret

ffz_e_hunt:
    mov dx, 1000
    mul dx
    jmp short ffz_e_rail.p
ffz_e_rail:
    mov ax, 1000
.p:
    call ffz_pts
    cmp word [ffs_mid], 0
    je .r
    jmp ffz_stroke
.r:
    ret

ffz_e_trap:
    push ax
    mov ax, 1500
    call ffz_pts
    pop ax
    or ax, ax
    jnz .claw
    jmp ffz_grab
.claw:
    mov ax, [ffq + FFQ_HUNT_T]
    mov [ffs_hunt_t], ax
    ret

ffz_e_home:
    mov ax, 1000
    jmp ffz_pts

ffz_e_round:
    mov ax, 2000
    call ffz_pts
    mov ax, 4
    jmp ffz_job

ffz_e_under:
    mov ax, 2000
    call ffz_pts
    cmp word [ffs_mid], 0
    je .m
    call ffz_stroke
.m:
    mov bx, [ffs_drops]         ; and a mouse, the first there is
    or bx, bx
    jz .r
    xor ax, ax
    test bl, 1
    jnz .d
    inc ax
    test bl, 2
    jnz .d
    inc ax
.d:
    jmp ffz_mdown
.r:
    ret

ffz_e_bird:                     ; the cuckoo sets the ball save again
    mov ax, 10000
    call ffz_pts
    xor ax, ax
    mov [ffs_bird_t], ax
    mov [ffs_saved], ax
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_SAVE]
    add ax, [ffq + FFQ_SAVE_MORE]
    mov [ffs_save_t], ax
    ret

ffz_e_nudge:
    mov ax, [ffs_tilt_m]
    mov cx, [ffq + FFQ_TILT_ADD]
    add ax, cx
    mov [ffs_tilt_m], ax
    cmp ax, [ffq + FFQ_TILT_MAX]
    jg .tilt
    cmp ax, cx
    jle .r
    FP_EMIT FFEV_TILTWARN
.r:
    ret
.tilt:
    mov word [ffs_tilted], 1
    FP_EMIT FFEV_TILT
    ret
