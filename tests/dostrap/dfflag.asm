; DFFLAG.COM - does INT 21h run FORWARDS when its caller has DF set, and
; hand the caller's DF back?  OURS, MIT with the rest of the tree.
; docs/DOS-DEBUGGING.md is the manual, SPEC.md 96.7.2.3 the finding.
;
; Lotus 1-2-3 Release 2's loader calls AH=4Eh on `123.cnf` with the
; direction flag SET.  A real DOS clears DF at its own entry; this one ran
; its name parser's lodsb/stosb backwards, built a name out of the bytes
; BELOW the program's string, and answered 18 for a file that was there.
;
;   nasm -f bin -o DFFLAG.COM tests/dostrap/dfflag.asm
;
; It runs UNDER A REAL DOS UNCHANGED, and needs no reference file: it looks
; for ITSELF, by a lower-case name, so the answer is known.  With DF set
; before every call:
;
;   FF=0000 OK      AH=4Eh on `dfflag.com` found it
;   OP=0005 OK      AH=3Dh opened it (any handle, CF clear)
;   DF=1 OK         ...and DF was still SET when each call came back
;   DFFLAG READY
;
; `BAD` in place of `OK` is the finding.  It waits for a key before exiting:
; under os8088 the fsx bracket ends with the program.

    org 0x100
    cpu 8086

start:
    mov byte [dfok], 1

    ; --- AH=4Eh, DF set ------------------------------------------------------
    mov ah, 0x1A                    ; our own DTA, so the PSP's tail survives
    mov dx, dta
    int 0x21
    mov dx, name
    xor cx, cx
    mov ah, 0x4E
    std
    int 0x21
    call dfcheck                    ; before anything else can touch DF
    mov si, s_ff
    call row

    ; --- AH=3Dh, DF set ------------------------------------------------------
    mov dx, name
    mov ax, 0x3D00
    std
    int 0x21
    call dfcheck
    mov si, s_op
    call row
    jc .noclose
    mov bx, ax
    mov ah, 0x3E
    int 0x21
.noclose:

    ; --- DF came back as it went in ------------------------------------------
    mov si, s_df
    call puts
    mov al, [dfok]
    add al, '0'
    call putc
    mov si, s_ok
    cmp byte [dfok], 1
    je .dfout
    mov si, s_bad
.dfout:
    call puts

    mov si, s_ready
    call puts
    xor ax, ax
    int 0x16
    mov ax, 0x4C00
    int 0x21

; dfcheck - record whether DF is still set, then clear it; CF and AX kept
dfcheck:
    pushf
    push ax
    pushf
    pop ax
    test ah, 0x04                   ; DF is FLAGS bit 10
    jnz .set
    mov byte [dfok], 0
.set:
    pop ax
    popf
    cld
    ret

; row - SI = the label; prints "AX=hhhh OK/BAD" from AX and CF (CF=0 is OK)
row:
    pushf
    push ax
    call puts
    pop ax
    push ax
    call hex4
    pop ax
    popf
    mov si, s_ok
    jnc .p
    mov si, s_bad
.p:
    jmp puts

hex4:
    mov cx, 4
.h:
    push cx
    mov cl, 4
    rol ax, cl
    pop cx
    push ax
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe .d
    add al, 7
.d:
    call putc
    pop ax
    loop .h
    ret

puts:                               ; SI = NUL-terminated
    lodsb
    or al, al
    jz .e
    call putc
    jmp short puts
.e:
    ret

putc:
    push ax
    push dx
    mov dl, al
    mov ah, 2
    int 0x21
    pop dx
    pop ax
    ret

name:    db 'dfflag.com', 0         ; LOWER case, as 1-2-3's was
s_ff:    db 'FF=', 0
s_op:    db 'OP=', 0
s_df:    db 'DF=', 0
s_ok:    db ' OK', 13, 10, 0
s_bad:   db ' BAD', 13, 10, 0
s_ready: db 'DFFLAG READY', 13, 10, 0
dfok:    db 0
dta:     times 64 db 0
