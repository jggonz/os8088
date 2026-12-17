; =============================================================================
; os8088 - apps/win16/w16font.inc
;
; THE FACES A PROGRAM'S FONT REQUEST CHOOSES FROM (SPEC.md 124.34.9): the
; System font, the dialog face (bold), the regular-weight dialog face and
; Courier. PART 9's, the system-library part (124.24.1): a handler here is
; W16SYS, near, ending in ret; the image is ICALL from here.
; =============================================================================

section .w16sys

; CreateFontIndirect (GDI.57) - args: +0 lplf. CreateFont (GDI.56) - args:
; +0 lpszFace, +4 fbPitchAndFamily, ..., +20 nWeight. The request mapped onto
; WIN16's faces, as Windows' mapper would map it (SPEC.md 124.24.4, 124.34.9)
FF_SWISS  equ 0x20
FF_MODERN equ 0x30
W16SYS w16g_crefont
    push si
    ICALL w16_args
    cmp word [w16_nargb], 4
    jne .cf
    les si, [es:bx]
    mov cx, [es:si + 8]             ; lfWeight
    mov al, [es:si + 17]            ; lfPitchAndFamily
    add si, 18                      ; lfFaceName
    jmp short .map
.cf:
    mov cx, [es:bx + 20]            ; nWeight
    mov al, [es:bx + 4]
    les si, [es:bx]
.map:
    call w16f_fontmap
    xor dx, dx
    pop si
    ret

; w16f_fontmap - ES:SI = a face name (or NULL), AL = the pitch and family,
; CX = the weight: AX = the font, W16_HFDLG (bold), W16_HFDLR (regular),
; W16_HFCOU or the System font's. Keeps the rest.
w16f_fontmap:
    push bx
    push dx
    push di
    mov dl, al
    mov ax, W16_STOCK + SYSTEM_FONT
    cmp word [w16_dface], 0         ; no dialog face: the System font's
    je .out
    mov bx, es
    or bx, si
    jz .family
    cmp byte [es:si], 0
    je .family
    mov di, w16f_facename   ; XSEC-OK: read through cs:
    call w16f_fcmp
    je .out
    mov di, w16f_dlgname    ; XSEC-OK: read through cs:
    call w16f_fcmp
    je .dlg
    mov di, w16f_helv       ; XSEC-OK: read through cs:
    call w16f_fcmp
    je .dlg
    push si                         ; "Courier", "Courier New", "Courier 10
    mov di, w16f_cour       ; XSEC-OK: read through cs:
.pf:                            ;   Pitch": by its first seven letters
    mov ah, [cs:di]
    or ah, ah
    jz .pfok
    mov al, [es:si]
    call w16f_fold
    inc si
    inc di
    cmp al, ah
    je .pf
.pfok:
    pop si
    jz .cou                         ; (the letters ran out matching)
.family:                            ; (the name checks used AX: the System
    mov ax, W16_STOCK + SYSTEM_FONT ;   font's again, else a fall-through
    mov bl, dl                      ;   answered whatever AL and AH held)
    and bl, 0xF0
    cmp bl, FF_SWISS
    je .dlg
    cmp bl, FF_MODERN
    je .cou
    and dl, 3                       ; FIXED_PITCH
    dec dl
    jnz .out
.cou:
    mov ax, W16_HFCOU
    jmp short .out
.dlg:
    mov ax, W16_HFDLG
    cmp cx, 600                     ; FW_SEMIBOLD: lighter is the regular face
    jae .out
    inc ax                          ; W16_HFDLR
.out:
    pop di
    pop dx
    pop bx
    ret

; w16g_fcmp - ES:SI a name, CS:DI another: ZF=1 the same, case aside. Keeps
; the rest.
w16f_fcmp:
    push ax
    push si
    push di
.c:
    mov al, [es:si]
    mov ah, [cs:di]
    call w16f_fold
    cmp al, ah
    jne .out
    inc si
    inc di
    or al, al
    jnz .c
.out:
    pop di
    pop si
    pop ax
    ret

w16f_helv:    db 'HELV', 0
w16f_cour:    db 'COURIER', 0


w16f_fold:                          ; AL and AH in upper case (w16d_fold's)
    cmp al, 'a'
    jb .h
    cmp al, 'z'
    ja .h
    sub al, 'a' - 'A'
.h:
    cmp ah, 'a'
    jb .out
    cmp ah, 'z'
    ja .out
    sub ah, 'a' - 'A'
.out:
    ret

w16f_facename: db 'SYSTEM', 0
w16f_dlgname:  db 'MS SANS SERIF', 0
