; =============================================================================
; os8088 - apps/flipper/ffhelp.inc - THE HELP PAGES (FLIPPER-SPEC 66), the
; part a video module draws: one verb, FFV_HELP. Source, included by ffvga.asm
; and ff6845.inc. The chunk's bytes are docs/plans/floppy-flipper/sim/HELP.md's
; and sim/ffhelp.py is the reference it is held to (tests/flipper/ffe11.py).
;
; The spine runs help in a loop of its own and calls nothing else meanwhile,
; so a page may overwrite whatever this module can put back. What it works in:
;   the ROOM   the cover's fine map ([ffv_cov], FFCOV_HROOM bytes), made again
;              as help shuts: the chunk from its first byte, and at its end
;              the notes below and the kernel's glyphs, 32 to 126
;   the VGA    lines 619 to 818, its memory's last (HP_PAGE), kept whole in the claim
;              the spine hands over
;   the ring   (CGA, Hercules) the glass, which FFV_SHOW writes again
;
; A UNIT is a byte of a line on the ring cards and an address on the VGA: four
; world pixels on every card, 80 to a line. So one walk of the items serves
; all three, and what differs is where a line is (fhp_at, HP_NEXT), how a
; rectangle of the table is fetched (fhp_pict) and a character's pixels.
;
; Bytes off a disk: an item with a place outside the screen writes elsewhere
; in the card's own memory and nowhere else, which shutting puts back or
; draws over; nothing here writes RAM at a place the chunk names.
;
; NEW: no ancestor but HELP.md. The VGA's copy is ffv_lcopy, the lamps are
; ffv_posereq's and ffv_fresh's own.
; =============================================================================
%ifdef FD_VGA
 %define HP_VGA
%endif
%ifdef HP_VGA                   ; a card a table's looks are something on
 %define FV_LOOKS 1
%elif FV_KIND = FFK_CGA
 %define FV_LOOKS 1
%else
 %define FV_LOOKS 0
%endif

; --- the room's end: the glyphs, and what help keeps while it is open --------
FHP_GLY     equ ffv_cov + FFCOV_HROOM - FFH_GLYB
%ifdef HP_VGA
HP_NSPR     equ FFJ_MAXSPR      ; the sprites this card's module has room for
%else
HP_NSPR     equ FFJ_MAXSPR2
%endif
FHP_SAV     equ FHP_GLY - HP_NSPR ; the poses the engine last asked for
FHP_PX      equ FHP_SAV - 2     ; the last picture: its first unit less its x...
FHP_PY      equ FHP_SAV - 4     ; ...its first line less its y, card lines
FHP_ROLE    equ FHP_SAV - 6     ; TEXT: the colour (0..3; 4 the chip)
FHP_COL     equ FHP_SAV - 8     ; ...the item's column, and the row
FHP_KEEP    equ FHP_SAV - 10    ; the VGA's claim
FHP_NUM     equ FHP_SAV - 16    ; 'PP/NN', 0
FHP_LIT     equ FHP_SAV - 18    ; the page's lamp list (0: the poses kept)
FHP_BY0     equ FHP_SAV - 20    ; a box: its first line, the one past its last
FHP_BY1     equ FHP_SAV - 22
FHP_BX0     equ FHP_SAV - 24    ; ...its first unit, and its units
FHP_BW      equ FHP_SAV - 26
FHP_VCOL    equ FHP_SAV - 30    ; the VGA's: the four roles' DAC entries
FHP_WAS     equ FHP_SAV - 32    ; the look the game is in, and whether its runs
                                ; stood (FFPL_LOOK, FFPL_HOLD)
FHP_PAGE    equ FHP_SAV - 34    ; the page
FHP_PL      equ FHP_SAV - 34 - FFPL_SIZE ; the VGA's: what is asked of its palette
%if HP_NSPR + 34 + FFPL_SIZE + FFH_GLYB > FFH_TAIL
 %error "ffabi.inc's FFH_TAIL is short of help's notes"
%endif

HP_GROUND   equ 0
HP_TEXT     equ 1
HP_ACCENT   equ 2
HP_MARK     equ 3
HP_CHIP     equ 4
HP_ROWS     equ 24

%ifdef HP_VGA
HP_PAGE     equ 65536 / FFV_STRIDE - 200 ; the screen's first line: as far down as the
                                ; memory goes, for a table of 640 lines to have as many
                                ; of its own as can be for the pictures (116.1)
HP_LINE0    equ HP_PAGE + 4     ; ...and the grid's: 192 centred in 200
HP_CELL     equ 8
HP_DAC      equ 240             ; the four colours, when the chunk brings its own
 %macro HP_NEXT 0               ; DI: the same unit, a line down
    add di, FFV_STRIDE
 %endmacro
 %macro HP_H 0                  ; AX = a world line -> the card's
 %endmacro
%else
HP_LINE0    equ 0
 %macro HP_NEXT 0
    add di, FV_RING
    cmp di, FV_RL * FV_RING
    jb %%n
    sub di, FV_RL * FV_RING - FV_RB
%%n:
 %endmacro
 %if FV_KIND = FFK_CGA
HP_CELL     equ 8
  %macro HP_H 0
  %endmacro
 %else
HP_CELL     equ 13
  %macro HP_H 0                 ; y x 39 / 25, rounded down. Clobbers CX, DX
    mov cx, 39
    mul cx
    mov cx, 25
    div cx
  %endmacro
 %endif
%endif

; -----------------------------------------------------------------------------
; FFV_HELP - AH = FFHV_* (ffabi.inc has each one's arguments)
; -----------------------------------------------------------------------------
ffv_v_help:
    FF_VERB_IN
    cld
    cmp ah, FFHV_PAGE
    jb .open
    je .page
    cmp ah, FFHV_SHUT
    je .shut
    cmp ah, FFHV_TICK
    je .tick
    call fhp_mend               ; FFHV_MEND
    jmp short .ok
.tick:
    call fhp_tick
%ifdef HP_VGA
    mov ax, [ffv_pbk]           ; (a palette by state: its runs are looked at once an
    or ax, ax                   ; image, in the engine's word, and no image comes. What is
    jz .ok                      ; due waits in the queue for the next tick's window)
    inc ax
    jz .ends
    call ffv_pown
    jmp short .ok
.ends:
    call ffv_pruns
%endif
    jmp short .ok
.open:
    cmp byte [ffv_cov], 1       ; (the format; and at least a page)
    stc
    jne .out
    cmp byte [ffv_cov + FFHC_N], 1
    jb .out
    call fhp_open
    mov al, [ffv_cov + FFHC_N]
    jmp short .ok
.page:
..@ffv_t_help0:
    call fhp_page
..@ffv_t_help1:
    jmp short .ok
.shut:
    call fhp_shut
..@ffv_t_help2:
    call fhp_mend
.ok:
    clc
.out:
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; fhp_mend - the cover's fine map made again, as FFV_INIT made it. (A table
; with no cover: [ffv_cvb] is 0, and ffv_covinit has nothing to do.)
; Clobbers everything but DS
; -----------------------------------------------------------------------------
fhp_mend:
    mov al, [ffv_ounder]        ; (the ball on the glass is as it was)
    push ax
%ifdef HP_VGA
    mov es, [ffv_bseg]
%else
    mov es, [ffv_img0]
%endif
    mov bx, [ffv_cvb]
    call ffv_covinit
    pop ax
    mov [ffv_ounder], al
    ret

; -----------------------------------------------------------------------------
; fhp_poses - EVERY LAMP TO WHAT THE PAGE WANTS, and the table's mood lifted:
; [FHP_LIT] = the page's list (a count, then lamp numbers), or 0: each back to
; the pose the engine last asked for ([FHP_SAV]). Clobbers everything but DS
; -----------------------------------------------------------------------------
fhp_poses:
    mov si, [ffv_fj + FFJ_DRV]
    add si, ffv_fj              ; SI = a sprite's driver
    xor bx, bx                  ; BX = the sprite
.s:
    mov dl, [FHP_SAV + bx]      ; DL = its pose, shutting
    mov al, [si + FFJD_KIND]
    cmp al, FFJK_LAMP
    je .lamp
    cmp al, FFJK_MOOD
    jne .n
    cmp word [FHP_LIT], 0
    je .set
    xor dl, dl
    jmp short .set
.lamp:
    mov di, [FHP_LIT]
    or di, di
    jz .set
    xor dl, dl
    mov al, [si + FFJD_A]
    mov cl, [di]
    xor ch, ch
    jcxz .set
.f:
    inc di
    cmp [di], al
    je .lit
    loop .f
    jmp short .set
.lit:
    inc dx
.set:
    push si
    push bx
%ifdef HP_VGA
    mov ax, bx
    xor dh, dh
    call ffv_posereq            ; (nothing, when that is its pose)
%else
    cmp [ffv_poset + bx], dl
    je .same
    mov [ffv_poset + bx], dl
 %if FV_KIND = FFK_CGA
    cmp byte [si + FFJD_KIND], FFJK_MOOD
    jne .box
    mov al, 30h                 ; the mood: the colour select's intensity
    or dl, dl
    jz .in
    mov al, 20h
.in:
    mov dx, 3D9h
    out dx, al
    cmp byte [ffv_ega], 0       ; (an EGA has no such port: its palette)
    je .same
    mov ah, al
    and ah, 10h
    call ffv_epal
    jmp short .same
.box:
 %endif
    call ffv_stales
.same:
%endif
    pop bx
    pop si
.n:
    add si, FFJD_SIZE
    inc bx
    cmp bx, [ffv_nspr]
    jb .s
%ifdef HP_VGA
    mov cx, 8                   ; the palette's windows, until nothing is owed
.p:                             ; (two for the lamps; four more for the mood)
    push cx
    call fhp_tick
    pop cx
    mov al, [ffv_mnext]
    xor al, [ffv_mend]
    or al, [ffv_lln]
    loopnz .p
    ret
%else
    xor ax, ax                  ; into the picture, which the page is copied
    mov dx, 0FFFFh              ; from
    jmp ffv_fresh
%endif

; -----------------------------------------------------------------------------
; fhp_page - page AL onto the screen: ground, its items, the foot line. (The
; screen is cleared and drawn down it in one go; the VGA's first page is
; drawn before it shows.) Clobbers everything but DS
; -----------------------------------------------------------------------------
fhp_page:
    xor ah, ah
    mov si, FHP_NUM             ; 'PP/NN': the page from 1 on the right of its
    push ax                     ; two, the count on the left of its own
    inc ax
    mov bl, 10
    div bl
    or al, al
    jz .p1
    add al, '0' - ' '
.p1:
    add al, ' '
    add ah, '0'
    mov [si], ax
    mov byte [si + 2], '/'
    mov al, [ffv_cov + FFHC_N]
    xor ah, ah
    div bl
    or al, al
    jz .n1
    add ax, '00'
    jmp short .n2
.n1:
    mov al, ah
    mov ah, ' '
    add al, '0'
.n2:
    mov [si + 3], ax
    mov byte [si + 5], 0
    pop bx
    mov [FHP_PAGE], bl
    shl bx, 1
    mov si, [ffv_cov + FFHC_PAGE + bx]
    add si, ffv_cov             ; SI = the page
    mov [FHP_LIT], si
    push si
 %if FV_LOOKS
    cmp byte [ffv_cov + FFHC_OWN], 2
    jne .plain
    call fhp_look               ; (dark, then the page's look, and only then it)
    jmp short .dark
.plain:
 %endif
    call fhp_poses
    call fhp_clear
.dark:
    pop si
    lodsb                       ; (its lamps)
    xor ah, ah
    add si, ax
.item:
    lodsb
    cmp al, FFHI_TEXT
    ja .done                    ; (no item of this build's)
    je .text
    cmp al, FFHI_BOX
    ja .tag
    je .box
    or al, al
    jz .done
    call fhp_pict
    jmp short .item
.box:
    call fhp_box
    jmp short .item
.tag:
    call fhp_tag
    jmp short .item
.text:
    lodsw                       ; column, row
    mov dl, HP_TEXT
    call fhp_text
    jmp short .item
.done:
    mov si, [ffv_cov + FFHC_FOOT]
    add si, ffv_cov
    mov ax, (HP_ROWS - 1) * 256
    mov dl, HP_ACCENT
    call fhp_text
    mov si, FHP_NUM
    mov ax, (HP_ROWS - 1) * 256 + 35
    mov dl, HP_ACCENT
    call fhp_text
%ifdef HP_VGA
fhp_show:                       ; the VGA's: the page's lines on the glass
    mov dx, 3C4h                ; (all four planes, as the game's copies do)
    mov ax, 0F02h
    out dx, ax
    cmp word [ffv_cur], HP_PAGE
    je .r
    push word [ffv_line]        ; ([ffv_line] stays the game's)
    mov word [ffv_line], HP_PAGE
    call ffv_start
    pop word [ffv_line]
.r:
%endif
    ret

%if FV_LOOKS
; -----------------------------------------------------------------------------
; fhp_look - THE PAGE'S LOOK (FLIPPER-SPEC 66.8): the screen all ground first, so
; that no picture is ever seen in another's colours, then the look, whole.
; Clobbers everything but DS
; -----------------------------------------------------------------------------
fhp_look:
    mov al, [FHP_PAGE]
    mov ah, FFHL_SIZE
    mul ah
    mov si, ax
    add si, [ffv_cov + FFHC_LOOKS]
    add si, ffv_cov
    lodsb
    push ax
 %ifdef HP_VGA
    lodsw
    mov [FHP_VCOL], ax
    lodsw
    mov [FHP_VCOL + 2], ax
    call fhp_clear
    call fhp_blank              ; (the first page's view comes with it)
    call fhp_show
    pop ax
    ; falls into fhp_colour

; fhp_colour - AL = a look: every colour of it on the card, some seven refreshes,
; and the runs as they stand
fhp_colour:
    cmp word [ffv_zbk], 0       ; A TABLE WITH TWO ENDS (111): the high four bits are one,
    jne .ends                   ; whose bank goes in, in two windows
    jmp fhp_looks
.ends:
    mov cl, 4
    shr al, cl
    call ffv_zend
    mov word [ffv_zw + FFPL_WAKE], 0FFFFh ; (and all of that end that turns, turns: the engine
    call ffv_zwake              ; says what does again in its next image)
    mov cx, 8                   ; (bounded)
.z:
    push cx
    call fhp_tick
    pop cx
    cmp byte [ffv_zleft], 0
    loopne .z
    ret

    FFV_STATE
fhp_looks:
    mov ah, 1
    mov [FHP_PL + FFPL_LOOK], ax
  %if FFPL_HOLD != FFPL_LOOK + 1
   %error "fhp_colour writes the look and the hold together"
  %endif
    mov cx, 40                  ; (bounded: a queue is 64 long at most)
.p:
    push cx
    push ds
    pop es
    mov si, FHP_PL
    call ffv_pset
    call fhp_tick
    pop cx
    mov ax, [ffv_pmh]
    xor ax, [ffv_pmt]
    mov bx, [ffv_pwh]
    xor bx, [ffv_pwt]
    or ax, bx
    or ax, [ffv_pbo]
    loopnz .p
    ret
    FFV_STAY
 %else
    call fhp_clear
    pop ax
    ; falls into fhp_colour

; fhp_colour - AL = a look: its two registers, now, and the accent it has: its
; colour 1 - or white where that is every other dot of 640
fhp_colour:
    and al, 0Fh                 ; (the high four bits are the VGA's: 116.1)
    call ffv_setof
    push ax
    call fhp_blank
    pop ax
    mov dx, 3D8h
    out dx, al
    inc dx
    xchg al, ah
    out dx, al
    mov bx, 5555h
    test ah, 10h
    jz .c
    mov bx, 0FFFFh
.c:
    mov [fhp_ink + 2 * HP_ACCENT], bx
    ret

; ffv_setof - AL = a look -> AX = its two registers. Clobbers BX
ffv_setof:
    mov bx, [ffv_fj + FFJ_FLS]
    mov bx, [ffv_fj + bx + FFBK_PAL]
    xor ah, ah
    shl ax, 1
    add bx, ax
    mov ax, [ffv_fj + bx]
    ret
 %endif
%endif

; -----------------------------------------------------------------------------
; fhp_text - characters from SI to a 0, from cell AL, AH (column, row), in
; the colour DL. SI is left past the 0. A line's place is worked out once and
; a character is two units on. Clobbers AX, BX, CX, DX, DI, BP, ES
; -----------------------------------------------------------------------------
fhp_text:
    mov [FHP_COL], ax
    mov [FHP_ROLE], dl
.line:
    mov al, [FHP_COL + 1]
    call fhp_row
    mov bl, [FHP_COL]
    xor bh, bh
    shl bx, 1
    call fhp_at
.c:
    lodsb
    cmp al, ' '
    je .sp                      ; (a space draws nothing)
    ja .ch
    or al, al
    jz .r
    cmp al, 10
    je .nl
    mov [FHP_ROLE], al          ; 1 to 4: from here
    jmp short .c
.nl:
    inc byte [FHP_COL + 1]
    jmp short .line
.ch:
    mov dl, [FHP_ROLE]
    call fhp_char
.sp:
    inc di
    inc di
    jmp short .c
.r:
    ret

; fhp_row - AL = a row of cells: AX = its first line. Clobbers nothing else
fhp_row:
    mov ah, HP_CELL
    mul ah
%if HP_LINE0
    add ax, HP_LINE0
%endif
    ret

; fhp_at - AX = a line of the screen, BX = a unit: ES:DI = it. Clobbers AX,
; BX, CX, DX
fhp_at:
    mov es, [ffv_vseg]
%ifdef HP_VGA
    push bx
    call ffv_mul80
    pop bx
    add ax, bx
%else
    push ax
    shr ax, 1
 %if FV_LSH = 2
    shr ax, 1
 %endif
    mov cx, FV_RB
    mul cx
    add bx, ax
 %if FV_LEFT
    add bx, FV_LEFT
 %endif
    pop ax
    and al, FV_RL - 1
    mov cl, 5
    shl al, cl                  ; (the bank: 2000h a line)
    mov ah, al
    xor al, al
    add ax, bx
%endif
    mov di, ax
    ret

; fhp_box's and fhp_tag's place: AX = a world line, BX = a unit of the table:
; -> AX = the screen's line, BX = its unit, off the last picture. Clobbers CX,
; DX
fhp_on:
    HP_H
    add ax, [FHP_PY]
    add bx, [FHP_PX]
    ret

; -----------------------------------------------------------------------------
; fhp_tag - SI = byte x / 8, word y, byte character: a chip there
; -----------------------------------------------------------------------------
fhp_tag:
    lodsb
    xor ah, ah
    shl ax, 1
    mov bx, ax
    lodsw
    call fhp_on
    call fhp_at
    lodsb
    mov dl, HP_CHIP
    ; falls into fhp_char

; -----------------------------------------------------------------------------
; fhp_char - character AL at ES:DI, colour DL (HP_CHIP: ground on the mark's).
; Plain, it is laid on ground that is clear (the VGA's writes its set pixels
; and no others); a chip covers its cell. Keeps SI, DI. Clobbers the rest
; -----------------------------------------------------------------------------
fhp_char:
    push si
    push di
    mov si, FHP_GLY - 8 * 32    ; 32 to 126 the kernel's; 80h up the table's
    or al, al
    jns .k
    and al, 7Fh
    mov si, [ffv_cov + FFHC_N]
    and si, 00FFh
    shl si, 1
    add si, ffv_cov + FFHC_PAGE
.k:
    mov ah, 8
    mul ah
    add si, ax
    mov ch, 8
%ifdef HP_VGA
    cmp dl, HP_CHIP
    mov cl, dl
    mov dx, 3C4h                ; (the sequencer's index stays on the mask)
    mov ax, 0F02h
    out dx, ax
    jne .plain
    push di
    mov al, [FHP_VCOL + HP_MARK]
    mov ah, al
 %rep 8
    mov [es:di], ax
    add di, FFV_STRIDE
 %endrep
    pop di
    xor cl, cl
.plain:
    mov bl, cl                  ; CL = the colour
    xor bh, bh
    mov cl, [FHP_VCOL + bx]
    inc dx
    mov bx, fhp_nib             ; a nibble's four pixels as planes
.row:
    lodsb
    mov ah, al
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    xlatb
    out dx, al
    mov [es:di], cl
    mov al, ah
    and al, 0Fh
    xlatb
    out dx, al
    mov [es:di + 1], cl
    add di, FFV_STRIDE
    dec ch
    jnz .row
%else
    xor dh, dh                  ; BP = the colour, DX = what turns it over
    mov bx, dx
    xor dx, dx
    cmp bl, HP_CHIP
    jne .c
    dec dx
.c:
    shl bx, 1
    mov bp, [fhp_ink + bx]
    mov bx, fhp_nib             ; a nibble's four pixels, two bits each
.row:
    lodsb
    mov ah, al
    and al, 0Fh
    xlatb
    xchg al, ah
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    xlatb
    and ax, bp
    xor ax, dx
    mov [es:di], ax
    HP_NEXT
 %if FV_KIND = FFK_HERC         ; (its rows 0, 2, 4, 6 are two lines)
    test ch, 1
    jnz .one
    mov [es:di], ax
    HP_NEXT
.one:
 %endif
    dec ch
    jnz .row
%endif
    pop di
    pop si
    ret

%ifdef HP_VGA
fhp_nib:    db 0, 8, 4, 12, 2, 10, 6, 14, 1, 9, 5, 13, 3, 11, 7, 15
%else
fhp_nib:    db 000h, 003h, 00Ch, 00Fh, 030h, 033h, 03Ch, 03Fh
            db 0C0h, 0C3h, 0CCh, 0CFh, 0F0h, 0F3h, 0FCh, 0FFh
 %if FV_KIND = FFK_CGA
fhp_ink:    dw 0, 0FFFFh, 5555h, 0FFFFh, 0FFFFh ; black, white, cyan, white; chip
 %else
fhp_ink:    dw 0, 0FFFFh, 0FFFFh, 0FFFFh, 0FFFFh
 %endif
%endif

; -----------------------------------------------------------------------------
; fhp_pict - SI = byte col, byte row, byte x / 8, word y, byte w (cells), byte
; h (world lines): that rectangle of the table at that cell, and the place
; the boxes and tags after it are read off. Keeps SI (past it)
; -----------------------------------------------------------------------------
fhp_pict:
    lodsw
    mov bl, al                  ; BX = the first unit, on the screen
    xor bh, bh
    shl bx, 1
    mov al, ah
    call fhp_row
    mov [FHP_PY], ax
    lodsb
    xor ah, ah
    shl ax, 1
    mov bp, ax                  ; BP = ...and on the table
    mov ax, bx
    sub ax, bp
    mov [FHP_PX], ax
    lodsw
    mov di, ax                  ; DI = y
    HP_H
    push ax                     ; (the first line there: H(y))
    mov cx, [FHP_PY]
    sub [FHP_PY], ax
    mov ax, cx
    push ax                     ; (...and on the screen)
    lodsw
    mov cl, al
    xor ch, ch
    shl cx, 1
    push cx                     ; (units a line)
    mov al, ah
    xor ah, ah
    add ax, di
    HP_H                        ; H(y + h)
    pop cx
    mov [FHP_BW], cx
    mov di, ax
    pop ax                      ; AX = the screen's line
    pop dx                      ; DX = the table's
    sub di, dx                  ; DI = lines
    push si
%ifdef HP_VGA
    push di
    push dx
    call fhp_at                 ; ES:DI = where it goes
    pop ax
    call ffv_mul80
    add ax, bp
    mov si, ax                  ; SI = where it is
    pop bp
    call ffv_lmode
    mov bx, [FHP_BW]
    call ffv_lcopy
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
%else
    mov [FHP_BX0], bp
    mov [FHP_BY0], dx
    mov [FHP_BY1], di
    call fhp_at
.l:
    mov ax, [FHP_BY0]           ; a line at a time, each found for itself: the
    call ffv_src                ; Hercules's picture is in two claims
    add si, [FHP_BX0]
    mov cx, [FHP_BW]
    shr cx, 1
    push di
    push ds
    mov dx, es
    mov es, [ffv_vseg]
    mov ds, dx
    rep movsw
    pop ds
    pop di
    HP_NEXT
    inc word [FHP_BY0]
    dec word [FHP_BY1]
    jnz .l
%endif
    pop si
    ret

; -----------------------------------------------------------------------------
; fhp_box - SI = byte x0 / 4, word y0, byte x1 / 4, word y1: a ring of the
; mark round it and a ring of ground inside that, each a world pixel wide and
; a line high. The ground's lines first, whole; the uprights between; the
; mark's lines last. Keeps SI (past it)
; -----------------------------------------------------------------------------
fhp_box:
    lodsb
    mov bl, al
    xor bh, bh
    lodsw
    call fhp_on
    mov [FHP_BX0], bx
    mov [FHP_BY0], ax
    lodsb
    mov bl, al
    xor bh, bh
    lodsw
    call fhp_on
    sub bx, [FHP_BX0]
    dec bx                      ; (from the first unit to the last)
    mov [FHP_BW], bx
    mov [FHP_BY1], ax
    dec ax
    dec ax
    mov cl, HP_GROUND
    call .h
    mov ax, [FHP_BY0]
    inc ax
    mov cl, HP_GROUND
    call .h
    mov ax, [FHP_BY0]
    inc ax
    mov bp, [FHP_BY1]
    sub bp, ax
    dec bp                      ; BP = lines between the mark's two
    mov bx, [FHP_BX0]
    call fhp_at
    mov bx, [FHP_BW]
%ifdef HP_VGA
    mov dx, 3C4h
.v:
    mov ax, 0102h               ; the outer pixel each side: planes 0 and 3
    out dx, ax
    mov al, [FHP_VCOL + HP_MARK]
    mov [es:di], al
    mov ax, 0802h
    out dx, ax
    mov al, [FHP_VCOL + HP_MARK]
    mov [es:di + bx], al
    mov ax, 0202h               ; ...the one inside it: 1 and 2
    out dx, ax
    mov al, [FHP_VCOL + HP_GROUND]
    mov [es:di], al
    mov ax, 0402h
    out dx, ax
    mov al, [FHP_VCOL + HP_GROUND]
    mov [es:di + bx], al
%else
.v:
    mov al, [es:di]
    and al, 0Fh
    or al, 0C0h
    mov [es:di], al
    mov al, [es:di + bx]
    and al, 0F0h
    or al, 03h
    mov [es:di + bx], al
%endif
    HP_NEXT
    dec bp
    jg .v
    mov ax, [FHP_BY1]
    dec ax
    mov cl, HP_MARK
    call .h
    mov ax, [FHP_BY0]
    mov cl, HP_MARK
.h:                             ; line AX, all its units, in CL
    push cx
    mov bx, [FHP_BX0]
    call fhp_at
    pop ax
%ifdef HP_VGA
    mov bx, ax
    xor bh, bh
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    mov al, [FHP_VCOL + bx]
%else
    neg al                      ; (0 black; 3 white on either card)
    sbb al, al
%endif
    mov cx, [FHP_BW]
    inc cx
    rep stosb
    ret

%ifdef HP_VGA
; -----------------------------------------------------------------------------
; THE VGA'S OWN: the page's 200 lines kept in the claim, the ball off the table
; -----------------------------------------------------------------------------
HP_LINES    equ 200
HP_VRAM     equ HP_PAGE * FFV_STRIDE
HP_SAVEB    equ HP_LINES * FFV_STRIDE * 4 ; ...and the ball's pixels behind them
%if HP_SAVEB + 4 * 6 * FFV_BH > FFH_VGAB
 %error "ffabi.inc's FFH_VGAB is short of the page's lines and the ball's"
%endif

; fhp_rect - a rectangle of VRAM to the claim, or back, a plane at a time: AL =
; 0 out, 1 back; DX = its first address, BX = addresses a line (even), BP =
; lines, DI = its place in the claim. Leaves all four planes on. Clobbers
; everything but DS
fhp_rect:
    mov [FHP_BW], bx
    mov [FHP_BY0], dx
    mov [FHP_BY1], bp
    mov ah, 1                   ; AH = the plane, as a mask
.p:
    push ax
    mov si, [FHP_BY0]
    mov bp, [FHP_BY1]
    mov bx, [FHP_BW]
    mov cx, [ffv_vseg]
    or al, al
    jnz .back
    mov al, 0FFh                ; the plane's number, for reading
.n:
    inc al
    shr ah, 1
    jnz .n
    mov ah, al
    mov al, 4
    mov dx, 3CEh
    out dx, ax
    push ds
    mov es, [FHP_KEEP]
    mov ds, cx
.o:
    mov cx, bx
    shr cx, 1
    rep movsw
    add si, FFV_STRIDE
    sub si, bx
    dec bp
    jnz .o
    jmp short .n1
.back:
    mov al, 2
    mov dx, 3C4h
    out dx, ax
    xchg si, di                 ; (DI the screen's, SI the claim's)
    push ds
    mov es, cx
    mov ds, [FHP_KEEP]
.b:
    mov cx, bx
    shr cx, 1
    rep movsw
    add di, FFV_STRIDE
    sub di, bx
    dec bp
    jnz .b
    mov di, si
.n1:
    pop ds
    pop ax
    shl ah, 1
    cmp ah, 10h
    jb .p
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    mov dx, 3CEh
    mov ax, 0004h
    out dx, ax
    ret

; fhp_keep - AL as fhp_rect's: the page's lines
fhp_keep:
    mov dx, HP_VRAM
    mov bx, FFV_STRIDE
    mov bp, HP_LINES
    xor di, di
    jmp fhp_rect

; fhp_ball - AL as fhp_rect's: the ball's box on the table, when one is there
; (as whole words: a box of an odd width takes the address after it too, or
; before it at the table's edge)
fhp_ball:
    cmp byte [ffv_old], 0
    je .r
    push ax
    mov ax, [ffv_o + B_Y]
    call ffv_mul80
    mov bx, [ffv_o + B_W]
    mov cx, [ffv_o + B_A]
    inc bx
    and bl, 0FEh
    mov dx, cx
    add dx, bx
    cmp dx, FFV_STRIDE
    jbe .in
    dec cx
.in:
    add ax, cx
    mov dx, ax
    pop ax
    mov bp, [ffv_o + B_H]
    mov di, HP_SAVEB
    jmp fhp_rect
.r:
    ret
%endif

; -----------------------------------------------------------------------------
; fhp_open - the poses kept; the VGA: its lines kept (DX = the claim), the ball
; taken off the table - its box, from the save area it was drawn over - and
; the four colours. Clobbers everything but DS
; -----------------------------------------------------------------------------
fhp_open:
    mov [FHP_KEEP], dx
    push ds
    pop es
%ifdef HP_VGA
    mov si, ffv_pose
%else
    mov si, ffv_poset
%endif
    mov di, FHP_SAV
    mov cx, HP_NSPR
    rep movsb
%ifdef HP_VGA
    xor al, al
    call fhp_keep
    xor al, al
    call fhp_ball
    cmp byte [ffv_old], 0
    je .nob
    call ffv_lmode
    mov ax, [ffv_o + B_Y]
    call ffv_mul80
    add ax, [ffv_o + B_A]
    mov di, ax
    mov si, [ffv_sold]
    mov bx, [ffv_o + B_W]
    mov bp, [ffv_o + B_H]
    call ffv_lcopy
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
.nob:
    call fhp_blank
    cmp byte [ffv_cov + FFHC_OWN], 2 ; A PAGE HAS A LOOK of the table's: what is
    jne .four                   ; asked of the palette is kept, whole
    push ds
    pop es
    mov si, ffv_pwant
    mov di, FHP_PL
    mov cx, FFPL_SIZE / 2
  %if FFPL_SIZE & 1
   %error "fhp_open copies words"
  %endif
    rep movsw
    mov byte [FHP_PL + FFPL_NEW], 0
    mov ax, [ffv_pwant + FFPL_LOOK]
    cmp word [ffv_zbk], 0
    je .was
    mov al, [ffv_zcur]          ; (the end whose bank is in, or going in)
    mov cl, 4
    shl al, cl
.was:
    mov [FHP_WAS], ax
    ret
.four:                          ; THE FOUR COLOURS: 240 to 243, the chunk's in them
    mov word [FHP_VCOL], HP_DAC + 256 * (HP_DAC + 1)
    mov word [FHP_VCOL + 2], HP_DAC + 2 + 256 * (HP_DAC + 3)
    mov dx, 3C8h
    mov al, HP_DAC
    out dx, al
    inc dx
    mov si, ffv_cov + FFHC_RGB
    mov cx, 12
.c:
    lodsb
    out dx, al
    loop .c
%elif FV_KIND = FFK_CGA
    mov word [fhp_ink + 2 * HP_ACCENT], 5555h ; (the accent: the table's colour 1)
%endif
    ret

; -----------------------------------------------------------------------------
; fhp_shut - everything the pages wrote over is the game's again; the cover's
; map is not (fhp_mend). Clobbers everything but DS
; -----------------------------------------------------------------------------
fhp_shut:
    mov word [FHP_LIT], 0       ; the lamps and the mood as the engine has them
    call fhp_poses
%ifdef HP_VGA
    cmp byte [ffv_cov + FFHC_OWN], 2
    jne .same                   ; the game's look back, behind a screen of ground
    call fhp_clear
    mov al, [FHP_WAS]
    call fhp_colour
    mov al, [FHP_WAS + 1]
    mov [ffv_pwant + FFPL_HOLD], al
.same:
    mov al, 1                   ; the ball, on the table; the game's view; and
    call fhp_ball               ; once the page is off the glass, its lines
    call ffv_start
    call fhp_blank
    mov al, 1
    jmp fhp_keep
%else
    push ds                     ; the glass is about to be the picture, whole:
    pop es                      ; every sprite on it in the pose asked for,
    mov si, ffv_poset           ; and nothing owed
    mov di, ffv_gp
    mov cx, HP_NSPR
    rep movsb
    xor ax, ax
    mov di, ffv_gowe
    mov cx, HP_NSPR
    rep stosb
    mov di, ffv_gin
    mov cx, HP_NSPR
    rep stosb
    mov [ffv_gln], ax
    mov [ffv_pp + FV_DOWE + 2], ax
    mov [ffv_nowed], al
    mov [ffv_old], al           ; (the ball's next image is a new one)
    call fhp_ground             ; black, the view's own start, then its rows
%if FV_LOOKS
    cmp byte [ffv_cov + FFHC_OWN], 2
    jne .same
    mov al, [ffv_look]
    call fhp_colour
.same:
%endif
    mov ax, [ffv_line]          ; down the glass
    mov cl, FV_LSH
    shr ax, cl
    call ffv_start
    mov ax, [ffv_line]
    mov bx, ds
    push cs                     ; STKBALANCE-OK: a verb, whose RETF takes it
    call ffv_v_show
    ret
%endif

; -----------------------------------------------------------------------------
; fhp_clear - the screen all ground, and (the ring) the page's own start and
; R5. Clobbers everything but DS, SI
; -----------------------------------------------------------------------------
fhp_clear:
%ifdef HP_VGA
    mov es, [ffv_vseg]
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    mov di, HP_VRAM
    mov al, [FHP_VCOL + HP_GROUND]
    mov ah, al
    mov cx, HP_LINES * FFV_STRIDE / 2
    rep stosw
    ret
%else
    call fhp_ground
    xor ax, ax
    call ffv_start
    mov al, [ffv_set]
    push ax
    mov byte [ffv_set], 0
    call ffv_fine
    pop ax
    mov [ffv_set], al
    ret
fhp_ground:
    mov es, [ffv_vseg]
    xor di, di
    xor ax, ax
    mov cx, FV_RL * FV_RING / 2
    rep stosw
    ret
%endif

; -----------------------------------------------------------------------------
; fhp_blank - the vertical blank begins (the card block's own port and bits).
; Bounded: a card that never says so costs a fifth of a second. Clobbers AX,
; BX, CX, DX. fhp_tick - ...and the VGA's palette in it: a refresh has gone.
; Clobbers everything but DS
; -----------------------------------------------------------------------------
fhp_blank:
    mov dx, [ffv_hdr + FFM_CARD + FFK_VRPORT]
    mov bx, [ffv_hdr + FFM_CARD + FFK_VRBITS]
    xor cx, cx
.out:
    in al, dx
    xor al, bh
    test al, bl
    loopnz .out
    xor cx, cx
.spin:
    mov ah, [ffv_hdr + FFM_CARD + FFK_VRHOLD]
.in:
    in al, dx
    xor al, bh
    test al, bl
    loopz .spin
    jcxz .r
    dec ah
    jnz .in
.r:
    ret

fhp_tick:
%ifdef HP_VGA
    pushf
    call fhp_blank
    cli
    xor dx, dx                  ; (the blank has only begun: all of it)
    mov ax, 0
    mov cl, 1
    mov bx, ds
    push cs                     ; STKBALANCE-OK: a verb, whose RETF takes it
    call ffv_v_pal
    popf
    ret
%else
    jmp fhp_blank
%endif
