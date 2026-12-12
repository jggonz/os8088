; =============================================================================
; os8088 - apps/regulus/rrshlpg.inc - REGULUS RUN, SHL's PAGES
;
; (REGULUS-SPEC 15.8) A shell page is a TABLE OF ROWS and nothing
; else: a row names its y in the layout, its scale, its colours and its text
; (a string, or a routine that writes the line). The page is drawn ONCE when
; it opens - everything round the view black but the rows' own rectangles,
; the frame, then the rows - and afterwards `sh_pdraw` writes every row again
; into a line buffer and compares it, cell by cell, with what the card shows
; (the row's CACHE: its place, scale, characters and attributes): only the
; cells that changed are drawn, as RUNS of one attribute. A selection that
; moves redraws the two lines whose colours changed; a value redraws its own
; characters; a key that changes nothing draws nothing.
;
; A run is drawn by `sh_run` in one pass, opaque: the glyphs' offsets worked
; out once, then each of the eight glyph rows built ONCE into card bytes (a
; nibble table on CGA, an AND and an XOR on 1bpp, the scale by table) and
; written to every page that needs it, the scanlines walked through the banks
; by addition (no MUL a row). Two-page modes (VP's mode 0Dh, a lone Hercules)
; get the same bytes written twice: the pages are equal round the view, so
; one cache serves both.
;
; Included by rrshl.asm; it uses SHL's layout (L_*), colours (C_*) and bss.
; =============================================================================

; --- a ROW of a page (SHR_SIZE bytes; the page: dw -> its selection byte,
; db its flags (SHPF_*), then the rows, then db SH_NO) -------------------------
SHR_Y       equ 0                   ; db L_* of its y (0FFFFh there: none here)
SHR_P       equ 1                   ; db L_* of a db pitch (SH_NO: none)...
SHR_N       equ 2                   ; db ...y + SHR_N x the pitch
SHR_K       equ 3                   ; db SHK_*
SHR_A       equ 4                   ; db its attribute (SHA_*)
SHR_S       equ 5                   ; db L_* of its scale (db across, db down;
                                    ;    SH_NO: 1 x 1)
SHR_X       equ 6                   ; db L_* of its first cell (SH_NO: centred)
SHR_I       equ 7                   ; db a menu row's item (SHK_SEL)
SHR_T       equ 8                   ; dw a NUL-ended string, or a routine
SHR_SIZE    equ 10
SHK_FN      equ 1                   ; SHR_T writes the line (sh_lrow's contract)
SHK_SEL     equ 2                   ; the selected item: SHA_SEL, "< " " >"
SHK_GRID    equ 8                   ; (15.10) a FULL page's grid row: drawn as if
                                    ; it were blank cells in slot 0 (the
                                    ; opening blacked them), so only the cells
                                    ; that are not are drawn
SHK_BAR     equ 4                   ; (15.9) the row's BAND - its scanlines either
                                    ; side of its cells - is its attribute's
                                    ; paper, not black: a bar the width of
                                    ; the screen whatever its line's length
SH_NO       equ 0FFh
; a row's SCALE word (L_*): db across (1, 2, 4), db down - any, or (15.9)
; SH_TALL + n: a row n scanlines tall at 1 down, a glyph's last row
; repeated below it (n > 8) or its first n rows only (n < 8)
SH_TALL     equ 80h
SH_PAD      equ 40h                 ; (15.8.6) with SH_TALL: a PADDED row - its
                                    ; first scanline the paper (sh_run), the
                                    ; glyphs from the second; n under 40h
; a page's FLAGS: SHPF_MAP (15.9) - its attributes' low nibble is a COLOUR
; SLOT 0..15, each card's colours out of its map (rrtitle.py: CGA's, the
; Hercules', a VGA's, an EGA's); on mode 0Dh the colours are written plane
; by plane (sh_wpg). Its view frame is slot SHP_FRAME's ink
SHPF_MAP    equ 1
SHPF_FULL   equ 2                   ; (15.10) the whole screen the page's: no
                                    ; view, no frame - the screen black but
                                    ; its rows' (the grid rows' blank)
SHP_FRAME   equ 8
; an ATTRIBUTE: ink | paper x SHA_PAP | SHA_DIM (greyed, 18.22) | SHA_SKIP (a
; cell that is not the line's: the setup's bars)
SHA_PAP     equ 4
SHA_DIM     equ 10h
SHA_RAMP    equ 20h                 ; (15.9) the ink BY GLYPH ROW: the map's ramp
SHA_OWN     equ 40h                 ; (15.9) SHL's own glyph (a character under
                                    ; 80h: sh_own), or 80h up a TILE (the
                                    ; card's own format, a cell at the row's
                                    ; scale and height: sh_tile)
SHA_SKIP    equ 80h
SHA_SEL     equ TS_SEL              ; black on cyan (the slot: every
                                    ; SHK_SEL page is a SHPF_MAP page)
SH_LMAX     equ 64                  ; glyphs a line (the widest: SETUP's bar lines
                                    ; on Hercules, 59 - their bars SHA_SKIP)
SH_NLINE    equ 26                  ; rows a page (15.10: NEW RUN's 24 grid
                                    ; rows, its heading and foot bar)
; a row's CACHE: what the card shows of it
SHC_N       equ 0                   ; db glyphs (0: nothing)
SHC_V       equ 1                   ; db drawn
SHC_Y       equ 2                   ; dw
SHC_X       equ 4                   ; dw its first cell
SHC_S       equ 6                   ; dw its scale
SHC_G       equ 8                   ; db its band's colour (SHK_BAR's attribute;
                                    ; 0 black)
SHC_SIZE    equ 9                   ; (the head; the cells are its BODY:)
; a row's BODY (15.8.7): the characters, then the attributes - a page's
; bodies apart from the heads, a NEW RUN page's in NEW RUN's block
SHB_C       equ 0
SHB_A       equ SH_LMAX
SHB_SIZE    equ 2 * SH_LMAX
SH_NLRES    equ 15                  ; rows of a page that is not FULL (the
                                    ; title's 15): its bodies SHL's own

%macro SHPAGE 1-2 0                 ; a page: -> its selection's byte, flags
    dw %1
    db %2
 %assign shrows 0
 %assign shfull (%2) & SHPF_FULL
%endmacro
%macro SHROW 9                      ; y, pitch, n, kind, attr, scale, x, item, text
    db %1, %2, %3, %4, %5, %6, %7, %8
    dw %9
 %assign shrows shrows + 1
%endmacro
%macro SHEND 0
    db SH_NO
 %if shrows > SH_NLINE
  %error "a page of more rows than the cache (SH_NLINE)"
 %endif
 %if shfull == 0 && shrows > SH_NLRES
  %error "a page not FULL of more rows than SHL's bodies (SH_NLRES)"
 %endif
%endmacro

; =============================================================================
; the page
; =============================================================================

; sh_popen - SI -> a page: it opens. Round the view black but for its rows'
; rectangles, the view's frame, then every row (each pixel written once)
sh_popen:
    test byte [si + 2], SHPF_FULL   ; (15.10: a full page blacks them all)
    jnz .f
    push si                         ; (15.9) the last page's rows INSIDE the
    call sh_pgone                   ; view (the title's plate) go with it
    pop si
.f:
    mov [sh_page], si
    call sh_geom
    mov si, [sh_page]               ; (15.9) its colour map, if it has one
    mov al, [si + 2]
    call sh_pmap
    call sh_pplace
    mov si, [sh_page]
    test byte [si + 2], SHPF_FULL
    jz .v
    xor ax, ax                      ; (15.10) A FULL PAGE: the screen black
    mov dx, [G(RRG_SH)]             ; but its rows' - the grid rows' whole:
    call sh_band                    ; each is drawn in full, its blanks too
    jmp sh_pdraw                    ; (sh_line's FRESH grid row)
.v:
    mov ax, [G(RRG_VY)]             ; above the frame
    dec ax
    xchg ax, dx
    xor ax, ax
    call sh_band
    mov ax, [G(RRG_VY)]             ; beside the view and the frame
    dec ax
    mov cx, [G(RRG_VH)]
    inc cx
    inc cx
    xor dx, dx
    mov bx, [sh_vxc]
    dec bx
    push ax
    push cx
    call sh_fill
    pop cx
    pop ax
    mov dx, [sh_vxc]
    add dx, [sh_vwc]
    inc dx
    mov bx, [sh_cells]
    sub bx, dx
    call sh_fill
    mov ax, [G(RRG_VY)]             ; below
    add ax, [G(RRG_VH)]
    inc ax
    mov dx, [G(RRG_SH)]
    call sh_band
    call sh_frame1
;   (falls into sh_pdraw)

; sh_pdraw - the page's rows written again and compared: what changed drawn
sh_pdraw:
    mov si, [sh_page]
    lodsw
    mov [sh_psel], ax
    lodsb                           ; (the flags: a FULL page's bodies are
    mov dx, sh_cbod                 ; in NEW RUN's block, 15.8.7)
    test al, SHPF_FULL
    jz .b
    mov dx, sh_ncbod
.b:
    mov [sh_cb], dx
    mov bx, sh_cache
.l:
    cmp byte [si + SHR_Y], SH_NO
    je .x
    push si
    push bx
    mov bx, si
    mov byte [sh_lgrid], 0          ; (15.10: a grid row's sh_lrow sets it)
    call sh_lrow
    pop bx
    jc .n
    cmp byte [sh_vredo], 0          ; (15.9.1) a row INSIDE the view waits
    je .d                           ; until R3D has drawn every page with the
    mov ax, [sh_ly]                 ; page's own packet (sh_title's count):
    sub ax, [G(RRG_VY)]             ; what a page held before is gone then
    cmp ax, [G(RRG_VH)]
    jb .n
.d:
    push bx
    call sh_line
    pop bx
.n:
    pop si
    add si, SHR_SIZE
    add bx, SHC_SIZE
    add word [sh_cb], SHB_SIZE
    jmp short .l
.x:
    ret

; sh_pgone - (15.9) a page opens: the rows of the one on the card that lie
; INSIDE the view - art R3D never erases, nothing under it in COMPOSE -
; blacked on every page, unless the geometry changed (the view is then
; R3D's again). Nothing else of the last page needs it: the opening blacks
; everything round the view
sh_pgone:
    mov al, [G(RRG_GEN)]
    cmp al, [sh_gen]
    jne .x
    mov bx, sh_cache
.l:
    cmp bx, [sh_pend]
    jae .x
    cmp byte [bx + SHC_V], 0
    je .n
    mov al, [bx + SHC_S + 1]        ; a row that OVERLAPS the view: its end
    call sh_rh                      ; below the view's top...
    add ax, [bx + SHC_Y]
    cmp ax, [G(RRG_VY)]
    jbe .n
    mov ax, [bx + SHC_Y]            ; ...and its top above the view's end
    sub ax, [G(RRG_VY)]
    jl .in
    cmp ax, [G(RRG_VH)]
    jae .n
.in:
    mov ax, [bx + SHC_Y]
    mov dx, [bx + SHC_X]
    push bx
    call sh_oext                    ; CX = rows, DI = its last cell + 1
    mov byte [bx + SHC_V], 0
    mov bx, di
    sub bx, dx
    call sh_fill
    pop bx
.n:
    add bx, SHC_SIZE
    jmp short .l
.x:
    mov word [sh_pend], sh_cache    ; (none on the card now)
    ret

; sh_pplace - every row's place, scale and length into its cache, as not
; drawn (sh_band reads the rectangles; sh_line draws every cell)
sh_pplace:
    mov si, [sh_page]
    lodsw
    mov [sh_psel], ax
    inc si                          ; (the flags)
    mov bx, sh_cache
.l:
    cmp byte [si + SHR_Y], SH_NO
    je .x
    xor al, al                      ; (15.9) a bar: its band its paper
    test byte [si + SHR_K], SHK_BAR
    jz .g0
    mov al, [si + SHR_A]
.g0:
    test byte [si + SHR_K], SHK_GRID    ; (15.10) a grid row: its own (its
    jz .g                           ; margins drawn with it, sh_line)
    mov al, SH_NO
.g:
    mov [bx + SHC_G], al
    push si
    push bx
    mov bx, si
    call sh_lrow
    pop bx
    mov byte [bx + SHC_N], 0
    mov byte [bx + SHC_V], 0
    jc .n
    mov al, [sh_ln]
    mov [bx + SHC_N], al
    mov ax, [sh_ly]
    mov [bx + SHC_Y], ax
    mov ax, [sh_lx]
    mov [bx + SHC_X], ax
    mov ax, [sh_lsc]
    mov [bx + SHC_S], ax
.n:
    pop si
    add si, SHR_SIZE
    add bx, SHC_SIZE
    jmp short .l
.x:
    mov [sh_pend], bx               ; (the cache's last entry + 1)
    ret

; sh_band - rows AX..DX-1, the whole width: black, but for the rows'
; rectangles (sh_pplace's; a row's band is the full width but its cells)
sh_band:
    mov [sh_by1], dx
.l:
    cmp ax, [sh_by1]
    jae .x
    mov [sh_by], ax
    mov cx, [sh_by1]                ; the next row's top, or the band's end
    mov bx, sh_cache
.f:
    cmp bx, [sh_pend]
    jae .none
    cmp byte [bx + SHC_N], 0
    je .nf
    mov dx, [bx + SHC_Y]
    cmp dx, ax
    ja .below
    mov al, [bx + SHC_S + 1]        ; its rows: 8 x the scale down (or TALL)
    call sh_rh
    add ax, dx                      ; AX = its end
    cmp ax, [sh_by]
    ja .cover
    mov ax, [sh_by]
    jmp short .nf
.below:
    cmp dx, cx
    jae .nf
    mov cx, dx
.nf:
    add bx, SHC_SIZE
    jmp short .f
.none:                              ; no row here: black to CX
    sub cx, ax
    xor dx, dx
    mov bx, [sh_cells]
    push word [sh_by]
    push cx
    call sh_fill
    pop cx
    pop ax
    add ax, cx
    jmp short .l
.cover:                             ; a row's band: black either side of it
    cmp ax, [sh_by1]
    jbe .c1
    mov ax, [sh_by1]
.c1:
    cmp byte [bx + SHC_G], SH_NO    ; (15.10) a grid row: its band its own -
    jne .cv                         ; and the next row's, if it follows on,
    lea dx, [bx + SHC_SIZE]         ; without a search
    cmp dx, [sh_pend]
    jae .gl
    mov bx, dx
    cmp byte [bx + SHC_G], SH_NO
    jne .gl
    cmp ax, [bx + SHC_Y]
    jne .gl
    mov [sh_by], ax
    xchg ax, dx
    mov al, [bx + SHC_S + 1]
    call sh_rh
    add ax, dx
    jmp short .cover
.gl:
    jmp .l
.cv:
    mov cx, ax
    sub cx, [sh_by]                 ; CX = its rows here
    push ax                         ; (the end)
    mov al, [bx + SHC_G]            ; (15.9: a bar's band is its paper)
    call sh_fground
    mov al, [bx + SHC_S]            ; its cells: n x the scale across
    mul byte [bx + SHC_N]
    mov dx, [sh_cells]              ; DX = the cells right of it
    sub dx, ax
    sub dx, [bx + SHC_X]
    jg .c4
    xor dx, dx
.c4:
    push dx                         ; (the right's cells, if still to do)
    push bx
    push cx
    mov ax, [sh_by]
    mov bx, [bx + SHC_X]
    xor dx, dx
    call sh_fill                    ; left of it...
    pop cx
    pop bx
    pop bx
    mov dx, [sh_cells]
    sub dx, bx
    mov ax, [sh_by]
    call sh_fill                    ; ...and right (BX = 0: none)
.c2:
    xor al, al
    call sh_fground
    pop ax
    jmp .l
.x:
    ret

; sh_lrow - BX -> a row: its line written into sh_lc (characters) and sh_la
; (attributes), sh_ln glyphs, at sh_lx (cell) and sh_ly, scale sh_lsc. CF=1
; the row is not on this screen. A routine row (SHK_FN) is called with BX
; -> the row, AL = and sh_lat = its attribute, DI -> sh_lc: it appends its
; glyphs with sh_lstr, sh_lstrn, sh_lsp and a menu's sh_lopen,
; sh_lclose (ES = DS throughout), and may clobber anything but BP
sh_lrow:
    mov dl, [bx + SHR_Y]
    call sh_lfld
    cmp ax, 0FFFFh
    jne .on
    stc
    ret
.on:
    mov dl, [bx + SHR_P]
    cmp dl, SH_NO
    je .y
    xchg ax, cx
    call sh_lfld
    mul byte [bx + SHR_N]           ; the pitch (a db) times the multiple
    add ax, cx
.y:
    mov [sh_ly], ax
    mov ax, 0101h
    mov dl, [bx + SHR_S]
    cmp dl, SH_NO
    jne .sf
    test byte [bx + SHR_K], SHK_SEL | SHK_BAR   ; (15.8.6) a menu row or a
    jz .s                           ; bar at its own size: PADDED, 9 rows - a
    mov ah, SH_TALL | SH_PAD | 9    ; scanline of paper over the glyphs and
    jmp short .s                    ; one under
.sf:
    call sh_lfld
.s:
    mov [sh_lsc], ax
    mov ah, [sh_mrmx]               ; (15.10) a several-colour run's most
    cmp al, 2                       ; cells at this scale: half at 2 across
    jne .sm
    shr ah, 1
.sm:
    mov [sh_mrmr], ah
    mov al, [bx + SHR_A]
    mov byte [sh_lon], 0
    test byte [bx + SHR_K], SHK_SEL
    jz .a
    mov di, [sh_psel]
    mov dl, [di]
    cmp dl, [bx + SHR_I]
    jne .a
    mov al, SHA_SEL
    mov byte [sh_lon], 1
.a:
    mov [sh_lat], al
    push ds
    pop es
    cld
    mov di, sh_lc
    push bx
    test byte [bx + SHR_K], SHK_FN
    jnz .fn
    mov si, [bx + SHR_T]
    call sh_lstr
    jmp short .n
.fn:
    call [bx + SHR_T]
.n:
    pop bx
    sub di, sh_lc
    mov ax, di
    mov [sh_ln], al
    mov dl, [bx + SHR_X]
    cmp dl, SH_NO
    je .c
    call sh_lfld
    jmp short .x
.c:
    mul byte [sh_lsc]               ; centred: (cells - scale x glyphs) / 2
    mov dx, [sh_cells]
    sub dx, ax
    sar dx, 1
    xchg ax, dx
.x:
    mov [sh_lx], ax
    clc
    ret
; sh_lfld - DL = an L_* -> AX = the layout's word there. Keeps BX CX
sh_lfld:
    mov di, [sh_lay]
    xor dh, dh
    add di, dx
    mov ax, [di]
    ret

; the line's writers: AL = the attribute, DI -> the next glyph (sh_lc).
; sh_lstr - DS:SI NUL-ended; sh_lstrn - CX of DS:SI; sh_lsp - CX blanks;
; sh_lopen / sh_lclose - a menu value's "< " and " >" when the
; row is the selected item, else blanks, in the row's attribute
sh_lstr:
    mov ah, [si]
    or ah, ah
    jz sh_lx0
    inc si
    mov [di + SH_LMAX], al
    mov [di], ah
    inc di
    jmp short sh_lstr
sh_lstrn:
    jcxz sh_lx0
.l:
    mov ah, [si]
    inc si
    mov [di + SH_LMAX], al
    mov [di], ah
    inc di
    loop .l
sh_lx0:
    ret
sh_lsp:
    jcxz sh_lx0
    mov ah, ' '
.l:
    mov [di + SH_LMAX], al
    mov [di], ah
    inc di
    loop .l
    ret
sh_lopen:
    mov si, sh_s_lt
    jmp short sh_larr
sh_lclose:
    mov si, sh_s_gt
sh_larr:
    mov al, [sh_lat]
    cmp byte [sh_lon], 0
    jne .on
    mov si, sh_s_2sp
.on:
    mov cx, 2
    jmp short sh_lstrn

; sh_line - BX -> a row's cache, the line written (sh_lrow): every cell that
; differs from what the card shows drawn, in runs of one attribute; where
; the line moved or shrank the cells it left, black. The cache then is the line
sh_line:
    mov [sh_ce], bx
    mov byte [sh_lall], 1           ; every cell...
    cmp byte [bx + SHC_V], 0
    je .runs
    mov ax, [sh_ly]
    cmp ax, [bx + SHC_Y]
    jne .gone
    mov ax, [sh_lsc]
    cmp ax, [bx + SHC_S]
    jne .gone
    mov ax, [sh_lx]
    cmp ax, [bx + SHC_X]
    jne .ends
    mov al, [sh_ln]
    cmp al, [bx + SHC_N]
    jne .ends
    mov byte [sh_lall], 0           ; ...or those that changed: none, most
    push ds                         ; often (a key redraws one or two rows of
    pop es                          ; a page) - the characters and the
    xor ah, ah                      ; attributes compared whole, first
    mov dx, ax
    mov cx, ax
    mov si, sh_lc
    mov di, [sh_cb]
    cld
    repe cmpsb
    jne .runs
    mov cx, dx
    mov si, sh_la
    mov di, [sh_cb]
    add di, SHB_A
    repe cmpsb
    jne .runs
    ret

.gone:                              ; elsewhere now: the old cells black
    mov ax, [bx + SHC_Y]
    mov dx, [bx + SHC_X]
    call sh_oext                    ; CX = rows, DI = its last cell + 1
    mov bx, di
    sub bx, dx
    call sh_fill
    jmp short .runs
.ends:                              ; the same rows: the old cells outside the
    mov ax, [bx + SHC_Y]            ; new ones black
    mov dx, [bx + SHC_X]
    call sh_oext
    mov [sh_oe], di
    mov bx, [sh_lx]                 ; left of the new line
    sub bx, dx
    jle .e1
    push ax
    push cx
    call sh_fill
    pop cx
    pop ax
.e1:
    push ax
    mov al, [sh_lsc]                ; right of it
    mul byte [sh_ln]
    add ax, [sh_lx]
    xchg ax, dx                     ; DX = the new line's last cell + 1
    pop ax
    mov bx, [sh_oe]
    sub bx, dx
    jle .runs
    call sh_fill
.runs:
    cmp byte [sh_lgrid], 0          ; (15.10) a NEW RUN grid row: its panel
    je .r0                          ; edges' runs as lines first (a cache
    cmp byte [sh_lall], 0           ; that holds the row, only) - or, every
    jne .rf                         ; cell (a page opened), sh_lgrid stays 1:
    mov byte [sh_lgrid], 0          ; the row FRESH, below
    call sh_nedge
    jmp short .r0
.rf:                                ; FRESH: the cells either side of it its
    mov ax, [sh_lx]                 ; too - the first run's and the last's
    mov [sh_mml], ax                ; (sh_wml, sh_wmr), else filled at .done
    mov al, [sh_lsc]
    mul byte [sh_ln]
    add ax, [sh_lx]
    neg ax
    add ax, [sh_cells]
    mov [sh_mmr], ax
.r0:
    mov bx, [sh_cb]
    xor cx, cx                      ; CX = the glyph
.scan:
    cmp cl, [sh_ln]
    jae .done
    mov si, cx
    mov al, [sh_la + si]
    test al, SHA_SKIP
    jnz .skip
    cmp byte [sh_lall], 0
    jne .start
    cmp al, [bx + SHB_A + si]
    jne .start
    mov ah, [sh_lc + si]
    cmp ah, [bx + SHB_C + si]
    jne .start
.same:
    inc cx
    jmp short .scan
.start:                             ; a run of attribute AL from glyph CX
    mov dx, cx
    cmp byte [sh_lgrid], 0          ; (15.10) FRESH: every cell sh_mok takes,
    je .ext                         ; whatever its attribute, one run up to
    test al, SHA_SKIP               ; [sh_mrmr] - a grid row is one run,
    jnz .f0                         ; its blanks in it and its SKIP cells
    call sh_mok                     ; (the ship's window) blank in slot 0,
    jnc .ext                        ; black (sh_mrun) as the opening blacked
.f0:                                ; them before; the line's scale taken,
    mov al, [sh_mrmr]               ; only each cell's attribute asked, of
    mov bl, [sh_ln]                 ; the [sh_mrmr] - 1 after it at most
    sub bl, cl
    cmp al, bl
    jbe .f1
    mov al, bl
.f1:
    mov si, cx
    add si, sh_la + 1
    cbw
    xchg ax, cx
    dec cx
    jcxz .fe
.fx:
    lodsb
    test al, SHA_SKIP | SHA_RAMP | SHA_OWN
    jnz .fs
.fl:
    loop .fx
    jmp short .fe
.fs:
    test al, SHA_SKIP
    jnz .fl
    test al, SHA_RAMP
    jnz .fb
    test byte [si - 1 - SH_LMAX], 80h
    jz .fl
.fb:
    dec si                          ; (that one not in it)
.fe:
    mov cx, si
    sub cx, sh_la                   ; CX = the first not in it
    jmp .mr
.ext:
    inc cx
    cmp cl, [sh_ln]
    jae .ma
    mov si, cx
    cmp al, [sh_la + si]
    jne .ma                         ; (another attribute: another run - or
    cmp byte [sh_lall], 0           ; several colours, below)
    jne .ext
    cmp al, [bx + SHB_A + si]
    jne .ext
    mov ah, [sh_lc + si]
    cmp ah, [bx + SHB_C + si]
    jne .ext
.ma:                                ; (15.9.7) A RUN OF SEVERAL COLOURS
    cmp cl, [sh_ln]                 ; (sh_mrun) when the next cell is a
    jae .run                        ; changed one of another attribute that
    mov si, cx                      ; sh_mok takes, and so is every cell of
    mov ah, [sh_la + si]            ; this run, fewer than its most: the
    cmp ah, al                      ; stretch goes on. (Not one attribute
    je .run                         ; alone: sh_run0 is the cheaper there,
    cmp byte [sh_lall], 0           ; measured - 15.9.7)
    jne .m1
    cmp ah, [bx + SHB_A + si]
    jne .m1
    push ax
    mov ah, [sh_lc + si]
    cmp ah, [bx + SHB_C + si]
    pop ax
    je .run                         ; (an unchanged cell ended it)
.m1:
    push ax
    mov al, ah
    call sh_mok
    pop ax
    jnc .run
    sub si, dx
    xchg ax, si
    cmp al, [sh_mrmr]
    xchg ax, si
    jae .run
    mov si, cx
.m2:
    dec si
    call sh_mok
    jnc .run
    cmp si, dx
    ja .m2
.mx:                                ; SEVERAL attributes: every changed cell
    inc cx                          ; sh_mok takes, up to [sh_mrmx]
    cmp cl, [sh_ln]
    jae .mr
    mov ax, cx
    sub ax, dx
    cmp al, [sh_mrmr]
    jae .mr
    mov si, cx
    mov al, [sh_la + si]
    call sh_mok
    jnc .mr
    cmp byte [sh_lall], 0
    jne .mx
    cmp al, [bx + SHB_A + si]
    jne .mx
    mov ah, [sh_lc + si]
    cmp ah, [bx + SHB_C + si]
    jne .mx
.mr:
    mov al, SHA_SKIP                ; (sh_run: each cell's attribute its own)
.run:
    cmp byte [sh_lgrid], 0          ; (FRESH: a run of several colours from
    je .rn                          ; the first glyph, or to the last, takes
    cmp al, SHA_SKIP                ; the margin with it)
    jne .rn
    or dx, dx
    jnz .ra
    xor bx, bx
    xchg bx, [sh_mml]
    call .mb
    mov [sh_wml], bx
.ra:
    cmp cl, [sh_ln]
    jne .rn
    xor bx, bx
    xchg bx, [sh_mmr]
    call .mb
    mov [sh_wmr], bx
.rn:
    push cx
    sub cx, dx                      ; CX glyphs from DX
    mov si, dx
    add si, sh_lc
    mov bl, al
    mov al, [sh_lsc]
    mul dl
    add ax, [sh_lx]
    xchg ax, dx                     ; DX = its first cell
    mov ax, [sh_ly]
    call sh_run
    xor ax, ax
    mov [sh_wml], ax
    mov [sh_wmr], ax
    pop cx
    mov bx, [sh_cb]
    jmp .scan
.done:                              ; the cache is the line now
    cmp byte [sh_lgrid], 0          ; (FRESH: a margin no run took, filled)
    je .dn
    push bx
    mov bx, [sh_mml]
    xor dx, dx
    call .mf
    mov bx, [sh_mmr]
    mov dx, [sh_cells]
    sub dx, bx
    call .mf
    pop bx
.dn:
    mov bx, [sh_ce]
    mov al, [sh_ln]
    mov [bx + SHC_N], al
    mov byte [bx + SHC_V], 1
    mov ax, [sh_ly]
    mov [bx + SHC_Y], ax
    mov ax, [sh_lx]
    mov [bx + SHC_X], ax
    mov ax, [sh_lsc]
    mov [bx + SHC_S], ax
    push ds
    pop es
    cld
    mov cl, [sh_ln]                 ; (the characters, then the attributes:
    xor ch, ch                      ; past the first n, what the line's
    add cx, SHB_A                   ; buffer holds - never compared)
    mov di, [sh_cb]
    mov si, sh_lc
    rep movsb
    ret
.mf:                                ; BX cells from DX, the row's height: black
    mov al, [sh_lsc + 1]
    call sh_rh
    xchg ax, cx
    mov ax, [sh_ly]
    jmp sh_fill
.mb:                                ; BX cells -> card bytes
    cmp byte [sh_bpc], 1
    je .mbx
    shl bx, 1
.mbx:
    ret
.skip:                              ; SKIP: not the line's - but FRESH, in
    cmp byte [sh_lgrid], 0          ; the run (.start)
    je .same
    jmp .start

; sh_mok - (15.9.7) AL = glyph SI's attribute: CF = 1 when it may share a run
; of several colours - the line at 1 across, the cell not SKIP, not RAMP
; (its ink is the glyph row's) and not a TILE (sh_tile's own format). Keeps
; every register
sh_mok:
    cmp byte [sh_lsc], 1
    je .s1
    cmp byte [sh_lsc], 2            ; (15.10) or 2 across on a 1bpp card
    jne .n
    cmp byte [sh_bpc], 1
    jne .n
    cmp byte [sh_pmapd], 2
    je .n
.s1:
    test al, SHA_SKIP | SHA_RAMP
    jnz .n
    test al, SHA_OWN
    jz .y
    test byte [sh_lc + si], 80h
    jnz .n
.y:
    stc
    ret
.n:
    clc
    ret

; sh_oext - BX -> a cache entry: CX = its rows, DI = its last cell + 1.
; Keeps AX BX DX
sh_oext:
    push ax
    push dx
    mov al, [bx + SHC_S + 1]
    call sh_rh
    mov cx, ax
    mov al, [bx + SHC_S]
    mul byte [bx + SHC_N]
    add ax, [bx + SHC_X]
    xchg ax, di
    pop dx
    pop ax
    ret

; =============================================================================
; the card: a WALK down the scanlines from a place, by addition through the
; banks (1, 2 or 4 of 2000h), written on every page the mode has
; =============================================================================

; sh_wset - AX = a scanline, DX = a cell: the walk starts there. Keeps BX SI
sh_wset:
    push bx
    mov bx, ax
    and bx, [sh_bmask]
    mov cx, [sh_bmask]
    sub cx, bx
    mov [sh_wbk], cx                ; the banks after this one in its line
    push dx
    call sh_lineoff
    pop dx
    call sh_cellx
    mov [sh_wdi], di
    pop bx
    ret

; sh_wput - DS:SI -> CX card bytes at the walk, on every page; the walk a
; scanline on. sh_wput0 - the same, the walk left where it is. Keep SI CX
; BX DX. Clobber AX DI ES
sh_wput:
    call sh_wput0
;   (falls into sh_wnext)
; sh_wnext - the walk a scanline on. Clobbers AX DI
sh_wnext:
    mov di, [sh_wdi]
    add di, 2000h                   ; the next bank...
    dec word [sh_wbk]
    jns .x
    add di, [sh_wwrap]              ; ...or the first, a stride on
    mov ax, [sh_bmask]
    mov [sh_wbk], ax
.x:
    mov [sh_wdi], di
    ret
sh_wput0:
    RR_SNDPOLL                      ; (a scanline: the sound keeps time, 14.2)
    cmp byte [sh_pgon], 0           ; (15.9) mode 0Dh in colour: plane groups
    jne sh_wpg
    mov es, [G(RRG_VSEG)]
    call .cp
    mov ax, [G(RRG_VSEG1)]          ; a mode that flips: page 1 too (8.3)
    or ax, ax
    jz .x
    mov es, ax
.cp:
    mov di, [sh_wdi]
    push si
    push cx
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop cx
    pop si
.x:
    ret

; sh_poll - (15.10) RR_SNDPOLL, once for the writers. Keeps every register
sh_poll:
    RR_SNDPOLL
    ret

; sh_fill - AX = the first scanline, CX = scanlines, DX = the first cell, BX
; = cells (> 0 to do anything): black, on every page. Clobbers AX CX DX SI DI
sh_fill:
    or bx, bx
    jz .x
    jcxz .x
    push cx
    call sh_wset
    pop dx
    mov cx, bx
    cmp byte [sh_bpc], 1
    je .l
    shl cx, 1
.l:
    test dl, 7                      ; (the sound keeps time, 14.2: polled
    jnz .l0                         ; every 8th scanline, 15.10)
    call sh_poll
.l0:
    mov es, [G(RRG_VSEG)]
    call .z
    mov ax, [G(RRG_VSEG1)]
    or ax, ax
    jz .n
    mov es, ax
    call .z
.n:
    call sh_wnext
    dec dx
    jnz .l
.x:
    ret
.z:                                 ; (stored, not copied: no source read)
    mov di, [sh_wdi]
    push cx
    mov al, [sh_fbyte]              ; (black, or a bar's band: sh_fground)
    mov ah, al
    cmp byte [sh_fpl], 0
    jne .zp
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb
    pop cx
    ret
.zp:                                ; mode 0Dh: the paper's planes lit, the
    push dx                         ; others dark - two plane groups
    push di
    push cx
    mov dx, SH_SEQ
    mov al, 2
    mov ah, [sh_fpl]
    out dx, ax
    mov al, 0FFh
    rep stosb
    pop cx
    pop di
    push cx
    mov al, 2
    mov ah, [sh_fpl]
    not ah
    and ah, 0Fh
    out dx, ax
    xor al, al
    rep stosb
    mov ax, 0F02h                   ; (the sequencer at rest)
    out dx, ax
    pop cx
    pop dx
    pop cx
    ret

; =============================================================================
; A RUN OF GLYPHS: AX = the scanline, DX = the first cell, CX = glyphs (> 0),
; DS:SI -> them, BL = the attribute; the scale sh_lsc (1, 2 or 4 across, any
; down). Opaque, in one pass: each glyph row's card bytes made once and
; written to every page. Clobbers every register but DS
; =============================================================================
sh_run:
    test byte [sh_lsc + 1], SH_PAD  ; (15.8.6) A PADDED ROW: its first scanline
    jz sh_runq                      ; the run's paper - the same cells as
    push ax                         ; spaces, their attributes (SHL's own
    push dx                         ; glyphs and the ramp off), one scanline
    push cx                         ; - then the glyphs a scanline down at
    push si                         ; the height less one. The spaces are
    push bx                         ; not counted (15.8's counters: cells
    push ds                         ; drawn are the row's glyphs)
    pop es
    cld
    mov di, sh_padb
    push cx
    mov al, ' '
    rep stosb
    pop cx
    add si, SH_LMAX
    mov di, sh_padb + SH_LMAX
.pa:
    lodsb
    and al, ~(SHA_OWN | SHA_RAMP)
    stosb
    loop .pa
    and bl, ~(SHA_OWN | SHA_RAMP)
    mov si, sh_padb
    push word [sh_lsc]              ; (the row's scale, kept)
    mov byte [sh_lsc + 1], SH_TALL + 1
    mov bp, sp                      ; (the scale, BX SI CX DX AX on the stack)
    mov cx, [ss:bp + 6]
    mov dx, [ss:bp + 8]
    mov ax, [ss:bp + 10]
    push cx
    call sh_runq
    pop cx
    sub [sh_ncell], cx
    dec word [sh_nrun]
    pop ax                          ; THE GLYPHS: a scanline down, the height
    push ax                         ; less one, no pad
    and ah, 3Fh
    add ah, SH_TALL - 1
    mov [sh_lsc], ax
    pop bp                          ; (BP: the row's scale)
    pop bx
    pop si
    pop cx
    pop dx
    pop ax
    inc ax
    push bp
    call sh_runq
    pop word [sh_lsc]               ; (the row's scale as it was)
    ret
sh_runq:
    test bl, SHA_SKIP               ; (15.9.7) BL = SHA_SKIP: SEVERAL colours,
    jnz sh_mrun                     ; each cell's attribute at SI + SH_LMAX
    test bl, SHA_OWN                ; (15.9) SHL's own glyphs and tiles: a
    jz sh_run0                      ; cell at a time
    jmp sh_runown
sh_run0:
    add [sh_ncell], cx              ; (the counters a host reads: 15.8)
    inc word [sh_nrun]
    mov [sh_rn], cx
    push si
    call sh_wset
    pop si
    mov [sh_rdim], bl
    call sh_acol                    ; AL = the ink, AH = the paper (and mode
                                    ; 0Dh's planes, 15.9)
    mov word [sh_rx], 0FFh          ; (CGA: the mask unchanged before the table)
    cmp byte [sh_bpc], 1
    jne .cga
    neg al                          ; 1bpp: ink and paper lit or not; the
    sbb al, al                      ; row's byte is (glyph AND X) XOR P
    neg ah
    sbb ah, ah
    xor al, ah
    mov [sh_rx], ax                 ; (X, P)
    jmp short .go
.cga:
    call sh_cgatab                  ; CGA: a nibble's four pixels -> a card
.go:                                ; byte, the table made for these colours
    mov cx, [sh_rn]                 ; THE GLYPHS' OFFSETS, once a run
    mov di, sh_goff
    mov ax, [rr_ctx + RRC_TABLES]   ; (the kernel's, in TABLES; SHL's own:
    test byte [sh_rdim], SHA_OWN    ; sh_own, here - 15.9)
    jz .gs
    mov ax, ds
.gs:
    mov [sh_rseg], ax
    jnz .ow
.o:
    lodsb
    cmp al, 'a'                     ; lower case is upper case
    jb .u
    cmp al, 'z'
    ja .u
    sub al, 32
.u:
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .g
    mov al, '?' - RR_GLYPH_FIRST    ; anything else is ?
.g:
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, RR_GLYPH_OFF            ; (TABLES': 13.4)
    mov [di], ax
    inc di
    inc di
    loop .o
    jmp short .od
.ow:                                ; SHL's own: 8 bytes each at sh_own
    lodsb
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, sh_own
    mov [di], ax
    inc di
    inc di
    loop .ow
.od:
    mov ax, [sh_rn]                 ; card bytes a scanline
    mul byte [sh_lsc]
    mov [sh_rmb], ax
    mov word [sh_rr], 0
.row:                               ; GLYPH ROW sh_rr: BL = its AND, BH its XOR
    test byte [sh_rdim], SHA_RAMP   ; (15.9) the RAMP: this row's ink
    jz .nr
    call sh_ramp                    ; (ZF = 0: the row greyed, a 1bpp card's)
    jnz .dg
.nr:
    mov bl, 0FFh
    test byte [sh_rdim], SHA_DIM    ; GREYED (18.22): ANDed with a
    jz .nd                          ; checkerboard, 55h and AAh by turns - a
.dg:
    mov bl, 55h                     ; 1bpp card has no grey (SPEC.md 39.4)
    test byte [sh_rr], 1
    jz .nd
    mov bl, 0AAh
.nd:
    and bl, [sh_rx]
    mov bh, [sh_rx + 1]
    mov [sh_rand], bx
    mov al, bl                      ; (both, in both bytes of a word: .h2)
    mov ah, bl
    mov [sh_rand2], ax
    mov al, bh
    mov ah, bh
    mov [sh_rxor2], ax
    mov es, [sh_rseg]
    mov si, sh_goff
    mov di, sh_mrow
    mov cx, [sh_rn]
    mov dx, [sh_rr]
    cmp byte [sh_lsc], 2
    je .h2
    ja .h4
    cmp byte [sh_bpc], 1
    je .h1
    cmp bl, 0FFh
    jne .h1
    mov bx, [sh_cgap]               ; CGA, its own size, not greyed: the
.c1:                                ; glyph row through the nibble table
    lodsw                           ; straight into card bytes
    add ax, dx
    xchg ax, bp
    mov al, [es:bp]
    mov ah, al
    and ah, 0Fh
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    xlat
    xchg al, ah
    xlat
    xchg al, ah
    mov [di], ax
    inc di
    inc di
    loop .c1
    mov si, sh_mrow
    mov cx, [sh_rmb]
    shl cx, 1
    jmp .w
.h1:                                ; at its own size: a byte a glyph
    lodsw
    add ax, dx
    xchg ax, bp
    mov al, [es:bp]
    and al, bl
    xor al, bh
    mov [di], al
    inc di
    loop .h1
    jmp .put
.h2:                                ; twice across: two, a nibble's table each
    lodsw
    add ax, dx
    xchg ax, bp
    mov al, [es:bp]
    mov bl, al
    and bx, 0F0h
    shr bx, 1
    shr bx, 1
    shr bx, 1
    shr bx, 1
    mov ah, [sh_dbl + bx]
    and al, 0Fh
    mov bl, al
    mov al, [sh_dbl + bx]
    xchg al, ah                     ; (AL the left byte)
    and ax, [sh_rand2]
    xor ax, [sh_rxor2]
    mov [di], ax
    inc di
    inc di
    loop .h2
    jmp short .put
.h4:                                ; four times (Hercules' 4 x 3): each
    lodsw                           ; nibble doubled, and doubled again
    add ax, dx
    xchg ax, bp
    mov al, [es:bp]
    mov ah, al
    mov bl, al
    and bx, 0F0h
    shr bx, 1
    shr bx, 1
    shr bx, 1
    shr bx, 1
    mov al, [sh_dbl + bx]           ; the left nibble twice: a byte...
    call .q
    mov al, ah
    and al, 0Fh
    mov bl, al
    mov al, [sh_dbl + bx]           ; ...and the right's
    call .q
    loop .h4
    jmp short .put
.q:                                 ; AL -> its two nibbles twice: two
    push ax                         ; bytes (AH kept; BH is 0)
    mov bl, al
    and bl, 0Fh
    mov ah, [sh_dbl + bx]           ; (the right one, the second byte)
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    mov bl, al
    mov al, [sh_dbl + bx]
    and ax, [sh_rand2]
    xor ax, [sh_rxor2]
    mov [di], ax
    inc di
    inc di
    pop ax
    ret
.put:
    mov si, sh_mrow
    mov cx, [sh_rmb]
    cmp byte [sh_bpc], 1
    je .w
    mov di, sh_crow                 ; CGA: each byte two, through the table
    mov bx, [sh_cgap]
.cv:
    lodsb
    mov ah, al
    and ah, 0Fh
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    xlat
    xchg al, ah
    xlat
    xchg al, ah
    mov [di], ax
    inc di
    inc di
    loop .cv
    mov cx, [sh_rmb]
    shl cx, 1
    mov si, sh_crow
.w:
    mov dl, [sh_lsc + 1]            ; the glyph row, as many scanlines as the
    test dl, SH_TALL                ; scale down - or (15.9) a TALL row's: one,
    jz .wv                          ; the last row the rest, none past the end
    call sh_tallr
    jz .wz
.wv:
    call sh_wput
    dec dl
    jnz .wv
.wz:
    inc byte [sh_rr]
    cmp byte [sh_rr], 8
    jae .x
    jmp .row
.x:
    mov byte [sh_pgon], 0           ; (mode 0Dh's planes at rest after a run)
    ret

; =============================================================================
; A RUN OF SEVERAL COLOURS (15.9.7): sh_run with BL = SHA_SKIP - CX glyphs
; (1..[sh_mrmx]) at DS:SI, each with its own attribute at SI + SH_LMAX (none
; RAMP, none a tile: sh_mok), the scale 1 across (any down, or TALL). A cell
; at a time, its glyph's rows go STRAIGHT into card bytes through its own
; colours (made once for cells of one attribute in a row: sh_mcol) - CGA
; through its nibble table, 1bpp (AND X) XOR P - into sh_mo, a glyph row's
; bytes for the whole stretch every SH_MOS; then each row written once a
; scanline. Mode 0Dh in colour (15.10) keeps the glyph's own byte (greyed)
; and sh_wsr writes it once for every plane through the Set/Reset. A cell
; the last one's again (character and attribute) is a copy, a blank (' ') no
; glyph at all. The pixels are sh_run0's, cell for cell. Clobbers every
; register but DS
; =============================================================================
SH_MOS      equ 90                  ; sh_mo: a glyph row's card bytes (15.10: a
                                    ; grid row's 40 cells at once, its margins
                                    ; either side on Hercules)
sh_mrun:
    add [sh_ncell], cx              ; (the counters a host reads: 15.8)
    inc word [sh_nrun]
    mov [sh_rn], cx
    mov [sh_mn], cx
    push si
    call sh_wset
    pop si
    lea ax, [si + SH_LMAX]          ; (sh_wsrs: the attributes)
    mov [sh_mat], ax
    mov byte [sh_mlat], SHA_SKIP    ; (no colours made yet)
    mov al, [sh_lsc + 1]            ; the glyph rows it shows: 8, or a short
    mov ah, 8                       ; TALL row's
    test al, SH_TALL
    jz .nr
    and al, 3Fh
    cmp al, ah
    jae .nr
    mov ah, al
.nr:
    mov [sh_mnr], ah
    call .bpc                       ; a scanline's card bytes, once: the
    xchg ax, bx                     ; cells' (BX) and (15.10) a FRESH grid
    mul word [sh_rn]                ; row's margins (sh_line) - the walk that
    xchg ax, bx                     ; many bytes to the left, and sh_mo's
    mov ax, [sh_wml]                ; rows black there and after the cells:
    sub [sh_wdi], ax                ; one write
    add ax, sh_mo
    mov [sh_mdi], ax
    mov ax, [sh_wml]
    add ax, [sh_wmr]
    lea cx, [bx]
    add cx, ax
    mov [sh_mwn], cx
    or ax, ax
    jz .cell
    push ds
    pop es
    xor ax, ax
    mov di, sh_mo
    mov dl, 8
.pz:
    push di
    mov cx, [sh_wml]
    rep stosb
    add di, bx
    mov cx, [sh_wmr]
    rep stosb
    pop di
    add di, SH_MOS
    dec dl
    jnz .pz
.cell:
    push si
    mov bl, [si + SH_LMAX]          ; BL = its attribute, AL its character
    mov al, [si]
    cmp bl, [sh_mlat]               ; its colours: the last cell's, or made
    jne .cm
    cmp al, [sh_mlch]               ; (15.10) the last cell's character too:
    je .rp                          ; its bytes again
    jmp short .c
.cm:
    mov [sh_mlat], bl
    call sh_mcol
.c:
    mov al, [si]
    mov [sh_mlch], al
    xor ah, ah
    test bl, SHA_SKIP               ; (15.10: a FRESH row's SKIP cell, blank)
    jnz .bl
    test bl, SHA_OWN
    jz .k0
    mov dx, ds                      ; SHL's own: 8 bytes each at sh_own
    mov si, sh_own
    jmp short .gx
.k0:
    cmp al, ' '                     ; (15.10) a BLANK: every row the paper
    je .bl
.k:
    cmp al, 'a'                     ; the kernel's, in TABLES (13.4): lower
    jb .u                           ; case is upper case, anything else ?
    cmp al, 'z'
    ja .u
    sub al, 32
.u:
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .g
    mov al, '?' - RR_GLYPH_FIRST
.g:
    mov dx, [rr_ctx + RRC_TABLES]
    mov si, RR_GLYPH_OFF
.gx:
    mov es, dx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add si, ax                      ; ES:SI = its glyph
    mov dx, 0FFh                    ; DL = the row's mask, DH its turn: GREYED
    test bl, SHA_DIM                ; (18.22) 55h and AAh by turns
    jz .d
    mov dx, 0FF55h
.d:
    mov di, [sh_mdi]
    mov ch, [sh_mnr]                ; CH = the rows, CL = 4 (a nibble's shift)
    mov cl, 4
    mov bx, [sh_mcur]               ; (CGA: the table; 1bpp: X, P)
    cmp byte [sh_bpc], 1
    je .h
.cg:                                ; CGA: a nibble's four pixels a byte
    mov al, [es:si]
    inc si
    and al, dl
    xor dl, dh
    mov ah, al
    and ah, 0Fh
    shr al, cl
    xlat
    xchg al, ah
    xlat
    xchg al, ah
    mov [di], ax
    add di, SH_MOS
    dec ch
    jnz .cg
    add word [sh_mdi], 2
    jmp .nx
.h:                                 ; 1bpp: (glyph AND X) XOR P
    cmp byte [sh_lsc], 2
    je .h2
    cmp dx, 00FFh                   ; (not greyed, X FFh, P 0 - mode 0Dh's
    jne .h1                         ; always - the glyph's own bytes)
    cmp bx, dx
    jne .h1
.h1f:
    mov al, [es:si]
    inc si
    mov [di], al
    add di, SH_MOS
    dec ch
    jnz .h1f
    jmp short .n1
.h1:
    mov al, [es:si]
    inc si
    and al, dl
    xor dl, dh
    and al, bl
    xor al, bh
    mov [di], al
    add di, SH_MOS
    dec ch
    jnz .h1
    jmp short .n1
.h2:                                ; (15.10) twice across: each nibble
    and dl, bl                      ; doubled (sh_dbl), two bytes; X in the
    and dh, bl                      ; grey's mask (greyed after the doubling,
    mov al, bh                      ; as sh_run0), P in BP's two bytes
    mov ah, bh
    push bp
    xchg ax, bp
    mov bx, sh_dbl
    cmp dx, 00FFh                   ; (not greyed, X FFh, P 0: the doubling
    jne .h2l                        ; alone)
    or bp, bp
    jnz .h2l
.h2f:
    mov al, [es:si]
    inc si
    mov ah, al
    and al, 0Fh
    xlat
    xchg al, ah
    shr al, cl
    xlat
    mov [di], ax
    add di, SH_MOS
    dec ch
    jnz .h2f
    jmp short .h2x
.h2l:
    mov al, [es:si]
    inc si
    mov ah, al
    and al, 0Fh
    xlat
    xchg al, ah
    shr al, cl
    xlat                            ; (AL the left byte)
    and al, dl
    and ah, dl
    xor dl, dh
    xor ax, bp
    mov [di], ax
    add di, SH_MOS
    dec ch
    jnz .h2l
.h2x:
    pop bp
    add word [sh_mdi], 2
    jmp short .nx
.n1:
    inc word [sh_mdi]
.nx:
    pop si
    inc si
    dec word [sh_mn]
    jnz .cell
    cmp byte [sh_pmapd], 2          ; (mode 0Dh in colour: its stretches)
    jne .sc
    call sh_wsrs
.sc:
    mov word [sh_rr], 0             ; THE SCANLINES, a glyph row at a time
    mov si, sh_mo
.row:
    mov dl, [sh_lsc + 1]            ; the scale down, or a TALL row's
    test dl, SH_TALL
    jz .b
    call sh_tallr
    jz .nrow
.b:
    cmp byte [sh_pmapd], 2
    je .pw
    mov cx, [sh_mwn]
.wl:
    call sh_wput
    dec dl
    jnz .wl
    jmp short .nrow
.pw:
    call sh_wsr
    call sh_wnext
    dec dl
    jnz .pw
.nrow:
    add si, SH_MOS
    inc byte [sh_rr]
    mov al, [sh_rr]
    cmp al, [sh_mnr]
    jb .row
    ret
.bl:                                ; a blank: the glyph is 0, so every row is
    mov di, [sh_mdi]                ; the attribute's P (no conversion)
    mov cl, [sh_mnr]
    xor ch, ch
    mov bx, [sh_mcur]
    mov al, bh                      ; 1bpp: P
    cmp byte [sh_bpc], 1
    je .b1
    mov al, [bx]                    ; CGA: the table's for a nibble of 0
    jmp short .b2
.b1:
    cmp byte [sh_lsc], 2
    je .b2
.b1l:
    mov [di], al
    add di, SH_MOS
    loop .b1l
    jmp .n1
.b2:
    mov ah, al
.b2l:
    mov [di], ax
    add di, SH_MOS
    loop .b2l
    add word [sh_mdi], 2
    jmp .nx
.rp:                                ; (15.10) the last cell's bytes again, and
    mov dx, 1                       ; every cell after it that is the same:
.rk:                                ; DX of them, each glyph row's copied
    cmp dx, [sh_mn]                 ; forward over itself
    jae .rc
    mov di, si
    add di, dx
    cmp al, [di]
    jne .rc
    cmp bl, [di + SH_LMAX]
    jne .rc
    inc dx
    jmp short .rk
.rc:
    pop si
    add si, dx
    dec si
    push si                         ; (.nx: the last of them)
    sub [sh_mn], dx
    inc word [sh_mn]
    push ds
    pop es
    mov di, [sh_mdi]
    call .bpc
    mov cl, [sh_mnr]
    xor ch, ch
.rr:
    push cx
    push di
    mov si, di
    sub si, bx
    mov cx, dx
    cmp bl, 1
    je .rb
    rep movsw
    jmp short .rz
.rb:
    rep movsb
.rz:
    pop di
    pop cx
    add di, SH_MOS
    loop .rr
    xchg ax, dx
    mul bl
    add [sh_mdi], ax
    jmp .nx
.bpc:                               ; BX = card bytes a cell
    mov bx, 1
    cmp byte [sh_bpc], 1
    jne .bp2
    cmp byte [sh_lsc], 2
    jne .bp1
.bp2:
    inc bx
.bp1:
    ret

; sh_mcol - BL = an attribute: its colours into sh_mcur as sh_mrun takes
; them - CGA its nibble table (sh_cgatab), 1bpp X and P, mode 0Dh in colour
; the glyph's own byte (X FFh, P 0: sh_wsr colours it). Keeps SI, DI, BP
sh_mcol:
    push bx
    mov ax, 00FFh
    cmp byte [sh_pmapd], 2
    je .x
    call sh_acol                    ; AL = the ink, AH = the paper
    cmp byte [sh_bpc], 1
    je .h
    call sh_cgatab
    mov ax, [sh_cgap]
    jmp short .x
.h:
    neg al
    sbb al, al
    neg ah
    sbb ah, ah
    xor al, ah
.x:
    mov [sh_mcur], ax
    pop bx
    ret

; sh_wsrs - (15.10) mode 0Dh in colour: sh_mrun's cells cut into STRETCHES
; that one Set/Reset writes - cells of one colour pair (the map's byte, ink |
; paper << 4), a blank (' ', its byte 0: the paper alone) joining any of the
; same paper, a stretch of blanks the colours of the cell after it - each
; stretch's length, the planes the Set/Reset sets and its value, and its
; complement's planes (those the paper lights and the ink does not: the
; byte inverted, a second write: SH_SRC the map mask of the first) at its
; first cell in SH_SRL, SH_SRE, SH_SRV and SH_SRC (the halves of sh_mo's
; rows mode 0Dh leaves: a byte a cell)
SH_SRL      equ sh_mo + SH_MOS / 2
SH_SRE      equ SH_SRL + SH_MOS
SH_SRV      equ SH_SRE + SH_MOS
SH_SRC      equ SH_SRV + SH_MOS
sh_wsrs:
    mov si, [sh_mat]
    xor bx, bx
.s:
    cmp bx, [sh_rn]
    jae .x
    mov di, bx                      ; DI = its first cell, AH its colours,
    call .k                         ; DL 1 while it is blanks only, CH an
    mov ah, al                      ; attribute of those colours
    mov dl, dh
    mov ch, [si + bx]
.e:
    inc bx
    cmp bx, [sh_rn]
    jae .w
    mov al, [si + bx]               ; (that attribute, not blanks only: in)
    cmp al, ch
    jne .e0
    or dl, dl
    jz .e
.e0:
    call .k
    cmp al, ah
    jne .d
    and dl, dh                      ; (a glyph in it: not blanks only now)
    jmp short .e
.d:
    xor al, ah
    test al, 0F0h                   ; (another paper: a new stretch)
    jnz .w
    xor al, ah
    or dh, dh                       ; a blank joins it...
    jnz .e
    or dl, dl                       ; ...or blanks take the colours after them
    jz .w
    mov ah, al
    mov dl, 0
    mov ch, [si + bx]
    jmp short .e
.w:
    mov al, bl
    mov cx, di
    sub al, cl
    mov [SH_SRL + di], al
    mov al, ah                      ; (AH = ink | paper << 4)
    mov cl, 4
    shr ah, cl                      ; AH = P
    and al, 0Fh                     ; AL = I
    mov dl, al
    and dl, ah
    mov [SH_SRV + di], dl           ; I & P: the Set/Reset's value
    mov dl, al
    not dl
    and dl, ah
    xor dl, 0Fh
    mov [SH_SRC + di], dl           ; ~(~I & P): every plane but the
                                    ; complement's (0Fh: none)
    xor al, ah
    xor al, 0Fh
    mov [SH_SRE + di], al           ; ~(I ^ P): the planes it sets
    jmp short .s
.x:
    ret
.k:                                 ; cell BX: AL = its colours, DH = 1 a blank
    mov al, [si + bx]
    mov dh, 1
    test al, SHA_SKIP
    jnz .k1
    dec dh
    test al, SHA_OWN
    jnz .k1
    cmp byte [si + bx - SH_LMAX], ' '
    jne .k1
    inc dh
.k1:
    push bx
    mov bl, al
    and bx, 0Fh
    add bx, [sh_cmap]
    mov al, [bx]
    pop bx
    ret

; sh_wsr - (15.10) mode 0Dh in colour: DS:SI -> [sh_rn] glyph bytes (one a
; cell, greyed) at the walk, on every page, a stretch at a time (sh_wsrs)
; written ONCE for all four planes: the Set/Reset makes the planes the ink
; and paper both light (FFh) or both leave dark (0), the glyph's byte goes to
; those only the ink lights; the complement's planes take the byte inverted,
; a second write. Then the controller and the sequencer at rest. Keeps SI BX
; DX. Clobbers AX CX DI ES
sh_wsr:
    call sh_poll                    ; (a scanline: the sound keeps time, 14.2)
    push dx
    push bx
    push bp
    mov bp, [G(RRG_VSEG1)]          ; (page 1, or 0)
    xor bx, bx                      ; BX = the stretch's first cell
.s:
    mov dx, SH_GC
    mov ah, [SH_SRE + bx]
    mov al, 1
    out dx, ax
    mov ah, [SH_SRV + bx]
    dec ax                          ; (AL 0: the Set/Reset)
    out dx, ax
    mov dl, SH_SEQ & 0FFh
    mov ah, [SH_SRC + bx]
    mov al, 2
    out dx, ax
    mov cl, [SH_SRL + bx]
    xor ch, ch
    call .pg
    cmp ah, 0Fh
    je .n
    not ah                          ; the complement: its planes, the byte
    and ah, 0Fh                     ; inverted (in sh_mo, and back)
    out dx, ax
    mov dl, SH_GC & 0FFh
    mov ax, 0001h
    out dx, ax
    call .nt
    call .pg
    call .nt
.n:
    add bx, cx
    cmp bx, [sh_rn]
    jb .s
    mov dl, SH_GC & 0FFh            ; (at rest)
    mov ax, 0001h
    out dx, ax
    xor ax, ax
    out dx, ax
    mov dl, SH_SEQ & 0FFh
    mov ax, 0F02h
    out dx, ax
    pop bp
    pop bx
    pop dx
    ret
.nt:
    push si
    push cx
    add si, bx
.nl:
    not byte [si]
    inc si
    loop .nl
    pop cx
    pop si
    ret
.pg:                                ; CX bytes from SI + BX to the walk + BX,
    mov es, [G(RRG_VSEG)]           ; on every page. Keeps AX BX CX SI DX
    push si
    push cx
    add si, bx
    mov di, [sh_wdi]
    add di, bx
    rep movsb
    pop cx
    pop si
    or bp, bp
    jz .px
    push si
    push cx
    add si, bx
    mov di, [sh_wdi]
    add di, bx
    mov es, bp
    rep movsb
    pop cx
    pop si
.px:
    ret

; =============================================================================
; two inks and a paper; =============================================================================
; two inks and a paper (the bars, the frame): sh_cvt - DS:SI -> CX ink-mask
; bytes, BP -> the second ink's (0: none) -> DS:DI card bytes, CX of them.
; Each pixel is the ink where the first is set, else the second ink where
; the second is, else the paper (sh_col, sh_mask1: their FILLS - a lit byte
; on 1bpp, the colour in every pixel of a CGA byte); on CGA each mask nibble
; is doubled into a byte by sh_dbl first. Clobbers AX BX DX SI
; =============================================================================
sh_cvt:
    push di
    push cx
    xor bx, bx
.cell:
    lodsb                           ; AL = the ink mask
    xor ah, ah
    or bp, bp
    jz .nb
    mov ah, [ds:bp]                 ; AH = the second's
    inc bp
.nb:
    cmp byte [sh_bpc], 1
    jne .two
    call .f
    mov [di], al
    inc di
    loop .cell
    jmp short .x
.two:                               ; CGA: the left nibbles' byte...
    push ax
    mov bl, al
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shr bl, 1
    mov dl, [sh_dbl + bx]
    mov bl, ah
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shr bl, 1
    mov ah, [sh_dbl + bx]
    mov al, dl
    call .f
    mov [di], al
    pop ax                          ; ...and the right's
    mov bl, al
    and bl, 0Fh
    mov dl, [sh_dbl + bx]
    mov bl, ah
    and bl, 0Fh
    mov ah, [sh_dbl + bx]
    mov al, dl
    call .f
    mov [di + 1], al
    inc di
    inc di
    loop .cell
.x:
    pop cx
    pop di
    cmp byte [sh_bpc], 1
    je .y
    shl cx, 1
.y:
    ret
.f:                                 ; AL = A, AH = B -> AL:
    mov dl, al                      ; (A & I) | (~A & B & I2) | (~(A|B) & P)
    and dl, [sh_mi]
    mov dh, al
    not dh
    and dh, ah
    and dh, [sh_mi2]
    or dl, dh
    or al, ah
    not al
    and al, [sh_mp]
    or al, dl
    ret

; sh_put - one scanline: AX = y, DX = the first cell, CX = cells, SI -> the
; ink mask, BP -> the second's (0: none), on every page. Clobbers all but DS
sh_put:
    push cx
    push si
    call sh_wset
    pop si
    pop cx
    mov di, sh_crow
    call sh_cvt
    mov si, sh_crow
    jmp sh_wput

; sh_frame1 - a one-pixel frame in C_HI just outside the view
sh_frame1:
    mov bl, SHP_FRAME               ; (a page with a map: its frame slot's ink,
    mov ax, C_HI                    ; 15.9)
    cmp byte [sh_pmapd], 0
    je .c
    call sh_acol
    mov ah, 0
.c:
    call sh_col
    push ds
    pop es
    mov di, sh_ba
    mov al, 01h
    stosb
    mov cx, [sh_vwc]
    mov al, 0FFh
    rep stosb
    mov al, 80h
    stosb
    mov ax, [G(RRG_VY)]
    dec ax
    call .hl
    mov ax, [G(RRG_VY)]
    add ax, [G(RRG_VH)]
    call .hl
    mov si, sh_f01                  ; the sides: their two card cells made
    mov di, sh_crow                 ; once...
    mov cx, 1
    xor bp, bp
    call sh_cvt
    mov si, sh_f80
    mov di, sh_crow + 2
    mov cx, 1
    call sh_cvt
    mov ax, [G(RRG_VY)]             ; ...and a scanline a step down
    mov dx, [sh_vxc]
    dec dx
    call sh_wset
    mov ax, [sh_vwc]                ; (the right side's offset from the left)
    inc ax
    cmp byte [sh_bpc], 1
    je .o
    shl ax, 1
.o:
    mov bx, ax
    mov dx, [G(RRG_VH)]
    mov cl, [sh_bpc]                ; (card bytes a cell)
    xor ch, ch
.sd:
    mov si, sh_crow
    call sh_wput0
    add [sh_wdi], bx
    mov si, sh_crow + 2
    call sh_wput0
    sub [sh_wdi], bx
    call sh_wnext
    dec dx
    jnz .sd
    mov byte [sh_pgon], 0
    ret
.hl:
    mov dx, [sh_vxc]
    dec dx
    mov cx, [sh_vwc]
    inc cx
    inc cx
    mov si, sh_ba
    xor bp, bp
    jmp sh_put

; =============================================================================
; THE COLOURS (15.9). sh_pmap - AL = a page's flags: its map, or none.
; sh_acol - BL = an attribute -> AL = the ink, AH = the paper as the
; drawing takes them (CGA 0..3; 1bpp lit or not); on mode 0Dh with a map,
; the run's PLANE GROUPS made (sh_pgset) and AL = lit, AH = 0, so the row's
; bytes are the glyph's own mask. Keeps BX, SI
; =============================================================================
SH_SEQ      equ 3C4h                ; the sequencer's index port (2: the map mask)
SH_GC       equ 3CEh                ; the graphics controller's (0: the Set/Reset,
                                    ; 1: its enable)
sh_pmap:
    mov byte [sh_pmapd], 0
    mov byte [sh_pgon], 0
    push ax
    call .x0
    pop ax
    mov ah, SH_MOS / 2              ; (15.9.7) a run of several colours' most
    cmp byte [sh_bpc], 1            ; cells: sh_mo's row, CGA two bytes a
    jne .m                          ; cell, mode 0Dh in colour four
    mov ah, SH_MOS
    cmp byte [sh_pmapd], 2          ; (mode 0Dh: half - sh_wsrs's the rest)
    jne .m
    mov ah, SH_MOS / 2
.m:
    mov [sh_mrmx], ah
    ret
.x0:
    test al, SHPF_MAP
    jz .x
    inc byte [sh_pmapd]
    mov word [sh_cmap], sh_cmcga
    mov word [sh_rpt], sh_rpcga
    mov word [sh_tpt], sh_tc0
    cmp byte [sh_bpc], 1
    jne .x
    mov word [sh_cmap], sh_cmherc
    mov word [sh_rpt], sh_rpherc
    mov word [sh_tpt], sh_th0
    cmp byte [G(RRG_FMT)], RRF_PLANAR16
    jne .x
    mov byte [sh_pmapd], 2          ; (2: mode 0Dh, the planes)
    mov word [sh_cmap], sh_cmega
    mov word [sh_rpt], sh_rpp16
    mov word [sh_tpt], sh_tp0
    test byte [G(RRG_FLAGS)], RRGF_VGA
    jz .x
    mov word [sh_cmap], sh_cmvga
.x:
    ret
sh_acol:
    cmp byte [sh_pmapd], 0
    jne .m
    mov al, bl                      ; no map: the attribute's own
    and al, 3
    mov ah, bl
    shr ah, 1
    shr ah, 1
    and ah, 3
    mov [sh_rpap], ah
    ret
.m:
    push bx
    and bx, 0Fh
    add bx, [sh_cmap]
    mov al, [bx]
    pop bx
    cmp byte [sh_pmapd], 2
    je .p
    mov ah, al                      ; CGA, Hercules: ink | paper << 2
    and al, 3
    shr ah, 1
    shr ah, 1
    mov [sh_rpap], ah
    ret
.p:
    mov ah, al                      ; mode 0Dh: ink | paper << 4 (roles)
    and al, 0Fh
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    mov [sh_rpap], ah
    call sh_pgset
    mov ax, 1
    ret
; sh_pgset - AL = the ink's role, AH = the paper's: the four plane groups a
; scanline is written in (sh_wpg) - planes the glyph's bits go to, its
; complement, FFh, 00h. White on black is the controller at rest: none.
; Keeps every register
sh_pgset:
    push ax
    push bx
    mov bx, ax
    not bh                          ; BL = I, BH = ~P
    and bl, bh
    and bl, 0Fh
    mov [sh_pg], bl                 ; I & ~P: the glyph's bits
    mov bx, ax
    not bl
    and bl, bh
    and bl, 0Fh
    mov [sh_pg + 1], bl             ; ~I & P: their complement
    mov bx, ax
    and bl, bh
    and bl, 0Fh
    mov [sh_pg + 2], bl             ; I & P: lit
    or al, ah
    not al
    and al, 0Fh
    mov [sh_pg + 3], al             ; ~(I | P): dark
    mov byte [sh_pgon], 0
    cmp word [sh_pg], 000Fh         ; (white on black: at rest, no groups)
    jne .on
    cmp word [sh_pg + 2], 0
    je .x
.on:
    mov byte [sh_pgon], 1
.x:
    pop bx
    pop ax
    ret
; sh_wpg - sh_wput0 on mode 0Dh in colour: DS:SI -> CX bytes of the glyph's
; mask at the walk, each plane group in turn, on every page. Keeps SI CX BX
; DX. Clobbers AX DI ES
sh_wpg:
    push dx
    push bx
    mov dx, SH_SEQ
    mov es, [G(RRG_VSEG)]
    call .pg
    mov ax, [G(RRG_VSEG1)]
    or ax, ax
    jz .x
    mov es, ax
    call .pg
.x:
    mov ax, 0F02h                   ; (the sequencer at rest)
    out dx, ax
    pop bx
    pop dx
    ret
.pg:
    mov ah, [sh_pg]                 ; the glyph's bits
    or ah, ah
    jz .g1
    mov al, 2
    out dx, ax
    mov di, [sh_wdi]
    push si
    push cx
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop cx
    pop si
.g1:
    mov ah, [sh_pg + 1]             ; their complement
    or ah, ah
    jz .g2
    mov al, 2
    out dx, ax
    mov di, [sh_wdi]
    push si
    push cx
.nl:
    lodsb
    not al
    stosb
    loop .nl
    pop cx
    pop si
.g2:
    mov ah, [sh_pg + 2]             ; lit
    mov bl, 0FFh
    call .fl
    mov ah, [sh_pg + 3]             ; dark
    mov bl, 0
.fl:
    or ah, ah
    jz .fx
    mov al, 2
    out dx, ax
    mov di, [sh_wdi]
    push cx
    mov al, bl
    rep stosb
    pop cx
.fx:
    ret
; sh_fground - AL = an attribute: sh_fill fills with its PAPER (a bar's
; band, SHK_BAR), 0 black. Keeps every register but AX
sh_fground:
    mov word [sh_fbyte], 0          ; (and sh_fpl)
    or al, al
    jz .x
    push bx
    xchg ax, bx
    call sh_acol
    pop bx
    cmp byte [sh_pmapd], 2
    jne .c
    mov al, [sh_pg + 1]             ; mode 0Dh: the paper's planes (the
    or al, [sh_pg + 2]              ; groups sh_acol made: ~I & P, I & P)
    mov [sh_fpl], al
    mov byte [sh_pgon], 0
    ret
.c:
    mov al, ah                      ; the paper's fill: 1bpp lit or not, CGA
    cmp byte [sh_bpc], 1            ; its colour in four pixels
    je .h
    mov ah, 55h
    mul ah
    mov [sh_fbyte], al
    ret
.h:
    neg al
    sbb al, al
    mov [sh_fbyte], al
.x:
    ret
; sh_fink - (15.10) AL = an attribute: sh_fill's ground its INK - a
; panel's edge drawn as a line (sh_nedge). Keeps BX
sh_fink:
    push bx
    xchg ax, bx
    call sh_acol
    pop bx
    cmp byte [sh_pmapd], 2
    jne .c
    mov al, [sh_pg]                 ; mode 0Dh: the ink's planes (I & ~P,
    or al, [sh_pg + 2]              ; I & P)
    mov [sh_fpl], al
    mov byte [sh_pgon], 0
    ret
.c:
    mov byte [sh_fpl], 0
    cmp byte [sh_bpc], 1            ; CGA: the ink in four pixels
    je .h
    mov ah, 55h
    mul ah
    mov [sh_fbyte], al
    ret
.h:
    neg al                          ; 1bpp: lit or not
    sbb al, al
    mov [sh_fbyte], al
    ret
; sh_cgatab - AL = the ink, AH = the paper: CGA's nibble table for them,
; [sh_cgap] (15.9: each of the sixteen made once a mode set, then kept -
; a page in colour changes them run by run). Keeps SI, DI, CX
sh_cgatab:
    push bx
    push cx
    mov bl, al                      ; BX = ink x 4 + paper
    shl bl, 1
    shl bl, 1
    or bl, ah
    and bx, 0Fh
    mov cl, 4
    mov [sh_cgak], ax
    mov ax, bx
    shl ax, cl
    add ax, sh_cgats
    mov [sh_cgap], ax
    mov cl, bl
    mov ax, 1
    shl ax, cl
    test [sh_cgam], ax
    jnz .x
    or [sh_cgam], ax
    push di
    mov di, [sh_cgap]
    xor bx, bx
.n:
    xor al, al
    mov ah, 8
.b:
    shl al, 1
    shl al, 1
    test bl, ah
    jz .bp
    or al, [sh_cgak]
    jmp short .bx
.bp:
    or al, [sh_cgak + 1]
.bx:
    shr ah, 1
    jnz .b
    mov [di + bx], al
    inc bx
    cmp bx, 16
    jb .n
    pop di
.x:
    pop cx
    pop bx
    ret
; sh_ramp - THE RAMP (SHA_RAMP, 15.9): glyph row [sh_rr]'s ink out of the
; map's ramp - CGA a table for it, mode 0Dh its plane groups, a Hercules a
; greyed row (ZF = 0: grey it). Keeps SI, DI, CX
sh_ramp:
    mov bl, [sh_rr]
    xor bh, bh
    add bx, [sh_rpt]
    mov al, [bx]
    cmp byte [sh_bpc], 1
    jne .c
    cmp byte [sh_pmapd], 2
    je .p
    or al, al                       ; a Hercules: 1 greys the row
    ret
.p:
    mov ah, [sh_rpap]
    call sh_pgset
    xor al, al                      ; (ZF = 1)
    ret
.c:
    mov ah, [sh_rpap]
    call sh_cgatab
    xor al, al
    ret
; sh_rh - AL = a scale's down byte -> AX = the row's scanlines (8 x it, or
; SH_TALL's own). Keeps every register but AX
sh_rh:
    test al, SH_TALL
    jz .s
    and ax, 3Fh
    ret
.s:
    mov ah, 8
    mul ah
    ret
; sh_tallr - a TALL row (DL = its down byte): DL = the scanlines glyph row
; [sh_rr] takes - one, the last row (7) what is left, none past the row's
; height (ZF = 1: none). Keeps every register but DL
sh_tallr:
    push ax
    mov al, dl
    and al, 3Fh                     ; AL = the height
    mov ah, [sh_rr]
    cmp ah, 7
    je .l
    cmp ah, al
    mov dl, 1
    jb .x
    dec dl                          ; (ZF = 1)
    jmp short .x
.l:
    sub al, 7                       ; the last row: the rest (0 if none)
    mov dl, al
    or dl, dl
    jg .x                           ; (a height under 8: ZF from the OR...)
    xor dl, dl
.x:
    pop ax
    ret
; =============================================================================
; SHL'S OWN GLYPHS AND TILES (SHA_OWN, 15.9): sh_runown - sh_run's arguments
; (AX the scanline, DX the first cell, CX glyphs at DS:SI, BL the attribute):
; a run of own glyphs drawn as sh_run0's, a TILE (a character 80h up) by
; sh_tile, each a cell at the row's scale
; =============================================================================
sh_runown:
    mov [sh_oy], ax
    mov [sh_ox], dx
    mov [sh_oat], bl
.l:
    jcxz .x
    mov al, [si]
    or al, al
    js .t
    push cx                         ; the own glyphs up to the next tile: one
    mov di, si                      ; run of sh_run0's
    xor dx, dx
.c:
    inc dx
    inc di
    cmp dx, cx
    jae .cr
    test byte [di], 80h
    jz .c
.cr:
    push dx
    push si
    mov cx, dx
    mov ax, [sh_oy]
    mov dx, [sh_ox]
    mov bl, [sh_oat]
    call sh_run0
    pop si
    pop dx
    pop cx
    add si, dx
    sub cx, dx
    mov al, [sh_lsc]
    mul dl
    add [sh_ox], ax
    jmp short .l
.t:
    push cx
    push si
    and al, 7Fh
    call sh_tile
    pop si
    pop cx
    inc si
    dec cx
    mov al, [sh_lsc]
    xor ah, ah
    add [sh_ox], ax
    jmp short .l
.x:
    ret
; sh_tile - AL = a tile (rrtitle.py's tile ids: 0 the crown, sh_tc0, sh_th0,
; sh_tp0 by card; a portrait's made by sh_tport), drawn
; at [sh_oy], cell [sh_ox]: the row's scale across (cells) by its height,
; each scanline's bytes as the tile holds them - CGA's and the Hercules' as
; the card's, mode 0Dh's plane by plane - on every page. Clobbers all but DS
sh_tile:
    inc word [sh_ncell]
    mov byte [sh_pgon], 0
    push ax
    mov ax, [sh_oy]
    mov dx, [sh_ox]
    call sh_wset
    mov al, [sh_lsc + 1]
    call sh_rh
    mov [sh_trows], ax
    mov cl, [sh_lsc]                ; card bytes a scanline (a plane's)
    xor ch, ch
    cmp byte [sh_bpc], 1
    je .r
    shl cx, 1
.r:
    pop ax
    mov si, [sh_tpt]                ; (the crown)
    or al, al
    jz .c
    call sh_tport
.c:
    cmp byte [sh_pmapd], 2
    je .p
.l1:
    call sh_wput                    ; (keeps SI, CX; the walk a scanline on)
    add si, cx
    dec word [sh_trows]
    jnz .l1
    ret
.p:                                 ; mode 0Dh: four planes a scanline
    mov bl, 1
.pp:
    mov dx, SH_SEQ
    mov al, 2
    mov ah, bl
    out dx, ax
    call sh_wput0
    add si, cx
    shl bl, 1
    cmp bl, 10h
    jb .pp
    mov dx, SH_SEQ
    mov ax, 0F02h
    out dx, ax
    call sh_wnext
    dec word [sh_trows]
    jnz .p
    ret

;
; sh_tport - AL = a PORTRAIT's tile id (1..7Fh: rrtitle.port_geom), CX =
; its bytes a scanline (a plane's), [sh_trows] its scanlines: SI -> the tile,
; made in sh_qt out of the pilot store's RFA (TABLES, 21.8) - the base and
; its NEUTRAL frame's eyes and mouth, as rrtitle.port_compose (REGULUS-SPEC
; 15.9.8); a Hercules' silhouette is made out of SHL's glyphs. Keeps CX, DS
sh_tport:
    push cx
    mov bx, sht_glo
    cmp word [G(RRG_SH)], 300
    jb .g
    mov bx, sht_ghe
.g:
    mov dl, [bx]                    ; the title's: VANCE, its cells across
    mov ah, dl
    shl ah, 1
    shl ah, 1
    cmp al, ah
    ja .nr
    dec ax                          ; (AH is 4 x cells, AL 1..: AL - 1)
    mov dh, [bx + 1]
    mov ah, RRPL_VANCE
    jmp short .go
.nr:
    sub al, [bx + 2]                ; NEW RUN's: a card's twelve, from its
    xor ah, ah                      ; first portrait's
    mov dl, 12
    div dl
    add al, [bx + 3]                ; AL = the card, AH = the cell
    cmp al, RRPL_NCARD
    jb .cd
    mov al, ah                      ; THE HERCULES' SILHOUETTE, a met card's
    xor ah, ah                      ; 3 x 4 tiles of 16 x 13: SHL's glyphs
    mov dl, 3                       ; SIL0.. (24 x 32), a pixel twice
    div dl                          ; across, row y's (8 y) / 13, checkered
    mov bl, ah                      ; (rrtitle.sil_tile). AL = the row,
    xor bh, bh                      ; BX = the column's glyph x 8
    mov cl, 3
    shl bx, cl
    mov ah, 13
    mul ah
    xchg dx, ax                     ; DL = the face's row
    mov di, sh_qt
    mov cx, 13 << 8 | 4             ; (CH the scanlines, CL a nibble's)
.s:
    mov al, 8
    mul dl
    mov dh, 13
    div dh                          ; AL = the bitmap's row
    xor ah, ah
    mov si, ax
    and al, 0F8h                    ; (its glyph row: three glyphs a row)
    shl ax, 1
    add si, ax
    mov al, [sh_own + TG_SIL0 * 8 + bx + si]
    mov dh, 0AAh                    ; the checker (x + y even lit)
    test dl, 1
    jz .e
    mov dh, 55h
.e:
    mov ah, al
    shr al, cl
    call .d
    mov al, ah
    and al, 0Fh
    call .d
    inc dl
    dec ch
    jnz .s
    mov si, sh_qt
    pop cx
    ret
.d:                                 ; a nibble twice across, checkered
    push bx
    mov bx, sh_dbl
    xlat
    pop bx
    and al, dh
    mov [di], al
    inc di
    ret
.cd:
    add al, RRPL_VANCE
    xchg al, ah
    mov dl, 3
    mov dh, [bx + 4]
.go:                                ; AL = the cell, AH = the pilot, DL = the
    mov bl, ah                      ; cells across, DH = the face's first row
    xor ah, ah
    div dl                          ; AL = the row, AH = the column
    mov dl, ah
    mul byte [sh_trows]
    sub al, dh
    sbb ah, 0
    mov [sh_qy], ax                 ; the tile's first row in the face
    mov al, dl
    mul cl
    mov [sh_qb], al                 ; ...and its first byte across
    mov es, [rr_ctx + RRC_TABLES]
    xor bh, bh
    shl bx, 1
    mov si, [es:RRF_OFF + RRF_DIR + bx]
    mov ax, [es:si + RRFA_NB]       ; (and RRFA_H)
    mov [sh_qnb], ax
    mov ax, [es:si + RRFA_BASE]
    mov [sh_qbase], ax
    mov di, sh_qov
    mov bx, RRFA_FR                 ; frame 0, NEUTRAL: its eyes, its mouth
.ov:
    mov al, [es:si + bx]
    mov ah, RRFO_SIZE
    mul ah
    add ax, si
    add ax, RRFA_OV
    mov [di], ax
    inc di
    inc di
    inc bx
    cmp bl, RRFA_FR + 2
    jb .ov
    mov al, [sh_trows]
    mov [sh_qn], al
    mov al, 1
    cmp byte [sh_pmapd], 2
    jne .p1
    mov al, 4
.p1:
    mov [sh_qpl], al
    mov di, sh_qt
    mov dx, [sh_qy]
.row:
    xor bh, bh                      ; the plane
.pl:
    mov bl, [sh_qb]
    push cx
.by:
    call sh_praw
    cmp byte [sh_qpl], 4
    jne .st
    push cx                         ; mode 0Dh: the base at phase 4, a tile
    mov cl, 4                       ; byte two nibbles - this byte's low,
    shl al, cl                      ; the next one's high (sh_praw keeps
    mov ch, al                      ; CX, not AH)
    inc bx
    call sh_praw
    dec bx
    shr al, cl
    or al, ch
    pop cx
.st:
    mov [di], al
    inc di
    inc bx
    loop .by
    pop cx
    inc bh
    cmp bh, [sh_qpl]
    jb .pl
    inc dx
    dec byte [sh_qn]
    jnz .row
    mov si, sh_qt
    pop cx
    ret

; sh_praw - the RFA's byte at column BL, plane BH, row DX (signed; 0
; outside it), ES = TABLES: an overlay's where one covers it. AL (AH clobbered);
; keeps the rest
sh_praw:
    push si
    or dh, dh
    jnz .z
    cmp dl, [sh_qh]
    jae .z
    cmp bl, [sh_qnb]
    jae .z
    mov si, [sh_qov]
    call .ov
    jnc .x
    mov si, [sh_qov + 2]
    call .ov
    jnc .x
    mov al, bh
    mul byte [sh_qh]
    add al, dl
    mul byte [sh_qnb]
    add ax, [sh_qbase]
    add al, bl
    adc ah, 0
    xchg si, ax
    mov al, [es:si]
    jmp short .x
.z:
    xor al, al
.x:
    pop si
    ret
.ov:                                ; ES:SI -> an overlay's record: CF=0 AL
    push cx                         ; its byte, CF=1 outside it
    mov cl, bl
    sub cl, [es:si]
    jb .no
    cmp cl, [es:si + 2]
    jae .no
    mov ch, dl
    sub ch, [es:si + 1]
    jb .no
    cmp ch, [es:si + 3]
    jae .no
    mov al, bh
    mul byte [es:si + 3]
    add al, ch
    mul byte [es:si + 2]
    add al, cl
    adc ah, 0
    add ax, [es:si + 4]
    xchg si, ax
    mov al, [es:si]
    pop cx
    clc
    ret
.no:
    pop cx
    stc
    ret
sht_glo:    db SHT_LO_PC, SHT_LO_OYT, SHT_LO_NB, SHT_LO_NF, SHT_LO_OYN
sht_ghe:    db SHT_HE_PC, SHT_HE_OYT, SHT_HE_NB, SHT_HE_NF, SHT_HE_OYN

; the scale's table: a nibble twice across (a byte; four times: twice twice)
sh_dbl:
%assign shn 0
%rep 16
    db ((shn >> 3) & 1) * 0C0h | ((shn >> 2) & 1) * 30h | ((shn >> 1) & 1) * 0Ch | (shn & 1) * 3
 %assign shn shn + 1
%endrep
sh_s_lt:    db '< '
sh_s_gt:    db ' >'
sh_s_2sp:   db '  '
sh_nosel:   db SH_NO                ; (a page with no selection)
sh_ncnt:    dw sh_ncell             ; WHERE the counters a host reads are
                                    ; (15.8: glyph cells drawn, then runs, in
                                    ; the bss - the image a resident module's
                                    ; EXIT leaves is the one INIT found, 7.4)
