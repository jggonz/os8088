; =============================================================================
; os8088 - apps/regulus/rrstcf.inc - THE FRONT (REGULUS-SPEC 19.13.3): what
; the station core's code (rrstc.asm, slot M6) reads through DS, laid at ONE
; offset in STN (rrstn.asm, slot M4), TLK (rrtlk.asm, slot M5) and the core
; alike - right after the module's header and context block, which are the
; same size in all three (six verbs each).
;
; The core runs on its CALLER's data segment: a far call from STN runs it on
; STN's DS, from TLK on TLK's. So every table and string it names and every
; bss field it touches must be at the same offset in both callers - that is
; this file: the core's own tables and words (rrstncd.inc), the generated
; station tables (rrstn.inc's first part; STN's words are its second part,
; STN's alone), the armoury's records (rrarms.inc), the derived ship's tables
; (rrdtab.inc), then the bss chain's PART A (rrstnb.inc) - zeros in STN's and
; TLK's images. In the core (STC_LIB) the same lines are assembled into a
; NOBITS section: the labels, no bytes. tools/rrstcchk.py holds the three
; maps to each other every build.
; =============================================================================
    times STC_F0 - ($ - $$) db 0  ; (THE FRONT starts after a six-verb header
    times ($ - $$) - STC_F0 db 0  ; and the context block: either TIMES is
                                  ; negative, and the build fails, if not)
%ifdef STC_LIB
    section .stcf nobits vstart=STC_F0
 [warning push]
 [warning -zeroing]
 [warning -other]
%endif
stc_f0:
%include "rrstncd.inc"          ; the core's own tables and words
%include "rrstn.inc"            ; the station's generated tables (their first part)
    ST_PNCHK
%include "rrarms.inc"           ; the armoury's records
%define RD_STOCK stn_stats      ; THE DERIVED SHIP (rrderive.inc, RR_ABI 72):
%define RD_WREC rrw_rec         ; the stock blocks are stn_stats, the upgrade
%define RD_UPFIT stn_upfit      ; stats stn_upfit
%include "rrdtab.inc"
ST_B0:
%include "rrstnb.inc"           ; THE BSS CHAIN (part A at ST_B0; STN's part B
%ifndef STC_LIB                 ; after its image)
    times ST_TBSS db 0
%endif
stc_f1:
%ifdef STC_LIB
 [warning pop]
    section .text
%endif
; ST_AZERO - PART A zeroed, at STN's and TLK's INIT: it is bss in all but
; place, and the spine's load zeroes only past the image (7.4: a load is the
; checks, the bss zeroed and INIT). Clobbers AL, CX, DI, ES.
%macro ST_AZERO 0
    push ds
    pop es
    mov di, ST_B0
    mov cx, ST_TBSS
    xor al, al
    cld
    rep stosb
%endmacro
%if FSS_SIZE != STN_STATSZ
 %error "rrstcf: the stat block rrship derives is FLT's (FSS_SIZE)"
%endif
%if STNP_KIND != STNP_SIZE - 11 || STNC_GUN + 1 != STNC_ALT
 %error "rrstcf: the part's kind and the class's mounts are where st_fit reads them"
%endif
