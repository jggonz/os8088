; =============================================================================
; os8088 - apps/flipper/ffstep.inc - what the ball's step has IN LINE that is the same for
; every table with four flippers in three bands of lines - a pair at the foot, one,
; and one above it (640K, ESCAPEMENT). Source,
; as macros, for a table's own code: a call for each would cost every step what the step
; was made cheap by (FLIPPER-SPEC 91). The table names its own words and procs first:
;   FS_SOFT     proc: what a touch, however gentle, sets off ([ffs_hitdrop])
;   FS_NOSIDES  proc: no side of any flipper, [FS_BAND] 0. Clobbers AX
;   FS_BAND     byte: the band the ball was in
;   FS_BL, FS_BH words: the foot's band, whole units: its first line, its last
;   FS_R        byte: the region the ball is over now
; The labels are the including proc's own.
; =============================================================================
; FS_DRAG - v -= shr(v, DRAG_SH), toward zero, both: SI, DI the velocity -> written, and AX its
; measure
%macro FS_DRAG 0
    mov cl, [ffq + FFQ_DRAG_SH]
    mov ax, si
    FP_SHRZ
    sub si, ax
    mov [ffs_vx], si
    mov ax, di
    FP_SHRZ
    sub di, ax
    FP_SIZE
    mov [ffs_vy], di
%endmacro

; FS_MOVE - the step's move and its flippers. In: .mv with AX = the speed's measure and
; SI, DI the velocity; .mvq the same when it moves whole. Out at its end
%macro FS_MOVE 0
    ; --- 3. the move (FP_MFAST's way first), and what it touched goes ---------
.mv:
..@ffp_t_mv:
    cmp ax, [ffq + FFQ_SUB_V]
    jg .two
.mvq:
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
    call FS_SOFT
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
    call FS_SOFT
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
    call FS_SOFT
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
    cmp dx, [FS_BL]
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
    cmp al, [FS_BAND]
    je .o1
    push ax
    call FS_NOSIDES
    pop ax
    mov [FS_BAND], al
.o1:
    mov cx, [ffs_x + 1]         ; its columns, before the call
    cmp cx, [si + 4]
    jb .oaway
    cmp cx, [si + 6]
    ja .oaway
    mov si, bp
    shl si, 1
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
    cmp byte [FS_BAND], 0
    je .fdone
    call FS_NOSIDES
    jmp short .fdone
.low:
    cmp dx, [FS_BH]            ; (under both boxes: no side of either's, as
    ja .nband                   ; ffp_flipper_hitb's callers must know)
    cmp byte [FS_BAND], 3
    je .l1
    call FS_NOSIDES
    mov byte [FS_BAND], 3
.l1:
    mov cx, [ffs_x + 1]
    cmp cx, [ffp_fband + 6]     ; the left one's columns
    ja .l2
    cmp cx, [ffp_fband + 4]
    jb .l2
    xor si, si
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
    mov si, 2
    call ffp_flipper_hitb
    jmp short .fdone
.l4:
    mov word [ffs_fside + 2], 0
.fdone:
..@ffp_t_flip1:
%endmacro

; FS_CELLS rows - .grid: AX = a regions' cell -> AL its id; then .cls, where the step goes
; that is not the usual one: [FS_R] = the region the ball is over, falling out at the end
%macro FS_CELLS 1
.grid:                          ; AX = a regions' cell -> AL, its id
    cmp ah, %1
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
    mov [FS_R], al
%endmacro

; FS_OFF - THE BALL PUT OFF A ROUND THING: d = r - r14(dx nx + dy ny), the ball moved out by
; d along the normal when that is over 0. CX = r, [ffp_dx], [ffp_dy], [ffp_nx], [ffp_ny]
%macro FS_OFF 0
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
%endmacro
