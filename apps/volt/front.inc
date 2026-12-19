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
    xor al,[ground]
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
    call clear_view
    mov si,logo
    jmp title_logo
clear_view:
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
    ret
title_logo:
    mov bx,16*SCALE
    xor cx,cx
.row:
    mov di,[vp_rows+bx]
    add di,LEFT_PAD
    add bx,2
%if MODE = FSXM_CGA320
    ; The 5,760-byte packed logo fits in the unused course buffer.
    call unpack_cells
    mov si,vr_cells
.copy:
    mov di,[vp_rows+bx]
    mov cx,40
    rep movsw
    add bx,2
    cmp bx,(8+72)*2
    jb .copy
%else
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
%endif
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
%if MODE = FSXM_CGA320
    cmp word [road_banks+2],0
    je .normal
    cmp byte [road_detail],0
    jne .smooth
    LINE TOP+GAP*4+8,2,detail_line,15
    ret
.smooth:
    LINE TOP+GAP*4+8,2,smooth_line,15
    ret
.normal:
    LINE TOP+GAP*4+8,2,format_line,15
    ret
detail_line db 'F FULL DETAIL',0
smooth_line db 'F SMOOTH',0
%else
    LINE TOP+GAP*4+8,2,format_line,15
    ret
%endif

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
    je .status
    mov word [running+1],'AI'
.status:
    ; Reuse the last five cells. Blank the tail on DRIFT -> AIR.
    mov word [handling+3],'  '
    cmp byte [altitude],0
    je .ground
    mov word [handling],'AI'
    mov byte [handling+2],'R'
    jmp .state
.ground:
    cmp byte [vr_slip],0
    je .clear
    mov word [handling],'DR'
    mov word [handling+2],'IF'
    mov byte [handling+4],'T'
    jmp .state
.clear:
    mov word [handling],'  '
    mov byte [handling+2],' '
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
    cmp si,running
    jne .standard
    cmp byte [course],4
    jne .standard
    call ferry_hud
    ret
.standard:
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
    ; Re-expand only glyphs that changed. Keep the result in bank
    ; order, so a normal HUD scanline is just one REP MOVSW.
    xor di,di
.char:
    lodsb
%if MODE = FSXM_CGA320
    ; Keep the tint in the spare cache byte. A pause or finish can
    ; change the ink even when the same letter stays in the same cell.
    mov ah,0ffh
    cmp byte [phase],1
    jne .ready
    cmp di,2*(rank_digit-running-4)
    jb .ready
    mov ah,55h
    cmp di,2*(ammo_digit-running-4)
    jb .ready
    mov ah,0aah
.ready:
    cmp [hud_text+di],ax
    je .next
    mov [hud_text+di],ax
    mov dl,ah
    mov dh,ah
%else
    cmp [hud_text+di],al
    je .next
    mov [hud_text+di],al
%endif
    push si
    sub al,32
    xor ah,ah
    shl ax,1
    shl ax,1
    shl ax,1
    mov si,font
    add si,ax
%assign L 0
%rep 8
    lodsb
    xor ah,ah
    shl ax,1
    mov bx,ax
    mov ax,[expand+bx]
%if MODE = FSXM_CGA320
    and ax,dx
%endif
    mov [hud_bits+di+L*PITCH],ax
%assign L L+1
%endrep
    pop si
.next:
    add di,2
    cmp di,PITCH
    jb .char
    mov si,hud_bits
    mov di,[origin]
    mov dl,4
.pair:
%macro HUD_LINE 2
    push di
    mov cx,COLS
    mov ax,8192
    sub ax,di
    add di,[page_base]
    add di,%1*BANKS*4096+%2*8192
    cmp ax,PITCH
    jae %%copy
    mov cx,ax
    shr cx,1
    rep movsw
    sub di,8192
    mov cx,PITCH
    sub cx,ax
    shr cx,1
%%copy:
    rep movsw
    pop di
%endmacro
%assign B 0
%rep 2
    HUD_LINE B,0
%if BANKS = 4
    sub si,PITCH
    HUD_LINE B,1
%endif
%assign B B+1
%endrep
    add di,PITCH
    and di,1fffh
    dec dl
    jnz .pair
%endif
    ret

%ifndef PKG_MEGA
hud_text times PITCH db 0
hud_bits times PITCH*8 db 0
%endif

%include "volt/garage.inc"
course_names dw dock_line,ridge_line,pine_line,neon_line,ferry_line
ferry_line db '+  '
course_title times 14 db ' '
    db ' [TAB]',0
pine_line db '03  PINE PASS   [TAB]',0
neon_line db '04  NEON BAY    [TAB]',0
dock_line db '01  DOCK RUN    [TAB]',0
ridge_line db '02  RIDGE CUT   [TAB]',0
play_line db 'ENTER  GARAGE  D DEMO',0
drive_line db 'UP GAS  DOWN+TURN DRIFT',0
fire_line db 'SPACE  FIRE    P PAUSE',0
%if MODE = FSXM_CGA320
exit_line db 'ESC    BACK    C COLORS',0
%else
exit_line db 'ESC    BACK',0
%endif
format_line db '2 RAMPS/LAP',0
running db ' P1  LV'
level_digit db '1  LAP '
lap_digit db '1/3  POS '
rank_digit db '1/4  RKT '
ammo_digit db '5  '
handling db '     '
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

%ifdef PKG_MEGA
ground db 0
ferry_hud:
    push es
    push ds
    pop es
    mov si,course_title
    mov di,harbor+1
    mov cx,7
    rep movsw
    pop es
    mov al,[lap_digit]
    mov [harbor_lap],al
    mov al,[rank_digit]
    mov [harbor_rank],al
    mov al,[ammo_digit]
    mov [harbor_ammo],al
    mov ax,[handling]
    mov [harbor_handling],ax
    mov ax,[handling+2]
    mov [harbor_handling+2],ax
    mov al,[handling+4]
    mov [harbor_handling+4],al
    mov ax,[running+1]
    mov [harbor_driver],ax
    ; The XOR in glyph composes the foreground with the green ground.
    mov byte [ground],172
    LINE 0,0,harbor,31
    mov byte [ground],0
    mov di,2560
    mov ax,0b3b3h
    mov cx,160
    rep stosw
    ret
harbor times 16 db ' '
harbor_driver db 'P1 L'
harbor_lap db '1/3 P'
harbor_rank db '1/4 RKT '
harbor_ammo db '5 '
harbor_handling db '     '
    times 40-($-harbor) db ' '
    db 0
%endif
