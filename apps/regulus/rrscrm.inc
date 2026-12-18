; =============================================================================
; os8088 - apps/regulus/rrscrm.inc - SCR's MISSIONS (REGULUS-SPEC 24.13, wave
; M3): THE LOG PAGE (mode MAP, nv_gal 2) - L from flight, the system map and
; the galaxy map; Up/Down the selection, Enter the galaxy map at its target
; (in its system the system map at its POI), Del ABANDON? Y/N, Esc (L) back -
; and the MARKS: the system map's `!` on a target POI (nv_mrow) and its
; diamond round it (nv_mtgt), the galaxy map's round a target node
; (nv_gnodes). tools/rrmsn.py's log_rows is the page's model. Included by
; rrscr.asm after rrmsnc.inc (MS_RAM: the names out of THE RUN'S RAM).
; Every row is one opaque put (nv_tline: ground and glyph in one pass, no
; transparent text); a move of the selection INVERTS the two entries' rows
; where they stand (nv_lflip: 24.13.3)
; =============================================================================

NV_LW       equ 40              ; a row's cells: inside the line mask's
                                ; NVP_MW (64) bytes, and 320 pixels - the
                                ; narrowest screen's whole width (the rest
                                ; is black from the page's opening clear)

; nv_ltgt - AH = a node, AL = a POI of its system (0FFh: the node alone), ES
; = STATE -> CF=1 a log entry's TARGET (24.13: ML_TNODE; in the system the
; RESOLVED ML_TPOI - a MISSION SITE's (24.4.5) a site record, whose POI is
; the one live SK_MSN POI of it; a DOCK's "any station" (0FFh) every
; STATION of it, 2026-12-11). Keeps all
nv_ltgt:
    push bx
    push cx
    push dx
    cmp al, 0FFh                ; (24.4.5) a live MISSION SITE (SK_MSN, not
    je .w                       ; SPENT): a step's place - a released one is
    push ax                     ; SPENT (ms_sfree), so the POI says it
    mov ah, 16
    mul ah
    xchg ax, bx
    mov dl, [es:SYP + bx + 5]   ; (DL its kind: a station is any station's)
    cmp byte [es:SYP + bx + 9], SI_MSN
    pop ax
    je .y
.w:
    mov bx, RRST_RUN + RRRN_MLOG
    mov cx, ML_N
.l:
    cmp byte [es:bx + ML_SET], 0
    je .n
    cmp [es:bx + ML_TNODE], ah
    jne .n
    cmp al, 0FFh
    je .y
    test byte [es:bx + ML_STATE], MLS_RES
    jz .n
    test byte [es:bx + ML_STATE], MLS_SITE
    jnz .n
    mov dh, [es:bx + ML_TPOI]
    cmp dh, al
    je .y
    cmp dh, 0FFh                ; (a DOCK at any station: a station is it)
    jne .n
    cmp dl, NVK_STATION
    je .y
.n:
    add bx, ML_SIZE
    loop .l
    clc
    jmp short .x
.y:
    stc
.x:
    pop dx
    pop cx
    pop bx
    ret

; nv_ltpoi - ES:BX a log entry whose ML_TNODE is HERE's node (ES = STATE) ->
; AL its place's POI (2026-12-11): the RESOLVED ML_TPOI; a MISSION SITE's
; record's live SK_MSN POI; a DOCK's "any station" the system's first
; STATION; 0FFh none (not resolved, ANY, no such POI). Clobbers AH CX DX SI
nv_ltpoi:
    mov al, 0FFh
    mov dh, [es:bx + ML_STATE]
    test dh, MLS_RES
    jz .x
    mov dl, [es:bx + ML_TPOI]
    test dh, MLS_SITE
    jnz .s
    cmp dl, al
    jne .r                      ; (a POI itself)
.s:
    xor cx, cx
    mov si, SYP
.l:
    cmp cl, [es:SY + 3]
    jae .x
    test dh, MLS_SITE
    jnz .ts
    cmp byte [es:si + 5], NVK_STATION
    je .h
    jmp short .n
.ts:
    cmp byte [es:si + 5], NVK_NEBULA
    jbe .n
    cmp byte [es:si + 9], SI_MSN
    jne .n
    mov ah, [es:si + 11]
    xor ah, SI_RT
    cmp ah, dl
    je .h
.n:
    add si, 16
    inc cx
    jmp short .l
.h:
    mov dl, cl
.r:
    mov al, dl
.x:
    ret

; nv_lgo - AL = where Esc goes back to (0 the system map, 1 the galaxy's,
; 0FFh flight): THE LOG PAGE, whole, this frame - in a run only (none: NO
; GALAXY CHART, as G)
nv_lgo:
    push ax
    call nv_grun
    pop ax
    jc .x
    mov [nv_lback], al
    mov byte [nv_gal], 2
    mov byte [nv_mst], 0
.x:
    ret

; nv_llist - the page's entries: nv_lslot the busy slots in slot order -
; the END MISSION's slot 6 last (25.4) - nv_ln how many, nv_lpn how many of
; the player's six
nv_llist:
    mov es, [rr_ctx + RRC_STATE]
    xor cx, cx
    mov di, nv_lslot
.l:
    mov al, cl
    call ms_ent
    cmp byte [es:bx + ML_SET], 0
    je .n
    mov [di], cl
    inc di
    inc ch
.n:
    inc cl
    cmp cl, ML_PLAYER
    jne .n1
    mov [nv_lpn], ch
.n1:
    cmp cl, ML_N
    jb .l
    mov [nv_ln], ch
    ret

; nv_lopen - THE LOG PAGE, whole (nv_fmap's for nv_gal 2): the screen
; cleared, the title, the entries, the keys
nv_lopen:
    call ms_rs0                 ; (no pool: the names are '?')
    call nv_llist
    mov byte [nv_lask], 0
    mov al, [nv_lsel]
    cmp al, [nv_ln]
    jb .s
    mov byte [nv_lsel], 0
.s:
    call nv_fsall
    push ds                     ; MISSIONS n/6   DONE d
    pop es
    mov di, nv_gtb
    mov si, nv_s_lmsn
    call nv_scat
    mov al, [nv_lpn]
    xor ah, ah
    call nv_sdec
    mov si, nv_s_ldone
    call nv_gcats
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:RRST_RUN + RRRN_MDONE]
    xor ah, ah
    call nv_gcatd
    xor ax, ax
    call nv_lrow
    xor ax, ax
.e:
    cmp al, [nv_ln]
    jae .ke
    call nv_lent
    inc ax
    jmp short .e
.ke:
    cmp byte [nv_lpn], 0        ; (the END MISSION alone is row 1's)
    jnz .st
    mov di, nv_gtb
    mov si, nv_s_lnone
    call nv_gcats
    mov ax, 2
    call nv_lrow
.st:                            ; THE STANDING STRIP (24.13.2): the three
    mov bx, [G(RRG_SH)]         ; rows over the keys, two factions a row -
    mov cl, 3                   ; always room: six entries end at row 19 and
    shr bx, cl                  ; the END MISSION is row 1's (2026-12-12)
    sub bl, 4
    mov [nv_lr], bl
    mov byte [nv_lk], 1
.sr:
    mov di, nv_gtb
    mov si, nv_lhs
    call .half
    mov ax, nv_gtb + 20
    call nv_lpad
    mov si, nv_lhs + 2
    call .half
    mov al, [nv_lr]
    xor ah, ah
    call nv_lrow
    inc byte [nv_lr]
    cmp byte [nv_lk], 7
    jb .sr
    jmp short nv_lkeys
.half:                          ; [nv_lk] a faction, DI the cursor, SI its
    push si                     ; hot span: its word, its BAND at cell 11
    mov al, [nv_lk]
    push ax
    mov si, nv_fname
    call nv_gnth
    lea ax, [di + 11]
    push ax
    call nv_gcats
    pop ax
    call nv_lpad
    pop ax
    mov es, [rr_ctx + RRC_STATE]
    xchg ax, bx                 ; (ms_stand's read: AL its standing)
    xor bh, bh
    mov al, [es:RRST_RUN + RRRN_STAND - 1 + bx]
    mov si, ms_bandt            ; AH = the band: thresholds passed
    xor ah, ah
.b:
    cmp al, [si]
    jge .bd
    inc ah
    inc si
    cmp si, ms_bandt + MS_BANDN
    jb .b
.bd:
    mov al, ah
    mov si, ms_bands
    call nv_gnth
    mov dx, di
    call nv_gcats
    pop si
    cmp ah, MS_BANDHOT
    jb .bn
    sub dx, nv_gtb              ; (HOSTILE, BARRED: HOT)
    mov [si], dl
    mov ax, di
    sub ax, nv_gtb
    mov [si + 1], al
.bn:
    inc byte [nv_lk]
    ret
; nv_lkeys - the keys row (the screen's last): ENTER MAP  DEL ABANDON  ESC
; BACK, or the question
nv_lkeys:
    push ds
    pop es
    mov di, nv_gtb
    mov si, nv_s_lkeys
    cmp byte [nv_lask], 0
    je .s
    mov si, nv_s_lask
.s:
    call nv_scat
    mov ax, [G(RRG_SH)]
    shr ax, 1
    shr ax, 1
    shr ax, 1
    dec ax
    xor ah, ah
; nv_lrow - nv_gtb (NUL-ended) as the screen's text row AL (8 x 8 cells),
; NV_LW cells from the left edge, AH 1 INVERSE (the selection: the choice's
; roles, nv_mrow's - reversed on a 1bpp card too). nv_lhs's HOT SPANS (two:
; first cell, end cell; end 0 none, in order) put in the opposite of the
; row - SINK on HOT, in an inverse row HOT on BG - so a 1bpp card, whose
; HOT is its VAL, shows them reversed; nv_lhs cleared. One opaque put a run
; (24.13.1). Clobbers all but DS
nv_lrow:
    push ax
    mov cx, NV_LW
    call nv_lset0
    push ds
    pop es
    mov si, nv_gtb
    mov cx, NV_LW
    xor dx, dx
    call nv_gstr
    pop ax
    xor bx, bx
    xchg bl, al
    mov cl, 3
    shl bx, cl
    mov [nv_py], bx
    mov word [nv_ph], 8
    mov word [nv_psst], NV_LW
    mov dx, NVC_BG << 8 | NVC_VAL       ; DL ink, DH paper: the row's
    mov bx, NVC_HOT << 8 | NVC_SINK     ; BX: a hot span's
    or ah, ah
    jz .p
    mov dx, NVC_SPAP << 8 | NVC_SINK
    mov bx, NVC_BG << 8 | NVC_HOT
.p:
    xor ax, ax                  ; AX the cell
    mov si, nv_lhs
.s:
    xor ch, ch
    mov cl, [si + 1]
    jcxz .n
    mov cl, [si]
    sub cx, ax
    call .put
    xchg dx, bx
    mov cl, [si + 1]
    sub cx, ax
    call .put
    xchg dx, bx
    mov [si + 1], ch            ; (cleared)
.n:
    inc si
    inc si
    cmp si, nv_lhs + 4
    jb .s
    mov cx, NV_LW
    sub cx, ax
.put:                           ; AX a cell, CX cells, DX the roles -> AX
    jcxz .x                     ; past them. Keeps BX DX SI
    push bx
    push dx
    push si
    push cx
    push ax
    mov [nv_px], ax
    add ax, nv_lmask
    mov [nv_psrc], ax
    mov [nv_pw], cx
    mov [nv_pink], dx
    call nv_put
    pop ax
    pop cx
    pop si
    pop dx
    pop bx
    add ax, cx
.x:
    ret

; nv_lpad - AX an offset in nv_gtb: spaces from DI up to it
nv_lpad:
    cmp di, ax
    jae .x
    mov byte [di], ' '
    inc di
    jmp short nv_lpad
.x:
    ret

; nv_lrt - SI -> a NUL-ended string of ours: appended so that it ends at
; cell NV_LW - 1, a space at least before it (24.13.1's right field)
nv_lrt:
    mov byte [di], ' '
    inc di
    push di
    push ds
    pop es
    mov di, si
    mov cx, 0FFFFh
    xor al, al
    repne scasb                 ; CX = -2 - its length
    pop di
    mov ax, nv_gtb + NV_LW + 2
    add ax, cx
    call nv_lpad
    jmp nv_gcats

; nv_lnum - AX a number, SI -> its word of ours: "n WORD" in nv_tb, SI ->
; it (for nv_lrt). Keeps DI
nv_lnum:
    push di
    push si
    mov di, nv_tb
    call nv_sdec
    pop si
    call nv_gcats
    pop di
    mov si, nv_tb
    ret

; nv_lent - AL = an entry of the page: its three rows (2 + 3 x AL), Concept
; A (24.13.1): NAME and the giver's faction flush right; > VERB PREP PLACE
; and HERE or n JUMPS; the state (STAY IN SYSTEM HOT, CARGO ABOARD, STEP k
; OF n, EXPIRES IN n: two at most) and the pay - inverse when it is the
; selection. The END MISSION's (slot 6, 25.4) is its > VERB row alone, at
; row 1 (24.13.2: so the strip always fits 25 rows). Keeps AX
nv_lent:
    push ax
    xor ah, ah
    cmp al, [nv_lsel]
    jne .i
    inc ah
.i:
    mov [nv_linv], ah
    mov bl, al
    mov ah, 3
    mul ah
    add al, 2
    mov [nv_lr], al
    xor bh, bh
    mov al, [nv_lslot + bx]
    cmp al, ML_PLAYER           ; (24.13.2, 2026-12-12) the END MISSION: ONE
    jne .p1                     ; row, its > VERB PREP PLACE, at row 1 (under
    mov [nv_lr], bh             ; the title) - nv_lr 0, its rows 0 and 2 not
.p1:                            ; put
    mov es, [rr_ctx + RRC_STATE]
    call ms_ent
    mov [nv_le], bx
    mov al, [es:bx + ML_HDR]
    mov di, nv_gtb
    call nv_lname
    jnc .n1
    mov byte [di], '?'
    inc di
.n1:
    call .ent
    mov al, [es:bx + ML_GNODE]
    call ms_nfac
    mov si, nv_fname
    call nv_gnth
    call nv_lrt
    mov al, [nv_lr]
    or al, al                   ; (the END MISSION's: no NAME row)
    jz .v
    call .row
.v:
    mov di, nv_gtb              ; > VERB PREP PLACE
    mov si, nv_s_lgt
    call nv_gcats
    mov al, [nv_ltyp]
    mov si, ms_verbs
    call nv_gnth
    call nv_gcats
    call .ent
    mov al, [es:bx + ML_TNODE]
    cmp al, [es:RRST_RUN + RRRN_NODE]
    mov al, 0FFh
    jne .np
    call nv_ltpoi               ; (in this system: its POI, if known)
.np:
    mov ah, [nv_ltyp]           ; the preposition (rrmsn.prep): 0 TO, 1 AT,
    mov cl, ah                  ; 2 IN
    mov dx, 1
    shl dx, cl
    test dl, 43h                ; (GO, DELIVER, a CHAIN's GO: TO)
    mov dl, 0
    jnz .pp
    inc dx
    cmp al, 0FFh
    jne .pp
    cmp ah, 5                   ; (REFUEL: AT)
    je .pp
    inc dx
.pp:
    push ax
    xchg ax, dx
    mov si, nv_s_lprep
    call nv_gnth
    call nv_gcats
    pop ax
    cmp al, 0FFh
    je .sy
    push di
    mov bl, al
    call nv_poiname
    pop di
    mov si, nv_nbuf
    call nv_gcats
    jmp short .rt
.sy:
    call .ent
    mov al, [es:bx + ML_TNODE]
    call nv_gcatn
.rt:
    push di                     ; the right field: HERE, n JUMPS (nv_ghops:
    call .ent                   ; the lanes from HERE, the galaxy map's own
    mov al, [es:RRST_RUN + RRRN_NODE]   ; nv_gdat)
    mov di, nv_gdat
    call nv_ghops
    call .ent
    mov bl, [es:bx + ML_TNODE]
    and bx, 1Fh
    mov al, [nv_gdat + bx]
    pop di
    mov si, nv_s_lhere
    or al, al
    jz .r2
    cmp al, 0FFh
    je .r3
    xor ah, ah
    push ax
    mov si, nv_s_ljmp
    call nv_lnum
    pop ax
    dec ax
    jnz .r2
    mov byte [nv_tb + 6], 0     ; ("1 JUMP")
.r2:
    call nv_lrt
.r3:
    mov al, [nv_lr]
    inc ax
    call .row
    cmp byte [nv_lr], 0         ; (the END MISSION's: its one row)
    je .q
    mov di, nv_gtb              ;   STATE  PAY CR
    mov si, nv_s_l2
    call nv_gcats
    mov byte [nv_lk], 2         ; (two at most)
    call .ent
    cmp byte [es:bx + ML_LANES], ML_INSYS
    jne .c
    mov word [nv_lhs], 16 << 8 | 2  ; (STAY IN SYSTEM: HOT, cells 2..15)
    mov si, nv_s_lstay
    call .it
.c:
    call .ent
    test byte [es:bx + ML_STATE], MLS_CARGO
    jz .s
    mov si, nv_s_lcargo
    call .it
.s:
    mov al, [nv_lstp]
    cmp al, 1
    jbe .e
    mov si, nv_s_lstep
    call .it
    jc .e
    call .ent
    mov al, [es:bx + ML_STATE]
    and ax, MLS_STEP
    call nv_sdec
    mov si, nv_s_lof
    call nv_gcats
    mov al, [nv_lstp]
    xor ah, ah
    call nv_sdec
    mov si, nv_s_l2
    call nv_gcats
.e:
    call .ent
    mov al, [es:bx + ML_LANES]
    dec ax
    cmp al, 3
    jae .p
    inc ax
    push ax
    mov si, nv_s_lexp
    call .it
    pop ax
    jc .p
    xor ah, ah
    call nv_gcatd
.p:
    call .ent
    mov ax, [es:bx + ML_PAY]
    mov si, nv_s_lcr
    call nv_lnum
    call nv_lrt
    mov al, [nv_lr]
    add al, 2
    call .row
.q:
    pop ax
    ret
.row:
    mov ah, [nv_linv]
    jmp nv_lrow
.ent:                           ; ES:BX the entry
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [nv_le]
    ret
.it:                            ; SI an item: appended if there is room
    cmp byte [nv_lk], 1         ; (CF=1 none)
    jb .ix
    dec byte [nv_lk]
    call nv_gcats
    clc
.ix:
    ret

; nv_lflip - AL = an entry of the page: its rows INVERTED where they stand
; (24.13.3, 2026-12-13) - the selection's move, nothing rebuilt: each row's
; 40 cells XORed with VAL, a STAY IN SYSTEM span (nv_lent's HOT cells 2..15
; of its third row) with HOT - which is exactly nv_lent's other look
; (nv_pinv). Clobbers all but DS
nv_lflip:
    mov bl, al
    xor bh, bh
    mov ah, 3
    mul ah
    add al, 2
    mov ah, 3                   ; AL its first row, AH its rows
    mov cl, [nv_lslot + bx]
    cmp cl, ML_PLAYER           ; (the END MISSION's: its one row, row 1 -
    jne .p                      ; never a hot span)
    mov ax, 0101h
.p:
    push ax
    xchg ax, cx
    mov es, [rr_ctx + RRC_STATE]
    call ms_ent
    pop ax
    cmp ah, 3
    jne .w
    cmp byte [es:bx + ML_LANES], ML_INSYS
    jne .w
    dec ah                      ; its first two rows whole...
    push ax
    call .w
    pop ax
    add al, 2                   ; ...its third as three runs: VAL HOT VAL
    mov ah, 1
    call .geo
    mov si, nv_lfr
.r:
    lodsw
    mov [nv_px], al
    mov [nv_pw], ah             ; (both words' high bytes 0: .w's)
    lodsb
    push si
    call nv_pinv
    pop si
    cmp si, nv_lfr + 9
    jb .r
    ret
.w:                             ; rows AL.., AH of them, whole in VAL
    call .geo
    mov word [nv_px], 0
    mov word [nv_pw], NV_LW
    mov al, NVC_VAL
    jmp nv_pinv
.geo:                           ; nv_py, nv_ph: rows AL.., AH of them
    mov cl, 3
    xor bx, bx
    xchg bl, ah
    shl bx, cl
    mov [nv_ph], bx
    shl ax, cl
    mov [nv_py], ax
    ret
nv_lfr:     db 0, 2, NVC_VAL, 2, 14, NVC_HOT, 16, NV_LW - 16, NVC_VAL

; nv_lname - AL = a header's pool index, DI -> 16 bytes of ours: its NAME
; (ms_name), DI past it; nv_ltyp its type, nv_lstp its steps. CF=1 none. Clobbers AX BX CX DX SI
nv_lname:
    mov byte [nv_ltyp], 0
    mov byte [nv_lstp], 0
    call ms_name
    jc .x
    mov [nv_lstp], al
    and byte [nv_lstp], 7       ; (its steps: STEP k OF n)
    mov cl, 4
    shr al, cl
    and al, 7
    mov [nv_ltyp], al
    clc
.x:
    ret

; nv_klog - AX = a key on the log page
nv_klog:
    cmp byte [nv_lask], 0       ; ABANDON? Y/N: Y abandons (24.7), any other
    je .k                       ; key does not
    mov byte [nv_lask], 0
    cmp ah, RRKY_YES
    jne nv_lkeys
    call .slot
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_CON], RRPM_CON
    jz .ab                      ; (15.10.3, rrmsn.Run.abandon) CONTRACTOR:
    push ax                     ; the giver's faction (its node's holder)
    call ms_ent                 ; MS_CONAB standing first
    mov al, [es:bx + ML_GNODE]
    call ms_nfac
    mov bl, al
    xor bh, bh
    dec bx
    cmp bl, 6
    jae .ab0
    cmp byte [es:RRST_RUN + RRRN_STAND + bx], MS_REPMIN
    jle .ab0                    ; (at the floor: stays; MS_CONAB = -1)
    dec byte [es:RRST_RUN + RRRN_STAND + bx]
.ab0:
    pop ax
.ab:
    mov ah, MSX_ABANDON
    push es
    push ds                     ; NAV's ms_end (rrnavx.inc's nvx_mend,
    pop es                      ; 17.21.1): DS = ours, ES = ours at the row
    call nvx_mend
    pop es                      ; (STATE)
    or byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    mov byte [nv_mst], 0        ; (the page again, whole)
    ret
.k:
    cmp al, 27
    je .back
    cmp ah, RRKY_LOG
    je .back
    cmp byte [nv_ln], 0
    je .x
    cmp ah, 53h                 ; Del - never the END MISSION's (25.4:
    jne .ne                     ; the run's goal is no job to drop)
    call .slot
    cmp al, ML_PLAYER
    je .x
    mov byte [nv_lask], 1
    jmp nv_lkeys
.ne:
    cmp al, 13                  ; Enter: the galaxy map at the target - in
    jne .mv                     ; its system the SYSTEM map at its POI
    call .slot                  ; (2026-12-11; unknown yet: the map's own
    call ms_ent                 ; first choice)
    mov al, [es:bx + ML_TNODE]
    cmp al, [es:RRST_RUN + RRRN_NODE]
    jne .ng
    call nv_ltpoi
    inc ax
    mov [nv_mwant], al
..@nv_tomap:                    ; (size pass: nv_kgal's tail too) the system
    mov byte [nv_gal], 0        ; map, whole, this frame
..@nv_mst0:
    mov byte [nv_mst], 0
    ret
.ng:
    inc ax
    mov [nv_gwant], al
..@nv_togal:                    ; (nv_kmap's tail too)
    mov byte [nv_gal], 1
    jmp short ..@nv_mst0
.mv:
    mov dl, 1                   ; (the arrows by SCANCODE: 19.12.2)
    cmp ah, 50h                 ; Down
    je .m
    mov dl, 0FFh
    cmp ah, 48h                 ; Up
    jne .x
.m:
    mov al, [nv_lsel]
    push ax
    add al, dl
    cmp al, 0FFh
    jne .m1
    mov al, [nv_ln]
    dec ax
.m1:
    cmp al, [nv_ln]
    jb .m2
    xor al, al
.m2:
    mov [nv_lsel], al
    pop ax
    call nv_lflip
    mov al, [nv_lsel]
    jmp nv_lflip
.back:
    mov al, [nv_lback]
    cmp al, 0FFh
    je .fl
    mov [nv_gal], al
    mov byte [nv_mst], 0
.x:
    ret
.fl:
    mov al, RRMO_SYSTEM
    jmp nv_mreq
.slot:                          ; -> AL the selection's slot, ES = STATE
    mov bl, [nv_lsel]
    xor bh, bh
    mov al, [nv_lslot + bx]
    mov es, [rr_ctx + RRC_STATE]
    ret

; ms_rs0 - THE RUN'S RAM for the page's names: ms_ram, [ms_rs] 0 if none
ms_rs0:
    call ms_ram
    jnc .x
    mov word [ms_rs], 0
.x:
    ret

MS_VERBS                        ; ms_verbs (rrmsngen.inc: rrmsn.TYPES)
nv_s_lmsn:  db 'MISSIONS ', 0
nv_s_ldone: db '/6   DONE ', 0
nv_s_lnone: db 'NO MISSIONS', 0
nv_s_lkeys: db 'ENTER MAP   DEL ABANDON   ESC BACK', 0
nv_s_lask:  db 'ABANDON? Y/N', 0
nv_s_lgt:   db '> ', 0
nv_s_l2:    db '  ', 0
nv_s_lprep: db ' TO ', 0, ' AT ', 0, ' IN ', 0  ; (rrmsn.prep: 0 1 2)
nv_s_lhere: db 'HERE', 0
nv_s_ljmp:  db ' JUMPS', 0
nv_s_lstay: db 'STAY IN SYSTEM  ', 0
nv_s_lcargo: db 'CARGO ABOARD  ', 0
nv_s_lstep: db 'STEP ', 0
nv_s_lof:   db ' OF ', 0
nv_s_lexp:  db 'EXPIRES IN ', 0
nv_s_lcr:   db ' CR', 0
nv_lhs:     db 0, 0, 0, 0       ; nv_lrow's HOT SPANS: first cell, end cell
MS_BANDS                        ; ms_bandt, ms_bands (rrmsngen.inc: rrmsn.BANDS)
