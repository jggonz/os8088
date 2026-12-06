; =============================================================================
; os8088 - apps/regulus/rr3dnav.inc - REGULUS RUN, R3D's NAV EXTENSION
;
; %included by rr3d.asm, all four builds. docs/REGULUS-SPEC.md 17.9: a packet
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
.s:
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
; lines, the marks, and after the streaks' slots the MARKERS, one slot
r3_lndrawn:
    mov word [..@r3_mcall - 2], r3_drawobj - ..@r3_mcall
    mov word [..@r3_lcall - 2], r3_lndraw - ..@r3_lcall
    mov byte [..@r3_xjz], 75h       ; JNZ
    mov word [..@r3_xin + 1], r3_xtra - ..@r3_xine
    mov word [..@r3_dsc - 2], r3_dstep - ..@r3_dsc
    mov word [..@r3_dpc - 2], r3_dplot - ..@r3_dpc
    mov word [..@r3_xfc - 2], r3_xform - ..@r3_xfc
    mov byte [..@r3_pks], 0A1h      ; MOV AX, [r3_pbj]
    mov word [..@r3_pks + 1], r3_pbj
    call r3_lndraw
    cmp byte [r3_nmk], 0
    je .s
    call r3_mkdraw
.s:
    mov al, [r3_nstk]               ; the streaks' slots (r3_stkdraw's)
    add [r3_nln], al
    mov cl, [r3_nvx + RRSNX_NMARK]
    cmp cl, RRSNX_MAXMARK
    jbe .c
    mov cl, RRSNX_MAXMARK
.c:
    or cl, cl
    jnz .m
    ret
.m:
    mov es, [r3_dseg]
    mov bl, [r3_nln]                ; the markers' slot: one piece each
    xor bh, bh
    mov si, [r3_lnc]
    mov [si + bx], cl
    mov al, R3_LMAXP * 4
    mul bl
    mov di, [r3_lpc]
    add di, ax
    inc byte [r3_nln]
    xor ch, ch
    mov si, r3_nvx + RRSNX_MARK
.k:
    push cx
    push si
    push di
    call r3_marker
    pop di
    pop si
    pop cx
    add si, RRSNM_SIZE
    add di, 4
    loop .k
    ret

; r3_marker - SI -> a marker, DI -> its piece: rrrender.marker_lines, each a
; row or a column through R3_LINE in the ink's dot colour, and its box
r3_marker:
    xor ax, ax
    mov [di], ax
    mov [di + 2], ax
    push di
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
    mov al, [si + RRSNM_HALF]
    xor ah, ah
    mov [r3_mkh], ax
    mov bl, [si + RRSNM_STYLE]
    or bl, bl
    jnz .sq
    mov word [r3_mkw], 1            ; GLARE: (x-1..x+1, y), (x, y-1..y+1)
    mov word [r3_mkh], 1
    mov cx, 1
    xor dx, dx
    call .ln
    xor cx, cx
    mov ax, -1
    mov dx, 1
    call .lnv
    jmp short .box
.sq:
    push bx
    mul word [r3_hwq]               ; hw = (half * hwq) >> 8
    mov al, ah
    mov ah, dl
    mov [r3_mkw], ax
    call .square
    pop bx
    cmp bl, RRNM_SELECT
    jne .e
    cmp word [r3_mkh], 4
    jl .box
    push word [r3_mkw]              ; doubled: hw - d, half - 2 inside it
    push word [r3_mkh]
    mov ax, [r3_hwq]
    shl ax, 1
    mov al, ah
    xor ah, ah
    sub [r3_mkw], ax
    sub word [r3_mkh], 2
    call .square
    pop word [r3_mkh]
    pop word [r3_mkw]
    jmp short .box
.e:
    cmp bl, RRNM_EDGE
    jne .box
    xor cx, cx                      ; EDGE: its centre pixel
    xor dx, dx
    call .lnv0
.box:
    pop di                          ; (x - hw, y - h, x + hw + 1, y + h + 1)
    mov ax, [r3_mkx]
    sub ax, [r3_mkw]
    mov cx, [r3_mkx]
    add cx, [r3_mkw]
    inc cx
    mov bx, [r3_mky]
    sub bx, [r3_mkh]
    mov dx, [r3_mky]
    add dx, [r3_mkh]
    inc dx
    jmp r3_pxbox
; .square - the outline of [x - mkw, x + mkw] x [y - mkh, y + mkh]
.square:
    mov cx, [r3_mkw]                ; the top and bottom rows
    mov dx, [r3_mkh]
    neg dx
    call .ln
    mov cx, [r3_mkw]
    mov dx, [r3_mkh]
    call .ln
    cmp word [r3_mkh], 2            ; the sides between them
    jl .x
    mov cx, [r3_mkw]
    neg cx
    call .side
    mov cx, [r3_mkw]
.side:                              ; CX = the column's x offset
    mov dx, [r3_mkh]
    dec dx
    mov ax, dx
    neg ax
    jmp short .lnv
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
.x:
    ret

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
    shl si, 1
    mov ah, [r3_pix + si]           ; AH = the pixel
    shl bx, 1
    mov di, [r3_rowtab + bx]
    add di, [r3_lb + si]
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
    mov al, [es:di]                 ; (the latches)
    mov [es:di], ah                 ; (write mode 3: the mask)
    add di, bx
    loop .v
.x:
    ret
.e:
    mov al, 8                       ; EGA: the bit mask
    out dx, ax
.el:
    mov al, [es:di]
    mov [es:di], al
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
    rep movsb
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
; each streak a line, its pieces the line slots after the marks' (r3_nln +
; r3_nmk: r3_lndrawn counts them on after the marks)
r3_stkdraw:
%if R3_P16
    call r3_dplotp                  ; (no dot: a VGA's write mode 3 from here)
%endif
    mov cl, [r3_nstk]
    xor ch, ch
    jcxz .x
    mov al, [r3_nln]
    add al, [r3_nmk]
    xor ah, ah
    mov bx, [r3_lnc]
    add bx, ax
    mov dl, R3_LMAXP * 4
    mul dl
    mov di, [r3_lpc]
    add di, ax
    mov si, r3_stk
    jmp r3_lndraw.l
.x:
    ret

; r3_phx - r3_planet's end for a PHASE (rrrender.draw_planet, phase_vtx): k_s
; found; full - the whole disc lit; gibbous - the night half, then the lit
; side over it: the sun's arc and the terminator's half-ellipse; a crescent
; the other way round
r3_phx:
    mov ax, [r3_pbj]                ; k_s = lo + j, mod N
    shr ax, 1
    add ax, [r3_plo]
    mov cl, [r3_dn]
    xor ch, ch
    cmp ax, cx
    jb .k
    sub ax, cx
.k:
    mov [r3_pks], ax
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

; r3_dsck - BX = vertex k (0 .. N - 1): AX = S, DX = C, from its quadrant's
; mirror (rrrender.disc_SC). Clobbers BX, CX
r3_dsck:
    mov cx, [r3_pq]
    cmp bx, cx
    ja .1
    shl bx, 1                       ; k <= q: s[k], c[k]
    mov ax, [r3_ds + bx]
    mov dx, [r3_dc + bx]
    ret
.1:
    shl cx, 1
    cmp bx, cx
    ja .2
    sub cx, bx                      ; k <= 2q: s[2q - k], -c[2q - k]
    mov bx, cx
    shl bx, 1
    mov ax, [r3_ds + bx]
    mov dx, [r3_dc + bx]
    neg dx
    ret
.2:
    add cx, [r3_pq]
    cmp bx, cx
    ja .3
    sub cx, [r3_pq]                 ; k <= 3q: -s[k - 2q], -c[k - 2q]
    sub bx, cx
    shl bx, 1
    mov ax, [r3_ds + bx]
    neg ax
    mov dx, [r3_dc + bx]
    neg dx
    ret
.3:
    mov cl, [r3_dn]                 ; else -s[N - k], c[N - k]
    xor ch, ch
    sub cx, bx
    mov bx, cx
    shl bx, 1
    mov ax, [r3_ds + bx]
    neg ax
    mov dx, [r3_dc + bx]
    ret
