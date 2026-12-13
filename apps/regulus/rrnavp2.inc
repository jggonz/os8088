; =============================================================================
; os8088 - apps/regulus/rrnavp2.inc - NAV's SCREENS, part two (Wave N6): the
; entry, the console form, the viewfinder, the hails, the keys, the dock
; screen and the map. %included by rrscr.asm after rrnavp.inc; DS = this
; module throughout (rrnavp.inc's head says why)
; =============================================================================

; nv_elen - ES:SI at an entry's fields -> CX = the bytes to its end (the
; end byte too), AL = its options
nv_elen:
    mov di, si
    xor dx, dx
.f:
    mov al, [es:di]
    inc di
    or al, al
    jz .p
.v:
    cmp byte [es:di], 0
    je .v1
    inc di
    jmp short .v
.v1:
    inc di
    jmp short .f
.p:
    cmp byte [es:di], 0
    je .p1
    inc di
    jmp short .p
.p1:
    inc di
.o:
    mov al, [es:di]
    inc di
    or al, al
    jz .e
    inc dx
.ol:
    cmp byte [es:di], 0
    je .o1
    inc di
    jmp short .ol
.o1:
    add di, 2
    jmp short .o
.e:
    mov cx, di
    sub cx, si
    mov al, dl
    ret

; nv_engaged - CF=1 while an enemy in contact is inside ESCAPE_HU or hit you
; within JAM_T: the drive's own JAMMED test. "In combat" for the panel: the
; viewfinder never blinds a player who is fighting (17.12)
nv_engaged:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jz .n
    cmp byte [es:NV + NVB_JAM], 0
    jne .y
    cmp word [es:FS_range], NV_ESCAPE_HU
    jae .n
.y:
    stc
    ret
.n:
    clc
    ret

; nv_popen - AH = the situation (RRPS_*), BL, BH = the entry's kind and id,
; DL = its POI (the live fields' and the picture's; 0FFh none): the FORM the
; situation table says (rrnav.SITUATIONS: nv_sit; a viewfinder while
; engaged is the console form - unless a fight's second S asked for the
; full scan, nv_pfull), the panel record written (17.12), the form opened. A
; COMPACT SCAN standing when a viewfinder opens STANDS (nv_chold): its
; pixels stay on the card and VID keeps out, and the viewfinder's close puts
; it back as it was (nv_hrest) - the return redraws the view, nothing else.
; CF=1: no entry (nothing changed)
nv_popen:
    push ax
    mov ax, [nv_psit]           ; (what stands: nv_hold, nv_hback)
    mov [nv_hold], ax
    mov ax, [nv_psit + 2]
    mov [nv_hold + 2], ax
    pop ax
    mov [nv_psit], ah
    mov [nv_ppoi], dl
    mov [nv_pkind], bl
    mov [nv_pkid], bh
    call nv_tfind
    jnc .ok
    mov byte [nv_pfull], 0
    jmp nv_hback                ; (CF stays 1)
.ok:
    push si
    mov bl, [nv_psit]
    xor bh, bh
    mov al, [nv_sit + bx - 1]
    cmp al, RRPF_VIEW
    jne .fc
    cmp byte [nv_pfull], 0      ; (the full scan asked for: a viewfinder)
    jne .fv
    call nv_engaged
    mov al, RRPF_CONSOLE
    jc .fc
    mov al, RRPF_VIEW
.fv:
    cmp byte [nv_pform], RRPF_CONSOLE
    jne .fc
    mov byte [nv_chold], 1      ; THE COMPACT SCAN stands under the full one
    jmp short .fm
.fc:
    push ax
    call nv_cclose              ; (a console form up: down first)
    pop ax
.fm:
    mov byte [nv_pfull], 0
    mov [nv_pform], al
    call nv_live                ; the LIVE fields -> nv_lvb, nv_lvn
    pop si
    mov es, [rr_ctx + RRC_MODELS]
    mov ax, [es:si]
    mov [nv_ppic], ax           ; (and nv_ppid)
    push si
    call nv_ppick
    pop si
    mov es, [rr_ctx + RRC_MODELS]
    add si, 2
    mov dx, es                  ; DX = MODELS
    mov es, [rr_ctx + RRC_SCENE]
    mov di, RRSP + RRSP_TEXT
    cld
    push ds
    mov ds, dx
.t:
    lodsb                       ; the title
    stosb
    or al, al
    jnz .t
    pop ds
    push si
    mov si, nv_lvb              ; the live fields
    mov cx, [nv_lvn]
    rep movsb
    pop si
    push es
    mov es, dx
    push di
    push dx
    call nv_elen                ; the rest: fields, paragraph, options
    pop dx
    pop di
    pop es
    mov [nv_pnopt], al
    push ds
    mov ds, dx
    rep movsb
    pop ds
    mov ax, di
    sub ax, RRSP + RRSP_TEXT
    mov [es:RRSP + RRSP_LEN], ax
    inc byte [nv_pser]
    jnz .s
    inc byte [nv_pser]
.s:
    mov al, [nv_pser]
    mov [es:RRSP + RRSP_SERIAL], al
    mov al, [nv_pform]
    mov [es:RRSP + RRSP_FORM], al
    mov al, [nv_psit]
    mov [es:RRSP + RRSP_SIT], al
    xor al, al
    cmp byte [nv_pnopt], 0
    je .f
    inc ax                      ; RRSPF_CHOICE
.f:
    mov [es:RRSP + RRSP_FLAGS], al
    mov ax, [nv_ppic]
    mov [es:RRSP + RRSP_PIC], ax
    mov byte [es:RRSP + RRSP_ANSWER], 0
    mov byte [nv_pchoice], 1
    mov byte [nv_ppage], 0
    mov byte [nv_vst], 0
    mov byte [nv_fbase], 0
    cmp byte [nv_pform], RRPF_CONSOLE
    jne .v
    call nv_copen
    clc
    ret
.v:
    mov al, RRMO_PANEL          ; the VIEWFINDER: the mode PANEL (no tick)
    call nv_mreq
    clc
    ret

; nv_hback - the panel's situation, POI, kind and id back to what stood
; before nv_popen (nv_hold). Flags kept
nv_hback:
    mov ax, [nv_hold]
    mov [nv_psit], ax
    mov ax, [nv_hold + 2]
    mov [nv_psit + 2], ax
    ret

; nv_hrest - a viewfinder down: a COMPACT SCAN held under it (nv_chold) is
; the panel again, as it stood - its situation and the record's; its pixels
; never left the card and RRSI_CONS never went to 0. A mode set since (a
; generation of its own) took it: then VID has the block again
nv_hrest:
    cmp byte [nv_chold], 0
    je .x
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [G(RRG_GEN)]
    cmp al, [nv_pgen]
    jne nv_hdrop2
    mov byte [nv_chold], 0
    call nv_hback
    mov byte [nv_pform], RRPF_CONSOLE
    mov ax, [nv_now]            ; (a fight's 8 s again, from here)
    mov [nv_pt0], ax
    mov al, [nv_pser]
    mov [es:RRSP + RRSP_SERIAL], al
    mov byte [es:RRSP + RRSP_FORM], RRPF_CONSOLE
    mov al, [nv_psit]
    mov [es:RRSP + RRSP_SIT], al
.x:
    ret
; nv_hdrop2 - no compact scan held any more (ES = SCENE): the block VID's
nv_hdrop2:
    mov byte [nv_chold], 0
    mov byte [es:RRSI + RRSI_CONS], 0
    ret

; nv_live - the LIVE fields of the entry about to open into nv_lvb (key,
; text, NUL each), nv_lvn its bytes: a POI's RANGE (thousands of km) and
; DANGER (its zone's), worked out where you are; a ship's HULL and SHIELD
; as they are now (the instrument block's), in a fight
nv_live:
    push ds
    pop es
    mov di, nv_lvb
    cmp byte [nv_pkind], RRT_TK_POD ; a POD's CARGO lines (rrpod.inc)
    jb .np
    ja .fd
    call nv_plive
    jmp .x
.fd:
    call nv_flive               ; a debris FIELD's LOADS, SCRAP (17.12.5)
    jmp .x
.np:
    cmp byte [nv_pkind], RRT_TK_POI
    jne .sh
    mov bl, [nv_ppoi]
    push di
    mov ax, ds
    mov es, ax
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    call nv_rngz                ; AX = range K, DL = danger (STATE, ES ours)
    pop ds
    pop di
    push ds
    pop es
    push dx
    mov byte [di], RRT_F_RANGE
    inc di
    mov es, [rr_ctx + RRC_STATE]
    mov dl, [nv_ppoi]           ; THE POI THAT IS HERE: its REAL distance
    cmp dl, [es:NV + NVB_HERE]  ; (17.12.5, rrnav.here_range)
    push ds
    pop es
    jne .rk
    call nv_hrng
    jmp short .rd
.rk:
    call nv_sdec
    mov si, nv_s_kkm
    call .cp
.rd:
    pop dx
    mov byte [di], RRT_F_DANGER
    inc di
    mov si, nv_s_low
    cmp dl, 24
    jbe .d
    mov si, nv_s_mod
    cmp dl, 64
    jbe .d
    mov si, nv_s_high
.d:
    call .cp
    call nv_lskim               ; (27.12) a GAS GIANT's passes left
    jmp short .x
.sh:
    cmp byte [nv_pkind], RRT_TK_SHIP
    jne .x
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:FS_flags], FSF_ENEMY  ; THE FACTION FLYING IT (RR_ABI 102,
    jz .ct                      ; 19.11.3): its LIVERY's when it flies one
    mov al, [es:FS_elivery]     ; (11.6.3, bits 2-5), else its PILOT's
    shr al, 1                   ; (rrtk_pfac, 21.2), else no line
    shr al, 1
    jnz .fn
    mov bl, [es:FS_epilot]
    cmp bl, RRTK_NPID
    jae .pl
    xor bh, bh
    mov al, [rrtk_pfac + bx]
.fn:
    or al, al
    jz .pl
    cmp al, NV_NFAC
    jae .pl
    mov byte [di], RRT_F_FACTION
    inc di
    push es
    push ds
    pop es
    mov si, nv_fname
    call nv_fdock.nth           ; (the name, its NUL; DI past it)
    pop es
.pl:
    call nv_spil                ; ITS PILOT (19.11.4)
.ct:
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jnz .hs                     ; (RR_ABI 116, 22.15.3: OBJECT in a run - a
    test byte [es:FS_flags], FSF_CIVIL ; civil ship's hull and shield too;
    jz .ar                      ; a Skirmish's never, as before)
.hs:
    mov si, RRSI + RRSI_EHULL
    mov al, RRT_F_HULL
    call .vm
    mov si, RRSI + RRSI_ESHIELD
    mov al, RRT_F_SHIELD
    call .vm
.ar:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:FS_flags], FSF_ENEMY
    jz .x
    call nv_sarm                ; ITS WEAPONS AND THREAT (19.11.4)
.x:
    sub di, nv_lvb
    mov [nv_lvn], di
    ret
.vm:                            ; AL = the key, SI -> dw value, dw max (SCENE)
    push ds
    pop es
    stosb
    mov es, [rr_ctx + RRC_SCENE]
    mov ax, [es:si]
    push word [es:si + 2]
    call nv_sdec
    mov byte [di], '/'
    inc di
    pop ax
    call nv_sdec
    mov byte [di], 0
    inc di
    ret
.cp:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .cp
    ret

; nv_lskim - (REGULUS-SPEC 27.12) a run's GAS GIANT's LIVE line, nv_live's:
; FUEL  SKIM n PASSES (the passes left, nv_pskim's - rrship.skim_line; SKIM
; 1 PASS) or SKIMMED DRY; nothing for any other POI. DI -> nv_lvb's next, DS
; = ours (ES any: nv_hrng leaves STATE there - ES = ours on the way out).
; Clobbers AX BX CX DX SI; DI advanced
nv_lskim:
    push ds
    pop es                      ; (the thunk reads its pointer through ES)
    mov al, [nv_ppoi]
    push di
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    call nv_pskim               ; (the export: ES = ours)
    pop ds
    pop di
    jnc .x
    mov byte [di], RRT_F_FUEL
    inc di
    mov si, nv_s_sdry
    or ah, ah
    jz .c
    push ax
    mov si, nv_s_skim1
    call nv_live.cp
    dec di
    pop ax
    push ax
    mov al, ah
    xor ah, ah
    call nv_sdec
    mov si, nv_s_skim2
    call nv_live.cp
    pop ax
    dec ah                      ; (1 PASS)
    jz .x
    dec di
    mov si, nv_s_skim3
.c:
    jmp nv_live.cp
.x:
    ret
nv_s_sdry:  db 'SKIMMED DRY', 0
nv_s_skim1: db 'SKIM ', 0
nv_s_skim2: db ' PASS', 0
nv_s_skim3: db 'ES', 0

; nv_spil - a ship's PILOT, LIVE (19.11.4): ES = STATE, DI -> nv_lvb's next
; field (DS = ours) -> the PILOT field of FS_epilot's name (NV_PNAMES; an id
; past the table its first, as VID's portrait; 0 nobody: no line), the
; DRONE hull's (RRT_DRONE) with ' (REMOTE)'. ES kept; clobbers AX SI
nv_spil:
    mov al, [es:FS_epilot]
    or al, al
    jz .x
    push es
    push ds
    pop es
    mov byte [di], RRT_F_PILOT
    inc di
    dec ax
    cmp al, NV_NPNAME
    jb .n
    xor al, al
.n:
    mov si, nv_pnames
    call nv_fdock.nth           ; (the name, its NUL; DI past it)
    cmp byte [nv_pkid], RRT_DRONE
    jne .p
    dec di
    mov si, nv_s_rmt
    call nv_scat
    inc di
.p:
    pop es
.x:
    ret

; nv_sarm - a ship's WEAPONS and THREAT, LIVE (19.11.4, rrtext.ship_live):
; ES = STATE (an enemy), DI -> nv_lvb's next field (DS = ours). WEAPONS: its
; two mounts by engine kind - BEAM, GUN (a beam on rounds), BOLT GUN, n
; MISSILE(S) by the rounds left - then n FLARE(S) left, ', ' between; none:
; no line. THREAT: nv_sthr's level for the hull (nv_pkid) at its tier's band
; (NV_LADB1, NV_LADB2). Clobbers AX BX CX DX SI ES (= ours)
nv_sarm:
    push bp
    mov al, [es:FS_estat + FSS_w + FSW_kind]
    mov ah, [es:FS_eammo]
    push ax                     ; [bp + 6] mount 0: kind, rounds
    mov al, [es:FS_estat + FSS_w + FSW_SIZE + FSW_kind]
    mov ah, [es:FS_eammo + 1]
    push ax                     ; [bp + 4] mount 1
    mov al, [es:FS_eflare]
    mov ah, [es:FS_etier]
    test byte [es:FS_flags], FSF_CIVIL
    jz .cv
    or ah, 80h                  ; (22.15.6: a civil ship's THREAT)
.cv:
    push ax                     ; [bp + 2] flares, tier (bit 7: civil)
    push ds
    pop es
    mov byte [di], RRT_F_WEAPONS
    inc di
    push di                     ; [bp] the value's start
    mov bp, sp
    mov ax, [bp + 6]
    call .mnt
    mov ax, [bp + 4]
    call .mnt
    mov al, [bp + 2]
    mov si, nv_s_flare
    or al, al
    jz .e
    call .cnt
.e:
    pop ax
    cmp di, ax                  ; nothing at all: no line (its key gone)
    jne .t
    dec di
    jmp short .th
.t:
    dec di                      ; the last ', ' -> its NUL
    mov byte [di - 1], 0
.th:
    pop dx                      ; DH = the tier
    pop ax
    pop ax
    pop bp
    mov al, 4                   ; (RR_ABI 116, 22.15.6) unprovoked civil:
    or dh, dh                   ; NONE - CIVIL, the list's fifth
    js .c
    mov bl, [nv_pkid]           ; THREAT: the hull's byte
    cmp bl, RRT_THRHI
    jb .h
    sub bl, RRT_THRSUB
.h:
    cmp bl, RRT_NTHR
    jae .x
    xor bh, bh
    mov al, [nv_sthr + bx]
    and dh, 7
    cmp dh, NV_LADB1
    jb .b
    shr al, 1
    shr al, 1
    cmp dh, NV_LADB2
    jb .b
    shr al, 1
    shr al, 1
.b:
    and al, 3
.c:
    mov byte [di], RRT_F_THREAT
    inc di
    mov si, nv_s_low
    jmp nv_fdock.nth            ; (LOW, MODERATE, HIGH, SEVERE in a row)
.x:
    ret
.mnt:                           ; AL = a mount's kind, AH = its rounds
    mov dl, al
    and al, FWK_MASK
    jz .r
    mov si, nv_s_beam
    cmp al, FWK_BEAM
    jne .m1
    test dl, FWK_GUN
    jz .w
    mov si, nv_s_gun
    jmp short .w
.m1:
    mov si, nv_s_bolt
    cmp al, FWK_BOLT
    je .w
    mov al, ah
    mov si, nv_s_msl
.cnt:                           ; AL = n, SI -> ' WORD': 'n WORD[S], '
    push ax
    xor ah, ah
    call nv_sdec
    call nv_scat
    pop ax
    cmp al, 1
    je .sep
    mov byte [di], 'S'
    inc di
    jmp short .sep
.w:
    call nv_scat
.sep:
    mov word [di], ' ' << 8 | ','
    inc di
    inc di
.r:
    ret

; nv_rngz - BL = a POI: AX = its range in thousands of km (su / 10, 9999 at
; most), DL = the danger of the zone it lies in. DS = STATE, ES = ours
nv_rngz:
    xor bh, bh
    call nv_poi
    push si
    mov ax, [si]
    sub ax, [NV + NVB_P]
    mov [NP_V], ax
    mov ax, [si + 2]
    sub ax, [NV + NVB_P + 2]
    mov [NP_V + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    sub ax, [NV + NVB_P + 4]
    mov [NP_V + 4], ax
    mov si, NP_V
    call nv_sq3
    call nv_isqrt
    mov [es:nv_rsu], ax         ; (the su: a HERE body's range, 17.12.5)
    xor dx, dx
    mov bx, 10
    div bx
    cmp ax, 9999
    jbe .r
    mov ax, 9999
.r:
    pop si
    push ax
    mov ax, [si]
    mov [NP_R], ax
    mov ax, [si + 2]
    mov [NP_R + 2], ax
    call nv_zone
    mov dl, al
    pop ax
    ret

; =============================================================================
; THE CONSOLE FORM, THE COMPACT SCAN (17.12): over the lower console's RIGHT
; block alone (the owner: "nav/non-viewfinder scans only take the right
; panel"), its pixels saved in MODELS first and put back at the close;
; RRSI_CONS keeps VID's instruments out of it meanwhile. SPD, NRG and the
; routing - the left block - stay live
; =============================================================================

; nv_copen - the form up: saved, drawn, VID told
nv_copen:
    mov byte [nv_cdir], 0
    call nv_cxfer
    call nv_cdraw
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSI + RRSI_CONS], 1
    mov ax, [nv_now]
    mov [nv_pt0], ax
    mov al, [G(RRG_GEN)]
    mov [nv_pgen], al
    ret

; nv_cclose - a CONSOLE form down: the blocks' pixels back (unless a mode
; set has drawn the cockpit afresh since), VID's instruments theirs again
nv_cclose:
    cmp byte [nv_pform], RRPF_CONSOLE
    jne .x
    mov al, [G(RRG_GEN)]
    cmp al, [nv_pgen]
    jne .n
    mov byte [nv_cdir], 1
    call nv_cxfer
.n:
    mov byte [nv_pform], 0
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSI + RRSI_CONS], 0
    mov byte [es:RRSP + RRSP_SERIAL], 0
.x:
    ret

; nv_cxfer - the two blocks' card bytes, every page: saved into MODELS
; (nv_cdir 0) or put back (1). Mode 0Dh a plane at a time (the read map,
; the map mask), both put back at rest after
nv_cxfer:
    mov word [nv_sv], NVP_SAVE
    mov ax, [nv_pg0]
    call .pg
    mov ax, [nv_pg1]
    or ax, ax
    jz .x
    call .pg
.x:
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .y
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    mov dx, 3CEh
    mov ax, 0004h
    out dx, ax
.y:
    ret
.pg:
    mov [nv_cseg], ax
    mov si, [nv_ly]
    add si, LY_CR
.box:
    mov ax, [si + 2]
    mov [nv_r], ax
    mov ax, [si + 6]
    mov [nv_rows], ax
    mov ax, [si]
    mov cl, [nv_cpb]
    xor ch, ch
    mul cx
    mov [nv_px], ax             ; (card bytes from here on)
    mov ax, [si + 4]
    mul cx
    mov [nv_pw], ax
.row:
    call nv_poll
    mov ax, [nv_r]
    call nv_crow
    add di, [nv_px]
    mov bl, 1                   ; the plane's bit: 1 (8, 4, 2, 1 in mode 0Dh)
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .go
    mov bl, 8
.pl:
    mov dx, 3C4h                ; the map mask (a put back)...
    mov al, 2
    mov ah, bl
    out dx, ax
    mov dl, 0CEh                ; ...and the read map (a save)
    mov al, 4
    mov ah, 3
    cmp bl, 8
    je .rm
    dec ah
    cmp bl, 4
    je .rm
    dec ah
    cmp bl, 2
    je .rm
    dec ah
.rm:
    out dx, ax
.go:
    push di
    mov cx, [nv_pw]
    mov si, [nv_sv]
    add [nv_sv], cx
    mov ax, [nv_cseg]
    mov dx, [rr_ctx + RRC_MODELS]
    cld
    push ds
    cmp byte [nv_cdir], 0
    jne .rs
    mov es, dx                  ; card -> MODELS
    xchg si, di
    mov ds, ax
    rep movsb
    jmp short .d
.rs:
    mov es, ax                  ; MODELS -> card
    mov ds, dx
    rep movsb
.d:
    pop ds
    pop di
    shr bl, 1
    jnz .pl
    inc word [nv_r]
    dec word [nv_rows]
    jnz .row
    ret

; nv_mxfer - the 20-cell MESSAGE SLOT's card bytes, every page: saved into
; MODELS (nv_cdir 0) or put back (1) - the viewfinder writes its hint there
; and the cockpit stands round a panel (the row's RRMF_CKPT), so it is put
; back as it was, VID's cache of it true
nv_mxfer:
    mov si, [nv_ly]
    mov ax, [si + LY_MX]
    mov [nv_mrect], ax
    mov ax, [si + LY_MY]
    mov [nv_mrect + 2], ax
    mov word [nv_mrect + 4], 20
    mov word [nv_mrect + 6], 8
    mov word [nv_sv], NVP_MSAVE
    mov ax, [nv_pg0]
    call .pg
    mov ax, [nv_pg1]
    or ax, ax
    jz .x
    call .pg
.x:
    jmp nv_cxfer.x
.pg:
    mov [nv_cseg], ax
    mov si, nv_mrect
    jmp nv_cxfer.box

; nv_cdraw - THE COMPACT SCAN: its title bar over the right block, the flow
; - the fields (a ship's: what a fight wants, nv_fsel), then the paragraph -
; through its lines, to what fits, and the FOOT, what the next S does (the
; owner's S rule, 17.12); every row of the block written once
nv_cdraw:
    call nv_ptitle
    mov byte [nv_pnpg], 1
    mov si, [nv_ly]
    mov ax, [si + LY_CR]
    mov bx, [si + LY_CR + 2]
    mov cx, [si + LY_CR + 4]
    mov dx, [si + LY_TH]
    call nv_title
    call nv_fstart
    mov byte [nv_fstop], 3
    mov word [nv_ttl], 0FFFFh
    mov word [nv_fskip], 0
    mov byte [nv_pchoice], 0
    xor ax, ax                  ; A SHIP's compact scan: its hull, shield,
    cmp byte [nv_pkind], RRT_TK_SHIP    ; weapons, speed and threat (the
    jne .s                      ; owner: "scan ... weapons, hull, shields")
    mov ax, NVP_FSHIP
.s:
    mov [nv_fsel], ax
    mov si, [nv_ly]             ; (the block less its foot line: nv_mrect)
    mov di, nv_mrect
    push ds
    pop es
    add si, LY_CR
    cld
    movsw
    movsw
    movsw
    lodsw
    mov si, [nv_ly]
    sub ax, [si + LY_PT]
    stosw
    mov ax, [si + LY_TH]
    mov si, nv_mrect
    call nv_cblk
    mov word [nv_fsel], 0
    mov si, [nv_ly]             ; THE FOOT: the block's last line, in the
    mov cx, [si + LY_CR + 4]    ; labels' colour
    call nv_lset
    mov byte [nv_link2], NVC_LAB
    mov cx, [nv_lw]
    call nv_cells
    dec cx
    mov si, nv_s_cfsk           ; (a Skirmish's, a pod's: S closes it)
    cmp byte [nv_pkind], RRT_TK_POD ; (and a field's)
    jae .f
    cmp byte [nv_rep + NVR_MODE], RRMO_FLIGHT
    je .f
    mov si, nv_s_cfoot
.f:
    push ds
    pop es
    mov dx, 1
    call nv_gstr
    mov si, [nv_ly]
    mov ax, [si + LY_CR]
    mov bx, [si + LY_CR + 2]
    add bx, [si + LY_CR + 6]
    sub bx, [si + LY_PT]
    jmp nv_tline

; nv_cblk - SI -> a block (x, y, w, h), AX = its rows already drawn: its
; lines from there, then the rows over at its foot, blank
nv_cblk:
    mov [nv_cbk], si
    mov [nv_cofs], ax
    mov cx, [si + 6]
    sub cx, ax
    mov ax, cx
    xor dx, dx
    mov bx, [nv_ly]
    div word [bx + LY_PT]
    mov [nv_crem], dx
    mov dx, ax
    mov si, [nv_cbk]
    mov ax, [si]
    mov bx, [si + 2]
    add bx, [nv_cofs]
    mov cx, [si + 4]
    call nv_fbox
    mov si, [nv_cbk]
    mov ax, [si]
    mov bx, [si + 2]
    add bx, [si + 6]
    mov dx, [nv_crem]
    sub bx, dx
    mov cx, [si + 4]
    mov byte [nv_ppap], NVC_BG
    jmp nv_fill

; nv_ptitle - nv_tb = SCAN or COMM and the entry's title
nv_ptitle:
    mov si, nv_s_dock
    cmp byte [nv_pkind], 0      ; (the dock screen's: kind 0)
    je .t
    mov si, nv_s_scan
    cmp byte [nv_pkind], RRT_TK_POD ; (a pod's, a field's: a SCAN)
    jae .t
    cmp byte [nv_pkind], RRT_TK_HAIL
    jb .t
    mov si, nv_s_comm
.t:
    mov es, [rr_ctx + RRC_SCENE]
    mov di, RRSP + RRSP_TEXT
    jmp nv_tbset

; nv_cupd - every SYSTEM and JUMP frame: the console form's life. Down when
; its row is not SYSTEM's, at a mode set, and by its situation: a POI's when
; the overlay is no longer in effect or the crosshair has left it (COS_KEEP),
; a fight's after 8 s or with the contact gone - NO threat closes it, not a
; lock, a missile or a hit (REGULUS-SPEC 17.12.2; the owner 2026-12-08). Up, a POI's, when the overlay is in effect and the
; crosshair is on the selection (COS_PICK) and it was not put away by hand.
; NAV MODE ENTERED (the overlay rose since the last frame: 17.12.6) puts a
; compact SCAN away - every kind but a hail's (a COMM)
nv_cupd:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:NV + NVB_FLAGS]
    and al, NVF_OVERLAY
    xchg al, [nv_lovr]
    cmp al, [nv_lovr]
    jae .n0                     ; (not risen)
    mov al, [nv_pkind]
    cmp al, RRT_TK_HAIL         ; POI 1, SHIP 2: a scan
    jb .n1
    cmp al, RRT_TK_POD          ; HAIL, PIRATE, TPL: a comm, kept; POD,
    jb .n0                      ; FIELD: a scan
.n1:
    call nv_cclose              ; (nothing unless a console form is up)
    mov es, [rr_ctx + RRC_STATE]
.n0:
    mov bl, [es:NV + NVB_SEL]
    cmp bl, [nv_pdis]
    je .d0
    mov byte [nv_pdis], 0FFh    ; (put away: until the selection moves)
.d0:
    cmp byte [nv_pform], RRPF_CONSOLE
    jne .auto
    mov al, [G(RRG_GEN)]
    cmp al, [nv_pgen]
    jne .cl
    mov al, [nv_rep + NVR_MODE]
    cmp al, RRMO_FLIGHT         ; (a Skirmish's scan: nv_skir)
    je .fl
    cmp al, RRMO_SYSTEM
    jne .cl
.fl:
    mov ax, [nv_now]
    sub ax, [nv_pt0]
    cmp byte [nv_pkind], RRT_TK_POD ; A POD's or a FIELD's scan: its time,
    jb .fl1                     ; or the thing gone (taken, fenced, a jump)
    cmp ax, NVP_CTIME
    jae .cl
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_podi]
    mov ah, FST_SIZE
    mul ah
    mov si, ax
    mov al, [nv_podk]
    cmp [es:FS_thing + si + FST_tkind], al
    jne .cl
    ret
.fl1:
    cmp byte [nv_psit], RRPS_POI
    jne .fight
    mov cl, [nv_ppoi]           ; THE LOCAL THING's scan (17.12.3: HERE is
    cmp cl, [es:NV + NVB_HERE]  ; never the selection): its time alone
    jne .fl2
    cmp ax, NVP_CTIME
    jae .cl
    ret
.fl2:
    call .over
    jc .cl
    cmp bl, [nv_ppoi]
    jne .cl
    cmp ax, NV_COS_KEEP
    jl .cl
    ret
.fight:
    mov ax, [nv_now]
    sub ax, [nv_pt0]
    cmp ax, NVP_CTIME
    jae .cl
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:FS_flags], FSF_ENEMY  ; (OBJECT, 22.15.3: a Skirmish's,
    jz .cl                      ; a system's, a civil ship's alike)
    ret
.cl:
    jmp nv_cclose
.auto:
    cmp byte [nv_pform], 0
    jne .x
    cmp byte [nv_rep + NVR_MODE], RRMO_SYSTEM
    jne .x
    call .over
    jc .dw
    cmp bl, [nv_pdis]
    je .dw
    cmp ax, NV_COS_PICK
    jl .dw
    cmp bl, [nv_pdws]           ; THE DWELL (N6): the crosshair on it for
    je .d1                      ; NVP_DWELL ticks - a nose sweeping past
    mov [nv_pdws], bl           ; POIs opens no form (its open is a frame of
    mov ax, [nv_now]            ; a million cycles and more)
    mov [nv_pdw0], ax
    ret
.d1:
    mov ax, [nv_now]
    sub ax, [nv_pdw0]
    cmp ax, NVP_DWELL
    jb .x
    call nv_jammed              ; (21.10) a PULSAR's system: no POI scan
    jz .x                       ; opens by itself either
    mov bh, bl
    mov dl, bl
    mov bl, RRT_TK_POI
    mov ah, RRPS_POI
    call nv_popen
.x:
    ret
.dw:
    mov byte [nv_pdws], 0FFh
    ret
; .over - CF=0: the overlay in effect and a selection: BL = it, AX = its
; cosine off the nose (the block's zs)
.over:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:NV + NVB_FLAGS], NVF_OVERLAY
    jz .no
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jnz .no
    cmp byte [es:NV + NVB_MODE], NM_AREA
    jne .no
    mov bl, [es:NV + NVB_SEL]
    cmp bl, 0FFh
    je .no
    xor bh, bh
    shl bx, 1
    mov ax, [es:NV + NVB_ZS + bx]
    shr bx, 1
    clc
    ret
.no:
    stc
    ret

; =============================================================================
; THE HAILS (17.12): a station's on arriving there, a pirate's at an
; interception - the message line and the HAIL sting; C answers
; =============================================================================

; nv_hupd - every SYSTEM and JUMP frame
nv_hupd:
    call nv_sitet               ; (22.10) a site's talk, arrived at
    call ne_scr                 ; (23.7) an encounter's, fired with no ship
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:NV + NVB_HERE]  ; ARRIVED somewhere: a station's hail
    cmp al, [nv_lhere]
    je .h1
    mov [nv_lhere], al
    call nv_hdrop
    cmp al, 0FFh
    je .h1
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SKIRM  ; (18.26.5) A
    jnz .h1                     ; SKIRMISH is its fight: no station hails
    mov bh, al
    push bx                     ; (a station that has hailed you this run
    mov bl, al                  ; raises no hail: REGULUS-SPEC 20.7 - outside
    call nv_greeted             ; a run CF=1 too, so test the run first)
    pop bx
    jnc .h0
    push bx
    call nv_grun
    pop bx
    jnc .h1
.h0:
    mov bl, RRT_TK_HAIL
    push bx
    call nv_tfind
    pop bx
    jc .h1
    mov ax, NVP_HDELAY
    call nv_hset
.h1:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:NV + NVB_FLAGS] ; CONTACT rose: the interception's sting,
    and al, NVF_CONTACT         ; and a pirate's hail
    cmp al, [nv_lcon]
    je .h2
    mov [nv_lcon], al
    or al, al
    jz .h2
    mov al, RRSTG_ICPT
    call nv_sting
    mov es, [rr_ctx + RRC_STATE]    ; (18.26.5, the owner 2026-12-13: "I'm
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SKIRM  ; getting HAILED in
    jnz .h2                     ; QUICK SKIRMISH") its enemy fights, unhailed
    mov bx, RRT_TK_PIRATE
    mov ax, NVP_PDELAY
    call nv_hset
.h2:
    cmp byte [nv_rep + NVR_MODE], RRMO_SYSTEM   ; A KILL ENDS ITS PILOT'S
    jne .h4                     ; HAIL (the owner, Q182: "They are not there
    mov es, [rr_ctx + RRC_SCENE] ; to hail"): the packet's every tick's
    test word [es:RRSX + RRSX_FEV], FEV_E_DEAD  ; events (a SYSTEM frame's
    jz .h4                      ; own; JUMP's is the last one's) - the
    cmp byte [nv_hk], RRT_TK_PIRATE ; pilot's hail, raised or pending, is
    jne .h5                     ; dropped (the line, C:ANSWER), and a
    call nv_hdrop               ; console form of it shut; a station's
.h5:                            ; stands
    cmp byte [nv_pkind], RRT_TK_PIRATE
    jne .h4
    call nv_cclose
.h4:
    cmp byte [nv_hk], 0
    je .x
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:NV + NVB_MODE]  ; (gone: the hail with you - a SPOOL, the
    cmp al, NM_DROP             ; jump, a lane. NOT the DROP: an arrival is
    je .h6                      ; NM_DROP the tick HERE changes, and its
    cmp al, NM_SPOOL            ; hail was dropped the frame it was set -
    jae nv_hdrop                ; no station hailed an in-system jump's
.h6:                            ; arrival, 17.12)
    mov ax, [nv_now]
    sub ax, [nv_hdue]
    js .x
    cmp byte [nv_hsaid], 0
    jne .h3
    mov byte [nv_hsaid], 1      ; RAISED: the sting, the line (nv_note)
    mov al, RRSTG_HAIL
    jmp short nv_sting
.h3:
    cmp ax, NVP_HLIFE
    jae nv_hdrop
.x:
    ret

; nv_hset - BL, BH = a hail's entry, AX = ticks until it is raised
nv_hset:
    mov [nv_hk], bx
    add ax, [nv_now]
    mov [nv_hdue], ax
    mov byte [nv_hsaid], 0
    ret
nv_hdrop:
    mov word [nv_hk], 0
    mov byte [nv_hsaid], 0
    ret
; nv_sting - AL = RRSTG_*: SND plays it at its next poll (14.3)
nv_sting:
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSP + RRSP_STING], al
    ret

; =============================================================================
; THE KEYS (17.5): X (SCAN: S until 19.12.1), C, M, I, H, R, G, Esc in SYSTEM;
; the screens' own
; =============================================================================

; nv_ksys - AX = a key in SYSTEM
nv_ksys:
    cmp al, 27
    jne .l
    cmp byte [nv_pform], RRPF_CONSOLE
    jne .x
    mov al, [nv_ppoi]           ; Esc puts a console form away (and SHL
    mov [nv_pdis], al           ; does not leave on it)
    call nv_cclose
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSP + RRSP_HOLD], 1
.x:
    ret
.l:                            ; (by SCANCODE, rrkeys.inc: with Ctrl
    cmp ah, RRKY_SCAN           ; - the alt mount - held too, 19.12.2)
    je nv_kscan                 ; X: SCAN (S until WASD, 19.12.1)
    cmp ah, RRKY_HAIL
    je nv_kcomm
    cmp ah, RRKY_HOLD           ; I: the inventory (19.12; rrscri.inc)
    je nv_kinv
    cmp ah, RRKY_HELP           ; F1, H: the tutorial pages (19.12, 19.12.2;
    je .h                       ; rrscri.inc)
    cmp ah, RRKY_HELP_2
.h:
    je nv_khelp
    cmp ah, RRKY_SALVAGE        ; R: THE SALVAGE KEY (12.10.10; rrpod.inc)
    je nv_ksalv
    mov al, 2                   ; L: the missions' LOG page (24.13)
    cmp ah, RRKY_LOG
    je .m
    mov al, 0                   ; M: the system map, G: the galaxy's (18.19)
    cmp ah, RRKY_MAP
    je .m
    inc ax
    cmp ah, RRKY_GALAXY
    jne .x
.m:
    mov ah, al
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jnz nv_refuse               ; (no map in a fight: NAV OFFLINE)
    or ah, ah
    jz .m1
    push ax
    call nv_grun                ; (no run, no galaxy: SILENCE - 17.6.1, NO
    pop ax                      ; GALAXY CHART retired)
    jc .x
.m1:
    mov [nv_gal], ah
    mov byte [nv_lback], 0FFh   ; (the log's Esc: back to flight)
    call nv_cclose
    mov byte [nv_mst], 0
    mov al, RRMO_MAP
    jmp nv_mreq

; nv_refuse - AL = an RF_* (NAV OFFLINE by default): the message line's
; refusal and its tone, by the tick's own path (NP_RF)
nv_refuse:
    mov al, NVRF_OFFLINE
nv_refuse2:
    mov es, [rr_ctx + RRC_STATE]
    mov [es:NP_RF], al
    ret

; nv_jammed - ZF=1: THIS SYSTEM'S SCANS ARE JAMMED (REGULUS-SPEC 21.10):
; its star, POI 0 of RRST_SYS, has the PULSAR form (byte 15's low nibble
; RRBD_PULSAR; rrgal.scans_jammed). The one test every scan path asks - the
; S key's, the dwell's compact scan, the system map's short scan. Keeps all
; registers
nv_jammed:
    push ax
    push es
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SYP + 15]
    and al, 0Fh
    cmp al, RRBD_PULSAR
    pop es
    pop ax
    ret

; nv_kscan - X, the scan key (S until 19.12.1; THE S RULE, REGULUS-SPEC 17.12.2, 17.12.3): a fight's
; console form up: its FULL scan; a pod's or a hail's: down. In contact: the
; enemy's class, in the situation SCAN_FIGHT. Out of contact: a POI's compact
; scan up - that POI's DEEP scan (SCAN_DEEP); else THE POD the scanner shows
; (its compact scan); else in nav mode the selection's DEEP scan, and out of
; it, in an area, the LOCAL thing's (HERE's) COMPACT scan (the situation POI)
nv_kscan:
    cmp byte [nv_pform], RRPF_CONSOLE
    jne .o
    cmp byte [nv_pkind], RRT_TK_POD ; (a pod's, a field's scan: S puts it
    jae .c                          ; away)
    cmp byte [nv_psit], RRPS_POI    ; (a POI's compact scan: S is its FULL
    je .o                           ; scan - the compact stands under it)
    cmp byte [nv_psit], RRPS_SCAN_FIGHT
    jne .c
    mov byte [nv_pfull], 1      ; THE SECOND S in a fight (the owner's S
    mov bh, [nv_pkid]           ; rule): the enemy's FULL scan, the compact
    mov bl, RRT_TK_SHIP         ; one standing under it
    mov dl, 0FFh
    mov ah, RRPS_SCAN_DEEP
    jmp .op
.c:
    mov al, [nv_ppoi]
    mov [nv_pdis], al
    jmp nv_cclose
.o:
    call nv_jammed              ; (21.10) A PULSAR'S SYSTEM: every scan
    jnz .o1                     ; refused
    mov al, NVRF_SCANJAM
    jmp nv_refuse2
.o1:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:FS_flags], FSF_ENEMY ; (OBJECT, 22.15.3: S scans a civil
    jz .deep                    ; ship as a hostile)
    mov es, [rr_ctx + RRC_SCENE]
    mov bh, [es:RRSI + RRSI_MODEL]
    mov bl, RRT_TK_SHIP
    mov dl, 0FFh
    mov ah, RRPS_SCAN_FIGHT
    jmp short .op
.deep:
    mov bh, [nv_ppoi]
    cmp byte [nv_pform], RRPF_CONSOLE   ; (a POI's compact up: its full scan)
    je .dp
    test byte [es:NV + NVB_FLAGS], NVF_OVERLAY
    jz .out
    mov bh, [es:NV + NVB_SEL]   ; NAV MODE (17.12.5, Q93): the selection;
    cmp bh, 0FFh                ; with none, the pod
    jne .dp
    call nv_podnear
    jnc .op
    jmp short .none
.out:
    call nv_podnear             ; OUT OF NAV MODE: THE POD the scanner shows
    jnc .op                     ; (17.12.3)
    cmp byte [es:NV + NVB_MODE], NM_AREA
    jne .fld
    mov dl, [es:NV + NVB_HERE]  ; ...the LOCAL thing's compact scan (a POI
    cmp dl, 0FFh                ; form whose POI is HERE: nv_cupd's 8 s,
    je .fld                     ; not the overlay's)
    mov bh, dl
    mov bl, RRT_TK_POI
    mov ah, RRPS_POI
    jmp short .op
.fld:
    call nv_fldnear             ; ...a DEBRIS FIELD (17.12.5)
    jnc .op
    mov bh, [es:NV + NVB_SEL]   ; ...the selection's full scan
    cmp bh, 0FFh
    jne .dp
.none:
    mov al, NVRF_NODEST
    jmp nv_refuse2
.dp:
    mov bl, RRT_TK_POI
    mov dl, bh
    mov ah, RRPS_SCAN_DEEP
.op:
    cmp bl, RRT_TK_POI          ; (21.15.9, 22.14) a BEACON read: its chart
    jne .op1
    call in_bcn
.op1:
    push ax                     ; IN A RUN a hail is a CONVERSATION (20.7,
    push bx                     ; 20.8; rrscrt.inc), not the viewfinder's
    push dx
    call nv_ktalk
    pop dx
    pop bx
    pop ax
    jnc .x
    call nv_popen
    jnc .x
    mov al, NVRF_NOREPLY
    jmp nv_refuse2
.x:
    ret

; nv_skir - a SKIRMISH's frame (mode FLIGHT, RR_ABI 19): SHL's S, left in
; the link (RRSL_SSCAN), opens the enemy's class in the CONSOLE form - the
; text a SYSTEM fight's S shows (SCAN_FIGHT) - or puts it down; then the
; form's life as in a system (nv_cupd: 8 s, the enemy gone)
nv_skir:
    mov es, [rr_ctx + RRC_SCENE]
    xor al, al
    xchg al, [es:RRSL + RRSL_SSCAN]
    or al, al
    jz .u
    cmp byte [nv_pform], RRPF_CONSOLE
    je nv_cclose
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:FS_flags], FSF_ENEMY
    jz .x
    mov es, [rr_ctx + RRC_SCENE]
    mov bh, [es:RRSI + RRSI_MODEL]
    mov bl, RRT_TK_SHIP
    mov dl, 0FFh
    mov ah, RRPS_SCAN_FIGHT
    call nv_popen
.u:
    cmp byte [nv_pform], RRPF_CONSOLE
    je nv_cupd
.x:
    ret

; nv_kcomm - C: a hail raised is ANSWERED (HAIL_TAKEN); with none, here's
; station is HAILED (HAIL_STN); a console form a hail opened: down
nv_kcomm:
    cmp byte [nv_pform], RRPF_CONSOLE
    jne .o
    cmp byte [nv_pkind], RRT_TK_HAIL
    jb .o
    cmp byte [nv_pkind], RRT_TK_POD ; (a pod's, a field's scan is no hail)
    jae .o
    jmp nv_cclose
.o:
    call ne_tk                  ; (23.7) A LIVE ENCOUNTER'S SHIP: C is its talk
    jnc .x
    cmp byte [nv_hsaid], 0
    je .stn
    mov bx, [nv_hk]
    mov dl, bh
    cmp bl, RRT_TK_PIRATE
    jne .s
    mov dl, 0FFh
.s:
    call nv_hdrop
    mov ah, RRPS_HAIL_TAKEN
    jmp short .op
.stn:
    call nv_grun                ; (RR_ABI 116, 22.15.5) IN A RUN, A CIVIL
    jc .st                      ; SHIP present: C opens the traffic's chatter
    test byte [es:FS_flags], FSF_CIVIL
    jz .st
    mov al, [si_ktalk]          ; (SITECIV: the CIVILIAN kind's, the first)
    mov ah, RRTS_NONE
    xor bx, bx
    xor dx, dx
    jmp nv_tkopen
.st:
    mov es, [rr_ctx + RRC_STATE]
    mov bh, [es:NV + NVB_HERE]
    mov al, NVRF_NOREPLY
    cmp bh, 0FFh
    je nv_refuse2
    mov bl, RRT_TK_HAIL
    mov dl, bh
    mov ah, RRPS_HAIL_STN
.op:
    push ax                     ; IN A RUN a hail is a CONVERSATION (20.7,
    push bx                     ; 20.8; rrscrt.inc), not the viewfinder's
    push dx
    call nv_ktalk
    pop dx
    pop bx
    pop ax
    jnc .x
    call nv_popen
    jnc .x
    mov al, NVRF_NOREPLY
    jmp nv_refuse2
.x:
    ret

; nv_kpanel - AX = a key in the VIEWFINDER: X (the scan key), C or Esc close it; the
; arrows and PgUp, PgDn page its text - or, with options, Up and Down move
; the choice; Enter takes it
nv_kpanel:
    cmp al, 27
    je nv_vclose
    cmp ah, RRKY_SCAN
    je nv_vclose
    cmp ah, RRKY_HAIL
    je nv_vclose
    cmp al, 0Dh
    je .ent
    mov al, 1                   ; (the arrows by SCANCODE: the keypad's
                                ; with Num Lock on too, 19.12.2)
    cmp ah, 51h                 ; PgDn
    je .pg
    cmp ah, 4Dh                 ; Right
    je .pg
    mov al, 0FFh
    cmp ah, 49h                 ; PgUp
    je .pg
    cmp ah, 4Bh                 ; Left
    je .pg
    mov al, 1
    cmp ah, 50h                 ; Down
    je .ud
    mov al, 0FFh
    cmp ah, 48h                 ; Up
    jne .x
.ud:
    cmp byte [nv_pnopt], 0
    je .pg
    add al, [nv_pchoice]
    jz .x
    cmp al, [nv_pnopt]
    ja .x
    mov [nv_pchoice], al
    mov word [nv_ttl], 0FFFFh
    jmp nv_vpara
.pg:
    add al, [nv_ppage]
    js .x
    cmp al, [nv_pnpg]
    jae .x
    mov [nv_ppage], al
    call nv_vtitle
    jmp nv_vpara
.ent:
    cmp word [nv_ttl], 0FFFFh   ; (a hail still coming in: all of it now)
    je .e1
    mov word [nv_ttl], 0FFFFh
    jmp nv_vpara
.e1:
    cmp byte [nv_pnopt], 0
    je nv_vclose
    mov al, [nv_pchoice]        ; THE ANSWER (17.12): RRSP_ANSWER, and its
    mov es, [rr_ctx + RRC_SCENE] ; OUTCOME - the option's last byte
    mov [es:RRSP + RRSP_ANSWER], al
    call nv_fstart
    mov si, [nv_fsi]
    call nv_elen                ; (DI: the end; options are before it)
    mov si, [nv_fsi]
.f:
    cmp byte [es:si], 0         ; (the fields)
    je .f1
    inc si
.fv:
    cmp byte [es:si], 0
    je .fn
    inc si
    jmp short .fv
.fn:
    inc si
    jmp short .f
.f1:
    inc si
.pp:
    cmp byte [es:si], 0         ; (the paragraph)
    je .p1
    inc si
    jmp short .pp
.p1:
    inc si
    mov cl, [nv_pchoice]
.op:
    inc si                      ; (80h | n)
.ol:
    cmp byte [es:si], 0
    je .o1
    inc si
    jmp short .ol
.o1:
    inc si
    mov al, [es:si]             ; its outcome
    inc si
    dec cl
    jnz .op
    cmp al, RRT_O_DOCK
    jne .o2
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSP + RRSP_SERIAL], 0
    call nv_hdrop2              ; (the dock's mode set takes a compact scan)
    mov al, RRMO_DOCK           ; (the form stands until the dock screen's
                                ; first frame: this frame's panel is drawn)
    jmp nv_mreq
.o2:
    cmp al, RRT_O_PAY
    jne nv_vclose               ; (PAY: not built - SILENCE, 17.6.1; NO
.x:                             ; CREDITS YET retired)
    ret

; nv_vclose - the viewfinder down: SYSTEM again - with no mode set (the
; panel's row keeps the cockpit): the message slot put back, and the first
; SYSTEM packet ends R3D's window (nv_vback), which redraws the view whole
nv_vclose:
    mov es, [rr_ctx + RRC_SCENE]
    cmp byte [es:RRSL + RRSL_VBACK], 0  ; (asked already this frame - the
    jne nv_kpanel.x             ; keys' S, then the frame's own: a second
    cmp byte [nv_vst], 2        ; SYSTEM request was a MODE SET, SYSTEM after
                                ; SYSTEM - the whole cockpit drawn again)
    jb .n
    mov al, [G(RRG_GEN)]
    cmp al, [nv_pgen]
    jne .n
    mov byte [nv_cdir], 1
    call nv_mxfer
.n:
    cmp word [nv_pg1], 0        ; ONE PAGE (the CGA): R3D composes and copies
    jne .v                      ; only what it draws, so the view is put
    mov si, [nv_ly]             ; black here first - STN's st_close's rule;
    mov ax, [si + LY_VX]        ; a paged card's two views R3D makes black
    mov bx, [si + LY_VY]        ; and whole itself (r3_nvdoor). Until the
    mov cx, [si + LY_VW]        ; double request below was found this was a
    mov dx, [si + LY_VH]        ; mode set's, every adapter's whole screen
    call nv_fill
.v:
    mov byte [nv_vst], 0
    mov byte [nv_pform], 0
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_VBACK], 1  ; (NAV's word: the link, 17.21)
    mov byte [es:RRSP + RRSP_SERIAL], 0
    call nv_hrest               ; (a compact scan held under it: back)
    mov al, RRMO_SYSTEM
    jmp nv_mreq

; =============================================================================
; THE VIEWFINDER (17.12, mode PANEL): the view is the panel's - a title bar,
; the picture (R3D's sub-window, or a portrait), the fields beside it, the
; paragraph and the options under them, paged; the gaps between written
; black, so every pixel of the view is written once
; =============================================================================

; nv_vtitle - the title bar, its page n/m
nv_vtitle:
    call nv_ptitle
    mov si, [nv_ly]
    mov ax, [si + LY_VX]
    mov bx, [si + LY_VY]
    mov cx, [si + LY_VW]
    mov dx, [si + LY_TH]
    jmp nv_title

; nv_vpara - the paragraph region (QX, QY, QW, QN lines), the page shown;
; in the teletype's dirty mode only the lines it reached
nv_vpara:
    mov ax, [nv_qsi]            ; the flow at the paragraph
    mov [nv_fsi], ax
    mov word [nv_fval], 0
    mov byte [nv_fstg], 1
    mov byte [nv_fpara], 1
    mov byte [nv_fany], 1
    mov byte [nv_fdraw], 1
    mov byte [nv_fstop], 3
    mov si, [nv_ly]
    mov al, [nv_ppage]
    cbw
    mul word [si + LY_QN]
    mov [nv_fskip], ax
    mov ax, [si + LY_QX]
    mov bx, [si + LY_QY]
    mov cx, [si + LY_QW]
    mov dx, [si + LY_QN]
    jmp nv_fbox

; nv_vdraw - the whole view (the first PANEL frame): every row of it once
nv_vdraw:
    mov byte [nv_p1x], 1        ; (page 0 alone, then nv_vcopy: N8)
    mov byte [nv_ppap], NVC_BG
    call nv_fstart              ; the paragraph's place and the pages
    mov byte [nv_fstop], 1
    mov word [nv_ttl], 0FFFFh
    mov si, [nv_ly]
    mov cx, [si + LY_FW]
    call nv_fcount              ; (the fields: passed over)
    mov ax, [nv_fsi]
    mov [nv_qsi], ax
    mov byte [nv_fstop], 3
    mov byte [nv_fpara], 1
    mov si, [nv_ly]
    mov cx, [si + LY_QW]
    call nv_fcount              ; the paragraph's and options' lines
    mov si, [nv_ly]
    xor dx, dx
    add ax, [si + LY_QN]
    dec ax
    div word [si + LY_QN]
    or al, al
    jnz .np
    inc ax
.np:
    mov [nv_pnpg], al
    call nv_vtitle
    mov si, [nv_ly]             ; the gap under the title
    mov ax, [si + LY_VX]
    mov bx, [si + LY_VY]
    add bx, [si + LY_TH]
    mov cx, [si + LY_VW]
    mov dx, [si + LY_SY]
    sub dx, bx
    call nv_fill
    mov si, [nv_ly]             ; the band: a gap, the picture's box (R3D
    mov ax, [si + LY_VX]        ; draws a model, a planet in it from here)
    mov bx, [si + LY_SY]        ; and a gap - all three black, so ONE fill
    mov cx, [si + LY_FX]        ; (N8: a row's overhead once, not three
    sub cx, ax                  ; times) - then the fields and a gap
    mov dx, [si + LY_SH]
    call nv_fill
    mov si, [nv_ly]
    mov ax, [si + LY_FX]
    add ax, [si + LY_FW]
    mov bx, [si + LY_SY]
    mov cx, [si + LY_VX]
    add cx, [si + LY_VW]
    sub cx, ax
    mov dx, [si + LY_SH]
    call nv_fill
    call nv_fstart              ; the fields
    mov byte [nv_fstop], 1
    mov word [nv_fskip], 0
    mov si, [nv_ly]
    mov ax, [si + LY_FX]
    mov bx, [si + LY_FY]
    mov cx, [si + LY_FW]
    mov dx, [si + LY_FN]
    call nv_fbox
    mov si, [nv_ly]             ; the gap above the paragraph
    mov ax, [si + LY_VX]
    mov bx, [si + LY_SY]
    add bx, [si + LY_SH]
    mov cx, [si + LY_VW]
    mov dx, [si + LY_QY]
    sub dx, bx
    call nv_fill
    mov word [nv_ttl], 0FFFFh   ; THE TELETYPE: a hail comes in a few
    cmp byte [nv_pkind], RRT_TK_HAIL ; characters a frame
    jb .tt
    mov ax, [nv_qsi]
    mov [nv_ttl], ax
.tt:
    call nv_vpara
    mov si, [nv_ly]             ; the gap at the view's foot
    mov ax, [si + LY_QN]
    mul word [si + LY_PT]
    add ax, [si + LY_QY]
    mov bx, ax
    mov ax, [si + LY_VX]
    mov cx, [si + LY_VW]
    mov dx, [si + LY_VY]
    add dx, [si + LY_VH]
    sub dx, bx
    call nv_fill
    call nv_vcopy               ; the view onto page 1 (N8)
    cmp byte [nv_ppic], 3       ; a PORTRAIT: the pilot's, doubled
    jne .hint
    mov al, 0                   ; (the neutral face)
    call nv_face
.hint:
    cmp byte [nv_pkind], 0      ; (the dock screen's row sets the mode
    je .h0                      ; afresh: nothing to keep)
    mov al, [G(RRG_GEN)]
    mov [nv_pgen], al
    mov byte [nv_cdir], 0
    call nv_mxfer
.h0:
    mov si, nv_s_hint
    cmp byte [nv_pnopt], 0
    je .h
    mov si, nv_s_hint2
.h:
    jmp nv_msg

; nv_fpanel - mode PANEL's frame: drawn whole once; the picture's packet;
; the teletype and the talking face
nv_fpanel:
    cmp byte [nv_pform], RRPF_VIEW
    je .go
    jmp nv_vclose               ; (none open - a return door: the flight)
.go:
    cmp byte [nv_vst], 1        ; THE FIRST FRAME: a model's packet only (R3D
    je .d                       ; makes its window this frame, and what it
    ja .run                     ; leaves in it is not all black); THE SECOND:
    mov byte [nv_vst], 1        ; the view drawn over it, the window black,
    cmp byte [nv_ppic], 1       ; and a planet's one packet. Any other: an
    jne .em                     ; EMPTY packet with the window, so R3D
    jmp nv_vmodel               ; forgets the view's last frame and nothing
.em:                            ; of it is presented again over the panel
    jmp nv_vsub
.d:
    call nv_vdraw
    mov byte [nv_vst], 2
    cmp byte [nv_ppic], 2
    jne .run
    jmp nv_vplanet              ; a planet: one packet, R3D draws it once
.run:
    cmp byte [nv_ppic], 1
    jne .tt
    call nv_vmodel              ; a model: a packet a frame, turning
.tt:
    cmp word [nv_ttl], 0FFFFh
    je .x
    mov ax, [nv_ttl]
    mov [nv_tlo], ax
    add word [nv_ttl], NVP_TTN
    mov es, [rr_ctx + RRC_SCENE]
    mov si, [nv_ttl]
    mov cx, NVP_TTN             ; past the paragraph's end: all of it, the
.e:                             ; options too
    cmp byte [es:si - 1], 0
    je .all
    dec si
    loop .e
    mov byte [nv_tdm], 1        ; only the lines the new characters are in
    call nv_vpara
    mov byte [nv_tdm], 0
    cmp byte [nv_ppic], 3
    jne .x
    mov al, [nv_tfr]            ; the mouth: talka, talkb, 4 frames each
    inc ax
    mov [nv_tfr], al
    test al, 3
    jnz .x
    and al, 4
    shr al, 1
    shr al, 1
    add al, 5
    jmp nv_face
.all:
    mov word [nv_ttl], 0FFFFh
    call nv_vpara
    cmp byte [nv_ppic], 3
    jne .x
    mov al, 0
    jmp nv_face
.x:
    ret

; nv_vsub - the packet's head for the viewfinder: RRSF_EXT | RRSF_NAVX, a new
; SEQ, the default light, no dust, no lines, no motion, the sub-window
; (17.9's: R3D draws only there). ES = SCENE
nv_vsub:
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSC_FLAGS], RRSF_EXT | RRSF_NAVX
    inc word [es:RRSC_SEQ]
    mov word [es:RRSC_LIGHT], NV_LIGHT0
    mov word [es:RRSC_LIGHT + 2], NV_LIGHT1
    mov word [es:RRSC_LIGHT + 4], NV_LIGHT2
    xor ax, ax
    mov [es:RRSC_NOBJ], al
    mov [es:RRSC_BD + RRSB_KIND], ax
    mov [es:RRSC_NDUST], ax     ; (and NLINE)
    mov [es:RRSC_MOVE], ax
    mov [es:RRSC_YAW], ax
    mov [es:RRSC_PITCH], ax
    mov [es:RRSC_ROLL], ax
    mov [es:RRSC_FLASH], ax
    mov [es:RRSC_NMARK], al
    mov [es:RRSNX + RRSNX_NMARK], ax
    mov si, [nv_ly]
    mov ax, [si + LY_SUBX]      ; x, then y (view rows): in R3D's bytes - a
    mov bx, [si + LY_SUBW]      ; CGA's are 4 pixels, the layout's numbers;
    cmp byte [nv_fmt], RRF_PLANAR16 ; mode 0Dh's 8
    jne .w
    shr al, 1
    shr bl, 1
.w:
    mov ah, [si + LY_SY]
    sub ah, [si + LY_VY]
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov al, bl
    mov ah, [si + LY_SH]
    mov [es:RRSNX + RRSNX_SUBW], ax
    ret

; nv_vmodel - the scanned thing's MODEL turning in the window: a turn in
; 256 ticks (7 s), tilted to show its back (SHL's title pose); at the size
; ceiling's range (300 hu, 17.9: it fits both windows)
nv_vmodel:
    call nv_vsub
    mov byte [es:RRSC_NOBJ], 1
    mov al, [nv_pkid]           ; a ship's: its class; else its POI's model
    cmp byte [nv_pkind], RRT_TK_SHIP
    je .m2
    push es
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [nv_ppoi]
    call nv_bx16
    mov al, [es:SYP + bx + 8]
    pop es
    call nv_lmdl
.m2:
    mov [es:RRSC_OBJ + RRSO_MODEL], al
    xor ax, ax
    mov [es:RRSC_OBJ + RRSO_LEVEL], al
    mov [es:RRSC_OBJ + RRSO_CENTRE], ax
    mov [es:RRSC_OBJ + RRSO_CENTRE + 2], ax
    mov ax, 300
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
    mov [es:RRSC_OBJ + RRSO_RANGE], ax
    push es
    push ds
    pop es                      ; (nv_cos reads its table through ES)
    mov ax, [nv_now]
    shl ax, 1
    shl ax, 1
    and ax, 1023
    push ax
    call nv_cosf
    mov [nv_mc], ax
    pop ax
    sub ax, 256
    and ax, 1023
    call nv_cosf
    mov [nv_ms], ax
    pop es
%define B(i) (RRSC_OBJ + RRSO_BASIS + (i) * 2)
    mov ax, [nv_mc]             ; X = (c, s st, -s ct), Y = (0, ct, st),
    mov [es:B(0)], ax           ; Z = (s, -c st, c ct)
    mov ax, [nv_ms]
    mov bx, NV_TILT_S
    call nv_m14
    mov [es:B(1)], ax
    mov ax, [nv_ms]
    mov bx, NV_TILT_C
    call nv_m14
    neg ax
    mov [es:B(2)], ax
    mov word [es:B(3)], 0
    mov word [es:B(4)], NV_TILT_C
    mov word [es:B(5)], NV_TILT_S
    mov ax, [nv_ms]
    mov [es:B(6)], ax
    mov ax, [nv_mc]
    mov bx, NV_TILT_S
    call nv_m14
    neg ax
    mov [es:B(7)], ax
    mov ax, [nv_mc]
    mov bx, NV_TILT_C
    call nv_m14
    mov [es:B(8)], ax
    ret
NV_TILT_S   equ 5566            ; sin, cos of 14/256 turn (SHL's SH_TILT_*)
NV_TILT_C   equ 15408

; nv_m14 - AX * BX >> 14 (s2.14). Clobbers DX
nv_m14:
    imul bx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret

; nv_cosf - AX = an angle, 1/1024 turn (0..1023) -> AX = its cosine, s2.14.
; ES = ours. Clobbers BX
nv_cosf:
    cmp ax, 512
    jbe .c
    neg ax
    add ax, 1024
.c:
    jmp nv_cos

; nv_vplanet - a PLANET (or the sun) in the window: the backdrop NAV's
; SYSTEM frame would make of it (its ink, its night, its PHASE from where
; you are), set dead ahead in the window at a tangent that fills it. NAV
; makes it (nv_vpserve), in its own FRAME after this one: asked in the link
; (RRSL_VPOI, RRSL_VTAN - 17.21)
nv_vplanet:
    call nv_vsub
    mov si, [nv_ly]             ; t = (rows / 2 - 4) x 4096 / FY
    mov ax, [si + LY_SH]
    shr ax, 1
    sub ax, 4
    mov cx, 4096
    mul cx
    div word [G(RRG_FY)]
    mov [nv_mt], ax
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_VTAN], ax
    mov al, [nv_ppoi]
    mov [es:RRSL + RRSL_VPOI], al
    ret

; nv_ppick - the PICTURE of the entry just read (nv_ppic, as the entry says
; for a hail): a scan's from what it is - a body's disc (its class), a local
; POI's model, a ship's model; a nebula none
nv_ppick:
    cmp byte [nv_pkind], RRT_TK_SHIP
    jne .p
    mov byte [nv_ppic], 1
    ret
.p:
    cmp byte [nv_pkind], RRT_TK_POI
    jne .x
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [nv_ppoi]
    call nv_bx16
    mov al, [es:SYP + bx + 5]   ; the kind
    mov byte [nv_ppic], 0
    cmp al, NVK_NEBULA
    je .x
    mov byte [nv_ppic], 2
    cmp al, NVK_PLANET
    jbe .x
    mov byte [nv_ppic], 1
.x:
    ret

; nv_face - AL = a FRAME (0 neutral, 5 talka, 6 talkb): the pilot's
; portrait in the picture box, the small one DOUBLED - THE PILOT STORE's
; (REGULUS-SPEC 21.8): side 1 the target's pilot (RRSX_TPILOT; nobody yet,
; KRAG), side 0 the own (a run's card, else VANCE). The base and the eyes
; once (nv_fbase), the mouth every call
nv_face:
    mov [nv_ffr], al
    mov es, [rr_ctx + RRC_TABLES]
    cmp word [es:RRF_OFF], 'RR' ; (no store: no portrait)
    jne .x
    mov al, RRPL_KRAG
    test byte [nv_ppid], 1
    jz .own
    mov es, [rr_ctx + RRC_SCENE]
    mov ah, [es:RRSX + RRSX_TPILOT]
    or ah, ah
    jz .id
    mov al, ah
    jmp short .id
.own:
    mov es, [rr_ctx + RRC_STATE]
    mov al, RRPL_VANCE
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .id
    mov ah, [es:RRST_RUN + RRRN_BG]
    cmp ah, RRPL_NCARD
    jae .id
    add al, ah
.id:
    cmp al, RRPL_N
    jbe .k
    mov al, RRPL_KRAG
.k:
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov es, [rr_ctx + RRC_TABLES]
    mov byte [nv_dsc], 2
    mov si, [es:RRF_OFF + RRF_DIR + bx]
    mov [nv_fa], si
    mov di, [nv_ly]             ; centred in the box: card bytes, rows
    mov al, [es:si + RRFA_NB]
    mul byte [nv_dsc]
    mov dx, ax
    mov ax, [di + LY_SW]
    mul byte [nv_cpb]
    sub ax, dx
    shr ax, 1
    mov dx, ax
    mov ax, [di + LY_SX]
    mul byte [nv_cpb]
    add ax, dx
    mov [nv_fcx], ax
    mov al, [es:si + RRFA_H]
    mul byte [nv_dsc]
    mov dx, [di + LY_SH]
    sub dx, ax
    shr dx, 1
    add dx, [di + LY_SY]
    mov [nv_fcy], dx
    cmp byte [nv_fbase], 0
    jne .m
    mov byte [nv_fbase], 1
    mov si, [nv_fa]
    mov cx, [es:si + RRFA_NB]   ; CL bytes, CH rows
    mov dl, [es:si + RRFA_PL]
    mov ax, [nv_fcx]
    mov bx, [nv_fcy]
    mov si, [es:si + RRFA_BASE]
    call nv_dblit
    xor bl, bl                  ; the eyes
    call .ov
.m:
    mov bl, 1                   ; the mouth
.ov:
    mov es, [rr_ctx + RRC_TABLES]
    mov si, [nv_fa]
    mov al, [nv_ffr]
    shl al, 1
    add al, bl
    xor ah, ah
    mov di, ax
    add di, si
    mov al, [es:di + RRFA_FR]
    mov ah, 6
    mul ah
    mov di, ax
    add di, si
    add di, RRFA_OV             ; DI -> db x byte, row, bytes, rows, dw data
    mov dl, [es:si + RRFA_PL]
    mov al, [es:di]
    mul byte [nv_dsc]
    add ax, [nv_fcx]
    push ax
    mov al, [es:di + 1]
    mul byte [nv_dsc]
    add ax, [nv_fcy]
    mov bx, ax
    pop ax
    mov cl, [es:di + 2]
    mov ch, [es:di + 3]
    mov si, [es:di + 4]
    jmp nv_dblit
.x:
    ret

; nv_dblit - TABLES:SI, CL bytes a row, CH rows, DL planes (1, or 4 plane by
; plane) onto every page at card byte AX of row BX - DOUBLED across and down
; (nv_dsc 2: a nibble a byte through nv_dbl1, or nv_dbl2 on the CGA) or as
; it is (1)
nv_dblit:
    mov [nv_dcx], ax
    mov [nv_dy], bx
    mov [nv_dnb], cl
    mov [nv_dnr], ch
    mov [nv_dnp], dl
    mov [nv_dsrc], si
    mov byte [nv_dpb], 1
.pl:
    mov al, [nv_dnr]
    mov [nv_drr], al
    mov ax, [nv_dy]
    mov [nv_dyy], ax
.row:
    call nv_poll
    mov es, [rr_ctx + RRC_TABLES]
    mov si, [nv_dsrc]
    mov di, nv_dbuf
    mov cl, [nv_dnb]
    xor ch, ch
    add [nv_dsrc], cx
    mov dx, cx
    cmp byte [nv_dsc], 1
    je .c1
    mov bx, nv_dbl1
    cmp byte [nv_fmt], RRF_2BPP
    jne .d
    mov bx, nv_dbl2
.d:
    mov cl, 4
.dl:
    mov al, [es:si]
    inc si
    mov ah, al
    shr al, cl
    xlat
    mov [di], al
    inc di
    mov al, ah
    and al, 0Fh
    xlat
    mov [di], al
    inc di
    dec dx
    jnz .dl
    jmp short .put
.c1:
    mov al, [es:si]
    inc si
    mov [di], al
    inc di
    dec dx
    jnz .c1
.put:
    sub di, nv_dbuf
    mov [nv_dlen], di
    mov cl, [nv_dsc]
    xor ch, ch
.rr:
    push cx
    mov ax, [nv_dyy]
    call nv_crow
    add di, [nv_dcx]
    mov ax, [nv_pg0]
    call .pg
    mov ax, [nv_pg1]
    or ax, ax
    jz .p2
    call .pg
.p2:
    inc word [nv_dyy]
    pop cx
    loop .rr
    dec byte [nv_drr]
    jnz .row
    shl byte [nv_dpb], 1
    dec byte [nv_dnp]
    jnz .pl
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .x
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
.x:
    ret
.pg:
    push di
    mov es, ax
    cmp byte [nv_fmt], RRF_PLANAR16
    jne .w
    mov dx, 3C4h
    mov al, 2
    mov ah, [nv_dpb]
    out dx, ax
.w:
    mov si, nv_dbuf
    mov cx, [nv_dlen]
    cld
    rep movsb
    pop di
    ret
