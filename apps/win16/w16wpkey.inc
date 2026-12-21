; =============================================================================
; os8088 - apps/win16/w16wpkey.inc
;
; WORDPERFECT 5.2 FOR WINDOWS' INPUT PATH (SPEC.md 124.34.4.18-19). PART 9's,
; the system-library part (124.24.1): near, ending in ret, SCALL'd from the
; image; the tables are read through CS.
;   w16s_scanx  a ROM code for a key with Shift, Ctrl or Alt held, folded
;               back to the key's own scan, with the modifier the code says
;   w16s_peekf  PeekMessage with a filter: the first posted message that
;               passes it, taken from where it is
; =============================================================================

section .w16sys

; w16s_scanx - w16_onkey's: AH = a ROM code, W16_NSCAN or above -> AH = the
; key's own scan (0FFh: not a key, dropped), DL = the shift bits the code was
; made with (40:17h's: 2 Shift, 4 Ctrl, 8 Alt). The BIOS's shift flags are
; read when the key is, and a busy program lets the kernel read it after the
; modifier has been let go: Alt+F4 came to WordPerfect as F4. A code past the
; table comes back as it was, DL as it was. Keeps every other register
W16SYS w16s_scanx
    cmp ah, W16_SCANX
    jae .out
    push bx
    mov bl, ah
    xor bh, bh
    mov ah, [cs:w16s_scx + bx - W16_NSCAN]
    mov dh, bl
    mov bx, w16s_scm                ; XSEC-OK: read through cs:
.m:
    mov dl, [cs:bx + 1]
    cmp dh, [cs:bx]
    inc bx                          ; (INC keeps CF)
    inc bx
    jae .m
    pop bx
.out:
    ret

; the ROM's codes 59h on (to W16_SCANX) -> the key's own: Shift/Ctrl/Alt+
; F1-F10, Ctrl+the cursor keys, Alt+1-=, F11/F12 with each, an enhanced
; keyboard's Ctrl+Up/Down/Ins/Del and Alt+the cursor keys. 0FFh: not a key
w16s_scx:
    db 0x40, 0x41, 0x42, 0x43, 0x44, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41
    db 0x42, 0x43, 0x44, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x42, 0x43
    db 0x44, 0xFF, 0x4B, 0x4D, 0x4F, 0x51, 0x47, 0x02, 0x03, 0x04, 0x05, 0x06
    db 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x49, 0x57, 0x58, 0x57, 0x58
    db 0x57, 0x58, 0x57, 0x58, 0x48, 0x4A, 0x4C, 0x4E, 0x50, 0x52, 0x53, 0x0F
    db 0x35, 0x37, 0x47, 0x48, 0x49, 0xFF, 0x4B, 0xFF, 0x4D, 0xFF, 0x4F, 0x50
    db 0x51, 0x52, 0x53
W16_SCANX equ 0xA4
%if ($ - w16s_scx) != W16_SCANX - W16_NSCAN
  %error "w16s_scx: one key per ROM code"
%endif
; ...and their modifiers, {the first code past the run, its shift bits}:
; Shift+F6-F10, Ctrl+F1-F10, Alt+F1-F10, Ctrl+PrtSc and the cursor keys,
; Alt+1-=, Ctrl+PgUp, F11/F12 alone, then with Shift, Ctrl and Alt, an
; enhanced keyboard's Ctrl+keys, and Alt+the cursor keys
w16s_scm:
    db 0x5E, 2, 0x68, 4, 0x72, 8, 0x78, 4, 0x84, 8, 0x85, 4
    db 0x87, 0, 0x89, 2, 0x8B, 4, 0x8D, 8, 0x97, 4, W16_SCANX, 8

; w16s_peekf - w16_peekmsg's, for a PeekMessage with a filter: ES:BX = its
; arguments (+0 wRemoveMsg, +2 wMsgFilterMax, +4 wMsgFilterMin, +6 hWnd).
; Windows answers the first message for that window (0: any) whose number
; is in the range (0, 0: any), wherever it is in the queue, and PM_REMOVE
; takes that one out; WIN16 answered the queue's head, whatever it was, so
; WordPerfect's "is a key down waiting?" - PeekMessage(hwnd, WM_KEYDOWN,
; WM_KEYDOWN, PM_NOREMOVE) - was TRUE for the WM_CHAR and WM_KEYUP a key
; leaves, and its status bar was never brought up to date. Posted messages
; only: the paint and the timers a queue makes are GetMessage's and an
; unfiltered PeekMessage's. CF=0 [w16_msg] is that message; CF=1 none.
; Keeps SI, DI and BP
W16SYS w16s_peekf
    push si
    push di
    push bp
    mov dx, [es:bx + 4]             ; DX = the lowest, BP = the highest
    mov bp, [es:bx + 2]
    mov ax, dx
    or ax, bp
    jnz .rng
    dec bp                          ; (0, 0: every one)
.rng:
    mov di, [es:bx + 6]             ; DI = the window, 0 any
    mov al, [es:bx]
    push ax                         ; AL's bit 0: PM_REMOVE
    xor cx, cx                      ; CX = the place, from the head
.l:
    cmp cl, [w16_qcount]
    jae .none
    call .slot
    or di, di
    jz .w
    cmp [si + MSG_HWND], di
    jne .n
.w:
    mov ax, [si + MSG_MSG]
    cmp ax, dx
    jb .n
    cmp ax, bp
    jbe .hit
.n:
    inc cx
    jmp short .l
.none:
    pop ax
    stc
    jmp short .out
.hit:
    mov di, w16_msg
    call .copy
    pop ax
    test al, PM_REMOVE
    jz .ok
.sh:                                ; taken: the ones behind it move up one
    inc cx
    cmp cl, [w16_qcount]
    jae .cut
    mov di, si
    call .slot
    call .copy
    jmp short .sh
.cut:
    dec byte [w16_qcount]
.ok:
    clc
.out:
    pop bp
    pop di
    pop si
    ret
.slot:                              ; CL = a place -> SI = its MSG. Clobbers AX
    mov al, [w16_qhead]
    add al, cl
    and al, W16_QLEN - 1
    mov ah, MSG_SIZE
    mul ah
    add ax, w16_q
    mov si, ax
    ret
.copy:                              ; the MSG at SI to DI, both ours
    push si
    push di
    push cx
    push es
    push ds
    pop es
    mov cx, MSG_SIZE / 2
    cld
    rep movsw
    pop es
    pop cx
    pop di
    pop si
    ret

section .text
