; =============================================================================
; os8088 - tests/ffprobe/ffp3.asm
;
; FFP3: Floppy Flipper's probe P6 (docs/plans/completed/FLOPPY-FLIPPER-PLAN.md sections
; 11 and 18) - the LED display. NEVER shipped and not a suite row:
; tests/ffprobe/ffp3.py builds it onto a scratch floppy with a clip blob
; (FFCLIPS.BIN, made by tools/ffdmd.py) and drives it.
;
; The display itself is apps/flipper/ffdmd.inc, included here as the game's
; engine will include it. This file is only what stands where the engine
; will: a mode, a plain bezel, the blob in a heap claim, a frame paced by the
; retrace at half the refresh rate, and keys.
;
;   VGA       unchained 320x200x256 (FSXM_MODEX with the 400-line timing
;             written back: tests/ffprobe/ffp1.asm fp_mode200, which is
;             apps/video/video.asm vp_scrset). The display is written
;             straight into VRAM at x 88, line 76.
;   CGA       320x200x4, red/cyan/white. Written straight onto the plain
;             interleaved screen (F3_DIRECT), or - as the game must, because
;             its table is a RAM image and its screen a ring - expanded into
;             a RAM image and each written span copied to the screen
;             (F3_IMAGE; f3_hook stands where the engine's ring writer will,
;             without the ring's wrap).
;   Hercules  720x348; the display's 256 x 72 pixels at x 216, line 136, by
;             the image and the copy.
;
; Keys in the bracket: 1-9 start a clip; H then holds its last frame, L
; loops it; T the text demo (two lines and a score counting up); E every
; line / every other line (/ one in three, Hercules); I image or direct
; (CGA); R repaint everything; S stop the clip; Esc out. The host can press
; a key by writing it to f3_cmd.
;
; WHAT THE HOST MEASURES, between labels, nothing in the guest counting:
;   f3_t0 .. f3_t1   fd_tick: a clip frame's decode, or nothing
;   f3_t1 .. f3_t2   fd_write: the dirty spans expanded - and, by the image,
;                    copied to the screen (F3_IMAGE) or not (F3_ALONE: the
;                    difference is the copy)
;   f3_s0 .. f3_s1   the score's digits redrawn (fd_textd)
;   f3_m0 .. f3_m1   the two-line message drawn (fd_clear, fd_text x 2)
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'FFP3', f3_entry

%define FD_VGA
%define FD_CGA
%define FD_HERC
%define fd_bss (f3_fdbss)

F3_CONT_W   equ 340
F3_CONT_H   equ 44
F3_BLOBP    equ 3072                ; the blob's claim: 48KB of paragraphs
F3_BLOBMAX  equ 0xC000
F3_K_VGA    equ 0
F3_K_CGA    equ 1
F3_K_HERC   equ 2
F3_IMGB     equ 32                  ; the image's bytes a line: the display's

%include "flipper/ffdmd.inc"          ; (first: its names are macros)

; -----------------------------------------------------------------------------
f3_entry:
    push si
    xor bx, bx
    call OSAPI_FSX_CAPS             ; AX = the modes this display offers
    mov [f3_caps], ax
    mov si, f3_tpl
    call OSAPI_WM_CREATE
    pop si
    ret

; f3_paint - W_PAINT: the legend
f3_paint:
    push si
    mov bx, si
    call OSAPI_WM_CONTENT
    mov [f3_wx], ax
    mov [f3_wy], dx
    mov si, f3_legend
    mov dx, 6
.l:
    lodsw
    or ax, ax
    jz .r
    push si
    mov si, ax
    mov cx, [f3_wx]
    add cx, 6
    push dx
    add dx, [f3_wy]
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop dx
    add dx, 10
    pop si
    jmp short .l
.r:
    pop si
    ret

; f3_onkey - W_ONKEY: Enter loads the blob (on the desktop, where a refusal
; may be shown) and runs the bracket
f3_onkey:
    push si
    cmp al, 13
    jne .r
    call f3_card
    call f3_load
    jc .nof
    mov bx, si
    mov ax, f3_main
    xor cx, cx
    call OSAPI_FSX_RUN
    jnc .back
    mov byte [f3_res], 'N'
    jmp short .back
.nof:
    mov byte [f3_res], 'F'
.back:
    pop si
    push si
    mov bx, si
    call OSAPI_WM_CLIP_SET
    jc .r
    call f3_paint
.r:
    pop si
    ret

; f3_card - which card, and its numbers
f3_card:
    mov ax, [f3_caps]
    test ax, 1 << FSXM_MODEX
    jnz .vga
    test ax, 1 << FSXM_HERC
    jnz .herc
    mov byte [f3_kind], F3_K_CGA
    mov byte [f3_fsxm], FSXM_CGA320
    mov word [f3_vrport], 0x3DA
    mov word [f3_vrbits], 0x0008    ; bit 3 HIGH: in the retrace
    mov byte [fd_gfps], 30
    mov word [f3_y0], 76
    mov word [f3_xb], 22            ; x 88
    mov word [f3_lpr], 2
    mov word [f3_fill], 0x00FF
    ret
.herc:
    mov byte [f3_kind], F3_K_HERC
    mov byte [f3_fsxm], FSXM_HERC
    mov word [f3_vrport], 0x3BA
    mov word [f3_vrbits], 0x8080    ; bit 7 LOW: in the retrace
    mov byte [fd_gfps], 25
    mov word [f3_y0], 136
    mov word [f3_xb], 27            ; x 216: 40 of border, then world x 88
    mov word [f3_lpr], 3
    mov word [f3_fill], 0x00FF
    mov byte [f3_via], 1            ; only by the image
    ret
.vga:
    mov byte [f3_kind], F3_K_VGA
    mov byte [f3_fsxm], FSXM_MODEX
    mov word [f3_vrport], 0x3DA
    mov word [f3_vrbits], 0x0008
    mov byte [fd_gfps], 35
    mov word [f3_y0], 76
    mov word [f3_xb], 22
    mov word [f3_lpr], 2
    mov word [f3_fill], 0x0060      ; colour 96, the bezel's
    mov byte [f3_via], 0
    ret

; f3_load - the blob into one claim. CF = 1: no memory or no file
f3_load:
    cmp word [f3_blob], 0
    jne .have
    mov ax, F3_BLOBP
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .r
    mov [f3_blob], dx
.have:
    push es
    push si
    mov es, [f3_blob]
    xor bx, bx
    xor dx, dx
    mov cx, F3_BLOBMAX
    mov si, f3_n_blob
    call OSAPI_FILE_READ
    pop si
    pop es
.r:
    ret

; =============================================================================
; f3_main - the bracket: DS = CS = ours, SI = the window, ES = KERNEL_SEG
; =============================================================================
f3_main:
    push es
    cld
    push ds
    pop es
    mov al, [f3_fsxm]
    mov di, f3_info
    call OSAPI_FSX_MODE
    jnc .mode
    mov byte [f3_res], 'M'
    jmp f3_out
.mode:
    cmp byte [f3_kind], F3_K_CGA
    jne .nc
    mov dx, 0x3D8                   ; mode 5's bit: cyan, red and white
    mov al, 0x2E                    ; (tests/ffprobe/ffp2.asm; Bonanza's
    out dx, al                      ; bz_cmode with bit 2)
    inc dx
    mov al, 0x30
    out dx, al
.nc:
    cmp byte [f3_kind], F3_K_VGA
    jne .nv
    call f3_mode200
    call f3_dac
.nv:
    call f3_lines
    call f3_bezel
    call fd_init
    mov ax, [f3_blob]
    mov [fd_blob + 2], ax
    mov word [fd_blob], 0
    call f3_setmode
    call f3_message
    mov byte [f3_res], 'K'

; --- the frame: half the refresh ----------------------------------------------
f3_frame:
    mov al, [fd_nd]
    mov [f3_ndb], al                ; rows still waiting as the frame begins
..@f3_t0:
    call fd_tick
..@f3_t1:
    mov ax, [f3_budget]
    jz .nonew
    inc word [f3_new]
    mov byte [f3_dec], 1
    mov ax, [f3_bdec]               ; (a frame that decoded: its own budget)
.nonew:
    call fd_write
..@f3_t2:
    cmp byte [f3_dec], 0            ; how far behind the glass was when a clip
    je .nolag                       ; frame came (its third frame on: the
    mov byte [f3_dec], 0            ; first is a whole repaint)
    inc word [f3_ndec]
    cmp word [f3_ndec], 3
    jb .nolag
    inc word [f3_lagn]
    mov al, [f3_ndb]
    xor ah, ah
    add [f3_lagsum], ax
    or al, al
    jnz .late
    inc word [f3_lag0]
.late:
    cmp al, [f3_lagmax]
    jbe .nolag
    mov [f3_lagmax], al
.nolag:
    cmp byte [f3_score], 0
    je .nos
    call f3_count
..@f3_s0:
    mov si, f3_digits
    mov di, f3_shadow
    mov dx, 0x0100                  ; row 1, canvas byte 0
    mov al, 3
    call fd_textd
..@f3_s1:
.nos:
    inc word [f3_frames]
    call f3_vsrise                  ; vertical sync begins now
    call f3_vsrise                  ; ...and the refresh in between is skipped
    mov cx, [f3_extra]              ; (the host's frame check: more of them,
    jcxz .go                        ; so the last finished frame is whole)
.x:
    push cx
    call f3_vsrise
    pop cx
    loop .x
.go:
    cmp word [f3_new], 0
    je .old
..@f3_chk:                             ; a clip frame is on the glass
    mov word [f3_new], 0
.old:
    mov al, [f3_cmd]
    or al, al
    jnz .cmd
    mov ah, 1
    int 0x16
    jz f3_frame
    xor ah, ah
    int 0x16
.cmd:
    mov byte [f3_cmd], 0
    cmp al, 27
    je f3_out
    call f3_key
    jmp f3_frame
f3_out:
    pop es
    ret

; f3_key - AL = a key
f3_key:
    cmp al, '1'
    jb .l
    cmp al, '1' + 15                ; (past '9': the host's, for clips 10..16)
    ja .l
    sub al, '1'
    mov ah, [f3_pflags]
    mov byte [f3_score], 0
    push ax
    xor ax, ax
    mov [f3_ndec], ax
    mov [f3_lagn], ax
    mov [f3_lagsum], ax
    mov [f3_lag0], ax
    mov [f3_lagmax], al
    pop ax
    call fd_start
    ret
.l:
    or al, 0x20
    cmp al, 't'
    jne .k1
    call fd_stop
    call f3_message
    mov byte [f3_score], 1
    ret
.k1:
    cmp al, 'e'
    jne .k2
    inc byte [f3_dmode]
    jmp f3_setmode
.k2:
    cmp al, 'r'
    jne .k3
    jmp fd_repaint
.k3:
    cmp al, 's'
    jne .k4
    jmp fd_stop
.k4:
    cmp al, 'h'
    jne .k5
    xor byte [f3_pflags], FDP_HOLD
    ret
.k5:
    cmp al, 'l'
    jne .k6
    xor byte [f3_pflags], FDP_LOOP
    ret
.k6:
    cmp al, 'i'
    jne .k7
    cmp byte [f3_kind], F3_K_VGA
    je .k7
    inc byte [f3_via]               ; direct, image + copy, image alone
    cmp byte [f3_via], 3
    jb .v
    mov byte [f3_via], 0
.v:
    cmp byte [f3_kind], F3_K_HERC
    jne .s
    cmp byte [f3_via], 0
    jne .s
    mov byte [f3_via], 1            ; (the Hercules has no direct way here)
.s:
    jmp f3_setmode
.k7:
    ret

; f3_setmode - [f3_dmode] (wrapped to what the card has) and [f3_via] made
; so: the card's tables, where the display is written, its inside black
; again (a mode never writes the lines it leaves dark), everything dirty
f3_setmode:
    mov al, [f3_dmode]
    cmp byte [f3_kind], F3_K_HERC
    je .h
    cmp al, 2
    jb .set
    xor al, al
    jmp short .set
.h:
    cmp al, 3
    jb .set
    xor al, al
.set:
    mov [f3_dmode], al
    cmp byte [f3_kind], F3_K_VGA
    jne .nv
    call fd_vga_mode
    mov ax, [f3_ladr]
    mov dx, [f3_info + FSI_SEG]
    mov bx, 160
    mov cx, 80
    jmp short .pt
.nv:
    cmp byte [f3_kind], F3_K_CGA
    jne .nc
    call fd_cga_mode
    cmp byte [f3_via], 0
    jne .img
    mov ax, [f3_ladr]               ; straight onto the interleaved screen
    mov dx, [f3_info + FSI_SEG]
    mov bx, 80
    mov cx, 0x2000
    jmp short .pt
.nc:
    call fd_herc_mode
.img:
    mov word [fd_wvec], f3_hook     ; the RAM image: the display's rows, a
    mov ax, f3_img                  ; line after a line - and each row copied
    mov dx, ds                      ; to the screen as it is written
    mov bx, [f3_lpr]
    mov cl, 5
    shl bx, cl
    mov cx, F3_IMGB
.pt:
    call fd_point
    call f3_inside
    jmp fd_repaint

; f3_hook - fd_write's row, when the display is written by the RAM image:
; the card's row writer, then (F3_IMAGE) the span it wrote copied from the
; image to the screen, a line at a time. This is where the engine's ring
; writer will stand on the 6845 cards (it must also split a span at the
; ring's end, which a plain screen has not got). fd_write's contract:
; AL = first canvas byte, AH = bytes, BX = the row x 2; BX, CX, DX kept
f3_hook:
    push ax
    cmp byte [f3_xl], 0
    jne .xl
    call [fd_rowv]
    jmp short .wrote
.xl:                                ; (the host's check of fd_xline: the same
    push cx                         ; row, a line at a time)
    xor cx, cx
.x:
    push ax
    push si
    push di
    call fd_xline
    pop di
    pop si
    pop ax
    add di, [fd_ls]
    inc cl
    cmp cl, [fd_nl]
    jb .x
    pop cx
.wrote:
    pop ax
    cmp byte [f3_via], 1
    jne .r
    push bx
    push cx
    push dx
    push es
    mov es, [f3_info + FSI_SEG]
    mov cl, ah                      ; CL = canvas bytes: words a line
    xor ah, ah
    shl ax, 1
    mov dx, ax                      ; DX = the span's first byte in a line
    mov si, [bx + fd_rdst]
    add si, dx                      ; SI = its first line in the image
    mov ax, bx
    mul byte [f3_lpr]
    add ax, f3_ladr
    mov bp, ax                      ; [DS:BP] = the row's lines on the screen
    mov ch, [fd_nl]
.ln:
    push si
    push cx
    mov di, [ds:bp]
    add di, dx
    xor ch, ch
    rep movsw
    pop cx
    pop si
    add si, F3_IMGB
    inc bp
    inc bp
    dec ch
    jnz .ln
    pop es
    pop dx
    pop cx
    pop bx
.r:
    ret

; f3_message - the text demo's two lines, and the score's row made ready
f3_message:
..@f3_m0:
    call fd_clear
    mov si, f3_msg1
    mov dx, 0x0900                  ; row 9
    mov al, 3
    call fd_text
    mov si, f3_msg2
    mov dx, 0x1100                  ; row 17
    mov al, 2
    call fd_text
..@f3_m1:
    mov dx, 0x1002                  ; a bar between them, dim, and its lit part
    mov cx, 1 * 256 + 60
    mov al, 1
    call fd_bar
    mov dx, 0x1002
    mov cx, 1 * 256 + 23
    mov al, 3
    call fd_bar
    xor al, al                      ; and a row set whole: the four levels
    mov si, f3_rowpat
    call fd_setrow
    push es
    push ds
    pop es
    mov di, f3_shadow               ; nothing of the score is drawn yet
    mov cx, 5
    xor ax, ax
    rep stosw
    pop es
    ret

; f3_count - the score, up by 1,370, in its decimal digits
f3_count:
    mov si, f3_digits + 9
    mov di, f3_step + 9
    mov cx, 10
    xor ah, ah                      ; the carry
.d:
    mov al, [si]
    add al, [di]
    sub al, '0'
    add al, ah
    xor ah, ah
    cmp al, '9' + 1
    jb .ok
    sub al, 10
    inc ah
.ok:
    mov [si], al
    dec si
    dec di
    loop .d
    ret

; f3_vsrise - wait for vertical sync to begin (out of it, then into it):
; tests/ffprobe/ffp2.asm f2_vsrise
f3_vsrise:
    mov dx, [f3_vrport]
    mov bx, [f3_vrbits]
    mov cx, 0xFFFF
.a:
    in al, dx
    xor al, bh
    test al, bl
    loopnz .a
    mov cx, 0xFFFF
.b:
    in al, dx
    xor al, bh
    test al, bl
    loopz .b
    ret

; f3_line - AX = a screen line -> DI = its first byte. Keeps the rest
f3_line:
    push ax
    push bx
    push dx
    cmp byte [f3_kind], F3_K_VGA
    jne .nv
    mov bx, 80
    mul bx
    jmp short .r
.nv:
    cmp byte [f3_kind], F3_K_CGA
    jne .herc
    mov bx, ax
    shr ax, 1
    mov dx, 80
    mul dx
    test bl, 1
    jz .r
    add ax, 0x2000
    jmp short .r
.herc:
    mov bx, ax
    shr ax, 1
    shr ax, 1
    mov dx, 90
    mul dx
    and bx, 3
    mov cl, 13
    shl bx, cl
    add ax, bx
.r:
    mov di, ax
    pop dx
    pop bx
    pop ax
    ret

; f3_lines - f3_ladr: the screen address of each of the display's lines
f3_lines:
    mov bx, f3_ladr
    mov ax, [f3_y0]
    mov cx, 72
.l:
    push cx
    call f3_line
    pop cx
    add di, [f3_xb]
    mov [bx], di
    inc bx
    inc bx
    inc ax
    loop .l
    ret

; f3_bezel - a plain frame two lines and one byte outside the display
f3_bezel:
    push es
    mov es, [f3_info + FSI_SEG]
    mov ax, [f3_lpr]
    mov cl, 24
    mul cl
    add ax, 4
    mov dx, ax                      ; DX = the lines
    mov bx, [f3_y0]
    dec bx
    dec bx
.l:
    mov ax, bx
    call f3_line
    add di, [f3_xb]
    dec di
    mov cx, 34
    mov al, [f3_fill]
    rep stosb
    inc bx
    dec dx
    jnz .l
    pop es
    ret

; f3_inside - the display's own lines black, on the screen and in the image
f3_inside:
    push es
    mov es, [f3_info + FSI_SEG]
    mov ax, [f3_lpr]
    mov cl, 24
    mul cl
    mov dx, ax
    mov bx, f3_ladr
    xor ax, ax
.l:
    mov di, [bx]
    mov cx, 16
    rep stosw
    inc bx
    inc bx
    dec dx
    jnz .l
    push ds
    pop es
    mov di, f3_img
    mov cx, 72 * F3_IMGB / 2
    rep stosw
    pop es
    ret

; f3_mode200 - FSXM_MODEX made 320x200 (tests/ffprobe/ffp1.asm fp_mode200,
; which is apps/video/video.asm vp_scrset with vp_vt200m)
f3_mode200:
    mov dx, 0x3D4
    mov al, 0x11                    ; CR0-7 unprotected (CR11 bit 7)
    out dx, al
    inc dx
    in al, dx
    and al, 0x7F
    out dx, al
    dec dx
    mov ax, 0x2813                  ; the Offset: 40 words, 80 bytes a row
    out dx, ax
    mov dx, 0x3C4                   ; the sync polarities, under a
    mov ax, 0x0100                  ; synchronous reset of the sequencer
    out dx, ax
    mov dx, 0x3C2
    mov al, 0x63
    out dx, al
    mov dx, 0x3C4
    mov ax, 0x0300
    out dx, ax
    mov dx, 0x3D4
    mov si, f3_vt200
.vt:
    lodsw                           ; AL = the register, AH = its value
    or al, al
    jz .r
    out dx, ax
    jmp short .vt
.r:
    ret

; f3_dac - the display's sixteen shades, DAC 80-95 (docs/plans/
; floppy-flipper/ehart.py LED_PAL), and the bezel's colour, 96
f3_dac:
    mov dx, 0x3C8
    mov al, 80
    out dx, al
    inc dx
    mov si, f3_ledpal
    mov cx, 17 * 3
.l:
    lodsb
    out dx, al
    loop .l
    ret

; --- data ---------------------------------------------------------------------
f3_vt200:   db 0x06, 0xBF, 0x07, 0x1F, 0x10, 0x9C, 0x12, 0x8F
            db 0x15, 0x96, 0x16, 0xB9, 0x11, 0x8E, 0, 0
f3_ledpal:  db  4,  1,  0, 10,  3,  0, 14,  5,  0, 18,  7,  0
            db 22, 10,  1, 26, 12,  1, 30, 15,  1, 34, 18,  2
            db 38, 21,  3, 41, 24,  4, 45, 27,  4, 49, 30,  5
            db 52, 33,  7, 56, 37,  8, 59, 40,  9, 63, 43, 11
            db 20, 22, 30
f3_n_blob:  db 'FFCLIPS.BIN', 0
f3_msg1:    db 'FLOPPY P6!', 0
f3_msg2:    db 'BALL 1 X2', 0
f3_digits:  db '0000000000', 0
f3_step:    db '0000001370'
f3_rowpat:  times 16 db 0x1B        ; off, dim, mid, bright, sixteen times

; what the host reads and writes (in the image, so the map names them)
            align 2, db 0
f3_frames:  dw 0                    ; game frames shown
f3_new:     dw 0                    ; clip frames decoded since f3_chk
f3_budget:  dw FD_ALL               ; fd_write's budget a frame
f3_bdec:    dw FD_ALL               ; ...a frame in which a clip frame decoded
f3_extra:   dw 0                    ; more retraces a frame (the frame check)
f3_blob:    dw 0                    ; the blob's claim
f3_ndec:    dw 0                    ; clip frames decoded, this clip
f3_lagn:    dw 0                    ; ...of them, judged
f3_lagsum:  dw 0                    ; rows that were still waiting, summed
f3_lag0:    dw 0                    ; frames that found none waiting
f3_lagmax:  db 0                    ; the most rows waiting
f3_ndb:     db 0
f3_dec:     db 0
            db 0
f3_cmd:     db 0                    ; a key, from the host
f3_dmode:   db 0                    ; FDM_*
f3_via:     db 0                    ; 0 direct, 1 the RAM image and the
                                    ; copy, 2 the image alone (nothing shown)
f3_score:   db 0                    ; the score is counting
f3_pflags:  db 0                    ; FDP_* for the next clip
f3_xl:      db 0                    ; 1: the row hook writes by fd_xline
f3_kind:    db 0
f3_res:     db '?'                  ; K ran, N no mode, M mode refused, F file

f3_tpl:
    dw 120, 90, F3_CONT_W + 2, F3_CONT_H + TITLE_H + 2
    dw f3_ttl, f3_cls
    OS88_CLASS f3_cls, 0, PAINT, f3_paint, ONKEY, f3_onkey
f3_ttl:     db 'Flipper probe 3', 0
f3_legend:  dw f3_l1, f3_l2, 0
f3_l1:      db 'Enter: the LED display. Esc ends.', 0
f3_l2:      db '1-9 clip  T text  E lines  R repaint', 0

    align 2, db 0
    OS88_BSS 40 + FSI_SIZE + 10 + 144 + 72 * F3_IMGB + FD_BSS
    OS88_IMAGE_END
f3_caps     equ os88_image_end      ; word: OSAPI_FSX_CAPS's mask
f3_wx       equ f3_caps + 2
f3_wy       equ f3_wx + 2
f3_vrport   equ f3_wy + 2
f3_vrbits   equ f3_vrport + 2
f3_y0       equ f3_vrbits + 2       ; word: the display's first screen line
f3_xb       equ f3_y0 + 2           ; word: its first byte in a line
f3_lpr      equ f3_xb + 2           ; word: screen lines a dot row
f3_fill     equ f3_lpr + 2          ; word: the bezel's byte
f3_fsxm     equ f3_fill + 2         ; byte
f3_info     equ f3_fsxm + 2         ; FSI_SIZE
f3_shadow   equ f3_info + FSI_SIZE  ; 10: the score as last drawn
f3_ladr     equ f3_shadow + 10      ; 72 words: the display's lines on screen
f3_img      equ f3_ladr + 144       ; the RAM image: 72 lines of 32
f3_fdbss    equ f3_img + 72 * F3_IMGB
