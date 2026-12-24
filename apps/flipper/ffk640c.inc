; =============================================================================
; os8088 - apps/flipper/ffk640c.inc - WHAT COLOURS 640K IS IN (FLIPPER-SPEC 82):
; the look its state has, the runs its cards have woken, and on the VGA how lit
; each of its 98 lamps is, told to the video module once an image (FFVP_LOOK) or
; to a CGA when it changes (FFV_CSET). Included by ffk640p.inc.
; =============================================================================
; ffk_colours - Clobbers everything but DS
ffk_colours:
    call ffk_look               ; AL = the look
    cmp byte [ffk_lamps], 0
    je .vga
    cmp al, [ffk_pl + FFPL_LOOK] ; a CGA's two registers (a Hercules has none:
    je .r                       ; its module does nothing with it)
    mov [ffk_pl + FFPL_LOOK], al
    mov ah, FFV_CSET
    FFE_VCALL FFV_POSE
.r:
    ret
.vga:
    mov [ffk_pl + FFPL_LOOK], al
    call ffk_wane
    mov ah, [ffk_busy]
    mov [ffk_pl + FFPL_NEW], ah
    mov ax, [ffs_cards]         ; the runs awake, and how fast each goes: when a
    FFK_SG ffs_cards + 2        ; card or Turbo has changed
    FFK_SG ffs_cards + 2
    FFK_SG ffs_cards + 4
    FFK_SG ffs_cards + 4
    FFK_SG ffs_cards + 6
    FFK_SG ffs_cards + 6
    FFK_SG ffs_cards + 8
    FFK_SG ffs_cards + 8
    FFK_SG ffs_turbo
    FFK_SG ffs_mode
    FFK_SG ffk_wkn
    inc ax
    cmp ax, [ffk_csig]
    je .nw
    mov [ffk_csig], ax
    or byte [ffk_pl + FFPL_NEW], FFPL_NRUN
    call ffk_wakes
.nw:
    mov al, [ffk_halt]
    mov [ffk_pl + FFPL_HOLD], al
    mov ax, [ffs_heat]          ; its heat, in quarters (the second ball's glow)
    mov cx, 4
    mul cx
    div word [ffq + FFQ_HEAT_MAX]
    cmp al, 3
    jbe .h
    mov al, 3
.h:
    mov [ffk_pl + FFPL_HEAT], al
    cmp byte [ffk_halt], 0      ; HALT: every lamp stands but the top step
    jne .haltq
    cmp byte [ffk_lnow], 0      ; (the lamps' turn: ffe_props; the chips in the
    je .second                  ; image they go in)
    mov byte [ffk_lnow], 0
    call ffk_lampw              ; [ffk_lit], as the small cards have it
    call ffk_lampn
    je .nl
    mov byte [ffk_lqd], 1       ; (and how lit each is in the NEXT image: the two are
    jmp short .nl               ; 10k and 11k clocks at their worst)
.second:
    cmp byte [ffk_lqd], 0
    je .nl
    mov byte [ffk_lqd], 0
    or byte [ffk_pl + FFPL_NEW], FFPL_NLAMP
    call ffk_lampq
.nl:
    call ffk_chipc
.send:
    push ds
    pop es
    mov si, ffk_pl
    mov ax, FFVP_LOOK
    FFE_VCALL FFV_PAL
    ret
.haltq:
    or byte [ffk_pl + FFPL_NEW], FFPL_NLAMP
    mov al, [ffk_lit + FFKL_OP + 4]
    mov ah, FFPL_LIT
    mul ah
    mov ah, FFPL_LIT
    mov di, ffk_pl + FFPL_Q + 71
    mov [di + 4], al
    mov [di], ah
    mov [di + 1], ah
    mov [di + 2], ah
    mov [di + 3], ah
    jmp short .send

; ffk_look - AL = the look (FFPL_LOOK). Clobbers BX
ffk_look:
    mov al, 10
    cmp word [ffs_tilted], 0
    jne .r
    mov al, 5
    cmp word [ffs_mode], FFKP_BOOTED
    je .r
    mov al, [ffs_cards]
    cmp word [ffs_mode], FFKP_SAVER
    jne .v
    add al, 6
    ret
.v:
    cmp al, 3
    jb .r
    cmp word [ffs_turbo], 0
    je .r
    inc ax
.r:
    ret

; ffk_wakes - [ffk_pl]'s runs: which are awake (FFKY_WAKES), and the time each
; takes: with Turbo in, before the VGA, three fifths; the bus and the die three
; quarters from TURBO's second card, the fan's from its third. Clobbers AX, BX,
; CX, DX, SI, DI
ffk_wakes:
    mov si, [ffk_play]
    add si, FFKY_WAKES
    mov di, ffk_pl + FFPL_MUL
    xor dx, dx
    mov cx, 1
.r:
    mov bl, [si]
    xor bh, bh
    shl bx, 1
    mov al, [ffs_cards + bx]
    cmp al, [si + 1]
    jb .n
    or dx, cx
.n:
    mov al, 16
    cmp word [ffs_turbo], 0
    je .t
    cmp word [ffs_cards], 3
    jae .t
    mov al, 10
.t:
    mov [di], al
    inc di
    inc si
    inc si
    shl cx, 1
    cmp cx, 1 << 13
    jb .r
    cmp word [ffs_mode], FFKP_SAVER
    jne .wk
    xor dx, dx                  ; (SCREEN SAVER: those that were touched, no other)
    mov si, ffk_wk + 12
.s:
    cmp byte [si], FFPL_LIT / 2
    cmc
    rcl dx, 1
    dec si
    cmp si, ffk_wk
    jae .s
.wk:
    mov [ffk_pl + FFPL_WAKE], dx
    mov al, [ffs_cards + 2 * FFKD_TURBO]
    cmp al, 2
    jb .x
    mov di, ffk_pl + FFPL_MUL   ; (ffk640.py RUN_ORDER: packet, core, fan)
    call .q
    mov di, ffk_pl + FFPL_MUL + 8
    call .q
    cmp al, 3
    jb .x
    mov di, ffk_pl + FFPL_MUL + 10
.q:
    mov bl, [di]
    shr bl, 1
    shr bl, 1
    sub [di], bl
.x:
    ret

; ffk_chipc - the 24 chips' lamps (0 up): in its socket, or not - and one that has
; just gone, white. In every image, and nothing when none has changed. Clobbers
; AX, BX, CX, DX, DI
ffk_chipc:
    mov ax, [ffs_drops]
    mov dx, [ffs_drops + 2]
    mov bx, [ffk_sq + 2 * FFKN_CHIP]
    mov cl, FFPL_LIT            ; (in SCREEN SAVER one in its socket is as dark)
    call ffk_insv
    jne .c0
    mov cl, 0
.c0:
    cmp cl, [ffk_clit]
    jne .go
    cmp bx, [ffk_cqs]
    jne .go
    cmp ax, [ffk_cq]
    jne .go
    cmp dx, [ffk_cq + 2]
    je .r
.go:
    mov [ffk_clit], cl
    mov [ffk_cq], ax
    mov [ffk_cq + 2], dx
    mov [ffk_cqs], bx
    or byte [ffk_pl + FFPL_NEW], FFPL_NLAMP
    mov di, ffk_pl + FFPL_Q
    mov cx, FFK_NCHIP
    push ds
    pop es
.c:
    shr dx, 1
    rcr ax, 1
    push ax
    mov al, 0
    jnc .c1
    mov al, [ffk_clit]
.c1:
    stosb
    pop ax
    loop .c
    or bx, bx
    jz .r
    mov bl, [ffk_chipn]
    xor bh, bh
    mov byte [ffk_pl + FFPL_Q + bx], 2 * FFPL_LIT
.r:
    ret

; ffk_lampn - ZF = 1: nothing ffk_lampq reads has changed since it last ran - the
; lamps' own signature (ffk_lampw), the state, a signal going along its line, the
; beat of the drive's cable, the switch's and the cone's poses, Turbo. Clobbers AX,
; BX, CX, DX
ffk_lampn:
    mov ax, [ffk_lsig]
    FFK_SG ffs_state
    cmp word [ffs_state], FFST_CARRY
    jne .still
    add ax, [ffk_t]             ; (it moves in every image)
.still:
    FFK_SG ffk_sq + 2 * FFKB_SWITCH
    FFK_SG ffk_sq + 2 * FFKB_SPEAKER
    FFK_SG ffs_kickback
    FFK_SG ffs_turbo
    FFK_SG ffs_mode
    FFK_SG ffk_wkn
    push ax
    xor ax, ax
    cmp word [ffs_cards + 2 * FFKD_DISK], 2
    jb .beat
    mov ax, [ffk_t]
    xor dx, dx
    mov bx, [ffe_rate]
    mov cl, 3
    shr bx, cl
    div bx
.beat:
    pop bx
    rol bx, 1
    xor ax, bx
    cmp ax, [ffk_lq]
    mov [ffk_lq], ax
    ret

; -----------------------------------------------------------------------------
; ffk_lampq - the other 74, in the art's order, from [ffk_lit] and the state.
; Clobbers everything but DS
; -----------------------------------------------------------------------------
ffk_lampq:
    push ds
    pop es
    mov di, ffk_pl + FFPL_Q + FFK_NCHIP
    mov al, [ffk_lit + FFKL_SIGN]
    call .one
    ; THE START-UP LINE, keyboard to bus, and THE DRIVE'S CABLE: the signal going
    ; along them; the cable idles from DISK's second card
    mov ax, 0FF00h              ; AX = how far along, in 256ths of a lamp (none)
    cmp word [ffs_state], FFST_CARRY
    jne .l0
    cmp word [ffs_path], 0
    jne .l0
    mov bx, ffq + FFQ_LAUNCH_LEGS
    mov cx, 8
    call .along
.l0:
    cmp byte [ffka_on], 0       ; (attract: a signal every 1.8 s)
    je .l1
    mov ax, [ffk_t]
    mov cl, 4
    shl ax, cl
    and ah, 15
.l1:
    mov cx, 8
    call .chase
    mov ax, 0FF00h
    cmp word [ffs_state], FFST_CARRY
    jne .d0
    cmp word [ffs_path], 0
    je .d0
    mov bx, ffq + FFQ_LOAD_LEGS
    mov cx, 3
    call .along
    shr ax, 1                   ; (four lamps)
    jmp short .d1
.d0:
    cmp word [ffs_cards + 2 * FFKD_DISK], 2
    jb .d1
    mov ax, [ffk_t]             ; (a beat upward: nine steps of 0.17 s, five of
    xor dx, dx                  ; them dark)
    mov bx, [ffe_rate]
    mov cl, 3
    shr bx, cl
    div bx
    xor dx, dx
    mov bx, 9
    div bx
    mov ah, dl
    mov al, 128
.d1:
    mov cx, 4
    call .chase
    mov si, ffk_lit + FFKL_WANT ; the wanted slot's arrow
    mov cx, 5
    call .some
    mov si, ffk_lit + FFKL_LEVEL
    mov cx, 15
    call .some
    xor bx, bx                  ; the light in a slot: a third for each level,
.bay:                           ; and up with its arrow
    mov si, bx
    shl si, 1
    mov al, [ffs_cards + si]
    mov ah, 5
    mul ah
    cmp byte [ffk_lit + FFKL_WANT + bx], 0
    je .b1
    shr al, 1
    add al, 7
.b1:
    stosb
    inc bx
    cmp bl, 5
    jb .bay
    mov si, ffk_lit + FFKL_PARTS ; ...and the parts, the steps
    mov cx, 14
    call .some
    mov al, [ffk_lit + FFKL_EXTRA]
    call .one
    mov si, ffk_lit + FFKL_HEAT
    mov cx, 7
    call .some
    mov al, [ffk_lit + FFKL_DRIVE]
    call .one
    mov si, ffk_lit + FFKL_PROG
    mov cx, 5
    call .some
    mov al, [ffk_lit + FFKL_BOOT]
    call .one
    mov al, [ffs_kickback]      ; the big red switch, until its handle is over
    or al, [ffk_sq + 2 * FFKB_SWITCH]
    or al, [ffk_sq + 2 * FFKB_SWITCH + 1]
    call .one
    mov al, FFPL_LIT            ; Turbo: in; fitted
    cmp word [ffs_turbo], 0
    jne .t
    mov al, 7
    cmp word [ffs_cards + 2 * FFKD_TURBO], 0
    jne .t
    xor al, al
.t:
    stosb
    mov al, [ffk_b4]            ; the bar: any key, or the bus's
    cmp word [ffs_state], FFST_WAIT
    je .k
    cmp word [ffs_state], FFST_BUS
    je .k
    xor al, al
.k:
    mov ah, FFPL_LIT - 2
    mul ah
    add al, 2
    stosb
    mov al, [ffk_lit + FFKL_SAVE]
    call .one
    mov al, FFPL_LIT            ; the cone: struck; at a third from SOUND's first
    cmp word [ffk_sq + 2 * FFKB_SPEAKER], 0
    jne .sp
    mov al, 6
    cmp word [ffs_cards + 2 * FFKD_SOUND], 0
    jne .sp
    xor al, al
.sp:
    mov cx, 3
    rep stosb
    jmp ffk_dim
.one:                           ; one lamp: lit when AL is not 0
    mov cx, 1
    jmp short .o1
.some:                          ; CX lamps from SI
    lodsb
.o1:
    or al, al
    jz .o2
    mov al, FFPL_LIT
.o2:
    stosb
    loop .some
    ret
.along:                         ; how far along the CX legs at BX the signal is:
    mov si, bx                  ; AX = 8 x 256 x (steps done / all)
    xor dx, dx                  ; DX = all, BP = done
    xor bp, bp
    xor ax, ax
.a:
    add dx, [si]
    cmp ax, [ffs_leg]
    ja .a2
    jb .a1
    add bp, [si]
    sub bp, [ffs_legn]
    jmp short .a2
.a1:
    add bp, [si]
.a2:
    add si, FFK_LEGSZ
    inc ax
    loop .a
    mov bx, dx
    mov ax, bp
    mov dx, 2048
    mul dx
    cmp dx, bx
    jae .af
    div bx
    ret
.af:
    mov ax, 2047
    ret
.chase:                         ; CX lamps by how near each is to AX: whole there,
    mov bx, 128                 ; none a lamp and a half away
.c:
    mov dx, ax
    sub dx, bx
    jns .c1
    neg dx
.c1:
    push ax
    xor al, al
    cmp dx, 384
    jae .c2
    push cx
    mov ax, 384
    sub ax, dx
    mov cl, 24
    div cl
    pop cx
.c2:
    stosb
    pop ax
    add bx, 256
    loop .c
    ret

; -----------------------------------------------------------------------------
; SCREEN SAVER, ON THE VGA (FLIPPER-SPEC 104): the table is dark, and what the ball
; touches lights and goes out again in a second, as on the owner's page (kpage.js
; touch(), dark()). [ffk_wk] has how much of itself each thing shows, FFPL_LIT down to
; 0: the thirteen runs, whose own colours are up while it is half or more; then the
; lamps, a thing or a slot's together. In attract the show's lamps are lit or not,
; and nothing is touched.
; -----------------------------------------------------------------------------
FFKT_RUNS  equ 13              ; (ffk640.py RUN_ORDER's: packet, rippleA, rippleB,
FFKT_SIGN  equ 13              ; sound, disk, mem, wind, chase, core, city, fan,
FFKT_LAUNCH equ 14             ; ribbon, charge)
FFKT_PARTS equ 15
FFKT_DRIVE equ 16
FFKT_SWITCH equ 17
FFKT_TURBO equ 18
FFKT_SAVE  equ 19
FFKT_KEY   equ 20
FFKT_CONE  equ 21
FFKT_EV    equ 22              ; ...so many an event has a bit for
FFKT_SLOT  equ 22              ; 5: its arrow and its cards; the light in it; the
FFKT_BAY   equ 27              ; captive ball's steps
FFKT_OP    equ 32
FFKT_N     equ 37
FFKT_FULL  equ 37              ; (always: the program that runs)
FFKT_NONE  equ 38
FFKT_KEEP  equ 6               ; what tells where to aim shows so much (0.35)
FFKT_STEP  equ 38              ; steps from a level to the next: 16, 12, 8, 4, 0

ffk_insv:                       ; ZF = 1: SCREEN SAVER, in a game
    cmp word [ffs_mode], FFKP_SAVER
    jne .r
    cmp byte [ffe_attr], 0
.r:
    ret

; ffk_lite - event AH, argument AL, in SCREEN SAVER: what it touches is lit. Clobbers
; BX, DX
ffk_lite:
    push si
    mov si, .tab
.f:
    cmp ah, [si]
    je .is
    add si, 4
    cmp si, .end
    jb .f
    pop si
    ret
.is:
    push cx
    mov dx, [si + 1]
    mov cl, [si + 3]
    mov si, ffk_wk
.b:
    shr cl, 1
    rcr dx, 1
    jnc .n
    mov byte [si], FFPL_LIT
.n:
    inc si
    cmp si, ffk_wk + FFKT_EV
    jb .b
    pop cx
    pop si
    inc word [ffk_wkn]
    mov bl, al
    and bx, 7
    cmp ah, FFEV_SLOT
    jne .op
    mov byte [ffk_wk + FFKT_SLOT + bx], FFPL_LIT
    mov byte [ffk_wk + FFKT_BAY + bx], FFPL_LIT
    ret
.op:
    cmp ah, FFEV_PC
    jne .r
.o:
    mov byte [ffk_wk + FFKT_OP + bx], FFPL_LIT
    dec bx
    jns .o
.r:
    ret
%macro FFK_TCH 2-*              ; an event, and what it touches
 %assign ffk_m 0
    db FFEV_%1
 %rep %0 - 1
  %rotate 1
  %assign ffk_m ffk_m | (1 << (%1))
 %endrep
    dw ffk_m & 0FFFFh
    db ffk_m >> 16
%endmacro
.tab:
    FFK_TCH BUMPER, 12, 6, 0    ; (kpage.js event(), name for name)
    FFK_TCH SLING, 12
    FFK_TCH DROP, 5
    FFK_TCH BANK, 5
    FFK_TCH MEMFULL, 5, FFKT_SIGN
    FFK_TCH PCHIT, 8, 9
    FFK_TCH PC, 8, 9
    FFK_TCH FAN, 10, 6
    FFK_TCH SPEAKER, FFKT_CONE, 3
    FFK_TCH SLOT, 1
    FFK_TCH ONBUS, 11, 0
    FFK_TCH OFFBUS, 11
    FFK_TCH INLANE, 7
    FFK_TCH SLIDE, 7
    FFK_TCH ROOF, 7
    FFK_TCH OUTLANE, FFKT_SWITCH
    FFK_TCH KICKBACK, FFKT_SWITCH
    FFK_TCH SWITCHLIT, FFKT_SWITCH
    FFK_TCH DRIVESHUT, 4
    FFK_TCH DISK, 4, FFKT_DRIVE
    FFK_TCH BUG, 2
    FFK_TCH PART, FFKT_PARTS
    FFK_TCH TURBOON, FFKT_TURBO
    FFK_TCH TURBOOFF, FFKT_TURBO
    FFK_TCH LAUNCH, FFKT_LAUNCH
    FFK_TCH SAVED, FFKT_SAVE
    FFK_TCH SERVE, FFKT_KEY
.end:

; ffk_wane - an image's: what was touched goes out a level at a time. Clobbers AX, SI
ffk_wane:
    mov ax, [ffk_t]
    call ffk_insv
    jne .set
    sub ax, [ffk_wkt]
    cmp ax, FFKT_STEP
    jb .r
    mov ax, [ffk_t]
    mov si, ffk_wk
.l:
    cmp byte [si], 0
    je .n
    sub byte [si], FFPL_LIT / 4
    mov [ffk_wkn], ax           ; (another number: something changed)
.n:
    inc si
    cmp si, ffk_wk + FFKT_N
    jb .l
.set:
    mov [ffk_wkt], ax
.r:
    ret

; ffk_dim - the 74 lamps of [ffk_pl], in SCREEN SAVER: none more than it shows of
; itself. Clobbers AX, BX, CX, SI, DI
ffk_dim:
    call ffk_insv
    jne .r
    mov si, .tab
    mov di, ffk_pl + FFPL_Q + FFK_NCHIP
.l:
    lodsw                       ; AL = how many (80h: it tells where to aim), AH = by what
    or al, al
    jz .r
    mov bl, ah
    xor bh, bh
    mov ah, [ffk_wk + bx]
    or al, al
    jns .c
    and al, 7Fh
    cmp ah, FFKT_KEEP
    jae .c
    mov ah, FFKT_KEEP
.c:
    mov cl, al
    xor ch, ch
.m:
    cmp [di], ah
    jbe .n
    mov [di], ah
.n:
    inc di
    loop .m
    jmp short .l
.r:
    ret
.tab:                           ; (the art's order: ffk640.py LAMP_ORDER)
    db 1, FFKT_SIGN, 80h + 8, FFKT_LAUNCH, 80h + 4, FFKT_NONE
%assign ffk_i 0
%rep 5
    db 80h + 1, FFKT_SLOT + ffk_i
 %assign ffk_i ffk_i + 1
%endrep
%assign ffk_i 0
%rep 5
    db 3, FFKT_SLOT + ffk_i
 %assign ffk_i ffk_i + 1
%endrep
%assign ffk_i 0
%rep 5
    db 1, FFKT_BAY + ffk_i
 %assign ffk_i ffk_i + 1
%endrep
    db 9, FFKT_PARTS
%assign ffk_i 0
%rep 5
    db 80h + 1, FFKT_OP + ffk_i
 %assign ffk_i ffk_i + 1
%endrep
    db 1, FFKT_NONE, 80h + 7, FFKT_TURBO, 80h + 1, FFKT_DRIVE
    db 80h + 4, FFKT_NONE, 1, FFKT_FULL, 1, FFKT_NONE, 1, FFKT_SWITCH
    db 80h + 1, FFKT_TURBO, 80h + 1, FFKT_KEY, 1, FFKT_SAVE, 3, FFKT_CONE
    db 0, 0

ffk_wk:     times FFKT_N db 0
            db FFPL_LIT, 0      ; (FFKT_FULL, FFKT_NONE)
ffk_wkn:    dw 0                ; another number when one of them has changed
ffk_wkt:    dw 0                ; when they last went down
ffk_clit:   db FFPL_LIT         ; how lit a chip in its socket is

ffk_csig:   dw 0
ffk_lq:     dw 0FFFFh           ; ffk_lampn's
ffk_lqd:    db 0                ; ffk_lampq is due
ffk_cq:     dw 0FFFFh, 0FFFFh
ffk_cqs:    dw 0
ffk_halt:   db 0
ffk_pl:     times FFPL_SIZE db 0FFh ; what the module is told
