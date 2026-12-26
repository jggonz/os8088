; ZEPTON's title and score pages: menu(), sf(), tri().
; The stars borrow the terrain's rows, which only a game needs.

ST_R  equ 0                     ; radius
ST_A  equ 2                     ; angle, 65536 to a turn
ST_H  equ 4                     ; six past places: x, y, z bytes
ST_B  equ 22
STARS equ 400
%if STARS*ST_B > ROWB*NZ
    %error "the stars must fit in the terrain's rows"
%endif

; sine - AX = 1024ths of a turn, sine16 - AX = 65536ths: AX = sin, 1.14.
; Keep CX, SI, DI.
sine:
    push cx
    mov cl,6
    shl ax,cl
    pop cx
    jmp sine16
cosine16:
    add ax,4000h
sine16:
    push cx
    push si
    mov si,ax
    test ax,4000h               ; second half of a half turn runs backwards
    jz .rising
    neg ax
.rising:
    and ax,7FFFh
    test ah,40h
    jz .in
    mov ax,4000h                ; the crest itself
.in:
    mov cx,ax
    mov bx,ax
    push cx
    mov cl,6
    shr bx,cl
    pop cx
    shl bx,1
    mov ax,[sin_q+bx]
    and cx,63
    jz .whole
    push ax
    mov dx,[sin_q+bx+2]
    sub dx,ax
    mov ax,dx
    mul cx
    mov cl,6
    shr ax,cl
    pop dx
    add ax,dx
.whole:
    or si,si
    jns .positive
    neg ax
.positive:
    pop si
    pop cx
    ret

; menu_init - scatter the stars.
menu_init:
    mov word [t],0
    mov word [t_frac],0
    mov byte [hist],0
    push es
    push ds
    pop es
    cld
    mov di,cells
    mov cx,[star_n]
.star:
    mov ax,480
    call rndn
    add ax,32
    stosw
    call rnd
    stosw
    mov ax,8080h                ; no history yet
    push cx
    mov cx,9
    rep stosw
    pop cx
    loop .star
    pop es
    ret

menu_step:
    inc word [now]
    mov ax,[t_frac]
    add ax,32
    cmp ax,60
    jb .t
    sub ax,60
    inc word [t]
.t:
    mov [t_frac],ax
    cmp byte [wait_press],0
    je .out
    dec byte [wait_press]
.out:
    ret

; turn_of - BX = a period in t: AX = t's place in it, 65536 to a turn.
turn_of:
    mov ax,[t]
    xor dx,dx
    div bx
    xor ax,ax
    div bx
    ret

menu_frame:
    mov word [clip_y1],127
    mov word [pal_ptr],pal_id
    mov word [cam_x],0
    mov word [cam_y],0
    FILL 0,0,127,127,0
    INK 1
    cmp word [d_rect],pl_rect
    je .hint
    INK 13                      ; navy is black on two and four colours
.hint:
    mov cx,1
    mov dx,122
    call press
    mov bx,3240                 ; a/3
    call turn_of
    call sine16
    neg ax
    mov [sf_z],ax               ; 1024 units, in sixteenths
    mov bx,1080                 ; a
    call turn_of
    call cosine16
    mov [sf_a],ax               ; a quarter turn either way
    mov cl,4
    sar ax,cl
    mov [sf_x],ax               ; 128 units, in eighths
    mov bx,2160                 ; a/2
    call turn_of
    call cosine16
    mov cl,4
    sar ax,cl
    mov [sf_y],ax
    call starfield
    call sound
    cmp byte [mode_],2
    je .scores
    mov al,72
    mov bx,0105h
    mov cx,89
    mov dx,121
    call spr
    jmp logo
.scores:
    mov byte [tr_i],0
.ring:
    call triangle
    inc byte [tr_i]
    cmp byte [tr_i],8
    jb .ring
    mov al,107
    mov bx,0105h
    mov cx,44
    mov dx,34
    call spr
    mov byte [tr_i],0
.line:
    mov al,6
    mul byte [tr_i]
    add ax,46
    mov [tr_y],ax
    mov dx,ax
    mov cx,36
    mov al,122
    mov bx,0101h
    call spr
    mov byte [nb_red],0
    mov al,[tr_i]
    xor ah,ah
    inc ax
    mov bl,1
    mov cx,44
    mov dx,[tr_y]
    call nbr
    mov al,123
    mov bx,0101h
    mov cx,52
    mov dx,[tr_y]
    call spr
    mov bl,[tr_i]
    xor bh,bh
    shl bx,1
    mov ax,[scores+bx]
    cmp ax,[score]              ; this game's own flashes
    jne .plain
    or ax,ax
    jz .plain
    test byte [t],32
    jnz .plain
    mov byte [nb_red],16
.plain:
    mov bl,4
    mov cx,84
    mov dx,[tr_y]
    call nbr
    inc byte [tr_i]
    cmp byte [tr_i],8
    jb .line
    ret

; The logo and the credit are masks. Their colours are three ramps in the
; sheet (rows 64..66) sliding past: one each for face, edge and credit.
logo:
    mov ax,[t]
    shr ax,1
    shr ax,1
    and ax,127
    mov [lg_n],ax
    mov byte [lg_j],0
.row:
    mov al,[lg_j]
    xor ah,ah
    mov bx,ax
    add ax,[lg_n]
    mov dx,64
    call sheet
    mov [lg_edge],al
    mov ax,[lg_n]
    sub ax,bx
    mov dx,65
    call sheet
    mov [lg_face],al
    mov al,[lg_j]
    xor ah,ah
    add ax,80
    mov cl,6
    shl ax,cl
    add ax,gfx
    mov si,ax
    mov dl,[lg_j]
    add dl,55
    mov cl,16
    mov ch,47
.pair:
    lodsb
    or al,al
    jz .none
    mov ah,al
    shr al,1
    shr al,1
    shr al,1
    shr al,1
    call .dot
    inc cl
    mov al,ah
    and al,15
    call .dot
    inc cl
    jmp .on
.none:
    add cl,2
.on:
    dec ch
    jnz .pair
    inc byte [lg_j]
    cmp byte [lg_j],16
    jb .row
    mov byte [lg_j],0           ; the credit
.credit:
    mov al,[lg_j]
    xor ah,ah
    add ax,[lg_n]
    mov dx,66
    call sheet
    mov [lg_face],al
    mov byte [lg_edge],0
    mov al,[lg_j]
    xor ah,ah
    add ax,72
    mov cl,6
    shl ax,cl
    add ax,gfx
    mov si,ax
    mov dl,[lg_j]
    add dl,71
    mov cl,30
    mov ch,34
.cpair:
    lodsb
    mov ah,al
    shr al,1
    shr al,1
    shr al,1
    shr al,1
    call .dot
    inc cl
    mov al,ah
    and al,15
    call .dot
    inc cl
    dec ch
    jnz .cpair
    inc byte [lg_j]
    cmp byte [lg_j],5
    jb .credit
    ret
.dot:                           ; AL = the mask, at CL,DL. Keeps AX, CX, DX.
    mov bl,[lg_edge]
    cmp al,3
    je .ink
    mov bl,[lg_face]
    cmp al,11
    jne .clear
.ink:
    or bl,bl
    jz .clear
    push ax
    push cx
    xor dh,dh
    call [d_pset]
    pop cx
    pop ax
.clear:
    ret
; sheet - AX = x, DX = y: AL = the sheet's colour, 0 outside. Keeps BX, CX.
sheet:
    cmp ax,127
    ja .out
    push bx
    push cx
    mov cl,6
    shl dx,cl
    shr ax,1
    mov bx,ax
    pushf
    add bx,dx
    mov al,[gfx+bx]
    popf
    jc .low
    mov cl,4
    shr al,cl
.low:
    and al,15
    pop cx
    pop bx
    ret
.out:
    xor al,al
    ret

; place3 - [p3_r] radius, AX = angle, [p3_z] depth in sixteenths:
; AX,DX = the point from the screen's centre. CF = 1 when it is too far out.
place3:
    push ax
    call cosine16
    imul word [p3_r]            ; r * cos in 1.14, to eighths
    call .eighths
    add ax,[sf_x]
    call .flatten
    pop bx
    jc .out
    push ax
    mov ax,bx
    call sine16
    neg ax
    imul word [p3_r]
    call .eighths
    add ax,[sf_y]
    call .flatten
    mov dx,ax
    pop ax
.out:
    ret
.eighths:                       ; DX:AX >> 11
    mov cl,5
    mov bl,ah
    shl dx,cl
    mov cl,3
    shr bl,cl
    xor bh,bh
    mov ax,dx
    or ax,bx
    ret
.flatten:                       ; * 64 / z
    mov bx,ax
    or bx,bx
    jns .positive
    neg bx
.positive:
    shr bx,1
    shr bx,1
    cmp bx,[p3_z]               ; past 256 pixels
    jae .far
    mov bx,64
    imul bx
    idiv word [p3_z]
    clc
    ret
.far:
    stc
    ret

starfield:
    mov al,[hist]
    inc al
    cmp al,6
    jb .slot
    xor al,al
.slot:
    mov [hist],al
    mov cx,[star_n]
    mov [sf_n],cx
    mov si,cells
    mov ax,4096                 ; even depths, front to back
    xor dx,dx
    div cx
    mov [sf_dz],ax
    mov ax,[sf_z]
    mov [sf_zi],ax
.star:
    mov ax,[sf_dz]
    add [sf_zi],ax
    mov ax,[sf_zi]
    and ax,4095
    jnz .deep
    inc ax
.deep:
    mov [p3_z],ax
    mov ax,[si+ST_R]
    mov [p3_r],ax
    mov ax,[si+ST_A]
    add ax,[sf_a]
    call place3
    mov cx,8080h
    jc .store
    add ax,80
    cmp ax,160
    jae .store
    add dx,80
    cmp dx,160
    jae .store
    sub al,80
    sub dl,80
    mov cl,al
    mov ch,dl
.store:
    mov al,[hist]
    call .past
    mov [bx],cx
    mov ax,[p3_z]
    mov cl,4
    shr ax,cl
    mov [bx+2],al
    mov [sf_now],bx
    cmp byte [bx],80h
    je .next
    ; colour and trail from the depth: k = 6 - z/48
    xor ah,ah
    mov dl,48
    div dl
    mov dl,6
    sub dl,al
    mov [sf_k],dl
    mov ax,[sf_n]
    and al,1
    mov ah,6
    mul ah
    add al,[sf_k]
    mov [sf_c],al
    mov al,[hist]               ; the oldest place
    inc al
    cmp al,6
    jb .oldest
    xor al,al
.oldest:
    call .past
    cmp byte [bx],80h
    je .next
    mov di,[sf_now]
    mov al,[bx]
    sub al,[di]
    call .within
    jae .next
    mov al,[bx+1]
    sub al,[di+1]
    call .within
    jae .next
    mov al,[bx+2]
    sub al,[di+2]
    jnc .older
    neg al
.older:
    cmp al,200
    jae .next
    cmp byte [sf_k],2
    ja .trail
    mov bl,[sf_c]
    xor bh,bh
    mov al,[star_ramp+bx-1]
    mov [ink],al
    mov al,[di]
    cbw
    add ax,64
    mov cx,ax
    mov al,[di+1]
    cbw
    add ax,64
    mov dx,ax
    mov ax,cx
    call psetw
.next:
    add si,ST_B
    test byte [sf_n],15
    jnz .quiet
    push si
    call sound
    pop si
.quiet:
    dec word [sf_n]
    jz .out
    jmp .star
.out:
    ret
.trail:                         ; k-1 segments, the oldest first
    mov al,[sf_k]
    dec al
    mov [sf_j],al
.segment:
    mov bl,[sf_c]
    sub bl,[sf_j]
    xor bh,bh
    mov al,[star_ramp+bx-1]
    mov [ink],al
    mov al,[sf_j]
    call .ago
    push cx
    push dx
    mov al,[sf_j]
    dec al
    call .ago
    pop bx
    pop ax
    push si
    call linew
    pop si
    dec byte [sf_j]
    jnz .segment
    jmp .next
.ago:                           ; AL = frames ago: CX,DX on the screen
    mov ah,[hist]
    sub ah,al
    jns .mod
    add ah,6
.mod:
    mov al,ah
    call .past
    mov al,[bx]
    cbw
    add ax,64
    mov cx,ax
    mov al,[bx+1]
    cbw
    add ax,64
    mov dx,ax
    ret
.past:                          ; AL = a history slot: BX = its place
    xor ah,ah
    mov bx,ax
    shl bx,1
    add bx,ax
    lea bx,[bx+si+ST_H]
    ret
.within:                        ; |AL| < 64: CF = 1
    add al,63
    cmp al,127
    ret
star_ramp db 1,2,14,15,7,8,1,5,13,12,7,8

; tri() - one of eight triangles tumbling past the scores.
triangle:
    mov al,[tr_i]               ; z = 256 - 32i + 1024*sin(a/3)
    xor ah,ah
    mov cl,9
    shl ax,cl
    neg ax
    add ax,[sf_z]
    and ax,4095
    mov [p3_z],ax
    mov cl,9
    mov bx,ax
    shr bx,cl
    mov al,[tri_ramp+bx]
    mov [ink],al
    cmp word [p3_z],256         ; under 16 units it is all off the screen
    jb .out
    xor di,di
.corner:
    ; angle = i/6 + 2m/6 -+ 1/24, m = corner/2
    mov ax,di
    shr ax,1
    shl ax,1
    add al,[tr_i]
    mov bx,10923
    mul bx
    mov bx,2731
    test di,1
    jnz .plus
    neg bx
.plus:
    add ax,bx
    add ax,[sf_a]
    mov word [p3_r],20
    cmp di,6
    jb .inner
    mov word [p3_r],28
.inner:
    push di
    call place3
    pop di
    jnc .near
    mov ax,1000
.near:
    add ax,64
    add dx,64
    mov bx,di
    shl bx,1
    shl bx,1
    mov [tri_xy+bx],ax
    mov [tri_xy+bx+2],dx
    inc di
    cmp di,12
    jb .corner
    mov si,tri_lines
    mov byte [n_left],9
.edge:
    lodsw
    push si
    mov bl,al
    xor bh,bh
    mov si,bx
    mov bl,ah
    mov di,bx
    mov ax,[tri_xy+si]
    mov bx,[tri_xy+si+2]
    mov cx,[tri_xy+di]
    mov dx,[tri_xy+di+2]
    cmp ax,500
    jg .skip
    cmp cx,500
    jg .skip
    call linew
.skip:
    pop si
    dec byte [n_left]
    jnz .edge
.out:
    ret
tri_ramp db 8,8,8,8,8,8,2,1
tri_lines db 24,44, 0,4, 24,28, 28,32, 8,12, 32,36, 36,40, 16,20, 40,44
