; WireBall (SPEC.md 109): one court, two computers, a null modem - or the
; network, from a WireGames room (109.8).
; The serial lifetime and UART rate callback are wholly inside FSX.
%include "os88api.inc"
%include "netpkg.inc"
    OS88_HEADER 'WIREBALL', wb_entry, 1, OS88_HIGH | OS88_HIGHMEM
    OS88_ICON16
    dw 0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff
    dw 0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff
    dw 0x8001,0xa005,0xa005,0xa005,0xa005,0x8001,0x8181,0x8181
    dw 0x8001,0x8421,0x8241,0x8181,0x8001,0xa005,0xa005,0x8001
    OS88_ICON16_END

WB_ROWS equ 20
WB_PH equ 4
WB_JSLEW equ 4                  ; the stick's slew: quarter rows per physics step
WB_PMAX equ (WB_ROWS-WB_PH)*4
WB_YMAX equ WB_ROWS*4-2
WB_TIMEOUT equ 55
WB_FRAME equ 30
WB_PROTOCOL equ 3
WB_SPEED_MIN equ 8
WB_SPEED_MAX equ 16
WB_HELLO equ 0
WB_STATE equ 1
WB_INPUT equ 2
WB_BYE equ 3
; Per-port state, indexed by SI. Only advertised standard UARTs are touched.
WP_BASE equ 0
WP_LCR equ 2
WP_IER equ 3
WP_DLL equ 4
WP_DLM equ 5
WP_MCR equ 6
WP_TLEN equ 7
WP_TPOS equ 8
WP_RLEN equ 9
WP_ESC equ 10
WP_TX equ 11
WP_RX equ WP_TX+WB_FRAME*2+2
WP_QHEAD equ WP_RX+WB_FRAME
WP_QTAIL equ WP_QHEAD+1
WP_QERR equ WP_QTAIL+1
WP_QUEUE equ WP_QERR+1
WP_SIZE equ WP_QUEUE+128

wb_entry:
    call mt_arg                 ; a WireGames room's ticket (109.8), or none
    mov si, wb_tpl
    call OSAPI_WM_CREATE
    jc .out
    OS88_REGION_MOVABLE
    OS88_ALTENTER_ARM
    mov [wb_win], bx
    mov si, wb_prefs
    call OSAPI_WM_PREFER
    mov cx, 418
    mov dx, 154
    call OSAPI_WM_MINSIZE
    mov si, wb_menus
    call OSAPI_MENU_SET
    mov ax, bx
    mov bx, wb_btrec
    mov dx, wb_onclick
    call os88ui_btninit
    cmp byte [mt_blk+MT_ON], 1
    jne .ready
    call wb_arm                 ; the port on the first tick, then the court
    jnc .ready
    mov byte [mt_blk+MT_ON], 0  ; (kern_small: no window timer, no network)
.ready:
    mov bx, [wb_win]             ; loader success returns the window, not the button record
    clc
.out:
    ret

wb_arm:                         ; wb_ontimer in a tick. CF = 1: no timer here
    mov bx, [wb_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    ret

; wb_ontimer - only while the room's port is wanted, or is being let go for
; the cable. Up, the court opens by itself (SPEC.md 109.8). SI is the kernel's
wb_ontimer:
    push si
    xor al, al
    xchg al, [wb_leave]
    or al, al
    jnz .cable
    cmp byte [mt_blk+MT_ON], 1
    jne .out
    call mt_tick
    cmp byte [mt_blk+MT_ON], 2
    ja .face                    ; refused: said on the splash
    mov al, 2
    je .play
    call wb_arm                 ; no address yet, or the port is busy
    jmp .out
.cable:
    xor al, al
.play:
    call wb_launch
    jnc .out
.face:
    call wb_roomupdate
.out:
    pop si
    ret

wb_oncmd:                       ; Game menu: serial (0), practice (1)
wb_launch:                      ; ...or the room's match (2). CF = 1: not run
    cmp byte [mt_blk+MT_ON], 0
    je .go                      ; no room: nothing below was ever bound
    cmp al, 1
    ja .go
    je .local
    call mt_close               ; the cable: out of the room, the port first
    mov al, 0
    jnc .left
    mov byte [wb_leave], 1      ; the card was busy: again in a tick
    jmp wb_arm
.left:
    mov [mt_blk+MT_ON], al
    jmp .go
.local:
    cmp [mt_blk+MT_ON], al      ; no bracket while the port is wanted: mt_tick
    jne .go                     ; may not run in one (SPEC.md 155.8)
    ret
.go:
    mov ah, al
    and al, 1
    shr ah, 1
    mov [wb_practice], al
    mov [wb_room], ah
    mov word [wb_btrec+OS88UI_BT_N], 4 ; (About, if it was up, is gone)
    mov byte [wb_abon], 0
    call joy_find                ; BEFORE the bracket (SPEC.md 53.7, 109.7)
    mov al, 0
    jc .nostick
    inc al
.nostick:
    mov [wb_joyon], al
    mov word [wb_jy], 0
    mov byte [wb_jact], 0
    call wv_fontload
    mov byte [wv_fast], 1
    mov word [wv_clock], 0
    mov byte [wb_async], 0
    mov ax, wb_main
    mov bx, [wb_win]
    mov cx, FSXF_RATE
    mov dx, 2048
    mov di, wb_ratehook
    call OSAPI_FSX_RUN
    jnc .out
    mov byte [wv_fast], 0
    mov ax, wb_main
    mov bx, [wb_win]
    xor cx, cx
    call OSAPI_FSX_RUN
.out:
    ret

wb_main:
    push ds
    pop es
    call wv_mode
    jc .out
    mov ax, [wb_fsi+FSI_SEG]
    mov [wb_vseg], ax
    xor ax, ax                  ; word stores clear adjacent byte pairs
    mov [wb_quit], ax           ; quit, latch
    mov [wb_phase], ax          ; phase, side
    mov [wb_bound], al
    mov [wb_command], ax        ; command, ack
    mov [wb_cmdtype], al
    mov [wb_owner], ax          ; owner, generation low
    mov [wb_generation+1], ax   ; generation high, pending
    mov [wb_urgent], ax         ; urgent, peerack
    mov [wb_peer], ax
    mov [wb_peer+2], ax
    mov [wb_port], ax
    mov [wb_ticksim], ax
    call wb_identity
    call wb_board
    cmp byte [wb_practice], 0
    je .serial
    mov word [wb_width], 78*4
    mov byte [wb_phase], 2
    call wb_newgame
    jmp .clock
.serial:
    mov word [wb_width], 156*4
    cmp byte [wb_room], 0
    je .uarts
    call wb_clearports          ; no UART is touched: both records say none
    jmp .clock
.uarts:
    call wb_openports
.clock:
    mov ax, [wv_clock]
    mov [wv_last], ax
    call OSAPI_GET_TICKS
    mov [wb_last], ax
    mov [wb_seen], ax
    mov [wb_send], ax
    sub word [wb_send], 18
.loop:
    cmp byte [wb_practice], 0
    jne .keys
    call wb_service
    shr byte [wb_nettick], 1    ; the card once an OS tick, and here alone:
    jnc .schedule               ; its verb is deep and slow (109.8)
    mov cx, 1
    call mt_poll
.schedule:
    call wb_schedule
.keys:
    call wb_joy
    call wb_keys
    cmp byte [wb_quit], 0
    jne .leave
    call OSAPI_GET_TICKS
    cmp ax, [wb_last]
    je .frames
    mov [wb_last], ax
    inc word [wb_ticksim]
    call wb_tick
.frames:
    cmp byte [wv_fast], 0
    je .legacy
    mov ax, [wv_clock]
    sub ax, [wv_last]
    cmp ax, 8
    jb .present                ; draw ahead of retrace; motion keeps its own clock
.advance:
    add word [wv_last], 8
    call wb_frame
    mov ax, [wv_clock]
    sub ax, [wv_last]
    cmp ax, 8
    jae .advance
    jmp .present
.legacy:
    ; A small kernel refuses FSXF_RATE; keep its nonblocking text court.
    cmp byte [wv_legacytick], 0
    je .loop
    mov byte [wv_legacytick], 0
    mov byte [wv_legacyframes], 4
.legacy_step:
    call wb_frame
    cmp byte [wb_practice], 0
    jne .legacy_next
    call wb_service
.legacy_next:
    dec byte [wv_legacyframes]
    jnz .legacy_step
.present:
    call wb_draw
    cmp byte [wb_practice], 0
    jne .loop
    call wb_schedule
    jmp .loop
.leave:
    call wb_sound_quiet
    cmp byte [wb_practice], 0
    jne .out
    ; Queue a bounded farewell, while still polling both ports.
    cmp byte [wb_bound], 0
    je .close
    cmp byte [wb_room], 0
    jne .bye
    mov byte [wb_packet+3], WB_BYE
    mov si, [wb_port]
    call wb_packet_make
    mov byte [wb_packet+3], WB_BYE
    call wb_encode
    call OSAPI_GET_TICKS
    mov [wb_last], ax
.drain:
    call wb_service
    mov si, [wb_port]
    mov al, [si+WP_TPOS]
    cmp al, [si+WP_TLEN]
    jae .close
    call OSAPI_GET_TICKS
    sub ax, [wb_last]
    cmp ax, 6
    jb .drain
    jmp .close
.bye:                           ; a datagram may be lost: three, a tick apart
    mov byte [wb_nettick], 3
.byeone:
    call wb_packet_make
    mov byte [wb_packet+3], WB_BYE
    call wb_netput
    call OSAPI_GET_TICKS
    mov [wb_last], ax
.byewait:
    call OSAPI_GET_TICKS
    cmp ax, [wb_last]
    je .byewait
    dec byte [wb_nettick]
    jnz .byeone
.close:
    cmp byte [wb_room], 0       ; (the room's port is the window's)
    jne .out
    call wb_closeports
.out:
    call wv_leave
    call wb_sound_quiet           ; a final receive during BYE cannot leave a cue sounding
    ret

wb_tpl:
    dw 30, 24, 418, 295
    dw wb_title, wb_cls
; its CLASS (SPEC.md 11.104): every handler, and the flags it is born with
    OS88_CLASS wb_cls, WF_OWNBG, PAINT, wb_paint, ONKEY, wb_onkey, \
               ONCLICK, os88ui_btnclick, ABOUT, wb_about, \
               ONMOUSEUP, wb_buttonup, ONDRAG, wb_buttondrag, \
               ONTIMER, wb_ontimer
    OS88_MENUSET wb_menus, wb_title, wb_oncmd
        OS88_MENU wb_game, wb_items, 2
    OS88_MENUSET_END wb_menus
wb_items: dw wb_serial,wb_local
wb_game: db 'Game',0
wb_serial: db 'Serial match',0
wb_local: db 'Practice',0
wb_localoff: db MENU_DIS,'Practice',0
wb_title: db 'WireBall',0
wb_ablines: dw wb_a1,wb_a2,wb_a3,wb_a4,wb_a5,wb_a6,0
wb_a1: db 'WireBall for os8088',0
wb_a2: db 'Pong over a null modem',0
wb_a3: db 'COM1/COM2 - 2400 baud, 8N1',0
wb_a4: db 'Serial protocol version 3',0
wb_a5: db 'Contributed by',0
wb_a6: db 'Jorge Gonzalez',0
%define OS88UI_ABOUT
%define OS88UI_ARM
%include "os88ui.inc"
%include "wireball/wbfront.inc"
%include "wireball/art/wbfront.inc"
%include "wireball/wblink.inc"
%include "wireball/wbgame.inc"
%include "wireball/wbsound.inc"
%include "wireball/wbvideo.inc"
%include "os88joy.inc"
%define MT_REOPEN
%include "os88match.inc"

; No worker, no absolute segment into our own region, no IRQ vector.
%assign WB_BSS 0
%macro WB_VAR 2
%1 equ os88_image_end+WB_BSS
%assign WB_BSS WB_BSS+%2
%endmacro
WB_VAR wb_win,2
WB_VAR wb_ox,2
WB_VAR wb_oy,2
WB_VAR wb_abon,1
WB_VAR wb_frontw,2
WB_VAR wb_fronth,2
WB_VAR wb_arth,2
WB_VAR wb_artx,2
WB_VAR wb_buttony,2
WB_VAR wb_frontmono,1
WB_VAR wb_help,1
WB_VAR wb_brects,32
WB_VAR wb_blabels,8
WB_VAR wb_fsi,FSI_SIZE
WB_VAR wb_vseg,2
WB_VAR wb_practice,1
WB_VAR wb_quit,1
WB_VAR wb_latch,1
WB_VAR wb_phase,1             ; 0 searching, 1 echo handshake, 2 playing
WB_VAR wb_side,1              ; 0 left, 1 right; each judges its local paddle
WB_VAR wb_bound,1
WB_VAR wb_pic,1
WB_VAR wb_identity_value,4
WB_VAR wb_peer,4
WB_VAR wb_port,2
WB_VAR wb_ports,WP_SIZE*2
WB_VAR wb_packet,WB_FRAME
WB_VAR wb_last,2
WB_VAR wb_seen,2
WB_VAR wb_send,2
WB_VAR wb_ticksim,2
WB_VAR wb_width,2
WB_VAR wb_left,1
WB_VAR wb_right,1
WB_VAR wb_ballx,2
WB_VAR wb_bally,2
WB_VAR wb_vx,1
WB_VAR wb_vy,1
WB_VAR wb_scorel,1
WB_VAR wb_scorer,1
WB_VAR wb_flags,1
WB_VAR wb_count,1
WB_VAR wb_command,1
WB_VAR wb_ack,1
WB_VAR wb_cmdtype,1
; The text court (kern_small) and the pixel court never run in one bracket,
; so the text court's two caches share the pixel court's.
wb_drawold equ wv_old+1       ; three previous sprite VRAM offsets (ffff = absent); +1 keeps their word parity
wb_hudold equ wv_hudold       ; last displayed HUD, only changed cells written
WB_VAR wb_hud,80
WB_VAR wb_crossings,2         ; diagnostic: left player crossings through the seam
WB_VAR wb_frames,2
WB_VAR wb_fracx,1            ; quarter-tick remainders, 0..3
WB_VAR wb_fracy,1
WB_VAR wb_returns,1          ; saturates at 16 returns
WB_VAR wb_padold,1
WB_VAR wb_joyon,1
WB_VAR wb_jact,1
WB_VAR wb_jtgt,1
WB_VAR wb_jy,2
WB_VAR wb_lspin,1
WB_VAR wb_rspin,1
WB_VAR wb_spinage,1
WB_VAR wb_owner,1
WB_VAR wb_generation,2
WB_VAR wb_pending,1
WB_VAR wb_urgent,1
WB_VAR wb_peerack,1
WB_VAR wb_async,1
WB_VAR wb_subtick,2
WB_VAR wb_prevx,2
WB_VAR wb_prevy,2
WB_VAR wb_stepvx,2
WB_VAR wb_stepvy,2
WB_VAR wb_plane,2
WB_VAR wb_gap,2
WB_VAR wb_impact,2
WB_VAR wb_remainder,2
WB_VAR wb_contactpad,1
WB_VAR wb_contactspin,1
WB_VAR wv_fast,1
WB_VAR wv_clock,2
WB_VAR wv_last,2
WB_VAR wv_legacytick,1
WB_VAR wb_joytick,1
WB_VAR wv_legacyframes,1
WV_BSS
WB_VAR wb_marked,1
WB_VAR wb_muted,1
WB_VAR wb_soundseq,2
WB_VAR wb_soundwait,1
WB_VAR wb_soundhz,2
WB_VAR wb_soundnotes,2
WB_VAR wb_soundactive,1
WB_VAR wb_monodone,1          ; 1bpp title strip row phases rebuilt, a bit each
WB_VAR wb_room,1              ; this bracket plays over the room's port (109.8)
WB_VAR wb_nettick,1           ; bit 0: poll the card now. Bit 1: next time round
WB_VAR wb_leave,1             ; the room is being left for the cable
WB_VAR mt_blk,MT_SIZE
WB_VAR ud_blk,UD_SIZE
; Byte pairs cleared or set with one word store must stay adjacent.
%macro WB_PAIR 2
    times -((%2)-(%1)-1)*((%2)-(%1)-1) db 0
%endmacro
WB_PAIR wb_quit, wb_latch
WB_PAIR wb_phase, wb_side
WB_PAIR wb_command, wb_ack
WB_PAIR wb_owner, wb_generation
WB_PAIR wb_generation+1, wb_pending
WB_PAIR wb_urgent, wb_peerack
WB_PAIR wb_left, wb_right
WB_PAIR wb_vx, wb_vy
WB_PAIR wb_scorel, wb_scorer
WB_PAIR wb_lspin, wb_rspin
WB_PAIR wb_fracx, wb_fracy
    OS88_BSS WB_BSS
    OS88_IMAGE_END
