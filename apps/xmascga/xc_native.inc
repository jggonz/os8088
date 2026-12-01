; xc_native.inc - XMASCGA's small bridges (XMASTREE-SPEC 14). Near cdecl;
; BP, DS and ES preserved. Colour-CGA lane.
section .text

; void xc_palette(void): palette 0 at high intensity on black (14.1) -
; light green, light red, yellow. Through the BIOS's palette call (int 10h
; AH=0Bh, not a mode set: SPEC.md 53.7), so the EGA and VGA BIOSes program
; their attribute controllers the way a real CGA's port 3D9h is written:
; BH=1 BL=0 palette 0, then BH=0 BL=10h black ground + the intensity bit.
_xc_palette:
    push bp
    push si
    push di
    mov ax,0B00h
    mov bx,0100h
    int 10h
    mov ax,0B00h
    mov bx,0010h
    int 10h
    pop di
    pop si
    pop bp
    ret

; int xc_muldiv(int a, int b, int c): a * b / c through 32 bits (unsigned;
; c > 0). The mouse arrives in desktop pixels.
_xc_muldiv:
    push bp
    mov bp,sp
    mov ax,[bp+4]
    mul word [bp+6]
    mov cx,[bp+8]
    jcxz .z
    cmp dx,cx
    jae .z                              ; would overflow: saturate
    div cx
    pop bp
    ret
.z: mov ax,0FFFFh
    pop bp
    ret

; int xc_shift(void): the BIOS keyboard flags at 0040:0017 (bit 0 right
; Shift, 1 left Shift, 2 Ctrl, 3 Alt).
_xc_shift:
    push es
    mov ax,40h
    mov es,ax
    xor ah,ah
    mov al,[es:17h]
    pop es
    ret
