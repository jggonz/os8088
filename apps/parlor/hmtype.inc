; Hangman (§155.5). One temporary tile in the header picture slot.
; cdecl hm_tint(letter 0..25, white foreground 0/1, background colour).
; The first 32 bytes of each letter mask are 16x16, then 16x8 for CGA.
; Tint one glyph in words. No pixel loop, disk access or allocation.
section .bss
_hm_tile: resb 176
section .text
_hm_tint:
    push bp
    mov bp,sp
    push ds
    pop es
    cld
    mov si,[bp+4]
    shl si,1
    shl si,1
    shl si,1
    mov si,[_pictures+4*8+si]     ; header + portrait + two arrows
    mov dx,[bp+6]
    neg dx                       ; foreground, all ones or all zero
    cmp word [_mono],0
    jnz .mono
    mov bx,[bp+8]
    mov di,_hm_tile
    mov bp,4
.plane:
    mov cx,16
    shr bx,1
    sbb ax,ax                    ; background for this plane
    cmp ax,dx
    jne .mask
    rep stosw
    jmp short .next
.mask:
    push si
.copy:
    lodsw
    xor ax,dx
    not ax
    stosw
    loop .copy
    pop si
.next:
    dec bp
    jnz .plane
    pop bp
    ret
.mono:
    mov di,_hm_tile+128
    mov cx,24
    not dx
.tint:
    lodsw
    xor ax,dx
    stosw
    loop .tint
    pop bp
    ret
