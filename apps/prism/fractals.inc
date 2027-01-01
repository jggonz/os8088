; Prism §152.2. Three quadratic orbits, Pascal's gasket modulo two,
; a carpet in base three and a dragon constructed by folding.
pf_names:
    db 'Mandelbrot    ','Julia Lace    ','Burning Ship  '
    db 'Sierpinski    ','Persian Carpet','Dragon Fold   '

pr_fractals:
    xor ax, ax
    mov al, [pr_row]
    mov [pf_y], ax
    add al, [pr_rows]
    mov [pf_end], al
    mov byte [pf_height], 1
    cmp byte [pr_item], 3
    jae .row
    call pf_scale
.row:
    mov di, pf_line
    mov al, [pr_item]
    cmp al, 3
    jb .orbit
    je .gasket
    cmp al, 4
    je .rug
    call pf_dragon
    jmp short .emit
.rug:
    call pf_carpet
    jmp short .emit
.gasket:
    call pf_gasket
    jmp short .emit
.orbit:
    call pf_orbit
.emit:
    ; The sentinel terminates even a completely black scanline.
    mov di, pf_line
    mov bx, [pf_y]
    xor ax, ax
.run:
    mov dx, ax
    mov al, [di]
    mov [pr_ink], al
    mov cx, 257
    repe scasb
    dec di
    mov cx, di
    sub cx, pf_line+1
    mov ax, dx
    call pr_span
    cmp byte [pf_height], 2
    jne .next
    inc bx
    call pr_span
    dec bx
.next:
    mov ax, cx
    inc ax
    cmp ax, 256
    jb .run
    mov al, [pf_height]
    add [pf_y], al
    mov al, [pf_y]
    cmp al, [pf_end]
    jb .row
    ret

; Origins, sample spacing and palette pointers in study order.
; Coordinates use 12 fractional bits. The ship looks near the mast
; at (-1.76, -0.03), with negative imaginary coordinates at the top.
pf_views:
    dw -11008,-4464, 62, pf_sea
    dw -7424, -4176, 58, pf_iris
    dw -7584,  -328,  3, pf_fire

pf_scale:
    mov al, [pr_item]
    mov ah, 8
    mul ah
    mov bx, ax
    mov ax, [pf_views+bx]
    mov [pf_x0], ax
    mov ax, [pf_views+bx+2]
    mov [pf_y0], ax
    mov ax, [pf_views+bx+6]
    cmp byte [pr_mono], 0
    je .color
    mov ax, pf_ash
.color:
    mov [pf_ramp], ax
    mov ax, [pf_views+bx+4]
    mov [pf_dy], ax
    mov byte [pf_width], 1
    cmp byte [pr_cpu], CPU_386
    jae .fine
    mov byte [pf_width], 2
    shl ax, 1
    cmp byte [pr_cpu], CPU_286
    jae .fine
    mov byte [pf_height], 2
.fine:
    mov [pf_dx], ax
    ret

pf_orbit:
    mov ax, [pf_y]
    mul word [pf_dy]
    add ax, [pf_y0]
    mov [pf_v], ax
    mov ax, [pf_x0]
    mov [pf_u], ax
    mov ax, [pf_v]
    mov [pf_cy], ax
    cmp byte [pr_item], 1
    jne .pixel
    mov word [pf_cx], 1167          ; Julia c = 0.285 + 0.01i
    mov word [pf_cy], 41
.pixel:
    push di
    mov bx, [pf_u]
    mov cx, [pf_v]
    cmp byte [pr_item], 1
    jne .parameter
    xchg bx, cx                     ; rotate the Julia set by 90 degrees
    neg bx
    jmp short .julia
.parameter:
    mov [pf_cx], bx                 ; parameter plane, begin at z = c
.julia:
    xor si, si
.iter:
    ; BX,CX = x,y. DI:BP and DX:AX are their full Q24 squares.
    ; Checking the high word first rejects |z|² >= 4 before either
    ; component can grow past six. At 1023, include the carry
    ; from the low halves to decide which side of four we are on.
    mov ax, bx
    imul ax
    mov di, dx
    mov bp, ax
    mov ax, cx
    imul ax
    add di, dx
    cmp di, 1023
    ja .escaped
    jb .under
    add bp, ax
    jc .escaped
    sub bp, ax
.under:
    sub di, dx
    sub bp, ax
    sbb di, dx
%rep 4
    shl bp, 1
    rcl di, 1
%endrep
    mov ax, bx
    imul cx
    cmp byte [pr_item], 2
    jne .signed
    ; Burning Ship uses 2|xy| as the imaginary part.
    test dx, dx
    jns .signed
    neg dx
    neg ax
    sbb dx, 0
.signed:
%rep 5
    shl ax, 1
    rcl dx, 1
%endrep
    mov bx, [pf_cx]
    add bx, di
    mov cx, [pf_cy]
    add cx, dx
    inc si
    cmp si, 24
    jb .iter
    xor al, al
    jmp short .store
.escaped:
    mov bx, [pf_ramp]
    mov al, [bx+si]
.store:
    pop di
    stosb
    cmp byte [pf_width], 1
    je .step
    stosb
.step:
    mov ax, [pf_dx]
    add [pf_u], ax
    cmp di, pf_line+256
    jb .pixel
    ret

pf_sea:
    db 0,1,9,3,11,15,14,6,4,5,13,15,11,3,9,1,5,13,12,14,15,11,9,3
pf_iris:
    db 0,1,5,13,12,14,15,11,3,9,1,3,11,15,14,12,13,5,1,9,3,11,15,14
pf_fire:
    db 0,0,1,1,1,5,4,6,12,14,15,14,12,4,6,12,14,15,14,12,13,14,15,12
pf_ash:
    db 0,0,8,0,8,15,8,0,8,15,8,15,8,0,8,15,8,0,8,15,8,15,8,15

; A Pascal coefficient is odd iff every set bit of the column
; appears in the row. Group small triangles to preserve open space.
pf_gasket:
    mov bx, [pf_y]
    sub bx, 8
    cmp bx, 128
    jae pf_empty
    mov ax, bx
    sub ax, 128
    mov dl, bl
    mov [pf_tail], bl
    and byte [pf_tail], 3
    not dl
    and dl, 0fch
    mov cl, 4
    shr bx, cl
    mov dh, [pf_coral+bx]
    mov cx, 256
.next:
    mov bx, ax
    shr bx, 1
    test bl, dl
    jnz .gap
    and bl, 3
    cmp bl, [pf_tail]
    ja .gap
    mov [di], dh
    jmp short .advance
.gap:
    mov byte [di], 0
.advance:
    inc di
    inc ax
    loop .next
    ret
pf_tail: db 0
pf_coral:
    db 15,14,12,13,9,11,3,10

pf_empty:
    mov cx, 128
    xor ax, ax
    rep stosw
    ret

; For each coordinate encode a one in every ternary place whose
; digit is 1. A common bit places the sample in a central cutout.
pf_carpet:
    cmp byte [pf_keys+1], 0
    jne .ready
    xor si, si
.build:
    mov ax, si
    mov bx, 3
    mov cx, 5
    xor dh, dh
.digit:
    div bl
    cmp ah, 1
    jne .zero
    or dh, 1
.zero:
    shl dh, 1
    xor ah, ah
    loop .digit
    mov [pf_keys+si], dh
    inc si
    cmp si, 243
    jb .build
.ready:
    mov bx, [pf_y]
    mov dl, [pf_keys+50+bx]
    xor ax, ax
    stosw
    stosw
    stosw
    xor bx, bx
.next:
    mov al, [pf_keys+bx]
    and al, dl
    mov ah, CBLUE
    jz .draw
    mov ah, CBLACK
    test al, 2
    jnz .draw
    mov ah, CLCYAN
    test al, 4
    jnz .draw
    mov ah, CYELLOW
    test al, 8
    jnz .draw
    mov ah, CLMAGENTA
    test al, 16
    jnz .draw
    mov ah, CBLACK
.draw:
    mov al, ah
    stosb
    inc bx
    cmp bx, 243
    jb .next
    mov cx, 7
    xor ax, ax
    rep stosb
    ret

; Fold number n turns according to the bit immediately above its
; lowest one. The 1,024 moves visit a 48 by 32 lattice. Each vertex
; remembers its four incident edges and a colour for that path.
pf_dragon:
    cmp byte [pf_built], 0
    jne .ready
    mov si, pf_path+10*48+37
    xor bx, bx
    mov dx, 1
.fold:
    mov al, [pf_dirs+bx]
    or [si], al
    mov ax, dx
    dec ax
    shr ax, 1
    mov cl, 7
    shr ax, cl
    push bx
    mov bx, ax
    mov al, [pf_hues+bx]
    pop bx
    and byte [si], 15
    or [si], al
    add si, [pf_jump+bx]
    mov al, [pf_dirs+bx+8]
    or [si], al
    mov ax, dx
    neg ax
    and ax, dx
    shl ax, 1
    test ax, dx
    jz .left
    add bx, 2
    jmp short .turn
.left:
    sub bx, 2
.turn:
    and bx, 6
    inc dx
    cmp dx, 1024
    jbe .fold
    or byte [si], 0f0h
    mov byte [pf_built], 1
.ready:
    mov ax, [pf_y]
    sub ax, 8
    cmp ax, 128
    jae pf_empty
    mov bx, ax
    and bx, 3
    shl bx, 1
    shl bx, 1
    add bx, pf_tile
    shr ax, 1
    shr ax, 1
    mov cl, 48
    mul cl
    add ax, pf_path
    mov si, ax
    xor ax, ax
    mov cx, 16
    rep stosw
    mov cx, 48
.cell:
    lodsb
    mov dl, al
    mov dh, al
%rep 4
    shr dh, 1
%endrep
%macro PF_CELL 1
    xor al, al
    test [bx+%1], dl
    jz %%paper
    mov al, dh
%%paper:
    stosb
%endmacro
    PF_CELL 0
    PF_CELL 1
    PF_CELL 2
    PF_CELL 3
%unmacro PF_CELL 1
    loop .cell
    mov cx, 16
    xor ax, ax
    rep stosw
    ret

pf_jump: dw 48,1,-48,-1
pf_dirs: dw 1,2,4,8,4,8,1,2
pf_hues: db 0b0h,090h,0d0h,0c0h,0e0h,0f0h,0a0h,0b0h
pf_tile: db 0,4,4,0, 8,15,15,2, 8,15,15,2, 0,1,1,0

pf_x0:     dw 0
pf_y0:     dw 0
pf_dx:     dw 0
pf_dy:     dw 0
pf_u:      dw 0
pf_v:      dw 0
pf_cx:     dw 0
pf_cy:     dw 0
pf_ramp:   dw 0
pf_y:      dw 0
pf_end:    db 0
pf_height: db 0
pf_width:  db 0
pf_built:  db 0
pf_keys:   times 243 db 0
pf_path:   times 48*32 db 0
pf_line:   times 256 db 0
           db 255
