; 8x8 logical map cells. An XT cell spans one 6845 word in each
; bank, four character rows high. A partial bottom cell can extend
; into the spare bank space or the HUD, which is always written last.
%if MODE = FSXM_HERC
    %define COLS 45
    %define ROWS 22
    %define PITCH 90
    %define BANKS 4
    %define CRTC 03b4h
%else
    %define COLS 40
    %define ROWS 25
    %define PITCH 80
    %define BANKS 2
    %define CRTC 03d4h
%if MODE != FSXM_VGA13
    %define CGA_BUFFER 1
%endif
%endif
%if MODE != FSXM_VGA13
    %define TILE_BYTES (8*BANKS)
    %define TILE_STEP 2
    %define TILE_PITCH (4*PITCH)
%endif

; A page remembers the world coordinates and the rectangles obscured by
; the last five objects. Repainting the map also removes overlapping cars.
CACHE_SIZE equ 4+5*4
cache times CACHE_SIZE*2 db 0
active dw 0
cam_x dw 0
cam_y dw 0
origin dw 0
view dw 0
adapter db 0
pitch_ring db 0
delta_x dw 0
delta_y dw 0

scroll_reset:
%if MODE = FSXM_CGA320
    call road_build
%endif
    mov word [cache],-1
    mov word [cache+CACHE_SIZE],-1
    mov word [origin],0
    mov byte [pitch_ring],0
%if MODE = FSXM_HERC
    inc byte [pitch_ring]
%elif MODE != FSXM_VGA13
    cmp byte [adapter],VID_CGA
    jne .done
    inc byte [pitch_ring]
.done:
%endif
    ret

set_start:
%if MODE != FSXM_VGA13
    cmp byte [pitch_ring],0
    je .done
    mov dx,CRTC
    mov cx,[origin]
    shr cx,1
    mov al,0ch
    mov ah,ch
    out dx,ax
    mov al,0dh
    mov ah,cl
    out dx,ax
.done:
%endif
    ret

%ifdef PKG_MEGA
; Interpolate in display storage only. World state, AI and collision
; tests always see whole physics steps, including on slow machines.
sprite_camera equ cam_x
previous times 10 dw 0
previous_sub times 10 db 0
previous_z times 5 db 0
render_z times 5 db 0
render_x times 5 dw 0
render_y times 5 dw 0
save_positions:
    push es
    push ds
    pop es
    mov si,sx
    mov di,previous
    mov cx,10
    rep movsw
    mov si,vr_fx
    mov cx,5
    rep movsw
    mov si,altitude
    mov cx,5
    rep movsb
    pop es
    ret

follow:
    mov word [active],cache
    xor si,si
.height:
    xor ax,ax
    mov al,[altitude+si]
    sub al,[previous_z+si]
    cbw
    imul word [fraction]
    add ax,2
    sar ax,1
    sar ax,1
    add al,[previous_z+si]
    mov [render_z+si],al
    inc si
    cmp si,5
    jb .height
    xor si,si
    xor bx,bx
.sample:
    mov ax,[sx+si]
    cmp word [fraction],4
    je .snap
    ; Never interpolate a projectile from or to the hidden sentinel.
    cmp si,8
    je .rocket
    cmp si,18
    jne .blend
.rocket:
    cmp word [previous+8],0
    je .snap
    cmp word [sx+8],0
    je .snap
.blend:
    ; Interpolate the small signed 8.8 displacement, preserving the
    ; tyre fractions even when two consecutive whole pixels coincide.
    sub ax,[previous+si]
    mov ah,al
    mov al,[vr_fx+bx]
    xor cx,cx
    mov cl,[previous_sub+bx]
    sub ax,cx
    imul word [fraction]
    sar ax,1
    sar ax,1
    add ax,cx
    mov al,ah
    cbw
    add ax,[previous+si]
.snap:
    mov [render_x+si],ax
    inc bx
    add si,2
    cmp si,20
    jb .sample
    ; A fixed tracking point avoids velocity-induced camera kicks.
    mov ax,[render_x]
    sub ax,160
    jns .right
    xor ax,ax
.right:
    cmp ax,448
    jbe .x
    mov ax,448
.x:
    mov [cam_x],ax
    mov ax,[render_y]
    sub ax,104
    jns .bottom
    xor ax,ax
.bottom:
    cmp ax,312
    jbe .y
    mov ax,312
.y:
    mov [cam_y],ax
    cmp byte [course],4
    je ferry_view

; Draw exactly 320 pixels per line. The two edges together contribute
; one tile. At a tile boundary skip the empty right edge entirely,
; especially at the east edge of the world.
    mov di,8*320
    mov bx,[cam_x]
    mov ax,bx
    and ax,7
    mov [cut],ax
    mov cl,3
    shr bx,cl
    add bx,[vr_map]
    mov ax,[cam_y]
    add ax,8
    mov dx,ax
    and dx,7
    shl dx,1
    shl dx,1
    shl dx,1
    add dx,vp_tiles
    and ax,-8
    mov cx,12
    push dx
    mul cx
    pop dx
    add bx,ax
.row:
    xor ax,ax
    mov al,[bx]
    mov cl,6
    shl ax,cl
    mov si,ax
    add si,dx
    add si,[cut]
    mov cx,8
    sub cx,[cut]
    rep movsb
    mov cl,6
    mov ch,3
.middle:
%assign I 1
%rep 13
    xor ax,ax
    mov al,[bx+I]
    shl ax,cl
    mov si,ax
    add si,dx
    movsw
    movsw
    movsw
    movsw
%assign I I+1
%endrep
    add bx,13
    dec ch
    jnz .middle
    sub bx,39
    cmp word [cut],0
    je .next
    xor ax,ax
    mov al,[bx+40]
    shl ax,cl
    mov si,ax
    add si,dx
    mov cx,[cut]
    rep movsb
.next:
    add dx,8
    cmp dx,vp_tiles+64
    jb .same
    mov dx,vp_tiles
    add bx,96
.same:
    cmp di,64000
    jb .row
    ret
cut dw 0

; One segment per 64 rows. Rebind at band boundaries, including when
; the viewport begins on the last line. DI never advances past 64000.
ferry_view:
    add ax,8
    mov bx,ax
    mov cl,6
    shr bx,cl
    shl bx,1
    and ax,63
    mov cx,768
    mul cx
    mov si,ax
    add si,[cam_x]
    mov di,8*320
.band:
    push ds
    mov ds,[ferry_seg+bx]
.line:
    mov cx,160
    rep movsw
    add si,448
    cmp di,64000
    je .done
    cmp si,64*768
    jb .line
    pop ds
    sub si,64*768
    add bx,2
    jmp .band
.done:
    pop ds
    ret
%else
sprite_camera dw 0
render_z equ altitude
render_x equ sx
render_y equ sy
; Screen addresses move in whole words. Track position directly so
; steering changes cannot add a second, velocity-driven camera jump.
tile_y dw 0
tile_origin dw 0
visible_rows db 0
%macro CAMERA 5
    mov ax,[%1]
    sub ax,%2-%3/2
    jns %%positive
    xor ax,ax
%%positive:
    and ax,-%3
    cmp ax,%4
    jbe %%set
    mov ax,%4
%%set:
    mov [%5],ax
%endmacro
%if MODE = FSXM_CGA320
    %include "volt/road.inc"
%endif
follow:
    ; Keep all moving objects in the same continuous coordinate
    ; system. Only the road is quantized to a 6845 word. Otherwise
    ; the driver oscillates from side to side on a straight.
    CAMERA sx,COLS*4,1,768-COLS*8,sprite_camera
%if MODE = FSXM_CGA320
    cmp byte [road_fine],0
    jne road_follow
%endif
    add ax,4
    and ax,-8
    mov [cam_x],ax
    CAMERA sy,ROWS*4+4,2,512-ROWS*8,cam_y
%if MODE = FSXM_CGA320
    mov [sprite_camera_y],ax
%endif
    mov bx,cache
    cmp word [page_base],0
    je .first
    add bx,CACHE_SIZE
.first:
    mov [active],bx
    mov ax,[cam_x]
    sub ax,[bx]
    mov [delta_x],ax
    mov ax,[cam_y]
    sub ax,[bx+2]
    mov [delta_y],ax
    cmp word [bx],-1
    je .new
    mov ax,[delta_x]
    or ax,[delta_y]
    jz .erase
    cmp byte [pitch_ring],0
    je .new
.erase:
    mov ax,[bx]
    mov dx,[bx+2]
    call locate
%ifdef CGA_BUFFER
    mov word [defer],patches
%endif
    mov bx,[active]
    mov si,5
.old:
    mov ax,[bx+4]
    mov cx,[bx+6]
    or cx,cx
    jz .next
    mov word [bx+6],0
    push si
    push bx
    call rectangle
    pop bx
    pop si
.next:
    add bx,4
    dec si
    jnz .old
%ifdef CGA_BUFFER
    mov ax,[defer]
    mov [patch_end],ax
    mov word [defer],0
%endif
    mov ax,[delta_x]
    or ax,[delta_y]
    jz .ret
.new:
    mov ax,[cam_x]
    mov dx,[cam_y]
    mov bx,[active]
    mov si,[bx]
    mov [bx],ax
    mov [bx+2],dx
    push si
    call locate
    pop si
    cmp si,-1
    je .all
    cmp byte [pitch_ring],0
    je .all
    ; A strip can start and end within different cells. Round both
    ; ends outwards. Only the HUD can overlap the discarded rows.
    mov ax,[delta_y]
    or ax,ax
    jz .columns
    js .top
    neg ax
    add ax,[tile_y]
    mov cl,3
    sar ax,cl
    add al,ROWS
    mov ch,[visible_rows]
    inc ch
    sub ch,al
    mov ah,al
    xor al,al
    jmp .band
.top:
    neg ax
    add ax,[tile_y]
    add ax,7
    mov cl,3
    shr ax,cl
    mov ch,al
    mov ax,0100h
.band:
    mov cl,COLS
    call rectangle
.columns:
    mov ax,[delta_x]
    mov cl,3
    sar ax,cl
    or ax,ax
    jz .ret
    js .left
    mov cl,al
    mov al,COLS
    sub al,cl
    jmp .strip
.left:
    neg al
    mov cl,al
    xor ax,ax
.strip:
    mov ah,1
    mov ch,[visible_rows]
    jmp rectangle
.all:
    mov ax,0100h
    mov ch,[visible_rows]
    mov cl,COLS
    jmp rectangle
.ret:
    ret

; AX,DX = logical pixel coordinates of the top left corner.
locate:
    mov si,ax
    mov cl,3
    shr si,cl
    mov ax,dx
    mov di,dx
    and dx,7
    mov [tile_y],dx
    mov byte [visible_rows],ROWS-1
    jz .aligned
    inc byte [visible_rows]
.aligned:
    and ax,-8
    mov dx,12
    mul dx
    add ax,si
    add ax,[vr_map]
    mov [view],ax
    xor ax,ax
    cmp byte [pitch_ring],0
    je .linear
    mov ax,PITCH/2
    mul di
    shl si,1
    add ax,si
    and ax,1fffh
.linear:
    mov [origin],ax
    mov cx,ax
    mov ax,PITCH/2
    mul word [tile_y]
    sub cx,ax
    and cx,1fffh
    mov [tile_origin],cx
    ret

; AL,AH = column,row. CL,CH = width,height. All units are map cells.
rectangle:
    mov bl,al
    xor bh,bh
    mov di,bx
    mov dl,ah
    mov al,96
    mul ah
    add bx,ax
    add bx,[view]
    mov al,dl
    xor ah,ah
    mov dx,TILE_PITCH
    mul dx
    shl di,1
    add di,ax
    add di,[tile_origin]
    add di,[page_base]
.rows:
    push cx
    push bx
    push di
    xor ch,ch
.cols:
    mov al,[bx]
    inc bx
    mov ah,TILE_BYTES
    mul ah
    mov si,vp_tiles
    add si,ax
    call plot_cell
    add di,TILE_STEP
    loop .cols
    pop di
    pop bx
    pop cx
    add di,TILE_PITCH
    add bx,96
    dec ch
    jnz .rows
    ret

; The 6845 discards carries out of bit 12, independently in each bank.
; Each store is one aligned word. No word can straddle a bank boundary.
plot_cell:
    push di
%ifdef CGA_BUFFER
    ; Queue only the cells that used to contain a car. Restore their
    ; background in RAM, leaving the previous complete car on the card.
    cmp word [defer],0
    je .direct
    push bx
    mov bx,[defer]
    mov [bx],di
    add word [defer],2
    pop bx
%rep 4
    and di,1fffh
    lodsw
    mov [shadow+di],ax
    lodsw
    mov [shadow+di+8192],ax
    add di,80
%endrep
    pop di
    ret
.direct:
%endif
%rep 4
    and di,9fffh
%assign BANK 0
%rep BANKS
    lodsw
%ifdef CGA_BUFFER
    mov [shadow+di+BANK*8192],ax
%endif
    mov [es:di+BANK*8192],ax
%assign BANK BANK+1
%endrep
    add di,PITCH
%endrep
    pop di
    ret

%ifdef CGA_BUFFER
; A maximum of three columns by five rows per stamp, including its shadow.
; Flush after compositing, so cells common to two cars contain both.
shadow equ os88_image_end
defer dw 0
patch_end dw patches
patches times 5*3*5 dw 0
flush_patches:
    mov si,patches
    mov cx,[patch_end]
    mov word [patch_end],patches
.cell:
    cmp si,cx
    jae .done
    lodsw
    mov di,ax
%rep 4
    and di,1fffh
    mov ax,[shadow+di]
    mov [es:di],ax
    mov ax,[shadow+di+8192]
    mov [es:di+8192],ax
    add di,80
%endrep
    jmp .cell
.done:
    ret
%endif
%endif
