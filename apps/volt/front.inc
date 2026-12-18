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
.pixel:
    shl ah,1
    sbb al,al
    and al,[ink]
    stosb
    dec cl
    jnz .pixel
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
    xor bx,bx
    mov bl,[course]
    shl bx,1
    mov si,[course_names+bx]
    mov dx,TOP
    mov bx,LEFT_PAD+6*CELL
%if MODE = FSXM_VGA13
    mov byte [ink],14
%elif MODE = FSXM_CGA320
    mov byte [ink],2
%else
    mov byte [ink],3
%endif
    call write_line
.buttons:
    LINE TOP+GAP+4,5,play_line,15
    LINE TOP+GAP*2+4,4,drive_line,13
    LINE TOP+GAP*3+4,4,fire_line,15
    LINE TOP+GAP*4+8,6,exit_line,13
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
pine_line db '03   /   PINE PASS     [TAB]',0
neon_line db '04   /   NEON BAY      [TAB]',0
dock_line db '01   /   DOCK RUN      [TAB]',0
ridge_line db '02   /   RIDGE CUT     [TAB]',0
play_line db '[ENTER]  RACE       [D]  DEMO',0
drive_line db 'UP  GAS    DOWN  BRAKE    <> TURN',0
fire_line db 'SPACE  FIRE    5 ROCKETS PER LAP',0
exit_line db 'P  PAUSE         ESC  EXIT',0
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
