; =============================================================================
; os8088 - apps/flipper/ffvsplit.inc - THE SPLIT PALETTE (FLIPPER-SPEC 111): a table
; whose two ends have 80 of the VGA's entries each and there are 80 for both.
; Included by ffvga.asm, over ffvpal.inc's groups, queue and window, whose words it
; uses: a table has the one kind of block or the other (FFBK_PAL).
;
; THE BANK of an end is its 80 colours, 240 bytes one after another (FFZB_LOW,
; FFZB_TOP). It is written in the first windows in which the view shows neither
; end; an image that shows an end has it whole, or is not shown yet (ffv_sflip).
; Only the runs of the end whose bank is in turn, and those that are everybody's.
; =============================================================================
FFV_ZART    equ 48              ; the bank's entries: 16 from here...
FFV_ZMOV    equ 192             ; ...and 64 from here
FFV_ZN      equ 80
FFV_ZROOM   equ 44              ; what of a bank may be left for the window an image
                                ; that shows it comes with

; ffv_zinit - AX = the block's place, ES its segment: the runs, and the low end's
; bank for what stands. Clobbers everything but DS, ES
ffv_zinit:
    mov [ffv_zbk], ax
    mov bx, ax
    mov cl, [es:bx + FFZB_NRUN]
    xor ch, ch
    lea si, [bx + FFZB_RUNS]
    mov di, ffv_zrn
    mov bx, ffv_zgw
    mov [ffv_prr], di
    mov [ffv_prg], bx
    jcxz .e
.r:
    push cx
    mov ax, [es:si + FFZR_SRC]
    mov [di + RN_SRC], ax
    mov [bx + PG_SRC], ax
    mov al, [es:si + FFZR_STEP]
    xor ah, ah
    mov [di + RN_STEP], ax
    mov al, [es:si + FFZR_TICKS]
    mov [di + RN_TICKS], ax
    mov [di + RN_NEXT], ax
    mov al, [es:si + FFZR_FR]
    mov ah, al
    mov [di + RN_LEFT], ax      ; (RN_N with it)
%if RN_N != RN_LEFT + 1
 %error "ffv_zinit writes RN_LEFT and RN_N together"
%endif
    mov ax, [es:si + FFZR_AT]   ; AL its entry, AH its colours
    add ah, FFV_PGC
    mov [bx + PG_AT], ax
%if PG_COST != PG_AT + 1
 %error "ffv_zinit writes PG_AT and PG_COST together"
%endif
    mov al, ah                  ; where in the straight code so many begin: six
    sub al, FFV_PGC             ; bytes a colour before its end (24 colours: before
                                ; ffv_unrolled)
    mov ah, 6
    mul ah
    neg ax
    add ax, ffv_unrolled + 96
    mov [bx + PG_CODE], ax
    mov ah, [es:si + FFZR_END]
    xor al, al
    mov [bx + PG_FL], ax        ; (not queued; and the byte after, whose it is)
    pop cx
    add si, FFZR_SIZE
    add di, RN_SIZE
    add bx, PG_SIZE
    loop .r
.e:
    mov [ffv_prge], bx
    mov al, FFZ_LOW
    call ffv_zend
    mov byte [ffv_zleft], 0     ; (the table's own palette has it)
    ret

; ffv_zend - AL = an end: its bank is to be written, from its first colour, and its
; runs are the ones that turn, from their first frames. What the other end's had in
; the window's queue is out of it. Clobbers AX, BX, CX, DX, SI, DI
ffv_zend:
    mov [ffv_zcur], al
    mov byte [ffv_zleft], FFV_ZN
    push es
    mov es, [ffv_dseg]
    mov bx, [ffv_zbk]
    mov cx, [es:bx + FFZB_LOW]
    cmp al, FFZ_LOW
    je .b
    mov cx, [es:bx + FFZB_TOP]
.b:
    mov [ffv_zsrc], cx
    pop es
    mov bx, [ffv_prg]           ; the runs awake
    mov si, [ffv_prr]
    xor dx, dx
    mov cx, 1
.r:
    cmp bx, [ffv_prge]
    jae .q
    mov ah, [bx + PG_FL + 1]
    or ah, ah
    jz .on
    cmp ah, al
    jne .n
    mov di, [si + RN_SRC]       ; (its first frame: what its bank has)
    mov [bx + PG_SRC], di
    mov ah, [si + RN_N]
    mov [si + RN_LEFT], ah
    mov di, [ffv_now]
    add di, [si + RN_TICKS]
    mov [si + RN_NEXT], di
.on:
    or dx, cx
.n:
    shl cx, 1
    add bx, PG_SIZE
    add si, RN_SIZE
    jmp short .r
.q:
    mov [ffv_pwant + FFPL_WAKE], dx
    mov cx, [ffv_now]
    mov [ffv_prx], cx           ; (each is looked at)
    mov si, [ffv_pwh]           ; the queue, less the other end's
    mov di, si
.p:
    cmp si, [ffv_pwt]
    je .pe
    mov bx, [ffv_pwq + si]
    mov ah, [bx + PG_FL + 1]
    or ah, ah
    jz .k
    and byte [bx + PG_FL], ~2   ; (nor its own: the bank has them)
    jmp short .pn
.k:
    mov [ffv_pwq + di], bx
    inc di
    inc di
    and di, 2 * FFV_PQ - 1
.pn:
    inc si
    inc si
    and si, 2 * FFV_PQ - 1
    jmp short .p
.pe:
    mov [ffv_pwt], di
    ret

; -----------------------------------------------------------------------------
; ffv_sflip - FFV_FLIP for a table with ends: [ffv_line] is the next image's view.
;   it shows neither end        the bank of the end it did not come from is begun:
;                               the windows of this image write it
;   it shows the end that is in, and little or nothing of its bank is left: shown
;   ...or its bank is not whole and the glass shows neither end: what is left of it
;                               is written now, where nobody sees it
;   else                        THE VIEW GIVES WAY: line 200 or 224 is shown for this
;                               image, and the bank goes in while it stands
; Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_sflip:
    mov ax, [ffv_line]
    call ffv_zwhich             ; AL = the end wanted (0: neither)
    or al, al
    jnz .end
    mov ax, [ffv_cur]           ; THE GAP. Come from an end: the other's bank
    call ffv_zwhich
    or al, al
    jz .show                    ; (in the gap already: it is under way, or done)
    xor al, FFZ_LOW | FFZ_TOP
    cmp al, [ffv_zcur]
    je .show
    call ffv_zend
.show:
    jmp ffv_start
.end:
    cmp al, [ffv_zcur]
    je .in
    call ffv_zend               ; (a jump, or a view that turned back)
    jmp short .gap
.in:
    mov cl, [ffv_zleft]
    or cl, cl
    jz .show
    cmp cl, FFV_ZROOM
    ja .gap
    test byte [ffv_zrow0], 1    ; (a box goes before the window's colours)
    jnz .now
    jmp short .show
.now:
    mov ax, [ffv_cur]           ; is the glass clear of both ends?
    call ffv_zwhich
    or al, al
    jnz .gap
    mov cl, FFV_ZN
    call ffv_zwr
    jmp short .show
.gap:
    push word [ffv_line]
    mov ax, FFZ_TOP1
    cmp ax, [ffv_line]
    ja .g
    mov ax, FFZ_LOW0 - 200
.g:
    mov [ffv_line], ax
    call ffv_start
    pop word [ffv_line]
    ret

; ffv_zwhich - AX = a view's top line -> AL = the end it shows, or 0
ffv_zwhich:
    cmp ax, FFZ_TOP1
    jb .top
    cmp ax, FFZ_LOW0 - 200
    ja .low
    xor al, al
    ret
.top:
    mov al, FFZ_TOP
    ret
.low:
    mov al, FFZ_LOW
    ret

; -----------------------------------------------------------------------------
; ffv_zwin - A BLANKING WINDOW's front: what is left of a bank, FFV_ZROOM colours of
; it at most, HOWEVER LATE THE WINDOW IS - nobody sees them while the view is in the
; gap, and an image that shows their end has been let through with them owed. CL =
; what the window has room for -> what it has left for the queue. Clobbers the rest
; but DS
; -----------------------------------------------------------------------------
ffv_zwin:
    push cx
    mov al, [ffv_zleft]
    push ax
    mov cl, FFV_ZROOM
    call ffv_zwr
    pop ax
    sub al, [ffv_zleft]         ; AL = what went, and the two ways to it
    add al, 2 * FFV_PGC
    pop cx
    sub cl, al
    jnc .r
    xor cl, cl
.r:
    ret

; ffv_zwr - CL colours of the bank, or what is left of it, to the DAC. Clobbers
; everything but DS
ffv_zwr:
    mov al, [ffv_zleft]
    cmp cl, al
    jbe .n
    mov cl, al
.n:
    mov dx, 3C8h
.l:
    or cl, cl
    jz .r
    mov al, FFV_ZN              ; AL = the colour it is at
    sub al, [ffv_zleft]
    mov ch, 16                  ; CH = how many in one go: to the art's end, sixteen,
    cmp al, 16                  ; what is asked
    jae .mov
    sub ch, al
    add al, FFV_ZART
    jmp short .at
.mov:
    add al, FFV_ZMOV - 16
.at:
    cmp ch, cl
    jbe .c
    mov ch, cl
.c:
    out dx, al
    sub cl, ch
    sub [ffv_zleft], ch
    mov al, 6
    mul ch
    mov di, ffv_unrolled + 96
    sub di, ax
    mov si, [ffv_zsrc]
    shr ax, 1
    add [ffv_zsrc], ax
    inc dx
    push ds
    mov ds, [ffv_dseg]
    call di
    pop ds
    dec dx
    jmp short .l
.r:
    ret

; ffv_zsync - the bank of the end [ffv_line] shows (in the gap, the one that is in)
; and every run as it stands, into [ffv_pal]: the whole DAC is written next.
; Clobbers everything but DS
ffv_zsync:
    push ds
    pop es
    mov ax, [ffv_line]
    call ffv_zwhich
    or al, al
    jnz .e
    mov al, [ffv_zcur]
.e:
    call ffv_zend
    mov byte [ffv_zleft], 0
    mov si, [ffv_zsrc]
    push ds
    mov ds, [ffv_dseg]
    mov di, ffv_pal + 3 * FFV_ZART
    mov cx, 24
    rep movsw
    mov di, ffv_pal + 3 * FFV_ZMOV
    mov cx, 96
    rep movsw
    pop ds
    mov bx, [ffv_prg]           ; (its own runs stand as the bank has them)
.g:
    cmp bx, [ffv_prge]
    jae .r
    cmp byte [bx + PG_FL + 1], 0
    jne .n
    call ffv_pg1
.n:
    add bx, PG_SIZE
    jmp short .g
.r:
    ret

; ffv_zpeek - [ffv_line] is what FFV_PEEK is to show, while the table comes in: the
; end it shows has its bank in first, and the view stands in the gap meanwhile.
; Clobbers everything but DS
ffv_zpeek:
    cmp byte [ffv_peeked], 0    ; (nothing shows yet, the DAC is black: the whole of
    je ffv_zsync                ; it is written next)
    mov ax, [ffv_line]
    call ffv_zwhich
    or al, al
    jz .r
    cmp al, [ffv_zcur]
    je .r
    call ffv_zend
    push word [ffv_line]
    mov word [ffv_line], FFZ_LOW0 - 200
    call ffv_start
    mov dx, 3DAh                ; until a retrace has begun after that: bounded
    mov cx, 0FFFFh
.o:
    in al, dx
    test al, 8
    loopnz .o
    mov cx, 0FFFFh
.i:
    in al, dx
    test al, 8
    loopz .i
    mov cl, FFV_ZN
    call ffv_zwr
    pop word [ffv_line]
.r:
    ret

%macro FFVSPLIT_VARS 0
    align 2, db 0
ffv_zbk:    dw 0                ; the block (0: the table has no ends)
ffv_zsrc:   dw 0                ; the next of the bank's colours, in [ffv_dseg]
ffv_zcur:   db 0                ; the end whose bank is in, or going in
ffv_zleft:  db 0                ; the colours of it still to write
ffv_zrow0:  db 0                ; FFV_BALLC's last answer (FFR_ROW0)
    align 2, db 0
ffv_zgw:    times FFZ_MAXRUN * PG_SIZE db 0 ; the runs, as a window reads them...
ffv_zrn:    times FFZ_MAXRUN * RN_SIZE db 0 ; ...and as they turn
%endmacro
