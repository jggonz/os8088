; =============================================================================
; os8088 - apps/win16/w16wpwin.inc
;
; WHAT WORDPERFECT 5.2 FOR WINDOWS NEEDS OF WIN16 BEYOND ITS IMPORTS (SPEC.md
; 124.34.4): the calls it already bound, answered as Windows 3.1 answers them
; where WIN16 answered otherwise. PART 9's, the system-library part
; (124.24.1): a handler is W16SYS, near, ending in ret; the image is ICALL
; from here.
; =============================================================================

section .w16sys

; FindWindow (USER.50) - +0 lpWindowName, +4 lpClassName: the program's own
; top-level window whose class and text match, case blind; NULL matches all.
; The class "#32768" - by name or as the integer atom 32768 - with no title
; is Windows' menu-popup window, which always exists: W16_HPOPW, a window
; WIN16 keeps no record of (SPEC.md 124.34.4.1)
W16SYS w16u_findwnd
    push si
    push di
    ICALL w16_args
    mov ax, [es:bx + 4]
    mov dx, [es:bx + 6]
    mov byte [w16_fwcls], 0
    or dx, dx
    jnz .str
    cmp ax, 0x8000                  ; MAKEINTATOM(32768)
    je .popw
    or ax, ax
    jz .title
    jmp short .none                 ; another atom: no class of ours
.str:
    ICALL w16_farname               ; [w16_namebuf]
    jc .none
    mov byte [w16_fwcls], 1
    cmp word [w16_namebuf], '#3'
    jne .title
    cmp word [w16_namebuf + 2], '27'
    jne .title
    cmp word [w16_namebuf + 4], '68'
    jne .title
    cmp byte [w16_namebuf + 6], 0
    jne .title
.popw:
    mov ax, [es:bx]                 ; it has no title: a title asked for is
    or ax, [es:bx + 2]              ;   not its
    jnz .none
    mov ax, W16_HPOPW
    jmp short .out
.none:
    xor ax, ax
.out:
    pop di
    pop si
    ret
.title:
    les si, [es:bx]
    mov [w16_fwt], si
    mov [w16_fwt + 2], es
    mov bx, w16_wnd
    mov cx, W16_MAXWND
.slot:
    test byte [bx + W16W_FLAGS], W16WF_USED
    jz .next
    test byte [bx + W16W_FLAGS], W16WF_DYING
    jnz .next
    test word [bx + W16W_STYLE + 2], WS_CHILD_HI
    jnz .next
    cmp byte [w16_fwcls], 0
    je .ct
    cmp byte [bx + W16W_KIND], W16Q_PROG
    jne .next
    push cx
    mov al, [bx + W16W_CLS]
    ICALL w16_clsget
    mov di, ax
    mov si, w16_namebuf
    mov cx, 16
    push ds
    pop es
    cld
    repe cmpsb
    pop cx
    jne .next
.ct:
    mov ax, [w16_fwt]
    or ax, [w16_fwt + 2]
    jz .hit
    call .fwcmp
    jne .next
.hit:
    ICALL w16_rec2hwnd
    jmp short .out
.next:
    add bx, W16W_SIZE
    loop .slot
    jmp short .none

; .fwcmp - BX = a window: ZF=1 its text equals [w16_fwt]'s, case blind.
; Keeps BX and CX.
.fwcmp:
    push cx
    mov dx, ds
    mov di, w16pf_ins
    mov cx, 128
    ICALL w16_gettext
    mov si, w16pf_ins
    les di, [w16_fwt]
.c:
    mov al, [si]
    mov ah, [es:di]
    cmp al, 'a'
    jb .u1
    cmp al, 'z'
    ja .u1
    sub al, 'a' - 'A'
.u1:
    cmp ah, 'a'
    jb .u2
    cmp ah, 'z'
    ja .u2
    sub ah, 'a' - 'A'
.u2:
    cmp al, ah
    jne .cout
    or al, al
    jz .cout
    inc si
    inc di
    jmp short .c
.cout:
    pop cx
    ret

section .text
