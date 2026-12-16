; =============================================================================
; os8088 - apps/regulus/rrscrt.inc - SCR's TALK OPENERS (REGULUS-SPEC 20.6 -
; 20.8): IN A RUN a hail is a CONVERSATION on STN's engine (mode HOLD, the
; talk block in STATE, RRST_PGREQ 2), not the viewfinder's. Included by
; rrscr.asm, with rrstnrec.inc (the run's station table: the GREET bit).
; =============================================================================

; nv_tkopen - AL = the talk's first node (RRTK_*), AH = the speaker
; (RRTS_*), BL = its id, DX = V0: the talk block written, RRST_PGREQ 2, the
; console form down, mode HOLD asked for
nv_tkopen:
    mov es, [rr_ctx + RRC_STATE]
    mov [es:RRST_TALK + RRTB_NODE], al
    mov [es:RRST_TALK + RRTB_SPK], ah
    mov [es:RRST_TALK + RRTB_SID], bl
    mov byte [es:RRST_TALK + RRTB_OUT], RRTE_NONE
    mov [es:RRST_TALK + RRTB_V0], dx
    mov word [es:RRST_TALK + RRTB_V1], 0
    mov byte [es:RRST_PGREQ], PGREQ_TALK
    call nv_hdrop               ; (the hail answered)
    call nv_cclose
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_HOLD], 1
    mov al, RRMO_HOLD
    jmp nv_mreq
PGREQ_TALK  equ 2               ; (STN's PGK_TALK)

; nv_gas - THE GAS CLOUD'S TALK (RR_SIMVER 53, 17.8.2): SYSTEM's frame, NAV
; in an AREA with the fuel event FE_GAS (the roll's drop-out) and no talk
; outcome waiting on FLT's tick - the talk GAS (topic STORY, nobody
; speaking). Its one answer, FILLSUB, is EVT_TALK 3: the tank full, the
; event over. An ENCOUNTER TALK FROM A DROP-OUT: a NAV state the drop-out
; leaves, read by SCR's frame, which opens the talk as a hail's answer does
nv_gas:
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [es:NV + NVB_FSTATE], NVFE_GAS
    jne .x
    cmp byte [es:NV + NVB_MODE], NM_AREA
    jne .x
    mov es, [rr_ctx + RRC_SCENE]
    cmp byte [es:RRSL + RRSL_TALK], 0
    jne .x                      ; (answered: FLT's tick has not taken it)
    mov ax, RRTK_GAS | RRTS_NONE << 8
    xor bx, bx
    xor dx, dx
    jmp nv_tkopen
.x:
    ret

; nv_greeted - BL = a station's POI -> CF=1 it has hailed you this run (its
; entry's RRFS_GREET), or this is no run; CF=0 not yet. ES = STATE
nv_greeted:
    push bx
    call nv_grun
    pop bx
    jc .x                       ; (no run: as greeted - no talk)
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov ah, bl
    call sr_find
    jc .no                      ; (no entry: not greeted)
    test byte [es:di], RRFS_GREET
    jz .no
    stc
.x:
    ret
.no:
    clc
    ret

; nv_tkstn - BL = a station's POI: its FIRST-DOCKING HAIL (20.7) when it has
; not hailed you this run -> CF=0 the talk opened; CF=1 greeted (or no run):
; the caller docks, or shows the viewfinder, as before. THE TALK is the
; station's FACTION's (REGULUS-SPEC 21.3: its POI record's byte 10, topic
; HAILS), and which of its three hails the station's own hash's: node
; HAIL1 + (mix(seed, poi + 1) >> 8) mod 3 - the scan templates' hash
nv_tkstn:
    push bx
    call nv_greeted
    pop bx
    jc .x
    call nv_news                ; (21.15.7) its NEWS, TF_NEWS (DX the seed)
    mov al, bl
    xor ah, ah
    inc ax
    push bx
    call nv_texp.mix
    pop bx
    mov al, ah
    xor ah, ah
    mov cl, RRTK_FHAILS
    div cl
    mov cl, ah                  ; CL = the variant
    call nv_tkfac
    mov ah, RRTS_STN
    xor dx, dx
    call nv_tkopen
    clc
.x:
    ret

; nv_news - (REGULUS-SPEC 21.15.7, the owner 2026-12-13) BL = a station's
; POI, ES = STATE: the run's talk flag TF_NEWS (RRRN_TFLAGS, RRTK_TFNEWS) set
; when the station HAS NEWS - hi(mix(the system's seed, RRTK_NEWSALT << 8 |
; poi)) < RRTK_NEWSRATE, about one station in three (rrtalk.station_news) -
; else cleared: the first hail's ANY NEWS? (CLEARED's `ifnews`) is hidden
; without it. Per station and run, the same at every hail and reload; no
; save state (the flag is made again at each first hail). -> DX the
; system's seed. Keeps BX; clobbers AX CX
nv_news:
    mov dx, [es:SY + 10]
    mov al, bl
    mov ah, RRTK_NEWSALT
    call nv_texp.mix
    and byte [es:RRST_RUN + RRRN_TFLAGS + 1], 0FFh - (1 << (RRTK_TFNEWS - 8))
    cmp ah, RRTK_NEWSRATE
    jae .x
    or byte [es:RRST_RUN + RRRN_TFLAGS + 1], 1 << (RRTK_TFNEWS - 8)
.x:
    ret

; nv_tkreh - BL = a station's POI, greeted: in a run, C on its hail is its
; faction's RE-HAIL (21.3: the node after the three hails) -> CF=0 opened;
; CF=1 no run: the viewfinder's, as before
nv_tkreh:
    push bx
    call nv_grun
    pop bx
    jc .x
    mov cl, RRTK_FHAILS
    call nv_tkfac
    mov ah, RRTS_STN
    xor dx, dx
    call nv_tkopen
    clc
.x:
    ret

; nv_tkfac - BL = a station's POI, CL = a node past its faction's HAIL1,
; ES = STATE -> AL = the node (rrtk_fstn: a faction past the table is
; NOBODY's). Keeps BX
nv_tkfac:
    push bx
    xor bh, bh
    mov ch, cl
    mov cl, 4
    shl bx, cl
    mov bl, [es:SYP + bx + 10]
    cmp bl, RRTK_NFAC
    jb .f
    xor bl, bl
.f:
    xor bh, bh
    mov al, [rrtk_fstn + bx]
    add al, ch
    pop bx
    ret

; nv_ktalk - C on a hail, BL = its kind (RRT_TK_*), DL = its POI: in a run a
; station's hail is the talk - its hail not yet answered, else its re-hail;
; a GATE's (17.12.7) the gate controller's, talk GATE, the gate speaking
; -> CF=0 opened; CF=1 the viewfinder's, as before (and any other POI's:
; no station talk for a planet or a gate)
nv_ktalk:
    cmp bl, RRT_TK_PIRATE
    je nv_tkpir
    cmp bl, RRT_TK_HAIL
    jne .no
    push bx
    call nv_ggate               ; (17.12.7) HERE a run's GATE (ES = STATE)
    mov bl, dl
    jnc .g
    call nv_bx16             ; ...else a STATION's talk, or none
    cmp byte [es:SYP + bx + 5], NVK_STATION
    stc
    jne .y
    mov bl, dl
    call nv_tkstn
    jnc .y
    call nv_tkreh
.y:
    pop bx
    ret
.g:
    mov ax, RRTK_GATE | RRTS_STN << 8   ; THE GATE CONTROLLER: one talk,
    xor dx, dx                  ; every faction's (the owner: "a single
    call nv_tkopen              ; dialog ... if that makes it cheaper")
    clc
    jmp short .y
.no:
    stc
    ret

; nv_tkpir - C on a pirate's hail: in a run, an enemy there - its talk its
; PILOT's FACTION's parley (20.8, 21.3: rrtk_pfac, rrtk_fpar; topic PARLEY),
; its pilot speaking: HOLDING (a parley: FLT's block, rrsim AI_HOLD) its
; first node, V0 its DEMAND by the node's danger tier and its roll; else (20.8.3, a fight
; already on) the next, BUSY (rrtalk.pirate_talk) -> CF=0 opened; CF=1 the
; viewfinder's, as before (no run, no enemy)
nv_tkpir:
    push bx
    push dx
    call nv_grun
    pop dx
    pop bx
    jc .x
    test byte [es:FS_flags], FSF_ENEMY
    jz .no
    mov bl, [es:RRST_SYS + 13]  ; THE DEMAND: by the tier (rrnav.DEMAND)
    cmp bl, 7
    jbe .t
    mov bl, 7
.t:
    xor bh, bh
    shl bx, 1
    mov dx, [nv_demand + bx]
    push dx                     ; THE ROLL (20.8.1, rrnav.demand): + d x r
    mov ah, [es:RRST_RUN + RRRN_NODE]   ; / 100, r the high nibble of
    mov al, [es:FS_epilot]      ; in_hash(gseed, (NODE << 8 | pilot ^
    xor al, NV_DSALT            ; NV_DSALT) ^ JUMPS << 3): 0..15%, this
    mov dx, [es:RRST_RUN + RRRN_JUMPS]  ; interception's (a replay, a
    shl dx, 1                   ; reload, C again: the same)
    shl dx, 1
    shl dx, 1
    xor dx, ax
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    call tr_mix
    call tr_lcg
    mov cl, 4
    shr ah, cl
    mov al, ah
    xor ah, ah
    pop bx                      ; (BX = d)
    push bx
    mul bx                      ; (d x r <= 320 x 15: DX 0)
    mov cl, 100
    div cl
    xor ah, ah
    pop dx
    add dx, ax
    mov bl, [es:FS_epilot]
    push bx
    xor bh, bh
    cmp bl, RRTK_NPID
    jb .p
    xor bl, bl
.p:
    mov bl, [rrtk_pfac + bx]
    mov al, [rrtk_fpar + bx]
    pop bx
    cmp byte [es:FS_ai], FAI_HOLD   ; (20.8.3) not holding: BUSY, the
    je .h                       ; parley's second node (the owner's "hailed
    inc ax                      ; by Spork ... the bribe text is Krag")
.h:
    mov ah, RRTS_PILOT
    call nv_tkopen
    clc
.x:
    ret
.no:
    stc
    ret
nv_demand:  dw NV_DEMAND0, NV_DEMAND1, NV_DEMAND2, NV_DEMAND3
            dw NV_DEMAND4, NV_DEMAND5, NV_DEMAND6, NV_DEMAND7

; ne_scr - every SYSTEM and JUMP frame (nv_hupd): an ENCOUNTER's ship there
; and not yet hailed: its hail; an ENCOUNTER fired with no
; ship (NAV's NE, REGULUS-SPEC 23.7; E1's EF_ATONCE events) and the drop-out
; done - its talk opened, nobody speaking (topic STORY), V0 the record's; the
; state taken (NES_NONE: it opens once)
ne_scr:
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [es:NE_STATE], NES_SHIP
    je .s
    cmp byte [es:NE_STATE], NES_TALK
    jne .x
    cmp byte [es:NV + NVB_MODE], NM_AREA
    jne .x
    mov byte [es:NE_STATE], NES_NONE
    mov al, [es:NE_NODE]
    mov ah, RRTS_NONE | RRTS_ENC    ; (the chunk's talk: 23.14.4)
    xor bx, bx
    mov dx, [es:NE_V0]
    jmp short ne_tk.op
.s:                             ; ITS SHIP THERE: it HAILS, once - the pilot's
    test byte [es:NE_TRIG], NET_HAILED  ; hail (`<NAME> C:ANSWER`, the
    jnz .x                      ; pirate's kind: nv_ntext names FS_epilot),
    test byte [es:FS_flags], FSF_ENEMY  ; raised as an interception's is
    jz .x                       ; (a CIVIL ship raises no CONTACT, so no
    cmp byte [es:NV + NVB_MODE], NM_AREA    ; hail of its own)
    jne .x
    or byte [es:NE_TRIG], NET_HAILED
    test byte [es:NE_TRIG], NET_ATONCE  ; (23.7, 24.2: an AT-ONCE record's
    jnz ne_tk                   ; ship - a mission step's - opens its talk
    mov bx, RRT_TK_PIRATE       ; now, as C would; the hail never raised)
    mov ax, NVP_PDELAY
    jmp nv_hset
.x:
    ret

; ne_tk - C (nv_kcomm): a live ENCOUNTER's ship there (NES_SHIP and the
; enemy present) - its talk, its PILOT speaking (topic PARLEY), V0 and V1 the
; record's -> CF=0 opened; CF=1 none. Every C while it is there opens it
; again, as a parley's does
ne_tk:
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [es:NE_STATE], NES_SHIP
    jne .no
    test byte [es:FS_flags], FSF_ENEMY
    jz .no
    call nv_hdrop               ; (its hail answered)
    mov al, [es:NE_NODE]
    mov ah, RRTS_PILOT | RRTS_ENC
    mov bl, [es:FS_epilot]
    mov dx, [es:NE_V0]
.op:
    push word [es:NE_V1]
    mov cl, [es:NE_MSN]         ; (24.6) A STEP'S TALK: the link's RRSL_MSN,
    inc cx                      ; its slot + 1 (0FFh: 0, none)
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_MSN], cl
    pop es
    call nv_tkopen
    mov es, [rr_ctx + RRC_STATE]
    pop word [es:RRST_TALK + RRTB_V1]
    clc
    ret
.no:
    stc
    ret

; nv_dscan - (REGULUS-SPEC 28.11.6, C1) THE DOCKING SCAN at a run's
; approach to station BL (BH 0), ES = STATE: the link's RRSL_SREQ written
; afresh; when the station's faction bans something, its standing is above
; REP_BAR and hi(in_hash((NODE << 8 | 0C0h | poi) ^ JUMPS << 3)) is under
; DOCK_ODDS[law] (+ SCAN_STAND a point of standing below 0 at a lawful
; faction's, 28.11.16; at most 255) THE FIND runs for it: something found,
; CUSTOMS opens (speaker RRTS_BACK, V0 the fine, V1 the units) -> CF=0;
; nothing, RRSQ_SCAN (the note HOLD SCANNED: CLEAN) -> CF=1, the dock goes
; on (and no scan -> CF=1). Keeps BX
nv_dscan:
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SREQ], 0
    pop es
    push bx
    call tr_here                ; (the law, ES = STATE)
    pop bx
    push bx
    mov si, bx
    mov cl, 4
    shl si, cl
    mov al, [es:SYP + si + 10]  ; the station's faction
    and al, 7
    mov [nv_sfac], al
    call tr_fban
    or ax, ax
    jz .on0                     ; (bans nothing: no scan)
    mov bl, [nv_sfac]           ; (its standing, ms_stand's read)
    mov al, [es:RRST_RUN + RRRN_STAND - 1 + bx]
    pop bx
    push bx
    cmp al, TR_REPBAR
    jle .on0                    ; (BARRED: it refuses anyway, 24.10)
    pop bx
    mov dl, al                  ; DL = the standing
    push bx
    mov bl, [tr_lw]
    xor bh, bh
    mov cl, [tr_dodd + bx]      ; THE ODDS
    mov bl, [nv_sfac]
    cmp byte [tr_law + bx], 1
    pop bx
    jb .dr
    or cl, cl
    jz .dr
    or dl, dl
    jns .dr
    neg dl                      ; + SCAN_STAND x the deficit, to 255
    mov al, TR_SSTAND
    mul dl
    add al, cl
    adc ah, 0
    mov cl, al
    or ah, ah
    jz .dr
    mov cl, 0FFh
.dr:
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_SMUG], RRPM_SMUG
    jz .dr1                     ; (15.10.3) SMUGGLER: the odds halved
    shr cl, 1
.dr1:
    mov ah, [es:RRST_RUN + RRRN_NODE]   ; THE DRAW
    mov al, bl
    or al, 0C0h
    mov dx, [es:RRST_RUN + RRRN_JUMPS]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    xor ax, dx
    mov dx, ax                  ; (in_hash: mix(gseed, key), one step more)
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    push cx
    call tr_mix
    call tr_lcg
    pop cx
    cmp ah, cl
    jae .on
    push bx                     ; SCANNED: THE FIND
    call tr_hcell
    mov ah, al
    mov al, [nv_sfac]
    call tr_cfind
    pop bx
    cmp word [tr_cfu], 0
    jne .cu
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SREQ], RRSQ_SCAN
    pop es
.on:
    stc
    ret
.on0:
    pop bx
    stc
    ret
.cu:
    push bx                     ; CUSTOMS, in place of the dock
    mov ax, RRTK_CUSTOMS | RRTS_BACK << 8
    mov dx, [tr_cff]
    call nv_tkopen
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [tr_cfu]
    mov [es:RRST_TALK + RRTB_V1], ax
    pop bx
    clc
    ret

; nv_dland - (REGULUS-SPEC 28.12.5, C1) BL = here (BH 0): in a run, a
; SETTLED planet (rrsurf.inc) - not yet landed on this run (its record's
; RRFS_GREET clear) its GREETING, a talk (speaker RRTS_SETL, topic SIDE:
; rrtk_fset by its kind, one of three by mix(seed, poi + 1)), whose `dock`
; lands; else the landing: RRSL_SREQ RRSQ_LAND, RRSL_STN its POI + 1,
; RRSL_HOLD 2, mode STATION (no docking scan: a landing field has no
; customs) -> CF=0; CF=1 anything else. Keeps BX
nv_dland:
    xor bh, bh
    push bx
    call nv_grun
    pop bx
    jc .x
    call sf_settled
    cmc
    jc .x
    push bx
    call nv_greeted
    pop bx
    jc .ld
    mov dx, [es:SY + 10]        ; THE GREETING: its kind's three, by the hash
    mov al, bl
    xor ah, ah
    inc ax
    push bx
    call nv_texp.mix
    pop bx
    mov al, ah
    xor ah, ah
    mov cl, 3
    div cl
    mov cl, ah
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    shl si, 1
    xor di, di                  ; (a ROCK a CAMP, a WORLD a COLONY)
    cmp word [es:SYP + si + 6], SF_RWORLD
    jb .k
    inc di
.k:
    mov al, [rrtk_fset + di]
    add al, cl
    mov ah, RRTS_SETL
    xor dx, dx
    call nv_tkopen
    clc
    ret
.ld:
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SREQ], RRSQ_LAND
    lea ax, [bx + 1]
    mov [es:RRSL + RRSL_STN], al
    mov byte [es:RRSL + RRSL_HOLD], 2
    mov al, RRMO_STATION
    call nv_mreq
    clc
.x:
    ret

RRTK_FTABLES                    ; (rrtopic.inc: the factions' talks, 21.3)
RRTK_SIDETAB                    ; (28.11.12, 28.12.6: the SIDE topic's tables)
