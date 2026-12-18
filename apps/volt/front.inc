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
    cmp byte [course],0
    jne .ridge
    LINE TOP,6,dock_line,14
    jmp .buttons
.ridge:
    LINE TOP,6,ridge_line,14
.buttons:
    LINE TOP+GAP+4,5,play_line,15
    LINE TOP+GAP*2+4,4,drive_line,13
    LINE TOP+GAP*3+4,4,fire_line,15
    LINE TOP+GAP*4+8,6,exit_line,13
    ret

; Compare against each page's last visible strip. During a race most
; frames do not change a single character.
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
    mov word [running],'P1'
    cmp byte [demo],0
    je .state
    mov word [running],'AI'
.state:
    cmp byte [phase],2
    jne .finish
    mov si,paused
.finish:
    cmp byte [phase],3
    jne .select
    mov si,result
.select:
    mov di,old_hud
    mov bx,hud_valid
    cmp word [page_base],0
    je .valid
    inc bx
    add di,40
.valid:
    cmp byte [bx],0
    jne .draw
    inc byte [bx]
    mov cx,40
.clear:
    mov byte [di],0
    inc di
    loop .clear
    sub di,40
.draw:
%if MODE = FSXM_VGA13
    mov byte [ink],14
%else
    mov byte [ink],3
%endif
    mov dx,4*SCALE
    mov bx,LEFT_PAD
    mov cx,40
.char:
    lodsb
    cmp al,[di]
    je .skip
    mov [di],al
    push di
    push cx
    call glyph
    pop cx
    pop di
.skip:
    inc di
    add bx,CELL
    loop .char
    ret

dock_line db '01   /   DOCK RUN      [TAB]',0
ridge_line db '02   /   RIDGE CUT     [TAB]',0
play_line db '[ENTER]  RACE       [D]  DEMO',0
drive_line db 'UP  GAS    DOWN  BRAKE    <> TURN',0
fire_line db 'SPACE  FIRE    5 ROCKETS PER LAP',0
exit_line db 'P  PAUSE         ESC  EXIT',0
running db 'P1    LAP '
lap_digit db '1/3    POS '
rank_digit db '1/4    ROCKETS '
ammo_digit db '5'
    times 40-($-running) db ' '
paused db '    PAUSED     P RESUME    ESC MENU'
    times 40-($-paused) db ' '
result db '   FINISH  #'
final_digit db '1     ENTER RETRY   ESC MENU'
    times 40-($-result) db ' '
ink db 0
hud_valid dw 0
old_hud times 80 db 0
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
