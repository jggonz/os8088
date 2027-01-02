; One aligned sector on the package volume (§19.9, §155.2–5).
section .text
%include "os88data.inc"
parlor_filename: db SAVE_FILE,0
parlor_written: db 0

; cdecl int SAVE_PROC(int save, unsigned char *sector). Return 0 on success.
SAVE_PROC:
    mov bx,sp
    mov ax,[ss:bx+2]
    mov bx,[ss:bx+4]
    push ds
    pop es
    mov si,parlor_filename
    mov cx,512
    or ax,ax
    jz .read
    mov di,parlor_written
    call od_write
    jc .fail
    ret
.read:
    xor dx,dx
    call od_read
    jc .fail
    or dx,dx
    jnz .fail
    cmp ax,512
    jne .fail
    xor ax,ax
    ret
.fail:
    mov ax,-1
    ret
