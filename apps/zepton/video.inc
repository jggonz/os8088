; ZEPTON's drawing drivers. Everything above this file draws on the cart's
; own 128x128 raster with the cart's sixteen colours.
;
;   vga     mode 0Dh, hidden page, 4 pixels a byte, each line scanned three
;           times. Write mode 3: the byte written is the mask, so nothing
;           but a new colour costs an OUT. Sprites are cached as masks
;   planar  the same on an EGA, which has no such mode: 128 rows on 192
;           lines, 1 and 2, and an OUT a mask
;   nibble  a 64x128-byte RAM buffer, one nibble a pixel. A nibble holds two
;           CGA pixels or four Hercules dots, already dithered, so
;           presenting is a copy
;
; ES = the surface while a frame is drawn. Every driver keeps DS, ES.

VIEW_H   equ 121                 ; the cart clips play above its status bar
P_STRIDE equ 40

; --- shared clipping ---------------------------------------------------------
; rectw - PICO-8's rectfill: inclusive, corners in any order.
; in: AX=x0 BX=y0 CX=x1 DX=y1, [ink] = the cart's colour. Clobbers all.
rectw:
    mov di,ax                   ; most need no clipping
    or di,bx
    or di,cx
    or di,dx
    test di,0FF80h
    jnz .clip
    cmp ax,cx
    ja .clip
    cmp bx,dx
    ja .clip
    cmp dx,[clip_y1]
    jbe .y1
.clip:
    cmp ax,cx
    jle .xok
    xchg ax,cx
.xok:
    cmp bx,dx
    jle .yok
    xchg bx,dx
.yok:
    or cx,cx
    js .out
    or dx,dx
    js .out
    cmp ax,127
    jg .out
    cmp bx,[clip_y1]
    jg .out
    or ax,ax
    jns .x0
    xor ax,ax
.x0:
    or bx,bx
    jns .y0
    xor bx,bx
.y0:
    cmp cx,127
    jle .x1
    mov cx,127
.x1:
    cmp dx,[clip_y1]
    jle .y1
    mov dx,[clip_y1]
.y1:
    mov ch,cl
    mov cl,al
    mov dh,dl
    mov dl,bl
    call ink_map
    jmp [d_rect]
.out:
    ret

; ink_map - BL = [ink] through the palette in force. Keeps the rest.
ink_map:
    mov bx,[pal_ptr]
    add bl,[ink]
    adc bh,0
    mov bl,[bx]
    ret

; psetw - AX=x DX=y (screen), [ink]. Keeps AX, CX, DX, SI, BP. Not DI.
psetw:
    cmp ax,127
    ja .out
    cmp dx,[clip_y1]
    ja .out
    push ax
    push cx
    mov cl,al
    call ink_map
    call [d_pset]
    pop cx
    pop ax
.out:
    ret

; --- the nibble buffer ---------------------------------------------------------
; CL..CH = x, DL..DH = y, BL = colour.
nib_rect:
    xor bh,bh
    shl bx,1
    mov ax,[nib_pat+bx]
    test dl,1
    jz .even
    xchg al,ah
.even:
    mov bl,dl
    xor bh,bh
    shl bx,1
    mov di,[nib_row+bx]
    sub dh,dl
    mov dl,dh
    xor dh,dh
    inc dx
    mov bp,dx                   ; rows
    mov bl,cl
    shr bl,1
    xor bh,bh
    add di,bx                   ; first byte
    mov bl,ch
    shr bl,1
    mov bh,cl
    shr bh,1
    sub bl,bh                   ; last byte - first byte
    xor bh,bh
    test cl,1
    jz .left_done
    push ax
    push cx
    push di
    push bx
    and ax,0F0Fh
    mov cx,bp
    mov bx,64
.left:
    mov dl,[di]
    and dl,0F0h
    or dl,al
    mov [di],dl
    xchg al,ah
    add di,bx
    loop .left
    pop bx
    pop di
    pop cx
    pop ax
    inc di
    dec bx
.left_done:
    test ch,1
    jnz .right_done
    push ax
    push di
    push bx
    add di,bx
    and ax,0F0F0h
    mov cx,bp
    mov bx,64
.right:
    mov dl,[di]
    and dl,0Fh
    or dl,al
    mov [di],dl
    xchg al,ah
    add di,bx
    loop .right
    pop bx
    pop di
    pop ax
    dec bx
.right_done:
    inc bx
    jle .out                    ; no whole byte between the edges
    cmp bx,1
    je .one
    mov dl,ah                   ; AX = this row's word, DX = the next row's
    mov dh,ah
    mov ah,al
    mov si,bx
    neg bx
    add bx,64
    shr si,1
    jc .odd
.erow:
    mov cx,si
    rep stosw
    add di,bx
    xchg ax,dx
    dec bp
    jnz .erow
.out:
    ret
.odd:
    mov cx,si
    rep stosw
    stosb
    add di,bx
    xchg ax,dx
    dec bp
    jnz .odd
    ret
.one:
    mov cx,bp
    mov bx,64
.orow:
    mov [di],al
    xchg al,ah
    add di,bx
    loop .orow
    ret

; CL = x, DL = y, BL = colour. Keeps CX, DX, SI, BP.
nib_pset:
    xor bh,bh
    shl bx,1
    mov ax,[nib_pat+bx]
    test dl,1
    jz .even
    mov al,ah
.even:
    mov bl,dl
    xor bh,bh
    shl bx,1
    mov di,[nib_row+bx]
    mov bl,cl
    xor bh,bh
    shr bl,1
    jc .odd
    and al,0F0h
    mov ah,[bx+di]
    and ah,0Fh
    or al,ah
    mov [bx+di],al
    ret
.odd:
    and al,0Fh
    mov ah,[bx+di]
    and ah,0F0h
    or al,ah
    mov [bx+di],al
    ret

; --- mode 0Dh ------------------------------------------------------------------
; Set/reset supplies the colour on all four planes. The bit mask cuts the
; edges, and XCHG loads the latches and stores in one instruction.
pl_ink:                         ; BL = colour. Keeps all but AX.
    cmp bl,[pl_col]
    je .same
    mov [pl_col],bl
    push dx
    mov ah,bl
    xor al,al
    mov dx,3CEh
    out dx,ax
    pop dx
.same:
    ret

pl_rect:
    call pl_ink
    xor bh,bh
    mov bl,dl
    shl bx,1
    mov di,[pl_ofs+bx]
    add di,[pg_ofs]
    mov al,dh                   ; row y begins on line y*3/2
    inc ax
    mov ah,al
    shr ah,1
    add al,ah
    sub al,dl
    shr dl,1
    sub al,dl
    xor ah,ah
    mov bp,ax                   ; scan lines
    xor bh,bh
    mov bl,cl
    and bl,3
    mov al,[pl_lmask+bx]        ; BH = 0 here
    mov bl,ch
    and bl,3
    mov ah,[pl_rmask+bx]
    shr cl,1
    shr cl,1
    shr ch,1
    shr ch,1
    mov bl,cl
    add di,bx
    mov bl,ch
    sub bl,cl                   ; BX = bytes from first to last
    jnz .wide
    and ah,al
    jmp pl_column
.wide:
    cmp al,0FFh
    je .left_done
    push ax
    push bx
    mov ah,al
    call pl_column
    pop bx
    pop ax
    inc di
    dec bx
.left_done:
    cmp ah,0FFh
    je .right_done
    push bx
    push di
    add di,bx
    call pl_column
    pop di
    pop bx
    dec bx
.right_done:
    inc bx
    jle .out
    cmp bx,1
    je .one
    call pl_solid
    mov dx,P_STRIDE
    sub dx,bx
    shr bx,1
    jc .odd
.erow:
    mov cx,bx
    rep stosw
    add di,dx
    dec bp
    jnz .erow
.out:
    ret
.odd:
    mov cx,bx
    rep stosw
    stosb
    add di,dx
    dec bp
    jnz .odd
    ret
.one:
    mov ah,0FFh
; AH = bit mask, DI = first byte, BP = lines. Keeps DI, BP.
pl_column:
    push di
    push dx
    mov [pl_msk],ah
    mov al,8
    mov dx,3CEh
    out dx,ax
    mov cx,bp
    shr cx,1
    jnc .pairs
    xchg al,[es:di]
    add di,P_STRIDE
.pairs:
    shr cx,1
    jnc .fours
    xchg al,[es:di]
    xchg al,[es:di+P_STRIDE]
    add di,2*P_STRIDE
.fours:
    jcxz .done
.four:
    xchg al,[es:di]
    xchg al,[es:di+P_STRIDE]
    xchg al,[es:di+2*P_STRIDE]
    xchg al,[es:di+3*P_STRIDE]
    add di,4*P_STRIDE
    loop .four
.done:
    pop dx
    pop di
    ret
pl_solid:
    cmp byte [pl_msk],0FFh
    je .same
    mov byte [pl_msk],0FFh
    push ax
    push dx
    mov ax,0FF08h
    mov dx,3CEh
    out dx,ax
    pop dx
    pop ax
.same:
    ret
pl_lmask db 0FFh,3Fh,0Fh,3
pl_rmask db 0C0h,0F0h,0FCh,0FFh
pl_pmask db 0C0h,30h,0Ch,3

pl_pset:
    call pl_ink
    xor bh,bh
    mov bl,cl
    and bl,3
    mov ah,[pl_pmask+bx]
    cmp ah,[pl_msk]
    je .masked
    mov [pl_msk],ah
    mov al,8
    push dx
    mov dx,3CEh
    out dx,ax
    pop dx
.masked:
    mov bl,dl
    shl bx,1
    mov di,[pl_ofs+bx]
    add di,[pg_ofs]
    mov bl,cl
    shr bl,1
    shr bl,1
    add di,bx                   ; BH = 0: y was under 128
    xchg ah,[es:di]
    test dl,1                   ; an odd row has two lines
    jz .out
    xchg ah,[es:di+P_STRIDE]
.out:
    ret

; Before a frame: the planes answer to set/reset in write mode 0.
pl_begin:
    mov byte [pl_msk],0
    mov dx,3CEh
    mov ax,0F01h
    out dx,ax
    mov ax,0005h
    out dx,ax
    mov ax,0003h
    out dx,ax
    mov dx,3C4h
    mov ax,0F02h
    out dx,ax
    ret

; --- the same on a VGA -----------------------------------------------------------
; CMP loads the latches, the store writes the colour where AL has bits.
vg_rect:
    cmp bl,[pl_col]
    je .ink
    mov [pl_col],bl
    mov ah,bl
    xor al,al
    mov si,dx
    mov dx,3CEh
    out dx,ax
    mov dx,si
.ink:
    xor bh,bh
    sub dh,dl                   ; rows - 1
    mov bl,dl
    shl bx,1
    mov di,[pl_ofs+bx]
    add di,[pg_ofs]
    mov dl,dh
    xor dh,dh
    inc dx
    mov bp,dx                   ; rows
    xor bh,bh
    mov bl,cl
    and bl,3
    mov al,[pl_lmask+bx]
    mov bl,ch
    and bl,3
    mov ah,[pl_rmask+bx]
    shr cl,1
    shr cl,1
    shr ch,1
    shr ch,1
    mov bl,cl
    add di,bx
    mov bl,ch
    sub bl,cl                   ; BX = bytes from first to last
    jz .single
    cmp al,0FFh
    je .left_done
    call vg_column
    inc di
    dec bx
.left_done:
    mov al,ah
    cmp al,0FFh
    je .right_done
    push di
    add di,bx
    call vg_column
    pop di
    dec bx
.right_done:
    inc bx
    jle .out
    mov ax,0FFFFh
    mov dx,P_STRIDE
    sub dx,bx
    shr bx,1
    jz .one
    jc .odd
    cmp bx,1
    je .two
.erow:
    mov cx,bx
    rep stosw
    add di,dx
    dec bp
    jnz .erow
.out:
    ret
.odd:
    mov cx,bx
    rep stosw
    stosb
    add di,dx
    dec bp
    jnz .odd
    ret
.two:
    mov cx,bp
.word:
    stosw
    add di,dx
    loop .word
    ret
.one:                           ; whole bytes need no latches
    mov cx,bp
.byte:
    stosb
    add di,dx
    loop .byte
    ret
.single:
    and al,ah
; AL = mask, DI = first byte, BP = rows. Keeps AX, BX, DI, BP.
vg_column:
    push di
    mov dx,P_STRIDE-1
    mov cx,bp
    shr cx,1
    jnc .pairs
    cmp al,[es:di]
    stosb
    add di,dx
.pairs:
    jcxz .done
.pair:
    cmp al,[es:di]
    stosb
    add di,dx
    cmp al,[es:di]
    stosb
    add di,dx
    loop .pair
.done:
    pop di
    ret

vg_pset:
    cmp bl,[pl_col]
    je .ink
    mov [pl_col],bl
    mov ah,bl
    xor al,al
    push dx
    mov dx,3CEh
    out dx,ax
    pop dx
.ink:
    xor bh,bh
    mov bl,dl
    shl bx,1
    mov di,[pl_ofs+bx]
    add di,[pg_ofs]
    xor bh,bh
    mov bl,cl
    and bl,3
    mov al,[pl_pmask+bx]
    mov bl,cl
    shr bl,1
    shr bl,1
    cmp al,[es:bx+di]
    mov [es:bx+di],al
    ret

; A cached sprite: its size, then for each colour a count, the colour and
; that many (screen offset, mask) entries. A sprite is made the first time it
; shows at each of the four places in a byte. The cache is the buffer that
; only a CGA or a Hercules draws in.
SC_TAB  equ surface             ; a word for each of 128 sprites, four places
SC_POOL equ surface+1024
SC_MOST equ 850                 ; what four cells can take
vg_spr:
    call sc_find
    jnc .out
    jmp spr_walk
.out:
    ret
; sc_find - spr's inputs. CF = 1: not for the cache (it is clipped, or
; large), AX, BX, CX and DX as they were. Else it is drawn.
sc_find:
    cmp cx,120
    ja .no                      ; unsigned: off the left as well
    cmp dx,VIEW_H-8
    ja .low
.high:
    cmp bx,0101h
    je .fits
    cmp cx,112
    ja .no
    cmp bx,0102h                ; the guns, two wide
    je .fits
    cmp bx,0202h
    jne .no
    cmp dx,VIEW_H-16
    ja .no
.fits:
    push bp
    xor ah,ah
    mov si,ax
    shl si,1
    shl si,1
    mov di,cx
    and di,3
    add si,di
    shl si,1
    add si,SC_TAB
    cmp word [si],0
    jne .made
    call sc_make
.made:
    mov si,[si]
    cmp [si],bx
    jne .other
    inc si
    inc si
    mov bx,dx
    shl bx,1
    mov bx,[pl_ofs+bx]
    add bx,[pg_ofs]
    shr cx,1
    shr cx,1
    add bx,cx
    mov dx,3CEh
.group:
    lodsw                       ; how many, and their colour
    or al,al
    jz .drawn
    mov cl,al
    xor ch,ch
    mov al,[sc_ink]
    cmp al,0FFh
    jne .forced
    mov al,ah
    xor ah,ah
    mov di,ax
    add di,[pal_ptr]
    mov al,[di]
.forced:
    cmp al,[pl_col]
    je .entry
    mov [pl_col],al
    mov ah,al
    xor al,al
    out dx,ax
.entry:
    lodsw
    mov di,ax
    lodsb
    cmp al,[es:bx+di]
    mov [es:bx+di],al
    loop .entry
    jmp .group
.drawn:
    pop bp
    clc
    ret
.low:                           ; the status bar's own hang over the bottom,
    cmp word [clip_y1],127      ; but only by blank rows
    jne .no
    cmp byte [mode_],0
    je .high
    jmp .no
.other:
    pop bp
.no:
    stc
    ret

sc_reset:
    push es
    push ds
    pop es
    push cx
    push di
    xor ax,ax
    mov di,SC_TAB
    mov cx,512
    cld
    rep stosw
    mov word [sc_ptr],SC_POOL
    pop di
    pop cx
    pop es
    ret
; sc_make - AX = sprite, BX = cells, CX = x, SI = its table word: build it.
; Keeps all but BP, DI.
sc_make:
    cmp word [sc_ptr],surface+128*64-SC_MOST
    jbe .room
    push ax
    call sc_reset
    pop ax
.room:
    push es
    push ax
    push bx
    push cx
    push dx
    push si
    push ds
    pop es
    mov di,[sc_ptr]
    mov [si],di
    mov [di],bx
    inc di
    inc di
    mov dx,ax
    and ax,0F0h                 ; sheet row: 8 lines of 64 bytes
    and dx,15
    shl dx,1
    shl dx,1
    push cx
    mov cl,5
    shl ax,cl
    add ax,dx
    add ax,gfx
    mov [sc_src],ax
    pop cx
    shl bl,1
    shl bl,1
    mov [sc_wd],bl               ; bytes across
    shl bh,1
    shl bh,1
    shl bh,1
    mov [sc_ht],bh
    mov bx,cx
    and bx,3
    mov al,[pl_pmask+bx]
    mov [sc_bit],al
    push di                     ; which colours it has
    mov di,sc_has
    xor ax,ax
    mov cx,8
    rep stosw
    pop di
    mov si,[sc_src]
    mov dh,[sc_ht]
.look:
    mov ch,0
    mov cl,[sc_wd]
    push si
.pixels:
    lodsb
    mov bl,al
    and bx,15
    mov byte [sc_has+bx],1
    mov bl,al
    shr bl,1
    shr bl,1
    shr bl,1
    shr bl,1
    mov byte [sc_has+bx],1
    loop .pixels
    pop si
    add si,64
    dec dh
    jnz .look
    mov byte [sc_c],1
.colour:
    mov bl,[sc_c]
    xor bh,bh
    cmp [sc_has+bx],bh
    je .next
    mov bp,di                   ; the count goes here
    xor al,al
    stosb
    mov al,bl
    stosb
    mov si,[sc_src]
    xor dx,dx
    mov cl,[sc_ht]
.row:
    push si
    push dx
    mov bl,[sc_bit]             ; BL = this pixel's bits, BH = the mask
    xor bh,bh
    mov ch,[sc_wd]
.byte:
    lodsb
    mov ah,al
    shr ah,1
    shr ah,1
    shr ah,1
    shr ah,1
    call .pixel
    mov ah,al
    and ah,15
    call .pixel
    dec ch
    jnz .byte
    call .put
    pop dx
    pop si
    add si,64
    add dx,P_STRIDE
    dec cl
    jnz .row
.next:
    inc byte [sc_c]
    cmp byte [sc_c],16
    jb .colour
    xor al,al
    stosb
    mov [sc_ptr],di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    pop es
    ret
.pixel:
    cmp ah,[sc_c]
    jne .clear
    or bh,bl
.clear:
    shr bl,1
    shr bl,1
    jnz .same
    call .put
    mov bl,0C0h
    inc dx
.same:
    ret
.put:
    or bh,bh
    jz .same
    push ax
    mov ax,dx
    stosw
    mov al,bh
    stosb
    pop ax
    xor bh,bh
    inc byte [ds:bp]
    ret

; --- sprites -------------------------------------------------------------------
; spr - in: AL = the cart's sprite number, BL = cells wide, BH = cells high,
; CX = x, DX = y (screen). Colour 0 is clear. Clobbers all.
; The clipping is settled here. The row loops see [sp_n] pixels that show.
spr:
    cmp byte [planar],2
    je vg_spr
spr_walk:
    xor ah,ah
    mov si,ax
    and si,15
    shl si,1
    shl si,1                    ; column byte
    and al,0F0h                 ; sheet row: 8 lines of 64 bytes
    shl ax,1
    shl ax,1
    shl ax,1
    shl ax,1
    shl ax,1
    add si,ax
    add si,gfx
    mov ax,cx
    mov cl,3
    shl bl,cl                   ; pixels across, rows down
    shl bh,cl
    mov cl,bl
    xor ch,ch
    mov di,ax                   ; x
    or di,di
    jns .left
    add cx,di
    jle .out
    neg di
    shr di,1                    ; an odd start would split a byte: the
    jnc .even                   ; pixel before the edge is let through
    inc cx                      ; and dropped by the row loops
    mov ax,-1
    jmp .byte
.even:
    xor ax,ax
.byte:
    add si,di
    mov di,ax
.left:
    cmp di,127
    jg .out
    mov ax,128
    sub ax,di
    cmp cx,ax
    jle .right
    mov cx,ax
.right:
    mov [sp_n],cx
    mov [sp_x],di
    or dx,dx
    jns .top
    add bh,dl                   ; rows above the screen
    jle .out
    neg dx
    mov cl,6
    shl dx,cl
    add si,dx
    xor dx,dx
.top:
    mov ax,[clip_y1]
    inc ax
    sub ax,dx
    jle .out
    mov bl,bh
    xor bh,bh
    cmp bx,ax
    jle .rows
    mov bx,ax
.rows:
    mov [sp_h],bl
    mov [sp_y],dx
    cmp byte [planar],0
    jne pl_spr
    jmp nib_spr
.out:
    ret

; Planar: a pixel joins the mask until the colour or the byte changes.
; DI = screen byte, BL = the pixel's bits, DH = mask so far, DL = its colour.
%macro PL_PIXEL 0               ; AH = colour
    cmp ah,dl
    je %%same
    or dh,dh
    jz %%new
    call pl_flush
%%new:
    mov dl,ah
%%same:
    or ah,ah
    jz %%clear
    or dh,bl
%%clear:
    shr bl,1
    shr bl,1
    jnz %%in
    or dh,dh
    jz %%empty
    call pl_flush
%%empty:
    mov bl,0C0h
    inc di
%%in:
%endmacro
pl_spr:
    mov bx,[sp_y]
    shl bx,1
    mov di,[pl_ofs+bx]
    add di,[pg_ofs]
    shr bx,1
    call pl_two
    mov ax,[sp_x]
    mov bx,ax
    sar ax,1
    sar ax,1
    add di,ax
    and bx,3
    mov bl,[pl_pmask+bx]
    xor dx,dx
    mov bp,[sp_n]
    push si
    or ax,ax
    jns .pair
    lodsb                       ; x = -1: the first of the pair is off
    and al,15
    jmp .first
.pair:
    lodsb
.first:
    or al,al
    jz .none
    mov ah,al
    mov cl,4
    shr ah,cl
    PL_PIXEL
    dec bp
    jz .end
    mov ah,al
    and ah,15
    PL_PIXEL
    dec bp
    jnz .pair
.end:
    or dh,dh
    jz .row
    call pl_flush
.row:
    pop si
    add si,64
    inc word [sp_y]
    dec byte [sp_h]
    jz .out
    jmp pl_spr
.none:
    or dh,dh
    jz .skip
    call pl_flush
.skip:
    dec bp
    jz .row
    shr bl,1
    shr bl,1
    jnz .second
    mov bl,0C0h
    inc di
.second:
    shr bl,1
    shr bl,1
    jnz .stay
    mov bl,0C0h
    inc di
.stay:
    dec bp
    jnz .pair
    jmp .row
.out:
    ret
; pl_two - [sp_two] = the lines row BL takes: an EGA gives odd ones two.
pl_two:
    mov byte [sp_two],1
    cmp byte [planar],2
    je .out
    and bl,1
    add [sp_two],bl
.out:
    ret
; pl_flush - write the mask DH in the raw colour DL at DI. DH = 0 after.
pl_flush:
    push ax
    push bx
    mov bx,dx
    xor bh,bh
    add bx,[pal_ptr]
    mov ah,[bx]
    mov bx,dx
    mov dx,3CEh
    cmp ah,[pl_col]
    je .ink
    mov [pl_col],ah
    xor al,al
    out dx,ax
.ink:
    mov ah,bh
    cmp byte [planar],2
    jne .ega
    cmp ah,[es:di]
    mov [es:di],ah
    jmp .one
.ega:
    cmp ah,[pl_msk]
    je .set
    mov [pl_msk],ah
    mov al,8
    out dx,ax
.set:
    xchg al,[es:di]
    cmp byte [sp_two],1
    je .one
    xchg al,[es:di+P_STRIDE]
.one:
    mov dl,bl
    xor dh,dh
    pop bx
    pop ax
    ret
; pl_bits - AH = bit mask at DI, on this sprite row's lines. Clobbers AX, DX.
pl_bits:
    cmp byte [planar],2
    jne .ega
    cmp ah,[es:di]
    mov [es:di],ah
    ret
.ega:
    cmp ah,[pl_msk]
    je .set
    mov [pl_msk],ah
    mov al,8
    mov dx,3CEh
    out dx,ax
.set:
    xchg al,[es:di]
    cmp byte [sp_two],1
    je .out
    xchg al,[es:di+P_STRIDE]
.out:
    ret

; Nibble: the colours become dither nibbles once, sixteen for even rows and
; sixteen for odd. DI = byte, CH = 1 in its low nibble.
%macro NIB_PIXEL 0              ; BL = colour, not 0
    mov al,[bx]
    mov ah,[es:di]
    test ch,1
    jnz %%odd
    and ax,0FF0h
    jmp short %%put
%%odd:
    and ax,0F00Fh
%%put:
    or al,ah
    mov [es:di],al
%endmacro
nib_spr:
    push si
    mov si,[pal_ptr]
    mov di,sp_pat
    mov cx,16
.pattern:
    lodsb
    mov bl,al
    xor bh,bh
    shl bx,1
    mov ax,[nib_pat+bx]
    mov [di],al
    mov [di+16],ah
    inc di
    loop .pattern
    pop si
.row:
    mov bx,[sp_y]
    shl bx,1
    mov di,[nib_row+bx]
    mov ax,[sp_x]
    mov ch,al
    sar ax,1                    ; -1: the byte before, the odd nibble
    add di,ax
    mov bx,sp_pat
    test byte [sp_y],1
    jz .pat
    mov bx,sp_pat+16
.pat:
    mov [sp_tab],bx
    mov bp,[sp_n]
    push si
    test bp,1                   ; whole source bytes, none cut in two?
    jnz .slow
    cmp word [sp_x],0
    jl .slow
    shr bp,1
    test ch,1
    mov cl,4
    jnz .oddx
.even:                          ; both pixels in one byte
    lodsb
    or al,al
    jz .eskip
    mov dl,al
    and al,15
    jz .ehigh
    xlat
    and al,15
    mov ah,[di]
    and ah,0F0h
    or al,ah
    mov [di],al
.ehigh:
    mov al,dl
    shr al,cl
    jz .eskip
    xlat
    and al,0F0h
    mov ah,[di]
    and ah,15
    or al,ah
    mov [di],al
.eskip:
    inc di
    dec bp
    jnz .even
    jmp .end
.oddx:                          ; the first ends a byte, the next begins one
    lodsb
    or al,al
    jz .oskip
    mov dl,al
    shr al,cl
    jz .olow
    xlat
    and al,15
    mov ah,[di]
    and ah,0F0h
    or al,ah
    mov [di],al
.olow:
    mov al,dl
    and al,15
    jz .oskip
    xlat
    and al,0F0h
    mov ah,[di+1]
    and ah,15
    or al,ah
    mov [di+1],al
.oskip:
    inc di
    dec bp
    jnz .oddx
    jmp .end
.slow:
    mov cl,[si]
    inc si
    cmp word [sp_x],0
    jge .first
    and cl,15
    jmp .first
.pair:
    mov cl,[si]
    inc si
.first:
    or cl,cl
    jz .none
    mov al,cl
    shr al,1
    shr al,1
    shr al,1
    shr al,1
    jz .hiout
    call .put
.hiout:
    inc ch
    test ch,1
    jnz .hisame
    inc di
.hisame:
    dec bp
    jz .end
    mov al,cl
    and al,15
    jz .loout
    call .put
.loout:
    inc ch
    test ch,1
    jnz .losame
    inc di
.losame:
    dec bp
    jnz .pair
.end:
    pop si
    add si,64
    inc word [sp_y]
    dec byte [sp_h]
    jnz .row
    ret
.none:
    inc di
    sub bp,2
    jg .pair
    jmp .end
.put:
    mov bx,[sp_tab]
    xor ah,ah
    add bx,ax
    NIB_PIXEL
    ret

; puff_spr - AL = a smoke frame at CX,DX (-7..127), every dot in [ink].
; The frames were packed to a bit a pixel by puff_init.
puff_spr:
    cmp byte [planar],2
    jne .walk
    call ink_map                ; a cached sprite, all in one colour
    mov [sc_ink],bl
    mov bx,0101h
    call sc_find
    mov byte [sc_ink],0FFh
    jc .walk
    ret
.walk:
    sub al,64
    xor ah,ah
    mov si,ax
    shl si,1
    shl si,1
    shl si,1
    add si,puff_bits
    call ink_map
    mov bp,8
    cmp byte [planar],0
    je .nibble
    push dx
    push cx
    call pl_ink
    pop cx
    pop dx
.row:
    cmp dx,VIEW_H-1
    ja .skip                    ; unsigned: above the top too
    mov al,[si]
    or al,al
    jz .skip
    push cx
    push dx
    mov bx,dx
    shl bx,1
    mov di,[pl_ofs+bx]
    add di,[pg_ofs]
    shr bx,1
    call pl_two
    call puff_clip              ; AL loses what is off the sides
    jz .off
    mov bl,al                   ; to two bits a pixel
    and bx,15
    mov dl,[puff_wide+bx]
    mov bl,al
    shr bl,1
    shr bl,1
    shr bl,1
    shr bl,1
    mov dh,[puff_wide+bx]
    mov ax,cx
    sar ax,1
    sar ax,1
    add di,ax
    and cl,3
    shl cl,1
    xor bl,bl                   ; DH:DL:BL
    or cl,cl
    jz .bytes
    mov bh,dl
    shr dx,cl
    xor bl,bl
    shr bx,cl
.bytes:
    mov ah,dh
    or ah,ah
    jz .b1
    push dx
    call pl_bits
    pop dx
.b1:
    inc di
    mov ah,dl
    or ah,ah
    jz .b2
    call pl_bits
.b2:
    inc di
    mov ah,bl
    or ah,ah
    jz .off
    call pl_bits
.off:
    pop dx
    pop cx
.skip:
    inc si
    inc dx
    dec bp
    jnz .row
    ret
.nibble:
    xor bh,bh
    shl bx,1
    mov ax,[nib_pat+bx]
    mov [sp_pat],ax
.nrow:
    cmp dx,VIEW_H-1
    ja .nskip
    mov al,[si]
    or al,al
    jz .nskip
    call puff_clip
    jz .nskip
    push dx
    push cx
    mov dh,al
    mov bx,dx
    xor bh,bh
    shl bx,1
    mov di,[nib_row+bx]
    mov ax,cx
    sar ax,1
    add di,ax
    mov dl,[sp_pat]
    test bl,2                   ; an odd row
    jz .ndots
    mov dl,[sp_pat+1]
.ndots:
    mov ch,cl
.ndot:
    shl dh,1
    jnc .nclear
    mov al,dl
    mov ah,[es:di]
    test ch,1
    jnz .nodd
    and ax,0FF0h
    jmp short .nput
.nodd:
    and ax,0F00Fh
.nput:
    or al,ah
    mov [es:di],al
.nclear:
    inc ch
    test ch,1
    jnz .nsame
    inc di
.nsame:
    or dh,dh
    jnz .ndot
    pop cx
    pop dx
.nskip:
    inc si
    inc dx
    dec bp
    jnz .nrow
    ret
; puff_clip - AL = eight pixels from x = CX: ZF when none is on the screen.
puff_clip:
    or cx,cx
    jns .right
    push cx
    neg cx
    mov ah,0FFh
    shr ah,cl
    and al,ah
    pop cx
    ret
.right:
    cmp cx,120
    jbe .in
    push cx
    sub cx,120
    mov ah,0FFh
    shl ah,cl
    and al,ah
    pop cx
    ret
.in:
    or al,al
    ret
puff_wide db 0,3,0Ch,0Fh,30h,33h,3Ch,3Fh,0C0h,0C3h,0CCh,0CFh,0F0h,0F3h,0FCh,0FFh
; puff_init - pack sheet sprites 64..95 to a bit a pixel. ES = DS.
puff_init:
    mov di,puff_bits
    xor dx,dx                   ; sprite
.sprite:
    mov ax,dx
    and ax,15
    shl ax,1
    shl ax,1
    add ax,gfx+4*512
    test dl,16
    jz .first
    add ax,512
.first:
    mov si,ax
    mov ch,8
.row:
.byte:
    lodsb
    mov ah,al
    and ah,0F0h
    neg ah                      ; CF = it is not clear
    rcl bl,1
    and al,15
    neg al
    rcl bl,1
    inc byte [puff_step]
    test byte [puff_step],3
    jnz .byte
    mov al,bl
    stosb
    add si,60
    dec ch
    jnz .row
    inc dx
    cmp dx,32
    jb .sprite
    ret

; --- circles, lines, digits ----------------------------------------------------
; circf - PICO-8's circfill. AX = x, DX = y, CX = radius, [ink].
circf:
    or cx,cx
    js .out
    cmp cx,160
    ja .out
    or cx,cx
    jz psetw
    cmp cx,1
    je .plus
    mov [ci_x],ax
    mov [ci_y],dx
    add dx,cx                   ; off the screen altogether?
    js .out
    sub dx,cx
    sub dx,cx
    cmp dx,[clip_y1]
    jg .out
    mov [ci_w],cx               ; half width at this row
    mov word [ci_h],0           ; rows from the centre
    mov ax,1
    sub ax,cx
    mov [ci_e],ax
; The midpoint walk. Rows near the centre step one at a time and rows at
; the caps are drawn once, when their half width is final.
.step:
    mov ax,[ci_h]
    cmp ax,[ci_w]
    jg .out
    mov cx,[ci_w]
    call .pair                  ; rows +-h, half width w
    mov ax,[ci_h]
    inc word [ci_h]
    cmp word [ci_e],0
    jge .narrow
    mov ax,[ci_h]
    shl ax,1
    inc ax
    add [ci_e],ax
    jmp .step
.narrow:
    mov cx,ax                   ; rows +-w, half width h, before w shrinks
    mov ax,[ci_w]
    cmp ax,cx
    je .shrink
    call .pair
.shrink:
    dec word [ci_w]
    mov ax,[ci_h]
    sub ax,[ci_w]
    shl ax,1
    inc ax
    add [ci_e],ax
    jmp .step
.out:
    ret
.plus:                          ; radius 1: a cross
    push ax
    push dx
    mov bx,dx
    mov cx,ax
    dec bx
    inc dx
    call rectw
    pop dx
    pop ax
    mov bx,dx
    mov cx,ax
    dec ax
    inc cx
    jmp rectw
.pair:                          ; AX = rows from the centre, CX = half width
    push ax
    push cx
    mov bx,[ci_y]
    add bx,ax
    call .span
    pop cx
    pop ax
    or ax,ax
    jz .out
    mov bx,[ci_y]
    sub bx,ax
.span:
    mov dx,bx
    mov ax,[ci_x]
    sub ax,cx
    add cx,[ci_x]
    jmp rectw

; circo - PICO-8's circ, the outline.
circo:
    mov [ci_x],ax
    mov [ci_y],dx
    or cx,cx
    js .out
    cmp cx,160
    ja .out
    mov [ci_w],cx
    mov word [ci_h],0
    mov ax,1
    sub ax,cx
    mov [ci_e],ax
.step:
    mov cx,[ci_w]
    mov bx,[ci_h]
    cmp bx,cx
    jg .out
    call .four
    xchg bx,cx
    call .four
    inc word [ci_h]
    mov ax,[ci_h]
    cmp word [ci_e],0
    jl .outer
    dec word [ci_w]
    sub ax,[ci_w]
.outer:
    shl ax,1
    inc ax
    add [ci_e],ax
    jmp .step
.out:
    ret
.four:                          ; (+-CX, +-BX)
    push bx
    push cx
    mov ax,[ci_x]
    mov dx,[ci_y]
    add ax,cx
    add dx,bx
    call .dot
    sub ax,cx
    sub ax,cx
    call .dot
    sub dx,bx
    sub dx,bx
    call .dot
    add ax,cx
    add ax,cx
    call .dot
    pop cx
    pop bx
    ret
.dot:
    push bx
    call psetw
    pop bx
    ret

; linew - AX,BX to CX,DX (screen), [ink]. Lengths past 300 are refused:
; the cart only gets there with an object behind the camera.
linew:
    mov [ln_x],ax
    mov [ln_y],bx
    mov word [ln_sx],1
    mov word [ln_sy],1
    sub cx,ax
    jns .dx
    neg cx
    neg word [ln_sx]
.dx:
    sub dx,bx
    jns .dy
    neg dx
    neg word [ln_sy]
.dy:
    cmp cx,300
    ja .out
    cmp dx,300
    ja .out
    mov [ln_dx],cx
    mov [ln_dy],dx
    cmp cx,dx
    jb .steep
    mov si,cx                   ; steps left
    mov bp,cx
    shr bp,1
.flat:
    call .dot
    dec si
    js .out
    mov ax,[ln_sx]
    add [ln_x],ax
    sub bp,[ln_dy]
    jns .flat
    add bp,[ln_dx]
    mov ax,[ln_sy]
    add [ln_y],ax
    jmp .flat
.steep:
    mov si,dx
    mov bp,dx
    shr bp,1
.tall:
    call .dot
    dec si
    js .out
    mov ax,[ln_sy]
    add [ln_y],ax
    sub bp,[ln_dx]
    jns .tall
    add bp,[ln_dy]
    mov ax,[ln_sx]
    add [ln_x],ax
    jmp .tall
.dot:
    mov ax,[ln_x]
    mov dx,[ln_y]
    jmp psetw
.out:
    ret

; digits - AX = -999..999, CX = x, DX = y: PICO-8's own 3x5 digits.
digits:
    mov [tx_x],cx
    mov [tx_y],dx
    or ax,ax                    ; ground between the ship and the camera
    jns .plus
    neg ax
    push ax
    mov ax,111000000b
    call glyph
    pop ax
.plus:
    mov bl,100
    xor si,si                   ; nothing printed yet
.place:
    cmp bl,1
    je .last
    xor dx,dx
    xor bh,bh
    div bx
    or al,al
    jnz .show
    or si,si
    jz .skip
.show:
    push dx
    push bx
    mov si,ax
    shl si,1
    mov ax,[glyph_num+si]
    call glyph
    pop bx
    pop dx
    mov si,1
.skip:
    mov ax,dx
    cmp bl,100
    mov bl,10
    je .place
    mov bl,1
    jmp .place
.last:
    mov si,ax
    shl si,1
    mov ax,[glyph_num+si]
; glyph - AX = fifteen bits, three a row from the top. Steps [tx_x] by 4.
glyph:
    push si
    shl ax,1
    mov si,ax
    mov dx,[tx_y]
    mov ch,5
.row:
    mov ax,[tx_x]
    mov cl,3
.bit:
    shl si,1
    jnc .clear
    push cx
    call psetw
    pop cx
.clear:
    inc ax
    dec cl
    jnz .bit
    inc dx
    dec ch
    jnz .row
    add word [tx_x],4
    pop si
    ret
glyph_num dw 31599,11415,29671,29647,23497,31183,31215,29257,31727,31695
glyph_press dw 111101111100100b,111101110101101b,111100110100111b
            dw 011100111001110b,011100111001110b
; press - "press" at CX, DX in [ink].
press:
    mov [tx_x],cx
    mov [tx_y],dx
    mov si,glyph_press
    mov cx,5
.next:
    lodsw
    push cx
    call glyph
    pop cx
    loop .next
    ret

; --- adapters ------------------------------------------------------------------
; video_init - after OSAPI_FSX_MODE. [adapter] = VID_*.
video_init:
    mov word [pal_ptr],pal_id
    mov word [clip_y1],127
    mov byte [page],0
    mov word [pg_ofs],0
    cmp byte [adapter],VID_VGA
    je .planar
    cmp byte [adapter],VID_EGA
    jne .nibble
.planar:
    mov byte [planar],1
    mov word [d_rect],pl_rect
    mov word [d_pset],pl_pset
    ; pl_ofs = the byte of line y or y*3/2, 32 pixels in.
    xor si,si                   ; y
    mov di,4 * P_STRIDE + 4     ; EGA: four blank lines above
    cmp byte [adapter],VID_VGA
    jne .lines
    mov di,2 * P_STRIDE + 4     ; VGA: two rows
.lines:
    mov ax,si
    cmp byte [adapter],VID_VGA
    je .ratio
    shr ax,1
    add ax,si
.ratio:
    mov bx,si
    shl bx,1
    mov cx,P_STRIDE
    mul cx
    add ax,di
    mov [pl_ofs+bx],ax
    inc si
    cmp si,128
    jbe .lines
    call palette
    cmp byte [adapter],VID_VGA
    jne .ega
    call vga_rows
    mov byte [planar],2
    mov word [d_rect],vg_rect
    mov word [d_pset],vg_pset
    mov byte [sc_ink],0FFh
    call sc_reset
    mov word [pg_size],P_STRIDE * 136
    jmp .paged
.ega:
    mov word [pg_size],2000h
.paged:
    mov ax,[fsi+FSI_SEG]
    mov [draw_seg],ax
    ret
.nibble:
    mov byte [planar],0
    mov word [d_rect],nib_rect
    mov word [d_pset],nib_pset
    mov [draw_seg],ds
    mov si,pat_cga
    cmp byte [adapter],VID_HERC
    jne .pat
    mov si,pat_herc
.pat:
    push es
    push ds
    pop es
    mov di,nib_pat
    mov cx,16
    cld
    rep movsw
    pop es
    xor bx,bx
    mov ax,surface
.rows:
    mov [nib_row+bx],ax
    add ax,64
    inc bx
    inc bx
    cmp bx,256
    jb .rows
    cmp byte [adapter],VID_HERC
    je .out
.out:
    ret

; ground - the CGA's shared colour: black behind the menus, the sea in a game.
ground:
    cmp byte [adapter],VID_CGA
    jne .out
    mov al,10h                  ; green, red and yellow
    cmp byte [mode_],0
    jne .set
    inc ax
.set:
    mov dx,3D9h
    out dx,al
.out:
    ret

; The mode doubles 200 lines to 400. Three scans of one line instead make
; 133 rows, so the cart's 128 take a memory line each and every dot is even.
vga_rows:
    mov dx,3D4h
    mov al,9
    out dx,al
    inc dx
    in al,dx
    and al,60h
    or al,2
    out dx,al
    ret

; The cart's own colours on a DAC. An EGA in a 200-line mode has the CGA's
; sixteen, so each colour takes the nearest one there.
palette:
    cmp byte [adapter],VID_VGA
    je .dac
    xor bx,bx
.reg:
    push bx
    mov si,bx
    mov bh,[ega_ink+bx]
    mov ax,1000h
    int 10h
    pop bx
    inc bx
    cmp bl,16
    jb .reg
    ret
.dac:
    mov si,dac
    xor bl,bl
    cld
.color:
    mov al,bl
    cmp al,8                    ; the attribute registers point 8..15 at 10h
    jb .low
    add al,8
.low:
    mov dx,3C8h
    out dx,al
    inc dx
    mov cx,3
.gun:
    lodsb
    out dx,al
    jmp short $+2
    loop .gun
    inc bl
    cmp bl,16
    jb .color
    ret
dac db 0,0,0, 7,10,20, 31,9,20, 0,33,20, 42,20,13, 23,21,19, 48,48,49, 63,60,58
    db 63,0,19, 63,40,0, 63,59,9, 0,57,13, 10,43,63, 32,29,39, 63,29,42, 63,51,42
ega_ink db 0,1,5,2,6,10h,7,17h,4,14h,16h,12h,13h,11h,15h,17h

; Two bytes a colour, even rows then odd, both nibbles alike.
; CGA pairs: 0 the blue border colour, 1 green, 2 red, 3 yellow.
pat_cga  db 00h,00h, 00h,00h, 22h,00h, 55h,55h, 99h,66h, 11h,44h, 77h,0DDh, 0FFh,0FFh
         db 0AAh,0AAh, 0BBh,0EEh, 0FFh,0FFh, 55h,55h, 0CCh,33h, 88h,22h, 0EEh,0BBh, 0FFh,0BBh
pat_herc db 00h,00h, 00h,00h, 44h,00h, 55h,00h, 55h,0AAh, 22h,88h, 0EEh,0BBh, 0FFh,0FFh
         db 0AAh,55h, 0DDh,77h, 0FFh,0EEh, 55h,0FFh, 0AAh,0FFh, 88h,22h, 0BBh,55h, 0FFh,0DDh

frame_begin:
    mov es,[draw_seg]
    cld
    cmp byte [planar],0
    je .out
    mov al,[page]
    xor al,1
    mov [page],al
    xor ah,ah
    neg ax
    and ax,[pg_size]
    mov [pg_ofs],ax
    ; The page about to be drawn stays on the glass until the flip latches.
    ; A slow machine has spent longer than a retrace on its steps.
    cmp byte [rated],0
    je .wait
    call clock
    sub ax,[flipped]
    cmp ax,2
    jae .begin
.wait:
    mov al,FSXW_VSYNC
    call OSAPI_FSX_WAIT
.begin:
    mov byte [pl_col],0FFh
    cmp byte [planar],2
    jne pl_begin
    mov dx,3CEh                 ; write mode 3, no rotation, every bit
    mov ax,0305h
    out dx,ax
    mov ax,0003h
    out dx,ax
    mov ax,0FF08h
    out dx,ax
    mov dx,3C4h
    mov ax,0F02h
    out dx,ax
.out:
    ret

frame_show:
    cmp byte [planar],0
    je .copy
    mov bx,[pg_ofs]             ; the start address latches at the retrace
    mov dx,3D4h
    mov al,0Ch
    mov ah,bh
    out dx,ax
    mov al,0Dh
    mov ah,bl
    out dx,ax
    call clock
    mov [flipped],ax
    ret
.copy:
    mov bp,64                   ; pairs of rows; the last three hold only the
    xor al,al                   ; status bar, which seldom changes
    xchg al,[bar_new]
    or al,[mode_]
    jnz .all
    mov bp,61
.all:
    push es
    mov es,[fsi+FSI_SEG]
    mov si,surface
    cmp byte [adapter],VID_HERC
    je .herc
    ; 128 rows on 192 lines: rows go out 0,0,1, 2,2,3 ...
    mov di,2 * 80 + 8
.pair:
    push si
    call .cga
    pop si
    call .cga
    call .cga
    dec bp
    jnz .pair
    pop es
    ret
.cga:
    mov cx,32
    rep movsw
    xor di,2000h
    test di,2000h
    jnz .second
    add di,80                   ; back in bank 0: the next pair of lines
.second:
    sub di,64
    ret
.herc:
    mov di,13 + 90 * 11         ; 256 lines, from line 44
    shl bp,1
.hrow:
    push si
    call .hline
    pop si
    call .hline
    dec bp
    jnz .hrow
    pop es
    ret
.hline:
    mov cx,32
    rep movsw
    add di,2000h - 64
    jns .in                     ; past the fourth bank
    sub di,8000h - 90
.in:
    ret
