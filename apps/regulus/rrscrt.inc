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
    RR_SVC RRSV_MODEREQ
    ret
PGREQ_TALK  equ 2               ; (STN's PGK_TALK)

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
; the caller docks, or shows the viewfinder, as before
nv_tkstn:
    push bx
    call nv_greeted
    pop bx
    jc .x
    mov al, RRTK_STNHAIL
    mov ah, RRTS_STN
    xor dx, dx
    call nv_tkopen
    clc
.x:
    ret

; nv_ktalk - C on a hail, BL = its kind (RRT_TK_*), DL = its POI: in a run a
; station's hail not yet answered is the talk -> CF=0 opened; CF=1 the
; viewfinder's, as before
nv_ktalk:
    cmp bl, RRT_TK_PIRATE
    je nv_tkpir
    cmp bl, RRT_TK_HAIL
    jne .no
    push bx
    mov bl, dl
    call nv_tkstn
    pop bx
    ret
.no:
    stc
    ret

; nv_tkpir - C on a pirate's hail: in a run, the enemy HOLDING (a parley:
; FLT's block, rrsim AI_HOLD) - its talk PIRATE (20.8), its pilot speaking,
; V0 its DEMAND by the node's danger tier -> CF=0 opened; CF=1 the
; viewfinder's, as before (a fight already on)
nv_tkpir:
    push bx
    push dx
    call nv_grun
    pop dx
    pop bx
    jc .x
    test byte [es:FS_flags], FSF_ENEMY
    jz .no
    cmp byte [es:FS_ai], FAI_HOLD
    jne .no
    mov bl, [es:RRST_SYS + 13]  ; THE DEMAND: by the tier (rrnav.DEMAND)
    cmp bl, 7
    jbe .t
    mov bl, 7
.t:
    xor bh, bh
    shl bx, 1
    mov dx, [nv_demand + bx]
    mov bl, [es:FS_epilot]
    mov al, RRTK_PIRATE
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
