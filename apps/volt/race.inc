; Volt Rally simulation. One fixed 18.2 Hz step, regardless of presentation.
; DS = package. Entry points preserve BP, DS, ES, SP. No API or video calls.
; Objects 0..3 = cars, 4 = rocket. Centers in logical pixels, +x east.
; Heading increases clockwise in sixteenths of a turn. Hidden rocket x = 0.
; Publish simultaneous events without issuing calls from physics.
FX_BUMP equ 1
FX_FIRE equ 2
FX_LAP  equ 4
FX_HIT  equ 8
FX_JUMP equ 16
FX_LAND equ 32
FX_WALL equ 64

race_init:
    xor ax,ax
    mov bx,vr_clear
.zero:
    mov [bx],al
    inc bx
    cmp bx,vr_end
    jb .zero
    ; The same eastbound grid and finish stripe on all maps.
    mov word [sx],300
    mov word [sx+2],300
    mov word [sx+4],272
    mov word [sx+6],272
    mov word [sy],101
    mov word [sy+2],123
    mov word [sy+4],101
    mov word [sy+6],123
    xor bx,bx
    mov bl,[model]
    mov al,[top_speed+bx]
    mov [vr_max],al
    mov al,[pickup+bx]
    mov [vr_accel],al
    mov al,[rough+bx]
    mov [vr_rough],al
    mov byte [place],1
    mov byte [ammo],5
    mov word [lap],0101h
    mov word [lap+2],0101h
    xor bx,bx
    mov bl,[course]
    cmp bl,4
    jne .builtin
    mov word [vr_path],course_path
    mov word [vr_map],vr_cells
    push es
    push ds
    pop es
    push ds
    mov ds,[course_data]
    mov si,512
    mov di,vr_cells
    mov cx,3072
    cld
    rep movsw
    pop ds
    pop es
    ret
.builtin:
    shl bx,1
    mov ax,[vr_paths+bx]
    mov [vr_path],ax
    ; Only one level is live. Its decoded tiles feed the camera and
    ; tyre grip. DS and ES are different on entry, including on mega.
    mov si,[world_maps+bx]
%ifdef CGA_BUFFER
    sub si,map0
    push es
    push ds
    pop es
    push ds
    mov ds,[bank_seg]
    jmp unpack_cells.decode
%endif
unpack_cells:
    push es
    push ds
    pop es
    push ds
.decode:
    cld
    mov di,vr_cells
    mov [es:vr_map],di
    xor cx,cx
.token:
    lodsb
    or al,al
    jz .ready
    js .copy
    mov cl,al
    rep movsb
    jmp .token
.copy:
    sub al,124
    mov cl,al
    lodsw
    push si
    add ax,vr_cells
    mov si,ax
    ; Back references always read the decoded prefix, even when the
    ; input stream is in the CGA map bank.
    push ds
    push es
    pop ds
    rep movsb
    pop ds
    pop si
    jmp .token
.ready:
    pop ds
    pop es
    ret

race_tick:
    cmp byte [finished],0
    jne .done
    mov byte [sfx],0
    inc byte [vr_clock]
    xor si,si
    xor di,di
.car:
    call vr_drive
    call vr_gate
    inc si
    add di,2
    cmp si,4
    jb .car
    cmp byte [vr_bump],0
    je .combat
    dec byte [vr_bump]
.combat:
    call vr_combat
    ; Compare completed laps and ordered gates, then distance to the next
    ; target. Finishers stay ahead even as they drive a cooldown lap.
    mov byte [place],1
    mov si,3
.rank:
    mov al,[lap+si]
    cmp al,[lap]
    ja .ahead
    jb .behind
    cmp al,4
    je .ahead
    mov al,[vr_next+si]
    cmp al,[vr_next]
    ja .ahead
    jb .behind
    mov bx,si
    shl bx,1
    mov ax,[vr_dist+bx]
    cmp ax,[vr_dist]
    jae .behind
.ahead:
    inc byte [place]
.behind:
    dec si
    jnz .rank
    cmp byte [lap],4
    jb .done
    dec byte [lap]
    mov byte [finished],1
.done:
    ret

; SI = car, DI = twice car. Gates are visited in order, including both
; sides of the hairpin. The final gate requires an eastbound crossing.
vr_target:
    xor bx,bx
    mov bl,[vr_next+si]
    add bx,[vr_path]
    mov ax,[bx]
    ; A pair of gates can span two separate paths. Only external gate
    ; pointers can match this interval. Odd rivals take the western line.
    mov dx,bx
    sub dx,[fork_gate]
    cmp dx,4
    ja .chosen
    test si,1
    jnz .west
    or si,si
    jnz .chosen
    test byte [controls],32
    jnz .chosen
    mov dx,ax
    add dx,[fork_x]
    shr dx,1
    cmp [sx],dx
    jae .chosen
.west:
    mov ax,[fork_x]
.chosen:
    mov dx,[bx+2]
    sub ax,[sx+di]
    sub dx,[sy+di]
    ret

vr_gate:
    call vr_target
    mov cx,ax
    or ax,ax
    jns .posx
    neg ax
.posx:
    or dx,dx
    jns .posy
    neg dx
.posy:
    mov [vr_dist+di],ax
    add [vr_dist+di],dx
    cmp word [bx+4],0
    je .line
    mov cx,42
    or si,si
    jnz .narrow
    test byte [controls],32
    jz .gate
.narrow:
    mov cx,16
.gate:
    cmp ax,cx
    ja .ret
    cmp dx,cx
    ja .ret
    add byte [vr_next+si],4
.ret:
    ret
.line:
    cmp dx,40
    ja .ret
    or cx,cx
    jg .ret
    cmp word [vr_before+di],320
    jae .ret
    cmp byte [lap+si],4
    je .again
    inc byte [lap+si]
.again:
    mov byte [vr_next+si],0
    or si,si
    jnz .ret
    mov byte [ammo],5
    or byte [sfx],FX_LAP
    ret

vr_drive:
    mov ax,[sx+di]
    mov [vr_before+di],ax
    cmp byte [altitude+si],0
    jne .air
    cmp byte [vr_stun+si],0
    je .active
    dec byte [vr_stun+si]
    ret
    ; Preserve takeoff velocity and heading in flight. The launch impulse
    ; varies with speed. Gravity takes half a pixel/tick off it each step.
.air:
    call vr_flight
    or si,si
    jnz .ai_flight
    cmp byte [altitude],0
    jne .flying
    or byte [sfx],FX_LAND
.flying:
    mov ax,[vr_vx]
    mov dx,[vr_vy]
    jmp .go
.ai_flight:
    jmp .move
.active:
    or si,si
    jnz .auto
    mov al,[controls]
    test al,32
    jnz .auto
    ; A tap can fall on the locked step between two steering inputs.
    ; Keep the rear loose for that step and the next three, so the
    ; driver can get back on the throttle before finishing the turn.
    cmp byte [vr_loose],0
    je .arm
    dec byte [vr_loose]
.arm:
    mov ah,al
    and ah,12
    jz .steer
    cmp ah,12
    jne .braking
    xor ah,ah
    jmp .steer
.braking:
    test al,2
    jz .steer
    cmp byte [vr_speed],48
    jb .steer
    mov byte [vr_loose],4
.steer:
    cmp byte [vr_lock],0
    je .turn
    dec byte [vr_lock]
    jmp .pedals
.turn:
    or ah,ah
    jz .pedals
    mov byte [vr_lock],1
    mov ah,1
    test al,4
    jz .rotate
    neg ah
.rotate:
    add [heading],ah
    and byte [heading],15
    ; Slip = nose minus travel, in 1/64 turns. Rotating the body one
    ; sprite leaves the travel direction unchanged until the tyres bite.
    cmp byte [vr_loose],0
    je .catch
    shl ah,1
    shl ah,1
    mov dl,[vr_slip]
    add [vr_slip],ah
    or dl,dl
    jz .pedals
    xor dl,ah
    jns .pedals
.catch:
    ; Opposite lock catches the rear. Don't kick it out the other way.
    mov word [vr_drift],0
.pedals:
    test al,2
    jnz .brake
    test al,1
    jnz .gas
    test byte [vr_clock],1
    jnz .limit
    cmp byte [vr_speed],0
    je .limit
    dec byte [vr_speed]
    jmp .limit
.brake:
    sub byte [vr_speed],4
    jnc .limit
    mov byte [vr_speed],0
    jmp .limit
.auto:
    call vr_steer
.gas:
    mov al,[vr_max+si]
    cmp [vr_speed+si],al
    jae .limit
    mov ah,[vr_accel+si]
    add [vr_speed+si],ah
    cmp [vr_speed+si],al
    jbe .limit
    mov [vr_speed+si],al
.limit:
    ; Rendering and grip sample the very same 8x8 tile. Row*96 is
    ; (world_y & ~7) * 12, computed without MUL on the 8088.
    mov ax,[sy+di]
    and ax,0fff8h
    shl ax,1
    shl ax,1
    mov bx,ax
    shl ax,1
    add bx,ax
    add bx,[vr_map]
    mov ax,[sx+di]
    mov cl,3
    shr ax,cl
    add bx,ax
    mov al,[bx]
    or si,si
    jnz .surface
    mov [vr_surface],al
.surface:
    cmp al,113
    jb .move
    cmp al,120
    jae .pad
    mov al,[vr_rough+si]
    add al,16
    jmp .cap
.pad:
    cmp al,128
    jae .verge
    ; 3 px/tick is the minimum takeoff speed. Velocity is in quarters
    ; of a pixel, 8..13. The largest apex is 49/4 pixels.
    mov al,[vr_speed+si]
    cmp al,48
    jb .move
    shr al,cl
    add al,2
    mov [vr_lift+si],al
    call vr_flight
    or si,si
    jnz .move
    or byte [sfx],FX_JUMP
    jmp .move
.verge:
    mov al,[vr_rough+si]
.cap:
    cmp [vr_speed+si],al
    jbe .move
    mov [vr_speed+si],al
.move:
    mov cl,[vr_speed+si]
    or si,si
    jnz .rival
    cmp word [vr_drift],0
    je .normal
    cmp byte [vr_surface],113
    jae .grip
    cmp cl,40
    jb .grip
    ; With the wheel straight, let any remaining slip run out even
    ; after the turn-in window closes. New steering then has full grip.
    mov al,[vr_slip]
    or al,al
    jz .normal
    ; Turn the *velocity* towards the nose by 5.625 degrees per step.
    ; Limit the gap to two sprites. Project the braked speed onto that
    ; bearing directly, so a slide can't add speed or stall at the apex.
    js .left
    dec al
    cmp al,8
    jle .project
    mov al,8
    jmp .project
.left:
    inc al
    cmp al,-8
    jge .project
    mov al,-8
.project:
    mov [vr_slip],al
    xor bx,bx
    mov bl,[heading]
    shl bl,1
    shl bl,1
    sub bl,al
    and bl,63
    mov al,[vr_slide_sin+bx]
    imul cl
    sar ax,1
    sar ax,1
    mov dx,ax
    mov al,[vr_slide_sin+16+bx]
    imul cl
    sar ax,1
    sar ax,1
    jmp .store
.rival:
    call vr_vector
    jmp .go
.grip:
    mov word [vr_drift],0
.normal:
    call vr_vector
    ; At normal grip shed half of the old velocity each tick. This
    ; also blends out the last of a slide and preserves takeoff inertia.
    or cl,cl
    jnz .blend
    ; At rest, discard residue. Arithmetic shifts alone keep -1 forever.
    mov [vr_vx],ax
    mov [vr_vy],dx
    ret
.blend:
    add ax,[vr_vx]
    sar ax,1
    add dx,[vr_vy]
    sar dx,1
.store:
    mov [vr_vx],ax
    mov [vr_vy],dx
.go:
    call vr_move
    jnc .done
    mov al,[vr_speed+si]
    mov byte [vr_speed+si],0
    or si,si
    jnz .done
    cmp al,8                     ; ignore pushing against a wall
    jb .stop
    or byte [sfx],FX_WALL
.stop:
    mov word [vr_drift],0
    mov word [vr_vx],0
    mov word [vr_vy],0
.done:
    ret

vr_flight:
    mov al,[vr_lift+si]
    sub byte [vr_lift+si],2
    add al,[vr_z+si]
    jg .above
    xor al,al
.above:
    mov [vr_z+si],al
    shr al,1
    shr al,1
    mov [altitude+si],al
    ret

; Signed 8.8 displacement in AX,DX. The sprite extents always fit the playfield.
vr_vector:
    xor bx,bx
    mov bl,[heading+si]
    mov al,[vr_sin+bx]
    imul cl
    mov dx,ax
    mov al,[vr_sin+4+bx]
    imul cl
    ret

vr_move:
    add [vr_fx+si],al
    mov al,ah
    cbw
    adc ax,[sx+di]
    cmp ax,16
    jb .edge
    cmp ax,751
    ja .edge
    mov [sx+di],ax
    add [vr_fy+si],dl
    mov al,dh
    cbw
    adc ax,[sy+di]
    cmp ax,36
    jb .edge
    cmp ax,495
    ja .edge
    cmp byte [course],4
    jne .ok
    cmp si,4
    je .ok
    ; The quay is two cells wide. The 16-pixel world inset above
    ; makes all four lookups safe. Rockets can cross the rail.
    push ax
    mov bx,[sx+di]
    mov cl,3
    shr bx,cl
    and ax,-8
    mov cx,12
    mul cx
    add bx,ax
    add bx,[vr_map]
    pop ax
    cmp byte [bx],128
    jb .ok
    cmp byte [bx-2],128
    jb .ok
    cmp byte [bx+2],128
    jb .ok
    cmp byte [bx-192],128
    jb .ok
    cmp byte [bx+192],128
    jb .ok
    mov ax,[vr_before+di]
    mov [sx+di],ax
    stc
    ret
.ok:
    mov [sy+di],ax
    clc
    ret
.edge:
    stc
    ret

; Aim along one of sixteen headings. Delay changing aim until near each apex,
; independently of the wider gates used for scoring. Each driver has a
; lane offset to keep the cars from converging into one sprite.
vr_steer:
    call vr_target
    cmp word [bx+4],0
    jne .offset
    add ax,16
.offset:
    add dx,[vr_lane+di]
    xor cx,cx
    or ax,ax
    jns .east
    neg ax
    or cl,1
.east:
    or dx,dx
    jns .south
    neg dx
    or cl,2
.south:
    cmp ax,dx
    jae .wide
    xchg ax,dx
    or cl,4
.wide:
    mov bx,cx
    ; Ratio of small:large determines the nearest 22.5 degree spoke.
    mov cl,3
    shl dx,cl
    mov cx,ax
    shl ax,1
    add ax,cx
    shl ax,1
    cmp dx,ax
    jae .diag
    shr ax,1
    shr ax,1
    cmp dx,ax
    jb .set
    add bx,8
    jmp .set
.diag:
    add bx,16
.set:
    mov al,[vr_spoke+bx]
    mov [heading+si],al
    ret

; Contact within a car length costs the faster car speed. A bolt hits
; one rival, stopping it for just over a second. Hold fire to repeat.
vr_combat:
    cmp word [sx+8],0
    jne .fly
    cmp byte [altitude],0
    jne .bumper
    test byte [controls],16
    jz .bumper
    cmp byte [ammo],0
    je .bumper
    dec byte [ammo]
    or byte [sfx],FX_FIRE
    mov ax,[sx]
    mov [sx+8],ax
    mov ax,[sy]
    mov [sy+8],ax
    mov al,[heading]
    mov [heading+4],al
    mov byte [vr_range],21
.fly:
    dec byte [vr_range]
    jz .expire
    mov si,4
    mov di,8
    mov cl,124
    call vr_vector
    call vr_move
    jnc .bumper
.expire:
    mov word [sx+8],0
.bumper:
    mov si,3
    mov di,6
.rival:
    cmp byte [altitude+si],0
    jne .next
    cmp byte [vr_stun+si],0
    jne .next
    cmp word [sx+8],0
    je .body
    mov bx,8
    call vr_touch
    ja .body
    mov byte [vr_stun+si],22
    mov byte [vr_speed+si],0
    mov word [sx+8],0
    or byte [sfx],FX_HIT
    jmp .next
.body:
    cmp byte [altitude],0
    jne .next
    cmp byte [vr_bump],0
    jne .next
    xor bx,bx
    call vr_touch
    ja .next
    mov byte [vr_bump],16
    or byte [sfx],FX_BUMP
    mov al,[vr_speed+si]
    cmp al,[vr_speed]
    ja .slow_ai
    cmp byte [vr_speed],8
    jbe .next
    mov byte [vr_speed],8
    mov word [vr_drift],0
    jmp .next
.slow_ai:
    cmp al,8
    jbe .next
    mov byte [vr_speed+si],8
.next:
    sub di,2
    dec si
    jnz .rival
    ret
vr_touch:
    mov ax,[sx+bx]
    sub ax,[sx+di]
    add ax,12
    cmp ax,24
    ja .ret
    mov ax,[sy+bx]
    sub ax,[sy+di]
    add ax,10
    cmp ax,20
.ret:
    ret

; round(64 * sin(2*pi*i/64)), plus one quarter for cosine. Two
; shifts return the product with 4.4 speed to 8.8 displacement.
vr_slide_sin db 0,6,12,19,24,30,36,41,45,49,53,56,59,61,63,64
             db 64,64,63,61,59,56,53,49,45,41,36,30,24,19,12,6
             db 0,-6,-12,-19,-24,-30,-36,-41,-45,-49,-53,-56,-59,-61,-63,-64
             db -64,-64,-63,-61,-59,-56,-53,-49,-45,-41,-36,-30,-24,-19,-12,-6
             db 0,6,12,19,24,30,36,41,45,49,53,56,59,61,63,64
vr_sin db 0,6,11,15,16,15,11,6,0,-6,-11,-15,-16,-15,-11,-6,0,6,11,15
vr_spoke db 0,8,0,8,4,4,12,12
         db 1,7,15,9,3,5,13,11
         db 2,6,14,10,2,6,14,10
vr_lane dw -10,10,-4,4
; Player tune in slot zero. The opposition retains its pace on all courses.
course_data dw 0
fork_gate dw 0
fork_x dw 0
course_path times 41 dw 0
model db 0
top_speed db 90,95,92,89,93,88,80,82
pickup    db  3, 2, 3, 4, 3, 4, 4, 3
rough     db 16,12,14,14,12,20,36,34
vr_max   db 90,78,74,70
vr_accel db 3,3,3,3
vr_rough db 16,16,16,16
%ifndef CGA_BUFFER
%include "volt/art/world.inc"
%endif

vr_clear:
sx times 5 dw 0
sy times 5 dw 0
heading times 5 db 0
lap times 4 db 0
place db 0
ammo db 0
finished db 0
sfx db 0
vr_surface db 0
vr_clock db 0
vr_bump db 0
vr_lock db 0
vr_drift:                        ; clear both bytes together on grip recovery
vr_loose db 0                    ; ticks accepting further rotation
vr_slip db 0                     ; signed nose lead, -8..8 after grip
vr_speed times 4 db 0
vr_next times 4 db 0
vr_stun times 4 db 0
vr_z times 4 db 0
vr_lift times 4 db 0
altitude times 5 db 0
vr_fx times 5 db 0
vr_fy times 5 db 0
vr_dist times 4 dw 0
vr_before times 4 dw 0
vr_range db 0
vr_path dw 0
vr_map dw 0
vr_vx dw 0
vr_vy dw 0
vr_end:
VR_CELLS_BYTES equ 96*64
