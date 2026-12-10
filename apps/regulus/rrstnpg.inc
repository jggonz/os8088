; =============================================================================
; os8088 - apps/regulus/rrstnpg.inc - STN's PAGES (REGULUS-SPEC 19.13.1; Wave
; H7's screen half): the TUTORIAL (the TUTOR topic, H) and the BACKSTORY
; conversation (the STORY topic: once a run at its first arrival, T at a
; station) drawn in the whole viewscreen. Included by rrstn.asm: the pages'
; stage of its FRAME (REGULUS-SPEC 19.13.4; TLK's, slot M5, RR_ABI 117-144).
;
; No mode row of their own: they are a third screen of the rows STN already
; has (HOLD: SCR's H from the flight, RRSL_HOLD 3; STATION: the arrival and
; the menu's H and T), so they pause as those do and cost the spine nothing.
; The words come out of the TOPIC STORE through RRSV_TOPIC (19.11.2: a copy
; into MODELS' window, never a door) and are WRAPPED ON THE HOST - a page
; draws lines and never wraps (rrtext.py; tools/rrship.py page_rows is the
; model, line for line).
;
; THE RULE (15.8's): a page is drawn ONCE when it opens - every text row of
; the view put whole, blanks as paper, so each pixel is written once - and a
; page step then draws only the cells each row held or holds now (st_plen,
; a row's length on the card). The portrait band (STORY) is drawn when the
; speaker's side changes: the cells round the box as paper, the box itself
; black round the face (st_pring) and the face put once (st_fbl).
; =============================================================================

; st_pgo - AL = PGK_*, AH = where the pages go back to (0 the flight: the
; screen closes; 1 the hold; 2 the station). Every row drawn whole
st_pgo:
    mov [st_pgk], al
    mov [st_pfrom], ah
    mov byte [st_pn], 0
st_pgo0:                        ; (the page kept: a new geometry)
    mov [st_pgk], al
    mov [st_pfrom], ah
    mov byte [st_scr], ST_PAGES
    mov byte [st_tpg], 1        ; (the pages' stage holds them: 19.13.4)
    mov byte [st_ask], 0
    mov word [st_th], 8         ; (text rows of 8: a door's fresh STN has none)
    call st_geo                 ; (the page on the glass the screens' stage
                                ; chose: st_gkeep, the foot strip saved by
                                ; st_pgask)
    push ds
    pop es
    mov di, st_cfoot            ; the foot's cache: nothing shown
    mov cx, 20
    mov ax, 0FFFFh
    cld
    rep stosw
    mov bx, [st_ly]             ; the view in cells and text rows: the
    mov ax, [bx + LT_TN]        ; title's cells, the detail line's row + 1
    mov [st_pcells], ax
    mov ax, [bx + LT_VH]        ; (the view's whole height)
    mov cl, 3
    shr ax, cl
    mov [st_prows], ax
    mov di, st_plen             ; EVERY row whole: its length the width
    mov cx, ST_PROWS
    mov al, [st_pcells]
    rep stosb
    mov byte [st_pside], 0FFh   ; (the band too)
;   (falls into st_pdraw)

; st_pdraw - the page [st_pn]: its entry looked up (st_pfind), its rows
; made and put, each over what that row held (st_plen), then the box. The
; rows: st_pwide blank (the top margin), the title, a blank, the body -
; rrship.page_rows' PAGE_TOP
st_pdraw:
    cmp byte [st_pgk], PGK_TALK ; (a conversation: the engine's)
    jne .hp
    jmp st_topen
.hp:
    mov ax, 0101h               ; Hercules: the wide lines, two cells in
    cmp word [G(RRG_SH)], 300
    jb .w
    mov ax, 0202h
.w:
    mov [st_pwide], ah
    xor ah, ah
    mov [st_pind], ax
    mov word [st_pent], 0
    mov byte [st_ipar], 0
    mov byte [st_iln], 0
    mov byte [st_ipb], 0
    mov word [st_iopt], 0
    mov al, RRK_TUTOR
    xor dl, dl
    RR_SVC RRSV_TOPIC           ; (a copy out of the store if need be)
    jc .ne                      ; (none: the page goes without its words)
    mov al, [st_pn]
    call st_pfind
.ne:
    mov byte [st_pnew], 0       ; (no box: the tutorial's)
    mov word [st_t3], 0         ; THE ROWS
.row:
    mov ax, [st_t3]
    cmp ax, [st_prows]
    jae .box
.r0:
    mov cx, [st_pcells]
    mov al, AT_VAL
    call st_tclr
    mov es, [rr_ctx + RRC_MODELS]
    xor ax, ax
    mov dl, [st_t3]             ; the row under THE TOP MARGIN - st_pwide's
    sub dl, [st_pwide]          ; rows, 1 (Hercules 2): clear of the view's
    jb .put                     ; top edge (19.13.1) - blank
    jnz .r1
    mov si, [st_pent]           ; its row 0: the TITLE
    or si, si
    jz .put
    add si, 2
    mov di, 1
    mov cx, [st_pcells]
.tt:
    cmp di, cx
    jae .tx
    mov al, [es:si]
    or al, al
    jz .tx
    mov [st_tb + di], al
    mov byte [st_ta + di], AT_LAB
    inc si
    inc di
    jmp short .tt
.tx:
    mov ax, di
    jmp short .put
.r1:
    dec dl                      ; its row 1 blank
    jz .put
    call st_pline               ; a body row: the next line
.put:                           ; AX = the row's length: put what it is and
    mov bx, [st_t3]             ; what it was, the larger
    mov cl, [st_plen + bx]
    mov [st_plen + bx], al
    xor ch, ch
    cmp cx, ax
    jae .p1
    mov cx, ax
.p1:
    jcxz .nx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    xor ax, ax
    xor si, si
    call st_tput
.nx:
    mov es, [rr_ctx + RRC_MODELS]
    inc word [st_t3]
    jmp .row
.box:
    mov byte [st_pside], 0      ; (the next talk draws its box afresh)
.foot:
    mov si, st_s_fpnx           ; THE KEYS, in the cockpit's foot strip
    mov al, [st_pn]
    inc ax
    cmp al, [st_pnn]
    jb .ff
    mov si, st_s_fpdn
.ff:
    push si
    mov cx, 20
    mov al, AT_VAL
    call st_tclr
    pop si
    jmp st_foot1

; st_pfind - AL = the id looked for in the window's topic (kind 1: PAGE)
; -> [st_pent] its entry's MODELS offset (0 none), [st_pnn] the pages, the
; paragraphs and the option ready for st_pline
st_pfind:
    mov es, [rr_ctx + RRC_MODELS]
    mov byte [st_pnn], 0
    mov si, RRK_WIN + RRK_HEAD
    mov cl, [es:RRK_WIN + 6]
    xor ch, ch
    jcxz .x
.l:
    cmp byte [es:si], 1
    jne .n
    mov ah, [es:si + 1]
    xor ah, al
    inc byte [st_pnn]
    or ah, ah
    jnz .n
    mov bx, [es:si + 2]
    add bx, RRK_WIN
    mov [st_pent], bx
.n:
    add si, 4
    loop .l
    mov si, [st_pent]
    or si, si
    jz .x
    add si, 2                   ; past pic, picid, the title and the sub
    call .z
    call .z
    mov al, [es:si]
    mov [st_ipar], al
    inc si
    mov [st_inext], si
    mov cl, al                  ; the option: past every paragraph
    xor ch, ch
    jcxz .o
.p:
    call .z
    mov al, [es:si]             ; the narrow list, the wide list
    xor ah, ah
    add si, ax
    inc si
    mov al, [es:si]
    add si, ax
    inc si
    loop .p
.o:
    test byte [es:si], 80h
    jz .x
    inc si
    mov [st_iopt], si
.x:
    ret
.z:                             ; SI past a NUL-ended string
    inc si
    cmp byte [es:si - 1], 0
    jne .z
    ret

; st_pline - the next body line into st_tb/st_ta (cleared by the caller):
; a paragraph's next line at the indent, a blank between paragraphs, after
; the last a blank and the option ('> GO ON'), then blanks -> AX = its
; length (0 blank). ES = MODELS
st_pline:
.again:
    cmp byte [st_iln], 0
    jne .line
    cmp byte [st_ipar], 0
    je .opt
    cmp byte [st_ipb], 0
    je .np
    mov byte [st_ipb], 0
    jmp .blank
.np:
    dec byte [st_ipar]          ; the next paragraph: its text, its lines in
    mov si, [st_inext]          ; this form, the one after it
    mov [st_itxt], si
.z:
    inc si
    cmp byte [es:si - 1], 0
    jne .z
    mov bx, si
    mov al, [es:si]
    xor ah, ah
    add bx, ax
    inc bx                      ; BX -> the wide list
    cmp byte [st_pwide], 2
    jb .nw
    mov si, bx
.nw:
    mov al, [es:si]
    mov [st_iln], al
    inc si
    mov [st_ilp], si
    mov al, [es:bx]
    add bx, ax
    inc bx
    mov [st_inext], bx
    mov byte [st_ipb], 1
    jmp short .again
.line:
    dec byte [st_iln]
    mov si, [st_ilp]
    mov cl, [es:si]
    inc si
    mov [st_ilp], si
    xor ch, ch
    mov si, [st_itxt]
    mov di, [st_pind]
.c:
    jcxz .ce
    mov al, [es:si]
    shl al, 1                   ; bit 7: a controls list's KEY cell
    jnc .c0                     ; (19.13.1) - the label role, chosen with
    mov byte [st_ta + di], AT_LAB   ; the character: one pass
.c0:
    shr al, 1
    mov [st_tb + di], al
    inc si
    inc di
    dec cx
    jmp short .c
.ce:
    cmp byte [es:si], ' '       ; (the break)
    jne .cs
    inc si
.cs:
    mov [st_itxt], si
    mov ax, di
    cmp ax, [st_pind]
    jne .r
    xor ax, ax
.r:
    ret
.opt:
    mov si, [st_iopt]
    or si, si
    jz .blank
    cmp byte [st_ipb], 0
    je .ol
    mov byte [st_ipb], 0
.blank:
    xor ax, ax
    ret
.ol:
    mov word [st_iopt], 0
    mov di, [st_pind]
    mov byte [st_tb + di], '>'
    inc di
    inc di
    mov cx, [st_pcells]
    dec cx
.oc:
    cmp di, cx
    jae .ox
    mov al, [es:si]
    or al, al
    jz .ox
    mov [st_tb + di], al
    mov byte [st_ta + di], AT_TTL
    inc si
    inc di
    jmp short .oc
.ox:
    mov ax, di
    ret

; st_pbcol - the box's cells: AX its first, DX past its last. Keeps BX..
ST_PBW0 equ 4                   ; the box, cells and text rows: 320-wide
ST_PBH0 equ 4                   ; (a portrait 24 or 32 x 28)...
ST_PBW1 equ 8                   ; ...and Hercules (48 x 44)
ST_PBH1 equ 6
st_pbcol:
    mov dx, ST_PBW0
    cmp byte [st_pwide], 2
    jb .w
    mov dx, ST_PBW1
.w:
    mov ax, [st_pind]
    test byte [st_pnew], 1      ; (side 1: the right)
    jz .l
    mov ax, [st_pcells]
    sub ax, [st_pind]
    sub ax, dx
.l:
    add dx, ax
    ret

; st_pown - the player's own pilot: the run's card, else VANCE -> AL.
; Clobbers AH ES
st_pown:
    mov es, [rr_ctx + RRC_STATE]
    mov al, RRPL_VANCE
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    mov ah, [es:RRST_RUN + RRRN_BG]
    cmp ah, RRPL_NCARD
    jae .x
    add al, ah
.x:
    ret

; st_pbox - THE SPEAKER'S BOX at the band (st_pnew: bit 0 the side, bit 2 a
; pilot's portrait): a PORTRAIT - THE PILOT STORE's (21.8) base and frame 0's
; eyes and mouth, put once, the box black round it. A STATION's box (bit 2
; clear) is THE DOCKMASTER's (21.8.1): one of the station's faction's faces
; (rrtk_dmf) by the station's seed, never the player's own - and a faction
; with none (NOBODY) a FRAMED PLACEHOLDER with a ? in it
st_pbox:
    call st_pbcol
    sub dx, ax
    mov cl, 3
    shl ax, cl
    shl dx, cl
    mov [st_bx0], ax            ; the box: x, y, w, h (view pixels)
    mov [st_bw0], dx
    mov word [st_by0], 16
    mov ax, ST_PBH0 * 8
    cmp byte [st_pwide], 2
    jb .h
    mov ax, ST_PBH1 * 8
.h:
    mov [st_bh0], ax
    test byte [st_pnew], 4
    jnz .pf
    mov bl, [st_sfac]           ; THE DOCKMASTER (21.8.1, rrfac.dock_face):
    cmp bl, RRTK_NFAC           ; the faction's row, the seed's high byte x
    jae .ph                     ; n / 256 its face
    xor bh, bh
    shl bx, 1
    shl bx, 1
%if RRTK_DMW != 4
%error "st_pbox: rrtk_dmf's row is four bytes"
%endif
    mov si, bx
    mov al, [st_sseed + 1]
    mul byte [rrtk_dmf + si]
    mov bl, ah
    mov dl, [rrtk_dmf + 1 + si + bx]
    or dl, dl                   ; (none: NOBODY's row)
    jz .ph
    call st_pown
    cmp al, dl                  ; the player's own face passed over: the
    jne .dm                     ; row's first, the first's the second
    mov dl, [rrtk_dmf + 1 + si]
    cmp al, dl
    jne .dm
    mov dl, [rrtk_dmf + 2 + si]
.dm:
    mov al, dl
    jmp short .id
.pf:
    mov al, RRPL_KRAG           ; THE PILOT (REGULUS-SPEC 21.8): side 1 a
    test byte [st_pnew], 1      ; pilot speaker's own (RRTB_SID), else KRAG;
    jnz .tg                     ; side 0 the run's card, else VANCE
    call st_pown
    jmp short .id
.tg:
    test byte [st_tspk], RRTS_PILOT ; (| RRTS_ENC: an encounter's, 23.14.4)
    jz .id
    mov al, [st_tsid]
.id:
    cmp al, RRPL_N
    jbe .k
    mov al, RRPL_KRAG
.k:
    mov es, [rr_ctx + RRC_TABLES]
    cmp word [es:RRF_OFF], 'RR' ; (no PILOT STORE: the placeholder)
    jne .ph
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov si, [es:RRF_OFF + RRF_DIR + bx]
    mov [st_fa], si
    mov al, [es:si + RRFA_NB]   ; the face's pixels across: bytes x 8, or
    xor ah, ah                  ; x 4 on the CGA
    mov cl, 3
    sub cl, [st_cpb]
    inc cl
    shl ax, cl
    mov dx, [st_bw0]
    sub dx, ax
    shr dx, 1
    mov ax, 1
    shl ax, cl
    neg ax
    and dx, ax                  ; (on a byte)
    add dx, [st_bx0]
    mov [st_fx], dx
    mov al, [es:si + RRFA_H]
    xor ah, ah
    mov dx, [st_bh0]
    sub dx, ax
    shr dx, 1
    add dx, [st_by0]
    mov [st_fy], dx
    mov ax, [st_fx]             ; the box black round it
    mov bx, [st_fy]
    mov cl, [es:si + RRFA_NB]
    xor ch, ch
    push cx
    mov cl, 3
    sub cl, [st_cpb]
    inc cl
    pop dx
    shl dx, cl
    mov cl, [es:si + RRFA_H]
    xor ch, ch
    call st_pring
    mov es, [rr_ctx + RRC_TABLES]
    mov si, [st_fa]             ; the base...
    mov cx, [es:si + RRFA_NB]
    mov dl, [es:si + RRFA_PL]
    mov ax, [st_fx]
    mov bx, [st_fy]
    mov si, [es:si + RRFA_BASE]
    call st_fbl
    xor bl, bl                  ; ...then frame 0's eyes and mouth
    call .ov
    mov bl, 1
.ov:
    mov es, [rr_ctx + RRC_TABLES]
    mov si, [st_fa]
    xor bh, bh
    mov al, [es:si + RRFA_FR + bx]
    cmp al, 0FFh
    je .ox
    mov ah, 6
    mul ah
    mov di, ax
    add di, si
    add di, RRFA_OV             ; DI -> db x byte, row, bytes, rows, dw data
    mov dl, [es:si + RRFA_PL]
    mov al, [es:di]
    xor ah, ah
    mov cl, 3
    sub cl, [st_cpb]
    inc cl
    shl ax, cl
    add ax, [st_fx]
    mov bl, [es:di + 1]
    xor bh, bh
    add bx, [st_fy]
    mov cx, [es:di + 2]
    mov si, [es:di + 4]
    jmp st_fbl
.ox:
    ret
.ph:                            ; THE PLACEHOLDER: a frame...
    mov byte [st_role], R_FRM
    mov ax, [st_bx0]
    mov cx, ax
    add cx, [st_bw0]
    mov bx, [st_by0]
    mov dx, 1
    call .sp                    ; top
    add bx, [st_bh0]
    dec bx
    call .sp                    ; bottom
    mov bx, [st_by0]
    inc bx
    mov dx, [st_bh0]
    dec dx
    dec dx
    mov cx, ax
    inc cx
    call .sp                    ; left
    mov ax, [st_bx0]
    add ax, [st_bw0]
    dec ax
    mov cx, ax
    inc cx
    call .sp                    ; right
    inc word [st_bx0]           ; ...black inside it round a ? (a cell)
    inc word [st_by0]
    sub word [st_bw0], 2
    sub word [st_bh0], 2
    mov ax, [st_bw0]
    shr ax, 1
    add ax, [st_bx0]
    and ax, 0FFF8h
    mov bx, [st_bh0]
    shr bx, 1
    add bx, [st_by0]
    and bx, 0FFF8h
    push ax
    push bx
    mov dx, 8
    mov cx, 8
    call st_pring
    mov cx, 1
    mov al, AT_LAB
    call st_tclr
    mov byte [st_tb], '?'
    pop bx
    pop ax
    mov cx, 1
    xor si, si
    jmp st_tput
.sp:
    push ax
    push bx
    push cx
    push dx
    call st_span
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; st_pring - the box [st_bx0, st_by0, st_bw0, st_bh0] black but for the
; rectangle AX, BX (view x, y), DX across, CX down: four spans
st_pring:
    mov byte [st_role], R_BG
    mov [st_fx0], ax
    mov [st_fy0], bx
    add ax, dx
    mov [st_fx1], ax
    add bx, cx
    mov [st_fy1], bx
    mov ax, [st_bx0]            ; above
    mov cx, ax
    add cx, [st_bw0]
    mov bx, [st_by0]
    mov dx, [st_fy0]
    sub dx, bx
    call st_span
    mov ax, [st_bx0]            ; below
    mov cx, ax
    add cx, [st_bw0]
    mov bx, [st_fy1]
    mov dx, [st_by0]
    add dx, [st_bh0]
    sub dx, bx
    call st_span
    mov ax, [st_bx0]            ; left
    mov cx, [st_fx0]
    mov bx, [st_fy0]
    mov dx, [st_fy1]
    sub dx, bx
    call st_span
    mov ax, [st_fx1]            ; right
    mov cx, [st_bx0]
    add cx, [st_bw0]
    mov bx, [st_fy0]
    mov dx, [st_fy1]
    sub dx, bx
    jmp st_span

; st_fbl - TABLES:SI, CL card bytes a row, CH rows, DL planes (1, or 4 plane
; by plane) onto page 0 at view x AX (on a card byte), view y BX - a
; portrait's base or overlay, in the card's own format
st_fbl:
    mov [st_t5], cx
    mov [st_t6], dl
    push si
    mov si, ax
    mov cl, 3                   ; the card byte: x / 8, or x / 4 (CGA)
    sub cl, [st_cpb]
    inc cl
    shr si, cl
    mov ax, [st_vxc]
    cmp byte [st_cpb], 1
    je .a
    shl ax, 1
.a:
    add si, ax
    mov ax, bx
    add ax, [st_vy]
    push ax
    call st_crow
    pop ax
    add di, si
    and ax, [st_bmask]
    mov dx, [st_bmask]
    sub dx, ax
    pop si
    mov [st_t1], di
    mov [st_t2], dx
    mov byte [st_t0], 0         ; the plane
.pl:
    cmp byte [st_t6], 1
    je .p1
    mov cl, [st_t0]             ; mode 0Dh: the map mask, the plane's
    mov ah, 1
    shl ah, cl
    mov al, 2
    mov dx, 3C4h
    out dx, ax
.p1:
    mov di, [st_t1]
    mov dx, [st_t2]
    mov bl, [st_t5 + 1]
    xor bh, bh
    mov ax, [rr_ctx + RRC_TABLES]
    mov es, [st_pg0]
    cld
.r:
    push di
    mov cl, [st_t5]
    xor ch, ch
    push ds
    mov ds, ax
    rep movsb
    pop ds
    pop di
    add di, 2000h
    dec dx
    jns .nb
    add di, [st_pwrap]
    mov dx, [st_bmask]
.nb:
    dec bx
    jnz .r
    inc byte [st_t0]
    mov al, [st_t0]
    cmp al, [st_t6]
    jb .pl
    cmp byte [st_t6], 1
    je .x
    mov dx, 3C4h                ; (the sequencer at rest)
    mov ax, 0F02h
    out dx, ax
.x:
    ret

; st_kpg - AX = a key on a page: Enter on (past the last page: done),
; Right on, Left back, Esc done (the tutorial and the talk both skip), H
; done (the tutorial)
st_kpg:
    cmp byte [st_pgk], PGK_TALK ; (a conversation's keys: the engine's)
    jne .hp
    jmp st_ktalk
.hp:
    cmp al, 27
    je st_pend
    cmp al, 0Dh
    jne .a
    mov al, [st_pn]
    inc ax
    cmp al, [st_pnn]
    jae st_pend
    jmp short .go
.a:
    cmp ah, RRKY_HELP_2          ; H (F1: st_key) done
    je st_pend
    call st_arrow
    mov ah, [st_pn]
    cmp al, 'l'
    jne .r
    or ah, ah
    jz .x
    dec ah
    jmp short .g1
.r:
    cmp al, 'r'
    jne .x
    inc ah
    cmp ah, [st_pnn]
    jae .x
.g1:
    mov al, ah
.go:
    mov [st_pn], al
    jmp st_pdraw
.x:
    ret

; st_pend - the pages done. Opened by a run's ARRIVAL (st_pin): the
; tutorial goes on to the talk (the run's intro step 2), the talk ends it
; (0, saved with the run). Then back where they were opened from
st_pend:
    cmp byte [st_pin], 0
    je .back
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [st_pgk], PGK_HELP
    jne .s
    mov byte [es:RRST_RUN + RRRN_INTRO], 2
    call st_tbg                 ; (the backstory: the run's background's)
    mov al, PGK_TALK
    mov ah, [st_pfrom]
    jmp st_pgo
.s:
    mov byte [es:RRST_RUN + RRRN_INTRO], 0
    mov byte [st_pin], 0
.back:                          ; BACK TO THE SCREENS (st_pgb, 19.13.4): the
    mov al, [st_pfrom]          ; flight (st_close), the hold or the station
    cmp al, 2                   ; (st_open) - the screens' stage's NEXT
    jbe .b0                     ; FRAME. A way back that is none of the three
    xor al, al                  ; is the flight's (the owner's report,
.b0:                            ; 2026-12-09: st_tmopen's clobbered AX left
    add al, RRPGB_FLIGHT        ; 0FFh - a hand-back read as "open screen
                                ; 0FEh": a station screen over the flight,
                                ; the view never made afresh, the talk's
                                ; pixels kept and the mode HOLD)
; st_pghand - AL = RRPGB_*: the pages handed back to the screens' stage; the
; pages' stage holds nothing after it (st_tpg), and st_scr stays ST_PAGES
; until the screens' stage takes the hand-back (st_pgback)
st_pghand:
    mov [st_pgb], al
    mov byte [st_tpg], 0
    ret

st_s_fpnx:  db 'ENTER:NEXT ESC:BACK', 0
st_s_fpdn:  db 'ENTER:DONE ESC:BACK', 0
st_s_fpsk:  db 'ENTER:ON  ESC:SKIP', 0
