; =============================================================================
; os8088 - apps/flipper/ffphys.inc - the PHYSICS, a line-for-line port of
; docs/plans/floppy-flipper/sim/ffsim.py (FLIPPER-SPEC 12). Part of the engine
; (ffeng.asm includes it).
;
; ffsim.py is the SPECIFICATION and this file is held to its NUMBERS: every
; value of every step, proved by tests/flipper/ffe2.py, which plays one input
; script through both and compares the model's snapshot after each step.
; A mismatch is a bug here, never a tolerance.
;
; So that a diff against the model reads: one routine a method of ffsim.Sim,
; under the same name with ffp_ in front (ffp_cell, ffp_region, ffp_dir64,
; ffp_flippers_move, ffp_flipper_hit, ffp_bounce, ffp_move, ffp_clamp,
; ffp_serve, ffp_held, ffp_ball_step, ffp_step) and one variable a field,
; with ffs_ in front. The rules are ffrules.inc (ffp_rules).
;
; NOTHING HERE IS A TUNED NUMBER. Constants are [ffq + FFQ_name] - the card's
; FFC_KONST chunk, ffsim.build_constants(rate) - props are [ffo + FFO_name]
; (FFC_PROPS, the model's compiled table), and SIN, ATAN and the normals are
; FFC_TRIG. tools/fftable.py writes all three from sim/ at every build.
;
; THE FLIPPER'S STROKE AND POWER are two routines and nothing else, because
; they are what a retune touches: ffp_flippers_move (how a held key becomes a
; rate and a rate a pose: ACC_UP, ACC_UP2, W_SOFT, W_UP, ACC_DN, W_DN, the
; SWINGs) and ffp_flipper_power (how much of the surface's speed the ball
; may leave a stroke with by where the stroke first met it: CAP0, CAP_U1,
; CAP_K1, CAP_K2).
;
; ARITHMETIC, as the model's header pins it: positions are 32-bit signed
; 16.8, velocities signed 8.8 words, a product is 16 x 16 -> 32 signed
; (IMUL) and is scaled down ROUNDED - ffp_r14, ffp_r16, ffp_r8 add half and
; shift arithmetically - or toward zero where the model says shr().
; =============================================================================

; DX:AX = %1 x %2 + %3 x %4, signed words (%2 and %4 not AX or DX). Clobbers
; SI, DI
%macro FP_DOT 4
    mov ax, %1
    imul %2
    mov si, ax
    mov di, dx
    mov ax, %3
    imul %4
    add ax, si
    adc dx, di
%endmacro
; DX:AX = %1 x %2 - %3 x %4
%macro FP_DOTS 4
    mov ax, %3
    imul %4
    mov si, ax
    mov di, dx
    mov ax, %1
    imul %2
    sub ax, si
    sbb dx, di
%endmacro
; an event: code, argument in AL (or none)
%macro FP_EMIT 1-2 0
 %ifnidni %2, al
    mov al, %2
 %endif
    mov ah, %1
    call ffp_emit
%endmacro
; the model's shr(v, n): AX / 2^CL toward zero
%macro FP_SHRZ 0
    or ax, ax
    jns %%p
    neg ax
    shr ax, cl
    neg ax
    jmp short %%d
%%p:
    shr ax, cl
%%d:
%endmacro

; (v + 8192) >> 14, (v + 32768) >> 16, (v + 128) >> 8 of DX:AX -> AX
ffp_r14:
    add ax, 2000h
    adc dx, 0
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret
ffp_r16:
    add ax, 8000h
    adc dx, 0
    mov ax, dx
    ret
ffp_r8:
    add ax, 80h
    adc dx, 0
    mov al, ah
    mov ah, dl
    ret

; ffp_emit - AX = code << 8 | arg, appended to the step's events
ffp_emit:
    push bx
    mov bx, [ffs_nev]
    cmp bx, 2 * FFP_MAXEV
    jae .full
    mov [ffs_ev + bx], ax
    add word [ffs_nev], 2
.full:
    pop bx
    ret

; -----------------------------------------------------------------------------
; ffp_cxrow - the cell of the place at [ffp_qx], [ffp_qy]: SI = x >> 9,
; DI = the row (line >> 1, line = (((y >> 2) x 54613) >> 16) >> 6).
; CF = 1: left of the grid, right of it or above it (the model's wall);
; a row past the last is the last. Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
ffp_cxrow:
    mov dl, [ffp_qx + 3]
    or dl, dl
    jnz .out                    ; x < 0, or past any grid
    mov si, [ffp_qx + 1]
    shr si, 1                   ; x >> 9
    cmp si, 160
    jae .out
    mov dx, [ffp_qy + 2]
    or dx, dx
    js .out                     ; y < 0: the row is negative
    mov ax, [ffp_qy]
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1                   ; y >> 2
    mov di, 299
    jnz .in                     ; (over 16 bits: past the last row)
    mov bx, 54613
    mul bx
    mov cl, 7
    shr dx, cl
    cmp dx, 300
    jae .in
    mov di, dx
.in:
    clc
    ret
.out:
    stc
    ret

; ffp_patch - the byte of the patch at BX (FFH_*) under cell SI, DI, or 0.
; ZF by it. Clobbers AX, DX
ffp_patch:
    mov ax, si
    sub ax, [bx + FFH_CX0]
    jb .none
    cmp ax, [bx + FFH_CW]
    jae .none
    mov dx, di
    sub dx, [bx + FFH_CY0]
    jb .none
    cmp dx, [bx + FFH_CH]
    jae .none
    push ax
    mov ax, dx
    mul word [bx + FFH_CW]
    pop dx
    add ax, dx
    add ax, [bx + FFH_BLOB]
    add ax, [ffe_l + FFL_PROPS]
    push bx
    mov bx, ax
    mov al, [bx]
    pop bx
    or al, al
    ret
.none:
    xor al, al
    ret

; -----------------------------------------------------------------------------
; ffp_cell - Sim.cell(level, x, y): AL = the level, the place at [ffp_qx],
; [ffp_qy]. -> AL = the cell's byte (ZF by it). Level 0 adds the plunger gate
; when it is shut and the drop targets that are up ([ffs_hitdrop] = which).
; Clobbers AX, BX, CX, DX, SI, DI, ES
; -----------------------------------------------------------------------------
ffp_cell:
    push ax
    call ffp_cxrow
    pop ax
    jnc .in
    mov al, 40h | 16
    or al, al
    ret
.in:
    mov bx, di                  ; row x 160 + column
    mov cl, 5
    shl bx, cl
    mov dx, bx
    shl dx, 1
    shl dx, 1
    add bx, dx
    add bx, si
    or al, al
    jz .l0
    mov es, [ffe_l + FFL_MAP1]
    mov al, [es:bx]
    or al, al
    ret
.l0:
    mov es, [ffe_l + FFL_MAP0]
    mov al, [es:bx]
    or al, al
    jnz .ret
    cmp word [ffs_gate], 0
    jne .drops
    mov bx, ffo + FFO_GATE
    call ffp_patch
    jnz .ret
.drops:
    cmp word [ffs_drops], 0
    je .zero
    cmp si, [ffo + FFO_BANK]
    jb .zero
    cmp di, [ffo + FFO_BANK + 2]
    jb .zero
    cmp si, [ffo + FFO_BANK + 4]
    jae .zero
    cmp di, [ffo + FFO_BANK + 6]
    jae .zero
    mov bx, ffo + FFO_DROPS
    xor cx, cx                  ; CL = i, CH = 1 << i
    mov ch, 1
.d:
    test [ffs_drops], ch
    jz .dn
    call ffp_patch
    jz .dn
    xor ch, ch
    mov [ffs_hitdrop], cx
    or al, al
    ret
.dn:
    add bx, FFH_SIZE
    shl ch, 1
    inc cl
    cmp cl, 7
    jb .d
.zero:
    xor al, al
.ret:
    ret

; -----------------------------------------------------------------------------
; ffp_region - Sim.region(x, y) of the place at [ffp_qx], [ffp_qy]: AL = the
; regions grid's byte at (line >> 2) x 80 + (x >> 10), 0 off it.
; Clobbers AX, BX, CX, DX, ES
; -----------------------------------------------------------------------------
ffp_region:
    mov dx, [ffp_qy + 2]
    or dx, dx
    js .off
    mov ax, [ffp_qy]
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    jnz .off
    mov bx, 54613
    mul bx
    mov al, dh                  ; (line >> 2) = the product >> 24
    xor ah, ah
    mov bx, ax                  ; x 80
    shl ax, 1
    shl ax, 1
    add ax, bx
    mov cl, 4
    shl ax, cl
    mov bx, ax
    mov ax, [ffp_qx + 1]        ; x >> 10, signed
    mov dl, [ffp_qx + 3]
    sar dl, 1
    rcr ax, 1
    sar dl, 1
    rcr ax, 1
    add bx, ax
    js .off
    cmp bx, FFT_REGB
    jae .off
    mov es, [ffe_l + FFL_MAP1]
    mov al, [es:bx + FFT_MAPB]
    ret
.off:
    xor al, al
    ret

; -----------------------------------------------------------------------------
; ffp_dir64 - Sim.dir64(dx, dy): AX = dx, DX = dy -> AX = the direction, 64ths
; of a turn. Clobbers BX, CX, DX
; -----------------------------------------------------------------------------
ffp_dir64:
    push si
    mov si, ax                  ; SI = dx, DX = dy (their signs)
    mov bx, ax
    or bx, bx
    jns .ax
    neg bx
.ax:
    mov cx, dx
    or cx, cx
    jns .ay
    neg cx
.ay:
    cmp bx, 31
    ja .half
    cmp cx, 31
    jbe .q
.half:
    shr bx, 1
    shr cx, 1
    jmp short .ay
.q:
    mov ax, cx
    mov cl, 5
    shl ax, cl
    or bx, ax
    add bx, [ffe_l + FFL_TRIG]
    mov al, [bx + FFG_ATAN]
    xor ah, ah
    or si, si
    jns .px
    neg ax
    add ax, 32
.px:
    or dx, dx
    jns .py
    neg ax
    add ax, 64
.py:
    and ax, 63
    pop si
    ret

; ffp_norm - AX = a normal's index: [ffp_nx], [ffp_ny] = its 1.14 components.
; Clobbers AX, BX
ffp_norm:
    mov bx, ax
    shl bx, 1
    add bx, [ffe_l + FFL_TRIG]
    mov ax, [bx + FFG_NORMX]
    mov [ffp_nx], ax
    mov ax, [bx + FFG_NORMY]
    mov [ffp_ny], ax
    ret

; =============================================================================
; ffp_flippers_move - Sim.flippers_move(keys): THE STROKE (see the header).
; AL = the keys
; =============================================================================
ffp_flippers_move:
    mov [ffp_k], al
    xor bx, bx                  ; BX = 2 i
    mov si, ffo + FFO_FLIP
.f:
    mov ax, [ffs_fw + bx]       ; w
    mov dl, [ffp_k]
    test dl, [si + FFF_KEY]
    jz .down
    cmp word [ffs_tilted], 0
    jne .down
    mov cx, [ffq + FFQ_ACC_UP]
    cmp ax, [ffq + FFQ_W_SOFT]
    jl .up
    mov cx, [ffq + FFQ_ACC_UP2]
.up:
    add ax, cx
    cmp ax, [ffq + FFQ_W_UP]
    jle .wc
    mov ax, [ffq + FFQ_W_UP]
.wc:
    mov cx, [ffs_fcap + bx]     ; a capped stroke is a slow stroke: the rate
    jcxz .go                    ; held to cap x WCAP_K / 1024, WCAP_MIN at
    cmp word [ffq + FFQ_WCAP_K], 0 ; least
    je .go
    push ax
    mov ax, cx
    mul word [ffq + FFQ_WCAP_K]
    mov cl, 10
    shr ax, cl
    mov cl, 6
    shl dx, cl
    or ax, dx
    mov cx, ax
    pop ax
    cmp cx, [ffq + FFQ_WCAP_MIN]
    jge .wl
    mov cx, [ffq + FFQ_WCAP_MIN]
.wl:
    cmp ax, cx
    jle .go
    mov ax, cx
    jmp short .go
.down:
    or ax, ax
    jle .d1
    xor ax, ax                  ; let go: the drive is gone at once
.d1:
    sub ax, [ffq + FFQ_ACC_DN]
    mov cx, [ffq + FFQ_W_DN]
    neg cx
    cmp ax, cx
    jge .go
    mov ax, cx
.go:
    mov cx, [ffs_fp + bx]       ; p0
    mov dx, cx
    add dx, ax                  ; p
    cmp dx, [ffq + FFQ_SWING0 + bx]
    jl .p1
    mov dx, [ffq + FFQ_SWING0 + bx]
    xor ax, ax
.p1:
    or dx, dx
    jg .p2
    xor dx, dx
    xor ax, ax
.p2:
    mov [ffs_fp + bx], dx
    mov [ffs_fw + bx], ax
    sub dx, cx
    mov [ffs_fd + bx], dx
    jg .p3                      ; p <= p0: the stroke is over, and the next
    mov word [ffs_fcap + bx], 0 ; one sets its own cap
.p3:
    add si, FFF_SIZE
    inc bx
    inc bx
    cmp bx, 6
    jb .f
    ret

; -----------------------------------------------------------------------------
; THE FLIPPER'S RANGE (the model's CAP0 rule). Three pieces, all here and in
; ffp_flippers_move, and with them this is all a retune of the flipper
; touches:
;   ffp_flipper_cap    on the first step of a stroke with the ball in the
;                      flipper's box, where the ball is along the flipper
;                      ([ffp_u]) fixes the most speed that stroke may leave
;                      it with: CAP0 + u x CAP_K1 / 256 out to CAP_U1, and
;                      CAP_K2 / 256 a unit beyond. Kept in [ffs_fcap] until
;                      the stroke ends.
;   ffp_flippers_move  a capped stroke is a slow stroke: its rate is held to
;                      cap x WCAP_K / 1024, WCAP_MIN at least.
;   ffp_flipper_power  after a strike on the way up, the ball's speed is
;                      drawn down to the cap an eighth at a time, while the
;                      cap is under VMAX.
; CAP0 = 0 switches all of it off.
; -----------------------------------------------------------------------------
; ffp_flipper_cap - SI = 2 i. Clobbers AX, BX, DX
ffp_flipper_cap:
    cmp word [ffs_fd + si], 0
    jle .r
    cmp word [ffs_fcap + si], 0
    jne .r
    cmp word [ffq + FFQ_CAP0], 0
    je .r
    mov ax, [ffp_u]             ; uu = u if u > 0 else 0
    or ax, ax
    jg .u1
    xor ax, ax
.u1:
    xor bx, bx
    cmp ax, [ffq + FFQ_CAP_U1]
    jbe .near
    sub ax, [ffq + FFQ_CAP_U1]  ; beyond CAP_U1: CAP_K2 a unit...
    mul word [ffq + FFQ_CAP_K2]
    mov bl, ah
    mov bh, dl                  ; (>> 8)
    mov ax, [ffq + FFQ_CAP_U1]  ; ...on top of the whole of the first part
.near:
    mul word [ffq + FFQ_CAP_K1]
    mov al, ah
    mov ah, dl
    add ax, bx
    add ax, [ffq + FFQ_CAP0]
    mov [ffs_fcap + si], ax
.r:
    ret

; ffp_flipper_power - SI = 2 i, a flipper on its way up that has just struck
; the ball. Clobbers AX, BX, CX, DX
ffp_flipper_power:
    mov cx, [ffs_fcap + si]
    jcxz .r
.have:
    cmp cx, [ffq + FFQ_VMAX]
    jge .r
    push cx
    call ffp_speed
    pop cx
    cmp ax, cx
    jbe .r
    push cx
    call ffp_slow
    pop cx
    jmp short .have
.r:
    ret

; ffp_inbox - CF = 1 unless -FBOX <= DX:AX <= FBOX. Keeps AX
ffp_inbox:
    push cx
    mov cx, dx
    cwd
    cmp cx, dx
    jne .out                    ; (not a word's worth: far outside)
    mov cx, ax
    or cx, cx
    jns .p
    neg cx
.p:
    cmp cx, [ffq + FFQ_FBOX]
    ja .out
    pop cx
    clc
    ret
.out:
    pop cx
    stc
    ret

; =============================================================================
; ffp_flipper_hit - Sim.flipper_hit(i): AX = i. The tapered capsule in the
; flipper's own frame, the swept test by the side remembered, the surface's
; velocity, the grip. Clobbers everything but DS
; =============================================================================
ffp_flipper_hit:
    mov [ffp_i], ax
    mov bx, ax
    shl bx, 1
    mov [ffp_i2], bx
    mov cx, FFF_SIZE
    mul cx
    add ax, ffo + FFO_FLIP
    mov bx, ax
    mov [ffp_F], bx
    mov ax, [ffs_x]             ; rx, ry: the ball from the pivot, in the box
    mov dx, [ffs_x + 2]
    sub ax, [bx + FFF_PX]
    sbb dx, [bx + FFF_PX + 2]
    call ffp_inbox
    jc .away
    mov [ffp_rx], ax
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    sub ax, [bx + FFF_PY]
    sbb dx, [bx + FFF_PY + 2]
    call ffp_inbox
    jnc .near
.away:
    mov bx, [ffp_i2]
    mov word [ffs_fside + bx], 0
    ret
.near:
    mov [ffp_ry], ax
    mov si, [ffp_i2]            ; a = (rest + dir x p) & 1023
    mov ax, [ffs_fp + si]
    cmp word [bx + FFF_DIR], 0
    jg .a1
    neg ax
.a1:
    add ax, [bx + FFF_REST]
    and ax, 1023
    mov si, ax
    shl si, 1
    add si, [ffe_l + FFL_TRIG]
    mov cx, [si + FFG_SIN]
    mov [ffp_s], cx
    add ax, 256
    and ax, 1023
    mov si, ax
    shl si, 1
    add si, [ffe_l + FFL_TRIG]
    mov cx, [si + FFG_SIN]
    mov [ffp_c], cx
    FP_DOT [ffp_rx], word [ffp_c], [ffp_ry], word [ffp_s]
    call ffp_r14
    mov [ffp_u], ax             ; along the flipper
    FP_DOTS [ffp_ry], word [ffp_c], [ffp_rx], word [ffp_s]
    call ffp_r14
    mov [ffp_wv], ax            ; across it
    or ax, ax
    jns .aw
    neg ax
.aw:
    mov [ffp_aw], ax
    mov si, [ffp_i2]
    call ffp_flipper_cap        ; (a stroke beginning with the ball in the box)
    xor ax, ax
    mov [ffp_hit], ax
    mov [ffp_nx], ax
    mov [ffp_ny], ax
    mov [ffp_depth], ax
    mov bx, [ffp_F]
    mov ax, [ffp_u]
    or ax, ax
    jl .ends
    cmp ax, [bx + FFF_LEN]
    jg .ends
    ; --- alongside: 0 <= u <= len ---------------------------------------------
    imul word [bx + FFF_TAPER]
    call ffp_r16
    neg ax
    add ax, [bx + FFF_RB]
    mov [ffp_r], ax             ; r = rb - r16(u x taper)
    mov cx, 1                   ; sn
    cmp word [ffp_wv], 0
    jge .s1
    mov cx, -1
.s1:
    mov si, [ffp_i2]
    mov dx, [ffs_fside + si]    ; side
    or dx, dx
    jz .touch
    cmp dx, cx
    je .touch
    mov cx, dx                  ; the centre line passed through the ball
    mov ax, [ffp_r]
    add ax, [ffp_aw]
    mov [ffp_depth], ax
    mov word [ffp_hit], 1
    jmp short .face
.touch:
    mov ax, [ffp_r]
    mov dx, ax
    add dx, [ffq + FFQ_SKIN]
    cmp [ffp_aw], dx
    jge .face
    mov word [ffp_hit], 1
    sub ax, [ffp_aw]            ; depth = r - aw if aw < r else 0
    jg .dep
    xor ax, ax
.dep:
    mov [ffp_depth], ax
.face:
    mov [ffs_fside + si], cx
    or cx, cx
    jl .fneg
    FP_DOTS [ffp_c], word [bx + FFF_TSIN], [ffp_s], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_nx], ax
    mov bx, [ffp_F]
    FP_DOT [ffp_s], word [bx + FFF_TSIN], [ffp_c], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_ny], ax
    jmp .hitq
.fneg:
    FP_DOT [ffp_c], word [bx + FFF_TSIN], [ffp_s], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_nx], ax
    mov bx, [ffp_F]
    FP_DOTS [ffp_s], word [bx + FFF_TSIN], [ffp_c], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_ny], ax
    jmp .hitq
.ends:
    ; --- off an end: a round cap -----------------------------------------------
    mov si, [ffp_i2]
    mov word [ffs_fside + si], 0
    mov ax, [ffp_u]             ; du
    mov cx, [bx + FFF_RB]       ; r
    or ax, ax
    jle .e1
    sub ax, [bx + FFF_LEN]
    mov cx, [bx + FFF_RT]
.e1:
    mov [ffp_du], ax
    mov [ffp_r], cx
    or ax, ax
    jns .e2
    neg ax
.e2:
    cmp ax, cx                  ; ad < r and aw < r
    jl .e3
    jmp .hitq
.e3:
    cmp [ffp_aw], cx
    jl .e4
    jmp .hitq
.e4:
    FP_DOT [ffp_du], word [ffp_du], [ffp_wv], word [ffp_wv]
    mov si, ax
    mov di, dx
    mov ax, [ffp_r]
    imul ax
    cmp di, dx                  ; du^2 + wv^2 < r^2
    jb .e5
    ja .e3x
    cmp si, ax
    jb .e5
.e3x:
    jmp .hitq
.e5:
    FP_DOTS [ffp_du], word [ffp_c], [ffp_wv], word [ffp_s]
    call ffp_r14
    mov [ffp_dxw], ax
    FP_DOT [ffp_du], word [ffp_s], [ffp_wv], word [ffp_c]
    call ffp_r14
    mov [ffp_dyw], ax
    mov dx, ax
    mov ax, [ffp_dxw]
    call ffp_dir64
    call ffp_norm
    FP_DOT [ffp_dxw], word [ffp_nx], [ffp_dyw], word [ffp_ny]
    call ffp_r14
    neg ax
    add ax, [ffp_r]
    jns .e6
    xor ax, ax
.e6:
    mov [ffp_depth], ax
    mov word [ffp_hit], 1
.hitq:
    cmp word [ffp_hit], 0
    jne .hit
    ret
.hit:
..@ffp_t_fhit:
    mov bx, [ffp_F]             ; wk = dir x fd x K_W: the surface's velocity
    mov si, [ffp_i2]            ; at the ball is w x arm
    mov ax, [ffs_fd + si]
    imul word [ffq + FFQ_K_W]
    cmp word [bx + FFF_DIR], 0
    jg .w1
    neg ax
.w1:
    mov [ffp_wk], ax
    mov ax, [ffp_ry]
    neg ax
    imul word [ffp_wk]
    call ffp_r16
    mov [ffp_vsx], ax
    mov ax, [ffp_rx]
    imul word [ffp_wk]
    call ffp_r16
    mov [ffp_vsy], ax
    call .rel                   ; rvx, rvy, vn
    or ax, ax
    jl .in
    jmp .push
.in:
    mov [ffp_vn0], ax
    mov si, [ffp_i2]
    cmp word [ffs_fd + si], 0
    jne .jb
    mov cx, [ffq + FFQ_FLIP_REST]
    neg cx
    cmp ax, cx
    jg .j                       ; resting on a still flipper: j = vn, no bounce
.jb:
    mov cx, [ffq + FFQ_E_FLIP]
    add cx, 256
    imul cx
    call ffp_r8
.j:
    mov [ffp_j], ax
    imul word [ffp_nx]
    call ffp_r14
    sub [ffs_vx], ax
    mov ax, [ffp_j]
    imul word [ffp_ny]
    call ffp_r14
    sub [ffs_vy], ax
    call .rel                   ; and a little grip: the sliding speed decays
    mov [ffp_vn], ax
    imul word [ffp_nx]
    call ffp_r14
    neg ax
    add ax, [ffp_rvx]           ; tx
    imul word [ffq + FFQ_FRIC_N]
    call .shr7
    sub [ffs_vx], ax
    mov ax, [ffp_vn]
    imul word [ffp_ny]
    call ffp_r14
    neg ax
    add ax, [ffp_rvy]           ; ty
    imul word [ffq + FFQ_FRIC_N]
    call .shr7
    sub [ffs_vy], ax
    mov si, [ffp_i2]
    mov ax, [ffs_fd + si]
    or ax, ax
    jle .still
    call ffp_flipper_power      ; (fd > 0: a stroke's cap)
    mov al, [ffp_i]
    FP_EMIT FFEV_FLIP, al
    jmp short .push
.still:
    jnz .push                   ; fd == 0, slow into it and slow across: eased
    mov ax, [ffq + FFQ_REST_V]  ; off a round end, as in ffp_move
    neg ax
    cmp [ffp_vn0], ax
    jle .push
    mov ax, [ffq + FFQ_CREEP_V]
    cmp [ffs_vx], ax
    jge .push
    neg ax
    cmp [ffs_vx], ax
    jle .push
    mov ax, [ffp_nx]
    or ax, ax
    jg .plus
    jl .minus
    cmp word [ffp_c], 0         ; dead level: toward the tip
    jge .plus
.minus:
    sub word [ffs_vx], 2
    jmp short .push
.plus:
    add word [ffs_vx], 2
.push:
    mov ax, [ffp_depth]
    imul word [ffp_nx]
    call ffp_r14
    cwd
    add [ffs_x], ax
    adc [ffs_x + 2], dx
    mov ax, [ffp_depth]
    imul word [ffp_ny]
    call ffp_r14
    cwd
    add [ffs_y], ax
    adc [ffs_y + 2], dx
    ret
.rel:                           ; rvx = vx - vsx, rvy = vy - vsy; AX = vn =
    mov ax, [ffs_vx]            ; r14(rvx nx + rvy ny)
    sub ax, [ffp_vsx]
    mov [ffp_rvx], ax
    mov ax, [ffs_vy]
    sub ax, [ffp_vsy]
    mov [ffp_rvy], ax
    FP_DOT [ffp_rvx], word [ffp_nx], [ffp_rvy], word [ffp_ny]
    jmp ffp_r14
.shr7:                          ; the model's shr(DX:AX, 7), toward zero -> AX
    or dx, dx
    jns .sp
    not dx
    neg ax
    sbb dx, -1
    call .sp
    neg ax
    ret
.sp:
    mov cl, 7
    shr ax, cl
    mov cl, 9
    shl dx, cl
    or ax, dx
    ret

; =============================================================================
; ffp_bounce - Sim.bounce(n, e, kick): AX = the normal, BX = the restitution,
; CX = a kicker's least exit speed (0: none). Reflects [ffs_vx], [ffs_vy]
; =============================================================================
ffp_bounce:
    mov [ffp_be], bx
    mov [ffp_bk], cx
    call ffp_norm
    FP_DOT [ffs_vx], word [ffp_nx], [ffs_vy], word [ffp_ny]
    call ffp_r14
    or ax, ax
    jge .r
    mov cx, [ffp_be]
    add cx, 256
    imul cx
    call ffp_r8                 ; j = r8(vn x (256 + e))
    mov cx, ax
    imul word [ffp_nx]
    call ffp_r14
    sub [ffs_vx], ax
    mov ax, cx
    imul word [ffp_ny]
    call ffp_r14
    sub [ffs_vy], ax
    cmp word [ffp_bk], 0
    je .r
    FP_DOT [ffs_vx], word [ffp_nx], [ffs_vy], word [ffp_ny]
    call ffp_r14
    mov cx, [ffp_bk]
    sub cx, ax                  ; kick - v2
    jle .r
    mov ax, cx
    imul word [ffp_nx]
    call ffp_r14
    add [ffs_vx], ax
    mov ax, cx
    imul word [ffp_ny]
    call ffp_r14
    add [ffs_vy], ax
.r:
    ret

; ffp_at - [ffp_qx], [ffp_qy] = the dwords at SI and SI + 4
ffp_at:
    mov ax, [si]
    mov [ffp_qx], ax
    mov ax, [si + 2]
    mov [ffp_qx + 2], ax
    mov ax, [si + 4]
    mov [ffp_qy], ax
    mov ax, [si + 6]
    mov [ffp_qy + 2], ax
    ret
; ffp_take - the ball put at [ffp_qx], [ffp_qy]
ffp_take:
    mov ax, [ffp_qx]
    mov [ffs_x], ax
    mov ax, [ffp_qx + 2]
    mov [ffs_x + 2], ax
    mov ax, [ffp_qy]
    mov [ffs_y], ax
    mov ax, [ffp_qy + 2]
    mov [ffs_y + 2], ax
    ret
; ffp_here - [ffp_qx], [ffp_qy] = the ball's place; AL = Sim.cell(level, x, y)
ffp_here:
    mov si, ffs_x
    call ffp_at
    mov al, [ffs_level]
    jmp ffp_cell

; =============================================================================
; ffp_move - Sim.move(dx, dy, half): AX = dx, DX = dy, CL = half. One move and
; one lookup; a hit reflects, then leaves from where the step began along the
; new velocity, or is pushed out along the normal
; =============================================================================
ffp_move:
    mov [ffp_half], cl
    mov bx, dx
    cwd
    add ax, [ffs_x]             ; x1, y1
    adc dx, [ffs_x + 2]
    mov [ffp_x1], ax
    mov [ffp_x1 + 2], dx
    mov ax, bx
    cwd
    add ax, [ffs_y]
    adc dx, [ffs_y + 2]
    mov [ffp_y1], ax
    mov [ffp_y1 + 2], dx
    mov word [ffs_hitdrop], -1
    mov si, ffp_x1
    call ffp_at
    mov al, [ffs_level]
    call ffp_cell
    jnz .solid
    jmp ffp_take
.solid:
..@ffp_t_wall:
    mov bl, al
    and ax, 63
    mov [ffp_mn], ax            ; n
    mov cl, 6
    shr bl, cl
    mov [ffp_mat], bl
    mov ax, [ffs_hitdrop]
    mov [ffp_hd], ax
    mov ax, [ffp_mn]
    call ffp_norm
    mov ax, [ffp_nx]            ; (kept: ffp_bounce and the regions reuse the
    mov [ffp_mnx], ax           ; scratch)
    mov ax, [ffp_ny]
    mov [ffp_mny], ax
    FP_DOT [ffs_vx], word [ffp_nx], [ffs_vy], word [ffp_ny]
    call ffp_r14
    or ax, ax
    jl .into
    jmp .leave
.into:
    neg ax
    mov [ffp_mvn], ax           ; -vn, the speed into the surface
    cmp byte [ffp_mat], FFMAT_KICK
    jne .rest
    cmp ax, [ffq + FFQ_KICK_MIN]
    jl .rest
    mov si, ffp_x1
    call ffp_at
    call ffp_region
    mov [ffp_mr], al
    cmp al, [ffo + FFO_R_SLING_L]
    je .sling
    cmp al, [ffo + FFO_R_SLING_R]
    jne .bumper
.sling:
    mov ax, [ffp_mvn]
    cmp ax, [ffq + FFQ_SLING_MIN]
    jl .soft
    mov ax, [ffp_mn]
    mov bx, [ffq + FFQ_E_KICK]
    mov cx, [ffq + FFQ_SLING_V]
    call ffp_bounce
    mov al, [ffp_mr]
    sub al, [ffo + FFO_R_SLING_L]
    FP_EMIT FFEV_SLING, al
    jmp .leave
.soft:                          ; too gentle to fire it: a soft rubber
    mov bx, [ffq + FFQ_E_WALL]
    jmp .plain
.bumper:
    mov ax, [ffp_mn]
    mov bx, [ffq + FFQ_E_KICK]
    mov cx, [ffq + FFQ_BUMP_V]
    call ffp_bounce
    mov al, [ffp_mr]
    sub al, [ffo + FFO_R_BUMPER1]
    cmp al, 2
    jbe .b1
    xor al, al
.b1:
    FP_EMIT FFEV_BUMPER, al
    jmp .leave
.rest:
    mov ax, [ffp_mvn]
    cmp ax, [ffq + FFQ_REST_V]
    jge .hard
    mov ax, [ffp_mn]            ; a resting contact: no bounce at all, and a
    xor bx, bx                  ; slow ball is eased downhill
    xor cx, cx
    call ffp_bounce
    mov ax, [ffq + FFQ_CREEP_V]
    cmp [ffs_vx], ax
    jge .lv
    neg ax
    cmp [ffs_vx], ax
    jle .lv
    mov ax, [ffp_mnx]
    or ax, ax
    jz .lv
    jl .cm
    add word [ffs_vx], 2
    jmp short .lv
.cm:
    sub word [ffs_vx], 2
.lv:
    jmp .leave
.hard:
    mov bx, [ffq + FFQ_E_WALL]
    cmp byte [ffp_mat], FFMAT_WALL
    je .plain
    mov ax, [ffp_mn]
    mov bx, [ffq + FFQ_E_RUBBER]
    xor cx, cx
    call ffp_bounce
    mov ax, [ffp_hd]
    or ax, ax
    js .stand
    mov cl, al                  ; a drop target goes down
    mov bl, 1
    shl bl, cl
    not bl
    and [ffs_drops], bl
    FP_EMIT FFEV_DROP, al
    jmp short .leave
.stand:
    mov si, ffp_x1
    call ffp_at
    call ffp_region
    cmp al, [ffo + FFO_R_STANDUP1]
    jb .leave
    cmp al, [ffo + FFO_R_STANDUP4]
    ja .leave
    mov bx, [ffp_mvn]
    cmp bx, [ffq + FFQ_KICK_MIN]
    jl .leave
    sub al, [ffo + FFO_R_STANDUP1]
    FP_EMIT FFEV_STANDUP, al
    jmp short .leave
.plain:
    mov ax, [ffp_mn]
    xor cx, cx
    call ffp_bounce
.leave:
    ; first choice: leave from where the step began, along the new velocity
    mov cl, [ffp_half]
    mov ax, [ffs_vx]
    sar ax, cl
    cwd
    add ax, [ffs_x]
    adc dx, [ffs_x + 2]
    mov [ffp_qx], ax
    mov [ffp_qx + 2], dx
    mov ax, [ffs_vy]
    sar ax, cl
    cwd
    add ax, [ffs_y]
    adc dx, [ffs_y + 2]
    mov [ffp_qy], ax
    mov [ffp_qy + 2], dx
    mov al, [ffs_level]
    call ffp_cell
    jnz .pushout
    jmp ffp_take
.pushout:
    ; else push the new place out along the normal, half a unit a try
    mov cl, [ffq + FFQ_PUSH_SH]
    mov ax, [ffp_mnx]
    sar ax, cl
    mov [ffp_px], ax
    mov ax, [ffp_mny]
    sar ax, cl
    mov [ffp_py], ax
    mov ax, [ffq + FFQ_PUSH_MAX]
    mov [ffp_pn], ax
.try:
    cmp word [ffp_pn], 0
    je .stay
    dec word [ffp_pn]
    mov ax, [ffp_px]
    cwd
    add [ffp_x1], ax
    adc [ffp_x1 + 2], dx
    mov ax, [ffp_py]
    cwd
    add [ffp_y1], ax
    adc [ffp_y1 + 2], dx
    mov si, ffp_x1
    call ffp_at
    mov al, [ffs_level]
    call ffp_cell
    jnz .try
    jmp ffp_take
.stay:                          ; still inside something: stay where it began
    ret

; =============================================================================
; ffp_clamp - Sim.clamp(): |v| held under VMAX. -> AX = m, the speed's measure
; =============================================================================
ffp_clamp:
    call ffp_speed
    cmp ax, [ffq + FFQ_VMAX]
    jbe .r
    call ffp_slow
    jmp short ffp_clamp
.r:
    ret

; ffp_speed - AX = the model's measure of |v|: the greater of |vx| and |vy|
; plus (the lesser x 3) >> 3. Clobbers BX, CL, DX
ffp_speed:
    mov ax, [ffs_vx]
    or ax, ax
    jns .x
    neg ax
.x:
    mov dx, [ffs_vy]
    or dx, dx
    jns .y
    neg dx
.y:
    cmp ax, dx
    ja .m
    xchg ax, dx                 ; AX = the greater, DX = the lesser
.m:
    mov bx, dx
    shl dx, 1
    add dx, bx
    mov cl, 3
    shr dx, cl
    add ax, dx
    ret

; ffp_slow - v -= shr(v, 3), both components. Clobbers AX, CL
ffp_slow:
    mov cl, 3
    mov ax, [ffs_vx]
    FP_SHRZ
    sub [ffs_vx], ax
    mov ax, [ffs_vy]
    FP_SHRZ
    sub [ffs_vy], ax
    ret

; =============================================================================
; ffp_serve - Sim.serve()
; =============================================================================
ffp_serve:
    mov ax, [ffo + FFO_PL_X]
    mov [ffs_x], ax
    mov ax, [ffo + FFO_PL_X + 2]
    mov [ffs_x + 2], ax
    mov ax, [ffo + FFO_PL_RESTY]
    mov dx, [ffo + FFO_PL_RESTY + 2]
    sub ax, 512
    sbb dx, 0
    mov [ffs_y], ax
    mov [ffs_y + 2], dx
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov [ffs_level], ax
    mov word [ffs_state], FFST_PLAY
    mov word [ffs_gate], 1
    mov [ffs_charge], ax
    mov [ffs_reg], ax
    mov [ffs_fside], ax
    mov [ffs_fside + 2], ax
    mov [ffs_fside + 4], ax
    mov [ffs_bonus_hold], ax
    FP_EMIT FFEV_SERVE
    ret

; =============================================================================
; ffp_held - Sim.held(): the ball is in the hole, a wormhole, or waiting
; =============================================================================
ffp_held:
    dec word [ffs_timer]
    cmp word [ffs_bonus_hold], 0
    je .t
    mov ax, [ffq + FFQ_BONUS_T]
    sub ax, [ffq + FFQ_BONUS_MIN]
    cmp [ffs_timer], ax
    jge .t
    mov al, [ffs_lastkeys]
    not al
    and al, [ffs_keys]
    test al, FFI_LEFT | FFI_RIGHT | FFI_PLUNGE
    jz .t
    mov word [ffs_timer], 0     ; a key cuts the end-of-ball count short
.t:
    cmp word [ffs_timer], 0
    jg .r
    mov ax, [ffs_state]
    cmp ax, FFST_HOLE
    jne .worm
    cmp word [ffs_hole_serve], 0
    je .eject
    mov word [ffs_hole_serve], 0
    jmp ffp_serve
.eject:
    inc word [ffs_ejects]
    mov ax, [ffq + FFQ_EJECT_VX]
    test byte [ffs_ejects], 1
    jnz .e1
    neg ax
.e1:
    mov [ffs_vx], ax
    mov ax, [ffq + FFQ_EJECT_VY]
    mov [ffs_vy], ax
    mov ax, [ffq + FFQ_HOLE_COOL]
    mov [ffs_cool_hole], ax
    mov word [ffs_state], FFST_PLAY
    FP_EMIT FFEV_EJECT
    ret
.worm:
    cmp ax, FFST_WORM
    jne .drained
    mov ax, [ffs_worm_to]
    mov bx, 12
    mul bx
    add ax, ffo + FFO_WORM
    mov bx, ax
    mov si, bx
    call ffp_at
    call ffp_take
    mov ax, [bx + 8]
    imul word [ffq + FFQ_WORM_V]
    call ffp_r14
    mov [ffs_vx], ax
    mov ax, [bx + 10]
    imul word [ffq + FFQ_WORM_V]
    call ffp_r14
    mov [ffs_vy], ax
    mov ax, [ffq + FFQ_WORM_COOL]
    mov [ffs_cool_worm], ax
    mov word [ffs_state], FFST_PLAY
    mov al, [ffs_worm_to]
    inc al
    FP_EMIT FFEV_EJECT, al
    ret
.drained:
    cmp ax, FFST_DRAINED
    jne .r
    jmp ffp_serve
.r:
    ret

; ffp_near - is the ball within CX of the place at BX (two dwords), in the
; model's way: |dx| < r, |dy| < r and dx^2 + dy^2 < r^2. CF = 1: yes, and
; [ffp_dx], [ffp_dy] = the ball less the place. Clobbers AX, DX, SI, DI
ffp_near:
    mov ax, [ffs_x]
    mov dx, [ffs_x + 2]
    sub ax, [bx]
    sbb dx, [bx + 2]
    call .in
    jc .no
    mov [ffp_dx], ax
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    sub ax, [bx + 4]
    sbb dx, [bx + 6]
    call .in
    jc .no
    mov [ffp_dy], ax
    FP_DOT [ffp_dx], word [ffp_dx], [ffp_dy], word [ffp_dy]
    mov si, ax
    mov di, dx
    mov ax, cx
    mul cx
    cmp di, dx
    jb .yes
    ja .no
    cmp si, ax
    jb .yes
.no:
    clc
    ret
.yes:
    stc
    ret
.in:                            ; CF = 1 unless -CX < DX:AX < CX
    push bx
    mov bx, dx
    cwd
    cmp bx, dx
    pop bx
    jne .out
    mov dx, ax
    or dx, dx
    jns .p
    neg dx
.p:
    cmp dx, cx
    jae .out
    clc
    ret
.out:
    stc
    ret

; =============================================================================
; ffp_ball_step - Sim.ball_step(keys)
; =============================================================================
ffp_ball_step:
    mov ax, [ffs_x]             ; x0, y0
    mov [ffp_x0], ax
    mov ax, [ffs_x + 2]
    mov [ffp_x0 + 2], ax
    mov ax, [ffs_y]
    mov [ffp_y0], ax
    mov ax, [ffs_y + 2]
    mov [ffp_y0 + 2], ax
    ; --- 2. forces --------------------------------------------------------------
    cmp word [ffs_level], 0
    je .f0
    mov ax, [ffq + FFQ_G_RAMP]
    add [ffs_vy], ax
    mov ax, [ffs_y]             ; y < the ramp's crossing: its own slope
    mov dx, [ffs_y + 2]
    sub ax, [ffo + FFO_RAMP_CROSSY]
    sbb dx, [ffo + FFO_RAMP_CROSSY + 2]
    jge .drag0
    mov ax, [ffq + FFQ_RAMP_AX]
    sub [ffs_vx], ax
.drag0:
    jmp .drag
.f0:
    mov al, [ffs_reg]
    cmp al, [ffo + FFO_R_ORBIT_L]
    je .lane
    cmp al, [ffo + FFO_R_ORBIT_R]
    jne .open
.lane:
    mov ax, [ffq + FFQ_G]
    cmp word [ffs_vy], 0
    jge .l1
    mov ax, [ffq + FFQ_G_LANE]
.l1:
    add [ffs_vy], ax
    jmp .drag
.open:
    mov bx, [ffq + FFQ_G]
    add [ffs_vy], bx
    cmp al, [ffo + FFO_R_WELL]
    jne .drag
    cmp word [ffs_cool_hole], 0
    jne .drag
    mov ax, [ffo + FFO_HOLE_X]  ; the hole's pull
    sub ax, [ffs_x]
    mov [ffp_dx], ax
    mov dx, [ffo + FFO_HOLE_Y]
    sub dx, [ffs_y]
    mov [ffp_dy], dx
    call ffp_dir64
    call ffp_norm
    mov cx, [ffq + FFQ_WELL_G]
    mov ax, [ffp_dx]
    or ax, ax
    jns .w1
    neg ax
.w1:
    cmp ax, [ffq + FFQ_DISK_R]
    jge .w3
    mov ax, [ffp_dy]
    or ax, ax
    jns .w2
    neg ax
.w2:
    cmp ax, [ffq + FFQ_DISK_R]
    jge .w3
    mov cx, [ffq + FFQ_WELL_G_IN]
.w3:
    cmp word [ffs_mode], 2
    jne .w4
    mov ax, cx                  ; Gravity Shift: three times as hard
    shl cx, 1
    add cx, ax
.w4:
    mov ax, [ffp_nx]
    imul cx
    call ffp_r14
    add [ffs_vx], ax
    mov ax, [ffp_ny]
    imul cx
    call ffp_r14
    add [ffs_vy], ax
.drag:
    mov cl, [ffq + FFQ_DRAG_SH]
    mov ax, [ffs_vx]
    FP_SHRZ
    sub [ffs_vx], ax
    mov ax, [ffs_vy]
    FP_SHRZ
    sub [ffs_vy], ax
    call ffp_clamp
    mov [ffp_m], ax
    mov bl, [ffs_reg]           ; the scoop at an orbit's foot is sprung
    cmp bl, [ffo + FFO_R_FOOT_L]
    je .foot
    cmp bl, [ffo + FFO_R_FOOT_R]
    jne .mv
.foot:
    cmp word [ffs_vy], 0
    jle .mv
    cmp ax, [ffq + FFQ_FOOT_V]
    jle .mv
    cmp word [ffs_level], 0
    jne .mv
    mov cl, 2
    mov ax, [ffs_vx]
    FP_SHRZ
    sub [ffs_vx], ax
    mov ax, [ffs_vy]
    FP_SHRZ
    sub [ffs_vy], ax
.mv:
    ; --- 3. move ----------------------------------------------------------------
    mov ax, [ffp_m]
    cmp ax, [ffq + FFQ_SUB_V]
    jle .one
    mov ax, [ffs_vx]
    sar ax, 1
    mov dx, [ffs_vy]
    sar dx, 1
    mov cl, 1
    call ffp_move
    mov ax, [ffs_vx]
    mov bx, ax
    sar bx, 1
    sub ax, bx
    mov dx, [ffs_vy]
    mov bx, dx
    sar bx, 1
    sub dx, bx
    mov cl, 1
    call ffp_move
    jmp short .fl
.one:
    mov ax, [ffs_vx]
    mov dx, [ffs_vy]
    xor cl, cl
    call ffp_move
.fl:
    ; --- 4. flippers, 5. the moon ------------------------------------------------
    cmp word [ffs_level], 0
    je .fl0
    jmp .cl
.fl0:
..@ffp_t_flip0:
    xor ax, ax
    call ffp_flipper_hit
    mov ax, 1
    call ffp_flipper_hit
    mov ax, 2
    call ffp_flipper_hit
..@ffp_t_flip1:
    mov bx, [ffs_moon]
    mov cl, 3
    shl bx, cl
    add bx, ffo + FFO_MOON_POS
    mov cx, [ffo + FFO_MOON_R]
    call ffp_near
    jnc .cl
    mov ax, [ffp_dx]
    mov dx, [ffp_dy]
    call ffp_dir64
    mov [ffp_mn], ax
    mov bx, [ffq + FFQ_E_KICK]
    mov cx, [ffq + FFQ_MOON_V]
    call ffp_bounce
    FP_DOT [ffp_dx], word [ffp_nx], [ffp_dy], word [ffp_ny]
    call ffp_r14
    neg ax
    add ax, [ffo + FFO_MOON_R]  ; d = r - r14(dx nx + dy ny)
    jle .mo
    mov cx, ax
    imul word [ffp_nx]
    call ffp_r14
    cwd
    add [ffs_x], ax
    adc [ffs_x + 2], dx
    mov ax, cx
    imul word [ffp_ny]
    call ffp_r14
    cwd
    add [ffs_y], ax
    adc [ffs_y + 2], dx
.mo:
    FP_EMIT FFEV_MOON
.cl:
    call ffp_clamp              ; a flipper or a kicker may have passed the limit
    call ffp_here
    jz .over
    mov ax, [ffp_x0]            ; pinched: it stays put
    mov [ffs_x], ax
    mov ax, [ffp_x0 + 2]
    mov [ffs_x + 2], ax
    mov ax, [ffp_y0]
    mov [ffs_y], ax
    mov ax, [ffp_y0 + 2]
    mov [ffs_y + 2], ax
    inc word [ffs_reverts]
.over:
    ; --- 5. what the ball is over -------------------------------------------------
    mov si, ffs_x
    call ffp_at
    call ffp_region
    xor ah, ah
    mov bx, [ffs_reg]
    mov [ffp_was], bx
    mov [ffs_reg], ax
    mov [ffp_r], ax
    cmp word [ffs_level], 0
    jne .up
    jmp .floor
.up:                            ; on the ramp: back out of its mouth, or off its end
    cmp al, [ffo + FFO_R_RAMP_IN]
    jne .end
    FP_DOT [ffs_vx], word [ffo + FFO_RAMP_DX], [ffs_vy], word [ffo + FFO_RAMP_DY]
    or dx, dx
    jns .end
    xor al, al
    call ffp_cell
    jnz .upr
    mov word [ffs_level], 0
    FP_EMIT FFEV_RAMP_BACK
.upr:
    ret
.end:
    mov ax, [ffo + FFO_RAMP_ENDY] ; y > the ramp's end and x < 80
    mov dx, [ffo + FFO_RAMP_ENDY + 2]
    sub ax, [ffs_y]
    sbb dx, [ffs_y + 2]
    jge .upr
    cmp word [ffs_x + 2], 0
    jne .upr
    cmp word [ffs_x], 80 * 256
    jae .upr
    xor al, al
    call ffp_cell
    jnz .upr
    mov word [ffs_level], 0
    mov cl, 1
    mov ax, [ffs_vx]
    FP_SHRZ
    mov [ffs_vx], ax
    mov ax, [ffs_vy]
    FP_SHRZ
    mov [ffs_vy], ax
    FP_EMIT FFEV_RAMP_DONE
    ret
.floor:
    cmp al, [ffo + FFO_R_WELL]
    jne .nwell
    cmp word [ffs_cool_hole], 0
    jne .edge0
    mov bx, ffo + FFO_HOLE_X
    mov cx, [ffq + FFQ_CAP_R]
    call ffp_near
    jnc .edge0
    mov ax, [ffp_m]
    cmp ax, [ffq + FFQ_CAP_V]
    jge .edge0
    mov si, ffo + FFO_HOLE_X
    call ffp_at
    call ffp_take
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_HOLE
    mov ax, [ffq + FFQ_HOLE_HOLD]
    mov [ffs_timer], ax
    FP_EMIT FFEV_HOLE
    ret
.edge0:
    jmp .edge
.nwell:
    cmp al, [ffo + FFO_R_WORM_A]
    je .wormq
    cmp al, [ffo + FFO_R_WORM_B]
    jne .nworm
.wormq:
    cmp word [ffs_cool_worm], 0
    jne .edge0
    sub al, [ffo + FFO_R_WORM_A]
    xor ah, ah
    mov [ffp_kk], ax            ; k
    mov bx, 12
    mul bx
    add ax, ffo + FFO_WORM
    mov bx, ax
    mov cx, [ffq + FFQ_WORM_R]
    call ffp_near
    jnc .edge0
    mov si, bx
    call ffp_at
    call ffp_take
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_vy], ax
    mov word [ffs_state], FFST_WORM
    mov ax, 1
    sub ax, [ffp_kk]
    mov [ffs_worm_to], ax
    mov ax, [ffq + FFQ_WORM_HOLD]
    mov [ffs_timer], ax
    mov al, [ffp_kk]
    FP_EMIT FFEV_WORM, al
    ret
.nworm:
    cmp al, [ffo + FFO_R_RAMP_IN]
    jne .nramp
    FP_DOT [ffs_vx], word [ffo + FFO_RAMP_DX], [ffs_vy], word [ffo + FFO_RAMP_DY]
    call ffp_r14
    cmp ax, [ffq + FFQ_RAMP_VMIN]
    jle .edge0
    mov al, 1
    call ffp_cell
    jnz .edge0
    mov word [ffs_level], 1
    FP_EMIT FFEV_RAMP_IN
    jmp .edge
.nramp:
    cmp al, [ffo + FFO_R_DRAIN]
    jne .ndrain
    mov word [ffs_state], FFST_DRAINED
    mov ax, [ffq + FFQ_SERVE_T]
    mov [ffs_timer], ax
    FP_EMIT FFEV_DRAIN
    ret
.ndrain:
    cmp al, [ffo + FFO_R_KICKBACK]
    jne .nkick
    cmp word [ffs_kickback], 0
    je .edge1
    cmp word [ffs_vy], 0
    jle .edge1
    mov word [ffs_kickback], 0
    mov ax, [ffq + FFQ_KB_VY]
    neg ax
    mov [ffs_vy], ax
    mov ax, [ffq + FFQ_KB_VX]
    mov [ffs_vx], ax
    FP_EMIT FFEV_KICKBACK
.edge1:
    jmp .edge
.nkick:
    cmp al, [ffo + FFO_R_PLUNGER]
    jne .edge
    mov ax, [ffo + FFO_PL_RESTY] ; y > rest_y - PL_REST, and nearly still
    mov dx, [ffo + FFO_PL_RESTY + 2]
    sub ax, [ffq + FFQ_PL_REST]
    sbb dx, 0
    sub ax, [ffs_y]
    sbb dx, [ffs_y + 2]
    jge .edge
    mov ax, [ffs_vy]
    cmp ax, -64
    jle .edge
    cmp ax, 64
    jge .edge
    test byte [ffs_keys], FFI_PLUNGE
    jz .rel
    mov ax, [ffs_charge]
    cmp ax, [ffq + FFQ_PL_MAX]
    jge .edge
    inc word [ffs_charge]
    jmp short .edge
.rel:
    mov ax, [ffs_charge]
    or ax, ax
    jz .edge
    mul word [ffq + FFQ_PL_K]
    add ax, [ffq + FFQ_PL_V0]
    neg ax
    mov [ffs_vy], ax
    xor ax, ax
    mov [ffs_vx], ax
    mov [ffs_charge], ax
    FP_EMIT FFEV_PLUNGE
.edge:
    ; --- entering a region ----------------------------------------------------------
    mov ax, [ffp_r]
    mov bx, [ffp_was]
    cmp ax, bx
    jne .ed0
    jmp .gate
.ed0:
    cmp al, [ffo + FFO_R_TOPLANE1]
    jb .nlane
    cmp al, [ffo + FFO_R_TOPLANE3]
    ja .nlane
    sub al, [ffo + FFO_R_TOPLANE1]
    FP_EMIT FFEV_TOPLANE, al
    jmp .gate
.nlane:
    cmp al, [ffo + FFO_R_SPIN_L]
    je .spin
    cmp al, [ffo + FFO_R_SPIN_R]
    jne .nspin
.spin:
    sub al, [ffo + FFO_R_SPIN_L]
    xor ah, ah
    mov si, ax
    shl si, 1
    mov ax, [ffs_vy]
    or ax, ax
    jns .sp1
    neg ax
.sp1:
    cmp ax, [ffs_spin_v + si]
    jle .gate0
    mov [ffs_spin_v + si], ax
.gate0:
    jmp .gate
.nspin:
    cmp al, [ffo + FFO_R_ORBIT_L]
    je .orb
    cmp al, [ffo + FFO_R_ORBIT_R]
    jne .norb
.orb:
    cmp word [ffs_vy], 0
    jge .norb
    cmp bl, [ffo + FFO_R_SPIN_L]
    je .orb1
    cmp bl, [ffo + FFO_R_SPIN_R]
    jne .norb
.orb1:
    sub al, [ffo + FFO_R_ORBIT_L]
    FP_EMIT FFEV_ORBIT, al
    jmp short .gate
.norb:
    mov ax, [ffp_r]
    cmp al, [ffo + FFO_R_ARCH_TOP]
    jne .narch
    xor al, al
    cmp word [ffs_vx], 0
    jle .ar1
    inc al
.ar1:
    FP_EMIT FFEV_ARCH, al
    jmp short .gate
.narch:
    cmp al, [ffo + FFO_R_INLANE_L]
    je .inl
    cmp al, [ffo + FFO_R_INLANE_R]
    jne .ninl
.inl:
    sub al, [ffo + FFO_R_INLANE_L]
    FP_EMIT FFEV_INLANE, al
    jmp short .gate
.ninl:
    cmp al, [ffo + FFO_R_OUTLANE_L]
    je .outl
    cmp al, [ffo + FFO_R_OUTLANE_R]
    jne .noutl
.outl:
    sub al, [ffo + FFO_R_OUTLANE_L]
    FP_EMIT FFEV_OUTLANE, al
    jmp short .gate
.noutl:
    cmp al, [ffo + FFO_R_FEED]
    jne .gate
    cmp word [ffs_vy], 0
    jle .gate
    FP_EMIT FFEV_FEED
.gate:
    ; --- the plunger gate shuts behind the ball -------------------------------------
    cmp word [ffs_gate], 0
    je .r
    mov ax, [ffp_r]
    cmp al, [ffo + FFO_R_PLUNGER]
    je .r
    mov si, ffs_x
    call ffp_at
    call ffp_cxrow
    jc .shut
    mov bx, ffo + FFO_GATE
    call ffp_patch
    jnz .r
.shut:
    mov word [ffs_gate], 0
    FP_EMIT FFEV_LAUNCH
.r:
    ret

; =============================================================================
; ffp_step - Sim.step(keys): AL = the step's input byte (FFI_*)
; =============================================================================
ffp_step:
..@ffp_t_step0:
    add word [ffs_t], 1
    adc word [ffs_t + 2], 0
    mov word [ffs_nev], 0
    mov [ffs_keys], al
    call ffp_flippers_move
    cmp word [ffs_state], FFST_OVER
    jne .live
    jmp .last
.live:
    cmp word [ffs_cool_hole], 0
    je .c1
    dec word [ffs_cool_hole]
.c1:
    cmp word [ffs_cool_worm], 0
    je .c2
    dec word [ffs_cool_worm]
.c2:
    cmp word [ffs_nudge_cool], 0
    je .c3
    dec word [ffs_nudge_cool]
.c3:
    xor si, si                  ; the spinners turn on their own
.spin:
    mov ax, [ffs_spin_v + si]
    or ax, ax
    jz .sn
    add [ffs_spin_a + si], ax
    mov dx, [ffs_spin_a + si]
    cmp dx, [ffq + FFQ_SPIN_UNIT]
    jl .s1
    sub dx, [ffq + FFQ_SPIN_UNIT]
    mov [ffs_spin_a + si], dx
    push ax
    mov ax, si
    shr al, 1
    FP_EMIT FFEV_SPIN, al
    pop ax
.s1:
    mov dx, ax                  ; v -= (v >> SPIN_DECAY) + 1, not under 0
    mov cl, [ffq + FFQ_SPIN_DECAY]
    sar dx, cl
    inc dx
    sub ax, dx
    jg .s2
    xor ax, ax
.s2:
    mov [ffs_spin_v + si], ax
.sn:
    inc si
    inc si
    cmp si, 4
    jb .spin
    cmp word [ffs_drop_t], 0    ; the bank resets once the ball is clear of it
    je .st
    dec word [ffs_drop_t]
    jnz .st
    mov si, ffs_x
    call ffp_at
    call ffp_cxrow
    jc .dclear
    mov ax, [ffo + FFO_BANK]
    sub ax, 2
    cmp si, ax
    jl .dclear
    mov ax, [ffo + FFO_BANK + 2]
    sub ax, 2
    cmp di, ax
    jl .dclear
    mov ax, [ffo + FFO_BANK + 4]
    add ax, 2
    cmp si, ax
    jge .dclear
    mov ax, [ffo + FFO_BANK + 6]
    add ax, 2
    cmp di, ax
    jge .dclear
    mov word [ffs_drop_t], 1
    jmp short .st
.dclear:
    mov word [ffs_drops], 7Fh
.st:
    cmp word [ffs_state], FFST_PLAY
    je .play
    call ffp_held
    jmp .rules
.play:
    mov al, [ffs_lastkeys]      ; a nudge, on its press
    not al
    and al, [ffs_keys]
    mov bl, al
    test al, FFI_NL | FFI_NR | FFI_NU
    jz .slow
    cmp word [ffs_nudge_cool], 0
    jne .slow
    cmp word [ffs_level], 0
    jne .slow
    mov ax, [ffq + FFQ_NUDGE_COOL]
    mov [ffs_nudge_cool], ax
    mov ax, [ffq + FFQ_NUDGE]
    test bl, FFI_NL
    jz .n1
    sub [ffs_vx], ax
.n1:
    test bl, FFI_NR
    jz .n2
    add [ffs_vx], ax
.n2:
    test bl, FFI_NU
    jz .n3
    sub [ffs_vy], ax
.n3:
    FP_EMIT FFEV_NUDGE
.slow:
    cmp word [ffs_mode], 1      ; time dilation: in the slow zone the ball
    jne .go                     ; takes every other step
    test byte [ffs_t], 1
    jz .go
    cmp word [ffs_level], 0
    jne .go
    mov bx, ffo + FFO_SLOW
    mov ax, [ffs_x]
    mov dx, [ffs_x + 2]
    sub ax, [bx]
    sbb dx, [bx + 2]
    jl .go
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    sub ax, [bx + 4]
    sbb dx, [bx + 6]
    jl .go
    mov ax, [ffs_x]
    mov dx, [ffs_x + 2]
    sub ax, [bx + 8]
    sbb dx, [bx + 10]
    jge .go
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    sub ax, [bx + 12]
    sbb dx, [bx + 14]
    jl .rules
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

; =============================================================================
; ffp_reset - Sim.reset(): a new game
; =============================================================================
ffp_reset:
    push ds
    pop es
    mov di, ffs_z0
    mov cx, (ffs_z1 - ffs_z0) / 2
    xor ax, ax
    rep stosw
    mov word [ffs_state], FFST_DRAINED
    inc ax
    mov [ffs_timer], ax         ; serve on the first step
    mov [ffs_gate], ax
    mov [ffs_ball], ax
    mov [ffs_mult], ax
    mov [ffs_next_mode], ax
    mov [ffs_kickback], ax
    mov [ffs_hawk], ax
    mov word [ffs_drops], 7Fh
    mov word [ffs_moon], 3
    mov word [ffs_hitdrop], -1
    mov word [ffs_last_orbit], -1
    ret
