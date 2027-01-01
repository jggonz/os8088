; The checkers record lives on the same disk as the package (§19.9).
section .text
%include "os88data.inc"
ck_filename: db 'CHECKERS.SAV',0
ck_written: db 0

; cdecl int ck_transfer(int save, unsigned char *sector). Return 0 on success.
_ck_transfer:
    mov bx,sp
    mov ax,[ss:bx+2]
    mov bx,[ss:bx+4]
    push ds
    pop es
    mov si,ck_filename
    mov cx,512
    or ax,ax
    jz .read
    mov di,ck_written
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
