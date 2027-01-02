; Byteopoly - the C bridge to apps/os88cable.inc (SPEC.md 131.5.1). Lane: link.
;
; bp_link.c reaches the UART only through the bp_ck_* functions below: near
; cdecl (SPEC.md 73.3), arguments at [bp+4]..., AX the answer; each keeps
; BP, DS and DF and may change everything else. os88cable.inc does the port
; search, the lease, the framing and the CRC; this file provides what it
; asks of an includer and a small ring the C reads frames out of.
;
; Cuban Dominoes (SPEC.md 153.4) includes this same file.
;
; PORT 3 IS A WIREGAMES ROOM (SPEC.md 155.8): the same bodies and CRCs, each
; one UDP datagram to the peer the lobby's ticket named, by os88match.inc.
; Only bp_ck_match can make it exist. The two carriers are never up together:
; [mt_blk+MT_ON] is 0 whenever the cable may be used, and bp_ck_open will
; not lease a port until the room's is let go. That is what lets the
; room's ud_blk lie in the lease's rings. mt_blk may not lie there.
;
; THE REGION RULE (SPEC.md 131.5.1). os88cable.inc pins our region before a
; lease and re-declares it movable with OS88_REGION_MOVABLE's own `ret` when
; the lease is let go or refused. A C package with an overlay must name
; cc_regreloc (= cc_ovbind, SPEC.md 73.14) instead, or the overlay's back
; vectors keep naming the old base after the next compaction: bpk_fixreg
; puts the declaration right after every call that can have closed it.

LK_NTYPES   equ 24                  ; bp_link.c's BPF_N
lk_lens     equ _bpl_lens           ; bp_link.c's table: ONE copy of the lengths
%define LK_CRCBITS                  ; (no 512-byte table: SPEC.md 155.9)
%include "os88cable.inc"
%include "../drivers/net/netpkg.inc" ; (found from -I apps/, which every
                                    ; assembly of these two packages passes)
%define MT_REOPEN                   ; back to the room after a cable match
ud_blk      equ lk_sbuf
mt_take     equ lk_frame            ; the type, its exact length, the CRC
%include "os88match.inc"
%if UD_SIZE > SER_BUFFER_SIZE
  %error "ud_blk does not fit the lease's rings"
%endif

BPK_SLOTS   equ 4                   ; frames the ring holds (a refill brings 4 at most)
BPK_SLOT    equ 30                  ; a slot: the length, then a body (29 at most)
BPK_POLL    equ 32                  ; bytes a refill reads: at most 4 frames
BPK_ROOM    equ 3                   ; the port that is a WireGames room
BPK_YIELDS  equ 8                   ; a busy card waited for: slices given up

section .bss
lk_blk:     resb LK_SIZE
lk_sbuf:    resb SER_BUFFER_SIZE    ; the lease's rings, in our own region
mt_blk:     resb MT_SIZE            ; (MT_N: 0 not asked, 2 a room, 0FFh none)
bpk_ring:   resb BPK_SLOTS * BPK_SLOT
bpk_head:   resb 1                  ; the next slot to read
bpk_n:      resb 1                  ; slots full
bpk_was:    resb 1                  ; LK_OPEN before a call
bpk_held:   resb 1                  ; 1: the last bp_ck_open could not let the room go
bpk_drop:   resw 1                  ; frames the full ring dropped
section .text

; lk_take - os88cable.inc's hand-over: AL = the type, SI = a valid body (its
; length is the type's, its CRC checked). The body without its CRC goes into
; the next free slot; a full ring drops it and counts.
lk_take:
    mov bl, al
    xor bh, bh
    mov cl, [lk_lens+bx]
    sub cl, 2                       ; (lk_frame refuses a length below 3)
    cmp byte [bpk_n], BPK_SLOTS
    jb .room
    inc word [bpk_drop]
    ret
.room:
    mov al, [bpk_head]
    add al, [bpk_n]
    cmp al, BPK_SLOTS
    jb .s
    sub al, BPK_SLOTS
.s:
    mov ah, BPK_SLOT
    mul ah
    mov di, ax
    add di, bpk_ring
    push es
    push ds
    pop es
    mov al, cl
    stosb
    xor ch, ch
    cld
    rep movsb
    pop es
    inc byte [bpk_n]
    ret

; bpk_fixreg - after a call that can have let the lease go: the region
; movable again under OUR relocation proc. Keeps every register
bpk_fixreg:
    cmp byte [lk_blk+LK_OPEN], 0
    jne .out
    cmp byte [bpk_was], 0
    jne .fix
    cmp byte [lk_blk+LK_PORT], 0    ; (zeroed before the call: a lease was
    je .out                         ; tried and refused)
.fix:
    push ax
    push bx
    push dx
    mov dx, ds                      ; (the data segment names the region on
    mov ax, cc_regreloc             ; every kernel, kern_mega's too)
    call OSAPI_MEM_MOVABLE
    pop dx
    pop bx
    pop ax
    mov byte [bpk_was], 0
.out:
    ret

; bpk_pre - before a call that can open or close: what bpk_fixreg compares
bpk_pre:
    mov al, [lk_blk+LK_OPEN]
    mov [bpk_was], al
    or al, al
    jnz .o
    mov [lk_blk+LK_PORT], al
.o:
    ret

; bpk_shut - the room's port let go, if it is ours: CF = 1 it could not be,
; another task has stayed inside the driver. Keeps all but AX
bpk_shut:
    push cx
    mov cx, BPK_YIELDS
.again:
    call mt_close                   ; (CF = 0 with no room)
    jnc .out
    call OSAPI_TASK_YIELD           ; (that task's turn to come out)
    loop .again
    stc
.out:
    pop cx
    ret

; int bp_ck_match(void) - 0 an ordinary launch, else the seat + 1 in a
; WireGames room: 1 goes first, 2 second. THE FIRST CALL IS os88_main's: it
; reads and clears the ticket, which is the entry proc's alone. Later calls
; repeat its answer. A ticket for more than two players is none
_bp_ck_match:
    cmp byte [mt_blk+MT_N], 0
    jne .asked
    push si
    push di
    call mt_arg
    pop di
    pop si
    jc .none
    cmp byte [mt_blk+MT_N], 2
    je .asked
.none:
    mov byte [mt_blk+MT_ON], 0
    mov byte [mt_blk+MT_N], 0xFF
.asked:
    xor ax, ax
    cmp byte [mt_blk+MT_N], 2
    jne .out
    mov al, [mt_blk+MT_SEAT]
    inc ax
.out:
    ret

; int bp_ck_open(int port) - 0 Automatic, 1 COM1, 2 COM2 (the user named it),
; 3 the room (without a ticket: a port this machine has not got). 3 only asks:
; bp_ck_tick opens it. 0-2 leave the room first, and with the card busy too
; long they answer BP_EIO and the room is as it was
_bp_ck_open:
    push bp
    mov bp, sp
    push si
    push di
    call bpk_pre
    xor ax, ax
    mov [bpk_n], al
    mov [bpk_held], al
    mov ax, [bp+4]
    cmp al, BPK_ROOM
    jne .cable
    cmp byte [mt_blk+MT_N], 2
    jne .cable
    call lk_disconnect
    call mt_open
    xor ax, ax
    jmp .out
.cable:
    push ax
    call bpk_shut
    pop ax
    jc .held
    mov byte [mt_blk+MT_ON], 0      ; (from here the rings are the lease's)
    or ax, ax
    jnz .named
    call lk_disconnect
    call lk_auto
    xor ax, ax
    jmp .out
.named:
    call lk_connect
    mov ax, 0
    jnc .out
    jmp .refused
.held:
    inc byte [bpk_held]
.refused:
    mov ax, 15                      ; BP_EIO: bp_ck_msg says why
.out:
    call bpk_fixreg
    pop di
    pop si
    pop bp
    ret

; void bp_ck_idle(void) - the window's tick with no session on: a room's port
; that bp_ck_close or bp_ck_open had to leave held, asked for once more. The
; lobby is waiting for it. Nothing for the cable
_bp_ck_idle equ mt_close

; void bp_ck_close(void) - the cable's port or the room's. The room's is
; still held if the card stayed busy: then bp_ck_idle
_bp_ck_close:
    push bp
    mov bp, sp
    call bpk_pre
    call lk_disconnect
    call bpk_shut
    mov byte [bpk_n], 0
    call bpk_fixreg
    pop bp
    ret

; void bp_ck_tick(void) - the window's tick, never in a bracket: the room's
; port asked for, or the search moves on and what waits goes out, and the
; framer's counters reach bp_diag (crc: frames dropped; overrun: line errors
; and overflows, and frames the ring had no room for)
_bp_ck_tick:
    push bp
    mov bp, sp
    push si
    push di
    call bpk_pre
    call mt_tick                    ; (nothing unless the room is wanted)
    call lk_tick                    ; (nothing in a room: LK_MODE is 0)
    cmp byte [lk_blk+LK_OPEN], 0
    je .shut
    call lk_flush
.shut:
    call bpk_fixreg
    mov ax, [lk_blk+LK_STBAD]
    mov [_bp_diag+0], ax
    mov ax, [lk_blk+LK_STERR]
    add ax, [bpk_drop]
    mov [_bp_diag+6], ax
    pop di
    pop si
    pop bp
    ret

; int bp_ck_heard(void) - a Byteopoly peer answered: the search stops here
_bp_ck_heard:
    mov byte [lk_blk+LK_HEARD], 1
    mov ax, 1
    ret

; int bp_ck_send(const BPByte *body, unsigned n) - BP_OK, or BP_EPENDING
; when the staging has no room, or the room's port is not up, its peer has
; not answered ARP yet or the card is busy (send it again later)
_bp_ck_send:
    push bp
    mov bp, sp
    push si
    push di
    mov si, [bp+4]
    mov cx, [bp+6]
    cld
    cmp byte [mt_blk+MT_ON], 0
    jne .room
    call lk_send
.sent:
    mov ax, 0
    jnc .ok
    mov ax, 12                      ; BP_EPENDING
.ok:
    pop di
    pop si
    pop bp
    ret
.room:                              ; sealed in the framer's staging, which a
    mov di, lk_blk+LK_TXB           ; room does not use: lk_seal writes two
    push di                         ; bytes past the body, and the C's buffer
    push cx                         ; ends one past its longest
    push es
    push ds
    pop es
    rep movsb
    pop es
    pop cx
    pop si
    call lk_seal
    call mt_send
    jmp .sent

; int bp_ck_recv(BPByte *body) - the next valid body (no CRC) and its
; length, 0 none. An empty ring is refilled first: one lk_poll of at most
; BPK_POLL bytes, which is at most four frames, or one mt_poll of at most
; BPK_SLOTS datagrams, so one refill cannot overflow it
_bp_ck_recv:
    push bp
    mov bp, sp
    push si
    push di
    cmp byte [bpk_n], 0
    jne .have
    mov cx, BPK_POLL
    call lk_poll                    ; (each returns at once when its carrier
    mov cx, BPK_SLOTS               ; is not the one that is up)
    call mt_poll
    xor ax, ax
    cmp byte [bpk_n], 0
    je .out
.have:
    mov al, [bpk_head]
    mov ah, BPK_SLOT
    mul ah
    mov si, ax
    add si, bpk_ring
    mov di, [bp+4]
    lodsb
    xor ah, ah
    mov cx, ax
    push ax
    push es
    push ds
    pop es
    cld
    rep movsb
    pop es
    pop ax
    dec byte [bpk_n]
    mov bl, [bpk_head]
    inc bl
    cmp bl, BPK_SLOTS
    jb .h
    xor bl, bl
.h:
    mov [bpk_head], bl
.out:
    pop di
    pop si
    pop bp
    ret

; int bp_ck_port(void) - the port held, 0 none. 3 in a room, its port up or
; not: it is what bp_ck_open takes to ask again
_bp_ck_port:
    mov ax, BPK_ROOM
    cmp byte [mt_blk+MT_ON], 0
    jne .n
    xor ax, ax
    cmp byte [lk_blk+LK_OPEN], 0
    je .n
    mov al, [lk_blk+LK_PORT]
.n:
    ret

; const char *bp_ck_msg(void) - the framer's own status line, or the room's
_bp_ck_msg:
    mov bl, [mt_blk+MT_ON]
    xor bh, bh
    shl bx, 1
    jnz .room
    mov ax, [lk_blk+LK_MSG]
    or ax, ax
    jnz .m
    mov ax, lk_m_off
.m:
    ret
.room:
    mov ax, [bpk_msgs+bx-2]
    cmp byte [bpk_held], 0
    je .m
    mov ax, bpk_m_held
    ret
bpk_msgs:   dw bpk_m_wait, bpk_m_call, bpk_m_down   ; MT_ON 1, 2, 3
bpk_m_wait: db 'Room match: waiting for the network', 0
bpk_m_call: db 'Room match: calling the other PC', 0
bpk_m_down: db 'Room match: no network', 0
bpk_m_held: db 'The network is busy. Try again.', 0

; BPWord bp_ck_rand(void) - identities only, never the game's dice
_bp_ck_rand:
    call OSAPI_RAND
    ret
