; =============================================================================
; lzsa_arms.inc - LZSA PROOF: two more arms for kernel/lz.inc (KHP_LZ style)
;
; Same contract, same frame, same slow paths as lz_lz4's KHP_LZ arm: BP is
; the source CHECKPOINT between tokens, DX the output BUDGET (lz_arm), CH = 0
; at every token, and every refusal is made by the shared lz_take / lz_copy /
; lz_match / lz_at / lz_tail. Only the SPELLING of a symbol differs.
;
; Offsets are stored NEGATIVE (as published for LZSA1), so that
;     add ax, di      ; AX = DI - offset, CF = 1 exactly when offset <= DI
; is the whole of the source computation AND lz_match's range check: a zero
; offset (AX = 0) or one past what was produced leaves CF = 0 and goes the
; slow way round, where lz_match refuses it or reaches down a segment.
; =============================================================================
%ifndef KHP_LZ
  %error "the LZSA proof arms are written to KHP_LZ's frame"
%endif

; -----------------------------------------------------------------------------
; lz_lzs1 - LZSA1: token O|LLL|MMMM
;   O     0 = one offset byte (FFxx), 1 = two (a negative word)
;   LLL   literals 0..6; 7 = a byte follows: 0..248 -> 7+b, 249 -> 256+byte,
;         250 -> a word
;   MMMM  match length - 3 (0..14); 15 = a byte: 0..237 -> 18+b,
;         238 -> a word, 239 -> 256+byte
;   order: token, extension, literals, offset, match extension
; -----------------------------------------------------------------------------
lz_s1end:
    call lz_fsync
    call lz_at
    jb lz_lzs1.fast
    jne lz_lzs1.bad1
    jmp lz_tail

%ifdef S1_SMALL
; ---- SIZE-TUNED LZSA1 arm: no zero-literal shortcut, the 16-bit offset's
; high byte read in line, one exit for the bad paths
lz_lzs1:
    xor cx, cx
    call lz_arm
.fast:
    mov bp, [bp+LZ_F_TSI]
.seq:
    cmp si, bp
    jae lz_s1end
    lodsb
    mov bl, al
    mov cl, 4
    shr al, cl
    and al, 7
    mov cl, al
    cmp al, 7
    jne .lit
    lodsb
    cmp al, 249
    jae .lxb
    add al, 7
    mov cl, al
.lit:
    sub dx, cx
    jb .lslow
    rep movsb
.nolit:
    mov ah, 0xFF
    lodsb
    test bl, bl
    jns .off
    mov ah, [si]
    inc si
.off:
    mov cl, bl
    and cl, 0x0F
    add cl, 3
    cmp cl, 18
    jne .mgo
    xchg ax, bx
    lodsb
    cmp al, 238
    jae .mxb
    add al, 18
    mov cl, al
.mx2:
    xchg ax, bx
.mgo:
    add ax, di
    jnc .mslow
    sub dx, cx
    jb .mslow
    push ds
    xchg ax, si
    push es
    pop ds
    rep movsb
    pop ds
    xchg ax, si
    jmp short .seq
.mxb:
    je .mxw
    lodsb
    mov cl, al
    mov ch, 1
    jmp short .mx2
.mxw:
    lodsw
    xchg ax, cx
    jmp short .mx2
.lxb:
    je .lx1
    lodsw
    xchg ax, cx
    jmp short .lbig
.lx1:
    lodsb
    mov cl, al
    mov ch, 1
.lbig:
    cmp ch, 0x40
    jb .lit
    call lz_fsync
    call lz_take
    jc .bad1
    mov dx, cx
.piece:
    mov cx, 0x4000
    cmp dx, cx
    jae .full
    mov cx, dx
.full:
    sub dx, cx
    call lz_copy
    call lz_at
    or dx, dx
    jnz .piece
    jmp short .lrearm
.mslow:
    sub ax, di
    neg ax
    call lz_fsync
    call lz_match
    jc .bad1
    call lz_arm
    jmp .fast
.lslow:
    call lz_fsync
    call lz_take
    jc .bad1
    call lz_copy
.lrearm:
    call lz_arm
    mov bp, [bp+LZ_F_TSI]
    jmp .nolit
.bad1:
    stc
    ret
%else
lz_lzs1:
    xor cx, cx                  ; CH = 0, the loop's invariant
    call lz_arm
.fast:
    mov bp, [bp+LZ_F_TSI]
.seq:
    cmp si, bp
    jae lz_s1end
    lodsb                       ; the token
    mov bl, al
    and al, 0x70                ; LLL
    jz .nolit                   ; no literals: no shift at all
    mov cl, 4
    shr al, cl
    mov cl, al
    cmp al, 7
    je .litx
.lit:
    sub dx, cx                  ; the take, off the budget
    jb .lslow
    rep movsb
.nolit:
    test bl, bl
    js .o16
    mov ah, 0xFF                ; an 8-bit offset is FFxx
    lodsb
.off:
    mov cl, bl
    and cl, 0x0F
    cmp cl, 0x0F
    je .mx
    add cl, 3
.mgo:
    add ax, di                  ; AX = DI - offset; CF=1 <=> in range
    jnc .mslow
    sub dx, cx
    jb .mslow
    push ds
    xchg ax, si                 ; AX = the source's place, SI = the match
    push es
    pop ds
    rep movsb
    pop ds
    xchg ax, si
    jmp short .seq
.o16:
    lodsw
    jmp short .off
.mx:                            ; CL = 15: the extension byte
    xchg ax, bx                 ; BX = the offset (the token is spent)
    lodsb
    cmp al, 238
    jae .mxb
    add al, 18                  ; 18..255, no carry
    mov cl, al
    xchg ax, bx
    jmp short .mgo
.mxb:
    je .mxw
    lodsb                       ; 239 (or hostile 240+): 256 + a byte
    mov cl, al
    mov ch, 1
    xchg ax, bx
    jmp short .mgo
.mxw:
    lodsw                       ; 238: a word
    xchg ax, cx
    xchg ax, bx
    jmp short .mgo
.mslow:                         ; AX = DI - offset: the offset back, then
    sub ax, di                  ; the old way round with REM settled
    neg ax
    call lz_fsync
    call lz_match
    jc .bad1
.rearm:
    call lz_arm
    jmp short .fast
.lslow:
    call lz_fsync
    call lz_take
    jc .bad1
    call lz_copy
.lrearm:
    call lz_arm
    mov bp, [bp+LZ_F_TSI]
    jmp short .nolit
.bad1:
    stc
    ret
.litx:                          ; CL = 7: the extension
    lodsb
    cmp al, 249
    jae .lxb
    add al, 7
    mov cl, al
    jmp short .lit
.lxb:
    je .lx1
    lodsw                       ; 250 (or hostile 251+): a word
    xchg ax, cx
    jmp short .lbig
.lx1:
    lodsb
    mov cl, al
    mov ch, 1
.lbig:
    cmp ch, 0x40
    jb .lit                     ; under 16KB: as any run
    call lz_fsync               ; over: claimed whole, copied 16KB a piece
    call lz_take                ; with the source slid between (lz_lz4's)
    jc .bad1
    mov dx, cx
.piece:
    mov cx, 0x4000
    cmp dx, cx
    jae .full
    mov cx, dx
.full:
    sub dx, cx
    call lz_copy
    call lz_at
    or dx, dx
    jnz .piece
    jmp short .lrearm

%endif

; -----------------------------------------------------------------------------
; lz_lzs2 - LZSA2 (field-compatible re-spelling): token XYZ|LL|MMM
;   LL    literals 0..2; 3 = a nibble: 0..14 -> 3+n; 15 = a byte:
;         239 -> a word, else 18+b
;   MMM   match length - 2 (0..6); 7 = a nibble: 0..14 -> 9+n; 15 = a byte:
;         233 -> a word, else 24+b
;   XYZ   00Z  5-bit:  offset word FFE0 | nib<<1 | Z
;         01Z  9-bit:  FE00 | Z<<8 | byte
;         10Z  13-bit: (E000 | nib<<9 | Z<<8 | byte) - 512
;         110  16-bit: a negative word
;         111  REP: the last offset again
;   nibbles: high half of a byte first, the byte read when the first is
;   wanted. order: token, lit ext, literals, offset, match ext.
;
; Registers: BL the token, BH the pending NIBBLE (10h | n, 0 = none), and the
; REP OFFSET lives on the stack top - the bounded contract has spent DX on the
; budget and BP on the checkpoint, so there is no register left for it.
; -----------------------------------------------------------------------------
lz_s2end:
    call .s2sync
    call lz_at
    jb lz_lzs2.fast
    jne lz_lzs2.bad2
    pop ax                      ; the rep word
    jmp lz_tail
.s2sync:                        ; lz_fsync with the rep word between: the
    mov bp, sp                  ; frame is 6 up - this call, rep, the arm's
    add bp, 6                   ; own return
    jmp lz_sync

lz_s2nib:                       ; AL = the next nibble; clobbers CL
    test bh, bh
    jnz .have
    lodsb
    mov bh, al
    and bh, 0x0F
    or bh, 0x10
    mov cl, 4
    shr al, cl
    ret
.have:
    mov al, bh
    and al, 0x0F
    mov bh, 0
    ret

lz_lzs2:
    xor cx, cx
    xor bx, bx                  ; no nibble pending
    push cx                     ; rep = 0: refused if used first
    call lz_arm
.fast:
    mov bp, [bp+LZ_F_TSI]
.seq:
    cmp si, bp
    jae lz_s2end
    lodsb
    mov bl, al
    and al, 0x18
    jz .nolit
    mov cl, 3
    shr al, cl
    mov cl, al
    cmp al, 3
    je .litx
.lit:
    sub dx, cx
    jb .lslow
    rep movsb
.nolit:
    mov ah, bl
    mov cl, 5
    shr ah, cl                  ; AH = XYZ
    cmp ah, 2
    jb .o5
    cmp ah, 4
    jb .o9
    cmp ah, 6
    jb .o13
    ja .rep
    lodsw                       ; 110: a word
.newoff:
    inc sp                      ; the rep word := this offset
    inc sp
    push ax
.mlen:
    mov cl, bl
    and cl, 7
    cmp cl, 7
    je .mx
    add cl, 2
.mgo:
    add ax, di
    jnc .mslow
    sub dx, cx
    jb .mslow
    push ds
    xchg ax, si
    push es
    pop ds
    rep movsb
    pop ds
    xchg ax, si
    jmp short .seq
.o5:                            ; AH = 0Z
    call lz_s2nib
    shl al, 1
    or al, ah
    or al, 0xE0
    mov ah, 0xFF
    jmp short .newoff
.o9:                            ; AH = 01Z
    or ah, 0xFE
    lodsb
    jmp short .newoff
.o13:                           ; AH = 10Z
    and ah, 1
    call lz_s2nib
    shl al, 1
    or ah, al
    or ah, 0xE0
    lodsb
    sub ah, 2                   ; - 512
    jmp short .newoff
.rep:
    pop ax
    push ax
    jmp short .mlen
.mx:                            ; CL = 7
    push ax
    call lz_s2nib
    cmp al, 15
    je .mxb
    add al, 9
    mov cl, al
    pop ax
    jmp short .mgo
.mxb:
    lodsb
    cmp al, 233
    je .mxw
    add al, 24
    mov cl, al
    adc ch, 0
    pop ax
    jmp short .mgo
.mxw:
    lodsw
    xchg ax, cx
    pop ax
    jmp short .mgo
.mslow:
    sub ax, di
    neg ax
    call lz_s2end.s2sync
    call lz_match
    jc .bad2
.rearm:
    call lz_arm
    jmp .fast
.lslow:
    call lz_s2end.s2sync
    call lz_take
    jc .bad2
    call lz_copy
.lrearm:
    call lz_arm
    mov bp, [bp+LZ_F_TSI]
    jmp .nolit
.bad2:
    pop ax                      ; the rep word (flags untouched)
    stc
    ret
.litx:                          ; CL = 3
    call lz_s2nib
    cmp al, 15
    je .lxb
    add al, 3
    mov cl, al
    jmp .lit
.lxb:
    lodsb
    cmp al, 239
    je .lxw
    add al, 18
    mov cl, al
    adc ch, 0
    jmp .lit
.lxw:
    lodsw
    xchg ax, cx
    cmp ch, 0x40
    jb .lit
    call lz_s2end.s2sync
    call lz_take
    jc .bad2
    mov dx, cx
.piece:
    mov cx, 0x4000
    cmp dx, cx
    jae .full
    mov cx, dx
.full:
    sub dx, cx
    call lz_copy
    call lz_at
    or dx, dx
    jnz .piece
    jmp short .lrearm
