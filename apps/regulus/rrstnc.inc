; =============================================================================
; os8088 - apps/regulus/rrstnc.inc - THE STATION'S CORE: the view's drawing
; (the geometry, the blits, the text run, the foot strip's key line), the
; items, the hold and the fitted ship (st_item, st_fit, st_hput1, st_fit1,
; the derived ship's st_pstat and the docked cockpit's st_hud) and the
; station record (st_srec) - what the station's screens and the pages and
; talks both reach. STN's source (REGULUS-SPEC 19.13.4, RR_ABI 146), called
; near. (RR_ABI 117-123 it was assembled into STN and TLK alike, 19.13.2;
; 124-145 it was STC, slot M6, one copy both far-called, 19.13.3.)
; =============================================================================

                                    ; REGULUS-SPEC 20): the backstory, a hail


; (rrstnrec.inc's sr_find, sr_make: NAV's, through its state rows - st_nvx)


; --- the roles' colours, by format (Hercules 0/0FFh, CGA 2-bit, mode 0Dh) ----
                                ; hull's rows (st_hrow) write black as 0

; --- the two screen forms (REGULUS-SPEC 19.14), view pixels ------------------

; st_arrow - AX = a key -> AL = 'u', 'd', 'l', 'r' or 0
st_arrow:                       ; (by SCANCODE: the keypad's with Num
    mov al, 'u'                 ; Lock on too, 19.12.2)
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
; st_pnmask - (REGULUS-SPEC 19.4.1) THE HOLD'S CELLS into st_mask
; (rrship.hold_mask): [st_ci]'s mask, and PANNIER's two (STNC_PMASK) when a
; PANNIER sits in a utility slot. AL = a utility slot (0, 1) counted EMPTY
; (rrship.bay_lost: what a removal from it leaves), any other value none.
; -> DX:AX the cells that slot's removal LOSES (0: none), ES = STATE.
; Clobbers BX CX SI
st_pnmaskf:                     ; (size pass 3) AL = 0FFh: the hold's cells as they are
    mov al, 0FFh
st_pnmask:
    mov cl, al                  ; CL = the slot left out
    mov al, [st_ci]
    mov ah, STNC_SIZE
    mul ah
    mov si, ax
    add si, stn_classes
    mov ax, [si + STNC_MASK]
    mov [st_mask], ax
    mov ax, [si + STNC_MASK + 2]
    mov [st_mask + 2], ax
    call st_ess
    xor bx, bx                  ; BL = the slots holding a PANNIER, a bit
    cmp byte [es:SHIP + RRSH_UTIL], STN_NUPANNIER   ; each (no class's stock
    jne .a                      ; is one: the record's id says it)
    inc bx
.a:
    cmp byte [es:SHIP + RRSH_UTIL + 1], STN_NUPANNIER
    jne .b
    or bl, 2
.b:
    mov ax, [si + STNC_PMASK]
    mov dx, [si + STNC_PMASK + 2]
    or bl, bl
    jz .z                       ; none fitted: nothing added, nothing lost
    cmp cl, 1
    ja .k
    mov ch, 1                   ; the slot left out the only PANNIER: its
    shl ch, cl                  ; cells LOST, not added
    cmp bl, ch
    je .x
.k:
    or [st_mask], ax
    or [st_mask + 2], dx
.z:
    xor ax, ax
    xor dx, dx
.x:
    ret

; st_cellat - AL = a cell -> the same
st_cellat:
    push bx
    push es
    call st_ess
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

; st_item - BL = an item -> SI = its record (stn_items). Keeps BX. An
; UPGRADED INSTANCE (240 + n: rrship.item) is its ARMOURY entry's bare
; item's record copied (st_irec), stack 1, its value the bare one's and
; half its upgrades'; [st_ibase] that item, [st_iups] the upgrades as read
st_itemf:                       ; (size pass 3) BL = [st_fitem], [st_t3]
    mov bl, [st_fitem]
    jmp short st_item
st_item3:
    mov bl, [st_t3]
    jmp short st_item
st_itemp:
    mov bl, [st_pit]
    jmp short st_item
st_itema:                       ; (AL the item: BL = AL, then the same)
    mov bl, al
st_item:
    push ax
    cmp bl, STN_NIARM
    jae .inst
    mov al, bl
    cmp al, STN_IMSN0           ; (REGULUS-SPEC 24.12) a MISSION CRATE,
    jb .row                     ; I_MSN0 + slot: CRATE's row
    mov al, STN_ICRATE
.row:
    mov ah, STN_ITEMSZ
    mul ah
    add ax, stn_items
    mov si, ax
    pop ax
    ret
.inst:
    push bx
    push cx
    push dx
    push di
    push es
    mov al, bl
    sub al, STN_NIARM
    xor dx, dx
    xor cl, cl                  ; CL = the bare item (0: nothing known)
    cmp al, STN_NARMN
    jae .b
    mov ah, RRARM_SIZE
    mul ah
    mov si, ax
    call st_ess
    mov ax, [es:RRST_RUN + RRRN_ARMOURY + si + RRARM_ROUNDS]
    mov [st_irnd], ax           ; (its ROUNDS: RR_ABI 85)
    mov al, [es:RRST_RUN + RRRN_ARMOURY + si]
    mov dx, [es:RRST_RUN + RRRN_ARMOURY + si + 1]
    test al, STN_NARMPART
    jz .w
    and al, 7Fh
    jz .b
    cmp al, STN_NPART
    jae .b
    add al, STN_NIP0
    mov cl, al
    jmp short .b
.w:
    or al, al
    jz .b
    cmp al, RRW_N
    jae .b
    mov bl, al
    mov ah, RRW_ROWSZ
    mul ah
    mov si, ax
    cmp byte [si + rrw_row + RRWR_FORM], RRWT_AUTO
    je .b
    mov cl, bl
    add cl, STN_NIW0
.b:
    mov [st_ibase], cl
    mov ah, 0                   ; (the bytes as a reader takes them: a weapon's caps)
    mov al, dl
    call st_uclean
    mov dl, al
    mov al, dh
    call st_uclean
    mov dh, al
    mov [st_iups], dx
    mov al, cl
    mov ah, STN_ITEMSZ
    mul ah
    add ax, stn_items
    mov si, ax
    push ds
    pop es
    mov di, st_irec
    mov cx, STN_ITEMSZ
    cld
    rep movsb
    mov byte [st_irec + 14], 1
    call st_upval
    shr ax, 1
    add [st_irec + 18], ax
    mov si, st_irec
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; TEXT: a line in st_tb (characters) and st_ta (attributes: ink | paper << 4
; | A_GREY), put through a CACHE of what the card shows - only the cells that
; differ are drawn, as runs of one attribute (REGULUS-SPEC 15.8's idea)
; =============================================================================

; st_tput - AX = view x (a multiple of 8), BX = view y, CX = cells, SI -> its
; cache (2 x CX bytes: characters, attributes), 0 none
st_tput0:                       ; (size pass 3) SI = 0: no cache
    xor si, si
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
    mov dx, bx                  ; a RUN from BX: its cells differ (and on
.r:                             ; mode 0Dh share an attribute)
    inc dx
    cmp dx, [st_ln]
    jae .rr
    mov al, [st_ta + bx]
    xchg bx, dx
    cmp al, [st_ta + bx]
    je .rs
    cmp byte [st_fmt], RRF_PLANAR16 ; (1bpp's and CGA's runs take any
    je .rx                      ; attributes: st_run1)
.rs:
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

; st_run1 - cells BX .. DX - 1 of the line IN ONE PASS (19.14.3): each cell's
; eight rows made into CARD bytes once - straight from the glyph through the
; format's table and its attribute's AND and XOR, a space its paper - into a
; canvas of rows (st_cv, ST_TSTR bytes a row), then each row put with one
; REP MOVS (st_tblt): a text cell is a whole card column, so no mask and no
; read. 1bpp and CGA take a run of any attributes (st_tput: the AND and XOR
; made again where the attribute changes); mode 0Dh's run is one attribute,
; its colours the set/reset and the map mask's (st_tblt). The cache told.
st_run1:
    mov [st_t1], bx
    mov [st_t2], dx
    mov es, [rr_ctx + RRC_TABLES]
    mov bp, bx                  ; BP = the cell, DI its canvas column
    mov di, st_cv
    mov byte [st_tla], 0FFh     ; (no attribute made yet)
                                ; (falls into st_tc)

; THE CELL LOOP (st_tc), one for both formats since the size pass
; (2026-12): a cell's glyph is found once, its eight rows made by the
; format (a byte a cell: 1bpp, mode 0Dh - [st_cpb] 1; CGA's words - 2)
st_tc:
    mov al, [ds:bp + st_tb]
    mov ah, [ds:bp + st_ta]
    mov si, [st_lc]             ; (the cache, as we go)
    or si, si
    jz .c1
    mov [ds:bp + si], al
    add si, [st_ln]
    mov [ds:bp + si], ah
.c1:
    cmp ah, [st_tla]
    je .c2
    call st_tatt
.c2:
    cmp al, ' '
    je .sp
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
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, RR_GLYPH_OFF
    mov si, ax
    call st_gsh
    xor bh, bh
    cmp byte [st_tgr], 0
    jne .gy
    cmp byte [st_cpb], 1
    jne .g2
 %assign st_r 0
 %rep 8
    mov al, [es:si + st_r]
    and al, dl
    xor al, dh
    mov [di + st_r * ST_TSTR], al
  %assign st_r st_r + 1
 %endrep
    jmp .n
.g2:
 %assign st_r 0
 %rep 8
    mov bl, [es:si + st_r]
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
    and ax, dx
    xor ax, cx
    mov [di + st_r * ST_TSTR], ax
  %assign st_r st_r + 1
 %endrep
.n:
    add di, [st_cpb]
    inc bp
    cmp bp, [st_t2]
    jb st_tc
    jmp st_tblt
.sp:                            ; a space: its paper
    cmp byte [st_cpb], 1
    jne .s2
 %assign st_r 0
 %rep 8
    mov [di + st_r * ST_TSTR], dh
  %assign st_r st_r + 1
 %endrep
    jmp short .n
.s2:
 %assign st_r 0
 %rep 8
    mov [di + st_r * ST_TSTR], cx
  %assign st_r st_r + 1
 %endrep
    jmp short .n
.gy:                            ; GREYED: a checker of it, AAh on its even
    push di                     ; rows, 55h on its odd
    mov ah, 0AAh
.gr:
    mov al, [es:si]
    inc si
    and al, ah
    cmp byte [st_cpb], 1
    jne .gr2
    and al, dl
    xor al, dh
    mov [di], al
    jmp short .gn
.gr2:
    push ax
    mov bl, al
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
    and ax, dx
    xor ax, cx
    mov [di], ax
    pop ax
.gn:
    add di, ST_TSTR
    not ah
    cmp di, st_cv + 8 * ST_TSTR
    jb .gr
    pop di
    jmp .n

; st_gsh - ES:SI -> a glyph in TABLES: with [st_sh1] (the panel's lines,
; 19.14.5) ES:SI -> its copy a pixel right (its eighth column is blank), so
; the view's left frame has a blank column beside the first. Keeps all but
; ES SI
st_gsh:
    mov es, [rr_ctx + RRC_TABLES]
    cmp byte [st_sh1], 0
    je .x
    push ax
    push bx
    xor bx, bx
.l:
    mov al, [es:si + bx]
    shr al, 1
    mov [st_gsb + bx], al
    inc bx
    cmp bl, 8
    jb .l
    pop bx
    pop ax
    push ds
    pop es
    mov si, st_gsb
.x:
    ret


; st_tatt - AH = an attribute -> the cell loop's AND and XOR: 1bpp DL, DH;
; CGA DX, CX (words: a colour in every pixel); mode 0Dh DL FFh and DH 0 (the
; glyph) or FFh (its inverse: an ink with no plane the paper has not, 15.8's
; st_tblt) - and [st_tgr] the checker (not on mode 0Dh, which has a grey).
; Keeps AX BX SI DI BP
st_tatt:
    push ax
    push bx
    mov [st_tla], ah
    mov bx, [st_cols]
    mov al, ah
    and al, 0Fh
    xlat
    mov dl, al                  ; DL = the ink's colour
    mov al, ah
    mov cl, 4
    shr al, cl
    and al, 7
    xlat
    mov dh, al                  ; DH = the paper's
    and ah, A_GREY
    mov al, [st_fmt]
    cmp al, RRF_PLANAR16
    jne .g
    xor ah, ah
.g:
    mov [st_tgr], ah
    cmp al, RRF_2BPP
    je .c
    cmp al, RRF_1BPP
    je .h
    mov [st_tvc], dx            ; MODE 0Dh: the colours for the put
    not dh
    and dh, dl                  ; (the ink's planes the paper has not)
    neg dh
    sbb dh, dh
    not dh                      ; DH = FFh: none, the inverse
    mov dl, 0FFh
    jmp short .x
.h:
    xor dl, dh                  ; 1bpp: AND ink XOR paper, XOR paper
    jmp short .x
.c:
    mov al, 55h                 ; CGA: the colours a whole byte of them
    mul dh
    mov ah, al
    mov cx, ax                  ; CX = the paper's
    mov al, 55h
    mul dl
    mov ah, al
    xor ax, cx
    mov dx, ax                  ; DX = ink XOR paper
.x:
    pop bx
    pop ax
    ret

; st_tblt - THE RUN PUT: cells [st_t1] .. [st_t2] - 1 of the line from the
; canvas, a row at a time (REP MOVS), [st_th] rows. On mode 0Dh the planes
; the ink and the paper share by set/reset, the rest by the map mask: the
; canvas is the glyph where the ink has a plane the paper has not (and,
; where the paper has one the ink has not too, the canvas inverted and put
; again on those planes alone), else its inverse
st_tblt:
    mov ax, [st_t1]
    mov cl, 3
    shl ax, cl
    add ax, [st_lx]
    mov [st_bx], ax
    mov ax, [st_ly0]
    mov [st_by], ax
    mov ax, [st_t2]
    sub ax, [st_t1]
    mov [st_nc], ax
    shl ax, cl
    mov [st_bw], ax
    mov ax, [st_th]
    mov [st_bh], ax
    inc word [st_rep + 4]
    call st_snd
    mov cl, 3
    mov ax, [st_nc]
    mov bx, [st_bx]
    shr bx, cl
    add bx, [st_vxc]
    cmp byte [st_cpb], 1
    je .o
    shl ax, 1
    shl bx, 1
.o:
    mov [st_nc], ax             ; (card bytes a row from here)
    push bx
    mov ax, [st_by]
    add ax, [st_vy]
    call st_crow
    pop bx
    add di, bx
    mov [st_rdi], di
    mov es, [st_pg0]
    cld
    cmp byte [st_fmt], RRF_PLANAR16
    jne st_trows
.v:
    mov ax, [st_tvc]            ; AL the ink, AH the paper
    mov bl, al
    xor bl, ah
    not bl
    and bl, 0Fh                 ; BL = the planes they share
    mov bh, ah
    not bh
    and bh, al                  ; BH = the ink's the paper has not
    mov dx, 3CEh
    push ax
    mov ah, al
    xor al, al
    out dx, ax                  ; set/reset: the ink (on the shared planes)
    mov ah, bl
    mov al, 1
    out dx, ax                  ; ...enabled there
    pop ax
    mov dl, 0C4h                ; the map mask: all but the paper's own
    mov cl, al
    not cl
    and cl, ah                  ; CL = the paper's the ink has not
    mov ah, cl
    or bh, bh
    jnz .v1
    xor ah, ah                  ; (none of the ink's: one pass, the inverse)
.v1:
    not ah
    and ah, 0Fh
    mov al, 2
    out dx, ax
    push bx
    push cx
    call st_trows
    pop cx
    pop bx
    or bh, bh                   ; THE PAPER'S OWN PLANES: the canvas inverted,
    jz .vx                      ; on them alone
    or cl, cl
    jz .vx
    push cx
    mov si, st_cv
.vi:
    not word [si]
    inc si
    inc si
    cmp si, st_cv + 8 * ST_TSTR
    jb .vi
    mov dx, 3CEh
    mov ax, 0001h
    out dx, ax
    pop cx
    mov dl, 0C4h
    mov ah, cl
    mov al, 2
    out dx, ax
    call st_trows
.vx:
    mov dx, 3C4h                ; the controller at rest
    mov ax, 0F02h
    out dx, ax
    mov dl, 0CEh
    mov ax, 0001h
    out dx, ax
    ret

; st_trows - the canvas's [st_th] rows, [st_nc] card bytes each, onto the
; card from [st_rdi] (ES the page), stepped a bank on, a line on
st_trows:
    mov di, [st_rdi]
    mov ax, [st_by]
    add ax, [st_vy]
    mov bx, [st_bmask]
    and bx, ax
    xor bx, [st_bmask]
    mov si, st_cv
    mov dx, [st_th]
.r:
    push si
    push di
    mov cx, [st_nc]
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop di
    pop si
    add si, ST_TSTR
    call st_bsol.nx             ; (DI a row on)
    dec dx
    jnz .r
    ret

; st_tclr - st_tb CX spaces in attribute AL (st_tclrv: AT_VAL; st_tclrp:
; [st_pcells] of them, AT_VAL - size pass 3, the sequence once)
st_tclrp:
    mov cx, [st_pcells]
st_tclrv:
    mov al, AT_VAL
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

; st_slen - DS:SI -> CX = its length (st_dblen: st_db's, SI = st_db)
st_dblen:
    mov si, st_db
st_slen:
    mov cx, -1
.l:
    inc cx
    mov bx, si
    add bx, cx
    cmp byte [bx], 0
    jne .l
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
                                    ; the values' white, no checker (19.14)

; st_srec - THE STATION RECORD (rrship.sys_station, station_rec): from
; STATE's system record (RRST_SYS) and the link's RRSL_STN (the station's
; POI + 1; 0 the record's first station) - the services NOT offered (the
; record's, the link's RRSL_SVC ORed in: st_svc), the price level and the
; services' units, the market's stock, the name. In flight: the level 100,
; so the units are the base prices (the panel's FIX)
st_srec:
    mov word [st_lvl], 100
    mov byte [st_spct], STN_NSELLEQ ; (19.18.16.2) the band 0's
    xor ax, ax
    mov [st_tnk], al            ; (F2) not the tanker
    mov [st_surf], al           ; (28.12.5) not a settled planet
    mov [st_yard], al           ; (no station, no yard: 19.18.12)
    call st_scr0
    jne .stn
    jmp .units
.stn:
    call st_ess
    mov al, [es:RRST_SYS + 13]  ; THE DANGER TIER (the record's byte 13)
    cmp al, STN_NTIERMAX
    jbe .t
    mov al, STN_NTIERMAX
.t:
    mov [st_tier], al
    mov cl, [es:RRST_SYS + 3]   ; the record's POIs: the first station (DL)
    mov dl, 0FFh
    xor bx, bx
    mov si, RRST_SYS + 16
.f:
    cmp bl, cl
    jae .fx
    cmp byte [es:si + 5], STN_NKSTATION
    jne .fn
    cmp dl, 0FFh
    jne .fn
    mov dl, bl
.fn:
    add si, 16
    inc bx
    jmp short .f
.fx:
    push es
    call st_esc
    mov al, [es:RRSL + RRSL_STN]
    mov ah, [es:RRSL + RRSL_SVC]
    pop es
    mov [st_lsvc], ah
    cmp al, RRSL_TANKER         ; (F2, 17.8.2) THE TANKER: no POI, its name
    jne .ft
    mov [st_tnk], al
    jmp .none
.ft:
    mov dh, dl                  ; DH = the station: the link's, or the first
    or al, al
    jz .p
    dec ax
    mov dh, al
    cmp al, cl
    jb .zs19
.zj19: jmp .none
.zs19:
    mov bl, al
    xor bh, bh
    call st_poi
    mov ah, [es:bx + 5]
    cmp ah, STN_NKSTATION
    je .p
    cmp ah, STN_NKPLANET        ; (28.12.5) A PLANET: a landing's - its
    jne .gt                     ; SURFACE RECORD (rrship.surface_rec)
    mov byte [st_surf], 1
    mov byte [st_skind], 0      ; (a ROCK a CAMP, a WORLD a COLONY)
    cmp word [es:bx + 6], SF_RWORLD
    jb .p
    inc byte [st_skind]
    jmp short .p
.gt:
    cmp ah, STN_NKGATE          ; (17.12.7) a GATE speaks too: the gate
    jne .zj19                   ; controller's talk
.p:
    cmp dh, 0FFh
    je .zj19
    mov [st_spoi], dh           ; A STATION: its model, faction, home, name
    mov bl, dh
    xor bh, bh
    call st_poi
    mov al, [es:bx + 8]
    mov [st_smod], al
    mov al, [es:bx + 10]
    cmp byte [es:bx + 5], STN_NKSTATION
    je .sf
    mov al, [es:RRST_SYS + 14]  ; (17.12.7) a gate's: the system's PRIMARY,
.sf:                            ; whose dockmaster's face it shows
    mov [st_sfac], al
    xor al, al                  ; (27.5) bit 0: the system's FIRST station,
    cmp dh, dl                  ; bit 1: the run's home node's (27.6.1: 3 the
    jne .h0                     ; start station, 2 the home's others)
    inc ax
.h0:
    cmp byte [es:bx + 5], STN_NKSTATION ; (a GATE's talk: no stock)
    jne .h
    mov ah, [es:RRST_RUN + RRRN_NODE]
    cmp ah, [es:RRST_RUN + RRRN_GAL + 1]
    jne .h
    or al, 2
.h:
    mov [st_shome], al
    mov al, [es:RRST_SYS + 3]   ; ITS NAME: the names after the POIs, the
    xor ah, ah                  ; zones and the encounter tables
    mov cx, 16
    mul cx
    mov si, ax
    mov al, [es:RRST_SYS + 4]
    mov cl, 8
    mul cl
    add si, ax
    mov al, [es:RRST_SYS + 5]
    mov cl, 16
    mul cl
    add si, ax
    mov al, [st_spoi]
    mov cl, 8
    mul cl
    add si, ax
    add si, RRST_SYS + 16
    mov byte [st_sname], ' '
    mov di, st_sname + 1
    mov cx, 8
.n:
    mov al, [es:si]
    inc si
    mov [di], al
    inc di
    loop .n
    mov byte [di], 0
    jmp short .seed
.none:
    mov byte [st_spoi], STN_NNOPOI
    xor ax, ax
    mov [st_smod], al
    mov [st_sfac], al
    mov [st_shome], al
    push ds
    pop es
    mov si, st_s_stn
    mov di, st_sname
    mov cx, 9
    cld
    call st_tnk0
    je .nm
    mov si, st_s_tnk            ; (F2) the TANKER's name
.nm:
    rep movsb                   ; (CX 0 after the tanker's)
    call st_ess
.seed:
    mov al, [st_spoi]           ; rrgal.mix(seed, poi): seed ^ poi x 40503,
    xor ah, ah                  ; three LCG steps
    mov dx, 40503
    mul dx
    xor ax, [es:RRST_SYS + 10]
    mov [st_sd], ax
    call st_lcg
    call st_lcg
    call st_lcg
    mov ax, [st_sd]
    mov [st_sseed], ax
    xor bx, bx                  ; THE SERVICES, a draw each: offered under
    mov si, st_odds             ; its odds, else its bit
.sv:
    call st_lcg
    cmp al, [si]
    jb .s1
    or bl, [si + 1]
.s1:
    inc si
    inc si
    cmp si, st_odds + 8
    jb .sv
    call st_lcg                 ; JUMP FUEL (GENVER 10, 27.5): a FUEL NODE's
    mov bh, 1                   ; (the record's byte 15 not 0) first station
    mov ah, [es:RRST_SYS + 15]  ; always, its others under byte 15; none off
    or ah, ah                   ; one, nor at no station (STN_NNOPOI's record)
    jz .j1
    cmp byte [st_spoi], STN_NNOPOI
    je .j1
    test byte [st_shome], 1
    jnz .j2
    cmp al, ah
    jb .j2
.j1:
    xor bh, bh
.j2:
    mov al, [st_shome]
    cmp al, 3                   ; the home's first station: everything but
    jne .j2a                    ; JUMP FUEL (27.6.1: the run starts here)
    xor bx, bx
    jmp short .j3
.j2a:
    cmp al, 2                   ; the home's others: always
    jne .j3
    mov bh, 1
.j3:
    or bh, bh
    jnz .j4
    or bl, RRSS_JFUEL
.j4:
    mov [st_rsvc], bl
    xor al, al                  ; THE STOCK (19.18.10, 27.5, rrship.
    test bl, RRSS_JFUEL         ; station_jamt), UNITS: the home's
    jnz .ja                     ; others STN_JHOME (27.6.1); else STN_JLO +
    mov al, STN_JHOME           ; the fifth state's bit 6
    cmp byte [st_shome], 2
    je .ja
    mov al, [st_sd]
    and al, 40h
    rol al, 1
    rol al, 1
    add al, STN_JLO             ; (a refinery no more: FUEL's jref 0)
.ja:
    mov [st_jamt], al
    call st_fsfind              ; ...less what the run has bought here
    jc .jr
    mov ah, [es:di + 1]
    and ah, 0Fh
    sub al, ah
    jae .jr
    xor al, al
.jr:
    mov [st_jrem], al
    mov byte [st_stkn], 0       ; THE MARKET'S STOCK: the ten goods' draws
    mov cx, STN_NMGOODS         ; taken, deciding nothing (C1, 28.9: SCR's
.g:                             ; engine stocks the goods, st_trstk)
    call st_lcg                 ; (keeps CX)
    loop .g
    mov byte [st_pool], 0         ; two weapons (the second at tier 2 and up),
    mov cl, 2                   ; two utilities (the second at 3 and up)
    call st_pick2
    mov byte [st_pool], 1
    mov cl, 3
    call st_pick2
    call st_yardq               ; A RECYCLING YARD (19.18.12): it keeps a
    jc .y                       ; market whatever its draw
    and byte [st_rsvc], ~RRSS_MARKET & 0FFh
.y:
    test byte [st_rsvc], RRSS_MARKET
    jz .m
    mov byte [st_stkn], 0
.m:
    mov ah, STN_NNTKSVC         ; (F2) THE TANKER: REFUEL and SELL alone, no
    call st_tnk0                ; stock, no jump fuel, no yard
    jne .m1
    mov ah, RRSS_REPAIR | RRSS_REARM | RRSS_REFUEL | RRSS_JFUEL | RRSS_OUTFIT
    call st_surf0               ; (28.12.3) A SURFACE MARKET: MARKET alone -
    je .m2                      ; no stock but the trade goods, no fuel, no
.m1:                            ; yard
    xor al, al
    mov [st_stkn], al
    mov [st_jamt], al
    mov [st_jrem], al
    mov [st_yard], al
    mov [st_rsvc], ah
.m2:
    mov al, [st_rsvc]
    or [st_lsvc], al
    mov al, [st_tier]
    cbw                         ; (a tier is 1..5: AH 0)
    mov si, ax
    mov al, [stn_level + si]
    mov [st_lvl], ax
    call st_surf0               ; (28.12.3: a settlement's level is the
    jne .units                  ; system's - no faction's standing)
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .units                   ; (24.10, M4R) STANDING in a run: the level
    mov bl, [st_sfac]           ; x (16 - s) / 16, s the station's faction's
    xor bh, bh                  ; standing >> 2 (rrmsn.price_level)
    dec bx
    cmp bx, 6
    jae .units
    mov al, [es:RRST_RUN + RRRN_STAND + bx]
    sar al, 1
    sar al, 1
    mov dl, al                  ; (19.18.16.2) EQUIPMENT's sell %: STN_NSELLEQ
    add al, al                  ; + 3 x the band (rrship.sell_eq)
    add al, dl
    add al, STN_NSELLEQ
    mov [st_spct], al
    xchg ax, dx
    cbw
    neg ax
    add ax, 16
    mul word [st_lvl]
    mov cl, 4
    shr ax, cl
    mov [st_lvl], ax
.units:                         ; the services' units at the level (price)
    mov al, [st_lsvc]
    mov [st_svc], al
    mov si, st_ubase            ; (st_uhull's five, a loop: size pass 3)
    mov di, st_uhull
    cld
.u:
    lodsw
    call st_price               ; (keeps SI, DI)
    mov [di], ax                ; (ES: STATE's here)
    inc di
    inc di
    cmp si, st_ubase + 10
    jb .u
    call st_tnk0                ; (F2) the tanker's: STN_NNTX times
    je .u1
    mov dx, STN_NNTX
    mul dx
    mov [st_usf], ax
.u1:
    jmp st_trstk                ; (28.14: docked, the trade goods)

; st_poi - BX = a POI of the system record -> BX its offset in STATE
st_poi:
    call st_bx8
    shl bx, 1
    add bx, RRST_SYS + 16
    ret

; st_lcg - the LCG (rrnav.lcg) on [st_sd] -> AL = the draw, its high byte.
; Clobbers AX DX
st_ubase:   dw STN_NRHULL       ; (st_srec's units, in st_uhull's order; a
            dw STN_NRCELL       ; line each: t_regulus_stn's red arm doctors
            dw STN_NFLARE       ; a section's price)
            dw STN_NJF
            dw STN_NSF
st_odds:    db STN_NODREP, RRSS_REPAIR, STN_NODARM, RRSS_REARM ; (st_srec's draws)
            db STN_NODOUT, RRSS_OUTFIT, STN_NODMKT, RRSS_MARKET
st_lcg:
    mov ax, [st_sd]
    mov dx, 25173
    mul dx
    add ax, 13849
    mov [st_sd], ax
    mov al, ah
    ret

; st_price - AX = a base price -> AX = max(1, base x level / 100) (rrship
; price). Clobbers DX
st_price:
    mul word [st_lvl]
    push cx
    mov cx, 100
    div cx
    pop cx
    or ax, ax
    jnz .x
    inc ax
.x:
    ret

; st_stkadd - AL = an item onto the market's stock
st_stkadd:
    mov bl, [st_stkn]
    xor bh, bh
    mov [st_stk + bx], al
    inc byte [st_stkn]
    ret

; st_pick2 - two draws; the [st_pool] pool's (0 the weapons, 1 the utilities)
; row of the first, and a second distinct one where the tier is CL or more
; (rrship._pick2), onto the stock as items
st_pick2:
    mov [st_d2], cl
    call st_lcg
    mov [st_d0], al
    call st_lcg
    mov [st_d1], al
    mov al, 0FFh                ; N, the pool's rows
    call st_nth
    or al, al
    jz .x
    mov [st_t0], al
    mov ah, [st_d0]             ; k = d0 x n >> 8
    mul ah
    mov al, ah
    mov [st_t1], al
    call st_nth
    call .add
    mov al, [st_tier]
    cmp al, [st_d2]
    jb .x
    mov al, [st_t0]
    cmp al, 1
    jbe .x
    dec ax                      ; k2 = k + 1 + (d1 x (n - 1) >> 8), mod n
    mul byte [st_d1]
    mov al, ah
    add al, [st_t1]
    inc ax
    cmp al, [st_t0]
    jb .k
    sub al, [st_t0]
.k:
    call st_nth
.add:
    add al, STN_NIW0
    cmp byte [st_pool], 0
    je .a
    add al, STN_NIU0 - STN_NIW0
.a:
    jmp st_stkadd
.x:
    ret

; st_nth - AL = k: the pool's k-th row (its id); AL = 0FFh: the rows
; counted -> AL (rrship.shop_weapons, shop_utils: not loot, not rare or
; later, not an AUTO, a shop tier at most the station's)
st_nth:
    mov ch, al
    mov cl, 0
    mov bx, 1
.l:
    cmp byte [st_pool], 0
    jne .u
    cmp bx, RRW_N
    jae .e
    mov al, RRW_ROWSZ
    mul bl
    mov si, ax
    add si, rrw_row
    cmp byte [si + RRWR_FORM], RRWT_AUTO
    je .n
    test byte [si + RRWR_FLAGS], RRWF_LOOT | RRWF_RARE
    jnz .n
    mov al, [si + RRWR_TIER]
    jmp short .t
.u:
    cmp bx, RRU_N
    jae .e
    mov al, RRU_ROWSZ
    mul bl
    mov si, ax
    add si, rru_row
    mov al, [si + RRUR_FLAGS]
    test al, RRUF_LATER
    jnz .n
    test al, RRUF_LOOT          ; (28.11.9) a LOOT row: in no shop, but a
    jz .uf                      ; FENCE one's at a SCALLYWAGS station
    test al, RRUF_FENCE
    jz .n
    cmp byte [st_sfac], STN_NSCALLY
    jne .n
.uf:
    mov al, [si + RRUR_TIER]
.t:
    cmp al, [st_tier]
    ja .n
    cmp cl, ch
    je .hit
    inc cl
.n:
    inc bx
    jmp short .l
.hit:
    mov al, bl
    ret
.e:
    mov al, cl
    ret

; st_mfit - AL = a mount (0 GUN, 1 ALT) -> CF=1 none fitted; else AL = the
; weapon, AH = its rack's full, st_mups its two upgrades (rrship.mount_fit:
; 0 the class's STOCK fit, its own upgrades and rack - a stock rack of 0 is
; the weapon's)
st_mfit:
    call st_ess
    mov bl, al
    xor bh, bh
    mov al, [es:SHIP + RRSH_PARTS + bx]
    cmp al, RRW_EMPTY
    je .no
    or al, al
    jnz .own
    push bx
    mov al, [st_ci]
    mov ah, RRC_FITSZ
    mul ah
    add ax, rrc_fit
    mov si, ax
    pop bx
    shl bx, 1
    shl bx, 1
    mov al, [si + bx]
    or al, al
    jz .no
    mov dx, [si + bx + 1]
    mov [st_mups], dx
    mov ah, [si + bx + 3]
    or ah, ah
    jnz .x
    jmp short .wr
.own:
    cmp al, RRW_N
    jae .no
    shl bx, 1
    mov dx, [es:SHIP + RRSH_UPG + bx]
    mov [st_mups], dx
.wr:
    mov bl, al
    xor bh, bh
    mov ah, [stn_wrack + bx]
.x:
    clc
    ret
.no:
    stc
    ret

; st_cfit -> SI = the class's stock fit (rrarms rrc_fit's row). Keeps BX
st_cfit:
    push ax
    mov al, [st_ci]
    mov ah, RRC_FITSZ
    mul ah
    add ax, rrc_fit
    mov si, ax
    pop ax
    ret

; st_cusl -> SI = the class's stock fit (st_cfit), AL = its UTILITY SLOTS:
; SPARE HARDPOINT's second on a one-slot hull (REGULUS-SPEC 15.10.3,
; rrship.uslots_of: two the most). Keeps BX
st_cusl:
    call st_cfit
    mov al, [si + 12]
    and al, 7Fh
    push es
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_SPARE], RRPM_SPARE
    pop es
    jz .x
    cmp al, 2
    jae .x
    inc ax
.x:
    ret

; st_ufit - AL = a utility slot (0, 1) -> AL = its utility (the class's
; stock for 0), 0 none (rrship.util_now)
st_ufit:
    call st_ess
    mov bl, al
    xor bh, bh
    mov al, [es:SHIP + RRSH_UTIL + bx]
    or al, al
    jnz .c
    call st_cfit
    mov al, [si + bx + 8]
.c:
    cmp al, RRU_N
    jb .x
    xor al, al
.x:
    ret

; st_uclean - AL = an upgrade byte, AH = its slot kind's row base in
; stn_upcap (0 a weapon's: stats 1..12; 12 the SHIELD's, 14 the PLANT's:
; 1..2) -> AL the byte, or 0 when the file's byte is no upgrade: no stat
; of the kind, or a grade 0 or past the stat's CAP (rrship.up_clean,
; 12.7.5.3)
st_uclean:
    push cx
    push bx
    mov cl, al
    shr cl, 1
    shr cl, 1
    shr cl, 1
    shr cl, 1
    jz .no
    mov ch, 12
    or ah, ah
    jz .w
    mov ch, 2
.w:
    cmp cl, ch
    ja .no
    mov bl, cl
    add bl, ah
    xor bh, bh
    mov ch, al
    and ch, 0Fh
    jz .no
    cmp ch, [stn_upcap + bx]
    jbe .x
.no:
    xor al, al
.x:
    pop bx
    pop cx
    ret

; st_slups - AL = a slot -> CF=1 it takes no upgrades (a utility, the
; armour, an empty mount); else DL, DH its two upgrade bytes as read
; (rrship.slot_ups: the DRIVE's out of RRSH_DRVUP), [st_mwid] a mount's
; weapon
st_slupsf:                      ; (size pass 3) AL = [st_fcode]
    mov al, [st_fcode]
st_slups:
    cmp al, SL_ALT
    ja .p
    call st_mfit
    jc .x
    mov [st_mwid], al
    mov dx, [st_mups]
    mov ah, 0                   ; (a weapon's caps: stn_upcap's 1..12)
    jmp short .c
.p:
    call st_ess
    mov dx, [es:SHIP + RRSH_UPG + 4]
    mov ah, 12                  ; (the SHIELD's caps: 13, 14)
    cmp al, SL_SHIELD
    je .c
    mov dx, [es:SHIP + RRSH_UPG + 6]
    mov ah, 14                  ; (the PLANT's: 15, 16)
    cmp al, SL_PLANT
    je .c
    cmp al, SL_DRIVE            ; (12.7.5.2) THE DRIVE's: its byte's two
    jne .n                      ; nibbles as the two bytes the slots read
    mov al, [es:SHIP + RRSH_DRVUP]  ; (rrship.drv_ups: TURN, SPEED; a
    push cx                     ; nibble past 3 none)
    mov ah, al
    and al, 0Fh
    call rd_dnib
    mov dl, 0
    jc .d0
    mov dl, cl
    or dl, 10h
.d0:
    mov al, ah
    mov cl, 4
    shr al, cl
    call rd_dnib
    mov dh, 0
    jc .d1
    mov dh, cl
    or dh, 20h
.d1:
    pop cx
    clc
    ret
.n:
    stc
.x:
    ret
.c:
    mov al, dl
    call st_uclean
    call .f
    mov dl, al
    mov al, dh
    call st_uclean
    call .f
    mov dh, al
    clc
    ret
.f:                             ; (REGULUS-SPEC 12.7.5.6, the owner 2026-12-18)
    or ah, ah                   ; a mount's stat its weapon NEVER takes
    jnz .fx                     ; (stn_upfit) reads as none: no OUTFIT row,
    push bx                     ; no tag, its byte free (rrship.slot_ups)
    push cx
    mov ch, al
    mov cl, 4
    shr ch, cl
    mov cl, ch
    mov bl, [st_mwid]
    xor bh, bh
    shl bx, 1
    mov bx, [stn_upfit + bx]
    shr bx, cl
    test bl, 1
    jnz .fy
    xor al, al
.fy:
    pop cx
    pop bx
.fx:
    ret

; st_thing - AL = a slot: CF=1 nothing fitted (a STOCK part included);
; else its THING as an item would be in the hold (rrship.slot_thing):
; [st_thit] the bare item, [st_thup] the upgrades, [st_thrnd] the rounds (a
; mount's rack and its reserve). Clobbers AX BX CX DX SI ES
st_thingf:                      ; (size pass 3) AL = [st_fcode]
    mov al, [st_fcode]
st_thing:
    xor dx, dx
    mov [st_thrnd], dx
    cmp al, SL_ALT
    ja .u
    mov cl, al
    push cx
    call st_slups               ; (st_mfit: the weapon, the cleaned bytes)
    pop cx
    jc .x
    mov [st_thup], dx
    mov al, [st_mwid]
    add al, STN_NIW0
    mov [st_thit], al
    mov bl, cl
    xor bh, bh
    mov al, [es:SHIP + RRSH_AMMO + bx]
    xor ah, ah
    shl bx, 1
    add ax, [es:SHIP + RRSH_RSV + bx]
    mov [st_thrnd], ax
    clc
    ret
.u:
    cmp al, SL_UT2
    ja .p
    sub al, SL_UT1
    call st_ufit
    or al, al
    jz .no
    add al, STN_NIU0
.t:
    mov [st_thit], al
    mov [st_thup], dx           ; (0 yet)
    clc
    ret
.p:                             ; (2026-12-11, 19.18.5.1) a PART slot: its
    call st_pslot               ; part, bare (STOCK is no thing)
    mov al, [es:SHIP + RRSH_PARTS + bx]
    or al, al
    jz .no
    cmp al, STN_NPART
    jae .no
    add al, STN_NIP0
    jmp short .t
.no:
    stc
.x:
    ret

; st_thput -> AX = the thing as a hold cell's (item, 1): an INSTANCE in the
; first free ARMOURY entry when it has upgrades or rounds (rrship
; thing_put), else bare. ES = STATE. Clobbers BX CX DX SI
st_thput:
    mov al, [st_thit]
    mov dx, [st_thup]
    or dx, [st_thrnd]
    jz .b
    call st_afree
    mov cl, al
    mov bl, [st_thit]
    call st_item                ; (the weapon: its part byte)
    mov al, [si + 17]
    push ax
    mov al, cl
    mov ah, RRARM_SIZE
    mul ah
    mov si, ax
    pop ax
    mov [es:RRST_RUN + RRRN_ARMOURY + si], al
    mov ax, [st_thup]
    mov [es:RRST_RUN + RRRN_ARMOURY + si + 1], ax
    mov ax, [st_thrnd]
    mov [es:RRST_RUN + RRRN_ARMOURY + si + RRARM_ROUNDS], ax
    mov al, cl
    add al, STN_NIARM
.b:
    mov ah, 1
    ret

; st_afrm - AL = an instance's entry: freed. ES = STATE. Clobbers AX BX
st_afrm:
    mov bl, RRARM_SIZE
    mul bl
    mov bx, ax
    xor ax, ax
    mov [es:RRST_RUN + RRRN_ARMOURY + bx], al
    mov [es:RRST_RUN + RRRN_ARMOURY + bx + 1], ax
    mov [es:RRST_RUN + RRRN_ARMOURY + bx + RRARM_ROUNDS], ax
    ret

; st_flegal - [st_fcode] a weapon mount or a utility slot, [st_fwid] the
; thing's part (a weapon id; a utility id) -> CF=1 OUTFIT's FIT RULES refuse
; it there, SI = the words (rrship.fit_why: MISSILES GO ON THE ALT, TOO BIG
; FOR THIS MOUNT, ONE GAUGE WEAPON ONLY, LARGE HULLS ONLY, HULL HAS NO ROOM);
; CF=0 it fits.
; [st_ci] the class. OUTFIT's FIT (st_fentry) and a talk's INSTALL
; (st_tslots, REGULUS-SPEC 20.13.1) both ask it. Clobbers AX BX DX DI SI ES
st_flegal:
    call st_cfit
    cmp byte [st_fcode], SL_ALT
    ja .fu
    mov bl, [st_fwid]           ; a MOUNT: missiles on the ALT, the size,
    mov al, RRW_ROWSZ           ; one gauge weapon
    mul bl
    mov di, ax
    add di, rrw_row
    cmp byte [di + RRWR_FORM], RRWT_MSL
    jne .m1
    cmp byte [st_fcode], SL_ALT
    je .m1
    mov si, st_s_mslalt
    stc
    ret
.m1:
    call st_fcbx
    mov al, [di + RRWR_SIZE]
    cmp al, [si + bx + 10]
    jbe .m2
    mov si, st_s_toobig
    stc
    ret
.m2:
    test byte [di + RRWR_FLAGS], RRWF_GAUGE
    jz .ok
    mov al, [st_fcode]
    xor al, 1
    call st_mfit
    jc .ok
    mov bl, RRW_ROWSZ
    mul bl
    mov si, ax
    test byte [si + rrw_row + RRWR_FLAGS], RRWF_GAUGE
    jz .ok
    mov si, st_s_gauge
    stc
    ret
.fu:
    cmp byte [st_fcode], SL_UT2 ; (2026-12-11) a PART: its own slot's
    ja .ok                      ; (st_ppok), no rule
    mov bl, [st_fwid]           ; a UTILITY: a PANNIER's room in the hull
    cmp bl, STN_NUPANNIER       ; (19.4.1: STNC_PMASK 0 - the ATLAS
    jne .fl                     ; alone),
    mov al, [st_ci]
    mov ah, STNC_SIZE
    mul ah
    mov di, ax
    mov ax, [stn_classes + di + STNC_PMASK]
    or ax, [stn_classes + di + STNC_PMASK + 2]
    jnz .ok
    mov si, st_s_hroom
    stc
    ret
.fl:                            ; the large hulls'
    mov al, RRU_ROWSZ
    mul bl
    mov di, ax
    test byte [di + rru_row + RRUR_FLAGS], RRUF_LARGE
    jz .ok
    test byte [si + 12], 80h
    jnz .ok
    mov si, st_s_large
    stc
    ret
.ok:
    clc
    ret

; st_grade - DL, DH a slot's bytes, AH a stat -> AL its grade (0 none)
st_gradef:                      ; (size pass 3) AH = [st_frw + 1]
    mov ah, [st_frw + 1]
st_grade:
    mov al, dl
    call .g
    jnz .x
    mov al, dh
.g:
    mov bl, al
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shr bl, 1
    cmp bl, ah
    jne .z
    and al, 0Fh
    ret
.z:
    xor al, al
.x:
    ret

; st_upval - DL, DH two upgrade bytes -> AX = their worth, the ladder's
; summed price to each one's grade (rrship.up_value, UP_WORTH: stn_upw;
; 12.7.5.3). Keeps SI DX
st_upval:
    xor ax, ax
    mov bl, dl
    call .v
    mov bl, dh
.v:
    and bx, 0Fh
    cmp bl, STN_NGMAX
    jbe .g
    mov bl, STN_NGMAX
.g:
    shl bx, 1
    add ax, [stn_upw + bx]
    ret

; st_afree -> CF=1 no ARMOURY entry is free; else AL = the first free one
st_afree:
    call st_ess
    xor ax, ax
    mov si, RRST_RUN + RRRN_ARMOURY
.l:
    cmp byte [es:si], 0
    je .x
    add si, RRARM_SIZE
    inc ax
    cmp al, STN_NARMN
    jb .l
    stc
.x:                             ; (CF=0: the CMP's, equal)
    ret

; st_fup1 - [st_fcode] a slot, [st_frw + 1] a stat: A GRADE of it onto the
; slot's weapon or part as OUTFIT buys it (rrship.slot_upgrade; the fee the
; caller's): a STOCK mount becomes its weapon, the bytes as read, the
; stat's byte raised or the first free one. OUTFIT's UPGRADE (st_ftake) and
; a talk's `upgrade` (REGULUS-SPEC 20.13.2). Clobbers AX BX CX DX SI ES
st_fup1:
    call st_slupsf              ; AN UPGRADE: a STOCK mount becomes its weapon; the bytes as read; the stat's
    call st_gradef              ; byte raised, or the first free one
    inc ax
    mov cl, [st_frw + 1]
    shl cl, 1
    shl cl, 1
    shl cl, 1
    shl cl, 1
    or cl, al                   ; CL = the new byte
    mov al, [st_fcode]
    cmp al, SL_DRIVE            ; (12.7.5.2) THE DRIVE: the stat's nibble
    jne .nd                     ; of RRSH_DRVUP, the other as read
    and dx, 0F0Fh               ; (DL the TURN grade, DH the SPEED's)
    and cl, 0Fh
    cmp byte [st_frw + 1], 1
    jne .ds
    mov dl, cl
    jmp short .dw
.ds:
    mov dh, cl
.dw:
    mov cl, 4
    shl dh, cl
    or dl, dh
    mov [es:SHIP + RRSH_DRVUP], dl
    ret
.nd:
    mov bx, RRSH_UPG + 4
    cmp al, SL_SHIELD
    je .b
    mov bx, RRSH_UPG + 6
    cmp al, SL_PLANT
    je .b
    xor ah, ah                  ; a mount: 2n
    mov bx, ax
    cmp byte [es:SHIP + RRSH_PARTS + bx], 0
    jne .m
    mov ah, [st_mwid]
    mov [es:SHIP + RRSH_PARTS + bx], ah
.m:
    shl bx, 1
    add bx, RRSH_UPG
.b:
    mov [es:SHIP + bx], dx
    mov al, dl
    call .same
    je .w
    inc bx
    mov al, dh
    call .same
    je .w
    dec bx
    or dl, dl
    jz .w
    inc bx
.w:
    mov [es:SHIP + bx], cl
    ret
.same:                          ; ZF=1: AL's stat is the bought one's
    call st_hi4
    cmp al, [st_frw + 1]
    ret

; st_fit1 - [st_fitem] a thing ([st_fwid] its part, [st_fups] its upgrades,
; [st_frnd] its rounds) onto slot [st_fcode] as OUTFIT FITS it
; (rrship.slot_fit): an instance's entry freed; the slot's old thing as it
; goes into a cell (st_thput: an instance with its upgrades or rounds, else
; bare; AX 0 for none); a mount's weapon, upgrades and ROUNDS - the rack
; first, to the fit's, the rest its reserve - a utility slot's utility, or
; a part slot's part (2026-12-11)
; -> AX the old one's cell word. OUTFIT's FIT (st_ftake) and a talk's
; INSTALL (st_tinst, REGULUS-SPEC 20.13.1). ES = STATE, clobbers BX CX DX SI
st_fit1:
    mov al, [st_fitem]          ; A FIT: the new one's entry freed (its
    sub al, STN_NIARM           ; upgrades and rounds read already)
    jb .f0
    call st_afrm
.f0:
    call st_thingf              ; THE OLD ONE into the cell: an instance with its upgrades or rounds, else bare
    mov ax, 0
    jc .f1
    call st_thput
.f1:
    push ax
    call st_fcbx
    mov cl, [st_fwid]
    cmp bl, SL_ALT
    ja .fu
    mov [es:SHIP + RRSH_PARTS + bx], cl
    shl bx, 1
    mov dx, [st_fups]
    mov [es:SHIP + RRSH_UPG + bx], dx
    mov al, [st_fcode]          ; ITS ROUNDS: the rack first (to the fit's),
    call st_mfit                ; the rest its reserve
    mov al, ah
    xor ah, ah
    mov dx, [st_frnd]
    cmp dx, ax
    jae .f2
    mov ax, dx
.f2:
    sub dx, ax
    call st_fcbx
    mov [es:SHIP + RRSH_AMMO + bx], al
    shl bx, 1
    mov [es:SHIP + RRSH_RSV + bx], dx
    jmp short .f3
.fu:
    cmp bl, SL_UT2
    ja .fp
    mov [es:SHIP + RRSH_UTIL + bx - SL_UT1], cl
    jmp short .f3
.fp:                            ; (2026-12-11) a PART slot's part
    mov al, bl
    call st_pslot
    mov [es:SHIP + RRSH_PARTS + bx], cl
.f3:
    pop ax
    ret

; st_fsfind - this station's RUN RECORD (rrstnrec.inc; the run's node,
; st_spoi): CF=0 ES:DI -> it; CF=1 none, or no run. ES = STATE. Keeps AX
st_fsfind:
    push ax
    call st_erun
    stc
    jz .x
    call st_nodeal
    mov ah, [st_spoi]
    call sr_find
.x:
    pop ax
    ret

; st_yardq - THE RECYCLING YARD (19.18.12, rrship.is_yard): a station (not
; the record of no POI) whose name is the word YARDS -> st_yard 1 and CF=0;
; else st_yard 0, CF=1. Keeps ES
st_yardq:
    push es
    push ds
    pop es
    mov byte [st_yard], 0
    cmp byte [st_spoi], STN_NNOPOI
    je .no
    mov si, st_sname + 1
    mov di, st_s_yards
    mov cx, 5
    cld
    repe cmpsb
    jne .no
    mov byte [st_yard], 1
    pop es
    clc
    ret
.no:
    pop es
    stc
    ret

; st_hfind - AL = an item -> CF=1 the hold takes no unit of it; else BX =
; the cell's word offset (rrship.hold_put of one: a stack of it with room,
; else the first usable empty cell)
st_hfind:
    mov [st_t1], al
    call st_itema
    mov ah, [si + 14]           ; (its stack)
    mov [st_t2], ah
    xor cx, cx
.a:
    call .use
    jc .an
    cmp al, [st_t1]
    jne .an
    cmp ah, [st_t2]
    jb .hit
.an:
    inc cx
    cmp cx, 32
    jb .a
    xor cx, cx
.b:
    call .use
    jc .bn
    or al, al
    jz .hit
.bn:
    inc cx
    cmp cx, 32
    jb .b
    stc
    ret
.hit:
    mov bx, cx
    shl bx, 1                   ; (CF=0: a cell is under 32)
    ret
.use:                           ; cell CX: CF=1 not usable; AX its (item, n)
    mov al, cl
    call st_inmask              ; (keeps AX)
    cmc
    jc .ux
    jmp st_cellat
.ux:
    ret

; st_hput1 - a unit of [st_fitem] into the hold AS A PURCHASE LANDS
; (rrship.market_take; a talk's give, REGULUS-SPEC 20.13.1, puts its units
; through this same code): a WEAPON WITH A RACK (19.18.11) an ARMOURY
; instance carrying its first rack free, anything else bare onto
; st_hfind's cell (st_mask the class's) -> CF=1 no room (no cell, or no
; free entry for the instance): nothing changed. ES = STATE, clobbers AX
; BX CX SI
st_hput1:
    mov al, [st_fitem]
    call st_hfind
    jc .x
    push bx
    call st_mrack               ; A WEAPON WITH A RACK: its rounds an
    jnz .b1                     ; instance's
    mov al, [st_fitem]
    jmp short .b0
.b1:
    push ax
    call st_afree               ; (ES = STATE)
    pop si
    jc .f
    mov cl, al
    mov ah, RRARM_SIZE
    mul ah
    xchg ax, si
    mov [es:RRST_RUN + RRRN_ARMOURY + si + RRARM_ROUNDS], ax
    mov al, [st_fwid]
    mov [es:RRST_RUN + RRRN_ARMOURY + si], al
    mov word [es:RRST_RUN + RRRN_ARMOURY + si + 1], 0
    mov al, cl
    add al, STN_NIARM
.b0:
    call st_ess
    pop bx
    mov [es:RRST_RUN + RRRN_HOLD + bx], al
    inc byte [es:RRST_RUN + RRRN_HOLD + bx + 1]
    clc
.x:
    ret
.f:
    pop bx
    ret

; st_mrack - [st_fitem] a market's item: ZF=1 not a weapon with a rack;
; else AX = its first rack's rounds (rrship.first_rack), [st_fwid] the
; weapon. Clobbers BX SI
st_mrack:
    call st_itemf
    xor ax, ax
    test byte [si + 15], STN_NITFW
    jz .x
    mov bl, [si + 17]
    mov [st_fwid], bl
    xor bh, bh
    mov al, [stn_wrack + bx]
    or ax, ax
.x:
    ret

; st_pstat - THE DERIVED SHIP for the simulation (REGULUS-SPEC 12.7.13,
; 19.3; the link's RRSL_PSTAT, Wave H2's door): rrship.derive_ship - the
; record's weapons, upgrades and parts and the hold's load (rrderive.inc) -
; at STATE's RRST_DSTAT, and RRSL_PSTAT 1: FLT's next tick takes it
; (EVT_PSTAT). Clobbers AX BX CX DX SI DI ES
st_erps:                        ; (size pass 3) st_erfx, then st_pstat
    call st_erfx
st_pstat:
    push bp
    call st_ess
    mov di, RRST_DSTAT
    call rd_derive
    pop bp
    push ax
    call st_esc
    mov byte [es:RRSL + RRSL_PSTAT], 1
    call st_hud
    pop ax
    ret

; st_hud - THE COCKPIT WHILE DOCKED (REGULUS-SPEC 19.18.9): the station
; screen keeps the cockpit round it, and FLT's and NAV's FRAMEs - which
; write its instruments' cells out of the flight's blocks - do not run in
; the STATION row, while the truth docked is the SHIP RECORD. So after each
; purchase (st_pstat: AL the record's putil, RRST_DSTAT the derived block)
; the player's cells are written as the FRAMEs will write them once LEAVE
; has put the record onto the blocks (st_leave, rrship.refit_data): each
; value the least of the record's and the derived maximum, the hull at
; least 1; the maxima, the ARM rating, the racks (an energy mount 0FFh),
; the flares, the utility lamps with their cooldowns cleared, and in a
; run's flight the tanks (RRFU_SLOW as it stood: the selected jump's cost
; is NAV's). VID's held pass (RRV_V_HELD) draws what moved. Only when
; st_dock brought the record up to the flight (st_live). Writes SCENE's
; RRSI and RRSX only - never a block, never the ring - so a replay, LEAVE
; and the save are what they were. Clobbers BX CX DX SI DI ES
st_hud:
    cmp byte [st_live], 0
    je st_mrack.x
    call st_ess
    mov dh, al                  ; THE LAMPS (rrsim frame_util, utim 0): a
    mov ch, 2                   ; slot's kind (putil's nibble), its label;
.u:                             ; DL slot 0's low, slot 1's high
    mov bl, dh
    and bx, 0Fh
    mov al, [bx + st_ulamp]
    cmp bl, FUK_COURSER
    jne .u1
    mov bx, [es:FS_pspeed]      ; BRN: LIT over speed_max
    cmp bx, [es:RRST_DSTAT + FSS_speed_max]
    jle .u1
    or al, RRUL_LIT
.u1:
    mov cl, 4
    shl al, cl
    shr dl, cl
    or dl, al
    shr dh, cl
    dec ch
    jnz .u
    push ds
    call st_esc
    mov ds, [rr_ctx + RRC_STATE]
    mov [es:RRSX + RRSX_UTIL], dl
    mov si, RRST_RUN + RRRN_SHIP
    mov di, RRSI + RRSI_SHIELD
    mov bx, RRST_DSTAT + FSS_shield_max
    mov ax, [si + RRSH_SHIELD]
    call .w
    mov ax, [si + RRSH_HULL]    ; (RRSI_HULL, FSS_hull_max follow)
    call .w
    or ax, ax
    jnz .h
    inc word [es:RRSI + RRSI_HULL]
.h:
    mov di, RRSI + RRSI_ENERGY
    mov ax, [si + RRSH_ENERGY]
    dec bx                      ; (FSS_energy_max follows hull_max)
    dec bx
    call .w
    mov ax, [RRST_DSTAT + FSS_speed_max]
    mov [es:RRSI + RRSI_SPEED + 2], ax
    mov al, [RRST_DSTAT + FSS_armour]
    mov [es:RRSX + RRSX_PARM], al
    mov di, RRSX + RRSX_PAMMO
    mov ax, [si + RRSH_AMMO]
    push ax
    mov dl, [RRST_DSTAT + FSS_w + FSW_ammo]
    call .a
    pop ax
    mov al, ah
    mov dl, [RRST_DSTAT + FSS_w + FSW_SIZE + FSW_ammo]
    call .a
    mov al, [si + RRSH_FLARES]
    mov dl, [RRST_DSTAT + FSS_flares]
    call .m
    mov [es:RRSX + RRSX_PFLARE], al
.tk:                            ; (st_htank's way in: THE TANKS alone)
    test byte [RRST_NAV + FNV_FLAGS], RRNVF_FUEL
    jz .x
    mov bl, [es:RRSX + RRSX_FUELF]  ; THE TANKS (rrnav.fuel_inst)
    and bl, RRFU_SLOW
    mov al, [si + RRSH_SFUEL]   ; (17.8.2) SUB FUEL BOUGHT - the tanker's
    cmp al, [RRST_NAV + FNV_SFUEL]  ; REFUEL, a station's: SLOW stood for
    jbe .sl                     ; NAV's old tank, and LEAVE's EVT_REFIT
    xor bl, bl                  ; (after the save) is NAV's next word on it
.sl:
    mov al, [si + RRSH_JFUEL]
    mov dl, [RRST_NAV + FNV_JCAP]
    call .m
    cmp al, STN_JLOW            ; (27.5) under the dearest lane
    jae .j
    or bl, RRFU_JLOW
.j:
    mov cl, STN_LANEF
    xor ah, ah
    div cl
    mov [es:RRSX + RRSX_JFUEL], al
    mov al, dl
    xor ah, ah
    div cl
    mov [es:RRSX + RRSX_JCAP], al
    mov dl, [RRST_NAV + FNV_JCAP + 1]
    xor ax, ax
    or dl, dl
    jz .s
    mov al, [si + RRSH_SFUEL]
    call .m
    mov ah, 255
    mul ah
    div dl
.s:
    mov ah, bl
    mov [es:RRSX + RRSX_SFUEL], ax  ; (and RRSX_FUELF)
.x:
    pop ds
.x0:
    ret
.w:                             ; [ES:DI] = min(AX, [BX]), then [BX]; DI on,
    cmp ax, [bx]                ; BX on by 4; AX the value
    jbe .w1
    mov ax, [bx]
.w1:
    stosw
    push ax
    mov ax, [bx]
    stosw
    pop ax
    add bx, 4
    ret
.a:                             ; a rack, AL, at most the fit's DL: 0FFh on
    or dl, dl                   ; energy (FLT's FL_AMMO)
    jnz .a1
    mov al, 0FFh
    jmp short .a2
.a1:
    call .m
.a2:
    stosb
    ret
.m:                             ; AL = min(AL, DL)
    cmp al, dl
    jbe .m1
    mov al, dl
.m1:
    ret

; st_htank - THE DOCKED COCKPIT'S TANKS after a TALK moved one (REGULUS-SPEC
; 27.13: `give`, `take`, `lose JFUEL`, `givefuel`, `takefuel` - st_tjfuel,
; st_tsub): st_hud's tanks written again, the record's as they now stand, so
; VID's held pass draws the fuel instruments that moved - and nothing else
; of the cockpit - while the talk is still up (a talk's grant used to show
; only after LEAVE). Docked alone (st_live): in flight NAV's FRAME writes
; them each tick. ES = STATE (as it came). Clobbers AX BX CX DX SI
st_htank:
    cmp byte [st_live], 0
    je st_hud.x0                ; (a ret)
    call .t
    jmp st_ess
.t:
    push ds                     ; (st_hud's own frame: .x pops it)
    call st_esc
    mov ds, [rr_ctx + RRC_STATE]
    mov si, RRST_RUN + RRRN_SHIP
    jmp st_hud.tk

st_foot1:                       ; (SI: the keys' line, centred)
    mov al, AT_VAL
st_foota:                       ; (...in attribute AL)
    call st_slen                ; (keeps AX, SI)
    mov di, 20
    sub di, cx
    shr di, 1
    mov cx, 20
    call st_tat
    call st_lyb
    mov ax, [bx + LT_MX]
    mov bx, [bx + LT_MY]
    mov cx, 20
    mov si, st_cfoot
    jmp st_tput

; st_nsaid - a save SHL made while this screen is up (F10, F9: REGULUS-SPEC
; 19.12.2 - the link's RRSL_NHOLD as it rises, raised by its held note)
; said on the foot strip, in the note's words; the key line is back with the
; next key that redraws the foot
st_nsaid:
    cmp byte [st_gone], 0
    jne .x
    mov bx, [rr_ctx + RRC_SCENE]
    mov es, bx
    mov al, [es:RRSL + RRSL_NHOLD]  ; (as it RISES: the hold stays the
    xchg al, [st_nsd]               ; flight's, for its message line)
    cmp al, [st_nsd]
    jae .x
    push ds
    pop es
    push ds
    mov ds, bx
    mov si, RRSI + RRSI_NOTET
    mov di, st_db
    mov cx, RRSI_NOTEN
    cld
    rep movsb
    pop ds
    mov [di], cl
    mov cx, 20
    call st_tclrv
    mov si, st_db
    mov al, AT_LAB              ; (the label's colour: the screen's answer)
    jmp st_foota
.x:
    ret

; st_ess, st_esc - ES = STATE, SCENE (the 139 sites' MOV ES, a call each).
; Keeps every register but ES, and the flags
st_dcates:                      ; (size pass 3) SI's string, then ES = STATE
    call st_dcat
st_ess:
    mov es, [rr_ctx + RRC_STATE]
    ret
st_esc:
    mov es, [rr_ctx + RRC_SCENE]
    ret
; st_scr0, st_surf0, st_tnk0 - ZF=1: the HOLD's screen, not a settled
; planet's record, not the tanker's (size pass 3: their CMP BYTE [x], 0, a
; call each). Keep every register
st_scr0:
    cmp byte [st_scr], 0
    ret
st_surf0:
    cmp byte [st_surf], 0
    ret
st_tnk0:
    cmp byte [st_tnk], 0
    ret
st_tab0:                        ; ZF=1: the hold's first tab (size pass 3)
    cmp byte [st_tab], 0
    ret
st_eok0:                        ; ZF=1: the entry is not live (size pass 3)
    cmp byte [st_eok], 0
    ret
st_dockq:                       ; ES = STATE: ZF=1 not docked (size pass 3)
    cmp byte [es:RRST_RUN + RRRN_DOCK], 0
    ret
st_nodeal:                      ; ES = STATE: AL = the run's node (size pass 3)
    mov al, [es:RRST_RUN + RRRN_NODE]
    ret
st_clssi:                       ; SI = the class's row (size pass 3)
    mov si, [st_cls]
    ret
st_ask0:                        ; no question asked (size pass 3)
    mov byte [st_ask], 0
    ret
st_dbsp:                        ; st_db a space (size pass 3)
    mov word [st_db], ' '
    ret
st_esm:                         ; ES = MODELS (size pass 3)
    mov es, [rr_ctx + RRC_MODELS]
    ret
st_pw2:                         ; CF=1: a page's narrow form (size pass 3)
    cmp byte [st_pwide], 2
    ret
; (the release size pass, 2026-12-18) the shifts and the byte-to-index
; moves the screens repeat, once each: the flags are the last shift's (the
; XOR's in st_bxal), as inline. Never called from a row's inner loop
st_bx8:                         ; BX x 8
    shl bx, 1
st_bx4:                         ; BX x 4
    shl bx, 1
    shl bx, 1
    ret
st_ax8:                         ; AX x 8
    shl ax, 1
    shl ax, 1
    shl ax, 1
    ret
st_al8:                         ; AL x 8
    shl al, 1
    shl al, 1
    shl al, 1
    ret
st_bxal2:                       ; BX = AL x 2
    mov bl, al
st_bx2:                         ; BX = BL x 2
    xor bh, bh
    shl bx, 1
    ret
st_crnew:                       ; ES = STATE: THE BANK = [st_enew]. AX its high word
    mov ax, [st_enew]
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov ax, [st_enew + 2]
    mov [es:RRST_RUN + RRRN_CREDITS + 2], ax
    ret
st_wrowsi:                      ; AL = a weapon type -> SI its rrw_row. BL RRW_ROWSZ
    mov bl, RRW_ROWSZ
    mul bl
    mov si, ax
    add si, rrw_row
    ret
st_d16cp:                       ; AX said in decimal (st_d16), then copied to DI
    push di                     ; (st_tsword.cp): keeps what the pair kept
    call st_d16
    pop di
    jmp st_tsword.cp
st_fcbx:                        ; BX = [st_fcode]
    mov bl, [st_fcode]
    xor bh, bh
    ret
st_bmrem:                       ; AX &= [st_bmask], BX = [st_bmask] - AX
    and ax, [st_bmask]
    mov bx, [st_bmask]
    sub bx, ax
    ret
st_plsw:                        ; CX = [st_plen + BX], which becomes AL
    mov cl, [st_plen + bx]
    mov [st_plen + bx], al
    xor ch, ch
    ret
st_lyrx8:                       ; BX = the layout, AX = its LT_RX + 8
    mov bx, [st_ly]
    mov ax, [bx + LT_RX]
    add ax, 8
    ret
st_t3bx:                        ; BX = [st_t3] (size pass 3)
    mov bx, [st_t3]
    ret
st_hclr:                        ; ES = STATE: hold cell BX / 2 emptied (size pass 3)
    mov word [es:RRST_RUN + RRRN_HOLD + bx], 0
    ret
st_th8:                         ; text rows of 8 (size pass 3)
    mov word [st_th], 8
    ret
st_pccx:                        ; CX = the view's cells (size pass 3)
    mov cx, [st_pcells]
    ret
st_jfq:                         ; ZF=1: JUMP FUEL offered (size pass 3)
    test byte [st_svc], RRSS_JFUEL
    ret
st_form:                        ; ZF=1: OUTFIT's form has the focus (size pass 3)
    cmp byte [st_foc], FOC_FORM
    ret
st_lydn:                        ; BX = the layout, CX = its LT_DN
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    ret
st_lyb:                         ; BX = the layout (keeps all else)
    mov bx, [st_ly]
    ret
st_lyrx:                        ; SI = the layout, AX = its LT_RX
    mov si, [st_ly]
    mov ax, [si + LT_RX]
    ret
st_ffw:                         ; DI, CX words: 0FFFFh (a cache: nothing shown).
    push ds                     ; -> ES = DS, AX 0FFFFh
    pop es
    mov ax, 0FFFFh
    cld
    rep stosw
    ret
st_hi4:                         ; AL >> 4
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    ret
st_erun:                        ; ES = STATE, ZF=0 a RUN is live (RRSNF_RUN)
    call st_ess
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    ret
st_erfx:                        ; ES = SCENE, the link's RRSL_REFIT 1
    call st_esc
    mov byte [es:RRSL + RRSL_REFIT], 1
    ret

; st_snd - THE SOUND SERVICE POINT (RR_SNDPOLL, once for its sites)
st_snd:
    RR_SNDPOLL
    ret

; st_span - AX = view x, CX = its end (excluded), BX = view y, DX = rows: a
; span in role [st_role] (the hull's in its pattern)
st_spanbg:                      ; (size pass 3: R_BG's spans, the role set once)
    mov byte [st_role], R_BG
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
    mov cl, 64                  ; (CX 0: the REP's)
    rep stosb
    mov al, ah
    mov cl, 64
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
    cmp byte [st_gkeep], 0      ; (the page chosen once a screen: the pages
    jne .v                      ; and the screen they go back to are one)
    mov byte [st_gkeep], 1
    mov ax, [G(RRG_VSEG)]
    mov [st_pg0], ax
    mov ax, [G(RRG_VSEG1)]
    cmp ax, [st_pg0]
    jne .p
    xor ax, ax
.p:
    mov [st_pg1], ax
    or ax, ax                   ; TWO PAGES: STN draws on the one ON THE GLASS
    jz .v                       ; (an open is longer than a quarter second on
    mov ah, RRSV_LATCH
    call st_spsv                ; every adapter: progress shows, every time,
    mov es, [rr_ctx + RRC_COMPOSE] ; whichever page the flight's parity left
    mov ax, [es:RRD_HSEG]       ; shown), and copies to the other (st_copyall)
    cmp ax, [st_pg0]
    jne .s
    xchg ax, [st_pg1]
    mov [st_pg0], ax
.s:
.v:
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
    call st_bmrem               ; BX = the banks after this row's in its line
    mov bp, [st_bh]
    cld
    call st_snd                 ; (once a put: a put is a few ms at most)
    cmp word [st_bss], 0        ; A SOLID SOURCE (a fill, the hull's pattern):
    je st_bsol                  ; a value a row, st_bsol
.al:
    cmp word [st_lm], 0FFFFh    ; WHOLE COLUMNS (the ends a byte's edge):
    jne .row                    ; no masks, st_balg
    jmp st_balg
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
    call st_bsol.nx             ; (DI a row on)
    dec bp
    jnz .row
    ret

; st_bsol - st_blit's put of a SOLID source (its two pattern rows, [st_bss]
; 0: one byte value a row by the screen row's parity): each row's value made
; once, the end columns read, masked and written, the ones between stored
; whole (REP STOS) - no per-byte conversion (19.14.3). Entered from st_blit
; with SI the pattern, DI the card, BX the banks left, BP the rows
st_bsol:
    mov al, [si]                ; the two rows' source bytes: AL this row's
    mov ah, [si + 64]
    test byte [st_sy], 1
    jz .p
    xchg al, ah
.p:
    mov cl, [st_fmt]
    cmp cl, RRF_PLANAR16
    je .v
    mov dl, [st_ik]
    xor dl, [st_pp]
    mov dh, [st_pp]
    cmp cl, RRF_2BPP
    je .c
    and al, dl                  ; 1BPP: (byte AND (ink XOR paper)) XOR paper
    xor al, dh
    and ah, dl
    xor ah, dh
.r1:
    push di
    mov cx, [st_nc]
    mov dl, [st_lm]
    call .m1
    dec cx
    jz .x1
    dec cx
    rep stosb
    mov dl, [st_rm]
    call .m1
.x1:
    pop di
    call .nx
    xchg al, ah
    dec bp
    jnz .r1
    ret
.m1:                            ; the column at DI through mask DL
    mov dh, [es:di]
    xor dh, al
    and dh, dl
    xor [es:di], dh
    inc di
    ret
.nx:                            ; DI a row on: a bank on, a line on
    add di, 2000h
    dec bx
    jns .n1
    add di, [st_pwrap]
    mov bx, [st_bmask]
.n1:
    ret
.c:                             ; CGA: the two rows' values as card words
    mov cl, dl
    mov ch, dl                  ; CX = ink XOR paper, DX = paper (words)
    mov dl, dh
    push bx
    mov bl, ah
    xor bh, bh
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
    and ax, cx
    xor ax, dx
    mov [st_bsv], ax             ; (the other row's)
    pop bx
    push bx
    mov bl, [si]
    test byte [st_sy], 1
    jz .c0
    mov bl, [si + 64]
.c0:
    xor bh, bh
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
    and ax, cx
    xor ax, dx
    mov bl, [st_lm]             ; the end columns' masks as card words
    mov cl, [st_e16l + bx]
    and bl, 0Fh
    mov ch, [st_e4 + bx]
    mov [st_bml], cx
    mov bl, [st_rm]
    mov cl, [st_e16l + bx]
    and bl, 0Fh
    mov ch, [st_e4 + bx]
    mov [st_bmr], cx
    pop bx
.r2:
    push di
    mov cx, [st_nc]
    mov si, [st_bml]
    call .m2
    dec cx
    jz .x2
    dec cx
    rep stosw
    mov si, [st_bmr]
    call .m2
.x2:
    pop di
    call .nx
    xchg ax, [st_bsv]
    dec bp
    jnz .r2
    ret
.m2:                            ; the column at DI through mask SI (words)
    mov dx, [es:di]
    xor dx, ax
    and dx, si
    xor [es:di], dx
    inc di
    inc di
    ret
.v:                             ; MODE 0Dh: the ink by set/reset (a solid
    and al, ah                  ; source only: anything else st_r4's)
    inc al
    jz .v0
    jmp st_blit.row
.v0:
    mov dx, 3CEh
    mov ah, [st_ik]
    xor al, al
    out dx, ax
    mov ax, 0F01h
    out dx, ax
.rv:
    push di
    mov cx, [st_nc]
    mov ah, [st_lm]
    call .mv
    dec cx
    jz .xv
    dec cx
    mov ax, 0FF08h
    out dx, ax
    rep stosb
    mov ah, [st_rm]
    call .mv
.xv:
    pop di
    call .nx
    dec bp
    jnz .rv
    jmp st_gcrest               ; the controller at rest
.mv:                            ; the column at DI through mask AH
    mov al, 8
    out dx, ax
    mov al, [es:di]             ; (the latches)
    stosb
    ret

; st_balg - st_blit's put of a source in WHOLE card columns (its first x and
; its end a byte's edge: SHIP's outline, a cell's text on a byte): each
; byte through the format's AND/XOR (CGA's table), stored - no mask, no
; read; 1bpp's ink on black, and mode 0Dh's where the ink has a plane the
; paper has not and not the reverse, the source as it is (REP MOVSB, the
; colours by set/reset). Entered from st_blit as st_bsol is
st_balg:
    mov dl, [st_ik]
    mov dh, [st_pp]
    mov cl, [st_fmt]
    cmp cl, RRF_2BPP
    je .c
    cmp cl, RRF_1BPP
    je .h
    mov al, dh                  ; MODE 0Dh: the paper's own planes (B) none
    not al                      ; (else st_r4's way)
    and al, dl
    mov ah, dl
    not ah
    and ah, dh
    and ah, 0Fh
    jz .v
    jmp st_blit.row
.v:
    push dx
    mov cl, dl                  ; CL = the planes ink and paper share
    xor cl, dh
    not cl
    and cl, 0Fh
    mov ch, al                  ; CH = the ink's own
    mov ah, dl
    mov dx, 3CEh
    xor al, al
    out dx, ax                  ; set/reset: the ink, on the shared planes
    mov ah, cl
    mov al, 1
    out dx, ax
    pop dx
    xor dx, dx                  ; DL the AND, DH the XOR: the source as it
    or ch, ch                   ; is (FFh, 0), or its inverse where the ink
    mov dl, 0FFh                ; has no plane of its own
    jnz .h1
    mov dh, 0FFh
    jmp short .h1
.h:
    xor dl, dh                  ; 1BPP: AND ink XOR paper, XOR paper
.h1:
    cmp dx, 00FFh
    je .mv
.rh:
    push si
    push di
    mov cx, [st_nc]
.bh:
    lodsb
    and al, dl
    xor al, dh
    stosb
    loop .bh
    pop di
    pop si
    add si, [st_bss]
    call st_bsol.nx
    dec bp
    jnz .rh
    jmp short .x
.mv:
    push si                     ; (the source as it is)
    push di
    mov cx, [st_nc]
    rep movsb
    pop di
    pop si
    add si, [st_bss]
    call st_bsol.nx
    dec bp
    jnz .mv
.x:
    cmp byte [st_fmt], RRF_PLANAR16
    jne .x1
    mov dx, 3CEh                ; (the controller at rest)
    mov ax, 0001h
    out dx, ax
.x1:
    ret
.c:
    xor dl, dh                  ; CGA: DX = ink XOR paper, CX = paper (words)
    mov cl, dh
    mov ch, dh
    mov dh, dl
.rc:
    push si
    push di
    push bp
    mov bp, [st_nc]
    push bx
    xor bh, bh
.bc:
    lodsb
    mov bl, al
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
    and ax, dx
    xor ax, cx
    stosw
    dec bp
    jnz .bc
    pop bx
    pop bp
    pop di
    pop si
    add si, [st_bss]
    call st_bsol.nx
    dec bp
    jnz .rc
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
    mov dl, [st_ik]             ; through st_e16l/h (a byte value: its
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
    xor bh, bh
.mid:
    lodsb
    mov bl, al
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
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
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
    push ax
    lodsb
    mov bl, al
    mov al, [st_e16l + bx]
    and bl, 0Fh
    mov ah, [st_e4 + bx]
    and ax, dx
    xor ax, cx
    pop bx
.rmw:                           ; AX the two card bytes, BX their mask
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
st_gcrest:                      ; (size pass: st_bsol's and st_vln's tail too)
    mov ax, 0FF08h              ; the controller at rest: bit mask FFh,
    out dx, ax                  ; set/reset off
    mov ax, 0001h
    out dx, ax
    ret