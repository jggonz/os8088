; apps/os88match.inc - a game's side of a WireGames room (SPEC.md 155.8):
; the ticket the lobby starts it with (155.7), and its frames to the other
; machine as UDP datagrams, over apps/os88udp.inc. Written once for
; WireBall, WireFleet, Byteopoly and Cuban Dominoes. WireArena has a UDP
; carrier of its own and takes the ticket alone (MT_TICKETONLY).
;
; **NOTHING HERE PROVES WHO SENT A DATAGRAM.** The address filter below keeps
; another match out of this one. It does not stop a person on the network who
; means to get in (SPEC.md 155): mt_take checks what it is given as if it came
; off a bad cable, its exact length BEFORE any byte past the first.
;
; The includer gives drivers/net/netpkg.inc first, and:
;   mt_blk     MT_SIZE bytes, zero at load. NOT in the serial lease's rings: a
;              cable match writes received bytes there, and MT_ON is what
;              keeps every verb here off ud_blk
;   and, without MT_TICKETONLY:
;   ud_blk     UD_SIZE bytes, zero at load. It MAY lie in the serial ring,
;              which a room match does not lease (and then the game defines
;              MT_REOPEN if it can come back to the room after a cable match)
;   mt_take    called with SI = a datagram, CL = its length (3 to UD_MAX),
;              BX = its source's six bytes; may change any register but DS,
;              ES, BP and the stack
;
; IN THE ENTRY PROC mt_arg and nothing else; from the window's tick mt_tick,
; NEVER inside a SPEC.md 53 bracket (it may attach a driver, 53.7); mt_send
; and mt_poll anywhere the UI task is, the bracket included, though not in a
; rate hook.

MT_PORT     equ 30155           ; WG_PORT: the lobby's, the server's, the games'
MT_MAGIC    equ 0xB7            ; the first byte of a lobby datagram, and of no
                                ; game's frame

; --- mt_blk ------------------------------------------------------------------
MT_ON       equ 0               ; 0 no room match, 1 wanted, 2 the port is up,
                                ; 3 down: refused for good, or mt_close
MT_SEAT     equ 1               ; 0-3; 0 is the room's maker and goes first
MT_N        equ 2               ; players, 2-4
MT_WAIT     equ 3               ; ticks to the next try at the port
MT_TAG      equ 4               ; (w) the match's, random, as GO's bytes lie
MT_PEER     equ 6               ; the address to link to: IP, port. Zeros:
MT_SIZE     equ 12              ; listen (three or four players, seat 0)

%ifndef MT_TICKETONLY
UD_PORT     equ MT_PORT
%include "os88udp.inc"
%endif

; mt_arg - the ticket, `G1snTTTTAAAAAAAAAAAA` (SPEC.md 155.7), checked whole.
; CF = 0: a room match, mt_blk filled and MT_ON 1. CF = 1: no ticket or not a
; good one, an ordinary launch, MT_ON still 0 (the rest of mt_blk may be
; written). It READS AND CLEARS the program's parameter. Entry proc only.
; Changes every register but BX, BP, DS, ES and the stack
mt_arg:
    call OSAPI_ARG_TEXT         ; DX:SI, a NUL text
    jc .out
    push es
    mov es, dx
    cmp word [es:si], 'G1'
    jne .bad
    mov ax, [es:si+2]           ; AL = the seat, AH = the players
    sub ax, '00'
    cmp ah, 4
    ja .bad
    cmp ah, 2
    jb .bad
    cmp al, ah
    jae .bad
    mov [mt_blk+MT_SEAT], ax    ; (and MT_N)
    add si, 4
    mov di, mt_blk+MT_TAG       ; the tag and the address, as they lie
    mov cx, 8
.byte:
    call .nib                   ; (a short text stops here at its NUL)
    mov ah, al
    call .nib
    push cx
    mov cl, 4
    shl ah, cl
    pop cx
    or al, ah
    mov [di], al
    inc di
    loop .byte
    cmp byte [es:si], 0
    jne .bad
    cmp byte [mt_blk+MT_N], 2   ; LISTEN is for three or four: in a match of
    jne .ok                     ; two each seat has the other's address, and
    mov ax, [mt_blk+MT_PEER]    ; filters by it
    or ax, [mt_blk+MT_PEER+2]
    jz .bad
.ok:
    mov byte [mt_blk+MT_ON], 1
    pop es
    clc
.out:
    ret
.nib:                           ; AL = the next hex digit, upper case
    mov al, [es:si]
    inc si
    sub al, '0'
    cmp al, 10
    jb .ret
    sub al, 'A' - '0'
    cmp al, 6
    jae .nbad
    add al, 10
.ret:
    ret
.nbad:
    pop ax                      ; (.nib's return)
.bad:
    pop es
    stc
    ret
%if MT_N != MT_SEAT + 1 || MT_PEER != MT_TAG + 2
  %error "mt_arg stores the seat and the players, the tag and the address, as runs"
%endif

; mt_ident - DX:AX = an identity for a game that lets the LOWER one go first:
; the tag in DX, so equal for the whole room, and in AX the seat in bits 14-15
; over 14 random bits. Store AX, then DX. Keeps the rest
mt_ident:
    call OSAPI_RAND
    and ah, 0x3F
    mov dh, [mt_blk+MT_SEAT]
    ror dh, 1
    ror dh, 1
    or ah, dh
    mov dx, [mt_blk+MT_TAG]
    ret

%ifndef MT_TICKETONLY

; mt_tick - the window's tick: with MT_ON 1, the port asked for every ninth
; tick, the first at once. Up is 2. No address yet and a busy network are
; asked again; anything else (no card, no driver) is 3. UI task, outside any
; bracket: the first try may read a disk. Keeps all but AX
mt_tick:
    cmp byte [mt_blk+MT_ON], 1
    jne .out
    dec byte [mt_blk+MT_WAIT]
    jns .out
    mov byte [mt_blk+MT_WAIT], 8
    call ud_open
    jnc .up
    dec ax                      ; NETE_NOLINK 1 and NETE_BUSY 2, asked again
    cmp ax, NETE_BUSY - NETE_NOLINK
    jbe .out
    inc byte [mt_blk+MT_ON]     ; 3
.up:
    inc byte [mt_blk+MT_ON]     ; 2
.out:
    ret
%if NETE_BUSY != NETE_NOLINK + 1 || NETE_NOLINK != 1
  %error "mt_tick tells NETE_NOLINK and NETE_BUSY from the rest by one compare"
%endif

; mt_send - SI = a frame, CL = its length: to the peer. CF = 1: not sent (the
; port is not up, no ARP answer yet, or the card is busy): send it, or a newer
; one, again. Changes AX, CX, DI
mt_send:
    cmp byte [mt_blk+MT_ON], 2
    jne .no
    mov di, mt_blk+MT_PEER
    jmp ud_send
.no:
    stc
    ret

; mt_poll - CX = at most this many datagrams, each of the match's handed to
; mt_take. Changes every register but DS, ES, BP and the stack
mt_poll:
    cmp byte [mt_blk+MT_ON], 2
    jne mt_tick.out
    jmp ud_poll

; ud_take - os88udp.inc's hand-over: the lobby's datagrams dropped, and in a
; match of two everybody's but the peer's. Three or four do not filter by
; address, as guests link to each other (the game checks MT_TAG)
ud_take:
    cmp byte [si], MT_MAGIC
    je .drop
    cmp byte [mt_blk+MT_N], 2
    jne .ours
    mov ax, [bx]
    cmp ax, [mt_blk+MT_PEER]
    jne .drop
    mov ax, [bx+2]
    cmp ax, [mt_blk+MT_PEER+2]
    jne .drop
    mov ax, [bx+4]
    cmp ax, [mt_blk+MT_PEER+4]
    jne .drop
.ours:
    jmp mt_take
.drop:
    ret

; mt_close - the port released and MT_ON 3; nothing with MT_ON 0. CF = 1: the
; card was busy and MT_ON is as it was: call it again. To play on the cable,
; close until CF = 0 and then store 0. Keeps all but AX
mt_close:
    cmp byte [mt_blk+MT_ON], 0
    je .out                     ; (CF = 0)
    call ud_close
    jc .out
    mov byte [mt_blk+MT_ON], 3
.out:
    ret

%ifdef MT_REOPEN
; mt_open - the room's port wanted again, after mt_close or after a cable match
; (MT_ON 0), whose bytes may lie in ud_blk: it is cleared first. Nothing if it
; is wanted or up. Keeps every register
mt_open:
    cmp byte [mt_blk+MT_ON], 2
    je .out
    cmp byte [mt_blk+MT_ON], 0
    jne .ask
    mov word [ud_blk+UD_ON], 0  ; (and UD_HELD: with 0 nothing was held)
.ask:
    mov byte [mt_blk+MT_ON], 1
    mov byte [mt_blk+MT_WAIT], 0 ; the next mt_tick
.out:
    ret
%endif

%endif                          ; MT_TICKETONLY
