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
;           checkpoint CRC every 256 ticks (RRST_CKCRC), and, ~3 s after a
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
; The two 24-bit quantities (the enemy's position, a bolt's position) are
; worked as 32-bit DX:AX and stored as their low three bytes. rrsim wraps them
; at 24 bits after every step; no value reaches that (tools/rrsim.py
; `extremes` runs the design's limits under STRICT), so the two agree.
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
    RR_VERBS_END

%include "rrsim.inc"                ; GENERATED: the block's map, the presets

%if FSIM_SIZE > RRST_SIMMAX
 %error "rrsim's state block outgrew RRST_SIMMAX"
%endif

%define G(x) (rr_ctx + RRC_GEOM + (x))
FL_VER      equ 0x0100 | FSIM_VER   ; high byte ours, low byte RR_SIMVER
FL_RESTART  equ 109                 ; ticks from a result to the next fight
FL_LIGHT0   equ -7318               ; rrrender DEFAULT_LIGHT: up, left,
FL_LIGHT1   equ -12197              ; behind the viewer (view space, y down)
FL_LIGHT2   equ -8131
FL_LOD0     equ 2500                ; range below which the near level is
FL_LOD1     equ 8000                ; drawn, then the mid, then the far
FL_INKX     equ 0 * 8 + 7           ; the crosshair: hull, shade 7 (white)
FL_INKPB    equ 4 * 8 + 6           ; the player's bolt: glow
FL_INKEB    equ 3 * 8 + 7           ; the enemy's: red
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
SCV SC_rk0, 1                       ; rot3's shifts: k, k+1, 3k+2
SCV SC_rk1, 1
SCV SC_rk2, 2
SCV SC_rr0, 2                       ; ...and their rounding terms
SCV SC_rr1, 2
SCV SC_rr2, 4                       ; (a dword: 1 << 16 at k = 5)
SCV SC_rot, 2                       ; fl_rot3_k for this k
SCV SC_oi2, 2                       ; a turn's pair: word offsets...
SCV SC_oj2, 2
SCV SC_oi3, 2                       ; ...and p24 offsets
SCV SC_oj3, 2
SCV SC_px, 2                        ; the enemy's position, integer words
SCV SC_py, 2
SCV SC_pz, 2
SCV SC_r, 2                         ; the range, this tick
SCV SC_ed, 6                        ; the enemy's displacement, this tick
SCV SC_T, 6                         ; decide(): the player in the enemy's frame
SCV SC_L, 6                         ; ...the lead point
SCV SC_lead, 2
SCV SC_lx, 2                        ; ...the steering target
SCV SC_ly, 2
SCV SC_lz, 2
SCV SC_ai, 2                        ; ...the state being decided
SCV SC_wide, 2
SCV SC_nosed, 2
SCV SC_A, 6                         ; enemy_try_fire's aim
SCV SC_vel, 6                       ; a new bolt's velocity
SCV SC_spos, 2                      ; ...and where its position comes from
SCV SC_hr, 2                        ; bolt_hit's radius
SCV SC_R, 6                         ; ...its relative position
SCV SC_q, 6                         ; ...and step
SCV SC_n, 2                         ; a loop's index
SCV SC_w, 2                         ; a weapon record's offset
SCV SC_vw, 2                        ; FRAME: the view, from the geometry
SCV SC_vh, 2
SCV SC_fx, 2
SCV SC_fy, 2
SCV SC_nl, 2                        ; FRAME: lines written
SCV SC_x0, 2
SCV SC_y0, 2
SCV SC_zero, 10                     ; the origin: a player bolt's position
SCV SC_bd, 2                        ; beam_hits: d, z, hr
SCV SC_bz, 2
SCV SC_bh, 2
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
    mov byte [es:FS_hit_age], 255
    mov ax, [es:FS_P + 1]
    mov bx, [es:FS_P + 4]
    mov cx, [es:FS_P + 7]
    call fl_rlen
    mov [es:FS_range], ax
    mov si, fs_bd
    mov di, FS_bd
    mov cx, 12
    rep movsw
    mov byte [es:RRST_RESTART], 0
    inc word [es:RRST_FIGHTS]
    mov di, RRST_REC
    xor ax, ax
    mov cx, RRSR_DATA / 2
    rep stosw
    mov ax, [fl_sp]
    mov [es:RRST_REC + RRSR_PLAYER], ax
    mov ax, [fl_sseed]
    mov [es:RRST_REC + RRSR_SEED], ax
    ret

; =============================================================================
; TICK - AX = the input word
; =============================================================================
fl_tick:
    push ds
    pop es                          ; ES = ours: ATAB, the CRC table
    mov ds, [rr_ctx + RRC_STATE]
    mov dx, ax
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
.go:
    call fl_rec
    mov ax, dx
    call fl_sim
    cmp byte [FS_result], 0
    je .ck
    cmp byte [RRST_RESTART], 0
    jne .ck
    mov byte [RRST_RESTART], FL_RESTART
.ck:
    test byte [FS_tick], 255        ; a checkpoint every 256 ticks
    jnz .x
    call fl_crc
    mov [RRST_CKCRC], ax
    mov ax, [FS_tick]
    mov [RRST_CKTICK], ax
    inc word [RRST_CKN]
.x:
    jmp fl_ok

; fl_rec - DX = the tick's input word into the ring: (hold, input) records
fl_rec:
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jnz .x
    mov bx, [RRST_REC + RRSR_N]
    or bx, bx
    jz .new
    mov si, bx
    shl si, 1
    add si, bx
    add si, RRST_REC + RRSR_DATA - 3
    cmp [si + 1], dx
    jne .new
    cmp byte [si], 255
    je .new
    inc byte [si]
    jmp short .t
.new:
    cmp bx, RRSR_MAX
    jb .ok
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
.x:
    ret
.ok:
    mov si, bx
    shl si, 1
    add si, bx
    mov byte [si + RRST_REC + RRSR_DATA], 1
    mov [si + RRST_REC + RRSR_DATA + 1], dx
    inc word [RRST_REC + RRSR_N]
.t:
    inc word [RRST_REC + RRSR_TICKS]
    ret

; fl_crc - rrsim checksum(): CRC-16/CCITT-FALSE of the block -> AX
fl_crc:
    mov dx, 0xFFFF
    xor si, si
    mov cx, FSIM_SIZE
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
    mov ax, dx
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

; fl_setk - AL = k (1..FL_KMAX): rot3's copy, and rot3_24's shifts and
; rounding terms
fl_setk:
    mov bl, al
    dec bl
    xor bh, bh
    shl bx, 1
    mov bx, [es:fl_rots + bx]
    mov [SC_rot], bx
    mov [SC_rk0], al
    mov cl, al
    mov bx, 1
    shl bx, cl
    mov [SC_rr1], bx                ; 1 << k
    shr bx, 1
    mov [SC_rr0], bx                ; 1 << (k - 1)
    inc cl
    mov [SC_rk1], cl
    mov cl, al
    add cl, al
    add cl, al
    inc cl                          ; 3k + 1
    xor bx, bx
    xor dx, dx
    cmp cl, 16
    jb .lo
    sub cl, 16
    inc dx
    shl dx, cl
    jmp short .s
.lo:
    inc bx
    shl bx, cl
.s:
    mov [SC_rr2], bx
    mov [SC_rr2 + 2], dx
    add al, al
    add al, [SC_rk0]
    add al, 2
    mov [SC_rk2], al                ; 3k + 2
    ret

; fl_rot3_k - rrsim rot3(AX = a, BX = b) -> AX, BX, one copy per k with
; its shifts and rounding terms as immediates (fl_setk picks the copy into
; SC_rot). On 16 bits the middle correction rsh(a, 3k + 2) exists only while
; 3k + 2 < 16. Clobbers CX, DX.
%macro FL_ROT3 1
fl_rot3_%1:
    mov cl, %1 + 1
    mov dx, bx
    add dx, 1 << %1
    sar dx, cl
    sub ax, dx                      ; a -= rsh(b, k + 1)
    mov dx, ax
    add dx, 1 << (%1 - 1)
    dec cl
    sar dx, cl
    add bx, dx                      ; b += rsh(a, k)
 %if 3 * %1 + 2 < 16
    mov dx, ax
    add dx, 1 << (3 * %1 + 1)
    mov cl, 3 * %1 + 2
    sar dx, cl
    sub bx, dx                      ; ...- rsh(a, 3k + 2)
    mov cl, %1 + 1
 %else
    inc cl
 %endif
    mov dx, bx
    add dx, 1 << %1
    sar dx, cl
    sub ax, dx                      ; a -= rsh(b, k + 1)
    ret
%endmacro
FL_KMAX     equ 7                   ; turn_k 1..7 (the presets use 3..5)
%assign fl_k 1
%rep FL_KMAX
    FL_ROT3 fl_k
 %assign fl_k fl_k + 1
%endrep
fl_rots:
%assign fl_k 1
%rep FL_KMAX
    dw fl_rot3_ %+ fl_k
 %assign fl_k fl_k + 1
%endrep

; fl_rw - SI -> a, DI -> b (words): rot3 in place
fl_rw:
    mov ax, [si]
    mov bx, [di]
    call [SC_rot]
    mov [si], ax
    mov [di], bx
    ret

; fl_rv16 - SI = a vector's base: rot3 of its components (oi2, oj2)
fl_rv16:
    mov di, si
    add si, [SC_oi2]
    add di, [SC_oj2]
    jmp short fl_rw

; fl_ld24 - BX -> an s24 -> DX:AX
fl_ld24:
    mov al, [bx + 2]
    cbw
    mov dx, ax
    mov ax, [bx]
    ret

; fl_sar32 - DX:AX SAR CL (CL >= 1)
fl_sar32:
    cmp cl, 8
    jb .l
    mov al, ah                      ; a byte at a time while it can
    mov ah, dl
    mov dl, dh
    add dh, dh
    sbb dh, dh                      ; DH = the sign of the new DL
    sub cl, 8
    jnz fl_sar32
    ret
.l:
    sar dx, 1
    rcr ax, 1
    dec cl
    jnz .l
    ret

; fl_rp - rrsim rot3_24 on SI -> a, DI -> b (s24 in place)
fl_rp:
    mov bx, di                      ; a -= rsh24(b, k + 1)
    call fl_ld24
    add ax, [SC_rr1]
    adc dx, 0
    mov cl, [SC_rk1]
    call fl_sar32
    sub [si], ax
    sbb [si + 2], dl
    mov bx, si                      ; b += rsh24(a, k)
    call fl_ld24
    add ax, [SC_rr0]
    adc dx, 0
    mov cl, [SC_rk0]
    call fl_sar32
    add [di], ax
    adc [di + 2], dl
    mov bx, si                      ; b -= rsh24(a, 3k + 2)
    call fl_ld24
    add ax, [SC_rr2]
    adc dx, [SC_rr2 + 2]
    mov cl, [SC_rk2]
    call fl_sar32
    sub [di], ax
    sbb [di + 2], dl
    mov bx, di                      ; a -= rsh24(b, k + 1)
    call fl_ld24
    add ax, [SC_rr1]
    adc dx, 0
    mov cl, [SC_rk1]
    call fl_sar32
    sub [si], ax
    sbb [si + 2], dl
    ret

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
    mov al, 1
    shl al, cl
    mov [SC_dbit], al
    ; --- 2 the player turns: this phase's axis --------------------------
    mov al, [FS_ph]
    mov cl, al
    shl cl, 1
    mov bx, [SC_inp]
    shr bx, cl
    mov dl, bl
    and dl, 1
    shr bl, 1
    and bl, 1
    sub dl, bl                      ; d = first bit - second bit
    or al, al
    jz .p0
    neg dl                          ; yaw and roll: the LEFT bit comes first
.p0:
    or dl, dl
    jz .s4
    mov ah, [FS_pstat + FSS_turn_duty]
    test ah, [SC_dbit]
    jz .s4
    call fl_pturn
    ; --- 4 thrust ------------------------------------------------------
.s4:
    mov ax, [SC_inp]
    and ax, FIN_THR_UP | FIN_THR_DN
    cmp ax, FIN_THR_UP
    jne .dn
    mov ax, [FS_pspeed]
    add ax, [FS_pstat + FSS_accel]
    cmp ax, [FS_pstat + FSS_speed_max]
    jle .ts
    mov ax, [FS_pstat + FSS_speed_max]
    jmp short .ts
.dn:
    cmp ax, FIN_THR_DN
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
    jnz .s7
    call fl_decide
    jmp short .s7
.et:
    mov ah, [FS_estat + FSS_turn_duty]
    test ah, [SC_dbit]
    jz .s7
    or al, al
    jnz .ey
    mov al, [FS_tpitch]
    mov si, FS_Y
    mov di, FS_Z
    jmp short .er
.ey:
    mov al, [FS_tyaw]
    mov si, FS_X
    mov di, FS_Z
.er:
    or al, al
    jz .s7
    jns .ep
    xchg si, di
.ep:
    push si
    push di
    mov al, [FS_estat + FSS_turn_k]
    call fl_setk
    pop di
    pop si
    mov byte [SC_n], 3              ; rot_pair: componentwise
.ec:
    call fl_rw
    inc si
    inc si
    inc di
    inc di
    dec byte [SC_n]
    jnz .ec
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
    xor si, si
    xor di, di
.mv:
    mov ax, [FS_espeed]
    mov bx, [FS_Z + si]
    call fl_mul14
    mov [SC_ed + si], ax
    cwd
    add [FS_P + di], ax
    adc [FS_P + di + 2], dl
    add di, 3
    inc si
    inc si
    cmp si, 6
    jb .mv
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
    mov ax, [SC_px]
    mov bx, [SC_py]
    mov cx, [SC_pz]
    call fl_maxabs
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
    mov ax, [SC_px]
    mov bx, [SC_py]
    mov cx, [SC_pz]
    call fl_maxabs
    cmp ax, FFENCE
    jb .nf
    mov word [FS_far_timer], FBREAK_TICKS
    jmp short .ft
.nf:
    cmp word [SC_r], FR_BREAK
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
    call fl_pfire
    ; --- 11 the bolts: move, then hit ----------------------------------
    call fl_bolts
    ; --- 12 the timers and recharge ------------------------------------
    mov si, FS_pcool
    call .dec2
    mov si, FS_ecool
    call .dec2
    cmp byte [FS_hit_age], 255
    jae .ha
    inc byte [FS_hit_age]
.ha:
    cmp byte [FS_bump_cool], 0
    je .bk
    dec byte [FS_bump_cool]
.bk:
    cmp byte [FS_ph], 0
    jne .s13
    mov si, FS_pdelay
    mov di, FS_pshield
    mov bx, FS_pstat
    call .rech
    mov si, FS_edelay
    mov di, FS_eshield
    mov bx, FS_estat
    call .rech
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
    ; --- 13 re-orthonormalisation: phase 1 of cycles with (cyc & 15) < 4
.s13:
    cmp byte [FS_ph], 1
    jne .s14
    mov al, [FS_cyc]
    and al, 15
    cmp al, 4
    jae .s14
    call fl_reortho
    ; --- 14 results, the alarm, the clock -------------------------------
.s14:
    cmp byte [FS_result], FRES_NONE
    jne .al
    cmp word [FS_ehull], 0
    jne .lh
    mov byte [FS_result], FRES_WON
    or word [SC_ev], FEV_E_DEAD
    jmp short .al
.lh:
    cmp word [FS_phull], 0
    jne .al
    mov byte [FS_result], FRES_LOST
    or word [SC_ev], FEV_P_DEAD
.al:
    mov ax, [FS_pstat + FSS_hull_max]
    shr ax, 1
    shr ax, 1
    cmp [FS_phull], ax
    jae .ev
    or word [SC_ev], FEV_ALARM
.ev:
    mov ax, [SC_ev]
    mov [FS_events], ax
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

.dec2:                              ; two cooldown bytes at SI, to 0
    cmp byte [si], 0
    je .d1
    dec byte [si]
.d1:
    cmp byte [si + 1], 0
    je .d2
    dec byte [si + 1]
.d2:
    ret

.rech:                              ; SI -> the delay, DI -> the shield,
    mov al, [si]                    ; BX -> the stat block
    or al, al
    jz .r0
    sub al, 3
    jae .r1
    xor al, al
.r1:
    mov [si], al
    ret
.r0:
    test byte [FS_cyc], 3
    jnz .r2
    mov al, [bx + FSS_shield_rech]
    xor ah, ah
    add ax, [di]
    cmp ax, [bx + FSS_shield_max]
    jbe .r3
    mov ax, [bx + FSS_shield_max]
.r3:
    mov [di], ax
.r2:
    ret

; fl_pturn - rrsim player_turn(): AL = the phase (axis), DL = the direction
fl_pturn:
    shl al, 1
    cmp dl, 0
    jg .pos
    inc al
.pos:
    xor ah, ah
    shl al, 1
    mov bx, ax
    mov al, [es:fl_pairs + bx]      ; i
    xor ah, ah
    mov cx, ax
    shl ax, 1
    mov [SC_oi2], ax
    add ax, cx
    mov [SC_oi3], ax
    mov al, [es:fl_pairs + bx + 1]  ; j
    xor ah, ah
    mov cx, ax
    shl ax, 1
    mov [SC_oj2], ax
    add ax, cx
    mov [SC_oj3], ax
    mov al, [FS_pstat + FSS_turn_k]
    call fl_setk
    mov si, FS_P                    ; the enemy's position: rot3 on the s24
    mov di, si
    add si, [SC_oi3]
    add di, [SC_oj3]
    call fl_rp
    mov si, FS_X
    call fl_rv16
    mov si, FS_Y
    call fl_rv16
    mov si, FS_Z
    call fl_rv16
    mov bx, FS_bolt                 ; each live bolt: the integer words of
.b:                                 ; its position, then its velocity
    cmp byte [bx + FSB_life], 0
    je .n
    push bx
    lea si, [bx + FSB_pos + 1]
    mov di, si
    add si, [SC_oi3]
    add di, [SC_oj3]
    call fl_rw
    pop bx
    push bx
    lea si, [bx + FSB_vel]
    call fl_rv16
    pop bx
.n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .b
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
; -> CF = 1 hit. Clobbers AX..DX.
fl_beam:
    or bx, bx
    jle .miss
    mov [SC_bd], ax
    mov [SC_bz], bx
    mov [SC_bh], cl
    mov ax, [FS_range]              ; atab(r)
    cmp ax, 5120
    jae .far
    mov cl, 5
    shr ax, cl
    jmp short .at
.far:
    sub ax, 5120
    mov al, ah
    xor ah, ah
    cmp ax, 91
    jbe .f1
    mov ax, 91
.f1:
    add ax, 160
.at:
    mov bx, ax
    mov al, [es:fs_atab + bx]
    mul byte [SC_bh]                ; A(r) * hr
    mov cl, 5
    shr ax, cl                      ; rapp
    mul word [SC_bz]                ; rapp * z (both positive)
    mov bx, ax
    mov cx, dx                      ; CX:BX
    mov ax, [SC_bd]
    mov dx, ax
    push cx
    mov cl, 10
    shl ax, cl
    mov cl, 6
    shr dx, cl                      ; DX:AX = d << 10
    pop cx
    cmp dx, cx                      ; hit iff (d << 10) <= rapp * z
    jb .hit
    ja .miss
    cmp ax, bx
    ja .miss
.hit:
    stc
    ret
.miss:
    clc
    ret

; fl_spawn - rrsim spawn_bolt(): AL = the owner, [SC_spos] -> its position
; (an s24 x 3, in STATE), [SC_vel] its velocity, SI -> the weapon.
; CF = 1: no free bolt. Keeps SI.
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
    push si
    mov si, [SC_spos]
    mov cx, 9
.p:
    mov al, [si]
    mov [bx + FSB_pos], al
    inc si
    inc bx
    loop .p
    sub bx, 9
    mov ax, [SC_vel]
    mov [bx + FSB_vel], ax
    mov ax, [SC_vel + 2]
    mov [bx + FSB_vel + 2], ax
    mov ax, [SC_vel + 4]
    mov [bx + FSB_vel + 4], ax
    pop si
    mov al, [si + FSW_life]
    mov [bx + FSB_life], al
    mov al, [si + FSW_dmg]
    mov [bx + FSB_dmg], al
    clc
    ret

; fl_pfire - rrsim tick() step 10: mounts 0, 1 on input bits 8, 9
fl_pfire:
    mov byte [SC_n], 0
.l:
    mov al, [SC_n]
    mov cl, al
    mov bx, FIN_FIRE1
    shl bx, cl
    test [SC_inp], bx
    jz .nx
    mov ah, FSW_SIZE
    mul ah
    add ax, FS_pstat + FSS_w
    mov si, ax
    mov al, [si + FSW_kind]
    cmp al, FWK_NONE
    je .nx
    mov bl, [SC_n]
    xor bh, bh
    cmp byte [FS_pcool + bx], 0
    jne .nx
    mov cl, [si + FSW_energy]
    xor ch, ch
    cmp [FS_penergy], cx
    jb .nx
    cmp al, FWK_BEAM
    jne .bolt
    mov al, [si + FSW_cool]
    mov [FS_pcool + bx], al
    sub [FS_penergy], cx
    or word [SC_ev], FEV_P_BEAM
    mov ah, [si + FSW_range]        ; r < range * 128
    xor al, al
    shr ax, 1
    cmp [SC_r], ax
    jae .nx
    mov ax, [SC_px]
    mov bx, [SC_py]
    xor cx, cx
    call fl_rlen
    mov bx, [SC_pz]
    mov cl, [FS_estat + FSS_hit_radius]
    call fl_beam
    jnc .nx
    call fl_bdmg
    call fl_dmge
    or ax, FEV_P_BEAM_HIT
    or [SC_ev], ax
    jmp short .nx
.bolt:
    xor ax, ax
    mov [SC_vel], ax
    mov [SC_vel + 2], ax
    mov ah, [si + FSW_speed]
    add ax, [FS_pspeed]
    mov [SC_vel + 4], ax
    mov word [SC_spos], SC_zero
    mov word [SC_zero], 0           ; (the origin: nine zero bytes)
    mov word [SC_zero + 2], 0
    mov word [SC_zero + 4], 0
    mov word [SC_zero + 6], 0
    mov byte [SC_zero + 8], 0
    xor al, al
    call fl_spawn
    jc .nx
    mov bl, [SC_n]
    xor bh, bh
    mov al, [si + FSW_cool]
    mov [FS_pcool + bx], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_penergy], ax
    or word [SC_ev], FEV_P_BOLT
.nx:
    inc byte [SC_n]
    cmp byte [SC_n], 2
    jb .l
    ret

; fl_bolts - rrsim tick() step 11: each live bolt moves, then tests its hit.
; The common case - the bolt is 128 hu or more from its target on some axis -
; is decided here in registers; bolt_hit's samples run only inside that box.
fl_bolts:
    mov bx, FS_bolt
.b:
    cmp byte [bx + FSB_life], 0
    je .n
    mov ax, [bx + FSB_vel]
    cwd
    add [bx + FSB_pos], ax
    adc [bx + FSB_pos + 2], dl
    mov ax, [bx + FSB_vel + 2]
    cwd
    add [bx + FSB_pos + 3], ax
    adc [bx + FSB_pos + 5], dl
    mov ax, [bx + FSB_vel + 4]
    cwd
    add [bx + FSB_pos + 6], ax
    adc [bx + FSB_pos + 8], dl
    mov ax, [FS_pspeed]
    cwd
    sub [bx + FSB_pos + 6], ax
    sbb [bx + FSB_pos + 8], dl
    dec byte [bx + FSB_life]
    jz .n                           ; at life 0 it is dead
    mov si, [bx + FSB_pos + 1]      ; R = the bolt less its target
    mov di, [bx + FSB_pos + 4]
    mov cx, [bx + FSB_pos + 7]
    test byte [bx + FSB_flags], 1
    jnz .rr                         ; an enemy bolt: the player, the origin
    sub si, [FS_P + 1]              ; a player bolt: the enemy
    sub di, [FS_P + 4]
    sub cx, [FS_P + 7]
.rr:
    lea ax, [si + 127]              ; |R| < 128 on every axis, or no hit
    cmp ax, 255
    jae .n
    lea ax, [di + 127]
    cmp ax, 255
    jae .n
    mov ax, cx
    add ax, 127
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
    sub ax, [FS_pspeed]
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
    sub ax, [SC_ed]
    mov [SC_q], ax
    mov ax, [bx + FSB_vel + 2]
    sub ax, [SC_ed + 2]
    mov [SC_q + 2], ax
    mov ax, [bx + FSB_vel + 4]
    sub ax, [SC_ed + 4]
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
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jae .x
    jmp .b
.x:
    ret

; fl_bhit - rrsim bolt_hit(): [SC_R] the bolt less the target (integer
; words), [SC_q] the tick's relative displacement (8.8), AL = the target's
; hit radius (BOLT_FUSE is added here). CF = 1 hit.
fl_bhit:
    xor ah, ah
    add ax, FBOLT_FUSE
    mov [SC_hr], ax
    mov ax, [SC_R]
    mov bx, [SC_R + 2]
    mov cx, [SC_R + 4]
    call fl_maxabs
    cmp ax, 128
    jae .miss
    mov cl, 10
    sar word [SC_q], cl
    sar word [SC_q + 2], cl
    sar word [SC_q + 4], cl
    mov byte [SC_n + 1], 4
.l:
    mov ax, [SC_R]
    mov bx, [SC_R + 2]
    mov cx, [SC_R + 4]
    call fl_rlen
    cmp ax, [SC_hr]
    jb .hit
    mov ax, [SC_q]
    sub [SC_R], ax
    mov ax, [SC_q + 2]
    sub [SC_R + 2], ax
    mov ax, [SC_q + 4]
    sub [SC_R + 4], ax
    dec byte [SC_n + 1]
    jnz .l
.miss:
    clc
    ret
.hit:
    stc
    ret

; =============================================================================
; fl_reortho - rrsim reortho(), stage cyc & 15 (0..3)
; =============================================================================
fl_reortho:
    cmp al, 1
    je .n1
    cmp al, 2
    je .n2
    cmp al, 3
    jne .s0
    jmp .s3
.n1:
    mov si, FS_X
    jmp fl_norm
.n2:
    mov si, FS_Y
    jmp fl_norm
.s0:                                ; e = X.Y >> 14; X -= e Y >> 15, Y -= e X >> 15
    xor si, si
    xor di, di                      ; DI:SI = the 32-bit sum
    xor bx, bx
.d:
    mov ax, [FS_X + bx]
    imul word [FS_Y + bx]
    add si, ax
    adc di, dx
    inc bx
    inc bx
    cmp bx, 6
    jb .d
    mov ax, si
    mov dx, di
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov bp, dx                      ; e (low word of the >> 14)
    xor bx, bx
.o:
    mov ax, bp
    imul word [FS_Y + bx]
    shl ax, 1
    rcl dx, 1
    mov si, [FS_X + bx]             ; x
    mov di, [FS_Y + bx]             ; y
    sub [FS_X + bx], dx             ; X[c] = x - (e * y >> 15)
    mov ax, bp
    imul si
    shl ax, 1
    rcl dx, 1
    sub di, dx
    mov [FS_Y + bx], di             ; Y[c] = y - (e * x >> 15)
    inc bx
    inc bx
    cmp bx, 6
    jb .o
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
; fl_decide - rrsim decide(): the enemy's state machine, phase-2 ticks
; =============================================================================
fl_decide:
    mov ax, [FS_P + 1]
    mov [SC_px], ax
    mov ax, [FS_P + 4]
    mov [SC_py], ax
    mov ax, [FS_P + 7]
    mov [SC_pz], ax
    mov ax, [FS_range]
    mov [SC_r], ax
    ; T = locals_of(-P): rows X, Y, Z
    xor bx, bx
.t:
    mov ax, bx
    shl ax, 1
    add ax, bx                      ; 3 * (2c) = the row's offset
    mov di, ax
    xor cx, cx
    mov ax, [SC_px]
    neg ax
    imul word [FS_X + di]
    add cx, dx
    mov ax, [SC_py]
    neg ax
    imul word [FS_X + di + 2]
    add cx, dx
    mov ax, [SC_pz]
    neg ax
    imul word [FS_X + di + 4]
    add cx, dx
    mov [SC_T + bx], cx
    mov [SC_L + bx], cx
    inc bx
    inc bx
    cmp bx, 6
    jb .t
    mov word [SC_lead], 0
    ; the lead: the first bolt mount's flight time
    mov si, FS_estat + FSS_w
    cmp byte [si + FSW_kind], FWK_BOLT
    je .bm
    add si, FSW_SIZE
    cmp byte [si + FSW_kind], FWK_BOLT
    jne .nl
.bm:
    mov ax, [SC_r]
    cmp ax, 8000
    jae .nl
    mov cl, [si + FSW_lead]
    shr ax, cl                      ; t = r >> lead
    imul word [FS_pspeed]
    mov al, ah
    mov ah, dl                      ; (pspeed * t) >> 8
    mov [SC_lead], ax
    mov bp, ax
    imul word [FS_X + 4]
    add [SC_L], dx
    mov ax, bp
    imul word [FS_Y + 4]
    add [SC_L + 2], dx
    mov ax, bp
    imul word [FS_Z + 4]
    add [SC_L + 4], dx
.nl:
    mov si, SC_T                    ; steer at the lead when the primary
    cmp byte [FS_estat + FSS_w + FSW_kind], FWK_BOLT ; is a bolt
    jne .lt
    mov si, SC_L
.lt:
    mov ax, [si]
    mov [SC_lx], ax
    mov ax, [si + 2]
    mov [SC_ly], ax
    mov ax, [si + 4]
    mov [SC_lz], ax
    ; nosed = pz > 0 and max(|px|, |py|) < pz >> 3
    mov byte [SC_nosed], 0
    mov cx, [SC_pz]
    or cx, cx
    jle .nn
    mov ax, [SC_px]
    mov bx, [SC_py]
    push cx
    xor cx, cx
    call fl_maxabs
    pop cx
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
    mov al, [SC_ai]
    cmp al, FAI_APPROACH
    jne .x1
    jmp fd_approach
.x1:
    cmp al, FAI_ATTACK
    jne .x2
    jmp fd_attack
.x2:
    cmp al, FAI_BREAK
    jne .x3
    jmp fd_break
.x3:
    cmp al, FAI_CIRCLE
    jne .x4
    jmp fd_circle
.x4:
    cmp al, FAI_EVADE
    jne .x5
    jmp fd_evade
.x5:
    jmp fd_flee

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
    call .one
    mov [FS_tyaw], al
    mov ax, bx
    call .one
    mov [FS_tpitch], al
    or cx, cx
    jg .x
    or al, [FS_tyaw]
    jnz .x
    mov byte [FS_tyaw], 1
.x:
    ret
.one:                               ; AX against +-DX -> AL = 1, -1, 0
    cmp ax, dx
    jg .p
    push dx
    neg dx
    cmp ax, dx
    pop dx
    jl .m
    xor al, al
    ret
.p:
    mov al, 1
    ret
.m:
    mov al, -1
    ret

fd_fire:                            ; ev |= enemy_try_fire()
    call fl_efire
    or [SC_ev], ax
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
    call fd_fire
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
    call fd_fire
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
    call fd_fire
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
; fl_efire - rrsim enemy_try_fire(): T, L, lead in scratch -> AX = events
; =============================================================================
fl_efire:
    mov byte [SC_n], 0
.l:
    mov al, [SC_n]
    mov ah, FSW_SIZE
    mul ah
    add ax, FS_estat + FSS_w
    mov si, ax
    mov al, [si + FSW_kind]
    cmp al, FWK_NONE
    je .nx
    mov bl, [SC_n]
    xor bh, bh
    cmp byte [FS_ecool + bx], 0
    jne .nx
    mov cl, [si + FSW_energy]
    xor ch, ch
    cmp [FS_eenergy], cx
    jb .nx
    mov ah, [si + FSW_range]
    mov dl, al
    xor al, al
    shr ax, 1                       ; range * 128
    cmp [SC_r], ax
    jae .nx
    cmp dl, FWK_BOLT
    je .bolt
    jmp .beam
.nx:
    inc byte [SC_n]
    cmp byte [SC_n], 2
    jb .l
    xor ax, ax
    ret
.bolt:
    mov cx, [SC_L + 4]              ; L.z > 0 and max(|Lx|, |Ly|) < Lz >> tol
    or cx, cx
    jle .nx
    push cx
    mov ax, [SC_L]
    mov bx, [SC_L + 2]
    xor cx, cx
    call fl_maxabs
    pop bx
    mov cl, [FS_prof + FSP_fire_tol]
    sar bx, cl
    cmp ax, bx
    jae .nx
    mov ax, [FS_P + 1]              ; A = (-Px, -Py, lead - Pz)
    neg ax
    mov [SC_A], ax
    mov bx, [FS_P + 4]
    neg bx
    mov [SC_A + 2], bx
    mov cx, [SC_lead]
    sub cx, [FS_P + 7]
    mov [SC_A + 4], cx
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
    mov bp, ax                      ; q
    xor di, di
.v:
    mov ax, [SC_A + di]             ; vel = (A * q) SAR 6
    mov cx, ax
    imul bp
    or bp, bp
    jns .v1
    add dx, cx                      ; (q read unsigned)
.v1:
    mov cl, 6
    shr ax, cl
    mov bx, dx
    mov cl, 10
    shl bx, cl
    or ax, bx
    mov [SC_vel + di], ax
    inc di
    inc di
    cmp di, 6
    jb .v
    mov word [SC_spos], FS_P
    mov al, 1
    call fl_spawn
    jc .nx
    mov bl, [SC_n]
    xor bh, bh
    mov al, [si + FSW_cool]
    mov [FS_ecool + bx], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_eenergy], ax
    mov ax, FEV_E_BOLT
    ret
.beam:
    push si
    mov ax, [SC_T]
    mov bx, [SC_T + 2]
    xor cx, cx
    call fl_rlen
    mov bx, [SC_T + 4]
    mov cl, [FS_pstat + FSS_hit_radius]
    call fl_beam
    pop si
    jnc .nx
    mov bl, [SC_n]
    xor bh, bh
    mov al, [si + FSW_cool]
    mov [FS_ecool + bx], al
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
    mov byte [es:RRSC_FLAGS], RRSF_EXT
    inc word [es:RRSC_SEQ]
    mov word [es:RRSC_LIGHT], FL_LIGHT0
    mov word [es:RRSC_LIGHT + 2], FL_LIGHT1
    mov word [es:RRSC_LIGHT + 4], FL_LIGHT2
    mov word [es:RRSC_BD + RRSB_KIND], RRBD_NONE   ; and no blobs
    mov byte [es:RRSC_NDUST], 0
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
    ; --- the lines: the crosshair, then the live bolts ----------------------
.lines:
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
    call fl_proj
    jc .bn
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
.ld:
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
fl_pairs:                           ; rrsim PAIRS: (phase, +1), (phase, -1)
    db 1, 2, 2, 1                   ; pitch: (y, z), (z, y)
    db 0, 2, 2, 0                   ; yaw:   (x, z), (z, x)
    db 0, 1, 1, 0                   ; roll:  (x, y), (y, x)

; --- bss ---------------------------------------------------------------------
fl_crct     equ rr_image_end + 0    ; 256 words: the CRC table
fl_sp       equ rr_image_end + 512  ; db player, db enemy (fl_setup)
fl_sseed    equ rr_image_end + 514
    RR_MODULE_END 516
