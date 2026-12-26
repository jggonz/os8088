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
; PORTED, not written (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md; Bonanza is on the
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
; NEW here, with no ancestor: the camera (FLIPPER-SPEC 49: the owner's DEAD
; ZONE, docs/plans/floppy-flipper/sim/CAMERA.md, which is sim/ffui.js
; moveCamera in its mode 1, ported line for line), the path and the pole
; (BALL-STUDY.md's roll_pole in 1.14).
;
; MEASURED by tests/flipper/ffe1.py at the ..@ffe_t_* labels, which cost the
; guest nothing: they are addresses (and `..@` keeps them out of the local
; labels' scope).
; =============================================================================

    cpu 8086
    bits 16
    org 0

%include "ffabi.inc"
%include "fftab.inc"
%include "ffpmac.inc"

%include "ffeqs.inc"

; --- the header (FLIPPER-SPEC 5.3) --------------------------------------------
ffe_hdr:
    db 'FFM', 'E', FF_ABI, FFE_NVERB
    dw ffe_end
    dw ffe_v_init, ffe_v_frame
    dw ffe_tab                  ; FFE_TABP
    dw ffe_kmap                 ; ...and where the spine puts OSAPI_KEY_MAP's
                                ; 16 bytes before every FFE_FRAME
    dw ffs_score, ffe_hi        ; FFE_SCOREP: the last game's, the sitting's best
    dw ffe_note                 ; FFE_NOTEP: where it asks for a line of ours
    dw ffe_hs                   ; FFE_HSP: the three best scores
%if $ - ffe_hdr != FFE_HSP + 2
 %error "ffeng: its pointers follow the verbs"
%endif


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
    mov ax, [ffe_l + FFL_SET]
    mov [ffe_set], al
    test ah, FFYO_QUICK         ; a machine with time to spare at half refresh halves
    jz .slow                    ; the chase too (FLIPPER-SPEC 101.5)
    mov word [ffe_k + FFK_HMAX], 7FFFh
.slow:
    xor ax, ax
    mov di, ffe_z0              ; every counter and the camera's state
    mov cx, (ffe_z1 - ffe_z0) / 2
    rep stosw
    mov di, ffp_z0              ; the physics' words: what another table set there
    mov cx, (ffp_z1 - ffp_z0) / 2 ; is not this one's
    rep stosw
    mov word [ffe_lfsr], 0ACE1h
    mov si, [ffe_l + FFL_KONST] ; the model's constants and props, where the
    mov di, ffq                 ; physics reads them (ffphys.inc)
    mov cx, [ffth + FFTH_FFQ]
    shr cx, 1
    rep movsw
    mov si, [ffe_l + FFL_PROPS]
    mov di, ffo
    mov cx, [ffth + FFTH_FFO]
    shr cx, 1
    rep movsw
    call ffn_init               ; the options, the best score (95)
    mov bx, [ffe_l + FFL_DESC]  ; the display: the model's rate, a message's
    mov ax, [bx + FFP_RATE]     ; three seconds in frames, the reserve
    mov [ffe_rate], ax
    mov ax, [bx + FFP_FPS]
    mov cx, ax
    shl ax, 1
    add ax, cx
    mov [ffe_msgf], ax
    mov ax, [bx + FFP_DRES]
    mov [ffe_dres], ax
    mov word [ffe_dlmarg], FFE_DLMARG
    mov ax, [ffe_k + FFK_REFP]  ; (a first guess: three quarters of a refresh)
    mov dx, ax
    shr dx, 1
    shr dx, 1
    sub ax, dx
    mov [ffe_need + 2], ax
    mov ax, [bx + FFP_DPOSE]
    mov [ffe_dpose], ax
    mov al, [bx + FFP_DSHIFT]
    mov [ffe_dshift], al
    lea si, [bx + FFP_CAM1]     ; THE CAMERA'S QUIET SPEED at each rate: the slower of
    mov di, ffe_vth             ; the two it chases at, 1/256 line an image, as a |vy|
    mov cx, 7                   ; of the model's: / 5 steps (Turbo's; 3 at every
.q:                             ; refresh) and / 1.3 lines a unit (no card has more)
    mov ax, [si + FFPC_FASTU]
    cmp ax, [si + FFPC_FASTD]
    jbe .q1
    mov ax, [si + FFPC_FASTD]
.q1:
    xor dx, dx
    div cx
    mov [di], ax
    inc di
    inc di
    lea si, [bx + FFP_CAM2]
    sub cx, 3
    cmp cl, 4
    je .q
    mov ax, 0FFFFh
    mov [ffe_dscore], ax
    mov [ffe_dscore + 2], ax
    mov [ffe_dsig], ax
    mov byte [ffe_dpend], 7
    mov [ffe_msg], al
    mov [ffe_clipq], al
    mov [ffe_clipwant], al
    mov [ffe_clip], al
    mov [ffe_csong], al
    mov [ffe_robj], al
    mov [ffe_mwl], al
    mov si, [ffe_l + FFL_FLIP]  ; the flippers' poses: how many; the sprites
    mov ax, [si + FFJ_NPOSE]
    dec ax
    mov [ffe_np1], ax
    mov ax, [si + FFJ_NSPR]
    mov [ffe_nspr], ax
    shl ax, 1
    mov [ffe_nspr2], ax
    mov ax, [si + FFJ_DRV]
    add ax, si
    mov [ffe_drv], ax
    mov ax, [si + FFJ_BLINK]
    mov [ffe_blinkn], ax
    mov byte [ffe_pdirty], 1    ; (the first image walks them all)
    mov word [ffe_wmarg], FFW_MARG
    mov word [ffe_pdrops], 0FFFFh
    mov byte [ffe_pqn], 0
    mov bx, [ffe_drv]           ; each sprite's class, whether its box meets
    add si, FFJ_FLIP            ; another's, what moves it (the table's to read)
    xor di, di
.cls:
    cmp di, [ffe_nspr]
    jae .clsd
    mov al, [bx + FFJD_CLASS]
    cmp word [si + FFJF_W], 0   ; (a lamp of colours: the palette's window
    jne .cl1                    ; is its wheel)
    mov al, FFJC_MUST
.cl1:
    mov [ffe_cls + di], al
    mov al, [bx + FFJD_MEETS]
    mov [ffe_meets + di], al
    mov al, [bx + FFJD_KIND]
    mov [ffe_kind + di], al
    mov al, [bx + FFJD_A]
    mov [ffe_ka + di], al
    add bx, FFJD_SIZE
    add si, FFJF_SIZE
    inc di
    jmp short .cls
.clsd:
    mov si, [ffe_l + FFL_FLIP]
    push ds
    pop es
    mov word [ffe_camh], ffe_camno
    call [ffth + FFTH_INIT]     ; ...and what the table makes of them
    call ffp_setup
    call ffp_reset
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
    mov bx, [ffe_l + FFL_DESC]  ; the camera begins at the table's foot (the
    mov ax, [ffe_bcy]           ; page's restart), where the lane and the
    mov [ffe_prevl], ax         ; path's first place are
    mov dx, [bx + FFP_MAXLINE]
    mov [ffe_cam], dx
    mov [ffe_shown], dx         ; (what FFV_SHOW is given: no step yet)
%ifdef FF_TEST
    mov [ffe_goal], dx
%endif
    push dx                     ; ATTRACT (ffattr.inc): the table's show, and
    call ffa_init               ; the game opens in it
    pop dx
    call ffe_clk
    mov ax, dx
    mov cl, 0FFh                ; CL = the song to open with (FLIPPER-SPEC 68):
    cmp byte [ffe_attr], 0      ; attract's where the game opens in it, so no
    je .song                    ; bar of the table's plays first; else the
    mov bx, [ffe_l + FFL_MUS]   ; table's (0FFh)
    mov cl, [bx + FFU_ATTR]
.song:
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
    mov [ffe_heard], dx         ; (what the music plays, and where it is: a table's)
    mov [ffe_heard + 2], ax
    cld
    push ds
    pop es
..@ffe_t_keys:
%ifdef FF_TEST
    mov al, [ffe_tgo]           ; the test build: a batch of the model's steps
    or al, al                   ; from the host's inputs, and nothing drawn...
    jz .notest
    cmp al, 3                   ; (...or a replay through the real frame,
    je .notest                  ; which holds still at its script's end. READ ONCE:
    cmp al, 4                   ; the host writes it whenever it likes, and a 3 that
    je .thold                   ; came between two looks was a batch over the log's end)
    call ffe_tbatch
.thold:
    ; (A HOLD KEEPS THE FRAME'S CLOCK: it waits a rise and makes that the
    ; last present's. The first image after a hold was reckoned from a
    ; present seconds old - whether its first rise had passed was read off a
    ; count that had wrapped - and two or three frames of every replayed
    ; run were "late" with 130k clocks idle: the test's, not the engine's -
    ; FLIPPER-SPEC 50)
    mov byte [ffe_cliw], 0
    call ffe_vr
    mov ax, [ffe_vsubs]
    mov [ffe_psubs], ax
    mov [ffe_fsubs], ax
    mov ax, [ffe_vpit]
    mov [ffe_ppit], ax
    mov [ffe_fpit], ax
    xor al, al
    jmp .out
.notest:
%endif
    call ffe_keys
    or al, al
    jz .go
    jmp .out
.go:
    mov word [ffe_sfx], 00FFh   ; (no effect asked for yet)
    mov word [ffe_mus], 0FFFFh  ; (...nor anything of the music)
    mov byte [ffe_field], 0
    call ffe_sec                ; (the last image's second half: 67)
.field:
..@ffe_t_step:
    mov byte [ffe_long], 0      ; (ffe_play says; the scripted path has none)
    test byte [ffe_set], FFS_PATH
    jz .real
    call ffe_path               ; the scripted path: place, pole and frame
    jmp short ..@ffe_t_cam
.real:
    call ffa_image                  ; ATTRACT (ffattr.inc): its image - no step, no
    jc ..@ffe_t_pose            ; ball, the view its own
    call ffe_play               ; the model's steps, and the ball they leave
..@ffe_t_cam:
    call ffe_camera             ; the view's top line
    call [ffth + FFTH_RIDE]     ; (the ball on a drawn plunger: lower, 58.3)
..@ffe_t_pose:
    call ffe_poses              ; the flippers, as the model has them
..@ffe_t_rows:
    call ffe_rowsw              ; (the CGA: rows the half-view still shows)
    mov ax, [ffe_cam]
    mov cl, [ffe_set]
    xor ch, ch
    FFE_VCALL FFV_ROWS
    call ffe_sec                ; (7 rows are 60k clocks: a look after them)
..@ffe_t_disp:
    test byte [ffe_set], FFS_PATH
    jnz ..@ffe_t_comp           ; (the scripted path shows the plate)
    cmp byte [ffe_field], 0     ; (once a frame: its clock is the frame's)
    jne ..@ffe_t_comp
    cmp byte [ffe_long], 0      ; (a long image: the display's 3k of looking
    je .disp                    ; for a line to write waits an image too -
    test byte [ffe_k + FFK_FLAGS], FFKF_PRE ; where its rows go straight to
    jnz ..@ffe_t_comp           ; the glass. On the ring cards the display is
.disp:                          ; also what points at the one the view gains)
    call ffe_display              
..@ffe_t_comp:
    mov si, FFG_NEWVIEW
    cmp byte [ffe_hide], 0
    je .shown
    or si, FFG_HIDE
.shown:
    ; THE BALL ON THE FLOOR IS DRAWN UNDER WHAT STANDS ABOVE IT (FLIPPER-SPEC
    ; 60): the model knows its level. NOT IN A LONG IMAGE - the frame a
    ; flipper strikes in has no room, and the upper flipper stands beside the
    ; ramp's rails: the ball shows over the rail for that image
    mov byte [ffe_bfl], 0
    cmp word [ffs_level], 0
    jne .occ
    cmp byte [ffe_long], 0
    jne .occ
    or si, FFG_FLOOR
    inc byte [ffe_bfl]
.occ:
    call ffe_half               ; THE HALF-STEP (FLIPPER-SPEC 67): the view's
    mov ax, [ffe_bcx]           ; and, with SI's FFG_BOX2, a first box of the
    mov dx, [ffe_bcy]           ; ball's; what follows is then its second
    mov cx, [ffe_bfr]
    push si
    FFE_VCALL FFV_BALLC
    pop si
    test si, FFG_BOX2
    jnz ..@ffe_t_mid
    mov [ffe_r], al
    test byte [ffe_hf], 2       ; (the last image's second box, still to go
    jz ..@ffe_t_mid             ; down: before the wheel and the present)
    call ffe_sdrain
..@ffe_t_mid:
    call ffe_wnow               ; WHAT AN IMAGE NEEDS AFTER ITS STEPS: this one's, or
    sub ax, [ffe_sat]           ; the dearest of late, an eighth nearer to this one's
    mov bx, [ffe_nk]            ; (images with a flipper struck by themselves; never
    mov dx, [ffe_k + FFK_REFP]  ; over a refresh and a half: that was a wait for
    mov cx, dx                  ; something)
    shr cx, 1
    add dx, cx
    cmp ax, dx
    ja .need
    mov dx, [ffe_need + bx]
    sub dx, ax
    jbe .nset
    mov cl, 3
    shr dx, cl
    neg dx
    add dx, [ffe_need + bx]
    mov ax, dx
.nset:
    mov [ffe_need + bx], ax
.need:
    mov byte [ffe_kmid], 0
    test byte [ffe_set], FFS_RATE2
    jnz .present
    call ffe_passed             ; half refresh: is the first rise behind us?
    jc .present
    mov byte [ffe_kmid], 1
    pushf                       ; no: wait for it, and its window is the
    mov al, [ffe_k + FFK_FLAGS] ; palette's
    and al, FFKF_CLI
    mov [ffe_cliw], al
    mov ax, [ffe_kel]           ; (the Shifts sampled while it waits)
    call ffe_kwait
    call ffe_vrmid
..@ffe_t_mrise:
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL
    jz .mid1
    call ffe_wnow               ; DX = HOW LATE IN THE BLANK this window is (PIT
    sub ax, [ffe_k + FFK_REFP]  ; counts): a frame's work can end inside the one
    cwd                         ; it is in time for
    not dx
    and dx, ax
    mov ax, 0001h               ; (not the frame's tick)
    FFE_VCALL FFV_PAL
.mid1:
    popf
.present:
    test byte [ffe_set], FFS_PATH
    jnz .nowheel
    cmp byte [ffe_wcal], 0      ; (the first image: the commit's path timed)
    jne .wh
    cmp word [ffe_frames], 1
    jne .nowheel
    call ffe_wcalib
.wh:
    call ffe_wheel              ; THE WHEEL: the time left before the sync
.nowheel:
..@ffe_t_dlate:
    call ffe_dlate              ; ...and THE DISPLAYS, in what is left of it
..@ffe_t_dlate1:
    call ffe_ahead              ; ...and the ring's rows beside the view (90)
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
    test byte [ffe_set], FFS_RATE2 | FFS_PATH
    jnz .wevery                 ; (half refresh, the game: the Shifts sampled
    cmp byte [ffe_wcn], 0       ; in the wait - unless the wheel has spent it,
    jne .w2                     ; or the displays have (they sample as they
    cmp byte [ffe_dlw], 0       ; go), or ffe_passed's count says there is
    jne .w2                     ; none)
    mov ax, [ffe_kel]
    cmp byte [ffe_kmid], 0
    je .w1
    mov ax, [ffe_k + FFK_REFP]  ; (after the first rise: a refresh has gone)
.w1:
    call ffe_kwait
    jmp short .w2
.wevery:
    call ffe_nwait
.w2:
    test byte [ffe_k + FFK_FLAGS], FFKF_PRE
    jz .w3
    call ffe_vrown
    jmp short .w4
.w3:
    call ffe_vr
.w4:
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
    jz .pal                     ; interrupts still off - AND THE PALETTE AFTER
    FFE_VCALL FFV_BALLW         ; IT, in the same window. It used to wait
.pal:                           ; "for the next window", which a played image
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL ; has none of: a ball kept at the
    jz .nopal                   ; view's top stopped every cycle and every
    call ffe_palt               ; lamp for as long as it stayed there - the
    test byte [ffe_r], FFR_ROW0 ; owner's "freezes up the whole table"
    jz .pal1                    ; (DX, how late the rise was seen, and with it
    push ax                     ; what the box took)
    push dx
    call ffe_wnow
    pop dx
    add dx, ax
    pop ax
.pal1:
    FFE_VCALL FFV_PAL
.nopal:                         ; (FLIPPER-SPEC 54)
    popf
    test byte [ffe_r], FFR_NONE | FFR_ROW0
    jnz ..@ffe_t_end
..@ffe_t_ballw:
    FFE_VCALL FFV_BALLW
..@ffe_t_end:
    mov ax, [ffe_cam]           ; (the view on the glass, for the wheel's beam)
    mov [ffe_shown], ax
    cmp byte [ffe_field], 0
    jne .next
    call ffe_period             ; a frame is field 0's rise to field 0's rise
    mov ax, [ffe_per]           ; (the status page's turn is TIME's: its clock
    add [ffe_rotl], ax          ; is the periods', in ticks of 65,536 counts -
    mov ax, [ffe_per + 2]       ; it was a count of images that were not
    adc [ffe_rot], ax           ; long, and turned slower under a cradled
    jnc .next                   ; ball: FLIPPER-SPEC 55)
    mov word [ffe_rot], 0FFFFh
.next:
    test byte [ffe_set], FFS_RATE2
    jz .done
    inc byte [ffe_field]
    cmp byte [ffe_field], 2
    jae .done
    jmp .field
.done:
    inc word [ffe_frames]
    test byte [ffe_set], FFS_PATH
    jnz .nomw
    cmp word [ffs_state], FFST_OVER ; the best score since the program was opened
    jne .nohi
    call ffn_end                ; ...and the three best ever (FLIPPER-SPEC 95.3)
.nohi:
    call [ffth + FFTH_MUSWANT]  ; (the song the state wants: FLIPPER-SPEC 28)
.nomw:
%ifdef FF_TEST
    cmp byte [ffe_tgo], 3       ; a replay: the view's line logged an image,
    jne .nolog                  ; and the host stopped for more script
    call ffe_tlogcam
.nolog:
%endif
    mov al, FFX_GO
    call ffa_code                   ; ATTRACT: FFX_NEW when a game began in it
.out:
..@ffe_t_out:
    mov bx, [ffe_sfx]           ; what the spine's sound wants of the frame
    mov word [ffe_sfx], 00FFh
    mov si, [ffe_mus]
    mov word [ffe_mus], 0FFFFh
    mov ah, [ffe_fit]
    mov di, [ffe_fxl]
    mov word [ffe_fxl], 00FFh
    mov cx, [ffe_per]
    mov dx, [ffe_per + 2]
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; ffe_palt - FFV_PAL's arguments at a present (FLIPPER-SPEC 54): AL = the
; field, AH = FFVP_LONG in a long image, and with field 0 - the frame's tick -
; CL = THE REFRESHES THAT HAVE GONE since the last field 0's rise, by the
; clock: this rise's sample against that one's (ffe_period's own pair, read
; before it moves them), to the nearest refresh. Two when the frame was on
; time, three when it was late: the cycles are time's, so a late frame's
; step catches up. FFE_PALMAX at most - a launch's first frame, a hold: what
; is over that is dropped, not chased. DX = FFV_PAL's. Clobbers BX
; -----------------------------------------------------------------------------
FFE_PALMAX  equ 6
ffe_palt:
    mov al, [ffe_field]
    xor ah, ah
    cmp byte [ffe_long], 0
    je .h
    mov ah, FFVP_LONG
.h:
    xor cx, cx
    or al, al
    jnz .r
    mov bx, [ffe_fpit]          ; (the count runs DOWN: old - new, borrowed
    sub bx, [ffe_vpit]          ; from the ticks)
    mov dx, [ffe_vsubs]
    sbb dx, [ffe_fsubs]
    mov cx, [ffe_k + FFK_REFP]
    shr cx, 1
    add bx, cx                  ; (to the nearest)
    adc dx, 0
    xor cx, cx
.c:
    or dx, dx
    jnz .s
    cmp bx, [ffe_k + FFK_REFP]
    jb .r
.s:
    sub bx, [ffe_k + FFK_REFP]
    sbb dx, 0
    inc cx
    cmp cl, FFE_PALMAX
    jb .c
.r:
    mov dx, [ffe_k + FFK_REFP]  ; DX = how much later in its refresh this rise was
    shr dx, 1                   ; seen than the last (an interrupt in the wait
    sub bx, dx                  ; for it), or 0
    mov dx, 0
    jbe .on
    or al, al
    jnz .on
    mov dx, bx
.on:
    ret

; -----------------------------------------------------------------------------
; ffe_poses - THE FLIPPERS AS SPRITES (FLIPPER-SPEC 13): for each, the pose
; nearest where the model has it - round(p x (poses - 1) / swing) - and
; FFV_POSE when that is not the pose shown. Asked for EVERY image, before
; the rows and the ball's box: a flipper that has moved is drawn in the image
; its steps were taken for, never a frame late, because the ball is where a
; flipper at that place put it. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_poses:
    xor bx, bx
.f:
    mov ax, [ffs_fp + bx]
    cmp ax, [ffe_pfp + bx]
    je .n
    mov [ffe_pfp + bx], ax
    mul word [ffe_np1]
    mov cx, [ffq + FFQ_SWING0 + bx]
    jcxz .n
    mov dx, cx
    shr dx, 1
    add ax, dx
    xor dx, dx
    div cx
    call ffe_setpose
.n:
    inc bx
    inc bx
    cmp bx, [ffe_nfl2]
    jb .f
    ; THE PROPS (FLIPPER-SPEC 16, 19): the table's walk
    jmp [ffth + FFTH_PROPS]

; ffe_setpose - sprite BX / 2 is to be shown in pose AX: FFV_POSE when that
; is not the pose it is in. Preserves BX, SI
ffe_setpose:
    cmp ax, [ffe_pose + bx]
    je .r
    mov [ffe_pose + bx], ax
    mov byte [ffe_posed], 1     ; (the display's budget wants to know)
    push bx
    push si
    mov dx, ax
    mov ax, bx
    shr ax, 1
    FFE_VCALL FFV_POSE
    pop si
    pop bx
.r:
    ret

; =============================================================================
; THE WHEEL (FLIPPER-SPEC 19): Bounce Bonanza's (apps/bonanza/bzwheel.inc),
; ported. A prop's pose is worked out from the model's state and its STEP
; clock, never from frames; a change is DUE, and how soon it must reach the
; glass is its CLASS (FFJD_CLASS):
;   MUST     in the image it happens in - a flipper, a drop target: FFV_POSE,
;            composed with the ball's box and written after the sync
;   FAST     the next image at the latest (a struck sling, a bumper's cap)
;   SLOW     within FFW_PRO images (a lamp, the wanted shot's blink)
;   AMBIENT  within twice that
; and until then it is a CANDIDATE of the wheel, which commits it in the time
; the frame has left before its sync (ffe_wheel) - time the engine would
; spend spinning on the status port. A sprite outside the view is told its
; pose at once: the video module keeps that as state and its picture catches
; up before its rows are shown (ff6845.inc ffv_fresh; ffvga.asm's owed copy).
; =============================================================================
FFW_MARG    equ 1600            ; PIT counts the wheel leaves before the sync
                                ; (BZ_WMARG, the same)
FFW_GRD     equ 2               ; lines kept clear of the beam (BZ_WGRD)
FFW_PRO     equ 2               ; images a SLOW change may wait for the wheel
FFW_PROMAX  equ 3               ; ...and the most promoted an image
FFW_PATH    equ 160             ; the wheel's own path to a commit, PIT counts
                                ; (BZ_WPATH is 50: this one's is a far call
                                ; and the module's three multiplies)
FFW_CALN    equ 8               ; commits a calibration span (BZ_CALN)
FFW_MAXC    equ 8               ; candidates an image
FFW_MAXQ    equ 16              ; sprites that may be waiting

; -----------------------------------------------------------------------------
; ffe_due - sprite DI's true pose is AX. Not the pose asked for: it is DUE -
; told at once (FFV_POSE) when it is MUST, a lamp of colours or outside the
; view, else queued for the wheel ([ffe_pq]; a full queue tells at once).
; Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
ffe_due:
    mov [ffe_ptru + di], al
    mov bx, di
    shl bx, 1
    cmp ax, [ffe_pose + bx]
    je .r                       ; (as asked: the queue drops it, if it is there)
    cmp byte [ffe_page + di], 0
    jne .r                      ; (waiting already: its pose is [ffe_ptru])
    cmp byte [ffe_cls + di], FFJC_MUST
    je .set
    push ax
    call ffe_inview
    pop ax
    jnc .set2                   ; (OUT OF THE VIEW: told at once. ffe_inview
                                ; has BX - this went to .set with the table's
                                ; FFC_DESC in it for a sprite, so FFV_POSE was
                                ; asked for sprite 11,000-odd and both
                                ; modules wrote where that fell: FLIPPER-SPEC 26)
    mov bl, [ffe_pqn]
    cmp bl, FFW_MAXQ
    jae .set2
    xor bh, bh
    mov cx, di
    mov [ffe_pq + bx], cl
    inc byte [ffe_pqn]
    mov byte [ffe_page + di], 1
.r:
    ret
.set2:
    mov bx, di
    shl bx, 1
.set:
    push si
    push di
    call ffe_setpose
    pop di
    pop si
    ret

; ffe_inview - CF = 1 when sprite DI's box has lines in the next image's
; view; CX, DX = its first line and the one past its last. Clobbers AX, BX
%if FFJF_SIZE != 12
 %error "ffe_inview multiplies by 12"
%endif
ffe_inview:
    mov bx, di
    shl bx, 1
    shl bx, 1
    mov ax, bx
    shl bx, 1
    add bx, ax
    add bx, [ffe_l + FFL_FLIP]
    mov cx, [bx + FFJ_FLIP + FFJF_X]
    mov [ffe_ix0], cx           ; (its bytes across, for the ball's test)
    add cx, [bx + FFJ_FLIP + FFJF_W]
    mov [ffe_ix1], cx
    mov cx, [bx + FFJ_FLIP + FFJF_Y]
    mov dx, cx
    add dx, [bx + FFJ_FLIP + FFJF_H]
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [ffe_cam]
    cmp dx, ax
    jbe .no
    add ax, [bx + FFP_VIEW]
    cmp cx, ax
    jae .no
    stc
    ret
.no:
    clc
    ret

; -----------------------------------------------------------------------------
; ffe_queue - THE DUE, each image: one whose pose is asked for by now is
; dropped; one that has waited its class's images (FAST 1, SLOW FFW_PRO,
; AMBIENT twice that) is PROMOTED - FFV_POSE, FFW_PROMAX an image but for
; the FAST - as is one the view has left; the rest are the wheel's
; CANDIDATES ([ffe_wcl], FFW_MAXC), but for one on the ball's lines, whose
; box the ball's compose reads. Ancestor: bzwheel.inc bz_props' candidate
; choice and bz_wpro's promotion (BZ_WPRO frames). Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_queue:
    mov byte [ffe_wcn], 0
    ; THE LAST IMAGE'S BALL IS KEPT EVERY IMAGE, not only in one with
    ; something due (FLIPPER-SPEC 58.4): it was kept here below .go, so the
    ; first image of a queue reckoned the ball's lines from a place images
    ; old - and a lamp that changed in the image a ball left it (SHOOT AGAIN,
    ; dark at the drain since one save a ball) was committed under the box
    ; that erases the ball, which then put the old pose back
    mov ax, [ffe_bcy]
    mov dx, ax
    xchg dx, [ffe_pby]
    mov cx, [ffe_bcx]
    mov bx, cx
    xchg bx, [ffe_pbx]
    cmp byte [ffe_pqn], 0
    jne .go
    ret
.go:
    mov byte [ffe_promo], 0
    cmp ax, dx                  ; the lines the ball's boxes may be on
    jbe .b1
    xchg ax, dx
.b1:
    sub ax, FFW_BALL
    jnc .b2
    xor ax, ax
.b2:
    add dx, FFW_BALL
    mov [ffe_wb0], ax
    mov [ffe_wb1], dx
    mov ax, cx                  ; ...and the bytes across (a byte - a VGA
    mov dx, bx                  ; address - is four of the world's pixels on
                                ; every card)
    cmp ax, dx
    jbe .b3
    xchg ax, dx
.b3:
    sub ax, FFW_BALL
    jnc .b4
    xor ax, ax
.b4:
    add dx, FFW_BALL
    shr ax, 1
    shr ax, 1
    shr dx, 1
    shr dx, 1
    mov [ffe_wx0], ax
    mov [ffe_wx1], dx
    xor si, si                  ; SI = the entry read, [ffe_qw] the one written
    mov word [ffe_qw], 0
.q:
    mov ax, si
    cmp al, [ffe_pqn]
    jb .q0
    mov al, [ffe_qw]
    mov [ffe_pqn], al
    ret
.q0:
    xor bh, bh
    mov bl, [ffe_pq + si]
    mov di, bx                  ; DI = the sprite
    shl bx, 1
    xor ah, ah
    mov al, [ffe_ptru + di]
    cmp ax, [ffe_pose + bx]
    je .drop
    push ax
    call ffe_inview             ; CX, DX = its lines
    pop ax
    jnc .set
    mov bl, [ffe_cls + di]      ; how long it may wait
    mov bh, 1
    cmp bl, FFJC_FAST
    je .age
    mov bh, FFW_PRO
    cmp bl, FFJC_SLOW
    je .age
    mov bh, 2 * FFW_PRO
.age:
    cmp [ffe_page + di], bh
    jbe .cand
    cmp bl, FFJC_FAST
    je .set
    cmp byte [ffe_meets + di], 0 ; (with its fellows, whatever the count)
    jne .set
    cmp byte [ffe_promo], FFW_PROMAX
    jae .cand                   ; (promoted enough this image: the next)
    inc byte [ffe_promo]
.set:
    mov bx, di
    shl bx, 1
    push si
    push di
    call ffe_setpose
    pop di
    pop si
.drop:
    mov byte [ffe_page + di], 0
    jmp short .next
.cand:
    inc byte [ffe_page + di]
    mov bx, [ffe_qw]            ; (kept)
    xchg ax, di
    mov [ffe_pq + bx], al
    xchg ax, di
    inc word [ffe_qw]
    cmp byte [ffe_meets + di], 0 ; one whose box meets another's: FFV_POSE's,
    jne .next                   ; which writes them in order
    cmp cx, [ffe_wb1]           ; where the ball's boxes may be - its lines
    jae .c1                     ; AND its bytes across: never the wheel's
    cmp dx, [ffe_wb0]           ; (the ball's compose reads the picture there)
    jbe .c1
    mov cx, [ffe_ix0]
    cmp cx, [ffe_wx1]
    ja .c1
    mov cx, [ffe_ix1]
    cmp cx, [ffe_wx0]
    jae .next
.c1:
    mov bl, [ffe_wcn]
    cmp bl, FFW_MAXC
    jae .next
    xor bh, bh
    mov cx, di
    mov [ffe_wcl + bx], cl
    mov [ffe_wcp + bx], al      ; (its true pose)
    inc byte [ffe_wcn]
.next:
    inc si
    jmp .q

%ifdef FF_TEST
ffe_tfl:    dw 0, 0             ; presses of the left flipper, of the right
ffe_tprev:  db 0, 0
%endif

; =============================================================================
; THE SCROLL IN HALF-STEPS (FLIPPER-SPEC 67; the CGA and the Hercules)
; =============================================================================
FFE_HMARG   equ 2100            ; PIT counts to spare after both composes
FFE_HOPEN   equ 3700            ; the half-view's frame has begun on either card

; -----------------------------------------------------------------------------
; ffe_half - THIS IMAGE'S STEP IN TWO, when it can be. SI = FFV_BALLC's FFG_*
; for the ball at its place. The half-view is asked of the next FFV_FLIP; a
; ball that moved is composed HALFWAY here, and SI's FFG_BOX2 says that the
; one at its place is the second box - if the clock has room for both, by
; what the last image's compose took. No room: one step, as it always was.
; [ffe_hf] = what is left for the next frame (ffe_sec). Clobbers all but SI, DS
; -----------------------------------------------------------------------------
ffe_half:
    xor bl, bl
    xchg bl, [ffe_two]
    mov al, [ffe_set]
    and al, FFS_FINE | FFS_RATE2
    cmp al, FFS_FINE
    jne .no
    test byte [ffe_k + FFK_FLAGS], FFKF_PRE
    jz .go
.no:
    ret
.go:
    xor di, di                  ; [ffe_cc] = what two composes take, by the
    xchg di, [ffe_ct]           ; last image that read the clock: the two it
    or di, di                   ; made, or its one twice
    jz .old
    sub di, [ffe_kel]
    neg di
    test bl, 1
    jnz .two
    shl di, 1
.two:
    mov [ffe_cc], di
.old:
    mov cx, [ffe_shown]
    cmp cx, [ffe_cam]
    je .no
    add cx, [ffe_cam]
    shr cx, 1                   ; CX = the half-view's line
    mov bl, [ffe_hide]
    or bl, [ffe_dch]            ; (the last image's: ffe_dlate has not run)
    jnz .view
    mov bx, [ffe_bcx]
    mov dx, [ffe_bcy]
    cmp bx, [ffe_dcx]
    jne .ball
    cmp dx, [ffe_dcy]
    je .view                    ; (it lies on the table: it moves with it)
.ball:
    mov ax, [ffe_cam]
    sub ax, cx
    jns .h
    neg ax
.h:
    cmp ax, [ffe_k + FFK_HMAX]  ; (a step this card has no time to halve: out
    ja .no                      ; before the clock is read)
    push dx
    call ffe_wnow
    pop dx
    mov [ffe_ct], ax
    cmp byte [ffe_hf], 0        ; (the last one's second box is not down yet)
    jne .no
    mov di, [ffe_cc]
    add di, ax                  ; (past a word, the image is late already)
    add di, FFE_HMARG
    mov ax, [ffe_k + FFK_REFP]
    shl ax, 1
    cmp di, ax
    ja .no
    add bx, [ffe_dcx]
    shr bx, 1
    mov [ffe_mx], bx
    add dx, [ffe_dcy]
    shr dx, 1
    mov [ffe_my], dx
    inc byte [ffe_two]
.view:
    push si
    push cx
    call ffe_sdrain
    pop ax
    pop si
    xor cx, cx
    FFE_VCALL FFV_HALF
    or byte [ffe_two], 2
    mov al, 1
    test [ffe_two], al
    jz .set
    push si
    or si, FFG_HALF
    mov ax, [ffe_mx]
    mov dx, [ffe_my]
    mov cx, [ffe_bfr]
    FFE_VCALL FFV_BALLC
    pop si
    or si, FFG_BOX2
    mov [ffe_r], al
    mov al, 3
.set:
    mov [ffe_hf], al
    ret

; -----------------------------------------------------------------------------
; ffe_sec - THE LAST IMAGE'S SECOND HALF: what of it is still to do and the
; beam allows now. ffe_sdrain - all of it, waiting. Clobber all but DS, ES
; -----------------------------------------------------------------------------
ffe_sdrain:
    call ffe_sec
    cmp byte [ffe_hf], 0
    jne ffe_sdrain
.r:
    ret
ffe_sec:
    cmp byte [ffe_hf], 0
    je ffe_sdrain.r
    push es
    pushf
    cli
    call ffe_wnow
    jnc .t
    mov ax, 0FFFFh
.t:
    test byte [ffe_hf], 1
    jz .box
    cmp ax, FFE_HOPEN           ; the 6845 has begun the half-view's frame...
    jb .x
    and byte [ffe_hf], ~1
    cmp ax, [ffe_k + FFK_REFP]  ; ...and is not about to begin the next (then
    jae .box                    ; FFV_FLIP sets both, for the next image)
    push ax
    mov cx, 1
    FFE_VCALL FFV_HALF
    pop ax
.box:
    test byte [ffe_hf], 2
    jz .x
    mov cx, 2                   ; (the module knows its lines: CF = 1 while
    FFE_VCALL FFV_HALF          ; the beam is in the way)
    jc .x
    mov byte [ffe_hf], 0
.x:
    popf
    pop es
    ret

; -----------------------------------------------------------------------------
; ffe_rowsw - BEFORE FFV_ROWS: with the half-view still on the glass the rows
; this image gains can be ones it is showing (the CGA's slack is short), so
; the beam is let past them first. Clobbers all but DS, ES
; -----------------------------------------------------------------------------
ffe_rowsw:
    cmp byte [ffe_two], 0       ; (the last image was not halved)
    je ffe_sdrain.r
    mov ax, [ffe_cam]
    mov cx, 3
    FFE_VCALL FFV_HALF
.w:                             ; AX = the count the beam is past them at (0:
    push ax                     ; none of the rows is one that shows)
    call ffe_sec
    call ffe_wnow
    pop cx
    jc .r
    cmp ax, cx
    xchg ax, cx
    jb .w
    ; THE LAST IMAGE'S WHOLE LINE GOES TO THE 6845 BEFORE THE ROWS: once FFV_ROWS has
    ; been told this image's, that is the line FFV_HALF would show. An image whose
    ; work is short is here before the half-view's frame has begun, and waits for it
.r:
    test byte [ffe_hf], 1
    jz .x
    call ffe_sec
    jmp short .r
.x:
    ret

; -----------------------------------------------------------------------------
; ffe_wnow - AX = PIT counts since the last present's rise; CF = 1 when that
; is past a word. Ancestor: bzwheel.inc bz_wnow / bz_elap. Clobbers DX
; -----------------------------------------------------------------------------
ffe_wnow:
    call ffe_clk
    mov ax, [ffe_ppit]          ; (the count runs down)
    sub ax, [ffe_pitl]
    mov dx, [ffe_subs]
    sbb dx, [ffe_psubs]
    jz .ok
    stc
.ok:
    ret

; -----------------------------------------------------------------------------
; ffe_wheel - THE WHEEL, before the wait for the image's sync: the candidates
; the walk listed, each committed (FFV_COMMIT) when its commit ENDS before
; the deadline - the sync less FFW_MARG - and does not meet the beam: it ends
; before the beam reaches the sprite's first line less FFW_GRD (AHEAD), or it
; starts after the beam has passed its last (BEHIND). Pass 1 takes those that
; can go now; pass 2 SPINS on the clock for each one left until the beam has
; passed it, when its commit would still end by the deadline. The test and
; its commit are one critical section. A commit that ends past the deadline
; all the same widens the margin (the ancestor's trim), by half of FFW_MARG
; up to four of them; one that does not narrows it by 8 counts.
; Ancestor: bzwheel.inc bz_wheel, bz_wreck, bz_wahead / bz_wbehind,
; bz_wcommit (W:1777-2065). CHANGED: the beam is reckoned from the last
; PRESENT's rise and this card's line time (FFK_B0, FFK_LINE) - at half
; refresh the image's sync is two rises on, so the beam's place is the time
; past the first; a candidate's cost is its whole box by the calibration
; (ffe_wcalib), not a clipped count of cells; the trim moves the margin, not
; a percentage of every cost. Not ported: the lead (a commit carried across
; the sync), the clock group. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_wheel:
    cmp byte [ffe_wcn], 0
    jne .go
.no:
    ret
.go:
    mov ax, [ffe_cam]           ; a view moving faster than the ring's slack
    sub ax, [ffe_shown]         ; has rows still to write after the sync, from
    jns .mv                     ; the picture: no commit goes to the glass
    neg ax                      ; alone then
.mv:
    mov bx, [ffe_l + FFL_DESC]
    cmp ax, [bx + FFP_SLACK]
    ja .no
..@ffe_t_wheel0:
    mov ax, [ffe_k + FFK_REFP]
    xor dx, dx
    test byte [ffe_set], FFS_RATE2
    jnz .p1
    mov dx, ax                  ; half refresh: the beam's refresh began a
    shl ax, 1                   ; rise after the present
.p1:
    mov [ffe_wbase], dx
    sub ax, [ffe_wmarg]
    mov [ffe_wdl], ax
    mov byte [ffe_wpass], 0
.pass:
    xor bx, bx
.c:
    cmp bl, [ffe_wcn]
    jb .c0
    jmp .pend
.c0:
    mov al, [ffe_wcl + bx]
    test al, 80h
    jz .c1
    jmp .cn
.c1:
    xor ah, ah
    mov di, ax                  ; DI = the sprite
    push bx
    shl di, 1
    mov cx, [ffe_wcost + di]    ; CX = its commit's cost
    ; its lines on the glass shown: SI = first, DI = last + 1 (of the view)
    mov ax, FFJF_SIZE / 2
    mul di
    mov bx, ax
    add bx, [ffe_l + FFL_FLIP]
    add bx, FFJ_FLIP
    mov si, [bx + FFJF_Y]
    mov di, si
    add di, [bx + FFJF_H]
    mov byte [ffe_wfree], 1     ; not on the glass shown: the beam cannot
    mov bx, [ffe_l + FFL_DESC]  ; meet it
    mov ax, [ffe_shown]
    sub di, ax
    jbe .t0
    sub si, ax
    jae .t1
    xor si, si
.t1:
    cmp si, [bx + FFP_VIEW]
    jae .t0
    mov byte [ffe_wfree], 0
    mov ax, si                  ; AHEAD's bound: (B0 + F - GRD) lines
    add ax, [ffe_k + FFK_B0]
    sub ax, FFW_GRD
    call .lines
    mov [ffe_wta], ax
    mov ax, di                  ; BEHIND's: (B0 + L + 1 + GRD) lines
    add ax, [ffe_k + FFK_B0]
    add ax, FFW_GRD
    call .lines
    mov [ffe_wtb], ax
.t0:
    pop bx
.again:
    pushf
    cli
    call ffe_wnow               ; AX = now
    jc .stop
    mov dx, ax
    add dx, cx                  ; its end, by the deadline: or the wheel STOPS
    jc .stop                    ; (the candidates are in the raster's order
    cmp dx, [ffe_wdl]           ; and cost about the same)
    ja .stop
    cmp byte [ffe_wfree], 0
    jne .commit
    sub ax, [ffe_wbase]         ; AX = the beam's time in its refresh
    jae .bm
    xor ax, ax
.bm:
    cmp ax, [ffe_wtb]           ; BEHIND the beam
    jae .commit
    mov dx, ax
    add dx, cx
    cmp dx, [ffe_wta]           ; AHEAD of it
    jbe .commit
    cmp byte [ffe_wpass], 0     ; in its way: pass 2 spins until it has
    je .skip                    ; passed, if the commit then still ends by
    mov dx, [ffe_wtb]           ; the deadline
    add dx, [ffe_wbase]
    add dx, cx
    jc .skip
    cmp dx, [ffe_wdl]
    ja .skip
    popf
    jmp short .again
.commit:
    push bx
    push cx
    mov dl, [ffe_wcp + bx]
    xor dh, dh
    mov al, [ffe_wcl + bx]
    xor ah, ah
    mov bx, ax                  ; (the queue drops it at the next image)
    shl bx, 1
    mov [ffe_pose + bx], dx
    FFE_VCALL FFV_COMMIT
    pop cx
    pop bx
    or byte [ffe_wcl + bx], 80h
    inc word [ffe_wcom]
    call ffe_wnow               ; THE TRIM
    jc .over
    cmp ax, [ffe_wdl]
    ja .over
    cmp word [ffe_wmarg], FFW_MARG + 8
    jb .skip
    sub word [ffe_wmarg], 8
    jmp short .skip
.over:
    inc word [ffe_wover]
    cmp word [ffe_wmarg], 4 * FFW_MARG
    jae .skip
    add word [ffe_wmarg], FFW_MARG / 2
.skip:
    popf
.cn:
    inc bx
    jmp .c
.stop:
    popf
    inc word [ffe_wstop]
..@ffe_t_wheel1:
    ret
.pend:
    inc byte [ffe_wpass]
    cmp byte [ffe_wpass], 2
    jae .out
    jmp .pass
.out:
..@ffe_t_wheel2:
    ret
.lines:                         ; AX lines (below 0: none) -> AX PIT counts
    jns .l1
    xor ax, ax
.l1:
    mul word [ffe_k + FFK_LINE] ; (1/16 counts a line)
    push cx
    mov cx, 4
.l2:
    shr dx, 1
    rcr ax, 1
    loop .l2
    pop cx
    or dx, dx
    jz .l3
    mov ax, 0FFFFh
.l3:
    ret

; -----------------------------------------------------------------------------
; ffe_wcalib - THE CALIBRATION, once a launch, on the first image shown: the
; commit's own loop (FFV_WCAL: a rectangle of the view's top left corner onto
; itself) over 8 lines x 16 bytes, 24 x 16 and 24 x 8, FFW_CALN times each,
; interrupts shut inside each. With T1, T2, T3 the means in PIT counts:
;   a line of 16 bytes  R = (T2 - T1) / 16         (kept as 1/16 counts)
;   a byte              B = (T2 - T3) / (24 x 8)   (1/16 counts: / 12)
;   a line's own        L = R - 16 B
;   the fixed part      A = T1 - 8 R + FFW_PATH
; and each sprite's whole commit, A + H (L + W B), priced once: [ffe_wcost].
; Ancestor: bzwheel.inc bz_wcalib, bz_wspan (W:2421; the CGA there 290 /
; 2,248 / 891 counts). CHANGED: a line and a byte are this card's units (the
; ancestor's are a word-line and a column of a block row), and the corner is
; always the view's top left - no prop is there on this table at the serve.
; Measured: FLIPPER-SPEC 19. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_wcalib:
    mov byte [ffe_wcal], 1
    mov cx, 8
    mov dx, 16
    call .span
    mov [ffe_wT], ax
    mov cx, 24
    mov dx, 16
    call .span
    mov [ffe_wT + 2], ax
    mov cx, 24
    mov dx, 8
    call .span
    mov [ffe_wT + 4], ax
    mov ax, [ffe_wT + 2]
    sub ax, [ffe_wT]
    jae .r
    xor ax, ax
.r:
    mov si, ax                  ; SI = R, 1/16 counts
    mov ax, [ffe_wT + 2]
    sub ax, [ffe_wT + 4]
    jae .b
    xor ax, ax
.b:
    xor dx, dx
    mov cx, 12
    div cx
    mov [ffe_wB], ax            ; B, 1/16 counts
    mov cl, 4
    shl ax, cl
    mov dx, si
    sub dx, ax
    jae .l
    xor dx, dx
.l:
    mov [ffe_wL], dx            ; L, 1/16 counts
    shr si, 1                   ; 8 R
    mov ax, [ffe_wT]
    sub ax, si
    jae .a
    xor ax, ax
.a:
    add ax, FFW_PATH
    mov [ffe_wA], ax
    ; each sprite's cost
    mov si, [ffe_l + FFL_FLIP]
    add si, FFJ_FLIP
    xor di, di
.s:
    mov ax, [si + FFJF_W]
    mul word [ffe_wB]
    add ax, [ffe_wL]
    mul word [si + FFJF_H]
    mov cx, 4
.s1:
    shr dx, 1
    rcr ax, 1
    loop .s1
    add ax, [ffe_wA]
    mov [ffe_wcost + di], ax
    add si, FFJF_SIZE
    inc di
    inc di
    cmp di, [ffe_nspr2]
    jb .s
    ret
.span:                          ; CX lines x DX bytes -> AX, the mean
    mov word [ffe_wsum], 0
    mov byte [ffe_wn], FFW_CALN
.sp:
    push cx
    push dx
    mov ax, [ffe_cam]
    pushf
    cli
    call ffe_clk
    push word [ffe_pitl]
    FFE_VCALL FFV_WCAL
    call ffe_clk
    pop ax
    popf
    sub ax, [ffe_pitl]          ; (the count runs down; a reload is a word)
    add [ffe_wsum], ax
    pop dx
    pop cx
    dec byte [ffe_wn]
    jnz .sp
    mov ax, [ffe_wsum]
    mov cl, 3
    shr ax, cl
%if FFW_CALN != 8
 %error "ffe_wcalib's mean is a shift by 3"
%endif
    ret

; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; ffe_dtime - AX = PIT counts from now to this image's sync - the next one, when its
; own has gone by - less FFE_DLMARG
; ([ffe_dlmarg]; 0: none, or over a tick). Clobbers DX
; -----------------------------------------------------------------------------
FFE_DLMARG  equ 4608            ; counts kept before the sync (the flip on a
                                ; card that takes it early, the wait's own
                                ; door; a unit of fd_write is charged 256
                                ; clocks and measures 86 to 218, which is the
                                ; rest of the margin)
ffe_dtime:
    call ffe_clk
    mov ax, [ffe_ppit]          ; counts since the last present (they run DOWN)
    sub ax, [ffe_pitl]
    mov dx, [ffe_subs]
    sbb dx, [ffe_psubs]
    jnz .none
    mov dx, [ffe_k + FFK_REFP]
    test byte [ffe_set], FFS_RATE2
    jnz .r1
    shl dx, 1
.r1:
    sub dx, [ffe_dlmarg]
    jbe .none
    sub dx, ax
    jbe .gone
    mov ax, dx
    ret
.gone:                          ; ITS SYNC HAS GONE BY: the image waits for the next,
    neg dx                      ; and that refresh is the displays' - it was spent in
    sub dx, [ffe_dlmarg]        ; the wait (FLIPPER-SPEC 87.1). Not within FFE_BAND of
    jb .none                    ; the rise: that one may yet be this image's
    mov ax, [ffe_k + FFK_REFP]
    sub ax, [ffe_dlmarg]
    sub dx, FFE_BAND
    jb .none
    sub ax, FFE_BAND
    sub ax, dx
    jbe .none
    ret
.none:
    xor ax, ax
    ret

FFE_OWNMIN  equ 900             ; PIT counts worth asking a table's page with
FFE_OWNWAIT equ 12               ; images without: then it is asked all the same...
; (...with FFE_OWNLEAST: ffabi.inc)

; -----------------------------------------------------------------------------
; ffe_dlate - THE DISPLAYS IN THE TIME THE FRAME HAS LEFT (FLIPPER-SPEC 55).
; After the image's work and the wheel, before the wait for its sync: what is
; left is read off the clock with nothing still to come before the sync, so
; no reserve is taken from it - where ffe_display's budget, reckoned before
; the compose, keeps back the 95th centile of everything after it and gives a
; frame of play less than one line of words. Here: lines that are owed are
; sent (three at most), then FFV_DLATE - the display shown, a line whole,
; where no ball's box is by it (ffe_dbox); then THE OTHER DISPLAY, which is how it is
; right when the view comes to it. A call is FFE_DLCHUNK units at most and
; the Shifts are sampled between calls (the wait would have: FLIPPER-SPEC 27).
; Nothing is owed and no row waits: two compares. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_dlate:
    mov byte [ffe_dlw], 0
    mov al, [ffe_hide]          ; (the last image's ball, for ffe_dbox: kept
    xchg al, [ffe_dch]          ; EVERY image - the box on the glass is the
    mov [ffe_dph], al           ; last image's, whether or not this pass had
    mov ax, [ffe_bcx]           ; anything to do in it)
    xchg ax, [ffe_dcx]
    mov [ffe_dpx], ax
    mov ax, [ffe_bcy]
    xchg ax, [ffe_dcy]
    mov [ffe_dpy], ax
    test byte [ffe_set], FFS_PATH
    jnz .r
    test byte [ffe_set], FFS_RATE2 ; (every refresh: the frame's second image
    jz .go                      ; alone - the first has the display's own look
    cmp byte [ffe_field], 0     ; and one refresh for all of it)
    je .r
.go:
    mov al, [ffe_dpend]
    or al, [ffe_dwait]
    jz .r
    cmp byte [ffe_dsig + 1], 6  ; A TABLE THAT DRAWS ITS OWN always has a look to
    jne .go1                    ; take (FLIPPER-SPEC 86): with no time for one,
    call ffe_dtime              ; out at once - this pass's own way in is what
    cmp ax, FFE_OWNMIN          ; made a frame that just fits a late one - but
    jae .go0                    ; one in FFE_OWNWAIT
    cmp byte [ffe_hot], 0       ; (not while a flipper is at work: 99)
    jne .r
    inc byte [ffe_dst]
    cmp byte [ffe_dst], FFE_OWNWAIT
    jb .r
.go0:
    mov byte [ffe_dst], 0
.go1:
    mov byte [ffe_dln], 3
    call ffe_dbox
.line:
    cmp byte [ffe_dpend], 0
    je .write
    cmp word [ffe_dsig], 0FFFFh ; (no text has been chosen yet: the launch)
    je .write
    call ffe_dtime
    cmp byte [ffe_dsig + 1], 6  ; (a table that draws its own knows what each
    je .own                     ; thing costs: FLIPPER-SPEC 86)
    cmp ax, FFE_DLINEC
    jb .write
    mov [ffe_dleft], ax         ; (ffe_dline1's; the frame's own figure stands
    mov byte [ffe_dlw], 1       ; for the host where no line is sent here)
    mov al, [ffe_dpend]
    push ax
    call ffe_dline1
    pop ax
    cmp al, [ffe_dpend]         ; (it asks more time than there is)
    je .write
    mov byte [ffe_dwait], 1     ; (what it drew waits)
    dec byte [ffe_dln]
    jnz .line
    jmp short .write
.own:
    cmp ax, FFE_OWNMIN
    jae .own1
    mov ax, FFE_OWNLEAST        ; (its turn, time or not: one thing's worth)
.own1:
    mov [ffe_dleft], ax
    call [ffth + FFTH_PAGEQ]    ; (which it is; asked twice of an image, the second
    mov [ffe_dsig], ax          ; finds no time gone by)
    call [ffth + FFTH_PAGE]
    mov [ffe_dpend], al
    mov byte [ffe_dwait], 1
.write:
    cmp byte [ffe_dwait], 0
    je .r
    call ffe_dtime
    mov cl, [ffe_dshift]
    shr ax, cl
    jz .r
    cmp ax, FFE_DLCHUNK
    jbe .w1
    mov ax, FFE_DLCHUNK
.w1:
    mov dl, [ffe_dby]           ; a ball's box by a display (ffe_dbox)
    xor dh, dh
    mov cx, [ffe_cam]           ; ...and the lines the view moves in it (a
    sub cx, [ffe_shown]         ; card that owes its rows to the glass pays
    jns .w2a                    ; them after the sync, with the view's - when
    neg cx                      ; no ball moves there is no ball's box to
.w2a:                           ; write there, and the view's rows may share)
    cmp byte [ffe_dheld], 0
    je .w2c
    xor cx, cx
.w2c:
    mov byte [ffe_dlw], 1
    FFE_VCALL FFV_DLATE         ; AL: 1 rows owed to the glass, 2 rows written,
    mov [ffe_dwait], ah         ; 4 of the display shown; AH = rows waiting
    test al, 2
    jz .w2b
    mov byte [ffe_dage], 0      ; (rows were written: nothing has waited)
.w2b:
    test al, 1
    jz .w3
    and byte [ffe_r], ~FFR_NONE ; (FFV_BALLW pays them, after the sync)
.w3:
    test al, 2                  ; nothing went: nothing fits, or the ball is
    jz .r                       ; by the display
    or ah, ah
    jz .r
    call ffe_ksamp
    jmp .write
.r:
    ret

; -----------------------------------------------------------------------------
; ffe_ahead - ROWS AHEAD (FLIPPER-SPEC 90): what the frame still has goes to the
; ring's rows beside the view, a call at a time, the Shifts sampled between them
; and in what is left after. Clobbers everything but DS
; -----------------------------------------------------------------------------
FFE_AHMARG  equ 2400            ; counts kept before the sync: a timer tick in it too
ffe_ahead:
    test byte [ffe_k + FFK_FLAGS], FFKF_PRE
    jnz .r
.l:
    mov ax, FFE_AHMARG
    xchg ax, [ffe_dlmarg]
    push ax
    call ffe_dtime
    pop word [ffe_dlmarg]
    or ax, ax
    jz .e
    mov cx, 4
    FFE_VCALL FFV_HALF
    jc .e
    or byte [ffe_dlw], 2
    call ffe_ksamp
    jmp short .l
.e:
    test byte [ffe_dlw], 2
    jz .r
    call ffe_wnow
    jc .r
    jmp ffe_kwait
.r:
    ret

; -----------------------------------------------------------------------------
; ffe_dbox - [ffe_dby] = 1 when A BALL'S BOX IS BY A DISPLAY in this image:
; the box this image composed - made from the picture before the late pass,
; and written after the sync - or the one on the glass, the last image's.
; A display's rows written under either would be written over with what was
; there before. The ball's place in this image and in the last, a frame's
; half and a margin round each (FFE_DBX world pixels: a blur frame is 20
; wide, its hot spot 8 to 12 in, and a box is whole addresses with one more
; for a shifted frame; a quarter of a display's lines and two - a blur frame
; is a third of them high), against each display's box (FFP_DISP: a byte is
; four world pixels, 32 of them a display; FFP_DLINES).
; Clobbers AX, BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
FFE_DBX     equ 18
ffe_dbox:
    mov byte [ffe_dby], 0
    mov bx, [ffe_l + FFL_DESC]
    mov di, [bx + FFP_DLINES]
    shr di, 1
    shr di, 1
    inc di
    inc di                      ; DI = the lines round a ball's centre
    cmp byte [ffe_dph], 0
    jne .now                    ; (none was drawn in the last image)
    mov ax, [ffe_dpx]
    mov dx, [ffe_dpy]
    call .one
    cmp byte [ffe_hf], 2        ; (shown halfway too: FLIPPER-SPEC 67)
    jb .now
    mov ax, [ffe_mx]
    mov dx, [ffe_my]
    call .one
.now:
    cmp byte [ffe_hide], 0
    jne .r
    mov ax, [ffe_bcx]
    mov dx, [ffe_bcy]
    ; (falls into .one)
.one:                           ; a ball at x AX, line DX
    xor si, si
.d:
    mov cx, [bx + si + FFP_DISP + 2] ; the display's first line
    sub cx, di
    cmp dx, cx
    jl .n                       ; (the ball is above it)
    add cx, di
    add cx, di
    add cx, [bx + FFP_DLINES]
    cmp dx, cx
    jge .n                      ; (below it)
    mov cx, [bx + si + FFP_DISP]
    shl cx, 1
    shl cx, 1                   ; its first world pixel
    sub cx, FFE_DBX
    cmp ax, cx
    jl .n
    add cx, 128 + 2 * FFE_DBX
    cmp ax, cx
    jge .n
    mov byte [ffe_dby], 1
.n:
    add si, 4
    cmp si, 8
    jb .d
.r:
    ret

; ffe_fmt - DX:AX in figures with commas, at the end of [ffe_num]: SI = the
; first, CX = how many (13 at most). Clobbers AX, BX, DX, DI
ffe_fmt:
    mov di, ffe_num + 13
    mov bx, 10
    xor cx, cx                  ; CL = digits since a comma, CH = characters
.d:
    push ax
    mov ax, dx
    xor dx, dx
    div bx                      ; the high word...
    mov si, ax
    pop ax
    div bx                      ; ...then the low: DX = the digit
    add dl, '0'
    mov [di], dl
    dec di
    inc ch
    mov dx, si
    mov si, ax
    or si, dx
    jz .done
    inc cl
    cmp cl, 3
    jb .d
    xor cl, cl
    mov byte [di], ','
    dec di
    inc ch
    jmp short .d
.done:
    lea si, [di + 1]
    mov cl, ch
    xor ch, ch
    ret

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
    mov word [ffe_kel], 0FFFFh  ; (ffe_kwait's: over a tick, no reckoning)
    jnz .yes
    mov [ffe_kel], ax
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
    mov al, [ffq + FFQ_STEPS]   ; a refresh late is half a frame's steps owed
    shr al, 1
    add al, [ffe_owe]
    cmp al, FFE_OWMAX
    jbe .owe
    mov al, FFE_OWMAX
.owe:
    mov [ffe_owe], al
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
; one sample a rise is under that on every card. The bound is FFE_VRLIM reads,
; 0.1 s on a 4.77 MHz machine - and under a refresh on a fast one, so there it is
; the clock's: a sample when they are up, and no giving up until a refresh has
; gone since the first of those. A wait that gives up counts in [ffe_tos].
; With [ffe_cliw] set, interrupts are shut at the rise (the caller's PUSHF
; holds what they were). The sample just after the rise is
; [ffe_vsubs]:[ffe_vpit]. Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
FFE_VRLATE  equ 40h             ; BH's, beside the XOR: no card's mask has the bit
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
.timeout:                       ; (the reads are up, not the time)
    test bh, FFE_VRLATE
    jnz .late
    or bh, FFE_VRLATE
    call .rs                    ; from when: the rise's own words, not yet its
.on:
    mov cx, FFE_VRLIM
    jmp short .spin
.late:
    call ffe_clk
    mov ax, [ffe_vpit]          ; the count runs DOWN
    sub ax, [ffe_pitl]
    mov cx, [ffe_subs]
    sbb cx, [ffe_vsubs]
    jnz .give
    cmp ax, [ffe_k + FFK_REFP]
    jb .on
.give:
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
; ffe_vrmid - THE WAIT FOR A HALF-REFRESH FRAME'S FIRST RISE (FLIPPER-SPEC 50).
; ffe_passed has just said that rise is still to come, by the clock - but the
; clock's base is the last present's sample, and a present's rise found LATE
; (an interrupt's handler across the retrace's start: the sample is taken
; when the handler returns, up to the retrace's length after the rise) puts
; the next rise that much before a refresh of the base. A frame whose work
; ended in that stretch - one with the ball at rest on the plunger ends there
; frame after frame on the VGA - was told "not passed" with the card already
; IN the retrace; ffe_vr waited that one out as "already begun" and took the
; NEXT rise for the first: a refresh lost with the frame nearly idle (waits
; of 69k and 60k clocks on the VGA, 94k and 93k on the Hercules, measured).
; So here a retrace that has ALREADY BEGUN IS the first rise - when at least
; half a refresh has gone since the present, so it cannot be the present's
; own on a machine that does a frame's work inside one. Else, ffe_vr.
; Registers and [ffe_cliw] as ffe_vr
; -----------------------------------------------------------------------------
ffe_vrmid:
    mov dx, [ffe_k + FFK_REFP]
    shr dx, 1
    cmp [ffe_kel], dx
    jb ffe_vr
; ffe_vrown - ...and A PRESENT'S, on a card that was given the start address before
; the wait: a retrace that has begun already began after that (ffe_vout), so it is
; the one that takes it. Waited out as another's, the view changed in it and the
; ball, the sprites and the palette a refresh later (640K: 1 to 3 images of 1,200,
; those whose work ended within 600 clocks of the rise). Clobbers as ffe_vr
ffe_vrown:
    mov dx, [ffe_k + FFK_VRPORT]
    mov bx, [ffe_k + FFK_VRBITS]
    mov cx, FFE_VRLIM
    mov ah, [ffe_k + FFK_VRHOLD]
.in:
    in al, dx
    xor al, bh
    test al, bl
    jz ffe_vr.spin              ; (displaying: the rise is still to come, and the next
                                ; one is it. NOT ffe_vr's top: a rise in the 130 clocks
                                ; from this read to that one's was "a retrace already
                                ; begun" there, waited out - the view alone changed at
                                ; it, for a refresh, and the frame was late: 87.2)
    dec ah
    jnz .in
    jmp ffe_vr.rose

; -----------------------------------------------------------------------------
; ffe_kwait - A WAIT'S FIRST PART, SPENT SAMPLING THE SHIFTS (FLIPPER-SPEC 27).
; AX = the counts since the last present AS THE CALLER LAST READ THEM
; (ffe_passed's own sample: this routine reads no clock before it knows there
; is time, because 365 clocks at the door of a wait that is nearly over is a
; missed retrace - every 1k clocks added to every frame was 0.1% more of them
; late, measured). The rise this wait is for is the next whole refresh after
; that; while the clock says it is more than FFE_KGUARD counts off, the spine
; reads the key map (ffe_ksamp; a round with the clock's sample is about 400
; counts). Inside the guard the spin is ffe_vr's own, tight and untouched.
; ffp_nfill's 1.7k clocks a round are under the guard three times over.
;
; THE GUARD IS WIDE ON PURPOSE: a round that runs into the blank - a timer
; tick's handler inside it - is waited out by ffe_vr as "a retrace already
; begun", a whole refresh lost. And the target never moves on: the first
; build's did, and sampled through the rise it was waiting for.
; Clobbers all but DS, ES
; -----------------------------------------------------------------------------
FFE_KGUARD  equ 3072            ; PIT counts (2.6 ms)
ffe_kwait:
    mov dx, [ffe_k + FFK_REFP]
    mov bx, dx
.m:
    cmp ax, dx
    jb .got
    add dx, bx
    jnc .m
.r:
    ret
.got:
    mov bx, dx                  ; BX = the rise this wait is for
    sub dx, ax
    cmp dx, 2 * FFE_KGUARD      ; (stale by the wheel and the flip: twice the
    jbe .r                      ; guard, or no round is begun)
.l:
    call ffe_ksamp
    push bx
    call ffp_nfill              ; (a place of the faces' normals a round, until all
    pop bx                      ; are there: FLIPPER-SPEC 37, 92.3)
    call ffe_wnow
    jc .r
    mov dx, bx
    sub dx, ax                  ; DX = counts to it
    jbe .r                      ; (at it, or past: no more)
    cmp dx, FFE_KGUARD
    ja .l
    ret

; ffe_nwait - AT EVERY REFRESH no wait samples the Shifts, and the one that does is
; where the faces' normals are made (92.3): they are made here, in what the image has
; left (FLIPPER-SPEC 101.6). All there: two compares. Clobbers all but DS, ES
ffe_nwait:
    mov ax, [ffp_nfi]
    cmp ax, [ffe_nfl2]
    jae .r
    call ffe_dtime
    or ax, ax
    jz .r
    call ffp_nfill
    jmp short ffe_nwait
.r:
    ret

; ffe_ksamp - the spine's key sampler (FFL_KCB): the Shifts held NOW are
; remembered for the next frame's keys. Keeps every register
ffe_ksamp:
    cmp word [ffe_l + FFL_KCB], 0
    je .r                       ; (real mode: int 09h has the presses, 100)
    push bx
    mov bx, [ffe_l + FFL_SDS]
    call far [ffe_l + FFL_KCB]
    pop bx
.r:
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
    cmp byte [ffn_on], 0        ; THE COUNT OR A NAME IS UP (95): over a game that has
    je .game                    ; ended every key is theirs
    cmp word [ffs_state], FFST_OVER
    jne .game
    jmp ffn_keys
.game:
    mov si, ffe_kmap            ; THE MAP AS IT WAS (most frames): no key went down
    mov di, ffe_kold            ; or came up, so there is no edge to find and the
    mov cx, 8                   ; model's input is the last one (FLIPPER-SPEC 92.4)
    repe cmpsw
    mov al, 0
    mov [ffe_ksame], al
    mov [ffa_down], al
    jne .again
    inc byte [ffe_ksame]
    ret
.again:
    xor bx, bx                  ; it is the last one's now; DX = keys that went down
    xor dx, dx                  ; and have no work of their own (ffattr.inc)
.e:
    mov ax, [ffe_kmap + bx]
    mov cx, ax
    xchg cx, [ffe_kold + bx]
    not cx
    and ax, cx
    and ax, [ffa_any + bx]
    or dx, ax
    inc bx
    inc bx
    cmp bl, 16
    jb .e
    or dl, dh
    mov [ffa_kt], dl
    xor ah, ah
    FFE_KEY KS_1, 1
    FFE_KEY KS_2, 2
    FFE_KEY KS_S, 4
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
    jz .k5
    cmp byte [ffe_l + FFL_EGA], 0 ; (an EGA has no fine scroll)
    jne .k5
    xor ah, FFS_FINE
.k5:
    test al, 16
    jz .k6
    xor ah, FFS_STILL
.k6:
    mov [ffe_set], ah
    mov cl, ah                  ; (a view between two rows is every refresh's with the
    not cl                      ; fine scroll, and no other setting's: FLIPPER-SPEC 101.4)
    test cl, FFS_RATE2 | FFS_FINE
    jz .kr
    mov bx, [ffe_l + FFL_DESC]
    mov cx, [bx + FFP_ROWL]
    neg cx
    and [ffe_cam], cx
.kr:
    test al, 16                 ; P: THE PAUSE (FLIPPER-SPEC 21). No step is
    jz .none                    ; taken while FFS_STILL stands, so the model's
    mov al, FFX_PAUSE           ; clock - and every clock read off it: the
    test ah, FFS_STILL          ; rules', the blink, a flash - stops with it
    jnz .pr                     ; and goes on without a lurch; the spine
    mov al, FFX_RESUME          ; silences the sound and wakes it
.pr:
    not byte [ffe_kold]         ; (the other keys' edges: the next frame's)
    ret
.none:
    test byte [ffe_kmap + (KS_ALT >> 3)], 1 << (KS_ALT & 7)
    jz .go                      ; Alt+Enter: back to the window
    test byte [ffe_kmap + (KS_ENTER >> 3)], 1 << (KS_ENTER & 7)
    jz .go
    mov al, FFX_WINDOW
    ret
.go:
    call ffa_keys               ; PRESS ANY KEY (ffattr.inc): attract, a game over
    jc .new
    xor ah, ah                  ; the sound's keys are the spine's to act on
    FFE_KEY KS_N, 1
    FFE_KEY KS_U, 2
    FFE_KEY KS_L, 4
    FFE_KEY KS_R, 8
    FFE_KEY KS_ENTER, 8
    mov al, ah
    xchg ah, [ffe_kprev2]
    not ah
    and al, ah
    jz .r
    test al, 8                  ; R (the page's key) or Enter, the game over: A
    jz .k8                      ; NEW GAME. Nothing is loaded again: the model
    cmp byte [ffe_attr], 0      ; (ATTRACT: its keys are ffa_keys's, and the
    jne .k8n                    ; game begins when the view is at the plunger)
    cmp word [ffs_state], FFST_OVER ; is reset where it stands, and the spine
    jne .k8n                    ; starts the table's song from its top
.new:
    call ffe_newgame
    mov byte [ffe_mwl], 0FFh
    mov al, FFX_NEW
    ret
.k8n:
    and al, ~8
    jz .r
.k8:
    test al, 4
    jz .snd
    mov al, 0FEh                ; L: the display's lines (every one, every
    FFE_VCALL FFV_DCLIP         ; other, ...)
    xor al, al
    ret
.snd:
    mov byte [ffe_mwl], 0FFh    ; (the spine starts the music afresh: the song
    not byte [ffe_kold + 15]    ; wanted is said again. This map had no step: the
    test al, 1                  ; next frame looks at it anew, for the flippers)
    mov al, FFX_SND
    jnz .r
    mov al, FFX_MUS
.r:
    ret

; ffe_newgame - the model as a launch leaves it (Sim.reset: ball 1 is served
; on its first step), and what the engine keeps about the game that is over
; forgotten. Clobbers AX, CX, DI, ES
ffe_newgame:
    mov byte [ffa_pmask], 0FFh  ; (what is held now is nobody's: ffa_input, off a
    not byte [ffe_kold + 15]    ; map that is looked at anew: attract kept no input)
    call ffp_reset
    ; A NEW CLOCK (FLIPPER-SPEC 42): the model's steps start at 0 again, and
    ; whatever is kept as "until step N" of the old clock would stand for
    ; thousands of steps - a lamp's flash ([ffe_fl]: a bumper's lamp lit, a
    ; stand-up's dark, until next struck), the event's own song ([ffe_cend]).
    ; So: every flash off, every struck prop's count spent (its pose comes
    ; home in the walk below), the message, the clip showing and the one
    ; waiting forgotten - and the walk made full, so every sprite's pose is
    ; judged against the reset state (on the CGA and the Hercules the
    ; picture still holds the old game's). The blink finds its own way
    ; (ffe_props: "far behind"), and the wheel's queue ages in images
    push ds
    pop es
    xor ax, ax
    mov [ffn_on], al            ; (95: this game's score is to be looked at)
    mov [ffn_done], ax
    mov [ffn_pg], al
    mov [ffe_msgt], ax
    mov [ffe_rot], ax
    dec ax
    mov [ffe_csong], al
    mov [ffe_msg], al
    mov [ffe_clipq], al
    mov [ffe_clipwant], al
    mov byte [ffe_pdirty], 1
    cmp [ffe_clip], al          ; (the display's clip goes at the next image:
    je .r                       ; ffe_display, with no ball moving, would keep
    mov [ffe_clip], al          ; it - so it is stopped here)
    mov word [ffe_clipk], 0
    FFE_VCALL FFV_DCLIP
    call ffe_dowe              
.r:
    jmp [ffth + FFTH_NEWGAME]

; ffe_ownfx - one of THE ENGINE'S OWN effects (FFC_SFX's FFSO_* pairs: sfx.map's
; rows with no event number) asked of the frame, by the frame's rule: the
; highest priority, the later of two equal. BX = 2 x FFSO_*. Clobbers BX, DX
ffe_ownfx:
    add bx, [ffe_l + FFL_SFX]
    push bx
    mov dx, [ffth + FFTH_EVLAST] ; (its own follow the table's events)
    inc dx
    shl dx, 1
    add bx, dx
    mov dx, [bx]
    pop bx
    cmp dl, 0FFh
    je .r
    cmp dh, [ffe_sfx + 1]
    jb .r
    mov [ffe_sfx], dx
.r:
    ret

; ffe_flipfx - THE FLIPPERS' THUNK IS THE KEY (sfx.map: the model's FFEV_FLIP is
; the ball struck - many a second in a cradle - and is silent). AL = the
; frame's input, AH = the bits that changed since the last image's: a key down
; is its side's thunk - and the top lanes' turn, when a lane is lit to turn -
; and a key up the flipper's fall. A tilted table's flippers are dead, and so
; is a game that is over. Clobbers AH, BX, DX
ffe_flipfx:
    cmp word [ffs_tilted], 0
    jne .r
    cmp word [ffs_state], FFST_OVER
    je .r
    and ah, al                  ; AH = went down
    mov bx, 2 * FFSO_FLIPDN
    test ah, FFI_LEFT | FFI_RIGHT
    jz .fx
    mov bx, 2 * FFSO_FLIPL
    test ah, FFI_LEFT
    jnz .dn
    mov bx, 2 * FFSO_FLIPR
.dn:
    jmp [ffth + FFTH_FLIPDN]      ; (a table may have more to say of it)
.fx:
    jmp ffe_ownfx
.r:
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

; -----------------------------------------------------------------------------
; ffe_path - one image's travel: 0, 1 or 2 half steps along the segment
; (FLIPPER-SPEC 8.2, 8.3), the pole turned to match (ffe_turn), and the
; frame chosen (ffe_pick). Clobbers everything but DS, ES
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
    mov ax, [ffe_x + 1]
    mov [ffe_ox], ax
    mov ax, [ffe_y + 1]
    mov [ffe_oy], ax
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
    mov ax, [ffe_x + 1]         ; the pole turns with the travel
    sub ax, [ffe_ox]
    mov dx, [ffe_y + 1]
    sub dx, [ffe_oy]
    call ffe_turn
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
    mov bl, [ffe_bdir]
    mov bh, bl
    shl bl, 1
    add bl, bh                  ; direction x 3
    add al, bl
    xor ah, ah
    add ax, FFB_BLUR0
    mov [ffe_bfr], ax
    ret
.roll:
    mov al, [ffe_py + 1]        ; the pole map's cell: (y + 1) x 16, 0..31, a row
    call .cell                  ; of 32, and (x + 1) x 16
    and al, 0FCh
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov bx, ax
    mov al, [ffe_px + 1]
    call .cell
    shr al, 1
    shr al, 1
    or bl, al
    test byte [ffe_pz + 1], 80h
    jz .top
    add bh, 1024 >> 8
.top:
    add bx, [ffe_l + FFL_POLE]
    mov al, [bx]
    xor ah, ah
    mov [ffe_bfr], ax
    ret
.cell:                          ; AL = a 1.14 component's high byte -> 0..127 (the
    add al, 40h                 ; pole is within 3% of length 1: a little over)
    jns .c1
    cmp al, 0C0h
    mov al, 0
    jae .c1
    mov al, 7Fh
.c1:
    ret

; -----------------------------------------------------------------------------
; ffe_turn - THE POLE TURNED by one image's travel, AX, DX in whole square units
; (FLIPPER-SPEC 92.2), and [ffe_spd], its length by the model's measure (the greater
; + 3/8 of the lesser), 60 at most (a cut: a serve, a wormhole). At a speed that
; shows a blur frame the pole is on no glass and stays, and the blur's direction is
; found instead ([ffe_bdir]); a long image does neither. Clobbers all but DS, ES
;
; The turn is by travel / 8 about the axis across the travel. As THREE SHEARS -
; xy += z v/16, z -= xy.v/8, xy += z v/16 - it needs no direction, no sine and no
; 16-bit multiply: six 8-bit ones, on the pole's high bytes. A shear turns a little
; more than it should and a long one a lot, so a travel over 5 is made in halves.
; Held to an exact rotation: 0.7 of a degree out at the most in the mean to a travel
; of 5, 2.4 at 12; the ball's 128 frames stand some 18 degrees apart
; -----------------------------------------------------------------------------
ffe_turn:
    mov si, ax                  ; SI, DI = the travel
    mov di, dx
    or ax, ax                   ; (ffp_limit.m has SIZES, the greater in AX, and
    jns .ax                     ; answers in BX)
    neg ax
.ax:
    or dx, dx
    jns .ay
    neg dx
.ay:
    cmp ax, dx
    jae .m
    xchg ax, dx
.m:
    call ffp_limit.m
    mov al, 60
    cmp bx, 60
    ja .sp
    mov al, bl
.sp:
    mov [ffe_spd], al
    cmp byte [ffe_long], 0
    jne .r
    cmp al, FFB_OFF             ; (a blur frame, as ffe_pick will have it)
    jb .turn
    cmp al, FFB_ON
    jae .dir
    cmp byte [ffe_blur], 0
    je .turn
.dir:
    mov ax, si
    mov dx, di
    call ffp_dir64
    add al, 4                   ; (the nearest of the 8 blur directions)
    shr al, 1
    shr al, 1
    shr al, 1
    and al, 7
    mov [ffe_bdir], al
.r:
    ret
.turn:
    mov bx, si                  ; BL, BH = v x 16, or its half (v is 15 at most)
    mov dx, di
    mov bh, dl
    shl bl, 1
    shl bl, 1
    shl bl, 1
    shl bh, 1
    shl bh, 1
    shl bh, 1
    cmp al, 6
    jae .two
    shl bl, 1
    shl bh, 1
    call .shear
    inc byte [ffe_norm]         ; (back to length 1 every eighth of these, and
    test byte [ffe_norm], 7     ; after each of the long ones)
    jnz .r
    jmp short .unit
.two:
    call .shear
    call .shear
.unit:
    mov si, 80h                 ; one Newton step: p += p (1 - |p|^2) / 2, the high
    mov ax, [ffe_px]            ; bytes' squares being 1.12 and the products 1.14
    add ax, si                  ; as they stand
    mov bl, ah
    mov al, ah
    imul al
    mov cx, ax
    mov ax, [ffe_py]
    add ax, si
    mov bh, ah
    mov al, ah
    imul al
    add cx, ax
    mov ax, [ffe_pz]
    add ax, si
    mov dl, ah
    mov al, ah
    imul al
    add ax, cx
    neg ax
    add ax, 1000h
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov cl, ah
    mov al, cl
    imul bl
    add [ffe_px], ax
    mov al, cl
    imul bh
    add [ffe_py], ax
    mov al, cl
    imul dl
    add [ffe_pz], ax
    ret
.shear:
    call .half
    mov ax, [ffe_px]
    add ax, 80h
    mov al, ah
    imul bl
    mov cx, ax
    mov ax, [ffe_py]
    add ax, 80h
    mov al, ah
    imul bh
    add ax, cx
    shl ax, 1
    sub [ffe_pz], ax
.half:
    mov ax, [ffe_pz]
    add ax, 80h
    mov cl, ah
    mov al, ah
    imul bl
    add [ffe_px], ax
    mov al, cl
    imul bh
    add [ffe_py], ax
    ret

; =============================================================================
; THE REAL BALL (FLIPPER-SPEC 12)
; =============================================================================
; ffe_input - AL = the model's input byte (FFI_*) off the key map: Left Shift
; or Z the left flipper; Right Shift, slash or M the right ones; Space or Down
; the plunger; the arrows nudge. The map skips E0 prefixes (SPEC.md 9.7.3), so
; an enhanced keyboard's grey arrows are the keypad's, and its FAKE shifts
; (E0 2A around a grey arrow with Num Lock on) are not seen at all.
%macro FFE_IN 2
    test byte [ffe_kmap + ((%1) >> 3)], 1 << ((%1) & 7)
    jz %%up
    or al, %2
%%up:
%endmacro
ffe_input:
    mov al, [ffe_kin]
    cmp byte [ffe_ksame], 0
    jne .same
    xor al, al
    FFE_IN KS_Z, FFI_LEFT
    FFE_IN KS_SLASH, FFI_RIGHT
    FFE_IN KS_M, FFI_RIGHT
    FFE_IN KS_SPACE, FFI_PLUNGE
    FFE_IN KS_DOWN, FFI_PLUNGE
    FFE_IN KS_LEFT, FFI_NL
    FFE_IN KS_RIGHT, FFI_NR
    FFE_IN KS_UP, FFI_NU
    test byte [ffe_opt], FFYO_KEYS2
    jz .set1                    ; THE OTHER SET (95.5): what the flipper keys and the
    mov ah, al                  ; left and right arrows say, exchanged; and the Shifts
    and al, FFI_PLUNGE | FFI_NU ; flip in both
    mov dl, ah
    mov cl, 3
    shr dl, cl
    and dl, FFI_LEFT | FFI_RIGHT
    or al, dl
    and ah, FFI_LEFT | FFI_RIGHT
    shl ah, cl
    or al, ah
.set1:
    FFE_IN KS_LSHIFT, FFI_LEFT
    FFE_IN KS_RSHIFT, FFI_RIGHT
    mov [ffe_kin], al
.same:
    jmp ffa_input               ; ATTRACT (ffattr.inc): the key that started
                                ; the game is nobody's until it has come up

; -----------------------------------------------------------------------------
; ffe_play - one image of the real game: the model's steps for it (a whole
; number, locked to the refresh: FFQ_STEPS a frame, half of them an image when
; the ball is drawn every refresh), then the ball as the glass wants it - its
; place, its pole turned by what it travelled, its frame, and whether it is
; hidden (held in the hole or a wormhole, drained). Clobbers all but DS, ES
; -----------------------------------------------------------------------------
FFE_SMIN    equ 2               ; steps an image has whatever they take: it moves
FFE_OWMAX   equ 8               ; ...and those it may owe: the rest is lost, as it was
FFE_OWIMG   equ 3               ; ...of which the next one pays this many
FFE_HOTN    equ 8               ; images after a strike that have nothing in them to spare
FFE_SMARG   equ 2400            ; PIT counts before the present an image is to be ready
ffe_play:
    mov ax, [ffs_x + 1]         ; where the ball was: whole square units
    mov [ffe_ox], ax
    mov ax, [ffs_y + 1]
    mov [ffe_oy], ax
    call ffe_input
%ifdef FF_TEST
    cmp byte [ffe_tgo], 3       ; the test build's REPLAY: this image's input
    jne .keys                   ; byte from the host's script
    mov bx, [ffe_ti]
    mov al, [ffe_tin + bx]
.keys:
    push ax
    mov ah, al                  ; (the key test's count: each flipper's
    xchg ah, [ffe_tprev]        ; presses, as the model is handed them)
    not ah
    and ah, al
    test ah, FFI_LEFT
    jz .tk1
    inc word [ffe_tfl]
.tk1:
    test ah, FFI_RIGHT
    jz .tk2
    inc word [ffe_tfl + 2]
.tk2:
    pop ax
%endif
    mov ah, al                  ; (the flippers' thunk: a key that went down or
    xchg ah, [ffe_in]           ; came up since the last image's input)
    xor ah, al
    test ah, FFI_LEFT | FFI_RIGHT
    jz .nofx
    call ffe_flipfx
.nofx:
%ifdef FF_TEST
    cmp byte [ffe_tjk], 0       ; (the host moved the ball: ffe_tmoved)
    je .notjk
    call ffe_tmoved
.notjk:
%endif
    mov cx, [ffq + FFQ_STEPS]
    test byte [ffe_set], FFS_RATE2
    jz .n
    shr cx, 1
    jnc .n
    add cl, [ffe_field]         ; (an odd one is the frame's second image's)
.n:
    ; THE STEPS ARE TIME'S (FLIPPER-SPEC 99): a ball struck costs 14k clocks a step,
    ; and four of them made the image that shows the strike a refresh late - the game
    ; slow just as the player times it. So the steps that do not fit wait, FFE_OWMAX at
    ; most, for the next image, whose steps are cheap; and an image that was late all
    ; the same is made up for (ffe_period). A step is a step: the model's are the
    ; same ones, only how many an image takes is not
    xor al, al
    test byte [ffe_set], FFS_STILL
    jz .go
    mov [ffe_owe], al
    jmp .place
.go:
    mov al, [ffe_owe]           ; (FFE_OWIMG of them an image: more is seen as a jump)
    cmp al, FFE_OWIMG
    jbe .ow
    mov al, FFE_OWIMG
.ow:
%ifdef FF_TEST
    cmp byte [ffe_tgo], 3       ; (a replay's images have the steps they had)
    je .fixed
%endif
    add cl, al
    sub [ffe_owe], al
    mov [ffe_ex], al
.fixed:
    mov ax, [ffe_k + FFK_REFP]
    test byte [ffe_set], FFS_RATE2
    jnz .sl
    shl ax, 1
.sl:
    sub ax, FFE_SMARG
    mov [ffe_slim], ax
    mov byte [ffe_sn], 0
    mov word [ffe_nk], 0
    cmp byte [ffe_hot], 0
    je .s
    dec byte [ffe_hot]
.s:
    cmp byte [ffe_sn], 1        ; from the second step on the clock is read, and what
    jb .take                    ; one takes; from the third a step has to fit
    push cx
    call ffe_wnow               ; AX = now, CX = what a step takes
    mov cx, ax
    xchg ax, [ffe_st]
    pushf
    neg ax
    add ax, cx
    xchg ax, cx
    popf
    jc .full
    mov bx, [ffe_nk]            ; (what is still to come after them: ffe_need)
    add ax, [ffe_need + bx]
    jc .full
    add ax, cx
    jc .full
    cmp ax, [ffe_slim]
    jbe .fits
.full:
    pop cx
    cmp byte [ffe_sn], FFE_SMIN
    jb .take
    cmp byte [ffe_nk], 0        ; (its own wait only when a flipper is struck: any
    jne .defer                  ; other is cheap, and an image late is made up for
    cmp cl, [ffe_ex]            ; where one that is slow is not)
    ja .take
.defer:
%ifdef FF_TEST
    cmp byte [ffe_tgo], 3
    je .take
%endif
    add cl, [ffe_owe]
    cmp cl, FFE_OWMAX
    jbe .owe
    mov cl, FFE_OWMAX
.owe:
    mov [ffe_owe], cl
    jmp short .place
.fits:
    pop cx
.take:
    inc byte [ffe_sn]
    push cx
    mov al, [ffe_in]
..@ffe_t_phys0:
    call [ffth + FFTH_STEP]
..@ffe_t_phys1:
    cmp word [ffs_nev], 0       ; (events: what they sound like, for the
    je .quiet                   ; frame to hand on)
    cmp byte [ffs_ev + 1], FFEV_FLIP
    jne .ev
    mov word [ffe_nk], 2        ; A FLIPPER STRUCK: an image of the dear kind, and the
    mov byte [ffe_hot], FFE_HOTN ; next few are to have nothing in them that can wait
    cmp word [ffs_nev], 2
    jne .ev
    mov ax, [ffs_ev]            ; (it is silent on either table and says nothing: the
    call [ffth + FFTH_EVENT]    ; ball's flare is all it does)
    jmp short .quiet
.ev:
    call ffe_sfxev
.quiet:
    pop cx
    test cl, 1                  ; (the last image's second half, when the beam
    jz .nsec                    ; allows: a look every second step - 67)
    push cx
    call ffe_sec
    pop cx
.nsec:
    dec cx
    jz .place
    jmp .s
.place:
    ; A LONG IMAGE (FLIPPER-SPEC 24): its steps ended more than a refresh
    ; after the last present (half a refresh, with an image a refresh) -
    ; three or four strikes. What can wait an image waits: the pole's turn
    ; (ffe_turn: that image's is not made up), the palette's cycles (FFE_FRAME), the props' walk, the
    ; display's words.
    ; NOT FOR EVER (FLIPPER-SPEC 54): after FFE_LMAX images running that
    ; were called long, the next is not, whatever its steps took. A ball
    ; cradled on a raised flipper strikes every step - every image is long
    ; for as long as it is held - and everything that "waited an image"
    ; stood: the lamps, the display's words. (What is on a CLOCK does not
    ; wait even that: the palette's cycles are the video module's to bring
    ; up to time, and the blink is ffe_props's own look.)
    mov byte [ffe_long], 0
    call ffe_wnow               ; AX = counts since the last present
    mov [ffe_sat], ax
    jc .lng
    mov dx, [ffe_k + FFK_REFP]
    test byte [ffe_set], FFS_RATE2
    jz .l1
    shr dx, 1
.l1:
    cmp byte [ffe_hot], 0       ; (three quarters of it with a flipper at work)
    je .l2
    mov cx, dx
    shr cx, 1
    shr cx, 1
    sub dx, cx
.l2:
    cmp ax, dx
    jbe .nl
.lng:
    inc byte [ffe_lrun]
    cmp byte [ffe_lrun], FFE_LMAX
    ja .nl
    inc byte [ffe_long]
    jmp short .nk
.nl:
    mov byte [ffe_lrun], 0
    call ffe_ksamp              ; (an image that is not long: the Shifts are
.nk:                            ; sampled here, 1.3k clocks - FLIPPER-SPEC 27)
    call [ffth + FFTH_WHERE]      ; -> [ffe_hide], SI = the place
.pl:
    push es
    push ds
    pop es
    mov di, ffe_x
    movsw
    movsw
    movsw
    movsw
    pop es
    call ffe_place
    ; --- the pole: turned by this image's travel -------------------------------
    mov ax, [ffs_x + 1]
    sub ax, [ffe_ox]            ; AX, DX = the travel, whole units
    mov dx, [ffs_y + 1]
    sub dx, [ffe_oy]
    mov bx, ax
    or bx, dx
    jz .still
    cmp byte [ffe_hide], 0
    jne .still
    call ffe_turn
    jmp ffe_pick
.still:
    mov byte [ffe_spd], 0
    jmp ffe_pick

%ifdef FF_TEST
; -----------------------------------------------------------------------------
; ffe_tbatch - THE TEST BUILD ALONE (tests/flipper/ffe2.py): [ffe_tn] steps of
; the model from the input bytes the host wrote at ffe_tin, the model's
; snapshot after each step logged at ffe_tlog (FFE_TSNAP bytes a step). The
; host stops at ..@ffe_t_tbatch, reads the log and writes the next inputs.
; [ffe_tgo] = 2 starts a new game first
; -----------------------------------------------------------------------------
ffe_tbatch:
    cmp byte [ffe_tgo], 2
    jne .go
    call ffp_reset
    mov byte [ffe_tgo], 1
.go:
    mov si, ffe_tin
    mov di, ffe_tlog
    mov cx, [ffe_tn]
    jcxz .done
.s:
    push cx
    push si
    push di
    mov al, [si]
    call [ffth + FFTH_STEP]
    pop di
    pop si
    push si
    push ds
    pop es
    mov bx, [ffe_tlist]         ; (what the host compares: the table's list of
.w:                             ; places and bytes, FFE_TSNAP of them in all)
    mov si, [bx]
    mov cx, [bx + 2]
    jcxz .wd
    rep movsb
    add bx, 4
    jmp short .w
.wd:
    pop si
    inc si
    pop cx
    loop .s
.done:
    mov byte [ffe_tgo], 4       ; hold until the host has written more
..@ffe_t_tbatch:
    ret
%endif

%ifdef FF_TEST
; ffe_tmoved - THE TEST BUILD ALONE (tests/flipper/ffe7.py): the host has
; written the ball's place and speed - at the hole's mouth, over the drain -
; and says so in [ffe_tjk]. What the physics remembers of where the ball was
; is forgotten, as a serve forgets it, so the next step finds the ball there
; and takes the rules' own path from it. The shipped engine has none of this
ffe_tmoved:
    mov byte [ffe_tjk], 0
    mov word [ffp_rkey], 0FFFEh
    xor ax, ax
    mov [ffs_reg], ax
    mov bl, [ffp_rcl]
    mov [ffp_rc], bl
    mov [ffs_fside], ax
    mov [ffs_fside + 2], ax
    mov [ffs_fside + 4], ax
    mov [ffs_fside + 6], ax
    ret
%endif

%ifdef FF_TEST
; ffe_tlogcam - a replayed image's camera, logged: FFE_TCAM bytes - the top
; line, the line the rule was given, the ball's speed (1/256 line an image),
; flags (1 a ball in play, 2 a clip's line; 80h the ball going up) and the
; clip's line. tests/flipper/ffcam.py is given the same and must answer the
; same top line. At the script's end the game holds ([ffe_tgo] = 4) until the
; host has read the log and written the next inputs
FFE_TCAM    equ 10
ffe_tlogcam:
    mov ax, FFE_TCAM
    mul word [ffe_ti]
    mov bx, ax
    mov ax, [ffe_cam]
    mov [ffe_tlog + bx], ax
    mov ax, [ffe_bmy]
    mov [ffe_tlog + bx + 2], ax
    push bx                     ; (the speed the rule goes by, worked out here: the
    mov ax, [ffe_tvy]           ; camera does not when it has no need of it)
    mov dl, ah
    or ax, ax
    jns .v
    neg ax
.v:
    push dx
    mov cx, [ffq + FFQ_STEPS]
    test byte [ffe_set], FFS_RATE2
    jz .v1
    shr cx, 1
.v1:
    mul cx
    mov cx, ax
    mov bx, [ffe_l + FFL_DESC]
    mul word [bx + FFP_YK]
    cmp word [bx + FFP_YK + 2], 0
    je .v2
    add dx, cx
.v2:
    mov ax, dx
    pop dx
    pop bx
    mov [ffe_tlog + bx + 4], ax
    mov al, dl
    and al, 80h
    or al, [ffe_tcf]
    mov [ffe_tlog + bx + 6], al
    mov ax, [ffe_tct]
    mov [ffe_tlog + bx + 8], ax
    mov bx, [ffe_ti]
    inc bx
    cmp bx, [ffe_tn]
    jb .more
    xor bx, bx
    mov [ffe_ti], bx
    mov byte [ffe_tgo], 4       ; hold until the host has written more
..@ffe_t_treplay:
    ret
.more:
    mov [ffe_ti], bx
    ret
%endif

%include "ffphys.inc"

; ffe_yline - AX = a y in whole square units: AX = its card line (the card's
; 16.16 factor, FFP_YK: ffe_place's arithmetic). BX = the card's FFC_DESC.
; Clobbers CX, DX
ffe_yline:
    mov cx, ax
    mul word [bx + FFP_YK]
    mov ax, cx
    mov cx, dx
    cmp word [bx + FFP_YK + 2], 0
    je .set
    add cx, ax
.set:
    mov ax, cx
    ret

; ffe_camno - [ffe_camh] of a table that has nothing to say (FLIPPER-SPEC 114.4). One
; that has puts its own there in FFTH_INIT: in no state but FFST_PLAY, DI = the ball's
; line -> CF = 1, a ball that moves by itself, AX its speed as ffs_vy has it; or CF = 0,
; none does, and DI = the line the view is to have in its zone. Keeps BX, SI
ffe_camno:
    clc
    ret

; ffe_zone - DI = a line, BX = the card's FFC_DESC, SI = the speeds in force
; (FFPC_*): AX = the line the view
; goes to for it by the camera's rule 3 - the nearest that has DI in the zone,
; brought to a whole row (FFPC_ROW) and kept inside top..bottom; the view's own line
; when DI is in the zone already. (ffe_camera's, and attract's leave for the
; plunger: ffattr.inc.) Clobbers CX
ffe_zone:
    mov ax, di
    sub ax, [ffe_cam]           ; AX = where the line is in the view
    mov cx, [si + FFPC_ROW]
    dec cx
    cmp ax, [bx + FFP_ZT]
    jge .h1
    mov ax, di                  ; above the zone: line - ZT, down to a row
    sub ax, [bx + FFP_ZT]
    jmp short .h2
.h1:
    cmp ax, [bx + FFP_ZB]
    jg .h1a
    mov ax, [ffe_cam]           ; in the zone: the view stands
    ret
.h1a:
    mov ax, di                  ; below it: line - ZB, up to a row
    sub ax, [bx + FFP_ZB]
    add ax, cx
.h2:
    not cx
    and ax, cx
    cmp ax, [bx + FFP_TOP]
    jge .h3
    mov ax, [bx + FFP_TOP]
.h3:
    cmp ax, [bx + FFP_MAXLINE]
    jle .r
    mov ax, [bx + FFP_MAXLINE]
.r:
    ret

; =============================================================================
; THE CAMERA: the owner's DEAD ZONE (sim/CAMERA.md, which is sim/ffui.js
; moveCamera in its mode 1 and moveCameraTo, PORTED LINE FOR LINE; FLIPPER-SPEC
; 49). The view stands while the ball is in the zone - the middle half of the
; view - and moves, in whole scroll rows at one of four speeds, when it is
; not. No framings to rest on, no goal, no look-ahead. Every length is a card
; line and every constant the table's (FFC_DESC at BX; this ball rate's
; speeds, FFPC_*, at SI: tools/fftable.py card_desc says what each card's are
; and why). Once an image, the rule's steps in the rule's order:
;   1  a clip's camera first (ffe_cliptgt): the view goes to its line by THE
;      MOVE and nothing else here runs
;   2  [ffe_bcy] is the ball's line - or, for a ball HELD, the line it will
;      next appear on (ffe_play)
;   3  no ball in play: the nearest line that puts that line in the zone,
;      brought to a whole row and kept inside top..bottom, by THE MOVE - the
;      card's top speed that way, the last step whatever is left, and none
;      against the camera's last move inside TURN images
;   4  a ball in play, in the zone: nothing
;   5  outside it by d: nothing if |d| is under the first speed; else the
;      largest speed that is not over the ball's own (its speed in whole
;      lines, rounded up, kept to the four) - one faster if the ball is
;      faster than that, so the zone catches it - and then the next slower
;      until it is not past the zone's edge
;   6  at the screen's edge (NEAR): the fourth speed toward the ball
;   7  a ball faster than FAST within EDGE of the edge it heads for: the top
;      speed that way (the CHASE)
;   8  a step against the camera's last move inside TURN images is dropped -
;      unless 6 or 7 made it and the ball goes that way faster than TV
;   9  kept inside top..bottom; a ball more than CUT lines outside the view
;      was MOVED, not rolled, and the view is centred on it
; and one thing the rule has not, which is the ring's (FLIPPER-SPEC 7): an
; upward step past the slack, with the ball near the new view's top, is the
; slack's (FFP_SLACK, FFP_TOPG).
; THE BALL'S SPEED is the model's own, as the page reads it: |vy| x the
; image's steps x the card's lines a unit (FFP_YK), in 1/256 line an image;
; on the scripted path, which has no model, the lines it moved this image.
; In [ffe_bcy] the line; out [ffe_cam], the next image's top line. Clobbers
; everything but DS, ES
; =============================================================================
ffe_camera:
    mov bx, [ffe_l + FFL_DESC]
    lea si, [bx + FFP_CAM1]
    test byte [ffe_set], FFS_RATE2
    jz .r1
    lea si, [bx + FFP_CAM2]
    test byte [ffe_set], FFS_FINE ; (...and with the fine scroll by lines, not rows:
    jz .r1                      ; FLIPPER-SPEC 101.4)
    lea si, [bx + FFP_CAM3]
.r1:
    cmp word [ffe_since], 0FFFFh ; images since the camera last moved
    je .s1
    inc word [ffe_since]
.s1:
    mov di, [ffe_bcy]           ; DI = the line (step 2)
%ifdef FF_TEST
    mov word [ffe_tcf], 0       ; (the test build's log: what the rule was
    mov ax, [ffe_cam]           ; given, for tests/flipper/ffcam.py - and
    mov [ffe_goal], ax          ; where the view is going, for ffe7.py)
%endif
    ; --- 1: a clip's camera. One compare an image when no clip shows - or is
    ; about to: one asked for by this image's steps is started by
    ; ffe_display, after this, and the page's camera already goes by it
    cmp word [ffe_clipq], 0FFFFh
    je .noclip
    push si
    call ffe_cliptgt                ; CF = 1: the ordinary camera
    pop si
    jc .noclip
%ifdef FF_TEST
    or byte [ffe_tcf], 2
    mov [ffe_tct], ax
%endif
    jmp .moveto
.noclip:
    test byte [ffe_set], FFS_PATH ; (the scripted path is a ball in play)
    jnz .vpath
    cmp word [ffs_state], FFST_PLAY
    je .vplay
    call [ffe_camh]             ; (A TABLE'S OWN WORD for a ball that is not loose:
    jc .vgame1                  ; it moves, at AX; or DI, the line to look for)
    ; --- 3: no ball in play ----------------------------------------------------
    call ffe_zone               ; (in the zone: the view's own line - no move)
    ; --- THE MOVE to line AX (the page's moveCameraTo) -------------------------
.moveto:
%ifdef FF_TEST
    mov [ffe_goal], ax
%endif
    mov cx, ax
    sub cx, [ffe_cam]
    jnz .m0
    jmp .ret
.m0:
    mov dl, 1
    mov ax, [si + FFPC_DN]
    jns .m1
    neg cx
    mov dl, 0FFh
    mov ax, [si + FFPC_UP]
.m1:                            ; CX = how far, DL = which way, AX = the speed
    mov dh, [ffe_cdir]
    or dh, dh
    jz .m2
    cmp dh, dl
    je .m2
    mov bp, [ffe_since]         ; against its last move, inside TURN: wait
    cmp bp, [si + FFPC_TURN]
    jae .m2
    jmp .ret
.m2:
    cmp ax, cx
    jbe .m3
    mov ax, cx                  ; (the last step: whatever is left)
.m3:
    or dl, dl
    jns .m4
    neg ax
.m4:
    add [ffe_cam], ax
    mov [ffe_cdir], dl
    mov word [ffe_since], 0
    jmp .ret
    ; --- the ball's speed: AX = its size, 1/256 line an image; DL's top bit
    ; set = going up ------------------------------------------------------------
.vpath:
    mov ax, di                  ; (the lines it moved this image)
    xchg ax, [ffe_prevl]
    sub ax, di
    neg ax
    mov dl, ah
    or ax, ax
    jns .vp1
    neg ax
.vp1:
    cmp ax, 127
    jbe .vp2
    mov ax, 127
.vp2:
    mov ah, al
    xor al, al
    jmp short .vhave
.vplay:
    cmp byte [ffe_camst], 0     ; (A TABLE'S WORD for one that comes into the view from
    je .vgame                   ; above: the view waits for it to be in the zone)
    mov ax, di
    sub ax, [ffe_cam]
    cmp ax, [bx + FFP_ZT]
    jl .ret
.vgame:
    mov ax, [ffs_vy]
.vgame1:
%ifdef FF_TEST
    or byte [ffe_tcf], 1
    mov [ffe_tvy], ax
%endif
    mov dl, ah
    or ax, ax
    jns .vg1
    neg ax
.vg1:
    ; IN THE ZONE AND NOT FAST ENOUGH TO BE CHASED (most images): steps 4 to 9 all
    ; say no step, so none is taken ([ffe_vth]: FFE_INIT's; FLIPPER-SPEC 92.5).
    ; The zone's edges are further in than NEAR, and inside top..bottom and CUT
    mov cx, [ffe_vth]
    test byte [ffe_set], FFS_RATE2
    jz .vq
    mov cx, [ffe_vth + 2]
.vq:
    cmp ax, cx
    ja .vgo
    mov cx, di
    sub cx, [ffe_cam]
    cmp cx, [bx + FFP_ZT]
    jl .vgo
    cmp cx, [bx + FFP_ZB]
    jg .vgo
    ret
.vgo:
    mov cx, [ffq + FFQ_STEPS]
    test byte [ffe_set], FFS_RATE2
    jz .vg2
    shr cx, 1
.vg2:
    push dx
    mul cx                      ; |vy| x steps: units an image, 8.8
    mov cx, ax
    mul word [bx + FFP_YK]      ; ...x lines a unit, 16.16
    cmp word [bx + FFP_YK + 2], 0
    je .vg3
    add dx, cx
.vg3:
    mov ax, dx
    pop dx
.vhave:
    mov [ffe_av], ax
    mov [ffe_vup], dl
    mov ax, di
    sub ax, [ffe_cam]
    mov [ffe_on], ax            ; where the ball is in the view
    xor cx, cx                  ; CX = the step, down positive (0: none)
    mov byte [ffe_must], 0
    ; --- 5: outside the zone by BP ---------------------------------------------
    mov bp, ax
    sub bp, [bx + FFP_ZT]
    js .out
    mov bp, ax
    sub bp, [bx + FFP_ZB]
    jle .edge
.out:
    mov dx, bp
    or dx, dx
    jns .o1
    neg dx
.o1:                            ; DX = |d|
    cmp dx, [si + FFPC_S]
    jb .edge
    push di
    push bp
    mov di, si                  ; DI = at a speed: the largest that is not
    lea bp, [si + 6]            ; over the ball's own, rounded up
.o2:
    cmp di, bp
    jae .o4
    mov ax, [di + FFPC_S + 2]
    dec ax
    mov ah, al
    xor al, al
    cmp [ffe_av], ax
    jbe .o3
    inc di
    inc di
    jmp short .o2
.o3:
    mov ax, [di + FFPC_S]       ; ...and one faster if the ball is faster
    mov ah, al                  ; than that, so the zone catches it
    xor al, al
    cmp ax, [ffe_av]
    jae .o4
    inc di
    inc di
.o4:
    mov cx, [di + FFPC_S]       ; ...and never past the zone's edge
    cmp cx, dx
    jbe .o5
    dec di
    dec di
    jmp short .o4
.o5:
    pop bp
    pop di
    or bp, bp
    jns .edge
    neg cx
.edge:
    ; --- 6: at the screen's edge -----------------------------------------------
    mov ax, [ffe_on]
    cmp ax, [bx + FFP_NEAR]
    jge .e1
    mov cx, [si + FFPC_S + 6]
    neg cx
    jmp short .e1a
.e1:
    mov dx, [bx + FFP_VIEW]
    sub dx, [bx + FFP_NEAR]
    cmp ax, dx
    jl .e2
    mov cx, [si + FFPC_S + 6]
.e1a:
    mov byte [ffe_must], 1
.e2:
    ; --- 7: a ball faster than the camera, about to leave: the chase -----------
    mov dx, [ffe_av]
    test byte [ffe_vup], 80h
    jz .c1
    cmp dx, [si + FFPC_FASTU]
    jbe .c3
    cmp ax, [bx + FFP_EDGEU]
    jge .c3
    mov cx, [si + FFPC_UP]
    neg cx
    jmp short .c2
.c1:
    cmp dx, [si + FFPC_FASTD]
    jbe .c3
    mov dx, [bx + FFP_VIEW]
    sub dx, [bx + FFP_EDGED]
    cmp ax, dx
    jl .c3
    mov cx, [si + FFPC_DN]
.c2:
    mov byte [ffe_must], 1
.c3:
    ; --- 8: no turning back at once --------------------------------------------
    or cx, cx
    jz .t9
    mov dl, 1
    jns .t1
    mov dl, 0FFh
.t1:
    mov dh, [ffe_cdir]
    or dh, dh
    jz .t9
    cmp dh, dl
    je .t9
    mov ax, [ffe_since]
    cmp ax, [si + FFPC_TURN]
    jae .t9
    cmp byte [ffe_must], 0      ; (unless 6 or 7 made it and the ball goes
    je .drop                    ; that way faster than TV)
    mov ax, [ffe_av]
    cmp ax, [si + FFPC_TV]
    jbe .drop
    mov al, [ffe_vup]
    xor al, dl
    jns .t9
.drop:
    xor cx, cx
.t9:
    ; --- 9: inside top..bottom; the ring's slack; the cut ----------------------
    mov ax, [ffe_cam]
    add ax, cx
    cmp ax, [bx + FFP_TOP]
    jge .k1
    mov ax, [bx + FFP_TOP]
.k1:
    cmp ax, [bx + FFP_MAXLINE]
    jle .k2
    mov ax, [bx + FFP_MAXLINE]
.k2:
    mov dx, [ffe_cam]           ; UP on a card whose slack is short, with the
    sub dx, ax                  ; ball near the new view's top: only the rows
    jle .k3                     ; the slack takes (the rows after the sync
    mov cx, [bx + FFP_SLACK]    ; would race the ball's box: FLIPPER-SPEC 7)
    jcxz .k3
    cmp dx, cx
    jbe .k3
    mov dx, di
    sub dx, ax
    cmp dx, [bx + FFP_TOPG]
    jge .k3
    mov ax, [ffe_cam]
    sub ax, cx
.k3:
    cmp ax, [ffe_cam]
    je .k5
    mov dl, 1
    jg .k4
    mov dl, 0FFh
.k4:
    mov [ffe_cdir], dl
    mov word [ffe_since], 0
.k5:
    mov dx, ax                  ; a ball that was MOVED: the view centred on
    sub dx, [bx + FFP_CUT]      ; it, on a whole row
    cmp di, dx
    jl .cut
    mov dx, ax
    add dx, [bx + FFP_VIEW]
    add dx, [bx + FFP_CUT]
    cmp di, dx
    jl .set
.cut:
    mov ax, [bx + FFP_VIEW]
    shr ax, 1
    neg ax
    add ax, di
    mov cx, [bx + FFP_ROWL]
    dec cx
    not cx
    and ax, cx
    cmp ax, [bx + FFP_TOP]
    jge .u1
    mov ax, [bx + FFP_TOP]
.u1:
    cmp ax, [bx + FFP_MAXLINE]
    jle .set
    mov ax, [bx + FFP_MAXLINE]
.set:
    mov [ffe_cam], ax
%ifdef FF_TEST
    mov [ffe_goal], ax
%endif
.ret:
    ret

%include "ffdisp.inc"           ; the displays, the clips, a step's events
%include "ffattr.inc"           ; ATTRACT MODE (FLIPPER-SPEC 64)
%include "ffhigh.inc"           ; the bonus counted, the best scores, the options (95)

; =============================================================================
; data. Everything from ffe_z0 to ffe_z1 is zeroed by FFE_INIT
; =============================================================================
    align 2, db 0
ffe_ntext:  db ' HELP NEEDS THE ', '   GAME DISK    '
            db '   NOT ENOUGH   ', 'MEMORY FOR HELP '
%if $ - ffe_ntext != 4 * FFW_COLS
 %error "help's two refusals are two lines of FFW_COLS each"
%endif
ffe_ptext:  db '     PAUSED     ', '   P RESUMES    '
%if $ - ffe_ptext != 2 * FFW_COLS
 %error "the pause's text is two lines of FFW_COLS"
%endif
    align 2, db 0
ffe_l:      times FFL_SIZE db 0         ; the link block, copied
ffe_k:      times FFK_SIZE db 0         ; the video module's card block
ffe_vv:     times 4 * FFV_NVERB db 0    ; the video verbs' far vectors
ffe_kmap:   times 16 db 0               ; OSAPI_KEY_MAP's copy (the spine's)
ffe_set:    db 0                        ; FFS_*
ffe_note:   db 0, 0                     ; the spine's: a line of ours, and frames
ffe_kprev:  db 0
ffe_kold:   times 16 db 0       ; the map the last frame had...
ffe_ksame:  db 0                ; ...and this one's is the same
ffe_kin:    db 0                ; the model's input off it
ffe_evf:    db 0                ; a step had an event since the display last looked
ffe_kprev2: db 0
    align 2, db 0
    align 2, db 0
ffe_sfx:    dw 00FFh            ; the frame's effect (low) and priority
ffe_mus:    dw 0FFFFh           ; ...and its music: a sting (low), a cut
ffe_fxl:    dw 00FFh            ; ...an effect that waits (low), a hang
ffe_fit:    db 0                ; ...and the fitting
            db 0
ffth:       times FFTH_SIZE db 0        ; the table's head, copied (fftab.inc)
ffe_nfl2:   dw 0                        ; 2 x its flippers
ffq:        times FFQ_CAP db 0          ; the card's FFC_KONST (ffphys.inc)
ffo:        times FFO_CAP db 0          ; FFC_PROPS' fixed part
%include "ffstate.inc"
; the port's scratch (locals of the model's methods)
ffp_z0:                         ; zeroed by a launch: another table's may be here
ffp_qx:     dd 0
ffp_qy:     dd 0
ffp_x0:     dd 0
ffp_y0:     dd 0                ; (the dword behind ffp_x0: FP_MFAST)
ffp_x1:     dd 0
ffp_y1:     dd 0
ffp_add:    dd 0
ffp_nx:     dw 0
ffp_ny:     dw 0
ffp_mnx:    dw 0
ffp_mny:    dw 0
ffp_mn:     dw 0
ffp_mvn:    dw 0
ffp_hd:     dw 0
ffp_px:     dw 0
ffp_py:     dw 0
ffp_pn:     dw 0
ffp_m:      dw 0
ffp_r:      dw 0
ffp_dx:     dw 0
ffp_dy:     dw 0
ffp_be:     dw 0
ffp_bk:     dw 0
ffp_i2:     dw 0
ffp_rx:     dw 0
ffp_ry:     dw 0
ffp_c:      dw 0
ffp_s:      dw 0
ffp_u:      dw 0
ffp_wv:     dw 0
ffp_du:     dw 0
ffp_vn0:    dw 0
ffp_frest:  db 0                ; the three flippers are at rest
ffp_rc:     db 0                ; the class of the region the ball is over
ffp_busy:   db 0                ; one of the ten counters is running
ffp_fsz:    db 0                ; the three flipper sides are known to be 0
    align 2, db 0
ffp_vdirty: db 0                ; the velocity changed after the step's limit
ffp_clean:  db 0                ; ... and the ball is where a move found a
                                ; free cell (one word, read as one: .cl)
ffp_rowu:   dw 0                ; ffp_cxrow's row before it is held to the grid
ffp_ckey:   dw 0                ; the regions' cell of that free place
ffp_rkey:   dw 0FFFEh           ; ... and of the place [ffs_reg] was read at
ffp_sg0:    dw 0                ; FP_MFAST's: the columns the gate's patch is on, on
ffp_sg1:    dw 0                ; its rows, and the one past the bank's last
ffp_sb1:    dw 0
ffp_xs:     dd 0, 0             ; where a second half-move began
ffp_dragm:  dw 0                ; 1 << DRAG_SH
ffp_tleft:  dw 0FFFFh           ; steps until the rules' clocks must be read
ffp_tdue0:  dw 0FFFFh           ; ... as it was set (ffrules.inc)
ffp_ntb:    times FFE_NFLMAX dw 0          ; each flipper's faces' normals, by its place
ffp_nfi:    dw 2 * FFE_NFLMAX         ; ffp_nfill: the flipper (x 2) and the place it
ffp_nfp:    dw 0                ; makes next (ffp_setup starts it)
ffp_fany:   dw 0, 0             ; the lines any flipper's box covers
ffp_fbox:   times 4 * FFE_NFLMAX dw 0 ; each box from its pivot: x lo, hi, y lo, hi
ffp_wcl:    times FFE_NFLMAX dw 0  ; a capped stroke's rate (ffp_flipper_cap)
ffp_fband:  times 4 * FFE_NFLMAX dw 0 ; each box: lines lo, hi, columns lo, hi
ffp_rcl:    times 256 db 0      ; the class of each region id (FFRC_*)
    align 2, db 0
ffp_z1:
ffp_ftab:   dw ffo + FFO_FLIP, ffo + FFO_FLIP + FFF_SIZE, ffo + FFO_FLIP + 2 * FFF_SIZE
            dw ffo + FFO_FLIP + 3 * FFF_SIZE
ffp_r160:                       ; row x 160, the collision map's row address
%assign ffp_i_ 0
%rep FFE_MAXROW
    dw ffp_i_ * 160
%assign ffp_i_ ffp_i_ + 1
%endrep
ffp_rowf:   times FFE_MAXROW db 0      ; rows the gate's patch (1), the bank (2) are on
ffp_rowt:   times 2048 db 0     ; the row of a place (ffp_setup)
ffp_half:   db 0
ffp_mat:    db 0
ffp_mr:     db 0
; the real ball's image
ffe_ox:     dw 0
ffe_oy:     dw 0
ffe_in:     db 0
ffe_hide:   db 0
ffe_long:   db 0                ; a long image (ffe_play)
%ifdef FF_TEST
ffe_bmy:    dw 0                ; the ball's line as the camera had it
%endif
ffe_kmid:   db 0                ; the frame waited for its first rise
ffe_need:   dw 0, 0             ; counts from an image's last step to its present, when
ffe_nk:     dw 0                ; no flipper is struck and (2) when one is
ffe_sat:    dw 0                ; when the last step ended, since the last present
ffe_st:     dw 0                ; ...and the one before the step at hand
ffe_slim:   dw 0                ; when an image has to be ready
ffe_hot:    db 0                ; images since a flipper was struck: FFE_HOTN down
ffe_owe:    db 0                ; steps the next image has besides its own
ffe_ex:     db 0                ; those it has been given of them
ffe_sn:     db 0                ; steps this one has had
ffe_kel:    dw 0                ; ffe_passed's count, for ffe_kwait
ffe_bdir:   db 0
ffe_tgo:    db 0                        ; (the test build's: 1 run a batch, 2
ffe_tn:     dw 0                        ; a new game first; steps in a batch;
ffe_ti:     dw 0                        ; 3 a replay, an input an image)
ffe_tjk:    db 0                        ; (...the host moved the ball)
    align 2, db 0
ffe_hi:     dd 0                ; the best score since the game was opened (a
                                ; launch does not forget it: FFE_INIT zeroes
                                ; from ffe_z0)
ffe_z0:
ffe_dlen:   db 0, 0             ; ...how many characters it is
ffe_dscore: dd 0                ; the display: the score it shows...
ffe_dsig:   dw 0, 0             ; ...and which text, with its figures
ffe_msgt:   dw 0                ; frames an event's message still has
ffe_msgf:   dw 0                ; ...and has to begin with (three seconds)
ffe_rate:   dw 0                ; the model's steps a second
ffe_dres:   dw 0                ; FFP_DRES
ffe_dlmarg: dw 0                ; FFE_DLMARG (a word, so that a test can starve
                                ; the late pass too: ffe7.py's words)
ffe_dpose:  dw 0                ; FFP_DPOSE
ffe_dshift: db 0                ; FFP_DSHIFT
ffe_posed:  db 0                ; a flipper's pose changed since the display
    align 2, db 0
ffe_dleft:  dw 0                ; PIT counts the frame has left for the display
ffe_dpend:  db 0                ; lines to send: 1 the score, 2 and 4 the text
    align 2, db 0
ffe_attr:   db 0                ; ATTRACT is on (the table's: ffattr.inc)
ffe_msg:    db 0                ; the message showing (0FFh: none)
ffe_clipq:  db 0                ; a clip to START (0FFh: none): a step asked
                                ; for it with no ball moving (ffe_clipreq)
ffe_clip:   db 0                ; THE CLIP SHOWING (FFCL_*; 0FFh: none).
                                ; (Adjacent: the camera reads the two as a word)
ffe_clipwant: db 0              ; ...one waiting for the ball to stop (the
                                ; tilt's; 0FFh: none)
ffe_robj:   db 0                ; the objective the status page's turn began on
ffe_dst:    db 0                ; images running a table's own page had no time
ffe_dheld:  db 0                ; no ball moves, as ffe_display last found it
ffe_dwait:  db 0                ; rows of the displays that wait (FFV_DSHOW's
                                ; and FFV_DLATE's AH: both displays)
ffe_dlw:    db 0                ; the late pass worked in this image
ffe_dage:   db 0                ; images running in which rows waited and
                                ; none was written (ffe_display's bound)
ffe_dby:    db 0                ; a ball's box is by a display (ffe_dbox)
ffe_dph:    db 0                ; the last image's ball: hidden...
ffe_dch:    db 0                ; (...and this image's, for the next)
    align 2, db 0
ffe_dpx:    dw 0                ; ...its x...
ffe_dpy:    dw 0                ; ...and its line
ffe_dcx:    dw 0                ; (this image's, for the next)
ffe_dcy:    dw 0
ffe_dln:    db 0                ; ...and the lines it may still send
    align 2, db 0
ffe_clipk:  dw 0                ; ...and how many are to have been decoded by
                                ; now (FFV_DSHOW's CX; 0 with no clip)
ffe_mwl:    db 0                ; the song last handed to the spine as wanted
    align 2, db 0
ffe_csong:  db 0                ; an event's own song, wanted (0FFh: none)...
    align 2, db 0
ffe_rotl:   dw 0                ; THE TIME into the objective's and the status
ffe_rot:    dw 0                ; page's turn (PIT counts; ticks of 65,536);
ffe_rot4:   dw 0                ; where the page's begins; the turn's length
ffe_rot6:   dw 0                ; (ticks)
ffe_num:    times 14 db 0       ; a number in figures (ffe_fmt)
ffe_pfp:    times FFE_NFLMAX dw 0  ; where each flipper was when its pose was
ffe_pose:   times FFE_NS dw 0 ; worked out; the pose each sprite is shown in
ffe_pt:     times FFE_NS db 0 ; frames a prop is still shown struck
ffe_page:   times FFE_NS db 0 ; images a sprite's change has been due, + 1
ffe_ptru:   times FFE_NS db 0 ; ...and the pose it is due
ffe_cls:    times FFE_NS db 0 ; its class (FFJC_*)
ffe_meets:  times FFE_NS db 0 ; its box meets another's (FFJD_MEETS)
ffe_kind:   times FFE_NS db 0 ; what moves it (FFJD_KIND, FFJD_A)
ffe_ka:     times FFE_NS db 0
ffe_btog:   db 0                ; the blink turned this image
ffe_lrun:   db 0                ; images running that were called long
                                ; (ffe_play: FFE_LMAX at most)
            align 2
ffe_pq:     times FFW_MAXQ + 1 db 0 ; the sprites waiting
ffe_pqn:    db 0
            align 2
ffe_qw:     dw 0
ffe_wcost:  times FFE_NS dw 0 ; a sprite's whole commit, PIT counts
ffe_wcl:    times FFW_MAXC db 0 ; the wheel's candidates (80h: committed)...
ffe_wcp:    times FFW_MAXC db 0 ; ...and the pose each is due
ffe_wcn:    db 0
ffe_promo:  db 0
ffe_pdirty: db 0                ; the walk is to be made whatever the hash
ffe_wcal:   db 0                ; calibrated
ffe_wpass:  db 0
ffe_wfree:  db 0
ffe_wn:     db 0
ffe_flact:  db 0                ; a flash is counting
            align 2
ffe_blinkn: dw 0                ; steps it stays (FFJ_BLINK)
ffe_pby:    dw 0                ; the ball's line, the last walk
ffe_pbx:    dw 0                ; ...and its x
ffe_wx0:    dw 0                ; the ball's bytes across, with FFW_BALL
ffe_wx1:    dw 0
ffe_ix0:    dw 0                ; a sprite's bytes across (ffe_inview)
ffe_ix1:    dw 0
ffe_wb0:    dw 0                ; the ball's lines, with FFW_BALL either side
ffe_wb1:    dw 0
ffe_hf:     db 0                ; THE HALF-STEP (FLIPPER-SPEC 67), still to do:
                                ; 1 the view, 2 the ball's second box
ffe_two:    db 0                ; the last image: 2 its view was halved, 1 and
                                ; its ball, with two composes
ffe_ct:     dw 0                ; its composes began, counts from the present
                                ; (0: it did not ask the clock)
ffe_cc:     dw 0                ; two composes, PIT counts
ffe_mx:     dw 0                ; the ball's place halfway
ffe_my:     dw 0
ffe_shown:  dw 0                ; the top line of the view on the glass
ffe_wbase:  dw 0                ; the beam's refresh began this long after
                                ; the present's rise
ffe_wdl:    dw 0                ; the deadline
ffe_wta:    dw 0                ; AHEAD's bound, BEHIND's time
ffe_wtb:    dw 0
ffe_wmarg:  dw FFW_MARG         ; the margin, as the trim has it
ffe_wT:     dw 0, 0, 0          ; the calibration's three spans...
ffe_wA:     dw 0                ; ...and what they give: the fixed part, PIT
ffe_wL:     dw 0                ; counts; a line and a byte, 1/16 counts
ffe_wB:     dw 0
ffe_wsum:   dw 0
ffe_wcom:   dw 0                ; commits; past the deadline; stops
ffe_wover:  dw 0
ffe_wstop:  dw 0
ffe_flon:   times FFJ_NLAMP db 0 ; a lamp is flashing...
ffe_nspr:   dw 0                ; sprites, and twice that
ffe_nspr2:  dw 0
ffe_drv:    dw 0                ; FFJ_DRV, here
ffe_pdrops: dw 0                ; the drop bank as the props last showed it
    align 2, db 0
ffe_np1:    dw 0                ; poses a flipper, less one
; what the host reads back (tests/flipper/ffe1.py)
ffe_frames: dw 0                ; frames presented
ffe_miss:   dw 0                ; ...that took a third refresh
ffe_tos:    dw 0                ; waits that gave up
ffe_per:    dd 0                ; the last frame's period, PIT counts
ffe_cam:    dw 0                ; the view's top line
ffe_bcx:    dw 0                ; the ball: centre x, world pixels
ffe_bcy:    dw 0                ; ...its line, card lines
ffe_bfr:    dw 0                ; ...its frame
ffe_bfl:    dw 0                ; ...and 1 when it was sent as on the floor
; the clock
ffe_subs:   dw 0
ffe_pitl:   dw 0
ffe_vsubs:  dw 0
ffe_vpit:   dw 0
ffe_fsubs:  dw 0
ffe_fpit:   dw 0
ffe_psubs:  dw 0
ffe_camh:   dw ffe_camno        ; a table's word on the view of a ball that is not loose
ffe_heard:  dw 0, 0             ; FFE_FRAME's DL, DH, AL, AH: the song heard, its place
ffe_camst:  dw 0                ; ...and of one that is: not 0, the view does not go up to it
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
ffe_lfsr:   dw 0
; the camera
ffe_prevl:  dw 0                ; the line, the image before
ffe_vth:    dw 0, 0             ; |vy| at or under which no ball is chased, 8.8
ffe_av:     dw 0                ; the ball's speed, 1/256 line an image
ffe_on:     dw 0                ; where the ball is in the view
ffe_since:  dw 0                ; images since the camera last moved...
ffe_cdir:   db 0                ; ...and which way (1 down, 0FFh up; 0: never)
ffe_vup:    db 0                ; the ball is going up (the top bit)
ffe_must:   db 0                ; the edge's step, or the chase's (steps 6, 7)
%ifdef FF_TEST
ffe_tcf:    db 0, 0             ; (the camera's log: 1 a ball in play, 2 a
ffe_tct:    dw 0                ; clip's line - and the line)
ffe_tvy:    dw 0
ffe_goal:   dw 0                ; (where THE MOVE is going; else the view)
%endif
ffe_field:  db 0
ffe_r:      db 0
ffe_cliw:   db 0
ffe_spd:    db 0
ffe_blur:   db 0
ffe_bvar:   db 0
ffe_norm:   db 0
; the displays' and the clips' (ffdisp.inc)
ffe_dbud:   dw 0                ; the last budget given (the host reads it)
ffe_creq:   db 0                ; the clip a step's events ask for (ffe_sfxev)
ffe_clipqt: dw 0                ; [ffe_clipq]'s first step, the model's clock
ffe_clipt0: dw 0                ; the showing clip's first step
ffe_clipn:  dw 0                ; ...its frames
ffe_clipkd: dw 0                ; ...as the module was last asked for them
ffe_ctp:    dw 0, 0             ; the clip's camera: the places (ffe_cliptgt)
ffe_ctn:    dw 0
ffe_ctb:    dw 0                ; ...the best line, and how far it is
ffe_ctd:    dw 0
ffe_ctlo:   dw 0
ffe_cend:   dw 0                ; ...until this step of the model's clock
ffe_dsecs:  dw 0                ; a mode's seconds left, as the display has them
ffe_dbar:   dw 0                ; ...and its clock's dots lit
ffe_dline:  times FFW_COLS + 2 db 0
    align 2, db 0
    FFN_STATE                   ; (ffhigh.inc)
ffe_z1:
    align 2, db 0
%ifdef FF_TEST
FFE_TBATCH  equ 48              ; (ffe2.py, ffk2.py, ffstage.py have it too)
FFE_TSNAPM  equ 104             ; (a step's log, at most: 640K's 102. The test engine is a
                                ; segment, all but some 1,500 bytes: FLIPPER-SPEC 95.6)
ffe_tlist:  dw 0                ; the table's (its FFTH_INIT)
ffe_tin:    times 256 db 0       ; (a replay's: an input an image, a byte's count of them)
ffe_tlog:   times FFE_TBATCH * FFE_TSNAPM db 0
%endif
; THE TABLE (FLIPPER-SPEC 85): its code and words, from here; its head - the
; chunks this card reads - at the far end; between them, nothing. Room for the
; larger of the two there are, and more
    align 16, db 0
ffe_tab:    times FFE_TABSZ db 0
ffe_end:
