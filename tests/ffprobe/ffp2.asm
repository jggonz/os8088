; =============================================================================
; os8088 - tests/ffprobe/ffp2.asm
;
; FFP2: Floppy Flipper's probes P2, P5 and P8 (docs/plans/
; FLOPPY-FLIPPER-PLAN.md section 18), for the two 6845 cards. NEVER shipped
; and not a suite row: tests/ffprobe/ffp2.py builds it onto a scratch floppy
; with the table's picture and drives it.
;
;  P5  The table is a FLAT BITMAP IN RAM - 320x600 at 2 bits a pixel on the
;      CGA, 640x936 at 1 bit on the Hercules - and the screen is a ring of
;      8,192 bytes a bank, scrolled by the 6845's start address. What does
;      an entering row cost when it is copied from a flat image?
;  P8  The Hercules image is 74,880 bytes: more than a segment. One claim
;      holds it, and a line is found by segment arithmetic (80 bytes a line
;      is 5 paragraphs). REAL MODE ONLY - kern_mega's selectors forbid it,
;      and the game will not do it this way.
;  P2  FINE SCROLL by R5, the vertical total adjust: R5 adds scan lines at
;      the end of the frame and so moves the next frame's picture down. A
;      row is 2 lines on the CGA and 4 on the Hercules; stepping R5 through
;      a row's height and then the start address by a row scrolls a line at
;      a time. F turns it on and off, so the two can be compared on a
;      monitor - which is the half of this an emulator cannot settle.
;
; PORTED (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md), from Bonanza on the
; bounce-bonanza branch, apps/bonanza/bzvideo.inc:
;   the ring     a world row's address is (row bytes x row) mod 8192 in every
;                bank and never depends on the scroll; the start address is
;                (row words x top row) mod 4096 (bz_snew).
;   the order    entering rows into the slack FIRST, then the wait, then the
;                start address (rule 1 of its section 148.2).
;   the row      MOVSW a bank, split once where a row crosses the ring's end
;                (bz_row) - but from a flat image, with no block map.
;   the start    R12 high, R13 low (bz_flip).
;   the Hercules R6 and R7 alone reprogrammed; 3BAh bit 7 LOW is the retrace
;                (bz_vinit).
; The Hercules field is 640 pixels of the 720: a row is 5 blank bytes, 80 of
; picture and 5 blank, and 312 lines (78 rows) of the 348 are shown, so that
; circles stay round (the plan, section 4).
;
; Keys in the bracket: 0-8 the camera's speed in LINES a frame; F fine
; scroll on/off; Esc out.
;
; BEYOND THE SLACK. The CGA's ring has room for two entering rows. A third
; and fourth are written AFTER vertical sync begins, over rows the frame just
; shown no longer needs; the start address taken at the next frame shows them
; in their new place. So the camera can move 4 rows (8 lines) a frame with
; all 200 lines kept.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'FFP2', f2_entry

F2_CONT_W   equ 340
F2_CONT_H   equ 44
F2_RING     equ 2000h               ; a bank of the ring
F2_IMGB     equ 80                  ; picture bytes a line, either card

; -----------------------------------------------------------------------------
f2_entry:
    push si
    xor bx, bx
    call OSAPI_FSX_CAPS             ; AX = the modes this display offers
    mov [f2_caps], ax
    mov si, f2_tpl
    call OSAPI_WM_CREATE
    pop si
    ret

; f2_paint - W_PAINT: the legend and the last answer
f2_paint:
    push si
    mov bx, si
    call OSAPI_WM_CONTENT
    mov [f2_wx], ax
    mov [f2_wy], dx
    mov si, f2_legend
    mov dx, 6
.l:
    lodsw
    or ax, ax
    jz .r
    push si
    mov si, ax
    mov cx, [f2_wx]
    add cx, 6
    push dx
    add dx, [f2_wy]
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop dx
    add dx, 10
    pop si
    jmp short .l
.r:
    pop si
    ret

; f2_onkey - W_ONKEY: Enter loads the picture (on the desktop, where a
; refusal may be shown) and runs the bracket
f2_onkey:
    push si
    cmp al, 13
    jne .r
    call f2_card
    jc .no
    call f2_load
    jc .nof
    mov bx, si
    mov ax, f2_main
    xor cx, cx
    call OSAPI_FSX_RUN
    jnc .back
.no:
    mov byte [f2_res], 'N'
    jmp short .back
.nof:
    mov byte [f2_res], 'F'
.back:
    pop si
    push si
    mov bx, si
    call OSAPI_WM_CLIP_SET
    jc .r
    call f2_paint
.r:
    pop si
    ret

; f2_card - which card, and its numbers. CF = 1: neither 6845 card
f2_card:
    mov ax, [f2_caps]
    test ax, 1 << FSXM_HERC
    jnz .herc
    test ax, 1 << FSXM_CGA320
    jz .none
    mov byte [f2_herc], 0
    mov byte [f2_mode], FSXM_CGA320
    mov word [f2_rl], 2             ; lines a row
    mov byte [f2_lsh], 1
    mov word [f2_rb], 80            ; ring bytes a row
    mov word [f2_h], 100            ; rows shown
    mov word [f2_lines], 600        ; the picture's lines
    mov word [f2_crtc], 3D4h
    mov word [f2_vrport], 3DAh
    mov word [f2_vrbits], 0008h     ; 3DAh bit 3 HIGH: in the retrace
    mov byte [f2_r5], 6             ; R5 as the mode leaves it
    mov word [f2_name], f2_n_cga
    mov word [f2_slack], 2          ; 192 bytes of slack: two rows
    clc
    ret
.herc:
    mov byte [f2_herc], 1
    mov byte [f2_mode], FSXM_HERC
    mov word [f2_rl], 4
    mov byte [f2_lsh], 2
    mov word [f2_rb], 90
    mov word [f2_h], 78
    mov word [f2_lines], 936
    mov word [f2_crtc], 3B4h
    mov word [f2_vrport], 3BAh
    mov word [f2_vrbits], 8080h     ; 3BAh bit 7 LOW: in the retrace
    mov byte [f2_r5], 2
    mov word [f2_name], f2_n_herc
    mov word [f2_slack], 8          ; 1,172 bytes: thirteen rows; 8 will do
    clc
    ret
.none:
    stc
    ret

; f2_load - the picture into one claim: [f2_lines] x 80 bytes, 5 paragraphs
; a line. CF = 1: no memory or no file
f2_load:
    cmp word [f2_img], 0
    jne .have
    mov ax, [f2_lines]
    mov bx, 5
    mul bx                          ; paragraphs
    inc ax
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .r
    mov [f2_img], dx
.have:
    push es
    push si
    mov ax, [f2_lines]
    mov bx, F2_IMGB
    mul bx                          ; DX:AX = the bytes
    mov cx, ax
    mov es, [f2_img]
    xor bx, bx
    mov si, [f2_name]
    call OSAPI_FILE_READ            ; ES:BX the buffer, DX:CX its capacity
    pop si
    pop es
.r:
    ret

; =============================================================================
; f2_main - the bracket: DS = CS = ours, SI = the window, ES = KERNEL_SEG
; =============================================================================
f2_main:
    push es
    cld
    push ds
    pop es
    mov al, [f2_mode]
    mov di, f2_info
    call OSAPI_FSX_MODE
    jnc .mode
    mov byte [f2_res], 'M'
    jmp f2_out
.mode:
    cmp byte [f2_herc], 0
    jne .hset
    mov dx, 3D8h                    ; the CGA: mode 5's bit, so the palette is
    mov al, 2Eh                     ; cyan, red and white (Bonanza's bz_cmode
    out dx, al                      ; with bit 2)
    inc dx
    mov al, 30h                     ; ...bright
    out dx, al
    jmp short .set
.hset:
    mov dx, 3B4h                    ; the Hercules: 78 rows shown, the sync
    mov ax, 78 * 256 + 6            ; moved up to centre them (bz_vinit's two
    out dx, ax                      ; writes, other values)
    mov ax, 83 * 256 + 7
    out dx, ax
.set:
    mov ax, [f2_lines]              ; the camera's last line
    mov bx, [f2_h]
    mov cl, [f2_lsh]
    shl bx, cl
    sub ax, bx
    mov [f2_max], ax
    mov word [f2_line], 0
    mov word [f2_top], 0
    mov word [f2_vel], 1
    mov byte [f2_dir], 1
    mov byte [f2_fine], 1
    mov byte [f2_res], 'K'
    xor ax, ax                      ; the first picture: every row in view
    mov cx, [f2_h]
.fill:
    call f2_wrow
    inc ax
    loop .fill
    xor ax, ax
    call f2_start

; --- the frame: half the refresh ----------------------------------------------
f2_frame:
    call f2_camera                  ; AX = the new line
f2_rows0:
    call f2_enter                   ; entering rows, into the slack
f2_rows1:
    call f2_vsrise                  ; vertical sync begins now
    call f2_show                    ; the start address, and R5
f2_done:
    inc word [f2_frames]
    call f2_vsrise                  ; ...and the refresh in between is skipped
    mov ah, 1
    int 16h
    jz f2_frame
    xor ah, ah
    int 16h
    cmp al, 27
    je f2_out
    call f2_key
    jmp short f2_frame
f2_out:
    pop es
    ret

; f2_key - AL = a key
f2_key:
    cmp al, '0'
    jb .l
    cmp al, '8'
    ja .l
    sub al, '0'
    xor ah, ah
    mov [f2_vel], ax
    ret
.l:
    or al, 20h
    cmp al, 'f'
    jne .r
    xor byte [f2_fine], 1
.r:
    ret

; f2_camera - the next line at the top of the view, back and forth over the
; picture; without fine scroll it moves a whole row or not at all. Out AX
f2_camera:
    mov ax, [f2_line]
    mov bx, [f2_vel]
    cmp byte [f2_fine], 0
    jne .v
    or bx, bx
    jz .v
    mov bx, [f2_rl]                 ; no fine scroll: a row a frame
.v:
    cmp byte [f2_dir], 0
    jne .down
    sub ax, bx
    jns .set
    xor ax, ax
    mov byte [f2_dir], 1
    jmp short .set
.down:
    add ax, bx
    cmp ax, [f2_max]
    jbe .set
    mov ax, [f2_max]
    mov byte [f2_dir], 0
.set:
    cmp byte [f2_fine], 0
    jne .r
    mov bx, [f2_rl]                 ; ...and stands on a row
    dec bx
    not bx
    and ax, bx
.r:
    mov [f2_line], ax
    ret

; f2_enter - the rows the view gains by moving to [f2_line]. The ring's slack
; holds [f2_slack] of them, written now, where the ring is not being shown.
; Any more would land on rows that ARE being shown - the ones about to leave
; the view - so they are left for f2_show to write once the frame's display
; is over: [f2_pendr] the first, [f2_pendn] how many. Nearest the view first.
; [f2_new] = the new top row
f2_enter:
    mov ax, [f2_line]
    mov cl, [f2_lsh]
    shr ax, cl
    mov [f2_new], ax
    mov word [f2_pendn], 0
    mov bx, [f2_top]
    cmp ax, bx
    je .r
    ja .down
    mov cx, bx                      ; up: top - new rows, from top - 1 upward
    sub cx, ax
    mov ax, bx
    dec ax
    mov word [f2_step], -1
    jmp short .go
.down:
    mov cx, ax                      ; down: new - top rows, from top + h on
    sub cx, bx
    mov ax, bx
    add ax, [f2_h]
    mov word [f2_step], 1
.go:
    mov dx, [f2_slack]
.w:
    or dx, dx
    jz .pend
    call f2_wrow
    add ax, [f2_step]
    dec dx
    loop .w
    ret
.pend:
    mov [f2_pendr], ax
    mov [f2_pendn], cx
.r:
    ret

; f2_show - after the sync's rise: the new start address and, with fine
; scroll, R5. Both are taken at the frame's end, so they land together
f2_show:
    mov ax, [f2_new]
    cmp ax, [f2_top]
    je .fine                        ; (a still row: the CRTC holds it)
    mov [f2_top], ax
    call f2_start
.fine:
    mov ah, [f2_r5]
    cmp byte [f2_fine], 0
    je .r5
    mov bx, [f2_line]               ; the picture drawn LOWER by the lines of
    mov cx, [f2_rl]                 ; this row not yet scrolled: rl-1 at the
    dec cx                          ; row's first line, 0 at its last
    and bx, cx
    sub cx, bx
    add ah, cl
    cmp byte [f2_herc], 0
    je .r5
    dec ah                          ; (the Hercules: R5 1..4 about its 2)
.r5:
    cmp ah, [f2_r5now]
    je .r
    mov [f2_r5now], ah
    mov dx, [f2_crtc]
    mov al, 5
    out dx, ax
.r:
f2_blank0:
    mov cx, [f2_pendn]              ; the rows the slack had no room for: the
    jcxz .x                         ; frame's display is over, so the rows
    mov ax, [f2_pendr]              ; they replace are no longer on the glass
.p:
    call f2_wrow
    add ax, [f2_step]
    loop .p
.x:
f2_blank1:
    ret

; f2_start - AX = the top row: the start address, (row words x row) mod 4096,
; to R12 (high) and R13 (low)
f2_start:
    mov bx, [f2_rb]
    shr bx, 1
    mul bx
    and ax, 0FFFh
    mov cx, ax
    mov dx, [f2_crtc]
    mov al, 0Ch
    mov ah, ch
    out dx, ax
    mov al, 0Dh
    mov ah, cl
    out dx, ax
    ret

; f2_vsrise - wait for vertical sync to begin (out of it, then into it)
f2_vsrise:
    mov dx, [f2_vrport]
    mov bx, [f2_vrbits]
    mov cx, 0FFFFh
.a:
    in al, dx
    xor al, bh
    test al, bl
    loopnz .a
    mov cx, 0FFFFh
.b:
    in al, dx
    xor al, bh
    test al, bl
    loopz .b
    ret

; -----------------------------------------------------------------------------
; f2_wrow - write world row AX into the ring: its 2 (4) lines to the 2 (4)
; banks at (row bytes x row) mod 8192. Preserves every register
; -----------------------------------------------------------------------------
f2_wrow:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    mov bx, ax
    mul word [f2_rb]
    and ax, F2_RING - 1
    mov dx, ax                      ; DX = the row's place in a bank
    mov cl, [f2_lsh]                ; the row's first line, and its segment:
    shl bx, cl                      ; 5 paragraphs a line
    mov ax, bx
    shl ax, 1
    shl ax, 1
    add ax, bx
    add ax, [f2_img]
    mov bx, [f2_rl]                 ; BX = the lines
    mov bp, [f2_rb]
    sub bp, F2_IMGB                 ; BP = 10 on the Hercules, 0 on the CGA
    mov cx, dx
    add cx, [f2_rb]
    mov es, [f2_info + FSI_SEG]
    mov ds, ax                      ; (DS is the picture's from here)
    xor si, si
    cmp cx, F2_RING
    ja .wrap
.line:                              ; the row lies whole in the bank
    mov di, dx
    or bp, bp
    jz .cga
    xor ax, ax
    stosw
    stosw
    stosb
    mov cx, F2_IMGB / 2
    rep movsw
    stosw
    stosw
    stosb
    jmp short .next
.cga:
    mov cx, F2_IMGB / 2
    rep movsw
.next:
    add dx, F2_RING
    dec bx
    jnz .line
    jmp short .done
.wrap:                              ; it crosses the ring's end: a byte at a
    mov di, dx                      ; time, the bank's 13 bits kept
    mov cx, F2_IMGB
    add cx, bp
    mov ah, 5                       ; AH = the left blank left (Hercules)
    or bp, bp
    jnz .wb
    xor ah, ah
.wb:
    xor al, al
    or ah, ah
    jz .pic
    dec ah
    jmp short .put
.pic:
    cmp cx, 5                       ; the right blank
    ja .get
    or bp, bp
    jnz .put
.get:
    lodsb
.put:
    mov [es:di], al
    inc di
    test di, F2_RING - 1
    jnz .nw
    sub di, F2_RING
.nw:
    loop .wb
    add dx, F2_RING
    dec bx
    jnz .wrap
.done:
    pop es
    pop ds
    inc word [f2_nrow]
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- data ---------------------------------------------------------------------
f2_n_cga:   db 'EHCGA.BIN', 0
f2_n_herc:  db 'EHHRC.BIN', 0

; what the host reads back (in the image, so the map names them)
f2_frames:  dw 0                    ; frames shown
f2_line:    dw 0                    ; the view's top line
f2_top:     dw 0                    ; the row the CRTC starts at
f2_new:     dw 0
f2_nrow:    dw 0                    ; rows written
f2_slack:   dw 0                    ; rows the ring's slack holds
f2_step:    dw 0                    ; +1 entering at the foot, -1 at the top
f2_pendr:   dw 0                    ; rows left for the blanking: the first
f2_pendn:   dw 0                    ; ...and how many
f2_vel:     dw 0
f2_max:     dw 0
f2_img:     dw 0                    ; the picture's claim
f2_dir:     db 0
f2_fine:    db 0
f2_r5now:   db 0FFh
f2_herc:    db 0
f2_res:     db '?'                  ; K ran, N no 6845 card, M mode refused, F file

f2_tpl:
    dw 120, 90, F2_CONT_W + 2, F2_CONT_H + TITLE_H + 2
    dw f2_ttl, f2_cls
    OS88_CLASS f2_cls, 0, PAINT, f2_paint, ONKEY, f2_onkey
f2_ttl:     db 'Flipper probe 2', 0
f2_legend:  dw f2_l1, f2_l2, 0
f2_l1:      db 'Enter: the table, scrolled. Esc ends.', 0
f2_l2:      db '0-8 lines a frame   F fine scroll', 0

    align 2, db 0
    OS88_BSS 32 + FSI_SIZE
    OS88_IMAGE_END
f2_caps     equ os88_image_end      ; word: OSAPI_FSX_CAPS's mask
f2_wx       equ f2_caps + 2
f2_wy       equ f2_wx + 2
f2_rl       equ f2_wy + 2           ; word: lines a row
f2_rb       equ f2_rl + 2           ; word: ring bytes a row
f2_h        equ f2_rb + 2           ; word: rows shown
f2_lines    equ f2_h + 2            ; word: the picture's lines
f2_crtc     equ f2_lines + 2
f2_vrport   equ f2_crtc + 2
f2_vrbits   equ f2_vrport + 2
f2_name     equ f2_vrbits + 2
f2_lsh      equ f2_name + 2         ; byte
f2_mode     equ f2_lsh + 1          ; byte
f2_r5       equ f2_mode + 1         ; byte
f2_info     equ f2_r5 + 3           ; FSI_SIZE
