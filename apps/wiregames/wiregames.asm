; =============================================================================
; os8088 - apps/wiregames/wiregames.asm
;
; WIREGAMES (SPEC.md 155): rooms for the games that play over a cable, on a
; network. This window lists rooms, makes and joins them, and opens the game on
; every machine at once. The server that keeps the rooms is in here too.
;
; THERE IS NO WORKER. The window's timer fires every tick: it polls the card
; (wg_poll), runs both halves, and draws what they changed. Anything that may
; touch a disk or a driver is left as a bit in [wg_want] for the wake handler,
; which is the UI task with no lock held.
;
; THE FILES (SPEC.md 155.12):
;   wiregames.asm  this: the window, the port, the ring, the wake's work
;   wgproto.inc    the protocol's numbers, and every shared table's layout
;   wgwire.inc     a datagram checked and a datagram begun
;   wgserv.inc     the server half       (no OS call)
;   wgclient.inc   the client half       (no OS call)
;   wglaunch.inc   finding and starting a game
;   wgcfg.inc      WIREGAME.CFG
;   wgui.inc       the faces and every string
; =============================================================================

%include "os88api.inc"
%include "netpkg.inc"           ; the driver's own header: equates only
%include "wgproto.inc"

    OS88_HEADER 'WireGames', wg_entry, OS88_F_ICON, OS88_HIGH | OS88_HIGHMEM
    OS88_ICON16
    ; a house with two doors off one wire: the room, and who is in it
    ; --- mask ---
    dw 0x0180, 0x03C0, 0x07E0, 0x0FF0
    dw 0x1FF8, 0x3FFC, 0x7FFE, 0xFFFF
    dw 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE
    dw 0x7FFE, 0x7FFE, 0xFFFF, 0xFFFF
    ; --- data ---
    dw 0x0180, 0x0240, 0x0420, 0x0810
    dw 0x1008, 0x2004, 0x4002, 0xFFFF
    dw 0x4002, 0x5C3A, 0x542A, 0x542A
    dw 0x5C3A, 0x5C3A, 0xFFFF, 0xFFFF
    OS88_ICON16_END

WG_W        equ 384             ; the frame, every display
WG_HBIG     equ 226
WG_HCGA     equ 146
WG_SLOTS    equ 4               ; the ring (155.1)...
WG_RSIZE    equ 2 + WG_DMAX     ; ...: +0 whose it is, +1 its length, +2 it
WG_APOLL    equ 4               ; datagrams a tick
WG_RETRY    equ 9               ; ticks between two tries at the port
WG_PATIENCE equ 20              ; tries before no address is said to be one

; --- [wg_net] ----------------------------------------------------------------
NW_OFF      equ 0               ; nothing tried yet: the first paint comes first
NW_START    equ 1               ; the wake is to open the port
NW_WAIT     equ 2               ; the port is ours and no address yet
NW_BUSY     equ 3               ; another program has it
NW_BAD      equ 4               ; refused, [wg_neterr]; Refresh tries again
NW_UP       equ 5
NW_AWAY     equ 6               ; let go for a game
WNE_CABLE   equ 0x80            ; [wg_neterr]: no card, and a parallel cable
WNE_ODD     equ 0x81            ; ...: not a refusal this knows

; --- [wg_want]: work for the wake handler ------------------------------------
WGW_CFG     equ 1               ; read WIREGAME.CFG
WGW_OPEN    equ 2
WGW_FIND    equ 4               ; wl_find, then [wg_fdo]
WGW_GO      equ 8
WGW_CLEAN   equ 16

; --- the bss, zero at load ---------------------------------------------------
    WGV wg_win, 2
    WGV wg_now, 2               ; the lobby's tick, as this callback began...
    WGV wg_then, 2              ; ...and the kernel's
    WGV wg_want, 1
    WGV wg_dirty, 1             ; WGD_*: what ui_update is to look at
    WGV wg_net, 1               ; NW_*
    WGV wg_neterr, 1            ; DRVE_*, 0 no driver layer, or WNE_CABLE
    WGV wg_retry, 1
    WGV wg_tries, 1             ; without an address
    WGV wg_painted, 1
    WGV wg_back, 1              ; 1: this open is Back to the Room
    WGV wg_away, 1              ; 1: letting the port go for a game
    WGV wg_stopn, 1             ; stop rounds still to send
    WGV wg_stopk, 1             ; ...and the slot they spare, FFh none
    WGV wg_fgame, 1             ; WGW_FIND: the game...
    WGV wg_fdo, 1               ; ...and what then: 1 make, 2 join, 0 nothing
    WGV wg_fseats, 1
    WGV wg_frid, 2              ; the room to join: rows move, this does not
    WGV wg_fsrv, 1
    WGV wg_gst, WG_GAMES        ; by game: 0 not looked for, 1 here, or
                                ; WLE_* + 1
    WGV wg_nick, WG_NICKN + 1   ; the player's, padded (and a NUL)
    WGV wg_room, WG_NAMEN + 1   ; the room name last used, padded
    WGV wg_cfgowed, 1           ; 1: WIREGAME.CFG wants writing
    WGV wg_cfgin, 1             ; 1: it has been read (or there is none)
    WGV wg_rhead, 1             ; the ring: the oldest, and how many
    WGV wg_rn, 1
    WGV wg_ring, WG_SLOTS * WG_RSIZE
    WGV wg_seed, 2
    WGV ud_blk, 88              ; (UD_SIZE, checked at the end)
CF_MAX      equ 512             ; WIREGAME.CFG: cf_buf is the bss's last

; =============================================================================
; The entry proc
; =============================================================================
wg_entry:
    mov si, wg_tpl
    call OSAPI_WM_CREATE
    jc wg_ret
    mov [wg_win], bx
    push es
    push ds
    pop es
    OS88_REGION_MOVABLE_NOKEEP  ; no claim, no vector, no worker
    mov bx, [wg_win]
    mov si, wg_sizes
    call OSAPI_WM_PREFER
    mov si, wg_menus
    call OSAPI_MENU_SET
    mov ax, bx
    mov bx, ui_btrec
    mov dx, wg_onclick
    call os88ui_btninit
    call ui_init
    mov byte [wg_want], WGW_CFG
    mov bx, [wg_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jnc .timer
    mov byte [wg_net], NW_BAD   ; kern_small: no timer, and no drivers either
.timer:
    call OSAPI_WM_WAKE
    pop es
    clc
wg_ret:
    ret

wg_tpl:
    dw 96, 30, WG_W, WG_HBIG
    dw wg_ttl, wg_cls
    OS88_CLASS wg_cls, 0, PAINT, wg_paint, ONKEY, wg_onkey, \
               ONCLICK, wg_press, ABOUT, wg_about, ONWAKE, wg_onwake, \
               ONCLOSE, wg_onclose, ONMOUSEUP, wg_onup, ONTIMER, wg_ontimer, \
               ONDRAG, ui_drag, ONWHEEL, wg_onwheel
    OS88_PREFER wg_sizes, WG_W, WG_HBIG,  WG_W, WG_HBIG,  WG_W, WG_HCGA

wg_ttl      equ 16              ; the header's name field: 'WireGames'

; --- the menus. The item tables are written by ui_menus: a greyed item's
; string begins with MENU_DIS, a live one's a byte further on ----------------
    OS88_MENUSET wg_menus, wg_ttl, wg_oncmd
        OS88_MENU wg_m_room, ui_i_room, 4
        OS88_MENU wg_m_serv, ui_i_serv, 3
    OS88_MENUSET_END wg_menus
wg_m_room:  db 'Room', 0
wg_m_serv:  db 'Server', 0

wg_about:                       ; ES is the kernel's, as the card wants it
    mov bx, si
    mov si, ui_about
    mov byte [ui_abon], 1
    jmp os88ui_about

; =============================================================================
; The timer: everything that is not a disk, a driver or a hand
; =============================================================================
wg_ontimer:
    push si
    push es
    push ds
    pop es
    cld
    mov bx, si
    mov ax, 1
    call OSAPI_WM_TIMER         ; one-shot: armed again first
    call wg_tickin
    mov al, [wg_net]
    cmp al, NW_UP
    je .up
    cmp al, NW_OFF
    je .off
    cmp al, NW_WAIT
    je .retry
    cmp al, NW_BUSY
    jne .work
.retry:
    dec byte [wg_retry]
    jnz .work
    jmp short .open
.off:                           ; the driver waits for the first paint, which
    cmp byte [wg_cfgin], 0      ; says so, and for the file, which may say
    je .work                    ; `serve`
    cmp byte [wg_painted], 0
    je .work
    mov byte [wg_net], NW_START
    or byte [wg_dirty], WGD_ALL
.open:
    or byte [wg_want], WGW_OPEN
    jmp short .work
.up:
    call wg_service
.work:
    call wg_wake
    call wg_draw
    pop es
    pop si
    ret

; wg_tickin - DX = [wg_now] = the tick. Changes AX. THE LOBBY'S OWN COUNT
; (SPEC.md 155.4): WG_STALL at most since the last look, so that a program
; loading or a bracket, which stops this window, is nobody's silence
wg_tickin:
    call OSAPI_GET_TICKS
    mov dx, ax
    xchg ax, [wg_then]
    sub dx, ax
    cmp dx, WG_STALL
    jbe .add
    mov dx, WG_STALL
.add:
    add dx, [wg_now]
    mov [wg_now], dx
    ret

; wg_wake - ask for the wake handler if it has work. Changes BX
wg_wake:
    mov bl, [wg_want]
    or bl, [cl_armq]
    or bl, [wg_cfgowed]
    jz .out
    mov bx, [wg_win]
    call OSAPI_WM_WAKE
.out:
    ret

; wg_draw - what changed, drawn. The lock is held
wg_draw:
    cmp byte [wg_dirty], 0
    je .out
    call ui_menus
    cmp byte [ui_abon], 1       ; (under the About card: it waits)
    je .out
    mov bx, [wg_win]
    call OSAPI_WM_CLIP_SET
    call ui_update              ; (CF = 1: not a pixel shows)
    mov byte [wg_dirty], 0
.out:
    ret

; --- wg_service - a tick with the port up ------------------------------------
wg_service:
    cmp byte [wg_away], 0
    jne .away
    mov cx, WG_APOLL
    call ud_poll
    call wg_drain
    call wg_rand
    mov dx, [wg_now]
    call sv_tick
    mov dx, [wg_now]
    call cl_tick
    call wg_drain               ; what those two said to each other
    cmp byte [cl_state], CLS_AWAY
    jne .stops
    mov byte [wg_away], 1       ; the game is to open: our server stops first,
    call wg_ownslot             ; but for the room that is starting
    mov [wg_stopk], al
    mov byte [wg_stopn], 3
    or byte [wg_dirty], WGD_ALL
    ret
.stops:
    cmp byte [wg_stopn], 0      ; (Serve Rooms just turned off)
    je .out
.round:
    mov al, [wg_stopk]
    call sv_stopround
    dec byte [wg_stopn]
    jnz .out
    mov al, [wg_stopk]
    call sv_stop
    or byte [wg_dirty], WGD_ALL
.out:
    ret
.away:
    cmp byte [wg_stopn], 0
    jne .round
    call ud_close               ; CF = 1: the card was busy, next tick again
    jc .out
    mov byte [wg_away], 0
    mov byte [wg_rn], 0
    mov byte [wg_net], NW_AWAY
    or byte [wg_want], WGW_GO
    or byte [wg_dirty], WGD_ALL
    mov bx, [wg_win]
    xor ax, ax
    call OSAPI_WM_TIMER         ; 0: off
    ret

; wg_ownslot - AL = the slot of the room we sit in, if this machine keeps it,
; else FFh. Changes AX
wg_ownslot:
    mov al, 0xFF
    cmp byte [cl_state], CLS_ROOM
    jb .out
    mov ax, [cl_server]
    or ax, [cl_server+2]
    mov al, 0xFF
    jnz .out
    mov al, [cl_rid]
    and al, 15
.out:
    ret

; =============================================================================
; Datagrams, both ways
; =============================================================================
; ud_take - one off the card (os88udp.inc): SI, CL its length, BX its source.
; To one half, never both (155.1). Each checks the source for itself
ud_take:
    xor ch, ch
    mov di, 1
; wg_route - SI, CX, BX, DI as sv_take has them
wg_route:
    mov dx, [wg_now]
    call wg_rand                ; AX
    cmp cx, 4
    jb .client
    cmp byte [si+D_MAGIC], WG_MAGIC
    jne .client
    cmp byte [si+D_TYPE], WGT_TOCL
    jae .client
    jmp sv_take
.client:
    jmp cl_take

; wg_svsend, wg_clsend - the halves' hook: DI = an address, SI = a datagram,
; CX = its length. CF = 1 not sent. Changes AX, CX
; Zeros go through the ring to the other half. The server's broadcast goes to
; both, so that its own player sees its rooms. The client's goes to the card
; alone: its own server's beacon reaches it unasked
wg_svsend:
    call wg_zero
    jz wg_put
    cmp word [di], 0xFFFF
    jne wg_card
    push cx
    call wg_card
    pop cx
    jc .out
    call wg_put                 ; (a full ring loses a beacon: another comes)
    clc
.out:
    ret
wg_clsend:
    call wg_zero
    jz wg_put
wg_card:
    jmp ud_send

wg_zero:                        ; ZF = 1: DI's address is the local player's
    mov ax, [di]
    or ax, [di+2]
    ret

; wg_put - SI, CX into the ring. WHOSE it is, is in its type: wg_route asks
; the same question of these as of the card's. CF = 1 it is full
wg_put:
    cmp byte [wg_rn], WG_SLOTS
    jae .full
    push di
    push si
    mov al, [wg_rhead]
    add al, [wg_rn]
    and al, WG_SLOTS - 1
    call wg_slot                ; DI
    mov [di], cx
    inc di
    inc di
    rep movsb
    inc byte [wg_rn]
    pop si
    pop di
    clc
    ret
.full:
    stc
    ret
wg_slot:
    mov ah, WG_RSIZE
    mul ah
    add ax, wg_ring
    mov di, ax
    ret
%if WG_SLOTS & (WG_SLOTS - 1)
  %error "the ring's index wraps by a mask"
%endif

; wg_drain - what was in the ring, handed over. Only as many as there were:
; an answer may be put there meanwhile, and waits for the next call
wg_drain:
    mov cl, [wg_rn]
    xor ch, ch
    jcxz .out
.one:
    push cx
    mov al, [wg_rhead]
    call wg_slot
    mov cx, WG_RSIZE / 2        ; copied out: its slot is free for the answer
    mov si, di
    mov di, wg_rbuf
    rep movsw
    mov al, [wg_rhead]
    inc ax
    and al, WG_SLOTS - 1
    mov [wg_rhead], al
    dec byte [wg_rn]
    mov si, wg_rbuf + 2
    mov cx, [wg_rbuf]
    mov bx, wg_nobody
    xor di, di
    call wg_route
    pop cx
    loop .one
.out:
    ret
    WGV wg_rbuf, WG_RSIZE
wg_nobody:  times 6 db 0        ; the local player's address
wg_bcast:   db 255, 255, 255, 255
            dw WG_PORT

; wg_rand - AX = a random word: the kernel's, with the timer chip's count and
; our address in it, or two machines switched on together would draw alike.
; Keeps the rest
wg_rand:
    call OSAPI_RAND
    push bx
    mov bx, ax
    mov al, 0
    pushf
    cli
    out 0x43, al                ; (a latch: a read, and the tick untouched)
    jmp short $+2
    in al, 0x40
    mov ah, al
    jmp short $+2
    in al, 0x40
    popf
    add ax, [wg_seed]
    rol ax, 1
    xor ax, [ud_blk+UD_IP+2]
    mov [wg_seed], ax
    xor ax, bx
    pop bx
    ret

; =============================================================================
; The wake: the UI task, no lock, the disk and the drivers allowed
; =============================================================================
wg_onwake:
    push si
    push es
    push ds
    pop es
    cld
    call wg_tickin
    test byte [wg_want], WGW_CFG
    jz .open
    call cf_load
    mov byte [wg_cfgin], 1
    or byte [wg_dirty], WGD_ALL
.open:
    test byte [wg_want], WGW_OPEN
    jz .arm
    call wg_open
.arm:
    cmp byte [cl_armq], 0
    je .find
    mov al, [cl_seat+SEAT_GAME]
    mov si, cl_ticket
    call wl_arm
    mov dx, [wg_now]
    call cl_armed
    or byte [wg_dirty], WGD_ALL
.find:
    test byte [wg_want], WGW_FIND
    jz .clean
    call wg_find
.clean:
    test byte [wg_want], WGW_CLEAN
    jz .save
    call wl_clean
.save:
    cmp byte [wg_cfgowed], 0
    je .go
    mov byte [wg_cfgowed], 0    ; once: a disk that refuses keeps it in memory
    call cf_save
.go:
    test byte [wg_want], WGW_GO
    mov byte [wg_want], 0
    jz .timer
    call wl_go
    jnc .show
    call wg_note
.show:
    or byte [wg_dirty], WGD_ALL ; (no timer to draw it)
.timer:
    cmp byte [wg_net], NW_AWAY
    je .draw
    cmp byte [wg_net], NW_BAD
    jne .out
.draw:
    call OSAPI_GFX_LOCK
    call wg_draw
    call OSAPI_GFX_UNLOCK
.out:
    pop es
    pop si
    ret

; wg_open - one try at the port
wg_open:
    cmp byte [wg_net], NW_UP
    je .ret
    mov byte [wg_retry], WG_RETRY
    call ud_open
    jnc .up
    mov bl, NW_WAIT
    cmp ax, NETE_NOLINK
    je .wait
    inc bx                      ; NW_BUSY
    cmp ax, NETE_BUSY
    je .set
    or ah, ah
    jnz .drve
    mov al, WNE_ODD             ; (a driver too old for the verb)
.drve:
    mov [wg_neterr], al         ; refused for good: no more disk reads until
    mov bx, (DRVC_FILE << 8) | NETV_IDENT ; the player asks
    push ax
    call OSAPI_DRV_CALL
    pop dx
    jc .bad
    cmp ax, NET_SIG
    jne .bad
    or dl, dl                   ; (kern_small has no door to answer)
    jz .bad
    mov byte [wg_neterr], WNE_CABLE
.bad:
    mov bl, NW_BAD
    jmp short .set
.wait:
    cmp byte [wg_tries], WG_PATIENCE
    jae .set
    inc byte [wg_tries]
    or byte [wg_dirty], WGD_STAT
.set:
    cmp bl, [wg_net]
    je .ret
    mov [wg_net], bl
    or byte [wg_dirty], WGD_ALL
.ret:
    ret
.up:
    mov byte [wg_net], NW_UP
    mov byte [wg_tries], 0
    or byte [wg_dirty], WGD_ALL
    cmp word [sv_sid], 0
    jne .again
    call wg_rand
    call sv_init
    mov dx, [wg_now]
    jmp cl_init
.again:
    cmp byte [wg_back], 0
    je .ret
    mov byte [wg_back], 0
    mov dx, [wg_now]
    call cl_back                ; (left meanwhile: nothing)
    jmp wl_clean
%if NW_BUSY != NW_WAIT + 1
  %error "wg_open steps from one to the other"
%endif

; wg_find - is the game here? Then what was asked for
wg_find:
    mov al, [wg_fgame]
    call wl_find
    jc .code
    xor al, al
.code:
    inc ax                      ; 1 here, else WLE_* + 1
    mov bl, [wg_fgame]
    xor bh, bh
    mov [wg_gst+bx-1], al
    or byte [wg_dirty], WGD_ALL
    cmp al, WLE_NOGAME + 1
    je .say
    cmp al, WLE_LONG + 1
    je .say
    cmp byte [wg_net], NW_UP
    jne .out
    cmp byte [cl_state], CLS_BROWSE
    jne .out
    call wg_rand
    mov cx, ax
    call wg_rand
    mov bx, ax
    mov dx, [wg_now]
    cmp byte [wg_fdo], 1
    jb .out
    ja .join
    mov al, [wg_fgame]
    mov ah, [wg_fseats]
    mov si, wg_room
    jmp cl_make
.join:
    push bx
    mov ax, [wg_frid]
    mov bl, [wg_fsrv]
    call ui_rowof               ; AL = where it stands now
    pop bx
    jc .went
    jmp cl_join
.went:
    mov al, R_NOROOM
    call ui_why                 ; SI
    jmp wg_note
.say:
    mov al, [wg_fgame]
    call ui_gamewhy             ; SI = its line
    jmp wg_note
.out:
    ret

; =============================================================================
; What the faces ask for: wgui.inc calls these, from a button, a key or a menu
; =============================================================================
; wg_note - SI = a NUL line for the status lines, until the next press
wg_note:
    mov [ui_notep], si
    or byte [wg_dirty], WGD_STAT
    ret

; wg_create - a room: AL = the game, AH = the seats. Its name is in wg_room
wg_create:
    mov [wg_fgame], al
    mov [wg_fseats], ah
    mov al, 1
    jmp short wg_look
; wg_joinrow - join: SI = a row of cl_rows
wg_joinrow:
    mov ax, [si+ROW_RID]
    mov [wg_frid], ax
    mov al, [si+ROW_SRV]
    mov [wg_fsrv], al
    mov al, [si+ROW_GAME]
    mov [wg_fgame], al
    mov al, 2
wg_look:
    mov [wg_fdo], al
    or byte [wg_want], WGW_FIND
    jmp wg_wake

; wg_located - wl_locate's completion ends here: game AL has a place now
wg_located:
    mov bl, al
    xor bh, bh
    mov byte [wg_gst+bx-1], 1
    mov byte [wg_cfgowed], 1
    mov word [ui_notep], 0
    or byte [wg_dirty], WGD_ALL
    call wg_wake
    jmp wg_draw

; wg_start - Start, and Reopen Room. Other rooms on this machine close with a
; Start alone
wg_start:
    cmp byte [cl_seat+SEAT_STATE], RS_PLAY
    je wg_startnow
    call wg_ownslot
    call sv_others
    or ax, ax
    jz wg_startnow
    add al, '0'
    mov [ui_closing.n], al
    push es
    mov ax, KERNEL_SEG
    mov es, ax
    mov al, OS88UI_AOKCAN
    mov bx, [wg_win]
    mov si, ui_closing
    mov di, .answer
    call os88ui_ask
    pop es
    ret
.answer:                        ; AL = the button, SI = our window
    or al, al
    jnz .no
    push es
    push ds
    pop es
    cld
    call wg_startnow
    call wg_draw
    pop es
.no:
    ret
wg_startnow:
    mov dx, [wg_now]
    jmp cl_start

; wg_goback - Back to the Room
wg_goback:
    mov byte [wg_back], 1
    mov bx, [wg_win]
    mov ax, 1
    call OSAPI_WM_TIMER
; wg_reopen - the port asked for (again)
wg_reopen:
    mov byte [wg_net], NW_START
    mov byte [wg_tries], 0
    or byte [wg_want], WGW_OPEN
    or byte [wg_dirty], WGD_ALL
    jmp wg_wake

; wg_refresh - Refresh
wg_refresh:
    cmp byte [wg_net], NW_UP
    je .look
    cmp byte [wg_net], NW_BAD
    je wg_reopen
    ret
.look:
    jmp cl_refresh

; wg_serve - Serve Rooms, on or off
wg_serve:
    xor byte [sv_takes], 1
    mov byte [wg_cfgowed], 1
    or byte [wg_dirty], WGD_ALL
    mov byte [wg_stopn], 0      ; (on again before the rounds are out)
    cmp byte [sv_takes], 0
    jne .out
    call wg_ownslot
    mov [wg_stopk], al
    mov byte [wg_stopn], 3
.out:
    jmp wg_wake

; wg_onclose - the window is closing: everybody told, the port given back
wg_onclose:
    push si
    push es
    push ds
    pop es
    cld
    cmp byte [wg_net], NW_UP
    jne .files
    call cl_close
    mov cx, 3
.round:
    push cx
    mov al, 0xFF
    call sv_stopround
    pop cx
    loop .round
    call ud_close               ; (busy: the kernel's teardown frees it)
.files:
    call wl_clean
    cmp byte [wg_cfgowed], 0
    je .out
    call cf_save
.out:
    pop es
    pop si
    clc
    ret

; =============================================================================
; The window's other callbacks
; =============================================================================
wg_paint:                       ; (SI is the kernel's window after it: 11)
    push si
    push es
    push ds
    pop es
    cld
    mov byte [wg_painted], 1
    call ui_menus
    call ui_paint
    cmp byte [ui_abon], 1
    jne .out
    mov bx, [wg_win]
    mov si, ui_about
    call os88ui_about_d
.out:
    pop es
    pop si
    ret

wg_onkey:                       ; AL, AH
    mov di, ui_key
    jmp short wg_hand
wg_onup:                        ; CX, DX
    mov di, ui_up
    jmp short wg_hand
wg_press:                       ; the buttons' first, but for the About card's
    cmp byte [ui_abon], 1
    jne os88ui_btnclick
wg_onclick:
    mov di, ui_click
    jmp short wg_hand
wg_onwheel:                     ; AX = notches
    mov di, ui_wheel
    jmp short wg_hand
wg_oncmd:                       ; AL = the item, AH = the menu
    mov di, ui_command
; wg_hand - DI with our own ES, the tick, and what it changed drawn. SI kept
wg_hand:
    push si
    push es
    push ds
    pop es
    cld
    push ax
    push dx
    call wg_tickin
    pop dx
    pop ax
    cmp byte [ui_abon], 1       ; a press or a key is the About card's, and
    jne .do                     ; takes it down. A menu's pick is acted on too
    cmp di, ui_up
    je .do
    inc byte [ui_abon]
    or byte [wg_dirty], WGD_ALL
    cmp di, ui_command
    jne .did
.do:
    call di
.did:
    call wg_wake
    call wg_draw
    pop es
    pop si
    ret

%include "wgwire.inc"
%include "wgserv.inc"
%include "wgclient.inc"
%include "wglaunch.inc"
%include "wgcfg.inc"
%include "wgui.inc"

UD_PORT     equ WG_PORT
%include "os88udp.inc"

%define OS88UI_ABOUT
%define OS88UI_ALERT
%define OS88UI_AEXTRA           ; (OK / Cancel)
%define OS88UI_SCROLL
%define OS88UI_WHEEL
%define OS88UI_RAD
%include "os88ui.inc"
%define OS88LINE_NORESYNC
%include "os88line.inc"
%include "os88data.inc"

%if (OS88UI_SBUP & OS88UI_SBPGUP & 1) == 0 || ((OS88UI_SBDOWN | OS88UI_SBPGDN) & 1)
  %error "ui_click tells up from down by a bit"
%endif
%if UD_SIZE != 88 || OS88LINE_SZ != 20
  %error "ud_blk or ui_ln is not the size its include wants"
%endif

; cf_buf - the file's buffer, on a sector's boundary: a base that is not costs
; a copy through the kernel's own
cf_buf      equ $$ + ((os88_image_end - $$ + WGB + 511) & ~511)
WG_BSS      equ cf_buf + CF_MAX + 2 - os88_image_end
    OS88_BSS WG_BSS
    OS88_IMAGE_END
