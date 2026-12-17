; =============================================================================
; os8088 - apps/win16/w16ctlc.inc
;
; A DIALOG'S WM_CTLCOLOR (SPEC.md 124.34.11): what its procedure answers for
; the dialog's ground and its statics' and buttons' is asked once, at its first
; WM_PAINT (w16d_ddef), and kept in the dialog's record; the dialog is erased
; with that brush and its controls drawn on that colour (w16d_gnd). Part 9's:
; part 3 is full.
; =============================================================================
; w16s_cask - BX = a dialog, AL = a CTLCOLOR_*: WM_CTLCOLOR sent it - as its
; controls would send it to paint, with no DC (wParam 0) and the dialog's own
; HWND - and w16s_ccol keeps the answer. Asked once, at the dialog's first
; WM_PAINT (w16d_ddef), for CTLCOLOR_DLG, _STATIC and _BTN in turn (SPEC.md
; 124.34.11).
section .w16sys
w16s_cask:
    xor ah, ah
    push ax
    ICALL w16_rec2hwnd
    mov [w16_sm_hwnd], ax
    mov [w16_sm_lp], ax
    pop ax
    mov [w16_sm_lp + 2], ax
    mov word [w16_sm_msg], WM_CTLCOLOR
    mov word [w16_sm_wp], 0
    mov si, w16s_ccol_c
    ICALL w16_sendwnd               ; the word: the CTLCOLOR_*
    ret

; w16s_ccol - WM_CTLCOLOR answered DX:AX = a brush (0 = Windows' default),
; CX = the CTLCOLOR_* asked: CTLCOLOR_DLG's brush is the dialog's ground (the
; erase's, w16_erasebg); the others' colour is kept for its controls
; (w16d_gnd). The next one asked, and after the last, the WM_PAINT waiting.
SCONT w16s_ccol
    push ax
    push cx
    ICALL w16_args                  ; the DefDlgProc waiting: its message
    ICALL w16_smargs
    ICALL w16_hwnd2rec
    pop cx
    pop ax
    jc .out
    cmp byte [bx + W16W_KIND], W16Q_DIALOG
    jne .out
    cmp cl, CTLCOLOR_DLG
    jne .ctl
    or ax, ax
    jz .next
    mov [bx + W16W_HBR], ax
    jmp short .next
.ctl:
    ICALL w16_brcol                 ; AL = its colour, W16_NOCOL for 0
    mov si, cx
    mov [bx + si + WD_CCOL], al
.next:
    mov al, CTLCOLOR_STATIC
    cmp cl, CTLCOLOR_DLG
    je w16s_cask
    mov al, CTLCOLOR_BTN
    cmp cl, CTLCOLOR_STATIC
    je w16s_cask
    mov byte [bx + WD_CASK], 2
    ICALL w16_dlgin                 ; the dialog part, for the WM_PAINT
    jc .out
    DCALL w16d_ddef
    ret
.out:
    xor ax, ax
    xor dx, dx
    ret

; w16s_gnd - AL = W16D_GND or W16D_FACE -> AL = the colour (AH = 0): the
; ground of the control [w16d_rec] - what its dialog answered WM_CTLCOLOR for
; its kind (a static's CTLCOLOR_STATIC, a button's CTLCOLOR_BTN), else
; COLOR_WINDOW's, Windows' default - or, W16D_FACE, a push button's face: the
; CTLCOLOR_BTN answer, else COLOR_BTNFACE's, as Windows 3.1's PB_Paint takes
; its brush from the parent's WM_CTLCOLOR (SPEC.md 124.34.11.2). A 1bpp
; display's face is white (w16d_syscol). Keeps all but AX. Moved out of part
; 3, which is full.
w16s_gnd:
    push bx
    push dx
    mov bx, [w16d_rec]
    mov dl, COLOR_BTNFACE
    cmp al, W16D_FACE
    mov al, CTLCOLOR_BTN
    je .k
    mov dl, COLOR_WINDOW
    cmp byte [bx + W16W_KIND], W16Q_STATIC
    jne .k
    mov al, CTLCOLOR_STATIC
.k:
    push ax
    mov ax, [bx + W16W_PARENT]
    ICALL w16_hwnd2rec
    pop ax
    jc .def
    cmp byte [bx + W16W_KIND], W16Q_DIALOG
    jne .def
    cmp byte [bx + WD_CASK], 2
    jne .def
    xor ah, ah
    add bx, ax
    mov al, [bx + WD_CCOL]
    cmp al, W16_NOCOL
    jne .have
.def:
    mov al, dl
    cmp byte [w16_mono], 0
    je .sys
    cmp al, COLOR_BTNFACE
    jne .sys
    mov al, CWHITE
    jmp short .have
.sys:
    ICALL w16_syscol
.have:
    xor ah, ah
    pop dx
    pop bx
    ret

; w16s_thumb - a scroll bar's thumb, as Windows 3.1 draws it: AX/BX/CX/DX =
; the box inside its black frame (screen, inclusive; w16d_sbox's .plain).
; The face is COLOR_BTNFACE with a white edge up and left and a two-pixel
; shadow down and right; a 1bpp display's is plain white as it was. Keeps
; every register but flags. (SPEC.md 124.34.11.3; part 3 is full.)
w16s_thumb:
    push ax
    push bx
    push cx
    push dx
    push bp
    push si
    push di
    mov bp, sp
    mov al, COLOR_BTNFACE
    cmp byte [w16_mono], 0
    je .face
    mov al, COLOR_WINDOW
.face:
    ICALL w16_syscol
    mov [w16_gcol], al
    mov ax, [bp + 12]                ; the whole box
    mov bx, [bp + 10]
    mov cx, [bp + 8]
    mov dx, [bp + 6]
    ICALL w16_gfill
    cmp byte [w16_mono], 0
    jne .out
    mov al, COLOR_WINDOW            ; white: the top row, the left column
    ICALL w16_syscol
    mov [w16_gcol], al
    mov si, [bp + 12]
    mov di, [bp + 10]
    mov cx, [bp + 8]
    dec cx
    mov dx, di
    call .rect
    mov cx, si
    mov dx, [bp + 6]
    sub dx, 2
    call .rect
    mov al, COLOR_BTNSHADOW         ; shadow: the right two columns, the
    ICALL w16_syscol                ;   bottom two rows
    mov [w16_gcol], al
    mov si, [bp + 8]
    dec si
    mov di, [bp + 10]
    inc di
    mov cx, [bp + 8]
    mov dx, [bp + 6]
    call .rect
    mov si, [bp + 12]
    inc si
    mov di, [bp + 6]
    dec di
    call .rect
.out:
    pop di
    pop si
    pop bp
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.rect:                              ; SI..CX across, DI..DX down
    mov ax, si
    mov bx, di
    ICALL w16_gfill
    ret
section .text
