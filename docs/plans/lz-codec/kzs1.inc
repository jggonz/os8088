; kzs1_expand - LZSA PROOF: boot2's kz_expand for LZSA1, UNBOUNDED as that one
; is (18.93.1's canary has checked the transfer). Classic ending: the block
; ends in a literal run (DI reaches DX after literals).
; in: DS:SI stream, ES:DI out, DX = stop. clobbers AX BX CX DI BP
kzs1_expand:
.seq:
    lodsb
    mov bl, al
    mov cl, 4
    shr al, cl
    and al, 7
    cbw
    xchg ax, cx
    cmp cl, 7
    jne .lits
    lodsb
    cmp al, 249
    jb .l1
    lodsw                       ; 250 (249 never written for a <=61,440 block
    xchg ax, cx                 ; ... no: 249 = 256+byte, handled below)
    jmp short .lits
.l1:
    add cx, ax
.lits:
    rep movsb
    cmp di, dx
    jae .done
    mov ah, 0xFF
    lodsb
    test bl, bl
    jns .o8
    mov ah, [si]
    inc si
.o8:
    xchg ax, bp
    mov al, bl
    and ax, 0x0F
    xchg ax, cx
    cmp cl, 15
    jne .m
    lodsb
    cmp al, 238
    jae .mw
    add cx, ax
    jmp short .m
.mw:
    lodsw
    xchg ax, cx
.m:
    add cx, 3
    push ds
    push si
    lea si, [bp+di]
    push es
    pop ds
    rep movsb
    pop si
    pop ds
    jmp short .seq
.done:
    ret
