; =============================================================================
; os8088 - apps/win16/w16wpusr.inc
;
; WHAT WORDPERFECT 5.2 FOR WINDOWS IMPORTS FROM USER, KEYBOARD, KERNEL AND
; GDI'S SPOOLER THAT WIN16 LACKED (SPEC.md 124.34.3). PART 9's, the system-
; library part (124.24.1): a handler is W16SYS, near, ending in ret; the image
; is ICALL from here. Most of the list is an answer an existing handler
; already gives, so it is a row in w16api.inc and nothing here:
;   GetSysModalWindow, LocalFlags         w16_ans0
;   SetMenuItemBitmaps                    w16_ans1
;   FindAtom                              w16i_findatom (the one atom table)
;   OpenJob, WriteSpool, CloseJob,
;   DeleteJob, StartSpoolPage,
;   EndSpoolPage                          w16_ansm1: SP_ERROR
;   WriteDialog                           w16_ans2: IDCANCEL
; What is here: SetParent, UnregisterClass, GetMenuCheckMarkDimensions,
; IsCharLower, ToAscii and GetAtomHandle.
; =============================================================================

section .w16sys

; GetMenuCheckMarkDimensions (USER.417) - no arguments: the DWORD is the size
; of the check mark w16menu.inc draws, 8 x 10 (LOWORD the width)
W16SYS w16wp_chkdim
    mov ax, 8
    mov dx, 10
    ret

; IsCharLower (USER.436) - args: +0 ch (the low byte is the character): TRUE
; for a-z, and the ANSI letters that are lower case - ß and à-ÿ but ÷ (DFh-FFh
; but F7h), and ƒ, š, œ, ž (83h, 9Ah, 9Ch, 9Eh): IsCharAlpha's set, the lower
; half of it
W16SYS w16wp_islower
    ICALL w16_args
    mov al, [es:bx]
    xor dx, dx
    cmp al, 'a'
    jb .lo
    cmp al, 'z'
    jbe .yes
.lo:
    cmp al, 0x83
    je .yes
    cmp al, 0x9A
    je .yes
    cmp al, 0x9C
    je .yes
    cmp al, 0x9E
    je .yes
    cmp al, 0xDF
    jb .no
    cmp al, 0xF7
    je .no
.yes:
    mov ax, 1
    ret
.no:
    xor ax, ax
    ret

; GetAtomHandle (KERNEL.73) - args: +0 atom. WIN16's atoms are not local
; handles (the table is the task part's own), so the atom is its own handle:
; what is in the range of the table answers itself, the rest 0
W16SYS w16wp_atomhdl
    ICALL w16_args
    mov ax, [es:bx]
    mov cx, ax
    sub cx, 0xC000
    cmp cx, W16_NATOM
    jb .out
    xor ax, ax
.out:
    xor dx, dx
    ret

; UnregisterClass (USER.403) - args: +0 hInstance, +2 lpszClassName. The class
; w16_findcls finds for the caller - its task's own, or a global one - when no
; window of it is in use: its record is freed (a first byte of 0 is a free
; slot, w16s_clsadd's), TRUE. A window of it, or no such class (WIN16's own
; controls are not in the table), FALSE. hInstance is not read: a task is an
; instance here, and a class is its task's
W16SYS w16wp_unregcls
    push si
    ICALL w16_args
    mov ax, [es:bx + 2]
    mov dx, [es:bx + 4]
    ICALL w16_farname
    jc .fail
    ICALL w16_findcls
    jc .fail
    mov al, [w16_cbi]
    mov si, w16_wnd
    mov cx, W16_MAXWND
.w:
    test byte [si + W16W_FLAGS], W16WF_USED
    jz .n
    cmp [si + W16W_CLS], al
    je .fail
.n:
    add si, W16W_SIZE
    loop .w
    mov cl, W16C_STRIDE
    mul cl                          ; AX = the record's offset (AH was 0)
    mov si, ax
    push es
    mov es, [w16_clsseg]
    mov byte [es:si + W16C_NAME], 0
    pop es
    mov ax, 1
    jmp short .out
.fail:
    xor ax, ax
.out:
    xor dx, dx
    pop si
    ret

; SetParent (USER.233) - args: +0 hWndNewParent, +2 hWndChild. A child window
; (WS_CHILD) goes under another window in the tree and keeps its place in the
; new parent's client, as Windows does, on top of its new siblings; the old
; parent's area it covered and the new parent's area it covers are invalid
; and erased, the child's own too. The answer is the old parent's HWND.
; Answered 0, nothing changed: hWndChild not a window, or not WS_CHILD (a
; top-level window is an os8088 window; making it a child, or a child one, is
; not representable), a NULL or bad new parent (there is no desktop window to
; hang a child on), the child itself or one of its own descendants as the new
; parent
W16SYS w16wp_setparent
    push si
    push di
    ICALL w16_args
    mov ax, [es:bx]
    mov di, [es:bx + 2]
    ICALL w16_hwnd2rec
    jc .fail
    mov si, bx                      ; SI = the new parent
    mov ax, di
    ICALL w16_hwnd2rec
    jc .fail
    test word [bx + W16W_STYLE + 2], WS_CHILD_HI
    jz .fail
    mov dx, bx                      ; DX = the child
    mov bx, si
.up:
    cmp bx, dx                      ; the child on the way up from the new
    je .fail                        ;   parent: a loop
    ICALL w16_parent
    jnc .up
    mov bx, dx
    mov di, [bx + W16W_PARENT]      ; DI = the old parent
    ICALL w16_uncover               ; where it was
    mov ax, [w16_seq]
    inc word [w16_seq]
    mov [bx + W16W_SEQ], ax         ; the top of its new siblings
    ICALL w16_args
    mov ax, [es:bx]
    mov bx, dx
    mov [bx + W16W_PARENT], ax
    ICALL w16_uncover               ; where it is
    ICALL w16_ncmark
    xor ax, ax
    xor cx, cx
    mov dx, 0x7FFF
    mov si, dx
    mov byte [w16_erase], 1
    ICALL w16_invaltree             ; it, whole
    mov ax, di
    jmp short .out
.fail:
    xor ax, ax
.out:
    xor dx, dx
    pop di
    pop si
    ret

; ToAscii (KEYBOARD.4) - args: +0 wFlags, +2 lpChar, +6 lpKeyState, +10
; wScanCode, +12 wVirtKey. The US layout's character for a virtual key with
; the state table's Shift (10h), Ctrl (11h) and Caps Lock (14h) - the same
; characters TranslateMessage posts (the ROM's, from the key's scan code),
; read here from the virtual key. The answer is the count: 1, the character
; stored as a word at lpChar, or 0 (no character: a function or cursor key,
; Ctrl and a digit, a key-up - wScanCode's bit 15). There are no dead keys,
; so the count is never 2 or negative. NULL lpKeyState reads as none held
W16SYS w16wp_toascii
    push si
    push di
    ICALL w16_args
    mov ax, [es:bx + 12]
    mov di, [es:bx + 2]
    mov dx, [es:bx + 4]
    test byte [es:bx + 11], 0x80
    jnz .none
    push ax
    les si, [es:bx + 6]
    xor bx, bx                      ; BL Caps Lock, CL Shift, CH Ctrl
    xor cx, cx
    mov ax, es
    or ax, si
    jz .st
    test byte [es:si + 0x10], 0x80
    jz .s1
    inc cl
.s1:
    test byte [es:si + 0x11], 0x80
    jz .s2
    inc ch
.s2:
    test byte [es:si + 0x14], 1
    jz .st
    inc bl
.st:
    pop ax
    or ah, ah
    jnz .none
    cmp al, 'A'
    jb .nl
    cmp al, 'Z'
    ja .nl
    or ch, ch
    jnz .ctl                        ; Ctrl and a letter: 1-26
    xor bl, cl
    jnz .ch                         ; Shift xor Caps Lock: upper case
    add al, 0x20
    jmp short .ch
.ctl:
    sub al, 0x40
    jmp short .ch
.nl:
    cmp al, '0'
    jb .sp
    cmp al, '9'
    ja .pad
    or ch, ch
    jnz .none
    or cl, cl
    jz .ch
    sub al, '0'
    mov bx, w16wp_dsh   ; XSEC-OK: read through cs:
    xor ah, ah
    add bx, ax
    mov al, [cs:bx]
    jmp short .ch
.pad:
    cmp al, 0x60
    jb .none
    cmp al, 0x69
    ja .tab
    sub al, 0x60 - '0'              ; the keypad's digits
    jmp short .ch
.sp:
    cmp al, 0x20
    je .ch
    cmp al, 0x08
    je .ch
    cmp al, 0x09
    je .ch
    cmp al, 0x0D
    je .ch
    cmp al, 0x1B
    je .ch
.tab:
    mov bx, w16wp_xtab  ; XSEC-OK: read through cs:
.t:
    mov ah, [cs:bx]
    or ah, ah
    jz .none
    cmp al, ah
    je .found
    add bx, 3
    jmp short .t
.found:
    mov al, [cs:bx + 1]
    or cl, cl
    jz .u
    mov al, [cs:bx + 2]
.u:
    or ch, ch
    jz .ch
    cmp al, '['                     ; Ctrl and [ \ ]: 1Bh-1Dh
    jb .none
    cmp al, ']'
    ja .none
    and al, 0x1F
.ch:
    mov bx, dx
    or bx, di
    jz .none
    mov es, dx
    xor ah, ah
    mov [es:di], ax
    mov ax, 1
    jmp short .out
.none:
    xor ax, ax
.out:
    xor dx, dx
    pop di
    pop si
    ret
w16wp_dsh: db ')!@#$%^&*('          ; Shift and 0-9
w16wp_xtab:                         ; the other keys': virtual key, unshifted, shifted
    db 0x6A, '*', '*', 0x6B, '+', '+', 0x6D, '-', '-', 0x6E, '.', '.', 0x6F, '/', '/'
    db 0xBA, ';', ':', 0xBB, '=', '+', 0xBC, ',', '<', 0xBD, '-', '_'
    db 0xBE, '.', '>', 0xBF, '/', '?', 0xC0, '`', '~', 0xDB, '[', '{'
    db 0xDC, '\', '|', 0xDD, ']', '}', 0xDE, "'", '"', 0

section .text
