; Two packed 768 x 256 views of the course, two pixels apart.
; Keep the detail of the vehicles and HUD in both CGA scanline banks.
; If either allocation fails the regular hardware scroll remains usable.
road_banks dw 0,0
road_detail db 0
road_fine db 0
road_claim:
    xor si,si
.next:
    mov ax,49152/16
    mov bl,MEMP_CLAIM | MEMP_CPU
    call OSAPI_MEM_P
    jc road_release
    mov [road_banks+si],dx
    mov ax,road_moved
    call OSAPI_MEM_MOVABLE
    add si,2
    cmp si,4
    jb .next
    ret
road_moved:
    cmp bx,[road_banks]
    jne .second
    mov [road_banks],dx
    ret
.second:
    mov [road_banks+2],dx
    ret
road_release:
    mov si,2
.next:
    mov dx,[road_banks+si]
    or dx,dx
    jz .skip
    call OSAPI_MEM_FREE
    mov word [road_banks+si],0
.skip:
    sub si,2
    jnc .next
    ret

road_build:
    mov byte [road_fine],0
    cmp word [road_banks+2],0
    je .done
    cmp byte [road_detail],0
    jne .done
    inc byte [road_fine]
    push es
    mov es,[road_banks]
    xor di,di
    mov bx,[vr_map]
    mov dx,64
.row:
    mov cx,96
.tile:
    xor ax,ax
    mov al,[bx]
    inc bx
    shl ax,1
    shl ax,1
    shl ax,1
    shl ax,1
    mov si,ax
%assign J 0
%rep 4
    mov ax,[vp_tiles+si+J*4]
    or ax,[vp_tiles+si+J*4+2]
    mov [es:di+J*192],ax
%assign J J+1
%endrep
    add di,2
    loop .tile
    add di,576
    dec dx
    jnz .row
    ; Shift by a nibble across byte boundaries. The shifted viewport
    ; ends at x=766 at most, so the last two pixels are never sampled.
    mov es,[road_banks+2]
    push ds
    mov ds,[road_banks]
    xor si,si
    xor di,di
    mov cx,49151
    lodsb
    mov ah,al
.shift:
    lodsb
    mov dl,al
    xchg al,ah
%rep 4
    rol ax,1
%endrep
    ; The high nibble from the next byte wrapped into the low nibble.
    stosb
    mov ah,dl
    loop .shift
    pop ds
    pop es
    xor ax,ax
    mov di,8192+320
    mov cx,3840
    rep stosw
    mov word [road_end],road_old
    mov word [cam_x],-1
    mov word [cam_y],-1
    mov byte [road_status],0
.done:
    ret
road_old times 10 dw 0
road_end dw road_old

; Round the target before clamping. Leave the viewport free to
; catch up on slower machines if it gets more than a car behind.
%macro ROAD_AXIS 1
    cmp word [%1],-1
    je %%place
    mov dx,ax
    sub dx,[%1]
    cmp dx,6
    jle %%left
    mov ax,[%1]
    add ax,6
    cmp dx,20
    jle %%place
    add ax,2
    jmp %%place
%%left:
    cmp dx,-6
    jge %%place
    mov ax,[%1]
    sub ax,6
    cmp dx,-20
    jge %%place
    sub ax,2
%%place:
    mov [%1],ax
%endmacro

road_follow:
    ; A busy frame should not make the next camera update twice as
    ; large. Close small gaps over several presentations.
    ; Round down on both axes. At center the car then occupies the
    ; same pre-shifted sprite position for both pixel parities.
    and ax,-2
    ROAD_AXIS cam_x
    mov [sprite_camera],ax
    CAMERA sy,104,1,312,road_target
    and ax,-2
    ROAD_AXIS cam_y
    mov word [active],cache
    mov ax,[cam_x]
    mov bx,ax
    and bx,2
    shr ax,1
    shr ax,1
    mov si,ax
    mov ax,[cam_y]
    add ax,8
    mov dx,96
    mul dx
    add si,ax
    mov [road_start],si
    mov ax,[road_banks+bx]
    mov [road_source],ax
    mov word [road_save],shadow
    mov si,road_old
    xor ax,ax
.erase:
    cmp si,[road_end]
    jae .done
    mov di,[si]
    add si,2
%assign J 0
%rep 10
%rep 3
    stosw
%endrep
    add di,74
%endrep
    jmp .erase
.done:
    mov word [road_end],road_old
    ret

road_target dw 0
road_status times 5 db 0
road_start dw 0
road_source dw 0
road_save dw 0

; Composite even lines into the packed course before scanning it out.
; The undo log uses the fallback renderer's otherwise idle shadow.
; Pop stamps in reverse order, since their rectangles can overlap.
road_show:
    mov si,[road_start]
    mov di,320
    push ds
    mov ds,[road_source]
    mov dx,12
.line:
%rep 8
    mov cx,40
    rep movsw
    add si,112
%endrep
    dec dx
    jnz .line
    pop ds
    push es
    mov es,[road_source]
    mov si,[road_save]
.restore:
    cmp si,shadow
    je .done
    mov cx,[si-2]
    mov ax,6
    mul cl
    sub si,ax
    sub si,4
    push si
    lodsw
    mov di,ax
.row:
    movsw
    movsw
    movsw
    add di,186
    loop .row
    pop si
    jmp .restore
.done:
    pop es
    ; The HUD has a fixed origin here. Only copy it on state changes.
    mov al,[phase]
    mov ah,[lap]
    mov dx,[place]              ; place and ammo
    mov cl,[altitude]
    cmp ax,[road_status]
    jne .hud
    cmp dx,[road_status+2]
    jne .hud
    cmp cl,[road_status+4]
    jne .hud
    ret
.hud:
    mov [road_status],ax
    mov [road_status+2],dx
    mov [road_status+4],cl
    jmp draw_hud

; Transparent top and bottom pairs in the common straight and
; shallow turn stamps. Keep the full rectangle for restoring damage.
road_trim db 2,1,0,0,0,0,0,1,2,1,0,0,0,0,0,1
road_stamp:
    mov di,[obj_x]
    add di,4
    shr di,1
    shr di,1
    shr di,1
    ; The small rocket and the shadow share a single alignment.
    pushf
    mov bx,ax
    xor cx,cx
    cmp ax,16
    jae .full
    mov cl,[road_trim+bx]
.full:
    popf
    push cx
    rcl ax,1
    cmp ax,32
    jb .aligned
    shr ax,1
    add ax,16
.aligned:
    shl di,1
    mov cx,360
    mul cx
    add ax,vp_cars
    mov si,ax
    pop cx
    mov ax,36
    mul cl
    add si,ax
    mov ax,[obj_y]
    add ax,cx
    add ax,cx
    push bp
    mov bp,[road_save]
    push ax
    mov bx,96
    mul bx
    add ax,di
    add ax,[road_start]
    sub ax,768
    mov [ds:bp],ax
    add bp,2
    pop ax
    mov bx,40
    mul bx
    add di,ax
    add di,8192
    mov bx,[road_end]
    mov ax,80
    mul cl
    neg ax
    add ax,di
    mov [bx],ax
    add word [road_end],2
    mov dl,[obj_tint]
    mov dh,dl
    shl cx,1
    neg cx
    add cx,10
    push cx
    push di
    mov di,[ds:bp-2]
.pair:
    mov es,[road_source]
%assign J 0
%rep 3
    mov bx,[es:di+J]
    mov [ds:bp+J],bx
    lodsw
    and bx,ax
    lodsw
    and ax,dx
    or bx,ax
    lodsw
    or ax,bx
    mov [es:di+J],ax
%assign J J+2
%endrep
    add bp,6
    add di,192
    mov es,[fsi+FSI_SEG]
    pop ax
    push di
    mov di,ax
%assign J 0
%rep 3
    lodsw
    mov bx,ax
    and bx,[es:di+J]
    lodsw
    and ax,dx
    or bx,ax
    lodsw
    or ax,bx
    mov [es:di+J],ax
%assign J J+2
%endrep
    add di,80
    pop ax
    push di
    mov di,ax
    dec cx
    jnz .pair
    pop di
    pop word [ds:bp]
    add bp,2
    mov [road_save],bp
    pop bp
    ret
