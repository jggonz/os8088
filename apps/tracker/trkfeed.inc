; =============================================================================
; os8088 - apps/tracker/trkfeed.inc
;
; TRACKER'S RING STREAM, the worker's half (SPEC.md 45.2, 45.16.7): the lead
; test (trk_deep), the feed pass (trk_feed) and the wake it posts (trk_wake).
; Moved out of tracker.asm verbatim; see trkring.inc.
; =============================================================================

; -----------------------------------------------------------------------------
; trk_deep - CF = 1 when the ring has enough in it that a frame may go first
;            (SPEC.md 45.16.2). Preserves every register.
;
; The lead is total - consumed, both free-running, so the subtraction is exact
; across the wrap. [trk_consumed] is at most one wake old and only ever grows,
; so a stale read UNDER-states the lead by a tick's worth - 302 bytes against
; an 8,192-byte threshold - which errs towards feeding first.
;
; A stream that is not open has no ring to starve, so drawing first is free.
; -----------------------------------------------------------------------------
trk_deep:
    push ax
    cmp byte [trk_sopen], 0
    je .yes
    mov ax, [trk_total]
    sub ax, [trk_consumed]
    cmp ax, TRK_DEEP
    cmc                             ; CF = 1 when the lead is AT or above it
    pop ax                          ; (pop leaves the flags alone)
    ret
.yes:
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; trk_feed - keep the ring ahead of the DSP. Lock-free, worker context: verbs
;            3 (status), 6 (stage) and 1 (feed) are any-task under the
;            amended SPEC.md 20.3; verbs 0/2 are not, so an ENDED stream is
;            only flagged here and closed later on the UI task (trk_reap).
;
; [trk_mixing] brackets the WHOLE pass, set before the entry guards and
; cleared last (SPEC.md 45.2): trk_stream_close drains it, which is what
; makes the UI task's replayer resets, mp_gen pre-rolls and blob frees safe
; against a worker suspended anywhere in here - mp_gen is not reentrant.
; A pass that entered between a close and a reopen sees trk_sopen = 0 and
; falls straight out without touching mp_* state.
;
; F00 stops the replayer (mp_playing = 0) but may not close from here: the
; pass keeps polling until consumed catches [trk_total] - the stop row's
; tail has then been heard - and latches trk_ended for trk_reap, so the
; machine's single stream record is not held for the rest of the session.
;
; lead = total - consumed, both free-running 16-bit counters, so the
; subtraction is exact across wrap. Feeding keeps lead <= RING - HALF, which
; implies the kernel's own bound (new_total - fed <= RL) because fed >=
; consumed - and stops after TRK_MAXFEED halves so one wake never mixes
; unboundedly. The lead is recomputed against the consumed count polled at
; entry; consumed only grows, so the stale answer under-reports room - the
; conservative side.
; -----------------------------------------------------------------------------
trk_feed:
%ifdef TRKLOG
    call tlog_wstart                ; this pass's span starts here, and ENDS
%endif                              ; at .out - a pass that mixes TRK_MAXFEED
                                    ; halves is the thing DX exists to price
    mov byte [trk_mixing], 1        ; FIRST, before the guards: a pass past
                                    ; its guards must never be invisible to
                                    ; trk_stream_close's drain
    cmp byte [trk_sopen], 0
    je .out
    cmp byte [trk_ended], 0
    jne .out
    mov al, 3                       ; verb 3: status - AX = state, DX =
    mov ah, [trk_hand]              ; consumed (free-running in ring mode)
    call OSAPI_SND_STREAM
    mov [trk_consumed], dx          ; publish it for the display (SPEC.md
                                    ; 45.15): the worker already asks once a
                                    ; tick, so nothing else has to ask at all
    cmp ax, SND_ST_ENDED
    je .dead
    cmp ax, SND_ST_STALE
    je .dead
%ifdef TRKLOG
    call tlog_feed                  ; AX = stream state, DX = consumed - the
%endif                              ; whole per-tick record but the drawing
    cmp byte [mp_playing], 0        ; F00 stopped the mixer: wait for the
    jne .go                         ; ring to drain, then flag for the
                                    ; UI-side close - mp_stop already ran
                                    ; (the effect itself), so only the
                                    ; latch is left. But first the TAIL
                                    ; (SPEC.md 45.22.1): the half the pieces
    xor bx, bx                      ; had begun, and the driver's own block.
    cmp word [trk_mixed], 0         ; BX = something staged this pass
    je .pad
    push dx                         ; (mp_gen clobbers freely: mp_* rule)
    mov cx, TRK_HALF                ; finish the half in progress: mp_genc
    sub cx, [trk_mixed]             ; pads 80h now the replayer has stopped,
    call mp_genc                    ; and its room was checked when it began
    call trk_stage                  ; (consumed only grows)
    pop dx
    mov bx, 1
.pad:
    cmp word [mp_mixrate], 22222    ; above 22,222 Hz the driver's block is
    jbe .sfeed                      ; 4KB (SPEC.md 34.5), and a total at an
    test word [trk_total], TRK_HALF ; ODD 2KB never drains: the card stops
    jz .sfeed                       ; a block short of it. One more half of
    mov ax, [trk_total]             ; silence, when the ring has room - and
    sub ax, dx                      ; when it has not, the bit is still set
    mov cx, [trk_ring]              ; and the next pass asks again
    sub cx, TRK_HALF
    cmp ax, cx
    ja .sfeed
    push dx
    mov cx, TRK_HALF
    call mp_gen                     ; mp_playing = 0: pure silence
    call trk_stage
    pop dx
    mov bx, 1
.sfeed:
    or bx, bx
    jz .sdrn
    mov cx, [trk_total]             ; verb 1: feed what was staged
    mov al, 1
    mov ah, [trk_hand]
    push dx
    call OSAPI_SND_STREAM
    pop dx
    jmp .out                        ; the drain is the next pass's question
.sdrn:
    cmp dx, [trk_total]
    jne .out
    mov byte [trk_ended], 1
    call trk_wake                   ; ...and the UI task is TOLD (45.22.1)
    jmp .out
.go:
    mov byte [trk_halves], 0
    mov byte [trk_whole], 0         ; THE XT AT 11 kHz MIXES WHOLE HALVES
    cmp byte [mp_xt], 0             ; (SPEC.md 45.16.7.1). There a half is
    je .fill                        ; 186 ms of music and nearly as much 8088,
    cmp word [mp_mixrate], 11000    ; so the pieces' frame a tick is paid for
    jb .fill                        ; out of the cushion: a busy passage
    mov byte [trk_whole], 1         ; drains it and it never refills
.fill:
    cmp byte [trk_sopen], 0         ; a UI close mid-pass ends the burst
    je .out                         ; (bounds trk_stream_close's drain wait)
    cmp byte [mp_playing], 0        ; F00 mid-burst stops the mixer
    je .out
    cmp byte [trk_halves], TRK_MAXFEED
    jae .out
    mov ax, [trk_total]
    sub ax, dx                      ; AX = lead, 0..[trk_ring]
    mov bx, [trk_ring]              ; the feed ceiling is the ring less one
    sub bx, TRK_HALF                ; half, and the ring is chosen now
    cmp ax, bx                      ; (SPEC.md 45.18)
    ja .out                         ; no room for a whole half
    ; --- A HALF IN PIECES (SPEC.md 45.16.7) ---------------------------------
    ; The card takes whole halves and nothing said they had to be MIXED
    ; whole. One was, per pass, and at XT mode's rate a half is 372 ms of
    ; music and ~200 ms of 8088 - the worker drew nothing for that long, so
    ; the windowed meters ran at 55 ms, 55, 55, 275 (measured). Now a pass
    ; mixes TRK_PIECE at a time into mp_outbuf where the last piece stopped,
    ; and stages and feeds the half when it is whole - and PIECES GO UNTIL
    ; THE TICK EDGE rather than to a byte count: a count that overran the
    ; tick made the worker sleep through the next one and draw every other
    ; (measured, 110 ms median), where stopping at the edge spends exactly
    ; the time the frame left. A ring that has run LOW (under TRK_LOW)
    ; finishes the half at once, so the cushion is never traded for a frame.
    mov cx, TRK_HALF
    sub cx, [trk_mixed]             ; CX = what the half still needs
    cmp byte [trk_whole], 0
    jne .piece                      ; the XT at 11 kHz: all of it, always
    cmp ax, TRK_LOW
    jb .piece                       ; low: all of it, now
    cmp cx, TRK_PIECE
    jbe .piece
    mov cx, TRK_PIECE
.piece:
    push dx
    push cx                         ; mp_gen clobbers freely (mp_* rule)
    cmp word [trk_mixed], 0
    jne .more
    mov ax, [trk_total]             ; the half's first piece: where
    mov [mp_stampbase], ax          ; mp_outbuf[0] lands (SPEC.md 45.15)
    call mp_gen
    jmp short .mixed
.more:
    call mp_genc
.mixed:
    pop cx
    add [trk_mixed], cx
    cmp word [trk_mixed], TRK_HALF
    jb .part
    call trk_stage                  ; whole: stage + total += 2048
    mov cx, [trk_total]             ; verb 1: feed - new total valid length
    mov al, 1
    mov ah, [trk_hand]
    call OSAPI_SND_STREAM
    pop dx
    or ax, ax
    jnz .out                        ; refused feed: try again next wake
    inc byte [trk_halves]
    jmp short .next
.part:
    pop dx
.next:
    cmp byte [trk_whole], 0         ; ...and it fills the ring before it
    jne .fill                       ; draws, which is what it always did
    mov ax, [trk_total]             ; low: go round and fill regardless
    sub ax, dx
    cmp ax, TRK_LOW
    jb .fill
    call OSAPI_GET_TICKS            ; deep: pieces while THIS tick lasts, and
    cmp ax, [trk_wtick]             ; the next one's frame goes first
    je .fill
    jmp .out
.dead:
    call mp_stop                    ; watchdog-ended streams never resume
    mov byte [trk_ended], 1         ; (SPEC.md 34.5); trk_reap or the next
    call trk_wake                   ; Play closes it on the UI task
.out:
%ifdef TRKLOG
    call tlog_wend                  ; ...and the span closes here
%endif
    mov byte [trk_mixing], 0        ; the drain gate reopens LAST
    ret

; trk_wake - post our window a wake, from the worker (OSAPI_WM_WAKE is
; worker-safe, and at most one is ever queued). preserves all
trk_wake:
    push bx
    mov bx, [trk_win]
    call OSAPI_WM_WAKE
    pop bx
    ret

