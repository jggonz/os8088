; DUPFH.COM - do AH=45h and AH=46h give a second handle onto the SAME open
; file - one file pointer, and a close of the copy that reaches the disk?
; OURS, MIT with the rest of the tree.  docs/DOS-DEBUGGING.md is the manual,
; SPEC.md 96.11.13 the finding.
;
; dBase, WordPerfect and most C runtimes' commit() flush a file they are
; still holding by DUPLICATING its handle and closing the copy: the close is
; what writes the directory entry, and the original stays open.  This DOS
; answered both calls with `.bad` - CF set, AX untouched - so the commit
; failed, and a program that checked said so.
;
;   nasm -f bin -o DUPFH.COM tests/dostrap/dupfh.asm
;
; It runs UNDER A REAL DOS UNCHANGED and needs no reference file: every
; answer is known in advance.  On the disk it was started from:
;
;   CR=0005 OK      AH=3Ch made DUPFH.TMP; "ABCD" written through it
;   D1=0006 OK      AH=45h duplicated it; "EF" written through the COPY
;   P1=0006 OK      AH=42h on the ORIGINAL says 6 - the pointer is shared
;   C1=3E05 OK      AH=3Eh closed the copy (AX is not an answer here)
;   SZ=0006 OK      ...and a fresh open of the name sees all six bytes
;   W1=0001 OK      the original still writes ("G")
;   D2=0006 OK      AH=45h of handle 1 (stdout); this line's "D2=" went
;                   through it
;   F1=0006 OK      AH=46h forced an open DUPFH.COM handle onto DUPFH.TMP
;                   (closing it); "H" written through it
;   RD=0009 OK      the ORIGINAL closed first, "I" written through the
;                   copy that outlived it, that closed, and the file read
;                   back: "ABCDEFGHI", nothing else
;   E6=0006 OK      AH=45h of a closed handle refuses with 6
;   DUPFH READY
;
; `BAD` in place of `OK` is the finding.  It waits for a key before exiting:
; under os8088 the fsx bracket ends with the program.

    org 0x100
    cpu 8086

start:
    ; --- create, write ABCD -------------------------------------------------
    mov dx, tmpname
    xor cx, cx
    mov ah, 0x3C
    int 0x21
    jc .crbad
    mov [h], ax
    mov bx, ax
    mov dx, s_abcd
    mov cx, 4
    mov ah, 0x40
    int 0x21
    jc .crbad
    cmp ax, 4
    jne .crbad
    mov ax, [h]
    clc
    jmp short .crrow
.crbad:
    stc
.crrow:
    mov si, s_cr
    call row
    jnc .go
    jmp fin                         ; nothing below means anything
.go:

    ; --- AH=45h, and write through the copy ----------------------------------
    mov bx, [h]
    mov ah, 0x45
    int 0x21
    jc .d1row
    mov [h2], ax
    cmp ax, [h]
    je .d1bad
    push ax
    mov bx, ax
    mov dx, s_ef
    mov cx, 2
    mov ah, 0x40
    int 0x21
    pop ax
    jc .d1bad
    clc
    jmp short .d1row
.d1bad:
    stc
.d1row:
    mov si, s_d1
    call row

    ; --- the ORIGINAL's pointer moved with the copy's write ------------------
    mov bx, [h]
    xor cx, cx
    xor dx, dx
    mov ax, 0x4201
    int 0x21
    mov bx, 6
    call want
    mov si, s_p1
    call row

    ; --- close the copy ------------------------------------------------------
    mov bx, [h2]
    mov ah, 0x3E
    int 0x21
    mov si, s_c1
    call row

    ; --- ...and the name now holds six bytes ---------------------------------
    mov dx, tmpname
    mov ax, 0x3D00
    int 0x21
    jc .szrow
    mov bx, ax
    push bx
    xor cx, cx
    xor dx, dx
    mov ax, 0x4202
    int 0x21
    pop bx
    pushf
    push ax
    mov ah, 0x3E
    int 0x21
    pop ax
    popf
    mov bx, 6
    call want
.szrow:
    mov si, s_sz
    call row

    ; --- the original still writes -------------------------------------------
    mov bx, [h]
    mov dx, s_g
    mov cx, 1
    mov ah, 0x40
    int 0x21
    mov bx, 1
    call want
    mov si, s_w1
    call row

    ; --- AH=45h of stdout: the label goes through the copy -------------------
    mov bx, 1
    mov ah, 0x45
    int 0x21
    jc .d2bad
    mov [h2], ax
    mov bx, ax
    mov dx, s_d2
    mov cx, 3
    mov ah, 0x40
    int 0x21
    jc .d2bad
    cmp ax, 3
    jne .d2bad
    mov bx, [h2]
    mov ah, 0x3E
    int 0x21
    jc .d2bad
    mov ax, [h2]
    clc
    jmp short .d2row
.d2bad:
    push ax
    mov si, s_d2z                   ; the label, since the copy did not
    call puts
    pop ax
    stc
.d2row:
    mov si, s_none                  ; (already printed)
    call row

    ; --- AH=46h: an open handle on DUPFH.COM forced onto DUPFH.TMP -----------
    mov dx, myname
    mov ax, 0x3D00
    int 0x21
    jc .f1row
    mov [h3], ax
    mov bx, [h]
    mov cx, ax
    mov ah, 0x46
    int 0x21
    jc .f1row
    mov bx, [h3]
    mov dx, s_hh
    mov cx, 1
    mov ah, 0x40
    int 0x21
    jc .f1row
    cmp ax, 1
    jne .f1bad
    mov ax, [h3]
    clc
    jmp short .f1row
.f1bad:
    stc
.f1row:
    mov si, s_f1
    call row

    ; --- close the ORIGINAL first, then the copy that outlived it, then -----
    ; --- reopen and read back: the copy must still have held the file ------
    mov bx, [h]
    mov ah, 0x3E
    int 0x21
    mov bx, [h3]
    mov dx, s_ii
    mov cx, 1
    mov ah, 0x40
    int 0x21
    mov bx, [h3]
    mov ah, 0x3E
    int 0x21
    mov dx, tmpname
    mov ax, 0x3D00
    int 0x21
    jc .rdrow
    mov bx, ax
    push bx
    mov dx, buf
    mov cx, 16
    mov ah, 0x3F
    int 0x21
    pop bx
    pushf
    push ax
    mov ah, 0x3E
    int 0x21
    pop ax
    popf
    jc .rdrow
    cmp ax, 9
    jne .rdbad
    mov si, buf
    mov di, s_want
    mov cx, 9
    repe cmpsb
    jne .rdbad
    clc
    jmp short .rdrow
.rdbad:
    stc
.rdrow:
    mov si, s_rd
    call row
    mov dx, tmpname
    mov ah, 0x41
    int 0x21

    ; --- AH=45h of a CLOSED handle refuses with 6 ----------------------------
    mov bx, [h]
    mov ah, 0x45
    int 0x21
    cmc                             ; the refusal is the right answer here
    jc .e6row
    cmp ax, 6
    je .e6row
    stc
.e6row:
    mov si, s_e6
    call row

fin:
    mov si, s_ready
    call puts
    xor ax, ax
    int 0x16
    mov ax, 0x4C00
    int 0x21

; want - CF=0 and AX=BX stays CF=0; anything else becomes CF=1. AX kept
want:
    jc .no
    cmp ax, bx
    je .yes
.no:
    stc
    ret
.yes:
    clc
    ret

; row - SI = the label; prints "hhhh OK/BAD" from AX and CF (CF=0 is OK)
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

tmpname: db 'DUPFH.TMP', 0
myname:  db 'DUPFH.COM', 0
s_abcd:  db 'ABCD'
s_ef:    db 'EF'
s_g:     db 'G'
s_hh:    db 'H'
s_ii:    db 'I'
s_want:  db 'ABCDEFGHI'
s_cr:    db 'CR=', 0
s_d1:    db 'D1=', 0
s_p1:    db 'P1=', 0
s_c1:    db 'C1=', 0
s_sz:    db 'SZ=', 0
s_w1:    db 'W1=', 0
s_d2:    db 'D2='                   ; written through the COPY of stdout
s_d2z:   db 'D2=', 0                ; ...or by puts, when there is none
s_none:  db 0
s_f1:    db 'F1=', 0
s_rd:    db 'RD=', 0
s_e6:    db 'E6=', 0
s_ok:    db ' OK', 13, 10, 0
s_bad:   db ' BAD', 13, 10, 0
s_ready: db 'DUPFH READY', 13, 10, 0
h:       dw 0
h2:      dw 0
h3:      dw 0
buf:     times 16 db 0
