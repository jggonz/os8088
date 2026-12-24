; =============================================================================
; os8088 - apps/flipper/ffescs.inc - WHAT ESCAPEMENT SOUNDS LIKE (FLIPPER-SPEC 115.2):
; which effect an event has, the seven noises no event makes, which song plays, and in
; which FITTING. The music and the map are esc/music's (EMUSIC.md, "What the engine does");
; the stings that are always one event's are the file's (FFU_EVM).
;
; THE CUT AND THE FITTING GO IN ONE FRAME'S ANSWER ([ffe_mus], [ffe_fit]: FFE_FRAME's SI
; and AH), and the spine takes the fitting first. So they cannot come apart; and there is
; no wrong pair to be had (ffescb.inc FFZM_NFIT).
; =============================================================================
; the frame's cut (FFE_FRAME's SI, high; ffabi.inc FFUC_*): + a song
FFZU_CUT    equ FFUC_CUT        ; at once; or, while a sting plays, when that is over
FFZU_NOW    equ FFUC_CUT | FFUC_NOW ; at once, whatever plays
FFZU_STOP   equ FFUC_CUT | FFUC_STOP ; ...to silence, as FFZU_CUT

; ffzs_sfx - FFTH_SFX: event AH, argument AL; DX = its effect and priority. A family's
; (sfx.map's NAME<k>+) is the argument's. Clobbers BX
ffzs_sfx:
    test dh, 80h
    jz .one
    add dl, al
    and dh, 7Fh
    ret
.one:
    cmp ah, FFEV_LAUNCH         ; the first launch of a game has a sound of its own
    jne .r
    cmp word [ffs_clip], FFZC_STOPPED
    jne .r
    mov bx, [ffe_l + FFL_SFX]
    mov dx, [bx + 2 * (FFEV_LAST + 1 + FFZE_STOPPED)]
.r:
    ret

; ffzs_event - AH = an event, AL its argument (FFTH_EVENT, after ffzw_event): what it does
; to the music. While midnight runs the box says nothing. Keeps AX, SI; clobbers BX, DX
ffzs_event:
    cmp ah, FFEV_OVER
    je .over
    cmp ah, FFEV_GRAB
    jb .r
    cmp ah, FFEV_TURNBACK
    ja .r
    je .back
    cmp ah, FFEV_MIDNIGHT
    je .mid
    cmp ah, FFEV_RUNS
    je .ends
    cmp ah, FFEV_MISSED
    je .ends
    cmp ah, FFEV_SONG           ; (the box may be asked at midnight too: it is the
    jne .nsong                  ; song after that)
    mov [ffzw_last], al
.nsong:
    cmp word [ffs_mid], 0
    jne .r
    cmp ah, FFEV_GRAB
    je .grab
    cmp ah, FFEV_SONG
    je .song
    cmp ah, FFEV_SONGEND
    jne .r
    mov byte [ffe_fit], FFZM_UNDER ; (heard at the next bar)
.r:
    ret
.grab:                          ; the box is silent while it is asked
    mov byte [ffe_mus + 1], FFZU_STOP
    ret
.song:
    mov byte [ffe_fit], FFZM_PLAY
    mov dl, al
    jmp short .cut
.mid:                           ; over the job's own sting, dressed as the song last chosen
    mov dl, [ffzw_last]
    mov [ffe_fit], dl
    mov word [ffe_mus], 00FFh | (FFZU_NOW | FFZM_MIDNIGHT) << 8
    ret
.ends:                          ; (their stings are the file's: the cut waits for them)
    mov byte [ffe_fit], FFZM_UNDER
    mov dl, [ffzw_last]
.cut:
    or dl, FFZU_CUT
    mov [ffe_mus + 1], dl
    ret
.back:                          ; the song last chosen, backwards
    mov dl, [ffzw_last]
    add dl, FFZM_BACK0
    mov [ffe_mus], dl
    ret
.over:
    mov byte [ffe_fit], FFZM_UNDER
    mov byte [ffe_mus + 1], FFZU_CUT | FFZM_ATTRACT
    cmp byte [ffzw_beat], 0     ; (ffzw_event's, of the same event)
    je .r
    mov byte [ffe_mus], FFZM_BEST
    ret
%if FFZM_ATTRACT > FFUC_STOP || FFZM_NFIT != 3 || FFZM_CLOCK
 %error "ffzs_event's songs"
%endif

; ffzs_flip - FFTH_FLIPDN: a flipper's key went down, BX = 2 x FFSO_*, AH the keys that did.
; One key is two flippers: the sound is the high one's when that one is in the view and the
; one at the foot is not. (Both keys at once: the right one's)
ffzs_flip:
    push ax
    push cx
    push si
    mov si, ffo + FFO_FLIP + 2 * FFF_SIZE + 5 ; (a pivot's y, whole units: `top`...
    test ah, FFI_RIGHT
    jz .l
    mov bx, 2 * FFSO_FLIPR
    mov si, ffo + FFO_FLIP + 3 * FFF_SIZE + 5 ; ...and the owl's)
.l:
    push bx
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [ffo + FFO_FLIP + 5]
    call .in
    ja .low
    mov ax, [si]
    call .in
    jbe .low
    pop bx
    add bx, 2 * (FFZE_TOP - FFSO_FLIPL)
    push bx
.low:
    pop bx
    pop si
    pop cx
    pop ax
    jmp ffe_ownfx
.in:                            ; AX = a place: "above" by the flags, it is in the view
    call ffe_yline
    sub ax, [ffe_cam]
    jle .no
    mov cx, [bx + FFP_VIEW]
    cmp cx, ax
    ret
.no:
    cmp ax, ax
    ret
%if FFZE_CLAW - FFZE_TOP != FFSO_FLIPR - FFSO_FLIPL
 %error "ffzs_flip adds the same for either key"
%endif

; -----------------------------------------------------------------------------
; ffzs_sound - FFTH_MUSWANT, once a frame: the shaft as it winds, once in sixteen steps,
; higher as it is pulled; a joint of the rail for each 24 units of the way up its piece.
; They give way to what the frame's events have asked for. Clobbers all but DS
; -----------------------------------------------------------------------------
FFZS_JOINT  equ 24 * 256
ffzs_sound:
    cmp byte [ffe_attr], 0
    je .game
    jmp ffzq_image              ; (attract's clock: ffescq.inc)
.game:
    mov ax, [ffs_state]
    cmp al, FFST_RAIL
    je .rail
    mov word [ffzw_joint], 0
    cmp al, FFST_WAIT
    jne .r
    mov bx, [ffs_charge]
    dec bx
    js .r
    mov ax, bx
    and al, 15                  ; is one of the last frame's steps the first of sixteen?
    cmp al, FFZS_STEPS
    jae .r
    and bl, 0F0h
    inc bx                      ; BX = the pull at it
    mov cx, [ffq + FFQ_PULL_MAX]
    cmp bx, cx
    jae .r
    mov ax, 28                  ; its strength, 0 to 112, in fours...
    mul bx
    div cx
    mov cl, 3
    shl al, cl                  ; ...over the priority (FFE_FRAME's BH)
    mov ah, al
    mov bx, 2 * FFZE_WIND
    jmp short .ask
.rail:                          ; the segments of its piece below the ball, and its place
    mov cx, [ffs_seg]
    xor bx, bx
    mov al, 0
%macro FFZS_FIRST 1             ; CX in a piece that begins higher: AL = there
    cmp cl, [ffo + FFO_%1]
    jb %%n
    mov al, [ffo + FFO_%1]
%%n:
%endmacro
    FFZS_FIRST PUP
    FFZS_FIRST PLEFT
    FFZS_FIRST PRIGHT
    sub cl, al                  ; CX = how many
    mov ah, FFZ_SEGSZ
    mul ah
    mov si, [ffe_l + FFL_PROPS]
    add si, ax
    mov ax, [ffs_s]
    xor dx, dx
    jcxz .sum
.s:
    add ax, [si + FFO_SEGS + FFZS_LEN]
    adc dx, 0
    add si, FFZ_SEGSZ
    loop .s
.sum:
    mov cx, FFZS_JOINT
    div cx
    inc ax
    mov cx, ax
    xchg ax, [ffzw_joint]
    or ax, ax
    jz .r                       ; (it has just got on)
    cmp ax, cx
    je .r
    xor ah, ah
    mov bx, 2 * FFZE_JOINT
.ask:                           ; the effect BX, AH its strength, when nothing as high is asked
    add bx, [ffe_l + FFL_SFX]
    mov dx, [bx + 2 * (FFEV_LAST + 1)]
    cmp dh, [ffe_sfx + 1]
    jbe .r
    or dh, ah
    mov [ffe_sfx], dx
.r:
    ret
FFZ_SEGSZ   equ 16
FFZS_STEPS  equ 4               ; the model's steps a frame (STEPS)
%if FFO_SEGS + 30 * FFZ_SEGSZ != FFO_BOBP
 %error "a segment of the rail is of another size"
%endif
