; =============================================================================
; os8088 - apps/flipper/ffk640w.inc - WHAT 640K's DISPLAYS SHOW (FLIPPER-SPEC 87):
; which page, the messages that wait their turn, the figures, the clips. PORTED
; from k640/page/kpage.js (say, tickPages, pageNow, objective, values: the page the
; owner has played); its clock is the model's steps (four for
; Turbo's five), so a pause stops it.
; ffpages.inc draws the pages.
; =============================================================================
%define FFG_VAL ffkw_val
%define FFG_SLOT ffkw_slot
FFG_LONG    equ FFWV_BALL
FFG_WORDS   equ FFWV_CARD
%include "ffpages.inc"
%include "ffshow.inc"

FFKW_PAGE   equ 0               ; a message: its page, its rank,
FFKW_PRIO   equ 1
FFKW_LEFT   equ 2               ; the steps it has left (spent while it is up),
FFKW_PTS    equ 4               ; the points it says
FFKW_ARG    equ 8               ; and its event's argument
FFKW_SIZE   equ 10
FFKW_NQ     equ 4               ; messages that may wait

; ffkw_new - a new game (and the launch): nothing said, nothing kept
ffkw_new:
    push ds
    pop es
    mov di, ffkw_z0
    mov cx, (ffkw_z1 - ffkw_z0) / 2
    xor ax, ax
    rep stosw
    mov byte [ffkw_m + FFKW_PAGE], 0FFh
    mov byte [ffkw_ball0], 1
    ret

; ffkw_ask - a step's events are done: AL = the clip its hold is for, when it has just
; begun (FFTH_ASK), and what the step after starts from
ffkw_ask:
    mov ax, [ffs_score]
    mov [ffkw_score0], ax
    mov ax, [ffs_score + 2]
    mov [ffkw_score0 + 2], ax
    mov ax, [ffs_kb]
    mov [ffkw_kb0], ax
    mov al, [ffs_ball]
    mov [ffkw_ball0], al
    mov al, [ffs_clip]
    mov ah, al
    xchg ah, [ffkw_clip0]
    cmp ah, al
    je .n
    dec ax                      ; (none: 0FFh)
    ret
.n:
    mov al, 0FFh
    ret

; ffkw_clipq - a clip shows (FFTH_CLIPQ): it ends with its hold; the one of a lost
; ball or of the game's end at its own last frame
ffkw_clipq:
    cmp byte [ffs_clip], 1
    jb .r                       ; (CF = 1)
    mov al, [ffs_state]
    cmp al, FFST_DRAINED
    je .own
    cmp al, FFST_OVER
    je .own
    cmp al, al
    ret
.own:
    or al, 1                    ; (ZF = 0, CF = 0)
.r:
    ret

; ffkw_clippl - its camera (FFTH_CLIPPL): in a hold that lets the ball go where it
; lies, the ball's line, DI, and a display with it. Keeps BX, DI
ffkw_clippl:
    mov al, [ffs_state]
    cmp al, FFST_BUS
    jb .no
    cmp al, FFST_FREEZE
    ja .no
    mov [ffe_ctp], di
    mov word [ffe_ctn], 2
    clc
    ret
.no:
    stc
    ret
%if FFST_BUS != 5 || FFST_DRIVE != 6 || FFST_FREEZE != 7 || FFST_OVER > 5
 %error "ffkw_clippl has the three holds run on from FFST_BUS"
%endif

; =============================================================================
; THE EVENTS: ffkw_event - AH = an event, AL its argument (FFTH_EVENT, before the
; props'). Clobbers all but AX, SI, DS, SP
; =============================================================================
ffkw_event:
    push ax
    push si
    mov dx, [ffs_score]         ; what this step has scored
    sub dx, [ffkw_score0]
    mov [ffkw_n + FFKW_PTS], dx
    mov bx, [ffs_score + 2]
    sbb bx, [ffkw_score0 + 2]
    mov [ffkw_n + FFKW_PTS + 2], bx
    mov [ffkw_n + FFKW_ARG], al
    or dx, bx
    push dx
    mov bl, ah                  ; (by its code: a strike an event a step, and most
    xor bh, bh                  ; of them say nothing here)
    shl bx, 1
    call [.tab + bx]
    pop dx
    or dx, dx
    jz .x1
    mov dx, 4
    call .kb
.x1:
    pop si
    pop ax
    ret
.kb:                            ; the boot's memory climbs with every shot
    cmp word [ffs_mode], FFKP_BOOTED
    jne .kr
    add dx, [ffkw_bootkb]
    cmp dx, 1024
    jbe .k1
    mov dx, 1024
.k1:
    mov [ffkw_bootkb], dx
.kr:
    ret
; .tab - a word an event's code, 0 to FFEV_LAST: its line below, or .kr's RET
%macro FFKW_EV 2
 %if FFEV_%1 == ffkw_i
    dw %2
  %assign ffkw_f 1
 %endif
%endmacro
.tab:
%assign ffkw_i 0
%rep FFEV_LAST + 1
 %assign ffkw_f 0
    FFKW_EV DROP, .chip
    FFKW_EV PC, .pc
    FFKW_EV CARD, .card
    FFKW_EV CARDFULL, .full
    FFKW_EV NEEDPARTS, .need
    FFKW_EV DRIVESHUT, .shut
    FFKW_EV BUG, .bug
    FFKW_EV SWITCHLIT, .lit
    FFKW_EV KICKBACK, .switch
    FFKW_EV ONBUS, .onbus
    FFKW_EV PROGRAM, .prog
    FFKW_EV BOOT, .boot
    FFKW_EV PROGEND, .pend
    FFKW_EV HALT, .halt
    FFKW_EV RECALC, .total
    FFKW_EV TURBOON, .turbo
    FFKW_EV HOT, .hot
    FFKW_EV MEMFULL, .mem
    FFKW_EV EXTRA, .extra
    FFKW_EV TILTWARN, .warn
    FFKW_EV TILT, .tilt
    FFKW_EV DRAIN, .drain
    FFKW_EV SAVED, .saved
    FFKW_EV BALL_END, .end
    FFKW_EV OVER, .over
    FFKW_EV SERVE, .serve
    FFKW_EV LAUNCH, .launch
 %if ffkw_f == 0
    dw .kr
 %endif
 %assign ffkw_i ffkw_i + 1
%endrep
%if ($ - .tab) != 2 * (FFEV_LAST + 1)
 %error "ffkw_event has two lines for one event"
%endif
; a message: its page, its rank, its half seconds
%macro FFKW_SAY 3
    mov ax, FFWP_%1 | (%2) << 8
    mov bl, %3
    jmp ffkw_say
%endmacro
.chip:
    mov dx, 12
    call .kb
    FFKW_SAY MEMORY, 2, 4
.pc:
    cmp al, 1
    ja .pc2
    FFKW_SAY PC, 1, 3
.pc2:
    FFKW_SAY PC, 2, 3
.halt:                          ; HLT: the tune sticks on its note
    mov byte [ffe_fxl + 1], FFK_HANG
    ret
.card:                          ; (the page of the card, at the level it is now)
    cmp al, FFKD_SOUND          ; (a SOUND card's answer is the tune itself)
    je .c1
    mov byte [ffe_mus], FFKM_CARD
.c1:
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ah, [ffs_cards + bx]
    mov bl, al
    shl bl, 1
    add al, bl
    add al, ah
    add al, FFWP_VIDEO1 - 1
    mov ah, 3
    mov bl, 6
    jmp ffkw_say
.full:
    cmp word [ffs_mode], 0      ; (a program's page is not covered)
    jne .r
    FFKW_SAY CARDFULL, 2, 4
.need:
    cmp word [ffs_mode], 0
    jne .r
    FFKW_SAY NEEDPARTS, 2, 4
.shut:
    FFKW_SAY SHUT, 1, 3
.bug:
    mov byte [ffkw_blit], 0
    FFKW_SAY BUG, 2, 4
.lit:
    inc byte [ffkw_blit]
.r:
    ret
.switch:
    FFKW_SAY SWITCH, 2, 4
.onbus:
    mov byte [ffkw_load], 0
    ret
.prog:
    mov [ffkw_load], al
    mov [ffkw_song], al         ; (FFKM_PROG and on)
.pr1:
    mov ax, [ffs_score]
    mov [ffkw_pscore], ax
    mov ax, [ffs_score + 2]
    mov [ffkw_pscore + 2], ax
.none:
    mov byte [ffkw_m + FFKW_PAGE], 0FFh
    mov byte [ffkw_nq], 0
    ret
.boot:
    mov byte [ffkw_load], 0
    mov word [ffkw_bootkb], 640
    mov byte [ffkw_song], FFKM_BOOT
    jmp short .pr1
.pend:
    mov byte [ffkw_song], FFKM_MAIN
    mov ax, [ffs_score]
    sub ax, [ffkw_pscore]
    mov [ffkw_n + FFKW_PTS], ax
    mov ax, [ffs_score + 2]
    sbb ax, [ffkw_pscore + 2]
    mov [ffkw_n + FFKW_PTS + 2], ax
    FFKW_SAY PROGEND, 3, 4
.total:
    FFKW_SAY TOTAL, 3, 4
.turbo:
    mov word [ffkw_turn], 0
    ret
.hot:
    mov word [ffkw_turn], 0
    FFKW_SAY HOT, 3, 6
.mem:
    cmp word [ffs_xlit], 0
    je .mr
    cmp word [ffs_fulls], 1
    jne .mr
    FFKW_SAY HLTLIT, 3, 6
.mr:
    ret
.extra:
    FFKW_SAY EXTRA, 4, 6
.warn:
    FFKW_SAY WARN, 4, 3
.tilt:
    mov byte [ffkw_tilt], 1
    jmp .none
.drain:
    mov ax, [ffkw_kb0]          ; (the model counts chips, of 16K each)
    mov cl, 4
    shl ax, cl
    mov [ffkw_lastkb], ax
    mov al, [ffkw_ball0]
    mov [ffkw_lball], al
    xor ax, ax
    mov [ffkw_bont], ax
    mov [ffkw_bonn], ax
    ret
.saved:
    mov byte [ffkw_saved], 1
    FFKW_SAY SAVED, 4, 5
.end:
    mov byte [ffkw_last], 1
    mov byte [ffkw_song], FFKM_MAIN
    jmp .none
.over:                          ; (the engine has the best score later: an image's end)
    mov byte [ffkw_song], FFKM_ATTRACT
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    cmp dx, [ffe_hi + 2]
    jne .ov1
    cmp ax, [ffe_hi]
.ov1:
    jbe .ovr
    mov byte [ffkw_beat], 1
.ovr:
    ret
.serve:
    mov byte [ffkw_tilt], 0
    ret
.launch:
    mov byte [ffkw_saved], 0
    ret

; -----------------------------------------------------------------------------
; ffkw_say - AL = a page, AH its rank, BL its half seconds, [ffkw_n]'s points and
; argument: a message, up at once - or, when one of a higher rank is (or its like,
; from 3 up), behind it: from 3 up; the others are not said. One of 3 up that is
; put off comes back after
; -----------------------------------------------------------------------------
ffkw_say:
    mov [ffkw_n], ax
    mov al, bl
    xor ah, ah
    mul word [ffe_rate]
    shr ax, 1
    mov [ffkw_n + FFKW_LEFT], ax
    push ds
    pop es
    mov ah, [ffkw_n + FFKW_PRIO]
    cmp byte [ffkw_m + FFKW_PAGE], 0FFh
    je .set
    mov al, [ffkw_m + FFKW_PRIO]
    cmp al, ah
    ja .wait
    jb .over
    cmp ah, 3
    jb .set
.wait:
    cmp ah, 3
    jb .r
    mov al, [ffkw_nq]
    cmp al, 3
    jae .r
    inc byte [ffkw_nq]
    mov ah, FFKW_SIZE
    mul ah
    add ax, ffkw_q
    mov di, ax
    jmp short .put
.over:
    cmp al, 3
    jb .set
    std                         ; the one that is up goes to the queue's head
    mov si, ffkw_q + (FFKW_NQ - 1) * FFKW_SIZE - 2
    mov di, ffkw_q + FFKW_NQ * FFKW_SIZE - 2
    mov cx, (FFKW_NQ - 1) * FFKW_SIZE / 2
    rep movsw
    cld
    mov si, ffkw_m
    mov di, ffkw_q
    mov cx, FFKW_SIZE / 2
    rep movsw
    inc byte [ffkw_nq]
.set:
    mov byte [ffkw_up], 0       ; (what was up was another: this one's time begins
    mov di, ffkw_m              ; with the image after the first that shows it)
.put:
    mov si, ffkw_n
    mov cx, FFKW_SIZE / 2
    rep movsw
.r:
    ret
; ffkw_next - the message that is up is done: the next, or none
ffkw_next:
    mov byte [ffkw_m + FFKW_PAGE], 0FFh
    cmp byte [ffkw_nq], 0
    je .r
    dec byte [ffkw_nq]
    push ds
    pop es
    mov si, ffkw_q
    mov di, ffkw_m
    mov cx, FFKW_SIZE / 2 * FFKW_NQ
    rep movsw
.r:
    ret

; =============================================================================
; ffkw_pageq - an image (FFTH_PAGEQ): the clocks, and which page. The display is
; always the table's own: CF = 1, AH = 6
; =============================================================================
ffkw_pageq:
    mov cx, [ffs_t]
    mov ax, cx
    xchg cx, [ffkw_t]
    sub ax, cx
    mov bx, [ffs_turbo]         ; (the steps are of the Turbo there was as the image
    xchg bx, [ffkw_tb]          ; began: scaled by what it is at the end, the image it
    or bx, bx                   ; comes in or goes out in lost a step or won one, and
    jz .rl                      ; a message with one left stands an image more)
    mov bx, ffk_rem + 2
    call ffk_real.t
.rl:
    FSW_BLINK ffkw_blt          ; CX = the steps since the last image's
    ; the message that was up has so much less left
    cmp byte [ffkw_up], 0
    je .m1
    sub [ffkw_m + FFKW_LEFT], cx
    jg .m1
    push cx
    call ffkw_next
    pop cx
.m1:
    ; the turns, twelve seconds round
    mov ax, [ffe_rate]
    mov dx, ax
    shl ax, 1
    add ax, dx
    shl ax, 1                   ; AX = 6 s
    mov si, ax
    mov dx, [ffkw_turn]
    add dx, cx
    shl ax, 1
    cmp dx, ax
    jb .t1
    sub dx, ax
.t1:
    mov [ffkw_turn], dx
    mov al, [ffs_state]
    cmp al, FFST_OVER
    je .over
    mov word [ffkw_ovt], 0
    cmp al, FFST_DRAINED
    jne .now
    ; THE BONUS counts, a second and a half in all
    mov al, [ffkw_saved]
    or al, [ffkw_tilt]
    jnz .now
    mov ax, [ffkw_bont]
    add ax, cx
    mov [ffkw_bont], ax
    shl ax, 1
    mul word [ffkw_lastkb]
    mov bx, [ffe_rate]
    mov cx, bx
    shl bx, 1
    add bx, cx
    cmp dx, bx
    jae .b2                     ; (far past it)
    div bx
    cmp ax, [ffkw_lastkb]
    jbe .b3
.b2:
    mov ax, [ffkw_lastkb]
.b3:
    mov [ffkw_bonn], ax
.now:
    call ffkw_page              ; -> AL
.have:
    mov ah, [ffe_clip]          ; (behind a clip it is not up, and its time does not
    and ah, [ffe_clipq]         ; run: from the image after the clip's last. One that is
    inc ah                      ; asked for and not begun is one: a long image of the VGA)
    jz .up
    mov byte [ffkw_up], 0
.up:
    mov [ffkw_pg], al
    jmp ffg_asked
.over:                          ; the game's end: 6 s its score, 4 the new best if
    mov bx, [ffkw_ovt]          ; it is one, 4 the best
    add bx, cx
    mov ax, [ffe_rate]
    shl ax, 1
    shl ax, 1                   ; AX = 4 s, SI = 6
    mov dx, si
    add dx, ax
    cmp byte [ffkw_beat], 0
    je .o1
    add dx, ax                  ; DX = the round
.o1:
    cmp bx, dx
    jb .o2
    sub bx, dx
.o2:
    mov [ffkw_ovt], bx
    mov byte [ffkw_up], 0
    mov al, FFWP_OVER
    sub bx, si
    jb .have
    mov al, FFWP_HIGH
    cmp byte [ffkw_beat], 0
    je .have
    mov dx, [ffe_rate]
    shl dx, 1
    shl dx, 1
    cmp bx, dx
    jae .have
    mov al, FFWP_NEWHIGH
    jmp short .have

ffkw_draw:                      ; FFTH_PAGE
    mov al, [ffkw_pg]
    jmp ffg_run

; ffkw_page - AL = the page (kpage.js pageNow); [ffkw_up] = 1: the message's. SI = 6 s
ffkw_page:
    mov byte [ffkw_up], 0
    cmp byte [ffe_attr], 0      ; (ATTRACT: the show's, as the engine turns them)
    je .n0
    mov bl, [ffa_pgi]
    xor bh, bh
    mov al, [ffka_pages + bx]
    cmp al, FFWP_HIGH
    jne .ar
    mov dx, [ffe_hi]            ; (no score yet: the name again for the best one)
    or dx, [ffe_hi + 2]
    jnz .ar
    mov al, FFWP_ATITLE
.ar:
    ret
.n0:
    mov ah, [ffs_state]
    mov dl, [ffkw_m + FFKW_PAGE]
    mov al, [ffkw_tilt]
    or al, [ffs_tilted]
    mov al, FFWP_PARITYP
    jnz .r
    cmp ah, FFST_DRAINED
    jne .n1
    cmp byte [ffkw_saved], 0
    jne .wait
    mov al, FFWP_BONUS
    cmp byte [ffkw_last], 0
    jne .r
    mov al, FFWP_ANYKEY
.r:
    ret
.n1:
    cmp ah, FFST_WAIT
    jne .n2
.wait:
    mov al, FFWP_ANYKEY
    cmp dl, FFWP_SAVED
    je .msg
    cmp dl, FFWP_EXTRA
    jne .r
.msg:
    mov al, dl
    mov byte [ffkw_up], 1
    ret
.n2:
    cmp ah, FFST_CARRY
    jne .n3
    cmp word [ffs_path], 0      ; (the launch, under its clip: the bus's page is
    je .bus                     ; ready behind it, which `signal` ends on)
    mov al, [ffkw_load]
    or al, al
    jz .n3
    add al, FFWP_LOAD1 - 1
    ret
.n3:
    cmp ah, FFST_BUS
    jne .n4
    cmp dl, FFWP_VIDEO1
    jb .bus
    cmp dl, FFWP_VIDEO3
    ja .bus
    mov ax, [ffe_rate]
    shl ax, 1
    cmp [ffkw_m + FFKW_LEFT], ax
    jg .msg
.bus:
    mov al, FFWP_ONBUS
    cmp word [ffs_turns], 3
    jb .r
    inc ax
%if FFWP_LASTSTOP != FFWP_ONBUS + 1
 %error "LASTSTOP is behind ONBUS"
%endif
    ret
.n4:
    cmp dl, 0FFh
    jne .msg
    mov cx, [ffkw_turn]         ; CX = into a turn of six seconds
    cmp cx, si
    jb .t
    sub cx, si
.t:
    mov al, FFWP_HOT            ; (overheated, until it has cooled)
    cmp word [ffs_hot], 0
    jne .heat
    cmp word [ffs_turbo], 0
    je .n5
    mov al, FFWP_TURBO
    mov dx, [ffq + FFQ_HEAT_MAX] ; (three quarters of the bar: it stays, a warning)
    shr dx, 1
    mov bx, dx
    shr bx, 1
    add dx, bx
    cmp [ffs_heat], dx
    jae .r
.heat:
    mov dx, si
    shr dx, 1
    cmp cx, dx
    jb .r
.n5:
    ; --- the objective (kpage.js objective) --------------------------------------
    mov ax, [ffs_mode]
    cmp al, FFKP_BOOTED
    je .boot
    or al, al
    jz .o1
    add al, FFWP_RUN1 - 1
    ret
.boot:
    mov al, FFWP_BOOTRUN
    ret
.o1:
    cmp word [ffs_progs], 31
    jne .o2
    cmp word [ffs_cards + 2 * FFKD_VIDEO], 3
    jne .o2
    mov al, FFWP_SYSDISK
    ret
.o2:
    mov dx, [ffe_rate]          ; the status page's two seconds of the six
    shl dx, 1
    add cx, dx
    cmp cx, si
    mov al, FFWP_STATUS
    jae .or
    mov al, [ffs_lit]
    cmp word [ffs_dlit], 0
    jne .lit
    cmp word [ffs_cards + 2 * FFKD_DISK], 3
    jne .nl
.lit:
    cmp al, 4
    ja .drv
    cmp [ffkw_turn], si
    jb .nl
.drv:
    mov al, FFWP_DRIVELIT
.or:
    ret
.nl:
    cmp al, 5
    mov al, FFWP_NEXT
    jb .or
    mov al, FFWP_FINDPARTS
    ret

; =============================================================================
; THE FIGURES: ffkw_val - AL = FFWV_* -> DX:AX, or from FFWV_CARD SI = a word
; =============================================================================
ffkw_val:
    xor bh, bh
    mov bl, al
    shl bx, 1
    xor dx, dx
    jmp [.tab - 2 * FFWV_SCORE + bx]
.tab:
    dw .score, .high, .total, .pts, .ball, .kb, .secs, .heat, .left, .next
    dw .chips, .slots, .past, .mult, .n, .ballx, .n, .balls
    dw .card, .program, .opn, .s, .vword, .litw, .enough
.score:
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
    ret
.high:
    mov ax, [ffe_hi]
    mov dx, [ffe_hi + 2]
    ret
.pts:
    mov ax, [ffkw_m + FFKW_PTS]
    mov dx, [ffkw_m + FFKW_PTS + 2]
    ret
.total:                         ; the KB counted so far, at 100, by the MEMORY card
    mov ax, [ffs_last_bonus]
    or ax, [ffs_last_bonus + 2]
    jz .r
    call .mult
    mov dl, 100
    mul dl
    mul word [ffkw_bonn]
.r:
    ret
.ball:
    mov ax, [ffs_ball]
    cmp byte [ffkw_pg], FFWP_PARITYP
    jne .b1
    cmp word [ffs_tilted], 0
    jne .r
    mov al, [ffkw_lball]
    ret
.b1:
    cmp ax, [ffe_balls]
    jbe .r
.balls:
    mov ax, [ffe_balls]
    ret
.kb:
    mov al, [ffkw_pg]
    cmp al, FFWP_BOOTRUN
    jne .k1
    mov ax, [ffkw_bootkb]
    ret
.k1:
    cmp al, FFWP_BONUS
    jne .k2
    mov ax, [ffkw_lastkb]
    sub ax, [ffkw_bonn]
    ret
.k2:
    call .chips
    mov cl, 4
    shl ax, cl
    ret
.chips:
    mov ax, [ffs_found]
    add ax, 16
    ret
.past:
    mov ax, [ffkw_bootkb]
    sub ax, 640
    ret
.secs:
    mov ax, [ffs_mode_t]
    add ax, [ffe_rate]
    dec ax
    div word [ffe_rate]
    xor dx, dx
    ret
.heat:
    mov ax, 100
    mul word [ffs_heat]
    mov cx, [ffq + FFQ_HEAT_MAX]
    mov bx, cx
    shr bx, 1
    add ax, bx
    adc dx, 0
    div cx
    xor dx, dx
    ret
.left:
    mov ax, 24
    sub ax, [ffs_found]
    ret
.next:
    mov ax, 8
    sub ax, [ffs_chipn]
    ret
.slots:
    mov al, [ffs_recalc]
    xor cx, cx
    mov ah, 5
.sl:
    shr al, 1
    adc cl, 0
    dec ah
    jnz .sl
    mov ax, cx
    ret
.mult:
    mov ax, [ffs_cards + 2 * FFKD_MEMORY]
    inc ax
    ret
.n:
    mov al, [ffkw_m + FFKW_ARG]
    xor ah, ah
    cmp byte [ffkw_pg], FFWP_NEEDPARTS
    jne .r
    mov cl, 4                   ; (how many are missing: its high half)
    shr al, cl
    ret
.ballx:                         ; 5 + 13 (x - 24) / 32, to the nearest
    mov ax, 152 * 256           ; (not on it yet: where it gets on)
    cmp word [ffs_state], FFST_BUS
    jne .bx
    mov ax, [ffs_x]
.bx:                            ; (it gets on a little left of 24: reckoned from -8)
    add ax, 8 * 256
    mov dx, 13
    mul dx
    add ax, 1000h
    adc dx, 0
%rep 3
    shl ax, 1
    rcl dx, 1
%endrep
    mov ax, dx
    sub ax, 8
    xor dx, dx
    ret
.card:
    mov al, [ffs_lit]
    cmp byte [ffkw_pg], FFWP_NEXT
    je .c1
    mov al, [ffkw_m + FFKW_ARG]
    and al, 15
.c1:
    mov bx, ffkw_cards
.word:                          ; SI = word AL of BX's
    xor ah, ah
    shl ax, 1
    add bx, ax
    mov si, [bx]
    ret
.program:
    mov al, [ffs_next_mode]
    cmp byte [ffkw_pg], FFWP_PROGEND
    jne .p1
    mov al, [ffkw_m + FFKW_ARG]
.p1:
    mov bx, ffkw_progs - 2
    jmp short .word
.opn:
    mov al, [ffkw_m + FFKW_ARG]
    mov bx, ffkw_ops
    jmp short .word
.s:
    call .n
    mov si, ffkw_none
    cmp al, 1
    jbe .sr
    mov si, ffkw_s
.sr:
    ret
.vword:                         ; what a VIDEO card has brought, on this card
    mov al, [ffkw_pg]
    sub al, FFWP_VIDEO1
    mov bx, ffkw_vga
    cmp byte [ffk_lamps], 0     ; (its lamps are colours: the VGA)
    je .word
    mov bx, [ffe_l + FFL_DESC]
    cmp word [bx + FFP_DLINES], 72
    mov bx, ffkw_herc
    je .word
    mov bx, ffkw_cga
    jmp short .word
.litw:
    mov si, ffkw_none
    cmp byte [ffkw_blit], 0
    je .sr
    mov si, ffkw_lit
    ret
.enough:                        ; the best score is 640,000 or more
    mov si, ffkw_none
    cmp word [ffe_hi], 640000 & 0FFFFh
    mov ax, [ffe_hi + 2]
    sbb ax, 640000 >> 16
    jc .sr
    mov si, ffkw_640
    ret

; ffkw_slot - BL = a card slot of the bus's page: AL = its level, CF = 1 the lit one
; (in RECALC all five by turns)
ffkw_slot:
    mov al, [ffs_lit]
    cmp word [ffs_mode], FFKP_RECALC
    jne .l
    mov ax, [ffs_t]
    xor dx, dx
    mov cx, 200
    div cx
    mov ax, dx
    mov cl, 40
    div cl
.l:
    cmp al, bl
    pushf
    xor bh, bh
    shl bx, 1
    mov al, [ffs_cards + bx]
    popf
    clc
    jne .r
    stc
.r:
    ret

%macro FFKW_WORDS 2-*
%1:
  %rotate 1
  %assign %%n %0 - 1
  %assign %%i 0
  %rep %%n
    dw %%w %+ %%i
    %assign %%i %%i + 1
  %endrep
  %assign %%i 0
  %rep %%n
%%w %+ %%i: db %1, 0
    %assign %%i %%i + 1
    %rotate 1
  %endrep
%endmacro
    FFKW_WORDS ffkw_cards, "VIDEO", "SOUND", "MEMORY", "DISK", "TURBO", "", "", ""
    FFKW_WORDS ffkw_progs, "DEBUG", "MEMTEST", "BENCHMARK", "RECALC", "SAVER", "BOOT"
    FFKW_WORDS ffkw_ops, "NOP", "ADD", "MUL", "JMP", "HLT"
    FFKW_WORDS ffkw_vga, "FOUR COLORS", "SIXTEEN COLORS", "256 COLORS"
    FFKW_WORDS ffkw_cga, "CYAN AND MAGENTA", "GREEN AND RED", "CYAN RED WHITE"
    FFKW_WORDS ffkw_herc, "MORE LIGHT", "MORE STILL", "ALL THE LIGHT"
ffkw_lit:   db "SWITCH LIT", 0
ffkw_640:   db "640K IS ENOUGH", 0
ffkw_s:     db "S"
ffkw_none:  db 0

ffkw_clips: db 9, 0FFh          ; (FFTH_CLIPS: how many, none waits; the table says
                                ; which: FFTH_ASK)
    align 2, db 0
ffkw_z0:                        ; zeroed by a new game
ffkw_m:     times FFKW_SIZE db 0 ; the message that is up...
ffkw_q:     times FFKW_NQ * FFKW_SIZE db 0 ; ...and those that wait
ffkw_n:     times FFKW_SIZE db 0 ; the one being said
ffkw_nq:    db 0
ffkw_up:    db 0                ; the page is the message's
ffkw_t:     dw 0                ; the model's clock, an image ago
ffkw_blt:   dw 0
ffkw_tb:    dw 0                ; [ffs_turbo], an image ago
ffkw_turn:  dw 0                ; the turns' clock, 12 s round
ffkw_ovt:   dw 0                ; the game's end's
ffkw_score0: dw 0, 0            ; the score, the ball's chips and the ball as the last step
ffkw_kb0:   dw 0                ; with events left them
ffkw_ball0: db 0
ffkw_clip0: db 0
ffkw_pscore: dw 0, 0            ; the score as the program began
ffkw_bootkb: dw 0
ffkw_lastkb: dw 0               ; the ball that is lost: its KB, and those counted
ffkw_bont:  dw 0
ffkw_bonn:  dw 0
ffkw_lball: db 0
ffkw_load:  db 0                ; the program the drive has read, until the bus
ffkw_saved: db 0                ; the ball was saved: until its launch
ffkw_tilt:  db 0                ; ...tilted: until the next is served
ffkw_last:  db 0                ; a ball has ended
ffkw_beat:  db 0
ffkw_blit:  db 0                ; the switch was lit with the bug
ffkw_pg:    db 0
ffkw_song:  db 0                ; ffk640s.inc's: the song that is wanted,
ffkw_oct:   db 0                ; the eighth of the bus the ball was in,
ffkw_bugi:  db 0                ; the bug's place, the drive's clip's frame, the KB
ffkw_clipk: db 0                ; counted: as the last frame had them
ffkw_bonw:  dw 0
ffkw_z1:
%if (ffkw_z1 - ffkw_z0) & 1
 %error "ffkw_z1: whole words"
%endif
%if (ffkw_q - ffkw_m) != FFKW_SIZE
 %error "ffkw_next moves the queue down over the message"
%endif
