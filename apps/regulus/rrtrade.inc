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
; system record RRST_SYS - no other system is generated (28.18: each market
; station and each settled planet makes ITS OWN good - tr_smake, tr_ppick;
; the settled planets' goods off RRRN_MPLAN, the stations beside one off
; RRRN_MNEAR, a BACKWARD neighbour's goods off its stamps - tr_back; NAV
; stamps them all, rrfacts.inc).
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
;   3 tr_xcon  (28.11.5, C1) AL = a faction (the scanner's; 0 none), AH = a
;              good's index (0FFh none), DL = a POI, DI = a buffer of 16
;              bytes in the caller's segment -> THE FIND (its
;              hidden cell the ship's PRIESTHOLE's, skipped) and HERE's law
;              and back rooms: dd the cells found (bit c), dw the units, dw
;              the fine, db the LAW, db the back rooms (bit k), db the
;              stations (0..3), 3 db their POIs (k order), db the hidden
;              cell (0FFh none), db the (POI, good)'s record's effective
;              net (a back room's need)
; (28.12.3, C1) A POI | 80h in rows 0-2 is a SETTLED PLANET's: its SURFACE
; MARKET (rrship.here_surface) - its own good when made (28.18), the one
; good it wants - its records keyed by the planet's POI.
; Every row clobbers AX BX CX DX SI DI; keeps BP, DS, ES.
;   4 in_sent  (size pass) rrintel.inc's, for STN: at trx_jt + 4 TR_ROW, a
;              STATE row (`call in_sent / retf`: DS and ES the caller's, ES =
;              STATE), its contract in_sent's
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
    TR_XROW tr_xcon
%if ($ - trx_jt) != 4 * TR_ROW
 %error "rrtrade: a row is not TR_ROW bytes"
%endif
    call in_sent                    ; 4 (size pass): in_sent for STN, a STATE
    retf                            ; row (DS, ES the caller's: ES = STATE)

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

; tr_xcon - row 3 (28.11.5): THE FIND for faction AL, HERE's law and back
; rooms, copied to the caller's DS:DI
tr_xcon:
    push di
    push ax
    push dx
    call tr_here
    call tr_hcell
    mov ah, al
    pop dx
    pop bx
    push bx
    push dx
    mov al, bl
    call tr_cfind
    pop dx
    pop ax
    mov byte [tr_ceff], 0       ; THE RECORD of (POI DL, good AH): its
    cmp ah, 0FFh                ; effective net (a back room's NEED: its
    je .nr                      ; renew, no restock)
    mov [tr_gi], ah
    xor ah, ah
    call tr_eff
    mov [tr_ceff], al
.nr:
    pop di
    push es
    mov es, [tr_cds]
    cld
    mov si, tr_cfc              ; the cells, the units, the fine
    mov cx, 4
    rep movsw
    mov al, [tr_lw]
    stosb
    mov al, [tr_sbk]
    stosb
    mov si, tr_nst              ; the stations, their POIs
    movsw
    movsw
    mov al, [tr_hc]
    stosb
    mov al, [tr_ceff]
    stosb
    pop es
    ret

; tr_hcell - (28.11.9) -> AL the PRIESTHOLE's hidden cell while one flies
; (rrship.hidden_of: a slot's utility, 0 the class's stock), else 0FFh. ES
; = STATE. Clobbers BX
tr_hcell:
    mov bl, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    and bx, 7
    push bx
    shl bx, 1
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_UTIL]
    or al, al
    jnz .a
    mov al, [tr_cut + bx]
.a:
    cmp al, TR_PRH
    je .y
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_UTIL + 1]
    or al, al
    jnz .b
    mov al, [tr_cut + bx + 1]
.b:
    cmp al, TR_PRH
    je .y
    pop bx
    mov al, 0FFh
    ret
.y:
    pop bx
    mov al, [tr_hid + bx]
    ret

; tr_cfind - (rrship.contra_find) AL = a faction, AH = the hidden cell
; (0FFh none), after tr_here (its LAW) -> tr_cfc the cells holding a good
; it bans but the hidden one, tr_cfu their units, tr_cff the FINE:
; round_up_10(their VALUE x FINE_PCT[max(law, 1)] / 100), at most
; TR_FINEMAX. ES = STATE. Clobbers AX BX CX DX SI DI
tr_cfind:
    mov [tr_hc], ah
    call tr_fban
    mov [tr_cbm], ax
    xor ax, ax
    mov di, tr_cfc              ; (the cells, the units, the fine, the sum:
    mov cx, 6                   ; contiguous)
.z:
    mov [di], ax
    inc di
    inc di
    loop .z
    xor si, si                  ; SI = the cell x 2
.c:
    mov ax, si
    shr ax, 1
    cmp al, [tr_hc]
    je .n
    mov dx, [es:RRST_RUN + RRRN_HOLD + si]  ; DL the item, DH the units
    or dh, dh
    jz .n
    xor bx, bx                  ; its good's index
.g:
    cmp [tr_item + bx], dl
    je .gf
    inc bx
    cmp bx, TR_NG
    jb .g
    jmp short .n
.gf:
    mov cl, bl
    mov ax, 1
    shl ax, cl
    test ax, [tr_cbm]
    jz .n
    mov cx, si                  ; FOUND: its bit
    shr cx, 1
    mov ax, 1
    xor di, di
    jcxz .b1
.b0:
    shl ax, 1
    rcl di, 1
    loop .b0
.b1:
    or [tr_cfc], ax
    or [tr_cfc + 2], di
    mov al, dh
    xor ah, ah
    add [tr_cfu], ax
    shl bx, 1
    mul word [tr_val + bx]      ; DX:AX the units' VALUE
    add [tr_csum], ax
    adc [tr_csum + 2], dx
.n:
    inc si
    inc si
    cmp si, 64
    jb .c
    cmp word [tr_cfu], 0
    je .x
    mov bl, [tr_lw]             ; THE FINE
    xor bh, bh
    mov cl, [tr_fine + bx]
    xor ch, ch
    mov ax, [tr_csum + 2]
    mul cx
    mov bx, ax                  ; (the high word's product's low word)
    mov ax, [tr_csum]
    mul cx
    add dx, bx                  ; DX:AX = the sum x %
    mov cx, 100
    mov bx, ax
    mov ax, dx
    xor dx, dx
    div cx
    or ax, ax                   ; (a quotient past a word: the most)
    jnz .mx
    mov ax, bx
    div cx
    cmp ax, TR_FINEMAX - 9
    jae .mx
    add ax, 9
    xor dx, dx
    mov cx, 10
    div cx
    mul cx
    jmp short .f
.mx:
    mov ax, TR_FINEMAX
.f:
    mov [tr_cff], ax
.x:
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
    mov [tr_sum], ax           ; (AX = 0)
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
    and dl, 0Fh                 ; (a settled planet's POI | 80h: its POI)
    mov bl, ah
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov bl, [tr_out + bx]       ; THE EFFECTIVE NET (tr_eff: a back room's
    mov ah, [tr_rst + bx]       ; banned good's too, which the market leaves
    test al, 80h                ; 0), the role's restock - a settled
    jz .rr                      ; planet's TR_SFRS
    mov ah, TR_SFRS
.rr:
    push cx
    push dx
    call tr_eff
    pop dx
    pop cx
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

; tr_pop - AX = a mask -> CL its bits set. Clobbers AX
tr_pop:
    xor cl, cl
.l:
    shr ax, 1
    adc cl, 0
    or ax, ax
    jnz .l
    ret

; tr_nth - DX = a mask, CL = n -> AX the n-th (from 0) bit it sets, BL that
; bit's index (AX 0: fewer). Clobbers CL
tr_nth:
    mov ax, 1
    xor bl, bl
.q:
    test dx, ax
    jz .n
    or cl, cl
    jz .x
    dec cl
.n:
    inc bl
    shl ax, 1
    jnz .q
.x:
    ret

; tr_sel - (28.18, rrship.mk_pick) AX = a mask of goods, DL = a draw -> AL
; the ((draw x n) >> 8)-th good it holds, in index order (0FFh: none).
; Clobbers AX BX CX DX
tr_sel:
    mov ch, dl
    mov dx, ax
    call tr_pop
    mov al, 0FFh
    or cl, cl
    jz .x
    mov al, ch
    mul cl
    mov cl, ah
    call tr_nth
    mov al, bl
.x:
    ret

; tr_mkh - AX = a producer's seed -> DL = hi(mix(seed, 'MK')), its pick's
; draw (28.18.1). Clobbers AX DX
tr_mkh:
    mov dx, TR_MKSALT
    call tr_mix
    mov dl, ah
    ret

; tr_mpick - (rrship._pick_from on a list in index order) AX = a mask of
; goods, tr_dd the draws (the count's - two from TR_DD2, three from TR_DD3
; (28.19: node_d 3) - d0, d1) -> BX the picked goods' bits; the third the
; one after the second, cyclic, past the first. Clobbers AX CX DX SI
tr_mpick:
    mov dx, ax
    call tr_pop
    xor si, si
    or cl, cl
    jz .x
    mov ch, cl                  ; CH = L
    mov al, [tr_dd + 1]         ; k = d0 x L >> 8
    mul ch
    mov cl, ah
    mov bh, cl
    call tr_nth
    or si, ax
    cmp byte [tr_dd], TR_DD2
    jb .x
    cmp ch, 1
    jbe .x
    mov al, [tr_dd + 2]         ; k2 = k + 1 + (d1 x (L - 1) >> 8), mod L
    dec ch
    mul ch
    inc ch
    mov cl, ah
    add cl, bh
    inc cl
    cmp cl, ch
    jb .p
    sub cl, ch
.p:
    push cx                     ; (CL = k2, CH = L)
    call tr_nth
    or si, ax
    pop cx
    cmp byte [tr_dd], TR_DD3    ; (28.19) the THIRD want: k3 = k2 + 1, mod
    jb .x                       ; L, past k (BH)
    cmp ch, 2
    jbe .x
    inc cl
    cmp cl, ch
    jb .q
    xor cl, cl
.q:
    cmp cl, bh
    jne .r
    inc cl
    cmp cl, ch
    jb .r
    xor cl, cl
.r:
    call tr_nth
    or si, ax
.x:
    mov bx, si
    ret

; tr_ndraw - (rrship.node_dd) AL = a node -> tr_dd: DEMANDS' draws (the
; count's, d0, d1), the 4th to 6th of mix(gseed ^ 'TR', node) - the first
; three (28.3's PRODUCES, retired by 28.18) taken and dropped. Clobbers AX
; CX DX SI
tr_ndraw:
    xor ah, ah
    mov dx, ax
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    xor ax, TR_TRSALT
    call tr_mix
    mov cx, 3
.s:
    call tr_lcg
    loop .s
    mov si, tr_dd
    mov cl, 3
.d:
    call tr_lcg
    mov [si], ah
    inc si
    loop .d
    ret

; tr_bit - AL = a good's index -> AX its bit. Clobbers CL
tr_bit:
    mov cl, al
    mov ax, 1
    shl ax, cl
    ret

; tr_hd - AL = a node: its node, primary and LAW (tr_nlaw), no stations yet
tr_hd:
    mov [tr_node], al
    call tr_nrec                ; DL = b2, DH = b3
    mov bl, dh
    and bl, 7
    mov [tr_prim], bl
    call tr_nlaw
    mov [tr_lw], cl
    xor ax, ax
    mov [tr_nst], al
    mov [tr_smkt], ax           ; (and tr_sbk)
    ret

; tr_bk - DI = a station k: (28.11.3) its BACK ROOM's bit in tr_sbk - a
; faction that bans something, hi(mix(gseed ^ 'BR', node << 2 | k)) under
; BR_ODDS[law] + BR_FAC. Keeps BX DI
tr_bk:
    mov al, [tr_sfac + di]      ; its BACK ROOM (28.11.3): a faction that
    call tr_fban                ; bans something, hi(mix(gseed ^ 'BR', node
    or ax, ax                   ; << 2 | k)) under BR_ODDS[law] + BR_FAC
    jz .x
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
    jge .x
    mov cx, di
    mov al, 1
    shl al, cl
    or [tr_sbk], al
.x:
    ret

; tr_key - (28.7, C2) a KEYED node's ECONOMY (rrship.key_trade), AL = the
; node, its market key valid: tr_here's from the MARKET KEY and the KINDS
; byte alone (21.15.4, 28.6) - station k's POI the key's nibble k (the
; first 0 ends them), its faction the primary's or (k > 0) the secondary
; sec[k - 1]'s when mix(sseed, 5300h + k - 1) & SEC_STATION (rrship.
; station_faction), its kind run_mkind's, its seed mix(sseed, POI), its
; market station_rec's draw, the home's first, a YARD's key bit; sseed
; mix(gseed, node); the BACKWARD neighbours' goods first (tr_back, 28.18.4).
; ES = STATE. Clobbers AX BX CX DX SI DI
tr_key:
    push ax
    call tr_back
    pop ax
    call tr_hd
    call tr_kdec
    jmp tr_tail

; tr_kdec - (rrship.stamp_stations) after tr_hd: node [tr_node]'s stations
; off its MARKET KEY and the KINDS byte (tr_key's decode; tr_back's for a
; neighbour). ES = STATE. Clobbers AX BX CX DX SI DI
tr_kdec:
    mov bl, [tr_node]
    xor bh, bh
    mov dx, bx
    shl bx, 1
    mov ax, [es:RRST_RUN + RRRN_MKEY + bx]
    mov [tr_kkey], ax
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    call tr_mix
    mov [tr_sys], ax
    xor di, di                  ; DI = k
.s:
    mov cx, di
    shl cl, 1
    shl cl, 1
    mov bx, [tr_kkey]
    shr bx, cl
    and bx, 0Fh
    jz .se
    mov [tr_spoi + di], bl
    mov al, [tr_node]           ; ITS FACTION
    call tr_nrec
    mov al, dh
    and al, 7                   ; (the primary's)
    or di, di
    jz .f
    mov cl, dh                  ; the secondaries: sec1, sec2 (those not 0)
    shr cl, 1
    shr cl, 1
    shr cl, 1
    and cl, 7
    mov ch, dl
    shr ch, 1
    shr ch, 1
    shr ch, 1
    shr ch, 1
    and ch, 7
    or cl, cl
    jnz .s2
    mov cl, ch
    mov ch, 0
.s2:
    cmp di, 1                   ; sec[k - 1]
    je .s1
    mov cl, ch
.s1:
    or cl, cl
    jz .f
    push ax
    push cx
    lea dx, [di + TR_SECSALT - 1]
    mov ax, [tr_sys]
    call tr_mix
    test ax, TR_SECST
    pop cx
    pop ax
    jz .f
    mov al, cl
.f:
    mov [tr_sfac + di], al
    mov bl, [tr_node]           ; ITS KIND (run_mkind's two bits)
    xor bh, bh
    mov al, [es:RRST_RUN + RRRN_MKIND + bx]
    mov cx, di
    shl cl, 1
    shr al, cl
    and al, 3
    mov [tr_skind + di], al
    mov dl, [tr_spoi + di]      ; ITS SEED and MARKET
    xor dh, dh
    mov ax, [tr_sys]
    call tr_mix
    shl di, 1
    mov [tr_sseed + di], ax
    shr di, 1
    mov cx, 4
.dr:
    call tr_lcg
    loop .dr
    cmp ah, TR_ODMKT
    jb .mk
    mov al, [tr_node]
    or di, di
    jnz .y
    cmp al, [es:RRST_RUN + RRRN_GAL + 1]
    je .mk
.y:
    mov ax, 1000h               ; (a YARD's key bit)
    mov cx, di
    shl ax, cl
    test [tr_kkey], ax
    jz .bk
.mk:
    mov cx, di
    mov al, 1
    shl al, cl
    or [tr_smkt], al
.bk:
    call tr_bk
    inc byte [tr_nst]
    inc di
    cmp di, 3
    jb .s
.se:
    ret

; tr_back - (28.17.4, 28.18.4; rrship.cache_nbs) AL = a node -> tr_bkm the
; goods its BACKWARD neighbours make (a lower galaxy column: x & TR_GCMASK)
; - each one STAMPED (its market key valid; NAV owes the rest, 28.18.5):
; its stations off its key (tr_kdec) and their goods (tr_smake), its
; settled planets' off run_mplan. Overwrites the economy's state (call it
; first). ES = STATE. Clobbers AX BX CX DX SI DI
tr_back:
    mov [tr_bn], al
    xor ax, ax
    mov [tr_bkm], ax
    mov [tr_bx], al
.l:
    mov al, [tr_bn]
    call tr_nrec
    mov bl, [tr_bx]
    xor bh, bh
    mov cl, [es:si]             ; (the node's x)
    mov al, [es:si + bx + 4]
    cmp al, 0FFh
    je .n
    push ax
    call tr_nrec
    pop ax
    mov ch, [es:si]
    and cx, TR_GCMASK * 101h
    cmp ch, cl
    jae .n
    mov bl, al
    shl bx, 1
    test word [es:RRST_RUN + RRRN_MKEY + bx], RRMK_VALID
    jz .n
    push ax
    call tr_hd
    call tr_kdec
    pop ax
    call tr_plraw
    call tr_lgb
    call tr_smake
    or ax, [tr_praw]
    or [tr_bkm], ax
.n:
    inc byte [tr_bx]
    cmp byte [tr_bx], 4
    jb .l
    ret

; tr_plraw - AL = a node -> tr_praw: its settled planets' goods off
; run_mplan (bit j the goods' tr_plg[j]: rrship.stamp_planets). Clobbers AX
; BX CX DX SI
tr_plraw:
    mov bl, al
    xor bh, bh
    mov dl, [es:RRST_RUN + RRRN_MPLAN + bx]
    xor si, si
    xor bx, bx
.l:
    shr dl, 1
    jnc .n
    mov cl, [tr_plg + si]
    mov ax, 1
    shl ax, cl
    or bx, ax
.n:
    inc si
    cmp si, 7
    jb .l
    mov [tr_praw], bx
    ret

; tr_lgb - (rrship._legal_here, br_goods) after the stations: tr_legal the
; goods the node may sell openly (a legal market station; no back room
; buying it, 28.11.3 rules 1, 3), tr_brm the goods a back room buys.
; Clobbers AX BX CX DX DI
tr_lgb:
    xor dx, dx
    xor di, di
    xor bx, bx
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
    mov [tr_brm], di
    not di
    and dx, di
    and dx, TR_GMASK
    mov [tr_legal], dx
    ret

; tr_smake - (28.18.1, rrship._makes) after the stations, tr_brm and
; tr_praw: station k with a market makes ONE good - its list (tr_kmk by its
; kind; a plain station's faction's tr_fmk) less what its faction bans and
; what a back room buys (tr_brm), less what the settled planets and the
; stations before it make while another remains; tr_sel's pick on its seed
; (tr_mkh) -> tr_smk (0FFh none), AX the goods the stations make (bits).
; Clobbers AX BX CX DX SI DI
tr_smake:
    mov ax, [tr_praw]
    mov [tr_hav], ax
    xor di, di                  ; DI = the stations' goods
    xor si, si                  ; SI = k
.s:
    mov byte [tr_smk + si], 0FFh
    mov ax, si
    cmp al, [tr_nst]
    jae .n
    mov cl, al
    mov al, 1
    shl al, cl
    test [tr_smkt], al
    jz .n
    mov bl, [tr_skind + si]
    and bx, 3
    shl bx, 1
    mov dx, [tr_kmk + bx]
    or dx, dx
    jnz .l
    mov bl, [tr_sfac + si]
    and bx, 7
    shl bx, 1
    mov dx, [tr_fmk + bx]
.l:
    mov al, [tr_sfac + si]
    call tr_fban
    or ax, [tr_brm]
    not ax
    and dx, ax                  ; DX = its list, open here
    mov ax, [tr_hav]
    not ax
    and ax, dx                  ; ...less what is made already
    jnz .p
    mov ax, dx
.p:
    push ax
    mov bx, si
    shl bx, 1
    mov ax, [tr_sseed + bx]
    call tr_mkh
    pop ax
    call tr_sel
    mov [tr_smk + si], al
    cmp al, 0FFh
    je .n
    call tr_bit
    or [tr_hav], ax
    or di, ax
.n:
    inc si
    cmp si, 3
    jb .s
    mov ax, di
    ret

; tr_ppick - (28.18.1, rrship.planet_make) AX = a settled planet's seed
; (mix(sysseed, POI)), CL = 1 a WORLD (else a ROCK) -> AL its good's index:
; the class's goods (tr_plg: a ROCK's TR_NROCK, then a WORLD's) the
; ((hi(mix(seed, 'MK')) x n) >> 8)-th. Clobbers AX BX CX DX
tr_ppick:
    push cx
    call tr_mkh
    pop cx
    xor bx, bx
    mov al, TR_NROCK
    or cl, cl
    jz .r
    mov bl, TR_NROCK
    mov al, TR_NWORLD
.r:
    mul dl
    add bl, ah
    mov al, [tr_plg + bx]
    ret

; tr_kprices - (28.7's role_prices, C2) AL = a node with a valid market key
; -> its BASE prices by role, no trade record applied (the run learned of
; the market, not of its own effect on it): DS:DI TR_NG words the lowest
; ask among its market stations with stock, then TR_NG the highest bid (0:
; none), each at the tier's level; AL 1 a market priced. ES = STATE.
; Clobbers AX BX CX DX SI DI
tr_kprices:
    push di
    call tr_key
    pop di
    push ds
    pop es
    push di
    xor ax, ax
    mov cx, TR_NG * 2
    cld
    rep stosw
    pop di
    mov es, [rr_ctx + RRC_STATE]
    mov byte [tr_norec], 1
    mov al, [tr_node]           ; THE LEVEL: the tier's
    call tr_nrec
    and dl, 7
    mov bl, dl
    xor bh, bh
    mov al, [tr_tlvl + bx]
    xor ah, ah
    mov [tr_lvl], ax
    xor bx, bx                  ; BX = k
    xor cl, cl                  ; CL = 1: a market
.k:
    cmp bl, [tr_nst]
    jae .x
    push cx
    mov cl, bl
    mov al, 1
    shl al, cl
    pop cx
    test [tr_smkt], al
    jz .n
    mov cl, 1
    push bx
    push cx
    push di
    mov al, [tr_spoi + bx]
    call tr_mkt
    pop di
    pop cx
    mov si, tr_out
    xor bx, bx                  ; BX = the good x 2
.g:
    mov ax, [si + 4]            ; an ASK with stock: the lowest
    or ax, ax
    jz .b
    cmp byte [si + 1], 0
    je .b
    mov dx, [di + bx]
    or dx, dx
    jz .a
    cmp ax, dx
    jae .b
.a:
    mov [di + bx], ax
.b:
    mov ax, [si + 6]            ; a BID: the highest
    cmp ax, [di + bx + TR_NG * 2]
    jbe .c
    mov [di + bx + TR_NG * 2], ax
.c:
    add si, TR_REC
    inc bx
    inc bx
    cmp bx, TR_NG * 2
    jb .g
    pop bx
.n:
    inc bx
    jmp short .k
.x:
    mov byte [tr_norec], 0
    mov al, cl
    ret

; tr_nlaw - (28.11.4, rrship.law_level) DL = a node record's byte 2, DH its
; byte 3 -> CL its LAW 0..3: FAC_LAW[primary], + 1 with THE FEDS a
; secondary, - 1 at tier <= 1 (HERE's, and the galaxy scan's LAW word).
; Clobbers AX BX
tr_nlaw:
    mov bl, dh
    and bl, 7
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
; stations (POI, faction, kind, seed, market, back room) and their goods,
; the goods it may sell openly, PRODUCES, its planets' goods, DEMANDS and
; NEEDED as bits of the thirteen (28.18). ES = STATE. Clobbers AX BX CX DX
; SI DI
; =============================================================================
tr_here:
    mov al, [es:RRST_RUN + RRRN_NODE]
    push ax
    call tr_back                ; (28.18.4: first - it overwrites the state)
    pop ax
    call tr_hd
    mov ax, [es:RRST_SYS + 10]  ; (the system's seed)
    mov [tr_sys], ax
    xor bx, bx                  ; THE STATIONS: the record's first three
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
    mov ax, [tr_sys]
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
    call tr_bk
.nb:
    inc byte [tr_nst]
.sn:
    inc bx
    jmp .s
.se:
tr_tail:                        ; (tr_key's too: the economy from the stations)
    mov bl, [tr_node]           ; (28.17.5, 28.18.4) the stations beside a
    xor bh, bh                  ; settlement and its class (NAV's stamp,
    mov al, [es:RRST_RUN + RRRN_MNEAR + bx]     ; HERE's and a keyed node's)
    mov [tr_snear], al
    mov al, bl                  ; ITS SETTLED PLANETS' goods (raw)
    call tr_plraw
    call tr_lgb                 ; WHAT IT MAY SELL OPENLY, what a back room buys
    call tr_smake               ; THE STATIONS' GOODS (28.18.1)
    push ax
    mov al, [tr_prim]           ; THE PLANETS' made: the primary not banning
    call tr_fban                ; them, sold openly (rrship._made_ok)
    not ax
    and ax, [tr_praw]
    and ax, [tr_legal]
    mov [tr_pmd], ax
    pop bx
    or ax, bx
    mov [tr_prod], ax           ; PRODUCES: every producer's
    xor si, si                  ; MADE NEARBY: station k's settled planet (its
.nr:                            ; POI - 1, a WORLD at bit 3 + k), its good
    mov byte [tr_snrg + si], 0FFh   ; when made (tr_pmd)
    mov cx, si
    mov al, 1
    shl al, cl
    test [tr_snear], al
    jz .nn
    mov cl, 3
    shl al, cl
    and al, [tr_snear]
    push ax
    mov dl, [tr_spoi + si]
    dec dl
    xor dh, dh
    mov ax, [tr_sys]
    call tr_mix
    pop cx                      ; (CL: 0 a ROCK; the WORLD bit else)
    or cl, cl
    jz .pc
    mov cl, 1
.pc:
    call tr_ppick
    mov dl, al
    call tr_bit
    test ax, [tr_pmd]
    jz .nn
    mov [tr_snrg + si], dl
.nn:
    inc si
    cmp si, 3
    jb .nr
    mov al, [tr_node]           ; DEMANDS (28.18.3): what its BACKWARD
    call tr_ndraw               ; neighbours make and it does not (no
    xor bx, bx                  ; contraband) - else its primary's WANTS
    mov [tr_dem], bx            ; less PRODUCES - two draws (with a market)
    cmp [tr_smkt], bl
    je .x
    mov dx, [tr_prod]
    not dx
    mov ax, dx
    and ax, ~TR_CMASK & 0FFFFh
    and ax, [tr_bkm]
    jnz .pl
    mov bl, [tr_prim]
    and bx, 7
    shl bx, 1
    mov ax, [tr_fwm + bx]
    and ax, dx
.pl:
    call tr_mpick
    mov [tr_dem], bx
.x:
    mov ax, [tr_bkm]            ; (28.17.4) NEEDED: the DEMANDS no backward
    not ax                      ; neighbour makes
    and ax, [tr_dem]
    mov [tr_ndd], ax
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
    test al, 80h                ; (28.12.3) a settled planet's
    jnz tr_surf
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
    mov byte [tr_role], R_T     ; TRADES, the default (28.1.2) - unless this
    mov al, [tr_smk + bx]       ; station MAKES it (28.18: its own good)
    cmp al, [tr_gi]
    jne .nm
    mov byte [tr_role], R_P
    jmp .rd
.nm:
    mov al, [tr_gi]
    call tr_bit
    test ax, [tr_dem]
    jz .nn
    mov dl, R_D                 ; WANTED - or NEEDED (28.17.4)
    test ax, [tr_ndd]
    jz .nr
    inc dx                      ; (R_N = R_D + 1)
.nr:
    mov [tr_nrole], dl          ; THE ROLE'S STATION: the first legal PORT,
    mov byte [tr_nlg], 0        ; else legal[mix(sysseed, item) mod n]
    xor bx, bx
.fk:
    cmp bl, [tr_nst]
    jae .nf
    call tr_legk
    jz .fn
    mov al, [tr_nlg]
    mov si, ax
    and si, 0FFh
    mov [tr_lgl + si], bl
    inc byte [tr_nlg]
    cmp byte [tr_skind + bx], TR_PORT
    je .hit
.fn:
    inc bx
    jmp short .fk
.nf:
    mov bl, [tr_gi]             ; none fits: legal[mix(sysseed, item) mod n]
    xor bh, bh
    mov dl, [tr_item + bx]
    xor dh, dh
    mov ax, [tr_sys]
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
    jmp short .rd
.nn:
    mov bl, [tr_ks]             ; (28.18) MADE NEARBY: the settled planet this
    xor bh, bh                  ; station orbits makes it
    mov al, [tr_snrg + bx]
    cmp al, [tr_gi]
    jne .rd
    mov byte [tr_role], R_R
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
%if TR_CAPN != TR_CAPD
    cmp al, R_N                 ; (28.17.4) NEEDED's cap
    jne .rs
    mov dh, TR_CAPN
%endif
.rs:
    mov [tr_stk], dx            ; (tr_stk the stock, tr_stk + 1 the cap)
    mov bl, [tr_ks]             ; THE RECORD's effective net (tr_eff), the
    xor bh, bh                  ; role's restock
    mov dl, [tr_spoi + bx]
    mov bl, [tr_role]
    mov ah, [tr_rst + bx]
    call tr_eff
;   (falls into tr_gout)

; tr_gout - AL = the record's effective net, [tr_role], [tr_stk] the stock
; and the cap: good [tr_gi]'s OUT RECORD (the stock left, the units it
; takes, the ask, the bid)
tr_gout:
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
    mov ah, TR_HAGA             ; (15.10.3) HAGGLER's
    call tr_hag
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

; tr_eff - DL = a POI, [tr_gi] a good, AH = its restock a lane -> AL the
; record's EFFECTIVE net (0: none): moved towards 0 by the renew (sold) or
; the restock (bought) a lane since its stamp. Clobbers AX BX CX DX SI
tr_eff:
    mov [tr_rsr], ah
    xor ax, ax                  ; (tr_kprices: no record applied)
    cmp [tr_norec], al
    jne .x
    call tr_find
    mov ax, 0
    jc .x
    mov al, [es:RRST_RUN + RRRN_JUMPS]
    sub al, [es:si + 3]
    mov cl, al                  ; CL = the lanes since (mod 256)
    mov al, [es:si + 2]
    cbw
    or ax, ax
    jz .x
    mov ch, TR_RENEW
    jns .r
    mov ch, [tr_rsr]
.r:
    push ax
    mov al, ch
    mul cl
    mov dx, ax
    pop ax
    or ax, ax
    js .ng
    sub ax, dx
    jns .x
    xor ax, ax
    ret
.ng:
    add ax, dx
    js .x
    xor ax, ax
.x:
    ret

; tr_surf - (28.12.3, rrship.here_surface) AL = a settled planet's POI |
; 80h, after tr_here: its SURFACE MARKET into tr_out - ITS OWN good when
; made (28.18: tr_ppick by its class, R_P: SURF stock + 0..3, restocking
; TR_SFRS a lane, the PRODUCES ask, not bought), the ONE good it wants (R_T:
; no stock, the TRADES bid up to TR_SFCAP), by the planet's own seed
tr_surf:
    and al, 0Fh
    mov [tr_spl], al
    xor ah, ah
    mov dx, ax
    mov ax, [es:RRST_SYS + 10]
    call tr_mix
    mov [tr_seed], ax
    mov ax, [tr_prod]           ; THE WANTED GOOD: the pool's (the goods not
    or ax, [tr_dem]             ; PRODUCED nor DEMANDED, none contraband)
    not ax                      ; ((seed >> 8) x n) >> 8 th
    and ax, TR_MGOODS
    mov bx, ax
    xor cx, cx
.pc:
    shr ax, 1
    adc cl, 0
    or ax, ax
    jnz .pc
    mov byte [tr_want], 0FFh
    jcxz .sl
    mov al, [tr_seed + 1]
    mul cl
    mov cl, ah                  ; CL = k
    xor ax, ax                  ; AL = the good
.pk:
    shr bx, 1
    jnc .pn
    or cl, cl
    jz .pw
    dec cl
.pn:
    inc ax
    jmp short .pk
.pw:
    mov [tr_want], al
.sl:
    mov bl, [tr_spl]            ; WHAT IT SELLS (28.18): its own good, by its
    xor bh, bh                  ; class and seed, when made (tr_pmd)
    mov cl, 4
    shl bx, cl
    xor cx, cx
    cmp word [es:RRST_SYS + 16 + bx + 6], TR_RWORLD
    jb .cr
    inc cx
.cr:
    mov ax, [tr_seed]
    call tr_ppick
    call tr_bit
    and ax, [tr_pmd]
    mov [tr_hav], ax
    mov byte [tr_gi], 0
.g:
    mov al, [tr_gi]
    call tr_bit
    test ax, [tr_hav]
    jz .w
    mov bl, [tr_gi]             ; SOLD: R_P, its stock
    xor bh, bh
    mov dl, [tr_item + bx]
    xor dh, dh
    mov ax, [tr_seed]
    call tr_mix
    and al, TR_SFSX
    add al, TR_SFST
    xor ah, ah                  ; (no cap: not bought)
    mov dl, R_P
    jmp short .o
.w:
    mov al, [tr_gi]
    cmp al, [tr_want]
    jne .n
    mov ax, TR_SFCAP << 8       ; WANTED: R_T, no stock, the cap
    mov dl, R_T
.o:
    mov [tr_role], dl
    mov [tr_stk], ax
    mov dl, [tr_spl]
    mov ah, TR_SFRS
    call tr_eff
    call tr_gout
.n:
    inc byte [tr_gi]
    cmp byte [tr_gi], TR_NG
    jb .g
    ret

; tr_bidp - AH = a role, AL = the need spent -> AL the bid's % of VALUE (a
; WANTED bid 125 less 5 a unit to 90, a NEEDED bid 150 less 5 a unit to 105:
; tr_bid's start, TR_DFALL, tr_dflr's floor - 28.17.4). Keeps the rest but BX
tr_bidp:
    mov bl, ah
    xor bh, bh
    cmp ah, R_D
    mov ah, [tr_bid + bx]
    jb .x
    push dx
    mov dh, ah                  ; DH = the start
    mov dl, TR_DFALL
    mul dl
    or ah, ah
    jnz .f
    sub dh, al
    jc .f
    mov ah, dh
    cmp ah, [tr_dflr + bx - R_D]
    jae .p
.f:
    mov ah, [tr_dflr + bx - R_D]
.p:
    pop dx
.x:
    mov al, ah
    mov ah, TR_HAGB             ; (15.10.3) HAGGLER's
;   (falls into tr_hag)

; tr_hag - (15.10.3, rrship.hag_pct) AL = a % of VALUE (0: none), AH =
; TR_HAGA (an ask) or TR_HAGB (a bid): x AH / 100, rounded down, when the
; run has HAGGLER and the market is a DOCKED one (tr_kprices' list prices,
; tr_norec, are not). ES = STATE. Keeps all but AX
tr_hag:
    cmp byte [tr_norec], 0
    jne .x
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_HAG], RRPM_HAG
    jz .x
    push cx
    mul ah
    mov cl, 100
    div cl
    pop cx
.x:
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
