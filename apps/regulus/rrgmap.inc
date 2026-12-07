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
GM_IAGATE   equ 3               ; a POI's action: IA_GATE (rrnav.IA_PROMPT)

nv_s_gal:   db 'GALAXY ', 0
nv_s_gjmp:  db '  JUMPS ', 0
nv_s_gat:   db 'AT ', 0
nv_s_gtier: db '  TIER ', 0
nv_s_gsec:  db '  SECTOR ', 0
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
nv_s_gnosc: db 'NO SCAN: NOT ON A LANE FROM HERE', 0
nv_s_gflk:  db 'ARROWS LOOK  M SYSTEM  G BACK', 0
nv_s_gfuel: db '  JUMP FUEL ', 0     ; (F1) the route's and the tank's
nv_g_star:  db -3,0, -2,0, -1,0, 0,0, 1,0, 2,0, 3,0, 0,-3, 0,-2, 0,-1, 0,1, 0,2, 0,3
            db -2,-2, 2,-2, -2,2, 2,2, -1,-1, 1,-1, -1,1, 1,1, 80h
nv_g_pls:   db -1,0, 0,0, 1,0, 0,-1, 0,1, 80h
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
    xor bh, bh
    mov cl, 4
    shl bx, cl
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

; nv_gscan - AL = a node, ES = STATE -> CF=1: SCANNED (18.12: visited, or
; FOG_SCAN_LANES 1 lane or fewer from here: nv_gdat). Keeps all
nv_gscan:
    call nv_gvis
    jnz .y
    push bx
    mov bl, al
    xor bh, bh
    cmp byte [nv_gdat + bx], 2
    pop bx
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
    jmp nv_isqrt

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
nv_gcatn:                       ; AL = a node: its name appended
    mov es, [rr_ctx + RRC_STATE]
    call nv_gname
    mov si, nv_nbuf
    jmp short nv_gcats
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

; nv_gtext - nv_gtb, the layout's font, one opaque line nv_gw bytes wide at
; byte 0 of row BX, ink role AL
nv_gtext:
    push bx
    push ax
    mov cx, [nv_gw]
    call nv_lset
    pop ax
    mov [nv_link2], al
    push ds
    pop es
    mov si, nv_gtb
    mov cx, 80
    xor dx, dx
    call nv_gstr
    pop bx
    xor ax, ax
    jmp nv_tline

; nv_gdots - SI -> pixel offsets (db dx, dy; 80h ends), each doubled on
; Hercules (nv_gk), round AX, BX: nv_pset each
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
    call nv_pset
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
    RR_SNDPOLL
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
    RR_SNDPOLL
    mov es, [rr_ctx + RRC_STATE]
    mov si, nv_g_star
    mov dl, NVC_HOT
    cmp al, [nv_greg]
    je .d
    mov si, nv_g_pln            ; visited: filled
    mov dl, NVC_VAL
    call nv_gvis
    jnz .d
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

; nv_ginfo - the three info lines for the selection (rrgal.node_info)
nv_ginfo:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gsel]
    mov di, nv_gdist
    call nv_ghops               ; (nv_gdist: from the selection)
    push ds                     ; 1: AT <here>  TIER t  SECTOR s
    pop es
    mov di, nv_gtb
    mov si, nv_s_gat
    call nv_scat
    mov al, [nv_gat]
    call nv_gcatn
    mov si, nv_s_gtier
    call nv_gcats
    mov al, [nv_gat]
    mov ah, 2
    call nv_gnby
    push ax
    and ax, 15
    inc ax
    call nv_gcatd
    mov si, nv_s_gsec
    call nv_gcats
    pop ax
    mov cl, 4
    shr al, cl
    xor ah, ah
    inc ax
    call nv_gcatd
    mov al, 0
    call nv_gline
    mov al, NVC_VAL
    call nv_gtext
    mov bl, [nv_greg]           ; (its hops to REGULUS)
    xor bh, bh
    mov al, [nv_gdist + bx]
    xor ah, ah
    mov [nv_gtoreg], ax
    mov bl, [nv_gsel]
    mov al, [nv_gdat + bx]
    mov [nv_gaway], ax
    push ds
    pop es
    mov di, nv_gtb
    mov al, [nv_gsel]
    cmp al, [nv_gat]
    jne .o
    mov si, nv_s_ghere          ; HERE: YOU ARE HERE / n HOPS TO REGULUS
    call nv_scat
    call .l2
    mov di, nv_gtb
    mov ax, [nv_gtoreg]
    call nv_gcatd
    mov si, nv_s_ghops
    call nv_gcats
    jmp .l3
.o:
    mov es, [rr_ctx + RRC_STATE]
    call nv_gscan
    jc .sc
    push ds                     ; UNSCANNED: > UNSCANNED|REGULUS  n LANES AWAY
    pop es
    mov si, nv_s_gsel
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
    call .l2
    pop si
    mov di, nv_gtb
    call nv_gcats
    jmp .l3
.sc:
    mov si, nv_s_gsel           ; SCANNED: > NAME  TIER t  FACTION
    push ds
    pop es
    call nv_scat
    mov al, [nv_gsel]
    call nv_gcatn
    mov si, nv_s_gtier
    call nv_gcats
    mov al, [nv_gsel]
    mov ah, 2
    call nv_gnby
    and ax, 15
    inc ax
    call nv_gcatd
    mov si, nv_s_g2sp
    call nv_gcats
    mov al, [nv_gsel]
    mov ah, 3
    call nv_gnby
    mov si, nv_fname
    call nv_gnth
    call nv_gcats
    call .l2
    mov di, nv_gtb              ; ...and the lane, or how far you were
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
    push ds                     ; VISITED  n LANES AWAY  m HOPS TO REGULUS
    pop es
    mov si, nv_s_gvis
    call nv_scat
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
.l3:                            ; (F1, 18.20.1) A RUN'S: the route's JUMP
    mov al, NVC_LAB             ; FUEL - LANE_FUEL a lane of the shortest
    mov ah, [nv_gsel]           ; way - and what is held, the line in the
    cmp ah, [nv_gat]            ; warning ink when the tank is short
    je .l3d                     ; (rrgal.node_info, route_fuel)
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:NV + NVB_FLAGS], NVF_FUEL
    jz .l3d
    mov cl, [es:NV + NVB_JFUEL]
    push ds
    pop es
    push cx
    mov si, nv_s_gfuel
    call nv_gcats
    mov ax, [nv_gaway]
    mov cl, NV_LANE_FUEL
    mul cl
    push ax
    call nv_gcatd
    mov al, '/'
    stosb
    pop dx
    pop ax
    xor ah, ah
    push ax
    push dx
    call nv_gcatd
    pop dx
    pop ax
    cmp dx, ax
    mov al, NVC_LAB
    jbe .l3d
    mov al, NVC_HOT
.l3d:
    push ax
    mov al, 2
    call nv_gline
    pop ax
    jmp nv_gtext
.l2:                            ; line 2 drawn; DI at nv_gtb again
    mov al, 1
    call nv_gline
    mov al, NVC_VAL
    call nv_gtext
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
    mov [nv_gpt], al            ; ...their pitch
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:GM_RUN + RRRN_NODE]
    mov [nv_gat], al
    mov ax, [es:GM_RUN + RRRN_GAL]
    mov [nv_gn], al
    mov [nv_ghome], ah
    mov al, [es:GM_RUN + RRRN_GAL + 2]
    mov [nv_greg], al
    mov al, [nv_gat]            ; the hops from here (the fog, the info)
    mov di, nv_gdat
    call nv_ghops
    mov al, [nv_gat]            ; THE START: here
    mov [nv_gsel], al
    mov byte [nv_p1x], 1        ; PAGE 0 ALONE, then copied (N8's pattern)
    xor ax, ax
    xor bx, bx
    mov cx, [G(RRG_SW)]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov dx, [G(RRG_SH)]
    call nv_fill
    call nv_gtop
    call nv_glanes
    call nv_glabs
    call nv_gnodes
    call nv_ginfo
    push ds
    pop es
    mov di, nv_gtb
    mov si, nv_s_gflk
    call nv_scat
    mov al, 3
    call nv_gline
    mov al, NVC_LAB
    call nv_gtext
    call nv_scopy               ; (clears nv_p1x)
    jmp nv_gsover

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
    mov bl, al
    and bl, 0DFh
    cmp bl, 'G'
    je .stay
    cmp bl, 'M'
    jne .mv
    mov byte [nv_gal], 0        ; the system map, whole, this frame
    mov byte [nv_mst], 0
    ret
.mv:
    mov dh, 4
    cmp al, 9                   ; Tab
    je .st
    or al, al
    jnz .x
    xor dh, dh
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
    RR_SVC RRSV_MODEREQ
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
