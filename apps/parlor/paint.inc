; Parlor private drawing thunks, SmallerC cdecl (§73.3).
; Clobber AX/BX/CX/DX/SI/DI/ES like the SDK. DS is the current package.
; Table entry: plane 0, pixel width, height, plane step, all words.
; The two mono versions immediately follow the last colour plane.
_sprite:
    push bp
    mov bp, sp
    mov si, [bp+4]
    inc si                      ; -1 is the title picture
    shl si, 1
    shl si, 1
    shl si, 1
    add si, _pictures
    mov ax, [bp+6]
    add ax, [_origin]
    mov bx, [bp+8]
    mov dx, [si+4]
    cmp word [_shift], 0
    je .height
    shr bx, 1
    shr dx, 1
.height:
    add bx, [_origin+2]
    mov cx, [si+2]
    mov di, [si+6]
    mov si, [si]
    push ds
    pop es
    mov bp, cx
    shr bp, 1
    shr bp, 1
    shr bp, 1
    cmp word [_mono], 0
    jne .band
    or di, 0x4000               ; walk clips, §5.4.3.6
    call OSAPI_GFX_BLITP
    jmp short .check
.band:
    cmp word [_shift], 0
    je .tall
    add si, di
.tall:
    shl di, 1
    shl di, 1
    add si, di
    call OSAPI_GFX_BLIT1
.check:
    pop bp
    jc .refused
    ret
.refused:
    jmp _parlor_fallback         ; same cdecl arguments

; Four consecutive pixels of a plane become one word. Bit 3 of the
; index is the leftmost dot (bit 4 of the first byte). Shift and OR
; from plane 3 to 0. A zero step replicates a mono plane in all four.
parlor_spread:
    dw 0x0000,0x0100,0x1000,0x1100,0x0001,0x0101,0x1001,0x1101
    dw 0x0010,0x0110,0x1010,0x1110,0x0011,0x0111,0x1011,0x1111

; parlor_row(bits, step, groups) -> packed[], one row up to 352 pixels
_parlor_row:
    push bp
    mov bp, sp
    mov si, [bp+4]
    mov cx, [bp+8]
    mov bp, [bp+6]
    mov di, _packed
.group:
    add si, bp
    add si, bp
    add si, bp
    xor ax, ax
    xor dx, dx
    push cx
    mov cx, 4
.plane:
    shl ax, 1
    shl dx, 1
    xor bx, bx
    mov bl, [si]
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shl bx, 1
    or ax, [parlor_spread+bx]
    mov bl, [si]
    and bl, 15
    shl bx, 1
    or dx, [parlor_spread+bx]
    sub si, bp
    loop .plane
    add si, bp
    inc si
    mov [di], ax
    mov [di+2], dx
    add di, 4
    pop cx
    loop .group
    pop bp
    ret

; parlor_diff(old, text) -> first changed cell or -1. Update the cache
; and emit a terminated run in _span. Clear a stale suffix with spaces.
_parlor_diff:
    push bp
    mov bp, sp
    mov di, [bp+4]
    mov si, [bp+6]
    push ds
    pop es
    cld
    mov cx, 22
    cmp word [_redraw], 0
    jne .different
.same:
    mov al, [si]
    cmp al, [di]
    jne .different
    or al, al
    jz .clean
    inc si
    inc di
    loop .same
.clean:
    mov ax, -1
    pop bp
    ret
.different:
    mov dx, 22
    sub dx, cx
    mov bx, _span
.copy:
    lodsb
    or al, al
    jz .tail
    stosb
    mov [bx], al
    inc bx
    loop .copy
    jmp short .end
.tail:
    cmp byte [di], 0
    je .end
    stosb
    mov byte [bx], ' '
    inc bx
    loop .tail
.end:
    mov byte [bx], 0
    mov ax, dx
    pop bp
    ret
