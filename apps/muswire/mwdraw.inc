; =============================================================================
; os8088 - apps/muswire/mwdraw.inc - Music Wire's roles and painters
;                                    (SPEC.md 146.6)
;
; A painter is handed a ROLE, never a colour: [mw_th] is the colour table on
; a 4bpp (or deeper) display and the black-and-white one on a 1bpp display,
; picked from OSAPI_WM_DISPLAY at every paint. A role's byte is a colour
; 0..15, or 80h + a pattern (OSAPI_GFX_FILL_PAT) for the 1bpp metal.
;
; EVERY TEXT RUN IS ONE font_run OVER ITS OWN GROUND (SPEC.md 6.6), padded to
; its field's width, so a shorter value erases a longer one in the same call.
; A row is that run and one 2-row fill under it: each pixel once. A selection
; change repaints two rows; a fetch's progress repaints the LCD's bar delta.
; A full paint (W_PAINT, WF_OWNBG) lays the grounds first and may write a
; pixel twice; nothing incremental does.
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
MW_NROLES   equ 19

mw_tcol:                                ; COLOUR (SPEC.md 146.6)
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
    db CLGRAY                           ; R_SRCHD      STORE, GENRES, LIBRARY
    db CBLACK                           ; R_SRCHDINK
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

; =============================================================================
; W_PAINT - the whole content (WF_OWNBG: nothing laid first)
; in: SI = window; the lock held and the paint's region armed
; =============================================================================
mw_paint:
    call wr_sv
    mov byte [mw_hid], 0
    call mw_geom
    jc .out
    call wr_hire                        ; the worker, retried from every paint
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
    jmp mw_dsearch                      ; ...whose ret is ours
.compact:
    xor ax, ax                          ; the band, then the chooser and the
    xor bx, bx                          ; field, framed, and the LCD's line
    mov cx, MW_CW - 1
    mov dx, MW_CBARH - 1
    mov si, R_METAL
    call mw_rect
    mov ax, MW_CSTX1
    mov cx, MW_CSTX2
    call .box
    mov ax, MW_CSFX1
    mov cx, MW_CSFX2
    call .box
    mov ax, MW_CLX
    xor bx, bx
    mov cx, MW_CW - 1
    mov dx, MW_CBARH - 1
    mov si, R_LCDC
    call mw_rect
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
; has the keys. The last MW_SFCELLS-1 characters show when it is longer.
mw_dsearch:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov di, mw_line
    mov si, mw_query
    xor cx, cx
    mov cl, [mw_qlen]
    sub cx, MW_SFCELLS - 1
    jbe .all
    add si, cx                          ; the tail of a long query
.all:
    call wr_sput
    cmp byte [mw_focus], 0
    je .nc
    mov byte [di], '_'
    inc di
.nc:
    mov bx, MW_SFCELLS
    mov cx, MW_SFTX
    mov dx, MW_SFTY
    cmp byte [mw_lay], MWL_COMPACT
    jne .draw
    mov cx, MW_CSFX1 + 8
    mov dx, 3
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
    mov si, mw_s_store
    call wr_sput
    mov bl, [mw_src]
    xor bh, bh
    shl bx, 1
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
    mov dx, MW_LTY1
    mov si, mw_lcd1
    call mw_text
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
    mov si, mw_s_nonet                  ; --- no network (146.8)
    cmp byte [mw_nodrv], 0
    jne .r
    cmp byte [mw_dl], 0                 ; --- a download
    je .flight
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
    jnz .r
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
    cmp byte [mw_dl], 0
    je .have
    mov cx, [mw_gsize+1]                ; size >> 8 (<= 4096: MW_MAXGET)
    mov bx, [mw_gsize+2]                ; ...or a hostile one: past 16 bits
    or bh, bh                           ; of KB-ish units it is clamped
    jz .s16
    mov cx, 0xFFFF
.s16:
    or cx, cx
    jnz .sok
    inc cx
.sok:
    mov ax, [wr_got+1]                  ; got >> 8, clamped to the size
    mov bx, [wr_got+3]
    and bx, 0xFF
    jz .g16
    mov ax, cx
.g16:
    cmp ax, cx
    jbe .gok
    mov ax, cx
.gok:
    mov bx, MW_PBW
    mul bx                              ; DX:AX = got * 238 (got <= size)
    div cx                              ; AX <= 238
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
    mov cx, MW_RP
    mul cx
    add ax, MW_BARH
    mov bx, ax
    xor ax, ax
    mov cx, [mw_scells]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    dec cx
    mov dx, [mw_sy]
    dec dx
    mov si, R_SRC
    call mw_rect
    cmp byte [mw_sbar], 0
    je .out
    mov bx, mw_ssb
    call os88ui_sbar
.out:
    ret

; --- mw_dsrc - source row DI (visible); one run and the fill under it --------
mw_dsrc:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov ax, di
    mov cx, MW_RP
    mul cx
    add ax, MW_BARH
    mov dx, ax                          ; DX = y
    mov bx, di
    add bx, [mw_stop]
    mov di, mw_line
    cmp bx, MW_NSRC
    jae .blank
    mov ax, (R_SRC << 8) | R_INK
    mov si, bx
    shl si, 1
    cmp byte [mw_srck + si], MSK_HEAD
    jne .item
    mov ax, (R_SRCHD << 8) | R_SRCHDINK
    mov byte [di], ' '
    inc di
    jmp short .name
.item:
    cmp bl, [mw_src]
    jne .notsel
    mov ax, (R_SEL << 8) | R_SELINK
.notsel:
    mov word [di], '  '
    inc di
    inc di
.name:
    shl bx, 1
    mov si, [mw_srct + bx]
    call wr_sput
    jmp short .draw
.blank:
    mov ax, (R_SRC << 8) | R_INK
.draw:
    mov bx, [mw_scells]
    xor cx, cx
    call mw_run
    mov si, ax                          ; the 2 rows under it, its ground
    mov al, ah
    xor ah, ah
    xchg si, ax
    mov cx, bx
    shl cx, 1
    shl cx, 1
    shl cx, 1
    dec cx
    add dx, 8
    mov bx, dx
    inc dx
    xor ax, ax
    call mw_rect
.out:
    ret

; =============================================================================
; THE SONG LIST - its column header, its rows, its bar
; =============================================================================
mw_dhdr:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov bx, MW_CW                       ; the header runs over the bar too
    sub bx, [mw_lx]
    mov cl, 3
    shr bx, cl                          ; BX = its cells
    mov di, mw_line
    push bx
    add bx, di
    call mw_pad                         ; all spaces...
    pop bx
    mov dx, [mw_lcells]                 ; ...and the four words at the
    sub dx, 30                          ; columns mw_rowfmt writes:
    mov di, mw_line + 1                 ; 1, nw+2, nw+16, nw+22
    mov si, mw_h_name
    call .word
    mov di, mw_line + 2
    add di, dx
    mov si, mw_h_file
    call .word
    add di, 14
    mov si, mw_h_size
    call .word
    add di, 6
    mov si, mw_h_rate
    call .word
    mov si, mw_line
    mov cx, [mw_lx]
    mov dx, [mw_hy]
    mov ax, (R_HEAD << 8) | R_HEADINK
    call mw_text
    mov ax, cx                          ; and the two rows under it
    mov bx, dx
    add bx, 8
    mov cx, MW_CW - 1
    mov dx, bx
    inc dx
    mov si, R_HEAD
    call mw_rect
.out:
    ret
.word:                                  ; copy without its NUL
    push di
.wc:
    lodsb
    or al, al
    jz .wd
    mov [di], al
    inc di
    jmp short .wc
.wd:
    pop di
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
    mov cx, MW_RP
    mul cx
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

; --- mw_drow - visible row DI: one run and the fill under it -----------------
; THE PER-ROW PAINTER, and so no wr_sv: it saves its own.
mw_drow:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp byte [mw_hid], 0
    jne .out
    cmp di, [mw_rows]
    jae .out
    mov ax, di
    mov cx, MW_RP
    mul cx
    add ax, [mw_ly]
    mov dx, ax                          ; DX = y
    mov ax, di
    add ax, [mw_top]                    ; AX = the record
    mov si, R_ROW0
    test al, 1
    jz .stripe
    mov si, R_ROW1
.stripe:
    cmp ax, [mw_n]
    jae .blank
    push si
    call mw_rowfmt
    pop si
    mov bx, si
    mov bh, bl                          ; BH = the ground, BL = the ink
    mov bl, R_INK
    cmp ax, [mw_sel]
    jne .draw
    mov bx, (R_SEL << 8) | R_SELINK
.draw:
    mov ax, bx
    mov cx, [mw_lx]
    mov si, mw_line
    call mw_text
    mov bl, ah
    xor bh, bh
    mov si, bx                          ; the 2 rows under it
    mov ax, cx
    mov bx, dx
    add bx, 8
    mov dx, bx
    inc dx
    mov cx, MW_SBX - 1
    call mw_rect
    jmp short .out
.blank:
    mov bx, dx
    add dx, MW_RP - 1
    mov ax, [mw_lx]
    mov cx, MW_SBX - 1
    call mw_rect
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_rowfmt - record AX into mw_line, [mw_lcells] wide --------------------
; ' ' Name(nw) ' ' File(12) ' ' Size(5) '  ' Rating(5), padded; nw = cells-30.
; Keeps every register.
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
    push si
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
    pop si
    add bx, 5 + 2
    call mw_pad
    mov di, bx                          ; --- the rating, five stars
    mov al, [es:si+MR_RATE]
    cmp al, 10
    ja .norate                          ; 0xFF: not rated
    inc al
    shr al, 1                           ; 0..10 -> 0..5
    mov cx, 5
.st:
    mov byte [di], '*'
    or al, al
    jz .dot
    dec al
    jmp short .stn
.dot:
    mov byte [di], '.'
.stn:
    inc di
    loop .st
.norate:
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
; THE DETAIL STRIP (FULL, MID) - the ground at a paint, then its lines
; =============================================================================
mw_dstrip:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    cmp byte [mw_lay], MWL_COMPACT
    je .out
    mov ax, MW_SRCW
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
    call mw_dstext
.out:
    ret

; --- mw_dstext - the strip's lines (FULL three, MID two), or in COMPACT the
; status line, which carries the strip's one line there ----------------------
mw_dstext:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    cmp byte [mw_lay], MWL_COMPACT
    jne .strip
    jmp mw_dsttext
.strip:
    mov dx, [mw_dy]
    add dx, 6
    cmp byte [mw_lay], MWL_FULL
    je .y
    dec dx
.y:
    xor bp, bp                          ; BP = the line, 0..2
.line:
    push dx
    call mw_dsline                      ; mw_line = line BP, composed
    pop dx
    mov bx, MW_DCELLS
    mov cx, MW_DTX
    mov ax, (R_STRIP << 8) | R_INK
    call mw_run
    add dx, 12
    cmp byte [mw_lay], MWL_FULL
    je .f
    add dx, 2
.f:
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
    cmp byte [mw_nodrv], 0              ; --- no network (146.8)
    je .net
    mov bx, bp
    shl bx, 1
    mov si, [mw_ndf + bx]
    cmp byte [mw_lay], MWL_FULL
    je .say
    mov si, [mw_ndmid + bx]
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
    call mw_igenre                      ; MID 2: genre - N ch - NNNK, each
    mov si, mw_s_ch                     ; piece led by ' - ' and the first
    call mw_ichans                      ; one's dropped (the downloads are
                                        ; FULL's third line, and 35 cells
    call mw_isize                       ; do not hold them here)
    ; falls into mw_dropdash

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
    push si                             ; KNOWN (146.3), not a count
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
    mov dx, [mw_ch]
    dec dx
    mov si, R_STAT
    call mw_rect
    call mw_dsttext
.out:
    ret

; --- mw_dsttext - 'N songs - page P of M', or the compact face's detail ------
mw_dsttext:
    call wr_sv
    cmp byte [mw_hid], 0
    jne .out
    mov di, mw_line
    cmp byte [mw_lay], MWL_COMPACT
    jne .counts
    mov si, mw_ndc
    cmp byte [mw_nodrv], 0
    jne .say
    cmp byte [mw_iok], 0                ; the compact face's strip: by whom
    je .counts                          ; and how big, when it is known
    cmp byte [mw_lib], 0
    jne .counts
    mov ax, [mw_sel]
    cmp ax, [mw_n]
    jae .counts
    mov es, [mw_lseg]
    call mw_iartist
    mov si, mw_s_ch
    call mw_ichans
    call mw_isize
    jmp short .draw
.counts:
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
    or ax, ax                           ; (+10, 0 = not known: 146.3)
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
    mov bx, 48
    mov cx, 8
    cmp byte [mw_lay], MWL_COMPACT
    jne .x
    mov bx, 40                          ; 4..323, clear of the frame and
    mov cx, 4                           ; of Download at 336
.x:
    mov dx, [mw_sy]
    add dx, 3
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
    mov word [mw_btrec + OS88UI_BT_N], MWB_N    ; all seven live: the compact
                                        ; face parks its transport at MW_PARK
                                        ; instead (mw_brects)
    xor cx, cx                          ; CX = the button
    mov di, mw_btflg
    mov bx, mw_rects
.l:
    mov al, cl
    call mw_may
    mov ax, OS88UI_FILL
    mov dl, 0                           ; DL = this button's grey bit
    jnc .live
    or ax, OS88UI_DIS
    mov dl, 1
.live:
    mov [di], ax
    shl dl, cl
    mov dh, [mw_grey]
    mov al, 1
    shl al, cl
    cmp word [bx], MW_PARK
    je .next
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
