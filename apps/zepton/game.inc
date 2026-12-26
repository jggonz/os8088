; ZEPTON's rules: _update60() and upd() of the cart, a step at a time.
; Positions are 1/64 world unit. Depths are stored absolute (terrain.inc).
; Speeds are the cart's per 1/60 second and [steps] of them run a frame.

; Foes and bonuses share their first bytes, which terrain.inc reads.
E_ON  equ 0
E_I   equ 1                     ; the cell it stands over
E_J   equ 2
E_KIND equ 3                    ; bonus: 0,1 energy, 2 bomb. Foe: 1 = locked
E_X   equ 4
E_Y   equ 6
E_Z   equ 8
OPT_B equ 10
OPT_N equ 14
F_W   equ 10                    ; half extents, world units
F_H   equ 11
F_E   equ 12                    ; energy, and what it began with
F_F   equ 14
F_VY  equ 16
F_LF  equ 18                    ; laser flash, quarters
F_BL  equ 19                    ; lightning: length and phase
F_BT  equ 20
F_T   equ 22                    ; born: it fires all through every 128th 32nd
FOE_B equ 24
FOE_N equ 14

S_ON  equ 0                     ; shots
S_I   equ 1                     ; next row to test
S_X   equ 2
S_Y   equ 4
S_Z   equ 6
S_VX  equ 8
S_VY  equ 10
S_VZ  equ 12
S_H   equ 8                     ; a bullet flies level: its height and column
S_COL equ 9
BUL_B equ 10
BUL_N equ 24
S_OZ  equ 14                    ; a laser: where it was fired, its fine position
S_FX  equ 16                    ; and its fine speed, 1/256 of the coarse
S_FY  equ 17
S_GX  equ 18
S_GY  equ 19
LSR_B equ 20
LSR_N equ 24
M_T   equ 14                    ; its target: 0 none, 1 ground, or a foe
M_TX  equ 16
M_TY  equ 18
M_TZ  equ 20
MSL_B equ 22
MSL_N equ 8

P_X   equ 0                     ; smoke and sparks: a birth and no upkeep
P_Y   equ 2
P_Z   equ 4
P_T   equ 6
P_W   equ 8
P_C   equ 10                    ; colour, 0FFh = free
P_VX  equ 12
P_VY  equ 14
PRT_B equ 16
SMO_N equ 64
EXP_N equ 64

XMAX  equ 17*8*64
YMAX  equ 25*8*64

rnd:                            ; AX = 0..65535. Keeps the rest.
    push dx
    mov ax,[seed]
    mov dx,25173
    mul dx
    add ax,13849
    mov [seed],ax
    xor al,ah                   ; the low bits of the state are poor
    pop dx
    ret
rndn:                           ; AX = 0..AX-1
    push dx
    mov dx,ax
    call rnd
    mul dx
    mov ax,dx
    pop dx
    ret

; game_init - init(0)
game_init:
    push es
    push ds
    pop es
    cld
    mov di,zero_from
    mov cx,(zero_to-zero_from+1)/2
    xor ax,ax
    rep stosw
    mov al,0FFh
    mov di,smokes
    mov cx,(SMO_N+EXP_N)*PRT_B
    rep stosb
    pop es
    mov byte [energy],100
    mov word [sy],96*64
    mov word [target_z],0FFFFh
    mov si,stars
    mov cx,32
.star:
    mov ax,128
    call rndn
    mov [si],al
    mov ax,48
    call rndn
    mov [si+1],al
    inc si
    inc si
    loop .star
    xor cx,cx
.row:
    call place_row
    mov ax,cx
    push cx
    call voxel
    pop cx
    inc cx
    cmp cx,NZ
    jb .row
    ret

; place_row - CX = ring row: its first depth, 512/48 apart.
place_row:
    mov ax,cx
    mov dx,2048
    mul dx
    mov bx,3
    div bx
    mov bx,cx
    shl bx,1
    mov [row_z+bx],ax
    ret

; score_init - the cart's init(2) shares nothing with a game but the stars.

; --- one step --------------------------------------------------------------------
step:
    inc word [now]
    mov ax,[t_frac]             ; t runs at 32 a second
    add ax,32
    cmp ax,60
    jb .t
    sub ax,60
    inc word [t]
.t:
    mov [t_frac],ax
    call advance
    call foes_step
    call lasers_step
    test byte [now],1           ; the sights look every other step
    jz .sighted
    call aim
.sighted:
    call bullets_step
    call missiles_step
    call beam_step
    call bonus_step
    cmp byte [wait_press],0
    je .input
    dec byte [wait_press]
.input:
    jmp input

; speed, shake, terrain
advance:
    mov ax,[sy]                 ; s = (64 + sy)/128 - si, in 1/8192
    add ax,4096
    sub ax,[si_]
    jns .speed
    xor ax,ax
.speed:
    mov [speed],ax
    cmp word [si_],0
    je .noslow
    sub word [si_],128
    jns .noslow
    mov word [si_],0
.noslow:
    add ax,[d_frac]
    mov bx,ax
    and bx,127
    mov [d_frac],bx
    mov cl,7
    shr ax,cl
    mov [d_step],ax
    add [dist],ax
    cmp byte [shield],0
    je .noshield
    dec byte [shield]
.noshield:
    cmp byte [shake],0
    je .noshake
    dec byte [shake]            ; sixteenths
.noshake:
    mov ax,[t]                  ; the level sets the pace of the foes
    mov cl,10
    shr ax,cl
    cmp ax,12
    jbe .level
    mov ax,12
.level:
    mov [level_],al
.rows:
    mov bl,[ring]
    xor bh,bh
    shl bx,1
    mov ax,[row_z+bx]
    sub ax,[dist]
    cmp ax,[d_step]             ; behind the player's plane?
    jge .effects
    add word [row_z+bx],8000h   ; to the horizon, 512 units on
    mov al,[ring]
    mov [new_row],al
    call forget_row
    mov al,[new_row]
    call voxel
    inc byte [ring]
    cmp byte [ring],NZ
    jb .ringed
    mov byte [ring],0
.ringed:
    mov al,[ring]
    xor ah,ah
    mov bl,16
    sub bl,[level_]
    div bl
    or ah,ah
    jnz .nofoe
    call add_foe
.nofoe:
    test byte [ring],3
    jnz .rows
    call add_opt
    jmp .rows
.effects:
    cmp byte [energy],0
    je .out
    cmp word [speed],4096
    jbe .damage
    mov al,[smoke_mask]
    test [now],al
    jnz .damage
    mov dl,6                    ; the engines' trail
    call rnd
    test al,1
    jz .grey
    mov dl,13
.grey:
    mov bx,[mx]
    mov ax,[ix]
    mov cl,3
    sar ax,cl
    test byte [t],2
    jnz .port
    add bx,64
    jmp .side
.port:
    sub bx,64
    neg ax
.side:
    mov cx,[my]
    add cx,ax
    sub cx,32
    mov bp,[dist]
    add bp,SHIPZ-4*64
    mov ax,8
    call puff
.damage:
    mov al,[energy]
    cmp al,50
    jae .out
    cmp al,5
    jb .out
    mov bl,5
    xor ah,ah
    div bl
    mov bl,al
    mov ax,[t]
    xor dx,dx
    xor bh,bh
    div bx
    or dx,dx
    jnz .out
    mov ax,6*64
    call rndn
    mov bx,[mx]
    add bx,3*64
    sub bx,ax
    mov cx,[my]
    mov bp,[dist]
    add bp,SHIPZ
    mov ax,8
    xor dl,dl
    call puff
.out:
    ret

; Things standing on row AL go with it.
forget_row:
    mov si,foes
    mov cx,FOE_N
.foe:
    cmp [si+E_I],al
    jne .nextfoe
    cmp si,[target]
    jne .drop
    cmp byte [si+E_ON],0
    je .drop
    mov word [target],0
.drop:
    mov byte [si+E_ON],0
.nextfoe:
    add si,FOE_B
    loop .foe
    mov si,opts
    mov cx,OPT_N
.opt:
    cmp [si+E_I],al
    jne .nextopt
    mov byte [si+E_ON],0
.nextopt:
    add si,OPT_B
    loop .opt
    ret

; puff - smoke at BX,CX depth BP, AX = size, DL = colour. Clobbers all.
puff:
    push ax
    mov al,[smoke_i]
    inc al
    and al,SMO_N-1
    mov [smoke_i],al
    mov ah,PRT_B
    mul ah
    mov di,ax
    add di,smokes
    pop ax
    mov [di+P_W],ax
    mov [di+P_X],bx
    mov [di+P_Y],cx
    mov [di+P_Z],bp
    mov [di+P_C],dl
    mov ax,[now]
    mov [di+P_T],ax
    mov ax,5                    ; +-1/32 a step
    call rndn
    dec ax
    dec ax
    mov [di+P_VX],ax
    mov ax,5
    call rndn
    dec ax
    dec ax
    mov [di+P_VY],ax
    ret

; blast - ex(): sixteen sparks at BX,CX depth BP, and the shake.
blast:
    push si
    push di
    mov si,16
.spark:
    mov al,[spark_i]
    inc al
    and al,EXP_N-1
    mov [spark_i],al
    mov ah,PRT_B
    mul ah
    mov di,ax
    add di,sparks
    mov [di+P_X],bx
    mov [di+P_Y],cx
    mov [di+P_Z],bp
    mov byte [di+P_C],1
    mov ax,[now]
    mov [di+P_T],ax
    mov ax,33
    call rndn
    sub ax,16
    mov [di+P_VX],ax
    mov ax,33
    call rndn
    sub ax,16
    mov [di+P_VY],ax
    mov ax,128
    call rndn
    add ax,256
    mov [di+P_W],ax
    dec si
    jnz .spark
    mov ax,bp                   ; cs = 2 - (z + 6)/256
    sub ax,[dist]
    add ax,SHIPZ
    mov cl,10
    shr ax,cl                   ; sixteenths
    mov dl,32
    sub dl,al
    jns .shake
    xor dl,dl
.shake:
    mov [shake],dl
    mov ax,3
    call sfx_far
    pop di
    pop si
    ret

; ground_at - AX = x: AL = its column, 0..39.
column:
    add ax,(NX/2)*8*64
    mov cl,9
    sar ax,cl
    jns .right
    xor ax,ax
.right:
    cmp ax,NX-1
    jbe .in
    mov ax,NX-1
.in:
    ret

; height8 - AX = y: AL = half units above the sea, 0..255.
height8:
    neg ax
    add ax,32*64
    jns .up
    xor ax,ax
.up:
    push cx
    mov cl,5
    shr ax,cl
    pop cx
    or ah,ah
    jz .out
    mov al,255
.out:
    ret

; hit_cell - AL = height, SI = cell: ZF = 0 with AH = 1 ground, 2 box.
; Keeps AL, BX, CX, SI.
hit_cell:
    mov ah,1
    cmp al,[si+C_TOP]
    jb .hit
    inc ah
    mov dl,[si+C_BTOP]
    or dl,dl
    jz .miss
    cmp al,dl
    jae .miss
    sub dl,[si+C_BHGT]
    jc .hit                     ; it reaches below the sea
    cmp al,dl
    ja .hit
.miss:
    xor ah,ah
    ret
.hit:
    or ah,ah
    ret

; crater - tk(): AH = 1 ground or 2 box struck at height AL, cell SI in
; row [hit_i]. The ground drops 8 below the hit and burns.
crater:
    push bp
    push di
    mov di,si
    sub al,16
    jnc .deep
    xor al,al
.deep:
    cmp ah,2
    jne .ground
    cmp byte [si+C_BCOL],0
    je .ground
    mov byte [si+C_BTOP],0
    jmp .done
.ground:
    mov [si+C_TOP],al           ; ground at y + 8, embers at y + 4
    mov ah,al
    add ah,8
    mov [si+C_BTOP],ah
    cmp byte [si+C_BWID],0
    jne .wide
    mov byte [si+C_BWID],4
.wide:
    mov byte [si+C_BHGT],16
    mov byte [si+C_BCOL],0
.done:
    mov al,[hit_i]              ; the run splits here
    call row_ptr
    call merge_at
    pop di
    pop bp
    ret

; near_foe - ec(): AX,DX = a point, SI = a foe: CF = 1 inside its cross.
; Keeps AX, DX, SI.
near_foe:
    push ax
    push dx
    push bx
    push cx
    sub ax,[si+E_X]
    jns .x
    neg ax
.x:
    sub dx,[si+E_Y]
    jns .y
    neg dx
.y:
    mov cl,6
    mov bl,[si+F_W]
    xor bh,bh
    shl bx,cl
    cmp ax,bx
    jae .tall
    cmp dx,2*64
    jb .hit
.tall:
    mov bl,[si+F_H]
    xor bh,bh
    shl bx,cl
    cmp dx,bx
    jae .core
    cmp ax,2*64
    jb .hit
.core:
    cmp ax,4*64
    jae .miss
    cmp dx,4*64
    jb .hit
.miss:
    clc
    jmp .out
.hit:
    stc
.out:
    pop cx
    pop bx
    pop dx
    pop ax
    ret

; --- foes ------------------------------------------------------------------------
add_foe:
    mov si,foes
    mov cx,FOE_N
.slot:
    cmp byte [si+E_ON],0
    je .free
    add si,FOE_B
    loop .slot
    ret
.free:
    mov byte [si+E_ON],1
    mov byte [si+E_KIND],0
    mov al,[new_row]
    mov [si+E_I],al
    mov ax,NX-8
    call rndn
    add al,4
    mov [si+E_J],al
    sub ax,NX/2
    mov cl,9
    shl ax,cl
    add ax,4*64
    mov [si+E_X],ax
    mov ax,16*8*64              ; y = -(5 + rnd(16))*8
    call rndn
    add ax,5*8*64
    neg ax
    mov [si+E_Y],ax
    mov bl,[new_row]
    xor bh,bh
    shl bx,1
    mov ax,[row_z+bx]
    mov [si+E_Z],ax
    mov al,[level_]
    xor ah,ah
    add ax,8
    push ax
    call rndn
    add al,2
    mov [si+F_W],al
    pop ax
    call rndn
    add al,2
    mov [si+F_H],al
    add al,[si+F_W]
    mov bl,5
    mul bl
    mov [si+F_E],ax
    mov [si+F_F],ax
    mov word [si+F_VY],16
    mov byte [si+F_LF],0
    mov ax,16
    call rndn
    add al,8
    mov [si+F_BL],al
    mov ax,232
    call rndn
    mov [si+F_BT],al
    mov ax,[t]
    mov [si+F_T],ax
    mov al,[si+E_I]
    mov bl,[si+E_J]
    mov cl,K_FOE
; flag_cell - set CL in the kind of row AL, column BL. Keeps SI.
flag_cell:
    push si
    call row_ptr
    xor bh,bh
    or [si+bx],cl
    call links
    pop si
    ret

foes_step:
    mov si,foes+FOE_N*FOE_B     ; slots fill from the first: how far today?
    mov cx,FOE_N
.top:
    sub si,FOE_B
    cmp byte [si+E_ON],0
    loope .top
    je .counted
    inc cx
.counted:
    mov [foe_top],cx
    mov si,foes
    mov word [loop_n],FOE_N
.foe:
    cmp byte [si+E_ON],0
    je .next
    cmp byte [si+F_LF],0
    je .energy
    dec byte [si+F_LF]
.energy:
    cmp word [si+F_E],0
    jg .shoot
    cmp si,[target]
    jne .fall
    mov word [target],0
.fall:
    test byte [t],2
    jnz .drop
    mov al,[smoke_mask]
    test [now],al
    jnz .drop
    mov al,[si+F_W]
    xor ah,ah
    mov cl,7
    shl ax,cl
    call rndn
    mov bx,ax
    mov al,[si+F_W]
    xor ah,ah
    mov cl,6
    shl ax,cl
    sub bx,ax
    add bx,[si+E_X]
    mov cx,[si+E_Y]
    mov bp,[si+E_Z]
    mov ax,64
    xor dl,dl
    call puff
.drop:
    mov ax,[si+F_VY]
    add [si+E_Y],ax
    mov cl,5
    mov dx,ax
    shr dx,cl
    inc dx                      ; the cart's 1.03125 a step
    add [si+F_VY],dx
    call foe_ground             ; DI = its cell, AX = that height as y
    cmp [si+E_Y],ax
    jle .shoot
    mov cx,ax                   ; it burns where it fell
    mov al,[di+C_TOP]
    or al,al
    jnz .land
    mov al,1
.land:
    mov [di+C_BTOP],al
    mov byte [di+C_BCOL],0
    cmp byte [di+C_BHGT],0
    jne .burning
    mov byte [di+C_BHGT],16
    mov byte [di+C_BWID],4
.burning:
    and byte [di],~K_FOE & 255
    mov byte [si+E_ON],0
    mov bx,[si+E_X]
    mov bp,[si+E_Z]
    call blast
    push si
    mov al,[si+E_I]
    call row_ptr
    call merge_at
    pop si
    jmp .next
.shoot:
    mov ax,[si+E_Z]
    sub ax,[dist]
    sub ax,SHIPZ+1              ; unsigned: one just born is 512 off, 8000h
    cmp ax,8200h
    jae .next
    cmp word [speed],0
    je .next
    mov bl,[level_]
    xor bh,bh
    shl bx,1
    shl bx,1
    neg bx
    add bx,128
    mov ax,[t]
    sub ax,[si+F_T]
    test al,3                   ; BX is a multiple of 4
    jnz .next
    xor dx,dx
    div bx
    or dx,dx
    jnz .next
    call add_laser
.next:
    add si,FOE_B
    dec word [loop_n]
    jnz .foe
    ret

; foe_ground - SI = foe: DI = its cell, AX = the ground there as y.
foe_ground:
    push si
    mov bl,[si+E_J]
    mov al,[si+E_I]
    call row_ptr
    xor bh,bh
    lea di,[bx+si]
    pop si
    mov al,[di+C_TOP]
    xor ah,ah
    mov cl,5
    shl ax,cl
    neg ax
    add ax,32*64
    ret

; --- lasers: 4 units a step toward where the player will be ---------------------------
add_laser:
    mov di,lasers
    mov cx,LSR_N
.slot:
    cmp byte [di+S_ON],0
    je .free
    add di,LSR_B
    loop .slot
    ret
.free:
    mov byte [si+F_LF],28
    mov byte [di+S_ON],1
    mov ax,[si+E_X]
    mov [di+S_X],ax
    mov ax,[si+E_Y]
    mov [di+S_Y],ax
    mov ax,[si+E_Z]
    mov [di+S_Z],ax
    mov [di+S_OZ],ax
    mov word [di+S_FX],8080h
    ; z = e.z - sz - 4*uz*s: all three legs in 1/8 units
    sub ax,[dist]
    sub ax,SHIPZ
    mov bx,ax
    mov ax,[speed]              ; 42.67*s units = s13 * 2731/8192 sixty-fourths
    mov dx,21845
    mul dx
    sub bx,dx
    mov cl,3
    sar bx,cl
    mov ax,[si+E_X]
    sub ax,[mx]
    sar ax,cl
    call aim_leg
    mov [di+S_VX],ax
    mov [di+S_GX],ch
    mov [di+S_VZ],dx
    mov ax,[si+E_Y]
    sub ax,[my]
    sar ax,cl
    call aim_leg
    mov [di+S_VY],ax
    mov [di+S_GY],ch
    mov ax,4
    jmp sfx

; aim_leg - AX = offset, BX = depth (both 1/8): AX = -256*offset/length,
; CH = its 256ths, DX = 256*depth/length: four units a step. Keeps BX, CL,
; SI, DI.
aim_leg:
    push cx
    push si
    push di
    mov si,ax
    imul ax
    mov cx,ax
    mov di,dx
    mov ax,bx
    imul ax
    add ax,cx
    adc dx,di                   ; DX:AX = length squared
    call sqrt32
    mov cx,ax
    or cx,cx
    jnz .some
    inc cx
.some:
    mov ax,256
    imul bx
    idiv cx
    push ax
    mov ax,-256
    imul si
    idiv cx
    or dx,dx
    jns .whole
    dec ax                      ; rounded down, and what is left in 256ths
    add dx,cx
.whole:
    push ax
    mov ah,dl
    mov dl,dh
    xor dh,dh
    xor al,al                   ; DX:AX = left * 256
    div cx
    mov [aim_f],al
    pop ax
    pop dx
    pop di
    pop si
    pop cx
    mov ch,[aim_f]
    ret

; sqrt32 - DX:AX: AX = its square root. Keeps BX, SI, DI.
sqrt32:
    push bx
    push si
    push di
    push bp
    mov si,ax
    mov di,dx                   ; DI:SI = the number
    xor ax,ax                   ; root
    xor bx,bx                   ; remainder, BP:BX
    xor bp,bp
    mov cx,16
.bit:
    shl si,1
    rcl di,1
    rcl bx,1
    rcl bp,1
    shl si,1
    rcl di,1
    rcl bx,1
    rcl bp,1
    shl ax,1
    mov dx,ax
    shl dx,1
    jc .no                      ; cannot be reached below 2^30
    inc dx
    or bp,bp
    jnz .yes
    cmp bx,dx
    jb .no
.yes:
    sub bx,dx
    sbb bp,0
    inc ax
.no:
    loop .bit
    pop bp
    pop di
    pop si
    pop bx
    ret

lasers_step:
    mov si,lasers-LSR_B
    mov cx,LSR_N+1
.scan:                          ; CH = 0
    add si,LSR_B
    cmp [si+S_ON],ch
    loope .scan
    or cx,cx
    jnz .live
    ret
.live:
    mov ax,[si+S_OZ]            ; it lasts until its muzzle passes the player:
    sub ax,[dist]               ; a wide one can still cross from behind
    cmp ax,0C000h               ; (one just fired is 8000h away)
    jae .gone
    mov al,[si+S_GX]
    add [si+S_FX],al
    mov ax,[si+S_VX]
    adc ax,[si+S_X]
    mov [si+S_X],ax
    add ax,480*64
    cmp ax,960*64
    jae .gone
    mov al,[si+S_GY]
    add [si+S_FY],al
    mov ax,[si+S_VY]
    adc ax,[si+S_Y]
    mov [si+S_Y],ax
    add ax,480*64
    cmp ax,960*64
    jae .gone
    cmp byte [si+S_ON],2
    je .near
    mov ax,[si+S_VZ]
    sub [si+S_Z],ax
    mov ax,[si+S_Z]
    sub ax,[dist]
    cmp ax,SHIPZ+2*64
    jge .next
    cmp ax,-40*64
    jge .near
    mov byte [si+S_ON],2        ; behind the camera
.near:
    cmp byte [energy],0
    je .next
    mov ax,[si+S_X]
    sub ax,[mx]
    add ax,2*64-1
    cmp ax,4*64-1
    jae .next
    mov ax,[si+S_Y]
    sub ax,[my]
    add ax,2*64-1
    cmp ax,4*64-1
    jae .next
    push cx
    mov ax,[speed]
    shr ax,1
    add [si_],ax
    mov word [speed],1024
    mov byte [shield],8
    mov byte [shake],24
    mov ax,5
    call sfx
    pop cx
    sub byte [energy],5
    ja .gone
    mov byte [energy],0
    mov byte [si+S_ON],0
    push cx
    push si
    call dead
    pop si
    pop cx
.gone:
    mov byte [si+S_ON],0
.next:
    jmp .scan

; dead() - and the high scores.
dead:
    mov byte [energy],0
    mov byte [wait_press],32
    mov bx,[mx]
    mov cx,[my]
    mov bp,[dist]
    add bp,SHIPZ
    call blast
    mov si,[target]
    cmp si,1
    jbe .scores
    mov word [si+F_E],0
.scores:
    mov ax,[score]
    or ax,ax
    jz .out
    xor bx,bx
.place:
    cmp ax,[scores+bx]
    ja .insert
    inc bx
    inc bx
    cmp bx,16
    jb .place
.out:
    ret
.insert:
    mov cx,[scores+bx]
    mov [scores+bx],ax
    mov ax,cx
    inc bx
    inc bx
    cmp bx,16
    jb .insert
    mov byte [scores_new],1
    ret

; --- the target -----------------------------------------------------------------------
; [target] = 0, 1 (ground at target_x..) or a foe. [target_z] = mz above the
; player's plane, 0FFFFh for nothing in the sights.
aim:
    mov word [target_z],0FFFFh
    mov si,[target]
    or si,si
    jz .look
    mov ax,[target_d]
    cmp si,1
    je .behind
    mov ax,[si+E_Z]
.behind:
    sub ax,[dist]
    cmp ax,SHIPZ
    jge .look
    mov word [target],0
.look:
    cmp byte [energy],0
    je .air                     ; the wreck hits nothing more
    mov si,foes
    mov cx,FOE_N
.ram:
    cmp byte [si+E_ON],0
    je .noram
    mov ax,[si+E_Z]
    sub ax,[dist]
    sub ax,SHIPZ-2*64+1
    cmp ax,4*64-1
    jae .noram
    mov ax,[mx]
    mov dx,[my]
    call near_foe
    jnc .noram
    mov word [si+F_E],0
    call dead
    jmp .air
.noram:
    add si,FOE_B
    loop .ram
.air:
    mov ax,[my]
    cmp ax,-32*64
    jge .ground
    mov si,foes
    mov cx,FOE_N
.foe:
    cmp byte [si+E_ON],0
    je .nofoe
    mov ax,[si+E_Z]
    sub ax,[dist]
    cmp ax,SHIPZ
    jle .nofoe
    mov bp,ax
    push cx
    mov cl,6
    mov ax,[si+E_X]
    sub ax,[mx]
    jns .dx
    neg ax
.dx:
    mov dx,[si+E_Y]
    sub dx,[my]
    jns .dy
    neg dx
.dy:
    mov bl,[si+F_W]
    xor bh,bh
    shl bx,cl
    mov di,ax
    sub di,bx                   ; DI, DX < 0 inside its extents
    mov bl,[si+F_H]
    xor bh,bh
    shl bx,cl
    sub dx,bx
    pop cx
    cmp di,8*64
    jge .nofoe
    cmp dx,8*64
    jge .nofoe
    mov [target],si
    mov [target_z],bp
    and di,dx
    jns .out
    mov byte [si+E_KIND],1      ; locked
.out:
    ret
.nofoe:
    add si,FOE_B
    loop .foe
    ret
.ground:
    call height8
    mov [aim_h],al
    mov ax,[mx]
    call column
    mov bx,ax
    mov al,[ring]
    call row_ptr
    add si,bx
    mov byte [aim_i],NZ         ; to the ring's end, then from its start
    mov cx,NZ
    sub cl,al
    mov al,[aim_h]
    mov dx,ROWB
.row:
    cmp al,[si+C_TOP]
    jb .found
    cmp al,[si+C_BTOP]
    jb .test
.on:
    add si,dx
    loop .row
    cmp byte [aim_i],NZ
    jne .flown
    sub si,NZ*ROWB
    mov cl,[ring]
    mov [aim_i],cl
    jcxz .flown
    jmp .row
.test:
    push dx
    call hit_cell               ; keeps AL
    pop dx
    jz .on
.found:
    mov bl,[aim_i]
    sub bl,cl
    xor bh,bh
    shl bx,1
    mov ax,[row_z+bx]
    mov [target_d],ax
    mov word [target],1
    mov dx,[mx]
    mov [target_x],dx
    mov dx,[my]
    mov [target_y],dx
    sub ax,[dist]
    mov [target_z],ax
    cmp byte [energy],0
    je .flown
    cmp ax,SHIPZ                ; |mz - sz + uz| < uz
    jge .flown
    call dead
.flown:
    ret

; --- shots -----------------------------------------------------------------------------
fire:
    mov si,bullets
    mov cx,BUL_N
.slot:
    cmp byte [si+S_ON],0
    je .free
    add si,BUL_B
    loop .slot
    ret
.free:
    mov byte [si+S_ON],1
    mov al,[ring]
    mov [si+S_I],al
    mov bx,2*64
    mov cx,[ix]                 ; the guns bank with the ship
    sar cx,1
    sar cx,1
    sar cx,1
    test byte [gun],1
    jnz .right
    neg bx
    neg cx
.right:
    add bx,[mx]
    neg cx
    add cx,[my]
    mov [si+S_X],bx
    mov [si+S_Y],cx
    mov ax,bx
    call column
    mov [si+S_COL],al
    mov ax,cx
    call height8
    mov [si+S_H],al
    mov bp,[dist]
    add bp,SHIPZ+4*64
    mov [si+S_Z],bp
    sub cx,64
    xor ax,ax
    mov dl,13
    call puff
    inc byte [gun]
    mov byte [flash],2
    mov ax,1
    jmp sfx

bullets_step:
    mov si,bullets-BUL_B
    mov cx,BUL_N+1
.next:                          ; CH = 0
    add si,BUL_B
    cmp [si+S_ON],ch
    loope .next
    jcxz .done
    mov ax,[si+S_Z]
    add ax,683                  ; uz a step, over the ground
    mov [si+S_Z],ax
    sub ax,[dist]
    cmp ax,512*64
    jae .gone                   ; unsigned: past the horizon
    cmp word [si+S_Y],-32*64
    jge .ground
    push cx
    call shot_air
    pop cx
    jmp .next
.done:
    ret
.ground:
    push cx
    mov al,[si+S_COL]
    xor ah,ah
    mov di,ax
    mov ch,[si+S_H]
    call shot_rows.row
    pop cx
    jnc .next
    push cx
    push si
    push ax
    mov bx,[si+S_X]
    mov cx,[si+S_Y]
    mov bp,[si+S_Z]
    mov ax,2*64
    mov dl,5
    call puff
    pop ax
    mov si,[hit_at]
    call crater
    pop si
    pop cx
.gone:
    mov byte [si+S_ON],0
    jmp .next

; shot_air - SI = bullet against every foe it has reached.
shot_air:
    mov cx,[foe_top]
    jcxz .none
    mov di,si                   ; DI = the bullet, SI = the foe
    mov si,foes
    mov bx,[di+S_Z]
    dec bx
.foe:
    mov ax,bx                   ; neither moves sideways: test as it passes
    sub ax,[si+E_Z]
    cmp ax,683                  ; less one, so 1 to 683 away
    jb .near
    add si,FOE_B
    loop .foe
    mov si,di
    ret
.near:
    cmp byte [si+E_ON],0
    je .next
    mov ax,[di+S_X]
    mov dx,[di+S_Y]
    call near_foe
    jnc .next
    mov byte [di+S_ON],0
    push cx
    push si
    push di
    mov bx,ax
    mov cx,dx
    mov bp,[si+E_Z]
    mov ax,2*64
    xor dl,dl
    call puff
    pop di
    pop si
    pop cx
    cmp word [si+F_E],0
    jle .again
    sub word [si+F_E],10
    jg .chip
    call destroy
    jmp .again
.chip:
    inc word [score]
.again:
    mov bx,[di+S_Z]
    dec bx
.next:
    add si,FOE_B
    loop .foe
    mov si,di
.none:
    ret

; destroy - SI = a foe just killed: the blast and its fifth. Keeps CX, SI, DI.
destroy:
    push cx
    mov bx,[si+E_X]
    mov cx,[si+E_Y]
    mov bp,[si+E_Z]
    call blast
    mov ax,[si+F_F]
    xor dx,dx
    mov cx,5
    div cx
    add [score],ax
    pop cx
    ret

; shot_rows - SI = shot over land: test the rows it has passed since the
; last step, from [S_I]; NZ is past them all. CF = 1 a hit: AL = height,
; AH = 1/2, [hit_at], [hit_i].
shot_rows:
    mov ax,[si+S_X]
    call column
    mov di,ax
    mov ax,[si+S_Y]
    call height8
    mov ch,al
.row:
    mov al,[si+S_I]
    cmp al,NZ
    jae .clear
    xor ah,ah
    mov bx,ax
    shl bx,1
    mov dx,[si+S_Z]
    sub dx,[row_z+bx]
    jle .clear
    mov bx,[row_ofs+bx]
    add bx,di
    cmp ch,[bx+C_TOP]           ; most rows are clear air
    jb .test
    cmp ch,[bx+C_BTOP]
    jb .test
.past:                          ; AL = the row
    inc ax
    cmp al,NZ
    jb .in
    xor al,al
.in:
    cmp al,[ring]
    jne .set
    mov al,NZ
.set:
    mov [si+S_I],al
    jmp .row
.clear:
    clc
    ret
.test:
    mov [hit_i],al
    push si
    mov si,bx
    mov al,ch
    call hit_cell
    mov [hit_at],si
    pop si
    jnz .hit
    mov al,[hit_i]
    jmp .past
.hit:
    stc
    ret

missile:
    mov si,missiles
    mov cx,MSL_N
.slot:
    cmp byte [si+S_ON],0
    je .free
    add si,MSL_B
    loop .slot
    ret
.free:
    mov byte [si+S_ON],1
    mov al,[ring]
    mov [si+S_I],al
    mov bx,64
    mov ax,11                   ; 1/6 sideways
    test byte [tube],1
    jnz .right
    neg bx
    neg ax
.right:
    mov [si+S_VX],ax
    add bx,[mx]
    mov [si+S_X],bx
    mov ax,[my]
    mov [si+S_Y],ax
    mov word [si+S_VY],11
    mov word [si+S_VZ],128      ; 1/1024
    mov ax,[dist]
    add ax,SHIPZ
    mov [si+S_Z],ax
    mov ax,[target]
    mov [si+M_T],ax
    or ax,ax
    jz .fired
    mov bx,[target_x]
    mov [si+M_TX],bx
    mov bx,[target_y]
    mov [si+M_TY],bx
    mov bx,[target_d]
    mov [si+M_TZ],bx
.fired:
    inc byte [tube]
    mov ax,2
    jmp sfx

missiles_step:
    mov si,missiles
    mov word [loop_n],MSL_N
.shot:
    cmp byte [si+S_ON],0
    jne .fly
.next:
    add si,MSL_B
    dec word [loop_n]
    jnz .shot
    ret
.fly:
    mov di,[si+M_T]
    cmp di,1
    jbe .steer                  ; no target, or a place on the ground
    cmp byte [di+E_ON],0
    jne .follow
    mov word [si+M_T],0         ; it has gone: fly on
    jmp .steer
.follow:
    mov ax,[di+E_X]
    mov [si+M_TX],ax
    mov ax,[di+E_Y]
    mov [si+M_TY],ax
    mov ax,[di+E_Z]
    mov [si+M_TZ],ax
.steer:
    mov ax,[si+S_VX]
    mov bx,[si+S_VY]
    cmp word [si+M_T],0
    je .move
    cmp di,1
    je .home
    cmp byte [di+E_KIND],0      ; only a lock homes
    je .move
.home:
    mov ax,[si+M_TX]
    sub ax,[si+S_X]
    call .pull
    add ax,[si+S_VX]
    mov bx,ax
    mov ax,[si+M_TY]
    sub ax,[si+S_Y]
    call .pull
    add ax,[si+S_VY]
    xchg ax,bx
.move:
    add [si+S_X],ax
    add [si+S_Y],bx
    mov ax,[si+S_VZ]
    mov cl,4
    shr ax,cl
    mov [msl_v],ax
    add ax,[d_step]
    add [si+S_Z],ax
    mov ax,[si+S_VZ]            ; vz *= 1.05
    mov dx,3277
    mul dx
    add [si+S_VZ],dx
    cmp word [si+S_VZ],512
    jb .strike
    test byte [t],2
    jnz .strike
    mov al,[smoke_mask]
    test [now],al
    jnz .strike
    push si
    mov bx,[si+S_X]
    mov cx,[si+S_Y]
    mov bp,[si+S_Z]
    sub bp,2*64
    call rnd
    mov dl,7
    and al,1
    sub dl,al
    mov ax,64
    call puff
    pop si
.strike:
    mov ax,[si+S_Z]
    sub ax,[dist]
    cmp ax,512*64
    jae .gone
    cmp word [si+S_Y],-32*64
    jge .ground
    mov di,[si+M_T]
    cmp di,1
    jbe .next
    mov ax,[di+E_Z]
    sub ax,[si+S_Z]
    jns .ahead
    neg ax
.ahead:
    cmp ax,[msl_v]
    jae .next
    mov ax,[si+S_X]
    mov dx,[si+S_Y]
    xchg si,di
    call near_foe
    xchg si,di
    jnc .next
    mov byte [si+S_ON],0
    push si
    mov si,di
    mov ax,[si+F_E]
    or ax,ax
    jle .spent
    sub ax,50
    mov [si+F_E],ax
    jg .spent
    call destroy
    jmp .struck
.spent:
    mov bx,[si+E_X]
    mov cx,[si+E_Y]
    mov bp,[si+E_Z]
    call blast
.struck:
    pop si
    jmp .next
.ground:
    mov al,[ring]               ; it sinks: rows behind it count again
    mov [si+S_I],al
    call shot_rows
    jnc .next
    push si
    push ax
    mov bx,[si+S_X]
    mov cx,[si+S_Y]
    mov bp,[si+S_Z]
    call blast
    pop ax
    mov si,[hit_at]
    call crater
    pop si
.gone:
    mov byte [si+S_ON],0
    jmp .next
.pull:                          ; AX = offset * vz / 32
    imul word [si+S_VZ]
    mov al,ah
    mov ah,dl
    mov dl,dh
    sar dl,1                    ; >> 15 in all
    rcr ax,1
    push cx
    mov cl,6
    sar ax,cl
    pop cx
    ret

; The laser beam of doom: both triggers.
beam_step:
    cmp byte [beam],0
    je .out
    cmp byte [energy],0
    je .out
    mov ax,[t]
    sub ax,[beam_t]
    test al,63
    jnz .burn
    dec byte [energy]
    jz .spent
.burn:
    cmp word [target_z],0FFFFh
    je .out
    cmp word [my],-32*64
    jge .ground
    mov si,foes
    mov cx,FOE_N
.foe:
    cmp byte [si+E_ON],0
    je .next
    cmp word [si+F_E],0
    jle .next
    mov ax,[si+E_Z]
    sub ax,[dist]
    sub ax,683
    cmp ax,[target_z]
    jge .next
    mov ax,[mx]
    mov dx,[my]
    call near_foe
    jnc .next
    mov word [si+F_E],0
    call destroy
.next:
    add si,FOE_B
    loop .foe
.out:
    ret
.spent:
    jmp dead
.ground:
    mov bx,[mx]
    mov cx,[my]
    mov bp,[target_d]
    add bp,683
    mov ax,2*64
    xor dl,dl
    call puff
    mov ax,[mx]
    call column
    mov bx,ax
    mov al,[aim_i]
    mov [hit_i],al
    call row_ptr
    add si,bx
    mov al,[aim_h]
    call hit_cell
    jz .out
    jmp crater

; --- bonuses --------------------------------------------------------------------------
add_opt:
    mov ax,NX-6
    call rndn
    add ax,3
    mov di,ax
    mov al,[new_row]
    call row_ptr
    add si,di
    mov al,[si+C_TOP]
    cmp al,32                   ; only over land above y = 16
    jbe .none
    mov si,opts
    mov cx,OPT_N
.slot:
    cmp byte [si+E_ON],0
    je .free
    add si,OPT_B
    loop .slot
.none:
    ret
.free:
    mov byte [si+E_ON],1
    ; y - y%8 - 12: 6 to 14 above the ground, on the 8-unit grid
    add al,15
    and al,0F0h
    xor ah,ah
    add ax,24
    mov cl,5
    shl ax,cl
    neg ax
    add ax,32*64
    mov [si+E_Y],ax
    mov ax,di
    mov [si+E_J],al
    sub ax,NX/2
    mov cl,9
    shl ax,cl
    add ax,4*64
    mov [si+E_X],ax
    mov bl,[new_row]
    mov [si+E_I],bl
    xor bh,bh
    shl bx,1
    mov ax,[row_z+bx]
    mov [si+E_Z],ax
    mov ax,3
    call rndn
    mov [si+E_KIND],al
    mov al,[si+E_I]
    mov bl,[si+E_J]
    mov cl,K_OPT
    jmp flag_cell

bonus_step:
    mov si,opts-OPT_B
    mov cx,OPT_N+1
.scan:                          ; CH = 0
    add si,OPT_B
    cmp [si+E_ON],ch
    loope .scan
    or cx,cx
    jnz .live
    ret
.live:
    mov ax,[si+E_X]
    sub ax,[mx]
    add ax,4*64-1
    cmp ax,8*64-1
    jae .next
    mov ax,[si+E_Y]
    sub ax,[my]
    add ax,4*64-1
    cmp ax,8*64-1
    jae .next
    mov ax,[si+E_Z]
    sub ax,[dist]
    mov [target_z],ax
    sub ax,SHIPZ-2*64+1
    cmp ax,4*64-1
    jae .next
    mov word [target_z],0FFFFh
    mov byte [si+E_ON],0
    push cx
    push si
    mov bl,[si+E_KIND]
    mov al,[si+E_I]
    mov dl,[si+E_J]
    call row_ptr
    xor dh,dh
    add si,dx
    and byte [si],~K_OPT & 255
    cmp bl,2
    je .bomb
    mov ax,7
    call sfx
    cmp byte [energy],0
    je .taken
    cmp byte [energy],245
    ja .taken
    add byte [energy],10
    jmp .taken
.bomb:
    mov ax,13
    call sfx
    mov si,foes
    mov cx,FOE_N
.foe:
    cmp byte [si+E_ON],0
    je .nofoe
    mov word [si+F_E],0
    call destroy
.nofoe:
    add si,FOE_B
    loop .foe
.taken:
    pop si
    pop cx
.next:
    jmp .scan

; --- the stick ---------------------------------------------------------------------------
; [pad]: the cart's buttons, B_* bits.
B_LEFT  equ 1
B_RIGHT equ 2
B_UP    equ 4
B_DOWN  equ 8
B_O     equ 16                  ; missile
B_X     equ 32                  ; guns
input:
    cmp byte [mouse_on],0
    je .keys
    call mouse_steer
    jmp .placed
.keys:
    mov ah,[pad]
    cmp byte [invert],0
    je .upright
    mov al,ah                   ; swap up and down
    and ah,~(B_UP | B_DOWN) & 255
    test al,B_UP
    jz .noup
    or ah,B_DOWN
.noup:
    test al,B_DOWN
    jz .upright
    or ah,B_UP
.upright:
    mov bx,[ix]
    test ah,B_LEFT
    jz .noleft
    cmp bx,4*64
    jge .noleft
    add bx,16
.noleft:
    test ah,B_RIGHT
    jz .noright
    cmp bx,-4*64
    jle .noright
    sub bx,16
.noright:
    mov dx,[iy]
    test ah,B_DOWN
    jz .nodown
    cmp dx,4*64
    jge .nodown
    add dx,16
.nodown:
    test ah,B_UP
    jz .noupper
    cmp dx,-4*64
    jle .noupper
    sub dx,16
.noupper:
    ; the drift dies away, and faster near an edge
    or bx,bx
    jle .xneg
    sub bx,8
    cmp bx,64
    jle .xneg
    cmp word [sx],XMAX-24*64
    jle .xneg
    sub bx,32
.xneg:
    or bx,bx
    jge .xpos
    add bx,8
    cmp bx,-64
    jge .xpos
    cmp word [sx],24*64-XMAX
    jge .xpos
    add bx,32
.xpos:
    or dx,dx
    jle .yneg
    sub dx,8
    cmp dx,64
    jle .yneg
    cmp word [sy],YMAX-24*64
    jle .yneg
    sub dx,32
.yneg:
    or dx,dx
    jge .ypos
    add dx,8
    cmp dx,-64
    jge .ypos
    cmp word [sy],0
    jge .ypos
    add dx,32
.ypos:
    lea ax,[bx+7]
    cmp ax,14
    ja .xsome
    xor bx,bx
.xsome:
    mov ax,dx
    add ax,7
    cmp ax,14
    ja .ysome
    xor dx,dx
.ysome:
    mov ax,[sx]
    add ax,bx
    cmp ax,XMAX
    jge .xstop
    cmp ax,-XMAX
    jle .xstop
    mov [sx],ax
    jmp .xdone
.xstop:
    xor bx,bx
.xdone:
    mov ax,[sy]
    add ax,dx
    cmp ax,YMAX
    jge .ystop
    cmp ax,-24*64
    jle .ystop
    mov [sy],ax
    jmp .ydone
.ystop:
    xor dx,dx
.ydone:
    mov [ix],bx
    mov [iy],dx
.placed:
    mov ax,[sx]
    neg ax
    mov [mx],ax
    mov ax,[sy]
    neg ax
    mov [my],ax
    cmp byte [energy],0
    jne .trigger
    mov byte [beam],0
    ret
.trigger:
    mov al,[pad]
    and al,B_O | B_X
    cmp al,B_O
    jne .notube
    test byte [tube_t],31
    jnz .loading
    call missile
.loading:
    inc byte [tube_t]
    jmp .guns
.notube:
    mov byte [tube_t],0
.guns:
    mov al,[pad]
    and al,B_O | B_X
    cmp al,B_X
    jne .noguns
    dec byte [gun_t]
    jns .doom
    mov byte [gun_t],2
    call fire
    jmp .doom
.noguns:
    mov byte [gun_t],0
.doom:
    mov al,[pad]
    and al,B_O | B_X
    cmp al,B_O | B_X
    mov al,0
    jne .beamed
    inc al
    cmp byte [beam],0
    jne .beamed
    mov dx,[t]
    mov [beam_t],dx
    dec byte [energy]
    jnz .beamed
    mov byte [beam],0
    jmp dead
.beamed:
    mov [beam],al
    ret

; The cart's mouse: the ship follows the pointer through an average of
; eight positions. [mouse_x], [mouse_y] = 0..127.
mouse_steer:
    mov si,trail_x+12
    mov cx,7
.shift:
    mov ax,[si]
    mov [si+2],ax
    mov ax,[si+16]
    mov [si+18],ax
    dec si
    dec si
    loop .shift
    mov ax,[mouse_x]            ; * 2.125
    mov bx,ax
    mov cl,7
    shl ax,cl
    mov cl,3
    shl bx,cl
    add ax,bx
    mov [trail_x],ax
    mov ax,[mouse_y]            ; * 1.75
    mov bx,ax
    mov cl,7
    shl ax,cl
    mov cl,4
    shl bx,cl
    sub ax,bx
    mov [trail_y],ax
    mov si,trail_x
    call .mean
    mov bx,XMAX
    sub bx,ax
    mov [sx],bx
    mov si,trail_y
    call .mean
    mov bx,YMAX
    sub bx,ax
    mov [sy],bx
    mov ax,[trail_x+14]
    sub ax,[trail_x]
    mov cl,5
    sar ax,cl
    mov [ix],ax
    mov ax,[trail_y+14]
    sub ax,[trail_y]
    dec cl
    sar ax,cl
    mov [iy],ax
    ret
.mean:
    xor ax,ax
    xor dx,dx
    mov cx,8
.sum:
    add ax,[si]
    adc dx,0
    inc si
    inc si
    loop .sum
    shr dx,1
    rcr ax,1
    shr dx,1
    rcr ax,1
    shr dx,1
    rcr ax,1
    ret
