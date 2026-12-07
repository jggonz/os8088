; =============================================================================
; os8088 - apps/regulus/rrscri.inc - SCR's I: the INVENTORY asked for
; (REGULUS-SPEC 19.12, 19.13; Wave H4). Included by rrscr.asm.
;
; I in SYSTEM: in a run and out of contact, mode HOLD - STN's inventory in the
; view (slot M4, from the cache: a KEEP module the door holds). In contact the
; message line says NOT IN CONTACT, outside a run NO HOLD (NAV's refusals,
; rrnav.py RF_*). The console form is put down first, as M does.
; =============================================================================
nv_kinv:
    mov es, [rr_ctx + RRC_STATE]
    mov al, NVRF_CONTACT
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jnz nv_refuse2
    call nv_grun                ; (a run: RRSNF_RUN and the block's 'RN')
    mov al, NVRF_NOHOLD
    jc nv_refuse2
    call nv_cclose
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_HOLD], 1
    mov al, RRMO_HOLD
    RR_SVC RRSV_MODEREQ
    ret
