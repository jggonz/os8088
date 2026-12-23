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

%if FF_TABLE = 1
FFE_NFL     equ 3               ; the flippers of this engine's table (the
%else                           ; video modules' FFJ_NFLIP is three of either:
FFE_NFL     equ 4               ; FLIPPER-SPEC 76)
%endif
FFE_VRLIM   equ 8192            ; status reads a wait may make (about 0.1 s)
FFE_ONE     equ 4000h           ; 1.0 in 1.14
KS_ESC      equ 01h             ; make codes (SPEC.md 9.7)
KS_1        equ 02h
KS_2        equ 03h
KS_T        equ 14h
KS_P        equ 19h
KS_LSHIFT   equ 2Ah
KS_Z        equ 2Ch
KS_M        equ 32h
KS_SLASH    equ 35h
KS_RSHIFT   equ 36h
KS_SPACE    equ 39h
KS_UP       equ 48h
KS_LEFT     equ 4Bh
KS_RIGHT    equ 4Dh
KS_DOWN     equ 50h
KS_ENTER    equ 1Ch
KS_S        equ 1Fh
KS_F        equ 21h
KS_H        equ 23h
KS_ALT      equ 38h
KS_N        equ 31h
KS_L        equ 26h
KS_U        equ 16h
KS_R        equ 13h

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
    mov si, [ffe_l + FFL_KONST] ; the model's constants and props, where the
    mov di, ffq                 ; physics reads them (ffphys.inc)
    mov cx, FFQ_SIZE / 2
    rep movsw
    mov si, [ffe_l + FFL_PROPS]
    mov di, ffo
    mov cx, FFO_SIZE / 2
    rep movsw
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
    mov ax, [bx + FFP_DPOSE]
    mov [ffe_dpose], ax
    mov al, [bx + FFP_DSHIFT]
    mov [ffe_dshift], al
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
    mov word [ffe_rot4], FFE_ROT4 ; the status page's turn: the objective for
    mov word [ffe_rot6], FFE_ROT6 ; four seconds, then two of it - BY THE CLOCK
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
    mov byte [ffe_oln], 0
    mov byte [ffe_pqn], 0
    mov word [ffe_spi], 0FFFFh
    mov word [ffe_sci], 0FFFFh
    mov byte [ffe_holes], 0FFh
    mov byte [ffe_pli], 0FFh
    push ds                     ; each sprite's class; each lamp's sprite; the
    pop es                      ; props that are not lamps
    mov di, ffe_lspr
    mov cx, 2 * FFJ_NLAMP       ; (and [ffe_litp]: no lamp's answer known)
    mov al, 0FFh
    rep stosb
    mov bx, [ffe_drv]
    add si, FFJ_FLIP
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
    call ffp_setup
    call ffp_reset
    call ffe_speed              ; (the ball's rate, by this machine's speed)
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
%ifdef FF_TEST
    cmp byte [ffe_tgo], 0       ; the test build: a batch of the model's steps
    je .notest                  ; from the host's inputs, and nothing drawn...
    cmp byte [ffe_tgo], 3       ; (...or a replay through the real frame,
    je .notest                  ; which holds still at its script's end)
    cmp byte [ffe_tgo], 4
    je .thold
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
    call ffa_image              ; ATTRACT (ffattr.inc): its image - no step, no
    jc ..@ffe_t_pose            ; ball, the view its own
    call ffe_play               ; the model's steps, and the ball they leave
    cmp byte [ffe_long], 0      ; (one more place of the faces' normals, in an
    jne ..@ffe_t_cam            ; image that is not long: FLIPPER-SPEC 37)
    call ffp_nfill
..@ffe_t_cam:
    call ffe_camera             ; the view's top line
    call ffe_ride               ; (the ball on a drawn plunger: lower, 58.3)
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
    call ffe_sec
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
    jnz .w2                     ; (half refresh, the game: the Shifts sampled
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
.w2:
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
    jz .pal                     ; interrupts still off - AND THE PALETTE AFTER
    FFE_VCALL FFV_BALLW         ; IT, in the same window. It used to wait
.pal:                           ; "for the next window", which a played image
    test byte [ffe_k + FFK_FLAGS], FFKF_PAL ; has none of: a ball kept at the
    jz .nopal                   ; view's top stopped every cycle and every
    call ffe_palt               ; lamp for as long as it stayed there - the
    FFE_VCALL FFV_PAL           ; owner's "freezes up the whole table"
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
    call ffe_muswant            ; (the song the state wants: FLIPPER-SPEC 28)
.nomw:
%ifdef FF_TEST
    cmp byte [ffe_tgo], 3       ; a replay: the view's line logged an image,
    jne .nolog                  ; and the host stopped for more script
    call ffe_tlogcam
.nolog:
%endif
    mov al, FFX_GO
    call ffa_code               ; ATTRACT: FFX_NEW when a game began in it
.out:
..@ffe_t_out:
    mov bx, [ffe_sfx]           ; what the spine's sound wants of the frame
    mov word [ffe_sfx], 00FFh
    mov si, [ffe_mus]
    mov word [ffe_mus], 0FFFFh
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
; is over that is dropped, not chased. Clobbers BX, CX, DX
; -----------------------------------------------------------------------------
FFE_PALMAX  equ 6
FFE_LMAX    equ 3               ; images running that may be called long, or
                                ; a full walk put off (ffe_play, ffe_props)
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
%if FF_TABLE = 2
    call ffk_setflip            ; (a flipper may be several sprites)
%else
    call ffe_setpose
%endif
.n:
    inc bx
    inc bx
    cmp bx, 2 * FFE_NFL
    jb .f
    ; THE PROPS (FLIPPER-SPEC 16, 19): ffe_props's walk
    jmp ffe_props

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
FFW_BALL    equ 40              ; lines either side of the ball's the wheel
                                ; leaves to FFV_POSE (its box is composed)

%if FF_TABLE = 1                ; EVENT HORIZON'S OWN (640K's: ffk640p.inc)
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
    cmp byte [ffa_on], 0        ; ATTRACT (ffattr.inc): no walk - what each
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

%endif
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
ffe_inview:
    mov ax, FFJF_SIZE
    mul di
    mov bx, ax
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

%if FF_TABLE = 1                ; EVENT HORIZON'S OWN (640K's: ffk640p.inc)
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
%endif
; the lamps a mode wants (sim/ffui.js objective): Time Dilation and Lights
; Out the ramp and the orbits, Gravity Shift the hole, Hawking Radiation the
; bumpers, Spaghettification the stand-ups
%ifdef FF_TEST
ffe_tfl:    dw 0, 0             ; presses of the left flipper, of the right
ffe_tprev:  db 0, 0
%endif
ffe_ptext:  db '     PAUSED     ', '   P RESUMES    '
%if $ - ffe_ptext != 2 * FFW_COLS
 %error "the pause's text is two lines of FFW_COLS"
%endif
ffe_wantm:  db 0, 4, 0, 6, 10
ffe_wantl:  db 19, 17, 18, 0FFh, 43, 0FFh, 3, 4, 5, 0FFh, 13, 14, 15, 16, 0FFh

; =============================================================================
; THE SCROLL IN HALF-STEPS (FLIPPER-SPEC 67; the CGA and the Hercules)
; =============================================================================
FFE_HMARG   equ 2100            ; PIT counts to spare after both composes
FFE_HCOST   equ 2304            ; ...ahead of the beam a box must start: it
                                ; is written top down, about as fast
FFE_HOPEN   equ 3700            ; the half-view's frame has begun on either card
FFE_HSHUT   equ 1800            ; ...and the next, a refresh on, has not

; -----------------------------------------------------------------------------
; ffe_half - THIS IMAGE'S STEP IN TWO, when it can be. SI = FFV_BALLC's FFG_*
; for the ball at its place. The half-view is asked of the next FFV_FLIP; a
; ball that moved is composed HALFWAY here, and SI's FFG_BOX2 says that the
; one at its place is the second box - if the clock has room for both, by
; what the last image's compose took. No room: one step, as it always was.
; [ffe_hf] = what is left for the next frame (ffe_sec). Clobbers all but SI, DS
; -----------------------------------------------------------------------------
ffe_half:
    mov al, [ffe_set]
    and al, FFS_FINE | FFS_RATE2
    cmp al, FFS_FINE
    jne .no
    test byte [ffe_k + FFK_FLAGS], FFKF_PRE
    jz .go
.no:
    ret
.go:
    mov di, [ffe_kel]           ; DI = the last image's compose
    sub di, [ffe_ct]
    cmp byte [ffe_two], 0
    je .one
    shr di, 1
.one:
    mov byte [ffe_two], 0
    call ffe_wnow
    jnc .n1
    mov ax, 0FFFFh
.n1:
    mov [ffe_ct], ax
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
    test byte [ffe_k + FFK_FLAGS], FFKF_BOX2
    jz .no
    cmp byte [ffe_hf], 0        ; (the last one's second box is not down yet)
    jne .no
    shl di, 1
    jc .no
    add di, ax
    jc .no
    add di, FFE_HMARG
    jc .no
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
    ; when its second box may go: its lines DX (the greater) and DI (the
    ; lesser), with the margin ffe_dbox has round a ball's centre
    mov di, [ffe_bcy]
    cmp dx, di
    jae .o
    xchg dx, di
.o:
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [bx + FFP_DLINES]
    shr ax, 1
    shr ax, 1
    inc ax
    inc ax
    add dx, ax
    sub di, ax
    sub dx, cx                  ; past the last, in the half-view...
    cmp dx, [bx + FFP_VIEW]
    jle .o1
    mov dx, [bx + FFP_VIEW]
.o1:
    mov ax, dx
    add ax, 4
    call .beam
    mov [ffe_bo], ax
    mov ax, di                  ; ...and the first, in the view after it
    sub ax, [ffe_cam]
    sub ax, 4
    call .beam
    add ax, [ffe_k + FFK_REFP]
    sub ax, FFE_HCOST
    mov [ffe_bc], ax
.view:
    push cx
    call ffe_sdrain
    pop cx
    mov ax, [ffe_cam]
    sub ax, cx
    jns .d
    neg ax
.d:
    mov [ffe_hd], ax
    mov ax, cx
    xor cx, cx
    FFE_VCALL FFV_HALF
    mov al, 1
    cmp byte [ffe_two], 0
    je .set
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
.beam:                          ; line AX of the view -> counts from its rise
    add ax, [ffe_k + FFK_B0]    ; (the sign is ffe_wheel.lines's to read)
    jmp ffe_wheel.lines

; -----------------------------------------------------------------------------
; ffe_sec - THE LAST IMAGE'S SECOND HALF: what of it is still to do and the
; beam allows now. ffe_sdrain - all of it, waiting. Keep SI, DI, BP, ES; clobber
; AX, BX, CX, DX
; -----------------------------------------------------------------------------
ffe_sdrain:
    call ffe_sec
    cmp byte [ffe_hf], 0
    jne ffe_sdrain
    ret
ffe_sec:
    cmp byte [ffe_hf], 0
    jne .go
    ret
.go:
    push es
    push si
    push di
    push bp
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
    mov dx, [ffe_k + FFK_REFP]
    add dx, FFE_HSHUT
    and byte [ffe_hf], ~1
    cmp ax, dx                  ; ...and is not about to begin the next (then
    jae .box                    ; FFV_FLIP sets both, for the next image)
    push ax
    mov cx, 1
    FFE_VCALL FFV_HALF
    pop ax
.box:
    test byte [ffe_hf], 2
    jz .x
    mov dx, [ffe_bo]            ; the beam has passed the box...
    cmp ax, dx
    jb .x
    cmp ax, [ffe_bc]            ; ...and is not near it again
    jbe .w
    add dx, [ffe_k + FFK_REFP]
    cmp ax, dx
    jb .x
.w:
    mov byte [ffe_hf], 0
    mov cx, 2
    FFE_VCALL FFV_HALF
.x:
    popf
    pop bp
    pop di
    pop si
    pop es
    ret

; -----------------------------------------------------------------------------
; ffe_rowsw - BEFORE FFV_ROWS, on a card whose slack is short (FFP_SLACK: the
; CGA): with the half-view still on the glass the rows this image gains can
; be ones it is showing - its last ones going up, its first going down - so
; the beam is let past them first. Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
ffe_rowsw:
    call ffe_sec
    xor cx, cx
    xchg cx, [ffe_hd]           ; CX = the lines the last half-step left
    jcxz .r
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [ffe_cam]
    sub ax, [ffe_shown]
    mov dx, cx                  ; (down: the view's first CX lines)
    jns .dn
    neg ax
    mov dx, [bx + FFP_VIEW]     ; (up: its last)
.dn:
    add ax, cx
    mov cx, [bx + FFP_SLACK]
    jcxz .r
    cmp ax, cx
    jbe .r
    mov ax, dx
    call ffe_half.beam
    mov cx, ax
.w:
    call ffe_wnow
    jc .r
    cmp ax, cx
    jae .r
    call ffe_sec
    jmp short .w
.r:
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

%if FF_TABLE = 1                ; EVENT HORIZON'S OWN (640K's: ffk640p.inc)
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
FFE_DLINEC  equ 3200            ; PIT counts a line may take (the score's five
                                ; pairs at 2.5k clocks; a line of words is
                                ; sixteen characters at 0.33k)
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

%endif
; -----------------------------------------------------------------------------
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

; -----------------------------------------------------------------------------
; ffe_dtime - AX = PIT counts from now to this image's sync, less FFE_DLMARG
; ([ffe_dlmarg]; 0: none, or over a tick). Clobbers DX
; -----------------------------------------------------------------------------
FFE_DLMARG  equ 4608            ; counts kept before the sync (the flip on a
                                ; card that takes it early, the wait's own
                                ; door; a unit of fd_write is charged 256
                                ; clocks and measures 86 to 218, which is the
                                ; rest of the margin)
FFE_DLCHUNK equ 7 * 24          ; units a call: the biggest group, the score's
                                ; seven rows (the keys are sampled between)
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
    jbe .none
    mov ax, dx
    ret
.none:
    xor ax, ax
    ret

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
    mov byte [ffe_dln], 3
    call ffe_dbox
.line:
    cmp byte [ffe_dpend], 0
    je .write
    cmp word [ffe_dsig], 0FFFFh ; (no text has been chosen yet: the launch)
    je .write
    call ffe_dtime
    cmp ax, FFE_DLINEC
    jb .write
    mov [ffe_dleft], ax         ; (ffe_dline1's; the frame's own figure stands
    mov byte [ffe_dlw], 1       ; for the host where no line is sent here)
    call ffe_dline1
    mov byte [ffe_dwait], 1     ; (what it drew waits)
    dec byte [ffe_dln]
    jnz .line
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

%if FF_TABLE = 1                ; EVENT HORIZON'S OWN (640K's: ffk640p.inc)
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

%endif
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

; -----------------------------------------------------------------------------
; ffe_speed - THE START-UP SPEED TEST (FLIPPER-SPEC 17). A fixed piece of the
; strike's own arithmetic - a direction, its normal, two signed multiplies
; and a rounding, 64 times - timed on the PIT, the least of three runs (a
; tick's interrupt lengthens one). [ffe_cal] is that time in PIT counts. The
; ball goes to EVERY REFRESH only on a machine that does it in FFE_FAST
; counts or fewer; keys 1 and 2 still choose either. Clobbers everything
; but DS
; -----------------------------------------------------------------------------
FFE_FAST    equ 11300           ; 1.8 x a 4.77 MHz 8088 (20,357): FLIPPER-SPEC 17
ffe_speed:
    mov word [ffe_cal], 0FFFFh
    mov byte [ffe_caln], 3
.run:
    call ffe_clk
    mov si, [ffe_pitl]
    mov di, [ffe_subs]
    mov cx, 64
.w:
    push cx
    push si
    push di
    mov ax, cx
    mov dx, 37
    sub dx, cx
    call ffp_dir64
    call ffp_norm
    mov ax, [ffp_nx]
    imul word [ffp_nx]
    mov bx, ax
    mov cx, dx
    mov ax, [ffp_ny]
    imul word [ffp_ny]
    add ax, bx
    adc dx, cx
    call ffp_r14
    pop di
    pop si
    pop cx
    loop .w
    call ffe_clk
    cmp di, [ffe_subs]
    jne .next                   ; (a tick went by: not this run)
    sub si, [ffe_pitl]          ; (the count runs DOWN)
    cmp si, [ffe_cal]
    jae .next
    mov [ffe_cal], si
.next:
    dec byte [ffe_caln]
    jnz .run
    cmp word [ffe_cal], FFE_FAST
    ja .r
    or byte [ffe_set], FFS_RATE2
.r:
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
    mov dx, [ffe_k + FFK_VRPORT]
    mov bx, [ffe_k + FFK_VRBITS]
    mov ah, [ffe_k + FFK_VRHOLD]
.in:
    in al, dx
    xor al, bh
    test al, bl
    jz ffe_vr                   ; (displaying: the rise is still to come)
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
;
; THE GUARD IS WIDE ON PURPOSE: a round that runs into the blank - a timer
; tick's handler inside it - is waited out by ffe_vr as "a retrace already
; begun", a whole refresh lost. And the target never moves on: the first
; build's did, and sampled through the rise it was waiting for.
; Clobbers AX, BX, DX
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
    call ffe_wnow
    jc .r
    mov dx, bx
    sub dx, ax                  ; DX = counts to it
    jbe .r                      ; (at it, or past: no more)
    cmp dx, FFE_KGUARD
    ja .l
    ret

; ffe_ksamp - the spine's key sampler (FFL_KCB): the Shifts held NOW are
; remembered for the next frame's keys. Keeps every register
ffe_ksamp:
    push bx
    mov bx, [ffe_l + FFL_SDS]
    call far [ffe_l + FFL_KCB]
    pop bx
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
    FFE_KEY KS_T, 128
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
    test al, 128
    jz .k7
    xor ah, FFS_PATH
.k7:
    mov [ffe_set], ah
    test al, 16                 ; P: THE PAUSE (FLIPPER-SPEC 21). No step is
    jz .none                    ; taken while FFS_STILL stands, so the model's
    mov al, FFX_PAUSE           ; clock - and every clock read off it: the
    test ah, FFS_STILL          ; rules', the blink, a flash - stops with it
    jnz .pr                     ; and goes on without a lurch; the spine
    mov al, FFX_RESUME          ; silences the sound and wakes it
.pr:
    ret
.none:
    test byte [ffe_kmap + (KS_ALT >> 3)], 1 << (KS_ALT & 7)
    jz .go                      ; Alt+Enter: back to the window
    test byte [ffe_kmap + (KS_ENTER >> 3)], 1 << (KS_ENTER & 7)
    jz .go
    mov al, FFX_WINDOW
    ret
.go:
    call ffa_keys               ; ATTRACT (ffattr.inc): Enter, R, Space there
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
    cmp byte [ffa_on], 0        ; (ATTRACT: its keys are ffa_keys's, and the
    jne .k8n                    ; game begins when the view is at the plunger)
    cmp word [ffs_state], FFST_OVER ; is reset where it stands, and the spine
    jne .k8n                    ; starts the table's song from its top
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
    test al, 1                  ; wanted is said again)
    mov al, FFX_SND
    jnz .r
    mov al, FFX_MUS
.r:
    ret

; ffe_newgame - the model as a launch leaves it (Sim.reset: ball 1 is served
; on its first step), and what the engine keeps about the game that is over
; forgotten. Clobbers AX, CX, DI, ES
ffe_newgame:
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
    mov di, ffe_flon
    mov cx, FFJ_NLAMP
    rep stosb
    mov di, ffe_pt
    mov cx, FFJ_MAXSPR
    rep stosb
    mov [ffe_flact], al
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
    ret

%if FF_TABLE = 1                ; EVENT HORIZON'S OWN (640K's: ffk640p.inc)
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
    cmp byte [ffa_on], 0        ; ATTRACT (ffattr.inc): its song is the game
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

%endif
; ffe_ownfx - one of THE ENGINE'S OWN effects (FFC_SFX's FFSO_* pairs: sfx.map's
; rows with no event number) asked of the frame, by the frame's rule: the
; highest priority, the later of two equal. BX = 2 x FFSO_*. Clobbers BX, DX
ffe_ownfx:
    add bx, [ffe_l + FFL_SFX]
    mov dx, [bx + 2 * (FFEV_LAST + 1)]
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
%if FF_TABLE = 1
    call ffe_ownfx
    cmp byte [ffs_lanes], 0
    je .r
    mov bx, 2 * FFSO_LANECHG
%endif
.fx:
    jmp ffe_ownfx
.r:
    ret

%if FF_TABLE = 1                ; EVENT HORIZON'S OWN (640K's: ffk640p.inc)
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

%else
%include "ffk640p.inc"            ; 640K's: its props, its place, its sound
%endif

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
    mov al, [si + FFA_DIR]
    mov [ffe_bdir], al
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
    mov ax, [si + FFA_TX]       ; the pole turns with the travel (ffe_roll)
    mov [ffe_rtx], ax
    mov ax, [si + FFA_TY]
    mov [ffe_rty], ax
    mov si, [ffe_csp]
    mov ax, [si]
    mov [ffe_rc], ax
    mov ax, [si + 2]
    mov [ffe_rs], ax
    call ffe_roll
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

; -----------------------------------------------------------------------------
; ffe_roll - the pole turned for one image's travel (BALL-STUDY.md's
; roll_pole): about the axis across the unit direction [ffe_rtx], [ffe_rty],
; by the angle whose cos and sin are [ffe_rc], [ffe_rs] (all 1.14). Every
; 16th image the pole is drawn back to length 1. Clobbers AX-DX, SI, DI, BP
; -----------------------------------------------------------------------------
ffe_roll:
    ; --- the pole: par and perp to the travel, par and z turned -------------
    mov ax, [ffe_px]
    mov cx, [ffe_rtx]
    call ffe_m14
    mov di, ax
    mov ax, [ffe_py]
    mov cx, [ffe_rty]
    call ffe_m14
    add di, ax                  ; DI = par
    mov ax, [ffe_py]
    mov cx, [ffe_rtx]
    call ffe_m14
    mov bp, ax
    mov ax, [ffe_px]
    mov cx, [ffe_rty]
    call ffe_m14
    sub bp, ax                  ; BP = perp
    mov ax, di
    mov cx, [ffe_rc]
    call ffe_m14
    push ax
    mov ax, [ffe_pz]
    mov cx, [ffe_rs]
    call ffe_m14
    pop cx
    add ax, cx
    push ax                     ; par' = par cos + z sin
    mov ax, [ffe_pz]
    mov cx, [ffe_rc]
    call ffe_m14
    push ax
    mov ax, di
    mov cx, [ffe_rs]
    call ffe_m14
    pop cx
    sub cx, ax
    mov [ffe_pz], cx            ; z' = z cos - par sin
    pop di                      ; DI = par'
    mov ax, di
    mov cx, [ffe_rtx]
    call ffe_m14
    push ax
    mov ax, bp
    mov cx, [ffe_rty]
    call ffe_m14
    pop cx
    sub cx, ax
    mov [ffe_px], cx            ; x' = par' tx - perp ty
    mov ax, di
    mov cx, [ffe_rty]
    call ffe_m14
    push ax
    mov ax, bp
    mov cx, [ffe_rtx]
    call ffe_m14
    pop cx
    add ax, cx
    mov [ffe_py], ax            ; y' = par' ty + perp tx
    inc byte [ffe_norm]
    test byte [ffe_norm], 15
    jnz .r
    call ffe_unit
.r:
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
    xor al, al
    FFE_IN KS_LSHIFT, FFI_LEFT
    FFE_IN KS_Z, FFI_LEFT
    FFE_IN KS_RSHIFT, FFI_RIGHT
    FFE_IN KS_SLASH, FFI_RIGHT
    FFE_IN KS_M, FFI_RIGHT
    FFE_IN KS_SPACE, FFI_PLUNGE
    FFE_IN KS_DOWN, FFI_PLUNGE
    FFE_IN KS_LEFT, FFI_NL
    FFE_IN KS_RIGHT, FFI_NR
    FFE_IN KS_UP, FFI_NU
    jmp ffa_input               ; ATTRACT (ffattr.inc): the key that started
                                ; the game is nobody's until it has come up

; -----------------------------------------------------------------------------
; ffe_play - one image of the real game: the model's steps for it (a whole
; number, locked to the refresh: FFQ_STEPS a frame, half of them an image when
; the ball is drawn every refresh), then the ball as the glass wants it - its
; place, its pole turned by what it travelled, its frame, and whether it is
; hidden (held in the hole or a wormhole, drained). Clobbers all but DS, ES
; -----------------------------------------------------------------------------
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
.n:
    test byte [ffe_set], FFS_STILL
    jnz .place
.s:
    push cx
    mov al, [ffe_in]
..@ffe_t_phys0:
    call ffp_step
..@ffe_t_phys1:
    cmp word [ffs_nev], 0       ; (events: what they sound like, for the
    je .quiet                   ; frame to hand on)
    call ffe_sfxev
.quiet:
    pop cx
    test cl, 1                  ; (the last image's second half, when the beam
    jz .nsec                    ; allows: a look every second step - 67)
    push cx
    call ffe_sec
    pop cx
.nsec:
    loop .s
.place:
    ; A LONG IMAGE (FLIPPER-SPEC 24): its steps ended more than a refresh
    ; after the last present (half a refresh, with an image a refresh) -
    ; three or four strikes. What can wait an image waits: the pole's turn
    ; (below), the palette's cycles (FFE_FRAME), the props' walk, the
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
    jc .lng
    mov dx, [ffe_k + FFK_REFP]
    test byte [ffe_set], FFS_RATE2
    jz .l1
    shr dx, 1
.l1:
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
%if FF_TABLE = 2
    call ffk_where              ; -> [ffe_hide], SI = the place
%else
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
%endif
.pl:
    mov ax, [si]
    mov [ffe_x], ax
    mov ax, [si + 2]
    mov [ffe_x + 2], ax
    mov ax, [si + 4]
    mov [ffe_y], ax
    mov ax, [si + 6]
    mov [ffe_y + 2], ax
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
    call ffe_trav               ; BX = its direction, AX = its length
    mov [ffe_spd], al
    mov cx, ax
    mov al, bl                  ; (the nearest of the 8 blur directions)
    add al, 4
    shr al, 1
    shr al, 1
    shr al, 1
    and al, 7
    mov [ffe_bdir], al
    cmp byte [ffe_long], 0      ; A LONG IMAGE: the pole's turn (twelve
    je .turn                    ; multiplies, 4k clocks) waits, and the next
    mov byte [ffe_rpend], 1     ; image turns it by the travel of both
    jmp ffe_pick
.turn:
    mov ax, cx
    cmp byte [ffe_rpend], 0
    je .t1
    mov ax, [ffs_x + 1]         ; (the travel since the pole last turned)
    sub ax, [ffe_rox]
    mov dx, [ffs_y + 1]
    sub dx, [ffe_roy]
    call ffe_trav
.t1:
    shl bx, 1
    add bx, [ffe_l + FFL_TRIG]
    mov cx, [bx + FFG_NORMX]
    mov [ffe_rtx], cx
    mov cx, [bx + FFG_NORMY]
    mov [ffe_rty], cx
    mov bx, 163                 ; the turn: distance / radius 8, in 1024ths of
    mul bx                      ; a turn = units x 1024 / (2 pi x 8) = x 20.4
    mov cl, 3
    shr ax, cl
    and ax, 1023
    mov bx, ax
    shl bx, 1
    add bx, [ffe_l + FFL_TRIG]
    mov cx, [bx + FFG_SIN]
    mov [ffe_rs], cx
    add ax, 256
    and ax, 1023
    mov bx, ax
    shl bx, 1
    add bx, [ffe_l + FFL_TRIG]
    mov cx, [bx + FFG_SIN]
    mov [ffe_rc], cx
    call ffe_roll
    call .rolled
    jmp ffe_pick
.still:
    mov byte [ffe_spd], 0
    call .rolled
    jmp ffe_pick
.rolled:                        ; the pole is as the ball's place has it
    mov byte [ffe_rpend], 0
    mov ax, [ffs_x + 1]
    mov [ffe_rox], ax
    mov ax, [ffs_y + 1]
    mov [ffe_roy], ax
    ret

; ffe_trav - AX, DX = a travel in whole units: BX = its direction, 64ths of
; a turn; AX = its length by the model's measure (the greater + 3/8 of the
; lesser), 60 at most (a cut: a serve, a wormhole). Clobbers CX, DX
ffe_trav:
    mov [ffe_dx], ax
    mov [ffe_dy], dx
    call ffp_dir64
    push ax
    mov ax, [ffe_dx]
    or ax, ax
    jns .ax
    neg ax
.ax:
    mov dx, [ffe_dy]
    or dx, dx
    jns .ay
    neg dx
.ay:
    cmp ax, dx
    jae .m
    xchg ax, dx
.m:
    mov bx, dx
    shl dx, 1
    add dx, bx
    mov cl, 3
    shr dx, cl
    add ax, dx                  ; AX = units travelled
    cmp ax, 60
    jbe .sp
    mov ax, 60
.sp:
    pop bx
    ret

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
    call ffp_step
    pop di
    pop si
    push si
    push ds
    pop es
    mov si, ffs_x
    mov cx, FFE_TSNAP / 2
    rep movsw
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
%if FF_TABLE = 2
    mov [ffs_fside + 6], ax
%else
    mov [ffs_cool_hole], ax
    mov [ffs_cool_worm], ax
%endif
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
    mov ax, [ffe_av]
    mov [ffe_tlog + bx + 4], ax
    mov al, [ffe_vup]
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
%if FF_TABLE = 1
%include "ffrules.inc"
%else
%include "ffk640r.inc"
%endif

%if FF_TABLE = 1                ; EVENT HORIZON'S OWN (640K's: ffk640p.inc)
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

%endif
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

; ffe_zone - DI = a line, BX = the card's FFC_DESC: AX = the line the view
; goes to for it by the camera's rule 3 - the nearest that has DI in the zone,
; brought to a whole row and kept inside top..bottom; the view's own line
; when DI is in the zone already. (ffe_camera's, and attract's leave for the
; plunger: ffattr.inc.) Clobbers CX
ffe_zone:
    mov ax, di
    sub ax, [ffe_cam]           ; AX = where the line is in the view
    mov cx, [bx + FFP_ROWL]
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
.r1:
    cmp word [ffe_since], 0FFFFh ; images since the camera last moved
    je .s1
    inc word [ffe_since]
.s1:
    mov di, [ffe_bcy]           ; DI = the line (step 2)
    mov ax, di
    xchg ax, [ffe_prevl]
    sub ax, di
    neg ax
    mov [ffe_dl], ax            ; (lines it moved this image: the path's speed)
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
    call ffe_cliptgt            ; CF = 1: the ordinary camera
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
    je .vgame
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
    mov ax, [ffe_dl]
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
.vgame:
    mov ax, [ffs_vy]
    mov dl, ah
    or ax, ax
    jns .vg1
    neg ax
.vg1:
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
%ifdef FF_TEST
    or byte [ffe_tcf], 1
%endif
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
ffe_kprev2: db 0
ffe_caln:   db 0
    align 2, db 0
ffe_cal:    dw 0                ; the speed test's time, PIT counts (ffe_speed)
    align 2, db 0
ffe_sfx:    dw 00FFh            ; the frame's effect (low) and priority
ffe_mus:    dw 0FFFFh           ; ...and its music: a sting (low), a cut
ffq:        times FFQ_SIZE db 0         ; the card's FFC_KONST (ffphys.inc)
ffo:        times FFO_SIZE db 0         ; FFC_PROPS' fixed part
FFP_MAXEV   equ 24                      ; events a step may raise
%if FF_TABLE = 2
%include "ffk640d.inc"
%else
FFE_TSNAP   equ 40                      ; the model's snapshot, bytes
; --- the model's state (ffsim.Sim's fields). Its snapshot first, in the
; model's order: x, y, vx, vy, level, state, fp[3], score, drops, gate, ball,
; mode, locks, mult. ffp_reset zeroes ffs_z0..ffs_z1
ffs_z0:
ffs_x:      dd 0
ffs_y:      dd 0
ffs_vx:     dw 0
ffs_vy:     dw 0
ffs_level:  dw 0
ffs_state:  dw 0
ffs_fp:     dw 0, 0, 0
ffs_score:  dd 0
ffs_drops:  dw 0
ffs_gate:   dw 0
ffs_ball:   dw 0
ffs_mode:   dw 0
ffs_locks:  dw 0
ffs_mult:   dw 0
ffs_t:      dd 0
ffs_timer:  dw 0
ffs_drop_t: dw 0
ffs_fw:     dw 0, 0, 0
ffs_fd:     dw 0, 0, 0
ffs_fside:  dw 0, 0, 0
ffs_fcap:   dw 0, 0, 0
ffs_keys:   dw 0
ffs_lastkeys: dw 0
ffs_charge: dw 0
ffs_reg:    dw 0
ffs_cool_hole: dw 0
ffs_cool_worm: dw 0
ffs_worm_to: dw 0
ffs_hole_serve: dw 0
ffs_ejects: dw 0
ffs_spin_v: dw 0, 0
ffs_spin_a: dw 0, 0
ffs_moon:   dw 0
ffs_nudge_cool: dw 0
ffs_hitdrop: dw 0
ffs_reverts: dw 0
ffs_lanes:  dw 0
ffs_lock_lit: dw 0
ffs_hole_lit: dw 0
ffs_mode_t: dw 0
ffs_next_mode: dw 0
ffs_kickback: dw 0
ffs_save_t: dw 0
ffs_tilt_m: dw 0
ffs_tilted: dw 0
ffs_orb_side: dw 0
ffs_orb_t:  dd 0
ffs_last_orbit: dw 0
ffs_bonus:  dw 0
ffs_last_bonus: dd 0
ffs_bonus_hold: dw 0
ffs_skill_t: dw 0
ffs_skill_lane: dw 0
ffs_hawk:   dw 0
ffs_saved:  dw 0               ; 1: this ball was served by a ball save
ffs_nev:    dw 0
ffs_ev:     times 2 * FFP_MAXEV db 0
ffs_z1:
%endif
; the port's scratch (locals of the model's methods)
ffp_qx:     dd 0
ffp_qy:     dd 0
ffp_x0:     dd 0
ffp_y0:     dd 0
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
ffp_was:    dw 0
ffp_kk:     dw 0
ffp_dx:     dw 0
ffp_dy:     dw 0
ffp_be:     dw 0
ffp_bk:     dw 0
ffp_i:      dw 0
ffp_i2:     dw 0
ffp_F:      dw 0
ffp_rx:     dw 0
ffp_ry:     dw 0
ffp_c:      dw 0
ffp_s:      dw 0
ffp_u:      dw 0
ffp_wv:     dw 0
ffp_aw:     dw 0
ffp_hit:    dw 0
ffp_depth:  dw 0
ffp_du:     dw 0
ffp_dxw:    dw 0
ffp_dyw:    dw 0
ffp_wk:     dw 0
ffp_vsx:    dw 0
ffp_vsy:    dw 0
ffp_rvx:    dw 0
ffp_rvy:    dw 0
ffp_vn:     dw 0
ffp_vn0:    dw 0
ffp_j:      dw 0
ffp_arg:    dw 0
ffp_mul:    dw 0
ffp_k:      db 0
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
ffp_xs:     dd 0, 0             ; where a second half-move began
ffp_xl:     dd 0, 0             ; where ffp_move's leave began
ffp_mband:  dw 0, 0             ; the lines the moon's eight places cover
ffp_dragm:  dw 0                ; 1 << DRAG_SH
ffp_tleft:  dw 0FFFFh           ; steps until the rules' clocks must be read
ffp_tdue0:  dw 0FFFFh           ; ... as it was set (ffrules.inc)
ffp_a:      dw 0
ffp_ntb:    times FFE_NFL dw 0          ; each flipper's faces' normals, by its place
ffp_nfi:    dw 2 * FFE_NFL         ; ffp_nfill: the flipper (x 2) and the place it
ffp_nfp:    dw 0                ; makes next (ffp_setup starts it)
ffp_fany:   dw 0, 0             ; the lines any flipper's box covers
ffp_fbox:   times 4 * FFE_NFL dw 0 ; each box from its pivot: x lo, hi, y lo, hi
ffp_wcl:    times FFE_NFL dw 0  ; a capped stroke's rate (ffp_flipper_cap)
ffp_fband:  times 4 * FFE_NFL dw 0 ; each box: lines lo, hi, columns lo, hi
ffp_ftab:   dw ffo + FFO_FLIP, ffo + FFO_FLIP + FFF_SIZE, ffo + FFO_FLIP + 2 * FFF_SIZE
%if FFE_NFL = 4
            dw ffo + FFO_FLIP + 3 * FFF_SIZE
%endif
ffp_r160:                       ; row x 160, the collision map's row address
%assign ffp_i_ 0
%rep 300
    dw ffp_i_ * 160
%assign ffp_i_ ffp_i_ + 1
%endrep
ffp_rcl:    times 256 db 0      ; the class of each region id (FFRC_*)
ffp_rowf:   times 300 db 0      ; rows the gate's patch (1), the bank (2) are on
ffp_rowt:   times 2048 db 0     ; the row of a place (ffp_setup)
ffp_half:   db 0
ffp_mat:    db 0
ffp_mr:     db 0
; the real ball's image
ffe_ox:     dw 0
ffe_oy:     dw 0
ffe_dx:     dw 0
ffe_dy:     dw 0
ffe_rtx:    dw 0
ffe_rty:    dw 0
ffe_rc:     dw 0
ffe_rs:     dw 0
ffe_in:     db 0
ffe_hide:   db 0
ffe_long:   db 0                ; a long image (ffe_play)
ffe_plrel:  dw 0                ; the charge the plunger was let go at
                                ; (ffphys.inc), until its way back is shown
ffe_plt:    dw 0                ; ...and that step
%ifdef FF_TEST
ffe_bmy:    dw 0                ; the ball's line as the camera had it
%endif
ffe_kmid:   db 0                ; the frame waited for its first rise
ffe_kel:    dw 0                ; ffe_passed's count, for ffe_kwait
ffe_rpend:  db 0                ; the pole's turn is owed
ffe_rox:    dw 0                ; where the ball was when the pole last turned
ffe_roy:    dw 0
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
ffe_dbud:   dw 0                ; the last budget given (the host reads it)
ffe_dleft:  dw 0                ; PIT counts the frame has left for the display
ffe_sptr:   dw 0, 0, 0, 0       ; ffe_skillpic: the three cells, the arrow
ffe_spic:   times 128 db 0      ; ...and the eight rows it sends
ffe_dpend:  db 0                ; lines to send: 1 the score, 2 and 4 the text
    align 2, db 0
ffe_msg:    db 0                ; the message showing (0FFh: none)
ffe_clipq:  db 0                ; a clip to START (0FFh: none): a step asked
                                ; for it with no ball moving (ffe_clipreq)
ffe_clip:   db 0                ; THE CLIP SHOWING (FFCL_*; 0FFh: none).
                                ; (Adjacent: the camera reads the two as a word)
ffe_clipwant: db 0              ; ...one waiting for the ball to stop (the
                                ; tilt's; 0FFh: none)
ffe_robj:   db 0                ; the objective the status page's turn began on
ffe_creq:   db 0                ; the clip a step's events ask for (ffe_sfxev)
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
ffe_clipqt: dw 0                ; [ffe_clipq]'s first step, the model's clock
ffe_clipt0: dw 0                ; the showing clip's first step
ffe_clipn:  dw 0                ; ...its frames
ffe_clipk:  dw 0                ; ...and how many are to have been decoded by
                                ; now (FFV_DSHOW's CX; 0 with no clip)
ffe_clipkd: dw 0                ; ...as the module was last asked for them
ffe_ctp:    dw 0, 0             ; the clip's camera: the places (ffe_cliptgt)
ffe_ctn:    dw 0
ffe_ctb:    dw 0                ; ...the best line, and how far it is
ffe_ctd:    dw 0
ffe_ctlo:   dw 0
ffe_mwl:    db 0                ; the song last handed to the spine as wanted
    align 2, db 0
ffe_csong:  db 0                ; an event's own song, wanted (0FFh: none)...
    align 2, db 0
ffe_cend:   dw 0                ; ...until this step of the model's clock
ffe_dsecs:  dw 0                ; a mode's seconds left, as the display has them
ffe_dbar:   dw 0                ; ...and its clock's dots lit
ffe_rotl:   dw 0                ; THE TIME into the objective's and the status
ffe_rot:    dw 0                ; page's turn (PIT counts; ticks of 65,536);
ffe_rot4:   dw 0                ; where the page's begins; the turn's length
ffe_rot6:   dw 0                ; (ticks)
ffe_dline:  times FFW_COLS + 2 db 0
ffe_num:    times 14 db 0       ; a number in figures (ffe_fmt)
ffe_pfp:    times FFE_NFL dw 0  ; where each flipper was when its pose was
ffe_pose:   times FFJ_MAXSPR dw 0 ; worked out; the pose each sprite is shown in
ffe_pt:     times FFJ_MAXSPR db 0 ; frames a prop is still shown struck
ffe_page:   times FFJ_MAXSPR db 0 ; images a sprite's change has been due, + 1
ffe_ptru:   times FFJ_MAXSPR db 0 ; ...and the pose it is due
ffe_cls:    times FFJ_MAXSPR db 0 ; its class (FFJC_*)
ffe_meets:  times FFJ_MAXSPR db 0 ; its box meets another's (FFJD_MEETS)
ffe_kind:   times FFJ_MAXSPR db 0 ; what moves it (FFJD_KIND, FFJD_A)
ffe_ka:     times FFJ_MAXSPR db 0
ffe_wl:     times 8 db 0        ; the wanted shot's lamps, as the last walk had
ffe_wln:    db 0, 0             ; them
ffe_btog:   db 0                ; the blink turned this image
ffe_wput:   db 0                ; images running a full walk has been put
                                ; off (ffe_props: FFE_LMAX at most)
ffe_lrun:   db 0                ; images running that were called long
                                ; (ffe_play: FFE_LMAX at most)
ffe_lonly:  db 0                ; ffe_props: a long image, the blink alone
ffe_oq:     db 0                ; the props' loop: only those that count
ffe_spi:    db 0FFh, 0FFh       ; the spinners' sprites, the hole's
ffe_holes:  db 0FFh
ffe_pli:    db 0FFh             ; the plunger's sprite
ffe_scn:    db 0                ; frames a scoop is shown sprung (FFJD_C)
ffe_sci:    db 0FFh, 0FFh       ; the scoops' sprites
            align 2
ffe_flmin:  dw 0                ; the step the first flash ends
ffe_pq:     times FFW_MAXQ + 1 db 0 ; the sprites waiting
ffe_pqn:    db 0
%if FF_TABLE = 2
ffe_ol:     times FFJ_MAXSPR db 0 ; (640K's chips are 24 by themselves)
%else
ffe_ol:     times 24 db 0       ; the props that are not lamps
%endif
ffe_oln:    db 0
            align 2
ffe_qw:     dw 0
ffe_wlate:  dw 0                ; walks put off
ffe_evc:    times FFEV_LAST + 1 db 0 ; what an event's code reaches (ffe_sfxev)
ffe_lspr:   times FFJ_NLAMP db 0FFh ; each lamp's sprite
ffe_litp:   times FFJ_NLAMP db 0FFh ; ...and its answer at the last walk
ffe_wcost:  times FFJ_MAXSPR dw 0 ; a sprite's whole commit, PIT counts
ffe_wcl:    times FFW_MAXC db 0 ; the wheel's candidates (80h: committed)...
ffe_wcp:    times FFW_MAXC db 0 ; ...and the pose each is due
ffe_wcn:    db 0
ffe_promo:  db 0
ffe_pdirty: db 0                ; the walk is to be made whatever the hash
ffe_wcal:   db 0                ; calibrated
ffe_wpass:  db 0
ffe_wfree:  db 0
ffe_wn:     db 0
ffe_bk:     db 0                ; the blink's phase
ffe_flact:  db 0                ; a flash is counting
            align 2
ffe_sig:    dw 0                ; the hash of what the poses read
ffe_bkt:    dw 0                ; the step the blink last turned at
ffe_blinkn: dw 0                ; steps it stays (FFJ_BLINK)
ffe_pby:    dw 0                ; the ball's line, the last walk
ffe_pbx:    dw 0                ; ...and its x
ffe_wx0:    dw 0                ; the ball's bytes across, with FFW_BALL
ffe_wx1:    dw 0
ffe_ix0:    dw 0                ; a sprite's bytes across (ffe_inview)
ffe_ix1:    dw 0
ffe_wb0:    dw 0                ; the ball's lines, with FFW_BALL either side
ffe_wb1:    dw 0
ffe_wv0:    dw 0                ; the view's
ffe_wv1:    dw 0
ffe_hf:     db 0                ; THE HALF-STEP (FLIPPER-SPEC 67), still to do:
                                ; 1 the view, 2 the ball's second box
ffe_two:    db 0                ; the image composed two boxes
ffe_ct:     dw 0                ; its composes began, counts from the present
ffe_hd:     dw 0                ; the lines its half-step left to go
ffe_mx:     dw 0                ; the ball's place halfway
ffe_my:     dw 0
ffe_bo:     dw 0                ; the box's: not before this...
ffe_bc:     dw 0                ; ...nor, until the beam has passed, after this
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
ffe_lit:    times FFJ_NLAMP db 0 ; the lamps (ffe_lamps)
ffe_flon:   times FFJ_NLAMP db 0 ; a lamp is flashing...
ffe_fl:     times FFJ_NLAMP dw 0 ; ...until this step
ffe_nspr:   dw 0                ; sprites, and twice that
ffe_nspr2:  dw 0
ffe_drv:    dw 0                ; FFJ_DRV, here
ffe_pdrops: dw 0                ; the drop bank as the props last showed it
ffe_pact:   db 0                ; a struck prop is counting its frames down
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
ffe_prevl:  dw 0                ; the line, the image before
ffe_dl:     dw 0                ; ...and the lines it moved this image
ffe_av:     dw 0                ; the ball's speed, 1/256 line an image
ffe_on:     dw 0                ; where the ball is in the view
ffe_since:  dw 0                ; images since the camera last moved...
ffe_cdir:   db 0                ; ...and which way (1 down, 0FFh up; 0: never)
ffe_vup:    db 0                ; the ball is going up (the top bit)
ffe_must:   db 0                ; the edge's step, or the chase's (steps 6, 7)
%ifdef FF_TEST
ffe_tcf:    db 0, 0             ; (the camera's log: 1 a ball in play, 2 a
ffe_tct:    dw 0                ; clip's line - and the line)
ffe_goal:   dw 0                ; (where THE MOVE is going; else the view)
%endif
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
%if FF_TABLE = 2
FFP_NTSZ    equ 8 * 832         ; (640K's four: 163 + 163 + 221 + 191 today)
%else
FFP_NTSZ    equ 8 * 544         ; the faces' normals: 8 bytes a place, 163 +
%endif
ffp_ntab:   times FFP_NTSZ db 0 ; 163 + 206 places today (FLIPPER-SPEC 37)
ffe_head:   times FFE_HEADSZ db 0       ; the table's head (the spine reads it)
%ifdef FF_TEST
FFE_TBATCH  equ 256 / FF_TABLE  ; (640K's snapshot is over twice as long)
ffe_tin:    times FFE_TBATCH db 0
ffe_tlog:   times FFE_TBATCH * FFE_TSNAP db 0
%endif
ffe_end:
