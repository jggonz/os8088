; LINEIN.COM - INT 21h AH=0Ah reads a line, and an extended key is TWO
; characters.  OURS, MIT with the rest of the tree.  docs/DOS-DEBUGGING.md is
; the manual, SPEC.md 96.7.4 the finding.
;
; Infocom's Zork I reads every command with AH=0Ah.  os8088's DOS had that
; slot as `.bad`, so the count byte stayed 0 and Zork answered "I beg your
; pardon?" to an empty line, forever.  And an arrow key read with AH=08h
; answered 0 and then waited for a NEW key, because the scan was dropped.
;
;   nasm -f bin -o LINEIN.COM tests/dostrap/linein.asm
;
; It runs UNDER A REAL DOS UNCHANGED.  Typed: `a b z BS c Enter`, then Up,
; then `x`.  IBM DOS 3.30 prints:
;
;   LINE?abc
;   LN=03 abc OK            AH=0Ah: three characters, BS honoured, CR stored
;   KEY?
;   EX=00FF48 OK            AH=08h 0, AH=0Bh FF (the scan waits), AH=08h 48h
;   NX=78 OK                ...and the next key is the next key
;   STDIN?hello
;   S1=0003 hel OK          AH=3Fh on handle 0, CX=3: a LINE was read, 3 given
;   S2=0004 lo.. OK         ...CX=10: the rest, CR LF, and no new line asked
;   LINEIN READY
;
; Then `hello Enter` - stdin is CON in cooked mode (SPEC.md 96.7.4.1).
;
; `BAD` in place of `OK` is the finding.  It waits for a key before exiting:
; under os8088 the fsx bracket ends with the program.

    org 0x100
    cpu 8086

start:
    mov si, s_line
    call puts
    mov byte [buf+1], 0x55          ; a count DOS must overwrite
    mov dx, buf
    mov ah, 0x0A
    int 0x21
    mov si, s_crlf                  ; DOS echoes the CR and no LF
    call puts
    mov si, s_ln
    call puts
    mov al, [buf+1]
    call hex2
    mov al, ' '
    call putc
    mov cl, [buf+1]
    xor ch, ch
    cmp cx, 8
    jbe .lenok
    mov cx, 8
.lenok:
    mov si, buf+2
    jcxz .shown
.show:
    lodsb
    call putc
    loop .show
.shown:
    mov si, s_ok
    cmp word [buf+1], 0x6103        ; count 3, then 'a'
    jne .lnbad
    cmp word [buf+3], 0x6362        ; 'b' 'c'
    jne .lnbad
    cmp byte [buf+5], 13            ; ...and the CR stored after them
    je .lnout
.lnbad:
    mov si, s_bad
.lnout:
    call puts

    mov si, s_key
    call puts
    mov ah, 0x08
    int 0x21
    mov [ex], al
    mov ah, 0x0B
    int 0x21
    mov [ex+1], al
    mov ah, 0x08
    int 0x21
    mov [ex+2], al
    mov si, s_ex
    call puts
    mov al, [ex]
    call hex2
    mov al, [ex+1]
    call hex2
    mov al, [ex+2]
    call hex2
    mov si, s_ok
    cmp word [ex], 0xFF00
    jne .exbad
    cmp byte [ex+2], 0x48
    je .exout
.exbad:
    mov si, s_bad
.exout:
    call puts

    mov ah, 0x08
    int 0x21
    push ax
    mov si, s_nx
    call puts
    pop ax
    push ax
    call hex2
    pop ax
    mov si, s_ok
    cmp al, 'x'
    je .nxout
    mov si, s_bad
.nxout:
    call puts

    ; --- stdin, cooked: one line, handed out CX bytes at a time -----------
    mov si, s_stdin
    call puts
    mov si, s_s1
    mov cx, 3
    call rdin
    mov si, s_ok
    cmp ax, 3
    jne .s1bad
    cmp word [ibuf], 'he'
    jne .s1bad
    cmp byte [ibuf+2], 'l'
    je .s1out
.s1bad:
    mov si, s_bad
.s1out:
    call puts
    mov si, s_s2
    mov cx, 10
    call rdin
    mov si, s_ok
    cmp ax, 4
    jne .s2bad
    cmp word [ibuf], 'lo'
    jne .s2bad
    cmp word [ibuf+2], 0x0A0D
    je .s2out
.s2bad:
    mov si, s_bad
.s2out:
    call puts

    mov si, s_ready
    call puts
    xor ax, ax
    int 0x16
    mov ax, 0x4C00
    int 0x21

; rdin - SI = the label; AH=3Fh on handle 0 for CX bytes into ibuf, then
; prints "label=AX " and the bytes, a control character as `.`; AX kept
rdin:
    push si
    mov di, ibuf
    mov word [di], 0
    mov word [di+2], 0
    mov dx, di
    xor bx, bx
    mov ah, 0x3F
    int 0x21
    jnc .ok
    xor ax, ax
.ok:
    pop si
    push ax
    call puts
    pop ax
    push ax
    xchg al, ah
    call hex2
    pop ax
    push ax
    call hex2
    mov al, ' '
    call putc
    pop ax
    push ax
    mov cx, ax
    cmp cx, 8
    jbe .n
    mov cx, 8
.n:
    mov si, ibuf
    jcxz .done
.c:
    lodsb
    cmp al, ' '
    jae .p
    mov al, '.'
.p:
    call putc
    loop .c
.done:
    pop ax
    ret

hex2:
    push ax
    mov cl, 4
    shr al, cl
    call .d
    pop ax
    and al, 15
.d:
    add al, '0'
    cmp al, '9'
    jbe .p
    add al, 7
.p:
    jmp putc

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

s_line:  db 'LINE?', 0
s_crlf:  db 13, 10, 0
s_ln:    db 'LN=', 0
s_key:   db 'KEY?', 13, 10, 0
s_ex:    db 'EX=', 0
s_nx:    db 'NX=', 0
s_ok:    db ' OK', 13, 10, 0
s_bad:   db ' BAD', 13, 10, 0
s_stdin: db 'STDIN?', 0
s_s1:    db 13, 10, 'S1=', 0
s_s2:    db 'S2=', 0
s_ready: db 'LINEIN READY', 13, 10, 0
ibuf:    times 12 db 0
ex:      db 0, 0, 0
buf:     db 10, 0
         times 10 db 0
