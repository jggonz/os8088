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
; FV_DVIEW (the view's); ffv_dblank (both displays black); and places
; FV_DDATA in its data.
; =============================================================================
%define fd_bss ffv_dbss
%define FD_GROUPS               ; a line's dot rows are written together or
%define fd_gs ffv_dgs           ; not at all (ffdmd.inc fd_write; FLIPPER-SPEC 48)
%define fd_ge ffv_dge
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
ffv_dcur:   db 0FFh             ; the display fd_point was last told (0FFh: none)
ffv_dnone:  db 1                ; no display is in the view
ffv_dmode:  db 0                ; FDM_*
    align 2, db 0
ffv_dxy:    dw 0, 0, 0, 0       ; the two displays: first byte, first line
ffv_dtxt:   times FFW_COLS + 2 db 0
ffv_dshad:  times 12 + 2 * FFW_COLS db 0 ; what each text line last was (fd_textd,
                                ; fd_smalld)
ffv_dbss:   times FD_BSS db 0   ; the module's own (ffdmd.inc)
%endmacro

; ffv_dinit - ES:DI = the link block: the canvas, the clips, where the two
; displays are, the way lines are written to begin with. Preserves ES, DI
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

; ffv_dfront - FFV_DSHOW's first part on every card: the display the view
; shows pointed at (the module's ffv_dpick), then THE CLIP BROUGHT ON TO THE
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

; FFV_DCLIP - AL = a clip to start (AH = FDP_*) -> AX = its frames, 0 when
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
    call fd_stop
    jmp short .out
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
