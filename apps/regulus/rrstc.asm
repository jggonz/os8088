; =============================================================================
; os8088 - apps/regulus/rrstc.asm - REGULUS RUN's STATION CORE (slot M6)
;
; THE CODE STN AND TLK SHARE, ONE COPY (REGULUS-SPEC 19.13.3, RR_ABI 124):
; the view's drawing (the geometry, the blits, the text run, the foot strip's
; key line), the items, the hold and the fitted ship (st_item, st_fit,
; st_hput1, st_fit1, the derived ship's st_pstat and the docked cockpit's
; st_hud), the station record (st_srec, sr_find) and the derived ship
; (rrderive.inc). Until RR_ABI 124 this source was assembled into STN and TLK
; both (rule 2 of REGULUS-SPEC 3: shared as source, never as a call); the
; owner's decision made it a library both FAR-CALL - the named exception.
;
; IT RUNS ON ITS CALLER'S DATA SEGMENT. A far call from STN runs this code on
; STN's DS, from TLK on TLK's, so it reads and writes the caller's own bss and
; tables. That works because every table and field it names is at ONE offset
; in both callers: THE FRONT (rrstcf.inc) - the tables, then the bss chain's
; part A - laid right after a six-verb header and the context block in all
; three. Here THE FRONT is a nobits section: its labels, none of its bytes.
; tools/rrstcchk.py holds the three maps to each other every build.
;
; THE WAY IN is the jump table (rrstcj.inc's entries, in order, 4 bytes
; each: `call <routine>`, `retf`), this module's first code, at STC_F0.
; Verb 4's word is its offset: the spine copies it and this module's CODE
; segment into every module's RRC_STC, and a caller's thunk (rrstcx.inc)
; far-calls its entry's row through a pointer of its own:
;
;   st_foo:  call far [stc_fp + 4 * n]   ; (the caller's)
;            ret
;   (here)   call st_foo                 ; row n
;            retf
;
; Every register and flag the routine returns comes back as it left them.
;
; Calls INSIDE the core stay near. Nothing through CS but the derived ship's
; jump table (rrderive.inc, RD_CSEG) and the core's own small tables at the
; end of this file (the hull's patterns, the grade squares, the lamps; RR_ABI
; 126): the core's code selector is
; readable on kern_mega (an LDT code descriptor, 9Ah), and nothing writes
; through it. DS is never this module's own outside its four verbs.
; =============================================================================
    cpu 8086
%include "rrabi.inc"
%include "rrkeys.inc"             ; the typed keys' scancodes (REGULUS-SPEC 19.12.2)
%include "rrsimeq.inc"          ; (FSS_*, and FS_PNAMES: the classes' names)
%include "rrtopic.inc"          ; (the topics: TUTOR and STORY, the pages')

SC_VER      equ 0x0100
%define G(x) (rr_ctx + RRC_GEOM + (x))
%define STC_LIB                 ; (THE FRONT: labels, no bytes)

    RR_MODULE RRM_STC, RRS_M6
        RR_VERB sc_init         ; 0 INIT
        RR_VERB sc_exit         ; 1 EXIT
        RR_VERB sc_info         ; 2 INFO
        RR_VERB sc_self         ; 3 SELFTEST
        RR_VERB stc_jt          ; 4 (no row calls it: THE JUMP TABLE, RRC_STC)
        RR_VERB sc_exit         ; 5 (none: the header six verbs, as STN's)
    RR_VERBS_END
%include "rrstnce.inc"          ; the core's equates
%include "rrstcf.inc"           ; THE FRONT: its labels only

; THE JUMP TABLE: an entry a caller's thunk names (rrstcj.inc), in its order
stc_jt:
    times STC_F0 - (stc_jt - $$) db 0 ; (the jump table starts the module's
    times (stc_jt - $$) - STC_F0 db 0 ; code: entry n at STC_F0 + 4n)
%macro STC_E 1
    call %1
    retf
%endmacro
%include "rrstcj.inc"
    STC_ENTRIES

sc_info:
    mov ax, SC_VER
sc_self:
sc_exit:
sc_init:
    clc
    retf

%include "rrstnc.inc"           ; THE CORE's code
%define RD_CSEG cs:             ; (the derived ship's jump table: this segment's)
%include "rrderive.inc"

; THE CORE'S OWN TABLES (REGULUS-SPEC 19.13.3): read through CS, never handed
; to a caller as a pointer - so held here once rather than in STN's and TLK's
; FRONT both (the roles' colours stay there: st_cols is a pointer STN reads)
st_hpat:    db 0AAh, 0, 0AAh, 055h, 0FFh, 0FFh  ; the hull's rows: 1bpp's 25%
                                ; dots, CGA's checker, mode 0Dh's flat navy
st_gsq:     db 0, 1, 4, 9       ; a grade, squared (st_upval)
st_ulamp:                       ; a utility kind's lamp, its cooldown 0
    db 0, RRUL_MNT, RRUL_JAM, RRUL_BRN, 0, RRUL_THS, 0, 0, RRUL_RPV
    times 7 db 0
st_s_tnk:   db ' TANKER', 0, 0  ; (F2, 17.8.2: the tanker's name, 9 bytes as
                                ; the front's st_s_stn - st_srec copies it cs:)
    STN_CTABLES                 ; (19.18.16) the record's: level, jump fuel's
                                ; odds and amounts, the goods, the racks

    RR_MODULE_END 0
