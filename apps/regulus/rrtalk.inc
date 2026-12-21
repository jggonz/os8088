; =============================================================================
; os8088 - apps/regulus/rrtalk.inc - THE CONVERSATION ENGINE (REGULUS-SPEC 20):
; a talk's NODES out of the STORY topic (tools/rrtalk.py compiles them from
; apps/regulus/art/talks/*.txt), a page each in the cockpit's view - the
; speaker's box, the name row, the text TYPED OUT at RRTK_RATE characters a
; simulation tick, then one to four CHOICES whose OPS are conditions (a
; failing one greys the choice, with its reason) then actions. Included by
; rrstn.asm, the pages' stage (REGULUS-SPEC 19.13.4; TLK's, slot M5, RR_ABI
; 117-145): the pages' third kind
; (PGK_TALK), beside the tutorial.
; tools/rrtalk.py's page() and play() are NORMATIVE: the rows, the typing's
; order and every op's meaning.
;
; THE RULE (20.4): an opening puts every row whole as paper (st_pgo); a step
; to the next node puts each row over the cells it held (st_plen: a row's
; END cell) as paper, the box when its side changes; the typing then puts
; only the cells newly shown, a run a frame on each line it reaches; the
; choices once when the text is out, and two rows when the arrows move.
; =============================================================================

; (ST_TLN, a node's text lines at most: rrstnb.inc)

; st_tbg - the run's BACKSTORY talk: its node (rrtk_bgtalk by the run's
; background), nobody's name; the record of the station it is told at (its
; dockmaster's face, st_pbox: REGULUS-SPEC 21.8.1). Keeps AX
st_tbg:
    push ax
    mov byte [st_tsum], 0
    mov byte [st_scr], 1        ; (st_pgo, next, makes it ST_PAGES)
    call st_srec
    call st_ess
    mov bl, [es:RRST_RUN + RRRN_BG]
    cmp bl, RRTK_NBG
    jb .b
    xor bl, bl
.b:
    xor bh, bh
    mov al, [rrtk_bgtalk + bx]
    mov [st_tnode], al
    xor ax, ax
    mov [st_tspk], ax           ; (and st_tsid)
    mov [st_tv0], ax
    mov [st_tv1], ax
    pop ax
    ret

st_ttop:    db RRK_STORY, RRK_HAILS, RRK_PARLEY   ; a talk's topic by its
            db RRK_SIDE, RRK_SIDE       ; speaker (28.11.12, 28.12.6: a back room, a settlement)
%if RRTS_NONE != 0 || RRTS_STN != 1 || RRTS_PILOT != 2 || RRTS_BACK != 3 || RRTS_SETL != 4
%error "st_ttop: the speakers' order"
%endif
%if RRTO_TAKE - RRTO_TAKECR != RRTO_GIVE - RRTO_GIVECR   ; (st_tact: TAKE CR
%error "st_tact: TAKE and GIVE are TAKECR's and GIVECR's by one offset"  ; is takecr)
%endif

; st_tstate - a talk asked in STATE (RRST_PGREQ 2): its node, speaker and
; values out of the talk block. Keeps AX
st_tstate:
    mov word [st_bok], 0FF00h   ; (24.9: the board not drawn, none pending)
    mov byte [st_tsum], 0       ; (no ledger up: its byte lies over st_cpg)
    call st_ess
    mov bl, [es:RRST_TALK + RRTB_NODE]
    mov [st_tnode], bl
    mov bx, [es:RRST_TALK + RRTB_SPK]
    mov [st_tspk], bx
    mov bx, [es:RRST_TALK + RRTB_V0]
    mov [st_tv0], bx
    mov bx, [es:RRST_TALK + RRTB_V1]
    mov [st_tv1], bx
    mov byte [es:RRST_TALK + RRTB_OUT], RRTE_NONE
;   (falls into st_tmopen)

; st_tmopen - (REGULUS-SPEC 24.6, 24.11) THE TALK'S MISSION, out of the
; link's RRSL_MSN (taken: read and cleared): a slot + 1 - a STEP's talk -
; its {PLACE} the step's node, $0 the step's own V0 scaled or the pay, $1
; the step's V1 (or the header's) scaled by the giver's tier (24.8); else
; none. ES = STATE. Keeps AX (st_tstate's caller's PGK and its way back,
; the pages' stage: clobbered, a C on an encounter opened the TUTORIAL), clobbers
; the rest but DS ES
st_tmopen:
    push ax
    mov word [st_tmk], 0FFh     ; (st_tmk none, st_tmst 0)
    push es
    call st_esc
    xor al, al
    xchg al, [es:RRSL + RRSL_MSN]
    pop es
    dec ax
    cmp al, ML_N
    jae .x
    push ax
    call ms_ram
    pop ax
    jc .x
    call ms_ent
    cmp byte [es:bx + ML_SET], 0
    je .x
    test byte [es:bx + ML_STATE], MLS_FIRED ; (moved on since: no step's
    jz .x                       ; talk - a C again after an mstep)
    mov [st_tmk], al
    push bx
    call st_tmpl                ; ({PLACE}: the step's node, or its POI)
    pop bx
    call st_tmld
    cmp byte [st_tnode], RRTK_END   ; (24.6) STN's DOCK step: node 0FFh, the
    jne .nd                     ; step's own talk - its node, its chunk
    mov cl, [ms_stp + 10]
    mov dl, [ms_stp + 11]
    mov [st_tnode], dl
    call ms_chunk
.nd:
    mov al, [es:bx + ML_GNODE]
    call ms_tier
    mov ax, [ms_stp + MS_V0]
    or ax, ax
    jz .p
    call ms_scale
    jmp short .v0
.p:
    mov ax, [es:bx + ML_PAY]
.v0:
    mov [st_tv0], ax
    mov ax, [ms_stp + MS_V1]
    or ax, ax
    jnz .v1
    mov ax, [ms_hdr + MS_V1]
.v1:
    call ms_scale
    mov [st_tv1], ax
.x:
    pop ax
    ret

; st_tmld - ES:BX a live entry: its header and its step into ms_hdr,
; ms_stp. Keeps BX
st_tmld:
    mov al, [es:bx + ML_HDR]
    mov [ms_pi], al
    call ms_loadh
    mov ah, [es:bx + ML_STATE]
    and ah, MLS_STEP            ; (23.20: the header's record + 16 x the step)
    mov al, [ms_pi]
    jmp ms_loads

; st_topen - the talk's first node (st_pgo's, every row as paper): the
; speaker's NAME and the services (a station: its record, st_srec), then
; the node drawn
st_topen:
    call st_snd                 ; (the record and the topic ahead: 14.2)
    mov byte [st_tname], 0
    mov al, [st_svc]
    or al, RRTK_NOYARD          ; (RR_ABI 95: no RECYCLING but a yard's)
    mov [st_tsvn], al
    mov al, [st_tspk]
    and al, 7Fh                 ; (24.6: a station's mission talk, RRTS_ENC)
    cmp al, RRTS_STN            ; (28.11.12, 28.12.6: its back room, a
    je .st                      ; settlement - the planet's surface record)
    cmp al, RRTS_BACK
    je .st
    cmp al, RRTS_SETL
    jne .p
.st:
    call st_esc ; A STATION: its record, from its POI
    mov al, [st_tsid]
    inc ax
    mov [es:RRSL + RRSL_STN], al
    mov byte [st_scr], 1
    call st_srec
    mov byte [st_scr], ST_PAGES
    mov al, [st_svc]
    or al, RRTK_NOYARD          ; SCRAP RECYCLING: a RECYCLING YARD's alone
    cmp byte [st_yard], 0       ; (19.18.12) - the services' seventh line
    je .ny
    xor al, RRTK_NOYARD
.ny:
    mov [st_tsvn], al
    mov si, st_sname + 1
    jmp short .cp
.p:
    test al, RRTS_PILOT         ; A PILOT: rrtk_pnames by id (past the
    jz .d                       ; table: the first; an encounter's, 23.14.4)
    mov si, rrtk_pnames
    mov bl, [st_tsid]
    dec bl
    cmp bl, RRTK_NPIL
    jb .n
    xor bl, bl
.n:
    call st_strn                ; (its BL'th name)
.cp:
    push ds
    pop es
    mov di, st_tname
    mov cx, 9
    cld
.c:
    lodsb
    stosb
    or al, al
    loopnz .c
    mov byte [st_tname + 8], 0
.d:
;   (falls into st_tdraw)

; st_tdraw - THE NODE [st_tnode]: found in the window's topic - the
; speaker's (REGULUS-SPEC 21.3: none STORY, a station HAILS, a pilot
; PARLEY; each topic numbers its own nodes) - its
; lines listed, its rows put over what they held, the box, the foot; the
; typing from nothing. A node not found ends the talk
st_tdraw:
    mov ax, 0101h               ; (the form: Hercules the wide lines)
    cmp word [G(RRG_SH)], 300
    jb .w
    mov ax, 0202h
.w:
    mov [st_pwide], ah
    xor ah, ah
    mov [st_pind], ax
    mov bl, [st_tspk]           ; THE TOPIC: the speaker's - past a
    mov al, RRK_ENC             ; settlement (RRTS_ENC) THE ENCOUNTER'S CHUNK
    cmp bl, RRTS_SETL           ; (REGULUS-SPEC 23.14.4, RRSV_TOPIC's RRK_ENC)
    ja .tg
    xor bh, bh
    mov al, [st_ttop + bx]
.tg:
    xor dl, dl
    mov ah, RRSV_TOPIC
    call st_spsv
    jc .gone
    call st_esm                 ; THE ENTRY: (kind 1, id the node)
    mov si, RRK_WIN + RRK_HEAD
    mov cl, [es:RRK_WIN + 6]
    xor ch, ch
    mov al, [st_tnode]
    jcxz .gone
.f:
    cmp byte [es:si], 1
    jne .fn
    cmp [es:si + 1], al
    je .got
.fn:
    add si, 4
    loop .f
.gone:
    xor al, al                  ; (no words: the talk ends, nothing done)
    jmp st_tfin
.got:
    mov si, [es:si + 2]
    add si, RRK_WIN
    mov al, [es:si]             ; THE BOX: 0FFh none, a portrait (3) on its
    xor ah, ah                  ; side, else the placeholder at the right
    cmp al, RRTK_PNONE
    je .bx
    mov ah, 3
    cmp al, 3
    jne .bx
    mov ah, [es:si + 1]
    and ah, 1
    or ah, 4
.bx:
    mov [st_pnew], ah
    cmp ah, 4                   ; THE COLUMN: past a box on the left (the
    mov ax, [st_pind]           ; indent, the box, the indent), else the
    jne .x0                     ; indent
    shl ax, 1
    add ax, ST_PBW0
    call st_pw2
    jb .x0
    add ax, ST_PBW1 - ST_PBW0
.x0:
    mov [st_tx0], ax
    inc si
    inc si
    mov [st_tttl], si           ; the TITLE...
    call .z
    call .z                     ; ...past it and the sub
    mov cl, [es:si]             ; THE LINES: row, length (0FFh a service's
    inc si                      ; line: the pointer its name), the text
    mov byte [st_tnl], 0
    mov di, st_tlin
    mov bx, 2                   ; (the first text row; BH: no blank before
                                ; the first paragraph)
.para:
    or cl, cl
    jz .ch
    dec cl
    add bl, bh
    mov bh, 1
    push cx
    cmp word [es:si], RRTK_SVC  ; (04h and its NUL: a little-endian word)
    jne .txt
    mov dx, si                  ; THE SERVICES: a line a service offered
    mov si, rrtk_svcs
    mov ah, 1
.sv:
    test [st_tsvn], ah
    jnz .s1
    call .add
    mov [di - 2], si
    mov byte [di - 3], 0FFh
.s1:
    push ax
.s2:
    lodsb                       ; (DS: past this name)
    or al, al
    jnz .s2
    pop ax
    shl ah, 1
    jns .sv                     ; (seven names: bits 1..64, RR_ABI 95)
    mov si, dx
    inc si
    inc si
    call .skl
    call .skl
    pop cx
    jmp short .para
.txt:
    mov dx, si                  ; DX = the text
    call .z
    call st_pw2                 ; the narrow list, or the wide one
    jb .l0
    call .skl
.l0:
    mov ch, [es:si]
    inc si
.ln:
    or ch, ch
    jz .le
    dec ch
    call .add
    mov al, [es:si]
    mov [di - 3], al
    mov [di - 2], dx
    inc si
    xor ah, ah
    add dx, ax
    push bx
    mov bx, dx
    cmp byte [es:bx], ' '
    pop bx
    jne .ln
    inc dx
    jmp short .ln
.le:
    call st_pw2
    jae .lx
    call .skl                   ; (narrow: past the wide list too)
.lx:
    pop cx
    jmp .para
.ch:
    inc bl                      ; THE CHOICES: a blank row, then a row each
    mov [st_tcrow], bl
    mov al, [es:si]
    mov [st_tnch], al
    inc si
    mov [st_tch0], si
    mov byte [st_tgrey], 0      ; the greyed: a choice whose condition fails
    xor cx, cx
.gr:
    mov al, [st_tnch]
    and al, 7
    cmp cl, al
    jae .rows
    push cx
    mov al, cl
    call st_tchp
    call st_tpast
    call st_tconds
    pop cx
    jnc .g1
    cmp byte [st_top], RRTO_IFNOROOM    ; (24.11.1) an IFNOROOM failing HIDES
    jne .gn                     ; its choice - the node's LAST (rrtalk --check):
    dec byte [st_tnch]          ; one fewer, the loop's end (NO ROOM, LEAVE IT
    jmp short .gr               ; with room for the crate)
.gn:
    cmp byte [st_top], RRTO_IFNEWS  ; (21.15.7) an IFNEWS failing HIDES its
    jne .gm                     ; choice - the node's first (rrtalk --check):
    call st_tskops              ; the choices start past it, one fewer
    inc si
    mov [st_tch0], si
    dec byte [st_tnch]
    jmp short .gr
.gm:
    mov al, 1
    shl al, cl
    or [st_tgrey], al
.g1:
    inc cx
    jmp short .gr
.add:                           ; a line at row BL: DI -> its 4 bytes
    cmp byte [st_tnl], ST_TLN
    jae .a1
    inc byte [st_tnl]
    mov [di], bl
    add di, 4
.a1:
    inc bl
    ret
.z:                             ; ES:SI past a NUL-ended string
    inc si
    cmp byte [es:si - 1], 0
    jne .z
    ret
.skl:                           ; ES:SI past a line list
    mov al, [es:si]
    xor ah, ah
    add si, ax
    inc si
    ret
.rows:
    mov word [st_t3], 0         ; THE ROWS: each put over what it held
.row:
    call st_t3bx
    cmp bx, [st_prows]
    jb .r0
    jmp .box
.r0:
    call st_tclrp
    or bx, bx
    jnz .r1
    call st_esm                 ; row 0: THE TITLE (AT_LAB), the
    mov si, [st_tttl]           ; speaker's name for RRTK_NAME
    mov di, 1
    call st_pccx
    mov al, AT_LAB
    call st_texp
    mov ax, di
    call st_t3bx
    call st_plsw
    cmp cx, ax
    jae .t1
    mov cx, ax
.t1:
    xor ax, ax
    jmp .put
.r1:
    cmp bx, 1                   ; ROW 1, blank: at the opening (its st_plen
    jne .r2                     ; the width) the paper ROUND THE NAME - over
    cmp byte [st_plen + 1], 0   ; it, view y 0 .. st_pwide - 1, and under
    je .r1n                     ; it, y 8 + st_pwide .. 15 (19.14.5, 20.4)
    mov byte [st_role], R_BG
    call st_pccx
    shl cx, 1
    shl cx, 1
    shl cx, 1
    push cx
    mov dl, [st_pwide]
    xor dh, dh
    push dx
    xor ax, ax
    xor bx, bx
    call st_span
    pop bx
    pop cx
    mov dx, 8
    sub dx, bx
    add bx, 8
    xor ax, ax
    call st_span
.r1n:
    jmp .nul
.r2:
    mov al, [st_pnew]           ; THE BAND (rows 2 .. 2 + the box's), when
    cmp al, [st_pside]          ; the side changed: paper round the box
    je .same
    or al, al
    jz .whole
    mov dx, ST_PBH0 + 2
    call st_pw2
    jb .r4
    mov dx, ST_PBH1 + 2
.r4:
    cmp bx, 2
    jb .whole
    cmp bx, dx
    jae .whole
    call st_pbcol               ; AX = its first cell, DX past its last
    push dx
    mov cx, ax
    call st_t3bx
    call st_bx8
    push bx
    xor ax, ax
    call st_tput0               ; left of the box
    pop bx
    pop ax
    call st_pccx
    sub cx, ax
    call st_ax8
    call st_tput0               ; right of it
    jmp short .nul
.whole:                         ; (the side changed: from cell 0)
    xor ax, ax
    call st_t3bx
    mov cl, [st_plen + bx]
    xor ch, ch
    jmp short .put
.same:                          ; (the same side: the text column on)
    mov ax, [st_tx0]
    mov cl, [st_plen + bx]
    xor ch, ch
    sub cx, ax
    jbe .nul
.put:                           ; AX = the first cell, CX cells
    jcxz .nul
    call st_t3bx
    call st_bx8
    jnz .py                     ; row 0, THE NAME: st_pwide (1, Hercules 2)
    mov bl, [st_pwide]          ; pixel rows clear of the view's top frame
.py:
    call st_ax8
    call st_tput0
.nul:
    call st_t3bx
    or bx, bx
    jz .nx
    mov byte [st_plen + bx], 0
.nx:
    inc word [st_t3]
    jmp .row
.box:
    mov al, [st_pnew]           ; THE BOX, when the side changed
    cmp al, [st_pside]
    je .foot
    mov [st_pside], al
    or al, al
    jz .foot
    call st_pbox
.foot:
    xor ax, ax                  ; THE TYPING from nothing
    mov [st_tcl], al
    mov [st_tcc], al
    mov [st_tdone], al
    mov [st_tskip], al
    mov [st_tsh], ax
    mov al, [st_tnch]           ; THE CURSOR on THE DEFAULT (20.8.2, the
    mov cl, RRTK_DSHIFT         ; count byte's bits 3-4: a demand's refusal,
    shr al, cl                  ; so a stray Enter fights, never pays)
    and al, 3
    mov ah, [st_tnch]           ; ...and NEVER ON A GREYED ONE (20.8.4, the
    and ah, 7                   ; owner's 2026-12-16 "When 'Any news' doesn't
    mov ch, ah                  ; have any news ... move the default
    cmp al, ah                  ; selection off it"): the next not greyed,
    jb .dk                      ; (a HIDDEN default, NO ROOM, LEAVE IT with
    xor al, al                  ; room - st_tnch one fewer: from the first)
.dk:
    mov dl, al
.dg:                            ; round; all greyed, the default
    mov cl, al
    mov bl, 1
    shl bl, cl
    test [st_tgrey], bl
    jz .ds
    inc ax
    cmp al, ah
    jb .dw
    xor al, al
.dw:
    dec ch
    jnz .dg
    mov al, dl
.ds:
    mov [st_tsel], al
    mov ax, [st_tnow]
    mov [st_tt0], ax
    cmp byte [st_tsum], 0       ; (THE LEDGER up, the page made again - a
    je st_tfoot                 ; new geometry: the ledger again)
    jmp st_tlpage
;   (falls into st_tfoot)

; st_tfoot - THE KEYS in the cockpit's foot strip: ENTER:ON ESC:SKIP for a
; talk Esc ends, ARROWS ENTER ESC otherwise
st_tfoot:
    mov byte [st_twhy], 0
    mov si, st_s_fpsk
    test byte [st_tnch], RRTK_EEND
    jnz .f
    mov si, st_s_ftk
.f:
st_tfoot1:
    mov al, AT_VAL
st_tfoota:                      ; (...in attribute AL: 23.18.8's banner)
    push si
    push ax
    mov cx, 20
    call st_tclrv
    pop ax
    pop si
    jmp st_foota

; st_texp - ES:SI a NUL-ended stored text (its tokens expanded) into st_tb
; at cell DI, to CX at most, attribute AL -> DI past it, SI past the NUL.
; DX = a byte count limit (0FFFFh: to the NUL)
st_texp:
    mov dx, 0FFFFh
st_texpn:
    mov [st_tattr], al
.l:
    or dx, dx
    jz .x
    dec dx
    mov al, [es:si]
    inc si
    or al, al
    jz .x
    cmp al, RRTK_HEAD           ; (24.9.2: a label ends at its head)
    je .x
    cmp al, RRTK_D1 + 2         ; (RRTK_SVC, 4, is a paragraph's alone)
    ja .ch
    push dx                     ; A TOKEN: its string, then on
    push si
    push es
    push cx
    call st_ttok
    pop cx
    mov al, [st_tattr]
    call st_tat
    pop es
    pop si
    pop dx
    jmp short .l
.ch:
    cmp di, cx
    jae .l
    mov [st_tb + di], al
    mov ah, [st_tattr]
    mov [st_ta + di], ah
    inc di
    jmp short .l
.x:
    ret

; st_ttok - AL = a token -> DS:SI its string: the speaker's name, V0 /
; V1 in decimal, or (21.15.3) {PLACE}: the node the last `learn` named
st_ttok:
    cmp al, RRTK_D1             ; (24.9.2) {D1}..{D3}: where they go
    jae .d
    cmp al, RRTK_B1             ; (24.9) {B1}..{B3}: the board's rows, `-`
    jb .t                       ; past its offers
    sub al, RRTK_B1
    push ax
    call st_bget
    pop ax
    mov si, st_s_bnone
    cmp al, [st_bn]
    jae .x
    mov ah, ST_BROW
    mul ah
    add ax, st_brow
    xchg ax, si
    ret
.t:
    mov si, st_tname
    cmp al, RRTK_NAME
    je .x
    mov si, in_place
    cmp al, RRTK_PLACE
    je .x
    push di
    mov bx, st_tv0
    cmp al, RRTK_V0
    je .v
    mov bx, st_tv1
.v:
    mov ax, [bx]
    call st_d16
    pop di
.x:
    ret
.d:                             ; (24.9.2, 2026-12-12: "tell us what system
    sub al, RRTK_D1             ; ... BEFORE we accept it") offer n's step
    push ax                     ; 1: IN THIS SYSTEM, or its system's name,
    call st_bget                ; `, ` and its jumps from HERE - 1 JUMP, n
    pop ax                      ; JUMPS (one digit: MS_MOVEMAX); `-` past
    mov si, st_s_bnone          ; the offers (rrmsn.board_dest)
    cmp al, [st_bn]
    jae .x
    mov ah, 8
    mul ah
    xchg ax, bx
    mov bl, [st_bo + bx + 5]    ; (the offer's step 1 node; BH 0)
    call st_ess
    mov si, st_s_dhere
    cmp bl, [es:RRST_RUN + RRRN_NODE]
    je .x
    push di                     ; (st_texp's cell: kept)
    call in_name                ; (in_place)
    call st_nodeal
    call in_hops
    push ds
    pop es
    mov si, in_place
    mov di, st_db
    call .cp
    mov ax, 202Ch               ; ', '
    stosw
    mov al, [in_dist + bx]
    push ax
    add al, '0'
    stosb
    mov si, st_s_djmp
    call .cp
    pop ax
    dec al
    jnz .z
    dec di                      ; (1 JUMP)
.z:
    mov byte [di], 0
    pop di
    mov si, st_db
    ret
.cp:
    lodsb
    or al, al
    jz .r
    stosb
    jmp short .cp
.r:
    ret

; st_tline - AL = a line of the node -> st_tb from cell 0 its cells (the
; tokens expanded; a service's name), AX = how many, BX = its text row
st_tline:
    call st_pccx
    push ax
    call st_tclrv
    pop ax
    xor ah, ah
    mov bx, ax
    shl bx, 1
    shl bx, 1
    mov dl, [st_tlin + bx + 1]
    mov si, [st_tlin + bx + 2]
    mov bl, [st_tlin + bx]
    push bx
    xor di, di
    call st_pccx
    mov al, AT_VAL
    cmp dl, 0FFh
    jne .t
    call st_tat                 ; (a service: DS:SI its name)
    jmp short .r
.t:
    xor dh, dh
    call st_esm
    call st_texpn
.r:
    mov ax, di
    pop bx
    xor bh, bh
    ret

; st_ttype - THE TYPING, every frame of a talk (st_frame): the characters
; due by now (RRTK_RATE a tick since the node was drawn; all of them after
; Enter) put as runs of the cells newly shown, line by line; the choices
; when the text is out
st_ttype:
    cmp byte [st_tdone], 0
    jne st_ttok.r
    mov ax, 0FFFFh
    cmp byte [st_tskip], 0
    jne .tg
    mov ax, [st_tnow]
    sub ax, [st_tt0]
%if RRTK_RATE > 1
    mov cx, RRTK_RATE
    mul cx
%endif
.tg:
    mov [st_ttg], ax
.l:
    mov al, [st_tcl]
    cmp al, [st_tnl]
    jae .done
    mov ax, [st_ttg]
    cmp ax, [st_tsh]
    jbe st_ttok.r
    mov al, [st_tcl]
    call st_tline               ; AX = the line's cells, BX = its row
    mov cl, [st_tcc]
    xor ch, ch
    sub ax, cx
    jbe .nl
    mov dx, [st_ttg]
    sub dx, [st_tsh]
    cmp ax, dx
    jbe .k
    mov ax, dx
.k:
    push bx                     ; THE RUN: cells tcc .. tcc + AX of the line,
    push ax                     ; moved to the start of st_tb and put at the
    push ds                     ; column + tcc
    pop es
    mov si, st_tb
    add si, cx
    mov di, st_tb
    push cx
    mov cx, ax
    cld
    rep movsb
    pop cx
    mov si, st_ta
    add si, cx
    mov di, st_ta
    mov cx, ax
    rep movsb
    pop cx                      ; CX = the run's cells
    pop bx
    add [st_tsh], cx
    mov al, [st_tcc]
    xor ah, ah
    add [st_tcc], cl
    add ax, [st_tx0]
    push bx
    mov dl, al
    add dl, cl
    mov [st_plen + bx], dl      ; (the row's end on the card)
    call st_ax8
    call st_bx8
    call st_tput0
    pop bx
    jmp .l
.nl:
    inc byte [st_tcl]
    mov byte [st_tcc], 0
    jmp .l
.done:
    mov byte [st_tdone], 1      ; THE CHOICES, once
    xor cx, cx
.c:
    mov al, [st_tnch]
    and al, 7
    cmp cl, al
    jae .x
    push cx
    mov al, cl
    call st_tchh                ; (24.9.2: its head, once)
    pop cx
    push cx
    mov al, cl
    call st_tch1
    pop cx
    inc cx
    jmp short .c
.x:
    ret

; st_tchp - AL = a choice -> ES:SI its LABEL (MODELS)
st_tchp:
    call st_esm
    mov si, [st_tch0]
    mov cl, al
.l:
    or cl, cl
    jz .x
    call .z                     ; past the label...
    call st_tskops              ; ...its ops and its next
    inc si
    dec cl
    jmp short .l
.x:
    ret
.z:
st_tpast:                       ; ES:SI past a NUL-ended string
    inc si
    cmp byte [es:si - 1], 0
    jne st_tpast
    ret

; st_tskops - ES:SI at a choice's OPS -> SI at its 0 (the next follows)
st_tskops:
.l:
    mov al, [es:si]
    or al, al
    jz .x
    call st_topnd
    jmp short .l
.x:
    inc si
    ret

; st_topnd - ES:SI at an op -> SI past it and its operands (rrtk_olen; its
; 0FFh: a LENGTH byte and that many, a ROLL's body - 20.14). Clobbers BX
st_topnd:
    mov bl, [es:si]
    inc si
    cmp bl, RRTK_NOPS
    ja .x
    xor bh, bh
    mov bl, [rrtk_olen + bx - 1]
    inc bl                      ; (0FFh: the length, and the byte that
    jnz .n                      ; holds it)
    mov bl, [es:si]
    inc bx
    inc bx
.n:
    dec bx
    add si, bx
.x:
    ret

; st_tchr - AL = a choice -> BX its ROW: the first choice's on, a head
; (24.9.2) a row over its choice and a blank row after it; DX its head's
; text (MODELS), 0 none. Clobbers AX, CX, SI, ES
st_tchr:
    mov ch, al
    mov bl, [st_tcrow]
    xor bh, bh
    call st_esm
    mov si, [st_tch0]
.l:
    xor dx, dx                  ; THE LABEL, to its NUL: a head past RRTK_HEAD
.z:
    mov cl, [es:si]
    inc si
    cmp cl, RRTK_HEAD
    jne .t
    mov dx, si
.t:
    or cl, cl
    jnz .z
    or dx, dx
    jz .n
    inc bx                      ; (its head's row)
.n:
    sub ch, 1
    jc .x                       ; (the one asked)
    inc bx                      ; past its row...
    or dx, dx
    jz .o
    inc bx                      ; ...and a head's blank
.o:
    push bx
    call st_tskops              ; past its ops and its next
    pop bx
    inc si
    jmp short .l
.x:
    ret

; st_tchh - AL = a choice: its HEAD's row put (24.9.2: THE BOARD's `1: {D1}`
; over the offer), nothing for a choice with none. The head is the choices'
; - put once, when they are; the cursor puts only the rows it moved
st_tchh:
    call st_tchr
    or dx, dx
    jz .x
    dec bx
    push bx
    push dx
    call st_tclrp
    pop si
    call st_esm
    xor di, di
    call st_pccx
    mov al, AT_VAL
    call st_texp
    pop bx
    jmp st_tch1.put
.x:
    ret

; st_tch1 - AL = a choice: its row put - '>' on the chosen one, the label
; (AT_TTL chosen, AT_VAL else, A_GREY when its condition fails) - over what
; the row held. Under a head (24.9.2) the label a cell in and the mark `->`
st_tch1:
    push ax
    call st_tclrp
    pop ax
    push ax
    call st_tchr                ; BX = its row, DX = its head
    pop ax
    push bx
    mov di, 2                   ; (the label's cell, the chosen's mark)
    mov bx, '> '
    or dx, dx
    jz .h
    inc di
    mov bx, '->'
.h:
    push ax
    mov ah, AT_VAL
    cmp al, [st_tsel]
    jne .s
    mov [st_tb], bx
    mov ah, AT_TTL
.s:
    mov cl, al
    mov al, 1
    shl al, cl
    test [st_tgrey], al
    jz .g
    or ah, A_GREY
    cmp ah, AT_TTL | A_GREY     ; GREYED and chosen: solid on white,
    jne .g                      ; paper, no checker on an inverse bar
    mov ah, AT_GSEL             ; (19.14, as STN's menu)
.g:
    pop bx
    push bx
    push ax
    mov al, bl
    call st_tchp                ; (DI kept)
    pop ax
    mov al, ah
    call st_pccx
    call st_texp
    mov al, [st_tattr]          ; (20.13) greyed by a REQUIREMENT: its
    test al, A_GREY             ; reason after the label, " (NEED n RES)"
    jnz .gr                     ; (chosen too: AT_GSEL)
    cmp al, AT_GSEL
    jne .ng
.gr:
    pop ax
    push ax
    push di
    call st_tchp
    call st_tpast
    call st_tconds              ; (CF=1: AL the reason, SI the op)
    pop di
    cmp al, RRTK_WMADE
    jne .ng
    push di
    call st_tneed               ; (DS:SI the words; DI st_fwb's)
    pop di
    mov al, [st_tattr]
    call st_pccx
    call st_tat
.ng:
    pop bx                      ; (the choice)
    pop bx                      ; the row (st_tchr's)
.put:                           ; BX = a row, DI its cells in st_tb
    mov ax, [st_tx0]
    add ax, di                  ; (its end on the card)
    call st_plsw
    sub cx, [st_tx0]
    ja .c
    xor cx, cx
.c:
    cmp cx, di
    jae .p
    mov cx, di
.p:
    mov ax, [st_tx0]
    call st_ax8
    call st_bx8
    xor si, si
    jmp st_tput

; st_ktalk - AX = a key in a talk: Esc (the end, or the last choice),
; Enter (the rest of the text, or the choice), Up and Down (the choice)
st_ktalk:
    cmp byte [st_tsum], 0       ; (THE LEDGER up: any key goes on)
    je .k00
    jmp st_tlgo
.k00:
    cmp byte [st_twhy], 0       ; (a reason in the foot: the keys again)
    je .k
    push ax
    call st_tfoot
    pop ax
.k:
    cmp al, 27
    jne .e
    test byte [st_tnch], RRTK_EEND
    jz .last
    xor al, al
    jmp st_tfin
.last:
    mov al, [st_tnch]
    and al, 7
    dec ax
    jmp short st_ttake
.e:
    cmp al, 0Dh
    jne .a
    cmp byte [st_tdone], 0
    jne .tk
    mov byte [st_tskip], 1
    jmp st_ttype
.tk:
    mov al, [st_tsel]
    jmp short st_ttake
.a:
    cmp byte [st_tdone], 0
    je .x
    call st_arrow
    mov ah, [st_tsel]
    cmp al, 'u'
    jne .d
    or ah, ah
    jz .x
    dec ah
    jmp short .mv
.d:
    cmp al, 'd'
    jne .x
    inc ah
    mov al, [st_tnch]
    and al, 7
    cmp ah, al
    jae .x
.mv:
    mov al, ah                  ; the old row and the new
    xchg al, [st_tsel]
    call st_tch1
    mov al, [st_tsel]
    jmp st_tch1
.x:
    ret

; st_ttake - AL = a choice TAKEN: its conditions (one failing: its REASON
; in the foot, nothing done), its actions in order (one that ENDS: the talk
; ends with its outcome), then its next node or END
st_ttake:
    call st_tchp
    call st_tpast
    call st_tconds
    jnc .act
    cmp al, RRTK_WMADE          ; (20.13) a requirement's: NEED n RES
    jne .w0
    call st_tneed
    mov byte [bx], 0            ; (its ')' gone, its ' (' skipped)
    inc si
    inc si
    jmp short .wf
.w0:
    mov bl, al                  ; THE REASON: rrtk_whys' AL'th
    mov si, rrtk_whys
    call st_strn
.wf:
    call st_tfoot1
    mov byte [st_twhy], 1
    ret
.act:
    mov byte [st_tgoto], RRTK_END   ; (24.9: a board's node, none)
    mov byte [st_tleft], 0      ; (20.13.1: 1 a give's units left behind;
                                ; 20.13.2: 2 an upgrade at its max; 21.15.3:
                                ; 4 a learn's word in st_s_tlrn; 23.18.8: 8
                                ; with 4, the word a MEETING's - held)
    push si                     ; (THE LEDGER, a prototype: what the
    push es                     ; page can say, before - rrtlog.inc)
    xor bx, bx
    call st_tlcp
    pop es
    pop si
.a:
    mov al, [es:si]             ; THE ACTIONS
    or al, al
    jz .nx
    cmp al, RRTO_ROLL           ; (20.14) THE ROLL, the last: on with the
    jne .a1                     ; outcome's actions, its 0 and its next
    call st_troll               ; as the choice's own
    jmp short .a
.a1:
    push si
    call st_tact
    pop si
    jc .fin                     ; (AL the outcome)
    call st_esm
    call st_topnd
    jmp short .a
.nx:
    mov al, [st_tgoto]          ; THE NEXT: a board's node (24.9), END, or
    cmp al, RRTK_END            ; the node
    jne .go0
    mov al, [es:si + 1]
.go0:
    xor ah, ah                  ; (THE LEDGER first, when a thing moved:
    call st_tlshow              ; any key comes back at .go, st_tlgo)
    jc .ret
.go:
    cmp al, RRTK_END
    je .end
    mov [st_tnode], al
    call st_tdraw
    mov al, [st_tleft]          ; (20.13.1) A GIVE THAT DID NOT FIT, SAID:
    mov si, st_s_tleft          ; the foot, until a key (as a reason is);
    test al, 1                  ; else (20.13.2) an upgrade at its max
    jnz .wf
    mov si, st_s_tmax
    test al, 2
    jnz .wf
    mov si, st_s_tlrn           ; (21.15.3) A LEARN, SAID: CHART: NAME, or
    test al, 4                  ; NOTHING NEW (st_tlearn)
    jz .ret
    test al, 8                  ; (23.18.8) A MEETING: NEW PILOT MET held
    jz .wf                      ; while the node is up (st_twhy 0: no key
    mov al, AT_SEL              ; puts the keys back) and in AT_SEL, the
    jmp st_tfoota               ; strip's banner
.ret:
    ret
.fin:                           ; AN ACTION ENDED THE TALK, AL the outcome
    mov ah, al                  ; (THE LEDGER first: its key ends it)
    mov al, RRTK_END
    call st_tlshow
    jc .ret
    mov al, ah
    jmp st_tfin
.end:
    xor al, al
;   (falls into st_tfin)

; st_tfin - THE TALK ENDS, AL = its outcome (RRTE_*): the talk block's
; RRTB_OUT; DOCK the station screen (the station greeted), FIGHT and LEAVE
; the simulation's EVT_TALK through the link (RRSL_TALK); then back where
; the talk was opened (st_pend)
st_tfin:
    push ax
    call st_tmend
    pop ax
    call st_ess
    mov [es:RRST_TALK + RRTB_OUT], al
    cmp al, RRTE_DOCK
    jne .ev
    mov byte [st_pin], 0        ; THE DOCK: the station screen, from its
    call st_esc ; POI (the talk's speaker) - STN's next
    mov al, [st_tsid]           ; FRAME puts the foot strip back and asks
    inc ax                      ; the mode STATION (st_pgback, 19.13.2)
    mov [es:RRSL + RRSL_STN], al
    mov al, RRPGB_DOCK
    jmp st_pghand
.ev:
    cmp al, RRTE_FIGHT          ; FIGHT, LEAVE, FILL: the simulation's
    jb .bk                      ; EVT_TALK (FLT's link: RRSL_TALK, TALK_ENGAGE
    dec ax                      ; 1, TALK_LEAVE 2 - 20.8; TALK_FILL 3, 17.8.2)
    call st_esc
    mov [es:RRSL + RRSL_TALK], al
.bk:
    jmp st_pend

; st_tconds - ES:SI at a choice's OPS: its CONDITIONS tested -> CF=0 all
; pass, SI at the first action (or the 0); CF=1 one fails, AL = its reason
; (rrtk_whys' index)
st_tconds:
.l:
    mov al, [es:si]
    or al, al
    jz .ok
    cmp al, 20h
    jae .ok
    call st_tcone
    jc .f
    call st_topnd
    jmp short .l
.f:
    mov bl, [st_top]
    mov al, [st_tmwhy]          ; (24.11) canmsn's grey, by its test;
    cmp bl, RRTO_CANMSN         ; (28.11.7) iflot's
    je .fx
    cmp bl, RRTO_IFLOT
    je .fx
    mov al, RRTK_WCARGO         ; has MCARGO: CARGO NOT ABOARD, never NEED
    cmp bl, RRTO_HAS
    jne .f1
    cmp byte [es:si + 1], RRTK_RMCARGO
    je .fx
.f1:
    xor bh, bh
    mov al, [rrtk_why + bx - 1]
.fx:
    stc
    ret
.ok:
    clc
    ret

; st_tcone - ES:SI at a CONDITION (MODELS), AL its code: tested -> CF=1 it
; fails ([st_top] its code). Keeps SI ES; clobbers the rest but DS
st_tcone:
    mov [st_top], al
    mov bx, [es:si + 1]         ; (the operand, a word or a byte; a
    call st_tdx                 ; resource's amount after its byte)
    push si
    push es
    call st_tcond
    pop es                      ; (ES: MODELS again - st_tcond's is STATE)
    pop si
    ret

; st_troll - (REGULUS-SPEC 20.14) ES:SI at a ROLL (MODELS): its outcomes
; WEIGHED - the base and the delta of each mod whose condition holds
; (st_tcone), clamped 0..255 - the dice drawn and one PICKED, as rrtalk.roll:
; t = (hi(in_hash(HERE << 8 | outcome 1's node, XOR jumps << 3 unless
; PLACE)) x T) >> 8, the first outcome whose running sum passes t (T = 0:
; outcome 1) -> ES:SI at its actions (they, their 0 and its next follow, as
; a choice's do). A `fitted` mod with a positive delta held on the outcome
; picked: NAME HELPED, said in the foot (st_s_tlrn, st_tleft 4). Clobbers
; all but DS ES
st_troll:
    mov bl, [es:si + 1]         ; the key's node: the choice's own next,
    xor bh, bh                  ; past the body and the choice's 0
    mov al, [es:si + bx + 3]
    mov [st_rnd], al
    mov al, [es:si + 2]         ; n | PLACE
    mov [st_rfl], al
    and al, 7
    mov [st_rn], al
    add si, 3
    push si                     ; (outcome 1)
    xor ax, ax
    mov [st_rT], ax
    mov di, st_rw
.o:                             ; THE WEIGHTS: AX the base (AH 0)
    mov al, [es:si]
    mov [st_rwk], ax
    mov byte [di + 4], 0        ; (st_rhl: no help yet)
    mov cl, [es:si + 1]         ; its mods
    inc si
    inc si
.m:
    or cl, cl
    jz .mx
    inc si                      ; (past the delta: its condition)
    mov al, [es:si]
    push cx
    push di
    call st_tcone               ; CF=1 it fails
    pop di
    pop cx
    mov al, [es:si - 1]         ; the delta, added while it holds
    jc .mn
    cbw
    add [st_rwk], ax
    or al, al
    jle .mn
    cmp byte [es:si], RRTO_FITTED   ; a raise by a utility: the first, the
    jne .mn                     ; help this outcome would say
    cmp byte [di + 4], 0
    jne .mn
    mov al, [es:si + 1]
    mov [di + 4], al
.mn:
    call st_topnd
    dec cl
    jmp short .m
.mx:
    mov ax, [st_rwk]            ; at 0..255
    or ax, ax
    jns .c1
    xor ax, ax
.c1:
    or ah, ah
    jz .c2
    mov ax, 255
.c2:
    mov [di], al
    add [st_rT], ax
    inc di
    call st_tskops              ; past its actions and their 0...
    inc si                      ; ...and its next
    mov ax, di
    sub ax, st_rw
    cmp al, [st_rn]
    jb .o
    call st_ess                 ; THE DICE
    mov ah, [es:RRST_RUN + RRRN_NODE]
    mov al, [st_rnd]
    test byte [st_rfl], RRTK_RPLACE
    jnz .pl
    mov dx, [es:RRST_RUN + RRRN_JUMPS]  ; (the board's mix: a later visit
    mov cl, 3                   ; can differ, this one cannot)
    shl dx, cl
    xor ax, dx
.pl:
    call in_hash
    mov al, ah
    xor ah, ah
    mul word [st_rT]            ; t = hi x T >> 8
    mov al, ah
    mov ah, dl
    xor bx, bx                  ; THE PICK: BX the outcome, CX the sum
    xor cx, cx
    xor dh, dh
.p:
    mov dl, [st_rw + bx]
    add cx, dx
    cmp ax, cx
    jb .pk
    inc bx
    cmp bl, [st_rn]
    jb .p
    xor bx, bx                  ; (T = 0: outcome 1)
.pk:
    pop si
    call st_esm
    mov dl, bl
    mov al, [st_rhl + bx]       ; HELPED: the utility's name (its item's),
    or al, al                   ; said on the next node
    jz .wk
    push si
    push es
    add al, RRTK_UITEM
    call st_itema               ; (DS:SI its record: the name, 10 cells)
    push ds
    pop es
    mov di, st_s_tlrn
    mov cx, 10
    cld
    call st_tneed.cp1
    mov si, st_s_thlp
    mov cx, ST_THLPN
    rep movsb
    or byte [st_tleft], 4
    pop es
    pop si
.wk:                            ; ON TO IT: DL outcomes passed, then its
    call .hd                    ; header and mods
    or dl, dl
    jz .x
    call st_tskops
    inc si
    dec dl
    jmp short .wk
.hd:                            ; (ES:SI at an outcome -> at its actions)
    mov cl, [es:si + 1]
    inc si
    inc si
.h:
    or cl, cl
    jz .x
    inc si
    call st_topnd
    dec cl
    jmp short .h
.x:
    ret

; st_tcond - AL = a condition, BX = its operand (a word, or BL a byte; a
; resource's amount in DX) -> CF=1 it fails. A reserved one passes
; (rrtalk.py --check refuses it)
st_tcond:
    cmp al, RRTO_IFNOROOM       ; (24.11.1) IFNOROOM: ROOM's inverse, the
    jne .c00                    ; same operands (failing, it HIDES: st_tdraw)
    mov al, RRTO_ROOM
    call .c2
    cmc
    ret
.c00:
    cmp al, RRTO_IFCONTRA       ; (28.11.7) IFCONTRA, IFLAW, IFBACK, IFLOT
    jb .c0
    cmp al, RRTO_IFLOT
    ja .c0
    jmp st_tkcond
.c0:
    cmp al, RRTO_IFCR
    jne .c1
    mov dx, bx                  ; (ifcr v: has CR v)
    mov bl, RRTK_RCR
    jmp short .has
.c1:
    cmp al, RRTO_HAS
    jne .c2
.has:                           ; (20.13) HAS: the run holds DX of resource BL
    push dx
    call st_thave               ; DX:AX held
.cmp:
    pop bx
    push ax
    call st_tval                ; AX the amount ($0, $1)
    mov bx, ax
    pop ax
    or dx, dx
    jnz .ok
    cmp ax, bx
    ret                         ; (CF: below)
.c2:
    cmp al, RRTO_ROOM           ; (20.13.1) ROOM: the hold takes DX of item
    jne .c2a                    ; BL now (MCARGO: a crate, 24.11)
    mov bh, bl
    xor bl, bl                  ; BL the crate SWEPT first: none - unless
    mov al, [es:si + 3]         ; the word as written (ES:SI st_tcone's op)
    and al, (RRTK_VSWP | 2000h) >> 8    ; carries RRTK_VSWP, a literal's
    cmp al, RRTK_VSWP >> 8      ; ($0 / $1, 0FFFFh / 0FFFEh, have 2000h):
    jne .rw                     ; the choice ends the talk's mission (24.7)
    and dh, 0FFh - (RRTK_VSWP >> 8)
    mov bl, RRTK_RMCARGO
    call st_tmc                 ; (its I_MSN<slot>, 0 none)
.rw:
    xchg bl, bh
    cmp bl, RRTK_RMCARGO
    jne .rm
    mov bl, MS_IMSN0
.rm:
    push dx
    call st_troom               ; AX the units it takes (DX's RRTK_VFIT:
    pop dx                      ; an INSTALL's, the free slots too)
    and dh, 7Fh
    push dx
    xor dx, dx
    jmp short .cmp
.c2a:
    cmp al, RRTO_IFCARGO
    jne .c3
    call st_tcargo
    cmc
    ret
.c3:
    cmp al, RRTO_IFNEWS         ; (21.15.7) IFNEWS: the hail's TF_NEWS, SCR's
    jne .c3a                    ; roll (nv_news) - failing, it HIDES (st_tdraw)
    mov bl, RRTK_TFNEWS
    jmp short .c3b
.c3a:
    cmp al, RRTO_IFFLAG
    jne .c4
.c3b:
    call st_tflag
    jz .no
    jmp short .ok
.c4:
    cmp al, RRTO_IFNOT
    jne .c5
    call st_tflag
    jnz .no
    jmp short .ok
.c5:
    cmp al, RRTO_CANUP          ; (20.13.2) CANUP: a grade more of BL
    jne .c6
    jmp st_tcanup
.c6:
    mov cx, in_pick
    cmp al, RRTO_CANLEARN       ; (21.15.3) CANLEARN K W: a node lacking a
    je .cl                      ; kind of BL where BH names it; (22.14)
    mov cx, in_spick            ; CANSITE S W: one with ROOM for a site of
    cmp al, RRTO_CANSITE        ; kind BL
    jne .c7
.cl:
    call st_ess
    mov al, bh
    mov ah, bl
    jmp cx                      ; (CF=1: none - NOTHING NEW, NO ROOM THERE)
.c7:
    cmp al, RRTO_CANMSN
    je st_tcanm
    cmp al, RRTO_IFREP          ; (24.10) IFREP F N: standing F >= N, signed
    jne .c7f
    call st_ess
    mov al, bl
    call ms_stand
    cmp al, bh
    jl .no
    clc
    ret
.c7f:
    cmp al, RRTO_IFBOARD        ; (24.9) IFBOARD N: the board has offer N
    jne .c7g
    push bx
    call st_bget
    pop bx
    dec bx
    cmp bl, [st_bn]
    cmc
    ret
.c7g:
    call st_ess
    cmp al, RRTO_IFFUEL         ; (23.8, 23.16.3) IFFUEL n: SUBSPACE fuel
    jne .c8                     ; >= n units
    cmp [es:RRST_NAV + FNV_SFUEL], bl
    ret                         ; (CF: below)
.c8:
    cmp al, RRTO_IFSVC
    jne .c7h
    test [st_tsvn], bl
    jnz .no
.ok:
    clc
    ret
.no:
    stc
    ret
.c7h:
    cmp al, RRTO_IFKILLS        ; (20.14) IFKILLS v: the run's kills >= v
    jne .c7i
    call st_tval
    cmp [es:RRST_RUN + RRRN_KILLS], ax
    ret                         ; (CF: below)
.c7i:
    cmp al, RRTO_IFTIER         ; (20.14) IFTIER n: HERE's danger tier >= n
    jne .c7j
    call st_nodeal
    call ms_tier
    cmp cl, bl
    ret                         ; (CF: below)
.c7j:
    cmp al, RRTO_IFCLASS        ; (20.14) IFCLASS c: the ship's class is c
    jne .c7k
    cmp [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS], bl
    jne .no
    ret                         ; (CF=0: equal)
.c7k:
    cmp al, RRTO_FITTED         ; (20.14) FITTED u: a utility slot flies u -
    jne .ok                     ; the record's, its 0 the class's stock
    xor si, si                  ; (st_tuid; 0FFh none) and (20.16.2) is not
.fl:                            ; JAMMED. Another (reserved): passes
    call st_tuid
    cmp al, bl
    jne .fn
    call st_tjmd
    jz .ok
.fn:
    inc si
    cmp si, 2
    jb .fl
    jmp short .no

; st_tdx - ES:SI at an op -> DX = the word at its operand's second byte (a
; resource's amount), $0 / $1 resolved (REGULUS-SPEC 23.16.1: a good's or
; jump fuel's amount may be the record's value; a word that is no amount -
; another op's bytes - is resolved too, and nothing reads it). Keeps all but
; DX
st_tdx:
    push bx
    mov bx, [es:si + 2]
    xchg ax, dx                 ; (the caller's AX kept in DX)
    call st_tval
    xchg ax, dx
    pop bx
    ret

; st_tsub - (REGULUS-SPEC 23.8, 23.16.3) AL = TAKEFUEL or GIVEFUEL, BL = n,
; ES = STATE: SUBSPACE fuel - n (floor 0) or + n (to the tank's capacity) -
; NAV's live tank and the ship record's alike, the segment's recording LOST
; (st_tjfuel's way, 22.10: its tail). CF=0
st_tsub:
    mov ah, [es:RRST_NAV + FNV_SFUEL]
    cmp al, RRTO_GIVEFUEL
    je .g
    sub ah, bl
    jnc .p
    xor ah, ah
    jmp short .p
.g:
    add ah, bl
    jc .c
    cmp ah, [es:RRST_NAV + FNV_SCAP]
    jbe .p
.c:
    mov ah, [es:RRST_NAV + FNV_SCAP]
.p:
    mov [es:RRST_NAV + FNV_SFUEL], ah
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_SFUEL], ah
    jmp st_tjfuel.tank

; st_tval - BX = an amount operand -> AX (V0, V1 for their codes)
st_tval:
    mov ax, bx
    cmp ax, RRTK_VV0
    jne .1
    mov ax, [st_tv0]
.1:
    cmp ax, RRTK_VV1
    jne .x
    mov ax, [st_tv1]
.x:
    ret

; st_tflag - BL = a flag -> ZF=1 clear, AX its bit, ES = STATE
st_tflag:
    call st_ess
    mov cl, bl
    mov ax, 1
    shl ax, cl
    test [es:RRST_RUN + RRRN_TFLAGS], ax
    ret

; st_tcargo - CF=1 the hold holds TRADE GOODS (rrship.hold_goods: a
; cell's item ITF_GOODS, REGULUS-SPEC 19.18.16 - a weapon, a utility, a
; part, an instance, EFFECTS, a CRATE or a mission's crate - st_item
; reads it as CRATE's row, 24.12 - is not cargo, 20.5); st_tcgo, AH =
; 1: and every cell of them emptied as it looks (hold_surrender, the talk's
; `takecargo`). Clobbers AX BX DX SI, ES the state
st_tcargo:
    xor ah, ah
st_tcgo:
    call st_ess
    xor bx, bx
    xor dx, dx                  ; DX = the cells of goods
.l:
    call st_thcz                ; (28.11.9) never the hidden cell
    je .n
    push bx
    mov bl, [es:RRST_RUN + RRRN_HOLD + bx]
    call st_item
    pop bx
    test byte [si + 15], ITF_GOODS
    jz .n
    inc dx
    or ah, ah
    jz .n
    call st_hclr
.n:
    inc bx
    inc bx
    cmp bx, 64
    jb .l
    neg dx                      ; (CF=1: any)
    ret

; st_tact - ES:SI at an ACTION (MODELS) -> CF=1 it ENDS the talk, AL the
; outcome; CF=0 done. Clobbers all but DS
st_tact:
    mov al, [es:si]
    mov bx, [es:si + 1]
    call st_tdx                 ; (a resource's amount)
    call st_ess
    cmp al, RRTO_TAKECR         ; THE OPS BY TABLE (st_tacts: the size
    jae .zs15  ; pass, 2026-12 - where a compare each
.zj15: jmp .ok
.zs15:
    cmp al, RRTO_BACKROOM       ; was); AL kept, the op
    ja .zj15
    mov di, ax
    and di, 0FFh
    shl di, 1
    jmp [st_tacts + di - 2 * RRTO_TAKECR]
.rs:                            ; (20.13) TAKE, GIVE r v: CR as takecr,
                                ; givecr; a trade good through the hold
    cmp bl, RRTK_RJFUEL         ; (22.10) JUMP FUEL in lanes
    je st_tjfuel
    cmp bl, RRTK_RMCARGO        ; (24.11) THE MISSION'S CRATE: I_MSN<slot>;
    jne .rc                     ; no mission nothing; a give marks CARGO
    call st_tmc
    or bl, bl
    jz .zj15
    cmp al, RRTO_GIVE
    je .zs16
.zj16: jmp st_tgood
.zs16:
    push ax
    push bx
    mov al, [st_tmk]
    call ms_ent
    or byte [es:bx + ML_STATE], MLS_CARGO
    pop bx
    pop ax
    jmp st_tgood
.rc:
    cmp bl, RRTK_RCR
    jne .zj16
    mov bx, dx
    sub al, RRTO_TAKE - RRTO_TAKECR
    cmp al, RRTO_TAKECR
    jne .a2
.a1:
    call st_tval                ; credits - v, at 0 at least
    sub [es:RRST_RUN + RRRN_CREDITS], ax
    sbb word [es:RRST_RUN + RRRN_CREDITS + 2], 0
    jnc .ok0
    xor ax, ax
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov [es:RRST_RUN + RRRN_CREDITS + 2], ax
.ok0:
    clc
    ret
.a2:
    call st_tval                ; credits + v, at STN_CRMAX at most
    add ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    adc dx, 0
    cmp dx, STN_CRMAX >> 16
    jb .g1
    ja .gc
    cmp ax, STN_CRMAX & 0FFFFh
    jbe .g1
.gc:
    mov ax, STN_CRMAX & 0FFFFh
    mov dx, STN_CRMAX >> 16
.g1:
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov [es:RRST_RUN + RRRN_CREDITS + 2], dx
    jmp short .ok0
.a3:
    mov ah, 1                   ; THE CARGO HANDED OVER: every cell of
    call st_tcgo                ; TRADE GOODS emptied (rrship.hold_surrender:
                                ; the owner's "only cargo" - a weapon, a
                                ; utility, a part stays)
    call st_pstat               ; (the load: FLT's EVT_PSTAT)
    jmp .ok
.a4:
    call st_tflag
    or [es:RRST_RUN + RRRN_TFLAGS], ax
    clc
    ret
.a5:
    call st_tflag
    not ax
    and [es:RRST_RUN + RRRN_TFLAGS], ax
    clc
    ret
.a7:
    call st_tgreet
    mov al, RRTE_DOCK
    stc
    ret
.a8:                            ; (20.13.2) UPGRADE: a grade of BL as OUTFIT
                                ; buys it, free (st_fup1); at its max
    call st_tcanup              ; nothing, said (st_tleft 2)
    jnc .up
    or byte [st_tleft], 2
    jmp .ok
.up:
    call st_fup1
    call st_ess                 ; DOCKED: RRSL_REFIT (the LEAVE applies
    call st_dockq               ; the record, as after OUTFIT);
    je .up1                     ; in flight not (FLT's block is the truth
    call st_erfx                ; there). Both: THE DERIVED SHIP, its new
                                ; maxima at once (EVT_PSTAT)
.up1:
    call st_pstat
    jmp .ok
.rep:                           ; (24.10) REP F D; (20.15) F SPK the speaker's
    cmp bl, RRTK_FSPK
    jne .rp
    call st_tspkf               ; THE SPEAKER'S FACTION (a loss is the
.rp:                            ; LEDGER's to say, 20.17: no foot word)
    mov al, bl
    mov ah, bh
    call ms_rep
    jmp .ok
.a11:                           ; (24.10, M4R) UNBAR: the speaking station's
                                ; faction at REP_BAR + 1 (the FINE paid), the
    mov byte [st_pfrom], 2      ; way back the station's (st_mbar's: flight)
    mov bl, [st_sfac]
    xor bh, bh
    dec bx
    cmp bx, 6
    jae .ok
    mov byte [es:RRST_RUN + RRRN_STAND + bx], MS_REPBAR + 1
    jmp .ok
.a10:                           ; (23.18) UNLOCK P: the card's bit in the
                                ; block's PILOTS MET (META's at the run's
    mov cl, bl                  ; end, SHL's sh_pay), said
    mov al, 1
    shl al, cl
    or [es:RRST_RUN + RRRN_PMEET], al
    or byte [st_tleft], 8       ; (23.18.8: said HELD, st_ttake's .go)
    mov si, st_s_tmet
    jmp st_tsays
.fight:
    mov al, RRTE_FIGHT
    stc
    ret
.fill:                          ; (17.8.2) FILLSUB: the GAS CLOUD's answer,
    mov al, RRTE_FILL           ; EVT_TALK 3 (st_tfin)
    stc
    ret
.leave:
    mov al, RRTE_LEAVE
    stc
    ret
.ok:
    clc
    ret


st_tacts:                       ; st_tact's ops, RRTO_TAKECR .. RRTO_BACKROOM
    dw st_tact.a1, st_tact.a2, st_tact.a3, st_tact.a4   ; TAKECR GIVECR TAKECARGO SET
    dw st_tact.a5, st_tgreet, st_tact.a7, st_tact.fight ; CLEAR GREET DOCK FIGHT
    dw st_tact.leave, st_tact.rs, st_tact.rs, st_tsub   ; LEAVE TAKE GIVE TAKEFUEL
    dw st_tsub, st_tact.ok, st_tact.ok, st_tact.ok      ; GIVEFUEL SETPLACE NOTE REPAIR
    dw st_tact.rep, st_tmsn, st_tmstep, st_tact.ok      ; REP MISSION MSTEP SPAWN
    dw st_tact.ok, st_tact.a10, st_tact.a8, st_tsite    ; (34h) UNLOCK UPGRADE SITE
    dw st_tlearn, st_tact.fill, st_tbrd, st_tact.a11    ; LEARN FILLSUB BOARD UNBAR
    dw st_tact.ok, st_thurt, st_thurt, st_tlose         ; ROLL HURT DRAIN LOSE
    dw st_ttrack, st_tjam, st_tdebt, st_tpinch          ; TRACK JAM DEBT PINCH
    dw st_tunrack, st_tkact, st_tkact                   ; UNRACK SCAN BACKROOM
%if ($ - st_tacts) != 2 * (RRTO_BACKROOM - RRTO_TAKECR + 1)
 %error "st_tacts: an entry an op"
%endif
%if RRTO_GIVECR != RRTO_TAKECR + 1 || RRTO_SET != RRTO_TAKECR + 3 || RRTO_GREET != RRTO_TAKECR + 5 || RRTO_LEAVE != RRTO_TAKECR + 8 || RRTO_GIVEFUEL != RRTO_TAKECR + 12 || RRTO_REP != RRTO_TAKECR + 16 || RRTO_UNLOCK != RRTO_TAKECR + 21 || RRTO_LEARN != RRTO_TAKECR + 24 || RRTO_ROLL != RRTO_TAKECR + 28 || RRTO_TRACK != RRTO_TAKECR + 32 || RRTO_UNRACK != RRTO_TAKECR + 36 || RRTO_BACKROOM != RRTO_TAKECR + 38
 %error "st_tacts: the ops' codes moved"
%endif

; st_thurt - (REGULUS-SPEC 20.15) AL = HURT or DRAIN, BL = N (a percent, at
; most RRTK_HURTMAX), ES = STATE. IN FLIGHT the link's RRSL_HURT byte (the
; hull's, the shields'), saturating at RRTK_HURTMAX - FLT's next tick
; records EVT_HURT and applies it (fl_hlink, 12.12). DOCKED a DRAIN is
; nothing; a HURT takes N% of the derived maximum (st_pstat's RRST_DSTAT)
; off the record's hull, never its last point, RRSL_REFIT 1 (the LEAVE
; applies the record) and the cockpit (st_pstat again). A HURT said: HULL
; -N%. CF=0
st_thurt:
    cmp bl, RRTK_HURTMAX
    jbe .a
    mov bl, RRTK_HURTMAX
.a:
    xor bh, bh
    call st_dockq
    jne .dk
    call st_esc
    mov di, RRSL + RRSL_HURT
    cmp al, RRTO_HURT
    je .f
    inc di
.f:
    mov ah, bl
    add ah, [es:di]             ; (at most 200: no carry)
    cmp ah, RRTK_HURTMAX
    jbe .f1
    mov ah, RRTK_HURTMAX
.f1:
    mov [es:di], ah
    jmp short .say
.dk:
    cmp al, RRTO_HURT
    jne .x
    push bx
    call st_pstat               ; (RRST_DSTAT: the derived maximum)
    pop ax
    push ax
    call st_ess
    mul word [es:RRST_DSTAT + FSS_hull_max]
    mov cx, 100
    div cx                      ; AX = the damage
    mov di, RRST_RUN + RRRN_SHIP + RRSH_HULL
    mov dx, [es:di]
    or dx, dx                   ; THE FLOOR: at most the hull less 1
    jz .s
    dec dx
    cmp ax, dx
    jbe .s0
    xchg ax, dx
.s0:
    sub [es:di], ax
.s:
    call st_erps                ; (the cockpit's hull)
    pop bx
    mov al, RRTO_HURT
.say:
    cmp al, RRTO_HURT
    jne .x
    mov ax, bx
    mov si, st_s_thull
    call st_tsayn.w
    mov byte [di], '%'
    inc di
    jmp st_tlearn.z
.x:
    clc
    ret

; st_tlose - (REGULUS-SPEC 20.15) LOSE: BL = a resource, DX = the units
; (resolved), ES = STATE. As much as there is, up to DX: JUMP FUEL to
; RRTK_JFFLOOR lanes (st_tjfuel's take), SUB FUEL to RRTK_SFFLOOR units
; (st_tsub's), an item through st_tgood's take (bare first) - but never a
; MISSION GOOD (I_MSN0 and past - MCARGO, the armoury's instances, CR - nor
; ITF_MISSION, ITF_KEEP: CRATE, EFFECTS), whatever --check let by. What is
; lost the LEDGER says (20.17); nothing lost, NOTHING TO LOSE in the foot.
; CF=0, clobbers all but DS
st_tlose:
    mov cx, dx
    cmp bl, RRTK_RSFUEL
    jne .j
    mov al, [es:RRST_NAV + FNV_SFUEL]
    sub al, RRTK_SFFLOOR
    jbe .no
    call .min
    mov bl, al
    mov al, RRTO_TAKEFUEL
    jmp st_tsub                 ; (said by the LEDGER, 20.17)
.j:
    cmp bl, RRTK_RJFUEL
    jne .i
    mov al, [es:RRST_NAV + FNV_JFUEL]
    xor ah, ah
    mov dl, STN_LANEF
    div dl                      ; AL = the lanes
    sub al, RRTK_JFFLOOR
    jbe .no
    call .min
    xchg ax, dx
    mov al, RRTO_TAKE
    jmp st_tjfuel               ; (said by the LEDGER, 20.17)
.i:
    cmp bl, STN_IMSN0           ; MISSION GOODS NEVER (and the run's own)
    jae .no
    call st_item
    test byte [si + 15], ITF_MISSION | ITF_KEEP
    jnz .no
    push si
    push cx
    call st_thc                 ; (28.11.9) the hidden cell skipped: what
    inc al                      ; it holds cannot be lost
    mov [st_tskh], al
    call st_thave               ; (keeps BX)
    pop cx
    pop si
    jmp short .it
.no:
    mov si, st_s_tnone
    jmp short st_tsays
.min:                           ; AL = what can go -> AX = it, at most CX
    xor ah, ah
.it0:
    cmp ax, cx
    jbe .m
    mov ax, cx
.m:
    ret
.it:
    jcxz .no
    or ax, ax
    jz .no
    call .it0
    mov dx, ax
    mov al, RRTO_TAKE
    call st_tgood
    mov byte [st_tskh], 0
    clc                         ; (said by the LEDGER, 20.17)
    ret

; st_tsays - the foot's word SI (NUL-ended), said: st_tleft 4. CF=0
st_tsays:
    mov di, st_s_tlrn
st_tsayz:                       ; (size pass) the word copied and the foot
    call st_tsword.cp           ; ended: five more tails jump here
    jmp st_tlearn.z

; st_tsnm - SI = a NAME (NUL-ended, 10 cells at most - an item's row
; NUL-padded) into st_s_tlrn, DI past it, not ended. Clobbers AL CX SI
st_tsnm:
    mov di, st_s_tlrn
    mov cx, 10
.c:
    lodsb
    or al, al
    jz .d
    mov [di], al
    inc di
    loop .c
.d:
    ret

; st_tsayn - the foot's word NAME -n (20.15): SI = the NAME (st_tsnm's),
; AX = n; st_tleft 4. CF=0. st_tsayn.w: the word, DI past it, not ended
st_tsayn:
    call .w
    jmp st_tlearn.z
.w:
    push ax
    call st_tsnm
    mov word [di], ' -'
    inc di
    inc di
    pop ax
    push di
    call st_d16                 ; (SI the digits)
    pop di
    jmp st_tsword.cp

; st_tsnw - (20.16) the foot's word NAME SUFFIX: SI = the NAME (as st_tsnm
; takes it), BX = the SUFFIX (NUL-ended); st_tleft 4. CF=0
st_tsnw:
    call st_tsnm
    mov si, bx
    jmp st_tsayz

; st_tsayc - (20.16.3) the word NAME n CR: SI = the NAME, AX = n
st_tsayc:
    push ax
    call st_tsnm
    mov byte [di], ' '
    inc di
    pop ax
    call st_d16cp               ; (SI the digits)
    mov bx, st_s_tcr
    mov si, bx
    jmp st_tsayz

; ------------------------------------------------ THE LASTING COSTS (20.16)
; st_ttrack - (20.16.1) TRACK, ES = STATE: RRTX_TRACK in the RUN block's
; TALKX (NAV's nv_tanks reads it at a reinit, nv_larrive clears it); in
; flight NAV's odds byte's bit 7 now, the segment's recording LOST (the
; block written out of the tick, st_tjfuel's way). Said. CF=0
st_ttrack:
    or byte [es:RRST_RUN + RRRN_TALKX], RRTX_TRACK
    call st_dockq
    jne .s
    or byte [es:RRST_NAV + FNV_ODDS], 80h
    call st_tjfuel.lost
.s:
    mov si, st_s_ttrk
    jmp short st_tsays

; st_tjam - (20.16.2) JAM: BL = a utility (0 ANY), ES = STATE. The first
; slot not jammed whose utility (st_tuid) is JAMMABLE - 1 .. RRTK_JAMLO - 1
; or RRTK_JAMHI .. RD_NU - 1, not RRTK_JAMREP - and BL (or any): its
; RRTX_JAM0 bit (rd_uid: the derivation's none), the derived ship anew
; (st_pstat: FLT's EVT_PSTAT); docked RRSL_REFIT 1, in flight FLT's putil
; nibble for the slot 0 and the segment LOST. Said NAME OFFLINE; none,
; NOTHING TO LOSE. CF=0
st_tjam:
    xor si, si
.l:
    call st_tjmd                ; (AH the slot's bit)
    jnz .n
    call st_tuid
    or al, al
    jz .n
    cmp al, RRTK_JAMLO
    jb .j
    cmp al, RRTK_JAMHI
    jb .n
    cmp al, RRTK_JAMREP
    je .n
    cmp al, RD_NU
    jae .n
.j:
    or bl, bl
    jz .y
    cmp al, bl
    je .y
.n:
    inc si
    cmp si, 2
    jb .l
    jmp st_tlose.no
.y:
    or [es:RRST_RUN + RRRN_TALKX], ah
    push ax
    push si
    call st_pstat
    pop si
    call st_ess
    call st_dockq
    jne .dk
    mov al, 0F0h                ; IN FLIGHT: the slot's kind off now
    or si, si
    jz .p
    mov al, 0Fh
.p:
    and [es:FS_putil], al
    call st_tjfuel.lost
    jmp short .s
.dk:
    call st_erfx
.s:
    pop ax
    add al, RRTK_UITEM
    call st_itema
    mov bx, st_s_toff
    jmp st_tsnw

; st_tdebt - (20.16.3) DEBT: BX = the amount operand, ES = STATE. Owed to
; the SPEAKER's faction (st_tspkf; none, nothing): the debt word + v
; (saturating), the creditor the latest's. Said DEBT v CR. CF=0
st_tdebt:
    call st_tval
    push ax
    call st_tspkf
    pop ax
    dec bl
    cmp bl, 6
    jae st_tunrack.ok
    inc bx
    add [es:RRST_RUN + RRRN_TALKX + RRTX_DEBT], ax
    jnc .k
    mov word [es:RRST_RUN + RRRN_TALKX + RRTX_DEBT], 0FFFFh
.k:
    mov cl, RRTX_CREDSH
    shl bl, cl
    and byte [es:RRST_RUN + RRRN_TALKX], ~RRTX_CRED & 0FFh
    or [es:RRST_RUN + RRRN_TALKX], bl
    mov si, st_s_tdebt
    jmp st_tsayc

; st_tunrack - (20.16.5) UNRACK: BL = n, ES = STATE. The FIRST mount with
; a reserve (the ship record's RRSH_RSV: never the simulation's, so no
; event) loses n rounds, half of it at most - the rack never. Said ROUNDS
; -k; nothing, NOTHING TO LOSE. CF=0
st_tunrack:
    mov di, RRST_RUN + RRRN_SHIP + RRSH_RSV
    mov ax, [es:di]
    or ax, ax
    jnz .r
    inc di
    inc di
    mov ax, [es:di]
.r:
    shr ax, 1
    xor bh, bh
    cmp ax, bx
    jbe .m
    xchg ax, bx
.m:
    or ax, ax
    jz .no
    sub [es:di], ax
    mov si, st_s_trnd
    jmp st_tsayn
.no:
    jmp st_tlose.no
.ok:
    clc
    ret

; st_tpinch - (20.16.4) PINCH, ES = STATE: the hold's most valuable THING
; (st_item's row: a part, weapon or utility, an instance its bare value
; and half its upgrades') - never a mission good, CRATE or EFFECTS - the
; first cell of the most; one unit, an instance's armoury entry freed with
; it (st_afrm), and the load (st_pstat). Said NAME STOLEN; none, NOTHING
; TO LOSE. CF=0
st_tpinch:
    xor cx, cx                  ; CX the best cell + 1 (0 none), DX its value
    xor dx, dx
    xor di, di
.l:
    xchg bx, di                 ; (28.11.9) never the hidden cell
    call st_thcz
    xchg bx, di
    je .n
    mov bl, [es:RRST_RUN + RRRN_HOLD + di]
    or bl, bl
    jz .n
    cmp byte [es:RRST_RUN + RRRN_HOLD + di + 1], 0
    je .n
    cmp bl, STN_IMSN0
    jb .t
    cmp bl, STN_NIARM
    jb .n
.t:
    call st_item                ; (keeps all but SI)
    test byte [si + 15], RRTK_THINGS
    jz .n
    test byte [si + 15], ITF_MISSION | ITF_KEEP
    jnz .n
    mov ax, [si + 18]
    jcxz .b
    cmp ax, dx
    jbe .n
.b:
    xchg ax, dx
    mov cx, di
    inc cx
.n:
    inc di
    inc di
    cmp di, 64
    jb .l
    jcxz st_tunrack.no
    dec cx
    push cx
    mov di, cx
    mov bl, [es:RRST_RUN + RRRN_HOLD + di]
    call st_item
    call st_tsnm                ; THE NAME first (the entry goes)
    pop bx                      ; (the cell)
    push di
    dec byte [es:RRST_RUN + RRRN_HOLD + bx + 1]
    jnz .s
    mov al, 0
    xchg al, [es:RRST_RUN + RRRN_HOLD + bx]
    sub al, STN_NIARM
    jb .s
    call st_afrm
.s:
    call st_pstat
    pop di
    mov si, st_s_tstl
    jmp st_tsayz

; st_tdock - (20.16.2, 20.16.3) A FRESH DOCK (st_dock, the run's DOCK byte
; 0 before it), ES = STATE, [st_sfac] the station's faction: the JAMMED
; slots back (RRSL_REFIT 1, the derived ship anew: st_pstat); a DEBT whose
; creditor is that faction COLLECTED once - min(credits, debt) - and if
; short the rest forgiven at standing -1 (ms_rep); the NOTE the foot shows
; ([st_dnote] 1, in st_s_tlrn DEBT PAID n CR or UNPAID: STANDING -1);
; (24.6, 2026-12-13) [st_mfr] MLS_FIRED: st_mdock's desk talk owed afresh.
; ES = STATE on the way out; clobbers AX BX CX DX SI DI (st_oprep's
; callers keep nothing across it)
st_tdock:
    mov word [st_dnote], MLS_FIRED << 8 ; (st_mfr the byte after it)
    test byte [es:RRST_RUN + RRRN_TALKX], RRTX_JAM
    jz .d
    and byte [es:RRST_RUN + RRRN_TALKX], ~RRTX_JAM & 0FFh
    push es
    call st_erps
    pop es
.d:
    mov al, [es:RRST_RUN + RRRN_TALKX]
    and al, RRTX_CRED
    jz .x
    mov cl, RRTX_CREDSH
    shr al, cl
    cmp al, [st_sfac]
    jne .x
    and byte [es:RRST_RUN + RRRN_TALKX], ~RRTX_CRED & 0FFh
    xor dx, dx
    xchg dx, [es:RRST_RUN + RRRN_TALKX + RRTX_DEBT]
    mov bx, [es:RRST_RUN + RRRN_CREDITS]
    cmp word [es:RRST_RUN + RRRN_CREDITS + 2], 0
    jne .all
    cmp bx, dx
    jae .all
    mov word [es:RRST_RUN + RRRN_CREDITS], 0    ; SHORT: all of it, the
    mov ah, -1                  ; rest forgiven at -1 (AL the faction)
    call ms_rep
    mov si, st_s_tunp
    mov di, st_s_tlrn
    call st_tsword.cp
    mov byte [di], 0
    jmp short .n
.all:
    sub [es:RRST_RUN + RRRN_CREDITS], dx
    sbb word [es:RRST_RUN + RRRN_CREDITS + 2], 0
    xchg ax, dx
    mov si, st_s_tpaid
    call st_tsayc
.n:
    mov byte [st_dnote], 1
.x:
    jmp st_ess

; st_tspkf - (20.15) THE SPEAKER'S FACTION -> BL: a station's (its mission
; talk's too); a pilot's (rrtk_pfac by id, past the table the first's);
; else none (0: ms_rep does nothing). Keeps all but AL BL
st_tspkf:
    mov al, [st_tspk]
    mov bl, [st_sfac]
    and al, 7Fh
    cmp al, RRTS_STN
    je .x
    cmp al, RRTS_BACK           ; (28.11.12, 28.12.6) a back room's, a
    je .x                       ; settlement's: the record's
    cmp al, RRTS_SETL
    je .x
    test al, RRTS_PILOT
    mov bl, 0
    jz .x
    mov bl, [st_tsid]
    cmp bl, RRTK_NPID
    jb .f
    xor bl, bl
.f:
    push bx
    xor bh, bh
    mov al, [rrtk_pfac + bx]
    pop bx
    mov bl, al
.x:
    ret

; st_tuid - (20.14, 20.16.2) SI = a utility slot, ES = STATE -> AL its
; utility: the record's, its 0 the class's stock (rd_cutil, as derive reads
; it; 0FFh none). Keeps all but AL
st_tuid:
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_UTIL + si]
    or al, al
    jnz .x
    push bx
    mov bl, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    xor bh, bh
    shl bx, 1
    mov al, [rd_cutil + bx + si]
    pop bx
.x:
    ret

; st_tjmd - (20.16.2) SI = a utility slot, ES = STATE -> AH its RRTX_JAM0
; bit, ZF=0 it is JAMMED. Keeps all but AH
st_tjmd:
    push cx
    mov cx, si
    mov ah, RRTX_JAM0
    shl ah, cl
    test [es:RRST_RUN + RRRN_TALKX], ah
    pop cx
    ret

; st_tlearn - (21.15.3) LEARN: BL = the kinds, BH = WHERE, ES = STATE. The
; node they name (in_pick) granted them (in_grant: NAV resolves it, 21.15.5);
; the word for the foot in st_s_tlrn - CHART: NAME (STATS in the kinds),
; PRICES: NAME, SITES: NAME, or NOTHING NEW - and st_tleft 4. CF=0
st_tlearn:
    mov al, bh
    mov ah, bl
    push bx
    call in_pick
    pop bx
    mov si, st_s_tnew
    jc .say
    mov ah, bl
    push bx
    call in_grant
    pop bx
    test bl, RRIN_STATS | RRIN_PRICES
    jnz .sp
    test bl, RRIN_SITES
    jnz st_tsword               ; (22.14) SITE(S) alone: NAME: WORD
    mov si, st_s_tsbak          ; (28.11.3) BACK alone: BACK ROOMS: NAME
    jmp short .say
.sp:
    mov si, st_s_tsaid          ; the word: the first kind's
.k:
    test bl, 1
    jnz .say
    shr bl, 1
.s:
    lodsb                       ; (the next word)
    or al, al
    jnz .s
    cmp si, st_s_tsits
    jb .k
    mov si, st_s_tnew
.say:
    mov di, st_s_tlrn
    call st_tsword.cp           ; (SI past its NUL)
.p:
    cmp si, st_s_tsaid + 1      ; (NOTHING NEW: the word alone)
    jb .z
    cmp si, st_s_tsits          ; (past PRICES' NUL: st_s_tsits itself)
    ja .z
    mov si, in_place
.n:
    lodsb
    or al, al
    jz .z
    cmp di, st_s_tlrn + 20
    jae .z
    mov [di], al
    inc di
    jmp short .n
.z:
    mov byte [di], 0
    or byte [st_tleft], 4
    clc
    ret

; st_tsite - (22.14) SITE: BL = a SITE KIND byte (kind | 80h known), BH =
; WHERE, ES = STATE. The node with ROOM (in_spick) gets the site (in_snew);
; KNOWN, it is said: NAME: WORD (st_tsword). CF=0
st_tsite:
    mov al, bh
    mov ah, bl
    call in_spick
    jc .x
    call in_snew
    cmp byte [in_sn], 0
    jne st_tsword
.x:
    clc
    ret

; st_tsword - (22.14) the foot's word for sites learned or made at {PLACE}
; (rrsite.said): NAME: WORD for one (in_skd's, si_iwords), NAME: n SITES for
; several; st_tleft 4. CF=0
st_tsword:
    mov di, st_s_tlrn
    mov si, in_place
    call .cp
    mov word [di], ': '
    inc di
    inc di
    mov al, [in_sn]
    cmp al, 1
    jne .m
    mov si, si_iwords           ; the kind's word
    mov bl, [in_skd]
    dec bl
    call st_strn
    jmp st_tsayz
.m:
    cmp al, 10                  ; n SITES (n <= 11)
    jb .m1
    mov byte [di], '1'
    inc di
    sub al, 10
.m1:
    add al, '0'
    mov [di], al
    inc di
    mov si, st_s_tsits
    jmp st_tsayz
.cp:
    lodsb
    or al, al
    jz .r
    mov [di], al
    inc di
    jmp short .cp
.r:
    ret

; st_tskz - BX = a cell x 2 -> ZF=1 it is the cell [st_tskh] - 1 a take
; skips (28.11.9: a `lose`, the hidden cell). Keeps all
st_tskz:
    push ax
    mov ax, bx
    shr ax, 1
    inc ax
    cmp al, [st_tskh]
    pop ax
    ret

; st_tgood - (20.13) AL = TAKE or GIVE, BL = an item, DX = units, ES =
; STATE. TAKE (rrship.hold_take): a cell at a time, counted by its bare
; item (st_tbase: an instance as its armoury entry's, 20.13.1) - the
; LOWEST RANK first (rrship.take_rank, the owner's "take the bare first":
; bare 0, an instance 1 and its upgrades' worth, st_upval), among equals
; the LAST cell; a cell taken to 0 empty, an INSTANCE's entry freed with it
; (st_afrm). GIVE: a unit at a time - DX's RRTK_VFIT an INSTALL, a free
; slot first (st_tinst) - as a purchase lands (st_hput1, rrship.hold_give:
; the class's cells, a breached one not; a rack weapon an instance with its
; first rack); the first that lands nowhere LEFT BEHIND with the rest,
; [st_tleft] 1 (said, 20.13.1). Then the load (st_pstat, FLT's EVT_PSTAT).
; CF=0, clobbers all but DS
st_tgood:
    mov cl, bl
    cmp al, RRTO_GIVE
    je .give
    push bp
.t:
    or dx, dx
    jz .tx
    mov di, 0FFFFh              ; (the best rank: none)
    xor bx, bx
.c:
    cmp byte [es:RRST_RUN + RRRN_HOLD + bx + 1], 0
    je .cn
    call st_tskz                ; (28.11.9: a lose's skipped cell)
    je .cn
    mov al, [es:RRST_RUN + RRRN_HOLD + bx]
    call st_tbase
    cmp al, cl
    jne .cn
    xor ax, ax                  ; ITS RANK: bare 0
    cmp byte [es:RRST_RUN + RRRN_HOLD + bx], STN_NIARM
    jb .r
    push bx                     ; ...an instance 1 and its upgrades' worth
    push cx                     ; (st_tbase's st_item: [st_iups] as read)
    push dx
    mov dx, [st_iups]
    call st_upval
    inc ax
    pop dx
    pop cx
    pop bx
.r:
    cmp ax, di
    ja .cn
    mov di, ax
    mov bp, bx
.cn:
    inc bx
    inc bx
    cmp bx, 64
    jb .c
    inc di
    jz .tx                      ; (none left)
    mov bx, bp
    mov al, [es:RRST_RUN + RRRN_HOLD + bx + 1]
    xor ah, ah
    cmp ax, dx
    ja .tp
    sub dx, ax                  ; (the whole cell)
    mov al, [es:RRST_RUN + RRRN_HOLD + bx]
    call st_hclr
    sub al, STN_NIARM           ; AN INSTANCE: its armoury entry freed
    jb .t                       ; (rrship.ARM_EMPTY)
    call st_afrm
    jmp short .t
.tp:
    sub [es:RRST_RUN + RRRN_HOLD + bx + 1], dl
.tx:
    pop bp
    jmp short .ld
.give:
    mov [st_fitem], cl
    call st_tmask
.g:
    test dx, 7FFFh
    jz .ld
    push dx
    or dx, dx                   ; (RRTK_VFIT: an INSTALL, 20.13.1)
    jns .gh
    call st_tinst               ; CF=1 no free slot: the hold
    jnc .g1
.gh:
    call st_hput1               ; CF=1 no room: the rest LEFT BEHIND
    jc .lf
.g1:
    pop dx
    dec dx
    jmp short .g
.lf:
    pop dx
    or byte [st_tleft], 1
.ld:
    call st_pstat               ; (the load: FLT's EVT_PSTAT)
    clc
    ret

; st_tmask - (20.13.1) the class's cells into st_mask, st_hfind's, and
; the class into [st_ci], st_mfit's and st_flegal's (as st_run sets them
; for the station screen; a talk in flight never opened that) - the
; HOLD'S cells, a fitted PANNIER's too (st_pnmask, 19.4.1). ES = STATE,
; clobbers AX SI
st_tmask:
    call st_ess
    mov al, [es:SHIP + RRS3_CLASS]
    cmp al, STN_NCLASS
    jb .c
    xor al, al
.c:
    mov [st_ci], al
    push bx
    push cx
    push dx
    call st_pnmaskf             ; (19.4.1: a fitted PANNIER's cells too)
    pop dx
    pop cx
    pop bx
    ret

; st_tbase - (20.13.1) AL = a cell's item -> AL its BARE item: an
; instance (240 + n) its armoury entry's (st_item's [st_ibase]; 0 for an
; entry naming nothing). Keeps all but AL and SI
st_tbase:
    cmp al, STN_NIARM
    jb .x
    push bx
    call st_itema
    mov al, [st_ibase]
    pop bx
.x:
    ret

; st_thave - (20.13) BL = a resource -> DX:AX how much the run holds: CR
; the credits, an item its UNFITTED units in every cell (rrtalk.have,
; rrship.hold_units: an instance as its bare item). ES = STATE, keeps BX
st_thave:
    call st_bank
    cmp bl, RRTK_RCR
    je .x
    xor dx, dx
    cmp bl, RRTK_RJFUEL         ; (24.11) JUMP FUEL in LANES
    jne .i
    mov al, [es:RRST_NAV + FNV_JFUEL]
    xor ah, ah
    mov cl, STN_LANEF
    div cl
    xor ah, ah
    ret
.i:
    push bx
    call st_tmc                 ; (24.11) MCARGO: the mission's crate
    push di
    mov cl, bl
    xor di, di
    xor bx, bx
.l:
    call st_tskz                ; (28.11.9: a lose's skipped cell)
    je .n
    mov al, [es:RRST_RUN + RRRN_HOLD + bx]
    call st_tbase
    cmp al, cl
    jne .n
    mov al, [es:RRST_RUN + RRRN_HOLD + bx + 1]
    xor ah, ah
    add di, ax
.n:
    inc bx
    inc bx
    cmp bx, 64
    jb .l
    xchg ax, di
    xor dx, dx
    pop di
    pop bx
.x:
    ret

; st_troom - (20.13.1) BL = an item, DX = its amount word -> AX how many
; units the SHIP takes NOW: the hold's (rrship.hold_room) - over the usable
; cells (st_hfind's), an empty cell's stack and a cell of it its room to
; its stack; a weapon with a rack at most the free armoury entries - and,
; DX's RRTK_VFIT an INSTALL, the free slots (st_tslots; rrship.give_room).
; BH an item SWEPT first (24.7: the mission's crate, 0 none) - its cells
; counted empty. Clobbers all but DS
st_troom:
    push dx
    mov [st_fitem], bl
    push bx
    call st_tmask
    call st_itemf
    mov dl, [si + 14]           ; (its stack)
    mov dh, bl
    pop si                      ; (SI's high byte the swept)
    xor di, di
    xor cx, cx
.l:
    call st_hfind.use           ; CF=1 not usable; AL, AH the cell's
    jc .n
    mov bx, si
    cmp al, bh
    jne .k
    xor al, al                  ; (swept: an empty cell)
.k:
    mov bl, dl
    or al, al
    jz .a
    cmp al, dh
    jne .n
    sub bl, ah
.a:
    xor bh, bh
    add di, bx
.n:
    inc cx
    cmp cx, 32
    jb .l
    call st_mrack               ; ZF=1 no rack
    xchg ax, di
    jz .x
    call st_ess
    xor dx, dx                  ; THE FREE ENTRIES
    mov si, RRST_RUN + RRRN_ARMOURY
    mov cx, STN_NARMN
.f:
    cmp byte [es:si], 0
    jne .f1
    inc dx
.f1:
    add si, RRARM_SIZE
    loop .f
    cmp dx, ax
    jae .x
    xchg ax, dx
.x:
    pop dx
    or dx, dx
    jns .r
    push ax
    call st_tslots
    pop dx
    add ax, dx
.r:
    ret

; st_tslots - (20.13.1) [st_fitem] a bare item -> AX how many FREE slots an
; INSTALL of it may take now (rrship.install_slots; one at most for a GAUGE
; weapon, give_room): a weapon the GUN then the ALT, a utility the class's
; utility slots - EMPTY (st_thing: never a displacement) and allowed
; (st_flegal, OUTFIT's rules); none in flight (RRRN_DOCK 0: FLT's block is
; the truth there) nor for what is neither. [st_fcode] the first, [st_fwid]
; its part. [st_ci] the class (st_tmask). Clobbers BX CX DX SI DI ES
st_tslots:
    xor cx, cx                  ; CL the count, CH the first
    call st_ess
    call st_dockq
    je .x
    call st_itemf
    mov al, [si + 17]
    mov [st_fwid], al
    mov dx, SL_GUN | (SL_ALT + 1) << 8  ; DL the first slot, DH past the last
    test byte [si + 15], STN_NITFW
    jnz .l
    test byte [si + 15], STN_NITFU
    jz .x
    call st_cusl                ; (15.10.3: SPARE HARDPOINT's slot)
    mov dh, al
    add dh, SL_UT1
    mov dl, SL_UT1
.l:
    cmp dl, dh
    jae .e
    push cx
    push dx
    mov al, dl
    call st_thing               ; CF=1 nothing fitted: free
    pop dx
    pop cx
    jnc .n
    mov [st_fcode], dl
    push cx
    push dx
    call st_flegal              ; CF=1 OUTFIT's rules refuse it
    pop dx
    pop cx
    jc .n
    or cl, cl
    jnz .c1
    mov ch, dl
.c1:
    inc cx
.n:
    inc dx
    jmp short .l
.e:
    mov [st_fcode], ch
    cmp cl, 1                   ; A GAUGE WEAPON: one (a fitted one bars
    jbe .x                      ; the other mount)
    cmp ch, SL_ALT
    ja .x
    mov al, [st_fwid]
    mov bl, RRW_ROWSZ
    mul bl
    xchg ax, si
    test byte [si + rrw_row + RRWR_FLAGS], RRWF_GAUGE
    jz .x
    mov cl, 1
.x:
    mov al, cl
    xor ah, ah
    ret

; st_tinst - (20.13.1) a unit of [st_fitem] INSTALLED as OUTFIT fits it
; (rrship.thing_install): onto st_tslots' first free slot (st_fit1) with no
; upgrades and, a weapon with a rack, its FIRST RACK (st_mrack, as a
; purchase gets it); RRSL_REFIT (docked: the LEAVE applies the record) ->
; CF=1 no free slot, nothing changed. Clobbers all but DS
st_tinst:
    call st_tslots
    or ax, ax
    stc
    jz .x
    call st_mrack               ; ZF=1 no rack
    jnz .r
    xor ax, ax
.r:
    mov [st_frnd], ax
    xor ax, ax
    mov [st_fups], ax
    call st_ess
    call st_fit1                ; (AX: the slot was empty, no old thing)
    call st_erfx
    call st_ess
    clc
.x:
    ret

; st_tcanup - (20.13.2) BL = a SHIP UPGRADE (slot << 4 | stat: rrtalk's
; UPGRADES, the SHIELD's and the PLANT's) -> CF=1 AT ITS MAX (rrship.up_can,
; the stat's CAP: st_uwords, 12.7.5.3); [st_fcode] the slot, [st_frw + 1]
; the stat, as st_fup1 takes them. Clobbers AX BX CX DX ES
st_tcanup:
    mov al, bl
    and bl, 0Fh
    mov [st_frw + 1], bl
    mov cl, 4
    shr al, cl
    mov [st_fcode], al
    call st_slups               ; DL, DH its bytes as read
    call st_gradef
    push ax
    push si
    push di
    mov al, [st_fcode]
    mov ah, [st_frw + 1]
    call st_uwords              ; CL the stat's cap
    pop di
    pop si
    pop ax
    cmp al, cl
    cmc
    ret

; st_tneed - (20.13) ES:SI at a HAS (MODELS) -> DS:SI its grey's words,
; " (NEED n RES)" NUL-ended in st_fwb (the market's line: no form is open
; in a talk), BX at its ')'. Keeps ES
st_tneed:
    push es
    mov bx, [es:si + 2]
    mov cl, [es:si + 1]
    push cx
    call st_tval                ; AX the amount
    call st_d16                 ; DS:SI its digits
    push ds
    pop es
    mov di, st_fwb
    cld
    mov ax, ' ('
    stosw
    mov ax, 'NE'
    stosw
    mov ax, 'ED'
    stosw
    mov al, ' '
    stosb
    call .cp
    mov al, ' '
    stosb
    pop bx                      ; THE RESOURCE'S NAME: CR, or the item's
    mov si, st_s_cr
    cmp bl, RRTK_RCR
    je .nm
    xor bh, bh
    call st_item
.nm:
    mov cx, 10                  ; (an item's name: 10, NUL-padded)
    call .cp1
    mov bx, di
    mov ax, ')'
    stosw
    mov si, st_fwb
    pop es
    ret
.cp:
    mov cx, 0FFFFh
.cp1:
    lodsb
    or al, al
    jz .cx
    stosb
    loop .cp1
.cx:
    ret

; st_tjfuel - (REGULUS-SPEC 22.10, RR_ABI 114) AL = TAKE or GIVE, DX = the
; amount word: `give JFUEL n` - n UNITS (STN_LANEF 1 since 27) into the jump
; tank, to its capacity: NAV's live tank and the ship record's alike, docked
; the cockpit's tanks (st_htank, 27.13) and, out of the tick, the segment's
; recording LOST (17.14). A take (24.11): n units out of it, at 0 at least -
; `has JFUEL n` asks first. DX is the amount RESOLVED ($0, $1: st_tdx,
; 23.16.1). CF=0
st_tjfuel:
    push ax
    xchg ax, dx                 ; (DX resolved by st_tdx, 23.16.1)
    mov cl, STN_LANEF
    mul cl                      ; (AH:AL: n < 26 in any shipped talk)
    pop cx
    cmp cl, RRTO_GIVE
    je .g
    or ah, ah                   ; (24.11) A TAKE: n lanes out, at 0 at least
    jnz .z
    mov ah, al
    mov al, [es:RRST_NAV + FNV_JFUEL]
    sub al, ah
    jnc .p
.z:
    xor al, al
    jmp short .p
.g:
    or ah, ah
    jnz .cap
    add al, [es:RRST_NAV + FNV_JFUEL]
    jc .cap
    cmp al, [es:RRST_NAV + FNV_JCAP]
    jbe .p
.cap:
    mov al, [es:RRST_NAV + FNV_JCAP]
.p:
    mov [es:RRST_NAV + FNV_JFUEL], al
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_JFUEL], al
.tank:                          ; (st_tsub's tail too)
    call st_htank               ; (27.13) docked, the cockpit's tanks now
.lost:
    or byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    clc
    ret

; ---------------------------------------------------------------- THE MISSIONS
; st_tmc - BL = a resource: MCARGO (24.11) -> the talk's mission's crate
; I_MSN<slot>, 0 with no mission (it matches no item). Keeps all else
st_tmc:
    cmp bl, RRTK_RMCARGO
    jne .x
    mov bl, [st_tmk]
    cmp bl, ML_N
    jb .c
    mov bl, 256 - MS_IMSN0
.c:
    add bl, MS_IMSN0
.x:
    ret

; st_tmoff - AL = `canmsn`/`mission`'s N, ES = STATE -> THE OFFER (ms_offer,
; [ms_pi] the header): N >= 1 the Nth header of the set the talk's
; encounter came out of (NE_REC's), given HERE on 24.4.3's talk draw; N 0
; the board's pending offer (M4: none yet) -> CF=1 none, or no place.
; Clobbers all but DS ES
st_tmoff:
    or al, al
    jz st_tmpend
    push ax
    call ms_ram
    pop cx                      ; (CL: N, counted down)
    jc .x
    push cx
    mov al, [es:MS_NEREC]       ; THE SET: NE_REC's pool row's
    mov ah, 0
    call ms_loads
    pop cx
    jc .x
    xchg ax, bx                 ; BX the set
    push es
    mov es, [ms_rs]
    mov dl, [es:MSE_NPOOL]
    mov si, [es:MSE_PTAB]
    xor ax, ax                  ; AL the row
.l:
    cmp al, dl
    cmc
    jc .p                       ; (past the pool: none)
    cmp [es:si + 2], bx
    jne .n
    push es                     ; (23.20: the record out of its segment)
    push ax
    mov ax, [es:si]
    call ms_seg
    xchg ax, di
    pop ax
    mov ah, [es:di]
    pop es
    and ah, 7
    cmp ah, MS_TRIGM
    jne .n
    dec cl
    jz .p                       ; (CF=0)
.n:
    inc ax
    add si, 6
    jmp short .l
.p:
    pop es
    jc .x
    xor ah, ah
    push ax
    mov ah, [es:RRST_RUN + RRRN_NODE]
    mov [ms_org], ah
    mov ax, [es:RRST_RUN + RRRN_JUMPS]  ; w: HERE << 8 XOR jumps << 3 XOR 7
    mov cl, 3
    shl ax, cl
    xor al, 7
    xor ah, [es:RRST_RUN + RRRN_NODE]
    call in_hash
    xchg ax, dx
    pop ax
    jmp ms_offer
.x:
    ret

; st_tcanm - (24.11) CANMSN N, BL = N: a slot of the six free (LOG FULL),
; the offer placeable (NO PLACE FOR IT), its header not in the log (ALREADY
; TAKEN) -> CF=1 greyed, [st_tmwhy] the reason
st_tcanm:
    call st_ess
    mov byte [st_tmwhy], RRTK_WLOG
    push bx
    call ms_free
    pop ax
    jc .x
    mov byte [st_tmwhy], RRTK_WNOPL
    call st_tmoff
    jc .x
    mov byte [st_tmwhy], RRTK_WTAKEN
    mov al, [ms_pi]
    jmp ms_inlog
.x:
    ret

; st_tmsn - (24.11) MISSION N, BL = N, ES = STATE: the offer TAKEN into
; the lowest free slot - the talk's mission, {PLACE} step 1's place, $0 the
; pay, $1 the scaled V1. (No slot or offer: nothing - canmsn greys it.) CF=0
st_tmsn:
    mov al, 0FFh                ; (the giver's station: the board's, 24.9 -
    or bl, bl                   ; an encounter's none)
    jnz .g
    mov al, [st_tsid]
.g:
    mov [ms_gpoi], al
    mov al, bl
    call st_tmoff
    jc .x
    call ms_free
    jc .x
    mov byte [st_tmst], 1       ; (a mission begun: not a step's end)
    mov [st_tmk], al
    call ms_accept
    cmp byte [ms_gpoi], 0FFh    ; (24.9.1, the owner's correction of
    je .nb                      ; 2026-12-12) a BOARD offer taken: its draw
    call st_nodeal              ; row TAKEN in the station's run
    mov ah, [ms_gpoi]           ; record (sr_make), off that board for the
    call sr_make                ; rest of the run - RRRN_BMASK's nibble
    call st_bmref
    mov bl, [st_bk]
    xor bh, bh
    add cl, [st_bor + bx]
    mov al, 1
    shl al, cl
    or [es:di], al
.nb:
    mov ax, [ms_opay]
    mov [st_tv0], ax
    mov ax, [ms_ov1]
    mov [st_tv1], ax
.nm:
    mov al, [st_tmk]
    call st_tmpl
.x:
    clc
    ret

; st_tmstep - (24.11) MSTEP S, BL = S, ES = STATE: the talk's mission's step
; S placed ({PLACE} its place: st_tmpl), 0 DONE, 0FFh FAILED (ms_end);
; (24.11.1, 2026-12-13) 0FEh OPEN: the step's FIRED cleared - an mstep taken
; (no talk-end FAILED, st_tmend), and NAV's ne_mfind fires its place again
; when the ship comes back (rrmsn.Run.act). CF=0
st_tmstep:
    mov al, [st_tmk]
    cmp al, ML_N
    jae st_tmsn.x
    mov byte [st_tmst], 1
    mov ah, MSX_DONE
    or bl, bl
    jz .d
    mov ah, MSX_FAIL
%if RRTK_MOPEN <> 0FEh
%error "mstep open is 0FEh: FAIL, 0FFh, the one value above it (ja)"
%endif
    cmp bl, RRTK_MOPEN          ; (0FEh OPEN, 0FFh FAIL: above it)
    je .o
    ja .e
    mov cl, bl
    call ms_adv
    jmp short st_tmsn.nm
.d:                             ; (24.4.1.4) DONE DEEPER than it was given -
    push ax                     ; ML_TNODE more lanes from REGULUS than
    call ms_ent                 ; ML_GNODE: MS_BACKJF units of jump fuel, as
    mov cl, [es:bx + ML_GNODE]  ; `give JFUEL` gives (rrmsn.back_refund)
    mov ch, [es:bx + ML_TNODE]
    mov al, [es:RRST_RUN + RRRN_GAL + 2]
    call in_hops                ; (the depths; keeps all but AX)
    mov bx, in_dist
    xchg ax, cx
    xlat                        ; AL the giver's depth,
    xchg al, ah
    xlat                        ; then the step node's
    cmp al, ah
    jbe .nb
    mov ax, MS_BACKJF * STN_LANEF
    call st_tjfuel.g
.nb:
    pop ax
.e:
    call ms_end
    jmp short st_tmsn.x
.o:
    call ms_ent                 ; (keeps AL: ES:BX the entry)
    and byte [es:bx + ML_STATE], ~MLS_FIRED & 0FFh
    jmp short st_tmsn.x

; st_tmpl - (24.9, 24.11) AL = a slot, ES = STATE: {PLACE} its step's
; (st_tpl) - the POI when RESOLVED to one of HERE's; a MISSION SITE's
; (2026-12-12: "the camera is not at ALRIS") its ANCHOR, the body the site
; is placed near (ms_sanc on its record's seed; rrmsn.Run.place_of).
; Clobbers AX BX CX
st_tmpl:
    call ms_ent
    mov ah, [es:bx + ML_TNODE]
    mov cl, [es:bx + ML_STATE]
    and cl, MLS_RES | MLS_SITE
    mov al, [es:bx + ML_TPOI]
    cmp cl, MLS_RES
    je st_tpl
    cmp cl, MLS_RES | MLS_SITE
    mov al, 0FFh
    jne st_tpl
    push dx
    push si
    push ax
    mov al, [es:bx + ML_TPOI]
    and al, 7
    mov cl, SI_RTB
    mul cl
    xchg ax, si
    mov dx, [es:MS_RT + 4 + si]
    call ms_sanc
    pop cx
    mov ah, ch
    pop si
    pop dx
;   (falls into st_tpl)

; st_tpl - (24.9, 24.11; the owner, 2026-12-11: "it's near <poi>") AH = a
; step's node, AL = its POI (0FFh none), ES = STATE -> in_place {PLACE}:
; on HERE's node (RRRN_NODE) a POI of HERE's system names ITS name (17.2:
; the names after the POIs, zones and tables, 8 bytes each), else the
; node's (in_name; rrmsn.Run.place_of). Clobbers AX BX CX
st_tpl:
    xor bh, bh
    cmp ah, [es:RRST_RUN + RRRN_NODE]
    jne .n
    cmp al, [es:RRST_SYS + 3]
    jae .n
    mov bl, [es:RRST_SYS + 3]   ; 16 + 8 x (2 x (POIs + tables) + zones
    add bl, [es:RRST_SYS + 5]   ; + the POI)
    shl bx, 1
    add bl, [es:RRST_SYS + 4]
    add bl, al
    mov cl, 3
    shl bx, cl
    xor cx, cx
.c:
    mov al, [es:RRST_SYS + 16 + bx]
    xchg bx, cx
    mov [in_place + bx], al
    xchg bx, cx
    inc bx
    inc cx
    cmp cl, 8
    jb .c
    mov byte [in_place + 8], 0
    ret
.n:
    mov bl, ah
    jmp in_name

; st_tmpend - (24.9) `canmsn 0` / `mission 0`: THE PENDING OFFER (st_bk,
; `board N`'s) into the offer's cells as ms_offer leaves them ([ms_pi],
; ms_hdr, ms_stp, ms_soff, ms_opay..ms_oord), HERE the giver -> CF=1 none.
; ES = STATE. Clobbers all but DS ES
st_tmpend:
    mov al, [st_bk]
    cmp al, 3
    cmc
    jc .x
    call ms_ram
    jc .x
    mov ah, 8
    mul ah
    add ax, st_bo
    xchg ax, si
    lodsb
    mov [ms_pi], al
    push ds
    pop es
    mov di, ms_opay
    mov cx, 7
    cld
    rep movsb
    call st_ess
    call st_nodeal
    mov [ms_org], al
    mov al, [ms_pi]
    call ms_loadh
    mov [ms_soff], ax
    mov al, [ms_pi]
    mov ah, 1                   ; (23.20: step 1)
    jmp ms_loads
.x:
    ret

; st_tbrd - (24.9) BOARD N, BL = N, ES = STATE: offer N THE PENDING OFFER -
; {0} its pay, {1} its V1, {PLACE} step 1's place - and the talk on to its
; header's OFFER talk: the missions' chunk (ms_chunk), the station speaking
; it (RRTS_ENC). No offer N: nothing (ifboard greys it). CF=0
st_tbrd:
    push bx
    call st_bget
    pop bx
    dec bx
    cmp bl, [st_bn]
    jae .x
    mov [st_bk], bl
    mov al, 8
    mul bl
    add ax, st_bo
    xchg ax, si
    mov ax, [si + 1]
    mov [st_tv0], ax
    mov ax, [si + 3]
    mov [st_tv1], ax
    call ms_ram
    jc .x
    mov al, [si]                ; {PLACE} (the owner, 2026-12-11): step 1 as
    mov ah, 1                   ; the accept will place it - a DOCK the
    call ms_loads               ; giver's station (`giver dock`) or none, a
                                ; SITE its ANCHOR, any other on HERE's
    mov ah, [si + 5]            ; node RESOLVED NOW (ms_res: these bits are
    mov al, 0FFh                ; the accept's) - its POI's name
    cmp byte [ms_stp + MS_KIND], MS_DOCK    ; (rrmsn.Run.offer_place)
    jne .b1
    cmp byte [ms_stp + MS_WHERE], MW_GIVER << 5 | 1
    jne .b2
    mov al, [st_tsid]
    jmp short .b2
.b1:
    test byte [ms_stp + MS_FLAGS], MF_SITE
    jz .b3                      ; (2026-12-12, the owner: "find the spot
    cmp byte [es:RRST_SYS + 3], MS_POIMAX   ; (HERE's record full: no site,
    jae .b3                     ; an ordinal - ms_put)
    call ms_free                ; ahead of time") a SITE: the seed ms_snew
    or al, 1 << 3               ; WILL write - the node, step 1, the slot
    xor ah, MS_SSALT >> 8       ; the accept takes (ms_free's AL, 6 when
    call in_hash                ; full: canmsn greys it), MS_MODEL low -
    mov al, [ms_stp + MS_MODEL] ; and its anchor, a function of HERE's
    xchg ax, dx                 ; bodies and that seed alone (ms_sanc)
    call ms_sanc
    jmp short .b2
.b3:
    mov cl, [si + 7]            ; (the ordinal)
    xor bx, bx                  ; (no entry yet: every other's target avoided)
    call ms_res
    jnc .b2
    mov al, 0FFh
.b2:
    mov ah, [si + 5]
    call st_tpl
    mov al, [si]
    call ms_loadh
    mov cl, [ms_hdr + 10]
    mov dl, [ms_hdr + 11]
    cmp dl, RRTK_END            ; (no OFFER talk: none to go on to)
    je .x
    mov [st_tgoto], dl
    call ms_chunk
    or byte [st_tspk], RRTS_ENC
.x:
    clc
.zret: ret

; st_bget - (24.9, rrmsn.Run.board) THE BOARD, drawn once a talk (st_bok):
; the ELIGIBLE headers (st_bel: the station's bit, its faction, the node's
; tier, a weight, DRY where no jump fuel is sold, TRUSTED at standing
; REP_TRUST) in pool order; then three rows - row 0 from the IN-SYSTEM ones,
; rows 1-2 from the CROSS-SYSTEM ones, each falling back to the other group,
; none twice (st_bpk): x = in_hash((HERE << 8 | POI) XOR row) - THE STATION's
; board, rolled once a run (24.9.1) - the pick ((x >> 8) x total) >> 8 down
; the group, the offer drawn on in_hash(x) (ms_offer: none placed, no row).
; A row drawn is SHOWN unless the station's run record has it TAKEN
; (RRRN_BMASK, st_bmk) or its header is in the log. st_bn offers in st_bo,
; their draw rows in st_bor, their labels in st_brow. Clobbers all but DS
st_bget:
    cmp byte [st_bok], 0
    jne st_tbrd.zret
    mov byte [st_bok], 1
    xor ax, ax
    mov [st_bn], al
    mov [st_bpn], al
    mov [st_bmk], al
    call st_ess
    call st_nodeal              ; (24.9.1) THE TAKEN ROWS: the
    mov ah, [st_tsid]           ; station's run record's nibble (none: none
    call sr_find                ; taken)
    jc .nm
    call st_bmref
    mov al, [es:di]
    shr al, cl
    mov [st_bmk], al
.nm:
    call st_bquota              ; (24.9.4) THE SYSTEM'S CAP: [st_bq] the rows
    mov byte [st_bgu], 0FFh     ; (23.18.7) THE GUARANTEED MEETING's board
    mov byte [st_bgk], 0FFh     ; arm: C0h | HERE's node, RRRN_PGSEL's
    mov al, [es:RRST_RUN + RRRN_PGUAR]  ; station this one, its card's
    xor al, RRPG_USED | RRPG_BOARD  ; pilot not met -> st_bgk the card
    cmp al, [es:RRST_RUN + RRRN_NODE]
    jne .gy
    mov al, [es:RRST_RUN + RRRN_PGSEL]
    mov ah, al
    mov cl, 3
    shr al, cl
    cmp al, [st_tsid]
    jne .gy
    and ah, 7
    jz .gy
    mov cl, ah
    mov al, 1
    shl al, cl
    test al, [es:RRST_RUN + RRRN_PMEET]
    jnz .gy
    mov [st_bgk], ah
.gy:
    call ms_ram
    jc st_tbrd.zret
    call st_nodeal
    mov [ms_org], al
    call ms_tier
    mov ch, cl                  ; CH the node's tier
    xor bx, bx                  ; BX the pool index, DI the list
    mov di, st_bel
.e:
    push es
    mov es, [ms_rs]
    cmp bx, [es:MSE_NPOOL]
    pop es
    jb .zs17
.zj17: jmp .d
.zs17:
    mov al, bl
    push di
    call ms_loadh
    call st_bgt                 ; (23.18.7) every header: the meeting's
    pop di
    cmp di, st_bel + 2 * ST_BELN
    jae .en                     ; (the list full: no more taken)
    mov al, [ms_hdr]
    and al, 7
    cmp al, MS_TRIGM
    jne .en
    test byte [ms_hdr + 2], MS_GSTATION
    jz .en
    cmp byte [ms_hdr + 6], 0
    je .en
    mov al, [ms_hdr + 4]        ; MD_FACS: 0, or the station's faction's bit
    or al, al
    jz .f
    mov cl, [st_sfac]
    dec cl
    cmp cl, 8
    jae .en
    shr al, cl
    test al, 1
    jz .en
.f:
    mov al, [ms_hdr + 5]        ; MD_TIERS: tlo | thi << 4
    mov ah, al
    and al, 15
    cmp ch, al
    jb .en
    mov cl, 4
    shr ah, cl
    cmp ch, ah
    ja .en
    mov al, [ms_hdr + 8]        ; MD_SCOPE
    test al, MSC_DRY
    jz .t
    call st_jfq
    jz .en
.t:
    test al, MSC_TRUSTED
    jz .l
    mov al, [st_sfac]
    or al, al
    jz .en
    call ms_stand
    cmp al, MS_REPTRUST
    jl .en
.l:
    mov al, [ms_hdr + 8]        ; (23.19.9) db 80h CROSS | the weight (MD_WEIGHT
    ror al, 1                   ; 1..127, rrmsn.WEIGHT_MAX), db the pool index
    and al, 80h                 ; - a whole byte, the pool's own 0..254
    or al, [ms_hdr + 6]
    mov ah, bl
    mov [di], ax
    inc di
    inc di
.en:
    call st_snd                 ; (a header: the sound keeps time, 14.2)
    inc bx
    jmp .e
.d:
    sub di, st_bel
    mov [st_beln], di
    mov byte [st_br], 0
    cmp byte [st_bq], 0         ; (24.9.4) no row for this station: none
    je .r
.row:
    mov ah, 80h                 ; THE GROUP: row 0 the IN-SYSTEM, else the
    cmp byte [st_br], 0         ; CROSS-SYSTEM; none left: the other
    jne .g
    xor ah, ah
.g:
    call .tot
    jnz .pk
    xor ah, 80h
    call .tot
    jnz .zs18
.zj18: ret
.zs18:
.pk:
    push ax
    mov al, [st_tsid]           ; x = in_hash(w_board)
    mov ah, [ms_org]
    xor al, [st_br]
    call in_hash
    pop cx                      ; (CH the group)
    push ax
    call st_bgr                 ; (23.18.7) the last row the meeting's
    jnc .wpf
    mov al, ah                  ; y = ((x >> 8) x total) >> 8
    xor ah, ah
    mul word [st_bwt]
    mov al, ah
    mov ah, dl
    xchg ax, dx                 ; DX = y
    xor si, si
.w:
    cmp si, [st_beln]           ; (y < the total: never past the list)
    jae .wz
    mov ax, [st_bel + si]
    call .in
    jnz .wn
    and ax, 7Fh                 ; (the weight)
    cmp dx, ax
    jb .wp
    sub dx, ax
.wn:
    inc si
    inc si
    jmp short .w
.wp:
    mov al, [st_bel + si + 1]   ; (the pool index)
.wpf:
    pop dx
    push ax
    xchg ax, dx
    call in_hash
    xchg ax, dx                 ; DX the offer's draw: in_hash(x)
    pop ax
    push ax
    call ms_offer
    pop ax
    jc .nx
    mov bl, [st_bpn]            ; (drawn: none twice)
    xor bh, bh
    mov [st_bpk + bx], al
    inc byte [st_bpn]
    mov cl, [st_br]             ; (24.9.1) TAKEN from this board, or held:
    mov ah, [st_bmk]            ; not shown
    shr ah, cl
    test ah, 1
    jnz .nx
    call st_ess
    call ms_inlog
    jc .nx
    mov bl, [st_bn]             ; THE ROW: the offer
    mov [st_bor + bx], cl
    mov cl, 3
    shl bx, cl
    mov [st_bo + bx], al
    lea di, [st_bo + bx + 1]
    push ds
    pop es
    mov si, ms_opay
    mov cx, 7
    cld
    rep movsb
    mov al, [st_bn]             ; ...its label: the NAME, a space, the PAY
    mov ah, ST_BROW
    mul ah
    add ax, st_brow
    xchg ax, di
    mov al, [st_bo + bx]
    push bx
    call ms_name
    pop bx
    jc .nl
    mov byte [di], ' '
    inc di
    push di
    mov ax, [st_bo + bx + 1]
    call st_d16
    pop di
    call st_scpy
.nl:
    inc byte [st_bn]
    jmp short .nx
.wz:
    pop ax
.nx:
    call st_snd                 ; (a row drawn: the sound keeps time, 14.2)
    call st_ess
    inc byte [st_br]
    mov al, [st_br]             ; (24.9.4) the station's quota of rows
    cmp al, [st_bq]
    jb .row
.r:
    ret
.tot:                           ; AH a group -> [st_bw] its members'
    push si                     ; weight (none chosen), ZF none. Keeps AX
    push cx
    push dx
    mov ch, ah
    xor si, si
    xor dx, dx
.tl:
    cmp si, [st_beln]
    jae .tx
    push ax
    mov ax, [st_bel + si]
    call .in
    jnz .tn
    and ax, 7Fh
    add dx, ax
.tn:
    pop ax
    inc si
    inc si
    jmp short .tl
.tx:
    mov [st_bwt], dx
    or dx, dx                   ; (ZF: none; the POPs keep it)
    pop dx
    pop cx
    pop si
    ret
.in:                            ; AX a list's row, CH the group -> ZF its
    push ax                     ; member, not chosen. Keeps all
    and al, 80h
    cmp al, ch
    pop ax
    jne .ix
    push bx
    mov bl, [st_bpn]
    xor bh, bh
.ic:
    or bx, bx
    jz .iy
    dec bx
    cmp ah, [st_bpk + bx]
    jne .ic
    or sp, sp                   ; (ZF clear: chosen)
.iy:
    pop bx
.ix:
    ret

; st_bquota - (24.9.4, rrmsn.board_quota) THE SYSTEM'S CAP: [st_bq] the
; rows station [st_tsid] of HERE's record draws - n the record's stations,
; k its place among them, s = (hi(in_hash(HERE << 8 | MS_CAPSALT)) x n)
; >> 8; MS_BCAP / n, + 1 when (k - s) mod n < MS_BCAP mod n, at most
; MS_BROWS (a POI that is no station of the record: MS_BROWS). Leaves ES =
; STATE. Clobbers AX BX CX DX SI
st_bquota:
    call st_ess
    mov byte [st_bq], MS_BROWS
    mov cl, [es:RRST_SYS + 3]
    xor ch, ch
    mov si, RRST_SYS + 16
    mov bx, 0FF00h              ; BL n, BH k (0FFh: not a station here)
    xor dl, dl                  ; DL the POI
    jcxz .x
.c:
    cmp byte [es:si + 5], STN_NKSTATION
    jne .n
    cmp dl, [st_tsid]
    jne .s
    mov bh, bl
.s:
    inc bx                      ; (BL: never past 16)
.n:
    add si, 16
    inc dx
    loop .c
    cmp bh, 0FFh
    je .x
    call st_nodeal
    mov ah, al
    mov al, MS_CAPSALT
    push bx
    call in_hash
    pop bx
    mov al, ah
    mul bl                      ; AH = s
    mov dl, ah
    mov ax, MS_BCAP
    div bl                      ; AL MS_BCAP / n, AH the remainder
    mov dh, bh
    sub dh, dl                  ; (k - s) mod n: both under n
    jnc .p
    add dh, bl
.p:
    cmp dh, ah
    jae .q
    inc ax
.q:
    cmp al, MS_BROWS
    jbe .w
    mov al, MS_BROWS
.w:
    mov [st_bq], al
.x:
    ret

; st_bgt - (REGULUS-SPEC 23.18.7 AMENDED, rrmsn.Run.pg_header) THE
; GUARANTEED MEETING's board arm, a header of the board's walk: BL its pool
; index, AX its set's word (ms_load's), [ms_hdr] the record. While st_bgk is
; a card (the arm at this station: st_bget) and st_bgu none: a MISSION
; header of that card's MEETING set (not an END MISSION's) -> st_bgu.
; Keeps all but AX
STB_SFPILOT equ 08h                 ; (rrenc.SF_PILOT: an END MISSION's card)
STB_MSHIFT  equ 5                   ; (rrenc.MEET_SHIFT: the card, bits 5-7)
st_bgt:
    cmp byte [st_bgu], 0FFh
    jne .x
    push cx
    push si
    push es
    mov cl, [ms_hdr]
    and cl, 7
    cmp cl, MS_TRIGM
    jne .p
    call ms_seg                 ; (ES:AX the set)
    xchg ax, si
    mov al, [es:si + 7]
    test al, STB_SFPILOT
    jnz .p
    mov cl, STB_MSHIFT
    shr al, cl
    cmp al, [st_bgk]
    jne .p
    mov [st_bgu], bl
.p:
    pop es
    pop si
    pop cx
.x:
    ret

; st_bgr - (23.18.7) st_bget's row [st_br]: the station's LAST (st_bq - 1)
; and a meeting header in st_bgu not drawn yet (st_bpk) -> CF=0 AL = it (the
; row's pick, the walk skipped); CF=1 the walk's. Keeps all but AX
st_bgr:
    mov al, [st_br]
    inc ax
    cmp al, [st_bq]
    jne .no
    mov al, [st_bgu]
    cmp al, 0FFh
    je .no
    push bx
    mov bl, [st_bpn]
    xor bh, bh
.c:
    dec bx
    js .y
    cmp al, [st_bpk + bx]
    jne .c
    pop bx
.no:
    stc
    ret
.y:
    pop bx
    clc
    ret

; st_bmref - (24.9.1) ES:DI -> a station run record -> ES:DI its byte of
; RRRN_BMASK, CL its TAKEN ROWS' shift (0, 4). Keeps all else
st_bmref:
    sub di, RRST_RUN + RRRN_STNS
    mov cl, 0
    test di, 2
    jz .e
    mov cl, 4
.e:
    shr di, 1
    shr di, 1
    add di, RRST_RUN + RRRN_BMASK
    ret

; st_tmend - (24.6) THE TALK ENDS: a STEP's talk (st_tmk, no mstep taken)
; whose step is ARRIVE or SHORT with neither KILL nor GONE is FAILED -
; decision 7's backstop. Clobbers all but DS
st_tmend:
    call ms_eback               ; (24.9: NAV's chunk descriptor back)
    cmp byte [st_tmst], 0
    jne .x
    mov al, [st_tmk]
    cmp al, ML_N
    jae .x
    call st_ess
    push ax
    call ms_ram
    pop ax
    jc .x
    call ms_ent
    cmp byte [es:bx + ML_SET], 0
    je .x
    push ax
    call st_tmld
    pop ax
    cmp byte [ms_stp + MS_KIND], MS_DOCK
    je .x
    test byte [ms_stp + MS_FLAGS], MF_KILL | MF_GONE
    jnz .x
    mov ah, MSX_FAIL
    call ms_end
.x:
    mov byte [st_tmk], 0FFh
    ret

; st_tgreet - the speaking station GREETED: its entry in the run's station
; table (RRFS_GREET), made if need be. CF=0
st_tgreet:
    cmp byte [st_tspk], RRTS_STN
    jne .x
    call st_erun
    jz .x
    call st_nodeal
    mov ah, [st_tsid]
    call sr_make
    or byte [es:di], RRFS_GREET
.x:
    clc
    ret

st_s_ftk:   db 'ARROWS ENTER ESC', 0
st_s_tleft: db 'SHIP FULL: SOME LEFT', 0 ; (20.13.1: a give that did not fit)
st_s_tmax:  db 'UPGRADE AT ITS MAX', 0 ; (20.13.2: an upgrade with no grade left)
st_s_atmax equ st_s_tmax + 7 ; (size pass 3: its tail)
st_s_tnew:  db 'NOTHING NEW', 0        ; (21.15.3: a learn that named no node)
st_s_tsaid: db 'CHART: ', 0, 'PRICES: ', 0 ; (21.15.3, by kind; SITE(S): st_tsword)
st_s_tsbak: db 'BACK ROOMS: ', 0   ; (28.11.3: before st_s_tsits, so the
                                ; place follows it)
st_s_tsits: db ' SITES', 0          ; (22.14: NAME: n SITES)
st_s_hull equ st_s_thull ; (size pass 3: its tail)
st_s_tjmp:  db 'JUMP FUEL', 0
st_s_tsub:  db 'SUB FUEL', 0
st_s_trep:  db 'STANDING', 0
st_s_tnone: db 'NOTHING TO LOSE', 0
st_s_tmet:  db 'NEW PILOT MET', 0     ; (23.18, rrtalk.MEET_SAID)
st_s_ttrk:  db 'TRACKER ON THE HULL', 0 ; (20.16) the lasting costs' words
st_s_thull equ st_s_ttrk + 15 ; (size pass 3: its tail)
st_s_toff:  db ' OFFLINE', 0
st_s_tstl:  db ' STOLEN', 0
st_s_tdebt: db 'DEBT', 0
st_s_tpaid: db 'DEBT PAID', 0
st_s_tcr:   db ' CR', 0
st_s_cr2 equ st_s_tcr + 1 ; (size pass 3: its tail)
st_s_cr equ st_s_tcr + 1 ; (size pass 3: its tail)
st_s_tunp:  db 'UNPAID: STANDING -1', 0
RRTK_PFTABLE                        ; (20.15) rrtk_pfac: `rep SPK`'s pilot
st_s_tlrn:  times 21 db 0               ; ...the word made: 20 cells at most
st_s_thlp:  db ' HELPED', 0     ; (20.14: a utility that raised a roll's pick)
ST_THLPN    equ $ - st_s_thlp
st_rw:      times 4 db 0        ; (20.14) THE ROLL: each outcome's weight,
st_rhl:     times 4 db 0        ;   the utility that raised it (0 none),
st_rT:      dw 0                ;   their sum, the one being weighed,
st_rwk:     dw 0
st_rnd:     db 0                ;   the key's node, the count byte, n
st_rfl:     db 0
st_rn:      db 0
st_tmk:     db 0FFh             ; (24.11) THE TALK'S MISSION: a slot, 0FFh none,
st_tmst:    db 0                ;   an mstep (or a mission) taken,
st_tgoto:   db RRTK_END         ;   a board's OFFER node,
st_tmwhy:   db 0                ;   canmsn's grey
ST_BELN     equ 64              ; (24.9) eligible headers at most: the pack's ENC_BOARDB (23.19.9)
ST_BROW     equ RRTK_BCELLS + 2 ; a label's bytes
st_bok:     db 0                ; (24.9) THE BOARD drawn this talk,
st_bk:      db 0FFh             ;   the pending offer (0FFh none),
st_bn:      db 0                ;   its offers,
st_br:      db 0                ;   (st_bget: the row, the eligible,
st_bq:      db 0                ;   (24.9.4) the station's quota of rows
st_beln:    dw 0                ;   their count, a group's weight)
st_bwt:     dw 0
st_bel:     times 2 * ST_BELN db 0  ;   db 80h CROSS | its weight, db the pool index
st_bo:      times 3 * 8 db 0    ;   db the pool index, ms_opay..ms_oord a row
st_bor:     times 3 db 0        ;   (24.9.1) each offer's DRAW row (0..2),
st_bpk:     times 3 db 0        ;   the headers drawn (shown or not),
st_bpn:     db 0                ;   their count,
st_bmk:     db 0                ;   the station's taken rows
st_bgk:     db 0FFh             ;   (23.18.7) the guaranteed meeting's card here (0FFh none)
st_bgu:     db 0FFh             ;   ...and its header (0FFh none)
st_brow:    times 3 * ST_BROW db 0  ; ...and its label, NUL-ended
st_s_bnone: db '-', 0
st_s_dhere: db 'IN THIS SYSTEM', 0  ; (24.9.2: {Dn})
st_s_djmp:  db ' JUMPS', 0
st_s_jumps equ st_s_djmp + 1 ; (size pass 3: its tail)

%include "rrtlog.inc"            ; THE LEDGER (REGULUS-SPEC 20.17)
