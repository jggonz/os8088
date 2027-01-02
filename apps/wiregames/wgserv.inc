; =============================================================================
; os8088 - apps/wiregames/wgserv.inc
;
; THE SERVER HALF (SPEC.md 155.4): the rooms, for the local player's own room
; or for everybody's. tools/wgproto.py's Server is the same machine and decides
; what 155.4 leaves open; tests/wgengine.py compares the two.
;
; **A STUB (docs/plans/WIREGAMES-PLAN.md W1.3).** The entries, their registers
; and the fields under "read by others" are FROZEN by SPEC.md 155.12; W2.1
; writes the rest and owns this file alone. Until then a server has no rooms
; and answers nobody.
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
    ; W2.1's own, from here:
    WGV sv_bad, 2               ; datagrams dropped

; sv_init - once, when the port first comes up. AX = a random word: the sid (0
; reads as 1)
sv_init:
    or ax, ax
    jnz .set
    inc ax
.set:
    mov [sv_sid], ax
    ret

; sv_take - a datagram for this half: of 4 bytes or more, B7h first, a type
; under 16. Nothing else of it has been checked
; in:  SI = it, CX = its length, BX = its source's six bytes, DX = the tick,
;      AX = a random word (a rid, or a tag), DI = 1 off the card, 0 from the
;      local player. SI and BX are the caller's buffers: good for the call
sv_take:
    inc word [sv_bad]
    ret

; sv_tick - once a tick, after the datagrams: the timers, the beacon, what is
; owed (at most two answers). DX = the tick. Nothing while it is off (155.4)
sv_tick:
    ret

; sv_others - how many rooms are live besides one. AL = the slot not counted,
; FFh none of them. out: AX = the count. (Start asks first when it is not 0)
sv_others:
    xor ax, ax
    ret

; sv_stopround - NO 14 to every member of every room but the one in slot AL
; (FFh none), sent now and not owed. The core calls it on three ticks running,
; and then sv_stop
sv_stopround:
    ret

; sv_stop - every room but the one in slot AL (FFh none) is gone, and whatever
; was owed to strangers
sv_stop:
    ret

; sv_resume - the port is ours again after a match on this machine: every
; member was heard now, and the minutes count from here. DX = the tick
sv_resume:
    ret
