; =============================================================================
; os8088 - apps/flipper/ffescv.inc - WHAT MOVES AND LIGHTS ON ESCAPEMENT beside the ball
; and the flippers (FLIPPER-SPEC 114): once an image, off the model's state and a clock
; of its steps, what each thing shows. The rules are the played table's
; (clockwork/tower/play.src.html pose(), lamps(), sceneId()), the small cards' poses
; esc/CARDS.md's. Included by ffescp.inc.
;
;   THE TIMERS   an event starts one (ffz_event); it is the steps left of what it lights
;   THE ROUNDS   what goes by the clock alone: a blink, her eyes, the mice's noses
;   [ffz_fr]     the frame of each thing the state shows: FFPL_FR's bytes, on every card
;   [ffz_lm]     the lamps, a bit each: FFPL_ON's bytes
; The VGA is told the two as they are (FFVP_LOOK); a CGA and a Hercules have a box for each
; (FFZP_*), told to the wheel when it is to show another picture (ffe_due).
; =============================================================================
; --- times, in hundredths of a second; [ffz_d] has them in steps ----------------------
%assign FFZD_N 0
%macro FFZD 2
FFZD_%1 equ FFZD_N
    dw %2
 %assign FFZD_N FFZD_N + 2
%endmacro
    align 2, db 0
ffz_dh:
    FFZD HIT, 34                ; the ball struck again lights it again
    FFZD CUP, 20
    FFZD KEY, 40
    FFZD LEAP, 45
    FFZD LEV, 70
    FFZD HOOT, 75
    FFZD WISH, 160
    FFZD WHIRL, 170
    FFZD SPIN, 75               ; (the spinner is on the drum's arbor: the drum's whole turn)
    FFZD 52, 52
    FFZD SPRING, 40
    FFZD WHEEL, 50
    FFZD 50, 50                 ; the rounds
    FFZD 60, 60
    FFZD 100, 100
    FFZD NOSE, 77
    FFZD EYES, 470
    FFZD YOU, 1100
    FFZD W12, 33                ; the watch's hand: 12 a second, 9
    FFZD W9, 44
    FFZD 5, 5
    FFZD RING, 105              ; the ring's nineteen pictures
    FFZD 13, 13                 ; ...and one of those that turn, in each look
    FFZD 9, 9
    FFZD 17, 17
    FFZD 6, 6
    FFZD 7, 7
    FFZD 8, 8
    FFZD 10, 10
    FFZD 12, 12
    FFZD 14, 14
    FFZD 15, 15
    FFZD 19, 19
    FFZD 20, 20
    FFZD 22, 22
    FFZD 25, 25
    FFZD 28, 28
    FFZD 30, 30
    FFZD 38, 38
    FFZD 42, 42
    FFZD 48, 48
    FFZD 56, 56
    FFZD 57, 57
    FFZD 62, 62
    FFZD 67, 67
ffz_d:      times FFZD_N / 2 dw 0

; --- the timers -----------------------------------------------------------------------
FFZT_CUP    equ 0               ; (three)
FFZT_KEY    equ 3               ; (six)
FFZT_MOUSE  equ 9               ; (three)
FFZT_LEV    equ 12
FFZT_HOOT   equ 13
FFZT_WISH   equ 14
FFZT_WHIRL  equ 15
FFZT_SPIN   equ 16
FFZT_SPRING equ 17
FFZT_WHEEL  equ 18              ; (two)
FFZT_HIT    equ 20
FFZT_RING   equ 21
FFZT_N      equ 22
ffz_tm:     times FFZT_N dw 0   ; steps left of each
ffz_td:                         ; how long each runs, a place in [ffz_d]
    times 3 db FFZD_CUP
    times 6 db FFZD_KEY
    times 3 db FFZD_LEAP
    db FFZD_LEV, FFZD_HOOT, FFZD_WISH, FFZD_WHIRL, FFZD_SPIN, FFZD_SPRING
    times 2 db FFZD_WHEEL
    db FFZD_HIT, FFZD_RING
; an event's: 1 + its timer; 40h, its argument says which of several; 80h, IT STRIKES THE
; BALL, whose flare it is
%macro FFZ_BY 2
 %if FFEV_%1 == ffz_k
    db %2
  %assign ffz_f 1
 %endif
%endmacro
ffz_evt:
%assign ffz_k 0
%rep FFEV_LAST + 1
 %assign ffz_f 0
    FFZ_BY BUMPER, 0C0h | FFZT_CUP + 1
    FFZ_BY KEY, 40h | FFZT_KEY + 1
    FFZ_BY DROP, 40h | FFZT_MOUSE + 1
    FFZ_BY LEVER, FFZT_LEV + 1
    FFZ_BY SLIP, FFZT_LEV + 1
    FFZ_BY HOOT, FFZT_HOOT + 1
    FFZ_BY JOB, FFZT_WISH + 1
    FFZ_BY VANE, FFZT_WHIRL + 1
    FFZ_BY SPIN, FFZT_SPIN + 1
    FFZ_BY SPRING, FFZT_SPRING + 1
    FFZ_BY WHEEL, 0C0h | FFZT_WHEEL + 1
    FFZ_BY STRIKE, FFZT_RING + 1
    FFZ_BY STROKE, FFZT_RING + 1
    FFZ_BY FLIP, 80h
    FFZ_BY BOB, 80h
    FFZ_BY SLING, 80h
    FFZ_BY BIRD, 80h
 %if ffz_f == 0
    db 0
 %endif
 %assign ffz_k ffz_k + 1
%endrep
%if $ - ffz_evt != FFEV_LAST + 1
 %error "ffz_evt has two lines for one event"
%endif
    align 2, db 0

; --- the rounds: how far each is in its own, in steps -----------------------------------
FFZH_50     equ 0
FFZH_60     equ 2
FFZH_100    equ 4
FFZH_NOSE   equ 6
FFZH_EYES   equ 8
FFZH_YOU    equ 10
FFZH_WATCH  equ 12
FFZH_N      equ 7
ffz_h:      times FFZH_N dw 0
ffz_hd:     dw ffz_d + FFZD_50, ffz_d + FFZD_60, ffz_d + FFZD_100, ffz_d + FFZD_NOSE
            dw ffz_d + FFZD_EYES, ffz_d + FFZD_YOU, ffz_d + FFZD_W12
; ...and the small cards' wheels: a pose stands [ffz_s + 0] steps more, and is [ffz_s + 2]
ffz_s:      times 2 * 4 dw 0    ; the two at the foot, the great one, the barrel
ffz_sr:     dw 0, 0             ; ...and the VGA's rings round the clock
ffz_srd:    db FFZD_13, FFZD_9, FFZD_17, FFZD_13, FFZD_13 ; (by the look)

ffz_lt:     dw 0                ; the step the plunger was let go in
ffz_plp:    db 0, 0             ; its pose: 0 at rest, 1 to 6 pulled, 7 let go
ffz_was:    dw 0                ; the model's clock when it was last looked at
ffz_dt:     dw 0                ; the steps the walk has not seen yet
ffz_age:    db 0                ; frames since it was made
ffz_new:    db 0                ; an event has lit something since
ffz_bout:   dw 0                ; the cuckoo's way out, in ninths of a step: 3 seconds' worth
ffz_st:     db 0                ; the ball's state, or what a freeze stopped
ffz_bk:     db 0                ; time runs back
ffz_levn:   db 0                ; the lever last struck, or slipped to
ffz_cards:  db 0                ; this card has boxes: a CGA, a Hercules
ffz_owlp:   db 1, 2, 0, 3, 4, 5 ; her eyes' frames as their poses
ffz_wants:  db 2, 2, 1, 1, 0    ; where she looks for each job
ffz_vmul:   db 59, 28, 19, 14, 11, 9, 8, 7 ; the vane slows, in sixteenths of its time a step
ffz_lo:     times FFZ_NLG db 0  ; the lamps as they were last made boxes of
ffz_ln:     db 3, 3, 3, 3, 3, 5, 6, 0 ; how many boxes a group has
ffz_bp:     times FFZP_N db 0   ; what each box is to show
    align 2, db 0
ffz_n0:     dw 0                ; the lines boxes are told in
ffz_n1:     dw 0
    align 2, db 0

; -----------------------------------------------------------------------------
; ffz_vinit - FFTH_INIT's: SI = this card's FFC_FLIP. The times in this card's steps.
; Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
ffz_vinit:
    mov al, [si + FFJ_NSPR]
    sub al, FFT_NFL + 1         ; (the plunger is every card's)
    mov [ffz_cards], al
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [bx + FFP_RATE]
    push si
    mov si, ax
    xor bx, bx
.d:
    mov ax, [ffz_dh + bx]
    mul si
    add ax, 50
    mov cx, 100
    div cx
    mov [ffz_d + bx], ax
    inc bx
    inc bx
    cmp bx, FFZD_N
    jb .d
    pop si
    ; (falls through)
; ffz_vnew - FFTH_NEWGAME: nothing is lit, and the clock begins. Clobbers AX, CX, DI, ES
ffz_vnew:
    push ds
    pop es
    mov di, ffz_tm
    mov cx, FFZT_N
    xor ax, ax
    rep stosw
    mov ax, [ffs_t]
    mov [ffz_was], ax
    mov byte [ffe_pdirty], 0
    ret

; -----------------------------------------------------------------------------
; ffz_event - FFTH_EVENT: event AH, its argument AL, in the step it happens
; -----------------------------------------------------------------------------
ffz_event:
    cmp ah, FFEV_LAUNCH
    jne .nla
    mov bx, [ffs_t]
    mov [ffz_lt], bx
    ret
.nla:
    mov bl, ah
    xor bh, bh
    mov bl, [ffz_evt + bx]
    or bl, bl
    jz .r
    jns .nh
    cmp word [ffz_tm + 2 * FFZT_HIT], 0
    jne .nh
    inc byte [ffz_pl + FFPL_HIT]
    mov dx, [ffz_d + FFZD_HIT]
    mov [ffz_tm + 2 * FFZT_HIT], dx
.nh:
    test bl, 3Fh
    jz .r
    cmp ah, FFEV_LEVER
    jne .nl
    mov [ffz_levn], al
.nl:
    cmp ah, FFEV_SLIP
    jne .ns
    mov byte [ffz_levn], 0
.ns:
    cmp ah, FFEV_JOB            ; (the clock strikes for that too)
    jne .nj
    mov dx, [ffz_d + FFZD_RING]
    add dx, [ffz_dt]
    mov [ffz_tm + 2 * FFZT_RING], dx
.nj:
    test bl, 40h
    jz .one
    add bl, al
.one:
    and bx, 3Fh
    dec bx
    mov dl, [ffz_td + bx]
    xor dh, dh
    mov si, dx
    mov dx, [ffz_d + si]
    add dx, [ffz_dt]            ; (what the walk has not taken off the others yet)
    shl bx, 1
    mov [ffz_tm + bx], dx
    mov byte [ffz_new], 1
.r:
    ret

; -----------------------------------------------------------------------------
; ffe_props - THE WALK. Clobbers everything but DS
; Not in every image: every second frame's, or at once when an event has lit something -
; the state is 6k to 9k clocks to work out - and on a CGA and a Hercules not in one that
; has the view on the move or a flipper to draw, FFZ_WAITS images running at the most
; (FLIPPER-SPEC 114.7)
; -----------------------------------------------------------------------------
FFZ_EVERY   equ 2
FFZ_MARCH   equ 1               ; the wheels go by Mountain King's beat (0: as they were)
FFZ_WAITS   equ 6
FFZ_FAR     equ 3               ; lines the view moves in an image that is full
FFZ_NEAR    equ 48              ; lines past the view a box is kept up to date in
ffe_props:
..@ffz_t_props0:
    mov byte [ffe_wcn], 0
    mov byte [ffe_btog], 0
    mov al, [ffz_plp]           ; THE PLUNGER, in every image: the ball rides on it
    cmp byte [ffe_attr], 0
    je .pl
    xor al, al
.pl:
    mov di, FFZP_PLUNGER
    cmp al, [ffe_ptru + di]
    je .pl1
    xor ah, ah
    call ffe_due
.pl1:
    mov ax, [ffs_t]             ; the steps since the last image's; in attract, which
    mov dx, ax                  ; takes none, an image's
    xchg dx, [ffz_was]
    sub ax, dx
    cmp byte [ffe_attr], 0
    jne .st1
    cmp ax, 64                  ; (a clock set back: a game begun again)
    jbe .dt
.st1:
    mov ax, [ffq + FFQ_STEPS]
.dt:
    add [ffz_dt], ax
    push ds
    pop es
    cmp byte [ffe_field], 0     ; (the frame's second image, at every refresh)
    jne .same
    inc byte [ffz_age]
    cmp byte [ffz_new], 0
    jne .due
    cmp byte [ffz_age], FFZ_EVERY
    jb .same
.due:
    cmp byte [ffz_age], FFZ_WAITS
    jae .walk
    mov al, [ffe_long]
    cmp byte [ffz_cards], 0
    je .busy
    or al, [ffe_posed]
    mov dx, [ffe_cam]
    sub dx, [ffe_shown]
    jns .d
    neg dx
.d:
    cmp dx, FFZ_FAR
    jb .busy
    inc ax
.busy:
    or al, al
    jz .walk
.same:
    mov ah, FFPL_SAME
    cmp byte [ffz_cards], 0
    jne .q
    jmp .tell
.walk:
    mov byte [ffz_age], 0
    mov byte [ffz_new], 0
    call ffz_clock
    mov al, [ffs_state]
    cmp al, FFST_FREEZE
    jne .st
    mov al, [ffs_fz_st]
.st:
    mov [ffz_st], al
    mov ah, 0
    cmp al, FFST_BACK
    jne .bk
    inc ah
.bk:
    mov [ffz_bk], ah
    call ffz_frames
    call ffz_lamps
    call ffz_look_              ; AL = the look
    cmp byte [ffz_cards], 0
    je .vga
    cmp al, [ffz_look]          ; a CGA's two registers (a Hercules's module does
    je .lk                      ; nothing with it)
    mov [ffz_look], al
    mov ah, FFV_CSET
    FFE_VCALL FFV_POSE
.lk:
    call ffz_boxes
    mov word [ffz_dt], 0
.q:
    call ffe_queue
    mov ax, [ffe_cam]           ; NO BOX GOES IN THE SPARE TIME OF A VIEW THAT MOVES: the
    cmp ax, [ffe_shown]         ; glass is half a step on by then (67), and ffe_wheel
    je .stands                  ; reckons the beam by the view before it. It is told when
    mov byte [ffe_wcn], 0       ; its images are up, as ever (FLIPPER-SPEC 114.7)
.stands:
..@ffz_t_props1:
    ret
.vga:
    mov [ffz_pl + FFPL_LOOK], al
    ; THE RINGS round the clock: they turn; and when it strikes, in the workshop's look, a
    ; ring of light goes out through them, once
    push ax
    cmp word [ffs_state], FFST_FREEZE
    je .rs
    cbw
    mov bx, ax
    mov bl, [ffz_srd + bx]
    mov cx, [ffz_d + bx]
    mov ax, [ffz_dt]
    mov dl, 16
    mov si, ffz_sr
    call ffz_turn
.rs:
    pop ax
    or al, al
    mov al, [ffz_sr + 2]
    jnz .ri
    mov cx, [ffz_tm + 2 * FFZT_RING]
    jcxz .ri
    mov bx, [ffz_d + FFZD_RING]
    mov ax, bx
    sub ax, cx
    mov dl, 19
    mul dl
    xor dx, dx
    div bx
    add al, 16
.ri:
    mov [ffz_fr + 14], al
    mov al, [ffz_bk]
    mov [ffz_pl + FFPL_BACK], al
    ; what turns: all of it, but the barrel only while a song plays or is chosen, or a
    ; ball has gone by the spinner; the vane fast when a ball has gone by, and slower and slower
    mov ax, 0FFFFh ^ (1 << 4)   ; (tools/ffesc.py CYCLERUNS)
    cmp word [ffs_song], 0
    jne .bar
    cmp byte [ffz_st], FFST_BOX
    je .bar
    cmp word [ffz_tm + 2 * FFZT_SPIN], 0
    je .nbar
.bar:
    or al, 1 << 4
.nbar:
    cmp word [ffs_state], FFST_FREEZE ; (the table stopped, every wheel with it)
    jne .go
    xor ax, ax
.go:
%if FFZ_MARCH
    cmp byte [ffz_mch], 0
    je .wk
    and ax, 0FFFFh ^ FFZ_MBITS
.wk:
%endif
    mov [ffz_pl + FFPL_WAKE], ax
    mov al, 133
    mov bx, [ffz_tm + 2 * FFZT_WHIRL]
    or bx, bx
    jz .vm
    mov ax, bx                  ; (an eighth of its time, by what is left)
    shl ax, 1
    shl ax, 1
    shl ax, 1
    xor dx, dx
    div word [ffz_d + FFZD_WHIRL]
    mov bx, ax
    cmp bx, 7
    jbe .v7
    mov bl, 7
.v7:
    mov al, [ffz_vmul + bx]
.vm:
    xor ah, ah                  ; AH = what is new
    cmp al, [ffz_pl + FFPL_MUL + 3]
    je .vs
    mov [ffz_pl + FFPL_MUL + 3], al
    mov ah, FFPL_NRUN
.vs:
    mov word [ffz_dt], 0
.tell:
    cmp byte [ffe_long], 0      ; (a long image steps no run)
    je .b
    or ah, FFPL_BUSY
.b:
%if FFZ_MARCH
    push ax
    call ffz_march
    pop ax
    jnc .nm
    or ah, FFPL_MARCH
.nm:
%endif
    mov [ffz_pl + FFPL_NEW], ah
    mov si, ffz_pl
    mov ax, FFVP_LOOK
    FFE_VCALL FFV_PAL
..@ffz_t_props2:
    ret

%if FFZ_MARCH
; -----------------------------------------------------------------------------
; THE WHEELS MARCH TO MOUNTAIN KING (the VGA; FLIPPER-SPEC 114.9; esc/ROUND7.md, 10): a tooth a
; beat. While that song is HEARD, in its full dress and with no sting over it, the frame of
; five runs is the song's place's, not the clock's. FFZ_MARCH 0 takes it out
; -----------------------------------------------------------------------------
FFZ_MBITS   equ 1 << 0 | 1 << 1 | 1 << 4 | 1 << 6 | 1 << 7 ; train, works, barrel, clockrim, floor
FFZ_MLEAD   equ 1               ; rows: an image is seen one after the sound it was made by
FFZ_MREST   equ 40              ; the song's rows before its first beat
; a run's steps a beat, its frame on the beat, its frames, its place in ffz_mf
ffz_mrun:
    db 5, 3, FFZV_TRAIN, 0,  4, 2, FFZV_WORKS, 1,  5, 0, FFZV_BARREL, 4
    db 8, 4, FFZV_CLOCKRIM, 6,  4, 0, FFZV_FLOOR, 7
; a bar's rows, by pattern: two beats each (music/emusic.py king()); a pattern's bars end in 0
ffz_mbar:
    db 51, 50, 50, 49, 0
    db 50, 49, 48, 47, 46, 0
    db 43, 42, 41, 39, 38, 37, 0
    db 36, 36, 35, 34, 34, 33, 32, 0
    db 32, 31, 31, 30, 30, 29, 29, 28, 0
    db 28, 27, 27, 27, 27, 26, 27, 25, 26, 0
    db 27, 26, 27, 27, 26, 27, 27, 26, 27, 0
ffz_mpat:   db 0, 5, 11, 18, 26, 35, 45 ; where each begins
ffz_modd:   db 0, 0, 2, 2, 0, 0, 2 ; the beats before it, of four
ffz_mch:    db 0                ; they march
    align 2, db 0

; ffz_march - CF = 1: they do, and [ffz_mf] has their frames. Clobbers everything but DS
ffz_march:
    mov al, [ffs_state]         ; (the table stopped, or its time running back)
    cmp al, FFST_FREEZE
    je .off
    cmp al, FFST_BACK
    je .off
    mov dx, [ffe_heard]
    mov ax, [ffe_heard + 2]
    cmp dx, FFZM_PLAY << 8 | FFZM_KING
    je .on
    cmp dl, 0FEh
    jne .off
    ; no music: the song's own seconds, 140 steps each and a row 18.3 ms
    cmp word [ffs_song], FFZM_KING + 1
    jne .off
    cmp word [ffs_mid], 0
    jne .off
    mov ax, [ffq + FFQ_SONG_T]
    sub ax, [ffs_song_t]
    mul word [ffq + FFQ_TENTH]
    add ax, [ffq + FFQ_TENTH]
    sub ax, [ffs_tenth]
    mov dx, 25567               ; 65,536 x the rows a step
    mul dx
    mov ax, dx
    mov dl, 240                 ; (4,200 steps are 1,638 rows, not 255 x 240)
    div dl
    inc ah
    cmp al, 7
    jb .on
.off:
    xor al, al
    xchg al, [ffz_mch]
    or al, al
    jz .r
    mov byte [ffz_new], 1       ; (the walk wakes them again, and the clock has them from
.r:                             ; where they are)
    clc
    ret
.on:                            ; AL = the pattern, AH = its rows begun
    cmp byte [ffz_mch], 0
    jne .was
    mov byte [ffz_mch], 1
    mov byte [ffz_new], 1
    and word [ffz_pl + FFPL_WAKE], 0FFFFh ^ FFZ_MBITS
.was:
    mov bl, al
    xor bh, bh
    cmp bl, 7
    jae .off
    mov dl, [ffz_modd + bx]     ; DL = the beats before, of four
    mov al, ah
    xor ah, ah
    or al, al
    jz .z
    dec ax
.z:
    add ax, FFZ_MLEAD           ; AX = the row
    or bl, bl
    jnz .bar
    sub ax, FFZ_MREST
    jns .bar
    add ax, 51                  ; (before the first beat: at the first bar's pace)
    mov dl, 2
.bar:
    mov bl, [ffz_mpat + bx]
    add bx, ffz_mbar
.b:
    mov cl, [bx]
    xor ch, ch
    cmp ax, cx
    jb .in
    inc bx
    cmp byte [bx], 0            ; (past the last by the lead: on, at its pace)
    je .in
    sub ax, cx
    xor dl, 2
    jmp short .b
.in:
    mov bl, dl                  ; q = rows x 512 / the bar's
    xchg ah, al
    shl ax, 1
    xor dx, dx
    div cx
    mov cx, ax                  ; CX = q, 256 a beat; BL = the beats before
    mov si, ffz_mrun
.run:
    lodsb                       ; the steps gone: beats x s, and q x s >> 8
    mov bh, al
    mul bl
    mov di, ax
    mov al, bh
    xor ah, ah
    mul cx
    mov al, ah
    mov ah, dl
    add ax, di
    mov di, ax
    lodsb
    xor ah, ah
    add di, ax
    lodsb                       ; round its frames
    xchg ax, di
.mod:
    sub ax, di
    jnc .mod
    add ax, di
    inc ax
    mov dx, ax
    lodsb
    mov di, ax
    mov [ffz_mf + di], dl
    cmp si, ffz_mrun + 5 * 4
    jb .run
    stc
    ret
%endif

; ffz_look_ - AL = the look (FFPL_LOOK; tools/ffesc.py LOOKS, and the CGA's five pairs)
ffz_look_:
    mov al, 3                   ; time runs back
    cmp byte [ffz_bk], 0
    jne .r
    xor al, al
    cmp word [ffs_state], FFST_OVER
    je .r
    mov al, 4                   ; midnight, whatever song is on
    cmp word [ffs_hour], 12
    je .r
    mov al, 1                   ; Mountain King, Greensleeves
    cmp word [ffs_song], 2
    je .r
    inc ax
    cmp word [ffs_song], 3
    je .r
    xor al, al
.r:
    ret

; ffz_clock - [ffz_dt] steps have gone: the timers, the rounds, the cuckoo. Clobbers
; everything but DS, ES
ffz_clock:
    mov dx, [ffz_dt]
    mov di, ffz_tm              ; (all of them out, most images)
    mov cx, FFZT_N
    xor ax, ax
.t:
    repe scasw
    je .te
    sub [di - 2], dx
    jnc .t1
    mov [di - 2], ax
.t1:
    or cx, cx
    jnz .t
.te:
    mov word [ffz_hd + FFZH_WATCH], ffz_d + FFZD_W9
    cmp word [ffs_state], FFST_BACK
    jne .w
    mov word [ffz_hd + FFZH_WATCH], ffz_d + FFZD_W12
.w:
    xor si, si
.h:
    mov bx, [ffz_hd + si]
    mov ax, [ffz_h + si]
    add ax, dx
    cmp ax, [bx]
    jb .h1
    sub ax, [bx]
    cmp ax, [bx]
    jb .h1
    xor ax, ax                  ; (far behind)
.h1:
    mov [ffz_h + si], ax
    inc si
    inc si
    cmp si, 2 * FFZH_N
    jb .h
    cmp word [ffs_state], FFST_FREEZE
    jne .bi
    ret
.bi:
    mov ax, dx                  ; the bird: out, or in, in a third of a second
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, dx
    mov bx, [ffz_bout]
    cmp word [ffs_bird_t], 0
    je .in
    add bx, ax
    mov ax, [ffz_d + FFZD_100]
    mov cx, ax
    shl ax, 1
    add ax, cx
    cmp bx, ax
    jbe .b
    mov bx, ax
    jmp short .b
.in:
    sub bx, ax
    jnc .b
    xor bx, bx
.b:
    mov [ffz_bout], bx
    ret

; ffz_armed - ZF = 0: the catch would hold a ball (a save, or a turn back). Clobbers AX
ffz_armed:
    xor ax, ax
    cmp [ffs_tilted], ax
    jne .no
    cmp word [ffs_state], FFST_OVER
    je .no
    mov ax, [ffs_save_t]
    or ax, [ffs_back]
    ret
.no:
    or ax, ax
    ret

; -----------------------------------------------------------------------------
; ffz_frames - [ffz_fr], in FFPL_FR's order (tools/ffesc.py STATERUNS). ES = DS.
; Clobbers everything but DS, ES
; -----------------------------------------------------------------------------
ffz_frames:
    mov di, ffz_fr
    mov al, [ffs_hour]          ; THE HAND
    cmp al, 12
    jb .hr
    sub al, 12
.hr:
    stosb
    mov dl, [ffs_drops]         ; THE MICE (a bit: it is up): 0 its hole, 1 it looks, 2
    mov bx, 2 * FFZT_MOUSE      ; it sniffs, 3 it leaps
    mov cx, [ffz_h + FFZH_NOSE]
.m:
    shr dl, 1
    jc .up
    xor al, al
    cmp word [ffz_tm + bx], 0
    je .m1
    mov al, 3
    jmp short .m1
.up:
    cmp word [ffs_mid], 0       ; (at midnight he is a light like the others: he flashes)
    je .upn
    mov al, 3
    mov si, [ffz_h + FFZH_50]
    cmp si, [ffz_d + FFZD_25]
    jb .m1
    mov al, 1
    jmp short .m1
.upn:
    mov al, 1
    cmp cx, [ffz_d + FFZD_19]
    jae .m1
    inc ax
.m1:
    stosb
    add cx, [ffz_d + FFZD_28]   ; (each a third of a round after the last)
    cmp cx, [ffz_d + FFZD_NOSE]
    jb .m2
    sub cx, [ffz_d + FFZD_NOSE]
.m2:
    inc bx
    inc bx
    cmp bx, 2 * (FFZT_MOUSE + 3)
    jb .m
    mov al, [ffs_points]        ; THE BLADE
    stosb
    mov dl, [ffs_dest]          ; THE TRAPDOORS, 1 open: the box's not while a song
    xor al, al                  ; plays
    or dl, dl
    jnz .tb
    cmp word [ffs_song], 0
    jne .tb
    inc ax
.tb:
    stosb
    xor al, al
    cmp dl, 1
    jne .tc
    inc ax
.tc:
    stosb
    call .owl
    stosb
    mov ax, [ffz_d + FFZD_50]   ; THE CUCKOO: 0 to 3, the nearest
    add ax, [ffz_bout]
    xor dx, dx
    div word [ffz_d + FFZD_100]
    stosb
    mov al, [ffs_dest]          ; THE ARMS
    stosb
    xor al, al                  ; THE RODDING: six pictures after a lever is struck
    mov bx, [ffz_tm + 2 * FFZT_LEV]
    or bx, bx
    jz .rod
    mov cx, [ffz_d + FFZD_LEV]
    mov ax, cx
    sub ax, bx
    mov dl, 6
    mul dl
    xor dx, dx
    div cx
    inc ax
    cmp al, 6
    jbe .rod
    mov al, 6
.rod:
    stosb
    xor al, al                  ; THE LATCH
    cmp word [ffs_gate], 0
    jne .la
    inc ax
.la:
    stosb
    call .well
    stosb
    mov ax, [ffs_phase]         ; THE PENDULUM, 24 pictures there and back
    add ax, 1365
    mov dx, 24
    mul dx
    mov al, dl
    stosb
    ret
    ; HER EYES: 0 shut, 1 half, 2 at you, 3 to 5 at what she wants. Pleased, she looks at
    ; you and blinks; knocked, she blinks twice; else she blinks now and then and looks
    ; at you, and at the job
.owl:
    xor al, al
    cmp word [ffs_state], FFST_OVER
    je .o
    mov bx, [ffz_tm + 2 * FFZT_WISH]
    or bx, bx
    jz .no
    mov cx, [ffz_d + FFZD_WISH]
    sub cx, bx
.ow:
    cmp cx, [ffz_d + FFZD_50]
    jb .ow1
    sub cx, [ffz_d + FFZD_50]
    jmp short .ow
.ow1:
    cmp cx, [ffz_d + FFZD_10]
    jmp short .half
.no:
    mov bx, [ffz_tm + 2 * FFZT_HOOT]
    or bx, bx
    jz .nh
    mov cx, [ffz_d + FFZD_HOOT]
    sub cx, bx
    cmp cx, [ffz_d + FFZD_12]
    jb .o1
    cmp cx, [ffz_d + FFZD_30]
    jb .o
    cmp cx, [ffz_d + FFZD_42]
.half:
    mov al, 1
    jb .o
    inc ax
.o:
    ret
.o1:
    inc ax
    ret
.nh:
    mov cx, [ffz_h + FFZH_EYES]
    cmp cx, [ffz_d + FFZD_8]
    jb .o1
    cmp cx, [ffz_d + FFZD_15]
    jb .o
    cmp cx, [ffz_d + FFZD_22]
    jb .o1
    mov al, 2
    mov cx, [ffz_h + FFZH_YOU]
    cmp cx, [ffz_d + FFZD_100]
    jb .o
    call ffz_want
    add al, 3
    ret
    ; THE CATCH: 0 it will not hold, 1 armed, 2 to 5 its hand going round, 6 it springs
.well:
    mov cl, [ffz_st]
    cmp cl, FFST_BACK
    je .round
    cmp cl, FFST_CATCH
    jne .nc
    mov al, 1
    cmp word [ffs_well], 2
    jne .o
.round:
    call ffz_hand
    add al, 2
    ret
.nc:
    mov al, 6
    cmp word [ffz_tm + 2 * FFZT_SPRING], 0
    jne .o
    call ffz_armed
    mov al, 0
    jz .o
    inc ax
    ret

; ffz_hand - AL = the quarter the watch's hand is in, 0 to 3. Clobbers AH, BX, DX
ffz_hand:
    mov ax, [ffz_h + FFZH_WATCH]
    shl ax, 1
    shl ax, 1
    mov bx, [ffz_hd + FFZH_WATCH]
    xor dx, dx
    div word [bx]
    and al, 3
    ret

; ffz_asks - BX = the job she asks for, 5 none: at midnight, or a game over. ffz_want - AL =
; where she looks: 0 up, 1 across, 2 down. Clobbers AH, BX
ffz_asks:
    mov bx, 5
    cmp word [ffs_mid], 0
    jne .r
    cmp word [ffs_state], FFST_OVER
    je .r
    mov bx, [ffs_ask]
.r:
    ret
ffz_want:
    xor al, al
    call ffz_asks
    cmp bx, 5
    jae .r
    mov al, [ffz_wants + bx]
.r:
    ret

; -----------------------------------------------------------------------------
; ffz_lamps - [ffz_lm], in FFPL_ON's order (tools/ffesc.py LAMPRUNS), and [ffz_lw].
; ES = DS. Clobbers everything but DS, ES
; -----------------------------------------------------------------------------
ffz_lamps:
    cmp byte [ffe_attr], 0      ; (ATTRACT: the show's: ffescq.inc)
    je .state
    jmp ffzq_lamps
.state:
    mov dh, 0                   ; DH = 0FFh while a wanted lamp is lit
    mov ax, [ffz_h + FFZH_50]
    cmp ax, [ffz_d + FFZD_25]
    jae .bl
    dec dh
.bl:
    mov di, ffz_lm
    mov cl, [ffs_dest]
    mov bl, 1
    shl bl, cl                  ; BL = the lever the rail is set by
    push bx
    call ffz_asks
    mov si, bx                  ; SI = the job asked for
    pop bx
    mov al, 7                   ; THE LEVERS: those still to be struck blink - all, at
    cmp word [ffs_mid], 0       ; midnight - and else the one it is set by is lit
    jne .lv
    xor al, al
    cmp si, 1
    jne .lv
    mov al, [ffs_levs]
    not al
    and al, 7
.lv:
    mov ah, al
    not ah
    and ah, bl
    and al, dh
    or al, ah
    stosb
    mov al, bl                  ; ITS SIGN by the display
    stosb
    mov bl, 7                   ; WHAT SHE WANTS: at midnight all three - what has a
    and bl, dh                  ; light flashes, and nothing else does (esc/ROUND7.md)
    cmp word [ffs_mid], 0
    jne .wi1
    call ffz_want
    mov cl, al
    mov bl, 0
    cmp word [ffs_state], FFST_OVER
    je .wi1
    cmp al, 2
    jb .wi
    cmp si, 1                   ; (the keys show themselves)
    jne .wi1
.wi:
    mov bl, 1
    shl bl, cl
    and bl, dh
.wi1:
    mov al, bl
    stosb
    mov al, 1                   ; THE SONGS: the one picked blinks; else the one that
    cmp byte [ffz_st], FFST_BOX ; plays
    jne .play
    mov cl, [ffs_pick]
    shl al, cl
    and al, dh
    jmp short .so
.play:
    mov cl, [ffs_song]
    shl al, cl
    shr al, 1
.so:
    stosb
    mov cl, [ffs_back]          ; TURNS BACK held
    mov al, 1
    shl al, cl
    dec ax
    stosb
    ; THE JOBS, each a bulb in two halves (esc/ROUND7.md 6.2): AL the lower, lit when it is
    ; begun, AH the upper, when it is done; what the one asked for lacks blinks. Dark at
    ; midnight
    xor ax, ax
    cmp word [ffs_mid], 0
    jne .jd
    mov si, [ffz_night]
    mov bx, 8
.j:
    shl ax, 1                   ; (five bits each: none of AL's gets into AH)
    mov cx, [ffs_did + bx]
    jcxz .j1
    inc ax
    cmp cx, [bx + si + FFZN_NEED]
    jl .j1
    inc ah
.j1:
    dec bx
    dec bx
    jns .j
    push ax
    call ffz_asks
    pop ax
    mov cx, bx
    mov bl, 1
    shl bl, cl
    and bl, dh
    and bl, 31
    or al, bl
    or ah, bl
.jd:
    stosb
    mov [ffz_lm + 8], ah
    xor al, al                  ; THE KEYS: struck, or - wanted - a light going round
    mov bx, 2 * (FFZT_KEY + 5)
.k:
    shl al, 1
    cmp word [ffz_tm + bx], 0
    je .k1
    inc ax
.k1:
    dec bx
    dec bx
    cmp bx, 2 * FFZT_KEY
    jae .k
    cmp word [ffs_mid], 0
    jne .ch
    call ffz_asks
    or bx, bx
    jnz .kd
.ch:
    mov cx, [ffz_h + FFZH_100]
    mov bl, 001001b
    cmp cx, [ffz_d + FFZD_W12]
    jb .c1
    mov bl, 100100b
    cmp cx, [ffz_d + FFZD_67]
    jb .c1
    mov bl, 010010b
.c1:
    or al, bl
.kd:
    stosb
    xor al, al                  ; THE CUPS, struck
    cmp word [ffs_mid], 0       ; (at midnight they give no stroke: dark)
    jne .ud
    mov bx, 2 * (FFZT_CUP + 2)
.u:
    shl al, 1
    cmp word [ffz_tm + bx], 0
    je .u1
    inc ax
.u1:
    dec bx
    dec bx
    jns .u
.ud:
    stosb
    xor ax, ax                  ; WHITE: the lever struck and its sign, three times
    mov bx, [ffz_tm + 2 * FFZT_LEV]
    or bx, bx
    jz .wh
    mov cx, [ffz_d + FFZD_LEV]
    sub cx, bx
    cmp cx, [ffz_d + FFZD_60]
    jae .wh
.w2:
    cmp cx, [ffz_d + FFZD_20]
    jb .w3
    sub cx, [ffz_d + FFZD_20]
    jmp short .w2
.w3:
    cmp cx, [ffz_d + FFZD_10]
    jae .wh
    mov cl, [ffz_levn]
    mov al, 1
    shl al, cl
    mov ah, al
.wh:
    mov [ffz_lw], ax
    ret

; -----------------------------------------------------------------------------
; ffz_boxes - A CGA AND A HERCULES: [ffz_bp], the picture each box is to show; and those
; that show another, near the view, told. ONE FAR FROM IT IS LEFT AS IT IS: it is whole,
; and is told when the view comes near. Clobbers everything but DS, ES
; -----------------------------------------------------------------------------
ffz_boxes:
    cmp word [ffs_state], FFST_FREEZE
    je .still
    call ffz_steps              ; the wheels and the barrel
.still:
    mov di, ffz_bp + FFZP_GREAT
    mov al, [ffz_s + 4 * 2 + 2]
    stosb
    ; the bob, by its angle: seven places, their middles at sines of 0.155, 0.455, 0.73
    mov ax, [ffs_phase]         ; (its place in the quarter it is in)
    cmp ax, 4000h
    jb .p1
    cmp ax, 0C000h
    jae .p1
    neg ax
    add ax, 8000h
.p1:
    mov cx, ax
    or ax, ax
    jns .p2
    neg ax
.p2:
    xor bl, bl
    cmp ax, 1624
    jb .p3
    inc bx
    cmp ax, 4928
    jb .p3
    inc bx
    cmp ax, 8536
    jb .p3
    inc bx
.p3:
    mov al, bl                  ; right of the middle 4, 5, 6; left of it 3, 2, 1
    or al, al
    jz .p4
    add al, 3
    or cx, cx
    jns .p4
    mov al, 4
    sub al, bl
.p4:
    stosb
    mov dl, [ffz_lm + 7]        ; the cups
    mov cx, 3
.cup:
    xor al, al
    shr dl, 1
    adc al, al
    stosb
    loop .cup
    mov al, [ffz_s + 2]         ; (FFZP_FLING)
    stosb
    mov al, [ffz_s + 4 + 2]
    stosb
    mov al, [ffz_fr + 4]        ; (FFZP_POINTS)
    stosb
    mov al, [ffz_fr + 5]        ; (the box's trapdoor: 0 open)
    xor al, 1
    stosb
    mov al, [ffz_fr + 6]
    stosb
    mov si, ffz_fr + 1          ; the mice: 0 look, 1 in, 2 sniff, 3 leap
.mo:
    lodsb
    cmp al, 1
    ja .mo1
    xor al, 1
.mo1:
    stosb
    cmp di, ffz_bp + FFZP_MOUSE + 3
    jb .mo
    mov al, [ffz_fr + 11]       ; (FFZP_LATCH)
    stosb
    mov ah, [ffz_fr + 12]       ; the catch: 0 not armed, 1, 2 to 5 going round, 6 it
    mov al, 0                   ; springs. Its bowl: set, gone, up
    or ah, ah
    jnz .bo
    inc ax
.bo:
    cmp ah, 6
    jne .bo1
    mov al, 2
.bo1:
    stosb
    mov ah, [ffz_fr + 12]       ; ...its watch: up, left, down, right, dead
    mov al, 4
    or ah, ah
    jz .wa
    xor al, al
    cmp ah, 5
    jae .wa
    mov al, ah
    dec ax
.wa:
    stosb
    xor al, al                  ; the vane: a blur, and it swings to rest
    mov bx, [ffz_tm + 2 * FFZT_WHIRL]
    or bx, bx
    jz .va
    mov cx, [ffz_d + FFZD_WHIRL]
    sub cx, bx
    mov al, 2
    cmp cx, [ffz_d + FFZD_30]
    jb .va
    dec ax
    cmp cx, [ffz_d + FFZD_38]
    jb .va
    dec ax
    cmp cx, [ffz_d + FFZD_48]
    jb .va
    inc ax
    cmp cx, [ffz_d + FFZD_62]
    jb .va
    dec ax
.va:
    stosb
    xor al, al                  ; the spinner: half, edge, half, flat, half, edge
    mov bx, [ffz_tm + 2 * FFZT_SPIN]
    or bx, bx
    jz .sp
    mov cx, [ffz_d + FFZD_SPIN]
    sub cx, bx
    mov si, ffz_spl
.sl:
    lodsb
    mov bl, [si]
    inc si
    or bl, bl
    jz .sp
    xor bh, bh
    cmp cx, [ffz_d + bx]
    jae .sl
.sp:
    stosb
    mov bl, [ffz_fr + 7]        ; her eyes
    xor bh, bh
    mov al, [ffz_owlp + bx]
    stosb
    mov al, [ffz_fr + 8]        ; (FFZP_CUCKOO)
    stosb
    mov al, [ffs_hour]
    sub al, 7
    stosb
    mov al, [ffz_s + 4 * 3 + 2]
    stosb
    mov cl, [ffs_dest]          ; the arms: the first is over as the plate has it
    xor ch, ch
.ar:
    mov al, 1
    cmp ch, cl
    je .ar1
    dec ax
.ar1:
    or ch, ch
    jnz .ar2
    xor al, 1
.ar2:
    stosb
    inc ch
    cmp ch, 3
    jb .ar
%if FFZP_ARM + 3 != FFZP_LAMP
 %error "ffz_boxes: the lamps come after the arms"
%endif
    ; THE LAMPS, a byte a box, when one has changed
    mov ax, [ffz_lw]            ; (a white one is lit)
    or [ffz_lm], ax
    push di
    mov si, ffz_lm
    mov di, ffz_lo
    mov cx, FFZ_NLG
    repe cmpsb
    pop di
    je .tell
    mov dl, [ffz_lm + 8]        ; (the jobs' upper halves: a box is its bulb's, 1 all of
    mov [ffz_lo + 8], dl        ; it, 2 the lower half)
    mov si, ffz_lm
    mov bx, ffz_lo
.lg:
    lodsb
    mov [bx], al
    mov ah, al
    mov cl, [bx + ffz_ln - ffz_lo]
    xor ch, ch
    jcxz .lc                    ; (the last, the cups: boxes of their own above)
.lb:
    xor al, al
    shr ah, 1
    adc al, al
    cmp bx, ffz_lo + 5
    jne .lp
    shr dl, 1
    jc .lp
    shl al, 1
.lp:
    stosb
    loop .lb
    inc bx
    jmp short .lg
.lc:
.tell:
    mov dx, [ffe_cam]           ; the lines a box is kept up to date in
    sub dx, FFZ_NEAR
    mov [ffz_n0], dx
    mov bx, [ffe_l + FFL_DESC]
    add dx, [bx + FFP_VIEW]
    add dx, 2 * FFZ_NEAR
    mov [ffz_n1], dx
    mov si, ffz_bp + FFZP_GREAT
    mov di, ffe_ptru + FFZP_GREAT
    mov cx, FFZP_N - FFZP_GREAT
.c:
    repe cmpsb
    je .r
    mov ax, si                  ; its record: twelve bytes a sprite
    sub ax, ffz_bp + 1
    mov dx, ax
    shl ax, 1
    add ax, dx
    shl ax, 1
    shl ax, 1
    add ax, [ffe_l + FFL_FLIP]
    mov bx, ax
    mov ax, [bx + FFJ_FLIP + FFJF_Y]
    cmp ax, [ffz_n1]
    jge .n
    add ax, [bx + FFJ_FLIP + FFJF_H]
    cmp ax, [ffz_n0]
    jle .n
    mov al, [si - 1]
    xor ah, ah
    push cx
    push si
    push di
    mov di, dx
    call ffe_due
    pop di
    pop si
    pop cx
    push ds
    pop es
.n:
    or cx, cx
    jnz .c
.r:
    ret

ffz_spl:    db 2, FFZD_6, 1, FFZD_12, 2, FFZD_20, 0, FFZD_28, 2, FFZD_38, 1, FFZD_52, 0, 0

; ffz_steps - what goes round on a CGA and a Hercules, a picture when it is time - back
; while time runs back: the wheels at the foot ten a second, twice that when a ball has
; struck one; the great one a tick in 0.56 s; the barrel while a song plays or is chosen.
; Clobbers everything but DS, ES
ffz_steps:
    mov si, ffz_s
    mov bx, 2 * FFZT_WHEEL
.f:
    mov ax, [ffz_dt]
    cmp word [ffz_tm + bx], 0
    je .f1
    shl ax, 1
.f1:
    mov cx, [ffz_d + FFZD_10]
    mov dx, 4
    call ffz_turn
    inc bx
    inc bx
    cmp bx, 2 * (FFZT_WHEEL + 2)
    jb .f
    mov ax, [ffz_dt]
    mov cx, [ffz_d + FFZD_56]
    mov dl, 3
    call ffz_turn
    cmp word [ffs_song], 0
    jne .b
    cmp byte [ffz_st], FFST_BOX
    je .b
    ret
.b:
    mov ax, [ffz_dt]
    mov cx, [ffz_d + FFZD_12]
; ffz_turn - the round at SI: AX steps on, CX a picture, DL of them; SI = the next. Clobbers
; AX, DH
ffz_turn:
    add ax, [si]
    cmp ax, cx
    jb .o2
    sub ax, cx
    cmp ax, cx
    jb .o0
    xor ax, ax                  ; (far behind)
.o0:
    mov dh, [si + 2]
    cmp byte [ffz_bk], 0
    jne .back
    inc dh
    cmp dh, dl
    jb .o1
    xor dh, dh
    jmp short .o1
.back:
    dec dh
    jns .o1
    mov dh, dl
    dec dh
.o1:
    mov [si + 2], dh
    xor dh, dh
.o2:
    mov [si], ax
    add si, 4
    ret
