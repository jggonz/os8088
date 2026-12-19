; Vehicle stamps, drawn back to front. The track itself is in scroll.inc.
%if MODE = FSXM_VGA13
    %include "volt/art/vga.inc"
    %include "volt/art/terrain-vga.inc"
    %include "volt/art/extra-dac.inc"
    vp_colors db 14,13,11,10,13
%elif MODE = FSXM_HERC
    %include "volt/art/herc.inc"
    %include "volt/art/terrain-herc.inc"
    vp_colors db 255,0,0,0,255
%elif MODE = FSXM_CGA640
    %include "volt/art/mono.inc"
    %include "volt/art/terrain-mono.inc"
    vp_colors db 255,0,0,0,255
%else
    %include "volt/art/cga.inc"
    %include "volt/art/terrain-cga.inc"
    vp_colors db 255,170,85,170,170
    ; Bit 5 selects the ink trio, bit 4 boosts intensity. The low
    ; nibble supplies the road and border color.
    palette_index db 0
    palette_choices db 10h,18h,11h,30h
    PALETTE_COUNT equ $-palette_choices
%endif

paint_palette:
%if MODE = FSXM_CGA320
    xor bx,bx
    mov bl,[palette_index]
    mov bl,[palette_choices+bx]
    cmp byte [adapter],VID_CGA
    jne .bios
    mov dx,03d9h
    mov al,bl
    out dx,al
    ret
.bios:
    ; EGA/VGA mode 4 takes its palette through the adapter BIOS.
    push es
    push bx
    mov bh,1
    mov cl,5
    shr bl,cl
    mov ax,0b00h
    int 10h
    pop bx
    and bl,1fh
    mov ax,0b00h
    int 10h
    pop es
%elif MODE = FSXM_VGA13
    mov dx,03c8h
    xor al,al
    out dx,al
    inc dx
    mov si,vp_dac
    mov cx,vp_tiles-vp_dac
.dac:
    lodsb
    out dx,al
    loop .dac
    mov si,extra_dac
    mov cx,dac_end-extra_dac
.cars:
    lodsb
    out dx,al
    loop .cars
    mov si,scene_dac
    mov cx,76*3
.scene:
    lodsb
    out dx,al
    loop .scene
%endif
    ret

obj_x dw 0
obj_y dw 0
obj_tint db 0
obj_idx dw 0
paint_sprites:
    push bp
    mov si,8
.object:
    mov [obj_idx],si
%ifdef PKG_MEGA
    cmp si,8
    je .projectile
    call draw_model
    jmp .next
.projectile:
%endif
    mov ax,[render_x+si]
    sub ax,[sprite_camera]
    sub ax,12
    cmp ax,COLS*8-24
    ja .skip
    mov [obj_x],ax
    mov dx,[render_y+si]
%if MODE = FSXM_CGA320
    sub dx,[sprite_camera_y]
%else
    sub dx,[cam_y]
%endif
    sub dx,10
    cmp dx,ROWS*8-22
    ja .skip
%ifndef PKG_MEGA
%if MODE = FSXM_CGA320
    cmp byte [road_fine],0
    jne .exact
%endif
    and dx,-2
.exact:
%endif
    mov [obj_y],dx
    shr si,1
    xor bx,bx
    mov bl,[render_z+si]
%ifndef PKG_MEGA
%if MODE = FSXM_CGA320
    cmp byte [road_fine],0
    jne .height
%endif
    and bl,0feh
.height:
%endif
    sub dx,bx
    cmp dx,8
    jl .skip
%ifdef PKG_MEGA
    mov bp,bx
%else
%if MODE = FSXM_CGA320
    mov bp,bx
    cmp byte [road_fine],0
    jne .recorded
%endif
    add dx,[tile_y]
    ; Record the full union of car and shadow, rounded out to tile edges.
    mov di,[obj_idx]
    shl di,1
    add di,[active]
    ; Match the rounded word address used by stamp exactly.
    add ax,4
    mov bp,bx
    mov bx,dx
    and bx,7
    add bx,bp
    add bx,27
%rep 3
    shr ax,1
    shr dx,1
    shr bx,1
%endrep
    mov cl,3
    mov ah,dl
    mov ch,bl
    mov [di+4],ax
    mov [di+6],cx
%endif
.recorded:
    or bp,bp
    jz .body
    mov byte [obj_tint],0
    mov ax,24
    call stamp
    sub [obj_y],bp
.body:
    mov si,[obj_idx]
    shr si,1
    mov dl,[vp_colors+si]
    xor ax,ax
    mov al,[heading+si]
    cmp si,4
    jne .car
    shr al,1
    add al,16
    jmp .tint
.car:
    test byte [vr_stun+si],2
    jz .tint
%if MODE = FSXM_VGA13
    mov dl,15
%else
    mov dl,255
%endif
.tint:
    mov [obj_tint],dl
    call stamp
    jmp .next
.skip:
    mov si,[obj_idx]
    shl si,1
    add si,[active]
    mov word [si+6],0
.next:
    mov si,[obj_idx]
    sub si,2
    jc .done
    jmp .object
.done:
    pop bp
    ret

; VGA has a byte per pixel. 254 is transparent, 255 takes the body tint.
; XT variants use pre-shifted masks for the two sub-word positions.
stamp:
%if MODE = FSXM_CGA320
    cmp byte [road_fine],0
    jne road_stamp
%endif
    mov di,[obj_x]
%if MODE = FSXM_VGA13
    sub ax,16
    mov cx,400
    mul cx
    add ax,vp_cars
    mov si,ax
    mov ax,320
    mul word [obj_y]
    add di,ax
    add di,2
    mov ah,[obj_tint]
    mov ch,20
.line:
    mov cl,20
.pixel:
    lodsb
    cmp al,254
    je .clear
    jb .solid
    mov al,ah
.solid:
    mov [es:di],al
.clear:
    inc di
    dec cl
    jnz .pixel
    add di,300
    dec ch
    jnz .line
%else
    add di,4
    shr di,1
    shr di,1
    shr di,1
    ; The small rocket and the shadow share a single alignment.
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
    mov ax,PITCH/2
    mul word [obj_y]
    add di,ax
    add di,[origin]
    add di,[page_base]
    mov dl,[obj_tint]
    mov dh,dl
    mov cx,10
.pair:
%assign OFFSET 0
%rep 2
    push di
%rep 3
    and di,9fffh
    lodsw
    mov bx,ax
%ifdef CGA_BUFFER
    and bx,[shadow+di+OFFSET]
%else
    and bx,[es:di+OFFSET]
%endif
    lodsw
    and ax,dx
    or bx,ax
    lodsw
    or ax,bx
%ifdef CGA_BUFFER
    mov [shadow+di+OFFSET],ax
%endif
    mov [es:di+OFFSET],ax
%if MODE = FSXM_HERC
    mov [es:di+OFFSET+8192],ax
%endif
    add di,2
%endrep
    pop di
%assign OFFSET BANKS*4096
%endrep
    add di,PITCH
    dec cx
    jz .done
    jmp .pair
.done:
%endif
    ret

%ifdef PKG_MEGA
; 30x30 indexed sprites. Keep the top eight lines for the instruments.
; SI = twice car number, 0 is the driver's car.
draw_model:
    mov ax,[render_x+si]
    sub ax,[cam_x]
    sub ax,15
    cmp ax,290
    ja .out
    mov [obj_x],ax
    mov dx,[render_y+si]
    sub dx,[cam_y]
    sub dx,15
    cmp dx,170
    ja .out
    mov [obj_y],dx
    shr si,1
    xor bx,bx
    mov bl,[render_z+si]
    sub dx,bx
    cmp dx,8
    jl .out
    mov bp,bx
    ; A grounded contact patch separates the body from the road.
    add word [obj_x],4
    add word [obj_y],7
    mov ax,24
    call stamp
    sub word [obj_x],4
    sub word [obj_y],7
    sub [obj_y],bp
    mov si,[obj_idx]
    shr si,1
    mov bx,si
    mov al,[field+bx]
    add al,[model]
    and al,7
    xor bx,bx
    cmp al,4
    jb .slot
    sub al,4
    mov bl,2
.slot:
    mov cl,4
    shl al,cl
    add al,[heading+si]
    xor ah,ah
    mov cx,900
    mul cx
    mov di,ax
    mov ax,320
    mul word [obj_y]
    add ax,[obj_x]
    mov cl,[vr_stun+si]
    mov si,di
    mov di,ax
    mov ah,cl
    and ah,2
    jmp .blit
.out:
    ret
.blit:
    push ds
    mov ds,[cars_seg+bx]
    mov ch,30
.row:
    mov cl,30
.pixel:
    lodsb
    cmp al,254
    je .skip
    or ah,ah
    jz .write
    mov al,15
.write:
    mov [es:di],al
.skip:
    inc di
    dec cl
    jnz .pixel
    add di,290
    dec ch
    jnz .row
    pop ds
    cmp word [obj_idx],0
    jne .out
    ; High-contrast driver pointer follows the jump without covering the roof.
    mov ax,[obj_y]
    mov cx,320
    mul cx
    add ax,[obj_x]
    mov di,ax
    mov word [es:di+12],0e0eh
    mov word [es:di+14],0e0eh
    mov word [es:di+16],0e0eh
    mov word [es:di+333],0e0eh
    mov word [es:di+335],0e0eh
    mov word [es:di+654],0e0eh
    ret
field db 0,2,3,7
%endif

%ifdef PKG_MEGA
; A braking or steering tyre lays a pair of short marks. Queue in world
; coordinates once per physics step. Clean road replaces them after 32
; steps, independent of presentation rate. No writes to the source art.
track_head dw 0
last_heading db 0
rubber_x times 32 dw 0
rubber_y times 32 dw 0
rubber_dx times 32 dw 0
rubber_dy times 32 dw 0
tyre_sample:
    mov bx,[track_head]
    mov word [rubber_x+bx],0
    add word [track_head],2
    and word [track_head],62
    mov al,[heading]
    xchg al,[last_heading]
    cmp byte [altitude],0
    jne .done
    cmp byte [vr_slip],0            ; keep marking through throttle recovery
    jne .skid
    cmp byte [vr_speed],48
    jb .done
    cmp al,[heading]
    jne .skid
    test byte [controls],2
    jz .done
.skid:
    mov ax,[sx]
    mov [rubber_x+bx],ax
    mov ax,[sy]
    mov [rubber_y+bx],ax
    ; Normal to the heading, four pixels either side of the centre.
    xor di,di
    mov si,di
    mov cl,64
    push bx
    call vr_vector
    pop bx
    mov al,ah
    cbw
    mov [rubber_dy+bx],ax
    mov al,dh
    cbw
    neg ax
    mov [rubber_dx+bx],ax
    ; On a slide the rear axle swings out. Move the pair eight pixels
    ; back along the nose using the normal we already have.
    cmp byte [vr_slip],0
    je .done
    shl ax,1
    add [rubber_y+bx],ax
    mov ax,[rubber_dy+bx]
    shl ax,1
    sub [rubber_x+bx],ax
.done:
    ret
tyre_paint:
    push bp
    mov si,62
    mov bp,0a5a5h
    cmp byte [course],4
    je .each
    mov bp,0101h
.each:
    mov ax,[rubber_x+si]
    sub ax,[cam_x]
    sub ax,5
    cmp ax,309
    ja .next
    mov bx,ax
    mov ax,[rubber_y+si]
    sub ax,[cam_y]
    sub ax,13
    cmp ax,181
    ja .next
    mov cx,320
    mul cx
    add ax,bx
    add ax,13*320+5
    mov di,ax
    mov ax,[rubber_dy+si]
    imul cx
    add ax,[rubber_dx+si]
    add di,ax
    call .mark
    sub di,ax
    sub di,ax
    call .mark
.next:
    sub si,2
    jnc .each
    pop bp
    ret
.mark:
    mov [es:di],bp
    mov [es:di+320],bp
    ret

; Twin headlamp beams, clipped against the viewport before any address
; calculation. Only raise the asphalt inks, preserving signs and markings.
night_lights:
    cmp byte [course],4
    jne .done
    cmp byte [scene_effect],1
    jne .done
    mov word [obj_idx],6
.car:
    mov bx,[obj_idx]
    mov ax,[render_x+bx]
    sub ax,[cam_x]
    mov [obj_x],ax
    mov ax,[render_y+bx]
    sub ax,[cam_y]
    mov [obj_y],ax
    shr bx,1
    mov bl,[heading+bx]
    xor bh,bh
    shl bx,1
    mov si,[beams+bx]
.span:
    lodsw
    mov dl,ah
    cbw
    add ax,[obj_x]
    mov bx,ax
    mov al,dl
    cbw
    add ax,[obj_y]
    mov di,ax
    lodsb
    shr al,1
    mov ah,170
    adc ah,0
    or al,al
    jz .next
    cmp di,8
    jl .span
    cmp di,200
    jge .span
    xor cx,cx
    mov cl,al
    or bx,bx
    jns .right
    add cx,bx
    jle .span
    xor bx,bx
.right:
    mov dx,320
    sub dx,bx
    jle .span
    cmp cx,dx
    jbe .draw
    mov cx,dx
.draw:
    mov dl,ah
    shl di,1
    mov di,[vp_rows+di]
    add di,bx
.pixel:
    mov al,[es:di]
    cmp al,168
    jb .skip
    cmp al,dl
    jae .skip
    mov [es:di],dl
.skip:
    inc di
    loop .pixel
    jmp .span
.next:
    sub word [obj_idx],2
    jnc .car
.done:
    ret
%include "volt/art/beams.inc"

; Rotate the four glint inks without touching the other DAC registers.
tide_phase db 0
tide:
    cmp byte [course],4
    jne .done
    mov al,[steps]
    and al,12
    cmp al,[tide_phase]
    je .done
    mov [tide_phase],al
    mov bl,al
    mov dx,03c8h
    mov al,188
    out dx,al
    inc dx
    mov cx,4
.rgb:
    mov al,bl
    shr al,1
    shr al,1
    mov ah,3
    mul ah
    mov si,ax
%rep 3
    mov al,[scene_dac+72*3+si]
    out dx,al
    inc si
%endrep
    add bl,4
    and bl,12
    loop .rgb
.done:
    ret
%endif
