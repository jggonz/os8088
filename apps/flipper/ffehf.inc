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
    FFE_SG ffs_charge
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
    cmp word [ffs_lock_lit], 0  ; ...and the hole's ring, blinking for a lock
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
    cmp cl, FFJK_MOOD           ; the mood: while its mode runs
    jne .k5a
    cmp bx, [ffs_mode]
    jne .have
    inc ax
    jmp short .have
.k5a:
    cmp cl, FFJK_LOCK           ; a locked probe: while it is one of the locks
    jne .k6
    cmp bx, [ffs_locks]
    jae .have
    inc ax
    jmp short .have
.k6:                            ; (FFJK_HOLE) blinking for a lock; else open
    cmp word [ffs_lock_lit], 0  ; while the hole is lit (the record's rule)
    je .h1
    mov al, [ffe_bk]
    jmp short .have
.h1:
    cmp word [ffs_hole_lit], 0
    je .have
    inc ax
.have:
    push si
    call ffe_due
    pop si
    inc si
    jmp .o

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
    sub al, FFOB_MODE
    cmp al, 5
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
; =============================================================================
; THE DISPLAY'S DIRECTOR (FLIPPER-SPEC 15). The video module has the display
; (apps/flipper/ffdmd.inc); this says what is on it and how much of the
; frame it may take.
;   clips    an event's clip (FFC_SCENES) starts only while NO BALL MOVES -
;            the ball held, or at rest in the plunger lane - and is stopped
;            when one does: a clip frame's decode is 3k to 18k clocks, which
;            a frame of play has not got
;   text     line 0 the score; lines 1 and 2 an event's message for three
;            seconds, else the OBJECTIVE (sim/RULES.md's table, first row that
;            applies). Each is sent only when its small signature changes
;            (Excitebike's and WireBall's HUD rule), and the module draws
;            only the pairs of characters that differ
;   budget   what fd_write may take is what the frame has LEFT, off the
;            clock: two refreshes less the time since the last present less
;            the card's reserve for what is still to come (FFP_DRES), in
;            units of 256 clocks - so a held ball's frame gives the display
;            nearly all of itself and a busy frame gives it nothing
;   late     ...which is why the rows a frame of play owes are written by
;            ffe_dlate, in the time the frame has LEFT before its sync, and
;            the display the view does not show with them (FLIPPER-SPEC 55)
; Clobbers everything but DS
; =============================================================================
FFE_ROT4    equ 73              ; the status page's turn, in ticks of 65,536
FFE_ROT6    equ 109             ; PIT counts (54.9 ms): 4 s, and 6 s
ffe_display:
    ; --- THE CLIP (sim/CLIPS-RULE.md "Start, wait, stop, end", ported:
    ; FLIPPER-SPEC 43). What the steps asked for is ffe_clipreq's; here, once
    ; an image: it STARTS (the step it was asked for is its first), one that
    ; waited for the ball to stop starts, a ball that moves STOPS it, and
    ; outside a timed hold it ENDS when its last frame has had its twelfth
    ; of a second - in the hole or a wormhole the last frame stays
    call ffe_held               ; CL = 1: no ball moves
    mov [ffe_dheld], cl
    mov al, [ffe_clipq]
    mov dx, [ffe_clipqt]
    mov byte [ffe_clipq], 0FFh
    or cl, cl
    jz .cmv
    cmp al, 0FFh
    jne .cst
    mov al, [ffe_clipwant]      ; (the tilt's, and the ball has drained)
    cmp al, 0FFh
    je .cfr
    mov dx, [ffs_t]
.cst:
    mov byte [ffe_clipwant], 0FFh
    mov [ffe_clipt0], dx
    push ax
    xor ah, ah
    FFE_VCALL FFV_DCLIP         ; -> AX = its frames (0: this card has not
    pop dx                      ; got it - the Hercules's tilt)
    mov [ffe_clipn], ax
    or ax, ax
    jz .cstop
    mov [ffe_clip], dl
    jmp short .cfr
.cmv:
    cmp byte [ffe_clip], 0FFh
    je .text
.cstop:
    mov byte [ffe_clip], 0FFh   ; no clip: the words show again - THE CLEAR
    mov word [ffe_clipk], 0     ; IS OURS, whatever the clip's last frame was
    mov al, 0FFh                ; (FLIPPER-SPEC 55): the module owes the glass
    FFE_VCALL FFV_DCLIP         ; every row of the text layer, and every line
    call ffe_dowe               ; is sent again
    jmp short .text
.cfr:
    cmp byte [ffe_clip], 0FFh
    je .text
    cmp word [ffs_charge], 0    ; A PLUNGER BEING DRAWN ENDS THE CLIP (CLIPS-
    je .cf0                     ; RULE 4b): the launch's is two seconds at
    cmp word [ffs_state], FFST_PLAY ; every serve, a pull is over in one, and
    je .cstop                   ; the display owes the skill shot's page
.cf0:
    mov ax, [ffs_t]             ; THE FRAME IT SHOWS is the model's clock's:
    sub ax, [ffe_clipt0]        ; floor(steps x 12 / RATE), its last at most
    cmp ax, 2048                ; (a hold the test made long: no overflow)
    jb .cf1
    mov ax, 2048
.cf1:
    mov dx, FFE_CLIPFPS
    mul dx
    div word [ffe_rate]
    inc ax                      ; AX = frames that are to have been decoded
    cmp ax, [ffe_clipn]
    jbe .ck
    mov ax, [ffs_state]         ; past its last: it ends - but in a TIMED
    dec ax                      ; HOLD (the hole, a wormhole) the last frame
    cmp ax, FFST_WORM - FFST_HOLE ; stays until the ball is let go
    ja .cstop
    mov ax, [ffe_clipn]
.ck:
    mov [ffe_clipk], ax
.text:
    ; --- THE CLIP'S FRAME FIRST (FLIPPER-SPEC 50). FFV_DSHOW decodes a frame of
    ; the clip that is due before it writes, and what that cost was in no
    ; budget: the display was given what the frame had left as the clock
    ; stood BEFORE the decode, wrote all of it, and a frame a clip's frame
    ; fell in ran 6k to 13k clocks over (the CGA, the VGA: a retrace missed
    ; with no ball moving). So when a frame is due the module is asked for
    ; it alone - a budget of nothing writes nothing - and the clock is looked
    ; at after. One compare an image with no frame due
    mov cx, [ffe_clipk]
    cmp cx, [ffe_clipkd]
    je .tk
    mov [ffe_clipkd], cx
    jcxz .tk
    xor ax, ax
    FFE_VCALL FFV_DSHOW
.tk:
    ; --- what the frame has left (PIT counts) ---------------------------------
    call ffe_clk
    mov ax, [ffe_ppit]          ; counts since the last present (they run DOWN)
    sub ax, [ffe_pitl]
    mov dx, [ffe_subs]
    sbb dx, [ffe_psubs]
    jnz .none                   ; (over a tick: nothing is left)
    mov dx, [ffe_k + FFK_REFP]
    mov bx, [ffe_dres]
    ; NO BALL MOVES (ffe_held: held, lost, at rest in the plunger's lane): a
    ; quarter of the reserve. The reserve is the compose, the ball's write
    ; and the pose copies at their 95th centile, and none is coming: a ball
    ; at rest in the lane left 60k clocks of a VGA frame idle while the
    ; display was given 2k, and a line of words - five dot rows that go
    ; together or not at all, FLIPPER-SPEC 48 - never fitted (measured:
    ; FLIPPER-SPEC 43). These are the frames a clip plays in
    cmp byte [ffe_dheld], 0
    je .b2
    shr bx, 1
    shr bx, 1
.b2:
    cmp byte [ffe_posed], 0     ; (a flipper changes pose in this frame)
    je .b2a
    mov byte [ffe_posed], 0
    add bx, [ffe_dpose]
.b2a:
    test byte [ffe_set], FFS_RATE2
    jnz .b4                     ; (every refresh: one refresh to an image, and
    shl dx, 1                   ; the image's own work after this is the same)
.b4:
    sub dx, bx
    jbe .none
    sub dx, ax
    ja .left
.none:
    xor dx, dx
.left:
    mov [ffe_dleft], dx
    cmp byte [ffe_long], 0      ; (a long image: what the display says waits an
    je .txt                     ; image, as the pole and the props' walk do -
    jmp .show                   ; FLIPPER-SPEC 24; its rows still go)
.txt:
    ; --- the text (FLIPPER-SPEC 29): what is not what the display holds -------
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    cmp ax, [ffe_dscore]
    jne .sc
    cmp dx, [ffe_dscore + 2]
    je .l11
.sc:
    or byte [ffe_dpend], 1
.l11:
    call ffe_msecs              ; AX = a mode's seconds left
    mov [ffe_dsecs], ax
    mov dx, ax                  ; ...and its clock: three dots a second
    shl ax, 1
    add ax, dx
    cmp ax, FFW_BAR
    jbe .br
    mov ax, FFW_BAR
.br:
    cmp ax, [ffe_dbar]
    je .l12
    mov [ffe_dbar], ax
    or byte [ffe_dpend], 8
.l12:
    test byte [ffe_set], FFS_STILL ; paused: the display says so (and a
    jz .l13                     ; message's seconds do not run)
    mov ax, 0200h
    jmp .sig
.l13:
    call ffa_words              ; ATTRACT (ffattr.inc): its page of words
    jc .sig
    ; THE SKILL SHOT'S PAGE (sim/DISPLAY-SKILL.md; FLIPPER-SPEC 58.5): up
    ; while no clip shows and the ball lies at rest on the plunger. No
    ; message shows or waits, and the status page takes no turn. Its
    ; signature: the wanted lane, the blink (the lamps' own: they pulse
    ; together), and the notch the pull is in or none
    cmp byte [ffe_clip], 0FFh
    jne .l14
    cmp byte [ffe_dheld], 0
    je .l14
    cmp word [ffs_state], FFST_PLAY
    jne .l14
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
    jmp short .sigc
.l14:
    cmp word [ffe_msgt], 0
    je .obj
    cmp byte [ffe_clip], 0FFh   ; (a message is not spent behind a clip: its
    jne .msg                    ; seconds do not run - CLIPS-RULE, What shows)
    dec word [ffe_msgt]
    jz .obj0
.msg:
    mov al, [ffe_msg]
    mov ah, 1
    jmp short .sig
.obj0:
    mov byte [ffe_msg], 0FFh
    mov word [ffe_rot], 0       ; (after a message: the objective first)
.obj:
    call ffe_objective          ; AL = FFOB_*
    xor ah, ah
    cmp al, [ffe_robj]          ; THE STATUS PAGE TAKES TURNS WITH IT: the
    je .rt                      ; objective for four seconds, then the ball,
    mov [ffe_robj], al          ; the locks and the best score for two (the
    mov word [ffe_rot], 0       ; page's scanner line). A new objective starts
.rt:                            ; the turn again
    mov dx, [ffe_rot]           ; (the turn's clock is the frame's periods:
    cmp dx, [ffe_rot4]          ; ffe_v_frame)
    jb .sig
    cmp dx, [ffe_rot6]
    jae .rt0
    mov al, FFOB_STAT
    jmp short .sig
.rt0:
    mov word [ffe_rot], 0
.sig:
    mov dl, [ffe_dsecs]         ; AX = which text; DX = its figures as one word
    mov dh, [ffs_ball]          ; (a change in any changes it)
    shl dh, 1
    shl dh, 1
    add dh, [ffs_locks]
    shl dh, 1
    shl dh, 1
    shl dh, 1
    add dh, [ffs_mult]
    add dx, [ffs_last_bonus]
    add dx, [ffe_hi]
.sigc:
    cmp ax, [ffe_dsig]
    jne .new
    cmp dx, [ffe_dsig + 2]
    je .draw
.new:
    mov bl, 6                   ; the two lines of words...
    cmp ah, 4
    jne .n1
    mov bl, 16                  ; ...or the page's picture - and, as it comes
    cmp byte [ffe_dsig + 1], 4  ; up, its words
    je .n2
    mov bl, 16 | 2
    jmp short .n2
.n1:
    cmp byte [ffe_dsig + 1], 4  ; THE PAGE COMES DOWN: its rows dark first,
    jne .n2                     ; then both lines and the mode's clock (which
    mov bl, 16 | 6 | 8          ; were not written while it was up)
.n2:
    mov [ffe_dsig], ax
    mov [ffe_dsig + 2], dx
    or [ffe_dpend], bl
    cmp bl, 16 | 2              ; THE PAGE COMES UP: its picture and its words
    jne .draw                   ; go onto the text layer NOW, whatever the
    and byte [ffe_dpend], ~(16 | 2) ; frame has left (no ball moves: it has).
    call ffe_skillpic           ; After a clip the module owes the glass every
    mov si, [ffe_l + FFL_TEXT]  ; row, and a row written before these came
    add si, [si + FFW_SKILL]    ; showed what the last words left there - and
    call ffe_dcomp              ; on the CGA the words, a line at a time by
    mov ax, 0301h               ; the frame's budget behind the blink's
    call ffe_dsend              ; picture, took over a second
    jmp .tk                     ; (...and WHAT THE FRAME HAS LEFT IS READ AGAIN:
                                ; the rows' budget was reckoned before these
                                ; 26k clocks, and three serves of 768 frames
                                ; ran late on the VGA. The signature stands
                                ; now: this comes round once)
.draw:
    ; --- ONE of them, and only in a frame with room for it ---------------------
    call ffe_dline1
.show:
    ; --- the rest is fd_write's: counts of 4 clocks -> units of 256 -----------
    mov ax, [ffe_dleft]
    mov cl, [ffe_dshift]
    shr ax, cl
    cmp ax, FFV_DALL
    jbe .s1
    mov ax, FFV_DALL
.s1:
    ; A WAIT IS BOUNDED WHATEVER THE FRAMES HAVE (FLIPPER-SPEC 55). fd_write's
    ; own bound - a line goes after half a second of calls that wrote nothing
    ; - counts calls that had SOME budget, and a frame with none is not a
    ; call: on a machine whose frames of play have nothing left, here or
    ; before the sync, nothing was ever written (the owner's VGA: a mode's
    ; words standing for the whole mode). So: rows that have waited half a
    ; second of images with none written anywhere are given ONE GROUP's
    ; budget, whatever the clock says - one frame in that half second may
    ; run over
    cmp byte [ffe_dwait], 0
    je .s3
    inc byte [ffe_dage]
    mov cl, [ffe_dage]
    xor ch, ch
    mov dx, cx
    shl cx, 1
    add cx, dx
    shl cx, 1                   ; (x 6 against three seconds of images: half
    cmp cx, [ffe_msgf]          ; a second)
    jb .s2
    cmp ax, FFE_DLCHUNK
    jae .s3
    mov ax, FFE_DLCHUNK
.s3:
    mov byte [ffe_dage], 0
.s2:
    mov [ffe_dbud], ax
    mov cx, [ffe_clipk]         ; (the clip's frame: the engine's reckoning)
    FFE_VCALL FFV_DSHOW
    or ah, ah                   ; (NOTHING waits: the wait's age starts again.
    jnz .s4                     ; It began again whenever FEWER rows waited -
    mov byte [ffe_dage], 0      ; and under the skill shot's page, whose blink
.s4:                            ; is a few rows written six times a second,
                                ; the score's seven owed after a clip never
                                ; aged: a pull's frames give 160 units and
                                ; the group is 168 - FLIPPER-SPEC 63)
    mov [ffe_dwait], ah
    ret

; ffe_dowe - EVERY LINE OF THE DISPLAY IS OWED AGAIN, IN FULL (a clip has
; ended, for whatever reason: FLIPPER-SPEC 55): the score, the two lines of
; words, the mode's clock are each sent again (the module draws what is not
; what its text layer holds, and owes the glass every row of that layer:
; FFV_DCLIP's stop).
ffe_dowe:
    or byte [ffe_dpend], 0Fh
    ret

; -----------------------------------------------------------------------------
; ffe_dline1 - ONE LINE THAT IS OWED, SENT ([ffe_dpend]: the score, then each
; line of words, then the mode's clock), when the frame has FFE_DLINEC counts
; for it ([ffe_dleft], which gives them up). Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_dline1:
.draw:
    mov al, [ffe_dpend]
    cmp byte [ffe_dsig + 1], 4  ; (the skill shot's page: line B and the
    jne .d00                    ; mode's clock are not written - its picture
    and al, ~0Ch                ; has their rows)
    mov [ffe_dpend], al
.d00:
    or al, al
    jnz .d0
.dno:
    ret
.d0:
    cmp word [ffe_dleft], FFE_DLINEC
    jb .dno
    sub word [ffe_dleft], FFE_DLINEC
    test al, 1
    jz .d1
    and byte [ffe_dpend], ~1    ; the score, centred in its ten
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    mov [ffe_dscore], ax
    mov [ffe_dscore + 2], dx
    call ffe_fmt                ; SI = its figures, CX = how many
    push ds
    pop es
    mov di, ffe_dline
    mov bx, FFW_LINE
    cmp cx, bx
    jbe .f1
    add si, cx                  ; (over 9,999,999: its last ten)
    sub si, bx
    mov cx, bx
.f1:
    sub bx, cx
    mov dx, bx
    shr dx, 1                   ; DX = blanks before, BX - DX after
    sub bx, dx
    xchg cx, dx
    mov al, ' '
    rep stosb
    mov cx, dx
    rep movsb
    mov cx, bx
    rep stosb
    mov ax, 0300h
    call ffe_dsend
    ret
.d1:
    test al, 16
    jz .d1p
    and byte [ffe_dpend], ~16   ; the page's picture, or its rows dark
    jmp ffe_skillpic
.d1p:
    test al, 6
    jz .d3
    mov si, [ffe_l + FFL_TEXT]  ; SI = the text's two lines: an objective's or
    mov bx, [si + FFW_OBJ]      ; a message's, by the signature's high byte
    cmp byte [ffe_dsig + 1], 0
    je .d1a
    mov bx, [si + FFW_MSG]
.d1a:
    add si, bx
    mov al, [ffe_dsig]
    mov bl, 2 * FFW_COLS
    mul bl
    add si, ax
    cmp byte [ffe_dsig + 1], 2  ; (the pause's two lines are ours)
    jb .d1b
    mov si, ffe_ptext
    je .d1b
    mov si, [ffe_l + FFL_TEXT]  ; (the page's one: PLUNGE FOR)
    add si, [si + FFW_SKILL]
.d1b:
    call ffa_text               ; ATTRACT (ffattr.inc): a page's two lines
    mov ax, 0301h               ; the first line, bright...
    test byte [ffe_dpend], 2
    jnz .d2
    add si, FFW_COLS
    mov ax, 0202h               ; ...the second
.d2:
    mov bl, al
    shl bl, 1
    not bl
    and [ffe_dpend], bl
    push ax
    call ffe_dcomp
    pop ax
    call ffe_dsend
    ret
.d3:
    and byte [ffe_dpend], ~8    ; the mode's clock
    mov cx, [ffe_dbar]
    mov al, 3
    FFE_VCALL FFV_DTEXT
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

; ffe_clipreq - THE CLIP A STEP'S EVENTS ASK FOR ([ffe_creq], ffe_sfxev's: of
; two in one step the one sim/CLIPS-RULE.md's table puts first), with the
; state as that step left it: anything waiting is forgotten; if no ball moves
; it is to start, and this step is its first ([ffe_clipq], [ffe_clipqt]:
; ffe_display starts it, in this image); if one moves it is dropped - but the
; tilt's, which WAITS for the drain. Clobbers AX, BX, CX, DX
ffe_clipreq:
    mov al, [ffe_creq]
    cmp al, 0FFh
    je .r
    mov byte [ffe_clipwant], 0FFh
    call ffe_held
    or cl, cl
    jz .mv
    mov [ffe_clipq], al
    mov dx, [ffs_t]
    mov [ffe_clipqt], dx
    ret
.mv:
    mov byte [ffe_clipq], 0FFh
    cmp al, FFCL_TILT
    jne .r
    mov [ffe_clipwant], al
.r:
    ret
; a clip's place in sim/CLIPS-RULE.md's table, by FFCL_*: singular, jackpot,
; lock, blackhol, wormhole, launch, tilt
ffe_cliprk: db 3, 1, 5, 2, 0, 6, 4
%if FFCL_N != 7 || FFCL_SINGULAR != 4 || FFCL_TILT != 5 || FFCL_LAUNCH != 2
 %error "ffe_cliprk is by FFCL_*"
%endif
FFE_CLIPFPS equ 12              ; a clip's frames a second (tools/fftable.py
                                ; refuses a clip made at another rate)

; ffe_dsend - AL = the display's line, AH = its shade: [ffe_dline] to it
ffe_dsend:
    push ds
    pop es
    mov si, ffe_dline
    FFE_VCALL FFV_DTEXT
    ret

; -----------------------------------------------------------------------------
; ffe_dcomp - a line of words as the table has it - SI, FFW_COLS bytes - into
; [ffe_dline] with its FIGURES filled in: a byte of 80h up is one (ffabi.inc's
; FFWC_*): the ball's number, the locks, the multiplier, a mode's seconds, or
; a number in figures that runs to the line's end. Clobbers AX, BX, CX, DX,
; SI, DI, ES
; -----------------------------------------------------------------------------
ffe_dcomp:
    push ds
    pop es
    mov di, ffe_dline
    mov cx, FFW_COLS
.c:
    lodsb
    or al, al
    js .f
.p:
    stosb
    loop .c
    ret
.f:
    cmp al, FFWC_NUM
    jae .num
    mov ah, al                  ; AH = which
    mov al, [ffs_ball]
    cmp ah, FFWC_BALL
    je .dg
    dec al
    cmp ah, FFWC_BALL1
    je .dg
    mov al, [ffs_locks]
    cmp ah, FFWC_LOCKS
    je .dg
    mov al, [ffs_mult]
    cmp ah, FFWC_MULT
    je .dg
    mov bl, ah                  ; a mode's seconds: tens (blank for none), units
    mov al, [ffe_dsecs]
    xor ah, ah
    mov bh, 10
    div bh
    cmp bl, FFWC_SEC1
    jne .t10
    mov al, ah
    jmp short .dg
.t10:
    or al, al
    jnz .dg
    mov al, ' ' - '0'
.dg:
    add al, '0'
    jmp short .p
.num:
    push cx                     ; (the room: this place to the line's end)
    push di
    cmp al, FFWC_HIGH
    mov ax, [ffs_last_bonus]
    mov dx, [ffs_last_bonus + 2]
    jb .n1
    mov ax, [ffe_hi]
    mov dx, [ffe_hi + 2]
    je .n1
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
.n1:
    call ffe_fmt                ; SI = its figures, CX = how many
    pop di
    pop bx
    cmp cx, bx
    jbe .n2
    mov cx, bx
.n2:
    sub bx, cx
    rep movsb
    mov cx, bx
    mov al, ' '
    rep stosb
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
    mov bx, [ffe_l + FFL_MUS]
    cmp byte [ffe_attr], 0        ; ATTRACT (ffattr.inc): its song is the game
    jne .at                     ; over's
    cmp word [ffs_state], FFST_OVER
    jne .live
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    cmp dx, [ffe_hi + 2]
    jb .at
    ja .hi
    cmp ax, [ffe_hi]
    jbe .at
.hi:
    mov [ffe_hi], ax
    mov [ffe_hi + 2], dx
.at:
    mov al, [bx + FFU_ATTR]
    jmp short .set
.live:
    mov al, [ffe_csong]
    cmp al, 0FFh
    je .mode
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

%include "ffattr.inc"           ; ATTRACT MODE (FLIPPER-SPEC 64)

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

; -----------------------------------------------------------------------------
; ffe_sfxev - THE STEP'S EVENTS AS SOUND (FLIPPER-SPEC 14): each event's
; effect and priority from the table's FFC_SFX, the frame keeping the one of
; the highest priority (the later of two equal). NOTHING SOUNDS HERE: the
; frame hands the choice back to the spine, which calls the sound after the
; frame's work (Bonanza's rule: bzgame.inc counts events in the step and
; bzs_events turns them into sound once a frame). Clobbers AX, BX, SI
; -----------------------------------------------------------------------------
ffe_sfxev:
    mov byte [ffe_creq], 0FFh
    xor si, si
.e:
    mov ax, [ffs_ev + si]       ; AH = the code, AL = its argument
    cmp ah, FFEV_LAST
    jbe .e0
    jmp .n3
.e0:
    mov bl, ah
    xor bh, bh
    shl bx, 1
    add bx, [ffe_l + FFL_SFX]
    mov dx, [bx]                ; DL = the effect, DH = its priority
    cmp ah, FFEV_EJECT          ; (a wormhole's eject - argument 1 or 2 - has
    jne .e1                     ; an effect of its own: sfx.map's WORMHOLE_OUT)
    or al, al
    jz .e1
    mov bx, [ffe_l + FFL_SFX]
    mov dx, [bx + 2 * (FFEV_LAST + 1) + 2 * FFSO_WORMOUT]
.e1:
    cmp dl, 0FFh
    je .n
    cmp dh, [ffe_sfx + 1]
    jb .n
    mov [ffe_sfx], dx
.n:
    mov bl, ah                  ; ...what the display says of it (FFC_SCENES:
    xor bh, bh                  ; a message, a clip)
    mov di, bx
    shl bx, 1
    add bx, di
    mov di, [ffe_l + FFL_TEXT]
    add bx, [di + FFW_EV]
    add bx, di
    mov dx, [bx]                ; DL = the message, DH = FFWF_*
    test dh, FFWF_ARG1
    jz .m0
    cmp al, 1
    jne .n2
.m0:
    cmp dl, 0FEh
    jb .mm
    jne .nm                     ; (0FFh: it has no words)
    mov word [ffe_msgt], 1      ; 0FEh: the message showing comes down (a
    jmp short .nm               ; ball's end: the page empties its queue)
.mm:
    test dh, FFWF_ARG
    jz .m1
    add dl, al
.m1:
    mov [ffe_msg], dl
    mov dx, [ffe_msgf]
    mov [ffe_msgt], dx
.nm:
    mov dl, [bx + 2]            ; its clip: the step keeps the one the rule's
    cmp dl, FFCL_N              ; table puts first (ffe_cliprk)
    jae .n2
    mov bl, dl
    xor bh, bh
    mov dh, [ffe_cliprk + bx]
    mov bl, [ffe_creq]
    cmp bl, FFCL_N
    jae .nq
    cmp dh, [ffe_cliprk + bx]
    jae .n2
.nq:
    mov [ffe_creq], dl
.n2:
    mov bl, ah                  ; ...what the music does (FFC_MUSIC): a song
    xor bh, bh                  ; ONCE over whatever plays - the frame keeps
    shl bx, 1                   ; the last - and, for an event with a song of
    mov di, [ffe_l + FFL_MUS]   ; its own (the Singularity), that song wanted
    add bx, [di + FFU_EVM]      ; for one pass of it (ffe_muswant)
    mov cx, [bx + di]           ; CL = the sting, CH = the song
    cmp cl, FFUC_NONE
    je .u1
    mov [ffe_mus], cl
.u1:
    cmp ch, FFUC_MODE
    jae .u2
    mov [ffe_csong], ch
    push ax
    mov ax, [di + FFU_SINGT]
    mul word [ffe_rate]
    add ax, [ffs_t]
    mov [ffe_cend], ax
    pop ax
.u2:
    cmp ah, FFEV_NUDGE          ; ...a nudge that leaves one more before the
    jne .u3                     ; tilt: the warning
    call ffe_warn
.u3:
    mov bl, ah                  ; ...and the props it strikes (FFJ_DRV). WHAT
    xor bh, bh                  ; A CODE CAN REACH is [ffe_evc] (FFE_INIT's
    mov cl, [ffe_evc + bx]      ; walk of the same records): a code no prop is
    test cl, 1                  ; struck by and no lamp flashes for walks
    jnz .u4                     ; neither list - a flipper's strike is four
    test cl, 2                  ; events an image, and each walked sixty props
    jnz .fl                     ; (FLIPPER-SPEC 24)
    jmp .n3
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
.n3:
    inc si
    inc si
    cmp si, [ffs_nev]
    jb .e
    jmp ffe_clipreq

; =============================================================================
; ffe_cliptgt - THE CAMERA FRAMES A DISPLAY FOR A CLIP (the owner's rule of
; 2026-12-22; sim/CLIPS-RULE.md "The camera" and sim/ffui.js clipTarget,
; ported line for line; FLIPPER-SPEC 43). Asked once an image while a clip
; shows; it holds nothing from image to image. BX = the card's FFC_DESC, DI =
; the line of the place ffe_play chose (a wormhole's exit; the plunger for a
; lock). -> CF = 1: the ordinary camera; else AX = the line the view's top
; goes to:
;   places   ST_WORM: the exit. ST_HOLE: the hole - and for a lock the
;            plunger too, until a second of the hold is left, when the
;            ordinary camera takes it to the plunger. Any other state: the
;            ordinary camera (the plunger's line is in its zone at the foot)
;   rule 3   a display is whole in view and a place is in view, SHOW inside:
;            the line it is on. No move
;   rule 4   else, of every display and place, lo = max(top, y1 + ART - VIEW,
;            p - VIEW + KEEP + 1) and hi = min(bottom, y0 - ART, p - KEEP) - each
;            brought to a whole scroll row - and the camera's line brought
;            into lo..hi; the nearest of them, the first found of two as near
;   rule 5   no display and place share a view: the ordinary camera
; A DISPLAY IS SHOWN WITH ITS FRAME (the owner: at the dots' own edge the
; panel "looks cut off even though it isn't"): whole in view is from line
; y1 + ART - VIEW to line y0 - ART (FFP_DISP, FFP_DLINES, FFP_ART). Clobbers
; CX, DX, SI
; =============================================================================
ffe_cliptgt:
    mov ax, [ffs_state]
    mov [ffe_ctp], di
    mov word [ffe_ctn], 2
    cmp ax, FFST_WORM
    je .have
    cmp ax, FFST_HOLE
    jne .ord
    mov ax, [ffo + FFO_HOLE_X + 5] ; (its y in whole units: 16.8)
    call ffe_yline
    mov [ffe_ctp], ax
    cmp word [ffs_hole_serve], 0
    je .have
    mov ax, [ffs_timer]
    cmp ax, [ffe_rate]
    jbe .ord
    mov [ffe_ctp + 2], di
    mov word [ffe_ctn], 4
.have:
    ; rule 3
    lea si, [bx + FFP_DISP + 2]
    mov cx, 2
.w:
    mov ax, [ffe_cam]
    add ax, [bx + FFP_ART]
    cmp ax, [si]                ; cam <= y0 - ART ...
    ja .wn
    sub ax, [bx + FFP_ART]
    add ax, [bx + FFP_VIEW]
    mov dx, [si]
    add dx, [bx + FFP_DLINES]
    add dx, [bx + FFP_ART]
    cmp ax, dx                  ; ... and cam + VIEW >= y1 + ART
    jb .wn
    push si
    xor si, si
.wp:
    mov dx, [ffe_ctp + si]
    mov ax, [ffe_cam]
    add ax, [bx + FFP_SHOW]
    cmp dx, ax
    jl .wpn
    sub ax, [bx + FFP_SHOW]
    sub ax, [bx + FFP_SHOW]
    add ax, [bx + FFP_VIEW]
    cmp dx, ax
    jge .wpn
    pop si
    mov ax, [ffe_cam]
    clc
    ret
.wpn:
    inc si
    inc si
    cmp si, [ffe_ctn]
    jb .wp
    pop si
.wn:
    add si, 4
    loop .w
    ; rule 4
    mov word [ffe_ctd], 7FFFh
    lea si, [bx + FFP_DISP + 2]
    mov cx, 2
.d:
    push cx
    push si
    xor di, di
.p:
    mov dx, [ffe_ctp + di]      ; DX = the place
    mov ax, [si]
    add ax, [bx + FFP_DLINES]
    add ax, [bx + FFP_ART]
    sub ax, [bx + FFP_VIEW]     ; y1 + ART - VIEW
    mov cx, dx
    sub cx, [bx + FFP_VIEW]
    add cx, [bx + FFP_KEEP]
    inc cx                      ; p - VIEW + KEEP + 1
    cmp ax, cx
    jge .l1
    mov ax, cx
.l1:
    cmp ax, [bx + FFP_TOP]      ; the camera's first top line
    jge .l2
    mov ax, [bx + FFP_TOP]
.l2:
    mov cx, [bx + FFP_ROWL]     ; (up to a whole row)
    dec cx
    add ax, cx
    not cx
    and ax, cx
    mov [ffe_ctlo], ax
    mov ax, [si]                ; y0 - ART
    sub ax, [bx + FFP_ART]
    sub dx, [bx + FFP_KEEP]     ; p - KEEP
    cmp ax, dx
    jle .h1
    mov ax, dx
.h1:
    cmp ax, [bx + FFP_MAXLINE]  ; ...and its last
    jle .h2
    mov ax, [bx + FFP_MAXLINE]
.h2:
    and ax, cx                  ; (down to a whole row)
    cmp ax, [ffe_ctlo]
    jl .pn                      ; they cannot share a view
    mov dx, [ffe_cam]
    cmp dx, ax
    jg .t1                      ; above hi: hi
    mov ax, [ffe_ctlo]
    cmp dx, ax
    jl .t1                      ; below lo: lo
    mov ax, dx
.t1:
    sub dx, ax
    jns .t2
    neg dx
.t2:
    cmp dx, [ffe_ctd]
    jae .pn
    mov [ffe_ctd], dx
    mov [ffe_ctb], ax
.pn:
    inc di
    inc di
    cmp di, [ffe_ctn]
    jb .p
    pop si
    pop cx
    add si, 4
    dec cx
    jz .dd
    jmp .d
.dd:
    mov di, [ffe_bcy]
    cmp word [ffe_ctd], 7FFFh
    je .ord
    mov ax, [ffe_ctb]
    clc
    ret
.ord:
    mov di, [ffe_bcy]
    stc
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
    je .h2
    cmp ax, FFST_HOLE
    jne .pl
    cmp word [ffs_hole_serve], 0
    je .pl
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
    jmp ffa_init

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
