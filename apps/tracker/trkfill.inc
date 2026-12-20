; Shared by Tracker and Music Wire. The includer supplies TSP_RL (power
; of two), TSP_SPANS, tsp_rseg and tsp_span. See SPEC.md 45.25 and 147.11.
; tsp_fill - up to TSP_SPANS spans while the ring has room and the song
; plays. out: CF = 0 one was made, CF = 1 none
tsp_fill:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bp, TSP_SPANS
    stc
    pushf
.l:
    cmp byte [mp_playing], 0
    je .stop
    mov es, [tsp_rseg]
    mov ax, [es:TSP_RL]             ; room: RL - (TOTAL - CONS) >= a span
    mov bx, ax
    sub bx, [es:TSP_RL+2]
    mov cx, TSP_RL
    sub cx, bx
    cmp cx, [tsp_span]
    jb .stop
    mov [mp_stampbase], ax          ; where mp_outbuf[0] lands (45.15)
    push bp
    mov cx, [tsp_span]
    call mp_gen                     ; (clobbers freely: the mp_* rule)
    pop bp
    mov es, [tsp_rseg]
    mov si, mp_outbuf
    mov cx, [tsp_span]
    call os88spkfx_level
    mov di, [es:TSP_RL]             ; into the ring at TOTAL, split at its end
    and di, TSP_RL - 1
    mov bx, cx
    mov ax, TSP_RL
    sub ax, di
    cmp ax, cx
    jae .one
    mov cx, ax
    call os88spkfx_emit
    xor di, di
    mov cx, bx
    sub cx, ax
.one:
    call os88spkfx_emit
    add [es:TSP_RL], bx             ; TOTAL, LAST: the ISR reads it
    popf
    clc
    pushf
    dec bp
    jnz .l
.stop:
    popf
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
