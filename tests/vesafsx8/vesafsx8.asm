; =============================================================================
; os8088 - tests/vesafsx8/vesafsx8.asm
;
; VESAFSX8: the gate package for FSXM_VBE8, a fullscreen bracket's 640x480x256
; packed VBE mode (SPEC.md 120.16). NEVER shipped - the Makefile builds it
; into build/vfx8.o88 and the disk build/vesafsx8.img opens it by autostart.
;
; Key 's' is the OTHER half (SPEC.md 120.16, F1): a SAME-MODE bracket, which asks
; OSAPI_FSX_SURF for the rect it owns - on this packed desktop - and blacks all
; of it through OSAPI_GFX_FILL; a key leaves.
;
; Key 'g' enters the bracket. Inside: OSAPI_FSX_MODE FSXM_VBE8, the DAC
; loaded with a 256-colour ramp (ports 3C8h/3C9h, a bracket may), then
; every pixel written through the FSI block ALONE - FSI_SEG, FSI_STRIDE,
; FSI_BSTEP - moving the 64KB window with int 10h AX=4F05h, so the picture
; crosses all five windows. A key leaves; the desktop must come back.
;
; THE PICTURE (tests/vesafsx8.py reads it back): 40 vertical bars 16 pixels
; wide, bar b in horizontal band k (96 rows each, five of them) is colour
; index b*6 + k, and the DAC names every index with its own triple - so a
; bank that does not switch repeats the wrong rows and every sample in the
; other windows is off.
;
; Key 'r' is SPEC.md 120.16's kern_mega arm: the bracket is first asked with
; FSXF_REAL (53.2.3) and OSAPI_FSX_MODE FSXM_VBE8 inside it is RECORDED in
; f8_r1 - 'A' accepted (kern_big ignores FSXF_REAL; so does a kern_mega bracket
; that fell back to protected mode), 'D' declined (a kern_mega bracket that
; DID run in real mode refuses id 9: the image is reached through selectors).
; On 'D' the package retries WITHOUT FSXF_REAL, draws the picture there and
; records that run's result in f8_r2. f8_rsi is SI as the first call returned
; it (FSXR_REAL = 0 went in).
;
; Result char in the window: '-' idle, 'K' ran, 'R' fsx_mode refused, 'F'
; fsx_run refused.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'VESAFSX8', f8_entry

F8_BAR      equ 16                  ; pixels a bar is wide
F8_BANDH    equ 96                  ; rows a band is high
F8_CONT_W   equ 198
F8_CONT_H   equ 59

f8_entry:
    push si
    xor bx, bx
    call OSAPI_FSX_CAPS             ; AX = the mask: bit 9 is FSXM_VBE8
    mov [f8_caps], ax
    mov byte [f8_res], '-'
    mov si, f8_tpl
    call OSAPI_WM_CREATE
    pop si
    ret

; f8_paint - W_PAINT: the caps mask, the result char, the key legend
f8_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    mov ax, [f8_caps]
    mov bx, f8_s_caps+5
    call f8_hex4
    mov al, [f8_res]
    mov [f8_s_caps+12], al
    mov bx, si
    call OSAPI_WM_CONTENT           ; AX = left, DX = top
    mov cx, ax
    add cx, 6
    mov al, CBLACK
    call OSAPI_SET_COLOR
    add dx, 10
    mov si, f8_s_caps
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    add dx, 16
    mov si, f8_s_key
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; f8_hex4 - AX as four hex characters at DS:BX
f8_hex4:
    push ax
    push cx
    push dx
    mov dx, ax
    mov cx, 4
.dig:
    push cx
    mov cl, 4
    rol dx, cl
    pop cx
    mov al, dl
    and al, 0x0F
    add al, '0'
    cmp al, '9'
    jbe .st
    add al, 'A'-'0'-10
.st:
    mov [bx], al
    inc bx
    loop .dig
    pop dx
    pop cx
    pop ax
    ret

; f8_onkey - W_ONKEY: 'g' = the bracket
f8_onkey:
    push ax
    push bx
    push cx
    push dx
    push si
    mov dx, f8_main
    cmp al, 'g'
    je .go
    mov dx, f8_surf
    cmp al, 's'
    je .go
    cmp al, 'r'
    jne .out
    ; --- 'r': FSXF_REAL first, then without it when id 9 was declined ----
    mov byte [f8_real], 1
    mov byte [f8_r1], '-'
    mov byte [f8_r2], '-'
    mov bx, si
    mov ax, f8_main
    mov cx, FSXF_REAL
    push si
    xor si, si                      ; SI = FSXR_REAL in (53.2.3)
    xor bp, bp                      ; no list: this bracket reads no file
    call OSAPI_FSX_RUN
    mov ax, si
    mov [f8_rsi], al                ; the answer: FSXR_* (kern_big: as it went)
    pop si
    jc .rfail
    cmp byte [f8_r1], 'D'
    jne .repaint                    ; accepted: the bracket drew and ended
%ifdef F8_NORETRY                   ; (the test's RED: a package that gives up
    jmp short .repaint              ; at the first refusal - no picture)
%endif
    mov byte [f8_real], 0
    mov bx, si
    mov ax, f8_main
    xor cx, cx                      ; ...declined: the SAME bracket, no flag
    call OSAPI_FSX_RUN
    jc .rfail
    mov al, [f8_res]
    mov [f8_r2], al
    jmp short .repaint
.rfail:
    mov byte [f8_res], 'F'
    jmp short .repaint
.go:
    mov bx, si                      ; BX = our window, AX = the exclusive
    mov ax, dx                      ; main, CX = no flags (SPEC.md 53.1)
    xor cx, cx
    call OSAPI_FSX_RUN
    jnc .repaint
    mov byte [f8_res], 'F'
.repaint:
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov bx, si
    call OSAPI_WM_CONTENT
    mov bx, dx
    mov cx, ax
    add cx, F8_CONT_W-1
    add dx, F8_CONT_H-1
    call OSAPI_GFX_FILL
    call f8_paint
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; f8_main - the exclusive main: SI = our window, ES = KERNEL_SEG, DS = CS =
;           ours, gfx lock held, the world frozen. A near ret leaves
; -----------------------------------------------------------------------------
f8_main:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    push ds
    pop es                          ; the info block is ours: ES = DS
    mov di, f8_info
    mov al, FSXM_VBE8
    call OSAPI_FSX_MODE
    mov al, 'A'
    jnc .r1
    mov al, 'D'
.r1:
    cmp byte [f8_real], 0
    je .r2
    mov [f8_r1], al                 ; ('r': what the FSXF_REAL bracket was told)
.r2:
    cmp al, 'D'
    jne .have
    mov byte [f8_res], 'R'
    jmp .done
.have:
    mov byte [f8_res], 'K'
    ; --- the DAC: index i is (i & 63, (i >> 6) * 21, i * 37 & 63), 6-bit,
    ; --- which names the index from any one pixel (tests/vesafsx8.py)
    mov dx, 0x3C8
    xor al, al
    out dx, al
    inc dx
    xor bx, bx
.dac:
    mov al, bl
    and al, 63
    out dx, al                      ; red
    mov al, bl
    mov cl, 6
    shr al, cl
    mov ah, 21
    mul ah
    out dx, al                      ; green
    mov al, bl
    mov ah, 37
    mul ah
    and al, 63
    out dx, al                      ; blue
    inc bx
    cmp bx, 256
    jb .dac
    ; --- the picture, a row at a time, windows moved through 4F05h -------
    mov word [f8_page], 0xFFFF      ; no window chosen yet
    xor ax, ax
    mov [f8_offl], ax               ; the running byte offset, 32 bits
    mov [f8_offh], ax
    mov byte [f8_band], 0xFF
    xor bp, bp                      ; BP = y
.row:
    mov ax, bp
    xor dx, dx
    mov cx, F8_BANDH
    div cx
    cmp al, [f8_band]
    je .built
    mov [f8_band], al
    call f8_mkrow                   ; the row buffer for this band
.built:
    mov cx, [f8_info+FSI_W]         ; copy it to the surface at the running
    mov si, f8_row                  ; offset, window by window
.chunk:
    call f8_win                     ; ES = FSI_SEG, DI = the offset in the
    mov ax, di                      ; window, which is the right one now
    neg ax                          ; room to the window's end (0 = 64KB)
    jz .go
    cmp cx, ax
    jbe .go
    sub cx, ax                      ; a row across a window edge: AX bytes
    push cx                         ; here, the rest in the next window
    mov cx, ax
    cld
    rep movsb
    add [f8_offl], ax
    adc word [f8_offh], 0
    pop cx
    jmp .chunk
.go:
    cld
    rep movsb                       ; CX = what is left of the row
    ; recompute from y instead of tracking: offset = (y + 1) * stride
    inc bp
    mov ax, bp
    mul word [f8_info+FSI_STRIDE]   ; DX:AX
    mov [f8_offl], ax
    mov [f8_offh], dx
    cmp bp, [f8_info+FSI_H]
    jb .row
    xor ah, ah                      ; any key leaves
    int 0x16
.done:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; f8_surf - the same-mode bracket: the whole rect OSAPI_FSX_SURF answers,
;           blacked through the kernel's own fill, then a key
f8_surf:
    push ax
    push bx
    push cx
    push dx
    call OSAPI_FSX_SURF             ; AX = x, BX = y, CX = w, DX = h
    jnc .have
    mov byte [f8_res], 'R'          ; refused: what the packed desktop used to say
    jmp short .out
.have:
    mov byte [f8_res], 'S'
    add cx, ax
    dec cx                          ; the fill takes inclusive corners
    add dx, bx
    dec dx
    mov [f8_sx2], cx
    mov [f8_sy2], dx
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov cx, [f8_sx2]
    mov dx, [f8_sy2]
    call OSAPI_GFX_FILL             ; AX, BX = the corner SURF gave
    xor ah, ah                      ; any key leaves
    int 0x16
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; f8_win - the window holding byte [f8_offh:f8_offl] of the surface
; out: ES = FSI_SEG, DI = the offset in it. BX/CX/DX/SI/BP kept
f8_win:
    push ax
    push bx
    push cx
    push dx
    push si
    mov ax, [f8_offh]               ; 64KB pages: the high word IS the page
    cmp ax, [f8_page]
    je .same
    mov [f8_page], ax
    mul word [f8_info+FSI_BSTEP]    ; the page's DX for 4F05h
    mov dx, ax
    mov ax, 0x4F05
    xor bx, bx                      ; BH = 0 set, BL = window A
    push bp
%ifndef F8_NOBANK                   ; (the test's RED: no window is ever moved)
    int 0x10                        ; (kern_mega's reflection hands BP back
%endif
    pop bp                          ; changed: the package saves its own)
.same:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    mov es, [f8_info+FSI_SEG]
    mov di, [f8_offl]
    ret

; f8_mkrow - the row buffer for band [f8_band]: bar b is index b*6 + band
f8_mkrow:
    push ax
    push bx
    push cx
    push di
    push es
    push ds
    pop es
    cld
    mov di, f8_row
    xor bx, bx
.b:
    mov al, bl
    mov ah, 6
    mul ah                          ; AX = b * 6
    add al, [f8_band]
    mov cx, F8_BAR
    rep stosb
    inc bx
    cmp bx, 40
    jb .b
    pop es
    pop di
    pop cx
    pop bx
    pop ax
    ret

; --- window template (SPEC.md 11: 12 bytes, 6 words) -------------------------
f8_tpl:
    dw 300, 60, 200, 78             ; x, y, w, h -> content 198 x 59
    dw f8_ttl, f8_cls
    OS88_CLASS f8_cls, 0, PAINT, f8_paint, ONKEY, f8_onkey

f8_ttl:     db 'VBE8 Test', 0
f8_s_caps:  db 'CAPS=....  [-]', 0  ; +5 the mask, +12 the result char
f8_s_key:   db 'g: vbe8  s: surf  r: real', 0

F8_BSS_TOTAL equ 2 + 1 + 1 + 2 + 2 + 2 + 16 + 640 + 4 + 4

    OS88_BSS F8_BSS_TOTAL
    OS88_IMAGE_END

; --- loader-zeroed bss (SPEC.md 21 step 5) -----------------------------------
f8_caps equ os88_image_end + 0      ; word
f8_res  equ os88_image_end + 2      ; byte
f8_band equ os88_image_end + 3      ; byte
f8_page equ os88_image_end + 4      ; word: the window page set (FFFFh none)
f8_offl equ os88_image_end + 6      ; word: the running offset, low
f8_offh equ os88_image_end + 8      ; word: ...and high
f8_info equ os88_image_end + 10     ; FSI_SIZE bytes
f8_row  equ os88_image_end + 26     ; one row of pixels
f8_sx2  equ os88_image_end + 666    ; word: the surf bracket's right edge
f8_sy2  equ os88_image_end + 668    ; word: ...and bottom
f8_real equ os88_image_end + 670    ; byte: 1 while 'r' is in its FSXF_REAL bracket
f8_r1   equ os88_image_end + 671    ; byte: the id 9 answer there, 'A' or 'D'
f8_r2   equ os88_image_end + 672    ; byte: the retry's result char ('K'), or '-'
f8_rsi  equ os88_image_end + 673    ; byte: SI as OSAPI_FSX_RUN returned it
