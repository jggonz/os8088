; MAXAL.EXE - is an .EXE's block what its header asks for, so the rest is
; FREE for AH=48h?  OURS, MIT with the rest of the tree.  docs/DOS-DEBUGGING.md
; is the manual, SPEC.md 96.8.4 the finding.
;
; IBM DOS 3.30's SORT.EXE declares MINALLOC = MAXALLOC = 1 and asks AH=48h
; for 64KB at once.  os8088's DOS gave every .EXE the whole arena, so 48h had
; nothing to give and SORT said "Insufficient memory" with 467KB in the
; window.  This probe is that header, built by hand: MINALLOC = MAXALLOC =
; 40h (its stack), no relocations.
;
;   nasm -f bin -o MAXAL.EXE tests/dostrap/maxal.asm
;
; It runs UNDER A REAL DOS UNCHANGED.  IBM DOS 3.30 prints:
;
;   AL=hhhh OK      AH=48h for 1000h paragraphs (64KB) succeeded
;   TP=hhhh OK      PSP:0002 - the PSP, in paragraphs: under 1000h, so the
;                   block was cut to the header's size, not the arena
;   MAXAL READY
;
; `BAD` in place of `OK` is the finding.  It waits for a key before exiting.

    cpu 8086

MAXA    equ 0x40                    ; paragraphs past the image: the stack

section hdr start=0
    db 'MZ'
    dw FILESIZE % 512               ; bytes in the last page
    dw (FILESIZE + 511) / 512       ; pages
    dw 0                            ; relocations
    dw 2                            ; header paragraphs
    dw MAXA                         ; MINALLOC
    dw MAXA                         ; MAXALLOC
    dw 0                            ; SS, relative to the image
    dw IMGPARA * 16 + MAXA * 16 - 2 ; SP: the top of the MAXALLOC
    dw 0                            ; checksum
    dw start                        ; IP
    dw 0                            ; CS, relative
    dw 0x1C                         ; the relocation table's offset
    dw 0                            ; overlay
    times 32 - ($ - $$) db 0

section code follows=hdr vstart=0
start:
    mov [cs:psp], ds                ; DS = ES = the PSP on entry
    push cs
    pop ds

    mov bx, 0x1000                  ; 64KB, as SORT asks
    mov ah, 0x48
    int 0x21
    mov si, s_al
    call row

    mov es, [psp]
    mov ax, [es:2]                  ; the paragraph past our block
    sub ax, [psp]
    cmp ax, 0x1000                  ; a block cut to the header is a few
    cmc                             ; hundred paragraphs; the whole arena
    mov si, s_tp                    ; is tens of thousands. CF=0 is OK
    call row

    mov si, s_ready
    call puts
    xor ax, ax
    int 0x16
    mov ax, 0x4C00
    int 0x21

; row - SI = the label; prints "AX OK/BAD" from AX and CF (CF=0 is OK)
row:
    pushf
    push ax
    call puts
    pop ax
    call hex4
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

puts:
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

psp:     dw 0
s_al:    db 'AL=', 0
s_tp:    db 'TP=', 0
s_ok:    db ' OK', 13, 10, 0
s_bad:   db ' BAD', 13, 10, 0
s_ready: db 'MAXAL READY', 13, 10, 0
    align 16
codeend:

IMGPARA  equ (codeend - start) / 16
FILESIZE equ 32 + (codeend - start)
