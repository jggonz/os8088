; =============================================================================
; os8088 - apps/regulus/rrstnpan.inc - STN's DETAIL PANEL (REGULUS-SPEC
; 19.18.13; rrship.item_panel, part_panel, thing_panel, outfit_panel,
; market_panel - NORMATIVE for every word, held by t_regulus_stn)
;
; The owner (2026-12-08): "For a station's buy/sell - can the bottom half of
; that screen show what the item/items stats are, with its already existing
; icon? I never know what weapon/utility/etc I'm looking at." The market's
; and OUTFIT's pages are a LIST over a PANEL of STN_PANR rows for the row
; under the cursor: its ICON (the ART's RRA_ICONS: rricons.py, by the item's glyph)
; in the first two rows' first STN_ICC cells, put once when it changes; its
; stats in words, through the page rows' own cache (st_prow, st_tput), so a
; cursor move puts only the cells that changed. The words are made here from
; the tables (the item's row, the weapon's ENGINE RECORD with its upgrades -
; rd_wup, the derive's own - the utility's row and its lines) so a row added
; to a table shows with nothing added here.
;
; %included by rrstn.asm (STN's own: no other module assembles it).
; =============================================================================

; st_lrq -> CF=1 the page has no panel; else AX = its list's rows (the
; panel's first row)
st_lrq:
    cmp byte [st_pg], PG_OUTFIT
    je .y
    cmp byte [st_pg], PG_MARKET
    je .y
    stc
    ret
.y:
    call st_nbr
    sub ax, STN_PANR
    clc
    ret

; st_psubj - THE PANEL'S SUBJECT, from the page's cursor (st_fwin's end:
; every redraw of the page asks it once): [st_pit] the bare item, [st_pctx]
; PX_*, the upgrades, rounds, the slot; for a FIT row what the slot holds
; ([st_pnow], [st_pnup]); [st_pic] the icon wanted
PX_MKT      equ 0               ; a unit for sale
PX_HOLD     equ 1               ; a hold cell OUTFIT can fit (the comparison)
PX_FIT      equ 2               ; what the slot holds
PX_INV      equ 3               ; a hold cell in the inventory's popup (19.18.14)
PX_PART     equ 4               ; a part slot's part (SHIELD, PLANT, DRIVE, ARMOUR)
PX_NONE     equ 5               ; an empty mount (an empty utility slot: + 1)
%if PX_HOLD != 1 || PX_FIT != 2
 %error "rrstnpan: st_pwpn takes PX_HOLD and PX_FIT as AL - 1 <= 1"
%endif
st_psubj:
    xor ax, ax
    mov [st_pups], ax
    mov [st_prnd], ax
    mov [st_pnow], al
    cmp byte [st_pg], PG_MARKET
    jne .o
    mov bl, [st_mcur]           ; THE MARKET: the cursor's unit
    xor bh, bh
    mov al, [st_stk + bx]
    mov [st_pit], al
    mov byte [st_pctx], PX_MKT
    jmp .ic
.o:
    cmp byte [st_pg], PG_OUTFIT
    je .o1
    ret
.o1:
    call st_fslot
    mov [st_psl], al
    call st_form
    jne .th
    cmp byte [st_fsn], 0
    je .th
    call st_fsel
    cmp bl, O_FIT
    jne .th
    mov al, bh                  ; A FIT ROW: the cell's item, bare, with an
    call st_cellat              ; instance's upgrades and rounds
    call st_itema
    cmp bl, STN_NIARM
    jb .f1
    mov ax, [st_iups]
    mov [st_pups], ax
    mov ax, [st_irnd]
    mov [st_prnd], ax
    mov bl, [st_ibase]
.f1:
    mov [st_pit], bl
    mov byte [st_pctx], PX_HOLD
    mov al, [st_psl]            ; ...and what the slot holds now
    call st_thing
    jc .ic
    mov al, [st_thit]
    mov [st_pnow], al
    mov ax, [st_thup]
    mov [st_pnup], ax
    jmp short .ic
.th:
    mov al, [st_psl]            ; THE SLOT'S THING: a part, the thing, none
    cmp al, SL_SHIELD
    jb .t1
    mov byte [st_pctx], PX_PART
    mov byte [st_pic], STN_ICPART
    ret
.t1:
    call st_thing
    jnc .t2
    mov al, PX_NONE
    cmp byte [st_psl], SL_ALT
    jbe .t0
    inc ax
.t0:
    mov [st_pctx], al
    mov byte [st_pic], 0
    ret
.t2:
    mov al, [st_thit]
    mov [st_pit], al
    mov ax, [st_thup]
    mov [st_pups], ax
    mov byte [st_pctx], PX_FIT
.ic:
    call st_itemp               ; the icon: the item's glyph (past the table: the unknown's)
    mov al, [si + 16]
    cmp al, STN_NICON
    jb .i1
    mov al, STN_ICUNK
.i1:
    mov [st_pic], al
    ret

; st_picput - the icon wanted, put at the panel's first row when it is not
; the one the card shows (st_prow, after the row's text): its STN_ICC cells
; by 16 rows, opaque - the icon's 16 x 16 in the value's ink, the cell after
; it paper - so the cells it covers are never drawn as text (st_pcell).
; THE ICONS ARE THE ART's (TABLES, RRA_ICONS: data any module reads, RR_ABI
; 96), copied out to st_picb first, a row of STN_ICC bytes (st_blit's source
; is DS's); no ART, or none in it: a blank put
%if STN_ICC != 3 || RRA_ICONB != 32
 %error "rrstnpan: st_picput makes rows of three bytes from an icon's two"
%endif
st_picput:
    mov al, [st_pic]
    cmp al, [st_picon]
    je .x
    mov [st_picon], al
    mov ah, RRA_ICONB
    mul ah
    push ds
    pop es
    mov di, st_picb
    mov cx, 16
    cld
    push ds
    mov ds, [rr_ctx + RRC_TABLES]
    xor si, si
    cmp word [si], 'RR'         ; (the ART's magic: 'RRA', 1)
    jne .r
    mov si, [RRA_ICONS]
    or si, si
    jz .r
    add si, ax
.r:
    xor ax, ax                  ; (no icon: AX 0, every row blank)
    or si, si
    jz .w
    lodsw
.w:
    stosw
    mov al, 0
    stosb
    loop .r
    pop ds
    mov word [st_bsrc], st_picb
    mov word [st_bss], 3
    call st_lyb
    mov ax, [bx + LT_RX]
    add ax, 8
    mov [st_bx], ax
    mov ax, [st_ry]
    mov [st_by], ax
    mov word [st_bw], 8 * STN_ICC
    mov word [st_bh], 16
    mov byte [st_ink], R_VAL
    mov byte [st_pap], R_BG
    jmp st_blit
.x:
    ret

; st_pcell - SI = a panel row's cache, CX its cells: its first STN_ICC cells
; (the icon's) made to read as what the line holds there - spaces of an
; attribute no text has - so st_tput never draws them
ST_AICON    equ 0FEh
st_pcell:
    mov bx, STN_ICC - 1
.l:
    mov byte [si + bx], ' '
    mov byte [st_tb + bx], ' '
    mov byte [st_ta + bx], ST_AICON
    push bx
    add bx, cx
    mov byte [si + bx], ST_AICON
    pop bx
    dec bx
    jns .l
    ret

; --- a line's halves (rrship._pl): the left at cell 0 or STN_ICC, the right
; at the line's end when a cell is left between them, else not at all ---
st_pl3:                         ; st_db at cell STN_ICC
    mov di, STN_ICC
    jmp short st_plat
st_dcpl0:                       ; (size pass 3) SI's string, then st_pl0
    call st_dcat
st_pl0:                         ; st_db at cell 0
    xor di, di
st_plat:
    call st_dblen               ; (keeps SI, DI)
    add cx, di
    mov [st_pll], cx
    call st_lydn
    dec cx
    mov al, AT_VAL
    call st_tat
    jmp st_dclr
st_plr:                         ; st_db at the right, if it fits
    mov si, st_db
st_plrs:                        ; DS:SI the same
    call st_slen                ; (keeps SI)
    add cx, [st_pll]
    inc cx
    call st_lyb
    cmp cx, [bx + LT_DN]
    jae .x                      ; (left + right >= the line's cells: none)
    jmp st_rput
.x:
    ret

; st_dten - AX = tenths -> 'a.b' onto st_db
st_dten:
    xor dx, dx
    mov cx, 10
    div cx
    push dx
    call st_dnumw
    mov al, '.'
    call st_dch
    pop ax
    add al, '0'
    jmp st_dch

; st_wstat - AL = a weapon, DX = its two upgrades -> st_wrec its ENGINE
; RECORD with them (rrship.weapon_rec: rd_wup, the derive's own)
st_wstat:
    push ds
    pop es
    mov bl, al
    mov [st_t6], dx
    mov ah, RRW_RECSZ
    mul ah
    add ax, rrw_rec
    mov si, ax
    mov di, st_wrec
    mov cx, RRW_RECSZ
    cld
    rep movsb
    mov dl, bl
    mov di, st_wrec
    mov al, [st_t6]
    push dx
    call rd_wup
    pop dx
    mov al, [st_t6 + 1]
    jmp rd_wup

; st_wbon - st_wrec AS FLOWN on the ship's hull (rrship.wflown, the owner
; 2026-12-12: a fitted weapon's numbers are combat's): its damage with the
; class's bonus, rd_derive's step - dmg + (dmg x bonus >> 8), at most 255.
; Clobbers AX BX
st_wbon:
    mov bl, [st_ci]
    xor bh, bh
    shl bx, 1
    mov al, [st_wrec + FSW_dmg]
    mul byte [rd_cls + bx + 1]
    mov al, ah
    xor ah, ah
    add al, [st_wrec + FSW_dmg]
    adc ah, 0
    jz .b
    mov al, 255
.b:
    mov [st_wrec + FSW_dmg], al
    ret

; st_weff - (REGULUS-SPEC 19.18.13.2, the arms audit of 2026-12-18)
; st_wrec AS THE PANEL SAYS IT, what a press flies (rrship.wpanel): a
; MISSILE's cool at least MSL_COOL, a BOLT's range its reach (life x
; speed / 128), a DRAW's full draw (dmg + lead / 3, cool + lead, energy x
; lead), a NOVA's least hit (dmg + energy >> NOVA_SH). Clobbers AX CX
st_weff:
    mov al, [st_wrec + FSW_kind]
    mov ah, al
    and ax, FWK_FXMASK << 8 | FWK_MASK
    cmp al, FWK_MSL
    jne .b
    cmp byte [st_wrec + FSW_cool], FMSL_COOL
    jae .x
    mov byte [st_wrec + FSW_cool], FMSL_COOL
.x:
    ret
.b:
    cmp al, FWK_BOLT
    jne .d
    mov al, [st_wrec + FSW_life]
    mul byte [st_wrec + FSW_speed]
    mov cl, 7
    shr ax, cl
    mov [st_wrec + FSW_range], al
    ret
.d:
    cmp al, FWK_BEAM
    jne .x
    mov al, [st_wrec + FSW_energy]
    cmp ah, FWK_FX_NOVA << FWK_FXSH
    jne .dr
%rep FNOVA_SH
    shr al, 1
%endrep
    jmp short .dm
.dr:
    cmp ah, FWK_FX_DRAW << FWK_FXSH
    jne .x
    mov cl, [st_wrec + FSW_lead]
    mul cl                      ; the energy x lead, at most 255
    or ah, ah
    jz .de
    mov al, 255
.de:
    mov [st_wrec + FSW_energy], al
    add [st_wrec + FSW_cool], cl    ; the cycle cool + lead, at most 255
    jnc .dc
    mov byte [st_wrec + FSW_cool], 255
.dc:
    mov al, cl                  ; the hit dmg + lead / 3
    xor ah, ah
    mov cl, 3
    div cl
.dm:
    add [st_wrec + FSW_dmg], al     ; (at most 255)
    jnc .x
    mov byte [st_wrec + FSW_dmg], 255
    ret

; st_wrate -> AX = st_wrec's rate in tenths a second (364 / cool)
st_wrate:
    mov cl, [st_wrec + FSW_cool]
    xor ch, ch
    mov ax, 364
    xor dx, dx
    div cx
    ret

; st_phold -> AX = the units of [st_pit] in the hold (an instance counted
; as its bare item: rrship.hold_count)
st_phold:
    xor dx, dx
    xor cx, cx
.l:
    mov al, cl
    call st_cellat
    jc .n
    or al, al
    jz .n
    call st_itema
    cmp bl, STN_NIARM
    jb .b
    mov bl, [st_ibase]
.b:
    cmp bl, [st_pit]
    jne .n
    mov al, ah
    xor ah, ah
    add dx, ax
.n:
    inc cx
    cmp cx, 32
    jb .l
    mov ax, dx
    ret

; st_panl - the panel's line [st_t3] - its list's rows (AX) into st_tb/st_ta
; -> AL 0 (text)
st_panl:
    sub [st_t3], ax             ; (k, the panel's line: put back at the end)
    push ax
    call st_dclr
    mov word [st_pll], 0
    mov al, [st_pctx]
    cmp al, PX_PART
    jne .n0
    call st_ppart2
    jmp short .x
.n0:
    jb .it
    cmp word [st_t3], 0         ; AN EMPTY SLOT: its word, the rest blank
    jne .x
    mov si, st_s_nowpn
    cmp al, PX_NONE
    je .n1
    mov si, st_s_noutl
.n1:
    call st_dcat
    call st_pl3
    jmp short .x
.it:
    call st_itemp
    mov al, [si + 15]
    test al, STN_NITFW
    jz .u
    call st_pwpn
    jmp short .x
.u:
    test al, STN_NITFU
    jz .g
    call st_putl
    jmp short .x
.g:
    call st_pgood
.x:
    cmp word [st_t3], 0         ; (19.18.13.1) past its name's line, the
    je .x0                      ; line's words: a value's white, a label's
    call st_pwords              ; the label's
.x0:
    pop ax
    add [st_t3], ax
    xor al, al
    ret

; st_pwords - st_tb/st_ta's line: every word of AT_VAL cells that holds no
; digit made AT_LAB (rule B: DAMAGE 2, RANGE 1.2KM, ON ENERGY: NO ROUNDS)
st_pwords:
    call st_lydn
    xor si, si
.w:
    call st_pgw.wd              ; the next word: DI..SI, AH its digits
    jz .x
    or ah, ah
    jnz .w
.m:
    cmp byte [st_ta + di], AT_VAL
    jne .k
    mov byte [st_ta + di], AT_LAB
.k:
    inc di
    cmp di, si
    jb .m
    jmp short .w
.x:
    ret

; st_pname - SI = an item's record: its name (10 at most) at cell STN_ICC
st_pname:
    call st_dcat10
    jmp st_pl3

; st_pmass - SI = an item's record: 'MASS nT' at the right
st_pmass:
    mov al, [si + 13]
    push ax
    mov si, st_s_pm
    call st_dcat
    pop ax
    call st_dnum
    mov al, 'T'
    call st_dch
    jmp st_plr

; st_plast - the last line: IN THE HOLD n (the market's), the comparison
; with what the slot holds (a FIT row's), or the fitted weapon's upgrades
st_plast:
    cmp byte [st_pctx], PX_HOLD
    je .cmp
    cmp byte [st_pctx], PX_FIT
    je .fit
    cmp byte [st_pctx], PX_INV  ; (28.11.10) the hidden cell's popup
    jne .ih
    push es
    call st_thce
    pop es
    cmp al, [st_cur]
    jne .ih
    mov si, st_s_khidc
    jmp st_dcpl0
.ih:
    mov si, st_s_inh
    call st_dcpl0
    call st_phold
    call st_dnumw
    jmp st_plr
.fit:
    call st_itemp               ; (a utility fitted: nothing)
    test byte [si + 15], STN_NITFW
    jz st_pwords.x
    mov si, st_s_upgs           ; UPGRADES RT2 PW1, or NO UPGRADES
    mov dx, [st_pups]
    or dx, dx
    jnz .u0
    mov si, st_s_noupg
.u0:
    call st_dcat
    mov dx, [st_pups]
    mov al, dl
    call .tag
    mov al, [st_pups + 1]
    call .tag
    jmp st_pl0
.tag:
    or al, al
    jnz .zs12
.zj12: ret
.zs12:
    push ax
    call st_dsp
    pop ax
    jmp st_utag
.cmp:
    mov bl, [st_pnow]           ; NOW <name> | DMG d r.r/S (a weapon), its
    or bl, bl                   ; mode (a utility); NOW: NOTHING FITTED
    jnz .c1
    mov si, st_s_nownf
    jmp st_dcpl0
.c1:
    call st_item
    test byte [si + 15], STN_NITFW
    jz .cu
    mov al, [si + 17]
    mov dx, [st_pnup]
    call st_wstat
    call st_wbon                ; (what the slot flies now: as flown)
    call st_weff
    mov si, st_s_dmg
    call st_dcatsp
    mov al, [st_wrec + FSW_dmg]
    call st_dnumsp
    call st_wrate
    call st_dten
    mov si, st_s_ps
    call st_dcat
    jmp short .cr
.cu:
    test byte [si + 15], ITF_PART   ; (2026-12-11: a part, its name alone)
    jnz .cr
    mov al, [si + 17]           ; (a utility: its mode's word)
    call st_umode
    call st_dcat
.cr:
    mov si, st_db               ; the right kept in st_pdb; the name if
    mov di, st_pdb              ; 'NOW ' + it + a cell + the right fit,
    push ds                     ; else the label
    pop es
    mov cx, 24
    cld
    rep movsb
    mov si, st_pdb
    call st_slen
    mov [st_t6], cx
    call st_dclr
    mov si, st_s_now
    call st_dcat
    mov bl, [st_pnow]
    call st_item
    push si
    call st_dcat10
    call st_dblen
    pop si
    add cx, [st_t6]
    inc cx
    call st_lyb
    cmp cx, [bx + LT_DN]
    jb .cn
    call st_dclr                ; (too long: the label)
    push si
    mov si, st_s_now
    call st_dcat
    pop si
    add si, 10
    mov cx, 3
    call st_dcatn
.cn:
    call st_pl0
    mov si, st_pdb
    jmp st_plrs
.x:
    ret

; st_umode - AL = a utility -> SI = its mode's word
st_umode:
    mov bl, RRU_ROWSZ
    mul bl
    mov si, ax
    mov al, [si + rru_row + RRUR_MODE]
    mov cl, 8
    mul cl
    add ax, st_s_um
    mov si, ax
    ret

; st_pwpn - A WEAPON's line [st_t3] (rrship.item_panel): its name and form,
; its speed and mass, damage and rate, range and energy, its rounds, its FX,
; the last line
st_pwpn:
    mov al, [si + 17]
    mov [st_pwid], al
    mov dx, [st_pups]
    push si
    call st_wstat
    mov al, [st_pctx]           ; (PX_HOLD, PX_FIT: as flown on this hull,
    dec ax                      ; rrship.PANEL_FLOWN)
    cmp al, PX_FIT - PX_HOLD
    ja .nb
    call st_wbon
.nb:
    call st_weff
    pop si
    mov bl, [st_pwid]
    mov al, RRW_ROWSZ
    mul bl
    mov di, ax
    add di, rrw_row             ; DI = its row
    call st_t3bx
    shl bx, 1
    jmp [.tab + bx]
.tab:   dw .l0, .l1, .l2, .l3, .l4, .l5, st_plast
.l0:
    push di
    call st_pname
    pop di
    mov bl, [di + RRWR_FORM]    ; BEAM M
    xor bh, bh
    mov al, 5
    mul bl
    add ax, st_s_wt
    mov si, ax
    call st_dcatsp              ; (they keep DI)
    mov bl, [di + RRWR_SIZE]
    xor bh, bh
    mov al, [st_s_sz + bx]
    call st_dch
    jmp st_plr
.l1:
    push si
    mov al, [st_wrec + FSW_speed] ; SPEED n M/S (speed x 3641 / 200), or
    or al, al                   ; INSTANT HIT
    jz .l1i
    xor ah, ah
    mov dx, 3641
    mul dx
    mov cx, 200
    div cx
    push ax
    mov si, st_s_speed
    call st_dcat
    pop ax
    call st_dnumw
    mov si, st_s_mps
    call st_dcat
    jmp short .l1p
.l1i:
    mov si, st_s_inst
    call st_dcat
.l1p:
    call st_pl3
    pop si
    jmp st_pmass
.l2:
    mov si, st_s_damage         ; DAMAGE n | RATE a.b/S
    call st_dcat
    mov al, [st_wrec + FSW_dmg]
    call st_dnum
    call st_pl0
    mov si, st_s_rate
    call st_dcat
    call st_wrate
    call st_dten
    mov si, st_s_ps
    call st_dcat
    jmp st_plr
.l3:
    mov si, st_s_range          ; RANGE a.bKM | NRG n/SHOT, or NO NRG
    call st_dcat
    mov al, [st_wrec + FSW_range]
    mov ah, 64
    mul ah
    mov cl, 100
    div cl
    xor ah, ah
    call st_dten
    mov si, st_s_km
    call st_dcpl0
    mov al, [st_wrec + FSW_energy]
    or al, al
    jnz .l3e
    mov si, st_s_nonrg
    jmp st_plrs
.l3e:
    push ax
    mov si, st_s_wnrg
    call st_dcat
    pop ax
    call st_dnum
    mov si, st_s_shot
    call st_dcat
    jmp st_plr
.l4:
    mov bl, [st_pwid]           ; THE ROUNDS: the rack (a fitted mount's own)
    xor bh, bh
    mov al, [stn_wrack + bx]
    cmp byte [st_pctx], PX_FIT
    jne .l4r
    mov al, [st_psl]
    call st_mfit
    mov al, ah
.l4r:
    mov [st_prack], al
    or al, al
    jnz .l4a
    mov si, st_s_onnrg          ; ON ENERGY: NO ROUNDS
    jmp st_dcpl0
.l4a:
    mov si, st_s_rack
    call st_dcat
    cmp byte [st_pctx], PX_FIT
    jne .l4b
    call st_ess ; RACK a/b | RSV c
    mov bl, [st_psl]
    xor bh, bh
    mov al, [es:SHIP + RRSH_AMMO + bx]
    call st_dnsl
    mov al, [st_prack]
    call st_dnum
    call st_pl0
    mov si, st_s_ajmp + 2       ; (RR_SIMVER 85, 12.7.11.2) LODESTONE - a TRUE
    cmp byte [st_wrec + FSW_kind], FWK_MSL | FWK_MFX_TRUE << FWK_FXSH
    je .l4s                     ; missile: no reserve, +1 A JUMP
    mov si, st_s_rsv + 2
    call st_dcat
    mov bl, [st_psl]
    xor bh, bh
    shl bx, 1                   ; (ES is STATE yet)
    mov ax, [es:SHIP + RRSH_RSV + bx]
    call st_dnumw
    jmp st_plr
.l4b:
    mov al, [st_prack]          ; RACK n | 1ST RACK FREE (the market's),
    call st_dnum                ; CARRIES n or ARRIVES EMPTY (the hold's)
    call st_pl0
    mov si, st_s_1st
    cmp byte [st_pctx], PX_MKT
    je .l4s
    mov si, st_s_empty
    mov ax, [st_prnd]
    or ax, ax
    jz .l4s
    push ax
    mov si, st_s_carr
    call st_dcat
    pop ax
    call st_dnumw
    jmp st_plr
.l4s:
    jmp st_plrs
.l5:
    mov al, [st_wrec + FSW_kind] ; ITS FX's words (a missile's are its own),
    and al, FWK_FXMASK          ; else LARGE HULLS ONLY for a large hull's
    mov cl, FWK_FXSH
    shr al, cl
    cmp byte [di + RRWR_FORM], RRWT_MSL
    jne .l5a
    add al, 8
.l5a:
    mov bl, al
    mov si, stn_fxw
    call st_strn
    jnz .l5w
    mov si, st_s_large
    test byte [di + RRWR_FLAGS], RRWF_LARGE
    jnz .l5w
    mov si, st_s0
.l5w:
    call st_dcat
.l5x:
    call st_pl0                 ; ...and DAMAGE A SECOND at the right where it
    mov al, [st_wrec + FSW_dmg] ; fits (dmg x 364 / cool tenths, 65535 at
    mov ah, 0                   ; most: rrship.wdps - a PAIR's two a press)
    mov cl, [st_wrec + FSW_kind]
    and cl, FWK_FXMASK | FWK_MASK
    cmp cl, FWK_MFX_PAIR << FWK_FXSH | FWK_MSL
    jne .l5q
    shl ax, 1
.l5q:
    mov dx, 364
    mul dx
    mov cl, [st_wrec + FSW_cool]
    xor ch, ch
    cmp dx, cx
    jb .l5d
    mov ax, 65535
    jmp short .l5e
.l5d:
    div cx
.l5e:
    push ax
    mov si, st_s_dps
    call st_dcat
    pop ax
    call st_dten
    jmp st_plr

; st_putl - A UTILITY's line [st_t3]: its name and mode, its flag's word and
; mass, its two lines, two blank, the last
st_putl:
    mov al, [si + 17]
    mov [st_pwid], al
    call st_t3bx
    shl bx, 1
    jmp [.tab + bx]
.tab:   dw .l0, .l1, .l2, .l3, .lx, .lx, st_plast
.l0:
    call st_pname
    mov al, [st_pwid]
    call st_umode
    jmp st_plrs
.l1:
    push si
    mov al, [st_pwid]           ; LARGE HULLS, USED ONCE (the first of
    mov bl, RRU_ROWSZ           ; them), or nothing (UF_LATER's INERT
                                ; retired: MASTHEAD works when fitted)
    mul bl
    mov bx, ax
    mov al, [bx + rru_row + RRUR_FLAGS]
    mov si, st_s_ularge
    test al, RRUF_LARGE
    jnz .f
    mov si, st_s_uonce
    test al, RRUF_ONCE
    jnz .f
    mov si, st_s0
.f:
    call st_dcat
    call st_pl3
    pop si
    jmp st_pmass
.l2:
.l3:
    mov bl, [st_pwid]
    shl bl, 1
    mov si, stn_udesc
    call st_strn
    jz .lx
    cmp word [st_t3], 2
    je .d
    call st_slen                ; (the second: after the first's NUL)
    add si, cx
    inc si
.d:
    jmp st_dcpl0
.lx:
    ret

; st_pgood - A GOOD's line [st_t3]: its name and kind, mass and stack, its
; line, its value and the price here, what the station pays, the last
st_pgood:
    call st_t3bx
    shl bx, 1
    jmp [.tab + bx]
.tab:   dw .l0, .l1, .l2, .l3, .l4, .lx, st_plast
.l0:
    mov al, [si + 15]
    push ax
    call st_pname
    pop ax
    mov si, st_s_gmsn
    test al, ITF_MISSION
    jnz .k
    mov si, st_s_gkeep
    test al, ITF_KEEP
    jnz .k
    mov si, st_s_gpart
    test al, ITF_PART
    jnz .k
    mov si, st_s_good
.k:
    jmp st_plrs
.l1:
    push si
    mov al, [si + 13]
    push ax
    mov si, st_s_pm
    call st_dcat
    pop ax
    call st_dnum
    mov al, 'T'
    call st_dch
    call st_pl3
    pop si
    mov al, [si + 14]
    push ax
    mov si, st_s_stack
    call st_dcat
    pop ax
    call st_dnum
    jmp st_plr
.l2:
    mov al, [st_pit]            ; (28.11.11) CONTRABAND: LEGAL HERE or BANNED
    cmp al, STN_NICON0          ; HERE (docked at a market), in place of the
    jb .l2n                     ; role's word
    cmp al, STN_NICON0 + STN_NICONN
    jae .l2n
    mov si, st_s_kcon
    call st_dcpl0
    mov al, [st_pit]
    call st_trgi
    jnc .zs13
.zj13: ret
.zs13:
    mov bl, [st_tr + si]
    mov si, st_s_kban
    or bl, bl
    jz .l2r
    mov si, st_s_klgl
.l2r:
    jmp st_plrs
.l2n:                           ; (28.7) a TRADE GOOD docked: its ROLE here
    call st_trgi                ; (MADE HERE ... WANTED: the words after
    jc .l2a                     ; the first STN_NGDESC items'); else what it
    mov bl, [st_tr + si]        ; is (the first STN_NGDESC items')
    call st_surf0               ; (28.12.6) a settlement's PRODUCES: GROWN
    je .l2c                     ; HERE (a colony's), DUG HERE (a camp's)
    cmp bl, 1
    jne .l2c
    mov si, st_s_kdug
    cmp byte [st_skind], 0
    je .l2d
    mov si, st_s_kgrw
.l2d:
    jmp st_dcpl0
.l2c:
    add bl, STN_NGDESC
    jmp short .l2b
.l2a:
    mov bl, [st_pit]
    xor bh, bh
    cmp bl, STN_NGDESC
    jae .lx
.l2b:
    mov si, stn_gdesc
    call st_strn
    jz .lx
    jmp st_dcpl0
.l3:
    mov ax, [si + 18]           ; VALUE nCR | HERE nCR (docked: the station's)
    push ax
    mov si, st_s_value
    call st_dcat
    pop ax
    push ax
    call st_dnumw
    call st_dcr
    call st_pl0
    pop ax
    call st_scr0
    je .lx
    mov bl, [st_pit]
    call st_iprice
    or ax, ax                   ; (28.14: a trade good not sold here: no ask)
    jz .lx
    push ax
    mov si, st_s_here
    call st_dcat
    pop ax
    call st_dnumw
    call st_dcr
    jmp st_plr
.l4:
    call st_scr0                ; (in flight: no station to pay)
    je .lx
    mov bl, [st_pit]            ; STATION PAYS nCR - or (28.14) NOT BUYING
    call st_sunit
    or ax, ax
    mov si, st_s_nbuy
    jz .d4
    push ax
    mov si, st_s_pays
    call st_dcat
    pop ax
    call st_dnumw
    mov si, st_s_cr2
.d4:
    jmp st_dcpl0
.lx:
    ret

; st_ppart2 - the SHIELD's or the PLANT's line [st_t3] (rrship.part_panel):
; the PARTS tab's pane line k (st_pane), the first two moved STN_ICC cells
; right for the icon, the slot's word at the first's right
st_ppart2:
    mov al, [st_nsl]
    xor ah, ah
    add [st_t3], ax             ; (st_pane counts from the slots' end)
    push ax
    call st_pane
    pop ax
    sub [st_t3], ax
    cmp word [st_t3], 2
    jae .x
    call st_lyb                 ; the line STN_ICC cells right (no line of
    mov bx, [bx + LT_DN]        ; the pane's first two has a right half)
    dec bx
    dec bx
.m:
    cmp bx, STN_ICC
    jb .m1
    mov al, [st_tb + bx - STN_ICC]
    mov [st_tb + bx], al
    mov al, [st_ta + bx - STN_ICC]
    mov [st_ta + bx], al
    dec bx
    jmp short .m
.m1:
    mov byte [st_tb + bx], ' '
    dec bx
    jns .m1
    cmp word [st_t3], 0
    jne .x
    mov si, st_tb               ; the slot's word: its label (st_s_slots,
    call .len                   ; 7 cells, the spaces after it dropped)
    mov [st_pll], cx
    call st_dclr
    mov bl, [st_psl]
    xor bh, bh
    mov al, 7
    mul bl
    add ax, st_s_slots
    mov si, ax
    mov cx, 7
    call st_dcatn
    mov si, st_db + 6
.t:
    cmp byte [si], ' '
    jne .tx
    mov byte [si], 0
    dec si
    jmp short .t
.tx:
    jmp st_plr
.x:
    ret
.len:                           ; CX = the line's cells to its last non-space
    call st_lydn
    dec cx
.l:
    jcxz .lr
    mov bx, cx
    cmp byte [st_tb + bx - 1], ' '
    jne .lr
    loop .l
.lr:
    ret

; --- the panel's words -------------------------------------------------------
st_s_inh:    db 'IN THE HOLD', 0
st_s_noupg:  db 'NO UPGRADES', 0
st_s_upgs equ st_s_noupg + 3 ; (size pass 3: its tail)
st_s_nownf:  db 'NOW: NOTHING FITTED', 0
st_s_now:    db 'NOW ', 0
st_s_speed:  db 'SPEED ', 0
st_s_dspd equ st_s_speed ; (size pass 3: its tail)
st_s_mps:    db 'M/S', 0
st_s_ps equ st_s_mps + 1 ; (size pass 3: its tail)
st_s_inst:   db 'INSTANT HIT', 0
st_s_damage: db 'DAMAGE ', 0
st_s_rate:   db 'RATE ', 0
st_s_range:  db 'RANGE ', 0
st_s_km:     db 'KM', 0
st_s_nonrg:  db 'NO NRG', 0
st_s_nrg equ st_s_nonrg + 3 ; (size pass 3: its tail)
st_s_wnrg:    db 'NRG ', 0
st_s_shot:   db '/SHOT', 0
st_s_onnrg:  db 'ON ENERGY: NO ROUNDS', 0
st_s_trnd equ st_s_onnrg + 14 ; (size pass 3: its tail)
st_s_1st:    db '1ST RACK FREE', 0
st_s_empty:  db 'ARRIVES EMPTY', 0
st_s_dempty equ st_s_empty + 8 ; (size pass 3: its tail)
st_s_carr:   db 'CARRIES ', 0
st_s_ajmp:   db '  +1 A JUMP', 0    ; (RR_SIMVER 85: LODESTONE's rack, fitted;
                                    ; the panel's from +2, the pane's whole)
st_s_ularge: db 'LARGE HULLS', 0
st_s_uonce:  db 'USED ONCE', 0
st_s_gmsn:   db 'MISSION CARGO', 0
st_s_gkeep:  db 'KEEPSAKE', 0
st_s_gpart:  db 'SHIP PART', 0
st_s_good:   db 'TRADE GOOD', 0
st_s_stack:  db 'STACK ', 0
st_s_value:  db 'VALUE ', 0
st_s_here:   db 'HERE ', 0
st_s_pays:   db 'STATION PAYS ', 0
st_s_dps:    db 'DPS ', 0
st_s_fpop:   db 'ESC:CLOSE', 0

; =============================================================================
; THE INVENTORY'S POPUP (REGULUS-SPEC 19.18.14; rrship.inv_popup): D on the
; HOLD tab (in flight and docked, and the station's SELL grid) or the PARTS
; tab puts THE SAME PANEL over the right part's lower rows, in a frame; D or
; Esc takes it away, any other key takes it away and does what it does
; (st_key). What it covers is SAVED first - to the card's other page where
; there is one (Hercules, mode 0Dh: its view is R3D's to make afresh at the
; close anyway, 19.14.3), else to st_psv (CGA) - and PUT BACK at the close:
; no page row, cell or hull row drawn again, every pixel written once each
; way
; =============================================================================

; st_pgeo - the popup's rectangle for st_rxfer: from 2 rows above the
; panel's first text row to the rule over the detail line (kept), the right
; part's whole byte columns. -> AX = the panel's first row (st_lrq's L)
st_pgeo:
    call st_nbr
    sub ax, STN_PANR
    push ax
    mov cl, 3
    shl ax, cl
    call st_lyb
    add ax, [bx + LT_Y0]
    dec ax
    dec ax
    mov [st_xy], ax
    mov cx, [bx + LT_RY1]       ; (19.14.5: to the rows' end, the rule's
    sub cx, ax                  ; blank row and the rule kept)
    mov [st_xh], cx
    mov ax, [bx + LT_RX]
    mov cl, 3
    shr ax, cl
    mov [st_xc], ax
    mov ax, [bx + LT_RW]
    shr ax, cl
    mov [st_xw], ax
    mov word [st_xb], 0         ; (the other page)
    cmp word [st_pg1], 0
    jne .x
    mov word [st_xb], st_psv
.x:
    pop ax
.zret: ret

; st_popopen - Enter (D until 19.12.2): the popup for the cursor's item (a HOLD cell; PARTS' slot)
; if there is one to show
st_popopen:
    call st_scr0
    je .f
    cmp byte [st_foc], 1        ; (docked: SELL's cells only)
    jne st_pgeo.zret
    cmp byte [st_pg], PG_GRID
    jne st_pgeo.zret
    jmp short .h
.f:
    cmp byte [st_tab], 2
    je .p
    call st_tab0
    jne st_pgeo.zret
.h:
    call st_cellget             ; A HOLD CELL: its item, bare, with an
    jc st_pgeo.zret                       ; instance's upgrades and rounds
    or al, al
    jz st_pgeo.zret
    xor dx, dx
    mov [st_pups], dx
    mov [st_prnd], dx
    call st_itema
    cmp bl, STN_NIARM
    jb .h1
    mov bl, [st_ibase]
    or bl, bl
    jz st_pgeo.zret
    mov ax, [st_iups]
    mov [st_pups], ax
    mov ax, [st_irnd]
    mov [st_prnd], ax
.h1:
    mov [st_pit], bl
    mov byte [st_pctx], PX_INV
    call st_psubj.ic
    jmp short .go
.p:
    call st_psubj.o1            ; PARTS: the slot's thing (st_foc 0: the slots')
.go:
    call st_pgeo                ; SAVED, then drawn
    push ax
    xor al, al
    call st_rxfer
    mov byte [st_popu], 1
    mov byte [st_picon], 0FFh
    mov di, st_cpop
    mov cx, STN_PANR * 41
    call st_ffw
    call st_lyrx                ; THE FRAME: a line over the panel and down
    add ax, [si + LT_RW]
    mov [st_t5], ax             ; (the right part's right edge)
    mov bx, [st_xy]
    mov ax, [si + LT_RX]
    add ax, 3
    mov cx, ax
    inc cx
    inc cx
    mov dx, 1
    call st_spanbg              ; row 0: paper, then the line to the edge
    call st_lyrx
    add ax, 5
    mov cx, [st_t5]
    mov bx, [st_xy]
    mov dx, 1
    mov byte [st_role], R_FRM
    call st_span
    call st_lyrx                ; row 1: paper
    add ax, 3
    mov cx, [st_t5]
    mov bx, [st_xy]
    inc bx
    mov dx, 1
    call st_spanbg
    mov ax, 3                   ; the left: paper, the line, paper
    mov cx, 2
    call .col
    mov byte [st_role], R_FRM
    mov ax, 5
    mov cx, 1
    call .col
    mov byte [st_role], R_BG
    mov ax, 6
    mov cx, 2
    call .col
    pop ax                      ; THE PANEL's rows
    mov [st_t4], ax
    xor cx, cx
.r:
    push cx
    call st_poprow
    pop cx
    inc cx
    cmp cx, STN_PANR
    jb .r
    jmp st_foot
.col:                           ; CX columns from the right part's x + AX,
    mov si, [st_ly]             ; from row 2 to the rectangle's end
    add ax, [si + LT_RX]
    add cx, ax
    mov bx, [st_xy]
    inc bx
    inc bx
    mov dx, [st_xh]
    dec dx
    dec dx
    jmp st_span
.x:
    ret

; st_poprow - CX = the popup's line k ([st_t4] the panel's first row):
; made (st_panl) and put through the popup's own cache (st_cpop) - the
; icon's cells kept out of it, the icon after the first line, the last line
; 7 pixel rows (the rule under it is the page's)
st_poprow:
    push cx
    call st_tclrd
    call st_dclr
    pop cx
    push cx
    mov ax, [st_t4]
    add ax, cx
    mov [st_t3], ax
    mov ax, [st_t4]
    call st_panl
    call st_rowy
    mov [st_ry], ax
    pop cx
    push cx
    cmp cx, STN_PANR - 1
    jne .h
    mov word [st_th], 7
.h:
    call st_lyb
    mov ax, [bx + LT_DN]
    dec ax
    push ax
    shl ax, 1
    mul cx
    add ax, st_cpop
    mov si, ax
    pop cx
    pop dx
    push dx
    cmp dx, 1
    ja .t
    push si
    call st_pcell
    pop si
.t:
    call st_lyb
    mov ax, [bx + LT_RX]
    add ax, 8
    mov cx, [bx + LT_DN]
    dec cx
    mov bx, [st_ry]
    call st_tput
    pop cx
    call st_th8
    or cx, cx
    jnz .x
    jmp st_picput
.x:
    ret

; st_popclose - what the popup covered put back; the foot strip's keys
st_popclose:
    call st_pgeo
    mov al, 1
    call st_rxfer
    mov byte [st_popu], 0
    jmp st_foot
