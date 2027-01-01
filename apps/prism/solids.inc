; Prism, SPEC 152.2. Six studies in rotation. Camera looks along -Z, Y
; increases down the screen. As in Wireframe (78), products stay at full
; precision until the two terms are summed. Here we also keep the depth.
ps_names:
    db 'Aurora Jewel  '
    db 'Mosaic Cube   '
    db 'Gyroscope     '
    db 'Double Helix  '
    db 'Hypercube     '
    db 'Torus Knot    '

pr_solids:
    mov al, [pr_phase]              ; yaw and pitch run at different rates
    add al, 19
    mov ah, [pr_tick]
    add ah, 15
    call ps_angles
    mov al, [pr_item]
    or al, al
    jz ps_jewel
    cmp al, 1
    je ps_cube
    cmp al, 2
    je ps_gyro
    cmp al, 3
    je ps_helix
    cmp al, 4
    je ps_hyper
    jmp ps_knot

; AL = yaw, AH = pitch. Increments wrap in a byte.
ps_angles:
    xor bx, bx
    mov bl, al
    mov al, [pr_sin + bx]
    mov [ps_sa], al
    add bl, 64
    mov al, [pr_sin + bx]
    mov [ps_ca], al
    mov bl, ah
    mov al, [pr_sin + bx]
    mov [ps_sb], al
    add bl, 64
    mov al, [pr_sin + bx]
    mov [ps_cb], al
    ret

; SI -> CX triples of signed bytes. All models fit in a sphere of radius
; 66. The sum of two products thus fits in 16 bits even before doubling.
ps_project:
    xor di, di
.next:
    mov bx, [si]
    mov dl, [si + 2]
    call ps_rotate
    add si, 3
    loop .next
    ret

; BL,BH,DL -> vertex DI, advance DI. Keeps CX and SI. Rounding each
; component before taking the high byte keeps opposing pairs centred.
ps_rotate:
    mov al, bl
    imul byte [ps_ca]
    mov bp, ax
    mov al, dl
    imul byte [ps_sa]
    sub bp, ax
    lea ax, [bp + 64]
    add ax, ax
    add ah, 128
    mov [ps_x + di], ah
    mov al, bl
    imul byte [ps_sa]
    mov bp, ax
    mov al, dl
    imul byte [ps_ca]
    add ax, bp
    add ax, 64
    add ax, ax
    mov dl, ah                      ; depth after yaw
    mov al, bh
    imul byte [ps_cb]
    mov bp, ax
    mov al, dl
    imul byte [ps_sb]
    sub bp, ax
    lea ax, [bp + 64]
    add ax, ax
    add ah, 72
    mov [ps_y + di], ah
    mov al, bh
    imul byte [ps_sb]
    mov bp, ax
    mov al, dl
    imul byte [ps_cb]
    add ax, bp
    add ax, 64
    add ax, ax
    mov [ps_z + di], ah
    inc di
    ret

; Load the endpoints of the link DI..BP. The BP pointer requires DS.
ps_link:
    xor ax, ax
    xor bx, bx
    xor cx, cx
    xor dx, dx
    mov al, [ps_x + di]
    mov bl, [ps_y + di]
    mov cl, [ds:ps_x + bp]
    mov dl, [ds:ps_y + bp]
    call pr_line
    ret

; SI -> three outward-wound vertex indices. A front-facing triangle
; has positive signed area. Every edge (including the cube face
; diagonal) projects to <110 px, so both differences fit signed bytes.
ps_facing:
    xor bx, bx
    mov bl, [si]
    mov cl, [ps_x + bx]
    mov ch, [ps_y + bx]
    mov bl, [si + 1]
    mov dl, [ps_x + bx]
    mov dh, [ps_y + bx]
    sub dl, cl
    sub dh, ch
    mov bl, [si + 2]
    mov al, [ps_x + bx]
    sub al, cl
    imul dh
    mov di, ax
    mov al, [ps_y + bx]
    sub al, ch
    imul dl
    sub ax, di
    ret

; Projected pairs are packed as Y:X. Sorting them gives the end
; points of the two monotone edge chains of a parallelogram. A
; triangle has the same chains with one zero-length bottom edge.
ps_fill:
    xor bx, bx
    mov bl, [si]
    mov al, [ps_x + bx]
    mov ah, [ps_y + bx]
    mov bl, [si + 1]
    mov cl, [ps_x + bx]
    mov ch, [ps_y + bx]
    mov bl, [si + 2]
    mov dl, [ps_x + bx]
    mov dh, [ps_y + bx]
    cmp byte [pr_item], 0
    jne .quad
    cmp byte [pr_mono], 0
    je .tri
    call ps_bevel
.tri:
    mov bx, 0xffff
    jmp short .sort
.quad:
    mov bl, [si + 3]
    mov di, bx
    mov bh, [ps_y + di]
    mov bl, [ps_x + di]
.sort:
    cmp ax, cx
    jbe .ab
    xchg ax, cx
.ab:
    cmp dx, bx
    jbe .cd
    xchg dx, bx
.cd:
    cmp ax, dx
    jbe .ac
    xchg ax, dx
.ac:
    cmp cx, bx
    jbe .bd
    xchg cx, bx
.bd:
    cmp cx, dx
    jbe .bc
    xchg cx, dx
.bc:
    cmp bx, 0xffff
    jne .walk
    mov bx, dx
.walk:
    push si
    mov [ps_top], ax
    mov [ps_mid], cx
    mov [ps_far], dx
    mov [ps_bot], bx
    mov cx, dx
    call ps_slope
    mov di, ax
    mov ax, [ps_top]
    mov cx, [ps_mid]
    call ps_slope
    mov bp, ax
    mov dh, [ps_top]
    mov dl, 128
    mov si, dx
    xor bx, bx
    mov bl, [ps_top + 1]
    mov al, [ps_mid + 1]
    mov [ps_stop], al
    call ps_rows                    ; top-mid and top-far
    push bx
    push dx
    mov ax, [ps_mid]
    mov cx, [ps_bot]
    call ps_slope
    mov bp, ax
    pop dx
    pop bx
    mov ah, [ps_mid]
    mov al, 128
    mov si, ax
    mov al, [ps_far + 1]
    mov [ps_stop], al
    call ps_rows                    ; mid-bottom and top-far
    push bx
    mov ax, [ps_far]
    mov cx, [ps_bot]
    call ps_slope
    mov di, ax
    pop bx
    mov dh, [ps_far]
    mov dl, 128
    mov al, [ps_bot + 1]
    inc al
    mov [ps_stop], al
    call ps_rows                    ; mid-bottom and far-bottom
    pop si
    ret

; Leave a black joint between equally dithered facets. Move each
; vertex 3/32 of the distance toward the centroid, in both axes.
ps_bevel:
    mov [ps_top], ax
    mov [ps_mid], cx
    mov [ps_far], dx
    mov di, ps_top
    mov ch, 2
.axis:
    xor ax, ax
    xor bx, bx
    mov bl, [di]
    add ax, bx
    mov bl, [di + 2]
    add ax, bx
    mov bl, [di + 4]
    add ax, bx
    add ax, 16
    mov dx, ax
    mov cl, 5
    mov bp, 3
.coord:
    mov bl, [di]
    mov ax, dx
    sub ax, bx
    sub ax, bx
    sub ax, bx
    sar ax, cl
    add [di], al
    add di, 2
    dec bp
    jnz .coord
    sub di, 5
    dec ch
    jnz .axis
    mov ax, [ps_top]
    mov cx, [ps_mid]
    mov dx, [ps_far]
    ret

; AX,CX packed endpoints, in order. Signed Q8 step in AX. Even a
; diagonal of the cube is shorter than 110 px. No division on a flat.
ps_slope:
    sub ch, ah
    mov bl, ch
    xor bh, bh
    sub al, cl
    neg al
    mov ah, al
    xor al, al
    cwd
    or bx, bx
    jz .flat
    idiv bx
    ret
.flat:
    xor ax, ax
    ret

ps_rows:
    cmp bl, [ps_stop]
    jae .done
    mov ax, si
    mov al, ah
    xor ah, ah
    mov cl, dh
    xor ch, ch
    cmp ax, cx
    jbe .span
    xchg ax, cx
.span:
    call pr_span
    add dx, di
    add si, bp
    inc bx
    jmp short ps_rows
.done:
    ret

; The icosahedron's face centre is parallel to its normal. Light from
; the upper left: use the centre's dot product against (-1,-1,1).
ps_jewel:
    call ps_stars
    mov si, ps_gem
    mov cx, 12
    call ps_project
    mov si, ps_facets
.next:
    call ps_facing
    jle .skip
    mov di, si
    mov cx, 3
    mov dx, 3 * (128 + 72) + 288
.light:
    mov bl, [di]
    xor ah, ah
    mov al, [ps_x + bx]
    sub dx, ax
    mov al, [ps_y + bx]
    sub dx, ax
    mov al, [ps_z + bx]
    cbw
    add dx, ax
    inc di
    loop .light
    mov cl, 5
    shr dx, cl
    mov bx, dx
    mov al, [ps_spectrum + bx]
    cmp byte [pr_mono], 0
    je .fill
    mov al, [ps_grey + bx]
.fill:
    mov [pr_ink], al
    call ps_fill
.skip:
    add si, 3
    cmp si, ps_facets_end
    jb .next
    ret

; A sparse backdrop for the crystal. Spikes stay outside its envelope.
ps_stars:
    mov si, ps_sky
    mov byte [pr_ink], CLCYAN
    xor ax, ax
    xor bx, bx
.next:
    mov al, [si]
    mov bl, [si + 1]
    call pr_dot
    add si, 2
    cmp si, ps_sky_end
    jb .next
    mov byte [pr_ink], CWHITE
    mov si, ps_flares
.flare:
    mov al, [si]
    mov bl, [si + 1]
    mov cx, ax
    mov dx, bx
    sub ax, 2
    add cx, 2
    call pr_line
    add ax, 2
    mov cx, ax
    sub bx, 3
    add dx, 3
    call pr_line
    add si, 2
    cmp si, ps_flares_end
    jb .flare
    ret

; The golden rectangle 34:55 in three orthogonal planes.
ps_gem:
    db   0,-34,-55,   0,-34, 55,   0, 34,-55,   0, 34, 55
    db -34,-55,  0, -34, 55,  0,  34,-55,  0,  34, 55,  0
    db -55,  0,-34, -55,  0, 34,  55,  0,-34,  55,  0, 34
ps_facets:
    db  0,  8,  2,   0,  2, 10,   0,  6,  4,   0,  4,  8,   0, 10,  6
    db  1,  3,  9,   1, 11,  3,   1,  4,  6,   1,  9,  4,   1,  6, 11
    db  2,  5,  7,   2,  8,  5,   2,  7, 10,   3,  7,  5,   3,  5,  9
    db  3, 11,  7,   4,  9,  8,   5,  8,  9,   6, 10, 11,   7, 11, 10
ps_facets_end:
; Face centres have length < 54. The biased sum is in 0..575.
ps_spectrum: db 1,1,1,1,1,1,5,5,13,12,13,9,1,3,11,10,14,15
ps_grey:     db 1,1,1,1,1,1,1,1,1,1,1,1,15,15,15,15,15,15
ps_sky:
    db  8, 53, 16,  6, 21,122, 31, 61, 32, 80, 51,131, 52, 12, 58, 38
    db 52, 92, 73,123, 92,  7,157,137,186, 19,205, 76,198, 92,209,128
    db 227,56,233,102,249, 88,246, 13,242,136,220,  7, 6, 95,109,141
ps_sky_end:
ps_flares: db 27,29, 47,108, 212,31, 226,119
ps_flares_end:

; A coloured cube. Opposing faces share a hue family. Each visible quad
; costs one span per row, then black seams divide it into nine tiles.
ps_cube:
    mov si, ps_box
    mov cx, 8
    call ps_project
    mov si, ps_faces
.next:
    call ps_facing
    jle .skip
    mov al, [si + 5]
    cmp byte [pr_mono], 0
    je .colour
    mov al, [si + 6]
.colour:
    mov [pr_ink], al
    call ps_fill
    mov byte [pr_ink], CBLACK
    ; The four seams and two edges start at successive points along
    ; adjacent edges. Rotate the index to divide the other pair.
    call ps_seams
    inc si
    call ps_seams
    dec si
.skip:
    add si, 7
    cmp si, ps_face_end
    jb .next
    ret

; Join points at 1/3 and 2/3 on opposite edges. Projection is linear,
; so both lines have exactly the same direction as the end edge.
ps_seams:
    xor ax, ax
    mov al, [si]
    mov di, ax
    mov al, [si + 1]
    mov bp, ax
    call ps_link
    xor bx, bx
    mov bl, [si + 3]
    call ps_thirds
    push word [ps_x2]
    push word [ps_y2]
    push ax
    push bx
    mov di, bp
    xor bx, bx
    mov bl, [si + 2]
    call ps_thirds
    mov cx, ax
    mov dx, bx
    pop bx
    pop ax
    call pr_line
    pop bx
    pop ax
    mov cx, [ps_x2]
    mov dx, [ps_y2]
    call pr_line
    ret

; Compute both interior points on DI->BX. (2*a+b+1)/3 rounds to
; nearest. (a+b)-that gives its symmetric partner.
ps_thirds:
    mov ch, 3
    xor ax, ax
    mov al, [ps_x + bx]
    add al, [ps_x + di]
    adc ah, 0
    mov dx, ax
    add al, [ps_x + di]
    adc ah, 0
    inc ax
    div ch
    xor ah, ah
    sub dx, ax
    mov [ps_x2], dx
    push ax
    xor ax, ax
    mov al, [ps_y + bx]
    add al, [ps_y + di]
    adc ah, 0
    mov dx, ax
    add al, [ps_y + di]
    adc ah, 0
    inc ax
    div ch
    xor ah, ah
    sub dx, ax
    mov [ps_y2], dx
    mov bx, ax
    pop ax
    ret

ps_box:
    db -37,-37,-37,  37,-37,-37, -37, 37,-37,  37, 37,-37
    db -37,-37, 37,  37,-37, 37, -37, 37, 37,  37, 37, 37
ps_faces:
    db 4,5,7,6,4, 11,15
    db 0,2,3,1,0,  9,15
    db 1,3,7,5,1, 13, 1
    db 0,4,6,2,0, 12, 1
    db 2,6,7,3,2, 14,15
    db 0,1,5,4,0, 10,15
ps_face_end:

ps_sa:      db 0
ps_ca:      db 0
ps_sb:      db 0
ps_cb:      db 0
ps_top:     dw 0
ps_mid:     dw 0
ps_far:     dw 0
ps_bot:     dw 0
ps_stop:    db 0
ps_x2:      dw 0
ps_y2:      dw 0
ps_x:       times 65 db 0
ps_y:       times 65 db 0
ps_z:       times 65 db 0

; Three gimbals in perpendicular planes, drawn in two depth passes
; around a shaded hub. Duplicate the first point to close each ring.
ps_gyro:
    cmp byte [ps_model], 2
    je .project
    mov di, ps_vertices
    xor si, si
.ring:
    mov al, [ps_radius + si]
    mov [ps_r], al
    mov cx, 17
    mov byte [ps_t], 0
.vertex:
    xor bx, bx
    mov bl, [ps_t]
    mov al, [pr_sin + bx]
    imul byte [ps_r]
    add ax, ax
    mov dh, ah
    add bl, 64
    mov al, [pr_sin + bx]
    imul byte [ps_r]
    add ax, ax
    mov bl, ah
    mov bh, dh
    xor dl, dl
    or si, si
    jz .store
    xchg dl, bh
    cmp si, 1
    je .store
    xchg bl, bh
.store:
    mov [di], bx
    mov [di + 2], dl
    add di, 3
    add byte [ps_t], 16
    loop .vertex
    inc si
    cmp si, 3
    jb .ring
    mov byte [ps_model], 2
.project:
    mov si, ps_vertices
    mov cx, 51
    call ps_project
    mov byte [ps_near], 0
    call ps_hoops
    ; The hub's scanlines are half-widths of a disc. Two extra
    ; highlights on its upper left give the spindle a convex surface.
    mov si, ps_hub
    mov bx, 59
.hub:
    xor ax, ax
    mov al, [si]
    mov cx, 128
    add cx, ax
    neg ax
    add ax, 128
    mov dl, [si + 1]
    mov [pr_ink], dl
    call pr_span
    add si, 2
    inc bx
    cmp bx, 86
    jb .hub
    mov byte [pr_ink], CWHITE
    mov ax, 122
    mov bx, 65
    mov cx, 126
    call pr_span
    inc bx
    dec ax
    call pr_span
    mov byte [ps_near], 1
ps_hoops:
    mov si, ps_rim
    xor di, di
.ring:
    mov byte [ps_n], 16
.segment:
    cmp byte [ps_z + di], 0
    mov al, 0
    jl .back
    inc al
.back:
    cmp al, [ps_near]
    jne .skip
    mov al, [si]
    cmp byte [ps_near], 0
    je .colour
    mov al, [si + 1]
.colour:
    mov [pr_ink], al
    lea bp, [di + 1]
    call ps_link
    test byte [ps_n], 3
    jnz .skip
    ; Four registration marks at the quadrant bearings.
    mov byte [pr_ink], CWHITE
    mov cx, ax
    dec ax
    inc cx
    call pr_span
    inc bx
    call pr_span
    sub bx, 2
    call pr_span
.skip:
    inc di
    dec byte [ps_n]
    jnz .segment
    inc di
    add si, 2
    cmp di, 51
    jb .ring
    ret

ps_t:       db 0
ps_n:       db 0
ps_near:    db 0
ps_r:       db 0
ps_radius:  db 66,51,36
ps_rim:     db 1,11, 5,13, 6,14
ps_hub:
    db 3,14, 5,14, 7,14, 8,14, 10,14, 10,14, 11,14, 12,14, 12,12
    db 12,12, 13,12, 13,12, 13,12, 13,12, 13,12, 13,12, 13,12
    db 12,12, 12,12, 12,4, 11,4, 10,4, 10,4, 8,4, 7,4, 5,4, 3,4

; A pair of antipodal strands rotates around the horizontal axis.
; Derive the rear point by reflection. Each third pair has a rung.
ps_helix:
    xor si, si
    mov di, 25
    mov al, [pr_phase]
    mov [ps_t], al
    mov dl, 20
.vertex:
    mov [ps_x + si], dl
    mov [ps_x + di], dl
    xor bx, bx
    mov bl, [ps_t]
    mov al, [pr_sin + bx]
    mov dh, 42
    imul dh
    add ax, ax
    add ah, 72
    mov [ps_y + si], ah
    neg ah
    add ah, 144
    mov [ps_y + di], ah
    add bl, 64
    mov al, [pr_sin + bx]
    mov [ps_z + si], al
    neg al
    mov [ps_z + di], al
    inc si
    inc di
    add dl, 9
    add byte [ps_t], 12
    cmp si, 25
    jb .vertex
    xor di, di
.rung:
    lea bp, [di + 25]
    mov byte [pr_ink], CCYAN
    call ps_link
    add di, 3
    cmp di, 25
    jb .rung
    mov si, ps_strands
    xor di, di
.rail:
    mov byte [ps_n], 24
.segment:
    lea bp, [di + 1]
    mov al, [si]
    cmp byte [ps_z + di], 0
    jl .back
    mov al, [si + 1]
.back:
    mov [pr_ink], al
    call ps_link
    ; Bright front bead and a dimmer back bead at the same pitch.
    test byte [ps_n], 3
    jnz .skip
    sub ax, 2
    mov cx, ax
    add cx, 4
    call pr_span
    inc ax
    dec cx
    inc bx
    call pr_span
    sub bx, 2
    call pr_span
.skip:
    inc di
    dec byte [ps_n]
    jnz .segment
    inc di
    add si, 2
    cmp di, 50
    jb .rail
    ret
ps_strands: db 9,11, 5,13

; Rotate the tesseract in XW, project from W=96, then rotate the
; resulting solid in 3D. Vertex bits select the signs of X, Y, Z, W.
ps_hyper:
    xor bx, bx
    mov bl, [pr_phase]
    add bl, 4
    mov al, [pr_sin + bx]
    mov [ps_sw], al
    add bl, 64
    mov al, [pr_sin + bx]
    mov [ps_cw], al
    xor di, di
.vertex:
    mov cx, di
    mov bl, 26
    test cl, 1
    jz .x
    neg bl
.x:
    mov bh, 26
    test cl, 8
    jz .w
    neg bh
.w:
    mov al, bl
    imul byte [ps_cw]
    mov dx, ax
    mov al, bh
    imul byte [ps_sw]
    sub dx, ax
    add dx, dx
    mov al, bl
    imul byte [ps_sw]
    mov bp, ax
    mov al, bh
    imul byte [ps_cw]
    add ax, bp
    add ax, ax
    mov ch, 96
    sub ch, ah                      ; 59 <= 96-W <= 133
    ; Use a 16-bit divisor: the upper end exceeds +127.
    mov si, cx
    mov cl, ch
    xor ch, ch
    mov al, dh
    mov ah, 96
    imul ah
    cwd
    idiv cx
    mov bl, al
    mov ax, 96 * 26
    cwd
    idiv cx
    mov dl, al
    mov bh, al
    mov cx, si
    test cl, 2
    jz .y
    neg bh
.y:
    test cl, 4
    jz .z
    neg dl
.z:
    call ps_rotate
    cmp di, 16
    jb .vertex
    ; Each of four dimensions has eight parallel edges. Flipping
    ; one zero bit selects the other endpoint exactly once.
    mov si, 8
.axis:
    xor di, di
.edge:
    test si, di
    jnz .next
    mov al, CLGREEN
    cmp si, 8
    jne .box
    mov al, CLMAGENTA
    jmp short .draw
.box:
    test di, 8
    jz .draw
    mov al, CLCYAN
.draw:
    mov [pr_ink], al
    mov bp, di
    add bp, si
    call ps_link
.next:
    inc di
    cmp di, 16
    jb .edge
    shr si, 1
    jnz .axis
    ret
ps_sw: db 0
ps_cw: db 0

; Trefoil, the (2,3) torus knot. A 64-segment polygon follows the
; parametric curve r=43+20 cos 3t, X=r cos 2t, Y=r sin 2t, Z=25 sin 3t.
; Z bins give overlapping strands a consistent over/under order.
ps_knot:
    cmp byte [ps_model], 5
    je .project
    mov si, ps_vertices
    xor di, di
.vertex:
    mov bx, di
    shl bl, 1
    shl bl, 1
    mov cl, bl                      ; 4*i mod 256: vertex 64 closes on 0
    shl bl, 1
    add bl, cl                      ; 3t
    mov al, [pr_sin + bx]
    mov ch, 25
    imul ch
    add ax, ax
    mov dl, ah
    add bl, 64
    mov al, [pr_sin + bx]
    mov ch, 20
    imul ch
    add ax, ax
    add ah, 43
    mov ch, ah
    mov bl, cl
    shl bl, 1                       ; 2t
    mov al, [pr_sin + bx]
    imul ch
    add ax, ax
    mov dh, ah
    add bl, 64
    mov al, [pr_sin + bx]
    imul ch
    add ax, ax
    mov bl, ah
    mov bh, dh
    mov [si], bx
    mov [si + 2], dl
    add si, 3
    inc di
    cmp di, 65
    jb .vertex
    mov byte [ps_model], 5
.project:
    mov si, ps_vertices
    mov cx, 65
    call ps_project
    xor si, si
    mov byte [ps_slice], -32
.layer:
    xor di, di
.segment:
    mov al, [ps_z + di]
    sub al, [ps_slice]
    add al, 32
    cmp al, 32
    jae .skip
    mov al, [ps_fire + si]
    mov [pr_ink], al
    lea bp, [di + 1]
    call ps_link
    ; A second parallel strand, and pulsing lights in motion along it.
    inc bx
    inc dx
    call pr_line
    mov dx, di
    sub dl, [pr_tick]
    and dl, 7
    jnz .skip
    mov cx, ax
    add cx, 2
    sub ax, 2
    call pr_span
    inc ax
    dec cx
    inc bx
    call pr_span
    mov byte [pr_ink], CWHITE
    sub bx, 2
    call pr_span
.skip:
    inc di
    cmp di, 64
    jb .segment
    add byte [ps_slice], 32
    inc si
    cmp si, 4
    jb .layer
    ret
ps_slice: db 0
ps_fire: db 5,13,12,14

; Ring and knot use one model-space buffer. Their coordinates depend
; only on the equations, so generate them on first use and keep them
; until the other model is selected. No image addresses are cached.
ps_model:    db 0
ps_vertices: times 65 * 3 db 0
