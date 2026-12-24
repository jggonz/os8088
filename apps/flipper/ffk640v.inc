; =============================================================================
; os8088 - apps/flipper/ffk640v.inc - WHAT MOVES ON 640K beside the ball and the
; flippers (FLIPPER-SPEC 81): the walk of its props in every image, off the
; model's state and its step clock. Included by ffk640p.inc.
;
;   THE PLAY LISTS   an event starts one (ffk_event); it is a pose and the steps
;                    it stays, and so on, from the table (ffk640a.inc FFKQ_*), by
;                    the VIDEO card's level. When it has run out the prop is in
;                    the pose its state has it in
;   THE LAMPS        on the CGA and the Hercules a box each: [ffk_lit], worked
;                    out when what they read has changed or the blink has turned
;   THE LOOSE        the bug, a card falling, a part, a chip thrown out, and the
;                    captive ball: ffloose.inc's slots, one of the first four and
;                    the ball an image
; =============================================================================
; the play lists that can run: FFKB_*'s thirteen, then
FFKN_BUG    equ 13
FFKN_CARD   equ 14
FFKN_PART   equ 15
FFKN_CHIP   equ 16
FFKN_FAN    equ 17
FFKN_N      equ 18
FFK_NCHIP   equ 24
FFK_RUNS    equ 2               ; [ffk_dirty]: a box's list is running, and no more
FFK_STAND   equ 2               ; chips the refill stands up an image
FFK_FAR     equ 5               ; lines the view moves in an image that is full
FFK_CWAITS  equ 6               ; (a flip is two or three images: FLIPPER-SPEC 99)
FFK_LWAITS  equ 12              ; ...and those a late VGA image may put them off
FFK_WAITS   equ 2               ; ...and the images running that may be
FFK_NEAR    equ 64              ; lines past the view a loose thing is kept up to
                                ; date in: four images of the camera's best

; -----------------------------------------------------------------------------
; ffk_start - play list AL (FFKQ_*) for BX (FFKN_*). Preserves BX, CX, SI, DI
; -----------------------------------------------------------------------------
ffk_start:
    push si
    push cx
    mov cl, 6
    mul cl
    mov si, ax
    mov ax, [ffs_cards]         ; by VIDEO's level: 0, 1, 2 up
    cmp al, 2
    jbe .v
    mov al, 2
.v:
    shl ax, 1
    add si, ax
    add si, [ffk_play]
    mov ax, [si]
    add ax, [ffk_play]
    mov si, ax
    pop cx
    shl bx, 1
    mov [ffk_sq0 + bx], si
    mov word [ffk_sq + bx], 0
    cmp byte [si], 0FEh
    jae .r
    mov [ffk_sq + bx], si
    mov al, [si + 1]
    xor ah, ah
    add ax, [ffk_t]
    mov [ffk_se + bx], ax
.r:
    shr bx, 1
    mov byte [ffk_dirty], 1
    pop si
    ret

; ffk_pose - AL = the pose BX's play list has now; CF = 1: none is running.
; Clobbers AH, SI
ffk_pose:
    shl bx, 1
    mov si, [ffk_sq + bx]
    or si, si
    jz .none
.l:
    mov ax, [ffk_t]
    sub ax, [ffk_se + bx]
    js .now
    inc si                      ; the next
    inc si
    cmp byte [si], 0FEh
    jb .n
    ja .end
    mov si, [ffk_sq0 + bx]      ; (over again)
.n:
    mov al, [si + 1]
    xor ah, ah
    add [ffk_se + bx], ax
    mov [ffk_sq + bx], si
    jmp short .l
.end:
    mov word [ffk_sq + bx], 0
.none:
    shr bx, 1
    stc
    ret
.now:
    mov al, [si]
    shr bx, 1
    clc
    ret

; -----------------------------------------------------------------------------
; ffk_event - event AH, argument AL, in the step it happens. Clobbers AX, BX,
; DX; preserves SI
; -----------------------------------------------------------------------------
ffk_event:
    cmp word [ffs_mode], FFKP_SAVER ; (SCREEN SAVER, the VGA: what is touched lights)
    jne .ev
    cmp byte [ffk_lamps], 0
    jne .ev
    cmp ah, FFEV_FLIP           ; (a strike's, one a step: nobody's)
    je .ev
    call ffk_lite
.ev:
    mov bl, ah                  ; what of it is ours, by its code: [.by] = 80h, it
    xor bh, bh                  ; strikes the ball, and the place in .tab of what it
    mov bl, [.by + bx]          ; plays. A strike of a flipper's is an event a step
    or bl, bl
    jz .no
    push si
    jns .nh
    and bl, 7Fh
    mov dx, [ffk_t]             ; what strikes the ball lights it (its flare, on
    mov si, dx                  ; the VGA) - one in 0.06 s
    sub si, [ffk_hitt]
    cmp si, 8
    jb .nh
    mov [ffk_hitt], dx
    inc byte [ffk_pl + FFPL_HIT]
.nh:
    or bl, bl
    jz .r
    mov si, bx
    shl si, 1
    shl si, 1
    add si, .tab - 4
    jmp [si + 2]
.r:
    pop si
.no:
    ret
.tab:                           ; the event, its play list, its code
    db FFEV_BUMPER, FFKQ_CAP
    dw .cap
    db FFEV_SLING, FFKQ_SLING
    dw .plain
    db FFEV_SPEAKER, FFKQ_SPEAKER
    dw .plain
    db FFEV_KICKBACK, FFKQ_SWITCH
    dw .plain
    db FFEV_SWITCHLIT, FFKQ_SWLIT
    dw .plain
    db FFEV_LAUNCH, FFKQ_PRESS
    dw .plain
    db FFEV_BUG, FFKQ_BUGHIT
    dw .bug
    db FFEV_CARD, FFKQ_CARD
    dw .card
    db FFEV_PART, FFKQ_PART
    dw .part
    db FFEV_DROP, FFKQ_CHIP
    dw .chip
    db FFEV_PC, 0
    dw .pc
.cap:
    mov bl, al
    jmp short .go
.plain:
    mov bl, [si + 1]
    xor bh, bh
    mov bl, [.who + bx]
.go:
    xor bh, bh
    mov al, [si + 1]
    call ffk_start
    jmp short .r
.who:       db 0, FFKB_SLING, FFKB_SPEAKER, FFKB_SWITCH, FFKB_SWITCH, 0, 0, 0, 0, FFKB_ANYKEY
.bug:
    mov al, [ffs_bug_i]         ; (where it was caught)
    mov [ffk_bugat], al
    mov bl, FFKN_BUG
    jmp short .go
.card:
    mov [ffk_cardn], al
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov dx, [ffs_cards + bx]
    mov [ffk_cardl], dl
    mov bl, FFKN_CARD
    cmp al, FFKD_DISK
    jne .go
    cmp dl, 1
    jne .go
    mov bx, FFKB_DOOR           ; the first DISK card: the drive's door goes up
    mov al, FFKQ_DOOR
    call ffk_start
    mov bl, FFKN_CARD
    jmp short .go
.part:
    mov [ffk_partn], al
    mov bl, FFKN_PART
    jmp short .go
.chip:
    mov [ffk_chipn], al
    mov ax, [ffs_vx]            ; (thrown away from the ball)
    mov [ffk_chipv], ax
    mov bl, FFKN_CHIP
    jmp short .go
.pc:
    mov [ffk_opk], al           ; how high the captive ball went: its steps
    mov ax, [ffe_rate]          ; blink a second and more
    mov dx, ax
    shr dx, 1
    shr dx, 1
    add ax, dx
    add ax, [ffk_t]
    mov [ffk_opt], ax
    mov byte [ffk_opon], 1
    jmp .r

%macro FFK_BY 3                 ; an event, its place in .tab (0: none), 80h: it strikes
 %if FFEV_%1 == ffk_i
    db %2 | %3
  %assign ffk_f 1
 %endif
%endmacro
.by:
%assign ffk_i 0
%rep FFEV_LAST + 1
 %assign ffk_f 0
    FFK_BY BUMPER, 1, 80h
    FFK_BY SLING, 2, 80h
    FFK_BY SPEAKER, 3, 80h
    FFK_BY KICKBACK, 4, 80h
    FFK_BY SWITCHLIT, 5, 0
    FFK_BY LAUNCH, 6, 0
    FFK_BY BUG, 7, 80h
    FFK_BY CARD, 8, 80h
    FFK_BY PART, 9, 0
    FFK_BY DROP, 10, 80h
    FFK_BY PC, 11, 0
    FFK_BY PCHIT, 0, 80h
    FFK_BY DRIVESHUT, 0, 80h
    FFK_BY FAN, 0, 80h
    FFK_BY FLIP, 0, 80h
 %if ffk_f == 0
    db 0
 %endif
 %assign ffk_i ffk_i + 1
%endrep
%if ($ - .by) != FFEV_LAST + 1
 %error "ffk_event has two lines for one event"
%endif

; -----------------------------------------------------------------------------
; ffe_props - THE WALK, in every image. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_props:
    mov byte [ffe_wcn], 0
    mov byte [ffe_btog], 0
    mov al, [ffe_posed]         ; (a FLIPPER changed: nothing else has yet)
    mov [ffk_fposed], al
    cmp byte [ffe_pdirty], 0
    je .same
    call ffk_begin              ; (a new game, the first image)
.same:
    cmp byte [ffe_attr], 0      ; (ATTRACT, ffk640t.inc: its clock and its leg)
    je .natt
    call ffka_image
.natt:
    ; THE PROPS' CLOCK is the model's steps, but it stands through HALT
    mov ax, [ffs_t]
    mov dx, ax
    xchg dx, [ffk_was]
    sub ax, dx
    cmp word [ffs_clip], FFKC_HALT
    jne .go
    cmp word [ffs_state], FFST_FREEZE
    jne .go
    mov byte [ffk_halt], 1
    mov byte [ffk_busy], 0
    call ffk_haltop             ; (HLT blinks, and nothing else)
    jmp .q
.go:
    mov byte [ffk_halt], 0
    mov bx, ffk_rem
    call ffk_real
    add [ffk_t], ax
    call ffk_skin
    call ffk_chips              ; first: a chip's socket is what is under it
    mov byte [ffk_busy], 0
    cmp byte [ffe_long], 0      ; (a long image: the rest an image later)
    jne .q
    call ffk_boxes
    call ffk_loose5             ; (the captive ball: every image it moves)
    ; AN IMAGE HAS THE LAMPS OR THE LOOSE, in turn; and neither when a flipper
    ; changes pose in it or the view moves far - its rows are 60k to 80k clocks
    ; on a Hercules - but that this may not go on (FFK_WAITS images)
    mov al, [ffk_fposed]
    mov dx, [ffe_cam]
    sub dx, [ffe_shown]
    jns .d
    neg dx
.d:
    cmp dx, FFK_FAR
    jb .d1
    inc ax
.d1:
    mov ah, [ffg_st]            ; ...nor, on the VGA, when a page of the displays is
    or ah, [ffe_dwait]          ; on its way, or its rows: what is left here is
    jz .d2                      ; their time
    cmp byte [ffk_lamps], 0
    jne .d2
    inc ax
.d2:
    cmp byte [ffk_lamps], 0     ; ...nor when it is late already: a cell made is up
    jne .d3                     ; to 40k clocks (FLIPPER-SPEC 103)
    push ax
    call ffe_wnow
    pop bx
    xchg ax, bx
    jc .full
    cmp bx, [ffe_k + FFK_REFP]
    jb .d3
.full:
    inc ax
    cmp byte [ffk_lwait], FFK_LWAITS
    jae .d3
    inc byte [ffk_lwait]
    jmp .bq
.d3:
    or al, al
    jz .turn
    inc byte [ffk_lwait]
    cmp byte [ffk_lwait], FFK_WAITS
    jbe .bq
.turn:
    mov byte [ffk_lwait], 0
    xor byte [ffk_turn], 1
    jz .lo
    inc byte [ffk_lnow]         ; (the VGA's: ffk_colours)
    cmp byte [ffk_lamps], 0
    je .q
    call ffk_lampw
    jmp short .q
.lo:
    call ffk_loosew
    jmp short .q
.bq:
    mov byte [ffk_busy], FFPL_BUSY
.q:
    call ffe_queue
    mov byte [ffe_posed], 0
    mov al, [ffe_long]          ; NO COLOUR TURNS in an image that is full - long,
    or al, [ffk_busy]           ; a flipper or the view on the move, a cell made -
    jz .free                    ; but not FFK_CWAITS of them running
    mov byte [ffk_busy], FFPL_BUSY
    inc byte [ffk_cwait]
    cmp byte [ffk_cwait], FFK_CWAITS
    jb .col
    mov al, [ffk_lnow]          ; (nor with the lamps' own work, for a while)
    or al, [ffk_lqd]
    jz .rel
    cmp byte [ffk_cwait], 9
    jb .col
.rel:
    mov byte [ffk_busy], 0
.free:
    mov byte [ffk_cwait], 0
.col:
    jmp ffk_colours

; ffk_real - AX = steps gone by -> AX = as many of a clock that Turbo does not hurry:
; four for five. BX = the word of what is left over. Clobbers DX
ffk_real:
    cmp word [ffs_turbo], 0
    je .r
.t:                             ; (they were Turbo's, whatever it is now: ffkw_pageq)
    shl ax, 1
    shl ax, 1
    add ax, [bx]
    xor dx, dx
    push cx
    mov cx, FFK_TURBO
    div cx
    pop cx
    mov [bx], dx
.r:
    ret

; ffk_skin - WHICH BALL (FLIPPER-SPEC 83): the bit; the phosphor while Turbo is in
; and through SCREEN SAVER. The change is a flare; where it lies and how it has
; rolled are the ball's own and go on. The captive ball is drawn from the same
; frames, so it is told again. Clobbers AX, BX
ffk_skin:
    xor al, al
    cmp word [ffs_turbo], 0
    jne .p
    cmp word [ffs_mode], FFKP_SAVER
    jne .s
.p:
    inc ax
.s:
    cmp al, [ffk_skinw]
    je .r
    mov [ffk_skinw], al
    cmp byte [ffk_lamps], 0     ; (the small cards have the bit alone)
    jne .r
    inc byte [ffk_pl + FFPL_HIT]
    mov word [ffk_lp + 2 * FFKO_PC], 0FFh
    mov ah, FFV_SKIN
    FFE_VCALL FFV_POSE
.r:
    ret

; ffk_begin - everything as a new game has it
ffk_begin:
    mov byte [ffe_pdirty], 0
    push ds
    pop es
    xor ax, ax
    mov [ffk_t], ax
    mov [ffk_bt], ax
    mov [ffk_opon], al
    mov [ffk_kn], al
    mov di, ffk_sq
    mov cx, FFKN_N
    rep stosw
    mov di, ffk_wk
    mov cl, FFKT_N
    rep stosb
    mov ax, [ffs_t]
    mov [ffk_was], ax
    mov byte [ffk_dirty], 1
    mov byte [ffk_ost], 0FFh
    cmp byte [ffk_lamps], 0
    je .r
    mov bx, FFKN_FAN
    mov al, FFKQ_FAN
    call ffk_start
.r:
    ret

; -----------------------------------------------------------------------------
; ffk_chips - the 24 chips. A chip's pose 0 is the plate, with the chip in it,
; and pose 1 its empty socket. One knocked out is told in the image it goes in -
; the ball is on it, and its box is composed with the ball's - and the refill
; stands two up an image, a wave across the board: 24 copies in one image were a
; frame and a half on the VGA. Two compares when nothing changed
; -----------------------------------------------------------------------------
ffk_chips:
    mov ax, [ffs_drops]
    mov dx, [ffs_drops + 2]
    cmp ax, [ffk_shown]
    jne .walk
    cmp dx, [ffk_shown + 2]
    jne .walk
    ret
.walk:
    mov cx, FFK_STAND           ; CL = how many may still stand up
    xor si, si                  ; SI = the chip
.c:
    mov ax, si
    push cx
    call ffk_chipb              ; BX = its byte, AL = its bit
    pop cx
    mov ah, [ffs_drops + bx]
    xor ah, [ffk_shown + bx]
    test ah, al
    jz .n
    test [ffs_drops + bx], al
    mov ah, 1
    jz .set
    dec ah                      ; it stands again
    or cl, cl
    jz .n
    dec cl
.set:
    xor [ffk_shown + bx], al
    mov al, ah
    xor ah, ah
    mov bx, si
    shl bx, 1
    add bx, 2 * FFKS_CHIP
    push cx
    call ffe_setpose
    pop cx
.n:
    inc si
    cmp si, FFK_NCHIP
    jb .c
    ret

; -----------------------------------------------------------------------------
; ffk_boxes - the thirteen boxes every card has. Looked at while a list runs or
; when the state they read has changed
; -----------------------------------------------------------------------------
ffk_boxes:
    mov ax, [ffs_state]
    cmp al, [ffk_ost]
    je .same
    mov [ffk_ost], al
    mov byte [ffk_dirty], 1
    mov byte [ffk_kn], 0
    mov dx, [ffe_rate]          ; (nobody there: six seconds of it, and the
    shl dx, 1                   ; keys H, A, H, A go down by themselves)
    mov cx, dx
    shl dx, 1
    add dx, cx
    add dx, [ffk_t]
    mov [ffk_kt], dx
    mov si, [ffk_sq0 + 2 * FFKB_ANYKEY]
    or si, si
    jz .na
    cmp byte [si + 2], 0FFh     ; (the bar pressed is one picture: LAUNCH began
    je .na                      ; that list in the step that left the wait)
    mov word [ffk_sq + 2 * FFKB_ANYKEY], 0
.na:
    mov word [ffk_sq + 2 * FFKB_HEAD], 0
    cmp al, FFST_WAIT
    jne .nw
    cmp byte [ffk_lamps], 0     ; (the VGA's bar is a lamp)
    je .same
    mov bx, FFKB_ANYKEY
    mov al, FFKQ_ANYKEY
    call ffk_start
    jmp short .same
.nw:
    cmp al, FFST_DRIVE
    jne .same
    mov byte [ffk_dout], 0
    mov bx, FFKB_DISK
    mov al, FFKQ_DISK
    call ffk_start
    mov bx, FFKB_HEAD
    mov al, FFKQ_HEAD
    call ffk_start
.same:
    cmp byte [ffk_ost], FFST_DRIVE
    jne .nout
    cmp byte [ffk_dout], 0      ; the disk comes out in the hold's last 0.18 s
    jne .nout
    mov ax, 47
    mul word [ffe_rate]
    mov al, ah                  ; (x 47 / 256)
    mov ah, dl
    cmp [ffs_timer], ax
    ja .nout
    inc byte [ffk_dout]
    mov bx, FFKB_DISK
    mov al, FFKQ_DISKOUT
    call ffk_start
    mov word [ffk_sq + 2 * FFKB_HEAD], 0
.nout:
    cmp byte [ffk_ost], FFST_WAIT
    jne .nkey
    mov ax, [ffk_t]
    sub ax, [ffk_kt]
    js .nkey
    mov bl, [ffk_kn]
    inc byte [ffk_kn]
    mov dx, [ffe_rate]
    shr dx, 1
    shr dx, 1
    cmp bl, 3
    jb .k1
    mov byte [ffk_kn], 0        ; (four of them: and six seconds of nothing)
    mov dx, [ffe_rate]
    shl dx, 1
    mov ax, dx
    shl dx, 1
    add dx, ax
.k1:
    add [ffk_kt], dx
    and bx, 1
    add bx, FFKB_KEYH
    mov al, FFKQ_KEY
    call ffk_start
.nkey:
    mov ax, [ffs_kickback]      ; what the rest of them read
    shl ax, 1
    xor ax, [ffs_gate]
    shl ax, 1
    xor ax, [ffs_turbo]
    mov dl, [ffk_dirty]         ; 1: something began, or a state changed: all of
    cmp ax, [ffk_bsig]          ; them; FFK_RUNS: nothing did, and only a box with a
    mov [ffk_bsig], ax          ; list running can have another pose
    je .d
    mov dl, 1
.d:
    or dl, dl
    jnz .walk
    ret
.walk:
    mov [ffk_only], dl
    mov byte [ffk_dirty], 0
    xor bx, bx
.b:
    mov si, bx
    shl si, 1
    cmp word [ffk_sq + si], 0   ; (ffk_pose's own first test)
    jne .run
    cmp byte [ffk_only], FFK_RUNS
    je .n1
    jmp short .rest
.run:
    call ffk_pose
    jc .rest
    mov byte [ffk_dirty], FFK_RUNS ; (it is running: come again)
    jmp short .have
.rest:
    xor al, al
    cmp bl, FFKB_SWITCH
    jne .r1
    cmp word [ffs_kickback], 0
    jne .have
    mov al, 3                   ; (thrown)
    jmp short .have
.r1:
    cmp bl, FFKB_DOOR
    jne .r2
    cmp word [ffs_gate], 0
    jne .have
    inc ax                      ; (shut)
    jmp short .have
.r2:
    cmp bl, FFKB_DISK
    jne .r3
    cmp byte [ffk_ost], FFST_DRIVE
    jne .have
    cmp byte [ffk_dout], 0
    jne .have
    mov si, [ffk_play]
    mov al, [si + FFKY_SEAT]
    jmp short .have
.r3:
    cmp bl, FFKB_TURBO
    jne .have
    mov al, [ffs_turbo]
.have:
    push bx
    lea di, [bx + FFKS_BOX]
    xor ah, ah
    cmp al, [ffe_ptru + di]
    je .n
    call ffe_due
.n:
    pop bx
.n1:
    inc bx
    cmp bl, FFKB_N
    jb .b
    ret

; -----------------------------------------------------------------------------
; ffk_lampw - THE SMALL CARDS' LAMPS: [ffk_lit] made again when a word it reads
; has changed or a blink has turned, and those whose answer changed told
; -----------------------------------------------------------------------------
%macro FFK_SG 1
    rol ax, 1
    xor ax, [%1]
%endmacro
ffk_lampw:
    mov dx, [ffe_rate]          ; the blinks: 0.25 s on and off, and half that
    shr dx, 1
    shr dx, 1
    mov ax, [ffk_t]
    sub ax, [ffk_bt]
    cmp ax, dx
    jb .nb
    add [ffk_bt], dx
    cmp ax, [ffe_rate]
    jb .b1
    mov ax, [ffk_t]             ; (far behind: from now)
    mov [ffk_bt], ax
.b1:
    xor byte [ffk_b4], 1
    xor ax, ax
.nb:
    shr dx, 1                   ; (the quick one only when something has it:
    mov bl, [ffs_hot]           ; the lamps are worked out again when it turns)
    or bl, [ffk_opon]
    jnz .b8
    mov bx, [ffe_rate]          ; (the ball save's last two seconds)
    shl bx, 1
    dec bx
    mov cx, [ffs_save_t]
    dec cx
    cmp cx, bx
    jb .b8
    cmp word [ffs_mode], FFKP_RECALC
    je .b8
    cmp word [ffs_progs], 31
    je .b8
    cmp word [ffs_state], FFST_DRIVE
    je .b8
    mov ax, dx
.b8:
    cmp ax, dx
    mov al, 0
    adc al, al                  ; (the first half of it)
    mov [ffk_b8], al
    cmp byte [ffka_on], 0       ; ATTRACT'S SHOW: the lamps are as it has them, and
    je .rules                   ; the levels its leg's
    call ffk_lampl
    inc word [ffk_lsig]
    jmp .told
.rules:
    mov ax, [ffs_cards]
    FFK_SG ffs_cards + 2
    FFK_SG ffs_cards + 2
    FFK_SG ffs_cards + 4
    FFK_SG ffs_cards + 4
    FFK_SG ffs_cards + 6
    FFK_SG ffs_cards + 6
    FFK_SG ffs_cards + 8
    FFK_SG ffs_cards + 8
    FFK_SG ffs_parts
    FFK_SG ffs_parts
    FFK_SG ffs_lit
    FFK_SG ffs_mode
    FFK_SG ffs_progs
    FFK_SG ffs_dlit
    FFK_SG ffs_recalc
    FFK_SG ffs_state
    FFK_SG ffs_xlit
    FFK_SG ffs_hot
    FFK_SG ffs_turbo
    FFK_SG ffs_found
    FFK_SG ffk_b4               ; (and [ffk_b8])
    rol ax, 1
    xor al, [ffs_heat + 1]
    FFK_SG ffk_sq + 2 * FFKN_CARD ; (a lamp waits for its card, its part)
    FFK_SG ffk_sq + 2 * FFKN_PART
    rol ax, 1
    cmp word [ffs_save_t], 1
    sbb ax, 0
    call ffk_opmask             ; DL = the captive ball's steps
    rol ax, 1
    xor al, dl
    cmp ax, [ffk_lsig]
    mov [ffk_lsig], ax
    je .fan
    call ffk_lampv
.told:
    cmp byte [ffk_lamps], 0
    je .r
    mov si, ffk_lit             ; those whose answer changed
    mov di, ffk_litp
    mov cx, FFKL_FAN
.d:
    push ds
    pop es
    repe cmpsb
    je .fan
    mov al, [si - 1]
    mov [di - 1], al
    push cx
    push si
    push di
    mov di, si
    sub di, ffk_lit + 1 - FFKS_LAMP
    xor ah, ah
    call ffe_due
    pop di
    pop si
    pop cx
    or cx, cx
    jnz .d
.fan:
    cmp byte [ffk_lamps], 0
    je .r
    mov bx, FFKN_FAN
    call ffk_pose
    jc .r
    mov di, FFKS_LAMP + FFKL_FAN
    xor ah, ah
    push ax
    call ffe_inview             ; (out of the view it stands: told there, it was
    pop ax                      ; brought into the picture as the view came to it)
    jnc .r
    call ffe_due
.r:
    ret

; ffk_opmask - DL = the steps of the captive ball's shaft that are lit, a bit
; each: as high as it is now, or was - blinking - when it last went up. Clobbers
; BX, CX, SI
ffk_opmask:
    xor dx, dx
    mov cx, [ffs_pch]
    cmp cx, 600                 ; (the page's: off its rest)
    jbe .n
    inc dx
.n:
    mov bl, 2
    mov si, ffq + FFQ_PC_STEP
.s:
    cmp cx, [si]
    jb .hi
    or dl, bl
    shl bl, 1
    inc si
    inc si
    cmp bl, 32
    jb .s
.hi:
    cmp byte [ffk_opon], 0
    je .nb
    mov cx, [ffk_t]
    sub cx, [ffk_opt]
    js .on
    mov byte [ffk_opon], 0
    jmp short .nb
.on:
    cmp byte [ffk_b8], 0
    je .nb
    mov cl, [ffk_opk]
    mov bl, 1
    shl bl, cl
    or dl, bl
.nb:
    cmp word [ffs_mode], FFKP_BENCHMARK
    jne .r
    mov cx, [ffs_pc_best]       ; (BENCHMARK keeps the best of it)
    jcxz .r
    mov bx, 0FFFEh
    shl bx, cl
    not bx
    or dl, bl
.r:
    ret

; ffk_lampl - [ffk_lit]: a slot's three levels, five times, from the bottom. -> DI behind
; them, ES = DS. Clobbers AX, BX, CX, DL
ffk_lampl:
    push ds
    pop es
    mov di, ffk_lit
    xor bx, bx
.lv:
    mov ax, [ffs_cards + bx]
    cmp word [ffk_sq + 2 * FFKN_CARD], 0 ; (the card falling is not there yet)
    je .l0
    mov cl, [ffk_cardn]
    shl cl, 1
    cmp cl, bl
    jne .l0
    dec ax
.l0:
    mov cx, 3
.l1:
    dec ax
    mov dl, 0
    js .l2
    inc dx
.l2:
    mov [di], dl
    inc di
    loop .l1
    inc bx
    inc bx
    cmp bl, 10
    jb .lv
    ret

; ffk_lampv - [ffk_lit]: every lamp, lit or not (FFKL_*'s order; DL =
; ffk_opmask's). Clobbers everything but DS
ffk_lampv:
    push dx
    call ffk_lampl              ; LEVEL
    mov dx, [ffs_recalc]        ; WANT: the lit slot; in RECALC the five, and
    xor cx, cx                  ; steady once used
.w:
    xor al, al
    cmp word [ffs_mode], FFKP_RECALC
    jne .w1
    mov al, [ffk_b8]
    shr dx, 1
    jnc .w2
    mov al, 1
    jmp short .w2
.w1:
    cmp cx, [ffs_lit]
    jne .w2
    mov al, [ffk_b4]
.w2:
    stosb
    inc cx
    cmp cl, 5
    jb .w
    mov dx, [ffs_parts]         ; PARTS: as many as there are
    cmp word [ffk_sq + 2 * FFKN_PART], 0
    je .p0
    dec dx
.p0:
    mov cx, 9
.p:
    dec dx
    mov al, 0
    js .p1
    inc ax
.p1:
    stosb
    loop .p
    pop ax                      ; OP
    mov cx, 5
    call .bits
    mov ax, [ffs_progs]         ; PROG: run, or running
    mov cx, 5
    call .bits
    mov bx, [ffs_mode]
    dec bx
    cmp bx, 5
    jae .np
    mov al, [ffk_b4]
    mov [ffk_lit + FFKL_PROG + bx], al
.np:
    ; DRIVE, BOOT: the five programs done and the VIDEO card at its best, and
    ; the disk boots
    xor bl, bl                  ; BL = it is ready
    cmp word [ffs_progs], 31
    jne .nr
    cmp word [ffs_cards], 3
    jne .nr
    inc bx
.nr:
    mov al, [ffk_b8]
    or bl, bl
    jnz .dr
    cmp word [ffs_state], FFST_DRIVE
    je .dr
    xor al, al                  ; (the door does not matter: its top is open)
    cmp word [ffs_cards + 2 * FFKD_DISK], 3
    jne .d3
    inc ax
    jmp short .dr
.d3:
    cmp word [ffs_dlit], 0
    je .dr
    mov al, [ffk_b4]
.dr:
    stosb
    mov [ffk_lit + FFKL_DRIVEIN], al ; (its two arrows are one lamp)
    mov al, 1
    cmp word [ffs_mode], FFKP_BOOTED
    je .bt
    mov al, [ffk_b8]
    and al, bl
.bt:
    stosb
    mov ax, [ffs_heat]          ; HEAT: seven cells of it
    mov cx, 7
    mul cx
    div word [ffq + FFQ_HEAT_MAX]
    mov dx, ax
    mov ah, 1
    cmp word [ffs_hot], 0
    je .h
    mov ah, [ffk_b8]
.h:
    dec dx
    mov al, 0
    js .h1
    mov al, ah
.h1:
    stosb
    loop .h
    mov al, [ffk_b4]            ; EXTRA
    and al, [ffs_xlit]
    stosb
    xor al, al                  ; the 640K sign
    cmp word [ffs_cards + 2 * FFKD_MEMORY], 3
    je .sg
    cmp word [ffs_found], FFK_NCHIP
    jb .sg1
.sg:
    inc ax
.sg1:
    stosb
    mov ax, [ffs_save_t]        ; the ball save: blinking at its end
    or ax, ax
    jz .sv
    mov dx, [ffe_rate]
    shl dx, 1
    cmp ax, dx
    mov al, 1
    ja .sv
    mov al, [ffk_b8]
.sv:
    stosb
    ret
.bits:                          ; CX bits of AX, low first, a byte each
    mov bl, al
    and bl, 1
    mov [di], bl
    inc di
    shr ax, 1
    loop .bits
    ret

; ffk_haltop - HALT: HLT goes on and off by the MODEL's clock, 140 ms each, and
; the four steps under it stay lit
ffk_haltop:
    inc word [ffk_lsig]         ; (and the lamps are worked out again after it)
    mov ax, [ffs_t]
    xor dx, dx
    mov cx, [ffe_rate]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    div cx
    and ax, 1
    mov [ffk_lit + FFKL_OP + 4], al
    cmp byte [ffk_lamps], 0     ; (the VGA's are colours: ffk_colours)
    je .r
    mov di, FFKS_LAMP + FFKL_OP + 4
.l:
    mov [ffk_litp + di - FFKS_LAMP], al
    push di
    call ffe_due
    pop di
    mov ax, 1
    dec di
    cmp di, FFKS_LAMP + FFKL_OP
    jae .l
.r:
    ret

; -----------------------------------------------------------------------------
; ffk_loosew - THE LOOSE THINGS: where each is to be, told to the module when it
; is not what was last told, by FFV_LOOSE: ffk_loose5 the captive ball,
; ffk_loosew one of the four others (a cell made is 20k to 40k clocks)
; -----------------------------------------------------------------------------
ffk_loose5:
    mov ax, [ffs_pch]
    cmp ax, [ffk_pcl]
    jne .go
    cmp word [ffk_lp + 2 * FFKO_PC], 0FFh ; (told where it lies: nothing)
    jne .r
.go:
    mov [ffk_pcl], ax
    call ffk_pcat
    mov bx, FFKO_PC
    jmp ffk_tell
.r:
    ret

ffk_loosew:
    mov cx, 4
.s:
    mov bl, [ffk_lnext]         ; (in turn: none keeps the others waiting)
    inc bx
    and bx, 3
    mov [ffk_lnext], bl
    push cx
    push bx
    shl bx, 1
    call [ffk_lwho + bx]
    pop bx
    call ffk_tell
    pop cx
    jc .r                       ; (told: that is this image's)
    loop .s
.r:
    ret
ffk_lwho:   dw ffk_bugpl, ffk_cardpl, ffk_partpl, ffk_chippl

; ffk_tell - slot BX is to show picture DX (0FFh: away) at x CX, line SI. CF = 1:
; the module was told
ffk_tell:
    mov di, bx
    shl di, 1
    cmp dx, [ffk_lp + di]
    jne .chg
    cmp dx, 0FFh
    je .no
    cmp cx, [ffk_lx + di]
    jne .chg
    cmp si, [ffk_ll + di]
    je .no
.chg:
    cmp dx, 0FFh                ; out of the view, there and here: it waits
    je .old
    mov ax, si
    call .near
    jc .do
.old:
    cmp word [ffk_lp + di], 0FFh
    je .no
    mov ax, [ffk_ll + di]
    call .near
    jnc .no
.do:
    mov [ffk_lp + di], dx
    mov [ffk_lx + di], cx
    mov [ffk_ll + di], si
    mov byte [ffk_busy], FFPL_BUSY
    mov ax, FFV_LOOSE * 256
    mov al, bl
..@ffe_t_loose0:
    FFE_VCALL FFV_POSE
..@ffe_t_loose1:
    stc
    ret
.no:
    clc
    ret
.near:                          ; CF = 1: line AX is within FFK_NEAR of the view
    push bx
    mov bx, [ffe_l + FFL_DESC]
    sub ax, [ffe_cam]
    add ax, FFK_NEAR
    mov bx, [bx + FFP_VIEW]
    add bx, 2 * FFK_NEAR
    cmp ax, bx
    pop bx
    ret

; the five: DX, CX, SI as ffk_tell has them. Clobber AX, BX, DI
ffk_pcat:                       ; the captive ball: rolling as it goes up
    mov si, ffo + FFO_PC
    mov ax, [si + 4]
    mov dx, [si + 6]
    sub ax, [ffs_pch]
    sbb dx, 0
    mov al, ah
    mov ah, dl                  ; (whole units)
    mov bx, [ffe_l + FFL_DESC]
    call ffe_yline
    mov si, ax
    mov al, [ffs_pch + 1]       ; the frame: a turn is 50 units
    mov ah, 82
    mul ah
    mov bl, ah
    and bx, 15
    mov di, [ffk_play]
    mov dl, [di + bx + FFKY_PCFR]
    xor dh, dh
    add dx, FFLX_BALL
    mov cx, [di + FFKY_PCX]
    ret
ffk_bugpl:
    mov bx, FFKN_BUG
    call ffk_pose
    jc .on
    mov dl, al                  ; caught: where it was
    xor dh, dh
    mov al, [ffk_bugat]
    xor cx, cx
    call .find
    jmp short .xy
.on:
    mov dx, 0FFh
    cmp word [ffs_bug_on], 0
    je .r
    mov al, [ffs_bug_i]
    xor cx, cx                  ; CX = the way on: 0, a third, two
    cmp word [ffs_cards], 2
    jb .old
    mov bx, [ffq + FFQ_BUG_T]
    cmp word [ffs_mode], FFKP_DEBUG
    jne .t
    shr bx, 1
.t:
    shr bx, 1                   ; (in the last quarter of its time)
    shr bx, 1
    cmp [ffs_bug_t], bx
    ja .got
    mov cl, 5
    shr bx, 1
    cmp [ffs_bug_t], bx
    ja .got
    mov cl, 10
.got:
    call .find
    mov dl, [di]
    xor dh, dh
    jmp short .xy
.old:
    call .find                  ; (MONO, CGA: from place to place, its legs in
    mov dl, [di]                ; turn)
    xor dh, dh
    cmp dl, FFKX_SQUASH
    jae .xy
    mov al, [ffs_bug_i]
    and al, 1
    add dl, al
.xy:
    mov cx, [di + 1]
    mov si, [di + 3]
.r:
    ret
.find:                          ; DI = place AL, CX on
    mov ah, 15
    mul ah
    mov di, ax
    add di, cx
    add di, [ffk_play]
    add di, FFKY_BUG
    ret
ffk_cardpl:
    mov bx, FFKN_CARD
    call ffk_pose
    mov dx, 0FFh
    jc .r
    mov bl, al
    cmp al, 2
    jb .y
    mov bl, [ffk_cardl]         ; (its level's lamp: two lines past it, at it)
    dec bx
    shl bl, 1
    add bl, al
.y:
    xor bh, bh
    shl bx, 1
    mov di, [ffk_play]
    mov si, [di + bx + FFKY_CARDY]
    mov dl, [ffk_cardn]
    mov bl, dl
    shl bl, 1
    mov cx, [di + bx + FFKY_CARDX]
    add dx, FFKX_CARD
.r:
    ret
ffk_partpl:
    mov bx, FFKN_PART
    call ffk_pose
    mov dx, 0FFh
    jc .r
    mov bl, al
    xor bh, bh
    shr al, 1                   ; (the third is the spark)
    mov dl, al
    add dl, FFKX_PART
    shl bx, 1
    mov di, [ffk_play]
    mov si, [di + bx + FFKY_PARTY]
    mov bl, [ffk_partn]
    dec bx
    shl bx, 1
    mov cx, [di + bx + FFKY_PARTX]
.r:
    ret
ffk_chippl:
    mov bx, FFKN_CHIP
    call ffk_pose
    mov dx, 0FFh
    jc .r
    cmp al, 1
    jne .p
    cmp word [ffk_chipv], 0
    jle .p
    inc ax
.p:
    mov dl, al
    add dl, FFKX_CHIP
    mov bl, [ffk_chipn]
    test bl, 1
    jz .e
    add dl, FFKX_ODD
.e:
    mov di, [ffk_play]
    push bx
    and bx, 7
    shl bx, 1
    mov cx, [di + bx + FFKY_CHIPX]
    pop ax
    shr al, 1
    shr al, 1
    and ax, 6                   ; (2 x its row)
    mov bx, ax
    mov si, [di + bx + FFKY_CHIPY]
.r:
    ret

; ffa_init's: every chip is on the plate, nothing loose has been told
ffk_vinit:
%ifdef FF_TEST
    mov word [ffe_tlist], ffk_tlist
%endif
    push ds
    pop es
    mov word [ffk_shown], 0FFFFh
    mov word [ffk_shown + 2], FFK_ALLHI
    mov di, ffk_lp
    mov cx, FFKO_N
    mov ax, 0FFh
    rep stosw
    mov si, [ffe_l + FFL_FLIP]
    mov bx, [si + FFJ_FLS]
    mov bx, [si + bx + FFBK_PLAY]
    add bx, si
    mov [ffk_play], bx
    xor ax, ax
    cmp word [si + FFJ_NSPR], FFKS_LAMP
    jbe .v
    inc ax
.v:
    mov [ffk_lamps], al
    mov byte [ffk_pl + FFPL_LOOK], 0FFh
    mov byte [ffk_pl + FFPL_HIT], 0
    mov byte [ffk_skinw], 0
    mov word [ffk_csig], 0
    mov word [ffk_cq + 2], 0FFFFh
    mov di, ffk_litp            ; (every lamp is dark on the plate)
    mov cx, FFKL_N
    xor al, al
    rep stosb
    ret

ffk_shown:  dw 0FFFFh, FFK_ALLHI ; the chips as the glass has them
ffk_play:   dw 0                ; FFKY_*, here
ffk_t:      dw 0                ; the props' clock, and the model's when it was
ffk_rem:    dw 0, 0             ; (ffk_real's: the props', the displays')
ffk_was:    dw 0                ; last looked at
ffk_sq:     times FFKN_N dw 0   ; a play list: where it is (0: it is not
ffk_sq0:    times FFKN_N dw 0   ; running), its top, when the pose ends
ffk_se:     times FFKN_N dw 0
ffk_kt:     dw 0                ; the keys nobody presses: the next, and which
ffk_opt:    dw 0
ffk_bt:     dw 0
ffk_bsig:   dw 0FFFFh
ffk_busy:   db 0                ; FFPL_BUSY: this image has much to do
ffk_cwait:  db 0                ; ...and those running that had
ffk_lsig:   dw 0
ffk_chipv:  dw 0
ffk_hitt:   dw 0                ; when the ball was last struck
ffk_pcl:    dw 0                ; the captive ball's height as it was last told
ffk_lp:     times FFKO_N dw 0FFh ; the loose things, as the module was told
ffk_lx:     times FFKO_N dw 0
ffk_ll:     times FFKO_N dw 0
ffk_b4:     db 0                ; the blinks (a word: the lamps' signature)
ffk_b8:     db 0
ffk_kn:     db 0
ffk_ost:    db 0FFh             ; the state as the boxes last had it
ffk_dout:   db 0
ffk_dirty:  db 0                ; the boxes are to be looked at: 1, or FFK_RUNS
ffk_only:   db 0                ; ...as this walk was asked
ffk_skinw:  db 0                ; the ball as the module was last told
ffk_lamps:  db 0                ; this card's lamps are boxes
ffk_fposed: db 0
ffk_lwait:  db 0
ffk_turn:   db 0
ffk_lnow:   db 0
ffk_lnext:  db 0
ffk_bugat:  db 0
ffk_cardn:  db 0
ffk_cardl:  db 0
ffk_partn:  db 0
ffk_chipn:  db 0
ffk_opk:    db 0
ffk_opon:   db 0
ffk_lit:    times FFKL_N db 0
ffk_litp:   times FFKL_N db 0
