; =============================================================================
; os8088 - apps/regulus/rrstnk.inc - CONTRABAND IN STN (REGULUS-SPEC 28.11,
; wave C1): the PRIESTHOLE's hidden cell, the six talk ops - ifcontra (16h),
; iflaw (17h), ifback (18h), iflot (19h), scan (45h), backroom (46h) - and
; THE FIND, which is SCR's (its engine's row 3, tr_xcon, through RRC_LSCR:
; one copy). tools/rrtalk.py's find, scan, lot_why and backroom are
; NORMATIVE (t_regulus_stn holds these to them). Included by rrstn.asm.
; =============================================================================

; st_thc - (28.11.9) -> AL the PRIESTHOLE's hidden cell while one flies (a
; utility slot's - the record's, its 0 the class's stock: st_tuid), else
; 0FFh. ES = STATE. Keeps all but AL
st_thc:
    push si
    push bx
    xor si, si
.l:
    call st_tuid
    cmp al, STN_NUPRH
    je .y
    inc si
    cmp si, 2
    jb .l
    mov al, 0FFh
    jmp short .x
.y:
    mov bl, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    and bx, 7
    mov al, [stn_hid + bx]
.x:
    pop bx
    pop si
    ret

; st_thcz - (28.11.9) BX = a cell x 2 -> ZF=1 it is the hidden cell (a
; PRIESTHOLE flying). ES = STATE. Keeps all
st_thcz:
    push ax
    push bx
    call st_thc
    shr bx, 1
    cmp al, bl
    pop bx
    pop ax
    ret

; st_kfmsk - (28.11.10) -> AL the factions who could scan here, a bit each:
; HERE's primary and secondaries (the galaxy cache's node record), docked
; the station's faction too. Keeps all but AL
st_kfmsk:
    push bx
    push cx
    push dx
    push es
    call st_ess
    mov bl, [es:RRST_RUN + RRRN_NODE]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov dx, [es:RRST_RUN + RRRN_NODES + 2 + bx]  ; DL tier | sec2 << 4, DH
    xor al, al                  ; primary | sec1 << 3
    mov cl, dh
    and cl, 7
    call .b
    mov cl, dh
    shr cl, 1
    shr cl, 1
    shr cl, 1
    and cl, 7
    call .b
    mov cl, dl
    shr cl, 1
    shr cl, 1
    shr cl, 1
    shr cl, 1
    and cl, 7
    call .b
    cmp byte [st_scr], 0
    je .x
    mov cl, [st_sfac]
    and cl, 7
    call .b
.x:
    and al, 7Eh                 ; (factions 1..6)
    pop es
    pop dx
    pop cx
    pop bx
    ret
.b:
    mov ah, 1
    shl ah, cl
    or al, ah
    ret

; st_tfind - AL = a faction, AH = a trade good's index (0FFh none), DL = a
; POI: SCR's row 3 (tr_xcon) into st_tcon - dd the cells found, dw the
; units, dw the fine, db the LAW, db the back rooms (bit k), db the
; stations, 3 db their POIs, db the hidden cell, db the record's effective
; net. ES = STATE after. Clobbers AX BX CX DX SI DI
st_tfind:
    mov di, st_tcon
    mov si, STN_NTRCON
    call st_trcall
    call st_ess
    ret

; st_tfspk - THE FIND for the SPEAKER's faction (st_tspkf; none: nothing
; found), its station's POI, no good
st_tfspk:
    call st_tspkf
    mov al, bl
    mov ah, 0FFh
    mov dl, [st_tsid]
    jmp short st_tfind

; st_tkcond - AL = IFCONTRA, IFLAW, IFBACK or IFLOT, BL its operand -> CF=1
; it fails (an IFLOT's reason in [st_tmwhy]). Clobbers all but DS
st_tkcond:
    push ax
    push bx
    call st_tfspk
    pop bx
    pop ax
    cmp al, RRTO_IFCONTRA       ; IFCONTRA: the find finds something
    jne .1
    cmp word [st_tcon + 4], 1
    ret
.1:
    cmp al, RRTO_IFLAW          ; IFLAW n: the law >= n
    jne .2
    cmp [st_tcon + 8], bl
    ret
.2:
    cmp al, RRTO_IFBACK         ; IFBACK: a back room, not lying low
    je st_kback
    mov byte [st_tmwhy], RRTK_WLOT1     ; IFLOT n (lot_why)
    cmp bl, 1
    jbe .3
    mov byte [st_tmwhy], RRTK_WLOTN
.3:
    mov [st_kN0], bl
    call st_klot
    jc .x
    mov byte [st_tmwhy], RRTK_WNOBUY
    call st_kcap                ; (the units the room takes: AL)
    cmp al, [st_kN0]
.x:
    ret

; st_kback - after st_tfspk: CF=0 the speaking station has a BACK ROOM
; (its bit among the record's first three) and its run record is not
; RRFS_LOW. ES = STATE
st_kback:
    call .has
    jc .no
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov ah, [st_tsid]
    call sr_find
    jc .ok
    test byte [es:di], RRFS_LOW
    jnz .no
.ok:
    clc
    ret
.no:
    stc
    ret
.has:                           ; CF=0 the station has one (its bit)
    xor bx, bx
.l:
    cmp bl, [st_tcon + 10]
    jae .no
    mov al, [st_tcon + 11 + bx]
    cmp al, [st_tsid]
    je .k
    inc bx
    jmp short .l
.k:
    mov cl, bl
    mov al, 1
    shl al, cl
    test [st_tcon + 9], al
    jz .no
    clc
    ret

; st_kbh - (28.11.3, the owner's ruling of 2026-12-12) THE BACK ROOM'S STATE
; at the open (rrship.back_hint), for B, the foot's hint and SELL's words:
; [st_kbhv] 0 none (no run, the tanker, a settlement, no station, or a
; faction with no back-room talk: SCALLYWAGS), 1 the node's back rooms not
; known (ASK AROUND), 2 known and this one open, 3 lying low, 4 none here.
; Clobbers AX BX CX DX SI DI ES
st_kbh:
    mov byte [st_kbhv], 0
    cmp byte [st_tnk], 0
    jne .x
    cmp byte [st_surf], 0
    jne .x
    mov dl, [st_spoi]
    cmp dl, STN_NNOPOI
    je .x
    call st_erun
    jz .x
    mov bl, [st_sfac]
    and bx, 7
    cmp byte [rrtk_fbak + bx], RRTK_END
    je .x
    inc byte [st_kbhv]
    mov bl, [es:RRST_RUN + RRRN_NODE]
    test byte [es:RRST_RUN + RRRN_INTEL + bx], RRIN_BACK
    jz .x
    mov al, [st_tsid]
    push ax
    mov [st_tsid], dl
    mov al, [st_sfac]
    mov ah, 0FFh
    call st_tfind
    mov byte [st_kbhv], 4
    call st_kback.has
    jc .r
    dec byte [st_kbhv]
    call st_kback
    jc .r
    dec byte [st_kbhv]
.r:
    pop ax
    mov [st_tsid], al
.x:
    ret

; st_khd - (28.11.10) the inventory's detail line on the cursor's cell ends
; HIDDEN on the hidden cell (a PRIESTHOLE flying), H:HIDE on any other cell
; holding something - right-aligned, dropped with no room (rrship._pl)
st_khd:
    call st_cellget
    jc .x
    mov dl, al
    push es
    call st_ess
    call st_thc
    pop es
    cmp al, 0FFh
    je .x
    mov si, st_s_khdn
    cmp al, [st_cur]
    je st_drt
    mov si, st_s_khh
    or dl, dl
    jnz st_drt
.x:
    ret

; st_drt - SI's words RIGHT-ALIGNED on the detail line made in st_db (a
; cell between at least: rrship._pl) -> CF=0; no room: CF=1, st_db kept
st_drt:
    push si
    call st_slen
    mov dx, cx
    mov si, st_db
    call st_slen
    pop si
    mov bx, [st_ly]
    neg dx
    add dx, [bx + LT_DN]        ; DX = the right's first cell
    cmp cx, dx
    jae .no
.p:
    cmp cx, dx
    jae .c
    call st_dsp
    inc cx
    jmp short .p
.c:
    call st_dcat
    clc
    ret
.no:
    stc
    ret

; st_kbsay - (28.11.11) SELL's line on contraband the station bans, after
; BANNED HERE: TRY THE BACK ROOM, BACK ROOM LYING LOW, NO BACK ROOM by
; st_kbh's answer (nothing while the node's back rooms are not known) -
; right-aligned, or alone where the two do not fit (rrship.stn_detail)
st_kbsay:
    mov al, [st_kbhv]
    mov si, st_s_ktry
    cmp al, 2
    jb .x
    je .s
    mov si, st_s_klowb
    cmp al, 3
    je .s
    mov si, st_s_knob
.s:
    call st_drt
    jnc .x
    mov word [st_db], ' '
    jmp st_dcat
.x:
    ret

; st_kdash - (28.11.10) THE HIDDEN CELL'S FRAME DASHED, a PRIESTHOLE flying:
; its four frame lines put again between the corners (kept solid) as a
; 2-on/2-off dash in the frame's ink on black, one put a line - the same
; one-bit drawing on every adapter. After st_grid's frames, before the cells
st_kdash:
    push es
    call st_ess
    call st_thc
    pop es
    cmp al, 0FFh
    je st_kbsay.x
    mov ah, al
    and al, 7
    mov cl, 3
    shr ah, cl
    mov bx, [st_ly]
    push ax
    xor ah, ah
    mul word [st_pw]
    add ax, [st_gx]
    add ax, [bx + LT_AX]
    mov [st_t5], ax             ; the frame's x
    pop ax
    mov al, ah
    xor ah, ah
    mul word [st_ph]
    add ax, [st_gy]
    add ax, [bx + LT_AY]
    mov [st_t6], ax             ; ...and y
    xor bx, bx                  ; top
    call .h
    mov bx, [st_ph]             ; bottom
    call .h
    xor ax, ax                  ; left
    call .v
    mov ax, [st_pw]             ; right
.v:
    add ax, [st_t5]
    mov bx, [st_t6]
    inc bx
    mov cx, 1
    mov dx, [st_ph]
    dec dx
    jmp short .ln
.h:
    add bx, [st_t6]
    mov ax, [st_t5]
    inc ax
    mov cx, [st_pw]
    dec cx
    mov dx, 1
.ln:                            ; AX x, BX y, CX w, DX h (one of them 1): pixel
    mov [st_bx], ax             ; k along it on when (k + 1) & 2 is 0
    mov [st_by], bx
    mov [st_bw], cx
    mov [st_bh], dx
    and ax, 7
    mov di, ax                  ; DI = the first pixel's bit
    add ax, cx
    add ax, 7
    mov cl, 3
    shr ax, cl
    mov [st_bss], ax
    mul dx
    mov cx, ax
    push ds
    pop es
    push di
    mov di, st_cv
    xor al, al
    cld
    rep stosb
    pop di
    mov si, [st_bw]
    add si, [st_bh]
    dec si                      ; SI = the pixels
    xor bp, bp
.k:
    mov ax, bp
    inc ax
    test al, 2
    jnz .kn
    mov bx, di                  ; across: the bit DI + k of row 0; down: bit
    xor ax, ax                  ; DI of row k
    cmp word [st_bh], 1
    jne .kd
    add bx, bp
    jmp short .kb
.kd:
    mov ax, bp
    mul word [st_bss]
.kb:
    mov cx, bx
    and cl, 7
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add bx, ax
    mov al, 80h
    shr al, cl
    or [st_cv + bx], al
.kn:
    inc bp
    cmp bp, si
    jb .k
    mov byte [st_ink], R_FRM
    mov byte [st_pap], R_BG
    mov word [st_bsrc], st_cv
    jmp st_blit
.x:
    ret

; st_klot - (rrship.lot_cell) BL = n (0: 1), after st_tfspk: the FIRST cell
; holding at least n units of a good the speaker's faction bans, in index
; order with the HIDDEN CELL LAST -> CF=0 [st_klc] the cell, AL the item, AH
; the units; CF=1 none. ES = STATE. Clobbers BX CX DX SI
st_klot:
    or bl, bl
    jnz .n
    inc bx
.n:
    mov [st_kn], bl
    call st_tspkf
    mov cl, bl
    mov al, 1
    shl al, cl
    mov [st_kfm], al
    xor si, si                  ; SI 0..31 the cells, 32 the hidden one
.l:
    mov ax, si
    cmp si, 32
    ja .no
    je .h
    cmp al, [st_tcon + 14]
    je .nx
    jmp short .t
.h:
    mov al, [st_tcon + 14]
    cmp al, 0FFh
    je .no
.t:
    xor ah, ah
    mov bx, ax
    shl bx, 1
    mov dx, [es:RRST_RUN + RRRN_HOLD + bx]
    cmp dh, [st_kn]
    jb .nx
    cmp dl, STN_NICON0
    jb .nx
    cmp dl, STN_NICON0 + STN_NICONN
    jae .nx
    push si
    mov bl, dl
    call st_item
    mov al, [si + 17]           ; (the row's BAN MASK, 28.11.2)
    pop si
    test al, [st_kfm]
    jz .nx
    shr bx, 1
    mov ax, si
    cmp si, 32
    jne .c
    mov al, [st_tcon + 14]
.c:
    mov [st_klc], al
    mov ax, dx
    clc
    ret
.nx:
    inc si
    jmp short .l
.no:
    stc
    ret

; st_kcap - AL = a contraband item -> AL the units the speaking station's
; back room takes of it before NOT BUYING (BR_CAP less its record's NEED),
; [st_kneed] the need. ES = STATE. Clobbers AH BX CX DX SI DI
st_kcap:
    sub al, STN_NICON0
    add al, STN_NGICON0
    mov ah, al
    call st_tspkf
    mov al, bl
    mov dl, [st_tsid]
    call st_tfind
    mov al, [st_tcon + 15]
    or al, al
    jns .p
    xor al, al
.p:
    mov [st_kneed], al
    mov ah, STN_NBRCAP
    sub ah, al
    jae .c
    xor ah, ah
.c:
    mov al, ah
    ret

; st_kfloor - (28.11.8) AL = the scanner's faction, [st_tcon + 8] the law:
; its standing + SCAN_REP[max(law, 1)], floored at REP_BAR + 2 (never
; raised by it) - ms_rep the move. ES = STATE. Clobbers AX BX
st_kfloor:
    mov bl, al
    xor bh, bh
    dec bx
    cmp bx, 6
    jae .x
    push ax
    mov ah, [es:RRST_RUN + RRRN_STAND + bx]
    mov bl, [st_tcon + 8]
    mov al, [stn_srep + bx]
    add al, ah                  ; v = s0 + SCAN_REP
    cmp al, STN_NSCFLOOR
    jge .d
    mov al, STN_NSCFLOOR        ; under the floor: min(s0, floor)
    cmp ah, al
    jge .d
    mov al, ah
.d:
    sub al, ah                  ; the delta
    mov ah, al
    pop bx
    mov al, bl
    jmp ms_rep
.x:
    ret

; st_tkact - ES = STATE, AL = SCAN or BACKROOM, SI at the op (MODELS: the
; operands at [SI + 1]..) -> the act; CF=0. Clobbers all but DS
st_tkact:
    push ds
    mov ds, [rr_ctx + RRC_MODELS]
    mov bx, [si + 1]
    mov cl, [si + 3]
    pop ds
    mov [st_kgo], bh            ; (backroom: STING; scan: unused)
    mov [st_kfl], cl            ; (backroom: FLUSH)
    cmp al, RRTO_SCAN
    jne st_kroom
    mov [st_kgo], bl            ; SCAN NODE (rrtalk.scan)
    call st_tfspk
    mov ax, [st_tcon + 4]
    or ax, ax
    jnz .f
    mov [st_tv0], ax
    mov [st_tv1], ax
    mov si, st_s_kcln           ; HOLD CLEAN
    jmp st_tsays
.f:
    mov [st_tv1], ax
    mov ax, [st_tcon + 6]
    mov [st_tv0], ax
    mov ax, [st_tcon]
    mov dx, [st_tcon + 2]
    push ax
    push dx
    call st_pop                 ; (the cells found: one, its words)
    pop dx
    pop ax
    mov di, st_s_tlrn
    mov si, st_s_kszd
    call st_tsword.cp
    mov ax, [st_tcon]
    mov dx, [st_tcon + 2]
    xor bx, bx                  ; EVERY FOUND CELL EMPTIED (the first named
    xor cx, cx                  ; when it is the only one)
.c:
    shr dx, 1
    rcr ax, 1
    jnc .cn
    inc cx
    push ax
    xor ax, ax
    xchg ax, [es:RRST_RUN + RRRN_HOLD + bx]
    mov [st_kit], ax
    pop ax
.cn:
    inc bx
    inc bx
    cmp bx, 64
    jb .c
    cmp cx, 1
    jne .m
    mov ax, [st_kit]            ; SEIZED n LBL
    call st_ksay
    jmp short .s
.m:
    mov ax, [st_tv1]            ; SEIZED n UNITS
    push di
    call st_d16
    pop di
    call st_tsword.cp
    mov si, st_s_kunit
    call st_tsword.cp
.s:
    mov byte [di], 0
    or byte [st_tleft], 4
    call st_tspkf
    mov al, bl
    call st_kfloor
    call st_pstat               ; (the load)
    mov al, [st_kgo]
    mov [st_tgoto], al
    clc
    ret

; st_ksay - AX = a cell's word (AL the item, AH the units), DI in
; st_s_tlrn: 'n LBL' appended (the item row's label). Clobbers AX SI
st_ksay:
    push ax
    mov al, ah
    xor ah, ah
    push di
    call st_d16
    pop di
    call st_tsword.cp
    mov byte [di], ' '
    inc di
    pop ax
    push bx
    mov bl, al
    call st_item
    pop bx
    add si, 10
    mov cx, 3
.c:
    lodsb
    mov [di], al
    inc di
    loop .c
    ret

; st_kroom - (rrtalk.backroom) BACKROOM N STING FLUSH: the LOT out of
; iflot's first cell (N 0: the cell, a stack and what the room takes at
; most); the draw (rrship.backroom_sale): key (NODE << 8 | 0B0h | poi) ^
; JUMPS << 3 ^ net x 40503, t = hi(in_hash(key)), S = BR_STING[law] +
; BR_LOT x (u - 1) clamped; t < S THE STING, t < S + BR_FLUSH a FLUSH (+
; FLUSH_PCT a unit), else THE DEAL. ES = STATE, BL = N
st_kroom:
    mov [st_kN0], bl
    call st_tfspk
    mov bl, [st_kN0]
    call st_klot
    jc .x0
    mov [st_kit], ax
    call st_kcap                ; AL the units it takes, [st_kneed]
    mov ah, [st_kit]
    mov dl, [st_kN0]
    or dl, dl
    jnz .u
    mov dl, [st_kit + 1]        ; N 0: min(the cell, a stack, the cap)
    push si
    push bx
    mov bl, ah
    call st_item
    mov dh, [si + 14]
    pop bx
    pop si
    cmp dl, dh
    jbe .u
    mov dl, dh
.u:
    cmp dl, [st_kit + 1]        ; u = min(u, the cell, the cap)
    jbe .u1
    mov dl, [st_kit + 1]
.u1:
    cmp dl, al
    jbe .u2
    mov dl, al
.u2:
    or dl, dl
    jnz .go
.x0:
    clc
    ret
.go:
    mov [st_ku], dl
    mov bl, [st_klc]            ; the lot out of its cell
    xor bh, bh
    shl bx, 1
    sub [es:RRST_RUN + RRRN_HOLD + bx + 1], dl
    jnz .k
    mov word [es:RRST_RUN + RRRN_HOLD + bx], 0
.k:
    mov ah, [es:RRST_RUN + RRRN_NODE]   ; THE DRAW
    mov al, [st_tsid]
    or al, 0B0h
    mov dx, [es:RRST_RUN + RRRN_JUMPS]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    xor ax, dx
    push ax
    mov al, [st_kneed]
    xor ah, ah
    mov dx, 40503
    mul dx
    pop dx
    xor ax, dx
    call in_hash
    mov [st_kt], ah
    mov bl, [st_tcon + 8]       ; S
    xor bh, bh
    mov al, [stn_brst + bx]
    mov cl, [st_ku]
    dec cl
    mov ch, al
    mov al, STN_NBRLOT
    mul cl
    add al, ch
    cmp al, STN_NSTMIN
    jae .s1
    mov al, STN_NSTMIN
.s1:
    cmp al, STN_NSTMAX
    jbe .s2
    mov al, STN_NSTMAX
.s2:
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_SMUG], RRPM_SMUG
    jz .s3                      ; (15.10.3) SMUGGLER: S halved
    shr al, 1
.s3:
    mov cl, [st_kt]
    cmp cl, al
    jb .sting
    xor ch, ch                  ; the flush's points
    add al, STN_NBRFL
    jc .fl
    cmp cl, al
    jae .dl
.fl:
    mov ch, STN_NFLPCT
.dl:
    mov [st_kfp], ch
    call st_kwant               ; DH = BR_WANT for a wanted good, else 0
    xor bx, bx                  ; THE CREDITS: per unit VALUE x (bid % +
    mov [st_kcr], bx            ; flush) x level / 10,000
    mov cl, [st_ku]
.p:
    push cx
    mov al, [st_kneed]
    add al, bl
    mov ah, STN_NBRFALL
    mul ah                      ; 150 - 6 x need, at 100 at least
    mov cx, STN_NBRPAY
    sub cx, ax
    jb .pf
    cmp cx, STN_NBRFLOOR
    jae .pk
.pf:
    mov cx, STN_NBRFLOOR
.pk:
    mov al, dh
    xor ah, ah
    add cx, ax
    mov al, [st_kfp]
    add cx, ax                  ; CX = the unit's %
    push bx
    push dx
    mov bl, [st_kit]
    call st_item
    mov ax, [si + 18]           ; VALUE
    mul cx
    mov bl, [st_tier]
    xor bh, bh
    mov bl, [stn_level + bx]
    mov cx, bx
    mov bx, dx                  ; (DX:AX x level: the high word's part)
    mul cx
    push dx
    push ax
    mov ax, bx
    mul cx
    pop bx
    pop dx
    add dx, ax
    mov ax, bx
    mov cx, 10000
    div cx
    add [st_kcr], ax
    pop dx
    pop bx
    pop cx
    inc bl
    dec cl
    jnz .p
    mov ax, [st_kcr]            ; DEAL / FLUSH: credits + cr (to CR_MAX)
    mov [st_tv0], ax
    mov bx, ax
    push bx
    mov al, RRTO_GIVECR
    call st_tact.a2
    mov al, [st_kit]            ; the record's net + u (SCR's tr_xdeal)
    sub al, STN_NICON0
    add al, STN_NGICON0
    mov ah, al
    mov al, [st_tsid]
    mov cl, [st_ku]
    xor ch, ch
    mov si, 1
    call st_trcall
    call st_ess
    pop bx
    mov al, [st_ku]
    xor ah, ah
    mov [st_tv1], ax
    mov di, st_s_tlrn           ; SOLD n LBL +cr CR
    mov si, st_s_ksold
    call st_tsword.cp
    mov ah, [st_ku]
    mov al, [st_kit]
    call st_ksay
    mov word [di], ' +'
    inc di
    inc di
    mov ax, [st_kcr]
    push di
    call st_d16
    pop di
    call st_tsword.cp
    mov si, st_s_tcr
    call st_tsword.cp
    cmp byte [st_kfp], 0
    je .sd
    mov al, [st_kfl]
    mov [st_tgoto], al
    jmp short .sd
.sting:
    mov al, [st_ku]             ; THE STING: the fine round_up_10(u x VALUE
    xor ah, ah                  ; x FINE_PCT[max(law, 1)] / 100), the
    mov [st_tv1], ax            ; standing floored, the room LIES LOW
    mov bl, [st_kit]
    call st_item
    mul word [si + 18]
    mov bl, [st_tcon + 8]
    xor bh, bh
    mov bl, [stn_fine + bx]
    mul bx
    mov cx, 100
    div cx
    add ax, 9
    xor dx, dx
    mov cx, 10
    div cx
    mul cx
    mov [st_tv0], ax
    call st_tspkf
    mov al, bl
    call st_kfloor
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov ah, [st_tsid]
    call sr_make
    or byte [es:di], RRFS_LOW
    mov di, st_s_tlrn           ; SEIZED n LBL
    mov si, st_s_kszd
    call st_tsword.cp
    mov ah, [st_ku]
    mov al, [st_kit]
    call st_ksay
    mov al, [st_kgo]
    mov [st_tgoto], al
.sd:
    mov byte [di], 0
    or byte [st_tleft], 4
    call st_pstat               ; (the load)
    clc
    ret

; st_kwant - DH = BR_WANT when the speaker's faction WANTS [st_kit]'s good
; (stn_brw), else 0. Keeps all but DX
st_kwant:
    push ax
    push bx
    call st_tspkf
    mov cl, bl
    mov al, 1
    shl al, cl
    mov bl, [st_kit]
    sub bl, STN_NICON0
    xor bh, bh
    xor dh, dh
    test [stn_brw + bx], al
    jz .x
    mov dh, STN_NBRWANT
.x:
    pop bx
    pop ax
    ret

st_s_kcln:  db 'HOLD CLEAN', 0
st_s_kszd:  db 'SEIZED ', 0
st_s_kunit: db ' UNITS', 0
st_s_ksold: db 'SOLD ', 0
st_s_khdn:  db 'HIDDEN', 0      ; (28.11.10) the detail line's
st_s_khh:   db 'H:HIDE', 0
st_s_ktry:  db 'TRY THE BACK ROOM', 0   ; (28.11.11) SELL's, on a banned good
st_s_klowb: db 'BACK ROOM LYING LOW', 0
st_s_knob:  db 'NO BACK ROOM', 0
st_s_kcon:  db 'CONTRABAND', 0     ; (28.11.11) the detail panel's
st_s_klgl:  db 'LEGAL HERE', 0
st_s_fbk:   db 'B:BACK ROOM', 0 ; (the owner, 2026-12-12) the foot's hint
st_s_fbask: db 'B:ASK AROUND', 0
st_s_khidc: db 'HIDDEN: SCANS MISS IT', 0   ; (28.11.10) the popup's last line
STN_KTABLES                     ; (rrstn.inc: the hidden cells, the back room's)
