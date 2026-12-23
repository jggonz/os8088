; =============================================================================
; os8088 - apps/flipper/ffesc.inc - ESCAPEMENT's step. A STAND-IN until its model
; is there (FLIPPER-SPEC 112): the four flippers are the engine's own, on the keys,
; and the ball goes the way the art was painted for (FFO_WAY), over and over.
; =============================================================================
; ffp_step - AL = the inputs (FFI_*)
ffp_step:
    inc word [ffs_t]
    jnz .t
    inc word [ffs_t + 2]
.t:
    mov word [ffs_nev], 0
    call ffp_flippers_move
    cmp word [ffz_left], 0
    jne .go
    call ffz_leg
.go:
    dec word [ffz_left]
    mov ax, [ffs_vx]
    cwd
    add [ffs_x], ax
    adc [ffs_x + 2], dx
    mov ax, [ffs_vy]
    cwd
    add [ffs_y], ax
    adc [ffs_y + 2], dx
    ret

; ffz_leg - the next leg of the way: a tenth of a second. The place it begins at is
; the sum of those before it, so what a step's rounding loses is not kept
ffz_leg:
    mov ax, [ffz_n]
    cmp ax, [ffo + FFO_WAYN]
    jb .n
    call ffz_reset
    xor ax, ax
.n:
    inc word [ffz_n]
    mov cl, 3
    shl ax, cl
    add ax, [ffo + FFO_WAY]
    add ax, [ffe_l + FFL_PROPS]
    mov si, ax
    mov ax, [ffe_rate]
    xor dx, dx
    mov bx, 10
    div bx
    mov [ffz_left], ax
    mov cx, ax                  ; CX = its steps
    xor bx, bx                  ; x, then y
.c:
    mov ax, [ffz_at + bx]
    mov [ffs_x + bx], ax
    mov ax, [ffz_at + bx + 2]
    mov [ffs_x + bx + 2], ax
    mov ax, [si + bx]           ; (a leg is under 128 units: a word)
    cwd
    add [ffz_at + bx], ax
    adc [ffz_at + bx + 2], dx
    idiv cx
    mov di, bx
    shr di, 1
    mov [ffs_vx + di], ax
    add bx, 4
    cmp bl, 8
    jb .c
    ret
%if ffz_leg - ffp_step > 200
 %error "ffesc.inc is a stand-in, not a model"
%endif

; ffz_reset - FFTH_RESET, and the way's end: at its beginning
ffz_reset:
    push ds
    pop es
    mov si, ffo + FFO_WAIT
    mov di, ffz_at
    mov cx, 4
    rep movsw
    mov si, ffo + FFO_WAIT
    mov di, ffs_x
    mov cx, 4
    rep movsw
    mov [ffz_n], cx
    mov [ffz_left], cx
    mov word [ffs_hitdrop], -1
    ret
