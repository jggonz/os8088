; =============================================================================
; os8088 - apps/arcade/arc13.inc - the MCGA's picture (ARCADE-SPEC 4.7;
; SPEC.md 39.35.5). Included by arcade.asm.
;
; Pac-Man and Q*bert compose their boxes IN PLANES in RAM (arcpm.inc,
; arcqb.inc: four plane bytes a group of eight pixels, plane p at +128p, a
; row at +4, a tile across at +1). On a VGA the last step writes those planes
; through the Sequencer. An MCGA has no Sequencer, so on mode 13h (320 x 200,
; one byte a pixel, a pixel's value its DAC register) the last step is THIS:
; the group's four plane bytes become eight chunky pixels through a table of
; nibbles, and only a group that differs from the SHADOW of the glass is
; written. Nothing here touches 3C4h, 3CEh or 3C0h.
;
; The picture is 200 rows because the mode is, so a tile's 8 source rows
; become 5, 6 or 7 output rows (a13_pm / a13_qb, per tile, repeating): an
; output row is one source row or TWO merged - the lower one wins where it
; has a pixel, so a thin stroke (the bottom of a U, a one-row wall) is never
; the row that vanished. A merge never crosses a tile, so a box (whole tiles)
; is always self-contained.
;
; The shadow is this path's own layout, a word pair a group KEYED BY OUTPUT
; ROW, in the claim the planar path uses for its four plane shadows.
; =============================================================================

A13_W       equ 320

; a tile's output rows: n, then n pairs of source rows (the upper, the lower:
; equal when the output row is just that one). 8 rows into 5, 6 or 7, tile
; after tile in a repeating stream
a13_pmset:  db 5, 0,1, 2,2, 3,4, 5,5, 6,7            ; Pac-Man: 36 tiles in
            db 6, 0,1, 2,2, 3,3, 4,5, 6,6, 7,7            ;   pairs, 5 + 6 rows
a13_qbset:  db 6, 0,1, 2,2, 3,3, 4,5, 6,6, 7,7     ; Q*bert: 32 tiles in
            db 6, 0,1, 2,2, 3,3, 4,5, 6,6, 7,7     ;   fours, 6 + 6 + 6 + 7
            db 6, 0,1, 2,2, 3,3, 4,5, 6,6, 7,7     ;   = 25 rows
            db 7, 0,1, 2,2, 3,3, 4,4, 5,5, 6,6, 7,7

; -----------------------------------------------------------------------------
; a13_init - AX = the screen's tile rows, CX = the pattern's period in tiles,
; SI = its stream (a13_pmset, a13_qbset), DX = the first output row: the
; per-tile table a13_tr (8 bytes a tile: its first output row's glyph offset,
; its pattern, its first output row), and the nibble table (a pixel's value is
; its plane bits: plane p of a nibble's pixel i is bit 3-i, shifted to bit p).
; Every register kept
; -----------------------------------------------------------------------------
a13_init:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    push ds
    pop es
    cld
    mov bp, si                      ; BP = the stream's start
    mov [a13_per], cx
    mov bx, ax                      ; BX = tiles left
    mov di, a13_tr
    xor cx, cx                      ; CX = the tile's place in its period
.tile:
    cmp cx, [a13_per]
    jb .in
    xor cx, cx
.in:
    or cx, cx
    jnz .have
    mov si, bp
.have:
    mov ax, dx                      ; its first output row, and where that
    push dx
    mov dx, A13_W
    mul dx
    pop dx
    mov [di], ax                    ;   is on the glass
    mov [di+2], si                  ; its pattern
    mov [di+4], dx                  ; its first output row
    xor ah, ah
    mov al, [si]                    ; n rows, and past them
    add dx, ax
    shl ax, 1
    add si, ax
    inc si
    add di, 8
    inc cx
    dec bx
    jnz .tile
    mov di, a13_nt                  ; plane p, nibble n, pixel i: 4 bytes
    xor dx, dx                      ; DL = p
.p:
    xor bx, bx                      ; BL = n
.n:
    mov dh, 8                       ; DH = the pixel's bit, 8 first
.i:
    mov al, bl
    and al, dh
    jz .zero
    mov al, 1
.zero:
    mov cl, dl
    shl al, cl
    stosb
    shr dh, 1
    jnz .i
    inc bl
    cmp bl, 16
    jb .n
    inc dl
    cmp dl, 4
    jb .p
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; a13_put - the composed box onto the glass. In, as the game's wrapper left
; them: a13_pl the box's plane bytes, a13_shseg the shadow, a13_tw the
; screen's tiles across, a13_bx/by/bw/bh the box in tiles, a13_xd the glass
; column of the box's first tile. Every register kept
; -----------------------------------------------------------------------------
a13_put:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    cld
    mov ax, [a13_by]
    mov [a13_t], ax                 ; the tile row,
    mov ax, [a13_bh]
    mov [a13_tleft], ax             ; how many are left,
    mov ax, [a13_pl]
    mov [a13_pt], ax                ; and where its rows are in the box
.tile:
    mov bx, [a13_t]
    mov cl, 3
    shl bx, cl                      ; the table's 8 bytes a tile
    mov ax, [a13_tr+bx]
    mov [a13_dst0], ax              ; its first output row on the glass
    mov ax, [a13_tr+bx+4]
    mov [a13_orow], ax              ; ...and in the shadow
    mov bx, [a13_tr+bx+2]           ; its pattern
    mov al, [bx]
    mov [a13_nrow], al
    inc bx
    mov [a13_pat], bx
.orow:
    mov bx, [a13_pat]
    mov al, [bx]                    ; the upper source row, the lower
    mov ah, [bx+1]
    add bx, 2
    mov [a13_pat], bx
    xor bx, bx
    cmp al, ah
    je .one
    mov bx, 4                       ; one row's 4 bytes on: the lower row
.one:
    mov [a13_dl], bx
    xor ah, ah
    mov cl, 2
    shl ax, cl                      ; the upper row's 4 bytes a row
    add ax, [a13_pt]
    mov si, ax                      ; SI = its plane 0 at the box's first tile
    mov ax, [a13_orow]              ; the shadow's first group of the row
    mul word [a13_tw]
    add ax, [a13_bx]
    shl ax, 1
    shl ax, 1
    mov di, ax
    mov ax, [a13_dst0]
    add ax, [a13_xd]
    mov [a13_dst], ax
    mov es, [a13_shseg]
    mov bp, [a13_bw]
.grp:
    mov bx, [a13_dl]
    mov al, [si]                    ; the upper row's four plane bytes...
    mov ah, [si+128]
    mov dl, [si+256]
    mov dh, [si+384]
    or bx, bx
    jz .nomerge
    mov cl, [si+bx]                 ; ...under the lower's: where it has a
    or cl, [si+bx+128]              ;   pixel the lower wins
    or cl, [si+bx+256]
    or cl, [si+bx+384]
    not cl
    and al, cl
    and ah, cl
    and dl, cl
    and dh, cl
    or al, [si+bx]
    or ah, [si+bx+128]
    or dl, [si+bx+256]
    or dh, [si+bx+384]
.nomerge:
    cmp ax, [es:di]
    jne .chg
    cmp dx, [es:di+2]
    je .same
.chg:
    mov [es:di], ax
    mov [es:di+2], dx
    call a13_group
.same:
    inc si
    add di, 4
    add word [a13_dst], 8
    dec bp
    jnz .grp
    inc word [a13_orow]
    add word [a13_dst0], A13_W
    dec byte [a13_nrow]
    jnz .orow
    add word [a13_pt], 32           ; the next tile row: 8 rows of 4 bytes
    inc word [a13_t]
    dec word [a13_tleft]
    jnz .tile
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; a13_group - AX = plane 1:0, DX = plane 3:2 of a group: its 8 pixels to the
; glass at [a13_dst]. SI, DI, BP and ES kept
a13_group:
    push si
    push di
    push bp
    push es
    mov cl, 4
    xor bx, bx                      ; BH stays 0: BL indexes a13_nt
    xor si, si                      ; the left four pixels, from the high nibbles
    xor di, di
    mov bl, al
    shr bl, cl
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+bx]
    or di, [a13_nt+bx+2]
    mov bl, ah
    shr bl, cl
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+64+bx]
    or di, [a13_nt+64+bx+2]
    mov bl, dl
    shr bl, cl
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+128+bx]
    or di, [a13_nt+128+bx+2]
    mov bl, dh
    shr bl, cl
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+192+bx]
    or di, [a13_nt+192+bx+2]
    mov bp, [a13_dst]
    mov es, [ar_vidseg]
    mov [es:bp], si
    mov [es:bp+2], di
    xor si, si                      ; the right four, from the low
    xor di, di
    mov bl, al
    and bl, 15
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+bx]
    or di, [a13_nt+bx+2]
    mov bl, ah
    and bl, 15
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+64+bx]
    or di, [a13_nt+64+bx+2]
    mov bl, dl
    and bl, 15
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+128+bx]
    or di, [a13_nt+128+bx+2]
    mov bl, dh
    and bl, 15
    shl bl, 1
    shl bl, 1
    or si, [a13_nt+192+bx]
    or di, [a13_nt+192+bx+2]
    mov [es:bp+4], si
    mov [es:bp+6], di
    pop es
    pop bp
    pop di
    pop si
    ret

; -----------------------------------------------------------------------------
; ar_ov8put - the pause box's row BP (the box's row, as ar_ovbox counts) on a
; one-byte-a-pixel glass: ar_ovrow's AR_OVC + 2 bytes of 1bpp, each bit a
; pixel of colour 15 or 0. Every register kept
; -----------------------------------------------------------------------------
ar_ov8put:
    push ax
    push cx
    push dx
    push si
    push di
    push es
    mov ax, [ar_ovy]
    add ax, bp
    mul word [ar_fsi+FSI_STRIDE]
    mov di, [ar_ovx]
    mov cl, 3
    shl di, cl
    add di, ax
    mov es, [ar_fsi+FSI_SEG]
    mov si, ar_ovrow
    mov cx, AR_OVC + 2
    cld
.b:
    lodsb
    mov ah, al
    mov dl, 8
.p:
    xor al, al
    shl ah, 1
    jnc .z
    mov al, 0x0F
.z:
    stosb
    dec dl
    jnz .p
    loop .b
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    ret
