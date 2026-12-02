; Christmas Tree Decorator: the room compositor (docs/XMASTREE-SPEC.md 3, 4, 7).
; Original. Lane draw. The C contract is ~/Repos/xmastree-logs/XR-API.md and
; the prototypes in xt.h; tools/os88xmref.py is the host model it must match
; byte for byte (tests/xmdraw).
;
; Everything here composes into the band core's CURRENT strip (bx_new) in the
; band's own format - four planes when bx_setup had bpp >= 4, one plane
; (1 = white) otherwise - and never writes outside the strip; the room
; routines also never write outside the room rect (display x vx..vx+447, rows
; vy..vy+R-1), so chrome beside the room in the same band is untouched.
; Rows go through the layout's row map (SPEC 3.3): display row d of the room
; shows logical row rowmap[d]; columns are never resampled.
;
; Near cdecl (SPEC.md 73.3): preserves BP, DS, ES and DF; AX is the result.
; No kernel call, no segment arithmetic (kern_mega: every segment here is one
; the caller was given - a claim, an os88_seg_sub selector or a part).
;
; Cost model (8088, 4.77 MHz): the bus is the bottleneck - every instruction
; byte and every data byte costs ~4 cycles - so the inner loops are register
; only, string moves where the bytes are opaque, and no multiply per row.
section .text

XR_TS   equ 60                      ; a staged stream's stride in xr_tmp
XR_ROOMW equ 448
XR_ROOMH equ 336

; ---------------------------------------------------------------- settings
; void xr_setup(const int *rowmap, const int *rowinv, int rows)
_xr_setup:
    mov di,xr_rmap
    mov cx,3
    jmp xr_store
; void xr_view(int x, int y)
_xr_view:
    mov di,xr_vx
    mov cx,2
    jmp xr_store
; void xr_basesegs(unsigned s0, unsigned s1, unsigned s2, unsigned s3)
_xr_basesegs:
    mov di,xr_bseg
    mov cx,4
    jmp xr_store
; void xr_glass(unsigned seg, unsigned off, int x, int y, int wb, int h)
_xr_glass:
    mov di,xr_gseg
    mov cx,6
; xr_store: the caller's CX argument words -> DS:DI. Assignments only, so
; each setter may run from os88_onmove.
xr_store:
    push bp
    mov bp,sp
    push es
    push ds
    pop es
    lea si,[bp+4]
    cld
.c:
    ss lodsw                        ; the arguments are on the stack (SS)
    stosw
    loop .c
    pop es
    pop bp
    ret

; xr_win: the strip AND the room rect -> xr_c1..xr_c2 (display byte columns,
; c2 exclusive), xr_r1..xr_r2 (display rows, r2 exclusive), xr_bc0 = the
; strip's first byte column. CF = 1: they do not meet. Clobbers AX, CX, DX.
xr_win:
    mov cl,3
    mov ax,[bx_x0]
    sar ax,cl
    mov [xr_bc0],ax
    mov ax,[bx_x0]
    mov dx,[xr_vx]
    cmp ax,dx
    jge .x1
    mov ax,dx
.x1:
    sar ax,cl
    mov [xr_c1],ax
    mov ax,[bx_x0]
    add ax,[bx_w]
    add dx,XR_ROOMW
    cmp ax,dx
    jle .x2
    mov ax,dx
.x2:
    sar ax,cl
    mov [xr_c2],ax
    cmp ax,[xr_c1]
    jle .no
    mov ax,[bx_y0]
    mov dx,[xr_vy]
    cmp ax,dx
    jge .y1
    mov ax,dx
.y1:
    mov [xr_r1],ax
    mov ax,[bx_y0]
    add ax,[bx_h]
    add dx,[xr_rows]
    cmp ax,dx
    jle .y2
    mov ax,dx
.y2:
    mov [xr_r2],ax
    cmp ax,[xr_r1]
    jle .no
    clc
    ret
.no:
    stc
    ret

; xr_dst: AX = display row, DX = display byte column (both inside the strip)
; -> DI = that byte in the band's plane 0. Needs xr_bc0. Clobbers AX.
xr_dst:
    push dx
    sub ax,[bx_y0]
    mul word [bx_pw]
    pop dx
    add ax,dx
    sub ax,[xr_bc0]
    add ax,[bx_band]
    xchg ax,di
    ret

; ------------------------------------------------------ opaque copies
; xr_copy: DI = the first destination byte (plane 0); xr_cn bytes a row,
; xr_crows rows, source row stride xr_cstr, first source byte xr_coff in the
; segment [xr_csp] (+2 per plane, and xr_cpo added to the offset per plane);
; xr_cmap = 0 for consecutive source rows, else &rowmap[d] of the first row
; (the next row is rowmap's step further). Consecutive rows hold DS on the
; plane for the whole plane - a row is one `rep movsw` and three adds - and
; when the rows are contiguous on both sides (a strip as wide as the room)
; a plane is ONE `rep movsw`.
xr_copy:
    push bp
    mov es,[bx_bs]
    cld
    mov bp,[bx_np]
    mov bx,[xr_csp]
    cmp word [xr_cmap],0
    jne .plane
    mov ax,[xr_cn]
    cmp ax,[xr_cstr]
    jne .plane
    cmp ax,[bx_pw]
    jne .plane
    mul word [xr_crows]             ; contiguous: one run a plane
    mov [xr_cn],ax
    mov [xr_cstr],ax
    mov word [xr_crows],1
.plane:
    push di
    push bx
    mov ax,[bx]
    mov si,[xr_coff]
    mov dx,[xr_crows]
    mov bx,[xr_cmap]
    test bx,bx
    jnz .row
    push bp                         ; consecutive rows
    mov bx,[xr_cn]
    mov bp,[xr_cstr]
    sub bp,bx                       ; BP = the source's skip
    mov cx,[bx_pw]
    sub cx,bx
    push ds
    mov ds,ax
    mov ax,cx                       ; AX = the band's skip
.lrow:
    mov cx,bx
    shr cx,1
    rep movsw
    adc cx,cx
    rep movsb
    add si,bp
    add di,ax
    dec dx
    jnz .lrow
    pop ds
    pop bp
    jmp .pd
.row:                               ; mapped rows (pictures)
    push si
    push di
    mov cx,[xr_cn]
    push ds
    mov ds,ax
    shr cx,1
    rep movsw
    adc cx,cx
    rep movsb
    pop ds
    pop di
    pop si
    dec dx
    jz .pd
    add di,[bx_pw]
    mov cx,[bx+2]
    sub cx,[bx]
    inc bx
    inc bx
.adv:
    add si,[xr_cstr]
    loop .adv
    jmp .row
.pd:
    pop bx
    pop di
    inc bx
    inc bx
    add di,[bx_psz]
    mov ax,[xr_cpo]
    add [xr_coff],ax
    dec bp
    jnz .plane
    pop bp
    ret

; void xr_base(void) - the room base buffer's part of the strip (SPEC 4.2:
; rows already decimated, 56 bytes a row, one segment a plane).
_xr_base:
    push es
    call xr_win
    jc .out
    mov ax,[xr_r2]
    sub ax,[xr_r1]
    mov [xr_crows],ax
    mov ax,[xr_c2]
    sub ax,[xr_c1]
    mov [xr_cn],ax
    mov word [xr_cstr],56
    xor ax,ax
    mov [xr_cmap],ax
    mov [xr_cpo],ax
    mov word [xr_csp],xr_bseg
    mov ax,[xr_r1]
    sub ax,[xr_vy]
    mov dx,56
    mul dx
    add ax,[xr_c1]
    mov dx,[xr_vx]
    mov cl,3
    sar dx,cl
    sub ax,dx
    mov [xr_coff],ax
    mov ax,[xr_r1]
    mov dx,[xr_c1]
    call xr_dst
    call xr_copy
.out:
    pop es
    ret

; void xr_pic(unsigned seg, unsigned off, int dx, int dy, int mapped)
; An opaque picture {db wb, db 0, dw h, planes} at display dx (a multiple of
; 8), dy, clipped to the strip. mapped: display row dy+d shows picture row
; rowmap[d], for d < rowinv[h] (the room's own map, SPEC 3.3).
_xr_pic:
    push bp
    mov bp,sp
    push es
    mov es,[bp+4]
    mov [xr_pseg],es
    mov [xr_pseg+2],es
    mov [xr_pseg+4],es
    mov [xr_pseg+6],es
    mov si,[bp+6]
    xor ax,ax
    mov al,[es:si]
    mov [xr_cstr],ax                ; wb
    mov cx,[es:si+2]                ; h
    mul cx
    mov [xr_cpo],ax                 ; a plane
    mov ax,cx                       ; rows shown: h, or rowinv[h] mapped
    xor bx,bx
    cmp [bp+12],bx
    je .hm
    mov bx,[xr_rmap]
    mov ax,[xr_rows]
    cmp cx,XR_ROOMH
    jae .hm
    mov si,cx
    shl si,1
    add si,[xr_rinv]
    mov ax,[si]
.hm:
    mov [xr_cmap],bx                ; 0, or rowmap (offset by d1 below)
    mov dx,[bx_y0]                  ; d1 = max(0, y0 - dy)
    sub dx,[bp+10]
    jge .d1
    xor dx,dx
.d1:
    mov cx,[bx_y0]                  ; d2 = min(shown, y0 + h - dy)
    add cx,[bx_h]
    sub cx,[bp+10]
    cmp ax,cx
    jle .d2
    mov ax,cx
.d2:
    sub ax,dx
    jle .out
    mov [xr_crows],ax
    mov [xr_d],dx
    mov cl,3                        ; columns: X0 = dx / 8 .. +wb, in the strip
    mov ax,[bx_x0]
    sar ax,cl
    mov [xr_bc0],ax
    mov dx,ax
    add dx,[bx_pw]                  ; the strip's end column
    mov bx,[bp+8]
    sar bx,cl                       ; X0
    mov cx,bx
    add cx,[xr_cstr]
    cmp cx,dx
    jle .c2
    mov cx,dx
.c2:
    mov si,bx                       ; SI = the first visible column
    cmp si,ax
    jge .c1
    mov si,ax
.c1:
    sub cx,si
    jle .out
    mov [xr_cn],cx
    sub bx,si
    neg bx                          ; BX = that column inside the picture
    mov ax,[xr_d]                   ; source row of d1
    mov di,[xr_cmap]
    test di,di
    jz .lin
    shl ax,1
    add di,ax
    mov [xr_cmap],di
    mov ax,[di]
.lin:
    mul word [xr_cstr]
    add ax,bx
    add ax,[bp+6]
    add ax,4
    mov [xr_coff],ax
    mov word [xr_csp],xr_pseg
    mov ax,[bp+10]
    add ax,[xr_d]
    mov dx,si
    call xr_dst
    call xr_copy
.out:
    pop es
    pop bp
    ret

; ------------------------------------------------------------ sprites
; Masked plane bytes from the staged row (SI = xr_tmp + 120 + t): the word
; at [SI+stream] is the source bytes j-1, j; swapped and shifted right by CL
; its low byte is destination column j. AH = the mask byte.
%macro XR_PM 1                      ; dst = dst ^ ((dst ^ src) & mask)
    mov dx,[si+%1]
    xchg dl,dh
    shr dx,cl
    mov al,[es:di]
    xor dl,al
    and dl,ah
    xor al,dl
    mov [es:di],al
%endmacro
%macro XR_PO 1                      ; an opaque byte: no read
    mov dx,[si+%1]
    xchg dl,dh
    shr dx,cl
    mov [es:di],dl
%endmacro

; void xr_spr(unsigned seg, unsigned off, int lx, int ly)
; A pre-masked sprite record (SPEC 4.1) with its top-left at room LOGICAL
; lx, ly. A record of the other depth draws nothing.
_xr_spr:
    push bp
    mov bp,sp
    push es
    push word [bx_psz]              ; [bp-4] ] the unshifted path reads
    push word [bx_np]               ; [bp-6] ] these with DS = the
    push word [bx_bs]               ; [bp-8] ] sprite
    call xr_win
    jc .out
    mov es,[bp+4]
    mov [xr_sseg],es
    mov si,[bp+6]
    xor ax,ax
    mov al,[es:si]                  ; wb
    test al,al
    jz .out
    mov [xr_wb],ax
    mov cl,[es:si+1]
    and cl,1                        ; the record is mono
    mov bx,[bx_np]
    mov dx,ax
    shl dx,1                        ; mono: mask + ink = 2 wb a row
    cmp bl,1
    je .mono
    test cl,cl
    jnz .out
    shl dx,1
    add dx,ax                       ; colour: mask + 4 planes = 5 wb
    jmp .st
.mono:
    test cl,cl
    jz .out
.st:
    mov [xr_str],dx
    inc bx
    mov [xr_nst],bx                 ; streams a row: np + 1
    mov ax,[es:si+2]
    mov [xr_h],ax
    mov ax,[bp+8]                   ; lx
    mov cl,al
    and cl,7
    mov [xr_sh],cl
    add ax,[xr_vx]
    mov cl,3
    sar ax,cl
    mov [xr_x0],ax                  ; the display byte column of byte 0
    mov bx,[xr_wb]
    cmp byte [xr_sh],0
    je .nw
    inc bx                          ; shifted: one more column
.nw:
    mov dx,[xr_c2]                  ; j2 = min(c2 - X0, columns)
    sub dx,ax
    cmp dx,bx
    jle .j2
    mov dx,bx
.j2:
    mov [xr_j2],dx
    mov cx,[xr_c1]                  ; j1 = max(c1 - X0, 0)
    sub cx,ax
    jge .j1
    xor cx,cx
.j1:
    mov [xr_j1],cx
    cmp cx,dx
    jge .out
    mov ax,[bp+10]                  ; ly
    mov [xr_ly],ax
    xor bx,bx                       ; the first display row showing ly or
    test ax,ax                      ; below: rowinv[ly]
    jl .df
    cmp ax,XR_ROOMH
    jge .out
    mov bx,ax
    shl bx,1
    add bx,[xr_rinv]
    mov bx,[bx]
.df:
    mov ax,[xr_r1]
    sub ax,[xr_vy]
    cmp ax,bx
    jge .d0
    mov ax,bx
.d0:
    mov dx,[xr_r2]
    sub dx,[xr_vy]
    mov [xr_dend],dx
    cmp ax,dx
    jge .out
    mov [xr_d],ax
    mov bx,ax
    shl bx,1
    add bx,[xr_rmap]
    mov dx,[bx]
    sub dx,[xr_ly]                  ; its sprite row
    cmp dx,[xr_h]
    jge .out
    mov [xr_srow],dx
    add ax,[xr_vy]
    mov dx,[xr_x0]
    add dx,[xr_j1]
    call xr_dst
    mov [xr_rd],di
    mov ax,[xr_srow]
    mul word [xr_str]
    add ax,[bp+6]
    add ax,4
    mov [xr_rs],ax                  ; the row's mask byte 0
    mov es,[bx_bs]
    cld
    mov ax,[xr_j2]
    sub ax,[xr_j1]
    mov [xr_n],ax
    cmp byte [xr_sh],0
    jne .shifted

; -- unshifted (lx a multiple of 8: the tree). DS = the sprite for the
; whole row, ES flips between the sprite (the mask scanned with `repe scasb`,
; ~15 cycles a byte: clear bytes skipped, an opaque run measured) and the
; band: an opaque run is copied plane by plane with string moves, a partial
; byte is merged. [bp+4] = the sprite, [bp-8] = the band.
    mov ax,[xr_j1]
    add [xr_rs],ax
.urow:
    mov di,[xr_rs]                  ; the mask, scanned
    mov cx,[xr_n]
    mov bx,[xr_wb]
    mov dx,[xr_rd]
    sub dx,di                       ; band byte = mask byte + DX
    push ds
    mov ds,[bp+4]
.uz:
    mov es,[bp+4]
    xor al,al
    repe scasb                      ; past the clear bytes
    je .uend
    dec di
    inc cx                          ; DI = a set byte, CX counts it
    cmp byte [di],0FFh
    jne .upart
    push di                         ; an opaque run: how long
    mov al,0FFh
    repe scasb
    je .ufull
    dec di
    inc cx
.ufull:
    pop si
    push cx
    push di
    mov cx,di
    sub cx,si                       ; its length
    mov di,si
    add di,dx
    mov es,[bp-8]
    mov ax,[bp-6]
.urp:
    add si,bx                       ; the next plane's run
    push si
    push di
    push cx
    shr cx,1
    rep movsw
    adc cx,cx
    rep movsb
    pop cx
    pop di
    pop si
    add di,[bp-4]
    dec al
    jnz .urp
    pop di
    pop cx
    jcxz .uend
    jmp .uz
.upart:                             ; one partial byte, every plane
    push cx
    push di
    mov es,[bp-8]
    mov ah,[di]
    mov si,di
    add di,dx
    mov cx,[bp-6]
.upp:
    add si,bx
    mov ch,[si]
    mov al,[es:di]
    xor ch,al
    and ch,ah
    xor al,ch
    mov [es:di],al
    add di,[bp-4]
    dec cl
    jnz .upp
    pop di
    pop cx
    inc di
    dec cx
    jnz .uz
.uend:
    pop ds
    call xr_nextrow
    jnc .urow
    jmp .out

; -- shifted. Each row's visible streams are staged in xr_tmp (stride
; XR_TS) with a zero byte before byte 0 and after byte wb-1, so every
; destination column is one word load whatever the clip.
.shifted:
    mov ax,[xr_n]
    mov [xr_ncol],al
    inc ax                          ; staged bytes: columns + 1
    xor cx,cx
    cmp [xr_j1],cx
    jne .t1
    inc cx                          ; byte -1 is the zero pad
.t1:
    mov [xr_tlo],cx
    mov dx,ax
    sub dx,cx
    mov bx,[xr_wb]
    inc bx
    cmp bx,[xr_j2]
    jne .t2
    dec dx                          ; byte wb is the zero pad
.t2:
    mov [xr_ncp],dx
    mov di,xr_tmp                   ; zero both ends of every stream; a
    mov cx,[xr_nst]                 ; row's copy overwrites the ends that
.z:                                 ; are real bytes
    mov bx,di
    add bx,ax
    xor dl,dl
    mov [di],dl
    mov [bx-1],dl
    add di,XR_TS
    loop .z
    mov ax,[xr_j1]
    dec ax
    add ax,[xr_tlo]
    add [xr_rs],ax
.srow:
    mov si,[xr_rs]
    mov di,xr_tmp
    add di,[xr_tlo]
    mov dx,[xr_ncp]
    mov bx,[xr_wb]
    sub bx,dx                       ; the source's skip to its next stream
    push bp
    mov bp,XR_TS
    sub bp,dx                       ; the stage's
    mov al,[xr_nst]
    push es
    push ds
    pop es                          ; ES = ours, DS = the sprite
    push ds
    mov ds,[xr_sseg]
    cmp al,2
    je .cp2
%rep 3
    mov cx,dx
    rep movsb
    add si,bx
    add di,bp
%endrep
.cp2:
%rep 2
    mov cx,dx
    rep movsb
    add si,bx
    add di,bp
%endrep
    pop ds
    pop es
    pop bp
    mov si,xr_tmp+2*XR_TS           ; streams at SI-120, -60, 0, 60, 120
    mov di,[xr_rd]
    mov ch,[xr_ncol]
    mov cl,[xr_sh]
    push bp
    mov bp,[bx_psz]
    mov bx,bp
    shl bx,1
    add bx,bp
    dec bx                          ; three planes back, one column on
    cmp word [bx_np],1
    je .mcol
.scol:
    mov dx,[si-2*XR_TS]
    xchg dl,dh
    shr dx,cl
    cmp dl,0FFh
    je .sopq
    or dl,dl
    jz .sskip
    mov ah,dl
    XR_PM -XR_TS
    add di,bp
    XR_PM 0
    add di,bp
    XR_PM XR_TS
    add di,bp
    XR_PM 2*XR_TS
    sub di,bx
.snext:
    inc si
    dec ch
    jnz .scol
    jmp .sdone
.sskip:
    inc di
    jmp .snext
.sopq:
    XR_PO -XR_TS
    add di,bp
    XR_PO 0
    add di,bp
    XR_PO XR_TS
    add di,bp
    XR_PO 2*XR_TS
    sub di,bx
    jmp .snext
.mcol:                              ; one plane: mask then ink
    mov dx,[si-2*XR_TS]
    xchg dl,dh
    shr dx,cl
    mov ah,dl
    mov dx,[si-XR_TS]
    xchg dl,dh
    shr dx,cl
    mov al,[es:di]
    xor dl,al
    and dl,ah
    xor al,dl
    stosb
    inc si
    dec ch
    jnz .mcol
.sdone:
    pop bp
    call xr_nextrow
    jnc .srow
.out:
    add sp,6                        ; the three frame words
    pop es
    pop bp
    ret

; xr_nextrow: the sprite's next display row: xr_d, xr_srow, xr_rs (by the
; row map's step, in strides - no multiply), xr_rd. CF = 1: no more rows.
xr_nextrow:
    mov ax,[xr_d]
    inc ax
    cmp ax,[xr_dend]
    jge .done
    mov [xr_d],ax
    mov bx,ax
    shl bx,1
    add bx,[xr_rmap]
    mov ax,[bx]
    sub ax,[xr_ly]
    cmp ax,[xr_h]
    jge .done
    mov cx,ax
    xchg ax,[xr_srow]
    sub cx,ax
    mov ax,[xr_str]
.a:
    add [xr_rs],ax
    loop .a
    mov ax,[bx_pw]
    add [xr_rd],ax
    clc
    ret
.done:
    stc
    ret

; int xr_opaque(unsigned seg, unsigned off, int px, int py) - the sprite's
; mask bit at sprite-local px, py; 0 outside it.
_xr_opaque:
    push bp
    mov bp,sp
    push es
    mov es,[bp+4]
    mov bx,[bp+6]
    mov cx,[bp+8]
    mov dx,[bp+10]
    mov ax,cx
    or ax,dx
    js .no0
    cmp dx,[es:bx+2]
    jae .no0
    xor ax,ax
    mov al,[es:bx]                  ; wb
    mov si,cx
    shr si,1
    shr si,1
    shr si,1                        ; px / 8
    cmp si,ax
    jae .no0
    add si,bx
    mov di,ax
    shl ax,1                        ; mono stride 2 wb
    test byte [es:bx+1],1
    jnz .m
    shl ax,1
    add ax,di                       ; colour stride 5 wb
.m:
    mul dx
    add si,ax
    and cl,7
    mov al,80h
    shr al,cl
    and al,[es:si+4]
    jz .no0
    mov ax,1
    jmp .no
.no0:
    xor ax,ax
.no:
    pop es
    pop bp
    ret

; ------------------------------------------------------------ snow
; void xr_dots(const int *xy, int n, int size) - each logical point a
; size x size white block (size logical pixels wide, size consecutive
; display rows from rowinv[y]), each pixel only where the glass is.
_xr_dots:
    push bp
    mov bp,sp
    push es
    call xr_win
    jc .out
    cmp word [xr_gh],0
    je .out
    mov si,[bp+4]
    mov cx,[bp+6]
    jcxz .out
.pt:
    push cx
    mov ax,[si]
    mov dx,[si+2]
    add si,4
    cmp dx,XR_ROOMH
    jae .nx
    mov bx,dx
    shl bx,1
    add bx,[xr_rinv]
    mov dx,[bx]                     ; the first display row
    mov ch,[bp+8]
.dy:
    cmp dx,[xr_rows]
    jae .nx
    mov bx,dx                       ; qa1-17: a row outside the strip is skipped
    add bx,[xr_vy]                  ; here, before xr_gplot's glass-mask MUL
    sub bx,[bx_y0]                  ; (a small strip ran all 40 dots through it)
    cmp bx,[bx_h]
    jae .ndy
    push ax
    mov cl,[bp+8]
.dx:
    call xr_gplot
    inc ax
    dec cl
    jnz .dx
    pop ax
.ndy:
    inc dx
    dec ch
    jnz .dy
.nx:
    pop cx
    loop .pt
.out:
    pop es
    pop bp
    ret

; xr_gplot: AX = logical x, DX = the room's display row d (< R): a white
; pixel there when the glass mask is set at (x, rowmap[d]) and it is in the
; strip and the room. Preserves AX, CX, DX, SI.
xr_gplot:
    push ax
    push cx
    push dx
    push si
    cmp ax,XR_ROOMW
    jae .no
    mov bx,dx
    shl bx,1
    add bx,[xr_rmap]
    mov cx,[bx]
    sub cx,[xr_gy]                  ; the mask row
    cmp cx,[xr_gh]
    jae .no
    mov bx,ax
    sub bx,[xr_gx]                  ; the mask column
    mov si,[xr_gwb]
    shl si,1
    shl si,1
    shl si,1
    cmp bx,si
    jae .no
    push ax
    push dx
    mov ax,cx
    mul word [xr_gwb]
    mov cx,bx
    shr bx,1
    shr bx,1
    shr bx,1
    add bx,ax
    add bx,[xr_goff]
    and cl,7
    mov al,80h
    shr al,cl
    mov es,[xr_gseg]
    test [es:bx],al
    pop dx
    pop ax
    jz .no
    add ax,[xr_vx]                  ; band-local x and y, in the strip?
    sub ax,[bx_x0]
    cmp ax,[bx_w]
    jae .no
    mov bx,dx
    add bx,[xr_vy]
    sub bx,[bx_y0]
    cmp bx,[bx_h]
    jae .no
    xchg ax,bx
    mul word [bx_pw]                ; (DX is ours: pushed above)
    mov cx,bx
    shr bx,1
    shr bx,1
    shr bx,1
    add bx,ax
    add bx,[bx_band]
    and cl,7
    mov al,80h
    shr al,cl
    mov es,[bx_bs]
    mov cx,[bx_np]
.k:
    or [es:bx],al                   ; white: the bit in every plane
    add bx,[bx_psz]
    loop .k
.no:
    pop si
    pop dx
    pop cx
    pop ax
    ret

; -------------------------------------------------------- outline
; void xr_outline(int lx1,int ly1,int lx2,int ly2,int colour,int dashed)
; A 1-pixel rectangle, inclusive logical corners, its rows through the map,
; clipped to the room: an edge outside it is not drawn.
_xr_outline:
    push bp
    mov bp,sp
    push es
    mov ax,[bp+6]                   ; rows
    mov dx,[bp+10]
    cmp ax,dx
    jg .out
    test dx,dx
    jl .out
    cmp ax,XR_ROOMH
    jge .out
    xor bx,bx                       ; D1 = rowinv[max(ly1, 0)]
    test ax,ax
    jl .r1
    mov bx,ax
.r1:
    shl bx,1
    add bx,[xr_rinv]
    mov bx,[bx]
    mov ax,[xr_rows]
    cmp bx,ax
    jge .out
    mov [xr_od1],bx
    dec ax                          ; D2 = rowinv[ly2 + 1] - 1, or R - 1
    cmp dx,XR_ROOMH-1
    jge .r2
    mov si,dx
    shl si,1
    add si,[xr_rinv]
    mov ax,[si+2]
    dec ax
.r2:
    cmp ax,bx
    jge .r3
    mov ax,bx
.r3:
    mov [xr_od2],ax
    mov ax,[bp+4]                   ; X1 = lx1, or its parity at 0
    test ax,ax
    jge .x1
    and ax,1
.x1:
    mov [xr_ox1],ax
    mov cx,[bp+8]                   ; X2 = min(lx2, 447)
    cmp cx,XR_ROOMW-1
    jle .x2
    mov cx,XR_ROOMW-1
.x2:
    mov [xr_ox2],cx
    cmp ax,cx
    jg .out
    cmp word [bp+6],0               ; top
    jl .nt
    mov bx,[xr_od1]
    mov dx,bx
    call xr_line
.nt:
    cmp word [bp+10],XR_ROOMH-1     ; bottom
    jg .nb
    mov bx,[xr_od2]
    mov dx,bx
    mov ax,[xr_ox1]
    mov cx,[xr_ox2]
    call xr_line
.nb:
    mov ax,[bp+4]                   ; left
    test ax,ax
    jl .nl
    mov cx,ax
    mov bx,[xr_od1]
    mov dx,[xr_od2]
    call xr_line
.nl:
    mov ax,[bp+8]                   ; right
    cmp ax,XR_ROOMW-1
    jg .out
    mov cx,ax
    mov bx,[xr_od1]
    mov dx,[xr_od2]
    call xr_line
.out:
    pop es
    pop bp
    ret

; xr_line: AX,BX - CX,DX = logical x / room display row, inclusive, a
; horizontal or vertical line, through bx_fill or (dashed) bx_dots step 2.
; BP = xr_outline's frame. Clobbers everything but BP and DS.
xr_line:
    mov si,[xr_vx]
    add ax,si
    add cx,si
    mov si,[xr_vy]
    add bx,si
    add dx,si
    push word [bp+12]               ; colour
    cmp word [bp+14],0
    je .solid
    mov si,2
    push si
    push dx
    push cx
    push bx
    push ax
    call _bx_dots
    add sp,12
    ret
.solid:
    push dx
    push cx
    push bx
    push ax
    call _bx_fill
    add sp,10
    ret

; -------------------------------------------------------- loading
; void xr_decimate(unsigned seg) - one 336-row plane (56 B rows) at seg:0
; -> R rows in place: row d = old row rowmap[d] (>= d, so forward is safe).
_xr_decimate:
    push bp
    mov bp,sp
    push es
    mov es,[bp+4]
    cld
    mov bx,[xr_rmap]
    mov dx,[xr_rows]
    xor di,di
    mov cl,3
.r:
    mov si,[bx]
    inc bx
    inc bx
    shl si,cl                       ; s * 8
    mov ax,si
    shl si,cl                       ; s * 64
    sub si,ax                       ; s * 56
    cmp si,di
    je .n
    push cx
    push di
    push ds
    push es
    pop ds
    mov cx,28
    rep movsw
    pop ds
    pop di
    pop cx
.n:
    add di,56
    dec dx
    jnz .r
    pop es
    pop bp
    ret

; unsigned xr_fletcher(unsigned seg, unsigned off, unsigned len)
; Fletcher-16 as apps/boratype/bt_codec.c: a = (a + byte) mod 255,
; b = (b + a) mod 255, a | b << 8. Sums run 16 bits wide for 16 bytes and
; fold mod 255 by an end-around add (256 == 1 mod 255); 255 means 0.
_xr_fletcher:
    push bp
    mov bp,sp
    push ds
    mov si,[bp+6]
    mov dx,[bp+8]
    mov ds,[bp+4]
    cld
    xor ax,ax
    xor bx,bx                       ; a
    xor di,di                       ; b
.blk:
    mov cx,16
    cmp dx,cx
    jae .f
    mov cx,dx
.f:
    sub dx,cx
    jcxz .done
.b:
    lodsb
    add bx,ax
    add di,bx
    loop .b
    add bl,bh                       ; both sums mod 255 (256 == 1)
    adc bl,0
    xor bh,bh
    mov cx,di
    add cl,ch
    adc cl,0
    xor ch,ch
    mov di,cx
    jmp .blk
.done:
    mov ax,di
    cmp al,0FFh
    jne .a
    xor al,al
.a:
    cmp bl,0FFh
    jne .bb
    xor bl,bl
.bb:
    mov ah,al
    mov al,bl
    pop ds
    pop bp
    ret

section .bss
xr_rmap: resw 1                     ; xr_setup's three, in argument order
xr_rinv: resw 1
xr_rows: resw 1
xr_vx: resw 1                       ; xr_view's two
xr_vy: resw 1
xr_bseg: resw 4                     ; xr_basesegs' four
xr_gseg: resw 1                     ; xr_glass's six
xr_goff: resw 1
xr_gx: resw 1
xr_gy: resw 1
xr_gwb: resw 1
xr_gh: resw 1
xr_c1: resw 1
xr_c2: resw 1
xr_r1: resw 1
xr_r2: resw 1
xr_bc0: resw 1
xr_cn: resw 1
xr_crows: resw 1
xr_cstr: resw 1
xr_cmap: resw 1
xr_coff: resw 1
xr_cpo: resw 1
xr_csp: resw 1
xr_pseg: resw 4
xr_sseg: resw 1
xr_wb: resw 1
xr_h: resw 1
xr_str: resw 1
xr_nst: resw 1
xr_x0: resw 1
xr_j1: resw 1
xr_j2: resw 1
xr_n: resw 1
xr_ly: resw 1
xr_d: resw 1
xr_dend: resw 1
xr_srow: resw 1
xr_rs: resw 1
xr_rd: resw 1
xr_tlo: resw 1
xr_ncp: resw 1
xr_od1: resw 1
xr_od2: resw 1
xr_ox1: resw 1
xr_ox2: resw 1
xr_sh: resb 1
xr_ncol: resb 1
xr_tmp: resb 5*XR_TS
section .text
