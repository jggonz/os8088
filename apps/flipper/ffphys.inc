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
    cmp dx, 3
    ja .far                     ; (y >> 2 is over 16 bits: past the last row)
    mov bx, [ffp_qy + 1]        ; THE ROW BY TABLE (ffp_setup, ffp_rowt): the
    shl bx, 1                   ; multiply's own answer for y's top nine
    and bl, 0FCh                ; bits, and where in the bottom nine it steps
    mov ax, [ffp_qy]
    and ax, 1FFh
    mov di, [ffp_rowt + bx]
    cmp ax, [ffp_rowt + bx + 2]
    jb .r
    inc di
.r:
    mov [ffp_rowu], di          ; (the row before it is held to the grid)
    FP_ROWS di
    jb .in
    mov di, [ffp_rows]
    dec di
.in:
    clc
    ret
.far:
    mov word [ffp_rowu], 0FFFFh
    mov di, [ffp_rows]
    dec di
    clc
    ret
.out:
    stc
    ret

ffp_mfastw:
    FP_MFAST ffp_x0, 0          ; a whole move: where the step began
ffp_mfast0:
    FP_MFAST ffp_x0, 1          ; the first half of two
ffp_mfast1:
    FP_MFAST ffp_xs, 1          ; the second
; -----------------------------------------------------------------------------
; ffp_mhit - FP_MFAST found the cell AL solid: the place tried is the ball's and
; the move's start is at [bx]. THE USUAL WALL IN REGISTERS (FLIPPER-SPEC 91): a
; ball that rests or creeps on anything, and a bounce off plain wall - no event,
; no region asked - reflected and let go from the start along the new velocity
; without the place put back first. What is left - a kicker, rubber, a leave
; that is not free - is ffp_move's own lines, from .slow or .lgen. -> CF = 1,
; ZF = 1. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffp_mhit:
..@ffp_mv_hit:
    mov byte [ffp_vdirty], 1
    mov [ffp_mst], bx
    mov [ffp_mat], al
    mov word [ffs_hitdrop], -1
    and ax, 63
    shl ax, 1
    add ax, [ffe_l + FFL_TRIG]
    mov bx, ax
    mov bp, [bx + FFG_NORMX]    ; BP, DI = the normal
    mov di, [bx + FFG_NORMY]
    mov ax, [ffs_vx]            ; DX = vn
    imul bp
    push dx
    mov si, ax
    mov ax, [ffs_vy]
    imul di
    add ax, si
    pop si
    adc dx, si
    FP_R14D
    or dx, dx
    jge .leave
    mov ax, dx                  ; AX = -vn, the speed into the surface
    neg ax
    mov cl, [ffp_mat]
    cmp cl, FFMAT_KICK << 6
    jb .nk
    cmp ax, [ffq + FFQ_KICK_MIN]
    jge .slowj
.nk:
    mov ch, 1
    mov si, dx                  ; SI = j: vn itself for a resting contact,
    cmp ax, [ffq + FFQ_REST_V]
    jl .j
    xor cl, FFMAT_WALL << 6
    cmp cl, 64                  ; r8(vn x (256 + E_WALL)) for plain wall
    jae .slowj
    mov ax, [ffq + FFQ_E_WALL]
    add ax, 256
    imul dx
    add ax, 80h
    adc dx, 0
    mov al, ah
    mov ah, dl
    mov si, ax
    xor ch, ch
.j:
    mov ax, si
    imul bp
    FP_R14D
    sub [ffs_vx], dx
    mov ax, si
    imul di
    FP_R14D
    sub [ffs_vy], dx
    or ch, ch                   ; a resting contact on a slope: a slow ball is
    jz .leave                   ; eased downhill
    or bp, bp
    jz .leave
    mov ax, [ffs_vx]
    FP_ABS
    cmp ax, [ffq + FFQ_CREEP_V]
    jge .leave
    mov ax, 2
    or bp, bp
    jg .cr
    neg ax
.cr:
    add [ffs_vx], ax
.leave:
    ; leave from where the step began, along the new velocity: FP_MFAST's test,
    ; the place written when it is good and not before
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    cmp byte [ffp_half], 0
    je .whole
    sar si, 1
    sar di, 1
.whole:
    mov bx, [ffp_mst]
    mov ax, di
    cwd
    add ax, [bx + 4]
    adc dx, [bx + 6]
    cmp dx, 3
    ja .fail
    mov cx, ax                  ; BP:CX = y
    mov bp, dx
    mov bl, ah
    mov bh, dl
    shl bx, 1
    and bl, 0FCh
    and ax, 1FFh
    mov di, [ffp_rowt + bx]
    cmp ax, [ffp_rowt + bx + 2]
    jb .r
    inc di
.r:
    FP_ROWS di
    jae .fail
    mov bx, [ffp_mst]
    mov ax, si
    cwd
    add ax, [bx]
    adc dx, [bx + 2]
    mov si, ax                  ; DX:SI = x
    or dh, dh
    jnz .fail
    mov al, ah
    mov ah, dl
    shr ax, 1
    cmp ax, 160
    jae .fail
    mov bx, di
    shl bx, 1
    mov bx, [ffp_r160 + bx]
    add bx, ax
    mov es, [ffe_l + FFL_MAP0]
    cmp byte [es:bx], 0
    jne .fail
    mov bl, [ffp_rowf + di]
    or bl, bl
    jnz .sp
.free:
    mov [ffs_y], cx
    mov [ffs_y + 2], bp
    mov [ffs_x], si
    mov [ffs_x + 2], dx
    shr di, 1                   ; the regions' cell: (row >> 1, column >> 1)
    shr ax, 1
    mov cx, di
    mov ah, cl
    mov [ffp_ckey], ax
    mov byte [ffp_clean], 1
    xor ax, ax
    stc
    ret
.sp:                            ; a row the gate's patch or the bank is on
    test bl, 1
    jz .sp2
    cmp ax, [ffp_sg0]
    jb .sp2
    cmp ax, [ffp_sg1]
    jb .fail
.sp2:
    test bl, 2
    jz .free
    cmp ax, [ffp_sb1]
    jae .free
.fail:                          ; not that way: ffp_move's lines go on from here
    cmp word [ffp_mst], ffs_x   ; (they sent it: all of what is below is done)
    je .lgenj
    call .back
    mov word [ffp_hd], -1
    mov al, [ffp_mat]
    and ax, 63
    call ffp_norm
    mov ax, [ffp_nx]
    mov [ffp_mnx], ax
    mov ax, [ffp_ny]
    mov [ffp_mny], ax
    call ffp_move.lgen
    jmp short .made
.lgenj:
    jmp ffp_move.lgen
.slowj:
    call .back
    mov al, [ffp_mat]
    call ffp_move.hit
.made:
    xor ax, ax
    stc
    ret
.back:                          ; the place tried at ffp_x1, the ball back at the
    push ds                     ; start
    pop es
    mov byte [ffp_clean], 0
    mov si, ffs_x
    mov di, ffp_x1
    mov cx, 4
    rep movsw
    mov si, [ffp_mst]
    mov di, ffs_x
    mov cx, 4
    rep movsw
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
    shl bx, 1
    mov bx, [ffp_r160 + bx]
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
    jmp [ffth + FFTH_CELL]        ; (what a table has over the map: its gate, its
                                ; bank: AL, ZF as this routine's)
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
    cmp bx, [ffp_regb]
    jae .off
    mov es, [ffe_l + FFL_MAP1]
    add bx, [ffth + FFTH_REGO]  ; (behind a table's second map, or alone)
    mov al, [es:bx]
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

; ffp_fnorm - a flipper's FACE's normal (Sim.flipper_hit's own lines): the
; angle's cosine and sine in [ffp_c], [ffp_s], BX = the flipper's record, CX =
; the side (1 or -1) -> [ffp_nx], [ffp_ny], and AX = ny. Clobbers DX, SI, DI
ffp_fnorm:
    or cx, cx
    jl .fneg
    FP_DOTS [ffp_c], word [bx + FFF_TSIN], [ffp_s], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_nx], ax
    FP_DOT [ffp_s], word [bx + FFF_TSIN], [ffp_c], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_ny], ax
    ret
.fneg:
    FP_DOT [ffp_c], word [bx + FFF_TSIN], [ffp_s], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_nx], ax
    FP_DOTS [ffp_s], word [bx + FFF_TSIN], [ffp_c], word [bx + FFF_TCOS]
    call ffp_r14
    mov [ffp_ny], ax
    ret

; ffp_nfill - ONE MORE PLACE of the faces' normals, both sides (FLIPPER-SPEC
; 37): the engine calls it once an image that is not long until every place
; of every flipper is there - 532 images, 1.7k clocks each by the instruction
; count - so that a launch does not wait for the table (1,064 normals were
; 0.25 s of one) and a strike finds its entry made. The angle is the hit's
; (.near's lines), the normal ffp_fnorm's. Clobbers everything but DS; the
; hit's own [ffp_c], [ffp_s], [ffp_nx], [ffp_ny] are put back
ffp_nfill:
    mov si, [ffp_nfi]           ; SI = 2 i, the flipper
    cmp si, [ffe_nfl2]
    jb .f
    ret                         ; (all there)
.f:
    mov bp, [ffp_nfp]           ; BP = the place
    mov di, [ffp_ntb + si]
    or di, di
    jz .next                    ; (the pool had no room for this flipper)
    mov ax, bp
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add di, ax
    mov ax, si
    shr ax, 1
    mov bl, FFF_SIZE
    mul bl
    add ax, ffo + FFO_FLIP
    mov bx, ax                  ; BX = the flipper's record
    push word [ffp_c]
    push word [ffp_s]
    push word [ffp_nx]
    push word [ffp_ny]
    mov ax, bp                  ; a = (rest + dir x p) & 1023
    cmp word [bx + FFF_DIR], 0
    jg .a1
    neg ax
.a1:
    add ax, [bx + FFF_REST]
    and ax, 1023
    push si
    push di
    mov dx, [ffe_l + FFL_TRIG]
    mov si, ax
    shl si, 1
    add si, dx
    mov cx, [si + FFG_SIN]
    mov [ffp_s], cx
    add ax, 256
    and ax, 1023
    mov si, ax
    shl si, 1
    add si, dx
    mov cx, [si + FFG_SIN]
    mov [ffp_c], cx
    mov cx, 1
    call ffp_fnorm
    pop di
    mov [di + 2], ax
    mov ax, [ffp_nx]
    mov [di], ax
    push di
    mov cx, -1
    call ffp_fnorm
    pop di
    mov [di + 6], ax
    mov ax, [ffp_nx]
    mov [di + 4], ax
    pop si
    pop word [ffp_ny]
    pop word [ffp_nx]
    pop word [ffp_s]
    pop word [ffp_c]
    inc bp
    cmp bp, [ffq + FFQ_SWING0 + si]
    jbe .keep
.next:
    xor bp, bp
    inc si
    inc si
    mov [ffp_nfi], si
.keep:
    mov [ffp_nfp], bp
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
;
; A FLIPPER THAT HAS STOPPED IS NOT RUN (FLIPPER-SPEC 91): one whose last step
; left it where it was, still, at its rest or at its swing's end, would be left
; so by every step until its key changes - down, w + ACC is over the end and is
; cut to 0 there; up, the same at 0 - and [ffp_fst] says so. So does a tilt,
; which is a key let go. With no key changed since the last look and all of
; them stopped the step is two compares: at rest, and with a ball CRADLED on a
; flipper held up, which ran the whole of it
; =============================================================================
ffp_flippers_move:
    and al, FFI_LEFT | FFI_RIGHT
    cmp word [ffs_tilted], 0    ; (a tilt holds them down)
    je .nt
    xor al, al
.nt:
    cmp al, [ffp_fkeys]
    jne .slow
    cmp byte [ffp_frest], 0
    je .slow
    ret
.slow:
    mov ah, al                  ; AH = the keys that changed
    xor ah, [ffp_fkeys]
    mov [ffp_fkeys], al
    mov di, ax                  ; DI = both
    mov bp, 1                   ; BP = 0: one of them is moving
    xor bx, bx                  ; BX = 2 i
    mov si, ffo + FFO_FLIP
    jmp short .f
.st:
    mov byte [ffp_fst + bx], 1
.p4:
    add si, FFF_SIZE
    inc bx
    inc bx
    cmp bx, [ffe_nfl2]
    jae .r
.f:
    mov dx, di
    cmp byte [ffp_fst + bx], 0
    je .run
    test dh, [si + FFF_KEY]
    jz .p4
    mov byte [ffp_fst + bx], 0
.run:
    mov ax, [ffs_fw + bx]       ; w
    test dl, [si + FFF_KEY]
    jz .down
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
    cmp word [ffs_fcap + bx], 0 ; a capped stroke is a slow stroke: the rate
    je .go                      ; held to cap x WCAP_K / 1024, WCAP_MIN at
    cmp ax, [ffp_wcl + bx]      ; least - worked out ONCE, where the cap was
    jle .go                     ; set (ffp_flipper_cap: 7FFFh with WCAP_K 0),
    mov ax, [ffp_wcl + bx]      ; not multiplied every step of the stroke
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
    jg .p5
    mov word [ffs_fcap + bx], 0 ; p <= p0: the stroke is over, and the next
    jl .p5                      ; one sets its own cap
    or ax, ax                   ; it did not move and has no speed: stopped, if
    jnz .p5                     ; it is at an end (a stroke turned in the air
    or cx, cx                   ; passes through a step like this)
    jz .stj
    cmp cx, [ffq + FFQ_SWING0 + bx]
    jne .p5
.stj:
    jmp .st
.p5:
    xor bp, bp
    jmp .p4
.r:
    mov ax, bp
    mov [ffp_frest], al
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
;   ffp_flipper_hitb   after a strike on the way up, the ball's speed is
;                      drawn down to the cap an eighth at a time, while the
;                      cap is under VMAX.
; CAP0 = 0 switches all of it off.
; -----------------------------------------------------------------------------
; ffp_flipper_cap - SI = 2 i. Clobbers AX, BX, CL, DX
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
    mov bx, 7FFFh               ; the stroke's rate under this cap, for every
    cmp word [ffq + FFQ_WCAP_K], 0 ; step of it (ffp_flippers_move): the
    je .wl                      ; model's (cap x WCAP_K) >> 10, WCAP_MIN at
    mul word [ffq + FFQ_WCAP_K] ; least
    mov cl, 10
    shr ax, cl
    mov cl, 6
    shl dx, cl
    or ax, dx
    mov bx, ax
    cmp bx, [ffq + FFQ_WCAP_MIN]
    jge .wl
    mov bx, [ffq + FFQ_WCAP_MIN]
.wl:
    mov [ffp_wcl + si], bx
.r:
    ret

; =============================================================================
; ffp_flipper_hit - Sim.flipper_hit(i): AX = i. The tapered capsule in the
; flipper's own frame, the swept test by the side remembered, the surface's
; velocity, the grip. Clobbers everything but DS (BP too)
;
; Two ways in: ffp_flipper_hit for a ball anywhere, and ffp_flipper_hitb, which
; is asked with SI = 2 i, for one whose whole units are inside this flipper's band (ffp_fband): it is then
; within a box and a unit of the pivot, a word's worth, and the high words are
; not looked at. The box is [ffp_fbox]'s four words (ffp_setup: FBOX either
; side of the pivot, or the model's fitted box with FBOX_FIT).
;
; IN REGISTERS FROM END TO END (FLIPPER-SPEC 91). To the hit: BP and DI the
; ball from the pivot, BX and CX the cosine and sine, then DI = aw, CX = its
; side, DX = u, then r and the depth. From .hit: BP and DI the normal, BX and
; CX the ball's velocity off the surface's, SI what is multiplied. The model
; puts the ball off the face last; it is done first here, while the depth is in
; DX: the place and the velocity do not read each other.
; =============================================================================
ffp_flipper_hit:
    mov si, ax
    shl si, 1
    mov bx, [ffp_ftab + si]
    mov ax, [ffs_x]
    mov dx, [ffs_x + 2]
    sub ax, [bx + FFF_PX]
    sbb dx, [bx + FFF_PX + 2]
    mov cx, dx
    cwd
    cmp cx, dx
    jne .away                   ; (not a word's worth: far outside)
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    sub ax, [bx + FFF_PY]
    sbb dx, [bx + FFF_PY + 2]
    mov cx, dx
    cwd
    cmp cx, dx
    je ffp_flipper_hitb.in
.away:
    mov byte [ffp_fsz], 0
    mov word [ffs_fside + si], 0
    ret

ffp_flipper_hitb:
    mov bx, [ffp_ftab + si]
.in:
    mov byte [ffp_fsz], 0       ; (a side may be set: see .fnone)
    mov di, si
    shl di, 1
    shl di, 1                   ; DI = 8 i: its box
    mov ax, [ffs_x]             ; rx, ry: the ball from the pivot, in the box
    sub ax, [bx + FFF_PX]
    cmp ax, [ffp_fbox + di]
    jl .away
    cmp ax, [ffp_fbox + di + 2]
    jg .away
    mov bp, ax                  ; BP = rx
    mov ax, [ffs_y]
    sub ax, [bx + FFF_PY]
    cmp ax, [ffp_fbox + di + 4]
    jl .away
    cmp ax, [ffp_fbox + di + 6]
    jle .near
.away:
    mov word [ffs_fside + si], 0
    ret
.turn:                          ; THE ANGLE'S COSINE AND SINE ARE KEPT for the
    mov [ffp_cp + si], ax       ; place the flipper is in (a ball cradled on
    cmp word [bx + FFF_DIR], 0  ; one asks at every step): a = (rest + dir x p)
    jg .a1                      ; & 1023
    neg ax
.a1:
    add ax, [bx + FFF_REST]
    and ax, 1023
    mov bx, ax
    shl bx, 1
    add bx, [ffe_l + FFL_TRIG]
    mov cx, [bx + FFG_SIN]
    mov [ffp_cs + si], cx
    add ax, 256
    and ax, 1023
    mov bx, ax
    shl bx, 1
    add bx, [ffe_l + FFL_TRIG]
    mov bx, [bx + FFG_SIN]
    mov [ffp_cc + si], bx
    jmp short .turned
.near:
    mov di, ax                  ; DI = ry
    mov [ffp_ry], ax
    mov [ffp_rx], bp
    mov ax, [ffs_fp + si]
    cmp ax, [ffp_cp + si]
    jne .turn
    mov cx, [ffp_cs + si]       ; CX = s
    mov bx, [ffp_cc + si]       ; BX = c
.turned:
    mov [ffp_i2], si
    mov ax, bp                  ; wv = r14(ry c - rx s): across the flipper
    imul cx
    push dx
    mov si, ax
    mov ax, di
    imul bx
    sub ax, si
    pop si
    sbb dx, si
    FP_R14D
    mov [ffp_wv], dx
    mov ax, bp                  ; u = r14(rx c + ry s): along it
    imul bx
    push dx
    mov si, ax
    mov ax, di
    imul cx
    add ax, si
    pop si
    adc dx, si
    FP_R14D                     ; DX = u
    mov si, [ffp_i2]
    mov bx, [ffp_ftab + si]
    mov di, [ffp_wv]            ; DI = aw, CX = sn
    mov cx, 1
    or di, di
    jns .aw
    neg di
    neg cx
.aw:
    cmp word [ffs_fd + si], 0   ; (a stroke beginning with the ball in the
    jle .nc                     ; box: ffp_flipper_cap's own first tests)
    cmp word [ffs_fcap + si], 0
    jne .nc
    mov [ffp_u], dx
    push cx
    call ffp_flipper_cap
    pop cx
    mov bx, [ffp_ftab + si]
    mov dx, [ffp_u]
.nc:
    or dx, dx
    jl .ends0
    cmp dx, [bx + FFF_LEN]
    jle .side
.ends0:
    jmp .ends
.side:
    ; --- alongside: 0 <= u <= len ---------------------------------------------
    mov ax, [ffs_fside + si]    ; side
    or ax, ax
    jz .touch
    cmp ax, cx
    je .touch
    mov cx, ax                  ; the centre line passed through the ball
    mov ax, dx
    imul word [bx + FFF_TAPER]
    add ax, 8000h
    adc dx, 0
    neg dx
    add dx, [bx + FFF_RB]       ; DX = r = rb - r16(u x taper)
    add dx, di
    jmp short .dep
.touch:
    mov ax, di                  ; aw - SKIN >= rb, and r is rb at the most:
    sub ax, [ffq + FFQ_SKIN]    ; clear of the face, with no multiply
    cmp ax, [bx + FFF_RB]
    jge .face
    mov ax, dx
    imul word [bx + FFF_TAPER]
    add ax, 8000h
    adc dx, 0
    neg dx
    add dx, [bx + FFF_RB]
    mov ax, dx
    add ax, [ffq + FFQ_SKIN]
    cmp di, ax
    jge .face
    sub dx, di                  ; depth = r - aw if aw < r else 0
    jg .dep
    xor dx, dx
.dep:
    mov [ffs_fside + si], cx
    ; THE FACE'S NORMAL depends on the flipper's place and the side alone, so
    ; it is KEPT (FLIPPER-SPEC 37): a table by the place, both sides, every
    ; entry ffp_fnorm's - the model's own four multiplies. An entry is worked
    ; out the first time a strike meets it or by ffp_nfill, whichever is first;
    ; 8000h, which no 1.14 component is, says "not yet". A flipper the table
    ; had no room for is worked out every time
    mov di, [ffp_ntb + si]
    or di, di
    jz .fcalc
    mov ax, [ffs_fp + si]       ; (the place .near had the angle for: nothing
    shl ax, 1                   ; moves a flipper inside its own test)
    shl ax, 1
    shl ax, 1
    add di, ax
    or cx, cx
    jge .ft1
    add di, 4
.ft1:
    mov bp, [di]
    cmp bp, 8000h
    je .ffill
    mov di, [di + 2]
    jmp short .hit
.face:
    mov [ffs_fside + si], cx    ; (the normal is the hit's alone)
    ret
.fcalc:
    mov di, ffp_du              ; (kept nowhere: a place to write it)
.ffill:
    push dx
    push di
    mov ax, [ffp_cc + si]
    mov [ffp_c], ax
    mov ax, [ffp_cs + si]
    mov [ffp_s], ax
    call ffp_fnorm
    pop di
    pop dx
    mov si, [ffp_i2]
    mov bp, [ffp_nx]
    mov [di], bp
    mov [di + 2], ax
    mov di, ax
.hit:
..@ffp_t_fhit:
    ; --- IT IS STRUCK: BP, DI the normal, DX the depth, SI = 2 i, BX its record
    mov byte [ffp_vdirty], 1
    or dx, dx
    jz .np                      ; (r14(0) = 0: the ball is not moved)
    mov byte [ffp_clean], 0
    mov cx, dx
    mov ax, dx
    imul bp
    FP_R14D
    mov ax, dx
    cwd
    add [ffs_x], ax
    adc [ffs_x + 2], dx
    mov ax, cx
    imul di
    FP_R14D
    mov ax, dx
    cwd
    add [ffs_y], ax
    adc [ffs_y + 2], dx
.np:
    ; the velocity off the surface's, which is w x arm with wk = dir x fd x K_W:
    ; BX = rvx, CX = rvy (a still flipper's surface is still)
    mov ax, [ffs_fd + si]
    or ax, ax
    jz .stand
    imul word [ffq + FFQ_K_W]
    cmp word [bx + FFF_DIR], 0
    jg .w1
    neg ax
.w1:
    mov cx, ax                  ; CX = wk
    mov ax, [ffp_ry]
    neg ax
    imul cx
    add ax, 8000h
    adc dx, 0
    mov bx, [ffs_vx]
    sub bx, dx
    mov ax, [ffp_rx]
    imul cx
    add ax, 8000h
    adc dx, 0
    mov cx, [ffs_vy]
    sub cx, dx
    jmp short .vn
.stand:
    mov bx, [ffs_vx]
    mov cx, [ffs_vy]
.vn:
    mov ax, bx                  ; DX = vn (.rel's lines), into the surface under 0
    imul bp
    push dx
    mov si, ax
    mov ax, cx
    imul di
    add ax, si
    pop si
    adc dx, si
    FP_R14D
    or dx, dx
    jge .rj
    mov si, [ffp_i2]
    cmp word [ffs_fd + si], 0
    jne .jb
    mov [ffp_vn0], dx
    mov ax, dx
    add ax, [ffq + FFQ_FLIP_REST]
    jle .jb
    mov si, dx                  ; resting on a still flipper: j = vn, no bounce
    xor ax, ax                  ; (and vn - j is 0)
    jmp short .jv
.rj:
    jmp .r
.jb:
    push dx
    mov ax, [ffq + FFQ_E_FLIP]
    add ax, 256
    imul dx
    add ax, 80h                 ; (r8)
    adc dx, 0
    mov al, ah
    mov ah, dl
    mov si, ax                  ; SI = j
    pop ax
    sub ax, si
    cmp si, -8500               ; (past what the grip's short way is proved for)
    jge .jv
    mov ax, 8000h
.jv:
    push ax                     ; vn - j, kept for the grip
    mov ax, si
    imul bp
    FP_R14D
    sub [ffs_vx], dx
    sub bx, dx                  ; (the velocity off the surface's, kept up)
    mov ax, si
    imul di
    FP_R14D
    sub [ffs_vy], dx
    sub cx, dx
    ; A LITTLE GRIP: the sliding speed decays. t = rv - r14(vn2 n), with vn2 =
    ; r14(rv . n) AFTER the bounce, and shr(t x FRIC_N, 7) comes off. vn2 IS
    ; vn - j BUT FOR 2 AT THE MOST (a unit normal's roundings: FLIPPER-SPEC 91
    ; has the bound), so t is right to 2, and t x FRIC_N to 6: unless it stands
    ; within 6 of a multiple of 128 the shift is what it would have been, and
    ; the two products of vn2 are not made. Near one, .exact makes them
    pop si
    cmp si, 8000h
    je .exact
    mov ax, si
    imul bp
    FP_R14D
    push bx
    sub bx, dx                  ; BX = tx, or 2 from it
    mov ax, si
    imul di
    FP_R14D
    push cx
    sub cx, dx                  ; CX = ty
%macro FP_GRIP 1
    FP_ABS
    cmp ax, [ffp_grl]
    jae .exact2
    mov si, ax
    and si, [ffp_gr3]
    shl ax, 1
%1  add ax, si                  ; (FRIC_N 1: sub, ffp_setup's)
    shl ax, 1                   ; AH = the shift's answer, AL = twice the rest
    cmp al, 12
    jb .exact2
    cmp al, 255 - 13
    ja .exact2
    mov al, ah
    xor ah, ah
    xor ax, dx
    sub ax, dx
%endmacro
    mov ax, bx
    FP_GRIP ..@ffp_grx:
    mov bx, ax
    mov ax, cx
    FP_GRIP ..@ffp_gry:
    add sp, 4
    sub [ffs_vx], bx
    sub [ffs_vy], ax
    jmp short .gripped
.exact2:
    pop cx
    pop bx
.exact:
    call .rel
    mov si, dx                  ; SI = vn2
    mov ax, dx
    imul bp
    FP_R14D
    sub bx, dx                  ; tx = rvx - r14(vn2 nx)
    mov ax, si
    imul di
    FP_R14D
    sub cx, dx                  ; ty = rvy - r14(vn2 ny)
    mov ax, bx
    call .grip
    sub [ffs_vx], ax
    mov ax, cx
    call .grip
    sub [ffs_vy], ax
.gripped:
    mov si, [ffp_i2]
    mov ax, [ffs_fd + si]
    or ax, ax
    jle .still
..@ffp_t_pw0:                   ; fd > 0, a stroke's cap (the header above
    mov cx, [ffs_fcap + si]     ; ffp_flipper_cap): the speed drawn down to it.
    jcxz .ev                    ; The cap is under VMAX, so the step's own limit
    cmp cx, [ffq + FFQ_VMAX]    ; has nothing left to do
    jge .ev
    call ffp_limit
    mov byte [ffp_vdirty], 0
..@ffp_t_pw1:
.ev:
    mov ax, [ffp_i2]
    shr ax, 1
    mov ah, FFEV_FLIP
    jmp ffp_emit
.still:
    jnz .r                      ; fd == 0, slow into it and slow across: eased
    mov ax, [ffq + FFQ_REST_V]  ; off a round end, as in ffp_move
    neg ax
    cmp [ffp_vn0], ax
    jle .r
    mov ax, [ffq + FFQ_CREEP_V]
    cmp [ffs_vx], ax
    jge .r
    neg ax
    cmp [ffs_vx], ax
    jle .r
    or bp, bp
    jg .plus
    jl .minus
    cmp word [ffp_cc + si], 0   ; dead level: toward the tip
    jge .plus
.minus:
    sub word [ffs_vx], 2
    ret
.plus:
    add word [ffs_vx], 2
.r:
    ret
.rel:                           ; DX = r14(BX x BP + CX x DI). Clobbers AX, SI
    mov ax, bx
    imul bp
    push dx
    mov si, ax
    mov ax, cx
    imul di
    add ax, si
    pop si
    adc dx, si
    FP_R14D
    ret
.gneg:
    neg ax
    call .grip
    neg ax
    ret
.grip:                          ; AX = shr(AX x FRIC_N, 7), toward zero. FRIC_N is
    or ax, ax                   ; 1, 2 or 3 and is an addition or less: a shift
    js .gneg                    ; of a word under 32,768 while |AX| is under
    cmp ax, [ffp_grl]           ; [ffp_grl] (ffp_setup: 0 for any other FRIC_N)
    jae .gmul
    mov dx, ax
    and dx, [ffp_gr3]
    shl ax, 1
..@ffp_grz:
    add ax, dx
    shl ax, 1
    mov al, ah
    xor ah, ah
    ret
.gmul:
    mul word [ffq + FFQ_FRIC_N]
    shl ax, 1
    rcl dx, 1
    mov al, ah
    mov ah, dl
    ret
.ends:
    ; --- off an end: a round cap -----------------------------------------------
    mov word [ffs_fside + si], 0
    mov ax, dx                  ; du
    mov cx, [bx + FFF_RB]       ; CX = r
    or ax, ax
    jle .e1
    sub ax, [bx + FFF_LEN]
    mov cx, [bx + FFF_RT]
.e1:
    mov [ffp_du], ax
    or ax, ax
    jns .e2
    neg ax
.e2:
    cmp ax, cx                  ; ad < r and aw < r
    jge .r
    cmp di, cx
    jge .r
    imul ax                     ; du^2 + wv^2 < r^2
    mov bx, ax
    mov bp, dx
    mov ax, di
    imul di
    add bx, ax
    adc bp, dx
    mov ax, cx
    imul cx
    cmp bp, dx
    ja .r
    jb .e5
    cmp bx, ax
    jae .r
.e5:
    mov bx, [ffp_cc + si]
    mov bp, [ffp_cs + si]
    push cx
    mov cx, [ffp_wv]
    FP_DOTS [ffp_du], bx, cx, bp
    FP_R14D
    push dx                     ; dxw
    FP_DOT [ffp_du], bp, cx, bx
    FP_R14D                     ; DX = dyw
    pop ax
    mov bx, dx
    mov cx, ax
    push bx
    push cx
    call ffp_dir64
    call ffp_norm
    pop bx                      ; BX, CX = dxw, dyw; BP, DI the normal
    pop cx
    mov bp, [ffp_nx]
    mov di, [ffp_ny]
    call .rel
    pop cx
    sub cx, dx                  ; depth = r - r14(d . n), not under 0
    jns .e6
    xor cx, cx
.e6:
    mov dx, cx
    mov si, [ffp_i2]
    mov bx, [ffp_ftab + si]
    jmp .hit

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
    jmp short ffp_bounce_vn.have
; ffp_bounce_vn - the same with the normal already in [ffp_nx], [ffp_ny] and
; AX = vn, r14(v . n), already worked out (ffp_move has both): two
; multiplies fewer
ffp_bounce_vn:
    mov [ffp_be], bx
    mov [ffp_bk], cx
.have:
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
    mov al, [ffs_level]
; ffp_herel - the same on level AL
ffp_herel:
    push ax
    mov si, ffs_x
    call ffp_at
    pop ax
    jmp ffp_cell

; ffp_look - THE BALL'S OWN PLACE, on the floor, in registers (FP_MFAST's test
; without its move): CF = 0, its cell is FREE and is none the gate's patch or the
; bank can be on - remembered as a move's is ([ffp_ckey] and AX, [ffp_clean]);
; CF = 1, ask ffp_here. Clobbers BX, DX, SI, DI, ES
ffp_look:
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    cmp dx, 3
    ja .no
    mov bl, ah
    mov bh, dl
    shl bx, 1
    and bl, 0FCh
    and ax, 1FFh
    mov di, [ffp_rowt + bx]
    cmp ax, [ffp_rowt + bx + 2]
    jb .r
    inc di
.r:
    FP_ROWS di
    jae .no
    mov ax, [ffs_x + 1]
    cmp byte [ffs_x + 3], 0
    jne .no
    shr ax, 1
    cmp ax, 160
    jae .no
    cmp byte [ffp_rowf + di], 0
    jne .no
    mov bx, di
    shl bx, 1
    mov bx, [ffp_r160 + bx]
    add bx, ax
    mov es, [ffe_l + FFL_MAP0]
    cmp byte [es:bx], 0
    jne .no
    shr ax, 1                   ; the regions' cell: (row >> 1, column >> 1)
    shr di, 1
    mov dx, di
    mov ah, dl
    mov [ffp_ckey], ax
    mov byte [ffp_clean], 1
    clc
    ret
.no:
    stc
    ret

; =============================================================================
; ffp_move - Sim.move(dx, dy, half): AX = dx, DX = dy, CL = half. One move and
; one lookup; a hit reflects, then leaves from where the step began along the
; new velocity, or is pushed out along the normal
; =============================================================================
ffp_move:
    mov [ffp_half], cl
    mov bx, dx
    cwd
    add ax, [ffs_x]             ; x1, y1: straight into the lookup's place
    adc dx, [ffs_x + 2]
    mov [ffp_qx], ax
    mov [ffp_qx + 2], dx
    mov ax, bx
    cwd
    add ax, [ffs_y]
    adc dx, [ffs_y + 2]
    mov [ffp_qy], ax
    mov [ffp_qy + 2], dx
    mov word [ffs_hitdrop], -1
    mov al, [ffs_level]
    call ffp_cell
    jnz .solid
    jmp ffp_take_free
.solid:
..@ffp_t_wall:
    mov byte [ffp_vdirty], 1
    mov byte [ffp_clean], 0
    mov bx, [ffp_qx]            ; (x1, y1 are wanted again: the regions, the
    mov [ffp_x1], bx            ; push out)
    mov bx, [ffp_qx + 2]
    mov [ffp_x1 + 2], bx
    mov bx, [ffp_qy]
    mov [ffp_y1], bx
    mov bx, [ffp_qy + 2]
    mov [ffp_y1 + 2], bx
.hit:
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
    mov bx, [ffq + FFQ_E_KICK]
    mov cx, [ffq + FFQ_SLING_V]
    call ffp_bounce_m
    mov al, [ffp_mr]
    sub al, [ffo + FFO_R_SLING_L]
    FP_EMIT FFEV_SLING, al
    jmp .leave
.soft:                          ; too gentle to fire it: a soft rubber
    mov bx, [ffq + FFQ_E_WALL]
    jmp .plain
.bumper:
    mov bx, [ffq + FFQ_E_KICK]
    mov cx, [ffq + FFQ_BUMP_V]
    call ffp_bounce_m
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
    xor bx, bx                  ; a resting contact: no bounce at all, and a
    xor cx, cx                  ; slow ball is eased downhill
    call ffp_bounce_m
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
    mov bx, [ffq + FFQ_E_RUBBER]
    xor cx, cx
    call ffp_bounce_m
    mov ax, [ffp_hd]
    or ax, ax
    js .stand
    call [ffth + FFTH_DROPDN]     ; a drop target goes down (AL, kept)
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
    xor cx, cx
    call ffp_bounce_m
.leave:
..@ffp_t_leave:
    ; first choice: leave from where the step began, along the new velocity
    cmp word [ffs_level], 0     ; (ffp_mhit's way on the floor; when it will not
    jne .lgen                   ; do it comes back here)
    mov word [ffp_mst], ffs_x
    jmp ffp_mhit.leave
.lgen:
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
    jmp ffp_take_free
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
    jmp ffp_take_free
.stay:
    ; still inside something: the ball stays where the step began - and it is
    ; a HEAD-ON HIT: back the way it came at half its speed, and a drop
    ; target it was against falls (the end of Sim.move(); it only stayed, and
    ; in a notch between two walls hung there for good)
    mov cl, 1
    mov ax, [ffs_vx]
    FP_SHRZ
    neg ax
    mov [ffs_vx], ax
    mov ax, [ffs_vy]
    FP_SHRZ
    neg ax
    mov [ffs_vy], ax
    mov ax, [ffp_hd]
    or ax, ax
    js .st1
    call [ffth + FFTH_DROPQ]      ; (ZF = 1: it is down already)
    jz .st1
    call [ffth + FFTH_DROPDN]
    FP_EMIT FFEV_DROP, al
.st1:
    ret

; ffp_bounce_m - ffp_move's bounce: the cell's normal is loaded and the speed
; into it is [ffp_mvn]
ffp_bounce_m:
    mov ax, [ffp_mvn]
    neg ax
    jmp ffp_bounce_vn

; ffp_take_free - the ball put at [ffp_qx], [ffp_qy], a place ffp_cell has
; just found FREE (its cell in SI, DI): remembered, so the step's pinch test
; and its region lookup need no second and third look ([ffp_clean])
ffp_take_free:
    call ffp_key
    mov byte [ffp_clean], 1
    jmp ffp_take
; ffp_key - [ffp_ckey] = the regions' cell of the place ffp_cell has just
; looked at (SI its column, [ffp_rowu]): (row >> 1) << 8 | column >> 1, FFFFh
; under the grid. Clobbers AX, BX
ffp_key:
    mov ax, [ffp_rowu]
    FP_ROWS ax
    jb .k
    mov ax, 0FFFFh
    jmp short .s
.k:
    shr ax, 1
    mov ah, al
    mov bx, si
    shr bx, 1
    mov al, bl
.s:
    mov [ffp_ckey], ax
    ret


; ffp_clampq - ffp_clamp for who does not want the measure: |vx| + |vy| is never
; under it, and with that under VMAX there is nothing to do. Clobbers AX, BX, CX,
; DX, SI, DI
ffp_clampq:
    mov ax, [ffs_vx]
    FP_ABS
    mov bx, ax
    mov ax, [ffs_vy]
    FP_ABS
    add ax, bx
    cmp ax, [ffq + FFQ_VMAX]
    ja ffp_clamp
    ret

; =============================================================================
; ffp_clamp - Sim.clamp(): |v| held under VMAX. -> AX = m, the speed's measure
; =============================================================================
ffp_clamp:
    mov cx, [ffq + FFQ_VMAX]
; ffp_limit - the same loop for any limit CX (a stroke's cap): while the measure
; of |v| - the greater of |vx| and |vy| plus (the lesser x 3) >> 3 - is over CX,
; v -= shr(v, 3), both components. -> AX = the measure. ON THE SIZES: shr() is
; toward zero, so a component's size shrinks by its own eighth and its sign is
; put back once, at the end; and v - (v >> 3) never falls as v grows, so the
; greater stays the greater and is found once. Nothing is written when nothing
; was over. Clobbers BX, DX, SI, DI
ffp_limit:
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    mov ax, si
    or ax, ax
    jns .x
    neg ax
.x:
    mov dx, di
    or dx, dx
    jns .y
    neg dx
.y:
    cmp ax, dx
    jb .b
    call .m
    ja .la
    mov ax, bx
    ret
.la:
    call .slow
    jmp short .w
.b:
    xchg ax, dx
    call .m
    ja .lb
    mov ax, bx
    ret
.lb:
    call .slow
    xchg ax, dx
.w:
    or si, si
    jns .wx
    neg ax
.wx:
    mov [ffs_vx], ax
    or di, di
    jns .wy
    neg dx
.wy:
    mov [ffs_vy], dx
    mov ax, bx
    ret
.slow:                          ; AX the greater, DX the lesser
    mov bx, ax
    shr bx, 1
    shr bx, 1
    shr bx, 1
    sub ax, bx
    mov bx, dx
    shr bx, 1
    shr bx, 1
    shr bx, 1
    sub dx, bx
    call .m
    ja .slow
    ret
.m:                             ; BX = the measure, and the flags of it to CX
    mov bx, dx
    shl bx, 1
    add bx, dx
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add bx, ax
    cmp bx, cx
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
; ffp_setup - what the step's coarse tests read, built once from the table's
; props (after they are copied): the flippers' boxes as bands of whole units,
; and the class of every region id. NOTHING here is the model's: each is a
; test that says "the exact test below would find nothing", and the exact
; test is still the one that decides. Clobbers everything but DS
; =============================================================================
ffp_setup:
    push ds
    pop es
    ; EACH FLIPPER'S BOX, [ffp_fbox]: x lo, x hi, y lo, y hi from its pivot.
    ; The model's FBOX either side - or, with its switch FBOX_FIT, the box
    ; that fits the flipper's sweep (Sim.__init__: the tip at every fourth
    ; pose and the last, with the pivot, FBOX_PAD round them)
    mov si, ffo + FFO_FLIP
    mov di, ffp_fbox
    xor bx, bx                  ; BX = 2 i
.bx:
    cmp word [ffq + FFQ_FBOX_FIT], 0
    jne .bfit
    mov ax, [ffq + FFQ_FBOX]
    mov [di + 2], ax
    mov [di + 6], ax
    neg ax
    mov [di], ax
    mov [di + 4], ax
    jmp .bnext
.bfit:
    xor ax, ax                  ; (the pivot itself)
    mov [di], ax
    mov [di + 2], ax
    mov [di + 4], ax
    mov [di + 6], ax
    xor cx, cx                  ; CX = p
.bp:
    mov ax, cx                  ; a = (rest + dir x p) & 1023
    cmp word [si + FFF_DIR], 0
    jg .ba
    neg ax
.ba:
    add ax, [si + FFF_REST]
    and ax, 1023
    push ax
    call .tip                   ; r14(len x SIN[a])
    cmp ax, [di + 4]
    jge .by1
    mov [di + 4], ax
.by1:
    cmp ax, [di + 6]
    jle .by2
    mov [di + 6], ax
.by2:
    pop ax
    add ax, 256
    and ax, 1023
    call .tip                   ; r14(len x COS[a])
    cmp ax, [di]
    jge .bx1
    mov [di], ax
.bx1:
    cmp ax, [di + 2]
    jle .bx2
    mov [di + 2], ax
.bx2:
    mov ax, [ffq + FFQ_SWING0 + bx]
    cmp cx, ax
    jae .bpad
    add cx, 4
    cmp cx, ax
    jb .bp
    mov cx, ax
    jmp short .bp
.bpad:
    mov ax, [ffq + FFQ_FBOX_PAD]
    sub [di], ax
    add [di + 2], ax
    sub [di + 4], ax
    add [di + 6], ax
.bnext:
    add si, FFF_SIZE
    add di, 8
    inc bx
    inc bx
    cmp bx, [ffe_nfl2]
    jb .bx
    mov word [ffp_fany], 0FFFFh
    mov word [ffp_fany + 2], 0
    mov si, ffo + FFO_FLIP
    mov di, ffp_fband
    mov bp, ffp_fbox
    mov cx, [ffth + FFTH_NFL]
.f:
    mov bx, FFF_PY              ; lines, then columns
    add bp, 4                   ; (BP = the flipper's box: its y pair)
    call .band
    mov ax, [di - 4]
    cmp ax, [ffp_fany]
    jae .f1
    mov [ffp_fany], ax
.f1:
    mov ax, [di - 2]
    cmp ax, [ffp_fany + 2]
    jbe .f2
    mov [ffp_fany + 2], ax
.f2:
    mov bx, FFF_PX
    sub bp, 4
    call .band
    add si, FFF_SIZE
    add bp, 8
    loop .f
    mov byte [ffp_frest], 0
    ; THE FACES' NORMALS (FLIPPER-SPEC 37): a table by the flipper's place,
    ; 0..SWING, eight bytes a place - nx, ny for side 1, then for side -1.
    ; Here: each flipper's share of the pool ([ffp_ntb]; 0 when the pool has
    ; no room for it) and every entry marked "not yet". A launch pays nothing
    ; more: the entries are filled as strikes meet them and by ffp_nfill
    mov di, [ffth + FFTH_NTAB]  ; (its room is the table's)
    mov cx, [ffth + FFTH_NTSZ]
    shr cx, 1
    mov ax, 8000h
    rep stosw
    mov di, [ffth + FFTH_NTAB]
    xor si, si                  ; SI = 2 i
    mov [ffp_nfi], si
    mov [ffp_nfp], si
.fn0:
    mov word [ffp_ntb + si], 0
    mov ax, [ffq + FFQ_SWING0 + si]
    inc ax
    shl ax, 1                   ; (a swing is under 8K places)
    shl ax, 1
    shl ax, 1
    add ax, di
    mov dx, [ffth + FFTH_NTAB]
    add dx, [ffth + FFTH_NTSZ]
    cmp ax, dx
    ja .fn9
    mov [ffp_ntb + si], di
    mov di, ax
.fn9:
    inc si
    inc si
    cmp si, [ffe_nfl2]
    jb .fn0
    mov ax, 0FFFFh              ; the angles kept (.turn): none yet
    mov di, ffp_cp
    mov cx, FFE_NFLMAX
    rep stosw
    mov ax, [ffq + FFQ_FRIC_N]  ; the grip's (.grip): FRIC_N 2 or 3 is an
    mov cl, 01h                 ; addition, for a speed 3 x of which is a word
    dec ax                      ; under 32,768. 1 IS A SUBTRACTION, 2x - x: the
    dec ax                      ; same code with its ADDs made SUBs, written here
    jns .g1                     ; at every launch (FLIPPER-SPEC 110.1)
    mov cl, 29h
    mov ax, 1
.g1:
    mov [..@ffp_grx], cl
    mov [..@ffp_gry], cl
    mov [..@ffp_grz], cl
    xor dx, dx
    mov bx, dx
    cmp ax, 1
    ja .gr
    mov dx, 2000h
    neg ax
    mov bx, ax
.gr:
    mov [ffp_grl], dx
    mov [ffp_gr3], bx
    mov cl, [ffq + FFQ_DRAG_SH] ; the least speed the drag takes anything from
    mov ax, 1
    cmp cl, 15
    ja .dm                      ; (no such speed: every step the long way)
    shl ax, cl
    mov [ffp_dragm], ax
    jmp short .dm1
.dm:
    mov word [ffp_dragm], 0
.dm1:
    mov ax, [ffp_dragm]         ; THE USUAL SPEED, [ffp_vlim]: a measure this or
    sub ax, 1                   ; under has no drag to lose (a size is never over
    adc ax, 0                   ; the measure), is in the limit and moves whole -
    cmp ax, [ffq + FFQ_VMAX]    ; one compare for a step's four
    jbe .v1
    mov ax, [ffq + FFQ_VMAX]
.v1:
    cmp ax, [ffq + FFQ_SUB_V]
    jbe .v2
    mov ax, [ffq + FFQ_SUB_V]
.v2:
    mov [ffp_vlim], ax
    ; THE MAP'S ROWS are the table's height's, a row two lines (FLIPPER-SPEC 110):
    ; written into the hot path's compares (FP_ROWS), and kept for the rest
    mov bx, [ffe_l + FFL_HEAD]
    mov ax, [bx + FFT_H]
    shr ax, 1
    cmp ax, FFE_MAXROW          ; (bytes off a disk)
    jbe .hr
    mov ax, FFE_MAXROW
.hr:
    mov [ffp_rows], ax
    mov si, ffp_rwt
    mov cx, FFP_NRW
.hw:
    mov bx, [si]
    mov [bx], ax
    inc si
    inc si
    loop .hw
    mov cl, 3                   ; (the regions': a row of 80 for every two of these)
    shl ax, cl
    mov bx, ax
    shl ax, 1
    shl ax, 1
    add ax, bx
    mov [ffp_regb], ax
    ; the rows the gate's patch (1) and the drop bank (2) are on
    mov di, ffp_rowf
    mov cx, FFE_MAXROW / 2
    xor ax, ax
    rep stosw
    mov bx, [ffo + FFO_GATE + FFH_CY0]
    mov cx, [ffo + FFO_GATE + FFH_CH]
    jcxz .rf2
.rf1:
    cmp bx, [ffp_rows]
    jae .rf2
    or byte [ffp_rowf + bx], 1
    inc bx
    loop .rf1
.rf2:
    mov bx, [ffo + FFO_BANK + 2]
.rf3:
    cmp bx, [ffo + FFO_BANK + 6]
    jae .rt0
    cmp bx, [ffp_rows]
    jae .rt0
    or byte [ffp_rowf + bx], 2
    inc bx
    jmp short .rf3
.rt0:
    ; THE ROW OF A PLACE, ffp_rowt: row = ((y >> 2) x 54613) >> 23 is a step
    ; every 153.6 of y >> 2, so for each 128 of it (y >> 9, 512 of them) there
    ; is the row at its start and at most one step inside. Each entry: that
    ; row, and the y & 1FFh the step is at (512: none). P = (y >> 9) x 128 x
    ; 54613 is carried in BX:SI; the step is at ceil((2^23 - P mod 2^23) /
    ; 54613). tests/flipper/ffe2.py reads the table back against the multiply
    mov di, ffp_rowt
    xor si, si
    xor bx, bx
.rt:
    mov ax, bx
    mov cl, 7
    shr ax, cl
    stosw
    mov ax, si
    mov dx, bx
    and dx, 7Fh
    neg ax
    mov cx, 80h
    sbb cx, dx
    mov dx, cx
    add ax, 54612
    adc dx, 0
    mov cx, 54613
    div cx
    cmp ax, 128
    jb .rt1
    mov ax, 128
.rt1:
    shl ax, 1
    shl ax, 1
    stosw
    add si, 0AA80h              ; 128 x 54613 = 6AAA80h
    adc bx, 006Ah
    cmp di, ffp_rowt + 2048
    jb .rt
    jmp [ffth + FFTH_SETUP]     ; (what the table's own step reads)
; [di], [di + 2] = (p + lo) >> 8 (0 when under it), (p + hi) >> 8, p the
; dword at [si + bx] and lo, hi the box's pair at [ds:bp]: a place inside the
; box has its whole part in the band
.band:
    mov ax, [ds:bp]
    cwd
    add ax, [si + bx]
    adc dx, [si + bx + 2]
    jns .b1
    xor ax, ax
    xor dx, dx
.b1:
    mov al, ah
    mov ah, dl
    stosw
    mov ax, [ds:bp + 2]
    cwd
    add ax, [si + bx]
    adc dx, [si + bx + 2]
    jns .b3
    xor ax, ax                  ; (a box wholly off the table: an empty band)
    xor dx, dx
.b3:
    mov al, ah
    mov ah, dl
    or dh, dh
    jz .b2
    mov ax, 0FFFFh
.b2:
    stosw
    ret
; AX = an angle: AX = r14(len x SIN[AX]), the flipper at SI. Clobbers DX
.tip:
    push bx
    mov bx, ax
    shl bx, 1
    add bx, [ffe_l + FFL_TRIG]
    mov ax, [bx + FFG_SIN]
    pop bx
    imul word [si + FFF_LEN]
    jmp ffp_r14

; =============================================================================
; ffp_reset - a new game: every word of the model 0, the engine's and the table's,
; and what the physics kept of the last one forgotten; the rest is the table's
; =============================================================================
ffp_reset:
    mov byte [ffp_frest], 0
    mov byte [ffp_busy], 1      ; (a step finds out)
    mov ax, 0FFFFh              ; rules' clocks: none running, none owed
    mov [ffp_tleft], ax
    mov [ffp_tdue0], ax
    mov word [ffp_rkey], 0FFFEh
    push ds
    pop es
    xor ax, ax
    mov [ffp_fkeys], al         ; (no flipper is known to have stopped)
    mov di, ffp_fst
    mov cx, FFE_NFLMAX
    rep stosw
    mov di, ffs_z0
    mov cx, (ffs_z1 - ffs_z0) / 2
    rep stosw
    mov di, [ffth + FFTH_Z0]
    mov cx, [ffth + FFTH_ZN]
    shr cx, 1
    rep stosw
    jmp [ffth + FFTH_RESET]

; what the flippers' two routines remember (set by ffp_setup and ffp_reset; the
; rest of the physics' words are ffeng.asm's)
    align 2, db 0
ffp_fst:    times FFE_NFLMAX dw 0       ; a byte in each: this flipper has stopped
ffp_cp:     times FFE_NFLMAX dw 0       ; the place whose angle's cosine and sine
ffp_cc:     times FFE_NFLMAX dw 0       ; these are
ffp_cs:     times FFE_NFLMAX dw 0
ffp_grl:    dw 0                        ; .grip's: speeds an addition does for
ffp_gr3:    dw 0                        ; FFFFh with FRIC_N 3
ffp_vlim:   dw 0                        ; the usual speed's end
ffp_mst:    dw 0                        ; ffp_mhit: where the move's start is kept
ffp_rows:   dw 0                        ; the map's rows, and the regions grid's bytes
ffp_regb:   dw 0
FFP_NRW     equ ffp_nrw_
ffp_rwt:                                ; where FP_ROWS' constants are
%assign ffp_i_ 0
%rep FFP_NRW
    dw ..@ffp_rw_%[ffp_i_]
%assign ffp_i_ ffp_i_ + 1
%endrep
ffp_fkeys:  db 0                        ; the flippers' keys at the last look
    align 2, db 0
