; apps/os88udp.inc - a game's datagrams on ETHER.DRV's UDP verbs (SPEC.md
; 72.24), written once: the network carrier docs/plans/completed/WIREARENA-NET-PLAN.md
; section 1 chose, for matches found by a broadcast and by an address. It
; is apps/os88raw.inc's twin: the same three calls, an address of six
; bytes (an IP address, then a port as a little-endian word) where that one
; has a station address.
;
; ud_open needs the stack to have an address (DHCP bound, or static): the
; caller asks again on its next tick while ud_open answers NETE_NOLINK,
; and falls back to raw frames if it never comes (after ud_close: the port
; is held from the first try on, UD_HELD).
;
; The includer provides:
;   UD_PORT    the port, both ours and the one we send to: a number, or a
;              word in memory (`%define UD_PORT [my_port]`), which may
;              change only while nothing is held
;   ud_blk     UD_SIZE bytes of state (its bss)
;   ud_take    called with SI = a datagram, CL = its length (3 to UD_MAX),
;              BX = its source's six bytes (in ud_blk)

UD_IP       equ 0               ; our address (4), then UD_PORT (2)
UD_ON       equ 6               ; 1: the port is ours and we have an address
UD_HELD     equ 7               ; 1: the port is ours (ud_close gives it back)
UD_BCAST    equ 8               ; 255.255.255.255:UD_PORT (6)
UD_NRX      equ 14              ; (w) datagrams received; (w) polls made
UD_NPOLL    equ 16
UD_SRC      equ 18              ; the last datagram's source (6)
UD_BUF      equ 24              ; a datagram received
UD_MIN      equ 3               ; (a CRC or a type and a body: no game's is less)
UD_MAX      equ 64
UD_SIZE     equ UD_BUF + UD_MAX

; ud_open - the port bound, and our address asked. CF = 1 refused, AX =
;   NETE_NOLINK  no address yet: ask again. The port IS held meanwhile
;   NETE_BUSY    another program has the port or the raw wire, or another
;                task is inside the driver: ask again
;   01xxh        ETHER.DRV could not be attached: AL = the DRVE_* (0: no
;                driver layer). AH is 1 because DRVE 1 and 2 would read as
;                the two above
; UI task. Keeps all but AX
;
; THE BIND COMES FIRST, and DRVU_UP only when the door says nobody is behind
; it: DRVU_UP reads CTRL.DRV off the system disk even for a driver that is up,
; which a one-floppy machine with the game's disk in cannot do. First also
; because a program's first verb decides whether it claims the socket pool,
; and a UDP verb does not (SPEC.md 72.13.4). Bound AGAIN on each try, which
; its holder may (72.24), so a driver that went away in between is found out
%if UD_HELD != UD_ON + 1
  %error "ud_close clears UD_ON and UD_HELD as one word"
%endif
ud_open:
    cmp byte [ud_blk+UD_ON], 0
    jne .ok
    push bx
    push cx
    push di
    call .bind
    jnc .held
    inc ax                      ; NETE_NODRV, the kernel's own, is 0 - asked
    dec ax                      ; so because CF = 1 is the answer of the rest
    jnz .no
    mov ax, (DRVU_UP << 8) | DRVC_NET
    call OSAPI_DRV_USE
    jc .drve
    call .bind
    jc .no
.held:
    mov byte [ud_blk+UD_HELD], 1
    mov bx, (DRVC_NET << 8) | NETV_STATE ; the card pumped: NETV_ADDR does
    call OSAPI_DRV_CALL         ; not, and a late DHCP answer is in its ring
    jc .no
    mov bx, (DRVC_NET << 8) | NETV_ADDR
    mov di, ud_blk+UD_IP
    call OSAPI_DRV_CALL         ; CF = 1: no address yet
    jc .no
    mov ax, 0xFFFF
    mov [ud_blk+UD_BCAST], ax
    mov [ud_blk+UD_BCAST+2], ax
    mov cx, UD_PORT
    mov [ud_blk+UD_IP+4], cx
    mov [ud_blk+UD_BCAST+4], cx
    mov byte [ud_blk+UD_ON], 1
    clc
    jmp .no
.drve:
    mov ah, 1                   ; (CF = 1 still)
.no:
    pop di
    pop cx
    pop bx
    ret
.ok:
    clc
    ret
.bind:                          ; (CF alone is the answer: an ETHER.DRV from
    mov bx, (DRVC_NET << 8) | NETV_UDP ; before 72.24's owner check spends AL)
    mov al, 1
    mov cx, UD_PORT
    call OSAPI_DRV_CALL
    ret

; ud_close - the port released, with an address or without. **IT CAN FAIL**:
; CF = 1, another task is inside the driver, nothing changed, call it again.
; A caller about to hand the port to another program must; at a window's
; close the kernel's teardown frees it anyway. Keeps all but AX
ud_close:
    cmp byte [ud_blk+UD_HELD], 0
    je .out                     ; (CF = 0)
    push bx
    mov bx, (DRVC_NET << 8) | NETV_UDP
    xor ax, ax
    call OSAPI_DRV_CALL
    pop bx
    jnc .gone
    cmp ax, NETE_BUSY           ; (any other refusal is a driver or a card
    je .busy                    ; that is not there: nor is the port)
.gone:
    and word [ud_blk+UD_ON], 0  ; UD_ON and UD_HELD. CF = 0
.out:
    ret
.busy:
    stc
    ret

; ud_send - SI = a datagram, CL = its length, DI = the six bytes it goes to
; (ud_blk+UD_BCAST: everyone on the network). CF = 1: not sent (no ARP
; answer yet, or the card busy - the next one will be). Changes AX, CX
;
; **CF = 0 WITH AX = NETE_BUSY IS NOT SUCCESS**: ETHER.DRV's dispatcher
; answers a call that finds the card busy (its own timers) so, and a
; caller that read CF alone took a busy for a datagram (WIREARENA-NET-PLAN
; 9.2). Both calls here clear AX first and test it.
ud_send:
    cmp byte [ud_blk+UD_ON], 0
    je .no
    push bx
    xor ch, ch
    mov bh, DRVC_NET
    mov bl, NETV_UDPTX
    xor ax, ax
    call OSAPI_DRV_CALL
    pop bx
    jc .out
    xor ax, NETE_BUSY           ; (busy: not sent - CF = 1. XOR and not CMP:
    jnz .out                    ; AX is 0 after a send that worked, and the
    stc                         ; compare would borrow, CF = 1)
.out:
    ret
.no:
    stc
    ret

; ud_poll - CX = at most this many datagrams: each handed to ud_take with
; its source. Changes every register but DS, ES, BP and the stack
ud_poll:
    cmp byte [ud_blk+UD_ON], 0
    je .out
    inc word [ud_blk+UD_NPOLL]
.d:
    push cx
    mov di, ud_blk+UD_SRC       ; the source's six bytes, then the datagram
    mov cx, 6 + UD_MAX          ; (UD_BUF follows UD_SRC)
    mov bh, DRVC_NET
    mov bl, NETV_UDPRX
    xor ax, ax
    call OSAPI_DRV_CALL
    jc .empty
    cmp ax, NETE_BUSY           ; CF = 0 AX = NETE_BUSY: the card was busy
    je .empty                   ; (its own timers): nothing this time
    inc word [ud_blk+UD_NRX]
    cmp cx, UD_MAX              ; (longer than any of ours: not ours)
    ja .n
    cmp cl, UD_MIN              ; (...or shorter)
    jb .n
    mov si, ud_blk+UD_BUF
    mov bx, ud_blk+UD_SRC
    call ud_take
.n:
    pop cx
    loop .d
.out:
    ret
.empty:
    pop cx
    ret
