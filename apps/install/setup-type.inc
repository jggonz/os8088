; The installer uses the active kernel glyphs, so every adapter (and every
; shipped boot disk) has the same source. Trim each cell to its ink, compose
; a row in package RAM, then scale and submit one opaque band (§6.3).
INT_STRIDE equ 94
INT_ROWS   equ 24
INT_FIRST  equ ' '
INT_LAST   equ '~'
INT_COUNT  equ INT_LAST - INT_FIRST + 1
INT_COMPACT equ 0               ; horizontal 1:1
INT_BODY    equ 1               ; horizontal 3:2
INT_TITLE   equ 2               ; horizontal 2:1

; Same inputs and register preservation as in_run. Headings grow by the
; lift included in the face's layout. Compact body and transfer log retain
; the native 8px grid.
in_type_heading:
    push ax
    mov ax, CBLACK | (CWHITE << 8)
    mov ah, [in_headlift]
    or ah, ah
    jz .plain
    add ah, 8
    mov [in_trows], ah
    mov byte [in_tscale], INT_TITLE
    mov ah, CWHITE
    call in_type_band
    pop ax
    ret
.plain:
    call in_run
    pop ax
    ret

in_type_body:
    push ax
    mov ax, CBLACK | (CWHITE << 8)
    call in_type_body_col
    pop ax
    ret

; Radio text retains the SDK's disabled ink. Keep its centre on the dot,
; whose renderer already positions the label for the compact 8px face.
in_type_radio:
    push dx
    mov byte [in_tradio], 1
    cmp word [in_screenh], 320
    jbe .draw
    sub dx, 2
    cmp word [in_screenh], 399
    jbe .draw
    sub dx, 2
.draw:
    call in_type_body_col
    mov byte [in_tradio], 0
    pop dx
    ret

in_type_body_col:
    cmp byte [in_full], 0
    je .plain
    cmp word [in_screenh], 320
    jbe .plain
    mov byte [in_trows], 12
    cmp word [in_screenh], 399
    jbe .band
    mov byte [in_trows], 16
.band:
    mov byte [in_tscale], INT_BODY
    jmp in_type_band
.plain:
    call OSAPI_FONT_RUN
    ret

in_type_band:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov [in_tpen], al
    mov [in_tstart], si
    mov byte [in_tcolumns], 0
    cmp byte [in_tradio], 0
    je .position
    cmp byte [in_page], P_DRIVERS
    jne .position
    inc byte [in_tcolumns]
.position:
    mov [in_tx], cx
    mov [in_ty], dx
    mov ax, [in_workx]
    add ax, [in_workw]
    sub ax, IN_LX
    cmp byte [in_tradio], 0
    je .edge
    mov ax, [in_rad+OS88UI_RD_RECT+4]
.edge:
    sub ax, cx
    jb .out
    and ax, -8
    cmp ax, (INT_STRIDE - 3) * 8
    jbe .width
    mov ax, (INT_STRIDE - 3) * 8
.width:
    or ax, ax
    jz .out
    mov [in_twide], ax
    push si
    call OSAPI_FONT_GLYPHS
    cmp ax, INT_FIRST | (INT_LAST << 8)
    jne .nofont
    cmp cx, 8
    jne .nofont
    mov es, dx
    mov [in_tfont], si
    cmp word [in_tseg], dx
    je .font
    mov [in_tseg], dx
    call in_type_metrics
.font:
    pop si
    call in_type_fit
    push es
    push ds
    pop es
    mov di, in_tbuf
    mov cx, (INT_STRIDE * 8) / 2
    mov ax, -1
    cld
    rep stosw
    pop es
    xor bp, bp                      ; current pixel within the band
.char:
    call in_type_take
    jc .vertical
    cmp ax, [in_twide]
    ja .vertical
    cmp bl, 0                       ; space has no ink; advance only
    je .next
    push ax
    push si
    call in_type_glyph
    pop si
    pop ax
.next:
    mov bp, ax
    jmp short .char
.nofont:
    pop si
    mov cx, [in_tx]
    mov dx, [in_ty]
    mov al, [in_tpen]
    mov ah, CWHITE
    call OSAPI_FONT_RUN
    jmp .out
.vertical:
    ; Expand from the bottom. At every step the source row is at or
    ; above the destination, so the eight composed originals stay live.
    push ds
    pop es
    mov byte [in_tgray], 0
    cmp byte [in_tpen], CBLACK
    je .rows
    call OSAPI_VIDEO
    cmp dh, 1
    jne .rows
    inc byte [in_tgray]
.rows:
    xor ah, ah
    mov al, [in_trows]
    dec ax
    mov dx, ax
    mov cx, INT_STRIDE
    mul cl
    mov di, in_tbuf
    add di, ax
.row:
    push dx
    push di
    mov ax, dx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    div byte [in_trows]
    mul cl
    mov si, in_tbuf
    add si, ax
    rep movsb
    mov cx, INT_STRIDE
    pop di
    pop dx
    cmp byte [in_tgray], 0
    je .previous
    ; On 1bpp (where BLIT1_PEN has no effect), retain the disabled pattern.
    mov al, 0x55
    test dl, 1
    jz .gray
    not al
.gray:
    push cx
    push di
.graybyte:
    or [di], al
    inc di
    loop .graybyte
    pop di
    pop cx
.previous:
    sub di, INT_STRIDE
    dec dx
    jns .row

    mov al, CWHITE
    mov ah, [in_tpen]
    call OSAPI_GFX_BLIT1_PEN
    mov si, in_tbuf
    mov bp, INT_STRIDE
    mov ax, [in_tx]
    mov bx, [in_ty]
    mov cx, [in_twide]
    xor dh, dh
    mov dl, [in_trows]
    call OSAPI_GFX_BLIT1
    mov ax, CWHITE | (CBLACK << 8)
    call OSAPI_GFX_BLIT1_PEN
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Preserve the height. Where a proportional run is too wide, select the
; next horizontal scale for the whole line rather than truncating its end.
; Spaces appended for the fixed font's erase do not shrink the live text.
in_type_fit:
    push si
.try:
    xor bp, bp
.check:
    call in_type_take
    jc .out
    mov bp, ax
    or bx, bx
    jz .check
    cmp ax, [in_twide]
    jbe .check
    pop si
    cmp byte [in_tscale], INT_COMPACT
    je .done
    dec byte [in_tscale]
    push si
    jmp short .try
.out:
    pop si
.done:
    ret

; SI = next character; BP = pen pixel; out BX = glyph and AX = next pen.
; CF marks the end. Translate unsupported printable bytes to '?'.
in_type_take:
    lodsb
    or al, al
    jz .end
    cmp byte [in_tcolumns], 0
    je .index
    call in_type_driver_column
.index:
    sub al, INT_FIRST
    cmp al, INT_COUNT
    jb .glyph
    mov al, '?' - INT_FIRST
.glyph:
    xor ah, ah
    mov bx, ax
    mov al, [in_tadvance+bx]
    cmp byte [in_tscale], INT_COMPACT
    je .advance
    cmp byte [in_tscale], INT_TITLE
    je .double
    mov ah, al
    inc ah
    shr ah, 1
    add al, ah                      ; 1.5 pixels per glyph column
    jmp short .advance
.double:
    shl al, 1
.advance:
    add al, 2                       ; at least two pixels between glyphs
    xor ah, ah
    add ax, bp
    clc
    ret
.end:
    stc
    ret

; Driver strings keep their two fixed-font column offsets on the compact
; path. On proportional rows, map those offsets to aligned pixel columns.
in_type_driver_column:
    mov bx, si
    sub bx, [in_tstart]         ; LODSB already read this column's first byte
    cmp bx, IND_NAME_CELLS + 1
    jne .state
    mov bx, 192
    jmp short .snap
.state:
    cmp bx, IND_NAME_CELLS + IND_STATUS_CELLS + 1
    jne .out
    mov bx, 310
.snap:
    cmp bp, bx
    jae .out
    mov bp, bx
.out:
    ret

; ES:SI covers ASCII 32..126. Bank each glyph's leading blank columns
; and width, including a three-column space. SI need not be preserved.
in_type_metrics:
    xor bx, bx
.glyph:
    mov cx, 8
    xor al, al
.scan:
    or al, [es:si]
    inc si
    loop .scan
    mov dl, 3
    or al, al
    jz .save
.left:
    test al, 0x80
    jnz .wide
    shl al, 1
    inc cl
    jmp short .left
.wide:
    xor dl, dl
.bit:
    inc dl
    shl al, 1
    jnz .bit
.save:
    mov [in_ttrim+bx], cl
    mov [in_tadvance+bx], dl
    inc bx
    cmp bx, INT_COUNT
    jb .glyph
    ret

; BX = glyph index, BP = current pixel. Stamp the eight original rows into
; a shifted three-byte window. The band starts as lit paper; ink clears bits.
in_type_glyph:
    mov cl, [in_ttrim+bx]
    mov [in_tskip], cl
    mov ax, bx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov si, [in_tfont]
    add si, ax
    mov ax, bp
    mov cl, al
    and cl, 7
    mov [in_tphase], cl
    mov cl, 3
    shr ax, cl
    mov di, in_tbuf
    add di, ax
    mov bx, in_t1half
    cmp byte [in_tscale], INT_TITLE
    jne .mode
    mov bx, in_t2
.mode:
    mov ch, 8
.row:
    mov al, [es:si]
    inc si
    mov cl, [in_tskip]
    shl al, cl
    mov ah, al
    cmp byte [in_tscale], INT_COMPACT
    jne .expand
    xor al, al
    jmp short .phase
.expand:
    mov cl, 4
    shr al, cl
    xlat
    xchg al, ah
    and al, 15
    xlat
    cmp bx, in_t2
    je .phase
    mov dl, al
    shr dl, cl
    shl al, cl
    shl ah, 1
    shl ah, 1
    or ah, dl
.phase:
    xor dl, dl
    mov cl, [in_tphase]
    or cl, cl
    jz .stamp
.shift:
    shr ax, 1
    rcr dl, 1
    dec cl
    jnz .shift
.stamp:
    not ax
    not dl
    and [di], ah
    and [di+1], al
    and [di+2], dl
    add di, INT_STRIDE
    dec ch
    jnz .row
    ret

; Nibble expansion, first and third bits repeated for the 3:2 scale.
in_t1half: db 0,1,6,7,8,9,14,15,48,49,54,55,56,57,62,63
in_t2:     db 0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255

in_tscale:  db 0
in_trows:    db 0
in_tskip:    db 0
in_tphase:   db 0
in_tpen:     db 0
in_tradio:   db 0
in_tgray:    db 0
in_tcolumns: db 0
in_tseg:     dw 0
in_tfont:    dw 0
in_tx:       dw 0
in_ty:       dw 0
in_twide:    dw 0
in_tstart:   dw 0

in_tbuf      equ in_face_end
in_ttrim     equ in_tbuf + INT_STRIDE * INT_ROWS
in_tadvance  equ in_ttrim + INT_COUNT
in_type_end  equ in_tadvance + INT_COUNT
