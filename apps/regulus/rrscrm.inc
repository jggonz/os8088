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
; transparent text); a move of the selection puts the two entries' rows.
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
    xor ax, ax
    xor bx, bx
    mov cx, [G(RRG_SW)]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov dx, [G(RRG_SH)]
    call nv_fill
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
    or al, al
    jnz nv_lkeys
    mov di, nv_gtb
    mov si, nv_s_lnone
    call nv_gcats
    mov ax, 2
    call nv_lrow
; nv_lkeys - the keys row (the screen's last): ENTER MAP  DEL ABANDON  ESC,
; or the question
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
; NV_LW cells from the left edge, one put: AH 1 INVERSE (the selection: the choice's roles,
; nv_mrow's - reversed on a 1bpp card too). Clobbers all but DS
nv_lrow:
    push ax
    mov cx, NV_LW
    call nv_lset0
    push ds
    pop es
    mov si, nv_gtb
    mov cx, [nv_lw]
    xor dx, dx
    call nv_gstr
    mov word [nv_lpt], 8
    pop ax
    or ah, ah
    jz .p
    mov byte [nv_lpap], NVC_SPAP
    mov byte [nv_link2], NVC_SINK
.p:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    xchg ax, bx
    xor ax, ax
    jmp nv_tline

; nv_lent - AL = an entry of the page: its three rows (2 + 3 x AL) - NAME and
; the giver's faction; > VERB and the target node; the lanes left and the
; pay - inverse when it is the selection. Keeps AX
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
    mov byte [di], ' '
    inc di
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [nv_le]
    mov al, [es:bx + ML_GNODE]
    call ms_nfac
    mov si, nv_fname
    call nv_gnth
    call nv_gcats
    mov al, [nv_lr]
    call .row
    mov di, nv_gtb              ; > VERB NODE
    mov si, nv_s_lgt
    call nv_gcats
    mov al, [nv_ltyp]
    mov si, ms_verbs
    call nv_gnth
    call nv_gcats
    mov byte [di], ' '
    inc di
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [nv_le]
    mov al, [es:bx + ML_TNODE]
    call nv_gcatn
    mov es, [rr_ctx + RRC_STATE] ; (2026-12-11) IN THIS SYSTEM: its POI
    mov bx, [nv_le]
    mov al, [es:bx + ML_TNODE]
    cmp al, [es:RRST_RUN + RRRN_NODE]
    jne .nh
    call nv_ltpoi
    cmp al, 0FFh
    je .nh
    push di
    mov bl, al
    call nv_poiname
    pop di
    mov si, nv_s_lat
    call nv_gcats
    mov si, nv_nbuf
    call nv_gcats
.nh:
    mov al, [nv_lr]
    inc ax
    call .row
    mov di, nv_gtb              ;   LANES  PAY CR
    mov si, nv_s_l2
    call nv_gcats
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [nv_le]
    push word [es:bx + ML_PAY]
    mov al, [es:bx + ML_LANES]
    mov si, nv_s_lin
    cmp al, ML_INSYS
    je .ls
    mov si, nv_s_lnol
    cmp al, ML_NOLIM
    je .ls
    xor ah, ah
    call nv_sdec
    mov si, nv_s_lanes
.ls:
    call nv_gcats
    mov si, nv_s_l2
    call nv_gcats
    pop ax
    call nv_sdec
    mov si, nv_s_lcr
    call nv_gcats
    mov al, [nv_lr]
    add al, 2
    call .row
    pop ax
    ret
.row:
    mov ah, [nv_linv]
    jmp nv_lrow

; nv_lname - AL = a header's pool index, DI -> 16 bytes of ours: its NAME
; (ms_name), DI past it; nv_ltyp its type. CF=1 none. Clobbers AX BX CX DX SI
nv_lname:
    mov byte [nv_ltyp], 0
    call ms_name
    jc .x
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
    mov byte [nv_gal], 0
    mov byte [nv_mst], 0
    ret
.ng:
    inc ax
    mov [nv_gwant], al
    mov byte [nv_gal], 1
    mov byte [nv_mst], 0
    ret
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
    call nv_lent
    mov al, [nv_lsel]
    jmp nv_lent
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
    RR_SVC RRSV_MODEREQ
    ret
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
nv_s_lkeys: db 'ENTER MAP  DEL ABANDON  ESC', 0
nv_s_lask:  db 'ABANDON? Y/N', 0
nv_s_lgt:   db '> ', 0
nv_s_l2:    db '  ', 0
nv_s_lin:   db 'IN SYSTEM', 0
nv_s_lnol:  db '-', 0
nv_s_lanes: db ' LANES', 0
nv_s_lcr:   db ' CR', 0
nv_s_lat:   db ': ', 0
