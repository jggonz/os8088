; =============================================================================
; os8088 - apps/regulus/rrscri.inc - SCR's I: the INVENTORY asked for
; (REGULUS-SPEC 19.12, 19.13; Wave H4). Included by rrscr.asm.
;
; I in SYSTEM: in a run and out of contact, mode HOLD - STN's inventory in the
; view (slot M4, from the cache: a KEEP module the door holds). In contact the
; message line says NOT IN CONTACT (NAV's refusal, rrnav.py RF_*); outside a
; run NOTHING - no note, no tone (17.6.1: the owner retired NO HOLD). The
; console form is put down first, as M does.
; =============================================================================
nv_kinv:
    mov es, [rr_ctx + RRC_STATE]
    mov al, NVRF_CONTACT
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jnz nv_refuse2
    call nv_grun                ; (a run: RRSNF_RUN and the block's 'RN';
    jc nv_khelp.x               ; none: silence, 17.6.1)
..@nv_tohold:                   ; (size pass: nv_khelp's and nv_tkopen's tail too)
    call nv_cclose
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_HOLD], 1
    mov al, RRMO_HOLD
    jmp nv_mreq

; nv_khelp - H in SYSTEM: THE TUTORIAL (19.12, 19.13.1; Wave H7) - STN's
; pages in the view, in mode HOLD (STATE's RRST_PGREQ 1: no inventory
; drawn), back to the flight when done. In a run and out of contact; in
; contact NOT IN CONTACT, unless debug mode (RRO_DEBUG: H anywhere); outside
; a run NOTHING (17.6.1: a Skirmish's STN would be a door, the cockpit lost
; under it - and HELP IN A RUN ONLY is retired)
nv_khelp:
    mov es, [rr_ctx + RRC_STATE]
    mov al, NVRF_CONTACT
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jz .ok
    push es
    mov es, [rr_ctx + RRC_SDS]
    cmp byte [es:RR_OPT_OFF + RRO_DEBUG], 0
    pop es
    je nv_refuse2
.ok:
    call nv_grun                ; (a run: else silence, 17.6.1)
    jc .x
    mov es, [rr_ctx + RRC_STATE]
    mov byte [es:RRST_PGREQ], 1 ; (STATE: the ask outlives a door - a
    jmp ..@nv_tohold            ; Skirmish's first H loads STN - the link
                                ; does not): the scan closed, the hold asked
.x:
    ret
