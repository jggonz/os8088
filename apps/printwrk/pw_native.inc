; PrintWorks XT native bridges (cdecl, near; BP, DS, ES, DF preserved).
; Provides 32-bit checked muldiv, CRC-16, ES-safe memmove, standard alert
; bridge, system clock read, os88img.inc PCX/BMP/PIX wrapper, and far copies.
section .text

; int pw_muldiv(int a, int b, int c)
; Signed (a * b) / c using 32-bit intermediate, saturating to [-32767, 32767].
_pw_muldiv:
    push bp
    mov bp,sp
    mov cx,[bp+8]
    test cx,cx
    jz .zero
    mov ax,[bp+4]
    imul word [bp+6]                ; DX:AX = signed a * b
    ; Check overflow before idiv: |DX:AX| / |CX| must fit in signed 16-bit
    push bx
    push si
    xor si,si                       ; SI = sign flag
    test dx,dx
    jns .num_pos
    inc si
    not ax
    not dx
    add ax,1
    adc dx,0
.num_pos:
    mov bx,cx
    test bx,bx
    jns .den_pos
    xor si,1
    neg bx
.den_pos:
    ; Round to nearest: add bx/2
    mov cx,bx
    shr cx,1
    add ax,cx
    adc dx,0
    ; If DX >= BX, division overflows 16-bit unsigned; also clamp to 32767
    cmp dx,bx
    jae .sat
    div bx                          ; AX = unsigned quotient
    cmp ax,32767
    jbe .apply_sign
.sat:
    mov ax,32767
.apply_sign:
    test si,1
    jz .done
    neg ax
.done:
    pop si
    pop bx
    pop bp
    ret
.zero:
    xor ax,ax
    pop bp
    ret

; unsigned pw_crc16(const void *buf, unsigned len)
; CRC-16/CCITT (poly 0x1021, init 0xFFFF) over DS:buf.
_pw_crc16:
    push bp
    mov bp,sp
    push si
    mov si,[bp+4]
    mov cx,[bp+6]
    mov ax,0FFFFh
    jcxz .done
.byte:
    xor ah,[si]
    inc si
    push cx
    mov cx,8
.bit:
    shl ax,1
    jnc .nox
    xor ax,1021h
.nox:
    loop .bit
    pop cx
    loop .byte
.done:
    pop si
    pop bp
    ret

; unsigned pw_crc16_seg(unsigned seg, unsigned off, unsigned len, unsigned init)
_pw_crc16_seg:
    push bp
    mov bp,sp
    push es
    push si
    mov es,[bp+4]
    mov si,[bp+6]
    mov cx,[bp+8]
    mov ax,[bp+10]
    jcxz .done
.byte:
    xor ah,[es:si]
    inc si
    push cx
    mov cx,8
.bit:
    shl ax,1
    jnc .nox
    xor ax,1021h
.nox:
    loop .bit
    pop cx
    loop .byte
.done:
    pop si
    pop es
    pop bp
    ret

; void pw_memmove(void *dst, const void *src, unsigned n)
; ES-safe overlapping move within DS (modeled on apps/cword/cwmove.inc).
_pw_memmove:
    push bp
    mov bp,sp
    push es
    push si
    push di
    mov cx,[bp+8]
    jcxz .done
    mov di,[bp+4]
    mov si,[bp+6]
    mov ax,ds
    mov es,ax
    cmp di,si
    je .done
    jb .fwd
    ; Backward copy for dst > src
    add si,cx
    dec si
    add di,cx
    dec di
    std
    rep movsb
    cld
    jmp short .done
.fwd:
    cld
    rep movsb
.done:
    pop di
    pop si
    pop es
    pop bp
    ret

; void pw_far_zero(unsigned seg, unsigned off, unsigned n)
_pw_far_zero:
    push bp
    mov bp,sp
    push es
    push di
    mov cx,[bp+8]
    jcxz .done
    mov es,[bp+4]
    mov di,[bp+6]
    xor ax,ax
    cld
    shr cx,1
    rep stosw
    jnc .done
    stosb
.done:
    pop di
    pop es
    pop bp
    ret

; void pw_far_copy(unsigned dseg, unsigned doff, unsigned sseg, unsigned soff, unsigned n)
_pw_far_copy:
    push bp
    mov bp,sp
    push ds
    push es
    push si
    push di
    mov cx,[bp+12]
    jcxz .done
    mov es,[bp+4]
    mov di,[bp+6]
    mov si,[bp+10]
    mov ds,[bp+8]
    cld
    shr cx,1
    rep movsw
    jnc .done
    movsb
.done:
    pop di
    pop si
    pop es
    pop ds
    pop bp
    ret

; int pw_ask(const char *msg, void *win, int buttons)
; Bridge to os88ui_ask -> calls C pw_alertdone(btn).
_pw_ask:
    push bp
    mov bp,sp
    push es
    mov ax,KERNEL_SEG
    mov es,ax
    mov si,[bp+4]
    mov bx,[bp+6]
    mov ax,[bp+8]
    mov di,pw_ask_done
    call os88ui_ask
    mov ax,0
    jnc .ok
    dec ax
.ok:
    pop es
    pop bp
    ret

pw_ask_done:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cld
    xor ah,ah
    cmp al,OS88UI_ACANCEL
    jne .have
    mov ax,-1
.have:
    push ax
    call _pw_alertdone
    add sp,2
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; void pw_clk_get(int *ymd) - fills ymd[0]=year, ymd[1]=month, ymd[2]=day
_pw_clk_get:
    push bp
    mov bp,sp
    push di
    call OSAPI_CLK_GET              ; CX=year, DH=month, DL=day
    mov di,[bp+4]
    mov [di],cx
    xor ax,ax
    mov al,dh
    mov [di+2],ax
    mov al,dl
    mov [di+4],ax
    pop di
    pop bp
    ret

; int pw_img_decode(unsigned src_seg, unsigned src_len, unsigned dst_seg,
;                   unsigned dst_max, int *info3)
; Wraps apps/os88img.inc's img_load for .PCX, .BMP, and .PIX decoding into
; packed 4bpp at dst_seg:0. Writes info3[0]=w, info3[1]=h, info3[2]=stride.
; Returns 0 on success or IMG_E_* error code (>0).
_pw_img_decode:
    push bp
    mov bp,sp
    push es
    push si
    push di
    mov si,pw_img_blk
    mov ax,[bp+4]
    mov [si+IMG_SRCSEG],ax
    mov ax,[bp+6]
    mov [si+IMG_SRCLEN],ax
    mov ax,[bp+8]
    mov [si+IMG_DSTSEG],ax
    mov ax,[bp+10]
    mov [si+IMG_DSTMAX],ax
    mov word [si+IMG_ROWBUF],pw_img_row
    mov word [si+IMG_PICNO],0
    call img_load
    mov di,[bp+12]
    test di,di
    jz .noinfo
    mov ax,[si+IMG_W]
    mov [di],ax
    mov ax,[si+IMG_H]
    mov [di+2],ax
    mov ax,[si+IMG_STRIDE]
    mov [di+4],ax
.noinfo:
    mov ax,[si+IMG_ERR]
    pop di
    pop si
    pop es
    pop bp
    ret

section .bss
pw_img_blk: resb OS88IMG_SZ
pw_img_row: resb OS88IMG_ROW
section .text
