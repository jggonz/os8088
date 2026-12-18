; Eight samples per car. Store a point on the ground only when tires
; are moving and in contact. The type belongs to the point, so a white
; wake stays over the ford while the wheels begin to throw dust again.
trail_head dw 0
trail_x times 32 dw 0
trail_y times 32 dw 0
trail_ink times 32 dw 0
trail_direction times 32 dw 0

trail_reset:
    push es
    push ds
    pop es
    xor ax,ax
    mov cx,32
    mov di,trail_ink
    rep stosw
    pop es
    ret

trail_sample:
    cmp byte [course],4
    jne .done
    cmp byte [scene_effect],2
    jne .done
    mov bx,[trail_head]
    add word [trail_head],8
    and word [trail_head],63
    xor di,di
    xor si,si
.car:
    mov word [trail_ink+bx],0
    cmp byte [altitude+si],0
    jne .next
    cmp byte [vr_speed+si],20
    jb .next
    mov al,[heading+si]
    xor ah,ah
    mov [trail_direction+bx],ax
    mov ax,[sy+di]
    mov [trail_y+bx],ax
    and ax,-8
    mov cx,12
    mul cx
    mov dx,[sx+di]
    mov [trail_x+bx],dx
    mov cl,3
    shr dx,cl
    add ax,dx
    push di
    mov di,ax
    mov al,[vr_cells+di]
    pop di
    mov ah,180
    sub al,113
    cmp al,7
    jae .dry
    mov ah,184
.dry:
    mov [trail_ink+bx],ah
.next:
    inc si
    add di,2
    add bx,2
    cmp si,4
    jb .car
.done:
    ret

trail_paint:
    cmp byte [course],4
    jne .done
    cmp byte [scene_effect],2
    jne .done
    push bp
    mov si,[trail_head]
    mov bp,32
.point:
    mov ax,[trail_ink+si]
    test al,al
    jz .next
    mov bx,bp
    dec bx
    shr bx,1
    shr bx,1
    ; Older puffs spread sideways and take the darker inks.
    mov cl,[trail_spread+bx]
    mov ah,[trail_shade+bx]
    add al,ah
    mov ah,al
    mov [trail_color],ax
    mov bx,[trail_direction+si]
    mov al,[vr_sin+bx]
    imul cl
    mov dl,ah
    mov al,[vr_sin+4+bx]
    imul cl
    mov al,ah
    cbw
    neg ax
    mov [trail_dy],ax
    mov al,dl
    cbw
    mov dx,ax
    mov ax,[trail_x+si]
    sub ax,[cam_x]
    add ax,dx
    mov bx,[trail_y+si]
    sub bx,[cam_y]
    add bx,[trail_dy]
    call trail_puff
    sub ax,dx
    sub ax,dx
    sub bx,[trail_dy]
    sub bx,[trail_dy]
    call trail_puff
.next:
    add si,2
    and si,62
    dec bp
    jnz .point
    pop bp
.done:
    ret
trail_spread db 125,120,115,95,87,72,68,64
trail_shade db 0,0,1,1,2,2,3,3
trail_dy dw 0
trail_color dw 0
trail_puff:
    cmp ax,3
    jb .skip
    cmp ax,316
    ja .skip
    cmp bx,11
    jb .skip
    cmp bx,196
    ja .skip
    mov di,bx
    shl di,1
    mov di,[vp_rows+di]
    add di,ax
    mov cx,[trail_color]
    mov [es:di-321],cx
    mov [es:di-2],cx
    mov [es:di],cx
    mov [es:di+319],cx
    mov [es:di-638],cl
    mov [es:di+637],cl
.skip:
    ret
