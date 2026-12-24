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
;   ffe_keys            ffa_keys    any key asks for a game
;   ffe_input           ffa_input   a key held as a game begins is nobody's
;                                   until it has come up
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
    mov di, ffe_kold            ; (a key held as the game opens asks nothing - every
    mov cx, 8                   ; byte: what goes down is worked out of it - and the
    dec ax                      ; first map is new, whatever it holds: FLIPPER-SPEC
    rep stosw                   ; 92.4)
    mov si, [ffe_l + FFL_HEAD]
    mov cx, [si + FFT_NCHUNK]
    add si, FFT_DIR
    jcxz .auto
.f:
    cmp si, ffe_tab + FFE_TABSZ - FFD_SIZE ; (bytes off a disk: fenced)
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
    add ax, [ffe_l + FFL_HEAD]
    mov dx, ax                  ; DX = the chunk's end
    add si, [ffe_l + FFL_HEAD]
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
    cmp word [ffa_pp], 0        ; (a table with no show has no attract)
    je .r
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
    mov byte [ffe_attr], 1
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
    call [ffth + FFTH_ABEGIN]   ; the props that are not lamps: at rest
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
    and cx, 7Fh                 ; (less FFAP_OWN)
    mov ch, cl
    mov al, [ffa_pgi]
.n:
    inc al
    cmp al, ch
    jb .k
    call ffn_turn               ; (the engine's own page comes behind the last: 95.3)
    jc .r
    xor al, al
.k:
    test byte [si], FFAP_OWN
    jnz .ok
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
    dec cl
    jnz .n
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
    cmp byte [ffe_attr], 0
    jne .on
    cmp word [ffs_state], FFST_OVER
    jne .z
    cmp byte [ffe_field], 0
    jne .no
    test byte [ffe_set], FFS_STILL
    jnz .no
    inc word [ffa_ovk]          ; (ffa_keys')
    cmp byte [ffa_auto], 0
    je .no
    cmp word [ffa_pp], 0
    je .no
    cmp byte [ffe_clip], 0FFh
    jne .z1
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
    mov word [ffa_ovk], 0
.z1:
    mov word [ffa_over], 0
.no:
    clc
    ret
.on:
    mov byte [ffe_hide], 1
    cmp byte [ffe_field], 0     ; (once a FRAME, whatever the ball's rate...
    jne .second
    test byte [ffe_set], FFS_STILL
    jnz .done
    inc word [ffa_at]
    call ffa_cam
    cmp byte [ffe_attr], 0        ; (the view was at the plunger: a game began)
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
.second:                        ; ...but the view, by half as much an image, where every
    cmp word [ffa_hold], 0      ; refresh has a line of its own: FLIPPER-SPEC 101.4)
    jne .done
    mov al, [ffe_set]
    and al, FFS_STILL | FFS_RATE2 | FFS_FINE
    cmp al, FFS_RATE2 | FFS_FINE
    jne .done
    call ffa_cam
    jmp short .done

; -----------------------------------------------------------------------------
; ffa_cam - THE VIEW, one image (ATTRACT.md step 3). Leaving for a game: THE
; MOVE of the camera's rule 3 - the card's top speed that way, the last step
; whatever is left, and at once whichever way the pan was going - to the
; nearest line that has the plunger's rest line in the zone; there, the game
; begins. Else a rest counts down; else one step of the card's first speed
; (one scroll row an image on every card: FLIPPER-SPEC 65),
; and at an end the view stands on it, turns and rests half a second. There
; is no easing: every step is one row. (At every refresh with the fine scroll,
; half a row, and half the speed, on each of a frame's two.) Clobbers AX, BX,
; CX, DX, SI, DI
; -----------------------------------------------------------------------------
ffa_cam:
    mov bx, [ffe_l + FFL_DESC]
    lea si, [bx + FFP_CAM1]
    mov al, [ffe_set]
    and al, FFS_RATE2 | FFS_FINE
    cmp al, FFS_RATE2 | FFS_FINE
    jne .sp
    lea si, [bx + FFP_CAM3]
.sp:
    cmp byte [ffa_leave], 0
    jne .leave
    cmp word [ffa_hold], 0
    je .mv
    dec word [ffa_hold]
    ret
.mv:
    mov ax, [si + FFPC_S]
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
    mov ax, [si + FFPC_DN]
    jns .l1                     ; (SUB's flags: MOV keeps them)
    neg cx
    mov ax, [si + FFPC_UP]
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
; key's own image or later - [ffa_wait] is the table's: images it still wants,
; the view standing, before its show is out of the way - the
; frame to answer FFX_NEW (the spine starts the table's song from its top).
; Clobbers everything but
; DS; ES = DS
ffa_begin:
    cmp byte [ffa_wait], 0
    je .go
    dec byte [ffa_wait]
    ret
.go:
    xor ax, ax
    mov [ffe_attr], al
    mov [ffa_leave], al
    mov [ffa_over], ax
    mov [ffe_cdir], al
    inc ax
    mov [ffa_new], al
    call ffe_newgame
    mov byte [ffe_mwl], 0FFh
    ret

; ffa_target - AX = where the view goes to show the plunger: the camera's
; rule 3 for its rest line (ffe_zone). BX = the card's FFC_DESC, SI = the
; speeds, both kept. Clobbers CX, DX, DI
ffa_target:
    call [ffth + FFTH_ATARGET]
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
    xor ah, ah                  ; (its number is the table's to look at)
    xor bh, bh
    xchg ax, bx                 ; BX = the lamp, AX = lit or not
    push cx
    push dx
    push si
    call [ffth + FFTH_ALAMP]
    pop si
    pop dx
    pop cx
    loop .l
.r:
    ret

; -----------------------------------------------------------------------------
; ffa_keys - ffe_keys's: PRESS ANY KEY. A key going down that has no work of its own
; ([ffa_any]) asks for a game in attract (ATTRACT.md "A game begins": the pan
; stops and the view leaves for the plunger), and begins one when a game has been
; over for FFA_OVERK - whoever still works the flippers as the last ball drains is
; to see the score; Enter and R do not wait (ffe_keys). Not with Alt held (the
; window's) nor in a pause. [ffa_kt] = what went down, off the frame's map and the
; last one's (ffe_keys); [ffa_down] = one did, for a table whose ball waits for a
; key (640K's). -> CF = 1: a new game, now. Clobbers AX, BX
; -----------------------------------------------------------------------------
ffa_keys:
    mov al, [ffa_kt]
    or al, al
    jz .no
    test byte [ffe_set], FFS_STILL
    jnz .no
    test byte [ffe_kmap + (KS_ALT >> 3)], 1 << (KS_ALT & 7)
    jnz .no
    mov [ffa_down], al
    cmp byte [ffe_attr], 0
    jne .attr
    cmp word [ffs_state], FFST_OVER
    jne .no
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [bx + FFP_FPS]
    mov bx, ax
    shr bx, 1
    add ax, bx                  ; (a second and a half)
    cmp ax, [ffa_ovk]
    ret                         ; (CF = 1: longer than that)
.attr:
    mov byte [ffa_leave], 1
.no:
    clc
    ret

; every key but those the engine and the spine have work for: Esc, 1, 2, T, U, P, S, F,
; H, L, N, Alt
%macro FFA_ANY 1-*
%assign ffa_i_ 0
%rep 8
 %assign ffa_w_ 0FFFFh
 %rep %0
  %if ((%1) >> 4) = ffa_i_
   %assign ffa_w_ ffa_w_ & ~(1 << ((%1) & 15))
  %endif
  %rotate 1
 %endrep
    dw ffa_w_ & 0FFFFh
 %assign ffa_i_ ffa_i_ + 1
%endrep
%endmacro
ffa_any:    FFA_ANY KS_ESC, KS_1, KS_2, KS_T, KS_U, KS_P, KS_S, KS_F, KS_H, KS_L, KS_N, KS_ALT

; ffa_input - ffe_input's last word: AL = the frame's input. WHAT WAS HELD AS THE GAME
; BEGAN IS NOBODY'S UNTIL IT HAS COME UP: the key that started it, or a flipper's, does
; not charge the plunger or send the ball that waits. [ffa_pmask] = those bits (all, as
; ffe_newgame leaves it), each until an image has seen it clear. Preserves all but AL
ffa_input:
    push bx
    mov bl, [ffa_pmask]
    and bl, al
    mov [ffa_pmask], bl
    xor al, bl
    pop bx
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
    cmp byte [ffe_attr], 0
    je .no
    cmp byte [ffn_pg], 0        ; (the three best scores: AH = 8)
    mov ax, 0800h
    jne .yes
    cmp word [ffa_pp], 0
    je .no
    push bx
    mov bx, [ffa_pp]
    test byte [bx], FFAP_OWN    ; (the table shows it itself)
    pop bx
    jnz .no
    mov al, [ffa_pgi]
    mov ah, 3
.yes:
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
ffa_leave:  db 0                ; ...and a game was asked for: the view leaves
ffa_dir:    db 0                ; the pan: 1 down, 0FFh up
ffa_pgi:    db 0                ; the page that shows
ffa_wait:   db 0                ; images a table keeps a game waiting (ffa_begin)
ffa_ng:     db 0                ; the show's groups
ffa_new:    db 0                ; a game began in this frame (ffa_code)
ffa_down:   db 0                ; ...and one may (ffa_keys)
ffa_pmask:  db 0                ; the inputs that have not come up (ffa_input)
ffa_kt:     db 0                ; a key of no other work went down, if any may
    align 2, db 0
ffa_ovk:    dw 0                ; frames a game has been over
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
