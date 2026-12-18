; Full-screen Volt Rally graphics. DS = package, ES = offered VRAM.
; Keep a stack of small saved-under patches per page. Reverse draw order
; during erase is important when racers overlap or a missile hits a car.
%if MODE = FSXM_VGA13
    %include "volt/art/vga.inc"
    %define VP_WIDTH 12
    vp_colors db 14,13,11,10,13
%elif MODE = FSXM_HERC
    %include "volt/art/herc.inc"
    vp_colors db 255,0,0,0,255
%elif MODE = FSXM_CGA640
    %include "volt/art/mono.inc"
    vp_colors db 255,0,0,0,255
%else
    %include "volt/art/cga.inc"
    vp_colors db 255,170,85,170,170
%endif
%ifndef VP_WIDTH
    %define VP_WIDTH 4
%endif
%if MODE = FSXM_HERC
    %define VP_HEIGHT 21
%else
    %define VP_HEIGHT 12
%endif
VP_PATCH equ 4 + VP_WIDTH*VP_HEIGHT
VP_CACHE equ 5*VP_PATCH
vp_saved times VP_CACHE db 0
%if MODE = FSXM_HERC
    times VP_CACHE db 0
%endif

paint_palette:
%if MODE = FSXM_CGA320
    mov dx,03d9h
    mov al,30h                  ; bright cyan, magenta and white
    out dx,al
%elif MODE = FSXM_VGA13
    mov dx,03c8h
    xor al,al
    out dx,al
    inc dx
    mov si,vp_dac
    mov cx,48
.dac:
    lodsb
    out dx,al
    loop .dac
%endif
    ret

vp_cacheptr:
    mov bx,vp_saved
%if MODE = FSXM_HERC
    cmp word [page_base],0
    je .ready
    add bx,VP_CACHE
.ready:
%endif
    ret

paint_track:
    cld
    call paint_palette
    call vp_cacheptr
    mov cx,5
.reset:
    mov word [bx],0
    add bx,VP_PATCH
    loop .reset
    mov si,vp_track0
    cmp byte [course],0
    je .start
    mov si,vp_track1
.start:
    mov di,[page_base]
    xor ch,ch
.token:
    lodsb
    or al,al
    jz .done
    js .copy
    mov cl,al
    rep movsb
    jmp .token
.copy:
    sub al,124
    mov cl,al
    lodsw
    push si
    add ax,[page_base]
    mov si,ax
    ; Avoid a segment prefix on REP (8088 interrupt restart erratum).
    push ds
    push es
    pop ds
    rep movsb                   ; copy from earlier VRAM, overlap intentional
    pop ds
    pop si
    jmp .token
.done:
    ret

erase_sprites:
    push bp
    call vp_cacheptr
    add bx,VP_PATCH*4
    mov dl,5
.object:
    mov bp,[bx]
    or bp,bp
    jz .next
    mov word [bx],0
    mov ax,[bx+2]
    lea si,[bx+4]
    mov cx,VP_HEIGHT
.line:
    mov di,[ds:bp]
    add di,ax
    add bp,2
%rep VP_WIDTH/2
    movsw
%endrep
    loop .line
.next:
    sub bx,VP_PATCH
    dec dl
    jnz .object
    pop bp
    ret

paint_sprites:
    push bp
    call vp_cacheptr
    ; Draw the player last so an overtaking rival never obscures steering.
    mov si,8
.object:
    push bx
    push si
    mov ax,[sx+si]
    sub ax,8                    ; reject hidden and off-screen centers
    cmp ax,303
    ja .skip
    mov dx,[sy+si]
    sub dx,6
    cmp dx,187
    ja .skip
%if MODE = FSXM_HERC
    ; 7/4 vertical scale, 40-pixel side margins.
    mov di,dx
    shl dx,1
    shl dx,1
    shl dx,1
    sub dx,di
    shr dx,1
    shr dx,1
    add ax,20
%endif
    shl dx,1
    add dx,vp_rows
    mov bp,dx
    mov [bx],bp
    shr si,1
    xor dh,dh
    mov dl,[heading+si]
    and dl,15
    cmp si,4
    jne .car
    shr dl,1
    add dl,16                   ; eight missile directions
.car:
%if MODE = FSXM_VGA13
    add ax,2
%else
    ; Two pre-shifted masks per rotation, so x quantization is <=1 pixel.
    inc ax
    shr ax,1
    shr ax,1
    rcl dl,1
%endif
    add ax,[page_base]
    mov [bx+2],ax
    push ax
    mov al,VP_WIDTH*12*3/2
    mul dl
    shl ax,1
    add ax,vp_cars
    mov dl,[vp_colors+si]
    ; Flash a stopped rival's body while keeping its silhouette visible.
    cmp si,4
    je .tint
    test byte [vr_stun+si],2
    jz .tint
%if MODE = FSXM_VGA13
    mov dl,15
%else
    mov dl,255
%endif
.tint:
    mov dh,dl
    mov si,ax
    pop ax
    add bx,4
    mov cx,VP_HEIGHT
    jmp short .line
.skip:
    jmp .next
.line:
    mov di,[ds:bp]
    add di,ax
    add bp,2
    push ax
    push cx
%rep VP_WIDTH/2
    mov cx,[es:di]
    mov [bx],cx
    add bx,2
    lodsw
    and cx,ax                   ; retain transparent pixels
    lodsw
    and ax,dx                   ; tint body
    or cx,ax
    lodsw
    or ax,cx                    ; white trim
    stosw
%endrep
    pop cx
    pop ax
%if MODE = FSXM_HERC
    ; Twelve mask rows become 21 scanlines (2,2,2,1 repeated).
    cmp cl,21
    je .repeat
    cmp cl,19
    je .repeat
    cmp cl,17
    je .repeat
    cmp cl,14
    je .repeat
    cmp cl,12
    je .repeat
    cmp cl,10
    je .repeat
    cmp cl,7
    je .repeat
    cmp cl,5
    je .repeat
    cmp cl,3
    jne .advance
.repeat:
    sub si,VP_WIDTH*3
.advance:
%endif
    dec cx
    jz .next
    jmp .line
.next:
    pop si
    pop bx
    add bx,VP_PATCH
    sub si,2
    jc .done
    jmp .object
.done:
    pop bp
    ret
