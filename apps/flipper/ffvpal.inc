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
; The 256 entries are GROUPS of 16 colours at most ([ffv_pgt]). A group is first
; COMPUTED into [ffv_pal] - in the engine's time: a run whose step is due, and of
; the rest FFV_PN an image - and then WRITTEN in a blanking window. Both are QUEUES,
; first come first served, a group in each once: so no window is spent looking for
; what is owed (that was 1.8k clocks of the blank's 7.4k, and its last colours came
; after it), and none waits for ever behind those that are due in every image (with
; Turbo in, the runs filled the windows and the art stayed the last look's). A
; group made again while it waits is written as it then is. The ball's goes first:
; swapped, it is in its own colours in the image it appears.
; A card put in turns the table's colours over in some seven images.
; =============================================================================
FFV_PN      equ 4               ; groups computed an image, the runs' beside
FFV_PBUD    equ 48              ; colours a window, at 115 clocks each: with the way
FFV_PGC     equ 2               ; to it (1.0k at a present) some 6.8k of the blank's
                                ; 7.4k. A group costs two more
FFV_PLAT    equ 60              ; PIT counts that are no lateness: the engine's sum
FFV_PCNT    equ 29              ; ...and a colour's
FFV_PQ      equ 64              ; a queue's places: more than there are groups
FFV_NRUN    equ 13
FFV_NLQ     equ 98              ; lamps' entries, from 158
FFV_LAMP0   equ 158
FFV_PGN     equ 15 + FFV_NRUN + 1 + 8 + 1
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
; its own segment (FFL_BALL1); then the looks
; a ball's programs: 4 heats x 4 rows of 8 bytes
BP_IDLE     equ 0               ; words: 48 bytes a frame
BP_FLARE    equ 2
BP_NIDLE    equ 4               ; bytes: frames, ticks a frame
BP_NFLARE   equ 5
BP_TIDLE    equ 6
BP_TFLARE   equ 7
BP_SIZE     equ 8

; ffv_pinit - the block found: [ffv_pbk] (0: the table has none). Clobbers AX,
; BX, CX, DI, ES
ffv_pinit:
    mov word [ffv_pbk], 0
    mov bx, [ffv_fj + FFJ_FLS]
    or bx, bx
    jz .r
    mov bx, [ffv_fj + bx + FFBK_PAL]
    mov [ffv_pbk], bx
    push ds
    pop es
    xor ax, ax
    mov di, ffv_p0
    mov cx, (ffv_p1 - ffv_p0) / 2
    rep stosw
    mov byte [ffv_pwant + FFPL_LOOK], 0FFh
.r:
    ret

; ffv_pask - group BL is to be made; ffv_powe - it is made, and to be written.
; Once each. Keep every register
ffv_pask:
    test byte [ffv_pgf + bx], 1
    jnz .r
    or byte [ffv_pgf + bx], 1
    push di
    mov di, [ffv_pmt]
    mov [ffv_pmq + di], bl
    inc di
    and di, FFV_PQ - 1
    mov [ffv_pmt], di
    pop di
.r:
    ret
ffv_powe:
    test byte [ffv_pgf + bx], 2
    jnz .r
    or byte [ffv_pgf + bx], 2
    push di
    push bx
    shl bx, 1                   ; (its record, as the window reads it)
    shl bx, 1
    shl bx, 1
    add bx, ffv_pgw
    mov di, [ffv_pwt]
    mov [ffv_pwq + di], bx
    inc di
    inc di
    and di, 2 * FFV_PQ - 1
    mov [ffv_pwt], di
    pop bx
    pop di
.r:
    ret

; -----------------------------------------------------------------------------
; ffv_pset - FFV_PAL with AL = FFVP_LOOK: ES:SI = what the engine wants
; (FFPL_*). Before the sync, once an image. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_pset:
    cmp word [ffv_pbk], 0
    jne .go
    ret
.go:
    mov al, [es:si + FFPL_LOOK]
    cmp al, [ffv_pwant + FFPL_LOOK]
    je .look
..@ffv_t_look:
    mov [ffv_pwant + FFPL_LOOK], al
    push es                     ; ANOTHER LOOK: its record here, and every group
    push si                     ; to be made again, the art first
    push ds
    pop es
    mov ah, PL_SIZE
    mul ah
    mov si, ax
    add si, [ffv_pbk]
    add si, 4
    mov di, ffv_plk
    mov cx, PL_SIZE / 2
    push ds
    mov ds, [ffv_dseg]
    rep movsw
    pop ds
    mov bx, 15 + FFV_NRUN + 1
.a:
    call ffv_pask
    inc bx
    cmp bl, FFV_PGN
    jb .a
    xor bx, bx
.b:
    call ffv_pask
    inc bx
    cmp bl, 15 + FFV_NRUN
    jb .b
    pop si
    pop es
    mov ax, [ffv_now]           ; (the ball's own at once)
    mov [ffv_pbn], ax
    mov byte [ffv_pper], 1
.look:
    mov ax, [es:si + FFPL_HIT]  ; (and FFPL_HEAT)
    mov [ffv_pwant + FFPL_HIT], ax
    mov al, [es:si + FFPL_HOLD]
    mov [ffv_pwant + FFPL_HOLD], al
    mov al, [es:si + FFPL_NEW]
    and al, FFPL_BUSY
    mov [ffv_pbusy], al
    test byte [es:si + FFPL_NEW], FFPL_NRUN
    jz .nrun
    mov ax, [es:si + FFPL_WAKE] ; THE RUNS that wake or go to sleep, and all
    mov dx, ax                  ; their speeds
    xchg ax, [ffv_pwant + FFPL_WAKE]
    xor dx, ax
    mov bx, 15
.wk:
    shr dx, 1
    jnc .w1
    call ffv_pask
.w1:
    inc bx
    or dx, dx
    jnz .wk
    xor bx, bx
.sp:
    mov al, [es:si + bx + FFPL_MUL]
    mov [ffv_pwant + FFPL_MUL + bx], al
    inc bx
    cmp bl, FFV_NRUN
    jb .sp
    mov byte [ffv_pper], 1
.nrun:
    test byte [es:si + FFPL_NEW], FFPL_NLAMP
    jz .step
    add si, FFPL_Q              ; THE LAMPS, against what was wanted: each that
    mov di, ffv_pwant + FFPL_Q  ; differs, its group
    mov cx, FFV_NLQ
    push ds
    push es
    pop ds
    pop es                      ; (DS the engine's, ES ours)
.lq:
    repe cmpsb
    je .lqe
    mov al, [si - 1]
    mov [es:di - 1], al
    mov bx, di
    mov bl, [es:bx - 1 - ffv_pwant - FFPL_Q + ffv_pgl]
    xor bh, bh
    push ds
    push es
    pop ds
    call ffv_pask
    pop ds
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
    mov ax, [ffv_now]           ; (and each is looked at)
    mov [ffv_prx], ax
.st1:
    mov byte [ffv_pcnt], 1
    cmp byte [ffv_pbusy], 0
    jne .m
    cmp byte [ffv_pwant + FFPL_HOLD], 0
    jne .make
    call ffv_pruns
.make:                          ; the queue's groups, FFV_PN of them
    mov byte [ffv_pcnt], FFV_PN
.m:
    mov di, [ffv_pmh]
    cmp di, [ffv_pmt]
    je .r
    mov bl, [ffv_pmq + di]
    xor bh, bh
    inc di
    and di, FFV_PQ - 1
    mov [ffv_pmh], di
    and byte [ffv_pgf + bx], ~1
    call ffv_powe
    call ffv_pmake
    dec byte [ffv_pcnt]
    jnz .m
.r:
    ret

; ffv_pspeed - each run's ticks a step: the look's, by the engine's sixteenths.
; Clobbers AX, BX, CX, SI, ES
ffv_pspeed:
    mov es, [ffv_dseg]
    mov si, [ffv_plk + PL_RUNS]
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
    mov [ffv_prt + bx], al
    add si, 4
    inc bx
    cmp bl, FFV_NRUN
    jb .r
    ret

; ffv_pruns - the runs that are awake and whose time has come are a step on, and
; the ball's own. Clobbers AX, BX, CX, DX, SI, DI, ES
ffv_pruns:
    mov ax, [ffv_now]           ; (none is due before [ffv_prx])
    sub ax, [ffv_prx]
    js .ball
    mov es, [ffv_dseg]
    mov dx, [ffv_pwant + FFPL_WAKE]
    mov word [ffv_prx], 7FFFh   ; (the soonest, as ticks from now)
    xor bx, bx
    mov si, [ffv_plk + PL_RUNS]
.r:
    shr dx, 1
    jnc .n
    mov di, bx
    shl di, 1
    mov ax, [ffv_now]
    sub ax, [ffv_prn + di]
    js .soon
    mov cl, [ffv_prt + bx]
    xor ch, ch
    cmp ax, 64                  ; (far behind: from now)
    jb .t
    mov ax, [ffv_now]
    mov [ffv_prn + di], ax
    xor ax, ax
.t:
    push dx
    mov dl, [es:si + 2]
    and dl, 7Fh                 ; DL = its frames
    mov dh, [ffv_prp + bx]
.st:                            ; A STEP FOR EACH THAT IS DUE: images were full,
    add [ffv_prn + di], cx      ; and its pace is time's
    inc dh
    cmp dh, dl
    jb .p
    xor dh, dh
.p:
    sub ax, cx
    jns .st
    mov al, dh
    pop dx
    mov [ffv_prp + bx], al
    push bx
    push dx
    push si
    push di
    add bx, 15
    call ffv_powe
    call ffv_pmake
    pop di
    pop si
    pop dx
    pop bx
    mov es, [ffv_dseg]
    mov ax, [ffv_now]
    sub ax, [ffv_prn + di]
.soon:                          ; (AX = less the ticks to its next)
    neg ax
    cmp ax, [ffv_prx]
    jge .n
    mov [ffv_prx], ax
.n:
    add si, 4
    inc bx
    cmp bl, FFV_NRUN
    jae .rd
    jmp .r
.rd:
    mov ax, [ffv_now]
    add [ffv_prx], ax
.ball:
    ; THE BALL: struck, its flare once from its first frame; else its idle ones
    mov al, [ffv_pwant + FFPL_HIT]
    cmp al, [ffv_phit]
    je .nh
    mov [ffv_phit], al
    mov byte [ffv_pbf], 1       ; (in its flare: frame 0, now)
    mov byte [ffv_pbp], 0FFh
    mov ax, [ffv_now]
    mov [ffv_pbn], ax
.nh:
    mov ax, [ffv_now]
    sub ax, [ffv_pbn]
    js .b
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
    jmp short .set
.fl:
    mov ah, [es:di + BP_TFLARE]
.set:
    mov [ffv_pbp], al
    mov al, ah
    xor ah, ah
    add ax, [ffv_now]
    mov [ffv_pbn], ax
    mov byte [ffv_pbo], 1       ; (made now, and written first)
    mov bx, 15 + FFV_NRUN
    jmp ffv_pmake
.b:
    ret

; ffv_pbrec - ES:DI = the ball's program: by its heat, and the look's row.
; Clobbers AX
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
    push bx
    mov bx, [ffv_pbk]
    cmp byte [ffv_skin], 0
    je .one
    mov ax, [es:bx + 2]
    mov es, [ffv_bseg]
    jmp short .a
.one:
    mov ax, [es:bx]
.a:
    pop bx
    add di, ax
    ret

; -----------------------------------------------------------------------------
; ffv_pmake - group BX's colours into [ffv_pal]. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_pmake:
    mov si, bx
    shl si, 1
    mov ax, [ffv_pgt + si]      ; AL = its first entry, AH = how many
    mov cl, ah
    xor ch, ch
    xor ah, ah
    mov di, ax
    shl di, 1
    add di, ax
    add di, ffv_pal             ; DI = where they go
    cmp bl, 15
    jae .nl
    jmp .lamps
.nl:
    sub bl, 15
    cmp bl, FFV_NRUN
    jb .run
    je .ball
    cmp bl, FFV_NRUN + 9
    je .led
    mov dx, ax                  ; the art: entry by entry its own
    shl dx, 1
    add dx, ax
    add dx, [ffv_plk + PL_ART]
    mov si, dx
    mov ax, [ffv_dseg]
.copy:                          ; CX colours from AX:SI
    mov dx, cx
    shl cx, 1
    add cx, dx
    push ds
    pop es
    push ds
    mov ds, ax
    rep movsb
    pop ds
    ret
.led:
    mov si, [ffv_plk + PL_LED]
    mov ax, [ffv_dseg]
    jmp short .copy
.ball:
    push di
    push cx
    call ffv_pbrec
    mov si, [es:di + BP_IDLE]
    cmp byte [ffv_pbf], 0
    je .bi
    mov si, [es:di + BP_FLARE]
.bi:
    mov al, [ffv_pbp]
    cmp al, 0FFh
    jne .b0
    xor al, al
.b0:
    mov ah, 48
    mul ah
    add si, ax
    mov ax, es
    pop cx
    pop di
    jmp short .copy
.run:
    mov es, [ffv_dseg]
    mov si, bx
    push cx
    mov cl, bl
    mov ax, 1
    shl ax, cl
    pop cx
    test [ffv_pwant + FFPL_WAKE], ax
    jnz .awake
    mov bl, [ffv_pra + bx]      ; asleep: its one colour
    add bx, [ffv_plk + PL_BEFORE]
    mov si, bx
    mov ax, es
    jmp short .copy
.awake:
    mov al, [ffv_prp + si]
    shl si, 1
    shl si, 1
    add si, [ffv_plk + PL_RUNS]
    mov ah, cl
    test byte [es:si + 2], 80h
    jnz .turn
    push cx
    mov cl, ah                  ; frame x colours x 3
    xor ah, ah
    mul cl
    pop cx
    jmp short .f
.turn:
    or al, al                   ; turned by AL: from the colour that many from
    jz .f0                      ; the end
    sub ah, al
    mov al, ah
.f0:
    xor ah, ah
.f:
    mov dx, ax
    shl ax, 1
    add ax, dx
    add ax, [es:si]
    mov si, ax
    mov ax, es
    jmp .copy
.lamps:                         ; CX lamps from entry AL
    mov es, [ffv_dseg]
    sub ax, FFV_LAMP0
    mov bx, ax
    mov si, ax
    shl si, 1
    add si, ax                  ; SI = the lamp's three bytes, in either list
.l:
    push cx
    mov al, [ffv_pwant + FFPL_Q + bx]
    cmp byte [ffv_plk + PL_SMOOTH], 0
    jne .sm
    cmp al, FFPL_LIT / 2        ; (four or sixteen colours have no half)
    mov al, 0
    jb .sm
    mov al, FFPL_LIT
.sm:
    push bx
    mov bx, [ffv_plk + PL_OFF]
    or al, al
    jz .flat
    cmp al, FFPL_LIT
    jb .mix
    mov bx, [ffv_plk + PL_ON]
    ja .white
.flat:
    mov ax, [es:bx + si]
    mov [di], ax
    mov al, [es:bx + si + 2]
    mov [di + 2], al
    add si, 3
    add di, 3
    jmp short .ln
.white:                         ; past lit: halfway to white
    mov cx, 3
.wh:
    mov al, [es:bx + si]
    add al, 63
    shr al, 1
    mov [di], al
    inc si
    inc di
    loop .wh
    jmp short .ln
.mix:                           ; off + (on - off) x AL / FFPL_LIT
    mov dl, al
    mov cx, 3
.mx:
    mov bx, [ffv_plk + PL_OFF]
    mov dh, [es:bx + si]
    mov bx, [ffv_plk + PL_ON]
    mov al, [es:bx + si]
    sub al, dh
    imul dl
%if FFPL_LIT != 16
 %error "ffv_pmake: a lamp's light is in sixteenths"
%endif
    sar ax, 1
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add al, dh
    mov [di], al
    inc si
    inc di
    loop .mx
.ln:
    pop bx
    pop cx
    inc bx
    loop .lj
    ret
.lj:
    jmp .l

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
    jae .r
    div dl
    sub cl, al
.in:
    mov dx, 3C8h
    cmp byte [ffv_pbo], 0
    je .q
    cmp cl, 16 + FFV_PGC
    jb .r
    mov byte [ffv_pbo], 0
    mov bx, ffv_pgw + 8 * (15 + FFV_NRUN)
    sub cl, [bx + 1]
    call .out
.q:
    mov di, [ffv_pwh]
.g:
    cmp di, [ffv_pwt]
    je .d
    mov bx, [ffv_pwq + di]
    sub cl, [bx + 1]
    jc .d                       ; (no room: it is the next window's first)
    mov si, [bx + 6]
    and byte [si], ~2
    inc di
    inc di
    and di, 2 * FFV_PQ - 1
    call .out
    jmp short .g
.d:
    mov [ffv_pwh], di
.r:
    ret
.out:                           ; the group of record BX to the DAC
    mov al, [bx]
    out dx, al
    inc dx
    mov si, [bx + 2]
    call [bx + 4]
    dec dx
    ret

; a group as a window writes it: byte its first entry, byte what it costs; words:
; its colours in [ffv_pal], where in the straight code its bytes begin, its flags
%macro FFV_PGWS 0-*
%assign ffv_pg_ 0
%rep %0 / 2
    db %1, %2 + FFV_PGC
    dw ffv_pal + 3 * %1, ffv_unrolled + 2 * (48 - 3 * %2), ffv_pgf + ffv_pg_
%assign ffv_pg_ ffv_pg_ + 1
%rotate 2
%endrep
%if ffv_pg_ != FFV_PGN
 %error "ffv_pgw: a record for each group"
%endif
%endmacro
%define FFV_PGROUPS 158, 8, 166, 8, 174, 8, 182, 1, 183, 8, 191, 4, 195, 5, 200, 8, 208, 7, \
    215, 5, 220, 8, 228, 6, 234, 8, 242, 7, 249, 7, \
    96, 6, 102, 6, 108, 6, 114, 4, 118, 4, 122, 4, 126, 5, 131, 3, 134, 6, \
    140, 3, 143, 6, 149, 6, 155, 3, \
    64, 16, \
    0, 8, 8, 8, 16, 8, 24, 8, 32, 8, 40, 8, 48, 8, 56, 8, \
    80, 16
    align 2, db 0
ffv_pgw:    FFV_PGWS FFV_PGROUPS

; the groups: first entry, colours. The lamps, the runs, the ball, the art, the
; displays
ffv_pgt:    db FFV_PGROUPS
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

%macro FFVPAL_VARS 0
    align 2, db 0
ffv_pbk:    dw 0                ; the block, in [ffv_dseg] (0: none)
ffv_peng:   dw 0                ; the engine's segment
ffv_p0:
ffv_plk:    times PL_SIZE db 0  ; the look's record
ffv_pwant:  times FFPL_SIZE db 0 ; what the engine last asked for
    align 2, db 0
ffv_prn:    times FFV_NRUN dw 0 ; a run's next step, by [ffv_now]
ffv_pbn:    dw 0                ; the ball's
ffv_prt:    times FFV_NRUN db 0 ; a run's ticks a step
ffv_prp:    times FFV_NRUN db 0 ; ...and its frame
ffv_prx:    dw 0                ; the tick the first of them is due at
ffv_pmh:    dw 0                ; the groups to be made: the queue's head, its
ffv_pmt:    dw 0                ; tail, and its places
ffv_pwh:    dw 0                ; ...and those to be written
ffv_pwt:    dw 0
ffv_pbo:    dw 0                ; the ball's are to be written
ffv_pmq:    times FFV_PQ db 0
ffv_pwq:    times FFV_PQ dw 0      ; (each its record's place)
ffv_pgf:    times FFV_PGN db 0  ; a group: 1 in the first queue, 2 in the second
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
