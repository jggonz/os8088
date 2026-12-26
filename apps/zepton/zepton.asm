; ZEPTON, SPEC.md 151. A native 8086 remake of REZ's PICO-8 game.
; One package for every display. See README.TXT and art/README.md.
%include "os88api.inc"
    OS88_HEADER 'Zepton', entry, 0, OS88_HIGH | OS88_HIGHMEM

RATE  equ 19886                 ; 60.0 Hz on channel 0
BURST equ 8                     ; steps a frame before the game slows

entry:
    push es
    push ds
    pop es
    cld
    mov di,bss_from             ; the loader zeroes this, a relaunch may not
    call load_state
    pop es
    mov si,template
    call OSAPI_WM_CREATE
    jc .out
    mov [window],bx
    OS88_REGION_MOVABLE
    OS88_ALTENTER_ARM
    clc
.out:
    ret
template: dw 40,30,312,104,caption,window_class
    OS88_CLASS window_class, 0, PAINT, desktop, ONKEY, key, ONCLICK, launch
caption db 'Zepton',0
line1 db 'ZEPTON, a game by REZ',0
line2 db 'Enter or click to play',0
line3 db 'Arrows fly   X guns   Z missile',0
line4 db 'X and Z together: laser beam',0
line5 db 'P pause  M mouse  I invert  Esc quit',0
    TOASTSTR unavailable, 'Display unavailable'

desktop:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov di,lines
.line:
    mov bx,[window]
    call OSAPI_WM_CONTENT
    mov cx,ax
    add cx,10
    add dx,[di]
    mov si,[di+2]
    mov ax,0F00h
    call OSAPI_FONT_RUN
    add di,4
    cmp di,lines_end
    jb .line
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
lines dw 6,line1, 22,line2, 38,line3, 52,line4, 66,line5
lines_end:

key:
    cmp ax,KEY_ALTENTER
    je launch
    cmp al,13
    je launch
    ret

launch:
    mov bx,[window]
    mov dx,(1 << FSXM_CGA320) | (1 << FSXM_HERC) | (1 << FSXM_VGA0D)
    xor cx,cx
    call fsxw_pick
    jc .failed
    mov [adapter],dl
    mov byte [video_mode],FSXM_VGA0D
    test al,1 << FSXM_VGA0D
    jnz .mode
    mov byte [video_mode],FSXM_CGA320
    test al,1 << FSXM_CGA320
    jnz .cga
    mov byte [video_mode],FSXM_HERC
    jmp .mode
.cga:
    mov byte [adapter],VID_CGA
.mode:
    push cx
    call OSAPI_VIDEO            ; the pointer's span
    mov [mouse_w],ax
    mov [mouse_h],bx
    call OSAPI_CPU_INFO         ; how much to draw: 1, 2, 3 change it
    mov [cpu_type],al
    mov byte [detail],0
    cmp al,CPU_286
    jb .detail
    mov byte [detail],2
.detail:
    call set_detail
    pop cx
    mov byte [rated],1
    mov word [beats],0
    mov bx,[window]
    push cx
    or cl,FSXF_RATE
    mov dx,RATE
    mov di,beat
    mov ax,fullscreen
    call OSAPI_FSX_RUN
    pop cx
    jnc .done
    mov byte [rated],0          ; kern_small has no rate: count its ticks
    mov bx,[window]
    mov ax,fullscreen
    call OSAPI_FSX_RUN
    jnc .done
.failed:
    push es
    push ds
    pop es
    mov si,unavailable
    xor cx,cx
    call OSAPI_TOAST
    pop es
    ret
.done:
    jmp save_state

beat:                           ; IRQ0's hook: only the time
    add [beats],ax
    ret

; clock - AX = sixtieths since the bracket began. Keeps the rest.
clock:
    mov ax,[beats]
    cmp byte [rated],0
    jne .out
    push cx
    push dx
    call OSAPI_GET_TICKS        ; 60/18.2065 = 3.2955 = 216/65.54
    mov cx,ax
    mov dx,19374                ; .2955 * 65536... the fraction
    mul dx
    mov ax,cx
    shl ax,1
    add ax,cx
    add ax,dx
    pop dx
    pop cx
.out:
    ret

set_detail:
    mov bl,[detail]
    xor bh,bh
    mov al,[detail_rows+bx]
    mov [far_rows],al
    mov al,[detail_smoke+bx]
    mov [smoke_mask],al
    shl bx,1
    mov ax,[detail_stars+bx]
    mov [star_n],ax
    ret
detail_rows  db 16,32,48
detail_smoke db 3,1,0
detail_stars dw 48,140,STARS

fullscreen:
    OS88_ALTENTER_SEED
    push ds
    pop es
    cld
    mov al,[video_mode]
    mov di,fsi
    call OSAPI_FSX_MODE
    jnc .ready
    ret
.ready:
    mov cx,NZ                   ; row addresses
    mov di,row_ofs
    mov ax,cells
.rows:
    stosw
    add ax,ROWB
    loop .rows
    mov si,pal_id
    mov di,pal_tmp
    mov cx,8
    rep movsw
    call puff_init
    call video_init
    call OSAPI_GET_TICKS
    xor [seed],ax
    call sound_open
    call clock
    mov [snd_last],ax
    mov word [score],0
    mov al,1
    call set_mode

.loop:
    call controls
    jc .leave
    call clock
    mov bx,ax
    sub ax,[last]
    jnz .steps
    mov al,FSXW_FRAME
    call OSAPI_FSX_WAIT
    jmp .loop
.steps:
    mov [last],bx
    cmp ax,BURST
    jbe .count
    mov ax,BURST
.count:
    mov [steps],al
    mov [todo],al
    cmp byte [paused],0
    jne .show
.step:
    cmp byte [mode_],0
    jne .menu
    call step
    jmp .stepped
.menu:
    call menu_step
.stepped:
    call sound                  ; an 8088's frame outlasts a note
    dec byte [todo]
    jnz .step
    call pressed
.show:
    call sound
    cmp byte [paused],0
    jne .loop
    call frame_begin
    cmp byte [mode_],0
    jne .page
    call game_frame
    jmp .drawn
.page:
    call menu_frame
.drawn:
    call frame_show
    push ds
    pop es
    inc word [frames]
    call govern
    jmp .loop
.leave:
    push ds
    pop es
    call sound_quiet
    ret

; govern - a machine that cannot hold 12 frames a second draws less.
govern:
    cmp byte [manual],0
    jne .out
    mov al,[steps]
    add [gov_steps],al
    inc byte [gov_n]
    test byte [gov_n],15
    jnz .out
    mov al,[gov_steps]
    mov byte [gov_steps],0
    cmp al,16*5
    jbe .out
    cmp byte [mode_],0
    jne .out
    cmp byte [detail],0
    je .out
    dec byte [detail]
    call set_detail
.out:
    ret

; set_mode - AL = 0 game, 1 title, 2 scores.
set_mode:
    mov [mode_],al
    mov byte [paused],0
    push ax
    call ground
    pop ax
    cmp al,0
    jne .page
    mov al,0FFh
    call music
    call game_init
    jmp .set
.page:
    push ax
    call menu_init
    pop ax
    cmp al,1
    mov al,0
    je .song
    mov al,8
.song:
    call music
.set:
    mov byte [bar_seen+1],0FFh  ; the menu drew over it
    mov byte [bar_seen+5],0FFh
    mov byte [wait_press],16
    call clock
    mov [last],ax
    ret

; pressed - a fresh trigger turns the page: title, game, scores, title.
pressed:
    mov al,[pad_new]
    mov byte [pad_new],0
    test al,B_O | B_X
    jz .out
    cmp byte [wait_press],0
    jne .out
    mov al,[mode_]
    cmp al,0
    jne .page
    cmp byte [energy],0
    jne .out
    mov al,2
    jmp set_mode
.page:
    dec al                      ; title to game, scores to title
    jmp set_mode
.out:
    ret

; controls - keys, mouse, commands. CF = 1 leaves the bracket.
controls:
    mov di,keys
    call OSAPI_KEY_MAP
    jnc .mapped
    ; kern_small has no whole map: ask for each key we use
    push es
    push ds
    pop es
    xor ax,ax
    mov cx,KEYMAP_BYTES/2
    rep stosw
    pop es
    mov si,pad_keys
.ask:
    lodsw
    or al,al
    jz .mapped
    call OSAPI_KEY_DOWN
    jnc .ask
    mov bl,al
    xor bh,bh
    mov cl,3
    shr bx,cl
    mov cl,al
    and cl,7
    mov ah,1
    shl ah,cl
    or [keys+bx],ah
    jmp .ask
.mapped:
    xor dl,dl
    xchg dl,[tapped]            ; a tap shorter than a slow frame still counts
    mov si,pad_keys
.key:
    lodsw
    or al,al
    jz .mouse
    mov bl,al
    xor bh,bh
    mov cl,3
    shr bx,cl
    mov cl,al
    and cl,7
    mov al,[keys+bx]
    shr al,cl
    test al,1
    jz .key
    or dl,ah
    jmp .key
.mouse:
    cmp byte [mouse_on],0
    je .padded
    push dx
    call OSAPI_MOUSE
    push ax
    push dx
    mov ax,cx
    mov bx,[mouse_w]
    call .span
    mov [mouse_x],ax
    pop ax
    mov bx,[mouse_h]
    call .span
    mov [mouse_y],ax
    pop ax
    pop dx
    test al,1
    jz .nogun
    or dl,B_X
.nogun:
    test al,2
    jz .padded
    or dl,B_O
.padded:
    mov al,[pad]
    not al
    and al,dl
    or [pad_new],al
    mov [pad],dl
    call os88alt_edge
    jc .out
.typed:
    mov ah,1
    int 16h
    jz .stay
    xor ah,ah
    int 16h
    cmp al,27
    jne .letter
    cmp byte [mode_],1
    je .quit
    mov al,1                    ; Esc: back to the title, then out
    call set_mode
    jmp .typed
.quit:
    stc
.out:
    ret
.stay:
    clc
    ret
.letter:
    mov si,pad_keys
    mov dx,ax
.tap:
    lodsw
    or al,al
    jz .command
    cmp al,dh
    jne .tap
    or [tapped],ah
    jmp .typed
.command:
    mov al,dl
    cmp al,'1'
    jb .typed
    cmp al,'3'
    ja .alpha
    sub al,'1'
    mov [detail],al
    mov byte [manual],1
    call set_detail
    cmp byte [mode_],0
    je .typed
    call menu_init
    jmp .typed
.alpha:
    or al,20h
    cmp al,'p'
    jne .notpause
    cmp byte [mode_],0
    jne .typed
    xor byte [paused],1
    call sound_quiet
    call clock
    mov [last],ax
    jmp .typed
.notpause:
    cmp al,'m'
    jne .notmouse
    xor byte [mouse_on],1
    jmp .changed
.notmouse:
    cmp al,'i'
    jne .notinvert
    xor byte [invert],1
.changed:
    mov byte [scores_new],1
    jmp .typed
.notinvert:
    cmp al,'s'
    jne .typed
    xor byte [snd_on],1
    mov byte [scores_new],1
    call sound_quiet
    mov al,[song]
    call music
    jmp .typed
.span:                          ; AX of BX pixels: 0..127
    mov cl,7
    xor dx,dx
    mov cx,128
    mul cx
    div bx
    cmp ax,127
    jbe .in
    mov ax,127
.in:
    ret
; scan code, button. PICO-8's own keys, with Space and Ctrl beside them.
pad_keys db KSC_LEFT,B_LEFT, KSC_RIGHT,B_RIGHT, KSC_UP,B_UP, KSC_DOWN,B_DOWN
         db 2Ch,B_O, 2Eh,B_O, 31h,B_O, 1Dh,B_O
         db 2Dh,B_X, 2Fh,B_X, KSC_SPACE,B_X, KSC_ENTER,B_X, 0,0

; --- SYSTEM\APPDATA\ZEPTON.DAT ---------------------------------------------------
STATE_B equ 24
load_state:
    mov byte [snd_on],1
    mov si,state_name
    mov bx,state
    mov cx,STATE_B
    xor dx,dx
    call od_read
    jc .fresh
    cmp ax,STATE_B
    jne .fresh
    cmp word [state],'ZP'
    jne .fresh
    mov ax,[state+2]
    and al,1
    mov [mouse_on],al
    and ah,1
    mov [invert],ah
    mov al,[state+4]
    and al,1
    mov [snd_on],al
    ret
.fresh:
    mov di,scores
    mov cx,8
    xor ax,ax
    rep stosw
    ret
save_state:
    cmp byte [scores_new],0
    je .out
    mov byte [scores_new],0
    mov word [state],'ZP'
    mov al,[mouse_on]
    mov [state+2],al
    mov al,[invert]
    mov [state+3],al
    mov al,[snd_on]
    mov [state+4],al
    push es
    push ds
    pop es
    mov si,state_name
    mov bx,state
    mov cx,STATE_B
    mov di,state_stamp
    call od_write
    pop es
.out:
    ret
state_name db 'ZEPTON.DAT',0
state_stamp db 0

pal_id db 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15

%include "os88fsxw.inc"
%include "os88alt.inc"
%include "os88data.inc"
%include "zepton/video.inc"
%include "zepton/terrain.inc"
%include "zepton/game.inc"
%include "zepton/draw.inc"
%include "zepton/menu.inc"
%include "zepton/sound.inc"
%include "zepton/art/cart.inc"

; --- zeroed memory -----------------------------------------------------------------
%assign Z 0
%macro RES 2
%1 equ os88_image_end + Z
%assign Z Z+(%2)
%endmacro
bss_from equ os88_image_end
    RES window,2
    RES fsi,FSI_SIZE
    RES keys,KEYMAP_BYTES
    RES beats,2
    RES last,2
    RES frames,2
    RES seed,2
    RES state,8
    RES scores,16
    RES mouse_w,2
    RES mouse_h,2
    RES mouse_x,2
    RES mouse_y,2
    RES star_n,2
    RES draw_seg,2
    RES pg_ofs,2
    RES pg_size,2
    RES d_rect,2
    RES d_pset,2
    RES pal_ptr,2
    RES clip_y1,2
    RES sp_x,2
    RES sp_y,2
    RES sp_n,2
    RES sp_tab,2
    RES sp_pat,32
    RES puff_bits,256
    RES bar_seen,8
    RES flipped,2
    RES ci_x,2
    RES ci_y,2
    RES ci_w,2
    RES ci_h,2
    RES ci_e,2
    RES ln_x,2
    RES ln_y,2
    RES ln_sx,2
    RES ln_sy,2
    RES ln_dx,2
    RES ln_dy,2
    RES tx_x,2
    RES tx_y,2
    RES zf,2
    RES px,2
    RES py,2
    RES cam_x,2
    RES cam_y,2
    RES vx_row,2
    RES vx_py,2
    RES vx_base,2
    RES vx_ry,2
    RES vx_bh,1                 ; vx_bw must follow
    RES vx_bw,1
    RES t_cells,2
    RES t_fog,2
    RES t_sea,4
    RES t_firstc,2
    RES t_xend,2
    RES list_p,2
    RES loop_n,2
    RES hit_at,2
    RES msl_v,2
    RES in_x,2
    RES in_y,2
    RES ob,2
    RES ob_w,2
    RES ob_h,2
    RES ob_r,2
    RES bt_g,2
    RES bt_x,2
    RES bt_y,2
    RES bt_d,2
    RES st_dx,2
    RES age,2
    RES size_,2
    RES tail_ink,2
    RES tail_z,2
    RES la_x,2
    RES la_y,2
    RES la_z,2
    RES pt_x,2
    RES pt_y,2
    RES ship_pl,7*PL_B
    RES near_n,2
    RES tg_x,2
    RES tg_y,2
    RES tg_w,2
    RES tg_h,2
    RES tp_y,2
    RES nb_rest,2
    RES sf_z,2
    RES sf_a,2
    RES sf_x,2
    RES sf_y,2
    RES sf_n,2
    RES sf_dz,2
    RES sf_zi,2
    RES sf_now,2
    RES p3_r,2
    RES p3_z,2
    RES tr_y,2
    RES sc_ptr,2
    RES sc_src,2
    RES sc_has,16
    RES lg_n,2
    RES tri_xy,48
    RES snd_last,2
    RES snd_dt,2
    RES song_left,2
    RES tone_hz,2
    RES chans,4*CH_B
    RES patch_buf,12
    RES pal_tmp,16
    RES nib_pat,32
    RES row_ofs,NZ*2
    RES nib_row,0                ; a card has one or the other
    RES pl_ofs,260
    RES adapter,1
    RES video_mode,1
    RES cpu_type,1
    RES detail,1
    RES manual,1
    RES gov_steps,1
    RES gov_n,1
    RES rated,1
    RES mode_,1
    RES paused,1
    RES pad,1
    RES pad_new,1
    RES tapped,1
    RES mouse_on,1
    RES invert,1
    RES scores_new,1
    RES steps,1
    RES todo,1
    RES page,1
    RES ink,1
    RES pl_col,1
    RES pl_msk,1
    RES bar_new,1
    RES planar,1                ; 0 nibbles, 1 EGA, 2 VGA
    RES sc_ink,1
    RES sc_bit,1
    RES sc_wd,1
    RES sc_ht,1
    RES sc_c,1
    RES sp_two,1
    RES puff_step,1
    RES sp_h,1
    RES vx_j,1
    RES vx_bt,1
    RES vx_bc,1
    RES az,1
    RES t_i,1
    RES t_k,1
    RES t_fog0,1
    RES t_bot,1
    RES far_rows,1
    RES smoke_mask,1
    RES bt_n,1
    RES n_left,1
    RES n_seg,1
    RES sk_y,1
    RES frame_n,1
    RES tg_ink,1
    RES nb_red,1
    RES hist,1
    RES sf_k,1
    RES sf_c,1
    RES sf_j,1
    RES tr_i,1
    RES lg_j,1
    RES lg_edge,1
    RES lg_face,1
    RES snd_on,1
    RES snd_fm,1
    RES snd_ch,1
    RES snd_turn,1
    RES snd_fresh,1
    RES song,1
; A new game clears from here ...
    RES zero_from,0
    RES now,2
    RES t,2
    RES t_frac,2
    RES tn,2
    RES dist,2
    RES d_frac,2
    RES d_step,2
    RES speed,2
    RES si_,2
    RES sx,2
    RES sy,2
    RES ix,2
    RES iy,2
    RES mx,2
    RES my,2
    RES score,2
    RES target,2
    RES target_z,2
    RES target_x,2
    RES target_y,2
    RES target_d,2
    RES beam_t,2
    RES foe_top,2
    RES trail_x,16              ; trail_y must follow
    RES trail_y,16
    RES energy,1
    RES shield,1
    RES shake,1
    RES level_,1
    RES ring,1
    RES new_row,1
    RES wait_press,1
    RES gun,1
    RES gun_t,1
    RES tube,1
    RES tube_t,1
    RES beam,1
    RES flash,1
    RES locked,1
    RES aim_h,1
    RES aim_i,1
    RES hit_i,1
    RES smoke_i,1
    RES spark_i,1
    RES zero_pad,1
    RES foes,FOE_N*FOE_B
    RES opts,OPT_N*OPT_B
    RES bullets,BUL_N*BUL_B
    RES missiles,MSL_N*MSL_B
    RES lasers,LSR_N*LSR_B
    RES aim_f,1
    RES smokes,SMO_N*PRT_B
    RES sparks,EXP_N*PRT_B      ; smokes and sparks are marked free together
    RES zero_to,0
; ... to here.
    RES stars,64
    RES row_max,NZ
    RES t_x,NX+2
    RES t_y,36
    RES row_z,NZ*2
    RES hidden,128
    RES near_puffs,0            ; the terrain is done with its list by then
    RES list,LIST_MAX*6
    RES cells,NZ*ROWB
    RES surface,128*64
    OS88_BSS Z
    OS88_IMAGE_END
