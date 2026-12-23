; =============================================================================
; os8088 - apps/flipper/ffattr.inc - Floppy Flipper's ATTRACT MODE
; (FLIPPER-SPEC 64; the rule is docs/plans/floppy-flipper/sim/ATTRACT.md and
; the page's implementation of it sim/ffattract.js, ported)
;
; Included by ffeng.asm: the engine's segment, its registers' rules, its
; labels' one namespace (everything here is ffa_*). ffeng.asm calls it at
; eight marked places (search "ATTRACT"):
;   FFE_INIT            ffa_init    the table's show found in the head; attract
;                                   begun, when the game opens in it
;   the frame, .real    ffa_image   attract's image in place of ffe_play and
;                                   ffe_camera - or the count to it after a
;                                   game is over
;   the frame's end     ffa_code    FFX_NEW in the image a game begins in
;   ffe_keys            ffa_keys    Enter, R or Space asks for a game
;   ffe_input           ffa_input   the plunger's key is nobody's until it
;                                   has come up
;   ffe_props           (a compare) no walk: the lamps' wants are the show's
;   ffe_display         ffa_words   the page of words that shows
;   ffe_dline1          ffa_text    ...and where its two lines are
;   ffe_muswant         (a compare) the attract song
;
; WHAT ATTRACT IS. No step of the model, no ball drawn, every prop that is
; not a lamp at its first pose. Once an IMAGE (a frame: at every refresh it
; is still once a frame, so the show keeps its pace) and in this order: the
; view moves - the card's first speed up the table, half a second at the top,
; down, half a second, again - then each group of lamps goes to its next step
; when its countdown says, then the display's page turns when its three
; seconds are up. A lamp is asked for through ffe_due exactly as the rules'
; walk asks (ffe_lit / ffe_litp are "what each lamp wants" and "the answer
; last given" for both), so the VGA's palette window and the other cards'
; wheel carry the show with nothing new in them, and a lamp the wheel has no
; time for keeps what it shows until it has.
;
; THE ENTRY IS SPREAD: a group's lamps are first set on image FFAG_PAY of
; attract (1 for the cheapest: the tool's order), so the image attract begins
; sets none and no image more than one group's and the four the show itself
; changes. Until then a group's lamps show what the game left.
;
; Every length of time is the card's own: FFP_FPS images a second, so half a
; second is (FPS + 1) / 2 images, three seconds [ffe_msgf] and five 5 x FPS.
; =============================================================================

; -----------------------------------------------------------------------------
; ffa_init - FFE_INIT's: the state cleared, the table's show found in the head
; (FFC_ATTRACT, inline; none: no lamp moves and the display says what it did),
; its groups' places listed, and attract begun when the engine opens in it
; ([ffa_auto]: the shipped engine does; the test engine opens in a game, as
; every row written before attract expects, until its host says otherwise).
; Clobbers AX, BX, CX, DX, SI, DI, ES
; -----------------------------------------------------------------------------
ffa_init:
    push ds
    pop es
    xor ax, ax
    mov di, ffa_z0
    mov cx, ffa_z1 - ffa_z0
    rep stosb
    mov byte [ffa_kprev], 0FFh  ; (a key held as the game opens asks nothing)
    mov si, ffe_head
    mov cx, [si + FFT_NCHUNK]
    add si, FFT_DIR
    jcxz .auto
.f:
    cmp si, ffe_head + FFE_HEADSZ - FFD_SIZE ; (bytes off a disk: fenced)
    jae .auto
    cmp byte [si + FFD_ID], FFC_ATTRACT
    je .got
    add si, FFD_SIZE
    loop .f
    jmp short .auto
.got:
    test byte [si + FFD_FLAGS], FFDF_INLINE
    jz .auto
    mov ax, [si + FFD_ULEN]
    mov si, [si + FFD_OFF]
    cmp si, FFE_HEADSZ
    jae .auto
    add ax, si
    jc .auto
    cmp ax, FFE_HEADSZ
    ja .auto
    add ax, ffe_head
    mov dx, ax                  ; DX = the chunk's end
    add si, ffe_head
    cmp byte [si], 1            ; (the format)
    jne .auto
    mov cl, [si + 1]
    xor ch, ch
    jcxz .auto
    cmp cx, FFA_MAXG
    ja .auto
    inc si
    inc si
    xor bx, bx
.g:
    mov [ffa_gp + bx], si
    mov al, [si + FFAG_N]
    xor ah, ah
    mov di, ax
    mov al, [si + FFAG_STEPS]
    shl ax, 1
    add ax, di
    add ax, FFAG_LAMPS
    add si, ax
    cmp si, dx                  ; (a group that runs past the chunk: no show)
    jae .auto
    inc bx
    inc bx
    inc byte [ffa_ng]
    loop .g
    cmp byte [si], 0            ; the pages, behind the last group
    je .auto
    mov [ffa_pp], si
.auto:
    cmp word [ffa_pp], 0        ; (a show cut short has no pages and no lamps)
    jne .a1
    mov byte [ffa_ng], 0
.a1:
    cmp byte [ffa_auto], 0
    je .r
    call ffa_enter
.r:
    ret

; -----------------------------------------------------------------------------
; ffa_enter - ATTRACT BEGINS (ATTRACT.md "On entry"): the view left where it
; is - up first, or at the top already a rest and then down; the clock at 0;
; every group at its first step and none of them set yet (the entry is
; spread); the display's first page; any clip, any clip waiting and any
; message dropped; every prop that is not a lamp to its first pose, but the
; moon, which stands where it is. Clobbers everything but DS, ES
; -----------------------------------------------------------------------------
ffa_enter:
    mov byte [ffa_on], 1
    xor ax, ax
    mov [ffa_at], ax
    mov [ffa_over], ax
    mov [ffa_hold], ax
    mov [ffa_leave], al
    mov byte [ffa_dir], 0FFh
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [ffe_cam]
    cmp ax, [bx + FFP_TOP]
    jg .up
    call ffa_rest
    mov byte [ffa_dir], 1
.up:
    xor di, di
.g:
    mov ax, di
    cmp al, [ffa_ng]
    jae .gd
    mov bx, di
    shl bx, 1
    mov si, [ffa_gp + bx]
    mov al, [si + FFAG_PERIOD]  ; (a step falls where image + phase is a
    sub al, [si + FFAG_PHASE]   ; multiple of the period: the first is
    mov [ffa_gc + di], al       ; period - phase images on)
    mov byte [ffa_gs + di], 0
    mov byte [ffa_go + di], 0
    inc di
    jmp short .g
.gd:
    mov ax, [ffe_msgf]          ; the display: its first page, three seconds
    mov [ffa_pgc], ax
    mov byte [ffa_pgi], 0FFh
    call ffa_nextpg
    xor ax, ax
    mov [ffe_msgt], ax
    dec ax
    mov [ffe_msg], al
    mov [ffe_clipq], al
    mov [ffe_clipwant], al
    cmp [ffe_clip], al
    je .nc
    mov [ffe_clip], al
    mov word [ffe_clipk], 0
    FFE_VCALL FFV_DCLIP
    call ffe_dowe
.nc:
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
    mov byte [ffe_hide], 1
    ret

; ffa_rest - [ffa_hold] = half a second in images, rounded up. BX = the
; card's FFC_DESC. Clobbers AX
ffa_rest:
    mov ax, [bx + FFP_FPS]
    inc ax
    shr ax, 1
    mov [ffa_hold], ax
    ret

; ffa_nextpg - the display's next page ([ffa_pgi]; from 0FFh the first): one
; marked FFAP_WHEN is passed over until a game has been played (the best
; score of the sitting is over 0). Clobbers AX, BX, CX, DX, SI
ffa_nextpg:
    mov si, [ffa_pp]
    or si, si
    jz .r
    mov cl, [si]
    xor ch, ch
    mov al, [ffa_pgi]
.n:
    inc al
    cmp al, [si]
    jb .k
    xor al, al
.k:
    mov dl, al
    mov ah, FFAP_SIZE
    mul ah
    mov bx, ax
    mov al, dl
    test byte [si + bx + 1 + FFAP_WHEN], 1
    jz .ok
    mov dx, [ffe_hi]
    or dx, [ffe_hi + 2]
    jnz .ok
    loop .n
.ok:
    mov [ffa_pgi], al
.r:
    ret

; -----------------------------------------------------------------------------
; ffa_image - the frame's, in place of ffe_play (ATTRACT.md "Each image").
; -> CF = 1: this image is attract's - no step is taken, no ball is drawn and
; ffe_camera is not asked. With no attract running it counts to it: OVER
; images (five seconds) on which the game is over and no clip shows, so GAME
; OVER and the score stand first, and a tilt's clip plays out before the
; count starts. The pause holds attract's clock as it holds the model's.
; Clobbers everything but DS, ES
; -----------------------------------------------------------------------------
ffa_image:
    cmp byte [ffa_on], 0
    jne .on
    cmp byte [ffa_auto], 0
    je .no
    cmp word [ffs_state], FFST_OVER
    jne .z
    cmp byte [ffe_clip], 0FFh
    jne .z
    cmp byte [ffe_field], 0
    jne .no
    test byte [ffe_set], FFS_STILL
    jnz .no
    inc word [ffa_over]
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [bx + FFP_FPS]
    mov dx, ax
    shl ax, 1
    shl ax, 1
    add ax, dx
    cmp [ffa_over], ax
    jb .no
    call ffa_enter              ; (the image it begins on: nothing moves)
    stc
    ret
.z:
    mov word [ffa_over], 0
.no:
    clc
    ret
.on:
    mov byte [ffe_hide], 1
    cmp byte [ffe_field], 0     ; (once a FRAME, whatever the ball's rate)
    jne .done
    test byte [ffe_set], FFS_STILL
    jnz .done
    inc word [ffa_at]
    call ffa_cam
    cmp byte [ffa_on], 0        ; (the view was at the plunger: a game began)
    je .done
    call ffa_lamps
    dec word [ffa_pgc]
    jnz .done
    mov ax, [ffe_msgf]
    mov [ffa_pgc], ax
    call ffa_nextpg
.done:
    stc
    ret

; -----------------------------------------------------------------------------
; ffa_cam - THE VIEW, one image (ATTRACT.md step 3). Leaving for a game: THE
; MOVE of the camera's rule 3 - the card's top speed that way, the last step
; whatever is left, and at once whichever way the pan was going - to the
; nearest line that has the plunger's rest line in the zone; there, the game
; begins. Else a rest counts down; else one step of the card's first speed,
; and at an end the view stands on it, turns and rests half a second. There
; is no easing: every step is one row. Clobbers AX, BX, CX, DX, DI
; -----------------------------------------------------------------------------
ffa_cam:
    mov bx, [ffe_l + FFL_DESC]
    cmp byte [ffa_leave], 0
    jne .leave
    cmp word [ffa_hold], 0
    je .mv
    dec word [ffa_hold]
    ret
.mv:
    mov ax, [bx + FFP_CAM1 + FFPC_S]
    ; WITH THE FINE SCROLL, HALF A ROW AN IMAGE (FLIPPER-SPEC 65): a card
    ; whose scroll rows are more than a line (the CGA's 2, the Hercules's 4)
    ; pans 1 and 2 lines an image, R5 placing the half row. A whole row an
    ; image is the same on the glass with the fine scroll or without
    test byte [ffe_set], FFS_FINE
    jz .whole
    cmp word [bx + FFP_ROWL], 1
    jbe .whole
    shr ax, 1
.whole:
    cmp byte [ffa_dir], 0
    jg .dn
    neg ax
    add ax, [ffe_cam]
    cmp ax, [bx + FFP_TOP]
    jg .set
    mov ax, [bx + FFP_TOP]
    mov byte [ffa_dir], 1
    jmp short .turn
.dn:
    add ax, [ffe_cam]
    cmp ax, [bx + FFP_MAXLINE]
    jl .set
    mov ax, [bx + FFP_MAXLINE]
    mov byte [ffa_dir], 0FFh
.turn:
    push ax
    call ffa_rest
    pop ax
.set:
    mov [ffe_cam], ax
    ret
.leave:
    call ffa_target
    mov cx, ax
    sub cx, [ffe_cam]
    jz ffa_begin
    mov ax, [bx + FFP_CAM1 + FFPC_DN]
    jns .l1                     ; (SUB's flags: MOV keeps them)
    neg cx
    mov ax, [bx + FFP_CAM1 + FFPC_UP]
    cmp ax, cx
    jbe .l0
    mov ax, cx
.l0:
    neg ax
    jmp short .l2
.l1:
    cmp ax, cx
    jbe .l2
    mov ax, cx
.l2:
    add [ffe_cam], ax
    call ffa_target
    cmp ax, [ffe_cam]
    je ffa_begin
    ret

; ffa_begin - A GAME BEGINS, the view where it is: the model reset as for a
; new game (ffe_newgame: its walk gives the lamps back to the rules), the
; frame to answer FFX_NEW (the spine starts the table's song from its top),
; and the plunger's key masked until it has come up. Clobbers everything but
; DS; ES = DS
ffa_begin:
    xor ax, ax
    mov [ffa_on], al
    mov [ffa_leave], al
    mov [ffa_over], ax
    mov [ffe_cdir], al
    inc ax
    mov [ffa_new], al
    mov [ffa_pmask], al
    call ffe_newgame
    mov byte [ffe_mwl], 0FFh
    ret

; ffa_target - AX = where the view goes to show the plunger: the camera's
; rule 3 for its rest line (ffe_zone). BX = the card's FFC_DESC, kept.
; Clobbers CX, DX, DI
ffa_target:
    mov ax, [ffo + FFO_PL_RESTY + 1]
    call ffe_yline
    mov di, ax
    jmp ffe_zone

; -----------------------------------------------------------------------------
; ffa_lamps - THE LAMP SHOW, one image (ATTRACT.md step 4): each group's
; countdown; at its end the group goes to its next step (after the last, the
; first) and each of its lamps is asked lit or dark as that step's mask says.
; A group is first set on image FFAG_PAY - its step whatever the clock has
; reached - and until then counts and shows nothing. About 270 clocks a group
; that does not step. Clobbers everything but DS, ES
; -----------------------------------------------------------------------------
ffa_lamps:
    xor di, di
.g:
    mov ax, di
    cmp al, [ffa_ng]
    jae .r
    mov bx, di
    shl bx, 1
    mov si, [ffa_gp + bx]
    xor dl, dl                  ; DL = its lamps are to be asked
    dec byte [ffa_gc + di]
    jnz .o
    mov al, [si + FFAG_PERIOD]
    mov [ffa_gc + di], al
    mov al, [ffa_gs + di]
    inc al
    cmp al, [si + FFAG_STEPS]
    jb .s
    xor al, al
.s:
    mov [ffa_gs + di], al
    inc dx
.o:
    cmp byte [ffa_go + di], 0
    jne .a
    mov al, [si + FFAG_PAY]
    xor ah, ah
    cmp [ffa_at], ax
    jb .n
    mov byte [ffa_go + di], 1
    inc dx
.a:
    or dl, dl
    jz .n
    push di
    call ffa_apply
    pop di
.n:
    inc di
    jmp short .g
.r:
    ret

; ffa_apply - group DI (its record at SI) shows its step: each lamp whose
; answer changes is due (ffe_due - the wheel's, or the palette window's).
; Clobbers everything but DS, ES
ffa_apply:
    mov cl, [si + FFAG_N]
    xor ch, ch
    jcxz .r
    mov bl, [ffa_gs + di]
    xor bh, bh
    shl bx, 1
    add bx, cx
    mov dx, [si + bx + FFAG_LAMPS] ; DX = the step's mask
    add si, FFAG_LAMPS
.l:
    lodsb
    mov bl, dl
    and bl, 1
    shr dx, 1
    cmp al, FFJ_NLAMP           ; (bytes off a disk)
    jae .n
    xor ah, ah
    xor bh, bh
    xchg ax, bx                 ; BX = the lamp, AX = lit or not
    cmp al, [ffe_litp + bx]
    je .n
    mov [ffe_lit + bx], al
    mov [ffe_litp + bx], al
    mov bl, [ffe_lspr + bx]
    cmp bl, 0FFh
    je .n
    mov di, bx
    push cx
    push dx
    push si
    call ffe_due
    pop si
    pop dx
    pop cx
.n:
    loop .l
.r:
    ret

; -----------------------------------------------------------------------------
; ffa_keys - ffe_keys's: Enter, R or Space going down in attract ASKS FOR A
; GAME (ATTRACT.md "A game begins"): the pan stops and the view leaves for
; the plunger. Alt+Enter never comes here (it is the window's). The keys'
; last state is kept whatever runs, so one held from a game asks nothing.
; Clobbers AX
; -----------------------------------------------------------------------------
ffa_keys:
    xor al, al
    test byte [ffe_kmap + (KS_ENTER >> 3)], 1 << (KS_ENTER & 7)
    jz .k1
    or al, 1
.k1:
    test byte [ffe_kmap + (KS_R >> 3)], 1 << (KS_R & 7)
    jz .k2
    or al, 1
.k2:
    test byte [ffe_kmap + (KS_SPACE >> 3)], 1 << (KS_SPACE & 7)
    jz .k3
    or al, 2
.k3:
    mov ah, al
    xchg ah, [ffa_kprev]
    not ah
    and al, ah
    jz .r
    cmp byte [ffa_on], 0
    je .r
    mov byte [ffa_leave], 1
.r:
    ret

; ffa_input - ffe_input's last word: AL = the frame's input. THE KEY THAT
; STARTED THE GAME IS NOBODY'S UNTIL IT HAS COME UP: the plunger's bit is
; masked from the image a game begins until an image has seen it clear, so a
; Space still held from the start does not charge it. Preserves all but AL
ffa_input:
    cmp byte [ffa_pmask], 0
    je .r
    test al, FFI_PLUNGE
    jnz .m
    mov byte [ffa_pmask], 0
.r:
    ret
.m:
    and al, ~FFI_PLUNGE
    ret

; ffa_code - the frame's answer: FFX_NEW in the frame a game began in, else
; what AL holds. Preserves all but AL
ffa_code:
    cmp byte [ffa_new], 0
    je .r
    mov byte [ffa_new], 0
    mov al, FFX_NEW
.r:
    ret

; ffa_words - ffe_display's: CF = 1 and AX = the text's signature (AH = 3:
; an attract page, AL = which) while attract runs and the table has pages.
; Preserves all but AX
ffa_words:
    cmp byte [ffa_on], 0
    je .no
    cmp word [ffa_pp], 0
    je .no
    mov al, [ffa_pgi]
    mov ah, 3
    stc
    ret
.no:
    clc
    ret

; ffa_text - ffe_dline1's: SI = the two lines of the page the signature
; names, when it names one (else SI as it came). Clobbers AX
ffa_text:
    cmp byte [ffe_dsig + 1], 3
    jne .r
    mov al, [ffe_dsig]
    mov ah, FFAP_SIZE
    mul ah
    mov si, [ffa_pp]
    add si, ax
    add si, 1 + FFAP_TEXT
.r:
    ret

; --- attract's data. ffa_z0 to ffa_z1 is cleared by ffa_init -----------------
    align 2, db 0
ffa_z0:
ffa_at:     dw 0                ; attract's clock: images since it began
ffa_hold:   dw 0                ; images the view still rests
ffa_over:   dw 0                ; images the game has been over, no clip showing
ffa_pgc:    dw 0                ; images until the display's page turns
ffa_on:     db 0                ; attract runs
ffa_leave:  db 0                ; ...and a game was asked for: the view leaves
ffa_dir:    db 0                ; the pan: 1 down, 0FFh up
ffa_pgi:    db 0                ; the page that shows
ffa_ng:     db 0                ; the show's groups
ffa_new:    db 0                ; a game began in this frame (ffa_code)
ffa_pmask:  db 0                ; the plunger's key has not come up (ffa_input)
ffa_kprev:  db 0                ; the start keys last frame: 1 Enter or R, 2 Space
ffa_pp:     dw 0                ; the pages: byte P, P x FFAP_SIZE (0: none)
ffa_gp:     times FFA_MAXG dw 0 ; a group's record in the head
ffa_gc:     times FFA_MAXG db 0 ; ...images to its next step
ffa_gs:     times FFA_MAXG db 0 ; ...its step
ffa_go:     times FFA_MAXG db 0 ; ...its lamps have been set (the entry's spread)
ffa_z1:
%ifdef FF_TEST
ffa_auto:   db 0                ; the test engine opens in a game and stays out
%else                           ; of attract until its host writes 1 here
ffa_auto:   db 1                ; attract when no game is played
%endif
    align 2, db 0
