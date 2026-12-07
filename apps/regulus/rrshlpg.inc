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
; then the rows, then db SH_NO) -----------------------------------------------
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
SH_NO       equ 0FFh
; an ATTRIBUTE: ink | paper x SHA_PAP | SHA_DIM (greyed, 18.22) | SHA_SKIP (a
; cell that is not the line's: the setup's bars)
SHA_PAP     equ 4
SHA_DIM     equ 10h
SHA_SKIP    equ 80h
SHA_SEL     equ C_HI * SHA_PAP      ; black on cyan
SH_LMAX     equ 64                  ; glyphs a line (the widest: SETUP's bar lines
                                    ; on Hercules, 59 - their bars SHA_SKIP)
SH_NLINE    equ 12                  ; rows a page
; a row's CACHE: what the card shows of it
SHC_N       equ 0                   ; db glyphs (0: nothing)
SHC_V       equ 1                   ; db drawn
SHC_Y       equ 2                   ; dw
SHC_X       equ 4                   ; dw its first cell
SHC_S       equ 6                   ; dw its scale
SHC_C       equ 8                   ; the characters...
SHC_A       equ SHC_C + SH_LMAX     ; ...and their attributes
SHC_SIZE    equ SHC_A + SH_LMAX

%macro SHPAGE 1                     ; a page: -> its selection's byte
    dw %1
 %assign shrows 0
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
%endmacro

; =============================================================================
; the page
; =============================================================================

; sh_popen - SI -> a page: it opens. Round the view black but for its rows'
; rectangles, the view's frame, then every row (each pixel written once)
sh_popen:
    mov [sh_page], si
    call sh_geom
    call sh_pplace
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
    mov bx, sh_cache
.l:
    cmp byte [si + SHR_Y], SH_NO
    je .x
    push si
    push bx
    mov bx, si
    call sh_lrow
    pop bx
    jc .n
    push bx
    call sh_line
    pop bx
.n:
    pop si
    add si, SHR_SIZE
    add bx, SHC_SIZE
    jmp short .l
.x:
    ret

; sh_pplace - every row's place, scale and length into its cache, as not
; drawn (sh_band reads the rectangles; sh_line draws every cell)
sh_pplace:
    mov si, [sh_page]
    lodsw
    mov [sh_psel], ax
    mov bx, sh_cache
.l:
    cmp byte [si + SHR_Y], SH_NO
    je .x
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
    mov al, [bx + SHC_S + 1]        ; its rows: 8 x the scale down
    mov ah, 8
    mul ah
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
    mov cx, ax
    sub cx, [sh_by]                 ; CX = its rows here
    push ax                         ; (the end)
    mov al, [bx + SHC_S]            ; its cells: n x the scale across
    mul byte [bx + SHC_N]
    add ax, [bx + SHC_X]
    push ax                         ; (its last cell + 1)
    mov ax, [sh_by]
    xor dx, dx
    push bx
    mov bx, [bx + SHC_X]
    push cx
    call sh_fill                    ; left of it...
    pop cx
    pop bx
    pop dx
    mov ax, [sh_by]
    mov bx, [sh_cells]
    sub bx, dx
    jbe .c2
    call sh_fill                    ; ...and right
.c2:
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
    je .s
    call sh_lfld
.s:
    mov [sh_lsc], ax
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
    lea di, [bx + SHC_C]
    cld
    repe cmpsb
    jne .runs
    mov cx, dx
    mov si, sh_la
    lea di, [bx + SHC_A]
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
    mov bx, [sh_ce]
    xor cx, cx                      ; CX = the glyph
.scan:
    cmp cl, [sh_ln]
    jae .done
    mov si, cx
    mov al, [sh_la + si]
    test al, SHA_SKIP
    jnz .same
    cmp byte [sh_lall], 0
    jne .start
    cmp al, [bx + SHC_A + si]
    jne .start
    mov ah, [sh_lc + si]
    cmp ah, [bx + SHC_C + si]
    jne .start
.same:
    inc cx
    jmp short .scan
.start:                             ; a run of attribute AL from glyph CX
    mov dx, cx
.ext:
    inc cx
    cmp cl, [sh_ln]
    jae .run
    mov si, cx
    cmp al, [sh_la + si]
    jne .run                        ; (another attribute: another run)
    cmp byte [sh_lall], 0
    jne .ext
    cmp al, [bx + SHC_A + si]
    jne .ext
    mov ah, [sh_lc + si]
    cmp ah, [bx + SHC_C + si]
    jne .ext
.run:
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
    pop cx
    mov bx, [sh_ce]
    jmp short .scan
.done:                              ; the cache is the line now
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
    mov al, [sh_ln]
    xor ah, ah
    mov dx, ax
    lea di, [bx + SHC_C]
    mov si, sh_lc
    mov cx, dx
    rep movsb
    lea di, [bx + SHC_A]
    mov si, sh_la
    mov cx, dx
    rep movsb
    ret

; sh_oext - BX -> a cache entry: CX = its rows, DI = its last cell + 1.
; Keeps AX BX DX
sh_oext:
    push ax
    push dx
    mov al, [bx + SHC_S + 1]
    mov ah, 8
    mul ah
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
    RR_SNDPOLL                      ; (a scanline: the sound keeps time, 14.2)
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
    xor ax, ax
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb
    pop cx
    ret

; =============================================================================
; A RUN OF GLYPHS: AX = the scanline, DX = the first cell, CX = glyphs (> 0),
; DS:SI -> them, BL = the attribute; the scale sh_lsc (1, 2 or 4 across, any
; down). Opaque, in one pass: each glyph row's card bytes made once and
; written to every page. Clobbers every register but DS
; =============================================================================
sh_run:
    add [sh_ncell], cx              ; (the counters a host reads: 15.8)
    inc word [sh_nrun]
    mov [sh_rn], cx
    push si
    call sh_wset
    pop si
    mov al, bl                      ; the colours
    and al, 3
    mov ah, bl
    shr ah, 1
    shr ah, 1
    and ah, 3
    mov [sh_rdim], bl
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
    cmp ax, [sh_cgak]               ; CGA: a nibble's four pixels -> a card
    je .go                          ; byte, the table made for these colours
    mov [sh_cgak], ax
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
    mov [sh_cgat + bx], al
    inc bx
    cmp bx, 16
    jb .n
.go:
    mov cx, [sh_rn]                 ; THE GLYPHS' OFFSETS, once a run
    mov di, sh_goff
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
    mov ax, [sh_rn]                 ; card bytes a scanline
    mul byte [sh_lsc]
    mov [sh_rmb], ax
    mov word [sh_rr], 0
.row:                               ; GLYPH ROW sh_rr: BL = its AND, BH its XOR
    mov bl, 0FFh
    test byte [sh_rdim], SHA_DIM    ; GREYED (18.22): ANDed with a
    jz .nd                          ; checkerboard, 55h and AAh by turns - a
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
    mov es, [rr_ctx + RRC_TABLES]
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
    mov bx, sh_cgat                 ; CGA, its own size, not greyed: the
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
    mov bx, sh_cgat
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
.wv:                                ; scale down
    call sh_wput
    dec dl
    jnz .wv
    inc byte [sh_rr]
    cmp byte [sh_rr], 8
    jae .x
    jmp .row
.x:
    ret

; =============================================================================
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
    mov ax, C_HI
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
