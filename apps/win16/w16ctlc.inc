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
section .text
