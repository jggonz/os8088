; xc_draw.inc - the colour-CGA compositor (XMASTREE-SPEC 14, SPEC.md 53).
; Near cdecl (SPEC.md 73.3): arguments at [bp+4].., BP/DS/ES/DF preserved,
; everything else the caller's. cpu 8086.
;
; ONE picture in RAM, the FRAME (_xc_fseg: 320 x 200, 2 bits a pixel,
; 80-byte LINEAR rows, the leftmost pixel in bits 7-6 - the room picture's
; own layout, XMASTREE-SPEC 14.2), is what the screen shows without the
; pointer. Every call below composes into it, held to the CLIP rect
; (_xc_cx1.._xc_cx2 pixels, _xc_cy1.._xc_cy2 rows, inclusive); xc_commit then
; copies a rect of it to CGA memory with the two-bank row interleave applied
; there and nowhere else: row y at (y >> 1) * 80 + (y & 1) * 2000h, the first
; row's address computed once and every next one reached by an addition.
; Nothing here calls the OS, so all of it is legal inside the FSX bracket
; after os88_fsx_mode (SPEC.md 53.7). Locals live at [bp-n] (SS), so a
; routine may point DS at a sprite and still read its own state.
section .text

XC_STRIDE equ 80
XC_BSTEP  equ 2000h

; unsigned xc_ds(void): the package's own segment (a sprite record of ours
; is drawn by xc_spr like a bank's).
_xc_ds:
    mov ax,ds
    ret

; ---- the clip ---------------------------------------------------------------
; void xc_clip(int x1, int y1, int x2, int y2): cut to the screen.
_xc_clip:
    push bp
    mov bp,sp
    mov ax,[bp+4]
    call xc_cxa
    mov [_xc_cx1],ax
    mov ax,[bp+8]
    call xc_cxa
    mov [_xc_cx2],ax
    mov ax,[bp+6]
    call xc_cya
    mov [_xc_cy1],ax
    mov ax,[bp+10]
    call xc_cya
    mov [_xc_cy2],ax
    pop bp
    ret
xc_cxa:                                 ; AX into 0..319
    test ax,ax
    jns .p
    xor ax,ax
.p: cmp ax,319
    jle .o
    mov ax,319
.o: ret
xc_cya:                                 ; AX into 0..199
    test ax,ax
    jns .p
    xor ax,ax
.p: cmp ax,199
    jle .o
    mov ax,199
.o: ret

; DI = AX * 80 (a frame row's start). Clobbers DX.
xc_row80:
    mov di,ax
    shl di,1
    shl di,1
    shl di,1
    shl di,1                            ; *16
    mov dx,di
    shl di,1
    shl di,1                            ; *64
    add di,dx
    ret

; ---- a picture -> the frame -------------------------------------------------
; void xc_copy(unsigned srcseg, int bx1, int y1, int bx2, int y2): byte
; columns bx1..bx2 of rows y1..y2 from a linear 80-byte-row picture.
_xc_copy:
    push bp
    mov bp,sp
    push ds
    push es
    mov es,[_xc_fseg]
    mov ax,[bp+8]
    call xc_row80
    add di,[bp+6]
    mov si,di
    mov bx,[bp+10]
    sub bx,[bp+6]
    inc bx                              ; bytes a row
    jle .out
    mov dx,[bp+12]
    sub dx,[bp+8]
    inc dx                              ; rows
    jle .out
    mov ds,[bp+4]
    cld
.row:
    mov cx,bx
    shr cx,1
    rep movsw
    adc cx,cx
    rep movsb
    sub si,bx
    sub di,bx
    add si,XC_STRIDE
    add di,XC_STRIDE
    dec dx
    jnz .row
.out:
    pop es
    pop ds
    pop bp
    ret

; ---- the frame -> the glass ------------------------------------------------------
; void xc_commit(int bx1, int y1, int bx2, int y2): byte columns bx1..bx2 of
; rows y1..y2 onto the card. The first row's card address is computed once;
; each next row is +2000h from an even row, or +80-2000h from an odd one.
_xc_commit:
    push bp
    mov bp,sp
    sub sp,2
    push ds
    push es
    mov es,[_xc_vseg]
    mov ax,[bp+6]                       ; y1
    call xc_row80
    add di,[bp+4]
    mov si,di                           ; frame offset
    mov ax,[bp+6]
    shr ax,1
    call xc_row80
    add di,[bp+4]                       ; card offset of the even row
    mov dx,[bp+6]                       ; DX = y: its parity steers the step
    test dl,1
    jz .even
    add di,XC_BSTEP
.even:
    mov bx,[bp+8]
    sub bx,[bp+4]
    inc bx                              ; bytes a row
    jle .out
    mov ax,[bp+10]
    sub ax,dx
    inc ax                              ; rows
    jle .out
    mov [bp-2],ax
    mov ds,[_xc_fseg]
    cld
.row:
    mov cx,bx
    shr cx,1
    rep movsw
    adc cx,cx
    rep movsb
    sub si,bx
    sub di,bx
    add si,XC_STRIDE
    test dl,1
    jnz .odd
    add di,XC_BSTEP
    jmp short .next
.odd:
    add di,XC_STRIDE - XC_BSTEP
.next:
    inc dx
    dec word [bp-2]
    jnz .row
.out:
    pop es
    pop ds
    add sp,2                           ; the locals (pushes above are popped)
    pop bp
    ret

; ---- solid fill ------------------------------------------------------------------
; void xc_fill(int x1, int y1, int x2, int y2, int colour): pixel-exact, held
; to the clip. A middle run is one rep stosb; the two ends are masked.
_xc_fill:
    push bp
    mov bp,sp
    sub sp,12
    push es
    mov ax,[bp+4]
    cmp ax,[_xc_cx1]
    jge .x1
    mov ax,[_xc_cx1]
.x1: mov [bp-2],ax                      ; x1
    mov bx,[bp+8]
    cmp bx,[_xc_cx2]
    jle .x2
    mov bx,[_xc_cx2]
.x2: cmp bx,ax
    jl .out
    mov ax,[bp+6]
    cmp ax,[_xc_cy1]
    jge .y1
    mov ax,[_xc_cy1]
.y1: mov cx,[bp+10]
    cmp cx,[_xc_cy2]
    jle .y2
    mov cx,[_xc_cy2]
.y2: sub cx,ax
    jl .out
    inc cx
    mov [bp-4],cx                       ; rows
    push bx
    call xc_row80                       ; DI = y1 * 80
    pop bx
    mov al,[bp+12]
    and al,3
    mov ah,55h
    mul ah
    mov [bp-6],al                       ; the colour's byte pattern
    mov cx,[bp-2]
    and cl,3
    shl cl,1
    mov al,0FFh
    shr al,cl
    mov [bp-8],al                       ; left mask
    mov cx,bx
    and cl,3
    mov ch,3
    sub ch,cl
    mov cl,ch
    shl cl,1
    mov al,0FFh
    shl al,cl
    mov [bp-10],al                      ; right mask
    mov ax,[bp-2]
    shr ax,1
    shr ax,1
    add di,ax
    shr bx,1
    shr bx,1
    sub bx,ax                           ; BX = right byte - left byte
    mov es,[_xc_fseg]
    cld
.row:
    push di
    mov ah,[bp-6]
    mov al,[bp-8]
    test bx,bx
    jnz .wide
    and al,[bp-10]                      ; one byte: both ends
    call xc_fmask
    jmp short .rowdone
.wide:
    call xc_fmask
    inc di
    mov cx,bx
    dec cx
    jcxz .right
    mov al,ah
    rep stosb
.right:
    mov al,[bp-10]
    call xc_fmask
.rowdone:
    pop di
    add di,XC_STRIDE
    dec word [bp-4]
    jnz .row
.out:
    pop es
    add sp,12                           ; the locals (pushes above are popped)
    pop bp
    ret
; [es:di] = ([es:di] & ~AL) | (AH & AL). Keeps AH. Clobbers AL, DL.
xc_fmask:
    mov dl,al
    not dl
    and dl,[es:di]
    and al,ah
    or al,dl
    mov [es:di],al
    ret

; ---- one pixel, and dotted or solid lines of them ------------------------------
; AX = x, DX = y, BL = colour 0..3, ES = the frame. Held to the clip.
; Clobbers AX, CX, DX, DI.
xc_pset:
    cmp ax,[_xc_cx1]
    jl .out
    cmp ax,[_xc_cx2]
    jg .out
    cmp dx,[_xc_cy1]
    jl .out
    cmp dx,[_xc_cy2]
    jg .out
    mov cx,ax
    mov ax,dx
    call xc_row80
    mov ax,cx
    shr ax,1
    shr ax,1
    add di,ax
    and cl,3
    mov ch,3
    sub ch,cl
    mov cl,ch
    shl cl,1                            ; 2 * (3 - x & 3)
    mov al,3
    shl al,cl
    mov ah,bl
    and ah,3
    shl ah,cl
    not al
    and al,[es:di]
    or al,ah
    mov [es:di],al
.out:
    ret

; void xc_hline(int x1, int x2, int y, int colour, int dash)
; void xc_vline(int x, int y1, int y2, int colour, int dash)
; dash 1: two pixels on, two off (the invalid-placement outline).
_xc_hline:
    push bp
    mov bp,sp
    push es
    mov es,[_xc_fseg]
    mov si,[bp+4]
.px:
    cmp si,[bp+6]
    jg .out
    cmp word [bp+12],0
    je .draw
    test si,2
    jnz .skip
.draw:
    mov ax,si
    mov dx,[bp+8]
    mov bl,[bp+10]
    call xc_pset
.skip:
    inc si
    jmp short .px
.out:
    pop es
    pop bp
    ret
_xc_vline:
    push bp
    mov bp,sp
    push es
    mov es,[_xc_fseg]
    mov si,[bp+6]
.px:
    cmp si,[bp+8]
    jg .out
    cmp word [bp+12],0
    je .draw
    test si,2
    jnz .skip
.draw:
    mov ax,[bp+4]
    mov dx,si
    mov bl,[bp+10]
    call xc_pset
.skip:
    inc si
    jmp short .px
.out:
    pop es
    pop bp
    ret

; void xc_dot(int x, int y, int colour): one pixel (a snow flake).
_xc_dot:
    push bp
    mov bp,sp
    push es
    mov es,[_xc_fseg]
    mov ax,[bp+4]
    mov dx,[bp+6]
    mov bl,[bp+8]
    call xc_pset
    pop es
    pop bp
    ret

; ---- a pre-masked 2bpp sprite (XMASTREE-SPEC 14.2) --------------------------------
; void xc_spr(unsigned seg, unsigned off, int sx, int sy)
; Record: db wb, db flags (bit1), dw h; each row wb mask bytes (both bits of a
; drawn pixel set) then wb colour bytes, zero outside the mask. Drawn with its
; top left at (sx, sy), shifted right by sx & 3 pixels, held to the clip. The
; columns the clip allows are found ONCE, so a row is two passes with no
; tests: AND the shifted mask out, OR the shifted colour in, each byte one
; 16-bit shift of (previous byte : this byte).
;   [bp-2] wb   [bp-4] rows left   [bp-6] bytes a row (main)   [bp-8] tail
;   [bp-10] row source (mask byte i0)   [bp-12] row destination
;   [bp-14] i0   [bp-16] the shift in bits
_xc_spr:
    push bp
    mov bp,sp
    sub sp,16
    push ds
    push es
    mov es,[bp+4]
    mov si,[bp+6]
    xor ax,ax
    mov al,[es:si]
    test ax,ax
    jz .out
    mov [bp-2],ax                       ; wb
    mov ax,[es:si+2]
    test ax,ax
    jz .out
    mov [bp-4],ax                       ; h
    add si,4
    mov ax,[bp+8]                       ; sx
    mov cx,ax
    and cx,3
    shl cx,1
    mov [bp-16],cx
    sar ax,1
    sar ax,1                            ; the first byte column (floor)
    mov di,ax
    ; i0 = max(0, clip column 1 - col)
    mov dx,[_xc_cx1]
    shr dx,1
    shr dx,1
    sub dx,ax
    jge .a
    xor dx,dx
.a: mov [bp-14],dx
    ; i1 = min(last output byte, clip column 2 - col)
    mov bx,[bp-2]                       ; shifted: wb + 1 bytes out, last = wb
    test cx,cx
    jnz .b
    dec bx                              ; unshifted: wb bytes, last = wb - 1
.b: mov cx,[_xc_cx2]
    shr cx,1
    shr cx,1
    sub cx,ax
    cmp cx,bx
    jle .c
    mov cx,bx
.c: cmp cx,dx
    jl .out
    xor bx,bx                           ; the tail: output byte wb (no source)
    cmp cx,[bp-2]
    jne .d
    inc bx
    dec cx
.d: mov [bp-8],bx
    sub cx,dx
    inc cx                              ; main bytes, 0 when only the tail shows
    mov [bp-6],cx
    ; rows: skip those above the clip, stop at its bottom
    mov ax,[bp+10]                      ; sy
    mov bx,[_xc_cy1]
    sub bx,ax
    jle .e
    cmp bx,[bp-4]
    jge .out
    sub [bp-4],bx
    add ax,bx
    push ax
    mov ax,[bp-2]
    shl ax,1
    mul bx
    add si,ax                           ; 2 * wb bytes a skipped row
    pop ax
.e: mov bx,[_xc_cy2]
    sub bx,ax
    jl .out
    inc bx
    cmp bx,[bp-4]
    jge .f
    mov [bp-4],bx
.f: push di
    call xc_row80                       ; DI = y * 80
    pop ax
    add di,ax
    add di,[bp-14]
    mov [bp-12],di
    add si,[bp-14]
    mov [bp-10],si
    mov ax,[_xc_fseg]                   ; the last read of our own data
    mov ds,[bp+4]                       ; DS = the sprite
    mov es,ax                           ; ES = the frame
    mov cl,[bp-16]
    cld
.row:
    ; pass 1: the mask
    mov si,[bp-10]
    mov di,[bp-12]
    xor bh,bh
    cmp word [bp-14],0
    je .m0
    mov bh,[si-1]
.m0: mov ch,[bp-6]
    test ch,ch
    jz .mt
.m: mov ah,bh
    lodsb
    mov bh,al
    shr ax,cl
    not al
    and [es:di],al
    inc di
    dec ch
    jnz .m
.mt: cmp byte [bp-8],0
    je .pass2
    mov ah,bh
    xor al,al
    shr ax,cl
    not al
    and [es:di],al
.pass2:
    ; pass 2: the colour
    mov si,[bp-10]
    add si,[bp-2]
    mov di,[bp-12]
    xor bh,bh
    cmp word [bp-14],0
    je .c0
    mov bh,[si-1]
.c0: mov ch,[bp-6]
    test ch,ch
    jz .ct
.cc: mov ah,bh
    lodsb
    mov bh,al
    shr ax,cl
    or [es:di],al
    inc di
    dec ch
    jnz .cc
.ct: cmp byte [bp-8],0
    je .next
    mov ah,bh
    xor al,al
    shr ax,cl
    or [es:di],al
.next:
    mov ax,[bp-2]
    shl ax,1
    add [bp-10],ax
    add word [bp-12],XC_STRIDE
    dec word [bp-4]
    jnz .row
.out:
    pop es
    pop ds
    add sp,16                           ; the locals (pushes above are popped)
    pop bp
    ret

; ---- text: 8x8 cells of the kernel's glyphs (copied by xc_font_copy) -----------
; void xc_text(int x, int y, const char *s, int ink, int paper): x a multiple
; of 4 (one cell is two bytes), opaque: ground and glyph in one store, so no
; pixel is written twice (the font_run rule, CLAUDE.md). Held to the clip by
; row and by byte.
;   [bp-2] ink pattern  [bp-4] paper pattern  [bp-6] byte column
;   [bp-8] clip column 1  [bp-10] clip column 2
; THE FAST PATH (the profile's finding: text was most of every panel and
; strip slice at 0.67 ms a cell): when the whole string lies inside the clip's
; byte columns - every panel and strip line does - the clip's rows are found
; once, each cell's glyph pointer once, and a glyph row is two lookups in a
; 16-byte ink/paper table and one word store. ~0.2 ms a cell on the 8088.
; Anything clipped sideways takes the general body (xc_text_slow) below.
;   [bp-2] rows  [bp-4] first glyph row  [bp-6] first destination
;   [bp-8] the string pointer
_xc_text:
    push bp
    mov bp,sp
    sub sp,8
    push es
    push si
    push di
    ; the cell table: tab[n] = (expand[n] & (ink ^ paper)) ^ paper
    mov al,[bp+10]
    and al,3
    mov ah,55h
    mul ah
    mov cl,al
    mov al,[bp+12]
    and al,3
    mov ah,55h
    mul ah
    mov ch,al
    xor cl,ch
    xor bx,bx
.tb:
    mov al,[xc_expand+bx]
    and al,cl
    xor al,ch
    mov [xc_ttab+bx],al
    inc bx
    cmp bx,16
    jb .tb
    ; the string's byte columns, against the clip's
    mov dx,[bp+4]
    sar dx,1
    sar dx,1                            ; DX = the first byte column
    mov si,[bp+8]
    xor cx,cx
.len:
    cmp byte [si],0
    je .lend
    inc si
    inc cx
    jmp short .len
.lend:
    test cx,cx
    jnz .some
    jmp .done
.some:
    mov ax,[_xc_cx1]
    shr ax,1
    shr ax,1
    cmp dx,ax
    jl .slow
    mov bx,cx
    shl bx,1
    add bx,dx
    dec bx                              ; the last byte column
    mov ax,[_xc_cx2]
    shr ax,1
    shr ax,1
    cmp bx,ax
    jg .slow
    ; the rows: r0 = max(y, cy1), r1 = min(y + 7, cy2)
    mov ax,[bp+6]
    cmp ax,[_xc_cy1]
    jge .r0
    mov ax,[_xc_cy1]
.r0:
    mov bx,[bp+6]
    add bx,7
    cmp bx,[_xc_cy2]
    jle .r1
    mov bx,[_xc_cy2]
.r1:
    sub bx,ax
    jl .done
    inc bx
    mov [bp-2],bx
    mov bx,ax
    sub bx,[bp+6]
    mov [bp-4],bx
    push dx
    call xc_row80                       ; DI = r0 * 80 (clobbers DX)
    pop dx
    add di,dx
    mov si,[bp+8]
    mov [bp-8],si
    mov es,[_xc_fseg]
    mov cl,4
    xor bx,bx
    cld
.ch:
    mov si,[bp-8]
    lodsb
    mov [bp-8],si
    test al,al
    jz .done
    sub al,32
    jb .sp
    cmp al,94
    jbe .gl
.sp: xor al,al
.gl: xor ah,ah
    shl ax,1
    shl ax,1
    shl ax,1
    add ax,[bp-4]
    add ax,_xc_font
    mov si,ax
    push di
    mov dx,[bp-2]
.rr:
    lodsb                               ; the glyph row
    mov bl,al
    and bl,15
    mov ah,[xc_ttab+bx]                 ; right half (low nibble)
    mov bl,al
    shr bl,cl
    mov al,[xc_ttab+bx]                 ; left half
    stosw
    add di,XC_STRIDE - 2
    dec dx
    jnz .rr
    pop di
    inc di
    inc di
    jmp short .ch
.done:
    pop di
    pop si
    pop es
    add sp,8                            ; the locals (pushes above are popped)
    pop bp
    ret
.slow:
    pop di
    pop si
    pop es
    add sp,8
    pop bp
    jmp xc_text_slow                    ; the same arguments, sideways clipping

; the general body: any clip, cell by cell and row by row
xc_text_slow:
    push bp
    mov bp,sp
    sub sp,10
    push es
    mov es,[_xc_fseg]
    mov al,[bp+10]
    and al,3
    mov ah,55h
    mul ah
    mov [bp-2],ax
    mov al,[bp+12]
    and al,3
    mov ah,55h
    mul ah
    mov [bp-4],ax
    mov ax,[bp+4]
    sar ax,1
    sar ax,1
    mov [bp-6],ax
    mov ax,[_xc_cx1]
    shr ax,1
    shr ax,1
    mov [bp-8],ax
    mov ax,[_xc_cx2]
    shr ax,1
    shr ax,1
    mov [bp-10],ax
    mov si,[bp+8]
    cld
.ch:
    lodsb
    test al,al
    jz .out
    push si
    sub al,32
    jb .sp
    cmp al,94
    jbe .gl
.sp: xor al,al
.gl: xor ah,ah
    shl ax,1
    shl ax,1
    shl ax,1
    add ax,_xc_font
    mov si,ax
    mov dx,[bp+6]                       ; y
    mov cx,8
.r:
    cmp dx,[_xc_cy1]
    jl .rnext
    cmp dx,[_xc_cy2]
    jg .rnext
    push cx
    push dx
    mov ax,dx
    call xc_row80
    mov bx,[bp-6]
    add di,bx
    mov dl,[si]                         ; the glyph row
    mov cl,4
    mov al,dl
    shr al,cl
    call xc_tbyte
    inc bx
    inc di
    mov al,dl
    and al,15
    call xc_tbyte
    pop dx
    pop cx
.rnext:
    inc si
    inc dx
    loop .r
    pop si
    add word [bp-6],2
    jmp short .ch
.out:
    pop es
    add sp,10                           ; the locals (pushes above are popped)
    pop bp
    ret
; AL = a nibble of glyph, BX = its byte column, ES:DI the frame byte.
; Clobbers AX. Keeps BX, DX, DI.
xc_tbyte:
    cmp bx,[bp-8]
    jl .no
    cmp bx,[bp-10]
    jg .no
    push bx
    mov bl,al
    xor bh,bh
    mov al,[xc_expand+bx]
    mov ah,[bp-2]
    xor ah,[bp-4]
    and al,ah
    xor al,[bp-4]
    mov [es:di],al
    pop bx
.no:
    ret
xc_expand: db 0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255

; ---- a half-size picture (the room picker's preview) ---------------------------
; void xc_half(unsigned seg, unsigned off, int bx, int y): a 320 x 200 linear
; picture at seg:off drawn 160 x 100 with its top left at byte column bx (40
; bytes wide), row y: every other row, pixels 0 and 2 of each source byte.
; Held to the clip by row.
_xc_half:
    push bp
    mov bp,sp
    sub sp,2
    push ds
    push es
    mov ax,[bp+10]
    call xc_row80
    add di,[bp+8]
    mov bx,[bp+10]                      ; BX = the destination row
    mov si,[bp+6]
    mov word [bp-2],100
    mov ax,[_xc_cy1]
    mov dx,[_xc_cy2]
    mov es,[_xc_fseg]
    mov ds,[bp+4]
    cld
.row:
    cmp bx,ax
    jl .skip
    cmp bx,dx
    jg .skip
    push ax
    push dx
    push si
    push di
    mov cx,40
.b:
    lodsw                               ; AL = pixels 0-3, AH = 4-7
    mov dl,al
    and dl,0C0h                         ; p0
    mov dh,al
    and dh,0Ch                          ; p2
    shl dh,1
    shl dh,1
    or dl,dh                            ; p0 p2 in bits 7-4
    mov dh,ah
    and dh,0C0h                         ; p4
    shr dh,1
    shr dh,1
    shr dh,1
    shr dh,1
    or dl,dh
    and ah,0Ch                          ; p6
    shr ah,1
    shr ah,1
    or dl,ah
    mov al,dl
    stosb
    loop .b
    pop di
    pop si
    pop dx
    pop ax
.skip:
    add si,2 * XC_STRIDE
    add di,XC_STRIDE
    inc bx
    dec word [bp-2]
    jnz .row
    pop es
    pop ds
    add sp,2                           ; the locals (pushes above are popped)
    pop bp
    ret

; ---- a small box of the frame to and from our segment (the pointer) -----------
; void xc_grab(void *buf, int bx, int y, int nb, int nr, int back)
; back 0: nb x nr bytes of the frame at (bx, y) into buf; 1: buf into it.
_xc_grab:
    push bp
    mov bp,sp
    push es
    mov es,[_xc_fseg]
    mov ax,[bp+8]
    call xc_row80
    add di,[bp+6]
    mov si,[bp+4]
    mov dx,[bp+12]
    cld
.row:
    mov cx,[bp+10]
    jcxz .out
    push di
.b: cmp word [bp+14],0
    jne .put
    mov al,[es:di]
    mov [si],al
    jmp short .nb
.put:
    mov al,[si]
    mov [es:di],al
.nb:
    inc si
    inc di
    loop .b
    pop di
    add di,XC_STRIDE
    dec dx
    jnz .row
.out:
    pop es
    pop bp
    ret

; ---- the kernel's 8x8 glyphs, copied before the mode changes (SPEC.md 53.7) ---
; int xc_font_copy(void): 0 copied, -1 the table does not cover 32..126.
; From apps/boratype/bt_native.inc (_bt_copy_font).
_xc_font_copy:
    push bp
    push es
    call OSAPI_FONT_GLYPHS              ; DX:SI table, AL first, AH last
    mov bx,-1
    cmp al,32
    ja .out
    cmp ah,126
    jb .out
    xor ah,ah
    mov bx,32
    sub bx,ax
    shl bx,1
    shl bx,1
    shl bx,1
    add si,bx
    mov es,dx
    mov di,_xc_font
    mov cx,760
.copy:
    mov al,[es:si]
    mov [di],al
    inc si
    inc di
    loop .copy
    xor bx,bx
.out:
    mov ax,bx
    pop es
    pop bp
    ret

section .bss
_xc_fseg: resw 1                        ; the frame's claim (os88_onmove keeps it)
_xc_vseg: resw 1                        ; FSI_SEG: B800
_xc_cx1:  resw 1
_xc_cy1:  resw 1
_xc_cx2:  resw 1
_xc_cy2:  resw 1
_xc_font: resb 768
xc_ttab:  resb 16                       ; xc_text's ink/paper cell table
section .text
