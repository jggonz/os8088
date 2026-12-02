; xt_cgaswap.inc - the one bridge xt_cgaswap.c needs (XMASTREE-SPEC 14.5).
; SHARED SOURCE: %included by both XMASTREE.O88 and XMASCGA.O88. Colour-CGA
; lane. Near cdecl; BP, DS and ES preserved.
section .text

; int xt_pkg_start(const char *name, const void *doc)
; OSAPI_PKG_START (SPEC.md 21.5) by NAME in the folder we stand in: SI = the
; 8.3 name, DX:CX = 0 (read the file), ES:DI = a document of 16 bytes (13
; name bytes, dw folder, db volume) or ES = 0 for none. UI task, gfx lock NOT
; held. 0 = started, else the loader's LD_* (kernel/loader.inc, SPEC.md
; 21.4-21.5): 2 LD_EBAD (absent, or not a package), 5 LD_ENOMEM, 1 a disk
; error, 4 the package refused itself (its own toast), ... - never 0.
_xt_pkg_start:
    push bp
    mov bp,sp
    push es
    push si
    push di
    mov si,[bp+4]
    mov di,[bp+6]
    xor ax,ax
    test di,di
    jz .none
    mov ax,ds
.none:
    mov es,ax
    xor cx,cx
    xor dx,dx
    call OSAPI_PKG_START
    mov ah,0
    jnc .started
    test al,al
    jnz .out
    mov al,2                            ; a refusal with no code reads as absent
    jmp short .out
.started:
    xor ax,ax
.out:
    pop di
    pop si
    pop es
    pop bp
    ret
