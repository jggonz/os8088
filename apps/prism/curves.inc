; Prism, SPEC.md 152.2. All six constructions are functions of the viewer's
; clock. A restart or a single step needs no private history or saved image.
pc_names:
    db 'Trefoil       ', 'Sunset Drive  ', 'Spirograph    '
    db 'Vortex        ', 'Ripple Field  ', 'Wind Trees    '
%if ($ - pc_names) != 6 * 14
    %error "Prism expects six 14-cell captions"
%endif
pc_studies:
    dw pc_knot, pc_sunset, pc_spiro, pc_vortex, pc_ripple, pc_trees

pr_curves:
    mov bl, [pr_item]
    xor bh, bh
    shl bx, 1
    jmp word [pc_studies + bx]

; AL = angle, AH = radius. CX = r sin(a), DX = r cos(a).
; A signed byte multiply puts the Q7 product one doubling from the high
; byte. Radii stay below 64. Spends AX and BX.
pc_polar:
    mov bl, al
    xor bh, bh
    mov dl, ah
    mov al, ah
    imul byte [pr_sin + bx]
    add ax, ax
    mov al, ah
    cbw
    mov cx, ax
    add bl, 64
    mov al, dl
    imul byte [pr_sin + bx]
    add ax, ax
    mov al, ah
    cbw
    mov dx, ax
    ret

; Two counter-rotating arms. Sample both at the same parameter t. A twist
; in one arm relative to the other rotates the entire projected path.
pc_arms:
    mov al, [pc_t]
    cmp byte [pc_ratio], 2
    je .one
    add al, al
.one:
    add al, [pr_phase]
    mov ah, [pc_r1]
    call pc_polar
    push cx
    push dx
    mov al, [pc_t]
    mul byte [pc_ratio]
    sub al, [pr_phase]
    mov ah, [pc_r2]
    call pc_polar
    pop bx
    pop ax
    add cx, ax
    sub dx, bx
    add cx, 128
    add dx, 72
    ret

pc_path:
    mov byte [pc_t], 0
    call pc_arms
    mov [pc_x], cx
    mov [pc_y], dx
.next:
    mov al, [pc_step]
    add [pc_t], al
    call pc_arms
    xor bx, bx
    mov bl, [pc_t]
    add bl, [pr_phase]
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shr bl, 1
    mov al, [si + bx]
    mov [pr_ink], al
    mov ax, [pc_x]
    mov bx, [pc_y]
    call pr_line
    mov [pc_x], cx
    mov [pc_y], dx

    ; Join the trefoil rails at sixteen equally spaced parameters. Use
    ; the trees' idle queue to keep the corresponding first-rail samples.
    cmp byte [pc_ratio], 2
    jne .advance
    mov al, [pc_t]
    test al, 15
    jnz .advance
    xor ah, ah
    shr ax, 1
    shr ax, 1
    mov di, ax
    cmp si, pc_cold
    jne .join
    mov [pc_nodes + di], cx
    mov [pc_nodes + di + 2], dx
    jmp short .advance
.join:
    mov ax, [pc_nodes + di]
    mov bx, [pc_nodes + di + 2]
    call pr_line
.advance:
    cmp byte [pc_t], 0
    jne .next
    ret

; A trefoil projects as a pair of 1:2 arms. Two neighbouring paths with
; different radii trace the rails of a ribbon around the three crossings.
pc_knot:
    mov word [pc_ratio], 2 | (4 << 8)     ; 1:2, 64 samples
    mov word [pc_r1], 18 | (35 << 8)
    mov si, pc_cold
    call pc_path
    mov word [pc_r1], 22 | (43 << 8)
    mov si, pc_hot
    jmp pc_path

; A nine-lobed hypotrochoid. Moving the pen in and out changes the
; pointed cusps into loops while keeping the outside radius below 67.
pc_spiro:
    mov word [pc_ratio], 7 | (2 << 8)     ; 2:7, 128 samples
    xor bx, bx
    mov bl, [pr_phase]
    mov al, [pr_sin + bx]
    sar al, 1
    sar al, 1
    sar al, 1
    sar al, 1
    add al, 18
    mov [pc_r2], al
    mov ah, 66
    sub ah, al
    mov [pc_r1], ah
    mov si, pc_hot
    call pc_path

    ; Show the linkage as well as its trace. Keep the pen tip at an
    ; even sample so it is on the polygon computed above.
    mov al, [pr_tick]
    add al, al
    mov [pc_t], al
    add al, al
    add al, [pr_phase]
    mov ah, [pc_r1]
    call pc_polar
    add cx, 128
    neg dx
    add dx, 72
    mov ax, 128
    mov bx, 72
    mov byte [pr_ink], CLBLUE
    call pr_line
    push cx
    push dx
    call pc_arms
    pop bx
    pop ax
    mov byte [pr_ink], CLCYAN
    call pr_line
    mov byte [pr_ink], CWHITE
    call pr_dot
    mov ax, cx
    mov bx, dx
    dec ax
    inc cx
    call pr_span
    inc bx
    call pr_span
    ret

pc_cold: db 1, 1, 9, 9, 3, 3, 11, 11, 3, 3, 9, 9, 5, 5, 1, 1
pc_hot:  db 9, 11, 11, 15, 10, 10, 14, 14, 15, 12, 12, 13, 13, 15, 11, 9
pc_t:     db 0
pc_ratio: db 0                 ; paired with step as a word
pc_step:  db 0
pc_r1:    db 0                 ; paired with r2 as a word
pc_r2:    db 0
pc_x:     dw 0
pc_y:     dw 0

; Fixed stars with a travelling glint. All lie in the top 42 rows.
pc_night:
    xor si, si
    xor ax, ax
    xor bx, bx
.next:
    mov al, [pc_stars + si]
    mov bl, [pc_stars + si + 1]
    mov dx, si
    add dl, [pr_tick]
    and dl, 14
    mov byte [pr_ink], CLBLUE
    jnz .star
    mov byte [pr_ink], CWHITE
.star:
    call pr_dot
    add si, 2
    cmp si, pc_stars_end - pc_stars
    jb .next
    ret
pc_stars:
    db 12,26, 25,11, 33,39, 41,19, 57,30, 68,8, 78,36, 88,18
    db 104,8, 163,24, 170,12, 181,34, 192,18, 208,9, 217,39
    db 225,23, 241,7, 249,31
pc_stars_end:

; Half-widths of a radius-32 disk at distances 0..32 from the equator,
; rounded sqrt(32^2 - d^2). The lower half is broken into stripes.
pc_disk: db 32,32,32,32,32,32,31,31,31,31,30,30,30,29,29,28,28
         db 27,26,26,25,24,23,22,21,20,19,17,15,14,11,8,0
pc_sunset:
    call pc_night
    mov bx, 14
.sun:
    mov byte [pr_ink], CYELLOW
    cmp bl, 38
    jb .slice
    mov byte [pr_ink], CLRED
    cmp bl, 54
    jb .gap
    mov byte [pr_ink], CLMAGENTA
.gap:
    mov al, bl
    and al, 7
    cmp al, 3
    jb .skip
.slice:
    mov si, bx
    sub si, 46
    jns .south
    neg si
.south:
    xor cx, cx
    mov cl, [pc_disk + si]
    mov ax, 128
    sub ax, cx
    add cx, 128
    call pr_span
.skip:
    inc bx
    cmp bl, 76
    jb .sun

    ; An asymmetric pair of ridgelines. Each table entry is the summit
    ; between two adjacent facets. The road starts below the last one.
    mov byte [pr_ink], CLMAGENTA
    mov si, pc_peaks
    xor ax, ax
    xor bx, bx
    xor dx, dx
    xor cx, cx
    mov al, [si]
    mov bl, [si+1]
.peak:
    add si, 2
    mov cl, [si]
    mov dl, [si+1]
    call pr_line
    mov ax, cx
    mov bx, dx
    cmp si, pc_peaks_end - 2
    jb .peak
    mov ax, 2
    mov cx, 253
    mov bx, 76
    call pr_span

    ; The vanishing point slides sixteen columns either side of centre.
    xor bx, bx
    mov bl, [pr_phase]
    mov al, [pr_sin + bx]
    sar al, 1
    sar al, 1
    sar al, 1
    cbw
    add ax, 128
    mov [pc_x], ax
    mov bx, 77
    mov dx, 141
    mov byte [pr_ink], CLBLUE
    mov cx, 4
    call pr_line
    mov cx, 252
    call pr_line
    mov byte [pr_ink], CLCYAN
    mov cx, 55
    call pr_line
    mov cx, 201
    call pr_line

    ; Advance four grid lines toward the eye. Distance is quadratic in
    ; time, so the nearest stripe is the fastest and the most widely
    ; separated. Only the grid outside the road and the centre mark
    ; take ink. The rails already mark the boundaries.
    mov si, 4
    mov ax, [pr_tick]
    and ax, 15
    mov di, ax
.stripe:
    mov ax, di
    mul al
    shl ax, 1
    shl ax, 1
    mov al, ah
    xor ah, ah
    mov bp, ax
    add ax, 77
    mov bx, ax
    ; x = vanishing point + (128 - vanishing point) * y / 64
    mov ax, 128
    sub ax, [pc_x]
    imul bp
    shl ax, 1
    shl ax, 1
    mov al, ah
    cbw
    add ax, [pc_x]
    mov dx, ax
    mov cx, bp
    shr cx, 1
    shr cx, 1
    add cx, bp
    add cx, 3
    mov byte [pr_ink], CLBLUE
    sub ax, cx
    xchg ax, cx
    cmp cx, 3
    jb .right
    push ax
    mov ax, 3
    call pr_span
    pop ax
.right:
    add ax, dx
    mov cx, 252
    cmp ax, cx
    ja .mark
    call pr_span
.mark:
    mov byte [pr_ink], CYELLOW
    mov ax, dx
    mov cx, dx
    cmp bp, 24
    jb .thin
    dec ax
    inc cx
.thin:
    call pr_span
    cmp bp, 8
    jb .advance
    inc bx
    call pr_span
    cmp bp, 24
    jb .advance
    inc bx
    call pr_span
    inc bx
    call pr_span
.advance:
    add di, 16
    dec si
    jz .done
    jmp .stripe
.done:
    ret

pc_peaks:
    db 2,56, 17,48, 37,62, 49,55, 71,66, 86,61, 105,73, 113,70
    db 128,75, 146,70, 159,72, 180,60, 191,64, 215,49, 224,53
    db 236,45, 253,54
pc_peaks_end:

; Look through six octagonal gates. The centre of the tunnel describes
; a spiral with the largest excursions at the far end. A constant angle
; offset between successive gates keeps the walls in a corkscrew.
pc_vortex:
    ; Two longitudinal ribs on an XT, four on a 286, all eight on a 386+.
    mov ax, 3
    cmp byte [pr_cpu], CPU_286
    jb .ready
    shr ax, 1
    cmp byte [pr_cpu], CPU_386
    jb .ready
    shr ax, 1
.ready:
    mov [pc_skip], ax
    xor si, si
.gate:
    mov al, [pc_gate_ink + si]
    mov [pr_ink], al
    mov ax, si
    mov cl, 4
    shl al, cl
    mov ah, al
    shr ah, 1
    add ah, [pr_phase]
    mov [pc_t], ah
    add al, [pr_phase]
    mov ah, [pc_drift + si]
    call pc_polar
    add cx, cx
    add cx, 128
    add dx, 72
    mov [pc_x], cx
    mov [pc_y], dx
    mov di, 8
    call pc_vertex
.edge:
    ; Link to this vertex on the preceding gate. As in pc_path,
    ; its position occupies four bytes in the trees' idle queue.
    test di, [pc_skip]
    jnz .rim
    mov bx, di
    shl bx, 1
    shl bx, 1
    test si, si
    jz .first
    mov ax, [pc_nodes + bx]
    push bx
    mov bx, [pc_nodes + bx + 2]
    call pr_line
    pop bx
.first:
    mov [pc_nodes + bx], cx
    mov [pc_nodes + bx + 2], dx
.rim:
    push cx
    push dx
    add byte [pc_t], 32
    call pc_vertex
    pop bx
    pop ax
    call pr_line
    dec di
    jnz .edge
    inc si
    cmp si, 6
    jb .gate
    ret

pc_vertex:
    mov al, [pc_t]
    mov ah, [pc_gate_r + si]
    call pc_polar
    mov ax, cx
    sar ax, 1
    add cx, ax
    add cx, [pc_x]
    add dx, [pc_y]
    ret

pc_skip:     dw 0
pc_gate_r:   db  4, 10, 17, 27, 41, 62
pc_drift:    db 10, 9, 8, 6, 4, 1
pc_gate_ink: db CWHITE, CYELLOW, CLRED, CLMAGENTA, CLBLUE, CLCYAN

; A circular travelling wave on a square lattice viewed from above
; and to one side. Opposite quadrants share the same distances to the
; centre: phase offset = round(30 * sqrt(i*i + j*j)) mod 256, 0..8.
pc_distance:
    db 0,30,60,90,120,150,180,210,240
    db 30,42,67,95,124,153,182,212,242
    db 60,67,85,108,134,162,190,218,247
    db 90,95,108,127,150,175,201,228,0
    db 120,124,134,150,170,192,216,242,12
    db 150,153,162,175,192,212,234,2,27
    db 180,182,190,201,216,234,255,21,44
    db 210,212,218,228,242,2,21,41,63
    db 240,242,247,0,12,27,44,63,83

pc_water: db 1, 9, 9, 3, 11, 11, 10, 15
pc_ripple:
    ; Project a 17 by 17 grid at x = 128 + 7(u-v), y = 24 + 3(u+v).
    ; The wave shifts each sample up to 16 rows above or below this.
    mov word [pc_x], 128
    mov word [pc_y], 24
    mov si, 8
.row:
    mov ax, si
    test ax, ax
    jns .forward
    neg ax
.forward:
    mov bl, 9
    mul bl
    mov bp, ax
    mov di, 8
    mov dx, [pc_x]
    mov [pc_base], dx
    mov dx, [pc_y]
.col:
    mov bx, di
    test bx, bx
    jns .left
    neg bx
.left:
    add bx, bp
    mov bl, [pc_distance + bx]
    sub bl, [pr_phase]
    sub bl, [pr_phase]
    mov al, [pr_sin + bx]
    mov bl, al
    add bl, 128
    mov cl, 5
    shr bl, cl
    mov bl, [pc_water + bx]
    mov [pr_ink], bl
    sar al, 1
    sar al, 1
    sar al, 1
    cbw
    mov bx, dx
    sub bx, ax
    mov ax, [pc_base]
    dec ax
    mov cx, ax
    add cx, 2
    call pr_span
    add word [pc_base], 7
    add dx, 3
    dec di
    cmp di, -8
    jge .col
    sub word [pc_x], 7
    add word [pc_y], 3
    dec si
    cmp si, -8
    jge .row
    ret
pc_base: dw 0

; A wind-bent binary tree, traversed one generation at a time. The
; front of the queue holds the current branch bases (x,y,angle), the
; next pair always grows from a common tip. The terminal twigs need
; no children, so the largest tree consumes just 63 three-byte nodes.
pc_trees:
    call pc_night
    mov byte [pr_ink], CYELLOW
    mov bx, 16
.moon:
    mov ax, bx
    sub ax, 24
    jns .south
    neg ax
.south:
    shl ax, 1
    shl ax, 1
    mov si, ax
    xor cx, cx
    mov cl, [pc_disk + si]
    shr cx, 1
    shr cx, 1
    mov ax, 207
    sub ax, cx
    add cx, 207
    call pr_span
    inc bx
    cmp bl, 32
    jbe .moon
    mov byte [pr_ink], CLCYAN
    mov ax, 6
    mov cx, 249
    mov bx, 134
    call pr_span
    mov al, 44
    mov si, 2
    call pc_tree
    mov al, 212
    mov si, 2
    call pc_tree
    mov al, 128
    xor si, si
pc_tree:
    mov [pc_nodes], al
    mov word [pc_nodes + 1], 133       ; y = 133, heading = 0
    shr al, 1
    add al, [pr_phase]
    mov [pc_t], al
    xor di, di
    mov bp, 1                         ; branches at this depth
.level:
    mov al, [pc_bark + si]
    mov [pr_ink], al
    xor bx, bx
    mov bl, [pc_t]
    mov al, [pr_sin + bx]
    mov cl, 4
    sar al, cl
    mov [pc_wind], al
    sub byte [pc_t], 14               ; twigs bend after the trunk
    mov ax, bp
    add ax, ax
    add ax, bp
    add ax, di
    mov [pc_end], ax
    mov [pc_next], ax
.limb:
    mov al, [pc_nodes + di + 2]
    add al, [pc_wind]
    mov ah, [pc_length + si]
    mov [pc_dir], al
    call pc_polar
    xor ax, ax
    mov al, [pc_nodes + di]
    xor bx, bx
    mov bl, [pc_nodes + di + 1]
    add cx, ax
    neg dx
    add dx, bx
    call pr_line
    test si, si
    jnz .fork
    inc ax
    inc cx
    call pr_line
    dec cx
.fork:
    cmp si, 5
    je .leaf
    mov bx, [pc_next]
    mov [pc_nodes + bx], cl
    mov [pc_nodes + bx + 1], dl
    mov [pc_nodes + bx + 3], cl
    mov [pc_nodes + bx + 4], dl
    mov al, [pc_dir]
    sub al, 25
    mov [pc_nodes + bx + 2], al
    add al, 50
    mov [pc_nodes + bx + 5], al
    add word [pc_next], 6
    jmp short .more
.leaf:
    mov byte [pr_ink], CYELLOW
    mov ax, cx
    mov bx, dx
    dec ax
    inc cx
    call pr_span
    mov byte [pr_ink], CLGREEN
.more:
    add di, 3
    cmp di, [pc_end]
    jb .limb
    shl bp, 1
    inc si
    cmp si, 6
    jae .done
    jmp .level
.done:
    ret

pc_length: db 33, 24, 17, 12, 8, 6
pc_bark:   db CLRED, CLRED, CLMAGENTA, CLCYAN, CLCYAN, CLGREEN
pc_dir:    db 0
pc_wind:   db 0
pc_end:    dw 0
pc_next:   dw 0
pc_nodes:  times 63 * 3 db 0
