; =============================================================================
; os8088 - apps/regulus/rrtrade.inc - THE PRICE ENGINE (REGULUS-SPEC 28.14,
; wave C1): a good's ROLE at the docked station, its stock left, the units it
; takes before NOT BUYING, its ask and its bid - and the TRADE RECORDS that
; move them. Held ONCE, in SCR (slot M3), and far-called by STN through
; RRC_LSCR (3 rule 2: SCR is in THE MODULE BLOCK, resident whenever STN
; runs) - the shared-RAM plan's pattern (17.21.1, 12.7.13.1).
;
; It EQUALS tools/rrship.py's here_trade / here_market / here_sale /
; here_deal (t_regulus_stn: the docked market of every station of generated
; galaxies). HERE's economy is read off what the guest holds: the RUN block
; (the galaxy seed, HERE, home, the galaxy cache, the trade records) and the
; system record RRST_SYS - no other system is generated (RESELLS reads a
; neighbour's production off the cache: rrship.nb_produces).
;
; THE ROWS (SCR's verb 6 word, trx_jt; a row TR_ROW bytes), entered with DS
; = the CALLER (its rr_ctx at NVX_CTX, as SCR's), ES = STATE; the row sets
; DS = SCR out of the caller's link and gives the caller's back:
;   0 tr_xmkt  AL = the station's POI, BX = its price level, DI = a buffer of
;              TR_NG x TR_REC in the caller's segment -> each good's record:
;              db role, db stock left, db units it takes (TR_NOCAP none), db
;              the record's effective net (signed), dw ask (0 none), dw bid
;              for one more unit (0 none)
;   1 tr_xdeal AL = the POI, AH = the good's index, CX = units (+ sold to the
;              station, - bought from it): the record moved and stamped
;   2 tr_xsale AL = the POI, AH = the good's index, CL = units, BX = the
;              level -> AX = what they fetch, CL = the units it takes of them
; Every row clobbers AX BX CX DX SI DI; keeps BP, DS, ES.
; =============================================================================

TR_ROW      equ 17
    TR_TABLES                       ; (rrtrtab.inc: the goods, the roles' numbers)
tr_s_yards: db 'YARDS'              ; (19.18.12: a yard always keeps a market)

trx_jt:
%macro TR_XROW 1
    push ds
    mov ds, [NVX_CTX + RRC_LSCR + 4]
    pop word [tr_cds]
    call %1
    mov ds, [tr_cds]
    retf
%endmacro
    TR_XROW tr_xmkt
    TR_XROW tr_xdeal
    TR_XROW tr_xsale
%if ($ - trx_jt) != 3 * TR_ROW
 %error "rrtrade: a row is not TR_ROW bytes"
%endif

; tr_xmkt - row 0: HERE's economy, the station's market, copied to the
; caller's DS:DI
tr_xmkt:
    mov [tr_lvl], bx
    push di
    push ax
    call tr_here
    pop ax
    call tr_mkt
    pop di
    push es
    mov es, [tr_cds]
    mov si, tr_out
    mov cx, TR_NG * TR_REC / 2
    cld
    rep movsw
    pop es
    ret

; tr_xsale - row 2: q units of good AH sold to the station at POI AL, each at
; its bid (a DEMANDS bid falls a unit at a time), q held to what it takes
tr_xsale:
    mov [tr_lvl], bx
    push cx
    push ax
    call tr_here
    pop ax
    push ax
    call tr_mkt
    pop ax
    pop cx
    mov [tr_gi], ah
    mov bl, ah
    xor bh, bh
    mov ax, TR_REC
    mul bx
    mov si, ax
    add si, tr_out              ; SI = its record
    cmp cl, [si + 2]
    jbe .q
    mov cl, [si + 2]
.q:
    xor ax, ax
    cmp word [si + 6], ax
    jne .s
    xor cl, cl
.s:
    mov [tr_q], cl
    mov word [tr_sum], 0
    xor ch, ch
.l:
    cmp ch, [tr_q]
    jae .x
    mov al, [si + 3]            ; the need: max(0, net) + the units before it
    or al, al
    jns .n
    xor al, al
.n:
    add al, ch
    mov ah, [si]
    push cx
    call tr_bidp                ; AL = the bid's % for that unit
    call tr_price
    pop cx
    add [tr_sum], ax
    inc ch
    jmp short .l
.x:
    mov ax, [tr_sum]
    mov cl, [tr_q]
    ret

; tr_xdeal - row 1: the record of good AH at POI AL moved by CX units
; (rrship.here_deal: net := the effective net + CX, stamped now; new, the
; first free record, or - full - the OLDEST dropped)
tr_xdeal:
    push cx
    push ax
    call tr_here
    pop ax
    push ax
    call tr_mkt
    pop ax
    pop cx
    mov [tr_gi], ah
    mov dl, al
    mov bl, ah
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov al, [tr_out + bx + 3]   ; the effective net
    cbw
    add ax, cx
    cmp ax, 127
    jle .h
    mov ax, 127
.h:
    cmp ax, -128
    jge .l
    mov ax, -128
.l:
    mov dh, al                  ; DH = the net, DL = the POI
    call tr_find                ; SI -> its record, CF=1 none
    jnc .w
    mov si, RRST_RUN + RRRN_TRADE   ; the first free one
    mov cx, TR_RECN
.fr:
    test byte [es:si], RRTR_LIVE
    jz .w0
    add si, 4
    loop .fr
    mov si, RRST_RUN + RRRN_TRADE   ; FULL: the oldest dropped, the rest
    mov cx, (TR_RECN - 1) * 2   ; moved up (as the stations' records)
.mv:
    mov ax, [es:si + 4]
    mov [es:si], ax
    inc si
    inc si
    loop .mv
.w0:
    mov al, [tr_node]
    or al, RRTR_LIVE
    mov [es:si], al
    mov al, dl
    mov cl, 4
    shl al, cl
    or al, [tr_gi]
    mov [es:si + 1], al
.w:
    mov [es:si + 2], dh
    mov al, [es:RRST_RUN + RRRN_JUMPS]
    mov [es:si + 3], al
    ret

; tr_find - DL = a POI, [tr_gi] a good -> SI its record in STATE (CF=0), or
; CF=1 none. Keeps DX
tr_find:
    mov ah, dl
    mov cl, 4
    shl ah, cl
    or ah, [tr_gi]
    mov al, [tr_node]
    or al, RRTR_LIVE
    mov si, RRST_RUN + RRRN_TRADE
    mov cx, TR_RECN
.l:
    mov bl, [es:si]
    and bl, RRTR_LIVE | 1Fh
    cmp bl, al
    jne .n
    cmp [es:si + 1], ah
    je .y
.n:
    add si, 4
    loop .l
    stc
    ret
.y:
    clc
    ret

; --- the arithmetic: rrgal's LCG and mix --------------------------------------
; tr_lcg - AX = a seed -> AX the next (AH the draw). Clobbers DX
tr_lcg:
    mov dx, 25173
    mul dx
    add ax, 13849
    ret
; tr_mix - AX = a, DX = b -> AX = rrgal.mix(a, b). Clobbers DX
tr_mix:
    push ax
    xchg ax, dx
    mov dx, 40503
    mul dx
    pop dx
    xor ax, dx
    call tr_lcg
    call tr_lcg
    jmp tr_lcg

; tr_pick - (rrship._pick_from) DS:SI a list of indices, CL its length, AL
; d0, AH d1, DL not 0: two -> BX the picked indices' bits. Clobbers AX CX DX
tr_pick:
    xor bx, bx
    or cl, cl
    jz .x
    mov ch, ah
    mul cl
    mov al, ah                  ; k = d0 x L >> 8
    xor ah, ah
    push ax
    call .put
    pop ax
    or dl, dl
    jz .x
    cmp cl, 1
    jbe .x
    mov dh, al
    mov al, ch                  ; k2 = k + 1 + (d1 x (L - 1) >> 8), mod L
    dec cl
    mul cl
    inc cl
    mov al, ah
    add al, dh
    inc al
    cmp al, cl
    jb .p
    sub al, cl
.p:
    xor ah, ah
.put:
    push si
    push cx
    add si, ax
    mov cl, [si]
    mov ax, 1
    shl ax, cl
    or bx, ax
    pop cx
    pop si
.x:
    ret

; tr_list - BL = a faction, SI = tr_mko or tr_wno (the lists' offsets; the
; lists 8 bytes on) -> SI its list, CL its length (0FFh-ended). Clobbers AX
; BX CH
tr_list:
    xor bh, bh
    mov al, [si + bx]
    xor ah, ah
    add si, ax
    add si, 8
    xor cx, cx
.l:
    mov bx, si
    add bx, cx
    cmp byte [bx], 0FFh
    je .x
    inc cx
    jmp short .l
.x:
    ret

; tr_econ - (rrship.node_econ) AL = a node, AH = its primary -> BX the
; PRODUCES candidates' bits; tr_dd the DEMANDS draws (the count's, d0, d1) -
; six draws of mix(gseed ^ 'TR', node), taken whatever they decide. Clobbers
; AX CX DX SI
tr_econ:
    mov [tr_t0], ah
    xor ah, ah
    mov dx, ax
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    xor ax, TR_TRSALT
    call tr_mix
    mov si, tr_t0 + 1           ; the count's draw, p0, p1, then tr_dd's
    mov cx, 6
.d:
    push cx
    call tr_lcg
    pop cx
    mov [si], ah
    inc si
    cmp si, tr_t0 + 4
    jne .n
    mov si, tr_dd
.n:
    loop .d
    mov bl, [tr_t0]             ; the primary's MAKES
    mov si, tr_mko
    call tr_list
    mov al, [tr_t0 + 2]         ; p0
    mov ah, [tr_t0 + 3]         ; p1
    mov dl, [tr_t0 + 1]
    and dl, 80h                 ; (two when the count's draw >= 128)
    jmp tr_pick

; tr_bit - AL = a good's index -> AX its bit. Clobbers CL
tr_bit:
    mov cl, al
    mov ax, 1
    shl ax, cl
    ret

; tr_nrec - AL = a node -> SI its cache record's offset in STATE, DL its
; byte 2 (tier | sec2 << 4), DH its byte 3 (primary | sec1 << 3)
tr_nrec:
    xor ah, ah
    mov si, ax
    shl si, 1
    shl si, 1
    shl si, 1
    add si, RRST_RUN + RRRN_NODES
    mov dx, [es:si + 2]
    ret

; tr_fban - AL = a faction -> AX the goods it bans (bits). Keeps the rest
tr_fban:
    push bx
    mov bl, al
    and bx, 7
    shl bx, 1
    mov ax, [tr_fbmk + bx]
    pop bx
    ret

; tr_yard - BL = a station's POI -> ZF=1 its name is a YARD's. Keeps BX DI
tr_yard:
    push di
    push bx
    mov al, [es:RRST_SYS + 3]   ; past the POIs, zones and tables
    mov ah, 16
    mul ah
    mov di, ax
    mov al, [es:RRST_SYS + 4]
    mov ah, 8
    mul ah
    add di, ax
    mov al, [es:RRST_SYS + 5]
    mov ah, 16
    mul ah
    add di, ax
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add di, bx
    add di, RRST_SYS + 16
    xor bx, bx
.c:
    mov al, [es:di + bx]
    cmp al, [tr_s_yards + bx]
    jne .x
    inc bx
    cmp bx, 5
    jb .c
.x:
    pop bx
    pop di
    ret

; =============================================================================
; tr_here - HERE's ECONOMY (rrship.here_trade): its law, its first three
; stations (POI, faction, kind, seed, market, back room), the goods it may
; sell openly, PRODUCES, RESELLS and DEMANDS as bits of the thirteen. ES =
; STATE. Clobbers AX BX CX DX SI DI
; =============================================================================
tr_here:
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov [tr_node], al
    call tr_nrec                ; DL = b2, DH = b3
    mov bl, dh
    and bl, 7
    mov [tr_prim], bl
    xor bh, bh
    mov cl, [tr_law + bx]       ; LAW (28.11.4): FAC_LAW[primary], + 1 with
    mov al, dh                  ; THE FEDS a secondary, - 1 at tier <= 1
    shr al, 1
    shr al, 1
    shr al, 1
    and al, 7
    cmp al, TR_FED
    je .fd
    mov al, dl
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    and al, 7
    cmp al, TR_FED
    jne .nf
.fd:
    inc cx
.nf:
    mov al, dl
    and al, 7
    cmp al, 1
    ja .t
    dec cl
    jns .t
    xor cl, cl
.t:
    cmp cl, 3
    jbe .lw
    mov cl, 3
.lw:
    mov [tr_lw], cl
    xor ax, ax                  ; THE STATIONS: the record's first three
    mov [tr_nst], al
    mov [tr_smkt], ax           ; (and tr_sbk)
    xor bx, bx
.s:
    cmp bl, [es:RRST_SYS + 3]
    jb .s1
    jmp .se
.s1:
    cmp byte [tr_nst], 3
    jb .s2
    jmp .se
.s2:
    mov si, bx
    mov cl, 4
    shl si, cl
    add si, RRST_SYS + 16
    cmp byte [es:si + 5], TR_KSTATION
    je .s3
    jmp .sn
.s3:
    mov cl, [tr_nst]
    xor ch, ch
    mov di, cx                  ; DI = k
    mov [tr_spoi + di], bl
    mov al, [es:si + 10]
    mov [tr_sfac + di], al
    mov al, [es:si + 8]         ; its KIND by its model (rrship.MODEL_KIND,
    xor ah, ah                  ; rrfacts' FA_KINDS)
    sub al, 22
    cmp al, 4
    jae .k
    mov cl, al
    shl cl, 1
    mov ah, 0DAh
    shr ah, cl
    and ah, 3
.k:
    mov [tr_skind + di], ah
    push bx
    mov dx, bx                  ; its SEED: mix(sysseed, poi)
    mov ax, [es:RRST_SYS + 10]
    call tr_mix
    shl di, 1
    mov [tr_sseed + di], ax
    shr di, 1
    mov cx, 4                   ; its MARKET: station_rec's fourth draw under
.dr:                            ; its odds, the home's first, a YARD
    push cx
    call tr_lcg
    pop cx
    loop .dr
    pop bx
    cmp ah, TR_ODMKT
    jb .mk
    mov al, [tr_node]
    or di, di
    jnz .y
    cmp al, [es:RRST_RUN + RRRN_GAL + 1]
    je .mk
.y:
    call tr_yard
    jne .bk
.mk:
    mov cx, di
    mov al, 1
    shl al, cl
    or [tr_smkt], al
.bk:
    mov al, [tr_sfac + di]      ; its BACK ROOM (28.11.3): a faction that
    call tr_fban                ; bans something, hi(mix(gseed ^ 'BR', node
    or ax, ax                   ; << 2 | k)) under BR_ODDS[law] + BR_FAC
    jz .nb
    push bx
    mov dl, [tr_node]
    xor dh, dh
    shl dx, 1
    shl dx, 1
    or dx, di
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    xor ax, TR_BRSALT
    call tr_mix
    mov cl, ah
    xor ch, ch                  ; CX = the draw
    mov bl, [tr_lw]
    xor bh, bh
    mov dl, [tr_bro + bx]
    xor dh, dh
    mov bl, [tr_sfac + di]
    and bl, 7
    mov al, [tr_brf + bx]
    cbw
    add ax, dx                  ; AX = the odds
    pop bx
    cmp cx, ax
    jge .nb
    mov cx, di
    mov al, 1
    shl al, cl
    or [tr_sbk], al
.nb:
    inc byte [tr_nst]
.sn:
    inc bx
    jmp .s
.se:
    xor dx, dx                  ; WHAT IT MAY SELL OPENLY (_legal_here): a
    xor di, di                  ; legal market station; no back room buying
    xor bx, bx                  ; it (28.11.3 rules 1, 3)
.lg:
    cmp bl, [tr_nst]
    jae .lx
    mov al, [tr_sfac + bx]
    call tr_fban
    mov cl, bl
    mov ch, 1
    shl ch, cl
    test [tr_smkt], ch
    jz .lb
    push ax
    not ax
    or dx, ax
    pop ax
.lb:
    test [tr_sbk], ch
    jz .ln
    or di, ax
.ln:
    inc bx
    jmp short .lg
.lx:
    not di
    and dx, di
    and dx, TR_GMASK
    mov [tr_legal], dx
    xor di, di                  ; RESELLS' source: the neighbours' production
    xor bx, bx                  ; off the cache (rrship.nb_produces)
.nbl:
    push bx
    push di
    mov al, [tr_node]
    call tr_nrec
    pop di
    pop bx
    push bx
    mov al, [es:si + bx + 4]
    cmp al, 0FFh
    je .nbn
    push di
    call tr_nrec                ; DH = its b3
    and dh, 7
    mov ah, dh
    push ax
    call tr_econ                ; BX = its candidates
    pop ax
    mov al, ah
    call tr_fban
    not ax
    and bx, ax
    pop di
    or di, bx
.nbn:
    pop bx
    inc bx
    cmp bx, 4
    jb .nbl
    push di
    mov al, [tr_node]           ; PRODUCES: its own candidates it may sell
    mov ah, [tr_prim]
    call tr_econ
    and bx, [tr_legal]
    mov [tr_prod], bx
    pop di                      ; RESELLS: what they make and it does not
    not bx
    and di, bx
    and di, [tr_legal]
    mov [tr_res], di
    xor bx, bx                  ; DEMANDS: its primary's WANTS less both,
    mov [tr_dem], bx            ; two draws (a node with a market)
    cmp [tr_smkt], bl
    je .x
    or di, [tr_prod]
    mov bl, [tr_prim]
    mov si, tr_wno
    call tr_list
    mov bx, tr_wl
.w:
    or cl, cl
    jz .wx
    mov al, [si]
    inc si
    dec cl
    push cx
    call tr_bit
    pop cx
    test di, ax
    jnz .w
    mov al, [si - 1]
    mov [bx], al
    inc bx
    jmp short .w
.wx:
    mov cx, bx
    sub cx, tr_wl
    mov si, tr_wl
    mov al, [tr_dd + 1]
    mov ah, [tr_dd + 2]
    mov dl, [tr_dd]
    and dl, 80h
    call tr_pick
    mov [tr_dem], bx
.x:
    ret

; =============================================================================
; tr_mkt - THE STATION'S MARKET (rrship.here_market), after tr_here: AL = its
; POI, [tr_lvl] its level -> tr_out, TR_NG records of TR_REC (all 0: not a
; station of the three, or no market). Clobbers AX BX CX DX SI DI
; =============================================================================
tr_mkt:
    push ax
    mov di, tr_out
    mov cx, TR_NG * TR_REC / 2
    push es
    push ds
    pop es
    xor ax, ax
    cld
    rep stosw
    pop es
    pop ax
    xor bx, bx
.f:
    cmp bl, [tr_nst]
    jae .x
    cmp al, [tr_spoi + bx]
    je .k
    inc bx
    jmp short .f
.x:
    ret
.k:
    mov [tr_ks], bl
    mov cl, bl
    mov al, 1
    shl al, cl
    test [tr_smkt], al          ; (a station without a market: nothing)
    jz .x
    shl bx, 1
    mov ax, [tr_sseed + bx]
    mov [tr_seed], ax
    mov byte [tr_gi], 0
.g:
    call tr_good
    inc byte [tr_gi]
    cmp byte [tr_gi], TR_NG
    jb .g
    ret

; tr_legk - BL = a station k, [tr_gi] a good -> ZF=0 it deals in it openly
; (a market, its faction not banning it). Clobbers AX CL
tr_legk:
    mov cl, bl
    mov al, 1
    shl al, cl
    test [tr_smkt], al
    jz .x
    mov al, [tr_sfac + bx]
    call tr_fban
    push ax
    mov al, [tr_gi]
    call tr_bit
    pop cx
    test ax, cx
    jnz .n
    or al, 1                    ; (ZF=0)
    ret
.n:
    xor al, al                  ; (ZF=1)
.x:
    ret

; tr_good - [tr_gi]'s record at station [tr_ks] into tr_out (rrship._roles
; and here_market: the role, the stock left, the units it takes, the net,
; the ask, the bid)
tr_good:
    mov bl, [tr_ks]
    xor bh, bh
    call tr_legk
    jnz .lg
    ret                         ; (banned here, or no market: all 0)
.lg:
    mov byte [tr_role], R_T     ; TRADES, the default (28.1.2) - unless the
    mov al, [tr_gi]             ; node's role is this station's
    call tr_bit
    mov dl, R_P
    test ax, [tr_prod]
    jnz .nr
    mov dl, R_R
    test ax, [tr_res]
    jnz .nr
    mov dl, R_D
    test ax, [tr_dem]
    jnz .nr
    jmp .rd
.nr:
    mov [tr_nrole], dl          ; THE ROLE'S STATION: the first legal one whose
    mov byte [tr_nlg], 0        ; KIND fits (DEMANDS a PORT, PRODUCES its
    xor bx, bx                  ; KIND_MAKES), else legal[mix(sysseed, item)
.fk:                            ; mod n]
    cmp bl, [tr_nst]
    jae .nf
    call tr_legk
    jz .fn
    mov al, [tr_nlg]
    mov si, ax
    and si, 0FFh
    mov [tr_lgl + si], bl
    inc byte [tr_nlg]
    mov al, [tr_skind + bx]
    cmp byte [tr_nrole], R_D
    jne .fp
    cmp al, TR_PORT
    je .hit
    jmp short .fn
.fp:
    cmp byte [tr_nrole], R_P
    jne .fn
    mov si, ax
    and si, 3
    shl si, 1
    mov cx, [tr_kmk + si]
    mov al, [tr_gi]
    push cx
    call tr_bit
    pop cx
    test ax, cx
    jnz .hit
.fn:
    inc bx
    jmp short .fk
.nf:
    mov bl, [tr_gi]             ; none fits: legal[mix(sysseed, item) mod n]
    xor bh, bh
    mov dl, [tr_item + bx]
    xor dh, dh
    mov ax, [es:RRST_SYS + 10]
    call tr_mix
    xor dx, dx
    mov bl, [tr_nlg]
    xor bh, bh
    div bx
    mov bx, dx
    mov bl, [tr_lgl + bx]
.hit:
    cmp bl, [tr_ks]
    jne .rd
    mov al, [tr_nrole]
    mov [tr_role], al
.rd:
    mov al, [tr_role]           ; THE STOCK: PRODUCES STOCK_P + (mix(seed,
    xor dl, dl                  ; item) & 7), RESELLS STOCK_R, TRADES STOCK_T
    mov dh, TR_NOCAP            ; (contraband STOCK_C, a demanded good 0);
    cmp al, R_P                 ; THE CAP: TRADES CAP_T, DEMANDS CAP_D
    jne .r1
    mov bl, [tr_gi]
    xor bh, bh
    mov dl, [tr_item + bx]
    xor dh, dh
    mov ax, [tr_seed]
    call tr_mix
    mov dl, al
    and dl, TR_SPX
    add dl, TR_SP
    mov dh, TR_NOCAP
    jmp short .rs
.r1:
    cmp al, R_R
    jne .r2
    mov dl, TR_SR
    jmp short .rs
.r2:
    cmp al, R_T
    jne .r3
    mov dh, TR_CAPT
    mov al, [tr_gi]
    call tr_bit
    test ax, TR_CMASK           ; (contraband: banned by someone)
    mov dl, TR_SC
    jnz .rs
    test ax, [tr_dem]
    mov dl, 0
    jnz .rs
    mov dl, TR_ST
    jmp short .rs
.r3:
    mov dh, TR_CAPD             ; (DEMANDS: no stock)
.rs:
    mov [tr_stk], dx            ; (tr_stk the stock, tr_stk + 1 the cap)
    mov dl, [tr_ks]             ; THE RECORD's effective net: moved towards
    xor dh, dh                  ; 0 by the renew (sold) or the restock
    mov bl, dl                  ; (bought) a lane since its stamp
    mov dl, [tr_spoi + bx]
    call tr_find
    mov ax, 0
    jc .ne
    mov al, [es:RRST_RUN + RRRN_JUMPS]
    sub al, [es:si + 3]
    mov cl, al                  ; CL = the lanes since (mod 256)
    mov al, [es:si + 2]
    cbw
    or ax, ax
    jz .ne
    js .ng
    push ax
    mov al, TR_RENEW
    mul cl
    mov dx, ax
    pop ax
    sub ax, dx
    jns .ne
    xor ax, ax
    jmp short .ne
.ng:
    push ax
    mov bl, [tr_role]
    xor bh, bh
    mov al, [tr_rst + bx]
    mul cl
    mov dx, ax
    pop ax
    add ax, dx
    js .ne
    xor ax, ax
.ne:
    mov bl, [tr_gi]             ; THE OUT RECORD
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    lea di, [tr_out + bx]
    mov cl, [tr_role]
    mov [di], cl
    mov [di + 3], al            ; the net
    mov dl, [tr_stk]            ; the stock left: STOCK + min(0, net)
    or dl, dl
    jz .sk
    or al, al
    jns .sk
    add dl, al
    jns .sk
    xor dl, dl
.sk:
    mov [di + 1], dl
    xor ah, ah                  ; the need: max(0, net)
    or al, al
    jns .nd
    xor al, al
.nd:
    mov [tr_need], al
    mov dh, [tr_stk + 1]        ; the units it takes: CAP - need
    cmp dh, TR_NOCAP
    je .ck
    sub dh, al
    jae .ck
    xor dh, dh
.ck:
    mov [di + 2], dh
    or dl, dl                   ; THE ASK: the role's, with stock left
    jz .bd
    mov bl, [tr_role]
    xor bh, bh
    mov al, [tr_ask + bx]
    push di
    call tr_price
    pop di
    mov [di + 4], ax
.bd:
    cmp byte [di + 2], 0        ; THE BID: the role's, while it takes any
    je .x
    mov al, [tr_need]
    mov ah, [tr_role]
    call tr_bidp
    push di
    call tr_price
    pop di
    mov [di + 6], ax
.x:
    ret

; tr_bidp - AH = a role, AL = the need spent -> AL the bid's % of VALUE (a
; DEMANDS bid 125 less 5 a unit, to 90). Keeps the rest but BX
tr_bidp:
    mov bl, ah
    xor bh, bh
    cmp ah, R_D
    mov ah, [tr_bid + bx]
    jne .x
    push dx
    mov dl, TR_DFALL
    mul dl
    pop dx
    or ah, ah
    jnz .f
    mov ah, TR_BIDD
    sub ah, al
    jc .f
    cmp ah, TR_DFLOOR
    jae .x
.f:
    mov ah, TR_DFLOOR
.x:
    mov al, ah
    ret

; tr_price - AL = a % of VALUE (0: none) -> AX the price of good [tr_gi] at
; station seed [tr_seed], level [tr_lvl]: max(1, VALUE x % x (level +
; vary_g's draw) / 10,000) (rrship.role_price). Clobbers BX CX DX DI
tr_price:
    xor ah, ah
    or al, al
    jz .x
    mov cx, ax
    mov bl, [tr_gi]
    xor bh, bh
    mov di, bx
    shl bx, 1
    mov ax, [tr_val + bx]
    mul cx
    push ax                     ; VALUE x %
    mov al, [tr_item + di]      ; vary_g: one LCG step of seed ^ item x 40503
    xor ah, ah
    mov dx, 40503
    mul dx
    xor ax, [tr_seed]
    call tr_lcg
    mov al, ah
    mov ah, 2 * TR_VARY + 1
    mul ah
    mov al, ah
    xor ah, ah
    sub ax, TR_VARY
    add ax, [tr_lvl]
    mov cx, ax
    pop ax
    mul cx
    mov cx, 10000
    div cx
    or ax, ax
    jnz .x
    inc ax
.x:
    ret
