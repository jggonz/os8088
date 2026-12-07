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
;   DEMO    a shipped recording (tests/regulus/fighter-gunship-s7.rrc, carried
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

    RR_MODULE RRM_SHL, RRS_M1
        RR_VERB sh_init             ; 0 INIT
        RR_VERB sh_ok               ; 1 EXIT
        RR_VERB sh_info             ; 2 INFO
        RR_VERB sh_ok               ; 3 SELFTEST
        RR_VERB sh_tick             ; 4 RRV_M_TICK  (the demo's input)
        RR_VERB sh_frame            ; 5 RRV_M_FRAME
    RR_VERBS_END

%define FSIM_NOAREAS                ; (the areas' names, not FLT's table)
%include "rrsim.inc"                ; GENERATED: the block's map, the presets

%define G(x) (rr_ctx + RRC_GEOM + (x))
SH_VER      equ 0x0001
SH_IDLE     equ 728                 ; ticks on the title before the demo: 20 s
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
S_F1        equ 3Bh                 ; F1..F8: the graphics options (5.3)
S_F8        equ 42h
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
    mov byte [sh_gen], 0
    mov word [sh_pl], 1 << 8        ; a fighter against a gunship...
    mov byte [sh_ar], FA_DEFAULT    ; ...in the default area
    mov word [sh_gseed], 1234h      ; SYS's seed (18.10: kept, not saved)
    mov word [sh_rseed], 2A17h      ; NEW RUN's galaxy seed (18.17: the same)
    mov word [sh_rsq], 0            ; (and sh_rsx: no run's save pending)
    mov byte [sh_rend], 0
    mov byte [sh_dim], 0
    mov byte [sh_row], 0
    mov byte [sh_nn], 0
    mov byte [sh_nser], 0
    call sh_free                    ; files are legal at the door everywhere
    clc
    retf

; =============================================================================
; TICK - the demo's input. AX = the keys' word, DX = ticks
; =============================================================================
sh_tick:
    mov es, [rr_ctx + RRC_SDS]
    cmp byte [es:RR_DBG_OFF + RRDB_MODE], RRMO_DEMO
    jne .x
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
    cmp dx, [sh_rrc + 20]
    je .tr
    mov bx, 0BAD0h
.tr:
    RR_SVC RRSV_TRACE
.zero:
    xor bx, bx
.set:
    RR_SVC RRSV_SETINP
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

; sh_keys - the frame's key, sh_key. A menu takes one a frame; a fight's
; screen takes every key queued and keeps Esc over F9 over an option's F key
; over the first other
; (the held keys' repeats are in the queue too, and mean nothing here)
sh_keys:
    RR_SVC RRSV_KEY
    mov [sh_key], ax
    cmp byte [sh_mode], RRMO_FLIGHT
    je .all
    cmp byte [sh_mode], RRMO_SYSTEM ; (a system's flying modes: the same)
    je .all
    cmp byte [sh_mode], RRMO_JUMP
    je .all
    cmp byte [sh_mode], RRMO_LANE
    je .all
    cmp byte [sh_mode], RRMO_DEMO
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
; sh_krank - AX = a key -> CL = its rank: Esc 3, F9 and F10 2, an F key 1,
; else 0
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

; --- TITLE -------------------------------------------------------------------
sh_title:
    cmp byte [sh_cfg], 1            ; (the OPTIONS and NEW RUN pages are the
    je sh_config                    ; title's: sh_cfg 1, 2)
    ja sh_newrun
    cmp byte [sh_ent], 0
    jne .on
    mov byte [sh_ent], 1
    call sh_note0
    call sh_screen
    mov si, [sh_lay]
    mov ax, [si + L_THS]
    mov [sh_hs], ax                 ; (hs, vs)
    mov ax, C_TEXT
    call sh_col
    mov si, sh_s_title
    mov bx, [sh_lay]
    mov ax, [bx + L_TY]
    call sh_ctext
    call sh_scale1
    mov ax, C_ALT
    call sh_col
    mov si, sh_s_esc
    mov bx, [sh_lay]
    mov ax, [bx + L_HY]
    call sh_ctext
    call sh_trun                    ; the RUN row and its fact (18.22)
    mov byte [sh_rend], 0
    mov byte [sh_blk], 0FFh
    mov ax, [sh_now]
    mov [sh_idle], ax
.on:
    mov ax, [sh_key]
    or ax, ax
    jz .nk
    mov dx, [sh_now]
    mov [sh_idle], dx
    cmp al, K_ENTER
    jne .o
    mov al, RRMO_SETUP
    jmp sh_mode_go
.o:
    mov dl, al                      ; O: the options page
    or dl, 20h
    cmp dl, 'o'
    jne .n
    mov word [sh_ent], 0100h        ; (sh_ent 0, sh_cfg 1: drawn whole)
    ret
.n:
    cmp dl, 'n'                     ; N: NEW RUN (18.17)
    jne .c
    mov word [sh_ent], 0200h
    ret
.c:
    cmp dl, 'c'                     ; C: CONTINUE, when there is a run to
    jne .e                          ; continue (greyed, nothing: 18.22)
    jmp sh_cont
.e:
    cmp al, K_ESC
    jne .nk
    RR_SVC RRSV_QUIT
    ret
.nk:
    mov ax, [sh_now]
    sub ax, [sh_idle]
    cmp ax, SH_IDLE
    jb .bl
    call sh_demo_go
.bl:
    mov ax, [sh_now]                ; PRESS ENTER, on and off: drawn only
    mov cl, 4                       ; when its state changes
    shr ax, cl
    and al, 1
    cmp al, [sh_blk]
    je .sc
    mov [sh_blk], al
    mov ah, 0
    neg al
    and al, C_HI                    ; on: the prompt; off: the same cells black
    call sh_col
    call sh_scale1
    mov si, sh_s_press
    mov bx, [sh_lay]
    mov ax, [bx + L_PY]
    call sh_ctext
.sc:
    mov ax, [sh_now]                ; the ship on show: a new one every 512
    mov cl, 9                       ; ticks, of the three
    shr ax, cl
    xor dx, dx
    mov bx, 3
    div bx
    mov al, dl
    jmp sh_scene

; --- SETUP -------------------------------------------------------------------
sh_setup:
    cmp byte [sh_ent], 0
    jne .on
    mov byte [sh_ent], 1
    call sh_note0
    call sh_screen
    call sh_scale1
    mov bx, [sh_lay]
    mov ax, [bx + L_HDR]
    cmp ax, 0FFFFh
    je .nh
    push ax
    mov ax, C_ALT
    call sh_col
    pop ax
    mov si, sh_s_skirm
    call sh_ctext
.nh:
    mov ax, C_ALT
    call sh_col
    mov si, sh_s_shint
    mov bx, [sh_lay]
    mov ax, [bx + L_SHY]
    call sh_ctext
    call sh_rows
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
    jmp short .redraw
.k2:
    cmp byte [sh_row], 2            ; the AREA row on SYS: a typed hex digit
    jne .k2b                        ; or R (18.10)
    cmp byte [sh_ar], FA_NPUBLIC + 1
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
    mov cl, 3                       ; choices on the row: three ships...
    cmp bl, 2
    jb .nc
    mov cl, FA_NPUBLIC + 2          ; ...or SHL's areas, KESTREL and SYS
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
.redraw:
    call sh_rows
    call sh_stats
.sc:
    call sh_sel                     ; SI -> the selected ship's preset
    mov al, [si + FSS_model]
    jmp sh_scene
.fly:                               ; THE FIGHT: the scenario, a fresh seed
    call sh_scen0                   ; off the tick counter, and FLT's next
    mov al, [sh_ar]                 ; tick sets it up (RRSNF_NEW)
    cmp al, FA_NPUBLIC              ; THE SYSTEM (17.7, Wave N4): a SYSTEM
    je .sys                         ; flight at its first station, no enemy
    ja .gen
    mov [es:RRST_SCEN + RRSN_AREA], al
    mov al, RRMO_FLIGHT
    jmp sh_mode_go
.sys:
    mov byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET | RRSNF_NEW | RRSNF_SYS
    mov byte [es:RRST_SCEN + RRSN_AREA], 0  ; (FLT's area EMPTY: NAV's sky)
    mov al, RRMO_SYSTEM
    jmp sh_mode_go
.gen:                               ; SYS <seed> (18.10): the same, generated
    mov ax, [sh_gseed]
    mov [es:RRST_SCEN + RRSN_SYSSEED], ax
    mov byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET | RRSNF_NEW | RRSNF_SYS | RRSNF_GEN
    mov byte [es:RRST_SCEN + RRSN_AREA], 0
    mov al, RRMO_SYSTEM
    jmp sh_mode_go

; sh_scen0 - ES = STATE, RRST_SCEN set as every start sets it: SETUP's
; ships, a fresh seed off the tick counter, RRSNF_SET | RRSNF_NEW
sh_scen0:
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [sh_pl]
    mov [es:RRST_SCEN + RRSN_PLAYER], ax
    mov ax, [sh_now]
    or ax, ax
    jnz .sd
    inc ax
.sd:
    mov [es:RRST_SCEN + RRSN_SEED], ax
    mov byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET | RRSNF_NEW
    ret

; sh_hexkey - AL = a typed key, BX -> a seed word (SYS's, NEW RUN's): 0-9
; A-F shift the seed a hex digit left and put this one low, R rolls a new
; one off the tick counter (18.10) -> CF=1 when the seed changed. Clobbers
; AX CX DX
sh_hexkey:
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
; area's row shows the enemy)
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
    mov si, fs_pship0
    or bl, bl
    jz .p
    mov si, fs_eship0
.p:
    add si, ax
    ret

; sh_rows - the two choice lines, the selected one highlighted
sh_rows:
    call sh_scale1
    xor bx, bx
.l:
    push bx
    mov di, sh_tbuf                 ; "YOU   < FIGHTER >"
    push ds
    pop es
    mov al, 6
    mul bl
    add ax, sh_s_you                ; YOU, ENEMY, AREA
    mov si, ax
    mov cx, 6
    rep movsb
    mov ax, '  '
    cmp bl, [sh_row]
    jne .a1
    mov ax, '< '
.a1:
    stosw
    mov al, [sh_pl + bx]
    mov ah, 7
    mul ah
    mov si, sh_names
    cmp bl, 2
    jb .nm
    mov si, fa_names
    cmp byte [sh_ar], FA_NPUBLIC
    jb .nm
    ja .sy
    mov si, sh_s_sys                ; (the SYSTEM's: one name, at index 0)
    xor ax, ax
    jmp short .nm
.sy:
    call sh_sysname                 ; SYS <seed>: its 8 cells
    jmp short .n8
.nm:
    add si, ax
    mov cx, 7                       ; a value's field is 8 cells (18.10)
    rep movsb
    mov al, ' '
    stosb
.n8:
    mov ax, '  '
    cmp bl, [sh_row]
    jne .a2
    mov ax, ' >'
.a2:
    stosw
    mov byte [di], 0
    mov ax, C_TEXT                  ; not selected: white on black
    cmp bl, [sh_row]
    jne .c
    mov ax, C_HI << 8               ; selected: black on cyan
.c:
    call sh_col
    mov si, sh_tbuf
    mov bx, [sh_lay]
    pop dx
    push dx
    mov ax, [bx + L_R0]
    or dl, dl
    jz .y
    mov ax, [bx + L_R1]
    cmp dl, 1
    je .y
    mov ax, [bx + L_R2]
.y:
    call sh_ctext
    pop bx
    inc bx
    cmp bx, 3
    jb .l
    ret

; sh_sysname - 'SYS ' and the seed in four hex digits at ES:DI (8 cells).
; sh_hex4 - DX in four hex digits at ES:DI
sh_sysname:
    mov ax, 'SY'
    stosw
    mov ax, 'S '
    stosw
    mov dx, [sh_gseed]
sh_hex4:
    mov cx, 4
.h:
    push cx
    mov cl, 4
    rol dx, cl
    pop cx
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe .d
    add al, 'A' - '9' - 1
.d:
    stosb
    loop .h
    ret

; sh_stats - the selected ship's five bars and whose they are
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
    push dx
    push ax
    call [sh_stops + bx]            ; AX = its scale's top
    mov cx, ax
    pop ax
    pop dx
    div cx
    cmp ax, [sh_bpx]
    jbe .ln
    mov ax, [sh_bpx]
.ln:
    mov [sh_blen], ax
    mov ax, C_TEXT                  ; the label
    call sh_col
    call sh_scale1
    mov bl, [sh_bi]
    call sh_barxy                   ; AX = y, DX = the label's cell
    push ax
    mov al, [sh_bi]
    mov ah, 7
    mul ah
    add ax, sh_s_labs
    mov si, ax
    pop ax
    call sh_text
    ; the bar
    mov al, C_HI                    ; yours cyan, the enemy's magenta
    cmp byte [sh_row], 0
    je .bc
    mov al, C_ALT
.bc:
    mov ah, 0
    call sh_col
    mov byte [sh_ink2], C_TEXT
    call sh_mask1
    mov bl, [sh_bi]
    call sh_barxy
    mov bx, [sh_lay]
    add dx, 6
    mov cx, [bx + L_BW]
    mov bx, [sh_blen]
    call sh_bar
    inc byte [sh_bi]
    cmp byte [sh_bi], 5
    jae .wh
    jmp .l
.wh:
    ; whose: on the free sixth place
    mov ax, C_ALT
    call sh_col
    call sh_scale1
    mov bl, 5
    call sh_barxy
    mov si, sh_s_yours
    cmp byte [sh_row], 0
    je .w
    mov si, sh_s_theirs
.w:
    jmp sh_text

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
sh_stops:   dw sh_t_speed, sh_t_shield, sh_t_turn, sh_t_hull, sh_t_guns
sh_v_speed:
    mov ax, [si + FSS_speed_max]
    ret
sh_t_speed:
    mov ax, 3800
    ret
sh_v_shield:
    mov ax, [si + FSS_shield_max]
    ret
sh_t_shield:
sh_t_hull:
    mov ax, 280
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
sh_t_turn:
    mov ax, 26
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
sh_t_guns:
    mov ax, 360
    ret

; --- FLIGHT ------------------------------------------------------------------
sh_flight:
    cmp byte [sh_ent], 0
    jne .on
    mov byte [sh_ent], 1
    call sh_note0
    mov byte [sh_res], 0
    mov byte [sh_svq], 0
    mov byte [sh_rsq], 0
    mov ax, [sh_now]                ; (a mode's first frame adds no time to
    mov [sh_clk], ax                ; the run's clock)
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SSCAN], 0  ; (no S from before this screen)
    xor al, al                      ; F10 on a map or in the dock (SCR's,
    xchg al, [es:RRSL + RRSL_SAVE]  ; the link: 18.22): SAVE NOW, here
    or al, al
    jz .on
    mov word [sh_key], S_F10 << 8
.on:
    mov ax, [sh_key]
    or ax, ax                       ; no key (most frames): one test, and no
    jz .k2                          ; option's key is looked for (5.4)
    cmp al, K_ESC
    jne .k1
    mov es, [rr_ctx + RRC_SCENE]    ; an Esc NAV took (it closed a panel:
    cmp byte [es:RRSP + RRSP_HOLD], 0 ; RRSP_HOLD, N6) is not SHL's
    jne .k2
    call sh_inrun                   ; a RUN's Esc saves it and leaves for
    mov al, 1                       ; the title (18.22); a Skirmish's and
    jnc .rsv                        ; SYS's is SETUP, as ever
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
    jmp short .k2
.say:
    call sh_note
    jmp short .k2
.k1b:
    cmp ah, S_F9
    jne .kf
    mov byte [sh_svq], 1
    jmp short .k2
.kf:
    cmp byte [sh_mode], RRMO_FLIGHT ; S in a SKIRMISH (RR_ABI 19, 17.21): the
    jne .kg                         ; enemy's scan - SCR into slot M3 (a held
    mov dl, al                      ; module is no request; a miss is a
    and dl, 0DFh                    ; return door) and the link's RRSL_SSCAN
    cmp dl, 'S'                     ; for its FRAME, which takes it
    jne .kg
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SSCAN], 1
    mov al, RRM_SCR
    RR_SVC RRSV_MODREQ
    jmp short .k2
.kg:
    call sh_fkey                    ; F1, F2: a graphics option (5.3)
.k2:
    call sh_notet
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_NEW | RRSNF_LOAD
    jnz .x                          ; FLT has not set the fight up yet
    call sh_runtk                   ; a run's counters, REGULUS, the save
    jc .x                           ; (a mode asked for)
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
    cmp byte [sh_mode], RRMO_FLIGHT ; a SYSTEM flight's encounter that ends
    je .rs                          ; any way but your death dissolves (12.8):
    cmp al, FRES_LOST               ; the flight goes on (Wave N4)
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
    mov byte [sh_rend], 0           ; (18.22)
    jc .wr
    mov byte [sh_rend], 1
.wr:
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
    jne .no
    clc
    ret
.no:
    stc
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
    add [es:RRST_RUN + RRRN_CLOCK], dx
    adc word [es:RRST_RUN + RRRN_CLOCK + 2], 0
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
    cmp byte [es:RRST_RUN + RRRN_GAL], 0
    je .sv
    mov al, [es:RRST_RUN + RRRN_GAL + 2]
    cmp al, [es:RRST_RUN + RRRN_NODE]
    jne .sv
    cmp byte [sh_res], 0            ; (a death first)
    jne .sv
    mov byte [sh_rend], 2           ; REGULUS: the run is WON (G-S13)
    mov al, RRMO_RESULT
    call sh_mode_go
    stc
    ret
.sv:
    cmp byte [sh_rsq], 0
    je .x
    dec byte [sh_rsq]
    jnz .x
    call sh_ship                    ; the ship as it is, into the block
    mov al, RRRQ_SAVE
    RR_SVC RRSV_RUN
    call sh_rsmsg
    call sh_nhold                   ; (its answer holds the line too)
    cmp byte [sh_rsx], 0
    je .x
    mov al, RRMO_TITLE              ; Esc's: saved, to the title
    call sh_mode_go
    stc
    ret
.x:
    clc
    ret

; sh_rsmsg - RRSV_RUN's answer (CF, AX) -> SI -> its words: RUN SAVED, RUN
; SAVED AT EXIT, RUN SAVE FAILED Enn
sh_rsmsg:
    push ds
    pop es
    mov di, sh_nbuf
    jc .f
    mov si, sh_s_rsaved
    cmp ax, RRSV_DEFER
    jne .c
    mov si, sh_s_rsexit
.c:
    call sh_cpy
    jmp short .z
.f:
    mov si, sh_s_noapp              ; no SYSTEM\APPDATA on the volume: said
    cmp ax, FERR_NOENT              ; plainly - it is built, never made on
    je .c                           ; demand (SPEC.md 19.9; 18.22)
    push ax
    mov si, sh_s_rsfail
    call sh_cpy
    pop ax
    xor ah, ah
    call sh_2dig
.z:
    mov byte [di], 0
    mov si, sh_nbuf
    ret

; --- RESULT ------------------------------------------------------------------
sh_result:
    cmp byte [sh_ent], 0
    jne .on
    mov byte [sh_ent], 1
    call sh_note0
    call sh_screen
    mov bx, [sh_lay]
    mov ax, [bx + L_RM]
    mov [sh_rmy], ax
    cmp byte [sh_rend], 0           ; a RUN's end: its own screen (18.22)
    je .fight
    call sh_rrun
    jmp .on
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
    mov bl, al
    xor bh, bh
    mov al, [sh_rcol + bx]
    mov ah, 0
    call sh_col
    shl bx, 1
    mov si, [sh_rstr + bx]
    mov bx, [sh_lay]
    mov ax, [bx + L_RHS]
    mov [sh_hs], ax
    mov ax, [bx + L_RY]
    call sh_ctext
    call sh_scale1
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
    mov ax, C_TEXT
    call sh_col
    mov si, sh_s_time
    mov bx, [sh_lay]
    mov ax, [bx + L_RT]
    call sh_ctext
    mov ax, C_ALT
    call sh_col
    mov si, sh_s_rhint
    mov bx, [sh_lay]
    mov ax, [bx + L_RH]
    call sh_ctext
.on:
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
    mov ax, [sh_rmy]
    jmp short sh_rmline
.x:
    ret
; sh_rmline - sh_nbuf's message (< 20), AX = y: the result's message line,
; 20 cells centred, opaque
sh_rmline:
    push ax
    mov di, sh_tbuf
    push ds
    pop es
    mov cx, RRSI_NOTEN
    mov al, ' '
    rep stosb
    mov byte [di], 0
    mov si, sh_nbuf
    xor cx, cx
.ln:
    cmp byte [si], 0
    je .lx
    inc si
    inc cx
    jmp short .ln
.lx:
    mov di, RRSI_NOTEN
    sub di, cx
    shr di, 1
    add di, sh_tbuf
    mov si, sh_nbuf
    rep movsb
    mov ax, C_HI
    call sh_col
    call sh_scale1
    mov si, sh_tbuf
    pop ax
    jmp sh_ctext

; sh_rrun - RESULT for a RUN (18.22): the run ENDED - when it is ALIVE, its
; flags (REGULUS if sh_rend says won) and the META award worked out here,
; handed to the spine's RRSV_RUN END with the block - and the file written;
; then KILLED or REGULUS, the run's two summary lines, the save's message
sh_rrun:
    mov es, [rr_ctx + RRC_SDS]      ; META as the record holds it
    push ds
    push es
    push ds
    pop es
    pop ds
    mov si, SR + RRRS_META
    mov di, sh_meta
    mov cx, 8
    rep movsw
    pop ds
    mov es, [rr_ctx + RRC_STATE]
    call sh_ship                    ; the ship as it ended, into the block
    call sh_award                   ; (CX = systems, for the summary)
    mov [sh_rsys], cx
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_ALIVE
    jz .sv                          ; (ended already: paid already)
    and byte [es:RRST_RUN + RRRN_FLAGS], ~RRRNF_ALIVE & 0FFh
    cmp byte [sh_rend], 2
    jne .k
    or byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_REGULUS
.k:
    call sh_award                   ; AX = the award (REGULUS's in it now)
    mov bx, RRMS_DEATHS
    test byte [es:RRST_RUN + RRRN_FLAGS], RRRNF_REGULUS
    jz .k2
    mov bx, RRMS_WINS
.k2:
    mov [sh_meta + RRMS_LAST], ax
    add [sh_meta + RRMS_MERIT], ax
    jnc .m
    mov word [sh_meta + RRMS_MERIT], 0FFFFh
.m:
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
    push ds
    pop es
    mov di, sh_meta
    mov al, RRRQ_END
    jmp short .go
.sv:
    mov al, RRRQ_SAVE
.go:
    RR_SVC RRSV_RUN
    call sh_rsmsg                   ; (into sh_nbuf: the message line's)
    ; the screen
    mov si, sh_s_killed
    mov ax, C_ALT
    cmp byte [sh_rend], 2
    jne .t
    mov si, sh_s_regul
    mov al, C_HI
.t:
    push si
    call sh_col
    pop si
    mov bx, [sh_lay]
    mov ax, [bx + L_RHS]
    mov [sh_hs], ax
    mov ax, [bx + L_RY]
    call sh_ctext
    call sh_scale1
    call sh_rlines
    mov ax, C_TEXT
    call sh_col
    mov si, sh_rl1
    mov bx, [sh_lay]
    mov ax, [bx + L_RS1]
    call sh_ctext
    mov si, sh_rl2
    mov bx, [sh_lay]
    mov ax, [bx + L_RS2]
    call sh_ctext
    mov ax, C_ALT
    call sh_col
    mov si, sh_s_rrhint
    mov bx, [sh_lay]
    mov ax, [bx + L_RSH]
    call sh_ctext
    mov bx, [sh_lay]
    mov ax, [bx + L_RSM]
    mov [sh_rmy], ax
    jmp sh_rmline

; sh_ship - ES = STATE: the SHIP RECORD (run_ship, 18.22; rrgal.ship_record)
; from FLT's block, before every RRSV_RUN: set, the flight's class, hull,
; shield, energy, the mounts' rounds, flares. Clobbers AX
sh_ship:
    mov ah, [es:RRST_SCEN + RRSN_PLAYER]
    mov al, 1
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_SET], ax
    mov ax, [es:FS_phull]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_HULL], ax
    mov ax, [es:FS_pshield]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_SHIELD], ax
    mov ax, [es:FS_penergy]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_ENERGY], ax
    mov ax, [es:FS_pammo]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_AMMO], ax
    mov al, [es:FS_pflare]
    mov [es:RRST_RUN + RRRN_SHIP + RRSH_FLARES], al
    ret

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
    mov ax, RRMT_SYS
    mul cx
    mov di, ax
    mov bx, dx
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
    jz .x
    mov ax, 0FFFFh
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
    mov si, sh_s_merit
    call sh_cpy
    mov ax, [sh_meta + RRMS_LAST]
    call sh_dec
    mov byte [di], 0
    pop es
    ret

; --- DEMO --------------------------------------------------------------------
sh_demo:
    cmp byte [sh_ent], 0
    jne .on
    mov byte [sh_ent], 1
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
    cmp word [sh_rrc], 'RR'
    jne .x
    cmp word [sh_rrc + 2], 'C1'
    jne .x
    cmp word [sh_rrc + 6], FSIM_VER
    jne .x
    cmp word [sh_rrc + 12], FSIM_START  ; (.RRC format 2: both blocks)
    jne .x
    mov es, [rr_ctx + RRC_STATE]
    mov si, sh_rrc + 32
    mov di, RRST_RSTART
    mov cx, FSIM_START
    cld
    rep movsb
    add si, [sh_rrc + 26]           ; (past a system record: 17.14)
    or byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_LOAD
    mov al, [sh_ar]                 ; (the area is cosmetic: the one chosen;
    cmp al, FA_NPUBLIC              ; SYS shows as KESTREL does)
    jbe .ar
    mov al, FA_NPUBLIC
.ar:
    mov [es:RRST_SCEN + RRSN_AREA], al
    mov [sh_dp], si
    add si, [sh_rrc + 22]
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
    cmp byte [sh_ent], 0
    jne .on
    mov byte [sh_ent], 1
    call sh_note0
    call sh_screen
    call sh_scale1
    mov bx, [sh_lay]
    mov ax, [bx + L_HDR]
    cmp ax, 0FFFFh
    je .nh
    push ax
    mov ax, C_ALT
    call sh_col
    pop ax
    mov si, sh_s_opts
    call sh_ctext
.nh:
    mov ax, C_ALT
    call sh_col
    mov si, sh_s_ohint
    mov bx, [sh_lay]
    mov ax, [bx + L_CHY]
    call sh_ctext
    jmp short .rd
.on:
    mov ax, [sh_key]
    or ax, ax
    jz .sc
    cmp al, K_ESC
    jne .k1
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
    mov si, ax
    call sh_otog
.rd:
    call sh_orows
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

; sh_orows - the options' lines: "F1 BACKDROP INTERLACE  < ON  >"
sh_orows:
    call sh_scale1
    xor bx, bx
.l:
    push bx
    mov al, SH_OSZ
    mul bl
    add ax, sh_otab
    mov si, ax
    push ds
    pop es
    mov di, sh_tbuf
    mov ax, '  '                    ; its F key, or none
    mov cl, [si + 1]
    or cl, cl
    jz .nk
    mov al, 'F'
    mov ah, cl
    sub ah, S_F1 - '1'
.nk:
    stosw
    mov al, ' '
    stosb
    push si
    mov si, [si + 2]
    mov cx, SH_OLAB
    rep movsb
    pop si
    mov ax, '  '
    cmp bl, [sh_orow]
    jne .a1
    mov ax, '< '
.a1:
    stosw
    call sh_oval                    ; DX -> its value's three characters
    push si
    mov si, dx
    push ds
    pop es
    movsw
    movsb
    pop si
    mov ax, '  '
    cmp bl, [sh_orow]
    jne .a2
    mov ax, ' >'
.a2:
    stosw
    mov byte [di], 0
    mov ax, C_TEXT                  ; not selected: white on black
    cmp bl, [sh_orow]
    jne .c
    mov ax, C_HI << 8               ; selected: black on cyan
.c:
    call sh_col
    mov bx, [sh_lay]
    mov al, [bx + L_CP]
    pop dx
    push dx
    mul dl
    add ax, [bx + L_C0]
    mov si, sh_tbuf
    call sh_ctext
    pop bx
    inc bx
    cmp bx, SH_NOPT
    jb .l
    ret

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
    call sh_oval
    mov si, dx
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
    RR_SVC RRSV_OPTSET
    ret
; sh_oval - SI -> an option's row -> DX -> its value's three characters
sh_oval:
    call sh_oget
    mov dx, [si + 6]
    or al, al
    jz .x
    add dx, 3
.x:
    ret

; --- NEW RUN (REGULUS-SPEC 18.17): the title's third page --------------------
; N on the title. The galaxy's seed, typed (0-9 A-F) or rolled (R) as SETUP's
; SYS row's is; Enter starts the run - a SYSTEM flight at the galaxy's home
; node, NAV generating both (RRSNF_RUN); Esc the title again. The view shows
; the ship SETUP's YOU row last chose
sh_newrun:
    cmp byte [sh_ent], 0
    jne .on
    mov byte [sh_ent], 1
    call sh_note0
    call sh_screen
    call sh_scale1
    mov ax, C_ALT
    call sh_col
    mov si, sh_s_nrhint
    mov bx, [sh_lay]
    mov ax, [bx + L_CHY]
    call sh_ctext
    mov ax, C_TEXT
    call sh_col
    mov si, sh_s_nrun
    mov bx, [sh_lay]
    mov ax, [bx + L_C0]
    call sh_ctext
    jmp short .rd
.on:
    mov ax, [sh_key]
    or ax, ax
    jz .sc
    cmp al, K_ESC
    jne .k1
    mov word [sh_ent], 0            ; the title, drawn whole
    mov ax, [sh_now]
    mov [sh_idle], ax
    ret
.k1:
    cmp al, K_ENTER
    je .go
    mov bx, sh_rseed
    call sh_hexkey
    jnc .sc
.rd:
    push ds                         ; "GALAXY < 2A17 >", selected
    pop es
    mov di, sh_tbuf
    mov si, sh_s_gal
    mov cx, 9
    rep movsb
    mov dx, [sh_rseed]
    call sh_hex4
    mov ax, ' >'
    stosw
    mov byte [di], 0
    mov ax, C_HI << 8
    call sh_col
    mov si, sh_tbuf
    mov bx, [sh_lay]
    mov al, [bx + L_CP]
    shl al, 1
    xor ah, ah
    add ax, [bx + L_C0]
    call sh_ctext
.sc:
    mov al, FSS_SIZE                ; the ship on show: YOU's
    mul byte [sh_pl]
    mov si, ax
    mov al, [fs_pship0 + si + FSS_model]
    jmp sh_scene
.go:                                ; THE RUN: as SYS (18.10), and RRSNF_RUN
    call sh_scale1                  ; GENERATING... over the hint, opaque and
    mov ax, C_ALT                   ; as wide, so 18.18's pause says what it
    call sh_col                     ; is (18.19)
    mov si, sh_s_nrgen
    mov bx, [sh_lay]
    mov ax, [bx + L_CHY]
    call sh_ctext
    mov byte [sh_cfg], 0            ; with the galaxy's seed (NAV: 18.17)
    call sh_scen0
    mov ax, [sh_rseed]
    mov [es:RRST_SCEN + RRSN_SYSSEED], ax
    mov byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET | RRSNF_NEW | RRSNF_SYS | RRSNF_RUN
    mov byte [es:RRST_SCEN + RRSN_AREA], 0
    jmp sh_rungo

; --- THE TITLE'S RUN ROW (REGULUS-SPEC 18.22) -------------------------------
; sh_live - ES = the spine's segment: CF=0 when its RUN RECORD holds a LIVE
; run (a file the fence kept, state RS_LIVE)
SR          equ RR_RUN_OFF + RRRS_REC   ; the file's bytes in the spine
sh_live:
    mov es, [rr_ctx + RRC_SDS]
    cmp byte [es:RR_RUN_OFF], RRRW_OK
    jne .no
    cmp byte [es:SR + RRRS_STATE], RRS_LIVE
    jne .no
    clc
    ret
.no:
    stc
    ret

; sh_trun - the RUN row, `C CONTINUE   N NEW RUN` - CONTINUE greyed when
; there is no live run - and under it the FACT (rrgal.title_fact)
sh_trun:
    call sh_scale1
    call sh_live
    sbb al, al                      ; 0FFh: greyed
    mov [sh_dim], al
    mov ax, C_TEXT
    call sh_col
    mov dx, [sh_cells]
    sub dx, 22
    sar dx, 1
    push dx
    mov si, sh_s_cont
    mov bx, [sh_lay]
    mov ax, [bx + L_RN]
    call sh_text
    mov byte [sh_dim], 0
    pop dx
    add dx, 10
    mov si, sh_s_newr
    mov bx, [sh_lay]
    mov ax, [bx + L_RN]
    call sh_text
    call sh_fact
    mov ax, C_ALT
    call sh_col
    mov si, sh_fbuf
    mov bx, [sh_lay]
    mov ax, [bx + L_RF]
    jmp sh_ctext

; sh_fact - the fact line into sh_fbuf, centred in SH_FACTN cells: the live
; run's seed, node and lanes, or why there is none (rrgal.title_fact)
sh_fact:
    mov es, [rr_ctx + RRC_SDS]      ; (what it needs, out of the spine)
    mov al, [es:RR_RUN_OFF]
    mov ah, [es:SR + RRRS_STATE]
    mov [sh_rwhy], ax
    mov ax, [es:SR + RRRS_RUN + RRRN_GSEED]
    mov [sh_rgs], ax
    mov ax, [es:SR + RRRS_RUN + RRRN_JUMPS]
    mov [sh_rjm], ax
    push ds
    push es
    push ds
    pop es
    pop ds
    mov si, SR + RRRS_NAME
    mov di, sh_rnm
    movsw
    movsw
    movsw
    movsw
    pop ds
    mov di, sh_fraw
    mov ax, [sh_rwhy]
    mov si, sh_s_fnone
    cmp al, RRRW_NONE
    je .cp
    mov si, sh_s_fbad
    cmp al, RRRW_BAD
    je .cp
    mov si, sh_s_ferr
    cmp al, RRRW_OK
    jne .cp
    mov si, sh_s_fkill
    cmp ah, RRS_KILLED
    je .cp
    mov si, sh_s_fwon
    cmp ah, RRS_WON
    je .cp
    mov si, sh_s_gal                ; GALAXY 2A17  AT NOMAR  JUMPS 3
    mov cx, 7
    rep movsb
    mov dx, [sh_rgs]
    call sh_hex4
    mov si, sh_s_at
    call sh_cpy
    mov si, sh_rnm
    mov cx, 8
.nm:
    lodsb
    or al, al
    jz .nd
    stosb
    loop .nm
.nd:
    mov si, sh_s_jumps
    call sh_cpy
    mov ax, [sh_rjm]
    call sh_dec
    jmp short .z
.cp:
    call sh_cpy
.z:
    mov cx, di
    sub cx, sh_fraw                 ; (36 at most: a name is 8)
    mov di, sh_fbuf
    push cx
    mov cx, SH_FACTN
    mov al, ' '
    rep stosb
    mov byte [di], 0
    pop cx
    mov di, SH_FACTN
    sub di, cx
    shr di, 1
    add di, sh_fbuf
    mov si, sh_fraw
    rep movsb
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

; sh_cont - C on the title: CONTINUE (18.22) - the record's run into STATE
; (RRSV_RUN's CONT), GENERATING... over the fact, and the flight asked for
; as NEW RUN's with RRSNF_CONT: NAV makes the galaxy and the node's system
sh_cont:
    call sh_live
    jc .x
    mov al, RRRQ_CONT
    RR_SVC RRSV_RUN
    jc .x
    push ax
    call sh_scale1
    mov ax, C_ALT
    call sh_col
    mov si, sh_s_fgen
    mov bx, [sh_lay]
    mov ax, [bx + L_RF]
    call sh_ctext
    call sh_scen0
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS] ; the saved ship's class
    cmp byte [es:RRST_RUN + RRRN_SHIP + RRSH_SET], 1 ; (rrgal.ship_class:
    jne .c0                         ; a SET record's class under the count,
    cmp al, FS_NSHIP                ; else SETUP's YOU row; FLT applies the
    jae .c0                         ; rest, fl_shipin)
    mov [es:RRST_SCEN + RRSN_PLAYER], al
.c0:
    pop ax
    mov [es:RRST_SCEN + RRSN_SYSSEED], ax
    mov byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET | RRSNF_NEW | RRSNF_SYS | RRSNF_RUN | RRSNF_CONT
    mov byte [es:RRST_SCEN + RRSN_AREA], 0
    jmp sh_rungo
.x:
    ret

; sh_rungo - NEW RUN's and CONTINUE's way into the flight (18.17, 18.22):
; slot M2 EMPTIED first, then SYSTEM asked for - so the mode change LOADS
; NAV and its INIT makes the galaxy and the node's system (nv_reinit) BEFORE
; the cockpit's first draw (rr_setmode: the loads, then rr_video), with the
; page and its GENERATING... still on the glass. A NAV left in M2 by an
; earlier flight would make them in its first TICK instead, over an empty
; cockpit. Both requests are queued, in order (rr_requests)
sh_rungo:
    mov al, RRQ_UNLOAD | RRS_M2
    RR_SVC RRSV_MODREQ
    mov al, RRMO_SYSTEM
    jmp sh_mode_go

sh_mode_go:                         ; AL = a mode: asked for, carried out at
    RR_SVC RRSV_MODEREQ             ; the frame's end
    ret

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
    inc byte [sh_nser]              ; SHL's serials are 1..7Fh: NAV's (the
    and byte [sh_nser], 7Fh         ; message line, 17.6) have bit 7, and
    jnz .s                          ; sh_notet expires only SHL's own
    inc byte [sh_nser]
.s:
    mov al, [sh_nser]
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
    cmp [es:RRST_REC + RRSR_NCK], ax
    jb .n
.y:
    clc
    ret
.n:
    stc
    ret

; sh_save - AL = 1: may answer SV_PEND (a checkpoint still being worked out,
; ask again next frame); 0: truncate to the last checkpoint instead. Out AX =
; nn (saved), SV_DEFER + nn (kept for the exit), or SV_*
sh_save:
    mov [sh_swait], al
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
    cmp al, FEVT_SYSREC             ; EVT_SYSREC: the system arrived in, in
    jne .ev                         ; parts (sh_sysrec)
    call sh_sysrec
    jmp short .rec
.ln:
    xor al, al
    stosb
    mov al, FEVT_LANE
    stosb
    mov al, 2
    stosb
    mov al, ah
    stosb
    mov al, [sh_inw]
    and al, 7Fh
    stosb
    jmp short .rec
.ev:
    xor al, al
    stosb
    mov ax, [sh_inw]
    stosb
    mov al, 1
    stosb
    mov al, ah
    stosb
    jmp short .rec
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
    mov al, [es:RRST_REC + RRSR_ENEMY]
    cmp word [sh_ylen], 0           ; a SYSTEM flight's: no enemy (17.14)
    je .hd
    mov al, 0FFh
.hd:
    mov [sh_sbuf + 10], ax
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
    RR_SVC RRSV_FWRITE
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
.x:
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
    xor al, al
    stosb
    mov al, FEVT_SYSREC
    stosb
    mov al, cl
    inc al
    stosb
    mov al, bl
    stosb
    inc bl
    push ds
    mov ds, dx
    cld
    rep movsb
    pop ds
    pop cx
    jmp short .p
.x:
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
    RR_SVC RRSV_FREAD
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
    push ax                         ; "SAVE FAILED E05"
    mov si, sh_s_fail
    call sh_cpy
    pop ax
    xor ah, ah
    call sh_2dig
    jmp short .z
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
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSC_FLAGS], RRSF_EXT
    mov byte [es:RRSC_NOBJ], 1
    inc word [es:RRSC_SEQ]
    mov [es:RRSC_OBJ + RRSO_MODEL], al
    mov byte [es:RRSC_OBJ + RRSO_LEVEL], 0
    xor ax, ax
    mov [es:RRSC_OBJ + RRSO_CENTRE], ax
    mov [es:RRSC_OBJ + RRSO_CENTRE + 2], ax
    mov [es:RRSC_BD + RRSB_KIND], ax    ; no backdrop (KIND, NBLOB)
    mov byte [es:RRSC_NLINE], 0
    mov byte [es:RRSC_NDUST], 16
    mov [es:RRSC_YAW], ax
    mov [es:RRSC_PITCH], ax
    mov [es:RRSC_ROLL], ax
    mov word [es:RRSC_MOVE], 3      ; drifting forward through the dust
    mov word [es:RRSC_LIGHT], -7318 ; rrrender DEFAULT_LIGHT
    mov word [es:RRSC_LIGHT + 2], -12197
    mov word [es:RRSC_LIGHT + 4], -8131
    mov ax, SH_DIST
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
    mov [es:RRSC_OBJ + RRSO_RANGE], ax
    mov ax, [sh_now]
    shr ax, 1                       ; a turn in 512 ticks: 14 s
    call sh_sin
    mov [sh_s], ax
    mov ax, [sh_now]
    shr ax, 1
    add al, 64
    call sh_sin
    mov [sh_c], ax
%define B(i) (RRSC_OBJ + RRSO_BASIS + (i) * 2)
    mov ax, [sh_c]
    mov [es:B(0)], ax
    mov ax, [sh_s]
    mov bx, SH_TILT_S
    call sh_m14
    mov [es:B(1)], ax
    mov ax, [sh_s]
    mov bx, SH_TILT_C
    call sh_m14
    neg ax
    mov [es:B(2)], ax
    mov word [es:B(3)], 0
    mov word [es:B(4)], SH_TILT_C
    mov word [es:B(5)], SH_TILT_S
    mov ax, [sh_s]
    mov [es:B(6)], ax
    mov ax, [sh_c]
    mov bx, SH_TILT_S
    call sh_m14
    neg ax
    mov [es:B(7)], ax
    mov ax, [sh_c]
    mov bx, SH_TILT_C
    call sh_m14
    mov [es:B(8)], ax
    ret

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
    mov ax, bx
    ret

; sh_m14 - AX * BX >> 14 (s2.14). Clobbers DX
sh_m14:
    imul bx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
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

; sh_page2 - ES = the second display page (RRG_VSEG1: a segment, never a
; sum - REGULUS-SPEC 3 rule 4)
sh_page2:
    mov es, [G(RRG_VSEG1)]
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

; sh_clr - AX = the first row, CX = rows, DX = the first cell, BX = cells:
; black. On a mode that flips (RRG_VSEG1, REGULUS-SPEC 8.3) on both pages.
sh_clr:
    mov es, [G(RRG_VSEG)]
    cmp word [G(RRG_VSEG1)], 0
    je sh_clr1
    push ax
    push cx
    push dx
    call sh_clr1
    pop dx
    pop cx
    pop ax
    call sh_page2
sh_clr1:
    or bx, bx
    jz .x
    jcxz .x
.r:
    RR_SNDPOLL                      ; (a row: the sound keeps time, 14.2)
    push ax
    push cx
    push dx
    call sh_lineoff
    pop dx
    call sh_cellx
    mov cx, bx
    cmp byte [sh_bpc], 1
    je .o
    shl cx, 1
.o:
    xor al, al
    cld
    rep stosb
    pop cx
    pop ax
    inc ax
    loop .r
.x:
    ret

; sh_put - one row: AX = y, DX = the first cell, CX = cells, SI -> the INK
; mask (a bit a pixel), BP -> a second ink's mask (0 = none). Each pixel is
; sh_ink where the first is set, else sh_ink2 where the second is, else the
; paper. Clobbers every register but DS. Both pages on a mode that flips.
sh_put:
    mov es, [G(RRG_VSEG)]
    cmp word [G(RRG_VSEG1)], 0
    je sh_put1
    push ax
    push cx
    push dx
    push si
    push bp
    call sh_put1
    pop bp
    pop si
    pop dx
    pop cx
    pop ax
    call sh_page2
sh_put1:
    RR_SNDPOLL                      ; (a row: the sound keeps time, 14.2)
    push cx
    push dx
    call sh_lineoff
    pop dx
    call sh_cellx
    pop cx
    jcxz .x
    cld
.cell:
    lodsb                           ; AL = the ink mask
    xor ah, ah
    or bp, bp
    jz .nb
    mov ah, [ds:bp]                 ; AH = the second's
    inc bp
.nb:
    cmp byte [sh_bpc], 1
    jne .two
    mov dl, al                      ; 1bpp: (A & I) | (~A & B & I2) | (~(A|B) & P)
    and dl, [sh_mi]
    mov dh, al
    not dh
    and dh, ah
    and dh, [sh_mi2]
    or dl, dh
    or al, ah
    not al
    and al, [sh_mp]
    or al, dl
    stosb
    loop .cell
.x:
    ret
.two:                               ; 2bpp: a pixel at a time
    mov dl, 8
    xor bx, bx
.px:
    shl bx, 1
    shl bx, 1
    shl al, 1                       ; CF = the ink's bit
    jc .i1
    shl ah, 1                       ; CF = the second ink's
    jc .i2
    or bl, [sh_pap]
    jmp short .pn
.i1:
    shl ah, 1                       ; (kept in step)
    or bl, [sh_ink]
    jmp short .pn
.i2:
    or bl, [sh_ink2]
.pn:
    dec dl
    jnz .px
    mov al, bh
    stosb
    mov al, bl
    stosb
    loop .cell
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
.m:
    neg al                          ; 0 -> 0, else CF: 0FFh
    sbb al, al
    ret

sh_scale1:                          ; text at its own size
    mov word [sh_hs], 0101h
    ret

; sh_ctext - DS:SI -> a NUL-ended string, AX = y: centred across the screen
sh_ctext:
    push ax
    xor cx, cx
    mov bx, si
.l:
    cmp byte [bx], 0
    je .n
    inc bx
    inc cx
    jmp short .l
.n:
    mov al, [sh_hs]
    mul cl
    mov dx, [sh_cells]
    sub dx, ax
    sar dx, 1
    pop ax
;   (falls into sh_text)

; sh_text - DS:SI -> a NUL-ended string, AX = y, DX = the first cell; scaled
; by sh_hs across and sh_vs down; the colours of sh_ink. Each glyph row is
; built into a 1bpp row (sh_ba), each source pixel sh_hs times, and put
; sh_vs times
sh_text:
    mov [sh_ty], ax
    mov [sh_tx], dx
    mov [sh_ts], si
    mov word [sh_r], 0
.row:
    mov si, [sh_ts]
    mov di, sh_ba
    xor bx, bx                      ; BL = the byte being built, BH = its bits
.ch:
    lodsb
    or al, al
    jz .flush
    cmp al, 'a'
    jb .u
    cmp al, 'z'
    ja .u
    sub al, 32
.u:
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .g
    mov al, '?' - RR_GLYPH_FIRST
.g:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    add ax, [sh_r]
    push bx
    push ds
    mov bx, ax
    mov ds, [rr_ctx + RRC_TABLES]
    mov dl, [bx + RR_GLYPH_OFF]     ; DL = the glyph's row (TABLES': 13.4)
    pop ds
    pop bx
    cmp byte [sh_glf], 0
    jne .gd
    xor dl, dl
.gd:
    mov dh, 8
.bit:
    shl dl, 1
    sbb al, al                      ; AL = the pixel, 0 or 0FFh
    mov cl, [sh_hs]
.rep:
    mov ah, al
    and ah, 1
    shl bl, 1
    or bl, ah
    inc bh
    cmp bh, 8
    jne .nr
    mov [di], bl
    inc di
    xor bh, bh
.nr:
    dec cl
    jnz .rep
    dec dh
    jnz .bit
    jmp short .ch
.flush:
    sub di, sh_ba
    mov [sh_tn], di
    cmp byte [sh_dim], 0            ; GREYED (18.22): the row ANDed with a
    je .nd                          ; checkerboard, 55h and AAh by turns - a
    mov cx, di                      ; 1bpp card has no grey (SPEC.md 39.4)
    jcxz .nd
    mov si, sh_ba
    mov al, 55h
    test byte [sh_r], 1
    jz .dm
    mov al, 0AAh
.dm:
    and [si], al
    inc si
    loop .dm
.nd:
    mov al, [sh_r]
    mul byte [sh_vs]
    add ax, [sh_ty]
    mov [sh_y], ax
    mov al, [sh_vs]
    mov [sh_v], al
.put:
    mov ax, [sh_y]
    mov dx, [sh_tx]
    mov cx, [sh_tn]
    mov si, sh_ba
    xor bp, bp
    call sh_put
    inc word [sh_y]
    dec byte [sh_v]
    jnz .put
    inc word [sh_r]
    cmp word [sh_r], 8
    jb .row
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
    jge .f
    push cx                         ; partial: the high AL bits
    mov cl, 8
    sub cl, al
    mov al, 0FFh
    shl al, cl
    pop cx
    jmp short .w
.f:
    mov al, 0FFh
    jmp short .w
.e:
    xor al, al
.w:
    mov [di], al
    not al
    mov ah, al
    and al, 55h
    mov [di + SH_BUFN], al          ; (sh_bb follows sh_ba, sh_bb2 sh_bb)
    and ah, 0AAh
    mov [di + SH_BUFN * 2], ah
    inc di
    add dx, 8
    loop .c
    mov byte [sh_v], 0
.row:
    mov al, [sh_v]
    mov si, sh_zero
    mov bp, sh_zero
    cmp al, 1
    jb .p
    cmp al, 5
    ja .p
    mov si, sh_ba
    mov bp, sh_bb
    test al, 1
    jnz .p
    mov bp, sh_bb2                  ; (the dither's other phase)
.p:
    mov ax, [sh_y]
    mov dx, [sh_tx]
    mov cx, [sh_tn]
    call sh_put
    inc word [sh_y]
    inc byte [sh_v]
    cmp byte [sh_v], 8
    jb .row
    ret

; sh_screen - a shell screen begins: everything round the view black, and a
; frame one pixel outside it. The view is never touched
sh_screen:
    call sh_geom
    mov ax, [G(RRG_VY)]
    mov [sh_vy], ax
    dec ax
    mov cx, ax                      ; rows above the frame
    xor ax, ax
    xor dx, dx
    mov bx, [sh_cells]
    call sh_clr
    mov ax, [G(RRG_VY)]             ; beside the view and the frame
    dec ax
    mov cx, [G(RRG_VH)]
    inc cx
    inc cx
    xor dx, dx
    mov bx, [sh_vxc]
    dec bx
    push ax
    push cx
    call sh_clr
    pop cx
    pop ax
    mov dx, [sh_vxc]
    add dx, [sh_vwc]
    inc dx
    mov bx, [sh_cells]
    sub bx, dx
    call sh_clr
    mov ax, [G(RRG_VY)]             ; below
    add ax, [G(RRG_VH)]
    inc ax
    mov cx, [G(RRG_SH)]
    sub cx, ax
    xor dx, dx
    mov bx, [sh_cells]
    call sh_clr
    ; the frame
    mov ax, C_HI
    call sh_col
    push ds
    pop es
    mov di, sh_ba
    mov al, 01h
    stosb
    mov cx, [sh_vwc]
    mov al, 0FFh
    rep stosb
    mov al, 80h
    stosb
    mov ax, [G(RRG_VY)]
    dec ax
    call .hl
    mov ax, [G(RRG_VY)]
    add ax, [G(RRG_VH)]
    call .hl
    mov ax, [G(RRG_VY)]
    mov [sh_y], ax
    mov cx, [G(RRG_VH)]
.sd:
    push cx
    mov ax, [sh_y]
    mov dx, [sh_vxc]
    dec dx
    mov cx, 1
    mov si, sh_f01
    xor bp, bp
    call sh_put
    mov ax, [sh_y]
    mov dx, [sh_vxc]
    add dx, [sh_vwc]
    mov cx, 1
    mov si, sh_f80
    xor bp, bp
    call sh_put
    inc word [sh_y]
    pop cx
    loop .sd
    ret
.hl:
    mov dx, [sh_vxc]
    dec dx
    mov cx, [sh_vwc]
    inc cx
    inc cx
    mov si, sh_ba
    xor bp, bp
    jmp sh_put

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
sh_lcga:                            ; 320x200: below the view, rows 138..199
    dw 140, 0202h, 177, 189
    dw 139, 148, 166, 8, 2, 21, 11, 191, 0FFFFh ; (2 + 17 + 2 + 17 + 2 cells)
    dw 144, 0202h, 166, 176, 188
    dw 157
    dw 139, 8, 192                  ; (six lines of 30 cells: 40 px margins)
    dw 158, 167, 162, 171, 180, 190
sh_lherc:                           ; 720x348: rows 226..347
    dw 236, 0304h, 300, 318
    dw 230, 242, 272, 14, 14, 47, 20, 324, 4
    dw 240, 0304h, 282, 298, 318
    dw 254
    dw 236, 15, 332
    dw 274, 286, 278, 290, 302, 318

sh_s_title: db 'REGULUS RUN', 0
sh_s_press: db 'PRESS ENTER', 0
sh_s_esc:   db 'ENTER SKIRMISH  O OPTIONS  ESC QUITS', 0
sh_s_cont:  db 'C CONTINUE', 0     ; the RUN row (18.22): 10 cells...
sh_s_newr:  db '   N NEW RUN', 0   ; ...and 12, centred as one of 22
sh_s_fnone: db 'NO SAVED RUN', 0   ; the fact under it (rrgal.title_fact)
sh_s_fbad:  db 'SAVED RUN REFUSED', 0
sh_s_ferr:  db 'SAVED RUN NOT READ', 0
sh_s_fkill: db 'LAST RUN: KILLED', 0
sh_s_fwon:  db 'LAST RUN: REGULUS REACHED', 0
sh_s_fgen:  db '            GENERATING...           ', 0 ; (SH_FACTN)
sh_s_at:    db '  AT ', 0
sh_s_jumps: db '  JUMPS ', 0
sh_s_sys2:  db '  SYSTEMS ', 0
sh_s_kills: db 'KILLS ', 0
sh_s_rtime: db '  TIME ', 0
sh_s_merit: db '  MERIT +', 0
sh_s_killed: db 'KILLED', 0
sh_s_regul: db 'REGULUS', 0
sh_s_rrhint: db 'ENTER TITLE  F9 SAVE FLIGHT', 0
sh_s_rsave: db 'SAVING RUN', 0      ; the run's notes (18.22)
sh_s_rsaved: db 'RUN SAVED', 0
sh_s_rsexit: db 'RUN SAVED AT EXIT', 0
sh_s_rsfail: db 'RUN SAVE FAILED E', 0
sh_s_noapp: db 'NO SYSTEM\APPDATA', 0  ; (FERR_NOENT: no folder to save in)
sh_s_norun: db 'NOT IN A RUN', 0
sh_s_nolane: db 'SAVE AFTER THE LANE', 0 ; (F10 in a lane: Esc saves there)
sh_s_nrun:  db 'NEW RUN', 0
sh_s_gal:   db 'GALAXY < '          ; (9: the seed's four digits follow)
sh_s_nrhint: db '0-F R SEED  ENTER FLY  ESC BACK', 0
sh_s_nrgen:  db '         GENERATING...         ', 0
sh_s_skirm: db 'SKIRMISH SETUP', 0
sh_s_sys:   db 'KESTREL'            ; the SETUP's SYSTEM choice (7 cells, and a
                                    ; space: 18.10's 8)
sh_s_shint: db 'ARROWS CHOOSE  ENTER FLY  ESC BACK', 0
sh_s_rhint: db 'ENTER NEW FIGHT  F9 SAVE FLIGHT', 0
sh_s_you:   db 'YOU   '             ; (sh_rows: 6 bytes a row's label)
sh_s_enemy: db 'ENEMY '
sh_s_area:  db 'AREA  '
sh_names:   db 'FIGHTER', 'GUNSHIP', 'RAIDER '
sh_s_labs:  db 'SPEED ', 0, 'SHIELD', 0, 'TURN  ', 0, 'HULL  ', 0, 'GUNS  ', 0
sh_s_yours: db 'YOUR SHIP  ', 0
sh_s_theirs: db 'THE ENEMY  ', 0
sh_s_time:  db 'FIGHT TIME 00:00', 0
sh_rstr:    dw sh_s_r0, sh_s_r1, sh_s_r2, sh_s_r3, sh_s_r4
sh_rcol:    db C_TEXT, C_TEXT, C_ALT, C_HI, C_HI
sh_s_r0:    db 'FIGHT OVER', 0
sh_s_r1:    db 'YOU WON', 0
sh_s_r2:    db 'DESTROYED', 0
sh_s_r3:    db 'ENEMY ESCAPED', 0
sh_s_r4:    db 'CONTACT LOST', 0
sh_s_demo:  db 'DEMO - PRESS A KEY', 0
sh_s_pend:  db 'SAVING', 0
sh_s_none:  db 'NOTHING TO SAVE', 0
sh_s_noname: db 'NO FREE NAME', 0
sh_s_fail:  db 'SAVE FAILED E', 0
sh_s_saved: db 'FLIGHT SAVED ', 0
sh_s_exit:  db 'SAVED AT EXIT ', 0
sh_fname:   db 'FLIGHT00.RRC', 0
; THE OPTIONS (REGULUS-SPEC 15.7): a row each - db the RRO_*, db its F key's
; scan code (0: none, not a graphics option), dw its line's label (SH_OLAB
; cells), dw the note's words, dw its two values (three characters each)
SH_OSZ      equ 8
SH_OLAB     equ 19
sh_otab:    db RRO_ILACE, S_F1
            dw sh_s_o0, sh_s_n0, sh_s_offon
            db RRO_DUST, S_F1 + 1
            dw sh_s_o1, sh_s_n1, sh_s_dust
            db RRO_SOUND, 0
            dw sh_s_o2, 0, sh_s_offon
            db RRO_MUSIC, 0
            dw sh_s_o3, 0, sh_s_offon
            db RRO_NOFACE, S_F1 + 2     ; F3: 0 = ON (an old file's byte)
            dw sh_s_o4, sh_s_n4, sh_s_onoff
            db RRO_FACET, S_F1 + 3      ; F4: a nebula's fewer sides (5.3)
            dw sh_s_o5, sh_s_n5, sh_s_offon
SH_NOPT     equ ($ - sh_otab) / SH_OSZ
sh_s_o0:    db 'BACKDROP INTERLACE '
sh_s_o1:    db 'STAR DUST          '
sh_s_o2:    db 'SOUND              '
sh_s_o3:    db 'MUSIC              '
sh_s_o4:    db 'PORTRAITS, COMMS   '
sh_s_o5:    db 'FAST NEBULA        '
sh_s_n0:    db 'INTERLACE ', 0
sh_s_n1:    db 'STAR DUST ', 0
sh_s_n4:    db 'PORTRAITS ', 0
sh_s_n5:    db 'FAST NEBULA ', 0
sh_s_offon: db 'OFFON '
sh_s_onoff: db 'ON OFF'
sh_s_dust:  db '16 12 '
sh_s_opts:  db 'OPTIONS', 0
sh_s_ohint: db 'ARROWS CHANGE  ESC BACK', 0
; the options page's planet (the PLANET area's, rrsim.AREAS): the backdrop
; record from its kind to the blob's ink
sh_cfgbd:   db RRBD_PLANET, 1, 60, 40, 9 * 8 + 1, 0, 0, 0
            dw -4687, 1562, 15622, 520
            db 2 * 8 + 5
SH_BDN      equ $ - sh_cfgbd
sh_f01:     db 01h
sh_f80:     db 80h
sh_zero:    times SH_BUFN db 0
sh_sint:                            ; sin, s2.14, a quarter turn in 64ths
    dw 0, 402, 804, 1205, 1606, 2006, 2404, 2801, 3196, 3590, 3981, 4370, 4756
    dw 5139, 5520, 5897, 6270, 6639, 7005, 7366, 7723, 8076, 8423, 8765, 9102, 9434
    dw 9760, 10080, 10394, 10702, 11003, 11297, 11585, 11866, 12140, 12406, 12665, 12916, 13160
    dw 13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978, 15137, 15286, 15426, 15557
    dw 15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379, 16384

; THE DEMO: a recording made by rrsim's bot, played through FLT
sh_rrc:
    incbin "tests/regulus/fighter-gunship-s7.rrc"
sh_rrc_end:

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
SV sh_hs, 1                         ; text scale across...
SV sh_vs, 1                         ; ...and down (one word: sh_hs)
SV sh_ty, 2
SV sh_tx, 2
SV sh_ts, 2
SV sh_tn, 2
SV sh_r, 2
SV sh_y, 2
SV sh_v, 1
SV sh_blk, 1
SV sh_idle, 2
SV sh_pl, 1                         ; the player's ship...
SV sh_en, 1                         ; ...and the enemy's (sh_pl + 1)
SV sh_ar, 1                         ; ...and the area (sh_pl + 2)
SV sh_gseed, 2                      ; SYS's seed (18.10)
SV sh_rseed, 2                      ; NEW RUN's galaxy seed (18.17)
SV sh_row, 1
SV sh_bi, 1
SV sh_ps, 2
SV sh_bpx, 2
SV sh_blen, 2
SV sh_s, 2
SV sh_c, 2
SV sh_res, 1
SV sh_svq, 1
SV sh_rtick, 2
SV sh_ftime, 2
SV sh_nser, 1
SV sh_ntick, 2
SV sh_dp, 2                         ; the demo: the stream's next record...
SV sh_dlim, 2
SV sh_dh, 1                         ; ...ticks left of the one in hand
SV sh_dinp, 2
SV sh_ddone, 1
SV sh_dtend, 2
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
SV sh_ba, SH_BUFN                   ; the row buffers: ink...
SV sh_bb, SH_BUFN                   ; ...the second ink
SV sh_bb2, SH_BUFN                  ; ...in the dither's other phase

%assign SB (SB + 15) & ~15
SV sh_pbuf, 128                     ; a probe's read: 16-aligned (FILE_READ)
SV sh_sbuf, 32 + RRST_SIMMAX + RRSY_MAX + (RRSR_MAX + RRCK_MAX) * 3 + RRCK_MAX * 3 + 64 + RRSR_MAX + RRSY_MAX + 16
                                    ; (+ a byte an EVENT: 4 in the file, 3 in the ring)
SV sh_ylen, 2                       ; the system record's bytes in it (N6)
SV sh_dim, 1                        ; text GREYED (18.22: a checkerboard)
SV sh_rsq, 1                        ; frames to a run's save (0 none)...
SV sh_rsx, 1                        ; ...and to the title after it (Esc)
SV sh_rend, 1                       ; RESULT is a run's: 1 killed, 2 REGULUS
SV sh_clk, 2                        ; the tick counter at SHL's last frame
SV sh_rmy, 2                        ; RESULT's message line, y
SV sh_rwhy, 2                       ; the record's why and state (sh_fact)
SV sh_rgs, 2                        ; a run's seed, lanes, kills, systems
SV sh_rjm, 2
SV sh_rki, 2
SV sh_rsys, 2
SV sh_rmin, 2                       ; ...its time
SV sh_rsec, 2
SV sh_rnm, 8                        ; the record's node name
SV sh_meta, 16                      ; the META a run's end hands the spine
SV sh_fraw, 40                      ; the fact line, as built...
SV sh_fbuf, SH_FACTN + 1            ; ...and centred
SV sh_rl1, 44                       ; RESULT's summary lines (rrgal.result_lines)
SV sh_rl2, 44
    RR_MODULE_END SB
