; =============================================================================
; os8088 - apps/wiregames/wgclient.inc
;
; THE CLIENT HALF (SPEC.md 155.5): the rooms heard, the one seat this player
; has, and what is said to its server. tools/wgproto.py's Client is the same
; machine and decides what 155.5 leaves open; tests/wgengine.py compares them.
;
; **A STUB (docs/plans/WIREGAMES-PLAN.md W1.3).** The entries, their registers
; and the fields under "read by others" are FROZEN by SPEC.md 155.12; W2.2
; writes the rest and owns this file and wgui.inc. Until then the list stays
; empty and nothing is sent.
;
; **IT CALLS NOTHING OF THE OS**, as the server half does not. What it may
; call is wgwire.inc's pr_* and ONE hook of the core's:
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
    WGV cl_starting, 1          ; 1: a START is out and not answered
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
    WGV cl_bad, 2               ; datagrams dropped

; cl_init - once, when the port first comes up. DX = the tick
cl_init:
    ret

; cl_take - a datagram for this half: every one that is not the server's. It
; may be a game's frame (155.5: the peer's own frame is a RUN) or anything
; in: as sv_take. Nothing has been checked, the source least
cl_take:
    inc word [cl_bad]
    ret

; cl_tick - once a tick, after the datagrams and the server's. DX = the tick
cl_tick:
    ret

; cl_make - Create: the room put where 155.1 says, this machine included
; in:  AL = the game, AH = the seats, SI = the room's name (12, padded), BX
;      and CX = the key's first and last words, random, DX = the tick
; The nick is wg_nick, here and in cl_join: copy it, a repeat sends the same
cl_make:
    ret

; cl_join - Join. AL = the row's index in cl_rows (it is there and can be
; joined), BX, CX, DX as cl_make
cl_join:
    ret

; cl_setready - AL = 1 Ready, 0 not. DX = the tick. Nothing but in CLS_ROOM
cl_setready:
    ret

; cl_start - Start, and Reopen Room. DX = the tick. Nothing but in CLS_ROOM
cl_start:
    ret

; cl_leave - to BROWSE, from any state but AWAY. LEAVE goes on three ticks
cl_leave:
    ret

; cl_close - the window is closing: cl_leave, and the three LEAVEs now
cl_close:
    ret

; cl_refresh - Refresh: look about at the next tick
cl_refresh:
    ret

; cl_connect - SI = a server's six bytes (WG_PORT's), or 0 for the local
; network: cl_typed, cl_typedon, and a look about
cl_connect:
    mov byte [cl_typedon], 0
    or si, si
    jz .out
    mov di, cl_typed
    mov cx, 3
    rep movsw
    inc byte [cl_typedon]
.out:
    or byte [wg_dirty], WGD_STAT
    jmp cl_refresh

; cl_armed - the start file's answer, for the GOT. AL = 0 written, else R_*.
; DX = the tick. (The ticket may be a later start's by now: cl_armq says)
cl_armed:
    mov byte [cl_armq], 0
    ret

; cl_back - Back to the Room, the port up again. DX = the tick. AWAY to ROOM
cl_back:
    ret
