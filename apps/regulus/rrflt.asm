; =============================================================================
; os8088 - apps/regulus/rrflt.asm - REGULUS RUN, module FLT (slot W1)
;
; The flight and combat simulation (docs/plans/REGULUS-COMBAT-PLAN.md 6) and
; the SCENE packet it publishes (docs/REGULUS-SPEC.md 11, 12).
;
; THE SPECIFICATION IS tools/rrsim.py. For the same start state and the same
; input word a tick, this module leaves STATE's simulation block identical to
; rrsim's, bit for bit, after every tick - the CRC-16 checkpoints agree. Each
; routine below names the rrsim function it reproduces, and its comments the
; rule where the 8086 does something a reader might not expect. The layout of
; the block, its constants, ATAB and the six ship presets are NOT written
; here: `tools/rrsim.py emit` writes them into build/rrgen/rrsim.inc, which is
; included below, so a change to the layout is made once, in rrsim.py.
;
;   TICK    (RRV_W1_TICK, AX = the input word) one simulation tick, rrsim
;           tick() step for step; then the recorder ring (RRST_REC), the
;           checkpoint CRC every 256 ticks (RRST_CKCRC: the block copied at
;           the tick, its CRC worked out over the next 18), and, ~3 s after a
;           fight's result, a new fight with the generator's next seed
;   FRAME   (RRV_W1_FRAME) the SCENE packet: the enemy as object 0 in view
;           space, the live bolts as short lines, the crosshair; RRSF_EXT set
;           and RRSC_SEQ bumped
;   INIT    the scenario of RRST_SCEN (fighter v fighter, seed 1 when it is
;           not set), set up exactly as rrsim's new_state()
;
; Register plan inside the tick: DS = STATE (the block at offset 0, FLT's
; scratch at RRST_PRIV), ES = this module (ATAB, the presets, the CRC table).
; Nothing is read through CS. No kernel call, no service call in the tick.
;
; The two 24-bit quantities (the enemy's position, a bolt's position) move by
; a sign-extended add into their three bytes and turn on their integer words
; alone. rrsim wraps them at 24 bits after every step; no value reaches that
; (tools/rrsim.py `extremes` runs the design's limits under STRICT), so the
; two agree.
;
; WHAT A TICK COSTS (REGULUS-SPEC 12.5): every turn is inline code with its
; addresses as immediates (FL_TURN, one copy per pair of components), the
; enemy's multiplies are spread over the three phases, and a bolt moves on
; every other tick. Work whose result rrsim throws away (an aim with no free
; bolt, a hit test one axis already rules out) is not done.
; =============================================================================
    cpu 8086
%include "rrabi.inc"

    RR_MODULE RRM_FLT, RRS_W1
        RR_VERB fl_init             ; 0 INIT
        RR_VERB fl_exit             ; 1 EXIT
        RR_VERB fl_info             ; 2 INFO
        RR_VERB fl_ok               ; 3 SELFTEST
        RR_VERB fl_tick             ; 4 RRV_W1_TICK
        RR_VERB fl_frame            ; 5 RRV_W1_FRAME
        RR_VERB fl_opts             ; 6 RRV_W1_OPTS
    RR_VERBS_END

%include "rrsim.inc"                ; GENERATED: the block's map, the presets

%if FSIM_SIZE > RRST_SIMMAX
 %error "rrsim's state block outgrew RRST_SIMMAX"
%endif

%define G(x) (rr_ctx + RRC_GEOM + (x))
FL_VER      equ 0x0100 | FSIM_VER   ; high byte ours, low byte RR_SIMVER
FL_RESTART  equ 109                 ; ticks from a result to the next fight
FL_CKCHUNK  equ 16                  ; checkpoint CRC bytes a tick
FL_LIGHT0   equ -7318               ; rrrender DEFAULT_LIGHT: up, left,
FL_LIGHT1   equ -12197              ; behind the viewer (view space, y down)
FL_LIGHT2   equ -8131
FL_LOD0     equ 2000                ; range below which the near level is
FL_LOD1     equ 8000                ; drawn (1 km), then the mid, then the far
FL_INKX     equ 0 * 8 + 7           ; the crosshair: hull, shade 7 (white)
; A LINE is drawn in its ink's DOT colour (tools/rrtables.py DOT_*), and on
; CGA red's is colour 2 - the wings' magenta - so a shot takes an ink whose
; dot is WHITE on CGA and lit on Hercules, and keeps a hue of its own on VGA:
FL_INKPB    equ 10 * 8 + 0          ; the player's bolts and beam: beam (cyan)
FL_INKEB    equ 4 * 8 + 0           ; the enemy's: glow (orange)
FL_GUNX     equ 24                  ; a drawn player bolt's mount: half-metres
FL_GUNY     equ 16                  ; to a side, and below the eye
FL_NDUST    equ 16                  ; star dust particles asked of R3D...
FL_NDUST12  equ 12                  ; ...under RRO_DUST (REGULUS-SPEC 5.3)
FL_TURNU    equ 10430               ; one radian in 1/65536 turn: a turn by
                                    ; shift k is FL_TURNU >> k of them
FL_XH       equ 8                   ; the crosshair's half length, pixels

; --- scratch: STATE from RRST_PRIV (DS-relative inside the tick) -------------
%assign SCN RRST_PRIV
%macro SCV 2
%1 equ SCN
 %assign SCN SCN + (%2)
%endmacro
SCV SC_inp, 2                       ; the tick's input word, masked
SCV SC_ev, 2                        ; the tick's events
SCV SC_dbit, 2                      ; 1 << (cyc & 7)
SCV SC_px, 2                        ; the enemy's position, integer words
SCV SC_py, 2
SCV SC_pz, 2
SCV SC_r, 2                         ; the range, this tick
SC_lx equ FS_T                      ; decide(): the steering target: the
SC_ly equ FS_T + 2                  ; player, as phase 1 saw it (rrsim
SC_lz equ FS_T + 4                  ; take_view, in the block)
SCV SC_ai, 2                        ; ...the state being decided
SCV SC_wide, 2
SCV SC_nosed, 2
SCV SC_A, 6                         ; enemy_try_fire's aim
SCV SC_vel, 6                       ; a new bolt's velocity
SCV SC_spos, 2                      ; ...and where its position comes from
SCV SC_hr, 2                        ; bolt_hit's radius
SCV SC_R, 6                         ; ...its relative position
SCV SC_q, 6                         ; ...and step
SCV SC_n, 2                         ; fl_bhit: its sample count (byte 1)
SCV SC_vw, 2                        ; FRAME: the view, from the geometry
SCV SC_vh, 2
SCV SC_fx, 2
SCV SC_fy, 2
SCV SC_ckpos, 2                     ; the checkpoint: the next byte of the
SCV SC_ckcrc, 2                     ; copy, 0FFFFh when none is running;
SCV SC_cktick, 2                    ; the CRC so far; the tick it is of;
SCV SC_ckbuf, FSIM_SIZE + 1         ; the copy of the block
SCV SC_nl, 2                        ; FRAME: lines written
SCV SC_x0, 2
SCV SC_y0, 2
SCV SC_zero, 10                     ; the origin: a player bolt's position
; COSMETIC, outside the block and its CRC: what the ticks since the last
; FRAME did, for the dust and the beam lines (REGULUS-SPEC 12.4)
SCV SC_dmov, 2                      ; the sum of pspeed (saturating)
SCV SC_dpitch, 2                    ; turned, 1/65536 turn: nose up +
SCV SC_dyaw, 2                      ; nose right +
SCV SC_droll, 2                     ; right wing down +
SCV SC_fev, 2                       ; every tick's events, ORed
SCV SC_tx, 2                        ; FRAME: a beam's far end, view pixels
SCV SC_ty, 2
; COSMETIC: the AREA's backdrops (REGULUS-SPEC 12.6, rrsim AREAS)
SCV SC_W, 18                        ; the world's x, y, z axes in the player's
                                    ; frame (s2.14, y up): turned with the
                                    ; enemy's X, Y, Z by every player turn
SCV SC_wfr, 2                       ; FRAMEs since setup: the reortho stage
SCV SC_area, FA_SIZE                ; the fight's area, copied at setup
SCV SC_neb, FA_NBLOB * 5            ; ...and the nebula template
SCV SC_dv, 6                        ; an item's direction (fl_avec)
SCV SC_db, 6                        ; ...the best one's
SCV SC_bz, 2                        ; ...its z
SCV SC_bi, 2                        ; ...its item
SCV SC_lt, 4                        ; the light axis as an item's triple
SCV SC_uv, 36                       ; a nebula's U and V SAR 4, 5, 6
%if SCN > RR_STATE_KB * 1024
 %error "FLT's scratch runs past STATE"
%endif

fl_info:
    mov ax, FL_VER
fl_ok:
    clc
    retf

; EXIT: give the packet back (R3D's demo runs while nobody owns it)
fl_exit:
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSC_FLAGS], 0
    jmp short fl_ok

; =============================================================================
; INIT - the CRC table, then the scenario of RRST_SCEN
; =============================================================================
fl_init:
    call fl_optap                   ; the options, as they stand (5.4)
    xor di, di                      ; CRC-16/CCITT-FALSE, a table of 256
.t:
    mov ax, di
    mov ah, al
    xor al, al
    mov cx, 8
.b:
    shl ax, 1
    jnc .nc
    xor ax, 0x1021
.nc:
    loop .b
    mov bx, di
    shl bx, 1
    mov [fl_crct + bx], ax
    inc di
    cmp di, 256
    jb .t
    mov es, [rr_ctx + RRC_STATE]
    xor ax, ax
    mov [es:RRST_FIGHTS], ax
    mov [es:RRST_CKN], ax
    mov dx, 1                       ; the default: fighter v fighter, seed 1
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET
    jz .d
    mov ax, [es:RRST_SCEN + RRSN_PLAYER]
    mov dx, [es:RRST_SCEN + RRSN_SEED]
    cmp al, FS_NSHIP
    jb .p
    xor al, al
.p:
    cmp ah, FS_NSHIP
    jb .d
    xor ah, ah
.d:
    call fl_setup
    jmp short fl_ok

; =============================================================================
; THE OPTIONS (REGULUS-SPEC 5.3, 5.4) - applied when they change, never read
; by a frame: fl_optap writes the record's choices into FRAME's own
; immediates (through DS: our image), at INIT and at RRV_W1_OPTS, which the
; spine calls between two frames after an RRSV_OPTSET. Cosmetic: no tick and
; no recording reads either. Clobbers AX, ES
; =============================================================================
fl_opts:
    call fl_optap
    clc
    retf
fl_optap:
    mov es, [rr_ctx + RRC_SDS]
    mov ax, [es:RR_OPT_OFF + RRO_ILACE] ; AL = interlace, AH = the dust's 12
    or al, al
    mov al, RRSF_EXT
    jz .f
    mov al, RRSF_EXT | RRSF_ILACE
.f:
    mov [..@fl_oflg], al
    or ah, ah
    mov al, FL_NDUST
    jz .d
    mov al, FL_NDUST12
.d:
    mov [..@fl_ondu], al
    ret

; fl_setup - rrsim new_state(player AL, enemy AH, seed DX). DS = this module,
; ES = STATE. Also resets the recorder ring and the restart count.
fl_setup:
    mov [fl_sp], ax
    mov [fl_sseed], dx
    cld
    xor di, di
    mov cx, FSIM_SIZE / 2
    xor ax, ax
    rep stosw
%if FSIM_SIZE & 1
    stosb
%endif
    mov ax, [fl_sseed]
    mov [es:FS_seed], ax
    mov al, [fl_sp]
    mov ah, FSS_SIZE
    mul ah
    add ax, fs_pship0
    mov si, ax
    mov di, FS_pstat
    mov cx, FSS_SIZE
    rep movsb
    mov al, [fl_sp + 1]
    mov ah, FSS_SIZE
    mul ah
    add ax, fs_eship0
    mov si, ax
    mov di, FS_estat
    mov cx, FSS_SIZE
    rep movsb
    mov al, [es:FS_estat + FSS_profile]
    mov ah, FSP_SIZE
    mul ah
    add ax, fs_prof0
    mov si, ax
    mov di, FS_prof
    mov cx, FSP_SIZE
    rep movsb
    mov ax, [es:FS_pstat + FSS_speed_max]
    sar ax, 1
    mov [es:FS_pspeed], ax
    mov ax, [es:FS_pstat + FSS_shield_max]
    mov [es:FS_pshield], ax
    mov ax, [es:FS_pstat + FSS_hull_max]
    mov [es:FS_phull], ax
    mov ax, [es:FS_pstat + FSS_energy_max]
    mov [es:FS_penergy], ax
    mov ax, [es:FS_estat + FSS_shield_max]
    mov [es:FS_eshield], ax
    mov ax, [es:FS_estat + FSS_hull_max]
    mov [es:FS_ehull], ax
    mov ax, [es:FS_estat + FSS_energy_max]
    mov [es:FS_eenergy], ax
    mov ax, 25173                   ; draw 0: the lateral offset
    mul word [es:FS_seed]
    add ax, 13849
    mov [es:FS_seed], ax
    mov al, ah
    xor ah, ah
    mov bx, ax
    sub ax, 128
    mov cx, 12
    imul cx
    mov [es:FS_P + 1], ax           ; ((d - 128) * 12) << 8
    mov ax, bx
    and ax, 15
    sub ax, 8
    mov cx, 40
    imul cx
    mov [es:FS_P + 4], ax           ; (((d & 15) - 8) * 40) << 8
    mov word [es:FS_P + 7], 4000
    mov word [es:FS_X], -16384
    mov word [es:FS_Y + 2], 16384
    mov word [es:FS_Z + 4], -16384
    mov ax, [es:FS_estat + FSS_speed_max]
    mov bx, ax
    sar bx, 1
    sar bx, 1
    sub ax, bx
    mov [es:FS_espeed], ax
    mov [es:FS_ewant], ax
    neg ax                          ; E = mul14(espeed, Z), Z = (0, 0, -1)
    mov [es:FS_E + 4], ax
    mov byte [es:FS_hit_age], 255
    mov ax, [es:FS_P + 1]
    mov bx, [es:FS_P + 4]
    mov cx, [es:FS_P + 7]
    call fl_rlen
    mov [es:FS_range], ax
    ; the area (COSMETIC, outside the block: REGULUS-SPEC 12.6): the
    ; orientation from identity, the scenario's area and the nebula template
    ; copied into the scratch FRAME reads
    mov di, SC_W
    xor ax, ax
    mov cx, 9
    rep stosw
    mov word [es:SC_W], 16384
    mov word [es:SC_W + 8], 16384
    mov word [es:SC_W + 16], 16384
    mov [es:SC_wfr], ax
    mov al, FA_DEFAULT
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET
    jz .ar
    mov al, [es:RRST_SCEN + RRSN_AREA]
    cmp al, FA_N
    jb .ar
    mov al, FA_DEFAULT
.ar:
    mov ah, FA_SIZE
    mul ah
    add ax, fa_tab
    mov si, ax
    mov di, SC_area
    mov cx, FA_SIZE + FA_NBLOB * 5  ; (SC_neb follows SC_area)
    push cx
    mov cx, FA_SIZE
    rep movsb
    pop cx
    sub cx, FA_SIZE
    mov si, fa_neb
    rep movsb
    mov byte [es:RRST_RESTART], 0
    mov word [es:SC_ckpos], 0FFFFh  ; no checkpoint CRC running
    xor ax, ax
    mov [es:SC_dmov], ax
    mov [es:SC_dpitch], ax
    mov [es:SC_dyaw], ax
    mov [es:SC_droll], ax
    mov [es:SC_fev], ax
    inc word [es:RRST_FIGHTS]
    mov di, RRST_REC
    xor ax, ax
    mov cx, RRSR_DATA / 2
    rep stosw
    mov ax, [fl_sp]
    mov [es:RRST_REC + RRSR_PLAYER], ax
    mov ax, [fl_sseed]
    mov [es:RRST_REC + RRSR_SEED], ax
fl_snap:                            ; the segment's START STATE: the block as
    push ds                         ; it is now (REGULUS-SPEC 12.3, 15.4).
    push es                         ; ES = STATE
    pop ds
    xor si, si
    mov di, RRST_RSTART
    mov cx, (FSIM_SIZE + 1) / 2
    cld
    rep movsw
    pop ds
    ret

; =============================================================================
; TICK - AX = the input word
; =============================================================================
fl_tick:
    push ds
    pop es                          ; ES = ours: ATAB, the CRC table
    mov ds, [rr_ctx + RRC_STATE]
    mov dx, ax
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_NEW | RRSNF_LOAD
    jnz .scen                       ; the mode module asked for a new fight
    cmp byte [FS_result], 0
    je .go
    dec byte [RRST_RESTART]
    jnz .go
    mov ax, [RRST_REC + RRSR_PLAYER] ; the fight is over: the next one, same
    mov dx, [FS_seed]               ; ships, the generator's next seed
    push ds
    push es
    pop ds
    pop es
    call fl_setup
    jmp fl_ok
.scen:                              ; RRSNF_NEW: this tick sets the scenario
    mov al, [RRST_SCEN + RRSN_FLAGS] ; up (as INIT does) and ticks nothing;
    and byte [RRST_SCEN + RRSN_FLAGS], ~(RRSNF_NEW | RRSNF_LOAD) & 0xFF
    test al, RRSNF_LOAD             ; RRSNF_LOAD: the same, and then the block
    jz .new                         ; is the recording's start the mode module
    push es                         ; left at RRST_RSTART - parked in the
    push ds                         ; checkpoint's buffer while fl_setup runs
    pop es
    mov si, RRST_RSTART
    mov di, SC_ckbuf
    mov cx, (FSIM_SIZE + 1) / 2
    cld
    rep movsw
    pop es
.new:
    pushf
    push ds
    push es
    pop ds
    pop es
    mov ax, [es:RRST_SCEN + RRSN_PLAYER]
    mov dx, [es:RRST_SCEN + RRSN_SEED]
    call fl_setup
    popf
    jz .sx
    push ds
    push es
    pop ds
    mov si, SC_ckbuf                ; the recording's start: the block...
    xor di, di
    mov cx, (FSIM_SIZE + 1) / 2
    rep movsw
    mov si, SC_ckbuf                ; ...and the segment's start state
    mov di, RRST_RSTART
    mov cx, (FSIM_SIZE + 1) / 2
    rep movsw
    mov ax, [FS_tick]
    mov [RRST_REC + RRSR_T0], ax
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_MID
    pop ds
.sx:
    jmp fl_ok
.go:
    call fl_rec
    mov ax, dx
    call fl_sim
    cmp byte [FS_result], 0
    je .ck
    cmp byte [RRST_RESTART], 0
    jne .ck
    mov byte [RRST_RESTART], FL_RESTART
.ck:                                ; a checkpoint every 256 ticks: the
    test byte [FS_tick], 255        ; block is copied now and its CRC worked
    jnz .cc                         ; out FL_CKCHUNK bytes a tick after, so
    push es                         ; no tick carries all 30,000 cycles of
    push ds                         ; it; RRST_CK* change when it is done
    pop es
    xor si, si
    mov di, SC_ckbuf
    mov cx, (FSIM_SIZE + 1) / 2
    cld
    rep movsw
    pop es
    mov word [SC_ckpos], 0
    mov word [SC_ckcrc], 0FFFFh
    mov ax, [FS_tick]
    mov [SC_cktick], ax
    jmp short .x
.cc:
    mov si, [SC_ckpos]
    cmp si, FSIM_SIZE
    jae .x                          ; none running (0FFFFh) or finished
    mov cx, FSIM_SIZE
    sub cx, si
    cmp cx, FL_CKCHUNK
    jbe .cn
    mov cx, FL_CKCHUNK
.cn:
    add si, SC_ckbuf
    mov dx, [SC_ckcrc]
    call fl_crc
    mov [SC_ckcrc], dx
    sub si, SC_ckbuf
    mov [SC_ckpos], si
    cmp si, FSIM_SIZE
    jb .x
    mov [RRST_CKCRC], dx
    mov ax, [SC_cktick]
    mov [RRST_CKTICK], ax
    inc word [RRST_CKN]
    sub ax, [RRST_REC + RRSR_T0]    ; THE BLACK BOX's list: the CRC after
    mov bl, ah                      ; 256 n ticks of the segment, n = this
    xor bh, bh                      ; copy's tick less the segment's start,
    or bx, bx                       ; >> 8 (0: the copy that closed the last
    jz .x                           ; segment, not this one's)
    cmp bx, RRCK_MAX
    jbe .ckl
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL ; the list is full: a fresh
    jmp short .x                    ; segment at the next 256 (fl_rec)
.ckl:
    mov [RRST_REC + RRSR_NCK], bx
    shl bx, 1
    mov [RRST_RCK - 2 + bx], dx
.x:
    jmp fl_ok

; fl_rec - DX = the tick's input word into the ring: (hold, input) records
fl_rec:
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jz .rec
    test byte [FS_tick], 255        ; FULL: nothing is recorded until the
    jnz .x                          ; sim's tick is a multiple of 256, and
    push es                         ; there a FRESH SEGMENT begins - the block
    push ds                         ; as it stands is its start state, so the
    pop es                          ; checkpoints still fall every 256 ticks
    xor si, si                      ; (overall plan 6.2: the last segment is
    mov di, RRST_RSTART             ; what a save keeps)
    mov cx, (FSIM_SIZE + 1) / 2
    cld
    rep movsw
    pop es
    xor ax, ax
    mov [RRST_REC + RRSR_N], ax
    mov [RRST_REC + RRSR_TICKS], ax
    mov [RRST_REC + RRSR_NCK], ax
    mov ax, [FS_tick]
    mov [RRST_REC + RRSR_T0], ax
    mov byte [RRST_REC + RRSR_FLAGS], RRSRF_MID
.rec:
    mov bx, [RRST_REC + RRSR_N]
    mov si, bx
    shl si, 1
    add si, bx                      ; 3 n: the next record's offset
    or bx, bx
    jz .new
    cmp [si + RRST_REC + RRSR_DATA - 2], dx
    jne .new
    cmp byte [si + RRST_REC + RRSR_DATA - 3], 255
    je .new
    inc byte [si + RRST_REC + RRSR_DATA - 3]
    inc word [RRST_REC + RRSR_TICKS]
    ret
.new:
    cmp bx, RRSR_MAX
    jb .ok
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
.x:
    ret
.ok:
    mov byte [si + RRST_REC + RRSR_DATA], 1
    mov [si + RRST_REC + RRSR_DATA + 1], dx
    inc word [RRST_REC + RRSR_N]
    inc word [RRST_REC + RRSR_TICKS]
    ret

; fl_crc - rrsim checksum(), a piece at a time: CRC-16/CCITT-FALSE of CX
; (>= 1) bytes at DS:SI onto DX (0FFFFh to start). SI advances.
fl_crc:
    cld
.l:
    lodsb
    xor al, dh
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov dh, dl
    xor dl, dl
    xor dx, [es:fl_crct + bx]
    loop .l
    ret

; =============================================================================
; the arithmetic (rrsim's integer helpers)
; =============================================================================

; fl_rlen - rrsim rlen(AX, BX, CX) -> AX. Clobbers BX, CX, DX.
fl_rlen:
    or ax, ax
    jns .a
    neg ax
.a:
    or bx, bx
    jns .b
    neg bx
.b:
    or cx, cx
    jns .c
    neg cx
.c:
    cmp ax, bx
    jae .d
    xchg ax, bx
.d:
    cmp bx, cx
    jae .e
    xchg bx, cx
.e:
    cmp ax, bx
    jae .f
    xchg ax, bx
.f:
    mov dx, ax
    shr dx, 1
    shr dx, 1
    shr dx, 1
    shr dx, 1
    sub ax, dx                      ; a - (a >> 4)
    shr bx, 1
    shr bx, 1
    add ax, bx                      ; + (b >> 2)
    shr bx, 1
    add ax, bx                      ; + (b >> 3)
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add ax, bx                      ; + (b >> 6)
    shr cx, 1
    shr cx, 1
    add ax, cx                      ; + (c >> 2)
    shr cx, 1
    shr cx, 1
    shr cx, 1
    add ax, cx                      ; + (c >> 5)
    ret

; fl_maxabs - max(|AX|, |BX|, |CX|), unsigned -> AX
fl_maxabs:
    or ax, ax
    jns .a
    neg ax
.a:
    or bx, bx
    jns .b
    neg bx
.b:
    or cx, cx
    jns .c
    neg cx
.c:
    cmp ax, bx
    jae .d
    mov ax, bx
.d:
    cmp ax, cx
    jae .e
    mov ax, cx
.e:
    ret

; fl_mul14 - rrsim mul14(AX, BX) -> AX = (AX * BX) SAR 14, low word
fl_mul14:
    imul bx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret

; fl_draw - rrsim draw(): the LCG -> AX = s >> 8
fl_draw:
    push dx
    mov ax, 25173
    mul word [FS_seed]
    add ax, 13849
    mov [FS_seed], ax
    mov al, ah
    xor ah, ah
    pop dx
    ret

; fl_kset - AL = k (1..15): CL = k + 1, BP = 1 << (k - 1) and DI = 1 << k,
; FL_ROTM's shift and rounding terms. Keeps everything else.
fl_kset:
    mov cl, al
    dec cl
    mov bp, 1
    shl bp, cl
    mov di, bp
    add di, di
    inc cx
    inc cx                          ; (CL stays under 256: CH untouched)
    ret

; FL_ROTM a, b - rrsim rot3() on two words in memory, in place, inline. CL =
; k + 1, BP = 1 << (k - 1), DI = 1 << k (fl_kset): rsh(v, k + 1) is (v + DI)
; SAR CL and rsh(v, k) is (v + BP) SAR (CL - 1), every add wrapping at 16
; bits as rrsim's s16() does. Clobbers AX, DX, SI; the operands may use BX.
%macro FL_ROTM 2
    mov ax, %1
    mov dx, %2
    mov si, dx
    add si, di
    sar si, cl
    sub ax, si                      ; a -= rsh(b, k + 1)
    dec cx                          ; (CL >= 2: no borrow out of CL)
    mov si, ax
    add si, bp
    sar si, cl
    add dx, si                      ; b += rsh(a, k)
    inc cx
    mov si, dx
    add si, di
    sar si, cl
    sub ax, si                      ; a -= rsh(b, k + 1)
    mov %1, ax
    mov %2, dx
%endmacro

; FL_ROTV a, b - rrsim rot2() (a bolt's velocity), inline: a -= rsh(b, k);
; b += rsh(a, k). The same registers as FL_ROTM.
%macro FL_ROTV 2
    mov ax, %1
    mov dx, %2
    dec cx
    mov si, dx
    add si, bp
    sar si, cl
    sub ax, si                      ; a -= rsh(b, k)
    mov si, ax
    add si, bp
    sar si, cl
    add dx, si                      ; b += rsh(a, k)
    inc cx
    mov %1, ax
    mov %2, dx
%endmacro

; fl_turn_ij - rrsim player_turn() for one pair (i, j) of components, every
; address an immediate: the enemy's position (its integer words), X, Y, Z,
; then each live bolt's position words and velocity. CL, BP, DI from fl_kset.
%macro FL_TURN 2
fl_turn_%1%2:
    FL_ROTM [FS_P + 1 + 3 * %1], [FS_P + 1 + 3 * %2]
    FL_ROTM [FS_X + 2 * %1], [FS_X + 2 * %2]
    FL_ROTM [FS_Y + 2 * %1], [FS_Y + 2 * %2]
    FL_ROTM [FS_Z + 2 * %1], [FS_Z + 2 * %2]
    mov bx, FS_bolt
%%b:
    cmp byte [bx + FSB_life], 0
    je %%n
    FL_ROTM [bx + FSB_pos + 1 + 3 * %1], [bx + FSB_pos + 1 + 3 * %2]
    FL_ROTV [bx + FSB_vel + 2 * %1], [bx + FSB_vel + 2 * %2]
%%n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb %%b
    mov bx, SC_W                    ; COSMETIC, outside the block: the world's
%%w:                                ; axes, for the area's backdrops (12.6)
    FL_ROTM [bx + 2 * %1], [bx + 2 * %2]
    add bx, 6
    cmp bx, SC_W + 18
    jb %%w
    ret
%endmacro
    FL_TURN 1, 2
    FL_TURN 2, 1
    FL_TURN 2, 0
    FL_TURN 0, 2
    FL_TURN 1, 0
    FL_TURN 0, 1
fl_dacc:                            ; the same rows: the accumulator each
    dw SC_dpitch, SC_dpitch, SC_dyaw, SC_dyaw, SC_droll, SC_droll
fl_dsgn:                            ; ...and 0FFFFh where the row turns it down
    dw 0, 0FFFFh, 0FFFFh, 0, 0FFFFh, 0
fl_turns:                           ; by row: 2 ph + which input bit - 1
    dw fl_turn_12, fl_turn_21       ; pitch: up (y, z), down (z, y)
    dw fl_turn_20, fl_turn_02       ; yaw:   left (z, x), right (x, z)
    dw fl_turn_10, fl_turn_01       ; roll:  left (y, x), right (x, y)

; fl_eturn_AB - rrsim rot_pair(A, B): the enemy's own turn, componentwise
%macro FL_ETURN 2
fl_eturn_%1%2:
    FL_ROTM [FS_%1], [FS_%2]
    FL_ROTM [FS_%1 + 2], [FS_%2 + 2]
    FL_ROTM [FS_%1 + 4], [FS_%2 + 4]
    ret
%endmacro
    FL_ETURN Y, Z
    FL_ETURN Z, Y
    FL_ETURN X, Z
    FL_ETURN Z, X

; =============================================================================
; the tick - rrsim tick(), AX = the input word. DS = STATE, ES = ours.
; =============================================================================
fl_sim:
    cmp byte [FS_result], 0         ; 0: a finished fight is frozen
    je .live
    inc word [FS_tick]
    ret
.live:
    and ax, FIN_MASK                ; 1
    mov [SC_inp], ax
    mov word [SC_ev], 0
    mov cl, [FS_cyc]
    and cl, 7
    mov dl, 1
    shl dl, cl
    mov [SC_dbit], dl
    ; --- 2 the player turns (RR_SIMVER 6): at most one turn, to a HELD
    ; axis, round robin from tnext; half steps owed by turn_rate (tacc) ---
    mov dh, al                      ; DH: the six turn bits, kept
    mov dl, al
    shr dl, 1
    xor dl, al
    and dl, 15h                     ; DL bits 0, 2, 4: pitch, yaw, roll held
    jnz .tn
    mov [FS_tacc], dl               ; nothing held: tacc = 0
    jmp .s4
.tn:
    mov al, [FS_pstat + FSS_turn_rate]
    xor ah, ah
    mov bl, [FS_tacc]
    xor bh, bh                      ; owed = tacc + n * turn_rate
    test dl, 1
    jz .t1
    add bx, ax
.t1:
    test dl, 4
    jz .t2
    add bx, ax
.t2:
    test dl, 10h
    jz .t3
    add bx, ax
.t3:
    mov al, [FS_pstat + FSS_turn_k]
    cmp bh, 1
    jb .tk                          ; under a half step: no turn
    je .th                          ; one: a half step, shift k + 1
    cmp bh, 3
    jb .tw                          ; two: a whole step, shift k
    mov bl, 0FFh                    ; three: what is left clamps at 255
    jmp short .tw
.tk:
    mov [FS_tacc], bl
    jmp .s4
.th:
    inc ax
.tw:
    mov [FS_tacc], bl
    mov ah, [FS_tnext]
.ta:                                ; the first held axis at or after tnext
    mov cl, ah
    shl cl, 1
    mov ch, dl
    shr ch, cl
    test ch, 1
    jnz .tf
    inc ah
    cmp ah, 3
    jb .ta
    mov ah, 0
    jmp short .ta
.tf:
    inc ah
    cmp ah, 3
    jb .tx
    mov ah, 0
.tx:
    mov [FS_tnext], ah
    mov bl, dh
    shr bl, cl
    and bx, 3                       ; which bit of the pair: 1 or 2
    add bl, cl
    dec bx                          ; fl_turns row: 2 axis + which bit - 1
    shl bx, 1
    mov cl, al                      ; the dust's share: this turn's angle
    mov dx, FL_TURNU
    shr dx, cl
    xor dx, [es:fl_dsgn + bx]
    sub dx, [es:fl_dsgn + bx]
    mov si, [es:fl_dacc + bx]
    add [si], dx
    call fl_kset                    ; AL = the shift (keeps BX)
    call [es:fl_turns + bx]
    ; --- 4 thrust ------------------------------------------------------
.s4:
    mov ax, [SC_inp]
    and al, FIN_THR_UP | FIN_THR_DN
    jz .s5
    cmp al, FIN_THR_UP
    jne .dn
    mov ax, [FS_pspeed]
    add ax, [FS_pstat + FSS_accel]
    cmp ax, [FS_pstat + FSS_speed_max]
    jle .ts
    mov ax, [FS_pstat + FSS_speed_max]
    jmp short .ts
.dn:
    cmp al, FIN_THR_DN
    jne .s5
    mov ax, [FS_pspeed]
    sub ax, [FS_pstat + FSS_accel]
    mov bx, [FS_pstat + FSS_rev_max]
    neg bx
    cmp ax, bx
    jge .ts
    mov ax, bx
.ts:
    mov [FS_pspeed], ax
    ; --- 5 phase 2: the enemy decides; 6 phases 0, 1: it turns ----------
.s5:
    mov al, [FS_ph]
    cmp al, 2
    jne .et
    test byte [FS_flags], 1
    jnz .s7j
    call fl_decide
.s7j:
    jmp .s7
.et:
    mov ah, [FS_estat + FSS_turn_duty]
    test ah, [SC_dbit]
    jz .vf
    mov bx, fl_eturn_YZ
    or al, al
    jnz .ey
    mov al, [FS_tpitch]             ; phase 0: pitch, +1 (Y, Z), -1 (Z, Y)
    jmp short .er
.ey:
    mov bx, fl_eturn_XZ
    mov al, [FS_tyaw]               ; phase 1: yaw, +1 (X, Z), -1 (Z, X)
.er:
    or al, al
    jz .vf
    jns .ep
    add bx, fl_eturn_ZY - fl_eturn_YZ
.ep:
    mov al, [FS_estat + FSS_turn_k]
    call fl_kset
    call bx
.vf:                                ; phase 1 takes the view; phase 0 sets
                                    ; the velocity, then fires
    cmp byte [FS_ph], 0
    je .fi
    call fl_view
    jmp short .s7
.fi:
    mov bp, [FS_espeed]             ; its velocity for the cycle
%macro FL_EV 1                      ; E[c] = mul14(espeed, Z[c])
    mov ax, [FS_Z + 2 * (%1)]
    imul bp
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov [FS_E + 2 * (%1)], dx
%endmacro
    FL_EV 0
    FL_EV 1
    FL_EV 2
    test byte [FS_flags], 1
    jnz .s7
    cmp byte [FS_ai], FAI_ATTACK    ; FIRING: APPROACH, ATTACK, CIRCLE
    jbe .fe
    cmp byte [FS_ai], FAI_CIRCLE
    jne .s7
.fe:
    call fl_efire
    or [SC_ev], ax
    ; --- 7 the enemy's speed -------------------------------------------
.s7:
    mov ax, [FS_espeed]
    mov bx, [FS_ewant]
    cmp ax, bx
    je .s8
    jg .sd
    add ax, [FS_estat + FSS_accel]
    cmp ax, bx
    jle .ss
    mov ax, bx
    jmp short .ss
.sd:
    sub ax, [FS_estat + FSS_accel]
    cmp ax, bx
    jge .ss
    mov ax, bx
.ss:
    mov [FS_espeed], ax
    ; --- 8 motion: the enemy (the bolts move at 11) --------------------
.s8:
%macro FL_MV 1                      ; P[c] += E[c] (an 8.8 into the s24)
    mov ax, [FS_E + 2 * (%1)]
    cwd
    add [FS_P + 3 * (%1)], ax
    adc [FS_P + 3 * (%1) + 2], dl
%endmacro
    FL_MV 0
    FL_MV 1
    FL_MV 2
    mov ax, [FS_pspeed]
    cwd
    sub [FS_P + 6], ax
    sbb [FS_P + 8], dl
    ; --- 9 the range and the envelope ----------------------------------
    mov ax, [FS_P + 1]
    mov [SC_px], ax
    mov bx, [FS_P + 4]
    mov [SC_py], bx
    mov cx, [FS_P + 7]
    mov [SC_pz], cx
    call fl_rlen
    mov [FS_range], ax
    mov [SC_r], ax
    mov dl, [FS_pstat + FSS_bump]
    xor dh, dh
    mov bl, [FS_estat + FSS_bump]
    xor bh, bh
    add dx, bx
    shl dx, 1
    cmp ax, dx
    jae .fence
    cmp ax, 8
    jae .push
    add word [FS_P + 7], 64         ; on top of each other: out along z
    jmp short .bc
.push:
    mov si, FS_P + 1                ; pushed apart along the line between
    mov cx, 3
.pu:
    mov ax, [si]
    sar ax, 1
    sar ax, 1
    add [si], ax
    add si, 3
    loop .pu
.bc:
    cmp byte [FS_bump_cool], 0
    jne .fence
    or word [SC_ev], FEV_BUMP
    mov ax, [FS_pshield]
    sub ax, FBUMP_DMG
    jae .b1
    xor ax, ax
.b1:
    mov [FS_pshield], ax
    mov ax, [FS_eshield]
    sub ax, FBUMP_DMG
    jae .b2
    xor ax, ax
.b2:
    mov [FS_eshield], ax
    mov byte [FS_bump_cool], FBUMP_COOL
.fence:
    mov ax, [SC_r]                  ; the range before any push
    cmp ax, FFENCE
    jb .nf
    mov word [FS_far_timer], FBREAK_TICKS
    jmp short .ft
.nf:
    cmp ax, FR_BREAK
    jbe .fz
    inc word [FS_far_timer]
    jmp short .ft
.fz:
    mov word [FS_far_timer], 0
.ft:
    cmp word [FS_far_timer], FBREAK_TICKS
    jb .s10
    cmp byte [FS_ai], FAI_FLEE
    jne .lost
    mov byte [FS_result], FRES_E_ESCAPED
    or word [SC_ev], FEV_E_JUMP
    jmp short .s10
.lost:
    mov byte [FS_result], FRES_P_ESCAPED
    or word [SC_ev], FEV_LOST
    ; --- 10 the player's weapons ----------------------------------------
.s10:
    test byte [SC_inp + 1], (FIN_FIRE1 | FIN_FIRE2) >> 8
    jz .s11
    call fl_pfire
    ; --- 11 the bolts: move, then hit ----------------------------------
.s11:
    call fl_bolts
    ; --- 12 the timers and recharge ------------------------------------
%macro FL_DEC0 1                    ; a byte counter down to 0
    cmp byte [%1], 0
    je %%z
    dec byte [%1]
%%z:
%endmacro
    FL_DEC0 FS_pcool                ; the player's: every tick
    FL_DEC0 FS_pcool + 1
    cmp byte [FS_ph], 2             ; everything else on phase 2, by 3
    je .ha
    jmp .s14
.ha:
%macro FL_SUB3 1                    ; a byte count down by 3, to 0
    mov al, [%1]
    sub al, 3
    jae %%k
    xor al, al
%%k:
    mov [%1], al
%endmacro
    FL_SUB3 FS_ecool
    FL_SUB3 FS_ecool + 1
    FL_SUB3 FS_bump_cool
    mov al, [FS_hit_age]
    add al, 3
    jnc .hk
    mov al, 255
.hk:
    mov [FS_hit_age], al
    mov dl, [FS_cyc]
    and dl, 3                       ; shields gain when (cyc & 3) == 0
%macro FL_RECH 3                    ; delay, shield, stat block
    mov al, [%1]
    or al, al
    jz %%r0
    sub al, 3
    jae %%r1
    xor al, al
%%r1:
    mov [%1], al
    jmp short %%x
%%r0:
    or dl, dl
    jnz %%x
    mov al, [%3 + FSS_shield_rech]
    xor ah, ah
    add ax, [%2]
    cmp ax, [%3 + FSS_shield_max]
    jbe %%s
    mov ax, [%3 + FSS_shield_max]
%%s:
    mov [%2], ax
%%x:
%endmacro
    FL_RECH FS_pdelay, FS_pshield, FS_pstat
    FL_RECH FS_edelay, FS_eshield, FS_estat
    mov ax, [FS_penergy]
    mov cl, [FS_pstat + FSS_energy_rech]
    xor ch, ch
    add ax, cx
    cmp ax, [FS_pstat + FSS_energy_max]
    jbe .pe
    mov ax, [FS_pstat + FSS_energy_max]
.pe:
    mov [FS_penergy], ax
    mov ax, [FS_eenergy]
    mov cl, [FS_estat + FSS_energy_rech]
    add ax, cx
    cmp ax, [FS_estat + FSS_energy_max]
    jbe .ee
    mov ax, [FS_estat + FSS_energy_max]
.ee:
    mov [FS_eenergy], ax
    ; --- 13 re-orthonormalisation: phase 2 of cycles with (cyc & 15) < 5
.s13:
    mov al, [FS_cyc]
    and al, 15
    cmp al, 5
    jae .s14
    call fl_reortho
    ; --- 14 results, the alarm, the clock -------------------------------
.s14:
    mov ax, [SC_ev]
    cmp byte [FS_result], FRES_NONE
    jne .al
    cmp word [FS_ehull], 0
    jne .lh
    mov byte [FS_result], FRES_WON
    or ax, FEV_E_DEAD
    jmp short .al
.lh:
    cmp word [FS_phull], 0
    jne .al
    mov byte [FS_result], FRES_LOST
    or ax, FEV_P_DEAD
.al:
    mov bx, [FS_pstat + FSS_hull_max]
    shr bx, 1
    shr bx, 1
    cmp [FS_phull], bx
    jae .ev
    or ax, FEV_ALARM
.ev:
    mov [FS_events], ax
    or [SC_fev], ax                 ; (cosmetic: FRAME's beams and dust)
    mov ax, [FS_pspeed]
    add ax, [SC_dmov]
    jo .dm
    mov [SC_dmov], ax
.dm:
    inc word [FS_tick]
    mov al, [FS_ph]
    inc al
    cmp al, 3
    jb .ph
    xor al, al
    inc byte [FS_cyc]
.ph:
    mov [FS_ph], al
    ret


; =============================================================================
; damage, beams, bolts
; =============================================================================

; fl_dmgp / fl_dmge - rrsim damage(st, 0 | 1, AX) -> AX = the event bit
fl_dmgp:
    mov bl, [FS_pstat + FSS_shield_delay]
    mov [FS_pdelay], bl
    mov bx, [FS_pshield]
    cmp bx, ax
    jb .h
    sub bx, ax
    mov [FS_pshield], bx
    mov ax, FEV_P_SHIELD
    ret
.h:
    sub ax, bx
    mov word [FS_pshield], 0
    mov bx, [FS_phull]
    sub bx, ax
    jae .k
    xor bx, bx
.k:
    mov [FS_phull], bx
    mov ax, FEV_P_HULL
    ret

fl_dmge:
    mov bl, [FS_estat + FSS_shield_delay]
    mov [FS_edelay], bl
    mov byte [FS_hit_age], 0
    mov bx, [FS_eshield]
    cmp bx, ax
    jb .h
    sub bx, ax
    mov [FS_eshield], bx
    mov ax, FEV_E_SHIELD
    ret
.h:
    sub ax, bx
    mov word [FS_eshield], 0
    mov bx, [FS_ehull]
    sub bx, ax
    jae .k
    xor bx, bx
.k:
    mov [FS_ehull], bx
    mov ax, FEV_E_HULL
    ret

; fl_bdmg - rrsim beam_damage(): SI -> the weapon -> AX
fl_bdmg:
    mov al, [si + FSW_dmg]
    xor ah, ah
    mov bx, ax
    shr bx, 1                       ; dmg >> 1
    mov dx, [FS_range]
    mov cl, 10
    shr dx, cl
    sub ax, dx                      ; dmg - (r >> 10)
    cmp ax, bx
    jge .x
    mov ax, bx
.x:
    ret

; fl_beam - rrsim beam_hits(d = AX, z = BX, r = [FS_range], hr = CL)
; -> CF = 1 hit. Keeps SI, DI, BP; clobbers AX..DX.
fl_beam:
    or bx, bx
    jle .miss
    push si
    mov si, ax                      ; d
    mov ch, cl                      ; hr
    mov dx, bx                      ; z
    mov ax, [FS_range]              ; atab(r)
    cmp ax, 5120
    jae .far
    mov cl, 5
    shr ax, cl                      ; r >> 5
    jmp short .at
.far:
    mov al, ah                      ; (r - 5120) >> 8 = (r >> 8) - 20
    xor ah, ah
    sub al, 20
    cmp al, 91
    jbe .f1
    mov al, 91
.f1:
    add al, 160
.at:
    mov bx, ax
    mov al, [es:fs_atab + bx]
    mul ch                          ; A(r) * hr
    mov cl, 5
    shr ax, cl                      ; rapp
    mul dx                          ; DX:AX = rapp * z (both positive)
    cmp dx, 1024                    ; hit iff d << 10 <= rapp * z, that is
    jae .hit                        ; d <= (rapp * z) >> 10 (floor); past
    mov al, ah                      ; 2^26 every d (< 2^16) hits
    mov ah, dl
    mov dl, dh
    xor dh, dh
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    cmp si, ax
    ja .m1
.hit:
    pop si
    stc
    ret
.m1:
    pop si
.miss:
    clc
    ret

; fl_spawn - rrsim spawn_bolt(): AL = the owner, [SC_spos] -> its position
; (an s24 x 3, in STATE), [SC_vel] its velocity, SI -> the weapon.
; CF = 1: no free bolt. Keeps SI; clobbers AX, BX, DI.
fl_spawn:
    mov bx, FS_bolt
.f:
    cmp byte [bx + FSB_life], 0
    je .got
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .f
    stc
    ret
.got:
    mov [bx + FSB_flags], al
    mov di, [SC_spos]
    mov ax, [di]
    mov [bx + FSB_pos], ax
    mov ax, [di + 2]
    mov [bx + FSB_pos + 2], ax
    mov ax, [di + 4]
    mov [bx + FSB_pos + 4], ax
    mov ax, [di + 6]
    mov [bx + FSB_pos + 6], ax
    mov al, [di + 8]
    mov [bx + FSB_pos + 8], al
    mov ax, [SC_vel]
    mov [bx + FSB_vel], ax
    mov ax, [SC_vel + 2]
    mov [bx + FSB_vel + 2], ax
    mov ax, [SC_vel + 4]
    mov [bx + FSB_vel + 4], ax
    mov ax, [FS_range]              ; life = min(w.life, (range >> 5)
    mov cl, 5                       ;   + BOLT_SPARE)
    shr ax, cl
    add ax, FBOLT_SPARE
    mov cl, [si + FSW_life]
    xor ch, ch
    cmp ax, cx
    jbe .lf
    mov ax, cx
.lf:
    mov [bx + FSB_life], al
    mov al, [si + FSW_dmg]
    mov [bx + FSB_dmg], al
    clc
    ret

; fl_pfire - rrsim tick() step 10: mounts 0, 1 on input bits 8, 9
fl_pfire:
    test byte [SC_inp + 1], FIN_FIRE1 >> 8
    jz .m2
    cmp byte [FS_pcool], 0          ; (the mount's own test, early)
    jne .m2
    mov si, FS_pstat + FSS_w
    mov di, FS_pcool
    call .m
.m2:
    test byte [SC_inp + 1], FIN_FIRE2 >> 8
    jz .x
    cmp byte [FS_pcool + 1], 0
    jne .x
    mov si, FS_pstat + FSS_w + FSW_SIZE
    mov di, FS_pcool + 1
.m:                                 ; SI -> the mount, DI -> its cooldown
    mov al, [si + FSW_kind]
    or al, al                       ; (FWK_NONE is 0)
    jz .x
    cmp byte [di], 0
    jne .x
    mov cl, [si + FSW_energy]
    xor ch, ch
    cmp [FS_penergy], cx
    jb .x
    cmp al, FWK_BEAM
    jne .bolt
    mov al, [si + FSW_cool]
    mov [di], al
    sub [FS_penergy], cx
    or word [SC_ev], FEV_P_BEAM
    mov ah, [si + FSW_range]        ; r < range * 128
    xor al, al
    shr ax, 1
    cmp [SC_r], ax
    jae .x
    mov ax, [SC_px]
    mov bx, [SC_py]
    xor cx, cx
    call fl_rlen
    mov bx, [SC_pz]
    mov cl, [FS_estat + FSS_hit_radius]
    call fl_beam
    jnc .x
    call fl_bdmg
    call fl_dmge
    or ax, FEV_P_BEAM_HIT
    or [SC_ev], ax
.x:
    ret
.bolt:
    xor ax, ax
    mov [SC_vel], ax
    mov [SC_vel + 2], ax
    mov ah, [si + FSW_speed]
    add ax, [FS_pspeed]
    mov [SC_vel + 4], ax
    mov word [SC_spos], SC_zero
    xor ax, ax
    mov [SC_zero], ax               ; (the origin: nine zero bytes)
    mov [SC_zero + 2], ax
    mov [SC_zero + 4], ax
    mov [SC_zero + 6], ax
    mov [SC_zero + 8], al
    push di
    call fl_spawn
    pop di
    jc .x
    mov al, [si + FSW_cool]
    mov [di], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_penergy], ax
    or word [SC_ev], FEV_P_BOLT
    ret

; fl_bolts - rrsim tick() step 11: half the bolts a tick (bolts 0, 2 on even
; ticks, 1, 3 on odd) move two ticks' worth, then test their hits. The common case - the bolt is 128 hu or more from its target on some axis -
; is decided here in registers; bolt_hit's samples run only inside that box.
fl_bolts:
    mov bp, [FS_pspeed]
    mov bx, FS_bolt                 ; even ticks: bolts 0, 2; odd: 1, 3
    test byte [FS_tick], 1
    jz .b
    add bx, FSB_SIZE
.b:
    cmp byte [bx + FSB_life], 0
    je .n
%macro FL_BMV 1                     ; pos += 2 AX (an s17 into the s24)
    cwd
    shl ax, 1
    rcl dx, 1
    add [bx + FSB_pos + 3 * (%1)], ax
    adc [bx + FSB_pos + 3 * (%1) + 2], dl
%endmacro
    mov ax, [bx + FSB_vel]
    FL_BMV 0
    mov ax, [bx + FSB_vel + 2]
    FL_BMV 1
    mov ax, [bx + FSB_vel + 4]      ; z: vel - pspeed (inside s16: a bolt
    sub ax, bp                      ; is at most 38 hu a tick, a ship 15)
    FL_BMV 2
    mov al, [bx + FSB_life]         ; life -= 2, to 0: at 0 it is dead
    sub al, 2
    jae .lv
    xor al, al
.lv:
    mov [bx + FSB_life], al
    or al, al
    jz .n
    mov cx, [bx + FSB_pos + 7]      ; R = the bolt less its target, z
    test byte [bx + FSB_flags], 1   ; first (the axis a bolt flies along):
    jnz .rz                         ; an enemy bolt: the player, the origin
    sub cx, [FS_P + 7]              ; a player bolt: the enemy
.rz:
    mov ax, cx                      ; |R| < 128 on every axis, or no hit
    add ax, 127
    cmp ax, 255
    jae .n
    mov si, [bx + FSB_pos + 1]
    mov di, [bx + FSB_pos + 4]
    test byte [bx + FSB_flags], 1
    jnz .rr
    sub si, [FS_P + 1]
    sub di, [FS_P + 4]
.rr:
    lea ax, [si + 127]
    cmp ax, 255
    jae .n
    lea ax, [di + 127]
    cmp ax, 255
    jae .n
    mov [SC_R], si
    mov [SC_R + 2], di
    mov [SC_R + 4], cx
    push bx
    test byte [bx + FSB_flags], 1
    jz .pl
    mov ax, [bx + FSB_vel]          ; the player: dv = vel - (0, 0, pspeed)
    mov [SC_q], ax
    mov ax, [bx + FSB_vel + 2]
    mov [SC_q + 2], ax
    mov ax, [bx + FSB_vel + 4]
    sub ax, bp
    mov [SC_q + 4], ax
    mov al, [FS_pstat + FSS_hit_radius]
    call fl_bhit
    pop bx
    jnc .n
    mov byte [bx + FSB_life], 0
    push bx
    mov al, [bx + FSB_dmg]
    xor ah, ah
    call fl_dmgp
    or [SC_ev], ax
    pop bx
    jmp short .n
.pl:
    mov ax, [bx + FSB_vel]          ; the enemy: dv = vel - its displacement
    sub ax, [FS_E]
    mov [SC_q], ax
    mov ax, [bx + FSB_vel + 2]
    sub ax, [FS_E + 2]
    mov [SC_q + 2], ax
    mov ax, [bx + FSB_vel + 4]
    sub ax, [FS_E + 4]
    mov [SC_q + 4], ax
    mov al, [FS_estat + FSS_hit_radius]
    call fl_bhit
    pop bx
    jnc .n
    mov byte [bx + FSB_life], 0
    push bx
    mov al, [bx + FSB_dmg]
    xor ah, ah
    call fl_dmge
    or [SC_ev], ax
    pop bx
.n:
    add bx, 2 * FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jae .x
    jmp .b
.x:
    ret

; fl_bhit - rrsim bolt_hit(): [SC_R] the bolt less the target (integer
; words), [SC_q] ONE tick's relative displacement (8.8; the step is two
; ticks, so the four samples are dv SAR 9 apart), AL = the target's
; hit radius (BOLT_FUSE is added here). CF = 1 hit.
fl_bhit:
    xor ah, ah
    add ax, FBOLT_FUSE
    mov [SC_hr], ax
%macro FL_Q 1                       ; q = dv SAR 9 (dv is s16: |q| <= 64)
    mov ax, [SC_q + %1]
    mov al, ah
    cbw
    sar ax, 1
    mov [SC_q + %1], ax
%endmacro
    FL_Q 0
    FL_Q 2
    FL_Q 4
    ; a quick miss, exact: rlen(v) >= a - (a >> 4) for a = any |v[c]|,
    ; so when the four samples on one axis all have |v[c]| >= H = hr +
    ; (hr >> 3) + 1 (> 16 hr / 15), every sample's rlen is >= hr. The
    ; samples on an axis are a straight line, so its two ends decide
    mov bx, [SC_hr]
    mov ax, bx
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add bx, ax
    inc bx                          ; BX = H
    mov di, bx
    neg di                          ; DI = -H
%macro FL_QM 1                      ; no hit if both ends are past +-H
    mov ax, [SC_R + %1]
    mov dx, [SC_q + %1]
    mov cx, dx
    add dx, dx
    add dx, cx
    mov cx, ax
    sub cx, dx                      ; the last sample, R - 3 q
    cmp ax, bx
    jl %%lo
    cmp cx, bx
    jge .out
    jmp short %%x
%%lo:
    cmp ax, di
    jg %%x
    cmp cx, di
    jle .out
%%x:
%endmacro
    FL_QM 0
    FL_QM 2
    FL_QM 4
    push bp
    mov si, [SC_R]                  ; (fl_bolts has proved |R| < 128)
    mov di, [SC_R + 2]
    mov bp, [SC_R + 4]
    mov byte [SC_n + 1], 4
.l:
    mov ax, si
    mov bx, di
    mov cx, bp
    call fl_rlen
    cmp ax, [SC_hr]
    jb .hit
    sub si, [SC_q]
    sub di, [SC_q + 2]
    sub bp, [SC_q + 4]
    dec byte [SC_n + 1]
    jnz .l
    pop bp
.out:
    clc
    ret
.hit:
    pop bp
    stc
    ret

; =============================================================================
; fl_reortho - rrsim reortho(), stage AL = cyc & 15 (0..4)
; =============================================================================
fl_reortho:
    mov si, FS_X
    mov di, FS_Y
    cmp al, 2
    je fl_norm                      ; 2: X
    cmp al, 3
    jne .x3
    mov si, di
    jmp fl_norm                     ; 3: Y
.x3:
    cmp al, 4
    je .s3
    or al, al                       ; 0: unskew(X, Y), 1: unskew(Y, X)
    jz .u
    xchg si, di
.u:                                 ; e = a.b >> 14; a[c] -= e b[c] >> 15
    mov ax, [si]
    imul word [di]
    mov cx, ax
    mov bx, dx
    mov ax, [si + 2]
    imul word [di + 2]
    add cx, ax
    adc bx, dx
    mov ax, [si + 4]
    imul word [di + 4]
    add cx, ax
    adc bx, dx
    shl cx, 1
    rcl bx, 1
    shl cx, 1
    rcl bx, 1                       ; BX = e (the low word of the >> 14)
%macro FL_UNSK 1
    mov ax, bx
    imul word [di + %1]
    shl ax, 1
    rcl dx, 1
    sub [si + %1], dx
%endmacro
    FL_UNSK 0
    FL_UNSK 2
    FL_UNSK 4
    ret
.s3:                                ; Z = X x Y, each (a*b - c*d) >> 14
    mov si, 2
    mov di, 4
    xor bx, bx
    call .cr
    mov si, 4
    xor di, di
    mov bx, 2
    call .cr
    xor si, si
    mov di, 2
    mov bx, 4
.cr:                                ; Z[bx] = (X[si] Y[di] - X[di] Y[si]) >> 14
    mov ax, [FS_X + si]
    imul word [FS_Y + di]
    mov cx, ax
    mov bp, dx
    mov ax, [FS_X + di]
    imul word [FS_Y + si]
    sub cx, ax
    sbb bp, dx
    shl cx, 1
    rcl bp, 1
    shl cx, 1
    rcl bp, 1
    mov [FS_Z + bx], bp
    ret

; fl_norm - rrsim norm(): SI -> a vector, normalised in place
fl_norm:
    xor bx, bx
    xor cx, cx
    xor di, di                      ; DI:CX = the sum of the squares
.q:
    mov ax, [si + bx]
    imul ax
    add cx, ax
    adc di, dx
    inc bx
    inc bx
    cmp bx, 6
    jb .q
    shl cx, 1                       ; n2 = sum >> 14 (low word)
    rcl di, 1
    shl cx, 1
    rcl di, 1
    mov bx, 49152
    sub bx, di
    rcr bx, 1                       ; f = (49152 - n2) >> 1, 17 bits right
    mov cx, 3
.m:
    mov ax, [si]
    push bx
    call fl_mul14
    pop bx
    mov [si], ax
    inc si
    inc si
    loop .m
    ret

; =============================================================================
; fl_view - rrsim take_view(): T = locals_of(-P), rows X, Y, Z, into FS_T
; =============================================================================
fl_view:
    mov si, [FS_P + 1]
    neg si
    mov di, [FS_P + 4]
    neg di
    mov bp, [FS_P + 7]
    neg bp
%macro FL_ROW 1                     ; T[c] = mulhi(-P, row c), summed
    mov ax, si
    imul word [FS_X + 6 * (%1)]
    mov cx, dx
    mov ax, di
    imul word [FS_X + 6 * (%1) + 2]
    add cx, dx
    mov ax, bp
    imul word [FS_X + 6 * (%1) + 4]
    add cx, dx
    mov [FS_T + 2 * (%1)], cx
%endmacro
    FL_ROW 0
    FL_ROW 1
    FL_ROW 2
    ret

; =============================================================================
; fl_decide - rrsim decide(): the enemy's state machine, phase-2 ticks
; =============================================================================
fl_decide:
    mov ax, [FS_range]
    mov [SC_r], ax
    mov ax, [FS_P + 1]
    mov [SC_px], ax
    mov ax, [FS_P + 4]
    mov [SC_py], ax
    mov ax, [FS_P + 7]
    mov [SC_pz], ax
    ; nosed = pz > 0 and max(|px|, |py|) < pz >> 3
    mov byte [SC_nosed], 0
    mov cx, [SC_pz]
    or cx, cx
    jle .nn
    mov ax, [SC_px]
    cwd
    xor ax, dx
    sub ax, dx
    mov bx, ax
    mov ax, [SC_py]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, bx
    jae .mx
    mov ax, bx
.mx:
    sar cx, 1
    sar cx, 1
    sar cx, 1
    cmp ax, cx
    jae .nn
    mov byte [SC_nosed], 1
.nn:
    mov al, [FS_ai]
    mov [SC_ai], al
    cmp al, FAI_FLEE                ; hull low: flee
    je .fl
    mov cl, [FS_prof + FSP_flee_shift]
    or cl, cl
    jz .fl
    mov ax, [FS_estat + FSS_hull_max]
    shr ax, cl
    cmp [FS_ehull], ax
    jae .fl
    mov byte [SC_ai], FAI_FLEE
    mov al, [FS_prof + FSP_jump_t]
    mov [FS_ai_timer], al
.fl:
    ; wide = lz <= |lx| + |ly|
    mov byte [SC_wide], 1
    mov ax, [SC_lx]
    or ax, ax
    jns .w1
    neg ax
.w1:
    mov bx, [SC_ly]
    or bx, bx
    jns .w2
    neg bx
.w2:
    add ax, bx
    jc .w3                          ; past 65535: wide
    mov bx, [SC_lz]
    or bx, bx
    js .w3
    cmp bx, ax
    jbe .w3
    mov byte [SC_wide], 0
.w3:
    mov bl, [SC_ai]
    xor bh, bh
    shl bx, 1
    jmp [es:fd_tab + bx]
fd_tab:                             ; by AI state (AI_APPROACH .. AI_FLEE)
    dw fd_approach, fd_attack, fd_break, fd_circle, fd_evade, fd_flee

fd_slow:                            ; -> AX = speed_max >> 2
    mov ax, [FS_estat + FSS_speed_max]
    sar ax, 1
    sar ax, 1
    ret
fd_cruise:                          ; -> AX = max - (max >> cruise_shift)
    mov ax, [FS_estat + FSS_speed_max]
    mov bx, ax
    mov cl, [FS_prof + FSP_cruise_shift]
    sar bx, cl
    sub ax, bx
    ret
fd_steerl:                          ; steer(lx, ly, lz)
    mov ax, [SC_lx]
    mov bx, [SC_ly]
    mov cx, [SC_lz]
; fl_steer - rrsim steer(AX = lx, BX = ly, CX = lz)
fl_steer:
    xor dx, dx                      ; tol
    or cx, cx
    jle .t
    mov dx, cx
    sar dx, 1
    sar dx, 1
    sar dx, 1
    sar dx, 1
.t:
    mov si, dx
    neg si                          ; -tol
    cmp ax, dx
    jg .yp
    cmp ax, si
    jl .ym
    mov byte [FS_tyaw], 0
    jmp short .p
.yp:
    mov byte [FS_tyaw], 1
    jmp short .p
.ym:
    mov byte [FS_tyaw], -1
.p:
    cmp bx, dx
    jg .pp
    cmp bx, si
    jl .pm
    mov byte [FS_tpitch], 0
    jmp short .z
.pp:
    mov byte [FS_tpitch], 1
    jmp short .z
.pm:
    mov byte [FS_tpitch], -1
.z:
    or cx, cx
    jg .x
    mov al, [FS_tyaw]
    or al, [FS_tpitch]
    jnz .x
    mov byte [FS_tyaw], 1
.x:
    ret

fd_breakd:                          ; BREAK with a drawn direction
    mov byte [SC_ai], FAI_BREAK
    call fl_draw
    mov ah, 1
    test al, 1
    jnz .y
    mov ah, -1
.y:
    mov [FS_tyaw], ah
    mov ah, 1
    test al, 2
    jnz .p
    mov ah, -1
.p:
    mov [FS_tpitch], ah
    mov al, [FS_prof + FSP_break_t]
    add al, [FS_prof + FSP_extend_t]
    mov [FS_ai_timer], al
    ret

fd_approach:
    call fd_steerl
    mov ax, [FS_estat + FSS_speed_max]
    cmp byte [SC_wide], 0
    je .w
    call fd_slow
.w:
    mov [FS_ewant], ax
    mov al, [FS_prof + FSP_attack_r] ; r < attack_r * 64 and lz > 0
    xor ah, ah
    mov cl, 6
    shl ax, cl
    cmp [SC_r], ax
    jae .b
    cmp word [SC_lz], 0
    jle .b
    mov byte [SC_ai], FAI_ATTACK
    mov al, [FS_prof + FSP_attack_t]
    mov [FS_ai_timer], al
    jmp fd_end
.b:
    cmp word [SC_lz], 0             ; lz < 0 and r < break_r * 16
    jge .x
    mov al, [FS_prof + FSP_break_r]
    xor ah, ah
    mov cl, 4
    shl ax, cl
    cmp [SC_r], ax
    jae .x
    mov byte [SC_ai], FAI_BREAK
    mov al, [FS_prof + FSP_extend_t]
    mov [FS_ai_timer], al
    mov byte [FS_tyaw], 0
    mov byte [FS_tpitch], 0
.x:
    jmp fd_end

fd_attack:
    call fd_steerl
    call fd_cruise
    cmp byte [SC_wide], 0
    je .w
    call fd_slow
.w:
    mov [FS_ewant], ax
    dec byte [FS_ai_timer]
    mov al, [FS_prof + FSP_break_r]
    xor ah, ah
    mov cl, 3
    shl ax, cl                      ; break_r * 8
    cmp [SC_r], ax
    jae .c2
    cmp word [SC_pz], 0
    jg .brk
.c2:
    shr ax, 1                       ; break_r * 4
    cmp [SC_r], ax
    jb .brk
    cmp byte [FS_ai_timer], 0
    je .brk
    cmp byte [SC_nosed], 0
    je .x
    mov al, [FS_hit_age]
    cmp al, [FS_prof + FSP_hit_mem]
    jae .x
    call fl_draw
    cmp al, [FS_prof + FSP_evade_ch]
    jae .x
    mov byte [SC_ai], FAI_EVADE
    mov al, [FS_prof + FSP_evade_t]
    mov [FS_ai_timer], al
.x:
    jmp fd_end
.brk:
    call fd_breakd
    jmp fd_end

fd_break:
    mov ax, [FS_estat + FSS_speed_max]
    mov [FS_ewant], ax
    dec byte [FS_ai_timer]
    mov al, [FS_ai_timer]
    cmp al, [FS_prof + FSP_extend_t]
    ja .s
    mov byte [FS_tyaw], 0
    mov byte [FS_tpitch], 0
.s:
    cmp byte [FS_ai_timer], 0
    je .o
    mov al, [FS_prof + FSP_break_r]
    xor ah, ah
    mov cl, 5
    shl ax, cl                      ; r > break_r * 32
    cmp [SC_r], ax
    jbe .x
.o:
    call fl_draw
    cmp al, [FS_prof + FSP_circle_ch]
    jae .ap
    mov byte [SC_ai], FAI_CIRCLE
    mov al, [FS_prof + FSP_circle_t]
    mov [FS_ai_timer], al
    mov al, 1
    cmp word [SC_lx], 0
    jge .sd
    mov al, -1
.sd:
    mov [FS_side], al
    jmp short .x
.ap:
    mov byte [SC_ai], FAI_APPROACH
.x:
    jmp fd_end

fd_circle:
    mov ax, [SC_lz]                 ; e = lx - side * (|lz| >> 1)
    or ax, ax
    jns .a
    neg ax
.a:
    shr ax, 1
    mov bx, [SC_lx]
    mov cl, [FS_side]
    or cl, cl
    jz .e
    js .m
    sub bx, ax
    jmp short .e
.m:
    add bx, ax
.e:
    mov ax, bx
    mov bx, [SC_ly]
    mov cx, [SC_lz]
    call fl_steer
    mov ax, [FS_estat + FSS_speed_max]
    mov bl, [FS_prof + FSP_hold_r]
    xor bh, bh
    mov cl, 6
    shl bx, cl
    cmp [SC_r], bx
    ja .w
    call fd_cruise
.w:
    mov [FS_ewant], ax
    dec byte [FS_ai_timer]
    mov al, [FS_prof + FSP_break_r]
    xor ah, ah
    mov cl, 3
    shl ax, cl
    cmp [SC_r], ax
    jae .t
    call fd_breakd
    jmp short .x
.t:
    cmp byte [FS_ai_timer], 0
    jne .x
    mov byte [SC_ai], FAI_ATTACK
    mov al, [FS_prof + FSP_attack_t]
    mov [FS_ai_timer], al
.x:
    jmp fd_end

fd_evade:
    call fl_draw
    mov ah, al
    and al, 3                       ; tyaw = (d & 3) - 1, 3 -> 1
    cmp al, 3
    jne .y
    mov al, 2
.y:
    dec al
    mov [FS_tyaw], al
    mov al, ah
    shr al, 1
    shr al, 1
    and al, 3                       ; tpitch = ((d >> 2) & 3) - 1, 3 -> -1
    cmp al, 3
    jne .p
    xor al, al
.p:
    dec al
    mov [FS_tpitch], al
    mov ax, [FS_estat + FSS_speed_max]
    mov [FS_ewant], ax
    dec byte [FS_ai_timer]
    jnz .x
    mov byte [SC_ai], FAI_APPROACH
.x:
    jmp short fd_end

fd_flee:
    mov ax, [SC_lx]
    neg ax
    mov bx, [SC_ly]
    neg bx
    mov cx, [SC_lz]
    neg cx
    call fl_steer
    mov ax, [FS_estat + FSS_speed_max]
    mov [FS_ewant], ax
    cmp byte [FS_ai_timer], 0
    je .j
    dec byte [FS_ai_timer]
    jmp short fd_end
.j:
    mov byte [FS_result], FRES_E_ESCAPED
    or word [SC_ev], FEV_E_JUMP

fd_end:                             ; recalled when it strays too far
    mov al, [SC_ai]
    cmp al, FAI_FLEE
    je .s
    cmp al, FAI_APPROACH
    je .s
    mov al, [FS_prof + FSP_recall_r]
    xor ah, ah
    mov cl, 6
    shl ax, cl
    cmp [SC_r], ax
    jbe .s
    mov byte [SC_ai], FAI_APPROACH
.s:
    mov al, [SC_ai]
    mov [FS_ai], al
    ret

; =============================================================================
; fl_efire - rrsim enemy_try_fire(): T in the block -> AX = events
; =============================================================================
fl_efire:
    mov ax, [FS_range]
    mov [SC_r], ax
    mov si, FS_estat + FSS_w        ; SI -> the mount, DI -> its cooldown
    mov di, FS_ecool
.l:
    mov dl, [si + FSW_kind]
    or dl, dl                       ; (FWK_NONE is 0)
    jz .nx
    cmp byte [di], 0
    jne .nx
    mov cl, [si + FSW_energy]
    xor ch, ch
    cmp [FS_eenergy], cx
    jb .nx
    mov ah, [si + FSW_range]
    xor al, al
    shr ax, 1                       ; range * 128
    cmp [SC_r], ax
    jae .nx
    cmp dl, FWK_BOLT
    je .bolt
    jmp .beam
.nx:
    add si, FSW_SIZE
    inc di
    cmp di, FS_ecool + 2
    jb .l
    xor ax, ax
    ret
.bolt:
    mov cx, [FS_T + 4]              ; T.z > 0 and max(|Tx|, |Ty|) < Tz >> tol
    or cx, cx
    jle .nx
    mov ax, [FS_T]
    cwd
    xor ax, dx
    sub ax, dx
    mov bx, ax
    mov ax, [FS_T + 2]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, bx
    jae .m
    mov ax, bx
.m:
    mov dx, cx
    mov cl, [FS_prof + FSP_fire_tol]
    sar dx, cl
    cmp ax, dx
    jae .nx
    mov bx, FS_bolt                 ; no free bolt: rrsim's spawn_bolt fails
.fs:                                ; after the aim, which changes nothing,
    cmp byte [bx + FSB_life], 0     ; so it is not worked out
    je .fr
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .fs
    jmp .nx
.fr:
    push di
    mov ax, [SC_r]                  ; lead = (pspeed * (r >> lead)) >> 8
    mov cl, [si + FSW_lead]
    shr ax, cl
    imul word [FS_pspeed]
    mov cl, ah
    mov ch, dl
    sub cx, [FS_P + 7]              ; A = (-Px, -Py, lead - Pz)
    mov [SC_A + 4], cx
    mov ax, [FS_P + 1]
    neg ax
    mov [SC_A], ax
    mov bx, [FS_P + 4]
    neg bx
    mov [SC_A + 2], bx
    call fl_rlen
    or ax, ax
    jnz .r
    inc ax
.r:
    mov bx, ax                      ; q = (speed << 14) DIV rlen(A)
    mov dl, [si + FSW_speed]
    xor dh, dh
    xor ax, ax
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    cmp dx, bx                      ; (a quotient past 16 bits cannot be:
    jb .dv                          ;  |A| is near the range, > 100 hu;
    mov ax, 0FFFFh                  ;  this only keeps a DIV from faulting)
    jmp short .qq
.dv:
    div bx
.qq:
    mov bp, ax                      ; q, read unsigned
%macro FL_AIM 1                     ; vel[c] = (A[c] * q) SAR 6
    mov ax, [SC_A + 2 * (%1)]
    imul bp
    or bp, bp
    jns %%u
    add dx, [SC_A + 2 * (%1)]
%%u:
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov al, ah
    mov ah, dl
    mov [SC_vel + 2 * (%1)], ax
%endmacro
    FL_AIM 0
    FL_AIM 1
    FL_AIM 2
    mov word [SC_spos], FS_P
    mov al, 1
    call fl_spawn
    pop di
    jc .nx
    mov al, [si + FSW_cool]
    mov [di], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_eenergy], ax
    mov ax, FEV_E_BOLT
    ret
.beam:
    push si
    push di
    mov ax, [FS_T]
    mov bx, [FS_T + 2]
    xor cx, cx
    call fl_rlen
    mov bx, [FS_T + 4]
    mov cl, [FS_pstat + FSS_hit_radius]
    call fl_beam
    pop di
    pop si
    jnc .nx
    mov al, [si + FSW_cool]
    mov [di], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_eenergy], ax
    call fl_bdmg
    call fl_dmgp
    or ax, FEV_E_BEAM | FEV_E_BEAM_HIT
    ret

; =============================================================================
; FRAME - the SCENE packet (REGULUS-SPEC 11.1) from the state
; =============================================================================
fl_frame:
    mov ax, [G(RRG_VW)]
    mov bx, [G(RRG_VH)]
    mov cx, [G(RRG_FX)]
    mov dx, [G(RRG_FY)]
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    jne .g
    xor ax, ax                      ; no view yet: no lines
.g:
    mov es, [rr_ctx + RRC_SCENE]
    mov ds, [rr_ctx + RRC_STATE]
    mov [SC_vw], ax
    mov [SC_vh], bx
    mov [SC_fx], cx
    mov [SC_fy], dx
    mov byte [es:RRSC_FLAGS], RRSF_EXT  ; PATCHED by fl_optap (the options,
..@fl_oflg     equ $ - 1                   ; 5.4): | RRSF_ILACE, the backdrop's
    inc word [es:RRSC_SEQ]
    mov word [es:RRSC_LIGHT], FL_LIGHT0
    mov word [es:RRSC_LIGHT + 2], FL_LIGHT1
    mov word [es:RRSC_LIGHT + 4], FL_LIGHT2
    mov word [es:RRSC_BD + RRSB_KIND], RRBD_NONE   ; and no blobs
    ; --- the dust: R3D's particles, moved by what the ticks since the
    ; last packet flew and turned
    mov byte [es:RRSC_NDUST], FL_NDUST  ; PATCHED by fl_optap: 16 particles,
..@fl_ondu     equ $ - 1                   ; or FL_NDUST12
    xor ax, ax
    xchg ax, [SC_dmov]
    mov cl, 8
    sar ax, cl
    mov [es:RRSC_MOVE], ax
    xor ax, ax
    xchg ax, [SC_dyaw]
    mov [es:RRSC_YAW], ax
    xor ax, ax
    xchg ax, [SC_dpitch]
    mov [es:RRSC_PITCH], ax
    xor ax, ax
    xchg ax, [SC_droll]
    mov [es:RRSC_ROLL], ax
    ; --- object 0: the enemy, unless it is dead or gone ------------------
    mov byte [es:RRSC_NOBJ], 0
    mov al, [FS_result]
    cmp al, FRES_WON
    je .lines
    cmp al, FRES_E_ESCAPED
    je .lines
    mov byte [es:RRSC_NOBJ], 1
    mov al, [FS_estat + FSS_model]
    mov [es:RRSC_OBJ + RRSO_MODEL], al
    mov ax, [FS_range]
    mov [es:RRSC_OBJ + RRSO_RANGE], ax
    mov cl, 0
    cmp ax, FL_LOD0
    jb .lv
    inc cl
    cmp ax, FL_LOD1
    jb .lv
    inc cl
.lv:
    mov [es:RRSC_OBJ + RRSO_LEVEL], cl
    ; view space is y DOWN and so is a compiled model's own frame
    ; (tools/rrmodel.py): centre (x, -y, z); the model's axes in view
    ; X' = (Xx, -Xy, Xz), Y' = -(Yx, -Yy, Yz), Z' = (Zx, -Zy, Zz)
    mov ax, [FS_P + 1]
    mov [es:RRSC_OBJ + RRSO_CENTRE], ax
    mov ax, [FS_P + 4]
    neg ax
    mov [es:RRSC_OBJ + RRSO_CENTRE + 2], ax
    mov ax, [FS_P + 7]
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
%macro FL_B 3                       ; view basis word %1 = %3 * state word %2
    mov ax, [%2]
 %if %3 < 0
    neg ax
 %endif
    mov [es:RRSC_OBJ + RRSO_BASIS + (%1) * 2], ax
%endmacro
    FL_B 0, FS_X, 1
    FL_B 1, FS_X + 2, -1
    FL_B 2, FS_X + 4, 1
    FL_B 3, FS_Y, -1
    FL_B 4, FS_Y + 2, 1
    FL_B 5, FS_Y + 4, -1
    FL_B 6, FS_Z, 1
    FL_B 7, FS_Z + 2, -1
    FL_B 8, FS_Z + 4, 1
.lines:
    call fl_area                    ; the area's backdrop (or its station)
    ; --- the lines: the crosshair, then the live bolts ----------------------
    mov word [SC_nl], 0
    cmp word [SC_vw], 0
    je .ld
    mov ax, [SC_vw]
    shr ax, 1
    mov [SC_x0], ax
    mov bx, [SC_vh]
    shr bx, 1
    mov [SC_y0], bx
    mov di, RRSC_LINE
    sub ax, FL_XH                   ; across...
    mov [es:di], ax
    mov [es:di + 2], bx
    add ax, FL_XH * 2
    mov [es:di + 4], ax
    mov [es:di + 6], bx
    mov word [es:di + 8], FL_INKX
    add di, RRSC_LINESZ
    mov ax, [SC_x0]                 ; ...and down
    mov [es:di], ax
    mov [es:di + 4], ax
    sub bx, FL_XH / 2
    mov [es:di + 2], bx
    add bx, FL_XH
    mov [es:di + 6], bx
    mov word [es:di + 8], FL_INKX
    add di, RRSC_LINESZ
    mov word [SC_nl], 2
    mov si, FS_bolt
.b:
    cmp byte [si + FSB_life], 0
    je .bn
    mov ax, [si + FSB_pos + 1]      ; the head...
    mov bx, [si + FSB_pos + 4]
    mov cx, [si + FSB_pos + 7]
    call fl_gun
    call fl_proj
    jc .bn
    mov [es:di], ax
    mov [es:di + 2], bx
    mov ax, [si + FSB_vel]          ; ...and the tail, two ticks back
    mov cl, 7
    sar ax, cl
    neg ax
    add ax, [si + FSB_pos + 1]
    push ax
    mov bx, [si + FSB_vel + 2]
    sar bx, cl
    neg bx
    add bx, [si + FSB_pos + 4]
    mov cx, [si + FSB_vel + 4]
    sub cx, [FS_pspeed]
    push bx
    mov bx, cx
    mov cl, 7
    sar bx, cl
    mov cx, [si + FSB_pos + 7]
    sub cx, bx
    pop bx
    pop ax
    call fl_gun
    call fl_proj
    jnc .tl
    test byte [si + FSB_flags], 1   ; a tail still behind the glass: the
    jnz .bn                         ; enemy's is not drawn; the player's runs
    mov bx, [es:di + 2]             ; down the ray from the crosshair through
    sub bx, [SC_y0]                 ; its head to the view's lower edge
    jle .bn
    mov ax, [SC_vh]
    dec ax
    sub ax, [SC_y0]
    mov cx, [es:di]
    sub cx, [SC_x0]
    imul cx                         ; (under 2^15: half a view each way)
    idiv bx
    add ax, [SC_x0]
    jns .t0
    xor ax, ax
.t0:
    cmp ax, [SC_vw]
    jb .t1
    mov ax, [SC_vw]
    dec ax
.t1:
    mov bx, [SC_vh]
    dec bx
.tl:
    mov [es:di + 4], ax
    mov [es:di + 6], bx
    mov ax, FL_INKPB
    test byte [si + FSB_flags], 1
    jz .ik
    mov ax, FL_INKEB
.ik:
    mov [es:di + 8], ax
    add di, RRSC_LINESZ
    inc word [SC_nl]
.bn:
    add si, FSB_SIZE
    cmp si, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .b
    ; --- the beams fired since the last packet: the player's from the
    ; view's lower corners to the enemy (the crosshair when it is out of
    ; the view), the enemy's from itself to the lower edge
    test byte [SC_fev], FEV_P_BEAM | FEV_E_BEAM
    jz .ld
    mov ax, [FS_P + 1]
    mov bx, [FS_P + 4]
    mov cx, [FS_P + 7]
    call fl_proj
    jnc .bt
    and byte [SC_fev], ~FEV_E_BEAM & 0xFF
    mov ax, [SC_x0]
    mov bx, [SC_y0]
.bt:
    mov [SC_tx], ax
    mov [SC_ty], bx
    mov bx, [SC_vh]
    dec bx
    test byte [SC_fev], FEV_P_BEAM
    jz .be
    mov cx, FL_INKPB
    mov ax, [SC_vw]
    shr ax, 1
    shr ax, 1
    call fl_bline
    mov ax, [SC_vw]
    shr ax, 1
    shr ax, 1
    neg ax
    add ax, [SC_vw]
    call fl_bline
.be:
    test byte [SC_fev], FEV_E_BEAM
    jz .ld
    mov cx, FL_INKEB
    mov ax, [SC_x0]
    call fl_bline
.ld:
    mov word [SC_fev], 0
    mov al, [SC_nl]
    mov [es:RRSC_NLINE], al
    ; --- the INSTRUMENT block (REGULUS-SPEC 13.1): raw copies, VID does
    ; the rest. (VID's cockpit owns this block; keep it a list of copies.)
%macro FL_I 2                       ; RRSI word %1 = state word %2
    mov ax, [%2]
    mov [es:RRSI + (%1)], ax
%endmacro
    mov al, [FS_result]
    mov ah, [FS_estat + FSS_model]
    mov [es:RRSI + RRSI_RESULT], ax         ; (and RRSI_MODEL)
    mov al, [FS_ai]
    mov ah, RRSIF_LIVE
    mov [es:RRSI + RRSI_AI], al
    mov [es:RRSI + RRSI_FLAGS], ah
    FL_I RRSI_SPEED, FS_pspeed
    FL_I RRSI_SPEED + 2, FS_pstat + FSS_speed_max
    FL_I RRSI_ENERGY, FS_penergy
    FL_I RRSI_ENERGY + 2, FS_pstat + FSS_energy_max
    FL_I RRSI_SHIELD, FS_pshield
    FL_I RRSI_SHIELD + 2, FS_pstat + FSS_shield_max
    FL_I RRSI_HULL, FS_phull
    FL_I RRSI_HULL + 2, FS_pstat + FSS_hull_max
    FL_I RRSI_ESHIELD, FS_eshield
    FL_I RRSI_ESHIELD + 2, FS_estat + FSS_shield_max
    FL_I RRSI_EHULL, FS_ehull
    FL_I RRSI_EHULL + 2, FS_estat + FSS_hull_max
    FL_I RRSI_RANGE, FS_range
    FL_I RRSI_POS, FS_P + 1
    FL_I RRSI_POS + 2, FS_P + 4
    FL_I RRSI_POS + 4, FS_P + 7
    FL_I RRSI_FAR, FS_far_timer
    FL_I RRSI_EVENTS, FS_events
    jmp fl_ok

; =============================================================================
; fl_area - THE AREA'S BACKDROP (REGULUS-SPEC 12.6; rrsim.py area_packet is
; the rule, word for word). COSMETIC: the orientation SC_W is outside the
; block. One reortho stage of it (the enemy's routine, on W swapped into the
; enemy's X, Y, Z for the call), then the item furthest toward the nose:
; RRSC_BD for a sun, a planet or a nebula, an object after the enemy for a
; station. An item is (kind, axis, tilt, shift, radius, ink, aux) and its
; direction is a column of W, tilted by a shifted second: no multiply.
; DS = STATE, ES = SCENE; clobbers everything but DS, ES.
; =============================================================================
%if FA_SUN != RRBD_SUN || FA_PLANET != RRBD_PLANET || FA_NEBULA != RRBD_NEBULA
 %error "rrsim's FA_ kinds are RRSC_BD's RRBD_ kinds"
%endif
fl_area:
    inc word [SC_wfr]               ; a stage every fourth frame: stage
    mov ax, [SC_wfr]                ; (count >> 2) & 7, 5..7 none
    test al, 3
    jnz .pk
    shr al, 1
    shr al, 1
    and al, 7
    cmp al, 5
    jae .pk
    push ax
    call fl_wswap
    pop ax
    call fl_reortho
    call fl_wswap
.pk:
    mov cl, [SC_area]
    xor ch, ch
    jcxz .x0
    mov si, SC_area + 2
    mov word [SC_bz], 8000h
.i:
    push cx
    push si
    inc si                          ; -> axis, tilt, shift
    call fl_avec
    pop si
    pop cx
    mov ax, [SC_dv + 4]
    cmp ax, [SC_bz]
    jle .n                          ; (the first of equals)
    mov [SC_bz], ax
    mov [SC_bi], si
    mov [SC_db + 4], ax
    mov ax, [SC_dv]
    mov [SC_db], ax
    mov ax, [SC_dv + 2]
    mov [SC_db + 2], ax
.n:
    add si, FA_ITEMSZ
    loop .i
    cmp word [SC_bz], FA_ZMIN
    jge .pub
.x0:
    ret
.pub:
    mov si, [SC_bi]
    mov al, [si]
    cmp al, FA_STATION
    je fl_astation
    cmp al, FA_NEBULA
    je fl_anebula
    mov ah, 1                       ; a sun or a planet: one blob
    mov [es:RRSC_BD + RRSB_KIND], ax
    mov di, RRSC_BD + RRSB_BLOB
    mov bx, SC_db
    mov dx, [si + 4]
    mov al, [si + 6]
    call fl_ablob
    cmp byte [si], FA_PLANET
    jne .x
    mov al, [si + 7]
    mov [es:RRSC_BD + RRSB_NIGHTINK], al
    mov ax, 95 << 8 | 57            ; no light axis: away from the packet's
    mov bl, [SC_area + 1]
    cmp bl, 0FFh
    je .nt
    mov [SC_lt], bl                 ; night away from the light axis L:
    mov byte [SC_lt + 1], 0FFh      ; (-L.x SAR 7, L.y SAR 7), to +-127
    mov si, SC_lt
    call fl_avec
    mov ax, [SC_dv]
    neg ax
    call fl_s7
    mov dl, al
    mov ax, [SC_dv + 2]
    call fl_s7
    mov ah, al
    mov al, dl
.nt:
    mov [es:RRSC_BD + RRSB_NIGHTX], ax
.x:
    ret

; fl_anebula - SI -> the item: a blob a template row, d + us (U SAR ush) +
; vs (V SAR vsh), U and V the next two of W after the item's axis. U and V
; are shifted ONCE, by 4, 5 and 6 (the template's only shifts), into SC_uv.
fl_anebula:
    mov byte [es:RRSC_BD + RRSB_KIND], RRBD_NEBULA
    mov byte [es:RRSC_BD + RRSB_NBLOB], FA_NBLOB
    mov al, [si + 1]
    shr al, 1
    mov di, SC_uv
    mov cx, 2
.uv:                                ; U = W[(a + 1) % 3], then V
    inc ax
    cmp al, 3
    jb .u
    sub al, 3
.u:
    push ax
    push cx
    mov bl, 6
    mul bl
    mov bx, ax
    mov cx, 3
.c:
    mov ax, [SC_W + bx]
    push cx
    mov cl, 4
    sar ax, cl
    pop cx
    mov [di], ax                    ; >> 4
    sar ax, 1
    mov [di + 6], ax                ; >> 5
    sar ax, 1
    mov [di + 12], ax               ; >> 6
    inc bx
    inc bx
    inc di
    inc di
    loop .c
    add di, 12
    pop cx
    pop ax
    loop .uv
    mov si, SC_neb
    mov di, RRSC_BD + RRSB_BLOB
    mov cx, FA_NBLOB
.b:
    push cx
    mov ax, [SC_db]
    mov [SC_dv], ax
    mov ax, [SC_db + 2]
    mov [SC_dv + 2], ax
    mov ax, [SC_db + 4]
    mov [SC_dv + 4], ax
    mov al, [si]
    xor bx, bx                      ; U's shifts at SC_uv
    call fl_nterm
    mov al, [si + 1]
    mov bx, 18                      ; V's
    call fl_nterm
    mov bx, SC_dv
    mov dx, [si + 2]
    mov al, [si + 4]
    call fl_ablob
    add si, 5
    add di, RRSD_SIZE
    pop cx
    loop .b
    ret

; fl_nterm - AL = a template shift (0: none, else 4..6, bit 7: subtract),
; BX = the vector's place in SC_uv (0 U, 18 V): SC_dv -+= the vector SAR it
fl_nterm:
    mov dl, al
    and al, 7Fh
    jz .x
    sub al, 4
    mov cl, 6
    mul cl
    add bx, ax
    mov ax, [SC_uv + bx]
    mov cx, [SC_uv + bx + 2]
    mov bx, [SC_uv + bx + 4]
    test dl, 80h
    jz .a
    neg ax
    neg cx
    neg bx
.a:
    add [SC_dv], ax
    add [SC_dv + 2], cx
    add [SC_dv + 4], bx
.x:
    ret

; fl_astation - SI -> the item: an object after the enemy (none: object 0
; is nothing - a model R3D culls, z 0 so SND locks on nothing)
fl_astation:
    cmp byte [es:RRSC_NOBJ], 0
    jne .o
    mov byte [es:RRSC_OBJ + RRSO_MODEL], 0FFh
    mov word [es:RRSC_OBJ + RRSO_CENTRE + 4], 0
.o:
    mov byte [es:RRSC_NOBJ], 2
    mov di, RRSC_OBJ + RRSO_SIZE
    mov byte [es:di + RRSO_MODEL], RRMDL_STATION
    mov al, [si + 6]
    mov [es:di + RRSO_LEVEL], al
    mov ax, [si + 4]
    mov [es:di + RRSO_RANGE], ax
    mov ax, [SC_db]
    mov [es:di + RRSO_CENTRE], ax
    mov ax, [SC_db + 2]
    neg ax
    mov [es:di + RRSO_CENTRE + 2], ax
    mov ax, [SC_db + 4]
    mov [es:di + RRSO_CENTRE + 4], ax
    mov si, SC_W                    ; W0 (x, -y, z), -(W1 x -y z), W2 (x, -y, z)
    add di, RRSO_BASIS
    mov cx, 3
.v:
    mov ax, [si]
    mov dx, [si + 2]
    mov bx, [si + 4]
    neg dx
    cmp cx, 2
    jne .s
    neg ax
    neg dx
    neg bx
.s:
    mov [es:di], ax
    mov [es:di + 2], dx
    mov [es:di + 4], bx
    add si, 6
    add di, 6
    loop .v
    ret

; fl_avec - SI -> an item's (axis, tilt, shift) -> SC_dv = its direction:
; sgn W[axis / 2], plus the tilt's term. Keeps SI, DI.
fl_avec:
    mov al, [si]
    shr al, 1
    mov bl, 6
    mul bl
    mov bx, ax
    mov ax, [SC_W + bx]
    mov cx, [SC_W + bx + 2]
    mov dx, [SC_W + bx + 4]
    test byte [si], 1
    jz .p
    neg ax
    neg cx
    neg dx
.p:
    mov [SC_dv], ax
    mov [SC_dv + 2], cx
    mov [SC_dv + 4], dx
    mov bl, [si + 1]
    cmp bl, 0FFh
    je .x
    mov al, [si + 2]
    test bl, 1
    jz .t
    or al, 80h
.t:
    shr bl, 1
    jmp short fl_aterm
.x:
    ret

; fl_aterm - AL = a shift (bit 7: subtract; 0: none), BL = a W index 0..2:
; SC_dv += -+ (W[BL] SAR shift), word by word. Keeps SI, DI.
fl_aterm:
    mov cl, al
    and cl, 7Fh
    jz .x
    mov ch, al
    mov al, 6
    mul bl
    mov bx, ax
    xor dx, dx
.c:
    mov ax, [SC_W + bx]
    sar ax, cl
    test ch, 80h
    jz .p
    neg ax
.p:
    push bx
    mov bx, dx
    add [SC_dv + bx], ax
    pop bx
    inc bx
    inc bx
    inc dx
    inc dx
    cmp dx, 6
    jb .c
.x:
    ret

; fl_ablob - ES:DI -> a blob: direction BX -> (x, y, z) sim frame, written
; (x, -y, z); DX = its radius, AL = its ink
fl_ablob:
    push ax
    mov ax, [bx]
    mov [es:di + RRSD_DIR], ax
    mov ax, [bx + 2]
    neg ax
    mov [es:di + RRSD_DIR + 2], ax
    mov ax, [bx + 4]
    mov [es:di + RRSD_DIR + 4], ax
    mov [es:di + RRSD_RADIUS], dx
    pop ax
    mov [es:di + RRSD_INK], al
    ret

; fl_s7 - AX -> AX = AX SAR 7, to +-127
fl_s7:
    mov cl, 7
    sar ax, cl
    cmp ax, 127
    jle .a
    mov ax, 127
.a:
    cmp ax, -127
    jge .b
    mov ax, -127
.b:
    ret

; fl_wswap - SC_W <-> the enemy's X, Y, Z (fl_reortho's operands)
fl_wswap:
    mov si, SC_W
    mov di, FS_X
    mov cx, 9
.s:
    mov ax, [si]
    xchg ax, [di]
    mov [si], ax
    inc si
    inc si
    inc di
    inc di
    loop .s
    ret

; fl_gun - the player's bolts leave the origin along the view axis, which
; projects every one of them onto the crosshair: DRAW them from a gun mount
; (left and right by slot, below the eye) so they read as converging
; tracers. Cosmetic - the simulation's bolt is where it was. SI -> the bolt,
; (AX, BX) = its x and y; keeps the rest.
fl_gun:
    test byte [si + FSB_flags], 1
    jnz .x
    push cx
    mov cx, si
    sub cx, FS_bolt
    test cl, 2                      ; slots 0, 18, 36, 54: every other one
    pop cx
    jnz .l
    add ax, FL_GUNX * 2
.l:
    sub ax, FL_GUNX
    sub bx, FL_GUNY
.x:
    ret

; fl_bline - a line from (AX, BX) to (SC_tx, SC_ty) in ink CX, when the
; packet has room. ES:DI -> the next line. Keeps BX, CX.
fl_bline:
    cmp word [SC_nl], RRSC_MAXLINE
    jae .x
    mov [es:di], ax
    mov [es:di + 2], bx
    mov ax, [SC_tx]
    mov [es:di + 4], ax
    mov ax, [SC_ty]
    mov [es:di + 6], ax
    mov [es:di + 8], cx
    add di, RRSC_LINESZ
    inc word [SC_nl]
.x:
    ret

; fl_proj - a sim-frame point (AX, BX, CX = x, y up, z; half-metres) -> the
; view pixel (AX, BX), or CF = 1 when it is behind, too wide or off the view.
; Uses VID's focal lengths (the line is cosmetic: R3D's own tables are the
; renderer's business). Keeps SI, DI, ES.
fl_proj:
    cmp cx, 16
    jl .no
    push bx
    mov bx, ax                      ; |x| < z and |y| < z
    or bx, bx
    jns .a
    neg bx
.a:
    cmp bx, cx
    pop bx
    jae .no
    push ax
    mov ax, bx
    or ax, ax
    jns .b
    neg ax
.b:
    cmp ax, cx
    pop ax
    jae .no
    push bx
    imul word [SC_fx]               ; x * fx / z
    idiv cx
    add ax, [SC_x0]
    pop bx
    cmp ax, [SC_vw]
    jae .no
    push ax
    mov ax, bx
    neg ax                          ; view y is down
    imul word [SC_fy]
    idiv cx
    add ax, [SC_y0]
    mov bx, ax
    pop ax
    cmp bx, [SC_vh]
    jae .no
    clc
    ret
.no:
    stc
    ret

; --- the data --------------------------------------------------------------
; --- bss ---------------------------------------------------------------------
fl_crct     equ rr_image_end + 0    ; 256 words: the CRC table
fl_sp       equ rr_image_end + 512  ; db player, db enemy (fl_setup)
fl_sseed    equ rr_image_end + 514
    RR_MODULE_END 516
