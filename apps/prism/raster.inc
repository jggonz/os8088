; Prism's source plug-in drawing calls (§152.2). Only the worker writes
; these variables. A line walks all the colour planes together, with no
; multiply, divide, address calculation or kernel call in the pixel loop.
PR_STRIDE equ 32
PR_PLANE  equ PR_STRIDE * 144
PR_PAGE   equ 4 * PR_PLANE

; Build a logical-to-device row map once. Map the two ends of a line
; before walking it so even a one-pixel diagonal survives on CGA.
pr_map:
    xor si, si
    mov cx, 144
.next:
    mov ax, si
    mul word [pr_height]
    div cx
    mov [pr_y + si], al
    inc si
    cmp si, cx
    jbe .next
    ret

; AX, BX = in-bounds device point. Return DI = byte, AL = bit, AH =
; inverse, BL = colour. Preserve CX, DX, SI and BP.
pr_address:
    mov di, bx
    shl di, 1
    shl di, 1
    shl di, 1
    shl di, 1
    shl di, 1
    mov bx, ax
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add di, bx
    add di, [pr_back]
    and ax, 7
    mov bx, ax
    mov al, [pr_bits + bx]
    mov ah, al
    not ah
    mov bl, [pr_ink]
    ret

; Replacing the bit matters at a crossing or on the rim of a filled face.
%macro PR_PLANE_BIT 2
    test bl, %1
    jz %%clear
    or [di + %2 * PR_PLANE], al
    jmp short %%done
%%clear:
    and [di + %2 * PR_PLANE], ah
%%done:
%endmacro

pr_write:
    cmp byte [pr_mono], 0
    je .colour
    test bl, bl
    jz .dark
    or [di], al
    ret
.dark:
    and [di], ah
    ret
.colour:
    PR_PLANE_BIT 1, 0
    PR_PLANE_BIT 2, 1
    PR_PLANE_BIT 4, 2
    PR_PLANE_BIT 8, 3
    ret

pr_dot:
    cmp ax, 256
    jae .out
    cmp bx, 144
    jae .out
    push ax
    push bx
    push di
    mov bl, [pr_y + bx]
    call pr_address
    call pr_write
    pop di
    pop bx
    pop ax
.out:
    ret

; Bresenham in device space. DI follows the byte and AL the bit inside
; it. The increment of the minor axis costs a carry test on the error.
%macro PR_RIGHT 0
    ror ah, 1
    ror al, 1
    jnc %%same
    inc di
%%same:
%endmacro
pr_line:
    PR_SAVE
    mov bl, [pr_y + bx]
    mov si, dx
    mov dl, [pr_y + si]
    cmp ax, cx
    jbe .ordered
    xchg ax, cx
    xchg bx, dx
.ordered:
    sub cx, ax
    mov bp, PR_STRIDE
    sub dx, bx
    jns .down
    neg dx
    neg bp
.down:
    call pr_address
    cmp cx, dx
    jb .steep
    mov [pr_major], cx
    mov si, cx
    shr si, 1
    inc cx
.across:
    call pr_write
    PR_RIGHT
    sub si, dx
    jnc .flat
    add si, [pr_major]
    add di, bp
.flat:
    loop .across
    jmp short .done
.steep:
    xchg cx, dx
    mov [pr_major], cx
    mov si, cx
    shr si, 1
    inc cx
.vertical:
    call pr_write
    add di, bp
    sub si, dx
    jnc .straight
    add si, [pr_major]
    PR_RIGHT
.straight:
    loop .vertical
.done:
    PR_RESTORE
    ret

; Merge AL into one byte, preserving the bits outside the mask.
%macro PR_MASK 1
    mov ah, [di]
    xor ah, al
    and ah, %1
    xor [di], ah
%endmacro

; One inclusive run, clipped in signed coordinates. ES = package data.
; Whole interior bytes are stores. Only the two ends need merging.
pr_span:
    cmp bx, 144
    jae .out
    cmp ax, 255
    jg .out
    test cx, cx
    js .out
    cmp ax, cx
    jle .visible
.out:
    ret
.visible:
    PR_SAVE
    test ax, ax
    jns .left
    xor ax, ax
.left:
    cmp cx, 255
    jle .right
    mov cx, 255
.right:
    mov bl, [pr_y + bx]
    mov si, bx
    mov di, bx
    shl di, 1
    shl di, 1
    shl di, 1
    shl di, 1
    shl di, 1
    add di, [pr_back]
    mov bx, ax
    and bx, 7
    mov dl, [pr_first + bx]
    mov bx, cx
    and bx, 7
    mov dh, [pr_last + bx]
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add di, ax
    shr cx, 1
    shr cx, 1
    shr cx, 1
    sub cx, ax
    jnz .wide
    and dl, dh
.wide:
    mov bp, cx
    xor bx, bx
    mov bl, [pr_ink]
    cmp byte [pr_mono], 0
    je .planes
    ; Texture differentiates faces in mono. Choose the pattern in
    ; device space, so a repeated scanline keeps the same dither phase.
    and si, 1
    shl bx, 1
    mov al, [pr_tone + bx + si]
    mov bh, 1
    jmp short .store
.planes:
    mov bh, 4
.plane:
    shr bl, 1
    sbb al, al
.store:
    PR_MASK dl
    test bp, bp
    jz .advance
    mov si, di
    inc di
    mov cx, bp
    dec cx
    rep stosb
    PR_MASK dh
    mov di, si
.advance:
    add di, PR_PLANE
    dec bh
    jnz .plane
    PR_RESTORE
    ret

pr_bits:  db 128,64,32,16,8,4,2,1
pr_first: db 255,127,63,31,15,7,3,1
pr_last:  db 128,192,224,240,248,252,254,255
pr_tone:  db 0,0, 0x88,0x22, 0xaa,0x00, 0xaa,0x55
          db 0x11,0x44, 0xcc,0x33, 0xff,0, 0xee,0xbb
          db 0x55,0xaa
          times 14 db 255
pr_major: dw 0
pr_ink:   db 15
pr_y:     times 145 db 0
pr_sin:
%include "wire/wiresin.inc"
