; =============================================================================
; os8088 - apps/regulus/rrnavp.inc - NAV's SCREENS (Wave N6): the PANEL of
; REGULUS-SPEC 17.12 in both its forms, the system MAP and the DOCK screen.
;
; %included by rrscr.asm, NAV's SCREENS module (slot M3, REGULUS-SPEC
; 17.21: until RR_ABI 17 they were rrnav.asm's). THE SCREENS OWN THE PANEL: the CONSOLE form - the
; COMPACT SCAN (17.12.2) - is drawn here over the lower console's RIGHT
; block, rrpanel's own box (its pixels saved first, in MODELS
; above the panel text, and put back at the close), while VID leaves the
; instruments in them alone (RRSI_CONS); the VIEWFINDER form takes the 3D
; view in mode PANEL, its text drawn here and its turning object R3D's
; (RRSNX's sub-window); the map and the dock screen are this module's alone.
; No VID verb was added: the console's pixels come back from the save, and
; VID's caches were frozen with them.
;
; Everything here runs with DS = this module (its bss, its tables, the
; glyphs), ES the card or a shared segment as each routine says. A pixel is
; written once a draw: a box is cut into rows of text (each put opaque, its
; blank cells with it) and the gaps between them, never a fill under text.
; THE TEXT is the TEXT part (tools/rrtext.py) the spine read into MODELS at
; the door; an open entry is copied into SCENE's panel record (RRSP) with
; its live fields first, and drawn from there, wrapped to whatever box.
; =============================================================================

NVP_SAVE    equ RRT_SHIPBUF + 1536 ; (7168 until the size pass, 6144 until RR_ABI 58: laid from the TEXT's end, rrtext.py) MODELS: the console form's save-under (and,
                                ; the viewfinder's, its message slot's)
NVP_SAVEMAX equ RRP_OFF - NVP_SAVE   ; (up to the PROPS, RR_ABI 23)
NVP_CMAX    equ 5632            ; the compact scan's save at most: Hercules'
                                ; two pages, mode 0Dh's two of four planes
NVP_MSAVE   equ NVP_SAVE + NVP_CMAX ; the message slot's (the viewfinder's
                                ; hint): past it, so a compact scan standing
                                ; through a full one keeps its own (17.12)
%if NV_CRW_HERC * NV_CRH_HERC * 2 > NVP_CMAX || NV_CRW_LO * NV_CRH_LO * 8 > NVP_CMAX
 %error "NVP_CMAX: the compact scan's save-under does not fit"
%endif
%if NVP_CMAX + 20 * 8 * 2 * 4 > NVP_SAVEMAX
 %error "NVP_MSAVE: the message slot's save-under does not fit"
%endif
NVP_MW      equ 64              ; the line mask: bytes a row...
NVP_MH      equ 12              ; ...rows
NVC_BG      equ 0               ; colour roles: nv_colh, nv_colc, nv_colp
NVC_LAB     equ 1
NVC_VAL     equ 2
NVC_TINK    equ 3
NVC_TPAP    equ 4
NVC_SINK    equ 5
NVC_SPAP    equ 6
NVC_HOT     equ 7
NVP_CTIME   equ 291             ; ticks a fight's console form stays: 8 s
NVP_HDELAY  equ 73              ; a station's hail: 2 s after the arrival
NVP_PDELAY  equ 36              ; a pirate's: 1 s after the interception
NVP_HLIFE   equ 546             ; ...and stands 15 s unanswered
NVP_TTN     equ 3               ; a hail's teletype: characters a frame
NVP_DWELL   equ 27              ; a POI's console form: the crosshair on it
                                ; 0.75 s first
NVP_FW      equ 0               ; a line's FLOW: fields
NVP_FSHIP   equ (1 << RRT_F_HULL) | (1 << RRT_F_SHIELD) | (1 << RRT_F_WEAPONS) | (1 << RRT_F_SPEED) | (1 << RRT_F_THREAT)
                                ; a SHIP's compact scan: its fields (nv_fsel)
%if RRT_F_HULL > 15 || RRT_F_SHIELD > 15 || RRT_F_WEAPONS > 15 || RRT_F_SPEED > 15 || RRT_F_THREAT > 15
 %error "NVP_FSHIP: a field's key past bit 15"
%endif
%define LY(x) (x)

; the layouts: x in 8-pixel bytes, y in screen rows (17.12's boxes)
LY_VX   equ 0
LY_VY   equ 2
LY_VW   equ 4
LY_VH   equ 6
LY_TH   equ 8                   ; the title bar's rows
LY_TG   equ 10                  ; ...its glyphs' first row
LY_FNT  equ 12                  ; the text's font: 0 8x8, 1 the small font
LY_PT   equ 14                  ; a line's rows
LY_FX   equ 16                  ; the fields' column: x, y, bytes, lines
LY_FY   equ 18
LY_FW   equ 20
LY_FN   equ 22
LY_QX   equ 24                  ; the paragraph's: x, y, bytes, lines
LY_QY   equ 26
LY_QW   equ 28
LY_QN   equ 30
LY_SX   equ 32                  ; the picture: x, y, bytes, rows (screen)
LY_SY   equ 34
LY_SW   equ 36
LY_SH   equ 38
LY_LW   equ 40                  ; a field's label: cells
LY_CR   equ 42                  ; THE COMPACT SCAN's box, the console form:
                                ; x, y, w, h - the lower console's RIGHT block
                                ; (rrpanel.form_bytes, via rrnav.inc's NV_CR*)
LY_MX   equ 50                  ; the message slot: x byte, y (20 8x8 cells):
                                ; the cockpit's own (NV_MSG*, rrship.msg_slot)
LY_MY   equ 52
LY_SUBX equ 54                  ; the sub-window in VIEW bytes of R3D's format:
LY_SUBW equ 56                  ;   x, w (CGA: 4-pixel bytes)
NV_MP9  equ 13                  ; (17.12.1.2) the most POIs a 320 list keeps
                                ; its pitch of 9 for
LY_MAPW equ 58                  ; the map: the plot's width, height, the list's x
LY_MAPH equ 60
LY_MAPL equ 62
LY_MKX  equ 64                  ;   the plot's scale, x and y (/65536 su)
LY_MKY  equ 66
nv_lyh:                         ; Hercules 720 x 348
    dw 17, 16, 56, 208, 12, 2, 0, 10
    dw 43, 32, 29, 12, 17, 156, 56, 6
    dw 19, 32, 22, 120, 10
    dw NV_CRX_HERC, NV_CRY_HERC, NV_CRW_HERC, NV_CRH_HERC
    dw NV_MSGX_HERC, NV_MSGY_HERC, 2, 22    ; (the message slot: rrship.msg_slot)
    dw 480, 320, 61, 929, 600
nv_lylo:                        ; 320 x 200: CGA and mode 0Dh
    dw 4, 8, 32, 128, 10, 1, 1, 6
    dw 19, 24, 16, 12, 4, 100, 32, 6
    dw 6, 24, 12, 72, 10
    dw NV_CRX_LO, NV_CRY_LO, NV_CRW_LO, NV_CRH_LO
    dw NV_MSGX_LO, NV_MSGY_LO, 4, 24        ; (the message slot: rrship.msg_slot)
    dw 224, 176, 28, 421, 333               ; (the list 12 cells: 17.12.1)
%if nv_lylo - nv_lyh != LY_MKY + 2
 %error "nv_lyh: a word per LY_* offset"
%endif
; colours by role (NVC_*): Hercules 0/0FFh bytes, CGA 2-bit, mode 0Dh 4-bit
nv_colh:    db 0, 0FFh, 0FFh, 0, 0FFh, 0, 0FFh, 0FFh
nv_colc:    db 0, 1, 3, 0, 1, 0, 3, 2
nv_colp:    db 0, 13, 15, 0, 13, 0, 15, 9
; doubling: a nibble's 4 pixels (1bpp) or 2 (2bpp) at twice the width
nv_dbl1:    db 000h, 003h, 00Ch, 00Fh, 030h, 033h, 03Ch, 03Fh
            db 0C0h, 0C3h, 0CCh, 0CFh, 0F0h, 0F3h, 0FCh, 0FFh
nv_dbl2:    db 000h, 005h, 00Ah, 00Fh, 050h, 055h, 05Ah, 05Fh
            db 0A0h, 0A5h, 0AAh, 0AFh, 0F0h, 0F5h, 0FAh, 0FFh
nv_s_scan:  db 'SCAN ', 0
nv_s_comm:  db 'COMM ', 0
nv_s_hint:  db 'X:CLOSE  PGDN:MORE', 0
nv_s_cfoot: db 'X:FULL SCAN  ESC:CLOSE', 0   ; THE COMPACT SCAN's foot: the next X
nv_s_cfsk:  db 'X:CLOSE', 0                  ; (...a Skirmish's: no full scan there)
nv_s_hint2: db 'UP/DN  ENTER:CHOOSE', 0
nv_s_hint3: db 'ENTER OR ESC: LEAVE', 0
nv_s_dock:  db 'DOCK ', 0
nv_s_sys:   db 'SYSTEM ', 0
nv_s_mfoot: db 'ARROWS:SELECT/PAGE J,ENTER:ENGAGE M:BACK', 0   ; (40: Hercules' foot)
nv_s_rng:   db 'RNG ', 0
nv_s_mnone: db 'NO SCAN RETURN', 0
nv_s_mjam:  db 'SCAN JAMMED: PULSAR', 0      ; (21.10, the short scan's: the refusal's words)
nv_s_held:  db 'HELD BY', 0, ' - ', 0  ; (+8: the map title's dash, 17.12.1.3)
                                                          ; (21.5, the short scan's: who holds the place)
nv_s_jmp:   db 'JMP ', 0
nv_s_risk:  db 'RISK ', 0
nv_s_low:   db 'LOW', 0
nv_s_mod:   db 'MODERATE', 0
nv_s_high:  db 'HIGH', 0
nv_s_sev:   db 'SEVERE', 0                   ; (a ship's THREAT: nv_sarm, 19.11.4)
nv_s_civ:   db 'NONE - CIVIL', 0             ; (RR_ABI 116: a civil ship's, 22.15.6)
nv_s_beam:  db 'BEAM', 0                     ; a ship's WEAPONS, live (19.11.4)
nv_s_bolt: db 'BOLT '
nv_s_gun: db 'GUN', 0    ; (size pass: the tail a word of its own too)
nv_s_msl:   db ' MISSILE', 0
nv_s_flare: db ' FLARE', 0
nv_s_rmt:   db ' (REMOTE)', 0                ; a drone's PILOT (RRT_DRONE)
NV_PNAMES                                    ; (rrnav.inc: the pilots' names, 21.2)
nv_s_kkm:   db 'K KM', 0
nv_s_slow:  db 'OUT OF REACH', 0 ; (17.8.2: the map's info, a choice past the tank - 12 cells, RNG's)

; =============================================================================
; THE CARD
; =============================================================================

; nv_pgeo - the frame's geometry and layout out of the record. DS = ours
nv_pgeo:
    mov al, [G(RRG_FMT)]
    mov [nv_fmt], al
    mov si, nv_colh
    mov bl, 1
    cmp al, RRF_1BPP
    je .c
    mov si, nv_colp
    cmp al, RRF_2BPP
    jne .c
    mov si, nv_colc
    inc bx
.c:
    mov [nv_cols], si
    mov [nv_cpb], bl
    mov al, [G(RRG_BANKS)]
    xor ah, ah
    dec ax
    mov [nv_bmask], ax
    inc ax
    shr al, 1                   ; 1, 2, 4 banks -> 0, 1, 2
    mov [nv_bsh], al
    mov ax, [G(RRG_SSTRIDE)]
    mov [nv_stride], ax
    mov dx, [nv_bmask]          ; a row past the last bank: the first bank,
    inc dx                      ; a stride on (nv_put's walk: from the
    mov cl, 13                  ; bank after the last)
    shl dx, cl
    sub ax, dx
    mov [nv_pwrap], ax
    mov ax, [G(RRG_VSEG)]
    mov [nv_pg0], ax
    mov ax, [G(RRG_VSEG1)]
    cmp ax, [nv_pg0]
    jne .p
    xor ax, ax
.p:
    mov [nv_pg1], ax
    mov si, nv_lyh
    cmp word [G(RRG_SH)], 300
    jae .l
    mov si, nv_lylo
.l:
    mov [nv_ly], si
    ret

; nv_crow - AX = a screen row -> DI = its card offset. Clobbers AX CX DX
nv_crow:
    mov di, ax
    and di, [nv_bmask]
    mov cl, 13
    shl di, cl
    mov cl, [nv_bsh]
    shr ax, cl
    mul word [nv_stride]
    add di, ax
    ret

; nv_pcol - AL = a role -> AL = the format's colour
nv_pcol:
    mov bx, [nv_cols]
    xlat
    ret

; nv_put - the mask at nv_psrc (nv_psst bytes a row; 0: one row for all)
; onto every page: nv_pw bytes at byte nv_px of nv_ph rows from nv_py, in
; roles nv_pink on nv_ppap. Opaque: every pixel of the rectangle written.
; What every row does is chosen ONCE (nv_prow: a fill, a copy, a mask, the
; CGA's nibbles, the planes) and the rows' card offsets are walked through
; the banks by addition (nv_pwrap), so a row costs its bytes and a few
; words - not a MUL and the format's tests a row (N8: a viewfinder's whole
; view was ~1,500 rows of them on Hercules, REGULUS-SPEC 17.9.4). With
; nv_p1x set the second page is left for nv_vcopy
nv_put:
    mov al, [nv_pink]
    call nv_pcol
    mov [nv_ik], al
    mov al, [nv_ppap]
    call nv_pcol
    mov [nv_pp], al
    cmp byte [nv_fmt], RRF_2BPP
    jne .p
    mov ax, [nv_ik]             ; (nv_ik, nv_pp: the table already theirs?)
    cmp ax, [nv_cgak]
    je .p
    mov [nv_cgak], ax
    xor bx, bx                  ; CGA: a nibble's four pixels -> a byte
.n:
    xor al, al
    mov ah, 8
.b:
    shl al, 1
    shl al, 1
    test bl, ah
    jz .bp
    or al, [nv_ik]
    jmp short .bx
.bp:
    or al, [nv_pp]
.bx:
    shr ah, 1
    jnz .b
    mov [nv_cgat + bx], al
    inc bx
    cmp bx, 16
    jb .n
.p:
    mov cx, [nv_pw]             ; THE ROW: its kind and its card bytes
    mov bx, nv_rfill
    cmp word [nv_psrc], nv_zero ; A FILL (black, every format's 0, the map
    jne .t                      ; mask at rest): the bytes, stored
    cmp byte [nv_cpb], 1
    je .k
    shl cx, 1
    jmp short .k
.t:
    mov al, [nv_fmt]
    mov bx, nv_rcga
    cmp al, RRF_2BPP
    je .k
    mov bx, nv_pplan
    cmp al, RRF_1BPP
    jne .k
    mov bx, nv_rcopy            ; ink on black: the mask itself
    cmp byte [nv_pp], 0
    je .k
    mov bx, nv_rmask
.k:
    mov [nv_prow], bx
    mov [nv_pcx], cx
    mov ax, [nv_py]             ; the first row's card offset
    call nv_crow
    mov ax, [nv_px]
    cmp byte [nv_cpb], 1
    je .a
    shl ax, 1
.a:
    add di, ax
    mov [nv_pdi0], di
    mov ax, [nv_pg0]
    call .page
    cmp byte [nv_p1x], 0        ; (the view being drawn: page 1 copied after)
    jne .x
    mov ax, [nv_pg1]
    or ax, ax
    jnz .page
.x:
    ret
.page:
    mov es, ax
    mov si, [nv_psrc]           ; the row's source, card offset and bank:
    mov di, [nv_pdi0]           ; in REGISTERS (a word of memory is ~25
    mov bp, [nv_ph]             ; cycles on the 8088, and a row had a dozen)
    mov ax, [nv_py]
    and ax, [nv_bmask]
    mov bx, [nv_bmask]
    sub bx, ax                  ; BX = the banks after this row's in its line
    cld
.row:
    call nv_poll
    push si
    push di
    push bx
    mov cx, [nv_pcx]
    call [nv_prow]
    pop bx
    pop di
    pop si
    add si, [nv_psst]
    add di, 2000h               ; the next bank...
    dec bx
    jns .nb
    add di, [nv_pwrap]          ; ...or the first bank a stride on
    mov bx, [nv_bmask]
.nb:
    dec bp
    jnz .row
    ret

; nv_pinv - THE RECTANGLE INVERTED IN PLACE (REGULUS-SPEC 24.13.3): nv_pw
; bytes at byte nv_px of nv_ph rows from nv_py, on every page, each pixel
; XORed with role AL's colour - nv_put's walk, a row a read and a write of
; the card's own bytes, no glyph built. A row put in VAL on BG and the same
; row in SINK on SPAP differ by exactly VAL's bits on every card (BG and
; SINK are 0, SPAP is VAL: nv_colh, nv_colc, nv_colp), a hot span SINK on
; HOT and HOT on BG by HOT's - so this IS the selection's redraw. Mode 0Dh
; XORs through the latches (the controller's XOR with set/reset, put back)
nv_pinv:
    call nv_pcol
    mov ah, 55h                 ; (CGA: the 2-bit colour in all 4 pixels)
    cmp byte [nv_cpb], 1
    je .c
    mul ah
.c:
    mov [nv_ik], al
    mov ah, al
    mov al, 0                   ; mode 0Dh: set/reset the colour, enabled
    call .gc                    ; for every plane, the function XOR
    mov ax, 0F01h
    call .gc
    mov ax, 1803h
    call .gc
    mov cx, [nv_pw]
    cmp byte [nv_cpb], 1
    je .k
    shl cx, 1                   ; (CGA: two card bytes a mask byte)
.k:
    mov bx, nv_rxor
    call nv_put.k
    mov ax, 0001h
    call .gc
    mov ax, 0003h
.gc:
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .x
    mov dx, 3CEh
    out dx, ax
.x:
    ret
nv_rxor:                        ; (nv_pinv's row: CX bytes at ES:DI)
    mov al, [nv_ik]
    cmp byte [nv_fmt], RRF_PLANAR16
    je .l
    mov ah, al                  ; (words: half the 8088's steps)
    shr cx, 1
    jnc .w
    xor [es:di], al
    inc di
    jcxz .x
.w:
    xor [es:di], ax
    inc di
    inc di
    loop .w
.x:
    ret
.l:
    xor [es:di], al             ; (mode 0Dh, a byte at a time: the read
    inc di                      ; loads the latches, the write is latch
    loop .l                     ; XOR set/reset)
    ret

; the rows (CX bytes of DS:SI to ES:DI; nv_put's): a fill, a copy, a mask
; (ink and paper on Hercules), the CGA's nibbles through nv_cgat
nv_rfill:                       ; (words: half the 8088's string steps, the
    xor ax, ax                  ; bytes written in the same order - N8)
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb
    ret
nv_rcopy:
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    ret
nv_rmask:
    mov ah, [nv_ik]
    xor ah, [nv_pp]
    mov dl, [nv_pp]
.l:
    lodsb
    and al, ah
    xor al, dl
    stosb
    loop .l
    ret
nv_rcga:
    mov dx, cx
    mov bx, nv_cgat
    mov cl, 4
.l:
    lodsb
    mov ah, al
    shr al, cl
    xlat
    stosb
    mov al, ah
    and al, 0Fh
    xlat
    stosb
    dec dx
    jnz .l
    ret

; nv_vcopy - THE VIEW onto page 1 from page 0 (nv_vdraw drew page 0 alone,
; nv_p1x): its rectangle - the title, the band, the fields, the paragraph,
; the picture's black box - copied a row at a time, the rows walked through
; the banks as nv_put walks them. Mode 0Dh copies in write mode 1, the four
; planes through the latches: a byte read and written for four planes'
; bytes made again. Cheaper than drawing page 1 a second time on both
; (N8, REGULUS-SPEC 17.9.4); the CGA has no page 1
nv_vcopy:
    mov si, [nv_ly]
    mov bp, [si + LY_VH]
    mov ax, [si + LY_VY]
    mov cx, [si + LY_VX]
    mov dx, [si + LY_VW]
    jmp short nv_rcopyp
; nv_scopy - THE WHOLE SCREEN onto page 1 from page 0, as nv_vcopy (the
; galaxy map's opening, 18.19)
nv_scopy:
    mov bp, [G(RRG_SH)]
    xor ax, ax
    xor cx, cx
    mov dx, [G(RRG_SW)]
    shr dx, 1
    shr dx, 1
    shr dx, 1
; nv_rcopyp - rows AX.. (BP of them), bytes CX.. (DX of them): page 0 onto
; page 1 (nothing on a card with one page)
nv_rcopyp:
    mov byte [nv_p1x], 0
    cmp word [nv_pg1], 0
    je .x
    mov es, [nv_pg1]
    push ax
    push cx
    push dx
    call nv_crow
    pop dx
    pop cx
    pop ax
    add di, cx
    and ax, [nv_bmask]
    mov bx, [nv_bmask]
    sub bx, ax                  ; BX = the banks after the row's in its line
    mov ax, 0105h               ; write mode 1 (mode 0Dh)
    call .wm
    mov al, [nv_fmt]            ; AL nonzero: mode 0Dh
    sub al, RRF_PLANAR16
    cmp al, 1
    sbb al, al
    cld
.r:
    call nv_poll
    push di
    mov si, di
    mov cx, dx
    push ds
    mov ds, [nv_pg0]
    or al, al
    jnz .lb
    shr cx, 1                   ; (Hercules: words, half the string steps)
    rep movsw
    adc cx, cx
.lb:
    rep movsb                   ; (write mode 1: a byte at a time - a word
    pop ds                      ; move would write its first byte through
    pop di                      ; the latches its second byte's read loaded)
    add di, 2000h
    dec bx
    jns .nb
    add di, [nv_pwrap]
    mov bx, [nv_bmask]
.nb:
    dec bp
    jnz .r
    mov ax, 0005h               ; write mode 0 again
    call .wm
.x:
    ret
.wm:
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .wx
    push dx
    mov dx, 3CEh                ; (the EGA's registers are write-only)
    out dx, ax
    pop dx
.wx:
    ret

; nv_pplan - mode 0Dh: CX bytes of DS:SI to ES:DI, a plane at a time through
; the map mask - (mask AND (ink XOR paper)) XOR paper, a plane's bits - and
; the map mask back at rest (0Fh)
nv_pplan:
    mov bl, 8
.pl:
    push si
    push di
    push cx
    mov dx, 3C4h
    mov al, 2
    mov ah, bl
    out dx, ax
    xor ah, ah
    mov al, [nv_ik]
    xor al, [nv_pp]
    test al, bl
    jz .p1
    dec ah
.p1:
    xor bh, bh
    test [nv_pp], bl
    jz .p2
    dec bh
.p2:
    or ah, ah                   ; the plane's ink and paper the same: its
    jnz .p3                     ; paper, stored
    mov al, bh
    rep stosb
    jmp short .p4
.p3:
    or bh, bh                   ; ink on black: the mask itself
    jnz .pb
    rep movsb
    jmp short .p4
.pb:
    lodsb
    and al, ah
    xor al, bh
    stosb
    loop .pb
.p4:
    pop cx
    pop di
    pop si
    shr bl, 1
    jnz .pl
    mov ax, 0F02h
    out dx, ax
    ret

; nv_fsall - nv_fill of the whole screen. nv_bx16 - BX = BL x 16 (CL = 4).
; Once each, for their callers (size pass)
nv_fsall:
    xor ax, ax
    xor bx, bx
    mov cx, [G(RRG_SW)]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov dx, [G(RRG_SH)]
    jmp short nv_fill
nv_bx16:
    xor bh, bh
    mov cl, 4
    shl bx, cl
    ret

; nv_fill - AX = x, BX = y, CX = bytes, DX = rows: the rectangle in role
; nv_ppap (a put of a mask of zeros)
nv_fill:
    mov byte [nv_ppap], NVC_BG
    mov [nv_px], ax
    mov [nv_py], bx
    mov [nv_pw], cx
    mov [nv_ph], dx
    or dx, dx
    jz .x
    mov word [nv_psrc], nv_zero
    mov word [nv_psst], 0
    jmp nv_put
.x:
    ret

; =============================================================================
; TEXT: a line built as a 1-bit mask (nv_lmask, nv_lw bytes a row), then put
; =============================================================================

; nv_mclr - the mask's nv_lw x NVP_MH bytes zeroed
nv_mclr:
    push ds
    pop es
    mov di, nv_lmask
    mov ax, [nv_lw]             ; (the rows a line can use, its width only)
    mov cx, NVP_MH / 2
    mul cx
    mov cx, ax
    xor ax, ax
    cld
    rep stosw
    ret

; nv_gput - AL = a character, CX = its cell, at mask row nv_lr0, in font
; nv_lfont (0: an 8x8 glyph a byte; 1: the small font, a nibble a cell).
; Keeps CX DX SI
nv_gput:
    push si
    push cx
    push dx
    and al, 7Fh                 ; (bit 7: nv_gtext's value mark)
    cmp al, NV_GDOT             ; (17.12.1.4) the centred dot: glyph 66
    jne .n
    mov al, NV_GDOTG
    jmp short .g
.n:
    cmp al, 96
    jb .u
    sub al, 32
.u:
    sub al, 32
    cmp al, 64
    jb .g
    mov al, '?' - 32
.g:
    xor ah, ah
    mov bx, ax
    mov dx, [nv_lw]             ; (the row step in a register, and nv_lr0 -
    mov di, nv_lmask            ; 0..2 - rows of it added: no MUL a glyph,
    mov ax, [nv_lr0]            ; N8)
.r0:
    dec ax
    js .r0x
    add di, dx
    jmp short .r0
.r0x:
    cmp byte [nv_lfont], 0
    jne .sm
    add di, cx
    mov si, bx
    mov cl, 3
    shl si, cl
    add si, RR_GLYPH_OFF        ; the glyphs: TABLES' (REGULUS-SPEC 13.4)
    push es
    mov es, [rr_ctx + RRC_TABLES]
    cmp bl, NV_GDOTG            ; (the dot: SCR's own eight bytes)
    jne .t8
    push ds
    pop es
    mov si, nv_gdot8
.t8:
    mov cx, 8
.r8:
    mov al, [es:si]
    inc si
    mov [di], al
    add di, dx
    loop .r8
    pop es
    jmp short .x
.sm:
    shr cx, 1                   ; CF: an odd cell, the low nibble
    pushf
    add di, cx
    mov si, bx
    shl si, 1
    add si, bx
    add si, nv_sfont
    mov ch, 3
    popf
    mov cl, 4
    jc .od
.ev:
    lodsb                       ; an even cell: the high nibbles
    mov ah, al
    and al, 0F0h
    or [di], al
    add di, dx
    shl ah, cl
    or [di], ah
    add di, dx
    dec ch
    jnz .ev
    jmp short .x
.od:
    lodsb
    mov ah, al
    shr al, cl
    or [di], al
    add di, dx
    and ah, 0Fh
    or [di], ah
    add di, dx
    dec ch
    jnz .od
.x:
    pop dx
    pop cx
    pop si
    ret

; nv_gstr - ES:SI, CX characters (NUL ends it early) from cell DX on: into
; the mask. -> SI past them, DX the next cell
nv_gstr:
    jcxz .x
.l:
    mov al, [es:si]
    or al, al
    jz .x
    inc si
    push cx
    push es
    mov cx, dx
    call nv_gput
    pop es
    pop cx
    inc dx
    loop .l
.x:
    ret

; nv_gstrd - nv_gstr when the line is drawn (a line only counted, or one
; the teletype passes over, builds no glyphs; the caller takes SI from BX)
nv_gstrd:
    cmp byte [nv_fdraw], 0
    je .x
    cmp byte [nv_lskip], 0
    je nv_gstr
.x:
    ret

; nv_wrap - ES:SI a NUL-ended text, DX the cells there are: CX = the
; characters of its next line (leading spaces skipped), BX -> the rest
nv_wrap:
.sk:
    cmp byte [es:si], ' '
    jne .go
    inc si
    jmp short .sk
.go:
    xor cx, cx
    mov bx, 0FFFFh              ; the last space
    mov di, si
.l:
    cmp cx, dx
    jae .full
    mov al, [es:di]
    or al, al
    jz .end
    cmp al, ' '
    jne .c
    mov bx, cx
.c:
    inc di
    inc cx
    jmp short .l
.end:
    mov bx, di
    ret
.full:
    mov al, [es:di]
    or al, al
    jz .end
    cmp al, ' '
    je .sp
    cmp bx, 0FFFFh
    je .end                     ; no space: broken where it is
    mov cx, bx                  ; at the last space
    lea bx, [si + bx + 1]
    ret
.sp:
    lea bx, [di + 1]
    ret

; nv_tline - the mask (nv_lw bytes, nv_lpt rows) put at byte AX, row BX:
; [0, nv_lsplit) bytes in role nv_link1, the rest in nv_link2, on nv_lpap
nv_tline:
    mov [nv_px], ax
    mov [nv_py], bx
    mov ax, [nv_lpt]
    mov [nv_ph], ax
    mov ax, [nv_lw]
    mov [nv_psst], ax
    mov word [nv_psrc], nv_lmask
    mov al, [nv_lpap]
    mov [nv_ppap], al
    mov cx, [nv_lsplit]
    jcxz .two
    mov [nv_pw], cx
    mov al, [nv_link1]
    mov [nv_pink], al
    call nv_put
    mov ax, [nv_lsplit]
    add [nv_px], ax
    add [nv_psrc], ax
.two:
    mov ax, [nv_lw]
    sub ax, [nv_lsplit]
    jz .x
    mov [nv_pw], ax
    mov al, [nv_link2]
    mov [nv_pink], al
    call nv_put
.x:
    ret

; nv_lset - a line's mask for a box AX bytes wide: nv_lw, cleared, its font
; and rows from the layout, one colour (role AL... nv_link2), no split
nv_lset:
    mov [nv_lw], cx
    mov si, [nv_ly]
    mov ax, [si + LY_FNT]
    mov [nv_lfont], al
    neg al                      ; nv_lr0: 1 for the 8x8 font (0) - a row above
    sbb ax, ax                  ; its glyphs - else 0
    inc ax
    mov [nv_lr0], ax
    mov ax, [si + LY_PT]
    mov [nv_lpt], ax
    mov word [nv_lsplit], 0
    mov byte [nv_link1], NVC_LAB
    mov byte [nv_link2], NVC_VAL
    mov byte [nv_lpap], NVC_BG
    jmp nv_mclr

; nv_cells - CX = a box's bytes -> CX = its cells in the line font
nv_cells:
    cmp byte [nv_lfont], 0
    jne .s
    ret
.s:
    shl cx, 1
    ret

; =============================================================================
; THE FLOW: an entry (SCENE's RRSP_TEXT) laid out line by line into a list
; of SLOTS - each a box's line: x, y, bytes - fields, then the paragraph,
; then the options. nv_flow's state: nv_fsi (the next thing), nv_fstg (0
; fields, 1 the paragraph, 2 options, 3 done), nv_fval (a field's value
; going on, or 0)
; =============================================================================

; nv_fstart - the flow at the entry's fields (after its title)
nv_fstart:
    mov es, [rr_ctx + RRC_SCENE]
    mov si, RRSP + RRSP_TEXT
; nv_fat - the flow at ES:SI, an entry's title, in any segment (the map's
; short scan reads MODELS: nv_mscan): nv_fline reads where it was started
nv_fat:
    mov [nv_fseg], es
.t:
    cmp byte [es:si], 0
    je .e
    inc si
    jmp short .t
.e:
    inc si
    mov [nv_fsi], si
    xor ax, ax
    mov [nv_fval], ax
    mov [nv_fseen], ax
    mov [nv_fstg], al
    mov [nv_fpara], al
    mov [nv_fany], al
    mov byte [nv_fdraw], 1
    ret

; nv_fline - THE NEXT LINE of the flow into the slot (byte AX, row BX, CX
; bytes), drawn when nv_fdraw is 1 (else only counted). nv_fstop: the stage
; the flow ends at (1: fields only; 3: all). -> CF=1: nothing left (the
; slot drawn blank)
nv_fline:
    push ax
    push bx
    mov byte [nv_lskip], 0
    call nv_lset
    mov cx, [nv_lw]
    call nv_cells
    mov [nv_fcw], cx
    mov es, [nv_fseg]           ; (SCENE's RRSP_TEXT; the map's: MODELS)
    mov si, [nv_fsi]
.again:
    mov al, [nv_fstg]
    cmp al, [nv_fstop]
    jae .blank
    cmp al, 1
    je .para
    ja .opt
    cmp word [nv_fval], 0       ; FIELDS
    jne .fv
    mov al, [es:si]
    or al, al
    jnz .fk
    inc si
    mov [nv_fsi], si
    inc byte [nv_fstg]          ; (the fields' end: the paragraph)
    jmp .again
.fk:
    inc si
    cmp al, 16                  ; NO KEY TWICE (a live HULL, then the entry's
    jae .fk1                    ; own), and a compact scan's choice of them
    mov cl, al                  ; (nv_fsel: a ship's hull, shield, weapons)
    mov bx, 1
    shl bx, cl
    test [nv_fseen], bx
    jnz .fsk
    mov dx, [nv_fsel]
    or dx, dx
    jz .fk0
    test dx, bx
    jz .fsk
.fk0:
    or [nv_fseen], bx
.fk1:
    dec al
    push si                     ; the label (nv_tlab's AL'th)
    push es
    push ds
    pop es
    mov si, nv_tlab
    call nv_snthe
    mov cx, 12
    mov dx, 1
    call nv_gstrd
    pop es
    pop si
    mov [nv_fval], si
    mov bx, [nv_ly]
    mov ax, [bx + LY_LW]
    mov [nv_flab], ax
    cmp byte [nv_lfont], 0
    je .l8
    shr ax, 1
.l8:
    mov [nv_lsplit], ax
.fv:
    mov si, [nv_fval]
    mov dx, [nv_fcw]
    sub dx, [nv_flab]
    dec dx
    call nv_wrap
    push bx
    mov dx, [nv_flab]
    call nv_gstrd
    pop bx
    mov si, bx
    cmp byte [es:si], 0
    jne .fm
    inc si                      ; the value's end: the next field
    mov [nv_fsi], si
    mov word [nv_fval], 0
    jmp .draw
.fm:
    mov [nv_fval], si
    jmp .draw
.fsk:
    cmp byte [es:si], 0         ; (a field passed over: to its value's end)
    je .fs1
    inc si
    jmp short .fsk
.fs1:
    inc si
    mov [nv_fsi], si
    jmp .again
.para:
    cmp byte [nv_fpara], 0      ; (the paragraph's first line: a blank one
    jne .pp                     ; between it and the fields - unless the
    mov byte [nv_fpara], 1      ; fields are none)
    cmp byte [nv_fany], 0
    jne .draw
.pp:
    mov al, [es:si]
    or al, al
    jnz .pl
    inc si
    mov [nv_fsi], si
    inc byte [nv_fstg]
    mov byte [nv_fpara], 0
    jmp .again
.pl:
    mov dx, [nv_fcw]
    sub dx, 2
    call nv_wrap
    cmp byte [nv_tdm], 0        ; the teletype's DIRTY mode: only a line the
    je .pt                      ; new characters are in is drawn
    cmp bx, [nv_tlo]
    jbe .ps
    cmp si, [nv_ttl]
    jb .pt
.ps:
    mov byte [nv_lskip], 1
.pt:
    mov ax, [nv_ttl]            ; THE TELETYPE: characters not yet shown are
    sub ax, si                  ; blanks
    jbe .tt0
    cmp cx, ax
    jbe .tt1
    mov cx, ax
    jmp short .tt1
.tt0:
    xor cx, cx
.tt1:
    push bx
    mov dx, 1
    call nv_gstrd
    pop si
    mov [nv_fsi], si
    mov byte [nv_link2], NVC_VAL
    jmp .draw
.opt:
    cmp word [nv_ttl], 0FFFFh   ; (no options while a hail still comes in)
    jne .end
    mov al, [es:si]             ; OPTIONS: db 80h | n, the label, db outcome
    or al, al
    jz .end
    inc si
    mov ah, [nv_tdm]            ; (not in the teletype's dirty mode)
    mov [nv_lskip], ah
    and al, 7Fh
    mov byte [nv_link2], NVC_LAB
    cmp al, [nv_pchoice]
    jne .o1
    mov byte [nv_link2], NVC_SINK
    mov byte [nv_lpap], NVC_SPAP
.o1:
    mov cx, 30
    mov dx, 2
    call nv_gstr
    inc si                      ; (the NUL)
    inc si                      ; (the outcome)
    mov [nv_fsi], si
    jmp .draw
.end:
    mov byte [nv_fstg], 3
.blank:
    pop bx
    pop ax
    cmp byte [nv_fdraw], 0
    je .bx
    cmp byte [nv_tdm], 0
    jne .bx
    call nv_tline
.bx:
    stc
    ret
.draw:
    mov byte [nv_fany], 1
    pop bx
    pop ax
    cmp byte [nv_fdraw], 0
    je .dx
    cmp byte [nv_lskip], 0
    jne .dx
    call nv_tline
.dx:
    clc
    ret

; nv_snthe - AL = n: SI -> the n'th of a list of NUL-ended strings (ES)
nv_snthe:
    or al, al
    jz .x
.l:
    cmp byte [es:si], 0
    je .n
    inc si
    jmp short .l
.n:
    inc si
    dec al
    jnz .l
.x:
    ret

; nv_fbox - the flow into a BOX: AX = x, BX = y, CX = bytes, DX = lines;
; every line drawn (nv_fdraw), the flow going on. Lines nv_fskip are passed
; over first (paging: counted, not drawn). -> nv_flines += lines that had
; something
nv_fbox:
    mov [nv_bx], ax
    mov [nv_by], bx
    mov [nv_bw], cx
    mov [nv_bn], dx
.sk:
    cmp word [nv_fskip], 0
    je .l
    dec word [nv_fskip]
    mov byte [nv_fdraw], 0
    mov ax, [nv_bx]
    mov bx, [nv_by]
    mov cx, [nv_bw]
    call nv_fline
    mov byte [nv_fdraw], 1
    jmp short .sk
.l:
    cmp word [nv_bn], 0
    je .x
    mov ax, [nv_bx]
    mov bx, [nv_by]
    mov cx, [nv_bw]
    call nv_fline
    mov si, [nv_ly]
    mov ax, [si + LY_PT]
    add [nv_by], ax
    dec word [nv_bn]
    jmp short .l
.x:
    ret

; nv_fcount - how many lines the flow from here still has in boxes CX bytes
; wide (nothing drawn) -> AX
nv_fcount:
    mov [nv_bw], cx
    mov byte [nv_fdraw], 0
    xor ax, ax
.l:
    push ax
    xor ax, ax
    xor bx, bx
    mov cx, [nv_bw]
    call nv_fline
    pop ax
    jc .x
    inc ax
    cmp ax, 60
    jb .l
.x:
    mov byte [nv_fdraw], 1
    ret

; nv_title - the title bar: AX = x, BX = y, CX = bytes, DX = its rows; the
; text nv_tb (NUL-ended) in the 8x8 glyphs, a page "n/m" at its right
; when nv_pnpg > 1
nv_title:
    push ax
    push bx
    push dx
    mov [nv_lw], cx
    call nv_mclr
    mov byte [nv_lfont], 0
    mov si, [nv_ly]
    mov ax, [si + LY_TG]
    mov [nv_lr0], ax
    push ds
    pop es
    mov si, nv_tb
    mov cx, [nv_lw]
    dec cx
    mov dx, 1
    call nv_gstr
    cmp byte [nv_pnpg], 1
    jbe .np
    mov cx, [nv_lw]
    sub cx, 4
    mov al, [nv_ppage]
    add al, '1'
    call nv_gput
    inc cx
    mov al, '/'
    call nv_gput
    inc cx
    mov al, [nv_pnpg]
    add al, '0'
    call nv_gput
.np:
    pop dx
    pop bx
    pop ax
    mov [nv_lpt], dx
    mov word [nv_lsplit], 0
    mov byte [nv_link2], NVC_TINK
    mov byte [nv_lpap], NVC_TPAP
    jmp nv_tline

; nv_tbset - nv_tb = DS:SI then ES:DI's text (each NUL-ended; DI 0: none),
; 30 characters at most
nv_tbset:
    push es
    push ds
    pop es
    push di
    mov di, nv_tb
    call .cp
    pop si
    pop es
    or si, si
    jz .z
.c2:
    mov al, [es:si]
    or al, al
    jz .z
    cmp di, nv_tb + 30
    jae .z
    mov [di], al
    inc si
    inc di
    jmp short .c2
.z:
    mov byte [di], 0
    ret
.cp:
    lodsb
    or al, al
    jz .r
    stosb
    jmp short .cp
.r:
    ret

; nv_msg - the 20-cell MESSAGE SLOT under the view, written straight (no
; HUD stage runs on NAV's screens): DS:SI's text, centred
nv_msg:
    push si
    mov cx, 20
    call nv_lset0
    pop si
.n:
    cmp byte [si + bx], 0       ; (BX 0: its length)
    je .c
    inc bx
    jmp short .n
.c:
    mov dx, 20
    sub dx, bx
    shr dx, 1
    mov cx, bx
    call nv_gstr
    mov si, [nv_ly]
    mov ax, [si + LY_MX]
    mov bx, [si + LY_MY]
    mov word [nv_lpt], 8
    jmp nv_tline
nv_lset0:                       ; an 8x8 line of CX bytes, rows 0.., white
    mov [nv_lw], cx
    call nv_mclr
    xor bx, bx
    mov byte [nv_lfont], 0
    mov [nv_lr0], bx
    mov [nv_lsplit], bx
    mov byte [nv_link2], NVC_VAL
    mov byte [nv_lpap], NVC_BG
    ret

; =============================================================================
; THE ENTRY: looked up in the TEXT part (MODELS) and copied into SCENE's
; panel record with its LIVE fields first (17.12)
; =============================================================================

; nv_tfind - BL = a kind (RRT_TK_*), BH = its id -> CF=0: SI -> the entry
; in MODELS (ES = MODELS). A GENERATED system's (head byte 9, GENVER, not
; 0) POI scans and station hails are no rows: nv_texp expands one (18.9)
; - but THE REGULUS SYSTEM's body (18.26.3) is authored, its rows keyed by
; record index as KESTREL's were.
; A SHIP's is no row either (RR_ABI 102, 19.11.3): THE TOPIC STORE's SHIPS
; kind SCAN, copied by the spine into MODELS' RRT_SHIPBUF
nv_tfind:
    cmp bl, RRT_TK_POI
    je .g
    cmp bl, RRT_TK_HAIL
    je .g
    cmp bl, RRT_TK_SHIP
    jne nv_trow
    mov es, [rr_ctx + RRC_MODELS]
    mov di, RRT_SHIPBUF
    mov si, di
    mov bl, RRK_SHIPS_SCAN
    mov al, RRK_SHIPS
    mov cx, RRT_SHIPROOM
    RR_SVC RRSV_TENTRY          ; (CF: the spine's)
    ret
.g:
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [es:SY + 9], 0
    je nv_trow
    cmp bh, NV_REGN             ; THE REGULUS BODY (18.26.3): a record whose
    jae nv_texp                 ; star is the sphere has its first NV_REGN
    mov al, [es:SYP + 15]       ; POIs' entries AUTHORED (the gates its node
    and al, 15                  ; draws are expanded as any system's)
    cmp al, RRBD_DYSON
    jne nv_texp
    call nv_trow
    jnc .x
    mov es, [rr_ctx + RRC_STATE]    ; (no row: the template's)
    jmp nv_texp
.x:
    ret
; nv_trow - the same, the TEXT part's index only
nv_trow:
    mov es, [rr_ctx + RRC_MODELS]
    cmp word [es:0], 'RR'
    jne .no
    cmp word [es:2], 'T' | (1 << 8)
    jne .no
    mov cl, [es:6]
    xor ch, ch
    mov si, 8
    jcxz .no
.l:
    cmp [es:si], bx
    je .got
    add si, 4
    loop .l
.no:
    stc
    ret
.got:
    mov si, [es:si + 2]
    clc
    ret

; =============================================================================
; THE EXPANDER (REGULUS-SPEC 18.9, rrgal.expand byte for byte): a generated
; POI's entry made from its kind's TEMPLATE (the TEXT part's TK_TPL rows)
; and the record, into MODELS' expansion buffer (RRT_EXPBUF: the loader's
; room's end, free once the door has read the part) - so every caller
; reads it where it reads an authored entry
; =============================================================================

; nv_texp - BL = RRT_TK_POI (its scan) or RRT_TK_HAIL (a station's hail), BH
; = the POI, ES = STATE -> CF=0: SI -> the entry, ES = MODELS; CF=1 none
; (a hail asked of no station, no TEXT part). Clobbers AX BX CX DX DI
; nv_xhome - BL = a station's POI -> BX it, DL bit 0 the system's FIRST
; station, bit 1 the run's HOME node (fu_stock's: 3 the start station,
; 27.6.1), DH the node (0FFh out of a run); ES = STATE (17.12.1.6: the
; map's SERVICES page asks it too). Clobbers AX CL SI
nv_xhome:
    xor bh, bh
    xor dl, dl                  ; DL: bit 0 the first station, bit 1 the
    mov es, [rr_ctx + RRC_STATE] ; run's home node (fu_stock, 27.5)
    xor si, si                  ; the first station: this one?
.f:
    cmp byte [es:SYP + si + 5], NVK_STATION
    je .f1
    add si, 16
    jmp short .f
.f1:
    mov cl, 4
    shr si, cl
    cmp si, bx
    jne .f2
    inc dx
.f2:
    mov dh, 0FFh                ; (DH: the node, 0FFh out of a run)
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .h
    cmp word [es:RRST_RUN + RRRN_MAGIC], 'RN'
    jne .h
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov dh, al
    cmp al, [es:RRST_RUN + RRRN_GAL + 1]
    jne .h
    or dl, 2
.h:
    ret
; nv_xfuel - the expander's FUEL (F1, rrgal._fuel_of): AL = 1 when the POI
; nv_xi still HAS jump fuel - rrfuel.inc's fu_stock on STATE (the system's
; first station, the run's home node: 27.5) past what the run has bought there
; (fu_sold, 19.18.10) - else 0. DS = ours. Keeps ES DI
nv_xfuel:
    push es
    push di
    mov bl, [nv_xi]
    call nv_xhome
    push ds
    push ds                     ; (ES = ours: fu_stock and fu_sold are NAV's
    pop es                      ; exports, 17.21.1 - their thunks read
    mov ds, [rr_ctx + RRC_STATE] ; through ES)
    call nv_poi                 ; SI -> POI BX
    call fu_stock
    mov cl, al                  ; (its stock; the lanes bought there)
    xor al, al
    cmp dh, 0FFh
    je .s
    mov al, dh
    mov ah, bl
    call fu_sold
.s:
    cmp cl, al
    mov al, 0
    jbe .y
    inc ax
.y:
    pop ds
    pop di
    pop es
    ret

nv_texp:
    mov [nv_xk], bl
    mov [nv_xi], bh
    mov bl, bh                  ; its record
    call nv_bx16
    mov cx, 16
    xor si, si
.c:
    mov al, [es:SYP + bx + si]
    mov [nv_xp + si], al
    inc si
    loop .c
    cmp byte [nv_xk], RRT_TK_HAIL
    jne .k
    cmp byte [nv_xp + 5], NVK_STATION
    jne .no
.k:
    mov dx, [es:SY + 10]        ; THE HASHES: mix(seed, i + 1), mix(seed, 1)
    mov al, [nv_xi]
    xor ah, ah
    inc ax
    call .mix
    mov [nv_xh], ax
    mov ax, 1
    call .mix
    mov [nv_xh0], ax
    xor bx, bx                  ; THE COUNTS: planets, gates
    mov [nv_xnpl], bx           ; (and nv_xngt)
.n:
    cmp bl, [es:SY + 3]
    jae .n3
    call nv_si16
    mov al, [es:SYP + si + 5]
    cmp al, NVK_PLANET
    jne .n1
    inc byte [nv_xnpl]
.n1:
    cmp al, NVK_GATE
    jne .n2
    inc byte [nv_xngt]
.n2:
    inc bx
    jmp short .n
.n3:
    mov bl, [nv_xi]             ; THE NAMES: its, the star's, its parent's
    mov di, nv_xname
    call .nm
    xor bl, bl
    mov di, nv_xstar
    call .nm
    mov bl, [nv_xp + 13]
    cmp bl, 0FFh
    jne .np
    xor bl, bl
.np:
    mov di, nv_xpar
    call .nm
    mov ax, [nv_xp]             ; THE BAND: the first whose range (+-
    mov [nv_xv], ax             ; BAND_SLACK) holds isqrt(x^2 + y^2)
    mov ax, [nv_xp + 2]
    mov [nv_xv + 2], ax
    mov word [nv_xv + 4], 0
    mov si, nv_xv
    call nv_rng3                ; (DS = ours: NAV's, a state row - rrnavx.inc)
    xor bx, bx
.b:
    cmp bl, RRT_NBAND - 1
    jae .b2
    mov si, bx
    shl si, 1
    shl si, 1
    cmp ax, [nv_xband + si]
    jb .b1
    cmp ax, [nv_xband + si + 2]
    jbe .b2
.b1:
    inc bx
    jmp short .b
.b2:
    mov [nv_xbnd], bl
    call nv_xlane               ; (a run's gate: its lane, G5)
    mov bx, RRT_TK_TPL          ; THE ROWS: the word lists...
    call nv_trow
    jc .no
    mov [nv_xw], si
    mov bh, RRT_TPL_HAIL        ; ...and the template: a hail's, or the
    cmp byte [nv_xk], RRT_TK_HAIL   ; kind's variant (h >> 8) mod its count
    je .t
    mov ch, [nv_xp + 5]
    shl ch, 1
    shl ch, 1
    xor cl, cl                  ; CL = the kind's variants
.v:
    mov bh, ch
    or bh, cl
    mov bl, RRT_TK_TPL
    push cx
    call nv_trow
    pop cx
    jc .v1
    inc cl
    cmp cl, 4
    jb .v
.v1:
    or cl, cl
    jz .no
    mov al, [nv_xh + 1]
    xor ah, ah
    div cl
    mov bh, ch
    or bh, ah
.t:
    mov bl, RRT_TK_TPL
    call nv_trow
    jc .no
    mov di, RRT_EXPBUF
    cld
    es lodsw
    stosw
    call .str                   ; the title
.f:
    es lodsb
    stosb
    or al, al
    jz .p
    call .str
    jmp short .f
.p:
    call .str                   ; the paragraph
.o:
    es lodsb
    stosb
    or al, al
    jz .ok
.o1:
    es lodsb
    stosb
    or al, al
    jnz .o1
    es lodsb
    stosb
    jmp short .o
.ok:
    mov si, RRT_EXPBUF
    clc
    ret
.no:
    stc
    ret
; .mix - AX = b, DX = a -> AX = mix(a, b): three LCG steps of a ^ (b 40503).
; Keeps DX
.mix:
    push dx
    mov cx, 40503
    mul cx
    pop dx
    xor ax, dx
    push dx
    mov cx, 3
.mx:
    push cx
    mov cx, 25173
    mul cx
    add ax, 13849
    pop cx
    loop .mx
    pop dx
    ret
; .nm - BL = a POI, DI -> 9 bytes of ours: its name, NUL-ended. Keeps ES
.nm:
    push es
    push di
    call nv_poiname
    pop di
    mov si, nv_nbuf
.nm1:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    or al, al
    jnz .nm1
    pop es
    ret
; .str - ES:SI a template's string -> ES:DI, each code byte its value, the
; NUL too; SI and DI past them
.str:
    es lodsb
    or al, al
    jz .s9
    cmp al, RRT_NSUB
    ja .s1
    push si
    call .sub
    pop si
    jmp short .str
.s1:
    stosb
    jmp short .str
.s9:
    stosb
    ret
; .sub - AL = a code (1..RRT_NSUB): its value at ES:DI, DI past it
.sub:
    mov si, nv_xname
    cmp al, 1                   ; NAME
    je .zs
    mov si, nv_xstar
    cmp al, 2                   ; STAR
    je .zs
    mov si, nv_xpar
    cmp al, 3                   ; PARENT
    je .zs
    mov bl, al
    mov bh, 4                   ; FACTION: list 4 [its faction]
    mov al, [nv_xp + 10]
    cmp bl, 4
    je .wd
    mov bh, 2                   ; BAND: list 2 [its band]
    mov al, [nv_xbnd]
    cmp bl, 5
    je .wd
    mov bh, 3                   ; SIZE: list 3 [r < 30, < 80, else]
    xor al, al
    mov dx, [nv_xp + 6]
    cmp bl, 6
    jne .u7
    cmp dx, 30
    jb .wd
    inc ax
    cmp dx, 80
    jb .wd
    inc ax
    jmp .wd
.u7:
    cmp bl, 7                   ; DEST: a run's gate's far node (G5, 18.19),
    jne .u8                     ; else list 5 [0] (a gate with no lane)
    mov si, nv_xdn
    cmp byte [nv_xdst], 0FFh
    jne .zs
    mov bh, 5
    xor al, al
    jmp .wd
.u8:
    mov ax, [nv_xsec]           ; SECS: the lane's, or the default
    cmp byte [nv_xdst], 0FFh
    jne .u8a
    mov ax, RRT_SECS_NONE
.u8a:
    cmp bl, 8
    je .dec
    mov al, [nv_xh0 + 1]        ; their length]
    xor ah, ah
    mov cl, RRT_NHUE
    div cl
    mov al, ah
    mov bh, 0
    cmp bl, 9
    je .wd
    mov bh, 1
    cmp bl, 10
    je .wd
    mov al, [nv_xnpl]           ; NPL, NGATE: the counts
    xor ah, ah
    cmp bl, 11
    je .dec
    mov al, [nv_xngt]
    cmp bl, 12
    je .dec
    mov ax, [nv_xp + 6]         ; SPAN: radius / 10
    cmp bl, 13
    jne .u14
    xor dx, dx
    mov cx, 10
    div cx
    jmp short .dec
.u14:
    cmp bl, 16                  ; KIND (GENVER 5, 17.1.2): list 7 [a FORM's
    jne .u14k                   ; RRBD_ kind + 5, else the kind - 1]
    mov bh, 7
    mov al, [nv_xp + 15]
    and al, 0Fh
    jz .u14j
    add al, 5
    jmp .wd
.u14j:
    mov al, [nv_xp + 5]
    dec al
    jmp .wd
.u14k:
    cmp bl, 15                  ; FUEL (F1): list 6 [the station stocks
    jne .u15                    ; jump fuel] - fu_stock
    call nv_xfuel
    mov bh, 6
    jmp .wd
.u15:
    mov ax, [nv_xh]             ; AGE: 40 + (h & 127)
    and ax, 127
    add ax, 40
.dec:
    push di
    mov di, nv_xd
    call nv_sdec
    mov byte [di], 0
    pop di
    mov si, nv_xd
.zs:
    lodsb
    or al, al
    jz .z9
    stosb
    jmp short .zs
.z9:
    ret
.wd:                            ; list BH, word AL of it (MODELS) to ES:DI
    mov ah, al
    mov si, [nv_xw]
.w1:
    or bh, bh
    jz .w3
    mov cl, [es:si]             ; a list passed: its count, its words
    inc si
.w2:
    or cl, cl
    jz .w2e
    call .skip
    dec cl
    jmp short .w2
.w2e:
    dec bh
    jmp short .w1
.w3:
    inc si                      ; the list's count
    mov cl, ah
.w4:
    or cl, cl
    jz .w5
    call .skip
    dec cl
    jmp short .w4
.w5:
    es lodsb
    or al, al
    jz .z9
    stosb
    jmp short .w5
.skip:                          ; ES:SI past a NUL-ended word
    es lodsb
    or al, al
    jnz .skip
    ret

