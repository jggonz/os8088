; =============================================================================
; os8088 - apps/regulus/rrshl.asm - REGULUS RUN, module SHL (slot M1)
;
; THE SHELL (docs/REGULUS-SPEC.md 15): the title with a ship turning in the
; view, Skirmish setup, the result of a fight, the attract demo, and the
; BLACK BOX's save - a flight's ring written as FLIGHTnn.RRC in
; tools/rrsim.py's .RRC format, so `rrsim.py play` replays it.
;
;   TITLE   "REGULUS RUN" drawn large from the kernel's 8x8 glyphs, a ship
;           turning (a SCENE packet handed to R3D every frame), PRESS ENTER.
;           Enter: setup. Esc: quit. ~20 s with no key: the demo. O: the
;           OPTIONS page (REGULUS-SPEC 15.7), the title's second page
;   (F1, F2 in FLIGHT and on that page: the graphics options, 5.3)
;   SETUP   your ship and the enemy (arrows, Enter), the selected one turning
;           in the view and its stats as bars out of rrsim's presets
;   FLIGHT  SHL draws nothing: it watches the keys (Esc: setup, F9: save), the
;           fight's result (-> RESULT) and writes the cockpit's NOTE
;   RESULT  won / destroyed / enemy escaped / contact lost and the fight's
;           time; Enter: setup. F9: save
;   DEMO    a shipped recording (tests/regulus/fighter-gunship-s7-person.rrc, carried
;           in this image) played through FLT: its start state into STATE,
;           its inputs a tick at a time (RRSV_SETINP). Any key: the title
;
; The screens are drawn straight onto the card round the 3D view (which is
; R3D's and VID's and never touched here), opaque, from a 1bpp row buffer: a
; screen is drawn whole when it is entered and afterwards only what changed
; (a selection, the blinking prompt, a message). Hercules (1bpp, 4 banks),
; CGA (2bpp, 2 banks) and VP's mode 0Dh (taken as 1bpp, one bank, on both
; display pages: REGULUS-SPEC 8.3, 15.2; the
; graphics controller at rest writes all four planes) are one code path.
;
; A module calls no OSAPI_*: os88api.inc is here for FERR_*.
; =============================================================================
    cpu 8086
%include "os88api.inc"
%include "rrabi.inc"
%include "rrkeys.inc"             ; the typed keys' scancodes (REGULUS-SPEC 19.12.2)

    RR_MODULE RRM_SHL, RRS_M1
        RR_VERB sh_init             ; 0 INIT
        RR_VERB sh_ok               ; 1 EXIT
        RR_VERB sh_info             ; 2 INFO
        RR_VERB sh_ok               ; 3 SELFTEST
        RR_VERB sh_tick             ; 4 RRV_M_TICK  (the demo's input)
        RR_VERB sh_frame            ; 5 RRV_M_FRAME
    RR_VERBS_END

%define FSIM_NOAREAS                ; (the FA_ numbers, not FLT's table)
%define FSIM_PRESETS                ; (no table of FLT's - the plan's H1 - and
%define FSIM_NOPRESETS              ; no preset: FLT's, read by sh_sel - H2, 3.2)
%include "rrsim.inc"                ; GENERATED: the block's map, the presets
%include "rrshipf.inc"              ; GENERATED: the classes (the slot box's names)
%include "rrtitle.inc"              ; GENERATED: the front screen's (15.9)
%include "rrnewrun.inc"             ; GENERATED: NEW RUN's words (15.10)
%include "rrtopic.inc"              ; GENERATED: the topics (19.11): SHIPS
%include "rrdemo.inc"               ; GENERATED: the demo's sizes (rrpack.py)
%include "rrdemo2.inc"              ; GENERATED: the second demo's (15.3, 2026-12-14)
%ifdef RRDBG_ENDSKIRM
%include "rrdbgend.inc"              ; GENERATED: DEBUG BUILD ONLY, the END fights (18.26.5.1)
%endif
%include "rrgalv.inc"               ; GENERATED: RG_REGFIN, the run's end (18.26.4, 25.8)
%define NVX_PEER                    ; (NAV's peer rows' offsets: sh_sysname, rrnavx.inc)
%define NVX_NOCTX
%include "rrnavx.inc"

%define G(x) (rr_ctx + RRC_GEOM + (x))
SH_VER      equ 0x0001
SH_IDLE     equ 728                 ; ticks on the title before the demo: 20 s
SH_TREST    equ 12                  ; ticks a slot is rested on before its file is read: 0.33 s (19.7.4)
SH_RESWAIT  equ 55                  ; ticks from a result to its screen: 1.5 s
SH_NOTET    equ 110                 ; ticks a note stays up: 3 s
SH_DEMOEND  equ 72                  ; ticks the demo runs on past its end
SH_DIST     equ 270                 ; half-metres to the ship on show
SH_TILT_S   equ 5520                ; the view's tilt over it, 14/256 turn
SH_TILT_C   equ 15426
SH_BUFN     equ 128                 ; a row buffer's bytes (cells)
C_HI        equ 1                   ; CGA's colours (palette 1): cyan,
C_ALT       equ 2                   ;   magenta,
C_TEXT      equ 3                   ;   white. 1bpp: anything but 0 is lit
; THE SHELL'S PAGES IN COLOUR (REGULUS-SPEC 15.8.5, the owner 2026-12-08:
; "B, with the cyan label text"): SETUP, OPTIONS and both RESULTs are
; colour-slot pages (SHPF_MAP, the title's slots) - a LABEL cyan, a VALUE
; white, the selected row the title's choice (TS_SEL), every hint the
; title's foot bar
SH_CL       equ TS_CYAN
SH_CV       equ TS_VAL
SH_CK       equ TS_CYAN             ; a KEY (an option's F key): the keys' cyan
K_ENTER     equ 13
K_ESC       equ 27
S_UP        equ 48h                 ; scancodes
S_DOWN      equ 50h
S_LEFT      equ 4Bh
S_RIGHT     equ 4Dh
S_F9        equ 43h
S_F10       equ 44h                 ; the run's SAVE NOW (REGULUS-SPEC 18.22)
SH_RSWAIT   equ 2                   ; frames from SAVING RUN to the write: the
                                    ; note on the glass before the disk stalls
SH_FACTN    equ 36                  ; the title's fact line, cells (opaque: one
                                    ; width whatever it says)
S_F1        equ 3Bh                 ; F1..F8: the F keys sh_krank ranks (F2-F6
S_F8        equ 42h                 ; the options, 5.3; F1 HELP; F8 PAUSE)
SH_BOXN     equ 4                   ; the slot box (the LICENCE CARD, 15.9): lines...
SH_BOXT     equ 15                  ; ...of text cells (rrtitle.LIC_W)
SH_BOXB     equ 16                  ; ...in a buffer of these (one spare)
SH_CHW      equ 14                  ; a choice's value, cells
SH_NOPTR    equ 6                   ; the options (sh_otab's rows, checked there)
; sh_save's answers (AX)
SV_PEND     equ 0FFFEh              ; a checkpoint is still being worked out
SV_NONE     equ 0FFFDh              ; nothing recorded
SV_NONAME   equ 0FFFCh              ; FLIGHT00..99 all taken
SV_DEFER    equ 100                 ; 100 + nn: kept for the bracket's exit
SV_FAIL     equ 0FF00h              ; | an FERR_*

sh_info:
    mov ax, SH_VER
sh_ok:
    clc
    retf

; =============================================================================
; INIT (at the door): the glyphs, the defaults, the first free FLIGHTnn
; =============================================================================
sh_init:
    mov byte [sh_glf], 1            ; (the glyphs: TABLES', the door's - 13.4)
    mov byte [sh_mode], 0FFh
    xor ax, ax
    mov [sh_gen], al
    mov word [sh_pl], 1 << 8 | 2    ; a CORSAIR against a gunship...
    mov [sh_tier], ax               ; ...tier 0 (26.11), as authored (11.6.3)...
    mov [sh_ar], ax                 ; ...at REGULUS (18.26.5), STOCK (18.26.5.1)
    mov [sh_pgun], al               ; ...its STOCK gun (18.26.5.1's GUN)
%ifdef RRDBG_ENDSKIRM
    mov [sh_dend], ax               ; (DEBUG BUILD ONLY: no END FIGHT, ALL)
    mov [sh_dleft], al
%endif
    mov word [sh_gseed], 1234h      ; the generated system's seed (18.10: kept, not saved)
    mov word [sh_rseed], 2A17h      ; NEW RUN's galaxy seed (18.17: the same)
    mov [sh_rsq], ax                ; (and sh_rsx: no run's save pending)
    mov [sh_rend], al
    mov [sh_dim], al
    mov [sh_row], al
    mov [sh_nn], al
    mov [sh_nser], al
    mov [sh_dfp], al                ; (15.4.1: the last bracket's kept write
                                    ; is made - the spine's, at its exit)
    mov [sh_ncell], ax              ; (the pages' counters, 15.8)
    mov [sh_nrun], ax
    mov [sh_tsel], ax               ; (the front screen's first choice)
    mov [sh_vredo], al
    mov word [sh_pend], sh_cache    ; (no page on the card yet)
    mov byte [sh_dkq], SH_DKWAIT    ; A RUN'S START, THROUGH A DOOR (RR_ABI
                                    ; 78, 7.4, 18.22): a docked start is owed
                                    ; whenever the run's DOCK byte says so in
                                    ; flight (sh_dockgo refuses a 0); NEW RUN's
                                    ; set-up and first save are the RUN
                                    ; block's (RRRNF_FRESH, RRRNF_SAVE: RR_ABI
                                    ; 104), so a door that zeroes this bss
                                    ; loses neither
    call sh_free                    ; files are legal at the door everywhere
    clc
    retf

; =============================================================================
; sh_skeys - THE SCREENS' F KEYS (REGULUS-SPEC 19.12.2): SHL's TICK verb in a
; mode that is not DEMO - the stage the screens' rows (MAP, DOCK, PANEL,
; HOLD, STATION) run after their owner's FRAME. Every key queued, read from
; M1's own place (the owner reads the same keys and leaves these alone):
; F2-F6 an option, F9 the recording, F10 THE RUN SAVED IN PLACE. SHL's own
; mode (sh_mode) stays the flight's: the screen is not SHL's
; =============================================================================
sh_skeys:
    RR_SVC RRSV_KEY
    or ax, ax
    jz .x
    cmp ah, RRKY_SAVE
    jne .r
    call sh_rsnow
    jmp short sh_skeys
.r:
    cmp ah, RRKY_REC                ; (truncated to the last checkpoint: no
    jne .f                          ; tick works one out in a screen)
    xor al, al
    call sh_save
    call sh_smsg
    call sh_nhold                   ; (held: the screen's owner says it)
    jmp short sh_skeys
.f:
    call sh_fkey
    jmp short sh_skeys
.x:
    clc
    retf

; =============================================================================
; TICK - the demo's input. AX = the keys' word, DX = ticks
; =============================================================================
sh_tick:
    mov es, [rr_ctx + RRC_SDS]
    cmp byte [es:RR_DBG_OFF + RRDB_MODE], RRMO_DEMO
    jne sh_skeys                    ; (a screen's row: its F keys)
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_LOAD
    jnz .x                          ; FLT takes the start state this tick
    cmp byte [sh_ddone], 0
    jne .zero
    cmp byte [sh_dh], 0
    jne .have
    mov si, [sh_dp]
.rd:
    cmp si, [sh_dlim]
    jae .end
    lodsb                           ; a record: db hold (0 = a checkpoint)
    mov bl, al
    lodsw                           ;   dw the input word (or the CRC)
    or bl, bl
    jz .rd
    mov [sh_dh], bl
    mov [sh_dinp], ax
    mov [sh_dp], si
.have:
    dec byte [sh_dh]
    mov bx, [sh_dinp]
    jmp short .set
.end:                               ; the recording is over: does the block
    mov [sh_dp], si                 ; agree with its final CRC? (the trace
    mov byte [sh_ddone], 1          ; word says: 600Dh yes, BAD0h no)
    mov [sh_dtend], dx
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    call sh_crcb
    pop ds
    mov bx, 0600Dh
    cmp dx, [sh_sbuf + 20]          ; (the recording, unpacked: sh_demo_go)
    je .tr
    mov bx, 0BAD0h
.tr:
    mov ah, RRSV_TRACE
    call sh_svc
.zero:
    xor bx, bx
.set:
    mov ah, RRSV_SETINP
    call sh_svc
.x:
    clc
    retf

; =============================================================================
; FRAME - AX = the keys' word, DX = ticks, CX = frames
; =============================================================================
sh_frame:
    mov [sh_now], dx
    mov es, [rr_ctx + RRC_SDS]
    mov al, [es:RR_DBG_OFF + RRDB_MODE]
    cmp al, [sh_mode]
    je .same
    mov [sh_mode], al
    mov byte [sh_ent], 0            ; a mode entered: its screen, whole
.same:
    call sh_keys
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .x
    mov al, [G(RRG_GEN)]
    cmp al, [sh_gen]
    je .g
    call sh_geom                    ; a mode set: the screen is new
    mov byte [sh_ent], 0
    mov byte [sh_vredo], 1          ; (and R3D blacks the view: 15.9)
.g:
    mov bl, [sh_mode]
    cmp bl, RR_NMODE
    jae .x
    xor bh, bh
    shl bx, 1
    call [sh_modes + bx]
.x:
    clc
    retf
sh_modes:   dw sh_title, sh_setup, sh_flight, sh_result, sh_demo
            dw sh_flight, sh_flight ; SYSTEM, JUMP: a flight's keys and notes
            dw sh_none, sh_none, sh_none ; MAP, DOCK, PANEL: NAV's (no stage)
            dw sh_flight        ; LANE (18.20): a jump's
            dw sh_none, sh_none ; HOLD, STATION (19.13): STN's (no stage)
%if ($ - sh_modes) != RR_NMODE * 2
 %error "sh_modes: a screen per RRMO_*"
%endif
sh_none:
    ret
; sh_enter - a mode's routine, at its top: ZF=1 on the first frame since the
; mode was entered (sh_ent 0), which is taken (1). Clobbers AL
sh_enter:
    mov al, 1
    xchg al, [sh_ent]
    or al, al
    ret

; sh_keys - the frame's key, sh_key. A menu takes one a frame; a fight's
; screen takes every key queued and keeps Esc over F9 over an option's F key
; over the first other
; (the held keys' repeats are in the queue too, and mean nothing here)
sh_keys:
    RR_SVC RRSV_KEY
    mov [sh_key], ax
    mov bl, [sh_mode]
    cmp bl, RRMO_FLIGHT
    je .all
    cmp bl, RRMO_SYSTEM             ; (a system's flying modes: the same)
    je .all
    cmp bl, RRMO_JUMP
    je .all
    cmp bl, RRMO_LANE
    je .all
    cmp bl, RRMO_DEMO
    jne .x
.all:
    or ax, ax
    jz .x
    RR_SVC RRSV_KEY
    or ax, ax
    jz .x
    mov dx, ax
    call sh_krank
    mov ch, cl                      ; CH = this key's rank...
    mov ax, [sh_key]
    call sh_krank                   ; ...CL = the kept one's
    mov ax, dx
    cmp ch, cl
    jbe .all
    mov [sh_key], ax
    jmp short .all
.x:
    ret
; sh_krank - AX = a key -> CL = its rank: Esc 3, F9 and F10 2, an F key, Z
; or P 1, else 0
sh_krank:
    mov cl, 3
    cmp al, K_ESC
    je .r
    dec cx
    cmp ah, S_F9
    je .r
    cmp ah, S_F10
    je .r
    dec cx
    or al, al
    jnz .z
    cmp ah, S_F1
    jb .z
    cmp ah, S_F8
    jbe .r
.z:
    cmp ah, RRKY_ROUTE              ; Z and P rank with an F key (RR_ABI 38):
    je .r                           ; a held key's repeat ahead of it in the
    cmp ah, RRKY_PAUSE_2             ; queue does not take its frame
    je .r
    xor cl, cl
.r:
    ret

; sh_geom - what the drawing needs out of the geometry record
sh_geom:
    mov al, [G(RRG_GEN)]
    mov [sh_gen], al
    mov al, 1
    cmp byte [G(RRG_FMT)], RRF_2BPP
    jne .b
    inc ax
.b:
    mov [sh_bpc], al                ; card bytes a cell (8 pixels)
    mov al, [G(RRG_BANKS)]
    xor ah, ah
    dec ax
    mov [sh_bmask], ax              ; (the walk's: a bank's bits of a row)
    inc ax
    mov cl, 13
    shl ax, cl
    neg ax
    add ax, [G(RRG_SSTRIDE)]
    mov [sh_wwrap], ax              ; (from past the last bank to the first)
    mov word [sh_cgam], 0           ; (CGA's nibble tables: none made yet)
    mov al, [G(RRG_BANKS)]
    shr al, 1                       ; 1, 2, 4 banks -> 0, 1, 2
    mov [sh_bsh], al
    mov cl, 3
    mov ax, [G(RRG_SW)]
    shr ax, cl
    mov [sh_cells], ax
    mov ax, [G(RRG_VX)]
    shr ax, cl
    mov [sh_vxc], ax
    mov ax, [G(RRG_VW)]
    shr ax, cl
    mov [sh_vwc], ax
    mov si, sh_lcga
    cmp word [G(RRG_SH)], 300
    jb .l
    mov si, sh_lherc
.l:
    mov [sh_lay], si
    ret

; =============================================================================
; the modes
; =============================================================================

; --- TITLE (REGULUS-SPEC 19.7.1, Wave H1: the front screen) -----------------
; The selected save SLOT's box at the left of four lines and the two choices
; beside it - the run (CONTINUE or ABANDON RUN on a live slot, Left and Right
; flip them; NEW RUN otherwise) and QUICK SKIRMISH - chosen with Up, Down and
; Enter as on the options page. 1-9 select a slot (no disk; its file is read
; once the selection RESTS, SH_TREST: 19.7.4), D deletes it after Y, O the options, Esc
; quits. The hint row is also the confirmation's and a message's
sh_title:
    cmp byte [sh_cfg], 1            ; (the OPTIONS and NEW RUN pages are the
    je sh_config                    ; title's: sh_cfg 1, 2)
    ja sh_newrun
    call sh_enter                   ; (ZF=1: the mode's first frame)
    jnz .on
    mov byte [sh_vredo], 1          ; (15.9.1: the plate waits, below)
    call sh_note0
    xor ax, ax
    mov [sh_tgen], al
    mov [sh_tcf], ax                ; (and sh_tmsg: no confirmation, no message)
    call sh_tbox
    mov si, sh_pg_title
    call sh_popen
    mov byte [sh_rend], 0
    mov ax, [sh_now]
    mov [sh_idle], ax
.on:
    cmp byte [sh_vredo], 0          ; (15.9.1) THE PLATE, inside the view, is
    je .k                           ; drawn once R3D has drawn EVERY page with
    cmp byte [sh_vwait], 0          ; (15.10: back from NEW RUN's pages, the
    je .vc                          ; packet that ended R3D's sub-window and
    mov es, [rr_ctx + RRC_SCENE]    ; two more DRAWN first - R3D blacks the
    mov ax, [es:RRSC_DRAWN]         ; other page's view a draw later, over a
    sub ax, [sh_vseq]               ; plate drawn by frames alone: 4-8 pixels
    cmp ax, 2                       ; of it, measured, on VGA and Hercules)
    jl .k
    mov byte [sh_vwait], 0
.vc:
    inc byte [sh_vredo]             ; this page's packet (its dust kept out of
    cmp byte [sh_vredo], 4          ; the plate): the frames this one published
    jb .k                           ; and the next. A page's last frame before
                                    ; it - another mode's packet, OPTIONS' dust,
                                    ; the one a mode set draws (8.3) - is
                                    ; erased at the page's next draw, and would
                                    ; cut the plate drawn before it
    mov byte [sh_vredo], 0
    call sh_pdraw
.k:
    mov ax, [sh_key]
    or ax, ax
    jz .nk
    mov dx, [sh_now]
    mov [sh_idle], dx
    call sh_tkey                    ; CF=1: the screen is left
    jc .x
    call sh_pdraw                   ; (the rows a key changed: 15.8)
.nk:
    mov ax, [sh_now]
    sub ax, [sh_idle]
    cmp ax, SH_TREST                ; (19.7.4) THE REST: the selected slot's
    jb .sc                          ; file read once the player stops on it
    push ax
    call sh_tload
    pop ax
    jnz .dm
    call sh_pdraw
.dm:
    cmp ax, SH_IDLE
    jb .sc
    call sh_demo_go
.sc:
    mov bl, [sh_tcls]               ; the selected slot's ship (15.9), over
    xor bh, bh                      ; the planet, the plate kept clear
    mov al, [sh_cmdl + bx]
    call sh_scene
    jmp sh_tview
.x:
    ret

; sh_tview - the title's VIEW (15.9, Layout A): ES = SCENE, sh_scene's packet.
; A PLANET's limb along its foot, KEPT by R3D once each page holds it
; (RRSF_BDKEEP, 11.3.5), and the dust kept out of the plate's box
; (RRSF_DUSTX) - both by the layout, out of rrtitle.py
sh_tview:
    or byte [es:RRSC_FLAGS], RRSF_BDKEEP | RRSF_DUSTX
    mov si, sh_tbdlo
    mov bx, sh_tdxlo
    cmp word [G(RRG_SH)], 300
    jb .l
    mov si, sh_tbdherc
    mov bx, sh_tdxherc
.l:
    cld
    mov di, RRSC_BD
    mov cx, SHT_KREC / 2
    rep movsw
    mov si, bx
    mov di, RRSC_DUSTX
    mov cx, 4
    rep movsw
sh_nvend:                           ; (18.22.2: RESULT's first packet too)
    xor ax, ax                      ; (15.10) back from NEW RUN's pages: the
    xchg al, [sh_nnavx]             ; first packet ends R3D's sub-window -
    or al, al                       ; the whole view again, black (17.9)
    jz .x
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    xor ax, ax
    mov [es:RRSNX + RRSNX_NMARK], ax
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov [es:RRSNX + RRSNX_SUBW], ax
    mov ax, [es:RRSC_SEQ]           ; (the plate waits for it drawn and two
    mov [sh_vseq], ax               ; more: sh_title's .on)
    mov byte [sh_vwait], 1
.x:
    ret

; sh_tkey - AX = a key on the title. CF=1 when it leaves the screen
sh_tkey:
    cmp byte [sh_tcf], 0            ; A CONFIRMATION is modal: Y does it,
    je .k0                          ; any other key keeps (19.12)
    jmp sh_tconf
.k0:
    mov byte [sh_tmsg], 0           ; (a message goes with the next key)
    mov dl, ah                      ; 1-9: THE SLOT, selected - no disk; the
    sub dl, 2                       ; TOP ROW's scancodes, so the keypad's
    cmp dl, RRSS_N - 1              ; arrows with Num Lock on are arrows
    ja .d
    inc dx                          ; (DL + 1: no carry out of it)
    mov al, RRRQ_SEL
    call sh_svrun
    jmp .new
.d:
    mov dl, al
    or dl, 20h
    cmp dl, 'd'                     ; D: DELETE, after Y
    jne .o
    call sh_tsw
    cmp al, RRSW_EMPTY
    jne .dc
    mov si, sh_s_isempt             ; SLOT 3 IS EMPTY
    jmp sh_tsay
.dc:
    mov byte [sh_tcf], 1
    mov si, sh_s_delq               ; DELETE SLOT 3?  Y DELETES  N KEEPS
    jmp sh_tsay
.o:
    cmp dl, 'o'                     ; O: the options page
    jne .es
    mov word [sh_ent], 0100h        ; (sh_ent 0, sh_cfg 1: drawn whole)
    stc
    ret
.es:
    cmp al, K_ESC
    jne .ud
    mov ah, RRSV_QUIT
    call sh_svc
    stc
    ret
.ud:
    cmp ah, S_UP                    ; the two choices
    je .flip
    cmp ah, S_DOWN
    jne .lr
.flip:
    xor byte [sh_tsel], 1
    ret
.lr:
    cmp ah, S_LEFT                  ; CONTINUE / ABANDON RUN, on a live slot
    je .lr2
    cmp ah, S_RIGHT
    jne .en
.lr2:
    cmp byte [sh_tsel], 0
    jne .x
    cmp byte [sh_tlive], 0
    je .x
    xor byte [sh_tsub], 1
    ret
.en:
    cmp al, K_ENTER
    jne .x
    call sh_tlerr                   ; (19.7.4) a slot not read: read, and the
    jz .x                           ; box shown - the NEXT Enter acts
    cmp byte [sh_tsel], 0
    je .run
    mov al, RRMO_SETUP              ; QUICK SKIRMISH: today's setup
    call sh_mode_go
    stc
    ret
.run:
    cmp byte [sh_tlive], 0
    je .nr
    cmp byte [sh_tsub], 0
    jne .ab
    call sh_cont                    ; CONTINUE
    stc
    ret
.ab:
    mov byte [sh_tcf], 2            ; ABANDON RUN, after Y: ABANDON THE RUN
    mov si, sh_s_abq                ; AT NOMAR?  Y/N
    call sh_tsay
    mov si, sh_tnm
    call sh_nm8
    mov si, sh_s_abq2
    call sh_cpy
    mov byte [di], 0
    clc
    ret
.nr:
    mov word [sh_ent], 0200h        ; NEW RUN: the seed page (H5's pages
    stc                             ; come before it)
    ret
.new:                               ; a slot changed: its box, the first
    mov word [sh_tsel], 0           ; choice (and sh_tsub: CONTINUE)
    jmp sh_tbox
.x:
    clc
    ret

; sh_tconf - the confirmation's key (AX): Y or Enter does it, anything else
; keeps (REGULUS-SPEC 19.12.2)
sh_tconf:
    mov bl, [sh_tcf]
    xor cx, cx
    mov [sh_tcf], cx                ; (and sh_tmsg: the question goes)
    call sh_yes
    jne .x
    cmp bl, 1
    jne .ab
    mov al, RRRQ_DEL                ; DELETE: the slot zeroed and written
    call sh_svrun
    jnc .dd
    push ds                         ; DELETE FAILED Enn (the slot as it was)
    pop es
    mov di, sh_nbuf
    mov si, sh_s_delf
    call sh_smsg.s
    jmp short .fs
.dd:
    mov si, sh_s_deled              ; SLOT 3 DELETED
    call sh_tsay
    jmp short .b
.ab:
    call sh_abandon                 ; ABANDON: ended, paid as a death
    jc .f
    mov si, sh_s_aband
    call sh_tsay                    ; RUN ABANDONED  CROWNS +35
    mov ax, [sh_meta + RRMS_LAST]
    call sh_tdec
    jmp short .b
.f:
    call sh_rsmsg                   ; NO SYSTEM\APPDATA, ... FAILED Enn
.fs:
    mov byte [sh_nfail], 0          ; (no note: the title's box)
    call sh_tsay
.b:
    mov word [sh_tsel], 0
    call sh_tbox
.x:
    clc
    ret

; sh_yes - AX = a key -> ZF=1 when it answers a question YES: Y or Enter
; (REGULUS-SPEC 19.12.2; N, Esc, anything else: no). Keeps every register
sh_yes:
    cmp al, K_ENTER
    je .x
    cmp ah, RRKY_YES
.x:
    ret

; sh_tsay - SI -> a NUL-ended message (< 40) for the hint row. Leaves DI
; past it in sh_tm (sh_tdec appends)
sh_tsay:
    push ds
    pop es
    mov di, sh_tm
    mov byte [sh_tmsg], 1
.l:
    lodsb
    cmp al, '#'                     ; '#': the slot's digit
    jne .s
    mov al, [sh_tslot]
.s:
    stosb
    or al, al
    jnz .l
    dec di
    clc
    ret
sh_tdec:                            ; AX appended in decimal to sh_tm
    call sh_dec
    mov byte [di], 0
    ret

; sh_tload - (19.7.4) the selected slot, when it is a FILE not read: its
; record asked of the spine (RRRQ_LOAD - now, or by the return door on
; kern_mega) and the box made again. ZF=1 when it was asked, ZF=0 nothing
; to read. sh_tlerr (Enter's) reads an ERR slot again too, so NEW RUN is
; never chosen over a file not read. Clobbers all but DS BP
sh_tlerr:
    call sh_tsw
    cmp al, RRSW_FILE
    jae sh_tload.rd                 ; (FILE, or ERR: its read failed)
    ret                             ; (ZF=0)
sh_tload:
    call sh_tsw
    cmp al, RRSW_FILE
    jne .x                          ; (ZF=0)
.rd:
    mov al, RRRQ_LOAD
    call sh_svrun
    call sh_tbox
    xor ax, ax                      ; (ZF=1)
.x:
    ret

; sh_tsw - AL = the selected slot's RRSW_*, ES = the spine's segment, BX =
; the slot less one
sh_tsw:
    mov es, [rr_ctx + RRC_SDS]
    mov bl, [es:RR_OPT_OFF + RRO_SLOT]
    xor bh, bh
    mov al, [es:RR_RUN_OFF + RRSAV_SW + bx]
    ret

; sh_tbox - the LICENCE CARD's four lines (15.9, rrtitle.licence_lines) into
; sh_box, SH_BOXT cells each and their colour slots in sh_boxa, out of the
; selected slot's record; sh_tlive, sh_tslot, sh_tnm, sh_tpil (a pilot: the
; portrait) and sh_tcls (the ship in the view and on the plate)
sh_tbox:
    push ds
    pop es
    mov di, sh_box                  ; blanks first, colour slot 0
    mov cx, SH_BOXN * SH_BOXB
    mov al, ' '
    rep stosb
    mov cx, SH_BOXN * SH_BOXB
    xor al, al
    rep stosb
    call sh_tsw                     ; AL = RRSW_*, BX = the slot less one
    mov dl, al
    mov al, bl
    add al, '1'
    mov [sh_tslot], al
    xor ax, ax
    mov [sh_tlive], al
    mov [sh_tpil], ax               ; (and sh_tcls: WREN)
    mov si, [es:RR_RUN_OFF + RRSAV_IMG] ; the ONE record (CUR's: 19.7.4) -
                                    ; read only when the slot is OK
    push ds                         ; what the box needs, out of the spine
    push es
    push ds
    pop es
    pop ds
    mov di, sh_trc
    mov cx, (RRRS_RUN + RRRN_SHIP + RRSH_SIZE) / 2
    rep movsw                       ; (the head, META and the run's head)
    pop ds
    push ds
    pop es
    mov di, sh_box                  ; line 0: SLOT 3 (and the pilot's name)
    mov si, sh_s_slot
    mov al, TS_LAB
    call sh_bstr
    mov al, [sh_tslot]
    mov byte [di + SH_BOXN * SH_BOXB], TS_LAB
    stosb
    mov si, sh_s_bnread             ; line 1: what the slot holds - its
    cmp dl, RRSW_ERR                ; read failed: SAVE NOT READ (19.7.4)
    je .l1
    mov si, sh_s_bdmg
    cmp dl, RRSW_BAD
    je .l1
    mov si, sh_s_rsaved + 4         ; (19.7.4) a FILE not read yet: SAVED
    cmp dl, RRSW_FILE
    je .l1
    mov si, sh_s_bempty
    cmp dl, RRSW_EMPTY
    jne .pil
    mov di, sh_box + SH_BOXB        ; EMPTY / NO PILOT (greyed)
    mov al, TS_VAL
    call sh_bstr
    mov di, sh_box + 2 * SH_BOXB
    mov si, sh_s_bnopil
    mov al, TS_LAB | SHA_DIM
    jmp sh_bstr
.l1:
    mov di, sh_box + SH_BOXB
    mov al, TS_VAL
    jmp sh_bstr
.pil:                               ; A PILOT: the name, the class, the coin
    mov byte [sh_tpil], 1
    mov al, ' '                     ; (ES = DS)
    stosb
    mov al, [sh_trc + RRRS_META + RRMS_LBG] ; THE LAST RUN'S PILOT (H5:
    cmp al, RRSHP_BGS           ; a live run's own, NEW RUN writes it; a
    jb .pg                      ; fresh slot's 0, the default)
    xor ax, ax
.pg:
    mov ah, SH_PILOTB
    mul ah
    add ax, sh_pilot
    xchg si, ax
    mov al, TS_NAME
    call sh_bstr
    mov al, [sh_trc + RRRS_META + RRMS_LCLASS]
    mov ah, [sh_trc + RRRS_STATE]
    cmp ah, RRS_LIVE
    jne .cls
    mov al, [sh_trc + RRRS_RUN + RRRN_SHIP + RRSH_CLASS]
.cls:
    cmp al, SHT_NCLASS
    jb .c1
    xor al, al
.c1:
    mov [sh_tcls], al
    mov di, sh_box + SH_BOXB        ; line 1: NEW PILOT, or WREN STARTER
    mov si, sh_s_bnew
    cmp ah, RRS_FRESH
    jne .cl
    mov al, TS_VAL
    call sh_bstr
    jmp short .l2
.cl:
    mov bl, 8                       ; the class's name and its role
    mul bl
    push ax
    add ax, rrshp_cname
    xchg si, ax
    mov al, TS_VAL
    call sh_bnm8
    mov al, ' '
    stosb
    pop si
    add si, sh_croles
    mov al, TS_LAB
    call sh_bnm8
.l2:
    mov di, sh_box + 2 * SH_BOXB    ; line 2
    mov al, [sh_trc + RRRS_STATE]
    cmp al, RRS_LIVE
    je .live
    cmp al, RRS_FRESH
    jne .end
    mov si, sh_s_ships              ; FRESH: SHIPS 1/8 (the classes unlocked
    mov al, TS_LAB                  ; of RRSHP_CLASSES)
    call sh_bstr
    push di
    mov ax, [sh_trc + RRRS_META + RRMS_UNLOCKED]
    call sh_nown
    call sh_dec
    mov al, '/'
    stosb
    mov ax, RRSHP_CLASSES
    call sh_dec
    pop bx
    mov al, TS_VAL
    call sh_battr
    jmp .cr
.end:                               ; KILLED, WON, ABANDONED: RUN: KILLED
    mov si, sh_s_brun2
    push ax
    mov al, TS_LAB
    call sh_bstr
    pop ax
    mov si, sh_s_killed
    cmp al, RRS_KILLED
    je .e1
    mov si, sh_s_regul
    cmp al, RRS_WON
    je .e1
    mov si, sh_s_strand             ; (F1) STRANDED
    cmp al, RRS_STRANDED
    je .e1
    mov si, sh_s_adrift             ; (F2) ADRIFT
    cmp al, RRS_ADRIFT
    je .e1
    mov si, sh_s_babnd
.e1:
    mov al, TS_VAL
    call sh_bstr
    jmp short .cr
.live:                              ; LIVE: AT NOMAR  J4
    mov byte [sh_tlive], 1
    mov si, sh_s_bat
    mov al, TS_LAB
    call sh_bstr
    mov si, sh_trc + RRRS_NAME
    mov bx, di
    call sh_nm8
    mov al, TS_NODE
    call sh_battr
    push di
    mov si, sh_trc + RRRS_NAME      ; (the name, for ABANDON's question)
    mov di, sh_tnm
    movsw
    movsw
    movsw
    movsw
    pop di
    mov al, ' '
    stosb
    mov ax, di                      ; two blanks while they fit
    sub ax, sh_box + 2 * SH_BOXB
    cmp ax, 10
    ja .j
    mov al, ' '
    stosb
.j:
    mov al, 'J'
    mov byte [di + SH_BOXN * SH_BOXB], TS_LAB
    stosb
    push di
    mov ax, [sh_trc + RRRS_RUN + RRRN_JUMPS]
    cmp ax, 999
    jbe .j1
    mov ax, 999
.j1:
    call sh_dec
    pop bx
    mov al, TS_VAL
    call sh_battr
.cr:
    mov di, sh_box + 3 * SH_BOXB    ; line 3: the coin and the CROWNS
    mov al, TG_COIN
    mov byte [di + SH_BOXN * SH_BOXB], TS_COIN | SHA_OWN
    stosb
    inc di
    push di
    mov ax, [sh_trc + RRRS_META + RRMS_PTS]
    call sh_dec
    pop bx
    mov al, TS_VAL
    jmp sh_battr

; sh_bstr - DS:SI NUL-ended to the card's line at ES:DI, colour slot AL.
; sh_battr - the slots from BX to DI, AL. sh_bnm8 - 8 cells at DS:SI up to a
; blank or a NUL, slot AL. Keep AL
; sh_nown - AX = an UNLOCKED word -> AX = the classes in it. Clobbers CX, DX
sh_nown:
    xor dx, dx
    mov cx, RRSHP_CLASSES
.u:
    shr ax, 1
    adc dx, 0
    loop .u
    xchg ax, dx
    ret
sh_bstr:
    mov bx, di
    push ax
    call sh_cpy
    pop ax
sh_battr:
    cmp bx, di
    jae .x
    mov [bx + SH_BOXN * SH_BOXB], al
    inc bx
    jmp short sh_battr
.x:
    ret
sh_bnm8:
    mov bx, di
    mov cx, 8
    push ax
.l:
    lodsb
    cmp al, ' '
    jbe .x
    stosb
    loop .l
.x:
    pop ax
    jmp short sh_battr

; sh_nm8 - DS:SI -> 8 bytes NUL-padded: copied to ES:DI up to the NUL
sh_nm8:
    mov cx, 8
.l:
    lodsb
    or al, al
    jz .x
    stosb
    loop .l
.x:
    ret

; sh_f_slot - a card row (rrshlpg.inc; 15.9): the card's left side, the
; portrait's cells (the pilot's TILES, or NO PILOT's frame), the box's line
; SHR_I (SH_BOXT cells in their colour slots), the right side - then beside
; lines 0 and 1 the two choices (18 cells: "< CONTINUE       >"), the
; selected one in TS_SEL, its arrows when Left and Right do something
sh_f_slot:
    mov bl, [bx + SHR_I]
    xor bh, bh
    push bx
    mov ax, TG_LE << 8 | TS_EDGE | SHA_OWN  ; the left side
    call sh_lput1
    pop bx
    push bx
    mov si, [sh_lay]
    mov cx, [si + L_TPC]            ; the portrait: CX cells
    xor dx, dx                      ; DX = the cell
.p:
    cmp byte [sh_tpil], 0
    je .q
    mov al, cl                      ; a pilot: tile 81h + row x cells + cell
    mul bl
    add al, dl
    add al, TT_PORT
    mov ah, al
    mov al, SHA_OWN
    jmp short .pw
.q:                                 ; none: a frame, a ? in its middle
    call sh_nopil                   ; (AH the glyph, AL the slot)
.pw:
    call sh_lput1
    inc dx
    cmp dx, cx
    jb .p
    pop bx
    push bx
    mov al, SH_BOXB                 ; the line's text
    mul bl
    add ax, sh_box
    xchg si, ax
    mov cx, SH_BOXT
.t:
    mov ah, [si]
    mov al, [si + SH_BOXN * SH_BOXB]
    call sh_lput1
    inc si
    loop .t
    mov ax, TG_RE << 8 | TS_EDGE | SHA_OWN  ; the right side
    call sh_lput1
    pop bx
    cmp bl, 1                       ; (lines 2 and 3 end with the card: the
    jbe .ch                         ; band blacks the rest)
    ret
.ch:
    mov si, sh_s_qskirm             ; line 1: QUICK SKIRMISH
    or bl, bl
    jnz .v
    mov si, sh_s_newr               ; line 0: NEW RUN, or the live run's two
    cmp byte [sh_tlive], 0
    je .v
    mov si, sh_s_contn
    cmp byte [sh_tsub], 0
    je .v
    mov si, sh_s_abrun
.v:
    mov al, TS_VAL
    mov dx, sh_s_2sp                ; (no arrows)
    cmp bl, [sh_tsel]
    jne .w
    mov al, TS_SEL
    or bl, bl
    jnz .w
    cmp byte [sh_tlive], 0
    je .w
    mov dx, sh_s_lt
.w:
    push si
    mov si, dx
    mov cx, 2
    call sh_lstrn
    pop si
    mov cx, SH_CHW
    call sh_lstrn
    mov si, sh_s_2sp
    cmp dx, sh_s_lt
    jne .c
    mov si, sh_s_gt
.c:
    mov cx, 2
    jmp sh_lstrn

; sh_lput1 - one glyph AH in slot AL at DI. Keeps every register but DI
sh_lput1:
    mov [di + SH_LMAX], al
    mov [di], ah
    inc di
    ret

; sh_nopil - NO PILOT's frame: BL = the card's row (0..3), DX = the cell of
; CX -> AH = its glyph, AL = its slot (a ? in the middle)
sh_nopil:
    push bx
    push si
    xor si, si                      ; SI = the column: 0 left, 1 inside, 2 right
    or dx, dx
    jz .c
    inc si
    mov ax, cx
    dec ax
    cmp dx, ax
    jb .c
    inc si
.c:
    mov al, 3                       ; the row: 0 top, 1 inside, 2 bottom
    or bl, bl
    jz .r
    mov al, 6
    cmp bl, 3
    je .r
    mov al, 3
    cmp si, 1                       ; inside: blank, or the ? at row 1
    jne .r
    mov ax, ' ' << 8                ; (slot 0)
    cmp bl, 1
    jne .x
    mov ax, cx
    shr ax, 1
    cmp dx, ax
    mov ax, ' ' << 8
    jne .x
    mov ax, '?' << 8 | TS_LAB
    jmp short .x
.r:
    or bl, bl
    jnz .r1
    xor al, al
.r1:
    xor ah, ah
    add ax, si
    xchg ax, si
    mov ah, [sh_nopg + si]
    mov al, TS_LAB | SHA_OWN
.x:
    pop si
    pop bx
    ret
sh_nopg:    db TG_PTL, TG_PT, TG_PTR, TG_PL, 0, TG_PR, TG_PBL, TG_PB, TG_PBR

; sh_f_cbord - the card's top (SHR_I 0) or foot (1), a scanline: its two
; corners and its edge between (L_TWC cells)
sh_f_cbord:
    mov ax, TG_CL << 8 | TS_EDGE | SHA_OWN
    call sh_lput1
    mov si, [sh_lay]
    mov cx, [si + L_TWC]
    dec cx
    dec cx
    mov ah, TG_HL
.l:
    call sh_lput1
    loop .l
    mov ah, TG_CR
    jmp sh_lput1

; sh_f_ttl - the title (15.9): a CROWN at each side, a cell clear of REGULUS
; RUN, its ink by glyph row (SHA_RAMP)
sh_f_ttl:
    mov si, sh_s_title
.s:                                 ; (sh_f_nhead's: SI its words)
    mov ax, TT_CROWN << 8 | SHA_OWN
    call sh_lput1
    mov ax, ' ' << 8
    call sh_lput1
    mov al, TS_VAL | SHA_RAMP
    call sh_lstr
    mov ax, ' ' << 8
    call sh_lput1
    mov ax, TT_CROWN << 8 | SHA_OWN
    jmp sh_lput1

; sh_f_thint - the FOOT BAR (15.9): the hint - its keys TS_FKEY, the rest
; TS_FWORD, '|' between - or the confirmation asked or a message (sh_tm), or
; GENERATING... once CONTINUE is taken; centred in L_FN cells, its band the
; bar's paper (SHK_BAR)
sh_f_thint:
    mov si, sh_s_tgen
    cmp byte [sh_tgen], 0
    jne .go
    mov si, sh_s_esc
    cmp byte [sh_tmsg], 0
    je .go
    mov si, sh_tm
.go:
;   (falls into sh_fbar)
; sh_fbar - DS:SI the FOOT BAR's words, '|' around a key (15.8.5: every
; shell page's hint is the title's bar)
sh_fbar:
    push si
    xor cx, cx                      ; its cells: every character but '|'
.n:
    lodsb
    or al, al
    jz .nd
    cmp al, '|'
    je .n
    inc cx
    jmp short .n
.nd:
    mov si, [sh_lay]
    mov dx, [si + L_FN]
    sub dx, cx
    push dx
    shr dx, 1
    mov cx, dx
    mov al, TS_FWORD
    call sh_lsp                     ; the left pad...
    pop cx
    sub cx, dx
    pop si
    push cx
    mov bl, TS_FWORD
.c:
    lodsb                           ; ...the words, a '|' the other slot...
    or al, al
    jz .e
    cmp al, '|'
    jne .s
    xor bl, TS_FWORD ^ TS_FKEY
    jmp short .c
.s:
    mov [di + SH_LMAX], bl
    mov [di], al
    inc di
    jmp short .c
.e:
    pop cx                          ; ...the right pad
    mov al, TS_FWORD
    jmp sh_lsp

sh_f_shint:                         ; (15.8.5) the hints as foot bars
    mov bl, [sh_row]                ; (the YOU and ENEMY rows: the row's TIER
%ifdef RRDBG_ENDSKIRM
    call sh_dhint                   ; (DEBUG BUILD ONLY: the END FIGHT's)
    jc sh_fbar
%endif
    cmp bl, 2                       ; and the keys that change it - RR_ABI
    jae .ns                         ; 170, 26.11; the YOU row's 18.26.5.1)
    xor bh, bh                      ; (the ENEMY row's goes on to its LIVERY,
    mov al, [sh_ptier + bx]         ; the YOU row's names its GUN: 18.26.5.1's
    add al, '0'                     ; GUN)
    mov si, sh_s_shtier
    or bl, bl
    jnz .tr
    mov si, sh_s_shyou
    mov bl, [sh_pgun]               ; the GUN's label: the chosen weapon's,
    or bl, bl                       ; or the class's stock gun's
    jnz .gl
    mov bl, [sh_pl]
    shl bx, 1
    mov bl, [rrshp_sfit + bx]
    xor bh, bh
.gl:
    mov ah, bl                      ; BX = 3 x (id - 1): its label
    add bl, bl
    add bl, ah
    mov ah, [rrshp_slab - 3 + bx + 2]
    mov [si + 9], ah
    mov bx, [rrshp_slab - 3 + bx]
    mov [si + 7], bx
.tr:
    mov [si + 5], al
    jmp sh_fbar
.ns:
    mov si, sh_s_shint
    cmp byte [sh_ar], 1             ; (the generated system: its SEED, and
    jne sh_fbar                     ; the keys that change it - 18.26.5)
    push es                         ; (the row's DI, CX and DX are the
    push di                         ; bar's: kept)
    push cx
    push dx
    push ds
    pop es
    mov di, sh_s_shseed + 5
    mov dx, [sh_gseed]
    call sh_hex4
    pop dx
    pop cx
    pop di
    pop es
    mov si, sh_s_shseed
    jmp sh_fbar
sh_f_ohint:
    mov si, sh_s_ohint
    jmp sh_fbar
sh_f_rhint:
    mov si, sh_s_rhint
    jmp sh_fbar
sh_f_rrhint:
    mov si, sh_s_rrhint
    jmp sh_fbar

; sh_ac - AL = the slot a cell wants -> AL = the row's own attribute when
; it is the selected item (TS_SEL, the whole row), else AL (15.8.5)
sh_ac:
    cmp byte [sh_lon], 0
    je .x
    mov al, [sh_lat]
.x:
    ret

; sh_lnum - DS:SI NUL-ended, a WORD at a time: a word holding a digit, or
; the word after a '<' (the galaxy's seed, hex: 2A17, ABCD), in SH_CV - its
; ':' and '+' with it - and the rest, the blanks too, in SH_CL (15.8.5)
sh_f_rl1:
    mov si, sh_rl1
    jmp short sh_lnum
sh_f_rl2:
    mov si, sh_rl2
    jmp short sh_lnum
sh_f_rl3:                           ; (23.18.8) the pilots met: the line in
    mov si, sh_rl3                  ; the card's name colour
    mov al, TS_NAME
    jmp sh_lstr
sh_f_rtime:
    mov si, sh_s_time
sh_lnum:
    xor dx, dx                      ; DL the word's attribute (0: at its
.l:                                 ; start), DH the last non-blank
    lodsb
    or al, al
    jz .x
    mov ah, SH_CL
    cmp al, ' '
    jne .w
    xor dl, dl
    jmp short .p
.w:
    or dl, dl
    jnz .a
    mov dl, SH_CV
    cmp dh, '<'
    je .a
    push si                         ; (a digit in the word?)
    dec si
.d:
    mov ah, [si]
    inc si
    cmp ah, '0'
    jb .e
    cmp ah, '9'
    jbe .f
    jmp short .d
.e:
    cmp ah, ' '                     ; (below '0': a blank or the NUL end
    je .n                           ; the word; ':' '+' '<' go on)
    or ah, ah
    jnz .d
.n:
    mov dl, SH_CL
.f:
    pop si
.a:
    mov ah, dl
    mov dh, al
.p:
    mov [di + SH_LMAX], ah
    stosb
    jmp short .l
.x:
    ret

; sh_f_pname - the plate's name (15.9): the class's, black on cyan, 9 cells
sh_f_pname:
    mov ax, ' ' << 8 | TS_SEL
    call sh_lput1
    mov al, [sh_tcls]
    mov ah, 8
    mul ah
    add ax, rrshp_cname
    xchg si, ax
    mov al, TS_SEL
    mov cx, 8
    jmp sh_lstrn

; sh_f_pbar - a plate's bar row SHR_I (15.9): its label, a blank, its bar -
; four cells of two segments, the class's value 0..8 (rrship.bars), a cell
; lit in its ramp's slot (TS_BAR0..3), unlit dashes in TS_BAROFF
sh_f_pbar:
    mov bl, [bx + SHR_I]
    xor bh, bh
    push bx
    mov al, 3
    mul bl
    add ax, sh_slabs
    xchg si, ax
    mov al, TS_LAB
    mov cx, 3
    call sh_lstrn
    mov ax, ' ' << 8
    call sh_lput1
    pop bx
    mov al, [sh_tcls]
    mov ah, SHT_NBAR
    mul ah
    add bx, ax
    mov cl, [sh_cbars + bx]         ; CL = the value
    xor dx, dx                      ; DX = the cell
.c:
    mov al, cl
    sub al, dl
    sub al, dl                      ; lit segments here: value - 2 x cell
    jle .u
    cmp al, 2
    mov ax, TG_BB << 8
    jae .lit
    mov ah, TG_BU
.lit:
    mov al, TS_BAR0 | SHA_OWN
    add al, dl
    jmp short .w
.u:
    mov ax, TG_UU << 8 | TS_BAROFF | SHA_OWN
.w:
    call sh_lput1
    inc dx
    cmp dx, 4
    jb .c
    ret

; sh_abandon - ABANDON RUN (19.7, H-S4): the live slot's run into STATE
; (RRSV_RUN's CONT), ended there - ALIVE cleared - and paid AS A DEATH,
; counted in `abandons` (rrship.run_end), then RRRQ_ABANDON writes the slot.
; out RRSV_RUN's CF, AX
sh_abandon:
    mov al, RRRQ_CONT
    call sh_svrun
    jc .x
    call sh_mload
    mov es, [rr_ctx + RRC_STATE]
    and byte [es:RRST_RUN + RRRN_FLAGS], ~RRRNF_ALIVE & 0FFh
    call sh_award                   ; AX = the award, CX = the systems
    mov bx, RRMS_ABANDONS
    call sh_pay
    push ds
    pop es
    mov di, sh_meta
    mov al, RRRQ_ABANDON
    call sh_svrun
.x:
    ret

; sh_mload - the selected slot's META into sh_meta (64 bytes); a slot with no
; record the fence kept gives a NEW PILOT's (WREN, the one background)
sh_mload:
    call sh_tsw                     ; ES = the spine's, BX = the slot less one
    push ax
    mov si, [es:RR_RUN_OFF + RRSAV_IMG] ; the ONE record (19.7.4)
    add si, RRRS_META
    push ds
    push es
    push ds
    pop es
    pop ds
    mov di, sh_meta
    mov cx, RRMS_SIZE / 2
    rep movsw
    pop ds
    pop ax
    cmp al, RRSW_OK
    je .x
    mov di, sh_meta                 ; (ES = ours)
    mov cx, RRMS_SIZE / 2
    xor ax, ax
    rep stosw
    inc ax
    mov [sh_meta + RRMS_UNLOCKED], ax
    mov [sh_meta + RRMS_BGUNL], ax
    mov [sh_meta + RRMS_PERKS], al  ; (one perk slot: 15.10)
.x:
    ret

; sh_pay - a run's end paid into sh_meta (rrship.run_end): AX = the award,
; CX = the systems visited, BX = the counter (RRMS_DEATHS, _WINS,
; _ABANDONS), ES = STATE - and (23.18) the PILOTS MET, any end. Clobbers AX
sh_pay:
    mov [sh_meta + RRMS_LAST], ax
    add [sh_meta + RRMS_PTS], ax    ; the CROWNS, saturating
    jnc .m
    mov word [sh_meta + RRMS_PTS], 0FFFFh
.m:
    mov al, [es:RRST_RUN + RRRN_PMEET]  ; (after the award: AX was it)
    or [sh_meta + RRMS_BGUNL], al
    add word [sh_meta + RRMS_RUNS], 1
    sbb word [sh_meta + RRMS_RUNS], 0
    add word [sh_meta + bx], 1
    sbb word [sh_meta + bx], 0
    cmp cx, [sh_meta + RRMS_BSYS]
    jbe .b1
    mov [sh_meta + RRMS_BSYS], cx
.b1:
    mov ax, [es:RRST_RUN + RRRN_JUMPS]
    cmp ax, [sh_meta + RRMS_BJUMPS]
    jbe .b2
    mov [sh_meta + RRMS_BJUMPS], ax
.b2:
    ret

; --- SETUP -------------------------------------------------------------------
sh_setup:
    call sh_enter                   ; (ZF=1: the mode's first frame)
    jnz .on
    call sh_note0
    mov si, sh_pg_setup
    call sh_popen
    mov di, sh_bkey                 ; the bars: none on the card yet
    push ds
    pop es
    mov cx, 5 * 2
    mov ax, 0FFFFh
    cld
    rep stosw
    call sh_stats
.on:
    mov ax, [sh_key]
    or ax, ax
    jz .sc
    cmp al, K_ENTER
    je .fly
    cmp al, K_ESC
    jne .k1
    mov al, RRMO_TITLE
    jmp sh_mode_go
.k1:
    mov al, [sh_row]                ; three rows: you, the enemy, the area
    cmp ah, S_UP
    jne .dn
    dec al
    jns .row
    mov al, 2
    jmp short .row
.dn:
    cmp ah, S_DOWN
    jne .k2
    inc ax
    cmp al, 3
    jb .row
    xor al, al
.row:
    mov [sh_row], al
    jmp .redraw                     ; (near: the TIER key's lines, 26.11)
.k2:
    mov bl, [sh_row]                ; the ENEMY row: L its LIVERY (RR_SIMVER
    cmp bl, 2                       ; 42, REGULUS-SPEC 11.6.3), 0 as authored
    je .k2a                         ; to RRL_COUNT, RRSN_ENEMY's bits 5-7
    mov al, [sh_key]
    and al, 0DFh
    cmp al, 'T'                     ; T the row's TIER: the ENEMY's 0..7
    jne .k2l                        ; (RR_ABI 170, REGULUS-SPEC 26.11), the
    xor bh, bh                      ; YOU row's 0 STOCK..5 (the PLAYER TIER,
    mov al, [sh_ptier + bx]         ; 18.26.5.1, 12.7.5.3), round
    inc ax
    cmp al, [sh_tmsk + bx]
    jbe .k2t
    xor al, al
.k2t:
    mov [sh_ptier + bx], al
    jmp .redraw
.k2l:
    or bl, bl                       ; (the YOU row: no livery)
    jnz .k2e
    cmp al, 'G'                     ; G the YOU row's GUN (18.26.5.1's GUN,
    jne .k2b                        ; 2026-12-16): STOCK, then each weapon
    xor bh, bh
    mov bl, [sh_pl]                 ; the class's GUN mount takes (bit w of
    shl bx, 1                       ; rrshp_sgun: bit w - 1), round
    mov dx, [rrshp_sgun + bx]
    mov cl, [sh_pgun]
.g:
    inc cx
    cmp cl, 17
    jb .gt
    xor cl, cl                      ; (past id 16: STOCK)
    jmp short .gp
.gt:
    mov ax, 1 << 15                 ; bit id - 1: ROL 1 + (id - 1)...
    rol ax, cl                      ; (= bit id - 1 of the mask)
    test ax, dx
    jz .g
.gp:
    mov [sh_pgun], cl
    jmp .redraw
.k2e:
%ifdef RRDBG_ENDSKIRM
    call sh_dkey                    ; (DEBUG BUILD ONLY: E and N, 18.26.5.1)
    jc .redraw
%endif
    cmp al, 'L'
    jne .k2b
    mov al, [sh_liv]
    inc ax
    cmp al, RRL_COUNT + 1
    jb .lv
    xor al, al
.lv:
    mov [sh_liv], al
    jmp .redraw
.k2a:                               ; the SYSTEM row on the generated one: a
    cmp byte [sh_ar], 1             ; typed hex digit or R (18.10, 18.26.5)
    jne .k2b
    push ax
    mov al, [sh_key]                ; (AL is the row here: the typed key)
    mov bx, sh_gseed
    call sh_hexkey
    pop ax
    jc .redraw
.k2b:
    mov bl, [sh_row]
    xor bh, bh
    mov cl, FS_NPSHIP               ; choices on the row: six classes (YOU,
    or bl, bl                       ; RR_ABI 38: locked ones too, the owner),
    jz .nc                          ; three enemies...
    mov cl, FS_NENEMY               ; (RR_SIMVER 26: six; civil rows not)
    cmp bl, 2
    jb .nc
    mov cl, 2                       ; ...or the two systems (18.26.5)
.nc:
    mov al, [sh_pl + bx]
    cmp ah, S_LEFT
    jne .k3
    dec al
    jns .put
    mov al, cl
    dec ax
    jmp short .put
.k3:
    cmp ah, S_RIGHT
    jne .sc
    inc ax
    cmp al, cl
    jb .put
    xor al, al
.put:
    mov [sh_pl + bx], al
    or bl, bl                       ; (a new class: its STOCK gun, 18.26.5.1's
    jnz .redraw                     ; GUN - the mask is the class's)
    mov [sh_pgun], bl
.redraw:
    call sh_pdraw
    call sh_stats
.sc:
    call sh_sel                     ; SI -> the selected ship's preset
    mov al, [si + FSS_model]
    mov ah, 0
    cmp byte [sh_row], 1            ; (the enemy's: in its livery)
    jb .sl
    mov ah, [sh_liv]
    shl ah, 1
    shl ah, 1
.sl:
    jmp sh_scenel
.fly:                               ; THE SKIRMISH (18.26.5, 2026-12-11): the
    call sh_scen0                   ; scenario, a fresh seed off the tick
    call sh_runz                    ; counter (no run: no RUN block), and
    mov dl, [sh_ptier]              ; THE PLAYER TIER (18.26.5.1; rrship.
    mov al, [sh_pgun]               ; skirm_run): at grade g a SHIP RECORD in
    or al, dl                       ; the zeroed block, which FLT's fl_shipin
    jz .stk                         ; (or a GUN chosen: 18.26.5.1's GUN)
%if RRSHP_SKMAX != 5 || RRSHP_SKC3 != 3 || RRSH_HULL != 2 || RRSH_ROUTE != 11 || RRSH_UPG != 26 || RRSH_DRVUP != 39
 %error "sh_ptfit: the record's layout or the row's mask moved"
%endif
    mov di, RRST_RUN + RRRN_SHIP    ; derives (a CONTINUE's): SET, the class,
    mov al, 1                       ; the gauges FFFF (fl_shipin takes the
    mov ah, [sh_pl]                 ; least: the derived ship's, full)...
    stosw
    mov bl, ah
    mov al, 0FFh
    mov cl, RRSH_ROUTE - RRSH_HULL  ; (CX is 0 after sh_runz)
    rep stosb
    inc di                          ; ...the routing BAL, the mounts the
    xor bh, bh                      ; class's stock weapons NAMED (so their
    shl bx, 1                       ; upgrades are read: rrshp_sfit)...
    mov ax, [rrshp_sfit + bx]
    mov cl, [sh_pgun]               ; (18.26.5.1's GUN: the chosen gun on the
    or cl, cl                       ; GUN mount; at grade 0 the ALT the STOCK,
    jz .sg                          ; byte 0 - its own rack)
    mov al, cl
.sg:
    or dl, dl
    jnz .sa
    mov ah, dl
.sa:
    stosw
    mov di, RRST_RUN + RRRN_SHIP + RRSH_UPG
    mov bl, dl                      ; ...the eight upgrade bytes, the GUN's
    cmp bl, RRSHP_SKC3              ; and the ALT's RATE g, POWER g, the
    jbe .c3                         ; SHIELD's first g, its second and the
    mov bl, RRSHP_SKC3              ; PLANT's two at most 3 (12.7.5.3: each
.c3:                                ; at its CAP; the same two stats each,
    mov al, dl                      ; emit-fence's asserts)...
    mov ah, dl
    or ax, RRSHP_SKUP1 << 12 | RRSHP_SKUP0 << 4
    stosw
    mov al, dl                      ; (12.7.5.5, 2026-12-18) the ALT's missile
    or al, RRSHP_SKA0 << 4          ; takes no RATE: its POWER g and SEEKER
    mov ah, bl                      ; at most 3
    or ah, RRSHP_SKA1 << 4
    stosw
    mov al, dl                      ; the SHIELD's first g, its second at most 3
    or al, RRSHP_SKUP0 << 4
    mov ah, bl
    or ah, RRSHP_SKUP1 << 4
    stosw
    mov al, bl
    or al, RRSHP_SKUP0 << 4
    stosw
    mov al, 11h                     ; ...the DRIVE's TURN g, SPEED g...
    mul dl
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_DRVUP], al
    cmp dl, RRSHP_SKJINK            ; ...and at grade 3 the perk JINK
    jb .stk
    or byte [es:RRST_RUN + RRRN_PERKS + RRPB_JINK], RRPM_JINK
.stk:
%ifdef RRDBG_ENDSKIRM
    call sh_dgo                     ; (DEBUG BUILD ONLY: ZF=0 an END FIGHT)
%endif
    mov al, RRSNF_SET | RRSNF_NEW | RRSNF_SYS | RRSNF_SKIRM  ; NAV's next tick
%ifdef RRDBG_ENDSKIRM
    jnz .reg                        ; (...always at REGULUS: its tier 7)
%endif
    cmp byte [sh_ar], 0             ; sets it up (RRSNF_NEW): the player at
    je .reg                         ; a random place of the system, the
    or al, RRSNF_GEN                ; ENEMY row's ship a fight (FLT) - in
    mov dx, [sh_gseed]              ; REGULUS or the generated one (18.10)
    mov [es:RRST_SCEN + RRSN_SYSSEED], dx
.reg:
    mov [es:RRST_SCEN + RRSN_FLAGS], al
    mov al, [sh_tier]               ; (FLT's area EMPTY: NAV's sky; bits
    mov cl, RRSNA_TSH               ; 5-7 the ENEMY's TIER, RR_ABI 170)
    shl al, cl
    mov [es:RRST_SCEN + RRSN_AREA], al
    mov al, RRMO_SYSTEM
    jmp sh_mode_go

%ifdef RRDBG_ENDSKIRM
; --- QUICK SKIRMISH's END FIGHT: DEBUG BUILD ONLY (RRDBG_ENDSKIRM) ------------
; REGULUS-SPEC 18.26.5.1's DEBUG note (2026-12-14). On the ENEMY row E steps
; the END pilot OFF / 1..RRDE_NPIL (rrenc's card order) and N the fight: ALL
; (the pilot's RRDE_NF fights in route order, one after another) or one of
; them. Enter then flies REGULUS (tier 7, as at the end) with no ENEMY-row
; ship: NAV's nv_dend spawns the END step's ship as ne_fire does (rrenc.py
; endskirm's table, read out of the built REGULUS.ENC). The YOU row's class
; and PLAYER TIER stand.

; sh_dkey - AL = the typed key (upper case), the ENEMY row: CF=1 taken
; (AX BX clobbered), else CF=0 and every register kept
sh_dkey:
    push ax
    push bx
    mov bx, sh_dend
    mov ah, RRDE_NPIL + 1
    cmp al, 'E'
    je .st
    inc bx                          ; (sh_dfn)
    mov ah, RRDE_NF + 1
    cmp al, 'N'
    je .st
    pop bx
    pop ax
    clc
    ret
.st:
    mov al, [bx]
    inc ax
    cmp al, ah
    jb .p
    xor al, al
.p:
    mov [bx], al
    pop bx
    pop ax
    stc
    ret

; sh_dhint - BL = the row: CF=1 SI -> the END FIGHT's hint (the ENEMY row,
; a pilot chosen), else CF=0 and SI, BX kept. Clobbers AX
sh_dhint:
    cmp bl, 1
    jne .no
    mov al, [sh_dend]
    or al, al
    jz .no
    push bx
    dec ax
    mov ah, RRDE_NAMEW
    mul ah
    add ax, rrde_name
    mov si, ax
    mov bx, sh_s_dend + 4
.n:
    mov al, [si]
    mov [bx], al
    inc si
    inc bx
    cmp bx, sh_s_dend + 4 + RRDE_NAMEW
    jb .n
    mov word [bx + 1], 'AL'
    mov byte [bx + 3], 'L'
    mov al, [sh_dfn]
    or al, al
    jz .a
    add al, '0'
    mov ah, '/'
    mov [bx + 1], ax
    mov byte [bx + 3], '0' + RRDE_NF
.a:
    pop bx
    mov si, sh_s_dend
    stc
    ret
.no:
    clc
    ret

; sh_dgo - ES = STATE, after sh_scen0: ZF=0 an END FIGHT asked for (the
; request in RRSN_SYSSEED, no ENEMY-row ship, the sequence's rest in
; sh_dleft / sh_dnext); ZF=1 none (RRSN_SYSSEED 0: no stale request).
; Clobbers AX BX DX
sh_dgo:
    xor dx, dx
    mov [sh_dleft], dl
    mov bl, [sh_dend]
    or bl, bl
    jz .w
    dec bx
    mov al, RRDE_NF
    mul bl
    mov bl, [sh_dfn]
    or bl, bl
    jz .all
    dec bx
    add al, bl
    jmp short .q
.all:
    mov byte [sh_dleft], RRDE_NF - 1
.q:
    mov dl, al
    mov dh, RRDE_MAGIC
    inc ax
    mov [sh_dnext], al
    mov byte [es:RRST_SCEN + RRSN_ENEMY], 0FFh  ; (FLT spawns nobody)
.w:
    mov [es:RRST_SCEN + RRSN_SYSSEED], dx
    or dx, dx
    ret

; sh_dchain - AL = the flight's result, ES = STATE: an END sequence's fight
; WON with more to come -> CF=1: the result cleared (the flight goes on),
; the shield and the energy full again (the jump to the next body would
; refill them; the hull, the racks and the flares stand) and the next
; fight asked of NAV. Else CF=0. Clobbers AX
sh_dchain:
    cmp al, FRES_WON
    jne .no
    cmp byte [sh_dleft], 0
    je .no
    dec byte [sh_dleft]
    mov byte [es:FS_result], FRES_NONE
    mov al, [sh_dnext]
    inc byte [sh_dnext]
    mov ah, RRDE_MAGIC
    mov [es:RRST_SCEN + RRSN_SYSSEED], ax
    mov ax, [es:FS_pstat + FSS_shield_max]
    mov [es:FS_pshield], ax
    mov ax, [es:FS_pstat + FSS_energy_max]
    mov [es:FS_penergy], ax
    stc
    ret
.no:
    clc
    ret
sh_s_dend:  db 'END ????? ??? |E| END |N| FIGHT |ENTER| FLY', 0
    RRDE_NAMES
%endif

; sh_scen0 - ES = STATE, RRST_SCEN set as every start sets it: SETUP's
; ships, a fresh seed off the tick counter, RRSNF_SET | RRSNF_NEW
sh_scen0:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [sh_pl]
    mov dl, [sh_liv]                ; (RRSN_ENEMY's bits 5-7: the livery)
    mov cl, 5
    shl dl, cl
    or ah, dl
    mov [es:RRST_SCEN + RRSN_PLAYER], ax
    mov ax, [sh_now]
    or ax, ax
    jnz .sd
    inc ax
.sd:
    mov [es:RRST_SCEN + RRSN_SEED], ax
    mov byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET | RRSNF_NEW
    ret

; sh_runz - ES = STATE: its RUN block zeroed - a SETUP flight is not a run
; (REGULUS-SPEC 18.26.5). A run left for the title leaves its block in
; STATE (saved; CONTINUE copies it in again), and the cockpit's CREDITS and
; HOLD, STN and NAV read it whatever RRSN_FLAGS say. Clobbers AX CX DI
sh_runz:
    mov di, RRST_RUN
    mov cx, RRRN_SIZE / 2
%if RRRN_SIZE & 1
 %error "sh_runz: RRRN_SIZE is odd"
%endif
    xor ax, ax
    cld
    rep stosw
    ret

; sh_hexkey - AL = a typed key, BX -> a seed word (SYS's, NEW RUN's): 0-9
; A-F shift the seed a hex digit left and put this one low, R rolls a new
; one off the tick counter (18.10) -> CF=1 when the seed changed. Clobbers
; AX CX DX
sh_hexkey:
    cmp ah, 47h                     ; (the keypad, Num Lock on or off: its
    jae .no                         ; arrows are arrows - 19.12.2)
    cmp al, 'r'
    je .roll
    cmp al, 'R'
    je .roll
    sub al, '0'
    cmp al, 9
    jbe .dig
    and al, 0DFh                    ; ('a' - '0' and 'A' - '0' alike)
    sub al, 'A' - '0'
    cmp al, 5
    ja .no
    add al, 10
.dig:
    mov dx, [bx]
    mov cl, 4
    shl dx, cl
    or dl, al
    mov [bx], dx
    stc
    ret
.roll:
    mov ax, [sh_now]                ; one LCG step of the tick counter
    mov dx, 25173
    mul dx
    add ax, 13849
    mov [bx], ax
    stc
    ret
.no:
    clc
    ret

; sh_sel - SI -> the preset of the selected row's ship (player or enemy; the
; area's row shows the enemy): FLT's (REGULUS-SPEC 3.2, the plan's H2), read
; out of FLT's image - RESIDENT whenever SHL runs, and the presets image data
; FLT never writes - through RRC_LFLT, at the offsets FLT keeps at
; RRFLT_PRESETS, and copied into sh_pre so every reader stays DS-relative.
; Clobbers AX BX CX DI
sh_sel:
    mov bl, [sh_row]
    cmp bl, 1
    jbe .r
    mov bl, 1
.r:
    xor bh, bh
    mov al, [sh_pl + bx]
    mov ah, FSS_SIZE
    mul ah
    shl bx, 1
    push ds
    push es
    push ds
    mov ds, [rr_ctx + RRC_LFLT]     ; DS = FLT's image
    add ax, [RRFLT_PRESETS + bx]    ; (fs_pship0, fs_eship0)
    xchg si, ax
    pop es                          ; ES = ours
    mov di, sh_pre
    mov cx, FSS_SIZE / 2
    cld
    rep movsw
    pop es
    pop ds
    mov si, sh_pre
    ret

; sh_f_ship - SETUP's menu rows (a page row's routine, rrshlpg.inc): "YOU
; < FIGHTER >" - the row's label, and its choice in a field of 8 (18.10)
sh_f_ship:
    mov bl, [bx + SHR_I]            ; YOU, ENEMY, AREA
    xor bh, bh
    push bx
    mov al, 6
    mul bl
    add ax, sh_s_you
    xchg si, ax
    mov al, SH_CL
    call sh_ac
    mov cx, 6
    call sh_lstrn
    call sh_lopen
    pop bx
    push di
    mov di, sh_tbuf                 ; the choice, 8 cells, into sh_tbuf
    mov al, [sh_pl + bx]
    mov ah, 7
    mul ah
    mov si, sh_pnames               ; (YOU: the classes, RR_ABI 38)
    or bl, bl
    jz .nm
    mov si, sh_names
    cmp bl, 2
    jb .nm
    mov si, sh_s_regul              ; (the SYSTEM row, 18.26.5: REGULUS...
    xor ax, ax
    cmp byte [sh_ar], al
    je .nm
    call sh_sysname                 ; ...or the generated system's name)
    jmp short .n8
.nm:
    add si, ax
    mov cx, 7                       ; a value's field is 8 cells (18.10)
    rep movsb
    mov al, ' '
    cmp bl, 1                       ; (the ENEMY's eighth: its livery's
    jne .sp                         ; digit, 11.6.3)
    or al, [sh_liv]
    cmp al, ' '
    je .sp
    add al, '0' - ' '
.sp:
    stosb
.n8:
    pop di
    mov si, sh_tbuf
    mov cx, 8
    mov al, SH_CV
    call sh_ac
    call sh_lstrn
    jmp sh_lclose

; sh_sysname - the generated system's NAME at ES:DI (ES = DS = ours), 8
; cells, blank-padded (REGULUS-SPEC 18.26.5): its star's, made as the galaxy
; names a node, so the row shows the name the flight will have - by NAV's
; rg_name (18.6), far-called through its peer row nvx_sname (rrnavx.inc;
; NAV resident, not loaded: the row reads NAV's image and writes STATE's NP
; scratch). Clobbers AX BX CX DX SI (sh_f_ship's .n8 needs none of them)
sh_sysname:
    mov ax, [rr_ctx + RRC_LNAV]
    add ax, NVX_OSNAME
    mov [sh_nfp], ax
    mov ax, [rr_ctx + RRC_LNAV + 2]
    mov [sh_nfp + 2], ax
    mov ax, [sh_gseed]
    mov dx, [rr_ctx + RRC_STATE]
    mov es, [rr_ctx + RRC_LNAV + 4]
    call far [sh_nfp]           ; (-> ES = DS = ours)
    ret

; sh_hex4 - DX in four hex digits at ES:DI
sh_hex4:
    mov cx, 0404h                   ; CH digits, each a ROL by CL
.h:
    rol dx, cl
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe .d
    add al, 'A' - '9' - 1
.d:
    stosb
    dec ch
    jnz .h
    ret

; sh_stats - the selected ship's five bars: a bar drawn only when its
; length or its colour changed (sh_bkey: the card's; the labels and whose they
; are, the bar lines' rows - sh_f_bars)
sh_stats:
    call sh_sel
    mov [sh_ps], si
    mov bx, [sh_lay]
    mov ax, [bx + L_BW]
    mov cl, 3
    shl ax, cl
    mov [sh_bpx], ax                ; a bar's pixels
    mov byte [sh_bi], 0
.l:
    mov bl, [sh_bi]
    xor bh, bh
    shl bx, 1
    mov si, [sh_ps]
    push bx
    call [sh_svals + bx]            ; AX = the value
    pop bx
    mul word [sh_bpx]
    div word [sh_stops + bx]        ; / its scale's top
    cmp ax, [sh_bpx]
    jbe .ln
    mov ax, [sh_bpx]
.ln:
    mov [sh_blen], ax
    mov al, C_HI                    ; yours cyan, the enemy's magenta
    cmp byte [sh_row], 0
    je .bc
    mov al, C_ALT
.bc:
    mov bl, [sh_bi]                 ; the card's already?
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov dx, [sh_blen]
    cmp dx, [sh_bkey + bx]
    jne .d
    cmp al, [sh_bkey + bx + 2]
    je .nx
.d:
    mov [sh_bkey + bx], dx
    mov [sh_bkey + bx + 2], al
    push ax
    mov ah, 0
    call sh_col
    mov byte [sh_ink2], C_TEXT
    call sh_mask1
    pop ax                          ; (15.8.5) mode 0Dh in colour: the
    cmp byte [sh_pmapd], 2          ; bar's planes its slot's role, yours
    jne .b1                         ; cyan, theirs TS_BAR2's
    mov bx, TS_CYAN
    cmp al, C_HI
    je .b0
    mov bx, TS_BAR3
.b0:
    add bx, [sh_cmap]
    mov al, [bx]
    and ax, 0Fh
    call sh_pgset
.b1:
    mov bl, [sh_bi]
    call sh_barxy
    mov bx, [sh_lay]
    add dx, 6
    mov cx, [bx + L_BW]
    mov bx, [sh_blen]
    call sh_bar
    mov byte [sh_pgon], 0
.nx:
    inc byte [sh_bi]
    cmp byte [sh_bi], 5
    jae .x
    jmp .l
.x:
    ret

; sh_f_bars - a bar line's row (three: SHR_I 0..2, at the layout's L_BX0):
; two places - a label of 6 and its bar's cells (SHA_SKIP: sh_bar's), and
; on the third line's second place whose they are - with blank between
sh_f_bars:
    mov bl, [bx + SHR_I]
    shl bl, 1                       ; BL = the line's first place
    xor bh, bh
    push bx
    call .lab
    mov si, [sh_lay]                ; the gap to the second column
    mov cx, [si + L_BX1]
    sub cx, [si + L_BX0]
    sub cx, 6
    sub cx, [si + L_BW]
    xor al, al
    call sh_lsp
    pop bx
    inc bx
    cmp bl, 5
    jb .lab
    mov si, sh_s_yours              ; the sixth place: whose (9 cells, 2 blank)
    mov al, TS_CYAN                 ; (15.8.5: its bars' colour)
    cmp byte [sh_row], 0
    je .w
    mov si, sh_s_theirs
    call sh_red
.w:
    call sh_lstr
    mov si, [sh_lay]
    mov cx, [si + L_BW]
    sub cx, 9 - 6                   ; (the blanks in attribute 0: 15.8.5's
    xor al, al                      ; colour would make them two cells more
    jmp sh_lsp                      ; to redraw on Down, 47 not 45)
.lab:                               ; place BL: its label, its bar's cells
    mov al, 7
    mul bl
    add ax, sh_s_labs
    xchg si, ax
    mov al, SH_CL
    call sh_lstr
    mov si, [sh_lay]
    mov cx, [si + L_BW]
    mov al, SHA_SKIP
    jmp sh_lsp

; sh_barxy - BL = a bar's place 0..5 -> AX = its line's y, DX = its label's
; cell (two columns, three lines)
sh_barxy:
    mov si, [sh_lay]
    mov dx, [si + L_BX0]
    test bl, 1
    jz .c
    mov dx, [si + L_BX1]
.c:
    shr bl, 1
    mov al, [si + L_BP]
    mul bl
    add ax, [si + L_B0]
    ret

; the five values (SI -> a preset; out AX) and their scales' tops (out AX)
sh_svals:   dw sh_v_speed, sh_v_shield, sh_v_turn, sh_v_hull, sh_v_guns
sh_stops:   dw 3800, 280, 26, 280, 360  ; each scale's top: speed, shield,
                                    ; turn, hull, guns
sh_v_speed:
    mov ax, [si + FSS_speed_max]
    ret
sh_v_shield:
    mov ax, [si + FSS_shield_max]
    ret
sh_v_hull:
    mov ax, [si + FSS_hull_max]
    ret
sh_v_turn:                          ; turn_rate x 3 >> (turn_k + 1): a
    mov al, [si + FSS_turn_rate]    ; held axis's rate, the scale the phase
    xor ah, ah                      ; rule's duty bits << (5 - turn_k) had
    mov cx, ax
    add ax, ax
    add ax, cx
    mov cl, [si + FSS_turn_k]
    inc cx
    shr ax, cl
    ret
sh_v_guns:                          ; damage a tick, x 256: both mounts, the
    mov bx, si                      ; energy weapons (a mount with rounds,
    xor di, di                      ; the missile, is not a gun)
    xor bp, bp
.w:
    cmp byte [bx + di + FSS_w + FSW_ammo], 0
    jne .n
    mov cl, [bx + di + FSS_w + FSW_cool]
    or cl, cl
    jz .n
    mov ah, [bx + di + FSS_w + FSW_dmg]
    xor al, al
    xor ch, ch
    xor dx, dx
    div cx
    add bp, ax
.n:
    add di, FSW_SIZE
    cmp di, FSW_SIZE * 2
    jb .w
    mov ax, bp
    ret

; --- FLIGHT ------------------------------------------------------------------
sh_flight:
    call sh_enter                   ; (ZF=1: the mode's first frame)
    jnz .on
    mov es, [rr_ctx + RRC_SCENE]    ; a HELD note - a save made in a screen
    mov byte [es:RRSL + RRSL_SSCAN], 0  ; (no S from before this screen)
    cmp byte [es:RRSL + RRSL_NHOLD], 0  ; (19.12.2), whose way back sets the
    jne .nh                         ; video mode afresh - outlives the entry
    call sh_note0
.nh:
    xor ax, ax
    mov [sh_res], al
    mov [sh_svq], al
    mov [sh_rsq], al
    mov [sh_lvq], al                ; (no LEAVE? asked: 19.12.2)
    mov ax, [sh_now]                ; (a mode's first frame adds no time to
    mov [sh_clk], ax                ; the run's clock)
.on:
    mov es, [rr_ctx + RRC_SCENE]    ; F10 on a map or in the dock (SCR's),
    xor al, al                      ; LEAVE at a station (STN's, RR_ABI 72;
    xchg al, [es:RRSL + RRSL_SAVE]  ; its rows keep the cockpit, so this is
    or al, al                       ; no first frame): SAVE NOW, here (the
    jz .on2                         ; link: 18.22)
    mov word [sh_key], S_F10 << 8
.on2:
    mov ax, [sh_key]
    or ax, ax                       ; no key (most frames): one test, and no
    jz .k2                          ; option's key is looked for (5.4)
    mov es, [rr_ctx + RRC_SDS]      ; PAUSED (REGULUS-SPEC 19.12.2): the key
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_PAUSE ; answers LEAVE?, or
    jz .k0                          ; resumes - and does nothing else
    xor cx, cx                      ; (the question, asked or not, is over)
    xchg cl, [sh_lvq]
    jcxz .res
    cmp al, K_ESC                   ; LEAVE? Y, Enter or a second Esc: yes
    je .lv
    call sh_yes
    jne .res
.lv:
    mov al, 1
    jmp short .rsv
.res:
    xor al, al                      ; N, anything else: the flight on
    mov ah, RRSV_PAUSE
    call sh_svc
    call sh_note0
    jmp .k2
.k0:
    cmp al, K_ESC
    jne .k1
    mov es, [rr_ctx + RRC_SCENE]    ; an Esc NAV took (it closed a panel:
    cmp byte [es:RRSP + RRSP_HOLD], 0 ; RRSP_HOLD, N6) is not SHL's
    jne .k2
    call sh_inrun                   ; a RUN's Esc asks LEAVE? Y/N, the flight
    jc .stp                         ; PAUSED (19.12.2): yes saves it and leaves
    mov byte [sh_lvq], 1            ; for the title (18.22); a Skirmish's and
    mov si, sh_s_leaveq             ; SYS's is SETUP, as ever
    jmp short .pz
.stp:
    mov al, RRMO_SETUP
    jmp sh_mode_go
.k1:
    cmp ah, S_F10                   ; F10: the run's SAVE NOW (18.22)
    jne .k1b
    call sh_inrun
    mov si, sh_s_norun
    jc .say
    mov si, sh_s_nolane             ; not in a LANE: the save would stall the
    cmp byte [sh_mode], RRMO_LANE   ; tunnel and the destination's slices,
    je .say                         ; and Esc saves there anyway (18.22)
    xor al, al
.rsv:                               ; AL = 1: leave once it is written
    cmp byte [sh_res], 0            ; dead: the death is on its way to
    jne .k2                         ; RESULT and is not saved alive
    cmp byte [es:FS_result], FRES_LOST
    je .k2
    cmp byte [sh_rsq], 0            ; (one at a time)
    jne .k2
    mov [sh_rsx], al
    mov byte [sh_rsq], SH_RSWAIT + 1
    mov si, sh_s_rsave
    call sh_nhold                   ; (the line held: 18.22)
    jmp .k2
.say:
    call sh_note
    jmp .k2
.k1b:
    cmp ah, S_F9
    jne .kf
    mov byte [sh_svq], 1
    jmp .k2
.kf:
    cmp ah, RRKY_PAUSE              ; F8 or P: PAUSE (19.12.2) - the frames
    je .pa                          ; go on, no tick, the sound hushed, any
    cmp ah, RRKY_PAUSE_2             ; key resumes
    jne .kr
.pa:
    mov si, sh_s_paused
.pz:
    mov al, 1
    mov ah, RRSV_PAUSE
    call sh_svc
    call sh_nhold
    jmp .k2
.kr:
    cmp ah, RRKY_ROUTE              ; Z: THE POWER ROUTING (RR_ABI 38, 19.12;
    jne .kf1                        ; P until 19.12.2) in every flying mode -
                                    ; a press for FLT's next tick in the link
                                    ; (RRSL_ROUTE: it records EVT_ROUTE), and
    mov es, [rr_ctx + RRC_SCENE]    ; the NOTE says what the routing will be.
    add byte [es:RRSL + RRSL_ROUTE], 2  ; A press is TWO steps (the owner,
                                    ; 2026-12-16): proute 0 BAL, 1 SHD, 2 WPN,
                                    ; so +2 is the HUD's left-to-right NEXT,
                                    ; SHD -> BAL -> WPN -> SHD (+1 was PREVIOUS)
    mov al, [es:RRSL + RRSL_ROUTE]
    mov es, [rr_ctx + RRC_STATE]
    add al, [es:FS_proute]
    xor ah, ah
    mov dl, 3
    div dl
    mov al, SH_PWRN
    mul ah
    add ax, sh_s_pwr
    xchg si, ax
    jmp .say
.kf1:
    mov dh, 1                       ; 1 and 2: THE UTILITY KEYS (RR_ABI 69,
    cmp ah, RRKY_UTIL1              ; 12.7.12; U and V until 19.12.2) - a
    je .ku                          ; press of slot 0 or 1 for FLT's next
    mov dh, 2                       ; tick in the link (RRSL_UTIL: it
    cmp ah, RRKY_UTIL2              ; records EVT_UTIL)
    jne .kf2
.ku:
    mov es, [rr_ctx + RRC_SCENE]
    or [es:RRSL + RRSL_UTIL], dh
    jmp .k2
.kf2:
    cmp byte [sh_mode], RRMO_FLIGHT ; X in a SKIRMISH (RR_ABI 19, 17.21; S until
                                    ; WASD, 19.12.1): the
    jne .kg                         ; enemy's scan - SCR into slot M3 (a held
                                    ; module is no request; a miss is a
                                    ; return door) and the link's RRSL_SSCAN
    cmp ah, RRKY_SCAN               ; for its FRAME, which takes it
    jne .kg
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SSCAN], 1
    mov al, RRM_SCR
    mov ah, RRSV_MODREQ
    call sh_svc
    jmp short .k2
.kg:
    call sh_fkey                    ; F2-F6: an option (5.3, 19.12.2)
.k2:
    call sh_notet
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_NEW | RRSNF_LOAD
    jnz .x                          ; FLT has not set the fight up yet
    call sh_runtk                   ; a run's counters, REGULUS, the save
    jc .x                           ; (a mode asked for)
    cmp byte [sh_dkq], 0            ; A RUN'S START DOCKED (RR_ABI 72): NEW
    je .r0                          ; RUN, once its set-up is made (RR_ABI
    cmp byte [sh_rsq], 0            ; 104: no save - the launch's is its
    jne .r0                         ; first); CONTINUE of a run saved docked -
    dec byte [sh_dkq]               ; SH_DKWAIT flying frames, so the cockpit's
    jnz .r0                         ; fields are drawn once
    call sh_dockgo
    jnc .x
.r0:
    cmp byte [sh_svq], 0
    je .r
    mov al, 1                       ; (a pending checkpoint may be waited for)
    call sh_save
    cmp ax, SV_PEND
    je .r
    mov byte [sh_svq], 0
    call sh_smsg
    call sh_note
.r:
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [sh_res], 0
    jne .wait
    mov al, [es:FS_result]
    or al, al
    jz .x
%ifdef RRDBG_ENDSKIRM
    call sh_dchain                  ; (DEBUG BUILD ONLY: CF=1 the END
    jc .x                           ; sequence's next fight asked for)
%endif
    cmp byte [sh_mode], RRMO_FLIGHT ; a SYSTEM flight's encounter that ends
    je .rs                          ; any way but your death dissolves (12.8):
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SKIRM  ; the flight goes on
    jnz .rs                         ; (Wave N4) - a SKIRMISH's is RESULT
    cmp al, FRES_LOST               ; (18.26.5: frozen, FSF_SKIRM)
    jne .x
.rs:
    mov [sh_res], al                ; the fight is over: when, and how long
    mov ax, [sh_now]                ; it took
    mov [sh_rtick], ax
    mov ax, [es:FS_tick]
    mov [sh_ftime], ax
.x:
    ret
.wait:                              ; its screen ~1.5 s on, once every
    mov ax, [sh_now]                ; checkpoint of the flight is worked out
    sub ax, [sh_rtick]              ; (a save from the result screen is then
    cmp ax, SH_RESWAIT              ; whole)
    jb .x
    call sh_ckready
    jc .x
    call sh_inrun                   ; a RUN's death: RESULT ends the run
    sbb al, al                      ; (18.22) sh_rend = 1 in a run, else 0
    inc ax
    mov [sh_rend], al
    mov al, RRMO_RESULT
    jmp sh_mode_go

; sh_inrun - ES = STATE: CF=0 when this flight is a RUN's and NAV has made
; it (RRSNF_RUN, the block's 'RN', no NEW or LOAD pending)
sh_inrun:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .no
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_NEW | RRSNF_LOAD
    jnz .no
    cmp word [es:RRST_RUN + RRRN_MAGIC], 'RN'
    je .x                           ; (CF=0)
.no:
    stc
.x:
    ret

; sh_runtk - a flying frame of a RUN (18.22): the spine's ticks since the
; last frame onto run_clock, a kill in the packet (FEV_E_DEAD: every tick
; since the last packet, ORed) onto run_kills, REGULUS reached (the stub:
; RESULT at once), and a save F10 or Esc asked for, two frames on. CF=1: a
; mode was asked for
sh_runtk:
    mov ax, [sh_now]
    mov dx, ax
    xchg ax, [sh_clk]
    sub dx, ax                      ; DX = ticks since SHL's last frame
    call sh_inrun
    jc .x
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_ALIVE
    jz .x
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_FRESH
    jz .ck                          ; NEW RUN's SET-UP, its first frame (RR_ABI
    push dx                         ; 104): what its first save did, without
    call sh_nset                    ; the write
    pop dx
.ck:
    add [es:RRST_RUN + RRRN_CLOCK], dx
    adc word [es:RRST_RUN + RRRN_CLOCK + 2], 0
    mov bl, [es:RRST_RUN + RRRN_GAL + 2]
    cmp byte [es:RRST_RUN + RRRN_GAL], 0
    je .g0                          ; (25.4) THE END MISSION, given once the
    test byte [es:RRST_RUN + RRRN_MFLAGS], RRMG_EGIVEN  ; galaxy is made (a
    jnz .g0                         ; save from before it: on CONTINUE) -
    or byte [es:RRST_RUN + RRRN_MFLAGS], RRMG_EGIVEN    ; into SLOT 6: the
    mov di, RRST_RUN + RRRN_MLOG + ML_PLAYER * ML_SIZE  ; run's card's set,
    mov al, [es:RRST_RUN + RRRN_BG] ; its header's pool index RRE_PENDH
    add al, RRE_PEND0               ; (rrenc's PEND_HDR, 0: 23.19.3), step 1 ANY at
    cld                             ; REGULUS, no lanes, no pay
    stosb                           ; ML_SET (rrship.end_given)
    mov ax, (MLS_ANY | 1) << 8 | RRE_PENDH
    stosw                           ; ML_HDR, ML_STATE
    mov al, bl
    mov ah, 0FFh
    stosw                           ; ML_GNODE, ML_GPOI
    mov ah, 0
    stosw                           ; ML_TNODE, ML_TPOI
    mov al, ML_NOLIM
    stosb                           ; ML_LANES
    xor ax, ax
    stosw                           ; ML_PAY
.g0:
    cmp byte [sh_mode], RRMO_SYSTEM ; (JUMP has no FLT frame: its packet
    jne .sv                         ; is the last one's)
    push es
    mov es, [rr_ctx + RRC_SCENE]
    test word [es:RRSX + RRSX_FEV], FEV_E_DEAD
    pop es
    jz .rg
    add word [es:RRST_RUN + RRRN_KILLS], 1
    sbb word [es:RRST_RUN + RRRN_KILLS], 0
.rg:
    test byte [es:RRST_NAV + FNV_FLAGS], RRNVF_STRAND    ; STRANDED (F1,
    jz .rg0                         ; 18.20.1): NAV's arrival found no jump
    cmp byte [sh_res], 0            ; fuel for sale - the run is over
    jne .sv
    mov byte [sh_rend], 3
    cmp byte [es:RRST_NAV + FNV_FSTATE], FNV_ADRIFT ; (F2, 17.8.2) the
    jne .end                        ; roll's DRIFT: ADRIFT
    mov byte [sh_rend], 4
    jmp short .end
.rg0:
    cmp byte [es:RRST_RUN + RRRN_GAL], 0
    je .sv
    cmp bl, [es:RRST_RUN + RRRN_NODE]   ; (BL = RRRN_GAL + 2, from .ck)
    jne .sv
    cmp byte [es:RRST_NAV + FNV_MODE], FNM_AREA ; (18.26.4) at its FINAL
    jne .sv                         ; PLACE, REGULUS - the sphere, POI 0
    cmp byte [es:RRST_NAV + FNV_HERE], RG_REGFIN ; (25.8) - and (25.4) the
    jne .sv                         ; END MISSION done: slot 6 free again
    cmp byte [es:RRST_RUN + RRRN_MLOG + ML_PLAYER * ML_SIZE + ML_SET], 0
    jne .sv
    cmp byte [sh_res], 0            ; (a death first)
    jne .sv
    mov byte [sh_rend], 2           ; REGULUS: the run is WON (G-S13)
.end:
    mov al, RRMO_RESULT
.go:
    call sh_mode_go
    stc
    ret
.sv:
    cmp byte [sh_rsq], 0
    je .x
    dec byte [sh_rsq]
    jnz .x
    call sh_rsave
    cmp byte [sh_rsx], 0
    je .x
    mov al, RRMO_TITLE              ; Esc's: saved, to the title
    jmp short .go
.x:
    clc
    ret

; sh_rsnow - F10 in a screen (REGULUS-SPEC 19.12.2): the RUN saved in place,
; now (no countdown: the screen draws no note); outside a run NO RUN
sh_rsnow:
    call sh_inrun
    jnc sh_rsave
    mov si, sh_s_norun
    jmp sh_nhold

; sh_rsave - THE RUN'S SAVE (18.22), ES = STATE: the ship as it is into the
; block, the slot written (NEW RUN's first: the slot LIVE, its META), the
; answer the NOTE, held
sh_rsave:
    call sh_ship                    ; the ship as it is, into the block
    mov al, RRRQ_SAVE
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_SAVE
    jz .sg                          ; NEW RUN's FIRST save (the launch's, RR_ABI
    and byte [es:RRST_RUN + RRRN_FLAGS], ~RRRNF_SAVE & 0FFh ; 104): the slot
    call sh_mload                   ; written LIVE, its META (a new pilot's on
    or byte [sh_meta + RRMS_MFLAGS], RRMF_TUTOR ; an empty slot) with the
    mov es, [rr_ctx + RRC_STATE]    ; tutorial marked, the class and the
                                    ; background remembered
    mov ax, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS - 1]
    mov [sh_meta + RRMS_LCLASS], ah
    mov al, [es:RRST_RUN + RRRN_BG]
    mov [sh_meta + RRMS_LBG], al
    push ds
    pop es
    mov di, sh_meta
    mov al, RRRQ_NEW
.sg:
    call sh_svrun
    call sh_rsmsg
    jmp sh_nhold                    ; (its answer holds the line too)

SH_DKWAIT   equ 8                   ; flying frames before a run's docked start

; sh_nset - NEW RUN's SET-UP (RR_ABI 104, REGULUS-SPEC 18.22.1), in the run's
; first frame, RRRNF_FRESH: the ship into the block (its reserves and tanks,
; sh_ship), DOCKED at home's first station (sh_dock1), the pilot, bank,
; cargo and arrival's step (sh_nrun3, with the slot's META) - what NEW RUN's
; save did before it, and no write: RRRNF_SAVE stands until the run's first
; save, the launch's, writes the slot. THE FLIGHT IS BEHIND IT (18.22.1):
; FLT and NAV set up before this frame, from no record - so NAV's jump tank
; is made the record's (the class's tank at its CROWNS level, the record's
; fuel - 27.5: EMPTY at the start, RESERVE CAN's 1 - in the block
; and in the segment's start state RRST_RSTART, no tick having moved it),
; and the link's RRSL_REFIT says the record is ahead of FLT: st_dock keeps
; it, LEAVE applies it (the perks' utilities, hull and flares, as a
; station's fit). ES = STATE, kept
sh_nset:
    and byte [es:RRST_RUN + RRRN_FLAGS], ~RRRNF_FRESH & 0FFh
    call sh_ship
    call sh_dock1
    call sh_mload
    call sh_nrun3
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [es:RRST_SCEN + RRSN_PLAYER]    ; (27.5) the capacity: the class's
    and bx, 7                       ; tank at the CROWNS level (the fuel is
    mov al, [nr_jcap + bx]          ; no longer the tank's: a run starts
    RR_JTANK [es:RRST_RUN + RRRN_PERKS + 3] ; EMPTY)
    mov [es:RRST_NAV + FNV_JCAP], al
    mov [es:RRST_RSTART + RRST_NAV + FNV_JCAP], al
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_JFUEL]  ; (sh_nperk's: jstart)
    mov [es:RRST_NAV + FNV_JFUEL], al
    mov [es:RRST_RSTART + RRST_NAV + FNV_JFUEL], al
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_REFIT], 1
    pop es
    ret

; sh_dock1 - NEW RUN starts DOCKED (REGULUS-SPEC 18.22, H-S26; RR_ABI 72): the
; RUN block's DOCK byte the system record's first STATION + 1 (0: none).
; Clobbers AX CX SI ES
sh_dock1:
    mov es, [rr_ctx + RRC_STATE]
    mov cl, [es:RRST_SYS + 3]
    xor ax, ax
    mov si, RRST_SYS + 16 + 5
.f:
    cmp al, cl
    jae .n
    inc ax
    cmp byte [es:si], FK_STATION
    je .s
    add si, 16
    jmp short .f
.n:
    xor ax, ax
.s:
    mov [es:RRST_RUN + RRRN_DOCK], al
    ret

; sh_dockgo - the run's DOCK byte (a station's POI + 1) -> the STATION
; screen on it: the link's RRSL_STN and RRSL_HOLD 2, mode STATION. CF=1
; (nothing asked) when the byte names no station of the system record (the
; file is hostile) or no run is flying. Clobbers AX BX CL ES
sh_dockgo:
    call sh_inrun
    jc .x
    mov al, [es:RRST_RUN + RRRN_DOCK]
    or al, al
    jz .no
    cmp al, [es:RRST_SYS + 3]
    ja .no
    mov bl, al
    xor bh, bh
    mov cl, 4
    shl bx, cl
    cmp byte [es:RRST_SYS + bx + 5], FK_STATION     ; (POI + 1: 16 + 16 POI)
    jne .no
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_STN], al
    mov byte [es:RRSL + RRSL_HOLD], 2
    mov al, RRMO_STATION
    mov ah, RRSV_MODEREQ
    call sh_svc
    clc
    ret
.no:
    stc
.x:
    ret

; sh_nrun3 - NEW RUN's save, before its META is marked (rrship.new_run, 15.10):
; into STATE's RUN block the pilot (run_bg), the pilot's credits, the
; arrival's step (the tutorial when META has not shown it, else the story),
; the pilot's cargo in the class's hold (rrshp_bghold: hold_put's cells) and
; RRRNF_DEBUG when a locked class was taken in debug mode (META, as the save
; loaded it, has not unlocked the class: only debug mode takes one). Every
; input is in STATE or META, none in SHL's bss, so a return door between NEW
; RUN and its save loses nothing (RR_ABI 78). Clobbers AX BX CX SI ES
sh_nrun3:
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [es:RRST_NPIL]
    mov [es:RRST_RUN + RRRN_BG], bl
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [rrshp_bgcr + bx]
    mov [es:RRST_RUN + RRRN_CREDITS], ax
    mov ax, [rrshp_bgcr + bx + 2]
    mov [es:RRST_RUN + RRRN_CREDITS + 2], ax
    mov al, 1                       ; INTRO_TUTOR, or INTRO_STORY once shown
    test byte [sh_meta + RRMS_MFLAGS], RRMF_TUTOR
    jz .i
    inc ax
.i:
    mov [es:RRST_RUN + RRRN_INTRO], al
    mov al, [es:RRST_NPIL]          ; the cargo: (pilot x classes + class)
    mov ah, RRSHP_CLASSES           ; -> its RRSHP_NHC triples' offset
    mul ah                          ; (rrshp_bgix)
    add al, [es:RRST_SCEN + RRSN_PLAYER]
    adc ah, 0
    xchg si, ax
    mov al, [rrshp_bgix + si]
    xor ah, ah
    add ax, rrshp_bghold
    xchg si, ax
    mov cx, RRSHP_NHC
    cld
.c:
    lodsb                           ; db the good (0FFh none), dw its units
    mov bl, al
    lodsw
    cmp bl, 0FFh
    je .n
    xor bh, bh
    shl bx, 1
    mov [es:RRST_RUN + RRRN_HOLD + bx], ax
.n:
    loop .c
    mov al, [es:RRST_SCEN + RRSN_PLAYER]
    call sh_nlocked
    jnc sh_nperk
    or byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_DEBUG
;   (falls into sh_nperk)

; sh_nperk - (15.10.5) NEW RUN's store in its first save (rrship.run_start_terms,
; new_run): run_perks the PERK FLAGS (a bit a pick of STATE's RRST_NPICK,
; three of 4 bits), META's upgrade flags and the tank's run level; the jump
; tank EMPTY (27.5); the STARTER PURSE; the pilot's KIT utility fitted FIRST
; (25.2), then each pick: RESERVE CAN's jump fuel (+ 1 with RESERVE CAN II),
; credits, a UTILITY perk in the first slot still free (SPARE HARDPOINT's
; second counted: sh_nfit), FRIENDS IN PORT's standing.
; ES = STATE, sh_meta the slot's. Clobbers AX BX CX DX SI
sh_nperk:
    mov ax, [es:RRST_NPICK]         ; THE PERK FLAGS
    xor dx, dx
    mov cx, 3
.u:
    push cx
    mov cl, al
    and cl, 15
    jz .u1
    cmp cl, RRSHP_PKN
    ja .u1
    dec cx
    mov bx, 1
    shl bx, cl
    or dx, bx
.u1:
    mov cl, 4
    shr ax, cl
    pop cx
    loop .u
    mov [es:RRST_RUN + RRRN_PERKS], dx
    mov al, [sh_meta + RRMS_STORE + 1]  ; META's upgrade flags, the run's copy
    mov [es:RRST_RUN + RRRN_PUPF], al
    call nr_jtank                   ; the tank's level, and (25.2) the
    mov bl, [es:RRST_NPIL]          ; KIT's levels on top (at most
    xor bh, bh                      ; RRSHP_JRUNMAX: rrship's assert)
    add al, [rrshp_pjt + bx]
    mov [es:RRST_RUN + RRRN_PJTL], al
    mov byte [es:RRST_RUN + RRRN_SHIP + RRSH_JFUEL], RRSHP_JSTART  ; (27.5)
    test byte [sh_meta + RRMS_STORE + 1], RRSHP_UPFPURSE
    jz .p
    add word [es:RRST_RUN + RRRN_CREDITS], RRSHP_PURSE
    adc word [es:RRST_RUN + RRRN_CREDITS + 2], 0
.p:
    mov al, [rrshp_pkit + bx]       ; (25.2, 15.10.5) the KIT first
    shl bx, 1
    mov dx, [rrshp_pkfit + bx]
    call sh_nfit
    mov ax, [es:RRST_NPICK]         ; each pick
    mov cx, 3
.k:
    push ax
    push cx
    and al, 15
    jz .n
    cmp al, RRSHP_PKN
    ja .n
    add al, RRCK_PERKS0 - 1
    call nr_ent
    mov al, [bx + RRCE_OP]
    cmp al, RROP_JFUEL              ; (27.5) RESERVE CAN: its jump fuel in
    jne .cr                         ; the tank, one more with RESERVE CAN II
    mov al, [bx + RRCE_ARG]
    test byte [sh_meta + RRMS_STORE + 1], RRSHP_UPFCAN2
    jz .j
    inc ax
.j:
    add [es:RRST_RUN + RRRN_SHIP + RRSH_JFUEL], al
    jmp short .n
.cr:
    cmp al, RROP_CREDITS
    jne .ut
    mov ax, [bx + RRCE_FIT]         ; (a credits entry's amount)
    add [es:RRST_RUN + RRRN_CREDITS], ax
    adc word [es:RRST_RUN + RRRN_CREDITS + 2], 0
    jmp short .n
.ut:
    cmp al, RROP_UTIL
    jne .st
    mov dx, [bx + RRCE_FIT]         ; the slots that take it: class x 2 + k
    mov al, [bx + RRCE_ARG]
    call sh_nfit
    jmp short .n
.st:
    cmp al, RROP_STAND              ; (15.10.3) FRIENDS IN PORT: the pilot's
    jne .n                          ; faction (none: the HOME's) + arg
    mov ah, [bx + RRCE_ARG]
    mov bl, [es:RRST_NPIL]
    xor bh, bh
    mov al, [rrshp_pfac + bx]
    or al, al
    jnz .sf
    mov bl, [es:RRST_RUN + RRRN_GAL + 1]
    and bx, 31
    mov cl, 3                       ; (CX: the loop's is on the stack)
    shl bx, cl
    mov al, [es:RRST_RUN + RRRN_NODES + 3 + bx]
    and al, 7
.sf:
    mov bl, al
    dec bx
    cmp bl, 6
    jae .n
    mov al, [es:RRST_RUN + RRRN_STAND + bx]
    add al, ah                      ; (clamped at 15: 24.10's MS_REPMAX)
    cmp al, 15
    jle .sw
    mov al, 15
.sw:
    mov [es:RRST_RUN + RRRN_STAND + bx], al
.n:
    pop cx
    pop ax
    push cx
    mov cl, 4
    shr ax, cl
    pop cx
    dec cx
    jz .x
    jmp .k
.x:
    ret

; sh_nfit - (15.10.5) AL = a utility (0: none), DX its fit mask: fitted into
; the run's ship record in the first free slot (sh_nslot; SPARE HARDPOINT's
; second when the PERK FLAGS have it), its hull and flares added. Nothing
; free: nothing. ES = STATE. Clobbers AX BX CX DX SI
sh_nfit:
    push di
    mov cl, [es:RRST_SCEN + RRSN_PLAYER]
    xor ch, ch
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_SPARE], RRPM_SPARE
    jz .a
    inc ch
.a:
    mov di, RRST_RUN + RRRN_SHIP + RRSH_UTIL
    call sh_nslot
    jc .x
    mov bl, al                      ; fitted: its hull and flares
    xor bh, bh
    shl bx, 1
    mov al, [rrshp_uterm + bx]
    xor ah, ah
    add [es:RRST_RUN + RRRN_SHIP + RRSH_HULL], ax
    jnc .h
    mov word [es:RRST_RUN + RRRN_SHIP + RRSH_HULL], 0FFFFh
.h:
    mov al, [rrshp_uterm + bx + 1]
    add [es:RRST_RUN + RRRN_SHIP + RRSH_FLARES], al
    jnc .x
    mov byte [es:RRST_RUN + RRRN_SHIP + RRSH_FLARES], 255
.x:
    pop di
    ret

; sh_nslot - (15.10.5, rrship.util_free) AL = a utility (0: none), DX its
; fit mask (bit class x 2 + k), CL = the class, CH = 1 with SPARE HARDPOINT
; (its second slot takes what the first takes), ES:DI -> the two utility
; bytes: CF=0 written into the first slot free - no stock, nothing there,
; the mask's - or CF=1 none. Keeps AX CX DI. Clobbers BX DX SI
sh_nslot:
    or al, al
    jz .no
    push cx
    shl cl, 1
    shr dx, cl
    pop cx
    or ch, ch
    jz .s
    test dl, 1
    jz .s
    or dl, 2
.s:
    mov bl, cl
    and bx, 7
    shl bx, 1
    xor si, si
.f:
    cmp byte [rrshp_cutil + bx + si], 0
    jne .fn
    push di
    add di, si
    cmp byte [es:di], 0
    jne .fp
    test dl, 1
    jz .fp
    mov [es:di], al
    pop di                          ; (CF=0: the TEST's)
    ret
.fp:
    pop di
.fn:
    shr dl, 1
    inc si
    cmp si, 2
    jb .f
.no:
    stc
    ret

; sh_rsmsg - RRSV_RUN's answer (CF, AX) -> SI -> its words: RUN SAVED, RUN
; SAVED AT EXIT, RUN SAVE FAILED Enn
sh_rsmsg:
    push ds
    pop es
    mov byte [sh_nfail], 0          ; (15.5.1: an ALARM note when it failed)
    mov di, sh_nbuf
    jc .f
    mov si, sh_s_rsaved
    cmp ax, RRSV_DEFER
    jne .c
    mov si, sh_s_rsexit
.c:
    jmp sh_smsg.cp
.f:
    mov byte [sh_nfail], RRSI_NALARM
    mov si, sh_s_noapp              ; no SYSTEM\APPDATA on the volume: said
    cmp ax, FERR_NOENT              ; plainly - it is built, never made on
    je .c                           ; demand (SPEC.md 19.9; 18.22)
    mov si, sh_s_rsfail
    jmp sh_smsg.s                   ; (the text, AL in two digits, the end)

; --- RESULT ------------------------------------------------------------------
sh_result:
    call sh_enter                   ; (ZF=1: the mode's first frame)
    jnz .on
    mov byte [sh_nnavx], 1          ; (18.22.2: the flight's sub-window ends)
    call sh_note0
    mov byte [sh_nbuf], 0           ; (no message yet)
    cmp byte [sh_rend], 0           ; a RUN's end: its own screen (18.22)
    je .fight
    call sh_rrun
    jmp short .on
.fight:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:FS_result]
    or al, al
    jnz .rs
    mov al, [sh_res]
.rs:
    cmp al, 4
    jbe .ri
    xor al, al
.ri:
    mov [sh_rres], al
    ; the fight's time: ticks x 100 / 3641 = seconds
    mov ax, [sh_ftime]
    mov cx, 100
    mul cx
    mov cx, 3641
    div cx
    xor dx, dx
    mov cx, 60
    div cx                          ; AX = minutes, DX = seconds
    push dx
    mov di, sh_s_time + 11
    call sh_2dig
    inc di
    pop ax
    call sh_2dig
    mov si, sh_pg_res
    call sh_popen
.on:
    call sh_rscene                  ; THE VIEW: the ending's scene (18.22.2)
    mov ax, [sh_key]
    cmp al, K_ENTER
    je .back
    cmp al, K_ESC
    jne .k1
.back:
    mov al, RRMO_SETUP
    cmp byte [sh_rend], 0           ; (a run's: the title)
    je .bk
    mov al, RRMO_TITLE
.bk:
    jmp sh_mode_go
.k1:
    cmp ah, S_F9
    jne .x
    xor al, al                      ; (nothing ticks here: no waiting)
    call sh_save
    call sh_smsg
    mov byte [sh_nfail], 0          ; (no note: the line's own)
    jmp sh_pdraw                    ; (the message line's row)
.x:
    ret
; sh_f_msg - the result's message line: sh_nbuf (< 20) centred in 20
; cells, in the row's attribute
sh_f_msg:
    mov si, sh_nbuf
    xor cx, cx
.ln:
    cmp byte [si], 0
    je .lx
    inc si
    inc cx
    jmp short .ln
.lx:
    mov dx, RRSI_NOTEN
    sub dx, cx                      ; DX = the blanks...
    push cx
    mov cx, dx
    shr cx, 1                       ; ...the left's
    sub dx, cx
    mov al, [sh_lat]
    call sh_lsp
    pop cx
    mov si, sh_nbuf
    call sh_lstrn
    mov cx, dx
    jmp sh_lsp

; sh_red - AL = the pages' DANGER slot (15.8.5): TS_BAR3, red - but on CGA
; TS_BAROFF, whose ink is the magenta, so the title plate's BAR3 keeps its
; cyan there and DESTROYED, KILLED and the enemy's still part from yours
sh_red:
    mov al, TS_BAR3
    cmp word [sh_cmap], sh_cmcga
    jne .x
    mov al, TS_BAROFF
.x:
    ret

; sh_f_rhead - a fight's result, large, in its colour (sh_rstr, sh_rcol)
sh_f_rhead:
    mov bl, [sh_rres]
    xor bh, bh
    mov al, [sh_rcol + bx]
    cmp al, TS_BAR3
    jne .k
    call sh_red
.k:
    shl bx, 1
    mov si, [sh_rstr + bx]
    jmp sh_lstr

; sh_f_rrhead - a run's end: KILLED or REGULUS
sh_f_rrhead:
    mov si, sh_s_killed
    call sh_red                     ; (15.8.5: killed red, stranded
    cmp byte [sh_rend], 3           ; yellow, REGULUS the title's ramp)
    jb .r
    mov si, sh_s_strand             ; (F1)
    mov al, TS_BAR1
    je .r
    mov si, sh_s_adrift             ; (F2) ADRIFT: as STRANDED
.r:
    cmp byte [sh_rend], 2
    jne .t
    mov si, sh_s_regul
    mov al, TS_VAL | SHA_RAMP
.t:
    jmp sh_lstr

; sh_rrun - RESULT for a RUN (18.22): the run ENDED - when it is ALIVE, its
; flags (REGULUS if sh_rend says won) and the META award worked out here,
; handed to the spine's RRSV_RUN END with the block - and the file written;
; then KILLED or REGULUS, the run's two summary lines, the save's message
sh_rrun:
    call sh_mload                   ; META as the slot holds it
    mov es, [rr_ctx + RRC_STATE]
    call sh_ship                    ; the ship as it ended, into the block
    call sh_award                   ; (CX = systems, for the summary)
    mov [sh_rsys], cx
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_ALIVE
    jz .sv                          ; (ended already: paid already)
    and byte [es:RRST_RUN + RRRN_FLAGS], ~RRRNF_ALIVE & 0FFh
    cmp byte [sh_rend], 2
    jne .k0
    or byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_REGULUS
.k0:
    cmp byte [sh_rend], 3           ; STRANDED (F1): its own slot state,
    jb .k                           ; paid as a death
    mov al, RRRNF_STRANDED
    je .k1
    mov al, RRRNF_ADRIFT            ; (F2) ADRIFT: as STRANDED
.k1:
    or [es:RRST_RUN + RRRN_FLAGS], al
.k:
    call sh_award                   ; AX = the award (REGULUS's in it now)
    mov bx, RRMS_DEATHS
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_REGULUS
    jz .k2
    mov bx, RRMS_WINS
.k2:
    call sh_pay
    push ds
    pop es
    mov di, sh_meta
    mov al, RRRQ_END
    jmp short .go
.sv:
    mov al, RRRQ_SAVE
.go:
    call sh_svrun
    call sh_rsmsg                   ; (into sh_nbuf: the message line's)
    mov byte [sh_nfail], 0          ; (no note)
    call sh_rlines                  ; the screen
    mov si, sh_pg_rrun
    jmp sh_popen

; sh_ship - ES = STATE: the SHIP RECORD (run_ship, 18.22; rrgal.ship_record)
; from FLT's block, before every RRSV_RUN: set, the flight's class, hull,
; shield, energy, the mounts' rounds, flares and the power routing (19.6:
; H1); and the place (run_place: NAV's HERE and P, RR_ABI 104). Clobbers AX
%if RRSH_ROUTE != RRSH_FLARES + 1
 %error "sh_ship writes the flares and the routing as one word"
%endif
sh_ship:
    mov ah, [es:RRST_SCEN + RRSN_PLAYER]
    cmp byte [es:RRST_RUN + RRRN_SHIP + RRSH_SET], 1
    je .set
    push bx
    mov al, ah                      ; THE FIRST SAVE of a run (RR_ABI 53,
    xor ah, ah                      ; 19.6): its RESERVES are the class's
    shl ax, 1                       ; stock fit's (rrship.stock_reserves;
    shl ax, 1                       ; the mounts and utilities stay 0, the
    xchg bx, ax                     ; stock)
    mov ax, [rrshp_rsv + bx]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_RSV], ax
    mov ax, [rrshp_rsv + bx + 2]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_RSV + 2], ax
    shr bx, 1                       ; ...and its TANKS full (RR_ABI 72:
    mov ax, [rrshp_tank + bx]       ; rrship.ship_fresh)
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_JFUEL], al
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_SFUEL], ah
    shr bx, 1
    mov ah, bl
    pop bx
.set:
    mov al, 1
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_SET], ax
    cmp byte [es:RRST_RUN + RRRN_DOCK], 0   ; DOCKED (F10 at a station,
    jne .pl                         ; 19.12.2): the record is AHEAD of the
                                    ; flight (19.18.6) - only the place
    mov ax, [es:FS_phull]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_HULL], ax
    mov ax, [es:FS_pshield]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_SHIELD], ax
    mov ax, [es:FS_penergy]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_ENERGY], ax
    mov ax, [es:FS_pammo]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_AMMO], ax
    mov al, [es:FS_pflare]
    mov ah, [es:FS_proute]          ; ...and the power routing (19.6, H1)
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_FLARES], ax
.pl:
    cmp byte [es:RRST_NAV + FNV_MODE], FNM_LANE
    je .np                          ; ...and WHERE (RR_ABI 104, 18.22.1):
    mov al, [es:RRST_NAV + FNV_HERE]    ; NAV's HERE and P, CONTINUE's place
    xor ah, ah                      ; (in a LANE: the gate NAV wrote at its
    mov [es:RRST_RUN + RRRN_PLACE], ax  ; entry)
    push ds
    push es
    pop ds
    mov si, RRST_NAV + FNV_P
    mov di, RRST_RUN + RRRN_PLACE + 2
    cld
    movsw
    movsw
    movsw
    pop ds
.np:
    test byte [es:RRST_NAV + FNV_FLAGS], RRNVF_FUEL  ; ...and the TANKS (F1:
    jz .r                           ; NAV's block, a run's flight)
    mov ax, [es:RRST_NAV + FNV_JFUEL]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_JFUEL], al
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_SFUEL], ah
.r:
    jmp rd_reprieve                 ; (a REPRIEVE spent: its slot EMPTY)

; sh_award - ES = STATE: AX = the merit the run's end pays (rrgal.meta_award:
; RRMT_SYS a system visited, _JUMP a lane, _KILL a kill, _WIN REGULUS;
; saturating), CX = the systems visited (run_visited's bits). Clobbers BX DX
; DI
sh_award:
    mov ax, [es:RRST_RUN + RRRN_VISITED]
    mov dx, [es:RRST_RUN + RRRN_VISITED + 2]
    xor cx, cx
    mov bx, 32
.b:
    shr dx, 1
    rcr ax, 1
    adc cx, 0
    dec bx
    jnz .b
    mov al, RRMT_SYS                ; (RRMT_SYS x 32 systems fits a word:
    mul cl                          ; a byte's multiply, BX the high word 0 -
    xchg ax, di                     ; the CROWNS balance pass 1 paid
    xor bx, bx                      ; RRMT_WIN's word with these two bytes)
    mov ax, [es:RRST_RUN + RRRN_JUMPS]
    mov dx, RRMT_JUMP
    mul dx
    add di, ax
    adc bx, dx
    mov ax, [es:RRST_RUN + RRRN_KILLS]
    mov dx, RRMT_KILL
    mul dx
    add di, ax
    adc bx, dx
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_REGULUS
    jz .w
    add di, RRMT_WIN
    adc bx, 0
.w:
    xchg ax, di
    or bx, bx
    jnz .s
    call sh_efx                     ; (19.7.1) the EFFECTS came too:
    jnc .m                          ; x RRMT_EFX / 100 (KEEPSAKE's
    mov dx, RRMT_EFX                ; RRSHP_EFXK, 15.10.3), rounded down
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_KEEP], RRPM_KEEP
    jz .e
    mov dl, RRSHP_EFXK
.e:
    call .pct
    jc .x                           ; (saturated: no more)
.m:
    mov dx, 100                     ; (15.10.4) MEMORIAL FUND, any ending:
    test byte [es:RRST_RUN + RRRN_PUPF], RRPU_MEM1 | RRPU_MEM2
    jz .x                           ; x RRSHP_MEM1 or (II) RRSHP_MEM2 / 100
    mov dl, RRSHP_MEM1
    test byte [es:RRST_RUN + RRRN_PUPF], RRPU_MEM2
    jz .pct
    mov dl, RRSHP_MEM2
.pct:                               ; AX x DX / 100; past a word: 0FFFFh,
    mul dx                          ; CF=1
    cmp dx, 100
    jae .s
    mov bx, 100
    div bx
    clc
    ret
.s:
    mov ax, 0FFFFh
    stc
.x:
    ret

; sh_efx - ES = STATE: CF set when the run reached REGULUS with the
; background's EFFECTS still in a hold cell (rrgal.efx_bonus). Keeps all
sh_efx:
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_REGULUS
    jz .x                           ; (CF clear)
    push cx
    push di
    mov di, RRST_RUN + RRRN_HOLD
    mov cx, 32
.l:
    cmp byte [es:di], RRSHP_IEFX
    stc
    je .p
    inc di
    inc di
    loop .l
    clc
.p:
    pop di
    pop cx
.x:
    ret

; sh_rlines - the RESULT's two summary lines (rrgal.result_lines)
; into sh_rl1 and sh_rl2 - GALAXY 2A17  SYSTEMS 3  JUMPS 2 / KILLS 1  TIME
; 4:12  MERIT +35 - the time the run's clock at 36.41 ticks a second
; (capped at 2166 x 65536 ticks, about 1,083 hours: the minutes stay a word)
sh_rlines:
    push es
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    mov [sh_rgs], ax
    mov ax, [es:RRST_RUN + RRRN_JUMPS]
    mov [sh_rjm], ax
    mov ax, [es:RRST_RUN + RRRN_KILLS]
    mov [sh_rki], ax
    mov ax, [es:RRST_RUN + RRRN_CLOCK]
    mov dx, [es:RRST_RUN + RRRN_CLOCK + 2]
    push ds
    pop es
    cmp dx, 2166
    jb .t
    mov dx, 2166
    xor ax, ax
.t:
    mov bx, 3641                    ; seconds = clock x 100 / 3641, as
    div bx                          ; q x 100 + r x 100 / 3641
    push ax
    mov ax, dx
    mov cx, 100
    mul cx
    div bx
    mov cx, ax
    pop ax
    mov bx, 100
    mul bx
    add ax, cx
    adc dx, 0
    mov bx, 60
    div bx
    mov [sh_rmin], ax
    mov [sh_rsec], dx
    mov di, sh_rl1
    mov si, sh_s_gal
    mov cx, 7
    rep movsb
    mov dx, [sh_rgs]
    call sh_hex4
    mov si, sh_s_sys2
    call sh_cpy
    mov ax, [sh_rsys]
    call sh_dec
    mov si, sh_s_jumps
    call sh_cpy
    mov ax, [sh_rjm]
    call sh_dec
    mov byte [di], 0
    mov di, sh_rl2
    mov si, sh_s_kills
    call sh_cpy
    mov ax, [sh_rki]
    call sh_dec
    mov si, sh_s_rtime
    call sh_cpy
    mov ax, [sh_rmin]
    call sh_dec
    mov al, ':'
    stosb
    mov ax, [sh_rsec]
    call sh_2dig
    mov si, sh_s_crowns
    call sh_cpy
    mov ax, [sh_meta + RRMS_LAST]
    call sh_dec
    mov es, [rr_ctx + RRC_STATE]
    call sh_efx                     ; (19.7.1) the EFFECTS bonus: ' +20%'
    mov si, sh_s_efx                ; (15.10.3: KEEPSAKE's ' +40%')
    jnc .e0
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_KEEP], RRPM_KEEP
    jz .e1
    mov si, sh_s_efxk
.e1:
    push ds
    pop es
    call sh_cpy
.e0:
    push ds
    pop es
.e:
    mov byte [di], 0
    cmp byte [sh_rend], 3           ; STRANDED (F1): the first line says
    jb .x                           ; where - NO JUMP FUEL AT <node>  JUMPS n
    mov di, sh_rl1                  ; (rrgal.result_lines)
    je .st
    mov si, sh_s_lost               ; (F2) ADRIFT: LOST IN SUBSPACE  JUMPS n
    call sh_cpy
    jmp short .jm
.st:
    mov si, sh_s_nojf
    call sh_cpy
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [es:RRST_RUN + RRRN_NODE]
    xor bh, bh
    mov cl, 3
    shl bx, cl
    lea si, [RRST_RUN + RRRN_NAMES + bx]
    push ds
    push es
    pop ds
    push cs
    pop es
    call sh_nm8
    pop ds
.jm:
    mov si, sh_s_jumps
    call sh_cpy
    mov ax, [sh_rjm]
    call sh_dec
    mov byte [di], 0
.x:                                 ; (23.18.8) THE PILOTS MET this run and
    mov es, [rr_ctx + RRC_STATE]    ; not known at its start - a meeting
    mov bl, [es:RRST_RUN + RRRN_PKNOWN] ; card's bits, 1..5 - in sh_rl3:
    not bl                          ; PILOT MET: ODA, PILOTS MET: ODA MOREL,
    and bl, [es:RRST_RUN + RRRN_PMEET]  ; else nothing (rrgal.result_pilots)
    and bl, 3Eh
    push ds
    pop es
    mov di, sh_rl3
    jz .z
    mov si, sh_s_bnew + 4           ; ('PILOT')
    call sh_cpy
    lea ax, [bx - 1]
    test al, bl                     ; (two bits or more: PILOTS)
    jz .p1
    mov al, 'S'
    stosb
.p1:
    mov si, sh_s_pmet
    call sh_cpy
    mov si, sh_pilot
.p:
    shr bl, 1                       ; (card 0 first: its bit clear)
    jnc .pn
    mov al, ' '
    stosb
    push si
    call sh_cpy
    pop si
.pn:
    add si, SH_PILOTB
    or bl, bl
    jnz .p
.z:
    mov byte [di], 0
    pop es
    ret

; --- DEMO --------------------------------------------------------------------
sh_demo:
    call sh_enter                   ; (ZF=1: the mode's first frame)
    jnz .on
    mov si, sh_s_demo
    call sh_note
.on:
    cmp word [sh_key], 0
    jne .t
    cmp byte [sh_ddone], 0
    je .x
    mov ax, [sh_now]
    sub ax, [sh_dtend]
    cmp ax, SH_DEMOEND
    jb .x
.t:
    mov al, RRMO_TITLE
    jmp sh_mode_go
.x:
    ret

; sh_demo_go - the attract demo: the recording checked, its start state into
; STATE (RRST_RSTART, RRSNF_LOAD), its stream ready for sh_tick
sh_demo_go:
    mov ax, [sh_now]
    mov [sh_idle], ax               ; (refused: try again in 20 s)
    cmp byte [sh_dfp], 0            ; THE RECORDING IS KEPT PACKED (19.11.6):
    je .up                          ; unpacked into the black box's buffer -
    mov ah, RRSV_FLUSH              ; whose kept save (kern_mega's F9, 15.4.1)
    call sh_svc
    jc .x                           ; is written first: the return door, the
.up:                                ; demo 20 s on
    push ds
    pop es
    mov si, sh_rrc                  ; (15.3, 2026-12-14) the TWO demos in
    mov cx, RRDEMO_PACKED           ; turn: each start the other one
    xor byte [sh_dalt], 1
    jnz .d1
    mov si, sh_rrc2
    mov cx, RRDEMO2_PACKED
.d1:
    mov di, sh_sbuf
    mov ah, RRSV_UNLZB
    call sh_svc
    cmp word [sh_sbuf], 'RR'
    jne .x
    cmp word [sh_sbuf + 2], 'C1'
    jne .x
    cmp word [sh_sbuf + 6], FSIM_VER
    jne .x
    cmp word [sh_sbuf + 12], FSIM_START ; (.RRC format 2: both blocks)
    jne .x
    mov es, [rr_ctx + RRC_STATE]
    mov si, sh_sbuf + 32
    mov di, RRST_RSTART
    mov cx, FSIM_START
    cld
    rep movsb
    add si, [sh_sbuf + 26]          ; (past a system record: 17.14)
    or byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_LOAD
    mov byte [es:RRST_SCEN + RRSN_AREA], FA_DEFAULT ; (the area is cosmetic)
    mov [sh_dp], si
    add si, [sh_sbuf + 22]
    mov [sh_dlim], si
    xor ax, ax
    mov [sh_dh], al
    mov [sh_ddone], al
    mov al, RRMO_DEMO
    jmp sh_mode_go
.x:
    ret

; --- OPTIONS (REGULUS-SPEC 15.7): the title's second page --------------------
; O on the title. The options, a line each with its F key: Up and Down the
; line, Left, Right or Enter its value, an option's F key the same here as in
; flight; Esc the title again. The view shows the gunship over a planet, so
; the interlace is seen as it is set.
sh_config:
    call sh_enter                   ; (ZF=1: the mode's first frame)
    jnz .on
    call sh_note0
    mov si, sh_pg_opts
    call sh_popen
    jmp short .sc
.on:
    mov ax, [sh_key]
    or ax, ax
    jz .sc
    cmp al, K_ESC
    jne .k1
.back:                              ; (nr_leave's way out too: CF kept)
    mov word [sh_ent], 0            ; the title, drawn whole
    mov ax, [sh_now]
    mov [sh_idle], ax
    ret
.k1:
    call sh_fkey
    jc .rd
    mov al, [sh_orow]
    cmp ah, S_UP
    jne .dn
    dec al
    jns .row
    mov al, SH_NOPT - 1
    jmp short .row
.dn:
    cmp ah, S_DOWN
    jne .ch
    inc ax
    cmp al, SH_NOPT
    jb .row
    xor al, al
.row:
    mov [sh_orow], al
    jmp short .rd
.ch:
    cmp ah, S_LEFT
    je .t
    cmp ah, S_RIGHT
    je .t
    cmp al, K_ENTER
    jne .sc
.t:
    mov al, SH_OSZ
    mul byte [sh_orow]
    add ax, sh_otab
    xchg si, ax
    call sh_otog
.rd:
    call sh_pdraw
.sc:
    mov al, RRMDL_GUNSHIP
    call sh_scene
    mov es, [rr_ctx + RRC_SCENE]    ; ...with a planet behind it, as the
    mov si, sh_cfgbd                ; areas' (12.6), interlaced or not
    mov di, RRSC_BD
    mov cx, SH_BDN
    cld
    rep movsb
    push es
    mov si, sh_otab                 ; (the first option is the interlace)
    call sh_oget
    pop es
    or al, al
    jz .x
    or byte [es:RRSC_FLAGS], RRSF_ILACE
.x:
    ret

; sh_f_opt - an option's row: "F1 BACKDROP INTERLACE  < ON  >" - its F key
; (or none), its label, its value (sh_otab's row SHR_I)
sh_f_opt:
    mov al, SH_OSZ
    mul byte [bx + SHR_I]
    add ax, sh_otab
    xchg si, ax
    push si
    mov al, SH_CK
    call sh_ac
    mov cl, [si + 1]                ; its F key and a blank, or three blanks
    mov si, sh_s_3sp
    or cl, cl
    jz .nk
    sub cl, S_F1 - '1'
    mov byte [sh_tbuf], 'F'
    mov [sh_tbuf + 1], cl
    mov byte [sh_tbuf + 2], ' '
    mov si, sh_tbuf
.nk:
    mov cx, 3
    call sh_lstrn
    pop si
    push si
    mov si, [si + 2]
    mov cx, SH_OLAB
    mov al, SH_CL
    call sh_ac
    call sh_lstrn
    call sh_lopen
    pop si
    call sh_oval                    ; SI -> its value's three characters
    mov cx, 3
    mov al, SH_CV
    call sh_ac
    call sh_lstrn
    jmp sh_lclose

; sh_fkey - AX = a key: an option's F key toggles that option and says so on
; the NOTE ("INTERLACE ON"). CF=1 it was one
sh_fkey:
    or al, al
    jnz .no
    or ah, ah
    jz .no
    mov si, sh_otab
    mov cx, SH_NOPT
.l:
    cmp ah, [si + 1]
    je .t
    add si, SH_OSZ
    loop .l
.no:
    clc
    ret
.t:
    call sh_otog
    push ds
    pop es
    mov di, sh_nbuf
    push si
    mov si, [si + 4]
    call sh_cpy
    pop si
    call sh_oval                    ; SI -> its value's three characters
    push ds
    pop es
    movsw
    movsb
    mov byte [di], 0
    mov si, sh_nbuf
    call sh_note
    stc
    ret

; sh_oget - SI -> an option's row -> AL = its value, out of the spine's
; record read in place (RRC_SDS: RR_OPT_OFF). Clobbers ES
sh_oget:
    push bx
    mov es, [rr_ctx + RRC_SDS]
    mov bl, [si]
    xor bh, bh
    mov al, [es:RR_OPT_OFF + bx]
    pop bx
    ret
; sh_otog - SI -> an option's row: its value flipped, through the spine
sh_otog:
    call sh_oget
    xor al, 1
    mov bl, [si]
    xor bh, bh
    mov ah, RRSV_OPTSET
    call sh_svc
    ret
; sh_oval - SI -> an option's row -> DX -> its value's three characters
sh_oval:
    call sh_oget
    mov si, [si + 6]
    or al, al
    jz .x
    add si, 3
.x:
    ret

; --- NEW RUN (REGULUS-SPEC 15.10): rrshlnr.inc; the run, the words ----------
SHN_SHIP    equ 1                   ; (a SHIPS topic kind - 1: 1 a class,
SHN_PILOT   equ 2                   ; 2 a pilot)
SHN_TMAX    equ 36                  ; a title's or sub's characters (rrtext.py)
SHN_LMAX    equ 60                  ; a line's (the wide form's 58, and a NUL)

; sh_ngo - THE RUN (18.17, H-S10): as SYS (18.10) with RRSNF_RUN and the
; class chosen; the pilot kept for NEW RUN's save (sh_flight) in STATE's
; RRST_NPIL, which outlives a return door (RR_ABI 78). CF=1
sh_ngo:
    mov byte [sh_ngen], 1           ; GENERATING... on the foot bar
    call sh_pdraw
    mov byte [sh_cfg], 0
    call sh_scen0
    mov al, [sh_ncls]
    mov [es:RRST_SCEN + RRSN_PLAYER], al
    mov al, [sh_npil]               ; (the pilot in STATE: a return door
    mov [es:RRST_NPIL], al          ; before the save INITs SHL - RR_ABI 78)
    ror al, 1                       ; 1-5, the run's CARD rotated into bits
    ror al, 1                       ; 6, 7, 0 (rrship.run_known): NAV's
    mov ah, [sh_meta + RRMS_BGUNL]  ; rg_newrun copies them to the block's
    and ah, 3Eh                     ; RRRN_PKNOWN, the roll's key, so the
    or al, ah                       ; card's END MISSION is the one rolled
    mov [es:RRST_NMET], al
    mov al, [sh_npk + 1]            ; (15.10.2) and the perks picked: 4 bits
    mov cl, 4                       ; each, the first lowest
    shl al, cl
    or al, [sh_npk]
    mov ah, [sh_npk + 2]
    mov [es:RRST_NPICK], ax
    mov byte [sh_dkq], SH_DKWAIT    ; (and then docked; no save until the
    mov ax, [sh_rseed]              ; launch's - RR_ABI 104, 18.22.1)
    mov dl, RRSNF_SET | RRSNF_NEW | RRSNF_SYS | RRSNF_RUN
    call sh_runset
    stc
    ret

; sh_nlocked - AL = a class: CF=1 when the slot's META has not unlocked it.
; Keeps every register
sh_nlocked:
    push bx
    push cx
    mov cl, al
    mov bx, [sh_meta + RRMS_UNLOCKED]
    shr bx, cl
    shr bx, 1
    cmc
    pop cx
    pop bx
    ret

; sh_nrprep - AH = a kind of the SHIPS topic (SHN_SHIP + 1: a class, SHN_PILOT
; + 1: a pilot), AL = its id: the entry copied out of MODELS' topic window
; into sh_nrt (the title), sh_nrs (the sub) and sh_nrl (its first RRK_NRL
; lines in the NARROW form, rrnewrun's) - all empty when the window holds no
; SHIPS (the store could not read it: the page goes without its words).
; CF=0. Clobbers everything but DS
sh_nrprep:
    push ax
    push ds
    pop es
    mov di, sh_nrt
    mov cx, (SHN_TMAX + 1) * 2 + SHN_LMAX * RRK_NRL
    xor al, al
    cld
    rep stosb
    mov al, RRK_SHIPS
    xor dl, dl
    mov ah, RRSV_TOPIC              ; (a copy out of the store if need be)
    call sh_svc
    pop ax
    jc .x0
    mov es, [rr_ctx + RRC_MODELS]
    mov si, RRK_WIN + RRK_HEAD
    mov cl, [es:RRK_WIN + 6]
    xor ch, ch
    jcxz .x0
.f:
    cmp [es:si], ah
    jne .fn
    cmp [es:si + 1], al
    je .got
.fn:
    add si, 4
    loop .f
.x0:
    jmp .x
.got:
    mov si, [es:si + 2]
    add si, RRK_WIN + 2             ; (past pic and picid)
    mov di, sh_nrt
    call sh_ncpz
    mov di, sh_nrs
    call sh_ncpz
    mov cl, [es:si]                 ; the paragraphs
    inc si
    xor ch, ch
    mov di, sh_nrl
    mov byte [sh_nrn], 0
.para:
    jcxz .x
    push cx
    mov bx, si                      ; BX = its text...
.z:
    cmp byte [es:si], 0
    je .ze
    inc si
    jmp short .z
.ze:
    inc si                          ; SI -> the narrow list
    mov cl, [es:si]                 ; CL = its lines
    inc si
    xor ch, ch
.ln:
    jcxz .pe
    cmp byte [sh_nrn], RRK_NRL
    jae .ls
    push cx
    mov cl, [es:si]                 ; a line: the next CL characters
    push si
    mov si, bx
    push di
.c:
    jcxz .ce
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    dec cx
    jmp short .c
.ce:
    mov byte [di], 0
    pop di
    add di, SHN_LMAX
    inc byte [sh_nrn]
    cmp byte [es:si], ' '           ; (the break's space)
    jne .cb
    inc si
.cb:
    mov bx, si
    pop si
    pop cx
.ls:
    inc si
    dec cx
    jmp short .ln
.pe:
    mov al, [es:si]                 ; past the paragraph's wide list
    xor ah, ah
    add si, ax
    inc si
.pw:
    pop cx
    dec cx
    jmp short .para
.x:
    clc
    ret

; sh_ncpz - ES:SI -> a NUL-ended string: copied to DS:DI (at most
; SHN_TMAX), SI past its NUL
sh_ncpz:
    mov cx, SHN_TMAX
.l:
    mov al, [es:si]
    inc si
    or al, al
    jz .e
    jcxz .l
    mov [di], al
    inc di
    dec cx
    jmp short .l
.e:
    mov byte [di], 0
    ret

; sh_dec - AX in decimal at ES:DI, no leading zero. Clobbers AX BX CX DX
sh_dec:
    xor cx, cx
    mov bx, 10
.d:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    xor dx, dx
    div bx
    push dx
    inc cx
    or ax, ax
    jnz .d
.o:
    pop ax
    add al, '0'
    stosb
    loop .o
    ret

; sh_cont - CONTINUE on the title (18.22, 19.7) - the record's run into STATE
; (RRSV_RUN's CONT), GENERATING... over the fact, and the flight asked for
; as NEW RUN's with RRSNF_CONT: NAV makes the galaxy and the node's system
sh_cont:
    mov byte [sh_dkq], SH_DKWAIT    ; (docked when it was saved docked)
    mov al, RRRQ_CONT
    call sh_svrun
    jc .x
    push ax
    mov byte [sh_tgen], 1           ; GENERATING... over the hint
    call sh_pdraw
    call sh_scen0
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS] ; the saved ship's class
    cmp byte [es:RRST_RUN + RRRN_SHIP + RRSH_SET], 1 ; (rrgal.ship_class:
    jne .c0                         ; a SET record's class under the count,
    cmp al, FS_NPSHIP               ; else SETUP's YOU row; FLT applies the
    jae .c0                         ; rest, fl_shipin)
    mov [es:RRST_SCEN + RRSN_PLAYER], al
.c0:
    pop ax
    mov dl, RRSNF_SET | RRSNF_NEW | RRSNF_SYS | RRSNF_RUN | RRSNF_CONT
    jmp short sh_runset
.x:
    ret

; sh_rungo - NEW RUN's and CONTINUE's way into the flight (18.17, 18.22):
; slot M2 EMPTIED first, then SYSTEM asked for - so the mode change LOADS
; NAV and its INIT makes the galaxy and the node's system (nv_reinit) BEFORE
; the cockpit's first draw (rr_setmode: the loads, then rr_video), with the
; page and its GENERATING... still on the glass. A NAV left in M2 by an
; earlier flight would make them in its first TICK instead, over an empty
; cockpit. Both requests are queued, in order (rr_requests)
; sh_runset - ES = STATE: the scenario's system seed AX and flags DL, FLT's
; area EMPTY; then sh_rungo
sh_runset:
    mov [es:RRST_SCEN + RRSN_SYSSEED], ax
    mov [es:RRST_SCEN + RRSN_FLAGS], dl
    mov byte [es:RRST_SCEN + RRSN_AREA], 0
sh_rungo:
    mov al, RRQ_UNLOAD | RRS_M2
    mov ah, RRSV_MODREQ
    call sh_svc
    mov al, RRMO_SYSTEM
sh_mode_go:                         ; AL = a mode: asked for, carried out at
    mov ah, RRSV_MODEREQ            ; the frame's end
; sh_svc - AH = a service: RR_SVC's call, once (size pass; NAV's nv_svc).
; sh_svrun - RRSV_RUN, AL = its request. DS = ours. The input's RRSV_KEY
; (sh_skeys, sh_keys: a frame's) keeps the macro
sh_svc:
    ; STKBALANCE-OK: RRSV's entry returns with RETF 2, which drops the DS pushed for it (RR_SVC's shape)
    push word [rr_ctx + RRC_SDS]
    call far [rr_ctx + RRC_SVC]
    ret
sh_svrun:
    mov ah, RRSV_RUN
    jmp short sh_svc

; =============================================================================
; the note (the cockpit's message slot, VID's: REGULUS-SPEC 15.5)
; =============================================================================
sh_note0:                           ; no note
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSI + RRSI_NOTE], 0
    mov byte [es:RRSL + RRSL_NHOLD], 0
    ret
sh_nhold:                           ; a run's save note (SI): shown, and the
    call sh_note                    ; message line HELD for its time - NAV's
    mov byte [es:RRSL + RRSL_NHOLD], 1  ; hail or selection would replace it
    ret                             ; (the link's RRSL_NHOLD, 18.22)
sh_note:                            ; SI -> a NUL-ended text (< 20): shown
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_NHOLD], 0
    mov di, RRSI + RRSI_NOTET
    mov cx, RRSI_NOTEN - 1
.c:
    lodsb
    or al, al
    jz .z
    stosb
    loop .c
.z:
    inc cx
    xor al, al
    rep stosb
    mov al, [sh_nser]               ; SHL's serials are 1..7Fh: NAV's (the
    inc ax                          ; message line, 17.6) have bit 7, and
    and al, 3Fh                     ; sh_notet expires only SHL's own; bit 6
    jnz .s                          ; (15.5.1) an ALARM - sh_smsg's or
    inc ax                          ; sh_rsmsg's failure (sh_nfail
.s:                                 ; RRSI_NALARM), taken: the next is plain
    or al, [sh_nfail]
    mov byte [sh_nfail], 0
    mov [sh_nser], al
    mov [es:RRSI + RRSI_NOTE], al
    mov ax, [sh_now]
    mov [sh_ntick], ax
    ret
sh_notet:                           ; a note's time is up: the line's hold
    mov es, [rr_ctx + RRC_SCENE]    ; ends (18.22) and SHL's own note goes
    mov ax, [sh_now]
    sub ax, [sh_ntick]
    cmp ax, SH_NOTET
    jb .x
    mov byte [es:RRSL + RRSL_NHOLD], 0
    mov al, [es:RRSI + RRSI_NOTE]
    or al, al
    je .x
    cmp al, [sh_nser]
    jne .x
    mov byte [es:RRSI + RRSI_NOTE], 0
.x:
    ret

; =============================================================================
; THE BLACK BOX'S SAVE (REGULUS-SPEC 15.4): FLT's ring, its segment's start
; state and checkpoints -> an .RRC in sh_sbuf -> FLIGHTnn.RRC
; =============================================================================

; sh_ckready - CF=0 when every checkpoint the ring has passed is worked out,
; or the ring is FULL (nothing more will be: sh_save truncates such a ring)
sh_ckready:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jnz .y
    mov ax, [es:RRST_REC + RRSR_TICKS]
    mov al, ah
    xor ah, ah
    cmp [es:RRST_REC + RRSR_NCK], ax    ; (CF=1: below, not yet)
.y:                                 ; (the TEST's CF=0)
    ret

; sh_save - AL = 1: may answer SV_PEND (a checkpoint still being worked out,
; ask again next frame); 0: truncate to the last checkpoint instead. Out AX =
; nn (saved), SV_DEFER + nn (kept for the exit), or SV_*
sh_save:
    mov [sh_swait], al
    cmp byte [sh_dfp], 0            ; (15.4.1) kern_mega: an F9 kept for the
    je .go                          ; exit waits in sh_sbuf - THE RETURN DOOR
    mov ah, RRSV_FLUSH              ; writes it first, and this one is asked
    call sh_svc                     ; again after it (sh_init: the names
    jnc .go                         ; looked at again where reads are legal)
    mov ax, SV_PEND
    ret
.go:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_REC + RRSR_TICKS]
    mov [sh_T], ax
    mov byte [sh_fck], 0            ; the final CRC: the block's own
    or ax, ax
    jz .none
    test byte [es:RRST_REC + RRSR_FLAGS], RRSRF_LOST
    jnz .none                       ; (a second lane: its head record is gone)
    test byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jnz .trunc                      ; FULL: the recording stopped and the sim
    call sh_ckready                 ; ran on, so the block is past the last
    jnc .all                        ; record - its CRC is no final one
    cmp byte [sh_swait], 0
    je .trunc
    mov ax, SV_PEND
    ret
.trunc:                             ; up to the last checkpoint: its CRC is
    mov ax, [es:RRST_REC + RRSR_NCK] ; the final one
    or ax, ax
    jz .none
    mov ah, al
    xor al, al
    mov [sh_T], ax
    mov byte [sh_fck], 1
    jmp short .all
.none:
    mov ax, SV_NONE
    ret
.all:
    ; the start state, from STATE
    push ds
    pop es
    mov di, sh_sbuf + 32
    mov si, RRST_RSTART
    mov cx, FSIM_START              ; (both blocks: .RRC format 2, 17.14)
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    cld
    rep movsb
    pop ds
    ; THE SYSTEM RECORD after it (17.14, Wave N6): a SYSTEM flight's - the
    ; block's FSF_SYS; its head's enemy is written 0FFh - its 16 + 24 POIs
    ; + 8 zones + 16 tables bytes. (Not the ring's enemy byte: FLT keeps
    ; SETUP's enemy choice there, so the 0FFh this tested never came and
    ; no F9 wrote a system record until 2026-12-06)
    ; A RUN'S LANE (18.20): a segment that holds a lane's entry began in
    ; the system LEFT - NAV's copy of it, run_stage (RRLN_HDR 1)
    mov word [sh_ylen], 0
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:FS_flags], FSF_SYS
    jz .ny
    mov si, RRST_SYS
    cmp word [es:RRST_RUN + RRRN_MAGIC], 'RN'
    jne .hs
    cmp byte [es:RRST_RUN + RRRN_LANE + RRLN_HDR], 1
    jne .hs
    mov si, RRST_RUN + RRRN_STAGE
.hs:
    cmp word [es:si], 'RS'
    jne .ny
    call sh_sylen
    mov [sh_ylen], cx
    push ds
    pop es
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    rep movsb
    pop ds
.ny:
    push ds
    pop es
    ; the stream: the ring's records, cut at every 256th tick, a checkpoint
    ; after each (rrsim.py record())
    mov word [sh_done], 0
    mov word [sh_rp], RRST_REC + RRSR_DATA
.rec:
    mov ax, [sh_done]
    cmp ax, [sh_T]
    jae .sd
    mov es, [rr_ctx + RRC_STATE]
    mov si, [sh_rp]
    mov al, [es:si]
    mov [sh_hold], al
    mov ax, [es:si + 1]
    mov [sh_inw], ax
    add word [sh_rp], 3
    push ds
    pop es
    cmp byte [sh_hold], 0           ; hold 0: NAV's EVENT (17.14, the map's
    jne .piece                      ; selection): (db 0, id, 1, its byte),
    mov ax, [sh_inw]                ; before the tick it precedes
    test al, 80h                    ; EVT_LANE (18.20): (80h | length) |
    jnz .ln                         ; node << 8 -> (0, 3, 2, node, length)
    cmp al, FEVT_PSTAT              ; EVT_PSTAT (RR_ABI 38): FLT's (0, 6) and
    je .pst                         ; 24 records of two bytes
    cmp al, FEVT_REFIT              ; EVT_REFIT (RR_ABI 72): STN's (0, 10) and
    je .rft                         ; 6 records of two bytes
    cmp al, FEVT_RELOAD             ; EVT_RELOAD (RR_SIMVER 30): (0, 11 | a)
    je .rl                          ; and (0, b | c) -> (0, 11, 3, a, b, c)
    cmp al, FEVT_PODBACK            ; EVT_PODBACK (RR_SIMVER 45): (0, 15 | t),
    je .pb                          ; (0, seed), (0, src) -> (0, 15, 4, ...)
    cmp al, FEVT_HURT               ; EVT_HURT (RR_SIMVER 55): (0, 16 |
    je .hu                          ; kind), (0, amount) -> (0, 16, 2, ...)
    cmp al, FEVT_SYSREC             ; EVT_SYSREC: the system arrived in, in
    jne .ev                         ; parts (sh_sysrec)
    call sh_sysrec
    jmp short .rec
.pb:                                ; -> (0, 15, 4, tloot, tseed, tsrc)
    mov al, 4
    call .rl1
    mov cx, 2
    call .cn
.pb1:
    mov cx, 1
    call .cn
    jmp .rec
.hu:                                ; -> (0, 16, 2, kind, amount)
    mov al, 2
    call .rl1
    jmp short .pb1
.cn:                                ; the next record's CX bytes after its
    mov si, [sh_rp]                 ; hold byte (a 0), and past it
    add word [sh_rp], 3
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    inc si
    rep movsb
    pop ds
    ret
.rl1:                               ; (0, the event, AL bytes, AH)
    push ax
    xor al, al
    stosb
    mov al, [sh_inw]
    stosb
    pop ax
    stosw
    ret
.rl:                                ; (sh_inw's low byte IS the event)
    mov al, 3
    call .rl1
    mov cx, 2
    call .cn
    jmp .rec
.rft:                               ; -> (0, 12, 12, the values: RR_SIMVER
    mov ah, FEVT_REFIT                  ; 35 added the tanks)
    mov cx, 6
    jmp short .pw0
.pst:                               ; -> (0, 6, 48, the block)
    mov ah, FEVT_PSTAT
    mov cx, FSS_SIZE / 2
.pw0:
    xor al, al
    stosw
    mov al, cl
    shl al, 1
    stosb
    mov si, [sh_rp]
    mov ax, cx
    add ax, cx
    add ax, cx
    add [sh_rp], ax
    push ds
    mov ds, [rr_ctx + RRC_STATE]
.pw:
    inc si                          ; (past each record's hold byte)
    movsw
    loop .pw
    pop ds
    jmp .rec
.ln:                                ; (AX = sh_inw: 80h | length, the node)
    xchg al, ah
    and ah, 7Fh
    push ax
    mov ax, FEVT_LANE << 8
    stosw
    mov al, 2
    stosb
    pop ax
    stosw                           ; the node, the length
    jmp .rec
.ev:                                ; (0, the event, 1, its byte: AH)
    mov al, 1
    call .rl1
    jmp .rec
.piece:
    cmp byte [sh_hold], 0
    je .rec
    mov ax, [sh_done]
    cmp ax, [sh_T]
    jae .sd
    mov cx, [sh_T]
    sub cx, ax                      ; CX = ticks left to write
    mov bx, 256
    sub bl, al                      ; (AL = done & 255; BX = 256 - it)
    sbb bh, 0
    cmp cx, bx
    jbe .c1
    mov cx, bx
.c1:
    mov bl, [sh_hold]
    xor bh, bh
    cmp cx, bx
    jbe .c2
    mov cx, bx
.c2:
    mov al, cl                      ; a record: hold, input
    stosb
    mov ax, [sh_inw]
    stosw
    sub [sh_hold], cl
    add [sh_done], cx
    cmp byte [sh_done], 0
    jne .piece
    mov bl, [sh_done + 1]           ; a 256th tick: its checkpoint
    xor bh, bh
    shl bx, 1
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    mov ax, [RRST_RCK - 2 + bx]
    pop ds
    mov byte [di], 0
    inc di
    stosw
    jmp short .piece
.sd:
    mov [sh_send], di
    ; the final CRC: the last checkpoint's, or the block's
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [sh_fck], 0
    je .fb
    mov bx, [es:RRST_REC + RRSR_NCK]
    shl bx, 1
    mov dx, [es:RRST_RCK - 2 + bx]
    jmp short .fx
.fb:
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    call sh_crcb
    pop ds
.fx:
    mov [sh_sbuf + 20], dx
    ; the head
    mov es, [rr_ctx + RRC_STATE]
    mov word [sh_sbuf], 'RR'
    mov word [sh_sbuf + 2], 'C1'
    mov word [sh_sbuf + 4], 2       ; format 2, reserved 0
    mov word [sh_sbuf + 6], FSIM_VER
    mov ax, [es:RRST_REC + RRSR_SEED]
    mov [sh_sbuf + 8], ax
    mov ah, [es:RRST_REC + RRSR_PLAYER]
    mov al, [es:RRST_REC + RRSR_ENEMY]  ; (0FFh for no Skirmish: FLT's setup
    mov [sh_sbuf + 10], ax          ; writes it so, 12.8.1 - 17.14's head)
    mov word [sh_sbuf + 12], FSIM_START
    mov si, sh_sbuf + 32
    mov cx, FSIM_START
    call sh_crc
    mov [sh_sbuf + 14], dx
    mov ax, [sh_T]
    mov [sh_sbuf + 16], ax
    xor ax, ax
    mov [sh_sbuf + 18], ax
    mov [sh_sbuf + 24], ax          ; (the stream's length is a DWORD at 22)
    mov [sh_sbuf + 28], ax
    mov [sh_sbuf + 30], ax
    mov cx, [sh_ylen]               ; the system record: its length, CRC -
    mov [sh_sbuf + 26], cx          ; the head's spare bytes 26 and 28
    jcxz .ny2                       ; (rrsim RRC_HEAD; they were written at
    mov si, sh_sbuf + 32 + FSIM_START   ; 24 and 26 until 2026-12-06, which
    call sh_crc                     ; no file showed: none had a record)
    mov [sh_sbuf + 28], dx
.ny2:
    mov ax, [sh_send]
    sub ax, sh_sbuf + 32 + FSIM_START
    sub ax, [sh_ylen]
    mov [sh_sbuf + 22], ax
    ; the name, and the write
    call sh_free
    jnc .nm
    mov ax, SV_NONAME
    ret
.nm:
    push ds
    pop es
    mov si, sh_fname
    mov di, sh_sbuf
    mov cx, [sh_send]
    sub cx, di
    mov ah, RRSV_FWRITE
    call sh_svc
    jnc .ok
    or ax, SV_FAIL
    ret
.ok:
    mov bl, [sh_nn]
    inc byte [sh_nn]
    cmp ax, RRSV_DEFER
    mov al, bl
    mov ah, 0
    jne .x
    add al, SV_DEFER
    mov byte [sh_dfp], 1            ; (15.4.1: its bytes wait in sh_sbuf,
.x:                                 ; which NEW RUN's block shares)
    ret

; sh_sylen - ES:SI -> a system record: CX = its bytes (16 + 24 a POI + 8 a
; zone + 16 a table), at most RRSY_MAX. Clobbers AX
sh_sylen:
    mov al, [es:si + 3]
    mov ah, 24
    mul ah
    mov cx, ax
    mov al, [es:si + 4]
    mov ah, 8
    mul ah
    add cx, ax
    mov al, [es:si + 5]
    mov ah, 16
    mul ah
    add cx, ax
    add cx, 16
    cmp cx, RRSY_MAX
    jbe .x
    mov cx, RRSY_MAX
.x:
    ret

; sh_sysrec - EVT_SYSREC (18.20): RRST_SYS - the system a lane arrived in,
; the segment's only arrival (RRSRF_LOST) - at DI as events of up to 254
; bytes: (0, 4, n + 1, part, n bytes). DS = ES = ours. Clobbers AX BX CX DX SI
sh_sysrec:
    mov es, [rr_ctx + RRC_STATE]
    mov si, RRST_SYS
    call sh_sylen
    push ds
    pop es
    mov dx, [rr_ctx + RRC_STATE]
    push di                         ; (27.7: the first part's record's byte 2)
    xor bl, bl                      ; the part
.p:
    jcxz .x
    mov ax, 254
    cmp cx, ax
    jae .n
    mov ax, cx
.n:
    sub cx, ax
    push cx
    mov cx, ax
    mov ax, FEVT_SYSREC << 8
    stosw
    mov al, cl
    inc ax                          ; (CL < 255: AL alone moves)
    mov ah, bl
    stosw
    inc bx
    push ds
    mov ds, dx
    cld
    rep movsb
    pop ds
    pop cx
    jmp short .p
.x:
    pop bx                          ; (REGULUS-SPEC 27.7) the record's head
    push es                         ; byte 2 the arrival's STRANDING facts
    mov es, dx                      ; (NAV's RRLN_SFACT; RRST_SYS keeps the
    mov al, [es:RRST_RUN + RRRN_LANE + RRLN_SFACT]  ; generator's 1)
    pop es
    or al, al                       ; (none made: the generator's)
    jz .y
    mov [bx + 4 + 2], al
.y:
    ret

; sh_free - from sh_nn on, the first FLIGHTnn.RRC that is not there (a read
; that answers FERR_NOENT; a read the bracket refuses is taken as free). The
; name is left in sh_fname. CF=1 = 00..99 are all taken
sh_free:
.l:
    mov al, [sh_nn]
    cmp al, 100
    jae .full
    xor ah, ah
    mov di, sh_fname + 6
    call sh_2dig
    push ds
    pop es
    mov si, sh_fname
    mov di, sh_pbuf
    mov cx, 16
    mov ah, RRSV_FREAD
    call sh_svc
    jnc .there
    cmp ax, FERR_BIG
    jne .free
.there:
    inc byte [sh_nn]
    jmp short .l
.free:
    clc
    ret
.full:
    stc
    ret

; sh_smsg - AX = sh_save's answer -> SI -> its text (sh_nbuf)
sh_smsg:
    push ds
    pop es
    mov byte [sh_nfail], 0          ; (15.5.1: an ALARM note when it failed)
    mov di, sh_nbuf
    mov si, sh_s_pend
    cmp ax, SV_PEND
    je .cp
    mov si, sh_s_none
    cmp ax, SV_NONE
    je .cp
    mov si, sh_s_noname
    cmp ax, SV_NONAME
    je .cp
    cmp ah, SV_FAIL >> 8
    jne .ok
    mov byte [sh_nfail], RRSI_NALARM
    mov si, sh_s_fail               ; "SAVE FAILED E05"
    jmp short .s
.ok:
    mov si, sh_s_saved
    cmp al, SV_DEFER
    jb .s
    sub al, SV_DEFER
    mov si, sh_s_exit
.s:
    push ax
    call sh_cpy
    pop ax
    xor ah, ah
    call sh_2dig
.z:
    mov byte [di], 0
    mov si, sh_nbuf
    ret
.cp:
    call sh_cpy
    jmp short .z
sh_cpy:                             ; DS:SI NUL-ended -> ES:DI (no NUL)
    lodsb
    or al, al
    jz .x
    stosb
    jmp short sh_cpy
.x:
    ret

; sh_2dig - AL (0..99) -> two digits at DS:DI, DI += 2. Clobbers AX
sh_2dig:
    aam                             ; AH = tens, AL = units
    add ax, '00'
    xchg al, ah
    mov [di], ax
    inc di
    inc di
    ret

; sh_crcb - rrsim checksum() (RR_SIMVER 8): the simulation block and then the
; NAV block of the STATE at DS:0, one run -> DX
sh_crcb:
    xor si, si
    mov cx, FSIM_SIZE
    call sh_crc
    mov si, FSIM_NAV
    mov cx, FSIM_NVB
    jmp short sh_crcc

; sh_crc - CRC-16/CCITT-FALSE of CX bytes at DS:SI -> DX (sh_crcc: onto DX)
sh_crc:
    mov dx, 0FFFFh
sh_crcc:
    cld
.b:
    lodsb
    xor dh, al
    mov ah, 8
.k:
    shl dx, 1
    jnc .n
    xor dx, 1021h
.n:
    dec ah
    jnz .k
    loop .b
    ret

; =============================================================================
; THE SCENE: a ship turning, for R3D (REGULUS-SPEC 11.1)
; =============================================================================
; sh_scene - AL = the model. Yaw by the tick counter, then a fixed tilt that
; shows its back: X = (c, s st, -s ct), Y = (0, ct, st), Z = (s, -c st, c ct)
sh_scene:
    mov ah, 0                       ; (sh_scenel: AH = its RRSO_LEVEL - a
sh_scenel:                          ; livery's RRSOL_LIV bits, 11.6.3)
    mov dx, [sh_now]
    shr dx, 1                       ; a turn in 512 ticks: 14 s
sh_scenea:                          ; (DL = the yaw, 256ths: RESULT's, 18.22.2)
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSC_FLAGS], RRSF_EXT
    mov byte [es:RRSC_NOBJ], 1
    inc word [es:RRSC_SEQ]
    mov [es:RRSC_OBJ + RRSO_MODEL], al
    mov [es:RRSC_OBJ + RRSO_LEVEL], ah
    xor ax, ax
    mov [es:RRSC_OBJ + RRSO_CENTRE], ax
    mov [es:RRSC_OBJ + RRSO_CENTRE + 2], ax
    mov [es:RRSC_BD + RRSB_KIND], ax    ; no backdrop (KIND, NBLOB)
    mov [es:RRSC_FLASH], ax         ; no hit flash, no marks: the flight's (the
    mov [es:RRSC_NMARK], al         ; demo's) last, which nobody counts down here
    mov [es:RRSC_NLINE], al         ; (AL, not an immediate: 2 bytes of M1)
    mov byte [es:RRSC_NDUST], 16
    mov [es:RRSC_YAW], ax
    mov [es:RRSC_PITCH], ax
    mov [es:RRSC_ROLL], ax
    mov word [es:RRSC_MOVE], 3      ; drifting forward through the dust
    cld
    mov di, RRSC_LIGHT              ; rrrender DEFAULT_LIGHT
    mov ax, -7318
    stosw
    mov ax, -12197
    stosw
    mov ax, -8131
    stosw
    mov ax, SH_DIST
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
    mov [es:RRSC_OBJ + RRSO_RANGE], ax
    mov al, dl
    call sh_sin
    mov [sh_s], ax
    mov al, dl
    add al, 64
    call sh_sin
    mov [sh_c], ax
    mov di, RRSC_OBJ + RRSO_BASIS   ; the nine, in their order (DF = 0)
    stosw
    mov ax, [sh_s]
    mov bx, SH_TILT_S
    call sh_m14
    stosw
    mov ax, [sh_s]
    mov bx, SH_TILT_C
    call sh_m14
    neg ax
    stosw
    xor ax, ax
    stosw
    mov ax, SH_TILT_C
    stosw
    mov ax, SH_TILT_S
    stosw
    mov ax, [sh_s]
    stosw
    mov ax, [sh_c]
    mov bx, SH_TILT_S
    call sh_m14
    neg ax
    stosw
    mov ax, [sh_c]
    mov bx, SH_TILT_C
    call sh_m14
    stosw
    ret

; sh_rscene - RESULT's VIEW (REGULUS-SPEC 18.22.2, tools/rrtitle.py
; result_scene): a scene picked by the ENDING alone - a run's sh_rend, else
; the fight's sh_rres - the player's class and the clock. sh_scene's ship or
; the wreck; a backdrop record by layout (the title's planet, kept; a
; template); adrift, the hull tilted, turning slower and the dust wheeling;
; the wreck inside two debris fields. Then the flight's sub-window ended on
; the first (sh_nvend)
sh_rscene:
    mov bl, [sh_rend]               ; the ending: a run's 1..4 as 0..3, a
    dec bl                          ; fight's 0..4 as 4..8
    jns .e
    mov bl, [sh_rres]
    add bl, 4
.e:
    xor bh, bh
    mov bl, [sh_rsk + bx]           ; BX = the scene
    mov cl, [sh_rsf + bx]           ; CL = its flags
    push bx
    push cx
    mov al, SHR_WRECK
    test cl, SHR_F_WRECK
    jnz .m
    mov es, [rr_ctx + RRC_STATE]
    mov bl, [es:RRST_SCEN + RRSN_PLAYER]
    mov al, [sh_cmdl + bx]
.m:
    mov dx, [sh_now]
    shr dx, 1
    test cl, SHR_F_DRIFT
    jz .t
    shr dx, 1                       ; (adrift: a turn in 1,024 ticks)
.t:
    mov ah, 0
    call sh_scenea                  ; ES = SCENE
    pop cx
    pop bx
    shl bx, 1
    shl bx, 1
    xor di, di                      ; DI = the layout: 0, Hercules' 2
    cmp word [G(RRG_SH)], 300
    jb .l
    inc di
    inc di
.l:
    cld
    mov si, [sh_rbd + bx + di]
    or si, si
    jz .nb
    or byte [es:RRSC_FLAGS], RRSF_BDKEEP
    push di
    mov di, RRSC_BD
    push cx
    mov cx, SHT_KREC / 2
    rep movsw
    pop cx
    pop di
.nb:
    test cl, SHR_F_WRECK
    jz .nw
    mov si, sh_rfdlo                ; the wreck's two fields, the layout's
    or di, di
    jz .f
    mov si, sh_rfdhe
.f:
    mov di, RRSC_FIELD
    push cx
    mov cx, RRSFD_SIZE              ; (two records: RRSFD_SIZE words)
    rep movsw
    pop cx
    mov ax, [sh_now]
    shr ax, 1
    mov [es:RRSC_FIELD + RRSFD_TICK], al
    mov [es:RRSC_FIELD + RRSFD_SIZE + RRSFD_TICK], al
    mov byte [es:RRSC_NFIELD], 2
    or byte [es:RRSC_FLAGS], RRSF_FIELD
    mov ax, SHR_WDIST
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
    mov [es:RRSC_OBJ + RRSO_RANGE], ax
.nw:
    test cl, SHR_F_DRIFT            ; ADRIFT (and the wreck): the basis
    jz .nd                          ; turned about the view's axis, the
    mov di, RRSC_OBJ + RRSO_BASIS   ; dust's roll for its motion
    mov cx, 3
.rl:
    push cx
    mov ax, [es:di]                 ; y' = x s + y c
    mov bx, SHR_ROLL_S
    call sh_m14
    xchg ax, cx
    mov ax, [es:di + 2]
    mov bx, SHR_ROLL_C
    call sh_m14
    add cx, ax
    mov ax, [es:di + 2]             ; x' = x c - y s
    mov bx, SHR_ROLL_S
    call sh_m14
    push ax
    mov ax, [es:di]
    mov bx, SHR_ROLL_C
    call sh_m14
    pop bx
    sub ax, bx
    stosw
    mov [es:di], cx
    add di, 4
    pop cx
    loop .rl
    mov word [es:RRSC_MOVE], 0
    mov word [es:RRSC_ROLL], SHR_DROLL
.nd:
    jmp sh_nvend

; sh_sin - AL = an angle in 256ths -> AX = its sine, s2.14. Clobbers BX
sh_sin:
    mov bl, al
    and bl, 7Fh
    cmp bl, 64
    jbe .q
    neg bl
    add bl, 128
.q:
    xor bh, bh
    shl bx, 1
    mov bx, [sh_sint + bx]
    test al, 80h
    jz .p
    neg bx
.p:
    xchg ax, bx
    ret

; sh_m14 - AX * BX >> 14 (s2.14). Clobbers DX
sh_m14:
    imul bx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    xchg ax, dx
    ret

; =============================================================================
; DRAWING ON THE CARD, round the view: a cell is 8 pixels (a byte on 1bpp, two
; on CGA); every routine writes whole bytes, opaque
; =============================================================================

; sh_lineoff - AX = a screen row -> DI = the card offset of its first byte.
; Clobbers AX, CX, DX
sh_lineoff:
    mov cl, [sh_bsh]
    mov di, ax
    shr ax, cl
    mul word [G(RRG_SSTRIDE)]
    mov dx, 1
    shl dx, cl
    dec dx
    and di, dx                      ; the bank...
    mov cl, 13
    shl di, cl                      ; ...x 2000h
    add di, ax
    ret

; sh_cellx - DI += DX cells. Clobbers AX
sh_cellx:
    mov ax, dx
    cmp byte [sh_bpc], 1
    je .o
    shl ax, 1
.o:
    add di, ax
    ret

; sh_col - AL = the ink, AH = the paper (and sh_ink2 = the ink)
sh_col:
    mov [sh_ink], al
    mov [sh_ink2], al
    mov [sh_pap], ah
sh_mask1:                           ; the 1bpp masks of the three colours
    mov al, [sh_ink]
    call .m
    mov [sh_mi], al
    mov al, [sh_ink2]
    call .m
    mov [sh_mi2], al
    mov al, [sh_pap]
    call .m
    mov [sh_mp], al
    ret
.m:                                 ; a colour's FILL (sh_cvt): 1bpp lit or
    cmp byte [sh_bpc], 1            ; not; CGA the colour in four pixels
    jne .c
    neg al                          ; 0 -> 0, else CF: 0FFh
    sbb al, al
    ret
.c:
    mov ah, 55h
    mul ah
    ret

; sh_bar - AX = y, DX = the first cell, CX = cells, BX = pixels filled: a bar
; of sh_ink on rows 1..5 of the line, the rest of its track a sh_ink2 dither
sh_bar:
    mov [sh_y], ax
    mov [sh_tx], dx
    mov [sh_tn], cx
    push ds
    pop es
    mov di, sh_ba                   ; the fill and the track, cell by cell
    xor dx, dx                      ; DX = the cell's first pixel
.c:
    mov ax, bx
    sub ax, dx                      ; pixels of the fill in this cell
    jle .e
    cmp ax, 8
    jb .f
    mov al, 8                       ; (a whole cell)
.f:
    push cx                         ; the high AL bits
    mov cl, 8
    sub cl, al
    mov al, 0FFh
    shl al, cl
    pop cx
    jmp short .w
.e:
    xor al, al
.w:
    stosb
    add dx, 8
    loop .c
    mov word [sh_bd], 0AA55h        ; the track's dither in both phases: a
    cmp byte [sh_bpc], 1            ; 1bpp byte's pixels...
    je .d
    mov word [sh_bd], 0CC33h        ; ...a CGA byte's (sh_dbl of 5, of 0Ah)
.d:
    mov si, sh_ba                   ; its two scanlines' card bytes, once (the
    mov di, sh_bcA                  ; paper is black: the others, sh_zero)
    mov cx, [sh_tn]
    xor bx, bx
.k:
    lodsb
    cmp byte [sh_bpc], 1
    jne .k2
    call .one
    inc di
    loop .k
    jmp short .k3
.k2:                                ; CGA: a nibble's pixels doubled to a byte
    mov ah, al
    mov bl, al
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shr bl, 1
    mov al, [sh_dbl + bx]
    call .one
    inc di
    mov bl, ah
    and bl, 0Fh
    mov al, [sh_dbl + bx]
    call .one
    inc di
    loop .k
.k3:
    mov cx, di
    sub cx, sh_bcA                  ; (card bytes a scanline)
    push cx
    mov ax, [sh_y]
    mov dx, [sh_tx]
    call sh_wset
    pop cx
    mov dl, 0
.row:                               ; the line's eight scanlines
    mov si, sh_zero
    cmp dl, 1
    jb .p
    cmp dl, 5
    ja .p
    mov si, sh_bcA
    test dl, 1
    jnz .p
    mov si, sh_bcB
.p:
    call sh_wput
    inc dx
    cmp dl, 8
    jb .row
    ret
.one:                               ; AL = a fill byte's pixels: the bar's
    mov dl, al                      ; ink where set, else the dither's ink2
    and dl, [sh_mi]                 ; on its phase (both phases; AH kept)
    not al
    mov dh, al
    and al, [sh_bd]
    and al, [sh_mi2]
    or al, dl
    mov [di], al
    and dh, [sh_bd + 1]
    and dh, [sh_mi2]
    or dh, dl
    mov [di + sh_bcB - sh_bcA], dh
    ret

%include "rrshlpg.inc"
%include "rrshlnr.inc"             ; NEW RUN's pages (15.10)
%define RD_REPONLY                  ; (rrderive.inc's rd_reprieve alone, and
%include "rrdtab.inc"               ; rd_cutil, the one table it reads)
%include "rrderive.inc"

; =============================================================================
; data
; =============================================================================
; THE LAYOUTS, by screen height: dw each
L_TY        equ 0                   ; the title's y
L_THS       equ 2                   ; db its scale across, db down
L_PY        equ 4                   ; PRESS ENTER
L_HY        equ 6                   ; the title's hint
L_R0        equ 8                   ; setup: the two choice lines
L_R1        equ 10
L_B0        equ 12                  ; the first bar line
L_BP        equ 14                  ; db the bar lines' pitch
L_BX0       equ 16                  ; the bars' label cells: column 0, 1
L_BX1       equ 18
L_BW        equ 20                  ; a bar's cells (its label is 6 more)
L_SHY       equ 22                  ; setup's hint
L_HDR       equ 24                  ; setup's header, 0FFFFh none
L_RY        equ 26                  ; the result
L_RHS       equ 28                  ; db its scale across, db down
L_RT        equ 30                  ; the fight's time
L_RM        equ 32                  ; the message line
L_RH        equ 34                  ; the result's hint
L_R2        equ 36                  ; setup: the third choice line (the area)
L_C0        equ 38                  ; options: the first line's y
L_CP        equ 40                  ; db the lines' pitch
L_CHY       equ 42                  ; options: the hint
L_RN        equ 44                  ; the title's RUN row (18.22)...
L_RF        equ 46                  ; ...and its fact
L_RS1       equ 48                  ; a run's RESULT: the summary's lines,
L_RS2       equ 50
L_RSM       equ 52                  ; its message line
L_RSH       equ 54                  ; and its hint
L_T0        equ 56                  ; the title's slot rows (19.7.1)...
L_TP        equ 58                  ; ...db their pitch
L_TCX       equ 60                  ; the LICENCE CARD's first cell (15.9)...
L_TBT       equ 62                  ; ...its top's scanline...
L_TBB       equ 64                  ; ...and its foot's
L_TB1       equ 66                  ; a scanline's scale (SH_TALL + 1)
L_TTS       equ 68                  ; the card rows' scale (Hercules': TALL 11)
L_PNY       equ 70                  ; the PLATE's name row...
L_PB0       equ 72                  ; ...its first bar row...
L_PBP       equ 74                  ; ...db their pitch
L_PX        equ 76                  ; ...its first cell
L_FN        equ 78                  ; the FOOT BAR's cells (its band its paper)
L_TPC       equ 80                  ; the portrait's cells
L_TWC       equ 82                  ; the card's cells, side to side
L_NY0       equ 84                  ; (15.10) NEW RUN's grid: row 0's y...
L_NP        equ 86                  ; ...db the rows' pitch...
L_NS        equ 88                  ; ...a cell's scale (Hercules: 2 across,
L_NX        equ 90                  ; TALL 13)... the first cell...
L_NHY       equ 92                  ; ...and the hub's heading's y
L_NFY       equ 94                  ; (15.8.6) NEW RUN's foot bar: y, scale -
L_NFS       equ 96                  ; unpadded on CGA (the grid's 24 rows take
                                    ; 0..191), padded on Hercules
L_CHS       equ 98                  ; OPTIONS' hint's scale: CGA's PADDED 8 (a
                                    ; paper row, glyph rows 0..6 - six lines
                                    ; of 9 leave it 8 rows), Hercules' 9
sh_lcga:                            ; 320x200: below the view, rows 138..199
    dw 139, 0202h, 177, 191
    dw 139, 148, 166, 8, 2, 21, 11, 191, 0FFFFh ; (2 + 17 + 2 + 17 + 2 cells)
    dw 144, 0202h, 166, 176, 188
    dw 157
    dw 138, 9, 192                  ; (six lines of 30 cells: 40 px margins;
                                    ; padded rows 9 apart, 138..191 - a black
                                    ; row under the view's frame - and the
                                    ; hint 192..199, L_CHS: 15.8.6)
    dw 158, 167, 160, 168, 184, 192 ; (23.18.8: the pilots' line at L_RM
                                    ; 176, the hint padded 8 - L_CHS)
    dw 158, 8                       ; (four rows 158..189, the hint 191)
    dw 1, 157, 190, (SH_TALL + 1) << 8 | 1, 0101h ; (15.9: the card 157..190,
    dw 9, 18, 8, 4, 40, 3, 20       ; the title 139..154 - two blank rows
    dw 0, 8, 0101h, 0, 0            ; (15.10: the grid 8 x 8 from 0, 0)
    dw 192, 0101h
    dw (SH_TALL | SH_PAD | 8) << 8 | 1
                                    ; either side - the plate at the view's
                                    ; top left, a blank row, the foot bar
                                    ; 191..199, padded: 15.8.6)
sh_lherc:                           ; 720x348: rows 226..347
    dw 237, 0304h, 300, 320
    dw 230, 242, 272, 14, 14, 47, 20, 324, 4
    dw 240, 0304h, 282, 298, 318
    dw 254
    dw 236, 15, 332
    dw 274, 286, 274, 286, 310, 332 ; (23.18.8: the pilots' at L_RM 298)
    dw 273, 11                      ; (four TALL rows 273..316, the foot 320)
    dw 24, 272, 317, (SH_TALL + 1) << 8 | 1, (SH_TALL + 11) << 8 | 1
    dw 20, 30, 8, 17, 64, 6, 23
    dw 8, 13, (SH_TALL + 13) << 8 | 2, 5, 8 ; (15.10: 16 x 13 from 40, 8)
    dw 320, (SH_TALL | SH_PAD | 9) << 8 | 1
    dw (SH_TALL | SH_PAD | 9) << 8 | 1
%if $ - sh_lherc != L_CHS + 2 || sh_lherc - sh_lcga != L_CHS + 2
 %error "sh_lcga, sh_lherc: a word per L_* offset"
%endif

; THE PAGES (rrshlpg.inc, REGULUS-SPEC 15.8): dw the selection's byte, then
; a row each - y, pitch, its multiple, kind, attribute, scale, first cell,
; item, text - and SH_NO. A row is a line of the screen nothing else shares
; (no two rows' scanlines overlap: the opening's black goes round each)
sh_pg_title:                        ; THE FRONT SCREEN (19.7.1, 15.9: Layout A)
    SHPAGE sh_nosel, SHPF_MAP       ; (its attributes colour SLOTS: rrtitle.py)
    SHROW L_TY,  SH_NO, 0, SHK_FN, 0, L_THS, SH_NO, 0, sh_f_ttl
    SHROW L_TBT, SH_NO, 0, SHK_FN, 0, L_TB1, L_TCX, 0, sh_f_cbord
%assign shi 0
%rep SH_BOXN
    SHROW L_T0,  L_TP, shi, SHK_FN, 0, L_TTS, L_TCX, shi, sh_f_slot
 %assign shi shi + 1
%endrep
    SHROW L_TBB, SH_NO, 0, SHK_FN, 0, L_TB1, L_TCX, 1, sh_f_cbord
    SHROW L_HY,  SH_NO, 0, SHK_FN | SHK_BAR, TS_FWORD, SH_NO, SH_NO, 0, sh_f_thint
    SHROW L_PNY, SH_NO, 0, SHK_FN, 0, SH_NO, L_PX, 0, sh_f_pname  ; (the plate,
%assign shi 0                       ; in the view: R3D's dust keeps out)
%rep SHT_NBAR
    SHROW L_PB0, L_PBP, shi, SHK_FN, 0, SH_NO, L_PX, shi, sh_f_pbar
 %assign shi shi + 1
%endrep
    SHEND
sh_pg_opts:                         ; (a row an option: sh_otab's order)
    SHPAGE sh_orow, SHPF_MAP
    SHROW L_HDR, SH_NO, 0, 0,      TS_CYAN, SH_NO, SH_NO, 0, sh_s_opts
    SHROW L_CHY, SH_NO, 0, SHK_FN | SHK_BAR, TS_FWORD, L_CHS, SH_NO, 0, sh_f_ohint
%assign shi 0
%rep SH_NOPTR
    SHROW L_C0,  L_CP, shi, SHK_FN | SHK_SEL, TS_VAL, SH_NO, SH_NO, shi, sh_f_opt
 %assign shi shi + 1
%endrep
    SHEND
sh_pg_setup:
    SHPAGE sh_row, SHPF_MAP
    SHROW L_HDR, SH_NO, 0, 0,      TS_CYAN, SH_NO, SH_NO, 0, sh_s_skirm
    SHROW L_SHY, SH_NO, 0, SHK_FN | SHK_BAR, TS_FWORD, SH_NO, SH_NO, 0, sh_f_shint
    SHROW L_R0,  SH_NO, 0, SHK_FN | SHK_SEL, TS_VAL, SH_NO, SH_NO, 0, sh_f_ship
    SHROW L_R1,  SH_NO, 0, SHK_FN | SHK_SEL, TS_VAL, SH_NO, SH_NO, 1, sh_f_ship
    SHROW L_R2,  SH_NO, 0, SHK_FN | SHK_SEL, TS_VAL, SH_NO, SH_NO, 2, sh_f_ship
    SHROW L_B0,  L_BP, 0, SHK_FN, TS_VAL, SH_NO, L_BX0, 0, sh_f_bars
    SHROW L_B0,  L_BP, 1, SHK_FN, TS_VAL, SH_NO, L_BX0, 1, sh_f_bars
    SHROW L_B0,  L_BP, 2, SHK_FN, TS_VAL, SH_NO, L_BX0, 2, sh_f_bars
    SHEND
sh_pg_nr:                           ; NEW RUN's pages (15.10): the whole
    SHPAGE sh_nosel, SHPF_MAP | SHPF_FULL   ; screen, a row a grid row
%assign shi 0
%rep NR_ROWS
    SHROW L_NY0, L_NP, shi, SHK_FN | SHK_GRID, 0, L_NS, L_NX, shi, sh_f_ngrid
 %assign shi shi + 1
%endrep
    SHROW L_NHY, SH_NO, 0, SHK_FN, 0, L_THS, SH_NO, 0, sh_f_nhead
    SHROW L_NFY, SH_NO, 0, SHK_FN | SHK_BAR, TS_FWORD, L_NFS, SH_NO, 0, sh_f_nfoot
    SHEND
%if RRK_NRL != 3
 %error "sh_pg_nr: a ship's three lines (rrtext.py NR_LINES)"
%endif
sh_pg_res:                          ; a fight's RESULT
    SHPAGE sh_nosel, SHPF_MAP
    SHROW L_RY,  SH_NO, 0, SHK_FN, 0,      L_RHS, SH_NO, 0, sh_f_rhead
    SHROW L_RT,  SH_NO, 0, SHK_FN, 0,      SH_NO, SH_NO, 0, sh_f_rtime
    SHROW L_RH,  SH_NO, 0, SHK_FN | SHK_BAR, TS_FWORD, SH_NO, SH_NO, 0, sh_f_rhint
    SHROW L_RM,  SH_NO, 0, SHK_FN, TS_CYAN, SH_NO, SH_NO, 0, sh_f_msg
    SHEND
%if shrows >= SH_NLRES
 %error "RESULT saves (F9): its rows must leave sh_pbuf's body alone"
%endif
sh_pg_rrun:                         ; a run's (18.22)
    SHPAGE sh_nosel, SHPF_MAP
    SHROW L_RY,  SH_NO, 0, SHK_FN, 0,      L_RHS, SH_NO, 0, sh_f_rrhead
    SHROW L_RS1, SH_NO, 0, SHK_FN, 0,      SH_NO, SH_NO, 0, sh_f_rl1
    SHROW L_RS2, SH_NO, 0, SHK_FN, 0,      SH_NO, SH_NO, 0, sh_f_rl2
    SHROW L_RM,  SH_NO, 0, SHK_FN, 0,      SH_NO, SH_NO, 0, sh_f_rl3 ; (23.18.8)
    SHROW L_RSH, SH_NO, 0, SHK_FN | SHK_BAR, TS_FWORD, L_CHS, SH_NO, 0, sh_f_rrhint
    SHROW L_RSM, SH_NO, 0, SHK_FN, TS_CYAN, SH_NO, SH_NO, 0, sh_f_msg
    SHEND
%if shrows >= SH_NLRES
 %error "a run's RESULT saves (F10): its rows must leave sh_pbuf's body alone"
%endif

sh_s_title: db 'REGULUS RUN', 0
sh_s_esc:   db '|1-9| SLOT  |D| DELETE  |O| OPTIONS  |ESC| QUIT', 0 ; ('|': keys)
sh_s_newr:  db 'NEW RUN       '     ; the choices (SH_CHW each)
sh_s_contn: db 'CONTINUE      '
sh_s_abrun: db 'ABANDON RUN   '
sh_s_qskirm: db 'QUICK SKIRMISH'
sh_s_bnread: db 'SAVE NOT READ', 0
sh_s_bdmg:  db 'SLOT DAMAGED', 0
sh_s_bnew:  db 'NEW PILOT', 0
sh_s_babnd: db 'ABANDONED', 0
sh_s_ships: db 'SHIPS ', 0
sh_s_brun2: db 'RUN: ', 0           ; the card (15.9, rrtitle.licence_lines)
sh_s_bnopil: db 'NO PILOT', 0
sh_s_isempt: db 'SLOT # IS '    ; the hint row's ('#' the slot)
sh_s_bempty: db 'EMPTY', 0    ; (size pass: the tail a word of its own too)
sh_s_delq:  db 'DELETE SLOT #?  Y DELETES  N KEEPS', 0
sh_s_deled: db 'SLOT # DELETED', 0
sh_s_delf:  db 'DELETE FAILED E', 0
sh_s_aband: db 'RUN ABANDONED'
sh_s_crowns: db '  CROWNS +', 0    ; RESULT's award too (19.15; size pass: the tail a word of its own)
sh_s_abq: db 'ABANDON THE RUN '
sh_s_bat: db 'AT ', 0    ; (size pass: the tail a word of its own too)
sh_s_abq2:  db '?  Y/N', 0
sh_s_tgen:  db 'GENERATING...', 0  ; (the foot bar centres it)
sh_s_pmet:  db ' MET:', 0           ; (23.18.8) PILOT MET: / PILOTS MET:
sh_s_jumps: db '  JUMPS ', 0
sh_s_sys2:  db '  SYSTEMS ', 0
sh_s_kills: db 'KILLS ', 0
sh_s_rtime: db '  TIME ', 0
sh_s_efx:   db ' +20%', 0          ; ...and the EFFECTS bonus (19.7.1)
%if RRMT_SYS > 255 || RRMT_SYS * 32 > 0FFFFh
 %error "sh_award multiplies the systems by RRMT_SYS in a byte"
%endif
%if RRMT_EFX != 120
 %error "sh_s_efx says +20%: RRMT_EFX's"
%endif
sh_s_efxk:  db ' +40%', 0          ; ...KEEPSAKE's (15.10.3)
%if RRSHP_EFXK != 140
 %error "sh_s_efxk says +40%: RRSHP_EFXK's"
%endif
sh_s_killed: db 'KILLED', 0
sh_s_strand: db 'STRANDED', 0       ; (F1, 18.20.1)
sh_s_adrift: db 'ADRIFT', 0         ; (F2, 17.8.2)
sh_s_nojf:  db 'NO JUMP FUEL AT ', 0
sh_s_lost:  db 'LOST IN SUBSPACE', 0    ; (F2, 17.8.2)
sh_s_regul: db 'REGULUS', 0
sh_s_rrhint: db '|ENTER| TITLE  |F9| SAVE FLIGHT', 0
sh_s_rsave: db 'SAVING RUN', 0      ; the run's notes (18.22)
sh_s_rsaved: db 'RUN SAVED', 0
sh_s_rsexit: db 'RUN SAVED AT EXIT', 0
sh_s_rsfail: db 'RUN '
sh_s_fail: db 'SAVE FAILED E', 0    ; (size pass: the tail a word of its own too)
sh_s_noapp: db 'NO SYSTEM\APPDATA', 0  ; (FERR_NOENT: no folder to save in)
sh_s_norun: db 'NOT IN A RUN', 0
sh_s_pwr:   db 'POWER BALANCED', 0, 0, 0    ; P's NOTE by the routing to come
            db 'POWER TO SHIELDS', 0        ; (RR_ABI 38: BAL, SHD, WPN), each
            db 'POWER TO WEAPONS', 0        ; SH_PWRN bytes
SH_PWRN     equ 17
sh_s_nolane: db 'SAVE AFTER THE LANE', 0 ; (F10 in a lane: Esc saves there)
sh_s_paused: db 'PAUSED', 0          ; (F8, P: any key resumes - 19.12.2)
sh_s_leaveq: db 'LEAVE? Y/N', 0      ; (a run's Esc: Y, Enter or Esc leaves)
sh_s_gal:   db 'GALAXY < '          ; (9: the seed's four digits follow)
sh_s_skirm: db 'SKIRMISH SETUP', 0
sh_s_shint: db '|ARROWS| CHOOSE  |ENTER| FLY  |ESC| BACK', 0
sh_s_shseed: db 'SEED ????  |0-F R| SEED  |ENTER| FLY', 0   ; (sh_f_shint: the seed)
sh_s_shtier: db 'TIER ?  |T| TIER  |ENTER| FLY  |L| LIVERY', 0   ; (...the ENEMY row's,
sh_s_shyou: db 'TIER ? ???  |T| TIER  |G| GUN  |ENTER| FLY', 0 ; the YOU row's: 18.26.5.1)
sh_tmsk:    db RRSHP_SKMAX, 7           ; (the row's TIER top: sh_ptier + row)
sh_s_rhint: db '|ENTER| NEW FIGHT  |F9| SAVE FLIGHT', 0
sh_s_you:   db 'YOU   '             ; (sh_rows: 6 bytes a row's label)
sh_s_enemy: db 'ENEMY '
sh_s_area:  db 'SYSTEM'
sh_names:   db 'FIGHTER', 'GUNSHIP', 'RAIDER ', 'CUTTER ', 'PICKET ', 'FRIGATE'
            db 'WREN   ', 'PILGRIM', 'ATLAS  ', 'LANTERN', 'MAGPIE ' ; (RR_SIMVER 42,
            db 'BIGBOX ', 'PROWLER', 'WARDEN ', 'JALOPY ', 'TALON  ' ; 19.9.3)
%if ($ - sh_names) != FS_NENEMY * 7
 %error "sh_names: one 7-cell name per enemy row (rrsim ENEMY_N)"
%endif
sh_pnames:  db FS_PNAMES            ; rrship CLASS_NAMES (generated), 7 each
sh_s_labs:  db 'SPEED ', 0, 'SHIELD', 0, 'TURN  ', 0, 'HULL  ', 0, 'GUNS  ', 0
sh_s_yours: db 'YOUR SHIP', 0    ; (nine: the place's last two cells blank
sh_s_theirs: db 'THE ENEMY', 0   ; in attribute 0, never redrawn - 15.8)
sh_s_time:  db 'FIGHT TIME 00:00', 0
sh_rstr:    dw sh_s_r0, sh_s_r1, sh_s_r2, sh_s_r3, sh_s_r4
sh_rcol:    db TS_VAL, TS_BAR0, TS_BAR3, TS_BAR1, TS_BAR1 ; (15.8.5: over, won
                                    ; green, destroyed red, escaped/lost yellow)
sh_s_r0:    db 'FIGHT OVER', 0
sh_s_r1:    db 'YOU WON', 0
sh_s_r2:    db 'DESTROYED', 0
sh_s_r3:    db 'ENEMY ESCAPED', 0
sh_s_r4:    db 'CONTACT LOST', 0
sh_s_demo:  db 'DEMO - PRESS A KEY', 0
sh_s_pend:  db 'SAVING', 0
sh_s_none:  db 'NOTHING TO SAVE', 0
sh_s_noname: db 'NO FREE NAME', 0
sh_s_saved: db 'FLIGHT SAVED ', 0
sh_s_exit:  db 'SAVED AT EXIT ', 0
sh_fname:   db 'FLIGHT00.RRC', 0
; THE OPTIONS (REGULUS-SPEC 15.7): a row each - db the RRO_*, db its F key's
; scan code (0: none, not a graphics option), dw its line's label (SH_OLAB
; cells), dw the note's words, dw its two values (three characters each)
SH_OSZ      equ 8
SH_OLAB     equ 19
sh_otab:    db RRO_ILACE, RRKY_OPT1     ; F2 (F1 is HELP: 19.12.2)
            dw sh_s_o0, sh_s_n0, sh_s_offon
            db RRO_DUST, RRKY_OPT1 + 1  ; F3
            dw sh_s_o1, sh_s_n1, sh_s_dust
            db RRO_SOUND, RRKY_SOUND    ; F6: SOUND (19.12.2; MUSIC has no key)
            dw sh_s_o2, sh_s_n2, sh_s_offon
            db RRO_MUSIC, 0
            dw sh_s_o3, 0, sh_s_offon
            db RRO_NOFACE, RRKY_OPT1 + 2 ; F4: 0 = ON (an old file's byte)
            dw sh_s_o4, sh_s_n4, sh_s_onoff
            db RRO_FACET, RRKY_OPT1 + 3 ; F5: FAST BACKDROPS (5.3, 11.7)
            dw sh_s_o5, sh_s_n5, sh_s_offon
SH_NOPT     equ ($ - sh_otab) / SH_OSZ
sh_ochk     equ 1 / (SH_NOPT == SH_NOPTR)   ; (a division by zero: they differ)
sh_s_o0:    db 'BACKDROP INTERLACE '
sh_s_o1:    db 'STAR DUST          '
sh_s_o2:    db 'SOUND              '
sh_s_o3:    db 'MUSIC              '
sh_s_o4:    db 'PORTRAITS, COMMS   '
sh_s_o5:    db 'FAST BACKDROPS     '
sh_s_n0:    db 'INTERLACE ', 0
sh_s_n1:    db 'STAR DUST ', 0
sh_s_n2:    db 'SOUND ', 0
sh_s_n4:    db 'PORTRAITS ', 0
sh_s_n5:    db 'FAST BACKDROPS ', 0
sh_s_3sp:   db '   '
sh_s_offon: db 'OFFON '
sh_s_onoff: db 'ON OFF'
sh_s_dust:  db '16 12 '
sh_s_opts:  db 'OPTIONS', 0
sh_s_ohint: db '|ARROWS| CHANGE  |ESC| BACK', 0
; the options page's planet (the PLANET area's, rrsim.AREAS): the backdrop
; record from its kind to the blob's ink
sh_cfgbd:   db RRBD_PLANET, 1, 60, 40, 9 * 8 + 1, 0, 0, 0
            dw -4687, 1562, 15622, 520
            db 2 * 8 + 5
SH_BDN      equ $ - sh_cfgbd
sh_f01:     db 01h
sh_f80:     db 80h
sh_zero:    times SH_BUFN db 0
    RRSHP_NAMES                     ; the classes' names, 8 cells (rrshipf.inc)
    RRSHP_RSV                       ; ...and their stock reserves (RR_ABI 53)
    RRSHP_NEWRUN                    ; ...the unlocks' prices, a pilot's credits
                                    ; and cargo by class (RR_ABI 56, 15.10)
    RRSHP_CATALOGUE                 ; the store's catalogue, the pilots (15.10)
    RRNEWRUN_DATA                   ; GENERATED (rrnewrun.py): their words
    RRTITLE_DATA                    ; GENERATED (rrtitle.py, 15.9): the title's
                                    ; colour maps, ramps, glyphs, tiles, the
                                    ; classes' bars, roles and models, its planet
sh_sint:                            ; sin, s2.14, a quarter turn in 64ths
    dw 0, 402, 804, 1205, 1606, 2006, 2404, 2801, 3196, 3590, 3981, 4370, 4756
    dw 5139, 5520, 5897, 6270, 6639, 7005, 7366, 7723, 8076, 8423, 8765, 9102, 9434
    dw 9760, 10080, 10394, 10702, 11003, 11297, 11585, 11866, 12140, 12406, 12665, 12916, 13160
    dw 13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978, 15137, 15286, 15426, 15557
    dw 15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379, 16384

; THE DEMO: a recording made by rrsim's bot, played through FLT - kept
; PACKED (REGULUS-SPEC 19.11.6, RR_ABI 122: rrpack.py's LZB), unpacked into
; sh_sbuf by sh_demo_go
sh_rrc:
    incbin "rrdemo.lzb"
%if $ - sh_rrc != RRDEMO_PACKED
 %error "sh_rrc: rrdemo.inc's size is not the stream's"
%endif
sh_rrc2:                            ; (15.3, 2026-12-14) the second demo, in
    incbin "rrdemo2.lzb"            ; turn with the first (sh_dalt)
%if $ - sh_rrc2 != RRDEMO2_PACKED
 %error "sh_rrc2: rrdemo2.inc's size is not the stream's"
%endif

; --- bss ---------------------------------------------------------------------
%assign SB 0
%macro SV 2
%1 equ rr_image_end + SB
 %assign SB SB + (%2)
%endmacro
SV sh_mode, 1
SV sh_ent, 1
SV sh_cfg, 1                        ; the title's OPTIONS page (sh_ent + 1)
SV sh_orow, 1                       ; ...its line
SV sh_gen, 1
SV sh_glf, 1
SV sh_key, 2
SV sh_now, 2
SV sh_bpc, 1
SV sh_bsh, 1
SV sh_cells, 2
SV sh_vxc, 2
SV sh_vwc, 2
SV sh_vy, 2
SV sh_lay, 2
SV sh_ink, 1
SV sh_ink2, 1
SV sh_pap, 1
SV sh_cf, 1
SV sh_mi, 1
SV sh_mi2, 1
SV sh_mp, 1
SV sh_tx, 2
SV sh_tn, 2
SV sh_y, 2
SV sh_idle, 2
SV sh_pl, 1                         ; the player's ship...
SV sh_en, 1                         ; ...and the enemy's (sh_pl + 1)
SV sh_ar, 1                         ; ...and the area (sh_pl + 2)
SV sh_ptier, 1                      ; SETUP's PLAYER TIER, 0 STOCK..5 (18.26.5.1;
                                    ; sh_ar + 1: the area's word zeroes it)
SV sh_tier, 1                       ; ...the enemy's TIER, 0..7 (sh_ptier + 1:
                                    ; the row's tier is sh_ptier + row; RR_ABI 170, 26.11)
SV sh_liv, 1                        ; SETUP's enemy's LIVERY (11.6.3), 0..RRL_COUNT
                                    ; (sh_tier + 1: the tier's word zeroes it)
SV sh_pgun, 1                       ; SETUP's YOU GUN: 0 STOCK, else a weapon id
                                    ; (18.26.5.1's GUN, 2026-12-16; sh_liv + 1)
SV sh_gseed, 2                      ; the generated system's seed (18.10)
%ifdef RRDBG_ENDSKIRM
SV sh_dend, 1                       ; (DEBUG BUILD ONLY, 18.26.5.1) the END
SV sh_dfn, 1                        ; pilot 0 OFF / 1..6, its fight 0 ALL / 1..n
SV sh_dleft, 1                      ; ...a sequence's fights still to come
SV sh_dnext, 1                      ; ...and the next one's index
%endif
SV sh_nfp, 4                        ; sh_sysname's far pointer: NAV's nvx_sname
SV sh_rseed, 2                      ; NEW RUN's galaxy seed (18.17)
SV sh_row, 1
SV sh_bi, 1
SV sh_ps, 2
SV sh_pre, FSS_SIZE                 ; sh_sel's copy of FLT's preset (3.2)
SV sh_bpx, 2
SV sh_blen, 2
SV sh_s, 2
SV sh_c, 2
SV sh_res, 1
SV sh_svq, 1
SV sh_rtick, 2
SV sh_ftime, 2
SV sh_nser, 1
SV sh_nfail, 1                      ; (15.5.1) RRSI_NALARM: the next note an ALARM
SV sh_ntick, 2
SV sh_dp, 2                         ; the demo: the stream's next record...
SV sh_dlim, 2
SV sh_dh, 1                         ; ...ticks left of the one in hand
SV sh_dinp, 2
SV sh_ddone, 1
SV sh_dtend, 2
SV sh_dalt, 1                       ; the demo played last: 1 the first (15.3)
SV sh_nn, 1                         ; the next FLIGHTnn to try
SV sh_swait, 1
SV sh_fck, 1
SV sh_T, 2                          ; the save: ticks written
SV sh_done, 2
SV sh_rp, 2
SV sh_hold, 1
SV sh_inw, 2
SV sh_send, 2
SV sh_tbuf, 32
SV sh_nbuf, 24
SV sh_ba, SH_BUFN                   ; a scanline's ink mask (the bars, the frame)
SV sh_bd, 2                         ; sh_bar: the dither's two phases

%assign SB (SB + 15) & ~15
%assign SH_SBUF_SB SB
SV sh_sbuf, 32 + RRST_SIMMAX + RRSY_MAX + (RRSR_MAX + RRCK_MAX) * 3 + RRCK_MAX * 3 + 64 + RRSR_MAX + RRSY_MAX + 16
                                    ; (+ a byte an EVENT: 4 in the file, 3 in the ring)
%assign SH_SBUF_END SB
%if SH_SBUF_END - SH_SBUF_SB < RRDEMO_RAW
 %error "the attract demo's recording passes the black box's buffer (19.11.6)"
%endif
%if SH_SBUF_END - SH_SBUF_SB < RRDEMO2_RAW
 %error "the second attract demo's recording passes the black box's buffer (19.11.6)"
%endif
%assign SB SH_SBUF_SB                ; NEW RUN's block OVER the black box's
                                    ; file: never live at once (15.4.1)
SV sh_nst, 0                        ; NEW RUN's pages (15.10, rrshlnr.inc)
SV sh_npg, 1                        ; ...the page (NP_*)
SV sh_ncur, 1                       ; ...its cursor
SV sh_nhc, 1                        ; ...the hub's (0..4, rrnewrun HUB_MOVE)
SV sh_nseq, 1                       ; ...1 on the first walk
%if sh_nseq != sh_nhc + 1
 %error "nr_open: sh_nhc and sh_nseq are one word"
%endif
SV sh_nask, 1                       ; ...1: the buy question asked
SV sh_npk, 4                        ; ...the perks picked (number + 1), 0 ends
SV sh_nub, 2                        ; ...nr_nofit0's two utility slots (15.10.5)
SV sh_ndirty, 1                     ; ...1: a purchase since the pages opened
SV sh_nopen, 1                      ; ...1: the page opens at the next show
SV sh_nfresh, 1                     ; ...1: R3D's window afresh (nr_scene)
%if sh_nfresh != sh_nopen + 1
 %error "nr_open: sh_nopen and sh_nfresh are one word"
%endif
SV sh_ntb, 1                        ; ...the packed text sh_ntxt holds (nr_txt)
SH_NSTN     equ 15                  ; (sh_newrun clears those)
SV sh_ncht, 2                       ; ...the test cheat's letters matched
SV sh_nent, 1                       ; ...the entry under the cursor
SV sh_nrr, 1                        ; ...nr_row's row, entry, state
SV sh_nre, 1
SV sh_nrs2, 1
SV sh_nst2, 1
SV sh_nbe, 1                        ; ...nr_box's edge
SV sh_nsc, 2                        ; ...a list row's state cells
SV sh_nl2, 2                        ; ...and its second line
SV sh_nmb, 44                       ; ...a message's words
SV sh_nwhy, 44                      ; ...START RUN's reason
SV sh_nfb, 56                       ; ...the foot bar's
SV sh_grid, NR_ROWS * NR_ROWB       ; ...THE GRID: a row's characters, then
                                    ; their attributes
SV sh_ncls, 1                       ; ...the class chosen
SV sh_npil, 1                       ; ...the pilot (RRSHP_BGS: the empty card)
SV sh_ndbg, 1                       ; ...debug mode as the pages opened
SV sh_nrn, 1                        ; ...lines copied (sh_nrprep)
SV sh_nmsg, 2                       ; ...a message on the foot bar, or 0
SV sh_nrt, SHN_TMAX + 1             ; ...the entry's title,
SV sh_nrs, SHN_TMAX + 1             ; its sub (sh_nrt + SHN_TMAX + 1)
SV sh_nrl, SHN_LMAX * RRK_NRL       ; and its lines (sh_nrprep clears all three)
SV sh_ncbod, SH_NLINE * SHB_SIZE    ; ...THE PAGE'S BODIES (15.8.7): a NEW RUN
                                    ; page's rows, read only while one is up
SV sh_ntxt, NRZ_RAW                 ; ...a PACKED TEXT unpacked (nr_txt, 15.10.8)
%if SB > SH_SBUF_END
 %error "NEW RUN's block passes the black box's buffer (15.4.1)"
%endif
SH_NRB_END  equ rr_image_end + SB     ; (t_regulus_budget reads both ends)
%assign SB SH_SBUF_END
SV sh_ylen, 2                       ; the system record's bytes in it (N6)
SV sh_dfp, 1                        ; 1: a save KEPT for the exit is in it
SV sh_dim, 1                        ; text GREYED (18.22: a checkerboard)
SV sh_rsq, 1                        ; frames to a run's save (0 none)...
SV sh_rsx, 1                        ; ...and to the title after it (Esc)
SV sh_lvq, 1                        ; LEAVE? asked, the flight paused (19.12.2)
SV sh_rend, 1                       ; RESULT is a run's: 1 killed, 2 REGULUS
SV sh_clk, 2                        ; the tick counter at SHL's last frame
SV sh_rres, 1                       ; a fight's RESULT: its result 0..4
SV sh_tgen, 1                       ; the title's hint: GENERATING...
SV sh_ngen, 1                       ; NEW RUN's foot bar: GENERATING...
; (15.4.1) read by rows that may follow an F9: outside NEW RUN's block
SV sh_nsub, 1                       ; ...the window R3D was last given
SV sh_nnavx, 1                      ; ...1: the title's next packet ends it
SV sh_lgrid, 1                     ; ...1: the row being drawn is a grid row's
SV sh_vseq, 2                      ; ...its packet's SEQ (15.10)...
SV sh_vwait, 1                     ; ...1: the title's plate waits for it
; THE PAGES (rrshlpg.inc, 15.8)
SV sh_page, 2                       ; the page on the card...
SV sh_psel, 2                       ; ...its selection's byte
SV sh_pend, 2                       ; ...its last row's cache + 1
SV sh_by, 2                         ; sh_band's scanline...
SV sh_by1, 2                        ; ...and its end
SV sh_ly, 2                         ; THE LINE: its scanline...
SV sh_lx, 2                         ; ...its first cell
SV sh_lsc, 2                        ; ...its scale (across, down)
SV sh_ln, 1                         ; ...its glyphs
SV sh_lat, 1                        ; ...the row's attribute
SV sh_lon, 1                        ; ...1: the selected item
SV sh_lall, 1                       ; sh_line: every cell, not the changed
SV sh_ce, 2                         ; ...the row's cache
SV sh_oe, 2                         ; ...the old line's last cell + 1
SV sh_lc, SH_LMAX * 2               ; the line's characters, then attributes
SV sh_padb, SH_LMAX * 2             ; (15.8.6) a padded row's paper: spaces, then
                                    ; the run's attributes
sh_la       equ sh_lc + SH_LMAX
SV sh_cache, SH_NLINE * SHC_SIZE    ; what the card shows of each row: its
                                    ; head, then (15.8.7) its cells' BODY -
%assign SB (SB + 15) & ~15
SV sh_cbod, SH_NLRES * SHB_SIZE     ; a page's own; a FULL page's sh_ncbod
sh_pbuf     equ sh_cbod + (SH_NLRES - 1) * SHB_SIZE ; a probe's read (sh_free,
                                    ; 16-aligned for FILE_READ): the last
                                    ; body, which only the title's 15th row
                                    ; has - no page that can save does (the
                                    ; RESULTs', checked there), and a page's
                                    ; opening marks its rows not drawn
SV sh_cb, 2                         ; ...the row's body (sh_pdraw, sh_line)
SV sh_ncell, 2                      ; glyph cells drawn and runs, since INIT
SV sh_nrun, 2                       ; (sh_ncnt says where: a host reads them)
SV sh_bkey, 5 * 4                   ; ...of each bar: dw its length, db colour
SV sh_pmapd, 1                      ; (15.9) the page's colour map: 0 none,
                                    ; 1 CGA or Hercules, 2 mode 0Dh's planes
SV sh_pgon, 1                       ; ...a run's plane groups in use
%if sh_pgon != sh_pmapd + 1
 %error "sh_pmap clears sh_pmapd and sh_pgon in one word"
%endif
SV sh_cmap, 2                       ; ...the map, the ramp, the tiles
SV sh_rpt, 2
SV sh_tpt, 2
SV sh_pg, 4                         ; ...the groups: glyph, complement, lit, dark
SV sh_rpap, 1                       ; ...a run's paper (a role on mode 0Dh)
SV sh_rseg, 2                       ; ...its glyphs' segment (TABLES, or SHL's)
SV sh_fbyte, 1                      ; sh_fill's byte...
SV sh_fpl, 1                        ; ...or mode 0Dh's paper planes
SV sh_oy, 2                         ; sh_runown: the scanline, the cell...
SV sh_ox, 2
SV sh_oat, 1                        ; ...the attribute
SV sh_trows, 2                      ; sh_tile's scanlines left
SV sh_wdi, 2                        ; THE WALK: the card offset...
SV sh_wbk, 2                        ; ...banks left in its line
SV sh_bmask, 2                      ; a row's bank bits (banks - 1)
SV sh_wwrap, 2                      ; stride - banks x 2000h
SV sh_cgak, 2                       ; CGA: the nibble table's ink, paper...
SV sh_cgap, 2                       ; ...the table in use...
SV sh_cgam, 2                       ; ...the tables made (a bit each, 15.9)...
SV sh_cgats, 256                    ; ...and the sixteen
SV sh_rx, 2                         ; A RUN: 1bpp's X and P...
SV sh_rand, 2                       ; ...a glyph row's AND, XOR...
SV sh_rand2, 2                      ; ...each twice (a word)
SV sh_rxor2, 2
SV sh_rn, 2                         ; ...its glyphs...
SV sh_rmb, 2                        ; ...its mask bytes a scanline...
SV sh_rr, 2                         ; ...the glyph row
SV sh_rdim, 1                       ; ...its attribute
SV sh_qt, 32                        ; sh_tport: the tile made (15.9.8)...
SV sh_qy, 2                         ; ...its first row in the face...
SV sh_qnb, 1                        ; ...the RFA's bytes a row (RRFA_NB)...
SV sh_qh, 1                         ; ...its rows (sh_qnb + 1)...
SV sh_qbase, 2                      ; ...its base's data...
SV sh_qov, 4                        ; ...the neutral frame's two overlays...
SV sh_qb, 1                         ; ...the tile's first byte across...
SV sh_qn, 1                         ; ...its scanlines left...
SV sh_qpl, 1                        ; ...its planes
SV sh_mat, 2                        ; (15.10) sh_mrun: its attributes (sh_wsr)...
SV sh_mwn, 2                        ; (15.10) sh_mrun: a scanline's card bytes
SV sh_mml, 2                        ; (15.10) a FRESH grid row's margins, cells...
SV sh_mmr, 2
SV sh_wml, 2                        ; ...and card bytes, the run's that takes them
SV sh_wmr, 2
SV sh_mlch, 1                       ; (15.10) sh_mrun: the last cell's character
SV sh_mlat, 1                       ; A RUN OF SEVERAL COLOURS (15.9.7): the
SV sh_mcur, 8                       ; last attribute and its colours...
SV sh_mnr, 1                        ; ...the glyph rows it shows...
SV sh_mrmx, 1                       ; ...its most cells (by card: sh_pmap)...
SV sh_mrmr, 1                       ; ...and at the row's scale (15.10)
SV sh_mdi, 2                        ; ...the cell's first byte in sh_mo...
SV sh_mn, 2                         ; ...the cells left
SV sh_mo, 8 * SH_MOS                ; ...its card bytes, a glyph row each SH_MOS;
sh_goff     equ sh_mo               ; shared, never at once: a run's glyphs'
sh_mrow     equ sh_mo + 128         ; offsets in TABLES, a scanline's mask
sh_crow     equ sh_mo + 256         ; bytes and card bytes (CGA's, two inks'),
sh_bcA      equ sh_mo + 384         ; a bar's scanlines in both phases
sh_bcB      equ sh_mo + 448
%if 8 * SH_MOS < 512 || SH_LMAX * 2 > 128
 %error "sh_mo holds sh_goff, sh_mrow, sh_crow, sh_bcA and sh_bcB"
%endif
SV sh_meta, RRMS_SIZE               ; the slot's META a run's end hands the spine
SV sh_tsel, 1                       ; THE FRONT SCREEN (19.7.1): the choice...
SV sh_tsub, 1                       ; ...CONTINUE 0 or ABANDON RUN 1 (sh_tsel + 1)
SV sh_tcf, 1                        ; ...a confirmation: 1 DELETE, 2 ABANDON
SV sh_tmsg, 1                       ; ...sh_tm on the hint row (sh_tcf + 1)
SV sh_tlive, 1                      ; ...the slot holds a live run
SV sh_tslot, 1                      ; ...its digit
SV sh_tnm, 8                        ; ...its run's node
SV sh_tm, 44                        ; ...the hint row's words
SV sh_box, SH_BOXN * SH_BOXB        ; ...the card's lines...
sh_boxa     equ sh_box + SH_BOXN * SH_BOXB
SV sh_boxa_, SH_BOXN * SH_BOXB      ; ...and their colour slots (15.9)
SV sh_tpil, 1                       ; ...a pilot on the card (the portrait)
SV sh_tcls, 1                       ; ...its class (sh_tpil + 1: the view's ship)
SV sh_vredo, 1                      ; ...a mode set's: the rows inside the view
                                    ; wait (1, 2: frames; 0 drawn)
SV sh_dkq, 1                        ; a run's start DOCKED owed (RR_ABI 72)
%assign SH_TRC_SB SB                ; (18.26.5.1, the size pass for the PLAYER
SV sh_trc, RRRS_RUN + RRRN_SHIP + RRSH_SIZE ; TIER) the title's: the record's
%assign SH_TRC_END SB               ; head, read by sh_tbox alone - and OVER it
%assign SB SH_TRC_SB                ; a RUN's RESULT's, sh_rrun's to its page's
SV sh_rl1, 44                       ; end: never live at once (the title's box
SV sh_rl2, 48                       ; is built afresh at every title entry, the
SV sh_rl3, 40                       ; (23.18.8: PILOTS MET: and five names, 39)
SV sh_rgs, 2                        ; summary lines at sh_rrun's). RESULT's
SV sh_rjm, 2                        ; summary lines (rrgal.result_lines; sh_rl2
SV sh_rki, 2                        ; +4: 19.7.1's ' +20%'), a run's seed,
SV sh_rsys, 2                       ; lanes, kills, systems...
SV sh_rmin, 2                       ; ...its time
SV sh_rsec, 2
%if SB > SH_TRC_END
 %error "RESULT's lines pass the title's record head (sh_trc)"
%endif
%assign SB SH_TRC_END
    RR_MODULE_END SB
