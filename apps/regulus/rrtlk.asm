; =============================================================================
; os8088 - apps/regulus/rrtlk.asm - REGULUS RUN's TALK module (slot M5)
;
; THE STATION'S PAGES, split off STN (REGULUS-SPEC 19.13.2, RR_ABI 117): the
; TUTORIAL and every CONVERSATION (the backstory, a hail, a station's talk)
; drawn in the whole viewscreen, the talk engine with its conditions and
; actions (rrtalk.inc, REGULUS-SPEC 20), the intel and site words a talk
; teaches (rrintel.inc, rrsitet.inc). The pages are STN's third screen as
; they always were; only the code moved, so that STN keeps room for the
; station and TLK for missions, encounters and trade.
;
; STN and TLK meet in the LINK (the five rules: no module calls another):
;
;   RRSL_PG     STN -> TLK: the pages asked (kind, where they go back to,
;               the talk's source, the arrival's pin, the keys' arming), or
;               RRPG_KEEP (a new geometry: the page drawn afresh), or
;               RRPG_DROP (STN opened a screen afresh: any pages put away).
;               Taken in the SAME frame - TLK's FRAME is the stage after
;               STN's in the mode row (rr_mhold)
;   RRSL_PGSVC  STN's services and whether the record is live (st_hud)
;   RRSL_PGSEG  the two pages STN chose (st_geo): the pages and the screen
;               they go back to are one
;   RRSL_PGB    TLK -> STN: the pages done (where to, and the arming) - STN
;               takes it its NEXT frame and closes or opens its screen
;
; THE CORE both draw with (rrstnc.inc: the row putter, the glyphs, the
; items, the fits, the station record) is assembled into each as SOURCE,
; never called across: each module's copy reads its own bss.
;
; DS = this module throughout. The five rules (REGULUS-SPEC 3).
; =============================================================================
    cpu 8086
%include "rrabi.inc"
%include "rrkeys.inc"             ; the typed keys' scancodes (REGULUS-SPEC 19.12.2)
%include "rrsimeq.inc"          ; (FSS_*, and FS_PNAMES: the classes' names)
%include "rrtopic.inc"          ; (the topics: TUTOR and STORY, the pages')

TL_VER      equ 0x0100
%define G(x) (rr_ctx + RRC_GEOM + (x))

    RR_MODULE RRM_TLK, RRS_M5
        RR_VERB tl_init         ; 0 INIT
        RR_VERB tl_exit         ; 1 EXIT
        RR_VERB tl_info         ; 2 INFO
        RR_VERB tl_self         ; 3 SELFTEST
        RR_VERB tl_tick         ; 4 RRV_M_TICK (no row ticks TLK)
        RR_VERB tl_frame        ; 5 RRV_M_FRAME
    RR_VERBS_END
%include "rrstnce.inc"          ; the station core's equates
%include "rrstcf.inc"           ; THE FRONT: the core's tables and bss part A,
                                ; at STN's offsets (REGULUS-SPEC 19.13.3)

tl_info:
    mov ax, TL_VER
tl_self:
tl_tick:
tl_exit:
    clc
    retf
tl_init:
    mov bx, 'TL'
    RR_SVC RRSV_TRACE
    ST_AZERO                    ; (part A of the bss: the spine zeroes
                                ; past the image, so INIT zeroes the FRONT's
                                ; part - REGULUS-SPEC 19.13.3)
    xor al, al                  ; (no pages held: a door's fresh TLK)
    mov [st_scr], al
    mov [st_gone], al
    mov [st_pin], al
    mov [st_sh1], al
    clc
    retf
%define STC_FPAT rr_image_end   ; (the core's pointers: TLK's whole bss)
%include "rrstcx.inc"           ; THE CORE: far-called in slot M6 (19.13.3)

; =============================================================================
; FRAME - after STN's in the same mode row
; =============================================================================
tl_frame:
    call stc_bind               ; (the core's pointers, first: 19.13.3)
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
    mov es, [rr_ctx + RRC_SCENE] ; STN's REQUEST (RRSL_PG), this frame's
    xor al, al
    xchg al, [es:RRSL + RRSL_PG]
    or al, al
    jz .k0
    cmp al, RRPG_DROP
    jne .rq
    mov byte [st_scr], 0        ; (put away, nothing drawn)
    jmp .x
.rq:
    mov ah, [es:RRSL + RRSL_PGSVC]
    mov bx, [es:RRSL + RRSL_PGSEG]
    mov [st_pg0], bx
    mov bx, [es:RRSL + RRSL_PGSEG + 2]
    mov [st_pg1], bx
    mov byte [st_gkeep], 1      ; (the pages STN chose: st_geo keeps them)
    mov byte [st_fsvd], 1       ; (the foot strip STN's: saved, put back)
    xor bx, bx
    shl ah, 1                   ; RRPG_LIVE into CF
    rcl bl, 1
    shr ah, 1
    mov [st_svc], ah
    mov [st_live], bl
    test al, RRPG_KEEP
    jz .new
    cmp byte [st_scr], ST_PAGES ; A NEW GEOMETRY: the page held drawn afresh
    jne .x
    mov al, [st_pgk]
    mov ah, [st_pfrom]
    call st_pgo0
    jmp short .k0
.new:
    xor bx, bx                  ; THE PAGES ASKED: the arming, the pin
    test al, RRPG_ARM
    jz .a
    inc bx
.a:
    mov [st_arm], bl
    xor bx, bx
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
    push ax                     ; (st_tmopen clobbers AX: the kind and
    call st_tstate              ; where back to kept - STATE's talk
    pop ax                      ; block's talk)
    jmp short .o
.bg:
    call st_tbg                 ; (the run's backstory)
.o:
    call st_pgo
.k0:
    cmp byte [st_scr], ST_PAGES ; THE KEYS, while the pages are TLK's
    jne .x
    mov byte [st_kany], 0
.k:
    cmp byte [st_scr], ST_PAGES ; (handed back by a key: the rest are STN's)
    jne .x
    RR_SVC RRSV_KEY
    or ax, ax
    jz .kx
    mov byte [st_kany], 1
    cmp byte [st_arm], 0        ; (pages opened by a key do not take that
    je .k                       ; key's repeats: armed by a quiet frame)
    cmp ah, RRKY_HELP           ; F1 is H in every screen of ours (19.12.2:
    jne .h                      ; on a page, done)
    mov ah, RRKY_HELP_2
.h:
    call st_kpg
    jmp short .k
.kx:
    cmp byte [st_kany], 0
    jne .ty
    mov byte [st_arm], 1
.ty:
    cmp byte [st_scr], ST_PAGES
    jne .x
    call st_nsaid
    cmp byte [st_pgk], PGK_TALK ; A TALK: its typing, every frame
    jne .x
    call st_ttype
.x:
    clc
    retf


%include "rrtalkd.inc"
%include "rrstnpg.inc"
%define SI_WORDS
%include "rrsitet.inc"
%include "rrintel.inc"
%define MS_PLACE                ; (24: the missions - placement, the log)
%define MS_NAME                 ; (24.9: the board's names)
%include "rrmsnc.inc"
%include "rrtalk.inc"

    RR_MODULE_END 4 * STC_N     ; (the core's pointers; the rest of its bss is
                                ; THE FRONT's part A, in the image)
