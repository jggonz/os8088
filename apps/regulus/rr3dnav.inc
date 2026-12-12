; =============================================================================
; os8088 - apps/regulus/rr3dnav.inc - REGULUS RUN, R3D's NAV EXTENSION
;
; %included by rr3d.asm, all four builds. REGULUS-SPEC 17.9: a packet
; with RRSF_NAVX in RRSC_FLAGS carries the NAV extension at RRSNX - MARKERS
; round points of interest, the dust as STREAKS, a SUB-WINDOW - and unlocks
; two fields of the packet itself: a planet's PHASE (RRSB_PHASE) and a LARGE
; object (RRSOL_BIG, its growth). tools/rrrender.py is the specification
; (marker_lines, streak_lines, sub_geom, phase_vtx, mesh_transform's "big").
;
; THE COST RULE (5.4): a packet without the flag runs not one instruction of
; this file. Its flags byte fails the compare r3_draw always made, so only a
; packet that is not the plain frame's reaches r3_draw.exo, whose one test
; sends a NAVX packet to r3_nvdoor. Everything else is PATCHED in for that
; frame - the extension's door made a JMP to r3_nvxtra, the dust's CALL to
; r3_nvdust, and from there the dust plot's (streaks), the transform's (a
; large object), a planet's search's end (a phase) and the lines' (the
; markers) - and r3_lndrawn, which the frame always reaches, puts every one
; back. The sub-window is GEOMETRY: r3_setgeom1 sets it (and the list's CALL
; to r3_dirtys) when the window changes, and a mode set ends it.
; =============================================================================
R3_NSTRK    equ 12                  ; rrrender STREAK_MAX
R3_SLMAX    equ 64                  ; rrrender STREAK_LMAX
R3_PHFULL   equ 127                 ; rrrender PHASE_FULL
R3_PHRIM    equ 108                 ; rrrender PHASE_RIM
%ifndef R3_MKEH
R3_MKEH     equ 24                  ; rrrender MARK_EDGE_HALF: a marker this
%endif                              ; large is its edges, a smaller its box
%if R3_P16 == 0                       ; a streak's line: its own walk
 %define R3_STKLN r3_stkln
%else
 %define R3_STKLN R3_LINE
%endif
%ifndef R3_MKTICK
R3_MKTICK   equ 0                   ; rrrender MARK_TICK: corner ticks
%endif
%if R3_MKEH < 4 || RRSC_DUSTSZ & 1
 %error "rr3dnav: a large marker's half is 4 at least; the dust's copy is in words"
%endif

%if (..@r3_xine - ..@r3_xin) != 3 || (..@r3_xse - ..@r3_xs) != 4
 %error "rr3dnav: the extension's door is a near JMP, the range read four bytes"
%endif

; r3_nvdoor - r3_draw for a NAVX packet (ES = SCENE), after r3_ilframe: drawn
; already, as r3_draw's .ext; a new SUB-WINDOW makes the geometry afresh (no
; history: the panel owns what was on the view); then the extension's door is
; made a JMP to r3_nvxtra and the frame goes on
r3_nvdoor:
    mov ax, [es:RRSC_SEQ]
    cmp ax, [es:RRSC_DRAWN]
    jne .d
    jmp r3_draw.ext
.d:
    mov ax, [es:RRSNX + RRSNX_SUBX] ; x, y
    mov dx, [es:RRSNX + RRSNX_SUBW] ; w, h: none when either is 0
    or dl, dl
    jz .n
    or dh, dh
    jnz .s
.n:
    xor ax, ax
    xor dx, dx
.s:                                  ; (STN's RRSLH_VIEW: r3_draw's, any packet)
    cmp ax, [r3_sub]
    jne .c
    cmp dx, [r3_sub + 2]
    je .p
.c:
    mov [r3_sub], ax
    mov [r3_sub + 2], dx
    call r3_setgeom1
    cmp byte [r3_fmt], 0
    jne .r
    jmp r3_ok
.r:
    mov es, [rr_ctx + RRC_SCENE]
.p:
    mov byte [..@r3_xjz], 0EBh      ; the door: JMP, to r3_nvxtra
    mov word [..@r3_xin + 1], r3_nvxtra - ..@r3_xine
    jmp r3_draw.go

; r3_subgeom - r3_setgeom's: the SUB-WINDOW in r3_sub (rrrender.sub_geom) -
; one that fits (x + w within the view's bytes, y + h its rows, y a multiple
; of 4, x and w even) is a view of w bytes and h rows whose first byte is
; the view's (x, y): r3_w, r3_w2, r3_h, r3_h2 and r3_suboff; the dirty list
; moved there (r3_dirtys) or, on the card, its row arithmetic (r3_hrow's
; VY and VXB). Else the whole view. Clobbers AX, CX, DX
r3_subgeom:
    push bx
    mov word [r3_suboff], 0
    mov byte [r3_subon], 0
    mov ax, [r3_sub + 2]            ; AL = w, AH = h
    or al, al
    jz .w
    or ah, ah
    jz .w
    mov dx, [r3_sub]                ; DL = x, DH = y
    test dh, 3
    jnz .w
    mov cl, dl
    or cl, al
    test cl, 1
    jnz .w
    mov bl, dl                      ; x + w <= the view's bytes
    xor bh, bh
    mov cl, al
    xor ch, ch
    add bx, cx
    push ax
    mov ax, [r3_w]
    mov cl, R3_SH
    shr ax, cl
    cmp bx, ax
    pop ax
    ja .w
    mov bl, dh                      ; y + h <= its rows
    xor bh, bh
    mov cl, ah
    xor ch, ch
    add bx, cx
    cmp bx, [r3_h]
    ja .w
    mov byte [r3_subon], 1
    push ax
    xor ah, ah
    mov cl, R3_SH
    shl ax, cl
    mov [r3_w], ax
    shr ax, 1
    mov [r3_w2], ax
    pop ax
    mov al, ah
    xor ah, ah
    mov [r3_h], ax
    shr ax, 1
    mov [r3_h2], ax
%if R3_HC
    mov al, dh                      ; the card's: VY + y, VXB + x
    xor ah, ah
    add ax, [G(RRG_VY)]
    mov [r3_hvy], ax
    mov al, dl
    xor ah, ah
    add ax, [G(RRG_VXB)]
    mov [r3_hvxb], ax
    mov word [..@r3_hry - 2], r3_hvy
    mov word [..@r3_hrx - 2], r3_hvxb
%else
    mov al, dh                      ; y * stride + x
    xor ah, ah
    mul word [r3_stride]
    add al, [r3_sub]
    adc ah, 0
    mov [r3_suboff], ax
 %if R3_PG == 0
    mov word [..@r3_dlc - 2], r3_dirtys - ..@r3_dlc
 %endif
%endif
    pop bx
    ret
.w:
%if R3_HC
    mov word [..@r3_hry - 2], G(RRG_VY)
    mov word [..@r3_hrx - 2], G(RRG_VXB)
%elif R3_PG == 0
    mov word [..@r3_dlc - 2], r3_dirty - ..@r3_dlc
%endif
    pop bx
    ret

%if R3_PG == 0
; r3_dirtys - r3_dirty for a SUB-WINDOW: the list made in the window's
; coordinates, then every rectangle, piece and dust byte moved to the
; window's place in the view (rrrender.render)
r3_dirtys:
    call r3_dirty
    mov es, [rr_ctx + RRC_COMPOSE]
    mov dx, [r3_sub]                ; DL = x bytes, DH = y rows
    mov cl, [es:RRD_NRECT]
    and cl, 7Fh                     ; (RRDN_ILACE: the count's flag)
    mov si, RRD_RECT
    call .mv
    mov cl, [es:RRD_NLRECT]
    mov si, RRD_LRECT
    call .mv
    mov cl, [es:RRD_NDUST]
    mov si, RRD_DUST
    xor ch, ch
    jcxz .x
.d:
    add [es:si], dx                 ; (x byte, row)
    inc si
    inc si
    loop .d
.x:
    ret
.mv:
    xor ch, ch
    jcxz .x
.m:
    add [es:si], dx                 ; (x byte, row, w, h)
    add si, 4
    loop .m
    ret
%endif

; r3_nvxtra - the extension's door in a NAVX frame (ES = SCENE): the NAV
; extension copied; each LARGE object's bits kept aside (its level left
; bare) and the transform's CALL to r3_xformn; a planet's PHASE and the jump
; to r3_phx at its search's end; the dust's CALL to r3_nvdust - then
; r3_xtra, the flash and the marks as in any frame
r3_nvxtra:
    push ds
    push es
    pop ds
    pop es
    mov si, RRSNX
    mov di, r3_nvx
    mov cx, RRSNX_SIZE / 2
    rep movsw
    push ds
    push es
    pop ds
    pop es
    mov si, r3_sc + RRSC_OBJ + RRSO_LEVEL
    xor bx, bx
    xor dx, dx                      ; DL = any large
.o:
    mov al, [si]
    xor ah, ah
    test al, RRSOL_BIG
    jz .ob
    mov ah, al
    and al, RRSOL_LEV
    mov [si], al
    inc dx
.ob:
    mov [r3_big + bx], ah
    add si, RRSO_SIZE
    inc bx
    cmp bx, RRSC_MAXOBJ
    jb .o
    or dl, dl
    jz .ph
    mov word [..@r3_xfc - 2], r3_xformn - ..@r3_xfc
.ph:
    cmp byte [r3_sc + RRSC_BD + RRSB_KIND], RRBD_PLANET
    jne .ds
    mov al, [r3_sc + RRSC_BD + RRSB_PHASE]
    or al, al
    jz .ds
    cmp al, -R3_PHRIM               ; (signed: -128 .. -109 drawn as -108)
    jge .pc
    mov al, -R3_PHRIM
.pc:
    mov [r3_phase], al
    mov byte [..@r3_pks], 0E9h      ; JMP r3_phx
    mov word [..@r3_pks + 1], r3_phx - (..@r3_pks + 3)
.ds:
    mov word [..@r3_dsc - 2], r3_nvdust - ..@r3_dsc
    mov es, [rr_ctx + RRC_SCENE]
    jmp r3_xtra

; r3_lndrawn - the lines' CALL in a NAVX frame: every patch put back, the
; lines, the marks, and after the streaks' slots the MARKERS: their pieces
; (r3_marker) packed eight to a line slot (rrrender.marker_pieces, _slots)
r3_lndrawn:
    mov word [..@r3_mcall - 2], r3_drawobj - ..@r3_mcall
    mov word [..@r3_lcall - 2], r3_lndraw - ..@r3_lcall
    mov byte [..@r3_xjz], 75h       ; JNZ
    mov word [..@r3_xin + 1], r3_xtra - ..@r3_xine
    mov word [..@r3_dsc - 2], r3_dstep - ..@r3_dsc
    mov word [..@r3_dpc - 2], r3_dplot - ..@r3_dpc
    mov word [..@r3_xfc - 2], r3_xform - ..@r3_xfc
    mov byte [..@r3_pks], 0A1h      ; MOV AX, [r3_pks]
    mov word [..@r3_pks + 1], r3_pks
    call r3_lndraw
    cmp byte [r3_nmk], 0
    je .s
    call r3_mkdraw
.s:
    mov al, [r3_nstk]               ; the streaks' slots (r3_stkdraw's): a
    add al, 7                       ; piece each, eight a slot
    mov cl, 3
    shr al, cl
    add [r3_nln], al
    mov cl, [r3_nvx + RRSNX_NMARK]
    cmp cl, RRSNX_MAXMARK
    jbe .c
    mov cl, RRSNX_MAXMARK
.c:
    or cl, cl
    jnz .m
    jmp short .fd
.m:
    mov es, [r3_dseg]
    mov al, R3_LMAXP * 4            ; DI -> the markers' first piece
    mul byte [r3_nln]
    mov di, [r3_lpc]
    add di, ax
    push di
    xor ch, ch
    mov si, r3_nvx + RRSNX_MARK
.k:
    push cx
    push si
    call r3_marker
    pop si
    pop cx
    add si, RRSNM_SIZE
    loop .k
    pop ax                          ; DI = the pieces made, into slots of 8
    sub di, ax
    shr di, 1
    shr di, 1
    mov bl, [r3_nln]
    xor bh, bh
    add bx, [r3_lnc]
.f:
    mov ax, R3_LMAXP
    cmp di, ax
    ja .g
    mov ax, di
.g:
    mov [bx], al
    inc bx
    inc byte [r3_nln]
    sub di, R3_LMAXP
    jg .f
.fd:
    cmp byte [r3_nfd], 0            ; the DEBRIS FIELDS last (12.10.7)
    jne r3_fddraw
    ret

; r3_marker - SI -> a marker, DI -> its first piece: rrrender.marker_lines,
; each a row or a column in the ink's dot colour (R3_LSPAN, r3_mkv), and
; marker_pieces at DI - its box, or its edges (or with R3_MKTICK its
; corners) when it is large. -> DI past its pieces
r3_marker:
    mov bl, [si + RRSNM_INK]
    xor bh, bh
    mov al, [r3_dsol + bx]
    mov [r3_lsol], al
    mov ah, al                      ; (a row's pattern: the solid byte)
    mov [r3_lpat], ax
    mov [r3_lpat + 2], ax
    mov ax, [si + RRSNM_X]
    mov [r3_mkx], ax
    mov ax, [si + RRSNM_Y]
    mov [r3_mky], ax
    mov bl, [si + RRSNM_STYLE]
    mov [r3_mks], bl
    mov al, [si + RRSNM_HALF]
    xor ah, ah
    mov cx, ax
    mov word [r3_mkd], 0
%if R3_MKTICK
    mov byte [r3_mktk], 0
%endif
    or bl, bl
    jnz .sq
    mov ax, 1                       ; GLARE: its box (x-1, y-1, x+2, y+2)
    mov cx, ax
    mov [r3_mkw], ax
    jmp short .wh
.sq:
    mul word [r3_hwq]               ; hw = (half * hwq) >> 8
    mov al, ah
    mov ah, dl
    mov [r3_mkw], ax
    cmp bl, RRNM_SELECT             ; SELECT (half >= 4): d = (2 hwq) >> 8
    jne .wh
    cmp cx, 4
    jb .wh
    mov ax, [r3_hwq]
    shl ax, 1
    mov al, ah
    xor ah, ah
    mov [r3_mkd], ax
.wh:
    mov [r3_mkh], cx
    mov ax, [r3_mkx]                ; the box: x0, x1 (exclusive), y0, y1
    sub ax, [r3_mkw]
    mov [r3_mbx0], ax
    mov ax, [r3_mkx]
    add ax, [r3_mkw]
    inc ax
    mov [r3_mbx1], ax
    mov ax, [r3_mky]
    sub ax, cx
    mov [r3_mby0], ax
    mov ax, [r3_mky]
    add ax, cx
    inc ax
    mov [r3_mby1], ax
%if R3_MKTICK
    or bl, bl                       ; CORNERS (a large square): a = (half >>
    jz .nt                          ; 2) + 1, aw = (a hwq) >> 8
    cmp cx, R3_MKEH
    jb .nt
    mov byte [r3_mktk], 1
    mov ax, cx
    shr ax, 1
    shr ax, 1
    inc ax
    mov [r3_mka], ax
    mul word [r3_hwq]
    mov al, ah
    mov ah, dl
    mov [r3_mkaw], ax
.nt:
%endif
    ; --- the pieces (rrrender.marker_pieces) -------------------------------
%if R3_P16 == 0                     ; (the planar card: its box, always)
    or bl, bl
    jz .one
    cmp cx, R3_MKEH
    jae .edges
%endif
.one:
    call .bx0                       ; its box: one piece
    call .put
    jmp .draw
%if R3_P16 == 0
.edges:
 %if R3_MKTICK
    mov ax, [r3_mkaw]               ; CORNERS: ex = d + aw + 1, ey = f + a + 1
    add ax, [r3_mkd]
    inc ax
    mov [r3_mke], ax
    mov ax, [r3_mka]
    inc ax
    cmp word [r3_mkd], 0
    je .ey
    inc ax
    inc ax
.ey:
    mov [r3_mkt], ax
    call .bx0                       ; top-left: (x0, y0, x0 + ex, y0 + ey)
    mov cx, ax
    add cx, [r3_mke]
    mov dx, bx
    add dx, [r3_mkt]
    call .put
    call .bx0                       ; top-right: (x1 - ex, y0, x1, y0 + ey)
    mov ax, cx
    sub ax, [r3_mke]
    mov dx, bx
    add dx, [r3_mkt]
    call .put
    call .bx0                       ; bottom-left: (x0, y1 - ey, x0 + ex, y1)
    mov cx, ax
    add cx, [r3_mke]
    mov bx, dx
    sub bx, [r3_mkt]
    call .put
    call .bx0                       ; bottom-right: (x1 - ex, y1 - ey, x1, y1)
    mov ax, cx
    sub ax, [r3_mke]
    mov bx, dx
    sub bx, [r3_mkt]
    call .put
%else
    mov ax, 1                       ; EDGES: t = 3, e = d + 1 for SELECT's
    mov cx, ax                      ; doubled square, else 1 and 1
    cmp word [r3_mkd], 0
    je .te
    mov al, 3
    add cx, [r3_mkd]
.te:
    mov [r3_mkt], ax
    mov [r3_mke], cx
    call .bx0                       ; top: (x0, y0, x1, y0 + t)
    mov dx, bx
    add dx, [r3_mkt]
    call .put
    call .bx0                       ; bottom: (x0, y1 - t, x1, y1)
    mov bx, dx
    sub bx, [r3_mkt]
    call .put
    call .bx0                       ; left: (x0, y0 + t, x0 + e, y1 - t)
    mov cx, ax
    add cx, [r3_mke]
    call .lr
    call .bx0                       ; right: (x1 - e, y0 + t, x1, y1 - t)
    mov ax, cx
    sub ax, [r3_mke]
    call .lr
%endif
    cmp byte [r3_mks], RRNM_EDGE    ; EDGE: its centre, (x, y, x + 1, y + 1)
    jne .draw
    mov ax, [r3_mkx]
    mov cx, ax
    inc cx
    mov bx, [r3_mky]
    mov dx, bx
    inc dx
    call .put
%endif
    ; --- the lines (rrrender.marker_lines) ---------------------------------
.draw:
    push di
    cmp byte [r3_mks], 0
    jne .dsq
    mov cx, 1                       ; GLARE: (x-1..x+1, y), (x, y-1..y+1)
    xor dx, dx
    call .ln
    xor cx, cx
    mov ax, -1
    mov dx, 1
    call .lnv
    pop di
    ret
.dsq:
    call .square
    cmp word [r3_mkd], 0
    je .e
    mov ax, [r3_mkd]                ; SELECT: hw - d, half - 2 inside it
    sub [r3_mkw], ax
    sub word [r3_mkh], 2
    call .square
.e:
    cmp byte [r3_mks], RRNM_EDGE
    jne .x
    xor cx, cx                      ; EDGE: its centre pixel
    xor dx, dx
    call .lnv0
.x:
    pop di
    ret
%if R3_MKTICK == 0
.lr:                                ; a side's rows: y0 + t .. y1 - t
    add bx, [r3_mkt]
    sub dx, [r3_mkt]
%endif
.put:                               ; (AX, BX, CX, DX) -> the piece at DI
    xor si, si
    mov [di], si
    mov [di + 2], si
    call r3_pxbox
    add di, 4
    ret
.bx0:                               ; AX, BX, CX, DX = x0, y0, x1, y1
    mov ax, [r3_mbx0]
    mov bx, [r3_mby0]
    mov cx, [r3_mbx1]
    mov dx, [r3_mby1]
    ret
; .square - the outline of [x - mkw, x + mkw] x [y - mkh, y + mkh] (or, with
; R3_MKTICK and a large one, its corners)
.square:
%if R3_MKTICK
    cmp byte [r3_mktk], 0           ; (the outer square's half: SELECT's inner
    je .full                        ; square has corners when its outer has)
    jmp r3_mktick
.full:
%endif
    mov cx, [r3_mkw]                ; the top and bottom rows
    mov dx, [r3_mkh]
    neg dx
    call .ln
    mov cx, [r3_mkw]
    mov dx, [r3_mkh]
    call .ln
    mov dx, [r3_mkh]                ; the sides between them, both in one
    cmp dx, 2                       ; pass (r3_mkv2)
    jl .y
    dec dx
    mov bx, [r3_mky]
    sub bx, dx
    add dx, [r3_mky]
    mov ax, [r3_mkx]
    mov cx, ax
    sub ax, [r3_mkw]
    add cx, [r3_mkw]
    jmp r3_mkv2
; .ln - the row y + DX from x - CX to x + CX: the format's span (R3_LSPAN,
; the line's row path without its boundary points)
.ln:
    mov ax, [r3_mkx]
    sub ax, cx
    add cx, [r3_mkx]
    inc cx
    add dx, [r3_mky]
    mov si, r3_lpat
    jmp R3_LSPAN
; .lnv0 - the pixel (x + CX, y + DX); .lnv - the column x + CX from y + AX
; to y + DX
.lnv0:
    mov ax, dx
.lnv:
    add cx, [r3_mkx]
    mov bx, [r3_mky]
    add bx, ax
    add dx, [r3_mky]
    mov ax, cx
    jmp r3_mkv
.y:
    ret

%if R3_MKTICK
; r3_mktick - CORNER TICKS (R3_MKTICK, rrrender.marker_lines): the corners of
; [x - mkw, x + mkw] x [y - mkh, y + mkh], at each the row aw pixels in and
; the column from the corner's next row a - 1 rows in
r3_mktick:
    mov dx, [r3_mky]                ; the top: row ya, columns ya+1 .. ya+a-1
    sub dx, [r3_mkh]
    mov bx, dx
    inc bx
    mov cx, dx
    add cx, [r3_mka]
    dec cx
    call .pair
    mov dx, [r3_mky]                ; the bottom: yb, yb-a+1 .. yb-1
    add dx, [r3_mkh]
    mov cx, dx
    dec cx
    mov bx, dx
    sub bx, [r3_mka]
    inc bx
.pair:                              ; DX = the row, BX .. CX the columns' rows
    mov [r3_mkr0], bx
    mov [r3_mkr1], cx
    mov [r3_mkrw], dx
    mov ax, [r3_mkx]                ; the left row: xa .. xa + aw
    sub ax, [r3_mkw]
    mov cx, ax
    add cx, [r3_mkaw]
    call .row
    mov cx, [r3_mkx]                ; the right row: xb - aw .. xb
    add cx, [r3_mkw]
    mov ax, cx
    sub ax, [r3_mkaw]
    mov dx, [r3_mkrw]
    call .row
    mov ax, [r3_mkx]                ; the columns at xa and xb
    sub ax, [r3_mkw]
    call .col
    mov ax, [r3_mkx]
    add ax, [r3_mkw]
.col:
    mov bx, [r3_mkr0]
    mov dx, [r3_mkr1]
    jmp r3_mkv
.row:                               ; AX .. CX (inclusive), row DX
    inc cx
    mov si, r3_lpat
    jmp R3_LSPAN
%endif

; r3_mkv2 - a square's two sides: columns AX <= CX, rows BX .. DX (BX <=
; DX), clamped to the view - both in one pass down the rows when both are
; in it, else the one that is (r3_mkv). ES = the target
r3_mkv2:
%if R3_P16
    push cx
    push bx
    push dx
    call r3_mkv
    pop dx
    pop bx
    pop ax
    jmp r3_mkv
%else
    cmp cx, [r3_w]
    jae r3_mkv                      ; (the right off: the left, or nothing)
    cmp ax, [r3_w]
    jb .b
    mov ax, cx                      ; (the left off: the right)
    jmp r3_mkv
.b:
    or bx, bx
    jge .1
    xor bx, bx
.1:
    mov si, [r3_h]
    dec si
    cmp dx, si
    jle .2
    mov dx, si
.2:
    sub dx, bx
    jl .x
    inc dx                          ; DX = rows
    shl bx, 1
    mov di, [r3_rowtab + bx]
    mov si, ax                      ; (bytes by x, 8.2.1)
    mov bl, [r3_lbB + si]           ; BL = the left's byte
    and si, R3_PM                   ; (both in the view: the phase's pixel,
    mov ah, [r3_tpix + si]          ; r3_tpix)
    not ah                          ; AH = the left's bits kept
    mov si, cx
    mov cl, [r3_lbB + si]
    and si, R3_PM
    mov ch, [r3_tpix + si]
    not ch                          ; CH = the right's
    sub cl, bl                      ; CL = the right's byte from the left's
    xor bh, bh
    add di, bx
    mov bl, cl
    mov bp, bx                      ; BP = the right's byte from the left's
    mov bl, [r3_lsol]
    mov si, [r3_stride]
.v:
    mov al, [es:di]
    xor al, bl
    and al, ah
    xor al, bl
    mov [es:di], al
    mov al, [es:bp + di]
    xor al, bl
    and al, ch
    xor al, bl
    mov [es:bp + di], al
    add di, si
 %if R3_HC
    jns .k                          ; (down the card: R3HSTEP)
    sub di, R3_HWRAP
.k:
 %endif
    dec dx
    jnz .v
.x:
    ret
%endif

; r3_mkv - a marker's column: x = AX, rows BX .. DX (BX <= DX), clamped to
; the view, each pixel OR'd in its dot colour ([r3_lsol]; r3_line's column
; without its boundary points). ES = the target
r3_mkv:
    cmp ax, [r3_w]
    jae .x
    or bx, bx
    jge .1
    xor bx, bx
.1:
    mov cx, [r3_h]
    dec cx
    cmp dx, cx
    jle .2
    mov dx, cx
.2:
    sub dx, bx
    jl .x
    inc dx
    mov si, ax
%if R3_P16
    shl si, 1
    mov ah, [r3_pix + si]           ; AH = the pixel
    shl bx, 1
    mov di, [r3_rowtab + bx]
    add di, [r3_lb + si]
%else
    mov al, [r3_lbB + si]           ; (bytes by x, 8.2.1)
    cbw
    shl bx, 1
    mov di, [r3_rowtab + bx]
    add di, ax
    and si, R3_PM                   ; (in the view: the phase's pixel)
    mov ah, [r3_tpix + si]          ; AH = the pixel
%endif
    mov cx, dx
%if R3_P16
    push ax
    mov ah, [r3_lsol]               ; set/reset = the colour
    xor al, al
    mov dx, GC_PORT
    out dx, ax
    pop ax
    mov bx, [r3_stride]
    cmp byte [r3_vga], 0
    je .e
.v:
    and [es:di], ah                 ; (read mode 1: the latches, the mask)
    add di, bx
    loop .v
.x:
    ret
.e:
    mov al, 8                       ; EGA: the bit mask
    out dx, ax
.el:
    or [es:di], al                  ; (the latches; the data is set/reset's)
    add di, bx
    loop .el
    mov ax, 0FF08h
    out dx, ax
    ret
%else
    not ah                          ; AH = the bits kept
    mov bl, [r3_lsol]
    mov dx, [r3_stride]
.v:
    mov al, [es:di]
    xor al, bl
    and al, ah
    xor al, bl
    mov [es:di], al
    add di, dx
 %if R3_HC
    jns .k                          ; (down the card: R3HSTEP)
    sub di, R3_HWRAP
.k:
 %endif
    loop .v
.x:
    ret
%endif

; r3_xformn - r3_xform in a NAVX frame (AL = the object): a LARGE one has
; the range read made a CALL to r3_sbig (its scale grown, Px >> 1 kept), its
; x scaled by that (1/128 px) and the vertex loop's shift 3 - then all three
; put back (rrrender.mesh_transform, "big")
r3_xformn:
    mov bl, al
    xor bh, bh
    mov ah, [r3_big + bx]
    or ah, ah
    jnz .b
    jmp r3_xform
.b:
    mov [r3_grow], ah
    mov bx, [..@r3_xs]
    mov [r3_xsv], bx
    mov bx, [..@r3_xs + 2]
    mov [r3_xsv + 2], bx
    mov byte [..@r3_xs], 0E8h       ; CALL r3_sbig, NOP
    mov word [..@r3_xs + 1], r3_sbig - (..@r3_xs + 3)
    mov byte [..@r3_xs + 3], 90h
    mov word [..@r3_xsx - 2], r3_Pxh
    mov byte [..@r3_xcl + 1], 3
    call r3_xform
    mov ax, [r3_xsv]
    mov [..@r3_xs], ax
    mov ax, [r3_xsv + 2]
    mov [..@r3_xs + 2], ax
    mov word [..@r3_xsx - 2], r3_Px
    mov byte [..@r3_xcl + 1], 4
    ret

; r3_sbig - BX = the range step x 2: AX = S grown, S + (S >> 5) * g, and
; [r3_Pxh] = hi16(S, F7x) >> 1. Keeps BX, CX
r3_sbig:
    push cx
    mov ax, [rr_range + bx]
    mov cx, ax
    push cx
    mov cl, 5
    shr ax, cl
    mov cl, [r3_grow]
    and cl, RRSOL_GROW
    shr cl, 1
    shr cl, 1
    xor ch, ch
    mul cx
    pop cx
    add ax, cx
    push ax
    mul word [r3_F7x]
    shr dx, 1
    mov [r3_Pxh], dx
    pop ax
    pop cx
    ret

; r3_nvdust - the dust's CALL in a NAVX frame: the lines' CALL to
; r3_lndrawn; with STREAKS, the first R3_NSTRK particles kept, stepped
; (r3_dstep, no dot recorded) and each made a line (rrrender.streak_lines)
; for r3_stkdraw, the dust plot's CALL
r3_nvdust:
    mov word [..@r3_lcall - 2], r3_lndrawn - ..@r3_lcall
    mov byte [r3_nstk], 0
    test byte [r3_nvx + RRSNX_FLAGS], RRSNXF_STREAK
    jnz .s
    jmp r3_dstep
.s:
    mov word [..@r3_dpc - 2], r3_stkdraw - ..@r3_dpc
    mov al, [r3_sc + RRSC_NDUST]
    cmp al, R3_NSTRK
    jbe .n
    mov al, R3_NSTRK
.n:
    mov [r3_sc + RRSC_NDUST], al
    mov [r3_nsd], al
    mov ah, RRSC_DUSTSZ
    mul ah
    mov cx, ax
    mov es, [rr_ctx + RRC_SCENE]
    mov ax, [es:RRSC_DSEED]
    mov [r3_sseed], ax
    push ds                         ; the dust as it was
    push es
    pop ds
    pop es
    mov si, RRSC_DUST
    mov di, r3_sold
    shr cx, 1                       ; (RRSC_DUSTSZ is even)
    rep movsw
    push ds
    push es
    pop ds
    pop es
    call r3_dstep
    mov byte [r3_ndc], 0            ; (no dot)
    cmp word [r3_sseed], 0          ; scattered: no streak
    je .x0
    mov cl, [r3_nsd]
    xor ch, ch
    jcxz .x0
    jmp short .go
.x0:
    ret
.go:
    mov es, [rr_ctx + RRC_SCENE]
    mov [r3_nsd], cl                ; (the count, kept in memory: CL shifts)
    mov si, r3_sold
    mov di, RRSC_DUST
    mov bx, r3_stk
    mov cl, 6
.p:
    mov al, [si + 4]                ; the same layer
    cmp al, [es:di + 4]
    jne .nx
    mov ax, [si]                    ; outward in x...
    mov dx, [es:di]
    or ax, ax
    js .xn
    cmp dx, ax
    jl .nx
    jmp short .y
.xn:
    cmp dx, ax
    jg .nx
.y:
    mov ax, [si + 2]                ; ...and in y
    mov dx, [es:di + 2]
    or ax, ax
    js .yn
    cmp dx, ax
    jl .nx
    jmp short .c
.yn:
    cmp dx, ax
    jg .nx
.c:
    mov ax, [si]                    ; the pixels: (v SAR 6) + w/2, h/2, and
    sar ax, cl                      ; no farther than R3_SLMAX either way
    add ax, [r3_w2]
    mov [bx], ax
    mov dx, [es:di]
    sar dx, cl
    add dx, [r3_w2]
    mov [bx + 4], dx
    cmp ax, [r3_w]                  ; both ends in the view
    jae .nx
    cmp dx, [r3_w]
    jae .nx
    sub dx, ax
    jns .a1
    neg dx
.a1:
    cmp dx, R3_SLMAX
    ja .nx
    mov ax, [si + 2]
    sar ax, cl
    add ax, [r3_h2]
    mov [bx + 2], ax
    mov dx, [es:di + 2]
    sar dx, cl
    add dx, [r3_h2]
    mov [bx + 6], dx
    cmp ax, [r3_h]
    jae .nx
    cmp dx, [r3_h]
    jae .nx
    sub dx, ax
    jns .a2
    neg dx
.a2:
    cmp dx, R3_SLMAX
    ja .nx
    mov al, [si + 4]                ; its layer's dust ink
    add al, RRMAT_DUST * 8
    mov [bx + 8], al
    add bx, RRSC_LINESZ
    inc byte [r3_nstk]
.nx:
    add si, RRSC_DUSTSZ
    add di, RRSC_DUSTSZ
    dec byte [r3_nsd]
    jz .x
    jmp .p
.x:
    ret


; r3_stkdraw - the dust plot's CALL in a frame of STREAKS (ES = the target):
; each streak a line through R3_LINE, its ONE piece its ends' box
; (rrrender.streak_lines, line_box) - the slots after the marks' (r3_nln +
; r3_nmk), eight to a slot. A piece is no walk's: r3_lapc, which reckons an
; unrolled walk's pieces, is made a RET while they are drawn (the tested
; walks record their points at r3_lbpt, unused)
r3_stkdraw:
%if R3_P16
    call r3_dplotp                  ; (no dot: a VGA's write mode 3 from here)
%endif
    mov cl, [r3_nstk]
    xor ch, ch
    jcxz .x0
    jmp short .go
.x0:
    ret
.go:
    mov al, [r3_nln]
    add al, [r3_nmk]
    xor ah, ah
    mov bx, [r3_lnc]
    add bx, ax
    mov ah, R3_LMAXP * 4
    mul ah
    add ax, [r3_lpc]
    mov di, ax
    mov al, cl                      ; the counts: 8, and the rest
    cmp al, R3_LMAXP
    jbe .c
    mov al, R3_LMAXP
    mov ah, cl
    sub ah, al
    mov [bx + 1], ah
.c:
    mov [bx], al
%if R3_P16
    mov byte [r3_lapc], 0C3h        ; RET
%endif
    mov si, r3_stk
.l:
    push cx
    push si
    push di
    mov bl, [si + 8]
    xor bh, bh
    mov al, [r3_dsol + bx]
    mov [r3_lsol], al
%if R3_P16
    mov word [r3_lbq], r3_lbpt
%endif
    xor bp, bp
    mov [di], bp
    mov [di + 2], bp
    mov ax, [si]                    ; the piece: (min x, min y, max x + 1,
    mov cx, [si + 4]                ; max y + 1)
    cmp ax, cx
    jle .a
    xchg ax, cx
.a:
    inc cx
    mov bx, [si + 2]
    mov dx, [si + 6]
    cmp bx, dx
    jle .b
    xchg bx, dx
.b:
    inc dx
    call r3_pxbox
    mov ax, [si]                    ; the line from its LEFT end
    mov bx, [si + 2]
    mov cx, [si + 4]
    mov dx, [si + 6]
    cmp ax, cx
    jle .o
    xchg ax, cx
    xchg bx, dx
.o:
    call R3_STKLN
    pop di
    pop si
    pop cx
    add si, RRSC_LINESZ
    add di, 4
    loop .l
%if R3_P16
    mov byte [r3_lapc], 50h         ; PUSH AX, r3_lapc's first
%endif
.x:
    ret

%if R3_P16 == 0
; r3_stkln - a STREAK into COMPOSE or onto the card: (AX, BX) to (CX, DX),
; AX <= CX, both in the view (r3_nvdust's rule): rrrender.line's walk, err
; from major >> 1, each pixel set to [r3_lsol] - R3_LINE's pixels without
; its set-up (no walk table, no pieces, no multiply, no test). ES = the
; target. On the card a row step is a bank and its wrap (R3HSTEP)
r3_stkln:
    sub cx, ax                      ; CX = dx (>= 0)
    sub dx, bx                      ; DX = |dy|, BP = the row step
    mov bp, [r3_stride]
 %if R3_HC
    mov word [r3_stkfx], R3_HWRAP
 %endif
    jge .d
    neg dx
    neg bp
 %if R3_HC
    neg word [r3_stkfx]
 %endif
.d:
    shl bx, 1
    mov di, [r3_rowtab + bx]
    mov si, ax
    mov al, [r3_lbB + si]           ; (bytes by x, 8.2.1)
    cbw
    add di, ax
    and si, R3_PM                   ; (in the view: the phase's pixel)
    mov ah, [r3_tpix + si]          ; AH = the pixel's bits
    mov bl, [r3_lsol]
    cmp cx, dx
    jb .y
    mov [r3_stkm], cx               ; x major: dx + 1 pixels, err dx >> 1
    mov si, dx
    mov dx, cx
    shr dx, 1
    inc cx
.xl:
    mov al, [es:di]
    xor al, bl
    and al, ah
    xor [es:di], al
    sub dx, si
    jge .xs
    add di, bp
 %if R3_HC
    jns .xw
    sub di, [r3_stkfx]
.xw:
 %endif
    add dx, [r3_stkm]
.xs:
 %rep 4 - R3_SH
    ror ah, 1
 %endrep
    adc di, 0
    loop .xl
    ret
.y:
    mov [r3_stkm], dx               ; y major: dy + 1 pixels, err dy >> 1
    mov si, cx
    mov cx, dx
    shr dx, 1
    inc cx
.yl:
    mov al, [es:di]
    xor al, bl
    and al, ah
    xor [es:di], al
    add di, bp
 %if R3_HC
    jns .yw
    sub di, [r3_stkfx]
.yw:
 %endif
    sub dx, si
    jge .ys
    add dx, [r3_stkm]
 %rep 4 - R3_SH
    ror ah, 1
 %endrep
    adc di, 0
.ys:
    loop .yl
    ret
%endif

; r3_phx - r3_planet's end for a PHASE (rrrender.draw_planet, phase_vtx): k_s
; found; full - the whole disc lit; gibbous - the night half, then the lit
; side over it: the sun's arc and the terminator's half-ellipse; a crescent
; the other way round
r3_phx:
    mov cl, [r3_dn]                 ; (k_s: r3_pverts')
    xor ch, ch
    mov bx, cx
    shr bx, 1
    shr bx, 1
    mov [r3_pq], bx                 ; N/4
    mov al, [r3_phase]
    cmp al, R3_PHFULL
    jne .h
    mov al, [r3_sc + RRSC_BD + RRSB_BLOB + RRSD_INK]
    mov si, r3_dix                  ; CX = N
    jmp r3_dpoly
.h:
    or al, al
    js .c
    xor ah, ah
    mov [r3_pt], ax
    mov ax, [r3_pks]                ; the night half, then the lit side
    add ax, [r3_pq]
    mov dl, [r3_sc + RRSC_BD + RRSB_NIGHTINK]
    call r3_phalf
    mov ax, [r3_pks]
    sub ax, [r3_pq]
    mov dl, [r3_sc + RRSC_BD + RRSB_BLOB + RRSD_INK]
    jmp short .b
.c:
    neg al
    xor ah, ah
    mov [r3_pt], ax
    mov ax, [r3_pks]                ; the lit half, then the dark side
    sub ax, [r3_pq]
    mov dl, [r3_sc + RRSC_BD + RRSB_BLOB + RRSD_INK]
    call r3_phalf
    mov ax, [r3_pks]
    add ax, [r3_pq]
    mov dl, [r3_sc + RRSC_BD + RRSB_NIGHTINK]
.b:                                 ; AX = the arc's first vertex, DL = ink
    mov [r3_pik], dl
    call .mod
    mov [r3_pa0], ax
    mov di, r3_dixb                 ; the arc: 2 N/4 + 1 corners
    mov cx, [r3_pq]
    shl cx, 1
    inc cx
.a:
    mov dl, al
    shl dl, 1
    shl dl, 1
    mov [di], dl
    inc di
    inc ax
    call .mod
    loop .a
    mov cx, [r3_pq]                 ; the terminator: 2 N/4 - 1 points, k =
    shl cx, 1                       ; a0 + 2 N/4 + 1 .., at vertices N + 1 ..
    dec cx
    mov bl, [r3_dn]
    xor bh, bh
    inc bx
.t:
    push cx
    push bx
    push di
    mov al, bl                      ; its corner
    shl al, 1
    shl al, 1
    mov [di], al
    mov di, bx                      ; DI -> its vertex
    shl di, 1
    shl di, 1
    add di, r3_dvb
    push di
    mov ax, [r3_pq]                 ; k = a0 + 2q + 1 + (BX - N - 1)
    shl ax, 1
    add ax, [r3_pa0]
    add ax, bx
    mov cl, [r3_dn]
    xor ch, ch
    sub ax, cx
    call .mod
    call r3_pterm                   ; AX = S', DX = C'
    pop di
    call r3_dvtx
    pop di
    inc di
    pop bx
    inc bx
    pop cx
    loop .t
    mov cl, [r3_dn]                 ; N corners
    xor ch, ch
    mov al, [r3_pik]
    mov si, r3_dixb
    jmp r3_dpoly
.mod:                               ; AX mod N (AX within -N .. 3N)
    push cx
    mov cl, [r3_dn]
    xor ch, ch
.m0:
    or ax, ax
    jge .m1
    add ax, cx
    jmp short .m0
.m1:
    cmp ax, cx
    jb .m2
    sub ax, cx
    jmp short .m1
.m2:
    pop cx
    ret

; r3_pterm - AX = vertex k: its terminator point (rrrender.phase_vtx) - m =
; 2 k_s + N/2 - k, S' = ((128 + t) S(k) + (128 - t) S(m)) SAR 8, C' likewise
; -> AX = S', DX = C'
r3_pterm:
    push ax
    mov bx, ax
    call r3_dsck
    mov [r3_psk], ax
    mov [r3_psk + 2], dx
    pop ax
    neg ax                          ; m
    add ax, [r3_pks]
    add ax, [r3_pks]
    add ax, [r3_pq]
    add ax, [r3_pq]
    call r3_phx.mod
    mov bx, ax
    call r3_dsck                    ; AX = S(m), DX = C(m)
    push dx
    mov bx, [r3_psk]
    call .mix
    pop bx
    push ax
    mov ax, bx
    mov bx, [r3_psk + 2]
    call .mix
    mov dx, ax
    pop ax
    ret
.mix:                               ; AX = the mirror's, BX = k's: the mix
    mov cx, 128
    sub cx, [r3_pt]
    imul cx                         ; (128 - t) * m
    push dx
    push ax
    mov ax, 128
    add ax, [r3_pt]
    imul bx                         ; (128 + t) * k
    pop cx
    add ax, cx
    pop cx
    adc dx, cx
    mov al, ah                      ; SAR 8: bits 8..23
    mov ah, dl
    ret

; r3_dsck - BX = vertex k (0 .. N - 1) of a planet's TURNED N-gon: AX = S,
; DX = C (rrrender.planet_SC): the quadrant u = k / (N/4) turns (A, B) by u
; quarter turns - (A, B), (C, -D), (-A, -B), (-C, D). Clobbers BX, CX
r3_dsck:
    mov cx, [r3_dq2]
    shr cx, 1                       ; N/4
    xor ax, ax                      ; AL = u
.u:
    cmp bx, cx
    jb .i
    sub bx, cx
    inc ax
    jmp short .u
.i:
    shl bx, 1
    test al, 1
    jnz .o
    mov cx, [r3_pqa + bx]           ; u 0, 2: (A, B)
    mov dx, [r3_pqb + bx]
    jmp short .s
.o:
    mov cx, [r3_pqc + bx]           ; u 1, 3: (C, -D)
    mov dx, [r3_pqd + bx]
    neg dx
.s:
    test al, 2                      ; u 2, 3: both negated
    jz .x
    neg cx
    neg dx
.x:
    mov ax, cx
    ret
