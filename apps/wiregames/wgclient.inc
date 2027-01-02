; =============================================================================
; os8088 - apps/wiregames/wgclient.inc
;
; THE CLIENT HALF (SPEC.md 155.5): the rooms heard, the one seat this player
; has, and what is said to its server. tools/wgproto.py's Client is the same
; machine and decides what 155.5 leaves open; tests/wgengine_cl.py compares
; them. The entries, their registers and the fields under "read by others" are
; FROZEN by SPEC.md 155.12.
;
; **IT CALLS NOTHING OF THE OS**, as the server half does not. It reads sv_sid
; and wg_nick, and calls wgwire.inc's pr_* and ONE hook of the core's:
;
;   wg_clsend   DI = six bytes of address, SI = a datagram, CX = its length.
;               CF=1 not sent: tried again. Keeps all but AX, CX. Zeros are
;               this machine's own server. wg_bcast is everyone's address but
;               our own server's, whose beacon comes unasked
;
; EVERY ENTRY: as wgserv.inc says. An entry that changes what the window shows
; ORs the WGD_* bits of it into [wg_dirty]; ui_update then compares before it
; draws, so a bit too many costs a compare and a bit too few a stale line.
;
; THE START FILE IS NOT WRITTEN FROM HERE. A GO of a newer gen leaves the
; ticket in cl_ticket and cl_armq = 1; the core writes the file from its wake
; handler and calls cl_armed with the answer, and no GOT goes before that.
; RUN (or the peer's own frame) sets cl_state to CLS_AWAY and that is all: the
; core stops the server, lets the port go and opens the link.
; =============================================================================

; --- the bss, zero at load --------------------------------------------------------
    ; read by others, frozen:
    WGV cl_state, 1             ; CLS_*
    WGV cl_reason, 1            ; why it is where it is: R_*, 0 nothing to say
    WGV cl_ready, 1             ; 1: the player has pressed Ready
    WGV cl_patient, 1           ; 1: back from a match, waits without limit
                                ; (cl_starting, 1: a START is out and not
                                ; answered, is a repeat's RP_ON, below)
    WGV cl_armq, 1              ; 1: cl_ticket wants writing (cl_armed clears)
    WGV cl_other, 1             ; 1: a datagram of another version came
    WGV cl_typedon, 1           ; 1: cl_typed is an address the player typed
    WGV cl_typed, 6
    WGV cl_server, 6            ; the server asked: zeros are our own...
    WGV cl_ssid, 2              ; ...its sid...
    WGV cl_rid, 2               ; ...the room (its slot in bits 0-3)
    WGV cl_seat, WG_DMAX        ; the newest SEAT, whole, its texts made safe.
                                ; [cl_seat+D_TYPE] = 0: none yet
    WGV cl_ticket, WG_TICKETN + 1       ; 155.7's ticket and a NUL
    WGV cl_nrows, 2             ; rooms in cl_rows, 0..WG_ROWS, no holes, in
    WGV cl_rows, WG_ROWS * ROW_SIZE     ; the order they were first heard
    WGV cl_srv, WG_SRVS * SRV_SIZE      ; the servers; ROW_SRV is an index
    ; W2.2's own, from here:
; --- the rest is this file's own --------------------------------------------------
; A REPEAT: a datagram sent each so often. One that cannot be sent is tried on
; each of the next two ticks, and then counts as sent and waits its time
RP_NEXT     equ 0               ; (w) the tick it is due
RP_ON       equ 2               ; 0: nothing to send
RP_FAILS    equ 3
RP_SENT     equ 4               ; times sent, as far as 255
RP_SIZE     equ 5
CL_ASKS     equ 5               ; a MAKE or a JOIN goes this often
CL_GOTGAP   equ 9
CL_UNKNOWN  equ 0xFF            ; [cl_result]: the start file not written yet

    WGV cl_bad, 2               ; datagrams dropped
    WGV cl_lost, 2              ; rooms and servers there was no place for
    WGV cl_now, 2               ; the tick this entry was given
    WGV cl_heard, 2             ; ...and when our server last spoke
    WGV cl_again, 1             ; 1: look about at the next tick
    WGV cl_page, 1              ; the typed server's next page
    WGV cl_gen, 1               ; the newest gen taken in this room
    WGV cl_result, 1            ; the GOT's, or CL_UNKNOWN
    WGV cl_tag, 2
    WGV cl_got, 1               ; 1: a GOT 0 is out, and cl_peer is somebody:
    WGV cl_listen, 1            ; his frames are a RUN. 1: nobody to link to
    WGV cl_peer, 6
    WGV cl_rseek, RP_SIZE       ; the SEEK
    WGV cl_rmain, RP_SIZE       ; the MAKE or JOIN, the STAY, the GOT
    WGV cl_rstart, RP_SIZE      ; the START
cl_starting equ cl_rstart + RP_ON
    WGV cl_order, WG_SRVS       ; a server's place in the order of hearing
    WGV cl_lvn, 1               ; LEAVEs still to go, this one, to there
    WGV cl_lvto, 6
    WGV cl_lvd, 16
    WGV cl_ask, WG_DMAX         ; the MAKE or JOIN asked, whole. Its KEY IS
                                ; the one we hold our seat by
    WGV cl_out, WG_DMAX         ; any other datagram, being made

; =============================================================================
; What the player and the core do
; =============================================================================
; cl_init - once, when the port first comes up. DX = the tick
cl_init:
    mov [cl_now], dx
; cl_refresh - Refresh: look about at the next tick
cl_refresh:
    mov byte [cl_again], 1
    ret

; cl_connect - SI = a server's six bytes (WG_PORT's), or 0 for the local
; network: cl_typed, cl_typedon, and a look about
cl_connect:
    mov byte [cl_typedon], 0
    or si, si
    jz .out
    mov di, cl_typed
    movsw
    movsw
    movsw
    inc byte [cl_typedon]
.out:
    or byte [wg_dirty], WGD_STAT
    jmp short cl_refresh

; cl_make - Create: the room put where 155.1 says, this machine included
; in:  AL = the game, AH = the seats, SI = the room's name (12, padded), BX
;      and CX = the key's first and last words, random, DX = the tick
; The nick is wg_nick, here and in cl_join: copied, so a repeat sends the same
cl_make:
    push ax
    push cx
    mov cl, al
    mov ch, WG_REV
    mov al, WGT_MAKE
    call cl_begun
    pop word [di+D_KEY+2]
    pop ax
    mov [di+MAKE_SEATS], ah
    add di, MAKE_NAME
    mov cx, WG_NAMEN / 2
    rep movsw
    cmp byte [cl_typedon], 0
    je .heard
    mov di, cl_typed            ; the typed one, if it has ever answered: else
    call cl_known               ; there is no sid to ask with
    jnc cl_put
    mov byte [cl_reason], R_NOREPLY
    or byte [wg_dirty], WGD_STAT
    ret
.heard:                         ; the first one heard that takes rooms
    mov si, cl_srv
    xor di, di
    mov ah, 0xFF
    xor bx, bx
.one:
    cmp word [si+SRV_SID], 0
    je .next
    test byte [si+SRV_FLAGS], 1
    jz .next
    cmp [cl_order+bx], ah
    jae .next
    mov ah, [cl_order+bx]
    mov di, si
.next:
    add si, SRV_SIZE
    inc bx
    cmp bl, WG_SRVS
    jb .one
    mov bx, di
    or bx, bx
    jnz cl_put
; cl_puthere - what is in cl_ask, asked of this machine's own server
cl_puthere:
    xor ax, ax
    mov di, cl_server
    stosw
    stosw
    stosw
    mov ax, [sv_sid]
    stosw
    jmp short cl_asked

; cl_join - Join. AL = the row's index in cl_rows (it is there and can be
; joined), BX, CX, DX as cl_make
cl_join:
    push cx
    mov ah, ROW_SIZE
    mul ah
    add ax, cl_rows
    mov si, ax
    mov al, WGT_JOIN
    mov cx, [si+ROW_RID]
    call cl_begun
    pop word [di+D_KEY+2]
    mov ax, [si+ROW_GAME]       ; (and its revision)
    mov [di+JOIN_GAME], ax
    mov al, SRV_SIZE
    mul byte [si+ROW_SRV]
    add ax, cl_srv
    mov bx, ax
; cl_put - what is in cl_ask, asked of the server at BX
cl_put:
    mov si, bx                  ; (its address and its sid, as they lie here)
    mov di, cl_server
    mov cx, 4
    rep movsw
%if SRV_SID != SRV_ADDR + 6 || ROW_REV != ROW_GAME + 1 || JOIN_REV != JOIN_GAME + 1
  %error "cl_put and cl_join copy neighbours"
%endif
cl_asked:                       ; ASKING, from now
    mov ax, [cl_ssid]
    mov [cl_ask+D_SID], ax
    mov ax, [cl_ask+D_W]        ; (a JOIN's. A MAKE has no room yet, and its
    mov [cl_rid], ax            ; rid is not looked at)
    mov al, CLS_ASKING
    call cl_to
    mov [cl_reason], ah
    mov [cl_seat+D_TYPE], ah
; cl_mainnow - the state's own repeat is due at once. Changes AX, BX
cl_mainnow:
    mov bx, cl_rmain
; cl_rpnow - the repeat BX is due now; cl_rpin - in AX ticks. Change AX
cl_rpnow:
    xor ax, ax
cl_rpin:
    add ax, [cl_now]
    mov [bx+RP_NEXT], ax
    mov word [bx+RP_ON], 1      ; (and no failure)
    mov byte [bx+RP_SENT], 0
    ret
%if RP_FAILS != RP_ON + 1
  %error "cl_rpin stores both as a word"
%endif

; cl_begun - cl_ask begun: AL = the type, CX = its +6 word, BX = the key's
; first word, DX = the tick. Out: DI = cl_ask, with the nick. Changes AX, CX
cl_begun:
    mov [cl_now], dx
    mov di, cl_ask
    call pr_head
    mov [di+D_KEY], bx
    push si
    push di
    mov si, wg_nick
    add di, MAKE_NICK
    mov cx, WG_NICKN / 2
    rep movsw
    pop di
    pop si
    ret
%if MAKE_NICK != JOIN_NICK
  %error "cl_begun puts the nick in one place"
%endif

; cl_to - the state AL, everything to be drawn. Out: AH = 0
cl_to:
    mov [cl_state], al
    or byte [wg_dirty], WGD_ALL
    mov ah, 0
.out:
    ret

; cl_setready - AL = 1 Ready, 0 not. DX = the tick. Nothing but in CLS_ROOM
cl_setready:
    cmp byte [cl_state], CLS_ROOM
    jne cl_to.out
    mov [cl_ready], al
    or byte [wg_dirty], WGD_ALL
    mov [cl_now], dx
    jmp short cl_mainnow

; cl_start - Start, and Reopen Room. DX = the tick. Nothing but in CLS_ROOM
cl_start:
    cmp byte [cl_state], CLS_ROOM
    jne cl_to.out
    or byte [wg_dirty], WGD_STAT
    mov [cl_now], dx
    mov bx, cl_rstart
    jmp short cl_rpnow

; cl_back - Back to the Room, the port up again. DX = the tick. AWAY to ROOM
cl_back:
    cmp byte [cl_state], CLS_AWAY
    jne cl_to.out
    mov al, CLS_ROOM
    call cl_to
    mov [cl_ready], ah
    mov [cl_reason], ah
    mov [cl_starting], ah
    mov byte [cl_patient], 1
    mov [cl_now], dx
    mov [cl_heard], dx
    jmp cl_mainnow

; cl_armed - the start file's answer, for the GOT. AL = 0 written, else R_*.
; DX = the tick. Nothing if the room was left, or its start taken back, since
cl_armed:
    cmp byte [cl_armq], 0
    je cl_to.out
    mov byte [cl_armq], 0
    mov [cl_result], al
    mov [cl_now], dx
    jmp cl_mainnow

; cl_close - the window is closing: cl_leave, and the three LEAVEs now
cl_close:
    call cl_leave
.more:
    cmp byte [cl_lvn], 0
    je cl_none
    call cl_leave1
    jmp short .more

; cl_leave - to BROWSE, from any state but AWAY. LEAVE goes on three ticks
cl_leave:
    mov al, [cl_state]
    cmp al, CLS_AWAY
    je cl_none
    cmp al, CLS_ROOM
    jb .browse
    mov al, WGT_LEAVE
    xor bx, bx
    call cl_word
    mov si, cl_out
    mov di, cl_lvd
    mov cx, 8
    rep movsw
    mov si, cl_server
    mov di, cl_lvto
    mov cl, 3
    rep movsw
    mov byte [cl_lvn], 3
.browse:
    xor al, al
; cl_browse - back to BROWSE, where AL says why. Changes AX
cl_browse:
    mov [cl_reason], al
    mov al, CLS_BROWSE
    call cl_to
    mov [cl_seat+D_TYPE], ah
    mov [cl_ready], ah
    mov [cl_patient], ah
    mov [cl_armq], ah
    mov [cl_rmain+RP_ON], ah
    mov [cl_starting], ah
    mov byte [cl_again], 1
cl_none:
    ret

; cl_leave1 - one LEAVE
cl_leave1:
    dec byte [cl_lvn]
    mov di, cl_lvto
    mov si, cl_lvd
    mov cx, 16
    jmp wg_clsend

; =============================================================================
; What goes to our server
; =============================================================================
; cl_word - a 16-byte datagram begun in cl_out, for the room: AL = its type,
; BX = the word after the key. Changes AX, CX, DX, DI
cl_word:
    mov dx, [cl_ssid]
    mov cx, [cl_rid]
    mov di, cl_out
    call pr_head
    mov [di+D_KEY+4], bx
    mov ax, [cl_ask+D_KEY]
    mov [di+D_KEY], ax
    mov ax, [cl_ask+D_KEY+2]
    mov [di+D_KEY+2], ax
    ret
%if STAY_FLAGS != D_KEY + 4 || STAY_GEN != D_KEY + 5 || START_GEN != D_KEY + 4 || GOT_RESULT != D_KEY + 4
  %error "cl_word's BX is not where these three have it"
%endif

; cl_sendw - cl_word, and sent. CF = 1 it was not
cl_sendw:
    call cl_word
cl_sendo:
    mov si, cl_out
cl_sendc:                       ; SI, CX
    mov di, cl_server
    jmp wg_clsend

; cl_due - ZF = 1: the repeat BX is due. Changes AX
cl_due:
    cmp byte [bx+RP_ON], 1
    jne .out
    mov ax, [cl_now]
    sub ax, [bx+RP_NEXT]
    and ax, 0x8000
.out:
    ret

; cl_did - the repeat BX was sent, or with CF = 1 was not: AX ticks until the
; next, or 1. Changes AX
cl_did:
    jnc .sent
    cmp byte [bx+RP_FAILS], 2
    je .sent
    inc byte [bx+RP_FAILS]
    mov ax, 1
    jmp short .at
.sent:
    mov byte [bx+RP_FAILS], 0
    inc byte [bx+RP_SENT]
    jnz .at
    dec byte [bx+RP_SENT]
.at:
    add ax, [cl_now]
    mov [bx+RP_NEXT], ax
    ret

; =============================================================================
; A tick
; =============================================================================
; cl_tick - once a tick, after the datagrams and the server's. DX = the tick
cl_tick:
    cmp byte [cl_state], CLS_AWAY
    je cl_none
    mov [cl_now], dx
    mov bx, cl_srv              ; the servers not heard from go, and their
.srv:                           ; rooms
    cmp word [bx+SRV_SID], 0
    je .next
    mov ax, [cl_now]
    sub ax, [bx+SRV_HEARD]
    cmp ax, WG_GONE
    jb .next
    xor ax, ax
    mov [bx+SRV_MASK], ax
    mov [bx+SRV_SID], ax
    or byte [wg_dirty], WGD_LIST | WGD_STAT
    call cl_drop
.next:
    add bx, SRV_SIZE
    cmp bx, cl_srv + WG_SRVS * SRV_SIZE
    jb .srv
    cmp byte [cl_lvn], 0
    je .state
    call cl_leave1
.state:
    mov bl, [cl_state]
    xor bh, bh
    shl bx, 1
    jmp [.states+bx]
.states:
    dw .look, .asking, .room, .armed

.asking:
    mov bx, cl_rmain
    call cl_due
    jne .idle
    cmp byte [cl_rmain+RP_SENT], CL_ASKS
    jne .ask
    mov al, R_NOREPLY
    jmp cl_vain
.ask:
    mov si, cl_ask
    mov cx, WG_DMAX
    call cl_sendc
    jmp short .beat
.idle:
    ret

.room:
    cmp byte [cl_patient], 0
    jne .stay
    mov ax, WG_GONE
    call cl_silent
    jae .gone
.stay:
    mov bx, cl_rmain
    call cl_due
    jne .start
    mov bl, [cl_ready]
    mov bh, [cl_gen]
    mov al, WGT_STAY
    call cl_sendw
    mov bx, cl_rmain
    mov ax, WG_BEAT             ; (mov and call keep CF)
    call cl_did
.start:
    mov bx, cl_rstart
    call cl_due
    jne .idle
    mov bl, [cl_gen]
    xor bh, bh
    mov al, WGT_START
    call cl_sendw
    mov bx, cl_rstart
    jmp short .period
.beat:
    mov bx, cl_rmain
.period:
    mov ax, WG_BEAT
    jmp cl_did
.gone:
    mov al, R_NOREPLY
    jmp cl_browse

.armed:
    mov ax, WG_ARMED
    call cl_silent
    jae .gone
    mov bx, cl_rmain
    call cl_due
    jne .idle
    mov bl, [cl_result]
    xor bh, bh
    mov al, WGT_GOT
    call cl_word
    mov ax, [cl_tag]
    mov [di+GOT_TAG], ax
    call cl_sendo
    jc .got
    cmp byte [cl_result], 0
    jne .gotok
    mov al, [cl_listen]         ; (with nobody to link to, no frame is his)
    xor al, 1
    mov [cl_got], al
.gotok:
    clc
.got:
    mov bx, cl_rmain
    mov ax, CL_GOTGAP
    jmp cl_did

.look:                          ; BROWSE: who is there?
    mov bx, cl_rseek
    cmp byte [cl_again], 0
    je .seek
    mov byte [cl_again], 0
    mov byte [cl_page], 0
    call cl_rpnow
.seek:
    call cl_due
    jne .out
    cmp byte [cl_typedon], 0
    je .everyone
    mov di, cl_typed            ; HERE, and then the pages it counted
    call cl_known
    mov al, 0
    jc .pages
    mov al, [bx+SRV_PAGES]
.pages:
    cmp [cl_page], al
    jbe .page
    mov byte [cl_page], 0
.page:
    mov cl, [cl_page]
    mov ch, 1                   ; (answered by unicast)
    mov di, cl_typed
    call cl_seek
    jc .typed
    inc byte [cl_page]          ; (inc keeps CF)
.typed:
    mov bx, cl_rseek
    jmp .period
.everyone:
    mov ax, WG_SEEK
    cmp byte [bx+RP_SENT], 0
    je .cast
    mov si, cl_srv              ; anybody heard is asked for nothing
    mov cx, WG_SRVS
.any:
    cmp word [si+SRV_SID], 0
    jne .wait
    add si, SRV_SIZE
    loop .any
.cast:
    xor cx, cx
    mov di, wg_bcast
    call cl_seek
    mov bx, cl_rseek
    mov ax, WG_SEEK
    jmp cl_did
.wait:
    add ax, [cl_now]
    mov [bx+RP_NEXT], ax
.out:
    ret

; cl_seek - a SEEK to DI, CX its +6 word. CF = 1 not sent
cl_seek:
    push di
    mov di, cl_out
    mov si, di
    xor dx, dx
    mov al, WGT_SEEK
    call pr_head
    pop di
    jmp wg_clsend

; cl_silent - CF = 0 (jae): our server has said nothing for AX ticks. Changes CX
cl_silent:
    mov cx, [cl_now]
    sub cx, [cl_heard]
    cmp cx, ax
    ret

; cl_vain - the MAKE or JOIN failed, AL = why. A MAKE that a server only heard
; of would not take is made on this machine instead (155.1)
cl_vain:
    cmp byte [cl_ask+D_TYPE], WGT_MAKE
    jne .say
    cmp al, R_NOREPLY
    je .try
    cmp al, R_SLOTS
    je .try
    cmp al, R_CLOSED
    jne .say
.try:
    mov bx, cl_server
    mov cx, [bx]                ; (our own: there is no other)
    or cx, [bx+2]
    or cx, [bx+4]
    jz .say
    cmp byte [cl_typedon], 0
    je .here
    mov di, cl_typed
    call cl_same
    je .say
.here:
    jmp cl_puthere
.say:
    jmp cl_browse

; =============================================================================
; A datagram
; =============================================================================
; cl_same - ZF = 1: the addresses at BX and DI are one. Keeps every register
cl_same:
    push cx
    push si
    push di
    mov si, bx
    mov cx, 3
    repe cmpsw
    pop di
    pop si
    pop cx
    ret

; cl_take - a datagram for this half: every one that is not the server's. It
; may be a game's frame (155.5: the peer's own frame is a RUN) or anything
; in: as sv_take. Nothing has been checked, the source least
; (SI's own text is made safe where it lies)
cl_take:
    mov [cl_now], dx
    cmp byte [cl_state], CLS_AWAY
    je .out
    cmp byte [cl_state], CLS_ARMED
    jne .lobby
    cmp byte [cl_got], 0
    je .lobby
    cmp cx, 3
    jb .lobby
    cmp cx, WG_DMAX
    ja .lobby
    cmp byte [si], WG_MAGIC
    je .lobby
    mov al, [bx]                ; (155.6's source, whatever GO said: pr_env
    dec al                      ; counts the others. Our own ring has no game)
    cmp al, 223
    jae .lobby
    push di
    mov di, cl_peer
    call cl_same
    pop di
    je cl_launch                ; the other machine is in the game already
.lobby:
    call pr_env
    jc .drop
    sub al, WGT_TOCL
    jb .bad                     ; (a server's: the core does not send us one)
    mov di, bx                  ; DI = its source from here on
    mov bl, al
    xor bh, bh
    shl bx, 1
    jmp [.types+bx]
.types:
    dw cl_here, cl_list, cl_seated, cl_no, cl_go, cl_run
.drop:
    or al, al
    jz .bad
    mov [cl_other], al
    or byte [wg_dirty], WGD_STAT
.bad:
    inc word [cl_bad]
.out:
    ret

; cl_launch - AWAY: the core does the rest
cl_launch:
    mov al, CLS_AWAY
    call cl_to
    mov [cl_reason], ah
    mov [cl_rmain+RP_ON], ah
    ret

; cl_ours - ZF = 1: SI is from DI, the server we ask, under its sid, and we
; are asking. cl_mine - and under our key. Change AX
cl_mine:
    mov ax, [si+D_KEY]
    cmp ax, [cl_ask+D_KEY]
    jne cl_from.no
    mov ax, [si+D_KEY+2]
    cmp ax, [cl_ask+D_KEY+2]
    jne cl_from.no
cl_ours:
    mov ax, [si+D_SID]
    cmp ax, [cl_ssid]
    jne cl_from.no
; cl_from - ...the address alone. Keeps every register
cl_from:
    cmp byte [cl_state], CLS_BROWSE
    je .never
    push bx
    mov bx, cl_server
    call cl_same
    pop bx
.no:
    ret
.never:
    or sp, sp                   ; (ZF = 0)
    ret

; cl_isrid - CF = 1: SI's rid is none
cl_isrid:
    mov ax, [si+D_W]
; cl_rid16 - ...AX is none. Changes DL
cl_rid16:
    mov dl, WG_LROOMS
    jmp pr_rid

; cl_seats - CF = 1: AL is none of our games, or BL is not a number of
; players for it (2 to its most, 4 where the game is not known). AH = the most
; cl_seatn leaves the game out of it
cl_seats:
    call pr_game
    jc cl_seatn.out
cl_seatn:
    cmp bl, 2
    jb .out
    cmp ah, bl
.out:
    ret

; cl_store - CX bytes from SI to DI, if they differ, and then AL into
; [wg_dirty]. Changes AX, CX, SI, DI
cl_store:
    push cx
    push si
    push di
    repe cmpsb
    pop di
    pop si
    pop cx
    je .out
    rep movsb
    or [wg_dirty], al
.out:
    ret

; cl_safe - CX bytes at SI made text in place. Changes AL, CX, DI; SI steps past
cl_safe:
    mov di, si
    jmp pr_text

; --- the lists ---------------------------------------------------------------
; cl_known - BX = the server at the address DI. CF = 1 there is none
cl_known:
    mov bx, cl_srv
.one:
    cmp word [bx+SRV_SID], 0
    je .next
    call cl_same
    je .out                     ; (CF = 0)
.next:
    add bx, SRV_SIZE
    cmp bx, cl_srv + WG_SRVS * SRV_SIZE
    jb .one
    stc
.out:
    ret

; cl_index - AL = which server BX is. Changes AX
cl_index:
    push dx
    mov ax, bx
    sub ax, cl_srv
    mov dl, SRV_SIZE
    div dl
    pop dx
    ret

; cl_drop - the rows of the server BX whose bits its mask has not. Keeps all
; but AX
cl_drop:
    push cx
    push dx
    push si
    push di
    call cl_index
    mov di, cl_rows
    mov dx, [cl_nrows]
.row:
    dec dx
    js .out
    cmp [di+ROW_SRV], al
    jne .next
    mov cl, [di+ROW_RID]
    call cl_bit
    jnz .next
    push di
    lea si, [di+ROW_SIZE]       ; all after it, one up
    mov cx, cl_rows + WG_ROWS * ROW_SIZE
    sub cx, si
    shr cx, 1
    rep movsw
    pop di
    dec word [cl_nrows]
    or byte [wg_dirty], WGD_LIST | WGD_STAT
    jmp short .row
.next:
    add di, ROW_SIZE
    jmp short .row
.out:
    pop di
    pop si
    pop dx
    pop cx
    ret

; cl_bit - ZF = 1: the slot in CL's low bits is not in the server BX's mask.
; Changes CL
cl_bit:
    push ax
    and cl, 15
    mov ax, [bx+SRV_MASK]
    shr ax, cl
    test al, 1
    pop ax
    ret

; cl_hear - the datagram SI, a HERE or a LIST, is from the server DI: BX = it,
; known from now on, and its rows by the live mask. CF = 1 no place for it.
; Changes AX, CX
cl_hear:
    call cl_known
    mov ax, [si+D_SID]
    jnc .have
    mov bx, cl_srv
.free:
    cmp word [bx+SRV_SID], 0
    je .new
    add bx, SRV_SIZE
    cmp bx, cl_srv + WG_SRVS * SRV_SIZE
    jb .free
    inc word [cl_lost]          ; nobody is pushed out for it
    stc
    ret
.new:
    push si
    push di
    mov si, di
    mov di, bx
    movsw
    movsw
    movsw
    call cl_index               ; last in the order
    push bx
    mov bx, cl_order
    mov di, bx
    add di, ax                  ; (AH = 0, the remainder)
    mov al, [di]
    mov cx, WG_SRVS
.place:
    cmp [bx], al
    jbe .kept
    dec byte [bx]
.kept:
    inc bx
    loop .place
    mov byte [di], WG_SRVS - 1
    pop bx
    pop di
    pop si
    jmp short .blank
.have:
    cmp ax, [bx+SRV_SID]
    je .heard
    mov word [bx+SRV_MASK], 0   ; it restarted: nothing it said holds
    call cl_drop
.blank:
    mov ax, [si+D_SID]
    mov [bx+SRV_SID], ax
    push di
    lea di, [bx+SRV_NAME]
    mov ax, '  '
    mov cx, WG_NAMEN / 2
    rep stosw
    xor ax, ax
    stosw                       ; (its flags and its pages)
    pop di
    or byte [wg_dirty], WGD_LIST | WGD_STAT
.heard:
    mov ax, [cl_now]
    mov [bx+SRV_HEARD], ax
    mov ax, [si+D_W]
    mov [bx+SRV_MASK], ax
    call cl_drop
    clc
    ret
%if SRV_FLAGS != SRV_NAME + WG_NAMEN || SRV_PAGES != SRV_FLAGS + 1
  %error "cl_hear and cl_here write name, flags and pages in one go"
%endif

cl_here:
    cmp word [si+D_SID], 0
    je cl_bad1
    cmp byte [si+HERE_PAGES], 8
    ja cl_bad1
    call cl_from
    jne .list
    mov ax, [si+D_SID]
    cmp ax, [cl_ssid]
    je .list
    mov al, R_RESTART           ; our server, and not as it was
    call cl_browse
.list:
    call cl_hear
    jc .out
    mov ax, [si+HERE_FLAGS]     ; (and its pages) behind the name, where
    mov [si+HERE_NAME+WG_NAMEN], ax     ; cl_srv has them
    add si, HERE_NAME
    push si
    mov cx, WG_NAMEN
    call cl_safe
    pop si
    lea di, [bx+SRV_NAME]
    mov cx, WG_NAMEN + 2
    mov al, WGD_LIST | WGD_STAT
    jmp cl_store
.out:
    ret
%if HERE_PAGES != HERE_FLAGS + 1
  %error "cl_here copies both as a word"
%endif

cl_bad1:
    inc word [cl_bad]
    ret

cl_list:
    cmp word [si+D_SID], 0
    je cl_bad1
    push si                     ; both records, before anything is believed
    add si, LIST_REC
    mov cx, 2
.check:
    mov ax, [si+ROW_RID]
    or ax, ax
    jz .fine
    call cl_rid16
    jc .not
    mov al, [si+ROW_GAME]
    call pr_game                ; (4 for one we do not know)
    mov bl, [si+ROW_SEATS]
    call cl_seatn
    jc .not
    cmp bl, [si+ROW_TAKEN]
    jb .not
    cmp byte [si+ROW_STATE], RS_PLAY
    ja .not
.fine:
    add si, ROW_SIZE
    loop .check
    pop si
    call cl_hear
    jc cl_here.out
    add si, LIST_REC
    call .record
    add si, ROW_SIZE
.record:                        ; SI = a record of the server BX. Keeps BX, SI
    mov cx, [si+ROW_RID]
    jcxz .done
    call cl_bit
    jz .done
    push si
    call cl_index
    mov [si+ROW_SRV], al
    mov dl, [si+ROW_RID]        ; the row with its slot, if there is one
    mov di, cl_rows
    mov cx, [cl_nrows]
    jcxz .add
.find:
    cmp [di+ROW_SRV], al
    jne .next
    mov ah, [di+ROW_RID]
    xor ah, dl
    test ah, 15
    jz .have
.next:
    add di, ROW_SIZE
    loop .find
    cmp di, cl_rows + WG_ROWS * ROW_SIZE
    jb .add
    inc word [cl_lost]
    jmp short .lost
.add:
    inc word [cl_nrows]
    or byte [wg_dirty], WGD_LIST | WGD_STAT
.have:
    push si
    push di
    add si, ROW_NAME
    mov cx, WG_NAMEN + WG_NICKN
    call cl_safe
    pop di
    pop si
    mov cx, ROW_SIZE
    mov al, WGD_LIST | WGD_STAT
    call cl_store
.lost:
    pop si
.done:
    ret
.not:
    pop si
cl_bad2:
    jmp cl_bad1

; --- our server's own --------------------------------------------------------
cl_seated:
    call cl_isrid
    jc cl_bad2
    cmp byte [si+SEAT_STATE], RS_PLAY
    ja cl_bad2
    mov al, [si+SEAT_GAME]
    mov bl, [si+SEAT_SEATS]
    call cl_seats
    jc cl_bad2
    cmp bl, [si+SEAT_YOU]
    jbe cl_bad2
    cmp byte [si+SEAT_REASON], R_MAX
    ja cl_bad2
    mov bx, SEAT_MEMB + SEAT_MST
.member:
    cmp byte [si+bx], M_PLAY
    ja cl_bad2
    add bl, SEAT_MSZ
    cmp bl, SEAT_MEMB + 4 * SEAT_MSZ
    jb .member
    call cl_ours
    jne cl_list.done
    mov ax, [si+SEAT_KEY2]
    cmp ax, [cl_ask+D_KEY]
    jne cl_list.done
    mov ax, [si+D_W]
    mov dx, [si+SEAT_GEN]       ; DL the gen, DH the reason
    cmp byte [cl_state], CLS_ASKING
    jne .room
    cmp byte [cl_ask+D_TYPE], WGT_MAKE
    je .in
    cmp ax, [cl_rid]
    jne cl_list.done
.in:                            ; a seat
    mov [cl_rid], ax
    mov dh, 0
    jmp short .fresh
.room:
    cmp ax, [cl_rid]
    jne .out
    cmp byte [si+SEAT_STATE], RS_START
    je .out
    mov al, dl                  ; its gen against the newest taken
    sub al, [cl_gen]
    jz .same
    cmp al, 0x80
    je .same                    ; (neither is the newer)
    ja .out
    cmp byte [si+SEAT_STATE], RS_OPEN
    jne .out
.fresh:                         ; a start that failed, or a room opened again
    mov [cl_gen], dl
    mov al, CLS_ROOM
    mov bl, [cl_state]
    call cl_to
    mov [cl_reason], dh
    mov [cl_ready], ah
    mov [cl_starting], ah
    mov [cl_armq], ah
    cmp bl, CLS_ROOM
    je .take                    ; (its STAY goes on as it was)
    mov bx, cl_rmain
    mov ax, WG_BEAT
    call cl_rpin
    jmp short .take
.same:
    cmp byte [cl_state], CLS_ARMED
    je .out
.take:
    call cl_alive
    push si
    add si, SEAT_NAME
    mov cx, WG_NAMEN
    call cl_safe
    mov bl, 4
.nick:
    mov cx, WG_NICKN
    call cl_safe
    inc si                      ; (past his state)
    dec bl
    jnz .nick
    pop si
    mov di, cl_seat
    mov cx, WG_DMAX
    mov al, WGD_ROOM | WGD_STAT
    jmp cl_store
.out:
    ret
%if SEAT_REASON != SEAT_GEN + 1 || SEAT_MEMB != SEAT_NAME + WG_NAMEN
  %error "cl_seated reads neighbours"
%endif

; cl_alive - our server has spoken, now. Changes AX
cl_alive:
    mov ax, [cl_now]
    mov [cl_heard], ax
    xor al, al
    xchg al, [cl_patient]
    or al, al
    jz .out
    or byte [wg_dirty], WGD_STAT
.out:
    ret

cl_bad3:
    jmp cl_bad1

cl_no:
    mov bl, [si+NO_REASON]
    dec bl
    cmp bl, R_MAX
    jae cl_bad3
    inc bx                      ; BL = why
    call cl_mine
    jne .out
    mov bh, [si+NO_WHAT]
    mov ax, [si+D_W]
    cmp byte [cl_state], CLS_ASKING
    jne .room
    mov cl, [cl_ask+D_TYPE]
    or bh, bh                   ; to what was asked, or to being there
    jz .asked
    cmp bh, cl
    jne .out
.asked:
    cmp cl, WGT_MAKE
    je .vain
    cmp ax, [cl_rid]
    jne .out
.vain:
    mov al, bl
    jmp cl_vain
.room:
    cmp ax, [cl_rid]
    jne .out
    mov al, bl
    or bh, bh
    jnz .start
    jmp cl_browse               ; out of the room
.start:
    cmp bh, WGT_START
    jne .out
    cmp byte [cl_state], CLS_ROOM
    jne .out
    cmp byte [cl_starting], 0
    je .out
    mov [cl_reason], al
    mov ax, [cl_now]
    mov [cl_heard], ax
    mov byte [cl_starting], 0
    or byte [wg_dirty], WGD_STAT
.out:
    ret

cl_run:
    call cl_isrid
    jc cl_bad4
    call cl_inroom
    jne .out
    cmp byte [cl_state], CLS_ARMED
    jne .out
    mov ax, [si+RUN_TAG]
    cmp ax, [cl_tag]
    jne .out
    cmp byte [cl_result], 0     ; (nor while the file is not written)
    jne .out
    jmp cl_launch
.out:
    ret

cl_bad4:
    jmp cl_bad1

cl_go:
    call cl_isrid
    jc cl_bad4
    cmp word [si+GO_TAG], 0
    je cl_bad4
    mov al, [si+GO_GAME]
    mov bl, [si+GO_N]
    call cl_seats
    jc cl_bad4
    cmp bl, [si+GO_SEAT]
    jbe cl_bad4
    call cl_inroom
    jne cl_run.out
    mov al, [si+GO_GAME]
    cmp al, [cl_seat+SEAT_GAME]
    jne cl_run.out
    mov al, [si+GO_GEN]
    mov ah, al
    sub al, [cl_gen]
    dec al                      ; 1..7Fh is newer
    cmp al, 0x7F
    jb .new
    cmp byte [cl_state], CLS_ARMED
    jne .out
    mov ax, [si+GO_TAG]
    cmp ax, [cl_tag]
    jne .out
    jmp cl_alive                ; (again: it is there)
.new:
    mov [cl_gen], ah
    mov ax, [si+GO_TAG]
    mov [cl_tag], ax
    call cl_alive
    mov al, CLS_ARMED
    call cl_to
    mov [cl_starting], ah
    mov [cl_rmain+RP_ON], ah    ; no GOT before cl_armed
    mov [cl_got], ah
    mov byte [cl_result], CL_UNKNOWN
    mov byte [cl_armq], 1
    mov al, [si+GO_FLAGS]
    and al, 1
    mov [cl_listen], al
    lea bx, [si+GO_ADDR]        ; whom to link to. Zeros without `listen` are
    jnz .at                     ; where this came from
    mov ax, [bx]
    or ax, [bx+2]
    or ax, [bx+4]
    jnz .at
    mov bx, di
.at:
    mov ax, [bx]
    mov [cl_peer], ax
    mov ax, [bx+2]
    mov [cl_peer+2], ax
    mov ax, [bx+4]
    mov [cl_peer+4], ax
    mov di, cl_ticket           ; 155.7's twenty characters
    mov ax, 'G1'
    stosw
    mov ax, [si+GO_SEAT]        ; (and the players)
    add ax, '00'
    stosw
    add si, GO_TAG
    mov cx, 2
    call .hex
    mov si, cl_peer
    mov cl, 6
    call .hex
    mov [di], cl
.out:
    ret
.hex:                           ; CX bytes at SI as digits at DI
    lodsb
    mov ah, al
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    call .digit
    mov al, ah
    and al, 15
    call .digit
    loop .hex
    ret
.digit:
    add al, '0'
    cmp al, '9'
    jbe .put
    add al, 'A' - '9' - 1
.put:
    stosb
    ret
%if GO_N != GO_SEAT + 1
  %error "cl_go reads both as a word"
%endif

; cl_inroom - ZF = 1: for the seat we have. Changes AX
cl_inroom:
    call cl_mine
    jne .out
    mov ax, [si+D_W]
    cmp ax, [cl_rid]
    jne .out
    cmp byte [cl_state], CLS_ASKING     ; (a JOIN's rid is known already)
    jne .in
    or sp, sp
    ret
.in:
    cmp ax, ax
.out:
    ret
