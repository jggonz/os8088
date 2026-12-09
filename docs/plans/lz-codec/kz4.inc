kz_expand:
.seq:
    lodsb                       ; the token: literal length in the high nibble,
    mov bl, al                  ; match length - 4 in the low one
    mov cl, 4
    shr al, cl
    cbw                         ; AL <= 15, so AH = 0 in one byte
    mov cx, ax
    cmp al, 15
    jne .lits
.lx:
    lodsb                       ; ...and its extension bytes, 255 at a time:
    add cx, ax                  ; AH is still the cbw's 0 (lodsb writes AL
                                ; alone), so no `xor ah, ah` (pass 18, -2)
    cmp al, 255
    je .lx
.lits:
    rep movsb                   ; CX = 0 is legal and moves nothing
    cmp di, dx
    jae .done                   ; a well-formed block ENDS on a literal run
    lodsw                       ; the match offset
    mov bp, ax                  ; ...banked while its length is read, which
    mov al, bl                  ; comes out of the SOURCE and so has to happen
    and al, 0x0F                ; before DS stops being the source
    cbw                         ; AL <= 15: AH = 0
    mov cx, ax
    cmp al, 15
    jne .mat
.mx:
    lodsb                       ; AH = 0 from the cbw above, as at .lx
    add cx, ax
    cmp al, 255
    je .mx
.mat:
    add cx, 4                   ; the minimum match, which the token omits
    push ds
    push si
    mov si, di
    sub si, bp
    push es
    pop ds                      ; a match reads what we have already written
    rep movsb
    pop si
    pop ds
    jmp short .seq
.done:
    ret
