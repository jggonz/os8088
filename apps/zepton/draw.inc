; ZEPTON's picture: game(), menu() and their helpers, in the cart's order.

%macro INK 1
    mov byte [ink],%1
%endmacro

; rect_at - BX,CX = world centre, SI,DI = half extents, [in_x],[in_y] =
; pixels to draw in from each side.
rect_at:
    push bp
    mov ax,bx
    sub ax,si
    call sc_x
    add ax,[in_x]
    push ax
    mov ax,cx
    sub ax,di
    call sc_y
    add ax,[in_y]
    push ax
    mov ax,cx
    add ax,di
    call sc_y
    sub ax,[in_y]
    push ax
    mov ax,bx
    add ax,si
    call sc_x
    sub ax,[in_x]
    mov cx,ax
    pop dx
    pop bx
    pop ax
    call rectw
    pop bp
    ret

; square - BX,CX = world centre, [size_] = half its side, 8 or 16. The side
; is a shift, so this takes half of rect_at's multiplications.
square:
    mov ax,[zf]
    xor dx,dx
    shl ax,1
    rcl dx,1
    shl ax,1
    rcl dx,1
    shl ax,1
    rcl dx,1
    test byte [size_],16
    jz .side
    shl ax,1
    rcl dx,1
.side:
    mov si,ax                   ; DI:SI = the half side on the screen
    mov di,dx
    mov ax,cx
    add ax,[py]
    mov cx,[cam_y]
    call .span
    push cx
    push dx
    mov ax,bx
    add ax,[px]
    mov cx,[cam_x]
    call .span
    mov ax,cx
    mov cx,dx
    pop dx
    pop bx
    jmp rectw
.span:                          ; AX = place, CX = camera: CX to DX
    push bx
    imul word [zf]
    push ax
    push dx
    sub ax,si
    sbb dx,di
    sar dx,1
    sar dx,1
    sub dx,cx
    mov bx,dx
    pop dx
    pop ax
    add ax,si
    adc dx,di
    sar dx,1
    sar dx,1
    sub dx,cx
    mov cx,bx
    pop bx
    ret

; ball - BX,CX = world centre, AX = radius (world): a filled circle.
ball:
    push bx
    push cx
    call sc_w
    push ax
    mov ax,cx
    call sc_y
    push ax
    mov ax,bx
    call sc_x
    pop dx
    pop cx
    call circf
    pop cx
    pop bx
    ret

; thing - SI = a list record: a foe or a bonus, in its row's colours.
thing:
    mov ax,[si+4]
    mov [pal_ptr],ax
    mov al,[si+1]
    mov si,[si+2]
    cmp byte [si+E_ON],0
    je .out
    push ax
    mov ax,[si+E_Z]
    call zoom
    pop ax
    jc .out
    mov [ob],si
    or al,al
    jnz .bonus
    call foe
    jmp .out
.bonus:
    call bonus
.out:
    mov word [pal_ptr],pal_id
    ret

; bonus(): a blue ball with a white cross, or a red one with black bars.
bonus:
    mov word [in_x],0
    mov word [in_y],0
    mov bx,[si+E_X]
    mov cx,[si+E_Y]
    INK 12
    cmp byte [si+E_KIND],2
    jb .ball
    INK 8
.ball:
    mov ax,4*64
    call ball
    mov si,[ob]
    cmp byte [si+E_KIND],2
    je .bomb
    INK 7
    mov si,32
    mov di,2*64
    push bx
    push cx
    call rect_at
    pop cx
    pop bx
    mov si,2*64
    mov di,32
    jmp rect_at
.bomb:
    INK 0
    mov si,2*64
    mov di,32
    push bx
    push cx
    sub cx,64
    call rect_at
    pop cx
    pop bx
    add cx,64
    mov si,2*64
    mov di,32
    jmp rect_at

; enemy(): a black cross with round ends, running lights, lightning.
foe:
    mov bl,[si+F_W]
    xor bh,bh
    mov cl,6
    shl bx,cl
    mov [ob_w],bx
    mov bl,[si+F_H]
    xor bh,bh
    shl bx,cl
    mov [ob_h],bx
    INK 0
    mov word [in_x],1
    mov word [in_y],0
    mov bx,[si+E_X]
    mov cx,[si+E_Y]
    push bx
    push cx
    mov si,[ob_w]
    sub si,2*64
    mov di,2*64
    call rect_at
    pop cx
    pop bx
    mov word [in_x],0
    mov word [in_y],1
    push bx
    push cx
    mov di,[ob_h]
    sub di,2*64
    mov si,2*64
    call rect_at
    pop cx
    pop bx
    mov ax,4*64
    call ball
    mov word [ob_r],2*64
    call .wings
    call .fins
    mov si,[ob]
    mov al,[si+F_LF]
    or al,al
    jz .lights
    xor ah,ah
    shr al,1
    shr al,1
    mov di,ax
    mov al,[flash_ink+di]
    mov [ink],al
    mov bx,[si+E_X]
    mov cx,[si+E_Y]
    mov ax,2*64
    call ball
.lights:
    mov si,[ob]
    cmp word [si+F_E],0
    jle .out
    mov ax,2*64
    call sc_w
    cmp ax,1
    jle .bolt
    INK 12
    mov word [ob_r],64
    test byte [t],32
    jnz .tall
    cmp byte [si+F_W],6
    jbe .bolt
    call .wings
    jmp .bolt
.tall:
    cmp byte [si+F_H],6
    jbe .bolt
    call .fins
.bolt:
    mov si,[ob]
    cmp word [si+E_Y],-128*64
    jle .out
    mov al,[t]
    sub al,[si+F_BT]
    jc .out
    cmp al,[si+F_BL]
    jae .out
    inc al
    cmp al,[si+F_BL]
    jb .strike
    ; its last tick: the next one has its own length and hour
    mov ax,28
    call rndn
    add al,4
    mov [si+F_BL],al
    mov ax,228
    call rndn
    mov [si+F_BT],al
.strike:
    call foe_ground
    call sc_y
    mov [bt_g],ax
    mov ax,[si+E_X]
    call sc_x
    mov [bt_x],ax
    mov ax,[si+E_Y]
    add ax,[ob_h]
    add ax,2*64
    call sc_y
    mov [bt_y],ax
    INK 12
    mov bx,ax
    mov ax,[bt_x]
    mov cx,ax
    mov dx,[bt_g]
    call linew
    INK 7
    mov ax,64
    call sc_w
    mov cx,ax
    mov ax,[bt_x]
    mov dx,[bt_y]
    call circf
    mov ax,[bt_g]
    sub ax,[bt_y]
    jle .out
    mov cl,4
    shr ax,cl
    inc ax
    mov [bt_d],ax
    mov byte [bt_n],16
.zag:
    mov ax,8*64
    call rndn
    sub ax,4*64
    call sc_w
    add ax,[bt_x]
    mov cx,ax
    mov dx,[bt_y]
    add dx,[bt_d]
    mov ax,[bt_x]
    mov bx,[bt_y]
    mov [bt_x],cx
    mov [bt_y],dx
    call linew
    mov ax,[bt_y]
    cmp ax,[bt_g]
    jge .out
    dec byte [bt_n]
    jnz .zag
.out:
    ret
.wings:                         ; balls of radius [ob_r] at both sides
    mov si,[ob]
    mov cx,[si+E_Y]
    mov bx,[si+E_X]
    mov di,[ob_w]
    sub di,2*64
    sub bx,di
    mov ax,[ob_r]
    push di
    call ball
    pop di
    add bx,di
    add bx,di
    mov ax,[ob_r]
    jmp ball
.fins:                          ; ... and above and below
    mov si,[ob]
    mov cx,[si+E_Y]
    mov bx,[si+E_X]
    mov di,[ob_h]
    sub di,2*64
    sub cx,di
    mov ax,[ob_r]
    push di
    call ball
    pop di
    add cx,di
    add cx,di
    mov ax,[ob_r]
    jmp ball
flash_ink db 0,0,1,2,4,8,9,10

; --- the frame --------------------------------------------------------------------
game_frame:
    ; px,py = 15/16 of the stick; the camera takes the last quarter
    mov ax,[sx]
    mov bx,ax
    mov cl,4
    sar bx,cl
    sub ax,bx
    mov [px],ax
    mov ax,[sy]
    mov bx,ax
    sar bx,cl
    sub ax,bx
    add ax,16*64
    mov [py],ax
    mov ax,[sx]
    mov cl,8
    sar ax,cl
    sub ax,64
    mov [cam_x],ax
    mov al,[shake]              ; cs*sin(t/10), in 1/64
    xor ah,ah
    or ax,ax
    jz .still
    push ax
    mov ax,[t]                  ; ten ticks a turn
    xor dx,dx
    mov bx,10
    div bx
    mov ax,dx
    mov bx,6554
    mul bx
    call sine16
    neg ax
    pop bx
    shl bx,1
    shl bx,1
    imul bx
    shl ax,1
    rcl dx,1
    shl ax,1
    rcl dx,1
    mov ax,dx
.still:
    shl ax,1
    shl ax,1
    add ax,[sy]
    mov cl,8
    sar ax,cl
    sub ax,48
    mov [cam_y],ax
    mov word [clip_y1],VIEW_H-1
    mov word [pal_ptr],pal_id
    call sky
    call stars_draw
    call planets
    call sound
    call terrain
    call sound
    call sparks_draw
    call shots_draw
    call smoke_draw
    call lasers_draw
    call beam_draw
    cmp byte [energy],0
    je .wreck
    call ship_draw
.wreck:
    call sound
    call smoke_near
    call target_draw
    jmp hud

; The sky's bands hang on the horizon: world rows -64..5, then the sea.
sky:
    mov si,[cam_y]              ; the world row less -64 at the screen's top
    add si,64
    xor bx,bx                   ; screen row
.run:
    mov dx,si
    mov al,1
    cmp si,70
    jge .sea
    or dx,dx
    jns .in
    xor dx,dx                   ; above the sky: its first colour
.in:
    mov di,dx
    mov al,[sky_col+di]
.more:
    inc dx
    inc di
    cmp dx,70
    jae .last
    cmp al,[sky_col+di]
    je .more
    jmp .last
.sea:
    mov dx,7000                 ; to the bottom, clipped
.last:                          ; DX = the world row where it ends
    mov [ink],al
    push dx
    sub dx,si
    add dx,bx                   ; ... and the screen row
    pop si
    push si
    push dx
    dec dx
    xor ax,ax
    mov cx,127
    call rectw
    pop bx
    pop si
    cmp bx,VIEW_H
    jb .run
    ret

stars_draw:
    mov ax,[mx]                 ; mx/4 - cx, modulo the screen
    mov cl,8
    sar ax,cl
    sub ax,[cam_x]
    mov [st_dx],ax
    mov si,stars
    mov di,star_ink
.eight:
    mov al,[di]
    mov [ink],al
    inc di
    push di
    mov cx,8
.star:
    lodsw
    mov dl,ah
    xor dh,dh
    sub dx,56-4
    sub dx,[cam_y]
    cmp dx,[clip_y1]
    ja .next
    add al,[st_dx]
    and ax,127
    push cx
    call psetw
    pop cx
.next:
    loop .star
    pop di
    cmp si,stars+64
    jb .eight
    ret
star_ink db 7,6,13,13

; cells, sprite, parallax divisor (64ths), x, y
planets:
    mov si,planet_list
.next:
    lodsw
    mov bx,ax                   ; cells wide and high
    lodsw
    push ax                     ; the sprite
    lodsw
    mov cx,ax
    mov ax,[mx]
    cwd
    or dx,dx                    ; round down, not toward zero
    jns .divide
    sub ax,cx
    sbb dx,0
    inc ax
    jnz .divide
    inc dx
.divide:
    idiv cx
    mov cx,ax
    lodsw
    add cx,ax
    sub cx,[cam_x]
    lodsw
    sub ax,[cam_y]
    mov dx,ax
    pop ax
    push si
    cmp al,42
    je .sun
    call spr
.drawn:
    pop si
    cmp si,planet_end
    jb .next
    ret
.sun:                           ; thirteen rectangles instead of 512 pixels
    mov [la_x],cx
    mov [la_y],dx
    mov si,sun_rects
.band:
    lodsb
    mov [ink],al
    lodsw
    mov bl,ah
    xor bh,bh
    xor ah,ah
    mov di,ax
    lodsw
    mov dl,ah
    xor dh,dh
    xor ah,ah
    mov cx,ax
    mov ax,di
    add ax,[la_x]
    add cx,[la_x]
    add bx,[la_y]
    add dx,[la_y]
    push si
    call rectw
    pop si
    cmp si,sun_rects+SUN_N*5
    jb .band
    jmp .drawn
planet_list:
    dw 0202h,14,512,-8,-20      ; moon
    dw 0204h,42,384,-40,-13     ; sun
    dw 0101h,47,384,8,-28       ; mercury
    dw 0101h,46,384,40,-20      ; venus
    dw 0101h,62,256,-84,-15     ; titan
    dw 0101h,63,256,-48,-36     ; neptune
planet_end:

; --- sparks, shots, smoke: aged from their birth, never updated -------------------------
sparks_draw:
    mov si,sparks
    mov byte [n_left],EXP_N
.spark:
    cmp byte [si+P_C],0FFh
    je .next
    mov ax,[now]
    sub ax,[si+P_T]
    mov [age],ax
    mov cl,3
    shl ax,cl
    mov bx,[si+P_W]
    sub bx,ax
    jle .gone
    mov ax,[si+P_Z]
    sub ax,[dist]
    js .gone
    mov ax,[si+P_Z]
    call zoom
    jc .gone
    mov [size_],bx
    mov ax,12*64                ; hot to cold as they shrink
    xor dx,dx
    div bx
    cmp ax,7
    jbe .ink
    mov ax,7
.ink:
    mov bx,ax
    mov al,[spark_ink+bx]
    mov [ink],al
    mov ax,[age]
    imul word [si+P_VX]
    add ax,[si+P_X]
    mov bx,ax
    mov ax,[age]
    imul word [si+P_VY]
    add ax,[si+P_Y]
    mov cx,ax
    mov ax,[size_]
    push si
    call ball
    pop si
    jmp .next
.gone:
    mov byte [si+P_C],0FFh
.next:
    add si,PRT_B
    dec byte [n_left]
    jnz .spark
    ret
spark_ink db 7,7,10,9,8,4,5,13

shots_draw:
    mov si,bullets
    mov byte [n_left],BUL_N
.bullet:
    cmp byte [si+S_ON],0
    je .nobullet
    mov word [size_],8
    mov word [tail_ink],tail_gun
    mov word [tail_z],2*64
    call .tail
.nobullet:
    add si,BUL_B
    dec byte [n_left]
    jnz .bullet
    mov si,missiles
    mov byte [n_left],MSL_N
.missile:
    cmp byte [si+S_ON],0
    je .nomissile
    mov word [size_],16
    mov word [tail_ink],tail_msl
    mov word [tail_z],2*64
    call .tail
    cmp word [si+S_VZ],512
    jbe .nomissile
    mov ax,[si+S_Z]
    sub ax,2*64
    call zoom
    jc .nomissile
    INK 10
    mov bx,[si+S_X]
    mov cx,[si+S_Y]
    mov ax,64
    push si
    call ball
    pop si
.nomissile:
    add si,MSL_B
    dec byte [n_left]
    jnz .missile
    ret
.tail:                          ; four squares, a unit apart, far end first
    mov byte [n_seg],4
    mov ax,[si+S_Z]             ; far away they land on one spot: only the
    sub ax,[dist]               ; last of them shows
    cmp ax,40*64
    jb .seg
    mov ax,[si+S_Z]
    add ax,2*64
    call .spot
    jc .seg
    push ax
    push dx
    mov ax,[si+S_Z]
    sub ax,64
    call .spot
    pop cx
    pop bx
    cmp ax,bx
    jne .seg
    cmp dx,cx
    jne .seg
    mov bx,[tail_ink]
    mov al,[bx+3]
    mov [ink],al
    mov byte [n_seg],1
    jmp .zoomed
.seg:
    mov bx,[tail_ink]
    mov al,[bx]
    mov [ink],al
    inc word [tail_ink]
    mov ax,[si+S_Z]
    add ax,[tail_z]
    call zoom
    jc .noseg
.zoomed:
    mov bx,[si+S_X]
    mov cx,[si+S_Y]
    push si
    call square
    pop si
.noseg:
    sub word [tail_z],64
    dec byte [n_seg]
    jnz .seg
    ret
.spot:                          ; AX = depth: AX,DX = the shot's pixel
    call zoom
    jc .nospot
    mov ax,[si+S_Y]
    call sc_y
    push ax
    mov ax,[si+S_X]
    call sc_x
    pop dx
    clc
.nospot:
    ret
tail_gun db 9,9,9,9
tail_msl db 8,8,5,9

; smoke_draw - the smoke beyond the ship. The rest is noted on the way and
; smoke_near draws it over the ship.
smoke_draw:
    mov word [near_n],0
    mov si,smokes
    mov byte [n_left],SMO_N
.puff:
    cmp byte [si+P_C],0FFh
    je .next
    mov ax,[si+P_Z]
    sub ax,[dist]
    cmp ax,SHIPZ
    jg .far
    mov bx,[near_n]
    mov [near_puffs+bx],si
    add word [near_n],2
    jmp .next
.far:
    call one_puff
.next:
    add si,PRT_B
    dec byte [n_left]
    jnz .puff
    ret
smoke_near:
    xor bx,bx
.puff:
    cmp bx,[near_n]
    jae .out
    push bx
    mov si,[near_puffs+bx]
    call one_puff
    pop bx
    inc bx
    inc bx
    jmp .puff
.out:
    ret
one_puff:                       ; SI = a puff. Keeps SI
    mov al,[si+P_C]
    mov [ink],al
    mov ax,[now]
    sub ax,[si+P_T]
    mov bx,ax                   ; grows for fifteen steps, then thins
    cmp ax,15
    jbe .young
    mov bx,45
    sub bx,ax
    jmp .aged
.young:
    shl bx,1
.aged:
    add bx,[si+P_W]
    js .gone
    mov [age],ax
    mov [size_],bx
    mov ax,[si+P_Z]
    call zoom
    jc .gone
    mov ax,[size_]
    call sc_w
    cmp ax,7
    jbe .size
    mov ax,7
.size:
    or ax,ax
    jz .next                    ; the sheet's frame 0 is empty
    mov [frame_n],al
    mov bx,[age]                ; x += vx + i/12, y += vy - i/8
    mov ax,bx
    inc ax
    mul bl                      ; under 256 steps old
    push ax
    xor dx,dx
    mov cx,6
    div cx
    mov cx,ax
    mov ax,[si+P_VX]
    imul bx
    add ax,cx
    add ax,[si+P_X]
    call sc_x
    mov di,ax
    mov ax,[si+P_VY]
    imul bx
    pop cx
    shr cx,1
    shr cx,1
    sub ax,cx
    add ax,[si+P_Y]
    call sc_y
    sub ax,3
    mov dx,ax
    mov cx,di
    sub cx,3
    cmp cx,-8
    jle .next
    cmp cx,127
    jg .next
    cmp dx,-8
    jle .next
    cmp dx,VIEW_H-1
    jg .next
    call rnd
    and al,16
    add al,[frame_n]
    add al,64
    push si
    call puff_spr
    pop si
.next:
    ret
.gone:
    mov byte [si+P_C],0FFh
    ret

lasers_draw:
    mov si,lasers
    mov byte [n_left],LSR_N
    INK 8
.laser:
    cmp byte [si+S_ON],1        ; 2 is behind the camera
    jne .next
    mov ax,[si+S_X]
    mov [la_x],ax
    mov ax,[si+S_Y]
    mov [la_y],ax
    mov ax,[si+S_Z]
    mov [la_z],ax
    mov byte [n_seg],4
.seg:
    mov ax,[la_z]
    call zoom
    jc .noseg
    mov bx,[la_x]
    mov cx,[la_y]
    mov ax,64
    push si
    call ball
    pop si
.noseg:
    mov ax,[si+S_VX]            ; two units on: half a step
    sar ax,1
    add [la_x],ax
    mov ax,[si+S_VY]
    sar ax,1
    add [la_y],ax
    mov ax,[si+S_VZ]
    sar ax,1
    sub [la_z],ax
    dec byte [n_seg]
    jnz .seg
.next:
    add si,LSR_B
    dec byte [n_left]
    jnz .laser
    ret

; Six lines from the nose to the target, fanned 0.3 apart.
beam_draw:
    cmp byte [beam],0
    je .out
    cmp word [target_z],SHIPZ
    jbe .out
    cmp byte [energy],0
    je .out
    INK 8
    mov ax,[mx]
    sub ax,58
    mov [la_x],ax
    mov byte [n_seg],6
.line:
    mov ax,[dist]
    add ax,SHIPZ+2*64
    call zoom
    mov ax,[la_x]
    call sc_x
    push ax
    mov ax,[my]
    call sc_y
    push ax
    mov ax,[target_z]
    cmp ax,0FFFFh
    jne .hit
    mov ax,8000h
.hit:
    add ax,[dist]
    call zoom
    mov ax,[my]
    call sc_y
    mov di,ax
    mov ax,[la_x]
    call sc_x
    mov cx,ax
    mov dx,di
    pop bx
    pop ax
    call linew
    add word [la_x],19
    dec byte [n_seg]
    jnz .line
    mov ax,6                    ; hold one hum, do not restart it
    jmp sfx_hold
.out:
    ret

; The ship is thirty-five voxels in seven planes, sheared by the bank.
; A plane costs the multiplications once. Screen places are 9.7 fixed:
;   x = PL_X + x2*PL_W, y = PL_Y + 2*level*PL_W - x2*PL_S, x2 in half units
PL_X  equ 0
PL_Y  equ 2
PL_W  equ 4                     ; half a unit
PL_S  equ 6                     ; the bank's shear over half a unit
PL_B  equ 8
%macro PIXEL 0                  ; AX = 9.7 to whole pixels
    shl ax,1
    mov al,ah
    sbb ah,ah
%endmacro
ship_draw:
    mov di,ship_pl
    xor si,si
.plane:
    mov ax,[ship_zf+si]
    mov [zf],ax
    mov cl,6
    shr ax,cl
    adc ax,0
    mov [di+PL_W],ax
    mov ax,[ix]
    imul word [zf]
    shl ax,1
    adc dx,dx                   ; >> 15
    mov [di+PL_S],dx
    lea ax,[si-7]               ; the plane's depth in half units
    mov bx,[ix]                 ; x += z*ix/8
    mov cx,[mx]
    add cx,[px]
    call .project
    mov dx,[cam_x]
    call .less
    mov [di+PL_X],ax
    lea ax,[si-7]
    mov bx,[iy]                 ; y += z*iy/8
    mov cx,[my]
    add cx,[py]
    call .project
    mov dx,[cam_y]
    call .less
    mov [di+PL_Y],ax
    add di,PL_B
    inc si
    inc si
    cmp si,14
    jb .plane
    mov si,ship
    mov byte [n_left],SHIP_N
.part:
    mov al,[si+2]
    cbw
    add ax,7
    shl ax,1
    shl ax,1
    mov di,ax
    add di,ship_pl
    mov al,[si]
    cbw
    mov bx,ax
    imul word [di+PL_W]
    add ax,[di+PL_X]
    mov [pt_x],ax
    mov ax,[di+PL_S]
    or ax,ax                    ; it often flies level
    jz .flat
    imul bx
.flat:
    mov bx,[di+PL_Y]
    sub bx,ax
    mov ax,[di+PL_W]
    shl ax,1
    sub bx,ax
    cmp byte [si+1],-1
    je .level
    sub bx,ax
.level:
    mov [pt_y],bx
    mov dx,[di+PL_W]
    mov cl,7
    mov al,[si+3]
    cmp al,8
    je .flame
    cmp al,9
    je .reactor
    cmp al,6
    je .cannon
    mov [ink],al
    push si
    mov bx,[pt_x]
    mov di,dx                   ; its width
    cmp al,14
    je .thin                    ; a wing tip: half as wide, a quarter in
    shl di,1
    jmp .edges
.thin:
    mov ax,dx
    shr ax,1
    add bx,ax
.edges:
    mov ax,[pt_y]
    mov si,ax
    PIXEL
    xchg ax,si                  ; SI = top
    shl dx,1
    add ax,dx
    PIXEL
    dec ax
    mov dx,ax                   ; bottom
    mov ax,bx
    add ax,di
    PIXEL
    dec ax
    xchg ax,bx                  ; BX = right
    PIXEL
    mov cx,bx
    mov bx,si
    call rectw
    pop si
    jmp .next
.cannon:
    mov [ink],al
    call .centre
    mov dx,bx
    mov cx,1
    push si
    call circf
    pop si
    jmp .next
.reactor:
    mov al,34
    cmp word [speed],4096
    jae .plume
    mov al,35
    jmp .plume
.flame:
    cmp byte [flash],0
    je .next
    dec byte [flash]
    call rnd
    and al,3
    add al,36
.plume:
    push ax
    call .centre
    sub ax,4
    sub bx,4
    mov cx,ax
    mov dx,bx
    pop ax
    mov bx,0101h
    push si
    call spr
    pop si
.next:
    add si,4
    dec byte [n_left]
    jz .shield
    jmp .part
.centre:                        ; AX,BX = the voxel's middle. DX = half a unit
    mov ax,[pt_y]
    add ax,dx
    PIXEL
    mov bx,ax
    mov ax,[pt_x]
    add ax,dx
    PIXEL
    ret
.project:                       ; AX = plane, BX = tilt, CX = place
    imul bx
    push cx
    mov cl,4
    sar ax,cl
    pop cx
    add ax,cx
    imul word [zf]
    mov cl,5                    ; >> 11
    shl dx,cl
    mov cl,11
    shr ax,cl
    or ax,dx
    ret
.less:                          ; AX -= DX whole pixels
    mov cl,7
    shl dx,cl
    sub ax,dx
    ret
.shield:
    cmp byte [shield],0
    je .out
    mov ax,[dist]
    add ax,SHIPZ
    call zoom
    mov byte [n_seg],0
.shell:
    mov bl,[n_seg]
    xor bh,bh
    mov al,[shield_ink+bx]
    mov [ink],al
    mov al,4                    ; full, 3/4, 1/2, 1/4
    sub al,bl
    mul byte [shield]
    mov cl,4
    shl ax,cl
    mov bx,[mx]
    mov cx,[my]
    call ball
    inc byte [n_seg]
    cmp byte [n_seg],4
    jb .shell
.out:
    ret
shield_ink db 1,12,6,7

; --- the sights ----------------------------------------------------------------------
target_draw:
    cmp word [my],-32*64
    jge .surface
    mov si,[target]
    cmp si,1
    jbe .quiet
    cmp word [si+F_E],0
    jle .quiet
    mov ax,[si+E_Z]
    call zoom
    jc .quiet
    mov [ob],si
    mov ax,[si+E_X]
    call sc_x
    mov [tg_x],ax
    mov ax,[si+E_Y]
    call sc_y
    mov [tg_y],ax
    mov al,[si+F_W]
    call .extent
    mov [tg_w],ax
    mov al,[si+F_H]
    call .extent
    mov [tg_h],ax
    mov al,11
    cmp byte [si+E_KIND],0
    je .free
    mov al,8
.free:
    mov [pal_tmp+8],al          ; pal(8, c)
    mov [tg_ink],al
    mov word [pal_ptr],pal_tmp
    mov bx,0101h
    mov al,12
    mov cx,[tg_x]
    sub cx,[tg_w]
    dec cx
    mov dx,[tg_y]
    sub dx,[tg_h]
    dec dx
    call spr
    mov bx,0101h
    mov al,13
    mov cx,[tg_x]
    add cx,[tg_w]
    sub cx,6
    mov dx,[tg_y]
    sub dx,[tg_h]
    dec dx
    call spr
    mov bx,0101h
    mov al,28
    mov cx,[tg_x]
    sub cx,[tg_w]
    dec cx
    mov dx,[tg_y]
    add dx,[tg_h]
    sub dx,6
    call spr
    mov bx,0101h
    mov al,29
    mov cx,[tg_x]
    add cx,[tg_w]
    sub cx,6
    mov dx,[tg_y]
    add dx,[tg_h]
    sub dx,6
    call spr
    mov word [pal_ptr],pal_id
    mov al,[tg_ink]
    mov [ink],al
    mov si,[ob]
    mov ax,[si+E_Z]             ; range to the right
    sub ax,[dist]
    sub ax,SHIPZ
    mov cl,6
    shr ax,cl
    mov cx,[tg_x]
    add cx,[tg_w]
    add cx,3
    mov dx,[tg_y]
    dec dx
    dec dx
    call digits
    mov si,[ob]
    mov ax,[si+F_E]             ; missiles still to go, to the left
    add ax,49
    xor dx,dx
    mov cx,50
    div cx
    mov cx,[tg_x]
    sub cx,[tg_w]
    sub cx,5
    mov dx,[tg_y]
    dec dx
    dec dx
    call digits
    INK 0                       ; its energy
    call .bar
    mov cx,[tg_x]
    add cx,[tg_w]
    inc cx
    call rectw
    mov si,[ob]
    mov ax,[tg_w]
    shl ax,1
    inc ax
    inc ax
    mul word [si+F_E]
    div word [si+F_F]
    mov bx,[si+F_F]
    shr bx,1
    cmp [si+F_E],bx
    mov bl,12
    ja .strong
    mov bl,8
.strong:
    mov [ink],bl
    push ax
    call .bar
    pop cx
    add cx,ax
    call rectw
    mov si,[ob]
    cmp byte [si+E_KIND],0
    je .marks
    cmp byte [locked],1
    je .marks
    mov byte [locked],1
    xor ax,ax
    call sfx
    jmp .marks
.quiet:
    mov byte [locked],0
    jmp .marks
.surface:
    cmp word [target_z],0FFFFh
    je .marks
    mov ax,[target_d]
    call zoom
    jc .marks
    mov ax,[mx]
    mov bx,[my]
    call .cell
    INK 11
    call .frame
    mov ax,[target_z]
    sub ax,SHIPZ
    mov cl,6
    sar ax,cl
    mov cx,[tg_x]
    add cx,[tg_w]
    inc cx
    inc cx
    mov dx,[tg_w]
    shr dx,1
    add dx,[tg_y]
    dec dx
    dec dx
    call digits
.marks:                         ; what the missiles in the air are after
    mov si,missiles
    mov byte [n_left],MSL_N
.mark:
    cmp byte [si+S_ON],0
    je .nomark
    cmp word [si+M_T],1
    jne .nomark
    mov ax,[si+M_TZ]
    call zoom
    jc .nomark
    mov ax,[si+M_TX]
    mov bx,[si+M_TY]
    cmp bx,-32*64
    jle .nomark
    call .cell
    INK 8
    push si
    mov ax,[tg_x]
    mov bx,[tg_y]
    mov cx,ax
    mov dx,bx
    add cx,[tg_w]
    add dx,[tg_w]
    call rectw
    pop si
.nomark:
    add si,MSL_B
    dec byte [n_left]
    jnz .mark
    ; the pointer
    mov ax,[target_z]
    cmp ax,0FFFFh
    jne .range
    mov ax,8000h
.range:
    add ax,[dist]
    call zoom
    jc .out
    mov ax,[mx]
    call sc_x
    mov [tg_x],ax
    mov ax,[my]
    call sc_y
    mov [tg_y],ax
    INK 11
    mov word [tg_w],1
    mov si,[target]
    or si,si
    jz .cross
    mov ax,8*64                 ; mt.w + mt.h over the ground
    cmp si,1
    je .ground
    mov ax,[mx]
    mov dx,[my]
    call near_foe
    jnc .off
    INK 8
.off:
    mov al,[si+F_W]
    add al,[si+F_H]
    xor ah,ah
    mov cl,6
    shl ax,cl
    jmp .reach
.ground:
    mov ax,[mx]                 ; red while the sights stay on the spot
    sub ax,[target_x]
    add ax,4*64-1
    cmp ax,8*64-1
    mov ax,8*64
    jae .reach
    mov ax,[my]
    sub ax,[target_y]
    add ax,4*64-1
    cmp ax,8*64-1
    mov ax,8*64
    jae .reach
    INK 8
.reach:
    cmp word [target_z],0FFFFh
    je .cross
    cmp byte [energy],0
    je .cross
    call sc_w
    mov [tg_w],ax
    cmp byte [beam],0
    jne .cross
    call .thread
.cross:
    xor si,si
.arm:
    mov ax,[tg_x]
    sub ax,[tg_w]
    add ax,si
    mov dx,[tg_y]
    call psetw
    mov ax,[tg_x]
    add ax,[tg_w]
    sub ax,si
    call psetw
    mov ax,[tg_x]
    sub dx,[tg_w]
    add dx,si
    call psetw
    mov dx,[tg_y]
    add dx,[tg_w]
    sub dx,si
    call psetw
    inc si
    inc si
    mov ax,[tg_w]
    shr ax,1
    cmp si,ax
    jbe .arm
    test byte [pad],B_X
    jz .out
    mov ax,[tg_x]
    mov dx,[tg_y]
    mov cx,[tg_w]
    inc cx
    inc cx
    jmp circo
.out:
    ret
.thread:                        ; dots from the target back to the nose
    mov ax,[dist]
    add ax,SHIPZ+8*64
    call zoom
    mov ax,[my]
    call sc_y
    mov di,ax
    sub di,[tg_y]
    jle .out                    ; the ship's row is not below the target
    mov ax,[mx]
    call sc_x
    sub ax,[tg_x]
    mov [la_x],ax
    xor si,si
.dot:
    cmp si,di
    jge .out
    mov ax,[la_x]
    imul si
    idiv di
    add ax,[tg_x]
    mov dx,[tg_y]
    add dx,si
    push di
    call psetw                  ; keeps no DI
    pop di
    inc si
    inc si
    jmp .dot
.extent:                        ; AL = half extent in units: pixels
    xor ah,ah
    mov cl,6
    shl ax,cl
    jmp sc_w
.bar:                           ; AX,BX - DX: the energy bar's box, CX unset
    mov ax,[tg_x]
    sub ax,[tg_w]
    dec ax
    mov dx,[tg_y]
    add dx,[tg_h]
    add dx,4
    mov bx,dx
    dec bx
    ret
.cell:                          ; AX,BX = world: its 8-unit cell on screen
    and ax,0FE00h
    and bx,0FE00h
    call sc_x
    dec ax
    mov [tg_x],ax
    mov ax,bx
    call sc_y
    dec ax
    mov [tg_y],ax
    mov ax,8*64
    call sc_w
    inc ax
    inc ax
    mov [tg_w],ax
    ret
.frame:
    mov ax,[tg_x]
    mov bx,[tg_y]
    mov dx,bx
    mov cx,ax
    add cx,[tg_w]
    push bx
    call rectw
    pop bx
    add bx,[tg_w]
    mov dx,bx
    mov ax,[tg_x]
    mov cx,ax
    add cx,[tg_w]
    call rectw
    mov ax,[tg_x]
    mov cx,ax
    mov bx,[tg_y]
    mov dx,bx
    add dx,[tg_w]
    call rectw
    mov ax,[tg_x]
    add ax,[tg_w]
    mov cx,ax
    mov bx,[tg_y]
    mov dx,bx
    add dx,[tg_w]
    jmp rectw

; --- instruments ------------------------------------------------------------------------
%macro FILL 5                   ; x0, y0, x1, y1, colour
    INK %5
    mov ax,%1
    mov bx,%2
    mov cx,%3
    mov dx,%4
    call rectw
%endmacro
hud:
    FILL 4,1,8,24,0             ; the altitude tape
    mov ax,[py]
    mov cl,6
    sar ax,cl
    add ax,48
    xor dx,dx                   ; its place on the tape, modulo 24
    mov bx,24
    div bx
    inc dx
    mov [tp_y],dx
    mov byte [n_seg],4
    INK 7
.tick:
    mov ax,5
    mov cx,6
    mov dx,[tp_y]
    mov bx,dx
    call rectw
    call .slot
    mov ax,5
    call psetw
    call .slot
    dec byte [n_seg]
    jnz .tick
    FILL 5,13,6,13,8
    INK 0
    mov ax,[sy]
    mov cl,6
    sar ax,cl
    add ax,32
    mov cx,10
    mov dx,11
    call digits
    mov al,8                    ; the ship's state, green to red
    cmp byte [energy],50
    jbe .hurt
    mov al,11
.hurt:
    mov [pal_tmp+8],al
    mov word [pal_ptr],pal_tmp
    mov al,40
    mov bx,0202h
    mov cx,111
    mov dx,104
    call spr
    mov al,[pad]
    and al,B_O | B_X
    cmp al,B_X
    jne .noguns
    mov al,10
    mov bx,0102h
    mov cx,111
    mov dx,106
    call spr
    jmp .armed
.noguns:
    cmp al,B_O
    jne .armed
    mov cx,120
    test byte [tube],1
    jz .tube
    mov cx,109
.tube:
    mov al,26
    mov bx,0101h
    mov dx,106
    call spr
.armed:
    cmp byte [beam],0
    je .nobeam
    mov al,27
    mov bx,0101h
    mov cx,115
    mov dx,98
    call spr
.nobeam:
    mov word [pal_ptr],pal_id
    FILL 1,1,2,24,0             ; speed
    mov ax,[speed]
    or ax,ax
    jz .stopped
    mov bx,11
    mul bx
    mov cl,3
    shl dx,cl
    mov cl,5
    shr ah,cl
    mov al,ah
    xor ah,ah
    or ax,dx
    mov bx,24
    sub bx,ax
    jns .gauge
    xor bx,bx
.gauge:
    INK 2
    mov ax,1
    mov cx,2
    mov dx,24
    call rectw
.stopped:
    mov ax,[target_z]           ; ground ahead
    cmp ax,SHIPZ+2731
    jae .clear
    test byte [t],8
    jnz .clear
    mov al,124
    mov bx,0104h
    mov cx,48
    xor dx,dx
    call spr
.clear:
    cmp byte [energy],0
    jne status
    ; SHIP... the wreck's words, pulsing
    mov ax,[t]
    and ax,63
    mov cl,4
    shl ax,cl
    call sine
    neg ax
    mov cl,12
    sar ax,cl                   ; 4*sin
    add ax,4
    cmp ax,7
    jbe .pulse
    mov ax,7
.pulse:
    mov bx,ax
    mov al,[dead_ink+bx]
    mov [pal_tmp+8],al
    mov byte [pal_tmp+1],0
    mov word [pal_ptr],pal_tmp
    mov si,dead_words
    mov byte [n_left],6
.word:
    lodsw
    mov bx,ax                   ; cells
    lodsw
    push ax
    lodsw
    mov cx,ax
    lodsw
    mov dx,ax
    pop ax
    push si
    call spr
    pop si
    dec byte [n_left]
    jnz .word
    mov byte [pal_tmp+1],1
    mov word [pal_ptr],pal_id
    cmp byte [wait_press],0
    jne status
    test byte [t],32
    jnz status
    INK 0
    mov cx,1
    mov dx,115
    call press
    jmp status
.slot:                          ; DX = [tp_y] = four rows on, round the tape
    mov dx,[tp_y]
    add dx,4
    cmp dx,24
    jbe .round
    sub dx,24
.round:
    mov [tp_y],dx
    ret
dead_words:
    dw 0101h,77,46,52, 0101h,78,55,52, 0101h,79,64,52, 0101h,77,73,52
    dw 0102h,92,46,61, 0102h,94,66,61

; The bar under the view.
status:
    mov al,[energy]             ; the same on this page already?
    mov ah,16
    or al,al
    jz .state
    cmp al,25
    jae .steady
    test byte [t],32
    jz .state
.steady:
    xor ah,ah
.state:
    mov dx,[score]
    mov bl,[page]
    xor bh,bh
    shl bx,1
    shl bx,1
    cmp ax,[bar_seen+bx]
    jne .stale
    cmp dx,[bar_seen+bx+2]
    jne .stale
    ret
.stale:
    mov byte [bar_new],1
    mov [bar_seen+bx],ax
    mov [bar_seen+bx+2],dx
    mov word [clip_y1],127
    FILL 0,121,127,127,0
    mov al,48
    mov bx,0102h
    mov cx,56
    mov dx,121
    call spr
    mov al,50
    cmp byte [energy],0
    jne .alive
    inc al
.alive:
    mov bx,0101h
    mov cx,-1
    mov dx,121
    call spr
    mov byte [nb_red],0
    mov al,[energy]
    or al,al
    jz .red
    cmp al,25
    jae .energy
    test byte [t],32
    jnz .energy
.red:
    mov byte [nb_red],16
.energy:
    xor ah,ah
    mov cx,23
    mov dx,122
    mov bl,3
    call nbr
    mov al,54
    mov bx,0101h
    mov cx,88
    mov dx,121
    call spr
    mov byte [nb_red],0
    mov ax,[score]
    mov cx,120
    mov dx,122
    mov bl,4
; nbr - AX = a number, BL = digits, CX = x of the last one, DX = y.
nbr:
    push ax
    push bx
    push cx
    push dx
    xor dx,dx
    mov bx,10
    div bx
    mov [nb_rest],ax
    mov al,112
    add al,dl
    sub al,[nb_red]
    pop dx
    pop cx
    push cx
    push dx
    mov bx,0101h
    cmp byte [planar],0
    jne .shaded
    mov word [pal_ptr],pal_plain ; shades would dither the digits away
    cmp byte [nb_red],0
    je .shaded
    mov word [pal_ptr],pal_red
.shaded:
    call spr
    mov word [pal_ptr],pal_id
    pop dx
    pop cx
    pop bx
    pop ax
    mov ax,[nb_rest]
    sub cx,8
    dec bl
    jnz nbr
    ret
pal_plain db 0
    times 15 db 7
pal_red db 0
    times 15 db 8
dead_ink db 0,0,1,2,5,8,8,8
