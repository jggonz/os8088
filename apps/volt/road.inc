; Two packed 768 x 256 views of the course, two pixels apart.
; Keep the detail of the vehicles and HUD in both CGA scanline banks.
; If either allocation fails the regular hardware scroll remains usable.
sprite_camera_y dw 0
road_banks dw 0,0
road_detail db 0
road_fine db 0
road_claim:
    xor si,si
.next:
    mov ax,49152/16
    or si,si
    jnz .claim
    add ax,8192/16
.claim:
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

; Expand the leftmost alignment of each angle into the three other
; positions within a byte. The first nine records hold four cars,
; four shadows and a single rocket, which has no altitude. The fallback uses the same space as a CGA mirror.
ROAD_UNDO equ 9*(10*6+4)
road_masks equ shadow+ROAD_UNDO
road_expand:
    mov si,vp_cars
    mov di,road_masks
    mov dx,16
.angle:
    push si
    mov cx,3
.phase:
    push cx
    push di
    mov cx,20
.row:
%assign K 0
%rep 3
    ; Mask padding preserves the background. Tint and ink pad with 0.
%if K = 0
    mov ah,255
%else
    xor ah,ah
%endif
%assign J K
%rep 3
%rep 2
    mov al,[si+J]
    mov bl,al
    shr ax,1
    shr ax,1
    mov [di+J],al
    mov ah,bl
%assign J J+1
%endrep
%assign J J+4
%endrep
%assign K K+2
%endrep
    add si,18
    add di,18
    dec cx
    jnz .row
    pop si
    pop cx
    dec cx
    jnz .phase
    pop si
    add si,720
    dec dx
    jnz .angle
    ret

road_build:
    mov byte [road_fine],0
    cmp word [road_banks+2],0
    je .done
    cmp byte [road_detail],0
    jne .done
    inc byte [road_fine]
    call road_expand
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
    push es
    mov es,[road_banks]
    mov di,49152
    mov cx,4096
    rep stosw
    pop es
    mov word [road_end],road_old
    mov word [cam_x],-1
    mov word [cam_y],-1
    mov byte [road_status],0
.done:
    ret
road_old times 18 dw 0
road_new dw 0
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
    ; Keep the sprite reference continuous even when the road rounds
    ; down by a pixel. Preserve any larger lag after a late frame.
    mov bx,ax
    and bx,1
    and ax,-2
    ROAD_AXIS cam_x
    add ax,bx
    mov [sprite_camera],ax
    CAMERA sy,104,1,312,road_target
    and ax,-2
    ROAD_AXIS cam_y
    mov bx,[road_target]
    and bx,1
    add ax,bx
    mov [sprite_camera_y],ax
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
    push es
    mov es,[road_banks]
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
    mov [road_new],si
    pop es
    ret

road_target dw 0
road_status times 5 db 0
road_start dw 0
road_source dw 0
road_save dw 0

; Composite even lines into the packed course before scanning it out.
; The undo log uses the fallback renderer's otherwise idle shadow.
; Pop stamps in reverse order, since their rectangles can overlap.
road_band:
    push ds
    mov ds,[road_source]
.line:
%rep 8
    mov cx,40
    rep movsw
    add si,112
%endrep
    dec dx
    jnz .line
    pop ds
    ret

road_show:
    ; The camera follows the middle of the pack. Publish odd lines
    ; between the two halves of the course to reduce temporal skew.
    mov si,[road_start]
    mov di,320
    mov dx,6
    call road_band
    push si
    ; Only publish complete odd scanlines, including the pixels of any
    ; other car in the same rectangle. Compact the new list in place.
    mov si,road_old
    mov cx,[road_end]
    push ds
    mov ds,[road_banks]
.next:
    cmp si,cx
    jae .done_odd
    mov bx,si
    mov si,[cs:bx]
    mov di,si
    sub di,49152-8192
%rep 10
    movsw
    movsw
    movsw
    add si,74
    add di,74
%endrep
    mov si,bx
    add si,2
    jmp .next
.done_odd:
    pop ds
    mov si,[road_new]
    mov di,road_old
.compact:
    cmp si,cx
    jae .copied
    lodsw
    mov [di],ax
    add di,2
    jmp .compact
.copied:
    mov [road_end],di
    pop si
    mov di,320+48*80
    mov dx,6
    call road_band
    push es
    mov es,[road_source]
    mov si,[road_save]
.restore:
    cmp si,shadow
    je .done
    mov cx,[si-2]
    mov ax,cx
    shl ax,1
    add ax,cx
    shl ax,1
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
    ; Cache the displayed state, not the height or the slip angle.
    ; FF = AIR, 01 = DRIFT, 00 = normal grip.
    neg cl
    sbb cl,cl
    cmp byte [vr_slip],0
    je .compare
    mov cl,1
.compare:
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
    xor cx,cx
    cmp ax,16
    jae .effect
    mov bx,ax
    mov cl,[road_trim+bx]
    ; Choose a 24-pixel stamp centered at 10, 11, 12 or 13.
    add di,2
    mov bx,di
    and bx,3
    shr di,1
    shr di,1
    or bx,bx
    jz .left
    mov si,ax
    shl ax,1
    add ax,si
    add ax,bx
    dec ax
    mov si,road_masks
    jmp .address
.left:
    shl ax,1
    jmp .original
.effect:
    add di,4
    shr di,1
    shr di,1
    and di,-2
    add ax,16
.original:
    mov si,vp_cars
.address:
    mov bx,360
    mul bx
    add si,ax
    mov ax,36
    mul cl
    add si,ax
    mov ax,[obj_y]
    add ax,cx
    add ax,cx
    ; On odd starts the first source row belongs to the odd bank.
    ; Arrange both source starts once, then run each bank linearly.
    mov bx,si
    add bx,18
    test al,1
    jz .aligned
    xchg bx,si
.aligned:
    push bx
    and ax,-2
    push bp
    mov bp,[road_save]
    push ax
    mov bx,96
    mul bx
    add ax,di
    add ax,[road_start]
    test byte [obj_y],1
    jz .even
    add ax,192
.even:
    sub ax,768
    mov [ds:bp],ax
    add bp,2
    pop ax
    mov bx,40
    mul bx
    add di,ax
    add di,49152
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
    mov [road_odd],di
    push cx
    mov di,[ds:bp-2]
    mov es,[road_source]
.even_line:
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
    add si,18
    loop .even_line
    pop cx
    mov [ds:bp],cx
    add bp,2
    mov [road_save],bp
    pop bp
    pop si
    mov es,[road_banks]
    mov di,[road_odd]
.odd_line:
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
    add si,18
    add di,80
    loop .odd_line
    mov es,[fsi+FSI_SEG]
    ret
road_odd dw 0
