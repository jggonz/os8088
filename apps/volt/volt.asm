; Volt Rally, SPEC §145. One resident package per display.
%include "os88api.inc"
%ifdef PKG_MEGA
    OS88_HEADER 'Volt Rally', entry, OS88_F_PARTS, OS88_HIGH | OS88_HIGHMEM
    %define OP_ONMOVE art_moved
    %define OP_WANT_HIFETCH
    %define OP_NO_LAZYOK
    %include "os88parts.inc"
%else
    OS88_HEADER 'Volt Rally', entry, 0, OS88_HIGH | OS88_HIGHMEM
%endif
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

%if MODE = FSXM_CGA320 || MODE = FSXM_CGA640
    %define CGA_BUFFER 1
%endif
%ifndef PKG_MEGA
; Store the sound bank across FSX entries. CGA keeps the compressed
; maps in this same claim. Rendering reuses the original file bytes.
bank_seg dw 0
bank_moved:
    mov [bank_seg],dx
    ret
save_bank:
    mov ax,(BANK_BYTES+15)/16
    mov bl,MEMP_CLAIM | MEMP_CPU
    call OSAPI_MEM_P
    jc .done
    call bank_moved
    push es
    mov es,dx
    mov si,bank_start
    xor di,di
    mov cx,BANK_BYTES
    cld
    rep movsb
    pop es
    mov ax,bank_moved
    call OSAPI_MEM_MOVABLE
    clc                         ; a refusal is no failure: the claim is made
                                ; and stays put (kern_small moves nothing, and
                                ; kern_mega refuses a claim above 1MB)
.done:
    ret
%endif

entry:
%ifndef PKG_MEGA
    call save_bank
%ifdef CGA_BUFFER
    jc .return                  ; maps required, samples optional on Hercules
%endif
%endif
%ifdef PKG_MEGA
    push es
    call load_art
    pop es
    jc .return
%endif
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
%if MODE = FSXM_CGA320
    push cx
    call road_claim
    pop cx
    mov bx,[window]
%endif
%ifdef PKG_MEGA
    ; Stage a complete mode 13h frame above conventional memory if the
    ; heap allows it. No claim or API call while ES names the canvas.
    push cx
    mov word [canvas],0
    mov ax,64000/16
    mov bl,MEMP_CLAIM | MEMP_CPU
    call OSAPI_MEM_P
    jc .direct
    mov [canvas],dx
    mov ax,canvas_moved
    call OSAPI_MEM_MOVABLE
.direct:
    pop cx
    mov bx,[window]
    or cl,FSXF_RATE
    mov dx,16384
    mov di,quarter_tick
    mov byte [armed],0
%endif
    mov ax,fullscreen
    call OSAPI_FSX_RUN
    pushf
    call vrc_release
    popf
%if MODE = FSXM_CGA320
    pushf
    call road_release
    popf
%endif
%ifdef PKG_MEGA
    mov byte [armed],0
    pushf
    mov dx,[canvas]
    or dx,dx
    jz .released
    call OSAPI_MEM_FREE
    mov word [canvas],0
.released:
    popf
%endif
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

%ifdef PKG_MEGA
; IRQ0 only publishes time. No stack use or calls inside the hook.
quarter_tick:
    cmp byte [armed],0
    je .done
    add [quarters],ax
.done:
    ret
armed db 0
quarters dw 0
fraction dw 4
canvas dw 0
canvas_moved:
    mov [canvas],dx
    ret
%endif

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
    call pcm_scan
    call vrc_first
    call audio_select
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
    mov byte [phase],0
    call audio_switch
.draw:
    call page_zero
    call paint_palette
    call title_screen
idle:
    mov al,FSXW_TICK
    call OSAPI_FSX_WAIT
    cmp byte [phase],1
    je poll
    call audio_score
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
    call audio_close
    call page_zero
    ret
.command:
    mov dl,al
    or dl,20h
    cmp dl,'m'
    jne .effects
    xor byte [audio_music],1
    cmp byte [phase],1
    je poll
    jmp .switch
.effects:
    cmp dl,'s'
    jne .other_key
    xor byte [audio_effects],1
    cmp byte [phase],1
    je .switch
    call audio_stop_tone
    jmp poll
.switch:
    call audio_switch
    jmp poll
.other_key:
    cmp byte [phase],4
    je choose_car
%if MODE = FSXM_CGA320
    mov ah,al
    or ah,20h
    cmp ah,'c'
    jne .other
    inc byte [palette_index]
    cmp byte [palette_index],PALETTE_COUNT
    jb .apply
    mov byte [palette_index],0
.apply:
    call paint_palette
    jmp poll
.other:
%endif
    cmp byte [phase],2
    ja .menu
    cmp byte [phase],0
    je .menu
    or al,20h
    cmp al,'p'
    jne poll
    xor byte [phase],3
    call audio_switch
    call reset_clock
    call present
    jmp idle
.menu:
%if MODE = FSXM_CGA320
    cmp byte [phase],0
    jne .tab
    cmp word [road_banks+2],0
    je .tab
    mov ah,al
    or ah,20h
    cmp ah,'f'
    jne .tab
    xor byte [road_detail],1
    jmp title.draw
.tab:
%endif
    cmp al,9
    jne .start
    mov byte [phase],0
    call change_course
    jmp title.draw
.start:
    mov byte [demo],0
    cmp al,13
    jne .retry
    cmp byte [phase],3
    jne garage
    mov byte [phase],4
    call change_course
    jmp garage.draw
.retry:
    or al,20h
    cmp al,'r'
    jne .demo
    cmp byte [phase],3
    je start
    jmp poll
.demo:
    cmp al,'d'
    jne poll
    mov byte [demo],32
    jmp start
change_course:
    cmp word [pcm_ring],0
    jne .change
    call audio_close
.change:
    call next_course
    call audio_select
    cmp word [pcm_ring],0
    jne .click
    call audio_claim
.click:
    mov ax,660
    jmp audio_click
choose_car:
    cmp al,13
    je start
    cmp ah,4bh
    je .left
    cmp ah,4dh
    jne poll
    inc byte [model]
    jmp .wrap
.left:
    dec byte [model]
.wrap:
    and byte [model],7
    mov al,48
    mul byte [model]
    add ax,330
    call audio_click
    call garage_card
    jmp idle
garage:
    mov byte [phase],4
    cmp byte [pcm_files],0
    je .draw
    call audio_switch
.draw:
    call page_zero
    call garage_screen
    jmp idle
start:
    call audio_close
    call race_init
    mov byte [phase],1
    mov word [frames],0
    mov word [steps],0
    mov word [page_base],0
    call scroll_reset
%ifdef PKG_MEGA
    call trail_reset
    mov word [track_head],0
    mov byte [tide_phase],0
    push es
    push ds
    pop es
    mov di,rubber_x
    xor ax,ax
    mov cx,32
    rep stosw
    pop es
    mov byte [last_heading],0
    mov byte [armed],1
    call save_positions
%endif
    call paint_palette
    call present
    mov byte [audio_ground],0
    mov byte [audio_turn],0
    call audio_claim
    call reset_clock
    jmp poll
reset_clock:
%ifdef PKG_MEGA
    mov word [fraction],4
    mov ax,[quarters]
%else
    call OSAPI_GET_TICKS
%endif
    mov [last_tick],ax
    ret

simulate:
    cmp byte [phase],1
    jne idle
%ifdef PKG_MEGA
    ; Wait only if the previous presentation finished in this same
    ; quarter. If drawing ran long, skip directly to the latest sample.
    mov ax,[quarters]
    sub ax,[last_tick]
    cmp ax,4
    jae .tick
    cmp ax,[fraction]
    je .wait
    cmp word [fraction],4
    jne .between
.wait:
    mov al,FSXW_FRAME
    call OSAPI_FSX_WAIT
    jmp poll
.between:
    mov [fraction],ax
    jmp .draw
.tick:
    mov dx,ax
    and dx,3
    mov [fraction],dx
    shr ax,1
    shr ax,1
%else
    call OSAPI_GET_TICKS
    sub ax,[last_tick]
    jz idle
%endif
    ; Cap catch-up after a stop in the debugger.
    cmp ax,4
    jbe .time
    call reset_clock
%ifdef PKG_MEGA
    sub word [last_tick],16
    mov word [fraction],0
%else
    sub word [last_tick],4
%endif
    mov ax,4
.time:
    mov [pending],al
    call read_controls
.advance:
%ifdef PKG_MEGA
    call save_positions
    add word [last_tick],4
%else
    inc word [last_tick]
%endif
    call race_tick
%ifdef PKG_MEGA
    call tyre_sample
    call trail_sample
%endif
    inc word [steps]
    cmp byte [finished],0
    jne .finish
    call audio_tick
    dec byte [pending]
    jnz .advance
    jmp .draw
.finish:
%ifdef PKG_MEGA
    mov word [fraction],4
%endif
    mov byte [phase],3
    call audio_switch
    mov ax,440
    cmp byte [place],1
    jne .finish_tone
    mov ax,660
.finish_tone:
    call audio_click
.draw:
    call present
    jmp poll

read_controls:
    mov al,[demo]
    mov [controls],al
    or al,al
    jnz .fire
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
.fire:
    HELD KSC_SPACE,16
    ret

present:
%ifdef PKG_MEGA
    call tide
%endif
%if MODE = FSXM_CGA320
    ; On the cached course all composition is in RAM. Use the time
    ; before retrace to finish both halves of each vehicle.
    cmp byte [road_fine],0
    je .normal
    call follow
    call paint_sprites
    mov al,FSXW_VSYNC
    call OSAPI_FSX_WAIT
    call road_show
    jmp .shown
.normal:
%endif
%ifndef PKG_MEGA
    cmp word [page_flip],0
    jne .draw
    mov al,FSXW_VSYNC
    call OSAPI_FSX_WAIT
.draw:
%else
    cmp word [canvas],0
    je .direct
    mov es,[canvas]
    call draw_view
    mov es,[fsi+FSI_SEG]
    mov al,FSXW_VSYNC
    call OSAPI_FSX_WAIT
    push ds
    mov ds,[canvas]
    xor si,si
    xor di,di
    mov cx,32000
    rep movsw
    pop ds
    jmp .shown
.direct:
    mov al,FSXW_VSYNC
    call OSAPI_FSX_WAIT
%endif
    call draw_view
.shown:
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

draw_view:
    call follow
%ifdef PKG_MEGA
    call night_lights
    call tyre_paint
    call trail_paint
%endif
    call paint_sprites
%if MODE = FSXM_CGA320
    cmp byte [road_fine],0
    je .regular
    jmp road_show
.regular:
%endif
%if MODE = FSXM_CGA320 || MODE = FSXM_CGA640
    call flush_patches
%endif
    call draw_hud
    ; Publish the new origin only after its top row has been filled.
    cmp word [page_flip],0
    jne .hidden
    call set_start
.hidden:
    ret

window dw 0
fsi times FSI_SIZE db 0
keys times KEYMAP_BYTES db 0
page_base dw 0
page_flip dw 0
phase db 0
course db 4
controls db 0
demo db 0
frames dw 0
steps dw 0
last_tick dw 0
pending db 0

%include "os88fsxw.inc"
%include "os88alt.inc"
%include "volt/race.inc"
%include "volt/audio.inc"
%include "volt/pcm.inc"
%include "volt/engine.inc"
%include "volt/course.inc"
%include "volt/scroll.inc"
%include "volt/paint.inc"
%include "volt/front.inc"
%ifdef CGA_BUFFER
    ; Keep paths and the offset table. Everything from map0 is reusable.
    %include "volt/art/world.inc"
    bank_start equ map0
%else
    bank_start equ $
%endif
    engine_samples:
    %include "volt/art/engines.inc"
    ENGINE_BYTES equ $-engine_samples
    %if ENGINE_BYTES != 8*512
        %error "two crank cycles per garage car"
    %endif
    BANK_BYTES equ $-bank_start
%ifdef CGA_BUFFER
    shadow equ map0
%if MODE = FSXM_CGA320
    VOLT_SCRATCH equ ROAD_UNDO+16*3*360-BANK_BYTES
%else
    VOLT_SCRATCH equ 16384-BANK_BYTES
%endif
%elifdef PKG_MEGA
    %include "volt/trail.inc"
; Fetch separately so each conventional staging claim can move above
; 1 MB before the next read. The optional course loads between races.
load_art:
    call OSAPI_CPU_INFO
    test ah,CPU_F_PM
    jz .real
    call op_load
    jc .out
    xor cx,cx
    xor di,di
    mov si,op_table+OP_T_ROWS
.total:
    add cx,[si+OP_R_ZKB]
    adc di,0
    add si,OP_ROW
    cmp si,op_table+OP_T_ROWS+3*OP_ROW
    jb .total
    mov dx,di
    call OSAPI_FS_OP
    pushf
    xor ax,ax
.fetch:
    push ax
    call op_fetch
    pop ax
    jc .end
    call op_movable
    inc ax
    cmp ax,3
    jb .fetch
    call art_moved
    clc
.end:
    pop ax
    pushf
    test al,1
    jnz .kept
    xor cx,cx
    xor dx,dx
    call OSAPI_FS_OP
.kept:
    popf
.out:
    ret
.real:
    clc                         ; launch will explain the required edition
    ret
art_moved:
    xor al,al
    call op_seg
    mov [cars_seg],ax
    mov al,1
    call op_seg
    mov [cars_seg+2],ax
    mov al,2
    call op_seg
    mov [portrait_seg],ax
    ret
cars_seg times 2 dw 0
portrait_seg dw 0
ferry_seg times 8 dw 0
    OS88_PARTS_BEGIN 3
%rep 3
    OS88_PART OP_ASSET, OP_LAZY | OP_COMP
%endrep
    OS88_PARTS_END
    VOLT_SCRATCH equ OP_BSS
%else
    VOLT_SCRATCH equ -ENGINE_BYTES  ; Hercules reuses the samples for the map
%endif
    ; The loader can use the empty map buffer to decompress in place.
    ; Keep it beyond both the CGA mirror and the VGA parts workspace.
    vr_cells equ os88_image_end + VOLT_SCRATCH
    OS88_BSS VOLT_SCRATCH + VR_CELLS_BYTES
    OS88_IMAGE_END
