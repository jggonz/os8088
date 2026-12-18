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

; EnumFonts (GDI.70) and EnumFontFamilies (GDI.330) - args: +0 lpData, +4
; the procedure, +8 lpszFace, +12 hDC. The procedure is called once a face -
; the System font, MS Sans Serif (the regular dialog face) and Courier, or
; the one named - with its LOGFONT and TEXTMETRIC in a block on the
; program's stack, until it answers 0 (SPEC.md 124.22.15, 124.34.9.2). A
; name WIN16 has no face for: no call, and 1. Windows 3.1 lists more
; (Fixedsys, Terminal, MS Serif...); a program choosing among them -
; WordPerfect its draft font - chooses among these.
W16SYS w16g_enumfam
    push si
    ICALL w16_args
    les si, [es:bx + 8]
    xor cx, cx                      ; every face, from the System font's
    mov ax, es
    or ax, si
    jz .go
    push di
    mov cx, 0x80                    ; ...or the named one's only (bit 7)
    mov di, w16f_facename   ; XSEC-OK: read through cs:
    call w16f_fcmp
    je .one
    mov cl, 0x82
    mov di, w16f_dlgname    ; XSEC-OK: read through cs:
    call w16f_fcmp
    je .one
    inc cx
    mov di, w16f_cour       ; XSEC-OK: read through cs:
    call w16f_fcmp
    je .one
    mov cl, 0x84                    ; none of WIN16's
.one:
    pop di
.go:
    pop si
w16f_efgo:                          ; CX = the face, as w16_sface + 2 * CX
    push si                         ;   (0 System, 2 regular, 3 Courier)
    mov al, cl
    and al, 0x7F
    cmp al, 4
    jae .done
    or al, al
    jz .ok
    cmp word [w16_dface], 0         ; no dialog faces: the System font's only
    je .done
.ok:
    ICALL w16_args                  ; (before cbopen moves the frame)
    push word [es:bx + 6]           ; the procedure
    push word [es:bx + 4]
    push word [es:bx + 2]           ; lpData
    push word [es:bx]
    mov ax, cx                      ; the next face, the continuation's word:
    inc ax                          ;   none after a named one, and never the
    test al, 0x80                   ;   bold dialog face (1)
    jz .nx
    mov al, 4
.nx:
    cmp al, 1
    jne .w
    inc ax
.w:
    push cx
    mov si, w16f_efnext_c
    mov cx, LF_SIZE + NTM_SIZE
    ICALL w16_cbopen                ; ES:DI = the LOGFONT, then the metrics
    pop bx
    and bx, 0x7F
    shl bx, 1
    mov ax, [w16_sface + bx]        ; described in that face
    xchg ax, [w16_face]
    push ax
    SLCALL w16g_lfill
    push di
    add di, LF_SIZE
    ICALL w16_tmfill
    pop di
    pop word [w16_face]
    mov ax, es                      ; pascal: lplf, lpntm, RASTER_FONTTYPE,
    ICALL w16_ppush                 ;   lpData
    mov ax, di
    ICALL w16_ppush
    mov ax, es
    ICALL w16_ppush
    mov ax, di
    add ax, LF_SIZE
    ICALL w16_ppush
    mov ax, 1
    ICALL w16_ppush
    pop ax                          ; lpData's low word
    pop cx                          ;   ...high
    xchg ax, cx
    ICALL w16_ppush
    mov ax, cx
    ICALL w16_ppush
    pop ax                          ; the procedure: AX offset, DX segment
    pop dx
    ICALL w16_cbcall
    pop si
    ret
.done:
    mov ax, 1
    xor dx, dx
    pop si
    ret

SCONT w16f_efnext
    or ax, ax
    jnz w16f_efgo
    xor dx, dx
    ret

; w16f_fontmap - ES:SI = a face name (or NULL), AL = the pitch and family,
; CX = the weight: AX = the font, W16_HFDLG (bold), W16_HFDLR (regular),
; W16_HFCOU, W16_HFTRM or the System font's. Keeps the rest.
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
    mov di, w16f_trm        ; XSEC-OK: read through cs:
    call w16f_fcmp          ; "Terminal" (124.35.2)
    je .trm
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
.trm:
    mov ax, W16_HFTRM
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
w16f_trm:     db 'TERMINAL', 0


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
