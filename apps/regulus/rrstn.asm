; =============================================================================
; os8088 - apps/regulus/rrstn.asm - REGULUS RUN's STATION module (slot M4)
;
; THE VIEW SCREENS of REGULUS-SPEC 19.14 (Wave H4): the INVENTORY (mode HOLD:
; I in a system, out of contact) and the STATION screen (mode STATION, docked)
; drawn INSIDE the cockpit's viewscreen, the cockpit kept round it - the
; owner's layout A ("it lets us redraw less to get in/out of the screen").
;
;   INIT    nothing on the screen yet: the first FRAME of a mode draws it
;   FRAME   a mode entered (or a new geometry): the screen drawn ONCE, page 0,
;           copied to page 1 on a two-page mode; then the keys, each redrawing
;           only what it changed (two cells and the detail line for a cursor
;           move; a field for a value), every pixel written once
;
; The data are GENERATED (rrstn.inc, tools/rrship.py stn): the item table,
; the parts, a record a class with its two outlines (rrshipart.py's art, the
; cell lattice and the hull's polygons per screen form) - the class count is
; the table's, never a number here. The texts are rrship.py's (inv_panel,
; inv_cell, inv_detail, stn_panel, ...: NORMATIVE), held to this by
; tests/unit/t_regulus_stn.py under unicorn.
;
; WHAT IT READS: the RUN block's head at RRST_RUN and its v3 fields at RRST_RUN3
; (rrabi.inc's staging, until Wave H1's RUN_V 3 - then RRST_RUN3 is RRST_RUN).
; WHAT IT WRITES: the ship record's hull, breaches and the credits (REPAIR,
; SELL), the hold and a loot record (an EJECT's request), the link's RRSL_POD.
;
; THE DRAWING is STN's own (st_blit, st_tput): neither SHL's row putter
; (rrshlpg.inc, which reads SHL's layout and bss) nor SCR's (rrnavp.inc's
; nv_put, which reads NAV's layouts and flow) assembles outside its module.
; It follows the same idea (REGULUS-SPEC 15.8): a text row is a CACHE of
; what the card shows, and a redraw draws only the cells that changed, as
; runs of one attribute, each pixel once.
;
; DS = this module throughout; ES the card or a shared segment as each
; routine says. The five rules (REGULUS-SPEC 3): no kernel call, no call to
; another module, nothing through CS, no banked segment.
; =============================================================================
    cpu 8086
%include "rrabi.inc"
%include "rrsimeq.inc"          ; (FSS_*, and FS_PNAMES: the classes' names)

ST_VER      equ 0x0100
%ifndef ST_TOTALS               ; THE TOTALS on the panel (the owner,
ST_TOTALS   equ 1               ; 2026-12-07): CGO and CREDITS shown until the
%endif                          ; cockpit's top strip shows them always; that
                                ; wave assembles with ST_TOTALS 0 and the three
                                ; rows show HULL, FIX (the full repair's price)
                                ; and DRV (the drive's escape) instead
%define G(x) (rr_ctx + RRC_GEOM + (x))

    RR_MODULE RRM_STN, RRS_M4
        RR_VERB st_init         ; 0 INIT
        RR_VERB st_exit         ; 1 EXIT
        RR_VERB st_info         ; 2 INFO
        RR_VERB st_self         ; 3 SELFTEST
        RR_VERB st_tick         ; 4 RRV_M_TICK (no row ticks STN)
        RR_VERB st_frame        ; 5 RRV_M_FRAME
    RR_VERBS_END

st_info:
    mov ax, ST_VER
st_self:
st_tick:
st_exit:
    clc
    retf
st_init:
    mov bx, 'ST'
    RR_SVC RRSV_TRACE
    mov byte [st_lmode], 0FFh   ; (no screen drawn yet)
    clc
    retf

; --- the roles' colours, by format (Hercules 0/0FFh, CGA 2-bit, mode 0Dh) ----
R_BG    equ 0
R_LAB   equ 1
R_VAL   equ 2
R_HULL  equ 3
R_FRM   equ 4
R_WARN  equ 5
R_MSN   equ 6
R_HOT   equ 7
R_DMG   equ 8
R_GREY  equ 9
A_GREY  equ 80h                 ; an attribute's grey flag (ink | paper << 4)
st_col1:    db 0, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh
st_col2:    db 0, 1, 3, 1, 1, 2, 2, 3, 2, 1
st_col4:    db 0, 13, 15, 5, 13, 8, 10, 9, 8, 2
st_hpat:    db 0AAh, 0, 0AAh, 055h, 0FFh, 0FFh  ; the hull's rows: 1bpp's 25%
                                ; dots, CGA's checker, mode 0Dh's flat navy
%define ST_E4(n) ((((n) >> 3) & 1) * 0C0h + (((n) >> 2) & 1) * 30h + (((n) >> 1) & 1) * 0Ch + ((n) & 1) * 3)
st_e16:                         ; CGA: a byte's 8 pixels -> two card bytes'
%assign st_v 0                  ; masks (2 bits a pixel), the first in the
%rep 256                        ; low byte
    dw ST_E4(st_v >> 4) | (ST_E4(st_v & 15) << 8)
 %assign st_v st_v + 1
%endrep

; --- the two screen forms (REGULUS-SPEC 19.14), view pixels ------------------
LT_PW   equ 0       ; the panel's cells
LT_PN   equ 2       ; ...its text rows
LT_RX   equ 4       ; the right three quarters: x, width
LT_RW   equ 6
LT_RY1  equ 8       ; ...its rows end (from row 8)
LT_AX   equ 10      ; the grid area: x, y, w, h
LT_AY   equ 12
LT_AW   equ 14
LT_AH   equ 16
LT_DY   equ 18      ; the detail line's row and cells
LT_DN   equ 20
LT_TN   equ 22      ; the title's cells
LT_MX   equ 24      ; the cockpit's foot strip (SCR's message slot), view px
LT_MY   equ 26
LT_XM   equ 28      ; an outline's x in half pixels: x 2 (x 4 on Hercules)
LT_OUT  equ 30      ; the class record's outline word
st_lylo:    dw 8, 15, 64, 192, 120, 68, 12, 185, 104, 120, 24, 32, 48, 135, 2, STNC_OUT0
st_lyh:     dw 14, 25, 112, 336, 200, 120, 24, 320, 160, 200, 42, 56, 144, 231, 4, STNC_OUT1

; =============================================================================
; FRAME
; =============================================================================
st_frame:
    mov es, [rr_ctx + RRC_SDS]
    mov bl, [es:RR_DBG_OFF + RRDB_MODE]
    cmp bl, RRMO_HOLD
    je .m
    cmp bl, RRMO_STATION
    jne .x
.m:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .x
    inc word [st_rep]
    mov es, [rr_ctx + RRC_SCENE] ; ASKED TO OPEN (the link's RRSL_HOLD: SCR's
    test byte [es:RRSL + RRSL_HOLD], 7Fh ; I, a dock): a screen afresh, even
    jz .na                      ; if the last mode STN drew was this one
    and byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW
    mov byte [st_lmode], 0FFh
.na:
    mov al, [G(RRG_GEN)]
    cmp bl, [st_lmode]
    jne .op
    cmp al, [st_gen]
    je .k0
.op:
    mov [st_lmode], bl
    mov [st_gen], al
    xor al, al
    cmp bl, RRMO_STATION
    jne .s
    inc ax
.s:
    mov [st_scr], al
    mov byte [st_arm], 0
    mov byte [st_gone], 0
    call st_open
.k0:
    mov byte [st_kany], 0
.k:
    RR_SVC RRSV_KEY
    or ax, ax
    jz .kx
    mov byte [st_kany], 1
    cmp byte [st_arm], 0        ; (a screen opened by a key does not take
    je .k                       ; that key's repeats: armed by a quiet frame)
    cmp byte [st_gone], 0
    jne .k
    inc word [st_rep + 2]
    call st_key
    jmp short .k
.kx:
    cmp byte [st_kany], 0
    jne .x
    mov byte [st_arm], 1
.x:
    clc
    retf

; st_open - the screen entered: the run read, the state set, ALL of it drawn
; on page 0 and copied to page 1
st_open:
    call st_geo
    call st_run
    xor ax, ax
    mov [st_tab], al
    mov [st_ask], al
    mov [st_foc], al
    mov byte [st_sel], 1        ; (the station: SELL, the first live entry)
    call st_first
    mov [st_cur], al
    push ds
    pop es
    mov di, st_cache            ; every row's cache: nothing shown
    mov cx, ST_CACHE / 2
    mov ax, 0FFFFh
    cld
    rep stosw
    call st_copyall.z           ; (nothing dirty yet)
    xor al, al                  ; THE FOOT STRIP's pixels saved, to put back
    call st_fxfer               ; at the close (the cockpit's own: CKPT)
    call st_title
    call st_panel
    call st_right
    call st_detail
    call st_foot
    jmp st_copyall

; st_close - back to the flight, with NO MODE SET (the rows are CKPT: the
; cockpit stands): the link's RRSLH_VIEW tells R3D to make its view afresh
; (r3_nvdoor: a paged card's two views black and drawn whole); on a card of
; one page R3D composes and copies only what it draws, so the view is put
; black here first (st_vclear)
st_close:
    mov byte [st_gone], 1
    mov byte [st_lmode], 0FFh   ; (the next entry is a screen afresh)
    cmp word [st_pg1], 0
    jne .p
    call st_vclear
.p:
    mov al, 1                   ; the foot strip as the cockpit had it
    call st_fxfer
    mov bx, [st_ly]             ; (page 1 too)
    mov ax, [bx + LT_MY]
    add ax, [st_vy]
    mov bp, 8
    mov cx, [bx + LT_MX]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    add cx, [st_vxc]
    mov dx, 20
    cmp word [st_pg1], 0
    je .f
    call st_rcopy
.f:
    mov es, [rr_ctx + RRC_SCENE]
    or byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW
    mov al, RRMO_SYSTEM
    RR_SVC RRSV_MODEREQ
    ret

; st_fxfer - THE FOOT STRIP (SCR's message slot, 20 cells x 8 rows, outside
; the view) between page 0 and st_fsv: AL 0 saved, 1 put back. Mode 0Dh a
; plane at a time (the read map; the map mask)
st_fxfer:
    mov [st_t0], al
    mov bx, [st_ly]
    mov ax, [bx + LT_MY]
    add ax, [st_vy]
    push ax
    call st_crow
    pop ax
    mov cx, [bx + LT_MX]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    add cx, [st_vxc]
    mov dx, 20                  ; bytes a row: 20 (1bpp, a plane), 40 (CGA)
    cmp byte [st_cpb], 1
    je .o
    shl cx, 1
    shl dx, 1
.o:
    add di, cx
    mov [st_t1], di             ; the first row's card offset
    and ax, [st_bmask]
    mov [st_t2], ax             ; its bank
    mov si, st_fsv
    mov cx, 1                   ; planes
    cmp byte [st_fmt], RRF_PLANAR16
    jne .pl
    mov cl, 4
.pl:
    push cx
    cmp byte [st_fmt], RRF_PLANAR16
    jne .p1
    push dx
    mov ah, cl                  ; the plane CL - 1: read map, map mask
    dec ah
    mov al, 4
    mov dx, 3CEh
    out dx, ax
    mov al, 1
    xchg cl, ah
    shl al, cl
    xchg cl, ah
    mov ah, al
    mov al, 2
    mov dx, 3C4h
    out dx, ax
    pop dx
.p1:
    mov di, [st_t1]
    mov bx, [st_bmask]
    sub bx, [st_t2]
    mov bp, 8
.r:
    push di
    mov cx, dx
    push ds
    cmp byte [st_t0], 0
    jne .put
    push ds                     ; saved: card -> st_fsv
    pop es
    xchg si, di
    mov ds, [st_pg0]
    cld
    rep movsb
    pop ds
    xchg si, di
    jmp short .nx
.put:
    mov es, [st_pg0]            ; put back: st_fsv -> card
    cld
    rep movsb
    pop ds
.nx:
    pop di
    add di, 2000h
    dec bx
    jns .nb
    add di, [st_pwrap]
    mov bx, [st_bmask]
.nb:
    dec bp
    jnz .r
    pop cx
    loop .pl
    cmp byte [st_fmt], RRF_PLANAR16
    jne .x
    mov dx, 3C4h                ; at rest: every plane, read map 0
    mov ax, 0F02h
    out dx, ax
    mov dx, 3CEh
    mov ax, 0004h
    out dx, ax
.x:
    ret

; st_vclear - the view black on page 0, a row a REP STOSW (the card's zero
; is every format's black: 1bpp and CGA; a one-page card only)
st_vclear:
    mov ax, [st_vy]
    push ax
    call st_crow
    pop ax
    mov bx, [st_vxc]
    cmp byte [st_cpb], 1
    je .o
    shl bx, 1
.o:
    add di, bx
    and ax, [st_bmask]
    mov bx, [st_bmask]
    sub bx, ax
    mov dx, [G(RRG_VW)]         ; the view's card bytes a row, in words
    mov cl, 4                   ; (1bpp: / 16; CGA: / 8)
    cmp byte [st_cpb], 1
    je .w
    dec cx
.w:
    shr dx, cl
    mov bp, [G(RRG_VH)]
    mov es, [st_pg0]
    xor ax, ax
    cld
    RR_SNDPOLL
.r:
    push di
    mov cx, dx
    rep stosw
    pop di
    add di, 2000h
    dec bx
    jns .nb
    add di, [st_pwrap]
    mov bx, [st_bmask]
.nb:
    dec bp
    jnz .r
    ret

; =============================================================================
; THE KEYS
; =============================================================================
K_UP    equ 48h
K_DN    equ 50h
K_LT    equ 4Bh
K_RT    equ 4Dh
; st_key - AX = a key (int 16h's)
st_key:
    cmp byte [st_ask], 0        ; an eject's question is modal
    je .n
    jmp st_kask
.n:
    cmp byte [st_scr], 0
    je st_kinv
    jmp st_kstn

; st_arrow - AX = a key -> AL = 'u', 'd', 'l', 'r' or 0
st_arrow:
    or al, al
    jz .a
    cmp al, 0E0h
    jne .no
.a:
    mov al, 'u'
    cmp ah, K_UP
    je .x
    mov al, 'd'
    cmp ah, K_DN
    je .x
    mov al, 'l'
    cmp ah, K_LT
    je .x
    mov al, 'r'
    cmp ah, K_RT
    je .x
.no:
    xor al, al
.x:
    ret

; the inventory's keys: arrows, E, Tab, I and Esc
st_kinv:
    cmp al, 27
    je .cl
    push ax
    and al, 0DFh
    cmp al, 'I'
    pop ax
    je .cl
    cmp al, 9
    jne .nt
    mov al, [st_tab]            ; TAB: the next tab, the right part anew
    inc ax
    cmp al, 3
    jb .t
    xor al, al
.t:
    mov [st_tab], al
    call st_title
    call st_right
    call st_detail
    jmp st_copyall
.nt:
    cmp byte [st_tab], 0
    jne .x
    push ax
    and al, 0DFh
    cmp al, 'E'
    pop ax
    je .ej
    call st_arrow
    or al, al
    jz .x
    jmp st_move
.ej:
    call st_cellget             ; E: the cursor's stack, if it has one
    jc .x
    or al, al
    jz .x
    mov byte [st_ask], 1
    call st_detail
    jmp st_copyd
.cl:
    jmp st_close
.x:
    ret

; st_kask - the eject's question: Y answers (and the second for mission
; cargo and the pilot's own effects), anything else takes it back
st_kask:
    and al, 0DFh
    cmp al, 'Y'
    jne .no
    cmp byte [st_ask], 2
    je .go
    call st_cellget
    mov bl, al
    call st_iflags
    test al, ITF_MISSION | ITF_KEEP
    jz .go
    mov byte [st_ask], 2
    call st_detail
    jmp st_copyd
.go:
    mov byte [st_ask], 0
    jmp st_eject
.no:
    mov byte [st_ask], 0
    call st_detail
    jmp st_copyd

; st_move - AL = an arrow: the cursor to the next cell that way (rrship
; inv_step); the two cells and the detail line redrawn
st_move:
    mov ah, [st_cur]
    call st_step
    cmp al, [st_cur]
    je .x
    xchg al, [st_cur]
    call st_cell                ; the old cell, plain
    mov al, [st_cur]
    call st_cell                ; the new, the cursor's
    call st_detail
    cmp byte [st_scr], 0
    je .c
    mov al, 11                  ; (SELL: NEW is the sale's)
    call st_pline1
.c:
    jmp st_copyall
.x:
    ret

; st_step - AH = a cell, AL = 'u' 'd' 'l' 'r' -> AL = the next cell that
; way over the class's mask (rrship.inv_step), AH if none
st_step:
    mov bl, ah
    and bl, 7                   ; BL = the column, BH = the row
    mov bh, ah
    shr bh, 1
    shr bh, 1
    shr bh, 1
    cmp al, 'l'
    je .h
    cmp al, 'r'
    jne .v
.h:
    mov dl, -1
    cmp al, 'l'
    je .h1
    mov dl, 1
.h1:
    mov cl, bl
.h2:
    add cl, dl
    cmp cl, 8
    jae .none                   ; (0FFh too)
    mov al, bh
    shl al, 1
    shl al, 1
    shl al, 1
    add al, cl
    call st_inmask
    jnc .h2
    ret
.v:
    mov dl, -1
    cmp al, 'u'
    je .v1
    mov dl, 1
.v1:
    mov ch, bh
.v2:
    add ch, dl
    cmp ch, 4
    jae .none
    mov dh, 0FFh                ; the nearest column of that row (the left
    xor cl, cl                  ; on a tie): DH its distance, [st_t0] it
.v3:
    mov al, ch
    shl al, 1
    shl al, 1
    shl al, 1
    add al, cl
    call st_inmask
    jnc .v4
    mov al, cl
    sub al, bl
    jns .v5
    neg al
.v5:
    cmp al, dh
    jae .v4
    mov dh, al
    mov [st_t0], cl
.v4:
    inc cl
    cmp cl, 8
    jb .v3
    cmp dh, 0FFh
    je .v2
    mov al, ch
    shl al, 1
    shl al, 1
    shl al, 1
    add al, [st_t0]
    ret
.none:
    mov al, ah
    ret

; st_inmask - AL = a cell -> CF=1 in the class's mask. Keeps every register
st_inmask:
    push ax
    push bx
    push cx
    mov cl, al
    mov ax, [st_mask]
    mov bx, [st_mask + 2]
    cmp cl, 16
    jb .l
    mov ax, bx
    sub cl, 16
.l:
    shr ax, cl
    shr ax, 1                   ; (bit 0 into CF)
    pop cx
    pop bx
    pop ax
    ret

; st_first -> AL = the first cell of the mask (where the cursor starts)
st_first:
    xor al, al
.l:
    call st_inmask
    jc .x
    inc al
    cmp al, 32
    jb .l
    xor al, al
.x:
    ret

; the station's keys: the menu, or (SELL) the cells
st_kstn:
    cmp byte [st_foc], 0
    je .menu
    cmp al, 27                  ; the cells: Esc back to the menu
    jne .c1
    mov byte [st_foc], 0
    mov al, [st_cur]
    call st_cell
    jmp short .redo
.c1:
    cmp al, 0Dh
    jne .c2
    jmp st_sell
.c2:
    call st_arrow
    or al, al
    jz .x
    jmp st_move
.menu:
    cmp al, 27
    je .leave
    cmp al, 0Dh
    je .ent
    call st_arrow
    mov ah, [st_sel]
    cmp al, 'u'
    jne .d
    or ah, ah
    jz .x
    dec ah
    jmp short .mv
.d:
    cmp al, 'd'
    jne .x
    cmp ah, 6
    jae .x
    inc ah
.mv:
    mov al, ah
    xchg al, [st_sel]
    call st_pline1              ; the old entry plain, the new selected,
    mov al, [st_sel]            ; NEW and the detail line
    call st_pline1
.redo:
    mov al, 11
    call st_pline1
    call st_detail
    call st_foot
    jmp st_copyall
.ent:
    mov al, [st_sel]
    cmp al, 1                   ; SELL: the cells
    jne .e2
    mov byte [st_foc], 1
    mov al, [st_cur]
    call st_cell
    jmp short .redo
.e2:
    cmp al, 2
    jne .e6
    jmp st_repair
.e6:
    cmp al, 6
    jne .x                      ; (greyed: its reason is the detail line)
.leave:
    jmp st_close
.x:
    ret

; =============================================================================
; THE RUN BLOCK'S FIELDS (STATE: RRST_RUN's head, RRST_RUN3's v3 fields)
; =============================================================================
SHIP    equ RRST_RUN3 + RRR3_SHIP

; st_run - the class's record and mask, its outline's place in this form
st_run:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SHIP + RRS3_CLASS]
    cmp al, STN_NCLASS
    jb .c
    xor al, al                  ; (a class no table knows: the first's view)
.c:
    mov [st_ci], al
    push ax                     ; ITS NAME (FS_PNAMES, 7 a class, padded):
    mov ah, 7                   ; st_nmb, trimmed
    mul ah
    add ax, st_pnames
    mov si, ax
    mov di, st_nmb
    mov cx, 7
.n:
    lodsb
    mov [di], al
    inc di
    cmp al, ' '
    je .n1
    mov bx, di                  ; (past the last letter)
.n1:
    loop .n
    mov byte [bx], 0
    pop ax
    mov ah, STNC_SIZE
    mul ah
    add ax, stn_classes
    mov si, ax
    mov [st_cls], si
    mov ax, [si + STNC_MASK]
    mov [st_mask], ax
    mov ax, [si + STNC_MASK + 2]
    mov [st_mask + 2], ax
    mov bx, [st_ly]
    mov bx, [bx + LT_OUT]
    mov si, [si + bx]           ; the outline: gx, gy, pw, ph, npoly, ...
    lodsb
    xor ah, ah
    mov bx, [st_ly]
    cmp word [bx + LT_XM], 2
    je .g
    shl ax, 1                   ; (Hercules: x halved in the table)
.g:
    mov [st_gx], ax
    xor ah, ah
    lodsb
    mov [st_gy], ax
    lodsb
    mov [st_pw], ax
    lodsb
    mov [st_ph], ax
    mov [st_poly], si
    push ds                     ; THE POINTS in half pixels, words (st_pts:
    pop es                      ; dw polygons; each dw points, x, y ...)
    mov di, st_pts
    cld
    lodsb
    xor ah, ah
    stosw
    mov cx, ax
.p:
    jcxz .px
    push cx
    lodsb
    xor ah, ah
    stosw
    mov cx, ax
.q:
    lodsb                       ; x: x 2, or x 4 on Hercules
    xor ah, ah
    shl ax, 1
    cmp word [bx + LT_XM], 2
    je .q1
    shl ax, 1
.q1:
    stosw
    lodsb                       ; y: x 2
    xor ah, ah
    shl ax, 1
    stosw
    loop .q
    pop cx
    loop .p
.px:
    ret

; st_cellget - AL = [st_cur]'s cell: AL = its item, AH = its count; CF=1 a
; breached cell. (DS = ours)
st_cellget:
    mov al, [st_cur]
; st_cellat - AL = a cell -> the same
st_cellat:
    push bx
    push es
    mov es, [rr_ctx + RRC_STATE]
    xor bh, bh
    mov bl, al
    call st_brk
    jc .x
    shl bx, 1
    mov ax, [es:RRST_RUN3 + RRR3_HOLD + bx]
    clc
.x:
    pop es
    pop bx
    ret

; st_brk - BL = a cell, ES = STATE -> CF=1 breached (the ship's hdmg)
st_brk:
    push ax
    push cx
    mov cl, bl
    mov ax, [es:SHIP + RRS3_HDMG]
    cmp cl, 16
    jb .l
    mov ax, [es:SHIP + RRS3_HDMG + 2]
    sub cl, 16
.l:
    shr ax, cl
    shr ax, 1
    pop cx
    pop ax
    ret

; st_item - BL = an item -> SI = its record (stn_items). Keeps BX
st_item:
    push ax
    mov al, bl
    mov ah, STN_ITEMSZ
    mul ah
    add ax, stn_items
    mov si, ax
    pop ax
    ret
st_iflags:                      ; BL = an item -> AL = its flags
    call st_item
    mov al, [si + 15]
    ret

; st_fit - the fitted ship and its load (rrship.fit_view, load_pcts) into
; st_f*: mass, plant, armour, shield, drive, the mounts' kinds; the cargo;
; SPD and TRN as a percentage of unladen
st_fit:
    mov si, [st_cls]
    mov al, [si + STNC_MASS]
    xor ah, ah
    mov [st_fmass], ax
    mov al, [si + STNC_PLANT]
    mov [st_fplant], ax
    mov al, [si + STNC_ARMOUR]
    mov [st_farm], ax
    mov ax, [si + STNC_SHIELD]
    mov [st_fshd], ax
    mov al, [si + STNC_DRIVE]
    mov [st_fdrv], al
    mov ax, [si + STNC_GUN]     ; (GUN, ALT: the mounts' kinds)
    mov [st_fgun], ax
    mov es, [rr_ctx + RRC_STATE]
    xor bx, bx
.p:
    mov al, [es:SHIP + RRS3_PARTS + bx]
    or al, al
    jz .pn
    cmp al, STN_NPART
    jae .pn
    mov ah, STNP_SIZE
    mul ah
    mov si, ax
    add si, stn_parts
    mov al, [si + STNP_MASS]
    xor ah, ah
    add [st_fmass], ax
    mov al, [si + STNP_PLANT]
    add [st_fplant], ax
    mov al, [si + STNP_ARMOUR]
    add [st_farm], ax
    mov al, [si + STNP_SHIELD]
    add [st_fshd], ax
    mov al, [si + STNP_DRIVE]
    or al, al
    jz .pk
    mov [st_fdrv], al
.pk:
    mov al, [si + STNP_KIND]
    or al, al
    jz .pn
    mov [st_fgun + bx], al      ; (slot 0 GUN, 1 ALT: their kinds)
.pn:
    inc bx
    cmp bx, 6
    jb .p
    cmp word [st_farm], STN_ARMMAX
    jbe .a
    mov word [st_farm], STN_ARMMAX
.a:
    xor dx, dx                  ; THE CARGO: count x mass, the hold over
    xor bx, bx
.h:
    mov ax, [es:RRST_RUN3 + RRR3_HOLD + bx]
    or al, al
    jz .hn
    push bx
    mov bl, al
    call st_item
    pop bx
    mov al, [si + 13]
    mul ah
    add dx, ax
.hn:
    add bx, 2
    cmp bx, 64
    jb .h
    mov [st_cargo], dx
    mov cl, STN_LOADSH          ; f = (mass << 8) / (mass + (cargo >> 2))
    shr dx, cl
    mov bx, [st_fmass]
    cmp bx, 255
    jbe .m
    mov bx, 255
.m:
    mov ax, bx
    add bx, dx
    xor dx, dx
    mov dl, ah
    mov ah, al
    xor al, al
    div bx
    cmp ax, STN_FMIN
    jae .f
    mov ax, STN_FMIN
.f:
    mov [st_ff], ax
    mov si, [st_cls]
    mov bx, [si + STNC_SPEED]   ; SPD: (speed x f >> 8) x 100 / speed
    mov ax, bx
    mul word [st_ff]
    mov al, ah
    mov ah, dl
    call .pct
    mov [st_fspd], ax
    mov bl, [si + STNC_TURN]    ; TRN: max(32, turn x f >> 8) x 100 / turn
    xor bh, bh
    mov ax, bx
    mul word [st_ff]
    mov al, ah
    mov ah, dl
    cmp ax, STN_TURNMIN
    jae .t
    mov ax, STN_TURNMIN
.t:
    call .pct
    mov [st_ftrn], ax
    ret
.pct:                           ; AX x 100 / BX
    mov cx, 100
    mul cx
    div bx
    ret

; =============================================================================
; TEXT: a line in st_tb (characters) and st_ta (attributes: ink | paper << 4
; | A_GREY), put through a CACHE of what the card shows - only the cells that
; differ are drawn, as runs of one attribute (REGULUS-SPEC 15.8's idea)
; =============================================================================

; st_tput - AX = view x (a multiple of 8), BX = view y, CX = cells, SI -> its
; cache (2 x CX bytes: characters, attributes), 0 none
st_tput:
    mov [st_lx], ax
    mov [st_ly0], bx
    mov [st_ln], cx
    mov [st_lc], si
    xor bx, bx                  ; BX = the cell
.l:
    cmp bx, [st_ln]
    jae .x
    call .same
    je .nx
    mov dx, bx                  ; a RUN from BX: its cells differ and share
.r:                             ; an attribute
    inc dx
    cmp dx, [st_ln]
    jae .rr
    mov al, [st_ta + bx]
    xchg bx, dx
    cmp al, [st_ta + bx]
    jne .rx
    call .same
    xchg bx, dx
    jne .r
    jmp short .rr
.rx:
    xchg bx, dx
.rr:
    push dx
    call st_run1                ; cells BX .. DX - 1
    pop bx
    jmp short .l
.nx:
    inc bx
    jmp short .l
.x:
    ret
.same:                          ; ZF=1: cell BX is as the card shows it
    mov si, [st_lc]
    or si, si
    jz .ns
    mov al, [st_tb + bx]
    cmp al, [si + bx]
    jne .r1
    add si, [st_ln]
    mov al, [st_ta + bx]
    cmp al, [si + bx]
.r1:
    ret
.ns:
    or si, sp                   ; (ZF=0)
    ret

; st_run1 - cells BX .. DX - 1 of the line: the glyphs into the canvas, the
; run put in its attribute, the cache told
st_run1:
    mov [st_t1], bx
    mov cx, dx
    sub cx, bx                  ; CX = the run's cells
    mov [st_t2], cx
    mov es, [rr_ctx + RRC_TABLES]
    mov byte [st_blk], 1        ; (a run of spaces: put as a fill, no glyph)
    xor bp, bp                  ; BP = the run's cell
.g:
    mov al, [st_tb + bx]
    mov si, [st_lc]             ; (the cache, as we go)
    or si, si
    jz .g1
    mov [si + bx], al
    add si, [st_ln]
    mov ah, [st_ta + bx]
    mov [si + bx], ah
.g1:
    cmp al, ' '
    je .g2
    mov byte [st_blk], 0
.g2:
    cmp al, 96
    jb .u
    sub al, 32
.u:
    sub al, 32
    cmp al, 64
    jb .gl
    mov al, '?' - 32
.gl:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    mov si, ax
    add si, RR_GLYPH_OFF
    lea di, [st_cv + bp]
    mov cx, 8
    mov dl, [st_ta + bx]
.gr:
    mov al, [es:si]
    inc si
    test dl, A_GREY             ; (greyed: a checker of it, but on mode 0Dh,
    jz .gp                      ; which has a grey)
    cmp byte [st_fmt], RRF_PLANAR16
    je .gp
    mov ah, 0AAh
    test cl, 1
    jz .gk
    mov ah, 055h
.gk:
    and al, ah
.gp:
    mov [di], al
    add di, [st_t2]
    loop .gr
    inc bx
    inc bp
    cmp bp, [st_t2]
    jb .g
    mov bx, [st_t1]             ; the put
    mov al, [st_ta + bx]
    mov ah, al
    and al, 0Fh
    mov [st_ink], al
    mov cl, 4
    shr ah, cl
    and ah, 7
    mov [st_pap], ah
    mov cl, 3
    shl bx, cl
    add bx, [st_lx]
    mov [st_bx], bx
    mov ax, [st_ly0]
    mov [st_by], ax
    mov ax, [st_t2]
    mov [st_bss], ax
    shl ax, cl
    mov [st_bw], ax
    mov word [st_bh], 8
    mov word [st_bsrc], st_cv
    cmp byte [st_blk], 0        ; SPACES: the paper, a solid put (pattern
    je .b                       ; rows; the ink the paper)
    mov al, [st_pap]
    mov [st_ink], al
    mov word [st_bss], 0
    mov word [st_bsrc], st_pful
.b:
    jmp st_blit

; st_tclr - st_tb CX spaces in attribute AL
st_tclr:
    push ds
    pop es
    mov di, st_ta
    push cx
    cld
    rep stosb
    pop cx
    mov di, st_tb
    mov al, ' '
    rep stosb
    ret

; st_tat - DS:SI a NUL-ended string into st_tb at cell DI (to CX at most),
; attribute AL -> DI past it
st_tat:
.l:
    cmp di, cx
    jae .x
    mov ah, [si]
    or ah, ah
    jz .x
    mov [st_tb + di], ah
    mov [st_ta + di], al
    inc si
    inc di
    jmp short .l
.x:
    ret

; st_slen - DS:SI -> CX = its length
st_slen:
    xor cx, cx
.l:
    mov bx, si
    add bx, cx
    cmp byte [bx], 0
    je .x
    inc cx
    jmp short .l
.x:
    ret

; st_d32 - DX:AX unsigned -> st_nb, its digits NUL-ended. SI -> them
st_d32:
    mov di, st_nb + 11
    mov byte [di], 0
    mov cx, 10
.l:
    push ax
    mov ax, dx
    xor dx, dx
    div cx
    mov bx, ax
    pop ax
    div cx
    add dl, '0'
    dec di
    mov [di], dl
    mov dx, bx
    or bx, ax
    jnz .l
    mov si, di
    ret
st_d16:                         ; AX -> the same
    xor dx, dx
    jmp st_d32

; =============================================================================
; THE PANEL (the left quarter): the ship status panel in flight, the menu
; docked - a line a text row, each its own field
; =============================================================================
AT_LAB  equ R_LAB | (R_BG << 4)
AT_VAL  equ R_VAL | (R_BG << 4)
AT_WARN equ R_WARN | (R_BG << 4)
AT_INV  equ R_BG | (R_VAL << 4)
AT_SEL  equ R_BG | (R_HOT << 4)
AT_TTL  equ R_BG | (R_LAB << 4)

; st_panel - every line
st_panel:
    xor al, al
.l:
    push ax
    call st_pline1
    pop ax
    inc al
    mov bx, [st_ly]
    cmp al, [bx + LT_PN]
    jb .l
    ret

; st_pline1 - AL = a panel line: made and put through its cache
st_pline1:
    push ax
    mov bx, [st_ly]
    mov cx, [bx + LT_PW]
    mov al, AT_VAL
    call st_tclr
    mov word [st_lab], st_s0    ; a line: a label, a value right-aligned (or
    mov word [st_val], st_s0    ; left, st_lalign), its value's attribute
    mov byte [st_lalg], 0
    mov byte [st_vat], AT_VAL
    mov byte [st_inv], 0FFh
    mov byte [st_latt], AT_LAB
    pop ax
    push ax
    mov bl, al
    xor bh, bh
    shl bx, 1
    cmp byte [st_scr], 0
    jne .stn
    cmp bl, 15 * 2
    jae .put
    call [st_fl + bx]
    jmp short .put
.stn:
    cmp bl, 15 * 2
    jae .put
    call [st_sl + bx]
.put:
    call st_compose
    pop ax
    xor ah, ah
    mov bx, [st_ly]
    mov cx, [bx + LT_PW]
    push ax
    mov dx, cx
    shl dx, 1
    mul dx
    add ax, st_cpan
    mov si, ax
    pop ax
    mov bx, 8
    mul bx
    add ax, 8
    mov bx, ax
    xor ax, ax
    jmp st_tput

; st_compose - [st_lab] and [st_val] into st_tb/st_ta, the panel's width
st_compose:
    mov bx, [st_ly]
    mov cx, [bx + LT_PW]
    mov si, [st_lab]
    xor di, di
    mov al, [st_latt]
    call st_tat
    cmp byte [st_lalg], 0
    jne .v
    push di
    mov si, [st_val]
    push cx
    call st_slen
    mov ax, cx
    pop cx
    pop di
    mov di, cx
    sub di, ax
.v:
    mov si, [st_val]
    mov al, [st_vat]
    call st_tat
    mov bl, [st_inv]
    cmp bl, 0FFh
    je .s
    xor bh, bh
    mov byte [st_ta + bx], AT_INV
.s:
    mov al, [st_latt]            ; a SELECTED menu line: the whole line
    and al, 7Fh
    cmp al, AT_SEL
    jne .x
    mov al, [st_latt]
    push ds
    pop es
    mov di, st_ta
    cld
    rep stosb
.x:
    ret

; the flight's lines (rrship.inv_panel): the class, its role, ARM, PWR,
; GUN, ALT, SPD, TRN, CGO, CREDITS and the bank, RUN, JUMPS, KILLS
st_fl:  dw st_f0, st_f1, st_f2, st_f3, st_f4, st_f5, st_f6, st_f7
%if ST_TOTALS
        dw st_f8, st_f9, st_f10, st_f11, st_f12, st_f13, st_f14
%else
        dw st_g8, st_g9, st_g10, st_f11, st_f12, st_f13, st_f14
st_g8:                          ; HULL n (the ship's)
    mov word [st_lab], st_s_hull
    mov bx, SHIP + RRS3_HULL
    jmp st_vst
st_g9:                          ; FIX n (the full repair's price, credits)
    mov word [st_lab], st_s_fix
    call st_rcost
    jmp st_d16v
st_g10:                         ; DRV n.nS (the drive's escape)
    mov word [st_lab], st_s_drv
    call st_fit
    mov byte [st_db], 0
    call st_dsec
    mov si, st_db
    mov di, st_vb
.c:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .c
    mov word [st_val], st_vb
    ret
st_s_fix:   db 'FIX', 0
st_s_drv:   db 'DRV', 0
%endif
st_f0:
    mov word [st_val], st_nmb
    mov byte [st_lalg], 1
    ret
st_f1:
    mov ax, [st_cls]
    add ax, STNC_ROLE
    mov [st_lab], ax
    ret
st_f2:
    mov word [st_lab], st_s_arm
    mov es, [rr_ctx + RRC_STATE] ; THE STAT BLOCK's armour (FLT's, the live
    mov al, [es:FS_pstat + FSS_armour] ; one: H2), x 100 / 256
    xor ah, ah
    mov cx, 100
    mul cx
    mov al, ah
    mov ah, dl
    jmp st_vpct
st_f3:
    mov word [st_lab], st_s_pwr
    mov word [st_val], st_s_sbw
    mov es, [rr_ctx + RRC_STATE] ; the block's routing (FLT's: P in flight)
    mov al, [es:FS_proute]
    mov ah, 1                   ; BAL: B, SHD: S, WPN: W
    cmp al, 1
    jne .w
    xor ah, ah
.w:
    cmp al, 2
    jne .s
    mov ah, 2
.s:
    mov bx, [st_ly]
    mov al, [bx + LT_PW]
    sub al, 3
    add al, ah
    mov [st_inv], al
    ret
st_f4:
    mov word [st_lab], st_s_gun
    call st_fit
    mov al, [st_fgun]
    jmp short st_kind
st_f5:
    mov word [st_lab], st_s_alt
    call st_fit
    mov al, [st_fgun + 1]
    cmp al, 3                   ; a missile: MSL and its rounds
    jne st_kind
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SHIP + RRS3_AMMO + 1]
    xor ah, ah
    call st_d16
    mov di, st_vb
    mov word [di], 'MS'
    mov byte [di + 2], 'L'
    add di, 3
    cmp byte [si + 1], 0
    je .c
    mov di, st_vb + 1           ; ten or more: M and the number
.c:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .c
    mov word [st_val], st_vb
    ret
st_kind:                        ; AL = a mount's kind (rrsim WK_*)
    mov bx, st_s_beam
    cmp al, 1
    je .k
    mov bx, st_s_bolt
    cmp al, 2
    je .k
    mov bx, st_s_msl
.k:
    mov [st_val], bx
    ret
st_f6:
    mov word [st_lab], st_s_spd
    call st_fit
    mov ax, [st_fspd]
    jmp short st_warnp
st_f7:
    mov word [st_lab], st_s_trn
    call st_fit
    mov ax, [st_ftrn]
st_warnp:                       ; AX = a percentage: under 100, warning ink
    cmp ax, 100
    jae st_vpct
    mov byte [st_vat], AT_WARN
st_vpct:                        ; AX -> the value 'n%'
    call st_d16
    mov di, st_vb
.c:
    lodsb
    or al, al
    jz .p
    mov [di], al
    inc di
    jmp short .c
.p:
    mov word [di], '%'
    mov word [st_val], st_vb
    ret
st_f8:
    mov word [st_lab], st_s_cgo
    call st_fit
    mov ax, [st_cargo]
    call st_d16
    mov di, st_vb
.c:
    lodsb
    or al, al
    jz .t
    mov [di], al
    inc di
    jmp short .c
.t:
    mov word [di], 'T'
    mov word [st_val], st_vb
    ret
st_f9:
    mov word [st_lab], st_s_cred
    ret
st_f10:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN3 + RRR3_CREDITS]
    mov dx, [es:RRST_RUN3 + RRR3_CREDITS + 2]
st_vnum:                        ; DX:AX -> the value
    call st_d32
    mov [st_val], si
    ret
st_f11:
    mov word [st_lab], st_s_run
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    mov di, st_vb
    mov cx, 4
.h:
    push cx
    mov cl, 4
    rol ax, cl
    pop cx
    mov bl, al
    and bl, 0Fh
    add bl, '0'
    cmp bl, '9'
    jbe .d
    add bl, 7
.d:
    mov [di], bl
    inc di
    loop .h
    mov byte [di], 0
    mov word [st_val], st_vb
    ret
st_f12:
    mov word [st_lab], st_s_jumps
    mov bx, RRST_RUN + RRRN_JUMPS
    jmp short st_vst
st_f13:
    mov word [st_lab], st_s_kills
    mov bx, RRST_RUN + RRRN_KILLS
st_vst:                         ; BX = a word of STATE: the value
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:bx]
    xor dx, dx
    jmp short st_vnum
st_f14:                         ; (blank: HOLD n/m is the title's)
    ret
st_vhold:                       ; the value 'used/usable'
    call st_count
    push dx
    call st_d16
    mov di, st_vb
.c:
    lodsb
    or al, al
    jz .s
    mov [di], al
    inc di
    jmp short .c
.s:
    mov byte [di], '/'
    inc di
    pop ax
    push di
    call st_d16
    pop di
.c2:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .c2
    mov word [st_val], st_vb
    ret

; st_count -> AX = the usable cells holding something, DX = the usable cells
st_count:
    xor cx, cx
    xor dx, dx
    mov es, [rr_ctx + RRC_STATE]
    xor bx, bx
.l:
    mov al, bl
    call st_inmask
    jnc .n
    call st_brk
    jc .n
    inc dx
    push bx
    shl bx, 1
    cmp byte [es:RRST_RUN3 + RRR3_HOLD + bx], 0
    pop bx
    je .n
    inc cx
.n:
    inc bx
    cmp bx, 32
    jb .l
    mov ax, cx
    ret

; the station's lines (rrship.stn_panel): the menu, CR and the bank, NEW and
; the bank after the choice, HULL, BREACH
st_sl:  dw st_m, st_m, st_m, st_m, st_m, st_m, st_m, st_nop
        dw st_s8, st_f10, st_s10, st_s11, st_nop, st_s13, st_s14
st_m:                           ; AL = the entry
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ax, [st_mnames + bx]
    mov [st_lab], ax
    mov ah, AT_LAB
    xor dl, dl
    shr bx, 1
    cmp bl, 1                   ; the greyed four: a fact (STN_WHY)
    je .l
    cmp bl, 2
    je .l
    cmp bl, 6
    je .l
    mov ah, R_GREY | (R_BG << 4)
    mov dl, A_GREY
.l:
    cmp bl, [st_sel]
    jne .s
    mov ah, AT_SEL              ; (the selection: the whole line, st_compose)
.s:
    or ah, dl
    mov [st_latt], ah
st_nop:
    ret
st_s8:
    mov word [st_lab], st_s_cr
    ret
st_s10:
    mov word [st_lab], st_s_new
    ret
st_s11:                         ; NEW: the bank after the choice, or blank
    call st_new
    jc st_nop
    jmp st_vnum
st_s13:
    mov word [st_lab], st_s_hull
    mov bx, SHIP + RRS3_HULL
    jmp st_vst
st_s14:
    mov word [st_lab], st_s_brk
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:SHIP + RRS3_HDMG]
    mov dx, [es:SHIP + RRS3_HDMG + 2]
    call st_pop
    jmp st_d16v
st_d16v:
    xor dx, dx
    jmp st_vnum

; st_pop - DX:AX -> AX = its bits set
st_pop:
    xor cx, cx
.l:
    mov bx, ax
    or bx, dx
    jz .x
    shr dx, 1
    rcr ax, 1
    adc cx, 0
    jmp short .l
.x:
    mov ax, cx
    ret

; st_new -> CF=0 DX:AX = the bank after the choice under the cursor (REPAIR's,
; a SELL of the cursor's stack); CF=1 none (rrship.stn_new)
st_new:
    mov al, [st_sel]
    cmp al, 2
    jne .s
    call st_rcost
    or ax, ax
    jz .no
    call st_rdo                 ; (a dry run: nothing written)
    clc
    ret
.s:
    cmp al, 1
    jne .no
    cmp byte [st_foc], 0
    je .no
    call st_sval
    jc .no
    ret
.no:
    stc
    ret

; =============================================================================
; REPAIR AND SELL (rrship.repair, rrship.sell)
; =============================================================================

; st_rcost -> AX = the full repair's price: 2 a hull point, 40 a section
st_rcost:
    mov es, [rr_ctx + RRC_STATE]
    mov si, [st_cls]
    mov ax, [si + STNC_HULL]
    sub ax, [es:SHIP + RRS3_HULL]
    jnc .h
    xor ax, ax
.h:
    mov cx, STN_RHULL
    mul cx
    push ax
    mov ax, [es:SHIP + RRS3_HDMG]
    mov dx, [es:SHIP + RRS3_HDMG + 2]
    call st_pop
    mov cx, STN_RCELL
    mul cx
    pop cx
    add ax, cx
    ret

; st_rdo - the repair worked out (rrship.repair): -> DX:AX the bank after,
; [st_rhull] the hull, [st_rdmg] the breaches left, [st_rbrk] the count
st_rdo:
    mov es, [rr_ctx + RRC_STATE]
    mov si, [st_cls]
    mov ax, [es:RRST_RUN3 + RRR3_CREDITS]
    mov dx, [es:RRST_RUN3 + RRR3_CREDITS + 2]
    mov [st_rcr], ax
    mov [st_rcr + 2], dx
    mov bx, [si + STNC_HULL]
    mov cx, bx
    sub cx, [es:SHIP + RRS3_HULL] ; CX = the points missing
    jnc .k0
    xor cx, cx
.k0:
    shr dx, 1                   ; credits / 2, as a word at most
    rcr ax, 1
    or dx, dx
    jnz .k
    cmp ax, cx
    jae .k
    mov cx, ax
.k:
    mov ax, cx                  ; the bank less 2 a point
    shl ax, 1
    sub [st_rcr], ax
    sbb word [st_rcr + 2], 0
    mov ax, [es:SHIP + RRS3_HULL]
    add ax, cx
    mov [st_rhull], ax
    mov ax, [es:SHIP + RRS3_HDMG]
    mov dx, [es:SHIP + RRS3_HDMG + 2]
    mov [st_rdmg], ax
    mov [st_rdmg + 2], dx
    cmp [st_rhull], bx
    jne .b
    xor cx, cx                  ; the hull whole: sections, index order
.c:
    mov al, cl
    push bx
    mov bl, cl
    mov ax, [st_rdmg]
    mov dx, [st_rdmg + 2]
    cmp cl, 16
    jb .c1
    mov ax, dx
.c1:
    push cx
    and cl, 15
    mov dx, 1
    shl dx, cl
    pop cx
    pop bx
    test ax, dx
    jz .cn
    cmp word [st_rcr + 2], 0
    jne .c2
    cmp word [st_rcr], STN_RCELL
    jb .cn
.c2:
    sub word [st_rcr], STN_RCELL
    sbb word [st_rcr + 2], 0
    not dx
    cmp cl, 16
    jb .c3
    and [st_rdmg + 2], dx
    jmp short .cn
.c3:
    and [st_rdmg], dx
.cn:
    inc cx
    cmp cx, 32
    jb .c
.b:
    mov ax, [st_rhull]          ; the breach count re-armed: the thresholds
    xor cl, cl                  ; the new hull is below (rrship.breach_due)
    mov dl, STN_BRK0
    call .due
    mov dl, STN_BRK1
    call .due
    mov al, [es:SHIP + RRS3_BRK]
    cmp al, cl
    jbe .bb
    mov al, cl
.bb:
    mov [st_rbrk], al
    mov ax, [st_rcr]
    mov dx, [st_rcr + 2]
    ret
.due:                           ; hull < (hull_max x DL) >> 8: CL + 1
    push ax
    mov al, dl
    xor ah, ah
    mul bx
    mov al, ah
    mov ah, dl
    mov dx, ax
    pop ax
    cmp ax, dx
    jae .d
    inc cl
.d:
    ret

; st_repair - REPAIR taken: the bank, the hull, the sections; the fields and
; the cells it changed redrawn
st_repair:
    call st_rcost
    or ax, ax
    jz .x
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:SHIP + RRS3_HDMG]
    mov [st_ohd], ax
    mov ax, [es:SHIP + RRS3_HDMG + 2]
    mov [st_ohd + 2], ax
    call st_rdo
    mov [es:RRST_RUN3 + RRR3_CREDITS], ax
    mov [es:RRST_RUN3 + RRR3_CREDITS + 2], dx
    mov ax, [st_rhull]
    mov [es:SHIP + RRS3_HULL], ax
    mov ax, [st_rdmg]
    mov [es:SHIP + RRS3_HDMG], ax
    mov ax, [st_rdmg + 2]
    mov [es:SHIP + RRS3_HDMG + 2], ax
    mov al, [st_rbrk]
    mov [es:SHIP + RRS3_BRK], al
    xor cx, cx                  ; the sections mended: their cells
.c:
    mov ax, [st_ohd]
    mov dx, [st_rdmg]
    cmp cl, 16
    jb .c1
    mov ax, [st_ohd + 2]
    mov dx, [st_rdmg + 2]
.c1:
    not dx
    and ax, dx
    push cx
    and cl, 15
    shr ax, cl
    pop cx
    test al, 1
    jz .n
    push cx
    mov al, cl
    call st_cell
    pop cx
.n:
    inc cx
    cmp cx, 32
    jb .c
    call st_title
    call st_panel
    call st_detail
    jmp st_copyall
.x:
    ret

; st_sval -> CF=0 DX:AX = the bank after selling the cursor's stack; CF=1 it
; is not for sale (empty, breached, mission cargo, the pilot's own)
st_sval:
    call st_cellget
    jc .no
    or al, al
    jz .no
    mov bl, al
    call st_item
    test byte [si + 15], ITF_MISSION | ITF_KEEP
    jnz .no
    mov al, ah
    xor ah, ah
    mul word [si + 18]
    mov es, [rr_ctx + RRC_STATE]
    add ax, [es:RRST_RUN3 + RRR3_CREDITS]
    adc dx, [es:RRST_RUN3 + RRR3_CREDITS + 2]
    cmp dx, STN_CRMAX >> 16     ; saturating at CR_MAX
    jb .ok
    ja .cap
    cmp ax, STN_CRMAX & 0FFFFh
    jbe .ok
.cap:
    mov ax, STN_CRMAX & 0FFFFh
    mov dx, STN_CRMAX >> 16
.ok:
    clc
    ret
.no:
    stc
    ret

; st_pstat - THE LOAD for the simulation (REGULUS-SPEC 19.3, the link's
; RRSL_PSTAT, Wave H2's door): the class's stock block (rrship.derive) with
; speed_max, rev_max and turn_rate loaded by the hold's cargo, at STATE's
; RRST_DSTAT, and RRSL_PSTAT 1 - FLT's next tick takes it (EVT_PSTAT). The
; fitted parts' effects other than their mass are the join's (rrderive.inc,
; Wave H5): this is derive(class, stock, cargo) exactly
st_pstat:
    call st_fit
    mov al, [st_ci]
    mov ah, STN_STATSZ
    mul ah
    add ax, stn_stats
    mov si, ax
    mov es, [rr_ctx + RRC_STATE]
    mov di, RRST_DSTAT
    mov cx, STN_STATSZ
    cld
    rep movsb
    mov bx, FSS_speed_max
    call .ld
    mov bx, FSS_rev_max
    call .ld
    mov al, [es:RRST_DSTAT + FSS_turn_rate]
    xor ah, ah
    mul word [st_ff]
    mov al, ah
    mov ah, dl
    cmp ax, STN_TURNMIN
    jae .t
    mov ax, STN_TURNMIN
.t:
    mov [es:RRST_DSTAT + FSS_turn_rate], al
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_PSTAT], 1
    ret
.ld:                            ; the word at BX: x f >> 8
    mov ax, [es:RRST_DSTAT + bx]
    mul word [st_ff]
    mov al, ah
    mov ah, dl
    mov [es:RRST_DSTAT + bx], ax
    ret

; st_sell - SELL the cursor's stack: the bank, the cell; their fields redrawn
st_sell:
    call st_sval
    jc .x
    mov es, [rr_ctx + RRC_STATE]
    mov [es:RRST_RUN3 + RRR3_CREDITS], ax
    mov [es:RRST_RUN3 + RRR3_CREDITS + 2], dx
    mov bl, [st_cur]
    xor bh, bh
    shl bx, 1
    mov word [es:RRST_RUN3 + RRR3_HOLD + bx], 0
    call st_pstat
    mov al, [st_cur]
    call st_cell
    call st_title
    mov al, 9
    call st_pline1
    mov al, 11
    call st_pline1
    call st_detail
    jmp st_copyall
.x:
    ret

; st_eject - E answered: THE EJECT'S REQUEST (rrship.eject_request, REGULUS-
; SPEC 19.10): ONE POD AN AREA - the stack joins the area's pod (the group of
; the LIVE | POD | HERE loot records, else a new group) as a loot record of
; its own, the cell empties and RRSL_POD = the group for FLT's tick (the pod
; in the world is Wave H6's). A pod of POD_STACKS stacks, or no loot record
; or group free: REFUSED, nothing changes, the detail line says why
ST_LOOT equ RRST_RUN3 + RRR3_LOOT
ST_PODF equ RRLF_LIVE | RRLF_POD | RRLF_HERE
st_eject:
    call st_cellget
    jc .x
    or al, al
    jz .x
    mov [st_t3], ax
    mov es, [rr_ctx + RRC_STATE]
    xor bx, bx                  ; THE AREA'S POD: a LIVE|POD|HERE record's
    xor dx, dx                  ; group (DL), and the groups in use (DX's
    mov word [st_t4], 0         ; bits... in st_t4, a bit a group)
.g:
    mov al, [es:ST_LOOT + bx + 3]
    test al, RRLF_LIVE
    jz .g1
    mov cl, al
    shr cl, 1
    shr cl, 1
    shr cl, 1
    shr cl, 1
    mov ax, 1
    shl ax, cl
    or [st_t4], ax
    mov al, [es:ST_LOOT + bx + 3]
    and al, ST_PODF
    cmp al, ST_PODF
    jne .g1
    or dl, dl
    jnz .g1
    mov dl, cl
.g1:
    add bx, 4
    cmp bx, 16 * 4
    jb .g
    or dl, dl
    jz .new
    xor bx, bx                  ; its stacks: POD_STACKS at most
    xor cx, cx
.c:
    mov al, [es:ST_LOOT + bx + 3]
    test al, RRLF_LIVE
    jz .c1
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    cmp al, dl
    jne .c1
    inc cx
.c1:
    add bx, 4
    cmp bx, 16 * 4
    jb .c
    mov byte [st_ask], 4        ; (THE POD IS FULL)
    cmp cx, STN_PODSTK
    jae .no
    jmp short .rec
.new:
    mov dl, 1                   ; a new pod: the lowest group no record has
.n1:
    mov cl, dl
    mov ax, 1
    shl ax, cl
    test [st_t4], ax
    jz .rec
    inc dl
    cmp dl, 16
    jb .n1
    jmp short .room
.rec:
    xor bx, bx                  ; the first record that is not LIVE
.r:
    test byte [es:ST_LOOT + bx + 3], RRLF_LIVE
    jz .f
    add bx, 4
    cmp bx, 16 * 4
    jb .r
.room:
    mov byte [st_ask], 5        ; (NO LOOT RECORD FREE)
.no:
    call st_detail
    mov byte [st_ask], 0
    jmp st_copyall
.f:
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov [es:ST_LOOT + bx], al
    mov ax, [st_t3]
    mov [es:ST_LOOT + bx + 1], ax
    mov al, dl
    mov cl, 4
    shl al, cl
    or al, ST_PODF
    mov [es:ST_LOOT + bx + 3], al
    mov bl, [st_cur]            ; the cell emptied
    xor bh, bh
    shl bx, 1
    mov word [es:RRST_RUN3 + RRR3_HOLD + bx], 0
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_POD], dl
    call st_pstat
    mov byte [st_ask], 3        ; (the detail line: EJECTED n LBL)
    mov al, [st_cur]
    call st_cell
    call st_title
    mov al, 6                   ; SPD, TRN, CGO
    call st_pline1
    mov al, 7
    call st_pline1
    mov al, 8
    call st_pline1
    call st_detail
    mov byte [st_ask], 0
    jmp st_copyall
.x:
    ret

; =============================================================================
; THE TITLE, THE DETAIL LINE, THE FOOT
; =============================================================================

; st_title - row 0: the tabs (or STATION) left, the class and HOLD n/m right
st_title:
    mov bx, [st_ly]
    mov cx, [bx + LT_TN]
    push cx
    mov al, AT_TTL
    call st_tclr
    pop cx
    mov si, st_s_tabs
    cmp byte [st_scr], 0
    je .t
    mov si, st_s_stn
.t:
    xor di, di
    mov al, AT_TTL
    call st_tat
    cmp byte [st_scr], 0
    jne .r
    mov bl, [st_tab]            ; the tab in front: not inverted
    xor bh, bh
    shl bx, 1
    mov ax, [st_tabat + bx]
    mov bl, al
.ta:
    mov byte [st_ta + bx], AT_VAL
    inc bl
    cmp bl, ah
    jb .ta
.r:
    call st_vhold               ; '<CLASS> used/usable ' at the right
    mov bx, [st_ly]
    mov cx, [bx + LT_TN]
    mov si, st_nmb
    push cx
    call st_slen
    mov dx, cx
    mov si, st_vb
    call st_slen
    add dx, cx
    pop cx
    inc dx
    inc dx
    mov di, cx
    sub di, dx
    mov si, st_nmb
    mov al, AT_TTL
    call st_tat
    inc di
    mov si, st_vb
    call st_tat
    xor ax, ax
    xor bx, bx
    mov si, st_ctit
    jmp st_tput

; st_detail - the last row of the right part: the cursor's cell, a question,
; or the station's choice (rrship.inv_detail, inv_eject_ask, stn_detail)
st_detail:
    mov word [st_db], ' '       ; the text made in st_db, a cell in from the
                                ; panel's
    cmp byte [st_scr], 0
    jne .stn
    cmp byte [st_tab], 0
    jne .put
    mov al, [st_ask]
    or al, al
    jnz .ask
    call st_dcell
    jmp .put
.ask:
    cmp al, 3
    je .done
    cmp al, 4
    je .full
    cmp al, 5
    jne .ask1
    mov si, st_s_noroom
    jmp .why
.ask1:
    push ax
    call st_cellget
    mov [st_t3], ax
    pop ax
    cmp al, 1
    jne .a2
    mov si, st_s_ej             ; EJECT n LBL? Y/N
    call st_dcat
    call .nlbl
    mov si, st_s_yn
    jmp .why
.a2:
    mov bl, [st_t3]             ; the second: mission cargo, or the pilot's
    call st_iflags
    mov si, st_s_cmsn
    test al, ITF_MISSION
    jnz .why
    mov si, st_s_ckeep
    jmp short .why
.full:
    mov si, st_s_full
    jmp .why
.done:
    mov si, st_s_ejd            ; EJECTED n LBL (st_t3: what went)
    call st_dcat
    call .nlbl
    jmp short .put
.stn:
    mov al, [st_sel]
    cmp al, 1
    jne .s2
    cmp byte [st_foc], 0
    je .s1
    call st_dsell
    jmp short .put
.s1:
    mov si, st_s_dchoose
    jmp short .why
.s2:
    cmp al, 2
    jne .s6
    call st_rcost
    mov si, st_s_dnone
    or ax, ax
    jz .why
    push ax
    mov si, st_s_drep
    call st_dcat
    pop ax
    call st_dnumw
    mov si, st_s_cr2
    jmp short .why
.s6:
    mov si, st_s_dleave
    cmp al, 6
    je .why
    mov bl, al                  ; a greyed entry: its reason
    xor bh, bh
    shl bx, 1
    mov si, [st_whys + bx]
.why:
    call st_dcat
.put:
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    mov al, AT_VAL
    call st_tclr
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    mov si, st_db
    xor di, di
    mov al, AT_VAL
    call st_tat
    mov bx, [st_ly]
    mov ax, [bx + LT_RX]
    mov cx, [bx + LT_DN]
    mov bx, [bx + LT_DY]
    mov si, st_cdet
    jmp st_tput
.nlbl:                          ; 'n LBL' of st_t3
    mov al, [st_t3 + 1]
    call st_dnum
    call st_dsp
    mov bl, [st_t3]
    call st_item
    add si, 10
    mov cx, 3
    jmp st_dcatn

; st_dcell - the cursor's cell's detail (rrship.inv_detail) into st_db
st_dcell:
    call st_cellget
    mov si, st_s_dbrk
    jc st_dcat
    mov si, st_s_dempty
    or al, al
    jz st_dcat
    mov [st_t3], ax
    mov al, ah                  ; n NAME  mT  vCR (MISSION, KEEP)
    call st_dnum
    call st_dsp
    call st_dname
    call st_dsp
    mov bl, [st_t3]
    call st_item
    mov al, [si + 13]
    mul byte [st_t3 + 1]
    call st_dnumw
    mov al, 'T'
    call st_dch
    call st_dsp
    mov bl, [st_t3]
    call st_item
    mov al, [si + 15]
    mov bx, st_s_msn
    test al, ITF_MISSION
    jnz .w
    mov bx, st_s_keep
    test al, ITF_KEEP
    jnz .w
    call st_dval
    mov bx, st_s_cr2
.w:
    mov si, bx
    jmp st_dcat

; st_dsell - SELL's line on the cursor's stack (rrship.stn_detail)
st_dsell:
    call st_cellget
    mov si, st_s_dbrk
    jc st_dcat
    mov si, st_s_dempty
    or al, al
    jz st_dcat
    mov [st_t3], ax
    mov bl, al
    call st_iflags
    mov si, st_s_nfs
    test al, ITF_MISSION | ITF_KEEP
    jnz st_dcat
    mov si, st_s_sell           ; SELL n NAME vCR
    call st_dcat
    mov al, [st_t3 + 1]
    call st_dnum
    call st_dsp
    call st_dname
    call st_dsp
    call st_dval
    mov si, st_s_cr2
    jmp st_dcat

; st_dname - st_t3's item's name (10 at most); st_dval - its stack's value
st_dname:
    mov bl, [st_t3]
    call st_item
    mov cx, 10
    jmp st_dcatn
st_dval:
    mov bl, [st_t3]
    call st_item
    mov al, [st_t3 + 1]
    xor ah, ah
    mul word [si + 18]
    jmp st_dnum32

; st_db's appenders: a string, CX characters at most, a space, a character,
; a number
st_dcat:                        ; DS:SI, NUL-ended
    mov cx, 64
st_dcatn:
    lodsb
    or al, al
    jz .x
    call st_dch
    loop st_dcatn
.x:
    ret
st_dsp:
    mov al, ' '
st_dch:                         ; AL. Keeps every register but AL
    push bx
    mov bx, st_db
.f:
    cmp byte [bx], 0
    je .p
    inc bx
    jmp short .f
.p:
    cmp bx, st_db + 62
    jae .x
    mov [bx], al
    mov byte [bx + 1], 0
.x:
    pop bx
    ret
st_dnum:                        ; AL
    xor ah, ah
st_dnumw:                       ; AX
    xor dx, dx
st_dnum32:                      ; DX:AX
    call st_d32
    jmp st_dcat

; st_foot - the keys in the cockpit's foot strip (SCR's message slot, 20
; cells), centred
st_foot:
    mov cx, 20
    mov al, AT_VAL
    call st_tclr
    mov si, st_s_finv
    cmp byte [st_scr], 0
    je .f
    mov si, st_s_fstn
    cmp byte [st_foc], 0
    je .f
    mov si, st_s_fsell
.f:
    push si
    call st_slen
    pop si
    mov di, 20
    sub di, cx
    shr di, 1
    mov cx, 20
    mov al, AT_VAL
    call st_tat
    mov bx, [st_ly]
    mov ax, [bx + LT_MX]
    mov bx, [bx + LT_MY]
    mov cx, 20
    mov si, st_cfoot
    jmp st_tput

; =============================================================================
; THE RIGHT THREE QUARTERS: the hold (the outline, its cells) or a tab's page
; =============================================================================
st_right:
    cmp byte [st_scr], 0
    jne st_grid
    cmp byte [st_tab], 0
    je st_grid
    mov bx, [st_ly]             ; a tab's page: rows of text, the rest blank
    mov ax, [bx + LT_RY1]
    sub ax, 8
    mov cl, 3
    shr ax, cl
    mov [st_t4], ax             ; rows
    mov word [st_t3], 0
.l:
    mov ax, [st_t3]
    cmp ax, [st_t4]
    jae .x
    call st_pgline
    mov ax, [st_t3]
    mov cl, 3
    shl ax, cl
    add ax, 8
    mov bx, ax
    mov si, [st_ly]
    mov ax, [si + LT_RX]
    mov cx, [si + LT_DN]
    xor si, si
    call st_tput
    inc word [st_t3]
    jmp short .l
.x:
    ret

; st_pgline - [st_t3] = a row of the SHIP or PARTS tab into st_tb
; (rrship.ship_page, parts_page)
st_pgline:
    mov byte [st_db], 0
    mov bx, [st_t3]
    cmp byte [st_tab], 2
    je .parts
    cmp bx, 8
    jae .put
    push bx
    call st_fit
    pop bx
    shl bx, 1
    call [st_shp + bx]
    jmp short .put
.parts:
    cmp bx, 6
    jae .put
    mov ax, bx                  ; the slot's name, padded to 7
    mov cl, 7
    mul cl
    add ax, st_s_pslots
    mov si, ax
    mov cx, 7
    call st_dcatn
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [st_t3]
    mov al, [es:SHIP + RRS3_PARTS + bx]
    cmp al, STN_NPART
    jb .pp
    xor al, al
.pp:
    mov ah, STNP_SIZE
    mul ah
    add ax, stn_parts + STNP_NAME
    mov si, ax
    mov cx, 10
    call st_dcatn
.put:
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    mov al, AT_VAL
    call st_tclr
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    mov si, st_db
    xor di, di
    mov al, AT_VAL
    jmp st_tat
st_shp: dw st_p0, st_p1, st_p2, st_p3, st_p4, st_p5, st_p6, st_p7
st_pab:                         ; SI = a label (8 cells), AX/DX two numbers
    push dx
    push ax
    call st_dcat
    pop ax
    call st_dnumw
    mov al, '/'
    call st_dch
    pop ax
    jmp st_dnumw
st_p0:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:SHIP + RRS3_HULL]
    mov si, [st_cls]
    mov dx, [si + STNC_HULL]
    mov si, st_s_phull
    jmp short st_pab
st_p1:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:SHIP + RRS3_SHIELD]
    mov dx, [st_fshd]
    mov si, st_s_pshd
    jmp short st_pab
st_p2:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:SHIP + RRS3_ENERGY]
    mov si, [st_cls]
    mov dx, [si + STNC_ENERGY]
    mov si, st_s_pnrg
    jmp short st_pab
st_p3:
    mov si, st_s_parm
    call st_dcat
    mov ax, [st_farm]
    mov cx, 100
    mul cx
    mov al, ah
    mov ah, dl
    call st_dnumw
    mov al, '%'
    jmp st_dch
st_p4:
    mov si, st_s_pplant
    call st_dcat
    mov ax, [st_fplant]
    call st_dnumw
    call st_dsp
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:FS_proute]
    cmp al, 3
    jb .r
    xor al, al
.r:
    mov ah, 4
    mul ah
    add ax, st_s_routes
    mov si, ax
    jmp st_dcat
st_p5:
    mov si, st_s_pdrv
    call st_dcat
st_dsec:                        ; the drive's escape in tenths of a second:
    mov al, [st_fdrv]           ; (drive x 1000 + 1820) / 3641
    xor ah, ah
    mov cx, 1000
    mul cx
    add ax, 1820
    adc dx, 0
    mov cx, 3641
    div cx
    mov cl, 10
    div cl
    push ax
    call st_dnum
    mov al, '.'
    call st_dch
    pop ax
    mov al, ah
    add al, '0'
    call st_dch
    mov al, 'S'
    jmp st_dch
st_p6:
    mov si, st_s_pmass
    call st_dcat
    mov ax, [st_fmass]
    add ax, [st_cargo]
    call st_dnumw
    mov al, 'T'
    jmp st_dch
st_p7:
    mov si, st_s_pflr
    call st_dcat
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SHIP + RRS3_FLARES]
    jmp st_dnum

; st_grid - THE HOLD: the margins round the grid area, each of its rows (the
; hull, the frames' horizontal lines, the black between: st_grow), the
; frames' vertical lines, then the cells - each pixel once
st_grid:
    mov bx, [st_ly]
    mov ax, [bx + LT_RX]
    mov cx, ax
    add cx, [bx + LT_RW]
    mov [st_rx1], cx
    mov bx, 8
    mov si, [st_ly]
    mov dx, [si + LT_AY]
    sub dx, bx
    mov dl, dl
    mov byte [st_role], R_BG
    call st_span                ; above the area
    mov si, [st_ly]
    mov bx, [si + LT_AY]
    add bx, [si + LT_AH]
    mov dx, [si + LT_RY1]
    sub dx, bx
    mov ax, [si + LT_RX]
    mov cx, [st_rx1]
    call st_span                ; below it
    call st_edges
    mov word [st_lkey], 0FFFEh
    mov word [st_gy0], 0
    mov word [st_pqh], 0
    mov si, [st_ly]
    mov ax, [si + LT_RW]
    mov cl, 3
    shr ax, cl
    mov [st_rnc], ax
.r:
    call st_grow
    inc word [st_gy0]
    mov si, [st_ly]
    mov ax, [st_gy0]
    cmp ax, [si + LT_AH]
    jb .r
    call st_mflush
    cmp byte [st_fin], 0        ; (in the rows already: CGA, Hercules)
    jne .vx
    mov si, [st_cls]            ; THE FRAMES' VERTICAL LINES: a lattice row
    xor cx, cx                  ; at a time, a line where a cell either side
.vj:                            ; is the class's
    xor dx, dx
.vi:
    mov al, cl                  ; cell (DX - 1, CX) or (DX, CX) in the mask?
    shl al, 1
    shl al, 1
    shl al, 1
    add al, dl
    cmp dl, [si + STNC_LATC]
    jae .v1
    call st_inmask
    jc .vy
.v1:
    or dl, dl
    jz .vn
    dec al
    call st_inmask
    jnc .vn
.vy:
    push cx
    push dx
    mov ax, [st_pw]
    mul dx
    add ax, [st_gx]
    mov bx, [st_ly]
    add ax, [bx + LT_AX]
    push ax
    mov ax, [st_ph]
    mul cx
    add ax, [st_gy]
    add ax, [bx + LT_AY]
    inc ax
    mov bx, ax
    pop ax
    mov cx, ax
    inc cx
    mov dx, [st_ph]
    dec dx
    mov byte [st_role], R_FRM
    call st_span
    pop dx
    pop cx
    mov si, [st_cls]
.vn:
    inc dx
    cmp dl, [si + STNC_LATC]
    jbe .vi
    inc cx
    cmp cl, [si + STNC_LATR]
    jb .vj
.vx:
    xor al, al                  ; THE CELLS
.c:
    call st_inmask
    jnc .cn
    push ax
    call st_cell
    pop ax
.cn:
    inc al
    cmp al, 32
    jb .c
    ret

; st_span - AX = view x, CX = its end (excluded), BX = view y, DX = rows: a
; span in role [st_role] (the hull's in its pattern)
st_span:
    cmp cx, ax
    jbe .x
    or dx, dx
    jz .x
    mov [st_bx], ax
    sub cx, ax
    mov [st_bw], cx
    mov [st_by], bx
    mov [st_bh], dx
    mov al, [st_role]
    mov [st_ink], al
    mov byte [st_pap], R_BG
    mov word [st_bsrc], st_pful ; a solid row, or the hull's two
    cmp al, R_HULL
    jne .k
    mov word [st_bsrc], st_phul
.k:
    mov word [st_bss], 0
    jmp st_blit
.x:
    ret

; st_edges - the outline's EDGES for the rows' walk (st_grow): each edge
; that is not level, from its low end - its rows [ylo, yhi) in half pixels,
; x (16.16) at the first row centre on it, and its step a row (2 x dx/dy)
SE_P    equ 0                   ; db its polygon
SE_YLO  equ 2                   ; dw
SE_YHI  equ 4                   ; dw
SE_X    equ 6                   ; dd x, 16.16, half pixels
SE_DX   equ 10                  ; dd its step a row
ST_ESZ  equ 14
ST_NPOLY equ 8
ST_NEDGE equ 48
st_edges:
    mov word [st_ne], 0
    mov si, st_pts
    lodsw
    cmp ax, ST_NPOLY
    jbe .np
    mov ax, ST_NPOLY
.np:
    mov [st_t1], ax             ; polygons
    mov [st_np], ax
    mov word [st_t2], 0         ; this one
    mov di, st_edg
.p:
    mov ax, [st_t2]
    cmp ax, [st_t1]
    jae .x
    lodsw
    mov [st_t3], ax             ; its points
    mov [st_pp0], si
    xor bx, bx
.i:
    cmp bx, [st_t3]
    jae .pn
    push bx
    shl bx, 1
    shl bx, 1
    mov si, [st_pp0]
    mov ax, [si + bx]           ; a
    mov cx, [si + bx + 2]
    pop bx
    push bx
    inc bx
    cmp bx, [st_t3]
    jb .b
    xor bx, bx
.b:
    shl bx, 1
    shl bx, 1
    mov dx, [si + bx + 2]       ; b
    mov bx, [si + bx]
    cmp cx, dx
    je .in                      ; (level)
    jl .o
    xchg ax, bx
    xchg cx, dx
.o:
    cmp word [st_ne], ST_NEDGE
    jae .in
    inc word [st_ne]
    mov si, [st_t2]
    mov [di + SE_P], si
    mov [di + SE_YLO], cx
    mov [di + SE_YHI], dx
    mov [di + SE_X + 2], ax
    mov word [di + SE_X], 0
    sub dx, cx                  ; the slope ((xb - xa) << 16) / dy
    sub bx, ax
    pushf
    jns .s
    neg bx
.s:
    mov [st_t4], dx
    mov ax, bx
    xor dx, dx
    div word [st_t4]
    mov bx, ax                  ; (the whole part)
    xor ax, ax
    div word [st_t4]            ; (the fraction: the remainder's)
    mov dx, bx
    popf
    jns .s1
    neg dx
    neg ax
    sbb dx, 0
.s1:
    test cl, 1                  ; ylo even: the first centre is a half on
    jnz .s2
    add [di + SE_X], ax
    adc [di + SE_X + 2], dx
.s2:
    shl ax, 1
    rcl dx, 1
    mov [di + SE_DX], ax
    mov [di + SE_DX + 2], dx
    add di, ST_ESZ
.in:
    pop bx
    inc bx
    jmp .i
.pn:
    mov si, [st_pp0]
    mov ax, [st_t3]
    shl ax, 1
    shl ax, 1
    add si, ax
    inc word [st_t2]
    jmp .p
.x:
    ret

; st_grow - the grid area's row [st_gy0] (area rows): THE HULL'S pixels
; (each polygon's at the row's centre, merged), the lattice's (a frame's
; horizontal line, or the cells it skips: they are st_cell's), and black
st_grow:
    mov word [st_hn], 0         ; THE HULL: each polygon's interval at the
    mov ax, [st_gy0]            ; row's centre, its edges walked by addition
    shl ax, 1                   ; (st_edges)
    inc ax
    mov [st_y2], ax             ; the row's centre, half pixels
    push ds
    pop es
    mov di, st_pxl              ; no polygon's interval yet
    mov cx, [st_np]
    mov ax, 7FFFh
    cld
    rep stosw
    mov di, st_pxr
    mov cx, [st_np]
    mov ax, 8000h
    rep stosw
    mov si, st_edg
    mov cx, [st_ne]
    jcxz .pd
    mov dx, [st_y2]
.e:
    cmp dx, [si + SE_YLO]       ; an edge the row crosses: its x, then on
    jl .en
    cmp dx, [si + SE_YHI]
    jge .en
    mov ax, [si + SE_X + 2]
    mov bl, [si + SE_P]
    xor bh, bh
    shl bx, 1
    cmp ax, [st_pxl + bx]
    jge .e1
    mov [st_pxl + bx], ax
.e1:
    cmp ax, [st_pxr + bx]
    jle .e2
    mov [st_pxr + bx], ax
.e2:
    mov ax, [si + SE_DX]
    add [si + SE_X], ax
    mov ax, [si + SE_DX + 2]
    adc [si + SE_X + 2], ax
.en:
    add si, ST_ESZ
    loop .e
.pd:
    xor si, si                  ; each polygon's pixels whose centres are in
.pp:
    mov ax, si
    shr ax, 1
    cmp ax, [st_np]
    jae .pm
    mov ax, [st_pxl + si]
    cmp ax, 7FFFh
    je .pn
    sar ax, 1
    mov dx, [st_pxr + si]
    dec dx
    sar dx, 1
    inc dx
    cmp dx, ax
    jle .pn
    or ax, ax
    jns .c0
    xor ax, ax
.c0:
    mov bx, [st_ly]
    cmp dx, [bx + LT_AW]
    jle .c1
    mov dx, [bx + LT_AW]
.c1:
    add ax, [bx + LT_AX]        ; (view x from here on)
    add dx, [bx + LT_AX]
    mov bx, [st_hn]             ; (into the list as they come: the row's bits
    mov [st_hl + bx], ax        ; OR them, so overlaps need no merging)
    mov [st_hl + bx + 2], dx
    add word [st_hn], 4
.pn:
    inc si
    inc si
    jmp short .pp
.pm:
    mov byte [st_lchg], 0
    call st_lat                 ; THE LATTICE'S INTERVALS for the row
    mov bx, [st_ly]
    mov ax, [bx + LT_AY]
    add ax, [st_gy0]
    mov [st_ry], ax
    cmp byte [st_lchg], 0       ; a new band: its TEMPLATE (writable, the
    je .t                       ; frames' bits), made once for its rows
    call st_tmpl
.t:
    push ds                     ; THE ROW: the band's template, its hull's
    pop es                      ; bits
    cld
    mov si, st_tw
    mov di, st_rw
    mov cx, [st_rnc]
    shr cx, 1
    rep movsw
    mov si, st_tf
    mov di, st_rf
    mov cx, [st_rnc]
    shr cx, 1
    rep movsw
    mov cx, [st_rnc]
    mov di, st_rd
    xor al, al
    rep stosb
    xor si, si
.h:
    cmp si, [st_hn]
    jae .h1
    mov ax, [st_hl + si]
    mov cx, [st_hl + si + 2]
    mov di, st_rd
    mov dl, 1
    call st_bits
    add si, 4
    jmp short .h
.h1:
    cmp word [st_pqh], 0        ; THE SAME AS THE PENDING ROWS (the same band,
    je .new                     ; the same hull's bits)? one more of them;
    mov ax, [st_lkey]           ; else they are put, and this pends
    cmp ax, [st_pkey]
    jne .new
    push ds
    pop es
    mov si, st_rd
    mov di, st_pd
    mov cx, [st_rnc]
    cld
    repe cmpsb
    jne .new
    inc word [st_pqh]
    ret
.new:
    call st_mflush
    push ds
    pop es
    mov si, st_rd
    mov di, st_pd
    mov cx, ST_RMAX * 3 / 2
    cld
    rep movsw
    mov ax, [st_ry]
    mov [st_pqy], ax
    mov ax, [st_lkey]
    mov [st_pkey], ax
    mov word [st_pqh], 1
    ret

; st_tmpl - THE BAND'S TEMPLATE (st_tw writable, st_tf the frames' solid
; bits) out of st_lat's intervals: the cells not the row's to write; a
; frame's line in the row's own put where the frames' ink is the hull's
; (st_fin), else put now, alone (its band is one row); the band's frame
; columns in the row's put likewise
st_tmpl:
    push ds
    pop es
    cld
    mov cx, [st_rnc]
    mov di, st_tw
    mov al, 0FFh
    rep stosb
    mov cx, [st_rnc]
    mov di, st_tf
    xor al, al
    rep stosb
    xor si, si
.l:
    cmp si, [st_sn]
    jae .l1
    mov ax, [st_sl0 + si]
    mov cx, [st_sl0 + si + 2]
    cmp byte [st_sfr], 0
    je .lc
    cmp byte [st_fin], 0
    je .lc
    mov di, st_tf
    mov dl, 1
    call st_bits
    jmp short .l0
.lc:
    mov di, st_tw
    xor dl, dl
    call st_bits
    cmp byte [st_sfr], 0
    je .l0
    push si
    mov ax, [st_sl0 + si]
    mov cx, [st_sl0 + si + 2]
    mov bx, [st_ry]
    mov dx, 1
    mov byte [st_role], R_FRM
    call st_span
    pop si
.l0:
    add si, 4
    jmp short .l
.l1:
    cmp byte [st_fin], 0
    je .x
    cmp byte [st_sfr], 0
    jne .x
    cmp word [st_sn], 0
    je .x
    xor si, si
.fc:
    mov al, [st_fcn]
    xor ah, ah
    shl ax, 1
    cmp si, ax
    jae .x
    mov ax, [st_fcl + si]
    mov cx, ax
    inc cx
    push ax
    mov di, st_tw
    mov dl, 1
    call st_bits
    pop ax
    mov cx, ax
    inc cx
    mov di, st_tf
    mov dl, 1
    call st_bits
    inc si
    inc si
    jmp short .fc
.x:
    ret


; st_bits - [AX, CX) view x of the right part: its bits in the row buffer at
; DI set (DL 1) or cleared (DL 0): its end bytes by a mask, the bytes between
; stored. Keeps SI
st_bits:
    mov bx, [st_ly]
    sub ax, [bx + LT_RX]
    sub cx, [bx + LT_RX]
    cmp cx, ax
    jle .x
    dec cx                      ; (the last bit)
    push si
    mov si, cx
    mov cl, al
    and cl, 7
    mov bl, 0FFh
    shr bl, cl                  ; BL = the first byte's mask
    mov cx, si
    and cl, 7
    mov bh, 07Fh
    shr bh, cl
    not bh                      ; BH = the last byte's
    mov cl, 3
    shr ax, cl
    shr si, cl
    add di, ax                  ; DI -> the first byte
    sub si, ax                  ; SI = bytes after it
    jnz .two
    and bl, bh
    call .ap
    pop si
.x:
    ret
.two:
    call .ap
    inc di
    mov cx, si
    dec cx
    mov al, dl
    neg al                      ; (1: 0FFh, 0: 0)
    push ds
    pop es
    cld
    rep stosb
    mov bl, bh
    call .ap
    pop si
    ret
.ap:                            ; the mask BL into [DI]
    or dl, dl
    jz .c
    or [di], bl
    ret
.c:
    not bl
    and [di], bl
    ret

; st_mflush - the pending area rows put: ONE put of the right part's
; columns, the hull's bits in its pattern and ink on black, only where the
; row is writable (st_mblit)
st_mflush:
    mov cx, [st_pqh]
    jcxz .x
    mov [st_bh], cx
    mov ax, [st_pqy]
    mov [st_by], ax
    mov bx, [st_ly]
    mov ax, [bx + LT_RX]
    mov [st_bx], ax
    mov ax, [bx + LT_RW]
    mov [st_bw], ax
    call st_dirty
    call st_mblit
    mov word [st_pqh], 0
.x:
    ret

; st_mblit - st_pd (the hull's bits) and st_pmw (writable) at the right part's
; first column, rows [st_by].. ([st_bh] of them): hull ink in its pattern by
; the screen row, black elsewhere, nothing where a row is not writable
st_mblit:
    mov bx, [st_cols]
    mov al, R_HULL
    xlat
    mov [st_ik], al
    mov al, R_BG
    xlat
    mov [st_pp], al
    cmp byte [st_fmt], RRF_2BPP
    jne .c
    mov al, 55h
    mul byte [st_ik]
    mov [st_ik], al
    mov al, 55h
    mul byte [st_pp]
    mov [st_pp], al
.c:
    mov bx, [st_ly]
    mov bx, [bx + LT_RX]
    mov cl, 3
    shr bx, cl
    add bx, [st_vxc]
    cmp byte [st_cpb], 1
    je .o
    shl bx, 1
.o:
    mov ax, [st_by]
    add ax, [st_vy]
    mov [st_sy], ax
    push bx
    call st_crow
    pop bx
    add di, bx
    mov bx, st_mr1
    cmp byte [st_fmt], RRF_1BPP
    je .f
    mov bx, st_mr4
    cmp byte [st_fmt], RRF_2BPP
    jne .f
    mov bx, st_mr2
.f:
    mov [st_rowf], bx
    mov es, [st_pg0]
    mov ax, [st_sy]
    and ax, [st_bmask]
    mov bx, [st_bmask]
    sub bx, ax
    mov bp, [st_bh]
    cld
.row:
    RR_SNDPOLL
    push di
    push bx
    push bp
    mov ax, [st_hp]             ; the hull's pattern, by the screen row
    test byte [st_sy], 1
    jz .p
    mov al, ah
.p:
    mov [st_mpat], al
    mov si, st_pd
    call [st_rowf]
    pop bp
    pop bx
    pop di
    inc word [st_sy]
    add di, 2000h
    dec bx
    jns .nb
    add di, [st_pwrap]
    mov bx, [st_bmask]
.nb:
    dec bp
    jnz .row
    ret

; the masked rows: DS:SI the hull's bits (its writable mask ST_RMAX * 2 on,
; in st_pmw), ES:DI the card, [st_rnc] columns
st_mr1:
    mov dl, [st_ik]             ; 1bpp: (bits AND (ink XOR paper)) XOR paper;
    mov dh, [st_pp]             ; a byte black whole is the paper, the hull
    xor dl, dh                  ; whole its row's pattern (BL), stored as
    mov bl, [st_mpat]           ; they are
    and bl, dl
    xor bl, dh
    mov cx, [st_rnc]
.l:
    lodsb
    mov ah, [si + ST_RMAX - 1]
    cmp ah, 0FFh
    jne .g
    cmp byte [si + 2 * ST_RMAX - 1], 0
    jne .g
    or al, al
    jnz .h
    mov al, dh
    stosb
    loop .l
    ret
.h:
    cmp al, 0FFh
    jne .g
    mov al, bl
    stosb
    loop .l
    ret
.g:
    or ah, ah
    jz .k
    and al, [st_mpat]
    or al, [si + 2 * ST_RMAX - 1]
    and al, dl
    xor al, dh
    cmp ah, 0FFh
    je .s
    push bx
    mov bl, ah
    and al, bl
    not bl
    and bl, [es:di]
    or al, bl
    pop bx
.s:
    stosb
    loop .l
    ret
.k:
    inc di
    loop .l
    ret
st_mr2:
    mov dl, [st_ik]             ; DX = ink XOR paper, CX = paper (words), and
    mov dh, dl                  ; the row's hull run (its pattern's bytes
    mov cl, [st_pp]             ; whole) in [st_mpw]
    mov ch, cl
    xor dx, cx
    mov al, [st_mpat]
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ax, [st_e16 + bx]
    and ax, dx
    xor ax, cx
    mov [st_mpw], ax
    mov bp, [st_rnc]
.l:
    lodsb
    mov ah, [si + ST_RMAX - 1]  ; (the row writable here?)
    cmp ah, 0FFh
    jne .z
    cmp byte [si + 2 * ST_RMAX - 1], 0
    jne .g
    or al, al                   ; BLACK, whole: the paper
    jnz .h
    mov ax, cx
    stosw
    dec bp
    jnz .l
    ret
.h:
    cmp al, 0FFh                ; THE HULL, whole: its row's bytes
    jne .g
    mov ax, [st_mpw]
    stosw
    dec bp
    jnz .l
    ret
.z:
    or ah, ah
    jnz .g
    inc di                      ; (not the row's: a cell)
    inc di
    dec bp
    jnz .l
    ret
.g:
    and al, [st_mpat]           ; any other: the hull's bits in their
    or al, [si + 2 * ST_RMAX - 1] ; pattern, the frames' whole, through the
    mov bl, al                  ; table, and through the writable mask
    xor bh, bh
    shl bx, 1
    mov ax, [st_e16 + bx]
    and ax, dx
    xor ax, cx
    push ax
    mov bl, [si + ST_RMAX - 1]
    xor bh, bh
    shl bx, 1
    mov bx, [st_e16 + bx]
    pop ax
    call st_rmw2
    dec bp
    jnz .l
    ret
st_mr4:                         ; mode 0Dh: as st_r4, the row's writable
    mov dx, 3CEh                ; mask ANDed into both bit masks
    mov ax, 0F01h
    out dx, ax
    mov bp, [st_rnc]
.c:
    lodsb
    and al, [st_mpat]
    mov bh, [si + ST_RMAX - 1]
    or bh, bh
    jz .n
    mov bl, al
    mov ah, [st_pp]
    xor al, al
    out dx, ax
    mov ah, bl
    not ah
    and ah, bh
    jz .i
    mov al, 8
    out dx, ax
    mov al, [es:di]
    mov [es:di], al
.i:
    mov ah, [st_ik]
    xor al, al
    out dx, ax
    mov ah, bl
    and ah, bh
    jz .n
    mov al, 8
    out dx, ax
    mov al, [es:di]
    mov [es:di], al
.n:
    inc di
    dec bp
    jnz .c
    mov ax, 0FF08h
    out dx, ax
    mov ax, 0001h
    out dx, ax
    ret

; st_lat - the lattice's intervals on the area row [st_gy0] into st_sl0
; (view x; st_sn their bytes): on a frame's horizontal line the line's
; pieces (st_sfr 1), else the cells the row crosses, their frames' columns
; included (st_sfr 0: st_cell and the vertical lines draw them)
st_lat:
    mov si, [st_cls]
    mov ax, [st_gy0]
    sub ax, [st_gy]
    jb .none
    xor dx, dx
    div word [st_ph]            ; AX = the lattice row, DX = the row in it
    mov cl, [si + STNC_LATR]
    xor ch, ch
    cmp ax, cx
    ja .none
    mov bx, ax                  ; THE ROW'S KEY: its lattice row, a line or
    shl bx, 1                   ; not - the same as the last row's, the same
    or dx, dx                   ; intervals (no work: a band of rows)
    jnz .k
    inc bx
.k:
    cmp bx, [st_lkey]
    je .x
    mov [st_lkey], bx
    mov byte [st_lchg], 1
    mov word [st_sn], 0
    mov byte [st_sfr], 0
    mov [st_t1], ax
    or dx, dx
    jnz .in
    mov byte [st_sfr], 1        ; a horizontal line: the cells above and below
    dec ax
    call .row
    mov ax, [st_t1]
    cmp ax, cx
    jae .x
    jmp short .row
.none:
    cmp word [st_lkey], 0FFFFh  ; (above or below the lattice)
    je .x
    mov byte [st_lchg], 1
    mov word [st_sn], 0
    mov byte [st_sfr], 0
    mov word [st_lkey], 0FFFFh
    ret
.in:
    cmp ax, cx
    jae .x
    push ax                     ; THE BAND'S FRAMES' COLUMNS (st_fin): a line
    push cx                     ; i, 0..LATC, where the cell either side is
    mov dl, al                  ; the class's
    shl dl, 1
    shl dl, 1
    shl dl, 1
    xor bx, bx
    mov byte [st_fcn], 0
.fi:
    mov al, dl
    add al, bl
    cmp bl, [si + STNC_LATC]
    jae .f1
    call st_inmask
    jc .fy
.f1:
    or bl, bl
    jz .fn
    dec al
    call st_inmask
    jnc .fn
.fy:
    push dx
    mov ax, [st_pw]
    mul bx
    add ax, [st_gx]
    mov di, [st_ly]
    add ax, [di + LT_AX]
    mov di, [st_fcn]
    and di, 0FFh
    shl di, 1
    mov [st_fcl + di], ax
    inc byte [st_fcn]
    pop dx
.fn:
    inc bx
    cmp bl, [si + STNC_LATC]
    jbe .fi
    pop cx
    pop ax
.row:                           ; lattice row AX (if 0 .. LATR - 1): its cells
    cmp ax, cx
    jae .x
    push cx
    mov dl, al
    shl dl, 1
    shl dl, 1
    shl dl, 1
    xor bx, bx
.i:
    cmp bl, [si + STNC_LATC]
    jae .ix
    mov al, dl
    add al, bl
    call st_inmask
    jnc .in2
    push dx
    mov ax, [st_pw]
    mul bx
    add ax, [st_gx]
    mov di, [st_ly]
    add ax, [di + LT_AX]
    mov dx, ax
    add dx, [st_pw]
    inc dx
    call .add
    pop dx
.in2:
    inc bx
    jmp short .i
.ix:
    pop cx
.x:
    ret
.add:                           ; [AX, DX): merged into the list (it is in
    mov di, [st_sn]             ; order but for a line's two rows)
    xor bp, bp
.a1:
    cmp bp, di
    jae .a3
    cmp ax, [ds:st_sl0 + bp + 2]   ; overlaps or touches one already there?
    jg .a2
    cmp dx, [ds:st_sl0 + bp]
    jl .a2
    cmp ax, [ds:st_sl0 + bp]
    jge .a4
    mov [ds:st_sl0 + bp], ax
.a4:
    cmp dx, [ds:st_sl0 + bp + 2]
    jle .a5
    mov [ds:st_sl0 + bp + 2], dx
.a5:
    ret
.a2:
    add bp, 4
    jmp short .a1
.a3:
    mov [st_sl0 + di], ax       ; (a line's second row: still in order, as
    mov [st_sl0 + di + 2], dx   ; its cells only join or extend the first's)
    add word [st_sn], 4
    ret

; st_cell - AL = a cell of the mask: its interior, one put - its label and
; count (rrship.inv_cell), the cursor's inverted, a breach a hatch
st_cell:
    mov [st_ccell], al
    mov ah, al
    and al, 7
    xor ah, al
    mov cl, 3
    shr ah, cl                  ; AL = the column, AH = the row
    push ax
    xor ah, ah
    mul word [st_pw]
    add ax, [st_gx]
    mov bx, [st_ly]
    add ax, [bx + LT_AX]
    inc ax
    mov [st_cvx], ax
    pop ax
    mov al, ah
    xor ah, ah
    mul word [st_ph]
    add ax, [st_gy]
    add ax, [bx + LT_AY]
    inc ax
    mov [st_by], ax
    mov ax, [st_pw]
    dec ax
    mov [st_bw], ax
    mov ax, [st_ph]
    dec ax
    mov [st_bh], ax
    mov ax, [st_cvx]            ; the canvas: (x & 7) + w bits a row
    and ax, 7
    add ax, [st_bw]
    add ax, 7
    mov cl, 3
    shr ax, cl
    mov [st_bss], ax
    mul word [st_bh]
    mov cx, ax
    push ds
    pop es
    mov di, st_cv
    xor al, al
    cld
    rep stosb
    mov byte [st_ink], R_VAL
    mov byte [st_pap], R_BG
    mov al, [st_ccell]
    call st_cellat
    jnc .nb
    mov byte [st_ink], R_DMG    ; A BREACH: the hatch, DMG on black
    mov di, st_cv
    mov dx, [st_bh]
    xor bx, bx
.hr:
    mov al, 0AAh
    test bl, 1
    jz .h1
    mov al, 055h
.h1:
    mov cx, [st_bss]
    rep stosb
    inc bx
    cmp bx, dx
    jb .hr
    mov si, st_s_dmg
    call .t1
    jmp short .cur
.nb:
    or al, al
    jnz .it
    mov byte [st_ink], R_LAB    ; empty: a dash
    mov si, st_s_dash
    call .t1
    jmp short .cur
.it:
    mov bl, al
    mov [st_t3], ax
    call st_item
    test byte [si + 15], ITF_MISSION
    jz .i1
    mov byte [st_ink], R_MSN
.i1:
    add si, 10                  ; the label
    call .t1
    mov al, [st_t3 + 1]         ; the count, right-aligned in three
    call st_d16
    mov di, st_vb
    mov ax, '  '
    mov [di], ax
    mov [di + 2], ax
    mov bx, si
    mov di, st_nb + 11          ; (st_d32 ends its digits there)
    sub di, si
    neg di
    add di, st_vb + 3
.i2:
    mov al, [bx]
    or al, al
    jz .i3
    mov [di], al
    inc bx
    inc di
    jmp short .i2
.i3:
    mov byte [st_vb + 3], 0
    mov si, st_vb
.t2x:
    call .t2
.cur:
    mov al, [st_ccell]          ; THE CURSOR: inverted on the hot paper
    cmp al, [st_cur]
    jne .put
    cmp byte [st_scr], 0
    je .ci
    cmp byte [st_foc], 0
    je .put
.ci:
    mov al, [st_ink]
    mov byte [st_ink], R_BG
    mov byte [st_pap], R_HOT
.put:
    mov ax, [st_cvx]
    mov [st_bx], ax
    mov word [st_bsrc], st_cv
    jmp st_blit
.t1:                            ; SI: three characters on the first line
    mov ax, [st_bh]
    sub ax, 17
    sar ax, 1
    jns .t1a
    xor ax, ax
.t1a:
    mov [st_t4], ax
    jmp short .t
.t2:                            ; ...on the second
    mov ax, [st_t4]
    add ax, 9
.t:
    mov dx, ax                  ; DX = the canvas row
    mov ax, [st_bw]
    sub ax, 24
    sar ax, 1
    jns .t0
    xor ax, ax
.t0:
    mov bx, ax                  ; BX = the first character's x in the cell
    mov cx, 3
.tc:
    lodsb
    or al, al
    jz .tx
    call st_cvg
    add bx, 8
    loop .tc
.tx:
    ret

; st_cvg - AL = a character at pixel BX, row DX of the cell's canvas (its
; x [st_cvx], [st_bss] bytes a row): ORed in, a breach's hatch cleared
; under it. Keeps BX CX DX SI
st_cvg:
    push si
    push cx
    push dx
    cmp al, 96
    jb .u
    sub al, 32
.u:
    sub al, 32
    cmp al, 64
    jb .g
    mov al, '?' - 32
.g:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    mov si, ax
    add si, RR_GLYPH_OFF
    mov ax, [st_bss]
    mul dx
    mov di, ax
    add di, st_cv
    mov ax, [st_cvx]            ; the glyph's first bit in the row
    and ax, 7
    add ax, bx
    mov cl, al
    and cl, 7
    push cx
    mov cl, 3
    shr ax, cl
    pop cx
    add di, ax
    push es
    mov es, [rr_ctx + RRC_TABLES]
    mov ch, 8
.r:
    mov al, [es:si]
    inc si
    xor ah, ah
    push ax
    mov ax, 0FF00h              ; the cell's 8 pixels cleared (the hatch)...
    shr ax, cl
    not ax
    xchg al, ah
    and [di], ax
    pop ax
    xchg al, ah                 ; ...and the glyph ORed in
    shr ax, cl
    xchg al, ah
    or [di], ax
    add di, [st_bss]
    dec ch
    jnz .r
    pop es
    pop dx
    pop cx
    pop si
    ret

; =============================================================================
; THE CARD
; =============================================================================

; st_geo - the frame's geometry: the format, the banks, the pages, the form
st_geo:
    mov al, [G(RRG_FMT)]
    mov [st_fmt], al
    mov si, st_col1
    mov bx, 1
    mov cx, [st_hpat]
    cmp al, RRF_1BPP
    je .c
    mov si, st_col4
    mov cx, [st_hpat + 4]
    cmp al, RRF_2BPP
    jne .c
    mov si, st_col2
    mov cx, [st_hpat + 2]
    inc bx
.c:
    mov [st_cols], si
    mov [st_cpb], bx
    mov al, [si + R_FRM]        ; the frames' ink the hull's: in its rows
    cmp al, [si + R_HULL]
    mov al, 0
    jne .fi
    inc ax
.fi:
    mov [st_fin], al
    mov [st_hp], cx
    push ds                     ; the two pattern buffers: solid, the hull's
    pop es
    mov di, st_pful
    mov ax, 0FFFFh
    push cx
    mov cx, 64
    cld
    rep stosw
    pop ax
    mov cx, 64
    rep stosb
    mov al, ah
    mov cx, 64
    rep stosb
    mov al, [G(RRG_BANKS)]
    xor ah, ah
    dec ax
    mov [st_bmask], ax
    inc ax
    shr al, 1
    mov [st_bsh], al
    mov ax, [G(RRG_SSTRIDE)]
    mov [st_stride], ax
    mov dx, [st_bmask]
    inc dx
    mov cl, 13
    shl dx, cl
    sub ax, dx
    mov [st_pwrap], ax
    mov ax, [G(RRG_VSEG)]
    mov [st_pg0], ax
    mov ax, [G(RRG_VSEG1)]
    cmp ax, [st_pg0]
    jne .p
    xor ax, ax
.p:
    mov [st_pg1], ax
    mov ax, [G(RRG_VX)]
    mov cl, 3
    shr ax, cl
    mov [st_vxc], ax
    mov ax, [G(RRG_VY)]
    mov [st_vy], ax
    mov si, st_lyh
    cmp word [G(RRG_SH)], 300
    jae .l
    mov si, st_lylo
.l:
    mov [st_ly], si
    ret

; st_crow - AX = a screen row -> DI = its card offset. Clobbers AX CX DX
st_crow:
    mov di, ax
    and di, [st_bmask]
    mov cl, 13
    shl di, cl
    mov cl, [st_bsh]
    shr ax, cl
    mul word [st_stride]
    add di, ax
    ret

; st_blit - THE PUT: [st_bw] x [st_bh] pixels at view [st_bx], [st_by] onto
; page 0, from a 1-bit source whose byte 0 is the view's column [st_bx] >> 3
; ([st_bsrc], [st_bss] bytes a row; 0: the pattern rows st_patb by the
; screen row's parity), ink [st_ink] on paper [st_pap] (roles). Opaque:
; every pixel of the rectangle written once, those beside it kept
st_blit:
    cmp word [st_bw], 0
    je .x0
    cmp word [st_bh], 0
    jne .go
.x0:
    ret
.go:
    inc word [st_rep + 4]
    call st_dirty
    mov bx, [st_cols]
    mov al, [st_ink]
    xlat
    mov [st_ik], al
    mov al, [st_pap]
    xlat
    mov [st_pp], al
    mov ax, [st_bx]             ; the columns, the edges' masks
    mov cx, ax
    and cl, 7
    mov dl, 0FFh
    shr dl, cl
    mov [st_lm], dl
    mov bx, ax
    mov cl, 3
    shr bx, cl                  ; BX = the first column
    add ax, [st_bw]
    dec ax
    mov cx, ax
    and cl, 7
    mov dl, 07Fh
    shr dl, cl
    not dl
    mov [st_rm], dl
    mov cl, 3
    shr ax, cl
    sub ax, bx
    inc ax
    mov [st_nc], ax
    cmp ax, 1
    jne .e
    mov al, [st_rm]
    and [st_lm], al
.e:
    add bx, [st_vxc]
    cmp byte [st_cpb], 1
    je .o
    shl bx, 1
.o:
    mov ax, [st_by]
    add ax, [st_vy]
    mov [st_sy], ax
    push bx
    call st_crow
    pop bx
    add di, bx
    mov bx, st_r1
    cmp byte [st_fmt], RRF_1BPP
    je .f
    mov bx, st_r4
    cmp byte [st_fmt], RRF_2BPP
    jne .f
    mov bx, st_r2
    mov al, 55h                 ; CGA: the colours a whole byte of them
    mul byte [st_ik]
    mov [st_ik], al
    mov al, 55h
    mul byte [st_pp]
    mov [st_pp], al
.f:
    mov [st_rowf], bx
    mov es, [st_pg0]
    mov si, [st_bsrc]
    mov ax, [st_sy]
    and ax, [st_bmask]
    mov bx, [st_bmask]
    sub bx, ax                  ; BX = the banks after this row's in its line
    mov bp, [st_bh]
    cld
    RR_SNDPOLL                  ; (once a put: a put is a few ms at most)
.row:
    push si
    push di
    push bx
    push bp
    cmp word [st_bss], 0
    jne .rs
    test byte [st_sy], 1        ; (a pattern: its row by the screen row)
    jz .rs
    add si, 64
.rs:
    call [st_rowf]
    pop bp
    pop bx
    pop di
    pop si
    add si, [st_bss]
    inc word [st_sy]
    add di, 2000h
    dec bx
    jns .nb
    add di, [st_pwrap]
    mov bx, [st_bmask]
.nb:
    dec bp
    jnz .row
    ret

; the rows (DS:SI the source, ES:DI the card, [st_nc] columns, the edges'
; masks [st_lm], [st_rm])
st_r1:                          ; 1bpp: (bits AND (ink XOR paper)) XOR paper
    mov dl, [st_ik]
    mov dh, [st_pp]
    xor dl, dh
    mov cx, [st_nc]
    mov ah, [st_lm]
.l:
    lodsb
    and al, dl
    xor al, dh
    cmp cx, 1
    jne .m
    and ah, [st_rm]
.m:
    cmp ah, 0FFh
    je .s
    mov bl, ah
    and al, bl
    not bl
    and bl, [es:di]
    or al, bl
.s:
    stosb
    mov ah, 0FFh
    loop .l
    ret
st_r2:                          ; CGA: a column's byte -> its two card bytes
    mov dl, [st_ik]             ; through st_e16 (a word a byte value: its
    mov dh, dl                  ; pixels' mask), AND (ink XOR paper) XOR
    mov cl, [st_pp]             ; paper; the end columns read, modify, write
    mov ch, cl                  ; and the ones between stored whole
    xor dx, cx                  ; (DX = ink XOR paper, CX = paper, words)
    mov bp, [st_nc]
    mov ah, [st_lm]
    cmp bp, 1
    jne .f
    and ah, [st_rm]
.f:
    call .edge
    dec bp
    jz .x
    dec bp
    jz .lst
.mid:
    lodsb
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ax, [st_e16 + bx]
    and ax, dx
    xor ax, cx
    stosw
    dec bp
    jnz .mid
.lst:
    mov ah, [st_rm]
    call .edge
.x:
    ret
.edge:                          ; AH = the column's mask: the next byte of
    mov bl, ah                  ; the source put through it
    xor bh, bh
    shl bx, 1
    push word [st_e16 + bx]
    lodsb
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ax, [st_e16 + bx]
    and ax, dx
    xor ax, cx
    pop bx
st_rmw2:                        ; AX the two card bytes, BX their mask
    cmp bx, 0FFFFh
    je .w
    and ax, bx
    not bx
    and bx, [es:di]
    or ax, bx
.w:
    stosw
    ret
st_r4:                          ; mode 0Dh: SET/RESET, the paper through
    mov dx, 3CEh                ; the bits that are 0, the ink through those
    mov ax, 0F01h               ; that are 1 (disjoint bit masks: a pixel
    out dx, ax                  ; once); the latches loaded by a read
    mov bp, [st_nc]
    mov bh, [st_lm]
.c:
    lodsb
    cmp bp, 1
    jne .m
    and bh, [st_rm]
.m:
    mov bl, al
    mov ah, [st_pp]
    xor al, al
    out dx, ax                  ; set/reset = the paper
    mov ah, bl
    not ah
    and ah, bh
    jz .i
    mov al, 8
    out dx, ax                  ; the bit mask: the paper's pixels
    mov al, [es:di]
    mov [es:di], al
.i:
    mov ah, [st_ik]
    xor al, al
    out dx, ax                  ; set/reset = the ink
    mov ah, bl
    and ah, bh
    jz .n
    mov al, 8
    out dx, ax
    mov al, [es:di]
    mov [es:di], al
.n:
    inc di
    mov bh, 0FFh
    dec bp
    jnz .c
    mov ax, 0FF08h              ; the controller at rest: bit mask FFh,
    out dx, ax                  ; set/reset off
    mov ax, 0001h
    out dx, ax
    ret

; st_dirty - a put's rectangle (view: x [st_bx], rows [st_by], [st_bw] x
; [st_bh]) into the DIRTY one, what page 1 has not had. Keeps every register
st_dirty:
    push ax
    mov ax, [st_by]
    cmp ax, [st_dy0]
    jae .a
    mov [st_dy0], ax
.a:
    add ax, [st_bh]
    cmp ax, [st_dy1]
    jbe .b
    mov [st_dy1], ax
.b:
    mov ax, [st_bx]
    cmp ax, [st_dx0]
    jae .c
    mov [st_dx0], ax
.c:
    add ax, [st_bw]
    cmp ax, [st_dx1]
    jbe .d
    mov [st_dx1], ax
.d:
    pop ax
    ret

; st_copyall - THE DIRTY RECTANGLE, page 0 onto page 1 (nothing on a card
; with one page): a cursor's two cells and its line, not the whole view
; (nv_vcopy's argument, REGULUS-SPEC 17.9.4: a copy is a tenth of a draw)
st_copyd:
st_copyall:
    mov ax, [st_dy0]
    mov bp, [st_dy1]
    sub bp, ax
    jbe .z
    cmp word [st_pg1], 0
    je .z
    add ax, [st_vy]
    mov cx, [st_dx0]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov dx, [st_dx1]
    add dx, 7
    shr dx, 1
    shr dx, 1
    shr dx, 1
    sub dx, cx
    add cx, [st_vxc]
    call st_rcopy
.z:
    mov word [st_dy0], 0FFFFh   ; nothing dirty
    mov word [st_dx0], 0FFFFh
    xor ax, ax
    mov [st_dy1], ax
    mov [st_dx1], ax
    ret

; st_rcopy - screen rows AX.. (BP of them), columns CX.. (DX of them): page 0
; onto page 1 (Hercules: words; mode 0Dh: write mode 1, the latches)
st_rcopy:
    mov es, [st_pg1]
    push ax
    push cx
    push dx
    call st_crow
    pop dx
    pop cx
    pop ax
    add di, cx
    and ax, [st_bmask]
    mov bx, [st_bmask]
    sub bx, ax
    mov ax, 0105h
    call .wm
    mov al, [st_fmt]
    sub al, RRF_PLANAR16
    cmp al, 1
    sbb al, al                  ; AL nonzero: mode 0Dh
    cld
.r:
    RR_SNDPOLL
    push di
    mov si, di
    mov cx, dx
    push ds
    mov ds, [st_pg0]
    or al, al
    jnz .lb
    shr cx, 1
    rep movsw
    adc cx, cx
.lb:
    rep movsb
    pop ds
    pop di
    add di, 2000h
    dec bx
    jns .nb
    add di, [st_pwrap]
    mov bx, [st_bmask]
.nb:
    dec bp
    jnz .r
    mov ax, 0005h
.wm:
    cmp byte [st_fmt], RRF_PLANAR16
    jne .wx
    push dx
    mov dx, 3CEh
    out dx, ax
    pop dx
.wx:
    ret

; --- strings ------------------------------------------------------------------
st_s0:      db 0
st_s_arm:   db 'ARM', 0
st_s_pwr:   db 'PWR', 0
st_s_sbw:   db 'SBW', 0
st_s_gun:   db 'GUN', 0
st_s_alt:   db 'ALT', 0
st_s_beam:  db 'BEAM', 0
st_s_bolt:  db 'BOLT', 0
st_s_msl:   db 'MSL', 0
st_s_spd:   db 'SPD', 0
st_s_trn:   db 'TRN', 0
st_s_cgo:   db 'CGO', 0
st_s_cred:  db 'CREDITS', 0
st_s_run:   db 'RUN', 0
st_s_jumps: db 'JUMPS', 0
st_s_kills: db 'KILLS', 0
st_s_cr:    db 'CR', 0
st_s_new:   db 'NEW', 0
st_s_hull:  db 'HULL', 0
st_s_brk:   db 'BREACH', 0
st_s_tabs:  db ' HOLD  SHIP  PARTS', 0
st_s_stn:   db ' STATION', 0
st_tabat:   db 1, 5, 7, 11, 13, 18
st_s_dmg:   db 'DMG', 0
st_s_dash:  db ' - ', 0
st_s_dbrk:  db 'BREACHED: REPAIR IT', 0
st_s_dempty: db 'EMPTY', 0
st_s_t:     db 'T', 0
st_s_msn:   db 'MISSION', 0
st_s_keep:  db 'KEEP', 0
st_s_cr2:   db 'CR', 0
st_s_ej:    db 'EJECT ', 0
st_s_yn:    db '? Y/N', 0
st_s_cmsn:  db 'CANCELS ITS MISSION! Y/N', 0
st_s_ckeep: db 'IT IS YOURS. EJECT? Y/N', 0
st_s_ejd:   db 'EJECTED ', 0
st_s_full:  db 'THE POD IS FULL', 0
st_s_noroom: db 'NO LOOT RECORD FREE', 0
st_s_dchoose: db 'ENTER: CHOOSE A STACK', 0
st_s_dnone: db 'NOTHING TO REPAIR', 0
st_s_drep:  db 'REPAIR ALL ', 0
st_s_dleave: db 'ENTER: LEAVE THE DOCK', 0
st_s_nfs:   db 'NOT FOR SALE', 0
st_s_sell:  db 'SELL ', 0
st_s_finv:  db 'E:EJECT TAB I:CLOSE', 0
st_s_fstn:  db 'ENTER:CHOOSE ESC:OUT', 0
st_s_fsell: db 'ENTER:SELL ESC:MENU', 0
st_mnames:  dw st_m0, st_m1, st_m2, st_m3, st_m4, st_m5, st_m6
st_m0:      db 'BUY', 0
st_m1:      db 'SELL', 0
st_m2:      db 'REPAIR', 0
st_m3:      db 'REARM', 0
st_m4:      db 'OUTFIT', 0
st_m5:      db 'MISSIONS', 0
st_m6:      db 'LEAVE', 0
st_whys:    dw st_w0, 0, 0, st_w3, st_w4, st_w5
st_w0:      db 'NO MARKET HERE YET', 0
st_w3:      db 'NO MUNITIONS YET', 0
st_w4:      db 'NO OUTFITTER YET', 0
st_w5:      db 'NO MISSIONS YET', 0
st_s_phull: db 'HULL    ', 0
st_s_pshd:  db 'SHIELD  ', 0
st_s_pnrg:  db 'ENERGY  ', 0
st_s_parm:  db 'ARMOUR  ', 0
st_s_pplant: db 'PLANT   ', 0
st_s_pdrv:  db 'DRIVE   ', 0
st_s_pmass: db 'MASS    ', 0
st_s_pflr:  db 'FLARES  ', 0
st_s_pslots: db 'GUN    ', 'ALT    ', 'PLANT  ', 'DRIVE  ', 'ARMOUR ', 'SHIELD '
st_s_routes: db 'BAL', 0, 'SHD', 0, 'WPN', 0

st_pnames:  db FS_PNAMES        ; rrship CLASS_NAMES (rrsim's generated table,
                                ; SHL's sh_pnames'), 7 a class
; --- the generated tables (tools/rrship.py stn) -------------------------------
%include "rrstn.inc"
%if (stn_items - st_pnames) != 7 * STN_NCLASS
 %error "rrstn: a name of 7 a class in FS_PNAMES, the tables' classes"
%endif
%if FSS_SIZE != STN_STATSZ
 %error "rrstn: the stat block rrship derives is FLT's (FSS_SIZE)"
%endif
%if STNP_KIND != STNP_SIZE - 11 || STNC_GUN + 1 != STNC_ALT
 %error "rrstn: the part's kind and the class's mounts are where st_fit reads them"
%endif

; --- bss ------------------------------------------------------------------------
ST_CPANW    equ 28              ; a panel line's cache: 14 + 14
ST_CACHE    equ 25 * ST_CPANW + 2 * 56 + 2 * 42 + 2 * 20
st_rep      equ rr_image_end    ; THE REPORT: dw frames, keys, puts
st_lmode    equ st_rep + 6
st_gen      equ st_lmode + 1
st_scr      equ st_gen + 1
st_arm      equ st_scr + 1
st_kany     equ st_arm + 1
st_gone     equ st_kany + 1
st_tab      equ st_gone + 1
st_cur      equ st_tab + 1
st_ask      equ st_cur + 1
st_sel      equ st_ask + 1
st_foc      equ st_sel + 1
st_fmt      equ st_foc + 1
st_bsh      equ st_fmt + 1
st_ink      equ st_bsh + 1
st_pap      equ st_ink + 1
st_ik       equ st_pap + 1      ; (st_ik, st_pp: one word)
st_pp       equ st_ik + 1
st_lm       equ st_pp + 1
st_rm       equ st_lm + 1
st_role     equ st_rm + 1
st_inv      equ st_role + 1
st_latt      equ st_inv + 1
st_vat      equ st_latt + 1
st_lalg     equ st_vat + 1
st_fdrv     equ st_lalg + 1
st_sfr      equ st_fdrv + 1
st_ccell    equ st_sfr + 1
st_rbrk     equ st_ccell + 1
st_fgun     equ st_rbrk + 1     ; db x 2: the mounts' kinds
st_cols     equ st_fgun + 2
st_cpb      equ st_cols + 2
st_hp       equ st_cpb + 2
st_bmask    equ st_hp + 2
st_stride   equ st_bmask + 2
st_pwrap    equ st_stride + 2
st_pg0      equ st_pwrap + 2
st_pg1      equ st_pg0 + 2
st_vxc      equ st_pg1 + 2
st_vy       equ st_vxc + 2
st_ly       equ st_vy + 2
st_cls      equ st_ly + 2
st_mask     equ st_cls + 2      ; dd
st_gx       equ st_mask + 4
st_gy       equ st_gx + 2
st_pw       equ st_gy + 2
st_ph       equ st_pw + 2
st_poly     equ st_ph + 2
st_bx       equ st_poly + 2
st_by       equ st_bx + 2
st_bw       equ st_by + 2
st_bh       equ st_bw + 2
st_bsrc     equ st_bh + 2
st_bss      equ st_bsrc + 2
st_nc       equ st_bss + 2
st_sy       equ st_nc + 2
st_rowf     equ st_sy + 2
st_t0       equ st_rowf + 2
st_t1       equ st_t0 + 2
st_t2       equ st_t1 + 2
st_t3       equ st_t2 + 2
st_t4       equ st_t3 + 2
st_lx       equ st_t4 + 2
st_ly0      equ st_lx + 2
st_ln       equ st_ly0 + 2
st_lc       equ st_ln + 2
st_lab      equ st_lc + 2
st_val      equ st_lab + 2
st_fmass    equ st_val + 2
st_fplant   equ st_fmass + 2
st_farm     equ st_fplant + 2
st_fshd     equ st_farm + 2
st_cargo    equ st_fshd + 2
st_ff       equ st_cargo + 2
st_fspd     equ st_ff + 2
st_ftrn     equ st_fspd + 2
st_rcr      equ st_ftrn + 2     ; dd
st_rhull    equ st_rcr + 4
st_rdmg     equ st_rhull + 2    ; dd
st_cvx      equ st_rdmg + 4
st_rx1      equ st_cvx + 2
st_gy0      equ st_rx1 + 2
st_ry       equ st_gy0 + 2
st_pos      equ st_ry + 2
st_gend     equ st_pos + 2
st_hn       equ st_gend + 2
st_sn       equ st_hn + 2
st_y2       equ st_sn + 2
st_pp0      equ st_y2 + 2
st_xl       equ st_pp0 + 2
st_xr       equ st_xl + 2
st_ax2      equ st_xr + 2
st_ay2      equ st_ax2 + 2
st_hl       equ st_ay2 + 2      ; 16 x 4: the hull's intervals
st_sl0      equ st_hl + 64      ; 16 x 4: the lattice's
st_nb       equ st_sl0 + 64     ; 12: a number's digits
st_vb       equ st_nb + 12      ; 16: a value made
st_db       equ st_vb + 16      ; 64: the detail line made
st_tb       equ st_db + 64      ; 64: a line's characters
st_ta       equ st_tb + 64      ; 64: ...its attributes
st_pful     equ st_ta + 64      ; 128: a solid span's two rows, FFh
st_phul     equ st_pful + 128   ; 128: the hull's two rows (st_hpat's)
ST_RMAX     equ 42              ; the right part's columns at most (Hercules)
st_rd       equ st_phul + 128   ; AN AREA ROW: the hull's bits, writable, and
st_rw       equ st_rd + ST_RMAX ; the frames' bits (solid: CGA's and the
st_rf       equ st_rw + ST_RMAX ; Hercules's frame ink is the hull's)
st_tw       equ st_rf + ST_RMAX ; THE BAND'S TEMPLATE: writable, frames
st_tf       equ st_tw + ST_RMAX
st_pd       equ st_tf + ST_RMAX ; THE PENDING ROWS' (alike, put as one)
st_pmw       equ st_pd + ST_RMAX
st_pf       equ st_pmw + ST_RMAX
st_rnc      equ st_pf + ST_RMAX ; dw the right part's columns
st_pqy      equ st_rnc + 2      ; dw the pending rows' first, dw how many
st_pqh      equ st_pqy + 2
st_mpat     equ st_pqh + 2      ; db the row's hull pattern
st_mpw      equ st_mpat + 2     ; dw CGA: the hull run's two card bytes
st_lkey     equ st_mpw + 2      ; dw the last area row's key (st_lat)
st_dy0      equ st_lkey + 2     ; dw x 4: THE DIRTY RECTANGLE, view rows
st_dy1      equ st_dy0 + 2      ;   [dy0, dy1), x [dx0, dx1)
st_dx0      equ st_dy1 + 2
st_dx1      equ st_dx0 + 2
st_fin      equ st_dx1 + 2      ; db 1: the frames are in the hull's rows
st_fcn      equ st_fin + 1      ; db the frames' columns of the band
st_fcl      equ st_fcn + 1      ; 9 x dw: their view x (st_lat)
st_lchg     equ st_fcl + 18     ; db st_lat made the band afresh
st_pkey     equ st_lchg + 1     ; dw the pending rows' band (st_lkey)
st_blk      equ st_pkey + 2      ; db a run of spaces (st_run1)
st_ohd      equ st_blk + 2      ; dd the breaches before a REPAIR
st_ci       equ st_ohd + 4      ; db the class's index
st_nmb      equ st_ci + 2       ; 8: its name, NUL-ended
st_fsv      equ st_nmb + 8      ; 640: the foot strip's pixels (st_fxfer)
st_pts      equ st_fsv + 640      ; THE OUTLINE'S POINTS: dw polygons; each dw
ST_PTSZ     equ 2 + 16 * 2 + 64 * 4 ; points, then dw x, y a point
st_np       equ st_pts + ST_PTSZ ; dw the polygons
st_ne       equ st_np + 2       ; dw THE EDGES (st_edges): how many, then
st_edg      equ st_ne + 2       ;   ST_ESZ bytes each
st_pxl      equ st_edg + ST_NEDGE * ST_ESZ ; dw a polygon: its row's least x
st_pxr      equ st_pxl + ST_NPOLY * 2      ;   ...and greatest
st_cache    equ st_pxr + ST_NPOLY * 2 ; THE ROWS' CACHES: the panel's lines, the
st_cpan     equ st_cache        ; title, the detail line, the foot
st_ctit     equ st_cpan + 25 * ST_CPANW
st_cdet     equ st_ctit + 2 * 56
st_cfoot    equ st_cdet + 2 * 42
st_cv       equ st_cache + ST_CACHE ; THE CANVAS: a run's glyphs, a cell
ST_CVSZ     equ 11 * 56         ; (a Hercules cell: 81 px wide, 56 rows)
ST_BSS      equ st_cv + ST_CVSZ - rr_image_end
    RR_MODULE_END ST_BSS
