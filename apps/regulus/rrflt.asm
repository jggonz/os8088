; =============================================================================
; os8088 - apps/regulus/rrflt.asm - REGULUS RUN, module FLT (slot W1)
;
; The flight and combat simulation (docs/plans/completed/REGULUS-COMBAT-PLAN.md 6) and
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
;           space, the live bolts as short lines, the crosshair, the beams
;           (a lock to the ship, a miss along its true aim); RRSF_EXT set
;           and RRSC_SEQ bumped. RR_SIMVER 7 (rrsim.py frame_publish): the
;           marks (missiles, flares), the flash, the RRSX block's ammunition,
;           lock, events and COMMs for the cockpit
;   INIT    the scenario of RRST_SCEN set up as the flight it is (12.8.1):
;           none asked, the EMPTY flight (rrsim new_empty: no enemy, no fight);
;           a Skirmish exactly as rrsim's new_state(); RRSNF_SYS
;           new_system(): no enemy, the station ahead (RR_SIMVER 8). Under
;           RRDF_RESUME (a RETURN DOOR, REGULUS-SPEC 7.4) nothing: the
;           flight in STATE goes on where the bracket left it
;
; RR_SIMVER 10 (REGULUS-SPEC 12.10): the AREA THINGS at the block's end - a
; kill leaves a debris FIELD (fl_field: two loot draws), turned, moved, aged
; and measured by the tick (fl_things), cleared by a jump; FRAME draws the
; explosion (the hull white, fragment lines, a fireball mark), the field
; (shards and a glint) and the player's death burst (fl_fthings), and the
; RRSA record.
; RR_SIMVER 9 (REGULUS-SPEC 12.9): the player's speed stops at 0 on the way
; through, and the hold that stopped it is spent until its key is let go
; (FS_thold, stage 4).
; RR_SIMVER 8 (REGULUS-SPEC 12.8): W in the block, turned by the tick and
; re-squared by it; NO-ENEMY FLIGHT (FSF_ENEMY clear: every enemy stage
; skipped); the LOCAL OBJECT (FS_lkind, FS_L: turned, moved, measured,
; bumped, and FRAME's object 1 with the arbiter); the enemy set up only by
; fl_tspawn, from the NAV block's spawn record; the checkpoint over both
; blocks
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
    dw fs_pship0, fs_eship0         ; RRFLT_PRESETS (REGULUS-SPEC 3.2): SHL
%if ($ - $$) != RRFLT_PRESETS + 4   ; reads the presets here, out of our image
 %error "rrflt: the presets' offsets are not at RRFLT_PRESETS"
%endif

%include "rrsim.inc"                ; GENERATED: the block's map, the presets

%if FSIM_SIZE > RRST_NAV || FSIM_NAV != RRST_NAV || FSIM_NAV + FSIM_NVB > RRST_SIMMAX || FSIM_START != RRST_SIMMAX
 %error "rrsim's state block outgrew RRST_NAV, or the NAV block its room"
%endif
FL_CKLEN    equ FSIM_SIZE + FSIM_NVB    ; the checkpoint's bytes: both blocks

%define G(x) (rr_ctx + RRC_GEOM + (x))
FL_VER      equ 0x0100 | FSIM_VER   ; high byte ours, low byte RR_SIMVER
FL_RESTART  equ 109                 ; ticks from a result to the next fight
FL_CKCHUNK  equ 16                  ; checkpoint CRC bytes a tick
FL_LIGHT0   equ -7318               ; rrrender DEFAULT_LIGHT: up, left,
FL_LIGHT1   equ -12197              ; behind the viewer (view space, y down)
FL_LIGHT2   equ -8131
FL_INKX     equ 0 * 8 + 7           ; the crosshair: hull, shade 7 (white)
; A LINE is drawn in its ink's DOT colour (tools/rrtables.py DOT_*), and on
; CGA red's is colour 2 - the wings' magenta - so a shot takes an ink whose
; dot is WHITE on CGA and lit on Hercules, and keeps a hue of its own on VGA:
FL_INKPB    equ 10 * 8 + 0          ; the player's bolts and beam: beam (cyan)
FL_INKDOT   equ 10 * 8 + 1          ; the guns' tracers: beam, shade 1 (rrsim
                                    ; INK_DOT: CYAN on CGA too, 12.7.10.3)
FL_INKEB    equ 4 * 8 + 0           ; the enemy's: glow (orange)
FL_GUNX     equ 24                  ; a drawn player bolt's mount: half-metres
FL_GUNY     equ 16                  ; to a side, and below the eye
FL_NDUST    equ 16                  ; star dust particles asked of R3D...
FL_NDUST12  equ 12                  ; ...under RRO_DUST (REGULUS-SPEC 5.3)
FL_TURNU    equ 10430               ; one radian in 1/65536 turn: a turn by
                                    ; shift k is FL_TURNU >> k of them
FL_DMUL     equ 163                 ; FL_TURNU / 64: s = rate x FL_DMUL >> (k + 3)
FL_DLAGSH   equ 6                   ; a dust lag past the band: 1/64 of the excess back
                                    ; (12.5.1.1, rrsim DMUL, DLAG_SH)
FL_XH       equ 8                   ; the crosshair's half length, pixels
; RR_SIMVER 7 (rrsim.py frame_publish is the rule): the flash, the marks, the
; missed enemy beam's far end, and a flare's ink
FL_FLASHN   equ 2                   ; frames a hit flashes
; RR_SIMVER 28 (rrsim frame_dots): the guns' tracer dots and a burst's spray
FL_DOTN     equ 4                   ; dots live at most, a slot each
FL_DOTT     equ 8                   ; ticks a dot lives
FL_BURSTT   equ 4                   ; ticks a burst's spray shows
FL_INKEDOT  equ 3 * 8 + 3           ; the ENEMY'S tracers (12.7.10.4, rrsim
                                    ; INK_EDOT)
FL_BEAMFAR  equ 4096                ; hu a missed enemy beam is drawn, or...
FL_ZN       equ 16                  ; ...to the plane z = 16, coming at you
FL_INKFL    equ 8 * 8 + 7           ; a flare: sun, shade 7
FL_MKLINES  equ 0                   ; 1: missiles and flares ALSO as lines,
                                    ; until R3D draws RRSC_MARK (then 0)
FL_ARBBD    equ 1                   ; rrsim ARB_BD, ARB_LOCAL: which of the
FL_ARBLOC   equ 2                   ; two the arbiter drew last

; --- scratch: STATE from RRST_PRIV (DS-relative inside the tick) -------------
%assign SCN RRST_PRIV
%macro SCV 2
%1 equ SCN
 %assign SCN SCN + (%2)
%endmacro
SCV SC_inp, 2                       ; the tick's input word, masked
SCV SC_ev, 2                        ; the tick's events
SCV SC_dbit, 1                      ; 1 << (cyc & 7)
SCV SC_full, 1                      ; the tick's slot memo (rrsim SLOTS_FULL,
                                    ; a cost rule): bit 0 no free slot, bit
                                    ; 1 none a missile or flare may take -
                                    ; cleared with SC_dbit, one word store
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
SCV SC_ev2, 2                       ; the tick's second event word (EV2_*)
SCV SC_pierce, 1                    ; the hit's PIERCE (RR_SIMVER 23, 19.2.1)
SCV SC_split, 1                     ; ...and its SPLIT (RR_SIMVER 27): the
                                    ; two set before each fl_dmgp / fl_dmge,
                                    ; one word (the record's FSW_pierce,
                                    ; FSW_split)
SCV SC_vw, 2                        ; FRAME: the view, from the geometry
SCV SC_vh, 2
SCV SC_fx, 2
SCV SC_fy, 2
SCV SC_ckpos, 2                     ; the checkpoint: the next byte of the
SCV SC_ckcrc, 2                     ; copy, 0FFFFh when none is running;
SCV SC_cktick, 2                    ; the CRC so far; the tick it is of;
SCV SC_ckbuf, RRST_SIMMAX           ; the copy of the two blocks (the
                                    ; sim's, then the NAV block's), or a
                                    ; recording's start state, parked
SCV SC_nl, 2                        ; FRAME: lines written
SCV SC_x0, 2
SCV SC_y0, 2
SCV SC_zero, 10                     ; the origin: a player bolt's position
SCV SC_ppos, 10                     ; (RR_SIMVER 30) a PAIR's second missile's
SCV SC_burn, 1                      ; (RR_SIMVER 31) COURSER burns this tick
SCV SC_dch, 1                       ; ...a flare's decoy chance (FETCH)
SCV SC_jam, 1                       ; ...decide's jammer: 1 inside, 2 it turns,
                                    ; 4 TAILED (RR_SIMVER 77, 26.18), 8 a SLOW
                                    ; HEAVY (RR_SIMVER 80, 26.19)
SCV SC_ecls, 1                      ; the spawn's class (fl_etfit, RR_SIMVER 36)
SCV SC_firm, 1                      ; (RR_SIMVER 61, 26.3) decide: 0FFh PRESSED
SCV SC_park, 1                      ; ...past its resolve; the park answer, PM_*
; COSMETIC, outside the block and its CRC: what the ticks since the last
; FRAME did, for the dust and the beam lines (REGULUS-SPEC 12.4)
SCV SC_dmov, 2                      ; the sum of pspeed (saturating)
SCV SC_dpitch, 2                    ; turned, 1/65536 turn: nose up +
SCV SC_dyaw, 2                      ; nose right +
SCV SC_droll, 2                     ; right wing down +
; COSMETIC (REGULUS-SPEC 12.5.1.1): the dust's turn is what is OWED
SCV SC_dlag, 6                      ; by axis: published - paid, 1/65536 turn
%if SC_dlag != SC_droll + 2
 %error "SC_dlag follows SC_droll (t_regulus_dturn reads SC_dpitch there)"
%endif
%if SC_dyaw != SC_dpitch + 2 || SC_droll != SC_dpitch + 4
 %error "the dust's accumulators are pitch, yaw, roll by axis (fl_sim .dust)"
%endif
SCV SC_fev, 2                       ; every tick's events, ORed
SCV SC_tx, 2                        ; FRAME: a beam's far end, view pixels
SCV SC_ty, 2
; COSMETIC: the AREA's backdrops (REGULUS-SPEC 12.6, rrsim AREAS). The
; orientation they are placed by is the BLOCK's W (RR_SIMVER 8: WX, WY, WZ,
; turned and re-squared by the tick); FRAME reads it as SC_W
SC_W equ FS_WX
SCV SC_area, FA_SIZE                ; the fight's area, copied at setup
SCV SC_neb, FA_NBLOB * 5            ; ...and the nebula template
SCV SC_dv, 6                        ; an item's direction (fl_avec)
SCV SC_db, 6                        ; ...the best one's
SCV SC_bz, 2                        ; ...its z
SCV SC_bi, 2                        ; ...its item
SCV SC_lt, 4                        ; the light axis as an item's triple
SCV SC_uv, 36                       ; a nebula's U and V SAR 4, 5, 6
SCV SC_lr, 18                       ; the local object's axes turned by its
                                    ; facing (fl_lrows, RR_SIMVER 19)
; COSMETIC (RR_SIMVER 7, rrsim frame_publish): what FRAME remembers
SCV SC_fev2, 2                      ; every tick's EV2_*, ORed
SCV SC_ex, 2                        ; FRAME: the enemy on the view
SCV SC_ey, 2
SCV SC_epj, 2                       ; ...1: it projects
SCV SC_F, 6                         ; a missed enemy beam's far point
SCV SC_cdx, 2                       ; ...the clip: the step to it
SCV SC_cdy, 2
SC_tdx      equ SC_cdx              ; the tracers' streak (fl_fdots, after the
SC_tdy      equ SC_cdy              ; enemy beam's clip is done with these)
SC_toy      equ SC_bn               ; a dot's origin's y, and its
SC_tink     equ SC_bd               ; ink - the clip's fraction, done with too
SCV SC_bn, 2                        ; ...the nearest edge's fraction n / d
SCV SC_bd, 2
SCV SC_mk, 8                        ; a mark's head and tail
SCV SC_eflash, 1                    ; frames left: the enemy's flash
SCV SC_pflash, 1                    ; ...the player's
SCV SC_aip, 1                       ; the AI state the last FRAME saw
SCV SC_calm, 1                      ; ...2: a PEACEFUL leave (rrsim frame_comm)
SCV SC_psh, 1                       ; ...the player's shields up (1)
SCV SC_esh, 1                       ; ...the enemy's
SCV SC_comm, 1                      ; the last COMM, and its serial
SCV SC_commn, 1
SCV SC_dots, 8                       ; (RR_SIMVER 28) FL_DOTN dots: db age (0FFh
                                    ; none), db bit 0 its side, bit 1 a hit
SCV SC_dnext, 1                     ; ...the next dot's slot
SCV SC_dside, 1                     ; ...its side
SCV SC_burst, 1                     ; a burst's age (0FFh none)
SCV SC_bhit, 1                      ; ...2: it hit
SCV SC_dex, 2                       ; FRAME: the enemy on the view, for the
SCV SC_dey, 2                       ; dots (SC_dep 1)
SCV SC_dep, 1
SCV SC_dtick, 2                     ; the tick of the last packet
SCV SC_arb, 1                       ; the arbiter's last choice (rrsim
                                    ; frame_objects: ARB_*)
; COSMETIC (RR_SIMVER 10, rrsim frame_things): the explosions and fields
SCV SC_pdt, 2                       ; the tick a FRAME saw the player's death
SCV SC_pdie, 1                      ; this FRAME: its burst plays
SCV SC_fxdir, 48                    ; rrsim FX_DIR (s.6), copied at setup
SCV SC_fdsh, 16                     ; ...and FD_SHARD
SCV SC_fc, 6                        ; a burst's or a field's centre
SCV SC_fa, 2                        ; ...its age; a field's radius
SCV SC_fsd, 2                       ; ...its seed
SCV SC_fkk, 2                       ; ...the tail's factor; a field's tick
SCV SC_fi, 2                        ; ...the piece
SCV SC_fink, 2                      ; ...the ink
SCV SC_fhx, 2                       ; ...a fragment's head on the view
SCV SC_fhy, 2
SCV SC_fcx, 2                       ; ...the centre on the view (fx_scale)
SCV SC_fcy, 2
SCV SC_fkx, 2                       ; ...the scale: (fx << 6) / z, (fy << 6) / z
SCV SC_fky, 2
SCV SC_fux, 2                       ; ...a direction scaled: d.x kx, d.y ky
SCV SC_fuy, 2
SCV SC_fwy, 12                      ; a field's roll (RR_ABI 20): the WY and
SCV SC_frl, 1                       ; the centre (SC_fc) it was made from,
SCV SC_fd, 2                        ; and it; D = trange + c.z (rrsim fd_roll)
; COSMETIC (RR_ABI 79, A4: rrsim frame_util, frame_dots, frame_publish)
SCV SC_vside, 1                     ; a HEAT beam's one line: its corner
SCV SC_tprev, 1                     ; THISTLE's utim the last FRAME saw
SCV SC_uprev, 2                     ; each utility slot's utim, the same
SCV SC_jc, 1                        ; the jammed runner's choice (RRUN_*)
SCV SC_unote, 1                     ; the utility NOTE held, and the frames
SCV SC_unoten, 1                    ; left to hold it
; COSMETIC (RR_SIMVER 85, rrsim frame_nova: CORONA's NOVA, its burst)
SCV SC_npc, 2                       ; each mount's pcool the last FRAME saw
SCV SC_ndt, 2                       ; the tick a NOVA was seen (its seed)
SCV SC_nvf, 1                       ; this FRAME saw one: no beam lines
%if FTH_N != 2
 %error "rrflt: the pod contact (fl_frame) reads things 0 and 1"
%endif
%if FTH_N != RRSA_MAX
 %error "rrsim's thing table and SCENE's RRSA record disagree"
%endif
; (FLT's scratch end is where STATE ends: tools/rrbudget.py derives STATE's
; KB from these SCV lines, RR_ABI 53, REGULUS-SPEC 2.1 - no line to keep)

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
    xor bx, bx                      ; CRC-16/CCITT-FALSE, a table of 256
.t:                                 ; (BX = 2 x the entry)
    mov ax, bx
    shr ax, 1
    xchg al, ah
    mov cx, 8
.b:
    shl ax, 1
    jnc .nc
    xor ax, 0x1021
.nc:
    loop .b
    mov [fl_crct + bx], ax
    inc bx
    inc bx
    cmp bh, 2
    jb .t
    mov es, [rr_ctx + RRC_SDS]      ; A RETURN DOOR (REGULUS-SPEC 7.4): the
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_RESUME ; flight goes on - the
    jnz fl_ok                       ; blocks, the ring, the checkpoint and the
                                    ; scratch in STATE are as the bracket left
                                    ; them; only our image was copied afresh
    mov es, [rr_ctx + RRC_STATE]
    xor ax, ax
    mov [es:RRST_FIGHTS], ax
    mov [es:RRST_SETUPS], ax
    mov [es:RRST_CKN], ax
    mov dx, 1                       ; no scenario: the EMPTY flight (12.8.1),
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET    ; seed 1
    jz .d
    mov ax, [es:RRST_SCEN + RRSN_PLAYER]
    mov dx, [es:RRST_SCEN + RRSN_SEED]
    cmp al, FS_NPSHIP               ; (a CLASS, RR_ABI 38: rrship's six)
    jb .p
    xor al, al
.p:
    mov bl, ah                      ; (RR_SIMVER 42: RRSN_ENEMY's bits 5-7
    and bl, 1Fh                     ; a LIVERY, 11.6.3; the row below them)
    cmp bl, FS_NSHIP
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
%ifndef FL_SHIPKEEP                 ; (-DFL_SHIPKEEP=0: FAST BACKDROPS without
FL_SHIPKEEP equ RRSF_SHIP           ; the kept ships - the bench's A/B)
%endif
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
    cmp byte [es:RR_OPT_OFF + RRO_FACET], 0 ; the nebula's fewer sides, and
    je .g                           ; THE SHIPS KEPT (REGULUS-SPEC 11.3.6: the
    or al, RRSF_FACET | FL_SHIPKEEP ; experiment rides the FAST BACKDROPS
.g:                                 ; option until it has one of its own)
    mov [..@fl_oflg], al
    or ah, ah
    mov al, FL_NDUST
    jz .d
    mov al, FL_NDUST12
.d:
    mov [..@fl_ondu], al
    ret

; fl_setup - THE FLIGHT AS WHAT IT IS (REGULUS-SPEC 12.8.1), by the
; scenario's kind: with no scenario (RRSNF_SET clear: the door's INIT) the
; EMPTY flight, rrsim new_empty(player AL, seed DX) - no enemy, nothing
; ahead, no fight; a SKIRMISH (SET) new_state(player AL, enemy AH, seed DX) -
; its enemy through the spawn path, a fight begun (fl_tspawn); a SYSTEM
; (SET | SYS) new_system(player AL, seed DX) - no enemy, the local object
; ARRIVE_HU ahead (RR_SIMVER 8). DS = this module, ES = STATE. Also resets
; the recorder ring (its head's enemy 0FFh unless a Skirmish: 17.14) and the
; restart count, and counts a flight set up (RRST_SETUPS).
fl_setup:
    mov [fl_sp], ax
    mov [fl_sseed], dx
    cld
    xor di, di                      ; rrsim _new_player: the block zeroed...
    mov cx, FSIM_SIZE / 2
    xor ax, ax
    rep stosw
%if FSIM_SIZE & 1
    stosb
%endif
    mov di, SC_zero                 ; the origin fl_zero points a spawn at:
    mov cl, 4                       ; nothing else writes it, so its nine
    rep stosw                       ; bytes are zeroed here, once a setup
    stosb                           ; (CX is 0 after the rep above)
    mov [es:FS_seed], dx            ; (DX still the seed)
    mov al, [fl_sp]
    mov ah, FSS_SIZE
    mul ah
    add ax, fs_pship0
    mov si, ax
    mov di, FS_pstat
    mov cx, FSS_SIZE
    rep movsb
    call fl_pstart
    mov bl, [fl_sp]                 ; (RR_SIMVER 31) the class's stock
    xor bh, bh                      ; utilities' tick kinds
    mov al, [fs_putil + bx]
    mov [es:FS_putil], al
    call fl_shipin                  ; a CONTINUE: the saved ship (18.22)
    mov ax, 16384                   ; ...W the identity (in the block since
    mov [es:FS_WX], ax              ; RR_SIMVER 8)
    mov [es:FS_WY + 2], ax
    mov [es:FS_WZ + 4], ax
    mov al, [es:RRST_SCEN + RRSN_FLAGS]
    and al, RRSNF_SET | RRSNF_SYS
    cmp al, RRSNF_SET
    je .sk                          ; a SKIRMISH: its enemy
    mov byte [fl_sp + 1], 0FFh      ; no Skirmish: no enemy ship (the ring's
    or al, al                       ; head, 17.14)
    jz .sk                          ; EMPTY: the NAV block zeroed, no spawn
    mov byte [es:FS_flags], FSF_SYS ; rrsim new_system: the NAV block is
    mov word [es:FS_lkind], FK_STATION | FMDL_STATION << 8  ; NAV's, untouched;
    mov ax, [fs_lbump + 2 * FK_STATION] ; the station (and its model)
    mov [es:FS_lbump], ax           ; ARRIVE_HU dead ahead
    mov word [es:FS_L + 7], FARRIVE_HU
    xor ax, ax
    xor bx, bx
    mov cx, FARRIVE_HU
    call fl_rlen
    mov [es:FS_lrange], ax
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SKIRM
    jnz .sks                        ; (RR_SIMVER 60, 18.26.5) SETUP's
    jmp .ar0                        ; SKIRMISH in a system: its enemy as a
.sks:                               ; Skirmish's (the NAV block NAV's: P
    or byte [es:FS_flags], FSF_SKIRM    ; and HERE), its end FROZEN
    mov al, [es:RRST_SCEN + RRSN_AREA]  ; (RR_ABI 170, 26.11) SETUP's TIER:
    and al, 0FFh << RRSNA_TSH & 0FFh    ; the spawn record's byte 3 bits 5-7
    mov [es:FSIM_NAV + FSIM_SPAWN + 3], al  ; (faction 0; a livery ORs in)
    mov al, [es:RRST_SCEN + RRSN_ENEMY]
    mov [fl_sp + 1], al
    jmp short .sk1
.sk:                                ; a Skirmish: the NAV block zeroed, then
    mov di, FSIM_NAV                ; the enemy through the SPAWN PATH - a
    xor ax, ax                      ; spawn record of SETUP's choices and
    mov cx, FSIM_NVB / 2            ; draw 0, taken at once (as the tick
    rep stosw                       ; takes NAV's at an interception)
%if FSIM_NVB & 1
    stosb
%endif
.sk1:
    cmp byte [fl_sp + 1], 0FFh      ; (EMPTY: the block zeroed, nobody there)
    je .ar0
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
    mov [es:FSIM_NAV + FSIM_SPAWN + 4], ax  ; x = (d - 128) * 12
    mov ax, bx
    and ax, 15
    sub ax, 8
    mov cx, 40
    imul cx
    mov [es:FSIM_NAV + FSIM_SPAWN + 6], ax  ; y = ((d & 15) - 8) * 40
    mov word [es:FSIM_NAV + FSIM_SPAWN + 8], 4000
    mov al, [fl_sp + 1]
    and al, 1Fh                     ; (the row; bits 5-7 its livery)
    mov ah, FSS_SIZE                ; the enemy preset's AI profile
    mul ah
    mov si, ax
    mov ah, [fs_eship0 + FSS_profile + si]
    mov al, 1                       ; db 1 pending, db ship, db profile
    mov [es:FSIM_NAV + FSIM_SPAWN], al
    mov al, [fl_sp + 1]
    mov dl, al                      ; A LIVERY (RR_SIMVER 42, 11.6.3): the
    mov cl, 5                       ; ship byte's FSPAWN_LIV and the livery
    shr dl, cl                      ; as the faction (rrsim new_state's
    jz .nl                          ; 'row@livery')
    and al, 1Fh
    or al, FSPAWN_LIV
    or [es:FSIM_NAV + FSIM_SPAWN + 3], dl   ; (over the tier, RR_ABI 170)
.nl:
    mov [es:FSIM_NAV + FSIM_SPAWN + 1], ax
    mov byte [es:FSIM_NAV + FSIM_SPAWN + FSPAWN_PILOT], FPILOT_SKIRMISH
    push ds
    push es
    push ds
    push es
    pop ds                          ; (fl_spawn: DS = STATE, ES = ours)
    pop es
    call fl_tspawn
    pop es
    pop ds
    test byte [es:FS_flags], FSF_SKIRM
    jz .ar0
    mov byte [fl_sp + 1], 0FFh      ; (a SYSTEM flight's ring head: 17.14)
.ar0:
    ; the area (COSMETIC, outside the block: REGULUS-SPEC 12.6): the
    ; scenario's area and the nebula template copied into the scratch
    ; FRAME reads
    mov al, FA_DEFAULT
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET
    jz .ar
    mov al, [es:RRST_SCEN + RRSN_AREA]
    and al, (1 << RRSNA_TSH) - 1    ; (bits 5-7 the skirmish's tier: 26.11)
    cmp al, FA_N
    jb .ar
    mov al, FA_DEFAULT
.ar:
    mov ah, FA_SIZE
    mul ah
    add ax, fa_tab
    mov si, ax
    mov di, SC_area
    mov cx, FA_SIZE                 ; (SC_neb follows SC_area)
    rep movsb
    mov si, fa_neb
    mov cl, FA_NBLOB * 5
    rep movsb
    ; the cosmetic scratch, by RUNS of stosw (DI walks them; CX is 0 after
    ; each rep, so a count is a byte)
    xor ax, ax
    mov [es:RRST_RESTART], al
    dec ax
    mov [es:SC_ckpos], ax           ; 0FFFFh: no checkpoint CRC running
    inc ax
    mov di, SC_dmov                 ; SC_dmov, SC_dpitch, SC_dyaw, SC_droll
    mov cl, 4
    rep stosw
    mov [es:SC_fev], ax
    mov [es:SC_fev2], ax
    mov di, SC_eflash
    stosw                           ; SC_eflash, SC_pflash
    mov ax, FAI_APPROACH
    stosw                           ; SC_aip (and SC_calm: no peaceful leave)
    mov ax, 0101h
    stosw                           ; SC_psh, SC_esh: shields up
    xor ax, ax
    stosw                           ; SC_comm, SC_commn
    mov al, 0FFh
    mov cl, FL_DOTN
    rep stosw                       ; (RR_SIMVER 28) no dots: dw 0FFh a slot
    xor ax, ax
    stosw                           ; SC_dnext, SC_dside
    mov al, 0FFh
    stosw                           ; SC_burst 0FFh (none), SC_bhit 0
    xor ax, ax
    mov di, SC_dtick
    stosw                           ; SC_dtick
    stosb                           ; SC_arb
    stosw                           ; SC_pdt (RR_SIMVER 10): no death seen
    inc di                          ; (SC_pdie is FRAME's)
    mov si, fx_dir                  ; FX_DIR and FD_SHARD where FRAME reads
    mov cl, 48 + 16                 ; them (SC_fdsh follows SC_fxdir)
    rep movsb
    mov di, SC_vside                ; (A4) SC_vside, SC_tprev; SC_uprev;
    stosw                           ; SC_jc, SC_unote; SC_unoten
    stosw
    stosw
    stosb
    stosw                           ; (RR_SIMVER 85) SC_npc 0 each, SC_ndt
                                    ; EXPL_T ticks back: no burst
    mov ax, -FEXPL_T
    stosw
    xor ax, ax                      ; (the ring's header below: AX 0)
%if SC_npc != SC_unoten + 1 || SC_ndt != SC_npc + 2
 %error "the NOVA's FRAME words: the setup writes them after A4's"
%endif
%if SC_tprev != SC_vside + 1 || SC_uprev != SC_tprev + 1 || SC_jc != SC_uprev + 2 || SC_unote != SC_jc + 1 || SC_unoten != SC_unote + 1
 %error "A4's FRAME words: the setup clears them as one run"
%endif
%if FL_DOTN != 4 || SC_dside != SC_dnext + 1 || SC_bhit != SC_burst + 1
 %error "the dots' setup writes four slots and two pairs"
%endif
%if SC_dpitch != SC_dmov + 2 || SC_pflash != SC_eflash + 1 || SC_aip != SC_eflash + 2 || SC_calm != SC_aip + 1 || SC_psh != SC_aip + 2 || SC_esh != SC_psh + 1 || SC_comm != SC_psh + 2 || SC_commn != SC_comm + 1 || SC_dots != SC_comm + 2 || SC_dnext != SC_dots + 8 || SC_burst != SC_dnext + 2
 %error "the setup's stosw run: SC_eflash .. SC_bhit are not in that order"
%endif
%if SC_arb != SC_dtick + 2 || SC_pdt != SC_arb + 1 || SC_pdie != SC_pdt + 2 || SC_fxdir != SC_pdie + 1 || SC_fdsh != SC_fxdir + 48
 %error "the setup's stosw run: SC_dtick .. SC_fdsh are not in that order"
%endif
%if FA_NBLOB * 5 > 255 || SC_neb != SC_area + FA_SIZE || RRSR_DATA / 2 > 255
 %error "the setup's byte counts"
%endif
    mov word [es:SC_fwy], 8000h     ; (no WY is (-32768, ...): the roll made)
    inc word [es:RRST_SETUPS]       ; a FLIGHT set up (12.8.1: a fight begun
                                    ; is a spawn's, fl_tspawn)
    mov di, RRST_REC
    mov cl, RRSR_DATA / 2           ; (AX is 0, CX is 0)
    rep stosw
    mov ax, [fl_sp]
    mov [es:RRST_REC + RRSR_PLAYER], ax
    mov ax, [fl_sseed]
    mov [es:RRST_REC + RRSR_SEED], ax
fl_snap:                            ; the segment's START STATE: the blocks as
    push ds                         ; they are now (REGULUS-SPEC 12.3, 15.4,
    push es                         ; 17.14: STATE[0 .. 512)). ES = STATE
    pop ds
    xor si, si
    mov di, RRST_RSTART
    mov cx, FSIM_START / 2
    cld
    rep movsw
    pop ds
    ret

; fl_pstart - the player's start values from the stat block: half its top
; speed, the shield, hull and energy full, the racks and the flares (ES =
; STATE). Clobbers AX
fl_pstart:
    mov ax, [es:FS_pstat + FSS_speed_max]
    sar ax, 1
    mov [es:FS_pspeed], ax
    mov ax, [es:FS_pstat + FSS_shield_max]
    mov [es:FS_pshield], ax
    mov ax, [es:FS_pstat + FSS_hull_max]
    mov [es:FS_phull], ax
    mov ax, [es:FS_pstat + FSS_energy_max]
    mov [es:FS_penergy], ax
    mov al, [es:FS_pstat + FSS_w + FSW_ammo]    ; rounds by mount; flares
    mov ah, [es:FS_pstat + FSS_w + FSW_SIZE + FSW_ammo]
    mov [es:FS_pammo], ax
    mov al, [es:FS_pstat + FSS_flares]
    mov [es:FS_pflare], al
    ret

; fl_shipin - fl_setup's fresh ship (ES = STATE) and a CONTINUE's scenario
; (RRSNF_SYS | RUN | CONT): the RUN block's SHIP RECORD applied (18.22;
; rrgal.ship_derive, then ship_apply) - only a SET record of this flight's
; class: THE DERIVED SHIP first (STN's rd_derive, far-called - 12.7.13.1:
; its weapons, upgrades, parts and the hold's load - RR_ABI 72) with its
; start values, then each
; value the least of the saved and the derived ship's (the file is
; hostile), the hull at least 1. Clobbers AX BX CX DX SI DI
fl_shipin:
    mov al, [es:RRST_SCEN + RRSN_FLAGS]
    test al, RRSNF_SKIRM            ; (18.26.5.1) QUICK SKIRMISH's PLAYER
    jnz .sk                         ; TIER: SHL's record in its zeroed block
    not al
    test al, RRSNF_SYS | RRSNF_RUN | RRSNF_CONT
    jnz .x
.sk:
    cmp byte [es:RRST_RUN + RRRN_SHIP + RRSH_SET], 1
    jne .x
    mov al, [es:RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    cmp al, [fl_sp]
    jne .x
    push bp
    mov di, FS_pstat
    call far [rr_ctx + RRC_LSTN]    ; STN's rd_derive (12.7.13.1: DS = FLT)
    pop bp
    push ax
    call fl_pstart
    pop ax
    push ds
    push es
    pop ds                          ; DS = STATE to the end
    mov [FS_putil], al              ; (the record's utilities: RR_ABI 72)
    mov ax, [RRST_RUN + RRRN_SHIP + RRSH_HULL]
    or ax, ax
    jnz .h
    inc ax
.h:
    mov bx, FS_phull
    call fl_min
    mov ax, [RRST_RUN + RRRN_SHIP + RRSH_SHIELD]
    mov bx, FS_pshield
    call fl_min
    mov ax, [RRST_RUN + RRRN_SHIP + RRSH_ENERGY]
    mov bx, FS_penergy
    call fl_min
    mov al, [RRST_RUN + RRRN_SHIP + RRSH_AMMO]
    cmp al, [FS_pammo]
    jae .a1
    mov [FS_pammo], al
.a1:
    mov al, [RRST_RUN + RRRN_SHIP + RRSH_AMMO + 1]
    cmp al, [FS_pammo + 1]
    jae .f
    mov [FS_pammo + 1], al
.f:
    mov al, [RRST_RUN + RRRN_SHIP + RRSH_FLARES]
    cmp al, [FS_pflare]
    jae .r
    mov [FS_pflare], al
.r:
    mov al, [RRST_RUN + RRRN_SHIP + RRSH_ROUTE]  ; the power ROUTING as
    cmp al, 3                       ; saved (19.6, H1; the fence keeps it
    jae .xp                         ; under 3, rrsim ROUTE_N)
    mov [FS_proute], al
.xp:
    pop ds
.x:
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
    call fl_dissolves               ; a SYSTEM flight's: the tick dissolves it
    jnc .go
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
    mov cx, FSIM_START / 2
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
    mov si, SC_ckbuf                ; the recording's start: the blocks...
    xor di, di
    mov cx, FSIM_START / 2
    rep movsw
    call fl_snap                    ; ...and the segment's start state: the
                                    ; blocks just put back (ES = STATE)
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
    call fl_dissolves
    jnc .ck
    cmp byte [RRST_RESTART], 0
    jne .ck
    mov byte [RRST_RESTART], FL_RESTART
.ck:                                ; a checkpoint every 256 ticks: the
    test byte [FS_tick], 255        ; block is copied now and its CRC worked
    jnz .cc                         ; out FL_CKCHUNK bytes a tick after, so
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jz .ckf
    call fl_fresh                   ; (18.25.4: at the END of the tick)
.ckf:
    push es                         ; no tick carries all 30,000 cycles of
    push ds                         ; it; RRST_CK* change when it is done.
    pop es                          ; RR_SIMVER 8: the sim's block and then
    xor si, si                      ; the NAV block, one run (17.7)
    mov di, SC_ckbuf
    mov cx, (FSIM_SIZE + 1) / 2
    cld
    rep movsw
    mov si, FSIM_NAV                ; (DI is at SC_ckbuf + FSIM_SIZE, CX 0)
    mov cl, (FSIM_NVB + 1) / 2
    rep movsw
%if FSIM_SIZE & 1 || (FSIM_NVB + 1) / 2 > 255
 %error "the checkpoint's copy: FSIM_SIZE is even and the NAV block a byte's words"
%endif
    pop es
    mov [SC_ckpos], cx              ; 0
    dec cx
    mov [SC_ckcrc], cx              ; 0FFFFh
    mov ax, [FS_tick]
    mov [SC_cktick], ax
    jmp short .x
.cc:
    mov si, [SC_ckpos]
    cmp si, FL_CKLEN
    jae .x                          ; none running (0FFFFh) or finished
    mov cx, FL_CKLEN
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
    cmp si, FL_CKLEN
    jb .x
    mov [RRST_CKCRC], dx
    mov ax, [SC_cktick]
    mov [RRST_CKTICK], ax
    inc word [RRST_CKN]
    sub ax, [RRST_REC + RRSR_T0]    ; THE BLACK BOX's list: the CRC after
    xor bx, bx                      ; 256 n ticks of the segment, n = this
    or bl, ah                       ; copy's tick less the segment's start,
    jz .x                           ; >> 8 (0: the copy that closed the last
                                    ; segment, not this one's)
    cmp bx, RRCK_MAX
    jbe .ckl
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL ; the list is full: a fresh
    jmp short .x                    ; segment at the next 256 (fl_rec)
.ckl:
    mov [RRST_REC + RRSR_NCK], bx
    shl bx, 1
    mov [RRST_RCK - 2 + bx], dx
.x:
    call fl_link                    ; (the link: before the NEXT tick)
    jmp fl_ok

; fl_link - THE PLAYER'S CHOICES that change the simulation (RR_ABI 38,
; REGULUS-SPEC 19.8): the link's P presses (RRSL_ROUTE) and a new stat block
; (RRSL_PSTAT, the block at RRST_DSTAT), taken at the END of a tick - after
; its checkpoint copy - so each is applied BEFORE THE NEXT TICK, NAV's
; included (a SYSTEM row ticks NAV first: a new drive is what its next tick
; reads), as rrsim.record applies an EVENT. Each goes in the ring as one:
; EVT_ROUTE (0, 5 | route << 8); EVT_PSTAT (0, 6) and then its 44 bytes in
; 22 records of (0, two bytes) - SHL's F9 writes them as (0, 6, 44, the
; block). A ring without the room is FULL: nothing more is recorded until a
; fresh segment, whose start state has the choice. DS = STATE, ES = ours.
; Clobbers AX BX CX DX SI DI
fl_link:
    call fl_reload
    ; THE QUIET TICK (the frame-rate pass, 2026-12-18): nearly every tick
    ; finds every request byte below 0, and asking each routine in turn
    ; cost 1,500 cycles a tick (seven segment loads, seven XCHGs with
    ; memory). One look at the five words they share; any bit set and the
    ; routines run as they always did (each takes its own byte)
%if RRSL_PSTAT != RRSL_ROUTE + 1 || RRSL_PICK != RRSL_POD + 1 || RRSL_TALK != RRSL_UTIL + 1 || RRSL_PODB != RRSL_SALV + 1
 %error "fl_link's quiet test: the request bytes pair up as words"
%endif
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    mov ax, [es:RRSL + RRSL_ROUTE]  ; ROUTE, PSTAT
    or ax, [es:RRSL + RRSL_POD]     ; POD, PICK
    or ax, [es:RRSL + RRSL_UTIL]    ; UTIL, TALK
    or ax, [es:RRSL + RRSL_SALV]    ; SALV, PODB's flag
    or ax, [es:RRSL + RRSL_HURT]    ; HURT (two bytes)
    pop es
    jz .ret0
    call fl_ulink
    call fl_hlink                   ; (RR_SIMVER 55: a talk's hurt, first)
    call fl_tlink
    call fl_plink
    call fl_pblink                  ; (RR_SIMVER 45: a listed pod put back)
    call fl_slink                   ; (after the pick-up: RR_SIMVER 39)
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor cx, cx
    xchg cl, [es:RRSL + RRSL_ROUTE]
    xchg ch, [es:RRSL + RRSL_PSTAT]
    pop es
    or cx, cx
    jnz .go
.ret0:
    ret
.go:
    or cl, cl
    jz .ps
    mov al, cl                      ; rrsim EVT_ROUTE: proute advanced by the
    xor ah, ah                      ; presses, BAL -> SHD -> WPN -> BAL
    add al, [FS_proute]
    adc ah, 0
    mov bl, FROUTE_N
    div bl
    mov [FS_proute], ah
    mov dl, FEVT_ROUTE
    mov dh, ah
    call fl_ev1
.ps:
    or ch, ch
    jz .ret0
    cmp ch, 2                       ; 2: THE FLIGHT'S RE-DERIVE (RR_ABI 73):
    jne .ps1                        ; the block made here from the RUN block
    call fl_derive                  ; (a pick-up's, a breach's), then as 1
.ps1:
    push es                         ; rrsim apply_stat: the block, then hull,
    push ds                         ; shield, energy and the rounds of an ammo
    pop es                          ; mount clamped to its new maxima
    mov si, RRST_DSTAT
    mov di, FS_pstat
    mov cx, FSS_SIZE
    cld
    rep movsb
    pop es
    mov bx, FS_phull
    mov ax, [FS_pstat + FSS_hull_max]
    call fl_min
    mov bx, FS_pshield
    mov ax, [FS_pstat + FSS_shield_max]
    call fl_min
    mov bx, FS_penergy
    mov ax, [FS_pstat + FSS_energy_max]
    call fl_min
    mov al, [FS_pstat + FSS_w + FSW_ammo]
    or al, al
    jz .a1
    cmp al, [FS_pammo]
    jae .a1
    mov [FS_pammo], al
.a1:
    mov al, [FS_pstat + FSS_w + FSW_SIZE + FSW_ammo]
    or al, al
    jz .a2
    cmp al, [FS_pammo + 1]
    jae .a2
    mov [FS_pammo + 1], al
.a2:
    mov bl, 1 + (FSS_SIZE + 1) / 2
    call fl_evroom
    jc .x
    mov dx, FEVT_PSTAT
    call fl_evput
    mov di, RRST_DSTAT
.pb:
    mov dx, [di]                    ; (0, two bytes): hold 0, a record
    call fl_evput                   ; fl_rec never extends
    inc di
    inc di
    cmp di, RRST_DSTAT + FSS_SIZE
    jb .pb
.x:
    ret
fl_min:                             ; [BX] = the least of it and AX (unsigned;
    cmp [bx], ax                    ; DS = STATE; fl_shipin's too)
    jbe .m
    mov [bx], ax
.m:
    ret

; fl_plink - THE PODS (RR_ABI 73, REGULUS-SPEC 19.10): the link's RRSL_PICK
; (SCR's pick-up: a thing + 1) - rrsim thing_drop, EVT_PICK (0, 9 | n << 8)
; - then RRSL_POD (STN's eject: a loot GROUP) - rrsim pod_born, the area's
; ONE pod for the group, EVT_POD (0, 8 | group << 8). DS = STATE, ES =
; ours. Clobbers AX BX CX DX SI DI
fl_plink:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor ax, ax
    xchg al, [es:RRSL + RRSL_PICK]
    xchg ah, [es:RRSL + RRSL_POD]
    pop es
    or ax, ax
    jnz .go
    ret
.go:
    push ax
    dec al                          ; (none: 0FFh)
    cmp al, FTH_N
    jae .pod
    mov dh, al
    mov ah, FST_SIZE
    mul ah
    add ax, FS_thing
    mov si, ax
    cmp byte [si + FST_tkind], FTK_POD
    jne .pod
    cmp byte [si + FST_tloot], FLOOT_FUEL   ; (RR_SIMVER 52, 19.10.7) A FUEL
    jne .dr                                 ; POD - rrsim pod_pick: min(units,
    mov al, [RRST_NAV + FNV_SCAP]           ; room) into the sub tank, THE REST
    mov ah, al                              ; STAYS in the pod (tseed)
    sub al, [RRST_NAV + FNV_SFUEL]          ; (the room)
    sub [si + FST_tseed], al
    jbe .all                                ; (none left: dropped)
    mov [RRST_NAV + FNV_SFUEL], ah          ; (full, the pod kept)
    jmp short .ev
.all:
    add ah, [si + FST_tseed]                ; scap + (units - room) = sfuel + units
    mov [RRST_NAV + FNV_SFUEL], ah
.dr:
    call fl_tdrop
.ev:
    mov dl, FEVT_PICK
    call fl_ev1
.pod:
    pop ax
    or ah, ah
    jz .x
    mov dh, ah
    xor bx, bx                      ; (an eject's pod: tseed 0)
    call fl_podborn
    mov dl, FEVT_POD
    jmp fl_ev1
.x:
    ret

; fl_slink - A SALVAGE (RR_SIMVER 39, REGULUS-SPEC 12.10.9): the link's
; RRSL_SALV (SCR's: a debris FIELD thing + 1 a load was taken from) - rrsim
; salvage(): its loads taken + 1, its animation SALV_ANIM steps, the last
; load clears TF_SALV - EVT_SALVAGE (0, 14 | n << 8). (RR_SIMVER 40, 12.10.10)
; SALV_LOCAL | WORK_POD: the LOCAL OBJECT worked - rrsim work(): a TK_WORK
; thing animates, and a pod (LOOT_KILL, the seed) - EVT_SALVAGE (0, 14 | b <<
; 8); (RR_SIMVER 64, 27.12) SALV_LOCAL | WORK_SKIM | units: a GIANT skimmed,
; the animation and the units into the sub tank. DS = STATE, ES = ours. Clobbers AX BX CX DX SI DI
fl_slink:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor al, al
    xchg al, [es:RRSL + RRSL_SALV]
    pop es
    cmp al, FSALV_LOCAL
    jae .wk
    dec al                          ; (none: 0FFh)
    cmp al, FTH_N
    jae .x
    mov dh, al
    mov ah, FST_SIZE
    mul ah
    add ax, FS_thing
    mov si, ax
    cmp byte [si + FST_tkind], FTK_FIELD
    jne .x
    mov al, [si + FST_tflags]
    test al, FTF_SALV
    jz .x
    mov ah, al                      ; the loads taken + 1, SALV_ANIM steps
    and ah, FTF_LOADS
    add ah, 8
    and al, ~(FTF_LOADS | FTF_ANIM) & 0FFh
    or al, ah
    or al, FSALV_ANIM << 5
    call fl_sloads                  ; ...and the last load clears TF_SALV:
    cmp ah, cl                      ; k << 3 past (salv_loads - 1) << 3
    jbe .l3
    and al, ~FTF_SALV & 0FFh
.l3:
    mov [si + FST_tflags], al
.ev:
    mov dl, FEVT_SALVAGE
    jmp fl_ev1
.wk:                                ; rrsim work(): the animation's thing
    mov dh, al
    call fl_thnew
    mov byte [si + FST_tkind], FTK_WORK
    mov byte [si + FST_tflags], FSALV_ANIM << 5
    mov bx, [FS_seed]
    mov [si + FST_tseed], bx
    test dh, FWORK_SKIM             ; (27.12) A GIANT SKIMMED: the byte's low
    jz .wp                          ; six bits into the SUB tank, to its
    mov al, dh                      ; capacity - never the jump tank, no pod
    and al, 3Fh
    add al, [RRST_NAV + FNV_SFUEL]
    cmp al, [RRST_NAV + FNV_SCAP]
    jbe .ws
    mov al, [RRST_NAV + FNV_SCAP]
.ws:
    mov [RRST_NAV + FNV_SFUEL], al
    jmp short .ev
.wp:
    test dh, FWORK_POD              ; ...and its POD: pod_born(LOOT_KILL,
    jz .ev                          ; the seed)
    push dx
    mov dh, FLOOT_KILL
    call fl_podborn
    pop dx
    jmp short .ev
.x:
    ret

; fl_podborn - rrsim pod_born(DH = the group, BX = its tseed): nothing when
; a TK_POD thing of that group stands (ONE POD AN AREA); else a TK_POD
; POD_BACK behind the ship in fl_thnew's thing. Keeps BX DX; clobbers AX CX
; SI DI
fl_podborn:
    mov si, FS_thing
.s:
    cmp byte [si + FST_tkind], FTK_POD
    jne .s1
    cmp [si + FST_tloot], dh
    je fl_podx
.s1:
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .s
    call fl_thnew
fl_podset:                          ; (SI -> a zeroed thing: the pod's fields)
    mov [si + FST_tseed], bx
    mov byte [si + FST_tkind], FTK_POD
    mov word [si + FST_T + 6], -(FPOD_BACK << 8) & 0FFFFh    ; T.z = -POD_BACK
    mov byte [si + FST_T + 8], 0FFh                         ; << 8, s24
    mov byte [si + FST_trad], FPOD_RAD
    mov [si + FST_tloot], dh
    mov byte [si + FST_tmodel], FMDL_POD
    mov word [si + FST_trange], FPOD_TRANGE
fl_podx:
    ret

; fl_pblink - A LISTED POD PUT BACK (RR_SIMVER 45, REGULUS-SPEC 19.10.5): the
; link's RRSL_PODB (SCR's: db tloot, dw tseed, db tsrc) - rrsim pod_back, the
; pod in fl_thnew's thing (SCR asks only while one is empty) where an eject's
; is born, with its own three bytes - EVT_PODBACK (0, 15 | tloot << 8), (0,
; tseed), (0, tsrc). DS = STATE, ES = ours. Clobbers AX BX CX DX SI DI
fl_pblink:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor dx, dx
    xchg dh, [es:RRSL + RRSL_PODB]
    mov bx, [es:RRSL + RRSL_PODB + 1]
    xor cx, cx
    mov cl, [es:RRSL + RRSL_PODB + 3]
    pop es
    or dh, dh
    jz .x
    push cx
    call fl_thnew
    pop cx
    mov [si + FST_tsrc], cl
    call fl_podset
    cmp si, FS_thing                ; (RR_SIMVER 48, Q113) into thing 1: the
    je .t0                          ; pod POD_SPREAD to the right, trange
    mov byte [si + FST_T + 1], FPOD_SPREAD                  ; rlen of it
    mov word [si + FST_trange], FPOD_TRANGES
.t0:
    push bx
    mov bl, 3
    call fl_evroom
    pop bx
    jc .x
    mov dl, FEVT_PODBACK
    call fl_evput
    mov dx, bx
    call fl_evput
    mov dx, cx
    jmp fl_evput
.x:
    ret

; fl_thnew - rrsim thing_new(): SI -> the thing a new one goes in, every byte
; 0 - the first empty, else over the OLDEST (the first of equals). Keeps BX
; DX; clobbers AX CX DI
fl_thnew:
    mov si, FS_thing
.f:
    cmp byte [si + FST_tkind], 0
    je .got
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .f
    mov si, FS_thing                ; full: the oldest, the first of equals
    mov di, si
.o:
    add di, FST_SIZE
    cmp di, FS_thing + FTH_N * FST_SIZE
    jae .got
    mov al, [di + FST_tage]
    cmp al, [si + FST_tage]
    jbe .o
    mov si, di
    jmp short .o
.got:
    xor ah, ah                      ; (2026-12-16) a thing REPLACED: a link
    call fl_lgone                   ; request naming it is dropped
    push es
    push ds
    pop es
    mov di, si
    mov cx, FST_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    pop es
    ret

; fl_derive - THE FLIGHT'S RE-DERIVE (RR_ABI 73, after SCR's pick-up or a
; breach: RRSL_PSTAT 2): the docking wave's whole derivation, STN's
; rd_derive far-called (12.7.13.1: the ship record and the hold - only cargo
; weighs), into
; STATE's RRST_DSTAT, for the link's apply as STN's hands it. DS = STATE,
; ES = ours. Clobbers AX BX DX SI DI; keeps CX
fl_derive:
    push cx
    push bp
    push ds
    push es
    pop ds                          ; (STN's rd_derive: DS = FLT, ES = STATE)
    pop es
    mov di, RRST_DSTAT
    call far [rr_ctx + RRC_LSTN]    ; (12.7.13.1: the link's row 0)
    push es
    push ds
    pop es
    pop ds
    pop bp
    pop cx
    ret

; fl_ulink - THE UTILITY KEYS (RR_SIMVER 31, REGULUS-SPEC 12.7.13): the
; link's RRSL_UTIL (bit 0 U, bit 1 V: SHL's), each a press of that slot
; (rrsim util_press) recorded as EVT_UTIL, (0, 10 | slot << 8). DS = STATE,
; ES = ours. Clobbers AX BX CX DX SI
fl_ulink:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor al, al
    xchg al, [es:RRSL + RRSL_UTIL]
    pop es
    xor bx, bx
.k:
    shr al, 1
    jnc .n
    push ax
    call fl_upress                  ; (keeps BX)
    mov dl, FEVT_UTIL
    mov dh, bl
    push bx
    call fl_ev1
    pop bx
    pop ax
.n:
    inc bx
    cmp bx, 2
    jb .k
    ret

; fl_hlink - A TALK'S HURT (RR_SIMVER 55, REGULUS-SPEC 12.12, 20.15): the
; link's RRSL_HURT (STN's `hurt` and `drain`: db the hull's percent, db the
; shields') - each one not 0 recorded as EVT_HURT, (0, 16 | kind << 8) and
; (0, amount), and applied (fl_hurt). Before fl_tlink, so an ambush meets a
; ship already hurt. A ring without the room: applied, not recorded (the
; FULL segment's next start state has it, fl_tlink's way). DS = STATE, ES =
; ours. Clobbers AX BX CX DX SI DI
fl_hlink:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor cx, cx
    xchg cx, [es:RRSL + RRSL_HURT]
    pop es
    mov bl, FHURT_HULL
    mov al, cl
    call .one
    mov bl, FHURT_SHIELD
    mov al, ch
.one:                               ; AL the amount, BL the kind; keeps CX
    or al, al
    jz fl_hurt.x
    push cx
    push ax
    push bx
    mov bl, 2
    call fl_evroom
    pop bx
    pop ax
    jc .ap
    push ax
    mov dl, FEVT_HURT
    mov dh, bl
    call fl_evput
    pop dx
    push dx
    xor dh, dh
    call fl_evput
    pop ax
.ap:
    call fl_hurt
    pop cx
    ret

; fl_hurt - rrsim apply_hurt: AL = the amount (a percent, at most
; FHURT_MAX), BL = the kind. HULL: the hull less amount x hull_max / 100,
; never its last point (a hull at 0 untouched): a talk is never lethal.
; SHIELD: the shields less amount x shield_max / 100, at 0 at least.
; Another kind nothing. DS = STATE. Clobbers AX DX SI DI
fl_hurt:
    cmp al, FHURT_MAX
    jbe .a
    mov al, FHURT_MAX
.a:
    xor ah, ah
    mov si, FS_phull
    mov di, FS_pstat + FSS_hull_max
    cmp bl, FHURT_HULL
    je .k
    mov si, FS_pshield
    mov di, FS_pstat + FSS_shield_max
    cmp bl, FHURT_SHIELD
    jne .x
.k:
    mul word [di]
    mov di, 100
    div di                          ; AX = the damage
    mov dx, [si]
    cmp bl, FHURT_HULL
    jne .m
    or dx, dx                       ; THE FLOOR: at most the hull less 1
    jz .x
    dec dx
.m:
    cmp ax, dx
    jbe .s
    xchg ax, dx
.s:
    sub [si], ax
.x:
    ret

; fl_tlink - A TALK'S OUTCOME (RR_SIMVER 38, REGULUS-SPEC 20.8): the link's
; RRSL_TALK (STN's: TALK_ENGAGE, TALK_LEAVE) recorded as EVT_TALK, (0, 13 |
; v << 8), and applied (rrsim talk_event). DS = STATE, ES = ours. Clobbers
; AX BX CX DX SI
fl_tlink:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    xor al, al
    xchg al, [es:RRSL + RRSL_TALK]
    pop es
    or al, al
    jz fl_talk.x
    mov dl, FEVT_TALK
    mov dh, al
    call fl_ev1                     ; (keeps DX)
    mov al, dh
;   (falls into fl_talk)

; fl_talk - rrsim talk_event: AL = TALK_*. An enemy present: ENGAGE ends a
; hold (AI_APPROACH); LEAVE sends it away (AI_FLEE, LEAVE_T: it spools).
; FILL (RR_SIMVER 53, 17.8.2: the GAS CLOUD's answer): the NAV block's sub
; tank to its capacity, its fuel event over
fl_talk:
    cmp al, FTALK_FILL
    jne .e
    mov al, [RRST_NAV + FNV_SCAP]
    mov [RRST_NAV + FNV_SFUEL], al
    mov byte [RRST_NAV + FNV_FSTATE], 0
    ret
.e:
    test byte [FS_flags], FSF_ENEMY
    jz .x
    cmp al, FTALK_ENGAGE
    jne .l
    cmp byte [FS_ai], FAI_HOLD
    jne .x
    mov byte [FS_ai], FAI_APPROACH
    inc word [RRST_FIGHTS]          ; (the fight begins: START)
    ret
.l:
    cmp al, FTALK_LEAVE
    jne .x
    mov byte [FS_ai], FAI_FLEE
    mov byte [FS_ai_timer], FLEAVE_T
.x:
    ret

; fl_upress - rrsim util_press: BX = the slot. MANTLE ready, with its energy:
; the shield + MSHIELD to its max, the recharge resumed, the cooldown;
; PORTCULLIS: its ON bit toggled. Clobbers AX CL
fl_upress:
    mov al, [FS_putil]
    or bx, bx
    jz .k
    mov cl, 4
    shr al, cl
.k:
    and al, 0Fh
    cmp al, FUK_MANTLE
    jne .t
    cmp byte [FS_utim + bx], 0
    jne .x
    cmp word [FS_penergy], FUT_MENERGY
    jb .x
    sub word [FS_penergy], FUT_MENERGY
    mov ax, [FS_pshield]
    add ax, FUT_MSHIELD
    cmp ax, [FS_pstat + FSS_shield_max]
    jbe .s
    mov ax, [FS_pstat + FSS_shield_max]
.s:
    mov [FS_pshield], ax
    mov byte [FS_pdelay], 0
    mov byte [FS_utim + bx], FUT_MCOOL
    ret
.t:
    cmp al, FUK_PORTCULLIS
    jne .x
    xor byte [FS_utim + bx], FUT_ON
.x:
    ret

; fl_uslot - rrsim uslot: AL = a tick kind -> CF = 1 and BX = the slot whose
; kind it is. Clobbers AH BX CL
fl_uslot:
    mov ah, [FS_putil]
    mov bl, ah
    and bl, 0Fh
    cmp bl, al
    je .s0
    mov cl, 4
    shr ah, cl
    cmp ah, al
    je .s1
    clc
    ret
.s0:
    xor bx, bx
    stc
    ret
.s1:
    mov bx, 1
    stc
    ret

; fl_reload - THE RACKS' REFILL (RR_SIMVER 30, rrsim reload, REGULUS-SPEC
; 12.7.11; plan 10.3): at the end of a tick, in a RUN's SYSTEM flight with no
; enemy and no result, each mount whose rack (its record's `ammo`) is short
; takes rounds from its RESERVE (the run's ship record, RRSH_RSV - the ship
; flown being the record's), and the ring records EVT_RELOAD: (0, 11 | rack
; 0 << 8), (0, rack 1 | flares << 8). DS = STATE, ES = ours. Clobbers AX BX
; CX DX SI DI
fl_reload:
    mov al, [FS_flags]
    test al, FSF_SYS
    jz .x
    and al, FSF_ENEMY | FSF_CIVIL   ; (RR_SIMVER 49: a civil ship present is
    cmp al, FSF_ENEMY               ; no fight - the racks refill beside it)
    je .x
    cmp byte [FS_result], 0
    jne .x
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    cmp byte [RRST_RUN + RRRN_SHIP + RRSH_SET], 1
    jne .x
    mov al, [RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    cmp al, [es:fl_sp]
    jne .x
    xor dx, dx                      ; DL: something moved
    mov si, FS_pstat + FSS_w + FSW_ammo
    mov di, FS_pammo
    mov bx, RRST_RUN + RRRN_SHIP + RRSH_RSV
    call .m
    add si, FSW_SIZE
    inc di
    inc bx
    inc bx
    call .m
    or dl, dl
    jz .x
    mov bl, 2
    call fl_evroom
    jc .x
    mov dl, FEVT_RELOAD
    mov dh, [FS_pammo]
    call fl_evput
    mov dx, [FS_pammo + 1]          ; (rack 1, then the flares: FS_pflare
    call fl_evput                   ; follows FS_pammo)
.x:
    ret
.m:                                 ; SI -> a rack's size, DI -> its rounds,
    mov al, [si]                    ; BX -> its reserve
    sub al, [di]
    jbe .mx
    xor ah, ah                      ; AX = short by
    cmp ax, [bx]
    jbe .mt
    mov ax, [bx]
.mt:
    or ax, ax
    jz .mx
    add [di], al
    sub [bx], ax
    inc dx
.mx:
    ret

; fl_evroom - BL records an event needs: CF = 0 when the ring has them; CF =
; 1 when not, the ring then FULL (fl_rec's rule). Clobbers AX BH
fl_evroom:
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jnz .no
    mov ax, RRSR_MAX
    sub ax, [RRST_REC + RRSR_N]     ; (N <= RRSR_MAX: fl_rec's fence)
    xor bh, bh
    cmp ax, bx
    jae fl_evr                      ; (CF = 0)
.full:
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
.no:
    stc
fl_evr:
    ret

; fl_ev1 - one record (0, DX) when the ring has room for it (fl_evroom with
; BL 1, then fl_evput; the four links' one-record events share it). Clobbers
; AX BX SI
fl_ev1:
    mov bl, 1
    call fl_evroom
    jc fl_evr
; fl_evput - one ring record (0, DX): the hold 0 that marks an EVENT
; (17.14). Clobbers AX SI
fl_evput:
    mov ax, [RRST_REC + RRSR_N]
    inc word [RRST_REC + RRSR_N]
    mov si, ax
    shl si, 1
    add si, ax
    mov byte [si + RRST_REC + RRSR_DATA], 0
    mov [si + RRST_REC + RRSR_DATA + 1], dx
    ret

; fl_dissolves - CF = 0 when the fight's result will be DISSOLVED by the next
; tick (a SYSTEM flight, any result but the player's death: rrsim tick() step
; 0), so no restart is counted; CF = 1 when it stands (a Skirmish's, or
; RES_LOST). Keeps everything but the flags.
fl_dissolves:
    cmp byte [FS_result], FRES_LOST
    je .st
    test byte [FS_flags], FSF_SKIRM ; (RR_SIMVER 60: a SYSTEM flight that is
    jnz .st                         ; SETUP's skirmish freezes - 18.26.5)
    test byte [FS_flags], FSF_SYS
    jz .st
    ret                             ; (CF = 0: the TEST's)
.st:
    stc
    ret

; fl_fresh - FULL, and this tick has left the sim's tick a multiple of 256:
; a FRESH SEGMENT begins (overall plan 6.2: the last segment is what a save
; keeps) - the block as this tick LEFT it is its start state, NAV's and the
; simulation's alike, so the checkpoints still fall every 256 ticks and every
; event NAV writes in the next tick is the new segment's (REGULUS-SPEC
; 18.25.4: begun in fl_rec, after the next tick's NAV, a lane's entry or
; arrival on that tick was lost and its replay could not be made)
fl_fresh:
    push es
    push ds
    pop es
    call fl_snap                    ; (ES = STATE)
    pop es
    xor ax, ax
    mov [RRST_REC + RRSR_N], ax
    mov [RRST_REC + RRSR_TICKS], ax
    mov [RRST_REC + RRSR_NCK], ax
    mov ax, [FS_tick]
    mov [RRST_REC + RRSR_T0], ax
    mov byte [RRST_REC + RRSR_FLAGS], RRSRF_MID
    ret

; fl_rec - DX = the tick's input word into the ring: (hold, input) records
fl_rec:
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jnz .x                          ; FULL: nothing recorded (fl_fresh)
.rec:
    mov bx, [RRST_REC + RRSR_N]
    mov si, bx
    shl si, 1
    add si, bx                      ; 3 n: the next record's offset
    or bx, bx
    jz .new
    cmp [si + RRST_REC + RRSR_DATA - 2], dx
    jne .new
    mov al, [si + RRST_REC + RRSR_DATA - 3]
    inc al                          ; a hold of 255 is full, and one of 0
    cmp al, 2                       ; is NAV's EVENT (17.14): neither
    jb .new                         ; takes this tick
    mov [si + RRST_REC + RRSR_DATA - 3], al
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
    test byte [FS_flags], FSF_ENEMY ; (RR_SIMVER 8: the enemy when present)
    jz %%ne
    FL_ROTM [FS_P + 1 + 3 * %1], [FS_P + 1 + 3 * %2]
    mov bx, FS_X                    ; X, Y, Z: three axes 6 bytes apart, as
    call %%v3                       ; W's (the loop below, its ret)
%%ne:
    cmp byte [FS_lkind], 0          ; the local object, as the enemy's place
    je %%nl
    FL_ROTM [FS_L + 1 + 3 * %1], [FS_L + 1 + 3 * %2]
%%nl:
    mov bx, FS_thing                ; the area things (RR_SIMVER 10):
%%t:                                ; packed, the first empty one ends them
    cmp byte [bx + FST_tkind], 0
    je %%tx
    FL_ROTM [bx + FST_T + 1 + 3 * %1], [bx + FST_T + 1 + 3 * %2]
    add bx, FST_SIZE
    cmp bx, FS_thing + FTH_N * FST_SIZE
    jb %%t
%%tx:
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
    mov bx, FS_WX                   ; W, the world's axes (RR_SIMVER 8: in
%%v3:                               ; the block) - and the enemy's X, Y, Z
    mov ch, 3                       ; (CH free: the callers keep CX)
%%w:
    FL_ROTM [bx + 2 * %1], [bx + 2 * %2]
    add bx, 6
    dec ch
    jnz %%w
    ret
%endmacro
%if FS_Y - FS_X != 6 || FS_Z - FS_Y != 6 || FS_WY - FS_WX != 6 || FS_WZ - FS_WY != 6
 %error "fl_turn_ij: X, Y, Z and W's axes are three words 6 bytes apart"
%endif
    FL_TURN 1, 2
    FL_TURN 2, 1
    FL_TURN 2, 0
    FL_TURN 0, 2
    FL_TURN 1, 0
    FL_TURN 0, 1
fl_dacc:                            ; the same rows: the dust lag each
    dw SC_dlag, SC_dlag, SC_dlag + 2, SC_dlag + 2, SC_dlag + 4, SC_dlag + 4
                                    ; (12.5.1.1: paid turns come off it)
fl_dsgn:                            ; ...and 0FFFFh where the row turns it down
    dw 0, 0FFFFh, 0FFFFh, 0, 0FFFFh, 0
fl_turns:                           ; by row: 2 ph + which input bit - 1
    dw fl_turn_12, fl_turn_21       ; pitch: up (y, z), down (z, y)
    dw fl_turn_20, fl_turn_02       ; yaw:   left (z, x), right (x, z)
    dw fl_turn_10, fl_turn_01       ; roll:  left (y, x), right (x, y)

; fl_eturn_AB - rrsim rot_pair(A, B): the enemy's own turn, componentwise
%macro FL_ETURN 2
fl_eturn_%1%2:
    xor bx, bx                      ; (the four the same size: fl_sim adds
    mov ch, 3                       ; ZY - YZ to XZ for ZX)
%%c:
    FL_ROTM [bx + FS_%1], [bx + FS_%2]
    inc bx
    inc bx
    dec ch
    jnz %%c
    ret
%endmacro
    FL_ETURN Y, Z
    FL_ETURN Z, Y
    FL_ETURN X, Z
    FL_ETURN Z, X
%if fl_eturn_ZY - fl_eturn_YZ != fl_eturn_ZX - fl_eturn_XZ || fl_eturn_XZ - fl_eturn_ZY != fl_eturn_ZY - fl_eturn_YZ
 %error "fl_eturn_AB: the four not the same size (fl_sim adds ZY - YZ)"
%endif

; =============================================================================
; the tick - rrsim tick(), AX = the input word. DS = STATE, ES = ours.
; =============================================================================
fl_sim:
    cmp byte [FS_result], 0         ; 0: a finished fight is frozen - or, in
    je .live                        ; a SYSTEM flight and not the player's
    push ax                         ; death, DISSOLVED (RR_SIMVER 8). The
    mov al, 0FFh                    ; things still age (RR_SIMVER 10: an
    call fl_things                  ; explosion plays on)
    pop ax
    call fl_dissolves
    jc .frz
    call fl_despawn
    mov byte [FS_result], FRES_NONE
.frz:
    inc word [FS_tick]
    ret
.live:
    cmp byte [FSIM_NAV + FSIM_SPAWN], 1 ; 0b a pending spawn (RR_SIMVER 8)
    jne .l1
    push ax
    call fl_tspawn
    pop ax
.l1:
    and ax, FIN_MASK                ; 1
    mov [SC_inp], ax
    xor cx, cx
    mov [SC_ev], cx
    mov [SC_ev2], cx
    mov cl, [FS_cyc]
    and cl, 7
    mov dx, 1
    shl dl, cl
    mov [SC_dbit], dx               ; (and SC_full, the slot memo, 0)
    ; --- 2 the player turns (RR_SIMVER 54, REGULUS-SPEC 12.5.1): every
    ; HELD axis is owed turn_rate / 256 half steps a tick; one shared tacc,
    ; and a tick it carries turns every held axis a half step ---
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
    add [FS_tacc], al
    jnc .dust                       ; under a half step: none (pitch,
                                    ; yaw, roll in that order below)
    mov cl, 0                       ; CL = 2 x the axis
.va:
    mov ch, dl
    shr ch, cl
    test ch, 1
    jz .vz
    push cx
    push dx
    mov bl, dh
    shr bl, cl
    and bx, 3                       ; which bit of the pair: 1 or 2
    add bl, cl
    dec bx                          ; fl_turns row: 2 axis + which bit - 1
    shl bx, 1
    mov al, [FS_pstat + FSS_turn_k]
    inc ax                          ; a half step: shift turn_k + 1
    or cl, cl                       ; (RR_SIMVER 74, 26.16) PITCH FASTER:
    jnz .hs                         ; a whole step on the cycles whose
    test byte [FS_cyc], FPITCH_MASK ; cyc & PITCH_MASK is 0
    jnz .hs
    dec ax
.hs:
    mov cl, al                      ; its angle comes off the axis's dust
    mov dx, FL_TURNU                ; lag (12.5.1.1)
    shr dx, cl
    xor dx, [es:fl_dsgn + bx]
    sub dx, [es:fl_dsgn + bx]
    mov si, [es:fl_dacc + bx]
    sub [si], dx
    call fl_kset                    ; AL = the shift (keeps BX)
    call [es:fl_turns + bx]
    pop dx
    pop cx
.vz:
    add cl, 2
    cmp cl, 6
    jb .va
.dust:                              ; --- 2b the dust (REGULUS-SPEC 12.5.1.1,
    and dh, 3Fh                     ; rrsim DustTurn; cosmetic): each held
    xor dh, 3                       ; axis publishes what it is OWED, its
    mov al, [FS_pstat + FSS_turn_rate]  ; lag kept in the band. DH: the
                                    ; pairs, pitch's swapped - bit 2a set:
                                    ; the dust turns down
    mov ah, FL_DMUL
    mul ah                          ; rate x 163 (163 = 10430 / 64)
    mov cl, [FS_pstat + FSS_turn_k]
    mov bp, FL_TURNU
    shr bp, cl                      ; BP = the band: a whole step's angle
    add cl, 3
    shr ax, cl
    xchg ax, di                     ; DI = s: rate x a half step / 256
    mov cx, bp
    add cx, cx                      ; CX = the band's width
    mov bx, SC_dlag
.dl:
    test dh, 3
    jpe .dx                         ; neither bit or both: not held
    mov ax, di                      ; AX = v
    test dh, 1
    jz .dp
    neg ax
.dp:
    add [bx + SC_dpitch - SC_dlag], ax
    mov si, [bx]
    add si, ax                      ; SI = the lag + v
    lea ax, [bp + si]
    cmp ax, cx
    jbe .dd                         ; inside the band: v, a straight line
    mov ax, bp                      ; beyond: (edge - lag) >> 6 back, onto
    or si, si                       ; what is published and the lag
    jns .dg
    neg ax
.dg:
    sub ax, si
    push cx
    mov cl, FL_DLAGSH
    sar ax, cl
    pop cx
    add [bx + SC_dpitch - SC_dlag], ax
    add si, ax
.dd:
    mov [bx], si
.dx:
    inc bx
    inc bx
    shr dh, 1
    shr dh, 1
    jnz .dl
    ; --- 4 thrust ------------------------------------------------------
    ; (rrsim thrust_rule, RR_SIMVER 9: a hold that takes the speed to 0 or
    ; past it stops AT 0 and is spent - thold = its key's bit - until a
    ; tick's word has that key up)
.s4:
    mov byte [SC_burn], 0           ; (RR_SIMVER 31) COURSER: B held burns,
    cmp byte [FS_putil], 0          ; and the thrust keys are not read
    je .s4t
    call fl_courser
    jnc .s4t
    mov byte [SC_burn], 1
    jmp .s5
.s4t:
    mov ax, [SC_inp]
    and al, FIN_THR_UP | FIN_THR_DN
    and [FS_thold], al              ; the latch lives while its key is down
    jnz .s5                         ; ...and its hold does nothing
    or al, al
    jz .s5
    mov cl, al                      ; (the key, for the latch)
    mov bx, [FS_pspeed]             ; BX = the speed before
    mov ax, bx
    cmp cl, FIN_THR_UP
    jne .dn
    add ax, [FS_pstat + FSS_accel]
    cmp ax, [FS_pstat + FSS_speed_max]
    jle .up
    mov ax, [FS_pstat + FSS_speed_max]
.up:
    or bx, bx                       ; a stop: old < 0 <= new
    jns .ts
    or ax, ax
    js .ts
    jmp short .stop
.dn:
    cmp cl, FIN_THR_DN
    jne .s5
    sub ax, [FS_pstat + FSS_accel]
    mov dx, [FS_pstat + FSS_rev_max]
    neg dx
    cmp ax, dx
    jge .dn1
    mov ax, dx
.dn1:
    or bx, bx                       ; a stop: old > 0 >= new
    jle .ts
    or ax, ax
    jg .ts
.stop:
    xor ax, ax
    mov [FS_thold], cl
.ts:
    mov [FS_pspeed], ax
    ; --- 5 phase 2: the enemy decides; 6 phases 0, 1: it turns ----------
.s5:
    test byte [FS_flags], FSF_ENEMY ; (no enemy: 5, 6, 7 and its half of
    jnz .s5e                        ; 8 and 9 are its)
    jmp .lm
.s5e:
    mov al, [FS_ph]
    cmp al, 2
    jne .et
    test byte [FS_flags], 1
    jnz .s7j
    call fl_decide
    call fl_eseek                   ; its seeker, then perhaps a flare
    call fl_eflare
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
    call .lm                        ; the local object's motion, then the
    jmp short .s9                   ; enemy's envelope
.lm:                                ; 8: the local object, still in the world
    cmp byte [FS_lkind], 0
    je .lmx
    mov ax, [FS_pspeed]
    cwd
    sub [FS_L + 6], ax
    sbb [FS_L + 8], dl
.lmx:
    test byte [FS_flags], FSF_ENEMY ; (reached by the no-enemy jump: on to
    jnz .lmr                        ; the local object's envelope)
    jmp .lo
.lmr:
    ret
    ; --- 9 the range and the envelope ----------------------------------
.s9:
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
    or byte [SC_ev + 1], FEV_BUMP >> 8
    cmp byte [FS_putil], 0          ; (RR_SIMVER 31) a TUSK rams
    je .bnt
    mov al, FUK_TUSK
    call fl_uslot
    jnc .bnt
    call fl_tusk
    jmp short .b3
.bnt:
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
.b3:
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
    jb .lo
    cmp byte [FS_ai], FAI_FLEE
    jne .lost
    mov byte [FS_result], FRES_E_ESCAPED
    or byte [SC_ev + 1], FEV_E_JUMP >> 8
    jmp short .lo
.lost:
    mov byte [FS_result], FRES_P_ESCAPED
    or byte [SC_ev + 1], FEV_LOST >> 8
    ; --- 9, the local object's half (RR_SIMVER 8): its range; gone at the
    ; fence; a bump under its radius (pushed out, the ship stopped)
.lo:
    cmp byte [FS_lkind], 0
    je .s10
    mov ax, [FS_L + 1]
    mov bx, [FS_L + 4]
    mov cx, [FS_L + 7]
    call fl_rlen
    cmp ax, FFENCE
    jb .lr
    xor ax, ax                      ; past the fence: gone
    mov [FS_lkind], al
    mov [FS_lrange], ax
    jmp short .s10
.lr:
    mov [FS_lrange], ax
    mov bx, [FS_lbump]
    and bh, 7Fh                     ; the radius, FLB_RING off (RR_SIMVER 13)
    cmp ax, bx
    jae .s10
    test byte [FS_lbump + 1], FLB_RING >> 8
    jz .sph
    call fl_ring                    ; a RING: inside its sphere, its frame
    jc .s10                         ; decides (CF=1: no bump)
.sph:
    cmp ax, 8
    jae .lp
    add word [FS_L + 7], 64         ; on top of it: out along z
    jmp short .lb
.lp:
    mov si, FS_L + 1                ; pushed out along the line
    mov cx, 3
.lpu:
    mov ax, [si]
    sar ax, 1
    sar ax, 1
    add [si], ax
    add si, 3
    loop .lpu
.lb:
    mov word [FS_pspeed], 0         ; the ship stopped
    cmp byte [FS_bump_cool], 0
    jne .s10
    or byte [SC_ev + 1], FEV_BUMP >> 8 ; once an episode: the event, a bite
    mov ax, [FS_pshield]
    sub ax, FBUMP_DMG
    jae .lb1
    xor ax, ax
.lb1:
    mov [FS_pshield], ax
    mov byte [FS_bump_cool], FBUMP_COOL
    ; --- 9c the area things (RR_SIMVER 10); 9b the player's seeker; 10
    ; the weapons and a flare
.s10:
    mov al, [FS_ph]
    call fl_things
    test byte [FS_flags], FSF_ENEMY ; 9b on phase 2, with an enemy
    jz .pf
    cmp byte [FS_ph], 2
    jne .pf
    call fl_pseek
.pf:
    test byte [SC_inp + 1], (FIN_FIRE1 | FIN_FIRE2 | FIN_FLARE) >> 8
    jnz .pf1
    cmp word [FS_pheat], 0          ; (RR_SIMVER 30: a DRAW let go is a
    je .s11                         ; shot; a heat byte costs the call)
.pf1:
    call fl_pfire
    ; --- 11a a missile's steer; 11 the slots: move, then hit -----------
.s11:
    test byte [FS_flags], FSF_ENEMY ; 10b (RR_SIMVER 31) THISTLE: phase 0,
    jz .s11b                        ; with an enemy; 11a: the enemy's part
    cmp byte [FS_ph], 0             ; (a missile steers at it or flees it)
    jne .s11m
    cmp byte [FS_putil], 0
    je .s11m
    call fl_thistle
.s11m:
    call fl_msteer
.s11b:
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
    cmp word [FS_pheat], 0          ; (RR_SIMVER 30) a HEAT mount cools
    je .hc
    mov si, FS_pheat
    mov bx, FS_pstat + FSS_w
    call fl_cool
    inc si
    add bx, FSW_SIZE
    call fl_cool
.hc:
    FL_DEC0 FS_pfcool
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
    FL_SUB3 FS_bump_cool
    ; THE POWER PLANT (RR_SIMVER 22, rrsim power_split, REGULUS-SPEC 19.2):
    ; s = (plant x ROUTE_Q[proute]) >> 2 shield points, w = plant - s energy -
    ; today's two adds with the amounts worked out (one 8-bit MUL, phase 2)
    mov si, fl_rq                   ; (RR_SIMVER 31: a GOVERNOR's 2, 4, 0)
    mov al, FUK_GOVERNOR
    call fl_uslot
    jnc .gv
    mov si, fl_rqg
.gv:
    mov bl, [FS_proute]
    xor bh, bh
    mov ch, [es:fl_rdst + bx]       ; (RR_SIMVER 74, 26.16) the delay's step
    mov al, [es:si + bx]            ; q = 2, 3, 1 (BAL, SHD, WPN)
    mov cl, [FS_pstat + FSS_plant]
    mul cl                          ; plant x q
    shr ax, 1
    shr ax, 1
    mov bh, al                      ; BH = s
    sub cl, al                      ; CL = w
    mov dl, [FS_cyc]
    and dl, 3                       ; shields gain when (cyc & 3) == 0
%macro FL_RECH 5                    ; delay, shield, stat block, s (a byte reg),
    mov al, [%1]                    ; the delay's step a phase-2 tick
    or al, al
    jz %%r0
    sub al, %5
    jae %%r1
    xor al, al
%%r1:
    mov [%1], al
    jmp short %%x
%%r0:
    or dl, dl
    jnz %%x
    mov al, %4
    xor ah, ah
    add ax, [%2]
    cmp ax, [%3 + FSS_shield_max]
    jbe %%s
    mov ax, [%3 + FSS_shield_max]
%%s:
    mov [%2], ax
%%x:
%endmacro
    FL_RECH FS_pdelay, FS_pshield, FS_pstat, bh, ch
    mov ax, [FS_penergy]
    xor ch, ch                      ; CX = w
    add ax, cx
    cmp ax, [FS_pstat + FSS_energy_max]
    jbe .pe
    mov ax, [FS_pstat + FSS_energy_max]
.pe:
    mov [FS_penergy], ax
    cmp byte [FS_putil], 0          ; (RR_SIMVER 31) the utilities' phase 2
    je .pu2
    call fl_uph2
.pu2:
    test byte [FS_flags], FSF_ENEMY ; the enemy's half
    jz .s13
    FL_SUB3 FS_ecool
    FL_SUB3 FS_ecool + 1
    mov si, FS_eheat                ; (RR_SIMVER 36) the enemy's HEAT cools
    mov bx, FS_estat + FSS_w        ; on phase 2: -3, LOCKED -1 and cold
    call fl_ecool                   ; under HEAT_MAX
    inc si
    add bx, FSW_SIZE
    call fl_ecool
    FL_SUB3 FS_efcool
    mov al, [FS_hit_age]
    add al, 3
    jnc .hk
    mov al, 255
.hk:
    mov [FS_hit_age], al
    mov cl, [FS_estat + FSS_plant]  ; the enemy flies BALANCED: s = (plant x
    mov bh, cl                      ; 2) >> 2 = plant >> 1, w = plant - s
    shr bh, 1
    sub cl, bh
    FL_RECH FS_edelay, FS_eshield, FS_estat, bh, 3
    xor ch, ch
    mov ax, [FS_eenergy]
    add ax, cx
    cmp ax, [FS_estat + FSS_energy_max]
    jbe .ee
    mov ax, [FS_estat + FSS_energy_max]
.ee:
    mov [FS_eenergy], ax
    cmp byte [FS_eutil], 0          ; (RR_SIMVER 36) its one active utility
    je .s13
    call fl_eutil
    ; --- 13 re-orthonormalisation: phase 2 of cycles with (cyc & 15) < 11;
    ; W's when cyc & 16, else the enemy's (RR_SIMVER 8)
.s13:
    mov al, [FS_cyc]
    mov dx, FS_WX
    test al, 16
    jnz .rw
    mov dx, FS_X
    test byte [FS_flags], FSF_ENEMY
    jz .s14
.rw:
    and al, 15
    cmp al, FRO_STAGES
    jae .s14
    call fl_reortho
    ; --- 14 results, the alarm, the clock -------------------------------
.s14:
    mov ax, [SC_ev]
    cmp byte [FS_result], FRES_NONE
    jne .al
    test byte [FS_flags], FSF_ENEMY
    jz .lh
    cmp word [FS_ehull], 0
    jne .lh
    mov byte [FS_result], FRES_WON
    or ax, FEV_E_DEAD
    call fl_field                   ; RR_SIMVER 10: the debris field
    jmp short .al
.lh:
    cmp word [FS_phull], 0
    jne .al
    push ax                         ; (RR_SIMVER 31) REPRIEVE, once: the hull
    mov al, FUK_REPRIEVE            ; 1, the contact lost, the slot's kind
    call fl_uslot                   ; spent
    pop ax
    jnc .ld
    mov word [FS_phull], 1
    mov byte [FS_result], FRES_P_ESCAPED
    or ax, FEV_LOST
    mov cl, 0F0h                    ; (slot 0's nibble, or slot 1's)
    or bx, bx
    jz .rp
    mov cl, 0Fh
.rp:
    and [FS_putil], cl
    jmp short .al
.ld:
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
    mov ax, [SC_ev2]
    mov [FS_events2], ax
    or [SC_fev2], ax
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


; fl_ring - a RING's test (rrsim.ring_bump, RR_SIMVER 13, REGULUS-SPEC
; 12.11): the player's place in the ring's own frame, d[n] = (W[n] . L ints)
; >> 14, x the way through, y and z the frame's plane. Outside the depth
; FRING_D, or past the rim FRING_OUT: no bump; in the aperture (|y| and |z|
; under FRING_IN): no bump and FEV2_GATE (the transit's hook, no state); on
; the frame: a bump. CF=0 a bump, CF=1 none. AX kept; BX, CX, DX, SI, DI
; clobbered. Nine IMULs, only inside the ring's sphere
fl_ring:
    push ax
    call fl_lrows                   ; (RR_SIMVER 19: the ring's facing)
    call fl_rdot
    cwd
    xor ax, dx
    sub ax, dx                      ; |d[0]|, the way through
    cmp ax, FRING_D
    jae .no
    add si, 6
    call fl_rdot
    cwd
    xor ax, dx
    sub ax, dx
    xchg ax, di
    add si, 6
    call fl_rdot
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, di
    jae .m
    mov ax, di                      ; the larger of |d[1]|, |d[2]|
.m:
    cmp ax, FRING_IN
    jae .fr
    or byte [SC_ev2 + 1], FEV2_GATE >> 8 ; through the aperture
.no:
    stc
    pop ax
    ret
.fr:
    cmp ax, FRING_OUT               ; on the frame (under the rim): a bump
    cmc
    pop ax
    ret
; fl_lrows - SI -> the local object's three model axes in the player's
; frame, contiguous (rrsim.local_rows, RR_SIMVER 19): W itself (FS_WX..WZ)
; with no facing (FS_lfc, FS_lfs both 0); else SC_lr = x' = (c WX + s WY)
; >> 14, y' = (c WY - s WX) >> 14 a component, floored, and z' = WZ.
; Clobbers AX BX CX DX
fl_lrows:
    mov si, FS_WX
    mov ax, [FS_lfc]
    or ax, [FS_lfs]
    jz .x
    xor bx, bx
.c:
    mov ax, [FS_WX + bx]            ; x' = c WX + s WY
    imul word [FS_lfc]
    push dx
    push ax
    mov ax, [FS_WY + bx]
    imul word [FS_lfs]
    pop cx
    add ax, cx
    pop cx
    adc dx, cx
    call .sh
    mov [SC_lr + bx], ax
    mov ax, [FS_WX + bx]            ; y' = c WY - s WX
    imul word [FS_lfs]
    push dx
    push ax
    mov ax, [FS_WY + bx]
    imul word [FS_lfc]
    pop cx
    sub ax, cx
    pop cx
    sbb dx, cx
    call .sh
    mov [SC_lr + 6 + bx], ax
    mov ax, [FS_WZ + bx]
    mov [SC_lr + 12 + bx], ax
    inc bx
    inc bx
    cmp bx, 6
    jb .c
    mov si, SC_lr
.x:
    ret
.sh:                                ; AX = DX:AX >> 14, floored
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    xchg ax, dx
    ret

; fl_rdot - SI -> a W row (3 x dw, s2.14): AX = (W . L ints) >> 14, floored
fl_rdot:
    mov ax, [si]
    imul word [FS_L + 1]
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [FS_L + 4]
    add bx, ax
    adc cx, dx
    mov ax, [si + 4]
    imul word [FS_L + 7]
    add ax, bx
    adc dx, cx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    xchg ax, dx
    ret


; =============================================================================
; the AREA THINGS (RR_SIMVER 10, REGULUS-SPEC 12.10) - rrsim things_tick,
; thing_drop, field_born
; =============================================================================

; fl_things - rrsim things_tick(st, AL): AL = the phase, or 0FFh (step 0: a
; finished fight - the things age and nothing moves). Clobbers AX, BX, CX,
; DX, SI, DI, BP.
fl_things:
    cmp byte [FS_thing + FST_tkind], 0
    je .x                           ; packed: thing 0 empty, none at all
    cmp byte [FSIM_NAV], FNM_JUMP   ; a JUMP leaves every thing behind
    je .clr
    cmp byte [FSIM_NAV], FNM_LANE   ; ...and so does a LANE (18.20)
    jne .go
.clr:
    push es
    push ds
    pop es
    mov di, FS_thing
    mov cx, FTH_N * FST_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    pop es
    ret
.go:
    mov bp, ax                      ; BP low: the phase
    mov si, FS_thing
.l:
    cmp byte [si + FST_tkind], 0
    je .x
    inc byte [si + FST_tage]        ; to 255
    jnz .a
    dec byte [si + FST_tage]
.a:
    test byte [si + FST_tflags], FTF_ANIM | FTF_SALV    ; (RR_SIMVER 46)
    jnz .a0                         ; NOTHING TO TAKE, NOTHING SHOWN: no
    cmp byte [si + FST_tkind], FTK_POD  ; pod, no salvage, no animation,
    je .a0                          ; past its explosion - dropped (an
    cmp byte [si + FST_tage], FEXPL_T   ; empty field, an exhausted one, a
    jb .a0                          ; TK_WORK at its end), whatever the phase
    call fl_tdrop
    jmp short .l
.a0:
    mov ax, bp
    cmp al, 0FFh
    je .n
    test byte [si + FST_tflags], FTF_ANIM   ; (RR_SIMVER 39) a salvage's
    jz .a1                          ; animation, a step every 8th tick
    test byte [FS_tick], 7
    jnz .a1
    sub byte [si + FST_tflags], 20h
.a1:
    mov ax, [FS_pspeed]             ; still in the world: T.z -= pspeed
    cwd
    sub [si + FST_T + 6], ax
    sbb [si + FST_T + 8], dl
    mov ax, bp
    or al, al
    jnz .n                          ; measured on phase 0
    mov ax, [si + FST_T + 1]
    mov bx, [si + FST_T + 4]
    mov cx, [si + FST_T + 7]
    call fl_rlen
    cmp ax, FFENCE
    jb .in
    call fl_tdrop                   ; past the fence: gone, the next one
    jmp short .l                    ; comes down to this place
.in:
    mov [si + FST_trange], ax
    mov ch, [si + FST_trad]         ; CX = trad << 4: (trad << 8 | 4) >> 4
    mov cl, 4                       ; (trad under 16)
    shr cx, cl
    and byte [si + FST_tflags], ~FTF_IN & 0FFh
    cmp ax, cx
    jae .n
    or byte [si + FST_tflags], FTF_IN   ; the player inside it
.n:
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .l
.x:
    ret

; fl_tdrop - rrsim thing_drop(): the thing at SI is gone, the ones after it
; move down a place and the last is cleared. Keeps SI, BP.
fl_tdrop:
    mov ah, 1                       ; (2026-12-16) the link's requests follow
    call fl_lgone                   ; the things that move down
    push si
    push es
    push ds
    pop es
    cld
    mov di, si
    add si, FST_SIZE
    mov cx, FS_thing + FTH_N * FST_SIZE
    sub cx, si
    rep movsb
    mov cl, FST_SIZE                ; (CX is 0)
    xor al, al
    rep stosb
    pop es
    pop si
    ret

; fl_lgone - THE LINK FOLLOWS THE LIST (2026-12-16, REGULUS-SPEC 19.10.8):
; SI -> a thing DROPPED (AH = 1: the ones after it move down a place) or
; REPLACED (AH = 0). SCR's requests that name a thing by its place - RRSL_PICK
; (a pod taken) and RRSL_SALV's thing form (a field's load) - are applied at
; the END of the next tick, after its things have moved: a request naming
; this thing is dropped, one naming a thing after it moves down with it. The
; owner's report: a field's last load ended (the field dropped) on the tick a
; pod behind it was taken - the pick named the empty place, the pod stood,
; and SCR took its cargo a second time. ES = ours. Keeps all but the flags
fl_lgone:
    push ax
    push bx
    push cx
    push es
    mov ch, ah                      ; CH = 1 dropped, 0 replaced
    mov ax, si
    sub ax, FS_thing - FST_SIZE
    mov bl, FST_SIZE
    div bl
    mov cl, al                      ; CL = the thing + 1
    mov es, [es:rr_ctx + RRC_SCENE]
    mov bx, RRSL + RRSL_PICK
    call .one
    mov bx, RRSL + RRSL_SALV
    call .one
    pop es
    pop cx
    pop bx
    pop ax
    ret
.one:
    mov al, [es:bx]
    cmp al, cl
    jb .x                           ; (none, or a thing before it)
    je .z                           ; (this thing: gone with it)
    cmp al, FSALV_LOCAL
    jae .x                          ; (RRSL_SALV's local object: no thing)
    sub al, ch                      ; (after it: where it moved)
    mov [es:bx], al
    ret
.z:
    mov byte [es:bx], 0
.x:
    ret

; fl_sloads - SI -> a field: CL = (rrsim salv_loads - 1) << 3, TF_LOADS'
; place - (trad >= 10) + tseed's bit 14. Keeps everything else
fl_sloads:
    mov cl, 0
    cmp byte [si + FST_trad], 10
    jb .a
    mov cl, 8
.a:
    test byte [si + FST_tseed + 1], 40h
    jz .b
    add cl, 8
.b:
    ret

; fl_field - rrsim field_born(): the dead enemy's debris FIELD, into the
; first empty thing or over the oldest; the loot rolled, one draw a
; decision: EVERY field has salvage (RR_SIMVER 47), the draw its WHOLE
; salvage, else ONE load (TF_LOADS preset to salv_loads - 1, fl_sloads, once
; trad and tseed are in). Keeps AX; clobbers BX, CX, DX, SI, DI.
fl_field:
    push ax
    call fl_thnew                   ; (its every byte 0: tage too)
    mov bl, [FS_estat + FSS_profile] ; (RR_SIMVER 26: the field and its
    cmp bl, FS_NPROF                ; loot by the dead ship's PROFILE byte,
    jb .m                           ; so a hull of the PROPS reads its own
    mov bl, 0                       ; kind's - the model was, 0..2)
.m:
    xor bh, bh
    mov byte [si + FST_tkind], FTK_FIELD
    mov dl, FTF_SALV
    call fl_draw
    cmp al, [es:fs_salv + bx]       ; under it: the WHOLE field (DH 0),
    cmc                             ; else ONE load (DH 0FFh)
    sbb dh, dh
    call fl_draw
    cmp al, [es:fs_cargo + bx]
    jae .c
    or dl, FTF_CARGO
.c:
    mov [si + FST_tflags], dl
    mov al, [FS_estat + FSS_model]
    mov [si + FST_tsrc], al
    mov ax, [FS_seed]
    mov [si + FST_tseed], ax
    push si                         ; the enemy's place, its nine bytes
    push es                         ; (DF clear: fl_thnew's)
    push ds
    pop es
    lea di, [si + FST_T]
    mov si, FS_P
    mov cx, 9
    rep movsb
    pop es
    pop si
    mov al, [es:fs_frad + bx]
    mov [si + FST_trad], al
    call fl_sloads                  ; (RR_SIMVER 47) ONE load: the others
    and cl, dh                      ; "taken"
    or [si + FST_tflags], cl
    mov byte [si + FST_tloot], 0FFh
    mov ax, [FS_range]
    mov [si + FST_trange], ax
    mov byte [si + FST_tmodel], 0FFh
    or byte [SC_ev2 + 1], FEV2_FIELD >> 8
    test byte [si + FST_tflags], FTF_CARGO
    jz .x
    mov di, FS_thing                ; rrsim kill_pod (RR_SIMVER 33): A KILL'S
.k:                                 ; POD at the field's centre, into the
    cmp byte [di + FST_tkind], 0    ; first EMPTY thing only: the field's
    je .kp                          ; bytes, then its own kind, trad, tloot
    add di, FST_SIZE                ; and model (its flags and age: 0)
    cmp di, FS_thing + FTH_N * FST_SIZE
    jb .k
    jmp short .x
.kp:
    push es
    push ds
    pop es
    mov cx, FST_SIZE
    cld
    rep movsb
    pop es
    sub di, FST_SIZE
    mov byte [di + FST_tkind], FTK_POD
    mov byte [di + FST_tflags], 0
    mov byte [di + FST_trad], FPOD_RAD
    mov al, [FS_etier]              ; (RR_SIMVER 36) LOOT_KILL | the tier
    cmp al, FTIER_MAX               ; (RR_SIMVER 77, 26.18: the END tier
    jbe .kq                         ; reads as tier 7)
    mov al, FTIER_MAX
.kq:
    or al, FLOOT_KILL
    test byte [FS_edisp], FSPAWN_CIVIL  ; (RR_SIMVER 58, 22.15.8) a CIVIL
    jz .kt                          ; ship's: LOOT_CIVIL too (its pod's
    or al, FLOOT_CIVIL              ; cargo the civil table, rrship)
.kt:
    mov [di + FST_tloot], al
    mov byte [di + FST_tmodel], FMDL_POD
.x:
    pop ax
    ret


; =============================================================================
; damage, beams, bolts
; =============================================================================

; fl_armour - rrsim armour_cut: AX = rem (>= 1), BL = armour (not 0) ->
; AX = rem - ((rem x armour) >> 8), one MUL on a hull hit. Never 0: armour
; is under 256, so the cut is under rem (armour_cut's "at least 1" holds by
; arithmetic). Clobbers BX
fl_armour:
    push dx
    push ax
    xor bh, bh
    mul bx                          ; DX:AX = rem x armour (24 bits)
    mov al, ah
    mov ah, dl                      ; >> 8
    mov bx, ax
    pop ax
    sub ax, bx
    pop dx
    ret

; fl_spierce - rrsim slot_pierce and slot_split: BX -> a slot, SI -> its
; owner's stat block -> SC_pierce, SC_split: its MOUNT's (RR_SIMVER 25: the
; slot's flags bit 6, FFK_MOUNT1; 23's took the first mount of its kind).
; Clobbers AX
fl_spierce:
    mov ax, [si + FSS_w + FSW_pierce]
    test byte [bx + FSB_flags], FFK_MOUNT1
    jz .p
    mov ax, [si + FSS_w + FSW_SIZE + FSW_pierce]
.p:
    mov [SC_pierce], ax
    ret

; fl_tier - rrsim enemy_tier on FS_estat, AL = the tier (1..7): hull_max and
; shield_max v + ((v x tier) >> 3), each mount's dmg d + ((d x tier) >> 4) to
; 255, armour + 8 x tier to ARMOUR_MAX. DS = STATE. Clobbers AX BX CX DX
; fl_etfit - rrsim spawn_enemy's FIT BY TIER (RR_SIMVER 36, A5;
; rrship.ENEMY_TIERS, ENEMY_UTIL): the class SC_ecls at the tier FS_etier -
; its mounts cold, its utility's kind (rr_eutil: from tier, kind), and from
; tier 1 each rr_etier row of the class whose tier it has reached copied
; over its mount (the rows in tier order: the last wins). Clobbers AX BX CX
; SI DI
fl_etfit:
    xor ax, ax
    mov [FS_eheat], ax
    mov [FS_eutil], ax              ; (and FS_eutim)
    mov bl, [SC_ecls]
    xor bh, bh
    shl bx, 1
    mov ax, [cs:rr_eutil + bx]      ; AL its from tier (0FFh none), AH the kind
    cmp [FS_etier], al
    jb .u
    mov [FS_eutil], ah
.u:
    cmp byte [FS_etier], 0
    je .x
    mov si, rr_etier
.l:
    mov al, [cs:si]
    cmp al, 0FFh
    je .x
    cmp al, [SC_ecls]
    jne .n
    mov al, [cs:si + 1]
    cmp al, [FS_etier]
    ja .n
    mov di, FS_estat + FSS_w
    cmp byte [cs:si + 2], 0
    je .m
    add di, FSW_SIZE
.m:
    push si
    add si, 3
    mov cx, FSW_SIZE
.c:
    mov al, [cs:si]
    mov [di], al
    inc si
    inc di
    loop .c
    pop si
.n:
    add si, 3 + FSW_SIZE
    jmp short .l
.x:
    ret
%if FS_tyaw != FS_tpitch + 1
 %error "decide clears tpitch and tyaw as a word"
%endif
%if FS_eutim != FS_eutil + 1
 %error "rr_etier's records are FLT's mounts; eutil, eutim a word"
%endif

; fl_tier - rrsim enemy_tier (REGULUS-SPEC 26.6, wave A2): AL = the tier,
; fs_tscale's row scales the preset - hull_max and shield_max x the row's
; /64, each by fl_tsv (RR_SIMVER 70, 26.14: the minimum step), armour + its
; add (to ARMOUR_MAX). A mount's dmg is NOT scaled here since RR_SIMVER 74
; (26.16): the tier scales each hit, fl_dmgt. Keeps DI
fl_tier:
    push di
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ax, fs_tscale
    xchg ax, si                     ; ES:SI -> the row
    mov di, fs_tscale               ; ES:DI -> the field's tier-0 byte
    mov bx, FS_estat + FSS_hull_max
    call .v
    mov bx, FS_estat + FSS_shield_max
    call .v
    mov al, [es:si + 1]             ; armour + the add (SI at dmg's)
    add al, [FS_estat + FSS_armour]
    jc .am
    cmp al, FARMOUR_MAX
    jbe .ak
.am:
    mov al, FARMOUR_MAX
.ak:
    mov [FS_estat + FSS_armour], al
    call fl_tsk                     ; (RR_SIMVER 67, 26.13) the tier's SKILL:
    mov al, [es:bx + FTSK_duty]     ; its duty mask trims the row's turn
    and [FS_estat + FSS_turn_duty], al
    pop di
    ret
.v:                                 ; [BX] = the word scaled, the next field
    mov ax, [bx]
    call fl_tsv
    mov [bx], ax
    inc si
    inc di
    ret

; fl_tsv - rrsim tier_scaled (RR_SIMVER 70, REGULUS-SPEC 26.14; the owner's
; MINIMUM STEP): AX = v, ES:SI -> the tier's scale of the field in
; fs_tscale, ES:DI -> the field's tier-0 byte -> AX. A scale over 64 is
; k_t + max(v, max over j with 64 < s_j <= s_t of (v x s_j >> 6) - k_j),
; k fs_tstep's rank; at or under 64 v x s_t >> 6; at least 1; 0 stays 0.
; Keeps BX SI DI. Clobbers CX DX
fl_tsv:
    or ax, ax
    jz .r
    push bx
    push bp
    push di
    xchg ax, bx                     ; BX = v
    mov cl, [es:si]                 ; CL = s_t
    mov al, cl
    call .f                         ; AX = v x s_t >> 6
    cmp cl, 64
    jbe .fl                         ; a cut: the formula, floored
    mov bp, bx                      ; BP = the max, from v
    mov ch, FTIER_MAX + 1
.j:
    mov al, [es:di]                 ; s_j
    cmp al, 64
    jbe .n
    cmp al, cl
    ja .n
    call .f
    sub al, [es:di + fs_tstep - fs_tscale]
    sbb ah, 0                       ; (v x s_j >> 6) - k_j
    cmp ax, bp
    jle .n
    mov bp, ax
.n:
    add di, 4
    dec ch
    jnz .j
    mov al, [es:si + fs_tstep - fs_tscale]
    xor ah, ah
    add ax, bp                      ; + k_t
.fl:
    or ax, ax
    jnz .k
    inc ax                          ; at least 1
.k:
    pop di
    pop bp
    pop bx
.r:
    ret
.f:                                 ; AX = (BX x AL) >> 6; keeps CX
    xor ah, ah
    mul bx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov al, ah
    mov ah, dl
    ret

; fl_dsplit - rrsim damage()'s SPLIT (RR_SIMVER 27): AX = the hit, BX = the
; shields -> CF clear: the shields hold it, BX = what is left of them; CF
; set: they fall, AX = the HULL's share (before armour; 0 a PALL's x0). With
; SC_split 0 the rule as it was (no MUL); else s = 8 + its high nibble, h =
; 8 + its low (signed): the shields take (dmg x s) >> 3, and if they are 0
; or under it the hull ((dmg x s - 8 x shield) x h) DIV (8 x s) - every
; product under 64K (dmg 255, s and h 15). Keeps CX DX SI DI
fl_dsplit:
    push cx
    mov cl, [SC_split]
    or cl, cl
    jnz .s
    cmp bx, ax
    jb .h0
    sub bx, ax                      ; (CF clear)
    pop cx
    ret
.h0:
    sub ax, bx
    pop cx
    stc
    ret
.s:
    push dx
    push si
    push di
    mov ch, cl
    mov dl, cl
    mov cl, 4
    sar dl, cl
    add dl, 8
    xor dh, dh
    mov si, dx                      ; s
    shl ch, cl
    sar ch, cl
    add ch, 8                       ; h
    mul si                          ; dmg x s (DX 0)
    mov di, ax
    mov cl, 3
    shr ax, cl                      ; ds: the shields' part
    or bx, bx
    jz .hl
    cmp bx, ax
    jb .hl
    sub bx, ax                      ; (CF clear)
    jmp short .x
.hl:
    shl bx, cl
    mov ax, di
    sub ax, bx                      ; dmg x s - 8 x shield (> 0, or 0 at s 0)
    mov bl, ch
    xor bh, bh
    mul bx                          ; x h
    shl si, cl                      ; 8 x s
    jz .z                           ; (s 0: AX is 0 already)
    div si
.z:
    stc
.x:
    pop di
    pop si
    pop dx
    pop cx
    ret

; fl_dmgt - rrsim tier_hit (COMBAT BALANCE PASS 2, RR_SIMVER 74,
; REGULUS-SPEC 26.16: FRACTIONAL DAMAGE): AX = an enemy weapon's hit, its
; preset's points (AH 0) - x fs_tscale's dmg /64 at the enemy's tier, the
; 1/64ths left over carried in FS_pfrac - then fl_dmgp. Keeps CX DX SI DI
fl_dmgt:
    call fl_tsk                     ; ES:BX -> fs_tskill's row; fs_tscale's
    mov bl, [es:bx + fs_tscale - fs_tskill + 2]     ; is etier << 2 too
    mul bl                          ; dmg x s (dmg < 256, s < 256)
    add al, [FS_pfrac]
    adc ah, 0                       ; + the carry
    mov bl, al
    and bl, 63
    mov [FS_pfrac], bl              ; the 1/64ths kept
    push cx
    mov cl, 6
    shr ax, cl                      ; the points
    pop cx
; fl_dmgp / fl_dmge - rrsim damage(st, 0 | 1, AX, SC_pierce, SC_split) ->
; AX = the event bit
fl_dmgp:
    mov bl, [FS_pstat + FSS_shield_delay]
    mov [FS_pdelay], bl
    mov bx, [FS_pshield]
    call fl_dsplit
    jc .h
    mov [FS_pshield], bx
    mov ax, FEV_P_SHIELD
    ret
.h:                                 ; the hull's share: ARMOUR cuts it
    mov bl, [FS_pstat + FSS_armour] ; (RR_SIMVER 22, rrsim armour_cut) - less
    sub bl, [SC_pierce]             ; the hit's PIERCE, none at or below 0
    jbe .p0
    call fl_armour
.p0:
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
    push dx
    mov bl, [FS_estat + FSS_shield_delay]
    mov [FS_edelay], bl
    mov byte [FS_hit_age], 0
    mov bx, [FS_eshield]
    push bx                         ; (RR_SIMVER 61) the shield it held
    call fl_dsplit
    jc .h
    mov [FS_eshield], bx
    pop ax
    sub ax, bx                      ; PRESSURE: the shield's points taken
    mov dx, FEV_E_SHIELD
    jmp short .pr
.h:
    mov bl, [FS_estat + FSS_armour] ; ARMOUR, the enemy's (the tier's, 19.9)
    sub bl, [SC_pierce]             ; less the hit's PIERCE (19.2.1)
    jbe .e0
    call fl_armour
.e0:
    mov word [FS_eshield], 0
    mov bx, [FS_ehull]
    cmp ax, bx
    jbe .k
    mov ax, bx                      ; the hull's share, at most the hull
.k:
    sub [FS_ehull], ax
    pop bx
    add ax, bx                      ; ...and what the shield held
    mov dx, FEV_E_HULL
.pr:                                ; (RR_SIMVER 61, REGULUS-SPEC 26.3) the
%if FPRESS_SH                       ; points taken added to epress,
    push cx                         ; saturating
    mov cl, FPRESS_SH
    shr ax, cl
    pop cx
%endif
    mov bl, [FS_epress]
    xor bh, bh
    add ax, bx
    cmp ax, 255
    jbe .ps
    mov al, 255
.ps:
    mov [FS_epress], al
    xchg ax, dx
    pop dx
    ret

; fl_bdmg - rrsim beam_damage(): SI -> the weapon -> AX
fl_bdmg:
    mov al, [si + FSW_dmg]
fl_bdmga:                           ; (AL = the damage: ARBALEST's loosed)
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

; fl_beam - rrsim beam_hits(d = AX, z = BX, r = [FS_range], hr = CL, area =
; CH) -> CF = 1 a LOCK (a hit). Keeps SI, DI, BP; clobbers AX..DX.
fl_beam:
    or bx, bx
    jle .miss
    push si
    push di
    mov si, ax                      ; d
    mov di, cx                      ; hr, area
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
    mov cx, di
    mul cl                          ; A(r) * hr
    mov cl, 5
    shr ax, cl
    mov cl, ch
    xor ch, ch
    add ax, cx                      ; rapp = (A(r) * hr) >> 5 + area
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
    stc
.m1:                                ; (a miss: CF = 0, the JA's and the JLE's)
    pop di
    pop si
.miss:
    ret

; fl_spawn - rrsim spawn_bolt(): AL = the owner, [SC_spos] -> its position
; (an s24 x 3, in STATE), [SC_vel] its velocity, SI -> the weapon.
; CF = 1: no free bolt. Keeps SI; clobbers AX, BX, DI.
fl_spawn:
    test byte [SC_full], 1          ; (the memo: no free slot this tick)
    jnz .no
    mov bx, FS_bolt
.f:
    cmp byte [bx + FSB_life], 0
    je .got
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .f
    or byte [SC_full], 1
.no:
    stc
    ret
.got:
    mov [bx + FSB_flags], al
    call fl_place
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

; fl_place - BX -> a slot: its position from [SC_spos], its velocity from
; SC_vel. Clobbers AX, DI.
fl_place:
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
    ret

; fl_spawnx - rrsim spawn_special(): a missile or a flare. AL = its flags,
; DL its life, DH its damage, [SC_spos] -> its position, SC_vel its
; velocity: the first free slot, else the BOLT slot with the least life (the
; first of equals). -> BX -> the slot and AH its index, CF = 1: none (nothing
; launched). Keeps SI, DI, DX.
fl_spawnx:
    test byte [SC_full], 2          ; (the memo: no slot to take this tick)
    jz .go
    stc
    ret
.go:
    push di
    push cx
    xor bx, bx                      ; ONE pass: the first free slot, else
    mov ch, 255                     ; the bolt with the least life seen (CH,
    mov di, FS_bolt                 ; BX: none yet)
.s:
    mov cl, [di + FSB_life]
    or cl, cl
    jz .fr
    test byte [di + FSB_flags], FFK_MSL | FFK_FLARE
    jnz .sn
    or bx, bx                       ; (the first bolt: whatever its life,
    jz .sb                          ; under 256)
    cmp cl, ch
    jae .sn
.sb:
    mov ch, cl
    mov bx, di
.sn:
    add di, FSB_SIZE
    cmp di, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .s
    or byte [SC_full], 1            ; none free
    or bx, bx
    jnz .gp
    or byte [SC_full], 2            ; ...and no bolt to take
    pop cx
    pop di
    stc
    ret
.fr:
    mov bx, di
.gp:
    pop cx
.got:
    mov [bx + FSB_flags], al
    call fl_place
    mov [bx + FSB_life], dl
    mov [bx + FSB_dmg], dh
    mov word [bx + FSB_aux], 0
    mov ax, bx                      ; AH = the slot's index
    sub ax, FS_bolt
    push cx
    mov cl, FSB_SIZE
    div cl
    mov ch, al                      ; (RR_SIMVER 74, 26.16) a missile DECOYED
    mov cl, FFK_FSHIFT              ; onto this slot: its pending aim was the
    shl ch, cl                      ; flare that held it - the turn waits
    or ch, FFK_MSL | FFK_DECOY      ; for an aim at what it holds now
    mov di, FS_bolt
.dk:
    mov cl, [di + FSB_flags]
    and cl, FFK_MSL | FFK_DECOY | FFK_FMASK
    cmp cl, ch
    jne .dn
    mov word [di + FSB_aux], 0
.dn:
    add di, FSB_SIZE
    cmp di, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .dk
    pop cx
    mov ah, al
    pop di
    clc
    ret

; fl_decoy - rrsim decoy(): AL = the dropper (0 the player, 1 the enemy), AH
; = the flare's slot. Every live missile chasing the dropper, not decoyed,
; takes ONE draw; under DECOY_CH (the player's flare) or DECOY_E (the
; enemy's, RR_SIMVER 78) it chases the flare. Keeps SI, DI.
fl_decoy:
    mov byte [SC_dch], FDECOY_E     ; (RR_SIMVER 78) the enemy's flare
    or al, al
    jnz .c0
    mov byte [SC_dch], FDECOY_CH    ; (RR_SIMVER 31) the chance: FETCH's for
    push ax                         ; the player's flare
    mov al, FUK_FETCH
    call fl_uslot
    pop ax
    jnc .c0
    mov byte [SC_dch], FUT_DECOY
.c0:
    mov dx, ax
    mov cl, FFK_FSHIFT
    shl dh, cl
    or dh, FFK_DECOY                ; the bits a decoyed missile takes
    mov bx, FS_bolt
.l:
    mov al, [bx + FSB_flags]
    test al, FFK_MSL
    jz .n
    cmp byte [bx + FSB_life], 0
    je .n
    test al, FFK_DECOY
    jnz .n
    and al, FFK_ENEMY
    cmp al, dl
    je .n                           ; the dropper's own
    mov al, [FS_estat + FSS_w + FSW_SIZE + FSW_kind]
    or dl, dl                       ; (RR_SIMVER 30) a TRUE missile takes no
    jz .tr                          ; draw: its owner's alt (the player
    mov al, [FS_pstat + FSS_w + FSW_SIZE + FSW_kind]    ; dropped: the
.tr:                                ; enemy's)
    and al, FWK_FXMASK
    cmp al, FWK_MFX_TRUE << FWK_FXSH
    je .n
    call fl_draw                    ; DRAW
    cmp al, [SC_dch]
    jae .n
    or [bx + FSB_flags], dh
    or word [SC_ev2], FEV2_DECOY
.n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .l
    ret

; fl_cone - rrsim in_cone(): SI -> (x, y, z) words, AL = the shift -> CF = 1
; when z > 0 and max(|x|, |y|) < z SAR AL. Keeps SI, DI, BP.
fl_cone:
    mov cl, al
    mov bx, [si + 4]
    or bx, bx
    jle .o
    sar bx, cl
    mov ax, [si]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, bx
    jae .o
    mov ax, [si + 2]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, bx                      ; (inside: CF = 1; every way to .o
.o:                                 ; has CF = 0)
    ret

; fl_pseek - rrsim player_seek(): step 9b, phase 2, the lock for the alt
; missile, by 3, on the enemy as step 9 saw it (SC_px, SC_py, SC_pz, SC_r)
fl_pseek:
    mov si, FS_pstat + FSS_w + FSW_SIZE
    mov al, [si + FSW_kind]
    and al, FWK_MASK
    cmp al, FWK_MSL
    jne .no
    cmp byte [FS_pammo + 1], 0
    je .no
    mov ah, [si + FSW_range]
    xor al, al
    shr ax, 1
    cmp [SC_r], ax
    jae .no
    mov al, [si + FSW_lead]         ; (RR_SIMVER 25: the cone is the low
    and al, 15                      ; nibble, the turn the high)
    mov si, SC_px
    call fl_cone
    jnc .no
    mov al, [FS_plock]              ; to the missile's own LOCK (its `area`)
    mov ah, [FS_pstat + FSS_w + FSW_SIZE + FSW_area]
    cmp al, ah
    jae .x
    add al, 3
    cmp al, ah
    jb .s
    mov al, ah
    or byte [SC_ev2 + 1], FEV2_LOCK >> 8
.s:
    mov [FS_plock], al
.x:
    ret
.no:
    mov byte [FS_plock], 0
    ret

; fl_eseek - rrsim enemy_seek(): phase 2, the enemy's lock on the player (T)
fl_eseek:
    test byte [FS_flags], FSF_CIVIL ; (RR_SIMVER 49) a civil ship's seeker
    jnz .no                         ; never locks
    mov si, FS_estat + FSS_w + FSW_SIZE
    mov al, [si + FSW_kind]
    and al, FWK_MASK
    cmp al, FWK_MSL
    jne .no
    cmp byte [FS_eammo + 1], 0
    je .no
    mov ah, [si + FSW_range]
    xor al, al
    shr ax, 1
    cmp [FS_range], ax
    jae .no
    mov al, [si + FSW_lead]
    and al, 15
    mov si, FS_T
    call fl_cone
    jnc .no
    mov al, [FS_elock]
    mov ah, [FS_estat + FSS_w + FSW_SIZE + FSW_area]
    cmp al, ah
    jae .x
    add al, 3
    cmp al, ah
    jb .s
    mov al, ah
    or byte [SC_ev2 + 1], FEV2_ELOCK >> 8
.s:
    mov [FS_elock], al
.x:
    ret
.no:
    mov byte [FS_elock], 0
    ret

; fl_eflare - rrsim enemy_flare(): phase 2, a flare at P when a player
; missile chasing the enemy is within FLARE_R of it on every axis
fl_eflare:
    cmp byte [FS_eflare], 0
    je .x
    cmp byte [FS_efcool], 0
    jne .x
    mov bx, FS_bolt
.l:
    mov al, [bx + FSB_flags]
    test al, FFK_MSL
    jz .n
    test al, FFK_ENEMY | FFK_DECOY
    jnz .n
    cmp byte [bx + FSB_life], 0
    je .n
%macro FL_NEAR 2                    ; |slot int - %1| < %2, or on to .n
    mov ax, [bx + FSB_pos + 1 + %1]
    sub ax, [FS_P + 1 + %1]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, %2
    jae .n
%endmacro
    FL_NEAR 0, FFLARE_R
    FL_NEAR 3, FFLARE_R
    FL_NEAR 6, FFLARE_R
    call fl_zero                    ; no velocity...
    mov word [SC_spos], FS_P        ; ...at the enemy's place
    mov al, FFK_ENEMY | FFK_FLARE
    mov dx, FFLARE_LIFE             ; (DH = 0: no damage)
    call fl_spawnx
    jc .x
    dec byte [FS_eflare]
    mov byte [FS_efcool], FFLARE_COOL
    or word [SC_ev2], FEV2_E_FLARE
    mov al, 1
    jmp fl_decoy
.n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .l
.x:
    ret

; fl_zero - SC_spos -> the origin (SC_zero, nine zero bytes, zeroed by
; fl_setup and written by nothing); SC_vel 0
fl_zero:
    xor ax, ax
    mov [SC_vel], ax
    mov [SC_vel + 2], ax
    mov [SC_vel + 4], ax
    mov word [SC_spos], SC_zero
    ret

; fl_pfire - rrsim tick() step 10: mounts 0, 1 on input bits 8, 9, then a
; flare on bit 11
fl_pfire:
    cmp byte [SC_burn], 0           ; (RR_SIMVER 31) COURSER burning: no
    jne .fl                         ; mount is touched
    mov si, FS_pstat + FSS_w
    mov di, FS_pcool
    mov ah, FIN_FIRE1 >> 8
    call .k
    mov si, FS_pstat + FSS_w + FSW_SIZE
    mov di, FS_pcool + 1
    mov ah, FIN_FIRE2 >> 8
    call .k
.fl:
    test byte [SC_inp + 1], FIN_FLARE >> 8
    jz .x
    cmp byte [FS_pflare], 0
    jne .f1
    or byte [SC_ev2 + 1], FEV2_DRY >> 8
    ret
.f1:
    cmp byte [FS_pfcool], 0
    jne .x
    test byte [SC_full], 2          ; (the memo: no slot, nothing dropped)
    jnz .x
    call fl_zero
    mov dx, FFLARE_LIFE             ; (RR_SIMVER 31) FETCH: x FUT_LIFE
    mov al, FUK_FETCH
    call fl_uslot
    jnc .fl1
    mov dl, FFLARE_LIFE * FUT_LIFE
.fl1:
    mov al, FFK_FLARE
    call fl_spawnx
    jc .x
    dec byte [FS_pflare]
    mov byte [FS_pfcool], FFLARE_COOL
    or word [SC_ev2], FEV2_P_FLARE
    xor al, al
    jmp fl_decoy
.k:                                 ; SI -> the mount, DI -> its cooldown,
    mov al, [si + FSW_kind]         ; AH its key's bit (the input's high
    and al, FWK_MASK | FWK_FXMASK   ; byte)
    cmp al, FWK_BEAM | (FWK_FX_DRAW << FWK_FXSH)
    je .draw
    test [SC_inp + 1], ah           ; (the mount's own tests, early)
    jz .x
    cmp byte [di], 0
    jne .x
    mov al, [si + FSW_kind]
    or al, al                       ; (FWK_NONE is 0)
    jz .x
    mov cl, [si + FSW_energy]
    xor ch, ch
    cmp [FS_penergy], cx
    jb .x
    cmp byte [si + FSW_ammo], 0     ; a mount with rounds needs one
    je .ok
    cmp byte [di + FS_pammo - FS_pcool], 0
    jne .ok
    or byte [SC_ev2 + 1], FEV2_DRY >> 8
.x:
    ret
.ok:
    mov ah, al
    and al, FWK_MASK                ; (RR_SIMVER 25: the engine's kind)
    cmp al, FWK_BEAM
    jne .bolt
    and ah, FWK_FXMASK              ; (RR_SIMVER 28: a beam's FX)
    cmp ah, FWK_FX_ARC << FWK_FXSH  ; an ARC fires only on a target inside
    jne .bh                         ; its arc and range
    push cx
    call .arc
    pop cx
    jc .bf
    ret
.bh:
    cmp ah, FWK_FX_HEAT << FWK_FXSH ; (RR_SIMVER 30) a HEAT mount LOCKED
    jne .bf                         ; fires nothing until it is cold
    cmp byte [di + FS_pheat - FS_pcool], FHEAT_MAX
    jae .x
.bf:
    mov al, [si + FSW_cool]
    mov [di], al
    cmp ah, FWK_FX_NOVA << FWK_FXSH ; (RR_SIMVER 30) a NOVA spends ALL the
    jne .be                         ; energy (DX: it, for the damage)
    mov cx, [FS_penergy]
    mov dx, cx
.be:
    sub [FS_penergy], cx
    call .rnd
    cmp ah, FWK_FX_HEAT << FWK_FXSH ; (RR_SIMVER 30) HEAT: `lead` a shot;
    jne .bv                         ; at HEAT_MAX the mount locks (255)
    mov al, [di + FS_pheat - FS_pcool]
    add al, [si + FSW_lead]
    jc .hl
    cmp al, FHEAT_MAX
    jb .hs
.hl:
    mov al, 255
.hs:
    mov [di + FS_pheat - FS_pcool], al
.bv:
    or word [SC_ev], FEV_P_BEAM
    cmp ah, FWK_FX_NOVA << FWK_FXSH
    je .nova
    cmp ah, FWK_FX_ARC << FWK_FXSH  ; ...and hits
    je .hit
    cmp ah, FWK_FX_BURST << FWK_FXSH
    jne .bm
    call .arc
    jc .hit
    ret
.bm:
    test byte [FS_flags], FSF_ENEMY ; (no enemy: at nothing)
    jz .x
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
    mov ch, [si + FSW_area]
    call fl_beam
    jnc .x
.hit:
    call fl_bdmg
.hitd:                              ; AX = the damage
    mov bx, [si + FSW_pierce]       ; (the beam's own pierce and split:
    mov [SC_pierce], bx             ; 19.2.1, RR_SIMVER 27)
    call fl_dmge
    or ax, FEV_P_BEAM_HIT
    or [SC_ev], ax
    ret
.nova:                              ; (RR_SIMVER 30, rrsim nova) DX = the
    mov cl, FNOVA_SH                ; energy it had: energy / 4 + its dmg
    shr dx, cl                      ; (B4, RR_SIMVER 81; / 8 and no dmg
    add dl, [si + FSW_dmg]          ; until), to 255, to the enemy inside
    adc dh, 0                       ; range x 128, and every enemy missile
    or dh, dh                       ; inside it on each axis spent
    jz .nv
    mov dl, 255
.nv:
    push dx
    call fl_nova
    pop ax
    xor ah, ah
    test byte [FS_flags], FSF_ENEMY
    jz .x
    mov bh, [si + FSW_range]
    xor bl, bl
    shr bx, 1
    cmp [SC_r], bx
    jae .x
    jmp short .hitd
.draw:                              ; (RR_SIMVER 30, rrsim player_fire) THE
    mov bx, di                      ; DRAW: held, cool 0 and the energy, it
    add bx, FS_pheat - FS_pcool     ; grows a tick to `lead`, each growing
    mov dl, [bx]                    ; tick spending `energy`; let go with a
    test [SC_inp + 1], ah           ; draw, it is LOOSED
    jz .loose
    cmp byte [di], 0
    jne .x
    cmp dl, [si + FSW_lead]
    jae .x
    mov cl, [si + FSW_energy]
    xor ch, ch
    cmp [FS_penergy], cx
    jb .x
    sub [FS_penergy], cx
    inc byte [bx]
    ret
.loose:
    or dl, dl
    jz .x
    mov byte [bx], 0
    mov al, [si + FSW_cool]
    mov [di], al
    or word [SC_ev], FEV_P_BEAM
    test byte [FS_flags], FSF_ENEMY ; the beam's test
    jz .x
    mov ah, [si + FSW_range]
    xor al, al
    shr ax, 1
    cmp [SC_r], ax
    jae .x
    push dx
    mov ax, [SC_px]
    mov bx, [SC_py]
    xor cx, cx
    call fl_rlen
    mov bx, [SC_pz]
    mov cl, [FS_estat + FSS_hit_radius]
    mov ch, [si + FSW_area]
    call fl_beam
    pop dx
    jnc .x
    mov al, dl                      ; dmg + draw / 3, to 255
    xor ah, ah
    mov bl, 3
    div bl
    add al, [si + FSW_dmg]
    jnc .l1
    mov al, 255
.l1:
    shl dl, 1                       ; pierce: draw x 2, to its own
    jnc .l2
    mov dl, 255
.l2:
    cmp dl, [si + FSW_pierce]
    jbe .l3
    mov dl, [si + FSW_pierce]
.l3:
    mov dh, [si + FSW_split]
    mov [SC_pierce], dx             ; (and SC_split)
    call fl_bdmga
    call fl_dmge
    or ax, FEV_P_BEAM_HIT
    or [SC_ev], ax
    ret
.arc:                               ; rrsim in_arc: CF = 1 when an enemy is
    test byte [FS_flags], FSF_ENEMY ; inside range x 128 and the arc `lead`:
    jz .an                          ; 0 the front hemisphere, 255 all round,
    mov bh, [si + FSW_range]        ; n |x|, |y| < z >> (n - 1). Keeps AX SI
    xor bl, bl                      ; DI; clobbers BX CX DX
    shr bx, 1
    cmp [SC_r], bx
    jae .an
    mov cl, [si + FSW_lead]
    cmp cl, 255
    je .ay
    mov bx, [SC_pz]
    or bx, bx
    jle .an
    or cl, cl
    jz .ay
    dec cl
    shr bx, cl
    mov dx, [SC_px]
    call .ab
    jae .an
    mov dx, [SC_py]
    call .ab
    jae .an
.ay:
    stc
.an:                                ; (CF = 0 on every way here but .ay's)
    ret
.ab:                                ; |DX| against BX, unsigned
    or dx, dx
    jns .ab1
    neg dx
.ab1:
    cmp dx, bx
    ret
.rnd:                               ; a round spent, on a mount with rounds
    cmp byte [si + FSW_ammo], 0
    je .rx
    dec byte [di + FS_pammo - FS_pcool]
.rx:
    ret
.bolt:
    cmp al, FWK_BOLT
    jne .msl
    test byte [SC_full], 1          ; (the memo: no free slot, no bolt)
    jnz .x
    call fl_zero
    mov ah, [si + FSW_speed]
    xor al, al
    add ax, [FS_pspeed]
    mov [SC_vel + 4], ax
    mov ax, di                      ; the player's, its MOUNT in bit 6
    sub al, FS_pcool & 0FFh         ; (FFK_MOUNT1, RR_SIMVER 25)
    ror al, 1
    ror al, 1
    push di
    call fl_spawn
    pop di
    jc .x
    mov al, [si + FSW_cool]
    mov [di], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_penergy], ax
    call .rnd
    or word [SC_ev], FEV_P_BOLT
    ret
.msl:
    mov al, [FS_plock]              ; a missile needs the lock (its own)
    cmp al, [si + FSW_area]
    jae .ml
    or byte [SC_ev2 + 1], FEV2_NOLOCK >> 8
    ret
.ml:
    test byte [SC_full], 2          ; (the memo: no slot, no missile)
    jnz .x
    call fl_zero
    mov ah, [si + FSW_speed]        ; along the nose: (speed << 8) + pspeed
    xor al, al
    add ax, [FS_pspeed]
    mov [SC_vel + 4], ax
    mov al, FFK_MSL | FFK_MOUNT1
    mov dl, [si + FSW_life]
    mov dh, [si + FSW_dmg]
    call fl_spawnx
    jc .x
    mov al, [si + FSW_cool]
    cmp al, FMSL_COOL               ; (RR_SIMVER 76) a launch holds the
    jae .mc                         ; mount MSL_COOL at least
    mov al, FMSL_COOL
.mc:
    mov [di], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_penergy], ax
    dec byte [di + FS_pammo - FS_pcool]
    mov byte [FS_plock], 0
    or word [SC_ev2], FEV2_P_MSL
    mov al, [si + FSW_kind]         ; (RR_SIMVER 30) a PAIR: a second,
    and al, FWK_FXMASK              ; PAIR_DX to the right, while a round
    cmp al, FWK_MFX_PAIR << FWK_FXSH ; and a slot are left (SC_vel, DX kept)
    jne .px
    cmp byte [di + FS_pammo - FS_pcool], 0
    je .px
    xor ax, ax
    mov [SC_ppos], ax
    mov [SC_ppos + 2], ax
    mov [SC_ppos + 4], ax
    mov [SC_ppos + 6], ax
    mov [SC_ppos + 8], al
    mov byte [SC_ppos + 1], FPAIR_DX
    mov word [SC_spos], SC_ppos
    mov al, FFK_MSL | FFK_MOUNT1
    call fl_spawnx
    jc .px
    dec byte [di + FS_pammo - FS_pcool]
.px:
    ret

; fl_nova - rrsim nova() (RR_SIMVER 30): SI -> CORONA's mount: every enemy
; missile with its position inside range x 128 hu on each axis is spent
; (EV2_FIZZLE). Keeps SI DI; clobbers AX BX CX
fl_nova:
    mov ch, [si + FSW_range]
    xor cl, cl
    shr cx, 1
    mov bx, FS_bolt
.l:
    cmp byte [bx + FSB_life], 0
    je .n
    mov al, [bx + FSB_flags]
    and al, FFK_MSL | FFK_ENEMY
    cmp al, FFK_MSL | FFK_ENEMY
    jne .n
    mov ax, [bx + FSB_pos + 1]
    call .ab
    jae .n
    mov ax, [bx + FSB_pos + 4]
    call .ab
    jae .n
    mov ax, [bx + FSB_pos + 7]
    call .ab
    jae .n
    mov byte [bx + FSB_life], 0
    or byte [SC_ev2], FEV2_FIZZLE
.n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .l
    ret
.ab:                                ; |AX| against CX, unsigned
    or ax, ax
    jns .ab1
    neg ax
.ab1:
    cmp ax, cx
    ret

; fl_emp - rrsim emp() (RR_SIMVER 30): BX -> a missile slot that hit. With
; its owner's alt's fx EMP (PALL) the target's shield delay is EMP_DELAY and
; EMP_DRAIN of its energy goes. Keeps BX SI DI; clobbers AX
fl_emp:
    push bx
    push si
    push di
    test byte [bx + FSB_flags], FFK_ENEMY
    mov si, FS_pstat + FSS_w + FSW_SIZE ; the player's missile: the enemy hit
    mov di, FS_edelay
    mov bx, FS_eenergy
    jz .o
    mov si, FS_estat + FSS_w + FSW_SIZE
    mov di, FS_pdelay
    mov bx, FS_penergy
.o:
    mov al, [si + FSW_kind]
    and al, FWK_FXMASK
    cmp al, FWK_MFX_EMP << FWK_FXSH
    jne .x
    mov byte [di], FEMP_DELAY
    mov ax, [bx]
    sub ax, FEMP_DRAIN
    jae .e
    xor ax, ax
.e:
    mov [bx], ax
.x:
    pop di
    pop si
    pop bx
    ret

; fl_courser - rrsim courser (RR_SIMVER 31): CF = 1 it BURNED - COURSER
; fitted, B held, its energy: the energy spent, the speed + accel to
; speed_max x CSPN / CSPD, the latch cleared. Not burning, a speed over
; speed_max falls by accel to it. Clobbers AX BX CX DX
fl_courser:
    mov al, FUK_COURSER
    call fl_uslot
    jnc .n
    test byte [SC_inp + 1], FIN_BURN >> 8
    jz .d
    cmp word [FS_penergy], FUT_CENERGY
    jb .d
    sub word [FS_penergy], FUT_CENERGY
    mov ax, [FS_pstat + FSS_speed_max]
    mov cx, FUT_CSPN
    mul cx
    mov cx, FUT_CSPD
    div cx
    mov dx, [FS_pspeed]
    add dx, [FS_pstat + FSS_accel]
    cmp dx, ax
    jle .c
    mov dx, ax
.c:
    mov [FS_pspeed], dx
    mov byte [FS_thold], 0
    stc
    ret
.d:
    mov ax, [FS_pstat + FSS_speed_max]
    mov dx, [FS_pspeed]
    cmp dx, ax
    jle .n
    sub dx, [FS_pstat + FSS_accel]
    cmp dx, ax
    jge .e
    mov dx, ax
.e:
    mov [FS_pspeed], dx
.n:
    clc
    ret

; fl_thistle - rrsim thistle (RR_SIMVER 31): ready and with its energy, a
; BURST at the first enemy missile chasing you (not decoyed) inside TRANGE
; on every axis, or at the enemy inside TNEAR: the energy, the cooldown, the
; missile killed on a draw under TKILL, TDMG to the enemy. Clobbers AX BX CX
; DX SI
fl_thistle:
    mov al, FUK_THISTLE
    call fl_uslot
    jnc .x
    cmp byte [FS_utim + bx], 0
    jne .x
    cmp word [FS_penergy], FUT_TENERGY
    jb .x
    mov si, FS_bolt
.l:
    cmp byte [si + FSB_life], 0
    je .n
    mov al, [si + FSB_flags]
    and al, FFK_MSL | FFK_ENEMY | FFK_DECOY
    cmp al, FFK_MSL | FFK_ENEMY
    jne .n
    mov ax, [si + FSB_pos + 1]
    call .ab
    jae .n
    mov ax, [si + FSB_pos + 4]
    call .ab
    jae .n
    mov ax, [si + FSB_pos + 7]
    call .ab
    jb .f
.n:
    add si, FSB_SIZE
    cmp si, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .l
    xor si, si
    cmp word [SC_r], FUT_TNEAR
    jae .x
.f:
    sub word [FS_penergy], FUT_TENERGY
    mov byte [FS_utim + bx], FUT_TCOOL
    or si, si
    jz .sh
    call fl_draw                    ; DRAW
    cmp al, FUT_TKILL
    jae .sh
    mov byte [si + FSB_life], 0
    or byte [SC_ev2], FEV2_FIZZLE
.sh:
    cmp word [SC_r], FUT_TNEAR
    jae .x
    mov word [SC_pierce], 0
    mov ax, FUT_TDMG
    call fl_dmge
    or [SC_ev], ax
.x:
    ret
.ab:                                ; |AX| against TRANGE, unsigned
    or ax, ax
    jns .ab1
    neg ax
.ab1:
    cmp ax, FUT_TRANGE
    ret

; fl_uph2 - rrsim util_phase2 (RR_SIMVER 31): a MANTLE's or THISTLE's
; cooldown counts down; a PORTCULLIS ON drains DRAIN energy or goes OFF.
; Clobbers AX BX CL
fl_uph2:
    xor bx, bx
    mov al, [FS_putil]
    call .k
    inc bx
    mov al, [FS_putil]
    mov cl, 4
    shr al, cl
.k:
    and al, 0Fh
    cmp al, FUK_MANTLE
    je .c
    cmp al, FUK_THISTLE
    je .c
    cmp al, FUK_PORTCULLIS
    jne .x
    test byte [FS_utim + bx], FUT_ON
    jz .x
    cmp word [FS_penergy], FUT_DRAIN
    jb .o
    sub word [FS_penergy], FUT_DRAIN
    ret
.o:
    mov byte [FS_utim + bx], 0
    ret
.c:
    cmp byte [FS_utim + bx], 0
    je .x
    dec byte [FS_utim + bx]
.x:
    ret

; fl_tusk - rrsim's ram (RR_SIMVER 31): you take the bump's bite from your
; shields while they hold, else half the RAM on the hull; the enemy the RAM.
; Clobbers AX BX
fl_tusk:
    mov word [SC_pierce], 0
    mov ax, [FS_pshield]
    or ax, ax
    jz .h
    sub ax, FBUMP_DMG
    jae .s
    xor ax, ax
.s:
    mov [FS_pshield], ax
    jmp short .e
.h:
    mov ax, FUT_RAM >> 1
    call fl_dmgp
    or [SC_ev], ax
.e:
    mov ax, FUT_RAM
    call fl_dmge
    or [SC_ev], ax
    ret

; fl_slow - rrsim slower: -> CF clear when the enemy cannot outrun you (its
; speed_max x 8 <= yours x 9), set when it can. Clobbers AX BX CX DX
fl_slow:
    mov ax, [FS_estat + FSS_speed_max]
    mov cl, 3                       ; x 8, its low word (as the MUL's)
    shl ax, cl
    mov bx, ax
    mov ax, [FS_pstat + FSS_speed_max]
    mov cx, 9
    mul cx
    cmp ax, bx
    ret

; fl_jam - decide's jammer (RR_SIMVER 31, rrsim decide) and THE TAIL RULE's
; test (RR_SIMVER 77, REGULUS-SPEC 26.18; fl_slow): an enemy that cannot
; outrun you with its turn_k FHEAVY_K or more is a SLOW HEAVY, SC_jam bit 3
; (RR_SIMVER 80, 26.19), and one that cannot outrun you with you behind it
; (lz < 0) TAILED, bit 2; your PORTCULLIS ON and it inside the REACH bit 0,
; and bit 1 when it also cannot outrun you (it turns). Keeps AX
fl_jam:
    push ax
    push bx
    push cx
    push dx
    call fl_slow
    mov dl, 0
    jb .f                           ; (faster: no bit)
    mov dl, 2                       ; slower: it turns, jammed...
    cmp byte [FS_estat + FSS_turn_k], FHEAVY_K
    jb .h
    mov dl, 0Ah                     ; ...a SLOW HEAVY (its turn_k 4 up)...
.h:
    cmp word [SC_lz], 0
    jge .f
    or dl, 4                        ; ...and with you behind it, TAILED
.f:
    mov [SC_jam], dl
    mov al, FUK_PORTCULLIS
    call fl_uslot
    jnc .n
    test byte [FS_utim + bx], FUT_ON
    jz .n
    cmp word [FS_range], FUT_REACH
    jb .j
.n:
    and byte [SC_jam], 0Ch          ; (not jammed: the tail's, slow's bits alone)
    jmp short .x
.j:
    or byte [SC_jam], 1
.x:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; fl_ecool - rrsim tick_end's ENEMY heat (RR_SIMVER 36): SI -> its heat
; byte, BX -> its mount; phase 2 alone - a HEAT beam's -3 (to 0) under
; HEAT_MAX, LOCKED -1 and cold (0) once it would pass under. Keeps BX SI;
; clobbers AX
fl_ecool:
    mov al, [si]
    or al, al
    jz .x
    mov ah, [bx + FSW_kind]
    and ah, FWK_MASK | FWK_FXMASK
    cmp ah, FWK_BEAM | (FWK_FX_HEAT << FWK_FXSH)
    jne .x
    cmp al, FHEAT_MAX
    jae .l
    sub al, 3
    jae .s
    xor al, al
    jmp short .s
.l:
    je .z
    dec ax
    jmp short .s
.z:
    xor al, al
.s:
    mov [si], al
.x:
    ret

; fl_eutil - rrsim enemy_util (RR_SIMVER 36, A5): phase 2, the enemy's one
; active utility - its timer down; MANTLE, ready, its shields under a
; quarter and with the energy: the player's terms. Clobbers AX
fl_eutil:
    cmp byte [FS_eutim], 0
    je .r
    dec byte [FS_eutim]
    ret
.r:
    cmp byte [FS_eutil], FUK_MANTLE
    jne .x
    mov ax, [FS_estat + FSS_shield_max]
    shr ax, 1
    shr ax, 1
    cmp [FS_eshield], ax
    jae .x
    cmp word [FS_eenergy], FUT_MENERGY
    jb .x
    sub word [FS_eenergy], FUT_MENERGY
    mov ax, [FS_eshield]
    add ax, FUT_MSHIELD
    cmp ax, [FS_estat + FSS_shield_max]
    jbe .s
    mov ax, [FS_estat + FSS_shield_max]
.s:
    mov [FS_eshield], ax
    mov byte [FS_edelay], 0
    mov byte [FS_eutim], FUT_MCOOL
.x:
    ret

; fl_cool - rrsim tick_end's heat (RR_SIMVER 30): SI -> a mount's heat byte,
; BX -> the mount. A HEAT beam's: -1 a tick under HEAT_MAX; LOCKED, one a
; phase-2 tick and cold (0) under it. Keeps BX SI; clobbers AX
fl_cool:
    mov al, [si]
    or al, al
    jz .x
    mov ah, [bx + FSW_kind]
    and ah, FWK_MASK | FWK_FXMASK
    cmp ah, FWK_BEAM | (FWK_FX_HEAT << FWK_FXSH)
    jne .x
    cmp al, FHEAT_MAX
    jb .d
    cmp byte [FS_ph], 2
    jne .x
    cmp al, FHEAT_MAX
    jne .d
    mov byte [si], 0
    ret
.d:
    dec byte [si]
.x:
    ret

; fl_bolts - rrsim tick() step 11: half the slots a tick (0, 2 on even
; ticks, 1, 3 on odd) move two ticks' worth, then a bolt or a missile tests
; its hit (a missile chasing a flare: the flare's), a flare nothing. The
; common case - the shot is 128 hu or more from its target on some axis - is
; decided here in registers; bolt_hit's samples run only inside that box.
fl_bolts:
    mov bp, [FS_pspeed]
    mov bx, FS_bolt                 ; even ticks: slots 0, 2; odd: 1, 3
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
    mov ax, [bx + FSB_vel + 4]      ; z: vel - pspeed (inside s16: a shot
    sub ax, bp                      ; is under 40 hu a tick, a ship 15)
    FL_BMV 2
    mov al, [bx + FSB_life]         ; life -= 2, to 0: at 0 it is dead
    sub al, 2
    jae .lv
    xor al, al
.lv:
    mov [bx + FSB_life], al
    mov al, [bx + FSB_flags]        ; (MOV keeps ZF: the life is 0)
    jnz .live
    test al, FFK_MSL                ; a missile's life ran out
    jz .n
    or byte [SC_ev2], FEV2_FIZZLE
    jmp .n
.live:
    test al, FFK_FLARE | FFK_DECOY
    jz .tg
    test al, FFK_FLARE              ; a flare tests nothing
    jnz .n
    jmp .dec
.tg:
    test byte [FS_flags], FSF_ENEMY ; no enemy: nothing to hit (and none of
    jnz .tg1                        ; its slots is live)
    jmp .n
.tg1:
    mov ah, al
    and ah, FFK_ENEMY | FFK_MSL     ; an enemy missile chasing you: NEAR
    cmp ah, FFK_ENEMY | FFK_MSL
    jne .nr
%macro FL_NR 1
    mov ax, [bx + FSB_pos + 1 + %1]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, FMSL_NEAR
    jae .nr
%endmacro
    FL_NR 0
    FL_NR 3
    FL_NR 6
    or byte [SC_ev2 + 1], FEV2_NEAR >> 8
.nr:
    mov cx, [bx + FSB_pos + 7]      ; R = the shot less its target, z
    test byte [bx + FSB_flags], 1   ; first (the axis a shot flies along):
    jnz .rz                         ; the enemy's: the player, the origin
    sub cx, [FS_P + 7]              ; the player's: the enemy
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
    call .fuse
    call fl_bhit
    pop bx
    jnc .n
    mov byte [bx + FSB_life], 0
    push bx
    push si
    mov si, FS_estat                ; (the enemy's slot: its mount's pierce)
    call fl_spierce
    pop si
    mov al, [bx + FSB_dmg]
    xor ah, ah
    call fl_dmgt                    ; (RR_SIMVER 74, 26.16: at its tier)
    or [SC_ev], ax
    pop bx
    mov ax, FEV2_MSL_P
    jmp short .mh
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
    call .fuse
    call fl_bhit
    pop bx
    jnc .n
    mov byte [bx + FSB_life], 0
    push bx
    push si
    mov si, FS_pstat                ; (the player's slot)
    call fl_spierce
    pop si
    mov al, [bx + FSB_dmg]
    xor ah, ah
    call fl_dmge
    or [SC_ev], ax
    pop bx
    mov ax, FEV2_MSL_E
.mh:                                ; a missile's hit: its own event too
    test byte [bx + FSB_flags], FFK_MSL
    jz .n
    or [SC_ev2], ax
    call fl_emp
.n:
    add bx, 2 * FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jae .x
    jmp .b
.x:
    ret
.fuse:                              ; AL = the target's hit radius: a
    test byte [bx + FSB_flags], FFK_MSL ; missile's fuse is MSL_FUSE, a
    jz .fb                          ; bolt's its MOUNT's `area` (RR_SIMVER
    add al, FMSL_FUSE - FBOLT_FUSE  ; 25), each less fl_bhit's BOLT_FUSE
    ret
.fb:
    push si
    mov si, FS_pstat + FSS_w + FSW_area
    test byte [bx + FSB_flags], FFK_ENEMY
    jz .fo
    mov si, FS_estat + FSS_w + FSW_area
.fo:
    test byte [bx + FSB_flags], FFK_MOUNT1
    jz .fm
    add si, FSW_SIZE
.fm:
    add al, [si]
    sub al, FBOLT_FUSE
    pop si
    ret
.dec:                               ; a missile chasing a flare: the flare
    mov cl, FFK_FSHIFT
    shr al, cl
    and al, 3
    push bx
    call fl_slot
    mov di, bx
    pop bx
    cmp byte [di + FSB_life], 0
    je .n
    test byte [di + FSB_flags], FFK_FLARE
    jz .n
    mov cx, [bx + FSB_pos + 7]
    sub cx, [di + FSB_pos + 7]
    mov ax, cx
    add ax, 127
    cmp ax, 255
    jae .n
    mov si, [bx + FSB_pos + 1]
    sub si, [di + FSB_pos + 1]
    lea ax, [si + 127]
    cmp ax, 255
    jae .n
    mov dx, [bx + FSB_pos + 4]
    sub dx, [di + FSB_pos + 4]
    mov ax, dx
    add ax, 127
    cmp ax, 255
    jae .n
    mov [SC_R], si
    mov [SC_R + 2], dx
    mov [SC_R + 4], cx
    mov ax, [bx + FSB_vel]          ; the flare stays where it was dropped:
    mov [SC_q], ax                  ; dv = vel
    mov ax, [bx + FSB_vel + 2]
    mov [SC_q + 2], ax
    mov ax, [bx + FSB_vel + 4]
    mov [SC_q + 4], ax
    push bx
    push di
    mov al, FFLARE_FUSE - FBOLT_FUSE
    call fl_bhit
    pop di
    pop bx
    jnc .n
    mov byte [bx + FSB_life], 0     ; the missile spent on it, and the flare
    mov byte [di + FSB_life], 0
    or byte [SC_ev2], FEV2_FIZZLE
    jmp .n

; fl_bhit - rrsim bolt_hit(): [SC_R] the bolt less the target (integer
; words), [SC_q] ONE tick's relative displacement (8.8; the step is two
; ticks, so the four samples are dv SAR 9 apart), AL = the target's
; hit radius (BOLT_FUSE is added here). CF = 1 hit.
fl_bhit:
    xor ah, ah
    add ax, FBOLT_FUSE
    mov [SC_hr], ax
    mov bx, ax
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
    mov ax, bx                      ; (BX = SC_hr)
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
.hit:                               ; (CF = 1: the JB's)
    pop bp
    ret

; =============================================================================
; fl_reortho - rrsim reortho(), stage AL = cyc & 15 (0..10), on the set at DX:
; FS_X (the enemy's X, Y, Z) or FS_WX (W: RR_SIMVER 8) - three contiguous
; vectors. No stage over three multiplies; a dot product or a norm carried
; in FS_rtmp
; =============================================================================
fl_reortho:
    cmp al, 8
    jae .z
    mov si, dx
    lea di, [si + 6]
    test al, 2                      ; 2, 3, 6, 7: Y's turn
    jz .ab
    xchg si, di
.ab:
    cmp al, 4
    jae fl_norm
    test al, 1
    jnz .u
    mov ax, [si]                    ; 0, 2: e = a.b >> 14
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
    mov [FS_rtmp], bx
    ret
.u:                                 ; 1, 3: a[c] -= e b[c] >> 15
%macro FL_UNSK 1
    mov ax, [FS_rtmp]
    imul word [di + %1]
    shl ax, 1
    rcl dx, 1
    sub [si + %1], dx
%endmacro
    FL_UNSK 0
    FL_UNSK 2
    FL_UNSK 4
    ret
.z:                                 ; 8, 9, 10: Z[c] = X x Y, a component
    sub al, 8
    cbw
    shl ax, 1
    mov bx, ax                      ; BX = 2 c
    add ax, 2
    cmp ax, 6
    jb .i
    sub ax, 6
.i:
    mov si, ax                      ; SI = 2 ((c + 1) % 3)
    add ax, 2
    cmp ax, 6
    jb .j
    sub ax, 6
.j:
    mov di, ax                      ; DI = 2 ((c + 2) % 3)
    add si, dx                      ; (both on the set's base)
    add di, dx
    add bx, dx
    mov ax, [si]                    ; Z[c] = (X[i] Y[j] - X[j] Y[i]) >> 14
    imul word [di + 6]
    mov cx, ax
    mov bp, dx
    mov ax, [di]
    imul word [si + 6]
    sub cx, ax
    sbb bp, dx
    shl cx, 1
    rcl bp, 1
    shl cx, 1
    rcl bp, 1
    mov [bx + 12], bp
    ret

; fl_norm - rrsim reortho() stages 4..7: SI -> X or Y. 4, 6: rtmp = f =
; (49152 - (|v|^2 >> 14)) >> 1; 5, 7: v = v * f >> 14
fl_norm:
    test al, 1
    jnz .m0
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
    mov [FS_rtmp], bx
    ret
.m0:
    mov cx, 3
.m:
    mov ax, [si]
    mov bx, [FS_rtmp]
    call fl_mul14
    mov [si], ax
    inc si
    inc si
    loop .m
    ret

; =============================================================================
; fl_tspawn - rrsim take_spawn() and spawn_enemy() (RR_SIMVER 8): the NAV
; block's pending spawn record (db 1, db ship, db AI profile, db faction, 3 x
; dw its place in hu, db its PILOT: RR_SIMVER 24) -> the enemy, every field
; of it afresh, its pilot in FS_epilot; the record's first byte cleared; a
; FIGHT BEGUN (RRST_FIGHTS: 12.8.1). A ship or a profile out of the presets
; is 0. DS = STATE, ES = ours. Clobbers everything but DS, ES.
; =============================================================================
fl_tspawn:
    mov byte [FSIM_NAV + FSIM_SPAWN], 0
    cld
    mov al, [FSIM_NAV + FSIM_SPAWN + 1]
    xor ah, ah                      ; THE CLASS (RR_SIMVER 42, rrsim
    or al, al                       ; enemy_class): the ship byte is the
    jns .c                          ; class NAV's ladder picked; its bit 7
    mov ah, [FSIM_NAV + FSIM_SPAWN + 3] ; (FSPAWN_LIV) its faction's LIVERY,
    and ah, 15                      ; the faction byte's low four bits, kept
    shl ah, 1                       ; as RRSOL_LIV's bits (11.6.3)
    shl ah, 1
.c:
    mov [FS_elivery], ah
    mov dh, al                      ; (bit 6 FSPAWN_END, RR_SIMVER 77, 26.18:
    and al, FSPAWN_CMASK            ; DH the ship byte to the tier)
    cmp al, FS_NSHIP
    jb .s
    xor al, al
.s:
    mov [SC_ecls], al               ; (RR_SIMVER 36: its fit by tier)
    mov ah, FSS_SIZE
    mul ah
    add ax, fs_eship0
    mov si, ax
    mov bl, [FSIM_NAV + FSIM_SPAWN + 2]
    mov al, bl                      ; (RR_SIMVER 49, REGULUS-SPEC 22.15.2) THE
    and al, FSPAWN_CIVIL | FSPAWN_FIGHTS ; DISPOSITION: profile bits 5-6 and
    mov ah, [FSIM_NAV + FSIM_SPAWN + 3] ; the faction's low four bits
    and ah, 15
    or al, ah
    mov [FS_edisp], al
    and bl, FSPAWN_PMASK            ; (bit 7 the PARLEY's, 6-5 the civil's)
    test dh, FSPAWN_END             ; (RR_SIMVER 77, 26.18) AN END SHIP:
    jz .pe                          ; its row's own profile
    mov bl, [es:si + FSS_profile]
.pe:
    push ds
    push es
    push ds
    push es
    pop ds                          ; DS = ours, ES = STATE: the presets in
    pop es
    mov di, FS_estat
    mov cx, FSS_SIZE
    rep movsb
    mov al, bl
    cmp al, FS_NPROF
    jb .p
    xor al, al
.p:
    mov ah, FSP_SIZE
    mul ah
    add ax, fs_prof0
    mov si, ax
    mov di, FS_prof
    mov cx, FSP_SIZE
    rep movsb
    pop es
    pop ds
    mov al, [FSIM_NAV + FSIM_SPAWN + 3] ; THE TIER RULE (RR_SIMVER 23, 19.9):
    mov cl, FSPAWN_TSH              ; the node's danger tier, the faction
    shr al, cl                      ; byte's top bits, scales the preset -
    test dh, FSPAWN_END             ; (RR_SIMVER 77, 26.18) AN END SHIP:
    jz .te                          ; THE END TIER, S, and it
    mov al, FTIER_END               ; never flees (every END fight is won or
    mov byte [FS_prof + FSP_flee_shift], 0  ; lost, 25.8)
.te:
    mov [FS_etier], al              ; (RR_SIMVER 36) after the row's FIT BY
    call fl_etfit                   ; TIER, kept, with its utility
    mov al, [FS_etier]              ; (wave A2: TIER_SCALE's row, tier 0 a
    call fl_tier                    ; row like any other)
    cmp byte [FS_etier], FEXT_TIER  ; (RR_SIMVER 74, 26.16) THE EXTENSION
    jb .xt1                         ; twice as long from EXT_TIER...
    call fl_slow                    ; ...but a SLOW HEAVY's (RR_SIMVER 80,
    jb .xt2                         ; 26.19: one that cannot outrun you,
    cmp byte [FS_estat + FSS_turn_k], FHEAVY_K  ; its turn_k FHEAVY_K up)
    jae .xt1
.xt2:
    shl byte [FS_prof + FSP_extend_t], 1
.xt1:
    mov ax, [FS_estat + FSS_shield_max]
    mov [FS_eshield], ax
    mov ax, [FS_estat + FSS_hull_max]
    mov [FS_ehull], ax
    mov ax, [FS_estat + FSS_energy_max]
    mov [FS_eenergy], ax
    mov al, [FS_estat + FSS_w + FSW_ammo]
    mov ah, [FS_estat + FSS_w + FSW_SIZE + FSW_ammo]
    mov [FS_eammo], ax
    mov al, [FS_estat + FSS_flares]
    mov [FS_eflare], al
    xor ax, ax
    mov [FS_ecool], ax              ; the enemy afresh, by words: ecool;
    mov [FS_edelay], ax             ; edelay, ai;
    mov [FS_ai_timer], ax           ; ai_timer, tpitch;
    mov [FS_tyaw], ax               ; tyaw, side;
    mov [FS_elock], ax              ; elock, efcool;
    mov [FS_far_timer], ax
    mov [FS_epress], ax             ; (and ecommit)
    mov [FS_ppark], al
%if FS_ai != FS_edelay + 1 || FS_tpitch != FS_ai_timer + 1 || FS_side != FS_tyaw + 1 || FS_efcool != FS_elock + 1 || FS_ecommit != FS_epress + 1 || FAI_APPROACH != 0
 %error "fl_tspawn clears the enemy's bytes in pairs"
%endif
    and byte [FS_flags], ~(FSF_CIVIL | FSF_CLOSE) & 0FFh ; (RR_SIMVER 57: not close)
    test byte [FSIM_NAV + FSIM_SPAWN + 2], FSPAWN_CIVIL ; A CIVIL SHIP (RR_SIMVER
    jz .nv                          ; 49, REGULUS-SPEC 22.15): it cruises and
    mov byte [FS_ai], FAI_CIVIL     ; never fires first - no fight begun
    or byte [FS_flags], FSF_CIVIL
    jmp short .np
.nv:
    test byte [FSIM_NAV + FSIM_SPAWN + 2], FSPAWN_PARLEY ; THE PARLEY (RR_SIMVER
    jz .np                          ; 38, REGULUS-SPEC 20.8): it holds, hails
    mov byte [FS_ai], FAI_HOLD
    mov byte [FS_ai_timer], FPARLEY_T
.np:
    mov di, FS_P                    ; P = place << 8: the fractions 0
    mov si, FSIM_NAV + FSIM_SPAWN + 4
    mov cx, 3
.pp:
    mov byte [di], 0
    mov ax, [si]
    mov [di + 1], ax
    add di, 3
    inc si
    inc si
    loop .pp
    mov di, FS_X                    ; X, Y, Z = -x, y, -z: along -z, at us
    mov cl, 9                       ; (CX is 0)
    xor ax, ax
.zx:
    mov [di], ax
    inc di
    inc di
    loop .zx
    mov [FS_T], ax
    mov [FS_T + 2], ax
    mov [FS_T + 4], ax
    mov [FS_E], ax
    mov [FS_E + 2], ax
    mov ah, 16384 >> 8
    mov [FS_Y + 2], ax              ; 16384
    neg ax
    mov [FS_X], ax                  ; -16384
    mov [FS_Z + 4], ax
    mov ax, [FS_estat + FSS_speed_max]
    mov bx, ax
    sar bx, 1
    sar bx, 1
    sub ax, bx                      ; its cruise
    mov [FS_espeed], ax
    mov [FS_ewant], ax
    neg ax                          ; E = mul14(espeed, Z), Z = (0, 0, -1)
    mov [FS_E + 4], ax
    mov byte [FS_hit_age], 255
    mov ax, [FS_P + 1]
    mov bx, [FS_P + 4]
    mov cx, [FS_P + 7]
    call fl_rlen
    mov [FS_range], ax
    mov al, [FSIM_NAV + FSIM_SPAWN + FSPAWN_PILOT]  ; WHO FLIES IT (RR_SIMVER
    mov [FS_epilot], al             ; 24, 12.8.1): the record's pilot, kept
    or byte [FS_flags], FSF_ENEMY   ; while it is present
    cmp byte [FS_ai], FAI_HOLD      ; (a PARLEY's fight begins when its hold
    jae .x                          ; ends: START means combat engaged, 20.8;
                                    ; a CIVIL ship's at its provocation, 22.15)
    inc word [RRST_FIGHTS]          ; A FIGHT BEGUN: a spawn, and only a spawn
.x:
    ret                             ; (12.8.1) - a Skirmish's, an interception's

; fl_despawn - rrsim despawn(): no enemy and none of its slots. DS = STATE
fl_despawn:
    and byte [FS_flags], ~(FSF_ENEMY | FSF_CIVIL | FSF_CLOSE) & 0xFF
    xor ax, ax
    mov [FS_plock], al
    mov [FS_elock], al
    mov [FS_epilot], al             ; (RR_SIMVER 24) nobody in the TGT well
    mov [FS_far_timer], ax
    mov [FS_range], ax
    mov bx, FS_bolt
.b:
    test byte [bx + FSB_flags], FFK_ENEMY
    jz .n
    mov [bx + FSB_life], al
.n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .b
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
    mov byte [SC_nosed], 0
    mov cx, ax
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
    ; (RR_SIMVER 61, REGULUS-SPEC 26.2-26.4) the tier's record and the
    ; decision's counters: the commitment down, the pressure's LEAK, the
    ; player's PARKED count; SC_firm (PRESSED past its resolve), SC_park
    call fl_ait                     ; ES:BX -> fs_ait's row
    cmp byte [FS_ecommit], 0
    je .k0
    dec byte [FS_ecommit]
.k0:
    test byte [FS_cyc], FPRESS_MASK
    jnz .k1
    sub byte [FS_epress], FPRESS_DECAY
    jnc .k1
    mov byte [FS_epress], 0
.k1:
    mov ax, [FS_pspeed]
    cwd
    xor ax, dx
    sub ax, dx                      ; |pspeed|
    mov dx, [FS_pstat + FSS_speed_max]
    mov cl, FPARK_SH
    sar dx, cl
    cmp ax, dx
    mov al, 0
    jae .k2
    mov al, [FS_ppark]
    inc al                          ; (to 255)
    jnz .k2
    dec al
.k2:
    mov [FS_ppark], al
    mov al, [FS_epress]
    cmp al, [es:bx + FAIT_resolve]
    cmc
    sbb al, al
    mov [SC_firm], al
    xor al, al
    mov ah, [es:bx + FAIT_park_t]
    or ah, ah
    jz .k3
    cmp [FS_ppark], ah
    jb .k3
    mov al, [es:bx + FAIT_park_mode]
.k3:
    mov [SC_park], al
    mov al, [FS_ai]
    mov [SC_ai], al
    call fl_jam                     ; (RR_SIMVER 31) THE JAMMER: SC_jam
    test byte [FS_flags], FSF_CIVIL ; (RR_SIMVER 49, 22.15.2) THE PROVOCATION:
    jz .cv                          ; a civil ship DAMAGED (hit_age reset) is
    mov al, [FS_hit_age]            ; civil no longer - it fights back or flees
    cmp al, [FS_prof + FSP_hit_mem]
    jae .cv
    and byte [FS_flags], ~FSF_CIVIL & 0FFh
    or byte [FS_flags], FSF_PROV
    mov al, FAI_FLEE
    test byte [FS_edisp], FSPAWN_FIGHTS
    jz .cl
    inc word [RRST_FIGHTS]          ; (it FIGHTS BACK: a fight begun, START)
    mov al, FAI_APPROACH
    jmp short .cf
.cl:
    mov byte [FS_ai_timer], FLEAVE_T
.cf:
    mov [SC_ai], al
.cv:
    mov al, [SC_ai]
    cmp al, FAI_FLEE                ; hull low: flee
    je .fl
    test byte [SC_jam], 2           ; (a runner that TURNS does not flee)
    jnz .fl
    mov cl, [FS_prof + FSP_flee_shift]
    or cl, cl
    jz .fl
    mov ax, [FS_estat + FSS_hull_max]
    shr ax, cl
    cmp [FS_ehull], ax
    jae .fl
    cmp byte [SC_firm], 0           ; (RR_SIMVER 61: only PRESSED, 26.3)
    je .fl
    mov byte [SC_ai], FAI_FLEE
    mov al, [FS_prof + FSP_jump_t]
    mov [FS_ai_timer], al
.fl:
    cmp byte [SC_ai], FAI_FLEE      ; (RR_SIMVER 31) held inside the reach,
    jne .fl2                        ; it TURNS and fights
    test byte [SC_jam], 2
    jz .fl2
    mov byte [SC_ai], FAI_APPROACH
.fl2:
    ; (RR_SIMVER 61, 26.3) TURN AND FIGHT: in BREAK or EVADE, hit within
    ; hit_mem, under its resolve, its commitment out: ONE DRAW under its
    ; tier's turnback turns it back to ATTACK, this decision - not in a
    ; BREAK's straight extension (RR_SIMVER 74, 26.16: the extension HELD)
    mov al, [SC_ai]
    cmp al, FAI_EVADE
    je .tb
    cmp al, FAI_BREAK
    jne .tx
    mov al, [FS_ai_timer]
    cmp al, [FS_prof + FSP_extend_t]
    jbe .tx
.tb:
    call fl_ait
    mov bl, [es:bx + FAIT_turnback]
    or bl, bl
    jz .tx
    mov al, [FS_hit_age]
    cmp al, [FS_prof + FSP_hit_mem]
    jae .tx
    mov al, [SC_firm]
    or al, [FS_ecommit]
    jnz .tx
    call fl_draw
    cmp al, bl
    jae .tx
    call fd_toatk
.tx:
    ; (RR_SIMVER 61, 26.4) THE PARKED PLAYER: STRAFE a CIRCLE in place of
    ; APPROACH and ATTACK; BORESIGHT and STANDOFF an ATTACK for a CIRCLE
    mov al, [SC_park]
    or al, al
    jz .px
    mov ah, [SC_ai]
    cmp ah, FAI_CIRCLE
    ja .px
    cmp ah, FAI_BREAK
    je .px
    cmp al, FPM_STRAFE
    jne .pb
    cmp ah, FAI_CIRCLE
    je .px
    mov al, 1
    cmp word [SC_lx], 0
    jge .ps
    mov al, -1
.ps:
    mov [FS_side], al
    mov byte [SC_ai], FAI_CIRCLE
    jmp short .px
.pb:
    cmp ah, FAI_CIRCLE
    jne .px
    call fd_toatk
.px:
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
    dw fd_approach, fd_attack, fd_break, fd_circle, fd_evade, fd_flee, fd_hold
    dw fd_civil

fd_civil:                           ; (RR_SIMVER 49) A CIVIL SHIP: on its
    call fd_slow                    ; heading, a quarter of its top speed - no
    mov [FS_ewant], ax              ; steer, nothing fired
    jmp fd_end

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
    xor di, di                      ; DI = the yaw: 1, 0 or -1
    cmp ax, dx
    jg .yp
    cmp ax, si
    jge .y0
    dec di
    dec di
.yp:
    inc di
.y0:
    xor ax, ax                      ; AL = the pitch, the same way
    cmp bx, dx
    jg .pp
    cmp bx, si
    jge .p0
    dec ax
    dec ax
.pp:
    inc ax
.p0:
    mov bx, di
    mov ah, bl
    mov [FS_tpitch], ax             ; (and FS_tyaw: one word)
    or cx, cx
    jg .x
    or al, ah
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
    call fd_toatk
    jmp fd_end
.b:
    cmp word [SC_lz], 0             ; lz < 0 and r < break_r * 16
    jge .x
    test byte [SC_jam], 4           ; (RR_SIMVER 77, 26.18) not TAILED: a
    jnz .x                          ; slower ship turns at you
    mov al, [FS_prof + FSP_break_r]
    xor ah, ah
    mov cl, 4
    shl ax, cl
    cmp [SC_r], ax
    jae .x
    mov byte [SC_ai], FAI_BREAK
    mov al, [FS_prof + FSP_extend_t]
    mov [FS_ai_timer], al
    mov word [FS_tpitch], 0         ; (and FS_tyaw)
.x:
    jmp fd_end

fd_attack:
    mov al, [SC_park]               ; (RR_SIMVER 61, 26.4) the parked
    cmp al, FPM_STANDOFF            ; player's answers
    je fd_stand
    cmp al, FPM_BORESIGHT
    je fd_bore
    call fd_steerl
    call fd_cruise
    cmp byte [SC_wide], 0
    je .w
    call fd_slow
.w:
    mov [FS_ewant], ax
    test byte [SC_jam], 4           ; (RR_SIMVER 77, 26.18) TAILED: the run
    jnz .k                          ; kept, its clock held
    dec byte [FS_ai_timer]
.k:
    mov al, [FS_prof + FSP_break_r]
    xor ah, ah
    mov cl, 3
    shl ax, cl                      ; break_r * 8
    cmp [SC_r], ax
    jae .c2
    test byte [SC_jam], 8           ; (RR_SIMVER 80, 26.19) a SLOW HEAVY
    jnz .c2                         ; keeps its nose on you
    cmp word [SC_pz], 0             ; the enemy ahead of you...
    jle .c2
    cmp word [SC_lz], 0             ; ...and you ahead of it: the noses
    jg fd_brkend                    ; OPPOSED (26.18)
.c2:
    shr ax, 1                       ; break_r * 4
    cmp [SC_r], ax
    jb fd_brkend
    cmp byte [FS_ai_timer], 0
    je fd_brkend
fd_evd:                             ; nosed, hit, PRESSED and its
    cmp byte [SC_nosed], 0          ; commitment out (RR_SIMVER 61): ONE
    je .x                           ; DRAW under evade_ch - EVADE
    mov al, [FS_hit_age]
    cmp al, [FS_prof + FSP_hit_mem]
    jae .x
    cmp byte [SC_firm], 0
    je .x
    cmp byte [FS_ecommit], 0
    jne .x
    call fl_draw
    cmp al, [FS_prof + FSP_evade_ch]
    jae .x
    mov byte [SC_ai], FAI_EVADE
    mov al, [FS_prof + FSP_evade_t]
    mov [FS_ai_timer], al
.x:
    jmp fd_end
fd_brkend:
    call fd_breakd
    jmp fd_end

fd_bore:                            ; BORESIGHT (26.4): ATTACK at a quarter
    call fd_steerl                  ; of top speed down the nose, BREAK only
    call fd_slow                    ; inside break_r x 4
    mov [FS_ewant], ax
    call fd_b4
    jb fd_brkend
    jmp short fd_evd

fd_stand:                           ; STANDOFF (26.4): at it, holding at
    call fd_steerl                  ; attack_r x 64, a quarter of top speed
    mov al, [FS_prof + FSP_attack_r] ; past it
    xor ah, ah
    mov cl, 6
    shl ax, cl
    xor bx, bx
    cmp [SC_r], ax
    jbe .w
    call fd_slow
    xchg ax, bx
.w:
    mov [FS_ewant], bx
fd_b4end:
    call fd_b4
    jb fd_brkend
    jmp fd_end

fd_strafe:                          ; STRAFE (26.4): a CIRCLE at hold_r whose
    mov al, [FS_prof + FSP_hold_r]  ; steer is the player while it is inside
    xor ah, ah                      ; the fire cone, the offset outside it
    mov cl, 6
    shl ax, cl
    cmp [SC_r], ax
    jbe .in
    call fd_steerl
    mov ax, [FS_estat + FSS_speed_max]
    jmp short .w
.in:
    call fl_tol
    mov si, FS_T
    call fl_cone
    jnc .off
    call fd_steerl
    jmp short .cr
.off:
    call fd_coff
.cr:
    call fd_cruise
.w:
    mov [FS_ewant], ax
    jmp short fd_b4end

fd_b4:                              ; -> CF: the range under break_r x 4
    mov al, [FS_prof + FSP_break_r]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    cmp [SC_r], ax
    ret

fd_toatk:                           ; ATTACK, its timer afresh
    mov byte [SC_ai], FAI_ATTACK
    mov al, [FS_prof + FSP_attack_t]
    mov [FS_ai_timer], al
    ret

; fl_ait - ES:BX -> the enemy's AIT record (RR_SIMVER 61, rrsim ait_row):
; fs_ait's row of its spawn tier
fl_ait:
    mov bl, [FS_etier]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, fs_ait
    ret

; fl_tsk - (RR_SIMVER 67, REGULUS-SPEC 26.13) ES:BX -> the enemy's
; fs_tskill row (its etier's, 4 bytes, FTSK_*). Keeps everything else
fl_tsk:
    mov bl, [FS_etier]
    and bx, 15                      ; (RR_SIMVER 77: 0..8, the END tier S)
    shl bx, 1
    shl bx, 1
    add bx, fs_tskill
    ret

; fl_miss - (RR_SIMVER 67, REGULUS-SPEC 26.13; rrsim evaded, evade_ch) a
; beam that would hit: m = the tier's miss + (the player's EVASION >>
; ev_sh), at most ev_max; the evasion |pspeed| x k >> 2, k 1..4 the
; bearing's sine in quarters (l = max + min / 2 of |Px|, |Py| against
; |Pz|), + (|pspeed| x turn_rate) >> (turn_k + EV_JK) while a pitch or a
; yaw is held - x 2 with JINK (the player block's profile bit FPSP_JINK,
; RR_SIMVER 72). m > 0: ONE DRAW; CF = 1 it MISSED. Keeps SI DI
fl_miss:
    call fl_tsk
    mov ax, [FS_P + 1]              ; |Px|, |Py|, |Pz| (hu)
    call .abs
    xchg ax, cx
    mov ax, [FS_P + 4]
    call .abs
    cmp ax, cx                      ; AX = max, CX = min
    jae .m
    xchg ax, cx
.m:
    shr cx, 1
    add cx, ax                      ; l (unsigned: < 48K)
    mov ax, [FS_P + 7]
    call .abs                       ; z
    mov dx, ax
    shr dx, 1
    cmp cx, dx                      ; l < z >> 1: k 1
    mov dx, 1
    jb .k
    inc dx
    cmp cx, ax                      ; l < z: 2
    jb .k
    inc dx
    shr cx, 1
    cmp cx, ax                      ; l >> 1 < z: 3, else 4
    jb .k
    inc dx
.k:
    mov ax, [FS_pspeed]
    call .abs
    push ax                         ; |pspeed|
    mul dx
    shr ax, 1
    shr ax, 1                       ; e = (|pspeed| x k) >> 2
    xchg ax, cx
    pop ax
    test byte [SC_inp], FIN_PITCH_UP | FIN_PITCH_DN | FIN_YAW_L | FIN_YAW_R
    jz .nj
    mov dl, [FS_pstat + FSS_turn_rate]
    xor dh, dh
    mul dx                          ; DX:AX = |pspeed| x turn_rate
    push cx
    mov cl, [FS_pstat + FSS_turn_k]
    add cl, FEV_JK
    xor ch, ch
.j:
    shr dx, 1
    rcr ax, 1
    loop .j
    pop cx
    add cx, ax                      ; + the jink (< 64K: 4,200 x 255 >> 8)
.nj:
    mov ax, cx
    mov cl, [es:bx + FTSK_ev_sh]
    shr ax, cl
    test byte [FS_pstat + FSS_profile], FPSP_JINK
    jz .nk                          ; (RR_SIMVER 72, 15.10.3) JINK: the
%rep FJINK_SH                       ; evasion term << FJINK_SH (x 4: RR_SIMVER
    shl ax, 1                       ; 73, 26.15)
%endrep
.nk:
    mov cl, [es:bx + FTSK_miss]
    xor ch, ch
    add ax, cx
    mov cl, [es:bx + FTSK_ev_max]
    cmp ax, cx
    jbe .c
    mov ax, cx
.c:
    or ax, ax                       ; 0: no draw, a hit
    jz .x
    xchg ax, cx
    call fl_draw                    ; DRAW
    cmp ax, cx
.x:                                 ; (the OR's CF = 0)
    ret
.abs:
    or ax, ax
    jns .a
    neg ax
.a:
    ret

; fl_tol - AL = its fire cone's shift: the profile's fire_tol, or its tier's
; aim_sh when smaller (RR_SIMVER 61). Clobbers BX
fl_tol:
    call fl_ait
    mov al, [FS_prof + FSP_fire_tol]
    cmp al, [es:bx + FAIT_aim_sh]
    jbe .x
    mov al, [es:bx + FAIT_aim_sh]
.x:
    ret

fd_break:
    mov ax, [FS_estat + FSS_speed_max]
    mov [FS_ewant], ax              ; (26.18's hold of a TAILED ship's
    dec byte [FS_ai_timer]          ; extension gone, RR_SIMVER 80, 26.19)
    mov al, [FS_ai_timer]
    cmp al, [FS_prof + FSP_extend_t]
    ja .s
    mov word [FS_tpitch], 0         ; (and FS_tyaw)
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
    cmp byte [SC_park], FPM_STRAFE  ; (RR_SIMVER 61, 26.4)
    je fd_strafe
    call fd_coff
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
    test byte [SC_jam], 8           ; (RR_SIMVER 80, 26.19) a SLOW HEAVY
    jz .b                           ; outside break_r x 4 turns at you
    call fd_b4
    jae .a
.b:
    call fd_breakd
    jmp short .x
.t:
    cmp byte [FS_ai_timer], 0
    jne .x
.a:
    call fd_toatk
.x:
    jmp fd_end

fd_coff:                            ; the CIRCLE's steer:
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
    jmp fl_steer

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
    jmp fd_end                      ; (near since RR_SIMVER 58's flee_held)

fd_hold:                            ; (RR_SIMVER 38) THE PARLEY: at you, to a
    call fd_steerl                  ; stop inside HOLD_HU, nothing fired (not
    mov ax, [FS_estat + FSS_speed_max] ; FIRING); its patience out, or hit:
    cmp word [SC_r], FHOLD_HU       ; it engages
    jae .w
    xor ax, ax
.w:
    mov [FS_ewant], ax
    dec byte [FS_ai_timer]
    jz .e
    mov al, [FS_hit_age]
    cmp al, [FS_prof + FSP_hit_mem]
    jae fd_end
.e:
    mov byte [SC_ai], FAI_APPROACH
    inc word [RRST_FIGHTS]          ; (the fight begins: START)
    jmp fd_end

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
    test byte [SC_jam], 1           ; (RR_SIMVER 31) jammed: the countdown
    jnz fd_end                      ; paused, not reset
    cmp word [SC_r], FESCAPE_HU     ; (RR_SIMVER 58, 17.8.4) flee_held: a
    jae .go                         ; runner FLEEING A FIGHT (below its flee
    test byte [FS_edisp], FSPAWN_CIVIL  ; line) is held, its countdown
    jz .ln                          ; paused, with you inside ESCAPE_HU - and
    test byte [FS_flags], FSF_CIVIL ; (RR_SIMVER 86, 17.8.4.1) a PROVOKED
    jz fd_end                       ; civil (spawned civil, civil no longer)
.ln:                                ; whatever its hull
    mov cl, [FS_prof + FSP_flee_shift]
    or cl, cl
    jz .go
    mov ax, [FS_estat + FSS_hull_max]
    shr ax, cl
    cmp [FS_ehull], ax
    jb fd_end
.go:
    cmp byte [FS_ai_timer], 0
    je .j
    dec byte [FS_ai_timer]
    jmp short fd_end
.j:
    mov byte [FS_result], FRES_E_ESCAPED
    or byte [SC_ev + 1], FEV_E_JUMP >> 8

fd_end:                             ; recalled when it strays too far
    mov al, [SC_ai]
    cmp al, FAI_FLEE
    je .s
    cmp al, FAI_APPROACH
    je .s
    cmp al, FAI_HOLD                ; (nor a parley's hold, nor a civil
    jae .s                          ; ship's cruise)
    mov dl, [FS_prof + FSP_recall_r]
    xor dh, dh
    mov cl, 6
    shl dx, cl
    cmp [SC_r], dx
    jbe .s
    mov al, FAI_APPROACH
    mov [SC_ai], al
.s:                                 ; (AL = SC_ai)
    cmp al, [FS_ai]
    je .k                           ; state is COMMITTED to
    call fl_ait
    mov ah, [es:bx + FAIT_commit_t]
    mov [FS_ecommit], ah
.k:
    mov [FS_ai], al
    ret

; =============================================================================
; fl_efire - rrsim enemy_try_fire(): T in the block -> AX = events (its
; EV2_* into SC_ev2)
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
    cmp byte [si + FSW_ammo], 0     ; a mount with rounds needs one
    je .am
    cmp byte [di + FS_eammo - FS_ecool], 0
    je .nx
.am:
    mov al, dl                      ; (RR_SIMVER 36, A5) a HEAT beam LOCKED
    and al, FWK_MASK | FWK_FXMASK   ; fires nothing until it is cold
    cmp al, FWK_BEAM | (FWK_FX_HEAT << FWK_FXSH)
    jne .am2
    cmp byte [di + FS_eheat - FS_ecool], FHEAT_MAX
    jae .nx
.am2:
    cmp al, FWK_BEAM | (FWK_FX_ARC << FWK_FXSH)
    jne .am3
    mov al, [si + FSW_lead]         ; (RR_SIMVER 36) an ARC: the turret's
    call fl_earc                    ; arc in place of the profile's cone,
    jnc .nx                         ; and it hits
    jmp .beam
.am3:
    and dl, FWK_MASK                ; (RR_SIMVER 25: the engine's kind)
    cmp dl, FWK_MSL
    je .msl
    push si                         ; a bolt or a beam: the player in the
    mov si, FS_T                    ; profile's cone (RR_SIMVER 61: or the
    call fl_tol                     ; tier's, when wider)
    call fl_cone
    pop si
    jnc .nx
    mov al, [si + FSW_kind]         ; (masked: RR_SIMVER 25)
    and al, FWK_MASK
    cmp al, FWK_BOLT
    je .bolt
    jmp .beam
.nx:
    add si, FSW_SIZE
    inc di
    cmp di, FS_ecool + 2
    jb .l
    xor ax, ax
    ret
.msl:                               ; the lock (its own), then ONE DRAW
    mov al, [FS_elock]              ; under msl_ch
    cmp al, [si + FSW_area]
    jb .nx
    call fl_draw
    mov ah, al
    call fl_ait                     ; (RR_SIMVER 61) under msl_ch + the
    mov al, [FS_prof + FSP_msl_ch]  ; tier's msl_add, at most 255
    add al, [es:bx + FAIT_msl_add]
    jnc .m1
    mov al, 255
.m1:
    cmp ah, al
    jae .nx
    push di
    mov ax, [FS_P + 1]              ; A = -P: at the player itself
    neg ax
    mov [SC_A], ax
    mov bx, [FS_P + 4]
    neg bx
    mov [SC_A + 2], bx
    mov cx, [FS_P + 7]
    neg cx
    mov [SC_A + 4], cx
    call fl_rlen
    call fl_aimv
    mov word [SC_spos], FS_P
    mov al, FFK_ENEMY | FFK_MSL | FFK_MOUNT1
    mov dl, [si + FSW_life]
    mov dh, [si + FSW_dmg]
    call fl_spawnx
    pop di
    jc .nx
    call .spend
    cmp byte [di], FMSL_COOL        ; (RR_SIMVER 76) a launch holds the
    jae .mk                         ; mount MSL_COOL at least
    mov byte [di], FMSL_COOL
.mk:
    dec byte [di + FS_eammo - FS_ecool]
    mov byte [FS_elock], 0
    or word [SC_ev2], FEV2_E_MSL
    mov al, [si + FSW_kind]         ; (RR_SIMVER 36) a PAIR: a second,
    and al, FWK_FXMASK              ; PAIR_DX to the side, while a round
    cmp al, FWK_MFX_PAIR << FWK_FXSH    ; and a slot are left (SC_vel kept)
    jne .mx
    cmp byte [di + FS_eammo - FS_ecool], 0
    je .mx
    mov ax, [FS_P]                  ; at P + (PAIR_DX << 8) on x
    mov [SC_ppos], ax
    mov ax, [FS_P + 2]
    mov [SC_ppos + 2], ax
    mov ax, [FS_P + 4]
    mov [SC_ppos + 4], ax
    mov ax, [FS_P + 6]
    mov [SC_ppos + 6], ax
    mov al, [FS_P + 8]
    mov [SC_ppos + 8], al
    add word [SC_ppos + 1], FPAIR_DX
    mov word [SC_spos], SC_ppos
    mov al, FFK_ENEMY | FFK_MSL | FFK_MOUNT1
    mov dl, [si + FSW_life]
    mov dh, [si + FSW_dmg]
    call fl_spawnx
    jc .mx
    dec byte [di + FS_eammo - FS_ecool]
.mx:
    xor ax, ax
    ret
.spend:                             ; its cooldown and energy
    mov al, [si + FSW_cool]
    mov [di], al
    mov al, [si + FSW_energy]
    xor ah, ah
    sub [FS_eenergy], ax
    ret
.rnd:                               ; ...and a round, on a mount with rounds
    cmp byte [si + FSW_ammo], 0
    je .rx
    dec byte [di + FS_eammo - FS_ecool]
.rx:
    ret
.bolt:
    test byte [SC_full], 1          ; no free bolt: rrsim's spawn_bolt fails
    jnz .nfx                        ; after the aim, which changes nothing,
    mov bx, FS_bolt                 ; so it is not worked out (the memo:
.fs:                                ; rrsim free_bolt)
    cmp byte [bx + FSB_life], 0
    je .fr
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .fs
    or byte [SC_full], 1
.nfx:
    jmp .nx
.fr:
    push di
    mov ax, [FS_P + 1]              ; A = (-Px, -Py, lead - Pz)
    neg ax
    mov [SC_A], ax
    mov ax, [FS_P + 4]
    neg ax
    mov [SC_A + 2], ax
    mov ax, [SC_r]                  ; lead = (pspeed * (r >> lead)) >> 8
    mov cl, [si + FSW_lead]
    shr ax, cl
    imul word [FS_pspeed]
    mov cl, ah
    mov ch, dl
    call fl_elat                    ; (RR_SIMVER 61) + the LATERAL lead
    sub cx, [FS_P + 7]
    mov [SC_A + 4], cx
    mov ax, [SC_A]
    mov bx, [SC_A + 2]
    call fl_rlen
    call fl_aimv
    mov word [SC_spos], FS_P
    mov ax, di                      ; the enemy's, its MOUNT in bit 6
    sub al, FS_ecool & 0FFh         ; (FFK_MOUNT1, RR_SIMVER 25)
    ror al, 1
    ror al, 1
    or al, FFK_ENEMY
    call fl_spawn
    pop di
    jc .nx
    call .spend
    call .rnd
    mov ax, FEV_E_BOLT
    ret
.beam:                              ; it fires; the area says whether it hit
    call .spend
    call .rnd
    mov dl, [si + FSW_kind]         ; DL = the kind and its effect
    and dl, FWK_MASK | FWK_FXMASK
    cmp dl, FWK_BEAM | (FWK_FX_HEAT << FWK_FXSH)
    jne .bh
    mov al, [di + FS_eheat - FS_ecool]
    add al, [si + FSW_lead]
    jc .bl
    cmp al, FHEAT_MAX
    jb .bs
.bl:
    mov al, 255
.bs:
    mov [di + FS_eheat - FS_ecool], al
.bh:
    cmp dl, FWK_BEAM | (FWK_FX_ARC << FWK_FXSH)
    je .bhit
    push si
    mov ax, [FS_T]
    mov bx, [FS_T + 2]
    xor cx, cx
    call fl_rlen
    mov bx, [FS_T + 4]
    mov cl, [FS_pstat + FSS_hit_radius]
    mov ch, [si + FSW_area]
    call fl_beam
    pop si
    mov ax, FEV_E_BEAM
    jnc .bx
.bhit:
    call fl_miss                    ; (RR_SIMVER 67, 26.13) it may miss
    mov ax, FEV_E_BEAM
    jc .bx
    mov ax, [si + FSW_pierce]       ; (the beam's own pierce and split:
    mov [SC_pierce], ax             ; 19.2.1, RR_SIMVER 27)
    call fl_bdmg
    call fl_dmgt                    ; (RR_SIMVER 74, 26.16: at its tier)
    or ax, FEV_E_BEAM | FEV_E_BEAM_HIT
.bx:
    ret

; fl_elat - (RR_SIMVER 61, REGULUS-SPEC 26.2; rrsim enemy_try_fire) THE
; LATERAL LEAD: CX = the lead along z, SI -> the bolt mount. A tier whose
; `lead` is 1, the player holding a pitch or a yaw (SC_inp): q = min(256,
; turn_rate x (r >> the mount's lead) >> (turn_k + 2)), lat = (CX x q) >> 8
; added to SC_A's x (yaw right +, left -) and y (pitch up +, down -).
; Keeps CX SI DI
fl_elat:
    test byte [SC_inp], 0Fh
    jz .x
    call fl_ait
    cmp byte [es:bx + FAIT_lead], 0
    je .x
    push cx
    mov ax, [SC_r]
    mov cl, [si + FSW_lead]
    shr ax, cl
    mov bl, [FS_pstat + FSS_turn_rate]
    xor bh, bh
    mul bx                          ; DX:AX = turn_rate x flight
    mov cl, [FS_pstat + FSS_turn_k]
    add cl, 2
    xor ch, ch
.s:
    shr dx, 1
    rcr ax, 1
    loop .s
    or dx, dx
    jnz .c
    cmp ax, 256
    jbe .k
.c:
    mov ax, 256
.k:
    pop cx
    imul cx                         ; DX:AX = lead x q
    mov al, ah
    mov ah, dl                      ; lat
    mov bl, [SC_inp]
    test bl, FIN_YAW_R
    jz .y1
    add [SC_A], ax
.y1:
    test bl, FIN_YAW_L
    jz .y2
    sub [SC_A], ax
.y2:
    test bl, FIN_PITCH_UP
    jz .y3
    add [SC_A + 2], ax
.y3:
    test bl, FIN_PITCH_DN
    jz .x
    sub [SC_A + 2], ax
.x:
    ret

; fl_earc - rrsim in_arc on the enemy's T (RR_SIMVER 36): AL = the arc (its
; `lead`: 0 the front hemisphere, 255 all round, n the cone n - 1) -> CF = 1
; inside. Keeps SI DI BP; clobbers AX BX CX DX
fl_earc:
    cmp al, 255
    je .y
    or al, al
    jnz .c
    cmp word [FS_T + 4], 0
    jle .n                          ; (CF = 0: the CMP with 0)
.y:
    stc
.n:
    ret
.c:
    dec ax
    push si
    mov si, FS_T
    call fl_cone
    pop si
    ret

; fl_aimq - rrsim aimq(): AX = a length, SI -> the weapon -> AX = q =
; (speed << 14) DIV max(1, AX), 0FFFFh where the DIV would not fit (speed
; SAR 2 >= the length). Clobbers BX, DX.
fl_aimq:
    or ax, ax
    jnz .r
    inc ax
.r:
    mov bx, ax
    mov dl, [si + FSW_speed]
    xor dh, dh
    xor ax, ax
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    cmp dx, bx                      ; (a quotient past 16 bits: the length
    jb .dv                          ;  is under a quarter of the speed)
    mov ax, 0FFFFh
    ret
.dv:
    div bx
    ret

; FL_AIM c - AX = (SC_A[c] * BP) SAR 6, BP read unsigned (the 8086's IMUL
; corrected for a q past 7FFFh)
%macro FL_AIM 1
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
%endmacro

; fl_aimv - AX = rlen(SC_A), SI -> the weapon: SC_vel = (SC_A * q) SAR 6, the
; turret's aim (a vector of the weapon's speed toward SC_A). Keeps SI, DI.
fl_aimv:
    call fl_aimq
    push bp
    mov bp, ax
    FL_AIM 0
    mov [SC_vel], ax
    FL_AIM 1
    mov [SC_vel + 2], ax
    FL_AIM 2
    mov [SC_vel + 4], ax
    pop bp
    ret

; =============================================================================
; fl_msteer - rrsim tick() step 11a: ONE missile's steer a cycle, in two
; halves. Phase 0: the first live missile at or after slot mnext (round
; robin) takes its aim (aux = q); phase 1: that slot (mslot) turns.
; =============================================================================
fl_msteer:
    mov al, [FS_ph]
    or al, al
    jnz .t
    mov byte [FS_mslot], 0FFh       ; phase 0: from mnext, round the slots
    mov al, [FS_bolt + FSB_flags]   ; (no slot has held a missile since it
    or al, [FS_bolt + FSB_SIZE + FSB_flags]     ; was a bolt's or a flare's:
    or al, [FS_bolt + 2 * FSB_SIZE + FSB_flags] ; nothing to scan)
    or al, [FS_bolt + 3 * FSB_SIZE + FSB_flags]
    test al, FFK_MSL
    jz .x
    mov al, [FS_mnext]
    mov cl, al
    call fl_slot
    mov ch, 4
.a:
    test byte [bx + FSB_flags], FFK_MSL
    jz .an
    cmp byte [bx + FSB_life], 0
    jne .got
.an:
    add bx, FSB_SIZE
    inc cx
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .w
    mov bx, FS_bolt
    xor cl, cl
.w:
    dec ch
    jnz .a
    ret
.got:
    and cl, 3
    mov [FS_mslot], cl
    inc cx
    and cl, 3
    mov [FS_mnext], cl
    jmp fl_maim
.t:
    cmp al, 1
    jne .x
    mov al, [FS_mslot]
    cmp al, 0FFh
    je .x
    call fl_slot
    test byte [bx + FSB_flags], FFK_MSL
    jz .x
    cmp byte [bx + FSB_life], 0
    jne fl_mturn
.x:
    ret

; fl_slot - AL = a slot's index (0..3) -> BX -> it, out of a table through
; ES (this module's, as everywhere in the tick). Keeps everything else.
fl_slot:
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov bx, [es:fl_slots + bx]
    ret
fl_slots:
%assign FLN 0
%rep FSIM_NBOLT
    dw FS_bolt + FLN * FSB_SIZE
 %assign FLN FLN + 1
%endrep

; fl_lockt - rrsim lock_t(): SI -> an alt mount -> AH = the count its seeker
; locks at - a missile's own (its `area`, RR_SIMVER 25), else LOCK_T.
; Keeps the rest
fl_lockt:
    mov ah, [si + FSW_kind]
    and ah, FWK_MASK
    cmp ah, FWK_MSL
    mov ah, FLOCK_T
    jne .x
    mov ah, [si + FSW_area]
.x:
    ret

; fl_mwpn - BX -> a missile -> SI -> its owner's alt mount (its speed)
fl_mwpn:
    mov si, FS_pstat + FSS_w + FSW_SIZE
    test byte [bx + FSB_flags], FFK_ENEMY
    jz .x
    mov si, FS_estat + FSS_w + FSW_SIZE
.x:
    ret

; fl_md - rrsim msl_d(): BX -> a missile -> SC_A = its target less its
; position (ints, 16-bit differences); CF = 1: none (its flare is gone).
; Keeps BX, SI.
fl_md:
    mov al, [bx + FSB_flags]
    test al, FFK_DECOY
    jz .o
    mov cl, FFK_FSHIFT              ; its flare: the slot in bits 4-5
    shr al, cl
    and al, 3
    push bx
    call fl_slot
    mov di, bx
    pop bx
    cmp byte [di + FSB_life], 0
    je .no
    test byte [di + FSB_flags], FFK_FLARE
    jz .no
    mov ax, [di + FSB_pos + 1]
    mov cx, [di + FSB_pos + 4]
    mov dx, [di + FSB_pos + 7]
    jmp short .d
.o:
    xor cx, cx                      ; the enemy's: the player, the origin
    xor dx, dx
    test al, FFK_ENEMY
    mov ax, cx
    jnz .d
    mov ax, [FS_P + 1]              ; the player's: the enemy
    mov cx, [FS_P + 4]
    mov dx, [FS_P + 7]
.d:
    sub ax, [bx + FSB_pos + 1]
    mov [SC_A], ax
    sub cx, [bx + FSB_pos + 4]
    mov [SC_A + 2], cx
    sub dx, [bx + FSB_pos + 7]
    mov [SC_A + 4], dx
    clc
    ret
.no:
    stc
    ret

; fl_maim - rrsim msl_aim(): BX -> the missile: aux = q
fl_maim:
    call fl_md
    jc .x
    push bx
    mov ax, [SC_A]
    mov bx, [SC_A + 2]
    mov cx, [SC_A + 4]
    call fl_rlen
    pop bx
    call fl_mwpn
    push bx
    call fl_aimq
    pop bx
    mov [bx + FSB_aux], ax
.x:
    ret

; fl_mturn - rrsim msl_turn(): BX -> the missile: vel toward (D * aux) SAR 6
; by at most (speed << 8) >> MSL_TURN an axis (terminal, q >= MSL_QTERM: by
; speed << 8); aux = 0
fl_mturn:
    mov ax, [bx + FSB_aux]
    or ax, ax
    jz .x
    mov word [bx + FSB_aux], 0
    push ax
    call fl_md
    pop ax
    jc .x
    push bp
    mov bp, ax                      ; q
    call fl_mwpn
    mov ah, [si + FSW_speed]
    xor al, al
    cmp bp, FMSL_QTERM
    jae .tm                         ; terminal: a full re-aim
    mov cl, [si + FSW_lead]         ; the missile's own TURN (RR_SIMVER 25:
    shr cl, 1                       ; its lead's high nibble)
    shr cl, 1
    shr cl, 1
    shr cl, 1
    shr ax, cl
.tm:
    mov di, ax                      ; a: the most an axis moves
%macro FL_MT 1
    FL_AIM %1                       ; want
    sub ax, [bx + FSB_vel + 2 * (%1)]   ; dv = want - vel, to +-a
    cmp ax, di
    jle %%a
    mov ax, di
%%a:
    neg di
    cmp ax, di
    jge %%b
    mov ax, di
%%b:
    neg di
    add [bx + FSB_vel + 2 * (%1)], ax
%endmacro
    FL_MT 0
    FL_MT 1
    FL_MT 2
    pop bp
.x:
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
..@fl_oflg     equ $ - 1                   ; 5.4): | RRSF_ILACE | RRSF_FACET, the backdrop's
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
    ; --- object 0: the enemy, unless it is absent, dead or gone ---------
    mov byte [es:RRSC_NOBJ], 0
    call fl_fxhull                  ; RR_SIMVER 10: a ship just killed - its
    or si, si                       ; hull, white, for EX_HULL ticks, at its
    jz .en                          ; field's place
    lea bx, [si + FST_T]
    mov al, [si + FST_tsrc]
    mov dx, [si + FST_trange]
    mov di, FS_X
    mov ch, [FS_elivery]            ; (RR_SIMVER 42: its paint, 11.6.3)
    jmp short .o0
.en:
    test byte [FS_flags], FSF_ENEMY
    jz .pod
    mov al, [FS_result]
    cmp al, FRES_WON
    je .pod
    cmp al, FRES_E_ESCAPED
    je .pod
    mov bx, FS_P
    mov al, [FS_estat + FSS_model]
    mov dx, [FS_range]
    mov di, FS_X
    mov ch, [FS_elivery]
    jmp short .o0
.pod:                               ; THE POD (RR_SIMVER 33, 19.10): no enemy
    mov si, FS_thing                ; object and no hull shown - the first
.pd:                                ; TK_POD thing inside POD_DRAW, its place,
    cmp byte [si + FST_tkind], FTK_POD  ; its model, the basis W (as an area
    jne .pn                         ; station's: a pod does not turn)
    mov dx, [si + FST_trange]
    cmp dx, FPOD_DRAW
    jb .pg
.pn:
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .pd
    jmp .lines
.pg:
    lea bx, [si + FST_T]
    mov al, [si + FST_tmodel]
    mov di, FS_WX
    mov ch, 0                       ; (a pod: as authored)
.o0:
    mov byte [es:RRSC_NOBJ], 1
    mov [es:RRSC_OBJ + RRSO_MODEL], al
    mov [es:RRSC_OBJ + RRSO_RANGE], dx
    mov [es:RRSC_OBJ + RRSO_LEVEL], ch  ; the livery (RRSOL_LIV) alone: one
                                    ; mesh a model (RR_ABI 188, no LOD)
    ; view space is y DOWN and so is a compiled model's own frame
    ; (tools/rrmodel.py): centre (x, -y, z); the model's axes in view
    ; X' = (Xx, -Xy, Xz), Y' = -(Yx, -Yy, Yz), Z' = (Zx, -Zy, Zz)
    mov ax, [bx + 1]
    mov [es:RRSC_OBJ + RRSO_CENTRE], ax
    mov ax, [bx + 4]
    neg ax
    mov [es:RRSC_OBJ + RRSO_CENTRE + 2], ax
    mov ax, [bx + 7]
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
%macro FL_B 3                       ; view basis word %1 = %3 * state word
    mov ax, [di + %2]               ; DI + %2 (DI: X, or W for a pod)
 %if %3 < 0
    neg ax
 %endif
    mov [es:RRSC_OBJ + RRSO_BASIS + (%1) * 2], ax
%endmacro
    FL_B 0, 0, 1
    FL_B 1, 2, -1
    FL_B 2, 4, 1
    FL_B 3, 6, -1
    FL_B 4, 8, 1
    FL_B 5, 10, -1
    FL_B 6, 12, 1
    FL_B 7, 14, -1
    FL_B 8, 16, 1
%if FS_Y != FS_X + 6 || FS_Z != FS_X + 12 || FS_WY != FS_WX + 6 || FS_WZ != FS_WX + 12
 %error "FRAME's basis: X, Y, Z and W's rows one after another"
%endif
.lines:
    call fl_area                    ; the area's backdrop (or its station)
    ; --- the lines (rrsim frame_publish): the crosshair, then the live
    ; slots, then the beams; and the marks: the missiles and the flares
    xor ax, ax
    mov [SC_nl], ax
    mov [es:RRSC_NMARK], al
    mov [es:RRSC_NFIELD], al
    mov [SC_pdie], al
    or ax, [SC_vw]
    jnz .lv0
    jmp .ld
.lv0:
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
    jne .b0
    jmp .bn
.b0:
    test byte [si + FSB_flags], FFK_FLARE
    jz .b1
    mov ax, [si + FSB_pos + 1]      ; a flare: a mark, and a three-pixel bar
    mov bx, [si + FSB_pos + 4]
    mov cx, [si + FSB_pos + 7]
    call fl_proj
    jc .bn
    mov [SC_mk], ax
    mov [SC_mk + 2], bx
    mov [SC_mk + 4], ax
    mov [SC_mk + 6], bx
    mov ax, RRMK_FLARE | FL_INKFL << 8
    test byte [si + FSB_flags], FFK_ENEMY
    jz .fe
    or al, RRMK_ENEMY
.fe:
    call fl_mark
%if FL_MKLINES
    mov ax, [SC_mk]
    dec ax
    mov [es:di], ax
    add ax, 2
    mov [es:di + 4], ax
    mov ax, [SC_mk + 2]
    mov [es:di + 2], ax
    mov [es:di + 6], ax
    mov word [es:di + 8], FL_INKFL
    add di, RRSC_LINESZ
    inc word [SC_nl]
%endif
    jmp .bn
.b1:
    mov ax, [si + FSB_pos + 1]      ; the head...
    mov bx, [si + FSB_pos + 4]
    mov cx, [si + FSB_pos + 7]
    call fl_gun
    call fl_proj
    jnc .h0
    jmp .bn
.h0:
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
    test byte [si + FSB_flags], FFK_MSL
    jz .adv
    mov ah, al                      ; a missile: a mark of its line
    mov al, RRMK_MSL
    test byte [si + FSB_flags], FFK_ENEMY
    jz .me
    or al, RRMK_ENEMY
.me:
    push ax
    mov ax, [es:di]
    mov [SC_mk], ax
    mov ax, [es:di + 2]
    mov [SC_mk + 2], ax
    mov ax, [es:di + 4]
    mov [SC_mk + 4], ax
    mov ax, [es:di + 6]
    mov [SC_mk + 6], ax
    pop ax
    call fl_mark
%if FL_MKLINES == 0
    jmp short .bn
%endif
.adv:
    add di, RRSC_LINESZ
    inc word [SC_nl]
.bn:
    add si, FSB_SIZE
    cmp si, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jae .be0
    jmp .b
.be0:
    call fl_nvsee                   ; (RR_SIMVER 85) a NOVA seen: SC_nvf
    ; --- the beams fired since the last packet: the player's from the
    ; view's lower corners to the enemy when it LOCKED, else to the
    ; crosshair (its true aim, the nose); the enemy's from itself to the
    ; lower edge's centre when it hit, else along its own aim (fl_ebeam)
    test byte [SC_fev], FEV_P_BEAM | FEV_E_BEAM
    jnz .bm
    jmp .th
.bm:
    mov ax, [FS_P + 1]
    mov bx, [FS_P + 4]
    mov cx, [FS_P + 7]
    call fl_proj
    mov [SC_ex], ax
    mov [SC_ey], bx
    sbb ax, ax
    inc ax
    mov [SC_epj], ax                ; 1: the enemy is on the view
    test byte [SC_fev], FEV_P_BEAM
    jz .be
    test byte [SC_nvf], 1           ; (RR_SIMVER 85) a NOVA's look is its
    jnz .be                         ; burst (fl_fthings), not two lines
    mov al, [FS_pstat + FSS_w + FSW_kind]   ; (RR_SIMVER 28) a GUN draws
    and al, FWK_MASK | FWK_GUN              ; dots: the lines need a beam
    cmp al, FWK_BEAM                        ; that is not one
    je .bg
    mov al, [FS_pstat + FSS_w + FSW_SIZE + FSW_kind]
    and al, FWK_MASK | FWK_GUN
    cmp al, FWK_BEAM
    jne .be
.bg:
    mov ax, [SC_x0]
    mov bx, [SC_y0]
    test byte [SC_fev + 1], FEV_P_BEAM_HIT >> 8
    jz .bp
    cmp byte [SC_epj], 0
    je .bp
    mov ax, [SC_ex]
    mov bx, [SC_ey]
.bp:
    mov [SC_tx], ax
    mov [SC_ty], bx
    mov bx, [SC_vh]
    dec bx
    mov cx, FL_INKPB
    mov si, FS_pstat + FSS_w        ; (RR_ABI 79, A4; plan 1.4) the beams
    mov dl, 2                       ; that are not guns all HEAT - VIGIL
.hl:                                ; held, CRESSET - ONE line, its lower
    mov al, [si + FSW_kind]         ; corner alternating shot by shot
    mov ah, al
    and al, FWK_MASK | FWK_GUN
    cmp al, FWK_BEAM
    jne .hn
    and ah, FWK_MASK | FWK_FXMASK
    cmp ah, FWK_BEAM | (FWK_FX_HEAT << FWK_FXSH)
    jne .b2
.hn:
    add si, FSW_SIZE
    dec dl
    jnz .hl
    mov ax, [SC_vw]
    shr ax, 1
    shr ax, 1
    test byte [SC_vside], 1
    jz .hv
    neg ax
    add ax, [SC_vw]
.hv:
    xor byte [SC_vside], 1
    call fl_bline
    jmp short .be
.b2:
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
    jz .th
    cmp byte [SC_epj], 0
    je .th
    call fl_egun                    ; guns only: their dots
    jz .th                          ; instead (fl_fdots)
    test byte [SC_fev + 1], FEV_E_BEAM_HIT >> 8
    jz .em
    mov ax, [SC_x0]
    mov [SC_tx], ax
    mov ax, [SC_vh]
    dec ax
    mov [SC_ty], ax
    jmp short .eb
.em:
    push di
    push es
    call fl_ebeam
    pop es
    pop di
.eb:
    mov ax, [SC_ex]
    mov bx, [SC_ey]
    mov cx, FL_INKEB
    call fl_bline
.th:
    call fl_fdots                   ; RR_SIMVER 28: the guns' dots
    call fl_fthings                 ; RR_SIMVER 10: explosions, fields, and
                                    ; the player's own death
    call fl_pip                     ; THE LEAD PIP (13.7): the last mark
.ld:
    mov al, [SC_nl]
    mov [es:RRSC_NLINE], al
    call fl_extras
    xor ax, ax
    mov [SC_fev], ax
    mov [SC_fev2], ax
    ; --- the INSTRUMENT block (REGULUS-SPEC 13.1): raw copies, VID does
    ; the rest. (VID's cockpit owns this block; keep it a list of copies.)
%macro FL_I 2                       ; RRSI word %1 = state word %2
    mov ax, [%2]
    mov [es:RRSI + (%1)], ax
%endmacro
    mov al, [FS_result]
    mov ah, [FS_estat + FSS_model]
    mov [es:RRSI + RRSI_RESULT], ax         ; (and RRSI_MODEL)
    mov al, [FS_ai]                 ; (13.1.1, 2026-12-13) a PEACEFUL leave:
    add al, [SC_calm]               ; AI_CIVIL - not TARGET RUNNING, nor JUMPED OUT
    mov ah, RRSIF_LIVE
    test byte [FS_flags], FSF_ENEMY ; no enemy (RR_SIMVER 8): NO TARGET -
    jnz .tg                         ; RRSIF_NOTGT, and every enemy field
    mov ah, RRSIF_LIVE | RRSIF_NOTGT ; below 0 (the model 0FFh)
.tg:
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
    test byte [FS_flags], FSF_ENEMY
    jnz .tx
    mov byte [es:RRSI + RRSI_MODEL], 0FFh
    xor ax, ax
    mov [es:RRSI + RRSI_AI], al
    mov di, RRSI + RRSI_ESHIELD     ; ESHIELD, EHULL (and their maxima),
    mov cx, (RRSI_FAR + 2 - RRSI_ESHIELD) / 2   ; RANGE, POS, FAR
    cld
    rep stosw
    ; THE CONTACT with no enemy (13.5.1): a CARGO POD (RR_ABI 95), else the
    ; area's LOCAL OBJECT (RR_ABI 19), else a debris FIELD, thing 0 (RR_ABI
    ; 22) with a load left (2026-12-18), in the enemy's units - rrsim
    ; frame_contact -
    ; VID's RNG and the scanner's dot read it as they read the enemy's. One
    ; copy off SI: both records keep their range 11 bytes after the place
%if FS_lrange - FS_L != FST_trange - FST_T
 %error "the local object's and a thing's range: one offset from the place"
%endif
    mov al, RRSIF_FIELD | RRSIF_POD ; (RR_ABI 95) a CARGO POD first - either
    mov si, FS_thing + FST_T        ; thing (a kill's is thing 1) - before the
    cmp byte [si - FST_T + FST_tkind], FTK_POD  ; local object: the one
    je .lo                          ; contact that is lost if it is left
    mov si, FS_thing + FST_SIZE + FST_T
    cmp byte [si - FST_T + FST_tkind], FTK_POD
    je .lo
    mov si, FS_L
    mov al, RRSIF_LOCAL
    cmp byte [FS_lkind], 0
    jne .lo
    mov si, FS_thing + FST_T
    mov al, RRSIF_FIELD
    cmp byte [FS_thing + FST_tkind], FTK_FIELD
    jne .tx
    test byte [FS_thing + FST_tflags], FTF_SALV ; (2026-12-18, 12.10.9) an
    jz .tx                          ; EMPTY field is no contact: no dot, no DEBRIS
.lo:
    or [es:RRSI + RRSI_FLAGS], al
    mov ax, [si + FS_lrange - FS_L]
    mov [es:RRSI + RRSI_RANGE], ax
    mov ax, [si + 1]
    mov [es:RRSI + RRSI_POS], ax
    mov ax, [si + 4]
    mov [es:RRSI + RRSI_POS + 2], ax
    mov ax, [si + 7]
    mov [es:RRSI + RRSI_POS + 4], ax
.tx:
    jmp fl_ok

; =============================================================================
; fl_area - THE AREA'S BACKDROP (REGULUS-SPEC 12.6; rrsim.py area_packet is
; the rule, word for word) and THE LOCAL OBJECT (RR_SIMVER 8, 17.4; rrsim.py
; frame_objects). COSMETIC. The orientation is the block's W (SC_W =
; FS_WX), turned and re-squared by the tick. The area's pick is the item
; furthest toward the nose: RRSC_BD for a sun, a planet or a nebula, an
; object after the enemy for a station. An item is (kind, axis, tilt, shift,
; radius, ink, aux) and its direction is a column of W, tilted by a shifted
; second: no multiply. The local object, a candidate (always with no enemy;
; inside FLOCAL_DRAW_HU with one), is object 1 and takes that place from an
; area station; with an enemy present and both candidates, the ARBITER
; draws one of the two (frame_objects). DS = STATE, ES = SCENE; clobbers
; everything but DS, ES.
; =============================================================================
%if FA_SUN != RRBD_SUN || FA_PLANET != RRBD_PLANET || FA_NEBULA != RRBD_NEBULA
 %error "rrsim's FA_ kinds are RRSC_BD's RRBD_ kinds"
%endif
fl_area:
    xor bx, bx                      ; BL = 1: the local object a candidate
    cmp byte [FS_lkind], 0
    je .pk
    test byte [FS_flags], FSF_ENEMY
    jz .lc
    cmp word [FS_lrange], FLOCAL_DRAW_HU
    jae .pk
.lc:
    inc bx
.pk:
    push bx
    mov word [SC_bz], 8000h
    mov cl, [SC_area]
    xor ch, ch
    jcxz .np
    mov si, SC_area + 2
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
.np:
    pop bx
    xor bh, bh                      ; BH = 1: the area's pick is published
    cmp word [SC_bz], FA_ZMIN
    jl .ar
    inc bh
.ar:                                ; THE ARBITER: an enemy, both candidates
    or bl, bl
    jz .na
    or bh, bh
    jz .na
    test byte [FS_flags], FSF_ENEMY
    jz .na
    mov cx, [FS_lrange]             ; lz = (L.z << 14) IDIV max(lrange, 1),
    or cx, cx                       ; +-16384 when |L.z| >= it (rlen can be
    jnz .dv                         ; under |L.z|: no IDIV overflows, whatever
    inc cx                          ; L and lrange hold)
.dv:
    mov ax, [FS_L + 7]
    mov dx, 16384
    cmp ax, cx
    jge .lzc
    neg dx
    mov si, ax                      ; (BX holds the two candidates)
    neg si
    cmp si, cx
    jge .lzc
    mov dx, ax
    sar dx, 1
    sar dx, 1
    push cx
    mov cl, 14
    shl ax, cl
    pop cx
    idiv cx
    jmp short .lzd
.lzc:
    mov ax, dx
.lzd:
    cmp byte [SC_arb], FL_ARBLOC    ; the local object drawn last: kept
    jne .a1                         ; while it is in view
    cmp ax, FA_ZMIN
    jge .al
    jmp short .ab
.a1:
    cmp byte [SC_arb], FL_ARBBD     ; the backdrop: kept while published
    je .ab
    cmp ax, [SC_bz]                 ; else the one nearer the nose
    jg .al
.ab:
    mov byte [SC_arb], FL_ARBBD
    xor bl, bl
    jmp short .pb
.al:
    mov byte [SC_arb], FL_ARBLOC
    xor bh, bh
    jmp short .pb
.na:
    mov byte [SC_arb], 0
.pb:
    or bl, bl
    jz .pp
    push bx
    call fl_alocal
    pop bx
.pp:
    or bh, bh
    jnz .pub
    ret
.pub:
    mov si, [SC_bi]
    mov al, [si]
    cmp al, FA_STATION
    jne .pn
    or bl, bl                       ; an area station: not with a local
    jz fl_astation                  ; object drawn in its place
    ret
.pn:
    cmp al, FA_NEBULA
    je fl_anebula
    cmp al, FA_TPL                  ; a template (the bench's, 11.7): its
    jne .pk1                        ; kind the item's aux
    mov al, [si + 7]
.pk1:
    mov ah, 1                       ; a sun, a planet or a template: one blob
    mov [es:RRSC_BD + RRSB_KIND], ax
    mov di, RRSC_BD + RRSB_BLOB
    mov bx, SC_db
    mov dx, [si + 4]
    mov al, [si + 6]
    call fl_ablob
    cmp byte [si], FA_SUN
    je .x
    mov al, [si + 7]                ; a planet's night ink; a template's
    cmp byte [si], FA_TPL           ; variant (RRSB_VARIANT, the same byte)
    jne .ni
    mov al, [si + 6]
.ni:
    mov [es:RRSC_BD + RRSB_NIGHTINK], al
    mov ax, 95 << 8 | 57            ; no light axis: away from the packet's
    mov bl, [SC_area + 1]
    cmp bl, 0FFh
    je .nt
    mov [SC_lt], bl                 ; THE NIGHT (rrsim.night_vec): the light
    mov byte [SC_lt + 1], 0FFh      ; axis L across the eye line d, in the
    mov si, SC_lt                   ; disc's own frame - only a roll turns
    call fl_avec                    ; it: s = (L . d) >> 14,
    mov ax, [SC_dv]
    imul word [SC_db]
    mov bx, ax
    mov cx, dx
    mov ax, [SC_dv + 2]
    imul word [SC_db + 2]
    add bx, ax
    adc cx, dx
    mov ax, [SC_dv + 4]
    imul word [SC_db + 4]
    add ax, bx
    adc dx, cx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    sar dx, 1                       ; h = (s SAR 1) + (L.z SAR 1),
    mov bx, [SC_dv + 4]
    sar bx, 1
    add bx, dx
    mov cx, [SC_db + 4]             ; g = 8192 + (d.z SAR 1)
    sar cx, 1
    add cx, 8192
    mov ax, [SC_dv + 2]             ; ny = (L.y g - d.y h) >> 21
    imul cx
    push ax
    push dx
    mov ax, [SC_db + 2]
    imul bx
    pop di
    pop si
    sub si, ax
    sbb di, dx
    push di
    mov ax, [SC_dv]                 ; nx = (d.x h - L.x g) >> 21
    imul cx
    push ax
    push dx
    mov ax, [SC_db]
    imul bx
    pop di
    pop si
    sub ax, si
    sbb dx, di
    mov ax, dx
    call fl_s5
    mov dl, al
    pop ax
    call fl_s5
    mov ah, al
    mov al, dl
.nt:
    mov [es:RRSC_BD + RRSB_NIGHTX], ax
.x:
    ret

; fl_alocal - THE LOCAL OBJECT as object 1 (rrsim frame_objects): its model,
; centre (L.x, -L.y, L.z), W as an area station's basis, its range - with an
; enemy present no nearer than FR_FIGHT (the fight band's size at most:
; a background prop's scale, its one mesh - RR_ABI 188 took the levels of
; detail out, REGULUS-SPEC 11.6.6). With no enemy object, object 0 holds the
; place (model 0FFh, z 0). A RING (FLB_RING, the lanegate) nearer than
; FRING_PERSP is flown THROUGH: RRSOL_PERSP in its level byte, and its true range
; whatever the fight (RR_ABI 35, REGULUS-SPEC 11.3.3).
fl_alocal:
    cmp byte [es:RRSC_NOBJ], 0
    jne .o
    mov byte [es:RRSC_OBJ + RRSO_MODEL], 0FFh
    mov word [es:RRSC_OBJ + RRSO_CENTRE + 4], 0
.o:
    mov byte [es:RRSC_NOBJ], 2
    mov di, RRSC_OBJ + RRSO_SIZE
    mov al, [FS_lmodel]
    mov [es:di + RRSO_MODEL], al
    mov ax, [FS_lrange]
    mov ch, RRSOL_PERSP             ; CH: the ring's bit (no level: 188)
    test byte [FS_lbump + 1], FLB_RING >> 8
    jz .nr
    cmp ax, FRING_PERSP             ; (nearer than RING_PERSP)
    jb .r
.nr:
    mov ch, 0
    test byte [FS_flags], FSF_ENEMY
    jz .r
    cmp ax, FR_FIGHT
    jae .r
    mov ax, FR_FIGHT
.r:
    mov [es:di + RRSO_RANGE], ax
    mov [es:di + RRSO_LEVEL], ch
    mov ax, [FS_L + 1]
    mov [es:di + RRSO_CENTRE], ax
    mov ax, [FS_L + 4]
    neg ax
    mov [es:di + RRSO_CENTRE + 2], ax
    mov ax, [FS_L + 7]
    mov [es:di + RRSO_CENTRE + 4], ax
    call fl_lrows                   ; its axes, turned by its facing
    jmp fl_wbasis.si                ; (RR_SIMVER 19)

; fl_anebula - SI -> the item: a blob a template row, d + us (U SAR ush) +
; vs (V SAR vsh), U and V the next two of W after the item's axis. U and V
; are shifted ONCE, by 4, 5 and 6 (the template's only shifts), into SC_uv.
fl_anebula:
    mov byte [es:RRSC_BD + RRSB_KIND], RRBD_NEBULA
    mov byte [es:RRSC_BD + RRSB_NBLOB], FA_NBLOB
    mov bl, [si + 1]
    shr bl, 1
    xor bh, bh                      ; BX = the item's axis a
    push bx
    mov bl, [cs:fl_nuv + bx]        ; U = W[(a + 1) % 3]
    mov di, SC_uv
    call .vec
    pop bx
    mov bl, [cs:fl_nuv + 3 + bx]    ; V = W[(a + 2) % 3]
    mov di, SC_uv + 18
    call .vec
    mov si, SC_neb
    mov di, RRSC_BD + RRSB_BLOB
    mov cx, FA_NBLOB
.b:
    push cx
    mov ax, [SC_db]                 ; d + the two terms, in AX, CX, DX
    mov cx, [SC_db + 2]
    mov dx, [SC_db + 4]
    mov bl, [si]
    xor bp, bp                      ; U's shifts at SC_uv
    call fl_nterm
    mov bl, [si + 1]
    mov bp, 18                      ; V's
    call fl_nterm
    mov [SC_dv], ax
    mov [SC_dv + 2], cx
    mov [SC_dv + 4], dx
    mov bx, SC_dv
    mov dx, [si + 2]
    mov al, [si + 4]
    call fl_ablob
    add si, 5
    add di, RRSD_SIZE
    pop cx
    loop .b
    ret
.vec:                               ; BX = 6 i: W[i] SAR 4, 5, 6 at DI, +6, +12
    mov cl, 4
%assign fl_k 0
%rep 3
    mov ax, [SC_W + bx + fl_k]
    sar ax, cl
    mov [di + fl_k], ax             ; >> 4
    sar ax, 1
    mov [di + 6 + fl_k], ax         ; >> 5
    sar ax, 1
    mov [di + 12 + fl_k], ax        ; >> 6
 %assign fl_k fl_k + 2
%endrep
    ret
fl_nuv:     db 6, 12, 0, 12, 0, 6   ; 6 ((a + 1) % 3), then 6 ((a + 2) % 3)

; fl_nterm - BL = a template shift (0: none, else 4..6, bit 7: subtract),
; BP = the vector's place in SC_uv (0 U, 18 V): AX, CX, DX -+= the vector
; SAR it. Clobbers BX.
fl_nterm:
    xor bh, bh
    shl bl, 1                       ; CF = subtract, BL = 2 x the shift
    jz .x
    mov bl, [cs:fl_n6 + bx]         ; (the flags kept: MOV)
    jc .s
    add bx, bp
    add ax, [SC_uv + bx]
    add cx, [SC_uv + 2 + bx]
    add dx, [SC_uv + 4 + bx]
.x:
    ret
.s:
    add bx, bp
    sub ax, [SC_uv + bx]
    sub cx, [SC_uv + 2 + bx]
    sub dx, [SC_uv + 4 + bx]
    ret
fl_n6       equ $ - 8               ; by 2 x the shift (4, 5, 6): its row
    db 0, 0, 6, 0, 12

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
    mov byte [es:di + RRSO_LEVEL], 0    ; (one mesh: RR_ABI 188)
    mov ax, [si + 4]
    mov [es:di + RRSO_RANGE], ax
    mov ax, [SC_db]
    mov [es:di + RRSO_CENTRE], ax
    mov ax, [SC_db + 2]
    neg ax
    mov [es:di + RRSO_CENTRE + 2], ax
    mov ax, [SC_db + 4]
    mov [es:di + RRSO_CENTRE + 4], ax
fl_wbasis:                          ; ES:DI -> an object: its basis is W
    mov si, SC_W                    ; W0 (x, -y, z), -(W1 x -y z), W2 (x, -y, z)
.si:                                ; (SI -> three rows: fl_lrows')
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

; fl_pip - rrsim lead_pip(): THE LEAD PIP (REGULUS-SPEC 13.7, RR_ABI 193).
; With a BOLT mount (the first) and the enemy fighting: t = range x 256 /
; (bolt speed x 256 - (E.z - pspeed)), one DIV, none under FPIP_DMIN or past
; the mount's life; the point P + E t (x, y), P.z + (E.z - pspeed) t, each a
; MUL SAR 8 (the block's E: phase 0's, the enemy's displacement a tick);
; projected (fl_proj) and published as a mark of kind RRMK_PIP in the
; tracers' ink (cyan on CGA, where the crosshair and the hulls are white). COSMETIC. DS = STATE, ES = SCENE. Clobbers AX, BX, CX, DX, SI. Falls
; into fl_mark (its .x, no pip, the ret above).
fl_pipx:
    ret
fl_pip:
    test byte [FS_flags], FSF_ENEMY
    jz fl_pipx
    cmp byte [FS_result], FRES_NONE
    jne fl_pipx
    mov si, FS_pstat + FSS_w
    mov al, [si + FSW_kind]
    and al, FWK_MASK
    cmp al, FWK_BOLT
    je .m
    add si, FSW_SIZE
    mov al, [si + FSW_kind]
    and al, FWK_MASK
    cmp al, FWK_BOLT
    jne fl_pipx
.m:
    mov bx, [FS_E + 4]              ; BX = E.z - pspeed: the z it closes by
    sub bx, [FS_pspeed]
    mov ch, [si + FSW_speed]        ; CX = speed x 256 - that (s16: rrsim
    xor cl, cl                      ; emit holds a bolt's speed to 64)
    sub cx, bx
    cmp cx, FPIP_DMIN
    jl fl_pipx
    mov ax, [FS_range]              ; DX:AX = range x 256
    mov dl, ah
    xor dh, dh
    mov ah, al
    xor al, al
    div cx                          ; AX = t (CX >= 256: no overflow)
    mov cl, [si + FSW_life]
    xor ch, ch
    cmp ax, cx
    ja fl_pipx
    mov cx, ax
%macro FL_PIPC 2                    ; AX = [%2] + (%1 x t) SAR 8 (CX = t)
    mov ax, %1
    imul cx
    mov al, ah
    mov ah, dl
    add ax, [%2]
%endmacro
    FL_PIPC bx, FS_P + 7
    push ax
    FL_PIPC [FS_E + 2], FS_P + 4
    push ax
    FL_PIPC [FS_E], FS_P + 1
    pop bx
    pop cx
    call fl_proj
    jc fl_pipx
    mov [SC_mk], ax
    mov [SC_mk + 2], bx
    mov [SC_mk + 4], ax
    mov [SC_mk + 6], bx
    mov ax, RRMK_PIP | FL_INKDOT << 8  ; (and on into fl_mark)
; fl_mark - a mark (RRSC_MARK): SC_mk its head and tail, AL its kind, AH its
; ink. ES = SCENE. Keeps SI, DI.
fl_mark:
    push di
    push ax
    mov al, [es:RRSC_NMARK]
    cmp al, RRSC_MAXMARK
    jae .x
    inc byte [es:RRSC_NMARK]
%if RRSM_SIZE != 10
 %error "fl_mark reckons a mark's place as n x 10"
%endif
    xor ah, ah
    mov di, ax
    shl di, 1
    shl di, 1
    add di, ax
    shl di, 1
    add di, RRSC_MARK
    mov ax, [SC_mk]
    mov [es:di + RRSM_X0], ax
    mov ax, [SC_mk + 2]
    mov [es:di + RRSM_Y0], ax
    mov ax, [SC_mk + 4]
    mov [es:di + RRSM_X1], ax
    mov ax, [SC_mk + 6]
    mov [es:di + RRSM_Y1], ax
    pop ax
    mov [es:di + RRSM_KIND], ax     ; (and RRSM_INK)
    pop di
    ret
.x:
    pop ax
    pop di
    ret

; fl_psat - rrsim _psat(): AX = a coordinate, CX = z (>= 16), BX = the focal
; length -> AX = its projection, saturated at 8 focal lengths. Clobbers DX.
fl_psat:
    cmp cx, 4096
    jae .d
    push ax
    cwd
    xor ax, dx
    sub ax, dx                      ; |v|
    mov dx, cx
    shl dx, 1
    shl dx, 1
    shl dx, 1                       ; z << 3
    cmp ax, dx
    pop ax
    jb .d
    mov dx, bx                      ; +-(f << 3), v's sign
    shl dx, 1
    shl dx, 1
    shl dx, 1
    or ax, ax
    jns .p
    neg dx
.p:
    mov ax, dx
    ret
.d:
    imul bx
    idiv cx
    ret

; fl_ebeam - rrsim frame_ebeam(): the enemy's MISSED beam, from it (SC_ex,
; SC_ey) along its nose Z: FL_BEAMFAR hu, or to the plane z = FL_ZN when it
; comes at the viewer, projected (saturated) and clipped to the view ->
; SC_tx, SC_ty. Clobbers everything but DS, ES.
fl_ebeam:
    mov bp, FL_BEAMFAR              ; L
    mov cx, [FS_Z + 4]
    or cx, cx
    jns .l
    neg cx                          ; -Z.z
    mov ax, [FS_P + 7]
    sub ax, FL_ZN                   ; pz - 16 (>= 0: the enemy projects)
    cmp ax, cx
    jge .l
    mov dx, ax                      ; ((pz - 16) << 14) / -Z.z: under 16384
    shr dx, 1
    shr dx, 1
    push cx
    mov cl, 14
    shl ax, cl
    pop cx
    div cx
    cmp ax, bp
    jae .l
    mov bp, ax
.l:
    xor si, si
.f:                                 ; F[c] = P[c] + (L Z[c]) SAR 14, to
    mov ax, [FS_Z + si]             ; +-32767
    imul bp
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov bx, si                      ; BX = 3 c: P's int words are 3 apart
    shr bx, 1
    add bx, si
    add dx, [FS_P + 1 + bx]
    jno .nf
    mov dx, 32767                   ; past +-32767: the sign it lost
    js .nf
    mov dx, -32767
.nf:
    cmp dx, -32768
    jne .ns
    inc dx
.ns:
    mov [SC_F + si], dx
    inc si
    inc si
    cmp si, 6
    jb .f
    mov cx, [SC_F + 4]              ; Fz >= 16
    mov ax, [SC_F]
    mov bx, [SC_fx]
    call fl_psat
    add ax, [SC_x0]
    mov [SC_tx], ax
    mov ax, [SC_F + 2]
    neg ax
    mov bx, [SC_fy]
    call fl_psat
    add ax, [SC_y0]
    mov [SC_ty], ax
    mov ax, [SC_tx]                 ; on the view: the far point itself
    cmp ax, [SC_vw]
    jae .c
    mov bx, [SC_ty]
    cmp bx, [SC_vh]
    jae .c
    ret
.c:                                 ; else the nearest edge it crosses
    mov ax, [SC_tx]
    sub ax, [SC_ex]
    mov [SC_cdx], ax
    mov ax, [SC_ty]
    sub ax, [SC_ey]
    mov [SC_cdy], ax
    mov word [SC_bd], 0             ; (none yet)
    mov ax, [SC_tx]                 ; x: past the left or the right
    mov bx, [SC_ex]
    mov dx, [SC_cdx]
    mov cx, [SC_vw]
    call .cand
    mov ax, [SC_ty]
    mov bx, [SC_ey]
    mov dx, [SC_cdy]
    mov cx, [SC_vh]
    call .cand
    mov ax, [SC_cdx]                ; the end: e + d n / d, both axes
    imul word [SC_bn]
    idiv word [SC_bd]
    add ax, [SC_ex]
    mov [SC_tx], ax
    mov ax, [SC_cdy]
    imul word [SC_bn]
    idiv word [SC_bd]
    add ax, [SC_ey]
    mov [SC_ty], ax
    ret
.cand:                              ; AX = the far end, BX = e, DX = the
    or ax, ax                       ; step, CX = the view's size: a
    jge .c1                         ; candidate (n, d), kept when nearer
    mov ax, bx                      ; (n / d smaller) than SC_bn / SC_bd
    neg dx                          ; before the edge: (e, -step)
    jmp short .c2
.c1:
    cmp ax, cx
    jl .cx
    dec cx                          ; past it: (size - 1 - e, step)
    sub cx, bx
    mov ax, cx
.c2:                                ; AX = n, DX = d
    cmp word [SC_bd], 0
    je .ck
    push ax
    push dx
    mul word [SC_bd]                ; n bd against bn d (unsigned)
    mov cx, ax
    mov bx, dx
    pop ax
    push ax
    mul word [SC_bn]
    cmp bx, dx
    jne .cc
    cmp cx, ax
.cc:
    pop dx
    pop ax
    jae .cx
.ck:
    mov [SC_bn], ax
    mov [SC_bd], dx
.cx:
    ret

; fl_extras - FRAME's last part (rrsim frame_publish): the flashes
; (RRSC_FLASH, RRSX_PFLASH), the COMM and the RRSX block. DS = STATE, ES =
; SCENE.
fl_extras:
    mov dx, [SC_fev]
    mov cx, [SC_fev2]
%macro FL_FLASH 2                   ; a flash count %1, on the events %2
    mov al, [%1]
    sub al, 1
    adc al, 0                       ; max(0, n - 1)
    test dl, %2
    jz %%k
    mov al, FL_FLASHN
%%k:
    mov [%1], al
%endmacro
    FL_FLASH SC_eflash, FEV_E_SHIELD | FEV_E_HULL
    FL_FLASH SC_pflash, FEV_P_SHIELD | FEV_P_HULL
    cmp byte [SC_pdie], 0           ; the player's death: the cockpit flashes
    je .pd
    mov byte [SC_pflash], FL_FLASHN
.pd:
    call fl_fxhull                  ; a ship just killed: its hull white
    mov al, FL_FLASHN
    or si, si
    jnz .fh
    mov al, [SC_eflash]
.fh:
    mov [es:RRSC_FLASH], al
    mov byte [es:RRSC_FLASH + 1], 0
    ; the COMM: the first, in RRCM_ order, that happened since the last packet.
    ; BL = CALM (rrsim frame_comm, REGULUS-SPEC 13.1.1): a PEACEFUL leave -
    ; fleeing, from AI_HOLD or AI_CIVIL the last FRAME saw (a talk's LEAVE;
    ; not a provoked civil ship's flight, SF_PROV) - kept while it flees,
    ; dropped by a hit the player lands; it raises neither E_JUMP nor
    ; E_FLEE, and the instruments publish its AI as AI_CIVIL (2026-12-13:
    ; SC_calm is AI_CIVIL - AI_FLEE, added to FS_ai there)
    xor bx, bx
    cmp byte [FS_ai], FAI_FLEE      ; (not fleeing: no leave)
    jne .q2
    mov bl, [SC_calm]
    cmp byte [SC_aip], FAI_HOLD     ; (HOLD or CIVIL)
    jb .q0
    test byte [FS_flags], FSF_PROV
    jnz .q0
    mov bl, FAI_CIVIL - FAI_FLEE
.q0:
    test dl, FEV_E_SHIELD | FEV_E_HULL
    jnz .q1
    test cl, FEV2_MSL_E
    jz .q2
.q1:
    mov bl, bh
.q2:
    mov [SC_calm], bl
%if FEV2_MSL_E > 0FFh || FEV_E_JUMP & 0FFh
 %error "fl_extras tests FEV2_MSL_E in CL and FEV_E_JUMP in DH"
%endif
%if FAI_CIVIL != FAI_HOLD + 1 || FAI_HOLD != 6 || FAI_FLEE != 5
 %error "fl_extras: HOLD and CIVIL the AI states at and above FAI_HOLD"
%endif
    mov al, RRCM_DEATH
    test dh, FEV_P_DEAD >> 8
    jnz .cm
    inc ax                          ; KILL
    test dh, FEV_E_DEAD >> 8
    jnz .cm
    inc ax                          ; E_JUMP (not a peaceful leave's)
    test dh, FEV_E_JUMP >> 8
    jz .c3
    or bl, bl
    jz .cm
.c3:
    inc ax                          ; MSL_IN
    test cl, FEV2_E_MSL
    jnz .cm
    inc ax                          ; E_FLEE (not a peaceful leave's)
    cmp byte [FS_ai], FAI_FLEE
    jne .c5
    cmp byte [SC_aip], FAI_FLEE
    je .c5
    or bl, bl
    jz .cm
.c5:
    inc ax                          ; P_SHDOWN
    cmp word [FS_pshield], 0
    jne .c6
    cmp byte [SC_psh], 0
    jne .cm
.c6:
    inc ax                          ; E_SHDOWN (an enemy present: 8)
    test byte [FS_flags], FSF_ENEMY
    jz .c7
    cmp word [FS_eshield], 0
    jne .c7
    cmp byte [SC_esh], 0
    jne .cm
.c7:
    inc ax                          ; P_HURT
    test dl, FEV_P_HULL
    jnz .cm
    test cl, FEV2_MSL_P
    jnz .cm
    inc ax                          ; E_HURT
    test dl, FEV_E_HULL
    jnz .cm
    test cl, FEV2_MSL_E
    jnz .cm
    inc ax                          ; DECOY
    test cl, FEV2_DECOY
    jz .cn
.cm:
    mov [SC_comm], al
    inc byte [SC_commn]
.cn:
    mov al, [FS_ai]
    mov [SC_aip], al
    xor ax, ax                      ; SC_psh, SC_esh: the shields up (1)
    cmp ax, [FS_pshield]            ; (CF: not 0)
    adc al, ah
    cmp word [FS_eshield], 1        ; (CF: 0)
    cmc
    adc ah, ah
    mov [SC_psh], ax                ; (and SC_esh)
%if SC_esh != SC_psh + 1
 %error "fl_extras writes SC_psh and SC_esh as a word"
%endif
    ; RRSX
    mov byte [es:RRSX + RRSX_FLAGS], RRSIF_LIVE
    mov si, FS_pstat + FSS_w + FSW_SIZE
    call fl_lockt                   ; AH = the alt's own lock (rrsim lock_t)
    mov al, [FS_plock]              ; the lock: 0, 1 locking, 2 locked
    or al, al
    jz .lk
    cmp al, ah
    mov al, 1
    jb .lk
    inc ax
.lk:
    mov [es:RRSX + RRSX_LOCK], al
%macro FL_AMMO 3                    ; RRSX byte %1 = rounds %2 or 0FFh (stat %3)
    mov al, [%2]
    cmp byte [%3 + FSW_ammo], 0
    jne %%r
    mov al, 0FFh
%%r:
    mov [es:RRSX + %1], al
%endmacro
    FL_AMMO RRSX_PAMMO, FS_pammo, FS_pstat + FSS_w
    FL_AMMO RRSX_PAMMO + 1, FS_pammo + 1, FS_pstat + FSS_w + FSW_SIZE
    FL_AMMO RRSX_EAMMO, FS_eammo, FS_estat + FSS_w
    FL_AMMO RRSX_EAMMO + 1, FS_eammo + 1, FS_estat + FSS_w + FSW_SIZE
    mov al, [FS_pflare]
    mov [es:RRSX + RRSX_PFLARE], al
    mov al, [FS_eflare]
    mov [es:RRSX + RRSX_EFLARE], al
    mov [es:RRSX + RRSX_FEV], dx
    mov [es:RRSX + RRSX_FEV2], cx
    mov ax, [SC_comm]               ; (and SC_commn)
    mov [es:RRSX + RRSX_COMM], ax
    mov al, [SC_pflash]
    mov [es:RRSX + RRSX_PFLASH], al
    xor al, al                      ; WARN: an enemy missile chasing you,
    mov bx, FS_bolt                 ; the enemy's lock
.w:
    cmp byte [bx + FSB_life], 0
    je .wn
    mov ah, [bx + FSB_flags]
    and ah, FFK_MSL | FFK_ENEMY | FFK_DECOY
    cmp ah, FFK_MSL | FFK_ENEMY
    jne .wn
    mov al, RRSXW_MSL
.wn:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .w
    mov si, FS_estat + FSS_w + FSW_SIZE
    call fl_lockt
    cmp [FS_elock], ah
    jb .wl
    or al, RRSXW_LOCK
.wl:
    mov [es:RRSX + RRSX_WARN], al
    mov si, FS_pstat + FSS_w + FSW_SIZE
    call fl_lockt
    mov al, [FS_plock]
    mov [es:RRSX + RRSX_PLOCK], ax  ; (and RRSX_LOCKT: the alt's own)
    mov al, [FS_proute]             ; the power routing (RR_ABI 38): VID's
    mov ah, [FS_pstat + FSS_armour] ; TS_ROUTE; the ARMOUR ratings (RR_ABI
    mov [es:RRSX + RRSX_ROUTE], ax  ; 41: the cockpit's ARM gauges, display
    mov al, [FS_estat + FSS_armour] ; data - RRSX_PARM, RRSX_EARM), and THE
    mov ah, [FS_epilot]             ; TARGET'S PILOT (RR_ABI 43, RRSX_TPILOT):
    mov [es:RRSX + RRSX_EARM], ax   ; 0 with no enemy
    mov si, FS_pstat + FSS_w        ; THE SHARED GAUGE (RR_ABI 45, 13.3.1):
    mov bx, FS_pheat                ; the gauge weapon's (RR_SIMVER 30, A3) -
    call fl_gauge                   ; at most one is fitted (rrship
    jnz .gw                         ; gauge_ok); NAV's FRAME puts the
    add si, FSW_SIZE                ; drive's over it
    inc bx
    call fl_gauge
.gw:
    mov [es:RRSX + RRSX_GAUGE], ax  ; (and RRSX_GVAL)
    call fl_futil                   ; (RR_ABI 79, A4) THE UTILITY LAMPS and
    mov [es:RRSX + RRSX_UTIL], ax   ; the NOTE (and RRSX_UNOTE: 13.3.4)
    xor bx, bx                      ; THE FUEL INSTRUMENTS (RR_ABI 50,
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_SET   ; 13.3.2): the class the
    jz .fj                          ; cockpit is composed for (rr_ckpose's:
    mov bl, [RRST_SCEN + RRSN_PLAYER]   ; none set the first, past the
    cmp bl, FS_NPSHIP               ; classes CORSAIR) - FULL tanks of its
    jb .fj                          ; planned capacity (rrship JTANK) until
    mov bl, 2
.fj:
    mov al, [cs:fl_jcap + bx]       ; the fuel wave F1, whose NAV FRAME puts
    mov ah, al                      ; the real ones over them
    mov [es:RRSX + RRSX_JFUEL], ax  ; (and RRSX_JCAP)
    mov word [es:RRSX + RRSX_SFUEL], 255    ; (and RRSX_FUELF: no LOW state)
    ; RRSA (RR_SIMVER 10): the area things, raw
    mov byte [es:RRSA + RRSA_FLAGS], RRSIF_LIVE
    xor cl, cl
    mov si, FS_thing
    mov di, RRSA + RRSA_THING
.a:
    mov al, [si + FST_tkind]
    or al, al
    jz .a0
    inc cx
.a0:
    mov ah, [si + FST_tflags]
    mov [es:di + RRSAT_KIND], ax    ; (and RRSAT_FLAGS)
    mov ax, [si + FST_trange]
    mov [es:di + RRSAT_RANGE], ax
    mov ax, [si + FST_T + 1]
    mov [es:di + RRSAT_POS], ax
    mov ax, [si + FST_T + 4]
    mov [es:di + RRSAT_POS + 2], ax
    mov ax, [si + FST_T + 7]
    mov [es:di + RRSAT_POS + 4], ax
    mov al, [si + FST_tage]
    mov ah, [si + FST_tloot]
    mov [es:di + RRSAT_AGE], ax     ; (and RRSAT_LOOT)
    add si, FST_SIZE
    add di, RRSAT_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .a
    mov [es:RRSA + RRSA_N], cl
    ret

fl_jcap:    db FS_PJCAP             ; a class's jump tank in UNITS (rrship, 27)

; fl_futil - rrsim frame_util (RR_ABI 79, A4; REGULUS-SPEC 13.3.4): -> AL the
; lamps (RRSX_UTIL: a nibble a slot, RRUL_*), AH the utility NOTE held
; (RRSX_UNOTE). Each slot's utim against the last FRAME's (SC_uprev) makes
; MANTLE UP and JAMMER ON / OFF; the jammed runner's choice (fl_jchoice)
; made or changed makes THEY TURN TO FIGHT / THEY OUTRANGE YOU once no other
; note is held; a note held FL_UNOTEN frames. Clobbers BX CX DX
%if FRRUL_MNT != RRUL_MNT || FRRUL_RPV != RRUL_RPV || FRRUL_LIT != RRUL_LIT || FRRUN_TURN != RRUN_TURN || FRRUN_OUTRANGE != RRUN_OUTRANGE || FRRUN_JAMOFF != RRUN_JAMOFF
 %error "rrsim's RRUL_* / RRUN_* and rrabi.inc's disagree"
%endif
fl_futil:
    xor dx, dx                      ; DL the lamps, DH a note
    xor bx, bx                      ; the slot
.s:
    mov al, [FS_putil]
    or bx, bx
    jz .k
    mov cl, 4
    shr al, cl
.k:
    and al, 0Fh
    mov ah, [FS_utim + bx]          ; its timer
    xor ch, ch                      ; CH: its lamp
    cmp al, FUK_MANTLE
    jne .p
    or ah, ah                       ; MNT ready, dark cooling
    jnz .mn
    mov ch, RRUL_MNT
.mn:
    cmp ah, [SC_uprev + bx]         ; its cooldown rose: MANTLE UP
    jbe .lamp
    mov dh, RRUN_MANTLE
    jmp short .lamp
.p:
    cmp al, FUK_PORTCULLIS
    jne .c
    mov ch, RRUL_JAM                ; JAM: LIT while ON with the enemy inside
    test ah, FUT_ON                 ; the reach (or none), flashing outside
    jz .pn
    test byte [FS_flags], FSF_ENEMY
    jz .pl
    cmp word [FS_range], FUT_REACH
    jb .pl
    test byte [FS_tick], FFL_JBLINK
    jz .pn
.pl:
    or ch, RRUL_LIT
.pn:
    mov al, ah                      ; ON or OFF since the last FRAME
    xor al, [SC_uprev + bx]
    test al, FUT_ON
    jz .lamp
    mov dh, RRUN_JAMON
    test ah, FUT_ON
    jnz .lamp
    mov dh, RRUN_JAMOFF
    jmp short .lamp
.c:
    cmp al, FUK_COURSER
    jne .t
    mov ch, RRUL_BRN                ; BRN: LIT over speed_max (burning)
    push ax
    mov ax, [FS_pspeed]
    cmp ax, [FS_pstat + FSS_speed_max]
    pop ax
    jle .lamp
    or ch, RRUL_LIT
    jmp short .lamp
.t:
    cmp al, FUK_THISTLE
    jne .r
    or ah, ah                       ; THS ready, dark cooling
    jnz .lamp
    mov ch, RRUL_THS
    jmp short .lamp
.r:
    cmp al, FUK_REPRIEVE            ; RPV armed
    jne .lamp
    mov ch, RRUL_RPV
.lamp:
    mov [SC_uprev + bx], ah
    or bx, bx
    jz .l0
    mov cl, 4
    shl ch, cl
.l0:
    or dl, ch
    inc bx
    cmp bx, 2
    jb .s
    call fl_jchoice                 ; the runner's choice, made or changed:
    or al, al                       ; said once no other note is held
    jnz .c1
    mov [SC_jc], al
    jmp short .nn
.c1:
    cmp al, [SC_jc]
    je .nn
    or dh, dh
    jnz .nn
    cmp byte [SC_unoten], 0
    jne .nn
    mov [SC_jc], al
    mov dh, al
.nn:
    or dh, dh                       ; held FL_UNOTEN frames
    jz .h
    mov [SC_unote], dh
    mov byte [SC_unoten], FFL_UNOTEN
    jmp short .o
.h:
    cmp byte [SC_unoten], 0
    je .o
    dec byte [SC_unoten]
    jnz .o
    mov byte [SC_unote], 0
.o:
    mov al, dl
    mov ah, [SC_unote]
    ret

; fl_jchoice - rrsim jam_choice: -> AL = RRUN_TURN or RRUN_OUTRANGE when your
; PORTCULLIS is ON, the enemy inside the reach, its profile one that flees and
; it fleeing or hurt enough to; else 0. fl_jam's test, SC_jam kept as decide
; left it. Clobbers BX CL
fl_jchoice:
    mov bl, [SC_jam]
    push bx
    xor al, al
    call fl_jam
    test byte [SC_jam], 1
    jz .x
    test byte [FS_flags], FSF_ENEMY
    jz .x
    mov cl, [FS_prof + FSP_flee_shift]
    or cl, cl
    jz .x
    cmp byte [FS_ai], FAI_FLEE
    je .y
    mov bx, [FS_estat + FSS_hull_max]
    shr bx, cl
    cmp [FS_ehull], bx
    jae .x
.y:
    mov al, RRUN_OUTRANGE
    test byte [SC_jam], 2
    jz .x
    mov al, RRUN_TURN
.x:
    pop bx
    mov [SC_jam], bl
    ret

; fl_gauge - SI -> a player mount, BX -> its heat byte -> AL the gauge's
; source (RRGA_*), AH its value, ZF = 0 when the mount owns the gauge: a
; DRAW with a draw (RRGA_DRW, draw x 4 to 255), a HEAT with heat (RRGA_HOT,
; the heat; locked RRGA_HOTL, (heat - HEAT_MAX) x 4 + 3: full at the lock,
; falling as it cools). Clobbers DX
fl_gauge:
    xor ax, ax
    mov dl, [bx]
    or dl, dl
    jz .x
    mov dh, [si + FSW_kind]
    and dh, FWK_MASK | FWK_FXMASK
    cmp dh, FWK_BEAM | (FWK_FX_DRAW << FWK_FXSH)
    je .d
    cmp dh, FWK_BEAM | (FWK_FX_HEAT << FWK_FXSH)
    jne .z
    mov al, RRGA_HOT
    cmp dl, FHEAT_MAX
    jb .v
    mov al, RRGA_HOTL
    sub dl, FHEAT_MAX
    shl dl, 1
    shl dl, 1
    add dl, 3
    jmp short .v
.d:
    mov al, RRGA_DRW
    shl dl, 1
    jc .f
    shl dl, 1
    jnc .v
.f:
    mov dl, 255
.v:
    mov ah, dl
    or al, al
    ret
.z:
    xor ax, ax
.x:
    ret

; fl_s5 - AX -> AX = AX SAR 5, to +-127 (a planet's night: the high word
; of its sums, rrsim.night_vec). Clobbers CL
fl_s5:
    mov cl, 5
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
    test cl, FSB_SIZE & -FSB_SIZE   ; n FSB_SIZE's lowest bit: n's bit 0
    pop cx
    jnz .l
    add ax, FL_GUNX * 2
.l:
    sub ax, FL_GUNX
    sub bx, FL_GUNY
.x:
    ret

; fl_fdots - rrsim frame_dots (RR_SIMVER 28): age the dots and the burst by
; the ticks since the last packet, take the GUN shots fired since then (the
; events say a beam fired, the mount's cool within those ticks of its
; record's), draw them: a STREAK back along the travel an eighth of the path
; long (12.7.10.3), or on a planar16 card (mode 0Dh) a 2-pixel line, in
; FL_INKDOT. DI -> the next line (ES = SCENE); keeps DI's walk
fl_fdots:
    push bp                         ; (BP: dt below)
    call .b0
    pop bp
    ret
.b0:
    mov ax, [FS_tick]               ; dt: the ticks since the last packet,
    mov dx, ax                      ; at most 255
    sub ax, [SC_dtick]
    mov [SC_dtick], dx
    or ah, ah
    jz .dt
    mov ax, 255
.dt:
    mov bp, ax                      ; (BP = dt: FRAME keeps no frame in BP)
    mov bx, SC_dots
    mov cx, FL_DOTN
    mov dx, FL_DOTT
.ag:
    call .age
    add bx, 2
    loop .ag
    mov bx, SC_burst
    mov dx, FL_BURSTT
    call .age
    mov al, FUK_THISTLE             ; (RR_ABI 79, A4) THISTLE's BURST: its
    call fl_uslot                   ; cooldown rose since the last FRAME -
    jnc .nt                         ; the burst's SPRAY, toward the enemy
    mov al, [FS_utim + bx]          ; when it was in reach (hit)
    cmp al, [SC_tprev]
    mov [SC_tprev], al
    jbe .nt
    mov byte [SC_burst], 0
    xor al, al
    test byte [FS_flags], FSF_ENEMY
    jz .tb
    cmp word [FS_range], FUT_TNEAR
    jae .tb
    mov al, 2
.tb:
    mov [SC_bhit], al
.nt:
    test byte [SC_fev], FEV_P_BEAM
    jz .de
    xor dl, dl
    test byte [SC_fev + 1], FEV_P_BEAM_HIT >> 8
    jz .h0
    mov dl, 2
.h0:
    mov si, FS_pstat + FSS_w
    mov bx, FS_pcool
    call .new
    mov si, FS_pstat + FSS_w + FSW_SIZE
    inc bx
    call .new
.de:
    test byte [SC_fev], FEV_E_BEAM  ; an enemy whose beams are
    jz .dr                          ; all guns: a dot of its own (bit 2)
    call fl_egun
    jnz .dr
    mov dl, 4
    test byte [SC_fev + 1], FEV_E_BEAM_HIT >> 8
    jz .eh
    mov dl, 6
.eh:
    call .st
.dr:
    cmp byte [SC_burst], 0FFh
    jne .go
    mov al, [SC_dots]
    and al, [SC_dots + 2]
    and al, [SC_dots + 4]
    and al, [SC_dots + 6]
    cmp al, 0FFh
    jne .go
    ret
.go:
    mov byte [SC_dep], 0            ; the enemy on the view
    test byte [FS_flags], FSF_ENEMY
    jz .np
    mov ax, [FS_P + 1]
    mov bx, [FS_P + 4]
    mov cx, [FS_P + 7]
    call fl_proj
    jc .np
    mov [SC_dex], ax
    mov [SC_dey], bx
    mov byte [SC_dep], 1
.np:
    mov si, SC_dots
.dl:
    mov al, [si]
    cmp al, 0FFh
    je .dn
    mov ah, [si + 1]
    test ah, 4
    jnz .en
    call .tgt
    mov dx, [SC_vw]                 ; its mount: a lower corner by its side
    shr dx, 1
    shr dx, 1
    test byte [si + 1], 1
    jz .m0
    neg dx
    add dx, [SC_vw]
.m0:
    call .pl
.m1:
    shr al, 1                       ; k = (age >> 1) + 1
    inc al
    call .pt
    call .dot
.dn:
    add si, 2
    cmp si, SC_dots + FL_DOTN * 2
    jb .dl
    mov al, [SC_burst]
    cmp al, 0FFh
    je .x
    mov ah, [SC_bhit]
    call .tgt
    call .pl
    shr al, 1
    inc al
    mov dx, [SC_vw]
    shr dx, 1
    call .pt                        ; the spray's centre (CL = b)
    mov si, fl_spray
.sp:
    push ax
    push bx
    push cx
    mov dx, ax
    mov al, [cs:si]                 ; x + dx b (the table is the
    imul cl                         ; module's: DS is STATE)
    add dx, ax
    mov al, [cs:si + 1]             ; y + dy b
    imul cl
    add bx, ax
    mov ax, dx
    call .dot
    pop cx
    pop bx
    pop ax
    add si, 2
    cmp si, fl_spray + 10
    jb .sp
.x:
    ret
.en:                                ; the enemy's dot: from it
    cmp byte [SC_dep], 0            ; on the view (or not drawn) to the
    je .dn                          ; bottom centre (a hit) or its side's
    mov dx, [SC_vw]                 ; lower corner (a miss)
    shr dx, 1
    test ah, 2
    jnz .e1
    shr dx, 1
    test ah, 1
    jz .e1
    neg dx
    add dx, [SC_vw]
.e1:
    mov [SC_tx], dx
    mov dx, [SC_vh]
    dec dx
    mov [SC_ty], dx
    mov dx, [SC_dey]
    mov [SC_toy], dx
    mov word [SC_tink], FL_INKEDOT
    mov dx, [SC_dex]
    jmp .m1
.pl:                                ; a player's dot: from the view's last
    push dx                         ; row, the tracer ink
    mov dx, [SC_vh]
    dec dx
    mov [SC_toy], dx
    mov word [SC_tink], FL_INKDOT
    pop dx
    ret
.age:                               ; [BX] an age (0FFh none) + dt, 0FFh at DL
    mov al, [bx]
    cmp al, 0FFh
    je .ag1
    xor ah, ah
    add ax, bp
    cmp ax, dx
    jb .ag0
    mov al, 0FFh
.ag0:
    mov [bx], al
.ag1:
    ret
.new:                               ; SI -> a mount, BX -> its cool, DL its hit
    mov al, [si + FSW_kind]
    mov dh, al
    and al, FWK_MASK | FWK_GUN
    cmp al, FWK_BEAM | FWK_GUN
    jne .nx
    mov al, [bx]
    xor ah, ah
    add ax, bp
    mov cl, [si + FSW_cool]
    xor ch, ch
    cmp ax, cx
    jb .nx
    and dh, FWK_FXMASK
    cmp dh, FWK_FX_BURST << FWK_FXSH
    jne .st
    mov byte [SC_burst], 0
    mov [SC_bhit], dl
.nx:
    ret
.st:
    push bx
    mov bl, [SC_dnext]
    xor bh, bh
    shl bx, 1
    mov byte [SC_dots + bx], 0
    mov al, [SC_dside]
    or al, dl
    mov [SC_dots + bx + 1], al
    pop bx
    mov al, [SC_dnext]
    inc al
    and al, FL_DOTN - 1
    mov [SC_dnext], al
    xor byte [SC_dside], 1
    ret
.tgt:                               ; AH bit 1 a hit -> SC_tx, SC_ty: the
    test ah, 2                      ; enemy when it hit and is on the view,
    jz .tc                          ; else the crosshair. Keeps AX
    cmp byte [SC_dep], 0
    je .tc
    mov dx, [SC_dex]
    mov [SC_tx], dx
    mov dx, [SC_dey]
    mov [SC_ty], dx
    ret
.tc:
    mov dx, [SC_x0]
    mov [SC_tx], dx
    mov dx, [SC_y0]
    mov [SC_ty], dx
    ret
.pt:                                ; AL = k (1..4), DX = the origin's x (its
    push si                         ; y the view's last row) -> AX, BX = the
    cbw                             ; origin + ((target - it) x k) SAR 2, and
    mov cx, ax                      ; CX = k; SC_tdx, SC_tdy = the streak,
    mov si, dx                      ; (target - origin) SAR 3
    mov ax, [SC_tx]
    sub ax, si
    mov dx, ax
    sar dx, 1
    sar dx, 1
    sar dx, 1
    sar dx, 1                       ; (a SIXTEENTH of the path, 12.7.10.4)
    mov [SC_tdx], dx
    imul cx
    sar ax, 1
    sar ax, 1
    add si, ax
    mov bx, [SC_toy]
    mov ax, [SC_ty]
    sub ax, bx
    mov dx, ax
    sar dx, 1
    sar dx, 1
    sar dx, 1
    sar dx, 1                       ; (a SIXTEENTH of the path, 12.7.10.4)
    mov [SC_tdy], dx
    imul cx
    sar ax, 1
    sar ax, 1
    add bx, ax
    mov ax, si
    pop si
    ret
.dot:                               ; a dot at AX, BX: the streak, a line
    push cx                         ; from it less (SC_tdx, SC_tdy) to it -
    mov [SC_tx], ax                 ; or with no streak (mode 0Dh, or a
    mov [SC_ty], bx                 ; vector of 0, 0) a 2-pixel line
    test byte [cs:G(RRG_FMT)], RRF_PLANAR16
    jnz .d1
    sub ax, [SC_tdx]
    sub bx, [SC_tdy]
    cmp ax, [SC_tx]
    jne .d2
    cmp bx, [SC_ty]
    jne .d2
.d1:
    inc word [SC_tx]
.d2:
    mov cx, [SC_tink]
    call fl_bline
    pop cx
    ret

fl_spray:   db 0, 0, -4, -2, 4, -2, -3, 2, 3, 2     ; rrsim FL_SPRAY

; fl_egun - ZF: the enemy's beams are all GUNS and it has one
; (rrsim egun_only). Keeps all but AX
fl_egun:
    mov al, [FS_estat + FSS_w + FSW_kind]
    mov ah, [FS_estat + FSS_w + FSW_SIZE + FSW_kind]
    and ax, (FWK_MASK | FWK_GUN) * 0101h
    cmp al, FWK_BEAM                ; a beam that is not a gun: NZ
    je .n
    cmp ah, FWK_BEAM
    je .n
    cmp al, FWK_BEAM | FWK_GUN      ; a gun: ZF
    je .x
    cmp ah, FWK_BEAM | FWK_GUN
    ret
.n:
    or al, 1                        ; (FWK_BEAM is not 0: NZ)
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

; =============================================================================
; THE EXPLOSIONS AND THE FIELDS (RR_SIMVER 10, REGULUS-SPEC 12.10; rrsim
; fx_hull, fx_burst, fd_field, frame_things are the rule). COSMETIC. DS =
; STATE, ES = SCENE, DI -> the next line; the tables are the scratch's.
; =============================================================================

; fl_fxhull - rrsim fx_hull(): SI -> the thing whose explosion still shows
; the hull, or 0 (and 0 while an enemy is alive). Clobbers BX.
fl_fxhull:
    xor si, si
    test byte [FS_flags], FSF_ENEMY
    jz .t
    cmp byte [FS_result], FRES_WON
    je .t
    cmp byte [FS_result], FRES_E_ESCAPED
    je .t
    ret
.t:
    mov bx, FS_thing
.l:
    cmp byte [bx + FST_tkind], 0
    je .x
    cmp byte [bx + FST_tkind], FTK_FIELD
    jne .n
    cmp byte [bx + FST_tage], FEX_HULL
    jae .n
    mov si, bx
    ret
.n:
    add bx, FST_SIZE
    cmp bx, FS_thing + FTH_N * FST_SIZE
    jb .l
.x:
    ret

; fl_fthings - rrsim frame_things(): each live field's explosion or the
; field (not an EMPTY one, TF_SALV clear: 2026-12-18), then the player's
; own death burst (SC_pdie)
fl_fthings:
    mov si, FS_thing
.l:
    cmp byte [si + FST_tkind], 0
    je .pd
    cmp byte [si + FST_tkind], FTK_WORK ; (RR_SIMVER 40) a wreck's or a
    je .an                          ; belt's: the salvage's pieces alone
    cmp byte [si + FST_tkind], FTK_FIELD
    jne .n
    push si
    mov ax, [si + FST_T + 1]
    mov [SC_fc], ax
    mov ax, [si + FST_T + 4]
    mov [SC_fc + 2], ax
    mov ax, [si + FST_T + 7]
    mov [SC_fc + 4], ax
    mov ax, [si + FST_tseed]
    mov [SC_fsd], ax
    mov al, [si + FST_tage]
    cmp al, FEXPL_T
    jae .fd
    xor ah, ah
    call fl_fxburst
    jmp short .nx
.fd:
    test byte [si + FST_tflags], FTF_SALV   ; (2026-12-18, 12.10.9) an EMPTY
    jz .nx                          ; field - its last load taken - is not
    call fl_fdfield                 ; drawn: its salvage's pieces still fly
.nx:
    pop si
.an:
    test byte [si + FST_tflags], FTF_ANIM   ; (RR_SIMVER 39) a salvage's
    jz .n                           ; pieces into the hatch
    push si
    call fl_fsalv
    pop si
.n:
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .l
.pd:
    mov ax, [FS_tick]               ; (RR_SIMVER 85, 12.7.11.3) THE NOVA'S
    sub ax, [SC_ndt]                ; BURST: the death burst's lines at PD_Z,
    cmp ax, FEXPL_T                 ; seeded by the tick it was seen
    jae .pd0
    mov bx, [SC_ndt]
    call .burst
.pd0:
    test byte [SC_fev + 1], FEV_P_DEAD >> 8
    jz .pa
    mov ax, [FS_tick]
    mov [SC_pdt], ax
.pa:
    cmp byte [FS_result], FRES_LOST
    jne .x
    mov ax, [FS_tick]
    sub ax, [SC_pdt]
    cmp ax, FEXPL_T
    jae .x
    mov bx, [FS_seed]
    call .burst
    mov byte [SC_pdie], 1
.x:
    ret
.burst:                             ; AX the age, BX the seed: a burst at
    mov [SC_fsd], bx                ; (0, 0, PD_Z)
    xor bx, bx
    mov [SC_fc], bx
    mov [SC_fc + 2], bx
    mov word [SC_fc + 4], FPD_Z
    jmp fl_fxburst

; fl_nvsee - rrsim frame_nova() (RR_SIMVER 85, REGULUS-SPEC 12.7.11.3): SC_nvf
; 1 when a mount whose record is a NOVA beam had its cooldown RISE since the
; last FRAME (it fired), SC_ndt the tick then; SC_npc each mount's pcool now.
; Keeps SI DI ES; clobbers AX BX CX
fl_nvsee:
    push si
    xor cx, cx                      ; CL: seen
    mov bx, FS_pstat + FSS_w
    xor si, si
.l:
    mov al, [FS_pcool + si]
    xchg al, [SC_npc + si]          ; AL: the last FRAME's, the new one kept
    mov ah, [bx + FSW_kind]
    and ah, FWK_MASK | FWK_FXMASK | FWK_GUN
    cmp ah, FWK_BEAM | (FWK_FX_NOVA << FWK_FXSH)
    jne .n
    cmp [FS_pcool + si], al
    jbe .n
    mov cl, 1
.n:
    add bx, FSW_SIZE
    inc si
    cmp si, 2
    jb .l
    mov [SC_nvf], cl
    jcxz .x
    mov ax, [FS_tick]
    mov [SC_ndt], ax
.x:
    pop si
    ret

; fl_fsalv - rrsim fx_salv() (RR_SIMVER 39, REGULUS-SPEC 12.10.9): the field
; at SI's salvage animation - SALV_NP pieces from the view's edges into the
; HATCH (vw / 2, vh - 1), in view pixels (no projection): e = (SALV_ANIM -
; steps) x 8 + (tick & 7); piece i from fl_ssrc[((tseed >> 2) + 3i) & 7], f =
; (2e + 8i) & 31, its head S + ((H - S) f) SAR 5, its tail at max(0, f -
; SALV_TAIL). Lines, refused past the packet's 8. DI -> the next line
fl_fsalv:
    mov al, [si + FST_tflags]
    mov cl, 5
    shr al, cl
    mov ah, FSALV_ANIM
    sub ah, al
    mov al, ah
    mov cl, 3
    shl al, cl
    mov ah, [FS_tick]
    and ah, 7
    add al, ah
    shl al, 1                       ; 2e (its low five bits are what count)
    mov [SC_fa], al
    mov ax, [si + FST_tseed]
    shr ax, 1
    shr ax, 1
    mov [SC_fsd], ax
    mov word [SC_fi], 0
.p:
    cmp word [SC_nl], RRSC_MAXLINE  ; (the packet full: nothing more drawn)
    jae .x
    mov bx, [SC_fi]                 ; the start: k = ((tseed >> 2) + 3i) & 7
    mov ax, bx
    shl bx, 1
    add bx, ax
    add bx, [SC_fsd]
    and bx, 7
    mov bl, [cs:fl_ssrc + bx]
    mov bh, bl                      ; BL = x's selector, BH = y's
    and bl, 15
    mov cl, 4
    shr bh, cl
    mov ax, [SC_vw]                 ; x: 0, vw/4, vw/2, vw - vw/4, vw - 1
    mov dx, ax
    shr dx, 1
    shr dx, 1                       ; DX = vw / 4
    xor cx, cx
    cmp bl, 1
    jb .x0
    mov cx, dx
    je .x0
    mov cx, ax
    shr cx, 1
    cmp bl, 3
    jb .x0
    mov cx, ax
    sub cx, dx
    cmp bl, 3
    je .x0
    mov cx, ax
    dec cx
.x0:
    mov [SC_fhx], cx                ; SC_fhx = sx
    mov ax, [SC_vh]                 ; y: 0, vh/4, vh/2
    xor cx, cx
    shr ax, 1
    cmp bh, 1
    jb .y0
    mov cx, ax
    ja .y0
    shr cx, 1
.y0:
    mov [SC_fhy], cx                ; SC_fhy = sy
    mov al, [SC_fi]                 ; f = (2e + 8i) & 31, the tail's max(0, f - 6)
    mov cl, 3
    shl al, cl
    add al, [SC_fa]
    and ax, 31
    mov [SC_fkk], ax
    sub ax, FSALV_TAIL
    jge .t
    xor ax, ax
.t:
    call .pt
    mov [SC_tx], ax
    mov [SC_ty], bx
    mov ax, [SC_fkk]
    call .pt
    mov cx, FINK_SALV
    call fl_bline
    inc word [SC_fi]
    cmp word [SC_fi], FSALV_NP
    jb .p
.x:
    ret
.pt:                                ; AX = f -> (AX, BX) = S + ((H - S) f) SAR 5
    mov bp, ax
    mov ax, [SC_vw]
    shr ax, 1
    sub ax, [SC_fhx]
    imul bp
    mov cl, 5
    sar ax, cl
    add ax, [SC_fhx]
    push ax
    mov ax, [SC_vh]
    dec ax
    sub ax, [SC_fhy]
    imul bp
    mov cl, 5
    sar ax, cl
    add ax, [SC_fhy]
    mov bx, ax
    pop ax
    ret
fl_ssrc:    db FSALV_SRC0, FSALV_SRC1, FSALV_SRC2, FSALV_SRC3
            db FSALV_SRC4, FSALV_SRC5, FSALV_SRC6, FSALV_SRC7

; fl_fxsc - rrsim fx_scale(): the centre SC_fc projected and at least
; FX_ZMIN ahead (else CF = 1) -> SC_fcx, SC_fcy, SC_fkx = (fx << 6) / z,
; SC_fky = (fy << 6) / z. Clobbers AX, BX, CX, DX.
fl_fxsc:
    mov cx, [SC_fc + 4]
    cmp cx, FFX_ZMIN
    jl .no
    mov ax, [SC_fc]
    mov bx, [SC_fc + 2]
    call fl_proj
    jc .no
    mov [SC_fcx], ax
    mov [SC_fcy], bx
    mov cx, [SC_fc + 4]
    mov ax, [SC_fx]
    xor dx, dx
    mov dl, ah                      ; DX:AX = fx << 8, then >> 2
    mov ah, al
    xor al, al
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    div cx
    mov [SC_fkx], ax
    mov ax, [SC_fy]
    xor dx, dx
    mov dl, ah
    mov ah, al
    xor al, al
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    div cx
    mov [SC_fky], ax
    clc
    ret
.no:
    stc
    ret

; fl_fxdir - SI -> a direction (FX_DIR, the scratch): SC_fux = d.x kx,
; SC_fuy = d.y ky (16-bit). Clobbers AX, DX.
fl_fxdir:
    mov al, [si]
    cbw
    imul word [SC_fkx]
    mov [SC_fux], ax
    mov al, [si + 1]
    cbw
    imul word [SC_fky]
    mov [SC_fuy], ax
    ret

; fl_fxpt - rrsim fx_pt(): BP = r -> AX, BX = the piece on the view, or CF
; = 1 off it. Uses SC_fux, SC_fuy. Clobbers CX, DX.
fl_fxpt:
    mov cl, 4
    mov bx, bp
    shl bx, cl                      ; r << 4
    mov ax, [SC_fux]
    imul bx
    add dx, [SC_fcx]
    cmp dx, [SC_vw]
    jae .no
    mov cx, dx
    mov ax, [SC_fuy]
    imul bx
    mov bx, [SC_fcy]
    sub bx, dx
    cmp bx, [SC_vh]
    jae .no
    mov ax, cx
    clc
    ret
.no:
    stc
    ret

; fl_fxburst - rrsim fx_burst(): an explosion at SC_fc, AX = its age (<
; EXPL_T), SC_fsd its seed
fl_fxburst:
    mov [SC_fa], ax
    call fl_fxsc
    jnc .go
    ret
.go:
    mov ax, [SC_fa]
    mov bx, FINK_FX0                ; INK_FX[a >> 4]
    cmp al, 16
    jb .i
    mov bx, FINK_FX1
    cmp al, 32
    jb .i
    mov bx, FINK_FX2
.i:
    mov [SC_fink], bx
    mov bl, 5                       ; the tail: (5a - EXPL_T) >> 2, or 0
    mul bl
    sub ax, FEXPL_T
    jg .k
    xor ax, ax
.k:
    sar ax, 1
    sar ax, 1
    mov [SC_fkk], ax
    mov word [SC_fi], 0
.f:
    cmp word [SC_nl], RRSC_MAXLINE  ; (the packet full: nothing more drawn)
    jae .core
    mov ax, [SC_fsd]                ; j = ((seed >> 4) + 5i) & 15
    mov cl, 4
    shr ax, cl
    mov bx, [SC_fi]
    mov dx, bx
    shl bx, 1
    shl bx, 1
    add bx, dx
    add ax, bx
    and ax, 15
    mov si, ax
    shl si, 1
    add si, ax
    add si, SC_fxdir
    mov cl, dl                      ; v = FX_V0 + ((seed >> 2i) & 3)
    shl cl, 1
    mov ax, [SC_fsd]
    shr ax, cl
    and ax, 3
    add ax, FFX_V0
    push ax
    call fl_fxdir
    pop ax
    push ax
    mul byte [SC_fa]                ; head: v x a
    mov bp, ax
    call fl_fxpt
    pop dx
    jc .nf
    mov [SC_fhx], ax
    mov [SC_fhy], bx
    mov ax, dx                      ; tail: v x kk
    mul word [SC_fkk]
    mov bp, ax
    call fl_fxpt
    jc .nf
    mov [SC_tx], ax
    mov [SC_ty], bx
    mov ax, [SC_fhx]
    mov bx, [SC_fhy]
    mov cx, [SC_fink]
    call fl_bline
.nf:
    inc word [SC_fi]
    cmp word [SC_fi], FFX_NFRAG
    jb .f
.core:
    cmp byte [SC_fa], FFX_CORE      ; the fireball
    jae .x
    mov ax, [SC_fcx]
    mov bx, [SC_fcy]
    mov dx, RRMK_FLARE | FINK_FX0 << 8
    jmp fl_fmark
.x:
    ret

; fl_fmark - a flare-kind mark at (AX, BX), DX = kind | ink << 8
fl_fmark:
    mov [SC_mk], ax
    mov [SC_mk + 2], bx
    mov [SC_mk + 4], ax
    mov [SC_mk + 6], bx
    mov ax, dx
    jmp fl_mark

; fl_fdfield - rrsim fd_field(): the field at SI (its centre in SC_fc, its
; seed in SC_fsd) as ONE RRSC_FIELD record (REGULUS-SPEC 12.10.7) - its
; centre and radii in pixels, the seed, its pieces' count, the tick, the two
; inks - and RRSF_FIELD in the flags: R3D makes the pieces. Keeps DI
fl_fdfield:
    mov ax, [si + FST_trange]
    cmp ax, FFD_DRAW
    jae .x
    push si
    call fl_fxsc
    pop si
    jc .x
    mov al, [es:RRSC_NFIELD]
    cmp al, RRSC_MAXFIELD
    jae .x
    inc byte [es:RRSC_NFIELD]
    or byte [es:RRSC_FLAGS], RRSF_FIELD
    mov bx, RRSC_FIELD              ; its record: the first or the second
    or al, al                       ; (no MUL)
    jz .r0
    add bx, RRSFD_SIZE
.r0:
%if RRSC_MAXFIELD != 2
 %error "fl_fdfield's record: two fields"
%endif
    mov ax, [SC_fcx]
    mov [es:bx + RRSFD_CX], ax
    mov ax, [SC_fcy]
    mov [es:bx + RRSFD_CY], ax
    mov al, [si + FST_tage]         ; the embers' ink: INK_FD_HOT[tage >> 5]
    mov dl, al                      ; (RR_ABI 18)
    mov cl, 5
    shr al, cl
    push bx
    mov bx, fl_fdhot
    cs xlatb                        ; (the table is the module's: DS is STATE)
    mov ah, [SC_frl]                ; THE ROLL (RR_ABI 20): rrsim fd_roll(),
    mov cx, [SC_fc]                 ; where the world's up (WY) lies on the
    cmp cx, [SC_fwy + 6]            ; view AT THE FIELD - in its own frame,
    jne .rm                         ; the view turned the shortest way to it
    mov cx, [SC_fc + 2]             ; (night_vec's): a yaw or a pitch moves
    cmp cx, [SC_fwy + 8]            ; the wreck without turning it. Made
    jne .rm                         ; again only when WY or the centre moved
    mov cx, [SC_fc + 4]
    cmp cx, [SC_fwy + 10]
    jne .rm
    mov cx, [FS_WY]
    cmp cx, [SC_fwy]
    jne .rm
    mov cx, [FS_WY + 2]
    cmp cx, [SC_fwy + 2]
    jne .rm
    mov cx, [FS_WY + 4]
    cmp cx, [SC_fwy + 4]
    jne .rm
    mov cx, [si + FST_trange]       ; (and the range, in D)
    add cx, [SC_fc + 4]
    cmp cx, [SC_fd]
    je .rk
.rm:
    push dx
    push si
    push di
    push bp
    push ax
    mov ax, [FS_WY]                 ; the key
    mov [SC_fwy], ax
    mov ax, [FS_WY + 2]
    mov [SC_fwy + 2], ax
    mov ax, [FS_WY + 4]
    mov [SC_fwy + 4], ax
    mov cx, [si + FST_trange]       ; D = trange + c.z (unsigned: |c|, which
    mov si, [SC_fc]                 ; a turn leaves alone)
    mov [SC_fwy + 6], si            ; SI, DI, BP = c (c.z >= FX_ZMIN: ahead)
    mov di, [SC_fc + 2]
    mov [SC_fwy + 8], di
    mov bp, [SC_fc + 4]
    mov [SC_fwy + 10], bp
    add cx, bp
    mov [SC_fd], cx
%macro FD_S14 0                     ; CX = (CX:BX - DX:AX) >> 14, floored
    sub bx, ax
    sbb cx, dx
    shl bx, 1
    rcl cx, 1
    shl bx, 1
    rcl cx, 1
%endmacro
%macro FD_H14 0                     ; DX = DX:AX >> 14, floored
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
%endmacro
    mov ax, [FS_WY]                 ; ux = (L.x c.z - c.x L.z) >> 14
    imul bp
    mov bx, ax
    mov cx, dx
    mov ax, [FS_WY + 4]
    imul si
    FD_S14
    push cx
    mov ax, [FS_WY + 2]             ; uy = (L.y c.z - c.y L.z) >> 14
    imul bp
    mov bx, ax
    mov cx, dx
    mov ax, [FS_WY + 4]
    imul di
    FD_S14
    push cx
    mov ax, [FS_WY]                 ; w = (L.x c.y - L.y c.x) >> 14
    imul di
    mov bx, ax
    mov cx, dx
    mov ax, [FS_WY + 2]
    imul si
    FD_S14
    mov ax, cx                      ; q = +-((|w| << 14) / D), w's sign
    cwd
    xor ax, dx
    sub ax, dx
    mov bp, dx                      ; BP = w's sign (0 or -1)
    mov dx, ax
    shr dx, 1
    shr dx, 1
    mov cl, 14
    shl ax, cl
    div word [SC_fd]
    xor ax, bp
    sub ax, bp
    mov bx, ax
    imul si                         ; Y = uy - ((c.x q) >> 14)
    FD_H14
    pop cx
    sub cx, dx
    mov ax, bx
    imul di                         ; X = ux + ((c.y q) >> 14)
    FD_H14
    pop si
    add si, dx
    neg si                          ; SI = s = -X, DI = c = Y
    mov di, cx
    mov ax, si
    cwd
    xor ax, dx
    sub ax, dx
    mov cx, ax                      ; CX = |s|
    mov ax, di
    cwd
    xor ax, dx
    sub ax, dx
    mov bx, ax                      ; BX = |c|
    xor bp, bp
    mov ax, cx
    cmp cx, bx                      ; |s| <= |c|: atan(|s| / |c|); else 64 -
    jbe .o1                         ; atan(|c| / |s|)
    xchg ax, bx
    inc bp
.o1:
    or bx, bx                       ; (0, 0): 0
    jz .o2
    mov dx, ax                      ; DX:AX = the small one << 6
    mov cl, 6
    shl ax, cl
    mov cl, 10
    shr dx, cl
    div bx                          ; 0..64
    mov bx, fd_atan
    cs xlatb
.o2:
    or bp, bp
    jz .o4
    neg al
    add al, 64
.o4:
    or di, di                       ; c < 0: 128 - a
    jns .o5
    neg al
    add al, 128
.o5:
    or si, si                       ; s < 0: -a
    jns .o6
    neg al
.o6:
    mov [SC_frl], al
    mov cl, al
    pop ax
    mov ah, cl                      ; AL = the embers' ink, AH = the roll
    pop bp
    pop di
    pop si
    pop dx
.rk:
    pop bx
    mov [es:bx + RRSFD_HOT], ax
    mov al, [si + FST_trad]         ; rad = (trad << 4) + (tage >> FD_DRIFT):
    xor ah, ah                      ; the pieces drift out
    mov cl, 4
    shl ax, cl
    xor dh, dh
%rep FFD_DRIFT
    shr dl, 1
%endrep
    add ax, dx
    mov [SC_fa], ax
    mul word [SC_fkx]               ; rx = min(FD_RMAX, (rad kx) >> 6)
    call .sat
    mov [es:bx + RRSFD_RX], al
    shr al, 1                       ; n = min(FD_N, FD_N0 + (rx >> 2))
    shr al, 1
    add al, FFD_N0
    cmp al, FFD_N
    jbe .n
    mov al, FFD_N
.n:
    mov [es:bx + RRSFD_N], al
    mov ax, [SC_fa]
    mul word [SC_fky]               ; ry likewise by ky
    call .sat
    mov [es:bx + RRSFD_RY], al
    mov ax, [si + FST_tseed]
    mov [es:bx + RRSFD_SEED], ax
    mov al, [FS_tick]
    mov [es:bx + RRSFD_TICK], al
    mov word [es:bx + RRSFD_INK], FINK_FD0 | FINK_FD1 << 8
.x:
    ret
.sat:                               ; DX:AX >> 6, saturated at FD_RMAX -> AL
    or dx, dx
    jnz .s1
    cmp ax, (FFD_RMAX + 1) << 6
    jae .s1
    mov cl, 6
    shr ax, cl
    ret
.s1:
    mov al, FFD_RMAX
    ret
fl_fdhot:   db FINK_HOT0, FINK_HOT1, FINK_HOT2, FINK_HOT3, FINK_HOT4, FINK_HOT5, FINK_HOT6, FINK_HOT7
fd_atan:    db FFD_ATAN             ; rrsim FD_ATAN: round(atan(q / 64) 128 / pi)
fl_rqg:     db 2, 4, 0              ; rrsim ROUTE_QG: a GOVERNOR's (RR_SIMVER 31)
fl_rdst:    db FROUTE_DSTEP          ; rrsim ROUTE_DSTEP (RR_SIMVER 74, 26.16):
                                    ; the shield delay's step, by routing
fl_rq:      db 2, 3, 1              ; rrsim ROUTE_Q: the shield's quarters of the
                                    ; plant, BAL SHD WPN (RR_SIMVER 22, 19.2)

; --- the data --------------------------------------------------------------
; --- bss ---------------------------------------------------------------------
; THE ARMS FLT reads: the enemies' fits by tier alone (RR_SIMVER 36). THE
; DERIVED SHIP (rrderive.inc, RR_ABI 72) is STN's since RR_ABI 147 - FLT
; far-calls it (RRC_LSTN, REGULUS-SPEC 12.7.13.1), so no engine record
; (rrw_rec), no rrdtab.inc and no rrderive.inc are assembled here
%define RRARMS_NOREC
%define RRARMS_RECONLY
%define RRARMS_ETIER                ; (RR_SIMVER 36: the enemies by tier)
%include "rrarms.inc"
%if RRW_RECSZ != FSW_SIZE
 %error "rr_etier's records are FLT's mounts"
%endif
    times (rr_ctx - $$) - NVX_CTX db 0 ; (rr_ctx at NVX_CTX, as STN's: its
    times NVX_CTX - (rr_ctx - $$) db 0 ; export row reads our RRC_LSTN there)
fl_crct     equ rr_image_end + 0    ; 256 words: the CRC table
fl_sp       equ rr_image_end + 512  ; db player, db enemy (fl_setup)
fl_sseed    equ rr_image_end + 514
    RR_MODULE_END 516
