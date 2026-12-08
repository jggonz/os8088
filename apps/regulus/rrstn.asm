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
%include "rrkeys.inc"             ; the typed keys' scancodes (REGULUS-SPEC 19.12.2)
%include "rrsimeq.inc"          ; (FSS_*, and FS_PNAMES: the classes' names)
%include "rrtopic.inc"          ; (the topics: TUTOR and STORY, the pages')

ST_VER      equ 0x0100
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
    mov byte [st_sh1], 0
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
ST_PAPER0   equ 0               ; R_BG's colour in all three formats: the
                                ; hull's rows (st_hrow) write black as 0
st_col1:    db ST_PAPER0, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh
st_col2:    db ST_PAPER0, 1, 3, 1, 1, 2, 2, 3, 2, 1
st_col4:    db ST_PAPER0, 13, 15, 5, 13, 8, 10, 9, 8, 2
%if ST_PAPER0 != 0
 %error "rrstn: st_hrow and st_hset take the paper's colour as 0"
%endif
st_hpat:    db 0AAh, 0, 0AAh, 055h, 0FFh, 0FFh  ; the hull's rows: 1bpp's 25%
                                ; dots, CGA's checker, mode 0Dh's flat navy
%define ST_E4(n) ((((n) >> 3) & 1) * 0C0h + (((n) >> 2) & 1) * 30h + (((n) >> 1) & 1) * 0Ch + ((n) & 1) * 3)
st_e16l:                        ; CGA: a byte's 8 pixels -> two card bytes'
%assign st_v 0                  ; masks (2 bits a pixel): the first byte by
%rep 256                        ; the byte's value (BH 0), and the second
    db ST_E4(st_v >> 4)         ; (st_e16h) - two byte tables, so that BX is
 %assign st_v st_v + 1          ; the value with no shift
%endrep
st_e16h:
%assign st_v 0
%rep 256
    db ST_E4(st_v & 15)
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
LT_TY   equ 32      ; (19.14.5) BREATHING ROOM: the title's row (a blank row
LT_TR   equ 34      ; over it), the title's rule (0FFFFh none), the text
LT_Y0   equ 36      ; rows' first y (panel and right part), the detail
LT_DR   equ 38      ; line's rule (0FFFFh none), the gutter's top and height,
LT_G0   equ 40      ; the list's GAP rows over the detail panel (the rule's
LT_GH   equ 42      ; row, 19.18.13; PARTS' too), the view's height
LT_LG   equ 44
LT_VH   equ 46
LT_BK   equ 48      ; -> the blank strips (st_rules: x0, x1, y, h; 0FFFFh ends)
st_lylo:    dw 8, 14, 64, 192, 115, 68, 11, 185, 104, 118, 24, 32, STN_MSGX0, STN_MSGY0, 2, STNC_OUT0
            dw 1, 9, 11, 116, 9, 108, 1, 128, st_bklo
st_lyh:     dw 14, 24, 112, 336, 190, 120, 24, 320, 160, 196, 42, 56, STN_MSGX1, STN_MSGY1, 4, STNC_OUT1
            dw 2, 11, 14, 192, 11, 182, 1, 208, st_bkh
st_bklo:    dw 0, 256, 0, 1,  0, 256, 10, 1,  0, 64, 123, 5,  64, 256, 115, 1
            dw 64, 256, 117, 1,  64, 256, 126, 2,  64, 66, 11, 104,  67, 72, 11, 104, 0FFFFh
st_bkh:     dw 0, 448, 0, 2,  0, 448, 10, 1,  0, 448, 12, 2,  0, 112, 206, 2
            dw 112, 448, 190, 2,  112, 448, 193, 3,  112, 448, 204, 4
            dw 112, 114, 14, 176,  115, 120, 14, 176, 0FFFFh

; =============================================================================
; FRAME
; =============================================================================
st_frame:
    mov [st_tnow], dx           ; (the tick counter: a talk's typing clock)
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
    mov al, [es:RRSL + RRSL_HOLD] ; I, H, a dock): a screen afresh, even
    and al, 7Fh                 ; if the last mode STN drew was this one -
    jz .na                      ; and 3, 4 the PAGES (rrstnpg.inc)
    mov [st_preq], al
    and byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW
    mov byte [st_lmode], 0FFh
.na:
    mov al, [G(RRG_GEN)]
    cmp bl, [st_lmode]
    jne .op
    cmp al, [st_gen]
    je .k0
.op:
    cmp bl, [st_lmode]          ; (a new GEOMETRY under the pages - a door's
    jne .op1                    ; mode set: the page drawn afresh, where it
    cmp byte [st_scr], ST_PAGES ; was)
    jne .op1
    mov [st_gen], al
    mov byte [st_fsvd], 0
    mov byte [st_gkeep], 0
    mov al, [st_pgk]
    mov ah, [st_pfrom]
    call st_pgo0
    jmp .k0
.op1:
    mov [st_lmode], bl
    mov [st_gen], al
    mov es, [rr_ctx + RRC_SCENE] ; (the foot answers a save made in THIS
    xor al, al                  ; screen, never one held from the flight:
    mov [es:RRSL + RRSL_NHOLD], al ; st_nsaid, 19.12.2)
    mov [st_nsd], al
    cmp bl, RRMO_STATION
    jne .s
    inc ax
.s:
    mov [st_scr], al
    mov byte [st_arm], 0
    mov byte [st_gone], 0
    mov byte [st_fsvd], 0       ; (the foot strip on the card is the cockpit's)
    mov byte [st_gkeep], 0      ; (and the page on the glass chosen afresh)
    mov byte [st_popu], 0        ; (no popup up: 19.18.14)
    mov byte [st_pin], 0
    xor ah, ah                  ; THE PAGES asked from the flight: the
    xchg ah, [st_preq]          ; link's RRSL_HOLD 3 the tutorial, 4 the talk,
    sub ah, 2                   ; or STATE's RRST_PGREQ (SCR's H, a hail's
    jbe .os                     ; talk: it outlives a door, the link does not)
    call st_tbg                 ; (the link's 4: the backstory)
    jmp short .o0
.os:
    mov es, [rr_ctx + RRC_STATE]
    xor ah, ah
    xchg ah, [es:RRST_PGREQ]
    or ah, ah
    jz .o1
    call st_tstate              ; (2: the talk block's talk)
.o0:
    mov al, ah
    xor ah, ah
    call st_pgo
    jmp short .k0
.o1:
    call st_oprep
    cmp byte [st_scr], 0        ; A STATION: the pages its run's ARRIVAL owes
    je .o2                      ; first (the intro step: the tutorial, the
    call st_intro               ; talk), the screen when they are done
    or al, al
    jz .o2
    mov byte [st_pin], 1
    mov ah, 2
    call st_pgo
    jmp short .k0
.o2:
    call st_odraw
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
    jne .ty
    mov byte [st_arm], 1
.ty:
    call st_nsaid
    cmp byte [st_scr], ST_PAGES ; A TALK: its typing, every frame
    jne .x
    cmp byte [st_pgk], PGK_TALK
    jne .x
    cmp byte [st_gone], 0
    jne .x
    call st_ttype
.x:
    clc
    retf

; st_open - the screen entered: the run read, the state set, ALL of it drawn
; on page 0 and copied to page 1
st_open:
    call st_oprep
    jmp st_odraw
st_oprep:
    call st_geo
    mov byte [st_half], 0
    mov word [st_th], 8
    mov byte [st_pcur], 0
    call st_run
    call st_srec                ; THE STATION RECORD (19.18), or the flight's
    call st_slots               ; (the slots: PARTS', OUTFIT's)
    mov byte [st_live], 0
    cmp byte [st_scr], 0
    je .ns
    call st_dock                ; DOCKED: the record brought up to the flight
.ns:
    ret
st_odraw:
    xor ax, ax
    mov [st_pg], al
    mov [st_fcur], al
    mov [st_orow0], ax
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
    call st_fsave               ; THE FOOT STRIP's pixels saved, to put back
                                ; at the close (the cockpit's own: CKPT)
    call st_rules
    call st_title
    call st_panel
    call st_right
    call st_detail
    call st_foot
    jmp st_copyall

; st_close - back to the flight, with NO MODE SET (the rows are CKPT: the
; cockpit stands): the link's RRSLH_VIEW tells R3D to make its view afresh
; (r3_draw, whatever the packet: a paged card's two views black and drawn
; whole, REGULUS-SPEC 19.14.3); on a card of
; one page R3D composes and copies only what it draws, so the view is put
; black here first (st_vclear)
st_close:
    cmp byte [st_scr], 0
    je .c0
    call st_leave
.c0:
    mov byte [st_gone], 1
    mov byte [st_lmode], 0FFh   ; (the next entry is a screen afresh)
    cmp word [st_pg1], 0
    jne .p
    call st_vclear
.p:
    call st_fback
    mov es, [rr_ctx + RRC_SCENE]
    or byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW
    mov al, RRMO_SYSTEM
    RR_SVC RRSV_MODEREQ
    ret

; st_fback - the foot strip as the cockpit had it, both pages (st_close's,
; a talk's DOCK)
st_fback:
    mov byte [st_fsvd], 0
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
    ret

; st_dock - the STATION screen opened (REGULUS-SPEC 17.10, 19.18.6; RR_ABI
; 66): in a run whose SET ship record is this flight's class, THE RECORD
; BROUGHT UP TO THE FLIGHT - hull, shield, energy, the racks, the flares and
; the routing out of FLT's block, as a save's sh_ship writes them
; (rrgal.ship_record) - so every service is priced and bought on the ship as
; it docked, never on the last save's; and the run's DOCK byte: the station
; (st_spoi + 1). Clobbers AX SI ES
st_dock:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    cmp byte [es:RRST_RUN + RRRN_SHIP + RRSH_SET], 1
    jne .d
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    cmp al, [es:RRST_SCEN + RRSN_PLAYER]
    jne .d
    push es                     ; THE RECORD AHEAD (RRSL_REFIT at the dock:
    mov es, [rr_ctx + RRC_SCENE] ; NEW RUN's set-up, sh_nset - its perks'
    cmp byte [es:RRSL + RRSL_REFIT], 0  ; hull and tank, 18.22.1): kept, and
    pop es                      ; LEAVE applies it to the flight
    jne .t
    mov si, RRST_RUN + RRRN_SHIP
    mov ax, [es:FS_phull]
    mov [es:si + RRSH_HULL], ax
    mov ax, [es:FS_pshield]
    mov [es:si + RRSH_SHIELD], ax
    mov ax, [es:FS_penergy]
    mov [es:si + RRSH_ENERGY], ax
    mov ax, [es:FS_pammo]
    mov [es:si + RRSH_AMMO], ax
    mov al, [es:FS_pflare]
    mov [es:si + RRSH_FLARES], al
    mov al, [es:FS_proute]
    mov [es:si + RRSH_ROUTE], al
    test byte [es:RRST_NAV + FNV_FLAGS], RRNVF_FUEL  ; (F1) and the TANKS out
    jz .t                       ; of NAV's block: REFUEL fills the record
    mov ax, [es:RRST_NAV + FNV_JFUEL]
    mov [es:si + RRSH_JFUEL], al
    mov [es:si + RRSH_SFUEL], ah
.t:
    call rd_reprieve            ; (a REPRIEVE spent in flight stays spent)
    mov byte [st_live], 1       ; (st_hud: the cockpit shows the record)
.d:
    mov al, [st_spoi]
    inc al                      ; (0FFh, no station: 0)
    mov [es:RRST_RUN + RRRN_DOCK], al
    jz .x
    dec ax                      ; DOCKED is GREETED (REGULUS-SPEC 20.7): a
    mov ah, al                  ; station you have docked at - NEW RUN's
    mov al, [es:RRST_RUN + RRRN_NODE] ; home, a CONTINUE's - hails no more
    call sr_make
    or byte [es:di], RRFS_GREET
.x:
    ret

; st_leave - LEAVE the station (REGULUS-SPEC 17.10, 19.18.6; RR_ABI 72). The
; ship record is ahead of the flight (RRSL_REFIT 1): THE DERIVED SHIP and the
; record's values go onto FLT's block NOW, each value the least of the
; record's and the new maximum, the hull at least 1 (rrship.launch_refit),
; and into FLT's ring as EVT_PSTAT and EVT_REFIT - so the next save's
; sh_ship copies back what STN wrote, and a replay meets it before the next
; tick. Then the LAUNCH asked of NAV's next tick (RRSL_LAUNCH: the station's
; POI + 1) and, in a run, the run's DOCK byte cleared and the save on the
; way out (RRSL_SAVE: SHL's first SYSTEM frame). Clobbers AX BX CX DX SI DI
st_leave:
    mov es, [rr_ctx + RRC_SCENE]
    xor al, al
    xchg al, [es:RRSL + RRSL_REFIT]
    or al, al
    jz .ln
    call st_pstat               ; (AL = the record's putil)
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_PSTAT], 0
    push ds
    mov dl, al
    mov ax, [rr_ctx + RRC_STATE]
    mov ds, ax                  ; DS = ES = STATE
    mov es, ax
    mov si, RRST_DSTAT
    mov di, FS_pstat
    mov cx, FSS_SIZE / 2
    cld
    rep movsw
    mov si, RRST_RUN + RRRN_SHIP
    mov ax, [si + RRSH_HULL]
    mov bx, FSS_hull_max
    call .min
    or ax, ax
    jnz .h
    inc ax
.h:
    mov [FS_phull], ax
    mov ax, [si + RRSH_SHIELD]
    mov bx, FSS_shield_max
    call .min
    mov [FS_pshield], ax
    mov ax, [si + RRSH_ENERGY]
    mov bx, FSS_energy_max
    call .min
    mov [FS_penergy], ax
    mov al, [si + RRSH_AMMO]
    mov bx, FSS_w + FSW_ammo
    call .minb
    mov [FS_pammo], al
    mov al, [si + RRSH_AMMO + 1]
    mov bx, FSS_w + FSW_SIZE + FSW_ammo
    call .minb
    mov [FS_pammo + 1], al
    mov al, [si + RRSH_FLARES]
    mov bx, FSS_flares
    call .minb
    mov [FS_pflare], al
    mov [FS_putil], dl          ; the record's utilities flown, their
    mov word [FS_utim], 0       ; cooldowns cleared (RR_SIMVER 32)
    test byte [RRST_NAV + FNV_FLAGS], RRNVF_FUEL ; (F1, RR_SIMVER 35) the
    jz .tk                      ; record's TANKS onto NAV's block, each at
    mov al, [si + RRSH_JFUEL]   ; most its capacity (rrsim's EVT_REFIT)
    cmp al, [RRST_NAV + FNV_JCAP]
    jbe .t1
    mov al, [RRST_NAV + FNV_JCAP]
.t1:
    mov [RRST_NAV + FNV_JFUEL], al
    mov al, [si + RRSH_SFUEL]
    cmp al, [RRST_NAV + FNV_JCAP + 1]   ; (the subspace tank's: NVB_SCAP)
    jbe .t2
    mov al, [RRST_NAV + FNV_JCAP + 1]
.t2:
    mov [RRST_NAV + FNV_SFUEL], al
.tk:
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL   ; THE RING: (0, 6) and the
    jnz .rx                     ; block, (0, 10) and the values - all, or
    mov bx, [RRST_REC + RRSR_N] ; the ring FULL (fl_evroom's rule)
    mov ax, RRSR_MAX
    sub ax, bx
    cmp ax, 2 + FSS_SIZE / 2 + 6
    jae .rr
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jmp short .rx
.rr:
    mov di, bx
    shl di, 1
    add di, bx
    add di, RRST_REC + RRSR_DATA
    mov ax, FEVT_PSTAT
    call .put
    mov si, FS_pstat
    mov cx, FSS_SIZE / 2
.pb:
    lodsw
    call .put
    loop .pb
    mov ax, FEVT_REFIT
    call .put
    mov ax, [FS_phull]          ; hull, shield, energy
    call .put
    mov ax, [FS_pshield]
    call .put
    mov ax, [FS_penergy]
    call .put
    mov ax, [FS_pammo]
    call .put
    mov al, [FS_pflare]
    mov ah, [FS_putil]
    call .put
    mov ax, [RRST_NAV + FNV_JFUEL]  ; (RR_SIMVER 35) the tanks: jump, sub
    call .put
.rx:
    pop ds
.ln:
    mov al, [st_spoi]           ; THE LAUNCH: from the station STN opened on
    cmp al, STN_NNOPOI
    je .nl
    inc ax
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_LAUNCH], al
.nl:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    mov byte [es:RRST_RUN + RRRN_DOCK], 0
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SAVE], 1
.x:
    ret
.min:                           ; AX = min(AX, the block's word at BX)
    cmp ax, [FS_pstat + bx]
    jbe .m
    mov ax, [FS_pstat + bx]
.m:
    ret
.minb:                          ; AL = min(AL, the block's byte at BX)
    cmp al, [FS_pstat + bx]
    jbe .m
    mov al, [FS_pstat + bx]
    ret
.put:                           ; a ring record (0, AX) at DI
    mov byte [di], 0
    mov [di + 1], ax
    add di, 3
    inc word [RRST_REC + RRSR_N]
    ret

; st_fxfer - THE FOOT STRIP (SCR's message slot, 20 cells x 8 rows, outside
; the view) between page 0 and st_fsv: AL 0 saved, 1 put back (st_rxfer)
st_fxfer:
    mov bx, [st_ly]
    mov cx, [bx + LT_MY]
    mov [st_xy], cx
    mov cx, [bx + LT_MX]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov [st_xc], cx
    mov word [st_xw], 20
    mov word [st_xh], 8
    mov word [st_xb], st_fsv
; st_rxfer - A RECTANGLE of whole card columns between page 0 and a buffer:
; [st_xy] its first row (view), [st_xc] its first column (view x / 8),
; [st_xw] columns, [st_xh] rows, [st_xb] the buffer (DS) - 0: the card's
; OTHER page (st_pg1) at the same offsets (19.18.14's popup); AL 0 saved, 1
; put back. Mode 0Dh a plane at a time (the read map; the map mask)
st_rxfer:
    mov [st_t0], al
    mov ax, [st_xy]
    add ax, [st_vy]
    push ax
    call st_crow
    pop ax
    mov cx, [st_xc]
    add cx, [st_vxc]
    mov dx, [st_xw]             ; bytes a row: a column's (1bpp, a plane), two (CGA)
    cmp byte [st_cpb], 1
    je .o
    shl cx, 1
    shl dx, 1
.o:
    add di, cx
    mov [st_t1], di             ; the first row's card offset
    and ax, [st_bmask]
    mov [st_t2], ax             ; its bank
    mov si, [st_xb]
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
    mov bp, [st_xh]
.r:
    push di
    mov cx, dx
    push ds
    cmp word [st_xb], 0
    je .pg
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
    jmp short .nx
.pg:
    push si                     ; THE OTHER PAGE: page 0 -> page 1 (saved),
    mov si, di                  ; page 1 -> page 0 (put back)
    mov ax, [st_pg0]
    mov es, [st_pg1]
    cmp byte [st_t0], 0
    je .g
    mov ax, [st_pg1]
    mov es, [st_pg0]
.g:
    mov ds, ax
    cld
    rep movsb
    pop si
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
    dec cx
    jz .pz
    jmp .pl
.pz:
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
    cmp ah, RRKY_HELP           ; F1 is H in every screen of ours (19.12.2:
    jne .h                      ; the tutorial; on a page, done)
    mov ah, RRKY_HELP_2
.h:
    cmp byte [st_scr], ST_PAGES ; (rrstnpg.inc)
    jne .q
    jmp st_kpg
.q:
    cmp byte [st_popu], 0        ; (19.18.14) THE POPUP up: any key takes it
    je .q1                      ; away; Esc does nothing else, Enter SELLS
    push ax                     ; on the station's SELL grid (19.12.2: the
    call st_popclose            ; popup is its INFO) and is the close
    pop ax                      ; on the inventory's tabs
    cmp al, 13
    jne .q0
    cmp byte [st_scr], 0
    je .k
    jmp st_sell
.q0:
    cmp al, 27
    je .k
.q1:
    cmp byte [st_ask], 0        ; an eject's question is modal
    je .n
    jmp st_kask
.n:
    cmp al, 13                  ; Enter on the inventory: the popup
    jne .n1                     ; (st_popopen says where; SELL's grid
    cmp byte [st_scr], 0        ; opens it in st_kstn)
    jne .n1
    jmp st_popopen
.n1:
    cmp byte [st_scr], 0
    je st_kinv
    jmp st_kstn
.k:
    ret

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

; the inventory's keys: arrows, E, Tab, I and Esc
st_kinv:
    cmp al, 27
    je .cl
    cmp ah, RRKY_HELP_2          ; H (F1): the tutorial, back to the hold
    jne .nh
    mov ax, 1 << 8 | PGK_HELP
    jmp st_pgo
.nh:
    cmp ah, RRKY_HOLD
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
    mov [st_pg], al
    call st_title
    call st_right
    call st_detail
    call st_foot
    jmp st_copyall
.nt:
    cmp byte [st_tab], 0
    jne .tk
    cmp ah, RRKY_EJECT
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
.tk:
    cmp byte [st_tab], 2        ; PARTS: up and down, a slot
    jne .x
    call st_arrow
    mov ah, [st_pcur]
    cmp al, 'u'
    je .pu
    cmp al, 'd'
    jne .x
    inc ah
    cmp ah, [st_nsl]
    jae .x
    jmp short .pm
.pu:
    or ah, ah
    jz .x
    dec ah
.pm:
    jmp st_slmove
.cl:
    jmp st_close
.x:
    ret

; st_kask - the eject's question: Y or Enter answers (and the second for
; mission cargo and the pilot's own effects), anything else takes it back
; (the one answer rule, 19.12.2)
st_kask:
    cmp al, 13
    je .y
    cmp ah, RRKY_YES
    jne .no
.y:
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
    mov al, ST_PNEW                 ; (SELL: NEW is the sale's)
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
    cmp byte [st_foc], FOC_FUEL
    jne .kf
    jmp st_kfuel
.kf:
    cmp byte [st_foc], FOC_MKT
    jne .k1
    jmp st_kmkt
.k1:
    cmp byte [st_foc], FOC_SLOT
    jb .k0
    jmp st_kout
.k0:
    cmp byte [st_foc], 0
    je .menu
    cmp al, 27                  ; the cells: Esc back to the menu
    jne .c1
    mov byte [st_foc], 0
    mov al, [st_cur]
    call st_cell
    jmp .redo
.c1:
    cmp al, 0Dh                 ; Enter: the item's POPUP, whose own Enter
    jne .c2                     ; sells (st_key; 19.12.2) - or, with none
    call st_popopen             ; to show, the sale at once
    cmp byte [st_popu], 0
    jne .x
    jmp st_sell
.c2:
    call st_arrow
    or al, al
    jz .x
    jmp st_move
.menu:
    push ax                     ; H (F1) the tutorial, T the pilot's talk
    mov al, ah                  ; (the pages, back to the station)
    mov ah, PGK_HELP
    cmp al, RRKY_HELP_2
    je .pg
    mov ah, PGK_TALK
    cmp al, RRKY_TALK
    jne .np
    call st_tbg
.pg:
    pop bx
    mov byte [st_pin], 0
    mov al, ah
    mov ah, 2
    jmp st_pgo
.np:
    pop ax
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
    cmp ah, ST_MLAST
    jae .x
    inc ah
.mv:
    mov al, ah
    xchg al, [st_sel]
    call st_pline1              ; the old entry plain, the new selected,
    mov al, [st_sel]            ; NEW and the detail line
    call st_pline1
.redo:
    mov al, ST_PNEW
    call st_pline1
    call st_detail
    call st_foot
    jmp st_copyall
.ent:
    mov al, [st_sel]            ; (greyed: its fact is the detail line, and
    call st_ent                 ; Enter does nothing)
    cmp byte [st_eok], 0
    je .x
    mov al, [st_sel]
    cmp al, M_SELL              ; SELL: the cells (the hold drawn again if
    jne .e1                     ; OUTFIT's page is up)
    cmp byte [st_pg], PG_GRID
    je .e0
    mov byte [st_pg], PG_GRID
    call st_right
.e0:
    mov byte [st_foc], 1
    mov al, [st_cur]
    call st_cell
    jmp short .redo
.e1:
    cmp al, M_BUY               ; BUY: the market's page and its cursor
    jne .e5
    mov byte [st_pg], PG_MARKET
    mov byte [st_foc], FOC_MKT
    mov byte [st_mcur], 0
    call st_right
    jmp st_orows
.e5:
    cmp al, M_OUTFIT            ; OUTFIT: its page, the slots' focus
    jne .e2
    mov byte [st_pg], PG_OUTFIT
    mov byte [st_foc], FOC_SLOT
    mov byte [st_pcur], 0
    call st_frows
    call st_right
    jmp st_orows
.e2:
    cmp al, M_REPAIR
    jne .e3
    jmp st_repair
.e3:
    cmp al, M_REARM
    jne .e6
    jmp st_service
.e6:
    cmp al, M_REFUEL            ; REFUEL: its page (19.18.10), the amounts
    jne .e7                     ; filled, the cursor on JUMP
    mov byte [st_pg], PG_FUEL
    mov byte [st_foc], FOC_FUEL
    mov byte [st_fcu], 0
    call st_ffill
    call st_right
    jmp st_orows
.e7:
    cmp al, M_LEAVE
    jne .x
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
    RR_JROW st_jrow             ; (15.10: the run's jump tank, CROWNS level)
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

; st_ldpts - THE POINTS in half pixels, words (st_pts: dw polygons; each dw
; points, x, y ...) from the class's outline; [st_half] 1: at half size (the
; SHIP tab's schematic)
st_ldpts:
    mov si, [st_poly]
    mov bx, [st_ly]
    push ds
    pop es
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
    cmp byte [st_half], 0
    jne .q0
    shl ax, 1
.q0:
    cmp word [bx + LT_XM], 2
    je .q1
    shl ax, 1
.q1:
    stosw
    lodsb                       ; y: x 2
    xor ah, ah
    cmp byte [st_half], 0
    jne .q2
    shl ax, 1
.q2:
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

; st_item - BL = an item -> SI = its record (stn_items). Keeps BX. An
; UPGRADED INSTANCE (240 + n: rrship.item) is its ARMOURY entry's bare
; item's record copied (st_irec), stack 1, its value the bare one's and
; half its upgrades'; [st_ibase] that item, [st_iups] the upgrades as read
st_item:
    push ax
    cmp bl, STN_NIARM
    jae .inst
    mov al, bl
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
    mov es, [rr_ctx + RRC_STATE]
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
    mov ah, STN_NUPMAX          ; (the bytes as a reader takes them)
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
    mov bx, 2                   ; (the four parts: the mounts hold WEAPONS)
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
    mov al, [si + STNP_PLANT]       ; (ONLY CARGO WEIGHS, RR_ABI 72: a
                                    ; part's mass is not the hull's)
    add [st_fplant], ax
    mov al, [si + STNP_ARMOUR]
    add [st_farm], ax
    mov al, [si + STNP_SHIELD]
    add [st_fshd], ax
    mov al, [si + STNP_DRIVE]
    or al, al
    jz .pn
    mov [st_fdrv], al
.pn:
    inc bx
    cmp bx, 6
    jb .p
    mov si, [st_cls]            ; THE SHIELD's and the PLANT's upgrades
    mov ax, [si + STNC_ENERGY]  ; (rrship.fitted, plan 11.2): CAPACITY
    mov [st_fen], ax            ; +25 a grade; OUTPUT +1 at grades 2 and
    mov bx, RRSH_UPG + 4        ; 3; STORE energy x (8 + 2g) / 8
.u:
    mov al, [es:SHIP + bx]
    mov ah, 2
    call st_uclean
    mov cl, al
    and cl, 3
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    cmp bx, RRSH_UPG + 6
    jae .pl
    cmp al, 1
    jne .un
    mov al, 25
    mul cl
    add [st_fshd], ax
    jmp short .un
.pl:
    cmp al, 1
    jne .st
    cmp cl, 2
    jb .un
    inc word [st_fplant]
    jmp short .un
.st:
    cmp al, 2
    jne .un
    mov al, cl
    shl al, 1
    add al, 8
    xor ah, ah
    mul word [st_fen]
    mov cx, 3
.s3:
    shr dx, 1
    rcr ax, 1
    loop .s3
    mov [st_fen], ax
.un:
    inc bx
    cmp bx, RRSH_UPG + 8
    jb .u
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
ST_TSTR equ 64                  ; the canvas's row: 32 CGA cells, 56 Hercules
st_run1:
    mov [st_t1], bx
    mov [st_t2], dx
    mov es, [rr_ctx + RRC_TABLES]
    mov bp, bx                  ; BP = the cell, DI its canvas column
    mov di, st_cv
    mov byte [st_tla], 0FFh     ; (no attribute made yet)
    cmp byte [st_cpb], 1
    je st_tc1
    jmp st_tc2

; the cell loop, by format: %1 = 1 (a byte a cell: 1bpp, mode 0Dh) or 2 (CGA)
%macro ST_TLOOP 1
.c:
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
 %if %1 == 2
    xor bh, bh
 %endif
    cmp byte [st_tgr], 0
    jne .gy
 %assign st_r 0
 %rep 8
  %if %1 == 1
    mov al, [es:si + st_r]
    and al, dl
    xor al, dh
    mov [di + st_r * ST_TSTR], al
  %else
    mov bl, [es:si + st_r]
    mov al, [st_e16l + bx]
    mov ah, [st_e16h + bx]
    and ax, dx
    xor ax, cx
    mov [di + st_r * ST_TSTR], ax
  %endif
  %assign st_r st_r + 1
 %endrep
.n:
    add di, %1
    inc bp
    cmp bp, [st_t2]
    jb .c
    jmp st_tblt
.sp:                            ; a space: its paper
 %assign st_r 0
 %rep 8
  %if %1 == 1
    mov [di + st_r * ST_TSTR], dh
  %else
    mov [di + st_r * ST_TSTR], cx
  %endif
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
  %if %1 == 1
    and al, dl
    xor al, dh
    mov [di], al
  %else
    push ax
    mov bl, al
    mov al, [st_e16l + bx]
    mov ah, [st_e16h + bx]
    and ax, dx
    xor ax, cx
    mov [di], ax
    pop ax
  %endif
    add di, ST_TSTR
    not ah
    cmp di, st_cv + 8 * ST_TSTR
    jb .gr
    pop di
    jmp .n
%endmacro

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

st_tc1:
    ST_TLOOP 1
st_tc2:
    ST_TLOOP 2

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
    RR_SNDPOLL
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
    je .v
    jmp st_trows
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
    add di, 2000h
    dec bx
    jns .nb
    add di, [st_pwrap]
    mov bx, [st_bmask]
.nb:
    dec dx
    jnz .r
    ret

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
AT_GSEL equ R_BG | (R_VAL << 4)     ; a GREYED line selected: solid black on
                                    ; the values' white, no checker (19.14)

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
    cmp bl, ST_PNL * 2
    jae .put
    call [st_fl + bx]
    jmp short .put
.stn:
    cmp bl, ST_PNL * 2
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
    mov bx, [st_ly]
    add ax, [bx + LT_Y0]
    mov bx, ax
    xor ax, ax
    mov byte [st_sh1], 1        ; (19.14.5: a pixel in from the view's
    call st_tput                ; left frame)
    mov byte [st_sh1], 0
    ret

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
    je .f
    cmp al, AT_GSEL
    je .f
    cmp al, AT_TTL              ; (the name plate)
    jne .x
.f:
    mov al, [st_latt]
    push ds
    pop es
    mov di, st_ta
    cld
    rep stosb
.x:
    ret

; the flight's lines (rrship.inv_panel): the class, its role, ARM, PWR,
; GUN, ALT, SPD, TRN, HULL, FIX (the full repair's price), DRV (the drive's
; escape), RUN, JUMPS, KILLS - CGO and the credits are the cockpit strip's
st_fl:  dw st_f0, st_f1, st_f2, st_f3, st_g8, st_g9, st_g10, st_f6
        dw st_f7, st_f4, st_f5, st_f15, st_f14, st_f14, st_f14
st_f15:                         ; FLR n (the flares)
    mov word [st_lab], st_s_flr
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SHIP + RRS3_FLARES]
    xor ah, ah
    call st_d16
    mov [st_val], si
    ret
st_s_flr:   db 'FLR', 0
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
st_s_dj:    db '  J ', 0
st_s_dk:    db '  K ', 0
st_s_dfit:  db 'FITTED AT A STATION', 0
st_s_norep: db 'NO REPAIRS HERE', 0
st_f0:                          ; THE NAME PLATE: the class, inverted
    mov word [st_val], st_nmb
    mov byte [st_lalg], 1
    mov byte [st_latt], AT_TTL
    ret
st_f1:
    mov ax, [st_cls]
    add ax, STNC_ROLE
    mov [st_lab], ax
    ret
st_f2:
    mov word [st_lab], st_s_arm
    call st_fit                 ; THE FITTED SHIP's armour, x 100 / 256 - the
    mov ax, [st_farm]           ; SHIP tab's (rrship.fit_view), never FLT's
    mov cx, 100                 ; live block, which lags a fit until FLT's tick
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
st_f4:                          ; GUN, ALT: the weapons' own words (st_mword)
    mov word [st_lab], st_s_gun
    xor al, al
    jmp st_mword
st_f5:
    mov word [st_lab], st_s_alt
    mov al, 1
    jmp st_mword
st_altw:                        ; the ALT's kind, a missile's with its
    mov al, 1                   ; rounds: MSLn, Mnn (rrship.alt_word)
    call st_mkind
    cmp al, 3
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
    mov bx, st_s0               ; (RR_ABI 53: an EMPTY mount, the ATLAS's
    or al, al                   ; stock alt - nothing)
    jz .k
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
st_f10:                         ; the bank (the station's CR line)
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
; the bank after the choice, HULL, the two tanks
st_sl:  dw st_m, st_m, st_m, st_m, st_m, st_m, st_m, st_m
        dw st_s8, st_f10, st_s11, st_s13, st_s14, st_s15
ST_PNEW equ 10                  ; (the NEW line)
ST_PNL  equ 14                  ; (19.14.5) the panel's lines: CR and NEW share
                                ; a label line, CR>NEW, the bank and NEW under it
st_m:                           ; AL = the entry: greyed when it is not live
    mov bl, al                  ; (st_ent: a fact)
    xor bh, bh
    shl bx, 1
    mov dx, [st_mnames + bx]
    mov [st_lab], dx
    push ax
    call st_ent
    pop ax
    mov ah, AT_LAB
    xor dl, dl
    cmp byte [st_eok], 0
    jne .l
    mov ah, R_GREY | (R_BG << 4)
    mov dl, A_GREY
.l:
    cmp al, [st_sel]
    jne .s
    mov ah, AT_SEL              ; (the selection: the whole line, st_compose)
    or dl, dl                   ; GREYED and selected: solid on white,
    jz .s                       ; paper - a checker on an inverse bar
    mov ah, AT_GSEL             ; cannot be read on 1bpp or CGA (19.14)
    xor dl, dl
.s:
    or ah, dl
    mov [st_latt], ah
st_nop:
    ret
st_s8:
    mov word [st_lab], st_s_crnw
    ret
st_s11:                         ; NEW: the bank after the choice, or blank
    call st_new
    jc st_nop
    jmp st_vnum
st_s13:
    mov word [st_lab], st_s_hull
    mov bx, SHIP + RRSH_HULL
    jmp st_vst
st_s14:                         ; JMP n, SUB n: the tanks (RRSH_JFUEL, SFUEL)
    mov word [st_lab], st_s_jmp
    mov bx, SHIP + RRSH_JFUEL
    jmp short st_vbyte
st_s15:
    mov word [st_lab], st_s_sub
    mov bx, SHIP + RRSH_SFUEL
st_vbyte:                       ; BX = a byte of STATE: the value
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:bx]
    xor ah, ah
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

; st_new -> CF=0 DX:AX = the bank after the choice under the cursor (a
; service's, a SELL of the cursor's stack); CF=1 none (rrship.stn_entry)
st_new:
    mov al, [st_sel]
    cmp byte [st_foc], FOC_FUEL ; REFUEL's: the choice's
    jne .f
    call st_fuentry
    jmp short .n
.f:
    cmp byte [st_foc], FOC_MKT  ; BUY's: its row's
    jne .o
    call st_mentry
    jmp short .n
.o:
    cmp al, M_OUTFIT            ; OUTFIT's form: its row's
    jne .s
    cmp byte [st_foc], FOC_FORM
    jne .s
    call st_fsel
    call st_fentry
    jmp short .n
.s:
    cmp al, M_SELL
    jne .e
    cmp byte [st_foc], 0
    je .e
    jmp st_sval
.e:
    call st_ent
.n:
    cmp byte [st_enw], 0
    je .no
    mov ax, [st_enew]
    mov dx, [st_enew + 2]
    clc
    ret
.no:
    stc
    ret

; =============================================================================
; THE STATION (REGULUS-SPEC 19.18): its RECORD made from the system record,
; its menu's entries, and the services REARM and REFUEL (rrship.station_rec,
; sys_station, stn_entry, rearm_list, refuel_list - NORMATIVE)
; =============================================================================
M_BUY       equ 0               ; the menu (rrship.STN_MENU)
M_SELL      equ 1
M_REPAIR    equ 2
M_REARM     equ 3
M_REFUEL    equ 4
M_OUTFIT    equ 5
M_MISSIONS  equ 6
M_LEAVE     equ 7
ST_MLAST    equ M_LEAVE
ST_PLSZ     equ 8               ; a purchase: dw need, dw unit, dw its field
ST_PLN      equ 5               ;   (STATE), db its width; five at most

; st_srec - THE STATION RECORD (rrship.sys_station, station_rec): from
; STATE's system record (RRST_SYS) and the link's RRSL_STN (the station's
; POI + 1; 0 the record's first station) - the services NOT offered (the
; record's, the link's RRSL_SVC ORed in: st_svc), the price level and the
; services' units, the market's stock, the name. In flight: the level 100,
; so the units are the base prices (the panel's FIX)
st_srec:
    mov word [st_lvl], 100
    mov byte [st_yard], 0       ; (no station, no yard: 19.18.12)
    cmp byte [st_scr], 0
    jne .stn
    jmp .units
.stn:
    mov es, [rr_ctx + RRC_STATE]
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
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [es:RRSL + RRSL_STN]
    mov ah, [es:RRSL + RRSL_SVC]
    pop es
    mov [st_lsvc], ah
    mov dh, dl                  ; DH = the station: the link's, or the first
    or al, al
    jz .p
    dec ax
    mov dh, al
    cmp al, cl
    jae .none
    mov bl, al
    xor bh, bh
    call st_poi
    cmp byte [es:bx + 5], STN_NKSTATION
    jne .none
.p:
    cmp dh, 0FFh
    je .none
    mov [st_spoi], dh           ; A STATION: its model, faction, home, name
    mov bl, dh
    xor bh, bh
    call st_poi
    mov al, [es:bx + 8]
    mov [st_smod], al
    mov al, [es:bx + 10]
    mov [st_sfac], al
    xor al, al                  ; HOME: the run's home node, its first station
    cmp dh, dl
    jne .h
    mov ah, [es:RRST_RUN + RRRN_NODE]
    cmp ah, [es:RRST_RUN + RRRN_GAL + 1]
    jne .h
    inc ax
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
    rep movsb
    mov es, [rr_ctx + RRC_STATE]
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
    xor bl, bl                  ; THE SERVICES, a draw each: offered under
    call st_lcg                 ; its odds, else its bit
    cmp al, STN_NODREP
    jb .s1
    or bl, RRSS_REPAIR
.s1:
    call st_lcg
    cmp al, STN_NODARM
    jb .s2
    or bl, RRSS_REARM
.s2:
    call st_lcg
    cmp al, STN_NODOUT
    jb .s3
    or bl, RRSS_OUTFIT
.s3:
    call st_lcg
    cmp al, STN_NODMKT
    jb .s4
    or bl, RRSS_MARKET
.s4:
    call st_lcg                 ; JUMP FUEL: under the SYSTEM's odds (the
    mov bh, 1                   ; record's byte 15, GENVER 6, 21.10), else
    mov si, [st_tier]           ; the tier's
    and si, 0FFh
    mov ah, [es:RRST_SYS + 15]
    or ah, ah
    jnz .j0
    mov ah, [stn_jstock + si]
.j0:
    cmp al, ah
    jb .j2
    xor bh, bh
.j2:
    cmp byte [st_shome], 0      ; the home's first station: everything
    je .j3
    xor bl, bl
    mov bh, 1
.j3:
    or bh, bh
    jnz .j4
    or bl, RRSS_JFUEL
.j4:
    mov [st_rsvc], bl
    xor al, al                  ; THE STOCK (19.18.10, rrship.station_jamt):
    test bl, RRSS_JFUEL         ; the home's first station STN_JHOME lanes;
    jnz .ja                     ; else the fifth state's bits 6-7 on the
    mov al, STN_JHOME           ; tier's, a refinery STN_JREF more
    cmp byte [st_shome], 0
    jne .ja
    mov al, [st_sd]
    mov cl, 6
    shr al, cl
    add al, [stn_jamt + si]
    cmp byte [st_smod], STN_NMREFINERY
    jne .jm
    add al, STN_JREF
.jm:
    cmp al, STN_JMAX
    jbe .ja
    mov al, STN_JMAX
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
    mov byte [st_stkn], 0       ; THE MARKET'S STOCK: the goods, a draw each
    xor si, si
.g:
    push si
    call st_lcg
    pop si
    cmp al, STN_NGOODS
    jae .g1
    mov al, [stn_goods + si]
    call st_stkadd
.g1:
    inc si
    cmp si, 5
    jb .g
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
    mov al, [st_rsvc]
    or [st_lsvc], al
    mov al, [st_tier]
    xor ah, ah
    mov si, ax
    mov al, [stn_level + si]
    mov [st_lvl], ax
.units:                         ; the services' units at the level (price)
    mov al, [st_lsvc]
    mov [st_svc], al
    mov ax, STN_NRHULL
    call st_price
    mov [st_uhull], ax
    mov ax, STN_NRCELL
    call st_price
    mov [st_ucell], ax
    mov ax, STN_NFLARE
    call st_price
    mov [st_uflare], ax
    mov ax, STN_NJF
    call st_price
    mov [st_ujf], ax
    mov ax, STN_NSF
    call st_price
    mov [st_usf], ax
    ret

; st_poi - BX = a POI of the system record -> BX its offset in STATE
st_poi:
    shl bx, 1
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, RRST_SYS + 16
    ret

; st_lcg - the LCG (rrnav.lcg) on [st_sd] -> AL = the draw, its high byte.
; Clobbers AX DX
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
    test byte [si + RRUR_FLAGS], RRUF_LOOT | RRUF_LATER
    jnz .n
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

; st_ent - AL = a menu entry at THIS station (rrship.stn_entry): [st_eok]
; 1 live (0 GREYED: a fact), [st_ewhy] the detail line's text, [st_enf] 1
; with [st_enum] and CR after it, [st_enw] 1 with [st_enew] the bank after
; it (NEW). REARM's and REFUEL's purchases are left in st_pl
st_ent:
    xor ah, ah
    mov [st_eok], ah
    mov [st_enf], ah
    mov [st_enw], ah
    cmp al, M_SELL
    ja .rep
    mov si, st_s_nomkt
    test byte [st_svc], RRSS_MARKET
    jnz .why
    mov si, st_s_nosale         ; BUY: the market's page, if it sells
    cmp al, M_BUY               ; anything
    jne .sl
    cmp byte [st_stkn], 0
    je .why
    mov si, st_s_dmkt
    jmp .live
.sl:
    mov si, st_s_dchoose
    jmp .live
.rep:
    cmp al, M_REPAIR
    jne .arm
    mov si, st_s_norep
    test byte [st_svc], RRSS_REPAIR
    jnz .why
    call st_rcost
    mov si, st_s_dnone
    or ax, ax
    jz .why
    mov [st_enum], ax
    mov word [st_enum + 2], 0
    mov cx, [st_ucell]          ; one unit: a hull point's, or a section's
    mov si, [st_cls]            ; with the hull whole
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [si + STNC_HULL]
    cmp [es:SHIP + RRSH_HULL], ax
    jae .r1
    mov cx, [st_uhull]
.r1:
    mov si, st_s_nocr
    call st_canpay
    jc .why
    call st_rdo
    mov si, st_s_drep
    jmp .newn
.arm:
    cmp al, M_REARM
    jne .fuel
    mov si, st_s_noarm
    test byte [st_svc], RRSS_REARM
    jnz .why
    call st_rlist
    mov si, st_s_rfull
    mov di, st_s_darm
    jmp short .list
.fuel:
    cmp al, M_REFUEL            ; (19.18.10: Enter opens its page)
    jne .out
    mov si, st_s_nofuel
    test byte [st_svc], RRSS_REFUEL
    jnz .why
    call st_flim
    mov cx, 0FFFFh              ; the cheapest unit still wanted
    or al, al
    jz .f0
    mov cx, [st_ujf]
.f0:
    or ah, ah
    jz .f1
    cmp cx, [st_usf]
    jbe .f1
    mov cx, [st_usf]
.f1:
    or ax, ax
    jnz .f3
    mov si, st_s_tfull          ; nothing to choose: TANKS FULL, or the jump
    mov es, [rr_ctx + RRC_STATE] ; tank short where none is stocked or it
    mov bx, [st_cls]            ; is sold out
    mov al, [es:SHIP + RRSH_JFUEL]
    cmp al, [bx + STNC_JTANK]
    jae .why
    mov si, st_s_nojf
    test byte [st_svc], RRSS_JFUEL
    jnz .why
    mov si, st_s_sold
    jmp .why
.f3:
    mov si, st_s_nocr
    call st_canpay
    jc .why
    mov si, st_s_dfch
    jmp .live
.list:
    cmp byte [st_pln], 0        ; nothing to buy: SI's fact
    je .why
    push di
    call st_lcost
    pop si
    push si
    mov si, st_s_nocr
    call st_canpay
    pop si
    jc .nocr
    push si
    xor al, al
    call st_buy
    pop si
.newn:
    mov [st_enew], ax
    mov [st_enew + 2], dx
    mov byte [st_enw], 1
    mov byte [st_enf], 1
    jmp short .live
.nocr:
    mov si, st_s_nocr
    jmp short .why
.out:
    mov si, st_s_noout
    cmp al, M_OUTFIT
    jne .msn
    test byte [st_svc], RRSS_OUTFIT
    jnz .why
    mov si, st_s_dout
    jmp short .live
.msn:
    mov si, st_s_nomsn
    cmp al, M_MISSIONS
    je .why
    mov si, st_s_dleave
.live:
    mov byte [st_eok], 1
.why:
    mov [st_ewhy], si
    ret

; st_canpay - CX = a unit -> CF=1 the bank is short of it
st_canpay:
    push es
    mov es, [rr_ctx + RRC_STATE]
    cmp word [es:RRST_RUN + RRRN_CREDITS + 2], 0
    jne .ok
    cmp [es:RRST_RUN + RRRN_CREDITS], cx
    pop es
    ret
.ok:
    pop es
    clc
    ret

; st_plput - a purchase onto st_pl: BX its need (> 0, or nothing), CX its
; unit, DI its field in STATE, AL its width (1, 2)
st_plput:
    or bx, bx
    jz .x
    push si
    mov si, [st_pln]
    and si, 0FFh
    shl si, 1
    shl si, 1
    shl si, 1
    mov [st_pl + si], bx
    mov [st_pl + si + 2], cx
    mov [st_pl + si + 4], di
    mov [st_pl + si + 6], al
    inc byte [st_pln]
    pop si
.x:
    ret

; st_rlist - REARM's purchases (rrship.rearm_list): each mount's rack and
; reserve - its fit's full (a stock fit's own rack), a reserve's racks and
; MAGAZINE grades - at its round's price, then the flares
st_rlist:
    mov byte [st_pln], 0
    xor al, al
    call .mount
    mov al, 1
    call .mount
    mov es, [rr_ctx + RRC_STATE]
    mov si, [st_cls]
    mov bl, [si + STNC_FLARES]
    sub bl, [es:SHIP + RRSH_FLARES]
    jbe .x
    xor bh, bh
    mov cx, [st_uflare]
    mov di, SHIP + RRSH_FLARES
    mov al, 1
    call st_plput
.x:
    ret
.mount:
    mov [st_t2], al
    call st_mfit
    jc .x
    or ah, ah                   ; (on energy: nothing to buy)
    jz .x
    mov [st_t1], ah             ; the rack's full
    mov bl, RRW_ROWSZ
    mul bl
    mov si, ax
    add si, rrw_row
    mov al, [si + RRWR_RND]
    xor ah, ah
    call st_price
    mov cx, ax                  ; CX = a round's price
    mov al, [si + RRWR_RACKS]
    mov [st_t0], al
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [st_t2]
    and bx, 1
    mov di, bx
    add di, SHIP + RRSH_AMMO
    mov al, [st_t1]
    sub al, [es:di]
    jbe .r
    mov bl, al
    xor bh, bh
    mov al, 1
    call st_plput
.r:
    cmp byte [st_t0], 0         ; THE RESERVE: rack x (racks + MAGAZINE)
    je .x
    mov al, [st_t0]
    mov bx, st_mups
    call .mag
    inc bx
    call .mag
    mul byte [st_t1]
    mov bx, [st_t2]
    and bx, 1
    shl bx, 1
    lea di, [bx + SHIP + RRSH_RSV]
    sub ax, [es:di]
    jbe .x
    mov bx, ax
    mov al, 2
    jmp st_plput
.mag:                           ; AL += [BX]'s grade if it is a MAGAZINE
    mov ah, [bx]
    push cx
    mov cl, 4
    shr ah, cl
    pop cx
    cmp ah, RRUP_MAGAZINE
    jne .m
    mov ah, [bx]
    and ah, 3
    add al, ah
.m:
    ret

; st_mfit - AL = a mount (0 GUN, 1 ALT) -> CF=1 none fitted; else AL = the
; weapon, AH = its rack's full, st_mups its two upgrades (rrship.mount_fit:
; 0 the class's STOCK fit, its own upgrades and rack - a stock rack of 0 is
; the weapon's)
st_mfit:
    mov es, [rr_ctx + RRC_STATE]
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

; st_lcost - st_pl's whole price -> [st_enum] (dd), CX = its cheapest unit
st_lcost:
    xor ax, ax
    mov [st_enum], ax
    mov [st_enum + 2], ax
    mov cx, 0FFFFh
    xor si, si
.l:
    mov ax, si
    shr ax, 1
    shr ax, 1
    shr ax, 1
    cmp al, [st_pln]
    jae .x
    mov ax, [st_pl + si + 2]
    cmp ax, cx
    jae .c
    mov cx, ax
.c:
    mul word [st_pl + si]
    add [st_enum], ax
    adc [st_enum + 2], dx
    add si, ST_PLSZ
    jmp short .l
.x:
    ret

; st_buy - st_pl bought in order, each as many as the bank buys (rrship
; _buy) -> DX:AX the bank after; AL = 1 on entry: the fields written
st_buy:
    mov [st_t0], al
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov [st_rcr], ax
    mov ax, [es:RRST_RUN + RRRN_CREDITS + 2]
    mov [st_rcr + 2], ax
    xor si, si
.l:
    mov ax, si
    shr ax, 1
    shr ax, 1
    shr ax, 1
    cmp al, [st_pln]
    jae .x
    mov bx, [st_pl + si]
    mov cx, [st_pl + si + 2]
    call st_afford
    cmp byte [st_t0], 0
    je .n
    mov di, [st_pl + si + 4]
    cmp byte [st_pl + si + 6], 1
    jne .w
    add [es:di], bl
    jmp short .n
.w:
    add [es:di], bx
.n:
    add si, ST_PLSZ
    jmp short .l
.x:
    mov ax, [st_rcr]
    mov dx, [st_rcr + 2]
    ret

; st_afford - BX = a need, CX = its unit, [st_rcr] the bank: BX = as many
; as it buys (rrship.afford), the bank less them. Clobbers AX DX
st_afford:
    mov ax, [st_rcr]
    mov dx, [st_rcr + 2]
    cmp dx, cx
    jae .all
    div cx
    cmp ax, bx
    jae .all
    mov bx, ax
.all:
    mov ax, bx
    mul cx
    sub [st_rcr], ax
    sbb [st_rcr + 2], dx
    ret

; st_service - Enter on a live REARM or REFUEL: the purchases made, the
; bank written, the link's RRSL_REFIT (the record is ahead of the flight's
; block), the panel and the detail line redrawn
st_service:
    mov al, [st_sel]
    call st_ent
    mov al, 1
    call st_buy
    mov es, [rr_ctx + RRC_STATE]
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov [es:RRST_RUN + RRRN_CREDITS + 2], dx
st_refit:
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_REFIT], 1
    call st_pstat               ; (and the cockpit's cells: st_hud)
    call st_panel
    call st_detail
    jmp st_copyall

; =============================================================================
; THE SLOTS AND OUTFIT (REGULUS-SPEC 19.18.5; rrship.slot_list, slot_row,
; slot_pane, outfit_rows, outfit_entry, outfit_take, outfit_page - NORMATIVE):
; the PARTS tab's rows in flight (read-only) and the station's OUTFIT form
; =============================================================================
SL_GUN      equ 0               ; a slot's code (rrship.SL_*)
SL_ALT      equ 1
SL_UT1      equ 2
SL_UT2      equ 3
SL_SHIELD   equ 4
SL_PLANT    equ 5
SL_DRIVE    equ 6
SL_ARMOUR   equ 7
O_HEADUP    equ 0               ; a form row's kind (rrship.O_*)
O_HEADFIT   equ 1
O_UP        equ 2
O_FIT       equ 3
O_NONE      equ 4
O_SELL      equ 5               ; (RR_ABI 88, 19.18.11) what is fitted, sold
O_REMOVE    equ 6               ;   ...or taken to the hold
ST_FRMAX    equ 48              ; a form's rows at most: two heads, twelve
                                ; stats, a cell each, NOTHING TO FIT
PG_GRID     equ 0               ; the right part's page (st_pg)
PG_SHIP     equ 1
PG_PARTS    equ 2
PG_OUTFIT   equ 3
FOC_SLOT    equ 3               ; the station's focus (st_foc): OUTFIT's slots,
FOC_FORM    equ 4               ; its form

; st_ishrc - ZF=1 the Hercules form. Clobbers BX
st_ishrc:
    mov bx, [st_ly]
    cmp word [bx + LT_XM], 4
    ret

; st_slots - the slot list (rrship.slot_list): the mounts, the class's
; utility slots, SHIELD, PLANT, and in flight DRIVE and ARMOUR
st_slots:
    mov di, st_slt
    xor al, al
    call .a
    inc ax
    call .a
    call st_cfit
    mov cl, [si + 12]
    and cl, 7Fh
    mov al, SL_UT1
.u:
    or cl, cl
    jz .p
    call .a
    inc ax
    dec cl
    jmp short .u
.p:
    mov al, SL_SHIELD
    call .a
    inc ax
    call .a
    cmp byte [st_scr], 0
    jne .x
    inc ax
    call .a
    inc ax
    call .a
.x:
    sub di, st_slt
    mov ax, di
    mov [st_nsl], al
    ret
.a:
    mov [di], al
    inc di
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

; st_ufit - AL = a utility slot (0, 1) -> AL = its utility (the class's
; stock for 0), 0 none (rrship.util_now)
st_ufit:
    mov es, [rr_ctx + RRC_STATE]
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

; st_uclean - AL = an upgrade byte, AH = its slot kind's last stat (12, 2)
; -> AL the byte, or 0 when the file's byte is no upgrade (rrship.up_clean)
st_uclean:
    push cx
    mov cl, al
    and cl, 0Fh
    jz .no
    cmp cl, 3
    ja .no
    mov cl, al
    shr cl, 1
    shr cl, 1
    shr cl, 1
    shr cl, 1
    jz .no
    cmp cl, ah
    jbe .x
.no:
    xor al, al
.x:
    pop cx
    ret

; st_slups - AL = a slot -> CF=1 it takes no upgrades (a utility, the drive,
; the armour, an empty mount); else DL, DH its two upgrade bytes as read
; (rrship.slot_ups), [st_mwid] a mount's weapon
st_slups:
    cmp al, SL_ALT
    ja .p
    call st_mfit
    jc .x
    mov [st_mwid], al
    mov dx, [st_mups]
    mov ah, STN_NUPMAX
    jmp short .c
.p:
    mov es, [rr_ctx + RRC_STATE]
    mov dx, [es:SHIP + RRSH_UPG + 4]
    cmp al, SL_SHIELD
    je .c2
    mov dx, [es:SHIP + RRSH_UPG + 6]
    cmp al, SL_PLANT
    je .c2
    stc
.x:
    ret
.c2:
    mov ah, 2
.c:
    mov al, dl
    call st_uclean
    mov dl, al
    mov al, dh
    call st_uclean
    mov dh, al
    clc
    ret

; st_uwords - AL = a slot, AH = a stat -> SI = its name (10, NUL-padded),
; DI = its short word (2), CL = its grade's cap (rrship.up_words)
st_uwords:
    mov bl, ah
    xor bh, bh
    mov cl, 3
    cmp al, SL_ALT
    ja .p
    cmp ah, STN_NFOCUS
    jne .i
    mov cl, STN_NFOCUSCAP
    jmp short .i
.p:
    add bl, 12                  ; (the SHIELD's two after a weapon's twelve,
    cmp al, SL_SHIELD           ; the PLANT's after them)
    je .i
    add bl, 2
.i:
    mov si, bx
    shl si, 1
    mov di, si
    add di, stn_upl
    shl si, 1
    shl si, 1
    add si, bx
    add si, bx
    add si, stn_upn
    ret

; st_dpad - st_db padded with spaces to CX characters
st_dpad:
    mov dx, cx
    mov si, st_db
    call st_slen
.l:
    cmp cx, dx
    jae .x
    call st_dsp
    inc cx
    jmp short .l
.x:
    ret

; st_slname - AL = a slot: what is in it onto st_db (rrship.slot_name)
st_slname:
    cmp al, SL_ALT
    ja .u
    call st_mfit
    jc .none
    mov bl, RRW_ROWSZ
    mul bl
    mov si, ax
    add si, rrw_row + RRWR_NAME
    jmp short .n10
.u:
    cmp al, SL_UT2
    ja .p
    sub al, SL_UT1
    call st_ufit
    or al, al
    jz .none
    mov bl, RRU_ROWSZ
    mul bl
    mov si, ax
    add si, rru_row + RRUR_NAME
.n10:
    mov cx, 10
    jmp st_dcatn
.none:
    mov si, st_s_none
    jmp st_dcat
.p:
    mov bl, al
    xor bh, bh
    mov bl, [st_slpart + bx - SL_SHIELD]
    mov al, bl
    jmp st_pnm

; st_slrow - AL = a slot: its row onto st_db (rrship.slot_row): the label,
; the name in ten, the upgrades - lo a word and the grade, Hercules a word
; and pips
st_slrow:
    mov [st_t6], al
    xor ah, ah
    mov cl, 7
    mul cl
    add ax, st_s_slots
    mov si, ax
    mov cx, 7
    call st_dcatn
    mov al, [st_t6]
    call st_slname
    mov cx, 17
    call st_dpad
    mov al, [st_t6]
    call st_slups
    jc .x
    mov [st_t5], dx
    mov al, dl
    call .tag
    mov al, [st_t5 + 1]
.tag:
    or al, al
    jz .x
    mov [st_t1], al             ; (the byte)
    mov ah, al
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    mov al, [st_t6]
    call st_uwords
    mov [st_t2], cl             ; (its cap)
    call st_ishrc
    jne .lo
    call st_dsp
.lo:
    mov al, [di]
    call st_dch
    mov al, [di + 1]
    call st_dch
    mov ah, [st_t1]
    and ah, 3
    cmp ah, [st_t2]
    jbe .g
    mov ah, [st_t2]
.g:
    call st_ishrc
    je .pips
    mov al, ah
    add al, '0'
    jmp st_dch
.pips:                          ; '#' a grade, '.' to the cap
    xor cx, cx
.pp:
    mov al, '#'
    cmp cl, ah
    jb .pc
    mov al, '.'
.pc:
    call st_dch
    inc cx
    cmp cl, [st_t2]
    jb .pp
.x:
    ret

; st_mkind - AL = a mount -> AL = its weapon's ENGINE kind (WK_*; 0 none)
st_mkind:
    call st_mfit
    mov ah, 0
    jc .n
    mov bl, RRW_ROWSZ
    mul bl
    mov si, ax
    mov al, [si + rrw_row + RRWR_KIND]
    and al, 3
    ret
.n:
    xor al, al
    ret

; st_mword - AL = a mount: the panel's word for it onto st_vb (rrship
; mount_word): lo its LABEL and its rack's rounds (if both fit five), the
; Hercules its NAME and the rounds (if both fit ten); NONE for an empty mount
st_mword:
    mov [st_t2], al
    mov byte [st_db], 0
    call st_mfit
    jc .none
    mov [st_t1], ah             ; (the rack's full: 0 none)
    mov bl, RRW_ROWSZ
    mul bl
    mov si, ax
    add si, rrw_row
    push si
    call st_ishrc
    pop si
    jne .lo
    add si, RRWR_NAME
    mov cx, 10
    call st_dcatn
    cmp byte [st_t1], 0
    je .v
    mov si, st_db
    call st_slen
    push cx                     ; (the name's length)
    call st_dsp
    call .n
    mov si, st_db
    call st_slen
    pop bx
    cmp cx, 10                  ; the name alone past the field's ten cells
    jbe .v                      ; (THRESHER 240 wrote over GUN's label)
    mov byte [st_db + bx], 0
    jmp short .v
.lo:
    add si, RRWR_LABEL
    mov cx, 3
    call st_dcatn
    cmp byte [st_t1], 0
    je .v
    call .n
    mov si, st_db
    call st_slen
    cmp cx, 5
    jbe .v
    mov byte [st_db + 3], 0
    jmp short .v
.none:
    mov si, st_s_none
    call st_dcat
.v:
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
.n:
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [st_t2]
    xor bh, bh
    mov al, [es:SHIP + RRSH_AMMO + bx]
    jmp st_dnum

; st_ustats - AL = a slot: the stats it can buy a grade of, in the form's
; order (rrship._ups_of) -> st_ust, [st_usn] of them; DL, DH its bytes
st_ustats:
    mov byte [st_usn], 0
    mov [st_t6], al
    call st_slups
    jc .x
    mov [st_t5], dx
    mov al, dl
    call .own
    mov al, [st_t5 + 1]
    call .own
    mov dx, [st_t5]
    cmp byte [st_t6], SL_ALT
    ja .p
    cmp byte [st_usn], 2        ; a mount with a stat free: every stat its
    jae .x                      ; weapon takes (stn_upfit) not owned
    mov bl, [st_mwid]
    xor bh, bh
    shl bx, 1
    mov bx, [stn_upfit + bx]
    mov al, 1
.m:
    shr bx, 1                   ; (bit 0 first: never set)
    test bx, 1
    jz .mn
    call .add
.mn:
    inc ax
    cmp al, STN_NUPMAX
    jbe .m
    jmp short .x
.p:
    mov al, 1                   ; a part: its two
    call .add
    mov al, 2
    call .add
.x:
    mov dx, [st_t5]
    ret
.own:
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    or al, al
    jz .ax
.add:                           ; AL onto the list, unless it is there
    push bx
    mov bl, [st_usn]
    xor bh, bh
.ad:
    or bx, bx
    jz .ad1
    cmp [st_ust + bx - 1], al
    je .ad2
    dec bx
    jmp short .ad
.ad1:
    mov bl, [st_usn]
    mov [st_ust + bx], al
    inc byte [st_usn]
.ad2:
    pop bx
.ax:
    ret

; st_frows - THE FORM of the cursor's slot (rrship.outfit_rows): st_fr, a
; (kind, data) a row, [st_frn] of them, [st_fsn] the selectable
st_frows:
    xor ax, ax
    mov [st_frn], al
    mov [st_fsn], al
    call st_fslot
    mov [st_fcode], al
    call st_thing               ; SELL and REMOVE, what is fitted (19.18.11)
    jc .t0
    mov ax, O_SELL
    call .add
    mov ax, O_REMOVE
    call .add
.t0:
    mov al, [st_fcode]
    call st_ustats
    cmp byte [st_usn], 0
    je .f
    mov ax, O_HEADUP
    call .add
    xor si, si
.u:
    mov ah, [st_ust + si]
    mov al, O_UP
    call .add
    inc si
    mov ax, si
    cmp al, [st_usn]
    jb .u
.f:
    cmp byte [st_fcode], SL_UT2 ; a mount or a utility slot: what fits its
    ja .x                       ; kind, from the hold
    mov ax, O_HEADFIT
    call .add
    mov dl, [st_frn]
    xor cx, cx
.c:
    mov al, cl
    call st_cellat
    jc .cn
    or al, al
    jz .cn
    mov bl, al
    call st_item
    mov al, [si + 15]
    mov ah, STN_NITFW
    cmp byte [st_fcode], SL_ALT
    jbe .k
    mov ah, STN_NITFU
.k:
    test al, ah
    jz .cn
    mov al, O_FIT
    mov ah, cl
    call .add
.cn:
    inc cx
    cmp cx, 32
    jb .c
    cmp dl, [st_frn]
    jne .x
    mov ax, O_NONE
.add:
    push bx
    mov bl, [st_frn]
    cmp bl, ST_FRMAX
    jae .a1
    xor bh, bh
    shl bx, 1
    mov [st_fr + bx], ax
    inc byte [st_frn]
    call st_opick
    jne .a1
.a0:
    inc byte [st_fsn]
.a1:
    pop bx
.x:
    ret

; st_opick - AL = a form row's kind: ZF=1 a row the cursor takes (O_UP,
; O_FIT, O_SELL, O_REMOVE)
st_opick:
    cmp al, O_UP
    je .x
    cmp al, O_FIT
    je .x
    cmp al, O_SELL
    je .x
    cmp al, O_REMOVE
.x:
    ret

; st_thing - AL = a slot: CF=1 nothing fitted (or not a mount or utility
; slot); else its THING as an item would be in the hold (rrship.slot_thing):
; [st_thit] the bare item, [st_thup] the upgrades, [st_thrnd] the rounds (a
; mount's rack and its reserve). Clobbers AX BX CX DX SI ES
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
    ja .no
    sub al, SL_UT1
    call st_ufit
    or al, al
    jz .no
    add al, STN_NIU0
    mov [st_thit], al
    mov word [st_thup], 0
    clc
    ret
.no:
    stc
.x:
    ret

; st_thval -> AX = the thing's bare value, DX its upgrades' worth (whole).
; Clobbers BX CX SI
st_thval:
    mov bl, [st_thit]
    call st_item
    mov dx, [st_thup]
    call st_upval
    xchg ax, dx
    mov ax, [si + 18]
    ret

; st_thprice -> AX = what this station pays for the thing (rrship
; thing_price): its price here at the instance's value, the sell rate.
; Its rounds go unpaid (the first rack is free)
st_thprice:
    call st_thval
    shr dx, 1
    add ax, dx
    mov bl, [st_thit]
    call st_iprice
    mov dx, STN_NSELL
    mul dx
    mov cx, 100
    div cx
    ret

; st_thfee -> AX = REMOVE's fee: a fit's (rrship.thing_fee)
st_thfee:
    call st_thval
    add ax, dx
st_fee10:                       ; AX = a value -> its fit's fee: 10%, 25 at least
    mov cx, STN_NSWPCT
    mul cx
    mov cx, 100
    div cx
    cmp ax, STN_NSWMIN
    jae .x
    mov ax, STN_NSWMIN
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
    mov ah, RRARM_SIZE
    mul ah
    mov si, ax
    mov bl, [st_thit]
    call st_item                ; (the weapon: its part byte)
    mov al, [si + 17]
    mov si, ax
    and si, 0FFh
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

; st_slclr - AL = a slot: emptied (rrship.slot_clear) - a mount's weapon,
; upgrades, rack and reserve; a utility slot's utility. ES = STATE
st_slclr:
    xor ah, ah
    mov bx, ax
    cmp al, SL_ALT
    ja .u
    mov byte [es:SHIP + RRSH_PARTS + bx], RRW_EMPTY
    mov byte [es:SHIP + RRSH_AMMO + bx], 0
    shl bx, 1
    xor ax, ax
    mov [es:SHIP + RRSH_UPG + bx], ax
    mov [es:SHIP + RRSH_RSV + bx], ax
    ret
.u:
    mov byte [es:SHIP + RRSH_UTIL + bx - SL_UT1], 0FFh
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

; st_hempty -> CF=1 the hold has no usable empty cell
st_hempty:
    xor cx, cx
.l:
    mov al, cl
    call st_inmask
    jnc .n
    mov al, cl
    call st_cellat
    jc .n                       ; (a breached cell)
    or al, al
    jz .y
.n:
    inc cx
    cmp cx, 32
    jb .l
    stc
    ret
.y:
    clc
    ret

; st_fslot -> AL = the slot under OUTFIT's (and PARTS') cursor
st_fslot:
    mov bl, [st_pcur]
    xor bh, bh
    mov al, [st_slt + bx]
    ret

; st_fsel -> AX = the form's row of the cursor's selectable one (the
; fcur-th O_UP or O_FIT), BX its (kind, data)
st_fsel:
    xor si, si
    mov cl, [st_fcur]
.l:
    mov bx, si
    shl bx, 1
    mov bx, [st_fr + bx]
    push ax
    mov al, bl
    call st_opick
    pop ax
    jne .n
.s:
    or cl, cl
    jz .x
    dec cl
.n:
    inc si
    jmp short .l
.x:
    mov ax, si
    ret

; st_fwin - the form's window: [st_fofs] its first row shown (the cursor's
; in its last place at most: rrship.outfit_page), [st_fpos] the cursor's
; row (0FFh none)
st_fwin:
    mov byte [st_fofs], 0
    mov byte [st_sofs], 0
    mov byte [st_fpos], 0FFh
    cmp byte [st_pg], PG_OUTFIT ; (19.14.5) OUTFIT's SLOTS scroll: the
    jne .s0                     ; cursor's in the list's last row at most
    call st_llr
    dec ax
    mov cl, al
    mov al, [st_pcur]
    sub al, cl
    jbe .s0
    mov [st_sofs], al
.s0:
    mov byte [st_mofs], 0       ; (19.18.13) THE MARKET's window: the list
    cmp byte [st_pg], PG_MARKET ; over the panel, its cursor's row in its
    jne .f                      ; last place at most (rrship.market_page)
    call st_llr
    sub al, 2
    mov cl, al
    mov al, [st_mcur]
    sub al, cl
    jbe .x
    mov [st_mofs], al
    jmp short .x
.f:
    cmp byte [st_foc], FOC_FORM
    jne .x
    cmp byte [st_fsn], 0
    je .x
    call st_fsel
    mov [st_fpos], al
    push ax
    call st_llr                 ; R: the rows the form has - the list's, the
    sub al, 2                   ; cursor's slot's row above them (19.18.13)
    mov cl, al
    pop ax
    sub al, cl
    jbe .x
    mov [st_fofs], al
.x:
    jmp st_psubj                ; (the panel's subject: rrstnpan.inc)

; st_fentry - BX = a form row (BL kind, BH data) of the cursor's slot
; (rrship.outfit_entry) -> [st_eok], its line in st_fwb ([st_ewhy]), NEW
; ([st_enw], [st_enew]); a fit's [st_ffee], [st_fwid], [st_fups]
st_fentry:
    xor ax, ax
    mov [st_eok], al
    mov [st_enf], al
    mov [st_enw], al
    mov byte [st_db], 0
    mov word [st_ewhy], st_fwb
    mov [st_frw], bx
    cmp bl, O_UP
    je .up
    cmp bl, O_FIT
    je .fit
    cmp bl, O_SELL
    je .sel
    cmp bl, O_REMOVE
    jne .w0
    jmp .rem
.w0:
    jmp .w
.sel:                           ; SELL (19.18.11): the thing's price here,
    mov si, st_s_nomkt          ; the bank after it (no market: the fact)
    test byte [st_svc], RRSS_MARKET
    jz .s1
    jmp .tw
.s1:
    mov al, [st_fcode]
    call st_thing
    call st_thprice
    mov [st_ffee], ax
    mov si, st_s_sellf
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    call st_dcat
    mov byte [st_eok], 1
    mov byte [st_enw], 1
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    add ax, [st_ffee]
    adc dx, 0
    cmp dx, STN_CRMAX >> 16
    jb .s2
    ja .s3
    cmp ax, STN_CRMAX & 0FFFFh
    jbe .s2
.s3:
    mov ax, STN_CRMAX & 0FFFFh
    mov dx, STN_CRMAX >> 16
.s2:
    mov [st_enew], ax
    mov [st_enew + 2], dx
    jmp .w
.rem:                           ; REMOVE: the fee, a usable empty cell, an
    mov al, [st_fcode]          ; ARMOURY entry when it has upgrades or rounds
    call st_thing
    call st_thfee
    mov [st_ffee], ax
    call .pay
    jnc .r1
    mov si, st_s_need
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    jmp .tw
.r1:
    call st_hempty
    mov si, st_s_hfull
    jnc .r2
    jmp .tw
.r2:
    mov ax, [st_thup]
    or ax, [st_thrnd]
    jz .r3
    call st_afree
    mov si, st_s_armfull
    jnc .r3
    jmp .tw
.r3:
    mov si, st_s_remf
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    jmp .tl
.up:
    mov al, [st_fcode]          ; an UPGRADE: its grade, its price
    call st_slups
    mov ah, [st_frw + 1]
    call st_grade
    mov [st_t2], al
    mov al, [st_fcode]
    mov ah, [st_frw + 1]
    call st_uwords
    mov [st_t1], cl
    mov cx, 10
    call st_dcatn
    mov al, [st_t2]
    cmp al, [st_t1]
    jb .u1
    mov si, st_s_atmax
    jmp .tw
.u1:
    inc ax
    call st_uprice
    mov [st_ffee], ax
    call .pay
    jc .need
    call st_dsp
    mov al, [st_t2]
    inc ax
    call st_dnum
    mov si, st_s_for
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    jmp .tl
.need:
    mov byte [st_db], 0
    mov si, st_s_need
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    jmp .tw
.fit:
    mov al, [st_frw + 1]         ; A FIT: the cell's thing
    call st_cellat
    mov [st_fitem], al
    mov bl, al
    call st_item
    mov al, [si + 17]
    mov [st_fwid], al
    mov ax, [st_iups]           ; (an instance's upgrades and ROUNDS; 0 a
    mov dx, [st_irnd]           ; bare one's)
    cmp byte [st_fitem], STN_NIARM
    jae .f0
    xor ax, ax
    xor dx, dx
.f0:
    mov [st_fups], ax
    mov [st_frnd], dx
    mov ax, [si + 18]           ; ITS VALUE: the bare item's, an instance's
    cmp byte [st_fitem], STN_NIARM ; with its upgrades whole
    jb .f1
    mov bl, [st_ibase]
    call st_item
    mov dx, [st_fups]
    call st_upval
    add ax, [si + 18]
.f1:
    mov cx, STN_NSWPCT          ; the fee: 10% of it, 25 at least
    mul cx
    mov cx, 100
    div cx
    cmp ax, STN_NSWMIN
    jae .f2
    mov ax, STN_NSWMIN
.f2:
    mov [st_ffee], ax
    mov byte [st_t2], 0         ; (an old mount's need of an ARMOURY entry)
    call st_flegal              ; OUTFIT's FIT RULES (rrship.fit_why)
    jnc .f3
    jmp .tw
.f3:
    cmp byte [st_fcode], SL_ALT
    ja .u2
.m3:
    mov al, [st_fcode]          ; the old one: its name, an entry if it
    call st_thing               ; has upgrades or rounds (RR_ABI 88)
    jc .free
    mov ax, [st_thup]
    or ax, [st_thrnd]
    jz .m4
    mov byte [st_t2], 1
.m4:
    mov al, [st_fcode]
    jmp short .old
.u2:
    mov al, [st_fcode]
    sub al, SL_UT1
    call st_ufit
    or al, al
    jz .free
    mov al, [st_fcode]
.old:
    call st_slname              ; (st_db: the old one's name)
    mov si, st_db
    mov di, st_fwb
    mov cx, 11
.o:
    lodsb
    mov [di], al
    inc di
    or al, al
    loopnz .o
    mov byte [di], 0
    jmp short .p
.free:
    mov byte [st_fwb], 0
.p:
    mov byte [st_db], 0
    mov ax, [st_ffee]
    call .pay
    jnc .arm
    mov si, st_s_need
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    jmp short .tw
.arm:
    cmp byte [st_t2], 0         ; an old one with upgrades: a free ARMOURY
    je .ok                      ; entry, or the new one's own
    call st_afree
    jnc .ok
    mov al, [st_fitem]
    sub al, STN_NIARM
    cmp al, STN_NARMN
    jb .ok
    mov si, st_s_armfull
    jmp short .tw
.ok:
    cmp byte [st_fwb], 0
    je .ff
    mov si, st_fwb
    call st_dcat
    mov si, st_s_tohold
    jmp short .tl
.ff:
    mov si, st_s_fitfor
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
.tl:
    call st_dcat                ; LIVE: NEW is the bank less the price
    mov byte [st_eok], 1
    mov byte [st_enw], 1
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    sub ax, [st_ffee]
    sbb dx, 0
    mov [st_enew], ax
    mov [st_enew + 2], dx
    jmp short .w
.tw:
    call st_dcat
.w:
    mov si, st_db               ; (the line, kept apart from st_db)
    mov di, st_fwb
.cw:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .cw
    ret
.pay:                           ; CX or AX: CF=1 the bank is short of it
    mov cx, ax
    jmp st_canpay

; st_flegal - [st_fcode] a weapon mount or a utility slot, [st_fwid] the
; thing's part (a weapon id; a utility id) -> CF=1 OUTFIT's FIT RULES refuse
; it there, SI = the words (rrship.fit_why: MISSILES GO ON THE ALT, TOO BIG
; FOR THIS MOUNT, ONE GAUGE WEAPON ONLY, LARGE HULLS ONLY); CF=0 it fits.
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
    mov bl, [st_fcode]
    xor bh, bh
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
    mov bl, [st_fwid]           ; a UTILITY: the large hulls'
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
    and al, 3
    or al, al
    ret
.z:
    xor al, al
.x:
    ret

; st_uprice - AL = a grade -> AX = its price here: upg x (2g - 1) at the
; level (rrship.up_price)
st_uprice:
    shl al, 1
    dec al
    xor ah, ah
    mov cx, STN_NUPG
    mul cx
    jmp st_price

; st_upval - DL, DH two upgrade bytes -> AX = their worth, UP_VALUE x the
; grade squared each (rrship.up_value). Keeps SI
st_upval:
    xor ax, ax
    mov bl, dl
    call .v
    mov bl, dh
.v:
    and bx, 3
    push ax
    mov al, [st_gsq + bx]
    xor ah, ah
    mov cx, STN_NUPVAL
    push dx
    mul cx
    pop dx
    pop cx
    add ax, cx
    ret
st_gsq:     db 0, 1, 4, 9

; st_afree -> CF=1 no ARMOURY entry is free; else AL = the first free one
st_afree:
    mov es, [rr_ctx + RRC_STATE]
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
    ret
.x:
    clc
    ret

; st_fup1 - [st_fcode] a slot, [st_frw + 1] a stat: A GRADE of it onto the
; slot's weapon or part as OUTFIT buys it (rrship.slot_upgrade; the fee the
; caller's): a STOCK mount becomes its weapon, the bytes as read, the
; stat's byte raised or the first free one. OUTFIT's UPGRADE (st_ftake) and
; a talk's `upgrade` (REGULUS-SPEC 20.13.2). Clobbers AX BX CX DX SI ES
st_fup1:
    mov al, [st_fcode]          ; AN UPGRADE: a STOCK mount becomes its
    call st_slups               ; weapon; the bytes as read; the stat's
    mov ah, [st_frw + 1]         ; byte raised, or the first free one
    call st_grade
    inc ax
    mov cl, [st_frw + 1]
    shl cl, 1
    shl cl, 1
    shl cl, 1
    shl cl, 1
    or cl, al                   ; CL = the new byte
    mov al, [st_fcode]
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
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    cmp al, [st_frw + 1]
    ret

; st_fit1 - [st_fitem] a thing ([st_fwid] its part, [st_fups] its upgrades,
; [st_frnd] its rounds) onto slot [st_fcode] as OUTFIT FITS it
; (rrship.slot_fit): an instance's entry freed; the slot's old thing as it
; goes into a cell (st_thput: an instance with its upgrades or rounds, else
; bare; AX 0 for none); a mount's weapon, upgrades and ROUNDS - the rack
; first, to the fit's, the rest its reserve - or a utility slot's utility
; -> AX the old one's cell word. OUTFIT's FIT (st_ftake) and a talk's
; INSTALL (st_tinst, REGULUS-SPEC 20.13.1). ES = STATE, clobbers BX CX DX SI
st_fit1:
    mov al, [st_fitem]          ; A FIT: the new one's entry freed (its
    sub al, STN_NIARM           ; upgrades and rounds read already)
    jb .f0
    call st_afrm
.f0:
    mov al, [st_fcode]          ; THE OLD ONE into the cell: an instance
    call st_thing               ; with its upgrades or rounds, else bare
    mov ax, 0
    jc .f1
    call st_thput
.f1:
    push ax
    mov bl, [st_fcode]
    xor bh, bh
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
    mov bl, [st_fcode]
    xor bh, bh
    mov [es:SHIP + RRSH_AMMO + bx], al
    shl bx, 1
    mov [es:SHIP + RRSH_RSV + bx], dx
    jmp short .f3
.fu:
    mov [es:SHIP + RRSH_UTIL + bx - SL_UT1], cl
.f3:
    pop ax
    ret

; st_ftake - Enter on a LIVE form row (rrship.outfit_take): an UPGRADE's
; grade bought onto the slot's weapon or part, or a FIT - the old one into
; the cell the new one leaves; then the RUN block's every field written,
; RRSL_REFIT, the load, and what changed redrawn
st_ftake:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [st_enew]           ; THE BANK (st_fentry worked it out)
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov ax, [st_enew + 2]
    mov [es:RRST_RUN + RRRN_CREDITS + 2], ax
    cmp byte [st_frw], O_SELL   ; SELL, REMOVE (19.18.11): the bank is NEW;
    jb .nsr                     ; REMOVE's thing into the hold; the slot
    mov al, [st_fcode]          ; emptied
    call st_thing
    cmp byte [st_frw], O_SELL
    je .sr
    call st_thput
    push ax
    call st_hempty
    pop ax
    shl cx, 1
    mov bx, cx
    mov [es:RRST_RUN + RRRN_HOLD + bx], ax
.sr:
    mov al, [st_fcode]
    call st_slclr
    jmp .done
.nsr:
    cmp byte [st_frw], O_UP
    jne .fit
    call st_fup1                ; AN UPGRADE
    jmp .done
.fit:
    call st_fit1                ; A FIT: AX the old one, into the cell
.put:
    mov bl, [st_frw + 1]
    xor bh, bh
    shl bx, 1
    mov [es:RRST_RUN + RRRN_HOLD + bx], ax
.done:
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_REFIT], 1
    call st_pstat
    call st_frows               ; THE FORM again, the cursor kept where
    mov al, [st_fcur]           ; it can be
    cmp al, [st_fsn]
    jb .c
    mov al, [st_fsn]
    dec al
    mov [st_fcur], al
    jns .c
    mov byte [st_foc], FOC_SLOT
.c:
    call st_title
    call st_panel
    jmp st_orows

; st_slmove - AH = the slots' cursor's new place (PARTS, OUTFIT): its old
; row and its new one, then the rows after the slots (st_orows)
st_slmove:
    mov al, ah
    xchg al, [st_pcur]
    cmp byte [st_pg], PG_OUTFIT
    jne .f
    call st_frows               ; (19.14.5: the slots' window may move -
    jmp st_orows                ; every row, through its cache)
.f:
    xor ah, ah
    mov [st_t3], ax
    call st_prow
    mov al, [st_pcur]
    xor ah, ah
    mov [st_t3], ax
    call st_prow
    call st_frow0
    jmp short st_orows

; st_more - a list's row (19.14.5): AL = its entry, AH = the window's
; first entry, DL = the entries -> '+' in its first cell, if blank, when the
; list goes on past it: the window's first row with entries above, its last
; with entries below (rrship.list_more)
st_more:
    cmp byte [st_tb], ' '
    jne .x
    cmp word [st_t3], 1
    jne .b
    or ah, ah
    jnz .p
.b:
    push ax
    call st_llr
    dec ax
    cmp ax, [st_t3]
    pop ax
    jne .x
    inc ax
    cmp al, dl
    jae .x
.p:
    mov byte [st_tb], '+'
.x:
    ret

; st_smore - OUTFIT's slot row [st_t3]: '+' in its last cell, if blank, when
; the slots go on past it (above the first row, below the last) -> AL = 0
st_smore:
    mov bx, [st_ly]
    mov bx, [bx + LT_DN]
    sub bx, 2
    cmp byte [st_tb + bx], ' '
    jne .x
    mov al, [st_t3]
    or al, al
    jnz .b
    cmp byte [st_sofs], 0
    jne .p
.b:
    push bx
    call st_llr
    pop bx
    dec ax
    cmp ax, [st_t3]
    jne .x
    add al, [st_sofs]
    inc ax
    cmp al, [st_nsl]
    jae .x
.p:
    mov byte [st_tb + bx], '+'
.x:
    xor al, al
    ret

; st_frow0 - st_orows from the first row after the slots
st_frow0:
    mov al, [st_nsl]
    xor ah, ah
    mov [st_orow0], ax
    ret

; st_orows - the OUTFIT (or PARTS) page's rows through their cache (from
; [st_orow0], then 0 again), the detail line, the foot, NEW
st_orows:
    call st_fwin
    mov ax, [st_orow0]
    mov word [st_orow0], 0
    mov [st_t3], ax
.l:
    call st_nbr
    cmp [st_t3], ax
    jae .d
    call st_prow
    inc word [st_t3]
    jmp short .l
.d:
    call st_detail
    call st_foot
    cmp byte [st_scr], 0
    je .x
    mov al, ST_PNEW
    call st_pline1
.x:
    jmp st_copyall

; st_opline - OUTFIT's row [st_t3] into st_tb/st_ta (rrship.outfit_page):
; a slot (the cursor's label inverted), or the form's row in the window
; (the cursor's marked '>' and its name inverted)
st_opline:
    call st_lrq                 ; (19.18.13) the PANEL's rows under the list
    cmp [st_t3], ax
    jb .l
    jmp st_panl
.l:
    call st_lgap                ; (19.14.5: the gap's row, blank - the rule's)
    jc .lg
    xor al, al
    ret
.lg:
    mov ax, [st_t3]
    cmp byte [st_foc], FOC_FORM ; the SLOTS (the slots' focus, the menu's);
    je .fm                      ; in the form, the cursor's slot at row 0
    add al, [st_sofs]           ; and the form's window under it (the
    cmp al, [st_nsl]            ; slots' own window, 19.14.5)
    jae .x
    push word [st_t3]
    mov [st_t3], ax
    call st_slline
    pop word [st_t3]
    jmp st_smore
.fm:
    or al, al
    jnz .f1
    mov al, [st_pcur]
    push word [st_t3]
    mov [st_t3], ax
    call st_slline
    pop word [st_t3]
    ret
.f1:
    dec ax
    add al, [st_fofs]
    cmp al, [st_frn]
    jae .x
    mov [st_fri], al
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov bx, [st_fr + bx]
    mov [st_frw], bx
    cmp bl, O_HEADUP
    jne .h2
    mov si, st_s_upgs
    mov di, st_s_cr2
    jmp short .hd
.h2:
    cmp bl, O_HEADFIT
    jne .h3
    mov si, st_s_fith
    mov di, st_s_fee
.hd:
    push di
    call st_dcat
    call st_lput
    pop si
    call st_rput
    jmp .x
.h3:
    cmp bl, O_NONE
    jne .h4
    mov si, st_s_nofit
    call st_dcat
    call st_lput
    jmp .x
.h4:
    cmp bl, O_SELL              ; ' SELL' and the price (NONE: no market),
    jb .r                       ; ' REMOVE' and the fee (19.18.11)
    mov si, st_s_osell
    je .h5
    mov si, st_s_orem
.h5:
    call st_dsp
    call st_dcat
    call st_lput
    call st_dclr
    mov al, [st_fcode]
    call st_thing
    cmp byte [st_frw], O_SELL
    jne .h6
    mov si, st_s_none
    test byte [st_svc], RRSS_MARKET
    jnz .rr
    call st_thprice
    jmp short .h7
.h6:
    call st_thfee
.h7:
    call st_dnumw
    jmp .rd
.r:
    call st_dsp
    cmp bl, O_UP
    jne .fit
    mov al, [st_fcode]          ; ' NAME       ##+.' ... the price, or MAX
    call st_slups
    mov ah, [st_frw + 1]
    call st_grade
    mov [st_t2], al
    mov al, [st_fcode]
    mov ah, [st_frw + 1]
    call st_uwords
    mov [st_t1], cl
    mov cx, 10
    call st_dcatn
    mov cx, 12
    call st_dpad
    xor cx, cx
.pp:
    cmp cl, [st_t1]
    jae .pe
    mov al, '#'
    cmp cl, [st_t2]
    jb .pc
    mov al, '+'
    je .pc
    mov al, '.'
.pc:
    call st_dch
    inc cx
    jmp short .pp
.pe:
    call st_lput
    call st_dclr
    mov al, [st_t2]
    cmp al, [st_t1]
    jb .pr
    mov si, st_s_max
    jmp short .rr
.pr:
    inc ax
    call st_uprice
    call st_dnumw
    jmp short .rd
.fit:
    mov al, [st_frw + 1]         ; ' NAME      RT1PW2' ... the fee
    call st_cellat
    mov [st_fitem], al
    mov bl, al
    call st_item
    mov cx, 10
    call st_dcatn
    mov cx, 11
    call st_dpad
    cmp byte [st_fitem], STN_NIARM
    jb .fe
    mov dx, [st_iups]
    mov [st_t5], dx
    mov al, dl
    call .tag
    mov al, [st_t5 + 1]
    call .tag
.fe:
    call st_lput
    mov bx, [st_frw]
    call st_fentry              ; (its fee)
    call st_dclr
    mov ax, [st_ffee]
    call st_dnumw
.rd:
    mov si, st_db
.rr:
    call st_rput
    mov al, [st_fri]
    mov ah, [st_fofs]
    mov dl, [st_frn]
    call st_more
    mov al, [st_fri]            ; THE CURSOR's row: '>', the name inverted
    cmp al, [st_fpos]
    jne .x
    mov byte [st_tb], '>'
    mov bx, 10
.cu:
    mov byte [st_ta + bx], AT_SEL
    dec bx
    jnz .cu
.x:
    xor al, al
    ret
.tag:                           ; an instance's upgrade: 'RT1'
    or al, al
    jz .tx
    mov ah, al
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    push ax
    mov al, SL_GUN
    call st_uwords
    pop ax
    and al, 3
    add al, '0'
    push ax
    mov al, [di]
    call st_dch
    mov al, [di + 1]
    call st_dch
    pop ax
    jmp st_dch
.tx:
    ret

; st_slline - a slot's row [st_t3] (PARTS, OUTFIT): the row, the cursor's
; label inverted
st_slline:
    mov bx, [st_t3]
    mov al, [st_slt + bx]
    call st_slrow
    call st_lput
    mov al, [st_t3]
    cmp al, [st_pcur]
    jne .x
    mov bx, 6
.c:
    mov byte [st_ta + bx], AT_SEL
    dec bx
    jns .c
.x:
    xor al, al
    ret

; st_pane - PARTS' PANE row [st_t3] - the slots (rrship.slot_pane): a
; mount's name and form, its rack and reserve, its upgrades; a utility's
; name and mode; a part's name, mass and effects, its upgrades
st_pane:
    mov ax, [st_t3]
    sub al, [st_nsl]
    mov [st_t5], ax             ; (the pane's line k: st_pk counts it down)
    call st_fslot
    mov [st_fcode], al
    cmp al, SL_ALT
    ja .u
    call st_mfit                ; A MOUNT
    jnc .m
    call st_pk
    jnz .x
    mov si, st_s_nowpn
    jmp .l
.m:
    mov [st_t1], ah
    mov [st_mwid], al
    call st_pk
    jnz .m2
    mov bl, RRW_ROWSZ           ; NAME ... BEAM M
    mul bl
    mov si, ax
    add si, rrw_row
    push si
    add si, RRWR_NAME
    mov cx, 10
    call st_dcatn
    call st_lput
    call st_dclr
    pop si
    mov bl, [si + RRWR_FORM]
    mov al, [si + RRWR_SIZE]
    push ax
    xor bh, bh
    mov ax, bx
    mov cl, 5
    mul cl
    add ax, st_s_wt
    mov si, ax
    call st_dcat
    call st_dsp
    pop bx
    xor bh, bh
    mov al, [st_s_sz + bx]
    call st_dch
    jmp .rr
.m2:
    cmp byte [st_t1], 0         ; RACK a/b  RSV c/d
    je .ups
    call st_pk
    jnz .ups
    mov si, st_s_rack
    call st_dcat
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [st_fcode]
    xor bh, bh
    mov al, [es:SHIP + RRSH_AMMO + bx]
    call st_dnum
    mov al, '/'
    call st_dch
    mov al, [st_t1]
    call st_dnum
    mov si, st_s_rsv
    call st_dcat
    mov bl, [st_fcode]
    xor bh, bh
    shl bx, 1
    mov ax, [es:SHIP + RRSH_RSV + bx]
    call st_dnumw
    mov al, '/'
    call st_dch
    mov al, [st_fcode]          ; (the reserve's full: rack x (racks +
    call st_slups               ; MAGAZINE), st_rlist's rule)
    mov bl, [st_mwid]
    mov al, RRW_ROWSZ
    mul bl
    mov si, ax
    mov al, [si + rrw_row + RRWR_RACKS]
    or al, al
    jz .r0
    call .mag
    mov dl, dh
    call .mag
.r0:
    mul byte [st_t1]
    call st_dnumw
    jmp .lp
.u:
    cmp al, SL_UT2
    ja .p
    sub al, SL_UT1              ; A UTILITY: NAME ... PASSIVE
    call st_ufit
    call st_pk
    jnz .x
    mov si, st_s_noutl
    or al, al
    jz .l
    mov bl, RRU_ROWSZ
    mul bl
    mov si, ax
    add si, rru_row
    push si
    add si, RRUR_NAME
    mov cx, 10
    call st_dcatn
    call st_lput
    call st_dclr
    pop si
    mov al, [si + RRUR_MODE]
    mov cl, 8
    mul cl
    add ax, st_s_um
    mov si, ax
    jmp .rrs
.p:
    call st_pk                  ; A PART: its name, then (fitted) MASS and
    jnz .p1                     ; its effects, (stock) NO PART FITTED
    mov al, [st_fcode]
    call st_slname
    jmp .lp
.p1:
    mov bl, [st_fcode]
    xor bh, bh
    mov bl, [st_slpart + bx - SL_SHIELD]
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SHIP + RRSH_PARTS + bx]
    or al, al
    jz .pn
    cmp al, STN_NPART
    jb .pf
.pn:
    call st_pk
    jnz .ups
    mov si, st_s_nopart
    jmp .l
.pf:
    mov ah, STNP_SIZE
    mul ah
    add ax, stn_parts
    mov bx, ax
    mov dx, 0FF00h              ; the part's lines: MASS, then each effect
.pe:                            ; it has (st_ppline's own)
    inc dh
    cmp dh, 5
    jae .ups
    mov dl, dh
    mov si, dx
    and si, 0FFh
    mov al, [bx + STNP_MASS + si]
    or dh, dh
    jz .pe1
    or al, al
    jz .pe
.pe1:
    push dx
    push bx
    call st_pk
    pop bx
    pop dx
    jnz .pe
    mov dl, dh
    xor dh, dh
    jmp st_ppart
.ups:
    mov al, [st_fcode]          ; THE UPGRADES: NAME g/cap each
    call st_slups
    jc .x
    mov [st_t6], dx
    mov al, dl
    call .up
    jz .x
    mov al, [st_t6 + 1]
    call .up
    jmp short .x
.up:                            ; -> ZF=1 this was the line (or none)
    or al, al
    jz .unone
    push ax
    call st_pk
    pop ax
    jnz .ux
    mov ah, al
    and al, 3
    mov [st_t2], al
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    mov al, [st_fcode]
    call st_uwords
    push cx
    mov cx, 10
    call st_dcatn
    call st_dsp
    mov al, [st_t2]
    call st_dnum
    mov al, '/'
    call st_dch
    pop ax
    call st_dnum
    call st_lput
    xor al, al
    ret
.unone:
    or sp, sp
.ux:
    ret
.l:
    call st_dcat
.lp:
    call st_lput
.x:
    xor al, al
    ret
.rr:
    mov si, st_db
.rrs:
    call st_rput
    jmp short .x
.mag:                           ; AL += DL's grade if it is a MAGAZINE
    mov ah, dl
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    cmp ah, RRUP_MAGAZINE
    jne .mg
    mov ah, dl
    and ah, 3
    add al, ah
.mg:
    ret

; st_pk - the pane's line counter: ZF=1 this one is [st_t5]'s (and the
; counter spent); ZF=0 not yet, counted. Keeps every register
st_pk:
    cmp word [st_t5], 0
    je .y
    dec word [st_t5]
    or sp, sp
    ret
.y:
    dec word [st_t5]            ; (no later line matches: 0FFFFh)
    cmp ax, ax
    ret

; st_kout - OUTFIT's keys: its slots (Up, Down; Enter into the form, Esc
; to the menu) or its form (Up, Down; Enter takes, Esc to the slots)
st_kout:
    cmp byte [st_foc], FOC_FORM
    je .form
    cmp al, 27
    jne .s1
    mov byte [st_foc], 0
    jmp .redo
.s1:
    cmp al, 0Dh
    jne .s2
    cmp byte [st_fsn], 0
    je .x
    mov byte [st_foc], FOC_FORM
    mov byte [st_fcur], 0
    jmp short .redo
.s2:
    call st_arrow
    mov ah, [st_pcur]
    cmp al, 'u'
    je .su
    cmp al, 'd'
    jne .x
    inc ah
    cmp ah, [st_nsl]
    jae .x
    jmp short .sm
.su:
    or ah, ah
    jz .x
    dec ah
.sm:
    jmp st_slmove
.form:
    cmp al, 27
    jne .f1
    mov byte [st_foc], FOC_SLOT
    jmp short .redo
.f1:
    cmp al, 0Dh
    jne .f2
    call st_fsel
    call st_fentry
    cmp byte [st_eok], 0
    je .x
    jmp st_ftake
.f2:
    call st_arrow
    mov ah, [st_fcur]
    cmp al, 'u'
    je .fu
    cmp al, 'd'
    jne .x
    inc ah
    cmp ah, [st_fsn]
    jae .x
    jmp short .fm
.fu:
    or ah, ah
    jz .x
    dec ah
.fm:
    mov [st_fcur], ah
.redo:
    jmp st_orows                ; (19.18.13: the form's first row is the
                                ; cursor's slot's, every row through its cache)
.x:
    ret

; =============================================================================
; REFUEL'S PAGE AND THE STOCK (REGULUS-SPEC 19.18.10; rrship.refuel_lim,
; refuel_fill, refuel_key, refuel_entry, refuel_take, refuel_page,
; fsold_get, fsold_add - NORMATIVE): how much of each fuel, chosen; the
; station's jump fuel sells out, and stays sold out for the run
; =============================================================================
PG_FUEL     equ 5
FOC_FUEL    equ 6

%include "rrstnrec.inc"        ; sr_find, sr_make (shared: NAV, SCR)

; st_fsfind - this station's RUN RECORD (rrstnrec.inc; the run's node,
; st_spoi): CF=0 ES:DI -> it; CF=1 none, or no run. ES = STATE. Keeps AX
st_fsfind:
    push ax
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    stc
    jz .x
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov ah, [st_spoi]
    call sr_find
.x:
    pop ax
    ret

; st_fsadd - AL = lanes of stock taken (rrship.fsold_add): this station's
; record's lanes sold up by them (at most 15), the record made if it had
; none (sr_make: the table full, the oldest dropped). Only in a run
st_fsadd:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    mov dl, al
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov ah, [st_spoi]
    call sr_make
    mov al, [es:di + 1]
    mov ah, al
    and ah, 0F0h
    and al, 0Fh
    add al, dl
    cmp al, 15
    jbe .p
    mov al, 15
.p:
    or al, ah
    mov [es:di + 1], al
.x:
    ret

; st_flim -> AL = the JUMP fuel the page lets be chosen (the tank's room up
; to the stock left, st_jrem lanes; none where it stocks none), AH = the
; SUBSPACE tank's room (rrship.refuel_lim). Clobbers BX ES
st_flim:
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [st_cls]
    mov ah, [bx + STNC_STANK]
    sub ah, [es:SHIP + RRSH_SFUEL]
    jae .s
    xor ah, ah
.s:
    xor al, al
    test byte [st_svc], RRSS_JFUEL
    jnz .x
    mov al, [bx + STNC_JTANK]
    sub al, [es:SHIP + RRSH_JFUEL]
    jae .j
    xor al, al
.j:
    push ax
    mov al, [st_jrem]
    mov bl, STN_LANEF
    mul bl
    mov bx, ax
    pop ax
    or bh, bh
    jnz .x
    cmp al, bl
    jbe .x
    mov al, bl
.x:
    ret

; st_ffill - the amounts filled (rrship.refuel_fill): as much JUMP fuel as
; the bank buys, then SUBSPACE with what is left
st_ffill:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov [st_rcr], ax
    mov ax, [es:RRST_RUN + RRRN_CREDITS + 2]
    mov [st_rcr + 2], ax
    call st_flim
    push ax
    xor ah, ah
    mov bx, ax
    mov cx, [st_ujf]
    call st_afford
    mov [st_fja], bl
    pop ax
    mov bl, ah
    xor bh, bh
    mov cx, [st_usf]
    call st_afford
    mov [st_fsa], bl
    ret

; st_ftot -> AX = the choice's price
st_ftot:
    mov al, [st_fja]
    xor ah, ah
    mul word [st_ujf]
    push ax
    mov al, [st_fsa]
    xor ah, ah
    mul word [st_usf]
    pop dx
    add ax, dx
    ret

; st_fuentry - the page's line (rrship.refuel_entry) -> [st_eok], its text
; in st_fwb, NEW: the cursor's tank's FACT, else the choice's
st_fuentry:
    xor ax, ax
    mov [st_eok], al
    mov [st_enf], al
    mov [st_enw], al
    mov word [st_ewhy], st_fwb
    mov byte [st_db], 0
    call st_flim
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [st_fcu], 0
    jne .s
    mov si, st_s_nojf
    test byte [st_svc], RRSS_JFUEL
    jnz .t
    mov bx, [st_cls]
    mov dl, [es:SHIP + RRSH_JFUEL]
    mov si, st_s_tank1
    cmp dl, [bx + STNC_JTANK]
    jae .t
    mov si, st_s_sold
    cmp byte [st_jrem], 0
    je .t
    jmp short .c
.s:
    mov si, st_s_tank1
    or ah, ah
    jz .t
.c:
    call st_ftot
    mov si, st_s_nochs
    or ax, ax
    jz .t
    mov [st_ffee], ax
    mov cx, ax
    call st_canpay
    jnc .r
    mov si, st_s_need
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    jmp short .t
.r:
    mov si, st_s_buyf
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    call st_dcat
    mov byte [st_eok], 1
    mov byte [st_enw], 1
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    sub ax, [st_ffee]
    sbb dx, 0
    mov [st_enew], ax
    mov [st_enew + 2], dx
    jmp short .w
.t:
    call st_dcat
.w:
    mov si, st_db
    mov di, st_fwb
.cp:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .cp
    ret

; st_fuline - REFUEL's row [st_t3] (rrship.refuel_page): FUEL and CR; JUMP
; held / tank and the amount; its unit and the stock (or the fact); SUB and
; its amount; its unit; TOTAL - the cursor's tank marked
st_fuline:
    mov ax, [st_t3]
    or ax, ax
    jnz .r1
    mov si, st_s_fuel
    call st_dcat
    call st_lput
    mov si, st_s_cr2
    call st_rput
    jmp .x
.r1:
    mov es, [rr_ctx + RRC_STATE]
    mov bx, [st_cls]
    cmp al, 1
    jne .r2
    mov si, st_s_jump           ; ' JUMP jf/jt', '+ja'
    mov al, [es:SHIP + RRSH_JFUEL]
    mov ah, [bx + STNC_JTANK]
    mov dl, [st_fja]
    jmp short .tank
.r2:
    cmp al, 3
    jne .r3
    mov si, st_s_fsub           ; ' SUB sf/st', '+sa'
    mov al, [es:SHIP + RRSH_SFUEL]
    mov ah, [bx + STNC_STANK]
    mov dl, [st_fsa]
.tank:
    push dx
    push ax
    call st_dcat
    pop ax
    push ax
    call st_dnum
    mov al, '/'
    call st_dch
    pop ax
    mov al, ah
    call st_dnum
    call st_lput
    call st_dclr
    mov al, '+'
    call st_dch
    pop ax
    call st_dnum
    mov si, st_db
    call st_rput
    mov al, [st_t3]             ; the cursor's tank: '>' and its name
    shr al, 1                   ; inverted (rows 1, 3: tanks 0, 1)
    cmp al, [st_fcu]
    jne .x
    mov byte [st_tb], '>'
    mov bx, 4
.cu:
    mov byte [st_ta + bx], AT_SEL
    dec bx
    jnz .cu
    jmp short .x
.r3:
    cmp al, 2
    jne .r4
    mov si, st_s_nojf2          ; the jump fuel's unit and stock, or the fact
    test byte [st_svc], RRSS_JFUEL
    jnz .lp
    mov ax, [st_ujf]
    call .unit
    mov si, st_s_crso
    mov al, [st_jrem]
    or al, al
    jz .lp
    mov si, st_s_fstk
    call st_dcat
    mov al, [st_jrem]
    mov bl, STN_LANEF
    mul bl
    call st_dnumw
    jmp short .lq
.r4:
    cmp al, 4
    jne .r6
    mov ax, [st_usf]            ; the subspace fuel's unit
    call .unit
    mov si, st_s_cr2
.lp:
    call st_dcat
.lq:
    call st_lput
    jmp short .x
.r6:
    cmp al, 6
    jne .x
    mov si, st_s_total
    call st_dcat
    call st_lput
    call st_dclr
    call st_ftot
    call st_dnumw
    mov si, st_db
    call st_rput
.x:
    xor al, al
    ret
.unit:                          ; '  ' and AX
    push ax
    call st_dsp
    call st_dsp
    pop ax
    jmp st_dnumw

; st_kfuel - REFUEL's keys: Up, Down the tank; Left, Right its amount a
; step (a lane; STN_SSTEP); F both filled; Enter buys when the bank pays
; the total; Esc to the menu
st_kfuel:
    cmp al, 27
    jne .e
    mov byte [st_foc], 0
    jmp st_orows
.e:
    cmp al, 0Dh
    jne .k
    call st_ftot
    or ax, ax
    jz .x
    mov cx, ax
    mov [st_ffee], ax
    call st_canpay
    jc .x
    mov es, [rr_ctx + RRC_STATE]  ; BOUGHT: the bank, the tanks, the stock
    sub [es:RRST_RUN + RRRN_CREDITS], cx
    sbb word [es:RRST_RUN + RRRN_CREDITS + 2], 0
    mov al, [st_fja]
    add [es:SHIP + RRSH_JFUEL], al
    mov al, [st_fsa]
    add [es:SHIP + RRSH_SFUEL], al
    mov al, [st_fja]            ; a part lane takes a whole lane of stock
    add al, STN_LANEF - 1
    xor ah, ah
    mov bl, STN_LANEF
    div bl
    or al, al
    jz .b
    sub [st_jrem], al
    call st_fsadd
.b:
    call st_ffill
    call st_refit
    jmp st_orows
.k:
    push ax
    and al, 0DFh
    cmp al, 'F'
    pop ax
    jne .a
    call st_ffill
    jmp st_orows
.a:
    call st_arrow
    or al, al
    jz .x
    cmp al, 'u'
    jne .d
    mov byte [st_fcu], 0
    jmp st_orows
.d:
    cmp al, 'd'
    jne .lr
    mov byte [st_fcu], 1
    jmp st_orows
.lr:
    push ax
    call st_flim                ; AL, AH: the two maxima
    pop dx
    mov bx, st_fja
    mov cl, STN_LANEF
    cmp byte [st_fcu], 0
    je .m
    inc bx
    mov al, ah
    mov cl, STN_SSTEP
.m:
    mov ah, [bx]
    cmp dl, 'r'
    je .up
    sub ah, cl
    jae .w
    xor ah, ah
    jmp short .w
.up:
    add ah, cl
    jc .top
    cmp ah, al
    jbe .w
.top:
    mov ah, al
.w:
    mov [bx], ah
    jmp st_orows
.x:
    ret

; =============================================================================
; THE MARKET (REGULUS-SPEC 19.18.7; rrship.item_price, sell_price,
; market_entry, market_take, market_page - NORMATIVE): BUY a unit from the
; station's stock at its price into the hold; SELL at what the station pays
; =============================================================================
PG_MARKET   equ 4
FOC_MKT     equ 5

; st_iprice - BL = an item (its variation's), AX = a value -> AX = what
; this station asks: max(1, value x (level + its variation) / 100)
st_iprice:
    push cx
    push dx
    push ax
    mov al, bl
    xor ah, ah
    mov dx, 40503
    mul dx
    xor ax, [st_sseed]
    mov dx, 25173
    mul dx
    add ax, 13849
    mov al, ah                  ; d, the draw: -vary..+vary is d x 25 >> 8
    mov ah, STN_NVARY * 2 + 1   ; less vary
    mul ah
    mov al, ah
    xor ah, ah
    sub ax, STN_NVARY
    add ax, [st_lvl]
    mov cx, ax
    pop ax
    mul cx
    mov cx, 100
    div cx
    or ax, ax
    jnz .x
    inc ax
.x:
    pop dx
    pop cx
    ret

; st_sunit - BL = an item in the hold -> AX = what this station pays for a
; unit: its price x sell / 100 (an instance's as its bare item's, at its
; value). Keeps BX
st_sunit:
    push bx
    call st_item
    mov ax, [si + 18]
    cmp bl, STN_NIARM
    jb .p
    mov bl, [st_ibase]
.p:
    call st_iprice
    push dx
    mov dx, STN_NSELL
    mul dx
    push bx
    mov bx, 100
    div bx
    pop bx
    cmp bl, STN_NISCRAP         ; (19.18.12) SCRAP at a RECYCLING YARD:
    jne .q                      ; STN_NYARD% of that
    cmp byte [st_yard], 0
    je .q
    mov dx, STN_NYARD
    mul dx
    mov bx, 100
    div bx
.q:
    pop dx
    pop bx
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
    mov bl, al
    call st_item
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
    shl bx, 1
    clc
    ret
.use:                           ; cell CX: CF=1 not usable; AX its (item, n)
    mov al, cl
    call st_inmask
    cmc
    jc .ux
    mov al, cl
    jmp st_cellat
.ux:
    ret

; st_mentry - the market's row [st_mcur] (rrship.market_entry) -> [st_eok],
; its line in st_fwb, NEW
st_mentry:
    xor ax, ax
    mov [st_eok], al
    mov [st_enf], al
    mov [st_enw], al
    mov word [st_ewhy], st_fwb
    mov byte [st_db], 0
    mov bl, [st_mcur]
    xor bh, bh
    mov bl, [st_stk + bx]
    mov [st_fitem], bl
    call st_item
    mov ax, [si + 18]
    call st_iprice
    mov [st_ffee], ax
    mov cx, ax
    call st_canpay
    jnc .r
    mov si, st_s_need
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    jmp short .t
.r:
    mov al, [st_fitem]
    call st_hfind
    mov si, st_s_hfull
    jc .t
    call st_mrack               ; (its first rack: an ARMOURY entry, 88)
    jz .r0
    call st_afree
    mov si, st_s_armfull
    jc .t
.r0:
    mov si, st_s_buy1
    call st_dcat
    mov bl, [st_fitem]
    call st_item
    mov cx, 10
    call st_dcatn
    call st_dsp
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    call st_dcat
    mov byte [st_eok], 1
    mov byte [st_enw], 1
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    sub ax, [st_ffee]
    sbb dx, 0
    mov [st_enew], ax
    mov [st_enew + 2], dx
    jmp short .w
.t:
    call st_dcat
.w:
    mov si, st_db
    mov di, st_fwb
.c:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .c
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
    mov es, [rr_ctx + RRC_STATE]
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
    mov bl, [st_fitem]
    call st_item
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

; st_mline - BUY's row [st_t3] (rrship.market_page): FOR SALE and CR, then
; an item and its price, the cursor's marked
st_mline:
    call st_lrq                 ; (19.18.13) the PANEL's rows under the list
    cmp [st_t3], ax
    jb .l
    jmp st_panl
.l:
    call st_lgap                ; (19.14.5: the gap's row, blank - the rule's)
    jc .lg
    xor al, al
    ret
.lg:
    mov ax, [st_t3]
    or ax, ax
    jnz .r
    mov si, st_s_forsale
    call st_dcat
    call st_lput
    mov si, st_s_cr2
    call st_rput
    jmp short .x
.r:
    dec ax
    add al, [st_mofs]           ; (the list's window)
    cmp al, [st_stkn]
    jae .x
    mov [st_fri], al
    mov bl, al
    xor bh, bh
    mov bl, [st_stk + bx]
    push bx
    call st_dsp
    call st_item
    mov cx, 10
    call st_dcatn
    call st_lput
    call st_dclr
    pop bx
    call st_item
    mov ax, [si + 18]
    call st_iprice
    call st_dnumw
    mov si, st_db
    call st_rput
    mov al, [st_fri]
    mov ah, [st_mofs]
    mov dl, [st_stkn]
    call st_more
    mov al, [st_fri]
    cmp al, [st_mcur]
    jne .x
    mov byte [st_tb], '>'
    mov bx, 10
.cu:
    mov byte [st_ta + bx], AT_SEL
    dec bx
    jnz .cu
.x:
    xor al, al
    ret

; st_kmkt - BUY's keys: Up, Down; Enter buys a unit; Esc to the menu
st_kmkt:
    cmp al, 27
    jne .e
    mov byte [st_foc], 0
    jmp st_orows
.e:
    cmp al, 0Dh
    jne .a
    call st_mentry
    cmp byte [st_eok], 0
    je .x
    call st_hput1               ; BOUGHT: a unit into the hold (st_mentry
    mov ax, [st_enew]           ; proved its room), the bank
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov ax, [st_enew + 2]
    mov [es:RRST_RUN + RRRN_CREDITS + 2], ax
    call st_pstat
    call st_title
    call st_panel
    jmp st_orows
.a:
    call st_arrow
    mov ah, [st_mcur]
    cmp al, 'u'
    je .u
    cmp al, 'd'
    jne .x
    inc ah
    cmp ah, [st_stkn]
    jae .x
    jmp short .m
.u:
    or ah, ah
    jz .x
    dec ah
.m:
    mov [st_mcur], ah
    jmp st_orows
.x:
    ret

; =============================================================================
; REPAIR AND SELL (rrship.repair, rrship.sell)
; =============================================================================

; st_rcost -> AX = the full repair's price: a hull point's unit and a
; section's (st_uhull, st_ucell: the station's level; the base in flight)
st_rcost:
    mov es, [rr_ctx + RRC_STATE]
    mov si, [st_cls]
    mov ax, [si + STNC_HULL]
    sub ax, [es:SHIP + RRS3_HULL]
    jnc .h
    xor ax, ax
.h:
    mul word [st_uhull]
    push ax
    mov ax, [es:SHIP + RRS3_HDMG]
    mov dx, [es:SHIP + RRS3_HDMG + 2]
    call st_pop
    mul word [st_ucell]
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
    push bx                     ; as many as the bank buys at a point's
    mov bx, cx                  ; unit (st_afford), the bank less them
    mov cx, [st_uhull]
    call st_afford
    mov cx, bx
    pop bx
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
    mov ax, [st_ucell]
    cmp word [st_rcr + 2], 0
    jne .c2
    cmp [st_rcr], ax
    jb .cn
.c2:
    sub [st_rcr], ax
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
    call st_rcell
    pop cx
.n:
    inc cx
    cmp cx, 32
    jb .c
    call st_title
    jmp st_refit
.x:
    ret
st_rcell:                       ; AL = a cell mended: drawn, on the hold's page
    cmp byte [st_pg], PG_GRID
    jne .x
    jmp st_cell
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
    mov cl, ah                  ; the stack at what THIS station pays a unit
    call st_sunit               ; (rrship.sell_price)
    xor ch, ch
    mul cx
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

; st_pstat - THE DERIVED SHIP for the simulation (REGULUS-SPEC 12.7.13,
; 19.3; the link's RRSL_PSTAT, Wave H2's door): rrship.derive_ship - the
; record's weapons, upgrades and parts and the hold's load (rrderive.inc) -
; at STATE's RRST_DSTAT, and RRSL_PSTAT 1: FLT's next tick takes it
; (EVT_PSTAT). Clobbers AX BX CX DX SI DI ES
st_pstat:
    push bp
    mov es, [rr_ctx + RRC_STATE]
    mov di, RRST_DSTAT
    call rd_derive
    pop bp
    push ax
    mov es, [rr_ctx + RRC_SCENE]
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
    je .x0
    mov es, [rr_ctx + RRC_STATE]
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
    mov es, [rr_ctx + RRC_SCENE]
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
    test byte [RRST_NAV + FNV_FLAGS], RRNVF_FUEL
    jz .x
    mov bl, [es:RRSX + RRSX_FUELF]  ; THE TANKS (rrnav.fuel_inst)
    and bl, RRFU_SLOW
    mov al, [si + RRSH_JFUEL]
    mov dl, [RRST_NAV + FNV_JCAP]
    call .m
    cmp al, 2 * STN_LANEF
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
st_ulamp:                       ; a utility kind's lamp, its cooldown 0
    db 0, RRUL_MNT, RRUL_JAM, RRUL_BRN, 0, RRUL_THS, 0, 0, RRUL_RPV
    times 7 db 0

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
    mov al, [es:RRST_RUN3 + RRR3_HOLD + bx]
    mov word [es:RRST_RUN3 + RRR3_HOLD + bx], 0
    sub al, STN_NIARM           ; (an UPGRADED INSTANCE: its entry freed)
    cmp al, STN_NARMN
    jae .p
    call st_afrm
.p:
    call st_pstat
    mov al, [st_cur]
    call st_cell
    call st_title
    mov al, 9
    call st_pline1
    mov al, ST_PNEW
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
    mov al, AT_LAB
    call st_tclr
    pop cx
    mov si, st_s_tabs
    cmp byte [st_scr], 0
    je .t
    mov si, st_sname            ; (the station's NAME, 19.18)
.t:
    xor di, di
    mov al, AT_LAB
    call st_tat
    cmp byte [st_scr], 0        ; a RECYCLING YARD says so (19.18.12)
    je .ty
    cmp byte [st_yard], 0
    je .ty
    mov si, st_s_recy
    mov al, AT_LAB
    call st_tat
.ty:
    cmp byte [st_scr], 0
    jne .r
    mov bl, [st_tab]            ; the tab in front: a BLOCK, a cell either
    xor bh, bh                  ; side, sitting on the strip's rule
    shl bx, 1
    mov ax, [st_tabat + bx]
    mov bl, al
    xor bh, bh
    dec bx
.ta:
    mov byte [st_ta + bx], AT_TTL
    inc bx
    cmp bl, ah
    jbe .ta
    cmp byte [st_tab], 0        ; (the load: the HOLD's and the station's)
    jne .n
.r:
    call st_fit
    call st_vhold               ; 'used/usable nT' at the right
    mov di, st_vb
.e:
    cmp byte [di], 0
    je .a
    inc di
    jmp short .e
.a:
    mov byte [di], ' '
    inc di
    push di
    mov ax, [st_cargo]
    call st_d16
    pop di
.c:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz .c
    mov word [di - 1], 'T'
    mov si, st_vb
    call st_slen
    mov bx, [st_ly]
    mov di, [bx + LT_TN]
    sub di, cx
    dec di
    mov cx, [bx + LT_TN]
    mov si, st_vb
    mov al, AT_LAB
    call st_tat
.n:
    mov bx, [st_ly]             ; (19.14.5: a blank row over it, its rule
    mov cx, [bx + LT_TN]        ; a row clear under it)
    mov bx, [bx + LT_TY]
    xor ax, ax
    mov si, st_ctit
    jmp st_tput

; st_rules - THE FRAME's hairlines, put once at the open and never over
; (the rows beside them put 7 pixel rows, the grid and the pages leave
; their columns): the GUTTER between the panel and the right part, the
; rule over the detail line, the tab strip's rule (its row 7)
st_rules:
    mov byte [st_role], R_BG    ; (19.14.5) THE BLANK ROWS round the rules
    mov si, [st_ly]             ; and the text (a page may have been there)
    mov si, [si + LT_BK]
.bk:
    lodsw
    inc ax
    jz .bx
    dec ax
    xchg ax, cx
    lodsw
    xchg ax, cx
    push word [si]
    push word [si + 2]
    add si, 4
    pop dx
    pop bx
    push si
    call st_span
    pop si
    jmp short .bk
.bx:
    mov byte [st_role], R_FRM
    mov si, [st_ly]
    mov ax, [si + LT_RX]
    add ax, 2
    mov cx, ax
    inc cx
    mov bx, [si + LT_G0]
    mov dx, [si + LT_GH]
    call st_span
    mov si, [st_ly]             ; (19.14.5: each rule a row of its own, a
    mov bx, [si + LT_DR]        ; blank row either side)
    inc bx
    jz .t
    dec bx
    mov ax, [si + LT_RX]
    add ax, 2
    mov cx, [si + LT_RX]
    add cx, [si + LT_RW]
    mov dx, 1
    call st_span
.t:
    mov byte [st_role], R_LAB
    mov si, [st_ly]
    mov bx, [si + LT_TR]
    inc bx
    jz .x
    dec bx
    mov cx, [si + LT_TN]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    xor ax, ax
    mov dx, 1
    jmp st_span
.x:
    ret

; or the station's choice (rrship.inv_detail, inv_eject_ask, stn_detail)
st_detail:
    mov word [st_db], ' '       ; the text made in st_db, a cell in from the
                                ; panel's
    cmp byte [st_scr], 0
    jne .stn
    cmp byte [st_tab], 0
    jne .tab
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
    jmp .why
.full:
    mov si, st_s_full
    jmp .why
.done:
    mov si, st_s_ejd            ; EJECTED n LBL (st_t3: what went)
    call st_dcat
    call .nlbl
    jmp .put
.tab:
    cmp byte [st_tab], 1        ; SHIP: the run; PARTS: where parts change
    jne .tp
    mov si, st_s_run
    call st_dcat
    call st_dsp
    call st_f11
    mov si, st_vb
    call st_dcat
    mov si, st_s_dj
    call st_dcat
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_JUMPS]
    call st_dnumw
    mov si, st_s_dk
    call st_dcat
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_KILLS]
    call st_dnumw
    jmp .put
.tp:
    mov si, st_s_dfit
    call st_dcat
    jmp .put
.stn:
    mov al, [st_sel]            ; SELL on a cell: its line; BUY's, OUTFIT's,
    cmp byte [st_foc], FOC_FUEL ; REFUEL's; else the entry's (st_ent: a
    jne .sm                     ; fact, or a price)
    call st_fuentry
    jmp short .smw
.sm:
    cmp byte [st_foc], FOC_MKT
    jne .so
    call st_mentry
.smw:
    mov word [st_db], ' '
    mov si, st_fwb
    jmp .why
.so:
    cmp al, M_OUTFIT
    jne .s0
    cmp byte [st_foc], FOC_SLOT
    jb .s0
    mov si, st_s_pick
    ja .sf
    cmp byte [st_fsn], 0
    jne .why
    mov si, st_s_nobuy
    jmp short .why
.sf:
    call st_fsel
    call st_fentry
    mov word [st_db], ' '
    mov si, st_fwb
    jmp short .why
.s0:
    cmp al, M_SELL
    jne .s2
    cmp byte [st_foc], 0
    je .s2
    call st_dsell
    jmp short .put
.s2:
    call st_ent
    mov si, [st_ewhy]
    cmp byte [st_enf], 0
    je .why
    call st_dcat
    mov ax, [st_enum]
    mov dx, [st_enum + 2]
    call st_dnum32
    mov si, st_s_cr2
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
    call st_dsval
    mov si, st_s_cr2
    jmp st_dcat

; st_dname - st_t3's item's name (10 at most); st_dval - its stack's value
st_dname:
    mov bl, [st_t3]
    call st_item
    mov cx, 10
    jmp st_dcatn
st_dsval:                       ; ...SELL's: what this station pays for it
    mov bl, [st_t3]
    call st_sunit
    mov cl, [st_t3 + 1]
    xor ch, ch
    mul cx
    jmp st_dnum32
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
    mov si, st_s_fpop           ; (19.18.14: the popup's own; on SELL's
    cmp byte [st_popu], 0       ; grid ENTER:SELL ESC:BACK, 19.12.2)
    je .np
    cmp byte [st_scr], 0
    je .f
    mov si, st_s_fsel2
    jmp short .f
.np:
    mov si, st_s_finv
    cmp byte [st_scr], 0
    jne .s
    cmp byte [st_tab], 0        ; (SHIP, PARTS: nothing to eject)
    je .f
    mov si, st_s_ftab
    cmp byte [st_tab], 1
    je .f
    mov si, st_s_fpar
    jmp short .f
.s:
    mov si, st_s_fstn
    cmp byte [st_foc], 0
    je .f
    mov si, st_s_fsell
    cmp byte [st_foc], FOC_SLOT
    jb .f
    mov si, st_s_fmkt
    cmp byte [st_foc], FOC_MKT
    je .f
    mov si, st_s_ffuel
    cmp byte [st_foc], FOC_FUEL
    je .f
    mov si, st_s_fpick
    cmp byte [st_foc], FOC_SLOT
    je .f
    call st_fsel
    mov si, st_s_fbuy
    cmp bl, O_UP
    je .f
    mov si, st_s_ffit
    cmp bl, O_FIT
    je .f
    mov si, st_s_fsel2
    cmp bl, O_SELL
    je .f
    mov si, st_s_ftake
.f:
st_foot1:                       ; (SI: the keys' line, centred)
    mov al, AT_VAL
st_foota:                       ; (...in attribute AL)
    push ax
    push si
    call st_slen
    pop si
    pop ax
    mov di, 20
    sub di, cx
    shr di, 1
    mov cx, 20
    call st_tat
    mov bx, [st_ly]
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
    mov al, AT_VAL
    call st_tclr
    mov si, st_db
    mov al, AT_LAB              ; (the label's colour: the screen's answer)
    jmp st_foota
.x:
    ret

; =============================================================================
; THE RIGHT THREE QUARTERS: the hold (the outline, its cells) or a tab's page
; =============================================================================
st_right:
    cmp byte [st_pg], PG_GRID
    jne .pg
    mov byte [st_half], 0
    call st_ldpts
    jmp st_grid
.pg:
    mov si, [st_ly]             ; a tab's PAGE: the strip right of the gutter
    mov ax, [si + LT_RX]        ; black (the HOLD's hull may have been there)
    add ax, 3
    mov cx, ax
    add cx, 5
    mov bx, [si + LT_Y0]
    mov dx, [si + LT_RY1]
    sub dx, bx
    mov byte [st_role], R_BG
    call st_span
    push ds                     ; (its rows' cache: nothing shown)
    pop es
    mov di, st_cpg
    mov cx, 24 * 41
    mov ax, 0FFFFh
    cld
    rep stosw
    mov byte [st_picon], 0FFh   ; (and no panel's icon)
    call st_fwin
    call st_nbr
    mov [st_t4], ax
    mov word [st_t3], 0
.l:
    mov ax, [st_t3]
    cmp ax, [st_t4]
    jae .x
    call st_prow
    inc word [st_t3]
    jmp short .l
.x:
    call st_llr                 ; (19.18.13) the rule over the panel, in
    jc .x1                      ; the gap's row
    mov bl, al
    jmp st_prulen
.x1:
    cmp byte [st_pg], PG_MARKET
    jae .m                      ; (PG_FUEL: no rule)
    cmp byte [st_pg], PG_SHIP
    jne st_prule
    jmp st_outl
.m:
    ret


; st_pgw - (19.18.13.1, rule B) a page row's LABELS: of st_tb/st_ta's
; AT_VAL words the first, and any holding no digit whose next word starts
; with one (GUN FLINT; ALT LURCHER MSL2; PLANT 4 BAL DRV 3.6S; RUN 0003 J
; 0 K 0), made AT_LAB
st_pgw:
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    xor si, si
    mov dl, 1
.l:
    call .wd
    jz .x
    push di
    push si
    push ax
    mov bl, 0                   ; BL 1: the next word STARTS with a digit
    call .wd
    jz .nw
    mov al, [st_tb + di]
    sub al, '0'
    cmp al, 10
    jae .nw
    inc bx
.nw:
    pop ax
    pop si
    pop di
    or dl, dl
    mov dl, 0
    jnz .m
    or ah, ah
    jnz .l
    or bl, bl
    jz .l
.m:
    cmp byte [st_ta + di], AT_VAL
    jne .k
    mov byte [st_ta + di], AT_LAB
.k:
    inc di
    cmp di, si
    jb .m
    jmp short .l
.wd:                            ; from SI: DI the next word, SI past it, AH
    cmp si, cx                  ; its digits; ZF=1 no word
    jae .z
    cmp byte [st_tb + si], ' '
    jne .b
    inc si
    jmp short .wd
.b:
    mov di, si
    xor ah, ah
.c:
    cmp si, cx
    jae .e
    mov al, [st_tb + si]
    cmp al, ' '
    je .e
    sub al, '0'
    cmp al, 10
    jae .n
    inc ah
.n:
    inc si
    jmp short .c
.e:
    cmp di, si                  ; (ZF=0)
    ret
.z:
    cmp si, si
.x:
    ret

st_nbr:                         ; -> AX = the right part's text rows
    mov bx, [st_ly]
    mov ax, [bx + LT_RY1]
    sub ax, [bx + LT_Y0]
    mov cl, 3
    shr ax, cl
    ret

; st_prow - a page's row [st_t3]: made (st_pgline) and put - its text, or
; a BAR's label, value and bar, or nothing (the SHIP picture's rows); 7
; pixel rows over a rule (the last, and PARTS' last slot)
st_prow:
    call st_pgline
    or al, al                   ; (19.18.13.1) a SHIP, PARTS or OUTFIT row
    jnz .t0                     ; of text above the panel: its labels
    mov ah, [st_pg]
    dec ah
    cmp ah, PG_OUTFIT
    jae .t0
    call st_lrq
    jc .t1
    cmp [st_t3], ax
    jae .t2
.t1:
    call st_pgw
.t2:
    xor al, al
.t0:
    cmp al, 2
    je .x
    push ax
    call st_rowy                ; (19.14.5: no row over a rule - each rule
    mov [st_ry], ax             ; a row of its own)
    pop ax
    or al, al
    jnz .bar
    mov bx, [st_ly]             ; (through the row's cache: a cursor move
    mov cx, [bx + LT_DN]        ; puts only the cells that change)
    dec cx
    mov ax, cx
    shl ax, 1
    mul word [st_t3]
    add ax, st_cpg
    mov si, ax
    call st_lrq                 ; THE PANEL's first two rows: the icon's
    jc .t                       ; cells never drawn as text (st_pcell), the
    mov dx, [st_t3]             ; icon put after the first (st_picput)
    sub dx, ax
    jb .t
    cmp dx, 1
    ja .t
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    dec cx
    push si
    call st_pcell
    pop si
.t:
    mov bx, [st_ly]
    mov ax, [bx + LT_RX]
    add ax, 8
    mov cx, [bx + LT_DN]
    dec cx
    mov bx, [st_ry]
    call st_tput
    call st_lrq
    jc .z
    cmp ax, [st_t3]
    jne .z
    call st_picput
    jmp short .z
.bar:
    call st_bar
.z:
    mov word [st_th], 8
.x:
    ret

; st_bar - a BAR row: its label (cells 0-3) and value (the last 8) put, the
; bar between - [st_bv] of [st_bm] in the value's ink, the rest in the
; hull's - black above and below it; every pixel once
st_bar:
    mov bx, [st_ly]
    mov ax, [bx + LT_RX]
    add ax, 8
    mov bx, [st_ry]
    mov cx, 4
    xor si, si
    call st_tput
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    sub cx, 9
    push ds
    pop es
    cld
    mov si, st_tb
    add si, cx
    mov di, st_tb
    push cx
    mov cx, 8
    rep movsb
    pop cx
    mov si, st_ta
    add si, cx
    mov di, st_ta
    push cx
    mov cx, 8
    rep movsb
    pop cx
    shl cx, 1
    shl cx, 1
    shl cx, 1
    mov ax, [bx + LT_RX]
    add ax, 8
    add ax, cx
    mov bx, [st_ry]
    mov cx, 8
    xor si, si
    call st_tput
    mov bx, [st_ly]             ; the bar: [RX + 40, the value's x)
    mov ax, [bx + LT_DN]
    sub ax, 9
    mov cl, 3
    shl ax, cl
    add ax, [bx + LT_RX]
    add ax, 8
    mov [st_t0], ax
    mov ax, [bx + LT_RX]
    add ax, 40
    mov [st_t1], ax
    mov cx, [st_t0]
    sub cx, ax
    mov ax, [st_bv]
    cmp ax, [st_bm]
    jbe .v
    mov ax, [st_bm]
.v:
    mul cx
    mov cx, [st_bm]
    jcxz .z0
    div cx
    jmp short .f
.z0:
    xor ax, ax
.f:
    add ax, [st_t1]
    mov [st_t2], ax
    mov byte [st_role], R_BG
    mov ax, [st_t1]
    mov cx, [st_t0]
    mov bx, [st_ry]
    mov dx, 1
    call st_span
    mov ax, [st_t1]
    mov cx, [st_t0]
    mov bx, [st_ry]
    add bx, 7
    mov dx, 1
    call st_span
    mov byte [st_role], R_VAL
    mov ax, [st_t1]
    mov cx, [st_t2]
    mov bx, [st_ry]
    inc bx
    mov dx, 6
    call st_span
    mov byte [st_role], R_HULL
    mov ax, [st_t2]
    mov cx, [st_t0]
    mov bx, [st_ry]
    inc bx
    mov dx, 6
    jmp st_span

; st_prule - PARTS' hairline under the slots (row 7 of the last slot's)
st_prule:
    mov bl, [st_nsl]
st_prulen:                      ; (BL: the GAP row - the market's and
    mov si, [st_ly]             ; OUTFIT's list's last + 1, PARTS' slots'
    cmp word [si + LT_LG], 0    ; - the rule across its middle, 19.14.5;
    je .x                       ; none without a gap)
    mov ax, [si + LT_RX]
    add ax, 8
    mov cx, [si + LT_RX]
    add cx, [si + LT_RW]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, [si + LT_Y0]
    add bx, 3
    mov dx, 1
    mov byte [st_role], R_FRM
    jmp st_span
.x:
    ret

; st_rowy - [st_t3], a right part's row -> AX = its y (19.14.5)
st_rowy:
    mov ax, [st_t3]
st_rowya:
    mov cl, 3
    shl ax, cl
    mov bx, [st_ly]
    add ax, [bx + LT_Y0]
    ret

; st_llr -> AX = the LIST's rows over the detail panel (the panel's first
; row less the gap: 19.14.5)
st_llr:
    call st_lrq
    pushf
    push bx
    mov bx, [st_ly]
    sub ax, [bx + LT_LG]
    pop bx
    popf
    ret

; st_lgap - CF=0: [st_t3] (under the panel's first row) is the list's GAP
st_lgap:
    push ax
    call st_llr
    cmp [st_t3], ax
    pop ax
    ret

; st_lput - st_db at the row's first cell; st_rput - DS:SI at its last
st_lput:
    mov si, st_db
    xor di, di
    jmp short st_rp1
st_rput:
    push si
    call st_slen
    pop si
    mov bx, [st_ly]
    mov di, [bx + LT_DN]
    dec di
    sub di, cx
st_rp1:
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    dec cx
    mov al, AT_VAL
    jmp st_tat
st_dclr:
    mov byte [st_db], 0
    ret

; st_pgline - a page's row [st_t3] into st_tb/st_ta (rrship.ship_page,
; parts_page) -> AL = 0 text, 1 a bar (st_bv, st_bm), 2 nothing (the
; SHIP picture's)
st_pgline:
    mov bx, [st_ly]
    mov cx, [bx + LT_DN]
    dec cx
    mov al, AT_VAL
    call st_tclr
    call st_dclr
    cmp byte [st_pg], PG_PARTS
    jne .o
    jmp st_ppline
.o:
    cmp byte [st_pg], PG_OUTFIT
    jne .mk
    jmp st_opline
.mk:
    cmp byte [st_pg], PG_MARKET
    jne .fu
    jmp st_mline
.fu:
    cmp byte [st_pg], PG_FUEL
    jne .ship
    jmp st_fuline
.ship:
    call st_fit
    call st_nbr
    mov bx, [st_t3]
    or bx, bx
    jz .gun
    cmp bx, 1
    je .alt
    sub ax, bx
    cmp ax, 4
    ja .pic
    je .shd
    cmp ax, 3
    je .nrg
    cmp ax, 2
    je .pl
    call st_p3                  ; ARMOUR n%, FLR n
    call st_lput
    call st_dclr
    mov si, st_s_flr
    call st_dcat
    call st_dsp
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SHIP + RRS3_FLARES]
    call st_dnum
    jmp short .rx
.pl:
    call st_p4                  ; PLANT n ROUTE, DRV n.nS
    call st_lput
    call st_dclr
    mov si, st_s_drv
    call st_dcat
    call st_dsp
    call st_dsec
.rx:
    mov si, st_db
    call st_rput
    xor al, al
    ret
.pic:
    mov al, 2
    ret
.gun:
    mov si, st_s_gun
    call st_dcat
    call st_dsp
    mov al, SL_GUN
    call st_slname
    call st_lput
    mov al, SL_GUN
    call st_mkind
    call st_kind
    jmp short .kv
.alt:
    mov si, st_s_alt
    call st_dcat
    call st_dsp
    mov al, SL_ALT
    call st_slname
    call st_lput
    call st_altw
.kv:
    mov si, [st_val]
    call st_rput
    xor al, al
    ret
.shd:
    mov si, st_s_shd
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:SHIP + RRS3_SHIELD]
    mov dx, [st_fshd]
    jmp short .b
.nrg:
    mov si, st_s_nrg
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:SHIP + RRS3_ENERGY]
    mov dx, [st_fen]
.b:
    mov [st_bv], ax
    mov [st_bm], dx
    call st_dcat
    call st_lput
    call st_dclr
    mov ax, [st_bv]
    call st_dnumw
    mov al, '/'
    call st_dch
    mov ax, [st_bm]
    call st_dnumw
    mov si, st_db
    call st_rput
    mov al, 1
    ret

; st_pnm - AL = a part slot: its part's name (or STOCK) onto st_db -> BX
; its STNP record (0: stock)
st_pnm:
    mov es, [rr_ctx + RRC_STATE]
    xor ah, ah
    mov bx, ax
    mov al, [es:SHIP + RRS3_PARTS + bx]
    cmp al, STN_NPART
    jb .p
    xor al, al
.p:
    xor bx, bx
    mov si, st_s_stock
    or al, al
    jz .s
    mov ah, STNP_SIZE
    mul ah
    add ax, stn_parts
    mov bx, ax
    lea si, [bx + STNP_NAME]
    mov cx, 10
    push bx
    call st_dcatn
    pop bx
    ret
.s:
    jmp st_dcat

; st_ppline - PARTS' row [st_t3]: a slot (the cursor's label inverted), or
; the PANE for the cursor's slot (st_pane)
st_ppline:
    mov ax, [st_t3]
    cmp al, [st_nsl]
    jae .p
    jmp st_slline
.p:
    mov bx, [st_ly]             ; (19.14.5: the gap under the slots, the
    cmp word [bx + LT_LG], 0    ; rule's row; the pane a row down)
    je .q
    cmp al, [st_nsl]
    jne .g
    xor al, al
    ret
.g:
    push word [st_t3]
    dec word [st_t3]
    call st_pane
    pop word [st_t3]
    ret
.q:
    jmp st_pane

; st_ppart - a fitted part's line: DX its effect (0 MASS, 1 PLANT, 2
; ARMOUR, 3 SHIELD, 4 DRIVE), AL its value
st_ppart:
    mov [st_t6], dx
    mov si, dx
    shl si, 1
    push ax
    mov si, [st_pfn + si]
    call st_dcat
    pop ax
    xor ah, ah
    cmp dx, 2
    jne .w1
    mov cx, 100                 ; (armour: a percentage, x 100 / 256)
    mul cx
    mov al, ah
    mov ah, dl
.w1:
    call st_dnumw
    mov dx, [st_t6]
    mov al, 'T'
    or dx, dx
    jz .w2
    mov al, '%'
    cmp dx, 2
    je .w2
    xor al, al
.w2:
    or al, al
    jz .w3
    call st_dch
.w3:
    call st_lput
    xor al, al
    ret
st_pfn:     dw st_s_fmass, st_s_fplant, st_s_farm, st_s_fshd, st_s_fdrv
st_s_fmass: db 'MASS ', 0
st_s_fplant: db 'PLANT +', 0
st_s_farm:  db 'ARMOUR +', 0
st_s_fshd:  db 'SHIELD +', 0
st_s_fdrv:  db 'DRIVE +', 0
st_s_stock: db 'STOCK', 0
st_s_nopart: db 'NO PART FITTED', 0
st_s_shd:   db 'SHD', 0
st_s_nrg:   db 'NRG', 0

; st_outl - SHIP's PICTURE: the class's outline at half size, as LINES
; only - an outline pixel is a hull pixel with a 4-neighbour outside the
; hull - in the rows between the call-outs and the bars, put a canvas of
; rows at a time (st_blit: every pixel of the rows once)
st_outl:
    mov byte [st_half], 1
    call st_ldpts
    call st_edges
    call st_nbr
    sub ax, 6
    mov cl, 3
    shl ax, cl
    mov [st_ony], ax
    mov si, [st_ly]
    mov ax, [si + LT_AH]
    shr ax, 1
    mov [st_oh], ax
    mov bx, [st_ony]
    sub bx, ax
    sar bx, 1
    mov [st_otop], bx
    mov ax, [si + LT_DN]
    dec ax
    mov [st_obw], ax
    mov cl, 3
    shl ax, cl
    mov dx, [si + LT_AW]
    shr dx, 1
    sub ax, dx
    sar ax, 1
    mov [st_ooff], ax
    mov ax, ST_CVSZ
    xor dx, dx
    div word [st_obw]
    mov [st_ochk], ax
    push ds
    pop es
    cld
    mov di, st_obuf
    mov cx, 3 * ST_OBSZ / 2
    xor ax, ax
    rep stosw
    mov word [st_opa], st_obuf + 1
    mov word [st_opb], st_obuf + ST_OBSZ + 1
    mov word [st_opc], st_obuf + 2 * ST_OBSZ + 1
    mov word [st_gy0], 0
    mov di, [st_opb]
    call st_orow
    mov di, [st_opc]
    call st_orow
    mov word [st_t5], 0         ; the region's row
    mov word [st_t6], 0         ; the canvas's rows so far
.r:
    mov ax, [st_t6]             ; the canvas row
    mul word [st_obw]
    add ax, st_cv
    mov di, ax
    mov ax, [st_t5]
    sub ax, [st_otop]
    jl .z
    cmp ax, [st_oh]
    jge .z
    call st_oedge
    mov ax, [st_opa]            ; the rows roll: the next below made
    xchg ax, [st_opb]
    xchg ax, [st_opc]
    mov [st_opa], ax
    mov di, [st_opc]
    call st_orow
    jmp short .n
.z:
    push ds
    pop es
    mov cx, [st_obw]
    xor al, al
    rep stosb
.n:
    inc word [st_t6]
    inc word [st_t5]
    mov ax, [st_t5]
    cmp ax, [st_ony]
    je .put
    mov ax, [st_t6]
    cmp ax, [st_ochk]
    jb .r
.put:
    mov ax, [st_t6]
    or ax, ax
    jz .x
    mov [st_bh], ax
    mov ax, [st_t5]
    sub ax, [st_t6]
    mov bx, [st_ly]
    add ax, [bx + LT_Y0]        ; (two rows under the text's first)
    add ax, 16
    mov [st_by], ax
    mov bx, [st_ly]
    mov ax, [bx + LT_RX]
    add ax, 8
    mov [st_bx], ax
    mov ax, [st_obw]
    mov [st_bss], ax
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov [st_bw], ax
    mov word [st_bsrc], st_cv
    mov byte [st_ink], R_FRM
    mov byte [st_pap], R_BG
    call st_blit
    mov word [st_t6], 0
    mov ax, [st_t5]
    cmp ax, [st_ony]
    jb .r
.x:
    ret

; st_orow - the outline's next row (st_gy0, then on) as SPANS into DI's list
; (dw its bytes, then dw from, to: the canvas's x, merged where they touch;
; none past its rows)
st_orow:
    mov word [di], 0
    mov ax, [st_gy0]
    cmp ax, [st_oh]
    jae .x
    push di
    call st_hint
    pop di
    inc word [st_gy0]
    mov bx, [st_ly]
    mov dx, [st_ooff]
    sub dx, [bx + LT_AX]        ; DX = the view x to the canvas's
    xor si, si
.i:
    cmp si, [st_hn]
    jae .x
    mov ax, [st_hl + si]
    mov cx, [st_hl + si + 2]
    add ax, dx
    add cx, dx
    add si, 4
    mov bx, [di]
    or bx, bx
    jz .n
    cmp ax, [di + bx]           ; (touching the last: one span)
    jg .n
    mov [di + bx], cx
    jmp short .i
.n:
    add bx, 4
    mov [di + bx - 2], ax
    mov [di + bx], cx
    mov [di], bx
    jmp short .i
.x:
    ret

; st_obits - bits [AX, CX) set in DI's row. Keeps SI, DI
st_obits:
    cmp cx, ax
    jle .x
    push si
    push di
    dec cx
    mov si, cx
    mov cl, al
    and cl, 7
    mov bl, 0FFh
    shr bl, cl
    mov cx, si
    and cl, 7
    mov bh, 07Fh
    shr bh, cl
    not bh
    mov cl, 3
    shr ax, cl
    shr si, cl
    add di, ax
    sub si, ax
    jnz .two
    and bl, bh
    or [di], bl
    jmp short .y
.two:
    or [di], bl
    inc di
    mov cx, si
    dec cx
    jcxz .l
.m:
    mov byte [di], 0FFh
    inc di
    loop .m
.l:
    or [di], bh
.y:
    pop di
    pop si
.x:
    ret

; st_oedge - the row's EDGE into DI's canvas row: of each span of the row
; (st_opb) the pixels but those whose four neighbours are all hull - the
; span shrunk by one either side, and inside a span of the row above and of
; the row below (st_opa, st_opc) - by spans, not bits (19.14.3). Keeps DI
st_oedge:
    push di
    push ds
    pop es
    cld
    mov cx, [st_obw]
    xor al, al
    rep stosb
    pop di
    mov si, [st_opb]
    mov word [st_ob], 2
.s:
    mov bx, [st_ob]
    cmp bx, [si]
    ja .x
    add word [st_ob], 4
    mov ax, [si + bx]           ; the span [AX, CX)
    mov cx, [si + bx + 2]
    mov [st_ocur], ax
    mov [st_oend], cx
    inc ax                      ; its inside: [AX + 1, CX - 1)
    dec cx
    mov [st_od0], ax
    mov [st_od1], cx
    mov word [st_oa], 2
.a:                             ; each span above...
    mov bx, [st_oa]
    push si
    mov si, [st_opa]
    cmp bx, [si]
    ja .an0
    add word [st_oa], 4
    mov ax, [si + bx]
    mov [st_oaf], ax
    mov ax, [si + bx + 2]
    mov [st_oat], ax
    pop si
    mov word [st_oc], 2
.c:                             ; ...with each below: the inside's piece
    mov bx, [st_oc]
    push si
    mov si, [st_opc]
    cmp bx, [si]
    ja .cn
    add word [st_oc], 4
    mov ax, [si + bx]
    mov cx, [si + bx + 2]
    cmp ax, [st_oaf]
    jge .c1
    mov ax, [st_oaf]
.c1:
    cmp cx, [st_oat]
    jle .c2
    mov cx, [st_oat]
.c2:
    cmp ax, [st_od0]
    jge .c3
    mov ax, [st_od0]
.c3:
    cmp cx, [st_od1]
    jle .c4
    mov cx, [st_od1]
.c4:
    pop si
    cmp cx, ax                  ; a piece of the inside: the edge to it set,
    jle .c                      ; the edge goes on past it
    push cx
    mov cx, ax
    mov ax, [st_ocur]
    call st_obits
    pop word [st_ocur]
    jmp short .c
.cn:
    pop si
    jmp short .a
.an0:
    pop si
    mov ax, [st_ocur]           ; the rest of the span is edge
    mov cx, [st_oend]
    call st_obits
    jmp .s
.x:
    ret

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
    mov dx, [st_fen]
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
    add ax, 3                   ; (the gutter's: st_rules)
    mov si, [st_ly]
    mov bx, [si + LT_Y0]
    mov dx, [si + LT_AY]
    sub dx, bx
    mov byte [st_role], R_BG
    call st_span                ; above the area
    mov si, [st_ly]
    mov bx, [si + LT_AY]
    add bx, [si + LT_AH]
    mov dx, [si + LT_RY1]
    sub dx, bx                  ; (to the rows' end: 19.14.5)
    mov ax, [si + LT_RX]
    add ax, 3
    mov cx, [st_rx1]
    call st_span                ; below it
    call st_edges
    mov word [st_gy0], 0
    call st_hset                ; THE ROWS, filled whole: the gutter's columns
.r:                             ; not theirs; the frames and the cells go on
    call st_hint                ; top after (19.14.2: the glass sees it fill in)
    call st_hrow
    inc word [st_gy0]
    mov si, [st_ly]
    mov ax, [st_gy0]
    cmp ax, [si + LT_AH]
    jb .r
    call st_hfr                 ; THE FRAMES' HORIZONTAL LINES, then the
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
    mov dx, [st_ph]
    dec dx
    call st_vln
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

; st_vln - a FRAME'S VERTICAL LINE: view x AX, rows BX .. BX + DX - 1, in
; R_FRM's ink - a pixel a row read, masked and written, the row stepped (no
; put a row: 19.14.3)
st_vln:
    mov [st_bx], ax
    mov [st_by], bx
    mov word [st_bw], 1
    mov [st_bh], dx
    push dx
    mov cx, ax
    and cx, 7
    mov dl, 80h
    shr dl, cl                  ; DL = the pixel's bit
    mov cl, 3
    shr ax, cl
    add ax, [st_vxc]
    mov si, [st_cols]
    mov dh, [si + R_FRM]        ; DH = the ink
    mov si, ax
    mov ax, bx
    add ax, [st_vy]
    mov bp, [st_bmask]
    and bp, ax
    xor bp, [st_bmask]          ; BP = the banks after this row's in its line
    push dx
    call st_crow
    pop dx
    pop cx                      ; CX = the rows
    mov es, [st_pg0]
    mov al, [st_fmt]
    cmp al, RRF_2BPP
    je .c
    add di, si
    cmp al, RRF_1BPP
    je .h
    mov si, dx                  ; MODE 0Dh: the ink by set/reset, the bit mask
    mov dx, 3CEh                ; the pixel
    mov ax, si
    mov al, 0
    out dx, ax
    mov ax, 0F01h
    out dx, ax
    mov ax, si
    mov ah, al
    mov al, 8
    out dx, ax
.rv:
    mov al, [es:di]             ; (the latches)
    mov [es:di], al
    call .nx
    loop .rv
    mov ax, 0FF08h
    out dx, ax
    mov ax, 0001h
    out dx, ax
    ret
.h:
    and dh, dl                  ; 1BPP: DL the pixel, DH its value
    not dl
.rh:
    mov al, [es:di]
    and al, dl
    or al, dh
    mov [es:di], al
    call .nx
    loop .rh
    ret
.c:
    shl si, 1                   ; CGA: the pixel's two card bytes, words
    add di, si
    mov bl, dl
    xor bh, bh
    mov al, [st_e16l + bx]
    mov ah, [st_e16h + bx]
    mov bl, al                  ; (BX = the mask word)
    mov bh, ah
    mov al, 55h
    mul dh
    mov ah, al
    and ax, bx
    mov dx, ax                  ; DX = the value
    not bx
.rc:
    mov ax, [es:di]
    and ax, bx
    or ax, dx
    mov [es:di], ax
    call .nx
    loop .rc
    ret
.nx:
    add di, 2000h
    dec bp
    jns .n1
    add di, [st_pwrap]
    mov bp, [st_bmask]
.n1:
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
SE_P    equ 0                   ; db its polygon's bit (st_pbit)
SE_YLO  equ 2                   ; dw
SE_YHI  equ 4                   ; dw
SE_X    equ 6                   ; dd x, 16.16, half pixels
SE_DX   equ 10                  ; dd its step a row
ST_ESZ  equ 14
ST_NPOLY equ 8
ST_NEDGE equ 48
st_pbit:    db 1, 2, 4, 8, 16, 32, 64, 128
st_edges:
    mov word [st_ne], 0
    mov bx, [st_ly]             ; (the area's x and width: st_hint's clip)
    mov ax, [bx + LT_AX]
    mov [st_hax], ax
    mov ax, [bx + LT_AW]
    mov [st_haw], ax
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
    push ax
    mov si, [st_t2]
    mov al, [st_pbit + si]      ; (its polygon's bit: st_hint's sweep)
    mov [di + SE_P], al
    pop ax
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
    mov ax, [st_ne]             ; SORTED by their first row (insertion, the
    mov cx, ST_ESZ              ; records whole), for the rows' ACTIVE list
    mul cx
    add ax, st_edg
    mov [st_ene], ax
    mov word [st_enx], st_edg
    mov word [st_aen], 0
    push ds
    pop es
    cld
    mov si, st_edg + ST_ESZ
.so:
    cmp si, [st_ene]
    jae .sx
    push si
    mov di, st_etmp
    mov cx, ST_ESZ / 2
    rep movsw
    pop si
    mov di, si
.sj:
    cmp di, st_edg
    je .sp
    mov ax, [di - ST_ESZ + SE_YLO]
    cmp ax, [st_etmp + SE_YLO]
    jle .sp
    push si
    lea si, [di - ST_ESZ]
    push di
    mov cx, ST_ESZ / 2
    rep movsw
    pop di
    pop si
    sub di, ST_ESZ
    jmp short .sj
.sp:
    push si
    mov si, st_etmp
    mov cx, ST_ESZ / 2
    rep movsw
    pop si
    add si, ST_ESZ
    jmp short .so
.sx:
    ret

; st_hint - the area row [st_gy0]'s HULL as SPANS (st_hl: dw from, to; view
; x, clipped to the area; st_hn their bytes), in x order and MERGED, made in
; one sweep of the ACTIVE edges (19.14.3): the list is kept sorted by x - the
; edges sorted by first row once (st_edges) join in x order, and after the
; sweep each is stepped by addition and sifted back into its place (the list
; is nearly sorted: a row moves an edge past another rarely), those ended by
; the next row's centre dropped. A polygon is convex in y (two edges at a
; row, rrship's outlines), so its two edges toggle its bit: a span opens
; where the first polygon is entered and closes where the last is left - no
; polygon's interval made, no per-row sort, no merge. Rows in order from 0,
; each once.
st_hint:
    mov ax, [st_gy0]
    shl ax, 1
    inc ax
    mov dx, ax                  ; DX = the row's centre, half pixels
.j:                             ; THOSE BEGINNING join, each in its x's place
    mov bx, [st_enx]            ; (one whose rows all lie between two centres
    cmp bx, [st_ene]            ; never joins)
    jae .w
    cmp dx, [bx + SE_YLO]
    jl .w
    add word [st_enx], ST_ESZ
    cmp dx, [bx + SE_YHI]
    jge .j
    mov ax, [bx + SE_X + 2]
    mov di, [st_aen]
    add word [st_aen], 2
.ji:
    or di, di
    jz .jp
    mov si, [st_ael + di - 2]
    cmp ax, [si + SE_X + 2]
    jge .jp
    mov [st_ael + di], si
    dec di
    dec di
    jmp short .ji
.jp:
    mov [st_ael + di], bx
    jmp short .j
.w:                             ; THE SWEEP: CL the polygons inside (a bit
    push dx                     ; each), CH how many
    mov si, st_ael
    mov dx, si
    add dx, [st_aen]
    xor di, di
    xor cx, cx
    cld
.s:
    cmp si, dx
    jae .sx
    lodsw
    xchg ax, bx
    mov al, [bx + SE_P]
    xor cl, al
    test cl, al
    jz .o
    inc ch                      ; entered: the first opens a span
    cmp ch, 1
    jne .s
    mov ax, [bx + SE_X + 2]
    mov [st_hl + di], ax
    jmp short .s
.o:
    dec ch                      ; left: the last closes it - the pixels whose
    jnz .s                      ; centres are in it, clipped to the area
    mov ax, [bx + SE_X + 2]
    dec ax
    sar ax, 1
    inc ax                      ; AX = to
    mov bx, [st_hl + di]
    sar bx, 1                   ; BX = from
    cmp ax, bx
    jle .s
    or bx, bx
    jns .c0
    xor bx, bx
.c0:
    cmp ax, [st_haw]
    jle .c1
    mov ax, [st_haw]
.c1:
    add bx, [st_hax]
    add ax, [st_hax]
    mov [st_hl + di], bx
    mov [st_hl + di + 2], ax
    add di, 4
    jmp short .s
.sx:
    mov [st_hn], di
    pop dx
    inc dx                      ; DX = the next row's centre
    inc dx
    xor si, si                  ; STEPPED to it, each sifted back into its x's
    xor cx, cx                  ; place (CX the list kept: never past SI),
.t:                             ; those ended by it dropped
    cmp si, [st_aen]
    jae .tx
    mov bx, [st_ael + si]
    inc si
    inc si
    cmp dx, [bx + SE_YHI]
    jge .t
    mov ax, [bx + SE_DX]
    add [bx + SE_X], ax
    mov ax, [bx + SE_DX + 2]
    adc ax, [bx + SE_X + 2]
    mov [bx + SE_X + 2], ax
    mov di, cx
    inc cx
    inc cx
.ti:
    or di, di
    jz .tp
    mov bp, [st_ael + di - 2]
    cmp ax, [ds:bp + SE_X + 2]
    jge .tp
    mov [st_ael + di], bp
    dec di
    dec di
    jmp short .ti
.tp:
    mov [st_ael + di], bx
    jmp short .t
.tx:
    mov [st_aen], cx
    ret

; st_hfr - the frames' HORIZONTAL lines over the filled rows: on each
; lattice line, the runs of columns with a class cell above or below it
st_hfr:
    mov si, [st_cls]
    xor cx, cx
.j:
    xor dx, dx
.i:
    call .has
    jnc .n
    mov [st_t5], dx
.r:
    inc dx
    cmp dl, [si + STNC_LATC]
    jae .e
    call .has
    jc .r
.e:
    push cx
    push dx
    mov bx, [st_ly]
    mov ax, [st_pw]
    mul word [st_t5]
    add ax, [st_gx]
    add ax, [bx + LT_AX]
    mov [st_hcur], ax
    pop dx
    push dx
    mov ax, [st_pw]
    mul dx
    add ax, [st_gx]
    add ax, [bx + LT_AX]
    inc ax
    mov [st_hx1], ax
    pop dx
    pop cx
    push cx
    push dx
    mov ax, [st_ph]
    mul cx
    add ax, [st_gy]
    mov bx, [st_ly]
    add ax, [bx + LT_AY]
    mov bx, ax
    mov ax, [st_hcur]
    mov cx, [st_hx1]
    mov dx, 1
    mov byte [st_role], R_FRM
    call st_span
    pop dx
    pop cx
    mov si, [st_cls]
    jmp short .c
.n:
    inc dx
.c:
    cmp dl, [si + STNC_LATC]
    jb .i
    inc cx
    cmp cl, [si + STNC_LATR]
    jbe .j
    ret
.has:                           ; CL a line, DL a column: CF = 1 a class cell
    mov al, cl                  ; below it or above it
    shl al, 1
    shl al, 1
    shl al, 1
    add al, dl
    cmp cl, [si + STNC_LATR]
    jae .h1
    call st_inmask
    jc .y
.h1:
    or cl, cl
    jz .no
    sub al, 8
    call st_inmask
    jc .y
.no:
    clc
.y:
    ret

; st_hset - THE ROWS' constants (the area's): the hull's value by the screen
; row's parity (st_hv: two words - a byte's pixels, CGA's two card bytes;
; on mode 0Dh the pattern, the ink by set/reset), the first column's KEPT
; pixels (st_hk: the gutter's, left of the rows' first x - the one card
; byte a row reads), the first card byte (st_rdi) and its banks (st_hbk),
; the card bytes a row (st_hend), the row routine by format (st_hrf); the
; whole right part dirty
st_hset:
    mov bx, [st_cols]
    mov al, R_HULL
    xlat
    mov dl, al                  ; DL = the hull's ink (the paper is 0 in every
    mov ax, [st_hp]             ; format: ST_PAPER0)
    mov si, st_hv
    call .v
    mov al, ah
    call .v
    mov bx, [st_ly]
    mov ax, [bx + LT_AY]
    add ax, [st_vy]
    mov [st_hy], ax
    mov si, [bx + LT_RX]        ; the rows' first x (st_rules' gutter left
    add si, 3                   ; of it) and its column
    mov cx, si
    and cx, 7
    mov ax, si
    and al, 0F8h
    mov [st_hx0], ax
    mov si, cx
    mov al, [st_mlt + si]
    not al
    mov [st_hk], al
    mov dx, [bx + LT_RX]
    add dx, [bx + LT_RW]        ; the rows' end (a byte's edge on both forms)
    sub dx, [st_hx0]
    mov cl, 3
    shr dx, cl
    mov ax, [st_hx0]
    shr ax, cl
    add ax, [st_vxc]
    mov di, st_hr1
    cmp byte [st_cpb], 1
    je .o
    shl ax, 1                   ; CGA: two card bytes a column
    shl dx, 1
    mov si, [st_hk]
    and si, 0FFh
    mov cl, [st_e16l + si]
    mov ch, [st_e16h + si]
    mov [st_hk], cx
    mov di, st_hr2
.o:
    mov [st_hend], dx
    mov [st_hrf], di
    push ax
    mov ax, [st_hy]
    mov bx, [st_bmask]
    and bx, ax
    xor bx, [st_bmask]
    mov [st_hbk], bx
    call st_crow
    pop ax
    add di, ax
    mov [st_rdi], di
    mov bx, [st_cols]           ; mode 0Dh: SET/RESET on the planes the ink
    mov al, R_HULL              ; has not (0, the paper's), the ink's planes
    xlat                        ; the byte's pixels
    not al
    and al, 0Fh
    mov ah, al
    mov al, 1
    mov [st_hgc], ax
    ret
.v:                             ; AL = a pattern byte -> [SI] its value, on
    cmp byte [st_fmt], RRF_2BPP ; (the ink DL; the paper 0)
    jne .v1
    push bx
    push ax
    mov bl, al
    xor bh, bh
    mov al, 55h
    mul dl
    mov ah, al
    and al, [st_e16l + bx]
    and ah, [st_e16h + bx]
    mov [si], ax
    pop ax
    pop bx
    jmp short .vx
.v1:
    push ax
    cmp byte [st_fmt], RRF_1BPP
    jne .v4
    and al, dl
.v4:
    mov ah, al
    mov [si], ax
    pop ax
.vx:
    inc si
    inc si
    ret

; st_hrow - THE AREA ROW [st_gy0] FILLED WHOLE from its spans (st_hint's,
; merged, in x order): black, the hull, black, ... from the rows' first x to
; the right part's end, in one pass - the columns between a span's ends
; stored whole (REP STOS), a column two spans or a span and black share made
; from the table of first and last pixels (st_mlt, st_mrt) and written once,
; and only the row's first column READ (st_hk: the gutter's pixels kept).
; The row's address stepped (a bank on, a line on), never worked out.
st_hrow:
    RR_SNDPOLL
    cmp word [st_gy0], 0
    je .a
    mov di, [st_rdi]
    add di, 2000h
    dec word [st_hbk]
    jns .a1
    add di, [st_pwrap]
    mov ax, [st_bmask]
    mov [st_hbk], ax
.a1:
    mov [st_rdi], di
.a:
    mov bx, [st_hy]             ; the value by the screen row's parity
    add bx, [st_gy0]
    and bx, 1
    shl bx, 1
    mov ax, [st_hv + bx]
    mov [st_hval], ax
    mov es, [st_pg0]
    mov di, [st_rdi]
    mov bp, di                  ; BP = the row's first card byte
    cld
    xor dl, dl                  ; DL = the pending column's hull pixels
    xor si, si
    jmp [st_hrf]

st_hr1:                         ; HERCULES, MODE 0Dh: a byte a column
    cmp byte [st_fmt], RRF_PLANAR16
    jne .s
    mov dx, 3CEh                ; (set/reset 0 on the planes the ink has not;
    mov ax, [st_hgc]            ; the ink's planes take the byte's pixels)
    out dx, ax
    xor ax, ax
    out dx, ax
    xor dl, dl
.s:
    cmp si, [st_hn]
    jae .e
    mov ax, [st_hl + si]        ; a span's first column
    sub ax, [st_hx0]
    mov bx, ax
    and bx, 7
    mov dh, [st_mlt + bx]       ; DH = its pixels there
    mov cl, 3
    shr ax, cl
    add ax, bp
    cmp ax, di
    je .f
    call .fl                    ; the pending column done; black to it
    mov cx, ax
    sub cx, di
    xor al, al
    rep stosb
    xor dl, dl
.f:
    mov ax, [st_hl + si + 2]    ; ...its last
    dec ax
    sub ax, [st_hx0]
    mov bx, ax
    and bx, 7
    mov bl, [st_mrt + bx]
    mov cl, 3
    shr ax, cl
    add ax, bp
    or dl, dh
    cmp ax, di
    jne .m
    and dl, bl                  ; (one column: the pending's and this span's)
    jmp short .n
.m:
    call .fl                    ; its first column, the hull whole to its last
    mov cx, ax
    sub cx, di
    mov al, [st_hval]
    rep stosb
    mov dl, bl
.n:
    add si, 4
    jmp short .s
.e:
    call .fl                    ; the pending column, black to the end
    mov cx, bp
    add cx, [st_hend]
    sub cx, di
    xor al, al
    rep stosb
    cmp byte [st_fmt], RRF_PLANAR16
    jne .x
    mov dx, 3CEh                ; (the controller at rest)
    mov ax, 0001h
    out dx, ax
.x:
    ret
.fl:                            ; DI's column: DL its hull pixels. Keeps AX
    push ax
    mov al, dl
    and al, [st_hval]
    cmp di, bp
    je .k
    stosb
    pop ax
    ret
.k:                             ; the row's first: its kept pixels read
    cmp byte [st_fmt], RRF_PLANAR16
    je .kv
    mov ah, [es:di]
    and ah, [st_hk]
    or al, ah
    stosb
    pop ax
    ret
.kv:
    push dx
    mov ch, al
    mov dx, 3CEh
    mov al, [es:di]             ; (the latches)
    mov ah, [st_hk]
    not ah
    mov al, 8
    out dx, ax                  ; the bit mask: the row's pixels only
    mov al, ch
    stosb
    mov ax, 0FF08h
    out dx, ax
    pop dx
    pop ax
    ret

st_hr2:                         ; CGA: two card bytes a column
.s:
    cmp si, [st_hn]
    jae .e
    mov ax, [st_hl + si]
    sub ax, [st_hx0]
    mov bx, ax
    and bx, 7
    mov dh, [st_mlt + bx]
    shr ax, 1
    shr ax, 1
    and al, 0FEh
    add ax, bp
    cmp ax, di
    je .f
    call .fl
    mov cx, ax
    sub cx, di
    shr cx, 1
    xor ax, ax
    rep stosw
    xor dl, dl
.f:
    mov ax, [st_hl + si + 2]
    dec ax
    sub ax, [st_hx0]
    mov bx, ax
    and bx, 7
    mov bl, [st_mrt + bx]
    shr ax, 1
    shr ax, 1
    and al, 0FEh
    add ax, bp
    or dl, dh
    cmp ax, di
    jne .m
    and dl, bl
    jmp short .n
.m:
    call .fl
    mov cx, ax
    sub cx, di
    shr cx, 1
    mov ax, [st_hval]
    rep stosw
    mov dl, bl
.n:
    add si, 4
    jmp short .s
.e:
    call .fl
    mov cx, bp
    add cx, [st_hend]
    sub cx, di
    shr cx, 1
    xor ax, ax
    rep stosw
    ret
.fl:                            ; DI's column: DL its hull pixels. Keeps AX
    push ax                     ; BX
    push bx
    mov bl, dl
    xor bh, bh
    mov al, [st_e16l + bx]
    mov ah, [st_e16h + bx]
    and ax, [st_hval]
    cmp di, bp
    jne .w
    mov bx, [es:di]             ; the row's first: its kept pixels read
    and bx, [st_hk]
    or ax, bx
.w:
    stosw
    pop bx
    pop ax
    ret

st_mlt:     db 0FFh, 7Fh, 3Fh, 1Fh, 0Fh, 07h, 03h, 01h   ; a first column's
st_mrt:     db 80h, 0C0h, 0E0h, 0F0h, 0F8h, 0FCh, 0FEh, 0FFh ; a last's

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
    mov word [st_cln], 0        ; (the canvas's text rows: none yet)
    mov al, [st_ccell]
    call st_cellat
    jnc .nb
    mov word [st_cln], 0FFh     ; (a breach: the canvas whole)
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
    xor ah, ah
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
    mov ax, [st_cln]            ; IN BANDS (19.14.3): the paper solid above
    cmp ax, 0FFh                ; and below the text's rows (st_bsol), the
    je .pw                      ; canvas only for those
    mov dx, [st_bh]
    mov cx, [st_t4]
    add ax, cx
    cmp ax, dx
    jbe .p1
    mov ax, dx
.p1:
    push dx                     ; (the cell's rows, its first row, the text's
    push word [st_by]           ; end)
    push ax
    push cx
    mov [st_bh], cx
    call .sol
    pop cx
    pop ax
    push ax
    sub ax, cx
    mov [st_bh], ax
    mov ax, [st_bss]
    mul cx
    add ax, st_cv
    mov [st_bsrc], ax
    call st_blit
    pop ax
    pop dx
    push dx
    add dx, ax
    mov [st_by], dx
    pop dx
    pop cx
    push dx
    sub cx, ax
    mov [st_bh], cx
    call .sol
    pop word [st_by]
    ret
.pw:
    jmp st_blit
.sol:                           ; [st_bh] rows from [st_by] in the paper
    mov dx, [st_by]             ; (then [st_by] past them)
    add dx, [st_bh]
    push dx
    push word [st_bss]
    push word [st_ink]
    mov al, [st_pap]
    mov [st_ink], al
    mov word [st_bss], 0
    mov word [st_bsrc], st_pful
    call st_blit
    pop word [st_ink]
    pop word [st_bss]
    pop word [st_by]
    ret
.t1:                            ; SI: three characters on the first line
    mov ax, [st_bh]
    sub ax, 17
    sar ax, 1
    jns .t1a
    xor ax, ax
.t1a:
    mov [st_t4], ax
    cmp word [st_cln], 0FFh
    je .t
    mov word [st_cln], 8
    jmp short .t
.t2:                            ; ...on the second
    cmp word [st_cln], 0FFh
    je .t2a
    mov word [st_cln], 17
.t2a:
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
    RR_SVC RRSV_LATCH           ; every adapter: progress shows, every time,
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
    and ax, [st_bmask]
    mov bx, [st_bmask]
    sub bx, ax                  ; BX = the banks after this row's in its line
    mov bp, [st_bh]
    cld
    RR_SNDPOLL                  ; (once a put: a put is a few ms at most)
    cmp word [st_bss], 0        ; A SOLID SOURCE (a fill, the hull's pattern):
    jne .al                     ; a value a row, st_bsol
    jmp st_bsol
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
    add di, 2000h
    dec bx
    jns .nb
    add di, [st_pwrap]
    mov bx, [st_bmask]
.nb:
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
    mov ah, [st_e16h + bx]
    mov al, [st_e16l + bx]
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
    mov ah, [st_e16h + bx]
    and ax, cx
    xor ax, dx
    mov bl, [st_lm]             ; the end columns' masks as card words
    mov cl, [st_e16l + bx]
    mov ch, [st_e16h + bx]
    mov [st_bml], cx
    mov bl, [st_rm]
    mov cl, [st_e16l + bx]
    mov ch, [st_e16h + bx]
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
    mov ax, 0FF08h              ; the controller at rest
    out dx, ax
    mov ax, 0001h
    out dx, ax
    ret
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
    mov ah, [st_e16h + bx]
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
    mov ah, [st_e16h + bx]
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
    mov ah, [st_e16h + bx]
    push ax
    lodsb
    mov bl, al
    mov al, [st_e16l + bx]
    mov ah, [st_e16h + bx]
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
    mov ax, 0FF08h              ; the controller at rest: bit mask FFh,
    out dx, ax                  ; set/reset off
    mov ax, 0001h
    out dx, ax
    ret

; st_copyall - NOTHING: STN draws on the page ON THE GLASS and nothing flips
; while its rows run (rr_mhold: STN's FRAME alone), and R3D makes both
; pages' views afresh at the close (RRSLH_VIEW), so the hidden page needs
; none of it (19.14.3: the copy was a sixth of a Hercules open). The close
; copies the foot strip it put back (st_close)
st_copyd:
st_copyall:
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
st_s_run:   db 'RUN', 0
st_s_jumps: db 'JUMPS', 0
st_s_kills: db 'KILLS', 0
st_s_crnw:  db 'CR>NEW', 0
st_s_cr:    db 'CR', 0
st_s_hull:  db 'HULL', 0
st_s_tabs:  db ' HOLD  SHIP  PARTS', 0
st_s_stn:   db ' STATION', 0
st_s_yards: db 'YARDS'          ; (19.18.12: the word, rrship.YARD_WORD)
st_s_recy:  db ' RECYCLER', 0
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
st_s_finv:  db 'ENTER:INFO E:EJECT', 0     ; (19.12.2: D is gone, Enter's
st_s_fpar:  db 'ENTER:INFO '                ; the popup's - and on SELL's
st_s_ftab:  db 'TAB I:OUT', 0               ; grid its own Enter sells)
st_s_fstn:  db 'ENTER:CHOOSE ESC:OUT', 0
st_s_fsell: db 'ENTER:INFO ESC:MENU', 0
st_mnames:  dw st_m0, st_m1, st_m2, st_m3, st_m7, st_m4, st_m5, st_m6
st_m0:      db 'BUY', 0
st_m1:      db 'SELL', 0
st_m2:      db 'REPAIR', 0
st_m3:      db 'REARM', 0
st_m7:      db 'REFUEL', 0
st_m4:      db 'OUTFIT', 0
st_m5:      db 'MISSIONS', 0
st_m6:      db 'LEAVE', 0
st_s_nomkt: db 'NO MARKET HERE', 0
st_s_none:  db 'NONE', 0
st_s_slots: db 'GUN    ', 'ALT    ', 'UTIL1  ', 'UTIL2  ', 'SHIELD ', 'PLANT  ', 'DRIVE  ', 'ARMOUR '
st_slpart:  db 5, 2, 3, 4       ; SHIELD, PLANT, DRIVE, ARMOUR: their part slots
st_s_atmax: db ' AT ITS MAX', 0
st_s_for:   db ' FOR ', 0
st_s_need:  db 'NEED ', 0
st_s_mslalt: db 'MISSILES GO ON THE ALT', 0
st_s_toobig: db 'TOO BIG FOR THIS MOUNT', 0
st_s_gauge: db 'ONE GAUGE WEAPON ONLY', 0
st_s_large: db 'LARGE HULLS ONLY', 0
st_s_armfull: db 'ARMOURY FULL', 0
st_s_tohold: db ' TO THE HOLD', 0
st_s_fitfor: db 'FIT FOR ', 0
st_s_upgs:  db 'UPGRADES', 0
st_s_fith:  db 'FIT FROM THE HOLD', 0
st_s_fee:   db 'FEE', 0
st_s_nofit: db ' NOTHING TO FIT', 0
st_s_max:   db 'MAX', 0
st_s_nowpn: db 'NO WEAPON FITTED', 0
st_s_noutl: db 'NO UTILITY FITTED', 0
st_s_rack:  db 'RACK ', 0
st_s_rsv:   db '  RSV ', 0
st_s_wt:    db 'BEAM', 0, 'GUN', 0, 0, 'BOLT', 0, 'MSL', 0, 0, 'AUTO', 0
st_s_sz:    db 'LMH'
st_s_um:    db 'PASSIVE', 0, 'AUTO', 0, 0, 0, 0, 'ACTIVE', 0, 0, 'TOGGLE', 0, 0, 'HELD', 0, 0, 0, 0
st_s_pick:  db 'ENTER: PICK', 0
st_s_nobuy: db 'NOTHING HERE TO BUY', 0
st_s_fpick: db 'ENTER:PICK ESC:MENU', 0
st_s_fbuy:  db 'ENTER:BUY ESC:BACK', 0
st_s_ffit:  db 'ENTER:FIT ESC:BACK', 0
st_s_fsel2: db 'ENTER:SELL ESC:BACK', 0
st_s_ftake: db 'ENTER:TAKE ESC:BACK', 0
st_s_osell: db 'SELL', 0
st_s_orem:  db 'REMOVE', 0
st_s_sellf: db 'SELL FOR ', 0
st_s_remf:  db 'TO THE HOLD FOR ', 0
st_s_dout:  db 'ENTER: FIT AND UPGRADE', 0
st_s_nosale: db 'NOTHING FOR SALE', 0
st_s_dmkt:  db 'ENTER: SEE THE MARKET', 0
st_s_forsale: db 'FOR SALE', 0
st_s_buy1:  db 'BUY 1 ', 0
st_s_hfull: db 'HOLD FULL', 0
st_s_fmkt:  db 'ENTER:BUY ESC:MENU', 0
st_s_noarm: db 'NO MUNITIONS HERE', 0
st_s_nofuel: db 'NO FUEL HERE', 0
st_s_noout: db 'NO OUTFITTER HERE', 0
st_s_nomsn: db 'NO MISSIONS YET', 0
st_s_nocr:  db 'NO CREDITS', 0
st_s_rfull: db 'RACKS FULL', 0
st_s_tfull: db 'TANKS FULL', 0
st_s_nojf:  db 'NO JUMP FUEL HERE', 0
st_s_darm:  db 'REARM ALL ', 0
st_s_dfch:  db 'ENTER: CHOOSE THE FUEL', 0
st_s_sold:  db 'SOLD OUT', 0
st_s_tank1: db 'TANK FULL', 0
st_s_nochs: db 'NOTHING CHOSEN', 0
st_s_buyf:  db 'BUY FOR ', 0
st_s_ffuel: db 'ENTER:BUY F:FILL', 0
st_s_fuel:  db 'FUEL', 0
st_s_jump:  db ' JUMP ', 0
st_s_fsub:  db ' SUB ', 0
st_s_fstk:  db 'CR STOCK ', 0
st_s_crso:  db 'CR SOLD OUT', 0
st_s_nojf2: db '  NO JUMP FUEL HERE', 0
st_s_total: db ' TOTAL', 0
st_s_jmp:   db 'JMP', 0
st_s_sub:   db 'SUB', 0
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
%include "rrarms.inc"
%include "rrtalkd.inc"          ; (the talks' data: rrtalk.py, REGULUS-SPEC 20)
; THE DERIVED SHIP (rrderive.inc, RR_ABI 72): the stock blocks are stn_stats,
; the upgrade stats stn_upfit
%define RD_STOCK stn_stats
%define RD_WREC rrw_rec
%define RD_UPFIT stn_upfit
%include "rrdtab.inc"
%include "rrderive.inc"
%include "rrstnpg.inc"
%include "rrstnpan.inc"         ; THE DETAIL PANEL (REGULUS-SPEC 19.18.13)
%define SI_WORDS
%include "rrsitet.inc"          ; the sites' constants and words (rrsite.py --emit, 22.14)
%include "rrintel.inc"          ; INTEL: learn's place and grant (REGULUS-SPEC 21.15)
%include "rrtalk.inc"           ; THE CONVERSATIONS' engine (REGULUS-SPEC 20)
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
ST_CACHE    equ 25 * ST_CPANW + 2 * 56 + 2 * 42 + 2 * 20 + 24 * 2 * 41
st_rep      equ rr_image_end    ; THE REPORT: dw frames, keys, puts
st_lmode    equ st_rep + 6
st_gen      equ st_lmode + 1
st_scr      equ st_gen + 1
st_arm      equ st_scr + 1
st_kany     equ st_arm + 1
st_gone     equ st_kany + 1
st_nsd      equ st_gone + 1     ; db the link's RRSL_NHOLD last frame (st_nsaid)
st_tab      equ st_nsd + 1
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
st_hax      equ st_ry + 2       ; dw the area's x, width (st_hint's clip)
st_haw      equ st_hax + 2
st_hn       equ st_haw + 2
st_hy       equ st_hn + 2       ; dw THE ROWS' (st_hset): the area's first
st_hx0      equ st_hy + 2       ;   screen row, the first column's view x,
st_pp0      equ st_hx0 + 2
st_hend     equ st_pp0 + 2      ;   a row's card bytes, its routine, mode
st_hrf      equ st_hend + 2     ;   0Dh's set/reset enable, the row's value,
st_hgc      equ st_hrf + 2      ;   the first column's kept pixels, the
st_hval     equ st_hgc + 2      ;   value by parity (2 words)
st_hk       equ st_hval + 2
st_hv       equ st_hk + 2
st_tvc      equ st_hv + 4       ; dw mode 0Dh's text run: its ink, its paper
st_bsv      equ st_tvc + 2      ; dw x 3 st_bsol's (CGA): the other row's
st_bml      equ st_bsv + 2      ;   value, the end columns' masks
st_bmr      equ st_bml + 2
st_hl       equ st_bmr + 2      ; 16 x 4: the hull's spans (st_hint)
st_nb       equ st_hl + 64      ; 12: a number's digits
st_vb       equ st_nb + 12      ; 16: a value made
st_db       equ st_vb + 16      ; 64: the detail line made
st_tb       equ st_db + 64      ; 64: a line's characters
st_ta       equ st_tb + 64      ; 64: ...its attributes
st_pful     equ st_ta + 64      ; 128: a solid span's two rows, FFh
st_phul     equ st_pful + 128   ; 128: the hull's two rows (st_hpat's)
st_rdi      equ st_phul + 128   ; dw the row's first card byte (st_hrow)
st_hcur     equ st_rdi + 2      ; dw x 2: st_hfr's line, its first x and end
st_hx1      equ st_hcur + 2
st_th       equ st_hx1 + 2      ; dw a text row's pixel rows: 8, 7 over a rule
st_pcur     equ st_th + 2       ; db PARTS' cursor: a slot
st_svc      equ st_pcur + 1     ; db the station's services NOT offered (RRSS_*)
st_half     equ st_svc + 1      ; db the outline's points at half size (SHIP)
st_bv       equ st_half + 1     ; dw x 2: a bar's value and its full
st_bm       equ st_bv + 2
st_ony      equ st_bm + 2       ; dw SHIP's picture: its pixel rows, the
st_oh       equ st_ony + 2      ;   outline's rows, its first, bytes a row,
st_otop     equ st_oh + 2       ;   the outline's x in the row's bits, rows a
st_obw      equ st_otop + 2     ;   put (the canvas's)
st_ooff     equ st_obw + 2
st_ochk     equ st_ooff + 2
st_opa      equ st_ochk + 2     ; dw x 3: the rows above, at, below (bits)
st_opb      equ st_opa + 2
st_opc      equ st_opb + 2
st_oda      equ st_opc + 2      ; dw x 2: above's, below's from the row's
st_odc      equ st_oda + 2
st_t5       equ st_odc + 2      ; dw x 2: SHIP's picture's rows, PARTS' pane
st_t6       equ st_t5 + 2
st_enx      equ st_t6 + 2       ; dw THE ACTIVE EDGES: the next to join, the
st_ene      equ st_enx + 2      ;   list's end, the active's bytes, their
st_aen      equ st_ene + 2      ;   offsets (ST_NEDGE), a record moved
st_ael      equ st_aen + 2
st_etmp     equ st_ael + 2 * ST_NEDGE
st_hbk      equ st_etmp + ST_ESZ ; dw the row's banks left in its line
st_obuf     equ st_hbk + 2      ; 3 x ST_OBSZ: their spans (st_orow)
ST_OBSZ     equ 44
st_tla      equ st_obuf + 3 * ST_OBSZ ; db the attribute st_tatt made, its grey
st_tgr      equ st_tla + 1      ;   (the checker)
st_cln      equ st_tgr + 1      ; dw st_cell's canvas rows of text (0FFh all)
st_ob       equ st_cln + 2      ; dw x 6 st_oedge's: the spans' places in
st_oa       equ st_ob + 2       ;   the row's, above's and below's lists, the
st_oc       equ st_oa + 2       ;   edge so far, the span's end, its inside
st_ocur     equ st_oc + 2
st_oend     equ st_ocur + 2
st_od0      equ st_oend + 2
st_od1      equ st_od0 + 2
st_oaf      equ st_od1 + 2      ; dw x 2: the span above's
st_oat      equ st_oaf + 2
st_ohd      equ st_oat + 2      ; dd the breaches before a REPAIR
st_ci       equ st_ohd + 4      ; db the class's index
st_nmb      equ st_ci + 2       ; 8: its name, NUL-ended
st_lvl      equ st_nmb + 8      ; dw THE STATION (19.18, st_srec): the price
st_tier     equ st_lvl + 2      ;   level, the tier, its POI, model, faction,
st_spoi     equ st_tier + 1     ;   home, the link's and the record's services
st_smod     equ st_spoi + 1     ;   not offered, the LCG, the record's seed,
st_sfac     equ st_smod + 1     ;   draws, the pool (0 weapons, 1 utilities)
st_shome    equ st_sfac + 1
st_lsvc     equ st_shome + 1
st_rsvc     equ st_lsvc + 1
st_sd       equ st_rsvc + 1
st_sseed    equ st_sd + 2
st_d0       equ st_sseed + 2
st_d1       equ st_d0 + 1
st_d2       equ st_d1 + 1
st_pool       equ st_d2 + 1
st_stkn     equ st_pool + 1       ; db the market's stock: rows, then items
st_stk      equ st_stkn + 1
st_sname    equ st_stk + STN_NSTOCKN ; 10: ' ' and the name, NUL-ended
st_uhull    equ st_sname + 10   ; dw x 5 the services' units at the level
st_ucell    equ st_uhull + 2
st_uflare   equ st_ucell + 2
st_ujf      equ st_uflare + 2
st_usf      equ st_ujf + 2
st_eok      equ st_usf + 2      ; db x 3, dw, dd x 2: st_ent's answer
st_enf      equ st_eok + 1
st_enw      equ st_enf + 1
st_ewhy     equ st_enw + 1
st_enum     equ st_ewhy + 2
st_enew     equ st_enum + 4
st_pln      equ st_enew + 4     ; db the purchases (st_pl), then them
st_pl       equ st_pln + 2
st_mups     equ st_pl + ST_PLN * ST_PLSZ ; dw a mount's two upgrades (st_mfit)
st_pg       equ st_mups + 2     ; db THE PAGE on the right (PG_*), the slots
st_nsl      equ st_pg + 1       ;   (their count, codes), OUTFIT's form: its
st_slt      equ st_nsl + 1      ;   cursor, rows selectable, rows, window,
st_fcur     equ st_slt + 8      ;   the cursor's row, the slot, a row index,
st_fsn      equ st_fcur + 1     ;   then the rows (kind, data)
st_frn      equ st_fsn + 1
st_fofs     equ st_frn + 1
st_fpos     equ st_fofs + 1
st_fcode    equ st_fpos + 1
st_fri      equ st_fcode + 1
st_fitem    equ st_fri + 1      ; db a fit's item, weapon; dw its upgrades,
st_fwid     equ st_fitem + 1    ;   its fee, the row at work
st_fups     equ st_fwid + 1
st_ffee     equ st_fups + 2
st_frw      equ st_ffee + 2
st_mwid     equ st_frw + 2      ; db a mount's weapon (st_slups)
st_usn      equ st_mwid + 1     ; db + 12: the stats a slot can buy
st_ust      equ st_usn + 1
st_ibase    equ st_ust + 12     ; db, dw, 20: an instance's bare item, its
st_iups     equ st_ibase + 1    ;   upgrades, its record (st_item)
st_irec     equ st_iups + 2
st_fwb      equ st_irec + STN_ITEMSZ ; 32: a form row's line (st_fentry)
st_fr       equ st_fwb + 32     ; ST_FRMAX x 2: the form's rows
st_fen      equ st_fr + ST_FRMAX * 2 ; dw the fitted ship's energy (st_fit)
st_mcur     equ st_fen + 2      ; db BUY's cursor (a row of the stock)
st_orow0    equ st_mcur + 1     ; dw st_orows' first row (st_frow0)
st_fsv      equ st_orow0 + 2    ; 640: the foot strip's pixels (st_fxfer)
st_pts      equ st_fsv + 640      ; THE OUTLINE'S POINTS: dw polygons; each dw
ST_PTSZ     equ 2 + 16 * 2 + 64 * 4 ; points, then dw x, y a point
st_np       equ st_pts + ST_PTSZ ; dw the polygons
st_ne       equ st_np + 2       ; dw THE EDGES (st_edges): how many, then
st_edg      equ st_ne + 2       ;   ST_ESZ bytes each
st_cache    equ st_edg + ST_NEDGE * ST_ESZ ; THE ROWS' CACHES: the panel's lines, the
st_cpan     equ st_cache        ; title, the detail line, the foot
st_ctit     equ st_cpan + 25 * ST_CPANW
st_cdet     equ st_ctit + 2 * 56
st_cfoot    equ st_cdet + 2 * 42
st_cpg      equ st_cfoot + 2 * 20 ; a PAGE's rows (24 x 41 cells, Hercules)
st_cv       equ st_cache + ST_CACHE ; THE CANVAS: a run's glyphs, a cell
ST_CVSZ     equ 11 * 56         ; (a Hercules cell: 81 px wide, 56 rows)
%if 8 * ST_TSTR > ST_CVSZ
 %error "rrstn: a text run's canvas (st_run1) is st_cv's"
%endif
ST_PAGES    equ 2               ; st_scr: 0 HOLD, 1 STATION, 2 THE PAGES
ST_PROWS    equ 26              ; the view's text rows at most (Hercules)
st_preq     equ st_cv + ST_CVSZ ; db THE PAGES (rrstnpg.inc): RRSL_HOLD's ask,
st_pgk      equ st_preq + 1     ;   the kind, back to, the page, the pages,
st_pfrom    equ st_pgk + 1       ;   opened by the arrival, the foot strip
st_pn       equ st_pfrom + 1    ;   saved, the band's side on the card and
st_pnn      equ st_pn + 1       ;   the page's, the form (1 narrow, 2 wide),
st_pin      equ st_pnn + 1      ;   st_pline's walk: paragraphs left, lines
st_fsvd     equ st_pin + 1      ;   left, a blank due
st_pside    equ st_fsvd + 1
st_pnew     equ st_pside + 1
st_pwide    equ st_pnew + 1
st_ipar     equ st_pwide + 1
st_iln      equ st_ipar + 1
st_ipb      equ st_iln + 1
st_pcells   equ st_ipb + 1      ; dw the view's cells, rows, the indent, the
st_prows    equ st_pcells + 2   ;   entry (MODELS), the option's label, the
st_pind     equ st_prows + 2    ;   next paragraph, the text, the line list
st_pent     equ st_pind + 2
st_iopt     equ st_pent + 2
st_inext    equ st_iopt + 2
st_itxt     equ st_inext + 2
st_ilp      equ st_itxt + 2
st_fa       equ st_ilp + 2      ; dw THE BOX: the face's asset, its x, y; the
st_fx       equ st_fa + 2       ;   box x, y, w, h; st_pring's inside
st_fy       equ st_fx + 2
st_bx0      equ st_fy + 2
st_by0      equ st_bx0 + 2
st_bw0      equ st_by0 + 2
st_bh0      equ st_bw0 + 2
st_fx0      equ st_bh0 + 2
st_fy0      equ st_fx0 + 2
st_fx1      equ st_fy0 + 2
st_fy1      equ st_fx1 + 2
st_plen     equ st_fy1 + 2      ; ST_PROWS: each text row's length on the card
st_gkeep    equ st_plen + ST_PROWS ; db st_geo's page chosen (until a new open)
st_live     equ st_gkeep + 1    ; db 1: st_dock brought the record up to the
                                ;   flight - st_hud's cells are the record's
st_jamt     equ st_live + 1     ; db THE STATION'S JUMP FUEL STOCK, lanes (19.18.10)
st_jrem     equ st_jamt + 1     ; db ...left: the run's lanes bought here taken off
st_fcu      equ st_jrem + 1     ; db REFUEL's page: the cursor's tank (0 JUMP, 1 SUB)
st_fja      equ st_fcu + 1      ; db ...the jump fuel chosen, units
st_fsa      equ st_fja + 1      ; db ...the subspace fuel chosen, units
st_irnd     equ st_fsa + 1      ; dw an instance's ROUNDS (st_item; RR_ABI 88)
st_frnd     equ st_irnd + 2     ; dw a fit's: the rounds it brings (0 bare)
st_thit     equ st_frnd + 2     ; db A SLOT'S THING (st_thing): its bare item,
st_thup     equ st_thit + 1     ; dw   its upgrades,
st_thrnd    equ st_thup + 2     ; dw   its rounds (a mount's rack and reserve)
st_tnode    equ st_thrnd + 2    ; db THE TALK (rrtalk.inc): the node, the
st_tspk     equ st_tnode + 1    ;   speaker and its id (one word), the
st_tsid     equ st_tspk + 1     ;   services NOT offered, the lines, the
st_tsvn     equ st_tsid + 1     ;   choices' first row and count, greyed,
st_tnl      equ st_tsvn + 1     ;   the typing's line, its cells shown, the
st_tcrow    equ st_tnl + 1      ;   chosen, out, Enter's skip, a reason in
st_tnch     equ st_tcrow + 1    ;   the foot, the attribute, an op
st_tgrey    equ st_tnch + 1
st_tcl      equ st_tgrey + 1
st_tcc      equ st_tcl + 1
st_tsel     equ st_tcc + 1
st_tdone    equ st_tsel + 1
st_tskip    equ st_tdone + 1
st_twhy     equ st_tskip + 1
st_tattr    equ st_twhy + 1
st_top      equ st_tattr + 1
st_tleft    equ st_top + 1      ; db a give's unit LEFT BEHIND (20.13.1)
st_tv0      equ st_tleft + 1    ; dw V0, V1, the column, the title, the first
st_tv1      equ st_tv0 + 2      ;   choice, cells shown, the tick now, at the
st_tx0      equ st_tv1 + 2      ;   node, the cells due
st_tttl     equ st_tx0 + 2
st_tch0     equ st_tttl + 2
st_tsh      equ st_tch0 + 2
st_tnow     equ st_tsh + 2
st_tt0      equ st_tnow + 2
st_ttg      equ st_tt0 + 2
st_tname    equ st_ttg + 2      ; 10: the speaker's name, NUL-ended
st_yard     equ st_tname + 10   ; db 1: a RECYCLING YARD (19.18.12)
st_tlin     equ st_yard + 1     ; ST_TLN x (db row, db length, dw the text)
st_jrow     equ st_tlin + 4 * ST_TLN ; STNC_SIZE: the class row with the run's jump
                                ;   tank (RR_JROW; bss, never the image: 7.4)
st_pit      equ st_jrow + 48    ; db THE DETAIL PANEL (rrstnpan.inc, 19.18.13):
st_pctx     equ st_pit + 1      ;   its item (bare), PX_*, the upgrades, the
st_pups     equ st_pctx + 1     ;   rounds, the slot; a FIT row's slot's thing
st_prnd     equ st_pups + 2     ;   and its upgrades; the icon wanted and the
st_psl      equ st_prnd + 2     ;   one on the card (0FFh none); a weapon's id
st_pnow     equ st_psl + 1      ;   and rack; a line's left half's cells; the
st_pnup     equ st_pnow + 1     ;   market's window; the engine record with
st_pic      equ st_pnup + 2     ;   its upgrades; a right half kept
st_picon    equ st_pic + 1
st_pwid     equ st_picon + 1
st_prack    equ st_pwid + 1
st_pll      equ st_prack + 1
st_mofs     equ st_pll + 2
st_wrec     equ st_mofs + 1
st_pdb      equ st_wrec + RRW_RECSZ
st_picb     equ st_pdb + 24     ; 16 x STN_ICC: the icon, out of TABLES
st_popu      equ st_picb + 16 * STN_ICC ; db THE POPUP (19.18.14): 1 up; its
st_xy       equ st_popu + 1      ;   rectangle (st_rxfer's: row, column, columns,
st_xc       equ st_xy + 2       ;   rows, buffer); its lines' cache; what it
st_xw       equ st_xc + 2       ;   covers on CGA (one page: 57 rows of the
st_xh       equ st_xw + 2       ;   right part's 24 columns, 2 bytes each)
st_xb       equ st_xh + 2
st_cpop     equ st_xb + 2
ST_PSVSZ    equ 58 * 24 * 2     ; (19.14.5: 58 rows, the detail's rule kept)
st_psv      equ st_cpop + STN_PANR * 41 * 2
st_sh1      equ st_psv + ST_PSVSZ ; db 1: a run's glyphs a pixel right (st_gsh)
st_gsb      equ st_sh1 + 1      ; 8: that glyph
st_sofs     equ st_gsb + 8      ; db OUTFIT's slots' window (19.14.5)
ST_BSS      equ st_sofs + 1 - rr_image_end
    RR_MODULE_END ST_BSS
