; CGA document text (SPEC.md 6.1). The caller owns the graphics lock.
; DS:SI = NUL string, CX/DX = x/y. AX bits 0/1/2 = reverse/bold/italic.
; Scratch is local to the package and only lives for this paint.
%ifdef OS7_SMALL_PLAIN
OS7_COLS equ 20                 ; four bands span an 80-column CGA line
%else
OS7_COLS equ 16
%endif
os7_run:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov [os7_x], cx
    mov [os7_y], dx
%ifndef OS7_SMALL_PLAIN
    mov [os7_style], al
    and al, 1
    dec al
    mov [os7_paper], al
%endif
    push si
    mov al, KBDV_GLYPHS
    call OSAPI_KEYBOARD
    jnc .face
    call OSAPI_FONT_GLYPHS       ; older kernels have the stable ASCII face
.face:
    mov es, dx
    mov bp, si
    mov [os7_last], ah
    pop si
.chunk:
    mov di, os7_band
.cell:
    lodsb
    or al, al
    jz .emit
    cmp al, [os7_last]
    ja .blank
    sub al, 32
    jnc .glyph
.blank:
    xor al, al
.glyph:
    xor ah, ah
%ifdef OS7_SMALL_PLAIN
    mov cl, 3
    shl ax, cl
%else
    shl ax, 1
    shl ax, 1
    shl ax, 1
%endif
    mov bx, bp
    add bx, ax
    mov al, [es:bx]
    inc bx
    or al, [es:bx]              ; accent and first capital scanline share a row
    mov cx, 7
.row:
%ifdef OS7_SMALL_PLAIN
    not al                      ; black plain letters on white
%else
    test byte [os7_style], 4
    jz .weight
    cmp cl, 4
    jbe .weight
    shr al, 1
.weight:
    test byte [os7_style], 2
    jz .ink
    mov ah, al
    shr ah, 1
    or al, ah
.ink:
    xor al, [os7_paper]
%endif
    mov [di], al
    add di, OS7_COLS
    dec cx
    jz .next
    inc bx
    mov al, [es:bx]
    jmp short .row
.next:
    sub di, OS7_COLS*7-1
    cmp di, os7_band+OS7_COLS
    jb .cell
    call os7_put
    jmp .chunk
.emit:
    cmp di, os7_band
    je .done
    call os7_put
.done:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; DI = end of the first row. Keep string SI, glyph base BP and segment ES.
os7_put:
    push si
    push bp
    push es
    push ds
    pop es
    sub di, os7_band
    mov [os7_n], di
%ifndef OS7_SMALL_PLAIN
    mov ax, CWHITE | (CBLACK << 8)
    call OSAPI_GFX_BLIT1_PEN    ; CGA's mono blitter consumes lit/unlit directly
%endif
    mov ax, [os7_x]
    mov bx, [os7_y]
    mov si, os7_band
    mov bp, OS7_COLS
%ifdef OS7_SMALL_PLAIN
    mov cl, 3
    shl di, cl
    mov cx, di
%else
    mov cx, ax
    and cx, 7
    jz .put
    ; BLIT1's head byte is the byte containing x, so shift the source
    ; into display byte columns before it applies its two edge masks.
    mov di, os7_shifted
    mov dx, 7
.shiftrow:
    push si
    push di
    mov bx, [os7_n]
    xor ah, ah
.shift:
    lodsb
    mov ch, al
    ror ax, cl
    stosb
    mov ah, ch
    dec bx
    jnz .shift
    xor al, al
    ror ax, cl
    stosb
    pop di
    pop si
    add si, OS7_COLS
    add di, OS7_COLS+1
    dec dx
    jnz .shiftrow
    mov si, os7_shifted
    mov bp, OS7_COLS+1
.put:
    mov ax, [os7_x]
    mov bx, [os7_y]
    mov cx, [os7_n]
    shl cx, 1
    shl cx, 1
    shl cx, 1
%endif
    add [os7_x], cx
    mov dx, 7
%ifdef OS7_SMALL_PLAIN
    test al, 7                  ; small's aligned BLIT1 has no head mask
    jnz .fallback
%endif
    call OSAPI_GFX_BLIT1
    jnc .out
    ; kern_small only accepts an aligned x. Expand one row of the
    ; original band at a time. os7_shifted is free after BLIT1 refuses.
%ifndef OS7_SMALL_PLAIN
    mov si, os7_band
%endif
.fallback:
    push ax
    push bx
    push dx
    push si
    mov di, os7_shifted
    mov dx, [os7_n]
.byte:
    lodsb
    mov ah, al
    mov bx, 4
.pair:
    shl ah, 1
    sbb al, al
    and al, 0xf0
    mov bh, al
    shl ah, 1
    sbb al, al
    and al, 0x0f
    or al, bh
    stosb
    dec bl
    jnz .pair
    dec dx
    jnz .byte
    pop si
    pop dx
    pop bx
    pop ax
    push si
    push dx
    mov si, os7_shifted
    mov dx, 1
    mov bp, OS7_COLS*4
    call OSAPI_GFX_BLIT4
    pop dx
    pop si
    add si, OS7_COLS
    inc bx
    dec dx
    jnz .fallback
.out:
    pop es
    pop bp
    pop si
    ret

%ifndef OS7_SMALL_PLAIN
os7_x: dw 0
os7_y: dw 0
os7_n: dw 0
os7_last: db 0
os7_style: db 0
os7_paper: db 0
os7_band: times OS7_COLS*7 db 0
os7_shifted: times (OS7_COLS+1)*7 db 0
%endif
