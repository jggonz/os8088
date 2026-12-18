; 8x8 logical map cells. An XT cell spans one 6845 word in each
; bank, four character rows high. The final Hercules cell row extends
; four physical scanlines into the spare space at the foot of the page.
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
%if MODE = FSXM_VGA13
    %define TILE_BYTES 64
    %define TILE_STEP 8
    %define TILE_PITCH 2560
%else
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

; Follow the car with a small lead in its direction of travel.
%macro CAMERA 6
    ; Use the filtered velocity. Turning the wheels at rest must not
    ; swing the whole view. Keep more of the short axis behind the car.
    mov ax,[%1]
    mov cl,%2
    sar ax,cl
    add ax,[%6]
    sub ax,%3-4
    jns %%positive
    xor ax,ax
%%positive:
    and ax,-8
    cmp ax,%4
    jbe %%set
    mov ax,%4
%%set:
    mov [%5],ax
%endmacro
follow:
    CAMERA vr_vx,5,COLS*4,768-COLS*8,cam_x,sx
    CAMERA vr_vy,6,ROWS*4+4,512-ROWS*8,cam_y,sy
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
    ; The top row is always redrawn by the HUD. When scrolling up,
    ; replace its old position and the rest of the newly visible band.
    mov ax,[delta_y]
    mov cl,3
    sar ax,cl
    or ax,ax
    jz .columns
    js .top
    mov ah,ROWS
    sub ah,al
    mov ch,al
    xor al,al
    jmp .band
.top:
    neg al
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
    mov ch,ROWS-1
    jmp rectangle
.all:
    mov ax,0100h
    mov cx,(ROWS-1)*256+COLS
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
%if MODE = FSXM_VGA13
    shl di,1
    shl di,1
%endif
    shl di,1
    add di,ax
    add di,[origin]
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
%if MODE = FSXM_VGA13
%rep 8
    movsw
    movsw
    movsw
    movsw
    add di,312
%endrep
%else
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
%endif
    pop di
    ret

%ifdef CGA_BUFFER
; A maximum of four columns by five rows per stamp, including its shadow.
; Flush after compositing, so cells common to two cars contain both.
shadow equ os88_image_end
defer dw 0
patch_end dw patches
patches times 5*4*5 dw 0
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
