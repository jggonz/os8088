; =============================================================================
; os8088 - apps/flipper/ffescp.inc - ESCAPEMENT's half of the frame: its props and lamps
; (ffescv.inc), where the ball is drawn and whether, whether it moves.
; =============================================================================
%include "ffescv.inc"

; ffe_ride - THE PLUNGER'S POSE, and the ball that lies on it (FLIPPER-SPEC 114.8; esc/ROUND7.md,
; 9): it is drawn as much lower as the cup is, [ffe_bcy]. The camera has read the model's
; line; the model's ball does not move. Clobbers AX, BX, CX, DX
FFZ_PLUP    equ 7               ; past its rest: let go
ffe_ride:
%ifdef FF_TEST
    mov ax, [ffe_bcy]           ; (the line the camera was given, for its log)
    mov [ffe_bmy], ax
%endif
    cmp word [ffs_state], FFST_WAIT
    jne .go
    mov ax, [ffs_charge]        ; the sixths of a pull, begun
    mov cx, 6
    mul cx
    mov cx, [ffq + FFQ_PULL_MAX]
    add ax, cx
    dec ax
    div cx
    mov [ffz_plp], al
    mov bx, [ffe_l + FFL_FLIP]
    add ax, [bx + FFJ_PLDY]
    add bx, ax
    mov al, [bx]
    xor ah, ah
    add [ffe_bcy], ax
    ret
.go:
    xor bx, bx
    call ffz_jump
    jc .p
    mov bl, FFZ_PLUP
    cmp ax, [ffz_d + FFZD_7]
    jb .p
    mov bl, 1                   ; (back a little under its place, after a long pull)
    or cx, cx
    jz .p
    dec bx
.p:
    mov [ffz_plp], bl
    ret

; ffz_jump - CF = 0: the plunger was let go AX steps ago and is not at rest yet. A pull of a
; third or less is over twice as soon: CX = 1, AX twice the steps. Clobbers DX
ffz_jump:
    cmp word [ffs_state], FFST_CARRY
    jne .no
    cmp word [ffs_path], 0      ; (the mouse's run)
    jne .no
    mov ax, [ffs_charge]
    mov dx, ax
    shl ax, 1
    add dx, ax
    mov ax, [ffs_t]
    sub ax, [ffz_lt]
    xor cx, cx
    cmp dx, [ffq + FFQ_PULL_MAX]
    ja .l
    inc cx
    shl ax, 1
.l:
    cmp ax, [ffz_d + FFZD_10]
    cmc
    ret
.no:
    stc
    ret

; ffz_where - WHERE THE BALL IS TO BE DRAWN, and whether: SI = a pair of dwords,
; [ffe_hide]. It is seen in the shaft, on the rail, thrown over the clock, going back; not
; in the music box, under the machine, or lost
ffz_where:
    mov si, ffs_x
    mov al, [ffs_state]
    cmp al, FFST_FREEZE
    jne .st
    mov al, [ffs_fz_st]
.st:
    ; A BALL THE MUSIC BOX HAS THROWN OUT falls into the view, which waits for it: the first
    ; 0.8 s (esc/ROUND7.md, 7.1)
    mov bx, [ffq + FFQ_SONG_T]
    sub bx, 8
    sub bx, [ffs_song_t]        ; (CF = 1: more than that of the song is left)
    sbb bx, bx
    mov [ffe_camst], bx
    mov ah, 1
    cmp al, FFST_BOX
    je .hid
    cmp al, FFST_OVER
    je .hid
    cmp al, FFST_DRAINED
    je .hid
    cmp al, FFST_CARRY
    jne .seen
    cmp word [ffs_path], 0
    jne .hid
.seen:
    xor ah, ah
.hid:
    mov [ffe_hide], ah
    ; A BALL THAT IS LOOSE is on the floor, and is drawn under the rail, her head and the
    ; roof of the cuckoo's house (FLIPPER-SPEC 114); one that rides, or is carried, is not
    ; under anything. (Nothing else reads the level: the table has one map, and
    ; ffz_loose, ffp_held put it back before the ball is moved)
    xor ah, ah
    cmp al, FFST_PLAY
    je .lev
    inc ah
    cmp al, FFST_BACK           ; (going back, as it was when the place was kept)
    jne .lev
    mov bx, [ffs_rh]
    shl bx, 1
    shl bx, 1
    cmp word [ffs_ring + bx + 2], FFZ_ONRAIL
    jae .lev
    dec ah
.lev:
    mov [ffs_level], ah
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jnz .r
    ; THE RING CARDS draw no ball further right than x = 307 (a stored row is six
    ; bytes, whole in the line: ff6845.inc), and the shaft bends out to 308
    mov ax, [ffs_x + 1]
    cmp ax, 308
    jb .r
    push ds
    pop es
    mov di, ffz_dr
    mov cx, 4
    rep movsw
    mov si, ffz_dr
    mov word [si + 1], 307
.r:
    ret

ffe_held:                       ; -> CL = 1: no ball moves; 2: one does, or the view, and a
    xor cx, cx                  ; clip may play - so the frame's reserve is whole. Keeps AX
    cmp byte [ffe_attr], 0      ; (the engine has the clip a step asked for in it), BX, DX
    jne .r                      ; (attract: a view that pans is as good as a ball)
    cmp word [ffs_state], FFST_PLAY
    je .r
    cmp word [ffs_state], FFST_RAIL
    je .r
    inc cx
    cmp word [ffs_state], FFST_BACK
    je .two
    cmp byte [ffz_plp], 0       ; (it lies on a plunger that is drawn, or has jumped)
    jne .two
    push ax
    mov ax, [ffe_cam]
    cmp ax, [ffe_shown]
    pop ax
    je .r
.two:
    inc cx
.r:
    ret

; =============================================================================
; THE VIEW, when the ball is not loose (FLIPPER-SPEC 114.4; the web page's look_(),
; plans/floppy-flipper/web/tables/escapement/table.js)
; =============================================================================
; ffz_ahead - DI = the line the ball is on, or - carried, in the music box - will come out
; on; AL = what it is doing, or was when the table stopped. BX = the card's FFC_DESC.
; Clobbers AH, CX, DX
ffz_ahead:
    mov al, [ffs_state]
    cmp al, FFST_FREEZE
    jne .st
    mov al, [ffs_fz_st]
.st:
    push si
    push ax
    mov si, ffo + FFO_DRAWER + 5 ; (a place's y, whole units)
    cmp al, FFST_BOX
    je .at
    cmp al, FFST_CARRY
    jne .r
    mov si, [ffe_l + FFL_PROPS]
    add si, FFO_LAUNCHP + 8 * 8 + 5
    cmp word [ffs_path], 0
    je .at
    add si, FFO_UNDERP + 5 * 8 - FFO_LAUNCHP - 8 * 8
.at:
    mov ax, [si]
    call ffe_yline
    mov di, ax
.r:
    pop ax
    pop si
    ret

; ffz_clippl - FFTH_CLIPPL, a clip's camera: a display, and that line beside it. Keeps BX, DI
ffz_clippl:
    call ffz_jump               ; (the launch's clip is up as the plunger jumps: the
    cmc                         ; ordinary camera, which stands for it)
    jc .r
    push di
    push bx
    mov bx, [ffe_l + FFL_DESC]
    mov di, [ffe_bcy]
    call ffz_ahead
    mov [ffe_ctp], di
    mov word [ffe_ctn], 2
    pop bx
    pop di
    clc
.r:
    ret

; ffz_view - [ffe_camh]: DI = the ball's line, BX = the card's FFC_DESC, SI = its speeds.
;   riding, going back   CF = 1, AX = its speed down: it is followed as a loose one is
;   in the cup           its line
;   in the shaft, lost   the view stands on the lower display, its name over it
;   stopped, carried     where it will come out, and the nearest display, whole - a clip is on
;                        it - while there is time to be back for the ball
;   let go in the lane   stands till the plunger is at rest (FLIPPER-SPEC 114.8)
;   in the box           the box, its lamps and the lower display's first 12 rows, from when
;                        it takes the ball: the lid's clip and the songs' pages are made for
;                        those (esc/ROUND7.md, 7). A stop that lies over it has its display
;                        whole
; Keeps BX, SI
ffz_view:
    call ffz_jump               ; THE PLUNGER JUMPS: the view stands for it
    jc .nj
    mov di, [ffe_cam]
    add di, [bx + FFP_ZT]
    clc
    ret
.nj:
    mov al, [ffs_state]
    cmp al, FFST_RAIL
    je .rail
    cmp al, FFST_BACK
    je .back
    cmp al, FFST_CATCH
    je .no
    cmp al, FFST_WAIT
    je .foot
    cmp al, FFST_DRAINED
    je .foot
    cmp al, FFST_OVER
    je .foot
    call ffz_ahead
    mov dx, [ffs_timer]         ; DX = the steps till the ball is let go
    mov al, [ffs_state]
    cmp al, FFST_CARRY
    je .legs
    cmp al, FFST_FREEZE
    jne .near
    cmp byte [ffs_fz_st], FFST_BOX ; (the box's own hold is still to come)
    jne .near
    add dx, [ffs_fz_t]
    jmp short .near
.legs:                          ; (this leg's and the later ones')
    push si
    mov cx, FFQ_UNDER_LEGS - FFQ_LAUNCH_LEGS
    mov si, FFQ_LAUNCH_LEGS
    cmp word [ffs_path], 0
    je .l0
    mov cx, 5 * FFZ_LEGSZ
    mov si, FFQ_UNDER_LEGS
.l0:
    add si, [ffe_l + FFL_KONST] ; (behind what the engine copies: ffesca.inc)
    add cx, si                  ; CX = the last one's end
    mov ax, FFZ_LEGSZ
    mul byte [ffs_leg]
    add si, ax
    mov dx, [ffs_legn]
.l1:
    add si, FFZ_LEGSZ
    cmp si, cx
    jae .l2
    add dx, [si]
    jmp short .l1
.l2:
    pop si
    jmp short .near
.no:
    clc
    ret
.back:
    mov ax, [ffz_dy]            ; (16.8 a step: ffs_vy's 8.8)
    stc
    ret
.rail:
    push bx
    mov bx, [ffs_seg]
    mov cl, 4
    shl bx, cl
%if FFZS_UY != 10
 %error "ffz_view has a segment in sixteen bytes"
%endif
    add bx, [ffe_l + FFL_PROPS]
    mov ax, [ffs_v]             ; (5.11 up the rail, by the way up it is, 1.14: 8.8)
    imul word [bx + FFO_SEGS + FFZS_UY]
    pop bx
    mov cl, 1                   ; DX:AX >> 17
    sar dx, cl
    mov ax, dx
    stc
    ret
.foot:
    mov ax, [bx + FFP_DISP + 6]
    sub ax, [bx + FFP_ART]
    sub ax, [bx + FFP_ART]
    dec ax
    dec ax
    jmp .to
.near:
    mov [ffz_vl], dx
    cmp byte [ffs_state], FFST_BOX ; (the box itself, not a stop that lies over it)
    jne .near1
    mov ax, [bx + FFP_DLINES]   ; IN THE BOX: half of the display is in the view, and what
    shr ax, 1                   ; is over it (12 rows of dots; to a whole row of the card's)
    add ax, [bx + FFP_DISP + 6]
    sub ax, [bx + FFP_VIEW]
    add ax, [bx + FFP_ROWL]
    dec ax
    jmp .to
.near1:
    push si
    mov word [ffz_vo], 7FFFh
    lea si, [bx + FFP_DISP + 2]
    mov cx, 2
.d:
    mov ax, [si]                ; DX = the first line that has it whole
    mov dx, ax
    add dx, [bx + FFP_DLINES]
    add dx, [bx + FFP_ART]
    sub dx, [bx + FFP_VIEW]
    cmp di, ax                  ; the ball over it: that one; under it: the last
    jl .q
    sub ax, [bx + FFP_ART]
    cmp ax, [bx + FFP_MAXLINE]
    jle .q1
    mov ax, [bx + FFP_MAXLINE]
.q1:
    cmp ax, dx
    jge .q2
.q:
    mov ax, dx
.q2:
    or ax, ax
    jns .q3
    xor ax, ax
.q3:
    mov dx, di                  ; DX = how far the ball's own view is from it
    sub dx, ax
    cmp dx, [bx + FFP_ZB]
    jg .o2
    sub dx, [bx + FFP_ZT]
    neg dx
    jns .o3
    xor dx, dx
    jmp short .o3
.o2:
    sub dx, [bx + FFP_ZB]
.o3:
    cmp dx, [ffz_vo]
    jae .n
    mov [ffz_vo], dx
    mov [ffz_vq], ax
.n:
    add si, 4
    loop .d
    pop si
    mov ax, di                  ; the ball in the same view, or time to come back:
    sub ax, [ffz_vq]
    cmp ax, [bx + FFP_SHOW]
    jl .t
    add ax, [bx + FFP_SHOW]
    cmp ax, [bx + FFP_VIEW]
    jl .go
.t:
    mov ax, [ffz_vo]
    xor dx, dx                  ; (the steps the view takes to come so far, and six images)
    div word [si + FFPC_DN]
    add ax, 6
    mul word [ffq + FFQ_STEPS]
    cmp ax, [ffz_vl]
    jae .no
.go:
    mov ax, [ffz_vq]
.to:                            ; DI so that the camera's rule goes to line AX, whichever
    mov cx, [bx + FFP_ROWL]     ; side of it the view is
    dec cx
    not cx
    and ax, cx
    mov di, [bx + FFP_ZT]
    cmp ax, [ffe_cam]
    jle .z
    mov di, [bx + FFP_ZB]
.z:
    add di, ax
    clc
    ret
