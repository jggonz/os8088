; =============================================================================
; os8088 - apps/flipper/ffunz.inc - a table's chunks and the game's parts unpacked
; (FLIPPER-SPEC 117; tools/ffpack.py is the packer, the format's own words and the
; reference unpacker)
;
; %included by flipper.asm. Labels are fpk_*.
;
; A bit stream, a byte's lowest first. SI is the byte the next bit is in and CL which
; bit, so sixteen bits from [SI] shifted right by CL begin with it, and at least nine
; of them count: a code is eight at most, and is read by one look in a table of 256. Nothing is
; kept of the stream in a register, and nothing is refilled.
;
;   DS:SI, CL   the stream (CH = 0)     BP  its segment
;   ES:DI       where it goes
;   CS:         the tables: our own segment, read through CS and written through DS
;
; WHAT AN 8088 PAYS FOR HERE IS THE BYTES OF ITS INSTRUCTIONS, four clocks each, so the loops are
; written for few of them: a table begins where one byte in BH says all of its address; its entry has
; 8 LESS a code's bits, so that one SUB says whether the byte is done with and leaves CL right
; when it is; and 64 less than that is a length and not a literal, which the same SUB says too. A
; literal is some 120 clocks, a copy 440 and 17 a byte (tools/ffpack.py CLOCKS, which weighs by them).
;
; Every write is held to the size the caller gives: a stream off a bad disk writes no byte
; past it. What it reads may be anybody's.
; =============================================================================

; its room, FPK_ROOM bytes, the FIRST of flipper.asm's bss (nasm takes a shift of a label's own
; place, not of an EQU's that is made of one further on): two tables that BH alone points at, so they
; begin on 512 bytes and on 256; B's words; the offsets' list, less 512; the next code of each
; length, B's eight and A's
FPK_ROOM    equ 511 + 512 + 256 + 512 + 2 + 16
%define fpk_a   ((os88_image_end - $$ + OP_BSS + 511) >> 9 << 9)
%define fpk_bl  (fpk_a + 512)
%define fpk_bv  (fpk_a + 768)
%define fpk_own (fpk_a + 1280)
%define fpk_cur (fpk_a + 1282)
FPK_TOP     equ 126             ; the longest copy whose length can have a code
FPK_TAIL    equ 9               ; the least tail: a symbol's 56 bits begun in a byte's last one, and the
                                ; second byte of a word

; fpk_unpack - BP:SI = a stream of CX bytes, ES:DI = where it goes, DX = its bytes there; DS
; = ours. CF = 1: it is not one. Whatever it is, nothing past DX bytes is written and nothing past
; CX read. Clobbers all but DS, ES
fpk_unpack:
    push ds
    push es
    push di
    push ds
    pop es                      ; (ES = ours while the tables are made)
    mov ds, bp
    push bp
    cld
    cmp cx, 2 + 16 + FPK_TAIL
    jb .not
    add cx, si
    jc .not
    lodsw                       ; AL = the tail, bytes as they are; AH = the offsets that have a code
    mov bl, ah
    xor ah, ah
    cmp al, FPK_TAIL
    jb .not
    sub cx, ax                  ; CX = where in the stream the tail begins
    jb .not
    mov [es:..@fpk_e1 + 2], cx  ; (WRITES CODE, through a data selector, before it runs)
    mov [es:..@fpk_e2 + 2], cx
    mov [es:..@fpk_e3 + 1], cx
    mov [es:..@fpk_t + 1], ax
    add dx, di                  ; DX = where it ends, and then where the tail goes
    jc .not
    sub dx, ax
    jc .not
    mov [es:..@fpk_u1 + 2], dx
    mov [es:..@fpk_u2 + 2], dx
    sub dx, 3 + FPK_TOP         ; (from there on a symbol at a time: four literals and a copy of
    jnc .lim                    ; the longest that has a code may end past it)
    xor dx, dx
.lim:
    mov [es:..@fpk_u5 + 1], dx
    xor dx, dx
    mov [es:..@fpk_u3 + 2], dx  ; (.near comes first, and sets them)
    mov [es:..@fpk_u4 + 2], dx
    mov al, bl
    shl ax, 1
    mov bx, si                  ; the offsets, where they lie
    sub bx, 512                 ; (symbol 256 is the first)
    mov [es:fpk_own], bx
    add si, ax
    jc .not
    mov di, si
    add di, 16
    jc .not
    cmp di, cx
    ja .not
    shr ax, 1
    xchg ax, dx
    inc dh                      ; DX = table B's symbols
    mov di, fpk_cur             ; each table's first codes
    mov cx, 8
    rep movsw
    mov bp, fpk_cur
    call fpk_table
    jc .not
    mov dx, 512
    mov bp, fpk_cur + 8
    call fpk_table
    jnc .made
.not:
    stc
.made:
    pop bp
    pop di
    pop es
    jc .out
    jmp .top
.bad:
    stc
.out:
    pop ds
    ret

; .near - how far may the loops run now? NO SYMBOL IS BEGUN PAST THE TAIL'S FIRST BYTE, so none reads past the
; stream, whose tail is as long as a symbol can be. A symbol is seven bytes at most and those of over
; two make two bytes or more: so a quarter of what is left to read is as many as can be made with no
; look at SI. Some sixty looks a chunk, and none in the loops; then a symbol at a time
.near:
    pop ds                      ; (ours)
    push ds
..@fpk_u5:
    mov dx, strict word 0
..@fpk_e3:
    mov ax, strict word 0
    sub ax, si
    jb .bad
    sub ax, 16
    jbe .slow
    shr ax, 1
    shr ax, 1
    cmp ax, 8
    jb .slow
    add ax, di
    jc .full
    cmp ax, dx
    jb .far
.full:
    mov ax, dx
.far:
    cmp ax, di
    jbe .slow
    mov [..@fpk_u3 + 2], ax
    mov [..@fpk_u4 + 2], ax
    mov ds, bp
    jmp .top
.slow:                          ; (and every copy held to the end, too)
    xor ax, ax
    mov [..@fpk_u3 + 2], ax
    mov [..@fpk_u4 + 2], ax
    mov ds, bp
    call fpk_hold
..@fpk_u2:
    cmp di, strict word 0
    jae .there
    jmp ..@fpk_last
.there:
    ja .bad
    or cl, cl
    jz .tail
    inc si
.tail:
..@fpk_e1:
    cmp si, strict word 0
    jne .bad
..@fpk_t:
    mov cx, strict word 0
    rep movsb                   ; (CF = 0)
    jmp .out

%macro FPK_BYTE 0               ; AL = the next eight bits
    mov ax, [si]
    shr ax, cl
    inc si
%endmacro

%macro FPK_LOOK 0               ; A's next symbol: AL. CF = 0: a literal, and the byte is done with
    mov bx, [si]
    shr bx, cl
    mov bh, fpk_a >> 9
    shl bx, 1
    mov ax, [cs:bx]             ; (AH = 8 less its bits; or 64 less, and AL a length + 1)
    sub cl, ah
%endmacro

.lit:                           ; a literal that ends inside a byte
    add cl, 8
    stosb
.top:
..@fpk_u3:
    cmp di, strict word 0
    jae .near
    FPK_LOOK
    jc .same
    inc si
    stosb
.two:
    FPK_LOOK
    jc .same
    inc si
    stosb
    FPK_LOOK
    jc .same
    inc si
    stosb
..@fpk_last:
    FPK_LOOK
    jc .same
    inc si
    stosb
    jmp short .top
.mn:
    add cl, 8
    jmp short .m1
.odd0:
    jmp .odd
.on:
    jns .high
    add cl, 8
    jmp short .o1
.same:
    js .lit
    sub cl, 64                  ; A LENGTH
    jc .mn
    inc si
.m1:
    cbw
    dec ax                      ; AX = the length
    jle .odd0                   ; (0, which no packer writes, is LONG too: a copy of nothing has no end)
.offset:
    mov bx, [si]
    shr bx, cl
    mov bh, fpk_bl >> 8
    sub cl, [cs:bx]
    jc .on
    inc si
.o1:
    shl bx, 1
    mov bx, [cs:bx + fpk_bv - 2 * fpk_bl]    ; BX = less the offset
.copy:
..@fpk_c:                       ; (four bytes that .hold's jump takes the place of)
    add bx, di
    xchg si, bx                 ; (BX keeps SI, AX CL)
    jnc .bad3                   ; (from before the first byte)
    mov dx, es
    mov ds, dx
    xchg ax, cx
    rep movsb
..@fpk_c5:
    xchg ax, cx
    mov ds, bp
    mov si, bx
..@fpk_u4:
    cmp di, strict word 0
    jae .near2
    FPK_LOOK
    jc .same
    inc si
    stosb
    jmp .two
.bad3:
    jmp .bad
.near2:
    jmp .near
.high:                          ; an offset without a code: its high byte's, and the low one
    sub cl, 64
    jc .hn
    inc si
    jmp short .h1
.hn:
    add cl, 8
.h1:
    push ax
    shl bx, 1
    mov bh, [cs:bx + fpk_bv - 2 * fpk_bl]
    cmp bh, 0FFh
    jne .low
    FPK_BYTE
    mov bh, al
.low:
    FPK_BYTE
    mov bl, al
    neg bx
    pop ax
    jmp short .copy
..@fpk_chk:                     ; A LONG ONE, and any near the end: held to it, and by words
    add bx, di
    xchg si, bx
    jnc .bad3
    pop ds                      ; (ours)
    push ds
    mov dx, [..@fpk_chk]        ; (the way here shut again: the two are the same words)
    mov [..@fpk_c], dx
    mov dx, [..@fpk_chk + 2]
    mov [..@fpk_c + 2], dx
    mov dx, di
    add dx, ax
    jc .bad2
..@fpk_u1:
    cmp dx, strict word 0
    ja .bad2
    xchg ax, cx
    mov dx, di
    sub dx, si
    dec dx
    jz .run
    mov dx, es
    mov ds, dx
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    jmp ..@fpk_c5
.run:                           ; ...one byte's run
    push ax
    mov al, [es:si]
    mov ah, al
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb
    pop ax
    jmp ..@fpk_c5
.bad2:
    jmp .bad
.odd:                           ; AX = -1 or FF7F
    or al, al
    jns .long
    FPK_BYTE                    ; a literal without a code
    stosb
    jmp .top
.long:                          ; a length without one
    FPK_BYTE
    xor ah, ah
    or al, al
    jnz .l1
    FPK_BYTE
    mov dl, al
    FPK_BYTE
    mov ah, al
    mov al, dl
.l1:
    cmp ax, 2                   ; (.near reckons with two)
    jb .bad3
    cmp ax, FPK_TOP
    jbe .l2
    call fpk_hold
.l2:
    jmp .offset

; fpk_hold - the next copy goes by ..@fpk_chk. Called with our DS below the return address;
; clobbers BX
fpk_hold:
    mov bx, sp
    mov ds, [ss:bx + 2]
    mov byte [..@fpk_c], 0E9h
    mov word [..@fpk_c + 1], ..@fpk_chk - ..@fpk_c - 3
    mov ds, bp
    ret

; fpk_table - a table made of its codes' lengths: BP = fpk_cur, B's, DX symbols, bytes at fpk_bl and
; words at fpk_bv; or fpk_cur + 8, A's, 512, words at fpk_a. [BP + a length - 1] = the next code of that
; length, its bits the other way round as they are read. DS:SI, CL (0) = the stream, ES = ours.
; Clobbers AX, BX, CX, DX, DI
fpk_table:
    mov [es:..@fpk_n + 2], dx
    xor bx, bx                  ; BX = the symbol
    jmp short .sym
.high:                          ; four bits: a byte's upper ones
    inc si
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    jz .next
    cmp al, 8
    jbe .code
.none:                          ; 9 to 14: 2 to 7 without a code; 15: a byte, and 8 more
    sub al, 7
    xor ah, ah
    add bx, ax
    cmp al, 8
    jne .n
    FPK_BYTE
    xor ah, ah
    add bx, ax
    jmp short .n
.next:
    inc bx
.n:
..@fpk_n:
    cmp bx, strict word 0
    jae .r
.sym:
..@fpk_e2:
    cmp si, strict word 0
    ja .over
    mov al, [si]
    xor cl, 4
    jz .high
    and al, 15
    jz .next
    cmp al, 8
    ja .none
.code:
    cbw
    mov di, ax                  ; DI = its length
    push cx
    mov al, [es:bp + di - 1]
    mov ah, [cs:di + fpk_bit - 1]
    mov cl, ah                  ; CX = its code, and no more bits than it has; the next one: one
    shl cl, 1                   ; more, from the other end
    dec cl
    and cl, al
    xor ch, ch
    mov dl, ah
    xor dh, dh                  ; DX = 1 << its length - 1
.more:
    xor al, ah
    test al, ah
    jnz .kept
    shr ah, 1
    jnz .more
.kept:
    mov [es:bp + di - 1], al
    mov ax, 8
    sub ax, di                  ; AL = 8 less its length
    xchg cx, di
    xchg ax, cx                 ; CX = that, AX its length, DI its code
    mov ax, 1
    shl ax, cl
    xchg ax, cx                 ; AX = that, CX = how many places it has
    cmp bp, fpk_cur
    je .b
    xchg al, ah
    mov al, bl
    or bh, bh
    jz .fa
    sub ah, 64
.fa:
    shl di, 1
    add di, fpk_a
    shl dx, 1
    shl dx, 1
    dec dx
    dec dx                      ; DX = from behind one of its places to the next
.a:
    stosw
    add di, dx
    loop .a
    pop cx
    jmp .next
.b:
    or bh, bh
    jnz .own
    sub al, 64                  ; a high byte
.own:
    push di
    push cx
    add di, fpk_bl
    shl dx, 1
    dec dx
.b1:
    stosb
    add di, dx
    loop .b1
    pop cx
    pop di
    shl dx, 1                   ; (twice the step less two)
    mov ax, bx
    or bh, bh
    jz .fb
    push bx
    shl bx, 1
    add bx, [es:fpk_own]
    mov ax, [bx]
    pop bx
.fb:
    shl di, 1
    add di, fpk_bv
.b2:
    stosw
    add di, dx
    loop .b2
    pop cx
    jmp .next
.r:
    clc
    ret
.over:                          ; (the stream ended in its table)
    stc
    ret
fpk_bit: db 1, 2, 4, 8, 16, 32, 64, 128
