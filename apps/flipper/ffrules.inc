; =============================================================================
; os8088 - apps/flipper/ffrules.inc - Event Horizon's RULES, a line-for-line
; port of rules(S, keys) in docs/plans/floppy-flipper/sim/ffsim.py
; (sim/RULES.md is that function in plain words). Part of the engine.
;
; A STAND-IN: the plan makes a table's rules a compiled script that the
; guest, the model and the browser all interpret (FLIPPER-SPEC 11). Until
; that script exists the model's own rules are ported here, because they are
; inside the model's step: they write state the physics reads (the kickback,
; the moon's place, the drop bank's reset, the mode, the tilt, game over) and
; the score is in the snapshot tests/flipper/ffe2.py compares. The awards
; below are the model's and are checked by that comparison, step for step.
; =============================================================================

; the step's score, before the multiplier: a dword
%macro FR_ADD 1
    add word [ffp_add], (%1) & 0FFFFh
    adc word [ffp_add + 2], (%1) >> 16
%endmacro

ffp_rules:
    dec word [ffp_tleft]        ; THE USUAL STEP: no clock due, no event
    jz .full                    ; raised, no flipper key pressed. The whole of
    cmp word [ffs_nev], 0       ; the function below would change nothing but
    jne .ev                     ; its four clocks, and those are owed (below)
.usual:
    test byte [ffs_keys], FFI_LEFT | FFI_RIGHT
    jnz .keys
    ret
.keys:
    mov al, [ffs_lastkeys]      ; (held is not pressed)
    not al
    and al, [ffs_keys]
    test al, FFI_LEFT | FFI_RIGHT
    jnz .full
    ret
.ev:                            ; A FLIPPER'S STRIKE ALONE is that step too: the
    cmp word [ffs_nev], 2       ; rules have no line for it (.tab), and a ball
    jne .full                   ; cradled or struck raises one a step
    cmp byte [ffs_ev + 1], FFEV_FLIP
    je .usual
.full:
    call ffp_rules_all
    ; THE FOUR CLOCKS ARE OWED, NOT COUNTED. The model takes one from each of
    ; mode_t, save_t, skill_t and tilt_m every step; nothing reads them but
    ; the rules, on an event, and one of them does something when it ends (the
    ; mode). So the steps since they were last brought up to date are counted
    ; instead - [ffp_tdue0] - [ffp_tleft] - and taken off all four at the next
    ; step that runs the rules in full, which is every step with an event,
    ; and the step the mode's clock ends on: [ffp_tleft] is set to that clock
    ; here (or 65535 steps when it is not running, which the others are held
    ; at 0 through). ANYTHING ELSE THAT READS ONE OF THE FOUR MUST COME
    ; THROUGH HERE FIRST
.arm0:
    mov ax, [ffs_mode_t]
    or ax, ax
    jnz .arm
    dec ax
.arm:
    mov [ffp_tleft], ax
    mov [ffp_tdue0], ax
    ret

; ffp_rules_hold - the rules on a step that ENDS with the ball still held in
; the hole or a wormhole (ffp_step; the state as the model's rules find it).
; THE PLAY CLOCKS STAND IN A HOLD: mode_t, save_t and skill_t lose nothing,
; tilt_m still counts. Owed clocks make that three facts and no test in the
; usual step:
;   - the CAPTURE's step is an event's (EV_HOLE, EV_WORM), so it runs the
;     rules in full: every step owed before it is paid, and its own is paid
;     to tilt_m alone (ffp_rules_all's first lines);
;   - a hold's step comes HERE, not through ffp_rules: [ffp_tleft] does not
;     move, so nothing is owed to anybody and whoever reads a clock as "what
;     is stored less what is owed" (the display's seconds, the lamps) reads
;     one that stands still. tilt_m is counted as it goes;
;   - the RELEASE's step is an event's too (EV_EJECT, EV_SERVE) and by then
;     the state is ST_PLAY: it comes through ffp_rules and is the first step
;     owed.
; A hold's step with an event (a spinner still turning) or a flipper's press
; (the lanes' turn) runs the rules with nothing owed
ffp_rules_hold:
    cmp word [ffs_tilt_m], 0
    je .h1
    dec word [ffs_tilt_m]
.h1:
    cmp word [ffs_nev], 0
    jne .hf
    test byte [ffs_keys], FFI_LEFT | FFI_RIGHT
    jz .hr
    mov al, [ffs_lastkeys]
    not al
    and al, [ffs_keys]
    test al, FFI_LEFT | FFI_RIGHT
    jz .hr
.hf:
    xor cx, cx                  ; (nothing owed: the hold's steps are not)
    xor dx, dx
    call ffp_rules_all.m0
    jmp ffp_rules.arm0
.hr:
    ret

ffp_rules_all:
    mov cx, [ffp_tdue0]         ; CX = the steps owed, this one with them;
    sub cx, [ffp_tleft]         ; DX = the same, for the tilt's meter
    mov dx, cx
    mov ax, [ffs_state]         ; THE CAPTURE'S OWN STEP is not the play
    dec ax                      ; clocks': the model's rules find the state
    cmp ax, FFST_WORM - FFST_HOLE ; held and count tilt_m alone (CX is 1 or
    ja .m0                      ; more here: ffp_rules took this step off)
    dec cx
.m0:
    mov word [ffp_mul], 1       ; Time Dilation doubles everything
    cmp word [ffs_mode], 1
    jne .m1
    inc word [ffp_mul]
.m1:
    mov ax, [ffs_mode_t]
    or ax, ax
    jz .t1
    sub ax, cx
    ja .t0                      ; (it ends on the step it reaches 0, and
    mov word [ffs_mode_t], 0    ; [ffp_tleft] was set so this is that step)
    mov al, [ffs_mode]
    FP_EMIT FFEV_MODE_END, al
    mov word [ffs_mode], 0
    jmp short .t1
.t0:
    mov [ffs_mode_t], ax
.t1:
    mov bx, ffs_save_t
    call .owe
    mov bx, ffs_skill_t
    call .owe
    mov cx, dx
    mov bx, ffs_tilt_m
    call .owe
    jmp short .t4
.owe:                           ; [bx] -= CX, not under 0
    mov ax, [bx]
    sub ax, cx
    jae .o1
    xor ax, ax
.o1:
    mov [bx], ax
    ret
.t4:
    mov al, [ffs_lastkeys]      ; lane change, on a flipper's press
    not al
    and al, [ffs_keys]
    mov dl, al
    test dl, FFI_LEFT
    jz .k1
    mov al, [ffs_lanes]
    mov ah, al
    shl al, 1
    shr ah, 1
    shr ah, 1
    or al, ah
    and al, 7
    mov [ffs_lanes], al
.k1:
    test dl, FFI_RIGHT
    jz .k2
    mov al, [ffs_lanes]
    mov ah, al
    shr al, 1
    shl ah, 1
    shl ah, 1
    or al, ah
    and al, 7
    mov [ffs_lanes], al
.k2:
    cmp word [ffs_nev], 0       ; NO EVENT, the usual step: nothing is read,
    jne .k3                     ; nothing is added and the score is as it was
    ret
.k3:
    xor ax, ax
    mov [ffp_add], ax
    mov [ffp_add + 2], ax
    xor si, si                  ; events the rules add are read in the same pass
.ev:
    cmp si, [ffs_nev]
    jb .e0
    jmp .done
.e0:
    mov ax, [ffs_ev + si]
    inc si
    inc si
    push si
    mov bl, ah                  ; BL = the code, AL = its argument
    xor ah, ah
    mov [ffp_arg], ax
    xor bh, bh
    cmp bl, FFEV_BALL_END
    ja .next
    shl bx, 1
    jmp [.tab + bx]
.next:
    pop si
    jmp short .ev
    align 2, db 0
.tab:
    dw .next                    ; (0)
    dw .next, .bumper, .sling, .standup, .drop, .toplane, .spin, .orbit, .arch
    dw .hole, .worm, .next, .rampdone, .next, .inlane, .outlane, .next, .drain
    dw .launch, .moon, .next, .next, .nudge, .next, .serve, .next, .next, .next
    dw .next, .next, .next, .next, .next, .next, .next, .next, .next, .next

%if FFEV_FLIP != 21
 %error "ffp_rules takes the event with no line, 21, for a flipper's strike"
%endif
.bumper:
    cmp word [ffs_mode], 4      ; Hawking Radiation: each hit is worth more
    jne .b1
    mov ax, 500
    mul word [ffs_hawk]
    add [ffp_add], ax
    adc [ffp_add + 2], dx
    cmp word [ffs_hawk], 10
    jge .b2
    inc word [ffs_hawk]
    jmp short .b2
.b1:
    FR_ADD 100
.b2:
    inc word [ffs_bonus]
    jmp .next
.sling:
    FR_ADD 10
    jmp .next
.standup:
    call .target
    cmp word [ffp_arg], 2
    jl .su1
    mov word [ffs_kickback], 1
    jmp .next
.su1:
    mov ax, [ffs_moon]
    inc ax
    and ax, 7
    mov [ffs_moon], ax
    jmp .next
.target:                        ; 2500 in Spaghettification, else 500
    cmp word [ffs_mode], 5
    jne .tg1
    FR_ADD 2500
    ret
.tg1:
    FR_ADD 500
    ret
.drop:
    cmp word [ffs_fin], 0       ; (2500 in the Singularity too)
    je .dr0
    FR_ADD 2500 - 500
.dr0:
    call .target
    add word [ffs_bonus], 2
    cmp word [ffs_drops], 0
    jne .dr1
    mov ax, [ffq + FFQ_DROP_RESET]
    mov [ffs_drop_t], ax
    mov byte [ffp_busy], 1
    mov al, 7
    call .finjack               ; a jackpot of the Singularity's, or a lock lit
    jnz .dr1
    FR_ADD 5000
    mov word [ffs_lock_lit], 1
    FP_EMIT FFEV_HORIZON
.dr1:
    jmp .next
; fin_jackpot(): AL = FFEV_FINALE's argument, a lit shot's. ZF = 1: no Singularity
; runs and nothing is done; else 10,000, and the hole is worth as much more
.finjack:
    cmp word [ffs_fin], 0
    je .fj9
    FP_EMIT FFEV_FINALE, al
    FP_EMIT FFEV_JACKPOT, 3
    FR_ADD 10000
    cmp word [ffs_fin_v], 60000
    jae .fj8
    add word [ffs_fin_v], 10000
.fj8:
    or al, 1                    ; (ZF = 0)
.fj9:
    ret
.toplane:
    FR_ADD 500
    cmp word [ffs_skill_t], 0   ; THE FIRST top lane after a launch settles
    je .tl1                     ; the skill shot: the wanted one makes it,
    mov word [ffs_skill_t], 0   ; another ends the offer
    mov ax, [ffp_arg]
    cmp ax, [ffs_skill_lane]
    jne .tl1
    FR_ADD 5000
    FP_EMIT FFEV_SKILL
.tl1:
    mov cl, [ffp_arg]
    mov al, 1
    shl al, cl
    or [ffs_lanes], al
    cmp byte [ffs_lanes], 7
    jne .tl3
    mov word [ffs_lanes], 0
    cmp word [ffs_mult], 6
    jge .tl2
    inc word [ffs_mult]
.tl2:
    FR_ADD 2000
    FP_EMIT FFEV_LANES
.tl3:
    jmp .next
.spin:
    FR_ADD 100
    jmp .next
.orbit:
    mov ax, [ffp_arg]
    mov [ffs_orb_side], ax
    mov ax, [ffs_t]
    mov [ffs_orb_t], ax
    mov ax, [ffs_t + 2]
    mov [ffs_orb_t + 2], ax
    jmp .next
.arch:
    mov ax, [ffs_orb_t]         ; orb_t and t - orb_t < ORBIT_WIN and the
    mov dx, [ffs_orb_t + 2]     ; other side
    mov bx, ax
    or bx, dx
    jz .ar9
    mov bx, [ffs_t]
    mov cx, [ffs_t + 2]
    sub bx, ax
    sbb cx, dx
    jnz .ar9
    cmp bx, [ffq + FFQ_ORBIT_WIN]
    jae .ar9
    mov ax, [ffp_arg]
    cmp ax, [ffs_orb_side]
    je .ar9
    cmp word [ffs_fin], 0       ; (the Singularity: 10,000 whichever it was)
    jne .ar3
    mov ax, 1000
    mov bx, [ffs_last_orbit]
    or bx, bx
    js .ar1
    cmp bx, [ffs_orb_side]
    je .ar1
    mov ax, 2000
.ar1:
    cmp word [ffs_mode], 3
    jne .ar2
    mov bx, ax                  ; x 5
    shl ax, 1
    shl ax, 1
    add ax, bx
.ar2:
    add [ffp_add], ax
    adc word [ffp_add + 2], 0
.ar3:
    mov ax, [ffs_orb_side]
    mov [ffs_last_orbit], ax
    add word [ffs_bonus], 3
    FP_EMIT FFEV_ORBIT_DONE, al
    mov al, [ffs_orb_side]
    add al, 5
    call .finjack
.ar9:
    xor ax, ax
    mov [ffs_orb_t], ax
    mov [ffs_orb_t + 2], ax
    jmp .next
.rampdone:
    add word [ffs_bonus], 5
    mov al, 4
    call .finjack
    jnz .rd3
    cmp word [ffs_mode], 3
    jne .rd1
    FR_ADD 12500
    jmp short .rd2
.rd1:
    FR_ADD 2500
.rd2:
    mov word [ffs_hole_lit], 1
.rd3:
    jmp .next
.hole:
    cmp word [ffs_fin], 0       ; THE OPEN HOLE takes a probe of the Singularity's,
    je .h0                      ; and pays for it - not in a tilt
    xor ax, ax
    cmp [ffs_tilted], ax
    je .hf1
    mov [ffs_fin_v], ax
.hf1:
    mov ax, [ffs_fin_v]
    add [ffp_add], ax
    adc word [ffp_add + 2], 0
    FP_EMIT FFEV_FINALE, 8
    FP_EMIT FFEV_JACKPOT, 4
    call .finend
    jmp .next
.finend:                        ; that probe is done: the next, no tilt on it
    inc word [ffs_fin]
    xor ax, ax
    mov [ffs_tilted], ax
    mov [ffs_tilt_m], ax
    ret
.h0:
    cmp word [ffs_lock_lit], 0
    je .h1
    mov word [ffs_lock_lit], 0
    inc word [ffs_locks]
    FR_ADD 5000
    mov word [ffs_hole_serve], 1
    mov word [ffs_saved], 0     ; (the ball served after a lock is a new one)
    mov al, [ffs_locks]
    FP_EMIT FFEV_LOCK, al
    cmp word [ffs_locks], 3
    jne .h9
    FR_ADD 100000
    FP_EMIT FFEV_SINGULARITY
    FP_EMIT FFEV_JACKPOT, 2     ; (the Singularity's 100,000)
    mov word [ffs_fin], 1       ; ...AND IT BEGINS (FLIPPER-SPEC 94): the three are
    mov ax, [ffs_score]         ; let go one at a time (ffp_held, ffp_free). No mode
    mov [ffs_fin_s0], ax        ; runs in it, no save, no skill shot
    mov ax, [ffs_score + 2]
    mov [ffs_fin_s0 + 2], ax
    xor ax, ax
    mov [ffs_fin_v], ax
    mov [ffs_fin_v + 2], ax
    mov [ffs_hole_serve], ax
    mov [ffs_mode], ax
    mov [ffs_mode_t], ax
    mov [ffs_save_t], ax
    mov [ffs_skill_t], ax
    jmp .next
.h1:
    cmp word [ffs_hole_lit], 0
    je .h2
    mov word [ffs_hole_lit], 0
    mov ax, [ffs_next_mode]
    mov [ffs_mode], ax
    inc ax
    cmp ax, 5
    jle .h1a
    mov ax, 1
.h1a:
    mov [ffs_next_mode], ax
    mov ax, [ffq + FFQ_MODE_T]
    mov [ffs_mode_t], ax
    mov word [ffs_hawk], 1
    FR_ADD 2000
    mov al, [ffs_mode]
    FP_EMIT FFEV_MODE, al
    jmp .next
.h2:
    cmp word [ffs_mode], 2      ; Gravity Shift: the hole is the jackpot
    jne .h3
    FR_ADD 10000
    FP_EMIT FFEV_JACKPOT, 1
    jmp .next
.h3:
    FR_ADD 1000
.h9:
    jmp .next
.worm:
    FR_ADD 1500
    jmp .next
.inlane:
    FR_ADD 100
    jmp .next
.outlane:
    FR_ADD 1000
    jmp .next
.moon:
    FR_ADD 250
    jmp .next
.serve:
    mov ax, [ffs_skill_lane]
    inc ax
    cmp ax, 2
    jle .sv1
    xor ax, ax
.sv1:
    mov [ffs_skill_lane], ax
    jmp .next
.launch:
    xor ax, ax                  ; ONE save a ball: a ball a save served has
    cmp [ffs_saved], ax         ; none
    jne .ln1
    mov ax, [ffq + FFQ_SAVE_T]
.ln1:
    mov [ffs_save_t], ax
    mov ax, [ffq + FFQ_SKILL_T]
    mov [ffs_skill_t], ax
    jmp .next
.nudge:
    mov ax, [ffq + FFQ_TILT_ADD]
    add [ffs_tilt_m], ax
    mov ax, [ffs_tilt_m]
    cmp ax, [ffq + FFQ_TILT_MAX]
    jle .ng1
    cmp word [ffs_tilted], 0
    jne .ng1
    mov word [ffs_tilted], 1
    FP_EMIT FFEV_TILT
.ng1:
    jmp .next
.drain:
    cmp word [ffs_fin], 0       ; a probe lost is no ball lost
    je .dn0
    call .finend
    call ffp_fint
    jmp .next
.dn0:
    cmp word [ffs_save_t], 0
    je .dn1
    cmp word [ffs_tilted], 0
    jne .dn1
    mov word [ffs_save_t], 0    ; ball save: the same ball again, ONCE - the
    mov word [ffs_saved], 1     ; ball it serves is launched with no save
    FP_EMIT FFEV_SAVED
    jmp .next
.dn1:
    mov word [ffs_saved], 0
    xor ax, ax                  ; last_bonus = 0 if tilted else bonus x 100 x mult
    xor dx, dx
    cmp word [ffs_tilted], 0
    jne .dn2
    mov ax, 100
    mul word [ffs_bonus]        ; DX:AX = bonus x 100
    mov bx, ax
    mov ax, dx
    mul word [ffs_mult]
    mov cx, ax                  ; the high word's part
    mov ax, bx
    mul word [ffs_mult]
    add dx, cx
.dn2:
    mov [ffs_last_bonus], ax
    mov [ffs_last_bonus + 2], dx
    add [ffs_score], ax
    adc [ffs_score + 2], dx
    xor ax, ax
    mov [ffs_bonus], ax
    mov [ffs_tilted], ax
    mov [ffs_tilt_m], ax
    mov [ffs_mode], ax
    mov [ffs_mode_t], ax
    mov word [ffs_kickback], 1
    mov ax, [ffq + FFQ_BONUS_T] ; the count stays up to be read
    mov [ffs_timer], ax
    mov word [ffs_bonus_hold], 1
    mov al, [ffs_ball]
    FP_EMIT FFEV_BALL_END, al
    inc word [ffs_ball]
    mov ax, [ffe_balls]
    cmp [ffs_ball], ax
    jle .dn3
    mov [ffs_ball], ax
    mov word [ffs_state], FFST_OVER
    FP_EMIT FFEV_OVER
.dn3:
    jmp .next
.done:
    cmp word [ffs_tilted], 0
    jne .r
    mov ax, [ffp_add]           ; score += add x mul (1 or 2)
    mov dx, [ffp_add + 2]
    cmp word [ffp_mul], 2
    jne .sc
    shl ax, 1
    rcl dx, 1
.sc:
    add [ffs_score], ax
    adc [ffs_score + 2], dx
.r:
    cmp word [ffs_fin], 4       ; the Singularity's total, as it stands
    jne .rr
    cmp word [ffs_state], FFST_DRAINED
    jne .rr
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    sub ax, [ffs_fin_s0]
    sbb dx, [ffs_fin_s0 + 2]
    mov [ffs_fin_v], ax
    mov [ffs_fin_v + 2], dx
.rr:
    ret
