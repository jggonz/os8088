; =============================================================================
; os8088 - apps/muswire/mwdraw.inc - Music Wire's roles and painters
;                                    (SPEC.md 147.6)
;
; A painter is handed a ROLE, never a colour: [mw_th] is the colour table on
; a 4bpp (or deeper) display and the black-and-white one on a 1bpp display,
; picked from OSAPI_WM_DISPLAY at every paint. A role's byte is a colour
; 0..15, or 80h + a pattern (OSAPI_GFX_FILL_PAT) for the 1bpp metal.
;
; A ROW IS ONE BAND (the retro-face method, SPEC.md 5.12.8): a list row's
; text and its five stars, a source row's icon and name, the column header's
; words and dividers are composed into mw_band on the byte grid (mw_btext,
; mw_bblit) and put down with ONE OSAPI_GFX_BLIT1 under the row's pen - every pixel of the row once,
; its ground included. The other text - the LCD, the strip, the status line,
; the search field - is ONE font_run over its own ground (SPEC.md 6.6),
; padded to its field's width. A selection change repaints two row bands; a
; fetch's progress repaints the LCD's bar delta. A full paint (W_PAINT,
; WF_OWNBG) lays the grounds first and may write a pixel twice; nothing
; incremental does. Every picture is tools/os88mwart.py's (build/mwart.inc).
;
; Background draws (a click, a key, a wake) arm the visible region first
; (mw_arm) - every fill and font_run then clips to it (SPEC.md 11.3) - and a
; window with nothing visible draws nothing ([mw_hid]). The worker's one
; draw, the LCD, is gated by wrhttp.inc's wr_nshow (OSAPI_WM_OBSCURED).
; =============================================================================

R_METAL     equ 0
R_INK       equ 1
R_LCD       equ 2
R_FIELD     equ 3
R_HEAD      equ 4
R_HEADINK   equ 5
R_SEL       equ 6
R_SELINK    equ 7
R_ROW0      equ 8
R_ROW1      equ 9
R_STRIP     equ 10
R_STAT      equ 11
R_BAR       equ 12
R_LINE      equ 13
R_LCDC      equ 14
R_LCDCINK   equ 15
R_SRC       equ 16
R_SRCHD     equ 17
R_SRCHDINK  equ 18
R_TITLE     equ 19
MW_NROLES   equ 20

mw_tcol:                                ; COLOUR (SPEC.md 147.6)
    db CLGRAY                           ; R_METAL      light grey metal
    db CBLACK                           ; R_INK
    db CYELLOW                          ; R_LCD        the yellow lozenge
    db CWHITE                           ; R_FIELD
    db CLGRAY                           ; R_HEAD       the column header
    db CBLACK                           ; R_HEADINK
    db CBLUE                            ; R_SEL        a blue selection
    db CWHITE                           ; R_SELINK
    db CWHITE                           ; R_ROW0       white and light-cyan
    db CLCYAN                           ; R_ROW1       stripes
    db CWHITE                           ; R_STRIP
    db CLGRAY                           ; R_STAT
    db CBLUE                            ; R_BAR        the progress done
    db CBLACK                           ; R_LINE
    db CBLACK                           ; R_LCDC       the compact LCD...
    db CYELLOW                          ; R_LCDCINK    ...yellow on black
    db CWHITE                           ; R_SRC
    db CDGRAY                           ; R_SRCHD      STORE, GENRES, LIBRARY:
    db CWHITE                           ; R_SRCHDINK   grey bands, bold caps
    db CBLUE                            ; R_TITLE      the strip's title, note
mw_tbw:                                 ; BLACK AND WHITE - 0, 15, patterns
    db 0x80                             ; R_METAL      a sparse dither
    db CBLACK
    db CWHITE
    db CWHITE
    db CBLACK                           ; R_HEAD       inverted, so it reads
    db CWHITE                           ;              as a header
    db CBLACK                           ; R_SEL        inverted
    db CWHITE
    db CWHITE
    db CWHITE                           ; R_ROW1       no stripe in 1bpp
    db CWHITE
    db CWHITE
    db CBLACK                           ; R_BAR
    db CBLACK
    db CBLACK                           ; R_LCDC       the inverted bar
    db CWHITE
    db CWHITE
    db CBLACK                           ; R_SRCHD      inverted headings
    db CWHITE
    db CBLACK                           ; R_TITLE
%if (mw_tbw - mw_tcol) != MW_NROLES || ($ - mw_tbw) != MW_NROLES
  %error "a role table is not MW_NROLES long"
%endif
mw_pats:                                ; 80h: the metal, a white set bit
    db 0xFF, 0xDD, 0xFF, 0x77, 0xFF, 0xDD, 0xFF, 0x77

; --- mw_theme - [mw_th] from this window's display --------------------------
mw_theme:
    push ax
    push bx
    push cx
    push dx
    mov bx, [wr_win]
    call OSAPI_WM_DISPLAY               ; DH = bits per pixel
    mov ax, mw_tcol
    cmp dh, 1                           ; COLOUR IS DH >= 4, never == 4
    ja .set                             ; (os88api.inc's OSAPI_VIDEO)
    mov ax, mw_tbw
.set:
    mov [mw_th], ax
    push si                             ; the 8x8 table mw_btext reads: asked
    call OSAPI_FONT_GLYPHS              ; at every paint and every arm, so a
    mov [mw_fseg], dx                   ; table a resume MOVED is followed
    mov [mw_foff], si                   ; (SPEC.md 5.12.8)
    mov [mw_f01], ax
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_rv - SI = a role -> SI = its byte -----------------------------------
mw_rv:
    add si, [mw_th]
    mov si, [si]
    and si, 0xFF
    ret

; --- mw_abs - AX/BX/CX/DX content -> screen ----------------------------------
mw_abs:
    add ax, [mw_ox]
    add cx, [mw_ox]
    add bx, [mw_oy]
    add dx, [mw_oy]
    ret

; -----------------------------------------------------------------------------
; mw_rect - fill AX,BX - CX,DX (content, inclusive) with role SI
; mw_frame - its one-pixel outline. Both keep every register.
; -----------------------------------------------------------------------------
mw_rect:
    cmp ax, cx
    jg .none
    cmp bx, dx
    jg .none
    push ax
    push bx
    push cx
    push dx
    push si
    call mw_abs
    call mw_rv
    test si, 0x80
    jnz .pat
    push ax
    mov ax, si
    call OSAPI_SET_COLOR
    pop ax
    call OSAPI_GFX_FILL
    jmp short .out
.pat:
    and si, 0x7F
    shl si, 1
    shl si, 1
    shl si, 1
    add si, mw_pats
    call OSAPI_GFX_FILL_PAT
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.none:
    ret

mw_frame:
    push ax
    push bx
    push cx
    push dx
    push si
    call mw_abs
    call mw_rv
    push ax
    mov ax, si
    and al, 0x0F
    call OSAPI_SET_COLOR
    pop ax
    call OSAPI_GFX_FRAME
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_dot - one pixel, AX = x, BX = y (content), SI = role -----------------
mw_dot:
    push cx
    push dx
    mov cx, ax
    mov dx, bx
    call mw_rect
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; mw_text - ONE font_run: CX = x, DX = y (content), SI = the NUL run,
;           AL = the ink role, AH = the ground role. Keeps every register.
; -----------------------------------------------------------------------------
mw_text:
    push ax
    push bx
    push cx
    push dx
    push si
    add cx, [mw_ox]
    add dx, [mw_oy]
    push si
    mov si, ax
    and si, 0xFF
    call mw_rv
    mov bx, si                          ; BL = the ink
    mov al, ah
    xor ah, ah
    mov si, ax
    call mw_rv
    mov ax, si
    mov ah, al                          ; AH = the ground
    mov al, bl                          ; AL = the ink
    pop si
    push ax
    call OSAPI_SET_COLOR                ; the pen out of any disabled state a
    pop ax                              ; standard draw left it in (SPEC.md 47)
    call OSAPI_FONT_RUN
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_run - the composed line at mw_line, CX cells padded: DI = the end
; of what was composed. A helper for every padded field below. In: CX = x,
; DX = y, BX = cells, AX = roles. Keeps every register.
mw_run:
    push bx
    push si
    add bx, mw_line
    call mw_pad
    mov si, mw_line
    call mw_text
    pop si
    pop bx
    ret

; --- mw_cent - centre the NUL run at SI in BX cells into DS:DI (padded, NUL'd)
mw_cent:
    push ax
    push bx
    push cx
    push si
    push di
    mov cx, di
    add cx, bx                          ; CX = the end
    push di
    mov di, si                          ; the run's length
    xor ax, ax
.len:
    cmp byte [di], 0
    je .lok
    inc di
    inc ax
    jmp short .len
.lok:
    pop di
    cmp ax, bx
    jb .fits
    mov ax, bx                          ; too long: cut, no margin
.fits:
    push ax
    sub bx, ax
    shr bx, 1                           ; the left margin
.lm:
    or bx, bx
    jz .copy
    mov byte [di], ' '
    inc di
    dec bx
    jmp short .lm
.copy:
    pop bx                              ; BX = the run's cells
.cc:
    or bx, bx
    jz .rest
    lodsb
    mov [di], al
    inc di
    dec bx
    jmp short .cc
.rest:
    mov bx, cx
    call mw_pad
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; --- mw_pen2 - SI = roles (paper << 8 | ink) -> AL = the paper's colour, AH =
; the ink's: BLIT1_PEN's and ICON_PEN's order. Keeps everything else
mw_pen2:
    push bx
    push si
    push si
    and si, 0xFF
    call mw_rv
    mov bx, si                          ; BL = the ink
    pop ax
    mov al, ah
    xor ah, ah
    mov si, ax
    call mw_rv
    mov ax, si
    mov ah, bl
    pop si
    pop bx
    ret

; --- mw_bnew - the band's first AX rows to paper, the style plain. Keeps all
mw_bnew:
    push ax
    push cx
    push dx
    push di
    push es
    push ds
    pop es
    mov cx, MWG_BST / 2
    mul cx
    mov cx, ax
    mov di, mw_band
    mov ax, 0xFFFF
    cld
    rep stosw
    mov byte [mw_bold], 0
    pop es
    pop di
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mw_bput - THE ONE DRAW: the band's first DX rows, BP bytes a row, at content
; AX, BX, CX pixels wide, under the roles SI (paper << 8 | ink). On a 1bpp
; display a set bit is white whatever the pen, so a BLACK paper is the band
; turned over first. Keeps every register.
; -----------------------------------------------------------------------------
mw_bput:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    push ax
    call mw_pen2                        ; AL = paper, AH = ink
    cmp word [mw_th], mw_tbw
    jne .pen
    or al, al
    jnz .pen
    push ax
    push cx
    mov ax, bp
    mul dl
    mov cx, ax
    mov di, mw_band
.inv:
    not byte [di]
    inc di
    loop .inv
    pop cx
    pop ax
.pen:
    call OSAPI_GFX_BLIT1_PEN
    pop ax
    add ax, [mw_ox]
    add bx, [mw_oy]
    push ds
    pop es
    mov si, mw_band
    call OSAPI_GFX_BLIT1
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

; -----------------------------------------------------------------------------
; mw_btext - the NUL run at SI into the band at x = CX (a multiple of 8), y =
; DX: each glyph's eight rows ANDed straight into its byte column (bold: ORed
; one pixel right first, so into two), a space only a step. The byte grid is
; what makes it cheap: no shift, no clip, no per-glyph call - a list row's
; ~25 glyphs cost what os88gfx.inc's gfxe_glyph call overhead alone did (the
; MartyPC VGA XT, PERFORMANCE Part 5). The table is mw_theme's [mw_fseg].
; Keeps DX; AX BX CX SI DI spent
; -----------------------------------------------------------------------------
mw_btext:
    push dx
    push es
    mov es, [mw_fseg]
    mov ax, MWG_BST
    mul dx
    shr cx, 1
    shr cx, 1
    shr cx, 1
    add ax, cx
    add ax, mw_band
    mov di, ax                          ; DI = the first cell's top byte
    cld
.c:
    lodsb
    or al, al
    jz .r
    cmp al, ' '
    je .nx
    cmp al, [mw_f01]
    jb .nx
    cmp al, [mw_f01+1]
    ja .nx
    sub al, [mw_f01]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [mw_foff]
    mov bx, ax                          ; ES:BX = the glyph
    push di
    mov cx, 8
    cmp byte [mw_bold], 0
    jne .b
.p:
    mov al, [es:bx]
    inc bx
    not al
    and [di], al
    add di, MWG_BST
    loop .p
    jmp short .g
.b:
    mov ah, [es:bx]
    inc bx
    xor al, al
    mov dx, ax
    shr dx, 1
    or ax, dx
    not ax
    and [di], ah
    and [di+1], al
    add di, MWG_BST
    loop .b
.g:
    pop di
.nx:
    inc di
    jmp short .c
.r:
    pop es
    pop dx
    ret

; --- mw_icon - OSAPI_ICON_DRAW record SI at content CX, DX in R_INK (its
; mask is its ink). Keeps every register
mw_icon:
    push ax
    push cx
    push dx
    push si
    push si
    mov si, R_INK
    call mw_pen2
    mov al, ah
    call OSAPI_ICON_PEN
    pop si
    add cx, [mw_ox]
    add dx, [mw_oy]
    call OSAPI_ICON_DRAW
    pop si
    pop dx
    pop cx
    pop ax
    ret

; =============================================================================
; W_PAINT - the whole content (WF_OWNBG: nothing laid first)
; in: SI = window; the lock held and the paint's region armed
; =============================================================================
mw_paint:
    call wr_sv
    mov byte [mw_hid], 0
    call mw_geom
    jc .out
    call mw_hire                        ; the worker, retried from every paint
                                        ; (a full task table is TRANSIENT)
    call mw_theme
    call mw_drawall
    cmp byte [mw_abon], 0               ; the About card LAST, over the window
    je .out
    mov bx, si
    mov si, mw_ablines
    call os88ui_about_d
.out:
    ret

; --- mw_drawall - every pixel of the content (a paint, the card's dismissal)
mw_drawall:
    cmp byte [mw_hid], 0
    jne .r
    mov word [mw_pbw], 0xFFFF           ; forget what the glass holds
    mov byte [mw_greyok], 0
    call mw_dbar
    call mw_dsrcall
    call mw_dhdr
    call mw_dlist
    call mw_dstrip
    call mw_dstatus
    call mw_dbtns
    call wr_dstat
.r:
    ret

; --- mw_arm - a BACKGROUND draw's region (SPEC.md 11.3); lock held ----------
; out: [mw_hid] = 1 when nothing of the window can be seen (nothing armed:
;      every painter below must then draw nothing). Also re-measures.
mw_arm:
    push bx
    mov byte [mw_hid], 1
    mov bx, [wr_win]
    call OSAPI_WM_CLIP_SET
    jc .out
    call mw_geom
    jc .out
    call mw_theme
    mov byte [mw_hid], 0
.out:
    pop bx
    ret

; =============================================================================
; THE METAL BAR - the band, the LCD's frame, the search field (full paint)
; =============================================================================
mw_dbar:
    call wr_sv
    cmp byte [mw_lay], MWL_COMPACT
    je .compact
    xor ax, ax
    xor bx, bx
    mov cx, MW_CW - 1
    mov dx, MW_BARH - 2
    mov si, R_METAL
    call mw_rect
    mov bx, MW_BARH - 1                 ; the bar's bottom rule
    mov dx, bx
    mov si, R_LINE
    call mw_rect
    ; --- the LCD lozenge: a frame, a ground, and its corners rounded
    mov ax, MW_LCX1
    mov bx, MW_LCY1
    mov cx, MW_LCX2
    mov dx, MW_LCY2
    call mw_frame
    inc ax
    inc bx
    dec cx
    dec dx
    mov si, R_LCD
    call mw_rect
    mov si, R_METAL                     ; the four outer corners go back to
    mov ax, MW_LCX1                     ; metal and the four inner ones take
    mov bx, MW_LCY1                     ; the frame's ink: a 1px round
    call mw_dot
    mov ax, MW_LCX2
    call mw_dot
    mov bx, MW_LCY2
    call mw_dot
    mov ax, MW_LCX1
    call mw_dot
    mov si, R_LINE
    inc ax
    dec bx
    call mw_dot
    mov bx, MW_LCY1 + 1
    call mw_dot
    mov ax, MW_LCX2 - 1
    call mw_dot
    mov bx, MW_LCY2 - 1
    call mw_dot
    mov ax, MW_PBX1                     ; the progress bar's frame
    mov bx, MW_PBY1
    mov cx, MW_PBX2
    mov dx, MW_PBY2
    call mw_frame
    ; --- the search field
    mov ax, MW_SFX1
    mov bx, MW_SFY1
    mov cx, MW_SFX2
    mov dx, MW_SFY2
    call mw_frame
    inc ax
    inc bx
    dec cx
    dec dx
    mov si, R_FIELD
    call mw_rect
    mov cx, MW_SFX1 + 4                 ; the magnifier at the field's left
    mov dx, 16
    mov si, mwa_mag_F
    cmp byte [mw_lay], MWL_FULL
    je .mag
    inc dx
    mov si, mwa_mag_M
.mag:
    call mw_icon
    jmp mw_dsearch                      ; ...whose ret is ours
.compact:
    xor ax, ax                          ; the band, the LCD's pill, then the
    xor bx, bx                          ; chooser and the field, framed, with
    mov cx, MW_CW - 1                   ; their drop arrow and magnifier
    mov dx, MW_CBARH - 1
    mov si, R_METAL
    call mw_rect
    mov si, R_LCDC
    mov ax, MW_CPX1 + 1
    mov bx, 1
    mov cx, MW_CPX2 - 1
    mov dx, MW_CBARH - 2
    call mw_rect
    mov ax, MW_CPX1                     ; its two ends a row shorter: round
    mov cx, ax
    inc bx
    dec dx
    call mw_rect
    mov ax, MW_CPX2
    mov cx, ax
    call mw_rect
    mov ax, MW_CSTX1
    mov cx, MW_CSTX2
    call .box
    mov ax, MW_CSFX1
    mov cx, MW_CSFX2
    call .box
    mov cx, MW_CSTX2 - 9
    mov dx, 5
    mov si, mwa_drop_C
    call mw_icon
    mov cx, MW_CSFX1 + 4
    mov dx, 4
    mov si, mwa_mag_C
    call mw_icon
    call mw_dchooser
    jmp mw_dsearch
.box:
    xor bx, bx
    mov dx, MW_CBARH - 1
    mov si, R_LINE
    call mw_frame
    inc ax
    inc bx
    dec cx
    dec dx
    mov si, R_FIELD
    jmp mw_rect

; --- mw_dsearch - the search field's run: the query, and a caret when it
; has the keys. The last cells-1 characters show when it is longer.
mw_dsearch:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov bx, MW_SFCELLS
    mov dx, MW_SFTY
    cmp byte [mw_lay], MWL_COMPACT
    jne .cells
    mov bx, MW_CSFCELLS
    mov dx, 3
.cells:
    mov di, mw_line
    mov si, mw_query
    xor cx, cx
    mov cl, [mw_qlen]
    inc cx
    sub cx, bx
    jbe .all
    add si, cx                          ; the tail of a long query
.all:
    call wr_sput
    cmp byte [mw_focus], 0
    je .nc
    mov byte [di], '_'
    inc di
.nc:
    mov cx, MW_SFTX
    cmp byte [mw_lay], MWL_COMPACT
    jne .draw
    mov cx, MW_CSFTX
.draw:
    mov ax, (R_FIELD << 8) | R_INK
    call mw_run
.out:
    ret

; --- mw_dchooser - the compact face's `Store: <source>` ----------------------
mw_dchooser:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    cmp byte [mw_lay], MWL_COMPACT
    jne .out
    mov di, mw_line
    mov bl, [mw_src]
    xor bh, bh
    shl bx, 1
    mov si, mw_s_store
    cmp byte [mw_srck + bx], MSK_MIDI   ; (`Modern` and `Jazz` alone do not
    jb .name                            ; say they are the MIDI library's)
    mov si, mw_s_midi
.name:
    call wr_sput
    mov si, [mw_srct + bx]
    call wr_sput
    mov bx, MW_CSTCELLS
    mov cx, MW_CSTX1 + 8
    mov dx, 3
    mov ax, (R_FIELD << 8) | R_INK
    call mw_run
.out:
    ret

; =============================================================================
; wr_dstat - THE LCD: two centred lines and the progress bar (FULL, MID), one
; inverted line (COMPACT). wrhttp.inc's name, called by the WORKER through
; wr_nshow (lock held, the window unobscured, wr_geom just run) as well as by
; the UI task - so it keeps every register, uses no wr_sv, and composes into
; mw_lcd1/mw_lcd2 and never mw_line.
; =============================================================================
wr_dstat:
    cmp byte [mw_hid], 0
    jne .r
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call mw_lcdcomp                     ; SI = line 1, DI = line 2 (NUL runs)
    cmp byte [mw_lay], MWL_COMPACT
    je .compact
    push di
    mov di, mw_lcd1
    mov bx, MW_LCELLS
    call mw_cent
    pop si
    mov di, mw_lcd2
    call mw_cent
    mov ax, (R_LCD << 8) | R_INK
    mov cx, MW_LTX
    cmp byte [mw_l2], 0                 ; the player's clock: line 2 only
    jne .l2
    mov dx, MW_LTY1
    mov si, mw_lcd1
    call mw_text
.l2:
    mov dx, MW_LTY2
    mov si, mw_lcd2
    call mw_text
    call mw_lcdbar
    jmp short .out
.compact:
    ; ONE line: what is happening if anything is (line 2), else line 1 -
    ; the selection's title and not its artist
    cmp di, mw_lcdu
    jne .news
    cmp word [mw_lcdu], 'by'            ; ('by ...' is the artist, not news)
    je .one
.news:
    cmp byte [di], 0
    je .one
    mov si, di
.one:
    mov di, mw_lcd1
    mov bx, MW_CLCELLS
    call mw_cent
    mov ax, (R_LCDC << 8) | R_LCDCINK
    mov cx, MW_CLX
    mov dx, 3
    mov si, mw_lcd1
    call mw_text
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.r:
    ret

; --- mw_lcdcomp - the LCD's two lines, as NUL runs
; out: SI = line 1, DI = line 2 - each a string of ours, or composed into
;      mw_lcdt (line 1) / mw_lcdu (line 2): never the centred buffers
;      wr_dstat writes, so no centring reads what it is overwriting.
;      mw_omsg is not used: the worker may be here while the UI task
;      composes an outcome. Clobbers AX, BX, CX, DX, ES
mw_lcdcomp:
    mov di, mw_empty
    cmp byte [mw_dl], 2                 ; --- Play's module on its way
    je .load
    cmp byte [mw_pst], PS_NONE
    jne .notnet                         ; (a library song plays without one)
    mov si, mw_s_nonet                  ; --- no network (147.8)
    cmp byte [mw_nodrv], 0
    jne .r
.notnet:
    cmp byte [mw_dl], 0                 ; --- a download
    je .player
    mov di, mw_lcdu
    mov si, mw_s_dling
    call wr_sput
    mov ax, [wr_got]
    mov dx, [wr_got+2]
    call mw_kfig
    mov si, mw_s_of
    call wr_sput
    mov ax, [mw_gsize]
    mov dx, [mw_gsize+2]
    call mw_kfig
    mov byte [di], 0
    mov di, mw_lcdu
    mov si, mw_dltitle
    ret
.load:
    mov di, mw_lcdu                     ; 'Loading NNK of MMK' under the title
    mov si, mw_s_load
    call wr_sput
    mov ax, [wr_got]
    mov dx, [wr_got+2]
    call mw_kfig
    mov ax, [wr_clen]
    mov dx, [wr_clen+2]
    mov cx, ax
    or cx, dx
    jz .lnone
    mov si, mw_s_of
    call wr_sput
    call mw_kfig
.lnone:
    mov byte [di], 0
    mov di, mw_lcdu
    jmp short .ptl
.player:
    cmp byte [mw_pst], PS_NONE          ; --- THE PLAYER (147.11): its title,
    je .flight                          ; and the clock or a message under it
    mov di, [wr_msg]
    or di, di
    jnz .ptl
    mov di, mw_lcdu
    cmp word [mw_spkring], 0
    je .normal
    mov si, mw_s_spk
    call wr_sput
    call .clock
    mov si, mw_s_keys
    cmp byte [mw_lay], MWL_COMPACT
    jne .hint
    mov si, mw_s_esc
.hint:
    call wr_sput
    mov di, mw_lcdu
    jmp short .ptl
.normal:
    cmp byte [mw_lay], MWL_COMPACT
    je .pcomp
    mov al, [mw_pst]
    mov si, mw_s_playing
    cmp al, PS_PLAY
    je .pst
    mov si, mw_s_paused
    cmp al, PS_PAUSE
    je .pst
    mov si, mw_s_stopd
.pst:
    call wr_sput
    call .clock
    mov si, mw_s_of
    call wr_sput
    mov ax, [mw_ptot]
    mov dx, [mw_ptot+2]
    call mw_secs
    call mw_mmss
    mov di, mw_lcdu
.ptl:
    mov si, mw_ptitle
    ret
.pcomp:                                 ; the compact face's one line:
    mov byte [di], '>'                  ; '> M:SS Title' / '|| M:SS Title'
    inc di
    cmp byte [mw_pst], PS_PLAY
    je .pg
    mov word [di-1], '||'
    inc di
.pg:
    mov byte [di], ' '
    inc di
    call .clock
    mov byte [di], ' '
    inc di
    mov si, mw_ptitle
    mov cx, MW_CLCELLS
    push ds
    pop es
    call mw_fput
    mov byte [di], 0
    mov di, mw_lcdu
    mov si, di
    ret
.clock:                                 ; the heard time, capped at the song's
    mov ax, [mw_heard]
    mov dx, [mw_heard+2]
    cmp dx, [mw_ptot+2]
    jb .ck
    ja .cap
    cmp ax, [mw_ptot]
    jbe .ck
.cap:
    mov ax, [mw_ptot]
    mov dx, [mw_ptot+2]
.ck:
    call mw_secs
    jmp mw_mmss
.flight:
    mov al, [wr_state]                  ; --- a list or a song in flight
    cmp al, WS_OPEN
    jb .settled
    cmp al, WS_DONE
    jae .settled
    mov si, mw_ttl
    mov di, mw_s_conn
    cmp al, WS_SEND
    jb .r
    mov di, mw_s_ask
    ret
.settled:
    mov si, mw_ttl
    mov di, [wr_msg]                    ; --- a message: the last outcome
    or di, di
    jz .nomsg
    cmp di, mw_m2lo                     ; the player's refusals: the reason
    jb .r                               ; on line 1, what to do on line 2
    cmp di, mw_m2hi
    jae .r
    mov si, di
    mov di, mw_s_dlsav
    ret
.nomsg:
    mov di, mw_empty
    mov ax, [mw_sel]                    ; --- the selection: its title, and
    cmp ax, [mw_n]                      ; by whom when the list knows
    jae .idle
    call mw_lrec
    push si
    add si, MR_TITLE
    mov di, mw_lcdt
    mov cx, 31
    call mw_fput
    mov byte [di], 0
    pop si
    add si, MR_ARTIST
    mov di, mw_empty
    cmp byte [es:si], ' '
    jbe .tonly
    mov di, mw_lcdu
    push si
    mov si, mw_s_bydash
    call wr_sput
    pop si
    mov cx, 11
    call mw_fput
    mov byte [di], 0
    mov di, mw_lcdu
.tonly:
    mov si, mw_lcdt
    ret
.idle:
    cmp word [mw_n], 0
    je .r
    mov di, mw_lcdu                     ; 'N songs'
    mov ax, [mw_n]
    call mw_songs
    mov di, mw_lcdu
    mov si, mw_ttl
.r:
    ret

; --- mw_lcdbar - the progress bar, drawn as the DELTA from what is there ----
mw_lcdbar:
    push ax
    push bx
    push cx
    push dx
    push si
    xor ax, ax                          ; AX = the width it should have
    mov si, mw_gsize                    ; --- a download: got of its size
    mov bl, [mw_dl]
    cmp bl, 1
    je .frac
    mov si, wr_clen                     ; --- Play's load: got of its length
    cmp bl, 2
    je .frac
    cmp byte [mw_pst], PS_NONE          ; --- the player: heard of the song
    je .have
    mov ax, [mw_heard]
    mov dx, [mw_heard+2]
    mov si, mw_ptot
    jmp short .den
.frac:
    mov ax, [wr_got]
    mov dx, [wr_got+2]
.den:
    mov cx, [si]                        ; BX:CX = the whole, DX:AX the part,
    mov bx, [si+2]                      ; both shifted until the whole fits a
.sh:                                    ; word
    or bx, bx
    jz .w16
    shr bx, 1
    rcr cx, 1
    shr dx, 1
    rcr ax, 1
    jmp short .sh
.w16:
    jcxz .zero
    or dx, dx                           ; ...the part clamped to it
    jnz .full
    cmp ax, cx
    jbe .gok
.full:
    mov ax, cx
.gok:
    mov bx, MW_PBW
    mul bx                              ; DX:AX = part * 238 (part <= whole)
    div cx                              ; AX <= 238
    jmp short .have
.zero:
    xor ax, ax
.have:
    mov bx, [mw_pbw]
    cmp bx, 0xFFFF
    jne .delta
    xor bx, bx                          ; forgotten: the whole interior -
    push ax                             ; the empty part first
    mov si, R_LCD
    mov cx, MW_PBW
    call .span
    pop ax
.delta:
    mov [mw_pbw], ax
    cmp ax, bx
    je .out
    mov si, R_BAR
    ja .grow
    mov si, R_LCD                       ; shrinking: the old tail goes
    xchg ax, bx
.grow:
    mov cx, ax                          ; fill [BX, CX)
    call .span
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
; fill interior x [BX, CX) with role SI
.span:
    cmp bx, cx
    jae .sr
    push ax
    push bx
    push cx
    push dx
    mov ax, MW_PBX1 + 1
    add ax, bx
    xchg cx, ax
    add ax, MW_PBX1                     ; CX = x1, AX = x2
    xchg ax, cx
    mov bx, MW_PBY1 + 1
    mov dx, MW_PBY2 - 1
    call mw_rect
    pop dx
    pop cx
    pop bx
    pop ax
.sr:
    ret

; =============================================================================
; THE SOURCE LIST (FULL, MID) - 27 rows, a bar when they do not all fit
; =============================================================================
mw_dsrcall:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    cmp byte [mw_lay], MWL_COMPACT
    je .out
    xor di, di
.l:
    cmp di, [mw_srows]
    jae .tail
    call mw_dsrc
    inc di
    jmp short .l
.tail:
    mov ax, di                          ; what is left under the last row
    mul word [mw_rp]
    add ax, [mw_hy]
    mov bx, ax
    xor ax, ax
    mov cx, [mw_scells]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    dec cx
    mov dx, [mw_dy]
    dec dx
    mov si, R_SRC
    call mw_rect
    cmp byte [mw_sbar], 0
    je .out
    mov bx, mw_ssb
    call os88ui_sbar
.out:
    ret

; --- mw_dsrc - source row DI (visible): ONE band - a heading's caps on its
; grey (bold on the wide face), or an item's icon and name - and one BLIT1 -
mw_dsrc:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov ax, di
    mul word [mw_rp]
    add ax, [mw_hy]
    push ax                             ; the row's y
    mov bx, di
    add bx, [mw_stop]                   ; BX = the source
    cmp bx, MW_NSRC
    jae .blank
    mov ax, [mw_rp]
    call mw_bnew
    sub ax, 8
    shr ax, 1
    mov dx, ax                          ; DX = the text's y in the band
    mov si, bx
    shl si, 1
    mov ax, [mw_srck + si]              ; AL = the kind, AH = its argument
    mov si, [mw_srct + si]              ; SI = the name
    push bx
    cmp al, MSK_HEAD
    jne .item
    cmp byte [mw_lay], MWL_FULL         ; bold on the 16-row bands only: at
    jne .hplain                         ; 12 the ROM's double strokes, made
    mov byte [mw_bold], 1               ; bolder, run GENRES's R into its legs
.hplain:
    mov cx, 8
    call mw_btext
    pop bx
    mov si, (R_SRCHD << 8) | R_SRCHDINK
    jmp short .put
.item:
    push si
    push dx
    mov cl, MWI_NOTE                    ; the icon: a STORE row's own, a
    cmp al, MSK_GENRE                   ; note for a genre or a MIDI shelf,
    je .ic                              ; the folder for the library
    cmp al, MSK_MIDI
    je .ic
    cmp al, MSK_MALL
    je .ic
    mov cl, MWI_FOLDER
    cmp al, MSK_LIB
    je .ic
    mov cl, ah
.ic:
    xor ch, ch
    mov si, cx
    shl si, 1
    mov dx, 2                           ; FULL: 12 rows in 16
    cmp byte [mw_lay], MWL_FULL
    jne .im
    mov si, [mwa_src_F + si]
    jmp short .idraw
.im:
    dec dx                              ; MID: 9 rows in 12
    mov si, [mwa_src_M + si]
.idraw:
    mov cx, 8
    call mw_bblit
    pop dx
    pop si
    mov cx, 24
    call mw_btext
    pop bx
    mov si, (R_SRC << 8) | R_INK
    cmp bl, [mw_src]
    jne .put
    mov si, (R_SEL << 8) | R_SELINK
.put:
    pop bx
    xor ax, ax
    mov cx, [mw_scells]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    mov dx, [mw_rp]
    mov bp, MWG_BST
    jmp mw_bput
.blank:
    pop bx
    xor ax, ax
    mov cx, [mw_scells]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    dec cx
    mov dx, bx
    add dx, [mw_rp]
    dec dx
    mov si, R_SRC
    call mw_rect
.out:
    ret

; =============================================================================
; THE SONG LIST - its column header, its rows, its bar
; =============================================================================
; --- mw_dhdr - the header: the four words (bold on the wide face), a divider
; between columns and a rule under them, one band over the bar's column too
mw_dhdr:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov ax, [mw_hh]
    call mw_bnew
    cmp byte [mw_lay], MWL_FULL         ; bold on the wide face only (mw_dsrc)
    jne .plain
    mov byte [mw_bold], 1
.plain:
    sub ax, 8
    shr ax, 1
    mov dx, ax                          ; DX = the words' y
    mov cx, 8
    mov si, mw_h_name
    call mw_btext
    mov ax, 2                           ; the columns mw_rowfmt writes: 1,
    mov si, mw_h_file                   ; nw+2, nw+16, nw+22
    call .word
    mov ax, 16
    mov si, mw_h_size
    call .word
    mov ax, 22
    mov si, mw_h_rate
    call .word
    mov ax, 2                           ; the dividers, in the gaps
    call .div
    mov ax, 15
    call .div
    mov ax, 21
    call .div
    mov ax, 30
    call .div
    mov ax, [mw_hh]                     ; the rule under them
    dec ax
    mov cx, MWG_BST
    mul cx
    add ax, mw_band
    mov di, ax
    push ds
    pop es
    shr cx, 1
    xor ax, ax
    rep stosw
    mov ax, [mw_lx]
    mov bx, [mw_hy]
    mov cx, MW_CW
    sub cx, ax
    mov dx, [mw_hh]
    mov si, (R_HEAD << 8) | R_HEADINK
    mov bp, MWG_BST
    call mw_bput
.out:
    ret
.word:                                  ; SI at cell nw + AX
    call .x
    mov cx, ax
    push dx
    call mw_btext
    pop dx
    ret
.div:                                   ; a one-pixel column at cell nw + AX,
    call .x                             ; minus 4
    sub ax, 4
    mov cl, al
    and cl, 7
    mov bl, 0x7F
    ror bl, cl                          ; BL = every bit but that pixel's
    mov cl, 3
    shr ax, cl
    add ax, mw_band
    mov di, ax
    mov cx, [mw_hh]
.dl:
    and [di], bl
    add di, MWG_BST
    loop .dl
    ret
.x:                                     ; AX = (nw + AX) * 8
    add ax, [mw_lcells]
    sub ax, 30
    shl ax, 1
    shl ax, 1
    shl ax, 1
    ret

mw_h_name:  db 'Name', 0
mw_h_file:  db 'File', 0
mw_h_size:  db 'Size', 0
mw_h_rate:  db 'Rating', 0

; --- mw_dlist - every visible row, what is under the last, and the bar ------
mw_dlist:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    xor di, di
.l:
    cmp di, [mw_rows]
    jae .tail
    call mw_drow
    inc di
    jmp short .l
.tail:
    mov ax, di
    mul word [mw_rp]
    add ax, [mw_ly]
    mov bx, ax
    mov ax, [mw_lx]
    mov cx, MW_SBX - 1
    mov dx, [mw_dy]
    dec dx
    mov si, R_ROW0
    call mw_rect
    call mw_dsbar
.out:
    ret

; --- mw_dsbar - the song list's bar, from the state ---------------------------
mw_dsbar:
    push bx
    call mw_sbset
    mov bx, mw_lsb
    call os88ui_sbar
    pop bx
    ret

; --- mw_drow - visible row DI: ONE band (the text, the stars, the compact
; face's leader) and one BLIT1, its stripe or the selection its pen ----------
; THE PER-ROW PAINTER, and so no wr_sv: it saves its own.
mw_drow:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    cmp byte [mw_hid], 0
    jne .out
    cmp di, [mw_rows]
    jae .out
    mov ax, di
    mul word [mw_rp]
    add ax, [mw_ly]
    mov bx, ax                          ; BX = y
    mov ax, di
    add ax, [mw_top]                    ; AX = the record
    mov si, (R_ROW0 << 8) | R_INK
    test al, 1
    jz .stripe
    mov si, (R_ROW1 << 8) | R_INK
.stripe:
    cmp ax, [mw_n]
    jae .blank
    cmp ax, [mw_sel]
    jne .fmt
    mov si, (R_SEL << 8) | R_SELINK
.fmt:
    push si
    push bx
    call mw_rowfmt                      ; mw_line, the rating left blank
.fmtd:
    push ax
    mov ax, [mw_rp]
    call mw_bnew
    sub ax, 8
    shr ax, 1
    mov dx, ax                          ; DX = the text's y in the band
    mov si, mw_line
    xor cx, cx
    call mw_btext
    pop ax
.texted:
    call mw_bstars
.starred:
    cmp byte [mw_lay], MWL_COMPACT
    jne .put
    call mw_bdots
.put:
    pop bx
    pop si
    mov ax, [mw_lx]
    mov cx, MW_SBX
    sub cx, ax
    mov dx, [mw_rp]
    mov bp, MWG_BST
    call mw_bput
    jmp short .out
.blank:
    mov cl, 8
    shr si, cl                          ; the stripe's ground, one fill
    mov ax, [mw_lx]
    mov cx, MW_SBX - 1
    mov dx, bx
    add dx, [mw_rp]
    dec dx
    call mw_rect
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_bstars - record AX's rating into the band at the Rating column: ONE
; strip of five stars, 0..10 -> 0..5 filled, half up; 0xFF (not rated) none.
; AX kept; BX CX DX SI DI ES spent
mw_bstars:
    push ax
    call mw_lrec
    mov al, [es:si+MR_RATE]
    cmp al, 10
    ja .r
    inc al
    shr al, 1                           ; AL = the filled ones
    xor ah, ah
    shl ax, 1
    mov bl, [mw_lay]
    xor bh, bh
    mov dl, [mw_styt + bx]
    xor dh, dh                          ; DX = the strip's y
    shl bx, 1
    mov si, [mw_sttab + bx]
    add si, ax
    mov si, [si]                        ; SI = the strip
    mov cx, [mw_lcells]
    sub cx, 8
    shl cx, 1
    shl cx, 1
    shl cx, 1                           ; CX = the column's x
    call mw_bblit
.r:
    pop ax
    ret

mw_sttab:   dw mwa_stars_F, mwa_stars_M, mwa_stars_C
mw_styt:    db (16 - MWA_STARH_F) / 2, (12 - MWA_STARH_M) / 2
            db (10 - MWA_STARH_C + 1) / 2

; --- mw_bblit - a byte-grid record (tools/os88mwart.py: db rows, bytes; then
; the rows, 1 = paper) ANDed into the band at x = CX (a multiple of 8), y =
; DX. Keeps DX; AX BX CX SI DI spent
mw_bblit:
    push dx
    mov ax, MWG_BST
    mul dx
    shr cx, 1
    shr cx, 1
    shr cx, 1
    add ax, cx
    add ax, mw_band
    mov di, ax
    cld
    lodsw
    mov bx, ax                          ; BL = rows, BH = bytes
    xor ch, ch
.row:
    push di
    mov cl, bh
.b:
    lodsb
    and [di], al
    inc di
    loop .b
    pop di
    add di, MWG_BST
    dec bl
    jnz .row
    pop dx
    ret

; --- mw_bdots - the compact face's dotted leader, from the title's end to
; the File column (on its baseline, band row 7). Spends BX SI
mw_bdots:
    mov bx, [mw_lcells]
    sub bx, 30                          ; BX = nw, the title's last cell
    mov si, bx
.b:
    cmp si, 1
    jb .r
    cmp byte [mw_line + si], ' '
    jne .e
    dec si
    jmp short .b
.e:
    inc si
    inc si                              ; a clear cell after the title
.d:
    cmp si, bx
    ja .r
    and byte [mw_band + 7 * MWG_BST + si], 0xDD
    inc si
    jmp short .d
.r:
    ret

; --- mw_rowfmt - record AX into mw_line, [mw_lcells] wide --------------------
; ' ' Name(nw) ' ' File(12) ' ' Size(5) '  ' and the Rating's cells left
; blank for mw_bstars, padded; nw = cells-30. Keeps every register.
mw_rowfmt:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call mw_lrec                        ; ES:SI = the record
    mov dx, [mw_lcells]
    sub dx, 30                          ; DX = nw
    mov di, mw_line
    mov byte [di], ' '
    inc di
    push si
    add si, MR_TITLE
    mov cx, dx
    call mw_fput
    pop si
    mov bx, mw_line + 2
    add bx, dx
    call mw_pad                         ; to the File column
    mov di, bx
    push si
    add si, MR_FILE
    mov cx, 12
    call mw_fput
    pop si
    add bx, 13
    call mw_pad
    mov di, bx                          ; --- the size, right-aligned in 5
    mov ax, [es:si+MR_KB]
    mov si, mw_s_kunk
    or ax, ax
    jz .kput
    cmp ax, 9999
    jbe .kok
    mov ax, 9999
.kok:
    mov cx, 4                           ; leading spaces: 4 less the digits
    cmp ax, 10
    jb .sp
    dec cx
    cmp ax, 100
    jb .sp
    dec cx
    cmp ax, 1000
    jb .sp
    dec cx
.sp:
    mov byte [di], ' '
    inc di
    loop .sp
    call wr_snum
    mov byte [di], 'K'
    inc di
    jmp short .kdone
.kput:
    call wr_sput                        ; (five cells: DI is past them)
.kdone:
    mov bx, mw_line
    add bx, [mw_lcells]
    call mw_pad
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; THE DETAIL STRIP - the full width: the ground at a paint, the 32x32 note
; (FULL, MID) in the title's colour, then its lines
; =============================================================================
mw_dstrip:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    xor ax, ax
    mov bx, [mw_dy]
    mov cx, MW_CW - 1
    mov dx, bx                          ; its top rule
    mov si, R_LINE
    call mw_rect
    inc bx
    mov dx, [mw_sy]
    dec dx
    mov si, R_STRIP
    call mw_rect
    cmp byte [mw_lay], MWL_COMPACT
    je .text
    push ds                             ; the note: its 128 bytes into the
    pop es                              ; band (stride 4), so mw_bput may
    mov si, mwa_note32                  ; turn it over
    mov di, mw_band
    mov cx, 64
    cld
    rep movsw
    mov ax, 8
    mov bx, [mw_dy]
    add bx, 2
    cmp byte [mw_lay], MWL_FULL
    jne .nm
    add bx, 10
.nm:
    mov cx, 32
    mov dx, cx
    mov bp, 4
    mov si, (R_STRIP << 8) | R_TITLE
    call mw_bput
.text:
    call mw_dstext
.out:
    ret

; --- mw_dstext - the strip's lines: FULL three, MID two, COMPACT one --------
mw_dstext:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    xor bp, bp                          ; BP = the line, 0..2
    cmp byte [mw_lay], MWL_COMPACT
    jne .strip
    call mw_dsline
    mov bx, MW_CDCELLS
    mov cx, 8
    mov dx, [mw_dy]
    add dx, 2
    mov ax, (R_STRIP << 8) | R_INK
    jmp mw_run
.strip:
    mov dx, [mw_dy]
    add dx, 5
    cmp byte [mw_lay], MWL_FULL
    jne .line
    add dx, 2
.line:
    push dx
    call mw_dsline                      ; mw_line = line BP, composed
    pop dx
    mov bx, MW_DCELLS
    mov cx, MW_DTX
    mov ax, (R_STRIP << 8) | R_INK
    or bp, bp
    jnz .ink
    mov al, R_TITLE                     ; the first line in the title's blue
.ink:
    call mw_run
    add dx, 14
    inc bp
    cmp bp, 2
    jb .line
    cmp byte [mw_lay], MWL_FULL
    jne .out
    cmp bp, 3
    jb .line
.out:
    ret

; --- mw_dsline - compose line BP of the strip into mw_line; DI = its end ----
; clobbers AX, BX, CX, SI, ES
mw_dsline:
    mov di, mw_line
    cmp byte [mw_nodrv], 0              ; --- no network (147.8)
    je .net
    mov bx, bp
    shl bx, 1
    mov si, [mw_ndf + bx]
    cmp byte [mw_lay], MWL_FULL
    je .say
    mov si, [mw_ndmid + bx]
    cmp byte [mw_lay], MWL_COMPACT
    jne .say
    mov si, mw_ndc
.say:
    jmp wr_sput
.net:
    mov ax, [mw_sel]
    cmp ax, [mw_n]
    jb .sel
    or bp, bp
    jnz .none
    mov si, mw_s_pick
    cmp word [mw_n], 0
    jne .say
    mov si, mw_s_type
    cmp byte [mw_src], MWS_SEARCH
    je .say
    cmp byte [mw_src], MWS_MSEARCH
    je .say
.none:
    mov byte [di], 0
    ret
.sel:
    cmp byte [mw_lib], 0
    je .store
    or bp, bp                           ; --- a LIBRARY file
    jnz .l2
    call mw_lrec
    add si, MR_FILE
    mov cx, 12
    jmp mw_fputz
.l2:
    cmp bp, 1
    jne .none
    mov si, mw_s_onlib
    jmp short .say
.store:
    cmp byte [mw_iok], 0
    jne .info
    or bp, bp                           ; --- the list's title; the MWI1 is
    jnz .wait                           ; on its way or has failed
    call mw_lrec
    add si, MR_TITLE
    mov cx, 31
    jmp mw_fputz
.wait:
    cmp bp, 1
    jne .none
    mov si, mw_s_ask
    cmp byte [mw_req], MQ_INFO
    jne .say
    cmp byte [wr_state], WS_FAIL
    jne .say
    mov si, [wr_msg]
    or si, si
    jnz .say
    mov si, mw_r_badinfo
    jmp .say
.info:
    mov es, [mw_lseg]                   ; --- the song (MWI1)
    mov si, MW_INFOOFF
    cmp byte [mw_lay], MWL_FULL
    jne .mid
    or bp, bp
    jnz .f2
    add si, MI_TITLE                    ; FULL 1: the title
    mov cx, 31
    jmp mw_fputz
.f2:
    cmp bp, 1
    jne .f3
    push si                             ; FULL 2: by artist - genre
    mov si, mw_s_bydash
    call wr_sput
    pop si
    call mw_iartist
    jmp mw_igenre
.f3:
    test byte [es:si+MI_FLAGS], MIF_MIDI
    jnz mw_imaker
    mov si, mw_s_chans                  ; FULL 3: N channels - NNNK - N
    call mw_ichans                      ; downloads (mw_ichans leads with
                                        ; ' - ', dropped below)
    call mw_isize
    mov si, mw_s_dash
    call wr_sput
    mov si, MW_INFOOFF
    mov ax, [es:si+MI_DLS]
    mov dx, [es:si+MI_DLS+2]
    call mw_dnum
    mov si, mw_s_dls
    call wr_sput
    jmp mw_dropdash
.mid:
    or bp, bp
    jnz .m2
    push si                             ; MID 1: title by artist
    add si, MI_TITLE
    mov cx, 31
    call mw_fput
    pop si
    mov byte [di], ' '
    inc di
    push si
    mov si, mw_s_bydash
    call wr_sput
    pop si
    jmp mw_iartist
.m2:
    test byte [es:si+MI_FLAGS], MIF_MIDI
    jnz mw_imaker
    call mw_igenre                      ; MID 2: genre - N ch - NNNK, each
    mov si, mw_s_ch                     ; piece led by ' - ' and the first
    call mw_ichans                      ; one's dropped (the downloads are
                                        ; FULL's third line, and 35 cells
    call mw_isize                       ; do not hold them here)
    jmp short mw_dropdash

; --- mw_imaker - a MIDI piece's line (147.12): 'LICENCE - Typeset by NAME',
; which its CC licence asks us to show with it
mw_imaker:
    mov si, MW_INFOOFF + MI_TEXT
    call .field
    mov si, mw_s_maker
    call wr_sput
    mov si, MW_INFOOFF + MI_TEXT + 32
    call .field
    mov byte [di], 0
    ret
.field:                                 ; 32 characters, space-padded
    mov cx, 32
    call mw_fput
.trim:
    cmp byte [di-1], ' '
    jne .r
    dec di
    cmp di, mw_line
    ja .trim
.r:
    ret

; --- mw_dropdash - a line composed at mw_line that begins with ' - ' loses
; it; DI (its end) moves with it
mw_dropdash:
    cmp word [mw_line], ' -'
    jne .r
    push si
    push di
    mov si, mw_line + 3
    mov di, mw_line
    call wr_sput
    pop di
    pop si
    sub di, 3
.r:
    ret

; --- the strip's pieces, out of the MWI1 at ES:MW_INFOOFF; DI advanced ------
mw_fputz:                               ; mw_fput and a NUL
    call mw_fput
    mov byte [di], 0
    ret
mw_iartist:
    push cx
    push si
    mov si, MW_INFOOFF + MI_ARTIST
    mov cx, 23
    call mw_fput
    pop si
    pop cx
    ret
mw_igenre:                              ; ' - genre', or nothing
    push cx
    push si
    mov si, MW_INFOOFF + MI_GENRE
    cmp byte [es:si], ' '
    jbe .no
    push si
    mov si, mw_s_dash
    call wr_sput
    pop si
    mov cx, 23
    call mw_fput
.no:
    pop si
    pop cx
    ret
mw_ichans:                              ; ' - N' and the suffix at SI -
    push ax                             ; or nothing: channels 0 is NOT
    push si                             ; KNOWN (147.3), not a count
    mov al, [es:MW_INFOOFF + MI_CHANS]
    xor ah, ah
    or ax, ax
    jz .out
    mov si, mw_s_dash
    call wr_sput
    call wr_snum
    pop si
    push si
    call wr_sput
.out:
    pop si
    pop ax
    ret
mw_isize:                               ; ' - NNNK', and the NUL
    push ax
    push dx
    push si
    mov si, mw_s_dash
    call wr_sput
    mov ax, [es:MW_INFOOFF + MI_SIZE]
    mov dx, [es:MW_INFOOFF + MI_SIZE + 2]
    call mw_kfig
    mov byte [di], 0
    pop si
    pop dx
    pop ax
    ret

mw_ndf:     dw mw_nd1, mw_nd2, mw_nd3
mw_ndmid:   dw mw_ndm1, mw_ndm2

; =============================================================================
; THE STATUS LINE - the band at a paint, then its run
; =============================================================================
mw_dstatus:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    xor ax, ax
    mov bx, [mw_sy]
    mov cx, MW_CW - 1
    mov dx, bx                          ; its top rule
    mov si, R_LINE
    call mw_rect
    inc bx
    mov dx, [mw_sy]
    add dx, [mw_sth]
    dec dx
    mov si, R_STAT
    call mw_rect
    call mw_dsttext
.out:
    ret

; --- mw_dsttext - 'N songs - page P of M' -----------------------------------
mw_dsttext:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov di, mw_line
    cmp byte [mw_nodrv], 0
    jne .draw0
    mov ax, [mw_n]
    cmp byte [mw_lib], 0
    jne .lib
    mov si, mw_s_nosongs
    cmp word [mw_pages], 0              ; no list understood
    je .say
    mov si, mw_s_pagec                  ; 'Page P of Q' - the whole result's
    mov ax, [mw_total]                  ; count first only when it is known
    or ax, ax                           ; (+10, 0 = not known: 147.3)
    jz .pg
    call mw_songs
    mov si, mw_s_page
.pg:
    call wr_sput
    mov ax, [mw_page]
    call wr_snum
    mov si, mw_s_of
    call wr_sput
    mov ax, [mw_pages]
    call wr_snum
    jmp short .draw
.lib:
    call mw_songs
    mov si, mw_s_ondisk
.say:
    call wr_sput
    jmp short .draw
.draw0:
    mov byte [di], 0
.draw:
    mov bx, 48                          ; 8..391, clear of the buttons
    mov cx, 8
    mov dx, [mw_sth]
    shr dx, 1
    add dx, [mw_sy]
    sub dx, 4                           ; centred in the layout's line
    mov ax, (R_STAT << 8) | R_INK
    call mw_run
.out:
    ret

; --- mw_songs - AX as 'N songs' / '1 song' ----------------------------------
mw_songs:
    call wr_snum
    mov si, mw_s_songs
    cmp ax, 1
    jne .p
    mov si, mw_s_song1
.p:
    jmp wr_sput

; =============================================================================
; THE BUTTONS - the predicate greys each (mwact.inc's mw_may), and a button
; whose greying did not move is not drawn again
; =============================================================================
mw_dbtns:
    call wr_sv
    call mw_menufix                     ; THE MENU FOLLOWS THE BUTTONS
    cmp byte [mw_hid], 0
    jne .out
    mov word [mw_btrec + OS88UI_BT_N], MWB_N    ; all seven live
    xor al, al                          ; THE ROUND DISK'S GLYPH moved (play
    cmp byte [mw_pst], PS_PLAY          ; <-> pause): its grey bit flipped
    jne .tg                             ; here reads as a change below, so it
    inc ax                              ; is drawn again
.tg:
    cmp al, [mw_tgl]
    je .tgok
    xor byte [mw_grey], 1 << MWB_TPLAY
.tgok:
    xor cx, cx                          ; CX = the button
    mov di, mw_btflg
    mov bx, mw_rects
.l:
    mov al, cl
    call mw_may
    mov ax, OS88UI_FILL
    mov dl, 0                           ; DL = this button's grey bit
    jc .grey
    cmp cl, MWB_FWD                     ; the transport: our disks
    ja .live
    or ax, OS88UI_OWN
    jmp short .live
.grey:
    cmp cl, MWB_FWD
    ja .gstd
    or ax, OS88UI_OWN
.gstd:
    or ax, OS88UI_DIS
    mov dl, 1
.live:
    mov [di], ax
    shl dl, cl
    mov dh, [mw_grey]
    mov al, 1
    shl al, cl
    cmp byte [mw_greyok], 0
    je .draw
    mov ah, dh
    xor ah, dl
    test ah, al
    jz .next                            ; unchanged: on the glass already
.draw:
    push bx
    mov bx, mw_btrec
    mov al, cl
    inc ax
    call os88ui_btn
    pop bx
.next:
    mov al, 1                           ; [mw_grey] bit CL = DL's
    shl al, cl
    not al
    and [mw_grey], al
    or [mw_grey], dl
    add bx, 8
    inc di
    inc di
    inc cx
    cmp cx, MWB_N
    jb .l
    mov byte [mw_greyok], 1
.out:
    ret

; =============================================================================
; mw_tpaint - a TRANSPORT DISK, os88ui's OWN painter (SPEC.md 13.8.10): the
; layout's disk (tools/os88mwart.py) in 16-wide tiles, each one
; OSAPI_ICON_DRAW of mask = the disk and data = its ring and the glyph - so
; the metal round it is never touched. Pressed: the selection's pen; greyed:
; the glyph a checkerboard. In: AX = 0..2, BX -> the screen rect, DI = the
; resolved flags; the lock held. Keeps every register.
; =============================================================================
mw_tpaint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    push ds
    pop es
    mov bp, ax                          ; BP = the disk
    xor ax, ax
    test di, OS88UI_DIS
    jz .nd
    mov ax, 0xAAAA
.nd:
    mov [mw_tdim], ax
    mov si, (R_FIELD << 8) | R_INK
    test di, OS88UI_DOWN
    jz .pn
    mov si, (R_SEL << 8) | R_SELINK
.pn:
    call mw_pen2
    mov [mw_tpen], ax
    mov cx, [bx]                        ; CX, DX = its corner
    mov dx, [bx+2]
    mov al, [mw_lay]
    mov ah, 3
    mul ah
    add ax, bp
    shl ax, 1
    mov bx, ax
    mov bx, [mw_gtab + bx]              ; BX = the glyph's tile rows
    cmp bp, MWB_TPLAY                   ; the round disk: || while a song
    jne .gl                             ; plays (147.11), as drawn
    mov byte [mw_tgl], 0
    cmp byte [mw_pst], PS_PLAY
    jne .gl
    mov byte [mw_tgl], 1
    mov bl, [mw_lay]
    xor bh, bh
    shl bx, 1
    mov bx, [mw_gpau + bx]
.gl:
    mov al, [mw_lay]
    xor ah, ah
    shl ax, 1
    mov si, ax
    mov si, [mw_dtab + si]              ; SI = the disk's tiles
    cld
    lodsb
    xor ah, ah
    mov bp, ax                          ; BP = how many
.tile:
    push cx
    push dx
    lodsb                               ; the tile's place in the disk
    xor ah, ah
    add cx, ax
    lodsb
    add dx, ax
    lodsb                               ; ...and its rows
    mov di, mw_icr
    mov byte [di], 1
    mov [di+1], al
    inc di
    inc di
    push cx
    mov cl, al
    xor ch, ch
    push cx
    rep movsw                           ; the MASK: the disk
    pop cx
.row:
    lodsw                               ; the DATA: the ring...
    push dx
    mov dx, [bx]                        ; ...and the glyph
    inc bx
    inc bx
    cmp word [mw_tdim], 0
    je .lit
    and dx, [mw_tdim]                   ; greyed: every other pixel, the
    rol word [mw_tdim], 1               ; next row the others
.lit:
    or ax, dx
    pop dx
    stosw
    loop .row
    pop cx
    push si
    push bx
    mov ax, [mw_tpen]
    call OSAPI_ICON_PEN
    mov si, mw_icr
    call OSAPI_ICON_DRAW
    pop bx
    pop si
    pop dx
    pop cx
    dec bp
    jnz .tile
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

mw_dtab:    dw mwa_disk_F, mwa_disk_M, mwa_disk_C
mw_gpau:    dw mwa_gpause_F, mwa_gpause_M, mwa_gpause_C
mw_gtab:    dw mwa_gprev_F, mwa_gplay_F, mwa_gnext_F
            dw mwa_gprev_M, mwa_gplay_M, mwa_gnext_M
            dw mwa_gprev_C, mwa_gplay_C, mwa_gnext_C
