; =============================================================================
; os8088 - apps/flipper/ffescq.inc - ESCAPEMENT'S ATTRACT (FLIPPER-SPEC 115.4; the rule is
; esc/ATTRACT.md): the tower dreams of a night's work. The pan, the lamps' beat, the pages'
; turns and how a game is asked for are the engine's (ffattr.inc).
;
; IT IS THE MODEL'S OWN STATE that is dressed up - reset, a leg an hour - so what the hour,
; the jobs, the owl and the pendulum make of the table is what a game has them make, and
; needs nothing here. Its clock is run by hand (no step is taken).
;   [ffzq_lit]  THE LAMPS, a byte each (ffescb.inc FFZL_*): what the show has lit. While
;               [ffe_attr] is not 0 the table's lamps are these (ffz_lamps), not the state's
; IT IS RESET AGAIN AS THE VIEW LEAVES for a game, so that a game's first image has nothing
; of it.
; =============================================================================
FFZQ_LEGS   equ 6               ; seven o'clock to twelve
FFZQ_WAIT   equ 12              ; images from the key to the game, at least

; ffzq_begin - FFTH_ABEGIN: seven o'clock
ffzq_begin:
    FSW_BEGIN ffzq_new, ffzq_on, ffzq_end
; ffzq_look - leg AL: the hour it is, and so many jobs done. Clobbers AX, BX, CX, SI
ffzq_look:
    mov [ffzq_leg], al
    mov word [ffs_state], FFST_WAIT
    xor ah, ah
    mov [ffs_done], ax
    mov [ffs_ask], ax           ; (five of them: none)
    mov cx, ax
    add ax, 7
    mov [ffs_hour], ax
    mov ax, cx
    cmp al, 3
    jbe .b
    mov al, 3
.b:
    mov [ffs_back], ax
    mov si, [ffz_night]
    xor bx, bx
.j:
    xor ax, ax
    jcxz .j0                    ; (CX jobs of the five, in their order)
    dec cx
    mov ax, [bx + si + FFZN_NEED]
.j0:
    mov [ffs_did + bx], ax
    inc bx
    inc bx
    cmp bl, 10
    jb .j
    mov byte [ffe_pdirty], 1
    ret

; ffzq_new - all as a new game has it, and the song that plays goes on. ES = DS after
ffzq_new:
    call ffp_reset
    call ffzw_new
    push ds
    pop es
    mov di, ffzq_lit
    mov cx, FFZL_N / 2
    xor ax, ax
    rep stosw
    mov byte [ffe_pdirty], 1
    ret
%if FFZL_N & 1
 %error "ffzq_new clears words"
%endif

; ffzq_target - FFTH_ATARGET: a game was asked for. AX = the line it begins at.
; Keeps BX, SI
ffzq_target:
    FSW_TARGET ffzq_new, ffzq_on, FFZQ_WAIT

; ffzq_lamp - FFTH_ALAMP: lamp BX (FFZL_*) lit or dark, AL
ffzq_lamp:
    cmp byte [ffzq_on], 0
    je .r
    cmp bx, FFZL_N
    jae .r
    mov [ffzq_lit + bx], al
    mov byte [ffe_pdirty], 1
.r:
    ret

; ffzq_lamps - ffz_lamps's, in attract: [ffz_lm] of [ffzq_lit], which has the groups in the
; same order; no cup, and nothing white. The jobs' upper halves are the last group. ES = DS. Clobbers AX, BX, CX, SI, DI
ffzq_lamps:
    mov si, ffzq_lit
    mov di, ffz_lm
    mov bx, ffzq_n
.g:
    mov cl, [bx]
    inc bx
    xor ch, ch
    xor ax, ax
    jcxz .o
    push bx
    mov bl, 1
.l:
    lodsb
    neg al                      ; (0 or 1: none of the bit or all of it)
    and al, bl
    or ah, al
    shl bl, 1
    loop .l
    pop bx
.o:
    mov al, ah
    stosb
    cmp bx, ffzq_n + FFZ_NLG
    jb .g
    mov al, [ffz_lm + 5]        ; (a job's bulb is lit whole)
    mov [ffz_lm + 8], al
    mov word [ffz_lw], 0
    ret
ffzq_n:     db FFZL_DEST - FFZL_LEVER, FFZL_WISH - FFZL_DEST, FFZL_SONG - FFZL_WISH, FFZL_BACK - FFZL_SONG
            db FFZL_JOB - FFZL_BACK, FFZL_KEYL - FFZL_JOB, FFZL_N - FFZL_KEYL, 0, 0
%if $ - ffzq_n != FFZ_NLG
 %error "ffzq_lamps fills every group of lamps"
%endif

; ffzq_image - ffzs_sound's, in attract, once a frame: the clock and the pendulum, and the
; next leg when the view has come to an end. Clobbers all but DS
ffzq_image:
    FSW_CLOCK ffzq_at, .r
    mov bx, [ffz_night]
    mul word [bx + FFZN_SWING]
    add [ffs_phase], ax
    cmp byte [ffzq_on], 0
    je .r
    FSW_LEG ffzq_end, ffzq_leg, FFZQ_LEGS, ffzq_look, .r
.r:
    ret

ffzq_pages: db FFWP_ATITLE, FFWP_ATPLAY, FFWP_OPEN1, FFWP_OPEN2, FFWP_OPEN3, FFWP_HIGH, FFWP_ATHELP
ffzq_npages equ $ - ffzq_pages
ffzq_on:    db 0                ; the show is up (and not on its way out)
ffzq_leg:   db 0
ffzq_end:   db 0                ; the view stands at an end
    align 2, db 0
ffzq_at:    dw 0                ; attract's clock as it was last seen
ffzq_lit:   times FFZL_N db 0
