; =============================================================================
; os8088 - apps/regulus/rrshlnr.inc - REGULUS RUN, SHL's NEW RUN PAGES
;
; (REGULUS-SPEC 15.10) Enter on the title's NEW RUN: SHIPS, PILOT, UPGRADES,
; PERKS - the first WALK, skipping UPGRADES when nothing on it is affordable
; and PERKS when no perk is owned and none affordable - then the HUB, where
; START RUN is. Each page is both "buy it for CROWNS" and "pick it for this
; run". tools/rrnewrun.py is the model: press() the keys, page() the cells -
; every routine below is one of its functions, in its words.
;
; A page is a 40 x 24 GRID of cells (sh_grid: a row's 40 characters, then
; their 40 attributes) composed whole for every key (nr_compose), then shown
; through ONE row-table page (sh_pg_nr: 24 grid rows, the hub's heading, the
; foot bar) - so a key draws only the cells that changed (15.8), and a page
; that OPENS is the whole screen black and its cells that are not blank
; (SHPF_FULL: rrshlpg.inc). The ship in view is R3D's, in a SUB-WINDOW of
; the view (17.9: nr_scene); the grid's cells over it are SHA_SKIP.
;
; Included by rrshl.asm.
; =============================================================================

NP_SHIPS    equ 0                   ; the pages (rrnewrun P_*): the walk's
NP_PILOT    equ 1                   ; order is their numbers
NP_UPG      equ 2
NP_PERKS    equ 3
NP_HUB      equ 4
NR_ROWB     equ NR_COLS * 2         ; a grid row's bytes
NR_LVIS     equ 8                   ; the store's list: entries shown (15.10.9)
NR_LMARKC   equ 10                  ; ...and the column of its scroll marks

%macro NRAT 2                       ; DI -> the grid's cell (row, col)
    mov ax, (%1) << 8 | (%2)
    call nr_at
%endmacro

; =============================================================================
; THE MODE: sh_title's while sh_cfg = 2
; =============================================================================
sh_newrun:
    cmp byte [sh_ent], 0
    jne .on
    cmp byte [sh_dfp], 0            ; (15.4.1) kern_mega: an F9 kept for the
    je .op                          ; exit waits in sh_sbuf, under this
    mov ah, RRSV_FLUSH              ; block - THE RETURN DOOR writes it, and
    call sh_svc
    jnc .op                         ; the TITLE it resumes opens these pages
    ret                             ; (sh_cfg 2 survives INIT)
.op:
    mov byte [sh_ent], 1
    call sh_note0
    push ds
    pop es
    mov di, sh_nst                  ; the pages' state, from zero
    mov cx, SH_NSTN
    xor ax, ax
    cld
    rep stosb
    mov [sh_ngen], al               ; (no GENERATING..., no message, R3D's
    mov [sh_nsub], al               ; window the title's whole view, the
    mov [sh_vredo], al              ; title's plate no longer waited for)
    mov [sh_nmsg], ax
    call sh_mload                   ; the slot's META: CROWNS, what it owns,
    or byte [sh_meta + RRMS_BGUNL], 1   ; (VANCE is always met)
    mov al, [sh_meta + RRMS_LCLASS] ; the last run's class and pilot
    cmp al, RRSHP_CLASSES
    jae .c0
    call sh_nlocked
    jnc .c1
.c0:
    xor al, al
.c1:
    mov [sh_ncls], al
    mov al, [sh_meta + RRMS_LBG]
    cmp al, RRSHP_PILOTN
    jae .p0
    call nr_met
    jc .p1
.p0:
    xor al, al
.p1:
    mov [sh_npil], al
    mov es, [rr_ctx + RRC_SDS]      ; DEBUG mode (19.12, H-S11)
    mov al, [es:RR_OPT_OFF + RRO_DEBUG]
    mov [sh_ndbg], al
    or al, al
    jnz .sd                         ; (debug: the seed as it was, typed)
    mov ah, RRSV_RAND               ; the seed ROLLED (18.17, 2026-12-13): the
    call sh_svc
    or al, 1                        ; spine's word, stirred by the boot's ticks
    add [sh_rseed], ax              ; and the PIT at this moment, ODD and added
.sd:                                ; to the last seed - never the last galaxy
    mov byte [sh_nseq], 1           ; the first walk
    mov al, NP_SHIPS
    call nr_open
    call nr_show
    jmp short .sc
.on:
    mov ax, [sh_key]
    or ax, ax
    jz .sc
    cmp byte [sh_ngen], 0
    jne .sc                         ; (GENERATING...: the run is on its way)
    call nr_key
    jc .x                           ; (the title, or the run)
    call nr_show
.sc:
    jmp nr_scene
.x:
    ret

; nr_show - the grid composed for the state, then on the card: the whole page
; when one opened (sh_nopen), else the cells that changed
nr_show:
    call nr_compose
    xor ax, ax
    xchg al, [sh_nopen]
    or al, al
    jz .d
    mov si, sh_pg_nr
    jmp sh_popen
.d:
    jmp sh_pdraw

; nr_scene - the ship in view (17.9): on the hub and SHIPS R3D's packet of the
; class (the hub's the run's, SHIPS' the cursor's) in its SUB-WINDOW, turning;
; on the other pages no packet - R3D draws nothing (the last one drawn). A
; page that opens with the sub-window R3D already has asks for a fresh start
; (RRSLH_VIEW: the window black, no history) so the ship drawn before is
; never erased over the new page's cells; a new window does that itself
nr_scene:
    mov bx, 1                       ; BX = the window: 1 the hub's, 2 SHIPS'
    mov al, [sh_npg]
    cmp al, NP_HUB
    je .w
    inc bx
    cmp al, NP_SHIPS
    je .w
    ret
.w:
    push bx
    mov bl, [sh_ncls]
    xor bh, bh
    mov al, [sh_cmdl + bx]
    call sh_scene                   ; ES = SCENE
    pop bx
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    mov byte [es:RRSC_NDUST], 0
    mov ax, NR_DHUB
    cmp bl, 1
    je .d
    mov ax, NR_DSHIPS
.d:
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
    mov [es:RRSC_OBJ + RRSO_RANGE], ax
    xor ax, ax
    mov [es:RRSNX + RRSNX_NMARK], ax    ; (no markers, no streaks)
    mov si, bx                      ; the window: nr_sub's by card and page
    dec si
    shl si, 1
    shl si, 1
    cmp byte [sh_bpc], 1
    jne .g                          ; (CGA: the first two)
    add si, 8
    cmp word [G(RRG_SH)], 300
    jb .g
    add si, 8                       ; (Hercules: the last two)
.g:
    mov ax, [nr_sub + si]
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov ax, [nr_sub + si + 2]
    mov [es:RRSNX + RRSNX_SUBW], ax
    xor ax, ax                      ; a page opened: R3D starts afresh
    xchg al, [sh_nfresh]
    or al, al
    jz .x
    cmp bl, [sh_nsub]
    je .f
    mov [sh_nsub], bl               ; (a new window does: 17.9)
    ret
.f:
    or byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW
.x:
    ret

; nr_open - AL = a page: it opens (its cursor where rrnewrun.open_page says;
; the whole page drawn at the next nr_show)
nr_open:
    mov [sh_npg], al
    mov byte [sh_nask], 0
    mov word [sh_nopen], 0101h      ; (and sh_nfresh)
    mov ah, [sh_ncls]
    cmp al, NP_SHIPS
    je .c
    mov ah, [sh_npil]
    cmp al, NP_PILOT
    je .c
    xor ah, ah
    cmp al, NP_HUB
    jne .c
    mov word [sh_nhc], 4            ; (sh_nhc 4, sh_nseq 0)
.c:
    mov [sh_ncur], ah
    ret

; nr_on - Tab (and Enter's take) on page AL: the walk's next page, or the hub
; once it has been reached
nr_on:
    cmp byte [sh_nseq], 0
    je .h
    call nr_walk
    jmp nr_open
.h:
    mov al, NP_HUB
    jmp nr_open

; nr_walk - AL = a page of the walk -> AL = the page after it (rrnewrun
; walk_next): UPGRADES skipped when nothing on it is affordable, PERKS when no
; perk is owned and none is affordable; then the HUB
nr_walk:
    inc ax
    cmp al, NP_UPG
    jne .p
    push ax
    mov dx, RRCK_UPGRADES0 << 8 | RRCK_UPGRADESN
    call nr_anybuy
    pop ax
    jc .x
    inc ax
.p:
    cmp al, NP_PERKS
    jne .x                          ; (PILOT, or the HUB after PERKS)
    push ax
    mov dx, RRCK_PERKS0 << 8 | RRCK_PERKSN
    call nr_anybuy
    jc .y
    mov ax, [sh_meta + RRMS_POWNED]
    or ax, [sh_meta + RRMS_POWNED + 2]
    jz .n
.y:
    pop ax
    ret
.n:
    pop ax
.h:
    mov al, NP_HUB
.x:
    ret

; nr_anybuy - DH = an entry, DL = entries: CF=1 when one of them is
; affordable (not owned, its prerequisite owned, its price within the
; CROWNS). Keeps DX
nr_anybuy:
    push dx
.l:
    mov al, dh
    call nr_est
    test ah, NE_BUY
    jnz .y
    inc dh
    dec dl
    jnz .l
    pop dx                          ; (CF=0: the TEST's)
    ret
.y:
    pop dx
    stc
    ret

; =============================================================================
; THE CATALOGUE (rrship.py: cat_owned, cat_open; rrshipf.inc's rrshp_cat)
; =============================================================================
NE_OWN      equ 1                   ; nr_est's AH: owned...
NE_OPEN     equ 2                   ; ...offered (its prerequisite owned)...
NE_DEAR     equ 4                   ; ...not owned and over the CROWNS...
NE_BUY      equ 8                   ; ...not owned, offered and within them

; nr_ent - AL = an entry -> BX -> its row. Keeps all but BX
nr_ent:
    push ax
    mov bl, RRCE_SIZE
    mul bl
    add ax, rrshp_cat
    xchg bx, ax
    pop ax
    ret

; nr_owned - AL = an entry: CF=1 when the slot's META owns it (a ship: its
; class unlocked, WREN always). Keeps all but CF
nr_owned:
    push ax
    push bx
    push cx
    call nr_ent
    mov cl, [bx + RRCE_ARG]
    mov al, [bx + RRCE_KIND]
    cmp al, RRCK_SHIPS
    jne .p
    or cl, cl
    jz .y
    mov ax, [sh_meta + RRMS_UNLOCKED]
    jmp short .bit
.p:
    cmp al, RRCK_PERKS
    jne .u
    mov cl, [bx + RRCE_BIT]
    mov ax, [sh_meta + RRMS_POWNED]
    jmp short .bit
.u:
    mov al, [bx + RRCE_OP]
    cmp al, RROP_JTANK
    jne .s
    call nr_jtank
    jmp short .ge
.s:
    cmp al, RROP_PSLOT
    jne .f
    call nr_pslots
.ge:
    cmp al, cl                      ; level >= the entry's
    cmc
    jmp short .x
.f:
    mov al, [sh_meta + RRMS_STORE + 1]
    test al, [bx + RRCE_FLAG]
    jnz .y
    jmp short .x                    ; (CF=0: the TEST's)
.bit:
    shr ax, cl
    shr ax, 1
    jmp short .x
.y:
    stc
.x:
    pop cx
    pop bx
    pop ax
    ret

; nr_nofit - AL = an entry: CF=1 when it is a perk the run's class cannot
; take (nr_nofit0) and it is not picked (rrnewrun.nofit, a pick's and the
; detail's test). Keeps all but CF
nr_nofit:
    push dx
    call nr_picked
    cmc
    jnc .x
    call nr_nofit0
.x:
    pop dx
    ret

; nr_nofit0 - (15.10.5, rrnewrun.nofit) AL = an entry: CF=1 when it is a perk
; the run's class cannot take - SPARE HARDPOINT on a two-slot hull; a
; UTILITY perk with no slot free once the pilot's KIT is fitted (first; the
; spare slot counted when SPARE HARDPOINT is picked) - a class not owned
; outside debug mode being no class. Keeps all but CF
nr_nofit0:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp al, RRCK_PERKS0
    jb .n
    cmp al, RRCK_PERKS0 + RRCK_PERKSN
    jae .n
    push ax
    mov al, [sh_ncls]
    call sh_nlocked
    pop ax
    jnc .c
    cmp byte [sh_ndbg], 0
    je .n
.c:
    mov cl, [sh_ncls]
    call nr_ent
    mov ah, [bx + RRCE_OP]
    cmp ah, RROP_RULE
    jne .u
    cmp al, RRCK_PERKS0 + RRSHP_PKSPARE
    jne .n
    mov al, RRSHP_TWOSL             ; SPARE HARDPOINT: a two-slot hull
    shr al, cl
    shr al, 1
    jmp short .x
.u:
    cmp ah, RROP_UTIL
    jne .n
    xor ch, ch                      ; SPARE HARDPOINT picked: its slot
    mov al, RRCK_PERKS0 + RRSHP_PKSPARE
    call nr_picked
    adc ch, 0
    push ds
    pop es
    mov di, sh_nub
    mov word [di], 0
    push bx
    mov bl, [sh_npil]               ; the KIT first
    xor bh, bh
    mov al, [rrshp_pkit + bx]
    shl bx, 1
    mov dx, [rrshp_pkfit + bx]
    call sh_nslot
    pop bx
    mov al, [bx + RRCE_ARG]         ; then the perk: a slot left?
    mov dx, [bx + RRCE_FIT]
    call sh_nslot
    jmp short .x
.n:
    clc
.x:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; nr_jtank - AL = META's jump tank level (store[0], at most RRSHP_JLEVELS)
nr_jtank:
    mov al, [sh_meta + RRMS_STORE]
    cmp al, RRSHP_JLEVELS
    jbe .x
    mov al, RRSHP_JLEVELS
.x:
    ret

; nr_pslots - AL = the perk slots META owns, 1..RRSHP_PSLMAX
nr_pslots:
    mov al, [sh_meta + RRMS_PERKS]
    cmp al, 1
    jge .l
    mov al, 1
.l:
    cmp al, RRSHP_PSLMAX
    jbe .x
    mov al, RRSHP_PSLMAX
.x:
    ret

; nr_est - AL = an entry -> AH = NE_* (rrnewrun.entry_state), BX -> its row.
; Keeps AL CX DX SI DI
nr_est:
    xor ah, ah
    call nr_owned
    jnc .n
    or ah, NE_OWN | NE_OPEN
    jmp nr_ent
.n:
    call nr_ent
    push ax
    mov al, [bx + RRCE_PRE]         ; offered: no prerequisite, or it owned
    cmp al, 0FFh
    je .o
    call nr_owned
.o:
    pop ax
    jc .op
    cmp byte [bx + RRCE_PRE], 0FFh
    jne .dr
.op:
    or ah, NE_OPEN
.dr:
    push ax
    mov ax, [bx + RRCE_PRICE]
    cmp ax, [sh_meta + RRMS_PTS]
    pop ax
    jbe .af
    or ah, NE_DEAR
    ret
.af:
    test ah, NE_OPEN
    jz .x
    or ah, NE_BUY
.x:
    ret

; nr_met - AL = a pilot: CF=1 when met (META's bit, and the pilot flies a
; background). Keeps all but CF
nr_met:
    push ax
    push bx
    push cx
    mov cl, al
    mov bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1
    cmp byte [rrshp_pil + bx + RRPI_BG], 0FFh
    je .x                           ; (CF=0)
    mov ax, [sh_meta + RRMS_BGUNL]
    shr ax, cl
    shr ax, 1
.x:
    pop cx
    pop bx
    pop ax
    ret

; nr_picked - AL = a perk entry: CF=1 when it is picked, DL = its slot
; (1..). Keeps all but DX, CF
nr_picked:
    push ax
    push si
    sub al, RRCK_PERKS0 - 1         ; (a pick is the perk's number + 1)
    xor si, si
.l:
    cmp si, 3
    jae .x                          ; (CF=0)
    cmp al, [sh_npk + si]
    je .y
    inc si
    jmp short .l
.y:
    mov dx, si
    inc dx
    stc
.x:
    pop si
    pop ax
    ret

; nr_npicks - AL = the picks made (they fill sh_npk from its start)
nr_npicks:
    push bx
    xor ax, ax
    mov bx, sh_npk
.l:
    cmp al, 3
    jae .x
    cmp byte [bx], 0
    je .x
    inc ax
    inc bx
    jmp short .l
.x:
    pop bx
    ret

; =============================================================================
; THE KEYS (rrnewrun.press): AX = the key. CF=1 when the pages are left
; =============================================================================
nr_key:
    mov word [sh_nmsg], 0           ; a message goes with the next key
    mov bl, [sh_npg]
    xor bh, bh
    cmp bl, NP_HUB
    jne .pg
    jmp nr_khub
.pg:
    cmp byte [sh_nask], 0           ; THE BUY QUESTION: Y or Enter buys, any
    je .k                           ; other key not (19.12.2)
    call sh_yes
    jne .no
    call nr_cur
    call nr_buy
.no:
    mov byte [sh_nask], 0
.x:
    clc
    ret
.k:
    cmp al, K_ESC
    jne .tab
    cmp byte [sh_nseq], 0
    je .hub
    or bl, bl
    jz .title
    lea ax, [bx - 1]
    jmp short .opc
.hub:
    mov al, NP_HUB
.opc:
    call nr_open
    clc
    ret
.title:
    jmp nr_leave
.tab:
    cmp al, 9                       ; TAB
    jne .mv
    mov al, bl
    jmp short .onc
.mv:
    mov dx, S_UP << 8 | 0FFh        ; the cursor: Up and Down on a list,
    mov cl, S_DOWN                  ; Left and Right on PILOT (DL = -1)
    cmp bl, NP_PILOT
    jne .m1
    mov dh, S_LEFT
    mov cl, S_RIGHT
.m1:
    cmp ah, dh
    je .m2
    mov dl, 1
    cmp ah, cl
    jne .en
.m2:
    call nr_pgn                     ; CL = the page's entries
    mov al, [sh_ncur]
    add al, dl
    js .x
    cmp al, cl
    jae .x
    mov [sh_ncur], al
    cmp bl, NP_SHIPS                ; SHIPS: the cursor is the run's class
    jne .x
    mov [sh_ncls], al
    clc
    ret
.en:
    cmp al, K_ENTER
    jne .x
    cmp bl, NP_PILOT
    jne .e1
    mov al, [sh_ncur]               ; a met pilot: taken, and on
    call nr_met
    jnc .x
    mov [sh_npil], al
.onp:
    mov al, [sh_npg]
.onc:
    call nr_on
    clc
    ret
.e1:
    call nr_cur                     ; AL = the entry
    call nr_est                     ; (BX -> its row)
    mov cl, [sh_npg]
    cmp cl, NP_SHIPS
    jne .e2
    cmp byte [sh_ndbg], 0           ; (debug mode takes any ship)
    jne .onp
    test ah, NE_OWN
    jnz .onp
.e2:
    cmp cl, NP_PERKS
    jne .e3
    test ah, NE_OWN
    jz .e3
    call nr_nofit                   ; (refused: the reason - the owner)
    jnc .fit
    mov si, sh_s_nfu                ; NO FREE UTILITY SLOT ON LANTERN
    mov al, [sh_ncls]
    jmp short .nm
.fit:
    jmp nr_fit
.e3:
    mov si, sh_s_nown               ; ALREADY OWNED
    test ah, NE_OWN
    jnz .say
    test ah, NE_OPEN
    jnz .e4
    mov si, sh_s_nfb                ; FIRST BUY <its prerequisite>
    mov al, [bx + RRCE_PRE]
.nm:                                ; the text SI, then entry AL's name
    mov di, sh_nmb
    call nr_bcpy
    call nr_name
    call nr_bcpy
    jmp short .says
.e4:
    test ah, NE_DEAR
    jz .ask
    mov di, sh_nmb                  ; NEED 180 MORE CROWNS
    mov si, sh_s_need
    call nr_bcpy
    mov ax, [bx + RRCE_PRICE]
    sub ax, [sh_meta + RRMS_PTS]
    call nr_bdec
    mov si, sh_s_morec
    call nr_bcpy
.says:
    mov si, sh_nmb
.say:
    mov [sh_nmsg], si
    clc
    ret
.ask:
    mov byte [sh_nask], 1
    clc
    ret

; nr_wmeta - the slot's META into its record, its sum and the disk now
; (RRRQ_META, DL 1). CF=1 the write failed: sh_rsmsg's words on the message
; row (sh_nmsg). Clobbers AX, CX, DX, SI, DI, ES
nr_wmeta:
    mov dl, 1
    call .d
    jnc .x
    call sh_rsmsg                   ; RUN SAVE FAILED Enn, NO SYSTEM\APPDATA
    mov byte [sh_nfail], 0          ; (no note: the page's own row)
    mov [sh_nmsg], si
    stc
.x:
    ret
.c:                                 ; (the cheat's: its failure the row's
    call nr_wmeta                   ; words instead; CF=0)
    clc
    ret
.d:                                 ; (nr_buy's: DL = 0)
    push ds
    pop es
    mov di, sh_meta
    mov al, RRRQ_META
    jmp sh_svrun

; nr_khub - the HUB's keys (AX): the arrows the five targets (rrnewrun
; HUB_MOVE), Enter opens a panel's page or starts (S did too until 19.12.2:
; one meaning a key), Esc the title, in debug mode 0-F the seed - and the
; TEST CHEAT (15.10.1): XYZZY typed in order, any case, +5000 CROWNS; any
; other key starts the match again (its first letter as the word's first)
nr_khub:
    mov dl, al
    and dl, 0DFh                    ; (upper case: X, Y, Z only from x, y, z)
    mov bx, [sh_ncht]
    cmp dl, [nr_cheat + bx]
    je .c1
    xor bx, bx
    cmp dl, [nr_cheat]
    jne .c2
.c1:
    inc bx
    cmp bl, NR_CHEATN
    jne .c2
    mov [sh_ncht], bh               ; (0: the next XYZZY again)
    add word [sh_meta + RRMS_PTS], NR_CHEATC    ; the CROWNS, saturating
    sbb ax, ax
    or [sh_meta + RRMS_PTS], ax
    mov word [sh_nmsg], sh_s_cheat  ; +5000 CROWNS on row 23
    jmp short nr_wmeta.c            ; written now, as nr_leave writes; CF=0
.c2:
    mov [sh_ncht], bx
    cmp al, K_ESC
    je nr_leave
    mov si, nr_hmv
    mov cx, 4
.a:
    cmp ah, [si]
    je .mv
    add si, 6
    loop .a
    cmp al, K_ENTER
    jne .s
    mov bl, [sh_nhc]
    cmp bl, 4
    je .go
    xor bh, bh
    mov al, [nr_hpg + bx]
    call nr_open
    clc
    ret
.s:
    cmp byte [sh_ndbg], 0           ; (debug: the seed typed)
    je .x
    cmp al, 'r'
    je .x
    cmp al, 'R'
    je .x
    mov bx, sh_rseed
    call sh_hexkey
.x:
    clc
    ret
.go:
    call nr_can
    jc .x
    jmp sh_ngo
.mv:
    mov bl, [sh_nhc]
    xor bh, bh
    mov al, [si + 1 + bx]
    mov [sh_nhc], al
    clc
    ret
nr_hmv:     db S_UP, 0, 1, 0, 1, 2  ; rrnewrun.HUB_MOVE: the key, then the
            db S_DOWN, 2, 3, 4, 4, 4    ; target from each of the five
            db S_LEFT, 0, 0, 2, 2, 2    ; (START RUN: Left and Right to
            db S_RIGHT, 1, 1, 3, 3, 3   ; the lower panel on that side)
nr_hpg:     db NP_SHIPS, NP_PILOT, NP_PERKS, NP_UPG
nr_cheat:   db 'XYZZY'              ; rrnewrun.CHEAT (15.10.1)
NR_CHEATN   equ $ - nr_cheat
NR_CHEATC   equ 5000                ; rrnewrun.CHEAT_GIFT
sh_s_cheat: db '+5000'
sh_s_crowns2:
sh_s_crowns3: db ' CROWNS', 0    ; (size pass: the tail a word of its own too)

; nr_leave - Esc to the title. A purchase made on the pages is written now
; (RRRQ_META: META's totals into the slot's record, its sum, the disk), as
; NEW RUN's first save would have. CF=1; CF=0 the write failed: the page
; stays, its words on the row, and the next Esc leaves (the record in
; memory holds the purchases: the run's first save writes them)
nr_leave:
    cmp byte [sh_ndirty], 0
    je .t
    call nr_wmeta
    jnc .t
    mov byte [sh_ndirty], 0
    clc
    ret
.t:
    mov byte [sh_nnavx], 1          ; (its view R3D's whole again: 17.9)
    stc
    jmp sh_config.back              ; the title, drawn whole (CF kept)

; nr_buy - AL = the entry under the cursor: bought (rrship.cat_buy) - the
; CROWNS spent, owned - and META put back into the slot's record in memory
; (RRRQ_META, no write: the disk when the run starts, or at nr_leave).
; The message: <NAME> BOUGHT. <n> CROWNS LEFT
nr_buy:
    call nr_est
    test ah, NE_BUY
    jz .x
    mov dx, [bx + RRCE_PRICE]
    sub [sh_meta + RRMS_PTS], dx
    mov cl, [bx + RRCE_ARG]
    mov al, [bx + RRCE_KIND]
    cmp al, RRCK_SHIPS
    jne .p
    mov ax, 1
    shl ax, cl
    or [sh_meta + RRMS_UNLOCKED], ax
    jmp short .w
.p:
    cmp al, RRCK_PERKS
    jne .u
    mov cl, [bx + RRCE_BIT]
    xor ch, ch
    mov ax, 1
    xor dx, dx
    jcxz .pp
.pb:
    shl ax, 1
    rcl dx, 1
    loop .pb
.pp:
    or [sh_meta + RRMS_POWNED], ax
    or [sh_meta + RRMS_POWNED + 2], dx
    jmp short .w
.u:
    mov al, [bx + RRCE_OP]
    cmp al, RROP_JTANK
    jne .s
    mov [sh_meta + RRMS_STORE], cl
    jmp short .w
.s:
    cmp al, RROP_PSLOT
    jne .f
    mov [sh_meta + RRMS_PERKS], cl
    jmp short .w
.f:
    mov al, [bx + RRCE_FLAG]
    or [sh_meta + RRMS_STORE + 1], al
.w:
    mov byte [sh_ndirty], 1
    push bx
    xor dl, dl
    call nr_wmeta.d
    pop bx
    mov di, sh_nmb
    mov ax, bx
    sub ax, rrshp_cat
    mov bl, RRCE_SIZE
    div bl
    call nr_name
    call nr_bcpy
    mov si, sh_s_bought
    call nr_bcpy
    mov ax, [sh_meta + RRMS_PTS]
    call nr_bdec
    mov si, sh_s_cleft
    call nr_bcpy
    mov word [sh_nmsg], sh_nmb
.x:
    ret

; nr_fit - PERKS: Enter on an owned perk (AL): fitted when not, unfitted when
; it is - or NO FREE PERK SLOT. CF=0
nr_fit:
    call nr_picked
    jnc .add
    mov si, dx                      ; out: the later picks move up one
    dec si
.r:
    mov ah, [sh_npk + si + 1]
    cmp si, 2
    jb .r1
    xor ah, ah
.r1:
    mov [sh_npk + si], ah
    inc si
    cmp si, 3
    jb .r
    ret                             ; (CF=0: SI is 3)
.add:
    push ax
    call nr_pfull                   ; (BL = the picks)
    pop ax
    jb .ok
    mov word [sh_nmsg], sh_s_nfree
    ret                             ; (CF=0)
.ok:
    xor bh, bh
    sub al, RRCK_PERKS0 - 1
    mov [sh_npk + bx], al
    clc
    ret

; nr_cur - AL = the entry under the cursor (a list page's). Clobbers BX CX
; nr_pfull - the picks against the perk slots: flags of (picks CMP slots),
; BL = AH = the picks, AL = the slots
nr_pfull:
    call nr_npicks
    mov bl, al
    mov ah, al
    call nr_pslots
    cmp ah, al
    ret
nr_cur:
    mov bl, [sh_npg]
    call nr_pgn
    mov al, [sh_ncur]
    add al, ch
    ret

; nr_pgn - the page BL's entries: CL = how many, CH = the first (PILOT: the
; pilots). Keeps all but CX
nr_pgn:
    mov cx, RRSHP_PILOTN
    cmp bl, NP_PILOT
    je .x
    mov cx, RRCK_SHIPS0 << 8 | RRCK_SHIPSN
    cmp bl, NP_SHIPS
    je .x
    mov cx, RRCK_PERKS0 << 8 | RRCK_PERKSN
    cmp bl, NP_PERKS
    je .x
    mov cx, RRCK_UPGRADES0 << 8 | RRCK_UPGRADESN
.x:
    ret

; nr_name - AL = an entry -> SI -> its name. Keeps all but SI
nr_name:
    push bx
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov si, [nr_cname + bx]
    pop bx
    ret

; nr_bcpy - DS:SI NUL-ended -> DS:DI, NUL-ended there, DI at the NUL.
; Keeps all but SI DI
nr_bcpy:
    push ax
.l:
    lodsb
    mov [di], al
    or al, al
    jz .x
    inc di
    jmp short .l
.x:
    pop ax
    ret

; nr_bdec - AX in decimal at DS:DI, NUL-ended, DI at the NUL. Keeps SI
nr_bdec:
    push si
    push ds
    pop es
    call sh_dec
    mov byte [di], 0
    pop si
    ret

; nr_can - START RUN's rule (rrnewrun.can_start): CF=1 when it may not, the
; reason in sh_nwhy. The class owned (or debug mode), the pilot met, no more
; picks than slots
nr_can:
    mov di, sh_nwhy
    mov al, [sh_ncls]
    call sh_nlocked
    jnc .p
    cmp byte [sh_ndbg], 0
    jne .p
    mov si, sh_s_buythe             ; BUY THE MASTIFF OR PICK AN OWNED SHIP
    call nr_bcpy
    mov al, [sh_ncls]
    call nr_name
    call nr_bcpy
    mov si, sh_s_orpick
    jmp short .no
.p:
    mov al, [sh_npil]
    call nr_met
    jc .k
    mov bl, al                      ; KRAG HAS NOT SIGNED ON
    xor bh, bh
    shl bx, 1
    mov si, [nr_pname + bx]
    call nr_bcpy
    mov si, sh_s_nsign
    jmp short .no
.k:
    call nr_pfull
    jbe .f
    mov si, sh_s_moreps             ; MORE PERKS THAN PERK SLOTS
    jmp short .no
.f:
    xor bx, bx                      ; (15.10.5) a pick that no longer fits
.f1:                                ; (SPARE HARDPOINT unpicked, another
    mov al, [sh_npk + bx]           ; ship or pilot): NO SLOT FITS IT ON
    or al, al
    jz .y
    add al, RRCK_PERKS0 - 1
    call nr_nofit0
    jc .nf
    inc bx
    cmp bx, 3
    jb .f1
    jmp short .y
.nf:
    mov si, sh_s_nfu
    call nr_bcpy
    mov al, [sh_ncls]
    call nr_name
.no:
    call nr_bcpy
    stc
    ret
.y:
    mov byte [sh_nwhy], 0
    clc
    ret

; =============================================================================
; THE GRID's writers: DI -> a cell (nr_at), AL = the attribute
; =============================================================================
; nr_at - AH = a row, AL = a column -> DI -> its cell. Keeps all but DI
nr_atd:                             ; (nr_at of DX)
    mov ax, dx
nr_at:
    push ax
    push dx
    mov dl, al
    mov al, NR_ROWB
    mul ah
    add al, dl
    adc ah, 0
    add ax, sh_grid
    xchg di, ax
    pop dx
    pop ax
    ret
; nr_c - one glyph AH in attribute AL. Keeps all but DI
nr_c:
    mov [di], ah
    mov [di + NR_COLS], al
    inc di
    ret
; nr_own - one of SHL's own glyphs AH in slot AL. Keeps all but DI
nr_tick:                            ; (the tick, TS_NODE; the lock, TS_LAB)
    mov ax, TG_TICK << 8 | TS_NODE
    jmp short nr_own
nr_lock:
    mov ax, TG_LOCK << 8 | TS_LAB
nr_own:
    push ax
    or al, SHA_OWN
    call nr_c
    pop ax
    ret
; nr_s - DS:SI NUL-ended, attribute AL. SI past its NUL
; nr_sd, nr_sn, nr_sv, nr_sl - nr_s in TS_LAB greyed, TS_NODE, TS_VAL, TS_LAB
nr_sd:
    mov al, TS_LAB | SHA_DIM
    jmp short nr_s
nr_sn:
    mov al, TS_NODE
    jmp short nr_s
nr_sv:
    mov al, TS_VAL
    jmp short nr_s
nr_sl:
    mov al, TS_LAB
nr_s:
    mov ah, [si]
    inc si
    or ah, ah
    jz .x
    call nr_c
    jmp short nr_s
.x:
    ret
; nr_sp - CX blanks in attribute AL
nr_sp:
    jcxz .x
    mov ah, ' '
.l:
    call nr_c
    loop .l
.x:
    ret
; nr_d - AX in decimal, attribute CL. Clobbers AX BX CX DX SI
nr_dl:                              ; (nr_d in TS_LAB)
    mov cl, TS_LAB
nr_d:
    call nr_dbuf
    mov al, cl
    jmp nr_s
; nr_d4 - AX in decimal right in 4 cells ("%4d"), attribute CL
nr_d4:
    call nr_dbuf                    ; (SI -> the digits, CH = how many)
    mov al, cl
    push cx
    mov cl, 4
    sub cl, ch
    jbe .n
    xor ch, ch
    call nr_sp
.n:
    pop cx
    mov al, cl
    jmp nr_s
; nr_dbuf - AX -> SI -> its digits NUL-ended (sh_tbuf), CH = how many. Keeps
; CL DI
nr_dbuf:
    push di
    push cx
    push ds
    pop es
    mov di, sh_tbuf
    call sh_dec
    mov byte [di], 0
    lea ax, [di - sh_tbuf]
    pop cx
    mov ch, al
    pop di
    mov si, sh_tbuf
    ret
; nr_coin - rrnewrun.coin_price: the coin (attribute DL, SHA_OWN in it), then
; AX right in 4 cells, attribute CL
nr_coin:
    push ax
    mov ah, TG_NCOIN
    mov al, dl
    call nr_c
    pop ax
    jmp nr_d4
; nr_line - DH = a row, DL = c0, CL = c1 (inclusive): the panel's edge NH
; from c0 to c1, attribute AL. Keeps AX
nr_hl:
    push ax
    call nr_atd
    pop ax
    xor ch, ch
    sub cl, dl
    inc cx
    mov ah, TG_NH
.l:
    call nr_own
    loop .l
    ret

; nr_box - rrnewrun Page.box: rows DH..BH, columns DL..BL, the edges in AL
; (TS_EDGE, or TS_CYAN for PILOT's card under the cursor); SI -> a label or
; 0, its attribute CH. Clobbers all but BP
nr_box:
    push si
    push cx
    mov [sh_nbe], al
    push dx                         ; the top...
    mov cl, bl
    call nr_hl
    pop dx
    push dx
    mov dh, bh                      ; ...and the foot
    mov cl, bl
    call nr_hl
    pop dx
    mov ax, dx                      ; the corners
    mov ch, TG_NTL
    call .ac
    mov al, bl
    mov ah, dh
    mov ch, TG_NTR
    call .ac
    mov al, dl
    mov ah, bh
    mov ch, TG_NBL
    call .ac
    mov ax, bx
    mov ch, TG_NBR
    call .ac
    mov ah, dh                      ; the sides
    mov ch, TG_NV
.v:
    inc ah
    cmp ah, bh
    jae .lab
    push ax
    mov al, dl
    call .ac
    pop ax
    push ax
    mov al, bl
    call .ac
    pop ax
    jmp short .v
.lab:
    pop cx
    pop si
    or si, si
    jz .x
    mov ax, dx                      ; " LABEL " at c0 + 2
    add al, 2
    call nr_at
    mov al, ch
    mov ah, ' '
    call nr_c
    call nr_s
    mov ah, ' '
    jmp nr_c
.ac:                                ; glyph CH at (AH, AL), the box's
    call nr_at
    mov ah, ch
    mov al, [sh_nbe]
    jmp nr_own
.x:
    ret

; nr_icon - a 16 x 16 icon: four own glyphs from AH, 2 x 2 cells at (DH, DL),
; attribute AL. Keeps AX DX
nr_icon:
    mov cx, 0202h
; nr_pic - own glyphs (or tiles) from AH, CL across x CH down at (DH, DL),
; attribute AL (SHA_OWN added). Keeps AX DX
nr_pic:
    push ax
    push dx
.r:
    push ax
    push cx
    call nr_atd
    pop cx
    pop ax
    push cx
    xor ch, ch
.c:
    call nr_own
    inc ah
    loop .c
    pop cx
    inc dh
    dec ch
    jnz .r
    pop dx
    pop ax
    ret

; nr_port - pilot AL's portrait, 3 x 4 cells at (DH, DL): a MET pilot's own
; face by card, one not met the shared silhouette (REGULUS-SPEC 25.3;
; rrtitle.nr_tiles)
nr_port:
    mov bl, RRSHP_PILOTN            ; (the silhouette's: after the cards')
    call nr_met
    jnc .u
    mov bl, al
.u:
    xor bh, bh
    mov si, nr_tlo
    cmp word [G(RRG_SH)], 300
    jb .t
    mov si, nr_the
.t:
    mov ah, [si + bx]
    xor al, al
    or ah, ah                       ; (320 x 200: the shared one is SHL's
    jnz .p                          ; glyphs in BAROFF - rrtitle.nr_tiles)
    mov ax, TG_SIL0 << 8 | TS_BAROFF
.p:
    mov cx, 0403h
    jmp nr_pic
nr_tlo:     NRT_TAB LO
nr_the:     NRT_TAB HE

; nr_skip - the ship's view: rows DH..BH-1, columns DL..BL-1 SHA_SKIP
nr_skip:
.r:
    call nr_atd
    mov cl, bl
    sub cl, dl
    xor ch, ch
.c:
    mov byte [di + NR_COLS], SHA_SKIP
    inc di
    loop .c
    inc dh
    cmp dh, bh
    jb .r
    ret

; nr_bar1 - rrnewrun.bar_one: class BL's bar AL (0..5: SPD TRN SHD HUL ARM
; HLD) at DI - its label, a blank, four cells of two segments. Keeps BX
nr_bar1:
    push bx
    xor ah, ah
    mov si, ax
    add si, ax
    add si, ax
    add si, sh_slabs
    push ax
    mov al, TS_LAB
    mov cx, 3
.l:
    mov ah, [si]
    inc si
    call nr_c
    loop .l
    mov ah, ' '
    call nr_c
    pop ax
    mov cl, al
    mov al, SHT_NBAR
    mul bl
    add al, cl
    xchg bx, ax
    xor bh, bh
    mov cl, [sh_cbars + bx]         ; the class's value 0..8
    xor ch, ch                      ; CH = the cell
.b:
    mov ax, TG_UU << 8 | TS_BAROFF
    mov dl, cl
    sub dl, ch
    sub dl, ch
    jle .p
    mov ah, TG_BU
    cmp dl, 2
    jl .s
    mov ah, TG_BB
.s:
    mov al, TS_BAR0
    add al, ch
.p:
    call nr_own
    inc ch
    cmp ch, 4
    jb .b
    pop bx
    ret

; nr_put - AH = a row, AL = a column, SI -> NUL-ended, CL = its attribute.
; Keeps CX
nr_putl:                            ; (nr_put in TS_LAB: CL is it after)
    mov cl, TS_LAB
nr_put:
    call nr_at
    mov al, cl
    jmp nr_s

; nr_lines - SI -> lines NUL-ended, an empty one last; from row DH column DL
; down, at most CH of them, attribute CL
nr_lines:
.l:
    cmp byte [si], 0
    je .x
    or ch, ch
    jz .x
    mov ax, dx
    call nr_put
    inc dh
    dec ch
    jmp short .l
.x:
    ret

; nr_txta, nr_txtb - (REGULUS-SPEC 15.10.8) THE PACKED TEXTS: the
; descriptions (A, nr_cdesc's lines) or the pilots' story and brief (B,
; nr_pstory's and nr_pbrief's) unpacked into sh_ntxt, where their labels
; point, unless it holds that one already ([sh_ntb], 0 at the pages' open).
; A string read through one is used before the other is asked for. Keeps
; every register
nr_txtb:
    push ax
    mov al, 2
    jmp short nr_txt
nr_txta:
    push ax
    mov al, 1
nr_txt:
    cmp al, [sh_ntb]
    je .x
    mov [sh_ntb], al
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov si, nr_za
    mov cx, NRZA_PACKED
    dec al
    jz .u
    mov si, nr_zb
    mov cx, NRZB_PACKED
.u:
    mov di, sh_ntxt
    mov ah, RRSV_UNLZB              ; (keeps all but AX; DI past the text)
    call sh_svc
    pop es
    pop di
    pop si
    pop cx
.x:
    pop ax
    ret

; nr_msg - rrnewrun.msg_row: the message centred on row 23
nr_msg:
    mov si, [sh_nmsg]
    or si, si
    jz nr_lines.x
; nr_cent - SI -> NUL-ended: centred on row 23, TS_VAL (the reason's row: DH)
    mov dh, 23
nr_cent:
    push si
    xor cx, cx
.n:
    lodsb
    or al, al
    jz .e
    inc cx
    jmp short .n
.e:
    pop si
    mov al, NR_COLS
    sub al, cl
    shr al, 1
    mov ah, dh
    mov cl, TS_VAL
    jmp nr_put

; =============================================================================
; THE PAGES: nr_compose - the grid made for the state (rrnewrun.page)
; =============================================================================
nr_compose:
    push ds
    pop es
    cld
    mov di, sh_grid                 ; every cell a blank in slot 0
    mov bx, NR_ROWS
.cl:
    mov ax, '  '
    mov cx, NR_COLS / 2
    rep stosw
    xor ax, ax
    mov cx, NR_COLS / 2
    rep stosw
    dec bx
    jnz .cl
    mov al, [sh_npg]
    cmp al, NP_HUB
    jne .p
    call nr_hub
    jmp short .m
.p:
    call nr_strip
    cmp byte [sh_npg], NP_PILOT
    jne .s
    call nr_pilot
    jmp short .m
.s:
    call nr_store
.m:
    jmp nr_msg

; nr_strip - rrnewrun.strip: the walk's four steps on row 0 (this one
; inverse), the slot's CROWNS at the right; row 1 an edge
nr_strip:
    NRAT 0, 0
    mov si, sh_s_strip
    xor bl, bl
.l:
    mov al, TS_LAB
    cmp bl, [sh_npg]
    jne .a
    mov al, TS_SEL
.a:
    mov ah, ' '
    call nr_c
    call nr_s
    mov ah, ' '
    call nr_c
    inc bx
    cmp bl, 4
    jb .l
    NRAT 0, 34
    mov ax, [sh_meta + RRMS_PTS]
    mov cl, TS_VAL
    mov dl, TS_COIN | SHA_OWN
    call nr_coin
    mov dx, 0100h
    mov cl, NR_COLS - 1
    mov al, TS_EDGE
    jmp nr_hl

; nr_hub - rrnewrun.page_hub
nr_hub:
    mov dx, 0200h                   ; SHIP
    mov bx, 0A13h
    mov si, sh_s_ship
    xor cl, cl
    call nr_hbox
    mov al, [sh_ncls]
    call nr_name
    mov ax, 0301h
    mov cl, TS_NAME
    call nr_put
    call nr_roles
    mov ax, 0401h
    call nr_putl
    mov ax, 0501h
    xor bx, bx
.b:
    push ax
    push bx
    call nr_at
    mov al, [nr_hbars + bx]
    mov bl, [sh_ncls]
    call nr_bar1
    pop bx
    pop ax
    inc ah
    inc bx
    cmp bl, 4
    jb .b
    mov dx, 030Ah                   ; the ship's view
    mov bx, 0912h
    call nr_skip
    NRAT 9, 1
    mov al, [sh_ncls]
    call sh_nlocked
    jc .no
    mov si, sh_s_owned              ; SHIPS OWNED 3 OF 8
    call nr_sl
    mov ax, [sh_meta + RRMS_UNLOCKED]
    call sh_nown                    ; AX = the classes owned
    call nr_dl
    mov si, sh_s_of
    call nr_sl
    mov ax, RRSHP_CLASSES
    call nr_dl
    jmp short .pil
.no:
    mov ax, TG_LOCK << 8 | TS_VAL   ; (lock) NOT OWNED
    call nr_own
    mov si, sh_s_nowned
    call nr_sv
.pil:
    mov dx, 0214h                   ; PILOT
    mov bx, 0A27h
    mov si, sh_s_pilot
    mov cl, 1
    call nr_hbox
    mov al, [sh_npil]
    mov dx, 0315h
    call nr_port
    mov bl, [sh_npil]
    xor bh, bh
    shl bx, 1
    push bx
    mov si, [nr_pname + bx]
    mov ax, 0319h
    mov cl, TS_NAME
    call nr_put
    pop bx
    push bx
    mov si, [nr_ptitle + bx]
    mov ax, 0419h
    call nr_putl
    mov si, sh_s_startsw
    mov ax, 0519h
    call nr_put
    pop bx
    push bx
    mov si, [nr_pstart + bx]
    mov ax, 0619h
    mov cl, TS_VAL
    call nr_put
    pop bx
    mov si, [nr_pbrief + bx]
    call nr_txtb                    ; (15.10.8: the pilots' texts unpacked)
    mov dx, 0715h
    mov cx, 0300h | TS_VAL
    call nr_lines
    mov dx, 0B00h                   ; PERKS
    mov bx, 1213h
    mov si, sh_s_perks
    mov cl, 2
    call nr_hbox
    mov dx, 0C01h
    mov cl, 18
    call nr_fitting
    mov dx, 0B14h                   ; UPGRADES
    mov bx, 1227h
    mov si, sh_s_upg
    mov cl, 3
    call nr_hbox
    NRAT 12, 21
    mov ax, TG_NCOIN << 8 | TS_COIN
    call nr_own
    mov ax, ' ' << 8 | TS_VAL
    call nr_c
    mov ax, [sh_meta + RRMS_PTS]
    mov cl, TS_VAL
    call nr_d
    mov si, sh_s_crowns2
    call nr_sv
    mov ax, [sh_meta + RRMS_LAST]
    or ax, ax
    jz .j
    push ax
    mov ax, 13 << 8 | 21
    mov si, sh_s_lastp
    call nr_putl
    pop ax
    call nr_dl
.j:
    mov ax, 14 << 8 | 21
    mov si, sh_s_jtank
    call nr_putl
    call nr_jtank
    mov ah, RRSHP_JLEVELS
    call nr_frac
    mov ax, 15 << 8 | 21
    mov si, sh_s_pslots
    call nr_putl
    call nr_pslots
    mov ah, RRSHP_PSLMAX
    call nr_frac
    NRAT 17, 21
    xor dx, dx                      ; YOU CAN BUY n / NOTHING TO BUY YET
.a:                                 ; (DL the entry, DH the count)
    mov al, dl
    call nr_est
    test ah, NE_BUY
    jz .a1
    inc dh
.a1:
    inc dl
    cmp dl, RRSHP_CATN
    jb .a
    mov al, dh
    xor ah, ah
    or ax, ax
    jz .none
    push ax
    mov si, sh_s_canbuy
    call nr_sn
    pop ax
    mov cl, TS_NODE
    call nr_d
    jmp short .seed
.none:
    mov si, sh_s_nobuy
    call nr_sl
.seed:
    mov ax, 20 << 8 | 0
    mov si, sh_s_seed
    call nr_putl
    push di
    push ds
    pop es
    mov di, sh_tbuf
    mov dx, [sh_rseed]
    call sh_hex4
    mov byte [di], 0
    pop di
    mov si, sh_tbuf
    call nr_sv
    call nr_can                     ; START RUN: its attribute by the
    sbb bl, bl                      ; cursor and the rule (BL: may not)
    mov al, TS_VAL
    or bl, bl
    jz .c1
    mov al, TS_LAB | SHA_DIM
.c1:
    mov si, sh_s_start0
    cmp byte [sh_nhc], 4
    jne .c3
    and al, SHA_DIM
    or al, TS_SEL
    mov si, sh_s_start1
.c3:
    mov cl, al
    mov ax, 20 << 8 | 13
    call nr_put
    cmp byte [sh_ndbg], 0
    je .c4
    mov si, sh_s_debug
    mov ax, 20 << 8 | 34
    mov cl, TS_NODE
    call nr_put
.c4:
    or bl, bl
    jz .x
    mov si, sh_nwhy                 ; the reason, centred below
    mov dh, 21
    jmp nr_cent
.x:
    ret
nr_hbars:   db 0, 2, 3, 5           ; the hub's bars: SPD SHD HUL HLD

; nr_hbox - a hub panel: nr_box with its label in TS_SEL when the hub's
; cursor is on it (CL = the panel), else TS_LAB
nr_hbox:
    mov ch, TS_LAB
    mov al, TS_EDGE
    cmp cl, [sh_nhc]
    jne .b
    mov ch, TS_SEL                  ; the selected panel: its label inverse,
    mov al, TS_VAL                  ; its outline VAL's (white in colour)
.b:
    jmp nr_box

; nr_frac - AL "/" AH at DI, TS_LAB ("%d/%d")
nr_frac:
    push ax
    xor ah, ah
    call nr_dl
    mov ax, '/' << 8 | TS_LAB
    call nr_c
    pop ax
    mov al, ah
    xor ah, ah
    jmp nr_dl

; nr_roles - SI -> the class [sh_ncls]'s role. BL the class: nr_role1
nr_roles:
    mov bl, [sh_ncls]
nr_role1:
    xor bh, bh
    shl bx, 1
    mov si, [nr_role + bx]
    ret

; nr_fitting - rrnewrun.fitting: the run's PERK SLOTS from (DH, DL), two rows
; each, CL the panel's width (unused: the words fit, rrnewrun --check)
nr_fitting:
    xor bx, bx                      ; BX = the slot
.s:
    push dx
    push bx
    call nr_npicks
    cmp bl, al
    jae .e
    mov al, [sh_npk + bx]           ; a perk: its icon, name and SLOT n
    add al, RRCK_PERKS0 - 1
    push ax
    mov bl, al
    mov ah, [nr_cicon + bx]
    mov al, TS_CYAN
    call nr_icon
    pop ax
    call nr_name
    mov ax, dx
    add al, 3
    mov cl, TS_VAL
    call nr_put
    pop bx
    push bx
    call .a13
    mov si, sh_s_slotn
    call nr_sl
    jmp short .n
.e:
    call nr_pslots
    cmp bl, al
    jae .l
    call nr_atd                     ; EMPTY SLOT n
    mov ax, TG_BOX << 8 | TS_LAB
    call nr_own
    call .a3
    mov si, sh_s_empty
    call nr_sl
.n:
    pop bx
    push bx
    lea ax, [bx + 1]
    call nr_dl
    jmp short .nx
.l:
    call nr_atd                     ; SLOT n LOCKED, its price in UPGRADES
    mov ax, TG_LOCK << 8 | TS_BAROFF
    call nr_own
    call .a3
    mov si, sh_s_slotn
    call nr_sd
    pop bx
    push bx
    mov ah, bl                      ; (the slot's digit: BL + 1)
    add ah, '1'
    mov al, TS_LAB | SHA_DIM
    call nr_c
    mov si, sh_s_locked
    call nr_s
    call .a13
    pop bx
    push bx
    mov al, NR_PSL2 - 1
    add al, bl
    call nr_ent
    mov ax, [bx + RRCE_PRICE]
    mov cl, TS_LAB
    mov dl, TS_COIN | SHA_OWN
    call nr_coin
    mov si, sh_s_upgs
    call nr_sl
.nx:
    pop bx
    pop dx
    add dh, 2
    inc bx
    cmp bl, RRSHP_PSLMAX
    jb .s
    ret
.a13:                               ; DI -> the cell a row down, three right
    mov ax, dx                      ; of DX...
    inc ah
    jmp short .a3x
.a3:                                ; ...or three right of it
    mov ax, dx
.a3x:
    add al, 3
    jmp nr_at

; nr_store - rrnewrun.page_store: SHIPS, UPGRADES or PERKS - the list, the
; right panel, the description; then the list's scroll marks (15.10.9): '^'
; on the strip's edge with entries above, 'V' on the description box's with
; entries below - after the box, which would draw over the 'V'
nr_store:
    call nr_stb
    mov bl, [sh_npg]
    call nr_pgn
    call nr_top                     ; AL = the first shown
    or al, al
    jz .u
    push ax
    mov ax, 0100h | NR_LMARKC
    mov dl, '^'
    call .mk
    pop ax
.u:
    add al, NR_LVIS
    cmp al, cl
    jae .x
    mov ax, 1200h | NR_LMARKC
    mov dl, 'V'
.mk:
    call nr_at
    mov ah, dl
    mov al, TS_VAL
    jmp nr_c
.x:
    ret

; nr_top - rrnewrun.list_top: CL = the page's entries -> AL = the first the
; list shows, the cursor's less four, in 0 .. CL - NR_LVIS (0 when they all
; fit). Keeps all but AL
nr_top:
    mov al, [sh_ncur]
    sub al, NR_LVIS / 2
    jnc .a
    xor al, al
.a:
    push cx
    sub cl, NR_LVIS
    jnc .b
    xor cl, cl
.b:
    cmp al, cl
    jbe .c
    mov al, cl
.c:
    pop cx
    ret

nr_stb:
    mov bl, [sh_npg]
    call nr_pgn                     ; CH = the first, CL = how many
    call nr_top                     ; the window round the cursor (15.10.9):
    add ch, al                      ; CH = the first shown, CL = how many,
    sub cl, al                      ; NR_LVIS at most
    cmp cl, NR_LVIS
    jbe .w
    mov cl, NR_LVIS
.w:
    mov dh, 2                       ; DH = the row
    xor dl, dl                      ; DL = the list's entry
.e:
    push cx
    push dx
    mov al, ch
    add al, dl
    call nr_row
    pop dx
    pop cx
    add dh, 2
    inc dl
    cmp dl, cl
    jb .e
    call nr_cur                     ; THE RIGHT PANEL: the entry under the
    mov [sh_nent], al               ; cursor
    mov dx, 0215h
    mov bx, 1127h
    xor si, si
    mov al, TS_EDGE
    call nr_box
    mov al, [sh_npg]
    cmp al, NP_SHIPS
    je .ship
    cmp al, NP_PERKS
    je .perk
    mov dx, 0316h                   ; UPGRADES: the icon, the name, UPGRADE
    call nr_rhead
    mov si, sh_s_upgrade
    mov ax, 0419h
    call nr_putl
    mov dh, 6
    call nr_detail
    mov si, sh_s_thisslot
    mov ax, 0A16h
    call nr_putl
    mov ax, 11 << 8 | 22
    mov si, sh_s_jtank2
    mov cl, TS_VAL
    call nr_put
    call nr_jtank
    mov ah, RRSHP_JLEVELS
    call nr_of
    mov ax, 12 << 8 | 22
    mov si, sh_s_pslot2
    mov cl, TS_VAL
    call nr_put
    call nr_pslots
    mov ah, RRSHP_PSLMAX
    call nr_of
    mov ax, 13 << 8 | 22
    mov si, sh_s_purse
    mov cl, TS_VAL
    call nr_put
    mov si, sh_s_no
    test byte [sh_meta + RRMS_STORE + 1], RRSHP_UPFPURSE
    jz .pu
    mov si, sh_s_yes
.pu:
    call nr_sv
    jmp .desc
.perk:
    mov ax, 3 << 8 | 22
    mov si, sh_s_fitting
    call nr_putl
    call nr_pfull                   ; (AH = the picks, AL = the slots)
    xchg al, ah
    call nr_ofl
    mov dx, 0416h
    mov cl, 17
    call nr_fitting
    mov dx, 0A16h                   ; an edge under them
    mov cl, 26h
    mov al, TS_EDGE
    call nr_hl
    mov dx, 0B16h
    call nr_rhead
    mov si, sh_s_perk
    mov ax, 0C19h
    call nr_putl
    mov dh, 14
    call nr_detail
    jmp short .desc
.ship:
    mov dx, 0316h                   ; SHIPS: the view, the name and role, the
    mov bx, 0B22h                   ; bars in pairs
    call nr_skip
    NRAT 11, 22
    mov al, [sh_nent]
    call nr_name
    mov al, TS_NAME
    call nr_s
    mov cx, sh_grid + 11 * NR_ROWB + 22 + 8   ; (the name left in 8 cells)
    sub cx, di
    call nr_sp
    mov ax, ' ' << 8 | TS_LAB
    call nr_c
    mov bl, [sh_ncur]
    call nr_role1
    call nr_sl
    xor bx, bx
.bp:
    push bx
    mov ah, bl
    add ah, 12
    mov al, 22
    call nr_at
    mov al, bl
    shl al, 1
    mov bl, [sh_ncur]
    push ax
    call nr_bar1
    mov ax, ' ' << 8
    call nr_c
    pop ax
    inc ax
    call nr_bar1
    pop bx
    inc bx
    cmp bl, 3
    jb .bp
    mov dh, 15
    call nr_detail
.desc:
    mov dx, 1200h                   ; THE DESCRIPTION's box
    mov bx, 1627h
    xor si, si
    mov al, TS_EDGE
    call nr_box
    mov al, [sh_nent]
    xor ah, ah
    mov bx, ax
    shl bx, 1
    mov si, [nr_cdesc + bx]
    cmp byte [sh_npg], NP_SHIPS
    jne .d
    mov ah, SHN_SHIP + 1            ; a ship's: the SHIPS topic's three
    mov al, [sh_ncur]               ; lines (sh_nrprep)
    call sh_nrprep
    mov si, sh_nrl
    mov dx, 1302h
    mov cx, RRK_NRL
.dl:
    cmp byte [si], 0
    je .dx
    push cx
    push si
    mov ax, dx
    mov cl, TS_VAL
    call nr_put
    pop si
    pop cx
    add si, SHN_LMAX
    inc dh
    loop .dl
.dx:
    ret
.d:
    call nr_txta                    ; (15.10.8: the descriptions unpacked)
    mov dx, 1302h
    mov cx, 0300h | TS_VAL
    jmp nr_lines

; nr_of - AL " OF " AH at DI, TS_VAL ("%d OF %d"); nr_ofl the same in TS_LAB
nr_of:
    mov cl, TS_VAL
    jmp short nr_ofc
nr_ofl:
    mov cl, TS_LAB
nr_ofc:
    push cx
    push ax
    xor ah, ah
    call nr_d
    pop ax
    pop cx
    push cx
    push ax
    mov si, sh_s_of
    mov al, cl
    call nr_s
    pop ax
    pop cx
    mov al, ah
    xor ah, ah
    jmp nr_d

; nr_rhead - the right panel's head at (DH, DL): the entry's icon (TS_CYAN
; owned, else TS_LAB), its name three cells on
nr_rhead:
    mov al, [sh_nent]
    call nr_est
    mov cl, TS_LAB
    test ah, NE_OWN
    jz .i
    mov cl, TS_CYAN
.i:
    mov bl, al
    xor bh, bh
    mov ah, [nr_cicon + bx]
    mov al, cl
    call nr_icon
    mov al, [sh_nent]
    call nr_name
    mov ax, dx
    add al, 3
    mov cl, TS_NAME
    jmp nr_put

; nr_detail - rrnewrun.detail_state at row DH, column 22: owned (and what
; Enter does), locked (its prerequisite), or the price and what it leaves
nr_detail:
    mov dl, 22
    call nr_atd
    mov al, [sh_nent]
    call nr_est
    test ah, NE_OWN
    jz .lk
    call nr_nofit                   ; (an owned perk the class has no free
    jnc .tk                         ; utility slot for: greyed, the reason)
    mov si, sh_s_nfu1
    call nr_sd
    mov ax, dx
    inc ah
    call nr_at
    mov si, sh_s_nfu2
    call nr_sd
    mov al, [sh_ncls]
    call nr_name
    jmp nr_sd
.tk:
    push ax
    call nr_tick
    mov ax, ' ' << 8 | TS_NODE
    call nr_c
    pop ax
    mov si, sh_s_owned2             ; OWNED
    mov cl, [sh_npg]
    cmp cl, NP_UPG
    je .o
    cmp cl, NP_PERKS
    je .pk
    mov si, sh_s_runship            ; THIS RUN'S SHIP / ENTER TAKES IT
    mov cl, [sh_ncur]
    cmp cl, [sh_ncls]
    je .o
    mov si, sh_s_takes
    jmp short .o
.pk:
    mov si, sh_s_fitrun             ; FITTED THIS RUN / ENTER FITS IT
    call nr_picked
    jc .o
    mov si, sh_s_fits
.o:
    jmp nr_sn
.lk:
    test ah, NE_OPEN
    jnz .pr
    call nr_lock                    ; FIRST BUY / its prerequisite
    mov si, sh_s_fbuy
    call nr_sl
    mov al, [bx + RRCE_PRE]
    call nr_name
    mov ax, dx
    inc ah
    mov cl, TS_VAL
    jmp nr_put
.pr:
    mov [sh_nst2], ah
    mov cl, TS_VAL                  ; the price, CROWNS
    test ah, NE_DEAR
    jz .p1
    mov cl, TS_BAROFF
.p1:
    mov ax, [bx + RRCE_PRICE]
    push bx
    push dx
    mov dl, TS_COIN | SHA_OWN
    call nr_coin
    mov si, sh_s_crowns3
    call nr_sl
    pop dx
    pop bx
    mov ax, dx
    inc ah
    call nr_at
    mov ax, [bx + RRCE_PRICE]       ; NEED 250 MORE / LEAVES 20
    sub ax, [sh_meta + RRMS_PTS]
    mov si, sh_s_needm
    mov cl, TS_VAL
    test byte [sh_nst2], NE_DEAR
    jnz .p2
    neg ax
    mov si, sh_s_leaves
    mov cl, TS_LAB
.p2:
    push ax
    mov al, cl
    call nr_s
    pop ax
    call nr_d
    mov si, sh_s_more
    mov al, TS_VAL
    test byte [sh_nst2], NE_DEAR
    jnz nr_s
    ret

; nr_row - a list row of entry AL at row DH (the page's DL-th): its icon or
; silhouette, its name, its state, its second line (rrnewrun.page_store)
nr_row:
    mov [sh_nrr], dh
    mov [sh_nre], al
    call nr_est
    mov [sh_nrs2], ah
    mov cl, TS_VAL                  ; CL = the icon's attribute (ia)
    test ah, NE_OWN
    jnz .i
    mov cl, TS_LAB
    test ah, NE_DEAR
    jnz .ib
    test ah, NE_OPEN
    jnz .i
.ib:
    mov cl, TS_BAROFF
.i:
    mov bl, al
    xor bh, bh
    mov ah, [nr_cicon + bx]
    xor dl, dl
    cmp byte [sh_npg], NP_SHIPS
    jne .ic
    test byte [sh_nrs2], NE_DEAR
    jz .is
    or cl, SHA_DIM
.is:
    mov al, cl
    mov cx, 0203h                   ; a silhouette: 3 x 2
    call nr_pic
    jmp short .nm
.ic:
    test byte [sh_nrs2], NE_OWN
    jz .ia
    mov cl, TS_CYAN
.ia:
    mov al, cl
    call nr_icon
.nm:
    mov al, [sh_nre]                ; the name: TS_SEL under the cursor
    call nr_name
    mov ah, [sh_nrs2]
    mov cl, TS_SEL
    call nr_iscur
    je .n1
    mov cl, TS_VAL
    test ah, NE_OWN
    jnz .n1
    test ah, NE_DEAR
    jnz .n0
    test ah, NE_OPEN
    jnz .n1
.n0:
    mov cl, TS_LAB
.n1:
    mov ah, [sh_nrr]
    mov al, 3
    call nr_put
    mov ah, [sh_nrr]                ; the state, 5 cells at 16
    mov al, 16
    call nr_at
    mov [sh_nsc], di
    mov ah, [sh_nrs2]
    test ah, NE_OWN
    jz .so
    call nr_tick
    mov si, sh_s_own
    call nr_sn
    jmp short .sl
.so:
    mov al, [sh_nre]
    call nr_ent
    mov ax, [bx + RRCE_PRICE]
    test byte [sh_nrs2], NE_OPEN
    jnz .sp
    mov cl, TS_LAB | SHA_DIM        ; locked: the lock, the price dimmed
    mov dl, TS_LAB | SHA_OWN
    push ax
    call nr_lock
    pop ax
    call nr_d4
    jmp short .sl
.sp:
    mov cl, TS_VAL
    test byte [sh_nrs2], NE_DEAR
    jz .sp1
    mov cl, TS_BAROFF
.sp1:
    mov dl, TS_COIN | SHA_OWN
    call nr_coin
.sl:
    call nr_iscur                   ; under the cursor: TS_SEL, own glyphs kept
    jne .two
    mov si, [sh_nsc]
    mov cx, 5
.sx:
    mov al, [si + NR_COLS]          ; (the attribute: SHA_OWN kept)
    and al, SHA_OWN
    or al, TS_SEL
    mov [si + NR_COLS], al
    inc si
    loop .sx
.two:
    mov ah, [sh_nrr]                ; THE SECOND LINE, at 4
    inc ah
    mov al, 4
    call nr_at
    mov [sh_nl2], di
    mov al, [sh_npg]
    cmp al, NP_SHIPS
    jne .t2
    mov al, [sh_nre]
    call nr_ent
    mov bl, [bx + RRCE_ARG]
    push bx
    call nr_role1
    call nr_sl
    pop bx
    cmp bl, [sh_ncls]
    jne .x
    test byte [sh_nrs2], NE_OWN
    jz .x
    mov cx, [sh_nl2]                ; ...padded to 9, a tick, PICKED
    add cx, 9
    sub cx, di
    mov al, TS_LAB
    call nr_sp
    call nr_tick
    mov si, sh_s_picked
    jmp nr_sn
.t2:
    cmp al, NP_PERKS
    jne .t3
    mov al, [sh_nre]
    call nr_picked
    jnc .t21
    push dx
    call nr_tick                    ; FITTED, SLOT n
    mov si, sh_s_fitted
    call nr_sn
    pop ax
    xor ah, ah
    mov cl, TS_NODE
    jmp nr_d
.t21:
    test byte [sh_nrs2], NE_OWN
    jz .x
    mov si, sh_s_notfit             ; OWNED, NOT FITTED
    jmp nr_sl
.t3:
    test byte [sh_nrs2], NE_OPEN    ; UPGRADES: (lock) its prerequisite
    jnz .x
    call nr_lock
    mov ax, ' ' << 8 | TS_LAB | SHA_DIM
    call nr_c
    mov al, [sh_nre]
    call nr_ent
    mov al, [bx + RRCE_PRE]
    call nr_name
    jmp nr_sd
.x:
    ret

; nr_iscur - ZF=1 when the row's entry (sh_nre) is the one under the cursor.
; Keeps all but flags
nr_iscur:
    push ax
    push bx
    push cx
    call nr_cur
    cmp al, [sh_nre]
    pop cx
    pop bx
    pop ax
    ret

; nr_pilot - rrnewrun.page_pilot: the roster's cards, the chosen one below
nr_pilot:
    xor bx, bx                      ; BL = the pilot
.k:
    push bx
    mov al, 6                       ; c0 = 2 + 6 k
    mul bl
    add al, 2
    mov dl, al
    mov dh, 2
    push dx
    mov al, TS_EDGE
    cmp bl, [sh_ncur]
    jne .e
    mov al, TS_CYAN
.e:
    mov bh, 7
    mov bl, dl
    add bl, 5
    xor si, si
    call nr_box
    pop dx
    pop bx
    push bx
    push dx
    inc dh
    inc dx
    mov al, bl
    call nr_port
    pop dx
    pop bx
    push bx
    push dx
    mov ax, dx                      ; a tick (his pick) or a lock (not met)
    add ax, 0104h
    call nr_at
    mov al, bl
    call nr_met
    jnc .lk
    cmp bl, [sh_npil]
    jne .nm
    mov ax, TG_TICK << 8 | TS_NODE
    jmp short .mk
.lk:
    mov ax, TG_LOCK << 8 | TS_LAB
.mk:
    call nr_own
.nm:
    pop dx
    pop bx
    push bx
    mov ax, dx                      ; the name, centred in the card's 6
    add ah, 6
    call nr_at
    mov cl, TS_SEL
    cmp bl, [sh_ncur]
    je .n1
    mov cl, TS_NAME
    mov al, bl
    call nr_met
    jc .n1
    mov cl, TS_LAB | SHA_DIM
.n1:
    mov al, 6
    mul bl
    add ax, nr_pn6
    xchg si, ax
    mov al, cl
    mov cx, 6
.nc:
    mov ah, [si]
    inc si
    call nr_c
    loop .nc
    pop bx
    inc bx
    cmp bl, RRSHP_PILOTN
    jb .k
    mov dx, 0A00h                   ; THE CHOSEN ONE: the box, the portrait,
    mov bx, 1327h                   ; the name, title, start, the state
    xor si, si
    mov al, TS_EDGE
    call nr_box
    mov al, [sh_ncur]
    mov dx, 0B02h
    call nr_port
    mov bl, [sh_ncur]
    xor bh, bh
    shl bx, 1
    push bx
    mov si, [nr_pname + bx]
    mov ax, 0B06h
    mov cl, TS_NAME
    call nr_put
    pop bx
    push bx
    mov si, [nr_ptitle + bx]
    mov ax, 0C06h
    call nr_putl
    mov si, sh_s_startsw2
    mov ax, 0D06h
    call nr_put
    pop bx
    push bx
    mov si, [nr_pstart + bx]
    call nr_sv
    NRAT 14, 6
    mov al, [sh_ncur]
    call nr_met
    jnc .nl
    cmp al, [sh_npil]
    jne .tk
    call nr_tick
    mov si, sh_s_runpil
    jmp short .st
.tk:
    mov si, sh_s_takepil
.st:
    call nr_sn
    jmp short .sy
.nl:
    call nr_lock
    mov si, sh_s_meet
    call nr_sl
.sy:
    pop bx
    mov si, [nr_pstory + bx]
    call nr_txtb
    mov dx, 1002h
    mov cx, 0300h | TS_VAL
    jmp nr_lines

; =============================================================================
; THE PAGE's rows (sh_pg_nr): the grid's, the heading, the foot
; =============================================================================
; sh_f_ngrid - grid row SHR_I: its 40 cells
sh_f_ngrid:
    mov byte [sh_lgrid], 1          ; (its edges as lines: sh_nedge)
    mov al, [bx + SHR_I]
    mov ah, NR_ROWB
    mul ah
    add ax, sh_grid
    xchg si, ax
    mov cx, NR_COLS / 2
    push si
    rep movsw                       ; (ES = DS, DI -> the line)
    pop si
    add si, NR_COLS
    push di
    add di, SH_LMAX - NR_COLS
    mov cx, NR_COLS / 2
    rep movsw
    pop di
    ret

; sh_nedge - (15.10; the owner, 2026-12-08: "lines are fine, that is what
; these are, should be the same visually") a grid row about to be drawn
; (sh_line, BX's cache [sh_ce]): each run of changed panel-edge cells NH -
; the glyph's row 3 lit across the cell and nothing else - whose old cells
; are blank or NH too, drawn as ONE scanline in the ink (sh_fill) and put
; into the cache as drawn, so the runs that follow skip them. A cell that
; held anything else keeps the glyph path (its old pixels go with it).
; Clobbers AX BX CX DX SI DI
sh_nedge:
    xor si, si
.l:
    cmp si, NR_COLS
    jae .x
    call .ok
    jc .r
    inc si
    jmp short .l
.r:
    mov dx, si                      ; DX = the run's first cell, AL its
    mov al, [sh_la + si]            ; attribute
.e:
    inc si
    cmp si, NR_COLS
    jae .f
    cmp al, [sh_la + si]
    jne .f
    call .ok
    jc .e
.f:
    push si
    push ax
    mov cx, si                      ; the cache holds them now
    sub cx, dx
    mov bx, [sh_cb]
    mov di, dx
.c:
    mov byte [bx + SHB_C + di], TG_NH
    mov [bx + SHB_A + di], al
    inc di
    loop .c
    call sh_fink
    pop ax
    pop si
    push si
    mov bx, si                      ; BX = cells, at the row's scale
    sub bx, dx
    mov al, [sh_lsc]
    mul bl
    xchg bx, ax
    mov al, [sh_lsc]
    mul dl
    add ax, [sh_lx]
    xchg dx, ax                     ; DX = the first card cell
    mov ax, [sh_ly]
    add ax, 3                       ; (the glyph's row 3: a scanline a row
    mov cx, 1                       ; at every grid's scale down, TALL too)
    call sh_fill
    xor al, al                      ; (sh_fill's ground black again)
    call sh_fground
    pop si
    jmp short .l
.x:
    ret
.ok:                                ; CF=1: cell SI is an NH to draw - new
    push ax                         ; NH, changed, and the old a blank or NH
    push bx
    mov bx, [sh_cb]
    cmp byte [sh_lc + si], TG_NH
    jne .n
    mov al, [sh_la + si]
    test al, SHA_OWN
    jz .n
    mov ah, [bx + SHB_C + si]
    cmp ah, TG_NH
    jne .b
    test byte [bx + SHB_A + si], SHA_OWN
    jz .n
    cmp al, [bx + SHB_A + si]
    je .n                           ; (unchanged)
    jmp short .y
.b:
    cmp ah, ' '
    jne .n
    cmp byte [bx + SHB_A + si], 0
    jne .n
.y:
    stc
    jmp short .z
.n:
    clc
.z:
    pop bx
    pop ax
    ret

; sh_f_nhead - the hub's heading where the title's is: NEW RUN, a crown each
; side (none on the other pages)
sh_f_nhead:
    cmp byte [sh_npg], NP_HUB
    jne .x
    mov si, sh_s_newrun
    jmp sh_f_ttl.s                  ; (between the title's crowns)
.x:
    ret

; sh_f_nfoot - the FOOT BAR: GENERATING..., or the page's keys (rrnewrun's
; foot), centred as the title's (sh_f_thint)
sh_f_nfoot:
    mov si, sh_s_tgen
    cmp byte [sh_ngen], 0
    jne .go
    push di
    mov di, sh_nfb
    call nr_foot
    pop di
    mov si, sh_nfb
.go:
    jmp sh_f_thint.go

; nr_foot - the page's keys into DS:DI, NUL-ended
nr_foot:
    mov al, [sh_npg]
    cmp al, NP_HUB
    jne .pg
    mov si, sh_s_fhubx              ; (one foot: S STARTS is gone, 19.12.2)
    jmp nr_bcpy
.pg:
    cmp byte [sh_nask], 0
    je .k
    mov si, sh_s_fbuyq              ; |ENTER| BUY CORSAIR FOR 400  |ESC| NO
    call nr_bcpy
    mov al, [sh_nent]
    call nr_name
    call nr_bcpy
    mov si, sh_s_ffor
    call nr_bcpy
    mov al, [sh_nent]
    call nr_ent
    mov ax, [bx + RRCE_PRICE]
    call nr_bdec
    mov si, sh_s_fno
    jmp nr_bcpy
.k:
    cmp al, NP_PILOT
    jne .l
    mov si, sh_s_fpil
    call nr_bcpy
    jmp short .on
.l:
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov si, [nr_fkeys + bx]         ; |^V| SHIP  |ENTER|
    call nr_bcpy
    mov al, [sh_nent]
    call nr_est
    xor bx, bx
    test ah, NE_OWN
    jz .v
    mov bl, [sh_npg]                ; TAKE / FIT; BUY
    inc bx
.v:
    shl bx, 1
    mov si, [nr_fverb + bx]
    call nr_bcpy
.on:
    mov si, sh_s_fhubk              ; |TAB| HUB / |TAB| ON
    cmp byte [sh_npg], NP_PERKS
    je .o
    cmp byte [sh_nseq], 0
    je .o
    mov si, sh_s_fonk
.o:
    call nr_bcpy
    mov si, sh_s_fback
    jmp nr_bcpy
nr_fkeys:   dw sh_s_fship, 0, sh_s_fitem, sh_s_fperk
nr_fverb:   dw sh_s_vbuy, sh_s_vtake, 0, sh_s_vbuy, sh_s_vfit

; --- the pages' words (rrnewrun.py's, as it writes them) ---------------------
sh_s_strip: db 'SHIPS', 0, 'PILOT', 0, 'UPGRADES', 0, 'PERKS', 0
sh_s_perks: db 'PERKS', 0
sh_s_owned: db 'SHIPS OWNED ', 0
sh_s_of:    db ' OF ', 0
sh_s_nowned: db ' NOT '
sh_s_owned2: db 'OWNED', 0    ; (size pass: the tail a word of its own too)
sh_s_startsw: db 'STARTS WITH', 0
sh_s_startsw2: db 'STARTS WITH ', 0
sh_s_lastp: db 'LAST RUN PAID ', 0
sh_s_jtank: db 'JUMP TANK      ', 0
sh_s_pslots: db 'PERK SLOTS     ', 0
sh_s_canbuy: db 'YOU CAN BUY ', 0
sh_s_nobuy: db 'NOTHING TO BUY YET', 0
sh_s_seed:  db 'SEED ', 0
sh_s_start0: db '  START RUN   ', 0
sh_s_start1: db '< START RUN > ', 0
sh_s_debug: db 'DEBUG', 0
sh_s_empty: db 'EMPTY '
sh_s_slotn:
sh_s_slot: db 'SLOT ', 0    ; (size pass: the tail a word of its own too)
sh_s_locked: db ' LOCKED', 0
sh_s_upgs: db ' '
sh_s_upg: db 'UPGRADES', 0    ; (size pass: the tail a word of its own too)
sh_s_upgrade: db 'UPGRADE', 0
sh_s_perk:  db 'PERK', 0
sh_s_thisslot: db 'THIS SLOT HAS', 0
sh_s_jtank2: db 'JUMP TANK  ', 0
sh_s_pslot2: db 'PERK SLOTS ', 0
sh_s_purse: db 'PURSE      ', 0
sh_s_yes:   db 'YES', 0
sh_s_fitting: db 'FITTING  ', 0
sh_s_runship: db "THIS RUN'S SHIP", 0
sh_s_takes: db 'ENTER TAKES IT', 0
sh_s_fitrun: db 'FITTED THIS RUN', 0
sh_s_fits:  db 'ENTER FITS IT', 0
sh_s_fbuy:  db ' FIRST BUY', 0
sh_s_more:  db ' MORE', 0
sh_s_leaves: db 'LEAVES ', 0
sh_s_own:   db ' OWN', 0
sh_s_picked: db ' PICKED', 0
sh_s_fitted: db ' FITTED, SLOT ', 0
sh_s_notfit: db 'OWNED, NOT FITTED', 0
sh_s_runpil: db " THIS RUN'S PILOT", 0
sh_s_takepil: db 'ENTER TAKES THIS '
sh_s_pilot: db 'PILOT', 0    ; (size pass: the tail a word of its own too)
sh_s_meet:  db ' MEET THEM IN A RUN', 0
sh_s_newrun: db 'NEW RUN', 0
sh_s_nown:  db 'ALREADY OWNED', 0  ; the messages (rrnewrun.press)
sh_s_nfb:   db 'FIRST BUY ', 0
sh_s_need:
sh_s_needm: db 'NEED ', 0    ; (size pass: the tail a word of its own too)
sh_s_morec: db ' MORE CROWNS', 0
sh_s_bought: db ' BOUGHT. ', 0
sh_s_cleft: db ' CROWNS LEFT', 0
sh_s_nfree: db 'NO FREE PERK SLOT', 0
sh_s_nfu: db 'NO SLOT FITS IT '    ; (no free slot, or none that takes it: 19.4.1)
sh_s_nfu2: db 'ON ', 0    ; (size pass: the tail a word of its own too)
sh_s_nfu1:  db 'NO SLOT FITS IT', 0      ; takes it: a PANNIER's room,
sh_s_buythe: db 'BUY THE ', 0      ; START RUN's reasons (can_start)
sh_s_orpick: db ' OR PICK AN OWNED '
sh_s_ship: db 'SHIP', 0    ; (size pass: the tail a word of its own too)
sh_s_nsign: db ' HAS NOT SIGNED ON', 0
sh_s_moreps: db 'MORE PERKS THAN PERK SLOTS', 0
sh_s_fhubx: db '|ARROWS| MOVE  |ENTER| OPEN'    ; the foot bars
sh_s_fback: db '  |ESC| BACK', 0    ; (size pass: the tail a word of its own too)
sh_s_fbuyq: db '|ENTER| BUY ', 0
sh_s_ffor:  db ' FOR ', 0
sh_s_fno: db '  |ESC| '
sh_s_no: db 'NO', 0    ; (size pass: the tail a word of its own too)
sh_s_fpil: db '|< >| PILOT  |ENTER| '
sh_s_vtake: db 'TAKE  ', 0    ; (size pass: the tail a word of its own too)
sh_s_fship: db '|^V| SHIP  |ENTER| ', 0
sh_s_fitem: db '|^V| ITEM  |ENTER| ', 0
sh_s_fperk: db '|^V| PERK  |ENTER| ', 0
sh_s_vbuy:  db 'BUY  ', 0
sh_s_vfit:  db 'FIT  ', 0
sh_s_fhubk: db '|TAB| HUB', 0
sh_s_fonk:  db '|TAB| ON', 0
