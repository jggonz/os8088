; Prism §152.2. Orthographic eye at -Z, X right, Y down. Each beam
; visits every solid whose silhouette it crosses, keeping the least Z.
; The second ray from a mirror can hit the ground or another ball.
; XT traces 2x2 cells, AT 2x1, 386 and up individual rays. A run
; of identical samples crosses the viewer interface as one span.
; No recursion, coprocessor, image tables or depth buffer.
py_names:
    db 'Chrome Valley ','Ringworld     ','Neon Horizon  '
    db 'Pearl String  ','Twin Moons    ','Aurora        '

pr_rays:
    xor bx, bx
    mov bl, [pr_item]
    shl bx, 1
    mov ax, [py_scenes+bx]
    mov [py_scene], ax
    mov ax, 0202h                    ; width, height of one sample
    cmp byte [pr_cpu], CPU_286
    jb .pitch
    dec ah
    cmp byte [pr_cpu], CPU_386
    jb .pitch
    dec al
.pitch:
    mov [py_pitch], ax
    mov al, [pr_row]
    mov [py_y], al
    add al, [pr_rows]
    mov [py_end], al
.row:
    mov si, [py_scene]
    mov di, py_primary
    call py_active
    cmp byte [pr_item], 3
    jne .ready
    mov si, py_water
    mov di, py_secondary
    call py_active
.ready:
    xor ax, ax
    mov [py_x], ax
    mov [py_start], ax
    dec al
    mov [pr_ink], al
.pixel:
    call py_cast
    cmp al, [pr_ink]
    je .next
    mov di, [py_x]
    cmp di, [py_start]
    je .first
    push ax
    call py_emit
    pop ax
.first:
    mov [pr_ink], al
    mov [py_start], di
.next:
    mov al, [py_pitch]
    add byte [py_x], al
    jnc .pixel
    mov di, 256
    call py_emit
    mov al, [py_pitch+1]
    add [py_y], al
    mov al, [py_y]
    cmp al, [py_end]
    jb .row
    ret

py_emit:
    mov ax, [py_start]
    mov bx, [py_y]
    mov cx, di
    dec cx
    call pr_span
    cmp byte [py_pitch+1], 1
    je .done
    inc bx
    call pr_span
.done:
    ret

; Each record is X, Y, radius, material, centre Z, shape. Shape > 0
; extends a sphere along Y into a capsule. Shape < 0 sweeps the sphere
; along a circle of radius -shape in the XY plane to make a torus.
py_scenes: dw py_valley, py_ring, py_neon, py_pearls, py_moons, py_aurora
py_valley:
    db 126, 64,49,0,  0,0, 48,91,29,1,-32,0, 209,84,25,2, 8,0
    db 0
py_ring:
    db 128,72,55,6, 0,0, 31,33,15,3,0,0, 214,112,11,7,0,0
    db 0
py_neon:
    db 128,66,15,0, 0,-45, 44,91,20,4,4,0, 213,85,20,5,24,0
    db 0
; The reflected image of a ball in the plane 4y+z=448 is a ball
; centred at C + 2(448-4y-z)(0,4,1)/17, with unchanged radius.
%macro py_bead 5
    db %1,%2,%3,%4,%5,0
%endmacro
%macro py_strand 0
    py_bead 19,46,12,5,64
    py_bead 43,68,17,1,44
    py_bead 78,87,22,2,8
    py_bead 123,95,24,7,-32
    py_bead 164,82,22,4,4
    py_bead 192,57,17,3,36
    py_bead 215,40,13,8,56
    py_bead 236,41,9,5,40
    db 0
%endmacro
py_pearls:
    py_strand
%unmacro py_bead 5
%macro py_bead 5
    db %1,%2+8*(448-4*%2-(%5))/17,%3,%4,%5+2*(448-4*%2-(%5))/17,0
%endmacro
py_water:
    py_strand
%unmacro py_bead 5
%unmacro py_strand 0
py_moons:
    db 95,68,60,7,32,0, 175,88,41,1,-44,0, 212,32,9,3,0,0
    db 0
py_aurora:
    db 32,86,13,0,28,15, 73,75,18,0,0,23, 128,61,23,0,0,31
    db 183,75,18,0,0,23, 224,86,13,0,28,15
    db 0

; floor(sqrt(AX)), unsigned. The trial subtracts the change in the
; square when setting one more bit. SI and DI survive.
py_root:
    xor dx, dx
    mov bx, 4000h
.loop:
    mov cx, dx
    add cx, bx
    shr dx, 1
    cmp ax, cx
    jb .skip
    sub ax, cx
    add dx, bx
.skip:
    shr bx, 1
    shr bx, 1
    jnz .loop
    mov ax, dx
    ret

; Reduce a row to active chords, so empty sky (and in particular
; the water mirror's eight virtual objects) costs only a sentinel.
; Records are source, left, right, vertical displacement, r²-dy².
; For a torus the outer sphere bounds all possible intersections.
py_active:
.next:
    xor bx, bx
    mov bl, [si+2]
    mov al, [si+5]
    cbw
    or ax, ax
    jns .axis
    sub bx, ax
    xor ax, ax
.axis:
    mov dx, [py_y]
    sub dl, [si+1]
    sbb dh, dh
    cmp dx, ax
    jge .cap
    neg ax
    cmp dx, ax
    jle .cap
    xor dx, dx
    jmp short .inside
.cap:
    sub dx, ax
.inside:
    cmp dx, bx
    jg .skip
    mov ax, dx
    neg ax
    cmp ax, bx
    jg .skip
    mov [di+6], dx
    imul al
    mov cx, ax
    mov al, bl
    mul al
    sub ax, cx
    mov [di+8], ax
    call py_root
    xor bx, bx
    mov bl, [si]
    mov [di], si
    add ax, bx
    sub bx, dx
    mov [di+2], bx
    mov [di+4], ax
    add di, 10
.skip:
    add si, 6
    cmp byte [si], 0
    jne .next
    mov word [di], 0
    ret

py_closest:
    mov word [py_z], 32767
.next:
    mov si, [ds:bp]
    test si, si
    jz .done
    mov ax, [py_x]
    cmp ax, [ds:bp+2]
    jl .skip
    cmp ax, [ds:bp+4]
    jg .skip
    call py_hit
.skip:
    add bp, 10
    jmp short .next
.done:
    ret

py_cast:
    mov bp, py_primary
    call py_closest
    cmp byte [pr_item], 1
    jne .plain
    call py_ring_plane
    jnc .plain
    ret
.plain:
    cmp word [py_z], 32767
    jne .lit
    jmp py_world
.lit:
    mov si, [py_obj]
    cmp byte [pr_item], 4
    jne .whole
    call py_crater
.whole:
    cmp byte [si+3], 0
    jne .paint
    call py_mirror
    jmp short .edge
.paint:
    call py_light
.edge:
    ; A narrow rim catches the back light. The mirror needs this
    ; most where the reflection of the sky meets the sky itself.
    mov bx, [py_nz]
    shl bx, 1
    shl bx, 1
    cmp bx, [py_r]
    ja .shine
    mov al, CLCYAN
    cmp byte [pr_item], 2
    jne .done
    mov al, CWHITE
    ret
.shine:
    ; Blinn highlight at the key half-vector (-1,-1,-2).
    ; Test (2*nz)² against the squared threshold to avoid the
    ; stair steps a rounded root leaves through the highlight.
    mov bx, [py_r]
    shl bx, 1
    add bx, [py_r]
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add bx, [py_r]
    add bx, [py_r]                   ; 2.375r
    add bx, [py_nx]
    add bx, [py_ny]
    shr bx, 1
    mov cx, ax
    mov ax, bx
    mul al
    cmp ax, [py_nz2]
    mov ax, cx
    jae .done
    mov al, CWHITE
.done:
    ret

; A sphere's nearer root is z0 - sqrt(r² - dx² - dy²). The capsule
; uses the nearest point on its axis. The torus uses the nearest point
; on its major circle, so its transverse distance is |length(XY) - R|.
py_hit:
    sub al, [si]
    cbw
    mov [py_dx], ax
    mov dx, [ds:bp+6]
    mov [py_dy], dx
    imul al
    mov cx, ax
    cmp byte [si+5], 0
    jl .torus
    mov ax, [ds:bp+8]
    sub ax, cx
    jmp short .depth
.torus:
    mov ax, dx
    imul al
    add ax, cx
    call py_root
    mov bx, ax
    mov al, [si+5]
    cbw
    add ax, bx
    mov cx, ax
    imul al
    mov di, ax
    mov al, [si+2]
    mul al
    sub ax, di
    jnc .tube
    ret
.tube:
    push ax
    mov ax, [py_dx]
    imul cl
    idiv bl
    cbw
    mov [py_dx], ax
    mov ax, [py_dy]
    imul cl
    idiv bl
    cbw
    mov [py_dy], ax
    pop ax
.depth:
    mov di, ax
    call py_root
    mov al, [si+4]
    cbw
    sub ax, dx
    cmp ax, [py_z]
    jge .miss
    mov [py_z], ax
    mov [py_nz2], di
    mov [py_nz], dx                  ; positive toward the viewer
    mov [py_obj], si
    mov ax, [py_dx]
    mov [py_nx], ax
    mov ax, [py_dy]
    mov [py_ny], ax
    xor ax, ax
    mov al, [si+2]
    mov [py_r], ax
.miss:
    ret

; Palette ramps approximate one key light and a little blue fill.
; Scale the dot product with (-1,-1,-1) to eight brightness steps.
py_light:
    mov ax, [py_nz]
    sub ax, [py_nx]
    sub ax, [py_ny]
    add ax, [py_r]
    jns .positive
    xor ax, ax
.positive:
    mov bx, ax
    shl ax, 1
    add ax, bx
    div byte [py_r]
    cmp al, 7
    jbe .level
    mov al, 7
.level:
    mov bl, [si+3]
    cmp bl, 6
    jne .shade
    ; Cloud bands on the planet follow a tilted latitude.
    mov cx, [py_nx]
    sar cx, 1
    sar cx, 1
    add cx, [py_ny]
    mov dx, [py_nz]
    shr dx, 1
    shr dx, 1
    sub cx, dx
    and cx, 31
    cmp cx, 9
    jb .rust
    cmp cx, 14
    jb .ivory
    cmp cx, 22
    jae .shade
    mov bl, 2
    jmp short .shade
.rust:
    mov bl, 1
    jmp short .shade
.ivory:
    mov bl, 7
.shade:
    cmp byte [pr_mono], 0
    je .color
    mov bl, 9
.color:
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    xor ah, ah
    add bx, ax
    mov al, [py_ramps+bx]
    ret

py_ramps:
    db  0, 8, 1, 9, 3,11, 7,15
    db  5, 4, 4, 4, 4,12,12,12
    db  4, 4, 6, 6, 6,12,14,14
    db  1, 1, 1, 9, 9, 9,11,11
    db  1, 1, 3, 3, 3,10,11,11
    db  5, 5, 5, 5,13,13,12,12
    db  4, 4, 4, 6, 6,12,12,14
    db  1, 8, 8, 8, 7, 7, 7,15
    db  1, 1, 5, 9,13,13,13, 7
    db  0, 0, 0, 8, 8, 8, 8,15

; Ray/disk hit for a tilted ring. Disk plane z = -3(y + x/4) in
; planet coordinates. A near ring hides the planet while a far ring
; disappears behind it. Test the annuli using squared distances.
py_ring_plane:
    mov al, [py_x]
    sub al, 128
    cbw
    mov bx, ax
    imul al
    mov cx, ax
    mov al, [py_y]
    sub al, 72
    cbw
    mov dx, ax
    imul al
    add cx, ax
    sar bx, 1
    sar bx, 1
    add bx, dx
    mov ax, bx
    shl bx, 1
    add ax, bx
    neg ax
    cmp ax, [py_z]
    jge .no
    cmp ax, 109
    jg .no
    cmp ax, -109
    jl .no
    imul al
    add cx, ax
    cmp cx, 67*67
    jb .no
    mov al, CBROWN
    cmp cx, 71*71
    jb .yes
    mov al, CYELLOW
    cmp cx, 79*79
    jb .yes
    mov al, CWHITE
    cmp cx, 82*82
    jb .yes
    cmp cx, 86*86
    jb .no
    mov al, CLGRAY
    cmp cx, 93*93
    jb .yes
    mov al, CLRED
    cmp cx, 96*96
    jb .yes
    cmp cx, 104*104
    jb .no
    mov al, CLCYAN
    cmp cx, 108*108
    jb .yes
.no:
    clc
    ret
.yes:
    stc
    ret

; Carve spherical craters out of each moon. If the primary surface
; falls between the two roots of a cavity, use its far wall, whose
; inward normal points back to the cavity centre.
py_crater:
    mov di, py_craters
    cmp byte [si+3], 7
    je .loop
    cmp byte [si+3], 1
    jne .end
    mov di, py_pits
.loop:
    mov al, [py_nx]
    sub al, [di]
    cbw
    mov [py_dx], ax
    imul al
    mov cx, ax
    mov al, [py_ny]
    sub al, [di+1]
    cbw
    mov [py_dy], ax
    imul al
    add cx, ax
    mov al, [di+3]
    mul al
    sub ax, cx
    jc .next
    mov bx, ax
    mov al, [py_nz]
    sub al, [di+2]
    imul al
    cmp ax, bx
    ja .next
    mov ax, bx
    mov [py_nz2], ax
    call py_root
    mov [py_nz], ax
    mov ax, [py_dx]
    neg ax
    mov [py_nx], ax
    mov ax, [py_dy]
    neg ax
    mov [py_ny], ax
    xor ax, ax
    mov al, [di+3]
    mov [py_r], ax
    ret
.next:
    add di, 4
    cmp byte [di+3], 0
    jne .loop
.end:
    ret

py_craters:
    db -28,-21,49,14, 11,-37,45,9, 14,-14,57,6,  -4,12,59,11
    db -40, 10,44, 6,-22, 32,46,7,-18, 23,53,3,  27,10,52,14
    db   0,  0, 0, 0
py_pits:
    db -13,-16,35,11, 6,-23,33,5,  10,4,39,10, -19,10,34,6
    db   0,  0, 0, 0

; Reflected direction R = D - 2(D.N)N, D=(0,0,1), in Q6.
py_mirror:
    mov ax, [py_nz]
    mov cl, 7
    shl ax, cl
    div byte [py_r]
    xor ah, ah
    mov bx, ax
    imul word [py_nx]
    idiv word [py_r]
    mov [py_rx], ax
    mov ax, bx
    imul word [py_ny]
    idiv word [py_r]
    mov [py_ry], ax
    mov ax, bx
    imul word [py_nz]
    idiv word [py_r]
    neg ax
    add ax, 64
    mov [py_rz], ax
    cmp byte [pr_item], 5
    jne .balls
    ; An auroral curtain surrounds the columns. Azimuth selects
    ; the colour at the horizon seen in their polished sides.
    mov bx, [py_ry]
    cmp bx, -8
    jl .sky
    cmp bx, 8
    jg .plane
    mov bx, [py_rx]
    add bx, 64
    shr bx, 1
    shr bx, 1
    shr bx, 1
    and bx, 15
    mov al, [py_prism+bx]
    ret
.balls:
    cmp byte [pr_item], 0
    jne .plane
    call py_neighbor
    jnc .plane
    ret
.plane:
    ; Ground plane 4Y + Z = 448. Very shallow rays escape to the sky.
    mov bx, [py_ry]
    shl bx, 1
    shl bx, 1
    add bx, ax
    cmp bx, 32
    jl .sky
    mov ax, [py_y]
    sub ax, 112
    shl ax, 1
    shl ax, 1
    add ax, [py_z]
    neg ax
    mov cx, ax
    imul word [py_rz]
    idiv bx
    add ax, [py_z]
    cmp ax, 192
    jg .sky
    mov di, ax
    mov ax, cx
    imul word [py_rx]
    idiv bx
    add ax, [py_x]
    mov si, ax
    call py_tiles
    test al, al
    jnz .done
    mov al, CBLUE
.done:
    ret
.sky:
    mov si, [py_rx]
    shl si, 1
    add si, 128
    mov di, [py_ry]
    add di, 64
    call py_sky
    cmp byte [pr_item], 0
    je .done
    test al, al
    jnz .done
    mov al, CMAGENTA
    cmp byte [pr_item], 2
    je .done
    mov al, CCYAN
    ret

; Test the two side balls against a reflected ray. With Q6 unit R and
; V from the hit to a ball centre, t = V.R locates closest approach.
; Discard a negative t or a perpendicular miss |V|²-t² > radius².
py_neighbor:
    mov si, py_valley+6
.ball:
    xor ax, ax
    mov al, [si]
    sub ax, [py_x]
    mov bx, ax
    imul ax
    mov di, ax
    mov ax, bx
    imul word [py_rx]
    mov cx, ax
    mov al, [si+1]
    sub al, [py_y]
    cbw
    mov bx, ax
    imul ax
    add di, ax
    mov ax, bx
    imul word [py_ry]
    add cx, ax
    mov al, [si+4]
    cbw
    sub ax, [py_z]
    mov bx, ax
    imul ax
    add di, ax
    mov ax, bx
    imul word [py_rz]
    add ax, cx
    js .next
    shl ax, 1
    shl ax, 1
    mov al, ah
    mul al
    sub di, ax
    mov al, [si+2]
    mul al
    cmp di, ax
    jg .next
    mov al, CRED
    cmp byte [si+3], 1
    je .shade
    mov al, CBROWN
.shade:
    cmp word [py_ry], 12
    jg .hit
    add al, 8
.hit:
    stc
    ret
.next:
    add si, 6
    cmp byte [si], 0
    jne .ball
    mov ax, [py_rz]
    clc
    ret

; Orthographic eye rays meet the same tiled plane as the reflections.
; The far edge at Z = 192 leaves the upper part of the view for sky.
py_world:
    mov si, [py_x]
    mov di, [py_y]
    cmp byte [pr_item], 1
    je py_space
    cmp byte [pr_item], 4
    je py_space
    cmp byte [pr_item], 3
    je py_ripple
    cmp di, 64
    jb py_sky
    sub di, 112
    neg di
    shl di, 1
    shl di, 1
    cmp byte [pr_item], 0
    jne py_tiles
    call py_shadow
    jnc py_tiles
    mov al, CBLACK
    ret

; A horizontal ripple displaces only the outgoing ray. Reflected
; balls are traced by the same intersection loop as the originals.
py_ripple:
    cmp di, 64
    jb py_pond
    mov bx, di
    mov cl, 5
    shl bx, cl
    and bx, 255
    mov al, [pr_sin+bx]
    sar al, cl
    cbw
    push word [py_x]
    add [py_x], ax
    mov bp, py_secondary
    call py_closest
    pop word [py_x]
    mov di, [py_y]
    cmp word [py_z], 32767
    je py_pond
    mov si, [py_obj]
    call py_light
    and al, 7
    ret

py_pond:
    mov al, CBLACK
    cmp di, 64
    jb .end
    mov al, CBLUE
    test di, 6
    jnz .end
    mov al, CCYAN
.end:
    ret

; Cast a ray toward (-1,-1,-1). A ball blocks the light if the
; closest point on this ray lies inside it. In units of 3 times
; squared distance this is (dx-dy)²+(dy-dz)²+(dz-dx)² < 3r².
py_shadow:
    mov bx, [py_scene]
.next:
    mov al, [bx+4]
    cbw
    mov dx, di
    sub dx, ax
    cmp dx, -32
    jl .miss
    cmp dx, 120
    jg .miss
    mov ax, [py_y]
    sub al, [bx+1]
    sbb ah, ah
    mov cx, ax
    sub ax, dx
    cmp ax, -70
    jl .miss
    cmp ax, 70
    jg .miss
    imul al
    push ax
    xor ax, ax
    mov al, [bx]
    neg ax
    add ax, si
    push ax
    add ax, dx
    add ax, cx
    pop ax
    js .pop
    sub cx, ax
    sub ax, dx
    cmp ax, -70
    jl .pop
    cmp ax, 70
    jg .pop
    imul al
    pop dx
    add dx, ax
    mov ax, cx
    imul al
    add dx, ax
    mov al, [bx+2]
    mul al
    mov cx, ax
    shl ax, 1
    add ax, cx
    cmp dx, ax
    jb .hit
    jmp short .miss
.pop:
    pop ax
.miss:
    add bx, 6
    cmp byte [bx], 0
    jne .next
    clc
.hit:
    ret

; Turns the tile axes by 45 degrees in world space. Alternating tile
; parity or bright grout against a dark field, according to the study.
py_tiles:
    mov bx, si
    add bx, di
    sub si, di
    mov dl, [pr_item]
    cmp dl, 2
    je .grid
    cmp dl, 5
    je .grid
    xor bx, si
    mov al, CWHITE
    test bl, 64
    jnz .white
    mov al, CBLUE
    cmp byte [pr_mono], 0
    je .white
    mov al, CBLACK
.white:
    ret
.grid:
    xor al, al
    and bl, 63
    cmp bl, 7
    jb .wire
    and si, 63
    cmp si, 7
    jae .end
.wire:
    mov al, CLCYAN
    cmp dl, 5
    je .end
    mov al, CLMAGENTA
.end:
    ret

; Sky shaders are also seen in the mirrors. SI and DI are the image
; coordinates of the far field for this direction.
py_space:
    mov ax, di
    mov ah, al
    xor al, al
    add ax, si
    mov bx, 40503
    mul bx
    add ax, dx
    rol ah, 1
    xor al, ah
    xor al, dl
    cmp al, 2
    jb .star
    xor al, al
    ret
.star:
    mov al, CWHITE
    ret

py_sky:
    cmp byte [pr_item], 5
    je .aurora
    cmp byte [pr_item], 2
    je .sun
    mov al, CBLACK
    cmp byte [pr_mono], 0
    jne .ridge
    mov al, CBLUE
    cmp di, 18
    jb py_space
    cmp di, 32
    jb .ridge
    mov al, CLBLUE
    cmp di, 43
    jb .ridge
    mov al, CLCYAN
.ridge:
    ; Layered ridgelines from overlapping triangular waves.
    mov bx, si
    and bx, 63
    sub bx, 32
    jns .left
    neg bx
.left:
    mov cx, si
    and cx, 31
    sub cx, 16
    jns .right
    neg cx
.right:
    shr cx, 1
    add bx, cx
    shr bx, 1
    add bx, 35
    cmp di, bx
    jb .end
    mov al, CCYAN
    add bx, 8
    cmp di, bx
    jb .end
    mov al, CBLACK
.end:
    ret
.aurora:
    mov bx, si
    and bx, 255
    mov al, [pr_sin+bx]
    cbw
    shl bx, 1
    shl bx, 1
    and bx, 255
    mov dx, ax
    mov al, [pr_sin+bx]
    cbw
    sar ax, 1
    add ax, dx
    mov cl, 3
    sar ax, cl
    add ax, di
    sub ax, 21
    cmp ax, 20
    jae py_space
    mov bx, ax
    mov al, [py_curtain+bx]
    ret
.sun:
    mov ax, si
    sub ax, 128
    imul al
    mov bx, ax
    mov ax, di
    sub ax, 57
    imul al
    add ax, bx
    cmp ax, 32*32
    ja .dusk
    mov al, CYELLOW
    cmp di, 38
    jb .end
    mov al, CLRED
    cmp di, 48
    jb .stripe
    mov al, CLMAGENTA
.stripe:
    test di, 6
    jne .end
.dusk:
    mov al, CBLUE
    cmp di, 22
    jb py_space
    cmp di, 44
    jb .end
    mov al, CBLACK
    ret

py_prism:
    db 1,9,11,15,11,3,1,9,3,1,10,11,15,9,3,1
py_curtain:
    db 1,1,1,1,9,9,3,3,3,3,11,11,11,11,10,10,15,10,3,1

py_pitch: dw 0
py_x:     dw 0
py_y:     dw 0
py_start: dw 0
py_end:   db 0
py_obj:   dw 0
py_scene: dw 0
py_z:     dw 0
py_nx:    dw 0
py_ny:    dw 0
py_nz:    dw 0
py_dx:    dw 0
py_dy:    dw 0
py_r:     dw 0
py_rx:    dw 0
py_ry:    dw 0
py_rz:    dw 0
py_nz2:   dw 0
py_primary:   times 8*10+2 db 0
py_secondary: times 8*10+2 db 0
