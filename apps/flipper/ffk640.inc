; =============================================================================
; os8088 - apps/flipper/ffk640.inc - 640K's OWN PHYSICS: a line-for-line port
; of docs/plans/floppy-flipper/k640/ksim.py (FLIPPER-SPEC 73). Part of
; the table's own code (ffk640.asm): its step, its held states, its reset.
;
; The same discipline (ffphys.inc's header): ksim.py is the SPECIFICATION and
; this file is held to its NUMBERS by tests/flipper/ffk2.py, every value of
; the model's snapshot and its events after every step, no tolerance. One
; routine a method of KSim and one variable a field, ffp_ and ffs_ in front;
; what has no method of its own is ffk_. Shared, and in ffphys.inc: move,
; bounce, flipper_hit, flippers_move, clamp, region, dir64, the front of cell.
; The rules are ffk640r.inc (ffp_rules).
;
; WHAT IS SKIPPED, and why the answer is the model's all the same
; (FLIPPER-SPEC 73.3):
;   the bands      the model tests the flippers of one band; here a band is
;                  its flippers' boxes in whole units (ffp_setup's, a unit
;                  generous) and the exact test is ffp_flipper_hit's. Out of
;                  every band nothing is written when the sides are 0 already
;   the pinch      a ball where the move found a free cell, not moved since,
;   and the region is not looked up again ([ffp_clean], [ffp_ckey])
;   the clamp      not made again when nothing touched the velocity
;   the bank, the  looked at in their own rows alone ([ffp_rowf]), and not at
;   door           all while no chip stands, or the door is open
;                  ([ffp_sb1], [ffp_sg1])
; =============================================================================

; -----------------------------------------------------------------------------
; ffk_patches - the end of KSim.cell: cell SI, DI is free in the map. -> AL =
; the door's byte, or a standing chip's ([ffs_hitdrop] = which), or 0. ZF by
; it. Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
ffk_patches:
    cmp si, [ffp_sg1]           ; (0 with the door open)
    jae .chips
    mov ax, si
    sub ax, [ffo + FFO_GATE + FFH_CX0]
    jb .chips
    mov bx, di
    sub bx, [ffo + FFO_GATE + FFH_CY0]
    jb .chips
    cmp bx, [ffo + FFO_GATE + FFH_CH]
    jae .chips
    xchg ax, bx                 ; in its box: its byte, whatever that is
    mul byte [ffo + FFO_GATE + FFH_CW]
    add bx, ax
    add bx, [ffo + FFO_GATE + FFH_BLOB]
    add bx, [ffe_l + FFL_PROPS]
    mov al, [bx]
    or al, al
    ret
.chips:
    cmp si, [ffp_sb1]           ; (0 with no chip up)
    jae .zero
    mov bx, di
    sub bx, [ffo + FFO_BANK + 2]
    jb .zero
    cmp di, [ffo + FFO_BANK + 6]
    jae .zero
    mov ax, si
    sub ax, [ffo + FFO_BANK]
    jb .zero
    ; a cell can be in two columns' chips and two rows': the last to begin,
    ; and the one before
    mov dl, [ffo + FFO_BROW + bx] ; DL = j
    mov bx, ax
    mov dh, [ffo + FFO_BCOL + bx] ; DH = i
.j:
    mov cl, dh                  ; CL = i, CH = tries
    mov ch, 2
.i:
    mov al, dl                  ; k = j x 8 + i: is it up?
    shl al, 1
    shl al, 1
    shl al, 1
    add al, cl
    call ffk_chipq
    jz .n
    mov [ffk_k], al
    mov bl, cl                  ; the cell from the chip's own corner
    xor bh, bh
    shl bx, 1
    mov ax, si
    sub ax, [ffo + FFO_CHIPX + bx]
    cmp ax, [ffo + FFO_CHIP + FFH_CW]
    jae .n
    push ax
    mov bl, dl
    xor bh, bh
    shl bx, 1
    mov ax, di
    sub ax, [ffo + FFO_CHIPY + bx]
    cmp ax, [ffo + FFO_CHIP + FFH_CH]
    jae .n1
    mul byte [ffo + FFO_CHIP + FFH_CW]
    pop bx
    add bx, ax
    add bx, [ffo + FFO_CHIP + FFH_BLOB]
    add bx, [ffe_l + FFL_PROPS]
    mov al, [bx]
    or al, al
    jz .n
    mov bl, [ffk_k]
    xor bh, bh
    mov [ffs_hitdrop], bx
    or al, al
    ret
.n1:
    pop ax
.n:
    dec cl
    js .nj
    dec ch
    jnz .i
.nj:
    dec dl
    jns .j
.zero:
    xor al, al
    ret

; ffk_chipq - AL = a chip (0..23): ZF = 0 when it stands. ffk_chipdn - it is
; knocked out. Both keep every register
ffk_chipq:
    push ax
    push bx
    push cx
    call ffk_chipb
    test [ffs_drops + bx], al
    pop cx
    pop bx
    pop ax
    ret
ffk_chipdn:
    push ax
    push bx
    push cx
    call ffk_chipb
    not al
    and [ffs_drops + bx], al
    mov ax, [ffs_drops]
    or al, [ffs_drops + 2]
    or ax, ax
    jnz .r
    mov [ffp_sb1], ax           ; (the last: no cell of the bank to look at)
.r:
    pop cx
    pop bx
    pop ax
    ret
ffk_chipb:                      ; AL = k -> BX = its byte, AL = its bit
    mov cl, al
    and cl, 7
    mov bl, al
    xor bh, bh
    shr bl, 1
    shr bl, 1
    shr bl, 1
    mov al, 1
    shl al, cl
    ret

; ffk_refill - all 24 stand again. Clobbers AX
ffk_refill:
    mov ax, 0FFFFh
    mov [ffs_drops], ax
    mov word [ffs_drops + 2], FFK_ALLHI
    mov ax, [ffo + FFO_BANK + 4]
    mov [ffp_sb1], ax
    ret

; ffk_put - the ball at the pair of dwords at SI. Clobbers AX
ffk_put:
    mov ax, [si]
    mov [ffs_x], ax
    mov ax, [si + 2]
    mov [ffs_x + 2], ax
    mov ax, [si + 4]
    mov [ffs_y], ax
    mov ax, [si + 6]
    mov [ffs_y + 2], ax
    mov word [ffp_rkey], 0FFFEh ; (no cell is remembered)
    ret

; ffk_nosides - no flipper knows a side of the ball's; no speed. -> AX = 0
ffk_nosides:
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
ffk_nosides1:
    xor ax, ax
    mov [ffs_fside], ax
    mov [ffs_fside + 2], ax
    mov [ffs_fside + 4], ax
    mov [ffs_fside + 6], ax
    mov [ffk_band], al
    mov byte [ffp_fsz], 1
    ret

; =============================================================================
; ffp_serve - KSim.serve(): the ball at the keyboard
; =============================================================================
ffp_serve:
    mov si, ffo + FFO_WAIT
    call ffk_put
    call ffk_nosides
    mov word [ffs_state], FFST_WAIT
    mov [ffs_clip], ax
    mov [ffs_bus_lock], ax
    mov [ffs_reg], ax
    mov [ffs_bonus_hold], ax
    FP_EMIT FFEV_SERVE
    ret

; ffp_carry - KSim.carry(path): AX = 0 launch, 1 load. Clobbers AX
ffp_carry:
    mov [ffs_path], ax
    or ax, ax
    mov ax, [ffq + FFQ_LAUNCH_LEGS]
    jz .p
    mov ax, [ffq + FFQ_LOAD_LEGS]
.p:
    mov [ffs_legn], ax
    mov word [ffs_state], FFST_CARRY
    xor ax, ax
    mov [ffs_leg], ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    ret

; ffp_onto_bus - KSim.onto_bus(d): AX = 1 to the right, -1 to the left
ffp_onto_bus:
    mov [ffs_bus_d], ax
    mov ax, [ffo + FFO_BUS_Y]
    mov [ffs_y], ax
    mov ax, [ffo + FFO_BUS_Y + 2]
    mov [ffs_y + 2], ax
    call ffk_nosides
    mov word [ffs_state], FFST_BUS
    mov [ffs_turns], ax
    mov word [ffs_reg], FFKR_BUS
    cmp [ffs_bus_lock], ax
    je .c
    mov al, FFKC_VIDEO
.c:
    mov [ffs_clip], ax
    mov al, [ffs_from_play]
    FP_EMIT FFEV_ONBUS, al
    ret

; ffp_freeze - KSim.freeze(steps, clip): AX = the steps, DX = the clip. The
; longest of two holds asked for at once stands
ffp_freeze:
    cmp word [ffs_state], FFST_FREEZE
    jne .s
    cmp [ffs_timer], ax
    jge .r
.s:
    mov word [ffs_state], FFST_FREEZE
    mov [ffs_timer], ax
    mov [ffs_clip], dx
.r:
    ret

; =============================================================================
; ffp_held - KSim.held(keys): a step of a ball that is not loose
; =============================================================================
ffp_held:
    mov bl, [ffs_lastkeys]      ; BL = press, kept to the end
    not bl
    and bl, [ffs_keys]
    mov ax, [ffs_state]
    cmp al, FFST_BUS
    je .bus
    jmp .nbus
.bus:
    cmp word [ffs_bus_lock], 0
    je .b1
    dec word [ffs_bus_lock]
    jnz .b1
    mov word [ffs_clip], FFKC_NONE
.b1:
    mov ax, [ffs_x]
    mov dx, [ffs_x + 2]
    cmp word [ffs_bus_d], 0
    jle .left
    add ax, [ffq + FFQ_BUS_V]
    adc dx, 0
    cmp dx, [ffo + FFO_BUS_X1 + 2]
    jne .bc
    cmp ax, [ffo + FFO_BUS_X1]
.bc:
    jb .bset
    mov ax, [ffo + FFO_BUS_X1]
    mov dx, [ffo + FFO_BUS_X1 + 2]
    mov word [ffs_bus_d], -1
    inc word [ffs_turns]
    jmp short .bset
.left:
    sub ax, [ffq + FFQ_BUS_V]
    sbb dx, 0
    js .lend
    cmp dx, [ffo + FFO_BUS_X0 + 2]
    jne .lc
    cmp ax, [ffo + FFO_BUS_X0]
.lc:
    ja .bset
.lend:
    mov ax, [ffo + FFO_BUS_X0]
    mov dx, [ffo + FFO_BUS_X0 + 2]
    mov word [ffs_bus_d], 1
    inc word [ffs_turns]
.bset:
    mov [ffs_x], ax
    mov [ffs_x + 2], dx
    cmp word [ffs_bus_lock], 0
    jne .r
    test bl, FFI_LEFT | FFI_RIGHT
    jnz .drop
    mov cx, [ffs_turns]
    cmp cx, [ffq + FFQ_BUS_TURNS]
    jl .r
.drop:
    xor bx, bx                  ; BX = 2 i: the nearest slot, 32 apart
.sl:
    cmp bx, 8
    jae .sg
    mov cx, [ffo + FFO_SLOTS + bx]
    add cx, 4096
    or dx, dx
    jnz .sn
    cmp ax, cx
    jbe .sg
.sn:
    inc bx
    inc bx
    jmp short .sl
.sg:
    mov ax, [ffo + FFO_SLOTS + bx]
    mov [ffs_x], ax
    mov word [ffs_x + 2], 0
    mov ax, [ffo + FFO_DROP_Y]
    mov [ffs_y], ax
    mov ax, [ffo + FFO_DROP_Y + 2]
    mov [ffs_y + 2], ax
    mov ax, [ffq + FFQ_DROP_V]
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_PLAY
    mov word [ffs_reg], 0
    mov word [ffp_rkey], 0FFFEh
    FP_EMIT FFEV_OFFBUS
    mov al, bl
    shr al, 1
    FP_EMIT FFEV_SLOT, al
.r:
    ret
.nbus:
    cmp al, FFST_CARRY
    jne .ncar
    mov ax, FFK_LEGSZ           ; BX = the leg, SI = the points
    mul word [ffs_leg]
    mov bx, ax
    add bx, ffq + FFQ_LAUNCH_LEGS
    mov si, ffo + FFO_LAUNCH
    cmp word [ffs_path], 0
    je .c1
    add bx, FFQ_LOAD_LEGS - FFQ_LAUNCH_LEGS
    mov si, ffo + FFO_LOAD
.c1:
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
.cend:
    inc word [ffs_leg]          ; the leg's end is the path's point
    mov ax, [ffs_leg]
    mov cl, 3
    shl ax, cl
    add si, ax
    call ffk_put
    mov dx, 8
    cmp word [ffs_path], 0
    je .c2
    mov dx, 3
.c2:
    cmp [ffs_leg], dx
    jae .cbus
    mov ax, [bx + FFK_LEGSZ]
    mov [ffs_legn], ax
    ret
.cbus:
    mov word [ffs_from_play], 0
    mov ax, -1
    cmp word [ffs_path], 0
    je .c3
    neg ax
.c3:
    jmp ffp_onto_bus
.ncar:
    cmp al, FFST_WAIT
    jne .timed
    test bl, FFI_LEFT | FFI_RIGHT | FFI_PLUNGE
    jz .r
    mov ax, FFKC_POST
    cmp word [ffs_ball], 1
    jne .sig
    cmp word [ffs_saved], 0
    je .w1
.sig:
    mov ax, FFKC_SIGNAL
.w1:
    mov [ffs_clip], ax
    xor ax, ax
    call ffp_carry
    FP_EMIT FFEV_LAUNCH
    ret
.timed:
    dec word [ffs_timer]
    mov cx, [ffs_bonus_hold]
    jcxz .t
    cmp [ffs_timer], cx
    jge .t
    test bl, FFI_LEFT | FFI_RIGHT | FFI_PLUNGE
    jz .t
    mov word [ffs_timer], 0     ; a key cuts the end-of-ball count short
.t:
    cmp word [ffs_timer], 0
    jg .r2
    cmp al, FFST_FREEZE
    jne .t1
    mov word [ffs_state], FFST_PLAY ; on from where it was, at the speed it had
    mov word [ffs_clip], FFKC_NONE
.r2:
    ret
.t1:
    cmp al, FFST_DRIVE
    jne .t2
    mov word [ffs_clip], FFKC_NONE
    mov ax, 1
    jmp ffp_carry
.t2:
    jmp ffp_serve

; =============================================================================
; ffp_pc_move - KSim.pc_move(): the captive ball, a height over its rest and a
; speed up. Its top is scored once a strike
; =============================================================================
ffp_pc_move:
    mov dx, [ffs_pcv]
    sub dx, [ffq + FFQ_G]
    mov ax, [ffs_pch]
    add ax, dx                  ; AX = h, DX = its speed
    mov cx, [ffo + FFO_PC_TOP]
    cmp ax, cx
    jl .n1
    mov ax, cx
    xor dx, dx
.n1:
    cmp word [ffs_pcup], 0
    je .n2
    or dx, dx
    jg .n2
    mov word [ffs_pcup], 0
    xor bx, bx                  ; k: how many fifths of the shaft it passed
.k:
    cmp ax, [ffq + FFQ_PC_STEP + bx]
    jl .kd
    inc bx
    inc bx
    cmp bx, 8
    jb .k
.kd:
    push ax
    mov al, bl
    shr al, 1
    FP_EMIT FFEV_PC, al
    pop ax
.n2:
    or ax, ax
    jg .set
    xor ax, ax                  ; it lands dead: a quarter of its speed, or none
    neg dx                      ; (-shr(pcv, 2), and pcv is under 0 or 0 here)
    jns .q
    xor dx, dx
.q:
    shr dx, 1
    shr dx, 1
    cmp dx, [ffq + FFQ_REST_V]
    jg .set
    xor dx, dx
.set:
    mov [ffs_pch], ax
    mov [ffs_pcv], dx
    ret

; =============================================================================
; ffp_pc_hit - KSim.pc_hit(): the ball against the captive one, about the line
; between them, on the speed they meet at
; =============================================================================
ffp_pc_hit:
    mov si, ffo + FFO_PC        ; its place now: PC.y - pch
    mov bx, ffk_at
    mov ax, [si]
    mov [bx], ax
    mov ax, [si + 2]
    mov [bx + 2], ax
    mov ax, [si + 4]
    mov dx, [si + 6]
    sub ax, [ffs_pch]
    sbb dx, 0
    mov [bx + 4], ax
    mov [bx + 6], dx
    mov cx, [ffo + FFO_PC_R]
    call ffp_near
    jc .on
    ret
.on:
    mov ax, [ffp_dx]
    mov dx, [ffp_dy]
    call ffp_dir64
    call ffp_norm
    mov bx, [ffs_vy]
    add bx, [ffs_pcv]
    FP_DOT [ffs_vx], word [ffp_nx], bx, word [ffp_ny]
    call ffp_r14                ; AX = vn
    or ax, ax
    jl .in
    jmp .push
.in:
    mov [ffk_vn], ax
    mov byte [ffp_vdirty], 1
    mov cx, [ffq + FFQ_E_PC]
    add cx, 256
    imul cx
    call ffp_r8                 ; j = r8(vn x (256 + E_PC))
    mov [ffk_j], ax
    imul word [ffq + FFQ_PC_BALL]
    call ffp_r8                 ; b = r8(j x PC_BALL): the ball's part
    mov cx, ax
    imul word [ffp_nx]
    call ffp_r14
    sub [ffs_vx], ax
    mov ax, cx
    imul word [ffp_ny]
    call ffp_r14
    sub [ffs_vy], ax
    mov ax, [ffp_ny]
    or ax, ax
    jle .push
    imul word [ffk_j]           ; the blow along the shaft -> a place in PC_LIFT
    call ffp_r14
    neg ax
    imul word [ffq + FFQ_PC_S]
    shl ax, 1                   ; (>> 14)
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    cmp dx, 12
    jl .s
    mov dx, 12
.s:
    mov bx, dx
    shl bx, 1
    mov ax, [ffq + FFQ_PC_LIFT + bx]
    cmp ax, [ffs_pcv]
    jle .s1
    mov [ffs_pcv], ax
.s1:
    mov ax, [ffk_vn]
    neg ax
    cmp ax, [ffq + FFQ_KICK_MIN]
    jl .push
    mov word [ffs_pcup], 1
    FP_EMIT FFEV_PCHIT
.push:
    mov cx, [ffo + FFO_PC_R]
; ffk_off - THE BALL PUT OFF A ROUND THING: d = r - r14(dx nx + dy ny), the
; ball moved out by d along the normal when that is over 0. CX = r, [ffp_dx],
; [ffp_dy], [ffp_nx], [ffp_ny]
ffk_off:
    push cx
    FP_DOT [ffp_dx], word [ffp_nx], [ffp_dy], word [ffp_ny]
    call ffp_r14
    pop cx
    sub cx, ax
    jle .r
    mov byte [ffp_clean], 0
    mov si, ffs_x
    mov ax, [ffp_nx]
    call .m
    mov si, ffs_y
    mov ax, [ffp_ny]
.m:
    imul cx
    call ffp_r14
    cwd
    add [si], ax
    adc [si + 2], dx
.r:
    ret

; ffp_disc_hit - KSim.disc_hit(p, r, E_KICK, kick): BX = a pair of dwords, CX =
; r, DX = the kick. CF = 1: the ball was on it, and is put off it
ffp_disc_hit:
    push dx
    push cx
    call ffp_near
    pop cx
    pop dx
    jc .on
    ret                         ; (CF = 0)
.on:
    push cx
    push dx
    mov ax, [ffp_dx]
    mov dx, [ffp_dy]
    call ffp_dir64
    pop cx
    mov bx, [ffq + FFQ_E_KICK]
    mov byte [ffp_vdirty], 1
    call ffp_bounce
    pop cx
    call ffk_off
    stc
    ret

; ffk_soft - KSim.chip_soft(): touched, a chip goes, however gently. Clobbers AX
ffk_soft:
    mov ax, [ffs_hitdrop]
    or ax, ax
    js .r
    call ffk_chipq
    jz .r
    call ffk_chipdn
    FP_EMIT FFEV_DROP, al
.r:
    ret

; =============================================================================
; ffp_ball_step - KSim.ball_step(keys)
; =============================================================================
ffp_ball_step:
    mov word [ffp_vdirty], 0    ; (and [ffp_clean])
    ; --- 2. forces: one compare outside the slots and the wind. IN REGISTERS:
    ; SI, DI = the velocity, AX, DX = its sizes ----------------------------------
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    mov al, [ffs_reg]
    cmp al, FFKR_FORCE
    jae .force
.g:
    add di, [ffq + FFQ_G]
.sz:
    mov dx, di
    or dx, dx
    jns .s1
    neg dx
.s1:
    mov ax, si
    or ax, ax
    jns .s2
    neg ax
.s2:
    cmp dx, [ffp_dragm]         ; (the drag takes nothing from a speed under
    jae .drag                   ; 1 << DRAG_SH)
    cmp ax, [ffp_dragm]
    jae .drag
.meas:
    cmp ax, dx                  ; the model's measure of |v|
    ja .s3
    xchg ax, dx
.s3:
    mov bx, dx
    shl dx, 1
    add dx, bx
    shr dx, 1
    shr dx, 1
    shr dx, 1
    add ax, dx
    mov [ffs_vy], di
    cmp ax, [ffq + FFQ_VMAX]
    ja .slim
    mov [ffp_m], ax
    jmp short .mv
.force:
    cmp al, FFKR_SLOT
    ja .wind
    or di, di                   ; in a slot: a ball RISING has a quarter of it
    jns .g
    add di, [ffq + FFQ_G_LANE]
    jmp short .sz
.wind:
    mov ax, [ffq + FFQ_WIND]
    cmp word [ffs_turbo], 0
    je .w1
    mov ax, [ffq + FFQ_WIND_T]
.w1:
    sub si, ax
    mov [ffs_vx], si
    jmp short .g
.drag:                          ; v -= shr(v, DRAG_SH), toward zero, both
    mov cl, [ffq + FFQ_DRAG_SH]
    mov ax, si
    FP_SHRZ
    sub si, ax
    mov [ffs_vx], si
    mov ax, di
    FP_SHRZ
    sub di, ax
    mov dx, di
    or dx, dx
    jns .d1
    neg dx
.d1:
    mov ax, si
    or ax, ax
    jns .meas
    neg ax
    jmp .meas
.slim:                          ; over the limit: slowed until it is not
    call ffp_clamp
    mov [ffp_m], ax
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    ; --- 3. the move (FP_MFAST's way first), and a chip touched goes -----------
.mv:
..@ffp_t_mv:
    cmp ax, [ffq + FFQ_SUB_V]
    jg .two
    call ffp_mfastw
    jc .m1
    jmp .free
.m1:
    jz .m2
    mov ax, [ffs_vx]
    mov dx, [ffs_vy]
    xor cl, cl
    call ffp_move
.m2:
    call ffk_soft
    jmp short .fl
.two:
    sar si, 1
    sar di, 1
    call ffp_mfast0
    jnc .half
    jz .h1
    mov ax, [ffs_vx]
    sar ax, 1
    mov dx, [ffs_vy]
    sar dx, 1
    mov cl, 1
    call ffp_move
.h1:
    call ffk_soft
.half:                          ; the second half, on the velocity as the first
    mov ax, [ffs_vx]            ; left it
    mov si, ax
    sar ax, 1
    sub si, ax
    mov ax, [ffs_vy]
    mov di, ax
    sar ax, 1
    sub di, ax
    push si
    push di
    call ffp_mfast1
    pop dx
    pop ax
    jnc .fl
    jz .h2
    mov cl, 1
    call ffp_move
.h2:
    call ffk_soft
    ; --- 4. the flippers of the band the ball is in ------------------------------
.fl:
..@ffp_t_flip0:
    mov al, [ffs_x + 3]
    or al, [ffs_y + 3]
    jz .free1
    jmp .nband                  ; (off any flipper's box)
.free:
..@ffp_t_flip0f:
.free1:
    mov dx, [ffs_y + 1]         ; DX = its line, whole units
    cmp dx, [ffk_bl]
    jae .low
    cmp dx, [ffp_fband + 2 * 8 + 2]
    jbe .up
    cmp dx, [ffp_fband + 3 * 8]
    jb .nband
    cmp dx, [ffp_fband + 3 * 8 + 2]
    ja .nband
    mov al, 2                   ; (the middle flipper's: 3)
    mov bp, 3
    mov si, ffp_fband + 3 * 8
    jmp short .one
.up:
    cmp dx, [ffp_fband + 2 * 8]
    jb .nband
    mov al, 1                   ; the upper one's: 2
    mov bp, 2
    mov si, ffp_fband + 2 * 8
.one:
    cmp al, [ffk_band]
    je .o1
    push ax
    call ffk_nosides1
    pop ax
    mov [ffk_band], al
.o1:
    mov cx, [ffs_x + 1]         ; its columns, before the call
    cmp cx, [si + 4]
    jb .oaway
    cmp cx, [si + 6]
    ja .oaway
    mov ax, bp
    call ffp_flipper_hitb       ; (its own test is the exact one)
    jmp short .fdone
.oaway:
    cmp byte [ffp_fsz], 0       ; (no side to forget: the usual step writes
    jne .fdone                  ; nothing)
    shl bp, 1
    mov word [ds:bp + ffs_fside], 0
    mov byte [ffp_fsz], 1       ; (the band's only one)
    jmp short .fdone
.nband:
    cmp byte [ffk_band], 0
    je .fdone
    call ffk_nosides1
    jmp short .fdone
.low:
    cmp dx, [ffk_bh]            ; (under both boxes: no side of either's, as
    ja .nband                   ; ffp_flipper_hitb's callers must know)
    cmp byte [ffk_band], 3
    je .l1
    call ffk_nosides1
    mov byte [ffk_band], 3
.l1:
    mov cx, [ffs_x + 1]
    cmp cx, [ffp_fband + 6]     ; the left one's columns
    ja .l2
    cmp cx, [ffp_fband + 4]
    jb .l2
    xor ax, ax
    call ffp_flipper_hitb
    jmp short .l3
.l2:
    mov word [ffs_fside], 0
.l3:
    mov cx, [ffs_x + 1]         ; (it may have moved the ball)
    cmp cx, [ffp_fband + 8 + 4]
    jb .l4
    cmp cx, [ffp_fband + 8 + 6]
    ja .l4
    mov ax, 1
    call ffp_flipper_hitb
    jmp short .fdone
.l4:
    mov word [ffs_fside + 2], 0
.fdone:
..@ffp_t_flip1:
    ; --- 5. what the ball is over, and the round things that are only there -----
    cmp word [ffp_vdirty], 0100h ; THE USUAL STEP: the velocity as the limit
..@ffp_t_cl:                    ; (a mark of its own: the flags are kept)
    jne .cls                    ; left it, the ball where a move found a free
    mov ax, [ffp_ckey]          ; cell: no clamp, no pinch, and in the regions'
    cmp ax, [ffp_rkey]          ; cell it was in, no lookup
    jne .rnew
    mov al, [ffs_reg]
    cmp al, FFKR_SWITCH         ; ...and over, unless the region is one of the
    jb .r                       ; seven that are asked every step
    cmp al, FFKR_BUG
    jbe .every
.r:
    ret
.every:
    mov [ffk_r], al
    jmp .body
.rnew:                          ; another cell of the regions' grid
    mov [ffp_rkey], ax
    call .grid
    mov [ffk_r], al
    cmp al, [ffs_reg]
    jne .body
    cmp al, FFKR_SWITCH
    jb .r
    cmp al, FFKR_BUG
    ja .r
    jmp short .body
.grid:                          ; AX = a regions' cell -> AL, its id
    cmp ah, 150
    jae .goff
    mov bl, ah                  ; (row >> 1) x 80 + (column >> 1)
    xor bh, bh
    shl bx, 1
    mov bx, [ffp_r160 + bx]
    shr bx, 1
    xor ah, ah
    add bx, ax
    mov es, [ffe_l + FFL_MAP1]
    mov al, [es:bx + FFT_REGO]
    ret
.goff:
    xor al, al
    ret
.cls:
    cmp byte [ffp_clean], 0     ; (still where the move found it free)
    je .look
    mov ax, [ffp_ckey]
.lfree:
    mov [ffp_rkey], ax
    call .grid
    jmp short .have
.look:
    call ffp_look               ; (put off a face: a free cell of the floor's, and
    jnc .lfree                  ; the pinch below is answered with it)
    mov word [ffp_rkey], 0FFFEh
    mov si, ffs_x
    call ffp_at
    call ffp_region
.have:
    mov [ffk_r], al
.body:
    mov al, [ffk_r]
    cmp al, FFKR_PC
    jb .nobody
    cmp al, FFKR_SPEAKER
    jb .pc
    je .spk
    cmp al, FFKR_BUG
    jne .nobody
    cmp word [ffs_bug_on], 0
    je .nobody
    mov bx, [ffs_bug_i]
    mov cl, 3
    shl bx, cl
    add bx, ffo + FFO_BUG
    mov cx, [ffo + FFO_BUG_R]
    mov dx, [ffq + FFQ_BUG_V]
    call ffp_disc_hit
    jnc .nobody
    mov word [ffs_bug_on], 0
    mov ax, [ffq + FFQ_BUG_BACK]
    cmp word [ffs_mode], FFKP_DEBUG
    jne .bt
    shr ax, 1
.bt:
    mov [ffs_bug_t], ax
    FP_EMIT FFEV_BUG
    jmp short .nobody
.pc:
    call ffp_pc_hit
    jmp short .nobody
.spk:
    cmp word [ffs_cards + 2 * FFKD_SOUND], 0
    je .nobody
    mov bx, ffo + FFO_SPEAKER
    mov cx, [ffo + FFO_SPEAKER_R]
    mov dx, [ffq + FFQ_SPK_V]
    call ffp_disc_hit
    jnc .nobody
    FP_EMIT FFEV_SPEAKER
.nobody:
    cmp byte [ffp_vdirty], 0
    je .c1
    call ffp_clamp              ; a flipper or a kicker may have passed the limit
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
    call ffk_put                ; (ffp_y0 is the dword after it)
    inc word [ffs_reverts]
    mov word [ffs_fside + 4], 0 ; (the upper flipper lies on the board: no
                                ; under. Out of its band it is 0 already)
.c2:
    mov al, [ffk_r]
    xor ah, ah
    mov bx, [ffs_reg]           ; BX = was
    mov [ffs_reg], ax
    cmp al, FFKR_LAST_EDGE
    ja .takes
    cmp ax, bx                  ; things that happen as the ball comes onto them
    je .r2
    cmp al, FFKR_INLANE
    jb .r2
    jne .e1
    FP_EMIT FFEV_INLANE
    ret
.e1:
    cmp al, FFKR_SLIDE
    jb .outl
    jne .roof
    FP_EMIT FFEV_SLIDE
    ret
.roof:
    FP_EMIT FFEV_ROOF
.r2:
    ret
.outl:
    cmp word [ffs_vy], 0        ; (not on the way up from the switch)
    jle .r2
    FP_EMIT FFEV_OUTLANE
    ret
.takes:
    cmp al, FFKR_BUS            ; things that take the ball: every step
    ja .gate
    cmp al, FFKR_SWITCH
    je .switch
    cmp al, FFKR_DRAIN
    je .drain
    cmp word [ffs_tilted], 0    ; (a tilted machine's bus and drive only lose
    je .drive                   ; the ball)
.drain:
    mov word [ffs_state], FFST_DRAINED
    mov ax, [ffq + FFQ_SERVE_T]
    mov [ffs_timer], ax
    FP_EMIT FFEV_DRAIN
    ret
.switch:
    cmp word [ffs_kickback], 0
    je .r2
    cmp word [ffs_vy], 0
    jle .r2
    cmp word [ffs_tilted], 0
    jne .r2
    mov word [ffs_kickback], 0
    mov si, ffo + FFO_KICK
    call ffk_put
    mov ax, [ffq + FFQ_KB_VX]
    mov [ffs_vx], ax
    mov ax, [ffq + FFQ_KB_VY]
    neg ax
    mov [ffs_vy], ax
    FP_EMIT FFEV_KICKBACK
    ret
.drive:
    cmp al, FFKR_DRIVE
    jne .bus
    mov si, ffo + FFO_DRIVE
    call ffk_put
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_DRIVE
    mov ax, [ffq + FFQ_HOLD_DISK]
    mov [ffs_timer], ax
    mov word [ffs_clip], FFKC_DISK
    mov al, [ffs_next_mode]
    FP_EMIT FFEV_DISK, al
    ret
.bus:
    mov word [ffs_from_play], 1
    mov ax, -1                  ; left if it is right of x 88, else right
    cmp word [ffs_x + 2], 0
    jne .b1
    cmp word [ffs_x], 88 * 256
    ja .b1
    neg ax
.b1:
    jmp ffp_onto_bus
.gate:
    cmp ax, bx
    je .r3
    cmp al, FFKR_GATE1
    jb .r3
    cmp al, FFKR_GATE5
    ja .r3
    cmp word [ffs_vy], 0
    jge .r3
    sub al, FFKR_GATE1 - 8      ; 8: from below
    FP_EMIT FFEV_SLOT, al
.r3:
    ret

; =============================================================================
; ffp_step - KSim.step(keys): AL = the step's input byte (FFI_*)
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
    mov dx, [ffs_state]
    cmp dl, FFST_OVER           ; (the game over: the flippers alone move)
    je .last
    cmp word [ffs_nudge_cool], 0
    je .nc
    dec word [ffs_nudge_cool]
.nc:
    cmp dl, FFST_FREEZE         ; what goes on by itself, and HLT stops
    je .hold
    mov ax, [ffs_pch]
    or ax, [ffs_pcv]
    jnz .pc
.npc:
    dec word [ffs_bug_t]
    jz .bug
.nbug:
    cmp word [ffs_drop_t], 0
    jne .fill
.nfill:
    cmp word [ffs_state], FFST_PLAY
    jne .hold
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
.pc:
    call ffp_pc_move
    jmp short .npc
.bug:                           ; it walks a place on, or is back at the first
    mov ax, [ffq + FFQ_BUG_T]
    cmp word [ffs_mode], FFKP_DEBUG
    jne .bg1
    shr ax, 1
.bg1:
    mov [ffs_bug_t], ax
    mov ax, [ffs_bug_i]
    inc ax
    cmp word [ffs_bug_on], 0
    jne .bg2
    mov word [ffs_bug_on], 1
    mov al, 13
.bg2:
    cmp al, 13
    jb .bg3
    xor ax, ax
.bg3:
    mov [ffs_bug_i], ax
    jmp short .nbug
.fill:                          ; the bank fills again once the ball is clear
    dec word [ffs_drop_t]       ; of it
    jnz .nfill
    cmp word [ffs_state], FFST_PLAY
    jne .refill
    mov si, ffs_x
    call ffp_at
    call ffp_cxrow
    jc .refill
    inc si
    inc si
    cmp si, [ffo + FFO_BANK]
    jb .refill
    sub si, 4
    cmp si, [ffo + FFO_BANK + 4]
    jge .refill
    inc di
    inc di
    cmp di, [ffo + FFO_BANK + 2]
    jb .refill
    sub di, 4
    cmp di, [ffo + FFO_BANK + 6]
    jge .refill
    mov word [ffs_drop_t], 1
    jmp .nfill
.refill:
    call ffk_refill
    mov word [ffs_found], 0
    jmp .nfill
.nudge:
    mov al, [ffs_lastkeys]      ; on its press
    not al
    and al, [ffs_keys]
    test al, FFI_NL | FFI_NR | FFI_NU
    jz .go0
    cmp word [ffs_nudge_cool], 0
    jne .go0
    mov bx, [ffq + FFQ_NUDGE_COOL]
    mov [ffs_nudge_cool], bx
    mov bx, [ffq + FFQ_NUDGE]
    test al, FFI_NL
    jz .n1
    sub [ffs_vx], bx
.n1:
    test al, FFI_NR
    jz .n2
    add [ffs_vx], bx
.n2:
    test al, FFI_NU
    jz .n3
    sub [ffs_vy], bx
.n3:
    FP_EMIT FFEV_NUDGE
.go0:
    jmp .go

; =============================================================================
; ffx_reset - KSim.reset(): a new game (the state is all 0: ffp_reset)
; =============================================================================
ffx_reset:
    mov word [ffq + FFQ_STEPS], FFK_STEPS
    xor ax, ax
    mov si, ffo + FFO_WAIT
    call ffk_put
    call ffk_nosides1
    mov word [ffs_state], FFST_DRAINED
    inc ax
    mov [ffs_timer], ax         ; serve on the first step
    mov [ffs_bus_d], ax
    mov [ffs_bug_on], ax
    mov [ffs_ball], ax
    mov [ffs_next_mode], ax
    mov [ffs_kickback], ax
    mov [ffs_fresh], ax
    mov word [ffs_hitdrop], -1
    mov ax, [ffq + FFQ_BUG_T]
    mov [ffs_bug_t], ax
    mov ax, [ffq + FFQ_PARTS0]
    mov [ffs_parts], ax
    call ffk_relight            ; (with none, no slot is lit)
    call ffk_refill
    mov ax, [ffo + FFO_GATE + FFH_CX0] ; the drive's door is shut
    add ax, [ffo + FFO_GATE + FFH_CW]
    mov [ffp_sg1], ax
    mov ax, [ffp_fband]         ; the lower band's first line: the higher box
    cmp ax, [ffp_fband + 8]
    jbe .l
    mov ax, [ffp_fband + 8]
.l:
    mov [ffk_bl], ax
    mov ax, [ffp_fband + 2]     ; ...and its last: the lower one's
    cmp ax, [ffp_fband + 8 + 2]
    jae .h
    mov ax, [ffp_fband + 8 + 2]
.h:
    mov [ffk_bh], ax
    ret
