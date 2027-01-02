; Reef Line (§155.4). One transfer on the package's own volume (§19.9).
section .text
%include "os88data.inc"
rf_filename: db 'REEFLINE.SAV',0
rf_written: db 0

; cdecl int rf_transfer(int save, unsigned char *sector). Zero on success.
_rf_transfer:
    mov bx,sp
    mov ax,[ss:bx+2]
    mov bx,[ss:bx+4]
    push ds
    pop es
    mov si,rf_filename
    mov cx,512
    or ax,ax
    jz .read
    mov di,rf_written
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
