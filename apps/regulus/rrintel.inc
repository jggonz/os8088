; =============================================================================
; os8088 - apps/regulus/rrintel.inc - INTEL: what the run has been TOLD of a
; node (REGULUS-SPEC 21.15). SHARED SOURCE, %included by every module that
; grants or shows it (STN's talk ops; SCR's map), never a call across
; modules (3, rule 2). It EQUALS tools/rrgal.py's intel_pick / intel_grant
; and, under IN_MARKET, rrship.key_prices / intel_goods (t_regulus_intel).
; DS = the including module (its scratch below); ES = STATE throughout.
; IN_MARKET: the markets' prices (SCR's intel page); IN_NOLEARN: without
; the pick and the grant (a module that only shows).
; =============================================================================

IN_RROUTE       equ 0           ; WHERE's relations (rel << 5 | arg, 21.15.3)
IN_RNEAR        equ 1
IN_RFAC         equ 2
IN_RGOAL        equ 3
IN_RHERE        equ 4

%ifndef IN_NOLEARN               ; (SCR shows, it does not grant: the market only)
; in_hops - AL = a node -> in_dist[n] its lanes from it (0FFh: none, or no
; such node). The galaxy's cache (RRRN_NODES: 4 neighbours, 0FFh none) a
; level at a time - 32 nodes, a dozen levels at most. Keeps all but AX
in_hops:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    mov di, in_dist
    mov cx, 32
    push ax
    mov al, 0FFh
    rep stosb
    pop ax
    pop es
    mov bl, al
    xor bh, bh
    and bl, 1Fh
    mov byte [in_dist + bx], 0
    xor dl, dl                  ; DL = the level
.lv:
    xor dh, dh                  ; DH = 1: the level reached a node
    xor bx, bx
.n:
    cmp bl, [es:RRST_RUN + RRRN_GAL]
    jae .nx
    cmp [in_dist + bx], dl
    jne .nn
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    mov cx, 4
.nb:
    mov al, [es:RRST_RUN + RRRN_NODES + 4 + si]
    cmp al, 32
    jae .nbn
    xor ah, ah
    mov di, ax
    cmp byte [in_dist + di], 0FFh
    jne .nbn
    mov al, dl
    inc ax
    mov [in_dist + di], al
    mov dh, 1
.nbn:
    inc si
    loop .nb
.nn:
    inc bx
    jmp short .n
.nx:
    inc dl
    or dh, dh
    jnz .lv
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; in_lacks - BL = a node, [in_k] the kinds -> CF=1 the run LACKS one of
; them there: STATS or PRICES on a node not HERE, not VISITED, its bit clear;
; SITE(S) a site of the node HIDDEN (in_shid, 22.14); IN_ROOM (a talk's
; `site`, alone) ROOM there for a site of [in_sk] (in_room). Keeps all
in_lacks:
    push ax
    push bx
    push cx
    xor bh, bh
    mov al, [in_k]
    test al, RRIN_ROOM
    jnz .room
    and al, RRIN_STATS | RRIN_PRICES
    jz .si
    cmp bl, [es:RRST_RUN + RRRN_NODE]
    je .si
    mov cl, bl
    and cl, 7
    mov ah, 1
    shl ah, cl
    push bx
    mov cl, 3
    shr bl, cl
    test [es:RRST_RUN + RRRN_VISITED + bx], ah
    pop bx
    jnz .si
    mov ah, [es:RRST_RUN + RRRN_INTEL + bx]
    not ah
    test al, ah
    jnz .y
.si:
    test byte [in_k], RRIN_SITES
    jz .no
    call in_shid
    jmp short .x
.room:
    call in_room
    jmp short .x
.y:
    stc
    jmp short .x
.no:
    clc
.x:
    pop cx
    pop bx
    pop ax
    ret

; in_cand - BL = a node -> CF=1 a candidate of NEAR (1..arg lanes) or
; FACTION (not here, primary arg, at in_min lanes) that lacks a kind
; (in_dist from here). Keeps all
in_cand:
    push ax
    push bx
    xor bh, bh
    mov al, [in_dist + bx]
    cmp byte [in_rel], IN_RNEAR
    jne .f
    or al, al
    jz .no
    cmp al, [in_arg]
    ja .no
    jmp short .l
.f:
    cmp al, [in_min]
    jne .no
    cmp bl, [es:RRST_RUN + RRRN_NODE]
    je .no
    mov ah, bl
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov al, [es:RRST_RUN + RRRN_NODES + 3 + bx]
    mov bl, ah
    xor bh, bh
    and al, 7
    cmp al, [in_arg]
    jne .no
.l:
    call in_lacks
    jmp short .x
.no:
    clc
.x:
    pop bx
    pop ax
    ret

; in_pick - AL = WHERE, AH = KINDS -> CF=0 AL = the node they name (rrgal.
; intel_pick), CF=1 none. Clobbers AX BX CX DX
in_pick:
    mov [in_k], ah
    mov [in_w], al
    mov ah, al
    and ah, 1Fh
    mov [in_arg], ah
    mov cl, 5
    shr al, cl
    mov [in_rel], al
    mov bl, [es:RRST_RUN + RRRN_NODE]
    cmp al, IN_RHERE
    je .one
    mov bl, [es:RRST_RUN + RRRN_GAL + 2]
    cmp al, IN_RGOAL
    je .one
    cmp al, IN_RROUTE
    je .route
    cmp al, IN_RFAC
    ja .none
    mov al, [es:RRST_RUN + RRRN_NODE]   ; NEAR, FACTION: the lanes from here
    call in_hops
    cmp byte [in_rel], IN_RFAC
    jne .cnt
    call in_minre               ; FACTION: the nearest such node's lanes
.cnt:
    xor bx, bx                  ; THE DRAW: n candidates, the (d x n) >> 8'th
    xor cx, cx
.c:
    cmp bl, [es:RRST_RUN + RRRN_GAL]
    jae .cx
    call in_cand
    adc cx, 0
    inc bx
    jmp short .c
.cx:
    jcxz .none
    call in_draw                ; AL = d
    mul cl
    mov cl, ah                  ; CL = the candidate's rank
    xor bx, bx
.k:
    call in_cand
    jnc .kn
    or cl, cl
    jz .got
    dec cx
.kn:
    inc bx
    jmp short .k
.route:
    mov al, bl                  ; ROUTE: the lanes from REGULUS; from here
    call in_hops                ; the lowest-numbered nearer neighbour a step
    mov bl, [es:RRST_RUN + RRRN_NODE]
.r:
    xor bh, bh
    mov al, [in_dist + bx]
    or al, al
    jz .none                    ; (REGULUS reached: none lacking)
    dec ax
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov cx, 4
    mov dl, 0FFh                ; DL = the lowest nearer neighbour
.rn:
    mov ah, [es:RRST_RUN + RRRN_NODES + 4 + bx]
    cmp ah, 32
    jae .rx
    push bx
    mov bl, ah
    xor bh, bh
    cmp [in_dist + bx], al
    pop bx
    jne .rx
    cmp ah, dl
    jae .rx
    mov dl, ah
.rx:
    inc bx
    loop .rn
    mov bl, dl
    cmp bl, 32
    jae .none
    call in_lacks
    jnc .r
    jmp short .got
.one:
    call in_lacks               ; GOAL, HERE: the one node
    jnc .none
.got:
    mov al, bl
    clc
    ret
.none:
    mov al, 0FFh
    stc
    ret

; in_minre - (in_pick's FACTION) in_min the least lanes of a candidate
; (0FFh: none), each distance tried over every node, nearest first.
; Clobbers AX BX
in_minre:
    xor al, al
.d:
    inc al
    cmp al, 33
    jae .x
    mov [in_min], al
    xor bx, bx
.n:
    cmp bl, [es:RRST_RUN + RRRN_GAL]
    jae .d
    call in_cand
    jc .y
    inc bx
    jmp short .n
.x:
    mov byte [in_min], 0FFh
.y:
    ret

; in_draw - -> AL = THE DRAW's byte: one LCG step of rrgal.mix(gseed, here
; << 8 | WHERE), its high byte. Clobbers AH DX
in_draw:
    mov ah, [es:RRST_RUN + RRRN_NODE]
    mov al, [in_w]
    call in_hash
    mov al, ah
    ret

; in_hash - AX = b -> AX = one LCG step of rrgal.mix(gseed, b): the draw's
; word, and (22.14) a talk-made site's SEED (rrsite.site_seed). Clobbers DX
in_hash:
    mov dx, 40503
    mul dx
    xor ax, [es:RRST_RUN + RRRN_GSEED]
    push cx
    mov cx, 4
.l:
    mov dx, 25173
    mul dx
    add ax, 13849
    loop .l
    pop cx
    ret

; in_grant - AL = a node, AH = KINDS: granted (rrgal.intel_grant) - the
; kinds' bits in its intel byte; STATS or PRICES on a node neither HERE nor
; VISITED: IN_PEND too, and the link's RRSL_INTEL, NAV's to resolve
; (21.15.5); SITE(S): in_slearn (22.14). in_place its name. Clobbers AX BX
; CX DX SI
in_grant:
    mov bl, al
    xor bh, bh
    mov dl, ah                  ; DL = the kinds
    push ax
    and ah, RRIN_STATS | RRIN_PRICES | RRIN_SITES
    or [es:RRST_RUN + RRRN_INTEL + bx], ah
    pop ax
    test ah, RRIN_STATS | RRIN_PRICES
    jz .nm
    cmp bl, [es:RRST_RUN + RRRN_NODE]
    je .nm
    mov cl, bl
    and cl, 7
    mov ah, 1
    shl ah, cl
    push bx
    mov cl, 3
    shr bl, cl
    test [es:RRST_RUN + RRRN_VISITED + bx], ah
    pop bx
    jnz .nm
    or byte [es:RRST_RUN + RRRN_INTEL + bx], RRIN_PEND
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_INTEL], 1
    pop es
.nm:
    mov ah, dl
    test ah, RRIN_SITES         ; (22.14) SITE(S): one, or every, hidden site
    jz in_name                  ; there KNOWN (in_slearn)
    call in_slearn
; in_name - BX = a node: {PLACE}, in_place its name (8 cells, NUL-ended).
; Clobbers AX CX
in_name:
    push si
    push di
    mov si, bx
    mov cl, 3
    shl si, cl
    xor di, di
.c:
    mov al, [es:RRST_RUN + RRRN_NAMES + si]
    mov [in_place + di], al
    inc si
    inc di
    cmp di, 8
    jb .c
    mov byte [in_place + 8], 0
    pop di
    pop si
    ret
%endif

; =============================================================================
; THE SITES of any node (REGULUS-SPEC 22.14): the generated ones out of the
; DIGEST NAV keeps (RRRN_SDIG: si_dig), the run-time ones out of the table -
; rrsite.list_sites' order - and, for a module that grants (STN's talk), the
; learn, the room and the new site (rrsite.learn_kinds, room, add)
; =============================================================================

; in_sent - BL = a node, CL = n -> CF=0 its n'th site (generated, then run-
; time): AL its id (k, or 80h | the record), AH its kind, DL its state (0
; HIDDEN .. 3 SPENT); CF=1 none. Keeps BX CX SI DI
in_sent:
    push bx
    push cx
    push si
    xor bh, bh
    mov si, bx
    shl si, 1
    mov dx, [es:RRST_RUN + RRRN_SDIG + si]
    xor ax, ax
.g:
    mov ah, dl                  ; site k's kind (0: past the last)
    and ah, 15
    jz .r
    or cl, cl
    jz .gs
    dec cl
    inc ax
    push cx
    mov cl, 4
    shr dx, cl
    pop cx
    jmp short .g
.gs:
    mov dl, [es:RRST_RUN + RRRN_SITES + bx]
    mov cl, al                  ; its two bits
    shl cl, 1
    shr dl, cl
    and dl, 3
    jmp short .y
.r:
    xor ax, ax                  ; THE RUN-TIME RECORDS of the node
    mov si, RRST_RUN + RRRN_SITES + RRSI_RT
.rl:
    mov ah, [es:si + 1]
    and ah, 15
    jz .rn
    cmp [es:si], bl
    jne .rn
    or cl, cl
    jz .rf
    dec cl
.rn:
    add si, SI_RTB
    inc ax
    cmp al, SI_RTN
    jb .rl
    stc
    jmp short .x
.rf:
    mov dl, [es:si + 1]
    rol dl, 1
    rol dl, 1
    and dl, 3
    or al, SI_RT
.y:
    clc
.x:
    pop si
    pop cx
    pop bx
    ret

%ifndef IN_NOLEARN
; in_shid - BL = a node -> CF=1 a site of it is HIDDEN (rrsite.hidden).
; Keeps all
in_shid:
    push ax
    push cx
    push dx
    xor cl, cl
.l:
    call in_sent
    jc .no
    inc cx
    or dl, dl
    jnz .l
    stc
    jmp short .x
.no:
    clc
.x:
    pop dx
    pop cx
    pop ax
    ret

; in_room - BL = a node, [in_sk] a kind -> CF=1 ROOM there for a site of it
; (rrsite.room): no unspent site of the kind, and a free run-time record.
; Keeps all
in_room:
    push ax
    push cx
    push dx
    push si
    mov ch, [in_sk]
    and ch, 15
    xor cl, cl
.l:
    call in_sent
    jc .f
    inc cl
    cmp ah, ch
    jne .l
    cmp dl, SI_SPENT
    jne .no
    jmp short .l
.f:
    call in_sfree               ; (CF=1: none free)
    cmc
    jmp short .x
.no:
    clc
.x:
    pop si
    pop dx
    pop cx
    pop ax
    ret

; in_sfree - -> CF=0 SI -> the first free run-time record (ES), AL its
; index; CF=1 the table full. Clobbers AL SI
in_sfree:
    xor al, al
    mov si, RRST_RUN + RRRN_SITES + RRSI_RT
.l:
    test byte [es:si + 1], 15
    jz .y
    add si, SI_RTB
    inc ax
    cmp al, SI_RTN
    jb .l
    stc
    ret
.y:
    clc
    ret

; in_slearn - BX = a node, AH = KINDS (SITE 4, + 8 SITES: all): ONE hidden
; site - the first HIGH-VALUE one in id order, else the first - or EVERY
; hidden one KNOWN (rrsite.learn_kinds); in_sn how many, in_skd the first's
; kind; at HERE the link's RRSL_SITE (NAV shows them). Keeps BX
in_slearn:
    mov byte [in_sn], 0
    mov ch, ah                  ; CH = the kinds
    mov byte [in_s1], 0FFh      ; in_s1 = the one: the first hidden's n,
    xor cl, cl                  ; then the first hidden HIGH VALUE's | 80h
.f:
    call in_sent
    jc .one
    or dl, dl
    jnz .fn
    test ch, RRIN_ALLS          ; SITES: every one
    jz .f1
    call .mk
    jmp short .fn
.f1:
    cmp byte [in_s1], 0FFh
    jne .f2
    mov [in_s1], cl
.f2:
    cmp ah, SI_HVFIRST
    jb .fn
    test byte [in_s1], 80h      ; (a high value one seen already)
    jnz .fn
    mov [in_s1], cl
    or byte [in_s1], 80h
.fn:
    inc cl
    jmp short .f
.one:
    test ch, RRIN_ALLS
    jnz .h
    mov cl, [in_s1]
    cmp cl, 0FFh
    je .h
    and cl, 7Fh
    call in_sent
    call .mk
.h:
    cmp byte [in_sn], 0         ; HERE: NAV shows them (22.8)
    je .x
    cmp bl, [es:RRST_RUN + RRRN_NODE]
    je in_shere
.x:
    ret
.mk:                            ; AL = an id, AH its kind: KNOWN, counted
    inc byte [in_sn]
    cmp byte [in_sn], 1
    jne .m1
    mov [in_skd], ah
.m1:
    push cx
    test al, SI_RT
    jnz .mr
    mov cl, al                  ; generated: 01b at bits 2k (it was 00b)
    shl cl, 1
    mov al, 1
    shl al, cl
    or [es:RRST_RUN + RRRN_SITES + bx], al
    pop cx
    ret
.mr:
    and ax, 7                   ; a record: its state 1
    mov cl, SI_RTB
    mul cl
    mov si, ax
    or byte [es:RRST_RUN + RRRN_SITES + RRSI_RT + 1 + si], 40h
    pop cx
    ret

; in_shere - the link's RRSL_SITE: NAV's next tick shows HERE's known sites
; (22.8). Keeps all
in_shere:
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov word [es:RRSL + RRSL_SITE], RRSIQ_SHOW
    pop es
    ret

; in_spick - AL = WHERE, AH = a SITE KIND byte (kind | 80h known) -> as
; in_pick: the node with ROOM for it (22.14: a talk's cansite / site)
in_spick:
    mov [in_sk], ah
    mov ah, RRIN_ROOM
    jmp in_pick

; in_snew - AL = a node with room, [in_sk] the kind (| 80h KNOWN): the SITE
; made (rrsite.add: the first free record; its holder a STASH's SCALLYWAGS,
; else the node's primary; its seed in_hash(node << 8 | kind)), KNOWN or
; HIDDEN; in_place its name; KNOWN: in_sn 1, in_skd it, and at HERE the
; link's RRSL_SITE. Clobbers AX BX CX DX SI
in_snew:
    mov bl, al
    xor bh, bh
    mov byte [in_sn], 0
    call in_sfree
    jc .x
    mov [es:si], bl             ; db node
    mov al, [in_sk]
    mov ah, al
    and al, 15
    mov [in_skd], al
    test ah, 80h
    jz .h
    or al, SI_KNOWN << 6
    inc byte [in_sn]
.h:
    mov [es:si + 1], al         ; db kind | state << 6
    and al, 15
    mov ah, SI_FSCW             ; db the holder
    cmp al, SI_STASH
    je .f
    push bx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov ah, [es:RRST_RUN + RRRN_NODES + 3 + bx]
    pop bx
    and ah, 7
.f:
    mov [es:si + 2], ah
    mov byte [es:si + 3], 0     ; db the payload (the kind's own)
    mov ah, bl                  ; dw the seed
    call in_hash
    mov [es:si + 4], ax
    call in_name
    cmp byte [in_sn], 0
    je .x
    cmp bl, [es:RRST_RUN + RRRN_NODE]
    je in_shere
.x:
    ret
%endif

%ifdef IN_MARKET
; =============================================================================
; THE MARKETS of a keyed node (21.15.4, rrship.key_prices): the five goods'
; lowest ASK among the markets that stock it and highest BID among the
; markets, from the node's MARKET KEY - a station's record made again from
; its seed (rrship.station_rec's draws), no system generated
; =============================================================================

IN_NGOODS       equ 5
IN_IG0          equ 2           ; ORE's item id (rrship.STN_GOODS 2..6)
IN_LVSELL       equ 75          ; STN_NSELL (asserted against rrship: t_regulus_intel)
IN_VARY         equ 12          ; STN_NVARY
IN_ODMKT        equ 224         ; STN_NODMKT: a market offered under this
IN_ODGOODS      equ 176         ; STN_NGOODS: a good stocked under this
in_gval:    dw 30, 25, 120, 90, 200        ; ORE FOOD MEDICINE MACHINES LUXURIES
in_level:   db 100, 104, 108, 112, 116, 120, 125, 130
in_gnames:  db 'ORE', 0, 'FOOD', 0, 'MEDICINE', 0, 'MACHINES', 0, 'LUXURIES', 0

; in_lcg - AX = a state -> its next (25173 x + 13849). Keeps all else
in_lcg:
    push dx
    mov dx, 25173
    mul dx
    add ax, 13849
    pop dx
    ret

; in_mix - AX = a, BX = b -> AX = rrgal.mix(a, b). Keeps all else
in_mix:
    push cx
    push dx
    push ax
    mov ax, 40503
    mul bx
    pop dx
    xor ax, dx
    mov cx, 3
.l:
    call in_lcg
    loop .l
    pop dx
    pop cx
    ret

; in_market - AL = a node -> CF=0 in_ask / in_bid the five goods' (0: none
; stocked / no market) and in_mkt 1 a market priced; CF=1 no valid key.
; Clobbers AX BX CX DX SI DI
in_market:
    mov bl, al
    xor bh, bh
    mov [in_node], bl
    mov si, bx
    shl si, 1
    mov dx, [es:RRST_RUN + RRRN_MKEY + si]
    test dx, RRMK_VALID
    jnz .v
    stc
    ret
.v:
    mov [in_key], dx
    xor ax, ax
    mov [in_mkt], al
    push es
    push ds
    pop es
    mov di, in_ask
    mov cx, 2 * IN_NGOODS * 2 / 2
    rep stosw
    pop es
    shl bx, 1                   ; THE TIER: the node record's byte 2, at most 7
    shl bx, 1
    shl bx, 1
    mov al, [es:RRST_RUN + RRRN_NODES + 2 + bx]
    and al, 0Fh
    cmp al, 7
    jbe .t
    mov al, 7
.t:
    xor ah, ah
    mov bx, ax
    mov al, [in_level + bx]
    mov [in_lvl], ax
    mov ax, [es:RRST_RUN + RRRN_GSEED]   ; THE SYSTEM SEED: mix(gseed, node)
    mov bl, [in_node]
    xor bh, bh
    call in_mix
    mov [in_sseed], ax
    xor cx, cx                  ; CL = the station k (0..2)
.st:
    mov bx, [in_key]
    push cx
    shl cl, 1
    shl cl, 1
    shr bx, cl
    pop cx
    and bx, 0Fh
    jz .sn
    mov ax, [in_sseed]
    call in_mix                 ; its seed: mix(sysseed, poi)
    mov [in_stseed], ax
    call in_lcg                 ; REPAIR, REARM, OUTFIT: drawn, not ours
    call in_lcg
    call in_lcg
    call in_lcg                 ; MARKET
    mov dh, ah                  ; DH = its draw
    mov dl, 0                   ; DL = 1: a market
    cmp dh, IN_ODMKT
    jae .h
    inc dx
.h:
    or cl, cl                   ; the home's first station: everything
    jnz .y
    push ax
    mov al, [in_node]
    cmp al, [es:RRST_RUN + RRRN_GAL + 1]
    pop ax
    jne .y
    mov dl, 1
.y:
    mov bx, 1000h               ; a YARD always buys (19.18.12)
    shl bx, cl
    test [in_key], bx
    jz .y1
    mov dl, 1
.y1:
    or dl, dl
    jz .sn
    mov byte [in_mkt], 1
    call in_lcg                 ; JUMP FUEL: drawn
    xor di, di                  ; THE GOODS
.g:
    call in_lcg                 ; (AX: the draw, kept through in_gprice)
    call in_gprice              ; DX = its ask here
    mov bx, di
    shl bx, 1
    cmp ah, IN_ODGOODS          ; STOCKED: the lowest ask
    jae .b
    mov si, [in_ask + bx]
    or si, si
    jz .a
    cmp dx, si
    jae .b
.a:
    mov [in_ask + bx], dx
.b:
    push ax                     ; THE BID: 75% of its ask, the highest
    mov ax, dx
    mov si, IN_LVSELL
    mul si
    mov si, 100
    div si
    cmp ax, [in_bid + bx]
    jbe .b1
    mov [in_bid + bx], ax
.b1:
    pop ax
    inc di
    cmp di, IN_NGOODS
    jb .g
.sn:
    inc cx
    cmp cl, 3
    jb .st
    clc
    ret

%ifdef IN_BEACON
; in_bcn - (21.15.9, 22.14; rrgal.beacon_read) BH = a POI of RRST_SYS that S
; scans: a BEACON (not a site's) of a run's system, read the first time this
; run (RRIN_BEACON in HERE's intel byte), grants `stats near 1` - HERE's
; neighbours lacking STATS in node order, THE DRAW's pick (rrgal.
; intel_pick), granted as in_grant does (IN_PEND, the link's RRSL_INTEL) -
; and says it on NAV's line (the link's RRSL_LOSS: CHART: NAME). Keeps all
in_bcn:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    mov bl, bh
    xor bh, bh
    mov cl, 4
    shl bx, cl
    cmp byte [es:SYP + bx + 5], NVK_BEACON
    jne .x
    test byte [es:SYP + bx + 9], 15     ; (a site's beacon: its own)
    jnz .x
    mov bl, [es:RRST_RUN + RRRN_NODE]
    xor bh, bh
    test byte [es:RRST_RUN + RRRN_INTEL + bx], RRIN_BEACON
    jnz .x
    or byte [es:RRST_RUN + RRRN_INTEL + bx], RRIN_BEACON
    mov si, bx
    mov cl, 3
    shl si, cl                  ; SI = HERE's node record
    xor cx, cx                  ; CX = candidates, DL = the node
    xor dx, dx
.n:
    cmp dl, [es:RRST_RUN + RRRN_GAL]
    jae .c
    xor bx, bx
.nb:
    cmp [es:RRST_RUN + RRRN_NODES + 4 + si + bx], dl
    je .is
    inc bx
    cmp bl, 4
    jb .nb
    jmp short .nn
.is:
    mov bl, dl                  ; a neighbour: not VISITED, no STATS?
    test byte [es:RRST_RUN + RRRN_INTEL + bx], RRIN_STATS
    jnz .nn
    mov al, 1
    push cx
    mov cl, dl
    and cl, 7
    shl al, cl
    mov cl, 3
    shr bl, cl
    pop cx
    test [es:RRST_RUN + RRRN_VISITED + bx], al
    jnz .nn
    mov bx, cx
    mov [in_scnt + bx], dl
    inc cx
.nn:
    inc dx
    jmp short .n
.c:
    jcxz .x
    mov ax, [es:RRST_RUN + RRRN_GSEED]  ; THE DRAW: mix(gseed, here << 8
    mov bh, [es:RRST_RUN + RRRN_NODE]   ; | near 1), one step, its high
    mov bl, IN_RNEAR << 5 | 1           ; byte; candidate (d x n) >> 8
    call in_mix
    call in_lcg
    mov al, ah
    mul cl
    mov bl, ah
    xor bh, bh
    mov bl, [in_scnt + bx]
    or byte [es:RRST_RUN + RRRN_INTEL + bx], RRIN_STATS | RRIN_PEND
    mov cl, 3
    shl bx, cl
    lea si, [bx + RRST_RUN + RRRN_NAMES]
    mov cx, es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_INTEL], 1
    mov di, RRSL + RRSL_LOSS    ; NAV's line: CHART: NAME
    push si
    mov si, in_s_chart
.w:
    lodsb
    stosb
    or al, al
    jnz .w
    dec di
    pop si
    push ds
    mov ds, cx
    mov cx, 8
.m:
    lodsb
    or al, al
    jz .m1
    stosb
    loop .m
.m1:
    pop ds
    mov byte [es:di], 0
.x:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
in_s_chart: db 'CHART: ', 0
%endif

; in_gprice - DI = a good (0..4), [in_stseed], [in_lvl] -> DX = its ask:
; value x (level + var) / 100, at least 1 (rrship.item_price). Keeps AX
; BX CX SI DI
in_gprice:
    push ax
    push bx
    push cx
    lea ax, [di + IN_IG0]
    mov dx, 40503
    mul dx
    xor ax, [in_stseed]
    call in_lcg
    mov al, ah                  ; var = (d x 25) >> 8 - 12
    mov ah, 2 * IN_VARY + 1
    mul ah
    mov al, ah
    xor ah, ah
    sub ax, IN_VARY
    add ax, [in_lvl]
    mov bx, di
    shl bx, 1
    mul word [in_gval + bx]
    mov cx, 100
    div cx
    or ax, ax
    jnz .x
    inc ax
.x:
    mov dx, ax
    pop cx
    pop bx
    pop ax
    ret

; in_top - SI = in_ask or in_bid, AL = 1: the GREATEST against value first
; (PAYS), 0: the LEAST (SELLS) -> in_t0, in_t1 the two goods (0FFh none)
; in rrship.intel_goods' order (equal: the lower id first). Clobbers AX
; BX CX DX DI
in_top:
    mov [in_gt], al
    mov word [in_t0], 0FFFFh
    xor di, di
.g:
    mov bx, di
    shl bx, 1
    cmp word [si + bx], 0
    je .n
    mov al, [in_t0]             ; better than the first? it goes first
    call in_better
    jnc .s
    mov al, [in_t0]
    mov [in_t1], al
    mov ax, di
    mov [in_t0], al
    jmp short .n
.s:
    mov al, [in_t1]
    call in_better
    jnc .n
    mov ax, di
    mov [in_t1], al
.n:
    inc di
    cmp di, IN_NGOODS
    jb .g
    ret

; in_better - DI = a good, AL = a kept one (0FFh: none), SI its prices ->
; CF=1 DI's price against its value beats AL's (strictly). Clobbers AX BX
; CX DX
in_better:
    cmp al, 0FFh
    je .y
    xor ah, ah
    shl ax, 1
    mov bx, ax                  ; BX = j x 2
    mov cx, di
    shl cx, 1                   ; CX = i x 2
    push bx
    mov bx, cx
    mov ax, [si + bx]           ; A = price i x value j
    pop bx
    mul word [in_gval + bx]
    push ax
    mov ax, [si + bx]           ; B = price j x value i
    mov bx, cx
    mul word [in_gval + bx]
    pop cx
    cmp byte [in_gt], 0
    je .lt
    cmp ax, cx                  ; PAYS: A > B
    ret
.lt:
    cmp cx, ax                  ; SELLS: A < B
    ret
.y:
    stc
    ret
%endif

; --- the scratch (the including module's own) ---------------------------------
%ifndef IN_NOLEARN
in_dist:    times 32 db 0
in_place:   times 9 db 0        ; {PLACE}: the last node granted
in_k:       db 0
in_w:       db 0
in_rel:     db 0
in_arg:     db 0
in_min:     db 0
in_sk:      db 0                ; (22.14) a talk's site: its kind | 80h known
in_sn:      db 0                ; ...sites learned or made, and the first's
in_skd:     db 0                ; kind (the foot's word)
in_s1:      db 0                ; (in_slearn's the one)
%endif
%ifdef IN_MARKET
in_node:    db 0
in_mkt:     db 0
in_gt:      db 0
in_t0:      db 0
in_t1:      db 0
in_key:     dw 0
in_lvl:     dw 0
in_sseed:   dw 0
in_stseed:  dw 0
in_ask:     times IN_NGOODS dw 0
in_bid:     times IN_NGOODS dw 0
in_scnt:    times 12 db 0       ; (22.14) the INTEL page's sites by kind; the
                                ; beacon's candidates
%endif
