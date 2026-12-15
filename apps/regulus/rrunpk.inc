; =============================================================================
; rrunpk.inc - the spine's own UNPACKER: an LZB stream (tools/os88lz.py's
; format - a T word, the tag-bit symbols, the raw tail) into memory
; (REGULUS-SPEC 19.11.5). Plain real-mode code with no kernel call, so it
; runs inside a real-mode bracket on kern_mega where a copy would.
; Measured on MartyPC's 5150: 127-152 cycles an output byte.
; =============================================================================

; RR_LZBIT - CF = the stream's next tag bit: DH the tag, DL its bits left
%macro RR_LZBIT 0
    dec dl
    jns %%b
    mov dh, [si]
    inc si
    mov dl, 7
%%b:
    shl dh, 1
%endmacro

; rr_unlzb - DS:SI -> an LZB stream of CX bytes -> ES:DI. Out DI past the
; last byte. The sound's service point after every match (rr_kpoll: a
; topic's unpack is ~0.2 s on a 5150). Clobbers AX BX CX DX SI
rr_unlzb:
    cld
    mov bx, si
    add bx, cx                  ; the stream's end...
    lodsw
    push ax                     ; (T: its raw tail's bytes)
    sub bx, ax                  ; ...and where the tail begins
    xor dx, dx
.sym:
    cmp si, bx
    jae .tail
    RR_LZBIT
    jc .m
    movsb                       ; a literal
    jmp short .sym
.m:
    mov ax, 1                   ; a match: its length (an interlaced
.g1:                            ; Elias gamma)...
    RR_LZBIT
    rcl ax, 1
    RR_LZBIT
    jc .g1
    mov cx, ax
    mov ax, 1                   ; ...its offset's high byte + 2...
.g2:
    RR_LZBIT
    rcl ax, 1
    RR_LZBIT
    jc .g2
    dec ax
    dec ax
    mov ah, al
    lodsb                       ; ...and its low byte
    push si
    push ds
    mov si, di
    sub si, ax
    push es
    pop ds
    rep movsb                   ; (byte by byte: a match may overlap itself)
    pop ds
    pop si
    cmp word [cs:rr_sdue], 0    ; (a match at a time: the sound keeps time,
    je .sym                     ; 14.2 - rr_kpoll)
    call rr_kpgo
    jmp short .sym
.tail:
    pop cx
    rep movsb
    ret
