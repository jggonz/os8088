; =============================================================================
; os8088 - apps/regulus/rrstcj.inc - THE STATION CORE's ENTRIES (REGULUS-SPEC
; 19.13.3): every core routine STN's or TLK's own code calls or jumps to, in
; the order of the core's jump table (rrstc.asm: STC_E is a JMP NEAR there, a
; thunk in a caller - rrstcx.inc). An entry more is a line at the END (an
; entry's place is its offset: every caller is reassembled with the core,
; but the order is kept anyway). A routine the core alone calls is not here.
; =============================================================================
%macro STC_ENTRIES 0
    STC_E rd_reprieve
    STC_E rd_wup
    STC_E sr_make
    STC_E st_afree
    STC_E st_afrm
    STC_E st_arrow
    STC_E st_blit
    STC_E st_brk
    STC_E st_cellat
    STC_E st_cfit
    STC_E st_crow
    STC_E st_d16
    STC_E st_d32
    STC_E st_fit1
    STC_E st_flegal
    STC_E st_foot1
    STC_E st_fup1
    STC_E st_geo
    STC_E st_grade
    STC_E st_hfind
    STC_E st_hfind.use
    STC_E st_hput1
    STC_E st_inmask
    STC_E st_item
    STC_E st_mfit
    STC_E st_mrack
    STC_E st_nsaid
    STC_E st_price
    STC_E st_pstat
    STC_E st_slen
    STC_E st_slups
    STC_E st_span
    STC_E st_srec
    STC_E st_tat
    STC_E st_tclr
    STC_E st_thing
    STC_E st_thput
    STC_E st_tput
    STC_E st_uclean
    STC_E st_ufit
    STC_E st_upval
    STC_E st_pnmask
%endmacro
