; Volt Rally, SPEC §145. One resident package per display.
%include "os88api.inc"
    OS88_HEADER 'Volt Rally', entry, 0, OS88_HIGH | OS88_HIGHMEM
%if MODE = FSXM_HERC
    %define EDITION 'Hercules   /   Wireframe'
    %define ROW_BYTES 80
    %define LEFT_PAD 5
    %define CELL 2
    %define SCALE 2
%elif MODE = FSXM_VGA13
    %define EDITION 'VGA 256    /   kern_mega'
    %define ROW_BYTES 320
    %define LEFT_PAD 0
    %define CELL 8
    %define SCALE 1
%else
    %if MODE = FSXM_CGA320
        %define EDITION 'CGA 320    /   Color'
    %else
        %define EDITION 'CGA 640    /   Monochrome'
    %endif
    %define ROW_BYTES 80
    %define LEFT_PAD 0
    %define CELL 2
    %define SCALE 1
%endif

entry:
    mov si, template
    call OSAPI_WM_CREATE
    jc .return
    mov [window], bx
    OS88_REGION_MOVABLE
    OS88_ALTENTER_ARM
    clc
.return:
    ret
template: dw 32,28,284,88,caption,window_class
    OS88_CLASS window_class, 0, PAINT, desktop, ONKEY, key, ONCLICK, launch
caption db 'Volt Rally',0
edition db EDITION,0
hint db 'Enter or click to play',0
help db 'Arrows drive   Space fires',0
    TOASTSTR unavailable, 'Display unavailable'
    TOASTSTR needmega, 'Requires kern_mega'
desktop:
    push ax
    push bx
    push cx
    push dx
    push si
%macro LABEL_LINE 2
    mov bx,[window]
    call OSAPI_WM_CONTENT
    mov cx,ax
    add cx,12
    add dx,%1
    mov si,%2
    mov ax,0f00h
    call OSAPI_FONT_RUN
%endmacro
    LABEL_LINE 8,edition
    LABEL_LINE 25,hint
    LABEL_LINE 42,help
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
key:
    cmp ax,KEY_ALTENTER
    je launch
    cmp al,13
    je launch
    ret
launch:
%ifdef PKG_MEGA
    call OSAPI_CPU_INFO
    mov si,needmega
    test ah,CPU_F_PM
    jz .toast
%endif
    call load_font
    mov bx,[window]
    mov dx,1 << MODE
    xor cx,cx
    call fsxw_pick
    jc .failed
    mov [adapter],dl
    mov ax,fullscreen
    call OSAPI_FSX_RUN
    jnc .done
.failed:
    mov si,unavailable
.toast:
    push es
    push ds
    pop es
    xor cx,cx
    call OSAPI_TOAST
    pop es
.done:
    ret

fullscreen:
    OS88_ALTENTER_SEED
    push ds
    pop es
    mov al,MODE
    mov di,fsi
    call OSAPI_FSX_MODE
    jc .return
    cmp word [fsi+FSI_STRIDE],ROW_BYTES + LEFT_PAD*2
    jne .return
%if MODE = FSXM_HERC
    cmp word [fsi+FSI_H],348
%else
    cmp word [fsi+FSI_H],200
%endif
    jne .return
    mov es,[fsi+FSI_SEG]
    mov word [page_flip],0
%if MODE = FSXM_HERC
    cmp byte [fsi+FSI_PAGES],2
    jb .single
    mov al,1
    call OSAPI_FSX_PAGE
    jc .single
    mov word [page_flip],8000h
.single:
%endif
    jmp title
.return:
    ret

page_zero:
    mov word [origin],0
    call set_start
    mov word [page_base],0
    cmp word [page_flip],0
    je .done
    xor al,al
    call OSAPI_FSX_PAGE
.done:
    ret
title:
    call page_zero
    mov byte [phase],0
    call paint_palette
    call title_screen
idle:
    mov al,FSXW_TICK
    call OSAPI_FSX_WAIT
poll:
    call os88alt_edge
    jc quit
    mov ah,1
    int 16h
    jz simulate
    xor ah,ah
    int 16h
    cmp al,27
    jne quit.command
    cmp byte [phase],0
    jne title
quit:
    call page_zero
    ret
.command:
    cmp byte [phase],2
    ja .menu
    cmp byte [phase],0
    je .menu
    or al,20h
    cmp al,'p'
    jne poll
    xor byte [phase],3
    call reset_clock
    call present
    jmp idle
.menu:
    cmp al,9
    jne .start
    call next_course
    jmp title
.start:
    mov byte [demo],0
    cmp al,13
    jne .retry
    cmp byte [phase],3
    jne start
    call next_course
    jmp start
.retry:
    or al,20h
    cmp al,'r'
    je start
    cmp al,'d'
    jne poll
    mov byte [demo],32
    jmp start
next_course:
    inc byte [course]
    and byte [course],3
    ret
start:
    call race_init
    mov byte [phase],1
    mov word [frames],0
    mov word [steps],0
    mov word [page_base],0
    call scroll_reset
    call paint_palette
    call present
    call reset_clock
    jmp idle
reset_clock:
    call OSAPI_GET_TICKS
    mov [last_tick],ax
    ret

simulate:
    cmp byte [phase],1
    jne idle
    call OSAPI_GET_TICKS
    sub ax,[last_tick]
    jz idle
    ; Cap catch-up after a stop in the debugger.
    cmp ax,4
    jbe .time
    call reset_clock
    sub word [last_tick],4
    mov ax,4
.time:
    mov [pending],al
    call read_controls
.advance:
    call race_tick
    inc word [steps]
    inc word [last_tick]
    cmp byte [finished],0
    jne .finish
    dec byte [pending]
    jnz .advance
    jmp .sound
.finish:
    mov byte [phase],3
.sound:
    xor cx,cx
    mov cl,[sfx]
    jcxz .draw
    mov byte [sfx],0
    mov ax,130
    mul cx
    mov dl,40h
    call OSAPI_SND_TONE
.draw:
    call present
    jmp poll

read_controls:
    mov al,[demo]
    mov [controls],al
    or al,al
    jnz .done
    mov di,keys
    call OSAPI_KEY_MAP
    jc .legacy
%macro DRIVE 2
    KEYMAP_TEST keys,%1
    jz %%up
    or byte [controls],%2
%%up:
%endmacro
    DRIVE KSC_UP,1
    DRIVE KSC_DOWN,2
    DRIVE KSC_LEFT,4
    DRIVE KSC_RIGHT,8
    DRIVE KSC_SPACE,16
.done:
    ret
.legacy:
%macro HELD 2
    mov al,%1
    call OSAPI_KEY_DOWN
    jnc %%up
    or byte [controls],%2
%%up:
%endmacro
    HELD KSC_UP,1
    HELD KSC_DOWN,2
    HELD KSC_LEFT,4
    HELD KSC_RIGHT,8
    HELD KSC_SPACE,16
    ret

present:
    cmp word [page_flip],0
    jne .draw
    mov al,FSXW_VSYNC
    call OSAPI_FSX_WAIT
.draw:
    call follow
    call paint_sprites
    call draw_hud
    inc word [frames]
    cmp word [page_flip],0
    je .done
    call set_start
    mov ax,[page_base]
    rol ax,1
    call OSAPI_FSX_PAGE
    xor word [page_base],8000h
.done:
    ret

window dw 0
fsi times FSI_SIZE db 0
keys times KEYMAP_BYTES db 0
page_base dw 0
page_flip dw 0
phase db 0
course db 0
controls db 0
demo db 0
frames dw 0
steps dw 0
last_tick dw 0
pending db 0

%include "os88fsxw.inc"
%include "os88alt.inc"
%include "volt/race.inc"
%include "volt/scroll.inc"
%include "volt/paint.inc"
%include "volt/front.inc"
    OS88_IMAGE_END
