; =============================================================================
; os8088 - apps/flipper/ffeng.asm - Floppy Flipper's ENGINE (part 0)
;
; The frame, the clock, the retrace wait, the camera, the scripted path and
; the ball's pole (FLIPPER-SPEC 5, 8). An OP_SEG part at org 0,
; entered by far call with BX = its data segment (FF_VERB_IN). It calls NO
; kernel slot, reads and writes nothing through CS, adds to no segment, and
; never asks which card it is on: every card difference is a video module's
; verb or a word of that module's card block.
;
; PORTED, not written (docs/plans/FLOPPY-FLIPPER-REUSE.md; Bonanza is on the
; bounce-bonanza branch, apps/bonanza/):
;   ffe_clk    bzgame.inc bz_clk_sample, about 265 clk. Unchanged but for the
;              period: the bracket is plain, so channel 0 reloads once a
;              55 ms tick and not once a FASTTICK sub-tick.
;   ffe_vr     bzvideo.inc bz_vr: a tight spin on the status port, the clock
;              sampled just after the rise. CHANGED: it always waits for a
;              RISE (bz_vr took a sync already high as its retrace; a frame
;              here is exactly two rises); the spin holds no clock sample
;              and is bounded by a count; and the bit may have to hold for
;              several reads (ffe_vr's header says why).
;   the order  bzgame.inc bz_t0..bz_presented: steps, compose, entering rows,
;              the wait, the start address, boxes. No columns, no wheel yet.
;   the miss   bz_presented's period: this rise's sample less the last
;              frame's.
; NEW here, with no ancestor: the camera (FLIPPER-SPEC 8.4; its rules are the
; browser model's, docs/plans/floppy-flipper/sim/ffui.js moveCamera, with the
; cut to a ball outside the view REMOVED and following made to hold one fixed
; speed), the path and the pole (BALL-STUDY.md's roll_pole in 1.14).
;
; MEASURED by tests/flipper/ffe1.py at the ..@ffe_t_* labels, which cost the
; guest nothing: they are addresses (and `..@` keeps them out of the local
; labels' scope).
; =============================================================================

    cpu 8086
    bits 16
    org 0

%include "ffabi.inc"

FFE_VRLIM   equ 8192            ; status reads a wait may make (about 0.1 s)
FFE_ONE     equ 4000h           ; 1.0 in 1.14
KS_ESC      equ 01h             ; make codes (SPEC.md 9.7)
KS_1        equ 02h
KS_2        equ 03h
KS_P        equ 19h
KS_ENTER    equ 1Ch
KS_S        equ 1Fh
KS_F        equ 21h
KS_H        equ 23h
KS_ALT      equ 38h

; --- the header (FLIPPER-SPEC 5.3) --------------------------------------------
ffe_hdr:
    db 'FFM', 'E', FF_ABI, FFE_NVERB
    dw ffe_end
    dw ffe_v_init, ffe_v_frame
    dw ffe_head                 ; FFE_HEADP
    dw ffe_kmap                 ; ...and where the spine puts OSAPI_KEY_MAP's
                                ; 16 bytes before every FFE_FRAME
%if $ - ffe_hdr != FFE_HEADP + 4
 %error "ffeng: the header's two pointers follow the verbs"
%endif

; a video verb: BX = the module's data, a far call through the vector
; FFE_INIT built (FLIPPER-SPEC 5.2). One crossing; never inside a loop
%macro FFE_VCALL 1
    mov bx, [ffe_l + FFL_VDS]
    call far [ffe_vv + 4 * (%1)]
%endmacro

; -----------------------------------------------------------------------------
; FFE_INIT - ES:DI = the link block. -> AX = the first top line
; -----------------------------------------------------------------------------
ffe_v_init:
    FF_VERB_IN
    cld
    push ds                     ; the link block, into ours
    push es
    pop ds
    pop es
    mov si, di
    mov di, ffe_l
    mov cx, FFL_SIZE / 2
    rep movsw
    push es
    pop ds
    mov si, ffe_l + FFL_VVERB   ; the video verbs' far vectors
    mov di, ffe_vv
    mov cx, FFV_NVERB
    mov dx, [ffe_l + FFL_VCS]
.v:
    movsw
    mov ax, dx
    stosw
    loop .v
    push ds                     ; the card block, out of the video module
    mov ds, [ffe_l + FFL_VDS]
    mov si, FFM_CARD
    mov di, ffe_k
    mov cx, FFK_SIZE / 2
    rep movsw
    pop ds
    mov al, [ffe_l + FFL_SET]
    mov [ffe_set], al
    xor ax, ax
    mov di, ffe_z0              ; every counter and the camera's state
    mov cx, (ffe_z1 - ffe_z0) / 2
    rep stosw
    mov word [ffe_lfsr], 0ACE1h
    mov si, [ffe_l + FFL_PATH]  ; the path: its pole, its first segment
    mov ax, [si + FFA_POLE]
    mov [ffe_px], ax
    mov ax, [si + FFA_POLE + 2]
    mov [ffe_py], ax
    mov ax, [si + FFA_POLE + 4]
    mov [ffe_pz], ax
    mov word [ffe_seg], 0FFFFh
    call ffe_nextseg
    call ffe_place
    call ffe_pick
    mov bx, [ffe_l + FFL_DESC]  ; the camera rests on the framing that shows
    mov ax, [ffe_bcy]           ; the ball: the last whose top is above it
    mov [ffe_prevl], ax
    mov cx, [bx + FFP_NFR]
    lea si, [bx + FFP_FR]
    mov dx, [si]
.fr:
    lodsw
    cmp ax, [ffe_bcy]
    ja .got
    mov dx, ax
    loop .fr
.got:
    mov [ffe_cam], dx
    mov [ffe_goal], dx
    call ffe_clk
    mov ax, dx
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; FFE_FRAME - one displayed frame (FLIPPER-SPEC 8.2): two refreshes, held.
;   ball at half refresh    one image: its work, then the frame's SECOND rise
;       from the last present. The work may run past the first rise - it has
;       nearly two refreshes - and when it does not, the first rise is waited
;       for and its blanking window given to the palette.
;   ball at every refresh   two images, each its work and then the next rise.
; -> AL = FFX_*
; -----------------------------------------------------------------------------
ffe_v_frame:
    FF_VERB_IN
    cld
    push ds
    pop es
..@ffe_t_keys:
    call ffe_keys
    or al, al
    jz .go
    jmp .out
.go:
    mov byte [ffe_field], 0
.field:
..@ffe_t_step:
    call ffe_path               ; the ball's place, pole and frame
..@ffe_t_cam:
    call ffe_camera             ; the view's top line
..@ffe_t_rows:
    mov ax, [ffe_cam]
    mov cl, [ffe_set]
    xor ch, ch
    FFE_VCALL FFV_ROWS
..@ffe_t_comp:
    mov ax, [ffe_bcx]
    mov dx, [ffe_bcy]
    mov cx, [ffe_bfr]
    mov si, FFG_NEWVIEW
    FFE_VCALL FFV_BALLC
    mov [ffe_r], al
..@ffe_t_mid:
    test byte [ffe_set], FFS_RATE2
    jnz .present
    call ffe_passed             ; half refresh: is the first rise behind us?
    jc .present
    pushf                       ; no: wait for it, and its window is the
    mov al, [ffe_k + FFK_FLAGS] ; palette's
    and al, FFKF_CLI
    mov [ffe_cliw], al
    call ffe_vr
..@ffe_t_mrise:
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jz .mid1
    mov ax, 0001h               ; (not the frame's tick)
    FFE_VCALL FFV_PAL
.mid1:
    popf
.present:
    test byte [ffe_k + FFK_FLAGS], FFKF_PRE
    jz ..@ffe_t_wait            ; a card that takes its start address as the
    call ffe_vout               ; retrace begins gets it now, well before -
    FFE_VCALL FFV_FLIP          ; but never INSIDE the retrace before it
..@ffe_t_wait:
    pushf                       ; IF, for the stretch from the rise (ffe_vr
    mov al, [ffe_k + FFK_FLAGS] ; may shut interrupts there)
    and al, FFKF_CLI
    test byte [ffe_r], FFR_ROW0
    jz .w
    or al, 1
.w:
    mov [ffe_cliw], al
    call ffe_vr
    mov ax, [ffe_vsubs]         ; the present's rise: ffe_passed's base
    mov [ffe_psubs], ax
    mov ax, [ffe_vpit]
    mov [ffe_ppit], ax
..@ffe_t_flip:
    test byte [ffe_k + FFK_FLAGS], FFKF_PRE
    jnz .flipped
    FFE_VCALL FFV_FLIP
.flipped:
    test byte [ffe_r], FFR_ROW0 ; a box near the view's top goes FIRST, with
    jz .pal                     ; interrupts still off, and the palette waits
    FFE_VCALL FFV_BALLW         ; for the next window
    popf
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jz ..@ffe_t_end
    mov al, [ffe_field]         ; (its tick still falls: AH = 1 holds)
    mov ah, 1
    FFE_VCALL FFV_PAL
    jmp short ..@ffe_t_end
.pal:
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jz .nopal
    mov al, [ffe_field]
    xor ah, ah
    FFE_VCALL FFV_PAL
.nopal:
    popf
    test byte [ffe_r], FFR_NONE
    jnz ..@ffe_t_end
..@ffe_t_ballw:
    FFE_VCALL FFV_BALLW
..@ffe_t_end:
    cmp byte [ffe_field], 0
    jne .next
    call ffe_period             ; a frame is field 0's rise to field 0's rise
.next:
    test byte [ffe_set], FFS_RATE2
    jz .done
    inc byte [ffe_field]
    cmp byte [ffe_field], 2
    jae .done
    jmp .field
.done:
    inc word [ffe_frames]
    mov al, FFX_GO
.out:
..@ffe_t_out:
    FF_VERB_OUT

; ffe_vout - spin until the card is NOT in its vertical retrace (bounded, as
; ffe_vr). After the first rise of a half-refresh frame the card is still in
; that retrace, and a start address written there would show a refresh before
; the ball it belongs to. Clobbers AX, BX, CX, DX
ffe_vout:
    mov dx, [ffe_k + FFK_VRPORT]
    mov bx, [ffe_k + FFK_VRBITS]
    mov cx, FFE_VRLIM
.l:
    in al, dx
    xor al, bh
    test al, bl
    loopnz .l
    ret

; -----------------------------------------------------------------------------
; ffe_passed - CF = 1 when the rise after the last present is behind us: a
; refresh and FFE_BAND counts have gone by since that present's sample. Within
; FFE_BAND of a refresh the answer is not safe either way - the rise is being
; taken, or about to be - so it spins on the clock until it is. Clobbers AX, DX
; -----------------------------------------------------------------------------
FFE_BAND    equ 512             ; PIT counts: over R5's 3 lines, under a sync
ffe_passed:
    call ffe_clk
    mov ax, [ffe_ppit]          ; the count runs DOWN
    sub ax, [ffe_pitl]
    mov dx, [ffe_subs]
    sbb dx, [ffe_psubs]
    jnz .yes
    mov dx, [ffe_k + FFK_REFP]
    add dx, FFE_BAND
    cmp ax, dx
    jae .yes
    sub dx, 2 * FFE_BAND
    cmp ax, dx
    jae ffe_passed              ; (in the band: until it is past)
    clc
    ret
.yes:
    stc
    ret

; -----------------------------------------------------------------------------
; ffe_period - this frame's period in PIT counts, [ffe_per] (a dword), from
; the samples ffe_vr took at this rise and at the last frame's; a period over
; 2.5 refreshes is a MISS (bz_presented's sum, in whole ticks of 65,536).
; Clobbers AX, DX
; -----------------------------------------------------------------------------
ffe_period:
    mov ax, [ffe_fpit]          ; the count runs DOWN: old - new, borrowed
    sub ax, [ffe_vpit]          ; from the ticks
    mov dx, [ffe_vsubs]
    sbb dx, [ffe_fsubs]
    mov [ffe_per], ax
    mov [ffe_per + 2], dx
    cmp word [ffe_frames], 2    ; (the first frames carry the launch)
    jb .base
    or dx, dx
    jnz .miss
    mov dx, [ffe_k + FFK_REFP]  ; 2.5 refreshes
    shl dx, 1
    jc .base
    push ax
    mov ax, [ffe_k + FFK_REFP]
    shr ax, 1
    add dx, ax
    pop ax
    jc .base
    cmp ax, dx
    jbe .base
.miss:
    inc word [ffe_miss]
.base:
    mov ax, [ffe_vpit]
    mov [ffe_fpit], ax
    mov ax, [ffe_vsubs]
    mov [ffe_fsubs], ax
    ret

; -----------------------------------------------------------------------------
; ffe_clk - the clock (bz_clk_sample, bzgame.inc:693): PIT channel 0 counts
; down once a tick, and a sample that reads a LARGER count than the last has
; seen one reload. Exact while two samples are under a tick (262k clk) apart.
; Preserves all but the flags
; -----------------------------------------------------------------------------
ffe_clk:
    push ax
    pushf
    cli
    xor al, al
    out 43h, al                 ; latch channel 0
    in al, 40h
    mov ah, al
    in al, 40h
    xchg al, ah
    popf
    cmp ax, [ffe_pitl]
    jbe .same
    inc word [ffe_subs]         ; the count went UP: one reload
.same:
    mov [ffe_pitl], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; ffe_vr - wait for the vertical retrace to BEGIN (bz_vr, bzvideo.inc:371).
; The card block's port, mask and XOR make "in the retrace" a set bit on
; every card, and FFK_VRHOLD says how many reads running it must stay set:
; 1 where the bit is the sync itself, more where it is "not displaying" and
; is also set for each line's short blank (the VGA: its sync is 2 scan lines,
; 303 clk, which a clock sample or an interrupt can hide whole - the first
; build spun on it and missed one rise in seven).
;
; A retrace already begun is waited out first: a frame is two rises exactly.
; The spin is TIGHT and has no clock sample in it. bz_vr sampled every 64
; reads because its clock lapsed in 87k clk; this one's lapses in 262k and
; one sample a rise is under that on every card. The bound is a count of
; reads (about 0.1 s); a wait that gives up counts in [ffe_tos].
; With [ffe_cliw] set, interrupts are shut at the rise (the caller's PUSHF
; holds what they were). The sample just after the rise is
; [ffe_vsubs]:[ffe_vpit]. Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
ffe_vr:
    mov dx, [ffe_k + FFK_VRPORT]
    mov bx, [ffe_k + FFK_VRBITS]
    mov cx, FFE_VRLIM
.hwait:                         ; out of a retrace that has already begun
    in al, dx
    xor al, bh
    test al, bl
    loopnz .hwait
    jnz .timeout
    mov cx, FFE_VRLIM
.spin:                          ; ...and spin for the next
    mov ah, [ffe_k + FFK_VRHOLD]
.tight:
    in al, dx
    xor al, bh
    test al, bl
    jnz .set
    loop .spin
    jmp short .timeout
.set:
    dec ah
    jz .rose
    loop .tight
.timeout:
    inc word [ffe_tos]
    jmp short .rs
.rose:
    cmp byte [ffe_cliw], 0
    je .rs
    cli
.rs:
    call ffe_clk                ; just after the rise
    mov ax, [ffe_subs]
    mov [ffe_vsubs], ax
    mov ax, [ffe_pitl]
    mov [ffe_vpit], ax
    ret

; -----------------------------------------------------------------------------
; ffe_keys - the frame's keys, off the 16-byte map the spine copied in
; (OSAPI_KEY_MAP; Volt's read_controls, apps/volt/volt.asm:541). A setting
; changes on a key's PRESS. -> AL = FFX_*
; -----------------------------------------------------------------------------
%macro FFE_KEY 2                ; %1 a make code, %2 its bit in the edge byte
    test byte [ffe_kmap + ((%1) >> 3)], 1 << ((%1) & 7)
    jz %%up
    or ah, %2
%%up:
%endmacro
ffe_keys:
    xor ah, ah
    FFE_KEY KS_1, 1
    FFE_KEY KS_2, 2
    FFE_KEY KS_S, 4
    FFE_KEY KS_H, 8
    FFE_KEY KS_P, 16
    FFE_KEY KS_F, 32
    FFE_KEY KS_ESC, 64
    mov al, ah
    xchg ah, [ffe_kprev]
    not ah
    and al, ah                  ; AL = the keys that went down this frame
    jz .none
    test al, 64 | 32
    jz .set
    mov al, FFX_LEAVE
    ret
.set:
    mov ah, [ffe_set]
    test al, 1
    jz .k2
    and ah, ~FFS_RATE2
.k2:
    test al, 2
    jz .k3
    or ah, FFS_RATE2
.k3:
    test al, 4
    jz .k4
    xor ah, FFS_FINE
.k4:
    test al, 8
    jz .k5
    xor ah, FFS_SLOW
.k5:
    test al, 16
    jz .k6
    xor ah, FFS_STILL
.k6:
    mov [ffe_set], ah
.none:
    test byte [ffe_kmap + (KS_ALT >> 3)], 1 << (KS_ALT & 7)
    jz .go                      ; Alt+Enter: back to the window
    test byte [ffe_kmap + (KS_ENTER >> 3)], 1 << (KS_ENTER & 7)
    jz .go
    mov al, FFX_WINDOW
    ret
.go:
    xor al, al
    ret

; =============================================================================
; THE PATH AND THE POLE
; =============================================================================
; ffe_nextseg - on to the path's next segment (round to the first): its
; half steps, and the ball exactly on its first point, so no rounding
; carries from one segment into the next. -> SI = the segment
ffe_nextseg:
    mov bx, [ffe_l + FFL_PATH]
    mov ax, [ffe_seg]
    inc ax
    cmp ax, [bx + FFA_NSEG]
    jb .in
    xor ax, ax
.in:
    mov [ffe_seg], ax
    mov cx, FFA_SSIZE
    mul cx
    lea si, [bx + FFA_SEG]
    add si, ax
    mov [ffe_segp], si
    mov ax, [si + FFA_N]
    mov [ffe_left], ax
    xor ax, ax                  ; 16.8: a fraction byte under the word
    mov ah, [si + FFA_X0]
    mov [ffe_x], ax
    mov al, [si + FFA_X0 + 1]
    xor ah, ah
    mov [ffe_x + 2], ax
    xor ax, ax
    mov ah, [si + FFA_Y0]
    mov [ffe_y], ax
    mov al, [si + FFA_Y0 + 1]
    xor ah, ah
    mov [ffe_y + 2], ax
    ret

; ffe_place - [ffe_bcx] = the centre's world x, [ffe_bcy] = its card line
; (square y times the card's 16.16 factor, FFP_YK). Clobbers AX, BX, CX, DX
ffe_place:
    mov ax, [ffe_x + 1]
    mov [ffe_bcx], ax
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [ffe_y + 1]         ; y x (hi:lo) >> 16 = y x hi + (y x lo) >> 16
    mov cx, ax
    mul word [bx + FFP_YK]
    xchg ax, cx                 ; CX = the low product's low word (dropped)
    mov cx, dx                  ; CX = (y x lo) >> 16
    cmp word [bx + FFP_YK + 2], 0
    je .set
    add cx, ax                  ; (the factor's whole part is 0 or 1)
.set:
    mov [ffe_bcy], cx
    ret

; ffe_m14 - AX = (AX x CX) >> 14, signed 1.14. Clobbers DX
ffe_m14:
    imul cx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret

; -----------------------------------------------------------------------------
; ffe_path - one image's travel: 0, 1 or 2 half steps along the segment
; (FLIPPER-SPEC 8.2, 8.3), the pole turned to match (BALL-STUDY.md's
; roll_pole: about the axis across the travel, by distance / radius), and
; the frame chosen (ffe_pick). Clobbers everything but DS, ES
; -----------------------------------------------------------------------------
ffe_path:
    mov al, [ffe_set]
    test al, FFS_STILL
    jnz .still
    mov cx, 1                   ; a half step...
    test al, FFS_RATE2
    jnz .r2
    test al, FFS_SLOW
    jnz .n
    inc cx                      ; ...two at half refresh, full speed
    jmp short .n
.r2:
    test al, FFS_SLOW           ; every refresh at half speed: field 0 alone
    jz .n
    cmp byte [ffe_field], 0
    je .n
.still:
    mov byte [ffe_spd], 0       ; no travel: the frame stands (and a blur
    jmp ffe_pick                ; frame ends)
.n:
    cmp cx, [ffe_left]
    jbe .n1
    mov cx, [ffe_left]
.n1:
    sub [ffe_left], cx
    mov si, [ffe_segp]
    mov al, [si + FFA_SPEED]    ; pixels this image: the segment's, or half
    lea di, [si + FFA_C1]
    cmp cx, 2
    je .full
    shr al, 1
    lea di, [si + FFA_C2]
.full:
    mov [ffe_spd], al
    mov [ffe_csp], di           ; this travel's cos and sin
.adv:
    mov ax, [si + FFA_HVX]
    cwd
    add [ffe_x], ax
    adc [ffe_x + 2], dx
    mov ax, [si + FFA_HVY]
    cwd
    add [ffe_y], ax
    adc [ffe_y + 2], dx
    loop .adv
    ; --- the pole: par and perp to the travel, par and z turned -------------
    mov bx, si                  ; BX = the segment (TX, TY)
    mov ax, [ffe_px]
    mov cx, [bx + FFA_TX]
    call ffe_m14
    mov di, ax
    mov ax, [ffe_py]
    mov cx, [bx + FFA_TY]
    call ffe_m14
    add di, ax                  ; DI = par
    mov ax, [ffe_py]
    mov cx, [bx + FFA_TX]
    call ffe_m14
    mov bp, ax
    mov ax, [ffe_px]
    mov cx, [bx + FFA_TY]
    call ffe_m14
    sub bp, ax                  ; BP = perp
    mov si, [ffe_csp]
    mov ax, di
    mov cx, [si]
    call ffe_m14
    push ax
    mov ax, [ffe_pz]
    mov cx, [si + 2]
    call ffe_m14
    pop cx
    add ax, cx
    push ax                     ; par' = par cos + z sin
    mov ax, [ffe_pz]
    mov cx, [si]
    call ffe_m14
    push ax
    mov ax, di
    mov cx, [si + 2]
    call ffe_m14
    pop cx
    sub cx, ax
    mov [ffe_pz], cx            ; z' = z cos - par sin
    pop di                      ; DI = par'
    mov ax, di
    mov cx, [bx + FFA_TX]
    call ffe_m14
    push ax
    mov ax, bp
    mov cx, [bx + FFA_TY]
    call ffe_m14
    pop cx
    sub cx, ax
    mov [ffe_px], cx            ; x' = par' tx - perp ty
    mov ax, di
    mov cx, [bx + FFA_TY]
    call ffe_m14
    push ax
    mov ax, bp
    mov cx, [bx + FFA_TX]
    call ffe_m14
    pop cx
    add ax, cx
    mov [ffe_py], ax            ; y' = par' ty + perp tx
    inc byte [ffe_norm]         ; every 16th image the pole is drawn back to
    test byte [ffe_norm], 15    ; length 1: p x (3 - |p|^2) / 2
    jnz .len
    call ffe_unit
.len:
    cmp word [ffe_left], 0
    jne .on
    call ffe_nextseg
.on:
    call ffe_place
    ; falls into ffe_pick

; -----------------------------------------------------------------------------
; ffe_pick - [ffe_bfr], the frame: a blur frame at FFB_ON pixels an image and
; until under FFB_OFF, by the segment's direction and a variant that never
; shows twice running (ffball.py's Ball.shown); else the pole map's byte
; (FLIPPER-SPEC 6.8). Clobbers AX, BX, CX, SI
; -----------------------------------------------------------------------------
ffe_pick:
    mov al, [ffe_spd]
    cmp al, FFB_ON
    jae .on
    cmp al, FFB_OFF
    jae .keep
    mov byte [ffe_blur], 0
    jmp short .keep
.on:
    mov byte [ffe_blur], 1
.keep:
    cmp byte [ffe_blur], 0
    je .roll
    mov ax, [ffe_lfsr]          ; variant + 1 or + 2, mod 3, by a 16-bit
    mov bl, al                  ; shift register's low bit
    and bl, 1
    shr ax, 1
    or bl, bl
    jz .nx
    xor ax, 0B400h
.nx:
    mov [ffe_lfsr], ax
    mov al, [ffe_bvar]
    inc al
    add al, bl
    cmp al, 3
    jb .v
    sub al, 3
.v:
    mov [ffe_bvar], al
    mov si, [ffe_segp]
    mov bl, [si + FFA_DIR]
    mov bh, bl
    shl bl, 1
    add bl, bh                  ; direction x 3
    add al, bl
    xor ah, ah
    add ax, FFB_BLUR0
    mov [ffe_bfr], ax
    ret
.roll:
    mov ax, [ffe_py]            ; (y + 1) x 16, 0..31
    call .cell
    mov cl, 5
    shl ax, cl
    mov bx, ax
    mov ax, [ffe_px]
    call .cell
    add bx, ax
    cmp word [ffe_pz], 0
    jge .top
    add bx, 1024
.top:
    add bx, [ffe_l + FFL_POLE]
    mov al, [bx]
    xor ah, ah
    mov [ffe_bfr], ax
    ret
.cell:                          ; AX = a 1.14 component -> its cell, 0..31
    cmp ax, FFE_ONE - 1
    jle .c1
    mov ax, FFE_ONE - 1
.c1:
    cmp ax, -FFE_ONE
    jge .c2
    mov ax, -FFE_ONE
.c2:
    add ax, FFE_ONE
    mov cl, 10
    shr ax, cl
    ret

; ffe_unit - the pole back to length 1 (one Newton step). Clobbers AX-DX, SI
ffe_unit:
    mov ax, [ffe_px]
    mov cx, ax
    call ffe_m14
    mov si, ax
    mov ax, [ffe_py]
    mov cx, ax
    call ffe_m14
    add si, ax
    mov ax, [ffe_pz]
    mov cx, ax
    call ffe_m14
    add si, ax                  ; SI = |p|^2 in 1.14
    mov cx, 3 * FFE_ONE
    sub cx, si
    shr cx, 1                   ; CX = (3 - |p|^2) / 2
    mov ax, [ffe_px]
    call ffe_m14
    mov [ffe_px], ax
    mov ax, [ffe_py]
    call ffe_m14
    mov [ffe_py], ax
    mov ax, [ffe_pz]
    call ffe_m14
    mov [ffe_pz], ax
    ret

; =============================================================================
; THE CAMERA (FLIPPER-SPEC 8.4). Every length is a card line and every
; constant the table's (FFC_DESC, at BX). In [ffe_bcy] the ball's line; out
; [ffe_cam], the next image's top line. Clobbers everything but DS, ES
; =============================================================================
ffe_camera:
    mov bx, [ffe_l + FFL_DESC]
    test byte [ffe_set], FFS_FINE ; without the fine scroll the view stands
    jnz .fine                   ; on a row
    mov ax, [bx + FFP_ROWL]
    dec ax
    not ax
    and [ffe_cam], ax
.fine:
    mov di, [ffe_bcy]           ; DI = the ball's line
    mov si, di
    sub si, [ffe_prevl]         ; SI = lines it moved this image
    mov [ffe_prevl], di
    mov [ffe_vl], si
    ; --- rule 1: the goal, kept until the ball nears its edge ----------------
    mov ax, [ffe_goal]
    add ax, [bx + FFP_KEEP]
    cmp di, ax
    jl .repick
    mov ax, [ffe_goal]
    add ax, [bx + FFP_VIEW]
    sub ax, [bx + FFP_KEEP]
    cmp di, ax
    jl .goal
.repick:
    mov cl, 3                   ; where the ball will be 8 frames on
    test byte [ffe_set], FFS_RATE2
    jz .la
    inc cl
.la:
    mov ax, si
    sal ax, cl
    add ax, di
    mov [ffe_pred], ax
    mov word [ffe_bd], 7FFFh
    mov word [ffe_ad], 7FFFh
    mov cx, [bx + FFP_NFR]
    lea si, [bx + FFP_FR]
.fr:
    lodsw                       ; AX = a framing's top
    mov bp, ax
    mov dx, [bx + FFP_VIEW]
    shr dx, 1
    add dx, ax                  ; DX = its middle
    push dx
    sub dx, di
    jns .a1
    neg dx
.a1:
    cmp dx, [ffe_ad]            ; the nearest to the ball, if none shows it
    jae .a2
    mov [ffe_ad], dx
    mov [ffe_any], bp
.a2:
    pop dx
    add ax, [bx + FFP_SHOW]
    cmp di, ax
    jl .nf
    mov ax, bp
    add ax, [bx + FFP_VIEW]
    sub ax, [bx + FFP_SHOW]
    cmp di, ax
    jge .nf
    sub dx, [ffe_pred]          ; it shows the ball: the nearest to where the
    jns .b1                     ; ball is going
    neg dx
.b1:
    cmp dx, [ffe_bd]
    jae .nf
    mov [ffe_bd], dx
    mov [ffe_best], bp
.nf:
    loop .fr
    mov ax, [ffe_best]
    cmp word [ffe_bd], 7FFFh
    jne .gset
    mov ax, [ffe_any]
.gset:
    mov [ffe_goal], ax
.goal:
    ; --- the speeds: this rate's five, and the one at or above the ball's ----
    lea si, [bx + FFP_SPEED1]
    test byte [ffe_set], FFS_RATE2
    jz .sp
    lea si, [bx + FFP_SPEED2]
.sp:
    mov [ffe_spt], si
    mov ax, [ffe_vl]
    or ax, ax
    jns .q0
    neg ax
.q0:
    mov cx, 4                   ; DX = the first speed that is no less; the
.q:                             ; chase if none is
    mov dx, [si]
    cmp dx, ax
    jae .qd
    inc si
    inc si
    loop .q
    mov dx, [si]
.qd:
    mov [ffe_q], dx
    ; --- rule 3: following -----------------------------------------------------
    mov ax, di
    sub ax, [ffe_cam]           ; AX = the ball's line in the view
    mov [ffe_on], ax
    mov cx, [bx + FFP_VIEW]
    mov si, [ffe_vl]
    mov dl, [ffe_fol]
    or dl, dl
    jz .f0
    js .fup
    mov dx, cx                  ; following down: until EDGE2 inside, or the
    sub dx, [bx + FFP_EDGE2]    ; ball turned back and is inside SHOW
    cmp ax, dx
    jl .foff
    or si, si
    jg .fkeep
    mov dx, cx
    sub dx, [bx + FFP_SHOW]
    cmp ax, dx
    jl .foff
    jmp short .fkeep
.fup:
    cmp ax, [bx + FFP_EDGE2]
    jge .foff
    or si, si
    jl .fkeep
    cmp ax, [bx + FFP_SHOW]
    jge .foff
    jmp short .fkeep
.foff:
    mov byte [ffe_fol], 0
.f0:
    cmp ax, [bx + FFP_SHOW]     ; within SHOW of an edge, or within EDGE and
    jl .fu                      ; heading for it
    cmp ax, [bx + FFP_EDGE]
    jge .f1
    or si, si
    jns .f1
.fu:
    mov byte [ffe_fol], 0FFh
    jmp short .fkeep
.f1:
    mov dx, cx
    sub dx, [bx + FFP_SHOW]
    cmp ax, dx
    jge .fd
    mov dx, cx
    sub dx, [bx + FFP_EDGE]
    cmp ax, dx
    jl .fkeep
    or si, si
    jle .fkeep
.fd:
    mov byte [ffe_fol], 1
.fkeep:
    ; --- the move: DL = its way, AX = its speed, CX = the room ---------------
    mov dl, [ffe_fol]
    or dl, dl
    jz .togoal
    mov ax, [ffe_q]             ; following: the fixed speed at or above the
    mov si, [ffe_on]            ; ball's, the chase when it is nearly out
    cmp si, [bx + FFP_SHOW]
    jl .chase
    mov cx, [bx + FFP_VIEW]
    sub cx, [bx + FFP_SHOW]
    cmp si, cx
    jl .froom
.chase:
    mov si, [ffe_spt]
    mov ax, [si + 8]
.froom:
    mov cx, [ffe_cam]           ; the room: to the table's end
    or dl, dl
    js .move
    mov cx, [bx + FFP_MAXLINE]
    sub cx, [ffe_cam]
    jmp short .move
.togoal:
    mov cx, [ffe_goal]
    sub cx, [ffe_cam]
    jnz .g1
    jmp .rest
.g1:
    mov dl, 1
    jns .g2
    neg cx
    mov dl, 0FFh
.g2:                            ; CX = the distance: its speed by FAR
    mov si, [ffe_spt]
    mov ax, [si]
    test byte [ffe_set], FFS_FINE ; (with the fine scroll the last approach
    jz .g3                      ; is a line an image)
    mov ax, 1
.g3:
    cmp cx, [bx + FFP_FAR + 2]
    jbe .g4
    mov ax, [si + 2]
    cmp cx, [bx + FFP_FAR + 4]
    jbe .g4
    mov ax, [si + 4]
    cmp cx, [bx + FFP_FAR + 6]
    jbe .g4
    mov ax, [si + 6]
.g4:
    mov si, [ffe_vl]            ; rule 2: no slower than a ball going the
    or dl, dl                   ; same way; rule 4: none while it goes the
    jns .g5                     ; other way
    neg si
.g5:                            ; SI = the ball's speed ALONG the move
    or si, si
    jle .g6
    cmp ax, [ffe_q]
    jae .g7
    mov ax, [ffe_q]
    jmp short .g7
.g6:
    neg si
    cmp si, [bx + FFP_AGAINST]
    jg .rest
.g7:
    mov dh, [ffe_cdir]          ; rule 4: no move against the last within TURN
    or dh, dh
    jz .move
    cmp dh, dl
    je .move
    mov si, [bx + FFP_TURN]
    test byte [ffe_set], FFS_RATE2
    jz .g8
    shl si, 1
.g8:
    cmp [ffe_since], si
    jb .rest
.move:
    cmp ax, cx
    jbe .m1
    mov ax, cx
.m1:
    or ax, ax
    jz .rest
    or dl, dl
    jns .down
    mov cx, [bx + FFP_SLACK]    ; UP on a card whose slack is short: with the
    jcxz .up                    ; ball near the new view's top, only the rows
    cmp ax, cx                  ; the slack takes (FLIPPER-SPEC 7)
    jbe .up
    mov si, [ffe_cam]
    sub si, ax
    mov bp, di
    sub bp, si
    cmp bp, [bx + FFP_TOPG]
    jge .up
    mov ax, cx
.up:
    sub [ffe_cam], ax
    jmp short .moved
.down:
    add [ffe_cam], ax
.moved:
    mov [ffe_cdir], dl
    mov word [ffe_since], 0
    ret
.rest:
    cmp word [ffe_since], 0FFFFh
    je .r
    inc word [ffe_since]
.r:
    ret

; =============================================================================
; data. Everything from ffe_z0 to ffe_z1 is zeroed by FFE_INIT
; =============================================================================
    align 2, db 0
ffe_l:      times FFL_SIZE db 0         ; the link block, copied
ffe_k:      times FFK_SIZE db 0         ; the video module's card block
ffe_vv:     times 4 * FFV_NVERB db 0    ; the video verbs' far vectors
ffe_kmap:   times 16 db 0               ; OSAPI_KEY_MAP's copy (the spine's)
ffe_set:    db 0                        ; FFS_*
ffe_kprev:  db 0
ffe_z0:
; what the host reads back (tests/flipper/ffe1.py)
ffe_frames: dw 0                ; frames presented
ffe_miss:   dw 0                ; ...that took a third refresh
ffe_tos:    dw 0                ; waits that gave up
ffe_per:    dd 0                ; the last frame's period, PIT counts
ffe_cam:    dw 0                ; the view's top line
ffe_bcx:    dw 0                ; the ball: centre x, world pixels
ffe_bcy:    dw 0                ; ...its line, card lines
ffe_bfr:    dw 0                ; ...its frame
; the clock
ffe_subs:   dw 0
ffe_pitl:   dw 0
ffe_vsubs:  dw 0
ffe_vpit:   dw 0
ffe_fsubs:  dw 0
ffe_fpit:   dw 0
ffe_psubs:  dw 0
ffe_ppit:   dw 0
; the path and the pole
ffe_seg:    dw 0
ffe_segp:   dw 0
ffe_left:   dw 0
ffe_x:      dd 0                ; 16.8, square units
ffe_y:      dd 0
ffe_px:     dw 0                ; the pole, 1.14
ffe_py:     dw 0
ffe_pz:     dw 0
ffe_csp:    dw 0
ffe_lfsr:   dw 0
; the camera
ffe_goal:   dw 0
ffe_prevl:  dw 0
ffe_vl:     dw 0
ffe_pred:   dw 0
ffe_bd:     dw 0
ffe_ad:     dw 0
ffe_best:   dw 0
ffe_any:    dw 0
ffe_spt:    dw 0
ffe_q:      dw 0
ffe_on:     dw 0
ffe_since:  dw 0
ffe_cdir:   db 0
ffe_fol:    db 0
ffe_field:  db 0
ffe_drew:   db 0
ffe_r:      db 0
ffe_cliw:   db 0
ffe_spd:    db 0
ffe_blur:   db 0
ffe_bvar:   db 0
ffe_norm:   db 0
ffe_z1:
    align 2, db 0
ffe_head:   times FFE_HEADSZ db 0       ; the table's head (the spine reads it)
ffe_end:
