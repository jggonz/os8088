; =============================================================================
; os8088 - apps/regulus/rrscrs.inc - SCR's SITES (REGULUS-SPEC 22.3, 22.10;
; RR_ABI 114): a site POI's MARKER on the system map, its SHORT SCAN's lines
; (SITE: its word, THREAT or SPENT - who holds it is HELD BY's, 21.5), and the
; TALK of a talking site reached. Included by rrscr.asm after rrsitet.inc
; (SI_SCR: the words) and SI_TALKS (the kinds' talk nodes). No letter
; codes: a site is a marker of its own and its list name.
; =============================================================================

; nv_msitg - AL = a POI's kind, DL its byte 9 -> CF=0 a SITE: SI -> its
; marker (a diamond, 5 x 5: a pixel's room round it in a 12-cell row), AH
; its role - HOT a fight's, LAB spent, VAL the rest; a live MISSION SITE
; (24.4.5) the diamond FILLED, in HOT - a shape of its own, so the 1bpp
; cards (one ink) tell it from every other site; CF=1 no site
nv_msitg:
    cmp al, NVK_NEBULA
    jbe .no
    test dl, 15
    jz .no
    mov si, nv_g_msite
    mov ah, NVC_HOT
    cmp dl, SI_MSN
    je .y
    mov si, nv_g_site
    mov ah, NVC_LAB
    test dl, SIF_SPENT
    jnz .y
    mov ah, NVC_HOT
    and dl, 15
    cmp dl, SI_FIGHT
    je .y
    mov ah, NVC_VAL
.y:
    clc
    ret
.no:
    stc
    ret
nv_g_msite: db 0,-1, -1,0, 0,0, 1,0, 0,1  ; (the ring's inside, then the ring)
nv_g_site:  db 0,-2, -1,-1, 1,-1, -2,0, 2,0, -1,1, 1,1, 0,2, 80h

; nv_msit1 - the map's choice: CF=1 a SITE - the line SITE: <its scan word>
; put (nv_mscan.ln), its byte 9 in nv_msk; CF=0 none, nothing
nv_msit1:
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [nv_mcho]
    xor bh, bh
    mov cl, 4
    shl bx, cl
    cmp byte [es:SYP + bx + 5], NVK_NEBULA
    jbe .no
    mov al, [es:SYP + bx + 9]
    test al, 15
    jz .no
    mov [nv_msk], al
    and al, 15
    dec ax
    mov si, si_swords
    call nv_sitw                ; SI -> its word
    push si
    push ds
    pop es
    mov di, nv_tb
    mov si, nv_s_site
    call nv_scat
    pop si
    call nv_scat
    mov si, nv_tb
    mov al, NVC_VAL
    call nv_mscan.ln
    stc
    ret
.no:
    clc
    ret

; nv_msit2 - after HELD BY: THREAT: <word> (HOT for HIGH), or SPENT (LAB) in
; its place when the site is - a spent site threatens nothing, and the CGA's
; 200 lines have no row for a fifth line
nv_msit2:
    test byte [nv_msk], SIF_SPENT
    jz .th
    mov si, nv_s_spent
    mov al, NVC_LAB
    jmp nv_mscan.ln
.th:
    mov bl, [nv_msk]
    and bx, 15
    mov al, [si_kthr + bx - 1]
    push ax
    mov si, si_twords
    call nv_sitw
    push si
    push ds
    pop es
    mov di, nv_tb
    mov si, nv_s_thr
    call nv_scat
    pop si
    call nv_scat
    pop ax
    mov ah, NVC_VAL
    cmp al, 3
    jne .r
    mov ah, NVC_HOT
.r:
    mov al, ah
    mov si, nv_tb
    jmp nv_mscan.ln

; nv_sitw - AL = n, SI -> a list of NUL-ended words: SI -> the n'th
nv_sitw:
    or al, al
    jz .x
.l:
    cmp byte [si], 0
    je .n
    inc si
    jmp short .l
.n:
    inc si
    dec al
    jnz .l
.x:
    ret

nv_s_site:  db 'SITE: ', 0
nv_s_thr:   db 'THREAT: ', 0
nv_s_spent: db 'SPENT', 0

; nv_sitet - every SYSTEM and JUMP frame (nv_hupd): in a run's AREA, HERE
; changed and is a TALKING site not yet spent (22.10) - its talk opened
; (STORY topic, nobody speaking: rrtalk's `who none`), the site SPENT
; (nv_sspend), the segment's recording LOST (out of the tick). (RR_ABI 116,
; 22.16.2) A TAKE TALK's site (FUEL DUMP, STASH, STORES) is not spent at the
; open: TF_TAKEN (talk flag 15) cleared and the POI noted (nv_stake, + 1);
; a later frame at the same HERE finding the flag set clears it and SPENDS
; the site; a HERE change forgets the note
nv_sitet:
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [es:NV + NVB_MODE], NM_AREA
    jne .x
    mov bl, [es:NV + NVB_HERE]
    mov al, [nv_stake]
    or al, al
    jz .nk
    dec ax
    cmp al, bl
    jne .fg
    test byte [es:RRST_RUN + RRRN_TFLAGS + 1], 80h
    jz .nk
    and byte [es:RRST_RUN + RRRN_TFLAGS + 1], 7Fh
    push bx
    call nv_sspend
    pop bx
.fg:
    mov byte [nv_stake], 0
.nk:
    cmp bl, [nv_lsite]
    je .x
    mov [nv_lsite], bl
    cmp bl, 0FFh
    je .x
    push bx
    call nv_grun
    pop bx
    jc .x
    xor bh, bh
    mov si, bx
    mov cl, 4
    shl si, cl
    cmp byte [es:SYP + si + 5], NVK_NEBULA
    jbe .x
    mov al, [es:SYP + si + 9]
    test al, 15
    jz .x
    test al, SIF_SPENT
    jnz .x
    and ax, 15
    mov si, bx                  ; (SI: HERE)
    mov bx, ax
    mov al, [si_ktalk + bx - 1]
    cmp al, 0FFh
    je .x
    push ax
    cmp bl, SI_FUEL             ; FUEL DUMP, STASH, STORES: their talk's
    jb .sp                      ; taking choice spends them
    cmp bl, SI_FUEL + 2
    ja .sp
    and byte [es:RRST_RUN + RRRN_TFLAGS + 1], 7Fh
    mov ax, si
    inc ax
    mov [nv_stake], al
    or byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    jmp short .op
.sp:
    mov bx, si
    call nv_sspend
.op:
    pop ax
    mov ah, RRTS_NONE
    xor bx, bx
    xor dx, dx
    jmp nv_tkopen
.x:
    ret

; nv_sspend - (RR_ABI 116, REGULUS-SPEC 22.16; rrsite.take_spent) BL = a
; POI of HERE's record, a site: SPENT - its POI's SIF_SPENT, the run's table
; (a generated id's two bits, a run-time record's state byte), the segment's
; recording LOST. nv_sitet's and nv_kwork's. ES = STATE. Clobbers AX BX CX SI
nv_sspend:
    xor bh, bh
    mov si, bx
    mov cl, 4
    shl si, cl
    or byte [es:SYP + si + 9], SIF_SPENT
    mov ah, [es:SYP + si + 11]  ; THE TABLE: the id SPENT (3)
    test ah, SI_RT
    jnz .rt
    mov cl, ah
    shl cl, 1
    mov ah, 3
    shl ah, cl
    mov bl, [es:RRST_RUN + RRRN_NODE]
    xor bh, bh
    or [es:RRST_RUN + RRRN_SITES + bx], ah
    jmp short .l
.rt:
    and ah, 7
    mov al, SI_RTB
    mul ah
    mov bx, ax
    or byte [es:RRST_RUN + RRRN_SITES + SI_GENB + bx + 1], 0C0h
.l:
    or byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    ret
