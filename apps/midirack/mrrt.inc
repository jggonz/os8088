; =============================================================================
; os8088 - apps/midirack/mrrt.inc
;
; THE REAL-TIME PASS (SPEC.md 105.8.1) and its end, included by mrout.inc where
; it stood and by Music Wire (SPEC.md 147.12). The includer declares mr_nowlo/hi,
; mr_tail, mr_tailt, mr_ehint, mr_ended, mr_seqon and mr_win.
; =============================================================================

; -----------------------------------------------------------------------------
; mrw_rt - one real-time pass: every event the clock has reached, played and
; flushed. out: AX = whole ticks the worker may sleep before the next one is
; due, 0 when it is close (yield instead)
; -----------------------------------------------------------------------------
mrw_rt:
    push bx
    push cx
    push dx
    push bp                         ; (mr_vt_call's selector, at the end)
    call mrw_clock
    mov [mr_nowlo], ax
    mov [mr_nowhi], dx
.ev:
    call mrq_due                    ; DX:AX = the next event's units
    jc .end
    cmp dx, [mr_nowhi]
    ja .wait
    jb .play
    cmp ax, [mr_nowlo]
    ja .wait
.play:
    call mrq_step
    jmp short .ev
.wait:
    call mrw_flush
    sub ax, [mr_nowlo]              ; how far off it is
    sbb dx, [mr_nowhi]
    or dx, dx
    jnz .far
    cmp ax, 2048                    ; two ticks and more: sleep all but one
    jb .near
.far:
    mov cl, 10                      ; units / 1024 = ticks
    shr ax, cl
    or dx, dx
    jz .t
    mov ax, 8
.t:
    dec ax
    cmp ax, 8
    jbe .ret
    mov ax, 8
    jmp short .ret
.near:
    xor ax, ax
    jmp short .ret
.end:
    call mrw_flush
    cmp byte [mr_tail], 0           ; THE SONG HAS RUN OUT: every note let go,
    jne .ring                       ; then a second for the releases
    mov byte [mr_tail], 1
    mov al, 0xFF
    mov bp, MRO_ALLOFF
    call mr_vt_call
    call mrw_flush
    call OSAPI_GET_TICKS
    mov [mr_tailt], ax
.ring:
    call OSAPI_GET_TICKS
    sub ax, [mr_tailt]
    cmp ax, MRW_TAIL
    jb .zz
    call mrw_over
.zz:
    mov ax, 2
.ret:
    pop bp
    pop dx
    pop cx
    pop bx
    ret

; mrw_flush - the FM batch out (the tone needs none)
mrw_flush:
    cmp byte [mr_out], MRO_FM
    jne .n
    call mrf_flush
.n:
    cmp byte [mr_out], MRO_MIDI
    jne .out
    call mrm_flush
.out:
    ret

; mrw_over - the song is over: the UI's turn (once)
mrw_over:
    cmp byte [mr_ended], 0
    jne .out
    mov byte [mr_ehint], 0
    mov byte [mr_ended], 1
    mov byte [mr_seqon], 0
    push bx
    mov bx, [mr_win]
    call OSAPI_WM_WAKE
    pop bx
.out:
    ret
