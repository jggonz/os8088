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
%include "flipper/ffdmd.inc"
%if FD_ALL != FFV_DALL
 %error "ffabi.inc's FFV_DALL is not ffdmd.inc's FD_ALL"
%endif

%macro FV_DDATA 0
ffv_dtop:   db 0, 8, 17         ; a text line's top dot row
ffv_dcur:   db 0FFh             ; the display fd_point was last told (0FFh: none)
ffv_dnone:  db 1                ; no display is in the view
ffv_dmode:  db 0                ; FDM_*
    align 2, db 0
ffv_dxy:    dw 0, 0, 0, 0       ; the two displays: first byte, first line
ffv_dtxt:   times FFW_LINE + 2 db 0
ffv_dshad:  times 3 * 12 db 0   ; what each text line last was (fd_textd)
ffv_dbss:   times FD_BSS db 0   ; the module's own (ffdmd.inc)
%endmacro

; ffv_dinit - ES:DI = the link block: the canvas, the clips, where the two
; displays are, the way lines are written to begin with. Preserves ES, DI
ffv_dinit:
    push es
    push di
    call fd_init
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
; shows pointed at (the module's ffv_dpick), then a clip's next frame when it
; is due. ZF = 0: no display is in the view. Preserves AX
ffv_dfront:
    push ax
    call ffv_dpick
    call fd_tick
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

; FFV_DTEXT - AL = a line (0..2), AH = its shade, ES:SI = its ten characters:
; onto the text layer, only the pairs that are not what the line last was
; (fd_textd; WireBall's wv_hud rule, apps/wireball/wbvideo.inc:624)
ffv_v_dtext:
    FF_VERB_IN
    cld
    push ax
    push ds
    push es
    pop ds
    pop es                      ; DS:SI = the engine's text, ES = ours
    mov di, ffv_dtxt
    mov cx, FFW_LINE / 2
    rep movsw
    xor al, al
    stosb
    push es
    pop ds
    pop ax
    mov bl, al
    xor bh, bh
    mov dh, [ffv_dtop + bx]     ; the line's top dot row
    mov di, bx
    shl di, 1
    add di, bx
    shl di, 1
    shl di, 1                   ; x 12
    add di, ffv_dshad
    xor dl, dl
    mov al, ah
    mov si, ffv_dtxt
    call fd_textd
    FF_VERB_OUT

; FFV_DCLIP - AL = a clip to start (AH = FDP_*), 0FFh: stop the clip, 0FEh:
; the next way of writing lines (every line, every other, ...)
ffv_v_dclip:
    FF_VERB_IN
    cld
    cmp al, 0FEh
    je .mode
    ja .stop
    call fd_start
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
