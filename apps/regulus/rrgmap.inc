; =============================================================================
; os8088 - apps/regulus/rrgmap.inc - THE GALAXY MAP (Wave G5, REGULUS-SPEC
; 18.19): G in a run's SYSTEM (mode MAP with nv_gal 1), for PLANNING: it
; starts no jump (18.25 - a gate leads to its own system, and the ring is
; the way in: nv_gring). Every node and lane of the RUN block's galaxy, the
; fog's scans (18.12), where you are, the selection and its info lines -
; rrgal.py's node_info, gmap_top, gmap_foot, gmap_step and gmap_start, which
; this equals (t_regulus_galmap); a run's gate's dock text (nv_dgate) is
; rrgal.gate_dock_text.
;
; %included by rrscr.asm after the system map, whose primitives it uses
; (nv_pset, nv_tline, nv_lset, the fonts). DS = this module throughout; the
; RUN block is read through ES = STATE (rr_ctx's segment at the moment of
; use, REGULUS-SPEC 3). Drawn once whole - on page 0 alone, then copied to
; page 1 (nv_p1x, nv_scopy: N8's pattern) - then a step redraws only the
; selection (XOR) and the info lines.
; =============================================================================

GM_RUN      equ RRST_RUN
GM_NODES    equ RRST_RUN + RRRN_NODES
GM_NAMES    equ RRST_RUN + RRRN_NAMES
GM_FOOT     equ 5               ; the foot's line (21.11: 3 until GALVER 3)
GM_IAGATE   equ 3               ; a POI's action: IA_GATE (rrnav.IA_PROMPT)

nv_s_gal:   db 'GALAXY ', 0
nv_s_gjmp:  db '  JUMPS ', 0
nv_s_gdang: db '  DANGER ', 0
nv_s_galso: db '  ALSO ', 0
nv_s_gcom:  db ', ', 0
nv_s_ghere: db 'YOU ARE HERE', 0
nv_s_ghops: db ' HOPS TO REGULUS', 0
nv_s_gsel:  db '> ', 0
nv_s_g2sp:  db '  ', 0
nv_s_glane: db 'LANE ', 0
nv_s_gsecs: db ' S  ', 0
nv_s_gvis:  db 'VISITED  ', 0
nv_s_gaway: db ' LANES AWAY', 0
nv_s_greg:  db 'REGULUS', 0
nv_s_gunsc: db 'UNSCANNED', 0
nv_s_ggoal: db 'THE GOAL', 0
nv_s_gnosc: db 'NO SCAN: BEYOND YOUR SCANNERS', 0
nv_s_gflk:  db 'ARROWS LOOK  I INTEL  M SYSTEM  G BACK', 0  ; (21.15.6: the
nv_s_gfli:  db 'ARROWS LOOK  I SCAN   M SYSTEM  G BACK', 0  ; same length)
nv_s_ghrd:  db 'HEARD  ', 0         ; (21.15.6) the way's line: told of it
nv_s_gmake: db 'MAKES  ', 0         ; (21.15.6, 28.18.6) THE INTEL PAGE's words
nv_s_gneed: db 'NEEDS  ', 0
nv_s_gwant: db 'WANTS  ', 0
nv_s_gnoth: db 'NOTHING', 0
nv_s_gnomk: db 'NO MARKET', 0
nv_s_gnokn: db 'PRICES NOT KNOWN', 0
nv_s_gsits: db 'SITES  ', 0         ; (22.14) line 3: the KNOWN sites, in words
nv_s_gnone: db 'NONE KNOWN', 0
nv_s_gffor: db '  JUMP FUEL ', 0     ; (27.4) the top line: the tank in units
nv_s_gshort: db '  SHORT OF FUEL', 0 ; (21.14) the way's line, the tank short
nv_s_gfw:   db 'LAWLESS', 0, 'LAX', 0, 'POLICED', 0, 'STRICT', 0 ; (28.11.11) LAW's
            db 'OUT', 0, 'YES', 0, 'NO', 0  ; (21.14) a FACT's words
nv_g_star:  db -3,0, -2,0, -1,0, 0,0, 1,0, 2,0, 3,0, 0,-3, 0,-2, 0,-1, 0,1, 0,2, 0,3
            db -2,-2, 2,-2, -2,2, 2,2, -1,-1, 1,-1, -1,1, 1,1, 80h
nv_g_pls:   db -1,0, 0,0, 1,0, 0,-1, 0,1, 80h
nv_g_hrd:   db -1,-1, 1,-1, 0,0, -1,1, 1,1, 80h    ; (21.15.6) HEARD: an X
nv_g_ring:  db -4,0, 4,0, 0,-4, 0,4, -3,-3, 3,-3, -3,3, 3,3, -4,-2, 4,-2, -4,2, 4,2
            db -2,-4, 2,-4, -2,4, 2,4, 80h

; nv_grun - CF=0: this flight is a RUN's (RRSNF_RUN and the block's 'RN'):
; there is a galaxy. ES = STATE
nv_grun:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .no
    cmp word [es:GM_RUN + RRRN_MAGIC], 'RN'
    jne .no
    clc
    ret
.no:
    stc
    ret

; nv_ggate - CF=0: a run's flight and HERE is a gate (IA_GATE). ES = STATE
nv_ggate:
    call nv_grun
    jc .x
    mov bl, [es:NV + NVB_HERE]
    cmp bl, 0FFh
    je .no
    call nv_bx16
    cmp byte [es:SYP + bx + 12], GM_IAGATE
    je .x                       ; (CF=0 from the compare's equality)
.no:
    stc
.x:
    ret

; nv_grec - AL = a node -> BX = its record in STATE (8 bytes). Keeps AX
nv_grec:
    mov bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, GM_NODES
    ret

; nv_gxy - AL = a node, ES = STATE -> AX, BX = its pixel. Keeps ES
nv_gxy:
    call nv_grec
    mov cl, [nv_gk]
    mov al, [es:bx + 1]
    xor ah, ah
    shl ax, cl
    add ax, [nv_goy]
    push ax
    mov al, [es:bx]
    xor ah, ah
    shl ax, cl
    add ax, [nv_gox]
    pop bx
    ret

; nv_gname - AL = a node, ES = STATE: nv_nbuf = its name, NUL-ended. Keeps
; AX DI ES
nv_gname:
    push ax
    push di
    xor ah, ah
    mov si, ax
    shl si, 1
    shl si, 1
    shl si, 1
    add si, GM_NAMES
    mov di, nv_nbuf
    mov cx, 8
.l:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop .l
    mov byte [di], 0
    pop di
    pop ax
    ret

; nv_gvis - AL = a node, ES = STATE -> NZ: visited (run_visited). Keeps all
nv_gvis:
    push ax
    push bx
    push cx
    mov cl, al
    and cl, 7
    mov bl, al
    shr bl, 1
    shr bl, 1
    shr bl, 1
    xor bh, bh
    mov al, 1
    shl al, cl
    test [es:GM_RUN + RRRN_VISITED + bx], al
    pop cx
    pop bx
    pop ax
    ret

; nv_gscan - AL = a node, ES = STATE -> CF=1: SCANNED (18.12, 21.11:
; visited, or nv_greach lanes or fewer from here: nv_gdat). Keeps all
nv_gscan:
    call nv_gvis
    jnz .y
    push ax
    push bx
    mov bl, al
    xor bh, bh
    mov al, [nv_greach]
    cmp al, [nv_gdat + bx]      ; (reach >= its lanes: scanned; CF=1 when
    cmc                         ; reach < lanes - so inverted)
    pop bx
    pop ax
    ret
.y:
    stc
    ret

; nv_gheard - AL = a node, ES = STATE -> CF=1: HEARD (21.15.1: its intel
; byte's IN_STATS, stamped - IN_PEND clear). Keeps all
nv_gheard:
    push ax
    push bx
    mov bl, al
    xor bh, bh
    mov al, [es:GM_RUN + RRRN_INTEL + bx]
    and al, RRIN_STATS | RRIN_PEND
    cmp al, RRIN_STATS
    pop bx
    pop ax
    je .y
    clc
    ret
.y:
    stc
    ret

; nv_gprk - AL = a node, ES = STATE -> CF=1: its PRICES are the run's
; (21.15.1: HERE, VISITED, or IN_PRICES). Keeps all
nv_gprk:
    cmp al, [nv_gat]
    je .y
    call nv_gvis
    jnz .y
    push bx
    mov bl, al
    xor bh, bh
    test byte [es:GM_RUN + RRRN_INTEL + bx], RRIN_PRICES
    pop bx
    jnz .y
    clc
    ret
.y:
    stc
    ret

; nv_ghops - AL = a node, DI -> 32 bytes of ours, ES = STATE: the hops from
; it to every node, breadth first (rrgal.hops; 0FFh unreached). Keeps DI ES
nv_ghops:
    push di
    mov cx, 32
.f:
    mov byte [di], 0FFh
    inc di
    loop .f
    pop di
    mov bl, al
    xor bh, bh
    mov byte [di + bx], 0
    mov [nv_gq], al
    mov word [nv_gqh], 0100h    ; head 0, tail 1
.q:
    mov bl, [nv_gqh]
    cmp bl, [nv_gqh + 1]
    jae .x
    inc byte [nv_gqh]
    xor bh, bh
    mov al, [nv_gq + bx]
    mov bl, al
    mov ah, [di + bx]
    inc ah                      ; AH = its hops + 1
    call nv_grec
    mov cx, 4
.n:
    mov al, [es:bx + 4]
    inc bx
    cmp al, 0FFh
    je .nn
    push bx
    mov bl, al
    xor bh, bh
    cmp byte [di + bx], 0FFh
    jne .nb
    mov [di + bx], ah
    mov bl, [nv_gqh + 1]
    mov [nv_gq + bx], al
    inc byte [nv_gqh + 1]
.nb:
    pop bx
.nn:
    loop .n
    jmp short .q
.x:
    ret

; nv_gmatch - DS:SI -> a gate's name ('>' and the far node's, NUL-ended),
; ES = STATE -> AL = the neighbour of nv_gat it leads to, 0FFh none
; (rrgal.gate_node)
nv_gmatch:
    cmp byte [si], '>'
    jne .none
    inc si
    mov al, [nv_gat]
    call nv_grec
    mov cx, 4
.n:
    push cx
    mov al, [es:bx + 4]
    cmp al, 0FFh
    je .no
    push bx
    push si
    xor ah, ah
    mov di, ax
    shl di, 1
    shl di, 1
    shl di, 1
    add di, GM_NAMES
    mov cx, 8
.c:
    mov ah, [es:di]
    cmp ah, [si]
    jne .ne
    or ah, ah
    jz .eq
    inc si
    inc di
    loop .c
.eq:
    pop si
    pop bx
    pop cx
    ret
.ne:
    pop si
    pop bx
.no:
    pop cx
    inc bx
    loop .n
.none:
    mov al, 0FFh
    ret

; nv_glen - AL, AH = two nodes, ES = STATE -> AX = the map length between
; them, isqrt of the squared distance (rrgal.lane_len). Clobbers BX CX DX
; SI DI
nv_glen:
    call nv_gd2
    jmp nv_isqrt
; nv_gd2 - ...DX:AX = the squared distance
nv_gd2:
    push ax
    call nv_grec
    mov si, bx
    pop ax
    mov al, ah
    call nv_grec
    mov al, [es:si]
    xor ah, ah
    mov cl, [es:bx]
    xor ch, ch
    sub ax, cx
    imul ax
    push dx
    push ax
    mov al, [es:si + 1]
    xor ah, ah
    mov cl, [es:bx + 1]
    sub ax, cx
    imul ax
    pop cx
    add ax, cx
    pop cx
    adc dx, cx
    ret

; nv_gfuel - (REGULUS-SPEC 27.4) at the map's opening: nv_gcst, each node's
; four lane slots' JUMP FUEL (27.3.1: RRRN_LCOST, the draw NAV's g_lcost
; made - rrgal.lane_costs; 0 no lane), then nv_gkey, the FUEL-CHEAPEST keys from here (rrgal.fuel_keys:
; cost x 32 + lanes, relaxed to a fixed point). Clobbers all but DS BP
nv_gfuel:
    mov es, [rr_ctx + RRC_STATE]
    xor di, di                  ; DI = node x 4 + slot
.c:
    mov ax, di
    shr al, 1
    shr al, 1
    cmp al, [nv_gn]
    jae .k
    call nv_grec                ; BX -> its record (keeps AX)
    mov si, di
    and si, 3
    mov ah, [es:bx + 4 + si]
    mov byte [nv_gcst + di], 0
    cmp ah, 0FFh
    je .cn
    mov bl, al                  ; (27.3.1) RRRN_LCOST's slot: NAV's draw
    xor bh, bh
    mov al, [es:GM_RUN + RRRN_LCOST + bx]
    mov cx, si
    shl cl, 1
    shr al, cl
    and al, 3
    mov [nv_gcst + di], al
.cn:
    inc di
    jmp short .c
.k:
    push ds
    pop es
    mov di, nv_gkey             ; the keys: FFFFh, here's 0
    mov cx, 32
    mov ax, 0FFFFh
    rep stosw
    mov bl, [nv_gat]
    xor bh, bh
    shl bx, 1
    mov word [nv_gkey + bx], 0
.r:
    mov byte [nv_gb], 0         ; a pass: nothing moved yet
    xor di, di
.rs:
    mov ax, di
    shr al, 1
    shr al, 1
    cmp al, [nv_gn]
    jae .rp
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov dx, [nv_gkey + bx]      ; key(i) + c x 32 + 1 against key(j)
    cmp dx, 0FFFFh
    je .rn
    mov cl, [nv_gcst + di]
    or cl, cl
    jz .rn
    push ax
    mov al, 32
    mul cl
    inc ax
    add dx, ax
    pop ax
    mov es, [rr_ctx + RRC_STATE]
    call nv_grec
    mov si, di
    and si, 3
    mov bl, [es:bx + 4 + si]
    xor bh, bh
    shl bx, 1
    cmp dx, [nv_gkey + bx]
    jae .rn
    mov [nv_gkey + bx], dx
    mov byte [nv_gb], 1
.rn:
    inc di
    jmp short .rs
.rp:
    cmp byte [nv_gb], 0
    jne .r
    ret

; nv_gdigs - THE LANES' DIGITS (REGULUS-SPEC 27.4; rrgal.lane_labels): each
; lane's JUMP FUEL (nv_gcst) by it, once when the map opens, in the guest's
; order (each node's slots to a higher node) - at the first of 1/2, 3/8 and
; 5/8 of the way from its lower node whose cell, snapped to the text grid
; (x to the cell column: 4 pixels the small font's, a byte Hercules'; y the
; glyph's centre on the point) and grown by a pixel, meets no node's box
; (the selection square, x2 and a pixel right on Hercules) and no digit
; placed before it; none free, no digit. OPAQUE (the line's mask: its paper
; cuts the lane), between the lanes and the names: a lane from here in
; NVC_VAL (NVC_HOT when it costs more than a run's tank), the rest NVC_LAB.
; nv_gdn the digits placed, nv_gdc their cells (dw x, dw y)
nv_gdigs:
    mov byte [nv_gdn], 0
    xor di, di                  ; DI = node x 4 + slot
.l:
    mov ax, di
    shr al, 1
    shr al, 1
    cmp al, [nv_gn]
    jb .l1
    ret
.l1:
    call nv_poll
    mov cl, [nv_gcst + di]
    or cl, cl
    jz .ln
    mov [nv_gi], al
    mov es, [rr_ctx + RRC_STATE]
    call nv_grec
    mov si, di
    and si, 3
    mov al, [es:bx + 4 + si]
    cmp al, [nv_gi]
    jbe .ln
    mov [nv_gj], al
    mov [nv_gb], cl
    push di
    call nv_gxy                 ; B = the higher node's pixel
    mov [nv_gx1], ax
    mov [nv_gy1], bx
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
    call nv_gxy                 ; A = the lower's
    mov [nv_gx0], ax
    mov [nv_gy0], bx
    mov si, nv_gfr              ; the candidates: x/8 of the way
.c:
    lodsb
    or al, al
    jz .cx                      ; (none free: no digit)
    push si
    cbw
    mov cx, ax
    mov ax, [nv_gx1]            ; px = ax + floor((bx - ax) n / 8)
    sub ax, [nv_gx0]
    imul cx
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add ax, [nv_gx0]
    mov [nv_gdx], ax
    mov ax, [nv_gy1]
    sub ax, [nv_gy0]
    imul cx
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add ax, [nv_gy0]
    mov dx, 0FFFCh              ; the cell: 4 x 6 the small font, 8 x 8
    mov cx, 3                   ; Hercules'
    cmp byte [nv_gk], 0
    je .g
    mov dl, 0F8h
    inc cx
.g:
    and [nv_gdx], dx
    sub ax, cx
    mov [nv_gdy], ax
    call nv_gdfree
    pop si
    jc .c
    call nv_gdput
.cx:
    pop di
.ln:
    inc di
    jmp .l
nv_gfr:     db 4, 3, 5, 0       ; (rrgal.GL_FRAC: 1/2, 3/8, 5/8 - eighths)

; nv_gdfree - the cell at (nv_gdx, nv_gdy) -> CF=1 taken: grown by a pixel
; it meets a node's box or a digit placed (rrgal.lane_labels). Clobbers AX
; BX CX DX SI
nv_gdfree:
    mov cx, 3                   ; CX, DX = the cell's last pixel's offsets
    mov dx, 5
    cmp byte [nv_gk], 0
    je .w
    mov cl, 7
    mov dl, 7
.w:
    mov [nv_gsx], cx
    mov [nv_gsy], dx
    mov byte [nv_gerr], 0       ; THE NODES' BOXES
.n:
    mov al, [nv_gerr]
    cmp al, [nv_gn]
    jae .d
    mov es, [rr_ctx + RRC_STATE]
    call nv_gxy                 ; the node: its box +-4 (x2 and +1 right:
    mov cl, [nv_gk]             ; Hercules)
    mov dx, 4
    shl dx, cl
    mov si, ax                  ; x - b .. x + b + k
    sub si, dx
    add ax, dx
    add al, [nv_gk]
    adc ah, 0
    mov cx, bx                  ; y - b .. y + b
    sub cx, dx
    add bx, dx
    call .hit
    jnc .taken
    inc byte [nv_gerr]
    jmp short .n
.d:
    mov cl, [nv_gdn]            ; THE DIGITS PLACED
    xor ch, ch
    jcxz .free
    mov di, nv_gdc
.p:
    mov si, [di]                ; x0 .. x0 + w - 1
    mov ax, si
    add ax, [nv_gsx]
    push cx
    mov cx, [di + 2]            ; y0 .. y0 + h - 1
    mov bx, cx
    add bx, [nv_gsy]
    call .hit
    pop cx
    jnc .taken
    add di, 4
    loop .p
.free:
    clc
    ret
.taken:
    stc
    ret
; .hit - a rectangle SI..AX by CX..BX: CF=0 when the grown cell meets it
.hit:
    mov dx, [nv_gdx]            ; the cell grown: x0 - 1 .. x0 + w
    dec dx
    cmp ax, dx
    jl .miss
    add dx, [nv_gsx]
    inc dx
    inc dx
    cmp dx, si
    jl .miss
    mov dx, [nv_gdy]            ; ...y0 - 1 .. y0 + h
    dec dx
    cmp bx, dx
    jl .miss
    add dx, [nv_gsy]
    inc dx
    inc dx
    cmp dx, cx
    jl .miss
    clc
    ret
.miss:
    stc
    ret

; nv_gdput - the digit nv_gb in the cell (nv_gdx, nv_gdy): kept in nv_gdc,
; then drawn - a byte's mask, its glyph in the cell's half (the small font)
; or whole (8 x 8), opaque, at the cell's byte column and row (less the
; 8 x 8 line's row above its glyphs)
nv_gdput:
    mov bl, [nv_gdn]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [nv_gdx]
    mov [nv_gdc + bx], ax
    mov ax, [nv_gdy]
    mov [nv_gdc + bx + 2], ax
    inc byte [nv_gdn]
    mov cx, 1
    call nv_lset
    mov dl, NVC_LAB             ; THE INK: a lane from here bright, the hot
    mov al, [nv_gat]            ; warning past a run's tank; dim the rest
    cmp al, [nv_gi]
    je .h
    cmp al, [nv_gj]
    jne .i
.h:
    mov dl, NVC_VAL
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:NV + NVB_FLAGS], NVF_FUEL
    jz .i
    mov al, [es:NV + NVB_JFUEL]
    cmp al, [nv_gb]
    jae .i
    mov dl, NVC_HOT
.i:
    mov [nv_link2], dl
    mov ax, [nv_gdx]
    mov cl, 3
    shr ax, cl
    push ax
    mov cx, [nv_gdx]            ; (the small font: the cell's half, 0 or 1)
    shr cx, 1
    shr cx, 1
    and cx, 1
    cmp byte [nv_gk], 0
    je .f
    xor cx, cx
.f:
    mov al, [nv_gb]
    add al, '0'
    push ds
    pop es
    call nv_gput
    pop ax
    mov bx, [nv_gdy]
    sub bx, [nv_lr0]
    jmp nv_tline

; nv_gwayc - (27.4, rrgal.route_fuel) the selection not here: AL = the JUMP
; FUEL of the FIRST lane of the fuel-cheapest way from here to it - back
; from it, each node's predecessor the lowest-indexed neighbour u with
; key(u) + cost x 32 + 1 = its key (rrgal.fuel_path). Clobbers all but DS BP
nv_gwayc:
    mov al, [nv_gsel]
.v:
    mov [nv_gi], al
    mov byte [nv_gj], 0FFh
    mov ah, 4
    mul ah
    mov di, ax                  ; DI = v x 4
    mov al, [nv_gi]
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov dx, [nv_gkey + bx]      ; key(v)
    mov es, [rr_ctx + RRC_STATE]
    call nv_grec
    mov si, bx                  ; SI -> v's record, BX its slot
    xor bx, bx
.u:
    mov cl, [nv_gcst + di + bx]
    or cl, cl
    jz .un
    mov al, [es:si + 4 + bx]    ; u, a lower index than the best yet
    cmp al, [nv_gj]
    jae .un
    push bx
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov al, 32
    mul cl
    inc ax
    add ax, [nv_gkey + bx]
    pop bx
    cmp ax, dx
    jne .un
    mov al, [es:si + 4 + bx]
    mov [nv_gj], al
    mov [nv_gb], cl
.un:
    inc bx
    cmp bx, 4
    jb .u
    mov al, [nv_gj]
    cmp al, [nv_gat]
    jne .v
    mov al, [nv_gb]
    ret

; nv_gsecs - AX = a lane's length -> AX = its transit, s (rrgal.lane_secs:
; 6 + (L - 16) 3 / 48, 6 to 9 - 18.25; 3 to 8 until then)
nv_gsecs:
    cmp ax, 16
    jb .s6
    sub ax, 16
    mov cx, 3
    mul cx
    mov cx, 48
    div cx
    add ax, 6
    cmp ax, 9
    jbe .x
    mov ax, 9
.x:
    ret
.s6:
    mov ax, 6
    ret

; --- building a line in nv_gtb: DI the cursor, DS = ES = ours --------------
nv_gcats:                       ; SI -> a NUL-ended string of ours: appended
    push ds
    pop es
    jmp nv_scat
nv_gcatn:                       ; AL = a node: its name appended, a value
    mov es, [rr_ctx + RRC_STATE]
    call nv_gname
    mov si, nv_nbuf
nv_gcatv:                       ; SI -> ours: appended as a VALUE (bit 7 on
    push di                     ; every character: nv_gtext)
    call nv_gcats
    pop si
.l:
    cmp si, di
    jae .x
    or byte [si], 80h
    inc si
    jmp short .l
.x:
    ret
nv_gcatd:                       ; AX: in decimal, appended (and the NUL)
    call nv_sdec
    mov byte [di], 0
    ret
nv_gnby:                        ; AL = a node, AH = a byte of its record ->
    push bx                     ; AL = that byte. Keeps BX
    mov es, [rr_ctx + RRC_STATE]
    push ax
    call nv_grec
    pop ax
    mov al, ah
    xor ah, ah
    add bx, ax
    mov al, [es:bx]
    pop bx
    ret

; nv_gtext - nv_gtb, the layout's font, one opaque line at byte 1 (the
; margin, 21.11.2) of row BX. AL NVC_HOT: the whole line the warning's;
; NVC_SINK: the selection's HEAD (21.11.2) - on a 1bpp card (or built
; RR_GHEADINV) an INVERSE bar as wide as its text and a cell, its rows the
; pitch's less one; else its first value, the NAME (cells before nv_gnme),
; in the selection's colour NVC_HOT; else (21.11.1) its LABELS NVC_LAB and
; its VALUES NVC_VAL - a value a word holding a digit, or one appended with
; bit 7 set (nv_gcatv: a name, a faction) - put as runs of whole bytes,
; each in its colour, so still one pass. With nv_gcp (an info line's CACHE,
; 21.11.2: its NV_GCC cells as last drawn and its ink) only the bytes holding a
; cell that CHANGED are built and put - none when none did
nv_gtext:
    mov [nv_gink], al
    mov [nv_gry], bx
    push ds
    pop es
    mov si, nv_gtb              ; THE WORDS: bit 7 on every character of a
.w:                             ; value, off on a label's
    lodsb
    cmp al, ' '
    je .w
    jb .wd                      ; (the NUL)
    lea di, [si - 1]
    xor ah, ah
.wc:
    cmp al, '0'
    jb .wn
    cmp al, '9' + 1
    jb .wv
    test al, 80h
    jz .wn
.wv:
    mov ah, 80h
.wn:
    lodsb
    cmp al, ' '
    ja .wc
    dec si
.wm:
    and byte [di], 7Fh
    or [di], ah
    inc di
    cmp di, si
    jb .wm
    jmp short .w
.wd:
    dec si
    sub si, nv_gtb
    mov word [nv_gbar], 7FFFh  ; THE HEAD's bar: its text and a pad cell
    cmp byte [nv_gink], NVC_SINK
    jne .nb0
%ifndef RR_GHEADINV
    cmp byte [nv_fmt], RRF_1BPP
    jne .nb0
%endif
    mov byte [nv_gtb + si], 0A0h    ; (a space, marked: the cache sees the
    inc si                          ; bar end move)
    mov byte [nv_gtb + si], 0
    mov [nv_gbar], si
.nb0:
    mov [nv_gtl], si
    xor dx, dx                  ; THE CHANGE: cells [DX, CX)
    mov cx, NV_GCC
    mov di, [nv_gcp]
    or di, di
    jz .rg
    mov al, [nv_gink]
    mov ah, [di + NV_GCC]
    mov [di + NV_GCC], al
    cmp ah, ' '                 ; (' ': drawn on a cleared page)
    je .c0
    cmp al, ah
    jne .cf                     ; another ink: the whole line
.c0:
    mov dx, 0FFFFh              ; DX the first changed, CX past the last;
    xor cx, cx                  ; the cache updated as compared
.cf:
    xor bx, bx
.cl:
    mov al, ' '
    cmp bx, [nv_gtl]
    jae .c1
    mov al, [nv_gtb + bx]
.c1:
    cmp al, [di + bx]
    je .c2
    mov [di + bx], al
    cmp dx, 0FFFFh
    jne .c3
    mov dx, bx
.c3:
    cmp cx, NV_GCC
    je .c2
    lea cx, [bx + 1]
.c2:
    inc bx
    cmp bx, NV_GCC
    jb .cl
    cmp dx, 0FFFFh
    jne .rg
    ret                         ; nothing changed: nothing drawn
.rg:
    mov si, [nv_ly]             ; ...in BYTES: [nv_gb0, nv_gb1)
    cmp byte [si + LY_FNT], 0
    je .rb8
    shr dx, 1
    inc cx
    shr cx, 1
    mov ax, [nv_gbar]
    cmp ax, 7FFFh
    je .rb8
    inc ax
    shr ax, 1
    mov [nv_gbar], ax
.rb8:
    mov ax, [nv_gw]
    dec ax                      ; (the margin's byte)
    cmp cx, ax
    jbe .rb9
    mov cx, ax
.rb9:
    mov [nv_gb1], cx
    sub cx, dx
    jbe .x
    cmp word [nv_gbar], 7FFFh  ; (a bar from byte 0 starts in the margin's
    je .rb7                     ; byte: no glyph against its edge)
    or dx, dx
    jnz .rb7
    dec dx
    inc cx
.rb7:
    mov [nv_gb0], dx            ; (-1: the bar's margin byte)
    call nv_lset                ; the mask: CX bytes, cleared
    mov al, [nv_gink]
    cmp al, NVC_HOT
    jne .k1
    mov [nv_link1], al
    mov [nv_link2], al
.k1:
    cmp word [nv_gbar], 7FFFh
    je .k2
    mov byte [nv_link1], NVC_SINK
    mov byte [nv_link2], NVC_SINK
    mov byte [nv_lpap], NVC_SPAP
    mov word [nv_lr0], 1        ; (a blank row above the glyphs, in the bar)
    mov al, [nv_gpt]
    xor ah, ah
    dec ax
    mov [nv_lpt], ax            ; (and a black one under it)
.k2:
    xor dx, dx                  ; THE GLYPHS: the cells of those bytes
    mov ax, [nv_gb0]
    or ax, ax
    jns .g7
    inc ax                      ; (past the margin's byte)
    inc dx
.g7:
    mov cx, [nv_gb1]
    cmp byte [nv_lfont], 0
    je .g8
    shl ax, 1
    shl cx, 1
    shl dx, 1
.g8:
    cmp cx, [nv_gtl]
    jbe .g9
    mov cx, [nv_gtl]
.g9:
    sub cx, ax
    jbe .g0
    mov si, nv_gtb
    add si, ax
    push ds
    pop es
    call nv_gstr                ; (nv_gput drops bit 7)
.g0:
    mov ax, [nv_gb0]            ; THE RUNS (nv_tline's put, a run at a time)
    inc ax
    mov [nv_px], ax
    mov ax, [nv_gry]
    mov [nv_py], ax
    mov ax, [nv_lpt]
    mov [nv_ph], ax
    mov ax, [nv_lw]
    mov [nv_psst], ax
    mov word [nv_psrc], nv_lmask
    mov bx, [nv_gb0]            ; BX the byte, DI the run's first, DL its
    mov di, bx                  ; class (0 a label, 80h a value, 81h the
    mov dl, 1                   ; head's name, 2 past the bar, 1 none yet)
.rb:
    cmp bx, [nv_gb1]
    jge .fl
    call .bk
    cmp al, 1
    je .nb                      ; (a blank byte joins either)
    cmp dl, 1
    je .tk
    cmp al, dl
    je .nb
    push ax
    call .fl
    pop ax
.tk:
    mov dl, al
.nb:
    inc bx
    jmp short .rb
.fl:                            ; the run [DI, BX) put in its class's ink
    mov cx, bx
    sub cx, di
    jz .x
    mov [nv_pw], cx
    mov al, [nv_lpap]
    cmp dl, 2
    jne .f0
    mov al, NVC_BG
.f0:
    mov [nv_ppap], al
    mov al, [nv_link1]
    or dl, dl
    jns .f1
    mov al, [nv_link2]
    cmp dl, 81h
    jne .f1
    mov al, NVC_HOT
.f1:
    mov [nv_pink], al
    push bx
    push dx
    push cx
    call nv_put
    pop cx
    pop dx
    pop bx
    add [nv_px], cx
    add [nv_psrc], cx
    mov di, bx
.x:
    ret
.bk:                            ; BX a byte -> AL its class: past the bar 2,
    mov al, 2                   ; in it 0; else its cell's, or in the small
    cmp bx, [nv_gbar]           ; font its two cells' (a blank cell none)
    jge .x
    xor al, al
    cmp word [nv_gbar], 7FFFh
    jne .x
    mov si, bx
    cmp byte [nv_lfont], 0
    je .ck
    shl si, 1
    call .ck
    cmp al, 1
    jne .x
    inc si
.ck:
    mov al, 1
    cmp si, [nv_gtl]
    jae .x
    mov al, [nv_gtb + si]
    cmp al, ' '
    mov al, 1
    je .x
    mov al, [nv_gtb + si]
    and al, 80h
    jz .x
    cmp si, [nv_gnme]           ; (the head's NAME)
    jae .x
    inc ax
    ret

; nv_gdots - SI -> pixel offsets (db dx, dy; 80h ends), each doubled on
; Hercules (nv_gk), round AX, BX: nv_pset each - and on Hercules its right
; neighbour too (21.11.2): the map's x2 left every symbol a scatter of single
; dots, and the card's pixels are tall
nv_gdots:
    mov [nv_qx], ax
    mov [nv_qy], bx
.l:
    lodsb
    cmp al, 80h
    je .x
    cbw
    mov cl, [nv_gk]
    shl ax, cl
    add ax, [nv_qx]
    push ax
    lodsb
    cbw
    mov cl, [nv_gk]
    shl ax, cl
    add ax, [nv_qy]
    mov bx, ax
    pop ax
    push si
    push ax
    push bx
    call nv_pset
    pop bx
    pop ax
    cmp byte [nv_gk], 0
    je .n
    inc ax
    call nv_pset
.n:
    pop si
    jmp short .l
.x:
    ret

; nv_gseg - a line from (nv_gx0, nv_gy0) to (nv_gx1, nv_gy1), Bresenham's,
; a pixel where the step's count AND nv_gmask is 0 (0 solid, 1 one in two,
; 3 one in four)
nv_gseg:
    mov ax, [nv_gx1]
    sub ax, [nv_gx0]
    mov word [nv_gsx], 1
    jns .a
    neg ax
    neg word [nv_gsx]
.a:
    mov [nv_gdx], ax
    mov ax, [nv_gy1]
    sub ax, [nv_gy0]
    mov word [nv_gsy], 1
    jns .b
    neg ax
    neg word [nv_gsy]
.b:
    mov [nv_gdy], ax
    xor cx, cx                  ; the step
    mov ax, [nv_gdx]
    cmp ax, [nv_gdy]
    jae .xm
    mov ax, [nv_gdy]            ; Y MAJOR
    shr ax, 1
    mov [nv_gerr], ax
.ly:
    call .dot
    cmp cx, [nv_gdy]
    jae .x
    inc cx
    mov ax, [nv_gsy]
    add [nv_gy0], ax
    mov ax, [nv_gdx]
    sub [nv_gerr], ax
    jns .ly
    mov ax, [nv_gsx]
    add [nv_gx0], ax
    mov ax, [nv_gdy]
    add [nv_gerr], ax
    jmp short .ly
.xm:
    shr ax, 1                   ; X MAJOR
    mov [nv_gerr], ax
.lx:
    call .dot
    cmp cx, [nv_gdx]
    jae .x
    inc cx
    mov ax, [nv_gsx]
    add [nv_gx0], ax
    mov ax, [nv_gdy]
    sub [nv_gerr], ax
    jns .lx
    mov ax, [nv_gsy]
    add [nv_gy0], ax
    mov ax, [nv_gdx]
    add [nv_gerr], ax
    jmp short .lx
.x:
    ret
.dot:
    test cl, [nv_gmask]
    jnz .dx
    push cx
    mov ax, [nv_gx0]
    mov bx, [nv_gy0]
    call nv_pset
    pop cx
.dx:
    ret

; nv_glanes - every lane, once (a < b): the current system's solid and
; bright, one whose both ends were visited dotted bright, the rest dotted dim
nv_glanes:
    mov byte [nv_gi], 0
.a:
    mov al, [nv_gi]
    cmp al, [nv_gn]
    jae .x
    mov byte [nv_gj], 0
.b:
    call nv_poll
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
    call nv_grec
    mov al, [nv_gj]
    xor ah, ah
    add bx, ax
    mov al, [es:bx + 4]         ; the far end
    cmp al, 0FFh
    je .nx
    cmp al, [nv_gi]
    jbe .nx
    mov [nv_gb], al
    xor ah, ah                  ; THE STYLE
    mov dl, NVC_VAL
    mov cl, [nv_gat]
    cmp al, cl
    je .st
    cmp [nv_gi], cl
    je .st
    mov dl, NVC_LAB
    mov ah, 3
    call nv_gvis
    jz .st
    mov al, [nv_gi]
    call nv_gvis
    jz .st
    mov dl, NVC_VAL
    mov ah, 1
.st:
    mov [nv_gmask], ah
    mov al, dl
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gb]
    call nv_gxy
    mov [nv_gx1], ax
    mov [nv_gy1], bx
    mov al, [nv_gi]
    call nv_gxy
    mov [nv_gx0], ax
    mov [nv_gy0], bx
    call nv_gseg
.nx:
    inc byte [nv_gj]
    cmp byte [nv_gj], 4
    jb .b
    inc byte [nv_gi]
    jmp .a
.x:
    jmp nv_gcoff

; nv_glabs - the names: every scanned node's and REGULUS's, opaque, a byte
; column right of the node
nv_glabs:
    mov byte [nv_gi], 0
.l:
    mov al, [nv_gi]
    cmp al, [nv_gn]
    jae .x
    mov es, [rr_ctx + RRC_STATE]
    cmp al, [nv_greg]
    je .y
    call nv_gscan
    jnc .n
.y:
    call nv_gname
    mov si, nv_nbuf             ; its cells -> the line's bytes
    xor cx, cx
.c:
    cmp byte [si], 0
    je .c1
    inc si
    inc cx
    jmp short .c
.c1:
    cmp byte [nv_gk], 0
    jne .w
    inc cx                      ; (the small font: two cells a byte)
    shr cx, 1
.w:
    call nv_lset
    push ds
    pop es
    mov si, nv_nbuf
    mov cx, 8
    xor dx, dx
    call nv_gstr
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
    call nv_gxy
    add ax, 4
    shr ax, 1
    shr ax, 1
    shr ax, 1
    inc ax
    sub bx, [nv_glo]
    call nv_tline
.n:
    inc byte [nv_gi]
    jmp short .l
.x:
    ret

; nv_gnodes - every node's symbol, over the lanes and the names
nv_gnodes:
    mov byte [nv_gi], 0
.l:
    mov al, [nv_gi]
    cmp al, [nv_gn]
    jae .x
    call nv_poll
    mov es, [rr_ctx + RRC_STATE]
    mov si, nv_g_star
    mov dl, NVC_HOT
    cmp al, [nv_greg]
    je .d
    mov si, nv_g_pln            ; visited: filled
    mov dl, NVC_VAL
    call nv_gvis
    jnz .d
    mov si, nv_g_hrd            ; (21.15.6) heard: an X
    call nv_gheard
    jc .d
    mov si, nv_g_loc            ; scanned: hollow
    call nv_gscan
    jc .d
    mov si, nv_g_pls            ; unscanned: a plus, dim
    mov dl, NVC_LAB
.d:
    push si
    mov al, dl
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
    call nv_gxy
    pop si
    call nv_gdots
    mov al, NVC_VAL
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
    cmp al, [nv_ghome]
    jne .h
    call nv_gxy
    mov si, nv_g_ring           ; home ringed
    call nv_gdots
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
.h:
    mov ah, al                  ; (24.13) A LOG TARGET: the site's diamond,
    mov al, 0FFh                ; twice its size, round it
    call nv_ltgt
    mov al, ah
    jnc .h2
    push ax
    mov al, NVC_HOT
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
    call nv_gxy
    inc byte [nv_gk]
    mov si, nv_g_site
    call nv_gdots
    dec byte [nv_gk]
    mov al, NVC_VAL
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    pop ax
.h2:
    cmp al, [nv_gat]
    jne .n
    call nv_gxy
    mov si, nv_g_you            ; where you are: a cross
    call nv_gdots
.n:
    inc byte [nv_gi]
    jmp .l
.x:
    jmp nv_gcoff

; nv_gsover - the selection's square, XOR (the same call takes it away)
nv_gsover:
    mov byte [nv_pxor], 1
    mov al, NVC_HOT
    call nv_mcol
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gsel]
    call nv_gxy
    mov si, nv_g_sel
    call nv_gdots
    mov byte [nv_pxor], 0
    jmp nv_gcoff

; nv_gtop - the top line: GALAXY <seed>  <here>  JUMPS <lanes crossed>
nv_gtop:
    push ds
    pop es
    mov di, nv_gtb
    mov si, nv_s_gal
    call nv_scat
    mov es, [rr_ctx + RRC_STATE]
    mov dx, [es:GM_RUN + RRRN_GSEED]
    mov cx, 4
.h:
    push cx
    mov cl, 4
    rol dx, cl
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe .d
    add al, 7
.d:
    or al, 80h                  ; (a value even when all letters: ABCD)
    mov [di], al
    inc di
    pop cx
    loop .h
    mov si, nv_s_g2sp
    call nv_gcats
    mov al, [nv_gat]
    call nv_gcatn
    mov si, nv_s_gjmp
    call nv_gcats
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:GM_RUN + RRRN_JUMPS]
    call nv_gcatd
    mov es, [rr_ctx + RRC_STATE]    ; (27.4) A RUN'S TANK, in units: JUMP
    test byte [es:NV + NVB_FLAGS], NVF_FUEL ; FUEL n (rrgal.gmap_top)
    jz .t
    mov al, [es:NV + NVB_JFUEL]
    xor ah, ah
    push ax
    mov si, nv_s_gffor
    call nv_gcats
    pop ax
    call nv_gcatd
.t:
    mov al, NVC_VAL
    mov bx, 2
    jmp nv_gtext

; nv_gline - AL = an info line (0..3): its row -> BX
nv_gline:
    mov bx, [nv_gy]
    mov ah, [nv_gpt]
    mul ah
    add bx, ax
    ret

; nv_ginfo - THE SCAN (REGULUS-SPEC 18.19, 21.11): the selection's five
; info lines (rrgal.node_info) - the head, three stat lines, the way there.
; Only these five lines are drawn (five nv_gtext; the map stands)
nv_ginfo:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gsel]
    mov di, nv_gdist
    call nv_ghops               ; (nv_gdist: from the selection)
    mov bl, [nv_greg]           ; (its hops to REGULUS)
    xor bh, bh
    mov al, [nv_gdist + bx]
    xor ah, ah
    mov [nv_gtoreg], ax
    mov bl, [nv_gsel]
    mov al, [nv_gdat + bx]
    mov [nv_gaway], ax
    call nv_gl0
    mov al, [nv_gsel]
    cmp al, [nv_gat]
    je .sc
    mov es, [rr_ctx + RRC_STATE]
    call nv_gscan
    jc .sc0
    call nv_gheard              ; (21.15.6) HEARD: the scanned path, facts
.sc0:
    push ds
    pop es
    jc .sc
    mov si, nv_s_gsel           ; UNSCANNED: > UNSCANNED|REGULUS  n LANES AWAY
    call nv_scat
    mov si, nv_s_gunsc
    mov bx, nv_s_gnosc
    mov al, [nv_gsel]
    cmp al, [nv_greg]
    jne .u
    mov si, nv_s_greg
    mov bx, nv_s_ggoal
.u:
    push bx
    call nv_scat
    mov si, nv_s_g2sp
    call nv_scat
    mov ax, [nv_gaway]
    call nv_gcatd
    mov si, nv_s_gaway
    call nv_gcats
    mov ax, NVC_SINK << 8       ; (the head, 21.11.2)
    call nv_gln                 ; line 0
    pop si
    cmp byte [nv_gpage], 0      ; (21.15.6) the INTEL page: its three lines,
    je .us                      ; then the way's line as this page has it
    call .ipl
    jmp .hp
.us:
    call nv_gcats
    mov ax, (NVC_VAL << 8) | 1
    call nv_gln
    mov ax, (NVC_VAL << 8) | 2
    call nv_gln                 ; (lines 2 and 3 blank)
    mov ax, (NVC_VAL << 8) | 3
    call nv_gln
    jmp .hp
.sc:
    mov si, nv_s_gsel           ; SCANNED: > NAME  DANGER d  PRIMARY  ALSO ..
    call nv_scat
    mov al, [nv_gsel]
    call nv_gcatn
    mov ax, di                  ; (21.11.2: the NAME's end, its colour's)
    sub ax, nv_gtb
    mov [nv_gnme], ax
    mov si, nv_s_gdang
    call nv_gcats
    mov al, [nv_gsel]
    mov ah, 2
    call nv_gnby
    and ax, 7
    push ax                     ; (the tier)
    inc ax
    call nv_gcatd
    mov si, nv_s_g2sp
    call nv_gcats
    mov al, [nv_gsel]
    mov ah, 3
    call nv_gnby
    push ax                     ; (primary | sec1<<3 | roll<<6)
    and al, 7
    mov si, nv_s_g2sp + 2       ; (an empty string)
    call .fac
    pop ax
    push ax
    mov cl, 3
    shr al, cl
    and al, 7
    jz .h1
    mov si, nv_s_galso
    call .fac
    mov al, [nv_gsel]
    mov ah, 2
    call nv_gnby
    mov cl, 4
    shr al, cl
    and al, 7                   ; (GALVER 4: bit 7 NF_JCACHE)
    jz .h1
    mov si, nv_s_gcom
    call .fac
.h1:
    mov ax, NVC_SINK << 8       ; (the head, 21.11.2)
    call nv_gln                 ; line 0
    pop dx                      ; DL: primary | sec1<<3 | roll<<6
    pop bx                      ; BX: the tier
    mov ax, 10                  ; THE VALUES (rrgal.scan_values): the tier's
    mul bl                      ; row of nv_gstier ...
    mov si, ax
    add si, nv_gstier
    mov di, nv_gsv
    mov cx, 10
    rep movsb
    mov al, dl                  ; ... and FUEL: nv_gsfuel[tier][class], the
    mov cl, 6                   ; class (tier >> 1) + nv_gffac[primary]
    shr al, cl                  ; + roll - 1, 0 to 7 (rrgal.fuel_class)
    mov ah, bl
    shr ah, 1
    add al, ah
    and dl, 7
    mov si, dx
    and si, 7
    add al, [nv_gffac + si]
    dec al
    jns .f0
    xor al, al
.f0:
    cmp al, 7
    jle .f1
    mov al, 7
.f1:
    cbw
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, ax
    mov al, [nv_gsfuel + bx]
    push es                     ; (15.10.3) FUEL ATLAS: a quarter of the way
    mov es, [rr_ctx + RRC_STATE] ; to the truth - up at a FUEL NODE, down
    test byte [es:RRST_RUN + RRRN_PUPF], RRPU_ATLAS   ; elsewhere
    jz .fa                      ; (rrgal.atlas_fuel)
    mov bl, [nv_gsel]
    and bx, 31
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov ah, al
    test byte [es:RRST_RUN + RRRN_NODES + 2 + bx], NV_GNFJF
    jz .fd
    mov ah, 100
    sub ah, al
    shr ah, 1
    shr ah, 1
    add al, ah
    jmp short .fa
.fd:
    shr ah, 1
    shr ah, 1
    sub al, ah
.fa:
    pop es
    stosb
    mov al, [nv_gsel]           ; HOME: its fuel and every service 100
    cmp al, [nv_ghome]
    jne .t
    mov al, 100
    mov di, nv_gsv + 2
    mov cx, 4
    rep stosb
    mov [nv_gsv + 10], al
.t:
    mov es, [rr_ctx + RRC_STATE] ; (28.11.11) THE LAW's word: rrship.law_level
    mov al, [nv_gsel]           ; off the node's record (the engine's)
    call tr_nrec
    call tr_nlaw
    add cl, NV_GWORD
    mov [nv_gsv + 11], cl
    call nv_gfact               ; (21.14) HERE or VISITED: what is there
    call nv_gl0
    cmp byte [nv_gpage], 0      ; (21.15.6) the INTEL page: its three lines
    je .st
    call .ipl
    jmp .l4
.st:
    mov byte [nv_gi], 0         ; THE THREE STAT LINES: nv_gstpl expanded
.tl:
    mov al, [nv_gi]
    mov si, nv_gstpl
    call nv_gnth
.tc:
    lodsb
    cmp al, NV_GSPAN
    je .ts
    cmp al, NV_GCOL             ; (PROTO 1) a column: spaces to its cell
    je .tco
    cmp al, 32
    jae .tch
    or al, al
    jz .te
    mov bl, al
    xor bh, bh
    mov al, [nv_gsv + bx - 1]
    cmp al, NV_GWORD            ; (21.14) a FACT (28.11.11: or the LAW): its
    jb .tv                      ; word, and the template's '%' after it skipped
    push si
    sub al, NV_GWORD
    mov si, nv_s_gfw
    call nv_gnth
    call nv_gcatv
    pop si
    inc si
    jmp short .tc
.tv:
    call .dec
    jmp short .tc
.ts:
    mov al, [nv_gsv]            ; the stations: lo, or lo-hi
    call .dec
    mov al, [nv_gsv + 1]
    cmp al, [nv_gsv]
    je .tc
    mov byte [di], '-'
    inc di
    call .dec
    jmp short .tc
.tch:
    mov [di], al
    inc di
    jmp short .tc
.tco:
    lodsb
    cbw
    add ax, nv_gtb
.tcp:
    cmp di, ax
    jae .tc
    mov byte [di], ' '
    inc di
    jmp short .tcp
.te:
    mov byte [di], 0
    inc byte [nv_gi]
    mov ah, NVC_VAL
    mov al, [nv_gi]
    call nv_gln                 ; lines 1, 2, 3
    cmp byte [nv_gi], 3
    jb .tl
.l4:
    mov al, [nv_gsel]           ; LINE 4: here, a lane, or how far
    cmp al, [nv_gat]
    jne .o
    mov si, nv_s_ghere          ; YOU ARE HERE  n HOPS TO REGULUS
    call nv_scat
    mov si, nv_s_g2sp
    call nv_gcats
    jmp .hp
.o:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gat]
    call nv_grec
    mov al, [nv_gsel]
    mov cx, 4
.nb:
    cmp [es:bx + 4], al
    je .ln
    inc bx
    loop .nb
    mov si, nv_s_gvis           ; [VISITED  |HEARD  ]n LANES AWAY  m HOPS
    call nv_gvis                ; TO REGULUS (21.15.6: HEARD says why it
    jnz .vh                     ; is known)
    mov si, nv_s_ghrd
    call nv_gheard
    jc .vh
    xor si, si
.vh:
    push ds
    pop es
    or si, si
    jz .nv
    call nv_scat
.nv:
    mov ax, [nv_gaway]
    call nv_gcatd
    mov si, nv_s_gaway
    call nv_gcats
    mov si, nv_s_g2sp
    call nv_gcats
    jmp short .hp
.ln:
    mov ah, [nv_gat]            ; LANE L  s S  m HOPS TO REGULUS
    push di
    call nv_glen
    pop di
    push ax
    push ds
    pop es
    mov si, nv_s_glane
    call nv_scat
    pop ax
    push ax
    call nv_gcatd
    mov si, nv_s_g2sp
    call nv_gcats
    pop ax
    call nv_gsecs
    call nv_gcatd
    mov si, nv_s_gsecs
    call nv_gcats
.hp:
    mov ax, [nv_gtoreg]
    call nv_gcatd
    mov si, nv_s_ghops
    call nv_gcats
    mov al, NVC_LAB             ; (F1, 18.20.1, 21.14, 27.4) A RUN'S: the
    mov ah, [nv_gsel]           ; tank short of the FIRST lane of the
    cmp ah, [nv_gat]            ; fuel-cheapest way - and the line is the
    je .l3d                     ; warning's, with its words for a 1bpp card
    mov es, [rr_ctx + RRC_STATE]    ; (rrgal.node_info, route_fuel)
    test byte [es:NV + NVB_FLAGS], NVF_FUEL
    jz .l3d
    push di
    call nv_gwayc
    pop di
    mov es, [rr_ctx + RRC_STATE]
    cmp [es:NV + NVB_JFUEL], al
    mov al, NVC_LAB
    jae .l3d
    push ds
    pop es
    mov si, nv_s_gshort
    call nv_gcats
    mov al, NVC_HOT
.l3d:
    mov ah, al
    mov al, 4
    jmp nv_gln
.ipl:                           ; (21.15.6, 28.18.6) THE INTEL PAGE: lines 1 to 3
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gsel]
    mov si, nv_s_gnokn          ; PRICES NOT KNOWN: not the run's, no key
    call nv_gprk
    jnc .ipw
    call in_market
    mov si, nv_s_gnokn
    jc .ipw
    mov si, nv_s_gnomk          ; NO MARKET
    cmp byte [in_mkt], 0
    je .ipw
    call nv_gl0
    mov si, nv_s_gmake          ; MAKES  g p  g p ... - every producer's
    call nv_scat                ; goods, each its lowest ask (rrgal.intel_lines)
    mov dx, [tr_prod]
    mov si, in_ask
    call .ipm
    or ch, ch
    jnz .im1
    mov si, nv_s_gnoth
    call nv_gcats
.im1:
    mov ax, (NVC_VAL << 8) | 1
    call nv_gln
    mov dx, [tr_ndd]            ; NEEDS  g p  WANTS  g p - its NEEDED goods,
    or dx, dx                   ; then its other WANTED, each its highest bid
    jz .iwn
    mov si, nv_s_gneed
    call nv_scat
    mov si, in_bid
    call .ipm
.iwn:
    mov dx, [tr_ndd]
    not dx
    and dx, [tr_dem]
    jnz .iw1
    cmp [tr_dem], dx            ; (none demanded: WANTS  NOTHING)
    jne .iw2
.iw1:
    mov si, nv_s_gwant
    call nv_gcats
    mov si, nv_s_gnoth
    or dx, dx
    jz .iw0
    mov si, in_bid
    call .ipm
    jmp short .iw2
.iw0:
    call nv_gcats
.iw2:
    mov ax, (NVC_VAL << 8) | 2
    call nv_gln
    jmp short .ip3
.ipw:
    call nv_gl0
    call nv_scat
    mov ax, (NVC_VAL << 8) | 1
    call nv_gln
    mov ax, (NVC_VAL << 8) | 2
    call nv_gln
.ip3:                           ; (22.14) line 3: SITES  FUEL DUMP  2 HOSTILES
    call nv_gl0                 ; - the selection's KNOWN and VISITED sites
    mov si, nv_s_gsits          ; counted by kind (in_sent: the digest and
    call nv_scat                ; the table), each kind's word a value, a
    mov bx, in_scnt             ; count before it when more than one, as
    mov cx, 6                   ; many as the line holds (rrsite.known_words)
.icz:
    mov word [bx], 0
    inc bx
    inc bx
    loop .icz
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [nv_gsel]
    xor cl, cl
.ic:
    call in_sent
    jc .id
    inc cx
    dec dl                      ; (KNOWN 1, VISITED 2)
    cmp dl, 1
    ja .ic
    mov al, ah
    cbw
    mov si, ax
    inc byte [in_scnt + si]
    jmp short .ic
.id:
    mov bx, 1                   ; BX = the kind
    xor dx, dx                  ; DX = kinds put
.ie:
    mov al, [in_scnt + bx]
    or al, al
    jz .in
    mov cx, di
    sub cx, nv_gtb
    cmp cx, 48
    ja .iz
    inc dx
    push bx
    push dx
    cmp al, 1
    jbe .iw
    xor ah, ah
    call nv_gcatd
    mov byte [di], ' '
    inc di
.iw:
    pop dx
    pop bx
    push bx
    push dx
    mov al, bl
    dec ax
    mov si, si_iwords
    call nv_gnth
    call nv_gcatv
    mov si, nv_s_g2sp
    call nv_gcats
    pop dx
    pop bx
.in:
    inc bx
    cmp bx, SI_NKIND
    jbe .ie
.iz:
    or dx, dx
    jnz .il
    mov si, nv_s_gnone
    call nv_gcats
.il:
    mov ax, (NVC_VAL << 8) | 3
    jmp nv_gln
.ipm:                           ; DX = goods (bits), SI = in_ask / in_bid: each
    xor cx, cx                  ; good in index order - its NAME and its price
.im:                            ; when it has one, as values, and two spaces -
    shr dx, 1                   ; while an entry begins at cell IN_CAP at most
    jnc .imn                    ; -> CH the goods put. Clobbers AX BX CX DX
    mov ax, di
    sub ax, nv_gtb
    cmp ax, IN_CAP
    ja .imx
    push dx
    push cx
    push si
    mov al, cl
    mov si, tr_gnames
    call nv_gnth
    call nv_gcatv
    pop si
    pop cx
    push cx
    mov bl, cl
    xor bh, bh
    shl bx, 1
    mov ax, [si + bx]
    or ax, ax
    jz .imp
    mov byte [di], ' '
    inc di
    push si
    push di
    call nv_gcatd
    pop si
.imv:
    cmp si, di
    jae .imz
    or byte [si], 80h
    inc si
    jmp short .imv
.imz:
    pop si
.imp:
    push si
    mov si, nv_s_g2sp
    call nv_gcats
    pop si
    pop cx
    pop dx
    inc ch
.imn:
    inc cl
    or dx, dx
    jnz .im
.imx:
    ret
.fac:                           ; SI -> ours, AL = a faction: SI's string
    push ax                     ; and the faction's word appended
    call nv_gcats
    pop ax
    mov si, nv_fname
    call nv_gnth
    jmp nv_gcatv
.dec:                           ; AL: in decimal at DI
    xor ah, ah
    jmp nv_sdec

; nv_gfact - (21.14, rrgal.node_fact) the selection HERE or VISITED and
; the run holding its FACTS (RRRN_FACTS): nv_gsv what is there, not the
; forecast - the stations' count, and NV_GFACT + 1 (YES) or + 2 (NO) for each
; service and hazard, the jump fuel + 0 (OUT: sold out) too
nv_gfact:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gsel]
    cmp al, [nv_gat]
    je .y
    call nv_gvis
    jnz .y
    call nv_gheard              ; (21.15.6) HEARD: its facts, as visited
    jnc .x
.y:
    mov bl, al
    xor bh, bh
    mov dl, [es:GM_RUN + RRRN_FACTS + bx]
    test dl, 0Ch
    jz .x
    shr bx, 1
    mov dh, [es:GM_RUN + RRRN_FACTS + RRFA_HAZ + bx]
    jnc .f
    mov cl, 4
    shr dh, cl
.f:
    push ds
    pop es
    mov di, nv_gsv
    mov al, dl
    and al, 3
    stosb                       ; the stations: lo = hi
    stosb
    mov bl, dl                  ; BL: REPAIR..MARKET, then the hazards
    mov cl, 4
    shr bl, cl
    mov al, dh
    shl al, cl
    or bl, al
    mov cx, 8
.b:
    mov al, NV_GFACT + 2
    shr bl, 1
    jnc .s
    dec ax
.s:
    stosb
    loop .b
    mov al, dl                  ; the fuel: 1 NO, 2 YES, 3 OUT
    shr al, 1
    shr al, 1
    and al, 3
    neg al
    stosb
.x:
    ret

; nv_gln - AL = an info line (0..4), AH = its ink: nv_gtb drawn there, then
; nv_gl0. nv_gl0 - DI -> nv_gtb, emptied; ES = DS
nv_gln:
    push ax
    call nv_gline
    pop ax
    push ax
    mov ah, NV_GCL              ; (21.11.2) the line's cache
    mul ah
    add ax, nv_gcache
    mov [nv_gcp], ax
    pop ax
    mov al, ah
    call nv_gtext
    xor ax, ax
    mov [nv_gcp], ax
    mov [nv_gnme], ax
nv_gl0:
    push ds
    pop es
    mov di, nv_gtb
    mov byte [di], 0
    ret

; nv_gnth - AL = n: SI -> the n'th NUL-ended string of the list at SI
nv_gnth:
    or al, al
    jz .x
.n:
    cmp byte [si], 0
    je .n1
    inc si
    jmp short .n
.n1:
    inc si
    dec al
    jnz .n
.x:
    ret

; nv_gopen - THE MAP, whole. The layout, the
; hops from here, where the selection starts (rrgal.gmap_start); page 0
; drawn alone and copied to page 1; the selection
nv_gopen:
    mov byte [nv_gpage], 0      ; (21.15.6) the scan page first
    mov ax, 0                   ; THE LAYOUT (18.19): CGA, mode 0Dh 320 x 200
    mov bx, 4
    mov cx, 11
    mov dx, 40
    mov si, 3
    cmp word [G(RRG_SH)], 300
    jb .ly
    mov ax, 1                   ; Hercules 720 x 348: the map x2
    mov bx, 8
    mov cx, 22
    mov dx, 64
    mov si, 5
.ly:
    mov [nv_gk], al
    mov [nv_gox], bx
    mov [nv_goy], cx
    mov [nv_gw], dx
    mov [nv_glo], si
    mov cl, al
    mov ax, 128
    shl ax, cl
    add ax, [nv_goy]
    add ax, 4
    mov [nv_gy], ax             ; the info lines' first row
    mov si, [nv_ly]
    mov al, [si + LY_PT]
    inc ax
    cmp byte [nv_gk], 0         ; (21.11.2: the small font's lines TWO blank
    jne .pt                     ; rows apart, where 320 x 200 has the rows)
    inc ax
.pt:
    mov [nv_gpt], al            ; ...their pitch
    push ds                     ; (21.11.2) the lines' caches: blank, on a
    pop es                      ; cleared page (the ink a space too: no
    mov di, nv_gcache
    mov cx, 5 * NV_GCL          ; role is 32)
    mov al, ' '
    rep stosb
    xor ax, ax
    mov [nv_gcp], ax
    mov [nv_gnme], ax
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:GM_RUN + RRRN_NODE]
    mov [nv_gat], al
    mov ax, [es:GM_RUN + RRRN_GAL]
    mov [nv_gn], al
    mov [nv_ghome], ah
    mov al, [es:GM_RUN + RRRN_GAL + 2]
    mov [nv_greg], al
    mov bx, GM_RUN + RRRN_SHIP  ; THE SCANNER'S REACH (21.11, rrgal.scan_reach):
    mov al, 1                   ; 1 + the class's SENSOR + a MASTHEAD's, at
    mov cl, [es:bx + RRSH_CLASS]    ; most NV_GSMAX
    cmp cl, NV_GNCLASS
    jae .r1
    xor ch, ch
    mov si, cx
    add al, [nv_gsens + si]
.r1:
    mov ah, [es:GM_RUN + RRRN_TALKX]    ; (RR_ABI 149, 20.16.2: a JAMMED
    test ah, RRTX_JAM0          ; slot's MASTHEAD reaches nothing)
    jnz .r2
    cmp byte [es:bx + RRSH_UTIL], NV_GUMAST
    jne .r2
    inc ax
.r2:
    test ah, RRTX_JAM0 * 2
    jnz .r3
    cmp byte [es:bx + RRSH_UTIL + 1], NV_GUMAST
    jne .r3
    inc ax
.r3:
    cmp al, NV_GSMAX
    jbe .r4
    mov al, NV_GSMAX
.r4:
    mov [nv_greach], al
    mov al, [nv_gat]            ; the hops from here (the fog, the info)
    mov di, nv_gdat
    call nv_ghops
    call nv_gfuel               ; (27.4) the lanes' costs, the cheapest keys
    xor al, al                  ; THE START: the log's target (24.13), else
    xchg al, [nv_gwant]         ; here
    dec al
    jns .w
    mov al, [nv_gat]
.w:
    mov [nv_gsel], al
    mov byte [nv_p1x], 1        ; PAGE 0 ALONE, then copied (N8's pattern)
    call nv_fsall
    call nv_gtop
    call nv_glanes
    call nv_gdigs               ; (27.4) the lanes' digits: over the lanes,
    call nv_glabs               ; under the names and the nodes
    call nv_gnodes
    call nv_ginfo
    call nv_gfoot
    call nv_scopy               ; (clears nv_p1x)
    jmp nv_gsover

; nv_gfoot - the map's foot: its keys, the page's (21.15.6)
nv_gfoot:
    push ds
    pop es
    mov di, nv_gtb
    mov si, nv_s_gflk
    cmp byte [nv_gpage], 0
    je .s
    mov si, nv_s_gfli
.s:
    call nv_scat
    mov al, GM_FOOT
    call nv_gline
    mov al, NVC_LAB
    jmp nv_gtext

; nv_gstep - DH = a key (0 Right, 1 Left, 2 Down, 3 Up, 4 Tab) -> AL = the
; new selection (rrgal.gmap_step): the candidates are every node
nv_gstep:
    mov es, [rr_ctx + RRC_STATE]
    xor cx, cx                  ; THE CANDIDATES -> nv_gq, CX of them
.ca:
    mov bx, cx
    mov [nv_gq + bx], cl
    inc cx
    cmp cl, [nv_gn]
    jb .ca
    mov al, [nv_gsel]
    cmp dh, 4
    jne .ar
    xor bx, bx                  ; TAB: the one after the selection
.t:
    cmp bx, cx
    jae .t0
    cmp [nv_gq + bx], al
    je .t1
    inc bx
    jmp short .t
.t1:
    inc bx
    cmp bx, cx
    jb .t2
.t0:
    xor bx, bx
.t2:
    mov al, [nv_gq + bx]
    ret
.ar:
    mov [nv_gcn], cx            ; AN ARROW
    call nv_grec
    mov al, [es:bx]
    xor ah, ah
    mov [nv_gsx], ax            ; (the selection's x, y)
    mov al, [es:bx + 1]
    mov [nv_gsy], ax
    mov word [nv_gerr], 0FFFFh  ; the best score
    mov al, [nv_gsel]
    mov [nv_gb], al             ; ...and its candidate
    xor si, si
.k:
    cmp si, [nv_gcn]
    jae .kx
    mov al, [nv_gq + si]
    cmp al, [nv_gsel]
    je .kn
    call nv_grec
    mov al, [es:bx]
    xor ah, ah
    sub ax, [nv_gsx]            ; AX = dx
    mov cl, [es:bx + 1]
    xor ch, ch
    sub cx, [nv_gsy]            ; CX = dy
    cmp dh, 2
    jb .h
    xchg ax, cx                 ; Down, Up: along y
.h:
    test dh, 1
    jz .p
    neg ax                      ; Left, Up: the other way
.p:
    or ax, ax
    jle .kn
    or cx, cx
    jns .q
    neg cx
.q:
    shl cx, 1
    add ax, cx
    cmp ax, [nv_gerr]
    jae .kn
    mov [nv_gerr], ax
    mov al, [nv_gq + si]
    mov [nv_gb], al
.kn:
    inc si
    jmp short .k
.kx:
    mov al, [nv_gb]
    ret

; nv_kgal - AX = a key on the galaxy map (mode MAP)
nv_kgal:
    cmp al, 27
    je .stay
    cmp ah, RRKY_GALAXY
    je .stay
    cmp ah, RRKY_HOLD           ; (21.15.6) I: the INTEL page, I again the
    jne .ni                     ; scan - its three lines (the cache) and the
    xor byte [nv_gpage], 1      ; foot
    call nv_ginfo
    jmp nv_gfoot
.ni:
    cmp ah, RRKY_LOG            ; L: the LOG page (24.13), Esc back here
    jne .nl
    mov al, 1
    jmp nv_lgo
.nl:
    cmp ah, RRKY_MAP
    jne .mv
    mov byte [nv_gal], 0        ; the system map, whole, this frame
    mov byte [nv_mst], 0
    ret
.mv:
    mov dh, 4
    cmp al, 9                   ; Tab
    je .st
    xor dh, dh                  ; (the arrows by SCANCODE: 19.12.2)
    cmp ah, 4Dh                 ; Right
    je .st
    inc dh
    cmp ah, 4Bh                 ; Left
    je .st
    inc dh
    cmp ah, 50h                 ; Down
    je .st
    inc dh
    cmp ah, 48h                 ; Up
    jne .x
.st:
    call nv_gstep
    cmp al, [nv_gsel]
    je .x
    push ax
    call nv_gsover              ; (off: XOR)
    pop ax
    mov [nv_gsel], al
    call nv_gsover
    jmp nv_ginfo
.stay:
    mov al, RRMO_SYSTEM
    call nv_mreq
.x:
    ret

; nv_gring - a SYSTEM frame: the ship in a run's gate's APERTURE (the
; packet's EV2_GATE, 12.11) ENTERS THE LANE that gate leads down (18.25: a
; gate leads to its own system) - the far node + 1 into the link's
; RRSL_LANE, which NAV's next tick takes (the block's lane and llen,
; EVT_LANE, the lane), once a passage
nv_gring:
    mov es, [rr_ctx + RRC_SCENE]
    test word [es:RRSX + RRSX_FEV2], FEV2_GATE
    jnz .in
    mov byte [nv_gringl], 0
    ret
.in:
    cmp byte [nv_gringl], 0
    jne .x
    mov byte [nv_gringl], 1
    call nv_dgate
    jc .x
    inc ax
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_LANE], al
.x:
    ret

; nv_dgate - CF=0: a run's flight, HERE a gate of it, and AL = the node it
; leads to (rrgal.gate_node), nv_nbuf that node's name, nv_xsec its lane's
; transit in seconds (rrgal.lane_secs). ES = STATE
nv_dgate:
    call nv_ggate
    jc .x
    mov al, [es:GM_RUN + RRRN_NODE]
    mov [nv_gat], al
    mov bl, [es:NV + NVB_HERE]
    call nv_poiname
    mov si, nv_nbuf
    call nv_gmatch
    cmp al, 0FFh
    je .no
    push ax
    mov ah, al                  ; (27.4) the lane's jump fuel
    mov al, [nv_gat]
    call nv_glc
    mov [nv_xlc], al
    pop ax
    push ax
    mov ah, [nv_gat]
    call nv_glen
    call nv_gsecs
    mov [nv_xsec], ax
    pop ax
    call nv_gname               ; (keeps AX)
    clc
    ret
.no:
    stc
.x:
    ret

; nv_glc - AL = a node, AH = its neighbour, ES = STATE -> AL = the lane's
; JUMP FUEL (REGULUS-SPEC 27.3.1: RRRN_LCOST's slot, rrgal.cost_ab; 0 no
; lane). Clobbers BX CX
nv_glc:
    push ax
    call nv_grec                ; BX -> its record (keeps AX)
    xor cx, cx
.s:
    cmp [es:bx + 4], ah
    je .f
    inc bx
    inc cx
    cmp cl, 4
    jb .s
    pop ax
    xor al, al
    ret
.f:
    pop ax
    mov bl, al
    xor bh, bh
    mov al, [es:GM_RUN + RRRN_LCOST + bx]
    shl cl, 1
    shr al, cl
    and al, 3
    ret

; nv_xlane - THE EXPANDER's gate in a run (18.19): nv_xdst = the node the
; gate (nv_xp, nv_xname) leads to and nv_xdn its name, nv_xsec the lane's
; transit; 0FFh when it is no gate of a run. Keeps ES
nv_xlane:
    mov byte [nv_xdst], 0FFh
    cmp byte [nv_xp + 5], NVK_GATE
    jne .x
    push es
    call nv_grun
    jc .p
    mov al, [es:GM_RUN + RRRN_NODE]
    mov [nv_gat], al
    mov si, nv_xname
    call nv_gmatch
    cmp al, 0FFh
    je .p
    mov [nv_xdst], al
    call nv_gname
    mov si, nv_nbuf
    mov di, nv_xdn
    mov cx, 9
.c:
    mov ah, [si]
    mov [di], ah
    inc si
    inc di
    loop .c
    mov ah, [nv_gat]
    call nv_glen
    call nv_gsecs
    mov [nv_xsec], ax
.p:
    pop es
.x:
    ret
