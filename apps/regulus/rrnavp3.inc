; =============================================================================
; os8088 - apps/regulus/rrnavp3.inc - NAV's SCREENS, part three (Wave N6):
; the DOCK screen (17.10's placeholder) and the system MAP (M), in
; rrscr.asm (slot M3, 17.21). DS = this
; module throughout
; =============================================================================

; nv_poiname - BL = a POI: nv_nbuf = its name, NUL-ended (the record's 8
; cells, trailing spaces off). Keeps BX
nv_poiname:
    push bx
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SY + 3]         ; names: after the POIs, zones and tables
    mov ah, 16
    mul ah
    mov si, ax
    mov al, [es:SY + 4]
    mov ah, 8
    mul ah
    add si, ax
    mov al, [es:SY + 5]
    mov ah, 16
    mul ah
    add si, ax
    call nv_bx16
    mov al, [es:SYP + bx + 14]  ; its name's index
    mov ah, 8
    mul ah
    add si, ax
    add si, SYP
    mov di, nv_nbuf
    mov cx, 8
.l:
    mov al, [es:si]
    or al, al
    jz .e
    mov [di], al
    inc si
    inc di
    loop .l
.e:
    cmp di, nv_nbuf
    je .z
    cmp byte [di - 1], ' '
    jne .z
    dec di
    jmp short .e
.z:
    mov byte [di], 0
    pop bx
    ret

nv_s_dg1:   db 'THIS GATE LEADS TO ', 0
nv_s_dg2:   db ', A ', 0
nv_s_dg3:   db ' S LANE. FLY THROUGH ITS RING TO ENTER IT.', 0
nv_s_df0:   db ' YOU HAVE NOT THE JUMP FUEL: THE RING WILL NOT TAKE YOU.', 0
nv_s_df1:   db ' IT TAKES ', 0
nv_s_df2:   db ' JUMP FUEL OF YOUR ', 0
nv_s_df3:   db '.', 0
nv_s_df4:   db ' THE LAST LANE YOUR TANK HOLDS.', 0

; nv_dfuel - a run's gate's page (F1, 27.4; rrgal.gate_fuel_text): with the
; tanks counting, the lane's jump fuel (nv_xlc, nv_dgate's) - refused, its
; cost of the tank, the LAST LANE - appended at ES:DI (DI at the NUL after).
; Clobbers AX BX CX DX SI
nv_dfuel:
    push es
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:NV + NVB_FLAGS]
    mov ah, [es:NV + NVB_JFUEL]
    pop es
    test al, NVF_FUEL
    jz .x
    mov si, nv_s_df0
    cmp ah, [nv_xlc]            ; (27.4) the gate's lane's cost (nv_dgate)
    jb .s
    push ax
    mov si, nv_s_df1
    call nv_scat
    mov al, [nv_xlc]
    xor ah, ah
    call .num
    mov si, nv_s_df2
    call nv_scat
    pop ax
    push ax
    mov al, ah
    xor ah, ah
    call .num
    mov si, nv_s_df3
    call nv_scat
    pop ax
    cmp ah, [nv_xlc]            ; (nothing left after it: the last)
    jne .x
    mov si, nv_s_df4
.s:
    jmp nv_scat
.x:
    ret
.num:                           ; AX in decimal, appended
    push di
    mov di, nv_xd
    call nv_sdec
    mov byte [di], 0
    pop di
    mov si, nv_xd
    jmp nv_scat

; nv_scat - DS:SI (NUL-ended) appended at ES:DI, its NUL too; DI on the NUL
nv_scat:
    lodsb
    stosb
    or al, al
    jnz nv_scat
    dec di
    ret

; nv_fdock - mode DOCK's frame (17.10): the placeholder screen once - the
; POI here's name, kind and faction and the interaction's own text, drawn
; as the viewfinder draws an entry - then Enter or Esc leave, once a frame
; has gone by with no key (a held Enter's repeat is no leave). A RUN's GATE
; (18.25): the text says where it leads and that you fly through its ring
; (rrgal.gate_dock_text) - the ring is the way into the lane
nv_fdock:
    cmp byte [nv_dst], 0
    jne .x
    mov byte [nv_dst], 1
    mov byte [nv_pform], 0
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [es:NV + NVB_HERE]
    cmp bl, 0FFh
    je .tk
    call nv_dstn                ; a run's STATION: STN's screen (RR_ABI 72)
    jnc .x
    call nv_dland               ; (28.12.5) a run's SETTLED planet: landing
    jnc .x
    mov [nv_ppoi], bl
    call nv_poiname
    mov es, [rr_ctx + RRC_SCENE] ; THE ENTRY, made here: the title,
    mov di, RRSP + RRSP_TEXT    ; KIND and FACTION, the interaction's text
    cld
    mov si, nv_nbuf
    call nv_scat
    inc di
    mov bl, [nv_ppoi]
    call nv_bx16
    push es
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SYP + bx + 5]   ; kind
    mov ah, [es:SYP + bx + 10]  ; faction
    mov dl, [es:SYP + bx + 12]  ; action
    pop es
    push dx
    push ax
    mov byte [es:di], RRT_F_KIND
    inc di
    mov si, nv_kname
    call .nth
    pop ax
    mov al, ah
    mov byte [es:di], RRT_F_FACTION
    inc di
    mov si, nv_fname
    call .nth
    mov byte [es:di], 0         ; (the fields' end)
    inc di
    push es
    push di
    call nv_dgate               ; a run's gate: where it leads
    pop di
    pop es
    pop ax
    jc .ia
    mov si, nv_s_dg1            ; THIS GATE LEADS TO <NODE>, A <N> S LANE.
    call nv_scat                ; FLY THROUGH ITS RING TO ENTER IT.
    mov si, nv_nbuf
    call nv_scat
    mov si, nv_s_dg2
    call nv_scat
    push di
    mov di, nv_xd
    mov ax, [nv_xsec]
    call nv_sdec
    mov byte [di], 0
    pop di
    mov si, nv_xd
    call nv_scat
    mov si, nv_s_dg3
    call nv_scat
    call nv_dfuel               ; (F1) the lane's jump fuel
    inc di
    jmp short .opt
.ia:
    mov ah, 6                   ; the interaction's prompt -> its text
    mul ah
    mov bx, ax
    mov al, [nv_ia + bx + 3]
    mov si, nv_iatext
    call .nth
.opt:
    xor ax, ax                  ; (no options)
    stosb
    mov byte [nv_pkind], 0
    mov word [nv_ppic], 0
    mov byte [nv_pnopt], 0
    mov byte [nv_pchoice], 0
    mov byte [nv_ppage], 0
    call nv_vdraw
    mov si, nv_s_hint3
    call nv_msg
.x:
    ret
.tk:                            ; (F2, REGULUS-SPEC 17.8.2) here open space:
    mov es, [rr_ctx + RRC_SCENE] ; THE TANKER's dock - STN's screen on it
    mov byte [es:RRSL + RRSL_STN], RRSL_TANKER
    mov byte [es:RRSL + RRSL_HOLD], 2
    mov al, RRMO_STATION
    jmp nv_mreq
.nth:                           ; AL = n: the n'th string of DS:SI at ES:DI
    call nv_gnth
    call nv_scat
    inc di
    ret

; nv_dstn - BL = here (BH 0), ES = STATE: DOCKED AT A STATION in a run
; (REGULUS-SPEC 17.10, H7; RR_ABI 72) - not the placeholder: the link's
; RRSL_STN its POI + 1 and RRSL_HOLD 2, mode STATION asked for (STN's
; screen in the view, the game paused; its LEAVE launches). CF=0 so; CF=1
; anything else (a gate, a run's other kinds, outside a run: the
; placeholder). Keeps BX
nv_dstn:
    xor bh, bh
    push bx
    call nv_grun
    pop bx
    jc .x
    mov cl, 4
    mov si, bx
    shl si, cl
    cmp byte [es:SYP + si + 5], NVK_STATION
    stc
    jne .x
    call nv_dscan               ; (28.11.6) THE DOCKING SCAN: CUSTOMS, or on
    jnc .x
    mov es, [rr_ctx + RRC_STATE]
    call nv_tkstn               ; THE FIRST DOCKING this run: its hail, a
    jnc .x                      ; talk (REGULUS-SPEC 20.7; rrscrt.inc)
    mov es, [rr_ctx + RRC_SCENE]
    lea ax, [bx + 1]
    mov [es:RRSL + RRSL_STN], al
    mov byte [es:RRSL + RRSL_HOLD], 2
    mov al, RRMO_STATION
    call nv_mreq
    clc
.x:
    ret

; nv_msaid - THE SCREENS' FRAME (MAP, DOCK, PANEL): a save SHL made on one
; (F10, F9 - REGULUS-SPEC 19.12.2; the link's RRSL_NHOLD as it rises - SHL's
; held note) said in the screen's own text line until it is left: the system
; map's foot line in place of its keys, the GALAXY map's foot line (GM_FOOT),
; the dock screen's and the viewfinder's MESSAGE SLOT under the view in
; place of their hint (Q170: "if the text bar is visible then it should
; show"). The note is copied into nv_gtb (each screen's writer reads DS)
nv_msaid:
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [es:RRSL + RRSL_NHOLD]  ; (as it RISES: the hold stays the
    xchg al, [nv_msd]               ; flight's, for its message line)
    cmp al, [nv_msd]
    jae .x
    push ds
    push es
    pop ds
    pop es
    mov si, RRSI + RRSI_NOTET
    mov di, nv_gtb
    mov cx, RRSI_NOTEN
    cld
    rep movsb
    mov [es:di], cl             ; (its NUL)
    push es
    pop ds
    mov si, nv_gtb
    cmp byte [nv_rep + NVR_MODE], RRMO_MAP
    jne nv_msg                  ; DOCK, PANEL: the message slot, centred
    cmp byte [nv_gal], 1        ; (the log page: the system map's row)
    je .gal
    mov cx, 40
    call nv_lset0
    push ds
    pop es
    mov si, nv_gtb
    mov cx, RRSI_NOTEN
    xor dx, dx
    call nv_gstr
    mov byte [nv_link2], NVC_HOT
    mov word [nv_lpt], 8        ; (the foot's rows, as nv_fmap drew it)
    xor ax, ax
    mov bx, [G(RRG_SH)]
    sub bx, 9
    jmp nv_tline
.gal:
    mov word [nv_gcp], 0        ; (the whole line: no cache)
    mov al, GM_FOOT
    call nv_gline
    mov al, NVC_HOT
    jmp nv_gtext
.x:
    ret

; nv_kdock - AX = a key on the dock screen
nv_kdock:
    cmp byte [nv_darm], 0
    je .x
    cmp al, 27
    je .go
    cmp al, 0Dh
    jne .x
.go:
    mov al, RRMO_SYSTEM
    call nv_mreq
.x:
    ret

; =============================================================================
; THE MAP (M; mode MAP, no tick): the system from above - its zones of
; danger, its POIs, where you are - a list of the POIs, and for the one
; chosen its range, the jump's time and the risk of an interception on the
; way. Up, Down choose; J engages (the first tick back in SYSTEM gets a J);
; M or Esc go back
; =============================================================================

; nv_gcon - mode 0Dh: the graphics controller for pixels in colour nv_pc
; (set/reset, every plane; XOR with nv_pxor); nv_gcoff - back at rest
nv_gcon:
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .x
    mov dx, 3CEh
    mov al, 0
    mov ah, [nv_pc]
    out dx, ax
    mov ax, 0F01h
    out dx, ax
    mov al, 3                   ; the function: 18h XOR under nv_pxor, else
    mov ah, [nv_pxor]           ; replace (the byte is 0 or 1: as the value
    neg ah                      ; of register 3 a 1 was a ROTATE of one,
    and ah, 18h                 ; function replace, so an XOR never undid)
    out dx, ax
.x:
    ret
nv_gcoff:
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .x
    mov dx, 3CEh
    mov ax, 0001h
    out dx, ax
    mov ax, 0003h
    out dx, ax
    mov ax, 0FF08h
    out dx, ax
.x:
    ret

; nv_mcol - AL = a role: nv_pc its colour, the controller set (mode 0Dh)
nv_mcol:
    call nv_pcol
    mov [nv_pc], al
    jmp nv_gcon

; nv_pset - AX = x, BX = y: the pixel in nv_pc on every page (nv_pxor: its
; bits XORed). Off the screen: nothing
nv_pset:
    cmp ax, [G(RRG_SW)]
    jae .x
    cmp bx, [G(RRG_SH)]
    jae .x
    push ax
    mov ax, bx
    call nv_crow
    pop cx                      ; CX = x
    mov bx, cx
    cmp byte [nv_fmt], RRF_2BPP
    je .c
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add di, bx
    and cl, 7
    mov ah, 80h
    shr ah, cl
    cmp byte [nv_fmt], RRF_1BPP
    je .h
    mov dx, 3CEh                ; mode 0Dh: the bit mask, a latch read
    mov al, 8
    out dx, ax
    mov ax, [nv_pg0]
    call .lp
    cmp byte [nv_p1x], 0        ; (page 1 copied after: 18.19)
    jne .x
    mov ax, [nv_pg1]
    or ax, ax
    jz .x
.lp:
    mov es, ax
    mov al, [es:di]
    mov [es:di], al
.x:
    ret
.h:
    mov al, ah                  ; Hercules: AL the bit, AH its value
    xor ah, ah
    cmp byte [nv_pc], 0
    je .h1
    mov ah, al
.h1:
    mov dx, ax
    mov ax, [nv_pg0]
    call .hp
    cmp byte [nv_p1x], 0        ; (page 1 copied after: 18.19)
    jne .x
    mov ax, [nv_pg1]
    or ax, ax
    jz .x
.hp:
    mov es, ax
    mov al, [es:di]
    cmp byte [nv_pxor], 0
    jne .hx
    not dl
    and al, dl
    not dl
    or al, dh
    mov [es:di], al
    ret
.hx:
    xor al, dl
    mov [es:di], al
    ret
.c:
    shr bx, 1                   ; CGA: 4 pixels a byte
    shr bx, 1
    add di, bx
    and cl, 3
    neg cl
    add cl, 3
    shl cl, 1
    mov dl, 3
    shl dl, cl                  ; DL = its bits
    mov dh, [nv_pc]
    shl dh, cl                  ; DH = its value
    mov ax, [nv_pg0]
    mov es, ax
    mov al, [es:di]
    cmp byte [nv_pxor], 0
    jne .cx
    not dl
    and al, dl
    or al, dh
    mov [es:di], al
    ret
.cx:
    xor al, dh
    mov [es:di], al
    ret

; nv_mxy - AX, BX = a place in su (x, y): AX, BX = the map's pixel
nv_mxy:
    push bx
    mov si, [nv_ly]
    imul word [si + LY_MKX]
    mov cx, [si + LY_MAPW]
    shr cx, 1
    add dx, cx
    pop ax
    push dx
    imul word [si + LY_MKY]
    mov bx, [nv_mcy]
    sub bx, dx
    pop ax
    ret

; nv_mdots - SI -> pixel offsets (db dx, dy; 80h ends) round AX, BX
nv_mdots:
    mov [nv_qx], ax
    mov [nv_qy], bx
.l:
    lodsb
    cmp al, 80h
    je .x
    cbw
    add ax, [nv_qx]
    push ax
    lodsb
    cbw
    add ax, [nv_qy]
    mov bx, ax
    pop ax
    push si
    call nv_pset
    pop si
    jmp short .l
.x:
    ret
nv_g_sun:   db -2,0, -1,0, 0,0, 1,0, 2,0, 0,-2, 0,-1, 0,1, 0,2, -1,-1, 1,-1, -1,1, 1,1, 80h
nv_g_pln:   db -1,-1, 0,-1, 1,-1, -1,0, 0,0, 1,0, -1,1, 0,1, 1,1, 80h
nv_g_loc:   db -1,-1, 0,-1, 1,-1, -1,0, 1,0, -1,1, 0,1, 1,1, 80h
nv_g_neb:   db -3,0, 3,0, 0,-3, 0,3, -2,-2, 2,-2, -2,2, 2,2, 80h
nv_g_you:   db -4,0, -3,0, 3,0, 4,0, 0,-4, 0,-3, 0,3, 0,4, 80h
nv_g_tgt:   db 0,-4, -2,-2, 2,-2, -4,0, 4,0, -2,2, 2,2, 0,4, 80h  ; (nv_g_site x 2)
nv_g_sel:   db -4,-4, -3,-4, 3,-4, 4,-4, -4,-3, 4,-3, -4,3, 4,3, -4,4, -3,4, 3,4, 4,4, 80h

; nv_mcirc - a dotted circle: AX, BX = its centre (su), CX = its radius (su)
nv_mcirc:
    mov [nv_cx0], ax
    mov [nv_cy0], bx
    mov [nv_cr], cx
    xor ax, ax
.l:
    push ax
    push ds
    pop es
    push ax
    call nv_cosf
    imul word [nv_cr]
    call nv_sar14
    add ax, [nv_cx0]
    mov [nv_qx2], ax
    pop ax
    sub ax, 256
    and ax, 1023
    call nv_cosf
    imul word [nv_cr]
    call nv_sar14
    add ax, [nv_cy0]
    mov bx, ax
    mov ax, [nv_qx2]
    call nv_mxy
    call nv_pset
    pop ax
    add ax, 16
    cmp ax, 1024
    jb .l
    ret

; nv_mline - a DOTTED line, pixels AX, BX to CX, DX: a dot every 1/16
nv_mline:
    mov [nv_lx0], ax
    mov [nv_ly0], bx
    sub cx, ax
    sub dx, bx
    mov [nv_ldx], cx
    mov [nv_ldy], dx
    mov cx, 2
.l:
    push cx
    mov ax, [nv_ldx]
    imul cx
    mov bx, 32
    idiv bx
    add ax, [nv_lx0]
    push ax
    mov ax, [nv_ldy]
    imul cx
    mov bx, 32
    idiv bx
    add ax, [nv_ly0]
    mov bx, ax
    pop ax
    call nv_pset
    pop cx
    add cx, 2
    cmp cx, 31
    jb .l
    ret

; nv_mpoi - BL = a POI -> AX, BX = its pixel on the map
nv_mpoi:
    mov es, [rr_ctx + RRC_STATE]
    call nv_bx16
    mov ax, [es:SYP + bx]
    mov bx, [es:SYP + bx + 2]
    jmp nv_mxy

; nv_mover - the CHOICE drawn (XOR, so the same call takes it away): its
; bracket and a dashed line to it from where you are
nv_mover:
    mov byte [nv_pxor], 1
    mov al, NVC_VAL
    call nv_mcol
    mov bl, [nv_mcho]
    call nv_mpoi
    push ax
    push bx
    mov si, nv_g_sel
    call nv_mdots
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:NV + NVB_P]
    mov bx, [es:NV + NVB_P + 2]
    call nv_mxy
    pop dx
    pop cx
    call nv_mline
    mov byte [nv_pxor], 0
    jmp nv_gcoff

; nv_mrow - AL = a POI: its line of the list (17.12.1: '+' here; a STATION
; '-' before its name - it belongs to the planet above it; a gate's '>' is
; its name's; THE CHOICE the whole row inverse, SINK on SPAP: legible on a
; 1bpp adapter, and no '>' to read as a gate's; who holds the place is the
; short scan's HELD BY line, 21.5, not a letter here)
nv_mrow:
    mov [nv_mrw], al
    call nv_gcoff
    mov si, [nv_ly]
    mov cx, [G(RRG_SW)]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    sub cx, [si + LY_MAPL]
    call nv_lset0
    call nv_mlpt
    mov bl, [nv_mrw]
    call nv_poiname
    mov al, ' '
    mov es, [rr_ctx + RRC_STATE]
    cmp bl, [es:NV + NVB_HERE]
    jne .v
    mov al, '+'
    jmp short .h
.v:
    test byte [es:NV + NVB_FLAGS], NVF_FUEL ; (17.12.1.4) WHERE YOU HAVE
    jz .h                       ; BEEN, a run's: bit i of the RUN block's
    mov cl, bl                  ; node's word (RRRN_VMAP, RR_ABI 130), a
    mov dx, 1                   ; centred dot (rrnav.map_mark; POI i < 16).
    shl dx, cl                  ; (BX: .h's way on reads nv_mrw again)
    mov bl, [es:RRST_RUN + RRRN_NODE]
    xor bh, bh
    shl bx, 1
    test [es:RRST_RUN + RRRN_VMAP + bx], dx
    jz .h
    mov al, NV_GDOT
.h:
    cmp al, '+'                 ; (24.13) A LOG TARGET here: `!` (HERE's +
    je .h1                      ; wins; a run's)
    test byte [es:NV + NVB_FLAGS], NVF_FUEL
    jz .h1
    push ax
    mov al, [nv_mrw]
    mov ah, [es:RRST_RUN + RRRN_NODE]
    call nv_ltgt
    pop ax
    jnc .h1
    mov al, '!'
.h1:
    xor cx, cx
    call nv_gput
    mov dx, 1
    mov bl, [nv_mrw]
    call nv_bx16
    cmp byte [es:SYP + bx + 5], NVK_STATION
    jne .p
    mov al, '-'                 ; (a station: one cell in)
    mov cx, dx
    call nv_gput
    inc dx
.p:
    push ds
    pop es
    mov si, nv_nbuf
    mov cx, 12
    call nv_gstr
    mov byte [nv_link2], NVC_LAB
.c:
    mov es, [rr_ctx + RRC_STATE]    ; (F1, 17.12.1) A RUN'S: the place's
    test byte [es:NV + NVB_FLAGS], NVF_FUEL ; subspace COST in cells 10-11
    jz .e                           ; (rrnav.place_cost), the row in the
    mov bl, [nv_mrw]                ; warning ink when the tank is short of
    cmp bl, [es:NV + NVB_HERE]      ; it, a station's too (F2, 17.8.2: a J
    je .e                           ; there drops out on the way)
    call nv_mcost
    push ax
    aam                             ; AH tens, AL units
    add ax, '00'
    cmp ah, '0'
    jne .t
    mov ah, ' '
.t:
    xchg al, ah
    mov word [nv_tb], ax
    mov byte [nv_tb + 2], 0
    push ds
    pop es
    mov si, nv_tb
    mov cx, 2
    mov dx, 10
    call nv_gstr
    pop ax
    mov es, [rr_ctx + RRC_STATE]
    cmp al, [es:NV + NVB_SFUEL]
    jbe .e
    mov byte [nv_link2], NVC_HOT
.e:
    mov al, [nv_mrw]
    cmp al, [nv_mcho]           ; THE CHOICE: inverse, the row put once -
    jne .e1                     ; on the WARNING's paper when the tank is
    mov ah, NVC_SPAP            ; short of it (the warning wins: 17.12.1)
    cmp byte [nv_link2], NVC_HOT
    jne .e0
    mov ah, NVC_HOT
.e0:
    mov [nv_lpap], ah
    mov byte [nv_link2], NVC_SINK
.e1:
    xor ah, ah
    mul byte [nv_mpt]
    add ax, [nv_ml0]
    mov bx, ax
    mov si, [nv_ly]
    mov ax, [si + LY_MAPL]
    jmp nv_tline

; nv_mlpt - a list or info line's rows by the list's pitch (17.12.1.2): at 8,
; 8 rows, the glyphs from the top; at 9 and up, 9 - a row of the line's
; paper above the glyphs and one below, so the choice's inverse row has
; paper round its text, and a pitch of 9 leaves no black between lines
; that the next line's glyphs would touch
nv_mlpt:
    mov word [nv_lpt], 8
    cmp byte [nv_mpt], 8
    je .x
    mov word [nv_lpt], 9
    mov word [nv_lr0], 1
.x:
    ret

; nv_minfo - the choice's range, the jump's time and its risk, under the
; list: worked out with NAV's own routines on a COPY of the block, which is
; put back (no tick runs here: the block does not move)
nv_minfo:
    mov bl, [nv_mcho]
    push ds
    mov ax, ds
    mov ds, [rr_ctx + RRC_STATE]
    mov es, ax                  ; (ES = ours for the arithmetic's tables,
    call nv_mcalc               ; rrnavm.inc: NAV's NP_OWN is NAV's)
    pop ds
    mov [nv_mrisk], dx
    mov [nv_mjt], cx
    push ax                     ; RNG nnnnK KM
    call nv_gcoff
    push ds
    pop es
    mov di, nv_tb
    mov si, nv_s_rng
    call nv_scat
    pop ax
    call nv_sdec
    mov si, nv_s_kkm
    call nv_scat
    mov ax, NVC_VAL << 8 | 0
    call .ln
    mov es, [rr_ctx + RRC_STATE]    ; (17.8.2) A RUN'S CHOICE PAST THE TANK:
    test byte [es:NV + NVB_FLAGS], NVF_FUEL ; the JMP line reads OUT OF
    jz .jm                          ; REACH in the warning ink (the row's
    mov bl, [nv_mcho]               ; ink, 17.12.1, is the list's; this is
    cmp bl, [es:NV + NVB_HERE]      ; the words - RNG's 12 cells at most)
    je .jm
    call nv_mcost
    mov es, [rr_ctx + RRC_STATE]
    cmp al, [es:NV + NVB_SFUEL]
    jbe .jm
    push ds
    pop es
    mov di, nv_tb
    mov si, nv_s_slow
    call nv_scat
    mov ax, NVC_HOT << 8 | 1
    jmp short .j1
.jm:
    push ds
    pop es
    mov di, nv_tb               ; JMP n.n S
    mov si, nv_s_jmp
    call nv_scat
    mov ax, [nv_mjt]
    xor dx, dx
    mov bx, 10
    div bx
    push dx
    call nv_sdec
    mov byte [di], '.'
    inc di
    pop ax
    add al, '0'
    mov ah, ' '
    stosw
    mov ax, 'S'
    stosw
    mov ax, NVC_VAL << 8 | 1
.j1:
    call .ln
    push ds
    pop es
    mov di, nv_tb               ; RISK nn%
    mov si, nv_s_risk
    call nv_scat
    mov ax, [nv_mrisk]
    call nv_sdec
    mov ax, '%'
    stosw
    mov ax, NVC_HOT << 8 | 2
.ln:                            ; AL = the info line (0..2): nv_tb there,
    mov [nv_mil], al            ; in the ink AH
    push ax
    mov si, [nv_ly]
    mov cx, [G(RRG_SW)]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    sub cx, [si + LY_MAPL]
    call nv_lset0
    call nv_mlpt
    push ds
    pop es
    mov si, nv_tb
    mov cx, 30
    xor dx, dx
    call nv_gstr
    pop ax
    mov [nv_link2], ah
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SY + 3]
    add al, [nv_mil]
    inc ax
    xor ah, ah
    mul byte [nv_mpt]
    add ax, [nv_ml0]
    mov bx, ax
    mov si, [nv_ly]
    mov ax, [si + LY_MAPL]
    jmp nv_tline

; nv_mscan - THE MAP'S SHORT SCAN (17.12.1.1; the owner, 2026-12-08): the
; choice's compact scan at the foot of the list's column, under the info -
; its name, then its scan's FIELDS as the compact scan lays them (nv_fbox's
; flow, stopped at the fields: KIND - a sky body's form - THREAT, FACTION,
; ORBIT, FUEL, what its entry has), each line put ONCE over what it held,
; the lines past them as paper, down to the foot. No entry: NO SCAN RETURN
nv_mscan:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SY + 3]         ; its first row: the info's last + 1
    add al, 4
    mul byte [nv_mpt]
    add ax, [nv_ml0]
    mov [nv_msy], ax
    mov si, [nv_ly]
    mov ax, [G(RRG_SH)]         ; the lines that fit above the foot
    sub ax, 9
    sub ax, [nv_msy]
    jbe .x
    xor dx, dx
    div word [si + LY_PT]
    mov [nv_bn], ax
    mov bl, [nv_mcho]           ; THE NAME, and (17.12.1.5) the page's
    call nv_poiname             ; mark at the column's right
    call nv_mpgl
    mov si, nv_tb
    mov al, NVC_VAL
    call .ln
    call nv_mpkind              ; (17.12.1.6) the page shown: THE SERVICES
    cmp al, 1                   ; or THE PRICES - its lines, the rest paper
    jb .p1
    ja .pr
    call nv_msvc
    jmp short .pap
.pr:
    call nv_mprice
    jmp short .pap
.p1:
    call nv_msit1               ; (22.3) A SITE: SITE: <ITS WORD> ...
    pushf
    call nv_mheld               ; (21.5) WHO HOLDS IT, in words
    popf
    jnc .nst
    call nv_msit2               ; ... its THREAT, SPENT; the rest paper
    mov byte [nv_fstg], 3
    mov byte [nv_fstop], 1
    jmp short .rest
.nst:
    call nv_jammed              ; (21.10) A PULSAR'S SYSTEM: no scan -
    jnz .scan                   ; SCANS JAMMED: PULSAR, the rest paper
    mov si, nv_s_mjam
    mov al, NVC_HOT
    jmp short .nl
.scan:
    mov bl, RRT_TK_POI          ; ITS SCAN (an authored row, or the
    mov bh, [nv_mcho]           ; expander's: nv_tfind)
    call nv_tfind
    jc .none
    add si, 2                   ; (past pic, picid: the title)
    call nv_fat
    mov word [nv_fseen], 1 << RRT_F_FACTION ; (HELD BY said it: no FACTION)
    mov byte [nv_fstop], 1      ; (the fields alone: the short scan)
    xor ax, ax
    mov [nv_fsel], ax           ; (every key - FACTION too: HOOK, the
    mov [nv_fskip], ax          ; factions wave's per-POI faction comes
    mov [nv_tdm], al            ; through as the entry's FACTION field)
.rest:
    mov dx, [nv_bn]             ; the rest: the flow's lines, then paper
    call .lw
    mov si, [nv_ly]
    mov ax, [si + LY_MAPL]
    mov bx, [nv_msy]
    call nv_fbox
    mov ax, [rr_ctx + RRC_SCENE] ; (the flow's own segment back)
    mov [nv_fseg], ax
.x:
    ret
.none:
    mov si, nv_s_mnone
    mov al, NVC_LAB
.nl:
    call .ln
.pap:
    mov byte [nv_fstg], 3       ; (a flow with nothing: paper)
    mov byte [nv_fstop], 1
    jmp short .rest
.ln:                            ; DS:SI a line in role AL at nv_msy, if
    cmp word [nv_bn], 0         ; a line is left
    je .lx
    push ax
    push si
    call .lw
    call nv_lset
    pop si
    pop ax
    mov [nv_link2], al
    push ds
    pop es
    mov cx, 30
    mov dx, 1
    call nv_gstr
.lp:                            ; (the mask built: put, the next line)
    mov si, [nv_ly]
    mov ax, [si + LY_MAPL]
    mov bx, [nv_msy]
    call nv_tline
    mov si, [nv_ly]
    mov ax, [si + LY_PT]
    add [nv_msy], ax
    dec word [nv_bn]
.lx:
    ret
.lw:                            ; CX = the column's bytes
    mov cx, [G(RRG_SW)]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov si, [nv_ly]
    sub cx, [si + LY_MAPL]
    ret

; nv_mheld - (21.5) the short scan's HELD BY line, under the name: the
; faction holding the choice - POI byte 10, a station's owner, anything else
; its AREA's - in words, a field's shape (the label's ink to LY_LW, the
; name the value's); NOBODY no line. The entry's own FACTION field is not
; shown after it (nv_mscan: nv_fseen)
nv_mheld:
    cmp word [nv_bn], 0
    je .x
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [nv_mcho]
    call nv_bx16
    mov al, [es:SYP + bx + 10]
    or al, al
    jz .x
    cmp al, NV_NFAC
    jae .x
    push ax
    call nv_mscan.lw
    call nv_lset
    push ds
    pop es
    mov si, nv_s_held
    mov cx, 8
    mov dx, 1
    call nv_gstr
    mov si, [nv_ly]
    mov dx, [si + LY_LW]        ; (the value's cell; the split in bytes)
    mov ax, dx
    cmp byte [nv_lfont], 0
    je .l8
    shr ax, 1
.l8:
    mov [nv_lsplit], ax
    pop ax
    mov si, nv_fname
    call nv_snthe
    mov cx, 12
    call nv_gstr
    jmp nv_mscan.lp
.x:
    ret

; nv_mpkind - (17.12.1.6) the short scan's pages for the choice: AH = the
; set, a bit a page - 1 the scan, 2 the SERVICES, 4 the PRICES: a station
; all three, a run's SETTLED planet the scan and the PRICES, anything else
; the scan alone - AL = the page shown, nv_mpg's if the set has it, else
; the scan (rrnav.map_pages, map_shown). ES = STATE. Clobbers BX CL
nv_mpkind:
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [nv_mcho]
    call nv_bx16
    mov ah, 7
    cmp byte [es:SYP + bx + 5], NVK_STATION
    je .k
    mov ah, 1
    call nv_grun
    jc .k
    mov bl, [nv_mcho]
    call sf_settled
    jnc .k
    mov ah, 5
.k:
    mov cl, [nv_mpg]
    mov al, 1
    shl al, cl
    test ah, al
    mov al, cl
    jnz .x
    xor al, al
.x:
    ret

; nv_mpgl - (17.12.1.5, 17.12.1.6) the short scan's NAME line in nv_tb:
; nv_nbuf, then - a choice with more than one page - the page's mark <i/n>
; ending at the column's last cell (the line is put from cell 1;
; rrnav.map_page_mark). Clobbers AX BX CX DX SI DI ES
nv_mpgl:
    call nv_mpkind
    xchg ax, dx                 ; DL = the page, DH = the set
    push ds
    pop es
    mov si, nv_nbuf
    mov di, nv_tb
    call nv_scat
    cmp dh, 1                   ; (one page, the scan: the name alone)
    je .x
    mov ch, 3                   ; CL = its place, CH = the pages: a station's
    mov cl, dl                  ; three (7) - the place the page - or a
    cmp dh, 7                   ; settled planet's two (5): the scan 0, the
    je .t                       ; PRICES 1
    mov ch, 2
    shr cl, 1
.t:
    push cx
    call nv_mscan.lw            ; CX = the column's bytes: its cells
    cmp byte [si + LY_FNT], 0
    je .c
    shl cx, 1
.c:
    add cx, nv_tb - 6           ; (from cell 1, the mark's five)
.p:
    cmp di, cx
    jae .m
    mov al, ' '
    stosb
    jmp short .p
.m:
    pop cx
    mov ax, '<1'
    add ah, cl
    stosw
    mov ax, '/0'
    add ah, ch
    stosw
    mov ax, '>'
    stosw
.x:
    ret

; nv_msvc - (17.12.1.6; the owner, 2026-12-13: "we lost 'Fuel: Sub / Fuel:
; Sub + Jump' on the quickscan") THE SERVICES PAGE of a station, under the
; name, in the field's shape: FUEL - the scan's own word, SUB ONLY or JUMP
; + SUB (nv_xfuel: fu_stock past what the run bought there) - then OFFERS
; and what STN's record offers docked (st_srec's draws: REPAIR, REARM,
; OUTFIT, MARKET each under its odds off mix(the system's seed, the POI);
; the start station all of them, 27.6.1; a YARD a market, 19.18.12), two
; words a line (the longest pair 13 cells: the 320-wide value's 14); none:
; NOTHING (rrnav.map_services). Clobbers all but DS BP
nv_msvc:
    mov bl, [nv_mcho]
    mov [nv_xi], bl
    call nv_poiname             ; (nv_nbuf: the YARD's name, below)
    call nv_xfuel               ; FUEL
    mov si, nv_s_fsub
    dec al
    jnz .f
    mov si, nv_s_fjmp
.f:
    push ds
    pop es
    mov di, nv_tb
    call nv_scat
    mov si, nv_tlab
    mov al, RRT_F_FUEL - 1
    call nv_gnth
    call nv_mprice.kv
    mov bl, [nv_mcho]           ; OFFERS: STN's draws (st_srec)
    call nv_xhome
    push dx
    mov ax, [es:SY + 10]
    xchg dx, bx                 ; (DX = the POI)
    call tr_mix
    xor bx, bx                  ; BL = what it does NOT offer (RRSS_*)
    mov si, nv_msod
.d:
    call tr_lcg
    cmp ah, [si]
    jb .o
    or bl, [si + 1]
.o:
    inc si
    inc si
    cmp si, nv_msod + 8
    jb .d
    pop dx
    cmp dl, 3                   ; (27.6.1) the start station: everything
    jne .yd
    xor bl, bl
.yd:
    push ds
    pop es
    mov si, nv_nbuf             ; (19.18.12) a YARD always buys
    mov di, nv_s_yds
    mov cx, 5
    repe cmpsb
    jne .w
    and bl, ~RRSS_MARKET & 0FFh
.w:
    mov di, nv_tb               ; THE WORDS, two a line (BH: the words put)
    mov si, nv_msod
.wl:
    test bl, [si + 1]
    jnz .wn
    cmp bh, 2                   ; (two on the line: it is put)
    jne .w1
    call .fl
.w1:
    push si
    mov ax, si
    sub ax, nv_msod
    shr al, 1
    mov si, nv_s_svw
    call nv_gnth
    push ds
    pop es
    cmp di, nv_tb
    je .cp
    mov byte [di], ' '
    inc di
.cp:
    call nv_scat
    pop si
    inc bh
.wn:
    inc si
    inc si
    cmp si, nv_msod + 8
    jb .wl
    cmp di, nv_tb               ; (none: NOTHING)
    jne .fl
    mov si, nv_s_gnoth
    push ds
    pop es
    call nv_scat
.fl:                            ; nv_tb put, OFFERS on the first line (BH
    push bx                     ; 2 or less). Keeps BX SI; DI -> nv_tb
    push si
    mov si, nv_s_offr
    cmp bh, 2
    jbe .f1
    xor si, si
.f1:
    call nv_mprice.kv
    pop si
    pop bx
    mov di, nv_tb
    ret
nv_s_fsub:  db 'SUB ONLY', 0        ; (rrgal.FUEL_WORDS: the scan's FUEL)
nv_s_fjmp:  db 'JUMP + SUB', 0
nv_s_offr:  db 'OFFERS', 0
nv_s_svw:   db 'REPAIR', 0, 'REARM', 0, 'OUTFIT', 0, 'MARKET', 0
nv_s_yds:   db 'YARDS'              ; (rrship.YARD_WORD)
nv_msod:    db TR_ODREP, RRSS_REPAIR, TR_ODARM, RRSS_REARM ; (st_odds')
            db TR_ODOUT, RRSS_OUTFIT, TR_ODMKT, RRSS_MARKET

; nv_mprice - (17.12.1.5; the owner, 2026-12-13) THE PRICES PAGE, under the
; name: the choice's market as STN would show it docked now - a market
; station of HERE's first three at its level (the tier's, moved by its
; faction's standing: st_srec's), a SETTLED planet's surface market at the
; tier's (sf_settled) - from the engine (tr_here, tr_mkt): MAKES its MADE
; HERE / MADE NEARBY goods' asks, NEEDS its NEEDED bids, WANTS its WANTED
; ones (a surface market's TRADES bid: its one want), a good a line in the
; goods' order, the word on a group's first; MAKES NOTHING, WANTS NOTHING;
; NO MARKET; PRICES NOT KNOWN out of a run (rrnav.map_prices). HERE's
; system: its prices are always known (21.15.1). Clobbers all but DS BP
nv_mprice:
    call nv_grun                ; (ES = STATE)
    mov si, nv_s_gnokn
    jc .one
    mov al, [es:SY + 13]        ; THE LEVEL: the tier's (tr_tlvl's eight)
    cmp al, 7
    jbe .t
    mov al, 7
.t:
    mov bl, al
    xor bh, bh
    mov al, [tr_tlvl + bx]
    xor ah, ah
    mov [tr_lvl], ax
    mov byte [nv_mpsf], 0
    mov bl, [nv_mcho]
    call nv_bx16
    cmp byte [es:SYP + bx + 5], NVK_STATION
    je .stn
    mov bl, [nv_mcho]           ; (a settled planet: POI | 80h, the tier's)
    call sf_settled
    jnc .nom
    mov byte [nv_mpsf], 80h
    jmp short .go
.stn:
    mov bl, [es:SYP + bx + 10]  ; (24.10) ITS FACTION's standing s: the
    dec bl                      ; level x (16 - s >> 2) / 16
    cmp bl, 6
    jae .go
    xor bh, bh
    mov al, [es:RRST_RUN + RRRN_STAND + bx]
    sar al, 1
    sar al, 1
    cbw
    neg ax
    add ax, 16
    mul word [tr_lvl]
    mov cl, 4
    shr ax, cl
    mov [tr_lvl], ax
.go:
    call tr_here
    mov al, [nv_mcho]
    or al, [nv_mpsf]
    call tr_mkt
    mov si, tr_out              ; (no role anywhere: no market)
    mov cx, TR_NG
    xor al, al
.r:
    or al, [si]
    add si, TR_REC
    loop .r
    or al, al
    jnz .mk
.nom:
    mov si, nv_s_gnomk
.one:
    mov al, NVC_LAB
    jmp nv_mscan.ln
.mk:
    xor dx, dx                  ; DL = the group, DH = demand lines put
.grp:
    xor cx, cx                  ; CL = the good, CH = its group's lines
.g:
    call .match
    jnc .gn
    push cx
    push dx
    call .put
    pop dx
    pop cx
    inc ch
.gn:
    inc cl
    cmp cl, TR_NG
    jb .g
    or dl, dl                   ; MAKES NOTHING
    jnz .g1
    or ch, ch
    jnz .g2
    push dx
    mov si, nv_s_gmake
    call .noth
    pop dx
    jmp short .g2
.g1:
    add dh, ch
    cmp dl, 2                   ; WANTS NOTHING: no demand at all
    jne .g2
    or dh, dh
    jnz .x
    mov si, nv_s_gwant
.noth:
    push si
    push ds
    pop es
    mov si, nv_s_gnoth
    mov di, nv_tb
    call nv_scat
    pop si
    jmp .kv
.g2:
    inc dl
    cmp dl, 3
    jb .grp
.x:
    ret
.match:                         ; DL = the group, CL = the good -> CF=1 a
    mov al, cl                  ; line, AX its price (0: none)
    mov ah, TR_REC
    mul ah
    mov si, ax
    mov al, [tr_out + si]       ; (the role)
    mov bx, [tr_out + si + 4]   ; (the ask)
    or dl, dl
    jnz .m1
    cmp al, R_P
    je .y
    cmp al, R_R
    je .y
    clc
    ret
.m1:
    mov bx, [tr_out + si + 6]   ; (the bid)
    cmp dl, 1
    jne .m2
    cmp al, R_N
    je .y
    clc
    ret
.m2:
    cmp al, R_D
    je .y
    cmp al, R_T
    jne .n
    cmp byte [nv_mpsf], 0
    je .n
.y:
    mov ax, bx
    stc
    ret
.n:
    clc
    ret
.put:                           ; the line: the group's word on its first
    xor bx, bx                  ; (CH 0), the good CL's name in ten cells,
    or ch, ch                   ; its price AX right in four (none: the
    jnz .p0                     ; name alone)
    mov bl, dl
    shl bx, 1
    mov bx, [.words + bx]
.p0:
    push bx
    push ax
    push ds
    pop es
    mov al, cl
    mov si, tr_gnames
    call nv_gnth
    mov di, nv_tb
    call nv_scat
    pop ax
    or ax, ax
    jz .pz
    mov bx, nv_tb + 10
.pp:
    cmp di, bx
    jae .pd
    mov byte [di], ' '
    inc di
    jmp short .pp
.pd:
    push di
    mov di, nv_xd
    call nv_sdec
    mov cx, di
    sub cx, nv_xd
    pop di
    mov al, ' '
    mov dx, 4
    sub dx, cx
    jbe .cp
.sp:
    stosb
    dec dx
    jnz .sp
.cp:
    mov si, nv_xd
    rep movsb
.pz:
    mov byte [di], 0
    pop si
.kv:                            ; the word DS:SI (0: none) from cell 1,
    cmp word [nv_bn], 0         ; nv_tb from LY_LW - a field's shape
    je .x
    push si
    call nv_mscan.lw
    call nv_lset
    pop si
    push ds
    pop es
    or si, si
    jz .k1
    mov cx, 6                   ; (17.12.1.6: OFFERS)
    mov dx, 1
    call nv_gstr
.k1:
    mov si, [nv_ly]
    mov dx, [si + LY_LW]        ; (the value's cell; the split in bytes)
    mov ax, dx
    cmp byte [nv_lfont], 0
    je .k8
    shr ax, 1
.k8:
    mov [nv_lsplit], ax
    mov si, nv_tb
    mov cx, 30
    call nv_gstr
    jmp nv_mscan.lp
.words:
    dw nv_s_gmake, nv_s_gneed, nv_s_gwant

; nv_mcost - BL = a POI (DS = ours): AL = the subspace cost of a jump to it
; from P (rrnav.place_cost: (run >> SUB_SH) + SUB_ADD, AH 0) - nv_stop on a
; copy of the block, put back. Clobbers BX CX DX SI DI ES
nv_mcost:
    push ds
    mov ax, ds
    mov es, ax
    mov ds, [rr_ctx + RRC_STATE]
    call nv_msave
    push word [NP_W2]
    push ds
    push es
    pop ds
    pop es
    call nv_mrest
    pop ax
    mov cl, NV_SUB_SH
    shr ax, cl
    add al, NV_SUB_ADD
    xor ah, ah
    pop ds
    ret

; nv_msave - BL = a POI, DS = STATE, ES = ours: the NAV block aside (nv_mblk)
; and nv_stop from P. nv_mrest - DS = ours, ES = STATE: the block put back.
; nv_mcost's and nv_mcalc's, once (size pass)
nv_msave:
    push bx
    mov si, NV
    mov di, nv_mblk
    mov cx, NVB_SIZE
    cld
    rep movsb
    pop bx
    mov ax, [NV + NVB_P]
    mov [NV + NVB_P0], ax
    mov ax, [NV + NVB_P + 2]
    mov [NV + NVB_P0 + 2], ax
    mov ax, [NV + NVB_P + 4]
    mov [NV + NVB_P0 + 4], ax
    xor bh, bh
    jmp nv_stop
nv_mrest:
    mov si, nv_mblk
    mov di, NV
    mov cx, NVB_SIZE
    cld
    rep movsb
    ret

; nv_mcalc - BL = a POI, DS = STATE, ES = ours: AX = the range in thousands
; of km, CX = the jump's tenths of a second, DX = the risk in percent (the
; product of the misses at its decision points, rrnav.risk_pct). The block
; is copied aside and put back
nv_mcalc:
    call nv_msave
    xor si, si                  ; the range: |Ps - P0| / 10
.d:
    mov ax, [NV + NVB_PS + si]
    sub ax, [NV + NVB_P0 + si]
    mov [NP_V + si], ax
    inc si
    inc si
    cmp si, 6
    jb .d
    mov si, NP_V
    call nv_sq3
    call nv_isqrt
    xor dx, dx
    mov bx, 10
    div bx
    mov [es:nv_mrng], ax
    mov ax, [NV + NVB_JN]       ; tenths: jn x 563 / 2048 (36.41 ticks a second)
    mov cx, 563
    mul cx
    mov cx, 2048
    div cx
    mov [es:nv_mjt], ax
    mov word [es:nv_mq], 65535  ; the misses, 0.16
    mov ax, NV_SEG_TICKS
.r:
    mov cx, [NV + NVB_JN]
    sub cx, NV_SEG_TICKS / 2
    cmp ax, cx
    jg .rd
    push ax
    mov [NV + NVB_JT], ax
    call nv_jpos
    mov ax, [NV + NVB_P]
    mov [NP_R], ax
    mov ax, [NV + NVB_P + 2]
    mov [NP_R + 2], ax
    call nv_zodds               ; (12.7.12: the fit's odds, as the roll's)
    xor ah, ah
    mov cx, 256
    sub cx, ax
    mov ax, [es:nv_mq]
    mul cx
    mov al, ah
    mov ah, dl
    mov [es:nv_mq], ax
    pop ax
    add ax, NV_SEG_TICKS
    jmp short .r
.rd:
    push ds                     ; the block put back
    push es
    pop ds
    pop es
    call nv_mrest
    push ds
    push es
    pop ds
    pop es
    mov ax, 65535
    sub ax, [es:nv_mq]
    mov cx, 100
    mul cx
    mov ax, [es:nv_mrng]
    mov cx, [es:nv_mjt]
    ret

; nv_fmap - mode MAP's frame: the screen once, whole; then nothing until a key
nv_fmap:
    cmp byte [nv_mst], 0
    jne .x
    mov byte [nv_mst], 1
    mov byte [nv_msd], 0        ; (drawn whole - M, G: a held note said again)
    cmp byte [nv_gal], 1        ; THE GALAXY's map (G5); 2 the LOG (24.13)
    jb .sy
    je .g
    jmp nv_lopen
.g:
    jmp nv_gopen
.sy:
    mov es, [rr_ctx + RRC_STATE]
    xor al, al                  ; (24.13) the LOG's target POI first (its
    xchg al, [nv_mwant]         ; Enter in its system, 2026-12-11)...
    dec ax
    cmp al, [es:SY + 3]
    jb .s
    mov al, [es:NV + NVB_SEL]   ; the choice starts at the selection, or here
    cmp al, 0FFh
    jne .s
    mov al, [es:NV + NVB_HERE]
    cmp al, 0FFh
    jne .s
    xor al, al
.s:
    mov [nv_mcho], al
    mov ax, 9                   ; the list's rows: 9 a line - a black row
    mov bx, 12                  ; between the choice's inverse row and the
    cmp word [G(RRG_SH)], 300   ; next (17.12.1.2) - or 8 where more than
    jb .lo                      ; NV_MP9 POIs would leave the short scan
    mov ax, 11                  ; under four lines (17.12.1.1); Hercules 11
    mov bx, 16
    jmp short .r
.lo:
    cmp byte [es:SY + 3], NV_MP9
    jbe .r
    dec ax
.r:
    mov [nv_mpt], al
    mov [nv_ml0], bx
    mov si, [nv_ly]
    mov ax, [si + LY_MAPH]
    shr ax, 1
    add ax, bx
    mov [nv_mcy], ax
    mov byte [nv_ppap], NVC_BG  ; the screen black
    call nv_fsall
    push ds                     ; the title
    pop es
    mov si, nv_s_sys
    mov di, nv_tb
    call nv_scat
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SY + 12]        ; (the POI whose name is the system's)
    mov bl, al
    push di
    call nv_poiname
    pop di
    push ds
    pop es
    mov si, nv_nbuf
    call nv_scat
    mov es, [rr_ctx + RRC_STATE] ; (17.12.1.3) WHO HOLDS IT: the system's
    mov al, [es:SY + 14]        ; primary faction, once - none for NOBODY
    push ds
    pop es
    dec ax
    cmp al, NV_NFAC - 1
    jae .tn
    inc ax
    push ax
    mov si, nv_s_held + 8       ; (" - ")
    call nv_scat
    pop ax
    mov si, nv_fname
    call nv_snthe
    call nv_scat
.tn:
    mov cx, 30
    call nv_lset0
    mov si, nv_tb
    mov cx, 30
    mov dx, 0
    call nv_gstr
    mov byte [nv_link1], NVC_LAB ; (rule B: SYSTEM the label, the rest
    mov word [nv_lsplit], 7     ; values)
    xor ax, ax
    mov bx, 2
    mov word [nv_lpt], 8
    call nv_tline
    mov cx, 40                  ; the foot
    call nv_lset0
    push ds
    pop es
    mov si, nv_s_mfoot
    mov cx, 40
    mov dx, 0
    call nv_gstr
    mov byte [nv_link2], NVC_LAB
    xor ax, ax
    mov bx, [G(RRG_SH)]
    sub bx, 9
    call nv_tline
    mov al, NVC_HOT             ; THE ZONES that are dangerous: dotted
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SY + 3]
    mov ah, 16
    mul ah
    add ax, SYP
    mov [nv_mz], ax             ; the zones' records
    mov cl, [es:SY + 4]
    xor ch, ch
    jcxz .z9
.z:
    push cx
    mov es, [rr_ctx + RRC_STATE]
    mov si, [nv_mz]
    add word [nv_mz], 8
    mov al, [es:si]
    and al, 15
    cmp al, 1
    ja .zn                      ; (a lane: its line is left out)
    je .zr
    cmp byte [es:si + 7], 0     ; a disc
    je .zn
    mov ax, [es:si + 1]
    mov bx, [es:si + 3]
    mov cx, [es:si + 5]
    call nv_mcirc
    jmp short .zn
.zr:
    cmp byte [es:si + 6], 0     ; a ring round a POI
    je .zn
    mov bl, [es:si + 1]
    xor bh, bh
    push cx
    mov cl, 4
    shl bx, cl
    pop cx
    mov ax, [es:SYP + bx]
    mov bx, [es:SYP + bx + 2]
    push ax
    push bx
    mov cx, [es:si + 2]
    call nv_mcirc
    pop bx
    pop ax
    mov es, [rr_ctx + RRC_STATE]
    mov si, [nv_mz]
    mov cx, [es:si - 8 + 4]
    call nv_mcirc
.zn:
    pop cx
    loop .z
.z9:
    mov es, [rr_ctx + RRC_STATE] ; THE POIs
    mov cl, [es:SY + 3]
    xor ch, ch
    xor bx, bx
.p:
    push cx
    push bx
    mov es, [rr_ctx + RRC_STATE]
    mov si, bx
    mov cl, 4
    shl si, cl
    mov al, [es:SYP + si + 5]
    mov dl, [es:SYP + si + 9]
    call nv_msitg               ; (22.3) a SITE: its own marker, SI, AH
    jnc .pg
    mov si, nv_g_sun
    mov ah, NVC_VAL
    cmp al, NVK_SUN
    je .pg
    mov si, nv_g_pln
    mov ah, NVC_LAB
    cmp al, NVK_PLANET
    je .pg
    mov si, nv_g_neb
    mov ah, NVC_HOT
    cmp al, NVK_NEBULA
    je .pg
    mov si, nv_g_loc
    mov ah, NVC_VAL
.pg:
    push si
    mov al, ah
    call nv_mcol
    pop si
    pop bx
    push bx
    push si
    call nv_mpoi
    pop si
    call nv_mdots
    pop bx
    push bx
    call nv_mtgt                ; (24.13) a log target's diamond
    pop bx
    push bx
    mov al, bl
    call nv_mrow
    pop bx
    pop cx
    inc bx
    loop .p
    mov al, NVC_VAL             ; where you are
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:NV + NVB_P]
    mov bx, [es:NV + NVB_P + 2]
    call nv_mxy
    mov si, nv_g_you
    call nv_mdots
    call nv_minfo
    call nv_mscan
    call nv_mover
    jmp nv_gcoff
.x:
    ret

; nv_mtgt - BL = a POI: (24.13, 2026-12-11) A LOG TARGET here, a run's - the
; galaxy map's target diamond (nv_g_tgt: nv_g_site twice its size, radius 4)
; round it in HOT, a SHAPE, so a 1bpp card reads it as every other one does.
; Clobbers all but DS BP
nv_mtgt:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:NV + NVB_FLAGS], NVF_FUEL
    jz .x
    mov al, bl
    mov ah, [es:RRST_RUN + RRRN_NODE]
    call nv_ltgt
    jnc .x
    push bx
    mov al, NVC_HOT
    call nv_mcol
    pop bx
    call nv_mpoi
    mov si, nv_g_tgt
    jmp nv_mdots
.x:
    ret

; nv_kmap - AX = a key on the map
nv_kmap:
    cmp byte [nv_gal], 1        ; (the galaxy's: its own keys, G5; the log's)
    jb .sm
    je .gk
    jmp nv_klog
.gk:
    jmp nv_kgal
.sm:
    cmp al, 27
    je .back
    cmp ah, RRKY_MAP
    je .back
    cmp ah, RRKY_GALAXY         ; G: the galaxy's map, in a run (18.19)
    jne .ng
    call nv_grun
    jc .x
    mov byte [nv_gal], 1
    mov byte [nv_mst], 0
    ret
.ng:
    cmp ah, RRKY_LOG            ; L: the LOG page (24.13), Esc back here
    jne .nl
    xor al, al
    jmp nv_lgo
.nl:
    cmp ah, RRKY_ENGAGE
    je .jump
    cmp al, 13                  ; Enter engages too (17.12.1)
    je .jump
    cmp ah, 4Bh                 ; (17.12.1.5) Left, Right: the short scan's
    je .pg                      ; page - the scan, the PRICES
    cmp ah, 4Dh
    je .pg
    mov al, 1                   ; (the arrows by SCANCODE: 19.12.2)
    cmp ah, 50h                 ; Down
    je .mv
    mov al, 0FFh
    cmp ah, 48h                 ; Up
    jne .x
.mv:
    push ax
    call nv_mover               ; (off: XOR)
    mov al, [nv_mcho]
    mov [nv_mold], al
    pop ax
    add al, [nv_mcho]
    mov es, [rr_ctx + RRC_STATE]
    mov ah, [es:SY + 3]
    cmp al, 0FFh
    jne .m1
    mov al, ah
    dec ax
.m1:
    cmp al, ah
    jb .m2
    xor al, al
.m2:
    mov [nv_mcho], al
    mov al, [nv_mold]
    call nv_mrow
    mov al, [nv_mcho]
    call nv_mrow
    call nv_minfo
    call nv_mscan
    call nv_mover
    jmp nv_gcoff
.pg:
    mov dh, ah                  ; (17.12.1.6) the next page the choice has,
    call nv_mpkind              ; Right on, Left back, round (rrnav.map_turn)
    mov cl, al
    mov ch, al
    mov dl, 1                   ; (Right +1, Left +2: mod 3)
    cmp dh, 4Dh
    je .pt
    inc dx
.pt:
    add cl, dl
    cmp cl, 3
    jb .pk
    sub cl, 3
.pk:
    mov al, 1
    shl al, cl
    test ah, al
    jz .pt
    cmp cl, ch                  ; (one page: nothing turns, nothing drawn)
    je .pgx
    mov [nv_mpg], cl            ; (the column alone, drawn again)
    call nv_mscan
.pgx:
    jmp nv_gcoff
.jump:
    mov es, [rr_ctx + RRC_SCENE]    ; ENGAGE: the first tick back makes the
    mov al, [nv_mcho]           ; choice the selection, as an EVENT, and
    mov [es:RRSL + RRSL_MCHO], al   ; gets a J (NAV's nv_tick, the link:
    mov byte [es:RRSL + RRSL_MJUMP], 1  ; 17.14, 17.21)
.back:
    mov al, RRMO_SYSTEM
    call nv_mreq
.x:
    ret
