; §145.1. Keep just one optional course in memory. The directory cursor
; advances only on Tab/Next, never on retry or return from the garage.
vrc_file times OSAPI_FIND_SZ db 0
vrc_token dw 0
course_end dw 0
%ifdef PKG_MEGA
    VRC_BUFFER equ 64512
    scene_base dw 0
    scene_left dw 0
    scene_pos dw 0
    scene_effect db 0
    scene_dac times 76*3 db 0
%else
    VRC_BUFFER equ 8192
%endif

vrc_release:
%ifdef PKG_MEGA
    mov dx,[scene_base]
    or dx,dx
    jz .file
    call OSAPI_MEM_FREE
    mov word [scene_base],0
.file:
%endif
    mov dx,[course_data]
    or dx,dx
    jz .done
    call OSAPI_MEM_FREE
    mov word [course_data],0
.done:
    ret
vrc_moved:
    mov [course_data],dx
    ret
vrc_first:
    mov word [vrc_token],0
    jmp vrc_scan
next_course:
    cmp byte [course],3
    je vrc_first
    ja vrc_scan
    inc byte [course]
    ret

vrc_scan:
    push es
.next:
    push ds
    pop es
    mov cx,[vrc_token]
    mov di,vrc_file
    mov al,1
    call OSAPI_FILE_FIND_SEQ
    jc .fallback
    mov [vrc_token],cx
    cmp word [vrc_file+14],OSAPI_FT_DIR
    jae .next
    cmp word [vrc_file+20],0
    jne .next
    mov ax,[vrc_file+18]
    cmp ax,6656
    jb .next
    cmp ax,64512
    ja .next
    mov di,vrc_file+1
.suffix:
    cmp word [di],'.V'
    jne .more
    cmp word [di+2],'RC'
    jne .more
    cmp byte [di+4],0
    je .found
.more:
    inc di
    cmp di,vrc_file+9
    jb .suffix
    jmp .next
.fallback:
    mov byte [course],0
    pop es
    ret
.found:
    cmp word [course_data],0
    jne .read
    mov ax,VRC_BUFFER/16
    xor cx,cx
    mov bl,MEMP_CLAIM | MEMP_CONV
    call OSAPI_MEM_P
    jc .fallback
    mov [course_data],dx
    mov ax,vrc_moved
    call OSAPI_MEM_MOVABLE
.read:
    mov si,vrc_file
    mov es,[course_data]
    xor bx,bx
    xor dx,dx
    xor ax,ax
    mov cx,VRC_BUFFER
    call OSAPI_FILE_READ_AT
    jc .next
    cmp ax,6656
    jb .next
%ifdef PKG_MEGA
    cmp ax,[vrc_file+18]
    jne .next
    sub ax,6656
    mov [scene_left],ax
%endif
    cmp word [es:0],'VR'
    jne .next
    cmp word [es:2],'C1'
    jne .next
    mov cx,[es:18]
    cmp cx,3
    jb .next
    cmp cx,20
    ja .next
    mov word [fork_gate],0
    xor ax,ax
    mov al,[es:117]
    or al,al
    jz .single
    cmp al,2
    jb .next
    add al,2
    jc .next
    cmp al,cl
    ja .next
    mov dx,[es:118]
    cmp dx,16
    jb .next
    sub ax,3
    shl ax,1
    shl ax,1
    mov di,ax
    cmp dx,[es:di+20]
    jae .next
    cmp dx,[es:di+24]
    jae .next
    add ax,course_path
    mov [fork_gate],ax
    mov [fork_x],dx
.single:
    mov di,20
.gate:
    mov ax,[es:di]
    sub ax,16
    cmp ax,751-16
    ja .next
    mov ax,[es:di+2]
    sub ax,36
    cmp ax,495-36
    ja .next
    add di,4
    loop .gate
    cmp word [es:di-4],320
    jne .next
    cmp word [es:di-2],112
    jne .next
    mov [course_end],di
    mov di,4
.name:
    mov al,[es:di]
    sub al,32
    cmp al,63
    ja .next
    inc di
    cmp di,18
    jb .name
%ifdef PKG_MEGA
    call vrc_scene
    jc .next
%endif
    push ds
    mov ds,[course_data]
    pop es
    push es
    mov si,4
    mov di,course_title
    mov cx,7
    rep movsw
    mov si,20
    mov di,course_path
    mov cx,40
    rep movsw
%ifdef PKG_MEGA
    mov al,[116]
    mov [es:scene_effect],al
    mov si,128
    mov di,scene_dac
    mov cx,114
    rep movsw
%endif
    pop ds
    mov di,[course_end]
    mov word [course_path+di-20],0
    mov byte [course],4
    pop es
    ret

%ifdef PKG_MEGA
scene_moved:
    mov [scene_base],dx         ; SEG_SUB descriptors follow this parent
    ret
vrc_scene:
    cmp word [scene_base],0
    jne .decode
    mov ax,384
    mov bx,HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE
    jc .bad
    mov [scene_base],dx
    xor di,di
.window:
    mov ax,1536
    mul di
    mov dx,[scene_base]
    mov cx,3072
    mov bl,SEG_SUB
    call OSAPI_SEG
    jc .release
    mov [ferry_seg+di],dx
    add di,2
    cmp di,16
    jb .window
    mov dx,[scene_base]
    mov ax,scene_moved
    call OSAPI_MEM_MOVABLE
.decode:
    mov word [scene_pos],6656
    xor di,di
.band:
    mov es,[course_data]
    mov cx,[es:di+100]
    cmp cx,2
    jb .bad
    sub [scene_left],cx
    jc .bad
    mov si,[scene_pos]
    add [scene_pos],cx
    mov es,[ferry_seg+di]
    push di
    push ds
    mov ds,[course_data]
    xor di,di
    xor bx,bx
    mov dx,49152
    mov al,OSAPI_LZ_LZ4
    call OSAPI_DECOMP
    pop ds
    pop di
    jc .bad
    add di,2
    cmp di,16
    jb .band
    cmp word [scene_left],0
    jne .bad
    ret
.release:
    mov dx,[scene_base]
    call OSAPI_MEM_FREE
    mov word [scene_base],0
.bad:
    stc
    ret
%endif
