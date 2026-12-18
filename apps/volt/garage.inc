; Static labels stay on screen while paging through the garage.
garage_screen:
    call clear_view
    LINE 10*SCALE,2,garage_title,11
    LINE 10*SCALE,32,garage_total,15
    LINE 96*SCALE,6,garage_speed,15
    LINE 110*SCALE,6,garage_launch,15
    LINE 124*SCALE,6,garage_grip,15
    LINE 151*SCALE,2,garage_keys,11
    LINE 151*SCALE,27,garage_exit,15
garage_card:
    xor bx,bx
    mov bl,[model]
    mov ax,bx
    add al,'1'
    mov [garage_number],al
    shl bx,1
    mov si,[garage_names+bx]
    mov dx,78*SCALE
    mov bx,LEFT_PAD+7*CELL
%ifdef PKG_MEGA
    mov byte [ink],14
%else
    mov byte [ink],3
%endif
    call write_line
    LINE 10*SCALE,31,garage_number,15
    xor bx,bx
    mov bl,[model]
    mov al,[top_speed+bx]
    sub al,70
    shr al,1
    mov dx,96*SCALE
    call meter
    mov al,[pickup+bx]
    mov ah,3
    mul ah
    mov dx,110*SCALE
    call meter
    mov al,[rough+bx]
    mov ah,0
    mov cl,3
    div cl
    mov dx,124*SCALE
    call meter
    jmp garage_portrait

; AL lit cells out of twelve, DX physical scanline, BX car index.
meter:
    push bx
    push ds
    pop es
    mov di,garage_bar
    mov cl,al
    xor ch,ch
    mov al,'#'
    rep stosb
    mov cx,garage_bar+12
    sub cx,di
    mov al,'-'
    rep stosb
    mov es,[fsi+FSI_SEG]
    mov si,garage_bar
    mov bx,LEFT_PAD+21*CELL
    call write_line
    pop bx
    ret
garage_title db 'VOLT RALLY  /  GARAGE',0
garage_number db '1',0
garage_total db ' / 8',0
garage_speed db 'TOP SPEED',0
garage_launch db 'ACCELERATION',0
garage_grip db 'OFF ROAD',0
garage_keys db '< > CHOOSE   ENTER RACE',0
garage_exit db 'ESC BACK',0
garage_bar times 13 db 0
garage_names dw fiero,transam,firebird,mustang,camaro,bmw,jeep,benz
%macro MODEL 2
%1 db %2
    times 26-($-%1) db ' '
    db 0
%endmacro
    MODEL fiero,    '     PONTIAC FIERO GT'
    MODEL transam,  '     PONTIAC TRANS AM'
    MODEL firebird, ' PONTIAC FIREBIRD FORMULA'
    MODEL mustang,  '     FORD MUSTANG GT'
    MODEL camaro,   ' CHEVROLET CAMARO IROC-Z'
    MODEL bmw,      '        BMW M3 E30'
    MODEL jeep,     '      JEEP WRANGLER'
    MODEL benz,     '   MERCEDES-BENZ 280 GE'

garage_portrait:
%ifdef PKG_MEGA
    mov ax,144*52
    mul bx
    mov si,ax
    mov di,320*22+88
    push ds
    mov ds,[portrait_seg]
    mov dx,52
.row:
    mov cx,72
    rep movsw
    add di,320-144
    dec dx
    jnz .row
    pop ds
%else
    ; Double the 56-dot profile in both axes. Hercules doubles again
    ; vertically. Expand one byte at a time using the HUD lookup.
    mov ax,7*20
    mul bx
    add ax,profiles
    mov si,ax
    mov dx,56*SCALE
.row:
    mov bx,dx
    mov di,[vp_rows+bx]
    add di,LEFT_PAD+26
    mov cx,7
.group:
    lodsb
    xor ah,ah
    mov bx,ax
    shl bx,1
    mov ax,[expand+bx]
    mov bl,ah
    xor bh,bh
    push bx
    mov bl,al
    shl bx,1
    mov ax,[expand+bx]
    stosw
    pop bx
    shl bx,1
    mov ax,[expand+bx]
    stosw
    loop .group
    add dx,2
    test dx,4*SCALE-1
    jz .advance
    sub si,7
.advance:
    cmp dx,136*SCALE
    jb .row
%endif
    ret
%ifndef PKG_MEGA
    %include "volt/art/profiles.inc"
%endif
