; PrintWorks XT unified canvas + 1bpp printer band rasterizer.
; Rides directly on apps/breadxt/draw.inc's active strip (bx_bs:bx_band) when
; pw_pband_on == 0, OR renders into a 1bpp MSB-first printer band claim when
; pw_pband_on == 1 - guaranteeing screen, preview, and printer share ONE engine.
; Near cdecl; preserves BP, DS, ES, DF (SPEC.md 73.3).
section .text

; ---- target & clip control --------------------------------------------------

; void pw_pband_set(unsigned seg, unsigned stride, int w_px, int y0, int h_px)
_pw_pband_set:
    push bp
    mov bp,sp
    mov ax,[bp+4]
    mov [pw_pb_seg],ax
    mov ax,[bp+6]
    mov [pw_pb_str],ax
    mov ax,[bp+8]
    mov [pw_pb_w],ax
    mov ax,[bp+10]
    mov [pw_pb_y0],ax
    mov ax,[bp+12]
    mov [pw_pb_h],ax
    mov byte [pw_pb_on],1
    pop bp
    ret

; void pw_pband_off(void)
_pw_pband_off:
    mov byte [pw_pb_on],0
    ret

; void pw_clip_set(int x1, int y1, int x2, int y2)
_pw_clip_set:
    push bp
    mov bp,sp
    mov ax,[bp+4]
    mov [pw_cl_x1],ax
    mov ax,[bp+6]
    mov [pw_cl_y1],ax
    mov ax,[bp+8]
    mov [pw_cl_x2],ax
    mov ax,[bp+10]
    mov [pw_cl_y2],ax
    mov byte [pw_cl_on],1
    pop bp
    ret

; void pw_clip_clear(void)
_pw_clip_clear:
    mov byte [pw_cl_on],0
    ret

; void pw_strip_y(int *y0, int *y1)
; Returns active screen strip or printer band inclusive [y0..y1] for fast culling.
_pw_strip_y:
    push bp
    mov bp,sp
    push si
    cmp byte [pw_pb_on],0
    jne .pb
    mov ax,[bx_y0]
    mov dx,ax
    add dx,[bx_h]
    dec dx
    jmp short .st
.pb:
    mov ax,[pw_pb_y0]
    mov dx,ax
    add dx,[pw_pb_h]
    dec dx
.st:
    mov si,[bp+4]
    mov [si],ax
    mov si,[bp+6]
    mov [si],dx
    pop si
    pop bp
    ret

; int pw_vec_copy(unsigned vseg, int idx, void *dst, int cap)
; Copies vector stream `idx` from 'PV' bank `vseg` into near buffer `dst` (max `cap`).
; Returns copied byte length (or 0 if absent).
_pw_vec_copy:
    push bp
    mov bp,sp
    push si
    push di
    push ds
    push es
    mov ax,[bp+4]                   ; vseg
    test ax,ax
    jz .zero
    mov es,ax
    cmp word [es:0],'PV'
    jne .zero
    mov bx,[bp+6]                   ; idx
    cmp bx,[es:2]
    jae .zero
    shl bx,1
    mov si,[es:bx+4]                ; stream start offset
    test si,si
    jz .zero
    mov cx,[es:bx+6]                ; next offset (table has count+1 entries)
    sub cx,si
    jbe .zero
    cmp cx,[bp+10]                  ; cap
    jbe .clok
    mov cx,[bp+10]
.clok:
    mov di,[bp+8]                   ; dst (near DS)
    mov ax,ds
    push es
    pop ds                          ; DS = vseg
    mov es,ax                       ; ES = app DS
    mov ax,cx                       ; return len
    cld
    rep movsb
    pop es
    pop ds
    pop di
    pop si
    pop bp
    ret
.zero:
    xor ax,ax
    pop es
    pop ds
    pop di
    pop si
    pop bp
    ret

; ---- internal pixel plotter -------------------------------------------------
; pw_putpx: AX = x, BX = y, DL = colour (0..15; in 1bpp printer mode uses 2x2
; Bayer threshold: 0=black ink, 15=white paper; DL=0xFE forces black ink,
; DL=0xFF forces white paper). Preserves AX, BX, CX, DX, SI, DI, ES.
pw_putpx:
    cmp byte [pw_cl_on],0
    je .nocl
    cmp ax,[pw_cl_x1]
    jl .ret
    cmp ax,[pw_cl_x2]
    jg .ret
    cmp bx,[pw_cl_y1]
    jl .ret
    cmp bx,[pw_cl_y2]
    jg .ret
.nocl:
    cmp byte [pw_pb_on],0
    jne .pband
    ; Screen band (draw.inc): convert screen (AX,BX) to strip-local
    push ax
    push bx
    push dx
    sub ax,[bx_x0]
    jb .s_out
    cmp ax,[bx_w]
    jae .s_out
    sub bx,[bx_y0]
    jb .s_out
    cmp bx,[bx_h]
    jae .s_out
    push ax
    mov al,dl
    cmp al,0FEh
    jne .s_c1
    xor al,al                       ; forced black
.s_c1:
    cmp al,0FFh
    jne .s_c2
    mov al,15                       ; forced white
.s_c2:
    push bx
    push cx
    push si
    push di
    call bx_solid
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    call bx_plot
.s_out:
    pop dx
    pop bx
    pop ax
.ret:
    ret
.pband:
    ; 1bpp printer band: 1 = black ink, 0 = white paper
    test ax,ax
    jl .ret
    cmp ax,[pw_pb_w]
    jge .ret
    push bx
    sub bx,[pw_pb_y0]
    jl .p_out
    cmp bx,[pw_pb_h]
    jge .p_out
    push ax
    push cx
    push dx
    push di
    push es
    ; Determine ink bit (0 = white, 1 = black)
    mov dh,1
    cmp dl,0FEh
    je .p_ink
    xor dh,dh
    cmp dl,0FFh
    je .p_ink
    ; Look up 2x2 Bayer level from pw_mono_lvl[dl & 15]
    push bx
    mov bl,dl
    and bx,15
    mov cl,[pw_mono_lvl+bx]
    pop bx
    cmp cl,0
    je .p_ink                       ; dh=0 white
    cmp cl,4
    jae .p_set1
    ; Bayer rank at (x&1, y&1)
    mov ch,al
    and ch,1
    mov dh,bl
    add dh,[pw_pb_y0]
    and dh,1
    shl dh,1
    or ch,dh
    push bx
    xor bh,bh
    mov bl,ch
    mov ch,[pw_bayer_rank+bx]
    pop bx
    xor dh,dh
    cmp ch,cl
    jae .p_ink
.p_set1:
    mov dh,1
.p_ink:
    ; Byte offset = bx * pw_pb_str + (ax >> 3), bit = 0x80 >> (ax & 7)
    push dx                         ; save ink bit in DH
    mov di,ax
    mov cl,al
    and cl,7
    shr di,1
    shr di,1
    shr di,1
    mov ax,[pw_pb_str]
    mul bx
    add di,ax
    mov es,[pw_pb_seg]
    mov al,80h
    shr al,cl
    pop dx
    test dh,dh
    jz .p_clr
    or [es:di],al
    jmp short .p_done
.p_clr:
    not al
    and [es:di],al
.p_done:
    pop es
    pop di
    pop dx
    pop cx
    pop ax
.p_out:
    pop bx
    ret

; void pw_px(int x, int y, int col)
_pw_px:
    push bp
    mov bp,sp
    mov ax,[bp+4]
    mov bx,[bp+6]
    mov dl,[bp+8]
    call pw_putpx
    pop bp
    ret

; ---- 8x8 pattern fill -------------------------------------------------------

; void pw_rect_pat(int x1, int y1, int x2, int y2, int fg, int bg, int pat)
; bg < 0 means transparent background (only set pattern bits drawn in fg).
; pat = 0..7 (0=solid, 1=50%, 2=25%, 3=75%, 4=horiz, 5=vert, 6=diag, 7=cross).
_pw_rect_pat:
    push bp
    mov bp,sp
    push si
    push di
    mov ax,[bp+4]                   ; x1
    mov bx,[bp+6]                   ; y1
    mov cx,[bp+8]                   ; x2
    mov dx,[bp+10]                  ; y2
    cmp ax,cx
    jle .xok
    xchg ax,cx
.xok:
    cmp bx,dx
    jle .yok
    xchg bx,dx
.yok:
    ; Intersect with active strip/pband vertical range first (huge XT speedup!)
    cmp byte [pw_pb_on],0
    jne .ypb
    mov si,[bx_y0]
    cmp bx,si
    jge .ys1
    mov bx,si
.ys1:
    add si,[bx_h]
    dec si
    cmp dx,si
    jle .ys2
    mov dx,si
.ys2:
    jmp short .ycl
.ypb:
    mov si,[pw_pb_y0]
    cmp bx,si
    jge .yp1
    mov bx,si
.yp1:
    add si,[pw_pb_h]
    dec si
    cmp dx,si
    jle .ycl
    mov dx,si
.ycl:
    cmp byte [pw_cl_on],0
    je .yrdy
    cmp ax,[pw_cl_x1]
    jge .cx1
    mov ax,[pw_cl_x1]
.cx1:
    cmp cx,[pw_cl_x2]
    jle .cx2
    mov cx,[pw_cl_x2]
.cx2:
    cmp bx,[pw_cl_y1]
    jge .cy1
    mov bx,[pw_cl_y1]
.cy1:
    cmp dx,[pw_cl_y2]
    jle .yrdy
    mov dx,[pw_cl_y2]
.yrdy:
    cmp ax,cx
    jg .done
    cmp bx,dx
    jg .done
    ; Fast path: solid screen fill (pat==0 && pw_pb_on==0) uses draw.inc bx_rect!
    cmp byte [pw_pb_on],0
    jne .slow
    cmp word [bp+16],0
    jne .slow
    push ax
    push bx
    push cx
    push dx
    mov al,[bp+12]
    call bx_solid
    pop dx
    pop cx
    pop bx
    pop ax
    call bx_rect
    jmp short .done
.slow:
    mov [pw_rp_x1],ax
    mov [pw_rp_x2],cx
    mov [pw_rp_y2],dx
    mov si,[bp+16]
    and si,7
    shl si,1
    shl si,1
    shl si,1
    add si,pw_pat8                  ; SI -> 8 pattern bytes
.row:
    cmp bx,[pw_rp_y2]
    jg .done
    mov di,bx
    and di,7
    add di,si
    mov ch,[di]                     ; pattern byte for row y
    mov ax,[pw_rp_x1]
.col:
    cmp ax,[pw_rp_x2]
    jg .nextr
    mov cl,al
    and cl,7
    mov dl,80h
    shr dl,cl
    test ch,dl
    jz .bgpx
    mov dl,[bp+12]                  ; fg
    call pw_putpx
    jmp short .nextc
.bgpx:
    mov dx,[bp+14]                  ; bg
    test dx,dx
    js .nextc                       ; transparent bg
    call pw_putpx
.nextc:
    inc ax
    jmp short .col
.nextr:
    inc bx
    jmp short .row
.done:
    pop di
    pop si
    pop bp
    ret

; ---- Bresenham line ---------------------------------------------------------

; void pw_line(int x0, int y0, int x1, int y1, int col, int thick)
_pw_line:
    push bp
    mov bp,sp
    push si
    push di
    mov ax,[bp+4]                   ; x0
    mov bx,[bp+6]                   ; y0
    mov cx,[bp+8]                   ; x1
    mov dx,[bp+10]                  ; y1
    ; Quick vertical band rejection (if both y outside strip +/- thick)
    mov si,[bp+14]
    cmp si,1
    jae .th_ok
    mov si,1
.th_ok:
    mov [pw_ln_th],si
    mov [pw_ln_x0],ax
    mov [pw_ln_y0],bx
    mov [pw_ln_x1],cx
    mov [pw_ln_y1],dx
    ; dx = |x1 - x0|, sx = +-1
    sub cx,ax
    mov word [pw_ln_sx],1
    jge .dxp
    neg cx
    mov word [pw_ln_sx],-1
.dxp:
    mov [pw_ln_dx],cx
    ; dy = -|y1 - y0|, sy = +-1
    sub dx,bx
    mov word [pw_ln_sy],1
    jge .dyp
    neg dx
    mov word [pw_ln_sy],-1
.dyp:
    neg dx
    mov [pw_ln_dy],dx
    add cx,dx                       ; err = dx + dy
    mov [pw_ln_err],cx
.step:
    mov ax,[pw_ln_x0]
    mov bx,[pw_ln_y0]
    mov dl,[bp+12]
    cmp word [pw_ln_th],1
    ja .thick
    call pw_putpx
    jmp short .adv
.thick:
    ; Draw small square of size thick centered on (x,y)
    mov cx,[pw_ln_th]
    mov si,cx
    shr si,1
    sub ax,si
    sub bx,si
    push ax
    mov di,cx
.ty:
    pop ax
    push ax
    push cx
.tx:
    call pw_putpx
    inc ax
    loop .tx
    pop cx
    inc bx
    dec di
    jnz .ty
    pop ax
.adv:
    mov ax,[pw_ln_x0]
    cmp ax,[pw_ln_x1]
    jne .more
    mov bx,[pw_ln_y0]
    cmp bx,[pw_ln_y1]
    je .done
.more:
    mov ax,[pw_ln_err]
    shl ax,1                        ; e2 = 2 * err
    cmp ax,[pw_ln_dy]
    jl .noy
    mov dx,[pw_ln_dy]
    add [pw_ln_err],dx
    mov dx,[pw_ln_sx]
    add [pw_ln_x0],dx
.noy:
    cmp ax,[pw_ln_dx]
    jg .step
    mov dx,[pw_ln_dx]
    add [pw_ln_err],dx
    mov dx,[pw_ln_sy]
    add [pw_ln_y0],dx
    jmp short .step
.done:
    pop di
    pop si
    pop bp
    ret

; ---- Span-based midpoint ellipse (filled + stroked) -------------------------

; void pw_ellipse(int cx, int cy, int rx, int ry, int stroke, int fill, int pat, int thick)
; stroke < 0 = no stroke; fill < 0 = no fill.
; Scanline-evaluated over active strip rows only -> zero wasted work on 8088!
_pw_ellipse:
    push bp
    mov bp,sp
    push si
    push di
    mov ax,[bp+8]                   ; rx
    mov bx,[bp+10]                  ; ry
    cmp ax,1
    jl .done
    cmp bx,1
    jl .done
    ; Determine visible y range inside current strip/pband
    mov si,[bp+6]
    sub si,bx                       ; top = cy - ry
    mov di,[bp+6]
    add di,bx                       ; bot = cy + ry
    cmp byte [pw_pb_on],0
    jne .epb
    cmp si,[bx_y0]
    jge .es1
    mov si,[bx_y0]
.es1:
    mov ax,[bx_y0]
    add ax,[bx_h]
    dec ax
    cmp di,ax
    jle .es2
    mov di,ax
.es2:
    jmp short .ecl
.epb:
    cmp si,[pw_pb_y0]
    jge .ep1
    mov si,[pw_pb_y0]
.ep1:
    mov ax,[pw_pb_y0]
    add ax,[pw_pb_h]
    dec ax
    cmp di,ax
    jle .ecl
    mov di,ax
.ecl:
    cmp si,di
    jg .done
    mov [pw_el_y],si
    mov [pw_el_y2],di
    ; For each visible row y, compute half-width hw = rx * isqrt(ry^2 - dy^2) / ry
    ; using 32-bit integer arithmetic (exact, no float, fast on 8086).
.row:
    mov ax,[pw_el_y]
    cmp ax,[pw_el_y2]
    jg .done
    sub ax,[bp+6]                   ; dy = y - cy
    jge .dyp
    neg ax
.dyp:
    mov bx,[bp+10]                  ; ry
    cmp ax,bx
    ja .nextr
    ; Compute DX:AX = ry*ry - dy*dy
    push ax
    mov ax,bx
    mul bx                          ; DX:AX = ry^2
    mov [pw_el_tlo],ax
    mov [pw_el_thi],dx
    pop ax
    mul ax                          ; DX:AX = dy^2
    sub [pw_el_tlo],ax
    sbb [pw_el_thi],dx
    ; Scale by rx^2? Instead, binary search hw in [0..rx] where
    ; hw^2 * ry^2 <= (ry^2 - dy^2) * rx^2 -> even simpler: compute isqrt(ry^2 - dy^2)
    ; scaled by 16 for sub-pixel accuracy!
    ; Shift (ry^2 - dy^2) left by 8 (x256 -> sqrt gives 16x), max ry=320 -> 102400*256 = 26M fits 32-bit!
    mov ax,[pw_el_tlo]
    mov dx,[pw_el_thi]
    mov cx,8
.sh:
    shl ax,1
    rcl dx,1
    loop .sh
    call pw_isqrt32                 ; AX = isqrt(256*(ry^2-dy^2)) (0..5120)
    mul word [bp+8]                 ; DX:AX = s * rx
    mov cx,[bp+10]                  ; ry
    shl cx,1
    shl cx,1
    shl cx,1
    shl cx,1                        ; cx = 16 * ry
    cmp dx,cx
    jae .clhw
    div cx                          ; AX = outer half-width hw
    jmp short .got_hw
.clhw:
    mov ax,[bp+8]
.got_hw:
    mov [pw_el_hw],ax
    ; Fill span [cx - hw .. cx + hw] if fill >= 0
    cmp word [bp+14],0
    jl .nostroke_chk
    mov ax,[bp+4]
    sub ax,[pw_el_hw]
    mov cx,[bp+4]
    add cx,[pw_el_hw]
    mov bx,[pw_el_y]
    push word [bp+16]               ; pat
    mov dx,-1
    push dx                         ; transparent bg
    push word [bp+14]               ; fill fg
    push bx
    push cx
    push bx
    push ax
    call _pw_rect_pat
    add sp,14
.nostroke_chk:
    cmp word [bp+12],0
    jl .nextr
    ; Compute inner half-width for stroke (rx - thick, ry - thick)
    mov cx,[bp+18]                  ; thick
    cmp cx,1
    jae .tk1
    mov cx,1
.tk1:
    mov ax,[bp+8]
    sub ax,cx                       ; irx
    mov bx,[bp+10]
    sub bx,cx                       ; iry
    mov si,-1                       ; ihw = -1 means whole span is stroke
    cmp ax,1
    jl .draw_st
    cmp bx,1
    jl .draw_st
    mov dx,[pw_el_y]
    sub dx,[bp+6]
    jge .idyp
    neg dx
.idyp:
    cmp dx,bx
    jge .draw_st
    push ax                         ; save irx
    push bx                         ; save iry
    push dx                         ; save idy
    mov ax,bx
    mul bx
    mov [pw_el_tlo],ax
    mov [pw_el_thi],dx
    pop ax                          ; idy
    mul ax
    sub [pw_el_tlo],ax
    sbb [pw_el_thi],dx
    mov ax,[pw_el_tlo]
    mov dx,[pw_el_thi]
    mov cx,8
.ish:
    shl ax,1
    rcl dx,1
    loop .ish
    call pw_isqrt32
    pop bx                          ; iry
    pop cx                          ; irx
    mul cx
    mov cx,bx
    shl cx,1
    shl cx,1
    shl cx,1
    shl cx,1
    cmp dx,cx
    jae .draw_st
    div cx
    mov si,ax                       ; SI = inner half-width
.draw_st:
    mov bx,[pw_el_y]
    mov dl,[bp+12]                  ; stroke color
    mov ax,[bp+4]
    sub ax,[pw_el_hw]               ; left outer
    mov cx,[bp+4]
    add cx,[pw_el_hw]               ; right outer
    test si,si
    js .st_full
    ; Left stroke [cx-hw .. cx-ihw]
    mov di,[bp+4]
    sub di,si
.stl:
    cmp ax,di
    jg .str0
    call pw_putpx
    inc ax
    jmp short .stl
.str0:
    ; Right stroke [cx+ihw .. cx+hw]
    mov ax,[bp+4]
    add ax,si
.str:
    cmp ax,cx
    jg .nextr
    call pw_putpx
    inc ax
    jmp short .str
.st_full:
    cmp ax,cx
    jg .nextr
    call pw_putpx
    inc ax
    jmp short .st_full
.nextr:
    inc word [pw_el_y]
    jmp .row
.done:
    pop di
    pop si
    pop bp
    ret

; pw_isqrt32: DX:AX = unsigned 32-bit -> AX = floor(sqrt(DX:AX)). Clobbers CX,DX.
pw_isqrt32:
    push bx
    push si
    push di
    xor bx,bx                       ; result
    xor si,si                       ; remainder hi
    xor di,di                       ; remainder lo
    mov cx,16
.lp:
    shl ax,1
    rcl dx,1
    rcl di,1
    rcl si,1
    shl ax,1
    rcl dx,1
    rcl di,1
    rcl si,1
    shl bx,1
    ; trial = (bx << 1) | 1  (fits in 17 bits -> check si:di >= (0:2*bx+1))
    push ax
    push dx
    mov ax,bx
    shl ax,1
    or ax,1
    xor dx,dx
    jnc .noc
    inc dx
.noc:
    cmp si,dx
    jb .no
    ja .yes
    cmp di,ax
    jb .no
.yes:
    sub di,ax
    sbb si,dx
    inc bx
.no:
    pop dx
    pop ax
    loop .lp
    mov ax,bx
    pop di
    pop si
    pop bx
    ret

; ---- Document font glyph renderer (PWFONT.BIN) ------------------------------

; int pw_font_adv(unsigned fseg, int font_id, int ch)
; Returns strike advance width of ch (or 6 if font absent).
_pw_font_adv:
    push bp
    mov bp,sp
    push es
    push si
    mov ax,[bp+4]
    test ax,ax
    jz .def
    mov es,ax
    mov bx,[bp+6]
    cmp bx,[es:2]
    jae .def
    shl bx,1
    mov si,[es:bx+4]                ; font record offset
    test si,si
    jz .def
    mov ax,[bp+8]
    sub al,[es:si+2]                ; first (32)
    cmp al,[es:si+3]                ; count (95)
    jae .def
    xor ah,ah
    add si,ax
    mov al,[es:si+16]               ; adv table starts at +16
    xor ah,ah
    pop si
    pop es
    pop bp
    ret
.def:
    mov ax,6
    pop si
    pop es
    pop bp
    ret

; int pw_font_h(unsigned fseg, int font_id)
_pw_font_h:
    push bp
    mov bp,sp
    push es
    push si
    mov ax,[bp+4]
    test ax,ax
    jz .def
    mov es,ax
    mov bx,[bp+6]
    cmp bx,[es:2]
    jae .def
    shl bx,1
    mov si,[es:bx+4]
    test si,si
    jz .def
    xor ax,ax
    mov al,[es:si]                  ; height
    pop si
    pop es
    pop bp
    ret
.def:
    mov ax,12
    pop si
    pop es
    pop bp
    ret

; void pw_glyph(unsigned fseg, int font_id, int ch, int x, int y,
;               int sc_num, int sc_den, int col, int style, int rot)
; style bits: 1=BOLD, 2=ITALIC, 4=OUTLINE, 8=SHADOW
; rot: 0=0, 1=90 CW, 2=180, 3=270 CW (rotated around glyph cell origin)
_pw_glyph:
    push bp
    mov bp,sp
    push es
    push si
    push di
    mov ax,[bp+4]
    test ax,ax
    jz .done
    mov es,ax
    mov bx,[bp+6]
    cmp bx,[es:2]
    jae .done
    shl bx,1
    mov si,[es:bx+4]                ; SI = font record base
    test si,si
    jz .done
    xor ax,ax
    mov al,[es:si]                  ; strike height
    mov [pw_gl_fh],ax
    mov ax,[bp+8]                   ; ch
    sub al,[es:si+2]
    cmp al,[es:si+3]
    jae .done
    xor ah,ah
    mov bx,ax
    shl bx,1
    mov di,[es:si+bx+16+95]         ; goff[ch - 32]
    test di,di
    jz .done
    add si,di                       ; ES:SI -> glyph header {w, h, lb, top}
    xor ax,ax
    mov al,[es:si]                  ; gw
    mov [pw_gl_w],ax
    mov al,[es:si+1]                ; gh
    mov [pw_gl_h],ax
    mov al,[es:si+2]                ; lb (signed)
    cbw
    mov [pw_gl_lb],ax
    mov al,[es:si+3]                ; top (signed)
    cbw
    mov [pw_gl_top],ax
    add si,4
    mov [pw_gl_src],si
    mov [pw_gl_seg],es
    mov ax,[pw_gl_w]
    add ax,7
    shr ax,1
    shr ax,1
    shr ax,1
    mov [pw_gl_str],ax
    ; Target scaled glyph pixel box:
    ; dst_w = max(1, (gw * sc_num + sc_den/2) / sc_den)
    ; dst_h = max(1, (gh * sc_num + sc_den/2) / sc_den)
    mov cx,[bp+16]                  ; sc_den
    cmp cx,1
    jae .denok
    mov cx,1
.denok:
    mov [pw_gl_den],cx
    mov ax,[pw_gl_w]
    mul word [bp+14]
    div cx
    cmp ax,1
    jae .dwok
    mov ax,1
.dwok:
    mov [pw_gl_dw],ax
    mov ax,[pw_gl_h]
    mul word [bp+14]
    div cx
    cmp ax,1
    jae .dhok
    mov ax,1
.dhok:
    mov [pw_gl_dh],ax
    ; Scaled lb and top offsets
    mov ax,[pw_gl_lb]
    imul word [bp+14]
    idiv cx
    mov [pw_gl_dlb],ax
    mov ax,[pw_gl_top]
    imul word [bp+14]
    idiv cx
    mov [pw_gl_dtop],ax
    ; Fast vertical strip rejection for rot == 0 (99% of glyphs — huge 8088 speedup!)
    cmp word [bp+22],0
    jne .no_vskip
    mov ax,[bp+12]                  ; y
    add ax,[pw_gl_dtop]
    sub ax,2                        ; outline/shadow top pad
    mov bx,ax
    add bx,[pw_gl_dh]
    add bx,5                        ; outline/shadow bottom pad
    cmp byte [pw_pb_on],0
    jne .gv_pb
    mov dx,[bx_y0]
    add dx,[bx_h]
    cmp ax,dx
    jge .done
    cmp bx,[bx_y0]
    jl .done
    jmp short .no_vskip
.gv_pb:
    mov dx,[pw_pb_y0]
    add dx,[pw_pb_h]
    cmp ax,dx
    jge .done
    cmp bx,[pw_pb_y0]
    jl .done
.no_vskip:
    mov word [pw_gl_dy],0
.yloop:
    mov ax,[pw_gl_dy]
    cmp ax,[pw_gl_dh]
    jae .done
    ; sy = (dy * gh) / dh
    mul word [pw_gl_h]
    div word [pw_gl_dh]
    mov [pw_gl_sy],ax
    ; Row byte address in glyph bitmap
    mul word [pw_gl_str]
    add ax,[pw_gl_src]
    mov [pw_gl_rptr],ax
    ; Italic shear offset: if style & 2, shear = (dh - 1 - dy) >> 2
    xor ax,ax
    test word [bp+20],2
    jz .noit
    mov ax,[pw_gl_dh]
    dec ax
    sub ax,[pw_gl_dy]
    shr ax,1
    shr ax,1
.noit:
    mov [pw_gl_shear],ax
    mov word [pw_gl_dx],0
.xloop:
    mov ax,[pw_gl_dx]
    cmp ax,[pw_gl_dw]
    jae .nexty
    ; sx = (dx * gw) / dw
    mul word [pw_gl_w]
    div word [pw_gl_dw]
    mov dx,ax                       ; save sx in DX
    mov cl,al
    and cl,7
    shr ax,1
    shr ax,1
    shr ax,1
    mov si,[pw_gl_rptr]
    add si,ax
    mov es,[pw_gl_seg]
    mov al,[es:si]
    mov ah,80h
    shr ah,cl
    test al,ah
    jnz .hit
    ; Stroke-preserving downsampling: when shrinking (dw < gw or dh < gh),
    ; check adjacent source pixel so 1px serif/italic strokes never vanish!
    mov bx,[pw_gl_dw]
    cmp bx,[pw_gl_w]
    jae .chk_sy2
    inc dx
    cmp dx,[pw_gl_w]
    jae .chk_sy2
    mov ax,dx
    mov cl,al
    and cl,7
    shr ax,1
    shr ax,1
    shr ax,1
    mov si,[pw_gl_rptr]
    add si,ax
    mov al,[es:si]
    mov ah,80h
    shr ah,cl
    test al,ah
    jnz .hit
    dec dx
.chk_sy2:
    mov bx,[pw_gl_dh]
    cmp bx,[pw_gl_h]
    jae .nextx
    mov ax,[pw_gl_sy]
    inc ax
    cmp ax,[pw_gl_h]
    jae .nextx
    mov ax,dx
    mov cl,al
    and cl,7
    shr ax,1
    shr ax,1
    shr ax,1
    mov si,[pw_gl_rptr]
    add si,[pw_gl_str]
    add si,ax
    mov al,[es:si]
    mov ah,80h
    shr ah,cl
    test al,ah
    jz .nextx
.hit:
    ; Compute rotated local position (lx, ly) relative to (x, y)
    mov ax,[pw_gl_dx]
    add ax,[pw_gl_dlb]
    add ax,[pw_gl_shear]
    mov bx,[pw_gl_dy]
    add bx,[pw_gl_dtop]
    mov cx,[bp+22]                  ; rot (0..3)
    and cx,3
    jz .rot0
    cmp cx,1
    je .rot90
    cmp cx,2
    je .rot180
    ; 270 CW: (ly, -lx)
    xchg ax,bx
    neg bx
    jmp short .rot0
.rot90:
    ; 90 CW: (-ly, lx)
    xchg ax,bx
    neg ax
    jmp short .rot0
.rot180:
    neg ax
    neg bx
.rot0:
    add ax,[bp+10]                  ; + x
    add bx,[bp+12]                  ; + y
    ; Shadow (style & 8)
    test word [bp+20],8
    jz .nosh
    push ax
    push bx
    add ax,2
    add bx,2
    mov dl,8                        ; dark gray shadow
    call pw_putpx
    pop bx
    pop ax
.nosh:
    ; Outline (style & 4)
    test word [bp+20],4
    jz .noout
    mov dl,0                        ; black outline
    dec ax
    call pw_putpx
    add ax,2
    call pw_putpx
    dec ax
    dec bx
    call pw_putpx
    add bx,2
    call pw_putpx
    dec bx
.noout:
    mov dl,[bp+18]                  ; fg color
    call pw_putpx
    ; Bold (style & 1)
    test word [bp+20],1
    jz .nextx
    inc ax
    call pw_putpx
.nextx:
    inc word [pw_gl_dx]
    jmp .xloop
.nexty:
    inc word [pw_gl_dy]
    jmp .yloop
.done:
    pop di
    pop si
    pop es
    pop bp
    ret

; ---- Clipart DDA scaled blitter (PWCLIP1.BIN / PWCLIP2.BIN) -----------------

; void pw_clip_blit(unsigned cseg, int idx, int mono_mode, int x, int y,
;                   int dst_w, int dst_h, int flip, int rot, int tint)
; flip: bit0=H, bit1=V; rot: 0..3 x 90 deg; tint: <0 = original colors, 0..15 = remap non-black.
; mono_mode != 0 uses the explicit 1bpp mask+ink record in 'PC' bank!
_pw_clip_blit:
    push bp
    mov bp,sp
    push es
    push si
    push di
    mov ax,[bp+4]
    test ax,ax
    jz .done
    mov es,ax
    mov bx,[bp+6]                   ; idx (0..31)
    cmp bx,[es:2]
    jae .done
    cmp word [bp+14],1
    jl .done
    cmp word [bp+16],1
    jl .done
    ; Look up col_off[idx] or mono_off[idx]
    mov cx,[es:2]                   ; count
    shl bx,1
    cmp word [bp+8],0               ; mono_mode
    je .use_col
    shl cx,1
    add bx,cx
.use_col:
    mov si,[es:bx+4]
    test si,si
    jz .done
    xor ax,ax
    mov al,[es:si]                  ; src_w
    mov [pw_cb_sw],ax
    mov al,[es:si+1]                ; src_h
    mov [pw_cb_sh],ax
    add si,2
    mov [pw_cb_src],si
    mov [pw_cb_seg],es
    ; Compute source row stride & mono ink offset
    cmp word [bp+8],0
    je .col_str
    mov ax,[pw_cb_sw]
    add ax,7
    shr ax,1
    shr ax,1
    shr ax,1
    mov [pw_cb_str],ax
    mul word [pw_cb_sh]
    mov [pw_cb_msz],ax              ; mask plane size -> ink starts at src + msz
    jmp short .vclip
.col_str:
    mov ax,[pw_cb_sw]
    inc ax
    shr ax,1
    mov [pw_cb_str],ax
.vclip:
    ; Clip dy to active strip/pband rows!
    mov ax,0
    mov cx,[bp+16]                  ; dst_h
    cmp byte [pw_pb_on],0
    jne .cpb
    mov dx,[bx_y0]
    sub dx,[bp+12]                  ; strip_y0 - y
    jle .cs1
    mov ax,dx
.cs1:
    mov dx,[bx_y0]
    add dx,[bx_h]
    sub dx,[bp+12]
    cmp cx,dx
    jle .cs2
    mov cx,dx
.cs2:
    jmp short .cgo
.cpb:
    mov dx,[pw_pb_y0]
    sub dx,[bp+12]
    jle .cp1
    mov ax,dx
.cp1:
    mov dx,[pw_pb_y0]
    add dx,[pw_pb_h]
    sub dx,[bp+12]
    cmp cx,dx
    jle .cgo
    mov cx,dx
.cgo:
    cmp ax,cx
    jge .done
    mov [pw_cb_dy],ax
    mov [pw_cb_dy2],cx
.yloop:
    mov ax,[pw_cb_dy]
    cmp ax,[pw_cb_dy2]
    jge .done
    mov word [pw_cb_dx],0
.xloop:
    mov ax,[pw_cb_dx]
    cmp ax,[bp+14]
    jge .nexty
    ; Map (dx, dy) -> (ux, uy) in [0..sw-1] x [0..sh-1] with rot & flip
    ; First normalize into target orientation:
    mov bx,[pw_cb_dy]
    mov cx,[bp+20]                  ; rot
    and cx,3
    jz .r0
    cmp cx,1
    je .r1
    cmp cx,2
    je .r2
    ; rot 3 (270 CW): sx from dy, sy from (dst_w-1-dx)
    mov ax,[pw_cb_dy]
    mul word [pw_cb_sw]
    div word [bp+16]
    mov si,ax                       ; sx
    mov ax,[bp+14]
    dec ax
    sub ax,[pw_cb_dx]
    mul word [pw_cb_sh]
    div word [bp+14]
    mov di,ax                       ; sy
    jmp short .do_flip
.r1:
    ; rot 1 (90 CW): sx from (dst_h-1-dy), sy from dx
    mov ax,[bp+16]
    dec ax
    sub ax,[pw_cb_dy]
    mul word [pw_cb_sw]
    div word [bp+16]
    mov si,ax
    mov ax,[pw_cb_dx]
    mul word [pw_cb_sh]
    div word [bp+14]
    mov di,ax
    jmp short .do_flip
.r2:
    ; rot 2 (180): sx from (dst_w-1-dx), sy from (dst_h-1-dy)
    mov ax,[bp+14]
    dec ax
    sub ax,[pw_cb_dx]
    mul word [pw_cb_sw]
    div word [bp+14]
    mov si,ax
    mov ax,[bp+16]
    dec ax
    sub ax,[pw_cb_dy]
    mul word [pw_cb_sh]
    div word [bp+16]
    mov di,ax
    jmp short .do_flip
.r0:
    mov ax,[pw_cb_dx]
    mul word [pw_cb_sw]
    div word [bp+14]
    mov si,ax
    mov ax,[pw_cb_dy]
    mul word [pw_cb_sh]
    div word [bp+16]
    mov di,ax
.do_flip:
    test word [bp+18],1             ; flip H
    jz .nfh
    mov ax,[pw_cb_sw]
    dec ax
    sub ax,si
    mov si,ax
.nfh:
    test word [bp+18],2             ; flip V
    jz .nfv
    mov ax,[pw_cb_sh]
    dec ax
    sub ax,di
    mov di,ax
.nfv:
    ; Sample pixel (SI=sx, DI=sy) from ES:pw_cb_src
    mov es,[pw_cb_seg]
    mov ax,di
    mul word [pw_cb_str]
    add ax,[pw_cb_src]
    mov bx,ax
    cmp word [bp+8],0
    jne .samp_mono
    ; 4bpp packed pixel
    mov ax,si
    shr ax,1
    add bx,ax
    mov al,[es:bx]
    test si,1
    jnz .lo
    shr al,1
    shr al,1
    shr al,1
    shr al,1
.lo:
    and al,0Fh
    cmp al,13                       ; transparent key
    je .nextx
    ; Optional tint remap (if tint >= 0 and pixel != black and pixel != white)
    mov cx,[bp+22]
    test cx,cx
    js .plot_c
    cmp al,0
    je .plot_c
    cmp al,15
    je .plot_c
    mov al,cl
.plot_c:
    mov dl,al
    jmp short .do_plot
.samp_mono:
    mov ax,si
    mov cl,al
    and cl,7
    shr ax,1
    shr ax,1
    shr ax,1
    add bx,ax
    mov ah,80h
    shr ah,cl
    test [es:bx],ah                 ; mask bit
    jz .nextx
    add bx,[pw_cb_msz]
    mov dl,0FFh                     ; forced white paper
    test [es:bx],ah                 ; ink bit
    jz .do_plot
    mov dl,0FEh                     ; forced black ink
.do_plot:
    mov ax,[bp+10]
    add ax,[pw_cb_dx]
    mov bx,[bp+12]
    add bx,[pw_cb_dy]
    call pw_putpx
.nextx:
    inc word [pw_cb_dx]
    jmp .xloop
.nexty:
    inc word [pw_cb_dy]
    jmp .yloop
.done:
    pop di
    pop si
    pop es
    pop bp
    ret

; ---- Imported 4bpp raster blitter -------------------------------------------

; void pw_imp_blit(unsigned iseg, unsigned ioff, int sw, int sh, int mask_white,
;                  int x, int y, int dst_w, int dst_h, int flip, int rot)
_pw_imp_blit:
    push bp
    mov bp,sp
    push es
    push si
    push di
    mov ax,[bp+4]
    test ax,ax
    jz .done
    cmp word [bp+8],1
    jl .done
    cmp word [bp+10],1
    jl .done
    cmp word [bp+18],1
    jl .done
    cmp word [bp+20],1
    jl .done
    mov ax,[bp+8]
    mov [pw_cb_sw],ax
    inc ax
    shr ax,1
    mov [pw_cb_str],ax
    mov ax,[bp+10]
    mov [pw_cb_sh],ax
    mov ax,[bp+4]
    mov [pw_cb_seg],ax
    mov ax,[bp+6]
    mov [pw_cb_src],ax
    ; Vertical strip clip
    mov ax,0
    mov cx,[bp+20]
    cmp byte [pw_pb_on],0
    jne .ipb
    mov dx,[bx_y0]
    sub dx,[bp+16]
    jle .is1
    mov ax,dx
.is1:
    mov dx,[bx_y0]
    add dx,[bx_h]
    sub dx,[bp+16]
    cmp cx,dx
    jle .igo
    mov cx,dx
    jmp short .igo
.ipb:
    mov dx,[pw_pb_y0]
    sub dx,[bp+16]
    jle .ip1
    mov ax,dx
.ip1:
    mov dx,[pw_pb_y0]
    add dx,[pw_pb_h]
    sub dx,[bp+16]
    cmp cx,dx
    jle .igo
    mov cx,dx
.igo:
    cmp ax,cx
    jge .done
    mov [pw_cb_dy],ax
    mov [pw_cb_dy2],cx
.yloop:
    mov ax,[pw_cb_dy]
    cmp ax,[pw_cb_dy2]
    jge .done
    mov word [pw_cb_dx],0
.xloop:
    mov ax,[pw_cb_dx]
    cmp ax,[bp+18]
    jge .nexty
    ; Map (dx, dy) -> (si, di)
    mov cx,[bp+24]                  ; rot
    and cx,3
    jz .r0
    cmp cx,1
    je .r1
    cmp cx,2
    je .r2
    mov ax,[pw_cb_dy]
    mul word [pw_cb_sw]
    div word [bp+20]
    mov si,ax
    mov ax,[bp+18]
    dec ax
    sub ax,[pw_cb_dx]
    mul word [pw_cb_sh]
    div word [bp+18]
    mov di,ax
    jmp short .fl
.r1:
    mov ax,[bp+20]
    dec ax
    sub ax,[pw_cb_dy]
    mul word [pw_cb_sw]
    div word [bp+20]
    mov si,ax
    mov ax,[pw_cb_dx]
    mul word [pw_cb_sh]
    div word [bp+18]
    mov di,ax
    jmp short .fl
.r2:
    mov ax,[bp+18]
    dec ax
    sub ax,[pw_cb_dx]
    mul word [pw_cb_sw]
    div word [bp+18]
    mov si,ax
    mov ax,[bp+20]
    dec ax
    sub ax,[pw_cb_dy]
    mul word [pw_cb_sh]
    div word [bp+20]
    mov di,ax
    jmp short .fl
.r0:
    mov ax,[pw_cb_dx]
    mul word [pw_cb_sw]
    div word [bp+18]
    mov si,ax
    mov ax,[pw_cb_dy]
    mul word [pw_cb_sh]
    div word [bp+20]
    mov di,ax
.fl:
    test word [bp+22],1
    jz .nfh
    mov ax,[pw_cb_sw]
    dec ax
    sub ax,si
    mov si,ax
.nfh:
    test word [bp+22],2
    jz .nfv
    mov ax,[pw_cb_sh]
    dec ax
    sub ax,di
    mov di,ax
.nfv:
    mov es,[pw_cb_seg]
    mov ax,di
    mul word [pw_cb_str]
    add ax,[pw_cb_src]
    mov bx,ax
    mov ax,si
    shr ax,1
    add bx,ax
    mov al,[es:bx]
    test si,1
    jnz .lo
    shr al,1
    shr al,1
    shr al,1
    shr al,1
.lo:
    and al,0Fh
    cmp al,13
    je .nextx
    cmp word [bp+12],0              ; optional explicit white mask
    je .pl
    cmp al,15
    je .nextx
.pl:
    mov dl,al
    mov ax,[bp+14]
    add ax,[pw_cb_dx]
    mov bx,[bp+16]
    add bx,[pw_cb_dy]
    call pw_putpx
.nextx:
    inc word [pw_cb_dx]
    jmp .xloop
.nexty:
    inc word [pw_cb_dy]
    jmp .yloop
.done:
    pop di
    pop si
    pop es
    pop bp
    ret

; ---- Decorative border tile blitter (from PWCORE.BIN 'BA' sprite) -----------

; void pw_bdr_tile(unsigned core_seg, int art_id, int x, int y, int dst_w, int dst_h)
_pw_bdr_tile:
    push bp
    mov bp,sp
    ; Fast vertical strip rejection before touching ES/art table!
    mov ax,[bp+10]                  ; y
    mov bx,ax
    add bx,[bp+14]                  ; y + dst_h
    cmp byte [pw_pb_on],0
    jne .bt_pb
    mov dx,[bx_y0]
    add dx,[bx_h]
    cmp ax,dx
    jge .bt_early
    cmp bx,[bx_y0]
    jle .bt_early
    jmp short .bt_go
.bt_pb:
    mov dx,[pw_pb_y0]
    add dx,[pw_pb_h]
    cmp ax,dx
    jge .bt_early
    cmp bx,[pw_pb_y0]
    jle .bt_early
.bt_go:
    push es
    push si
    mov ax,[bp+4]
    test ax,ax
    jz .done
    mov es,ax
    mov bx,[bp+6]
    shl bx,1
    mov si,[es:bx+4]
    test si,si
    jz .done
    xor ax,ax
    mov al,[es:si]                  ; sw
    xor bx,bx
    mov bl,[es:si+1]                ; sh
    add si,2
    ; Reuse _pw_imp_blit(core_seg, si, sw, sh, 0, x, y, dst_w, dst_h, 0, 0)
    xor cx,cx
    push cx                         ; rot=0
    push cx                         ; flip=0
    push word [bp+14]               ; dst_h
    push word [bp+12]               ; dst_w
    push word [bp+10]               ; y
    push word [bp+8]                ; x
    push cx                         ; mask_white=0
    push bx                         ; sh
    push ax                         ; sw
    push si                         ; ioff
    push word [bp+4]                ; iseg
    call _pw_imp_blit
    add sp,22
.done:
    pop si
    pop es
.bt_early:
    pop bp
    ret

; ---- Pack 8 rows of 1bpp printer band -> Epson ESC/P vertical pin column ----

; void pw_pband_escp(unsigned pseg, unsigned stride, int w_px, int y_off,
;                    int rows_avail, unsigned char *dst_col)
; For each column x in [0..w_px-1], packs vertical bits (y_off+0 = bit 7 .. y_off+7 = bit 0)
; into dst_col[x]. Fast 8086 loop so ESC/P generation takes milliseconds per page.
_pw_pband_escp:
    push bp
    mov bp,sp
    push es
    push si
    push di
    mov es,[bp+4]
    mov di,[bp+14]                  ; dst_col in DS
    mov cx,[bp+8]                   ; w_px
    jcxz .done
    ; Base offset for row y_off
    mov ax,[bp+10]
    mul word [bp+6]                 ; AX = y_off * stride
    mov [pw_es_base],ax
    xor bx,bx                       ; x = 0
.col:
    ; Compute byte offset (x >> 3) and bit mask (0x80 >> (x & 7))
    mov si,bx
    push cx
    mov cl,bl
    and cl,7
    mov ah,80h
    shr ah,cl                       ; AH = source bit mask
    shr si,1
    shr si,1
    shr si,1
    add si,[pw_es_base]
    xor dl,dl                       ; DL = output vertical 8-pin byte
    mov dh,80h                      ; DH = output pin mask (MSB = top pin)
    mov cx,[bp+12]                  ; rows_avail (1..8)
    cmp cx,8
    jbe .rok
    mov cx,8
.rok:
.rloop:
    test [es:si],ah
    jz .nobit
    or dl,dh
.nobit:
    shr dh,1
    add si,[bp+6]                   ; + stride
    loop .rloop
    mov [di],dl
    inc di
    inc bx
    pop cx
    loop .col
.done:
    pop di
    pop si
    pop es
    pop bp
    ret

section .data
pw_mono_lvl:  db 4,3,2,2,3,2,3,1,3,2,1,1,2,0,1,0
pw_bayer_rank: db 0,2,3,1
pw_pat8:
    db 0FFh,0FFh,0FFh,0FFh,0FFh,0FFh,0FFh,0FFh  ; 0: solid
    db 0AAh,055h,0AAh,055h,0AAh,055h,0AAh,055h  ; 1: 50% checker
    db 088h,000h,022h,000h,088h,000h,022h,000h  ; 2: 25% light dot
    db 077h,0FFh,0DDh,0FFh,077h,0FFh,0DDh,0FFh  ; 3: 75% dark dot
    db 0FFh,000h,0FFh,000h,0FFh,000h,0FFh,000h  ; 4: horizontal stripe
    db 0AAh,0AAh,0AAh,0AAh,0AAh,0AAh,0AAh,0AAh  ; 5: vertical stripe
    db 088h,044h,022h,011h,088h,044h,022h,011h  ; 6: diagonal hatch
    db 088h,055h,022h,055h,088h,055h,022h,055h  ; 7: crosshatch

section .bss
pw_pb_on:     resb 1
pw_cl_on:     resb 1
pw_pb_seg:    resw 1
pw_pb_str:    resw 1
pw_pb_w:      resw 1
pw_pb_y0:     resw 1
pw_pb_h:      resw 1
pw_cl_x1:     resw 1
pw_cl_y1:     resw 1
pw_cl_x2:     resw 1
pw_cl_y2:     resw 1
pw_rp_x1:     resw 1
pw_rp_x2:     resw 1
pw_rp_y2:     resw 1
pw_ln_x0:     resw 1
pw_ln_y0:     resw 1
pw_ln_x1:     resw 1
pw_ln_y1:     resw 1
pw_ln_dx:     resw 1
pw_ln_dy:     resw 1
pw_ln_sx:     resw 1
pw_ln_sy:     resw 1
pw_ln_err:    resw 1
pw_ln_th:     resw 1
pw_el_y:      resw 1
pw_el_y2:     resw 1
pw_el_hw:     resw 1
pw_el_tlo:    resw 1
pw_el_thi:    resw 1
pw_gl_fh:     resw 1
pw_gl_w:      resw 1
pw_gl_h:      resw 1
pw_gl_lb:     resw 1
pw_gl_top:    resw 1
pw_gl_src:    resw 1
pw_gl_seg:    resw 1
pw_gl_str:    resw 1
pw_gl_den:    resw 1
pw_gl_dw:     resw 1
pw_gl_dh:     resw 1
pw_gl_dlb:    resw 1
pw_gl_dtop:   resw 1
pw_gl_dy:     resw 1
pw_gl_dx:     resw 1
pw_gl_rptr:   resw 1
pw_gl_sy:     resw 1
pw_gl_shear:  resw 1
pw_cb_sw:     resw 1
pw_cb_sh:     resw 1
pw_cb_src:    resw 1
pw_cb_seg:    resw 1
pw_cb_str:    resw 1
pw_cb_msz:    resw 1
pw_cb_dy:     resw 1
pw_cb_dy2:    resw 1
pw_cb_dx:     resw 1
pw_es_base:   resw 1
section .text
