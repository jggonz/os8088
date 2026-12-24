; =============================================================================
; os8088 - apps/flipper/ffescw.inc - WHAT ESCAPEMENT's DISPLAYS SHOW (FLIPPER-SPEC 115.1):
; which page, the messages, the figures, the clips, and when each is over. The rule in
; words is there; esc/eshow.py is the same rule in Python, which tests/flipper/ffs3.py
; holds this to, image by image. Its clock is the model's steps, so a pause stops it.
; ffpages.inc draws the pages.
;
; The web page (web/tables/escapement/table.js) shows the same by the same rule.
;
; ONE CANVAS FOR BOTH DISPLAYS. One message is up, with what is to follow it; else the page
; the game's state has.
; =============================================================================
%define FFG_VAL ffzw_val
%define FFG_SLOT ffzw_slot
FFG_LONG    equ FFWV_BALL
FFG_WORDS   equ FFWV_JOB
FFZW_LEAST  equ 5000            ; counts: the dearest thing on a page
%define FFG_BIGPIC              ; (its pictures are up to 24 rows of 8 bytes)
%include "ffpages.inc"
%include "ffshow.inc"

FFZW_PAGE   equ 0               ; a message: its page, its rank,
FFZW_RANK   equ 1
FFZW_LEFT   equ 2               ; the steps it has left (spent while it is up),
FFZW_UP     equ 4               ; ...and has been up,
FFZW_ARG    equ 6               ; the figure it was said with; its high byte, what
FFZW_THEN   equ 7               ; follows it: bits,
FFZW_SIZE   equ 8
FFZW_JOB    equ 1               ; the job she asks for,
FFZW_DROP   equ 2               ; and before that the drop shut ([ffzw_drop] seconds)
FFZW_NONE   equ 0FFh

; ffzw_new - a new game (and the launch): nothing said, nothing kept
ffzw_new:
    push ds
    pop es
    mov di, ffzw_z0
    mov cx, (ffzw_z1 - ffzw_z0) / 2
    xor ax, ax
    rep stosw
    dec ax
    mov [ffzw_m + FFZW_PAGE], al
    mov byte [ffe_fit], FFZM_UNDER
    ret

; ffzw_ask - a step's events are done (FFTH_ASK): AL = the clip its hold is for, when it
; has just begun
ffzw_ask:
    mov al, [ffs_clip]
    mov ah, al
    xchg ah, [ffzw_clip0]
    cmp ah, al
    je .n
    mov byte [ffzw_rem], 0
    dec ax                      ; (none: 0FFh)
    ret
.n:
    mov al, 0FFh
    ret

; ffzw_clipq - a clip shows (FFTH_CLIPQ): CF = 1, it ends now; ZF = 1, its last frame
; stays when it is past it. It ends with its hold, but the box's and the game's end at
; their own last frame; time running back goes round and round; and a hold that midnight,
; or the tower, had stopped on its first step has its own clip when that is over
ffzw_clipq:
    mov al, [ffs_clip]
    or al, al
    jz .end
    dec ax
    cmp al, [ffe_clip]
    jne .other
.same:
    cmp al, FFZC_LID - 1
    je .own
    cmp al, FFZC_GAMEOVER - 1
    je .own
    cmp al, FFZC_RUN - 1        ; (the mouse the run took was the last she wanted: that is
    je .run                     ; said before the ball is out, from the ninth frame on)
    cmp al, FFZC_BACK - 1
    jne .stay
    ; the loop: eleven frames, rate x 11 / 12 steps, what is over kept in twelfths
    mov ax, [ffe_rate]
    mov cx, 11
    mul cx
    mov cl, [ffzw_rem]
    add ax, cx
    mov cl, 12
    div cx                      ; AX = its steps, DX the twelfths over
    mov cx, [ffs_t]
    sub cx, [ffe_clipt0]
    cmp cx, ax
    jb .stay
    mov [ffzw_rem], dl
    add [ffe_clipt0], ax
    mov al, FFZC_BACK - 1
    xor ah, ah
    FFE_VCALL FFV_DCLIP
.stay:
    cmp al, al                  ; (ZF = 1, CF = 0)
    ret
.own:
    or al, 1                    ; (ZF = 0, CF = 0)
    ret
.run:
    mov cl, [ffzw_m + FFZW_PAGE]
    cmp cl, FFWP_OCLOCK
    je .run1
    cmp cl, FFWP_OCLOCK2
    jne .stay
.run1:
    mov ax, [ffe_rate]          ; eight twelfths of a second
    shl ax, 1
    xor dx, dx
    mov cx, 3
    div cx
    neg dx
    adc ax, 0
    mov cx, [ffs_t]
    sub cx, [ffe_clipt0]
    cmp cx, ax
    jb .stay
.end:
    stc
    ret
.other:                         ; AL = the clip of the hold that goes on: from as many
    mov [ffe_clip], al          ; steps ago as it has gone, which its own clock says
    push ax
    xor ah, ah
    FFE_VCALL FFV_DCLIP
    mov [ffe_clipn], ax
    mov ax, [ffq + FFQ_HOLD_BOX]
    add ax, [ffzw_wake]
    sub ax, [ffs_timer]
    cmp word [ffs_state], FFST_BOX
    je .gone
    mov bx, [ffe_l + FFL_KONST] ; (the run's: it is on its first leg)
    mov ax, [bx + FFQ_UNDER_LEGS]
    sub ax, [ffs_legn]
.gone:
    neg ax
    add ax, [ffs_t]
    mov [ffe_clipt0], ax
    pop ax
    jmp .same

; =============================================================================
; THE EVENTS: ffzw_event - AH = an event, AL its argument (FFTH_EVENT). Clobbers all but
; AX, SI, DS, SP
; =============================================================================
ffzw_event:
    push ax
    push si
    mov [ffzw_arg], al
    mov bl, ah                  ; (most events of a rally say nothing: one jump)
    xor bh, bh
    shl bx, 1
    call [.tab + bx]
    pop si
    pop ax
.none:
    ret
%macro FFZW_EV 2
 %if FFEV_%1 == ffzw_i
    dw %2
  %assign ffzw_f 1
 %endif
%endmacro
.tab:
%assign ffzw_i 0
%rep FFEV_LAST + 1
 %assign ffzw_f 0
    FFZW_EV LEVER, .lever
    FFZW_EV SLIP, .slip
    FFZW_EV UP, .up
    FFZW_EV ROUND, .round
    FFZW_EV TRAP, .trap
    FFZW_EV HUNT, .hunt
    FFZW_EV STRIKE, .strike
    FFZW_EV DROP, .mouse
    FFZW_EV UNDER, .under
    FFZW_EV LATCHED, .latched
    FFZW_EV UNLATCHED, .unlatched
    FFZW_EV MICE, .mice
    FFZW_EV HOOT, .hoot
    FFZW_EV JOB, .job
    FFZW_EV BIRD, .bird
    FFZW_EV MIDNIGHT, .midnight
    FFZW_EV RUNS, .runs
    FFZW_EV MISSED, .missed
    FFZW_EV CAUGHT, .clear
    FFZW_EV SPRING, .spring
    FFZW_EV GRAB, .grab
    FFZW_EV TURNBACK, .clear
    FFZW_EV FORWARD, .forward
    FFZW_EV SAVED, .saved
    FFZW_EV TILTWARN, .warn
    FFZW_EV TILT, .clear
    FFZW_EV OVER, .over
    FFZW_EV SERVE, .serve
    FFZW_EV LAUNCH, .launch
 %if ffzw_f == 0
    dw .none
 %endif
 %assign ffzw_i ffzw_i + 1
%endrep
%if ($ - .tab) != 2 * (FFEV_LAST + 1)
 %error "ffzw_event has two lines for one event"
%endif
; a message: its page, its rank, its half seconds; and what follows it
%macro FFZW_SAY 3-4 0
    mov ax, FFWP_%1 | (%2) << 8
    mov bx, (%3) | (%4) << 8
    jmp ffzw_say
%endmacro
.lever:
    add al, FFWP_RAIL1
    mov ah, 4
    mov bx, 4
    jmp ffzw_say
.slip:
    FFZW_SAY SLIP, 3, 4
.up:
    FFZW_SAY CLIMB, 4, 3
.round:
    FFZW_SAY TOOWL, 4, 3
.trap:
    or al, al
    jz .none                    ; (the box's: the box says it)
    FFZW_SAY CLAW, 4, 3
.hunt:
    cmp al, 1
    ja .hunt2
    FFZW_SAY SIDING, 4, 3
.hunt2:
    cmp word [ffs_song], 0      ; (its points, thousands: twice as many under a song)
    je .hunt3
    or byte [ffzw_arg], 80h
.hunt3:
    FFZW_SAY HUNT, 4, 3
.strike:                        ; (while it still counts)
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_NEED + 2 * 4]
    sub ax, [ffs_did + 2 * 4]
    jle .r
    mov [ffzw_arg], al
    FFZW_SAY TICKS, 3, 3
.mouse:
    call ffzw_val.mice
    mov [ffzw_arg], al
    FFZW_SAY MOUSEP, 4, 3
.under:
    FFZW_SAY UNDER, 3, 3
.latched:                       ; the third mouse may have done the job too: the hour
    mov ax, [ffs_latch_t]       ; first, and then the drop
    add ax, 9
    mov bl, 10
    div bl
    mov [ffzw_drop], al
    mov al, [ffzw_m + FFZW_PAGE]
    cmp al, FFWP_OCLOCK
    je .behind
    cmp al, FFWP_OCLOCK2
    je .behind
    xor bh, bh
    cmp word [ffs_mid], 0
    jne .shut
    mov si, [ffz_night]
    mov ax, [si + FFZN_NEED + 2 * 3]
    cmp [ffs_did + 2 * 3], ax
    jge .shut
    FFZW_SAY AWAY, 7, 4, FFZW_DROP | FFZW_JOB ; (the night wants more than three)
.shut:
    jmp ffzw_latched
.behind:
    or byte [ffzw_m + FFZW_THEN], FFZW_DROP
.r:
    ret
.unlatched:
    FFZW_SAY UNLATCHED, 2, 3
.mice:
    FFZW_SAY MICE, 2, 3
.hoot:
    FFZW_SAY HOOT, 5, 2, FFZW_JOB
.job:
    cmp word [ffs_done], 5      ; (the fifth is midnight's to say)
    jae .r
    mov ah, 10                  ; what it paid: thousands, and the song's twice
    test al, FFZ_ASKED
    jz .paid
    mov ah, 20
.paid:
    cmp word [ffs_song], 0
    je .paid1
    or ah, 80h
.paid1:
    mov [ffzw_arg], ah
    cmp word [ffs_state], FFST_BOX
    je .awake
    mov bx, [ffz_night]
    cmp word [bx + FFZN_BACKS], 1 ; is a turn back handed over with it?
    je .job1
    test byte [ffs_done], 1
    jz .job1
    FFZW_SAY OCLOCK2, 9, 5, FFZW_JOB
.job1:
    FFZW_SAY OCLOCK, 9, 5, FFZW_JOB
.awake:                         ; in the box, where the choice of a song would lie over
    mov al, FFWP_AWAKE          ; it: for as long as the ball is held for it
.wake:
    mov dx, [ffq + FFQ_HOLD_WAKE]
    mov [ffzw_wake], dx
    push dx
    mov ah, 9
    mov bx, FFZW_JOB << 8
    call ffzw_say
    pop word [ffzw_m + FFZW_LEFT]
    ret
.grab:                          ; one that counts and does not end the job
    call .clear
    mov word [ffzw_wake], 0
    cmp word [ffs_mid], 0
    jne .r
    mov bx, [ffz_night]
    mov ax, [bx + FFZN_NEED + 2 * 2]
    cmp [ffs_did + 2 * 2], ax
    jge .r
    mov al, FFWP_BEGUN
    jmp short .wake
.bird:
    FFZW_SAY CATCHSET, 6, 4
.midnight:
    call .clear
    FFZW_SAY MSTART, 9, 4
.runs:
    call .clear
    FFZW_SAY UP, 9, 6, FFZW_JOB
.missed:
    call .clear
    FFZW_SAY AGAIN, 9, 5, FFZW_JOB
.spring:
    FFZW_SAY CAUGHT, 5, 2
.forward:
    FFZW_SAY FORWARD, 4, 3
.saved:
    call .clear
    FFZW_SAY SAVED, 5, 5
.warn:
    FFZW_SAY WARN, 8, 3
.over:                          ; (the engine has the best score later: an image's end)
    mov ax, [ffs_t]
    mov [ffzw_at], ax
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    cmp dx, [ffe_hi + 2]
    jne .ov1
    cmp ax, [ffe_hi]
.ov1:
    jbe .clear
    mov byte [ffzw_beat], 1
.clear:
    mov byte [ffzw_m + FFZW_PAGE], FFZW_NONE
    ret
.serve:
    mov ax, [ffs_t]
    mov [ffzw_at], ax
    mov word [ffzw_turn], 0
    cmp byte [ffzw_m + FFZW_PAGE], FFWP_SAVED
    jne .clear
    ret
.launch:                        ; the first of a game: what she asks for, behind the clip
    call .clear
    cmp word [ffs_clip], FFZC_STOPPED
    jne .r
    ; falls into ffzw_job

; ffzw_job - the job she asks for, two and a half seconds; ffzw_latched - the drop is shut,
; two, and BH = what follows
ffzw_job:
    call ffzw_jobpg
    mov ah, 1
    mov bx, 5
    jmp short ffzw_say
ffzw_latched:
    mov al, [ffzw_drop]
    mov [ffzw_arg], al
    mov ax, FFWP_LATCHED | 7 << 8
    mov bl, 4
    ; falls into ffzw_say

; -----------------------------------------------------------------------------
; ffzw_say - AL = a page, AH its rank, BL its half seconds, BH what follows, [ffzw_arg]: a
; message. The newest takes the place of the one that is up, unless that ranks higher and
; has not been up a second. At midnight there are the strokes, and what must be said
; -----------------------------------------------------------------------------
ffzw_say:
    cmp word [ffs_mid], 0
    je .any
    cmp al, FFWP_MSTART
    je .any
    cmp al, FFWP_WARN
    je .any
    cmp al, FFWP_SAVED
    je .any
    cmp al, FFWP_CAUGHT
    jne .r
.any:
    cmp byte [ffzw_m + FFZW_PAGE], FFZW_NONE
    je .set
    cmp [ffzw_m + FFZW_RANK], ah
    jbe .set
    mov dx, [ffzw_m + FFZW_UP]
    cmp dx, [ffe_rate]
    jb .r
.set:
    mov [ffzw_m], ax
    mov al, bl
    xor ah, ah
    mul word [ffe_rate]
    shr ax, 1
    mov [ffzw_m + FFZW_LEFT], ax
    mov al, [ffzw_arg]
    mov ah, bh
    mov [ffzw_m + FFZW_ARG], ax
    xor ax, ax
    mov [ffzw_m + FFZW_UP], ax
    mov [ffzw_turn], ax
    mov [ffzw_up], al
.r:
    ret
%if FFZW_THEN != FFZW_ARG + 1
 %error "ffzw_say writes the figure and what follows together"
%endif

; =============================================================================
; ffzw_pageq - an image (FFTH_PAGEQ): the clocks, and which page. The display is always
; the table's own: CF = 1, AH = 6
; =============================================================================
ffzw_pageq:
    mov al, [ffs_clip]          ; (a hold that ended with no event: ffzw_ask's)
    mov [ffzw_clip0], al
    mov cx, [ffs_t]
    mov ax, cx
    xchg cx, [ffzw_t]
    sub ax, cx
    FSW_BLINK ffzw_blt          ; CX = the steps since the last image's
    mov ax, [ffe_rate]          ; the turns, sixteen seconds round
%rep 4
    shl ax, 1
%endrep
    mov dx, [ffzw_turn]
    add dx, cx
    cmp dx, ax
    jb .t1
    sub dx, ax
.t1:
    mov [ffzw_turn], dx
    ; the message that is up has so much less left, and then what follows it
    cmp byte [ffzw_up], 0
    je .m1
    cmp byte [ffe_clip], 0FFh
    jne .m1
    cmp word [ffs_state], FFST_FREEZE
    je .m1
    add [ffzw_m + FFZW_UP], cx
    sub [ffzw_m + FFZW_LEFT], cx
    jg .m1
    mov byte [ffzw_m + FFZW_PAGE], FFZW_NONE
    mov word [ffzw_turn], 0
    mov bh, [ffzw_m + FFZW_THEN]
    test bh, FFZW_DROP
    jz .m0
    and bh, ~FFZW_DROP
    call ffzw_latched
    jmp short .m1
.m0:
    or bh, bh
    jz .m1
    call ffzw_job
.m1:
    call ffzw_page              ; -> AL
    mov [ffzw_pg], al
    cmp byte [ffe_clip], 0FFh   ; (behind a clip it is not up yet, and its time not begun)
    je .m2
    mov byte [ffzw_up], 0
.m2:
    mov ah, 6
    stc
    ret

ffzw_draw:                      ; FFTH_PAGE
    ; A TURN WHETHER THERE IS TIME OR NOT is of 8,200 counts: 33k clocks when the image
    ; has none, and it was late. This table's images are fuller than 640K's and it came
    ; ten times as often: here it is one thing's worth, and not begun where the sync is
    ; nearer than that - twice at most (FLIPPER-SPEC 115.5)
    cmp word [ffe_dleft], FFE_OWNLEAST
    jne .turn
    call ffe_wnow
    jc .turn
    mov dx, [ffe_k + FFK_REFP]
    test byte [ffe_set], FFS_RATE2
    jnz .one
    shl dx, 1
.one:
    sub dx, FFZW_LEAST + 800
    cmp ax, dx
    jbe .fits
    inc byte [ffzw_over]
    cmp byte [ffzw_over], 3
    jae .turn
    mov al, 1                   ; (there is more to do)
    ret
.fits:
    mov word [ffe_dleft], FFZW_LEAST
.turn:
    mov byte [ffzw_over], 0
    mov al, [ffzw_pg]
    jmp ffg_run

; ffzw_page - AL = the page; [ffzw_up] = 1: the message's
ffzw_page:
    mov byte [ffzw_up], 0
    cmp byte [ffe_attr], 0      ; (ATTRACT: the show's, as the engine turns them)
    je .n0
.at:
    mov bl, [ffa_pgi]
    xor bh, bh
    mov al, [ffzq_pages + bx]
    cmp al, FFWP_HIGH           ; (no best yet: the name again)
    jne .r
    mov bx, [ffe_hi]
    or bx, [ffe_hi + 2]
    jnz .r
    mov al, FFWP_ATITLE
.r:
    ret
.n0:
    mov dx, [ffs_t]
    sub dx, [ffzw_at]           ; DX = steps since the ball was served, or the game's end
    mov ax, [ffs_state]
    cmp al, FFST_OVER
    je .over
    cmp word [ffs_tilted], 0
    mov ah, FFWP_TILTED
    jne .ah
    cmp al, FFST_WAIT
    je .wait
    cmp al, FFST_BOX
    je .box
    cmp al, FFST_CATCH
    je .catch
.m:
    mov al, [ffzw_m + FFZW_PAGE]
    cmp al, FFZW_NONE
    je .n1
.msg:
    mov byte [ffzw_up], 1
    cmp al, FFWP_JOB1           ; (the job's: as it stands now)
    jb .msg1
    cmp al, FFWP_JOB5
    ja .msg1
    jmp ffzw_jobpg
.msg1:
    ret
.box:
    mov al, [ffzw_m + FFZW_PAGE] ; (that the music wakes comes before the choice)
    cmp al, FFWP_AWAKE
    je .msg
    cmp al, FFWP_BEGUN
    je .msg
    mov al, FFWP_SONG1
    add al, [ffs_pick]
    ret
.catch:
    mov ah, FFWP_CAUGHT
    cmp word [ffs_well], 1
    je .ah
    mov ah, FFWP_TURNBACK
.ah:
    mov al, ah
    ret
.over:                          ; the new best if it is one, the score, the best: four seconds
    mov cx, [ffe_rate]          ; each, round
    shl cx, 1
    shl cx, 1
    mov ax, dx
    xor dx, dx
    div cx                      ; AX = which four seconds it is
    mov cl, 2
    add cl, [ffzw_beat]
    div cl
    mov al, ah                  ; AL = its place in the round
    add al, 3                   ; (of three: with no new best it begins at the second)
    sub al, cl
    mov bx, ffzw_ends
    xlatb
    ret
.wait:                          ; THE BALL WAITS: what is said of one given back; the
    cmp word [ffs_charge], 0    ; opening, by turns, while nothing has happened; else
    jne .hold                   ; what to do. Once the shaft winds, that
    mov al, [ffzw_m + FFZW_PAGE]
    cmp al, FFWP_SAVED
    je .msg
    mov ax, [ffs_score]
    or ax, [ffs_score + 2]
    or ax, [ffs_saved]
    jnz .hold
    cmp word [ffs_ball], 1
    jne .hold
    mov ax, 5
    mul dx
    mov cx, [ffe_rate]          ; 2.4 s each: x 5 / (12 x rate)
    div cx
    xor dx, dx
    mov cx, 12
    div cx
    and al, 3
    cmp al, 3
    je .hold
    add al, FFWP_OPEN1
    ret
.hold:
    mov al, FFWP_HOLD
    ret
.n1:
    mov al, FFWP_STRIKE
    cmp word [ffs_mid], 0
    jne .r2
    mov ax, [ffzw_turn]
    xor dx, dx
    div word [ffe_rate]         ; AL = the second of the sixteen
    cmp word [ffs_song], 0
    je .t
    xor ah, ah                  ; A SONG PLAYS: its page three seconds, and three hers
    mov cl, 6
    div cl
    mov al, FFWP_PLAYING
    cmp ah, 3
    jb .r2
    mov al, FFWP_STAND
.r2:
    ret
.t:                             ; hers six seconds, the job two, hers six, the night's work
    mov cl, al                  ; two
    mov al, FFWP_WORK
    cmp cl, 14
    jae .r2
    mov al, FFWP_STAND
    cmp cl, 6
    jb .r2
    cmp cl, 8
    jae .r2
    ; falls into ffzw_jobpg

; ffzw_jobpg - AL = the page of the job she asks for (the fifth's, when she has none)
ffzw_jobpg:
    mov al, [ffs_ask]
    cmp al, 5
    jb .j
    mov al, 4
.j:
    add al, FFWP_JOB1
    cmp al, FFWP_JOB1 + 2       ; she asks for what must wait when nothing else is left:
    jne .nm                     ; why, then
    cmp word [ffs_song], 0
    je .r
    mov al, FFWP_BEGUN
    ret
.nm:
    cmp al, FFWP_JOB1 + 3
    jne .r
    cmp word [ffs_drops], 0
    jne .r
    mov al, FFWP_AWAY
.r:
    ret

; =============================================================================
; THE FIGURES: ffzw_val - AL = FFWV_* -> DX:AX, or from FFWV_JOB SI = a word
; =============================================================================
ffzw_val:
    xor bh, bh
    mov bl, al
    shl bx, 1
    xor dx, dx
    jmp [.tab - 2 * FFWV_SCORE + bx]
.tab:
    dw .score, .high, .points, .ball, .balls, .did, .need, .hour, .work, .secs, .time, .strokes
    dw .night, .back, .left, .pull, .n, .j, .j, .j, .j, .j, .job, .song, .count, .when
.score:
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    ret
.high:
    mov ax, [ffe_hi]
    mov dx, [ffe_hi + 2]
    ret
.points:                        ; (a hunt's, a job's: thousands, twice that under a song)
    call .n
    mov dx, 1000
    mul dx
    test byte [ffzw_m + FFZW_ARG], 80h
    jz .r
    shl ax, 1
.r:
    ret
.ball:
    mov ax, [ffs_ball]
    ret
.balls:
    mov ax, [ffe_balls]
    ret
.which:                         ; BX = 2 x the page's job, or the one she asks for
    mov al, [ffzw_pg]
    mov bl, 2
    cmp al, FFWP_BEGUN
    je .w1
    inc bx
    cmp al, FFWP_AWAY
    je .w1
    mov bl, al
    sub bl, FFWP_JOB1
    cmp bl, 5
    jb .w1
    mov bl, [ffs_ask]
    cmp bl, 5
    jb .w1
    mov bl, 4
.w1:
    xor bh, bh
    shl bx, 1
    ret
.did:
    call .which
    mov ax, [ffs_did + bx]
    ret
.need:
    call .which
    add bx, [ffz_night]
    mov ax, [bx + FFZN_NEED]
    ret
.hour:
    mov ax, [ffs_hour]
    ret
.work:                          ; 60 x what is done of the five / what they need
    push si
    mov si, [ffz_night]
    xor bx, bx
    xor cx, cx
    xor ax, ax
.wk:
    add ax, [ffs_did + bx]
    add cx, [bx + si + FFZN_NEED]
    inc bx
    inc bx
    cmp bl, 10
    jb .wk
    pop si
.sixty:                         ; 60 x AX / CX
    mov dx, 60
    mul dx
    div cx
    xor dx, dx
    ret
.secs:                          ; the page's clock, tenths -> seconds, rounded up
    mov al, [ffzw_pg]
    cmp al, FFWP_LATCHED        ; (as it was said)
    je .left
    mov bx, [ffz_night]
    mov bx, [bx + FFZN_MID]
    cmp al, FFWP_MSTART         ; (all of it)
    je .s1
    mov bx, [ffs_mid_t]
    cmp word [ffs_mid], 0
    jne .s1
    mov bx, [ffs_song_t]
.s1:
    lea ax, [bx + 9]
    mov cx, 10
    div cx
    xor dx, dx
    ret
.time:
    mov bx, [ffz_night]
    mov ax, [ffs_mid_t]
    mov cx, [bx + FFZN_MID]
    jmp short .sixty
.strokes:
    mov ax, [ffs_strokes]
    ret
.night:
    mov ax, [ffs_night]
    ret
.back:
    mov ax, [ffs_back]
    ret
.left:
    mov al, [ffzw_m + FFZW_ARG]
    xor ah, ah
    ret
.mice:                          ; AX = the mice that are up
    mov bl, [ffs_drops]
    xor ax, ax
%rep 3
    shr bl, 1
    adc al, 0
%endrep
    ret
.pull:
    mov ax, [ffs_charge]
    mov cx, [ffq + FFQ_PULL_MAX]
    jmp short .sixty
.n:
    mov al, [ffzw_m + FFZW_ARG]
    and ax, 007Fh
    ret
.j:                             ; (BX = 2 x its code)
    sub bx, 2 * FFWV_J0
    mov ax, [ffs_did + bx]
    add bx, [ffz_night]
    cmp ax, [bx + FFZN_NEED]
    mov ax, 0
    jl .r3
    inc ax
.r3:
    ret
.job:
    call .which
    mov si, [ffzw_jobs + bx]
    ret
.when:
    mov ax, [ffs_night]
    mov ah, [ffs_hour]
    mov si, ax
    ret
.count:
    call .need
    mov ah, al
    push ax
    call .did
    pop si
    or si, ax                   ; (NEED's in the high byte)
    ret
.song:
    mov bx, [ffs_song]
    shl bx, 1
    mov si, [ffzw_songs - 2 + bx]
ffzw_slot:                      ; (no page here has a slot)
    ret

ffzw_jobs:  dw .0, .1, .2, .3, .4
.0:         db "WIND THE SPRING", 0
.1:         db "SET THE SIGNALS", 0
.2:         db "WAKE THE MUSIC", 0
.3:         db "CATCH THE MICE", 0
.4:         db "START THE CLOCK", 0
ffzw_songs: dw .0, .1, .2
.0:         db "GRANDFATHER'S", 0
.1:         db "MOUNTAIN KING", 0
.2:         db "GREENSLEEVES", 0

ffzw_ends:  db FFWP_NEWHIGH, FFWP_OVER, FFWP_HIGH
ffzw_clips: db 10, 0FFh         ; (FFTH_CLIPS: how many, none waits; the table says which:
                                ; FFTH_ASK)
    align 2, db 0
ffzw_over:  db 0, 0             ; turns put off for want of time
ffzw_z0:                        ; zeroed by a new game
ffzw_m:     times FFZW_SIZE db 0 ; the message that is up, or none
ffzw_t:     dw 0                ; the model's clock, an image ago
ffzw_blt:   dw 0
ffzw_turn:  dw 0                ; the turns' clock, 16 s round
ffzw_wake:  dw 0                ; steps the box holds its ball longer, for a job
ffzw_at:    dw 0                ; the step the ball was served on, or the game ended
ffzw_arg:   db 0                ; what is being said, its figure
ffzw_drop:  db 0                ; the seconds the drop is shut
ffzw_up:    db 0                ; the page is the message's
ffzw_beat:  db 0                ; the game's score is a new best
ffzw_pg:    db 0
ffzw_clip0: db 0                ; as the last step with events, or image, left it
ffzw_rem:   db 0                ; the loop's twelfths of a step
ffzw_last:  db 0                ; ffescs.inc's: the song last chosen
ffzw_joint: dw 0                ; the joint of the rail it is past, and 1; 0 off it
ffzw_z1:
%if (ffzw_z1 - ffzw_z0) & 1
 %error "ffzw_z1: whole words"
%endif
