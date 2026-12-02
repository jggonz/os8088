; Monochrome diffusion on the scaled picture. Both ends of a damaged
; strip need the other samples in their tiles (below-left crosses back
; towards the visible pixels). Replay at most 15 preceding rows.
PX_ATW      equ 128
PX_ATH      equ 16
PX_ATLUT    equ 0
PX_ATROW    equ 256
PX_ATBUF    equ 1280
PX_ATSTRIDE equ 1056                ; room for eight guarded tiles
%define ATK_STRIDE PX_ATSTRIDE
%include "pxatkinson.inc"
%undef ATK_STRIDE

; AX = first screen x, BX = view, [px_cgrp] = output bytes. Preserves all.
px_atset:
    mov byte [px_aton], 0
    cmp byte [px_tdepth], 1
    jne .ret
    cmp byte [px_dither], 2
    jne .ordered
    cmp word [px_cgrp], 96          ; up to a 768 px span plus partial tiles
    ja .ordered
    cmp byte [px_busy], 1
    jne .ready
    cmp byte [px_cur + PXR_FMT], PXF_GIF
    je .ordered                     ; frame one might be an animation
    jmp short .diff
.ready:
    cmp byte [px_anim], 0
    jne .ordered                    ; independent animation damage
.diff:
    push ax
    push bx
    push cx
    push dx
    push di
    push si
    push es
    mov es, [px_vseg]
    sub ax, [bx + VW_IX]            ; pixel offsets in the scaled picture
    mov dx, ax
    and dx, PX_ATW - 1
    mov [px_atskip], dx
    sub ax, dx
    mov cx, [px_cgrp]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, dx
    add cx, PX_ATW - 1
    and cx, -PX_ATW
    mov dx, [bx + VW_DW]
    sub dx, ax
    cmp cx, dx
    jbe .width
    mov cx, dx                      ; never sample padding past the master
.width:
    mov [px_atwidth], cx
    mov cx, ax                      ; initial horizontal DDA at the tile edge
    mov ax, [bx + VW_HS]
    mov dx, [bx + VW_HS + 2]
    call px_mulx
    mov [px_athfrac], ax
    mov [px_athint], dx
    mov word [px_atnext], -1
    mov byte [px_aton], 1
    cmp byte [px_atscratch], 0
    jne .out
    mov si, px_pal
    mov di, PX_ATLUT
    mov cx, 256
.lut:
    call px_light
    sub al, 128
    stosb
    add si, 3
    loop .lut
    mov byte [px_atscratch], 1
.out:
    pop es
    pop si
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret
.ordered:
    cmp byte [px_atscratch], 0
    je .ret
    call px_texpand                 ; restores the ordered tables after diffusion
    ret

; AX = screen y, ES:DI = packed output in the view. DI advances by cgrp.
px_atcrow:
    mov bx, [px_cbv]
    sub ax, [bx + VW_IY]
    mov [px_atlast], ax
    test al, PX_ATH - 1
    jz .restart
    cmp ax, [px_atnext]
    je .row
.restart:
    and ax, -PX_ATH
    mov [px_atnext], ax
    push di
    mov di, PX_ATBUF
    mov cx, PX_ATSTRIDE             ; both byte rows, including guards
    xor ax, ax
    rep stosw
    pop di
.row:
    push di
    mov ax, [bx + VW_VS]
    mov dx, [bx + VW_VS + 2]
    mov cx, [px_atnext]
    call px_mulx
    mov ax, dx
    call px_mrow                    ; ES:DI = the master row
    mov si, di
    add si, [px_athint]
    mov dx, [px_athfrac]
    mov bp, [px_chfrac]
    mov bx, [px_chint]
    mov cx, [px_atwidth]
    mov ax, es
    mov es, [px_vseg]
    push ds
    mov ds, ax
    mov di, PX_ATROW
.sample:
    lodsb
    stosb
    add dx, bp
    adc si, bx
    loop .sample
    pop ds
    mov cx, [px_atwidth]
    mov si, PX_ATROW
    mov di, PX_ATBUF + 1
    push ds
    push es
    pop ds
.tile:
    push cx
    cmp cx, PX_ATW
    jbe .count
    mov cx, PX_ATW
.count:
    mov bx, si                      ; replace indices with 0/1 in place
    mov bp, PX_ATLUT
    call px_atrow
    add di, 3                       ; guards isolate adjacent tiles
    pop cx
    sub cx, PX_ATW
    ja .tile
    pop ds
    pop di
    mov ax, [px_atnext]
    inc word [px_atnext]
    mov bx, [px_cbv]
    cmp ax, [px_atlast]
    jb .row
    mov si, [px_atskip]
    add si, PX_ATROW
    mov cx, [px_cgrp]
    push ds
    push es
    pop ds
.pack:
%rep 8
    lodsb
    shr al, 1
    rcl ah, 1
%endrep
    mov al, ah
    stosb
    loop .pack
    pop ds
    ret
