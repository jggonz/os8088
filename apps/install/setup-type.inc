; Full-screen headings: the active kernel glyphs (so every adapter and every
; shipped boot disk has the same source) at exactly 2 x 2, composed in
; package RAM and put down as one opaque band (§6.3). Body text, radio
; labels and the transfer log stay on the native 8x8 grid (in_run).
INT_STRIDE equ 94               ; band bytes a row: 47 characters at 16px
INT_ROWS   equ 16
INT_FIRST  equ ' '
INT_LAST   equ '~'

; Same inputs and register preservation as in_run. A display with no lift
; (CGA's 200 lines), a heading wider than the pane, or a font OSAPI_FONT_GLYPHS
; cannot hand out draws in_run's 8x8 instead.
in_type_heading:
    cmp byte [in_headlift], 0
    je in_run
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bp, cx                      ; BP:DX = the band's top left
    mov ax, [in_workx]              ; band width: to the pane's right margin,
    add ax, [in_workw]              ; so a shorter heading erases a longer one
    sub ax, IN_LX
    sub ax, cx
    jbe .plain
    and ax, -8
    cmp ax, INT_STRIDE * 8
    jbe .width
    mov ax, INT_STRIDE * 8
.width:
    mov bx, ax
    push si
    xor cx, cx                      ; 16px a character must fit inside it
.len:
    lodsb
    or al, al
    jz .counted
    add cx, 16
    jmp short .len
.counted:
    pop si
    cmp cx, bx
    ja .plain
    push dx
    push si
    call OSAPI_FONT_GLYPHS          ; DX:SI = glyph INT_FIRST
    mov di, si
    cmp ax, INT_FIRST | (INT_LAST << 8)
    jne .nofont
    cmp cx, 8
    jne .nofont
    mov es, dx
    pop si
    pop dx
    push bx
    push dx
    push es                         ; ES:DI = the glyphs while DS composes
    push ds
    pop es
    push di
    mov di, in_tbuf                 ; lit paper; ink clears bits
    mov cx, (INT_STRIDE * INT_ROWS) / 2
    mov ax, -1
    cld
    rep stosw
    pop dx                          ; DX = the glyphs' offset
    pop es
    mov di, in_tbuf
    mov bx, in_t2
.char:
    lodsb
    or al, al
    jz .blit
    sub al, INT_FIRST
    cmp al, INT_LAST - INT_FIRST
    jbe .glyph
    mov al, '?' - INT_FIRST
.glyph:
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, dx
    push si
    push di
    mov si, ax
    mov ch, 8
.row:
    mov al, [es:si]                 ; one row: each nibble doubled to a byte
    inc si
    mov ah, al
    mov cl, 4
    shr al, cl
    xlat
    xchg al, ah
    and al, 15
    xlat
    not ax                          ; AH = the left byte, AL = the right
    xchg al, ah                     ; ...stored left first
    mov [di], ax                    ; ...and each row twice
    mov [di+INT_STRIDE], ax
    add di, 2 * INT_STRIDE
    dec ch
    jnz .row
    pop di
    pop si
    inc di
    inc di
    jmp short .char
.blit:
    pop bx                          ; BX = top
    pop cx                          ; CX = width
    push ds                         ; the band is ES:SI
    pop es
    mov ax, bp
    mov si, in_tbuf
    mov bp, INT_STRIDE
    mov dx, INT_ROWS
    call OSAPI_GFX_BLIT1            ; the default pen: 1 = white, 0 = black
    jmp short .out
.nofont:
    pop si
    pop dx
.plain:
    mov cx, bp
    call in_run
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

in_t2: db 0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255
