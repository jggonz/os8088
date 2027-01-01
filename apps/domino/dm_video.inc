; dm_video.inc - Cuban Dominoes' drawing (SPEC.md 153.2), for the inside of
; its bracket. Near cdecl (SPEC.md 73.3): BP, DS, ES, DF kept, the rest not.
; x is a BYTE column everywhere but in dv_rect and the pointer, and every
; picture is opaque. Two families of card: four planes (VGA 12h, EGA 10h, and
; an EGA's registers cannot be read back, so nothing here reads one) and one.
; Registers between calls: write mode 0, set/reset off, bit mask FFh, no
; function. Map mask is set by whoever writes.
section .text

; the colours a 1bpp screen lights: ivory, gold, white (os88domino.py's LIT)
dv_lit: db 0, 0, 0FFh, 0, 0FFh, 0FFh, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0

%macro GC 2                     ; graphics controller %1 = %2. Uses AX, DX
    mov dx, 3CEh
    mov ax, %1 | (%2) << 8
    out dx, ax
%endmacro

; void dv_modeset10(void): the EGA's 640 x 350 after fsx_mode 0Dh (153.2)
_dv_modeset10:
    push bp
    push es
    mov ax, 0010h
    int 10h
    pop es
    pop bp
    ret

; void dv_palreg(int reg, int value): one attribute register, by the BIOS
_dv_palreg:
    push bp
    mov bp, sp
    push es
    mov bl, [bp+4]
    mov bh, [bp+6]
    mov ax, 1000h
    int 10h
    pop es
    pop bp
    ret

; void dv_dac(const unsigned char *rgb): DAC 0..15, 48 bytes
_dv_dac:
    push bp
    mov bp, sp
    push si
    mov si, [bp+4]
    mov cx, 48
    mov dx, 3C8h
    xor al, al
    out dx, al
    inc dx
    cld
.n:
    lodsb
    out dx, al
    loop .n
    pop si
    pop bp
    ret

; void dv_sysfont(void): the system's 8 x 8 letters 32..126 over dm_font's
_dv_sysfont:
    push bp
    push es
    push ds
    push si
    push di
    call OSAPI_FONT_GLYPHS      ; DX:SI, AL the first character, 8 bytes each
    mov cl, 32
    sub cl, al
    xor ch, ch
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add si, cx
    push ds
    pop es
    mov di, _dm_font
    mov ds, dx
    mov cx, 95 * 4
    cld
    rep movsw
    pop di
    pop si
    pop ds
    pop es
    pop bp
    ret

; void dv_fill(int xb, int y, int wb, int h, int colour)
_dv_fill:
    push bp
    mov bp, sp
    push es
    push di
    push si
    mov es, [_dv_seg]
    cld
    mov bx, [bp+12]
    cmp byte [_dv_mono], 0
    jne .mono
    mov dx, 3CEh
    mov ah, bl
    xor al, al                  ; set/reset = the colour
    out dx, ax
    mov ax, 0F01h               ; ...on every plane
    out dx, ax
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    jmp .go
.mono:
    mov al, [dv_lit+bx]
    mov ah, al
.go:
    mov si, [bp+6]
    shl si, 1
    add si, _dv_row
    mov dx, [bp+10]
    or dx, dx
    jz .done
.row:
    mov di, [si]
    inc si
    inc si
    add di, [bp+4]
    mov cx, [bp+8]
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb
    dec dx
    jnz .row
.done:
    cmp byte [_dv_mono], 0
    jne .out
    GC 1, 0
.out:
    pop si
    pop di
    pop es
    pop bp
    ret

; void dv_blit(unsigned seg, unsigned off, int stride, unsigned pstep,
;              int xb, int y, int wb, int h)
; a wb x h byte box out of a picture whose rows are `stride` apart and whose
; planes are `pstep` apart
_dv_blit:
    push bp
    mov bp, sp
    sub sp, 4                   ; [bp-2] our DS, [bp-4] the map mask
    push es
    push di
    push si
    mov [bp-2], ds
    mov byte [bp-4], 1
    mov es, [_dv_seg]
    cld
.plane:
    cmp byte [_dv_mono], 0
    jne .drawn
    mov dx, 3C4h
    mov al, 2
    mov ah, [bp-4]
    out dx, ax
.drawn:
    mov si, [bp+6]
    mov bx, [bp+14]
    shl bx, 1
    add bx, _dv_row
    mov dx, [bp+18]
    or dx, dx
    jz .next
.row:
    mov di, [bx]
    add bx, [_dv_step]
    add di, [bp+12]
    mov ax, si
    mov cx, [bp+16]
    mov ds, [bp+4]
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    mov ds, [bp-2]
    mov si, ax
    add si, [bp+8]
    dec dx
    jnz .row
.next:
    cmp byte [_dv_mono], 0
    jne .out
    mov ax, [bp+10]
    add [bp+6], ax
    shl byte [bp-4], 1
    cmp byte [bp-4], 10h
    jne .plane
.out:
    pop si
    pop di
    pop es
    add sp, 4
    pop bp
    ret

; void dm_pack(const unsigned char *planes, int step, int n, unsigned char *out)
; one row of n bytes in each of four planes `step` apart -> 4n bytes of packed
; pixels, the high nibble leftmost (the window's, where BLITP refuses)
_dm_pack:
    push bp
    mov bp, sp
    push es
    push si
    push di
    push ds
    pop es
    cld
    mov si, [bp+4]
    mov di, [bp+10]
.byte:
    mov bx, [bp+6]
    mov al, [si]                ; planes 0..3 in al, ah, dl, dh
    mov ah, [si+bx]
    add bx, bx
    mov dl, [si+bx]
    add bx, [bp+6]
    mov dh, [si+bx]
    inc si
    mov cx, 4
.pair:
%rep 2
    shl dh, 1
    rcl bl, 1
    shl dl, 1
    rcl bl, 1
    shl ah, 1
    rcl bl, 1
    shl al, 1
    rcl bl, 1
%endrep
    mov [di], bl
    inc di
    loop .pair
    dec word [bp+8]
    jnz .byte
    pop di
    pop si
    pop es
    pop bp
    ret

; void dv_text(int xb, int y, const char *s, int ink, int paper)
; The planes fall into four kinds by whether ink and paper have them. Two kinds
; are one value all over and are filled; the other two take the glyphs, as they
; are or turned over. So no byte is written twice, and no plane is drawn that
; need not be: 2 glyph passes at most where there were 4
_dv_text:
    push bp
    mov bp, sp
    sub sp, 6                   ; [bp-2] the kind, [bp-4] the length
    push es
    push di
    push si
    mov es, [_dv_seg]
    cld
    mov si, [bp+8]
    xor cx, cx
.len:
    lodsb
    or al, al
    jz .have
    inc cx
    jmp .len
.have:
    mov [bp-4], cx
    or cx, cx
    jnz .some
    jmp .out
.some:
    mov word [bp-2], 0
    cmp byte [_dv_mono], 0
    je .kind
    mov bx, [bp+10]             ; one plane: its kind is known
    mov al, [dv_lit+bx]
    mov bx, [bp+12]
    mov ah, [dv_lit+bx]
    and ax, 0201h
    or al, ah
    xor ah, ah
    mov [bp-2], ax
    jmp .draw
.kind:
    mov al, [bp+10]
    mov ah, [bp+12]
    test byte [bp-2], 1
    jnz .ink
    not al
.ink:
    test byte [bp-2], 2
    jnz .paper
    not ah
.paper:
    and ah, al
    and ah, 15                  ; the planes of this kind
    jz .next
    mov dx, 3C4h
    mov al, 2
    out dx, ax
.draw:
    mov ax, [bp-2]
    or al, al
    jz .fill                    ; neither: 0
    cmp al, 3
    je .fill                    ; both: FFh
    mov ah, 0                   ; ink alone: the glyph
    cmp al, 1
    je .glyphs
    mov ah, 0FFh                ; paper alone: its opposite
.glyphs:
    mov dx, [bp+4]
    mov si, [bp+8]
.ch:
    lodsb
    or al, al
    jz .next
    push si
    push ax
    sub al, 32
    mov cl, [_dv_fh]
    xor ch, ch
    mul cl
    mov si, ax
    add si, _dm_font
    pop ax
    mov bx, [bp+6]
    shl bx, 1
    add bx, _dv_row
.r:
    mov di, [bx]
    add di, dx
    inc bx
    inc bx
    lodsb
    xor al, ah
    stosb
    loop .r
    inc dx
    pop si
    jmp .ch
.fill:
    neg al                      ; 0 or 3 -> 0 or FFh
    sbb al, al
    mov dl, [_dv_fh]
    mov bx, [bp+6]
    shl bx, 1
    add bx, _dv_row
.f:
    mov di, [bx]
    add di, [bp+4]
    inc bx
    inc bx
    mov cx, [bp-4]
    rep stosb
    dec dl
    jnz .f
.next:
    cmp byte [_dv_mono], 0
    jne .out
    inc word [bp-2]
    cmp byte [bp-2], 4
    jae .out
    jmp .kind
.out:
    pop si
    pop di
    pop es
    add sp, 6
    pop bp
    ret

; void dv_rect(int x1, int y1, int x2, int y2, int colour)
; a one-pixel outline in PIXELS, on the screen; colour -1 turns the pixels
; over, and the same call again puts them back
_dv_rect:
    push bp
    mov bp, sp
    push es
    push di
    push si
    mov es, [_dv_seg]
    mov bx, [bp+12]
    cmp byte [_dv_mono], 0
    jne .mono
    mov dx, 3CEh
    mov ah, bl
    and ah, 15
    xor al, al
    out dx, ax
    mov ax, 0F01h
    out dx, ax
    or bx, bx
    jns .copy
    mov ax, 1803h               ; XOR with the latches
    out dx, ax
.copy:
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    jmp .draw
.mono:
    mov byte [dv_op], 2
    or bx, bx
    js .draw
    mov al, [dv_lit+bx]
    and al, 1
    mov [dv_op], al
.draw:
    mov bx, [bp+6]
    mov ax, [bp+4]
    mov cx, [bp+8]
    call dv_span
    mov bx, [bp+10]
    mov ax, [bp+4]
    mov cx, [bp+8]
    call dv_span
    mov bx, [bp+6]
.side:
    inc bx
    cmp bx, [bp+10]
    jge .done
    mov ax, [bp+4]
    mov cx, ax
    call dv_span
    mov ax, [bp+8]
    mov cx, ax
    call dv_span
    jmp .side
.done:
    cmp byte [_dv_mono], 0
    jne .out
    GC 1, 0
    GC 3, 0
    GC 8, 0FFh
.out:
    pop si
    pop di
    pop es
    pop bp
    ret

; dv_span - pixels AX..CX of row BX. Keeps BX
dv_span:
    push bx
    shl bx, 1
    mov di, [_dv_row+bx]
    mov si, cx
    mov cl, al
    and cl, 7
    mov dl, 0FFh
    shr dl, cl                  ; DL the first byte's pixels
    mov cx, si
    and cl, 7
    mov dh, 80h
    sar dh, cl                  ; DH the last byte's
    mov cl, 3
    shr ax, cl
    shr si, cl
    add di, ax
    sub si, ax                  ; SI bytes past the first
    mov bx, dx
    jnz .wide
    and bl, bh
    mov al, bl
    call dv_bits
    pop bx
    ret
.wide:
    mov al, bl
    call dv_bits
.mid:
    inc di
    dec si
    jz .last
    mov al, 0FFh
    call dv_bits
    jmp .mid
.last:
    mov al, bh
    call dv_bits
    pop bx
    ret

; dv_bits - the pixels AL of the byte ES:DI
dv_bits:
    cmp byte [_dv_mono], 0
    jne .mono
    mov ah, al
    mov al, 8
    mov dx, 3CEh
    out dx, ax
    mov al, [es:di]
    mov [es:di], al
    ret
.mono:
    cmp byte [dv_op], 1
    je .set
    ja .flip
    not al
    and [es:di], al
    ret
.set:
    or [es:di], al
    ret
.flip:
    xor [es:di], al
    ret

; --- the pointer: a pointing hand ----------------------------------------------
dv_hand:                        ; the whole shape, then its white inside
    dw 0000011000000000b, 0000000000000000b
    dw 0000111100000000b, 0000011000000000b
    dw 0000111100000000b, 0000011000000000b
    dw 0000111100000000b, 0000011000000000b
    dw 0000111100000000b, 0000011000000000b
    dw 0000111111100000b, 0000011000000000b
    dw 0000111111111100b, 0000011011000000b
    dw 0000111111111110b, 0000011011011000b
    dw 0110111111111111b, 0000011011011010b
    dw 1111111111111111b, 0110011111111110b
    dw 1111111111111111b, 0111011111111110b
    dw 0111111111111111b, 0011111111111110b
    dw 0011111111111111b, 0001111111111110b
    dw 0011111111111110b, 0001111111111100b
    dw 0001111111111110b, 0000111111111100b
    dw 0000111111111100b, 0000011111111000b
    dw 0000111111111100b, 0000011111111000b
    dw 0000111111111100b, 0000000000000000b
DV_HANDH equ 18

; void dv_cur_show(int x, int y): the fingertip at pixel x, y, what is under
; it kept. The caller hides it before it draws anything
_dv_cur_show:
    push bp
    mov bp, sp
    push es
    push di
    push si
    mov es, [_dv_seg]
    cld
    mov ax, [bp+4]
    sub ax, 5
    jns .x
    xor ax, ax
.x:
    mov cx, ax
    and cl, 7
    mov [dv_csh], cl
    mov cl, 3
    shr ax, cl
    mov [dv_cx], ax
    mov ax, [bp+6]
    mov [dv_cy], ax
    mov bx, DV_HANDH
    cmp word [_dv_cstep], 1
    je .rows
    shr bx, 1
.rows:
    mov cx, [_dv_h]
    sub cx, ax
    cmp cx, bx
    jbe .n
    mov cx, bx
.n:
    mov [dv_cn], cx
    mov cx, [_dv_wb]            ; and bytes across: 3, or what is left
    sub cx, [dv_cx]
    cmp cx, 3
    jbe .w
    mov cx, 3
.w:
    mov [dv_cw], cx
    xor ah, ah                  ; keep what is there
    call dv_curmove
    mov bx, [dv_cy]
    shl bx, 1
    add bx, _dv_row
    mov si, dv_hand
    mov bp, [dv_cn]
    cmp byte [_dv_mono], 0
    jne .row
    push bx
    GC 1, 0Fh
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    pop bx
.row:
    mov di, [bx]
    add di, [dv_cx]
    push bx
    lodsw                       ; the shape
    call dv_cshift
    mov [dv_cm], dx
    mov [dv_cm+2], al
    lodsw                       ; the inside
    call dv_cshift
    mov [dv_cd], dx
    mov [dv_cd+2], al
    cmp word [_dv_cstep], 1
    je .one
    add si, 4                   ; (every other row on a CGA's tall pixels)
.one:
    xor bx, bx
    mov cx, [dv_cw]
.b:
    cmp byte [_dv_mono], 0
    jne .mono
    mov dx, 3CEh
    xor ax, ax                  ; black, where the shape is
    out dx, ax
    mov al, [dv_cm+bx]
    call dv_bits
    mov ax, 0500h               ; white (C_WHITE), where its inside is
    out dx, ax
    mov al, [dv_cd+bx]
    call dv_bits
    jmp .nb
.mono:
    mov al, [dv_cm+bx]
    not al
    and al, [es:di]
    or al, [dv_cd+bx]
    mov [es:di], al
.nb:
    inc di
    inc bx
    loop .b
    pop bx
    inc bx
    inc bx
    dec bp
    jnz .row
    cmp byte [_dv_mono], 0
    jne .out
    GC 1, 0
    GC 8, 0FFh
.out:
    pop si
    pop di
    pop es
    pop bp
    ret

; AX shifted right by dv_csh across three bytes: DL, DH, AL left to right
dv_cshift:
    mov cl, [dv_csh]
    mov dh, al
    mov dl, ah
    xor al, al
    or cl, cl
    jz .out
    xor ch, ch
.s:
    shr dl, 1
    rcr dh, 1
    rcr al, 1
    loop .s
.out:
    ret

; void dv_cur_hide(void): what was under it, back
_dv_cur_hide:
    push bp
    push es
    push di
    push si
    mov es, [_dv_seg]
    cld
    mov ah, 1
    call dv_curmove
    pop si
    pop di
    pop es
    pop bp
    ret

; dv_curmove - AH = 0 the box under the pointer -> dv_cb, 1 back again
dv_curmove:
    mov [dv_cdir], ah
    mov si, dv_cb
    xor ah, ah                  ; the plane
.plane:
    cmp byte [_dv_mono], 0
    jne .set
    push ax
    mov dx, 3CEh
    mov al, 4                   ; read it
    out dx, ax
    mov cl, ah
    mov ah, 1
    shl ah, cl
    mov al, 2                   ; write it
    mov dx, 3C4h
    out dx, ax
    pop ax
.set:
    mov bx, [dv_cy]
    shl bx, 1
    add bx, _dv_row
    mov dx, [dv_cn]
.row:
    mov di, [bx]
    inc bx
    inc bx
    add di, [dv_cx]
    mov cx, [dv_cw]
.b:
    cmp byte [dv_cdir], 0
    jne .back
    mov al, [es:di]
    mov [si], al
    jmp .n
.back:
    mov al, [si]
    mov [es:di], al
.n:
    inc si
    inc di
    loop .b
    dec dx
    jnz .row
    inc ah
    cmp byte [_dv_mono], 0
    jne .out
    cmp ah, 4
    jne .plane
.out:
    ret

section .bss
dv_op:   resb 1
dv_csh:  resb 1
dv_cdir: resb 1
         resb 1
dv_cx:   resw 1
dv_cy:   resw 1
dv_cn:   resw 1
dv_cw:   resw 1
dv_cm:   resb 4
dv_cd:   resb 4
dv_cb:   resb 3 * DV_HANDH * 4
section .text

; int dm_muldiv(int a, int b, int c): a * b / c, unsigned
_dm_muldiv:
    push bp
    mov bp, sp
    mov ax, [bp+4]
    mul word [bp+6]
    div word [bp+8]
    pop bp
    ret
