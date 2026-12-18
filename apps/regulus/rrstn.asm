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
; THE PAGES AND THE TALKS are STN's again (REGULUS-SPEC 19.13.4, RR_ABI 146;
; TLK in slot M5 from 117 to 145, 19.13.2): the tutorial, every conversation
; and its engine, INTEL's learn and the sites' words - the PAGES' STAGE of
; st_frame, run after the screens' stage in the same frame as the mode row
; ran TLK's FRAME after STN's, so every page, talk and hand-back keeps its
; frame. The two stages meet in STN's own bss (st_pgrq, st_pgb, st_tpg)
; where they met in the link.
;
; DS = this module throughout; ES the card or a shared segment as each
; routine says. The five rules (REGULUS-SPEC 3): no kernel call, nothing
; through CS, no banked segment.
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
        RR_VERB stx_jt          ; 6 RRV_STN_XJT (no row calls it: THE
                                ;   EXPORTS' jump table, RRC_LSTN - 12.7.13.1)
    RR_VERBS_END
%include "rrstnce.inc"          ; the station core's equates
%include "rrsurft.inc"          ; (28.12) the planets' classes (SF_RWORLD)
%define STN_HASWORDS            ; (the class records' outline words)
; THE TABLES the station core reads (THE FRONT of REGULUS-SPEC 19.13.3 until
; RR_ABI 146, laid at one offset in STN, TLK and STC; plain STN data now,
; 19.13.4): the core's own tables and words, the generated station tables
; (rrstn.inc's first part; STN_WORDS, its second, is after the code), the
; armoury's records, the derived ship's tables
%include "rrstncd.inc"          ; the core's own tables and words
%include "rrstn.inc"            ; the station's generated tables (their first part)
    ST_PNCHK
%include "rrarms.inc"           ; the armoury's records
%define RD_STOCK stn_stats      ; THE DERIVED SHIP (rrderive.inc, RR_ABI 72):
%define RD_WREC rrw_rec         ; the stock blocks are stn_stats, the upgrade
%define RD_UPFIT stn_upfit      ; stats stn_upfit
%include "rrdtab.inc"
%include "rrstnb.inc"           ; THE BSS CHAIN, off the image's end
%if FSS_SIZE != STN_STATSZ
 %error "rrstn: the stat block rrship derives is FLT's (FSS_SIZE)"
%endif
%if STNC_GUN + 1 != STNC_ALT
 %error "rrstn: the class's mounts are where st_fit reads them"
%endif

st_info:
    mov ax, ST_VER
st_self:
st_tick:
st_exit:
    clc
    retf
; st_spsv - AH = a service, AL its byte: RR_SVC, once (the spine's data
; segment pushed for it, popped by its RETF); the service's registers and
; flags come back as they are
st_spsv:
    ; STKBALANCE-OK: RRSV's entry returns with RETF 2, which drops the DS pushed for it (RR_SVC's shape)
    push word [rr_ctx + RRC_SDS]
    call far [rr_ctx + RRC_SVC]
    ret
st_init:
    mov bx, 'ST'
    mov ah, RRSV_TRACE
    call st_spsv
    mov byte [st_lmode], 0FFh   ; (no screen drawn yet: the bss is zeros)
    clc
    retf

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
    jne st_exit                 ; (CLC, RETF: .out's)
.m:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je st_exit
    inc word [st_rep]
    call st_esc ; ASKED TO OPEN (the link's RRSL_HOLD: SCR's
    mov al, [es:RRSL + RRSL_HOLD] ; I, H, a dock): a screen afresh, even
    and al, 7Fh                 ; if the last mode STN drew was this one -
    jz .na                      ; and 3, 4 the PAGES (st_pgask)
    mov [st_preq], al
    and byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW
    mov byte [st_lmode], 0FFh
.na:
    mov al, [G(RRG_GEN)]
    cmp bl, [st_lmode]
    jne .op1
    cmp al, [st_gen]
    je .k0
    cmp byte [st_scr], ST_PAGES ; (a new GEOMETRY under the pages - a door's
    jne .op1                    ; mode set: the pages' stage draws the page
    mov [st_gen], al            ; afresh, where it was; this stage's part is
    mov byte [st_fsvd], 0       ; the foot strip the new cockpit has and the
    mov byte [st_gkeep], 0      ; page on the glass chosen again)
    call st_geo
    call st_fsave
    mov byte [st_pgrq], RRPG_KEEP
    jmp .x
.op1:
    mov [st_lmode], bl
    mov [st_gen], al
    call st_esc ; (the foot answers a save made in THIS
    xor al, al                  ; screen, never one held from the flight:
    mov [es:RRSL + RRSL_NHOLD], al ; st_nsaid, 19.12.2)
    mov [st_nsd], al
    mov [st_tpg], al            ; (a screen afresh: any pages put away)
    mov [st_okeep], al          ; (and its selections the defaults, 19.18.3.1)
    mov [st_arm], al
    mov [st_gone], al
    mov [st_fsvd], al           ; (the foot strip on the card is the cockpit's)
    mov [st_gkeep], al          ; (and the page on the glass chosen afresh)
    mov [st_popu], al           ; (no popup up: 19.18.14)
    cmp bl, RRMO_STATION
    jne .s
    inc ax
.s:
    mov [st_scr], al
    xor ah, ah                  ; THE PAGES asked from the flight: the
    xchg ah, [st_preq]          ; link's RRSL_HOLD 3 the tutorial, 4 the talk,
    sub ah, 2                   ; or STATE's RRST_PGREQ (SCR's H, a hail's
    jbe .os                     ; talk: it outlives a door, the link does not)
    xor dl, dl                  ; (the link's 4: the backstory)
    jmp short .o0
.os:
    call st_ess
    xor ah, ah
    xchg ah, [es:RRST_PGREQ]
    or ah, ah
    jz .o1
    mov dl, RRPG_STATE          ; (2: the talk block's talk)
.o0:
    mov al, ah
    xor ah, ah
    call st_pgask               ; (the pages, back to the flight)
    jmp .x
.o1:
    call st_oprep
    call st_scr0                ; A STATION: the pages its run's ARRIVAL owes
    je .o2                      ; first (the intro step: the tutorial, the
    call st_intro               ; talk), the screen when they are done
    or al, al
    jz .o3
    mov ah, 2
    mov dl, RRPG_PIN
    call st_pgask
    jmp .x
.o3:
    call st_mbar                ; (24.10) docking refused below the bar, the
    jc .x                       ; fine to pay; else (24.6) a DOCK step's talk
    call st_mdock               ; before the menu
    jc .x
.o2:
    call st_odraw
.k0:
    cmp byte [st_scr], ST_PAGES ; THE PAGES ARE THE PAGES' STAGE'S: nothing
    jne .k1                     ; here reads a key or draws until it hands
    xor al, al                  ; them back (st_pgb, its last frame's)
    xchg al, [st_pgb]
    or al, al
    jz .x
    call st_pgback
.k1:
    mov byte [st_kany], 0
.k:
    cmp byte [st_scr], ST_PAGES ; (handed to the pages' stage by a key: the
    je .x                       ; rest of the queue is theirs, this frame's)
    mov ah, RRSV_KEY
    call st_spsv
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
.x:
; THE PAGES' STAGE (REGULUS-SPEC 19.13.4; TLK's FRAME in slot M5, RR_ABI
; 117-145): after the screens' in the same frame, as the mode row ran them -
; so a request (st_pgrq) is taken in the frame it is made, and a hand-back
; (st_pgb) is the screens' stage's NEXT frame, as it was
    xor al, al
    xchg al, [st_pgrq]
    or al, al
    jz .k0p
    mov byte [st_gkeep], 1      ; (the page on the glass the screens' chose:
    mov byte [st_fsvd], 1       ; st_geo keeps it; the foot strip saved)
    test al, RRPG_KEEP
    jz .new
    cmp byte [st_tpg], 0        ; A NEW GEOMETRY: the page held drawn afresh
    je .out
    mov al, [st_pgk]
    mov ah, [st_pfrom]
    call st_pgo0
    jmp short .k0p
.new:
    xor bx, bx                  ; THE PAGES ASKED: the pin
    test al, RRPG_PIN
    jz .p
    inc bx
.p:
    mov [st_pin], bl
    mov byte [st_gone], 0
    mov byte [st_nsd], 0
    mov ah, al                  ; AH = where they go back to
    shr ah, 1
    shr ah, 1
    and ah, 3
    mov dl, al
    and al, 3                   ; AL = PGK_*
    cmp al, PGK_TALK
    jne .o
    test dl, RRPG_STATE
    jz .bg
    call st_tstate              ; (STATE's talk block's talk)
    jmp short .o
.bg:
    call st_tbg                 ; (the run's backstory)
.o:
    call st_pgo
    mov byte [st_arm], 0        ; (23.19.13) THE FRAME THEY OPEN IN reads no
    jmp short .typ              ; key and arms nothing: a key pressed while
                                ; the page was being drawn - or under the
                                ; LOADING... and the dock before it - is
                                ; read next frame, unarmed, and dropped (a
                                ; playtester's skipped the tutorial's first)
.k0p:
    cmp byte [st_tpg], 0        ; THE KEYS, while the pages are theirs
    je .out
    mov byte [st_kany], 0
.kp:
    cmp byte [st_tpg], 0        ; (handed back by a key: the rest are the
    je .out                     ; screens' stage's, its next frame)
    mov ah, RRSV_KEY
    call st_spsv
    or ax, ax
    jz .kxp
    mov byte [st_kany], 1
    cmp byte [st_arm], 0        ; (pages opened by a key do not take that
    je .kp                      ; key's repeats: armed by a quiet frame)
    cmp ah, RRKY_HELP           ; F1 is H in every screen of ours (19.12.2:
    jne .h                      ; on a page, done)
    mov ah, RRKY_HELP_2
.h:
    call st_kpg
    jmp short .kp
.kxp:
    cmp byte [st_kany], 0
    jne .typ
    mov byte [st_arm], 1
.typ:
    call st_nsaid
    cmp byte [st_pgk], PGK_TALK ; A TALK: its typing, every frame
    jne .out
    call st_ttype
.out:
    clc
    retf

; st_pgask - THE PAGES ASKED (REGULUS-SPEC 19.13.4): AL = PGK_*, AH = where
; they go back to (0 the flight, 1 the hold, 2 the station), DL =
; RRPG_STATE, RRPG_PIN. The screens' part of an opening - the geometry, the
; page on the glass chosen and the cockpit's foot strip saved (st_fsave: put
; back at the close) - then the request (st_pgrq), which the pages' stage,
; the next of this frame, takes. The screens' stage draws and reads nothing
; until its hand-back (st_pgb, st_pgback). The save note's edge as this
; screen saw it is kept for its return (st_nsk: the pages' stage says a
; note of its own)
st_pgask:
    mov byte [st_scr], ST_PAGES
    call st_ask0
    push ax
    push dx
    call st_geo
    call st_fsave
    pop dx
    pop ax
    shl ah, 1
    shl ah, 1
    or al, ah
    or al, dl
    mov [st_pgrq], al
    mov al, [st_nsd]
    mov [st_nsk], al
    ret

; st_pgback - AL = the pages' hand-back (st_pgb): the pages done, back where
; they were opened from (st_close, st_open) - or a talk's DOCK: the foot
; strip the cockpit's again, the mode STATION on the station the talk wrote
; (RRSL_STN)
st_pgback:
    mov ah, [st_nsk]            ; (the save note's edge as this screen saw it)
    mov [st_nsd], ah
    cmp al, RRPGB_DOCK
    je .dock
    sub al, RRPGB_FLIGHT
    jnz .b
    mov [st_scr], al            ; (the flight's: no LEAVE)
    jmp st_close
.b:
    dec ax
    mov [st_scr], al
    or byte [st_okeep], 2       ; (19.18.3.1: the screen's selections kept)
    jmp st_open
.dock:
    call st_esc
    mov byte [es:RRSL + RRSL_HOLD], 2
    call st_fback               ; (the foot strip the cockpit's again)
    mov byte [st_gone], 1
    mov ax, (RRSV_MODEREQ << 8) | RRMO_STATION
    jmp st_spsv

; st_intro - a STATION opened in a run: AL = the pages its arrival still
; owes (the RUN block's intro step: 1 the tutorial, 2 the talk; else 0)
st_intro:
    xor al, al
    call st_erun
    jz .x
    mov al, [es:RRST_RUN + RRRN_INTRO]
    cmp al, PGK_TALK
    jbe .x
    xor al, al
.x:
    ret

; st_mboard - (24.9) MISSIONS: topic HAILS' BOARD talk, the station
; speaking, as a hail's talk opens (the talk block, RRPG_STATE), back to the
; station when it ends. .op: AL = the node, AH = the speaker, DX = {0}, CH =
; the way back (st_pgask's AH)
st_mboard:
    mov ax, RRTK_BOARD | RRTS_STN << 8
.o2:
    xor dx, dx
    mov ch, 2
.op:
    call st_ess
    mov [es:RRST_TALK + RRTB_NODE], ax
    mov al, [st_spoi]
    mov [es:RRST_TALK + RRTB_SID], al
    mov [es:RRST_TALK + RRTB_V0], dx
    xor ax, ax
    mov [es:RRST_TALK + RRTB_OUT], al
    mov [es:RRST_TALK + RRTB_V1], ax
    mov al, PGK_TALK
    mov ah, ch
    mov dl, RRPG_STATE
    jmp st_pgask

; st_mback - (28.11.3, 28.11.11) B at the station menu, by st_kbh's answer at
; the open ([st_kbhv]): ASK AROUND while the node's back rooms are not known
; (RRIN_BACK clear) - the talk's ASK node; known, THE BACK ROOM when the
; station has one and it is not lying low - one of its three GREETs by the
; station's hash, mix(seed, poi + 1) >> 8 mod 3 - else the foot says why
; (BACK ROOM: LYING LOW, NO BACK ROOM). Speaker RRTS_BACK, the way back the
; station
st_mback:
    mov al, [st_kbhv]
    or al, al
    jz .x
    mov bl, [st_sfac]
    and bx, 7
    mov ah, [rrtk_fbak + bx]
    mov [st_kgo], ah
    cmp al, 2
    jb .op                      ; (not known: ASK AROUND)
    ja .no
    call st_ess
    mov al, [st_spoi]           ; a GREET by the hash
    xor ah, ah
    inc ax
    mov dx, 40503
    mul dx
    xor ax, [es:RRST_SYS + 10]
    mov cx, 3
.h:
    mov dx, 25173
    mul dx
    add ax, 13849
    loop .h
    mov al, ah
    xor ah, ah
    mov cl, 3
    div cl
    add ah, RRTK_BGREET
    add [st_kgo], ah
.op:
    mov al, [st_kgo]
    mov ah, RRTS_BACK
    jmp st_mboard.o2            ; (DX 0, CH 2: its own)
.no:
    push ax
    mov di, st_s_tlrn           ; why not: BACK ROOM: LYING LOW / NO BACK ROOM
    mov si, st_s_kbr
    call st_tsword.cp
    pop ax
    mov si, st_s_klow
    cmp al, 3
    je .w
    mov si, st_s_knone
.w:
    call st_tsword.cp
    mov byte [di], 0
    mov byte [st_dnote], 1
    jmp st_foot
.x:
    ret

; st_mbar - (24.10, M4R) DOCKING REFUSED: a station in a run (not the
; tanker) whose faction (1..6) stands at MS_REPBAR or under opens HAILS'
; BARRED talk in place of the menu, {0} the FINE (MS_FINE x (tier + 1)),
; the way back the FLIGHT (a refusal launches; the talk's UNBAR turns it to the
; station) -> CF=1 asked. Clobbers all but DS
st_mbar:
    call st_tnk0
    jne .no
    call st_erun
    jz .no
    mov bl, [st_sfac]
    xor bh, bh
    dec bx
    cmp bx, 6
    jae .no
    cmp byte [es:RRST_RUN + RRRN_STAND + bx], MS_REPBAR
    jg .no
    mov al, [st_tier]
    cbw
    inc ax
    mov dx, MS_FINE
    mul dx
    xchg ax, dx
    mov ax, RRTK_BARRED | RRTS_STN << 8
    xor ch, ch
    call st_mboard.op
    stc
    ret
.no:
    clc
    ret

; st_mdock - (24.6 DOCK, decision 5) A STATION'S DOCK in a run: the first
; log entry, in slot order, whose step is a DOCK (RESOLVED) on this node at
; this POI or 0FFh (any station of the node), not FIRED this visit (24.6,
; 2026-12-13: [st_mfr]) - FIRED, RRSL_MSN its slot + 1,
; its talk asked (node 0FFh: st_tmopen takes the step's own talk and
; chunk) -> CF=1 asked. Clobbers all but DS
st_mdock:
    call st_tnk0
    jne .no
    call st_erun
    jz .no
    call ms_ram
    jc .no
    xor ax, ax
.l:
    call ms_ent
    cmp byte [es:bx + ML_SET], 0
    je .n
    mov ah, [st_mfr]            ; RESOLVED, and (2026-12-13) not FIRED -
    xor ah, MLS_RES | MLS_FIRED ; shown once a visit: NOT YET's `dock` and
    and ah, [es:bx + ML_STATE]  ; any END come back to the menu - unless
    cmp ah, MLS_RES             ; the dock is FRESH (st_tdock's st_mfr
    jne .n                      ; MLS_FIRED: a FIRED of a visit before)
    mov ah, [es:RRST_RUN + RRRN_NODE]
    cmp [es:bx + ML_TNODE], ah
    jne .n
    mov ah, [es:bx + ML_TPOI]
    cmp ah, 0FFh
    je .k
    cmp ah, [st_spoi]
    jne .n
.k:
    push ax
    call st_tmld                ; (its header, its step: ms_hdr, ms_stp)
    pop ax
    jc .n
    cmp byte [ms_stp + MS_KIND], MS_DOCK
    je .y
.n:
    inc ax
    cmp al, ML_N
    jb .l
.no:
    clc
    ret
.y:
    mov byte [st_mfr], 0        ; (the visit's desk talk opened)
    or byte [es:bx + ML_STATE], MLS_FIRED
    inc ax
    push es
    call st_esc
    mov [es:RRSL + RRSL_MSN], al
    pop es
    mov ax, RRTK_END | (RRTS_STN | RRTS_ENC) << 8
    call st_mboard.o2
    stc
    ret

; st_fsave - the foot strip saved, once an opening (st_fsvd; st_close
; clears it as it puts the strip back)
st_fsave:
    cmp byte [st_fsvd], 0
    jne .x
    mov byte [st_fsvd], 1
    xor al, al
    jmp st_fxfer
.x:
    ret

; st_trstk - (REGULUS-SPEC 28.14) THE TRADE GOODS: docked at one of the
; record's first three stations with a MARKET (not the tanker), SCR's engine
; (tr_xmkt, through RRC_LSCR) fills st_tr at the station's level; then the
; stock's goods are the trade goods with stock left, in the market's order,
; before its weapons and utilities (rrship.with_trade). Clobbers AX BX CX DX
; SI DI ES
st_trstk:
    mov byte [st_trok], 0
    call st_scr0
    jne .zs2
.zj2: jmp st_ess
.zs2:
    cmp byte [st_spoi], STN_NNOPOI
    je .zj2
    call st_tnk0
    jne .zj2
    test byte [st_rsvc], RRSS_MARKET
    jnz .x
    call st_tpoi
    mov bx, [st_lvl]
    mov di, st_tr
    xor si, si                  ; (row 0)
    call st_trcall
    mov si, st_tr               ; (a role anywhere: one of the three)
    mov cx, STN_NTRG
    xor al, al
.r:
    or al, [si]
    add si, 8
    loop .r
    or al, al
    jz .x
    mov byte [st_trok], 1
.d:
    cmp byte [st_stkn], 0       ; the trade goods the stock led with out
    je .i
    mov al, [st_stk]
    call st_trgi
    jc .i
    mov si, st_stk + 1
    mov di, st_stk
    mov cx, STN_NSTOCKN - 1
    push ds
    pop es
    cld
    rep movsb
    dec byte [st_stkn]
    jmp short .d
.i:
    mov bx, STN_NTRG            ; ...and those with stock left in, last
.g:                             ; first
    dec bx
    js .x
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    cmp byte [st_tr + si + 1], 0
    je .g
    mov si, st_stk + STN_NSTOCKN - 2
    mov di, st_stk + STN_NSTOCKN - 1
    mov cx, STN_NSTOCKN - 1
    push ds
    pop es
    std
    rep movsb
    cld
    mov al, [stn_trg + bx]
    mov [st_stk], al
    inc byte [st_stkn]
    jmp short .g
.x:
    jmp st_ess

; st_trcall - SCR's engine's row SI / TR_ROW (0 tr_xmkt, 1 tr_xdeal, 2
; tr_xsale: rrtrade.inc), far through RRC_LSCR, ES = STATE. Keeps BP
st_trcall:
    push ax
    push dx                     ; (28.11: row 3's DL)
    mov ax, si
    mov si, STN_NTRROW
    mul si
    pop dx
    add ax, [rr_ctx + RRC_LSCR]
    mov [st_trfp], ax
    mov ax, [rr_ctx + RRC_LSCR + 2]
    mov [st_trfp + 2], ax
    pop ax
    push bp
    push es
    call st_ess
    call far [st_trfp]
    pop es
    pop bp
    ret

; st_tpoi - -> AL the record's POI for SCR's engine: a settled planet's |
; 80h (28.12.3: its SURFACE MARKET). Keeps all but AL
st_tpoi:
    mov al, [st_spoi]
    call st_surf0
    je .x
    or al, 80h
.x:
    ret

; st_trgi - AL = an item -> CF=0 BX its index among the trade goods (st_tr's
; record: SI = BX x 8), CF=1 none (or st_tr not the station's). Keeps the
; rest
st_trgi:
    cmp byte [st_trok], 0
    je .n
    xor bx, bx
.l:
    cmp al, [stn_trg + bx]
    je .y
    inc bx
    cmp bx, STN_NTRG
    jb .l
.n:
    stc
    ret
.y:
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    clc
    ret

; st_trdeal - (28.5) a deal's record: AL = the trade good bought or sold, CX
; units (+ sold, - bought) -> tr_xdeal, then st_tr and the stock made again
; (rrship.here_deal). Not a trade good: nothing. Clobbers AX BX CX DX SI DI
st_trdeal:
    call st_trgi
    jc st_mclamp.x
    mov ah, bl
    call st_tpoi
    mov si, 1
    call st_trcall
    call st_trstk               ; (and on into st_mclamp)

; st_mclamp - BUY's row held to the stock's rows (the list shorter: the
; cursor on its last; none, row 0). Clobbers AL
st_mclamp:
    mov al, [st_mcur]
    cmp al, [st_stkn]
    jb .x
    mov al, [st_stkn]
    dec al
    jns .c
    xor al, al
.c:
    mov [st_mcur], al
.x:
    ret

; st_open - the screen entered: the run read, the state set, ALL of it drawn
; on page 0 and copied to page 1
st_oprep:
    call st_geo
    mov byte [st_half], 0
    call st_th8
    call st_run
    call st_srec                ; THE STATION RECORD (19.18), or the flight's
    call st_slots               ; (the slots: PARTS', OUTFIT's)
    mov byte [st_live], 0
    call st_scr0
    je .ns
    call st_dock                ; DOCKED: the record brought up to the flight
    call st_kbh                 ; (28.11.3) the back room's state, for B
.ns:
    ret
st_open:
    call st_oprep               ; (and on into st_odraw)
st_odraw:
    xor ax, ax
    mov [st_fcur], al
    mov [st_orow0], ax
    mov [st_ask], al
    mov [st_foc], al
    cmp byte [st_okeep], 3      ; (19.18.3.1) BACK FROM THE PAGES to the
    je .keep                    ; screen drawn before them: its selections
    mov [st_tab], al            ; kept; else (a mode's entry) the defaults
    mov [st_pcur], al
    mov [st_mcur], al
    mov [st_fcu], al
    mov byte [st_sel], 1        ; (the station: SELL, the first live entry)
    call st_first
    mov [st_cur], al
    xor al, al
    jmp short .pg
.keep:
    mov al, [st_pcur]           ; (each held to what exists now)
    cmp al, [st_nsl]
    jb .kp
    mov byte [st_pcur], 0
.kp:
    mov al, [st_cur]
    call st_inmask
    jc .kc
    call st_first
    mov [st_cur], al
.kc:
    xor al, al                  ; (the station: the hold's grid; the hold:
    call st_scr0                ; its tab's page)
    jne .pg
    mov al, [st_tab]
.pg:
    mov [st_pg], al
    mov byte [st_okeep], 1
    mov ax, 0FFFFh              ; (19.18.15: a selection's quantity at its
    mov [st_qty], ax            ; start, 0FFFFh: REARM's and SELL's MAX)
    mov di, st_cfoot            ; every row's cache: nothing shown - the
    mov cx, 20                  ; foot, then the rest (one bss since
    call st_ffw                 ; REGULUS-SPEC 19.13.4)
    mov di, st_cpan
    mov cx, ST_CACHE / 2 - 20
    rep stosw
    call st_fsave               ; THE FOOT STRIP's pixels saved, to put back
                                ; at the close (the cockpit's own: CKPT)
    call st_rules
    call st_title
    call st_panel
    call st_right
    call st_detail
    call st_foot                ; (a CALL: tests/regulushold.py's STNPROF
    ret                         ; times the open by the offsets after these)

; st_close - back to the flight, with NO MODE SET (the rows are CKPT: the
; cockpit stands): the link's RRSLH_VIEW tells R3D to make its view afresh
; (r3_draw, whatever the packet: a paged card's two views black and drawn
; whole, REGULUS-SPEC 19.14.3); on a card of
; one page R3D composes and copies only what it draws, so the view is put
; black here first (st_vclear)
st_close:
    call st_scr0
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
    call st_esc
    or byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW
    mov ax, (RRSV_MODEREQ << 8) | RRMO_SYSTEM
    jmp st_spsv

; st_fback - the foot strip as the cockpit had it, both pages (st_close's,
; a talk's DOCK)
st_fback:
    mov byte [st_fsvd], 0
    mov al, 1                   ; the foot strip as the cockpit had it
    call st_fxfer
    call st_lyb                 ; (page 1 too)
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
; (st_spoi + 1); and (20.16) at a FRESH dock - the DOCK byte 0 before it -
; the talks' lasting costs settled (st_tdock: the jam cleared, a debt
; collected). Clobbers AX BX CX DX SI DI ES
st_dock:
    call st_erun
    jz st_fback.f
    cmp byte [es:RRST_RUN + RRRN_SHIP + RRSH_SET], 1
    jne .d
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    cmp al, [es:RRST_SCEN + RRSN_PLAYER]
    jne .d
    push es                     ; THE RECORD AHEAD (RRSL_REFIT at the dock:
    call st_esc ; NEW RUN's set-up, sh_nset - its perks'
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
    call st_dockq               ; (20.16) A FRESH DOCK: the jam
    jne .d1                     ; cleared, a debt collected (st_tdock)
    call st_tdock
.d1:
    call st_knote               ; (28.11.6, 28.12.6) the landing's, the scan's
    mov al, [st_spoi]
    inc al                      ; (0FFh, no station: 0)
    mov [es:RRST_RUN + RRRN_DOCK], al
    jz .x
    dec ax                      ; DOCKED is GREETED (REGULUS-SPEC 20.7): a
    mov ah, al                  ; station you have docked at - NEW RUN's
    call st_nodeal              ; home, a CONTINUE's - hails no more
    call sr_make
    or byte [es:di], RRFS_GREET
.x:
    ret

; st_knote - (28.11.6, 28.12.6) THE DOCK'S NOTE, unless a DEBT's is up
; (st_tdock's): a settlement LANDED: <NAME>; a docking scan that found
; nothing HOLD SCANNED: CLEAN (SCR's RRSQ_SCAN) - the link's RRSL_SREQ
; taken. ES = STATE, kept
st_knote:
    push es
    call st_esc
    xor al, al
    xchg al, [es:RRSL + RRSL_SREQ]
    pop es
    cmp byte [st_dnote], 0
    jne .x
    mov di, st_s_tlrn
    mov si, st_s_kland
    call st_surf0
    jne .l
    test al, RRSQ_SCAN
    jz .x
    mov si, st_s_kscn
    call st_tsword.cp
    jmp short .n
.l:
    call st_tsword.cp
    mov si, st_sname + 1
    call st_tsword.cp
.n:
    mov byte [di], 0
    mov byte [st_dnote], 1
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
    call st_esc
    xor al, al
    xchg al, [es:RRSL + RRSL_REFIT]
    or al, al
    jz .ln
    call st_pstat               ; (AL = the record's putil)
    call st_esc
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
    cmp al, STN_NNOPOI          ; (28.12.5: LIFT OFF - the flight beside the
    je .nl                      ; planet, as it was, no launch)
    call st_surf0
    jne .nl
    inc ax
    call st_esc
    mov [es:RRSL + RRSL_LAUNCH], al
.nl:
    call st_tnk0                ; (F2) the tanker's dock: the link's
    je .nt                      ; station back to the first
    call st_esc
    mov byte [es:RRSL + RRSL_STN], 0
.nt:
    call st_erun
    jz .x
    mov byte [es:RRST_RUN + RRRN_DOCK], 0
    call st_esc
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
    call st_lyb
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
    call st_bsol.nx             ; (DI a row on)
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
    call st_snd
.r:
    push di
    mov cx, dx
    rep stosw
    pop di
    call st_bsol.nx             ; (DI a row on)
    dec bp
    jnz .r
    ret

; =============================================================================
; THE KEYS
; =============================================================================
; st_key - AX = a key (int 16h's)
st_key:
    mov byte [st_dnote], 0      ; (20.16.3: the dock's note goes)
    cmp ah, RRKY_HELP           ; F1 is H in every screen of ours (19.12.2:
    jne .h                      ; the tutorial; on a page, done)
    mov ah, RRKY_HELP_2
.h:
    cmp byte [st_popu], 0        ; (19.18.14) THE POPUP up: any key takes it
    je .q1                      ; away; Esc does nothing else, Enter SELLS
    call st_scr0                ; (19.18.15) - but on SELL's grid LEFT and
    je .q2                      ; RIGHT are the sale's QUANTITY, and the
    push ax                     ; popup stays
    call st_arrow
    mov dl, al
    pop ax
    cmp dl, 'l'
    je .qk
    cmp dl, 'r'
    je .qk
.q2:
    push ax                     ; on the station's SELL grid (19.12.2: the
    call st_popclose            ; popup is its INFO) and is the close
    pop ax                      ; on the inventory's tabs
    cmp al, 13
    jne .q0
    call st_scr0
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
    call st_scr0                ; opens it in st_kstn)
    jne .n1
    jmp st_popopen
.n1:
    call st_scr0
    je st_kinv
    jmp st_kstn
.qk:
    xchg ax, dx                 ; (AL: 'l' or 'r')
    mov dx, 1
    call st_qkey
    call st_detail              ; SELL q NAME tCR, and NEW (19.18.15)
    mov al, ST_PNEW
    jmp st_pline1
.k:
    ret

; st_qkey - AL = 'l' or 'r', DX = a step: THE QUANTITY (REGULUS-SPEC
; 19.18.15, rrship.qty_key) a step down, not under 1, or up - the next
; draw's st_qclamp holds it to the trade's MAX
st_qkey:
    mov bx, [st_qty]
    cmp al, 'r'
    je .up
    sub bx, dx
    ja .w
    mov bx, 1
    jmp short .w
.up:
    add bx, dx
    jnc .w
    mov bx, 0FFFFh
.w:
    mov [st_qty], bx
    ret

; st_qclamp - AX = a trade's MAX -> AX = [st_qty] held in 1..MAX and kept
; (0FFFFh, REARM's start: the MAX); 0 for a MAX of 0 (rrship.qty_clamp).
; Keeps every other register
st_qclamp:
    or ax, ax
    jz .x
    cmp ax, [st_qty]
    jbe .s
    mov ax, [st_qty]
    or ax, ax
    jnz .s
    inc ax
.s:
    mov [st_qty], ax
.x:
    ret

; the inventory's keys: arrows, E, Tab, I and Esc
st_kinv:
    cmp al, 27
    je .cl
    cmp ah, RRKY_HIDE           ; (28.11.10) H, the HOLD tab, a PRIESTHOLE
    jne .nw                     ; flying: THE SWAP with the hidden cell
    call st_tab0
    jne .nw
    call st_kswap
    jc .zs3
.zj3: ret
.cl:
    jmp st_close
.zs3:
.nw:
    cmp ah, RRKY_HELP_2          ; H (F1): the tutorial, back to the hold
    jne .nh
    mov ax, 1 << 8 | PGK_HELP
    xor dl, dl
    jmp st_pgask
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
    jmp st_foot
.nt:
    call st_tab0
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
    jmp st_detail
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
.x:
    ret

; st_kswap - (28.11.10) THE SWAP: the cursor's cell and the hidden cell
; exchange contents, whole (either may be empty; the hidden cell itself,
; or a breached one, does nothing) - the two cells and the detail line
; drawn again. CF=1 no PRIESTHOLE flies (H is the tutorial's). Mass is
; unchanged: no RRSL_PSTAT
st_kswap:
    call st_thce
    cmp al, 0FFh
    stc
    je .x
    mov ah, [st_cur]
    cmp al, ah
    je .ok
    mov bl, al
    call st_brk
    jc .ok
    mov bl, ah
    call st_brk
    jc .ok
    push ax
    xor bh, bh
    mov bl, al
    shl bx, 1
    mov si, bx
    mov bl, ah
    shl bx, 1
    mov dx, [es:RRST_RUN + RRRN_HOLD + bx]
    xchg dx, [es:RRST_RUN + RRRN_HOLD + si]
    mov [es:RRST_RUN + RRRN_HOLD + bx], dx
    pop ax
    call st_cell                ; (AL the hidden cell)
    call st_cellc
    call st_detail
.ok:
    clc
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
    jmp st_detail
.go:
    call st_ask0
    call st_cellget
    sub al, MS_IMSN0
    cmp al, ML_N
    jb .msn
    jmp st_eject
.no:
    call st_ask0
    jmp st_detail
.msn:
    call st_ess ; (REGULUS-SPEC 24.7) A MISSION'S CRATE:
    mov ah, al                  ; the mission CANCELLED - every crate of its
    add ah, MS_IMSN0            ; slot destroyed (no pod), each cell put,
    push ax                     ; the slot freed (ms_end)
    xor cx, cx
.s:
    mov bx, cx
    shl bx, 1
    cmp [es:RRST_RUN + RRRN_HOLD + bx], ah
    jne .sn
    call st_hclr
    push ax
    push cx
    mov al, cl
    call st_cell
    call st_ess
    pop cx
    pop ax
.sn:
    inc cx
    cmp cx, 32
    jb .s
    pop ax
    mov ah, MSX_CANCEL
    call ms_end
    call st_pstat
    call st_title
st_p678d:                       ; the panel's SPD, TRN, CGO, then the detail
    mov al, 6
    call st_pline1
    mov al, 7
    call st_pline1
    mov al, 8
    call st_pline1
    jmp st_detail

; st_move - AL = an arrow: the cursor to the next cell that way (rrship
; inv_step); the two cells and the detail line redrawn
st_move:
    mov ah, [st_cur]
    call st_step
    cmp al, [st_cur]
    je .x
    xchg al, [st_cur]
    call st_cell                ; the old cell, plain
    call st_cellc               ; the new, the cursor's
    mov word [st_qty], 0FFFFh   ; (19.18.15: a new stack, its MAX - the whole
                                ; stack; st_qclamp holds it)
    call st_detail
    call st_scr0
    je .x
    mov al, ST_PNEW                 ; (SELL: NEW is the sale's)
    jmp st_pline1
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
    mov bl, [st_foc]
    cmp bl, FOC_FUEL
    jne .kf
    jmp st_kfuel
.kf:
    cmp bl, FOC_MKT
    jne .k1
    jmp st_kmkt
.k1:
    cmp bl, FOC_SLOT
    jb .k0
    jmp st_kout
.k0:
    or bl, bl
    jz .menu
    cmp al, 27                  ; the cells: Esc back to the menu
    jne .c1
    mov byte [st_foc], 0
    call st_cellc
    jmp .redo
.c1:
    cmp al, 0Dh                 ; Enter: the item's POPUP, whose own Enter
    jne .c2                     ; sells (st_key; 19.12.2) - or, with none
    call st_popopen             ; to show, the sale at once
    cmp byte [st_popu], 0
    jne st_first.x
    jmp st_sell
.c2:
    call st_arrow
    or al, al
    jz st_first.x
    jmp st_move
.menu:
    mov bl, PGK_HELP            ; H (F1) the tutorial (the pages, back to
    cmp ah, RRKY_HELP_2         ; the station). T, the run's backstory
    je .pg                      ; again, is gone (the owner, 2026-12-15:
                                ; the intro talk is not one to go back to)
    cmp ah, RRKY_BACK          ; (28.11.11) B: ASK AROUND / THE BACK ROOM
    jne .np
    jmp st_mback
.pg:
    mov al, bl
    mov ah, 2
    xor dl, dl
    jmp st_pgask
.np:
    cmp al, 27
    je .leave
    cmp al, 0Dh
    je .ent
    call st_arrow
    mov ah, [st_sel]
    cmp al, 'u'
    jne .d
    or ah, ah
    jz .zj4
    dec ah
    jmp short .mv
.d:
    cmp al, 'd'
    jne .lr
    cmp ah, ST_MLAST
    jb .zs4
.zj4: ret
.zs4:
    inc ah
.mv:
    mov word [st_qty], 0FFFFh   ; (19.18.15: REARM's quantity starts ALL)
    mov al, ah
    xchg al, [st_sel]
    call st_pline1              ; the old entry plain, the new selected,
    mov al, [st_sel]            ; NEW and the detail line
    call st_pline1
.redo:
    mov al, ST_PNEW
    call st_pline1
    call st_detail
    jmp st_foot
.lr:                            ; (19.18.15) LEFT, RIGHT on a live REARM: its
    cmp ah, M_REARM             ; QUANTITY a tenth of its MAX (rounded up)
    jne .zj4                      ; down or up
    or al, al
    jz .zj4
    push ax
    mov al, ah
    call st_ent                 ; ([st_qmax], [st_qty] held to it)
    mov ax, [st_qmax]
    add ax, 9
    xor dx, dx
    mov cx, 10
    div cx
    xchg ax, dx
    pop ax
    call st_eok0
    je .zj4
    call st_qkey
    jmp short .redo
.ent:
    mov al, [st_sel]            ; (greyed: its fact is the detail line, and
    call st_ent                 ; Enter does nothing)
    call st_eok0
    je .zj4
    mov al, [st_sel]
    cmp al, M_REARM             ; (19.18.15: REARM buys its quantity; SELL's
    je .e3                      ; starts at its MAX, 0FFFFh - the whole
    mov word [st_qty], 0FFFFh   ; stack - and BUY's at 1)
    cmp al, M_SELL              ; SELL: the cells (the hold drawn again if
    jne .e1                     ; OUTFIT's page is up)
    cmp byte [st_pg], PG_GRID
    je .e0
    mov byte [st_pg], PG_GRID
    call st_right
.e0:
    mov byte [st_foc], 1
    call st_cellc
    jmp short .redo
.e1:
    cmp al, M_BUY               ; BUY: the market's page and its cursor
    jne .e5
    mov byte [st_pg], PG_MARKET
    mov byte [st_foc], FOC_MKT
    call st_mclamp              ; (the row it was left on, 19.18.3.1, and a
    mov word [st_qty], 1        ; quantity of 1)
    call st_right
    jmp st_orows
.e5:
    cmp al, M_OUTFIT            ; OUTFIT: its page, the slots' focus
    jne .e2
    mov byte [st_pg], PG_OUTFIT
    mov byte [st_foc], FOC_SLOT ; (the slot it was left on, 19.18.3.1)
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
    jne .e7                     ; filled, the cursor on JUMP - on SUB at the
    mov byte [st_pg], PG_FUEL   ; tanker (17.8.2: it sells no jump fuel;
    mov byte [st_foc], FOC_FUEL ; st_tnk 0FFh)
    call st_tnk0                ; (the tank it was left on, 19.18.3.1)
    je .e8
    mov byte [st_fcu], 1
.e8:
    call st_ffill
    call st_right
    jmp st_orows
.e7:
    cmp al, M_MISSIONS          ; MISSIONS: the board, a talk (24.9)
    je st_mboard
    cmp al, M_LEAVE
    jne .x
.leave:
    jmp st_close
.x:
    ret

; =============================================================================
; THE RUN BLOCK'S FIELDS (STATE: RRST_RUN's head, RRST_RUN3's v3 fields)
; =============================================================================

; st_run - the class's record and mask, its outline's place in this form
st_run:
    call st_ess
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
    call st_pnmaskf             ; THE HOLD'S CELLS (19.4.1: a PANNIER's too)
    mov si, [st_cls]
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
    call st_lyb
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
    jmp st_cellat               ; (the core's, rrstnc.inc)

st_iflags:                      ; BL = an item -> AL = its flags
    call st_item
    mov al, [si + 15]
    ret

; st_fit - the fitted ship and its load (rrship.fit_view, load_pcts) into
; st_f*: mass, plant, armour, shield, drive, the mounts' kinds; the cargo;
; SPD and TRN as a percentage of unladen
st_fit:
    call st_clssi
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
    call st_ess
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
    cmp al, [st_fdrv]           ; (12.7.5.5, the owner 2026-12-18: the
    jae .pn                     ; QUICKER of the part's and the class's)
    mov [st_fdrv], al
.pn:
    inc bx
    cmp bx, 6
    jb .p
    call st_clssi               ; THE SHIELD's and the PLANT's upgrades
    mov ax, [si + STNC_ENERGY]  ; (rrship.fitted, plan 11.2): CAPACITY
    mov [st_fen], ax            ; +RD_CAPSTEP a grade; OUTPUT + g (the minimum
    mov bx, RRSH_UPG + 4        ; step, 12.7.5.1); STORE energy x (8 + 2g) / 8
.u:
    mov al, [es:SHIP + bx]
    mov ah, 12                  ; (12.7.5.3: the SHIELD's caps, then the
    cmp bx, RRSH_UPG + 6        ; PLANT's)
    jb .uc
    mov ah, 14
.uc:
    call st_uclean
    mov cl, al
    and cl, 0Fh
    call st_hi4
    cmp bx, RRSH_UPG + 6
    jae .pl
    cmp al, 1
    jne .un
    mov al, RD_CAPSTEP
    mul cl
    add [st_fshd], ax
    jmp short .un
.pl:
    cmp al, 1
    jne .st
    xor ch, ch
    add [st_fplant], cx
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
    call st_itema
    pop bx
    mov al, [si + 13]
    mul ah
    add dx, ax
.hn:
    inc bx
    inc bx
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
    call st_clssi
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

; st_panel - every line
st_panel:
    xor al, al
.l:
    push ax
    call st_pline1
    pop ax
    inc al
    call st_lyb
    cmp al, [bx + LT_PN]
    jb .l
    ret

; st_pline1 - AL = a panel line: made and put through its cache
st_pline1:
    push ax
    call st_lyb
    mov cx, [bx + LT_PW]
    call st_tclrv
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
    cmp bl, ST_PNL * 2
    jae .put
    mov si, st_fl
    call st_scr0
    je .fl
    mov si, st_sl
.fl:
    call [si + bx]
.put:
    call st_compose
    pop ax
    xor ah, ah
    call st_lyb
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
    call st_lyb
    add ax, [bx + LT_Y0]
    mov bx, ax
    xor ax, ax
    mov byte [st_sh1], 1        ; (19.14.5: a pixel in from the view's
    call st_tput                ; left frame)
    mov byte [st_sh1], 0
    ret

; st_compose - [st_lab] and [st_val] into st_tb/st_ta, the panel's width
st_compose:
    call st_lyb
    mov cx, [bx + LT_PW]
    mov si, [st_lab]
    xor di, di
    mov al, [st_latt]
    call st_tat
    cmp byte [st_lalg], 0
    jne .v
    mov si, [st_val]
    push cx
    call st_slen
    mov ax, cx
    pop cx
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
        dw st_f7, st_f4, st_f5, st_f15, st_f16, st_f17, st_f14
st_f16:                         ; (20.16.1) TRK ON while a tracker is on
    call st_ess
    test byte [es:RRST_RUN + RRRN_TALKX], RRTX_TRACK
    jz st_compose.x
    mov word [st_lab], st_s_trk
    mov word [st_val], st_s_on
    mov byte [st_vat], AT_WARN
    ret
st_f17:                         ; (20.16.2) JAM and the first jammed slot's
    call st_ess                 ; utility: its label (lo), its name
    mov al, [es:RRST_RUN + RRRN_TALKX]  ; (Hercules)
    and al, RRTX_JAM
    jz st_compose.x
    xor si, si
    test al, RRTX_JAM0
    jnz .s
    inc si
.s:
    call st_tuid
    dec al                      ; (none flown - a hostile save's bits: blank)
    cmp al, RD_NU - 1
    jae st_compose.x
    add al, RRTK_UITEM + 1
    call st_itema
    mov word [st_lab], st_s_jam
    mov byte [st_vat], AT_WARN
    call st_dclr
    call st_ishrc               ; (keeps SI)
    mov cx, 10
    je .n
    add si, 10
    mov cx, 3
.n:
    call st_dcatn
    jmp st_mword.v
st_s_trk:   db 'TRK', 0
st_s_jam:   db 'JAM', 0
st_f15:                         ; FLR n (the flares)
    mov word [st_lab], st_s_flr
    call st_ess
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
    call st_dclr
    call st_dsec
    jmp st_dbv
st_s_fix:   db 'FIX', 0
st_s_drv:   db 'DRV', 0
st_s_dj:    db '  J ', 0
st_s_dk:    db '  K ', 0
st_s_dfit:  db 'FITTED AT A STATION', 0
st_s_on equ st_s_dfit + 17 ; (size pass 3: its tail)
st_s_stn equ st_s_dfit + 11 ; (size pass 3: its tail)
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
    call st_ess ; the block's routing (FLT's: P in flight)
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
    call st_lyb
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
    call st_ess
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
    jmp st_vcpy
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
    call st_scpy                ; (DI past its NUL)
    mov word [di - 1], '%'
    jmp st_vvb
st_f10:                         ; the bank (the station's CR line)
    call st_ess
    mov ax, [es:RRST_RUN3 + RRR3_CREDITS]
    mov dx, [es:RRST_RUN3 + RRR3_CREDITS + 2]
st_vnum:                        ; DX:AX -> the value
    call st_d32
    mov [st_val], si
    ret
st_f11:
    mov word [st_lab], st_s_run
    call st_ess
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
    jmp st_vvb
st_f12:
    mov word [st_lab], st_s_jumps
    mov bx, RRST_RUN + RRRN_JUMPS
    jmp short st_vst
st_f13:
    mov word [st_lab], st_s_kills
    mov bx, RRST_RUN + RRRN_KILLS
st_vst:                         ; BX = a word of STATE: the value
    call st_ess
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
    call st_scpy                ; (DI past its NUL)
    mov byte [di - 1], '/'
    pop ax
    push di
    call st_d16
    pop di
    jmp st_vcpy

; st_count -> AX = the usable cells holding something, DX = the usable cells
st_count:
    xor cx, cx
    xor dx, dx
    call st_ess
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
    cmp al, M_LEAVE             ; (28.12.6) a settlement's LEAVE: LIFT OFF
    jne .lb
    call st_surf0
    je .lb
    mov dx, st_s_klift
.lb:
    mov [st_lab], dx
    push ax
    call st_ent
    pop ax
    mov ah, AT_LAB
    xor dl, dl
    call st_eok0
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
    call st_ess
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
    call st_form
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
    cmp byte [st_enw], 1        ; (CF=1: none)
    jc .no
    mov ax, [st_enew]
    mov dx, [st_enew + 2]
.no:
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
%if M_BUY != 0
%error "st_kstn's BUY entry stores AL (M_BUY) as the market's first row"
%endif
; (a purchase's ST_PLSZ, the list's ST_PLN: rrstnb.inc)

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
    jnz .zj5
    mov si, st_s_nosale         ; BUY: the market's page, if it sells
    cmp al, M_BUY               ; anything
    jne .sl
    cmp byte [st_stkn], 0
    je .zj5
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
    jnz .zj5
    call st_rcost
    mov si, st_s_dnone
    or ax, ax
    jz .zj5
    mov [st_enum], ax
    mov word [st_enum + 2], 0
    mov cx, [st_ucell]          ; one unit: a hull point's, or a section's
    call st_clssi               ; with the hull whole
    call st_ess
    mov ax, [si + STNC_HULL]
    cmp [es:SHIP + RRSH_HULL], ax
    jae .r1
    mov cx, [st_uhull]
.r1:
    mov si, st_s_nocr
    call st_canpay
    jnc .zs5
.zj5: jmp .why
.zs5:
    call st_rdo
    mov si, st_s_drep
    jmp .newn
.arm:
    cmp al, M_REARM
    jne .fuel
    mov si, st_s_noarm
    test byte [st_svc], RRSS_REARM
    jnz .zj5
    call st_rlist
    mov si, st_s_rfull
    jmp short .list
.fuel:
    cmp al, M_REFUEL            ; (19.18.10: Enter opens its page)
    jne .out
    mov si, st_s_nofuel
    test byte [st_svc], RRSS_REFUEL
    jnz .zj5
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
    call st_ess ; tank short where none is stocked or it
    mov bx, [st_cls]            ; is sold out
    mov al, [es:SHIP + RRSH_JFUEL]
    cmp al, [bx + STNC_JTANK]
    jae .zj5
    mov si, st_s_nojf
    call st_jfq
    jz .zs6
.zj6: jmp .why
.zs6:
    mov si, st_s_sold
    jmp .why
.f3:
    mov si, st_s_nocr
    call st_canpay
    jc .zj6
    mov si, st_s_dfch
    jmp .live
.list:
    cmp byte [st_pln], 0        ; nothing to buy: SI's fact
    je .zj6
    call st_lcost
    mov si, st_s_nocr
    call st_canpay
    jc .zj6
    mov word [st_qcap], 0FFFFh  ; (19.18.15) ITS MAX: what REARM ALL buys
    xor al, al                  ; (rrship.rearm_max)
    call st_buy
    mov ax, 0FFFFh
    sub ax, [st_qlft]
    mov [st_qmax], ax
    cmp byte [st_sel], M_REARM  ; the selection's QUANTITY (another entry's
    jne .q                      ; greying and NEW: all of it)
    call st_qclamp
.q:
    mov [st_qcap], ax
    push ax
    xor al, al
    call st_buy
    call st_eset
    mov byte [st_enw], 1
    call st_dclr                ; REARM q/MAX tCR, made in st_fwb
    mov si, st_s_darm
    call st_dcat
    pop ax
    call st_dnwsl
    mov ax, [st_qmax]
    call st_dnumw
    call st_dsp
    call st_bank
    sub ax, [st_enew]
    sbb dx, [st_enew + 2]
    call st_dnum32
    call st_dcr
    call st_dfwb
    mov si, st_fwb
    jmp short .live
.newn:
    call st_eset
    mov byte [st_enw], 1
    mov byte [st_enf], 1
    jmp short .live
.out:
    mov si, st_s_noout
    cmp al, M_OUTFIT
    jne .msn
    test byte [st_svc], RRSS_OUTFIT
    jnz .why
    mov si, st_s_dout
    jmp short .live
.msn:
    mov si, st_s_dleave
    cmp al, M_MISSIONS
    jne .live
    mov si, st_s_nomsn          ; (24.9) MISSIONS: live in a run, at a
    call st_tnk0                ; station (not the tanker) - never at a
    jne .why                    ; settlement's SURFACE MARKET (24.9.3,
    call st_surf0               ; the owner 2026-12-12: "planets shouldn't
    jne .why                    ; have news or missions")
    push es
    call st_erun
    pop es
    jz .why
    mov si, st_s_dmsn
.live:
    mov byte [st_eok], 1
.why:
    mov [st_ewhy], si
    ret

; st_canpay - CX = a unit -> CF=1 the bank is short of it
st_canpay:
    push es
    call st_ess
    cmp word [es:RRST_RUN + RRRN_CREDITS + 2], 0
    jne .ok                     ; (CF=0: past 65,535)
    cmp [es:RRST_RUN + RRRN_CREDITS], cx
.ok:
    pop es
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
    call st_ess
    call st_clssi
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
    call st_ess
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
    and ah, 0F0h
    cmp ah, RRUP_MAGAZINE << 4
    jne .m
    mov ah, [bx]
    and ah, 3
    add al, ah
.m:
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

; st_buy - st_pl bought in order, each as many as the bank buys and as are
; left of [st_qcap] (19.18.15: what is not bought left in [st_qlft]) (rrship
; _buy) -> DX:AX the bank after; AL = 1 on entry: the fields written
st_buy:
    mov [st_t0], al
    mov ax, [st_qcap]
    mov [st_qlft], ax
    call st_rcrld
    xor si, si
.l:
    mov ax, si
    shr ax, 1
    shr ax, 1
    shr ax, 1
    cmp al, [st_pln]
    jae .x
    mov bx, [st_pl + si]
    cmp bx, [st_qlft]
    jbe .c
    mov bx, [st_qlft]
.c:
    mov cx, [st_pl + si + 2]
    call st_afford
    sub [st_qlft], bx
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
    call st_ess
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov [es:RRST_RUN + RRRN_CREDITS + 2], dx
st_refit:
    call st_erps                ; (and the cockpit's cells: st_hud)
    call st_panel
    jmp st_detail

; =============================================================================
; THE SLOTS AND OUTFIT (REGULUS-SPEC 19.18.5; rrship.slot_list, slot_row,
; slot_pane, outfit_rows, outfit_entry, outfit_take, outfit_page - NORMATIVE):
; the PARTS tab's rows in flight (read-only) and the station's OUTFIT form
; =============================================================================
; (SL_*, a slot's code: rrstnc.inc)
O_HEADUP    equ 0               ; a form row's kind (rrship.O_*)
O_HEADFIT   equ 1
O_UP        equ 2
O_FIT       equ 3
O_NONE      equ 4
O_SELL      equ 5               ; (RR_ABI 88, 19.18.11) what is fitted, sold
O_REMOVE    equ 6               ;   ...or taken to the hold
; (ST_FRMAX, a form's rows at most: rrstnb.inc)
PG_GRID     equ 0               ; the right part's page (st_pg)
PG_SHIP     equ 1
PG_PARTS    equ 2
PG_OUTFIT   equ 3
FOC_SLOT    equ 3               ; the station's focus (st_foc): OUTFIT's slots,
FOC_FORM    equ 4               ; its form

; st_ishrc - ZF=1 the Hercules form. Clobbers BX
st_ishrc:
    call st_lyb
    cmp word [bx + LT_XM], 4
    ret

; st_slots - the slot list (rrship.slot_list): the mounts, the class's
; utility slots, SHIELD, PLANT, DRIVE and ARMOUR - docked too since parts
; are FITTED (2026-12-11, REGULUS-SPEC 19.18.5.1)
st_slots:
    mov di, st_slt
    xor al, al
    call .a
    inc ax
    call .a
    call st_cusl                ; (15.10.3: SPARE HARDPOINT's slot)
    mov cl, al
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
    inc ax
    call .a
    inc ax
    call .a
    lea ax, [di - st_slt]
    mov [st_nsl], al
    ret
.a:
    mov [di], al
    inc di
    ret

; st_uwords - AL = a slot, AH = a stat -> SI = its name (NUL-ended),
; DI = its short word (2), CL = its grade's cap (rrship.up_words)
st_uwords:
    mov bl, ah
    xor bh, bh
    cmp al, SL_ALT
    jbe .i
    add bl, 12                  ; (the SHIELD's two after a weapon's twelve,
    cmp al, SL_SHIELD           ; the PLANT's after them, the DRIVE's
    je .i                       ; after those: 12.7.5.2)
    add bl, 2
    cmp al, SL_PLANT
    je .i
    add bl, 2
.i:
    mov cl, [stn_upcap + bx]    ; (12.7.5.3: each stat's CAP)
    mov di, bx
    shl di, 1
    add di, stn_upl
    mov si, stn_upn
;   (falls into st_strn)

; st_strn - SI = a WORD LIST (rrstn.inc's: NUL-ended strings one after
; another), BL = n -> SI = its n-th, ZF=1 an empty one. Clobbers BL
st_strn:
    or bl, bl
    jz .t
.s:
    inc si
    cmp byte [si - 1], 0
    jne .s
    dec bl
    jnz .s
.t:
    cmp byte [si], 0
    ret

; st_dpad - st_db padded with spaces to CX characters
st_dpad:
    mov dx, cx
    call st_dblen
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
    call st_wnm
    jmp short .n10
.u:
    cmp al, SL_UT2
    ja .p
    sub al, SL_UT1
    call st_ufit
    or al, al
    jz .none
    call st_unm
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

; st_slrow - AL = a slot: its row onto st_db (rrship.slot_row): the label
; (a MOUNT's with its size first, `M GUN`, in the label's seven cells - the
; owner, 2026-12-13), the name in ten, the upgrades - lo a word and the
; grade, Hercules a word and pips
st_slrow:
    mov [st_t6], al
    mov cx, 7
    cmp al, SL_ALT
    ja .lab
    call st_cfit                ; the class's mount: its size's letter
    mov bl, al
    xor bh, bh
    mov bl, [si + bx + 10]
    mov al, [st_s_sz + bx]
    call st_dch
    call st_dsp
    mov cl, 5
.lab:
    mov al, [st_t6]
    mov ah, 7
    mul ah
    add ax, st_s_slots
    mov si, ax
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
    mov cl, 4
    shr ah, cl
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
    and ah, 0Fh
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

; st_wnm, st_unm - AL = a weapon, a utility -> SI = the stn_items row whose
; NAME (10 bytes, at 0) and LABEL (3, at 10) it shows (rrship.arms_item);
; .r: SI = its arms row already. Clobbers AX BX
st_wnm:
    mov bl, RRW_ROWSZ
    mul bl
    mov si, ax
    add si, rrw_row
.r:
    mov bl, [si + RRWR_ITEM]
    jmp st_item
st_unm:
    mov bl, RRU_ROWSZ
    mul bl
    mov si, ax
    add si, rru_row
.r:
    mov bl, [si + RRUR_ITEM]
    jmp st_item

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
; mount_word): lo its LABEL, the Hercules its NAME; a mount with a rack its
; RESERVE after it, '+n' (2026-12-16, the owner: what refills the rack when
; a fight ends) - on 320 pixels the reserve alone past five cells ("LRC+4",
; "+720"), on Hercules the LABEL for the NAME past ten ("LURCHER+4",
; "THR+720"); NONE for an empty mount
st_mword:
    mov [st_t2], al
    call st_dclr
    call st_mfit
    jc .none
    mov [st_t1], ah             ; (the rack's full: 0 none)
    call st_wnm                 ; (its item's NAME, LABEL)
    push si
    call st_ishrc               ; (keeps SI)
    jne .lo
    call st_dcat10
    call .rs
    cmp cx, 10
    jbe .p
    pop si
    push si
    call st_dclr
    call .lab
    jmp short .r
.lo:
    call .lab
    call .rs
    cmp cx, 5
    jbe .p
    call st_dclr
.r:
    call .rs
.p:
    pop si
    jmp short .v
.none:
    mov si, st_s_none
    call st_dcat
.v:
    jmp st_dbv
.lab:                           ; SI's row's LABEL
    add si, 10
    mov cx, 3
    jmp st_dcatn
.rs:                            ; the rack's reserve, if a rack -> CX = st_db's
    cmp byte [st_t1], 0         ; length (SI, BX clobbered)
    je .len
    mov al, '+'
    call st_dch
    call st_ess
    mov bl, [st_t2]
    xor bh, bh
    shl bx, 1
    mov ax, [es:SHIP + RRSH_RSV + bx]
    call st_dnumw
.len:
    jmp st_dblen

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
    call st_hi4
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
.f:                             ; what fits the slot's kind, from the hold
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
    call st_itema
    mov al, [si + 15]
    mov ah, STN_NITFW
    cmp byte [st_fcode], SL_ALT
    jbe .k
    mov ah, STN_NITFU
    cmp byte [st_fcode], SL_UT2
    jbe .k
    test al, ITF_PART           ; (2026-12-11, 19.18.5.1) a PART slot: a part
    jz .cn                      ; whose own slot it is
    mov al, [si + 17]
    call st_ppok
    jne .cn
    jmp short .fa
.k:
    test al, ah
    jz .cn
.fa:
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
; thing_price): the instance's value x [st_spct] / 100 (19.18.16.2).
; Its rounds go unpaid (the first rack is free)
st_thprice:
    call st_thval
    shr dx, 1
    add ax, dx
    xor dx, dx                  ; (19.18.16.2) a % of the value, the
    mov dl, [st_spct]           ; standing's (rrship.sell_eq)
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

; st_slclr - AL = a slot: emptied (rrship.slot_clear) - a mount's weapon,
; upgrades, rack and reserve; a utility slot's utility; a part slot's part,
; back to STOCK (2026-12-11). ES = STATE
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
    cmp al, SL_UT2
    ja .p
    mov byte [es:SHIP + RRSH_UTIL + bx - SL_UT1], 0FFh
    ret
.p:
    call st_pslot
    mov byte [es:SHIP + RRSH_PARTS + bx], 0
    ret

; st_pslot - AL = a part slot (SL_SHIELD..SL_ARMOUR) -> BX = its index in
; the record's RRSH_PARTS (PS_*), ES = STATE
st_pslot:
    mov bl, al
    xor bh, bh
    mov bl, [st_slpart + bx - SL_SHIELD]
    jmp st_ess

; st_ppok - AL = a part id, [st_fcode] a part slot -> ZF=1 the part's own
; slot is that one (rrship.fit_cands). Clobbers AX BX ES
st_ppok:
    mov ah, STNP_SIZE
    mul ah
    xchg bx, ax
    mov ah, [stn_parts + bx + STNP_SLOT]
    mov al, [st_fcode]
    call st_pslot
    cmp ah, bl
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
.y:                             ; (CF=0: OR's)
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
    call st_form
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
    call st_e0
    mov [st_frw], bx
    cmp bl, O_UP
    je .up
    cmp bl, O_FIT
    jne .b0
    jmp .fit
.b0:
    cmp bl, O_SELL
    je .bay
    cmp bl, O_REMOVE
    je .bay
    jmp .w
.bay:                           ; SELL, REMOVE (19.4.1, rrship.bay_full)
    call .bq
    jc .bf
    cmp byte [st_frw], O_SELL
    je .sel
    jmp .rem
.bf:
    mov si, st_s_bay            ; EMPTY THE BAY FIRST
    jmp .tw
.bq:                            ; -> CF=1: a lone PANNIER leaves a cell of
    mov al, [st_fcode]          ; its own holding something; st_mask the
    sub al, SL_UT1              ; cells left after its going (REMOVE's and
    call st_pnmask              ; a FIT's room) until .w
    xor bx, bx
.bl:
    shr dx, 1
    rcr ax, 1
    jnc .bn
    cmp byte [es:RRST_RUN + RRRN_HOLD + bx], 0
    stc
    jne .bx
.bn:
    inc bx
    inc bx
    mov cx, ax
    or cx, dx
    jnz .bl                     ; (CF 0: OR clears it)
.bx:
    ret
.sel:                           ; SELL (19.18.11): the thing's price here,
    mov si, st_s_nomkt          ; the bank after it (no market: the fact)
    test byte [st_svc], RRSS_MARKET
    jz .s1
    jmp .tw
.s1:
    call st_thingf
    call st_thprice
    mov [st_ffee], ax
    mov si, st_s_sellf
    call st_dfee
    call st_dcat
    call st_ecr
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
    call st_eset
    jmp .w
.rem:                           ; REMOVE: the fee, a usable empty cell, an
    call st_thingf              ; ARMOURY entry when it has upgrades or rounds
    call st_thfee
    mov [st_ffee], ax
    call .pay
    jnc .r1
    call st_dneed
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
    call st_dfee
    jmp .tl
.up:
    call st_slupsf              ; an UPGRADE: its grade, its price
    call st_gradef
    mov [st_t2], al
    mov al, [st_fcode]
    mov ah, [st_frw + 1]
    call st_uwords
    mov [st_t1], cl
    call st_dcat10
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
    call st_dfee
    jmp .tl
.need:
    call st_dclr
    call st_dneed
    jmp .tw
.fit:
    mov al, [st_frw + 1]         ; A FIT: the cell's thing
    call st_cellat
    mov [st_fitem], al
    call st_itema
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
    mul cx                      ; (in line, st_fee10's again:
    mov cx, 100                 ; tests/unit/t_regulus_stn.py's red arm
    div cx                      ; doctors THIS one's percent)
    cmp ax, STN_NSWMIN
    jae .f2
    mov ax, STN_NSWMIN
.f2:
    mov [st_ffee], ax
    call .bq                    ; (19.4.1: after the fee, which the row shows)
    jc .bf
    mov byte [st_t2], 0         ; (an old mount's need of an ARMOURY entry)
    call st_flegal              ; OUTFIT's FIT RULES (rrship.fit_why)
    jnc .f3
    jmp .tw
.f3:
    call st_thingf              ; the old one (a weapon, a utility, a part: STOCK none): its name, an entry if it has
    jc .free                    ; upgrades or rounds (RR_ABI 88)
    mov ax, [st_thup]
    or ax, [st_thrnd]
    jz .m4
    mov byte [st_t2], 1
.m4:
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
    call st_dclr
    mov ax, [st_ffee]
    call .pay
    jnc .arm
    call st_dneed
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
    call st_dfee
.tl:
    call st_dcat                ; LIVE: NEW is the bank less the price
    call st_efee
    jmp short .w
.tw:
    call st_dcat
.w:
    call st_pnmaskf             ; (19.4.1: the hold's cells as they are)
    jmp st_dfwb
.pay:                           ; CX or AX: CF=1 the bank is short of it
    mov cx, ax
    jmp st_canpay

; st_uprice - AL = a grade -> AX = its price here: the ladder's (stn_uppr,
; rrship.UP_PRICE) at the level (rrship.up_price, 12.7.5.3)
st_uprice:
    push bx
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ax, [stn_uppr - 2 + bx]
    pop bx
    jmp st_price

; st_ftake - Enter on a LIVE form row (rrship.outfit_take): an UPGRADE's
; grade bought onto the slot's weapon or part, or a FIT - the old one into
; the cell the new one leaves; then the RUN block's every field written,
; RRSL_REFIT, the load, and what changed redrawn
st_ftake:
    call st_ess
    mov ax, [st_enew]           ; THE BANK (st_fentry worked it out)
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov ax, [st_enew + 2]
    mov [es:RRST_RUN + RRRN_CREDITS + 2], ax
    cmp byte [st_frw], O_SELL   ; SELL, REMOVE (19.18.11): the bank is NEW;
    jb .nsr                     ; REMOVE's thing into the hold; the slot
    call st_thingf              ; emptied
    cmp byte [st_frw], O_SELL
    je .sr
    call st_thput
    push ax
    mov al, [st_fcode]          ; (19.4.1: a cell the hold keeps after it)
    sub al, SL_UT1
    call st_pnmask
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
    call st_pnmaskf             ; (19.4.1) the hold's cells after the change
    call st_erps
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
    call st_lyb
    mov bx, [bx + LT_DN]
    dec bx
    dec bx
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
    xor ax, ax
    xchg ax, [st_orow0]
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
    call st_scr0
    je .x
    mov al, ST_PNEW
    call st_pline1
.x:
    ret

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
    call st_form                ; the SLOTS (the slots' focus, the menu's);
    je .fm                      ; in the form, the cursor's slot at row 0
    add al, [st_sofs]           ; and the form's window under it (the
    cmp al, [st_nsl]            ; slots' own window, 19.14.5)
    jb .zs7
.zj7: jmp .x
.zs7:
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
    jae .zj7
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
    call st_dcatl
    pop si
    call st_rput
    jmp .x
.h3:
    cmp bl, O_NONE
    jne .h4
    mov si, st_s_nofit
    call st_dcatl
    jmp .x
.h4:
    cmp bl, O_SELL              ; ' SELL' and the price (NONE: no market),
    jb .r                       ; ' REMOVE' and the fee (19.18.11)
    mov si, st_s_osell
    je .h5
    mov si, st_s_orem
.h5:
    call st_dsp
    call st_dcatl
    call st_dclr
    call st_thingf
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
    call st_slupsf              ; ' NAME       ##+.' ... the price, or MAX
    call st_gradef
    mov [st_t2], al
    mov al, [st_fcode]
    mov ah, [st_frw + 1]
    call st_uwords
    mov [st_t1], cl
    call st_dcat10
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
    call st_lputc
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
    call st_itema
    call st_dcat10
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
    call st_curs10
.x:
    xor al, al
    ret
.tag:                           ; an instance's upgrade: 'RT1'
    or al, al
    jnz st_utag
    ret

; st_utag - AL = an instance's upgrade byte (stat << 4 | grade): its short
; word and grade onto st_db ('RT1'). Clobbers AX BX CX SI DI
st_utag:
    mov ah, al
    mov cl, 4
    shr ah, cl
    push ax
    mov al, SL_GUN
    call st_uwords
    mov al, [di]
    call st_dch
    mov al, [di + 1]
    call st_dch
    pop ax
    and al, 0Fh
    add al, '0'
    jmp st_dch

; st_slline - a slot's row [st_t3] (PARTS, OUTFIT): the row, the cursor's
; label inverted
st_slline:
    call st_t3bx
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
    call st_wnm.r
    call st_d10l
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
    call st_dcatsp
    pop bx
    xor bh, bh
    mov al, [st_s_sz + bx]
    call st_dch
    jmp .rr
.m2:
    cmp byte [st_t1], 0         ; RACK a/b  RSV c/d
    jne .zs8
.zj8: jmp .ups
.zs8:
    call st_pk
    jnz .zj8
    mov si, st_s_rack
    call st_dcates
    mov bl, [st_fcode]
    xor bh, bh
    mov al, [es:SHIP + RRSH_AMMO + bx]
    call st_dnsl
    mov al, [st_t1]
    call st_dnum
    mov si, st_s_ajmp           ; (RR_SIMVER 85, 12.7.11.2) LODESTONE: no
    cmp byte [st_mwid], RRW_LOD ; reserve - +1 A JUMP
    jne .m3
    call st_dcat
    jmp .lp
.m3:
    mov si, st_s_rsv
    call st_dcat
    mov bl, [st_fcode]
    xor bh, bh
    shl bx, 1
    mov ax, [es:SHIP + RRSH_RSV + bx]
    call st_dnwsl
    call st_slupsf              ; (the reserve's full: rack x (racks + MAGAZINE), st_rlist's rule)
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
    call st_unm.r
    call st_d10l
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
    call st_ess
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
    call st_pk                  ; (keeps every register)
    jnz .pe
    mov dl, dh
    xor dh, dh
    jmp st_ppart
.ups:
    cmp byte [st_fcode], SL_DRIVE   ; (12.7.5.2) THE DRIVE: SPEED and TURN
    jne .ups0                   ; as flown, unladen (the class's, its
    call st_clssi               ; grades: rd_mden)
    call st_pk
    jnz .dt
    mov ax, [si + STNC_SPEED]
    push ax
    mov si, st_s_dspd
    call st_dcates
    mov al, [es:SHIP + RRSH_DRVUP]
    mov cl, 4
    shr al, cl
    mov bx, RD_DSPEED
    jmp short .dv
.dt:
    call st_pk
    jnz .ups0
    mov al, [si + STNC_TURN]
    xor ah, ah
    push ax
    mov si, st_s_dtrn
    call st_dcates
    mov al, [es:SHIP + RRSH_DRVUP]
    and al, 0Fh
    mov bx, RD_DTURN
.dv:
    call rd_dnib                ; (no 255 clamp on TURN since RR_SIMVER
    pop ax                      ; 75: +30% of every class's turn is under
    jc .dn                      ; 256 - rrship's emit refuses otherwise -
    call rd_mden                ; and RD_DTURN = RD_DSPEED, BX tells
.dn:                            ; neither apart)
    call st_dnumw
    jmp .lp
.ups0:
    call st_slupsf              ; THE UPGRADES: NAME g/cap each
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
    call st_pk
    jnz .ux
    mov ah, al
    and al, 0Fh
    mov [st_t2], al
    mov cl, 4
    shr ah, cl
    mov al, [st_fcode]
    call st_uwords
    push cx
    call st_dcat10
    call st_dsp
    mov al, [st_t2]
    call st_dnsl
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
    and ah, 0F0h
    cmp ah, RRUP_MAGAZINE << 4
    jne .mg
    mov ah, dl
    and ah, 3
    add al, ah
.mg:
    ret

; st_pk - the pane's line counter: ZF=1 this one is [st_t5]'s (and the
; counter spent); ZF=0 not yet, counted. Keeps every register
; st_curs10, st_cursb - the row in st_tb the cursor's: '>' in cell 0, cells
; 1..10 (1..BX) AT_SEL. Clobbers BX
st_curs10:
    mov bx, 10
st_cursb:
    mov byte [st_tb], '>'
.cu:
    mov byte [st_ta + bx], AT_SEL
    dec bx
    jnz .cu
    ret
st_pk:
    dec word [st_t5]            ; (no later line matches: it goes on down
    cmp word [st_t5], -1        ; from 0FFFFh). Keeps every register
    ret

; st_kout - OUTFIT's keys: its slots (Up, Down; Enter into the form, Esc
; to the menu) or its form (Up, Down; Enter takes, Esc to the slots)
st_kout:
    call st_form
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
    call st_eok0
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


; st_fsadd - AL = lanes of stock taken (rrship.fsold_add): this station's
; record's lanes sold up by them (at most 15), the record made if it had
; none (sr_make: the table full, the oldest dropped). Only in a run
st_fsadd:
    call st_erun
    jz .x
    mov dl, al
    call st_nodeal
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
    call st_ess
    mov bx, [st_cls]
    mov ah, [bx + STNC_STANK]
    sub ah, [es:SHIP + RRSH_SFUEL]
    jae .s
    xor ah, ah
.s:
    xor al, al
    call st_jfq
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
st_rcrld:                       ; ES = STATE, the bank into st_rcr. Clobbers AX
    call st_ess
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov [st_rcr], ax
    mov ax, [es:RRST_RUN + RRRN_CREDITS + 2]
    mov [st_rcr + 2], ax
    ret
st_ffill:
    call st_rcrld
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
    call st_e0
    call st_flim
    call st_ess
    cmp byte [st_fcu], 0
    jne .s
    mov si, st_s_nojf
    call st_jfq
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
    call st_dneed
    jmp short .t
.r:
    mov si, st_s_buyf
    call st_dfee
    call st_dcat
    call st_efee
    jmp short .w
.t:
    call st_dcat
.w:
    jmp st_dfwb

; st_fuline - REFUEL's row [st_t3] (rrship.refuel_page): FUEL and CR; JUMP
; held / tank and the amount; its unit and the stock (or the fact); SUB and
; its amount; its unit; TOTAL - the cursor's tank marked
st_fuline:
    mov ax, [st_t3]
    or ax, ax
    jnz .r1
    mov si, st_s_fuel
    call st_dcatl
    mov si, st_s_cr2
    call st_rput
    jmp .x
.r1:
    call st_ess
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
    call st_dnsl
    pop ax
    mov al, ah
    call st_dnum
    call st_lputc
    mov al, '+'
    call st_dch
    pop ax
    call st_dnum
    call st_dbrput
    mov al, [st_t3]             ; the cursor's tank: '>' and its name
    shr al, 1                   ; inverted (rows 1, 3: tanks 0, 1)
    cmp al, [st_fcu]
    jne .x
    mov bx, 4
    call st_cursb
    jmp short .x
.r3:
    cmp al, 2
    jne .r4
    mov si, st_s_nojf2          ; the jump fuel's unit and stock, or the fact
    call st_jfq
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
    call st_dcatl
    call st_dclr
    call st_ftot
    call st_dnumw
    call st_dbrput
.x:
    xor al, al
.zret: ret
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
    jz st_fuline.zret
    mov cx, ax
    mov [st_ffee], ax
    call st_canpay
    jc st_fuline.zret
    call st_ess                 ; BOUGHT: the bank, the tanks, the stock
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
    push si
    push bx
    push ax
    mov al, bl                  ; (28.14) a TRADE GOOD docked: its role's ask
    call st_trgi
    pop ax
    jc .o
    mov ax, [st_tr + si + 4]
    pop bx
    pop si
    ret
.o:
    pop bx
    pop si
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
    push ax
    mul cx
    mov cx, 100
    div cx
    or ax, ax
    jnz .f
    inc ax
.f:
    pop dx                      ; (19.18.16.2) EQUIPMENT: at least the value
    cmp bl, STN_NIEQ0           ; x buy_floor / 100 (rrship.item_price)
    jb .x
    cmp bl, STN_NIEQ1
    jae .x
    push ax
    xchg ax, dx
    mov dx, STN_NBUYFL
    mul dx
    mov cx, 100
    div cx
    pop cx
    cmp ax, cx
    jae .x
    xchg ax, cx
.x:
    pop dx
    pop cx
    ret

; st_sunit - BL = an item in the hold -> AX = what this station pays for a
; unit: EQUIPMENT (an instance too, at its value) [st_spct]% of its value,
; anything at the tanker STN_NNTSELL% of it (19.18.16.2), else its price x
; sell / 100. Keeps BX
st_sunit:
    push bx
    push si
    mov al, bl                  ; (28.14) a TRADE GOOD docked: its role's bid
    call st_trgi                ; for one more unit (0: not bought)
    jc .o
    mov ax, [st_tr + si + 6]
    pop si
    pop bx
    ret
.o:
    pop si
    pop bx
    push bx
    call st_item
    mov ax, [si + 18]
    push dx
    mov dx, STN_NNTSELL         ; (19.18.16.2) the tanker: STN_NNTSELL% of
    call st_tnk0                ; the value, anything; EQUIPMENT [st_spct]%
    jne .v                      ; (rrship.sell_price, sell_eq)
    test byte [si + 15], STN_NITFW | STN_NITFU | ITF_PART
    jz .l
    mov dl, [st_spct]
.v:
    mul dx
    jmp short .d
.l:
    cmp bl, STN_NIARM
    jb .p
    mov bl, [st_ibase]
.p:
    call st_iprice
    mov dx, STN_NSELL
    mul dx
.d:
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

; st_mwarn - (19.18.7, the owner 2026-12-13) [st_fitem] a weapon or a
; utility NO slot of its kind on the ship takes (st_flegal on the GUN and
; the ALT, on each utility slot; what is fitted there is no bar - OUTFIT
; swaps): st_db is the WARNING instead (rrship.fits_ship, MKT_NOFIT). The
; buy stays live. Anything else, or a slot that takes it: nothing. Keeps
; [st_fcode] and ES. Clobbers AX BX DX DI SI
st_mwarn:
    push es
    mov al, [st_fcode]
    push ax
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
    jae .w
    mov [st_fcode], dl
    push dx
    call st_flegal              ; CF=0 this slot takes it: no warning
    pop dx
    jnc .x
    inc dx
    jmp short .l
.w:
    call st_dclr
    mov si, st_s_wfit
    call st_dcat
.x:
    pop ax
    mov [st_fcode], al
    pop es
    ret

; st_mentry - the market's row [st_mcur] (rrship.market_entry) -> [st_eok],
; its line in st_fwb, NEW
st_mentry:
    call st_e0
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
    call st_dneed
    jmp .t
.r:
    mov al, [st_fitem]
    call st_hfind
    mov si, st_s_hfull
    jnc .zs9
.zj9: jmp .t
.zs9:
    call st_mrack               ; (its first rack: an ARMOURY entry, 88)
    jz .r0
    call st_afree
    mov si, st_s_armfull
    jc .zj9
.r0:
    mov ax, 1                   ; (19.18.15) THE QUANTITY's MAX: a good that
    call st_itemf               ; stacks, what the hold takes and the bank buys (rrship.market_max); else one
    cmp byte [si + 14], 1
    jbe .q
    call st_hroom
    call st_ess
    mov cx, [st_ffee]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    cmp dx, cx                  ; (a bank of 65,536 units or more: the room)
    jae .q
    push ax
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    div cx
    pop cx
    cmp ax, cx
    jbe .q
    xchg ax, cx
.q:
    push ax                     ; (28.14) a trade good: at most its stock left
    mov al, [st_fitem]
    call st_trgi
    pop ax
    jc .q1
    mov cl, [st_tr + si + 1]
    xor ch, ch
    cmp ax, cx
    jbe .q1
    xchg ax, cx
.q1:
    call st_qclamp
    mul word [st_ffee]          ; its total
    call st_eset
    mov si, st_s_buy1           ; BUY q NAME tCR
    call st_dcat
    mov ax, [st_qty]
    call st_dnumw
    call st_dsp
    call st_itemf
    call st_dcat10
    call st_dsp
    mov ax, [st_enew]
    mov dx, [st_enew + 2]
    call st_dnum32
    call st_dcr
    call st_ecr
    sub ax, [st_enew]
    sbb dx, [st_enew + 2]
    call st_eset
    call st_mwarn               ; (the owner, 2026-12-13) WON'T FIT: warned
    jmp short .w
.t:
    call st_dcat
.w:
; st_dfwb - the line made in st_db kept in st_fwb (REARM's too, 19.18.15)
st_dfwb:
    mov si, st_db
    mov di, st_fwb
; st_scpy - SI's NUL-ended string to DI (its NUL too): DI past it
st_scpy:
    lodsb
    mov [di], al
    inc di
    or al, al
    jnz st_scpy
    ret
; st_dbv - st_db made THE VALUE: copied to st_vb, [st_val] it
st_dbv:
    mov si, st_db
    mov di, st_vb
; st_vcpy - SI's string to DI, then [st_val] = st_vb
st_vcpy:
    call st_scpy
st_vvb:
    mov word [st_val], st_vb
    ret

; st_hroom - [st_fitem], a good that stacks -> AX = the units the hold takes
; (rrship.hold_room, 19.18.15): each usable cell of it to its stack, each
; usable empty cell a stack. Clobbers BX CX DX SI DI
st_hroom:
    call st_itemf
    mov dl, [si + 14]           ; (its stack)
    xor di, di
    xor cx, cx
.l:
    call st_hfind.use           ; cell CX: CF=1 not usable, else AX its
    jc .n                       ; (item, count)
    or al, al
    jz .e
    cmp al, [st_fitem]
    jne .n
    mov al, dl
    sub al, ah
    jbe .n
    jmp short .a
.e:
    mov al, dl
.a:
    xor ah, ah
    add di, ax
.n:
    inc cx
    cmp cx, 32
    jb .l
    xchg ax, di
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
    mov si, st_s_forsale        ; (28.12.6) a settlement's: COLONY MARKET,
    call st_surf0               ; CAMP STORES
    je .t0
    mov si, st_s_kcst
    cmp byte [st_skind], 0
    je .t0
    mov si, st_s_kcmk
.t0:
    call st_dcatl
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
    call st_d10l
    pop bx
    call st_item
    mov ax, [si + 18]
    call st_iprice
    call st_dnumw
    call st_dbrput
    mov al, [st_fri]
    mov ah, [st_mofs]
    mov dl, [st_stkn]
    call st_more
    mov al, [st_fri]
    cmp al, [st_mcur]
    jne .x
    call st_curs10
.x:
    xor al, al
    ret

; st_kmkt - BUY's keys: Up, Down; Left, Right the QUANTITY (19.18.15);
; Enter buys it; Esc to the menu
st_kmkt:
    cmp al, 27
    jne .e
    mov byte [st_foc], 0
    jmp st_orows
.e:
    cmp al, 0Dh
    jne .a
    call st_mentry
    call st_eok0
    je .x
    mov cx, [st_qty]            ; BOUGHT: q units into the hold, a unit at
.b:                             ; a time as hold_put puts them (st_mentry
    push cx                     ; proved their room and held q to it), the
    call st_hput1               ; bank
    pop cx
    loop .b
    mov ax, [st_enew]
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov ax, [st_enew + 2]
    mov [es:RRST_RUN + RRRN_CREDITS + 2], ax
    mov al, [st_fitem]          ; (28.5) a trade good's record: - q
    mov cx, [st_qty]
    neg cx
    call st_trdeal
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
    jne .lr
    inc ah
    cmp ah, [st_stkn]
    jae .x
    jmp short .m
.lr:
    or al, al
    jz .x
    mov dx, 1
    call st_qkey
    jmp st_orows
.u:
    or ah, ah
    jz .x
    dec ah
.m:
    mov [st_mcur], ah
    mov word [st_qty], 1        ; (19.18.15: another row, a quantity of 1)
    jmp st_orows
.x:
    ret

; =============================================================================
; REPAIR AND SELL (rrship.repair, rrship.sell)
; =============================================================================

; st_rcost -> AX = the full repair's price: a hull point's unit and a
; section's (st_uhull, st_ucell: the station's level; the base in flight)
st_rcost:
    call st_ess
    call st_clssi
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
    call st_rcrld
    call st_clssi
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
    call st_ess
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
    call st_itema
    test byte [si + 15], ITF_MISSION | ITF_KEEP
    jnz .no
    push ax                     ; (28.5) A TRADE GOOD docked: not bought
    mov al, bl                  ; (its bid 0), else its quantity held to the
    call st_trgi                ; units it takes, each at its bid (tr_xsale)
    pop ax
    jc .ord
    cmp word [st_tr + si + 6], 0
    je .no
    mov al, ah
    xor ah, ah
    call st_qclamp
    mov cl, [st_tr + si + 2]
    xor ch, ch
    cmp ax, cx
    jae .tq
    xchg ax, cx
.tq:
    push cx
    mov ah, bl
    call st_tpoi
    mov bx, [st_lvl]
    mov si, 2
    call st_trcall
    pop cx
    xor dx, dx
    jmp short .sum
.ord:
    call st_surf0               ; (28.12.3) a settlement buys its one good
    jne .no                     ; alone: THEY DON'T WANT IT
    mov bl, al                  ; (st_trgi's BX: the item again)
    mov al, ah                  ; its QUANTITY (19.18.15: 1..the stack) at
    xor ah, ah                  ; what THIS station pays a unit
    call st_qclamp              ; (rrship.sell_price)
    xchg ax, cx
    call st_sunit
    mul cx
.sum:
    call st_ess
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

; st_sell - SELL the cursor's stack's QUANTITY (19.18.15): the bank, the cell
; (emptied when none is left); their fields redrawn
st_sell:
    call st_sval                ; (CX: the quantity)
    jc .x
    call st_ess
    mov [es:RRST_RUN3 + RRR3_CREDITS], ax
    mov [es:RRST_RUN3 + RRR3_CREDITS + 2], dx
    mov bl, [st_cur]
    xor bh, bh
    shl bx, 1
    mov al, [es:RRST_RUN3 + RRR3_HOLD + bx]
    push ax
    push cx
    sub [es:RRST_RUN3 + RRR3_HOLD + bx + 1], cl
    jnz .p
    mov byte [es:RRST_RUN3 + RRR3_HOLD + bx], 0
    sub al, STN_NIARM           ; (an UPGRADED INSTANCE: its entry freed)
    cmp al, STN_NARMN
    jae .p
    call st_afrm
.p:
    pop cx                      ; (28.5) a trade good's record: + q
    pop ax
    call st_trdeal
    call st_pstat
    call st_cellc
    call st_title
    mov al, 9
    call st_pline1
    mov al, ST_PNEW
    call st_pline1
    jmp st_detail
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
    jc st_sell.x
    or al, al
    jz st_sell.x
    mov [st_t3], ax
    call st_ess
    xor bx, bx                  ; THE AREA'S POD: a LIVE|POD|HERE record's
    xor dx, dx                  ; group (DL), and the groups in use (DX's
    mov [st_t4], bx             ; bits... in st_t4, a bit a group)
.g:
    mov al, [es:ST_LOOT + bx + 3]
    test al, RRLF_LIVE
    jz .g1
    call st_hi4
    mov cl, al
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
    call st_hi4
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
    call st_ask0
    ret
.f:
    call st_nodeal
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
    call st_esc
    mov [es:RRSL + RRSL_POD], dl
    call st_pstat
    mov byte [st_ask], 3        ; (the detail line: EJECTED n LBL)
    call st_cellc
    call st_title
    call st_p678d               ; SPD, TRN, CGO; the detail
    call st_ask0
    ret
.x:
    ret

; =============================================================================
; THE TITLE, THE DETAIL LINE, THE FOOT
; =============================================================================

; st_title - row 0: the tabs (or STATION) left, the class and HOLD n/m right
st_title:
    call st_lyb
    mov cx, [bx + LT_TN]
    push cx
    mov al, AT_LAB
    call st_tclr
    pop cx
    mov si, st_s_tabs
    call st_scr0
    je .t
    mov si, st_sname            ; (the station's NAME, 19.18)
.t:
    xor di, di
    mov al, AT_LAB
    call st_tat
    call st_scr0                ; a RECYCLING YARD says so (19.18.12)
    je .ty
    mov si, st_s_recy
    cmp byte [st_yard], 0
    jne .tw
    mov si, st_s_kcmp           ; (28.12.6) a settlement: <NAME> MINING CAMP,
    call st_surf0               ; <NAME> LANDING FIELD
    je .ty
    cmp byte [st_skind], 0
    je .tw
    mov si, st_s_kfld
.tw:
    mov al, AT_LAB
    call st_tat
.ty:
    call st_scr0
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
    call st_tab0                ; (the load: the HOLD's and the station's)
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
    call st_scpy
    mov word [di - 1], 'T'
    mov si, st_vb
    call st_slen
    call st_lyb
    mov di, [bx + LT_TN]
    sub di, cx
    dec di
    mov cx, [bx + LT_TN]
    mov si, st_vb
    mov al, AT_LAB
    call st_tat
.n:
    call st_lyb                 ; (19.14.5: a blank row over it, its rule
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
    mov bx, [si]
    mov dx, [si + 2]
    add si, 4
    push si
    call st_span
    pop si
    jmp short .bk
.bx:
    mov byte [st_role], R_FRM
    call st_lyrx
    inc ax
    inc ax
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
    inc ax
    inc ax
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
    call st_dbsp                ; the text made in st_db, a cell in from the
                                ; panel's
    call st_scr0
    jne .stn
    call st_tab0
    jne .tab
    mov al, [st_ask]
    or al, al
    jnz .ask
    call st_dcell
    call st_khd                 ; (28.11.10) HIDDEN, H:HIDE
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
    call st_dcatsp
    call st_f11
    mov si, st_vb
    call st_dcat
    mov si, st_s_dj
    call st_dcates
    mov ax, [es:RRST_RUN + RRRN_JUMPS]
    call st_dnumw
    mov si, st_s_dk
    call st_dcat                ; (ES is STATE yet)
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
    call st_dbsp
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
    call st_dbsp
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
    call st_dbsp                ; (REARM's line is made in st_db: 19.18.15)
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
    call st_lydn
    call st_tclrv               ; (keeps BX, and st_tat does)
    mov cx, [bx + LT_DN]
    mov si, st_db
    xor di, di
    mov al, AT_VAL
    call st_tat
    mov ax, [bx + LT_RX]
    mov cx, [bx + LT_DN]
    mov bx, [bx + LT_DY]
    mov si, st_cdet
    jmp st_tput
.nlbl:                          ; 'n LBL' of st_t3
    mov al, [st_t3 + 1]
    call st_dnumsp
    call st_item3
    add si, 10
    mov cx, 3
    jmp st_dcatn

; st_dcell - the cursor's cell's detail (rrship.inv_detail) into st_db
st_dcell:
    call st_cellget
    mov si, st_s_dbrk
    jc st_dsell.zj10
    mov si, st_s_dempty
    or al, al
    jz st_dsell.zj10
    mov [st_t3], ax
    mov al, ah                  ; n NAME  mT  vCR (MISSION, KEEP)
    call st_dnumsp
    call st_dname
    call st_dsp
    call st_item3
    mov al, [si + 13]
    mul byte [st_t3 + 1]
    call st_dnumw
    mov al, 'T'
    call st_dch
    call st_dsp
    call st_item3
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
    jnc .zs10
.zj10: jmp st_dcat
.zs10:
    mov si, st_s_dempty
    or al, al
    jz .zj10
    mov [st_t3], ax
    mov bl, al
    call st_iflags
    mov si, st_s_nfs
    test al, ITF_MISSION | ITF_KEEP
    jnz .zj10
    mov al, [st_t3 + 1]         ; (19.18.15) n its QUANTITY, held to the
    xor ah, ah                  ; stack
    call st_qclamp
    mov [st_t3 + 1], al
    push ax                     ; (28.5) a trade good docked: NOT BUYING (no
    mov al, [st_t3]             ; bid), else held to the units it takes
    call st_trgi
    pop ax
    jc .ns
    cmp word [st_tr + si + 6], 0
    mov ah, [st_tr + si + 2]
    jne .bd
    mov bl, [st_tr + si]
    mov si, st_s_knwnt          ; (28.12.6) a settlement: THEY DON'T WANT IT
    call st_surf0
    jne .zj10
    mov si, st_s_nbuy
    or bl, bl                   ; (28.11.11) no role at a market: contraband
    jnz .zj10                 ; the station's faction bans - BANNED HERE
    mov si, st_s_kban           ; (and where to go instead)
    call st_dcat
    jmp st_kbsay
.ns:
    mov si, st_s_knwnt          ; (28.12.6: a settlement buys its one good)
    call st_surf0
    jne st_dcat
    jmp short .o
.bd:
    cmp al, ah
    jbe .o
    mov [st_t3 + 1], ah
.o:
    mov si, st_s_sell           ; SELL n NAME vCR
    call st_dcat
    mov al, [st_t3 + 1]
    call st_dnumsp
    call st_dname
    call st_dsp
    call st_dsval
    mov si, st_s_cr2
    jmp st_dcat

; st_dname - st_t3's item's name (10 at most); st_dval - its stack's value
st_dname:
    call st_item3
    mov cx, 10
    jmp st_dcatn
st_dsval:                       ; ...SELL's: what this station pays for it
    mov al, [st_t3]             ; (28.5: a trade good docked, tr_xsale's sum
    call st_trgi                ; of the units' bids)
    jc .o
    mov ah, bl
    call st_tpoi
    mov bx, [st_lvl]
    mov cl, [st_t3 + 1]
    mov si, 2
    call st_trcall
    xor dx, dx
    jmp st_dnum32
.o:
    mov bl, [st_t3]
    call st_sunit
    mov cl, [st_t3 + 1]
    xor ch, ch
    mul cx
    jmp st_dnum32
st_dval:
    call st_item3
    mov al, [st_t3 + 1]
    xor ah, ah
    mul word [si + 18]
    jmp st_dnum32

; st_db's appenders: a string, CX characters at most, a space, a character,
; a number
st_dcat10:                      ; DS:SI, ten characters at most
    mov cx, 10
    jmp short st_dcatn
st_dcr:                         ; ' CR' (size pass 3: the pair once)
    mov si, st_s_cr2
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
st_dnumsp:                      ; AX's digits and a space (size pass 3)
    call st_dnum
    jmp short st_dsp
st_dcatsp:                      ; SI's string and a space (size pass 3)
    call st_dcat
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
st_ecr:                         ; an entry live with a NEW bank: DX:AX the bank, ES STATE
    mov byte [st_eok], 1
    mov byte [st_enw], 1
st_bank:                        ; DX:AX the bank, ES STATE (size pass 3)
    call st_ess
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    ret
st_efee:                        ; ...the new bank the fee less
    call st_ecr
    sub ax, [st_ffee]
    sbb dx, 0
st_eset:
    mov [st_enew], ax
    mov [st_enew + 2], dx
    ret
st_dneed:                       ; (size pass 3) NEED and the fee
    mov si, st_s_need
st_dfee:                        ; SI's words, then the fee and SI = ' CR'
    call st_dcat
    mov ax, [st_ffee]
    call st_dnumw
    mov si, st_s_cr2
    ret
st_e0:                          ; an ENTRY's answer cleared (none live, no
    xor ax, ax                  ; line): AX 0
    mov [st_eok], al
    mov [st_enf], al
    mov [st_enw], al
    mov word [st_ewhy], st_fwb
    mov [st_db], al
    ret
st_d10l:                        ; SI's ten cells onto st_db, put as the left
    call st_dcat10              ; half, st_db cleared
    call st_lput
    jmp st_dclr
st_tclrd:                       ; st_tb/st_ta cleared over the detail line's
    call st_lydn                ; cells but one (AT_VAL)
    dec cx
    mov al, AT_VAL
    jmp st_tclr
st_dnsl:                        ; AL, then '/'
    xor ah, ah
st_dnwsl:                       ; AX, then '/'
    call st_dnumw
    mov al, '/'
    jmp st_dch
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
    call st_tclrv
    mov si, st_s_tlrn           ; (20.16.3) the dock's NOTE until a key
    cmp byte [st_dnote], 0
    je .zs11
.zj11: jmp .f
.zs11:
    mov si, st_s_fpop           ; (19.18.14: the popup's own; on SELL's
    cmp byte [st_popu], 0       ; grid ENTER:SELL ESC:BACK, 19.12.2)
    je .np
    call st_scr0
    je .zj11
    mov si, st_s_fqsel          ; (19.18.15: SELL's quantity)
    jmp .f
.np:
    mov si, st_s_finv
    call st_scr0
    jne .s
    call st_tab0                ; (SHIP, PARTS: nothing to eject)
    je .f
    mov si, st_s_ftab
    cmp byte [st_tab], 1
    je .f
    mov si, st_s_fpar
    jmp short .f
.s:
    mov si, st_s_fstn
    cmp byte [st_foc], 0
    jne .s1
    cmp byte [st_sel], M_REARM  ; (19.18.15) the cursor on a live REARM:
    jne .b                      ; its quantity's keys
    mov al, M_REARM
    call st_ent
    mov si, st_s_frearm
    call st_eok0
    jne .f
    jmp short .b
.s1:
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
    jmp st_foot1                ; (the keys' line: the core's, rrstnc.inc)
.b:
    mov si, st_s_fbask          ; (the owner, 2026-12-12) B's HINT where a
    mov al, [st_kbhv]           ; back room may be asked after or is open:
    cmp al, 1                   ; B:ASK AROUND, B:BACK ROOM - inverted, not
    je .bh                      ; a menu row
    mov si, st_s_fbk
    cmp al, 2
    je .bh
    mov si, st_s_fstn
    jmp short .f
.bh:
    mov al, AT_SEL
    jmp st_foota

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
    call st_lyrx                ; a tab's PAGE: the strip right of the gutter
    add ax, 3
    mov cx, ax
    add cx, 5
    mov bx, [si + LT_Y0]
    mov dx, [si + LT_RY1]
    sub dx, bx
    call st_spanbg
    mov di, st_cpg              ; (its rows' cache: nothing shown)
    mov cx, 24 * 41
    call st_ffw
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
    call st_lydn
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
    call st_lyb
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
    call st_lydn                ; (through the row's cache: a cursor move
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
    call st_lydn
    dec cx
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
    call st_lrq
    jc .z
    cmp ax, [st_t3]
    jne .z
    call st_picput
    jmp short .z
.bar:
    call st_bar
.z:
    call st_th8
.x:
    ret

; st_bar - a BAR row: its label (cells 0-3) and value (the last 8) put, the
; bar between - [st_bv] of [st_bm] in the value's ink, the rest in the
; hull's - black above and below it; every pixel once
st_bar:
    call st_lyb
    mov ax, [bx + LT_RX]
    add ax, 8
    mov bx, [st_ry]
    mov cx, 4
    call st_tput0
    call st_lydn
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
    call st_tput0
    call st_lyb                 ; the bar: [RX + 40, the value's x)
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
    call st_lyb
    add ax, [bx + LT_Y0]
    ret

; st_llr -> AX = the LIST's rows over the detail panel (the panel's first
; row less the gap: 19.14.5)
st_llr:
    call st_lrq
    pushf
    push bx
    call st_lyb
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
st_dcatl:                       ; SI's string appended, then the left part put
    call st_dcat
st_lput:
    mov si, st_db
    xor di, di
    jmp short st_rp1
st_dbrput:                      ; (size pass 3: st_db's, SI set once)
    mov si, st_db
st_rput:
    call st_slen                ; (keeps SI)
    call st_lyb
    mov di, [bx + LT_DN]
    dec di
    sub di, cx
st_rp1:
    call st_lydn
    dec cx
    mov al, AT_VAL
    jmp st_tat
st_lputc:                       ; (size pass 3) the line put, st_db cleared
    call st_lput
st_dclr:
    mov byte [st_db], 0
    ret

; st_pgline - a page's row [st_t3] into st_tb/st_ta (rrship.ship_page,
; parts_page) -> AL = 0 text, 1 a bar (st_bv, st_bm), 2 nothing (the
; SHIP picture's)
st_pgline:
    call st_tclrd
    call st_dclr
    mov al, [st_pg]
    cmp al, PG_PARTS
    jne .o
    jmp st_ppline
.o:
    cmp al, PG_OUTFIT
    jne .mk
    jmp st_opline
.mk:
    cmp al, PG_MARKET
    jne .fu
    jmp st_mline
.fu:
    cmp al, PG_FUEL
    jne .ship
    jmp st_fuline
.ship:
    call st_fit
    call st_nbr
    call st_t3bx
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
    call st_lputc
    mov si, st_s_flr
    call st_dcatsp
    call st_ess
    mov al, [es:SHIP + RRS3_FLARES]
    call st_dnum
    jmp short .rx
.pl:
    call st_p4                  ; PLANT n ROUTE, DRV n.nS
    call st_lputc
    mov si, st_s_drv
    call st_dcatsp
    call st_dsec
.rx:
    call st_dbrput
    xor al, al
    ret
.pic:
    mov al, 2
    ret
.gun:
    mov si, st_s_gun
    call st_dcatsp
    mov al, SL_GUN
    call st_slname
    call st_lput
    mov al, SL_GUN
    call st_mkind
    call st_kind
    jmp short .kv
.alt:
    mov si, st_s_alt
    call st_dcatsp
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
    call st_ess
    mov ax, [es:SHIP + RRS3_SHIELD]
    mov dx, [st_fshd]
    jmp short .b
.nrg:
    mov si, st_s_nrg
    call st_ess
    mov ax, [es:SHIP + RRS3_ENERGY]
    mov dx, [st_fen]
.b:
    mov [st_bv], ax
    mov [st_bm], dx
    call st_dcatl
    call st_dclr
    mov ax, [st_bv]
    call st_dnwsl
    mov ax, [st_bm]
    call st_dnumw
    call st_dbrput
    mov al, 1
    ret

; st_pnm - AL = a part slot: its part's name (or STOCK) onto st_db -> BX
; its STNP record (0: stock)
st_pnm:
    call st_ess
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
    push ax
    add al, STN_NIP0            ; (its NAME: its item's)
    call st_itema
    pop ax
    mov ah, STNP_SIZE
    mul ah
    add ax, stn_parts
    push ax
    call st_dcat10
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
    call st_lyb                 ; (19.14.5: the gap under the slots, the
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
    cmp dx, 4                   ; (the arms audit, 2026-12-18) a DRIVE part
    jne .w0                     ; SETS the spool: its seconds, st_dsec's -
    push bx                     ; (12.7.5.5, the owner 2026-12-18) the QUICKER
    push ax                     ; of it and the class's stock (rd_derive's)
    mov al, [st_ci]
    mov ah, FSS_SIZE
    mul ah
    xchg bx, ax
    pop ax
    cmp al, [RD_STOCK + FSS_drive + bx]
    jb .wq
    mov al, [RD_STOCK + FSS_drive + bx]
.wq:
    pop bx
    call st_dseca
    jmp short .w3
.w0:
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
st_s_pm equ st_s_fmass ; (size pass 3: its tail)
st_s_fplant: db 'PLANT +', 0
st_s_farm:  db 'ARMOUR +', 0
st_s_fshd:  db 'SHIELD +', 0
st_s_fdrv:  db 'DRIVE ', 0
st_s_stock: db 'STOCK', 0
st_s_nopart: db 'NO PART FITTED', 0
st_s_dtrn:  db 'TURN ', 0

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
    mov [st_gy0], ax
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
    ja st_obits.x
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

st_pab:                         ; SI = a label (8 cells), AX/DX two numbers
    push dx
    push ax
    call st_dcat
    pop ax
    call st_dnwsl
    pop ax
    jmp st_dnumw
st_p0:
    call st_ess
    mov ax, [es:SHIP + RRS3_HULL]
    call st_clssi
    mov dx, [si + STNC_HULL]
    mov si, st_s_phull
    jmp short st_pab
st_p1:
    call st_ess
    mov ax, [es:SHIP + RRS3_SHIELD]
    mov dx, [st_fshd]
    mov si, st_s_pshd
    jmp short st_pab
st_p2:
    call st_ess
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
    call st_ess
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
st_dseca:                       ; (AL a drive: a DRIVE part's, st_ppart)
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
    call st_dcates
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
    call st_spanbg              ; above the area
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
    call st_kdash               ; (28.11.10) the hidden cell's frame dashed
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
    and bl, 0Fh
    mov ah, [st_e4 + bx]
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
    call st_clssi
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
    call st_lyb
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
    add ax, [bx + LT_AY]
    mov bx, ax
    mov ax, [st_hcur]
    mov cx, [st_hx1]
    mov dx, 1
    mov byte [st_role], R_FRM
    call st_span
    pop dx
    pop cx
    call st_clssi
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
    jz .y                       ; (CF=0: OR's)
    sub al, 8
    jmp st_inmask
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
    and si, 0Fh
    mov ch, [st_e4 + si]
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
    and bl, 0Fh
    and ah, [st_e4 + bx]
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
    call st_snd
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
    and bl, 0Fh
    mov ah, [st_e4 + bx]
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
st_cellc:                       ; (size pass 3) AL = [st_cur]
    mov al, [st_cur]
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
    jmp .cur
.nb:
    or al, al
    jnz .it
    mov byte [st_ink], R_LAB    ; empty: a dash - (28.11.10) the hidden
    mov si, st_s_dash           ; cell HID
    call .hid
    jne .e1
    mov si, st_s_khid
.e1:
    call .t1
    jmp short .cur
.it:
    mov bl, al
    mov [st_t3], ax
    call st_item
    mov byte [st_kmk], ' '      ; (28.11.10) CONTRABAND a faction holding
    call st_kfmsk               ; this system bans (docked: the station's
    and al, [si + 17]           ; too): '*' in the count's first column
    jz .i0
    cmp bl, STN_NICON0
    jb .i0
    cmp bl, STN_NICON0 + STN_NICONN
    jae .i0
    mov byte [st_kmk], '*'
.i0:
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
    mov al, [st_kmk]
    mov [st_vb], al
    mov si, st_vb
.t2x:
    call .t2
.cur:
    mov al, [st_ccell]          ; THE CURSOR: inverted on the hot paper
    cmp al, [st_cur]
    jne .put
    call st_scr0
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
.hid:                           ; ZF=1: [st_ccell] the hidden cell (28.11.10)
    push es
    call st_thce
    pop es
    cmp al, [st_ccell]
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

; (st_copyall is gone: STN draws on the page ON THE GLASS and nothing flips
; while its rows run (rr_mhold: STN's FRAME alone), and R3D makes both
; pages' views afresh at the close (RRSLH_VIEW), so the hidden page needs
; none of it (19.14.3: the copy was a sixth of a Hercules open). The close
; copies the foot strip it put back (st_close))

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
    call st_snd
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
    call st_bsol.nx             ; (DI a row on)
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
st_s_pwr:   db 'PWR', 0
st_s_sbw:   db 'SBW', 0
st_s_spd:   db 'SPD', 0
st_s_trn:   db 'TRN', 0
st_s_run:   db 'RUN', 0
st_s_kills: db 'KILLS', 0
st_s_crnw:  db 'CR>NEW', 0
st_s_tabs:  db ' HOLD  SHIP  PARTS', 0
st_tabat:   db 1, 5, 7, 11, 13, 18
st_s_dmg:   db 'DMG', 0
st_s_dash:  db ' - ', 0
st_s_dbrk:  db 'BREACHED: REPAIR IT', 0
st_s_msn:   db 'MISSION', 0
st_s_keep:  db 'KEEP', 0
st_s_ej:    db 'EJECT ', 0
st_s_cmsn:  db 'CANCELS ITS MISSION! Y/N', 0
st_s_ckeep: db 'IT IS YOURS. EJECT? Y/N', 0
st_s_yn equ st_s_ckeep + 18 ; (size pass 3: its tail)
st_s_ejd:   db 'EJECTED ', 0
st_s_full:  db 'THE POD IS FULL', 0
st_s_noroom: db 'NO LOOT RECORD FREE', 0
st_s_dchoose: db 'ENTER: CHOOSE A STACK', 0
st_s_dnone: db 'NOTHING TO REPAIR', 0
st_m2 equ st_s_dnone + 11 ; (size pass 3: its tail)
st_s_drep:  db 'REPAIR ALL ', 0
st_s_dleave: db 'ENTER: LEAVE THE DOCK', 0
st_s_nfs:   db 'NOT FOR SALE', 0
st_s_forsale equ st_s_nfs + 4 ; (size pass 3: its tail)
st_s_sell:  db 'SELL ', 0
st_s_nbuy:  db 'NOT BUYING', 0  ; (28.5: a trade good it takes no more of)
st_s_kban:  db 'BANNED HERE', 0 ; (28.11.11: contraband its faction bans)
st_s_kcmp:  db ' MINING CAMP', 0    ; (28.12.6) A SETTLEMENT'S WORDS: the head,
st_s_kfld:  db ' LANDING FIELD', 0  ; LEAVE, the role word (a CAMP's, a
st_s_klift: db 'LIFT OFF', 0        ; COLONY's), the dock's notes
st_s_kdug:  db 'DUG HERE', 0
st_s_kgrw:  db 'GROWN HERE', 0
st_s_kland: db 'LANDED: ', 0
st_s_kcmk:  db 'COLONY MARKET', 0
st_s_kcst:  db 'CAMP STORES', 0
st_s_kscn:  db 'HOLD SCANNED: CLEAN', 0
st_s_kbr:   db 'BACK ROOM: ', 0
st_s_khid:  db 'HID', 0
st_s_knone: db 'NONE', 0
st_s_none equ st_s_knone ; (size pass 3: its tail)
RRTK_SIDETAB                    ; (28.11.12: a faction's back room's ASK)
st_s_knwnt: db "THEY DON'T WANT IT", 0  ; (28.12.6: a settlement's)
st_s_finv:  db 'ENTER:INFO E:EJECT', 0     ; (19.12.2: D is gone, Enter's
st_s_fpar:  db 'ENTER:INFO '                ; the popup's - and on SELL's
st_s_ftab:  db 'TAB I:OUT', 0               ; grid its own Enter sells)
st_s_fstn:  db 'ENTER:CHOOSE ESC:OUT', 0
st_s_fsell: db 'ENTER:INFO ESC:MENU', 0
st_mnames:  dw st_m0, st_m1, st_m2, st_m3, st_m7, st_m4, st_m5, st_m6
st_m7:      db 'REFUEL', 0
st_s_fuel equ st_m7 + 2 ; (size pass 3: its tail)
st_m4:      db 'OUTFIT', 0
st_m5:      db 'MISSIONS', 0
st_m6:      db 'LEAVE', 0
st_s_nomkt: db 'NO MARKET HERE', 0
st_s_slots: db 'GUN    ', 'ALT    ', 'UTIL1  ', 'UTIL2  ', 'SHIELD ', 'PLANT  ', 'DRIVE  ', 'ARMOUR '
st_slpart:  db 5, 2, 3, 4       ; SHIELD, PLANT, DRIVE, ARMOUR: their part slots
st_s_max equ st_s_atmax + 8 ; (size pass 3: its tail)
st_s_need:  db 'NEED ', 0
st_s_armfull: db 'ARMOURY FULL', 0
st_s_tohold: db ' TO THE HOLD', 0
st_s_fitfor: db 'FIT FOR ', 0
st_s_for equ st_s_fitfor + 3 ; (size pass 3: its tail)
st_s_fith:  db 'FIT FROM THE HOLD', 0
st_s_fee:   db 'FEE', 0
st_s_nofit: db ' NOTHING TO FIT', 0
st_s_nowpn: db 'NO WEAPON FITTED', 0
st_s_noutl: db 'NO UTILITY FITTED', 0
st_s_rack:  db 'RACK ', 0
st_s_rsv:   db '  RSV ', 0
st_s_wt:    db 'BEAM', 0, 'GUN', 0, 0, 'BOLT', 0, 'MSL', 0, 0, 'AUTO', 0
st_s_beam   equ st_s_wt     ; (size pass 3: the kinds' words are st_s_wt's)
st_s_gun    equ st_s_wt + 5
st_s_bolt   equ st_s_wt + 10
st_s_msl    equ st_s_wt + 15
st_s_sz:    db 'LMH'
st_s_um:    db 'PASSIVE', 0, 'AUTO', 0, 0, 0, 0, 'ACTIVE', 0, 0, 'TOGGLE', 0, 0, 'HELD', 0, 0, 0, 0
st_s_pick:  db 'ENTER: PICK', 0
st_s_nobuy: db 'NOTHING HERE TO BUY', 0
st_m0 equ st_s_nobuy + 16 ; (size pass 3: its tail)
st_s_fpick: db 'ENTER:PICK ESC:MENU', 0
st_s_fbuy:  db 'ENTER:BUY ESC:BACK', 0
st_s_ffit:  db 'ENTER:FIT ESC:BACK', 0
st_s_fsel2: db 'ENTER:SELL ESC:BACK', 0
st_s_ftake: db 'ENTER:TAKE ESC:BACK', 0
st_s_orem:  db 'REMOVE', 0
st_s_sellf: db 'SELL FOR ', 0
st_s_remf:  db 'TO THE HOLD FOR ', 0
st_s_dout:  db 'ENTER: FIT AND UPGRADE', 0
st_s_nosale: db 'NOTHING FOR SALE', 0
st_s_dmkt:  db 'ENTER: SEE THE MARKET', 0
st_s_buy1:  db 'BUY ', 0
st_s_hfull: db 'HOLD FULL', 0
st_s_wfit:  db 'WILL NOT FIT THIS SHIP', 0   ; (rrship.MKT_NOFIT)
st_s_bay:   db 'EMPTY THE BAY FIRST', 0     ; (19.4.1: a PANNIER's cells)
st_s_fmkt:  db '<>:QTY ENTER:BUY', 0   ; (19.18.15: the quantity)
st_s_fqsel: db '<>:QTY ENTER:SELL', 0
st_s_osell equ st_s_fqsel + 13 ; (size pass 3: its tail)
st_m1 equ st_s_fqsel + 13 ; (size pass 3: its tail)
st_s_frearm: db '<>:QTY ENTER:REARM', 0
st_s_arm equ st_s_frearm + 15 ; (size pass 3: its tail)
st_m3 equ st_s_frearm + 13 ; (size pass 3: its tail)
st_s_noarm: db 'NO MUNITIONS HERE', 0
st_s_nofuel: db 'NO FUEL HERE', 0
st_s_noout: db 'NO OUTFITTER HERE', 0
st_s_nomsn: db 'NO MISSIONS YET', 0
st_s_dmsn:  db 'THE WORK POSTED HERE', 0
st_s_nocr:  db 'NO CREDITS', 0
st_s_rfull: db 'RACKS FULL', 0
st_s_tfull: db 'TANKS FULL', 0
st_s_darm:  db 'REARM ', 0
st_s_dfch:  db 'ENTER: CHOOSE THE FUEL', 0
st_s_tank1: db 'TANK FULL', 0
st_s_nochs: db 'NOTHING CHOSEN', 0
st_s_buyf:  db 'BUY FOR ', 0
st_s_ffuel: db 'ENTER:BUY F:FILL', 0
st_s_jump:  db ' JUMP ', 0
st_s_fsub:  db ' SUB ', 0
st_s_fstk:  db 'CR STOCK ', 0
st_s_crso:  db 'CR SOLD OUT', 0
st_s_sold equ st_s_crso + 3 ; (size pass 3: its tail)
st_s_nojf2: db '  NO JUMP FUEL HERE', 0
st_s_nojf equ st_s_nojf2 + 2 ; (size pass 3: its tail)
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
st_s_routes: db 'BAL', 0, 'SHD', 0, 'WPN', 0
st_s_shd    equ st_s_routes + 4 ; (size pass 3)
%define STN_WORDS               ; the station tables' SECOND part: STN's words
%include "rrstn.inc"            ; (the outlines, OUTFIT's, the detail panel's)
%include "rrstnpan.inc"         ; THE DETAIL PANEL (REGULUS-SPEC 19.18.13)

; THE PAGES AND THE TALKS (REGULUS-SPEC 19.13.4; TLK, slot M5, RR_ABI
; 117-145): the tutorial's pages, the conversation engine and its nodes,
; INTEL's learn and the sites' words - the pages' stage of st_frame
%include "rrtalkd.inc"
%include "rrstnpg.inc"
%define SI_WORDS
%include "rrsitet.inc"
%define IN_NOSENT               ; (in_sent: SCR's, its row 4 - st_nvx)
%define RRHOPS_NOHASH           ; (in_hash: NAV's, through its peer row - st_nvx)
%include "rrintel.inc"
%define MS_ENDNAV               ; (ms_end: NAV's, through its peer row - st_nvx)
%define MS_PLACE                ; (24: the missions - placement, the log, a
%define MS_NAME                 ; DOCK step's kind, ms_load; 24.9: the board's
%define MS_RAM                  ; names)
%include "rrmsnc.inc"
%include "rrtalk.inc"
%include "rrstnk.inc"           ; (28.11, C1) contraband: the hidden cell, the six ops

; THE STATION CORE (REGULUS-SPEC 19.13.3; STC, slot M6, RR_ABI 124-145: one
; copy STN and TLK far-called): the view's drawing, the items, the hold and
; the fitted ship, the station record, the derived ship - STN's own source
; again, called near (19.13.4)
%include "rrstnc.inc"
%include "rrderive.inc"

; STN'S EXPORTS (REGULUS-SPEC 12.7.13.1, RR_ABI 147; the shared-RAM plan's
; F1): THE DERIVED SHIP for FLT, which far-calls it through RRC_LSTN at a
; CONTINUE's setup and on RRSL_PSTAT 2 - STN RESIDENT then (THE MODULE
; BLOCK) but loaded only from the first hold, so the routine is image-only:
; it reads STN's tables (the stock blocks, rrw_rec, stn_upfit, rrdtab.inc's)
; and writes ES:DI in STATE and the caller's stack, nothing of STN's. A row
; is entered with DS = the CALLER, whose rr_ctx is at NVX_CTX as STN's
; (seven verbs each), so it reads STN's data segment out of the caller's
; link, runs the routine with DS = STN as inside STN, and gives DS back.
; Row 0 is reached through the link's first two words, a far pointer; an
; export appended later needs a far pointer of its own (rrnavx.inc's form).
;   FLT:  call far [rr_ctx + RRC_LSTN]   ; DS = FLT, ES = STATE, DI = block
;   STN:  push ds / mov ds, [NVX_CTX + RRC_LSTN + 4] / call / pop ds / retf
    times (rr_ctx - $$) - NVX_CTX db 0 ; (rr_ctx at NVX_CTX in STN and FLT
    times NVX_CTX - (rr_ctx - $$) db 0 ; alike: either TIMES is negative, and
                                ; the build fails, if not)
stx_jt:
    push ds                     ; 0: rd_derive (AL = putil; clobbers AX BX CX
    mov ds, [NVX_CTX + RRC_LSTN + 4]    ; DX SI BP, as near)
    call rd_derive
    pop ds
    retf

; NAV'S ROWS FOR STN (size pass; rrnavx.inc): sr_find and sr_make (its state
; rows), in_hash, ms_end, ms_sfree and ms_sfind (its peer rows) are NAV's,
; far-called - NAV is
; RESIDENT whenever STN runs and LOADED in the one row that runs STN, the
; hold (rule 2: ms_end runs on NAV's DS, its strings and its context
; block's SCENE). DS = ours, ES = STATE; each keeps and gives back what
; NAV's routine does (the far pointer is made afresh at each call: no bind)
%define NVX_PEER
%include "rrnavx.inc"
sr_find:
    push ax
    mov ax, NVX_OSFIND
    jmp short st_nvx
sr_make:
    push ax
    mov ax, NVX_OSMAKE
    jmp short st_nvx
in_hash:
    push ax
    mov ax, NVX_OHASH
    jmp short st_nvx
ms_sfree:
    push ax
    mov ax, NVX_OSFREE
    jmp short st_nvx
ms_sfind:
    push ax
    mov ax, NVX_OSFIND2
    jmp short st_nvx
in_sent:                        ; (rrintel.inc's: SCR's, its row 4 - SCR
    push ax                     ; loaded in the hold too; a STATE row)
    mov ax, 4 * STN_NTRROW
    add ax, [rr_ctx + RRC_LSCR]
    mov [st_nvfp], ax
    mov ax, [rr_ctx + RRC_LSCR + 2]
    jmp short st_nvx2
ms_end:
    push ax
    mov ax, NVX_OMEND
st_nvx:
    add ax, [rr_ctx + RRC_LNAV]
    mov [st_nvfp], ax
    mov ax, [rr_ctx + RRC_LNAV + 2]
st_nvx2:
    mov [st_nvfp + 2], ax
    pop ax
    call far [st_nvfp]
    ret

st_hpat:    db 0AAh, 0, 0AAh, 055h, 0FFh, 0FFh  ; the hull's rows: 1bpp's 25%
                                ; dots, CGA's checker, mode 0Dh's flat navy
st_ulamp:                       ; a utility kind's lamp, its cooldown 0
    db 0, RRUL_MNT, RRUL_JAM, RRUL_BRN, 0, RRUL_THS, 0, 0, RRUL_RPV
    times 7 db 0
st_s_tnk:   db ' TANKER', 0, 0  ; (F2, 17.8.2: the tanker's name, 9 bytes as
                                ; st_s_stn - st_srec copies it)
    STN_CTABLES                 ; (19.18.16) the record's: level, jump fuel's
                                ; odds and amounts, the goods

    RR_MODULE_END ST_BSS        ; (the bss chain, rrstnb.inc)
