; =============================================================================
; os8088 - cpw_thm.inc
;
; The wide Theme page (SPEC.md 135.11), assembled into CPWIDE.DRV after the
; chrome (cpwide.inc %includes it). Prefix `cpt_`. ES = the asset view, DS =
; KERNEL_SEG, the gfx lock held, every coordinate CONTENT-relative (the kit's
; contract, SPEC.md 135.5). Internal procs clobber what they like but ES, DS.
;
; WHAT IS DRAWN. Four preview cards, the eight Color presets, an Effects group
; (window animations, SPEC.md 11.99) and a Screen Saver group. Cards, swatches
; and the saver's picture are ONE table-driven rect interpreter (cpt_elems):
; a row of five bytes is a colour and a rect whose coordinates are relative to
; an origin, bit 7 meaning "from the far edge". A colour byte is a field of
; the 10-byte theme row copied into the working area (0-9), or 80h + a colour.
;
; WHAT A CLICK DRAWS: nothing of the cards or the swatches. cp_thm_apply /
; cp_thm_pre ask cp_repost, ui_task repaints every window - this one through
; CWV_PAINT - so the selection frame moves with the world, once.
; =============================================================================

%ifdef KERN_BIG
section .modv

CPT_TOP     equ 52              ; the cards' top
CPT_L       equ CPW_PX + 8      ; the groups' and the first card's left

; --- the page's working bytes: the page block (CPW_W_PAGE, 80), this page's
; --- whole while it shows (SPEC.md 135.5.1); rebuilt on every paint ---------
CPT_W       equ CPW_W_PAGE + 0  ; dw card width             } cpt_geo lays
CPT_H       equ CPW_W_PAGE + 2  ; dw card height            } these six out
CPT_TG      equ CPW_W_PAGE + 4  ; dw the presets group's top} in this order
CPT_TE      equ CPW_W_PAGE + 6  ; dw the Effects / Screen Saver groups' top
CPT_GW      equ CPW_W_PAGE + 8  ; dw the half groups' width
CPT_SX      equ CPW_W_PAGE + 10 ; dw the Screen Saver group's left
CPT_X0      equ CPW_W_PAGE + 12 ; dw the interpreter's origin x ...
CPT_Y0      equ CPW_W_PAGE + 14 ; dw ... y
CPT_R       equ CPW_W_PAGE + 16 ; dw the far edge: x of the last column ...
CPT_B       equ CPW_W_PAGE + 18 ; dw ... y of the last row (origin-relative)
CPT_PX      equ CPW_W_PAGE + 20 ; dw a press: x ...
CPT_PY      equ CPW_W_PAGE + 22 ; dw ... y
CPT_CI      equ CPW_W_PAGE + 29 ; db the card being drawn
CPT_ROW     equ CPW_W_PAGE + 30 ; 10 bytes: the theme row being drawn
%if CPT_ROW + 10 > CPW_W_PAGE + CPW_W_PAGEN
  %error "cpw_thm: the Theme page outgrew the page's working bytes"
%endif
%if CPT_H != CPT_W + 2 || CPT_TG != CPT_W + 4 || CPT_TE != CPT_W + 6 || CPT_GW != CPT_W + 8 || CPT_SX != CPT_W + 10
  %error "cpw_thm: cpt_geo lays CPT_W..CPT_SX out one word after another"
%endif
%if CPT_Y0 != CPT_X0 + 2 || CPT_R != CPT_X0 + 4 || CPT_B != CPT_X0 + 6
  %error "cpw_thm: the interpreter's origin and far edge are X0, Y0, R, B"
%endif
%if CPG_SAVER != CPG_THMCUST + 1
  %error "cpw_thm: cpw_thm_up picks its op by adding the button"
%endif

CPT_ID_CUST equ CPW_ID0 + 1     ; the armed ids: Customize... and Settings...
CPT_ID_SAVE equ CPW_ID0 + 2
CPT_ID_ANIM equ CPW_ID0 + 3     ; ...and the Window animations check box
CPT_CKL     equ OS88UI_GW + 6   ; a check box's label, from its box's left
CPT_CKX     equ CPT_L + 5       ; the Effects check box's left: its label on
                                ; a byte (font_run's single store, SPEC.md 6.1.1)
%if (CPT_CKX + CPT_CKL) % 8
  %error "cpw_thm: the Window animations label is off a byte"
%endif

R_          equ 80h             ; "from the far edge", in a table's coordinate

; -----------------------------------------------------------------------------
; cpt_geo - the page's geometry from the content box (SPEC.md 135.11)
; out: CPT_W..CPT_SX; AX DI spent
; -----------------------------------------------------------------------------
cpt_geo:
    mov di, CPT_W
    mov ax, [es:CPW_W_CW]
    sub ax, CPT_L + 32          ; (CW - 161) / 4
    shr ax, 1
    shr ax, 1
    stosw                       ; CPT_W
    mov ax, [es:CPW_W_CH]
    sub ax, CPW_H1 - TITLE_H - 1
    shr ax, 1
    add ax, 84
    stosw                       ; CPT_H
    add ax, CPT_TOP + 8
    stosw                       ; CPT_TG
    add ax, 68
    stosw                       ; CPT_TE
    mov ax, [es:CPW_W_CW]
    sub ax, CPT_L + 16          ; (CW - 145) / 2
    shr ax, 1
    stosw                       ; CPT_GW
    add ax, CPT_L + 8
    stosw                       ; CPT_SX
    ret

; -----------------------------------------------------------------------------
; cpw_thm_paint - the whole page (cpw_page's, while [cp_sel] is CP_ITHM)
; -----------------------------------------------------------------------------
cpw_thm_paint:                  ; (cpw_page has cleared CPW_D_ON: the page
                                ; block is this page's now, SPEC.md 135.5.1)
    call cpd_ground             ; the ground, the page area to the status rule
    call cpt_geo
    xor bx, bx                  ; --- the four cards
.card:
    push bx
    mov ax, [es:CPT_W]
    add ax, 8
    mul bx
    add ax, CPT_L
    mov [es:CPT_X0], ax
    mov al, bl
    call cpt_card
    pop bx
    inc bx
    cmp bx, 4
    jb .card
    mov ax, CPT_L               ; --- COLOR PRESETS
    mov bx, [es:CPT_TG]
    call cpt_r9
    lea dx, [bx + 59]
    mov si, cpt_s_pre
    call cpk_group
    mov di, CPT_X0              ; the swatches' 36x40 cells: the first's
    mov ax, CPT_L + 10          ; origin, and the far edge they all share
    stosw
    lea ax, [bx + 16]
    stosw
    mov ax, 35
    stosw
    mov al, 39
    stosw
    xor bp, bp                  ; BP = past the live preset's row, 0 none
    cmp byte [thm_kind], THM_COLOR
    jb .nl                      ; Bright / Dark: no preset is live
    mov al, [drv_cfg + CFG_THMP]
    mov ah, THM_PRESET_ROWB
    mul ah
    add ax, cpt_pre + THM_PRESET_ROWB
    xchg ax, bp
.nl:
    mov si, cpt_pre
.sw:
    push ds                     ; swatch by swatch: its row into the scratch
    push cs
    pop ds
    mov di, CPT_ROW
    mov cx, THM_PRESET_ROWB
    rep movsb                   ; (SI = the next row)
    pop ds
    push si
    cmp si, bp
    mov si, cpt_swbody
    jne .nr
    mov si, cpt_swring          ; ...the live one wears the ring first
.nr:
    call cpt_elems
    add word [es:CPT_X0], 38
    pop si
    cmp si, cpt_pre + THM_PRESET_N * THM_PRESET_ROWB
    jb .sw
    xor ax, ax
    call cpt_btn
    call cpk_button             ; Customize...
%ifdef WM_ANIM
    mov ax, CPT_L               ; --- Effects
    mov bx, [es:CPT_TE]
    mov cx, [es:CPT_GW]
    add cx, CPT_L - 1
    lea dx, [bx + 55]
    mov si, cpt_s_eff
    call cpk_group
    mov cx, CPT_CKX + CPT_CKL   ; its check box's label...
    lea dx, [bx + 18 + 2]
    mov si, cpt_s_anim
    mov ax, (CWHITE << 8) | CBLACK
    xor bl, bl
    call cpw_run
    xor cl, cl                  ; ...and the box (SPEC.md 13.15)
    call cpt_anim
%endif
    mov ax, [es:CPT_SX]         ; --- Screen Saver
    mov bx, [es:CPT_TE]
    call cpt_r9
    lea dx, [bx + 55]
    mov si, cpt_s_sav
    call cpk_group
    mov di, CPT_X0              ; its picture, 96x34
    add ax, 8
    stosw
    lea ax, [bx + 18]
    stosw
    mov ax, 95
    stosw
    mov al, 33
    stosw
    mov si, cpt_sav
    call cpt_elems
    mov al, 1
    call cpt_btn
    jmp cpk_button              ; Settings...

; cpt_r9 - CX = the content's width - 9: a right-hand group's right edge (this
; page's and the Wallpaper page's). Keeps the rest
cpt_r9:
    mov cx, [es:CPW_W_CW]
    sub cx, 9
    ret

%ifdef WM_ANIM
; cpt_anim - the Window animations check box: the system's (os88ui_glyph
; through CPG_GLYPH, SPEC.md 13.15), ticked while [wm_animon]; CL = 1 drawn
; pressed. AX BX CX DX spent
cpt_anim:
    mov al, OS88UI_GCHECK
    cmp byte [wm_animon], 0
    je .off
    or al, OS88UI_GON
.off:
    or cl, cl
    jz .up
    or al, OS88UI_GDOWN
.up:
    mov cx, CPT_CKX
    add cx, [es:CPW_W_OX]
    mov dx, [es:CPT_TE]
    add dx, 18
    add dx, [es:CPW_W_OY]
    xor bl, bl
    mov ah, CPG_GLYPH
    jmp cpw_gate

; cpt_arect - the box and its label as one target: AX/BX/CX/DX, content
cpt_arect:
    mov ax, CPT_CKX
    mov bx, [es:CPT_TE]
    add bx, 18
    mov cx, CPT_CKX + CPT_CKL + (cpt_s_tabs - cpt_s_anim - 1) * 8 - 1
    lea dx, [bx + OS88UI_GW - 1]
    ret
%endif

; -----------------------------------------------------------------------------
; cpt_card - one preview card
; in:  AL = 0..3 (a THM_*), [CPT_X0] = its left; its top is CPT_TOP
; The ring (blue 2px when it is the live theme, black 1px), the miniature, the
; name. The row is thm_tab's, or the live Color row for Color and Windows.
; -----------------------------------------------------------------------------
cpt_card:
    mov [es:CPT_CI], al
    call cpt_rowp               ; (a Windows card wears the Color row)
    mov di, CPT_ROW
    mov cx, THM_ROW_BYTES
    rep movsb                   ; DS = the kernel's, ES = the view's
    mov al, CWHITE              ; byte 9 (the menu's XOR mask) is the window
    cmp byte [es:CPT_CI], THM_WIN   ; FACE here: white, grey on the Windows
    jne .face                   ; card
    mov al, CLGRAY
.face:
    mov [es:CPT_ROW + 9], al
    mov di, CPT_Y0              ; the miniature's origin and far edge
    mov ax, CPT_TOP
    stosw
    mov ax, [es:CPT_W]
    sub ax, 3
    stosw                       ; CPT_R
    mov ax, [es:CPT_H]
    sub ax, 19
    stosw                       ; CPT_B
    mov al, CBLACK              ; --- the ring
    mov bp, 1                   ; BP = its width: 2 is the live theme's
    mov ah, [es:CPT_CI]
    cmp ah, [thm_kind]
    jne .ring
    mov al, CBLUE
    inc bp
.ring:
    mov [gfx_color], al
    mov ax, [es:CPT_X0]
    mov cx, [es:CPT_W]
    add cx, ax
    dec cx
    mov bx, CPT_TOP
    mov dx, [es:CPT_H]
    add dx, CPT_TOP - 1
    mov si, bp
    call cpt_frame
    mov si, cpt_ct              ; --- the miniature (cpt_elems keeps BP)
    call cpt_elems
    cmp byte [es:CPT_CI], THM_WIN
    jne .name
    call cpt_elems              ; ...and the Windows card's taskbar
.name:
    mov bl, [es:CPT_CI]         ; --- its name, centred
    xor bh, bh
    shl bx, 1
    mov si, [cs:cpt_nm + bx]
    mov di, [cs:cpt_ntw + bx]   ; DI = its width
    mov cx, [es:CPT_W]
    sub cx, di
    shr cx, 1
    add cx, [es:CPT_X0]
    add cx, 4                   ; CX = its left, the nearest byte (font_run's
    and cl, 0F8h                ; single store, SPEC.md 6.1.1)
    add di, cx                  ; DI = past it
    mov dx, [es:CPT_H]
    add dx, CPT_TOP - 14        ; the text's top; the label is 16 rows
    mov ax, (CWHITE << 8) | CBLACK
    cmp bp, 1
    je .run
    push cx                     ; the live one: a blue bar - the four spans
    mov byte [gfx_color], CBLUE ; round the run, then the run on blue
    mov ax, [es:CPT_X0]
    inc ax
    inc ax                      ; AX = the bar's left
    mov cx, ax
    add cx, [es:CPT_W]
    sub cx, 5                   ; CX = its right
    mov bx, dx
    sub bx, 4
    dec dx
    call cpw_fill               ; above
    add bx, 12
    add dx, 12
    call cpw_fill               ; below
    sub bx, 8
    sub dx, 4                   ; (BX/DX = the text's rows)
    xchg ax, di
    call cpw_fill               ; right of the text
    xchg ax, di
    pop cx
    push cx
    dec cx
    call cpw_fill               ; left of it
    pop cx
    mov dx, bx
    mov ax, (CBLUE << 8) | CWHITE
.run:
    xor bl, bl
    jmp cpw_run

; cpt_rowp - AL = a THM_*: SI = its thm_tab row, the Color row for Windows
; (the live one: Color and Windows share it). AX spent
cpt_rowp:
    cmp al, THM_COLOR
    jbe .r
    mov al, THM_COLOR
.r:
    mov ah, THM_ROW_BYTES
    mul ah
    add ax, thm_tab
    xchg ax, si
    ret

; cpt_frame - a frame of thickness SI inside AX/BX/CX/DX, in the pen: four
; fills that do not overlap (top, bottom, left, right). Keeps every register
; (the cards' rings here, the Wallpaper page's cpl_ring)
cpt_frame:
    push dx
    lea dx, [bx + si - 1]
    call cpw_fill               ; top
    pop dx
    push bx
    mov bx, dx
    sub bx, si
    inc bx
    call cpw_fill               ; bottom
    pop bx
    push bx
    push dx
    add bx, si
    sub dx, si
    push cx
    mov cx, ax
    add cx, si
    dec cx
    call cpw_fill               ; left
    pop cx
    push ax
    mov ax, cx
    sub ax, si
    inc ax
    call cpw_fill               ; right
    pop ax
    pop dx
    pop bx
    ret

; -----------------------------------------------------------------------------
; cpt_elems - the rect interpreter
; in:  SI = a table in the image (CS), [CPT_X0/Y0/R/B] the origin and the far
;      edge, [CPT_ROW] the theme row. Rows of five bytes: colour, x1, y1, x2,
;      y2; a colour byte of FFh ends the table. A row field that is
;      THM_DITHER is the 50% dither desktop (gfx_fill_gray)
; out: SI = past the terminator; AX BX CX DX DI spent, BP kept
; -----------------------------------------------------------------------------
cpt_elems:
    ; STKBALANCE-LOOP: .c pushes one coordinate a turn, four turns (CX = 4), and the four pops follow it
    cs lodsb
    cmp al, 0xFF
    je .end
    test al, 80h
    jz .fld
    and al, 0Fh
    jmp short .col
.fld:
    cbw
    xchg ax, bx
    mov al, [es:CPT_ROW + bx]
.col:
    xchg ax, di                 ; DI = the pen
    mov bx, CPT_X0
    mov dx, CPT_Y0              ; BX/DX swap a turn: x1 y1 x2 y2 (the
    mov cx, 4                   ; working area is a bss LABEL of the image,
.c:                             ; so no xor of two addresses - pass 2, +2).
                                ; x1, y1, x2, y2: from the origin, or back
    cs lodsb                    ; from the far edge
    xor ah, ah
    test al, R_
    jz .p
    and al, 7Fh
    neg ax
    add ax, [es:bx + CPT_R - CPT_X0]
.p:
    add ax, [es:bx]
    push ax
    xchg bx, dx
    loop .c
    pop dx
    pop cx
    pop bx
    pop ax
    xchg ax, di
    cmp al, THM_DITHER
    je .gray
    mov [gfx_color], al
    xchg ax, di
    call cpw_fill
    jmp short cpt_elems
.gray:
    xchg ax, di
    add ax, [es:CPW_W_OX]
    add cx, [es:CPW_W_OX]
    add bx, [es:CPW_W_OY]
    add dx, [es:CPW_W_OY]
    call KERNEL_SEG:cw_gfx_fill_gray
    jmp short cpt_elems
.end:
    ret

; -----------------------------------------------------------------------------
; cpt_btn - a button's rect and label. AL = 0 Customize..., 1 Settings...
; out: AX/BX/CX/DX = the rect, SI = the label (an image string), DI = 0 its
; look (the button proc cpt_press, cpt_at and the rest take)
; -----------------------------------------------------------------------------
cpt_btn:
    xor di, di
    or al, al
    jnz .set
    mov cx, [es:CPW_W_CW]       ; (each label on a byte: the content width
    sub cx, 21                  ; is 8n, so CW - 124 is 4 before one)
    mov ax, cx
    sub ax, 103
    mov bx, [es:CPT_TG]
    add bx, 27
    mov si, cpt_s_cust
    jmp short .y
.set:
    mov ax, [es:CPT_SX]         ; (SX = 8n + 4: (CW - 145) / 2 + 137)
    add ax, 120
    mov cx, ax
    add cx, 95
    mov bx, [es:CPT_TE]
    add bx, 26
    mov si, cpt_s_set
.y:
    lea dx, [bx + 17]
    ret

; cpt_hit - is the press ([CPT_PX/PY]) inside AX/BX/CX/DX? CF = 0 inside
cpt_hit:
    cmp [es:CPT_PX], ax
    jl .n
    cmp [es:CPT_PY], bx
    jl .n
    cmp [es:CPT_PX], cx
    jg .n
    cmp [es:CPT_PY], dx
    jg .n
    clc
    ret
.n:
    stc
    ret

; -----------------------------------------------------------------------------
; A page's two push buttons, pressed, tracked and released - this page's and
; the Wallpaper page's (whose press point is CPT_PX/PY too, cpw_wal.inc). The
; page names its geometry proc in SI and its BUTTON proc in BP: AL = 0 / 1 ->
; AX/BX/CX/DX the rect, SI the label, DI the look (0, OS88UI_DIS, _DEF). A
; button arms as CPW_ID0 + 1 + its number
; -----------------------------------------------------------------------------

; cpt_press - a press at AX/BX (content): the geometry laid, and either button
; under it (not a greyed one) drawn down and armed. CF = 1 it was; CF = 0
; neither, [CPT_PX/PY] = the point
cpt_press:
    mov [es:CPT_PX], ax
    mov [es:CPT_PY], bx
    call si
    xor ax, ax
.b:
    push ax
    call bp
    test di, OS88UI_DIS
    jnz .n
    call cpt_hit
    jc .n
    mov di, OS88UI_DOWN
    call cpk_button
    pop ax
    add ax, CPW_ID0 + 1
    CPWC os88ui_arm
    mov byte [es:CPW_W_LIT], 1
    stc
    ret
.n:
    pop ax
    inc ax
    cmp al, 2
    jb .b
    ret                         ; (CF = 0: AL is not below 2)

; cpt_at - CX/DX = a content point into [CPT_PX/PY], the geometry laid (SI),
; and button AL's rect (BP). out: the button proc's
cpt_at:
    mov [es:CPT_PX], cx
    mov [es:CPT_PY], dx
    push ax
    call si
    pop ax
    jmp bp

; cpt_up - the release of button AX at the content point CX/DX: drawn up again
; in its own look, always (the press drew it down); CF = 0 it was over it.
; AX kept
cpt_up:
    push ax
    call cpt_at
    call cpk_button
    call cpt_hit
    pop ax
    ret

; cpt_drag - the pointer at the content point CX/DX with button AX pressed:
; drawn down over it, in its own look off it, only on a change (cpw_lit)
cpt_drag:
    call cpt_at
    push ax
    call cpt_lit
    jz .z                       ; the glass already shows it
    test al, al
    pop ax
    jz .d
    mov di, OS88UI_DOWN
.d:
    jmp cpk_button
.z:
    pop ax
    ret

; cpt_lit - AL = 1 the press is inside AX/BX/CX/DX, 0 not, through cpw_lit:
; ZF = 1 the glass already shows that
cpt_lit:
    call cpt_hit
    sbb al, al                  ; FFh outside, 0 inside...
    inc al                      ; ...and 0 / 1 (vsp1)
    jmp cpw_lit

; -----------------------------------------------------------------------------
; cpw_thm_click - a press on the page (cpw_click's, which has already asked
; cpw_big: the small state never gets here)
; in:  AX/BX = the point, content-relative; ES = the view
; A card and a swatch act on the press and draw nothing (the repaint the theme
; change posts does); a button is armed, drawn pressed and fires on the release
; -----------------------------------------------------------------------------
cpw_thm_click:
    mov si, cpt_geo             ; --- the two buttons
    mov bp, cpt_btn
    call cpt_press
    jc .r
    mov ax, [es:CPT_PX]
    mov bx, [es:CPT_PY]
    sub ax, CPT_L
    jl .r
    sub bx, CPT_TOP             ; --- a card
    cmp bx, [es:CPT_H]
    jae .pre
    mov cl, [es:CPT_W]
    add cl, 8
    div cl                      ; AL = the card, AH = x inside its pitch
    cmp al, 4
    jae .r
    cmp ah, [es:CPT_W]
    jae .r                      ; the gap
    mov ah, CPG_THMSET
    jmp cpw_gate
.pre:
    mov bx, [es:CPT_PY]         ; --- a swatch
    sub bx, [es:CPT_TG]
    sub bx, 16
    cmp bx, 39
    ja .eff
    mov ax, [es:CPT_PX]
    sub ax, CPT_L + 10
    jl .r
    mov cl, 38
    div cl
    cmp al, THM_PRESET_N
    jae .r
    mov bl, al                  ; BL = the preset
    cmp byte [thm_kind], THM_COLOR
    jb .inst
    cmp bl, [drv_cfg + CFG_THMP]
    je .r                       ; the live preset: nothing to change
.inst:
    mov ah, THM_PRESET_ROWB     ; the row over the Color row, its number into
    mul ah                      ; 'TP' - what tv_install does (SPEC.md 135.11)
    add ax, cpt_pre
    xchg ax, si
    push es
    push ds
    pop es
    push cs
    pop ds
    mov di, THM_CROW
    mov cx, THM_PRESET_ROWB
    rep movsb
    push es
    pop ds                      ; DS = the kernel's again
    pop es                      ; ...and ES the view
    mov [drv_cfg + CFG_THMP], bl
    mov ah, CPG_THMPRE
    jmp cpw_gate
%ifdef WM_ANIM
.eff:
    call cpt_arect              ; --- the Window animations box: ARMED,
    call cpt_hit                ; drawn pressed, and it acts on the release
    jc .r                       ; over it (SPEC.md 13.8.3)
    mov ax, CPT_ID_ANIM
    CPWC os88ui_arm
    mov cl, 1
    mov [es:CPW_W_LIT], cl
    jmp cpt_anim
%else
.eff:
%endif
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_thm_up / cpw_thm_drag - the release of a wide control on this page, and
; the pointer moving with one pressed (cpw_edge's, which has laid the content
; box out already): a button through cpt_up / cpt_drag, the Window animations
; box here (SPEC.md 13.8.2)
; in:  AX = what was armed; CX/DX = the point - the SCREEN's for the release,
;      content-relative for the drag
; -----------------------------------------------------------------------------
cpw_thm_up:
    sub cx, [es:CPW_W_OX]
    sub dx, [es:CPW_W_OY]
    mov di, cpt_edge.bup
    jmp short cpt_edge
cpw_thm_drag:
    mov di, cpt_drag
cpt_edge:
    sub ax, CPT_ID_CUST
    cmp ax, 2
    ja .r
    mov si, cpt_geo
    mov bp, cpt_btn
%ifdef WM_ANIM
    cmp al, 2
    je .anim
%endif
    jmp di
.bup:
    call cpt_up                 ; the button: 0 Customize..., 1 Settings...
    jc .r                       ; slid off: nothing
    mov ah, CPG_THMCUST         ; Customize..., or the saver's Settings...
    add ah, al
    jmp cpw_gate
%ifdef WM_ANIM
.anim:
    mov bp, cpt_arect
    cmp di, cpt_drag            ; (asked first: the geometry spends DI)
    pushf
    call cpt_at
    popf
    je .adrag
    call cpt_hit                ; --- released: over it, toggled and owed to
    jc .aup                     ; SYSTEM.CFG (nothing on the screen to
    xor byte [wm_animon], 1     ; repaint); either way the box goes up, once,
    mov ah, CPG_WDSET           ; in its new state
    call cpw_gate
.aup:
    xor cl, cl
    jmp cpt_anim
.adrag:
    call cpt_lit                ; --- dragged: drawn on a change
    jz .r
    mov cl, al
    jmp cpt_anim
%endif
.r:
    ret

; --- the tables ---------------------------------------------------------------
; a card, origin = its top left, far edge = (w - 3, h - 19): colour field 5 the
; desktop, 0 the menu bar, 1 the ink, 3 / 4 the title, 9 the window face. A
; rect that a later one covers starts where that one ends: the desktop under
; the menu bar and its rule, the window's face under its title bar
cpt_ct:
    db 5,       2, 12, R_|0, R_|0       ; the desktop
    db 0,       2, 2,  R_|0, 10         ; the menu bar...
    db 1,       2, 11, R_|0, 11         ; ...its rule
    db 1,       8, 5,  24, 6            ; ...and two words
    db 1,       32, 5, 46, 6
    db 1,       12, 16, R_|12, R_|6     ; the window's frame
    db 9,       13, 26, R_|13, R_|7     ; ...its face
    db 3,       13, 17, R_|13, 25       ; ...its title bar
    db 4,       24, 20, R_|24, 21       ; ...and the title
    db 80h|CDGRAY, 20, 31, R_|20, 32    ; two lines of content
    db 80h|CDGRAY, 20, 37, R_|44, 38
    db 1,       R_|36, R_|16, R_|18, R_|10  ; a button
    db 0xFF
    db 80h|CLGRAY, 2, R_|5, R_|0, R_|0  ; Windows: the taskbar,
    db 80h|CWHITE, 2, R_|5, R_|0, R_|5  ; its highlight,
    db 80h|CDGRAY, 4, R_|3, 18, R_|1    ; and a Start button
    db 0xFF
; a preset swatch, origin = its 36x40 cell
cpt_swring:
    db 80h|CBLUE, 0, 0, R_|0, 2
    db 80h|CBLUE, 0, R_|2, R_|0, R_|0
    db 80h|CBLUE, 0, 0, 2, R_|0
    db 80h|CBLUE, R_|2, 0, R_|0, R_|0
cpt_swbody:
    db 80h|CBLACK, 4, 4, R_|4, R_|4
    db 3,       5, 5,  R_|5, 14         ; the title colour
    db 5,       5, 15, R_|5, R_|5       ; the desktop's
    db 0xFF
; the Screen Saver's picture, origin = its top left, 96x34
cpt_sav:
    db 80h|CBLACK, 0, 0, R_|0, R_|0
    db 80h|CWHITE, 10, 6, 11, 7
    db 80h|CWHITE, 30, 22, 31, 23
    db 80h|CWHITE, 54, 10, 55, 11
    db 80h|CWHITE, 74, 26, 75, 27
    db 80h|CWHITE, 86, 6, 87, 7
    db 80h|CWHITE, 40, 15, 43, 16
    db 80h|CWHITE, 41, 14, 42, 17
    db 80h|CLGRAY, 20, 26, 20, 26
    db 80h|CLGRAY, 44, 4, 44, 4
    db 80h|CLGRAY, 64, 18, 64, 18
    db 80h|CLGRAY, 90, 20, 90, 20
    db 0xFF

cpt_pre:    THM_PRESET_ROWS         ; the eight rows (drivers/thmpal/thmrows.inc)
cpt_nm:     dw cpt_s_n0, cpt_s_n1, cpt_s_n2, cpt_s_n3
cpt_ntw:    dw (cpt_s_n1 - cpt_s_n0 - 1) * 8, (cpt_s_n2 - cpt_s_n1 - 1) * 8
            dw (cpt_s_n3 - cpt_s_n2 - 1) * 8, (cpt_s_pre - cpt_s_n3 - 1) * 8
cpt_s_n0:   db 'Bright', 0
cpt_s_n1:   db 'Dark', 0
cpt_s_n2:   db 'Color', 0
cpt_s_n3:   db 'Windows', 0
cpt_s_pre:  db 'Color Presets', 0
cpt_s_cust: db 'Customize...', 0
cpt_s_eff:  db 'Effects', 0
cpt_s_anim: db 'Window animations', 0
cpt_s_tabs:                     ; (cpt_arect: the label's end)
cpt_s_sav:  db 'Screen Saver', 0
cpt_s_set   equ cpd_b2      ; the Drivers page's 'Settings...': one copy
%endif
