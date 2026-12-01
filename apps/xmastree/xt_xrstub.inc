; xt_xrstub.inc - TEMPORARY stand-ins for the room compositor (XR-API.md),
; so the runtime builds and runs before apps/xmastree/xt_draw.inc lands on
; feat/xmastree. Runtime lane; deleted (and the shim's %include switched) the
; day the draw lane's file is merged. Only what the runtime needs to be
; DRIVEN is real: xr_fletcher (the pack reader's checksum) and a flat fill
; for the base so a strip is never left as band garbage. Everything else
; draws nothing.
section .text
_xr_setup:
_xr_view:
_xr_basesegs:
_xr_glass:
_xr_dots:
_xr_spr:
_xr_pic:
_xr_outline:
_xr_decimate:
    ret
_xr_opaque:
    xor ax,ax
    ret

; void xr_base(void): the strip's whole band in dark grey (a stand-in)
_xr_base:
    mov ax,8
    push ax
    mov ax,[bx_y0]
    add ax,[bx_h]
    dec ax
    push ax
    mov ax,[bx_x0]
    add ax,[bx_w]
    dec ax
    push ax
    push word [bx_y0]
    push word [bx_x0]
    call _bx_fill
    add sp,10
    ret

; unsigned xr_fletcher(unsigned seg, unsigned off, unsigned len)
; Fletcher-16 as xt_codec.c's xt_fletcher16: a = (a + byte) mod 255,
; b = (b + a) mod 255, answer a | b << 8.
_xr_fletcher:
    push bp
    mov bp,sp
    push ds
    push si
    mov si,[bp+6]
    mov cx,[bp+8]
    mov ds,[bp+4]
    xor ax,ax                       ; AL = a, AH = b
    jcxz .done
.lp:
    mov dl,[si]
    inc si
    add al,dl
    adc al,0                        ; a + byte >= 256: minus 255
    cmp al,255
    jne .a
    xor al,al
.a:
    add ah,al
    adc ah,0
    cmp ah,255
    jne .b
    xor ah,ah
.b:
    loop .lp
.done:
    pop si
    pop ds
    pop bp
    ret
