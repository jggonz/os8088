; =============================================================================
; os8088 - apps/wiregames/wgserv.inc
;
; THE SERVER HALF (SPEC.md 155.4): the rooms, for the local player's own room
; or for everybody's. tools/wgproto.py's Server is the same machine and decides
; what 155.4 leaves open; tests/wgengine_sv.py compares the two.
;
; The entries, their registers and the fields under "read by others" are FROZEN
; by SPEC.md 155.12. tests/wgengine_sv.py runs this file alone on the host,
; beside the model, and compares every room and every datagram.
;
; **IT CALLS NOTHING OF THE OS**, reads no clock and draws no random word:
; the tick and the word come in registers. What it may call is wgwire.inc's
; pr_* and ONE hook of the core's:
;
;   wg_svsend   DI = six bytes of address, SI = a datagram, CX = its length.
;               CF=1 not sent: owed still. Keeps all but AX, CX. Zeros are the
;               local player. 255.255.255.255 with WG_PORT is everyone, the
;               local player among them (a card does not hear itself)
;
; EVERY ENTRY: DS = ES = this package, DF = 0, SS is another segment (nothing
; through BP without a DS override). It may change every register but BP and
; the segments. Called by the core alone, from the UI task, never nested.
; =============================================================================

; --- the bss, zero at load --------------------------------------------------------
    ; read by others, frozen:
    WGV sv_sid, 2               ; this server's sid. The client half's own
                                ; server is the address 0 with this sid
    WGV sv_other, 1             ; 1: a datagram of another version came
    ; written by the core:
    WGV sv_takes, 1             ; 1: a standing server, which takes others'
                                ; MAKEs. Read at each use: it may change
    WGV sv_name, WG_NAMEN       ; its name, padded with spaces
    ; this file's own, from here:
    WGV sv_bad, 2               ; datagrams dropped
    WGV sv_now, 2               ; the entry's tick...
    WGV sv_rnd, 2               ; ...random word...
    WGV sv_d, 2                 ; ...datagram...
    WGV sv_from, 2              ; ...and its source
    WGV sv_minat, 2             ; the tick this minute began
    WGV sv_beatat, 2            ; the last beacon
    WGV sv_ran, 1               ; 1: sv_minat is set
    WGV sv_beaten, 1            ; 1: sv_beatat is
    WGV sv_page1, 1             ; the beacon's next page, 0 HERE
    WGV sv_seek, 1              ; 1: somebody asked for the beacon
    WGV sv_turn, 1              ; whose turn it is to be sent what it is owed:
                                ; slot * 4 + seat, and after them the strangers
    WGV sv_tries, 1             ; ...and how often a send to it failed
    WGV sv_left, 1              ; sends left in this tick
    WGV sv_sn, 1                ; strangers owed an answer
    WGV sv_keep, 2              ; the room sv_stop and its kin spare
SV_WAIT     equ 4               ; strangers owed at most
SV_SENDS    equ 2               ; answers a tick
SV_TRIES    equ 3               ; sends before the turn passes on
SV_PLACES   equ WG_ROOMS * 4 + 1

; --- a stranger's answer: oldest first -------------------------------------------
ST_ADDR     equ 0               ; 6
ST_WHY      equ 6               ; a NO's reason; 0: a page is asked for...
ST_WHAT     equ 7               ; the type refused; ...this one
ST_SID      equ 8               ; what it came with: sid, +6 word and key, as
ST_W        equ 10              ; they lie in the datagram
ST_KEY      equ 12
ST_SIZE     equ 16
    WGV sv_strs, SV_WAIT * ST_SIZE

; --- a member. An empty seat is all zeros ----------------------------------------
MB_NICK     equ 0               ; 8: with the state, SEAT's record as it lies
MB_STATE    equ 8               ; M_*
MB_OWES     equ 9               ; OW_*
MB_KEY      equ 10              ; 4
MB_ADDR     equ 14              ; 6, the first byte 0: the local player
MB_HEARD    equ 20              ; (w) tick
MB_SEATAT   equ 22              ; (w) the tick of its last SEAT
MB_WHY      equ 24              ; the reason of the NO it is owed...
MB_WHAT     equ 25              ; ...and the type refused
MB_SIZE     equ 26
OW_NO       equ 1               ; owed, and sent lowest bit first
OW_GO       equ 2
OW_RUN      equ 4
OW_SEAT     equ 8
OW_ANY      equ 15
OW_GOT      equ 16              ; its GOT 0 for this start came
OW_TIMED    equ 32              ; MB_SEATAT is set

; --- a room. RM_RID 0: none in this slot -----------------------------------------
RM_RID      equ 0               ; (w)
RM_STATE    equ 2               ; RS_*
RM_REASON   equ 3
RM_GAME     equ 4               ; the game and its revision, as a word too
RM_REV      equ 5
RM_SEATS    equ 6
RM_GEN      equ 7
RM_NAME     equ 8               ; 12
RM_TAG      equ 20              ; (w)
RM_AT       equ 22              ; (w) STARTING or CLOSING since
RM_ROUND    equ 24              ; (w) the last round of GO, or of RUN
RM_RUNS     equ 26              ; rounds of RUN to come, the local one last
RM_IDLE     equ 27              ; minutes nobody was heard, PLAYING
RM_MEMB     equ 28
RM_SIZE     equ RM_MEMB + 4 * MB_SIZE
    WGV sv_rooms, WG_ROOMS * RM_SIZE
SV_END      equ sv_rooms + WG_ROOMS * RM_SIZE
    WGV sv_out, WG_DMAX         ; the datagram being sent

%if WG_ROOMS != 8
  %error "sv_census walks the rooms with a bit of one byte"
%endif
%if MB_STATE - MB_NICK != SEAT_MST || ST_SIZE != 16 || ST_KEY - ST_SID != D_KEY - D_SID
  %error "wgserv.inc copies these as they lie on the wire"
%endif
%if MAKE_NICK != JOIN_NICK || NO_REASON != RUN_TAG || NO_REASON != GO_TAG || NO_WHAT != NO_REASON + 1
  %error "wgserv.inc takes these two for one"
%endif

sv_all:     db 255, 255, 255, 255
            dw WG_PORT

; =============================================================================
; Below, BX = a room and DI = a member of it. A routine keeps both unless it
; says so, and changes AX and CX
; =============================================================================
; sv_room - BX = the room of slot AL (its low four bits: 15 is past them all)
sv_room:
    and al, 15
    mov ah, RM_SIZE
    mul ah
    add ax, sv_rooms
    mov bx, ax
    ret
%if RM_SIZE > 255
  %error "sv_room multiplies by a byte"
%endif

; sv_live - ZF=0: BX is a room to join, starting or playing. Changes nothing
sv_live:
    cmp word [bx+RM_RID], 0
    je .ret
    cmp byte [bx+RM_STATE], RS_CLOSING
.ret:
    ret

; sv_on - ZF=1: this is no server now (155.4). Changes nothing
sv_on:
    cmp byte [sv_takes], 0
    jne .ret
    push bx
    mov bx, sv_rooms
.r:
    cmp word [bx+RM_RID], 0
    jne .out
    add bx, RM_SIZE
    cmp bx, SV_END
    jb .r                       ; (ZF=1 at the end)
.out:
    pop bx
.ret:
    ret

; sv_census - DL = the live rooms, DH = the live mask, AL = the LIST pages.
; Changes BX
sv_census:
    xor dx, dx
    mov bx, sv_rooms
    mov al, 1
.r:
    call sv_live
    jz .next
    or dh, al
    inc dx
.next:
    add bx, RM_SIZE
    shl al, 1
    jnz .r
    mov al, dl
    inc ax
    shr al, 1
    ret

; sv_count - AL = the seats taken. Changes AL alone
sv_count:
    push cx
    push di
    lea di, [bx+RM_MEMB]
    mov cx, 4
    mov al, 0
.m:
    cmp byte [di+MB_STATE], 1   ; CF=1 empty
    cmc
    adc al, 0
    add di, MB_SIZE
    loop .m
    pop di
    pop cx
    ret

; sv_each - AX = a routine, called for every member there is: BX, DI, and DX
; as it came. It keeps BX, DI and SI
sv_each:
    push si
    push di
    mov si, ax
    lea di, [bx+RM_MEMB]
    mov cx, 4
.m:
    cmp byte [di+MB_STATE], M_EMPTY
    je .next
    push cx
    call si
    pop cx
.next:
    add di, MB_SIZE
    loop .m
    pop di
    pop si
    ret

; sv_same - ZF=1: member DI has the address the datagram came from
sv_same:
    cmp byte [di+MB_STATE], 1
    jb .ret                     ; (ZF=0: an empty seat)
    push cx
    push si
    push di
    mov si, [sv_from]
    add di, MB_ADDR
    mov cx, 3
    repe cmpsw
    pop di
    pop si
    pop cx
.ret:
    ret

; sv_him - DI = the member of BX the datagram is from, by its address AND its
; key. CF=1 nobody. Changes SI
sv_him:
    lea di, [bx+RM_MEMB]
    mov cx, 4
    mov si, [sv_d]
.m:
    call sv_same
    jne .next
    mov ax, [si+D_KEY]
    cmp ax, [di+MB_KEY]
    jne .next
    mov ax, [si+D_KEY+2]
    cmp ax, [di+MB_KEY+2]
    je .ret                     ; (CF=0)
.next:
    add di, MB_SIZE
    loop .m
    stc
.ret:
    ret

sv_heard:
    mov ax, [sv_now]
    mov [di+MB_HEARD], ax
    mov byte [bx+RM_IDLE], 0
    ret

; sv_clear - no room in BX any more. sv_empty - nobody in DI
sv_clear:
    push di
    mov di, bx
    mov cx, RM_SIZE / 2
    call sv_zero
    pop di
    ret
sv_empty:
    mov cx, MB_SIZE / 2
sv_zero:                        ; CX words at DI, which it keeps
    push di
    xor ax, ax
    rep stosw
    pop di
    ret
%if (RM_SIZE | MB_SIZE) & 1
  %error "sv_zero clears words"
%endif

; =============================================================================
; What happens to a room
; =============================================================================
; sv_close - closed, AL = the reason: every member is owed it
sv_close:
    mov byte [bx+RM_STATE], RS_CLOSING
    mov [bx+RM_REASON], al
    mov ax, [sv_now]
    mov [bx+RM_AT], ax
    mov ax, .one
    jmp sv_each
.one:
    and byte [di+MB_OWES], OW_TIMED | OW_GOT
; sv_gone - DI is owed the reason its room closed for
sv_gone:
    mov al, [bx+RM_REASON]
    xor ah, ah
; sv_no - DI is owed a NO: AL = the reason, AH = the type refused
sv_no:
    mov [di+MB_WHY], ax
    or byte [di+MB_OWES], OW_NO
    ret

; sv_leave - DI leaves, or asked for another seat
sv_leave:
    call sv_empty
    mov ah, [bx+RM_STATE]
    cmp ah, RS_CLOSING
    je sv_ret
    lea cx, [bx+RM_MEMB]
    mov al, R_MAKERLEFT
    cmp di, cx
    je sv_close
    mov al, R_TOOFEW
    cmp ah, RS_START
    je sv_reopen
; sv_allback - a PLAYING room opens once nobody in it still plays
sv_allback:
    cmp byte [bx+RM_STATE], RS_PLAY
    jne sv_ret
    push di
    lea di, [bx+RM_MEMB]
    mov cx, 4
.m:
    cmp byte [di+MB_STATE], M_PLAY
    je .no
    add di, MB_SIZE
    loop .m
.no:
    pop di
    je sv_ret
    mov al, 0
; sv_reopen - OPEN again, AL = the reason. Nobody is ready, all are owed a SEAT
sv_reopen:
    mov [bx+RM_REASON], al
    inc byte [bx+RM_GEN]
    mov byte [bx+RM_RUNS], 0
    mov dl, [bx+RM_STATE]
    mov byte [bx+RM_STATE], RS_OPEN
    mov ax, .one
    jmp sv_each
.one:
    mov byte [di+MB_STATE], M_HERE
    and byte [di+MB_OWES], OW_TIMED
    or byte [di+MB_OWES], OW_SEAT
    cmp dl, RS_PLAY             ; silence was not absence till now
    jne sv_ret
    mov ax, [sv_now]
    mov [di+MB_HEARD], ax
sv_ret:
    ret

; sv_start - DI asked for the start of BX, which is OPEN
sv_start:
    lea cx, [bx+RM_MEMB]
    mov al, R_NOTMAKER
    cmp di, cx
    jne .no
    call sv_count
    cmp al, 2
    mov al, R_TOOFEW
    jb .no
    lea si, [bx+RM_MEMB+MB_SIZE]
    mov cx, 3
    mov al, R_NOTREADY          ; (the maker himself is always ready)
.ready:
    cmp byte [si+MB_STATE], M_HERE
    je .no
    add si, MB_SIZE
    loop .ready
    push di                     ; every pair of them near?
    lea dx, [bx+RM_SIZE]
    lea si, [bx+RM_MEMB]
.i:
    cmp byte [si+MB_STATE], M_EMPTY
    je .inext
    mov di, si
.j:
    add di, MB_SIZE
    cmp di, dx
    jae .inext
    cmp byte [di+MB_STATE], M_EMPTY
    je .j
    call sv_near
    jnc .j
    pop di
    mov al, R_FAR
.no:
    mov ah, WGT_START
    jmp sv_no
.inext:
    add si, MB_SIZE
    cmp si, dx
    jb .i
    pop di
    mov byte [bx+RM_STATE], RS_START
    mov byte [bx+RM_REASON], 0
    inc byte [bx+RM_GEN]
    mov ax, [sv_now]
    mov [bx+RM_AT], ax
    mov ax, [sv_rnd]
    or ax, ax
    jnz .tag
    inc ax
.tag:
    mov [bx+RM_TAG], ax
    mov ax, .one
    call sv_each
; sv_goround - GO to every member, those who have answered too
sv_goround:
    mov ax, [sv_now]
    mov [bx+RM_ROUND], ax
    mov ax, .one
    jmp sv_each
.one:
    or byte [di+MB_OWES], OW_GO
    ret
sv_start.one:
    and byte [di+MB_OWES], OW_TIMED
    ret

; sv_near - CF=0: members SI and DI can reach each other (155.2). Changes AX
sv_near:
    cmp byte [si+MB_ADDR], 0    ; the local player is near to everyone
    je .ret
    cmp byte [di+MB_ADDR], 0
    je .ret
    mov ax, [si+MB_ADDR]
    cmp ax, [di+MB_ADDR]
    jne .far
    mov ax, [si+MB_ADDR+2]
    xor ax, [di+MB_ADDR+2]
    or al, al
    jnz .far
    mov ax, WG_PORT             ; (two at one address, behind a router, have
    cmp ax, [si+MB_ADDR+4]      ; two ports, and one is not this)
    jne .far
    cmp ax, [di+MB_ADDR+4]
    je .ret
.far:
    stc
.ret:
    ret

; sv_play - every GOT is in: PLAYING, and the first round of RUN
sv_play:
    mov byte [bx+RM_STATE], RS_PLAY
    mov byte [bx+RM_IDLE], 0
    mov byte [bx+RM_RUNS], 7
    mov ax, .one
    call sv_each
; sv_runround - a round of RUN: six to the others, and then the local player's
sv_runround:
    mov ax, [sv_now]
    mov [bx+RM_ROUND], ax
    dec byte [bx+RM_RUNS]
    mov ax, .one
    jmp sv_each
.one:
    mov al, [bx+RM_RUNS]
    cmp byte [di+MB_ADDR], 0
    je .local
    or al, al
    jz .ret
.owe:
    or byte [di+MB_OWES], OW_RUN
.ret:
    ret
.local:
    or al, al
    jz .owe
    ret
sv_play.one:
    mov byte [di+MB_STATE], M_PLAY
    and byte [di+MB_OWES], OW_TIMED | OW_GOT
    ret

; =============================================================================
; A datagram in
; =============================================================================
; sv_init - once, when the port first comes up. AX = a random word: the sid (0
; reads as 1)
sv_init:
    or ax, ax
    jnz .set
    inc ax
.set:
    mov [sv_sid], ax
    ret

sv_drop:                        ; a datagram dropped, or an answer to a stranger
    inc word [sv_bad]
    ret

; sv_take - a datagram for this half: of 4 bytes or more, B7h first, a type
; under 16. Nothing else of it has been checked
; in:  SI = it, CX = its length, BX = its source's six bytes, DX = the tick,
;      AX = a random word (a rid, or a tag), DI = 1 off the card, 0 from the
;      local player. SI and BX are the caller's buffers: good for the call
sv_take:
    mov [sv_now], dx
    mov [sv_rnd], ax
    mov [sv_d], si
    mov [sv_from], bx
    cmp byte [bx], 0            ; the local player may ask one that is off for
    je .env                     ; a room
    call sv_on
    jz sv_drop
.env:
    call pr_env
    jnc .ours
    or [sv_other], al
    jmp short sv_drop
.ours:
    cmp al, WGT_TOCL
    jae sv_drop
    cmp al, WGT_SEEK
    je .seek
    mov dx, [si+D_SID]
    cmp dx, [sv_sid]
    je .sid
    cmp al, WGT_LEAVE
    je sv_drop
    mov ax, R_RESTART           ; (and 0: it is out of the room)
    call sv_answer
    jmp short sv_drop
.seek:
    mov al, 0
    mov ah, [si+SEEK_PAGE]
    test byte [si+SEEK_FLAGS], 1
    jnz sv_answer
    mov byte [sv_seek], 1
    ret
.sid:
    cmp al, WGT_MAKE
    je sv_make
    mov ax, [si+D_W]            ; each field against its bound, and only then
    mov dl, WG_ROOMS            ; does it index anything
    call pr_rid
    jc sv_drop
    mov al, [si+D_TYPE]
    cmp al, WGT_JOIN
    jne .word
    mov al, [si+JOIN_GAME]
    call pr_game
    jc sv_drop
    jmp sv_join
.word:
    cmp al, WGT_GOT
    jne sv_word
    cmp byte [si+GOT_RESULT], R_MAX
    ja sv_drop
    jmp sv_word

; sv_refuse - the MAKE or JOIN is answered NO, AL = the reason
sv_refuse:
    mov si, [sv_d]
    mov ah, [si+D_TYPE]
; sv_answer - one who is no member is owed a NO (AL = the reason, AH = the
; type refused or 0), or with AL = 0 the page AH. Dropped when four wait.
; The sid in it is the datagram's: ours, but in the NO that says it is not
sv_answer:
    cmp byte [sv_sn], SV_WAIT
    jae sv_drop
    push ax
    mov al, [sv_sn]
    inc byte [sv_sn]
    mov ah, ST_SIZE
    mul ah
    add ax, sv_strs
    mov di, ax
    mov si, [sv_from]
    movsw
    movsw
    movsw
    pop ax
    stosw
    mov si, [sv_d]
    add si, D_SID
    mov cx, (D_KEY + 4 - D_SID) / 2
    rep movsw
    ret

; sv_again - a MAKE or JOIN: CF=1 it was a repeat, and is owed what it has.
; CF=0 it is new, and the seat its address held under another key has left
sv_again:
    mov bx, sv_rooms
.r:
    call sv_him
    jnc .have
    add bx, RM_SIZE
    cmp bx, SV_END
    jb .r
    mov bx, sv_rooms
.old:
    call sv_live
    jz .next
    lea di, [bx+RM_MEMB]
    mov cx, 4
.m:
    call sv_same
    je .lost
    add di, MB_SIZE
    loop .m
.next:
    add bx, RM_SIZE
    cmp bx, SV_END
    jb .old
    clc
    ret
.lost:
    call sv_leave               ; the only one: this is how it stays so
    clc
    ret
.have:
    mov al, [bx+RM_STATE]
    cmp al, RS_CLOSING
    jne .here
    call sv_gone
    stc
    ret
.here:
    cmp al, RS_START            ; (GO is its answer there)
    je .heard
    or byte [di+MB_OWES], OW_SEAT
.heard:
    call sv_heard
    stc
    ret

sv_make:
    mov al, [si+MAKE_GAME]
    call pr_game
    jc .asked                   ; an unknown game is refused and not dropped
    mov al, [si+MAKE_SEATS]
    cmp al, 2
    jb .drop
    cmp al, ah
    jbe .asked
.drop:
    jmp sv_drop
.asked:
    call sv_again
    jc .ret
    mov si, [sv_d]
    cmp byte [sv_takes], 0
    jne .may
    mov bx, [sv_from]
    cmp byte [bx], 0
    mov al, R_CLOSED
    jne sv_refuse
.may:
    mov al, [si+MAKE_GAME]
    call pr_game
    mov al, R_REVISION
    jc sv_refuse
    call sv_free
    mov al, R_SLOTS
    jc sv_refuse
    call sv_clear
    mov ax, [sv_rnd]
    and ax, 0xFFF0
    jnz .rid
    mov al, 0x10
.rid:
    or al, dl
    mov [bx+RM_RID], ax
    inc byte [bx+RM_GEN]
    mov ax, [si+MAKE_GAME]
    mov [bx+RM_GAME], ax
    mov al, [si+MAKE_SEATS]
    mov [bx+RM_SEATS], al
    push si
    add si, MAKE_NAME
    lea di, [bx+RM_NAME]
    mov cx, WG_NAMEN
    call pr_text
    pop si
    lea di, [bx+RM_MEMB]
; sv_sit - who sent datagram SI takes the empty seat DI
sv_sit:
    mov byte [di+MB_STATE], M_HERE
    mov byte [di+MB_OWES], OW_SEAT
    mov ax, [si+D_KEY]
    mov [di+MB_KEY], ax
    mov ax, [si+D_KEY+2]
    mov [di+MB_KEY+2], ax
    push di
    add si, MAKE_NICK
    mov cx, WG_NICKN
    call pr_text
    pop di
    push di
    mov si, [sv_from]
    add di, MB_ADDR
    movsw
    movsw
    movsw
    pop di
    jmp sv_heard
sv_make.ret:
    ret
%if MB_NICK
  %error "sv_sit writes the nick at the member"
%endif

; sv_free - BX = a slot for a room, DL = its number: an empty one, or the
; PLAYING one unheard for longest, WG_SPARE minutes at least. CF=1 none.
; Changes DI, DX
sv_free:
    mov bx, sv_rooms
    xor dx, dx                  ; DL = the slot, DH = the longest so far...
    xor di, di                  ; ...DI and CL whose
.r:
    cmp word [bx+RM_RID], 0
    je .ret                     ; (CF=0)
    cmp byte [bx+RM_STATE], RS_PLAY
    jne .next
    mov al, [bx+RM_IDLE]
    cmp al, WG_SPARE
    jb .next
    cmp al, dh
    jbe .next
    mov dh, al
    mov di, bx
    mov cl, dl
.next:
    add bx, RM_SIZE
    inc dl
    cmp dl, WG_ROOMS
    jb .r
    mov bx, di
    mov dl, cl
    cmp dh, 1                   ; CF=1: there was none
.ret:
    ret

sv_join:
    call sv_again
    jc sv_make.ret
    mov si, [sv_d]
    mov ax, [si+D_W]
    mov dx, ax
    call sv_room
    mov al, R_NOROOM
    cmp dx, [bx+RM_RID]
    jne .no
    mov ah, [bx+RM_STATE]
    cmp ah, RS_CLOSING
    je .no
    mov al, R_STARTED
    or ah, ah
    jnz .no
    call sv_count
    cmp al, [bx+RM_SEATS]
    mov al, R_FULL
    jae .no
    mov dx, [si+JOIN_GAME]      ; the game and its revision
    cmp dx, [bx+RM_GAME]
    mov al, R_REVISION
    jne .no
    lea di, [bx+RM_MEMB]
.seat:
    cmp byte [di+MB_STATE], M_EMPTY
    je sv_sit
    add di, MB_SIZE             ; (one is empty: fewer than four are taken)
    jmp short .seat
.no:
    jmp sv_refuse
%if MAKE_REV != MAKE_GAME + 1 || JOIN_REV != JOIN_GAME + 1 || RM_REV != RM_GAME + 1 || RS_OPEN
  %error "sv_make and sv_join take a game and its revision as one word"
%endif

; sv_word - a STAY, START, LEAVE or GOT whose rid is a rid
sv_word:
    mov ax, [si+D_W]
    mov dx, ax
    call sv_room
    mov al, R_NOROOM
    cmp dx, [bx+RM_RID]
    jne .nobody
    call sv_him
    jnc .him
    mov al, R_SILENT
    cmp byte [bx+RM_STATE], RS_CLOSING
    jne .nobody
    mov al, R_NOROOM
.nobody:
    mov ah, 0
    cmp byte [si+D_TYPE], WGT_LEAVE
    je .ret
    jmp sv_answer
.him:
    mov al, [si+D_TYPE]
    cmp al, WGT_LEAVE
    jne .stays
    jmp sv_leave
.stays:
    mov ah, [bx+RM_STATE]
    cmp ah, RS_CLOSING
    jne .live
    jmp sv_gone
.live:
    cmp al, WGT_STAY
    je .stay
    cmp al, WGT_START
    je .start
    or ah, ah                   ; GOT. In OPEN the start is off, and the SEAT
    jz .seat                    ; that said so was lost
    mov dx, [si+GOT_TAG]
    cmp dx, [bx+RM_TAG]
    jne .ret
    call sv_heard
    cmp byte [bx+RM_STATE], RS_PLAY
    je .run
    mov al, [si+GOT_RESULT]
    or al, al
    jz .got
    jmp sv_reopen
.got:
    or byte [di+MB_OWES], OW_GOT
    lea si, [bx+RM_MEMB]
    mov cx, 4
.all:
    cmp byte [si+MB_STATE], M_EMPTY
    je .next
    test byte [si+MB_OWES], OW_GOT
    jz .ret
.next:
    add si, MB_SIZE
    loop .all
    jmp sv_play
.run:
    cmp byte [di+MB_ADDR], 0    ; the local player goes last, and his GOT does
    jne .owerun                 ; not bring it sooner
    cmp byte [bx+RM_RUNS], 0
    jne .ret
.owerun:
    or byte [di+MB_OWES], OW_RUN
.ret:
    ret
.seat:
    or byte [di+MB_OWES], OW_SEAT
    jmp sv_heard

.stay:
    call sv_heard
    mov ah, [bx+RM_STATE]
    cmp ah, RS_START            ; GO is its answer: a SEAT would carry the new
    je .ret                     ; gen, and the GO after it would not be newer
    or byte [di+MB_OWES], OW_SEAT
    mov al, [si+STAY_GEN]
    cmp al, [bx+RM_GEN]
    jne .ret
    or ah, ah
    jnz .back
    mov al, [si+STAY_FLAGS]
    and al, 1
    add al, M_HERE
    mov [di+MB_STATE], al
    ret
.back:
    mov byte [di+MB_STATE], M_HERE
    jmp sv_allback

.start:
    mov al, [si+START_GEN]
    cmp al, [bx+RM_GEN]
    jne .ret
    cmp ah, RS_START
    je .ret
    call sv_heard
    cmp byte [bx+RM_STATE], RS_OPEN
    jne .reopen
    jmp sv_start
.reopen:                        ; PLAYING: a maker who is back opens it, without
    lea ax, [bx+RM_MEMB]        ; those who are not
    cmp di, ax
    jne .ret
    cmp byte [di+MB_STATE], M_HERE
    jne .ret
    mov ax, .away
    call sv_each
    mov al, 0
    jmp sv_reopen
.away:
    cmp byte [di+MB_STATE], M_HERE
    je .ret
    jmp sv_empty
%if M_READY != M_HERE + 1
  %error "a STAY's ready bit steps M_HERE to M_READY"
%endif

; =============================================================================
; A tick
; =============================================================================
; sv_tick - once a tick, after the datagrams: the timers, the beacon, what is
; owed (at most two answers). DX = the tick. Nothing while it is off (155.4)
sv_tick:
    mov [sv_now], dx
    cmp byte [sv_ran], 0
    jne .minutes
    mov byte [sv_ran], 1
    mov [sv_minat], dx
.minutes:
    mov ax, [sv_now]
    sub ax, [sv_minat]
    cmp ax, WG_MINUTE
    jb .rooms
    add word [sv_minat], WG_MINUTE
    mov bx, sv_rooms
.idle:
    cmp byte [bx+RM_IDLE], WG_LONG
    jae .inext
    inc byte [bx+RM_IDLE]
.inext:
    add bx, RM_SIZE
    cmp bx, SV_END
    jb .idle
    jmp short .minutes
.rooms:
    mov bx, sv_rooms
.r:
    cmp word [bx+RM_RID], 0
    je .next
    call sv_roomtick
.next:
    add bx, RM_SIZE
    cmp bx, SV_END
    jb .r
    call sv_on
    jnz .on
    mov byte [sv_sn], 0
    ret
.on:
    cmp byte [sv_beaten], 0
    je .beat
    mov ax, [sv_now]
    sub ax, [sv_beatat]
    cmp ax, WG_BEAT
    jae .beat
    cmp byte [sv_seek], 0
    je sv_pay
    cmp ax, 4
    jb sv_pay
.beat:
    call sv_census
    cmp [sv_page1], al
    jbe .page
    mov byte [sv_page1], 0
.page:
    mov al, [sv_page1]
    call sv_page
    mov di, sv_all
    call wg_svsend
    jc sv_pay                   ; (the next tick again)
    mov ax, [sv_now]
    mov [sv_beatat], ax
    mov byte [sv_beaten], 1
    mov byte [sv_seek], 0
    inc byte [sv_page1]

; sv_pay - what is owed: two sends at most, to the members in turn and the
; strangers as one place after them. Whose turn it is keeps it through two more
; ticks when a send to it fails, and then it passes on. Every place is looked
; at once at most. DL = the place, DH = the places still to look at
sv_pay:
    mov byte [sv_left], SV_SENDS
    mov dl, [sv_turn]
    mov dh, SV_PLACES
    mov al, dl
    shr al, 1
    shr al, 1
    call sv_room                ; (the strangers' is past the last, and not read)
    mov al, dl
    and al, 3
    mov ah, MB_SIZE
    mul ah
    lea di, [bx+RM_MEMB]
    add di, ax
.place:
    cmp dl, SV_PLACES - 1
    je .stranger
    test dl, 3                  ; a room nobody is owed anything in is passed
    jnz .one                    ; over whole: most of them, at most ticks
    cmp dh, 4
    jb .one
    mov al, [bx+RM_MEMB+MB_OWES]
    or al, [bx+RM_MEMB+MB_SIZE+MB_OWES]
    or al, [bx+RM_MEMB+2*MB_SIZE+MB_OWES]
    or al, [bx+RM_MEMB+3*MB_SIZE+MB_OWES]
    test al, OW_ANY
    jnz .one
    add dl, 3                   ; (the turn is its first place, or not in it)
    sub dh, 3
    add di, 3 * MB_SIZE
    mov al, dl
    sub al, 3
    cmp al, [sv_turn]
    jne .next
    call .pass
    jmp short .next
.one:
    mov al, [di+MB_OWES]
    and al, OW_ANY
    jz .none
    mov ah, al                  ; the lowest bit: NO, GO, RUN, SEAT
    neg ah
    and al, ah
    cmp al, OW_SEAT
    jne .send
    test byte [di+MB_OWES], OW_TIMED
    jz .send
    mov cx, [sv_now]
    sub cx, [di+MB_SEATAT]
    cmp cx, WG_SEATGAP
    jb .none
.send:
    push ax
    push dx
    push di
    call sv_build
    pop di
    push di
    add di, MB_ADDR
    call wg_svsend
    pop di
    pop dx
    pop ax
    jc .failed
    not al
    and [di+MB_OWES], al
    test al, OW_SEAT
    jnz .sent
    or byte [di+MB_OWES], OW_TIMED
    mov ax, [sv_now]
    mov [di+MB_SEATAT], ax
.sent:
    cmp dl, [sv_turn]
    jne .took
    call .pass
.took:
    dec byte [sv_left]
    jz .ret
.next:
    inc dl
    cmp dl, SV_PLACES
    jae .wrap
    test dl, 3
    jnz .seat
    add bx, RM_SIZE
    add di, RM_MEMB
.seat:
    add di, MB_SIZE
    jmp short .more
.wrap:
    xor dl, dl
    mov bx, sv_rooms
    mov di, sv_rooms + RM_MEMB
.more:
    dec dh
    jnz .place
.ret:
    ret
.none:
    cmp dl, [sv_turn]
    jne .next
    call .pass
    jmp short .next
.failed:
    cmp dl, [sv_turn]
    jne .took
    inc byte [sv_tries]
    cmp byte [sv_tries], SV_TRIES
    jb .took
    call .pass
    cmp dl, SV_PLACES - 1
    jne .took
    call sv_shift               ; (a stranger asks again)
    jmp short .took
.stranger:
    cmp byte [sv_sn], 0
    je .none
    push dx
    push bx
    push di
    call sv_strange
    mov di, sv_strs + ST_ADDR
    call wg_svsend
    pop di
    pop bx
    pop dx
    jc .failed
    call sv_shift
    jmp short .sent
.pass:                          ; the turn goes to the next place
    mov al, dl
    inc al
    cmp al, SV_PLACES
    jb .set
    mov al, 0
.set:
    mov [sv_turn], al
    mov byte [sv_tries], 0
    ret

; sv_shift - the first stranger has been answered, or given up
sv_shift:
    push si
    push di
    mov di, sv_strs
    mov si, sv_strs + ST_SIZE
    mov cx, (SV_WAIT - 1) * ST_SIZE / 2
    rep movsw
    dec byte [sv_sn]
    pop di
    pop si
    ret

; sv_roomtick - BX's own timers
sv_roomtick:
    mov dx, [sv_now]
    mov al, [bx+RM_STATE]
    or al, al
    jz .open
    cmp al, RS_PLAY
    je .play
    mov cx, dx
    sub cx, [bx+RM_AT]
    cmp al, RS_START
    jne .closing
    mov al, R_NOANSWER
    cmp cx, WG_GOMAX
    jb .round
    jmp sv_reopen
.round:
    sub dx, [bx+RM_ROUND]
    cmp dx, 9
    jb .ret
    jmp sv_goround
.closing:
    cmp cx, WG_CLOSING
    jb .ret
.clear:
    jmp sv_clear
.play:
    cmp byte [bx+RM_RUNS], 0
    je .long
    sub dx, [bx+RM_ROUND]
    cmp dx, 3
    jb .long
    call sv_runround
.long:
    cmp byte [bx+RM_IDLE], WG_LONG
    jae .clear
.ret:
    ret
.open:                          ; (every room at every tick: no sv_each)
    lea di, [bx+RM_MEMB]
    mov cx, 4
.m:
    cmp byte [di+MB_STATE], M_EMPTY
    je .mnext
    mov ax, dx
    sub ax, [di+MB_HEARD]
    cmp ax, WG_GONE
    jae .silent
.mnext:
    add di, MB_SIZE
    loop .m
    ret
.silent:
    cmp cl, 4                   ; the maker: the room closes
    mov al, R_MAKERLEFT
    jne .empty
    jmp sv_close
.empty:
    push cx
    call sv_empty
    pop cx
    jmp short .mnext

; =============================================================================
; Datagrams out. Each is built in sv_out: SI = it, CX = its length. They
; change every register but BX
; =============================================================================
; sv_begin - one begun: AL = its type, CX = its +6 word. DI = it, CX = its
; length. Keeps SI
sv_begin:
    mov dx, [sv_sid]
    mov di, sv_out
    jmp pr_head

; sv_page - LIST page AL; 0, or past the last, is HERE. Changes BX
sv_page:
    push ax
    call sv_census
    mov ah, al                  ; the pages
    pop cx                      ; CL = the page
    mov al, WGT_HERE
    or cl, cl
    jz .here
    cmp cl, ah
    jbe .list
.here:
    push ax
    push dx
    mov cl, dh
    xor ch, ch
    call sv_begin
    pop dx
    pop ax
    push cx
    mov al, dl
    push ax
    mov al, ah
    mov ah, [sv_takes]
    xchg al, ah                 ; AL = the flags, AH = the pages
    mov [di+HERE_FLAGS], ax
    pop ax
    mov ah, WG_ROOMS
    mov [di+HERE_ROOMS], ax
    add di, HERE_NAME
    mov si, sv_name
    mov cx, WG_NAMEN / 2
    rep movsw
.done:
    pop cx
    mov si, sv_out
    ret
.list:
    push cx
    mov cl, dh
    xor ch, ch
    mov al, WGT_LIST
    call sv_begin
    pop dx
    push cx
    dec dx
    shl dl, 1                   ; DL = the live rooms before this page
    mov dh, 2
    add di, LIST_REC
    mov bx, sv_rooms
.r:
    call sv_live
    jz .next
    dec dl
    jns .next
    mov ax, [bx+RM_RID]
    stosw
    mov ax, [bx+RM_GAME]
    stosw
    call sv_count
    mov ah, [bx+RM_SEATS]
    stosw
    mov al, [bx+RM_STATE]
    xor ah, ah
    stosw
    lea si, [bx+RM_NAME]
    mov cx, WG_NAMEN / 2
    rep movsw
    lea si, [bx+RM_MEMB+MB_NICK]
    mov cx, WG_NICKN / 2
    rep movsw
    dec dh
    jz .done
.next:
    add bx, RM_SIZE
    cmp bx, SV_END
    jb .r
    jmp short .done
%if ROW_SIZE != 8 + WG_NAMEN + WG_NICKN || HERE_MOST != HERE_ROOMS + 1 || HERE_PAGES != HERE_FLAGS + 1
  %error "sv_page writes these in one run"
%endif

; sv_strange - what the first stranger is owed
sv_strange:
    mov al, [sv_strs+ST_WHAT]
    cmp byte [sv_strs+ST_WHY], 0
    je sv_page
    mov al, WGT_NO
    mov cx, [sv_strs+ST_W]
    mov dx, [sv_strs+ST_SID]
    mov di, sv_out
    call pr_head
    mov ax, [sv_strs+ST_KEY]
    mov [di+D_KEY], ax
    mov ax, [sv_strs+ST_KEY+2]
    mov [di+D_KEY+2], ax
    mov ax, [sv_strs+ST_WHY]
    jmp short sv_build.built

; sv_build - what member DI of BX is owed by the bit AL
sv_build:
    mov si, di
    mov cx, [bx+RM_RID]
    cmp al, OW_SEAT
    je .seat
    cmp al, OW_GO
    je .go
    cmp al, OW_RUN
    mov al, WGT_RUN
    je .run
    mov al, WGT_NO
    call .keyed
    mov ax, [si+MB_WHY]
.built:                         ; AX = the word behind the key
    mov [di+NO_REASON], ax
    mov si, di
    ret
.run:
    call .keyed
    mov ax, [bx+RM_TAG]
    jmp short sv_build.built
.keyed:
    call sv_begin
    mov ax, [si+MB_KEY]
    mov [di+D_KEY], ax
    mov ax, [si+MB_KEY+2]
    mov [di+D_KEY+2], ax
    ret

.seat:
    mov al, WGT_SEAT
    call sv_begin
    push cx
    add di, SEAT_STATE
    mov al, [bx+RM_STATE]
    mov ah, [bx+RM_GAME]
    stosw
    mov ax, si
    sub ax, bx
    sub ax, RM_MEMB
    mov cl, MB_SIZE
    div cl
    mov ah, al                  ; its seat
    mov al, [bx+RM_SEATS]
    stosw
    push si
    lea si, [bx+RM_NAME]
    mov cx, WG_NAMEN / 2
    rep movsw
    lea si, [bx+RM_MEMB]
    mov dx, 4
.memb:
    mov cx, SEAT_MSZ
    rep movsb
    add si, MB_SIZE - SEAT_MSZ
    dec dx
    jnz .memb
    pop si
    mov al, [bx+RM_GEN]
    mov ah, [bx+RM_REASON]
    stosw
    mov ax, [si+MB_KEY]
    stosw
    pop cx
    mov si, sv_out
    ret

.go:
    mov al, WGT_GO
    call .keyed
    mov al, [bx+RM_GAME]
    mov [di+GO_GAME], al
    mov al, [bx+RM_GEN]
    mov [di+GO_GEN], al
    push cx
    push di
    lea di, [bx+RM_MEMB]        ; its place among the seats taken: no holes
    mov ah, 0
.before:
    cmp di, si
    je .place
    cmp byte [di+MB_STATE], 1
    cmc
    adc ah, 0
    add di, MB_SIZE
    jmp short .before
.place:
    pop di
    call sv_count
    xchg al, ah
    mov [di+GO_SEAT], ax        ; and how many they are
    lea si, [bx+RM_MEMB]        ; everyone links to the maker...
    or al, al
    jnz .to
    cmp ah, 2
    mov byte [di+GO_FLAGS], 1   ; ...who of three or more listens...
    jne .tag
    mov byte [di+GO_FLAGS], 0
.other:                         ; ...and of two links to the other
    add si, MB_SIZE
    cmp byte [si+MB_STATE], M_EMPTY
    je .other
.to:
    push di
    add si, MB_ADDR
    add di, GO_ADDR
    movsw
    movsw
    movsw
    pop di
.tag:
    pop cx
    mov ax, [bx+RM_TAG]
    jmp sv_build.built
%if GO_N != GO_SEAT + 1 || SEAT_GAME != SEAT_STATE + 1 || SEAT_YOU != SEAT_SEATS + 1 || SEAT_REASON != SEAT_GEN + 1
  %error "sv_build writes these as words"
%endif

; =============================================================================
; Stopping, and coming back
; =============================================================================
; sv_others - how many rooms are live besides one. AL = the slot not counted,
; FFh none of them. out: AX = the count. (Start asks first when it is not 0)
sv_others:
    call sv_spare
    xor dx, dx
.r:
    call sv_rest
    jc .out
    inc dx
    jmp short .r
.out:
    mov ax, dx
    ret

; sv_spare - before sv_rest: the slot AL is left out
sv_spare:
    call sv_room                ; (FFh: past the last)
    mov [sv_keep], bx
    mov bx, sv_rooms - RM_SIZE
    ret

; sv_rest - BX = the next live room but that one. CF=1 no more. Keeps the rest
sv_rest:
    add bx, RM_SIZE
    cmp bx, SV_END
    cmc
    jc .ret
    cmp bx, [sv_keep]
    je sv_rest
    call sv_live
    jz sv_rest
    clc
.ret:
    ret

; sv_stopround - NO 14 to every member of every room but the one in slot AL
; (FFh none), sent now and not owed. The core calls it on three ticks running,
; and then sv_stop
sv_stopround:
    call sv_spare
.r:
    call sv_rest
    jc .ret
    mov ax, .one
    call sv_each
    jmp short .r
.one:
    push si
    push di
    push word [di+MB_WHY]       ; (what he is owed stays so: the player may
    mov word [di+MB_WHY], R_STOPPED ; turn Serve Rooms on again)
    mov al, OW_NO
    call sv_build
    pop ax
    pop di
    mov [di+MB_WHY], ax
    push di
    add di, MB_ADDR
    call wg_svsend
    pop di
    pop si
.ret:
    ret

; sv_stop - every room but the one in slot AL (FFh none) is gone, and whatever
; was owed to strangers
sv_stop:
    call sv_spare
    mov byte [sv_sn], 0
.r:
    add bx, RM_SIZE             ; (the closing ones too)
    cmp bx, SV_END
    jae .ret
    cmp bx, [sv_keep]
    je .r
    call sv_clear
    jmp short .r
.ret:
    ret

; sv_resume - the port is ours again after a match on this machine: every
; member was heard now, and the minutes count from here. DX = the tick
sv_resume:
    mov [sv_now], dx
    mov [sv_minat], dx
    mov byte [sv_ran], 1
    mov bx, sv_rooms
.r:
    mov ax, sv_heard
    call sv_each
    add bx, RM_SIZE
    cmp bx, SV_END
    jb .r
    ret
