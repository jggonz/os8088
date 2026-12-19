; =============================================================================
; os8088 - apps/tracker/trkstream.inc
;
; TRACKER'S RING STREAM, the UI task's half (SPEC.md 45.2, 45.18): the ring's
; choice (trk_ring_set, trk_ring_pick, trk_ring_probe, trk_grant_walk), one
; half mixed and staged (trk_mix_stage, trk_stage) and the close with its drain
; of [trk_mixing] (trk_stream_close). Moved out of tracker.asm verbatim; see
; trkring.inc for who includes it and what they supply. trk_restart and
; trk_play stay Tracker's, behind TRK_STREAM_ONLY.
; =============================================================================

; -----------------------------------------------------------------------------
; trk_ring_set - commit a ring size and everything derived from it
; in:  CX = ring bytes (TRK_RING or TRK_RING_SM)
; out: nothing; [trk_ring]/[trk_rmask]/[trk_preroll] set
; clobbers: nothing (flags)
;
; The ONE writer of the three, because they are one fact. The pre-roll is
; derived rather than tabled - every half the ring has bar the one the feed
; ceiling keeps free - and then capped at TRK_PREROLL, which is what stops a
; bigger ring buying a longer pre-roll nobody asked for. The cap is why the
; full ring's answer is 6 and not 7.
; -----------------------------------------------------------------------------
trk_ring_set:
    push ax
    push cx
    mov [trk_ring], cx
    mov ax, cx
    dec ax
    mov [trk_rmask], ax             ; ring - 1: a power of two, so this is the
    mov ax, cx                      ; wrap mask
    mov cl, 11                      ; halves = ring / TRK_HALF (2048)
    shr ax, cl
    dec ax                          ; ...bar the one the ceiling keeps free
    cmp ax, TRK_PREROLL
    jbe .cap
    mov ax, TRK_PREROLL
.cap:
    mov [trk_preroll], ax
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; trk_ring_pick - choose the ring from the free RAM and the rate, NEVER refuse
; in:  nothing (asks OSAPI_MEM_AVAIL and trk_rate_pick itself)
; out: nothing; the ring committed
; clobbers: nothing (flags)
;
; SPEC.md 45.18's policy in two compares: at or below TRK_ROOMYKB of free RAM
; take the small ring and the pre-roll hitch with it - a question about
; POLITENESS rather than fit, 16KB out of a 20KB run being most of a small
; machine's heap - and at or below TRK_RING_HZ take it too, because a stream
; that slow never fills the full one (SPEC.md 45.18.2). Called at load (the
; probe) and again at every Play, since R moves the rate in between.
;
; **It cannot refuse, and that is deliberate.** OSAPI_MEM_AVAIL walks the
; claim map with mem_run, which counts a PURGEABLE claim (SPEC.md 50.4's
; 0xFExx tags - the directory read-ahead window is 63KB of one) as blocking,
; while an actual mem_claim will purge to satisfy a request. So the number
; here can be far smaller than what a claim would really get: measured on a
; 256KB machine it answered 21.5KB while the old code went on to fund an 18KB
; module AND a 16KB ring out of the same heap. Estimating downward from it
; and refusing turned a module that played perfectly into "Too big for free
; memory" - so this only ever biases the CHOICE, and trk_ring_probe does the
; refusing by asking.
; -----------------------------------------------------------------------------
trk_ring_pick:
    push ax
    push bx
    push cx
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = largest run (BX = total), paragraphs
    mov cx, TRK_RING_SM
    cmp ax, TRK_ROOMYKB * 64
    jbe .set
    call trk_rate_pick              ; AX = the rate the next Play opens at:
    cmp ax, TRK_RING_HZ             ; a slow stream never fills the full ring
    jbe .set                        ; (SPEC.md 45.18.2)
    mov cx, TRK_RING
.set:
    call trk_ring_set
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; trk_ring_probe - reserve the ring BEFORE the floppy turns
; in:  the module claim already taken (so the heap is as Play will find it)
; out: CF = 0 a ring of [trk_ring] can be had; CF = 1 nothing can, and the
;      caller must free the module and refuse the load
; clobbers: nothing (flags via CF)
;
; The original defect this whole section exists for: the module was claimed
; and read - seconds of floppy on the target machine - and Play then said
; "Out of memory" over a title that was already on screen. The expensive half
; succeeded and the cheap half failed.
;
; So the ring is asked for HERE, between the module's claim and its READ, and
; given straight back. Asking is the only honest test (SPEC.md 50.3's rule
; for mem_claim_dma, for the same reason): a purgeable claim makes every
; estimate pessimistic, and only the allocator knows what it would do. The
; grant is not KEPT because a stopped Tracker deliberately holds no pool
; (SPEC.md 34.6) - and it need not be, since trk_stream_open walks the tiers
; again and the heap is free to move in between either way.
; -----------------------------------------------------------------------------
trk_ring_probe:
    push ax
    push cx
    push si
    cmp byte [trk_ghave], 0         ; A GRANT WE STILL HOLD IS A RING: the one
    jne .none                       ; trk_stream_close could not give back (its
                                    ; free refused, so the latch stayed) and
                                    ; which trk_play reuses. Asking for a SECOND
                                    ; is refused by the driver, and that refusal
                                    ; read as "Too big for free memory" on the
                                    ; first playlist advance after a song ENDED
                                    ; (SPEC.md 45.22.1)
    call OSAPI_SND_CAPS             ; AX = merged caps word
    test ax, SND_CAP_PCM_BG
    jz .none                        ; NO BACKGROUND PCM SINK: this machine is
                                    ; a viewer (trk_play's own gate), so there
                                    ; is no ring to reserve and a load must
                                    ; never be refused for the want of one -
                                    ; without this the whole no-Sound-Blaster
                                    ; case stops loading modules at all
    call trk_grant_walk             ; the policy choice, from what is free now
    jc .no                          ; even the small ring is unfundable
    mov ax, (1 << 8) | 7
                                    ; sub-op 1 = free: we only wanted to know
    call OSAPI_SND_STREAM
.none:
    TRK_CLC_OR_STC .no
    pop si
    pop cx
    pop ax
    ret

%ifndef TRK_STREAM_ONLY             ; TRACKER'S OWN (its face's clocks,
                                    ; tw_ and tui_): a second includer
                                    ; defines TRK_STREAM_ONLY and leaves it
; -----------------------------------------------------------------------------
; trk_restart - a stream at AX Hz starts, the card's (trk_play) or the
;               speaker's (tsp_start): the replayer from [trk_pmode], and
;               every counter the face and the stamps run off back to 0.
;               Clobbers AX and DX
; -----------------------------------------------------------------------------
trk_restart:
    call tw_elscale                 ; a resume at another rate keeps its
    mov [mp_mixrate], ax            ; clock, in the new rate's bytes
    mov al, [trk_pmode]
    call tw_newstream               ; the face's clock: restarted with a song,
    call mp_start                   ; kept across a resume (AL survives it)
    xor ax, ax
    mov [trk_total], ax
    mov [trk_consumed], ax          ; the stream's byte counters both restart
    mov [mp_stampbase], ax          ; here, so the stamp history does too -
    call mp_stclear                 ; seeded with row 0, which mp_start has
                                    ; already read but nothing has mixed yet
                                    ; (it keeps AX)
    mov [tui_play], ax
    mov [trk_mixed], ax             ; a restart drops a half in progress
    mov ax, [mp_mixrate]            ; bytes per system tick: rate / 18.2065,
    mov dx, 3600                    ; and 3600/65536 is that to 0.011% - so
    mul dx                          ; the product's HIGH word is the answer
    mov [tui_bpt], dx               ; and no division is needed at all
    ret

%endif
; -----------------------------------------------------------------------------
; trk_grant_walk - pick a ring (trk_ring_pick) and ask the driver's pool for
;                  it, dropping to the small ring once on a refusal
; out: CF = 0 granted: SI = the grant's SND_SEG offset, and trk_ring_set has
;      been told what we ACTUALLY got, so the mask and pre-roll follow it and
;      not the pick; CF = 1 even the small ring is unfundable. Clobbers AX, CX
;
; The pick was made from what was free when asked, and the heap is free to
; move between a load and a Play - another app, a Disk window - so a refusal
; drops a tier and asks again rather than making the user close things and
; re-load. One retry: below the small ring there is nothing left to try.
; -----------------------------------------------------------------------------
trk_grant_walk:
    call trk_ring_pick
    mov cx, [trk_ring]
.try:
    mov ax, 7                       ; AL = verb 7, AH = sub-op 0 = alloc
    call OSAPI_SND_STREAM           ; out AX = 0 ok, SI = grant offset
    or ax, ax
    jz .got
    cmp cx, TRK_RING_SM
    jbe .no
    mov cx, TRK_RING_SM
    jmp short .try
.got:
    call trk_ring_set
    TRK_CLC_OR_STC .no
    ret

%ifndef TRK_STREAM_ONLY             ; ...and Tracker's Play, which is its
                                    ; face's (Music Wire has its own)
; -----------------------------------------------------------------------------
; trk_play - start playback
; in:  AL = 0 play song from the top / 1 loop the current pattern
;      gfx lock held (key handler, menu, completion proc)
; Refusals are status-line messages, never aborts: no module, no PCM_BG sink
; (the no-SB machine keeps the viewer), no staging memory.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; trk_play_go - Enter, and Space out of a stop: RESUME (SPEC.md 45.17)
;
; trk_play_stop parks the replayer at the row the LISTENER heard, so a stop IS
; a pause and the only thing missing was a play that honoured it. The one case
; that must not resume is a song that RAN OUT: the parked position is then the
; end, and resuming there ends again on the spot. [trk_ended] is that latch -
; set by the worker at F00 or the watchdog, cleared by trk_play as it opens the
; next stream, so it says exactly "the last thing that stopped us was the end".
; -----------------------------------------------------------------------------
trk_play_go:
    mov al, 2
    cmp byte [trk_ended], 0
    je .go
    xor al, al
.go:
    jmp trk_play

trk_play:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [trk_pmode], al
    cmp byte [mp_loaded], 0
    je .noload
    call OSAPI_SND_CAPS             ; AX = merged caps word
    test ax, SND_CAP_PCM_BG
    jz .spk                         ; no card: the SPEAKER (SPEC.md 45.25)
    call trk_stream_close           ; restart = close + reopen; the close's
                                    ; drain parks the worker, which is what
                                    ; makes the mp_start reset and the two
                                    ; UI-task mp_gen pre-rolls below safe
                                    ; against a mid-mix feed pass
    cmp byte [trk_ghave], 0         ; the 16KB ring grant, taken per PLAY and
    jne .granted                    ; given back by trk_stream_close so the
                                    ; driver can release its staging pool
                                    ; while we are stopped (SPEC.md 34.6);
                                    ; teardown still force-frees it (34.3) if
                                    ; a close never ran
    call trk_grant_walk             ; picked AGAIN: the rate may have moved
    jc .nogrant                     ; since the load (R), and the ring is
                                    ; sized by it (SPEC.md 45.18.2)
    mov [trk_grant], si
    mov byte [trk_ghave], 1
.granted:
    call trk_rate_pick              ; AX = the rate this mode asks for
    call trk_restart
%ifdef TRKLOG
    call tlog_stream                ; a new stream: the log's clocks restart
%endif
    mov byte [tui_noppos], 0        ; ...and tui_playpos asks the card again
                                    ; (SPEC.md 45.15.1, 34.5.1)
    mov si, trk_s_buffer            ; ...and SAY SO, because the loop below is
    call tui_msg                    ; the longest thing this app ever does with
    call trk_say                    ; the gfx lock held (SPEC.md 45.17.2)
    mov cx, [trk_preroll]           ; stage the cushion before the open, so
.pre:                               ; the stream starts [trk_preroll] halves
    call trk_mix_stage              ; ahead of the DSP instead of two
    loop .pre                       ; (trk_mix_stage keeps CX)
.preok:
    mov ax, SND_OPENF_RING << 8     ; verb 0: open-out, ring mode - the flag
                                    ; rides AH (verb 0 carries no handle,
                                    ; SPEC.md 20.3; DX stays the plain rate)
    mov si, [trk_grant]
    mov cx, [trk_total]             ; initial valid total = the pre-roll
    mov dx, [mp_mixrate]            ; the mode's rate, set above
    call OSAPI_SND_STREAM           ; out AL = 0 with AH = handle, else err
    or al, al
    jnz .ofail
    mov [trk_hand], ah
    mov byte [trk_ended], 0         ; re-arm BEFORE publishing: the worker
    mov byte [trk_pause], 0
    mov byte [trk_sopen], 1         ; keys every pass on trk_sopen, and a
                                    ; pass must never see the new stream
                                    ; through the old session's flags
    call trk_transport              ; the one success path; every exit below
    jmp short .out                  ; is a refusal with its own message
.spk:
    call tsp_play
    jmp short .out
.noload:
    mov si, trk_s_noload
    jmp short .say
.nogrant:
    mov si, trk_s_nomem
    jmp short .say
.ofail:
    push ax                         ; mp_stop ZEROES AX, and the test below is
    call mp_stop                    ; the driver's answer: every refusal read
    pop ax                          ; 'Sound open failed', err 2 included
    mov si, trk_s_norate
    cmp ax, 2                       ; err 2 = rate refused: a 33/44 kHz pick
    je .say                         ; on a pre-3.x DSP (SPEC.md 45.10) - the
    mov si, trk_s_nomem             ; menu greys those now, so this is a belt
    cmp ax, 8                       ; err 8 = no page-safe 8KB for the
    je .say                         ; double buffer, claimed per stream now
    mov si, trk_s_snderr            ; (SPEC.md 34.5.2): a memory answer
.say:
    call tui_msg
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%endif
; -----------------------------------------------------------------------------
; trk_mix_stage - mix one 2048-byte half and stage it at the ring position
;                 [trk_total] names, then advance [trk_total]. Used by the
;                 UI pre-roll above and by the worker's feed loop: 16384 is
;                 a multiple of 2048, so a half NEVER crosses the ring seam
;                 and the copy needs no split (SPEC.md 34.5 ring rule).
; keeps CX (trk_play's pre-roll counts in it) and clobbers the rest
; -----------------------------------------------------------------------------
trk_mix_stage:
    push cx
    mov ax, [trk_total]             ; where mp_outbuf[0] lands in the stream:
    mov [mp_stampbase], ax          ; the replayer stamps each row against it
    mov cx, TRK_HALF                ; (SPEC.md 45.15)
    mov word [trk_mixed], 0         ; a whole half: no piece is in progress
    call mp_gen                     ; renders into mp_outbuf, advances the
                                    ; replayer; clobbers freely (mp_* rule)
    call trk_stage
    pop cx
    ret

; trk_stage - stage mp_outbuf, a WHOLE half, at the ring position [trk_total]
; names and advance [trk_total]; [trk_mixed] back to 0. Preserves all.
trk_stage:
    push ax
    push cx
    push si
    push di
    mov word [trk_mixed], 0
    mov di, [trk_total]
    and di, [trk_rmask]
    add di, [trk_grant]             ; physical grant offset of stream byte n
    mov si, mp_outbuf
    mov cx, TRK_HALF
    mov al, 6                       ; verb 6: stage (kernel copies from our
    call OSAPI_SND_STREAM           ; segment; worker-safe since the amendment)
    add word [trk_total], TRK_HALF  ; free-running 16-bit, mod 65536
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; trk_stream_close / trk_play_stop
; UI context only (verb 2). The close box needs neither: teardown force-frees
; the stream, the pool grant and the heap claim (SPEC.md 34.3/50.2).
; -----------------------------------------------------------------------------
trk_stream_close:
    push ax
    cmp byte [trk_sopen], 0
    je .drain
    mov al, 2                       ; verb 2: close (fine on an ended stream -
    mov ah, [trk_hand]              ; stale is an answer, not an error)
    call OSAPI_SND_STREAM
    mov byte [trk_sopen], 0
.drain:
    cmp byte [trk_mixing], 0        ; park the worker (SPEC.md 45.2): a feed
    jne .drain                      ; pass already past its trk_sopen guard
                                    ; runs to completion first. Deadlock-free
                                    ; (trk_feed never takes the gfx lock this
                                    ; task holds; pre-emption keeps the worker
                                    ; running) and bounded (.fill re-checks
                                    ; trk_sopen per half). After this line the
                                    ; worker cannot be inside mp_gen, so the
                                    ; caller may reset the replayer, pre-roll
                                    ; on the UI task, or free the module blob.

    ; ...and give the 16KB ring grant back, which is what lets the DRIVER
    ; release its 20KB staging pool (SPEC.md 34.6): the pool is a LATE heap
    ; claim - taken on the first grant, after this app already holds its
    ; module buffer - so a grant held across a whole session parks 20KB in
    ; the MIDDLE of the heap and splits it (SPEC.md 50.3's warning, and the
    ; refusal docs/FIELD-NOTES.md records). The grant used to be allocated
    ; once and left to teardown; stopped is exactly when nobody needs it.
    ;
    ; This is the sanctioned free point, not merely a convenient one. The
    ; SDK's one author rule is "never verb-7-free a grant your worker may be
    ; mid-stage into - only after your own handshake says it is parked", and
    ; the drain above IS that handshake; the stream is closed first, so the
    ; driver's own live-stream-overlap refusal cannot fire either.
    cmp byte [trk_ghave], 0
    je .nogr
    push si
    mov si, [trk_grant]             ; SI = the grant's offset (sbl_grant_find)
    mov ax, (1 << 8) | 7
                                    ; sub-op 1 = free
    call OSAPI_SND_STREAM
    pop si
    or ax, ax
    jnz .nogr                       ; refused: keep the latch, so the next
    mov byte [trk_ghave], 0         ; play reuses the grant we still hold
.nogr:
    pop ax
    ret


