; =============================================================================
; os8088 - apps/flipper/ffehf.inc - EVENT HORIZON'S half of the frame (FLIPPER-SPEC 84): its
; props' walk and its lamps, the display's director, the music it wants, its
; events' words and effects, its clip's camera. Moved out of ffeng.asm whole
; =============================================================================
; -----------------------------------------------------------------------------
; ffe_props - THE WALK. Ancestor: bzwheel.inc bz_props (4,735 clocks a frame
; before its quiet walk, 1.8-2.6k after) and bz_ltrue (a lane's true pose from
; the step clock). CHANGED: the quiet test is one word - a hash of the state
; words a pose reads - because this table's props read rules' state, not a
; rotor's period; the blink's phase is a count of steps taken off the model's
; clock (the rate is not a power of two, so bz_ltrue's mask is a subtraction).
; Measured: FLIPPER-SPEC 19. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_props:
    mov byte [ffe_wcn], 0
    mov byte [ffe_btog], 0
    cmp byte [ffe_attr], 0        ; ATTRACT (ffattr.inc): no walk - what each
    je .natt                    ; lamp wants is the show's, and due already
    jmp ffe_queue
.natt:
    ; THE PLUNGER IS A STEP CLOCK'S TOO (FLIPPER-SPEC 58.3): its pose is the
    ; charge's, a pose every few images of a pull, and a ball lying on the
    ; plunger is a contact every step - every image of a pull is long. Looked
    ; at here, in every image that has a charge or a launch's way back
    mov ax, [ffs_charge]
    or ax, [ffe_plrel]
    jz .npl
    mov bl, [ffe_pli]
    cmp bl, 0FFh
    je .npl
    call ffe_plpose
    mov bl, [ffe_pli]
    xor bh, bh
    mov di, bx
    cmp al, [ffe_ptru + di]
    je .npl
    call ffe_due
.npl:
    cmp byte [ffe_long], 0      ; A LONG IMAGE (ffe_play) with the drop bank
    je .nl                      ; as it was: nothing is looked at - the blink
    mov ax, [ffs_drops]         ; and a struck prop's count are a step clock's
    cmp ax, [ffe_pdrops]        ; and a walk's, and the next image finds them
    jne .nl                     ; - and what is waiting still ages
    ; ...BUT THE BLINK IS A CLOCK'S (FLIPPER-SPEC 54): a turn that was due
    ; an image ago is made now, with the wanted shot's lamps as the last walk
    ; listed them, and nothing else is looked at. It waited for "the next
    ; image", which a run of long images has none of
    mov ax, [ffs_t]
    sub ax, [ffe_bkt]
    sub ax, [ffe_blinkn]
    jb .lq
    mov dx, [ffq + FFQ_STEPS]   ; (an image's steps)
    test byte [ffe_set], FFS_RATE2
    jz .l0
    shr dx, 1
.l0:
    cmp ax, dx
    jae .lb
.lq:
    jmp ffe_queue
.lb:
    mov byte [ffe_lonly], 1
    jmp short .nl0
.nl:
    mov byte [ffe_lonly], 0
.nl0:
    ; the blink, off the step clock
    mov ax, [ffs_t]
    mov dx, ax
    sub dx, [ffe_bkt]
    cmp dx, [ffe_blinkn]
    jb .nb
    add dx, dx                  ; (far behind - a pause, a new game: from now)
    jc .rs
    shr dx, 1
    sub dx, [ffe_blinkn]
    cmp dx, [ffe_blinkn]
    jb .step
.rs:
    mov [ffe_bkt], ax
    jmp short .tg
.step:
    mov dx, [ffe_blinkn]
    add [ffe_bkt], dx
.tg:
    xor byte [ffe_bk], 1
    mov byte [ffe_btog], 1
.nb:
    cmp byte [ffe_lonly], 0
    je .nb1
    jmp .quiet
.nb1:
    ; THE SCOOPS (FLIPPER-SPEC 32): a ball being fed - over an orbit's foot
    ; and going down, the test the model's own damper makes there - springs
    ; that side's for its frames, counted as a struck prop's are (below). No
    ; event exists for it and none is needed (the record). About 120 clocks
    mov al, [ffs_reg]
    xor bx, bx
    cmp al, [ffo + FFO_R_FOOT_L]
    je .sc
    inc bx
    cmp al, [ffo + FFO_R_FOOT_R]
    jne .nsc
.sc:
    cmp word [ffs_vy], 0
    jle .nsc
    mov bl, [ffe_sci + bx]
    cmp bl, 0FFh                ; (a card that shows none: the VGA)
    je .nsc
    mov al, [ffe_scn]
    mov [ffe_pt + bx], al
    mov byte [ffe_pact], 1
.nsc:
    ; THE QUIET WALK: a hash of the state words a pose reads. While it
    ; stands, only what runs on a clock is looked at: the wanted shot's
    ; lamps when the blink turns, a struck prop counting its frames, a
    ; spinner turning
    mov ax, [ffs_lanes]
%macro FFE_SG 1
    rol ax, 1
    xor ax, [%1]
%endmacro
    FFE_SG ffs_drops
    FFE_SG ffs_locks
    FFE_SG ffs_lock_lit
    FFE_SG ffs_hole_lit
    FFE_SG ffs_mode
    FFE_SG ffs_next_mode
    FFE_SG ffs_mult
    FFE_SG ffs_kickback
    FFE_SG ffs_state
    FFE_SG ffs_tilted
    FFE_SG ffs_gate
    FFE_SG ffs_moon
    FFE_SG ffs_skill_lane
    rol ax, 1                   ; (THE CHARGE, THAT THERE IS ONE: its pose is .npl's,
    cmp word [ffs_charge], 1    ; and by its value a pull was a full walk in every
    sbb ax, 0                   ; image of it)
    FFE_SG ffs_bonus_hold
    rol ax, 1
    mov cl, [ffs_reg]           ; (the ball in the plunger's lane, or not)
    cmp cl, [ffo + FFO_R_PLUNGER]
    jne .sg1
    inc ax
.sg1:
    rol ax, 1
    cmp word [ffs_cool_worm], 1 ; (a clock: whether it runs)
    sbb ax, 0
    rol ax, 1
    cmp word [ffs_spin_v], 1    ; (a spinner: whether it turns)
    sbb ax, 0
    rol ax, 1
    cmp word [ffs_spin_v + 2], 1
    sbb ax, 0
    rol ax, 1
    mov cx, [ffp_tdue0]         ; (rules' clocks are owed steps: ffrules.inc)
    sub cx, [ffp_tleft]
    cmp [ffs_save_t], cx
    sbb ax, 0
    rol ax, 1
    cmp [ffs_skill_t], cx
    sbb ax, 0
    cmp ax, [ffe_sig]
    mov [ffe_sig], ax
    jne .walk
    cmp byte [ffe_pdirty], 0
    jne .walk
    cmp byte [ffe_flact], 0     ; a flash: has the first of them run out?
    je .quiet
    mov ax, [ffe_flmin]
    sub ax, [ffs_t]
    jle .walk
.quiet:
    cmp byte [ffe_btog], 0      ; the blink turned: the wanted shot's lamps
    je .q1                      ; ([ffe_wl], as the last walk listed them)
    xor si, si
.bl:
    mov ax, si
    cmp al, [ffe_wln]
    jae .bh
    mov bl, [ffe_wl + si]
    xor bh, bh
    mov al, [ffe_bk]
    xor ah, ah
    push si
    call .lamp
    pop si
    inc si
    jmp short .bl
.bh:
    call ffx_ringq              ; ...and the hole's ring, when it blinks
    je .q1
    mov bl, [ffe_holes]
    cmp bl, 0FFh
    je .q1
    xor bh, bh
    mov di, bx
    mov al, [ffe_bk]
    xor ah, ah
    call ffe_due
.q1:
    cmp byte [ffe_lonly], 0     ; (a long image: the blink was all)
    jne .done
    xor bx, bx                  ; a spinner turning: its quarter, or a blur
.sn:
    cmp word [ffs_spin_v + bx], 0
    je .sn1
    push bx
    call ffe_spinp
    shr bx, 1
    mov bl, [ffe_spi + bx]
    mov di, bx
    cmp bl, 0FFh
    je .sn0
    call ffe_due
.sn0:
    pop bx
.sn1:
    inc bx
    inc bx
    cmp bx, 4
    jb .sn
    cmp byte [ffe_pact], 0      ; a struck prop counting its frames: those
    je .done                    ; that count, and those shown struck
    mov byte [ffe_oq], 1
    jmp .others
.done:
    jmp ffe_queue
.lamp:                          ; lamp BX is AX now
    mov [ffe_lit + bx], al
    mov [ffe_litp + bx], al
    mov bl, [ffe_lspr + bx]
    cmp bl, 0FFh
    je .lr
    mov di, bx
    call ffe_due
.lr:
    ret
.walk:
    ; A LONG FRAME PUTS THE WALK OFF (FLIPPER-SPEC 19.5): more than a
    ; refresh gone since the sync and the drop bank as it was - nothing the
    ; ball can hit has changed - and the lamps wait an image
    mov ax, [ffs_drops]
    cmp ax, [ffe_pdrops]
    jne .now
    cmp byte [ffe_wput], FFE_LMAX ; (put off that many images running: now)
    jae .now
    call ffe_wnow
    jc .late
    cmp ax, [ffe_k + FFK_REFP]
    jbe .now
.late:
    mov byte [ffe_pdirty], 1
    inc byte [ffe_wput]
    inc word [ffe_wlate]
    jmp ffe_queue
.now:
    mov byte [ffe_wput], 0
..@ffe_t_walk0:
    mov ax, [ffs_drops]
    mov [ffe_pdrops], ax
    mov byte [ffe_pdirty], 0
    call ffe_lamps
    ; THE LAMPS: only those whose answer changed are looked at
    push ds
    pop es
    mov si, ffe_lit
    mov di, ffe_litp
    mov cx, FFJ_NLAMP
.ld:
    repe cmpsb
    je .lde
    mov al, [si - 1]
    mov [di - 1], al
    push cx
    push si
    push di
    mov bx, si
    sub bx, ffe_lit + 1
    mov bl, [ffe_lspr + bx]
    cmp bl, 0FFh
    je .ln
    xor bh, bh
    mov di, bx
    xor ah, ah
    call ffe_due
.ln:
    pop di
    pop si
    pop cx
    or cx, cx
    jnz .ld
.lde:
    mov byte [ffe_oq], 0
.others:
    ; THE OTHER PROPS: a sling, a spinner, the plunger, the moon...
    mov byte [ffe_pact], 0
    xor si, si
.o:
    mov ax, si
    cmp al, [ffe_oln]
    jb .o0
..@ffe_t_walk1:
    jmp ffe_queue
.o0:
    xor bh, bh
    mov bl, [ffe_ol + si]
    mov di, bx                  ; DI = the sprite
    cmp byte [ffe_oq], 0
    je .o1
    cmp byte [ffe_pt + di], 0   ; (only what counts, or is shown struck)
    jne .o1
    shl bx, 1
    cmp word [ffe_pose + bx], 0
    jne .o1
    inc si
    jmp short .o
.o1:
    xor ax, ax
    xor bh, bh
    mov bl, [ffe_ka + di]       ; BX = FFJD_A
    mov cl, [ffe_kind + di]
    cmp cl, FFJK_MOON
    jne .k2
    cmp bx, [ffs_moon]
    je .mh
    mov byte [ffe_pt + di], 0   ; away
    jmp short .have
.mh:
    inc ax                      ; here - and hit, while it counts
.ev:
    cmp byte [ffe_pt + di], 0
    je .have
    dec byte [ffe_pt + di]
    mov byte [ffe_pact], 1      ; (it is shown struck; the walk comes again)
    inc ax
    jmp short .have
.k2:
    cmp cl, FFJK_EVENT
    je .ev
    cmp cl, FFJK_SPIN
    jne .k4
    shl bx, 1
    call ffe_spinp
    jmp short .have
.k4:
    cmp cl, FFJK_PLUNGE
    jne .k5
    call ffe_plpose
    jmp short .have
.k5:
    cmp cl, FFJK_SCOOP          ; a scoop: sprung while it counts
    je .ev
    cmp cl, FFJK_MOOD           ; the mood: while its mode runs, and in the
    jne .k5a                    ; Singularity's dark
    cmp bx, [ffs_mode]
    je .k5m
    call ffx_darkq
    jne .have
.k5m:
    inc ax
    jmp short .have
.k5a:
    cmp cl, FFJK_LOCK           ; a locked probe: while it is one of the locks
    jne .k5b
    cmp bx, [ffs_locks]
    jae .have
    inc ax
    jmp short .have
.k5b:
    cmp cl, FFJK_DISK
    jne .k6
    call ffx_diskp
    jmp short .have
.k6:                            ; (FFJK_HOLE) blinking for a lock; else open
    call ffx_ringq              ; while the hole is lit (the record's rule)
    je .h1
    mov al, [ffe_bk]
    jmp short .have
.h1:
    cmp word [ffs_hole_lit], 0
    je .have
    cmp word [ffs_fin], 0
    jne .have
    inc ax
.have:
    cmp al, [ffe_ptru + di]     ; (as the last walk had it, and as asked: ffe_due
    jne .hv1                    ; would do nothing)
    mov bx, di
    shl bx, 1
    cmp ax, [ffe_pose + bx]
    je .hv2
.hv1:
    push si
    call ffe_due
    pop si
.hv2:
    inc si
    jmp .o

; ffx_turnq - ZF = 1: the Singularity runs and no ball moves - and it is not the total
; that is on show. Keeps every register
ffx_turnq:
    cmp word [ffs_state], FFST_HOLE
    je .h
    cmp word [ffs_state], FFST_DRAINED
    jne .r
    cmp word [ffs_fin], 4
    jae .no
.h:
    cmp word [ffs_fin], 0
    je .no
    cmp ax, ax
.r:
    ret
.no:
    or sp, sp
    ret

; ffx_diskp - the disk's pose -> AX (it is 0): sprite DI, BX = its poses (FFJD_A).
; Turning it counts as a struck prop does, so each image looks at it and at little
; else. Clobbers CX, DX
ffx_diskp:
    mov byte [ffe_pt + di], 0
    call ffx_turnq
    jne .r
    inc byte [ffe_pt + di]
    mov byte [ffe_pact], 1
%if FFJD_SIZE != 6
 %error "ffx_diskp has FFJD_SIZE 6"
%endif
    push si
    mov si, di
    shl si, 1
    add si, di
    shl si, 1
    add si, [ffe_drv]
    mov cl, [si + FFJD_B]
    pop si
    xor ch, ch
    mov ax, [ffs_t]             ; steps / FFJD_B, by turns of the poses
    xor dx, dx
    div cx
    xor dx, dx
    div bx
    mov ax, dx
.r:
    ret

; ffx_ringq - ZF = 0: the hole's ring blinks: a lock is lit, or it is open for the
; Singularity's probe. Keeps every register
ffx_ringq:
    cmp word [ffs_lock_lit], 0
    jne .r
    cmp word [ffs_state], FFST_PLAY
    jne .no                     ; (still while the disk turns under it)
    cmp word [ffs_fin], 0
.r:
    ret
.no:
    cmp ax, ax
    ret

; ffx_darkq - ZF = 1: THE SINGULARITY'S DARK (FLIPPER-SPEC 94.2): the third lock's hold
; and the beat after it. Keeps every register
ffx_darkq:
    cmp word [ffs_fin], 1
    jne .r
    cmp word [ffs_state], FFST_PLAY
    jne .d
    or sp, sp                   ; (ZF = 0)
.r:
    ret
.d:
    cmp ax, ax
    ret

; ffe_plpose - the plunger's pose -> AX, 0 to 8. Clobbers BX, CX, DX
ffe_plpose:
    call ffe_pull               ; drawn back: the pose the charge has it in
    or ax, ax
    jnz .r
    mov bx, [ffe_plrel]         ; LET GO, IT IS SEEN ON ITS WAY BACK: for the
    or bx, bx                   ; 4 steps after the launch the pose the pull
    jz .r                       ; had reached, halved; for the next 4,
    mov cx, [ffs_t]             ; quartered; then at rest (sim/ffui.js
    sub cx, [ffe_plt]           ; propPose, PL_SNAP)
    cmp cx, 8
    jb .pb
    mov [ffe_plrel], ax
    ret
.pb:
    mov ax, bx
    call ffe_pullc
    shr ax, 1
    cmp cx, 4
    jb .pb1
    shr ax, 1
.pb1:
    mov byte [ffe_pact], 1      ; (the walk comes again: the next pose is a
.r:                             ; step clock's)
    ret

; ffe_pull - THE PLUNGER'S PULL -> AX, 0 to 8 (sim/ffui.js plungerPull): 0
; unless the state is ST_PLAY, the ball is in the plunger's lane and there
; is a charge; else (2 x charge + PL_STEP - 1) / PL_STEP - two poses a notch.
; ffe_pullc - the same of a charge in AX that is not 0. Clobbers BX, DX
ffe_pull:
    xor ax, ax
    cmp word [ffs_state], FFST_PLAY
    jne ffe_pullc.r
    mov bl, [ffs_reg]
    cmp bl, [ffo + FFO_R_PLUNGER]
    jne ffe_pullc.r
    or ax, [ffs_charge]
    jz ffe_pullc.r
ffe_pullc:
    mov bx, [ffq + FFQ_PL_STEP]
    shl ax, 1
    add ax, bx
    dec ax
    xor dx, dx
    div bx
.r:
    ret

; ffe_ride - THE BALL RIDES THE PLUNGER'S CAP (sim/ffui.js ballDy): while the
; plunger is drawn back and the ball lies on it, the ball is DRAWN that
; pose's lines lower ([ffe_bcy]; the chunk's FFJ_PLDY). After ffe_camera:
; the model's ball does not move and the camera has read the model's line.
; Clobbers AX, BX, CX, DX
ffe_ride:
%ifdef FF_TEST
    mov ax, [ffe_bcy]           ; (the line the camera was given, for its log)
    mov [ffe_bmy], ax
%endif
    cmp word [ffs_charge], 0
    je .r
    call ffe_pull
    or ax, ax
    jz .r
    push ax
    call ffe_held
    pop ax
    or cl, cl
    jz .r
    mov bx, [ffe_l + FFL_FLIP]
    add ax, [bx + FFJ_PLDY]
    add bx, ax
    mov al, [bx]
    xor ah, ah
    add [ffe_bcy], ax
.r:
    ret

; ffe_spinp - spinner BX / 2's pose -> AX: a blur over FFJ_SPINB a step, else
; the quarter spin_a has turned to. Preserves BX, SI
ffe_spinp:
    push si
    mov si, [ffe_l + FFL_FLIP]
    mov ax, 4
    mov dx, [ffs_spin_v + bx]
    cmp dx, [si + FFJ_SPINB]
    ja .sp
    xor ax, ax
    or dx, dx                   ; AT REST IT HANGS FACE ON, wherever spin_a
    jz .sp                      ; stopped (the record's rule since the table's
    mov dx, [ffs_spin_a + bx]   ; ninth pass: the model keeps the angle from
    mov cx, [si + FFJ_SPINQ]    ; ball to ball, and a vane left edge-on read
.sq:                            ; as a prop in the wrong state)
    sub dx, cx
    jb .sp
    inc ax
    cmp al, 3
    jb .sq
.sp:
    pop si
    ret

; -----------------------------------------------------------------------------
; ffe_lamps - [ffe_lit]: every lamp, lit or not, as sim/ffui.js lampStates
; has it (the lamps' numbers are that function's): the state a lamp stands
; for, a flash while its event's steps last, and THE WANTED SHOT BLINKING -
; the lamps of the objective (ffe_objective, RULES.md's table), three times a
; second off the step clock. Clobbers AX, BX, CX, DX, SI, DI, ES
; -----------------------------------------------------------------------------
ffe_lamps:
    push ds
    pop es
    ; the flashes that have run out
    cmp byte [ffe_flact], 0
    je .nf
    mov byte [ffe_flact], 0
    mov dx, 7FFFh               ; DX = the steps to the first that ends
    xor bx, bx
    mov si, ffe_fl
.fx:
    cmp byte [ffe_flon + bx], 0
    je .fn
    mov ax, [si]
    sub ax, [ffs_t]
    jg .fk
    mov byte [ffe_flon + bx], 0
    jmp short .fn
.fk:
    mov byte [ffe_flact], 1
    cmp ax, dx
    jae .fn
    mov dx, ax
.fn:
    inc si
    inc si
    inc bx
    cmp bx, FFJ_NLAMP
    jb .fx
    add dx, [ffs_t]
    mov [ffe_flmin], dx
.nf:
    mov byte [ffe_wln], 0
    mov di, ffe_lit
    mov ax, [ffs_lanes]         ; 0-2: the top lanes
    mov cx, 3
    call .bits
    mov si, ffe_flon + 3        ; 3-5: the bumpers' flashes
    movsw
    movsb
    mov ax, [ffs_drops]         ; 6-12: a target that is up
    mov cx, 7
    call .bits
    mov cx, 4                   ; 13-16: the stand-ups, lit - and dark while
.su:                            ; struck (the page flickers them at 8 steps;
    mov al, 1                   ; here that would be a walk every other
    sub al, [ffe_flon - ffe_lit + di] ; image)
    stosb
    loop .su
    mov ax, 0101h               ; 17, 18: the orbits' arrows; 19: the ramp's
    stosw
    xor al, al
    stosb
    cmp word [ffs_spin_v], 1    ; 20, 21: a spinner turning
    cmc
    sbb al, al
    and al, 1
    stosb
    cmp word [ffs_spin_v + 2], 1
    cmc
    sbb al, al
    and al, 1
    stosb
    mov dx, [ffs_locks]         ; 22-24: the probes locked
    xor bx, bx
.lk:
    cmp bx, dx
    sbb al, al
    and al, 1
    stosb
    inc bx
    cmp bx, 3
    jb .lk
    cmp word [ffs_cool_worm], 1 ; 25, 26: the wormholes, unless one has just
    sbb al, al                  ; been through
    and al, 1
    mov ah, al
    stosw
    mov dx, [ffs_mode]          ; 27-31: the mode running
    mov bx, 1
.md:
    xor al, al
    cmp bx, dx
    jne .md1
    inc ax
.md1:
    stosb
    inc bx
    cmp bx, 6
    jb .md
    mov dx, [ffs_mult]          ; 32-36: the bonus multiplier
    mov bx, 2
.mu:
    cmp dx, bx
    cmc
    sbb al, al
    and al, 1
    stosb
    inc bx
    cmp bx, 7
    jb .mu
    mov si, ffe_flon + 37       ; 37-40: the lanes' flashes
    movsw
    movsw
    mov al, [ffs_kickback]      ; 41: the kickback
    stosb
    mov cx, [ffp_tdue0]         ; 42: the ball saver (rules' clocks are owed)
    sub cx, [ffp_tleft]
    cmp cx, [ffs_save_t]
    sbb al, al
    and al, 1
    stosb
    mov al, [ffe_flon + 43]     ; 43: the jackpot, lit for a while after one
    stosb                       ; (FFJ_FL's fifth row: the engine's own)
    ; THE WANTED SHOT
    call ffx_darkq              ; (THE SINGULARITY'S DARK: no lamp but HORIZON's
    jne .nd                     ; targets, which stand or do not)
    xor ax, ax
    mov di, ffe_lit
    mov cx, 3
    rep stosw
    mov di, ffe_lit + 13
    mov cx, FFJ_NLAMP - 13
    rep stosb
    ret
.nd:
    call ffe_objective          ; AL = FFOB_*
    mov ah, [ffe_bk]
    cmp al, FFOB_PLUNGE
    je .skill
    cmp al, FFOB_SKILL
    jne .w1
.skill:
    mov bx, [ffs_skill_lane]
    jmp short .want
.w1:
    cmp al, FFOB_RAMP
    jne .w2
    mov bx, 19
    jmp short .want
.w2:
    cmp al, FFOB_HOLE
    jne .w3
    mov bx, [ffs_next_mode]
    add bx, 26
    call .want
    mov bx, 43
    jmp short .want
.w3:
    cmp al, FFOB_LOCK
    jne .w4
    mov bx, 43
    call .want
.lock:
    mov bx, [ffs_locks]
    add bx, 22
.want:                          ; lamp BX is wanted: the blink's, and listed
    mov [ffe_lit + bx], ah      ; for the images between two walks
    push si
    mov si, [ffe_wln]
    and si, 0FFh
    mov [ffe_wl + si], bl
    inc byte [ffe_wln]
    pop si
    ret
.w4:
    cmp al, FFOB_FIN            ; (the Singularity's shots: the sixth list)
    jne .w5
    mov al, FFOB_MODE + 5
.w5:
    sub al, FFOB_MODE
    cmp al, 6
    jae .wr
    mov bl, al
    xor bh, bh
    mov bl, [ffe_wantm + bx]
    add bx, ffe_wantl
.wl:
    mov al, [bx]
    cmp al, 0FFh
    je .wd
    push bx
    mov bl, al
    xor bh, bh
    call .want
    pop bx
    inc bx
    jmp short .wl
.wd:
    cmp word [ffs_lock_lit], 0
    jne .lock
.wr:
    ret
.bits:                          ; CX bits of AX, low first, a byte each
    mov bl, al
    and bl, 1
    mov [di], bl
    inc di
    shr ax, 1
    loop .bits
    ret
FFE_ROT4    equ 73              ; the status page's turn, in ticks of 65,536
FFE_ROT6    equ 109             ; PIT counts (54.9 ms): 4 s, and 6 s
; ffx_clipq - while a clip shows: CF = 1, IT ENDS NOW; else ZF = 1, its last frame
; stays when it is past it. A PLUNGER BEING DRAWN ENDS THE CLIP (CLIPS-RULE 4b):
; the launch's is two seconds at every serve, a pull is over in one, and the
; display owes the skill shot's page. A TIMED HOLD (the hole, a wormhole) keeps
; the last frame until the ball is let go. Clobbers AX
ffx_clipq:
    mov ax, [ffs_state]
    or ax, ax
    jnz .h
%if FFST_PLAY != 0
 %error "ffx_clipq has FFST_PLAY 0"
%endif
    cmp [ffs_charge], ax
    je .h
    stc
    ret
.h:
    dec ax
    cmp ax, FFST_WORM - FFST_HOLE
    ja .no                      ; (ZF = 0, CF = 0)
    cmp ax, ax
.no:
    ret

; ffx_pageq - CF = 1: a page of the table's own is up, AX, DX its signature
; (AH = 4: 3 is an attract page)
ffx_pageq:
    ; THE SKILL SHOT'S PAGE (sim/DISPLAY-SKILL.md; FLIPPER-SPEC 58.5): up
    ; while no clip shows and the ball lies at rest on the plunger. No
    ; message shows or waits, and the status page takes no turn. Its
    ; signature: the wanted lane, the blink (the lamps' own: they pulse
    ; together), and the notch the pull is in or none
    cmp byte [ffe_clip], 0FFh
    jne .no
    cmp byte [ffe_dheld], 0
    je .no
    cmp word [ffs_state], FFST_PLAY
    jne .no
    xor ax, ax
    mov [ffe_msgt], ax
    mov [ffe_rot], ax
    mov byte [ffe_msg], 0FFh
    call ffe_pull               ; AX = the pull, 0 to 8
    inc ax
    shr ax, 1                   ; (the notch + 1, or 0)
    shl ax, 1
    or al, [ffe_bk]
    shl ax, 1
    shl ax, 1
    or al, [ffs_skill_lane]
    mov dx, ax
    mov ax, 0400h               ; (kind 4: 3 is an attract page)
    stc
    ret
.no:
    clc
    ret

; ffx_figs - DX = every figure a line of words may show, as one word
ffx_figs:
    xor dl, dl
    mov dh, [ffs_ball]
    shl dh, 1
    shl dh, 1
    add dh, [ffs_locks]
    shl dh, 1
    shl dh, 1
    shl dh, 1
    add dh, [ffs_mult]
    cmp word [ffs_fin], 0
    jne .fin
    add dx, [ffs_last_bonus]
    ret
.fin:                           ; the Singularity's own
    add dl, [ffs_fin]
    add dx, [ffs_fin_v]
    add dx, [ffs_fin_v + 2]
    ret

; ffx_fig - AH = a figure (FFWC_*): AL = its digit, 0 up; FFWC_NUM: DX:AX
ffx_fig:
    cmp al, FFWC_NUM
    je .num
    mov al, [ffs_ball]
    cmp ah, FFWC_BALL
    je .r
    cmp ah, FFWC_BALL1
    je .b1
    mov al, [ffs_locks]
    cmp ah, FFWC_LOCKS
    je .r
    mov al, [ffs_mult]          ; (FFWC_MULT)
.r:
    ret
.b1:                            ; the ball that has ended; the Singularity's probe
    dec al
    cmp word [ffs_fin], 0
    je .r
    mov al, [ffs_fin]
    ret
.num:
    cmp word [ffs_fin], 0
    je .n1
    mov ax, [ffs_fin_v]
    mov dx, [ffs_fin_v + 2]
    ret
.n1:
    mov ax, [ffs_last_bonus]
    mov dx, [ffs_last_bonus + 2]
    ret

; ffe_skillpic - ROWS 16 TO 23 OF THE DISPLAY, SENT (FFV_DTEXT, AL = 4): the
; skill shot's page's picture when it is up ([ffe_dsig + 1] = 4) - the arrow's
; two bytes or dark, the three lanes' cells of four, two dark - else all of
; them dark (the page has come down). The pictures are the table file's
; (FFW_SKILL): the words' line, six cells of 8 rows x 4 bytes - hollow,
; bright, dim, then each with the aim in it - and the arrow, 8 rows x 2.
; [ffe_dsig + 2] = the wanted lane | the blink << 2 | (the notch + 1) << 3.
; Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_skillpic:
    push ds
    pop es
    cld
    mov di, ffe_spic
    cmp byte [ffe_dsig + 1], 4
    je .up
    xor ax, ax
    mov cx, 64
    rep stosw
    jmp .send
.up:
    mov si, [ffe_l + FFL_TEXT]
    add si, [si + FFW_SKILL]
    add si, FFW_COLS            ; SI = the cells
    mov dl, [ffe_dsig + 2]
    mov dh, dl
    mov cl, 3
    shr dh, cl
    neg dh
    add dh, 3                   ; DH = the cell aimed at: 2 - the notch (3:
    xor bx, bx                  ; no pull; -1: the fourth notch, the arrow)
.c:
    xor ax, ax                  ; hollow...
    mov cl, dl
    and cl, 3
    cmp bl, cl
    jne .c1
    mov al, 64                  ; ...the wanted one dim...
    test dl, 4
    jz .c1
    mov al, 32                  ; ...or bright, with its lamp
.c1:
    cmp bl, dh
    jne .c2
    add al, 96                  ; (the aim is in it)
.c2:
    add ax, si
    shl bx, 1
    mov [ffe_sptr + bx], ax
    shr bx, 1
    inc bx
    cmp bl, 3
    jb .c
    lea ax, [si + 192]          ; the arrow's rows, or none
    cmp dh, -1
    je .c3
    xor ax, ax
.c3:
    mov [ffe_sptr + 6], ax
    xor bx, bx                  ; BX = 4 x the row
.r:
    xor ax, ax
    mov si, [ffe_sptr + 6]
    or si, si
    jz .r1
    shr bx, 1
    mov ax, [si + bx]
    shl bx, 1
.r1:
    stosw
    mov si, [ffe_sptr]
    add si, bx
    movsw
    movsw
    mov si, [ffe_sptr + 2]
    add si, bx
    movsw
    movsw
    mov si, [ffe_sptr + 4]
    add si, bx
    movsw
    movsw
    xor ax, ax
    stosw
    add bx, 4
    cmp bx, 32
    jb .r
.send:
    mov si, ffe_spic
    mov al, 4
    FFE_VCALL FFV_DTEXT
    ret

; ffx_clips - its clips: how many, the one that WAITS for the ball to stop (the
; tilt's, for the drain), and
; a clip's place in sim/CLIPS-RULE.md's table, by FFCL_*: singular, jackpot,
; lock, blackhol, wormhole, launch, tilt
ffx_clips:  db FFCL_N, FFCL_TILT
    db 3, 1, 5, 2, 0, 6, 4
%if FFCL_N != 7 || FFCL_SINGULAR != 4 || FFCL_TILT != 5 || FFCL_LAUNCH != 2
 %error "ffx_clips is by FFCL_*"
%endif

; ffx_sfx - event AH, AL its argument, DX the effect and priority of its code: a
; wormhole's eject - argument 1 or 2 - has an effect of its own (sfx.map's
; WORMHOLE_OUT). Keeps AX, SI
ffx_sfx:
    cmp ah, FFEV_EJECT          
    jne .r
    or al, al
    jz .r
    mov bx, [ffe_l + FFL_SFX]
    mov dx, [bx + 2 * (FFEV_LAST + 1) + 2 * FFSO_WORMOUT]
.r:
    ret

; ffx_event - event AH, AL its argument: what it strikes and what it flashes, and
; the tilt's warning (a nudge that leaves one more before it). Clobbers all but DS
ffx_event:
    cmp ah, FFEV_NUDGE          ; ...a nudge that leaves one more before the
    jne .w3                     ; tilt: the warning
    call ffe_warn
.w3:
    mov bl, ah                  ; ...and the props it strikes (FFJ_DRV). WHAT
    xor bh, bh                  ; A CODE CAN REACH is [ffe_evc] (FFE_INIT's
    mov cl, [ffe_evc + bx]      ; walk of the same records): a code no prop is
    test cl, 1                  ; struck by and no lamp flashes for walks
    jnz .u4                     ; neither list - a flipper's strike is four
    test cl, 2                  ; events an image, and each walked sixty props
    jnz .fl                     ; (FLIPPER-SPEC 24)
    ret
.u4:
    mov bx, [ffe_drv]
    add bx, FFJD_SIZE * FFJ_NFLIP
    mov di, FFJ_NFLIP
.pr:
    cmp di, [ffe_nspr]
    jae .fl
    cmp byte [bx + FFJD_KIND], FFJK_MOON
    jne .pe
    cmp ah, FFEV_MOON
    je .pk
    jmp short .pn
.pe:
    cmp byte [bx + FFJD_KIND], FFJK_EVENT
    jne .pn
    cmp ah, [bx + FFJD_A]
    jne .pn
    cmp byte [bx + FFJD_B], 0FFh ; (any argument)
    je .pk
    cmp al, [bx + FFJD_B]
    jne .pn
.pk:
    mov cl, [bx + FFJD_C]
    mov [ffe_pt + di], cl
    mov byte [ffe_pact], 1
.pn:
    add bx, FFJD_SIZE
    inc di
    jmp short .pr
.fl:                            ; ...and the lamps it flashes (FFJ_FL)
    mov bx, [ffe_l + FFL_FLIP]
    add bx, FFJ_FL
    mov cx, (FFJ_FLIP - FFJ_FL) / 4
.fr:
    cmp ah, [bx]
    jne .fn
    push bx
    mov dx, [bx + 2]
    add dx, [ffs_t]
    mov bl, [bx + 1]
    test bl, 80h                ; (bit 7: that lamp, whatever the argument)
    jnz .fa
    add bl, al
.fa:
    and bl, 7Fh
    xor bh, bh
    cmp bl, FFJ_NLAMP
    jae .fo
    mov byte [ffe_flon + bx], 1
    shl bx, 1
    mov [ffe_fl + bx], dx
    mov byte [ffe_flact], 1
    mov byte [ffe_pdirty], 1
.fo:
    pop bx
.fn:
    add bx, 4
    loop .fr
    ret

; ffx_clippl - a clip's camera: the places that are to be in view with a display
; ([ffe_ctp], [ffe_ctn]). BX the card's FFC_DESC, DI the line ffe_play chose, both
; kept. CF = 1: the ordinary camera
ffx_clippl:
    mov ax, [ffs_state]
    mov [ffe_ctp], di
    mov word [ffe_ctn], 2
    cmp ax, FFST_WORM
    je .have
    cmp ax, FFST_HOLE
    jne .no
    mov ax, [ffo + FFO_HOLE_X + 5] ; (its y in whole units: 16.8)
    call ffe_yline
    mov [ffe_ctp], ax
    cmp word [ffs_hole_serve], 0
    je .have
    mov ax, [ffs_timer]
    cmp ax, [ffe_rate]
    jbe .no
    mov [ffe_ctp + 2], di
    mov word [ffe_ctn], 4
.have:
    clc
    ret
.no:
    stc
    ret

; --- ATTRACT's three (ffattr.inc) ------------------------------------------------
; ffx_abegin - it begins: every prop that is not a lamp to its first pose, but the
; moon, which stands where it is
ffx_abegin:
    xor si, si                  ; the props that are not lamps: at rest
.o:
    mov ax, si
    cmp al, [ffe_oln]
    jae .od
    mov bl, [ffe_ol + si]
    xor bh, bh
    mov di, bx
    mov byte [ffe_pt + di], 0
    cmp byte [ffe_kind + di], FFJK_MOON
    je .on
    xor ax, ax
    push si
    call ffe_due
    pop si
.on:
    inc si
    jmp short .o
.od:
    mov byte [ffe_pact], 0
    ret

; ffx_alamp - lamp BX is asked lit or dark (AL). Clobbers all but DS, ES
ffx_alamp:
    cmp bl, FFJ_NLAMP           ; (bytes off a disk)
    jae .n
    cmp al, [ffe_litp + bx]
    je .n
    mov [ffe_lit + bx], al
    mov [ffe_litp + bx], al
    mov bl, [ffe_lspr + bx]
    cmp bl, 0FFh
    je .n
    mov di, bx
    call ffe_due
.n:
    ret

; ffx_atarget - AX = the line of the table, whole units, the view leaves for
ffx_atarget:
    mov ax, [ffo + FFO_PL_RESTY + 1]
    ret

; ffe_held - NO BALL MOVES (sim/ffui.js ballHeld): the state is not ST_PLAY -
; the hole, a wormhole, a ball lost and not yet served, the game over - or the
; ball lies at rest in the plunger lane, by the model's own test for a
; plunger that may charge: the gate open, y > rest_y - PL_REST, |vy| < 64.
; (The region and the gate alone, which is what this was, stayed true while
; a plunged ball climbed the lane.) -> CL = 1 when none moves. Clobbers BX,
; CH, DX
ffe_held:
    mov cx, 1
    cmp word [ffs_state], FFST_PLAY
    jne .r
    dec cx
    cmp word [ffs_gate], 0
    je .r
    mov bx, [ffs_vy]
    add bx, 63
    cmp bx, 126
    ja .r
    mov bx, [ffo + FFO_PL_RESTY]
    mov dx, [ffo + FFO_PL_RESTY + 2]
    sub bx, [ffq + FFQ_PL_REST]
    sbb dx, 0
    sub bx, [ffs_y]
    sbb dx, [ffs_y + 2]
    jge .r
    inc cx
.r:
    ret

; ffe_msecs - AX = the seconds a running mode has left, rounded up (0: no
; mode runs). The rules' clocks are OWED steps (ffrules.inc). Clobbers CX, DX
ffe_msecs:
    xor ax, ax
    cmp [ffs_mode], ax
    je .r
    mov cx, [ffp_tdue0]
    sub cx, [ffp_tleft]
    mov ax, [ffs_mode_t]
    sub ax, cx
    jae .s1
    xor ax, ax
.s1:
    add ax, [ffe_rate]
    dec ax
    xor dx, dx
    div word [ffe_rate]
.r:
    ret

; ffe_objective - WHAT TO SHOOT (sim/RULES.md; sim/ffui.js G.objective): the
; first row that applies. -> AL = FFOB_*. Clobbers AX, BX, CX
ffe_objective:
    mov bx, [ffs_state]
    mov al, FFOB_OVER
    cmp bx, FFST_OVER
    je .r
    cmp word [ffs_bonus_hold], 0
    je .o1
    cmp bx, FFST_DRAINED
    jne .o1
    mov al, FFOB_BONUS
    ret
.o1:
    mov al, FFOB_TILT
    cmp word [ffs_tilted], 0
    jne .r
    mov cx, [ffs_fin]           ; THE SINGULARITY (FLIPPER-SPEC 94)
    jcxz .nf
    mov al, FFOB_FINT
    cmp cl, 4
    je .r
    dec ax                      ; (FFOB_FINW)
    or bx, bx
    jnz .r
    dec ax                      ; (FFOB_FIN)
    ret
.nf:
    cmp bx, FFST_PLAY
    jne .o2
    mov al, [ffs_reg]
    cmp al, [ffo + FFO_R_PLUNGER]
    jne .o2
    mov al, FFOB_PLUNGE
    cmp word [ffs_gate], 0
    jne .r
.o2:
    mov ax, [ffs_mode]
    or ax, ax
    jz .o3
    add al, FFOB_MODE - 1
    ret
.o3:
    mov al, FFOB_LOCK
    cmp word [ffs_lock_lit], 0
    jne .r
    mov al, FFOB_HOLE
    cmp word [ffs_hole_lit], 0
    jne .r
    mov al, FFOB_RAMP
    cmp bx, FFST_PLAY
    jne .r
    mov cx, [ffp_tdue0]         ; (the rules' clocks are owed steps)
    sub cx, [ffp_tleft]
    cmp [ffs_skill_t], cx
    jbe .r
    mov al, FFOB_SKILL
.r:
    ret

; -----------------------------------------------------------------------------
; ffe_muswant - THE SONG THE GAME'S STATE WANTS (FLIPPER-SPEC 28), into the
; frame's answer (FFE_FRAME's SI, high). Events alone lost it: a ball locked
; in the middle of a mode was served again and "a ball served goes back to
; the table's song" ended the mode's music with the mode still running; a
; drain ends a mode with no FFEV_MODE_END; and the Singularity's song was cut
; to and cut away from inside its own sting. So, once a frame, by state:
;   the game over            the attract loop (FFU_ATTR)
;   an event's own song      for FFU_SINGT seconds of the model's clock from
;                            the event (FFU_EVM: the Singularity's), unless
;                            the ball is lost first
;   a mode running           the mode's (FFU_MODE0 + the mode - 1)
;   otherwise                the table's (FFU_PLAY)
; and the frame hands it on when it is not what it last handed ([ffe_mwl],
; forgotten when the spine starts the music afresh: N, U, a new game). The
; best score of the sitting is kept here too, where the state is looked at.
; About 220 clocks a frame. Clobbers AX, BX, DX
; -----------------------------------------------------------------------------
ffe_muswant:
    mov al, [ffs_fin]           ; (THE DISK in the Singularity, and once after it:
    or al, [ffe_cy + FFCY_PER]  ; one compare with none)
    jz .nd
    call ffe_disk
.nd:
    mov bx, [ffe_l + FFL_MUS]
    cmp byte [ffe_attr], 0        ; ATTRACT (ffattr.inc): its song is the game
    jne .at                     ; over's
    cmp word [ffs_state], FFST_OVER
    jne .live
.at:
    mov al, [bx + FFU_ATTR]
    jmp short .set
.live:
    mov al, [ffe_csong]
    cmp al, 0FFh
    je .mode
    cmp word [ffs_fin], 0       ; (the Singularity's: to its end, and no longer)
    je .nfin
    mov dx, [ffs_t]
    mov [ffe_cend], dx
    jmp short .set
.nfin:
    cmp word [ffs_state], FFST_DRAINED
    je .cend
    mov dx, [ffe_cend]
    sub dx, [ffs_t]
    jg .set
.cend:
    mov byte [ffe_csong], 0FFh
.mode:
    mov al, [bx + FFU_PLAY]
    mov dx, [ffs_mode]
    or dx, dx
    jz .set
    mov al, [bx + FFU_MODE0]
    add al, dl
    dec al
.set:
    cmp al, [ffe_mwl]           ; (said only when it CHANGES: the spine's part
    je .r                       ; is then nothing in a frame of play)
    mov [ffe_mwl], al
    mov [ffe_mus + 1], al
.r:
    ret

; -----------------------------------------------------------------------------
; ffe_disk - THE BLACK HOLE'S DISK IN THE SINGULARITY (FLIPPER-SPEC 94.2), asked once a
; frame while [ffs_fin] is not 0 and once after. The VGA: its cycle, told when what is
; asked is not what it was last told ([ffe_cy]). Backwards and three times as fast; in
; the third lock's hold fading in its own colours, 16 sixteenths to 3; in the beat after
; it up again in the finale's; under the total up in its own, turning its own way.
; Clobbers all but DS
; -----------------------------------------------------------------------------
FFE_CYDIM   equ 3               ; its least light
FFE_CYP     equ 6               ; the file's own: tools/fftable.py CYCLES' first, a
FFE_CYT     equ 1               ; period in refreshes and a turn (fftable.py checks)
ffe_disk:
    mov cx, FFE_CYP * 256 + FFE_CYT ; CL = the turn, CH = the period
    xor si, si                  ; SI = the colours
    mov al, 16                  ; AL = the light
    mov dx, [ffs_fin]
    or dx, dx
    jz .set
    cmp dl, 4
    jne .run
    mov bx, [ffq + FFQ_FIN_TOT] ; the total: up over its first second or so
    cmp word [ffs_state], FFST_DRAINED
    je .up4
    mov dl, 3                   ; (the last probe's hold: as it was)
.run:
    mov cx, FFE_CYP / 3 * 256 + (-FFE_CYT & 0FFh)
    mov si, ffe_cold
    cmp dl, 1
    jne .set
    cmp word [ffs_state], FFST_PLAY
    je .set
    mov bx, [ffq + FFQ_FIN_T]
    cmp word [ffs_state], FFST_HOLE
    jne .up
    xor si, si                  ; the hold: down over its second half
    mov bx, [ffq + FFQ_HOLE_HOLD]
    shr bx, 1
    mov ax, [ffs_timer]
    jmp short .lvl
.up4:
    shr bx, 1
    shr bx, 1
    mov ax, [ffs_timer]         ; (what is left of the first quarter)
    sub ax, [ffq + FFQ_FIN_TOT]
    add ax, bx
    jns .up5
    xor ax, ax
    jmp short .up5
.up:
    mov ax, [ffs_timer]
.up5:
    neg ax                      ; ...and up as BX runs out
    add ax, bx
.lvl:                           ; AL = 3 + 13 x AX / BX, 16 at most
    cmp ax, bx
    jb .l1
    mov ax, bx
.l1:
    mov dx, 16 - FFE_CYDIM
    mul dx
    div bx
    add al, FFE_CYDIM
.set:
    cmp al, [ffe_cy + FFCY_LEVEL]
    jne .tell
    cmp cx, [ffe_cy + FFCY_TURN]
    jne .tell
    cmp si, [ffe_cy + FFCY_COL]
    je .r
.tell:
    mov [ffe_cy + FFCY_LEVEL], al
    mov [ffe_cy + FFCY_TURN], cx ; (the two bytes)
    mov [ffe_cy + FFCY_COL], si
    push ds
    pop es
    mov si, ffe_cy
    mov al, FFVP_CYC
    FFE_VCALL FFV_PAL
    xor ax, ax
    cmp [ffs_fin], ax           ; (over: not asked again)
    jne .r
    mov [ffe_cy + FFCY_TURN], ax
.r:
    ret

; ffe_warn - a nudge was taken (FFEV_NUDGE): when one more would tilt - the
; rules' meter is within TILT_ADD of TILT_MAX - and this one did not, the
; warning: its effect and its words (the engine's own). Clobbers BX, DX
ffe_warn:
    cmp word [ffs_tilted], 0
    jne .r
    mov dx, [ffs_tilt_m]
    add dx, [ffq + FFQ_TILT_ADD]
    cmp dx, [ffq + FFQ_TILT_MAX]
    jle .r
    mov bx, 2 * FFSO_TILTWARN
    call ffe_ownfx
    mov bx, [ffe_l + FFL_TEXT]
    mov dl, [bx + FFW_WARN]
    mov [ffe_msg], dl
    mov dx, [ffe_msgf]
    mov [ffe_msgt], dx
.r:
    ret

; ffx_flipdn - a flipper's key went down: its thunk, and the top lanes' turn when a
; lane is lit to turn. BX = 2 x FFSO_*
ffx_flipdn:
    call ffe_ownfx
    cmp byte [ffs_lanes], 0
    je .r
    mov bx, 2 * FFSO_LANECHG
    jmp ffe_ownfx
.r:
    ret

; -----------------------------------------------------------------------------
; ffx_where - the place the glass draws, and whether: a ball in play - or, for one
; HELD, where it will next appear, so the camera is there first
; -----------------------------------------------------------------------------
ffx_where:
    xor al, al
    cmp word [ffs_state], FFST_PLAY
    je .vis
    inc al
.vis:
    mov [ffe_hide], al
    mov si, ffs_x               ; the place the glass draws, as ffe_place wants
    or al, al                   ; it - or, for a ball HELD, where it will next
    jz .pl                      ; appear, so the camera is there first
    mov ax, [ffs_state]         ; (sim/ffui.js moveCameraGoal): a wormhole's
    cmp ax, FFST_WORM           ; other end; the plunger's lane for a ball
    jne .h1                     ; that is lost, or locked
    mov ax, 12
    mul word [ffs_worm_to]
    mov si, ax
    add si, ffo + FFO_WORM
    jmp short .pl
.h1:
    cmp ax, FFST_DRAINED
    je .h3
    cmp ax, FFST_HOLE
    jne .pl
    cmp word [ffs_hole_serve], 0
    je .pl
.h3:                            ; (the Singularity's next probe: the view that has
    mov si, ffe_finpl           ; the upper display whole and the probes)
    mov ax, [ffs_fin]
    dec ax
    cmp ax, 3
    jb .pl
.h2:
    mov si, ffo + FFO_PL_X
%if FFO_PL_RESTY != FFO_PL_X + 4
 %error "the plunger's place is a pair of dwords"
%endif
.pl:
    ret

; -----------------------------------------------------------------------------
; ffx_init - FFE_INIT's end: SI = this card's FFC_FLIP. Its own words at 0, which
; sprite is a lamp, a spinner, the hole..., what an event's code reaches, and
; attract. ES = DS
; -----------------------------------------------------------------------------
ffx_init:
    mov di, ffx_f0
    mov cx, (ffx_f1 - ffx_f0) / 2
    xor ax, ax
    rep stosw
%ifdef FF_TEST
    mov word [ffe_tlist], ffx_tlist
%endif
    mov word [ffe_rot4], FFE_ROT4 ; the status page's turn: the objective for
    mov word [ffe_rot6], FFE_ROT6 ; four seconds, then two of it - BY THE CLOCK
    mov word [ffe_spi], 0FFFFh
    mov word [ffe_sci], 0FFFFh
    mov byte [ffe_holes], 0FFh
    mov byte [ffe_pli], 0FFh
    mov di, ffe_lspr
    mov cx, 2 * FFJ_NLAMP       ; (and [ffe_litp]: no lamp's answer known)
    mov al, 0FFh
    rep stosb
    mov bx, [ffe_drv]
    xor di, di
.cls:
    cmp di, [ffe_nspr]
    jae .clsd
    cmp byte [bx + FFJD_KIND], FFJK_HOLE
    jne .cl0
    mov ax, di
    mov [ffe_holes], al
.cl0:
    cmp byte [bx + FFJD_KIND], FFJK_PLUNGE
    jne .clp
    mov ax, di
    mov [ffe_pli], al
.clp:
    cmp byte [bx + FFJD_KIND], FFJK_SPIN
    jne .cl00
    push bx
    mov bl, [bx + FFJD_A]
    xor bh, bh
    mov ax, di
    mov [ffe_spi + bx], al
    pop bx
.cl00:
    cmp byte [bx + FFJD_KIND], FFJK_SCOOP
    jne .cl01
    push bx
    mov al, [bx + FFJD_C]
    mov [ffe_scn], al
    mov bl, [bx + FFJD_A]
    and bx, 1
    mov ax, di
    mov [ffe_sci + bx], al
    pop bx
.cl01:
    cmp di, FFE_NFL
    jb .cl3
    cmp byte [bx + FFJD_KIND], FFJK_LAMP
    jne .cl2
    push bx
    mov bl, [bx + FFJD_A]
    xor bh, bh
    mov ax, di
    mov [ffe_lspr + bx], al
    pop bx
    jmp short .cl3
.cl2:
    push bx
    mov bl, [ffe_oln]
    xor bh, bh
    mov ax, di
    mov [ffe_ol + bx], al
    inc byte [ffe_oln]
    pop bx
.cl3:
    add bx, FFJD_SIZE
    add si, FFJF_SIZE
    inc di
    jmp .cls
.clsd:
    ; [ffe_evc]: what an event's code can reach - 1 a prop it strikes, 2 a
    ; lamp it flashes (ffe_sfxev walks those lists only for such a code)
    mov bx, [ffe_drv]
    add bx, FFJD_SIZE * FFE_NFL
    mov cx, [ffe_nspr]
    sub cx, FFE_NFL
    jbe .evf
.evp:
    mov al, FFEV_MOON
    cmp byte [bx + FFJD_KIND], FFJK_MOON
    je .evp1
    cmp byte [bx + FFJD_KIND], FFJK_EVENT
    jne .evp2
    mov al, [bx + FFJD_A]
.evp1:
    cmp al, FFEV_LAST
    ja .evp2
    xor ah, ah
    mov di, ax
    or byte [ffe_evc + di], 1
.evp2:
    add bx, FFJD_SIZE
    loop .evp
.evf:
    mov bx, [ffe_l + FFL_FLIP]
    add bx, FFJ_FL
    mov cx, (FFJ_FLIP - FFJ_FL) / 4
.evl:
    mov al, [bx]
    cmp al, FFEV_LAST
    ja .evl1
    xor ah, ah
    mov di, ax
    or byte [ffe_evc + di], 2
.evl1:
    add bx, 4
    loop .evl
    mov ax, [ffo + FFO_GATE + FFH_CX0] ; the plunger's gate, and the drop bank, as
    mov [ffp_sg0], ax           ; a fast move asks about them (FP_MFAST)
    mov word [ffp_sg1], 0FFFFh
    mov ax, [ffo + FFO_BANK + 4]
    mov [ffp_sb1], ax
    ret

; ffx_newgame - a new game: every flash off, every struck prop's count spent (its
; pose comes home in the next walk)
ffx_newgame:
    push ds
    pop es
    xor ax, ax
    mov di, ffe_flon
    mov cx, FFJ_NLAMP
    rep stosb
    mov di, ffe_pt
    mov cx, FFE_NS
    rep stosb
    mov [ffe_flact], al
    ret
