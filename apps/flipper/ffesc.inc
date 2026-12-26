; =============================================================================
; os8088 - apps/flipper/ffesc.inc - ESCAPEMENT's OWN PHYSICS: a line-for-line port of
; docs/plans/floppy-flipper/esc/esim.py (FLIPPER-SPEC 113). Part of the table's
; own code (ffesc.asm): its step, its held states, the rail, the round things, time
; turned back, its reset.
;
; esim.py is the SPECIFICATION and this file is held to its NUMBERS by
; tests/flipper/ffs2.py: every value of the model's snapshot and its events, after every
; step, no tolerance. One routine a method of ESim and one variable a field, ffp_ and
; ffs_ in front; what has no method of its own is ffz_. Shared, and in ffphys.inc: move,
; bounce, flipper_hit, flippers_move, clamp, region, dir64, the front of cell. The
; rules are ffescr.inc (ffp_rules).
;
; WHAT IS SKIPPED, and why the answer is the model's all the same (FLIPPER-SPEC 12.5,
; 73.3):
;   the bands      a band is its flippers' boxes in whole units (ffp_setup's, a unit
;                  generous) and the exact test is ffp_flipper_hit's
;   the pinch      a ball where the move found a free cell, not moved since, and the
;   and the region is not looked up again ([ffp_clean], [ffp_ckey])
;   the clamp      not made again when nothing touched the velocity
;   the latch,     looked at in their own rows alone, between the board's own columns,
;   the mice       and not at all while the one is open and the others caught
;                  (ffz_rows)
; =============================================================================

%define FS_SOFT ffz_soft
%define FS_NOSIDES ffz_nosides
%define FS_BAND ffz_band
%define FS_BL ffz_bl
%define FS_BH ffz_bh
%define FS_R ffz_r
%include "ffstep.inc"

; ffz_rows - which cells a fast move must leave to ffp_move ([ffp_sg0], [ffp_sg1],
; [ffp_sb1]): by [ffs_drops] and [ffs_gate]. Keeps every register
ffz_rows:
    push ax
    xor ax, ax
    mov [ffp_sg1], ax
    mov [ffp_sb1], ax
    cmp [ffs_drops], ax
    je .g
    mov ax, [ffo + FFO_GATE + FFH_CX0]
    mov [ffp_sg0], ax
    add ax, [ffo + FFO_GATE + FFH_CW]
    mov [ffp_sg1], ax
.g:
    cmp word [ffs_gate], 0
    jne .r
    mov ax, [ffo + FFO_BANK + 4]
    mov [ffp_sb1], ax
.r:
    pop ax
    ret

; -----------------------------------------------------------------------------
; ffz_cell - the end of ESim.cell: cell SI, DI is free in the map. -> AL = the latch's
; byte when it is shut, or a mouse's that is out ([ffs_hitdrop] = which), or 0. ZF by it
; -----------------------------------------------------------------------------
ffz_cell:
    cmp word [ffs_gate], 0
    jne .mice
    mov bx, ffo + FFO_LATCH
    call ffp_patch
    jnz .r
.mice:
    cmp word [ffs_drops], 0
    je .zero
    mov cx, si                  ; CX = the column in the board's box
    sub cx, [ffo + FFO_GATE + FFH_CX0]
    cmp cx, [ffo + FFO_MOUSE + FFH_CW]
    jae .zero
    xor bx, bx
.i:
    mov ax, di
    sub ax, [ffo + FFO_MOUSEY + bx]
    cmp ax, [ffo + FFO_MOUSE + FFH_CH]
    jae .n
    push ax
    mov al, [ffz_bit + bx]
    test [ffs_drops], al
    pop ax
    jz .n
    push bx
    mul byte [ffo + FFO_MOUSE + FFH_CW]
    mov bx, ax
    add bx, cx
    add bx, [ffo + FFO_MOUSE + FFH_BLOB]
    add bx, [ffe_l + FFL_PROPS]
    mov al, [bx]
    pop bx
    or al, al
    jz .n
    shr bx, 1
    mov [ffs_hitdrop], bx
    or al, al                   ; (ZF is the byte's, not the mouse's number's)
.r:
    ret
.n:
    inc bx
    inc bx
    cmp bl, 6
    jb .i
.zero:
    xor al, al
    ret
ffz_bit:    dw 1, 2, 4

; ffz_dropq - AL = a mouse (0..2): ZF = 0 when it is out. ffz_dropdn - it is caught.
; Both keep every register
ffz_dropq:
    push bx
    push ax
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov al, [ffz_bit + bx]
    test [ffs_drops], al
    pop ax
    pop bx
    ret
ffz_dropdn:
    push bx
    push ax
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov al, [ffz_bit + bx]
    not al
    and [ffs_drops], al
    pop ax
    pop bx
    jmp ffz_rows

; ffz_soft - ESim.soft_touch(): touched, a mouse is caught, however gently. Clobbers AX
ffz_soft:
    mov ax, [ffs_hitdrop]
    or ax, ax
    js .r
    call ffz_dropq
    jz .r
    call ffz_dropdn
    FP_EMIT FFEV_DROP, al
.r:
    ret

; ffz_put - the ball at the pair of dwords at SI. Clobbers CX, SI, DI, ES
ffz_put:
    push ds
    pop es
    mov di, ffs_x
    mov cx, 4
    rep movsw
    ret

; ffz_nosides - no side of any flipper, no band. Clobbers AX
ffz_nosides:
    xor ax, ax
    mov [ffz_band], al
    mov [ffs_fside], ax
    mov [ffs_fside + 2], ax
    mov [ffs_fside + 4], ax
    mov [ffs_fside + 6], ax
    mov byte [ffp_fsz], 1
    ret

; -----------------------------------------------------------------------------
; ffz_loose - ESim.loose(x, y, vx, vy): AX = vx, DX = vy, the place is [ffs_x] already.
; Keeps SI, DI
; -----------------------------------------------------------------------------
ffz_loose:
    mov [ffs_vx], ax
    mov [ffs_vy], dx
    xor ax, ax
    mov [ffs_state], ax
%if FFST_PLAY != 0 || FFZC_NONE != 0
 %error "ffz_loose stores one 0"
%endif
    mov [ffs_clip], ax
    mov [ffs_level], ax         ; (ffz_where's)
    mov [ffs_reg], ax
    mov word [ffp_rkey], 0FFFEh
    jmp short ffz_nosides

; ffp_serve - ESim.serve()
ffp_serve:
    mov si, ffo + FFO_WAIT
    call ffz_put
    xor ax, ax
    xor dx, dx
    call ffz_loose
    mov word [ffs_state], FFST_WAIT
    mov [ffs_charge], ax
    mov [ffs_rn], ax
    FP_EMIT FFEV_SERVE
    ret

; ffz_path - SI = the path's points, BX = its legs, DX = how many: by [ffs_path]
ffz_path:
    mov si, [ffe_l + FFL_PROPS]
    mov bx, [ffe_l + FFL_KONST]
    mov dx, 5
    cmp word [ffs_path], 0
    jne .u
    add si, FFO_LAUNCHP
    add bx, FFQ_LAUNCH_LEGS
    mov dl, 8
    ret
.u:
    add si, FFO_UNDERP
    add bx, FFQ_UNDER_LEGS
    ret

; ffp_carry - ESim.carry(path, clip): AX = the path (0 the launch, 1 under), CX = the clip
ffp_carry:
    mov [ffs_path], ax
    mov [ffs_clip], cx
    xor ax, ax
    mov [ffs_leg], ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_CARRY
    call ffz_path
    mov ax, [bx]
    mov [ffs_legn], ax
    jmp ffz_put

; ffp_freeze - ESim.freeze(steps, clip): AX = the steps, CX = the clip. The table stops,
; whatever the ball is doing; then it goes on with that. Two at once: the longer stands
ffp_freeze:
    cmp word [ffs_state], FFST_FREEZE
    je .two
    mov dx, [ffs_state]
    mov [ffs_fz_st], dx
    mov dx, [ffs_timer]
    mov [ffs_fz_t], dx
    mov dx, [ffs_clip]
    mov [ffs_fz_clip], dx
    mov word [ffs_state], FFST_FREEZE
    jmp short .set
.two:
    cmp [ffs_timer], ax
    jge .r
.set:
    mov [ffs_timer], ax
    mov [ffs_clip], cx
.r:
    ret

; =============================================================================
; ffp_held - ESim.held(keys): a step of a ball that is not loose and not riding
; =============================================================================
ffp_held:
    mov al, [ffs_state]
    cmp al, FFST_CARRY
    jne .ncar
    call ffz_path
    mov cx, [ffs_leg]           ; BX = its leg
    mov ax, FFZ_LEGSZ
    mul cl
    add bx, ax
    dec word [ffs_legn]
    jz .cend
    mov ax, [bx + 2]
    cwd
    add [ffs_x], ax
    adc [ffs_x + 2], dx
    mov ax, [bx + 4]
    cwd
    add [ffs_y], ax
    adc [ffs_y + 2], dx
    ret
.cend:                          ; the leg's end is the path's point
    inc cx
    mov [ffs_leg], cx
    mov ax, cx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add si, ax
    push cx
    call ffz_put
    call ffz_path               ; (DX: how many legs)
    pop cx
    cmp cx, dx
    jae .last
    mov ax, FFZ_LEGSZ
    mul cl
    add bx, ax
    mov ax, [bx]
    mov [ffs_legn], ax
    ret
.last:
    cmp word [ffs_path], 0
    je .thrown
    mov ax, [ffq + FFQ_POPUP_V]
    xor dx, dx
    call ffz_loose
    FP_EMIT FFEV_POPUP
    ret
.thrown:                        ; out over the clock: as hard as it was wound
    mov ax, [ffs_charge]
    mul word [ffq + FFQ_PULL_K]
    mov al, ah
    mov ah, dl
    add ax, [ffq + FFQ_LAUNCH_V]
    neg ax
    mov dx, [ffq + FFQ_LAUNCH_VY]
    jmp ffz_loose
.ncar:
    cmp al, FFST_WAIT
    jne .nwait
    test byte [ffs_keys], FFI_LEFT | FFI_RIGHT | FFI_PLUNGE
    jz .letgo
    mov ax, [ffs_charge]
    cmp ax, [ffq + FFQ_PULL_MAX]
    jae .r
    inc word [ffs_charge]
.r:
    ret
.letgo:
    cmp word [ffs_charge], 0
    je .r
    mov cx, FFZC_WOUND
    cmp word [ffs_ball], 1
    jne .w1
    cmp word [ffs_saved], 0
    jne .w1
    mov cx, FFZC_STOPPED
.w1:
    xor ax, ax
    call ffp_carry
    xor ax, ax
    cmp word [ffs_saved], ax
    jne .w2
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_SAVE]
.w2:
    mov [ffs_save_t], ax
    FP_EMIT FFEV_LAUNCH
    ret
.nwait:
    cmp al, FFST_BACK
    jne .timed
    jmp ffp_back_step
.timed:
    dec word [ffs_timer]
    cmp al, FFST_BOX
    jne .t
    mov dl, [ffs_lastkeys]      ; which song: left the one before, right the one after
    not dl
    and dl, [ffs_keys]
    test dl, FFI_LEFT | FFI_RIGHT
    jz .t
    mov ax, [ffs_pick]
    test dl, FFI_LEFT
    jz .up
    dec ax
    jns .p1
    mov ax, 2
    jmp short .p1
.up:
    inc ax
    cmp al, 2
    jbe .p1
    xor ax, ax
.p1:
    mov [ffs_pick], ax
    FP_EMIT FFEV_PICK, al
.t:
    cmp word [ffs_timer], 0
    jg .r
    mov al, [ffs_state]
    cmp al, FFST_FREEZE
    jne .t1
    mov ax, [ffs_fz_st]
    mov [ffs_state], ax
    mov word [ffs_level], 0     ; (ffz_where's)
    mov ax, [ffs_fz_t]
    mov [ffs_timer], ax
    mov ax, [ffs_fz_clip]
    mov [ffs_clip], ax
    ret
.t1:
    cmp al, FFST_BOX
    jne .t2
    mov si, ffo + FFO_DRAWER    ; out of the drawer, over the ramp, onto her claw
    call ffz_put
    mov ax, [ffq + FFQ_DRAWER_V]
    xor dx, dx
    call ffz_loose
    mov ax, [ffs_pick]
    push ax
    inc ax
    mov [ffs_song], ax
    mov ax, [ffq + FFQ_SONG_T]
    mov [ffs_song_t], ax
    pop ax
    FP_EMIT FFEV_SONG, al
    ret
.t2:
    cmp al, FFST_CATCH
    je .catch
    jmp ffp_serve
.catch:
    mov cx, [ffs_well]
    mov word [ffs_well], 0
    cmp cx, 1
    je .spring
    jmp ffp_turn_back
.spring:
    mov word [ffs_save_t], 0
    mov [ffs_saved], cx
    xor ax, ax
    mov dx, [ffq + FFQ_SPRING_V]
    neg dx
    call ffz_loose
    FP_EMIT FFEV_SPRING
    ret

; =============================================================================
; TIME TURNED BACK: a ring of the places it was at, one every fourth step, two words
; each: a loose ball's x in 128ths and y in 64ths; a riding one's place on its
; segment, and the segment with FFZ_ONRAIL
; =============================================================================
; ffp_keep - ESim.keep(). Clobbers AX, BX, DX
ffp_keep:
    mov bx, [ffs_rh]
    shl bx, 1
    shl bx, 1
    cmp word [ffs_state], FFST_RAIL
    jne .l
    mov ax, [ffs_s]
    mov [ffs_ring + bx], ax
    mov ax, [ffs_seg]
    or ax, FFZ_ONRAIL
    jmp short .b
.l:
    mov ax, [ffs_x]
    mov dx, [ffs_x + 2]
    shr dx, 1
    rcr ax, 1
    mov [ffs_ring + bx], ax
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
.b:
    mov [ffs_ring + bx + 2], ax
    mov ax, [ffs_rh]
    inc ax
    cmp ax, FFZ_RING
    jb .h
    xor ax, ax
.h:
    mov [ffs_rh], ax
    cmp word [ffs_rn], FFZ_RING
    jae .r
    inc word [ffs_rn]
.r:
    ret

; ffp_turn_back - ESim.turn_back()
ffp_turn_back:
    dec word [ffs_back]
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    cmp [ffs_rn], ax
    jne .k
    call ffp_keep
.k:
    mov word [ffs_state], FFST_BACK
    mov word [ffs_clip], FFZC_BACK
    mov ax, [ffs_rn]
    cmp ax, [ffq + FFQ_REWIND]
    jb .m
    mov ax, [ffq + FFQ_REWIND]
.m:
    mov [ffs_rl], ax
    FP_EMIT FFEV_TURNBACK
; ffp_back_aim - ESim.back_aim(): the next place back, and a quarter of the way to it
ffp_back_aim:
    mov ax, [ffs_rh]
    or ax, ax
    jnz .h
    mov ax, FFZ_RING
.h:
    dec ax
    mov [ffs_rh], ax
    dec word [ffs_rn]
    dec word [ffs_rl]
    push ds
    pop es
    mov si, ffs_x
    mov di, ffz_px
    mov cx, 4
    rep movsw
    mov word [ffs_legn], 4
    call ffz_kept               ; [ffz_at] = where it was
    xor bx, bx
.c:
    mov ax, [ffz_at + bx]
    mov dx, [ffz_at + bx + 2]
    sub ax, [ffs_x + bx]
    sbb dx, [ffs_x + bx + 2]
    sar dx, 1
    rcr ax, 1
    sar dx, 1
    rcr ax, 1
    mov [ffz_dx + bx], ax
    mov [ffz_dx + bx + 2], dx
    add bx, 4
    cmp bl, 8
    jb .c
    ret

; ffz_kept - ESim.kept(rh): [ffz_at] = the place. Clobbers all but DS
ffz_kept:
    mov bx, [ffs_rh]
    shl bx, 1
    shl bx, 1
    mov ax, [ffs_ring + bx]
    mov dx, [ffs_ring + bx + 2]
    cmp dx, FFZ_ONRAIL
    jae .rail
    xor cx, cx                  ; x << 1, y << 2
    shl ax, 1
    rcl cx, 1
    mov [ffz_at], ax
    mov [ffz_at + 2], cx
    mov ax, dx
    xor cx, cx
    shl ax, 1
    rcl cx, 1
    shl ax, 1
    rcl cx, 1
    mov [ffz_at + 4], ax
    mov [ffz_at + 6], cx
    ret
.rail:
    mov cx, ax                  ; CX = the place on it
    mov ax, dx
    and ax, 0FFFFh - FFZ_ONRAIL
    call ffz_segat
    mov di, ffz_at
; ffz_on - DI = a pair of dwords: the place CX up the segment at SI. Clobbers AX, DX
ffz_on:
    mov ax, [si + FFZS_UX]
    imul cx
    call ffp_r14
    cwd
    add ax, [si + FFZS_X]
    adc dx, [si + FFZS_X + 2]
    mov [di], ax
    mov [di + 2], dx
    mov ax, [si + FFZS_UY]
    imul cx
    call ffp_r14
    cwd
    add ax, [si + FFZS_Y]
    adc dx, [si + FFZS_Y + 2]
    mov [di + 4], ax
    mov [di + 6], dx
    ret
; ffz_segat - AX = a segment: SI = its record. Clobbers CL not, AX
ffz_segat:
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [ffe_l + FFL_PROPS]
    add ax, FFO_SEGS
    mov si, ax
    ret

; ffp_back_step - ESim.back_step()
ffp_back_step:
    dec word [ffs_legn]
    jz .there
    mov ax, [ffz_dx]
    add [ffs_x], ax
    mov ax, [ffz_dx + 2]
    adc [ffs_x + 2], ax
    mov ax, [ffz_dy]
    add [ffs_y], ax
    mov ax, [ffz_dy + 2]
    adc [ffs_y + 2], ax
    ret
.there:
    call ffz_kept
    mov si, ffz_at
    call ffz_put
    cmp word [ffs_rl], 0
    jne .aim
    mov bx, [ffs_rh]
    shl bx, 1
    shl bx, 1
    cmp word [ffs_ring + bx + 2], FFZ_ONRAIL
    jae .on
    cmp word [ffs_rn], 0
    je .on
    mov si, ffs_x
    call ffp_at
    xor al, al
    call ffp_cell
    jz .on
    mov word [ffs_rl], 1        ; a mouse or the latch stands there now: one place more
.aim:
    jmp ffp_back_aim
.on:
    ; time goes on: from here, with half the speed it had between this place and the
    ; one after it - none, when it was being held between those two
    mov ax, [ffz_px]
    mov dx, [ffz_px + 2]
    sub ax, [ffs_x]
    sbb dx, [ffs_x + 2]
    call .jump
    jc .held
    mov si, ax
    mov ax, [ffz_py]
    mov dx, [ffz_py + 2]
    sub ax, [ffs_y]
    sbb dx, [ffs_y + 2]
    call .jump
    jc .held
    mov di, ax
    jmp short .v
.held:
    xor si, si
    xor di, di
.v:                             ; SI, DI = dx, dy
    mov bx, [ffs_rh]
    shl bx, 1
    shl bx, 1
    mov bp, [ffs_ring + bx + 2]
    cmp bp, FFZ_ONRAIL
    jae .rail
    mov cl, 3
    mov ax, di
    FP_SHRZ
    mov dx, ax
    mov ax, si
    FP_SHRZ
    call ffz_loose
    jmp short .fwd
.rail:                          ; on the rail it rides on as it was riding
    push si
    push di
    push word [ffs_ring + bx]
    xor ax, ax
    xor dx, dx
    call ffz_loose
    mov word [ffs_state], FFST_RAIL
    mov ax, bp
    and ax, 0FFFFh - FFZ_ONRAIL
    mov [ffs_seg], ax
    call ffz_segat
    pop word [ffs_s]
    pop cx                      ; dy
    pop bx                      ; dx
    mov ax, [si + FFZS_UY]
    imul cx
    mov di, ax
    mov cx, dx
    mov ax, [si + FFZS_UX]
    imul bx
    add ax, di
    adc dx, cx
    call ffp_r14
    shl ax, 1
    mov [ffs_v], ax
.fwd:
    FP_EMIT FFEV_FORWARD
    ret
.jump:                          ; CF = 1: DX:AX is over JUMP either way
    push bx
    mov bx, dx
    cwd
    cmp bx, dx
    pop bx
    jne .far
    mov dx, ax
    or dx, dx
    jns .p
    neg dx
.p:
    cmp [ffq + FFQ_JUMP], dx    ; (CF = 1: JUMP is under it)
    ret
.far:
    stc
    ret

; =============================================================================
; THE RAIL: a segment, a place on it (8.8) and one speed up it (5.11 a step)
; =============================================================================
; ffp_board - ESim.board(seg, v): AX = the segment, DX = the speed, 8.8
ffp_board:
    mov [ffs_seg], ax
    mov cl, 3
    shl dx, cl
    mov [ffs_v], dx
    mov word [ffs_s], 512
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_RAIL
    ret

; ffp_leave - ESim.leave(seg, end, v): SI = the segment's record, CX = how far up it
; the end is (0, or its length), DX = the speed along it. Clobbers all but DS, SI
ffp_leave:
    push dx
    mov di, ffs_x
    call ffz_on
    pop cx
    mov ax, [si + FFZS_UY]
    imul cx
    call ffp_r14
    push ax
    mov ax, [si + FFZS_UX]
    imul cx
    call ffp_r14
    pop dx
    call ffz_loose
    mov ax, [ffs_dest]
; ffp_set_points - ESim.set_points(to): AX. Clobbers AX
ffp_set_points:
    or ax, ax
    jz .z
    mov ax, 1
.z:
    cmp ax, [ffs_points]
    je .r
    mov [ffs_points], ax
    FP_EMIT FFEV_POINTS, al
.r:
    ret

; ffz_trap - ESim.trap: AL = the end's code (FFZG_TRAP up), SI = the segment, CX = its end.
; CF = 1: it was open, and the ball is through it. Keeps SI, CX when it was not
ffz_trap:
    sub al, FFZG_TRAP
    xor ah, ah
    cmp ax, [ffs_dest]
    jne .no
    or ax, ax
    jnz .go
    cmp [ffs_song], ax          ; (the box takes no ball while it plays)
    jne .no
.go:
    push ax
    mov dx, [ffs_v]
%rep 6
    sar dx, 1
%endrep
    call ffp_leave
    mov ax, [ffq + FFQ_TRAP_VY]
    cmp [ffs_vy], ax
    jge .v
    mov [ffs_vy], ax
.v:
    pop ax
    FP_EMIT FFEV_TRAP, al
    stc
    ret
.no:
    clc
    ret

; ffp_ride - ESim.ride(keys)
ffp_ride:
    mov dl, [ffs_lastkeys]      ; under a riding ball the flipper keys throw the points
    not dl
    and dl, [ffs_keys]
    test dl, FFI_LEFT
    jz .k1
    xor ax, ax
    call ffp_set_points
.k1:
    test dl, FFI_RIGHT
    jz .k2
    mov ax, 1
    call ffp_set_points
.k2:
    mov bx, [ffs_seg]
    mov ax, bx
    call ffz_segat              ; SI = its record
    shl bx, 1
    add bx, [ffe_l + FFL_KONST]
    mov dx, [bx + FFQ_SEG_G]
    add dx, [ffs_v]
    mov ax, dx
    mov cl, [ffq + FFQ_DRAG_SH]
    FP_SHRZ
    sub dx, ax
    mov [ffs_v], dx
    add dx, 4
    sar dx, 1
    sar dx, 1
    sar dx, 1
    add dx, [ffs_s]             ; DX = the place
    js .under
    cmp dx, [si + FFZS_LEN]
    jge .over
    jmp .at
.over:
    sub dx, [si + FFZS_LEN]
    mov al, [si + FFZS_FWD]
    cmp al, FFZG_TRAP
    jb .o1
    push dx
    mov cx, [si + FFZS_LEN]
    call ffz_trap
    pop dx
    jnc .o4
    ret
.o1:
    cmp al, FFZG_HOME
    je .home
    cmp al, FFZG_UP
    je .up
    cmp al, FFZG_POINTS
    jne .o4
    mov al, [ffo + FFO_PLEFT]
    cmp word [ffs_points], 0
    je .o5
    mov al, [ffo + FFO_PRIGHT]
    jmp short .o5
.o4:
    mov al, [ffs_seg]
    inc ax
.o5:
    xor ah, ah
    mov [ffs_seg], ax
    call ffz_segat
    jmp short .at
.home:                          ; half its speed, out on the floor
    mov dx, [ffs_v]
    mov cl, 4
    sar dx, cl
    mov cx, [si + FFZS_LEN]
    call ffp_leave
    FP_EMIT FFEV_HOME
    ret
.up:                            ; five eighths, on to the floor beside the wall
    mov dx, [ffs_v]
    mov cl, 4
    sar dx, cl
    mov ax, dx
    sar ax, 1
    sar ax, 1
    add dx, ax
    mov cx, [si + FFZS_LEN]
    call ffp_leave
    mov si, ffo + FFO_UPOUT
    call ffz_put
    FP_EMIT FFEV_UP
    ret
.under:
    mov al, [si + FFZS_BCK]
    cmp al, FFZG_TRAP
    jb .u1
    push dx
    xor cx, cx
    call ffz_trap
    pop dx
    jnc .u3
    ret
.u1:
    cmp al, FFZG_FOOT
    jne .u2
    mov dx, [ffs_v]
    mov cl, 3
    sar dx, cl
    xor cx, cx
    call ffp_leave
    FP_EMIT FFEV_ROLLBACK
    ret
.u2:
    cmp al, FFZG_JOIN
    mov al, [ffo + FFO_PUPLAST]
    je .u4
.u3:
    mov al, [ffs_seg]
    dec ax
.u4:
    xor ah, ah
    mov [ffs_seg], ax
    call ffz_segat
    add dx, [si + FFZS_LEN]
.at:
    mov [ffs_s], dx
    mov cx, dx
    mov di, ffs_x
    jmp ffz_on

; =============================================================================
; THE ROUND THINGS
; =============================================================================
; ffz_off - THE BALL PUT OFF A ROUND THING: d = r - r14(dx nx + dy ny), the ball moved
; out by d along the normal when that is over 0. CX = r, [ffp_dx], [ffp_dy],
; [ffp_nx], [ffp_ny]
ffz_off:
    FS_OFF

; ffz_touch - is the ball on the round thing at BX (a pair of dwords) of radius CX? CF = 1:
; yes, and AX = its normal. Keeps CX
ffz_touch:
    push cx
    call ffp_near
    jnc .n
    mov ax, [ffp_dx]
    mov dx, [ffp_dy]
    call ffp_dir64
    pop cx
    mov byte [ffp_vdirty], 1
    stc
    ret
.n:
    pop cx
    clc
    ret

; ffz_bird - the cuckoo, while it is out: ESim.disc_hit
ffz_bird:
    mov bx, ffo + FFO_BIRD
    mov cx, [ffo + FFO_BIRD_R]
    call ffz_touch
    jnc .r
    push cx
    mov bx, [ffq + FFQ_BIRD_E]
    mov cx, [ffq + FFQ_BIRD_V]
    call ffp_bounce
    pop cx
    call ffz_off
    FP_EMIT FFEV_BIRD
.r:
    ret

; ffp_wheel_hit - ESim.wheel_hit(i): AL = the wheel. A bounce, a kick out along the normal,
; and a pull round with the rim
ffp_wheel_hit:
    xor ah, ah
    mov [ffz_i], ax
    mov bx, ax
    mov cl, 3
    shl bx, cl
    add bx, ffo + FFO_WHEEL0
    mov si, ax
    shl si, 1
    mov cx, [ffo + FFO_WHEEL_R + si]
    call ffz_touch
    jc .on
    ret
.on:
    push cx
    push ax
    call ffp_norm
    FP_DOT [ffs_vx], word [ffp_nx], [ffs_vy], word [ffp_ny]
    call ffp_r14                ; AX = the speed off it
    xor cx, cx
    neg ax                      ; the speed into it
    jns .in
    xor ax, ax
.in:
    mov [ffz_hit], ax
    xor bx, bx                  ; (a resting contact: no bounce)
    cmp ax, [ffq + FFQ_REST_V]
    jle .e
    mov bx, [ffq + FFQ_E_WHEEL]
.e:
    pop ax
    call ffp_bounce
    FP_DOTS [ffs_vy], word [ffp_nx], [ffs_vx], word [ffp_ny]
    call ffp_r14
    mov si, [ffz_i]
    shl si, 1
    mov dx, [ffq + FFQ_WHEEL_V + si]
    sub dx, ax
    mov ax, dx
    imul word [ffq + FFQ_WHEEL_GRIP]
    call ffp_r8
    mov bx, ax                  ; BX = g: what the rim gives it
    xor cx, cx                  ; CX = k: the kick
    mov ax, [ffz_hit]
    cmp ax, [ffq + FFQ_WHEEL_MIN]
    jl .k
    mov cx, [ffq + FFQ_WHEEL_KICK]
.k:
    FP_DOTS cx, word [ffp_nx], bx, word [ffp_ny]
    call ffp_r14
    add [ffs_vx], ax
    FP_DOT cx, word [ffp_ny], bx, word [ffp_nx]
    call ffp_r14
    add [ffs_vy], ax
    pop cx
    call ffz_off
    mov ax, [ffz_hit]
    cmp ax, [ffq + FFQ_REST_V]
    jl .r
    mov al, [ffz_i]
    FP_EMIT FFEV_WHEEL, al
.r:
    ret

; ffp_bob_hit - ESim.bob_hit(): a disc that moves; the bounce is on the speed they meet
; at. Half a swing is kept, the other half is its mirror
ffp_bob_hit:
    mov bl, [ffs_phase + 1]
    and bx, 7Fh
    mov cl, 3
    shl bx, cl
    add bx, [ffe_l + FFL_PROPS]
    add bx, FFO_BOBP
    mov [ffz_i], bx             ; its line of the table
    mov ax, [bx]
    cwd
    test byte [ffs_phase + 1], 80h
    jz .right
    neg ax                      ; (never the least word: a cwd's sign is right)
    cwd
.right:
    add ax, [ffo + FFO_BOB]
    adc dx, [ffo + FFO_BOB + 2]
    mov [ffz_at], ax
    mov [ffz_at + 2], dx
    mov ax, [bx + 2]
    cwd
    add ax, [ffo + FFO_BOB + 4]
    adc dx, [ffo + FFO_BOB + 6]
    mov [ffz_at + 4], ax
    mov [ffz_at + 6], dx
    mov bx, ffz_at
    mov cx, [ffo + FFO_BOB_R]
    call ffz_touch
    jc .on
    ret
.on:
    call ffp_norm
    mov si, [ffz_night]
    mov cx, [si + FFZN_SWING]   ; how fast it goes tonight
    mov si, [ffz_i]
    mov ax, [si + 4]
    imul cx
    call ffp_r8
    test byte [ffs_phase + 1], 80h
    jz .v
    neg ax
.v:
    mov bx, [ffs_vx]
    sub bx, ax                  ; BX = vx less its
    mov ax, [si + 6]
    imul cx
    call ffp_r8
    mov cx, [ffs_vy]
    sub cx, ax                  ; CX = vy less its
    FP_DOT bx, word [ffp_nx], cx, word [ffp_ny]
    call ffp_r14
    or ax, ax
    jge .off
    push ax
    mov cx, [ffq + FFQ_E_BOB]
    add cx, 256
    imul cx
    call ffp_r8
    mov cx, ax                  ; CX = j
    imul word [ffp_nx]
    call ffp_r14
    sub [ffs_vx], ax
    mov ax, cx
    imul word [ffp_ny]
    call ffp_r14
    sub [ffs_vy], ax
    pop ax
    neg ax
    cmp ax, [ffq + FFQ_BOB_MIN]
    jle .off
    FP_EMIT FFEV_BOB
.off:
    mov cx, [ffo + FFO_BOB_R]
    jmp ffz_off

; =============================================================================
; ffp_ball_step - ESim.ball_step(keys)
; =============================================================================
ffp_ball_step:
    mov word [ffp_vdirty], 0    ; (and [ffp_clean])
    ; --- 2. forces: gravity and drag. IN REGISTERS: SI, DI = the velocity --------
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    add di, [ffq + FFQ_G]
    FP_SIZE                     ; ONE COMPARE says that a speed has no drag to
    cmp ax, [ffp_vlim]          ; lose, is in the limit and moves whole
    ja .szl
    mov [ffs_vy], di
    jmp .mvq
.szl:                           ; v -= shr(v, DRAG_SH), toward zero, both
    FS_DRAG
    cmp ax, [ffq + FFQ_VMAX]
    jbe .mv
    call ffp_clamp
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    ; --- 3. the move, and a mouse touched is caught; 4. the flippers of the ball's band -
    FS_MOVE
    ; --- 5. what the ball is over, and the round things that are only there -----
    cmp word [ffp_vdirty], 0100h ; THE USUAL STEP: the velocity as the limit
..@ffp_t_cl:                    ; (a mark of its own: the flags are kept)
    jne .cls                    ; left it, the ball where a move found a free
    mov ax, [ffp_ckey]          ; cell: no clamp, no pinch, and in the regions'
    cmp ax, [ffp_rkey]          ; cell it was in, no lookup
    jne .rnew
    mov al, [ffs_reg]
    cmp al, FFZR_WHEEL0         ; ...and over, unless a round thing is there
    jb .r
    mov [ffz_r], al
    jmp .body
.r:
    ret
.rnew:                          ; another cell of the regions' grid
    mov [ffp_rkey], ax
    call .grid
    mov [ffz_r], al
    cmp al, [ffs_reg]
    jne .body
    cmp al, FFZR_WHEEL0
    jb .r
    jmp short .body
    FS_CELLS FFE_MAXROW / 2
.body:
    mov al, [ffz_r]
    sub al, FFZR_WHEEL0
    jb .nobody
    cmp al, FFZR_BIRD - FFZR_WHEEL0
    jb .wheel
    jne .bob
    cmp word [ffs_bird_t], 0
    je .nobody
    call ffz_bird
    jmp short .nobody
.wheel:
    call ffp_wheel_hit
    jmp short .nobody
.bob:
    call ffp_bob_hit
.nobody:
    cmp byte [ffp_vdirty], 0
    je .c1
    call ffp_clampq             ; a flipper or a kicker may have passed the limit
.c1:
    cmp byte [ffp_clean], 0
    jne .c2
    mov word [ffp_rkey], 0FFFEh
    mov si, ffs_x
    call ffp_at
    xor al, al
    call ffp_cell
    jz .c2
    mov si, ffp_x0              ; pinched: nothing moved it out, so it stays put
    call ffz_put                ; (ffp_y0 is the dword after it)
    inc word [ffs_reverts]
    call ffz_nosides            ; (which side of a flipper it is on is asked afresh)
.c2:
    mov al, [ffz_r]
    xor ah, ah
    mov bx, [ffs_reg]           ; BX = was
    mov [ffs_reg], ax
    ; --- 6. things that happen as the ball comes onto them -----------------------
    cmp ax, bx
    je .r2
    cmp al, FFZR_LAST_WALL
    jbe .r2
    cmp al, FFZR_DRAIN
    ja .r2
    je .drain
    cmp word [ffs_tilted], 0    ; (a tilted table takes nothing else)
    jne .r2
    mov bl, al
    xor bh, bh
    shl bx, 1
    jmp [ffz_edge - 2 * FFZR_SPIN + bx]
.r2:
    ret
.drain:
    mov word [ffs_state], FFST_DRAINED
    mov ax, [ffq + FFQ_SERVE_T]
    mov [ffs_timer], ax
    FP_EMIT FFEV_DRAIN
    ret
ffz_edge:   dw .spin, .vane, .outl, .ramp, .siding, .round, .run, .well
%if FFZR_WELL - FFZR_SPIN != 7
 %error "ffz_edge has a line for each region from SPIN to WELL"
%endif
.spin:
    FP_EMIT FFEV_SPIN
    ret
.vane:
    mov ax, [ffs_vy]
    FP_ABS
    cmp ax, [ffq + FFQ_VANE_MIN]
    jle .r3
    FP_EMIT FFEV_VANE
.r3:
    ret
.outl:                          ; (not on the way up from the spring)
    cmp word [ffs_vy], 0
    jle .r3
    FP_EMIT FFEV_OUTLANE
    ret
.ramp:
    mov dx, [ffs_vy]
    neg dx
    cmp dx, [ffq + FFQ_RAMP_MIN]
    jle .r3
    mov al, [ffo + FFO_PUP]
    xor ah, ah
    call ffp_board
    FP_EMIT FFEV_RAIL
    ret
.siding:
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    mov ax, [ffq + FFQ_SIDING_MIN]
    neg ax
    cmp si, ax
    jge .r3
    cmp di, ax
    jge .r3
    FP_SIZE                     ; (its speed as clamp() measures one)
    push ax
    mov ax, 1
    cmp word [ffs_hunt_t], 0
    je .h
    mov ax, [ffs_hunt]
    cmp al, 5
    jae .h5
    inc ax
    jmp short .h
.h5:
    mov ax, 5
.h:
    mov [ffs_hunt], ax
    mov ax, [ffq + FFQ_HUNT_T]
    mov [ffs_hunt_t], ax
    pop dx
    mov al, [ffo + FFO_PSIDING]
    xor ah, ah
    call ffp_board
    mov al, [ffs_hunt]
    FP_EMIT FFEV_HUNT, al
    ret
.round:
    mov ax, [ffs_vx]
    cmp ax, [ffq + FFQ_ROUND_MIN]
    jle .r3
    FP_EMIT FFEV_ROUND
    ret
.run:
    mov ax, 1
    mov cx, FFZC_RUN
    call ffp_carry
    FP_EMIT FFEV_UNDER
    ret
.well:                          ; the catch, if it is armed
    cmp word [ffs_vy], 0
    jle .r4
    mov cx, 1
    mov ax, [ffq + FFQ_CATCH_SAVE]
    cmp word [ffs_save_t], 0
    jne .w1
    cmp word [ffs_back], 0
    je .r4
    inc cx
    mov ax, [ffq + FFQ_CATCH_BACK]
.w1:
    mov [ffs_timer], ax
    mov [ffs_well], cx
    mov si, ffo + FFO_CATCH
    call ffz_put
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_CATCH
    mov al, [ffs_well]
    FP_EMIT FFEV_CAUGHT, al
.r4:
    ret

; =============================================================================
; ffp_step - ESim.step(keys): AL = the step's input byte (FFI_*)
; =============================================================================
ffp_step:
..@ffp_t_step0:
    inc word [ffs_t]
    jnz .t
    inc word [ffs_t + 2]
.t:
    mov word [ffs_nev], 0
    mov [ffs_keys], al
    call ffp_flippers_move
..@ffp_t_fm1:
    mov al, [ffs_state]
    cmp al, FFST_OVER           ; (the game over: the flippers alone move)
    je .last
    cmp word [ffs_nudge_cool], 0
    je .nc
    dec word [ffs_nudge_cool]
.nc:
    cmp al, FFST_FREEZE
    je .hold
    mov bx, [ffz_night]         ; the pendulum; when time runs back, so does it
    mov dx, [bx + FFZN_SWING]
    cmp al, FFST_BACK
    jne .ph
    neg dx
.ph:
    add [ffs_phase], dx
    cmp al, FFST_PLAY
    je .play
    cmp al, FFST_RAIL
    jne .hold
    test byte [ffs_t], 3
    jnz .rd
    call ffp_keep
.rd:
    call ffp_ride
    jmp short .rules
.play:
    test byte [ffs_t], 3
    jnz .kp
    call ffp_keep
.kp:
    test byte [ffs_keys], FFI_NL | FFI_NR | FFI_NU
    jnz .nudge
.go:
..@ffp_t_ball0:
    call ffp_ball_step
..@ffp_t_ball1:
.rules:
    call ffp_rules
.last:
    mov al, [ffs_keys]
    mov [ffs_lastkeys], al
..@ffp_t_step1:
    ret
.hold:
    call ffp_held
    jmp short .rules
.nudge:
    mov dl, [ffs_lastkeys]
    not dl
    and dl, [ffs_keys]
    test dl, FFI_NL | FFI_NR | FFI_NU
    jz .go
    cmp word [ffs_nudge_cool], 0
    jne .go
    mov ax, [ffq + FFQ_NUDGE_COOL]
    mov [ffs_nudge_cool], ax
    mov ax, [ffq + FFQ_NUDGE]
    test dl, FFI_NL
    jz .n1
    sub [ffs_vx], ax
.n1:
    test dl, FFI_NR
    jz .n2
    add [ffs_vx], ax
.n2:
    test dl, FFI_NU
    jz .n3
    sub [ffs_vy], ax
.n3:
    FP_EMIT FFEV_NUDGE
    jmp short .go

; ffz_reset - ESim.reset(): what is not 0, and what the coarse tests read
ffz_reset:
    mov si, ffo + FFO_WAIT
    call ffz_put
    call ffz_nosides
    mov word [ffs_state], FFST_DRAINED
    mov ax, 1
    mov [ffs_timer], ax         ; serve on the first step
    mov [ffs_gate], ax
    mov [ffs_ball], ax
    mov [ffs_night], ax
    mov [ffs_back], ax
    mov word [ffs_drops], 7
    mov word [ffs_hitdrop], -1
    mov ax, [ffq + FFQ_TENTH]
    mov [ffs_tenth], ax
    call ffp_nightfall
    call ffz_rows
    mov ax, [ffp_fband]         ; the lower band's first line: the higher box
    cmp ax, [ffp_fband + 8]
    jbe .l
    mov ax, [ffp_fband + 8]
.l:
    mov [ffz_bl], ax
    mov ax, [ffp_fband + 2]     ; ...and its last: the lower one's
    cmp ax, [ffp_fband + 8 + 2]
    jae .h
    mov ax, [ffp_fband + 8 + 2]
.h:
    mov [ffz_bh], ax
    ret
