; =============================================================================
; os8088 - apps/win16/w16wpfoc.inc
;
; WHAT FOLLOWS A SHOWN TOP-LEVEL WINDOW, TASK TO TASK (SPEC.md 124.34.5).
; PART 9's, the system-library part (124.24.1). w16_postact (w16user.inc) and
; CreateWindow's visible second top-level window reach it by SJMP / SCALL.
; =============================================================================

section .w16sys

; w16s_postx - BX = the window w16_postact posted WM_ACTIVATE to, DX = its
; nCmdShow: a viewer of the clipboard is told to look again (os8088's
; clipboard says nothing when another program changes it: it looks when it is
; activated, SPEC.md 124.22.13), then w16s_focgo. Keeps every register.
W16SYS w16s_postx
    push ax
    mov ax, [w16_cbview]
    or ax, ax
    jz .nov
    mov [w16_sm_hwnd], ax
    mov word [w16_sm_msg], WM_DRAWCLIPBOARD
    ICALL w16_post
.nov:
    cmp dx, 4                       ; SW_SHOWNOACTIVATE, SW_SHOWMINNOACTIVE and
    je .out                         ;   SW_SHOWNA activate nothing
    cmp dx, 7
    je .out
    cmp dx, 8
    je .out
    call w16s_focgo
.out:
    pop ax
    ret

; w16s_actdef - DefWindowProc's WM_ACTIVATE with WA_ACTIVE: DX = the window
; activated, SPEC.md 124.22.6: the focus to it, unless it is in it already
; - AND unless it is in a window of ANOTHER task. The message was posted when
; the window was shown, and is handled when its task next pumps: if a window
; of another task was shown (and took the focus, w16s_focgo) in between, this
; activation is stale and must not take the focus back (WPWINFIL's, held up
; behind WPCDLL's window, SPEC.md 124.34.5). Answers 0 in AX and DX.
W16SYS w16s_actdef
    push si
    mov ax, [w16_focus]
    mov si, ax                      ; SI = the focus's window, 0 none
.inside:
    or ax, ax
    jz .take
    cmp ax, dx
    je .out
    ICALL w16_hwnd2rec
    jc .take
    mov ax, [bx + W16W_PARENT]
    jmp short .inside
.take:
    mov ax, si
    or ax, ax
    jz .set
    call w16s_wt                    ; the focus's task, 0 none (WIN16's own)
    jz .set
    mov cl, al
    mov ax, dx
    call w16s_wt
    cmp al, cl
    jne .out                        ; another task has it: stale
.set:
    mov ax, dx
    ICALL w16_setfocus
.out:
    pop si
    xor ax, ax
    xor dx, dx
    ret

; w16s_keymod - w16_keywnd's `.top`: a key came to the os8088 window SI, whose
; top-level window is BX (AX its HWND), and the focus is not in it. When the
; focus is in a MODAL dialog (of any task: w16_inmodal is the current task's,
; and the key's window's task is current by now) the key is the focus's - the
; dialog comes to the front and AX = the focus, CF=0: Windows gives the
; keyboard to the focus whichever window is in front, and a box that another
; task's window was shown over would otherwise never take its Enter (SPEC.md
; 124.34.5). Otherwise as before: a window a modal dialog disabled gets
; nothing (CF=1) and the dialog is brought forward, any other the key, CF=0.
; Keeps DX.
W16SYS w16s_keymod
    push dx
    mov ax, [w16_focus]
    or ax, ax
    jz .chk
    push bx
    ICALL w16_hwnd2rec              ; BX = the focus's record
    jc .no
    ICALL w16_toplevel
    cmp byte [bx + W16W_KIND], W16Q_DIALOG
    jne .no
    test byte [bx + WD_FL], WDF_MODAL
    jz .no
    push word [w16_locked]          ; held already, or held by us (the key's)
    mov byte [w16_locked], 1
    ICALL w16_frontwnd
    pop word [w16_locked]
    pop bx
    mov ax, [w16_focus]
    pop dx
    clc
    ret
.no:
    pop bx
.chk:
    ICALL w16_rec2hwnd              ; AX = BX's HWND again
    test byte [bx + W16W_FLAGS], W16WF_DIS
    jz .ok
    ICALL w16_modfront
    stc
.ok:
    pop dx
    ret

; w16s_focx - BX = a top-level window CreateWindow made visible: w16s_focgo
W16SYS w16s_focx
    push ax
    call w16s_focgo
    pop ax
    ret

; w16s_focgo - BX = a top-level window just shown or made visible: when the
; focus is in a window of ANOTHER task, it takes the focus now, as Windows 3.1
; activated a window ShowWindow showed, whichever task owned it - the posted
; WM_ACTIVATE is the shown task's to handle when it next pumps, and a program
; (WordPerfect's WPCDLL, before it picks a message box's owner) asks GetFocus
; and GetActiveWindow before that (SPEC.md 124.34.5). A task's own windows
; never have the focus moved here; with no focus it is taken only while
; another task runs.
; Keeps every register.
w16s_focgo:
    push bx
    push cx
    push dx
    push si
    mov si, bx                      ; SI = the window's record
    xor cx, cx                      ; CL = the focus's task, 0 none
    mov ax, [w16_focus]
    or ax, ax
    jnz .has
    cmp byte [w16_ntk], 2           ; none has it: a task's, with another
    jb .o                           ;   running (one task's WM_ACTIVATE is
    jmp short .go                   ;   its own to handle, as before)
.has:
    call w16s_wt                    ; the focus's task
    jz .o
    mov cl, al
.go:
    mov bx, si
    ICALL w16_rec2hwnd
    mov dx, ax
    call w16s_wt                    ; ...and the shown window's
    jz .o
    cmp al, cl
    je .o
    mov ax, dx
    ICALL w16_setfocus              ; it is the focus now; the other window is
.o:                                 ;   posted WM_KILLFOCUS, this one WM_SETFOCUS
    pop si
    pop dx
    pop cx
    pop bx
    ret

; w16s_wt - AX = an HWND -> AL = its task's index + 1, ZF=1 none. Clobbers BX.
w16s_wt:
    mov bx, ax
    sub bx, W16_HWND0
    shr bx, 1
    shr bx, 1
    mov al, [w16_wtask + bx]
    or al, al
    ret

section .text

section .w16sys

; w16s_sysbox - DI = the innermost visible system-modal dialog's record (the
; style's DS_SYSMODAL, WDF_MODAL), CF=0; CF=1 none, and [w16_sysm] cleared
; (it only says "maybe"). Keeps the rest (SPEC.md 124.34.6).
w16s_sysbox:
    push ax
    push bx
    push cx
    xor di, di
    mov bx, w16_wnd
    mov cx, W16_MAXWND
.w:
    mov al, [bx + W16W_FLAGS]
    and al, W16WF_USED | W16WF_VIS | W16WF_DYING
    cmp al, W16WF_USED | W16WF_VIS
    jne .n
    cmp byte [bx + W16W_KIND], W16Q_DIALOG
    jne .n
    test byte [bx + WD_FL], WDF_MODAL
    jz .n
    test byte [bx + W16W_STYLE], 2
    jz .n
    mov di, bx
.n:
    add bx, W16W_SIZE
    loop .w
    pop cx
    pop bx
    pop ax
    or di, di
    jnz .ok
    mov byte [w16_sysm], 0
    stc
    ret
.ok:
    clc
    ret

; w16s_systop - w16_frontwnd's tail: BX = the os8088 window just fronted. The
; system-modal box, if it is another window, is fronted again, so a task's own
; raise cannot cover it. Keeps every register.
W16SYS w16s_systop
    push bx
    push di
    call w16s_sysbox
    jc .out
    cmp [di + W16W_OSW], bx
    je .out
    mov bx, di
    ICALL w16_frontwnd
.out:
    pop di
    pop bx
    ret

; w16s_sysclk - w16_mouse: BX = the record under the pointer. CF=1 the point
; is not on the system-modal box (or a window in it): the mouse message is
; dropped, and a press fronts the box. Keeps every register.
W16SYS w16s_sysclk
    push bx
    push di
    call w16s_sysbox
    jc .ok
    ICALL w16_toplevel
    cmp bx, di
    je .ok
    cmp word [w16_sm_msg], WM_LBUTTONDOWN
    jne .eat
    mov bx, di
    push word [w16_locked]
    mov byte [w16_locked], 1
    ICALL w16_frontwnd
    pop word [w16_locked]
.eat:
    pop di
    pop bx
    stc
    ret
.ok:
    pop di
    pop bx
    clc
    ret

section .text
