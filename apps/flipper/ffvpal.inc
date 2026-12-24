; =============================================================================
; os8088 - apps/flipper/ffvpal.inc - THE VGA'S PALETTE BY STATE (FLIPPER-SPEC
; 82): 640K's, whose whole look is what its cards have bought. Included by
; ffvga.asm; a table that has no such block (FFBK_PAL) keeps the cycles and
; lamps of FLIPPER-SPEC 54 and costs a compare a call.
;
; THE BLOCK (tools/ffk640.py pal_block) has, for each LOOK - mono, CGA, EGA, VGA,
; Turbo, BOOT, SCREEN SAVER four times, tilt - the 64 colours of the art, the
; displays' sixteen, every run's frames and what it stands at while its card is
; not in, and each lamp's colour on and off. THE ENGINE says, an image, which look,
; which runs are awake, how fast, and how lit each lamp is (FFPL_*).
;
; The 256 entries are GROUPS of 16 colours at most, a record each ([ffv_pgw]). A
; record says WHERE ITS COLOURS STAND NOW, in the block's own segment: a run's step
; is that moved on, another look every one of them set, and no colour is copied
; (FLIPPER-SPEC 89: each was, into [ffv_pal], for the window to read; that was
; most of 8k clocks an image). Only what is worked out has a place of its own there,
; [ffv_pst]: the lamps, and the second ball's sixteen, whose frames are elsewhere.
; A group that changed joins the QUEUE a blanking window writes from, first come
; first served, once each: so no window is spent looking for what is owed, and none
; waits for ever behind those that are due in every image. The ball's goes first:
; swapped, it is in its own colours in the image it appears. THE LAMPS have a queue
; before it: a lamp or two that changed are made at once, a whole look's FFV_PN
; groups an image.
; A card put in turns the table's colours over in some seven images.
; =============================================================================
FFV_PN      equ 4               ; the lamps' groups made an image
FFV_PLN     equ 6               ; ...and lamps made one by one
FFV_PBUD    equ 48              ; colours a window, at 115 clocks each: with the way
FFV_PGC     equ 2               ; to it (1.0k at a present) some 6.8k of the blank's
                                ; 7.4k. A group costs two more
FFV_PLAT    equ 60              ; PIT counts that are no lateness: the engine's sum
FFV_PCNT    equ 29              ; ...and a colour's
FFV_PQ      equ 64              ; the queue's places: more than there are groups
FFV_PMQ     equ 16              ; ...and the lamps': the same
FFV_NRUN    equ 13
FFV_NLQ     equ 98              ; lamps' entries, from 158
FFV_LAMP0   equ 158
FFV_NLG     equ 15              ; their groups
FFV_PGN     equ FFV_NLG + FFV_NRUN + 1 + 8 + 1
; a look's record: words, places in the block's segment
PL_ART      equ 0
PL_LED      equ 2
PL_RUNS     equ 4               ; FFV_NRUN x (word frames, byte how many, byte
                                ; ticks each; bit 7 of how many: each is the last
                                ; turned by one, the colours twice over)
PL_BEFORE   equ 6               ; the runs' colours asleep, one after another
PL_ON       equ 8
PL_OFF      equ 10
PL_SMOOTH   equ 12              ; byte: colours between on and off are shown
PL_BALL     equ 13              ; byte: the row of the ball's programs
PL_SIZE     equ 14
; the block: a word, the ball's programs; a word, those of the second ball, in
; its own segment (FFL_BALL1); a word, room for the lamps' colours and then the
; second ball's (FFV_PST); then the looks
PB_LOOKS    equ 6
FFV_PST     equ 3 * FFV_NLQ + 48
; a ball's programs: 4 heats x 4 rows of 8 bytes
BP_IDLE     equ 0               ; words: 48 bytes a frame
BP_FLARE    equ 2
BP_NIDLE    equ 4               ; bytes: frames, ticks a frame
BP_NFLARE   equ 5
BP_TIDLE    equ 6
BP_TFLARE   equ 7
BP_SIZE     equ 8
; a group's record, as a window reads it
PG_AT       equ 0               ; byte: its first entry
PG_COST     equ 1               ; byte: its colours and FFV_PGC
PG_SRC      equ 2               ; word: its colours, in [ffv_dseg]
PG_CODE     equ 4               ; word: where in the straight code its bytes begin
PG_FL       equ 6               ; byte: 1 in the lamps' queue, 2 in the window's
PG_SIZE     equ 8
; a run that turns, ours
RN_NEXT     equ 0               ; words: the tick of its next step...
RN_TICKS    equ 2               ; ...the ticks from one to the next...
RN_SRC      equ 4               ; ...its first frame's colours...
RN_STEP     equ 6               ; ...and from a frame's to the next's
RN_LEFT     equ 8               ; bytes: steps to its first frame again...
RN_N        equ 9               ; ...of so many
RN_SIZE     equ 10

; ffv_pinit - the block found: [ffv_pbk] (0: the table has none). Clobbers AX,
; BX, CX, DI, ES
    FFV_ONCE
ffv_pinit:
    xor bx, bx
    mov [ffv_pbk], bx
    mov [ffv_zbk], bx
    mov [ffv_zleft], bl
    mov [ffv_zwl], bx
    mov [ffv_zwt], bx
    mov [ffv_zway], bl
    mov bx, [ffv_fj + FFJ_FLS]
    or bx, bx
    jz .r
    mov bx, [ffv_fj + bx + FFBK_PAL]
    mov [ffv_pbk], bx
    or bx, bx
    jnz .some
.r:
    ret
.some:
    push ds
    pop es
    xor ax, ax
    mov di, ffv_p0
    mov cx, (ffv_p1 - ffv_p0) / 2
    rep stosw
    mov byte [ffv_pwant + FFPL_LOOK], 0FFh
    mov es, [ffv_cseg]
    mov ax, bx
    cmp bx, 0FFFFh              ; (THE OTHER KIND, a table with two ends:
    jne .state                  ; ffvsplit.inc)
    mov [ffv_zbk], bx
    jmp ffv_zinit
.state:
    mov word [ffv_cvb], 0       ; (what runs this kind is where a cover's map would be)
    mov word [ffv_prr], ffv_prn ; (ffv_pruns' runs: their records, their groups)
    mov word [ffv_prg], ffv_pgw + PG_SIZE * FFV_NLG
    mov word [ffv_prge], ffv_pgw + PG_SIZE * (FFV_NLG + FFV_NRUN)
    mov ax, [es:bx + 4]
    mov [ffv_pst], ax
    mov bx, ffv_pgw
.f:
    mov byte [bx + PG_FL], 0
    add bx, PG_SIZE
    cmp bx, ffv_pgw + FFV_PGN * PG_SIZE
    jb .f
    mov bx, ffv_pgw             ; the lamps' groups: their part of it
    mov cx, FFV_NLG
.l:
    mov al, [bx + PG_AT]
    sub al, FFV_LAMP0
    mov ah, 3
    mul ah
    add ax, [ffv_pst]
    mov [bx + PG_SRC], ax
    add bx, PG_SIZE
    loop .l
    ret
    FFV_STAY

; ffv_pask - lamps' group BX (a record) is to be made; ffv_powe - group BX is to be
; written. Once each. Keep every register
    FFV_STATE
ffv_pask:
    test byte [bx + PG_FL], 1
    jnz .r
    or byte [bx + PG_FL], 1
    push di
    mov di, [ffv_pmt]
    mov [ffv_pmq + di], bx
    inc di
    inc di
    and di, 2 * FFV_PMQ - 1
    mov [ffv_pmt], di
    pop di
.r:
    ret
    FFV_STAY
ffv_powe:
    test byte [bx + PG_FL], 2
    jnz .r
    or byte [bx + PG_FL], 2
    push di
    mov di, [ffv_pwt]
    mov [ffv_pwq + di], bx
    inc di
    inc di
    and di, 2 * FFV_PQ - 1
    mov [ffv_pwt], di
    pop di
.r:
    ret

; ffv_psync - the colours as they stand, into [ffv_pal]: before the whole DAC is
; written (FFV_SHOW). Clobbers everything but DS
ffv_psync:
    cmp word [ffv_pbk], 0
    je .none
    cmp word [ffv_zbk], 0
    je .st
    jmp ffv_zsync
.st:
    jmp ffv_psst
.none:
    ret
    FFV_STATE
ffv_psst:
    cmp byte [ffv_pwant + FFPL_LOOK], 0FFh
    je .r                       ; (no look yet: the table's own)
    push ds
    pop es
    mov bx, ffv_pgw
.g:
    call ffv_pg1
    add bx, PG_SIZE
    cmp bx, ffv_pgw + FFV_PGN * PG_SIZE
    jb .g
.r:
    ret
    FFV_STAY
ffv_pg1:                        ; one group, BX its record; ES = DS. Keeps BX
    mov al, [bx + PG_AT]
    mov ah, 3
    mul ah
    mov di, ax
    add di, ffv_pal
    mov al, [bx + PG_COST]
    sub al, FFV_PGC
    mov ah, 3
    mul ah
    mov cx, ax
    mov si, [bx + PG_SRC]
    push ds
    mov ds, [ffv_cseg]
    rep movsb
    pop ds
    ret

; -----------------------------------------------------------------------------
; ffv_pset - FFV_PAL with AL = FFVP_LOOK: ES:SI = what the engine wants
; (FFPL_*); a table with ends: ffv_zset. Before the sync, once an image. Clobbers everything but DS
; -----------------------------------------------------------------------------
    FFV_STATE
ffv_pset:
    mov al, [es:si + FFPL_NEW]
    and al, FFPL_BUSY
    mov [ffv_pbusy], al
    mov al, [es:si + FFPL_LOOK]
    cmp al, [ffv_pwant + FFPL_LOOK]
    je .look
..@ffv_t_look:
    mov [ffv_pwant + FFPL_LOOK], al
    push es                     ; ANOTHER LOOK: its record here, and every
    push si                     ; group's colours are other ones, the art first
    push ds
    pop es
    mov ah, PL_SIZE
    mul ah
    mov si, ax
    add si, [ffv_pbk]
    add si, PB_LOOKS
    mov di, ffv_plk
    mov cx, PL_SIZE / 2
    push ds
    mov ds, [ffv_dseg]
    rep movsw
    pop ds
    mov bx, ffv_pgw + PG_SIZE * (FFV_NLG + FFV_NRUN + 1)
    mov cx, 8
    mov ax, [ffv_plk + PL_ART]
.a:
    mov [bx + PG_SRC], ax       ; (eight colours each, from entry 0)
    call ffv_powe
    add ax, 24
    add bx, PG_SIZE
    loop .a
    mov ax, [ffv_plk + PL_LED]
    mov [bx + PG_SRC], ax
    call ffv_powe
    mov bx, ffv_pgw
    mov cx, FFV_NLG
.b:
    call ffv_pask
    add bx, PG_SIZE
    loop .b
    mov dx, 0FFFFh              ; (every run)
    mov byte [ffv_pper], 1
    call ffv_prset
    pop si
    pop es
    mov ax, [ffv_now]           ; (the ball's own at once)
    mov [ffv_pbn], ax
.look:
    mov ax, [es:si + FFPL_HIT]  ; (and FFPL_HEAT)
    mov [ffv_pwant + FFPL_HIT], ax
    mov al, [es:si + FFPL_HOLD]
    mov [ffv_pwant + FFPL_HOLD], al
    test byte [es:si + FFPL_NEW], FFPL_NRUN
    jz .nrun
    xor bx, bx                  ; THE RUNS that wake or go to sleep, and all
.sp:                            ; their speeds
    mov al, [es:si + bx + FFPL_MUL]
    mov [ffv_pwant + FFPL_MUL + bx], al
    inc bx
    cmp bl, FFV_NRUN
    jb .sp
    mov byte [ffv_pper], 1
    mov ax, [es:si + FFPL_WAKE]
    mov dx, ax
    xchg ax, [ffv_pwant + FFPL_WAKE]
    xor dx, ax
    push es
    push si
    call ffv_prset
    pop si
    pop es
.nrun:
    test byte [es:si + FFPL_NEW], FFPL_NLAMP
    jz .step
    mov byte [ffv_pcnt], FFV_PLN
    add si, FFPL_Q              ; THE LAMPS, against what was wanted, two at a time
    mov di, ffv_pwant + FFPL_Q
    mov cx, FFV_NLQ / 2
    push ds
    push es
    pop ds
    pop es                      ; (DS the engine's, ES ours)
.lq:
    repe cmpsw
    je .lqe
    mov ax, [si - 2]
    mov bx, ax
    xor ax, [es:di - 2]         ; (AL, AH: which of the two)
    mov [es:di - 2], bx
    push es
    pop ds
    or al, al
    jz .l2
    push ax
    mov bx, di
    sub bx, ffv_pwant + FFPL_Q + 2
    call ffv_plamp
    pop ax
.l2:
    or ah, ah
    jz .l4
    mov bx, di
    sub bx, ffv_pwant + FFPL_Q + 1
    call ffv_plamp
.l4:
    mov ds, [ffv_peng]
    or cx, cx
    jnz .lq
.lqe:
    push es
    pop ds
.step:
    cmp byte [ffv_pper], 0
    je .st1
    mov byte [ffv_pper], 0
    call ffv_pspeed
.st1:
    mov byte [ffv_pcnt], 1
    cmp byte [ffv_pbusy], 0
    jne .m
    cmp byte [ffv_pwant + FFPL_HOLD], 0
    jne .make
    call ffv_pown
.make:                          ; the lamps' queue, FFV_PN of its groups
    mov byte [ffv_pcnt], FFV_PN
.m:
    mov di, [ffv_pmh]
    cmp di, [ffv_pmt]
    je .r
    mov bx, [ffv_pmq + di]
    inc di
    inc di
    and di, 2 * FFV_PMQ - 1
    mov [ffv_pmh], di
    and byte [bx + PG_FL], ~1
    call ffv_powe
    mov cl, [bx + PG_COST]
    sub cl, FFV_PGC
    xor ch, ch
    mov bl, [bx + PG_AT]
    xor bh, bh
    sub bx, FFV_LAMP0
.ml:
    call ffv_plone
    inc bx
    loop .ml
    dec byte [ffv_pcnt]
    jnz .m
.r:
    ret

; ffv_plamp - lamp BX (0..) is to show another light, [ffv_pwant] has it: made now,
; the first [ffv_pcnt] of an image, or its group asked for. Keeps CX, SI, DI
ffv_plamp:
    push cx
    mov dl, [ffv_pgl + bx]      ; its group
    xor dh, dh
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, ffv_pgw
    xchg bx, dx
    test byte [bx + PG_FL], 1   ; (asked for already: it will be made)
    jnz .r
    cmp byte [ffv_pcnt], 0
    je .ask
    dec byte [ffv_pcnt]
    call ffv_powe
    mov bx, dx
    push si
    push di
    push es
    call ffv_plone
    pop es
    pop di
    pop si
.r:
    pop cx
    ret
.ask:
    call ffv_pask
    pop cx
    ret

; ffv_plone - lamp BX's colour, as [ffv_pwant] has its light, into [ffv_pst].
; Keeps BX and CX; clobbers the rest but DS
ffv_plone:
    mov es, [ffv_dseg]
    mov si, bx
    shl si, 1
    add si, bx                  ; SI = its three bytes, in either list
    mov di, si
    add di, [ffv_pst]
    mov al, [ffv_pwant + FFPL_Q + bx]
    cmp byte [ffv_plk + PL_SMOOTH], 0
    jne .sm
    cmp al, FFPL_LIT / 2        ; (four or sixteen colours have no half)
    mov al, 0
    jb .sm
    mov al, FFPL_LIT
.sm:
    or al, al
    jz .off
    cmp al, FFPL_LIT
    jb .mix
    ja .white
    add si, [ffv_plk + PL_ON]
    jmp short .flat
.off:
    add si, [ffv_plk + PL_OFF]
.flat:
    push ds
    push es
    pop ds
    movsw
    movsb
    pop ds
    ret
.white:                         ; past lit: halfway to white
    push cx
    mov cx, 3
    add si, [ffv_plk + PL_ON]
.wh:
    mov al, [es:si]
    inc si
    add al, 63
    shr al, 1
    stosb
    loop .wh
    pop cx
    ret
.mix:                           ; off + (on - off) x AL / FFPL_LIT
    push cx
    push bx
    mov dl, al
    mov bx, [ffv_plk + PL_OFF]
    sub bx, [ffv_plk + PL_ON]
    add si, [ffv_plk + PL_ON]
    mov cx, 3
.mx:
    mov dh, [es:bx + si]
    mov al, [es:si]
    inc si
    sub al, dh
    imul dl
%if FFPL_LIT != 16
 %error "ffv_plone: a lamp's light is in sixteenths"
%endif
    sar ax, 1
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add al, dh
    stosb
    loop .mx
    pop bx
    pop cx
    ret

; ffv_prset - the runs of DX's bits take up their colours, by the look and
; whether they are awake: the frame a run was at, if this look has it. Clobbers
; everything but DS
ffv_prset:
    mov es, [ffv_dseg]
    mov si, [ffv_plk + PL_RUNS]
    mov di, ffv_prn
    mov bx, ffv_pgw + PG_SIZE * FFV_NLG
    mov cx, 1                   ; its bit
    mov bp, ffv_pra
.r:
    shr dx, 1
    jnc .n
    push dx
    test [ffv_pwant + FFPL_WAKE], cx
    jnz .awake
    mov al, [ds:bp]             ; asleep: its one frame
    xor ah, ah
    add ax, [ffv_plk + PL_BEFORE]
    jmp short .put
.awake:
    mov dl, [bx + PG_COST]
    sub dl, FFV_PGC
    mov al, 3
    mul dl
    mov dx, ax                  ; DX = a frame's bytes
    mov ax, [es:si]             ; AX = its first frame's place
    mov [di + RN_STEP], dx
    push cx
    mov ch, [es:si + 2]
    test ch, 80h
    jz .st
    and ch, 7Fh
    add ax, dx                  ; TURNED: its colours are there twice over, so
    mov word [di + RN_STEP], -3 ; the first frame is the second copy, and from
.st:                            ; there one colour back a step
    mov [di + RN_SRC], ax
    mov cl, [di + RN_N]         ; the frame it is at
    sub cl, [di + RN_LEFT]
    mov [di + RN_N], ch
    cmp cl, ch
    jb .f
    xor cl, cl
.f:
    sub ch, cl
    mov [di + RN_LEFT], ch
    mov ax, [di + RN_NEXT]      ; (asleep so long that the clock has come round:
    sub ax, [ffv_now]           ; its time is now)
    add ax, 64
    cmp ax, 64 + 256
    jb .on
    mov ax, [ffv_now]
    mov [di + RN_NEXT], ax
.on:
    mov al, cl
    xor ah, ah
    imul word [di + RN_STEP]
    add ax, [di + RN_SRC]
    pop cx
.put:
    mov [bx + PG_SRC], ax
    call ffv_powe
    pop dx
.n:
    inc bp
    add si, 4
    add di, RN_SIZE
    add bx, PG_SIZE
    shl cx, 1
    cmp cx, 1 << FFV_NRUN
    jb .r
    ret

; ffv_pspeed - each run's ticks a step: the look's, by the engine's sixteenths.
; Clobbers AX, BX, CX, SI, DI, ES
ffv_pspeed:
    mov es, [ffv_dseg]
    mov si, [ffv_plk + PL_RUNS]
    mov di, ffv_prn
    xor bx, bx
.r:
    mov al, [es:si + 3]
    mul byte [ffv_pwant + FFPL_MUL + bx]
    add ax, 8
    mov cl, 4
    shr ax, cl
    jnz .o
    inc ax
.o:
    mov [di + RN_TICKS], ax
    add si, 4
    add di, RN_SIZE
    inc bx
    cmp bl, FFV_NRUN
    jb .r
    mov ax, [ffv_now]           ; (and each is looked at)
    mov [ffv_prx], ax
    ret
    FFV_STAY

; ffv_pruns - the runs that are awake and whose time has come are a step on.
; (ffv_pown - the ball's own too, a table's by state.) Clobbers AX, BX, CX, DX, SI, DI, BP, ES
ffv_pruns:
    mov bp, [ffv_now]           ; (none is due before [ffv_prx])
    mov ax, bp
    sub ax, [ffv_prx]
    js .r0
    mov dx, [ffv_pwant + FFPL_WAKE]
    mov cx, 7FFFh               ; CX = the soonest, as ticks from now
    mov si, [ffv_prr]
    mov bx, [ffv_prg]
.r:
    shr dx, 1
    jnc .n
    mov ax, [si + RN_NEXT]
    sub ax, bp                  ; AX = ticks to its next
    jg .soon
    cmp ax, -64                 ; (far behind: from now)
    jg .t
    xor ax, ax
.t:
    mov di, [bx + PG_SRC]
.st:                            ; A STEP FOR EACH THAT IS DUE: images were full,
    dec byte [si + RN_LEFT]     ; and its pace is time's
    jz .top
    add di, [si + RN_STEP]
.p:
    add ax, [si + RN_TICKS]
    or ax, ax
    jle .st
    mov [bx + PG_SRC], di
    mov di, ax
    add di, bp
    mov [si + RN_NEXT], di
    call ffv_powe
.soon:
    cmp ax, cx
    jge .n
    mov cx, ax
.n:
    add si, RN_SIZE
    add bx, PG_SIZE
    cmp bx, [ffv_prge]
    jb .r
    add cx, bp
    mov [ffv_prx], cx
.r0:
    ret
.top:                           ; (its first frame again)
    push ax
    mov al, [si + RN_N]
    mov [si + RN_LEFT], al
    pop ax
    mov di, [si + RN_SRC]
    jmp short .p

    FFV_STATE
ffv_pown:
    mov bp, [ffv_now]
    ; THE BALL: struck, its flare once from its first frame; else its idle ones
    mov al, [ffv_pwant + FFPL_HIT]
    cmp al, [ffv_phit]
    je .nh
    mov [ffv_phit], al
    mov byte [ffv_pbf], 1       ; (in its flare: frame 0, now)
    mov byte [ffv_pbp], 0FFh
    mov [ffv_pbn], bp
.nh:
    mov ax, bp
    sub ax, [ffv_pbn]
    jns .bd
    jmp ffv_pruns
.bd:
    call ffv_pbrec              ; ES:DI = its program
    mov al, [ffv_pbp]
    inc al
    cmp byte [ffv_pbf], 0
    je .idle
    cmp al, [es:di + BP_NFLARE]
    jb .fl
    mov byte [ffv_pbf], 0
    xor al, al
.idle:
    cmp al, [es:di + BP_NIDLE]
    jb .i1
    xor al, al
.i1:
    mov ah, [es:di + BP_TIDLE]
    mov si, [es:di + BP_IDLE]
    jmp short .set
.fl:
    mov ah, [es:di + BP_TFLARE]
    mov si, [es:di + BP_FLARE]
.set:
    mov [ffv_pbp], al
    xchg al, ah
    xor cx, cx
    mov cl, ah
    xor ah, ah
    add ax, bp
    mov [ffv_pbn], ax
    mov byte [ffv_pbo], 1       ; (written first)
    mov al, 48
    mul cl
    add si, ax                  ; SI = the frame's sixteen colours
    cmp byte [ffv_skin], 0
    je .one
    mov di, [ffv_pst]           ; (the second ball's: to where a window reads)
    add di, 3 * FFV_NLQ
    push di
    mov cx, es
    mov es, [ffv_dseg]
    push ds
    mov ds, cx
    mov cx, 24
    rep movsw
    pop ds
    pop si
.one:
    mov [ffv_pgw + PG_SIZE * (FFV_NLG + FFV_NRUN) + PG_SRC], si
    jmp ffv_pruns

; ffv_pbrec - ES:DI = the ball's program: by its heat, and the look's row.
; Clobbers AX, BX
ffv_pbrec:
    mov al, [ffv_pwant + FFPL_HEAT]
    shl al, 1
    shl al, 1
    add al, [ffv_plk + PL_BALL]
    xor ah, ah
    mov di, ax
    shl di, 1
    shl di, 1
    shl di, 1
    mov es, [ffv_dseg]
    mov bx, [ffv_pbk]
    cmp byte [ffv_skin], 0
    je .one
    add di, [es:bx + 2]
    mov es, [ffv_bseg]
    ret
.one:
    add di, [es:bx]
    ret
    FFV_STAY

; -----------------------------------------------------------------------------
; ffv_pwin - a blanking window: the ball's colours if they are owed, then the
; queue's groups in their order, as many as it takes. AL, AH, CL, DX are FFV_PAL's.
; Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_pwin:
    or al, al
    jnz .nt
    xor ch, ch
    add [ffv_now], cx
.nt:
    mov cl, FFV_PBUD            ; CL = the colours there is room for yet: fewer
    cmp dx, FFV_PLAT            ; when the window comes late in the blank (DX, the
    jbe .in                     ; engine's: PIT counts)
    mov ax, dx
    mov dl, FFV_PCNT
    cmp ax, FFV_PBUD * FFV_PCNT
    jae .late
    div dl
    sub cl, al
.in:
    cmp byte [ffv_zleft], 0
    jne .bank
.q:
    mov di, [ffv_pwh]
    cmp di, [ffv_pwt]
    jne .some
    cmp byte [ffv_pbo], 0
    jne .some
.r:
    ret
.late:
    cmp byte [ffv_zleft], 0
    je .r
    xor cl, cl
.bank:                          ; (AN END'S BANK, first and whatever the hour)
    call ffv_zwin
    cmp byte [ffv_zleft], 0     ; (what changed since it was put together is written
    jne .r                      ; over it, not under)
    jmp short .q
.some:
    mov dx, 3C8h
    push ds
    pop es
    push ds
    mov ds, [ffv_cseg]          ; DS = the colours', ES = ours
    cmp byte [es:ffv_pbo], 0
    je .g
    cmp cl, 16 + FFV_PGC
    jb .d
    mov byte [es:ffv_pbo], 0
    mov bx, ffv_pgw + PG_SIZE * (FFV_NLG + FFV_NRUN)
    sub cl, 16 + FFV_PGC
    jmp short .out
.g:
    cmp di, [es:ffv_pwt]
    je .d
    mov bx, [es:ffv_pwq + di]
    sub cl, [es:bx + PG_COST]
    jc .d                       ; (no room: it is the next window's first)
    and byte [es:bx + PG_FL], ~2
    inc di
    inc di
    and di, 2 * FFV_PQ - 1
.out:                           ; the group of record BX to the DAC
    mov al, [es:bx + PG_AT]
    out dx, al
    inc dx
    mov si, [es:bx + PG_SRC]
    call [es:bx + PG_CODE]
    dec dx
    jmp short .g
.d:
    pop ds
    mov [ffv_pwh], di
    ret

%macro FFV_PGWS 0-*
%rep %0 / 2
    db %1, %2 + FFV_PGC
    dw 0, ffv_unrolled + 2 * (48 - 3 * %2), 0
%rotate 2
%endrep
%if %0 / 2 != FFV_PGN
 %error "ffv_pgw: a record for each group"
%endif
%endmacro
; the groups: first entry, colours. The lamps, the runs, the ball, the art, the
; displays
%define FFV_PGROUPS 158, 8, 166, 8, 174, 8, 182, 1, 183, 8, 191, 4, 195, 5, 200, 8, 208, 7, \
    215, 5, 220, 8, 228, 6, 234, 8, 242, 7, 249, 7, \
    96, 6, 102, 6, 108, 6, 114, 4, 118, 4, 122, 4, 126, 5, 131, 3, 134, 6, \
    140, 3, 143, 6, 149, 6, 155, 3, \
    64, 16, \
    0, 8, 8, 8, 16, 8, 24, 8, 32, 8, 40, 8, 48, 8, 56, 8, \
    80, 16
    FFV_STATE
    align 2, db 0
ffv_pgw:    FFV_PGWS FFV_PGROUPS

; each run's bytes into PL_BEFORE's
ffv_pra:
    db 0, 18, 36, 54, 66, 78, 90, 105, 114, 132, 141, 159, 177
; each lamp's group
ffv_pgl:
    times 8 db 0
    times 8 db 1
    times 8 db 2
    db 3
    times 8 db 4
    times 4 db 5
    times 5 db 6
    times 8 db 7
    times 7 db 8
    times 5 db 9
    times 8 db 10
    times 6 db 11
    times 8 db 12
    times 7 db 13
    times 7 db 14
%if $ - ffv_pgl != FFV_NLQ
 %error "ffv_pgl: a group for each lamp"
%endif
    align 2, db 0
ffv_plk:    times PL_SIZE db 0  ; the look's record
ffv_prn:    times FFV_NRUN * RN_SIZE db 0 ; the runs (RN_*)
ffv_pmh:    dw 0                ; the lamps' groups to be made: the queue's head,
ffv_pmt:    dw 0                ; its tail, and its places
ffv_pmq:    times FFV_PMQ dw 0  ; (each its record's place)
    FFV_STAY

%macro FFVPAL_VARS 0
    align 2, db 0
ffv_pbk:    dw 0                ; the block, in [ffv_dseg] (0: none)
ffv_peng:   dw 0                ; the engine's segment
ffv_p0:
ffv_pwant:  times FFPL_SIZE db 0 ; what the engine last asked for
    align 2, db 0
ffv_pbn:    dw 0                ; the ball's next step
ffv_prx:    dw 0                ; the tick the first of them is due at
ffv_prr:    dw 0                ; ffv_pruns': the runs, their groups, the last's end
ffv_prg:    dw 0
ffv_prge:   dw 0
ffv_pst:    dw 0                ; the lamps' colours, in [ffv_dseg]
ffv_pwh:    dw 0                ; the groups to be written: the queue's head, its
ffv_pwt:    dw 0                ; tail (and ffv_pwq, its places)
ffv_pbo:    dw 0                ; the ball's are to be written
ffv_pwq:    times FFV_PQ dw 0   ; (each its record's place)
ffv_pper:   db 0
ffv_pcnt:   db 0
ffv_pbusy:  db 0
ffv_phit:   db 0
ffv_pbf:    db 0                ; the ball is in its flare
ffv_pbp:    db 0                ; its frame
ffv_skin:   db 0                ; which ball (0: the first)
    align 2, db 0
ffv_p1:
%endmacro
