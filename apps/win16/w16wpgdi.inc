; =============================================================================
; os8088 - apps/win16/w16wpgdi.inc
;
; WHAT WORDPERFECT 5.2 FOR WINDOWS CALLS IN GDI THAT WIN16 LACKED (SPEC.md
; 124.34.2): the region calls on WIN16's one-rectangle regions (124.25.6),
; PolyPolygon, a DIB pattern brush, the DC's mode getters, and the palette,
; mapper and ResetDC answers. PART 9's, the system-library part (124.24.1): a
; handler here is W16SYS, near, ending in ret; the image is ICALL from here,
; the library part SLCALL. No image or bss byte: the state is the DC's own.
; =============================================================================

section .w16sys

; w16wg_rgntyp - BX = a region's rectangle in w16_orgn -> AX = NULLREGION
; when it is empty, else SIMPLEREGION. Keeps the rest.
w16wg_rgntyp:
    mov ax, [w16_orgn + bx]
    cmp ax, [w16_orgn + bx + 4]
    jge .n
    mov ax, [w16_orgn + bx + 2]
    cmp ax, [w16_orgn + bx + 6]
    jge .n
    mov ax, SIMPLEREGION
    ret
.n:
    mov ax, NULLREGION
    ret

; -----------------------------------------------------------------------------
; Regions
; -----------------------------------------------------------------------------

; FrameRgn (GDI.41) - args: +0 nHeight, +2 nWidth, +4 hBrush, +6 hRgn, +8
; hDC. The region's rectangle (logical) framed in the brush: four FillRgn's
; strips, nWidth wide at the sides and nHeight tall at the top and bottom.
; TRUE, FALSE for a DC, region or width that is not one
W16SYS w16g_framergn
    push si
    push di
    push bp
    ICALL w16_args
    cmp word [es:bx + 8], W16_HDC
    jne .no
    mov si, [es:bx]
    mov di, [es:bx + 2]
    push word [es:bx + 4]
    mov ax, [es:bx + 6]
    call w16_rgnbx
    pop ax                          ; AX = hBrush
    jc .no
    push bx
    ICALL w16_brcol
    pop bx
    cmp al, W16_NOCOL
    je .yes
    mov [w16_gcol], al
    push di                         ; the width, then the height, then the
    push si                         ;   rectangle: left, top, right, bottom
    push word [w16_orgn + bx]
    push word [w16_orgn + bx + 2]
    push word [w16_orgn + bx + 4]
    push word [w16_orgn + bx + 6]
    mov bp, sp                      ; [bp] b, +2 r, +4 t, +6 l, +8 h, +10 w
    cmp word [bp + 8], 0
    jle .done
    cmp word [bp + 10], 0
    jle .done
    mov ax, [bp + 6]                ; the top strip
    mov cx, [bp + 4]
    mov dx, [bp + 2]
    mov bx, cx
    add bx, [bp + 8]
    call .rc
    mov bp, sp
    mov ax, [bp + 6]                ; the bottom
    mov cx, [bp]
    sub cx, [bp + 8]
    mov dx, [bp + 2]
    mov bx, [bp]
    call .rc
    mov bp, sp
    mov ax, [bp + 6]                ; the left
    mov cx, [bp + 4]
    mov dx, ax
    add dx, [bp + 10]
    mov bx, [bp]
    call .rc
    mov bp, sp
    mov ax, [bp + 2]                ; the right
    sub ax, [bp + 10]
    mov cx, [bp + 4]
    mov dx, [bp + 2]
    mov bx, [bp]
    call .rc
.done:
    add sp, 12
.yes:
    mov ax, 1
    jmp short .out
.no:
    xor ax, ax
.out:
    xor dx, dx
    pop bp
    pop di
    pop si
    ret
; .rc - AX, CX, DX, BX = left, top, right, bottom (logical): filled, cut to
; the DC's clip, in [w16_gcol]
.rc:
    push bx
    push dx
    push cx
    push ax
    mov bx, sp
    push ss
    pop es
    ICALL w16_rcin
    jc .rcx
    mov ax, [w16_rl]
    mov bx, [w16_rt]
    mov cx, [w16_rr]
    mov dx, [w16_rb]
    ICALL w16_gfill
.rcx:
    add sp, 8
    ret

; InvertRgn (GDI.42) - args: +0 hRgn, +2 hDC. The region's rectangle
; inverted, as InvertRect does. TRUE, FALSE for a DC or region that is not one
W16SYS w16g_invrgn
    ICALL w16_args
    cmp word [es:bx + 2], W16_HDC
    jne .no
    mov ax, [es:bx]
    call w16_rgnbx
    jc .no
    mov byte [w16_gcol], W16_XOR
    add bx, w16_orgn
    push ds
    pop es
    ICALL w16_rcin
    jc .yes
    mov ax, [w16_rl]
    mov bx, [w16_rt]
    mov cx, [w16_rr]
    mov dx, [w16_rb]
    ICALL w16_gfill
.yes:
    mov ax, 1
    jmp short .out
.no:
    xor ax, ax
.out:
    xor dx, dx
    ret

; OffsetRgn (GDI.101) - args: +0 y, +2 x, +4 hRgn. The rectangle moved; the
; region's type, 0 (ERROR) for a handle that is no region
W16SYS w16g_offrgn
    ICALL w16_args
    mov ax, [es:bx + 4]
    mov cx, [es:bx + 2]
    mov dx, [es:bx]
    call w16_rgnbx
    jc .err
    add [w16_orgn + bx], cx
    add [w16_orgn + bx + 4], cx
    add [w16_orgn + bx + 2], dx
    add [w16_orgn + bx + 6], dx
    call w16wg_rgntyp
    jmp short .out
.err:
    xor ax, ax
.out:
    xor dx, dx
    ret

; GetRgnBox (GDI.134) - args: +0 lpRect, +4 hRgn. The region's rectangle
; into the RECT (0, 0, 0, 0 when it is empty) and its type; 0 (ERROR) for a
; handle that is no region
W16SYS w16g_rgnbox
    push si
    push di
    ICALL w16_args
    mov ax, [es:bx + 4]
    les di, [es:bx]
    call w16_rgnbx
    jc .err
    call w16wg_rgntyp
    push ax
    cld
    mov cx, 4
    cmp ax, NULLREGION
    jne .cp
    xor ax, ax
    rep stosw
    jmp short .ok
.cp:
    lea si, [w16_orgn + bx]
    rep movsw
.ok:
    pop ax
    jmp short .out
.err:
    xor ax, ax
.out:
    xor dx, dx
    pop di
    pop si
    ret

; GetClipRgn (GDI.173) - args: +0 hDC. A region of the DC's clip when a
; clip was selected (SelectClipRgn, ExcludeClipRect), in the DC's own
; coordinates as SelectClipRgn reads them; 0, "no clip region", when the clip
; is the one the DC was made with. A made region is the program's to delete,
; where Windows' was the DC's: W16_NOBJ objects are few, so a clip that was
; never selected makes none
W16SYS w16g_getcliprgn
    push si
    push di
    ICALL w16_args
    cmp word [es:bx], W16_HDC
    jne .none
    cmp byte [w16_dcon], 0
    je .none
    push ds
    pop es
    cld
    mov si, w16_bcl
    mov di, w16_cl
    mov cx, 4
    repe cmpsw
    je .none
    mov ax, [w16_ox]                ; SelectClipRgn's origin, backwards
    sub ax, [w16_vorg]
    add ax, [w16_worg]
    mov bx, [w16_oy]
    sub bx, [w16_vorg + 2]
    add bx, [w16_worg + 2]
    mov cx, [w16_cl]
    sub cx, ax
    mov dx, [w16_ct]
    sub dx, bx
    mov si, [w16_cr]
    sub si, ax
    inc si
    mov di, [w16_cb]
    sub di, bx
    inc di
    jmp w16_newrgn
.none:
    xor ax, ax
    xor dx, dx
    pop di
    pop si
    ret

; CreateRoundRectRgn (GDI.444) - args: +0 nHeight, +2 nWidth, +4 y2, +6 x2,
; +8 y1, +10 x1. The rounding is not drawn: the region is the rectangle, as
; CreateRectRgn's of the four
W16SYS w16g_rrectrgn
    push si
    push di
    ICALL w16_args
    mov cx, [es:bx + 10]
    mov dx, [es:bx + 8]
    mov si, [es:bx + 6]
    mov di, [es:bx + 4]
    jmp w16_newrgn

; CreatePolyPolygonRgn (GDI.451) - args: +0 nPolyFillMode, +2 nCount, +4
; lpPolyCounts, +8 lpPoints. The box all the polygons' points fit in, as
; CreatePolygonRgn's of one: the counts are added and the points taken as
; one run
W16SYS w16g_ppolyrgn
    push si
    push di
    ICALL w16_args
    mov cx, [es:bx + 2]
    push word [es:bx + 10]
    push word [es:bx + 8]
    les si, [es:bx + 4]
    xor ax, ax
    jcxz .sum
.n:
    add ax, [es:si]
    add si, 2
    loop .n
.sum:
    pop bx
    pop es
    jmp w16g_polyrgn.chk

; PolyPolygon (GDI.450) - args: +0 nCount, +2 lpPolyCounts, +6 lpPoints, +10
; hDC. Polygon's (GDI.36) for each polygon in turn: its arguments are this
; frame's from +4 on (nCount, lpPoints, hDC are where the +4, +6, +10 words
; are), so each is Polygon run on the frame with its count written in and
; the points moved on, [w16_psp_] moved by 4 meanwhile. The three words it
; overwrites are put back. TRUE, as Windows'
W16SYS w16g_polypoly
    push si
    push di
    push bp
    ICALL w16_args
    push word [es:bx + 4]           ; the counts' segment
    push word [es:bx + 6]           ; the points' offset
    push word [es:bx + 8]           ;   and segment
    mov bp, sp                      ; [bp] seg, +2 off, +4 counts' seg
.next:
    ICALL w16_args
    cmp word [es:bx], 0
    jle .done
    dec word [es:bx]
    mov si, [es:bx + 2]
    add word [es:bx + 2], 2
    mov dx, [bp + 4]
    mov ax, es
    mov es, dx
    mov cx, [es:si]
    mov es, ax
    mov [es:bx + 4], cx             ; Polygon's nCount
    mov ax, [bp + 2]
    mov [es:bx + 6], ax             ; ...its lpPoints
    mov ax, [bp]
    mov [es:bx + 8], ax
    push cx
    add word [w16_psp_], 4
    SLCALL w16g_polygon
    sub word [w16_psp_], 4
    pop cx
    mov bp, sp
    shl cx, 1
    shl cx, 1
    add [bp + 2], cx
    jmp short .next
.done:
    pop word [es:bx + 8]
    pop word [es:bx + 6]
    pop word [es:bx + 4]
    mov ax, 1
    xor dx, dx
    pop bp
    pop di
    pop si
    ret

; -----------------------------------------------------------------------------
; Brush, the DC's modes, palette, mapper, ResetDC
; -----------------------------------------------------------------------------

; CreateDIBPatternBrush (GDI.445) - args: +0 wUsage, +2 hPackedDIB. WIN16's
; brushes are a colour and not a pattern (CreateBrushIndirect, 124.25.6): a
; solid brush of one of the DIB's colours - a 1bpp pattern's the colour more
; of its first eight rows' bits are, a 4 or 8bpp one's entry 0, a 24bpp one's
; first pixel; mid grey for DIB_PAL_COLORS, another depth or a block too
; short to hold what is read. 0 for a handle that is no block
W16SYS w16g_credibbr
    push si
    push di
    push bp
    ICALL w16_args
    push word [es:bx]
    mov ax, [es:bx + 2]
    ICALL w16_gfind
    pop dx                          ; DX = wUsage (the flags are kept)
    jc .none
    cmp byte [w16_gdisc], 0
    jne .none
    mov bp, [es:GH_SIZE]            ; BP = the bytes the block holds
    dec bp
    cmp bp, 0x0FFF
    jb .lim
    mov bp, 0x0FFF
.lim:
    shl bp, 1
    shl bp, 1
    shl bp, 1
    shl bp, 1
    W16VOF ax, es
    inc ax
    W16SEG es, ax                   ; ES:0 = the DIB
    mov word [w16_gbuf], 0x8080     ; mid grey unless a colour is found
    mov word [w16_gbuf + 2], 0x0080
    cmp dx, 1                       ; DIB_PAL_COLORS
    je .make
    cmp bp, 48
    jb .make
    mov si, [es:0]                  ; biSize: the colour table follows it
    cmp si, 40
    jb .make
    mov cx, [es:14]                 ; biBitCount
    cmp cx, 24
    je .ent24
    cmp cx, 8
    ja .make
    mov dx, [es:32]                 ; entries: biClrUsed, or 2^bpp
    or dx, dx
    jnz .nc
    mov dx, 1
    shl dx, cl
.nc:
    mov di, dx
    shl di, 1
    shl di, 1
    add di, si                      ; DI = the bits
    jc .make
    xor ax, ax
    cmp cx, 1
    jne .ent
    mov ax, [es:4]                  ; the 1bpp row: a whole number of dwords
    add ax, 31
    mov cl, 5
    shr ax, cl
    shl ax, 1
    shl ax, 1
    jz .make
    mov bx, ax
    shl bx, 1
    shl bx, 1
    shl bx, 1
    jc .make
    add bx, di
    jc .make
    cmp bx, bp
    ja .make
    mov bp, ax                      ; BP = the stride
    mov cx, [es:8]                  ; the rows, at most eight
    test cx, 0x8000
    jz .rows
    neg cx
.rows:
    cmp cx, 8
    jbe .r8
    mov cx, 8
.r8:
    or cx, cx
    jz .make
    mov dx, cx
    xor ax, ax                      ; AX = the set bits of the first byte of
.row:                               ;   each row
    mov bl, [es:di]
    mov bh, 8
.bit:
    shr bl, 1
    adc ax, 0
    dec bh
    jnz .bit
    add di, bp
    loop .row
    shl dx, 1
    shl dx, 1                       ; more than half of the 8 * rows bits?
    cmp ax, dx
    mov ax, 0
    jbe .e1
    inc ax
.e1:
    shl ax, 1                       ; (the table is before the bits read)
    shl ax, 1
    add si, ax
    jmp short .rgb
.ent:                               ; AX = an entry of the table at SI
    shl ax, 1
    shl ax, 1
    add si, ax
    jc .make
    lea ax, [si + 4]
    cmp ax, bp
    ja .make
    jmp short .rgb
.ent24:
    lea ax, [si + 3]
    cmp ax, bp
    ja .make
.rgb:
    mov al, [es:si + 2]             ; the entry is blue, green, red
    mov ah, [es:si + 1]
    mov [w16_gbuf], ax
    mov al, [es:si]
    xor ah, ah
    mov [w16_gbuf + 2], ax
.make:
    push ds
    pop es
    mov bx, w16_gbuf
    ICALL w16g_solidbrush.body
    jmp short .out
.none:
    xor ax, ax
.out:
    xor dx, dx
    pop bp
    pop di
    pop si
    ret

; GetBkMode (GDI.76), GetPolyFillMode (GDI.84), GetMapMode (GDI.81) - args:
; +0 hDC: what the open DC's SetBkMode, SetPolyFillMode and SetMapMode
; kept; another DC's, or none open, what a DC begins with (OPAQUE, ALTERNATE,
; MM_TEXT), as SetBkMode and its kind keep nothing for it
W16SYS w16g_getbkmode
    push si
    mov ax, OPAQUE
    mov si, w16_bkmode
    jmp short w16wg_getb
W16SYS w16g_getpfmode
    push si
    mov ax, ALTERNATE
    mov si, w16_pfmode
w16wg_getb:
    mov cx, ax
    ICALL w16_args
    cmp word [es:bx], W16_HDC
    jne .d
    cmp byte [w16_dcon], 0
    je .d
    mov al, [si]
    or al, al                       ; (0: the window DC's own, before a memory
    jz .d                           ;   DC's creation set one - the default)
    mov cl, al
.d:
    mov al, cl
    xor ah, ah
    xor dx, dx
    pop si
    ret
W16SYS w16g_getmapmode
    ICALL w16_args
    mov ax, MM_TEXT
    cmp word [es:bx], W16_HDC
    jne .d
    cmp byte [w16_dcon], 0
    je .d
    mov ax, [w16_mm]
.d:
    xor dx, dx
    ret

; SetPaletteEntries (GDI.364) - args: +0 lpEntries, +4 nEntries, +6
; iStart, +8 hPal: a made palette's entries from iStart on replaced, as
; many as it has (GetPaletteEntries' layout); the count set. 0 for a handle
; that is no made palette - the stock one is not changed. Nothing on the
; screen is repainted, as nothing is realized from a palette (124.25.8)
W16SYS w16g_setpalent
    push si
    push di
    ICALL w16_args
    mov ax, [es:bx + 8]
    call w16_palseg                 ; DX = its block
    jc .zero
    ICALL w16_args
    mov cx, [es:bx + 4]
    mov di, [es:bx + 6]
    push ds
    push word [es:bx + 2]
    push word [es:bx]
    W16SEG es, dx
    pop si
    pop ds                          ; DS:SI = the program's entries
    mov ax, [es:0]                  ; the entries it has
    sub ax, di
    jbe .none
    cmp cx, ax
    jbe .n
    mov cx, ax
.n:
    mov ax, cx
    shl di, 1
    shl di, 1
    add di, 2
    shl cx, 1
    cld
    rep movsw
    jmp short .back
.none:
    xor ax, ax
.back:
    pop ds
    jmp short .out
.zero:
    xor ax, ax
.out:
    xor dx, dx
    pop di
    pop si
    ret

; ResetDC (GDI.376) - args: +0 lpInitData, +4 hDC: the DC, unchanged. The
; DEVMODE is not read (no printer settings change here, 124.34.2)
W16SYS w16g_resetdc
    ICALL w16_args
    mov ax, [es:bx + 4]
    xor dx, dx
    ret

section .text
