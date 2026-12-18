; Copy the desktop font while the desktop services are available.
load_font:
    push es
    call OSAPI_FONT_GLYPHS
    mov es,dx
    xor ah,ah
    mov cl,3
    shl ax,cl
    sub si,ax
    add si,32*8
    mov di,font
    mov cx,64*8
.copy:
    mov al,[es:si]
    mov [di],al
    inc si
    inc di
    loop .copy
    pop es
    ret

; DX physical line, BX horizontal byte offset. SI points to ASCII.
write_line:
    lodsb
    or al,al
    jz .done
    call glyph
    add bx,CELL
    jmp write_line
.done:
    ret
glyph:
    push si
    push bx
    push dx
    sub al,32
    xor ah,ah
    shl ax,1
    shl ax,1
    shl ax,1
    mov si,font
    add si,ax
    add bx,[page_base]
    shl dx,1
    mov ch,8
.row:
    mov di,bx
    xchg bx,dx
    add di,[vp_rows+bx]
    add bx,2
    xchg bx,dx
    lodsb
    mov ah,al
%if MODE = FSXM_VGA13
    mov cl,8
.vga_bit:
    shl ah,1
    sbb al,al
    and al,[ink]
    stosb
    dec cl
    jnz .vga_bit
%else
    push dx
    xor dx,dx
    mov cl,8
.pixel:
    shl ah,1
    sbb al,al
    and al,[ink]
    shl dx,1
    shl dx,1
    or dl,al
    dec cl
    jnz .pixel
    mov al,dh
    mov ah,dl
    stosw
    pop dx
%if MODE = FSXM_HERC
    mov di,bx
    xchg bx,dx
    add di,[vp_rows+bx]
    add bx,2
    xchg bx,dx
    stosw
%endif
%endif
    dec ch
    jnz .row
    pop dx
    pop bx
    pop si
    ret

%macro LINE 4
    mov dx,%1
    mov bx,LEFT_PAD+%2*CELL
    mov si,%3
%if MODE = FSXM_VGA13
    mov byte [ink],%4
%elif MODE = FSXM_CGA320
    mov byte [ink],(%4 & 3)
%else
    mov byte [ink],3
%endif
    call write_line
%endmacro

title_screen:
    cld
    xor ax,ax
    xor di,di
%if MODE = FSXM_VGA13
    mov cx,32000
%elif MODE = FSXM_HERC
    mov cx,16384
%else
    mov cx,8192
%endif
    rep stosw
    mov si,logo
    mov bx,16*SCALE
    xor cx,cx
.row:
    mov di,[vp_rows+bx]
    add di,LEFT_PAD
    add bx,2
    mov dx,ROW_BYTES
.next:
    lodsb
    or al,al
    jz .menu
    mov cl,al
    lodsb
.chunk:
    cmp cx,dx
    jb .fits
    sub cx,dx
    xchg dx,cx
    rep stosb
    mov di,[vp_rows+bx]
    add di,LEFT_PAD
    add bx,2
    mov cx,dx
    mov dx,ROW_BYTES
    jmp .chunk
.fits:
    sub dx,cx
    rep stosb
    jmp .next
.menu:
%if MODE = FSXM_HERC
    %assign TOP 166
    %assign GAP 28
%else
    %assign TOP 98
    %assign GAP 16
%endif
    ; The course selector reads the actual grip map. Each cell becomes
    ; one logical pixel, with a separate ink for the launch pads.
    call race_init
    mov si,vr_cells
    mov bx,(TOP+2)*2
    mov dx,64
.rowmap:
    mov di,[vp_rows+bx]
    add di,LEFT_PAD+CELL*2
    add bx,2
    mov cx,24
.byte:
%if MODE = FSXM_VGA13
    mov cx,96
.vpixel:
    lodsb
    cmp al,120
    jb .vga_track
    cmp al,128
    jae .vga_edge
    mov al,14
    jmp .vga_write
.vga_track:
    mov al,11
    jmp .vga_write
.vga_edge:
    mov al,2
.vga_write:
    stosb
    loop .vpixel
%else
    push dx
    mov dl,4
.pixel:
    lodsb
    cmp al,120
    jb .asphalt
    cmp al,128
    jae .outside
%if MODE = FSXM_CGA320
    mov al,2
%else
    xor al,al
%endif
    jmp .store
.asphalt:
%if MODE = FSXM_CGA320
    mov al,1
%else
    mov al,3
%endif
    jmp .store
.outside:
    xor al,al
.store:
    shl ah,1
    shl ah,1
    or ah,al
    dec dl
    jnz .pixel
    mov al,ah
    stosb
    pop dx
    loop .byte
%if MODE = FSXM_HERC
    push si
    mov si,di
    sub si,24
    mov di,[vp_rows+bx]
    add di,LEFT_PAD+CELL*2
    add bx,2
    push ds
    push es
    pop ds
    mov cx,12
    rep movsw
    pop ds
    pop si
%endif
%endif
    dec dx
    jnz .rowmap
    xor bx,bx
    mov bl,[course]
    shl bx,1
    mov si,[course_names+bx]
    mov dx,TOP+4
    mov bx,LEFT_PAD+16*CELL
%if MODE = FSXM_VGA13
    mov byte [ink],14
%elif MODE = FSXM_CGA320
    mov byte [ink],2
%else
    mov byte [ink],3
%endif
    call write_line
    LINE TOP+GAP+6,16,play_line,15
    LINE TOP+GAP*2+6,16,drive_line,11
    LINE TOP+GAP*3+6,16,fire_line,15
    LINE TOP+GAP*4+8,16,exit_line,13
    LINE TOP+GAP*4+8,2,format_line,15
    ret

%if MODE != FSXM_VGA13
; The same two bits per pixel draw either white CGA or doubled mono.
expand:
%assign V 0
%rep 256
%assign W 0
%assign N 0
%rep 8
%assign W (W*4 + 3*((V>>(7-N)) & 1))
%assign N N+1
%endrep
    dw (W>>8) | ((W&255)<<8)
%assign V V+1
%endrep
%endif

draw_hud:
    mov si,running
    mov al,[lap]
    add al,'0'
    mov [lap_digit],al
    mov al,[place]
    add al,'0'
    mov [rank_digit],al
    mov [final_digit],al
    mov al,[ammo]
    add al,'0'
    mov [ammo_digit],al
    mov al,[course]
    add al,'1'
    mov [level_digit],al
    mov word [running+1],'P1'
    cmp byte [demo],0
    je .air
    mov word [running+1],'AI'
.air:
    mov word [flight],'  '
    mov byte [flight+2],' '
    cmp byte [altitude],0
    je .state
    mov word [flight],'AI'
    mov byte [flight+2],'R'
.state:
    cmp byte [phase],2
    jne .finish
    mov si,paused
.finish:
    cmp byte [phase],3
    jne .draw
    mov si,result
.draw:
%if MODE = FSXM_VGA13
    xor bx,bx
    xor dx,dx
    mov byte [ink],14
    mov cx,40
.char:
    cmp cx,35
    jne .rank
    mov byte [ink],15
.rank:
    cmp cx,20
    jne .ammo
    mov byte [ink],11
.ammo:
    cmp cx,11
    jne .print
    mov byte [ink],13
.print:
    lodsb
    push cx
    call glyph
    pop cx
    add bx,8
    loop .char
%else
    mov di,[origin]
    add di,[page_base]
    mov cx,COLS
.char:
    lodsb
    push si
    push di
    sub al,32
    xor ah,ah
    shl ax,1
    shl ax,1
    shl ax,1
    mov si,font
    add si,ax
    mov dl,4
.pair:
    and di,9fffh
%assign BANK 0
%rep 2
    lodsb
    xor ah,ah
    shl ax,1
    mov bx,ax
    mov ax,[expand+bx]
    mov [es:di+BANK],ax
%if MODE = FSXM_HERC
    mov [es:di+BANK+8192],ax
%endif
%assign BANK BANKS*4096
%endrep
    add di,PITCH
    dec dl
    jnz .pair
    pop di
    pop si
    add di,2
    loop .char
%endif
    ret

course_names dw dock_line,ridge_line,pine_line,neon_line
pine_line db '03  PINE PASS   [TAB]',0
neon_line db '04  NEON BAY    [TAB]',0
dock_line db '01  DOCK RUN    [TAB]',0
ridge_line db '02  RIDGE CUT   [TAB]',0
play_line db 'ENTER  RACE    D DEMO',0
drive_line db 'ARROWS DRIVE   P PAUSE',0
fire_line db 'SPACE  FIRE    5 / LAP',0
exit_line db 'ESC    BACK',0
format_line db '2 RAMPS/LAP',0
running db ' P1  LV'
level_digit db '1  LAP '
lap_digit db '1/3  POS '
rank_digit db '1/4  RKT '
ammo_digit db '5  '
flight db '   '
    times 45-($-running) db ' '
paused db '    PAUSED     P RESUME    ESC MENU'
    times 45-($-paused) db ' '
result db ' FINISH #'
final_digit db '1  ENTER NEXT  R RETRY  ESC'
    times 45-($-result) db ' '
ink db 0
font times 512 db 0
logo:
%if MODE = FSXM_HERC
    %include "volt/art/title-herc.inc"
%elif MODE = FSXM_CGA640
    %include "volt/art/title-mono.inc"
%elif MODE = FSXM_CGA320
    %include "volt/art/title-cga.inc"
%else
    %include "volt/art/title-vga.inc"
%endif
