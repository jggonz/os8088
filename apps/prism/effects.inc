; Prism, SPEC 152.2. Time is an input to each of these six scenes.
; No particle history to restore on restart or keep alive while paused.
pe_names:
    db 'Star Flight   '
    db 'Bell Fountain '
    db 'Fireworks     '
    db 'Neon Harbor   '
    db 'Orrery        '
    db 'Plasma Globe  '

pr_effects:
    mov word [pe_ox], 128
    mov word [pe_oy], 72
    mov al, [pr_item]
    or al, al
    jz pe_flight
    cmp al, 1
    je pe_fountain
    cmp al, 2
    je pe_fireworks
    cmp al, 3
    je pe_harbor
    cmp al, 4
    je pe_orrery
    jmp pe_plasma

; AL = angle, DL and DH = horizontal and vertical radii (0..127).
; Return the ellipse point in AX,BX relative to the current centre.
; Keeps DX, SI, DI, BP. Round symmetric pairs the same way.
pe_radial:
    mov bl, al
    xor bh, bh
    mov al, [pr_sin + bx]
    imul dh
    add ax, 64
    add ax, ax
    mov al, ah
    cbw
    add ax, [pe_oy]
    mov cx, ax
    add bl, 64
    mov al, [pr_sin + bx]
    imul dl
    add ax, 64
    add ax, ax
    mov al, ah
    cbw
    add ax, [pe_ox]
    mov bx, cx
    ret

pe_join:
    mov cx, [pe_lastx]
    mov dx, [pe_lasty]
    call pr_line
pe_move:
    mov [pe_lastx], ax
    mov [pe_lasty], bx
    ret

; AX,BX centre, SI -> radius followed by half-widths from equator
; outwards, DL/DH light and shade. SI, DI, BP are preserved.
pe_ball:
    push bp
    mov bp, ax
    push di
    xor ax, ax
    mov al, [si]
    sub bx, ax
    mov di, ax
    mov [pr_ink], dl
.upper:
    call pe_chord
    inc bx
    dec di
    jns .upper
    mov byte [pr_ink], dh
    mov di, 1
.lower:
    call pe_chord
    inc bx
    inc di
    mov ax, di
    cmp al, [si]
    jbe .lower
    pop di
    pop bp
    ret

pe_chord:
    push si
    add si, di
    xor cx, cx
    mov cl, [si + 1]
    mov ax, bp
    sub ax, cx
    add cx, bp
    call pr_span
    pop si
    ret

; Stable sky at every restart, with rotating points of light.
pe_stars:
    xor bx, bx
    xor ax, ax
    mov si, pe_sky
    mov cl, [pr_tick]
.star:
    mov al, [si]
    mov bl, [si+1]
    mov byte [pr_ink], CLBLUE
    test cl, 7
    jnz .dim
    mov byte [pr_ink], CWHITE
.dim:
    call pr_dot
    inc cl
    add si, 2
    cmp si, pe_sky_end
    jb .star
    ret

pe_sky:
    db   7,18, 39,37, 55,11, 77,25, 91,49, 98, 6,156,36,176, 7,191,27,201,56
    db 216,41,229,15,248, 9,245,52, 17,59, 26, 3,127,29,132,19,139,62,155,11
    db  34,43, 81,13, 59,56, 12,28,202, 9,229,44,113,31, 13,64,100,24, 73,42
pe_sky_end:
pe_ox: dw 0
pe_oy: dw 0
pe_lastx: dw 0
pe_lasty: dw 0
pe_angle: db 0
pe_radius: db 0
pe_small: db 3, 3,3,2,1
pe_medium: db 5, 5,5,5,4,3,2
pe_large: db 8, 8,8,8,7,7,6,5,4,2
pe_sun: db 13, 13,13,13,13,12,12,12,11,10,9,8,7,5,3

; Radial jump to light speed. The age of each star wraps at 256.
; Radius grows quadratically, so only the nearest stars leave a streak.
pe_flight:
    mov byte [pe_seed], 0
    mov si, 144
.next:
    mov al, [pe_seed]
    mov ah, al
    ror al, 1
    ror al, 1
    ror al, 1
    xor al, ah
    add al, [pr_tick]
    mov [pe_angle], al
    mov al, ah
    add al, [pr_phase]
    mul al
    shr ah, 1
    mov dl, ah
    mov dh, ah
    shr dh, 1
    shr dh, 1
    neg dh
    add dh, dl
    call pe_starpoint
    cmp ax, 256
    jae .advance
    cmp bx, 144                     ; skip a streak once the head leaves
    jae .advance
    mov byte [pr_ink], CLBLUE
    cmp dl, 18
    jb .pin
    mov byte [pr_ink], CLCYAN
    cmp dl, 48
    jb .streak
    mov byte [pr_ink], CWHITE
.streak:
    call pe_move
    mov ax, dx
    mov cl, 3
    shr al, cl
    shr ah, cl
    sub dl, al
    sub dh, ah
    call pe_starpoint
    call pe_join
    jmp short .advance
.pin:
    call pr_dot
.advance:
    add byte [pe_seed], 89
    dec si
    jnz .next
    ret
; Spread the vanishing point projection to the full width. A star
; cut off at the side comes back when its age wraps.
pe_starpoint:
    mov al, [pe_angle]
    call pe_radial
    mov cx, ax
    sub cx, 128
    sar cx, 1
    sar cx, 1
    add ax, cx
    ret
pe_seed: db 0

; Five streams repeated on each side of a brass nozzle. In units of
; 1/128 of a flight, height = peak * (1 - (t-64)^2/4096).
pe_fountain:
    mov si, pe_jets
.jet:
    mov al, [pr_phase]
    add al, [si]
    and al, 127
    mov [pe_age], al
    mov di, 12
    mov al, [si+2]
    mov [pr_ink], al
.drop:
    mov al, [pe_age]
    call pe_drop
    call pe_move
    cmp byte [pe_age], 3
    jb .bead
    mov al, [pe_age]
    sub al, 3
    call pe_drop
.bead:
    mov cx, [pe_lastx]
    mov dx, [pe_lasty]
    call pr_line
    neg ax
    add ax, 256
    neg cx
    add cx, 256
    call pr_line
    add byte [pe_age], 11
    and byte [pe_age], 127
    dec di
    jnz .drop
    add si, 3
    cmp si, pe_jets_end
    jb .jet
    mov bx, 121
    mov byte [pr_ink], CLCYAN
    mov ax, 18
    mov cx, 238
    call pr_span
    mov byte [pr_ink], CBLUE
    mov bx, 122
    mov ax, 22
    mov cx, 234
.basin:
    call pr_span
    add ax, 9
    sub cx, 9
    inc bx
    cmp bx, 130
    jb .basin
    mov byte [pr_ink], CYELLOW
    mov ax, 120
    mov cx, 136
    mov bx, 107
.nozzle:
    call pr_span
    inc ax
    dec cx
    inc bx
    cmp bx, 113
    jb .nozzle
    mov byte [pr_ink], CLRED
.stem:
    call pr_span
    inc bx
    cmp bx, 121
    jb .stem
    mov ax, 87
    mov cx, 169
    mov byte [pr_ink], CCYAN
    mov bx, 130
.foot:
    call pr_span
    sub ax, 3
    add cx, 3
    inc bx
    cmp bx, 136
    jb .foot
    ret

pe_drop:
    mov cl, al
    sub al, 64
    imul al
    add ax, ax
    add ax, ax
    add ax, ax
    mov al, 128
    sub al, ah
    mul byte [si + 1]
    add ax, ax
    mov bx, 118
    sub bl, ah
    mov al, cl
    mul byte [si]
    add ax, ax
    mov al, ah
    xor ah, ah
    add ax, 128
    ret

pe_age: db 0
pe_jets:
    db  21,110,15, 42,98,11, 64,84, 9, 85,64,11,106,41,15
pe_jets_end:

; Three independently phased shells, each with a launch and two
; spark rings. Free fall adds t^2/64 to the centre of each explosion.
pe_fireworks:
    call pe_stars
    mov si, pe_shells
.shell:
    xor ax, ax
    mov al, [si]
    mov [pe_ox], ax
    mov al, [si+1]
    mov [pe_oy], ax
    mov al, [pr_tick]
    add al, [si+2]
    and al, 63
    sub al, 10
    jnc .burst
    add al, 10
    mov ah, 10
    mul ah
    mov bx, 132
    sub bx, ax
    mov dx, bx
    add dx, 10
    mov ax, [pe_ox]
    mov cx, ax
    mov byte [pr_ink], CYELLOW
    call pr_line
    mov byte [pr_ink], CWHITE
    call pr_dot
    jmp short .next
.burst:
    mov [pe_radius], al
    mul al
    mov cl, 6
    shr ax, cl
    add [pe_oy], ax
    mov al, [si+3]
    mov [pr_ink], al
    mov di, 16
    mov al, [si+2]
    and al, 14
    mov [pe_angle], al
    call pe_burst
    shr byte [pe_radius], 1
    mov byte [pr_ink], CYELLOW
    mov di, 8
    mov byte [pe_angle], 9
    call pe_burst
.next:
    add si, 4
    cmp si, pe_shells_end
    jb .shell
    ret

pe_burst:
    mov dl, [pe_radius]
    mov dh, dl
    mov al, [pe_angle]
    call pe_radial
    call pe_move
    mov cl, dl
    shr cl, 1
    shr cl, 1
    mov ch, cl
    shr ch, 1
    add cl, ch
    sub dl, cl
    mov dh, dl
    mov al, [pe_angle]
    call pe_radial
    call pe_join
    mov ah, [pr_ink]
    mov byte [pr_ink], CWHITE
    push ax
    mov ax, cx
    mov bx, dx
    inc cx
    call pr_span
    pop ax
    mov [pr_ink], ah
    add byte [pe_angle], 16
    test byte [pe_angle], 1
    jz .step
    add byte [pe_angle], 16
.step:
    dec di
    jnz pe_burst
    ret

pe_shells:
    db 56,44,37,13, 128,32, 4,11, 198,43,54,10
pe_shells_end:
; A skyline described by its roof line and windows. Each column of
; reflected light gets its own phase; the small sailboat rides the tide.
pe_harbor:
    call pe_stars
    mov ax, 202
    mov bx, 24
    mov si, pe_sun
    mov dx, (CYELLOW << 8) | CWHITE
    call pe_ball
    mov ax, 196
    mov bx, 19
    xor dx, dx
    call pe_ball
    mov byte [pr_ink], CLMAGENTA
    xor ax, ax
    mov bx, 89
    call pe_move
    mov si, pe_roofs
.roof:
    xor ax, ax
    xor bx, bx
    mov al, [si]
    mov bl, [si+1]
    call pe_join
    add si, 2
    cmp si, pe_roofs_end
    jb .roof
    mov ax, 1
    mov bx, 98
    mov cx, 254
    mov byte [pr_ink], CLCYAN
    call pr_span
    mov si, pe_windows
.tower:
    xor ax, ax
    xor bx, bx
    mov al, [si]
    mov bl, [si+1]
    mov cl, [si+2]
    mov [pr_ink], cl
    mov di, 0
.row:
    mov cx, ax
    add cx, 2
    call pr_span
    add ax, 6
    add cx, 6
    test di, 1
    jz .dark
    call pr_span
.dark:
    sub ax, 6
    add bx, 5
    inc di
    cmp bx, 96
    jb .row
    add si, 3
    cmp si, pe_winend
    jb .tower
    mov si, pe_reflect
.band:
    mov al, [si+1]
    mov [pr_ink], al
    mov al, [pr_phase]
    add al, [si]
    mov [pe_angle], al
    mov di, 12
    mov bp, 101
.wave:
    xor bx, bx
    mov bl, [pe_angle]
    mov al, [pr_sin + bx]
    mov cl, 4
    sar al, cl
    cbw
    xor bx, bx
    mov bl, [si]
    add ax, bx
    mov cx, ax
    add cx, di
    mov bx, bp
    call pr_span
    add byte [pe_angle], 83
    add bp, 3
    dec di
    jnz .wave
    add si, 2
    cmp si, pe_refend
    jb .band
    ; The mainsail widens toward its foot as the boat crosses the bay.
    xor bx, bx
    mov bl, [pr_tick]
    mov al, [pr_sin + bx]
    mov ah, 104
    imul ah
    add ax, ax
    mov al, ah
    add al, 128
    xor ah, ah
    mov cx, ax
    mov bx, 103
    mov byte [pr_ink], CWHITE
.sail:
    call pr_span
    inc bx
    test bl, 1
    jz .check
    inc cx
.check:
    cmp bx, 119
    jb .sail
    sub ax, 7
    add cx, 4
    inc bx
    mov byte [pr_ink], CLRED
.hull:
    call pr_span
    inc ax
    dec cx
    inc bx
    cmp bx, 124
    jb .hull
    ret

pe_roofs:
    db   8,89,  8,68, 24,68, 24,82, 32,82, 32,52, 49,52, 49,78, 59,78
    db  59,46, 64,46, 67,32, 70,46, 75,46, 75,74, 85,74, 85,63,101,63
    db 101,82,112,82,112,65,130,48,130,79,142,79,142,57,158,57,158,83
    db 169,83,169,70,184,70,184,86,193,86,193,60,211,60,211,76,220,76
    db 220,51,236,51,236,82,245,82,245,89,255,89
pe_roofs_end:
pe_windows:
    db 12,73,14, 36,56,11, 63,50,13, 89,67,9, 117,67,14
    db 146,62,11, 173,74,14, 198,65,13, 224,56,11
pe_winend:
pe_reflect:
    db 11,14, 36,9, 62,13, 92,1, 118,14, 145,11, 172,6, 197,5, 220,3
pe_refend:

; Four concentric planetary paths. Each record holds two radii, an
; angular rate, starting longitude, lit/dark inks and a disc profile.
pe_orrery:
    call pe_stars
    mov si, pe_paths
.path:
    mov byte [pr_ink], CDGRAY
    mov di, 32
    mov byte [pe_angle], 0
.dots:
    mov dx, [si]
    mov al, [pe_angle]
    call pe_radial
    call pr_dot
    add byte [pe_angle], 8
    dec di
    jnz .dots
    add si, 8
    cmp si, pe_pathend
    jb .path
    mov ax, 128
    mov bx, 72
    mov si, pe_sun
    mov dx, (CLRED << 8) | CYELLOW
    call pe_ball
    mov di, 16
    mov al, [pr_tick]
    mov [pe_angle], al
.rays:
    mov dx, 0x1010
    mov al, [pe_angle]
    call pe_radial
    mov cx, ax
    add cx, 1
    mov byte [pr_ink], CYELLOW
    call pr_span
    add byte [pe_angle], 16
    dec di
    jnz .rays
    mov di, pe_paths
.planet:
    mov al, [pr_tick]
    mul byte [di+2]
    add al, [di+3]
    mov dx, [di]
    call pe_radial
    mov dx, [di+4]
    mov si, [di+6]
    call pe_move
    call pe_ball
    cmp di, pe_saturn
    jne .next
    mov ax, [pe_lastx]
    mov bx, [pe_lasty]
    mov cx, ax
    mov dx, bx
    sub ax, 14
    add bx, 5
    add cx, 14
    sub dx, 5
    mov byte [pr_ink], CWHITE
    call pr_line
.next:
    add di, 8
    cmp di, pe_pathend
    jb .planet
    ret

pe_paths:
    db 32,21, 7, 87, 15,7
    dw pe_small
    db 52,30, 4, 17, 11,9
    dw pe_medium
    db 77,42, 2,153, 12,4
    dw pe_medium
pe_saturn:
    db 107,57, 1,227, 14,6
    dw pe_large
pe_pathend:

; A plasma lamp. The radial sections of each filament bend independently.
; At a given radius the displacement changes smoothly from frame to frame.
pe_plasma:
    mov word [pe_oy], 64
    mov byte [pr_ink], CLBLUE
    mov dx, 0x3a3a
    xor ax, ax
    call pe_radial
    call pe_move
    mov byte [pe_angle], 0
.glass:
    add byte [pe_angle], 8
    mov al, [pe_angle]
    mov dx, 0x3a3a
    call pe_radial
    call pe_join
    cmp byte [pe_angle], 0
    jne .glass
    mov di, 8
    mov al, [pr_tick]
    mov [pe_angle], al
.filament:
    mov ax, 128
    mov bx, 64
    call pe_move
    mov al, [pr_phase]
    add al, [pe_angle]
    mov [pe_flex], al
    mov byte [pe_radius], 8
    mov byte [pr_ink], CLMAGENTA
.bend:
    xor bx, bx
    mov bl, [pe_flex]
    mov al, [pr_sin + bx]
    mov cl, 4
    sar al, cl
    add al, [pe_angle]
    mov dl, [pe_radius]
    mov dh, dl
    call pe_radial
    call pe_join
    add byte [pe_flex], 87
    add byte [pe_radius], 8
    cmp byte [pe_radius], 32
    jb .bend
    mov byte [pr_ink], CLCYAN
    cmp byte [pe_radius], 56
    jbe .bend
    mov si, pe_small
    mov dx, (CLRED << 8) | CWHITE
    call pe_ball
    add byte [pe_angle], 32
    dec di
    jnz .filament
    mov ax, 128
    mov bx, 64
    mov si, pe_large
    mov dx, (CMAGENTA << 8) | CLMAGENTA
    call pe_ball
    mov ax, 126
    mov bx, 61
    mov si, pe_small
    mov dx, (CLCYAN << 8) | CWHITE
    call pe_ball
    mov ax, 112
    mov cx, 144
    mov bx, 121
    mov byte [pr_ink], CCYAN
.base:
    call pr_span
    sub ax, 2
    add cx, 2
    inc bx
    cmp bx, 132
    jb .base
    mov byte [pr_ink], CLCYAN
    call pr_span
    mov byte [pr_ink], CLBLUE
.rim:
    inc bx
    call pr_span
    cmp bx, 136
    jb .rim
    ret

pe_flex: db 0
