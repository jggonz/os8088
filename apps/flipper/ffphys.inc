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
    cmp di, 300
    jb .in
    mov di, 299
.in:
    clc
    ret
.far:
    mov word [ffp_rowu], 0FFFFh
    mov di, 299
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
ffp_mfastl:
    FP_MFAST ffp_xl, -1         ; ffp_move's leave (no bounce off a bounce)
; ffp_mhit - FP_MFAST found the cell AL solid: the place tried is the ball's
; and the start is at [bx]. Set as ffp_move has it at its .solid - the place
; tried at ffp_x1, the ball back at the start - and on into it
ffp_mhit:
    mov word [ffp_vdirty], 0001h ; (and [ffp_clean] = 0)
    mov cx, [ffs_x]
    mov [ffp_x1], cx
    mov cx, [bx]
    mov [ffs_x], cx
    mov cx, [ffs_x + 2]
    mov [ffp_x1 + 2], cx
    mov cx, [bx + 2]
    mov [ffs_x + 2], cx
    mov cx, [ffs_y]
    mov [ffp_y1], cx
    mov cx, [bx + 4]
    mov [ffs_y], cx
    mov cx, [ffs_y + 2]
    mov [ffp_y1 + 2], cx
    mov cx, [bx + 6]
    mov [ffs_y + 2], cx
    mov word [ffs_hitdrop], -1
    jmp ..@ffp_mv_hit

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
    cmp bx, FFT_REGB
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
; =============================================================================
ffp_flippers_move:
    cmp byte [ffp_frest], 0     ; ALL THREE AT REST and no key that could
    je .slow                    ; move one (a tilt holds them down too): the
    test al, FFI_LEFT | FFI_RIGHT ; loop below would leave every word as it
    jz .idle                    ; is - p, w, what it moved and its cap are
    cmp word [ffs_tilted], 0    ; all 0 and stay 0 - so it is not run
    je .slow
.idle:
    ret
.slow:
    mov [ffp_k], al
    xor di, di                  ; DI = any flipper not at rest
    xor bx, bx                  ; BX = 2 i
    mov si, ffo + FFO_FLIP
.f:
    mov ax, [ffs_fw + bx]       ; w
    mov dl, [ffp_k]
    test dl, [si + FFF_KEY]
    jz .down0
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
    cmp word [ffs_fcap + bx], 0 ; a capped stroke is a slow stroke: the rate
    je .go                      ; held to cap x WCAP_K / 1024, WCAP_MIN at
    cmp ax, [ffp_wcl + bx]      ; least - worked out ONCE, where the cap was
    jle .go                     ; set (ffp_flipper_cap: 7FFFh with WCAP_K 0),
    mov ax, [ffp_wcl + bx]      ; not multiplied every step of the stroke
    jmp short .go
.down0:                         ; its key is up: AT REST ALREADY (p, w, what
    mov cx, ax                  ; it moved and its cap all 0), the lines
    or cx, [ffs_fp + bx]        ; below would leave all four as they are
    or cx, [ffs_fd + bx]
    or cx, [ffs_fcap + bx]
    jnz .down
    jmp .p4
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
    or di, dx
    or di, ax
    sub dx, cx
    mov [ffs_fd + bx], dx
    jg .p3                      ; p <= p0: the stroke is over, and the next
    mov word [ffs_fcap + bx], 0 ; one sets its own cap
.p3:
    or di, dx
    or di, [ffs_fcap + bx]
.p4:
    add si, FFF_SIZE
    inc bx
    inc bx
    cmp bx, [ffe_nfl2]
    jae .p5
    jmp .f
.p5:
    xor al, al                  ; at rest now: all twelve words are 0
    or di, di
    jnz .busy
    inc al
.busy:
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
;   ffp_flipper_power  after a strike on the way up, the ball's speed is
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

; ffp_flipper_power - SI = 2 i, a flipper on its way up that has just struck
; the ball. Clobbers AX, BX, CX, DX
ffp_flipper_power:
    mov cx, [ffs_fcap + si]
    jcxz .r
    cmp cx, [ffq + FFQ_VMAX]
    jge .r
    jmp ffp_limit
.r:
    ret

; =============================================================================
; ffp_flipper_hit - Sim.flipper_hit(i): AX = i. The tapered capsule in the
; flipper's own frame, the swept test by the side remembered, the surface's
; velocity, the grip. Clobbers everything but DS (BP too)
;
; THE FRONT IS IN REGISTERS (FLIPPER-SPEC 24): from the box test to "no hit"
; nothing is read back from memory - BP and DI the ball from the pivot, BX and
; CX the cosine and sine, then BP = wv, DI = aw, DX = u - and what a hit reads
; later is stored on the way. The box is [ffp_fbox]'s four words (ffp_setup:
; FBOX either side of the pivot, or the model's fitted box with FBOX_FIT), so
; the model's switch costs nothing here.
; =============================================================================
ffp_flipper_hit:
    mov byte [ffp_fsz], 0       ; (a side may be set: see .fnone)
    mov [ffp_i], ax
    mov si, ax
    shl si, 1
    mov [ffp_i2], si
    mov bx, [ffp_ftab + si]
    mov [ffp_F], bx
    mov di, si
    shl di, 1
    shl di, 1                   ; DI = 8 i: its box
    mov ax, [ffs_x]             ; rx, ry: the ball from the pivot, in the box
    mov dx, [ffs_x + 2]
    sub ax, [bx + FFF_PX]
    sbb dx, [bx + FFF_PX + 2]
    mov cx, dx
    cwd
    cmp cx, dx
    jne .away                   ; (not a word's worth: far outside)
    cmp ax, [ffp_fbox + di]
    jl .away
    cmp ax, [ffp_fbox + di + 2]
    jg .away
    mov bp, ax                  ; BP = rx
    mov ax, [ffs_y]
    mov dx, [ffs_y + 2]
    sub ax, [bx + FFF_PY]
    sbb dx, [bx + FFF_PY + 2]
    mov cx, dx
    cwd
    cmp cx, dx
    jne .away
    cmp ax, [ffp_fbox + di + 4]
    jl .away
    cmp ax, [ffp_fbox + di + 6]
    jle .near
.away:
    mov word [ffs_fside + si], 0
    ret
.near:
    mov di, ax                  ; DI = ry
    mov [ffp_ry], ax
    mov [ffp_rx], bp
    mov ax, [ffs_fp + si]       ; a = (rest + dir x p) & 1023
    cmp word [bx + FFF_DIR], 0
    jg .a1
    neg ax
.a1:
    add ax, [bx + FFF_REST]
    and ax, 1023
    mov [ffp_a], ax
    mov dx, [ffe_l + FFL_TRIG]
    mov bx, ax
    shl bx, 1
    add bx, dx
    mov cx, [bx + FFG_SIN]      ; CX = s
    mov [ffp_s], cx
    add ax, 256
    and ax, 1023
    mov bx, ax
    shl bx, 1
    add bx, dx
    mov bx, [bx + FFG_SIN]      ; BX = c
    mov [ffp_c], bx
    mov ax, bp                  ; rx c and rx s, kept on the stack
    imul bx
    push dx
    push ax
    mov ax, bp
    imul cx
    push dx
    push ax
    mov ax, di                  ; wv = r14(ry c - rx s): across the flipper
    imul bx
    pop si
    sub ax, si
    pop si
    sbb dx, si
    add ax, 2000h
    adc dx, 0
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov bp, dx                  ; BP = wv
    mov [ffp_wv], dx
    mov ax, di                  ; u = r14(rx c + ry s): along it
    imul cx
    pop si
    add ax, si
    pop si
    adc dx, si
    add ax, 2000h
    adc dx, 0
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1                   ; DX = u
    mov [ffp_u], dx
    mov di, bp                  ; DI = aw
    or di, di
    jns .aw
    neg di
.aw:
    mov [ffp_aw], di
    mov si, [ffp_i2]
    cmp word [ffs_fd + si], 0   ; (a stroke beginning with the ball in the
    jle .nc                     ; box: ffp_flipper_cap's own first test)
    call ffp_flipper_cap
    mov dx, [ffp_u]
.nc:
    mov word [ffp_hit], 0       ; (the normal and the depth are set by
    mov bx, [ffp_F]             ; whatever sets the hit)
    or dx, dx
    jl .ends
    cmp dx, [bx + FFF_LEN]
    jg .ends
    ; --- alongside: 0 <= u <= len ---------------------------------------------
    mov ax, dx
    imul word [bx + FFF_TAPER]
    add ax, 8000h
    adc dx, 0
    neg dx
    add dx, [bx + FFF_RB]       ; DX = r = rb - r16(u x taper)
    mov cx, 1                   ; sn
    or bp, bp
    jge .s1
    mov cx, -1
.s1:
    mov ax, [ffs_fside + si]    ; side
    or ax, ax
    jz .touch
    cmp ax, cx
    je .touch
    mov cx, ax                  ; the centre line passed through the ball
    add dx, di
    jmp short .dep
.touch:
    mov ax, dx
    add ax, [ffq + FFQ_SKIN]
    cmp di, ax
    jge .face
    sub dx, di                  ; depth = r - aw if aw < r else 0
    jg .dep
    xor dx, dx
.dep:
    mov [ffp_depth], dx
    mov word [ffp_hit], 1
    mov [ffs_fside + si], cx
    jmp short .fhit
.face:
    mov [ffs_fside + si], cx    ; (the normal is the hit's alone)
    ret
.fhit:
    ; THE FACE'S NORMAL depends on the flipper's place and the side alone, so
    ; it is KEPT (FLIPPER-SPEC 37): a table by the place, both sides, every
    ; entry ffp_fnorm's - the model's own four multiplies, which were here,
    ; 0.9k clocks a struck step. An entry is worked out the first time a
    ; strike meets it or by ffp_nfill, a place an image, whichever is first;
    ; 8000h, which no 1.14 component is, says "not yet". A flipper the table
    ; had no room for is worked out every time, as before
    mov di, [ffp_ntb + si]
    or di, di
    jz .fcalc
    mov ax, [ffs_fp + si]       ; (the place .near made the angle from: nothing
    shl ax, 1                   ; moves a flipper inside its own test)
    shl ax, 1
    shl ax, 1
    add di, ax
    or cx, cx
    jge .ft1
    add di, 4
.ft1:
    mov ax, [di]
    cmp ax, 8000h
    je .ffill
    mov [ffp_nx], ax
    mov ax, [di + 2]
    mov [ffp_ny], ax
    jmp .hitq
.ffill:
    push di
    call ffp_fnorm
    pop di
    mov [di + 2], ax
    mov ax, [ffp_nx]
    mov [di], ax
    jmp .hitq
.fcalc:
    call ffp_fnorm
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
    ; THE RESPONSE, IN REGISTERS (FLIPPER-SPEC 24): BP and DI the normal, the
    ; relative velocity and the grip's terms in BX, CX and SI; each product
    ; scaled where it is made. The model's lines, in its order
    mov byte [ffp_vdirty], 1
    mov bx, [ffp_F]             ; wk = dir x fd x K_W: the surface's velocity
    mov si, [ffp_i2]            ; at the ball is w x arm
    mov bp, [ffp_nx]
    mov di, [ffp_ny]
    mov ax, [ffs_fd + si]
    or ax, ax
    jnz .moving
    mov [ffp_vsx], ax           ; a still flipper's surface is still: both
    mov [ffp_vsy], ax           ; products are r16(0) = 0
    jmp short .vs
.moving:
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
    mov [ffp_vsx], dx
    mov ax, [ffp_rx]
    imul cx
    add ax, 8000h
    adc dx, 0
    mov [ffp_vsy], dx
.vs:
    call .rel                   ; rvx, rvy, vn
    or ax, ax
    jl .in
    jmp .push
.in:
    mov [ffp_vn0], ax
    mov si, [ffp_i2]
    cmp word [ffs_fd + si], 0
    jne .jb
    mov dx, [ffq + FFQ_FLIP_REST]
    neg dx
    cmp ax, dx
    jg .j                       ; resting on a still flipper: j = vn, no bounce
.jb:
    mov dx, [ffq + FFQ_E_FLIP]
    add dx, 256
    imul dx
    add ax, 80h                 ; (r8)
    adc dx, 0
    mov al, ah
    mov ah, dl
.j:
    mov cx, ax                  ; CX = j
    imul bp
    FP_R14D
    sub [ffs_vx], dx
    mov ax, cx
    imul di
    FP_R14D
    sub [ffs_vy], dx
    call .rel                   ; and a little grip: the sliding speed decays
    mov si, ax                  ; SI = vn
    imul bp
    FP_R14D
    sub bx, dx                  ; BX = tx = rvx - r14(vn nx)
    mov ax, si
    imul di
    FP_R14D
    sub cx, dx                  ; ty = rvy - r14(vn ny)
    mov si, cx                  ; (.shr7 has CL)
    mov ax, bx
    imul word [ffq + FFQ_FRIC_N]
    call .shr7
    sub [ffs_vx], ax
    mov ax, si
    imul word [ffq + FFQ_FRIC_N]
    call .shr7
    sub [ffs_vy], ax
    mov si, [ffp_i2]
    mov ax, [ffs_fd + si]
    or ax, ax
    jle .still
..@ffp_t_pw0:
    call ffp_flipper_power      ; (fd > 0: a stroke's cap)
..@ffp_t_pw1:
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
    or ax, ax
    jz .pr                      ; (r14(0) = 0: the ball is not moved)
    mov byte [ffp_clean], 0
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
.pr:
    ret
.rel:                           ; BX = rvx = vx - vsx, CX = rvy = vy - vsy;
    mov bx, [ffs_vx]            ; AX = vn = r14(rvx nx + rvy ny), the normal
    sub bx, [ffp_vsx]           ; in BP, DI. Clobbers DX, SI
    mov cx, [ffs_vy]
    sub cx, [ffp_vsy]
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
    mov ax, dx
    ret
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
..@ffp_mv_hit:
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
    cmp word [ffs_level], 0     ; (FP_MFAST's way on the floor; when it will
    jne .lgen                   ; not do, the lines below)
    mov cl, [ffp_half]
    mov si, [ffs_vx]
    sar si, cl
    mov di, [ffs_vy]
    sar di, cl
    call ffp_mfastl
    jc .lgen
    ret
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
    cmp ax, 300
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


; =============================================================================
; ffp_clamp - Sim.clamp(): |v| held under VMAX. -> AX = m, the speed's measure
; =============================================================================
ffp_clamp:
    mov cx, [ffq + FFQ_VMAX]
; ffp_limit - the same loop for any limit CX (ffp_flipper_power's cap): while
; the measure of |v| is over CX, v -= shr(v, 3), both components. -> AX = the
; measure. IN REGISTERS: the model's loop runs up to a dozen times after a
; strike, and through memory each pass was 600 clocks (E2: ffp_speed and
; ffp_slow called in turn); written back once, and not at all when nothing
; was over. Clobbers BX, DX, SI, DI
ffp_limit:
    mov si, [ffs_vx]
    mov di, [ffs_vy]
    call .m
    cmp ax, cx
    jbe .r
.slow:
    mov ax, si
    or ax, ax
    jns .xp
    neg ax
    shr ax, 1
    shr ax, 1
    shr ax, 1
    neg ax
    jmp short .xd
.xp:
    shr ax, 1
    shr ax, 1
    shr ax, 1
.xd:
    sub si, ax
    mov ax, di
    or ax, ax
    jns .yp
    neg ax
    shr ax, 1
    shr ax, 1
    shr ax, 1
    neg ax
    jmp short .yd
.yp:
    shr ax, 1
    shr ax, 1
    shr ax, 1
.yd:
    sub di, ax
    call .m
    cmp ax, cx
    ja .slow
    mov [ffs_vx], si
    mov [ffs_vy], di
.r:
    ret
.m:                             ; ffp_speed's lines on SI, DI
    mov ax, si
    or ax, ax
    jns .mx
    neg ax
.mx:
    mov dx, di
    or dx, dx
    jns .my
    neg dx
.my:
    cmp ax, dx
    ja .mm
    xchg ax, dx
.mm:
    mov bx, dx
    shl dx, 1
    add dx, bx
    shr dx, 1
    shr dx, 1
    shr dx, 1
    add ax, dx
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
    ; the rows the gate's patch (1) and the drop bank (2) are on
    mov di, ffp_rowf
    mov cx, 150
    xor ax, ax
    rep stosw
    mov bx, [ffo + FFO_GATE + FFH_CY0]
    mov cx, [ffo + FFO_GATE + FFH_CH]
    jcxz .rf2
.rf1:
    cmp bx, 300
    jae .rf2
    or byte [ffp_rowf + bx], 1
    inc bx
    loop .rf1
.rf2:
    mov bx, [ffo + FFO_BANK + 2]
.rf3:
    cmp bx, [ffo + FFO_BANK + 6]
    jae .rt0
    cmp bx, 300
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
    mov di, ffs_z0
    mov cx, (ffs_z1 - ffs_z0) / 2
    rep stosw
    mov di, [ffth + FFTH_Z0]
    mov cx, [ffth + FFTH_ZN]
    shr cx, 1
    rep stosw
    jmp [ffth + FFTH_RESET]
