; =============================================================================
; os8088 - tests/page0d/page0d.asm
;
; PAGE0D: a LOOK at OSAPI_FSX_PAGE in FSXM_VGA0D (SPEC.md 53.10) - mode 0Dh,
; 320x200 in sixteen colours, page-flipped, on a VGA and on an EGA. NEVER
; shipped: `make page0d` builds it onto scratch floppies, build/page0d.img
; (1.44MB) and build/page0d360.img.
;
; It is not a suite row and asserts nothing by itself: it puts two pictures
; that cannot be mistaken for each other on two pages and lets whoever is
; driving the machine SEE each one.
;
;   page 0   GREEN (colour 2), a WHITE band across the TOP 24 rows
;   page 1   RED   (colour 4), a YELLOW band across the BOTTOM 24 rows
;
; Enter in the window runs it. Inside the bracket any key shows the other
; page and Esc ends it (page 0 selected first, CLAUDE.md's rule for a flipping
; bracket). Back on the desktop the window's last line says what the kernel
; answered: FSI_PAGES (8 on a VGA, 2 on an EGA), OSAPI_FSX_PAGE's carry for
; pages 0 and 1 (k = shown), and its carry for page 8 - the first one past
; the mode's eight, which must refuse (R) on either card. An EGA's pages 2..7
; are NOT refused (SPEC.md 53.10): FSI_PAGES is what it is told, and a
; package is trusted with its own index.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'PAGE0D', pg_entry

PG_CONT_W   equ 340
PG_CONT_H   equ 44
PG_PAGE     equ 8000                ; a page: 40 bytes x 200 rows, per plane
PG_BAND     equ 24 * 40             ; the band's bytes

; -----------------------------------------------------------------------------
pg_entry:
    push si
    xor bx, bx
    call OSAPI_FSX_CAPS             ; AX = the modes this display offers
    mov [pg_caps], ax
    mov si, pg_tpl
    call OSAPI_WM_CREATE
    pop si
    ret

; pg_paint - W_PAINT: the legend and the last answer
pg_paint:
    push si
    mov bx, si
    call OSAPI_WM_CONTENT
    mov [pg_wx], ax
    mov [pg_wy], dx
    mov si, pg_legend
    mov dx, 6
.l:
    lodsw
    or ax, ax
    jz .r
    push si
    mov si, ax
    mov cx, [pg_wx]
    add cx, 6
    push dx
    add dx, [pg_wy]
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop dx
    add dx, 10
    pop si
    jmp short .l
.r:
    pop si
    ret

; pg_onkey - W_ONKEY: Enter runs it
pg_onkey:
    push si
    cmp al, 13
    jne .r
    test word [pg_caps], 1 << FSXM_VGA0D
    jz .no
    mov bx, si
    mov ax, pg_main
    xor cx, cx
    call OSAPI_FSX_RUN
    jnc .back
.no:
    mov word [pg_s_res], 'no'       ; "no 0Dh here"
.back:
    pop si
    push si
    mov bx, si
    call OSAPI_WM_CLIP_SET
    jc .r
    call pg_paint                   ; (font_run draws its own ground)
.r:
    pop si
    ret

; =============================================================================
; pg_main - the bracket: DS = CS = ours, SI = the window, ES = KERNEL_SEG
; =============================================================================
pg_main:
    push es
    push ds
    pop es
    mov al, FSXM_VGA0D
    mov di, pg_info
    call OSAPI_FSX_MODE
    jc .out
    mov al, [pg_info + FSI_PAGES]
    add al, '0'
    mov [pg_s_n], al
    mov es, [pg_info + FSI_SEG]

    ; --- the two pictures, a plane set at a time through the map mask -------
    xor di, di                      ; page 0: green...
    mov ah, 2
    call pg_fill
    xor di, di                      ; ...and a white band at its top
    mov ah, 15
    mov cx, PG_BAND
    call pg_span
    mov di, PG_PAGE                 ; page 1: red...
    mov ah, 4
    call pg_fill
    mov di, PG_PAGE + PG_PAGE - PG_BAND ; ...and a yellow band at its foot
    mov ah, 14
    mov cx, PG_BAND
    call pg_span

    ; --- what the kernel answers ---------------------------------------------
    mov al, 8                       ; the first page past the mode's eight
    call OSAPI_FSX_PAGE
    mov al, 'R'
    jc .p1
    mov al, '!'
.p1:
    mov [pg_s_x], al
    xor bl, bl                      ; BL = the page on the glass
.show:
    mov al, bl
    call OSAPI_FSX_PAGE
    mov al, 'k'
    jnc .p2
    mov al, 'R'
.p2:
    xor bh, bh
    mov [pg_s_p + bx], al
    xor ah, ah
    int 16h                         ; any key: the other page. Esc: out
    cmp al, 27
    je .done
    xor bl, 1
    jmp short .show
.done:
    xor al, al                      ; page 0 before leaving
    call OSAPI_FSX_PAGE
.out:
    pop es
    ret

; pg_fill - a whole page in one colour. ES:DI = the page, AH = the colour
pg_fill:
    mov cx, PG_PAGE
; pg_span - CX bytes at ES:DI in colour AH: every plane cleared, then the
; colour's planes set
pg_span:
    push ax
    push cx
    push di
    mov dx, 0x3C4
    mov ax, 0x0F02                  ; map mask: all four...
    out dx, ax
    xor al, al
    rep stosb                       ; ...to 0
    pop di
    pop cx
    pop ax
    mov al, 2                       ; map mask: the colour's planes...
    out dx, ax
    mov al, 0xFF
    rep stosb                       ; ...to 1
    mov ax, 0x0F02
    out dx, ax
    ret

pg_tpl:
    dw 120, 90, PG_CONT_W + 2, PG_CONT_H + TITLE_H + 2
    dw pg_ttl, pg_cls
    OS88_CLASS pg_cls, 0, PAINT, pg_paint, ONKEY, pg_onkey
pg_ttl:     db 'Page 0Dh', 0
pg_legend:  dw pg_l1, pg_l2, pg_s_res, 0
pg_l1:      db 'Enter: mode 0Dh. A key flips, Esc ends.', 0
pg_l2:      db 'Page 0 green/white top, 1 red/yellow foot', 0
pg_s_res:   db 'pages='
pg_s_n:     db '? p0='
pg_s_p:     db '??'                 ; page 0's and page 1's answer: k or R
            db ' pg8='
pg_s_x:     db '?', 0

    align 2, db 0
    OS88_BSS 8 + FSI_SIZE
    OS88_IMAGE_END
pg_caps     equ os88_image_end      ; word: OSAPI_FSX_CAPS's mask
pg_wx       equ pg_caps + 2         ; word: the window's content corner
pg_wy       equ pg_wx + 2
pg_info     equ pg_wy + 4           ; FSI_SIZE
