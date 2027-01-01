; Star Hop (§155.3). One transfer on the package's own volume (§19.9).
section .text
%include "os88data.inc"
sh_filename: db 'STARHOP.SAV',0
sh_written: db 0

; cdecl int sh_transfer(int save, unsigned char *sector). Zero on success.
_sh_transfer:
    mov bx,sp
    mov ax,[ss:bx+2]
    mov bx,[ss:bx+4]
    push ds
    pop es
    mov si,sh_filename
    mov cx,512
    or ax,ax
    jz .read
    mov di,sh_written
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
