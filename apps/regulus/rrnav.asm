; =============================================================================
; os8088 - apps/regulus/rrnav.asm - REGULUS RUN's NAV module (slot M2)
;
; THE SYSTEM: Subspace Navigation, the jump and interception (docs/REGULUS-
; SPEC.md 17; docs/plans/REGULUS-NAV-PLAN.md). Wave N4 (and N5's
; interception): this module EQUALS tools/rrnav.py's nav_tick, tick for tick
; - the order of the steps is that function's docstring, and every number is
; rrnav.py's (`rrnav.py emit` -> build/rrgen/rrnav.inc, with the tables and
; the packed system data).
;
;   INIT    the system record (KESTREL, out of the pack in this image) to
;           RRST_SYS and the NAV block (rrnav.nav_init: the area built whole)
;           - unless RRDF_RESUME finds a valid record and block: they stand
;   TICK    nav_tick: keys, timers, a hit, contact, the first tick's turn,
;           the mode's step (AREA: N, J's engage or refusal, the offer;
;           SPOOL: the autopilot through RRSV_SETINP, the departure; JUMP:
;           the ease, an abort, the arrival, the decision points and their
;           draws; DROP: the area built a step a tick), then the selection
;   FRAME   SYSTEM: the area's backdrop into a packet FLT left without one,
;           the marker list (RRSNX, RRSF_NAVX); JUMP: the whole packet;
;           the message line (RRSI_NOTE); PANEL: a viewfinder's planet.
;           The keys, the hails, the panel's forms, the map and the dock
;           screen are NAV's SCREENS, a module of their own (rrscr.asm, slot
;           M3), and the two speak through the LINK in SCENE (RRSL, 17.21)
;
; Register use inside: DS = STATE throughout the tick and the frame (the
; blocks, the record and NAV's derived scratch RRST_NPRIV all lie there), ES
; = this module's own segment for its tables (NP_OWN keeps it), or SCENE
; while a packet is written. The five rules (REGULUS-SPEC 3): no kernel
; call, no call to another module, nothing through CS, no banked segment.
; =============================================================================
    cpu 8086
%include "rrabi.inc"
%include "rrsimeq.inc"

NV_VER      equ 0x0400          ; INFO's answer: Wave N4

; NV_MKLINES 1: the markers ALSO as packet lines (R3D draws no marker
; primitive until Wave N3): PROVISIONAL, so the squares are on the glass now
%ifndef NV_MKLINES
%define NV_MKLINES 1
%endif

%include "rrnavq.inc"

    RR_MODULE RRM_NAV, RRS_M2
        RR_VERB nv_init         ; 0 INIT
        RR_VERB nv_exit         ; 1 EXIT
        RR_VERB nv_info         ; 2 INFO
        RR_VERB nv_test         ; 3 SELFTEST (nothing to test: CF = 0)
        RR_VERB nv_tick         ; 4 RRV_M_TICK
        RR_VERB nv_frame        ; 5 RRV_M_FRAME
        RR_VERB nvx_jt          ; 6 RRV_NAV_XJT (no row calls it: THE
                                ;   EXPORTS' jump table, RRC_LNAV - 17.21.1)
    RR_VERBS_END

nv_info:
    mov ax, NV_VER
    clc
    retf
; nv_svc - AH = a service: RR_SVC's call, once (size pass). DS = ours
nv_svc:
    ; STKBALANCE-OK: RRSV's entry returns with RETF 2, which drops the DS pushed for it (RR_SVC's shape)
    push word [rr_ctx + RRC_SDS]
    call far [rr_ctx + RRC_SVC]
    ret
nv_exit:                        ; (no panel stands past the bracket)
    mov es, [rr_ctx + RRC_SCENE]
    xor al, al
    mov [es:RRSI + RRSI_CONS], al
    mov [es:RRSP + RRSP_SERIAL], al
    clc
    retf

; nv_enter - at a verb's start (DS = ours): ES = ours, DS = STATE, NP_OWN set
nv_enter:
    push ds
    pop es
    mov ds, [es:rr_ctx + RRC_STATE]
    mov [NP_OWN], es
    ret

; =============================================================================
; INIT
; =============================================================================
; SELFTEST is the GENERATOR's door for a host (REGULUS-SPEC 18.15, 18.17),
; DH says which: 0, AX = a seed, DL = a tier -> RRST_SYS is that system's
; record (rrgal.py emit); 1, AX = a galaxy seed -> NEW RUN: the RUN block and
; the home system (rrgal.py newrun); 2, DL = a node of the galaxy in the block
; -> RRST_SYS is its system (rrgal.node_context); 3, CONTINUE on the block's
; saved part as it stands (18.22, rrgal.continue_run); 4, DL = a node -> its
; SITES into RRST_SYS (si_enter, REGULUS-SPEC 22.9); 5, si_tick as a run's
; tick starts it (22.9, 22.10). CF=0. The spine never calls
; it; a host (tests/unit/t_regulus_genmod.py, a MartyPC session) does, on a
; NAV with no flight it cares about
nv_test:
    call nv_enter
    or dh, dh
    jnz .r
    call rg_gen
    jmp short .x
.r:
    cmp dh, 1
    jne .n
    call rg_newrun
    jmp short .x
.n:
    cmp dh, 3
    je .c
    ja .s
    call rg_node
    jmp short .x
.c:
    call rg_cont                ; 3: CONTINUE on the block as it stands (18.22)
    jmp short .x
.s:
    cmp dh, 4                   ; 4: DL = a node - its SITES into RRST_SYS
    jne .t                      ; (si_enter, 22.9); 5: si_tick (22.9, 22.10)
    call si_enter
    jmp short .x
.t:
    call si_tick
.x:
    clc
    retf
nv_init:
    mov bx, 'NV'
    mov ah, RRSV_TRACE           ; (the screens' INIT is SCR's: 17.21)
    call nv_svc
    mov es, [rr_ctx + RRC_SDS]
    mov al, [es:RR_DBG_OFF + RRDB_FLAGS]
    and al, RRDF_RESUME
    mov [nv_rep + NVR_RESUME], al
    mov byte [nv_rep + NVR_INIT], 1
    call nv_enter
    or al, al
    jz .fresh
    cmp word [SY], 'RS'         ; A RETURN DOOR: a valid record and its
    jne .fresh                  ; block stand, and so does the derived
    jmp short .x                ; scratch (STATE outlives the bracket)
.fresh:
    call nv_reinit
.x:
    clc
    retf

; nv_reinit - the record out of the pack, and rrnav.nav_init's block (the
; area built whole at the first CL_LOCAL POI). DS = STATE, ES = ours
nv_reinit:
    mov byte [es:in_due], 1     ; (21.15.5: a save made between a grant and
                                ; its resolution resolves at the first tick)
    mov byte [es:nv_wch + 6], 0FFh  ; (27.7) the first tick retests
    mov ax, [RRST_SCEN + RRSN_SYSSEED]
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .ng
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_CONT
    jz .nr
    call rg_cont                ; CONTINUE (18.22): the saved run's galaxy and
    jmp short .blk              ; node, made once on the way in
.nr:
    call rg_runok               ; NEW RUN (18.17): the galaxy of the seed in
    jnc .blk                    ; the RUN block, its home node's system - not
    call rg_newrun              ; made twice on the way in (rg_runok)
    jmp short .blk
.ng:
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_GEN
    mov bx, rg_gen
    mov ax, [RRST_SCEN + RRSN_SYSSEED]  ; A GENERATED SYSTEM (18.3): SETUP's
    mov dx, 1                   ; context, tier 1 and no faction (18.2)
    jnz .ck
    mov bx, rg_genr             ; else THE REGULUS SYSTEM (18.26.5): its
    mov ax, RG_REGSEED          ; body, its seed, tier 7, THE ORG
    mov dx, 7 | (5 << 8)
.ck:
    cmp word [SY], 'RS'         ; (already made - INIT's, the TICK after it
    jne .g                      ; finds: the same seed, GENVER and context
    cmp byte [SY + 9], RG_GENVER    ; make the same bytes, so it is not
    jne .g                      ; made twice on the way in)
    cmp [SY + 10], ax
    jne .g
    cmp [SY + 13], dx           ; (the tier, the faction)
    je .blk
.g:
    call bx
.blk:
    mov di, NV                  ; the block zeroed
    push es
    push ds
    pop es
    xor ax, ax
    mov cx, (NVB_SIZE + 1) / 2  ; (an odd block: its RRNV_MAX room's next byte too)
    rep stosw
    pop es
    mov word [NP_TAG], 0
    mov word [NP_BTAG], 0
    mov word [NP_RF], 0         ; (and NP_EVT)
    mov byte [NP_NQ], 0
    mov byte [NV + NVB_FLAGS], NVF_START
    mov byte [NV + NVB_KEYS], NV_KEYS
    mov al, 0FFh
    mov [NV + NVB_SEL], al
    mov [NV + NVB_DEST], al
    mov [NV + NVB_TBEST], al
    mov [NV + NVB_LANE], al     ; (no gate's choice, no lane: 18.20)
    mov di, RN_LANE             ; the lane's bookkeeping (RRLN_*): none
    push es
    push ds
    pop es
    xor ax, ax
    mov cx, 8
    rep stosw
    pop es
    mov cl, [SY + 3]            ; here = the first CL_LOCAL POI
    xor ch, ch
    xor bx, bx
.h:
    call nv_poik             ; SI -> POI BX
    call nv_class
    jnz .hl
    inc bx
    loop .h
    xor bx, bx
.hl:
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_SKIRM ; SETUP's SKIRMISH (RR_ABI
    jz .hk                      ; 162, 18.26.5; rrnav.nav_skirm): OPEN SPACE
    call nv_skpos               ; at a random place
    mov si, NP_U
    jmp short .os
.hk:
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_CONT  ; CONTINUE (RR_ABI 104,
    jz .hp                      ; 18.22.1; rrnav.nav_resume): where the last
    mov bl, [RRST_RUN + RRRN_PLACE] ; save was made - its HERE when that is a
    cmp bl, [SY + 3]            ; POI of the record, at the POI's own place;
    jb .hp                      ; else OPEN SPACE at its P, nothing pinned
    mov si, RRST_RUN + RRRN_PLACE + 2
.os:
    mov byte [NV + NVB_HERE], 0FFh
    mov cl, 0FFh
    jmp short .pc
.hp:
    call nv_poi
    mov [NV + NVB_HERE], bl
    mov ax, [si]                ; P = P0 = Ps = its place
    mov [NP_U], ax
    mov ax, [si + 2]
    mov [NP_U + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    mov [NP_U + 4], ax
    mov cl, 0FFh                ; (a local POI: nothing pinned; a body - a
    mov al, [si + 5]            ; CONTINUE's - pinned and near: nav_init)
    call nv_class
    jnz .pl
    mov cl, bl
.pl:
    mov si, NP_U
.pc:
    xor bx, bx
.pw:
    mov ax, [bx + si]
    mov [NV + NVB_P + bx], ax
    mov [NV + NVB_P0 + bx], ax
    mov [NV + NVB_PS + bx], ax
    inc bx
    inc bx
    cmp bx, 6
    jb .pw
    push cx
    call nv_tanks               ; (F1) a run's: the tanks count
    pop ax
    call nv_bstart
    call nv_bfinish
    jmp ne_reset                ; (23.5.4) no encounter live; HERE no arrival

; nv_skpos - SETUP's SKIRMISH (RR_ABI 162, REGULUS-SPEC 18.26.5; normative
; rrnav.skirm_place): NP_U = the player's place, su - an OPEN-SPACE point
; near a random CL_LOCAL POI, toward the sun by 512 + 4 x a draw on x and on
; y, out of every body's box (2 r + 64), up to 8 tries; the generator rrsim's
; on a copy of the scenario's seed (NP_W1; NP_W2 the tries). DS = STATE,
; ES = ours. Clobbers AX BX CX DX SI
nv_skpos:
    mov ax, [RRST_SCEN + RRSN_SEED]
    mov [NP_W1], ax
    mov byte [NP_W2], 8
.try:
    call .dr                    ; the POI: (draw x n) >> 8, on to a local one
    mul byte [SY + 3]
    mov bl, ah
    xor bh, bh
    mov cl, [SY + 3]
    xor ch, ch
.f:
    call nv_poik
    call nv_class
    jnz .lo
    inc bx
    cmp bl, [SY + 3]
    jb .f1
    xor bx, bx
.f1:
    loop .f
    call nv_poi
.lo:
    mov ax, [si]                ; x and y toward the sun, z its own
    call .off
    mov [NP_U], ax
    mov ax, [si + 2]
    call .off
    mov [NP_U + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    mov [NP_U + 4], ax
    xor bx, bx                  ; out of every body's box
.b:
    call nv_poik
    call nv_class
    jnz .bn
    mov cx, [si + 6]
    shl cx, 1
    add cx, 64
    mov ax, [NP_U]
    sub ax, [si]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, cx
    ja .bn
    mov ax, [NP_U + 2]
    sub ax, [si + 2]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, cx
    jbe .in
.bn:
    inc bx
    cmp bl, [SY + 3]
    jb .b
    ret
.in:
    dec byte [NP_W2]
    jnz .try
    ret
.off:                           ; AX = a coordinate, 512 + 4 x draw nearer 0
    push ax
    call .dr
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ah, 2
    mov dx, ax
    pop ax
    or ax, ax
    js .op
    sub ax, dx
    ret
.op:
    add ax, dx
    ret
.dr:                            ; AL = rrsim's draw on NP_W1. Clobbers DX
    mov ax, [NP_W1]              ; (25173 x + 13849: sf_lcg's)
    call sf_lcg
    mov [NP_W1], ax
    mov al, ah
    ret

; nv_tanks - A RUN'S FLIGHT (RRSNF_RUN, the block's 'RN'; rrnav.fuel_set, the
; fuel wave F1, REGULUS-SPEC 17.8.1): the tanks COUNT (NVF_FUEL), their
; capacities the class's (nv_ftank: rrship.jtank_of / stank_of, CROWNS
; level 0), the fuel the SHIP RECORD's when it is set and of this class
; (each at most its capacity), else full - and the run's home node (the
; STRANDED test's). Out of a run the tanks stay 0 and nothing counts.
; DS = STATE, ES = ours. Clobbers AX BX DX
nv_tanks:
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .x
    mov bl, [RRST_SCEN + RRSN_PLAYER]
    cmp bl, NV_NCLASS
    jb .c
    mov bl, 2                   ; (past the classes: CORSAIR, as FLT)
.c:
    xor bh, bh
    shl bx, 1
    mov ax, [es:nv_ftank + bx]  ; AL = the jump tank, AH = the subspace's
    RR_JTANK [RN + RRRN_PERKS + 3] ; (15.10, 27.5) + the CROWNS level's 1 each
    mov [NV + NVB_JCAP], ax     ; (and NVB_SCAP)
    shr bx, 1
    cmp byte [RN + RRRN_SHIP + RRSH_SET], 1
    jne .f
    cmp bl, [RN + RRRN_SHIP + RRSH_CLASS]
    jne .f
    mov dl, [RN + RRRN_SHIP + RRSH_JFUEL]
    cmp dl, al
    jae .j
    mov al, dl
.j:
    mov dl, [RN + RRRN_SHIP + RRSH_SFUEL]
    cmp dl, ah
    jae .f
    mov ah, dl
.f:
    mov [NV + NVB_JFUEL], ax    ; (and NVB_SFUEL)
    mov al, [RN + RRRN_GAL + 1] ; the home node
    mov [NV + NVB_HNODE], al
    or byte [NV + NVB_FLAGS], NVF_FUEL
    mov bx, RN + RRRN_SHIP + RRSH_UTIL  ; (RR_SIMVER 50, 12.7.12) THE ODDS:
    mov al, 16                  ; the record's utilities, sixteenths - x5/4 a
.u:                             ; WARHORN, x3/4 a HUSH (rrnav.odds_byte)
    mov ah, 5
    cmp byte [bx], NV_UWARHORN
    je .m
    mov ah, 3
    cmp byte [bx], NV_UHUSH
    jne .n
.m:
    mul ah
    shr ax, 1
    shr ax, 1
.n:
    inc bx
    cmp bx, RN + RRRN_SHIP + RRSH_UTIL + 2
    jb .u
    cmp al, 16                  ; (x1: the byte 0)
    jne .o
    xor al, al
.o:
    cmp byte [RRST_SCEN + RRSN_PLAYER], NV_CSLIP
    jne .o0                     ; (RR_SIMVER 57, 17.8.3) THE PILGRIM: its
    or al, NV_OSLIP             ; drive slips an interdiction (bit 6)
.o0:
    test byte [RN + RRRN_TALKX], RRTX_TRACK
    jz .o1
    or al, 80h                  ; (20.16.1) A TRACKER on the hull: bit 7
.o1:
    mov [NV + NVB_ODDS], al
.x:
    ret

%include "rrnavm.inc"              ; the arithmetic NAV and its screens share (17.21)
%include "rrgen.inc"               ; the system generator (18, Wave G1)
%include "rrgalg.inc"              ; the galaxy and NEW RUN (18.17, Wave G4)
%include "rrlane.inc"              ; the lane and the arrival (18.20, Wave G6)
%include "rrfuel.inc"              ; jump fuel's stock (F1, 18.20.1; shared with SCR)
%include "rrstnrec.inc"            ; the stations' run records (19.18.10)
%include "rrfacts.inc"             ; the facts of a system seen (21.14)
%include "rrsite.inc"              ; the sites (REGULUS-SPEC 22, RR_ABI 114)
%include "rrencdir.inc"            ; REGULUS.ENC's directory (rrenc.py, 23.14.2)
%define MS_ADV                          ; the missions' log (REGULUS-SPEC 24):
%define MS_OWNDIST                      ; its advance and its endings (MSCALL)
%include "rrmsnc.inc"
%include "rrenc.inc"               ; the encounters (REGULUS-SPEC 23, E1-E3)
%include "rrsurft.inc"             ; (28.12.2) settled()'s numbers...
%include "rrsurf.inc"              ; ...and settled() (NAV's, SCR's, STN's)

; =============================================================================
; THE ARITHMETIC (rrnav.py's integer helpers). DS = STATE
; =============================================================================

; nv_sdiv - DX:AX (s32) / BX (u16, not 0) -> AX, truncated toward zero (the
; caller knows the quotient fits). Clobbers DX
nv_sdiv:
    or dx, dx
    jns .p
    neg dx
    neg ax
    sbb dx, 0
    div bx
    neg ax
    ret
.p:
    div bx
    ret

; nv_wcol - SI -> a world direction, BX = FS_WX + 2 c -> AX = its component c
; in the player's frame, (sum d[a] W[a][c]) >> 14 (to_player; c = 2 is
; view_z). Clobbers CX DX DI
nv_wcol:
    mov ax, [si]
    imul word [bx]
    mov di, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [bx + 6]
    add di, ax
    adc cx, dx
    mov ax, [si + 4]
    imul word [bx + 12]
    add ax, di
    adc dx, cx
    jmp nv_sar14

; nv_unit - SI -> 3 dw, made a unit vector s2.14 in place (unit14). CF=1:
; zero (left as it is). Clobbers AX BX CX DX DI.
; REMEMBERED (N8, REGULUS-SPEC 17.9.4): the last two vectors made and what
; they made (nv_um, ours) - a pure function, so a vector met again is its
; answer copied, exactly. A frame's backdrop asks two every frame whose
; inputs stand for as long as P does - the light at a planet (the records)
; and the eye line from P or the jump's Ps - and each was an isqrt (16
; rounds), three IMULs and three DIVs, ~6k cycles on the 8088
nv_unit:
    push es
    mov es, [NP_OWN]
    mov ax, [si]
    mov bx, [si + 2]
    mov cx, [si + 4]
    mov di, nv_um
.f:
    test byte [es:di + NVUM_OK], 1
    jz .fn
    cmp ax, [es:di]
    jne .fn
    cmp bx, [es:di + 2]
    jne .fn
    cmp cx, [es:di + 4]
    jne .fn
    mov ax, [es:di + 6]         ; met before: its unit vector
    mov [si], ax
    mov ax, [es:di + 8]
    mov [si + 2], ax
    mov ax, [es:di + 10]
    mov [si + 4], ax
    pop es
    clc
    ret
.fn:
    add di, NVUM_SIZE
    cmp di, nv_um + 2 * NVUM_SIZE
    jb .f
    mov di, [es:nv_umnx]        ; not met: made, and kept in the older place
    xor word [es:nv_umnx], NVUM_SIZE
    add di, nv_um
    mov [es:di], ax
    mov [es:di + 2], bx
    mov [es:di + 4], cx
    mov byte [es:di + NVUM_OK], 0
    push di
    call .make
    pop di
    jc .z
    mov ax, [si]
    mov [es:di + 6], ax
    mov ax, [si + 2]
    mov [es:di + 8], ax
    mov ax, [si + 4]
    mov [es:di + 10], ax
    mov byte [es:di + NVUM_OK], 1
.z:
    pop es
    ret
.make:
    push si
    call nv_sq3
    call nv_isqrt               ; (SI and DI are its scratch)
    pop si
    or ax, ax
    jnz .go
    stc
    ret
.go:
    mov bx, ax
    mov di, si
    call .one
    inc di
    inc di
    call .one
    inc di
    inc di
    call .one
    clc
    ret
.one:
    mov ax, [di]
    mov cx, 16384
    imul cx
    call nv_sdiv
    mov [di], ax
    ret

; nv_cross - SI = a, DI = b, BX -> out: (a x b) >> 14 (cross14). The out
; may not be a or b. Clobbers AX CX DX
%macro NV_CR 3                  ; out[%1] = (a[%2] b[%3] - a[%3] b[%2]) >> 14
    mov ax, [si + 2 * %2]
    imul word [di + 2 * %3]
    push dx
    push ax
    mov ax, [si + 2 * %3]
    imul word [di + 2 * %2]
    pop cx
    sub cx, ax
    mov ax, cx
    pop cx
    sbb cx, dx
    mov dx, cx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov [bx + 2 * %1], dx
%endmacro
nv_cross:
    NV_CR 0, 1, 2
    NV_CR 1, 2, 0
    NV_CR 2, 0, 1
    ret

; nv_sin - sin10 of AX (0..512). Clobbers BX
nv_sin:
    cmp ax, 256
    ja .h
    neg ax
    add ax, 256
    jmp nv_cos
.h:
    sub ax, 256
    jmp nv_cos

; nv_atn - AX = a tangent 4.12 -> AX = atan10, rounded up. ES = ours.
; Clobbers BX, CX
nv_atn:
    cmp ax, 4095
    jbe .t
    mov ax, 4095
.t:
    mov cl, 6
    shr ax, cl
    mov bx, ax
    mov al, [es:nv_atan + bx]
    xor ah, ah
    ret

; =============================================================================
; THE SKY (17.3): body_sky, disp_tan
; =============================================================================

; nv_sky - BX = a POI: its TRUE sky from the block's P into NP_TRUE + 10 BX
; (d, L, t) and NP_HAS + BX (0: it is HERE, L = 0). Clobbers all but BX, BP
nv_sky:
    push bx
    call nv_poi
    mov bx, NV + NVB_P
    call nv_pdv
    mov ax, [si + 6]            ; the radius, for t
    mov [NP_W1], ax
    mov si, NP_V
    call nv_sq3
    call nv_isqrt
    pop bx
    push bx
    mov di, bx                  ; DI -> the entry: 10 BX
    shl di, 1
    mov cx, di
    shl di, 1
    shl di, 1
    add di, cx
    add di, NP_TRUE
    cmp ax, NV_L_HERE
    jae .on
    mov byte [NP_HAS + bx], 0
    mov word [di + 6], 0
    pop bx
    stc
    ret
.on:
    mov byte [NP_HAS + bx], 1
    mov [di + 6], ax
    mov bx, ax                  ; d = trunc((v << 14) / L)
%assign nv_k 0
%rep 3
    mov ax, [NP_V + nv_k]
    mov cx, 16384
    imul cx
    call nv_sdiv
    mov [di + nv_k], ax
%assign nv_k nv_k + 2
%endrep
    mov ax, [NP_W1]             ; t = 0FFFFh when (r << 12) >> 16 >= L, else
    mov cx, 4096                ; trunc((r << 12) / L)
    mul cx
    cmp dx, bx
    mov ax, 0FFFFh
    jae .t
    mov ax, [NP_W1]
    mul cx
    div bx
.t:
    mov [di + 8], ax
    pop bx
    clc
    ret

; nv_dtan - AL = a kind, BX = t_true, AH = 1 near -> AX = the tangent it is
; DRAWN at (disp_tan)
nv_dtan:
    cmp al, NVK_SUN
    jne .p
    mov cx, NV_T_SUN_AREA
    or ah, ah
    jz .s
    mov cx, NV_T_SUN_NEAR
.s:
    mov ax, bx
    cmp ax, cx
    jbe .s1
    mov ax, cx
.s1:
    cmp ax, NV_T_SUN_MIN
    jae .x
    mov ax, NV_T_SUN_MIN
.x:
    ret
.p:
    cmp al, NVK_PLANET
    jne .n
    mov cx, NV_T_PLANET_AREA
    or ah, ah
    jz .p1
    mov cx, NV_T_PLANET_NEAR
.p1:
    mov ax, bx
    cmp ax, cx
    jbe .x
    mov ax, cx
    ret
.n:
    mov ax, NV_T_NEB
    ret

; nv_rule - AL = a kind, BX = its drawn tangent -> AX = its angular radius
; for the rule (rule_angle: a sun's is its flare, atan10(2 t)). ES = ours.
; Clobbers BX CX
nv_rule:
    mov cl, al
    mov ax, bx
    cmp cl, NVK_SUN
    jne .a
    shl ax, 1
.a:
    jmp nv_atn

; nv_dirs - the direction tables for the block's P: valid already (NP_TAG
; and NP_P), or built - every POI's true sky, then the area's items over
; them (displayed_dirs). DS = STATE, ES = ours. Clobbers all but BP
nv_dirs:
    cmp word [NP_TAG], 'NP'
    jne .b
    mov ax, [NV + NVB_P]
    cmp ax, [NP_P]
    jne .b
    mov ax, [NV + NVB_P + 2]
    cmp ax, [NP_P + 2]
    jne .b
    mov ax, [NV + NVB_P + 4]
    cmp ax, [NP_P + 4]
    jne .b
    ret
.b:
    xor bx, bx
.s:
    cmp bl, [SY + 3]
    jae .i
    call nv_sky
    inc bx
    jmp short .s
.i:
    jmp nv_disp

; nv_disp - NP_DISP from NP_TRUE and the block's items; the tables marked
; valid for P. Clobbers AX BX CX SI DI
nv_disp:
    push es
    push ds
    pop es
    cld
    xor bx, bx
.t:
    cmp bl, [SY + 3]
    jae .it
    mov si, bx                  ; NP_TRUE + 10 BX -> NP_DISP + 6 BX
    shl si, 1
    mov ax, si
    shl si, 1
    mov di, si
    shl si, 1
    add si, ax
    add si, NP_TRUE
    add di, ax
    add di, NP_DISP
    movsw
    movsw
    movsw
    inc bx
    jmp short .t
.it:
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .v
    mov si, NV + NVB_ITEM
.k:
    mov bl, [si]
    xor bh, bh
    shl bx, 1
    mov di, bx
    shl bx, 1
    add di, bx
    add di, NP_DISP
    push si
    add si, 4
    movsw
    movsw
    movsw
    pop si
    add si, NV_ITEMSZ
    loop .k
.v:
    pop es
    mov word [NP_TAG], 'NP'
    mov ax, [NV + NVB_P]
    mov [NP_P], ax
    mov ax, [NV + NVB_P + 2]
    mov [NP_P + 2], ax
    mov ax, [NV + NVB_P + 4]
    mov [NP_P + 4], ax
    ret

; nv_dptr - BX = a POI -> SI -> NP_DISP + 6 BX. Keeps all but SI
nv_dptr:
    mov si, bx
    shl si, 1
    add si, bx
    shl si, 1
    add si, NP_DISP
    ret
; nv_tptr - BX = a POI -> SI -> NP_TRUE + 10 BX. Keeps all but SI
nv_tptr:
    push bx
    shl bx, 1
    mov si, bx
    shl bx, 1
    shl bx, 1
    add si, bx
    add si, NP_TRUE
    pop bx
    ret

; =============================================================================
; THE AREA (17.4): make_area, a step at a time (the drop-out's ticks) or
; whole (INIT). The block changes only at nv_bpub: a build spread over any
; number of ticks publishes rrnav.make_area's items exactly. DS = STATE, ES =
; ours
; =============================================================================

; nv_bstart - AL = the pinned (and near) POI, 0FFh none: a build for P
nv_bstart:
    mov [NP_BPIN], al
    mov word [NP_BTAG], 'AB'
    mov ax, [NV + NVB_P]
    mov [NP_BP], ax
    mov ax, [NV + NVB_P + 2]
    mov [NP_BP + 2], ax
    mov ax, [NV + NVB_P + 4]
    mov [NP_BP + 4], ax
    xor ax, ax
    mov [NP_BSTG], al
    mov [NP_NC], ax             ; (and NP_CI)
    mov [NP_NK], al
    mov [NP_PN], al
    mov word [NP_TAG], 0        ; the tables are this build's from now
    push es
    push ds
    pop es
    mov di, NP_KEPT             ; (the items' unused rows are zeros)
    mov cx, NV_AREA_ITEMS * NV_ITEMSZ / 2
    cld
    rep stosw
    pop es
    mov al, [NP_BPIN]           ; THE PIN'S DIRECTION (N6): the one the jump
    mov cl, [NV + NVB_NITEM]    ; showed it at - its item's in the area the
    xor ch, ch                  ; jump left (still the block's), else its true
    jcxz .x                     ; one (NP_KEPT's first row's direction, 0)
    mov si, NV + NVB_ITEM
.f:
    cmp [si], al
    je .got
    add si, NV_ITEMSZ
    loop .f
.x:
    ret
.got:
    add si, 4
    mov di, NP_KEPT + 4
    jmp nv_cp3

; nv_bvalid - CF=0 when the running build is for the block's P
nv_bvalid:
    cmp word [NP_BTAG], 'AB'
    jne .n
    mov ax, [NV + NVB_P]
    cmp ax, [NP_BP]
    jne .n
    mov ax, [NV + NVB_P + 2]
    cmp ax, [NP_BP + 2]
    jne .n
    mov ax, [NV + NVB_P + 4]
    cmp ax, [NP_BP + 4]
    jne .n
    clc
    ret
.n:
    stc
    ret

; nv_bfinish - every step left, then nv_bpub
nv_bfinish:
    call nv_bstep
    jnc nv_bfinish
    ; fall through
; nv_bpub - the build's items into the block; the tables valid for P
nv_bpub:
    push es
    push ds
    pop es
    mov si, NP_KEPT
    mov di, NV + NVB_ITEM
    mov cx, NV_AREA_ITEMS * NV_ITEMSZ / 2
    cld
    rep movsw
    pop es
    mov al, [NP_NK]
    mov [NV + NVB_NITEM], al
    mov word [NP_BTAG], 0
    jmp nv_disp

; nv_bstep - one step of the build -> CF=1 when it is done (nothing done)
nv_bstep:
    mov bl, [NP_BSTG]
    cmp bl, 0FFh
    je .done
    cmp bl, 0FEh
    je .place
    cmp bl, 0FDh
    je .cand
    xor bh, bh                  ; THE SKY: two POIs a step
    call .sk
    inc bx
    call .sk
    inc bx
    cmp bl, [SY + 3]
    jb .ns
    mov bl, 0FDh
.ns:
    mov [NP_BSTG], bl
    clc
    ret
.sk:
    cmp bl, [SY + 3]
    jae .skx
    push bx
    call nv_sky
    pop bx
.skx:
    ret
.done:
    stc
    ret
.place:                         ; THE PLACING: a pass a step (a check and
    cmp byte [NP_PN], 0         ; a push), so no tick carries a candidate's
    jne .pp                     ; seven
    mov bl, [NP_CI]
    cmp bl, [NP_NC]
    jb .pl
    mov byte [NP_BSTG], 0FFh
    stc
    ret
.pl:
    inc byte [NP_CI]
    xor bh, bh
    mov bl, [NP_CAND + bx]
    cmp byte [NP_NK], NV_AREA_ITEMS
    jae .pd                     ; four kept: the rest are glare
    call nv_tptr                ; its true direction, seven passes - the
    cmp bl, [NP_BPIN]           ; pinned's as the jump showed it (nv_bstart)
    jne .tr
    cmp word [NP_KEPT + 4], 0
    jne .pi
    cmp word [NP_KEPT + 6], 0
    jne .pi
    cmp word [NP_KEPT + 8], 0
    je .tr
.pi:
    mov si, NP_KEPT + 4
.tr:
    mov di, NP_PD
    call nv_cp3
    mov byte [NP_PN], NV_NUDGE_PASSES + 1
.pp:
    call nv_place
.pd:
    clc
    ret
.cand:                          ; THE CANDIDATES: bodies with a disc, sorted
    xor bx, bx                  ; NP_W3 = their mask
    mov [NP_W3], bx
.c1:
    cmp bl, [SY + 3]
    jae .c2
    cmp byte [NP_HAS + bx], 0
    je .cn
    call nv_poik
    call nv_class
    jz .cb
    cmp byte [si + 15], 0       ; a LOCAL thing with a FORM (17.1.2): on the
    je .cn                      ; sky as a planet is - its ceilings, its glare
    mov al, NVK_PLANET
.cb:
    push ax
    call nv_tptr
    push bx
    mov bx, [si + 8]            ; t_true
    mov ah, 0                   ; near: the pinned POI
    pop cx
    push cx
    cmp cl, [NP_BPIN]
    jne .nr
    inc ah
.nr:
    call nv_dtan
    pop bx
    mov si, bx
    shl si, 1
    mov [NP_TD + si], ax
    pop cx                      ; CL = the kind
    cmp cl, NVK_PLANET
    jne .disc
    cmp ax, NV_T_GLARE
    jb .cn
.disc:
    mov ax, 1
    mov cl, bl
    shl ax, cl
    or [NP_W3], ax
.cn:
    inc bx
    jmp short .c1
.c2:                            ; selection sort by nv_key, ties the lower
    mov byte [NP_NC], 0         ; index (scanned upward, strictly less)
.s1:
    cmp word [NP_W3], 0
    je .s9
    mov word [NP_W1], 0FFFFh    ; the least key...
    mov byte [NP_W2], 0FFh      ; ...and its POI
    xor bx, bx
.s2:
    cmp bl, [SY + 3]
    jae .s3
    mov ax, 1
    mov cl, bl
    shl ax, cl
    test [NP_W3], ax
    jz .s4
    call nv_key
    cmp byte [NP_W2], 0FFh
    je .s5
    cmp ax, [NP_W1]
    jae .s4
.s5:
    mov [NP_W1], ax
    mov [NP_W2], bl
.s4:
    inc bx
    jmp short .s2
.s3:
    mov bl, [NP_W2]
    xor bh, bh
    mov ax, 1
    mov cl, bl
    shl ax, cl
    not ax
    and [NP_W3], ax
    mov al, [NP_NC]
    mov si, ax
    and si, 0FFh
    mov [NP_CAND + si], bl
    inc byte [NP_NC]
    jmp short .s1
.s9:
    mov byte [NP_BSTG], 0FEh
    mov al, [NP_CAND]           ; the pinned is no candidate: its direction
    cmp byte [NP_NC], 0         ; (nv_bstart's) is not left in a row
    je .s10
    cmp al, [NP_BPIN]
    je .s11
.s10:
    xor ax, ax
    mov [NP_KEPT + 4], ax
    mov [NP_KEPT + 6], ax
    mov [NP_KEPT + 8], ax
.s11:
    clc
    ret

; nv_key - BX = a candidate -> AX = its sort key: (i != pin, kind != SUN,
; kind == NEBULA, -t) as bits 15, 14, 13 and 2047 - t. Keeps BX
nv_key:
    call nv_poi
    mov dl, [si + 5]
    mov si, bx
    shl si, 1
    mov ax, 2047
    sub ax, [NP_TD + si]
    cmp dl, NVK_NEBULA
    jne .k1
    or ax, 2000h
.k1:
    cmp dl, NVK_SUN
    je .k2
    or ax, 4000h
.k2:
    cmp bl, [NP_BPIN]
    je .k3
    or ax, 8000h
.k3:
    ret

; nv_place - ONE PASS of make_area's placing for the candidate being
; placed (NP_CAND[NP_CI - 1], NP_PD as nudged so far, NP_PN passes left): a
; check against every kept body - settled: kept; one it cannot be placed
; beside: not kept - else a push from the one it violates most, and, the
; passes spent, not kept. NP_PN is 0 when the candidate is done
nv_place:
    mov bl, [NP_CI]
    xor bh, bh
    mov bl, [NP_CAND - 1 + bx]
    mov [NP_W4], bx             ; NP_W4 = the candidate
    mov ax, [NP_PD]             ; NP_D = it as nudged so far
    mov [NP_D], ax
    mov ax, [NP_PD + 2]
    mov [NP_D + 2], ax
    mov ax, [NP_PD + 4]
    mov [NP_D + 4], ax
    call nv_poik
    mov [NP_JRR + 0], al        ; (borrowed: the candidate's kind)
    mov si, bx
    shl si, 1
    mov bx, [NP_TD + si]
    call nv_rule
    mov [NP_R], ax              ; its angle for the rule
    mov byte [NP_R + 3], 0FFh   ; the worst: none
    xor bp, bp                  ; BP = the kept item k (its offset)
.k:
    mov al, [NP_NK]
    mov ah, NV_ITEMSZ
    mul ah
    cmp bp, ax
    jae .kd
    mov al, [ds:NP_KEPT + bp + 1]   ; need = 2 CONE10 + a_e + a_k
    mov bx, [ds:NP_KEPT + bp + 2]
    call nv_rule
    add ax, [NP_R]
    add ax, 2 * NV_CONE10
    mov [NP_R + 4], ax
    add ax, NV_NUDGE_MARGIN
    cmp ax, 512
    ja .x                       ; it cannot be placed
    mov ax, [NP_R + 4]
    call nv_cos
    push ax
    mov si, NP_D
    lea di, [NP_KEPT + bp + 4]
    call nv_dot
    pop bx
    call nv_over                ; DX:AX = dot - cos
    or dx, dx
    js .kn
    jnz .kp
    or ax, ax
    jz .kn
.kp:
    cmp byte [NP_R + 3], 0FFh
    je .kw
    cmp dx, [NP_W2]
    jg .kw
    jl .kn
    cmp ax, [NP_W1]
    jbe .kn
.kw:
    mov [NP_W1], ax
    mov [NP_W2], dx
    mov ax, bp
    mov [NP_R + 3], al
    mov ax, [NP_R + 4]
    mov [NP_V], ax              ; (the worst one's need)
.kn:
    add bp, NV_ITEMSZ
    jmp short .k
.kd:
    cmp byte [NP_R + 3], 0FFh
    je .keep                    ; settled
    dec byte [NP_PN]
    jz .x                       ; it did not settle
    mov bl, [NP_R + 3]
    xor bh, bh
    lea di, [NP_KEPT + bx + 4]
    mov ax, [NP_V]
    add ax, NV_NUDGE_MARGIN
    call nv_push
    mov ax, [NP_D]              ; (the next pass, the next step)
    mov [NP_PD], ax
    mov ax, [NP_D + 2]
    mov [NP_PD + 2], ax
    mov ax, [NP_D + 4]
    mov [NP_PD + 4], ax
    ret
.keep:
    mov al, [NP_NK]
    mov ah, NV_ITEMSZ
    mul ah
    mov di, ax
    add di, NP_KEPT
    mov ax, [NP_W4]
    mov [di], al
    mov al, [NP_JRR + 0]
    mov [di + 1], al
    mov bx, [NP_W4]
    shl bx, 1
    mov ax, [NP_TD + bx]
    mov [di + 2], ax
    mov ax, [NP_D]
    mov [di + 4], ax
    mov ax, [NP_D + 2]
    mov [di + 6], ax
    mov ax, [NP_D + 4]
    mov [di + 8], ax
    inc byte [NP_NK]
.x:
    mov byte [NP_PN], 0         ; the candidate done
    ret

; nv_over - AX = a dot, BX = a cosine -> DX:AX = their difference (s32).
; Clobbers BX CX
nv_over:
    cwd
    mov cx, dx
    xchg ax, bx
    cwd
    sub bx, ax
    sbb cx, dx
    mov ax, bx
    mov dx, cx
    ret

; nv_push - NP_D turned in the plane of (DI, NP_D) until it is AX (1/1024
; turn) from DI (rrnav.push). DI -> dj (3 dw, STATE). Clobbers all but BP
nv_push:
    push bp
    mov [NP_W3], ax             ; the angle
    mov bp, di                  ; BP -> dj
    mov si, NP_D
    call nv_dot                 ; c = dot14(dk, dj)
    mov [NP_W1], ax
    xor si, si
.u:
    mov ax, [NP_W1]             ; u = dk - (c dj >> 14)
    imul word [ds:bp + si]
    call nv_sar14
    mov bx, [NP_D + si]
    sub bx, ax
    mov [NP_U + si], bx
    inc si
    inc si
    cmp si, 6
    jb .u
    xor cx, cx                  ; |u|, one-norm, under 512?
    xor si, si
.n:
    mov ax, [NP_U + si]
    or ax, ax
    jns .n1
    neg ax
.n1:
    cmp ax, 512
    jae .big
    add cx, ax
    inc si
    inc si
    cmp si, 6
    jb .n
    cmp cx, 512
    jae .big
    xor si, si                  ; (anti)parallel: the axis dj is least
    mov ax, [ds:bp]             ; along, less its part on dj
    or ax, ax
    jns .m0
    neg ax
.m0:
    mov dx, ax                  ; DX = the least |dj| so far, BX its offset
    xor bx, bx
    mov si, 2
.m:
    mov ax, [ds:bp + si]
    or ax, ax
    jns .m1
    neg ax
.m1:
    cmp ax, dx
    jae .m2
    mov dx, ax
    mov bx, si
.m2:
    inc si
    inc si
    cmp si, 6
    jb .m
    mov [NP_W2], bx             ; a (its offset)
    mov di, bp
    mov ax, [di + bx]
    mov [NP_W1], ax             ; dj[a]
    xor si, si
.e:
    mov ax, [NP_W1]             ; u[i] = e[i] - (dj[a] dj[i] >> 14)
    imul word [ds:bp + si]
    call nv_sar14
    neg ax
    cmp si, [NP_W2]
    jne .e1
    add ax, 16384
.e1:
    mov [NP_U + si], ax
    mov bx, [NP_W2]
    inc si
    inc si
    cmp si, 6
    jb .e
.big:
    mov si, NP_U
    call nv_unit
    mov ax, [NP_W3]
    call nv_cos
    mov [NP_W1], ax             ; cs
    mov ax, [NP_W3]
    call nv_sin
    mov [NP_W2], ax             ; sn
    xor si, si
.r:
    mov ax, [NP_W1]             ; dk = (cs dj + sn u) >> 14
    imul word [ds:bp + si]
    mov bx, ax
    mov cx, dx
    mov ax, [NP_W2]
    imul word [NP_U + si]
    add ax, bx
    adc dx, cx
    call nv_sar14
    mov [NP_D + si], ax
    inc si
    inc si
    cmp si, 6
    jb .r
    pop bp
    ret

; =============================================================================
; TICK - AX = the input word: rrnav.nav_tick, its steps in its order
; =============================================================================
nv_tick:
    inc word [nv_rep + NVR_TICKS]
    mov es, [rr_ctx + RRC_SCENE]    ; THE MAP's J (N6; the screens' word in
    cmp byte [es:RRSL + RRSL_MJUMP], 0  ; the link, 17.21): this tick's word
    je .nj                      ; has it, and so does every later stage's
    mov byte [es:RRSL + RRSL_MJUMP], 0  ; (FLT records it) - and the choice
    mov dl, [es:RRSL + RRSL_MCHO]   ; is the selection BEFORE the tick, an
    mov es, [rr_ctx + RRC_STATE]    ; EVENT in FLT's ring (EVT_SELECT, 17.14:
    mov [es:NV + NVB_SEL], dl   ; a record of hold 0, the word id | POI << 8; SHL's
    test byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL  ; F9 writes it as
    jnz .nr                     ; (0, id, 1, POI)). A full ring takes none:
    mov bx, [es:RRST_REC + RRSR_N]  ; it records nothing until a fresh
    cmp bx, RRSR_MAX            ; segment, whose start state has the choice
    jae .nr
    inc word [es:RRST_REC + RRSR_N]
    mov si, bx
    shl si, 1
    add si, bx
    mov byte [es:si + RRST_REC + RRSR_DATA], 0
    mov dh, dl
    mov dl, FEVT_SELECT
    mov [es:si + RRST_REC + RRSR_DATA + 1], dx
.nr:
    and ax, 0BFFFh              ; (the map's Enter engaged it: not also an
    or ax, 2000h                ; Enter rising at an offer this same tick)
    push ax
    mov bx, ax
    mov ah, RRSV_SETINP
    call nv_svc
    pop ax
.nj:
    mov [nv_inp], ax
    mov byte [nv_req], 0FFh     ; no mode asked for
    call nv_enter
    mov [NP_OUT], ax
    mov word [NP_AP], 0FFFFh
    ; 0 a flight not set up yet: a SYSTEM's NEW re-inits the block (FLT's
    ;   setup, this same tick, then takes it into the start state)
    mov al, [RRST_SCEN + RRSN_FLAGS]
    test al, RRSNF_NEW | RRSNF_LOAD
    jz .go
    and al, RRSNF_NEW | RRSNF_SYS
    cmp al, RRSNF_NEW | RRSNF_SYS
    jne .x0
    call nv_reinit
.x0:
    jmp nv_tick_x
.go:
    call in_resolve             ; (21.15.5) THE INTEL granted, stamped
    push es                     ; THE LAUNCH (RR_ABI 72, rrnav.launch): STN's
    mov es, [es:rr_ctx + RRC_SCENE] ; LEAVE asked for it (the link's
    xor bx, bx                  ; RRSL_LAUNCH, the station's POI + 1) -
    xchg bl, [es:RRSL + RRSL_LAUNCH]    ; BEFORE this tick, an EVENT in
    pop es                      ; FLT's ring (EVT_LAUNCH: (0, 7 | POI << 8);
    dec bx                      ; SHL's F9 writes it (0, 7, 1, POI))
    js .nl
    cmp bl, [SY + 3]
    jae .nl
    call nv_launch
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .nl
    mov al, [RN + RRRN_NODE]    ; (21.14) a run's: the system's FACTS as the
    call fa_stamp               ; dock leaves them (what was bought there)
.nl:
    call nv_lpre                ; 0 a run's: the segment, a gate's choice
    call ne_check               ; ...an ARRIVAL's encounter (23.5.5: before
                                ; si_tick sets HERE's bit)
    call si_tick                ; ...and its sites (22.9, 22.10)
    call nv_watch               ; (27.7) STRANDED's retest
    ; 1 the keys
    mov al, [es:nv_inp + 1]
    and al, NV_KEYS
    mov ah, [NV + NVB_KEYS]
    not ah
    and ah, al
    mov [NV + NVB_KEYS], al
    mov [NP_ROSE], ah
    ; 2 the overlay in effect at the start
    call nv_eff
    mov [NP_EFF0], al
    ; 3 the timers
    cmp byte [NV + NVB_CHARGE], 0
    je .t1
    dec byte [NV + NVB_CHARGE]
.t1:
    cmp byte [NV + NVB_JAM], 0
    je .t2
    dec byte [NV + NVB_JAM]
.t2:
    ; 4 a hit on the player in FLT's last tick
    test word [FS_events], FEV_P_SHIELD | FEV_P_HULL
    jnz .hit
    test word [FS_events2], FEV2_MSL_P
    jz .h1
.hit:
    mov byte [NV + NVB_JAM], NV_JAM_T
    cmp byte [NV + NVB_MODE], NM_SPOOL
    jne .h1
    test byte [NV + NVB_FLAGS], NVF_LONG
    jz .h1
    mov al, [FS_pstat + FSS_drive]  ; THE DRIVE (RR_SIMVER 22, 19.2): the
    xor ah, ah                      ; escape spool is the stat block's
    mov [NV + NVB_TIMER], ax
.h1:
    ; 5 contact
    and byte [NV + NVB_FLAGS], ~NVF_CONTACT & 0FFh
    mov al, [FS_flags]              ; (RR_SIMVER 49, 22.15.3) COMBAT: a
    and al, FSF_ENEMY | FSF_CIVIL   ; HOSTILE ship present - a civil one is
    cmp al, FSF_ENEMY               ; no contact
    jne .c1
    or byte [NV + NVB_FLAGS], NVF_CONTACT
    cmp word [FS_range], NV_ESCAPE_HU   ; (RR_SIMVER 57, 17.8.3) inside the
    jae .c1                         ; escape range: CLOSED - its interdiction
    or byte [FS_flags], FSF_CLOSE   ; over (every spawn, despawn clears it)
.c1:
    ; 6 the flight's first tick: the nose on here's parent, else the light
    test byte [NV + NVB_FLAGS], NVF_START
    jz .m
    and byte [NV + NVB_FLAGS], ~NVF_START & 0FFh
    call nv_lfirst              ; (RR_SIMVER 45) the local object HERE's
    call nv_dirs
    mov bl, [SY + 6]            ; the light
    mov al, [NV + NVB_HERE]
    cmp al, 0FFh
    je .st
    mov bl, al
    call nv_poib
    mov bl, [si + 13]           ; its parent
    cmp bl, 0FFh
    jne .st
    mov bl, [SY + 6]
.st:
    xor bh, bh
    cmp byte [NP_HAS + bx], 0
    je .m
    call nv_dptr
    mov di, NP_U
    push es
    push ds
    pop es
    cld
    movsw
    movsw
    movsw
    pop es
    call nv_rebase
.m:
    ; 7 by mode
    mov al, [NV + NVB_MODE]
    cmp al, NM_AREA
    jne .m0
    cmp byte [NV + NVB_LLEN], 0 ; THE LANE's request (G6, 18.20): before N,
    je .ma                      ; J and the offer
    jmp nv_t_lane0
.ma:
    jmp nv_t_area
.m0:
    cmp al, NM_LANE
    jne .m1
    jmp nv_t_lane
.m1:
    cmp al, NM_SPOOL
    jne .m2
    jmp nv_t_spool
.m2:
    cmp al, NM_JUMP
    jne .m3
    jmp nv_t_jump
.m3:
    jmp nv_t_drop

; the tick's end: 8 the selection, 9 the word out, the requests
nv_t_sel:
    call nv_eff
    or al, al
    jz .w
    call nv_dirs
    mov cl, [SY + 3]
    xor ch, ch
    cmp byte [NP_EFF0], 0
    jne .rr
    xor bx, bx                  ; the overlay just came on: every POI
.all:
    call nv_zs
    inc bx
    loop .all
    jmp short .best
.rr:
    mov bl, [NV + NVB_SWEEP]    ; else three, round robin
    xor bh, bh
    mov cx, 3
.r3:
    cmp bl, [SY + 3]
    jb .r4
    xor bx, bx
.r4:
    call nv_zs
    inc bx
    loop .r3
    cmp bl, [SY + 3]
    jb .r5
    xor bx, bx
.r5:
    mov [NV + NVB_SWEEP], bl
.best:
    call nv_best                ; BL = the POI nearest the nose, 0FFh none
    mov [NP_W1], bl
    test byte [NV + NVB_FLAGS], NVF_TAB
    jz .rule
    cmp bl, 0FFh                ; Tab's latch holds while the nearest is
    je .keep                    ; the one it was, or none is in the pick
    cmp bl, [NV + NVB_TBEST]
    je .keep
    call nv_z
    cmp ax, NV_COS_PICK
    jl .keep
.rule:
    and byte [NV + NVB_FLAGS], ~NVF_TAB & 0FFh
    call nv_select              ; BL = the rule's choice
    jmp short .tab
.keep:
    mov bl, [NV + NVB_SEL]
.tab:
    test byte [NP_ROSE], NVKY_TAB
    jz .put
    call nv_tabskip
    or byte [NV + NVB_FLAGS], NVF_TAB
    mov al, [NP_W1]
    mov [NV + NVB_TBEST], al
.put:
    mov [NV + NVB_SEL], bl
.w:
    ; 9 the word out
    mov ax, [es:nv_inp]
    mov bl, [NV + NVB_MODE]
    cmp bl, NM_SPOOL
    jne .w1
    cmp word [NP_AP], 0FFFFh
    je .w3
    and ax, ~NV_INTURN & 0FFFFh
    or ax, [NP_AP]
    jmp short .w3
.w1:
    cmp bl, NM_JUMP
    jb .w3
    and ax, NV_INKEEP
.w3:
    mov [NP_OUT], ax
    ; the jump's sky, a body a tick (cosmetic: the frame's glares and the
    ; destination's disc): the destination on alternate ticks
    cmp byte [NV + NVB_MODE], NM_JUMP
    jne nv_tick_x
    xor byte [NP_PAR], 1
    mov bl, [NV + NVB_DEST]
    jnz .js
    mov bl, [NP_JRR]
    inc byte [NP_JRR]
    mov al, [NP_JRR]
    cmp al, [SY + 3]
    jb .js
    mov byte [NP_JRR], 0
.js:
    xor bh, bh
    call nv_sky
nv_tick_x:
    mov al, [NV + NVB_FLAGS]
    and al, NVF_OVERLAY
    mov ah, [NV + NVB_KEYS]
    mov bx, [NP_OUT]
    push es
    pop ds                      ; DS = ours: the report, the services
    mov [nv_rep + NVR_OVERLAY], al
    mov [nv_rep + NVR_PREV], ah
    cmp bx, [nv_inp]
    je .r
    mov ah, RRSV_SETINP          ; FLT flies by the word out
    call nv_svc
.r:
    mov al, [nv_req]
    cmp al, 0FFh
    je .rx
    mov ah, RRSV_MODEREQ
    call nv_svc
.rx:
    clc
    retf

; nv_eff - AL = 1 when the overlay is in effect: on, no contact, an AREA
nv_eff:
    xor al, al
    test byte [NV + NVB_FLAGS], NVF_OVERLAY
    jz .x
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .x
    cmp byte [NV + NVB_MODE], NM_AREA
    jne .x
    inc ax
.x:
    ret

; nv_zs - BX = a POI: its cosine off the nose into the block's zs (HERE_Z
; when it has no direction). Keeps BX, CX
nv_zs:
    push cx
    push bx
    mov ax, NV_HERE_Z
    cmp byte [NP_HAS + bx], 0
    je .p
    call nv_dptr
    mov bx, FS_WX + 4
    call nv_wcol
.p:
    pop bx
    mov si, bx
    shl si, 1
    mov [NV + NVB_ZS + si], ax
    pop cx
    ret

; nv_z - BL = a POI -> AX = its zs. Keeps BX
nv_z:
    push bx
    xor bh, bh
    shl bx, 1
    mov ax, [NV + NVB_ZS + bx]
    pop bx
    ret

; nv_best - BL = the POI with the largest zs (the lower index of equals) of
; those that have one, 0FFh none
nv_best:
    mov bl, 0FFh
    mov dx, 8000h
    xor si, si
    xor cx, cx
.l:
    cmp cl, [SY + 3]
    jae .x
    mov ax, [NV + NVB_ZS + si]
    cmp ax, NV_HERE_Z
    je .n
    cmp bl, 0FFh
    je .t
    cmp ax, dx
    jle .n
.t:
    mov dx, ax
    mov bl, cl
.n:
    inc si
    inc si
    inc cx
    jmp short .l
.x:
    ret

; nv_select - select_z: BL = the best (nv_best) -> BL = the selection
nv_select:
    mov bh, [NV + NVB_SEL]      ; BH = cur, 0FFh when none or HERE
    cmp bh, 0FFh
    je .nc
    xchg bl, bh
    call nv_z
    xchg bl, bh
    cmp ax, NV_HERE_Z
    jne .cur
    mov bh, 0FFh
.nc:
    cmp bl, 0FFh                ; no current: the best inside the pick
    je .x
    call nv_z
    cmp ax, NV_COS_PICK
    jge .x
    mov bl, 0FFh
.x:
    ret
.cur:
    mov dx, ax                  ; DX = zs[cur]
    cmp bl, bh
    je .k
    call nv_z                   ; another inside the steal cone and nearer
    cmp ax, NV_COS_STEAL
    jl .k
    cmp ax, dx
    jg .x
.k:
    cmp dx, NV_COS_KEEP         ; kept inside the keep cone
    jl .p
    mov bl, bh
    ret
.p:
    call nv_z                   ; outside it, the best in the pick takes it
    cmp ax, NV_COS_PICK
    jge .x
    mov bl, bh                  ; else LATCHED
    ret

; nv_tabskip - BL = the selection -> BL = the next POI in the record's order
; that has a direction (tab_skip); BL as it was when there is none
nv_tabskip:
    mov bh, bl
    mov cl, [SY + 3]
    xor ch, ch
.l:
    cmp bl, 0FFh
    je .z
    inc bl
    cmp bl, [SY + 3]
    jb .c
.z:
    xor bl, bl
.c:
    call nv_z
    cmp ax, NV_HERE_Z
    jne .x
    loop .l
    mov bl, bh
.x:
    ret

; nv_rebase - W turned so the nose is NP_U, the up kept as near as it can
; (rrnav.rebase): r = unit14(d x up), else the right as it is; u = r x d
nv_rebase:
    mov ax, [FS_WX + 2]         ; up: the world's axes' y components
    mov [NP_V], ax
    mov ax, [FS_WY + 2]
    mov [NP_V + 2], ax
    mov ax, [FS_WZ + 2]
    mov [NP_V + 4], ax
    mov si, NP_V                ; r = unit14(up x d), u = d x r: a RIGHT-
    mov di, NP_U                ; handed basis, the simulation's (N6: d x up
    mov bx, NP_R                ; was left-handed - a mirrored view until
    call nv_cross               ; FLT's re-square flipped the nose)
    mov si, NP_R
    call nv_unit
    jnc .u
    mov ax, [FS_WX]
    mov [NP_R], ax
    mov ax, [FS_WY]
    mov [NP_R + 2], ax
    mov ax, [FS_WZ]
    mov [NP_R + 4], ax
.u:
    mov si, NP_U
    mov di, NP_R
    mov bx, NP_V
    call nv_cross
    xor si, si                  ; W[a] = (r[a], u[a], d[a])
    xor di, di
.w:
    mov ax, [NP_R + si]
    mov [FS_WX + di], ax
    mov ax, [NP_V + si]
    mov [FS_WX + di + 2], ax
    mov ax, [NP_U + si]
    mov [FS_WX + di + 4], ax
    add di, 6
    inc si
    inc si
    cmp si, 6
    jb .w
    ret

; --- AREA -----------------------------------------------------------------
nv_t_area:
    test byte [NP_ROSE], NVKY_NAV
    jz .a1
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jz .a0
    mov byte [NP_RF], NVRF_OFFLINE
    jmp short .a1
.a0:
    xor byte [NV + NVB_FLAGS], NVF_OVERLAY
.a1:
    test byte [NP_ROSE], NVKY_JUMP
    jz .of
    mov al, NVRF_ADRIFT         ; (RR_SIMVER 52) adrift: no J in the beat
    cmp byte [NV + NVB_FSTATE], NVFE_ADRIFT
    je .rf
    mov bl, [NV + NVB_SEL]
    mov al, NVRF_NODEST
    cmp bl, 0FFh
    je .rf
    mov al, NVRF_JAMMED
    cmp byte [NV + NVB_JAM], 0
    jne .rf
    call nv_djam                    ; (RR_SIMVER 31) your own PORTCULLIS ON,
    jc .rf                          ; inside ESCAPE_HU, (57) INTERDICTED
    mov al, NVRF_CHARGING
    cmp byte [NV + NVB_CHARGE], 0
    jne .rf
    mov al, NVRF_THERE
    cmp bl, [NV + NVB_HERE]
    je .rf
    call nv_engage              ; (F2: past the tank too - SUB FUEL TOO LOW)
    and byte [NV + NVB_FLAGS], ~NVF_OFFER & 0FFh
    jmp nv_t_sel
.rf:
    mov [NP_RF], al
.of:                            ; the OFFER of here's action (17.10)
    and byte [NV + NVB_FLAGS], ~NVF_OFFER & 0FFh
    call nv_farea               ; (F2, 17.8.2) THE FUEL EVENTS: AL 1 the
    cmp al, 1                   ; tanker's dock offer (DI its IA row), 2 the
    je .on                      ; pirate at the beacon (SI its row)
    ja .pir
    mov bl, [NV + NVB_HERE]
    cmp bl, 0FFh
    je .ox
    test byte [NV + NVB_FLAGS], NVF_CONTACT | NVF_OVERLAY
    jnz .ox                     ; (the overlay on: the selection has the line)
    call nv_poib
    mov al, [si + 12]
    cmp al, SF_IALAND           ; (28.12.5, C1) LAND: in a run only at a
    jne .ol                     ; SETTLED planet, and not while an
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN   ; encounter has the place
    jz .ol                      ; - armed for it, its talk pending or its ship
    cmp word [RRST_RUN + RRRN_MAGIC], 'RN'          ; holding (rrnav.offer_text)
    jne .ol
    cmp byte [NE_STATE], NES_NONE
    je .ls
    mov ah, [NE_POI]
    cmp ah, [NV + NVB_HERE]
    je .ox
.ls:
    push es
    push ds
    pop es
    call sf_settled
    pop es
    jnc .ox
.ol:
    mov ah, 6
    mul ah
    mov di, ax                  ; DI -> its row of nv_ia
    mov al, [es:nv_ia + di]
    cmp al, NV_IC_ALWAYS
    je .on
    cmp al, NV_IC_AT_BODY
    jne .o1
    mov al, [si + 5]
    call nv_class
    je .on
    jmp short .ox
.o1:
    cmp al, NV_IC_NEAR_OBJ
    jne .ox
    cmp byte [FS_lkind], 0
    je .ox
    mov al, [es:nv_ia + di + 1]
    mov ah, 16
    mul ah
    cmp [FS_lrange], ax
    jae .ox
    mov al, [es:nv_ia + di + 2]
    mov ah, 16
    mul ah
    mov cx, [FS_pspeed]
    or cx, cx
    jns .o2
    neg cx
.o2:
    cmp cx, ax
    jae .ox
.on:
    or byte [NV + NVB_FLAGS], NVF_OFFER
    test byte [NP_ROSE], NVKY_ACT
    jz .ox
    cmp byte [es:nv_ia + di + 5], NV_IH_DOCK
    jne .ox
    mov byte [es:nv_req], RRMO_DOCK
.ox:
    jmp nv_t_sel
.pir:
    jmp nv_wrow

; nv_launch - BL = a station's POI (BH 0): LAUNCH from its dock (rrnav.launch,
; REGULUS-SPEC 17.10, 19.8; RR_ABI 72) - recorded (EVT_LAUNCH), then P its
; place, the nose turned along the line from the light through it (rebase),
; the station the local object LAUNCH_HU dead behind, half the top speed,
; NM_AREA with the station HERE, nothing selected, the drive charged. DS =
; STATE, ES = ours. Clobbers AX BX CX DX SI DI
nv_launch:
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL   ; (a full ring takes none:
    jnz .nr                     ; the next segment's start state has it)
    mov si, [RRST_REC + RRSR_N]
    cmp si, RRSR_MAX
    jae .nr
    inc word [RRST_REC + RRSR_N]
    mov ax, si
    shl si, 1
    add si, ax
    mov byte [si + RRST_REC + RRSR_DATA], 0
    mov ah, bl
    mov al, FEVT_LAUNCH
    mov [si + RRST_REC + RRSR_DATA + 1], ax
.nr:
    mov [NV + NVB_HERE], bl
    mov bl, [SY + 6]            ; NP_U = P - the light's place
    call nv_poi
    mov cl, NV_ZSH
    mov ax, [si]
    neg ax
    mov [NP_U], ax
    mov ax, [si + 2]
    neg ax
    mov [NP_U + 2], ax
    mov al, [si + 4]
    cbw
    shl ax, cl
    neg ax
    mov [NP_U + 4], ax
    mov bl, [NV + NVB_HERE]
    call nv_poi
    mov bx, si
    xor di, di
.p:
    mov ax, [bx + di]           ; P = P0 = Ps = the station's place
    cmp di, 4
    jne .p1
    mov al, [si + 4]
    cbw
    shl ax, cl
.p1:
    mov [NV + NVB_P + di], ax
    mov [NV + NVB_P0 + di], ax
    mov [NV + NVB_PS + di], ax
    add [NP_U + di], ax
    inc di
    inc di
    cmp di, 6
    jb .p
    push si
    mov si, NP_U
    call nv_unit
    jc .nb
    call nv_rebase              ; (the nose kept when the two coincide)
.nb:
    pop si
    mov ax, NV_LAUNCH_HUN
    call nv_lobjz                ; THE LOCAL OBJECT: the station (local_object)
                                ; LAUNCH_HU dead BEHIND: (0, 0, -LAUNCH_HU)
    mov word [FS_lrange], NV_LRANGEL
    mov [FS_thold], al
    mov [NV + NVB_TIMER], ax
    mov [NV + NVB_CHARGE], al
    mov ax, [FS_pstat + FSS_speed_max]  ; half the top speed
    sar ax, 1
    mov [FS_pspeed], ax
    mov al, 0FFh
    mov [NV + NVB_SEL], al
    mov [NV + NVB_DEST], al
    mov [NV + NVB_TBEST], al
    mov byte [NV + NVB_MODE], NM_AREA
    and byte [NV + NVB_FLAGS], ~(NVF_OVERLAY | NVF_CONTACT | NVF_OFFER | NVF_LONG) & 0FFh
    ret

; nv_engage - BL = the selection: the SPOOL toward it (P0 = P, the stop
; point, its ticks)
nv_engage:
    mov [NV + NVB_DEST], bl
    call nv_p0p
    xor bh, bh
    push bx
    call nv_stop
    pop bx
    test byte [NV + NVB_FLAGS], NVF_FUEL    ; THE FUEL RULE (F1, rrnav
    jz .go                      ; sub_engage): the jump's cost, (run >>
    mov ax, [NP_W2]             ; SUB_SH) + SUB_ADD; short of it the note
    mov cl, NV_SUB_SH           ; SUB FUEL TOO LOW and the jump STARTS (F2,
    shr ax, cl                  ; 17.8.2: it drops out where the tank runs
    add al, NV_SUB_ADD          ; dry - no refusal, no station guard)
    mov ah, [NV + NVB_SFUEL]
    cmp ah, al
    jae .ok
    mov byte [NP_RF], NVRF_NOSFUEL
.ok:
    mov [NV + NVB_SCOST], ax    ; (and NVB_S0: the tank at the J)
.go:
    mov word [NV + NVB_JT], 0
    mov byte [NV + NVB_MODE], NM_SPOOL
    and byte [NV + NVB_FLAGS], ~NVF_LONG & 0FFh
    mov al, [FS_pstat + FSS_drive]  ; THE DRIVE (RR_SIMVER 22, 19.2,
    xor ah, ah                      ; rrsim drive_timers): the spool
    test byte [NV + NVB_FLAGS], NVF_CONTACT ; (drive >> 2) + 9, in contact
    jnz .esc                        ; the escape spool, drive
    shr ax, 1
    shr ax, 1
    add ax, 9
    jmp short .tm
.esc:
    or byte [NV + NVB_FLAGS], NVF_LONG
.tm:
    mov [NV + NVB_TIMER], ax
    ret

; nv_jammer - rrsim jammer_on (RR_SIMVER 31, REGULUS-SPEC 12.7.13): CF = 1
; when a utility slot holds PORTCULLIS and its `utim` bit 7 (ON) is set.
; DS = STATE. Keeps everything but the flags
nv_jammer:
    push ax
    mov al, [FS_putil]
    mov ah, al
    and al, 0Fh
    cmp al, FUK_PORTCULLIS
    jne .s1
    test byte [FS_utim], FUT_ON
    jnz .y
.s1:
    and ah, 0F0h
    cmp ah, FUK_PORTCULLIS << 4
    jne .n
    test byte [FS_utim + 1], FUT_ON
    jnz .y
.n:
    pop ax
    clc
    ret
.y:
    pop ax
    stc
    ret

; nv_djam - CF=1: the drive is JAMMED for J and a spool (rrnav.drive_jammed):
; your own PORTCULLIS on, a hostile in contact inside ESCAPE_HU, or (RR_SIMVER
; 57, REGULUS-SPEC 17.8.3) INTERDICTED. DS = STATE. Keeps all but flags
nv_djam:
    call nv_jammer
    jc .x
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jz .x                       ; (CF=0)
    cmp word [FS_range], NV_ESCAPE_HU
    jae nv_intd                 ; (below: CF=1)
.x:
    ret

; nv_intd - CF=1: INTERDICTED (RR_SIMVER 57, 17.8.3; rrnav.interdicted): in
; contact, the hostile never yet inside ESCAPE_HU (FSF_CLOSE clear), not
; LEAVING (FAI_FLEE: a HAIL interdicts too), and the run's class not the
; one that slips (the odds byte's NV_OSLIP, nv_tanks). DS =
; STATE. Keeps all but flags
nv_intd:
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jz .n
    test byte [FS_flags], FSF_CLOSE
    jnz .n
    test byte [NV + NVB_ODDS], NV_OSLIP
    jnz .n
    cmp byte [FS_ai], FAI_FLEE
    je .n
    stc
    ret
.n:
    clc
    ret

; --- SPOOL ----------------------------------------------------------------
nv_t_spool:
    test byte [NP_ROSE], NVKY_JUMP
    jnz .off                    ; J again: the spool given up
    call nv_djam                ; (RR_SIMVER 31) your own jammer: stopped;
    jnc .go                     ; (57, 17.8.3) and INTERDICTED
    mov byte [NP_RF], NVRF_JAMMED
.off:
    mov byte [NV + NVB_MODE], NM_AREA
    and byte [NV + NVB_FLAGS], ~NVF_LONG & 0FFh
    jmp nv_t_sel
.go:
    cmp word [NV + NVB_TIMER], 0
    je .t
    dec word [NV + NVB_TIMER]
.t:
    call nv_line                ; the line: unit14(Ps - P0)
    jnc .ap
    mov ax, [FS_WX + 4]         ; (no line: the nose)
    mov [NP_U], ax
    mov ax, [FS_WY + 4]
    mov [NP_U + 2], ax
    mov ax, [FS_WZ + 4]
    mov [NP_U + 4], ax
.ap:
    call nv_ap                  ; AX = the bits, ZF = 1 on the line
    mov [NP_AP], ax
    jnz .x
    cmp word [NV + NVB_TIMER], 0
    jne .x
    call nv_depart              ; DEPART - and NO re-base (N6, the owner: nothing
                                ; on the glass jumps; the nose stays where the
                                ; autopilot left it, within a step of the line)
    mov byte [NV + NVB_HERE], 0FFh
    and byte [NV + NVB_FLAGS], ~(NVF_LONG | NVF_CONTACT) & 0FFh
    mov byte [NV + NVB_MODE], NM_JUMP
    mov word [NP_TAG], 0
    mov word [NP_JRR], 0        ; (and NP_PAR)
    mov word [NP_FPREV], 0
    call ne_arm                 ; (23.4.3) a SHORT waiting at the destination
    mov byte [es:nv_req], RRMO_JUMP
.x:
    jmp nv_t_sel

; nv_line - NP_U = the jump's line, unit14(Ps - P0). CF=1: none (P0 = Ps)
nv_line:
    xor si, si
.l:
    mov ax, [NV + NVB_PS + si]
    sub ax, [NV + NVB_P0 + si]
    mov [NP_U + si], ax
    inc si
    inc si
    cmp si, 6
    jb .l
    mov si, NP_U
    jmp nv_unit

; nv_ap - the autopilot toward NP_U (ap_bits) -> AX = the input bits, ZF=1
; when there are none (the nose on the line)
nv_ap:
    mov si, NP_U
    mov bx, FS_WX + 4
    call nv_wcol
    mov [NP_W3], ax             ; v.z
    mov si, NP_U
    mov bx, FS_WX
    call nv_wcol
    mov [NP_W1], ax             ; v.x
    mov si, NP_U
    mov bx, FS_WX + 2
    call nv_wcol
    mov [NP_W2], ax             ; v.y
    xor bx, bx                  ; lim = v.z >> turn_k when v.z > 0, else 0
    mov dx, [NP_W3]
    or dx, dx
    jle .lz
    mov bx, dx
    mov cl, [FS_pstat + FSS_turn_k]
    shr bx, cl
.lz:
    xor di, di
    mov ax, [NP_W1]             ; yaw: right when v.x > 0, else left
    call .need
    jnc .y
    mov di, RRIN_YAW_R
    cmp word [NP_W1], 0
    jg .y
    mov di, RRIN_YAW_L
.y:
    mov ax, [NP_W2]             ; pitch: up when v.y > 0, else down
    call .need
    jnc .p
    or di, RRIN_PITCH_UP
    cmp word [NP_W2], 0
    jg .p
    xor di, RRIN_PITCH_UP | RRIN_PITCH_DN
.p:
    mov ax, di
    or ax, ax
    ret
; .need - AX = a component -> CF=1 when it needs a turn: not ahead, or
; |c| > lim
.need:
    cmp word [NP_W3], 0
    jle .yes
    or ax, ax
    jns .a
    neg ax
.a:
    cmp bx, ax
    ret
.yes:
    stc
    ret

; nv_depart - the encounter (rrsim.despawn) and the local object left behind
nv_depart:
    and byte [FS_flags], ~(FSF_ENEMY | FSF_CIVIL | FSF_CLOSE) & 0FFh
    xor ax, ax
    mov [NV + NVB_FSTATE], al   ; (F2, 17.8.2: the beacon, the tanker left)
    mov [FS_plock], al
    mov [FS_elock], al
    mov [FS_epilot], al         ; (RR_SIMVER 24) nobody in the TGT well
    mov [FS_far_timer], ax
    mov [FS_range], ax
    mov bx, FS_bolt
.b:
    test byte [bx + FSB_flags], FFK_ENEMY
    jz .n
    mov [bx + FSB_life], al
.n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .b
nv_lnone:                       ; (and nv_lfirst's: no local object)
    xor ax, ax
    mov di, FS_lkind            ; lkind, lmodel, L, lbump, lrange: 15 bytes
    mov cx, FS_lrange + 2 - FS_lkind
    push es
    push ds
    pop es
    cld
    rep stosb
    pop es
    xor ax, ax                  ; ...and its facing (RR_SIMVER 19)
    mov [FS_lfc], ax
    mov [FS_lfs], ax
    ret

; nv_lobj - SI -> a CL_LOCAL POI: FLT's LOCAL OBJECT is its (rrnav.
; local_object's kind, model, bump and facing; L and the range the caller's).
; A PROP's bump is its MODEL's, the drawn size (rrsim.local_bump, RR_SIMVER
; 13). Clobbers AX BX
; nv_lobjz - nv_lobj, then FS_L (0, 0, 0) with its last word AX (the place
; along the line: behind, ahead). Clobbers BX; AX = 0. Once, for its four
; callers (size pass)
nv_lobjz:
    push ax
    call nv_lobj
    pop ax
    mov [FS_L + 7], ax
    xor ax, ax
    mov [FS_L], ax
    mov [FS_L + 2], ax
    mov [FS_L + 4], ax
    mov [FS_L + 6], al
    ret
nv_lobj:
    mov al, [si + 5]
    mov [FS_lkind], al
    mov bl, al
    mov al, [si + 8]
    call nv_lmdl
    mov [FS_lmodel], al
    sub al, NV_MBUMP0
    jb .kb
    cbw
    xchg ax, bx
    shl bx, 1
    mov ax, [es:nv_mbump + bx]
    jmp short .bp
.kb:
    xor bh, bh
    shl bx, 1
    mov ax, [es:nv_lbump + bx]
.bp:
    mov [FS_lbump], ax
    jmp short nv_lface

; nv_lfirst - A SYSTEM FLIGHT'S FIRST TICK (RR_SIMVER 45, REGULUS-SPEC
; 18.22.1; rrnav.first_local): the local object is HERE's - a CL_LOCAL POI's
; (nv_lobj: FLT's setup put a station ARRIVE_HU ahead whatever HERE is), none
; at a body or in open space (a CONTINUE resumes anywhere). Clobbers AX BX CX
; SI DI
nv_lfirst:
    mov bl, [NV + NVB_HERE]
    cmp bl, 0FFh
    je nv_lnone
    call nv_poibk
    call nv_class
    jz nv_lnone
    jmp short nv_lobj

; nv_lface - SI -> the local object's POI: FS_lfc, FS_lfs = its FACING
; (rrnav.local_facing, RR_SIMVER 19, REGULUS-SPEC 18.23): a GATE of a
; GENERATED record (head byte 9 not 0) faces along unit14((x, y, 0)), its
; bearing from the sun, so the ring's way through lies along its lane;
; anything else (0, 0). Keeps every register.
nv_lface:
    push ax
    push bx
    push cx
    push dx
    push di
    push si
    xor ax, ax
    mov [FS_lfc], ax
    mov [FS_lfs], ax
    cmp byte [si + 5], NVK_GATE
    jne .x
    cmp byte [SY + 9], 0
    je .x
    mov ax, [si]
    mov [NP_U], ax
    mov ax, [si + 2]
    mov [NP_U + 2], ax
    mov word [NP_U + 4], 0
    mov si, NP_U
    call nv_unit
    jc .x
    mov ax, [NP_U]
    mov [FS_lfc], ax
    mov ax, [NP_U + 2]
    mov [FS_lfs], ax
.x:
    pop si
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- JUMP -----------------------------------------------------------------
nv_t_jump:
    test byte [NP_ROSE], NVKY_JUMP
    jz .st
    mov byte [NV + NVB_GRACE], NV_SEG_GRACE ; ABORT: a drop-out where it is,
    jmp nv_dropout              ; and a grace after it (RR_SIMVER 14)
.st:
    inc word [NV + NVB_JT]      ; jump_step: t += 1, P along the ease
    call nv_jpos
    mov ax, [NV + NVB_JT]
    cmp ax, [NV + NVB_JN]
    jb .sp
    mov al, [NV + NVB_SCOST]    ; (F1) the tank: all of the jump's cost
    call nv_spend
    mov ax, [NV + NVB_PS]       ; ARRIVAL: exactly the stop point
    mov [NV + NVB_P], ax
    mov ax, [NV + NVB_PS + 2]
    mov [NV + NVB_P + 2], ax
    mov ax, [NV + NVB_PS + 4]
    mov [NV + NVB_P + 4], ax
    mov bl, [NV + NVB_DEST]
    mov [NV + NVB_HERE], bl
    call nv_poibk
    call nv_class
    mov byte [NV + NVB_GRACE], 0    ; an ARRIVAL earns no grace (RR_SIMVER 14)
    jz nv_dropout
    mov ax, NV_ARRIVE_HU
    call nv_lobjz                ; a CL_LOCAL destination: the local object
                                ; ARRIVE_HU along the LINE, in the player's
                                ; frame (N6: where the jump showed it - the
                                ; nose is within a step of the line); no
                                ; line: dead ahead
    call nv_line
    jc .la
    mov bx, FS_WX
    mov di, FS_L + 1
.lc:
    push bx
    push di
    mov si, NP_U
    call nv_wcol
    mov cx, NV_ARRIVE_HU
    imul cx
    call nv_sar14
    pop di
    pop bx
    mov [di], ax
    add di, 3
    inc bx
    inc bx
    cmp bx, FS_WX + 6
    jb .lc
.la:
    mov word [FS_lrange], NV_LRANGE0
    jmp nv_dropout
.sp:
    mov dl, [NV + NVB_SCOST]    ; (F1, rrnav sub_spend) the tank: the cost
    xor dh, dh                  ; spent so far, (scost x (f >> 1)) >> 15
    mov ax, [NP_W1]
    mul dx
    shl ax, 1
    rcl dx, 1
    mov al, dl
    call nv_spend
    jnc .sd
    call nv_sdry                ; the tank ran dry: THE ROLL (F2, 17.8.2) -
                                ; every outcome drops out where it is
    mov byte [NV + NVB_GRACE], NV_SEG_GRACE
    jmp nv_dropout
.sd:
    call ne_stand               ; (23.4.3) a SHORT's stand-off reached: FIRED,
    jnc .se                     ; a drop-out where it is (the destination
    mov byte [NV + NVB_GRACE], NV_SEG_GRACE ; pinned: nv_dpin), a grace after
    jmp nv_dropout
.se:
    mov ax, [NV + NVB_JT]
.dp:                            ; a DECISION POINT: every SEG_TICKS, never
    test al, NV_SEG_TICKS - 1   ; in the last DROP_LOCK
    jnz .x
    add ax, NV_DROP_LOCK
    cmp ax, [NV + NVB_JN]
    ja .x
    test byte [FS_flags], FSF_SKIRM ; (RR_SIMVER 71, 18.26.5) a SKIRMISH's
    jnz .x                      ; jump meets nobody: no grace, no draw
    cmp byte [NV + NVB_GRACE], 0
    je .roll
    dec byte [NV + NVB_GRACE]
.x:
    jmp nv_t_sel
.roll:
    mov ax, [NV + NVB_P]        ; the zone at P
    mov [NP_R], ax
    mov ax, [NV + NVB_P + 2]
    mov [NP_R + 2], ax
    call nv_zodds               ; AL = its danger (the fit's odds), AH = its table
    mov [NP_W3], ax
    call nv_draw                ; decision 1: is there one
    cmp al, [NP_W3]
    jae .x
    call nv_draw                ; decision 2: who - the table's row by its
    mov dl, al                  ; cumulative weight
    mov al, [NP_W3 + 1]
    mov ah, 16
    mul ah
    mov si, ax
    mov al, [SY + 3]            ; the tables: after the POIs and the zones
    mov ah, 16
    mul ah
    add si, ax
    mov al, [SY + 4]
    mov ah, 8
    mul ah
    add si, ax
    add si, SYP
    xor ax, ax
    mov cx, 4
.w:
    mov bl, [si]
    xor bh, bh
    add ax, bx
    mov dh, 0
    cmp dx, ax
    jb nv_wrow
    add si, 4
    loop .w
    sub si, 4                   ; (none: the last row)
nv_wrow:                        ; (F2: and the PIRATE at the beacon's row)
    mov [NP_W1], si
    call nv_draw                ; decision 3: where (intercept_spawn)
    mov [NP_W2], al
    mov si, [NP_W1]
    mov byte [NV + NVB_SPAWN], 1    ; THE SPAWN RECORD: ship, profile, faction
    mov al, [si + 1]            ; THE FACTION (RR_SIMVER 44, 19.9.4: rrnav
    or al, al                   ; row_faction): the row's, its 0 "the
    jnz .fo                     ; system's own" - the system record's byte
    mov al, [SY + 14]           ; 14, its sector's holder (21.4); KESTREL's
.fo:                            ; is 0. Kept in the record's faction byte,
    mov [NV + NVB_SPAWN + 3], al    ; the tier ORed in below
    mov al, [SY + 13]           ; RR_SIMVER 23 (19.9): the node's danger
    cmp al, FTIER_MAX           ; TIER - the system record's byte 13 (0 for
    jbe .tr                     ; KESTREL), to 7 - in the faction byte's top
    mov al, FTIER_MAX           ; bits; FLT's fl_tspawn scales the enemy
.tr:
    mov ch, al                  ; (CH: the tier, to the faction byte below)
    mov al, [si + 2]            ; THE LADDER (RR_SIMVER 42, 19.9.4: rrnav
    mov bl, [NV + NVB_SPAWN + 3]    ; pick_enemy): the row's SLOT, the faction ->
    dec bl                      ; the class, by the tier's band and the
    cmp bl, NV_LADNFAC          ; seed's low byte's bit 6 - SPAWN_LIV with
    jae .lq                     ; it for the faction's livery; faction 0,
    cmp al, 3                   ; one past the table or a slot past 2: the
    jae .lq                     ; row's ship as it is
    xor bh, bh
    cmp ch, NV_LADB1
    jb .lb
    inc bh
    cmp ch, NV_LADB2
    jb .lb
    inc bh
.lb:
    mov dl, bl                  ; ((faction - 1) x 3 + band) x 6
    shl bl, 1                   ; + slot x 2 + the pick
    add bl, dl
    add bl, bh
    shl bl, 1
    mov dl, bl
    shl bl, 1
    add bl, dl
    shl al, 1
    add bl, al
    test byte [FS_seed], 40h
    jz .l0
    inc bx
.l0:
    xor bh, bh
    mov al, [es:nv_ladder + bx]
.lq:
    mov [NV + NVB_SPAWN + 1], al
    mov al, [si + 3]
    mov ah, [NV + NVB_SPAWN + 3]    ; THE PARLEY (RR_SIMVER 38, REGULUS-SPEC
    sub ah, NV_PARFAC0              ; 20.8: rrnav.parley; RR_ABI 101, 21.3:
    cmp ah, NV_PARFAC1 - NV_PARFAC0 ; every faction's; 44: the RESOLVED
    ja .pa                          ; faction's): the factions' rows
    mov cl, [si + 2]                ; in NV_PARROWS hail before they fight
    mov ah, 1
    shl ah, cl
    test ah, NV_PARROWS
    jz .pa
    cmp byte [FS_seed], NV_PARODDS  ; (RR_SIMVER 39: SOMETIMES - the seed's
    jae .pa                         ; low byte as decision 3 left it, no draw)
    or al, FSPAWN_PARLEY
.pa:
    mov [NV + NVB_SPAWN + 2], al
    mov al, ch                  ; the tier, the faction byte's top bits
    mov cl, FSPAWN_TSH
    shl al, cl
    or al, [NV + NVB_SPAWN + 3]
    mov [NV + NVB_SPAWN + 3], al
    mov al, [NP_W2]             ; x = (((r3 >> 4) & 15) - 8) * 800
    mov cl, 4
    shr al, cl
    xor ah, ah
    sub ax, 8
    mov cx, 800
    imul cx
    mov [NV + NVB_SPAWN + 4], ax
    mov bx, ax
    mov al, [NP_W2]             ; y = ((r3 & 15) - 8) * 500
    and ax, 15
    sub ax, 8
    mov cx, 500
    imul cx
    mov [NV + NVB_SPAWN + 6], ax
    or bx, bx                   ; z = ENEMY_HU - |x| >> 2 - |y| >> 2
    jns .z1
    neg bx
.z1:
    or ax, ax
    jns .z2
    neg ax
.z2:
    shr bx, 1
    shr bx, 1
    shr ax, 1
    shr ax, 1
    mov cx, NV_ENEMY_HU
    sub cx, bx
    sub cx, ax
    mov [NV + NVB_SPAWN + 8], cx
    mov bl, [NV + NVB_SPAWN + 3]    ; WHO FLIES IT (RR_SIMVER 24, 17.8; 43,
    and bl, (1 << FSPAWN_TSH) - 1   ; 44: the resolved faction, tier's bits off;
    cmp bl, NV_NFAC             ; REGULUS-SPEC 21.2): rrnav.pilot_for - the
    jb .pf                      ; faction's two, by the seed's bit 5 as
    xor bl, bl                  ; decision 3 left it (bit 6 is the ladder's
.pf:                            ; hull; past the table: NOBODY's)
    xor bh, bh
    shl bx, 1
    test byte [FS_seed], 20h
    jz .pk
    inc bx
.pk:
    push es
    mov es, [NP_OWN]            ; (the table: ours; DS is STATE)
    mov al, [es:nv_pilots + bx]
    pop es
    mov [NV + NVB_SPAWN + FSPAWN_PILOT], al
    mov byte [NP_EVT], 1        ; (the frame says INTERCEPTED)
    mov byte [NV + NVB_GRACE], NV_SEG_GRACE ; a fight is never followed at
    ; once by another (RR_SIMVER 14: not after an arrival);
    ; fall through: the drop-out (here stays 0FFh: open space)
nv_dropout:                     ; OUT OF SUBSPACE (an arrival, an interception,
    cmp byte [NE_STATE], NES_ARMED  ; an abort): a SHORT not reached resolves
    jne .d                      ; nothing (23.5.5: the bit stays clear)
    mov byte [NE_STATE], NES_NONE
.d:
    and byte [NV + NVB_FLAGS], ~NVF_OVERLAY & 0FFh  ; the overlay
    mov byte [NV + NVB_MODE], NM_DROP   ; OFF (RR_SIMVER 12, 17.6)
    mov word [NV + NVB_TIMER], NV_JT_DROP
    mov al, [FS_pstat + FSS_drive]  ; the recharge: the DRIVE's (19.2)
    mov [NV + NVB_CHARGE], al       ; (the grace: the caller's)
    mov byte [es:nv_req], RRMO_SYSTEM
    jmp nv_t_sel

; nv_spend - AL = the fuel a jump has spent so far (rrnav sub_spend): with
; the tanks counting the subspace tank = s0 - AL, at least 0; CF = 1 when it
; is empty now and was not before - or the jump's first tick began on an
; empty one: F2's hook's condition (the caller's to take). Clobbers AX
nv_spend:
    test byte [NV + NVB_FLAGS], NVF_FUEL
    jz .x                       ; (CF = 0)
    mov ah, [NV + NVB_S0]
    sub ah, al
    jae .p
    xor ah, ah
.p:
    mov al, ah
    xchg al, [NV + NVB_SFUEL]   ; AL = the tank before
    or ah, ah
    jnz .n
    or al, al
    jnz .y
    cmp word [NV + NVB_JT], 1
    jne .n
.y:
    stc
    ret
.n:
    clc
.x:
    ret

; nv_sdry - THE ONE PLACE the subspace roll is made (F2, REGULUS-SPEC
; 17.8.2; rrnav sub_dry, fuel_roll): the tank ran dry in the middle of a
; jump, before its decision point. ONE draw against the system's DENSITY
; (its STATIONs and GATEs: nv_fdrift[min(n, 3)]) and tier (NV_FDRIFT_T a
; tier): DRIFT - ADRIFT, its beat, then NVF_STRAND (SHL ends the run); the
; GAS CLOUD - FE_GAS, SCR's talk (RR_SIMVER 53); else DISTRESS - the
; beacon. Every outcome a drop-out where the ship is (RR_SIMVER 53).
; Clobbers AX BX CX DX SI
nv_sdry:
    mov byte [NP_RF], NVRF_SDRY
    mov cl, [SY + 3]            ; n: the record's STATIONs and GATEs
    xor ch, ch
    xor bx, bx
    mov si, SYP + 5
    jcxz .cd
.c:
    mov al, [si]
    cmp al, NVK_STATION
    je .ci
    cmp al, NVK_GATE
    jne .cn
.ci:
    inc bx
.cn:
    add si, 16
    loop .c
.cd:
    cmp bl, 3
    jbe .c3
    mov bl, 3
.c3:
    mov dl, [es:nv_fdrift + bx] ; DRIFT's odds...
    mov al, [SY + 13]           ; ...and NV_FDRIFT_T more a tier
    cmp al, FTIER_MAX
    jbe .t
    mov al, FTIER_MAX
.t:
    mov ah, NV_FDRIFT_T
    mul ah
    add dl, al
    push dx
    call nv_draw                ; THE DRAW (nv_draw clobbers DX)
    pop dx
    cmp al, dl
    jb .drift
    add dl, [es:nv_fdrift + 4]  ; (NV_FGAS)
    cmp al, dl
    mov ah, NVFE_BEACON         ; DISTRESS
    jae .st
    mov byte [NP_RF], NVRF_GAS  ; (RR_SIMVER 53) THE GAS CLOUD: a drop-out,
    mov ah, NVFE_GAS            ; SCR's talk (nv_gas), its answer EVT_TALK 3
.st:
    mov [NV + NVB_FSTATE], ah
    ret
.drift:
    mov byte [NV + NVB_FSTATE], NVFE_ADRIFT ; (RR_SIMVER 52) a BEAT first: LOST
    mov word [NV + NVB_FTIME], NV_NOTET     ; IN SUBSPACE for a note's time
    mov byte [NP_RF], NVRF_ADRIFT           ; (nv_farea), then NVF_STRAND
    ret

%if FTH_N != 2 || FST_tmodel != FST_trange + 2 || FST_tloot != FST_trad + 1
 %error "nv_farea's fuel pod assumes two things and rrsim's THING layout"
%endif
; nv_farea - THE FUEL EVENTS IN AN AREA (F2, REGULUS-SPEC 17.8.2; rrnav
; fuel_area): the pirate's kill (its fuel) or escape (the beacon again);
; the tanker's count and arrival, its loss; the beacon's offer lit by Enter -
; a TANKER or a PIRATE. -> AL 0; 1 the tanker's dock offer, DI its IA row
; (IA_DOCK's); 2 the PIRATE, SI its encounter row (nv_wrow writes the spawn).
; DS = STATE, ES = ours. Clobbers AX BX CX DX SI DI
nv_farea:
    test byte [NV + NVB_FLAGS], NVF_FUEL
    jz .no
    mov al, [NV + NVB_FSTATE]
    cmp al, NVFE_PIRATE
    jne .t
    test word [FS_events], FEV_E_DEAD
    jz .p1
    call nv_draw                ; KILLED (RR_SIMVER 52, 19.10.7): its FUEL
    mov dl, NV_PFUEL_N          ; POD, PFUEL + (draw x PFUEL_N) >> 8 units,
    mul dl                      ; at the field FLT's kill bore (tage 0) -
    mov al, ah                  ; rrsim fuel_pod: in the OTHER thing, every
    add al, NV_PFUEL            ; byte 0 but its own; the tank as it was
    mov si, FS_thing + FST_SIZE ; (SI the field, DI the pod's thing)
    mov di, FS_thing
    cmp byte [si + FST_tkind], FTK_FIELD
    jne .pt
    cmp byte [si + FST_tage], 0
    je .pp
.pt:
    xchg si, di
.pp:
    push es
    push ds
    pop es
    cld
    push di
    xor ah, ah
    mov [di + FST_tseed], ax
    mov word [di], FTK_POD      ; (tflags 0)
    mov word [di + 2], 0        ; (tsrc, tage)
    add si, FST_T               ; T, trad, tloot, trange: the field's
    add di, FST_T
    mov cx, FST_tmodel - FST_T
    rep movsb
    pop di
    mov word [di + FST_trad], FPOD_RAD | FLOOT_FUEL << 8
    mov byte [di + FST_tmodel], FMDL_POD
    pop es
    mov byte [NV + NVB_FSTATE], 0
    jmp short .no
.p1:
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .no
    cmp byte [NV + NVB_SPAWN], 0
    jne .no
.bcn:
    mov byte [NV + NVB_FSTATE], NVFE_BEACON ; (fled, or lost: the beacon)
.no:
    xor al, al
    ret
.t:
    cmp al, NVFE_ADRIFT         ; (RR_SIMVER 52) DRIFT's beat counted, then
    jne .t1                     ; NVF_STRAND: SHL's next frame ends the run
    dec word [NV + NVB_FTIME]
    jnz .no
    or byte [NV + NVB_FLAGS], NVF_STRAND
    jmp short .no
.t1:
    cmp al, NVFE_TANKER
    jne .td
    mov ax, [NV + NVB_FTIME]    ; THE TANKER COMING: its ticks
    or ax, ax
    jz .ta
    dec ax
    mov [NV + NVB_FTIME], ax
    jnz .no
.ta:
    mov word [FS_lkind], NVK_TANKER | NV_TANKER_MDL << 8   ; IT ARRIVES:
    xor ax, ax                  ; the local object ARRIVE_HU dead ahead
    mov [FS_L], ax
    mov [FS_L + 2], ax
    mov [FS_L + 4], ax
    mov [FS_L + 6], al
    mov [FS_lfc], ax
    mov [FS_lfs], ax
    mov word [FS_L + 7], NV_ARRIVE_HU
    mov word [FS_lbump], NV_TANKER_BUMP
    mov word [FS_lrange], NV_LRANGE0
    mov byte [NV + NVB_FSTATE], NVFE_TANKED
    mov byte [NP_RF], NVRF_TANKER
    jmp short .no
.td:
    mov ah, [NV + NVB_FLAGS]
    and ah, NVF_CONTACT | NVF_OVERLAY   ; (an offer's rule, 17.10)
    cmp al, NVFE_TANKED
    jne .b
    cmp byte [FS_lkind], NVK_TANKER
    jne .bcn                    ; (lost: the beacon again)
    or ah, ah
    jnz .no
    mov di, NV_IA_DOCK * 6      ; NEAR IT AND SLOW: IA_DOCK's rule
    mov al, [es:nv_ia + di + 1]
    mov ah, 16
    mul ah
    cmp [FS_lrange], ax
    jae .no
    mov al, [es:nv_ia + di + 2]
    mov ah, 16
    mul ah
    mov cx, [FS_pspeed]
    or cx, cx
    jns .ts
    neg cx
.ts:
    cmp cx, ax
    jae .no
    mov al, 1
    ret
.b:
    cmp al, NVFE_BEACON
    jne .no
    or ah, ah
    jnz .no
    test byte [NP_ROSE], NVKY_ACT
    jz .no
    mov byte [NP_RF], NVRF_BEACON   ; THE BEACON LIT: a TANKER under
    mov al, [SY + 13]           ; FTANKER - FTANKER_T x the tier, else a
    cmp al, FTIER_MAX           ; PIRATE
    jbe .bt
    mov al, FTIER_MAX
.bt:
    mov ah, NV_FTANKER_T
    mul ah
    mov dl, [es:nv_fdrift + 5]  ; (NV_FTANKER)
    sub dl, al
    push dx
    call nv_draw                ; (it clobbers DX)
    pop dx
    cmp al, dl
    jae .pir
    mov byte [NV + NVB_FSTATE], NVFE_TANKER
    mov word [NV + NVB_FTIME], NV_TANKER_T
    xor al, al
    ret
.pir:
    mov byte [NV + NVB_FSTATE], NVFE_PIRATE
    mov si, NP_U                ; ITS ROW (rrship.FUEL's pirate_row)
    mov word [si + 1], NV_PIRFAC | NV_PIRSLOT << 8
    mov byte [si + 3], NV_PIRPROF
    mov al, 2
    ret

; nv_fuel - THE FUEL INSTRUMENTS (REGULUS-SPEC 13.3.2; rrnav.fuel_inst):
; a run's flight (NVF_FUEL) writes its tanks over FLT's full ones - the
; jump tank in UNITS held and of capacity (RRSX_JFUEL, RRSX_JCAP; 27.5), the
; subspace tank as 0..255 (RRSX_SFUEL) and the LOW states (RRSX_FUELF):
; RRFU_JLOW under NV_JLOW held (the dearest lane), RRFU_SLOW the tank short of the
; selected jump in an AREA (nv_fcost, remembered). DS = STATE, ES = ours.
; Keeps ES; clobbers AX BX CX DX SI DI
nv_fuel:
    test byte [NV + NVB_FLAGS], NVF_FUEL
    jz .x
    xor bl, bl                  ; BL = RRFU_*
    cmp byte [NV + NVB_MODE], NM_AREA
    jne .s
    mov ah, [NV + NVB_SEL]
    cmp ah, 0FFh
    je .s
    cmp ah, [NV + NVB_HERE]
    je .s
    push bx
    call nv_fcost
    pop bx
    cmp al, [NV + NVB_SFUEL]
    jbe .s
    or bl, RRFU_SLOW
.s:
    mov al, [NV + NVB_JFUEL]    ; (27.5) units held, of the tank's: no
    mov ah, [NV + NVB_JCAP]     ; lane's division
    cmp al, NV_JLOW
    jae .j
    or bl, RRFU_JLOW
.j:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    mov [es:RRSX + RRSX_JFUEL], ax  ; (and RRSX_JCAP)
    xor ax, ax
    mov cl, [NV + NVB_SCAP]
    or cl, cl
    jz .b
    mov al, [NV + NVB_SFUEL]
    mov dl, 255
    mul dl
    div cl
.b:
    mov ah, bl
    mov [es:RRSX + RRSX_SFUEL], ax  ; (and RRSX_FUELF)
    pop es
.x:
    ret

; nv_fcost - AH = a POI (not here): AL = the subspace cost of a jump to it
; from P (rrnav.place_cost) - nv_stop on the block's P0, its Ps and jn put
; back (a frame moves no block byte); remembered for the POI and P
nv_fcost:
    cld
    inc ah                      ; (the key: the POI + 1, then P)
    cmp ah, [es:nv_fkey]
    jne .new
    mov si, NV + NVB_P
    mov di, nv_fkey + 1
    mov cx, 3
    repe cmpsw
    jne .new
    mov al, [es:nv_fcst]
    ret
.new:
    mov [es:nv_fkey], ah
    mov si, NV + NVB_P
    mov di, nv_fkey + 1
    mov cx, 3
    rep movsw
    mov si, NV + NVB_P0         ; P0 and Ps aside (12 bytes), and jn
    mov di, nv_fsave
    mov cx, 6
    rep movsw
    push word [NV + NVB_JN]
    call nv_p0p
    mov bl, [es:nv_fkey]
    dec bl
    xor bh, bh
    call nv_stop
    pop word [NV + NVB_JN]
    xor bx, bx
.r:
    mov ax, [es:nv_fsave + bx]
    mov [NV + NVB_P0 + bx], ax
    inc bx
    inc bx
    cmp bx, 12
    jb .r
    mov ax, [NP_W2]
    mov cl, NV_SUB_SH
    shr ax, cl
    add al, NV_SUB_ADD
    mov [es:nv_fcst], al
    ret

; nv_draw - the simulation's generator (rrsim draw): AL = the draw. Keeps
; all but AX, DX
nv_draw:
    mov ax, [FS_seed]              ; (25173 x + 13849: sf_lcg's)
    call sf_lcg
    mov [FS_seed], ax
    mov al, ah
    xor ah, ah
    ret

; --- DROP -----------------------------------------------------------------
nv_t_drop:
    call nv_bvalid              ; the build for this P (a load mid-way: anew)
    jnc .b
    call nv_dpin                ; pinned and near (nv_dpin)
    call nv_bstart
.b:
    cmp word [NV + NVB_TIMER], 0
    je .t
    dec word [NV + NVB_TIMER]
.t:
    cmp word [NV + NVB_TIMER], 0
    je .end
    call nv_bstep               ; a step a tick
    jmp nv_t_sel
.end:
    call nv_bfinish             ; the rest, and the items into the block
    mov byte [NV + NVB_MODE], NM_AREA
    jmp nv_t_sel

; =============================================================================
; FRAME - SYSTEM: the area's backdrop (a packet FLT left without one) and the
; marker list; JUMP: the whole packet; both: the message line. MAP, DOCK,
; PANEL: the stub's keys (Wave N6's screens). COSMETIC: nothing here is in
; a block, but it is exact - rrnav.nav_packet is its reference
; =============================================================================
nv_frame:
    inc word [nv_rep + NVR_FRAMES]
    mov [nv_now], dx            ; the tick counter (the notes' clock)
    mov es, [rr_ctx + RRC_SDS]
    mov bl, [es:RR_DBG_OFF + RRDB_MODE]
    mov [nv_rep + NVR_MODE], bl
    mov al, [G(RRG_FMT)]        ; the jump's streaks' end, by adapter
    mov dx, NV_STREAK_T_HERC
    cmp al, RRF_1BPP
    je .s
    mov dx, NV_STREAK_T_CGA
    cmp al, RRF_2BPP
    je .s
    mov dx, NV_STREAK_T_P16
.s:
    mov [nv_strk], dx
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .x
    cmp bl, RRMO_PANEL          ; (the keys, the map, the dock screen and the
    jne .f3                     ; panel's forms are the SCREENS', slot M3:
    call nv_vpserve             ; 17.21 - a viewfinder's planet is NAV's)
    jmp short .x
.f3:
    cmp bl, RRMO_LANE           ; THE TUNNEL (G6, 18.20): no backdrop, no
    jne .f4                     ; direction table (the generator's scratch
    call nv_enter               ; stands between the tick's slices)
    call nv_fgeom
    call nv_gauge
    call nv_fuel                ; (F1) the tanks over FLT's
    call nv_flane
    call nv_note
    mov ds, [NP_OWN]
    jmp short .x
.f4:
    cmp bl, RRMO_SYSTEM
    je .go
    cmp bl, RRMO_JUMP
    jne .x
.go:
    call nv_enter
    call nv_fgeom
    call nv_gauge               ; the drive on the shared gauge (13.3.1)
    call nv_fuel                ; (F1) the tanks over FLT's (13.3.2)
    cmp byte [es:nv_rep + NVR_MODE], RRMO_JUMP
    je .j
    call nv_fsys
    call nv_vend
    call nv_dkhide
    jmp short .n
.j:
    call nv_fjump
.n:
    call nv_note
    call nv_scanpos
    mov ds, [NP_OWN]
.x:
    clc
    retf

; nv_dkhide - A RUN'S DOCKED START (18.22.1; REGULUS-SPEC 23.19.13): until
; the station screen opens - its set-up owed (RRRNF_FRESH) or its DOCK byte
; set, which in flight is so only at a run's start (SHL docks SH_DKWAIT
; frames on; STN clears it at LEAVE) - the view's packet is EMPTIED: no
; object, no backdrop, no dust, no line, no mark, no field, no NAV
; extension. The cockpit's fields are drawn in those frames (why they are
; flown) and the view stays black, so the station is not seen in flight a
; moment before its screen and the tutorial's page. DS = STATE. Clobbers AX
; ES
nv_dkhide:
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    test byte [RN + RRRN_FLAGS], RRRNF_FRESH
    jnz .h
    cmp byte [RN + RRRN_DOCK], 0
    je .x
.h:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    xor ax, ax
    mov [es:RRSC_NOBJ], al
    mov [es:RRSC_BD + RRSB_KIND], al    ; (RRBD_NONE)
    mov [es:RRSC_NDUST], ax             ; (and RRSC_NLINE)
    mov [es:RRSC_NMARK], al
    mov [es:RRSC_NFIELD], al
    and byte [es:RRSC_FLAGS], ~RRSF_NAVX & 0FFh
.x:
    ret
%if RRBD_NONE || RRSC_NLINE != RRSC_NDUST + 1
 %error "nv_dkhide clears the backdrop's kind and the dust and lines' counts as zeros"
%endif

; nv_gauge - THE SHARED GAUGE (REGULUS-SPEC 13.3.1, RR_ABI 45; the weapons
; plan 12.5): the drive's source into SCENE's RRSX_GAUGE / RRSX_GVAL, after
; FLT's FRAME wrote its own (in a SYSTEM's rows NAV's FRAME runs after it).
; The SPOOL (JMP) is priority 1 and always shown: its progress out of the
; spool's ticks, which are not kept - the stat block's drive says them again
; ((drive >> 2) + 9, or the escape spool's drive, NVF_LONG); the RECHARGE
; (CHG, NVB_CHARGE counting down from the drive) is priority 3, shown unless
; FLT's gauge weapon (DRW, HOT: 2) owns the gauge. DS = STATE, ES = NAV.
; Keeps ES; clobbers AX BX CX DX
nv_gauge:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor bx, bx                  ; BL = the source, BH = the value
    mov cl, [FS_pstat + FSS_drive]
    cmp byte [NV + NVB_MODE], NM_SPOOL
    jne .c
    mov al, cl                  ; the spool's ticks in all
    test byte [NV + NVB_FLAGS], NVF_LONG
    jnz .t
    shr al, 1
    shr al, 1
    add al, 9
.t:
    mov bl, RRGA_JMP
    mov dx, [NV + NVB_TIMER]    ; ticks left
    jmp short .v
.c:
    mov al, [es:RRSX + RRSX_GAUGE]
    cmp al, RRGA_DRW            ; FLT's gauge weapon (2 .. 4): kept
    jb .r
    cmp al, RRGA_HOTL
    jbe .k
.r:
    mov dl, [NV + NVB_CHARGE]   ; ticks left of the recharge
    or dl, dl
    jz .w                       ; none: the gauge empty
    xor dh, dh
    mov al, cl                  ; ...of the drive's
    mov bl, RRGA_CHG
.v:                             ; BH = (AL - DX) x 255 / AL, 0 past the end
    xor ah, ah
    or al, al
    jz .w0
    cmp dx, ax
    jae .w0
    mov ch, al
    sub ax, dx
    mov dx, 255
    mul dx
    div ch
    mov bh, al
    jmp short .w
.w0:
    xor bh, bh
.w:
    mov [es:RRSX + RRSX_GAUGE], bx
.k:
    pop es
    ret

; nv_vpserve - mode PANEL: the viewfinder's PLANET, which the screens ask
; for in the link (RRSL_VPOI, RRSL_VTAN - 17.21) and NAV makes, as its
; SYSTEM frame would make the backdrop (its ink, its night, its PHASE from
; where you are - nv_bdw), set dead ahead in the window at that tangent.
; The screens' FRAME ran first this frame and wrote the packet's head
nv_vpserve:
    mov es, [rr_ctx + RRC_SCENE]
    mov bl, 0FFh
    xchg bl, [es:RRSL + RRSL_VPOI]
    cmp bl, 0FFh
    je .r
    mov ax, [es:RRSL + RRSL_VTAN]
    mov [nv_vtan], ax
    push ds
    mov cx, ds
    mov ds, [rr_ctx + RRC_STATE]
    mov [NP_OWN], cx
    push bx
    call nv_dirs0
    pop bx
    jc .x
    xor bh, bh
    call nv_dptr                ; NP_D = its direction as displayed
    mov di, NP_D
    call nv_cp3
    mov es, [NP_OWN]
    mov ax, [es:nv_vtan]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov di, 6                   ; the light as displayed
    call nv_bdw
    xor ax, ax                  ; dead ahead in the window
    mov [es:RRSC_BD + RRSB_BLOB + RRSD_DIR], ax
    mov [es:RRSC_BD + RRSB_BLOB + RRSD_DIR + 2], ax
    mov word [es:RRSC_BD + RRSB_BLOB + RRSD_DIR + 4], 16384
.x:
    pop ds
.r:
    ret

; nv_vend - the first SYSTEM frame after a viewfinder (nv_vback): the
; packet ends R3D's window - RRSF_NAVX with w 0, no markers unless NAV's
; frame wrote some - so R3D makes the whole view afresh. DS = STATE
nv_vend:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    cmp byte [es:RRSL + RRSL_VBACK], 0  ; (the screens' word, 17.21)
    je .x
    mov byte [es:RRSL + RRSL_VBACK], 0
    test byte [es:RRSC_FLAGS], RRSF_NAVX
    jnz .x                      ; (NAV's frame wrote the extension: w 0)
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    xor ax, ax
    mov [es:RRSNX + RRSNX_NMARK], ax
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov [es:RRSNX + RRSNX_SUBW], ax
.x:
    mov es, [NP_OWN]
    ret

; nv_scanpos - WITH NO ENEMY, NO LOCAL OBJECT AND NO THING the scanner's
; dot is the selection (17.6, N6; 13.5.1's contact rule): its direction in
; the player's frame into the instrument block's POS, the RANGE 16384 (VID
; scales POS by it). A local object and a debris field are FLT's to publish
; (RRSIF_LOCAL, RR_ABI 19; RRSIF_FIELD, RR_ABI 22) - and with a local object
; NAV writes its NAME for the TGT well (RRSX_LNAME, RR_ABI 22, 50). DS = STATE,
; ES = ours
nv_scanpos:
    test byte [FS_flags], FSF_ENEMY ; (RR_ABI 116, 22.15.3: OBJECT - a civil
    jnz .x                          ; ship's dot is FLT's, as a hostile's)
    cmp byte [FS_lkind], 0
    jne .ln
    cmp byte [FS_thing + FST_tkind], 0  ; a field or a POD (RR_ABI 95): FLT's
    jne .x
    mov bl, [NV + NVB_SEL]
    cmp byte [NV + NVB_MODE], NM_SPOOL
    jb .s
    mov bl, [NV + NVB_DEST]
.s:
    cmp bl, 0FFh
    je .x
    xor bh, bh
    cmp byte [NV + NVB_MODE], NM_JUMP
    je .j
    push bx
    call nv_dirs0
    pop bx
    jc .x
    call nv_dptr
    jmp short .d
.j:
    cmp byte [NP_HAS + bx], 0
    je .x
    call nv_jdir
.d:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov bx, FS_WX
    mov di, RRSI + RRSI_POS
.c:
    push si
    push di
    push bx
    call nv_wcol
    pop bx
    pop di
    pop si
    mov [es:di], ax
    inc di
    inc di
    inc bx
    inc bx
    cmp bx, FS_WX + 6
    jb .c
    mov word [es:RRSI + RRSI_RANGE], 16384
.x:
    mov es, [NP_OWN]
    ret
.ln:                            ; the local object's NAME for the TGT well
    mov al, [NV + NVB_HERE]     ; (RRSX_LNAME, 13.5.1: its own cells,
    cmp al, 0FFh                ; not the enemy's words), its NULs as spaces
    jne .lp
    mov es, [NP_OWN]            ; (17.8.2) open space's one: THE TANKER - so
    mov es, [es:rr_ctx + RRC_SCENE] ; neither the TGT well nor the header
    mov word [es:RRSX + RRSX_LNAME], 'TA'   ; names the place it left
    mov word [es:RRSX + RRSX_LNAME + 2], 'NK'
    mov word [es:RRSX + RRSX_LNAME + 4], 'ER'
    mov word [es:RRSX + RRSX_LNAME + 6], '  '
    jmp short .x
.lp:
    call nv_snad
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov di, RRSX + RRSX_LNAME   ; (its own cells: RR_ABI 50)
    mov cx, 8
    cld
.lc:
    lodsb
    or al, al
    jnz .lw
    mov al, ' '
.lw:
    stosb
    loop .lc
    jmp short .x

; nv_fgeom - R3D's projection for this adapter (rrgeom.inc by RRG_FMT) and
; the view into NP_FX16.. NP_VH. ES = ours
nv_fgeom:
    mov si, rr_geom_herc
    mov al, [es:G(RRG_FMT)]
    cmp al, RRF_1BPP
    je .g
    mov si, rr_geom_cga
    cmp al, RRF_2BPP
    je .g
    mov si, rr_geom_planar16
.g:
    mov ax, [es:si + 10]
    mov [NP_FX16], ax
    mov ax, [es:si + 12]
    mov [NP_FY16], ax
    mov ax, [es:G(RRG_VW)]
    mov [NP_VW], ax
    mov ax, [es:G(RRG_VH)]
    mov [NP_VH], ax
    ret

; --- SYSTEM -------------------------------------------------------------------
nv_fsys:
    mov es, [es:rr_ctx + RRC_SCENE]
    cmp byte [es:RRSC_BD + RRSB_KIND], RRBD_NONE
    jne .mk                     ; FLT's area has the sky: it stands
    cmp byte [NV + NVB_MODE], NM_DROP
    jne .ar
    push es                     ; A DROP-OUT (N6): its pinned body's disc as
    mov es, [NP_OWN]            ; the jump drew it, so no frame is without it
    call nv_dpin
    pop es
    mov bl, al
    cmp bl, 0FFh
    je .mk
    call nv_full                ; (the drop-out's subject FULL - 11.7.2)
    xor bh, bh
    call nv_ddisc
    jmp .mk
.ar:
    call nv_dirs0
    jc .mk
    mov bl, [NE_HOLD]           ; (23.4.3) A HELD PLACE: its FORM the
    dec bl                      ; backdrop the whole time, along NE_HDIR
    js .pa                      ; at the area's ceiling (the ship is here:
    call nv_poib             ; FAST stands - nv_full); a place with no ; form, the area's pick (no square: HERE
    test byte [si + 15], 0Fh    ; is not on the sphere)
    jz .pa
    mov si, NE_HDIR
    mov di, NP_D
    call nv_cp3
    mov ax, NV_T_PLANET_AREA
    mov di, 6
    call nv_bdw
    jmp short .mk
.pa:
    mov dx, 8000h               ; the pick: the item furthest ahead (the
    mov di, 0FFFFh              ; first of equals), inside FA_ZMIN
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .pk
    mov si, NV + NVB_ITEM + 4
.pi:
    push cx
    push si
    push dx
    push di
    mov bx, FS_WX + 4
    call nv_wcol
    pop di
    pop dx
    pop si
    pop cx
    cmp di, 0FFFFh
    je .pt
    cmp ax, dx
    jle .pn
.pt:
    mov dx, ax
    mov di, si
.pn:
    add si, NV_ITEMSZ
    loop .pi
.pk:
    cmp di, 0FFFFh
    je .gl
    cmp dx, NV_FA_ZMIN
    jge .pw
.gl:
    call nv_gal                 ; no item in view: THE DECORATION (17.1.3)
    jmp short .mk
.pw:
    mov si, di                  ; NP_D = its direction, AX = t, BL = POI
    mov ax, [si]
    mov [NP_D], ax
    mov ax, [si + 2]
    mov [NP_D + 2], ax
    mov ax, [si + 4]
    mov [NP_D + 4], ax
    mov ax, [si - 2]
    mov bl, [si - 4]
    call nv_full                ; THE SUBJECT FULL (11.7.2)
    mov di, 6                   ; the light as displayed (NP_DISP)
    call nv_bdw
.mk:
    call nv_eff
    or al, al
    jnz .on
    cmp byte [NV + NVB_MODE], NM_SPOOL
    jne .x
    test byte [NV + NVB_FLAGS], NVF_OVERLAY
    jz .x
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .x
.on:
    call nv_dirs0
    jc .x
    mov byte [NP_W4 + 1], 1     ; the area's items size the squares
    mov es, [NP_OWN]
    mov byte [es:nv_mskip], 0FFh
    mov al, [NV + NVB_SEL]
    mov ah, NV_MKSQUARE
    mov si, NP_DISP
    mov di, 6
    call nv_marks
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    xor al, al
    call nv_navx
    jmp short nv_big
.x:
    mov byte [NP_NM], 0
    call nv_big                 ; no overlay: a large station still says NAVX,
    mov es, [NP_OWN]            ; and so does a PLANET's backdrop - its phase is
    mov es, [es:rr_ctx + RRC_SCENE] ; read under the flag alone (a drop-out drew
    jc .nx                      ; the half disc, 17.9)
    cmp byte [es:RRSC_BD + RRSB_KIND], RRBD_PLANET
    jne .xx
.nx:
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    xor al, al
    jmp nv_navx
.xx:
    ret

; nv_full - THE SUBJECT IS DRAWN FULL (REGULUS-SPEC 11.7.2; rrnav
; arrived_full): BL = the POI whose backdrop this frame writes (a SYSTEM
; frame's pick or drop-out disc, a JUMP's destination disc). The SUBJECT is
; HERE (the body arrived at), else - here FFh: a jump, its drop-out, the
; open space an abort or an interception left - the DESTINATION. When BL is
; the subject and no enemy is present, the packet's RRSF_FACET (FAST
; BACKDROPS: FLT's flags, or nv_pkflg's for a packet NAV writes whole) is
; cleared - this one backdrop FULL; every other body, the galaxy and any
; frame with an enemy keep the option's. The packet holds ONE backdrop, so
; the flag is that body's. The one place this is decided. DS = STATE, ES =
; SCENE. Clobbers BH
nv_full:
    mov bh, [NV + NVB_HERE]
    cmp bh, 0FFh
    jne .s
    mov bh, [NV + NVB_DEST]
.s:
    cmp bl, bh
    jne .r
    test byte [FS_flags], FSF_ENEMY
    jnz .r
    and byte [es:RRSC_FLAGS], ~RRSF_FACET & 0FFh
.r:
    ret

; nv_big - THE LOCAL OBJECT CLOSE UP (17.4, 17.9): no enemy, and inside
; DOCK_HU: object 1 LARGE, grown by g = gmax (DOCK_HU - lrange) / DOCK_HU
; (RRSOL_BIG | g << RRSOL_GSH; gmax NV_BIGG_MONO on CGA and Hercules,
; NV_BIGG_PLANAR on the planar card: N3's measured fit, 17.9.1). -> CF=1 when
; it grew one (the packet then needs RRSF_NAVX). Never a RING (FLB_RING, the
; lanegate): it is flown THROUGH, in true perspective (RRSOL_PERSP, FLT's
; fl_alocal; REGULUS-SPEC 11.3.3)
nv_big:
    test byte [FS_flags], FSF_ENEMY
    jnz .n
    test byte [FS_lbump + 1], FLB_RING >> 8
    jnz .n
    cmp byte [FS_lkind], 0
    je .n
    mov ax, NV_DOCK_HU
    sub ax, [FS_lrange]
    jbe .n
    mov es, [NP_OWN]
    mov cx, NV_BIGG_MONO
    cmp byte [es:G(RRG_FMT)], RRF_PLANAR16
    jne .g
    mov cx, NV_BIGG_PLANAR
.g:
    mul cx
    mov cx, NV_DOCK_HU
    div cx
    or al, al
    jz .n
    shl al, 1
    shl al, 1
    or al, RRSOL_BIG
    mov es, [es:rr_ctx + RRC_SCENE]
    cmp byte [es:RRSC_NOBJ], 2
    jb .n
    or [es:RRSC_OBJ + RRSO_SIZE + RRSO_LEVEL], al
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    stc
    ret
.n:
    clc
    ret

; nv_dirs0 - the direction tables for P, unless an area is being built
; (they are its scratch then): CF=1, none
nv_dirs0:
    cmp word [NP_TAG], 'NP'
    je .v
    cmp word [NP_BTAG], 'AB'
    jne .b
    stc
    ret
.b:
    push es
    mov es, [NP_OWN]
    call nv_dirs
    pop es
.v:
    mov ax, [NV + NVB_P]        ; (valid for this P: else the next tick
    cmp ax, [NP_P]              ; builds them)
    jne .n
    mov ax, [NV + NVB_P + 2]
    cmp ax, [NP_P + 2]
    jne .n
    mov ax, [NV + NVB_P + 4]
    cmp ax, [NP_P + 4]
    jne .n
    clc
    ret
.n:
    stc
    ret

; nv_navx - AL = RRSNX_FLAGS: the marker list NP_MK (NP_NM of them) into
; the packet's NAV extension. ES = SCENE
nv_navx:
    mov [es:RRSNX + RRSNX_FLAGS], al
    mov al, [NP_NM]
    mov [es:RRSNX + RRSNX_NMARK], al
    xor ax, ax
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov [es:RRSNX + RRSNX_SUBW], ax
    mov si, NP_MK
    mov di, RRSNX + RRSNX_MARK
    mov cx, NV_MAX_MARK * RRSNM_SIZE / 2
    cld
    rep movsw
    ret

; nv_pkflg - ES = ours: AH = the flags of a packet NAV writes whole (the
; jump's, the lane's): RRSF_EXT | RRSF_NAVX and the options' RRSF_ILACE and
; RRSF_FACET (5.3: FAST BACKDROPS is every template disc's - a jump's
; destination too; it was FLT's packet's alone)
nv_pkflg:
    push es
    mov es, [es:rr_ctx + RRC_SDS]
    mov ah, RRSF_EXT | RRSF_NAVX
    cmp byte [es:RR_OPT_OFF + RRO_ILACE], 0
    je .f
    or ah, RRSF_ILACE
.f:
    cmp byte [es:RR_OPT_OFF + RRO_FACET], 0
    je .g
    or ah, RRSF_FACET
.g:
    pop es
    ret

; nv_pkhead - ES = ours: the head of a packet NAV writes whole (the jump's,
; the lane's) - nv_pkflg's flags, the next serial, the light, no objects,
; backdrop, lines, turn, flash or marks -> ES = SCENE, AX = 0 (the dust is
; the caller's). Once, for both (size pass)
nv_pkhead:
    call nv_pkflg
    mov es, [es:rr_ctx + RRC_SCENE]
    mov [es:RRSC_FLAGS], ah
    inc word [es:RRSC_SEQ]
    mov word [es:RRSC_LIGHT], NV_LIGHT0
    mov word [es:RRSC_LIGHT + 2], NV_LIGHT1
    mov word [es:RRSC_LIGHT + 4], NV_LIGHT2
    xor ax, ax
    mov [es:RRSC_NOBJ], al
    mov [es:RRSC_BD + RRSB_KIND], ax    ; (and NBLOB)
    mov [es:RRSC_NLINE], al
    mov [es:RRSC_YAW], ax
    mov [es:RRSC_PITCH], ax
    mov [es:RRSC_ROLL], ax
    mov [es:RRSC_FLASH], ax
    mov [es:RRSC_NMARK], al
    ret

; --- JUMP ---------------------------------------------------------------------
nv_fjump:
    call nv_pkhead              ; (the options' ILACE and FACET: 5.3)
    mov byte [es:RRSC_NDUST], NV_JDUST
    mov ax, [NV + NVB_JT]       ; MOVE: the ease since the last packet,
    or ax, ax                   ; rrnav.jump_move(min(63, df >> 3))
    jz .mv
    cmp ax, [NV + NVB_JN]
    jbe .m0
    mov ax, [NV + NVB_JN]
.m0:
    push es
    mov es, [NP_OWN]
    call nv_easet
    pop es
.mv:
    mov bx, ax
    sub ax, [NP_FPREV]
    jae .m2
    xor ax, ax
.m2:
    mov [NP_FPREV], bx
    mov cl, 3
    shr ax, cl
    cmp ax, 63
    jbe .m3
    mov ax, 63
.m3:
    shl ax, 1
    shl ax, 1
    mov [es:RRSC_MOVE], ax
    ; the destination: a disc once it is one (its true sky, near), else the
    ; selection's mark; the dust STREAKS while its tangent is under
    ; NV_STREAK_T (then dots: N3's measured costs, 17.9.1)
    mov byte [NP_W4], RRSNXF_STREAK
    mov bl, [NV + NVB_DEST]
    call nv_full                ; THE SUBJECT FULL (11.7.2): the zoom in
    xor bh, bh
    mov [NP_AP], bx             ; the mark's selection: the destination
    call nv_ddisc
    jc .mk
    push es
    mov es, [NP_OWN]
    cmp dx, [es:nv_strk]        ; (by adapter: nv_pgeo)
    pop es
    jb .ds
    mov byte [NP_W4], 0
.ds:
    mov byte [NP_AP], 0FFh      ; a disc: no mark for it
.mk:
    mov byte [NP_W4 + 1], 0     ; no item sizes a mark
    mov al, [NV + NVB_DEST]     ; a destination drawn as a disc is no mark
    cmp byte [NP_AP], 0FFh
    je .sk
    mov al, 0FFh
.sk:
    mov es, [NP_OWN]
    mov [es:nv_mskip], al
    mov bl, [NV + NVB_DEST]     ; the destination's entry at the direction the
    xor bh, bh                  ; jump shows it (N6; the table is the tick's
    call nv_jdir                ; cosmetic round robin, rewritten every tick)
    mov di, bx
    shl di, 1
    mov ax, di
    shl di, 1
    shl di, 1
    add di, ax
    add di, NP_TRUE
    call nv_cp3
    mov al, [NP_AP]
    mov ah, NV_MKGLARE
    mov si, NP_TRUE
    mov di, 10
    call nv_marks
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov al, [NP_W4]
    jmp nv_navx

; nv_dpin - AL = the drop-out's PINNED body (rrnav.drop_pin): here when it
; is a body, else - an abort, an interception - the destination when it is
; one (N6: the jump drew it, so it stays where it was drawn), else 0FFh.
; DS = STATE, ES = ours. Clobbers BX SI
nv_dpin:
    mov al, [NV + NVB_HERE]
    call .b
    jnc .x
    mov al, [NV + NVB_DEST]
    call .b
    jnc .x
    mov al, 0FFh
.x:
    ret
.b:
    cmp al, 0FFh
    je .n
    mov bl, al
    call nv_poibk
    call nv_class
    mov al, bl
    jne .n
    clc
    ret
.n:
    stc
    ret

; nv_cp3 - SI -> 3 dw -> DI (both STATE). Keeps BX DX SI
nv_cp3:
    mov ax, [si]
    mov [di], ax
    mov ax, [si + 2]
    mov [di + 2], ax
    mov ax, [si + 4]
    mov [di + 4], ax
    ret

; nv_jdir - BX = the destination: SI -> the direction the jump SHOWS it at
; (rrnav.jump_dir, N6): its item's in the area the jump left, when it was
; one (that area is the block's until the drop-out publishes the next), else
; its true one (NP_TRUE). Keeps BX
nv_jdir:
    call nv_tptr
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .x
    push si
    mov si, NV + NVB_ITEM
.f:
    cmp [si], bl
    je .got
    add si, NV_ITEMSZ
    loop .f
    pop si
.x:
    ret
.got:
    add si, 4
    add sp, 2
    ret

; nv_ddisc - BX = a POI: the backdrop at the near ceiling when it is a disc,
; its TRUE tangent and the direction the jump shows it at (nv_jdir) - the
; jump's destination, and the body arrived at through the drop-out (N6). ES
; = SCENE. CF=0: drawn, DX = its tangent
nv_ddisc:
    cmp byte [NP_HAS + bx], 0
    je .no
    call nv_poik
    push es
    mov es, [NP_OWN]
    call nv_class
    pop es
    jne .no
    call nv_tptr
    push bx
    push ax
    mov bx, [si + 8]
    mov ah, 1
    call nv_dtan
    mov dx, ax                  ; DX = t, drawn
    pop ax
    pop bx
    cmp al, NVK_PLANET
    jne .dk
    cmp dx, NV_T_GLARE
    jb .no
.dk:
    push dx
    call nv_jdir
    mov di, NP_D
    call nv_cp3
    pop ax
    push ax
    mov di, 10                  ; the light as it truly is (NP_TRUE)
    call nv_bdw
    pop dx
    clc
    ret
.no:
    stc
    ret

; nv_gal - THE DECORATION (17.1.3; rrnav.galaxy_fields): the sun's aux
; byte names a galaxy (80h; bit 5 below the plane, bits 0-4 the azimuth in
; 1/32 turn): drawn at NV_T_GAL when its z is inside FA_ZMIN and the area's
; rule holds it apart from every kept item - lit by the system's pole, the
; eye its own direction. ES = SCENE. Clobbers all but BP
nv_gal:
    cmp byte [SYP + 5], NVK_SUN
    jne .x
    mov al, [SYP + 9]
    test al, 80h
    jz .x
    push es
    mov es, [NP_OWN]
    mov bl, al
    and bx, 31
    shl bx, 1
    shl bx, 1
    mov dx, [es:nv_galt + bx]   ; NP_D = its world direction
    mov [NP_D], dx
    mov dx, [es:nv_galt + bx + 2]
    mov [NP_D + 2], dx
    mov dx, NV_GAL_Z
    test al, 20h
    jz .z
    neg dx
.z:
    mov [NP_D + 4], dx
    mov si, NP_D                ; in view?
    mov bx, FS_WX + 4
    call nv_wcol
    cmp ax, NV_FA_ZMIN
    jl .no
    mov cl, [NV + NVB_NITEM]    ; apart from every item: dot > cos(GAL_ANG +
    xor ch, ch                  ; its rule angle), or that angle past 512,
    jcxz .ok                    ; is too close
    mov si, NV + NVB_ITEM
.i:
    push cx
    push si
    mov al, [si + 1]
    mov bx, [si + 2]
    call nv_rule
    add ax, NV_GAL_ANG
    cmp ax, 512
    ja .ni
    call nv_cos
    pop si
    push si
    push ax
    add si, 4
    mov di, NP_D
    call nv_dot
    pop dx
    cmp ax, dx
    jg .ni
    pop si
    pop cx
    add si, NV_ITEMSZ
    loop .i
.ok:
    pop es
    mov byte [es:RRSC_BD + RRSB_KIND], RRBD_GALAXY
    mov byte [es:RRSC_BD + RRSB_NBLOB], 1
    mov si, NP_D
    call nv_view
    call nv_vblob
    mov word [es:di + RRSD_RADIUS], NV_T_GAL
    mov byte [es:di + RRSD_INK], 0
    mov byte [es:RRSC_BD + RRSB_NIGHTINK], 0
    mov word [es:RRSC_BD + RRSB_NIGHTX], 95 << 8 | 57
    mov byte [es:RRSC_BD + RRSB_PHASE], 0
    xor ax, ax                  ; the pole the light, the eye NP_D
    mov [NP_V], ax
    mov [NP_V + 2], ax
    mov word [NP_V + 4], 16384
    mov byte [NP_W3 + 1], 0
    jmp nv_bdw.e1
.ni:
    pop si
    pop cx
.no:
    pop es
.x:
    ret

; nv_bdw - THE BACKDROP: POI BL seen along NP_D (world) at tangent AX; DI =
; the light's table: 6 NP_DISP, 10 NP_TRUE (its bytes a POI). ES = SCENE
nv_bdw:
    mov [NP_W1], ax             ; t
    mov [NP_W2], di
    call nv_poib
    mov [NP_U], si              ; (its record: a planet's light, below)
    mov al, [si + 8]            ; the ink
    mov [NP_W3 + 1], al
    mov al, [si + 5]
    mov [NP_W3], al             ; the kind
    mov si, NP_D                ; NP_V = it in view space
    call nv_view
    mov al, [NP_W3]
    cmp al, NVK_NEBULA
    jne .sp
    jmp nv_bneb
.sp:
    mov ah, RRBD_SUN
    cmp al, NVK_SUN
    je .k
    mov ah, RRBD_PLANET
.k:
    mov si, [NP_U]              ; a FORM (17.1.1, GENVER 5): its template
    mov al, [si + 15]           ; kind - a star's drawn at its flare, 2 t
    and al, 0Fh                 ; (bits 4-7 its variant, 17.1.2)
    jz .k1
    cmp ah, RRBD_SUN
    mov ah, al
    jne .k1
    shl word [NP_W1], 1
.k1:
    mov [es:RRSC_BD + RRSB_KIND], ah
    mov byte [es:RRSC_BD + RRSB_NBLOB], 1
    call nv_vblob
    mov ax, [NP_W1]
    mov [es:di + RRSD_RADIUS], ax
    mov al, [NP_W3 + 1]
    mov [es:di + RRSD_INK], al
    mov al, [es:RRSC_BD + RRSB_KIND]
    cmp al, RRBD_SUN
    je .x
    mov ah, NV_INKNIGHT         ; a planet's night ink; a form's RRSB_VARIANT
    cmp al, RRBD_PLANET
    je .ni
    mov si, [NP_U]
    mov ah, [si + 15]
    mov cl, NV_FORM_VSH
    shr ah, cl
.ni:
    mov [es:RRSC_BD + RRSB_NIGHTINK], ah
    mov word [es:RRSC_BD + RRSB_NIGHTX], 95 << 8 | 57   ; (no light)
    mov byte [es:RRSC_BD + RRSB_PHASE], 0
    mov bl, [SY + 6]            ; a light (the table has it: not HERE)?
    xor bh, bh
    cmp byte [NP_HAS + bx], 0
    jne .lt
.pz:
    cmp byte [es:RRSC_BD + RRSB_KIND], RRBD_PLANET
    je .x                       ; A FORM with no light at it (none, or it IS
    xor ax, ax                  ; the light): the system's pole turns it
    mov [NP_V], ax
    mov [NP_V + 2], ax
    mov word [NP_V + 4], 16384
    jmp short .lt2
.x:
    ret
.lt:
    call nv_poi                 ; THE LIGHT AT THE PLANET (17.9, 2026-12-06):
    mov di, [NP_U]              ; the light's direction from the planet's
    mov ax, [si]                ; own place - one vector a planet, the same
    sub ax, [di]                ; in a jump, a drop-out, an area and the
    mov [NP_V], ax              ; viewfinder, so no nudge and no motion of
    mov ax, [si + 2]            ; yours moves the phase (rrnav.bd_fields).
    sub ax, [di + 2]            ; NP_V is free: the disc's view direction
    mov [NP_V + 2], ax          ; is in the packet already
    mov cl, NV_ZSH
    mov al, [si + 4]
    cbw
    shl ax, cl
    mov dx, ax
    mov al, [di + 4]
    cbw
    shl ax, cl
    sub dx, ax
    mov [NP_V + 4], dx
    mov si, NP_V
    call nv_unit
    jc .pz                      ; (the light at the planet: none to have)
.lt2:
    mov si, [NP_U]              ; THE EYE LINE the phase is taken along
    mov bx, NV + NVB_P          ; (rrnav.eye_dir, eye_at): the planet's
    cmp byte [NV + NVB_MODE], NM_JUMP   ; TRUE direction from P - for a
    jne .e                      ; jump's destination from the stop point
    mov ax, si                  ; Ps, so the jump shows the phase its
    sub ax, SYP                 ; arrival will - into NP_R
    mov cl, 4
    shr ax, cl
    cmp al, [NV + NVB_DEST]
    jne .e
    mov bx, NV + NVB_PS
.e:
    call nv_pdr
    mov byte [NP_W3 + 1], 0     ; (0: none, the displayed d instead)
    mov si, NP_R
    call nv_unit
    jc .e1
    mov byte [NP_W3 + 1], 1
.e1:
    mov si, NP_V                ; PHASE = -((dot14(light, eye) 127) >> 14)
    mov di, NP_D
    cmp byte [NP_W3 + 1], 0
    je .pd
    mov di, NP_R
.pd:
    call nv_dot                 ; AX = s (keeps SI DI)
    push ax
    mov cx, 127
    imul cx
    call nv_sar14
    neg ax
    call nv_c127
    mov [es:RRSC_BD + RRSB_PHASE], al
    mov si, di                  ; THE NIGHT (rrnav.night_vec, 17.9): the
    mov bx, FS_WX               ; light across the eye line, in the disc's
    call nv_wcol                ; own frame, so only a roll turns it. NP_U
    mov [NP_U], ax              ; = the eye in view space (y down), its z
    mov bx, FS_WX + 2           ; made g = 8192 + (vz SAR 1)
    call nv_wcol
    neg ax
    mov [NP_U + 2], ax
    mov bx, FS_WX + 4
    call nv_wcol
    sar ax, 1
    add ax, 8192
    mov [NP_U + 4], ax
    mov si, NP_V                ; L, the light in the player's frame
    mov bx, FS_WX
    call nv_wcol
    push ax                     ; L.x
    mov bx, FS_WX + 2
    call nv_wcol
    push ax                     ; L.y
    mov bx, FS_WX + 4
    call nv_wcol
    sar ax, 1
    pop bx                      ; L.y
    pop cx                      ; L.x
    pop dx                      ; s
    sar dx, 1
    add ax, dx
    mov [NP_V], ax              ; h = (s SAR 1) + (L.z SAR 1)
    mov [NP_V + 2], cx
    xchg ax, bx                 ; ny = (L.y g + vy h) >> 21
    imul word [NP_U + 4]
    mov cx, ax
    mov bx, dx
    mov ax, [NP_U + 2]
    imul word [NP_V]
    add ax, cx
    adc dx, bx
    mov cl, 5
    sar dx, cl
    push dx
    mov ax, [NP_V + 2]          ; nx = (vx h - L.x g) >> 21
    imul word [NP_U + 4]
    mov cx, ax
    mov bx, dx
    mov ax, [NP_U]
    imul word [NP_V]
    sub ax, cx
    sbb dx, bx
    mov cl, 5
    sar dx, cl
    pop ax                      ; DX = nx, AX = ny
    mov [NP_U], dx
    mov [NP_U + 2], ax
    mov bx, dx                  ; |nx| + |ny| < 8: (57, 95)
    or bx, bx
    jns .a1
    neg bx
.a1:
    mov dx, ax
    or dx, dx
    jns .a2
    neg dx
.a2:
    add bx, dx
    cmp bx, 8
    jb .nn
    mov ax, [NP_U]
    call nv_c127
    mov [es:RRSC_BD + RRSB_NIGHTX], al
    mov ax, [NP_U + 2]
    call nv_c127
    mov [es:RRSC_BD + RRSB_NIGHTY], al
.nn:
    ret

; nv_c127 - AX clamped to -127..127
nv_c127:
    cmp ax, 127
    jle .a
    mov ax, 127
.a:
    cmp ax, -127
    jge .b
    mov ax, -127
.b:
    ret

; nv_view2 - nv_view's x and y alone (the caller has z). Keeps SI
nv_view2:
    mov bx, FS_WX
    call nv_wcol
    mov [NP_V], ax
    mov bx, FS_WX + 2
    call nv_wcol
    neg ax
    mov [NP_V + 2], ax
    ret

; nv_vblob - ES = SCENE: DI -> the backdrop's first blob, its direction
; NP_V. nv_viewi - nv_view, and NP_V into [SI] too. nv_p0p - P0 = P. Each
; once, for its callers (size pass)
nv_vblob:
    mov di, RRSC_BD + RRSB_BLOB
    mov ax, [NP_V]
    mov [es:di + RRSD_DIR], ax
    mov ax, [NP_V + 2]
    mov [es:di + RRSD_DIR + 2], ax
    mov ax, [NP_V + 4]
    mov [es:di + RRSD_DIR + 4], ax
    ret
nv_viewi:
    call nv_view
    mov ax, [NP_V]
    mov [si], ax
    mov ax, [NP_V + 2]
    mov [si + 2], ax
    mov ax, [NP_V + 4]
    mov [si + 4], ax
    ret
nv_p0p:
    mov ax, [NV + NVB_P]
    mov [NV + NVB_P0], ax
    mov ax, [NV + NVB_P + 2]
    mov [NV + NVB_P0 + 2], ax
    mov ax, [NV + NVB_P + 4]
    mov [NV + NVB_P0 + 4], ax
    ret

; nv_view - SI -> a world direction -> NP_V = it in view space (to_view:
; the player's frame, y down). Clobbers AX BX CX DX DI
nv_view:
    call nv_view2
    mov bx, FS_WX + 4
    call nv_wcol
    mov [NP_V + 4], ax
    ret

; nv_bneb - a NEBULA (backdrop_of): U = unit14(e x d), e the axis d is least
; along, V = d x U; its blobs d + (U >> ush) +- (V >> vsh), in view space
nv_bneb:
    mov byte [es:RRSC_BD + RRSB_KIND], RRBD_NEBULA
    mov byte [es:RRSC_BD + RRSB_NBLOB], NV_NBLOB
    push word [NP_V]            ; (the view direction, kept)
    push word [NP_V + 2]
    push word [NP_V + 4]
    xor bx, bx                  ; a = the least |d| (the first)
    mov dx, 7FFFh
    xor si, si
.a:
    mov ax, [NP_D + si]
    or ax, ax
    jns .a1
    neg ax
.a1:
    cmp ax, dx
    jae .a2
    mov dx, ax
    mov bx, si
.a2:
    inc si
    inc si
    cmp si, 6
    jb .a
    xor ax, ax
    mov [NP_R], ax
    mov [NP_R + 2], ax
    mov [NP_R + 4], ax
    mov word [NP_R + bx], 16384
    mov si, NP_R
    mov di, NP_D
    mov bx, NP_U
    call nv_cross
    mov si, NP_U
    call nv_unit
    mov si, NP_D
    mov di, NP_U
    mov bx, NP_R                ; NP_R = V (world)
    call nv_cross
    mov si, NP_U                ; NP_U = U in view space
    call nv_viewi
    mov si, NP_R                ; NP_R = V in view space
    call nv_viewi
    pop word [NP_V + 4]
    pop word [NP_V + 2]
    pop word [NP_V]
    mov di, RRSC_BD + RRSB_BLOB
    xor bp, bp                  ; BP = the template's row offset
.b:
    xor si, si
.bc:
    mov ax, [NP_V + si]
    push es
    mov es, [NP_OWN]
    mov cl, [es:nv_nebt + bp]   ; ush: U
    pop es
    mov bx, NP_U
    call .term
    push es
    mov es, [NP_OWN]
    mov cl, [es:nv_nebt + bp + 1]   ; vsh: V
    pop es
    mov bx, NP_R
    call .term
    push di
    add di, si
    mov [es:di + RRSD_DIR], ax
    pop di
    inc si
    inc si
    cmp si, 6
    jb .bc
    push es
    mov es, [NP_OWN]
    mov ax, [es:nv_nebt + bp + 2]
    mov cl, [es:nv_nebt + bp + 4]
    pop es
    mov [es:di + RRSD_RADIUS], ax
    mov [es:di + RRSD_INK], cl
    add di, RRSD_SIZE
    add bp, 5
    cmp bp, NV_NBLOB * 5
    jb .b
    ret
; .term - AX +- ([BX + SI] SAR (CL & 7Fh)) by CL's bit 7; CL & 7Fh = 0: none
.term:
    mov ch, cl
    and cl, 7Fh
    jz .tx
    mov dx, [bx + si]
    sar dx, cl
    test ch, 80h
    jz .tp
    sub ax, dx
    ret
.tp:
    add ax, dx
.tx:
    ret

; nv_marks - THE MARKER LIST (markers()): AL = the selection (0FFh none), AH
; = the style of the rest, SI -> the direction table (DI bytes a POI; a POI
; with NP_HAS 0 has none), NP_W4 + 1 = 1: the area's items size theirs ->
; NP_MK, NP_NM. Candidates: the selection, then by cosine off the nose (the
; lower index of equals), ahead only; MAX_MARK made at most
nv_marks:
    mov es, [NP_OWN]            ; (its scratch: ours)
    mov [es:nv_msel], al
    mov [es:nv_msty], ah
    mov [es:nv_mtab], si
    mov [es:nv_mstr], di
    mov byte [NP_NM], 0
    xor bx, bx                  ; each POI's cosine, and the candidates' mask
    mov word [es:nv_mmask], 0
.z:
    cmp bl, [SY + 3]
    jae .zx
    cmp byte [NP_HAS + bx], 0
    je .zn
    cmp bl, [es:nv_mskip]
    je .zn
    call .dir
    push bx
    mov bx, FS_WX + 4
    call nv_wcol
    pop bx
    mov si, bx
    shl si, 1
    mov [es:nv_fz + si], ax
    cmp ax, NV_FA_ZMIN          ; (51 degrees off the nose: never in a view)
    jge .zc
    cmp bl, [es:nv_msel]
    jne .zn
.zc:
    mov ax, 1
    mov cl, bl
    shl ax, cl
    or [es:nv_mmask], ax
.zn:
    inc bx
    jmp short .z
.zx:
.next:                          ; the next candidate: the selection first
    cmp byte [NP_NM], NV_MAX_MARK
    jae .done
    mov ax, [es:nv_mmask]
    or ax, ax
    jz .done
    mov bl, [es:nv_msel]
    cmp bl, 0FFh
    je .mx
    xor bh, bh
    mov ax, 1
    mov cl, bl
    shl ax, cl
    test [es:nv_mmask], ax
    jnz .got
.mx:
    mov dx, 8000h               ; the largest cosine
    mov bl, 0FFh
    xor cx, cx
.ml:
    cmp cl, [SY + 3]
    jae .mg
    mov ax, 1
    shl ax, cl
    test [es:nv_mmask], ax
    jz .mn
    mov si, cx
    shl si, 1
    mov ax, [es:nv_fz + si]
    cmp bl, 0FFh
    je .mt
    cmp ax, dx
    jle .mn
.mt:
    mov dx, ax
    mov bl, cl
.mn:
    inc cx
    jmp short .ml
.mg:
    xor bh, bh
.got:
    mov ax, 1
    mov cl, bl
    shl ax, cl
    not ax
    and [es:nv_mmask], ax
    call .one
    jmp short .next
.done:
    ret
; .dir - BX = a POI -> SI -> its direction in the table
.dir:
    mov ax, bx
    mul word [es:nv_mstr]
    add ax, [es:nv_mtab]
    mov si, ax
    ret
; .one - BX = a candidate: its mark, if it makes one
.one:
    mov [NP_W1], bx
    call .dir
    call nv_view2               ; NP_V: x, y (down); z the frame's cosine
    mov si, [NP_W1]
    shl si, 1
    mov ax, [es:nv_fz + si]
    mov [NP_V + 4], ax          ; project_centre: z >= ZMIN, |x| >> 2 < z,
    cmp ax, NV_ZMIN             ; |y| >> 2 < z
    jl .off
    mov cx, ax
    mov ax, [NP_V]
    call .q
    jae .off
    mov ax, [NP_V + 2]
    call .q
    jae .off
    mov ax, [NP_V]              ; x = ((cx16 + 8) >> 4) + w / 2
    mov bx, [NP_FX16]
    call .proj
    mov dx, [NP_VW]
    shr dx, 1
    add ax, dx
    mov [NP_W2], ax
    mov ax, [NP_V + 2]
    mov bx, [NP_FY16]
    call .proj
    mov dx, [NP_VH]
    shr dx, 1
    add ax, dx
    mov [NP_W3], ax
    mov al, NV_MARK_HALF        ; half: the selection's, or round a kept
    mov bx, [NP_W1]             ; body's disc
    cmp bl, [es:nv_msel]
    jne .h1
    mov al, NV_SEL_HALF
.h1:
    xor ah, ah
    mov [NP_U], ax
    cmp byte [NP_W4 + 1], 0
    je .h3
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .h3
    mov si, NV + NVB_ITEM
.h2:
    cmp [si], bl
    je .ht
    add si, NV_ITEMSZ
    loop .h2
    jmp short .h3
.ht:
    mov ax, [si + 2]            ; min(((t fy16) >> 16) + 3, 40)
    mul word [NP_FY16]
    add dx, 3
    cmp dx, NV_MARK_DISC_MAX
    jbe .h4
    mov dx, NV_MARK_DISC_MAX
.h4:
    cmp dx, [NP_U]
    jbe .h3
    mov [NP_U], dx
.h3:
    mov ax, [NP_U]              ; hx = half fx16 / fy16
    mul word [NP_FX16]
    div word [NP_FY16]
    mov [NP_U + 2], ax
    mov ax, [NP_W2]             ; in view: -hx <= x < w + hx, -half <= y <
    mov dx, [NP_U + 2]          ; h + half
    neg dx
    cmp ax, dx
    jl .ov
    neg dx
    add dx, [NP_VW]
    cmp ax, dx
    jge .ov
    mov ax, [NP_W3]
    mov dx, [NP_U]
    neg dx
    cmp ax, dx
    jl .ov
    neg dx
    add dx, [NP_VH]
    cmp ax, dx
    jge .ov
    mov al, [es:nv_msty]
    mov bx, [NP_W1]
    cmp bl, [es:nv_msel]
    jne .st
    mov al, NV_MKSELECT
.st:
    mov ah, byte [NP_U]
    jmp short .put
.ov:                            ; a selection just off the view: on its edge
    mov bx, [NP_W1]
    cmp bl, [es:nv_msel]
    jne .ox
    mov ax, [NP_W2]
    mov dx, [NP_VW]
    sub dx, 5
    call .clamp
    mov [NP_W2], ax
    mov ax, [NP_W3]
    mov dx, [NP_VH]
    sub dx, 5
    call .clamp
    mov [NP_W3], ax
.edge:
    mov al, NV_MKEDGE
    mov ah, 3
.put:                           ; (x, y, half, style, ink, tag)
    mov bl, [NP_NM]
    xor bh, bh
    mov cl, 3
    shl bx, cl
    add bx, NP_MK
    mov cx, [NP_W2]
    mov [bx + RRSNM_X], cx
    mov cx, [NP_W3]
    mov [bx + RRSNM_Y], cx
    mov [bx + RRSNM_HALF], ah
    mov [bx + RRSNM_STYLE], al
    mov cl, NV_INKMARK
    cmp al, NV_MKSQUARE
    je .i
    mov cl, NV_INKGLARE
    cmp al, NV_MKGLARE
    je .i
    mov cl, NV_INKSEL
.i:
    mov [bx + RRSNM_INK], cl
    mov cl, [NP_W1]
    inc cl
    mov [bx + RRSNM_TAG], cl
    inc byte [NP_NM]
.ox:
    ret
.off:                           ; no projection: the selection on the edge
    mov bx, [NP_W1]             ; of the view, by the larger of x and y
    cmp bl, [es:nv_msel]
    jne .ox
    mov ax, [NP_V]
    or ax, ax
    jns .e1
    neg ax
.e1:
    mov cx, [NP_V + 2]
    or cx, cx
    jns .e2
    neg cx
.e2:
    cmp ax, cx
    jae .e3
    mov ax, cx
.e3:
    or ax, ax
    jnz .e4
    inc ax
.e4:
    mov [NP_U], ax              ; m
    mov ax, [NP_VW]
    mov bx, [NP_V]
    call .em
    mov [NP_W2], ax
    mov ax, [NP_VH]
    mov bx, [NP_V + 2]
    call .em
    mov [NP_W3], ax
    jmp .edge
; .em - AX = the view's size, BX = the component -> AX = size / 2 +
; trunc(c (size / 2 - 4) / m)
.em:
    shr ax, 1
    push ax
    sub ax, 4
    imul bx
    idiv word [NP_U]
    pop dx
    add ax, dx
    ret
; .q - AX = x, CX = z -> CF=0 (jae: off) when |x| >> 2 >= z
.q:
    or ax, ax
    jns .q1
    neg ax
.q1:
    shr ax, 1
    shr ax, 1
    cmp ax, cx
    ret
; .proj - AX = a component, CX = z, BX = f16 -> AX = ((trunc(x 4096 / z)
; f16) >> 12 + 8) >> 4. Keeps CX
.proj:
    push cx
    mov dx, 4096
    imul dx
    idiv cx
    imul bx
    mov cl, 4
.p1:
    shl ax, 1
    rcl dx, 1
    dec cl
    jnz .p1
    add dx, 8
    mov cl, 4
    sar dx, cl
    mov ax, dx
    pop cx
    ret
; .clamp - AX into 4 .. DX
.clamp:
    cmp ax, 4
    jge .c1
    mov ax, 4
.c1:
    cmp ax, dx
    jle .c2
    mov ax, dx
.c2:
    ret

; --- THE MESSAGE LINE (17.6) ------------------------------------------------
; RRSI_NOTE with NAV's own serials (80h..FFh; SHL's are under 80h and it
; expires only its own): a refusal or INTERCEPTED for NV_NOTET ticks, else
; the offer, else the selection's line (sel_text), else none. Written only
; when what it shows changes (NP_NKEY): a note is a cockpit redraw
nv_note:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    cmp byte [es:RRSI + RRSI_NOTE], 0
    jne .own                    ; a note stands (ours, or SHL's: it wins)
    mov ax, 0FFFFh              ; ours was cleared (SHL clears the line as a
    xchg ax, [NP_NKEY]          ; flying mode begins - SYSTEM to JUMP and
    or ax, ax                   ; back): said again below
    jz .rk                      ; (RR_SIMVER 52, 17.6) A TIMED NOTE cut off so -
    cmp ax, 0020h               ; SUB FUEL TOO LOW by the jump's start, SUB
    ja .own                     ; FUEL EMPTY by the drop-out - is said AGAIN,
    cmp byte [NP_RF], 0         ; its whole time, unless the ticks gave a
    jne .own                    ; newer one - without its tone again
    mov byte [NP_NQ], 1         ; (a refusal's tone is the refusal's, said
    mov [NP_RF], al             ; once: nv_nput)
    cmp al, 20h                 ; (INTERCEPTED: NP_EVT's)
    jne .own
    mov [NP_EVT], al
    mov byte [NP_RF], 0
    jmp short .own
.rk:
    mov [NP_NKEY], ax           ; (nothing was ours: 0 kept)
.own:
    mov es, [NP_OWN]
    mov al, [NP_RF]
    or al, al
    jz .e
    mov byte [NP_RF], 0
.rf:
    xor ah, ah
    mov [NP_NKEY + 2 - 2], ax   ; (a key of its own: 0001..0005)
    jmp short .timed
.e:
    cmp byte [NP_EVT], 0
    je .t
    mov byte [NP_EVT], 0
    mov word [NP_NKEY], 0020h
.timed:
    mov ax, [es:nv_now]
    mov [NP_NT0], ax
    call nv_ntext
    jmp nv_nput
.t:
    mov ax, [NP_NKEY]           ; a timed note still up?
    cmp ax, 0020h
    ja .k
    or ax, ax
    jz .k
    mov dx, NV_NOTEBT           ; (19.5.2) HULL BREACH briefly, then what it
    cmp al, NVRF_BREACH         ; lost for longer: rrnav.NOTE_*_T
    je .tt
    mov dx, NV_NOTELT
    cmp al, NVRF_LOST
    je .tt
    mov dx, NV_NOTET
.tt:
    mov ax, [es:nv_now]
    sub ax, [NP_NT0]
    cmp ax, dx
    jae .k
    ret
.k:
    push es                     ; a run's save note holds the line (the
    mov es, [es:rr_ctx + RRC_SCENE] ; link's RRSL_NHOLD, SHL's: 18.22) - what
    cmp byte [es:RRSL + RRSL_NHOLD], 0 ; it would show is worked out again
    mov al, [es:RRSL + RRSL_LOSS]   ; (once the hold is gone; and WHAT A
    pop es                      ; BREACH LOST, 19.5.2, once nothing timed
    jne .x                      ; stands: a refusal of its own)
    or al, al
    mov al, NVRF_LOST
    jnz .rf
    mov ax, 0040h               ; IN A LANE: LANE TO <node> (G6)
    cmp byte [NV + NVB_MODE], NM_LANE
    je .c
    call nv_fsalvq              ; what it should show now: (12.10.10.1) THE
    mov ax, 0050h               ; SALVAGE KEY's offer, a debris field's load
    jnc .c                      ; (R:SALVAGE DEBRIS) - before a hail, which
    mov al, 30h                 ; stands 15 s and after a kill is the dead
    push es                     ; pilot's; a HAIL (N6; raised by the
    mov es, [es:rr_ctx + RRC_SCENE] ; screens, the link: 17.21)...
    cmp byte [es:RRSL + RRSL_HSAID], 0
    pop es
    jne .c
    mov ax, NV_NOTE_BEACON      ; (F2, 17.8.2) THE BEACON's offer: ENTER:
    cmp byte [NV + NVB_FSTATE], NVFE_BEACON ; LIGHT BEACON in an AREA, out
    jne .k2                     ; of contact, the overlay off
    cmp byte [NV + NVB_MODE], NM_AREA
    jne .k2
    test byte [NV + NVB_FLAGS], NVF_CONTACT | NVF_OVERLAY
    jz .c
.k2:
    test byte [NV + NVB_FLAGS], NVF_OFFER
    jz .s
    mov ax, NV_NOTE_DTANK       ; (here open space: the TANKER's, ENTER:DOCK
    cmp byte [NV + NVB_HERE], 0FFh  ; TANKER)
    je .c
    mov al, [NV + NVB_HERE]
    call nv_pworked             ; ...here's, but not a place worked this run
    jc .s
    call nv_pskim               ; (27.12) a GAS GIANT a run skims, not dry,
    jnc .k3                     ; under the docking speed: R:SKIM <name>
    or ah, ah
    jz .k3
    mov cx, [FS_pspeed]
    or cx, cx
    jns .k4
    neg cx
.k4:
    cmp cx, NV_DOCK_SPEED
    mov ah, 3
    jb .c
.k3:
    mov ah, 2
    jmp short .c
.s:
    xor ax, ax                  ; (none, unless the selection's: nv_fsalvq
    mov bl, [NV + NVB_SEL]      ; leaves AX its speed, nv_pworked AL here -
    cmp bl, 0FFh                ; a garbage key was a garbage line)
    je .c
    test byte [NV + NVB_FLAGS], NVF_OVERLAY
    jnz .s1
    cmp byte [NV + NVB_MODE], NM_AREA
    je .c
.s1:
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .c
    mov al, bl
    mov ah, 1
.c:
    cmp ax, [NP_NKEY]
    je .same
    mov [NP_NKEY], ax
    or ax, ax
    jz nv_nclr
    call nv_ntext
    jmp nv_nput
.x:
    ret

.same:                          ; IN A JUMP the selection's range counts
    cmp ah, 1                   ; down: its line made again every 9 ticks
    jne .x2                     ; and written when it reads otherwise (N6)
    cmp byte [NV + NVB_MODE], NM_JUMP
    jne .x2
    mov ax, [es:nv_now]
    sub ax, [NP_NT0]
    cmp ax, 9
    jb .x2
    mov ax, [es:nv_now]
    mov [NP_NT0], ax
    call nv_ntext
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov si, NP_TXT
    mov di, RRSI + RRSI_NOTET
    mov cx, RRSI_NOTEN / 2
    cld
    repe cmpsw
    je .x2
    jmp nv_nput
.x2:
    ret

; nv_ntext - NP_TXT, NUL-padded, for the key NP_NKEY. ES = ours
nv_ntext:
    push ds
    pop es                      ; (STATE: the text and the record)
    mov di, NP_TXT
    mov cx, RRSI_NOTEN / 2
    xor ax, ax
    cld
    rep stosw
    mov di, NP_TXT
    mov es, [NP_OWN]
    mov ax, [NP_NKEY]
    cmp ax, 0030h               ; a HAIL: <NAME> C:ANSWER (N6), the one
    jne .ri                     ; the screens hold (the link, 17.21)
    mov es, [es:rr_ctx + RRC_SCENE]
    mov bx, [es:RRSL + RRSL_HK]
    mov es, [NP_OWN]
    cmp bl, RRT_TK_PIRATE
    jne .hs
    mov cl, [FS_epilot]         ; ITS PILOT's name (21.2: nv_pnames by id,
    xor ch, ch                  ; past the table the first)
    dec cl
    cmp cl, NV_NPNAME
    jb .hp
    xor cl, cl
.hp:
    mov si, nv_pnames
    jcxz .hc
.hn:
    cmp byte [es:si], 0
    lea si, [si + 1]
    jne .hn
    loop .hn
.hc:
    call nv_scopy
    jmp short .ha
.hs:
    mov al, bh
    call nv_sname
.ha:
    mov si, nv_s_answ
    call nv_scopy
    mov byte [NP_TXT + RRSI_NOTEN - 1], 0
    ret
.ri:
    cmp ax, 0040h
    jne .ri1
    jmp nv_lnote
.ri1:
    cmp ax, 0020h
    jne .r
    mov si, nv_s_icpt
    cmp byte [NE_HOST], 0           ; (23.16.2.1) a HOLD turned hostile
    je .ic
    mov si, nv_s_host
.ic:
    jmp nv_scopy
.r:
    mov si, nv_s_rdeb
    cmp ax, 0050h               ; (12.10.10) a debris field's load on offer
    je .rc
    mov si, nv_s_beacon         ; (F2) the beacon's offer, the tanker's
    cmp ax, NV_NOTE_BEACON
    je .rc
    mov si, nv_s_dtank
    cmp ax, NV_NOTE_DTANK
    jne .r0
.rc:
    jmp nv_scopy
.r0:
    or ah, ah
    jnz .o
    cmp al, NVRF_LOST           ; (19.5.2) WHAT A BREACH LOST: the link's
    jne .rn                     ; text, SCR's, said once
    mov es, [es:rr_ctx + RRC_SCENE]
    mov si, RRSL + RRSL_LOSS
    call nv_scopy
    mov byte [es:RRSL + RRSL_LOSS], 0
    ret
.rn:
    cmp al, NVRF_JAMMED         ; (RR_SIMVER 57, 17.8.3) DRIVE INTERDICTED:
    jne .rn1                    ; the jam's number and tone, its own words
    mov si, nv_s_intd
    call nv_intd
    jc .rc
.rn1:
    mov si, nv_rftext           ; RF_* n: the n'th of the list
    call nv_snth
    jmp nv_scopy
.o:
    cmp ah, 2
    jb .sel
    push ax
    je .o0
    mov si, nv_s_rkey           ; (27.12) R:SKIM <name>
    call nv_scopy
    mov si, nv_s_skim
    jmp short .o2
.o0:
    xor bh, bh
    mov bl, al
    call nv_poi
    mov al, [si + 12]
    mov dl, [si + 5]            ; (its kind: a belt is MINED)
    mov si, nv_s_enter          ; ENTER:<prompt> <name> - or the SALVAGE
    cmp al, NV_IA_SCAN          ; KEY's (12.10.10): R:SALVAGE <name>, a
    jne .os                     ; belt's R:MINE <name>; IA_SCAN's the SCAN
    mov si, nv_s_xkey           ; key's, X:SCAN <name> (17.10: Enter takes
.os:                            ; nothing there)
    cmp al, NV_IA_SALVAGE
    jne .o1
    mov si, nv_s_rkey
    cmp dl, NVK_BELT
    jne .o1
    call nv_scopy
    mov si, nv_s_mine
    jmp short .o2
.o1:
    call nv_scopy
    mov si, nv_prompt
    call nv_snth
.o2:
    call nv_scopy
    mov byte [di], ' '
    inc di
    pop ax
    jmp nv_sname
.sel:                           ; sel_text: NAME KND 1234K!!
    push ax
    call nv_sname
    mov byte [di], ' '
    inc di
    pop ax
    push ax
    xor bh, bh
    mov bl, al
    call nv_poik
    mov ah, 3
    mul ah
    mov si, ax
    add si, nv_kind3
    mov cx, 3
.k3:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop .k3
    mov byte [di], ' '
    inc di
    pop ax
    push ax
    xor bh, bh
    mov bl, al
    call nv_poi                 ; the range: isqrt(|POI - P|^2) / 10
    push si
    mov bx, NV + NVB_P
    call nv_pdv
    mov si, NP_V
    push di
    call nv_sq3
    call nv_isqrt
    pop di
    xor dx, dx
    mov bx, 10
    div bx
    cmp ax, 9999
    jbe .r1
    mov ax, 9999
.r1:
    call nv_sdec
    mov byte [di], 'K'
    inc di
    pop si                      ; the danger of the zone it lies in
    mov ax, [si]                ; the zone at the POI
    mov [NP_R], ax
    mov ax, [si + 2]
    mov [NP_R + 2], ax
    push di
    call nv_zone
    pop di
    cmp al, 24
    jbe .z
    mov byte [di], '!'
    inc di
    cmp al, 64
    jbe .z
    mov byte [di], '!'
    inc di
.z:
    pop ax
    mov byte [NP_TXT + RRSI_NOTEN - 1], 0
    ret

; nv_sname - AL = a POI: its name (the record's, 8 cells, its trailing NULs
; and spaces not) at DS:DI
nv_sname:
    call nv_snad
    mov cx, 8
.l:
    mov al, [si]
    or al, al
    jz .x
    mov [di], al
    inc si
    inc di
    loop .l
.x:
    cmp byte [di - 1], ' '
    jne .y
    dec di
    jmp short .x
.y:
    ret

; nv_snad - AL = a POI: SI -> its name's 8 cells in the record (DS = STATE).
; Clobbers AX, BX, CL
nv_snad:
    mov bl, [SY + 3]            ; names: after the POIs, zones and tables
    mov bh, 16
    push ax
    mov al, bl
    mul bh
    mov si, ax
    mov al, [SY + 4]
    mov ah, 8
    mul ah
    add si, ax
    mov al, [SY + 5]
    mov ah, 16
    mul ah
    add si, ax
    pop ax
    xor ah, ah
    mov cl, 3
    shl ax, cl
    add si, ax
    add si, SYP
    ret

; nv_snth - AL = n: SI -> the n'th of a list of NUL-ended strings (ES)
nv_snth:
    or al, al
    jz .x
.l:
    cmp byte [es:si], 0
    je .n
    inc si
    jmp short .l
.n:
    inc si
    dec al
    jnz .l
.x:
    ret
; nv_scopy - ES:SI, NUL-ended -> DS:DI. Keeps AX
nv_scopy:
    push ax
.l:
    mov al, [es:si]
    or al, al
    jz .x
    mov [di], al
    inc si
    inc di
    jmp short .l
.x:
    pop ax
    ret
; nv_nput - NP_TXT to the note, a fresh NAV serial (and a tone for a
; refusal); nv_nclr - NAV's note off (only NAV's)
nv_nput:
    mov byte [NP_TXT + RRSI_NOTEN - 1], 0
    inc byte [NP_NSER]
    or byte [NP_NSER], 80h
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov si, NP_TXT
    mov di, RRSI + RRSI_NOTET
    mov cx, RRSI_NOTEN / 2
    cld
    rep movsw
    mov al, [NP_NSER]
    mov [es:RRSI + RRSI_NOTE], al
    xor al, al                  ; (a note SAID AGAIN, nv_note: no tone)
    xchg al, [NP_NQ]
    or al, al
    jnz .x
    cmp word [NP_NKEY], 0020h
    jae .x
    mov al, [NP_NKEY]           ; a refusal: its tone, SND's - the cue is
    push ds                     ; the RF_* (RRCUE_*, REGULUS-SPEC 14.3)
    mov ds, [NP_OWN]
    mov ah, RRSV_SNDCUE
    call nv_svc
    pop ds
.x:
    ret
nv_nclr:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov al, [es:RRSI + RRSI_NOTE]
    test al, 80h
    jz .x
    mov byte [es:RRSI + RRSI_NOTE], 0
.x:
    ret

nv_s_icpt:  db 'INTERCEPTED', 0
nv_s_host:  db 'HOSTILE', 0           ; (23.16.2.1: NE_HOST's)
nv_s_intd:  db 'DRIVE INTERDICTED', 0 ; (17.8.3: rrnav.INTD_TEXT)
nv_s_answ:  db ' C:ANSWER', 0
nv_s_enter: db 'ENTER:', 0
nv_s_xkey:  db 'X:', 0          ; (17.10: rrkeys RRKY_SCAN, rrnav.offer_text)
nv_s_rkey:  db 'R:', 0          ; (12.10.10: rrship.SALV_KEY, rrnav.offer_text)
nv_s_mine:  db 'MINE', 0
nv_s_skim:  db 'SKIM', 0          ; (27.12: rrnav.offer_text's skim)
nv_s_rdeb:  db 'R:SALVAGE DEBRIS', 0    ; (rrnav.OFFER_FIELD)
NV_JDUST    equ 12              ; a jump's dust
NV_BIGG_MONO    equ 4           ; the station's growth at the dock: x1.125 on
NV_BIGG_PLANAR  equ 8           ; CGA and Hercules, x1.25 on the planar card

; --- data: the tables, the pack (rrnav.py emit), R3D's geometry ----------------
%include "rrnav.inc"
%if NE_CHK != NV + RRNV_ECHK
 %error "rrenc: NE_CHK is the spine's RRNV_ECHK"
%endif
%if NVB_SIZE != 133 || NE != NV + NVB_SIZE + 1 || NE + NE_SIZE > NV + RRNV_MAX
 %error "rrenc: NE must lie past the NAV block's CRC'd bytes, inside RRNV_MAX"
%endif
nv_ladder:  NV_LADDER           ; THE LADDERS (19.9.4, rrnav.ladder_bytes)
nv_civil:   NV_CIVIL            ; CIVIL SHIPS (RR_ABI 116, 22.15.5: rrnav.civil_bytes)
%if RW_STK + RW_MAX > G_BEST + 432
 %error "rrlane: the coroutine's bytes reach rg_node's"
%endif
%include "rrgent.inc"           ; the generator's rule set 0 (rrgal.py --emit)
%define SI_NAV
%include "rrsitet.inc"          ; the sites' tables (rrsite.py --emit, 22)
; (rrgen.inc's 10b (18.4.1): the FORMS' kinds, GENVER 5)
%if RG_FORMS_SUN + 2 != RRBD_BLACKHOLE || RG_FORMS_PL + 1 != RRBD_MOONS || RG_FORM_PL2 != RRBD_SHATTERED
 %error "rrgal's FORMS: a star's three in a row, a planet's two and a third"
%endif
%include "rrgeom.inc"
%include "rrtexteq.inc"         ; (the TEXT part's kinds: the hail's - 17.21)
%include "rrtopic.inc"           ; (RRTK_*: the encounters' talks, rrenc.inc)
NV_PNAMES                       ; (rrnav.inc: the pilots' names, 21.2)
NV_PILOTS                       ; (...and who flies an interceptor)
%define NVX_NAV                 ; THE EXPORTS (17.21.1): their jump table,
%include "rrnavx.inc"           ; last, so nothing before it moves
%if G_OTH + 6 > GW + 512
 %error "rrgalg: the node roll's list passes run_work"
%endif

nv_rep      equ rr_image_end
nv_inp      equ nv_rep + NVR_SIZE   ; dw the tick's input word
nv_req      equ nv_inp + 2          ; db a mode row asked for, 0FFh none
nv_msel     equ nv_req + 1          ; db nv_marks' selection
nv_msty     equ nv_msel + 1         ; db ...its style
nv_mtab     equ nv_msty + 1         ; dw ...the table
nv_mstr     equ nv_mtab + 2         ; dw ...its stride
nv_mmask    equ nv_mstr + 2         ; dw ...the candidates left
nv_now      equ nv_mmask + 2        ; dw the frame's tick counter
nv_mskip    equ nv_now + 2          ; db a POI nv_marks passes over
nv_fz       equ nv_mskip + 2        ; 16 dw: the frame's cosines
nv_strk     equ nv_fz + 32          ; dw NV_STREAK_T for this adapter
nv_vtan     equ nv_strk + 2         ; dw the viewfinder planet's tangent
NVUM_OK     equ 12                  ; nv_unit's memory (N8): an entry is the
NVUM_SIZE   equ 14                  ; vector in, its unit vector, a valid byte
nv_um       equ nv_vtan + 2         ; 2 entries
nv_umnx     equ nv_um + 2 * NVUM_SIZE   ; dw the next to replace (0, NVUM_SIZE)
nv_fkey     equ nv_umnx + 2         ; 7 db (F1) nv_fcost's key: the POI + 1, P
nv_fcst     equ nv_fkey + 7         ; db ...its cost
nv_fsave    equ nv_fcst + 1         ; 12 db ...P0 and Ps aside
fa_acc      equ nv_fsave + 12       ; 3 db (21.14) fa_stamp's: supply, hazards, fuel
fa_key      equ fa_acc + 3          ; dw (21.15.4) ...the market key it makes
fa_mkind    equ fa_key + 2          ; db (28.6) ...and the stations' kinds
fa_mnear    equ fa_mkind + 1        ; db (28.17.5) ...which orbit a settlement
fa_mplan    equ fa_mnear + 1        ; db (28.18.4) ...its settled planets' goods
in_b15      equ fa_mplan + 1        ; 16 db (21.15.5) in_resolve: HERE's POIs'
                                    ; byte 15 (fu_stamp's sold lanes) aside
in_due      equ in_b15 + 16         ; db 1: nv_reinit's - a run's intel resolved
                                    ; at the first tick whatever the link says
si_kp       equ in_due + 1          ; db + 15 db (22.9) si_keep: HERE's site
                                    ; POIs' ids across in_resolve's remake
nv_wch      equ si_kp + 16          ; 7 db (27.7) nv_watch's: the node's BEEN-AT
                                    ; word, the credits, the jump tank
nv_sfn      equ nv_wch + 7          ; db (27.7) nv_sfacts': the node, the POI
nv_sfh      equ nv_sfn + 1          ; db ...counted as BEEN AT,
nv_sfc      equ nv_sfh + 1          ; db ...CMIN | NV_SFUNVIS,
nv_sfb      equ nv_sfc + 1          ; db ...the most units one station sells
NV_BSS      equ nv_sfb + 1 - rr_image_end
    RR_MODULE_END NV_BSS
