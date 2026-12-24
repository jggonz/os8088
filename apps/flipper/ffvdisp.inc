; =============================================================================
; os8088 - apps/flipper/ffvdisp.inc - THE DISPLAY's part that every card's
; video module has (FLIPPER-SPEC 15), as SOURCE: one copy, included by
; ffvga.asm and ff6845.inc (FLIPPER-SPEC 6.9's rule, and ffdup.txt's ratchet).
; It includes apps/flipper/ffdmd.inc - the display agent's module - with the
; card's writer, and adds the three things the engine asks by verb.
;
; The includer defines FD_VGA, FD_CGA or FD_HERC; FV_DMODE (the card's
; fd_*_mode) and FV_DMODES (how many ways of writing lines it has); the macro
; FV_DHOOK (run after every mode set: the 6845 cards put their own row
; routine in [fd_wvec]); FV_DLINES (a display's lines on the card) and
; FV_DVIEW (the view's); FV_DPITCH and FV_DLPITCH (bytes from a dot row to
; the next, and from a line to the next); FV_DNEAR (lines: a display this
; near the view is brought up to date before it is in it);
; ffv_daddr (BX = 4 x a display -> AX = the offset, DX = the segment of its
; first byte; BX kept); the macro FV_DVIS (the display at BX is the one
; shown from now); ffv_dblank (both displays black); and places FV_DDATA in
; its data.
;
; BOTH DISPLAYS ARE KEPT CURRENT (FLIPPER-SPEC 55). ffdmd.inc's FD_TWO: the
; display the view shows is written first, a line of words whole; the other
; has its own dirty rows and is written a row at a time in what a frame has
; left (FFV_DLATE), so when the view comes to it it is right already and the
; two change places (fd_swap) with nothing to repaint. A clip's frames go to
; the display shown alone; the other holds the words.
; =============================================================================
%define fd_bss ffv_dbss
%define FD_TWO
%define FD_GROUPS               ; a line's dot rows are written together or
%define fd_gs ffv_dgs           ; not at all (ffdmd.inc fd_write; FLIPPER-SPEC 48)
%define fd_ge ffv_dge
%define FD_STEPPED              ; (the clips' clock is the engine's: ffv_dfront)
%include "flipper/ffdmd.inc"
%if FD_ALL != FFV_DALL
 %error "ffabi.inc's FFV_DALL is not ffdmd.inc's FD_ALL"
%endif

%macro FV_DDATA 0
ffv_dtop:   db 0, 10, 16        ; a text line's top dot row: the score's, big;
                                ; the two lines of words, small (sim/ffui.js's
                                ; helm: a rule under the score on row 8, the
                                ; mode's clock on rows 22 and 23)
; the canvas's rows in GROUPS that are written whole (fd_write): the score's
; seven, a line of words' five, the mode's clock's two; any other row alone.
; ffv_dgs: a row's group's first row; ffv_dge: the row past its last
ffv_dgs:    db 0, 0, 0, 0, 0, 0, 0, 7, 8, 9, 10, 10, 10, 10, 10, 15
            db 16, 16, 16, 16, 16, 21, 22, 22
ffv_dge:    db 7, 7, 7, 7, 7, 7, 7, 8, 9, 10, 15, 15, 15, 15, 15, 16
            db 21, 21, 21, 21, 21, 22, 24, 24
%if FD_ROWS != 24 || FV_BARROW != 22
 %error "ffv_dgs and ffv_dge are the display's 24 rows"
%endif
%ifdef FD_WHOLE2
ffv_dcap:   dw 0FFFFh           ; what of an image's time the display shown may have
%endif
ffv_dcur:   db 0FFh             ; the display fd_point was last told (0FFh: none)
ffv_dnone:  db 1                ; no display is in the view
ffv_dpri:   db 0                ; the view is nearly at the other display
ffv_dmode:  db 0                ; FDM_*
    align 2, db 0
ffv_dvl:    dw 0                ; the view's first line, as ffv_dpick was told
ffv_dvp:    dw 0                ; ...and the time before
ffv_dxy:    dw 0, 0, 0, 0       ; the two displays: first byte, first line
ffv_dtxt:   times FFW_COLS + 2 db 0
ffv_dshad:  times 12 + 2 * FFW_COLS db 0 ; what each text line last was (fd_textd,
                                ; fd_smalld)
ffv_dbss:   times FD_BSS db 0   ; the module's own (ffdmd.inc)
%endmacro

; ffv_dinit - ES:DI = the link block: the canvas, the clips, where the two
; displays are, the way lines are written to begin with. Preserves ES, DI
%ifmacro FFV_ONCE 0
    FFV_ONCE
%endif
ffv_dinit:
    push es
    push di
    call fd_init
    mov dx, 0x0802              ; the rule under the score: row 8, dots 2 to 61,
    mov cx, 0x0100 | FFW_BAR    ; dim (the page's helm)
    mov al, 1
    call fd_bar
    pop di
    pop es
    push es
    push di
    mov ax, [es:di + FFL_CLIPO]
    mov dx, [es:di + FFL_CLIPS]
    cmp ax, 0FFFFh
    je .nb
    mov [fd_blob], ax
    mov [fd_blob + 2], dx
.nb:
    mov si, [es:di + FFL_DESC]
    mov es, [es:di + FFL_EDS]   ; ES:SI = this card's FFC_DESC
    mov al, [es:si + FFP_FPS]
    mov [fd_gfps], al
    mov ax, [es:si + FFP_DISP]
    mov [ffv_dxy], ax
    mov ax, [es:si + FFP_DISP + 2]
    mov [ffv_dxy + 2], ax
    mov ax, [es:si + FFP_DISP + 4]
    mov [ffv_dxy + 4], ax
    mov ax, [es:si + FFP_DISP + 6]
    mov [ffv_dxy + 6], ax
    mov al, [es:si + FFP_DMODE]
    mov [ffv_dmode], al
    call FV_DMODE
    FV_DHOOK
    mov byte [ffv_dcur], 0FFh
    pop di
    pop es
    ret
%ifmacro FFV_STAY 0
    FFV_STAY
%endif

; ffv_dfront - FFV_DSHOW's first part on every card: the display the view
; shows pointed at (ffv_dpick), then THE CLIP BROUGHT ON TO THE
; FRAME THE ENGINE SAYS: CX of its frames are to have been decoded (0: no
; clip). The clock is the engine's, off the model's steps (FLIPPER-SPEC 43) -
; fd_tick's own counted the calls made of it, and a frame that made none (a
; long image on the VGA) put the clip a frame behind a hold that is exactly
; its length. A clip that is behind is caught up here, a frame after a frame.
; ZF = 0: no display is in the view. Preserves AX
ffv_dfront:
    push ax
    push cx
    call ffv_dpick
    pop cx
    jcxz .nc
.d:
    cmp byte [fd_play], 1
    jne .nc
    mov ax, [fd_cn]
    sub ax, [fd_left]           ; AX = its frames decoded
    cmp ax, cx
    jae .nc
    cmp word [fd_left], 0       ; (its last frame stays: its end is the
    je .nc                      ; engine's to call, FFV_DCLIP)
    push cx
    call fd_next
    pop cx
    jmp short .d
.nc:
    pop ax
    cmp byte [ffv_dnone], 0
    ret

; ffv_dpick - DI = the view's first line (the card's FFV_DSHOW gives it).
; WHICH DISPLAY IS THE ONE SHOWN, and the other kept ready:
;   the view shows a display that is not the one pointed at: the two change
;       places (fd_swap) and both are pointed at again. Nothing is repainted
;       - the one that comes into view has been written all along
;       (FFV_DLATE) - unless a clip shows, which the other never has;
;   no display in the view and A CLIP SHOWS: the display the view is GOING
;       TO is the one pointed at, so the clip is on it before the view
;       arrives (a wormhole's clip starts on one display and its camera goes
;       to the other's);
;   the other display within FV_DNEAR lines of the view and behind:
;       [ffv_dpri] - FFV_DLATE writes IT first, so that it is right before a
;       line of it shows. In the frame's spare time still: its rows forced
;       there and then, whatever the frame had, were 30k to 76k clocks in
;       the frames a chasing camera has least in, and those frames were late
;       (measured, FLIPPER-SPEC 55). FV_DNEAR is two images of the camera's
;       top speed.
; [ffv_dnone] = 1 when neither is in the view. Clobbers everything but DS
ffv_dpick:
    mov ax, [ffv_dvl]
    mov [ffv_dvp], ax
    mov [ffv_dvl], di
    mov byte [ffv_dpri], 0
    mov al, [ffv_dcur]
    push ax
    call ffv_dchoose
    pop ax
    jc .turn
    cmp byte [ffv_dcur], 0FFh
    je .r                       ; (never pointed: nothing has been in view)
    cmp word [fd_src], fd_tcv
    je .near
    cmp byte [ffv_dnone], 0     ; a clip shows, and no display is in the
    je .r                       ; view: the one the view is GOING TO (the
    mov di, [ffv_dvl]           ; clip's camera has left the pointed one) -
    cmp di, [ffv_dvp]           ; which is the other, when the view moved
    je .r                       ; away from the pointed display's side
    mov bl, [ffv_dcur]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [ffv_dxy + bx + 2]
    cmp ax, di                  ; CF = 1: the pointed display is above the view
    mov ax, di
    jc .up
    cmp ax, [ffv_dvp]           ; (it is below: going to the other is going UP)
    jae .r
    jmp short .go
.up:
    cmp ax, [ffv_dvp]
    jbe .r
.go:
    mov al, [ffv_dcur]
    xor byte [ffv_dcur], 1
    mov bl, [ffv_dcur]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    jmp short .turn
.near:
    cmp byte [fd_nd2], 0
    je .r
    mov di, [ffv_dvl]
    xor byte [ffv_dcur], 1
    call ffv_ddist              ; the other display: how far from the view
    xor byte [ffv_dcur], 1
    cmp ax, FV_DNEAR
    ja .r
    mov byte [ffv_dpri], 1
.r:
    ret
.turn:                          ; BX = 4 x the display shown from now, AL =
    cmp al, 0FFh                ; the one that was (0FFh: none - the launch,
    jne .swap                   ; or the lines' mode changed: both displays
    push bx                     ; owe everything)
    call fd_repaint
    call fd_repaint2
    pop bx
    jmp short .point
.swap:
    push bx
    call fd_swap
    pop bx
.point:
    call ffv_daddr              ; AX, DX = its first byte
    FV_DVIS
    push bx
    mov bx, FV_DPITCH
    mov cx, FV_DLPITCH
    call fd_point
    pop bx
    xor bx, 4                   ; ...and the other's
    call ffv_daddr
    mov bx, FV_DPITCH
    jmp fd_point2

; ffv_ddist - DI = the view's first line: AX = how many lines the display
; pointed at ([ffv_dcur]) is from the view (0: in it). Clobbers BX, DX
ffv_ddist:
    mov bl, [ffv_dcur]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [ffv_dxy + bx + 2]  ; its first line
    mov dx, di
    add dx, FV_DVIEW
    sub ax, dx                  ; below the view: first - (top + view) + 1
    jae .below
    mov ax, di
    mov dx, [ffv_dxy + bx + 2]
    add dx, FV_DLINES
    sub ax, dx                  ; above it: top - (first + lines) + 1
    jae .above
    xor ax, ax
    ret
.below:
.above:
    inc ax
    ret

; ffv_dlate - FFV_DLATE's part on every card (FLIPPER-SPEC 55, 105.5): AX = the
; budget, ffdmd's units, CF = 1 when the display shown may be written (the
; card's own test: no ball's box is by it). The display shown first - or the
; one last shown, when none is in the view - a line whole (fd_write); the
; OTHER with what that left, a row at a time (fd_write2), when a row's worth
; is left - and FIRST when the view is nearly at it ([ffv_dpri]).
; -> AL = 1 + 2 + 4 when rows of the display shown were written, 2 when rows
; of the other were; AH = the rows that still wait, both displays.
; Clobbers everything but DS
ffv_dlate:
    mov bx, 0
    pushf
    cmp byte [ffv_dcur], 0FFh
    je .x0
    cmp byte [ffv_dpri], 0
    je .shown
    call .other                 ; (the view is nearly at it)
    mov ax, [fd_bl]
.shown:
    popf
    jnc .oth
%ifdef FD_WHOLE2
    cmp ax, [ffv_dcap]          ; (a chase: one line an image, 105.5)
    jbe .cap
    mov ax, [ffv_dcap]
.cap:
    cmp ax, [fd_min]            ; (nothing fits, as the last look had it, and no row
    jae .look                   ; has come since)
    mov cl, [fd_nd]
    cmp cl, [fd_nm]
    je .oth
.look:
%endif
    push bx
    mov byte [fd_nof], 1        ; (this is spare time: nothing is forced in it)
    call fd_write
    mov byte [fd_nof], 0
    pop bx
    jz .v0
    or bl, 7
.v0:
    mov ax, [fd_bl]
.oth:
    cmp byte [ffv_dpri], 0
    jne .x
    call .other
.x:
    mov al, bl
    mov ah, [fd_nd]
    add ah, [fd_nd2]
    ret
.x0:
    popf
    jmp short .x
.other:                         ; AX = the budget: the other display's rows
    cmp ax, FD_ROWC + FD_ROWB   ; (a whole row's worth: the first row of a
    jb .o1                      ; call goes whatever it costs)
%ifdef FD_WHOLE2
    shl ax, 1                   ; (nothing of it goes to the glass: half the price)
%endif
    push bx
    call fd_write2
    pop bx
%ifdef FD_WHOLE2
    pushf
    shr word [fd_bl], 1
    popf
    jz .o2                      ; (no line of it fits: what there is, is the shown's)
%else
    jz .o1
%endif
    or bl, 2
.o2:
    ret
.o1:
    mov [fd_bl], ax
    ret

; ffv_dzero - ES:DI = a display's first byte, DX = bytes from a line's end to
; the next line's start: its FV_DLINES lines of 32 bytes zeroed. Clobbers AX,
; BX, CX, DI
ffv_dzero:
    mov bx, FV_DLINES
    xor ax, ax
.l:
    mov cx, 16
    rep stosw
    add di, dx
    dec bx
    jnz .l
    ret

; ffv_dchoose - DI = the view's first line (FV_DVIEW lines of it): which
; display it shows. [ffv_dnone] = 1 when neither. CF = 1 when the one it
; shows is not the one pointed at: BX = 4 x that display, and [ffv_dcur] is
; it from now. Clobbers AX, BX, DX
ffv_dchoose:
    xor bx, bx
.d:
    mov ax, [ffv_dxy + bx + 2]
    mov dx, di
    add dx, FV_DVIEW
    cmp ax, dx
    jae .n
    add ax, FV_DLINES
    cmp ax, di
    ja .found
.n:
    add bx, 4
    cmp bx, 8
    jb .d
    mov byte [ffv_dnone], 1
    clc
    ret
.found:
    mov byte [ffv_dnone], 0
    mov al, bl
    shr al, 1
    shr al, 1
    cmp al, [ffv_dcur]
    je .same
    mov [ffv_dcur], al
    stc
    ret
.same:
    clc
    ret

; FFV_DTEXT - AL = a line, AH = its shade, ES:SI = its characters: onto the
; text layer, only what is not what the line last was (fd_textd, fd_smalld;
; WireBall's wv_hud rule, apps/wireball/wbvideo.inc:624). Line 0 is the
; score's, FFW_LINE characters of the 5 x 7 font in pairs; lines 1 and 2 are
; FFW_COLS of the 3 x 5 (FLIPPER-SPEC 29). AL = 3: the mode's clock - CX of
; its FFW_BAR dots bright, the rest dark
FV_BARROW   equ 22              ; the clock's two dot rows
ffv_v_dtext:
    FF_VERB_IN
    cld
    cmp al, 3
    je .bar
    cmp al, 4
    jb .line
    jne .n4
    mov dx, 1000h               ; (AL = 4: the last eight rows)
    mov cx, 8
.n4:
    cmp al, 6
    jb .pic0
    je .anew
    cmp al, 7
    jne .rect
    mov ax, fd_font3            ; AL = 7: WHERE THE LETTERS ARE, in this segment:
    mov dx, fd_font             ; the 3 x 5, the 5 x 7 and its rows' dots
    mov cx, fd_dbl
    FF_VERB_OUT
.pic0:
    jmp .pic
.rect:                          ; AL = 8: CH rows from DH, CL bytes of each from DL,
    push cx                     ; as they are at ES:SI
    push dx
    push ds
    push es
    pop ds
    pop es
    mov al, dh
    xor ah, ah
%rep 4
    shl ax, 1
%endrep
    add al, dl
    add ax, fd_tcv
    mov di, ax
    mov dl, ch
    mov bl, cl
    xor bh, bh
    mov ax, FD_ROWB
    sub ax, bx                  ; AX = from a row's end to the next
.rr:
    mov cx, bx
    rep movsb
    add si, ax
    add di, ax
    dec dl
    jnz .rr
    push es
    pop ds
    pop dx
    pop cx
    add cl, dl
    dec cx                      ; CL = the last byte
    call fd_mark
    FF_VERB_OUT
.anew:
    ; AL = 6: THE LINES' LAYER AS IT BEGAN, after a table's own pages: dark, the
    ; rule, no line on it
    push ds
    pop es
    xor ax, ax
    mov di, fd_tcv
    mov cx, FD_ROWS * FD_ROWB / 2
    rep stosw
    mov di, ffv_dshad
    mov cx, (12 + 2 * FFW_COLS) / 2
    dec ax
    rep stosw
    xor dx, dx                  ; (every row is owed)
    mov cx, (FD_ROWS << 8) | (FD_ROWB - 1)
    call fd_mark
    mov dx, 0x0802
    mov cx, 0x0100 | FFW_BAR
    mov al, 1
    call fd_bar
    FF_VERB_OUT
.line:
    push ax
    push ds
    push es
    pop ds
    pop es                      ; DS:SI = the engine's text, ES = ours
    mov di, ffv_dtxt
    mov cx, FFW_COLS / 2
    rep movsw
    push es
    pop ds
    pop ax
    mov bl, al
    xor bh, bh
    mov dh, [ffv_dtop + bx]     ; the line's top dot row
    mov si, ffv_dtxt
    or bl, bl
    jnz .small
    mov byte [ffv_dtxt + FFW_LINE], 0
    mov di, ffv_dshad
    xor dl, dl
    mov al, ah
    call fd_textd
    jmp short .out
.small:
    mov cl, 4
    shl bx, cl
    lea di, [bx + ffv_dshad + 12 - FFW_COLS]
    mov al, ah
    call fd_smalld
    jmp short .out
.bar:
    cmp cx, FFW_BAR
    jbe .b1
    mov cx, FFW_BAR
.b1:
    jcxz .b2
    push cx
    mov dx, (FV_BARROW << 8) | 2
    mov ch, 2
    mov al, 3
    call fd_bar
    pop cx
.b2:
    mov dl, cl
    add dl, 2                   ; DL = the first dark dot
    neg cl
    add cl, FFW_BAR             ; CL = the dark ones
    jz .out
    mov dh, FV_BARROW
    mov ch, 2
    xor al, al
    call fd_bar
.out:
    FF_VERB_OUT
.pic:
    ; DOT ROWS AS THEY ARE TO BE (FLIPPER-SPEC 58.5, 86), CX of them from DH, 16
    ; canvas bytes each at the engine's ES:SI: a row's bytes from the first that differs
    ; to the last are stored and marked
    ; - a blink of one cell is its four bytes on six rows, not eight rows
    FV_DPAGE
    push ds
    push es
    pop ds
    pop es                      ; DS:SI = the engine's rows, ES = ours
    mov dl, cl                  ; DL = the rows
    mov al, dh
    xor ah, ah
%rep 4
    shl ax, 1
%endrep
    add ax, fd_tcv
    mov di, ax
.pr:
    mov cx, FD_ROWB / 2         ; (by words: the first that differs...
    repe cmpsw
    je .pn
    mov bl, FD_ROWB / 2 - 1
    sub bl, cl
    shl bl, 1                   ; BL = its first byte
    shl cx, 1
    add si, cx                  ; ...and from the row's end the last)
    add di, cx
    push si
    push di
    dec si
    dec si
    dec di
    dec di
    mov cx, FD_ROWB / 2
    std
    repe cmpsw
    cld
    mov bh, cl
    shl bh, 1
    inc bh                      ; BH = its last byte
    pop di
    pop si
    push si
    push di
    sub si, FD_ROWB
    sub di, FD_ROWB
    xor ch, ch
    mov cl, bl
    add si, cx
    add di, cx
    mov cl, bh
    sub cl, bl
    inc cx
    shr cx, 1
    rep movsw                   ; those between go in
    push ds
    push es
    pop ds
    push dx
    mov dl, bl
    mov cl, bh
    mov ch, 1
    call fd_mark
    pop dx
    pop ds
    pop di
    pop si
.pn:
    inc dh
    dec dl
    jnz .pr
    push es
    pop ds
    mov di, ffv_dshad + 12 + FFW_COLS ; (line 2's words are not on its rows)
    mov cx, FFW_COLS / 2
    mov ax, 0FFFFh
    rep stosw
    FF_VERB_OUT

; FFV_DCLIP - AL = a clip to start -> AX = its frames, 0 when
; there is no such clip here (the Hercules's tilt); 0FFh: stop the clip, 0FEh:
; the next way of writing lines (every line, every other, ...)
ffv_v_dclip:
    FF_VERB_IN
    cld
    cmp al, 0FEh
    je .mode
    ja .stop
    call fd_start
    mov ax, 0
    jc .out
    mov ax, [fd_cn]
    jmp short .out
.stop:
    FV_DBEGIN 0
    call fd_stop                ; (every row of the display shown owed to the
    jmp short .out              ; glass again, from the text layer)
.mode:
    mov al, [ffv_dmode]
    inc al
    cmp al, FV_DMODES
    jb .m1
    xor al, al
.m1:
    mov [ffv_dmode], al
    call FV_DMODE
    FV_DHOOK
    call ffv_dblank
    mov byte [ffv_dcur], 0FFh   ; (pointed at again: every row dirty)
.out:
    FF_VERB_OUT
