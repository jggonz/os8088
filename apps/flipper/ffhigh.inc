; =============================================================================
; os8088 - apps/flipper/ffhigh.inc - what every table gets of the engine round a
; game's scores (FLIPPER-SPEC 95): the bonus counted out on the display as a ball
; ends, the three best scores and the letters a player gives, attract's page of them,
; and what the window's options make of the model. Included by ffeng.asm
;
; [ffn_on] says whether any of it is up, and is the one thing an ordinary image asks:
;   0  nothing
;   1  the bonus is counted (the ball is lost: its hold, or the game's end)
;   2  a new best score waits: GAME OVER is said, a clip may play
;   3  the letters are asked for
; =============================================================================
FFN_REC     equ 7               ; a record of the three: the score, three letters
FFN_N       equ 3
FFN_TICKS   equ 16              ; ticks the bonus is counted in, at most,
FFN_RATE    equ 12              ; so many a second,
FFN_LAST    equ 26              ; and the one its page goes at (2.4 s with the start)
KS_BACK     equ 0Eh
FFN_SMALLC  equ 5000            ; PIT counts the small top line takes, over FFE_DLINEC

; ffn_init - FFE_INIT's, the constants in: the options (FFL_SET's high byte), and the
; best score the table has. Clobbers AX, BX
ffn_init:
    mov byte [ffn_on], 0        ; (behind the three, which are the spine's to write)
    mov ax, [ffe_hs]
    mov [ffe_hi], ax
    mov ax, [ffe_hs + 2]
    mov [ffe_hi + 2], ax
    mov bl, [ffe_l + FFL_SET + 1]
    mov [ffe_opt], bl
    mov ax, 3
    test bl, FFYO_BALL5
    jz .b
    mov al, 5
.b:
    mov [ffe_balls], ax
    mov ax, [ffq + FFQ_TILT_MAX]
    shr ax, 1
    test bl, FFYO_STRICT
    jnz .t
    test bl, FFYO_LOOSE
    jz .r
    add ax, [ffq + FFQ_TILT_MAX]
.t:
    mov [ffq + FFQ_TILT_MAX], ax
.r:
    ret

; ffn_seed - ...the table's own start behind it: a best score it came with is the
; first of the three, with no name. Clobbers AX, BX
ffn_seed:
    mov ax, [ffe_hs]
    or ax, [ffe_hs + 2]
    jnz .r
    mov ax, [ffe_hi]
    mov [ffe_hs], ax
    mov ax, [ffe_hi + 2]
    mov [ffe_hs + 2], ax
.r:
    ret

; -----------------------------------------------------------------------------
; ffn_end - THE GAME IS OVER, every frame of it: once a game its score is held to the
; three, and one that beats the last goes in where it belongs, at once, with the last
; name given. Clobbers all but DS; ES = DS
; -----------------------------------------------------------------------------
ffn_end:
    cmp byte [ffn_done], 0
    jne .r
    push ds
    pop es
    inc byte [ffn_done]
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    mov di, ffe_hs + FFN_REC * FFN_N ; (one behind the last)
.up:
    lea si, [di - FFN_REC]
    cmp dx, [si + 2]
    jb .at
    ja .over
    cmp ax, [si]
    jbe .at
.over:                          ; it beats this one, which goes down a place
    cmp di, ffe_hs + FFN_REC * FFN_N
    je .out
    push si
    mov cx, FFN_REC
    rep movsb
    pop si
.out:
    mov di, si
    cmp si, ffe_hs
    ja .up
.at:                            ; DI = its place, or behind the last
    cmp di, ffe_hs + FFN_REC * FFN_N
    jae .r
    stosw
    xchg ax, dx
    stosw
    mov [ffn_name], di
    mov si, ffn_last
    movsw
    movsb
    mov ax, [ffe_hs]
    mov [ffe_hi], ax
    mov ax, [ffe_hs + 2]
    mov [ffe_hi + 2], ax
    mov byte [ffn_new], 1
    cmp byte [ffn_on], 0        ; (the last ball's bonus first)
    jne .r
    call ffn_wait
.r:
    ret

; ffn_wait - the letters are the next thing. Clobbers AX
ffn_wait:
    cmp word [ffth + FFTH_WORDS], 0 ; (a table whose displays say nothing yet has none
    je ffn_none                 ; to ask for them on)
%ifdef FF_TEST
    cmp byte [ffn_auto], 0      ; (the test engine: when its host says so)
    je ffn_none
%endif
    mov ax, [ffs_t]
    mov [ffn_t0], ax
    mov byte [ffn_new], 0
    mov byte [ffn_on], 2
ffn_none:
    ret

; -----------------------------------------------------------------------------
; ffn_down - A BALL HAS ENDED (ffe_sfxev, the event that takes the message down): AL =
; its number. What it has as a bonus is counted out from here, by the ball's own
; points and the multiplier. Keeps AX, BX, SI, DI
; -----------------------------------------------------------------------------
ffn_down:
%ifdef FF_TEST
    cmp byte [ffn_auto], 0
    je ffn_none
%endif
    push ax
    push bx
    push si
    push di
    mov [ffn_ball], al
    mov ax, FFWC_BONUS << 8 | FFWC_BONUS
    call [ffth + FFTH_FIG]
    mov [ffn_tot], ax
    mov [ffn_tot + 2], dx
    mov [ffn_rem], ax
    mov [ffn_rem + 2], dx
    or ax, dx
    jz .r
    mov ax, FFWC_MULT << 8 | FFWC_MULT
    call [ffth + FFTH_FIG]
    xor ah, ah
    or al, al
    jnz .m
    inc ax
.m:
    mov [ffn_mult], ax
    call ffn_base               ; DX:AX = the ball's own points
    mov cx, 100
    div cx
    add ax, FFN_TICKS - 1       ; the hundreds of them in a tick
    mov cl, 4
    shr ax, cl
    jnz .h
    inc ax
.h:
    mov cx, 100
    mul cx
    mul word [ffn_mult]
    mov [ffn_add], ax           ; ...as the score climbs by them
    mov ax, [ffs_t]
    mov [ffn_t0], ax
    mov word [ffn_k], 0
    mov byte [ffn_on], 1
.r:
    pop di
    pop si
    pop bx
    pop ax
    ret
%if FFN_TICKS != 16
 %error "ffn_down divides by FFN_TICKS with a shift"
%endif

; ffn_base - DX:AX = [ffn_rem] / the multiplier. Clobbers BX, CX
ffn_base:
    mov cx, [ffn_mult]
    mov ax, [ffn_rem + 2]
    xor dx, dx
    div cx
    mov bx, ax
    mov ax, [ffn_rem]
    div cx
    mov dx, bx
    ret

; ffn_score - DX:AX = the score as the display has it: less a bonus not counted yet
ffn_score:
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    cmp byte [ffn_on], 1
    jne .r
    sub ax, [ffn_rem]
    sbb dx, [ffn_rem + 2]
.r:
    ret

; -----------------------------------------------------------------------------
; ffn_words - ffe_display's, [ffn_on] not 0: where the count is or the entry. CF = 1: the
; words are ours, AX and DX their signature (AH = 7: AL = 0 the bonus, 1 the letters).
; Clobbers BX, CX
; -----------------------------------------------------------------------------
ffn_words:
    cmp byte [ffn_on], 1
    jne .ent
    mov ax, [ffs_state]
    cmp ax, FFST_OVER
    je .c
    cmp ax, FFST_DRAINED        ; (served again: a key had enough of it)
    jne .stop
.c:
    mov ax, [ffs_t]
    sub ax, [ffn_t0]
    mov bx, [ffe_rate]
    mov dx, bx
    shr dx, 1
    shr dx, 1
    sub ax, dx
    jae .c1
    xor ax, ax
.c1:
    mov dx, FFN_RATE
    mul dx
    div bx                      ; AX = the tick it is
    cmp ax, FFN_LAST
    jae .stop
    cmp ax, [ffn_k]
    je .sig
    mov [ffn_k], ax
    mov cx, [ffn_rem]
    or cx, [ffn_rem + 2]
    jz .sig                     ; (all of it: the total stands)
    mul word [ffn_add]
    mov cx, [ffn_tot]
    mov bx, [ffn_tot + 2]
    sub cx, ax
    sbb bx, dx
    jae .c2
    xor cx, cx
    xor bx, bx
.c2:
    mov [ffn_rem], cx
    mov [ffn_rem + 2], bx
    or byte [ffe_dpend], 1
    mov bx, 2 * FFSO_BONUS
    call ffe_ownfx
.sig:
    mov dx, [ffn_rem]
    mov ax, 0700h
    stc
    ret
.stop:
    call ffn_stop
.ent:
    cmp byte [ffn_on], 2
    jb .no
    cmp word [ffs_state], FFST_OVER
    je .e1
    mov byte [ffn_on], 0
.no:
    clc
    ret
.e1:
    cmp byte [ffn_on], 2
    jne .up
    cmp byte [ffe_clip], 0FFh   ; GAME OVER first: its clip, a second and a half
    jne .no
    mov ax, [ffs_t]
    sub ax, [ffn_t0]
    mov dx, [ffe_rate]
    mov bx, dx
    shr bx, 1
    add dx, bx
    cmp ax, dx
    jb .no
    mov byte [ffn_on], 3
    mov byte [ffn_pos], 0
    mov byte [ffn_held], 0
    call ffn_time
    or byte [ffe_dpend], 1
.up:
    call ffn_cur                ; BX = the letter
    mov ah, [bx]
    mov al, [ffn_t]
    and al, 8                   ; (the blink, by its own clock: lit as a key is pressed)
    or al, [ffn_pos]
    mov dx, ax
    cmp dx, [ffe_dsig + 2]
    je .up1
    or byte [ffe_dpend], 1
.up1:
    mov ax, 0701h
    stc
    ret

; ffn_stop - the count is over: every point of it is in the score, and a new best
; score's letters are next. Clobbers AX
ffn_stop:
    mov byte [ffn_on], 0
    or byte [ffe_dpend], 1
    cmp byte [ffn_new], 0
    je .r
    jmp ffn_wait
.r:
    ret

; ffn_time - thirty seconds more. Clobbers AX, DX
ffn_time:
    mov ax, [ffe_msgf]          ; (three seconds of frames)
    mov dx, 10
    mul dx
    or al, 15
    mov [ffn_t], ax
    ret

; ffn_cur - BX = the letter being chosen
ffn_cur:
    mov bl, [ffn_pos]
    xor bh, bh
    add bx, [ffn_name]
    ret

; -----------------------------------------------------------------------------
; ffn_keys - ffe_keys's, while anything of ours is up and the game is over: every key
; is ours. -> AL = the frame's answer (FFX_*, 0 go on). Clobbers all but DS, ES
; -----------------------------------------------------------------------------
ffn_keys:
    test byte [ffe_kmap + (KS_ALT >> 3)], 1 << (KS_ALT & 7)
    jz .scan
    test byte [ffe_kmap + (KS_ENTER >> 3)], 1 << (KS_ENTER & 7)
    jz .scan
    mov al, FFX_WINDOW
    ret
.scan:
    xor bx, bx                  ; DL = the key that went down (0 none)
    xor dx, dx
.m:
    mov al, [ffe_kmap + bx]
    mov ah, al
    xchg al, [ffe_kold + bx]
    not al
    and al, ah
    jz .mn
    mov dl, bl
    shl dl, 1
    shl dl, 1
    shl dl, 1
.bit:
    shr al, 1
    jc .mn
    inc dx
    jmp short .bit
.mn:
    inc bx
    cmp bl, 16
    jb .m
    mov word [ffa_over], 0      ; (attract waits, and so does ANY KEY: a second and a
                                ; half from the name's end)
    mov word [ffa_ovk], 0
    cmp dl, KS_ESC
    jne .k1
    mov al, FFX_LEAVE
    ret
.k1:
    cmp byte [ffn_on], 2
    je .go
    ja .ask
    or dl, dl                   ; the last ball's bonus: any key ends it
    jz .go
    call ffn_stop
.go:
    xor al, al
    ret
.ask:
    dec word [ffn_t]
    jnz .k2
    jmp .done                   ; (nobody is there)
.k2:
    or dl, dl
    jnz .new
    mov dl, [ffn_held]          ; a key that steps and is held goes on stepping
    or dl, dl
    jz .go
    mov bl, dl
    xor bh, bh
    mov cl, 3
    shr bx, cl
    mov cl, dl
    and cl, 7
    mov al, [ffe_kmap + bx]
    shr al, cl
    test al, 1
    jnz .rep
    mov byte [ffn_held], 0
    jmp short .go
.rep:
    dec byte [ffn_rep]
    jnz .go
    mov byte [ffn_rep], 4
    jmp short .step
.new:
    push dx
    call ffn_time
    pop dx
    mov byte [ffn_held], 0
    cmp dl, KS_ENTER
    je .take
    cmp dl, KS_SPACE
    je .take
    cmp dl, KS_DOWN
    je .take
    cmp dl, KS_BACK
    je .back
    mov di, ffn_steps
    mov cx, 5
    mov al, dl
    repne scasb
    jne .typed
    mov [ffn_held], dl
    mov byte [ffn_rep], 12
.step:                          ; DL = the key: the first two go back
    call ffn_cur
    mov al, [bx]
    mov di, ffn_ring
    mov cx, FFN_RING
    repne scasb
    cmp dl, KS_LSHIFT
    je .prev
    cmp dl, KS_LEFT
    je .prev
    cmp di, ffn_ring + FFN_RING ; (DI is one on already)
    jb .put
    mov di, ffn_ring
.put:
    mov al, [di]
    mov [bx], al
    jmp short .go1
.prev:
    dec di
    dec di
    cmp di, ffn_ring
    jae .put
    mov di, ffn_ring + FFN_RING - 1
    jmp short .put
.typed:
    sub dl, KS_1
    cmp dl, FFN_NABC
    jae .go1
    mov bl, dl
    xor bh, bh
    mov al, [ffn_abc + bx]
    or al, al
    jz .go1
    call ffn_cur
    cmp byte [ffn_pos], 0       ; (a name typed from its first letter is a new one)
    jne .t1
    mov word [bx + 1], '  '
.t1:
    mov [bx], al
    cmp byte [ffn_pos], 2
    jae .go1
    inc byte [ffn_pos]
.go1:
    xor al, al
    ret
.take:
    call ffn_cur
    cmp byte [bx], '<'
    je .back
    cmp byte [ffn_pos], 2
    jae .done
    inc byte [ffn_pos]
    cmp byte [bx + 1], ' '
    jne .go1
.a:
    mov byte [bx + 1], 'A'
    jmp short .go1
.back:
    call ffn_cur
    dec bx
    dec byte [ffn_pos]
    js .b0
    mov byte [bx + 1], ' '
    jmp short .go1
.b0:
    mov byte [ffn_pos], 0
    jmp short .a
.done:                          ; THE NAME IS GIVEN
    call ffn_cur
    cmp byte [bx], '<'
    jne .d1
    mov byte [bx], ' '
.d1:
    mov si, [ffn_name]
    mov di, ffn_last
    movsw
    movsb
    mov byte [ffn_on], 0
    or byte [ffe_dpend], 1      ; (the score again)
    mov al, 0FFh                ; the key that ended it is nobody's until it has come up
    mov [ffe_kprev], al
    mov [ffe_kprev2], al
    jmp short .go1

; -----------------------------------------------------------------------------
; WHAT THE DISPLAY'S LINES ARE (ffe_dline1), [ffe_dsig + 1] 7 or 8
; -----------------------------------------------------------------------------
; ffn_big - the top line, asked for: CF = 1, it is ours and sent; 0, the score's. 7 with
; the letters: those, big. 8: the first of the three, small. Clobbers all but DS
ffn_big:
    push ds
    pop es
    mov ax, [ffe_dsig]
    cmp ax, 0701h
    je .let
    cmp ah, 8
    je .small
    clc
    ret
.let:
    mov di, ffe_dline
    mov cx, FFW_LINE / 2
    mov ax, '  '
    rep stosw
    mov si, [ffn_name]
    mov di, ffe_dline + 2
.l:
    lodsb
    cmp cl, [ffn_pos]
    jb .put                     ; (given)
    ja .dash
    test byte [ffe_dsig + 2], 8 ; the one being chosen: it, and nothing, by turns
    jz .next
.dash:
    cmp al, ' '
    jne .put
    mov al, '-'
.put:
    mov [di], al
.next:
    inc di
    inc di
    inc cx
    cmp cl, 3
    jb .l
    mov ax, 0300h
    call ffe_dsend
    stc
    ret
.small:                         ; the small letters, a dot row at a time (the module
    cmp word [ffe_dleft], FFN_SMALLC ; has them; its lines of them are the two below).
    jae .s1                     ; It is dearer than a line
    or byte [ffe_dpend], 1
    stc
    ret
.s1:
    sub word [ffe_dleft], FFN_SMALLC
    mov di, ffn_text
    mov bx, ffe_hs
    mov al, '1'
    call ffn_row
    mov al, 7
    FFE_VCALL FFV_DTEXT
    mov [ffn_font], ax
    xor dx, dx                  ; DL = the letters' row
.r:
    mov si, ffn_text
    mov di, ffe_dline
    mov cx, FFW_COLS
    push ds
    mov bp, ds                  ; (the letters are read there, the rest is here)
.ch:
    lodsb
    sub al, ' '
    mov ah, 5
    mul ah
    add al, dl
    adc ah, 0
    mov bx, ax
    add bx, [ffn_font]
    mov es, [ffe_l + FFL_VDS]
    mov al, [es:bx]
    mov es, bp
    stosb
    loop .ch
    pop es
    push dx
    mov dh, dl
    inc dh
    mov cx, 1
    mov si, ffe_dline
    mov al, 5
    FFE_VCALL FFV_DTEXT
    pop dx
    push ds
    pop es
    inc dx
    cmp dl, 5
    jb .r
    stc
    ret

; ffn_lines - the two lines of words: SI = them. Clobbers all but DS; ES = DS
ffn_lines:
    push ds
    pop es
    mov di, ffn_text
    mov al, ' '
    mov cx, 2 * FFW_COLS
    rep stosb
    mov ax, [ffe_dsig]
    cmp ah, 8
    jne .own
    mov di, ffn_text
    mov bx, ffe_hs + FFN_REC
    mov al, '2'
    call ffn_row
    mov di, ffn_text + FFW_COLS
    mov bx, ffe_hs + 2 * FFN_REC
    mov al, '3'
    call ffn_row
    jmp short .r
.own:
    or al, al
    jnz .ent
    mov si, ffn_s_ball
    mov di, ffn_text + 2
    call ffn_str
    mov al, [ffn_ball]
    add al, '0'
    mov [ffn_text + 7], al
    mov di, ffn_text + FFW_COLS
    call ffn_str                ; (BONUS)
    mov ax, [ffn_tot]
    mov dx, [ffn_tot + 2]
    mov di, ffn_text + 2 * FFW_COLS
    mov cx, [ffn_rem]
    or cx, [ffn_rem + 2]
    jz .num
    mov al, [ffn_mult]
    add al, '0'
    mov ah, al
    mov al, 'X'
    mov [di - 2], ax
    call ffn_base
    mov di, ffn_text + 2 * FFW_COLS - 3
.num:
    call ffn_num
    jmp short .r
.ent:
    mov si, ffn_s_ent
    mov di, ffn_text + 1
    call ffn_str
    mov ax, [ffn_name]          ; its place, by where it is
    sub ax, ffe_hs + 4
    mov cl, FFN_REC
    div cl
    mov ah, 3
    mul ah
    add ax, ffn_s_1st
    mov si, ax
    mov di, ffn_text + FFW_COLS
    movsw
    movsb
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    mov di, ffn_text + 2 * FFW_COLS
    call ffn_num
.r:
    mov si, ffn_text
    ret

; ffn_row - a line of the three: AL = its figure, BX = its record, DI = where (16)
ffn_row:
    push di
    push ax
    mov al, ' '
    mov cx, FFW_COLS
    rep stosb
    pop ax
    pop di
    mov cx, [bx]
    or cx, [bx + 2]
    jnz .is
    ret                         ; (nobody yet: an empty line)
.is:
    stosb
    inc di
    lea si, [bx + 4]
    mov cx, 3
.n:
    lodsb
    or al, al
    jnz .n1
    mov al, '-'                 ; (a score kept with no name)
.n1:
    stosb
    loop .n
    mov ax, [bx]
    mov dx, [bx + 2]
    add di, FFW_COLS - 5
; ffn_num - DX:AX in figures, ending before DI. Clobbers AX, BX, CX, DX, SI, DI
ffn_num:
    push di
    call ffe_fmt
    pop di
    sub di, cx
    rep movsb
    ret

; ffn_str - SI = bytes ended by 0 to DI; SI is left behind them
ffn_str:
    lodsb
    or al, al
    jz .r
    stosb
    jmp short ffn_str
.r:
    ret

; ffn_turn - attract's page has had its time (ffa_nextpg), and AL, the next, is the
; first again: CF = 1, the three come before it; 0, they have been, or there are none
ffn_turn:
    xor byte [ffn_pg], 1
    jz .r                       ; (CF = 0)
    push ax
    mov ax, [ffe_hs]
    or ax, [ffe_hs + 2]
    pop ax
    stc
    jnz .r
    mov byte [ffn_pg], 0
    clc
.r:
    ret

; -----------------------------------------------------------------------------
ffn_s_ball: db 'BALL   OVER', 0
            db 'BONUS', 0       ; (straight behind it: ffn_lines)
ffn_s_ent:  db 'ENTER INITIALS', 0
ffn_s_1st:  db '1ST2ND3RD'
ffn_ring:   db 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 <'
FFN_RING    equ $ - ffn_ring
ffn_abc:    db '1234567890', 0, 0, 0, 0, 'QWERTYUIOP', 0, 0, 0, 0 ; by make code, from KS_1
            db 'ASDFGHJKL', 0, 0, 0, 0, 0, 'ZXCVBNM'
FFN_NABC    equ $ - ffn_abc
%if KS_1 != 2 || KS_Z - KS_1 != FFN_NABC - 7 || KS_M - KS_1 != FFN_NABC - 1
 %error "ffn_abc is by make codes"
%endif
ffn_steps:  db KS_LSHIFT, KS_LEFT, KS_RSHIFT, KS_RIGHT, KS_SLASH
ffn_last:   db 'A  '            ; the last name given, whichever table's

; FFE_HSP: THE THREE BEST, the spine's to write before FFE_INIT and to read after the
; game - and the byte behind them, which it asks before it takes a letter for a key
ffe_hs:     times FFN_N * FFN_REC db 0
ffn_on:     db 0
%if ffn_on - ffe_hs != FFE_HSLEN
 %error "FFE_HSLEN is what the spine copies"
%endif
ffe_opt:    db 0                ; FFYO_*
ffe_balls:  dw 3                ; the balls a game has: a table's rules read it
%ifdef FF_TEST
ffn_auto:   db 0                ; the test engine counts and asks when its host writes 1
%endif
; (zeroed by a launch)
%macro FFN_STATE 0
ffn_done:   db 0                ; this game's score has been looked at
ffn_new:    db 0                ; ...and wants a name
ffn_pos:    db 0                ; the letter being chosen, 0 to 2
ffn_held:   db 0                ; a key that steps, held...
ffn_rep:    db 0                ; ...and the frames to its next step
ffn_ball:   db 0                ; the ball whose bonus it is
ffn_pg:     db 0                ; attract shows the three
            db 0
ffn_name:   dw 0                ; where the letters are
ffn_t:      dw 0                ; frames the entry still waits
ffn_t0:     dw 0                ; the step the count, or the wait, began at
ffn_k:      dw 0                ; the count's tick
ffn_mult:   dw 0
ffn_add:    dw 0                ; what a tick adds to the score
ffn_tot:    dw 0, 0             ; the bonus,
ffn_rem:    dw 0, 0             ; ...and what is not counted yet
ffn_font:   dw 0
ffn_text:   times 2 * FFW_COLS db 0
%endmacro
