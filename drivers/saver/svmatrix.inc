; =============================================================================
; svmatrix.inc - MODE 8: digital rain (SPEC.md 79.5.14)
;
; Columns of glyphs falling down a black screen in green, each led by a bright
; head and trailing a tail that is eaten from the top. A column's stream has
; its own speed - a cell every one, two or three frames - and its own length,
; and the glyphs along a trail flicker as random ones are redrawn.
;
; --- THE GRID IS 8 x 8 and every change is ONE CELL -------------------------
; A step changes three cells of its column and nothing else: the new head,
; the old head (which becomes trail), and the cell the tail leaves. A cell is
; a glyph of the overlay's own and goes down as an 8 x 8 OSAPI_GFX_BLIT1 -
; opaque, so a glyph drawn over a glyph IS the erase, and an erase is the
; blank glyph. Nothing is drawn that did not change.
;
;   * ON 1bpp the head is an INVERTED cell, and the old head and the new one
;     are adjacent in one column - so they are composed into ONE 8 x 16 band
;     and put down together. A step is two arrivals: that band and the tail.
;   * IN COLOUR a band has one ink (SPEC.md 5.4.2.2), and the head is white
;     while the trail is green, so they are separate: the head, the old head,
;     the cell three below the tail that turns dark green, and the tail. Four.
;
; --- THE FRAME HAS A BUDGET, and it is counted in STEPS ---------------------
; Every stream that is due gets one step a frame until the budget is spent,
; and a stream past the budget simply steps next frame. So a frame's cost is
; BOUNDED by construction - sv_mx_bud's steps and sv_mx_mn flickers, whatever
; the streams happen to do - and the start column rotates each frame so no
; part of the screen is the one that always waits. The number of streams
; alive at once is held to what the budget can move at full speed, so on a
; screen that keeps up nothing waits at all.
;
; The budget is the 8088's on an 8088 and twice it on anything faster
; (OSAPI_CPU_INFO), and the colour one is the smaller because a colour step
; is four arrivals to the 1bpp step's two.
; =============================================================================

SV_MXCOL    equ 128             ; columns at most: VESA's 1024 / 8
SV_MXNG     equ 32              ; glyphs (sv_mx_font); glyph SV_MXNG is blank
SV_MXGH     equ 7               ; a glyph's rows: the lit ones (sv_mx_font)
SV_MXFADE   equ 3               ; colour: the cell this far below the tail is
                                ; where the trail turns dark green

; -----------------------------------------------------------------------------
; sv_matrix_init - every column idle, waiting a random time to start
; in:  the gfx lock is HELD and the screen has just been cleared
;
; THE WAITS ARE SPREAD over a screen's height of frames, so the rain begins
; from the top in a ragged line rather than as one row arriving together.
; -----------------------------------------------------------------------------
sv_matrix_init:
    call OSAPI_RAND             ; the overlay's own generator, seeded from the
    mov [sv_lseed], ax          ; kernel's (sv_lrn)
    mov ax, [sv_h]              ; (the columns stop at Hercules' reserved
    mov cl, 3                   ; strip, SPEC.md 79.5.10: [sv_ncol])
    shr ax, cl
    mov [sv_mx_nr], al

    mov di, sv_mx_ink           ; the three inks as COLOURS, once: a cell
    mov al, SV_MAIN             ; reads its pen as is (sv_ink is a call and
.ink:                           ; a table walk, and a frame has dozens)
    push ax
    call sv_ink
    mov [di], al
    inc di
    pop ax
    inc ax
    cmp al, SV_HOT
    jbe .ink

    mov bx, sv_mx_bud           ; the budget: 1bpp or colour, then the CPU
    cmp byte [sv_monoff], 0
    jne .mono
    inc bx
    inc bx
.mono:
    mov cl, SV_MXMUT            ; ...and the flicker, likewise doubled
    call OSAPI_CPU_INFO
    cmp al, CPU_8086
    je .xt
    inc bx
    shl cl, 1
.xt:
    mov [sv_mx_mn], cl
    mov al, [bx]
    mov [sv_mx_b], al
    add al, al                  ; streams alive at once: what the budget moves
    cmp al, [sv_ncol]          ; at a step every 2 frames, the mean period
    jbe .max
    mov al, [sv_ncol]
.max:
    mov [sv_mx_max], al
    mov di, sv_mx_act           ; no stream yet, the walk starting at column
    mov cx, sv_mx_on + SV_MXCOL - sv_mx_act ; 0, and every column idle
    mov al, 0                   ; (ES is ours: sv_pick)
    cld
    rep stosb

    xor bx, bx
.col:
    mov cl, [sv_mx_nr]
    mov ch, 0
    call sv_lrndn
    inc ax
    mov [bx + sv_mx_ph], al
    inc bx
    cmp bl, [sv_ncol]
    jb .col
    ret

; -----------------------------------------------------------------------------
; sv_lrn   - AX = the next word of the overlay's own LCG
; sv_lrndn - CX = a bound -> AX = 0..CX-1, off the HIGH bits (sv_rndn's rule)
; clobbers: DX (and AX)
;
; OSAPI_RAND is the same generator behind a far call, and a far call is
; ~47us on the 4.77MHz 8088 (PERFORMANCE.md) - which a frame that wants a
; few dozen numbers pays in milliseconds. This one is seeded from it.
; -----------------------------------------------------------------------------
sv_lrn:
    mov ax, 25173
    mul word [sv_lseed]
    add ax, 13849
    mov [sv_lseed], ax
    ret

sv_lrndn:
    call sv_lrn
    mul cx
    xchg ax, dx
    ret

; --- sv_mx_rg - AL = a random glyph, off the top five bits; clobbers AH, CL,
; DX
sv_mx_rg:
    call sv_lrn
    mov al, ah
    mov cl, 3
    shr al, cl
    ret

; -----------------------------------------------------------------------------
; sv_matrix_step - one frame
; in:  the gfx lock is HELD
;
; THE WALK OVER THE COLUMNS IS ONE `dec` A COLUMN: [sv_mx_ph] counts down the
; frames to whatever a column does next - start, for an idle one, or step -
; and only a column that reaches zero is called. The rotating start is two
; straight runs, so nothing in the loop tests for the wrap.
; -----------------------------------------------------------------------------
sv_matrix_step:
    mov al, [sv_mx_b]
    mov [sv_mx_bl], al
    mov al, [sv_mx_c0]
    cbw
    mov cl, [sv_ncol]
    mov ch, 0
    sub cx, ax
    mov si, sv_mx_ph
    add si, ax
    call .run                   ; c0 .. nc - 1
    mov cl, [sv_mx_c0]
    mov ch, 0
    mov si, sv_mx_ph
    call .run                   ; 0 .. c0 - 1

    mov al, [sv_mx_c0]          ; the next frame starts somewhere else, so a
    add al, 7                   ; frame over budget does not always starve the
    cmp al, [sv_ncol]          ; same columns
    jb .c0
    sub al, [sv_ncol]
.c0:
    mov [sv_mx_c0], al

    ; --- THE FLICKER: a few random cells along the trails take new glyphs
    mov cl, [sv_mx_mn]
    mov ch, 0
.mut:
    push cx
    mov cl, [sv_ncol]
    mov ch, 0
    call sv_lrndn
    xchg ax, bx
    cmp byte [bx + sv_mx_on], 0
    je .mnext
    mov cl, [bx + sv_mx_tl]     ; a row strictly inside the trail: hd - 1
    mov ch, 0                   ; back to hd - tl + 1
    dec cx
    jz .mnext
    call sv_lrndn
    mov dl, [bx + sv_mx_hd]
    dec dl
    sub dl, al                  ; DL = the row
    mov dh, [sv_mx_ink]         ; trail green...
    mov al, [bx + sv_mx_hd]     ; ...or, in colour, dark if it is at or above
    sub al, [bx + sv_mx_tl]     ; the fade
    add al, SV_MXFADE
    cmp dl, al
    jg .mink
    mov dh, [sv_mx_ink + 1]
.mink:
    push dx
    call sv_mx_rg
    pop dx
    xchg al, dl                 ; AL = the row, DL = the glyph, DH the colour
    call sv_mx_cell
.mnext:
    pop cx
    loop .mut
    ret

.run:
    jcxz .rr
.l:
    dec byte [si]
    jz .due
.n:
    inc si
    loop .l
.rr:
    ret
.due:
    push cx
    push si
    lea bx, [si - sv_mx_ph]
    call sv_mx_col
    pop si
    pop cx
    jmp short .n

; -----------------------------------------------------------------------------
; sv_mx_col - column BX is DUE ([sv_mx_ph] has reached 0): start, or step
; clobbers: AX, BX, CX, DX, SI, DI, BP
; -----------------------------------------------------------------------------
sv_mx_col:
    cmp byte [bx + sv_mx_on], 0
    jne .step
    mov al, [sv_mx_act]         ; --- idle and due: start, unless the sky is
    cmp al, [sv_mx_max]         ; full - then ask again next frame
    jb .start
.again:
    inc byte [bx + sv_mx_ph]
    ret
.start:
    inc byte [sv_mx_act]
    mov byte [bx + sv_mx_on], 1
    mov byte [bx + sv_mx_hd], 0FFh  ; the first step puts the head on row 0
    mov al, [sv_mx_nr]          ; a trail of 4 cells to 4 + 3/4 of the screen
    mov ah, 3
    mul ah
    shr ax, 1
    shr ax, 1
    xchg ax, cx
    mov al, 123                 ; ...but a head row is a SIGNED byte and runs
    sub al, [sv_mx_nr]          ; to nr + tl - 1: VESA's 96 rows get trails
    cmp cl, al                  ; of at most 27 + 4
    jbe .tl
    mov cl, al
.tl:
    call sv_lrndn
    add al, 4
    mov [bx + sv_mx_tl], al
    call sv_lrn                 ; a speed: a cell every 1, 2, 2 or 3 frames,
    mov al, ah                  ; off the TOP two bits
    mov cl, 6
    shr al, cl
    cbw
    xchg ax, si
    mov al, [si + sv_mx_per]
    mov [bx + sv_mx_p], al
.step:
    cmp byte [sv_mx_bl], 0      ; over budget: step next frame instead
    je .again
    dec byte [sv_mx_bl]
    mov al, [bx + sv_mx_p]
    mov [bx + sv_mx_ph], al

    ; --- THE STEP. The head moves down a row and takes a new glyph; the old
    ; head keeps the one it had and becomes trail
    inc byte [bx + sv_mx_hd]
    mov al, [bx + sv_mx_g]
    mov [sv_mx_go], al
    call sv_mx_rg
    mov [bx + sv_mx_g], al

    cmp byte [sv_monoff], 0
    jne .pair
    mov al, [bx + sv_mx_hd]     ; --- COLOUR: four cells, four inks
    mov dl, [bx + sv_mx_g]
    mov dh, [sv_mx_ink + 2]
    call sv_mx_cell             ; the head, white
    mov al, [bx + sv_mx_hd]
    dec ax
    mov dl, [sv_mx_go]
    mov dh, [sv_mx_ink]
    call sv_mx_cell             ; the old head, green
    call sv_mx_rg
    xchg ax, dx
    mov al, [bx + sv_mx_hd]
    sub al, [bx + sv_mx_tl]
    add al, SV_MXFADE
    mov dh, [sv_mx_ink + 1]
    call sv_mx_cell             ; where the trail turns dark
    jmp short .tail

.pair:
    ; --- 1bpp: the old head and the new one, INVERTED, as one 8 x 16 band
    mov al, [bx + sv_mx_hd]
    dec ax                      ; AL = the old head's row, the band's top
    cmp al, [sv_mx_nr]
    jge .tail                   ; (signed: -1 is the first step, half above)
    push bx
    push ax                     ; the band's row
    mov al, [sv_mx_go]          ; (ES is ours: sv_do_frame)
    call sv_mx_gp
    mov di, sv_mx_bnd
    cld
    movsw                       ; the old head's seven rows...
    movsw
    movsw
    movsb
    mov al, 0                   ; ...its blank 8th...
    stosb
    mov al, [bx + sv_mx_g]
    call sv_mx_gp
    mov cx, SV_MXGH
.inv:
    lodsb                       ; ...the new one's seven, inverted...
    not al
    stosb
    loop .inv
    mov al, 0FFh                ; ...and its 8th, lit
    stosb
    mov dx, 16                  ; both cells, unless the head has run off
    mov al, [bx + sv_mx_hd]     ; the bottom
    cmp al, [sv_mx_nr]
    jl .both
    mov dl, 8
.both:
    pop ax                      ; AL = the row, signed...
    mov cl, 3
    cbw
    shl ax, cl                  ; ...and the band's y
    shl bx, cl                  ; BX = the column's x (BX is the column, < 128)
    xchg ax, bx
    mov si, sv_mx_bnd
    call sv_bnd_put1
    pop bx

.tail:
    ; --- THE TAIL: the cell it leaves goes blank
    mov al, [bx + sv_mx_hd]
    sub al, [bx + sv_mx_tl]
    push ax
    mov dl, SV_MXNG
    call sv_mx_cell
    pop ax
    inc ax                      ; ...and when that was the bottom row, the
    cmp al, [sv_mx_nr]          ; stream is over: it waits a while and comes
    jl .r                       ; back as a new one
    mov byte [bx + sv_mx_on], 0
    dec byte [sv_mx_act]
    mov cl, [sv_mx_nr]
    mov ch, 0
    call sv_lrndn
    inc ax
    mov [bx + sv_mx_ph], al
.r:
    ret

; -----------------------------------------------------------------------------
; sv_mx_cell - glyph DL in COLOUR DH at row AL (SIGNED) of column BX. A row
; off the grid draws nothing.
; out: BX kept; clobbers AX, CX, DX, SI
; -----------------------------------------------------------------------------
sv_mx_cell:
    cmp al, [sv_mx_nr]          ; UNSIGNED: a negative row is past 127, and
    jae .r                      ; nr is at most 96 (VESA's 768 / 8)
    push bx
    mov [sv_bink], dh
    mov cl, 3
    cbw                         ; (AL is 0..95)
    shl ax, cl
    shl bx, cl                  ; BX = the column's x (BX is the column, < 128)
    push ax                     ; the y
    mov al, dl
    call sv_mx_gp
    xchg ax, bx                 ; AX = the x...
    pop bx                      ; ...and BX the y
    mov dx, SV_MXGH             ; seven rows: the 8th is black already
    call sv_bnd_put1
    pop bx
.r:
    ret

; --- sv_mx_gp - AL = a glyph -> SI = its seven bytes; clobbers AX
sv_mx_gp:
    mov ah, SV_MXGH
    mul ah
    add ax, sv_mx_font
    xchg ax, si
    ret

; --- how many steps a frame: 1bpp on the 8088 and past it, colour likewise
sv_mx_bud:  db 12, 24, 7, 14
SV_MXMUT    equ 2               ; glyph flickers a frame on the 8088
sv_mx_per:  db 1, 2, 2, 3       ; frames a step, chosen by a stream's two top
                                ; random bits

; --- the glyphs: half-width katakana shapes and mirrored digits, in the
; spirit of the film's and none of them its own - 7 rows lit, the 8th blank
; so a column reads as cells. Then the blank one the tail leaves behind.
;
; ONLY THE SEVEN LIT ROWS SHIP, AND ONLY SEVEN ARE DRAWN (driver size pass
; 3): every glyph's 8th row is blank, so a cell is put down as an 8 x 7 band
; and its 8th row is left as it was - which is black, because the pick
; cleared the screen and the only thing that ever lights a cell's 8th row is
; the 1bpp INVERTED head, whose old-head redraw (the pair band, composed
; with its 8th rows below) puts it back on the very next step. So every
; pixel is the one the 8 x 8 cells drew, 33 bytes lighter and a row an
; arrival cheaper.
sv_mx_font:
    db 07Eh, 002h, 014h, 018h, 010h, 020h, 040h
    db 004h, 008h, 018h, 028h, 008h, 008h, 008h
    db 010h, 07Eh, 042h, 002h, 004h, 008h, 030h
    db 000h, 07Ch, 010h, 010h, 010h, 07Eh, 000h
    db 008h, 07Eh, 018h, 028h, 048h, 008h, 018h
    db 010h, 07Ch, 014h, 014h, 024h, 044h, 098h
    db 010h, 07Ch, 010h, 07Eh, 010h, 010h, 010h
    db 020h, 03Ch, 044h, 088h, 010h, 020h, 040h
    db 040h, 07Ch, 088h, 008h, 008h, 010h, 020h
    db 000h, 07Ch, 004h, 004h, 004h, 07Ch, 000h
    db 028h, 0FCh, 028h, 028h, 008h, 010h, 020h
    db 040h, 022h, 042h, 024h, 004h, 018h, 060h
    db 000h, 07Ch, 004h, 008h, 018h, 024h, 042h
    db 020h, 020h, 07Eh, 024h, 028h, 020h, 01Eh
    db 000h, 044h, 024h, 004h, 008h, 010h, 060h
    db 020h, 03Ch, 044h, 0A8h, 010h, 020h, 040h
    db 004h, 078h, 010h, 07Eh, 010h, 020h, 040h
    db 000h, 0A4h, 0A4h, 004h, 008h, 010h, 060h
    db 078h, 000h, 0FCh, 010h, 010h, 020h, 040h
    db 020h, 020h, 030h, 028h, 020h, 020h, 020h
    db 010h, 010h, 07Eh, 010h, 010h, 020h, 040h
    db 000h, 03Ch, 000h, 000h, 000h, 07Eh, 000h
    db 000h, 07Ch, 004h, 028h, 010h, 028h, 044h
    db 010h, 07Ch, 008h, 010h, 038h, 054h, 010h
    db 038h, 044h, 04Ch, 054h, 064h, 044h, 038h
    db 010h, 018h, 014h, 010h, 010h, 010h, 07Ch
    db 038h, 044h, 040h, 038h, 004h, 004h, 07Ch
    db 03Ch, 040h, 040h, 038h, 040h, 040h, 03Ch
    db 07Ch, 004h, 078h, 040h, 040h, 044h, 038h
    db 07Ch, 040h, 020h, 010h, 010h, 010h, 010h
    db 038h, 044h, 044h, 038h, 044h, 044h, 038h
    db 07Ch, 004h, 008h, 010h, 020h, 040h, 07Ch
    db 0, 0, 0, 0, 0, 0, 0

; The mode's state, emitted into saver.asm's mode union. sv_matrix_init
; writes every global and every column's sv_mx_on and sv_mx_ph, and a
; column's start writes the rest before a step reads it.
%if $ - sv_mx_font != (SV_MXNG + 1) * SV_MXGH
 %error "svmatrix.inc: sv_mx_font is SV_MXNG glyphs and the blank, seven rows each"
%endif

%macro SV_MATRIX_STATE 0
sv_mx_nr:   resb 1              ; rows on this screen (columns: sv_ncol)
sv_mx_b:    resb 1              ; steps a frame
sv_mx_bl:   resb 1              ; ...left this frame
sv_mx_mn:   resb 1              ; glyph flickers a frame
sv_mx_max:  resb 1              ; streams alive at once, at most
sv_mx_go:   resb 1              ; the old head's glyph, in a step
sv_mx_ink:  resb 3              ; the trail, the fade and the head, as colours
sv_mx_act:  resb 1              ; streams alive now...
sv_mx_c0:   resb 1              ; the column a frame starts at...
sv_mx_on:   resb SV_MXCOL       ; per column: a stream is running - and these
                                ; three are ONE run that sv_matrix_init zeroes
sv_mx_hd:   resb SV_MXCOL       ; ...its head's row, signed
sv_mx_tl:   resb SV_MXCOL       ; ...its length in cells
sv_mx_p:    resb SV_MXCOL       ; ...frames a step
sv_mx_ph:   resb SV_MXCOL       ; ...frames to the next step, or the wait
sv_mx_g:    resb SV_MXCOL       ; ...the glyph its head is showing
sv_mx_bnd:  resb 16             ; the 1bpp head pair
%endmacro
