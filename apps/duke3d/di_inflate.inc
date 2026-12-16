; =============================================================================
; os8088 - apps/duke3d/di_inflate.inc - Fast 9-bit LUT RFC 1951 Inflater
;
; Pure 8086, single-segment (DS = ES = package segment, DI_INF_WS in DS BSS,
; zero CS: writes so kern_mega never faults, zero per-byte DS reloads).
;
;   di_inflate
;     in:  DS = ES = our segment (DI_INF_WS in DS)
;          DS:SI = compressed raw DEFLATE stream
;          ES:DI = output buffer
;          CX    = exact expected uncompressed bytes (1..16384)
;          DX    = compressed stream length (1..16384)
;     out: CF = 0 on exact match (CX bytes written, DI past output)
;          CF = 1 on corrupt, truncated, or mismatched stream
;     clobbers: AX, BX, CX, DX, BP, SI, DI (DS, ES preserved)
; =============================================================================

DI_INF_LLUT    equ 0                    ; 512 words: literal/length 9-bit LUT
DI_INF_DLUT    equ 1024                 ; 512 words: distance 9-bit LUT
DI_INF_LCNT    equ 2048                 ; 16 words: lit/len counts by length
DI_INF_LSYM    equ 2080                 ; 288 words: lit/len symbols (canonical)
DI_INF_DCNT    equ 2656                 ; 16 words: dist counts by length
DI_INF_DSYM    equ 2688                 ; 30 words: dist symbols (canonical)
DI_INF_LENS    equ 2748                 ; 320 bytes: lengths during header build
DI_INF_OFFS    equ 3068                 ; 16 words: offset scratch for build
DI_INF_SP      equ 3100                 ; word: entry SP for abort unwind
DI_INF_INEND   equ 3102                 ; word: SI + input_len
DI_INF_OUT0    equ 3104                 ; word: entry DI (distance floor)
DI_INF_OUTEND  equ 3106                 ; word: entry DI + output_len
DI_INF_OVER    equ 3108                 ; word: guard 0-bytes read past DI_INF_INEND
DI_INF_NL      equ 3110                 ; word: HLIT + 257
DI_INF_ND      equ 3112                 ; word: HDIST + 1
DI_INF_LUTP    equ 3114                 ; word: current LUT offset (DI_INF_LLUT/DLUT)
DI_INF_CNTP    equ 3116                 ; word: current CNT offset (DI_INF_LCNT/DCNT)
DI_INF_SYMP    equ 3118                 ; word: current SYM offset (DI_INF_LSYM/DSYM)
DI_INF_SCODE   equ 3120                 ; word: slow decode code_so_far
DI_INF_SFIRST  equ 3122                 ; word: slow decode first_code
DI_INF_SSYM    equ 3124                 ; word: slow decode first_sym
DI_INF_SLEN    equ 3126                 ; word: slow decode length * 2
DI_INF_BUILD_V equ 3128                 ; word: packed LUT entry during di_inf_build
DI_INF_FIN     equ 3130                 ; byte: BFINAL
DI_INF_PREV    equ 3131                 ; byte: previous length for code 16
DI_INF_WS_SZ   equ 3132

%define DI_INF(x) ds:DI_INF_WS+(x)

; Fill DX:CH until at least %1 bits are present (clobbers AL, AH, CL)
%macro DI_INF_NEED 1
%%fill:
    cmp ch, %1
    jae %%ok
    cmp si, [DI_INF(DI_INF_INEND)]
    jb %%rd
    inc word [DI_INF(DI_INF_OVER)]
    cmp word [DI_INF(DI_INF_OVER)], 4
    jae di_inf_bad_j
    xor al, al
    jmp short %%ins
%%rd:
    lodsb
%%ins:
    xor ah, ah
    mov cl, ch
    shl ax, cl
    or dx, ax
    add ch, 8
    jmp short %%fill
%%ok:
%endmacro

di_inflate:
    mov [DI_INF(DI_INF_SP)], sp
    jcxz .bad_imm
    or dx, dx
    jz .bad_imm

    mov [DI_INF(DI_INF_OUT0)], di
    mov ax, di
    add ax, cx
    jc .bad_imm
    mov [DI_INF(DI_INF_OUTEND)], ax

    mov ax, si
    add ax, dx
    jc .bad_imm
    mov [DI_INF(DI_INF_INEND)], ax

    mov word [DI_INF(DI_INF_OVER)], 0
    xor dx, dx                          ; DX = LSB bit buffer
    xor ch, ch                          ; CH = valid bits in DX
    cld

.block:
    DI_INF_NEED 3
    mov al, dl
    and al, 1
    mov [DI_INF(DI_INF_FIN)], al
    mov al, dl
    shr al, 1
    and al, 3                           ; BTYPE
    mov cl, 3
    shr dx, cl
    sub ch, 3

    or al, al
    jz .stored
    cmp al, 1
    je .fixed
    cmp al, 2
    je .dynamic
.bad_imm:
    jmp di_inf_bad

.stored:
    call di_inf_stored
    jmp short .next
.fixed:
    call di_inf_fixed
    call di_inf_codes
    jmp short .next
.dynamic:
    call di_inf_dynamic
    call di_inf_codes
.next:
    cmp byte [DI_INF(DI_INF_FIN)], 0
    je .block

    ; Check we never consumed past real input bytes and produced exact output size
    mov ax, [DI_INF(DI_INF_OVER)]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    cmp al, ch
    ja di_inf_bad
    cmp di, [DI_INF(DI_INF_OUTEND)]
    jne di_inf_bad
    clc
    ret

di_inf_bad_j:
di_inf_bad:
    ; STKBALANCE-OK: unwinds SP to entry frame stored in DI_INF_SP
    mov sp, [DI_INF(DI_INF_SP)]
    stc
    ret

; Pull AL bits (0..13) into AX (DX:CH kept). Clobbers CL. Preserves BX, BP, SI, DI.
di_inf_bits:
    or al, al
    jz .zero
    push bx
    cmp ch, al
    jae .fast
    ; Need more than CH bits: bank low CH bits first so DX starts empty (no 16-bit overflow)
    mov bl, al
    sub bl, ch                          ; BL = remaining bits needed (1..13)
    mov bh, ch                          ; BH = low bits already held (0..12)
    push dx
    xor dx, dx
    xor ch, ch
.fill:
    cmp ch, bl
    jae .fill_done
    cmp si, [DI_INF(DI_INF_INEND)]
    jb .rd
    inc word [DI_INF(DI_INF_OVER)]
    cmp word [DI_INF(DI_INF_OVER)], 4
    jae di_inf_bad
    xor al, al
    jmp short .ins
.rd:
    lodsb
.ins:
    xor ah, ah
    mov cl, ch
    shl ax, cl
    or dx, ax
    add ch, 8
    jmp short .fill
.fill_done:
    mov cl, bl
    mov ax, 1
    shl ax, cl
    dec ax
    and ax, dx
    shr dx, cl
    sub ch, cl
    mov cl, bh
    shl ax, cl
    pop bx
    or ax, bx
    pop bx
    ret
.fast:
    mov cl, al
    mov ax, 1
    shl ax, cl
    dec ax
    and ax, dx
    shr dx, cl
    sub ch, cl
    pop bx
    ret
.zero:
    xor ax, ax
    ret

; Pull 1 bit into CF (DX:CH kept). Preserves AX, BX, BP, SI, DI.
di_inf_bit1:
    or ch, ch
    jnz .have
    push ax
    cmp si, [DI_INF(DI_INF_INEND)]
    jb .rd
    inc word [DI_INF(DI_INF_OVER)]
    cmp word [DI_INF(DI_INF_OVER)], 4
    jae di_inf_bad
    xor al, al
    jmp short .st
.rd:
    lodsb
.st:
    mov dl, al
    xor dh, dh
    mov ch, 8
    pop ax
.have:
    shr dx, 1
    dec ch                              ; preserves CF!
    ret

; Uncompressed block (BTYPE=0)
di_inf_stored:
    mov ax, [DI_INF(DI_INF_OVER)]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    cmp al, ch
    ja di_inf_bad                       ; header already consumed past DI_INF_INEND

    mov cl, ch
    and cl, 7
    shr dx, cl
    sub ch, cl                          ; CH = 0, 8, or 16
.rewind:
    cmp ch, 8
    jb .rewound
    cmp word [DI_INF(DI_INF_OVER)], 0
    je .rew_si
    dec word [DI_INF(DI_INF_OVER)]
    jmp short .rew_next
.rew_si:
    dec si
.rew_next:
    sub ch, 8
    jmp short .rewind
.rewound:
    xor dx, dx
    mov ax, [DI_INF(DI_INF_INEND)]
    sub ax, si
    cmp ax, 4
    jb .bad_s
    lodsw
    mov cx, ax
    lodsw
    not ax
    cmp ax, cx
    jne .bad_s
    mov ax, [DI_INF(DI_INF_INEND)]
    sub ax, si
    cmp ax, cx
    jb .bad_s
    mov ax, [DI_INF(DI_INF_OUTEND)]
    sub ax, di
    cmp ax, cx
    jb .bad_s
    rep movsb
    xor dx, dx
    xor ch, ch
    ret
.bad_s:
    jmp di_inf_bad

; Fixed Huffman tables (RFC 1951 3.2.6)
di_inf_fixed:
    push di
    push cx                             ; preserve CH (bit count)
    mov di, DI_INF_WS + DI_INF_LENS
    mov al, 8
    mov cx, 144
    rep stosb
    mov al, 9
    mov cx, 112
    rep stosb
    mov al, 7
    mov cx, 24
    rep stosb
    mov al, 8
    mov cx, 8
    rep stosb
    mov al, 5
    mov cx, 30
    rep stosb
    pop cx
    pop di
    mov word [DI_INF(DI_INF_NL)], 288
    mov word [DI_INF(DI_INF_ND)], 30
    jmp di_inf_bothcodes

; Dynamic Huffman tables (RFC 1951 3.2.7)
di_inf_dynamic:
    push di
    mov al, 5
    call di_inf_bits
    add ax, 257
    cmp ax, 286
    ja .bad
    mov [DI_INF(DI_INF_NL)], ax

    mov al, 5
    call di_inf_bits
    inc ax
    cmp ax, 30
    ja .bad
    mov [DI_INF(DI_INF_ND)], ax

    mov al, 4
    call di_inf_bits
    add ax, 4
    mov bp, ax                          ; BP = HCLEN (4..19)

    push cx                             ; preserve CH
    mov di, DI_INF_WS + DI_INF_LENS
    xor ax, ax
    mov cx, 19
    rep stosb
    pop cx

    xor bx, bx
.cl_l:
    mov al, 3
    call di_inf_bits
    mov di, bx
    mov cl, [cs:di_inf_order + di]
    push bx
    mov bl, cl
    xor bh, bh
    mov [DI_INF(DI_INF_LENS) + bx], al
    pop bx
    inc bx
    dec bp
    jnz .cl_l

    ; Build code-length tree (max len 7) in LCNT/LSYM/LLUT
    push dx
    push cx
    push si
    mov word [DI_INF(DI_INF_CNTP)], DI_INF_LCNT
    mov word [DI_INF(DI_INF_SYMP)], DI_INF_LSYM
    mov word [DI_INF(DI_INF_LUTP)], DI_INF_LLUT
    mov cx, 19
    mov bx, DI_INF_LENS
    call di_inf_build
    pop si
    pop cx
    pop dx

    ; Decode DI_INF_NL + DI_INF_ND code lengths (DX:CH live; DO NOT clobber CH!)
    mov byte [DI_INF(DI_INF_PREV)], 0
    xor bx, bx                          ; BX = index into DI_INF_LENS
    mov bp, [DI_INF(DI_INF_NL)]
    add bp, [DI_INF(DI_INF_ND)]         ; BP = total lengths
.dl:
    cmp bx, bp
    jae .dl_done
    DI_INF_NEED 9
    mov di, dx
    and di, 0x01FF
    shl di, 1
    mov ax, [DI_INF(DI_INF_LLUT) + di]
    or ax, ax
    jns .cl_hit
.bad:
    jmp di_inf_bad
.cl_hit:
    mov cl, ah
    shr cl, 1
    shr dx, cl
    sub ch, cl
    and ah, 1                           ; AX = symbol 0..18
    cmp ax, 16
    jae .cl_rep
    mov [DI_INF(DI_INF_LENS) + bx], al
    mov [DI_INF(DI_INF_PREV)], al
    inc bx
    jmp short .dl

.cl_rep:
    cmp ax, 16
    jne .cl_17
    or bx, bx
    jz .bad
    mov al, 2
    call di_inf_bits
    add al, 3
    mov ah, [DI_INF(DI_INF_PREV)]
    jmp short .rep_fill
.cl_17:
    cmp ax, 17
    jne .cl_18
    mov al, 3
    call di_inf_bits
    add al, 3
    xor ah, ah
    jmp short .rep_fill
.cl_18:
    mov al, 7
    call di_inf_bits
    add al, 11
    xor ah, ah
.rep_fill:
    push cx                             ; save CH across loop count
    mov cl, al
    xor ch, ch                          ; CX = repeat count (3..138)
    mov al, ah                          ; AL = fill value
    mov [DI_INF(DI_INF_PREV)], al       ; a 17/18's zero is the last length too
    mov di, bx
    add di, cx
    cmp di, bp
    ja .bad_popc
.rfill:
    mov [DI_INF(DI_INF_LENS) + bx], al
    inc bx
    loop .rfill
    pop cx                              ; restore CH
    jmp .dl

.bad_popc:
    pop cx
    jmp di_inf_bad

.dl_done:
    pop di
    ; Fall through to build lit/len and distance LUTs

di_inf_bothcodes:
    push dx
    push cx
    push si
    push di
    mov word [DI_INF(DI_INF_CNTP)], DI_INF_LCNT
    mov word [DI_INF(DI_INF_SYMP)], DI_INF_LSYM
    mov word [DI_INF(DI_INF_LUTP)], DI_INF_LLUT
    mov cx, [DI_INF(DI_INF_NL)]
    mov bx, DI_INF_LENS
    call di_inf_build

    mov word [DI_INF(DI_INF_CNTP)], DI_INF_DCNT
    mov word [DI_INF(DI_INF_SYMP)], DI_INF_DSYM
    mov word [DI_INF(DI_INF_LUTP)], DI_INF_DLUT
    mov cx, [DI_INF(DI_INF_ND)]
    mov bx, DI_INF_LENS
    add bx, [DI_INF(DI_INF_NL)]
    call di_inf_build
    pop di
    pop si
    pop cx
    pop dx
    ret

; di_inf_build - build CNT, SYM, and 9-bit LUT for CX symbols at DI_INF_WS+BX
; All registers AX, BX, CX, DX, SI, DI, BP available (called with DX:CH saved).
di_inf_build:
    push bx
    push cx

    ; Zero 16 count words
    mov di, DI_INF_WS
    add di, [DI_INF(DI_INF_CNTP)]
    xor ax, ax
    mov cx, 16
    rep stosw

    ; Count occurrences of each code length (0..15)
    pop cx
    pop bx
    push bx
    push cx
    mov si, DI_INF_WS
    add si, bx
.cnt:
    lodsb
    cmp al, 15
    ja .bad_b
    xor ah, ah
    shl ax, 1
    mov di, ax
    add di, [DI_INF(DI_INF_CNTP)]
    inc word [DI_INF(di)]
    loop .cnt

    ; Check over-subscription (left = 1, unsigned borrow on over-subscribed)
    mov ax, 1
    mov si, DI_INF_WS + 2
    add si, [DI_INF(DI_INF_CNTP)]
    mov cx, 15
.left:
    shl ax, 1
    sub ax, [si]
    jc .bad_b
    add si, 2
    loop .left

    ; Compute offsets for canonical symbol table
    xor ax, ax
    mov si, DI_INF_WS
    add si, [DI_INF(DI_INF_CNTP)]
    mov di, DI_INF_WS + DI_INF_OFFS
    mov [di + 2], ax
    mov bx, 2
.offs:
    add ax, [si + bx]
    mov [di + bx + 2], ax
    add bx, 2
    cmp bx, 30
    jb .offs

    ; Populate canonical symbol array SYM[]
    pop cx                              ; CX = nsym
    pop bx                              ; BX = LENS offset
    mov si, DI_INF_WS
    add si, bx
    xor ax, ax                          ; AX = symbol 0..nsym-1
.sym:
    mov bl, [si]
    inc si
    or bl, bl
    jz .sym_next
    xor bh, bh
    shl bx, 1
    mov di, [DI_INF(DI_INF_OFFS) + bx]
    inc word [DI_INF(DI_INF_OFFS) + bx]
    shl di, 1
    add di, [DI_INF(DI_INF_SYMP)]
    mov [DI_INF(di)], ax
.sym_next:
    inc ax
    loop .sym

    ; Initialize 512-word primary LUT to 0xFFFF (miss marker)
    mov di, DI_INF_WS
    add di, [DI_INF(DI_INF_LUTP)]
    mov ax, 0xFFFF
    mov cx, 512
    rep stosw

    ; Fill LUT entries for code lengths 1..9
    mov si, DI_INF_WS
    add si, [DI_INF(DI_INF_SYMP)]
    xor bp, bp                          ; BP = canonical code
    mov dl, 1                           ; DL = code length 1..9
.l_len:
    mov bl, dl
    xor bh, bh
    shl bx, 1
    add bx, [DI_INF(DI_INF_CNTP)]
    mov cx, [DI_INF(bx)]
    jcxz .l_nextlen
.l_sym:
    lodsw                               ; AX = symbol
    mov dh, dl
    shl dh, 1
    or ah, dh                           ; AX = (DL << 9) | sym
    mov [DI_INF(DI_INF_BUILD_V)], ax

    ; Reverse DL bits of BP -> BX
    push cx
    push dx
    mov ax, bp
    mov cl, dl
    xor bx, bx
.rev:
    shr ax, 1
    rcl bx, 1
    dec cl
    jnz .rev

    ; Replicate into LUT every (1 << DL) entries up to 512 (byte stride = 2 << DL)
    mov cl, dl
    mov dx, 2
    shl dx, cl                          ; DX = byte stride
    shl bx, 1                           ; BX = word byte offset (0..1022)
    mov ax, [DI_INF(DI_INF_BUILD_V)]
    mov di, DI_INF_WS
    add di, [DI_INF(DI_INF_LUTP)]
.rep_lut:
    mov [di + bx], ax
    add bx, dx
    cmp bx, 1024
    jb .rep_lut
    pop dx
    pop cx

    inc bp
    loop .l_sym
.l_nextlen:
    shl bp, 1
    inc dl
    cmp dl, 9
    jbe .l_len
    ret

.bad_b:
    jmp di_inf_bad

; di_inf_decode_slow - canonical fallback for 10..15 bit codes
; in:  BX = DI_INF_LCNT/DCNT, DI_INF_SYMP set, DX:CH live bit buffer
; out: AX = decoded symbol (only AX, BX clobbered; BP, DX:CH preserved/updated)
di_inf_decode_slow:
    push bp
    mov word [DI_INF(DI_INF_SCODE)], 0
    mov word [DI_INF(DI_INF_SFIRST)], 0
    mov word [DI_INF(DI_INF_SSYM)], 0
    mov word [DI_INF(DI_INF_SLEN)], 2
.l:
    call di_inf_bit1
    mov ax, [DI_INF(DI_INF_SCODE)]
    adc ax, 0
    mov [DI_INF(DI_INF_SCODE)], ax

    mov bp, bx
    add bp, [DI_INF(DI_INF_SLEN)]
    mov bp, [DI_INF(bp)]                ; BP = cnt[len]

    sub ax, [DI_INF(DI_INF_SFIRST)]
    cmp ax, bp
    jb .found

    add [DI_INF(DI_INF_SSYM)], bp
    add [DI_INF(DI_INF_SFIRST)], bp
    shl word [DI_INF(DI_INF_SFIRST)], 1
    shl word [DI_INF(DI_INF_SCODE)], 1
    add word [DI_INF(DI_INF_SLEN)], 2
    cmp word [DI_INF(DI_INF_SLEN)], 32
    jb .l
    jmp di_inf_bad
.found:
    add ax, [DI_INF(DI_INF_SSYM)]
    shl ax, 1
    add ax, [DI_INF(DI_INF_SYMP)]
    mov bp, ax
    mov ax, [DI_INF(bp)]
    pop bp
    ret

; di_inf_codes - decode literals/lengths/distances until EOB (256)
di_inf_codes:
.sym:
    DI_INF_NEED 9
    mov bx, dx
    and bx, 0x01FF
    shl bx, 1
    mov ax, [DI_INF(DI_INF_LLUT) + bx]
    or ax, ax
    jns .lhit
    mov bx, DI_INF_LCNT
    mov word [DI_INF(DI_INF_SYMP)], DI_INF_LSYM
    call di_inf_decode_slow
    jmp short .ldone
.lhit:
    mov cl, ah
    shr cl, 1
    shr dx, cl
    sub ch, cl
    and ah, 1
.ldone:
    cmp ax, 256
    jae .notlit
    cmp di, [DI_INF(DI_INF_OUTEND)]
    jae .bad_c
    stosb
    jmp short .sym
.notlit:
    je .end
    sub ax, 257
    cmp ax, 29
    jae .bad_c
    mov bx, ax
    mov al, [cs:di_inf_lext + bx]
    shl bx, 1
    mov bp, [cs:di_inf_lbase + bx]
    call di_inf_bits
    add bp, ax                          ; BP = length (3..258)

    DI_INF_NEED 9
    mov bx, dx
    and bx, 0x01FF
    shl bx, 1
    mov ax, [DI_INF(DI_INF_DLUT) + bx]
    or ax, ax
    jns .dhit
    mov bx, DI_INF_DCNT
    mov word [DI_INF(DI_INF_SYMP)], DI_INF_DSYM
    call di_inf_decode_slow
    jmp short .ddone
.dhit:
    mov cl, ah
    shr cl, 1
    shr dx, cl
    sub ch, cl
    and ah, 1
.ddone:
    cmp ax, 30
    jae .bad_c
    mov bx, ax
    mov al, [cs:di_inf_dext + bx]
    shl bx, 1
    push bx
    call di_inf_bits
    pop bx
    add ax, [cs:di_inf_dbase + bx]      ; AX = distance (1..32768)
    or ax, ax
    jz .bad_c

    mov bx, di
    sub bx, [DI_INF(DI_INF_OUT0)]
    cmp ax, bx
    ja .bad_c
    mov bx, [DI_INF(DI_INF_OUTEND)]
    sub bx, di
    cmp bp, bx
    ja .bad_c

    push cx                             ; preserve CH (bit count)
    push si                             ; preserve input cursor
    mov si, di
    sub si, ax
    mov cx, bp
    rep movsb
    pop si
    pop cx
    jmp .sym
.end:
    ret
.bad_c:
    jmp di_inf_bad

di_inf_order:  db 16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15
di_inf_lbase:  dw 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31
               dw 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258
di_inf_lext:   db 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2
               db 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0
di_inf_dbase:  dw 1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193
               dw 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145
               dw 8193, 12289, 16385, 24577
di_inf_dext:   db 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6
               db 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13
