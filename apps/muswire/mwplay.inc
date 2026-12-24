; =============================================================================
; os8088 - apps/muswire/mwplay.inc - Music Wire's player (SPEC.md 147.11)
;
; A song plays IN the window, from ONE heap claim, through TRACKER'S OWN
; replayer and ring stream - included, never copied (muswire.asm includes
; apps/tracker/trkplay.inc, trkstream.inc and trkfeed.inc with
; TRK_STREAM_ONLY). This file is what Tracker's face does around them, for a
; window that has no pattern view and a network socket:
;
;   - the claim: sized from /get's Content-Length (or a library file's size),
;     an OSAPI_MEM_HUGE run of 64KB selectors in protected mode (kern_mega)
;     and a paragraph claim on a real-mode kernel - pinned while it fills,
;     movable once mp_load has parsed it (MP_REBASE in mw_reloc);
;   - the fetch's two halves: wr_afeed's PLAY arm (mwnet.inc) stores into the
;     claim from the worker, and the UI task claims at the first byte's pause
;     (WW_SIZE) and plays at the completion;
;   - Tracker's play sequence (trk_play's, minus its face): the grant, the
;     replayer reset, the pre-roll on the UI task, the ring opened;
;   - pause (the stream closed and the replayer parked where the LISTENER
;     is, off Tracker's stamps - SPEC.md 45.15), resume (mp_start mode 2),
;     the end (trk_ended, reaped on the wake) and the clock;
;   - THE WORKER: The Wire's wr_worker loop with Tracker's in front of it.
;
; THE AUDIO ALWAYS WINS: a pass feeds the ring first and gives the HTTP
; client a step only while no stream is open or the ring's lead is at least
; TRK_LOW - so a list fetched during a song waits while the ring is low, and
; TCP's window holds the server back meanwhile (SPEC.md 147.11).
;
; Every routine here but the worker's is the UI task's; the worker's are
; marked. mw_pgo and mw_ppause are Tracker's trk_play and trk_play_stop with
; the face taken out, and keep their order for the reasons tracker.asm gives.
; =============================================================================

PS_NONE     equ 0                   ; [mw_pst]: no song loaded
PS_STOP     equ 1                   ; loaded, and it played to its end
PS_PAUSE    equ 2                   ; loaded, parked where it was heard
PS_PLAY     equ 3                   ; the stream is open

MW_RATE     equ 11000               ; a 286 or better: Tracker's TRK_RATE
MW_MAXKB    equ MW_MAXGET >> 10     ; the proxy's ceiling, in KB (1,024)

; --- what Tracker's stream files ask of their includer (trkring.inc) ---------
trk_win     equ wr_win
trk_s_nomem equ mw_r_mem            ; mp_load's "no LDT entry free"

; --- trk_rate_pick - AX = the stream's rate (trk_ring_pick asks it) ----------
trk_rate_pick:
    mov ax, [mw_rate]
    ret

; --- trk_tobytes - AX = KB -> DX:AX = bytes (mp_load's; Tracker's six lines,
; whose own copy is in tracker.asm's load path and not in an include) -------
trk_tobytes:
    mov dx, ax
    mov cl, 10
    shl ax, cl
    mov cl, 6
    shr dx, cl
    ret

; =============================================================================
; mw_pinit - the first wake: the machine's tier and mode, the replayer's
; defaults. XT MODE (SPEC.md 45.9) on a tier-0 CPU: 5,500 Hz and Tracker's
; XT mixer; 11,000 Hz otherwise. mp_xt is set BEFORE any mp_load, which
; builds the volume table in the mode's format.
; =============================================================================
mw_pinit:
    call mp_init
    mov byte [mp_endstop], 1            ; a song plays ONCE (147.11)
    call OSAPI_CPU_INFO                 ; AL = tier, AH = CPU_F_*
    and ah, CPU_F_PM
    mov [mw_pm], ah
    mov word [mw_rate], MW_RATE
    cmp al, CPU_8086
    jne .r
    mov byte [mp_xt], 1
    mov word [mw_rate], TRK_RATE_XT
.r:
    ret

; =============================================================================
; mw_hire / mw_worker - THE WORKER (The Wire's wr_hire, with our loop).
; Retried from every paint (a full task table is TRANSIENT). wrhttp.inc's
; own wr_hire and wr_worker are not called: the client file is unchanged.
; =============================================================================
mw_hire:
    push ax
    push bx
    cmp byte [wr_hired], 1
    je .out
    mov ax, mw_worker
    mov bx, [wr_win]
    or bx, bx
    jz .out
    call OSAPI_TASK_SPAWN
    jc .out
    mov byte [wr_hired], 1
    ; THE REGION MOVES ONLY WITH THIS (SPEC.md 66.6.2): a restart is one pass
    ; of the loop - the park is OSAPI_TASK_ALIVE at its top, before the feed
    ; and the client step, the two things that read a claim
    OS88_WORKER_RESTARTABLE_NOKEEP mw_worker
.out:
    pop bx
    pop ax
    ret

mw_worker:
.loop:
    mov bx, [wr_win]
    call OSAPI_TASK_ALIVE               ; the death door: may never return
    cmp byte [mw_pkind], 0
    jne .midi
    call OSAPI_GET_TICKS                ; A TICK WENT BY during the last pass:
    cmp ax, [trk_wtick]                 ; the ring is owed its edge NOW
    jne .late                           ; (Tracker's trk_worker, SPEC.md
    mov ax, 1                           ; 45.16.7); otherwise one tick's sleep,
    call OSAPI_TASK_SLEEP               ; which is The Wire's whole loop
    call OSAPI_GET_TICKS
.late:
    mov [trk_wtick], ax
    call trk_feed                       ; THE AUDIO FIRST
    call mw_pclock
    cmp byte [trk_sopen], 0             ; ...and the network only while the
    je .net                             ; ring can spare the pass
    mov ax, [trk_total]
    sub ax, [trk_consumed]
    cmp ax, TRK_LOW
    jb .loop
.net:
    call wr_nstep
    jmp .loop
.midi:                                  ; A MIDI SONG (147.12): what is due,
    call mm_pass                        ; then the clock, and the network only
    pushf                               ; when the next event is not near
    call mw_pclock
    popf
    jc .near
    call wr_nstep
    cmp byte [mr_seqon], 0
    je .doze
    call mm_pass                        ; (that step may have run past one)
    jc .near
.doze:
    mov ax, 1
    call OSAPI_TASK_SLEEP
    jmp .loop
.near:
    call OSAPI_TASK_YIELD
    jmp .loop

; --- mw_pclock - THE WORKER: the heard bytes, and the LCD once a second ------
mw_pclock:
    cmp byte [mw_pkind], 0
    jne .midi
    cmp byte [trk_sopen], 0
    je .r
    call mw_count
.counted:
    mov ax, [wr_msg]
    cmp ax, [mw_msgl]                   ; a message gets line 2 for four
    je .aged                            ; seconds before the clock returns
    mov [mw_msgl], ax
    mov byte [mw_msgage], 0
.aged:
    mov ax, [mw_heard]
    mov dx, [mw_heard+2]
    call mw_secs
    cmp ax, [mw_shsec]
    je .r
    mov [mw_shsec], ax
    cmp word [wr_msg], 0
    je .show
    cmp byte [wr_state], WS_OPEN        ; (the client's own, while it runs)
    jb .age
    cmp byte [wr_state], WS_DONE
    jb .show
.age:
    inc byte [mw_msgage]
    cmp byte [mw_msgage], 4
    jb .show
    mov word [wr_msg], 0
    mov word [mw_msgl], 0
.show:
    jmp mw_pshow
.midi:                                  ; the sequencer's own clock, held at
    cmp byte [mr_seqon], 0              ; the song's length while its last
    je .r                               ; notes ring
    mov ax, [mr_nowlo]
    mov dx, [mr_nowhi]
    cmp byte [mr_tail], 0
    je .at
    mov ax, [mw_ptot]
    mov dx, [mw_ptot+2]
.at:
    mov [mw_heard], ax
    mov [mw_heard+2], dx
    jmp short .counted
.r:
    ret

; Account for a 16-bit ring counter, including wrap, on either output.
mw_count:
    mov ax, [trk_consumed]
    mov bx, ax
    sub ax, [mw_lastc]
    mov [mw_lastc], bx
    add [mw_heard], ax
    adc word [mw_heard+2], 0
    ret

; --- mw_pshow - THE WORKER: the LCD's second line and its bar, under the lock,
; only when the window can be seen (wr_nshow's shape, SPEC.md 20.6 rule 5) --
mw_pshow:
    push ax
    push bx
    push si
    call OSAPI_GFX_LOCK
    mov bx, [wr_win]
    call OSAPI_WM_OBSCURED
    jc .un
    call wr_geom
    jc .un
    mov byte [mw_l2], 1                 ; the title on line 1 has not moved
    call wr_dstat
    mov byte [mw_l2], 0
.un:
    call OSAPI_GFX_UNLOCK
    pop si
    pop bx
    pop ax
    ret

; --- mw_secs - DX:AX clock units -> AX whole seconds (clamped). DX spent ----
; ([mw_crate] a second: a module's samples, a MIDI song's PIT / 64)
mw_secs:
    cmp dx, [mw_crate]
    jae .max
    div word [mw_crate]
    ret
.max:
    mov ax, 0xFFFF
    ret

; --- mw_mmss - AX seconds as 'M:SS' to DS:DI --------------------------------
mw_mmss:
    push ax
    push bx
    push dx
    xor dx, dx
    mov bx, 60
    div bx                              ; AX = minutes, DX = seconds
    call wr_snum
    mov byte [di], ':'
    inc di
    mov ax, dx
    mov bl, 10
    div bl                              ; AL = tens, AH = units
    add ax, '00'
    mov [di], ax
    inc di
    inc di
    mov byte [di], 0
    pop dx
    pop bx
    pop ax
    ret

; =============================================================================
; THE CLAIM
; =============================================================================

; --- mw_bclaim - DX:AX bytes for a module. out: CF = 1 refused; else
; [mw_bseg] = the claim (pinned), [mw_bstep] = the step to its next 64KB.
; Clobbers AX, BX, CX, DX
mw_bclaim:
    cmp byte [mw_pm], 0
    je .real
    add ax, 1023                        ; --- protected mode: KB, one run of
    adc dx, 0                           ; 64KB selectors, never a bridge - a
    mov cl, 10                          ; sample's window is a SEG_SUB, whose
.kb:                                    ; reach stops at a cut (SPEC.md
    shr dx, 1                           ; 45.3.1.2, Tracker's arm)
    rcr ax, 1
    dec cl
    jnz .kb
    mov bx, HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE                 ; DX = the first selector, CX = 8
    jc .r
    mov [mw_bstep], cx
    jmp short .got
.real:
    add ax, 15                          ; --- real mode: paragraphs, which
    adc dx, 0                           ; must fit a word (no real-mode heap
    cmp dx, 16                          ; holds 1MB anyway)
    jae .no
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl dx, cl
    or ax, dx
    xor cx, cx
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P                    ; DX = the base
    jc .r
    mov word [mw_bstep], 0x1000
.got:
    mov [mw_bseg], dx
    clc
.r:
    ret
.no:
    stc
    ret

; --- mw_bfree - the module's claim back, and the replayer told so ----------
mw_bfree:
    push dx
    mov byte [mp_loaded], 0             ; no reader may trust it past here
    xor dx, dx
    xchg dx, [mw_bseg]
    mov [mw_bwin], dx                   ; (0: wr_afeed's "no claim yet")
    or dx, dx
    jz .r
    call OSAPI_MEM_FREE
.r:
    pop dx
    ret

; --- mw_pfree - THE PLAYER GOES: the stream closed and drained (Tracker's
; handshake: trk_stream_close spins out a feed pass in flight, so nothing is
; inside mp_gen when the claim goes), the replayer stopped, the claim freed.
; Every register kept
mw_pfree:
    push ax
    call mm_close                       ; (a MIDI song's output; or nothing)
    mov byte [mw_pkind], 0
    call trk_stream_close
    call mp_stop
    mov byte [mw_pst], PS_NONE
    call mw_bfree
    pop ax
    ret

; =============================================================================
; PLAY - the UI task, the lock held (a click, a key, a menu pick)
; =============================================================================

; --- mw_pisit - ZF = 1: the record at ES:SI is the song the player holds ----
mw_pisit:
    push ax
    push cx
    push si
    push di
    cmp byte [mw_pst], PS_NONE
    je .no
    mov al, [mw_lib]
    cmp al, [mw_plib]
    jne .out
    or al, al
    jnz .lib
    mov ax, [es:si+MR_ID]
    cmp ax, [mw_pid]
    jne .out
    mov ax, [es:si+MR_ID+2]
    cmp ax, [mw_pid+2]
    jmp short .out
.lib:
    add si, MR_FILE                     ; the library: by name
    mov di, mw_pname
    mov cx, 12
.c:
    mov al, [es:si]
    cmp al, [di]
    jne .out
    or al, al
    jz .out
    inc si
    inc di
    loop .c
    jmp short .out
.no:
    or sp, sp                           ; ZF = 0
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

; --- mw_play - Play: the selection, from the top -----------------------------
; The song the player holds starts again without a fetch; any other stops
; what plays and frees it FIRST (147.11 step 1), then is refused or fetched.
mw_play:
    call wr_sv
    mov ax, [mw_sel]
    cmp ax, [mw_n]
    jae .nosel
    call mw_lrec                        ; ES:SI = the record
    call mw_pisit
    jne .new
    xor al, al                          ; --- the one it holds: from the top
    call mw_pgo
    jmp mw_predraw
.new:
    cmp word [es:si+MR_KB], MW_MAXKB
    ja .big
    cmp byte [mw_lib], 0
    jne .lib
    mov di, mw_s_nonet
    cmp byte [mw_nodrv], 0
    jne .toast
    cmp byte [mw_dl], 1                 ; a Download... has the socket
    je .busy
    call mw_pdrop                       ; --- 1. what plays goes
    mov ax, [mw_sel]
    call mw_lrec
    call mw_pbank
    mov ax, [es:si+MR_ID]
    mov dx, [es:si+MR_ID+2]
    mov [mw_pid], ax
    mov [mw_pid+2], dx
    mov di, wr_fname                    ; --- 3. get?id=<N>
    call mw_dnum
    mov byte [di], 0
    mov byte [mw_dl], 2
    mov byte [mw_req], MQ_PLAY
    xor ax, ax
    mov [mw_bwin], ax
    mov [mw_boff], ax
    xor bx, bx
    xor cx, cx
    mov dx, WK_ARC
    call wr_start                       ; (wr_msg zeroed with the rest)
    mov word [mw_pbw], 0xFFFF
    jmp mw_predraw
.lib:
    cmp byte [mw_dl], 0                 ; --- the LIBRARY: the file, no fetch
    jne .busy
    call mw_pdrop
    mov ax, [mw_sel]
    call mw_lrec
    call mw_pbank
    mov ax, [es:si+MR_KB]
    jmp mw_pread
.big:
    mov si, mw_r_toobig
    mov word [wr_msg], mw_m_big
    call mw_toast
    jmp mw_predraw
.busy:
    jmp mw_busyt
.toast:
    mov si, di
    jmp mw_toast
.nosel:
    mov si, mw_r_nosel
    jmp mw_toast

; --- mw_pdrop - whatever plays or loads stops and goes (147.11 step 1) ------
mw_pdrop:
    cmp byte [mw_dl], 2
    jne .free
    call mw_halt                        ; a module on its way: the socket too
    mov byte [mw_dl], 0
.free:
    jmp mw_pfree

; --- mw_pbank - the record at ES:SI is the player's: its kind, title and file
mw_pbank:
    push cx
    push si
    push di
    mov al, [mw_lib]
    mov [mw_plib], al
    push si
    add si, MR_TITLE
    mov di, mw_ptitle
    mov cx, 31
    call mw_fput
    mov byte [di], 0
    pop si
    add si, MR_FILE
    mov di, mw_pname
    mov cx, 12
    call mw_fput
    mov byte [di], 0
    mov word [mw_pid], 0
    mov word [mw_pid+2], 0
    pop di
    pop si
    pop cx
    ret

; --- mw_pread - the library's [mw_pname], AX = its KB, into the player ------
mw_pread:
    call trk_tobytes                    ; DX:AX = the capacity
    mov [mw_rcap], ax
    mov [mw_rcap+2], dx
    call mw_bclaim
    jc .big
    call trk_ring_probe                 ; the ring must fit beside it
    jc .bigf
    call OSAPI_FILE_HERE                ; where we stand, put back after
    push dx
    push bx
    mov dx, [mw_libdir]
    mov bl, [mw_libvol]
    call OSAPI_FILE_GOTO_QM
    jc .home
    mov es, [mw_bseg]
    xor bx, bx
    mov cx, [mw_rcap]
    mov dx, [mw_rcap+2]
    mov si, mw_pname
    call OSAPI_FILE_READ                ; DX:AX = the bytes read
    push ds
    pop es
    jc .home
    mov [mp_bloblen_lo], ax
    mov [mp_bloblen_hi], dx
    pop bx
    pop dx
    call OSAPI_FILE_GOTO_QM
    call mw_pready
    jmp mw_predraw
.home:
    pop bx
    pop dx
    call OSAPI_FILE_GOTO_QM
    call mw_bfree
    mov di, mw_omsg                     ; 'Could not read NAME'
    mov si, mw_r_read
    call wr_sput
    mov si, mw_pname
    call wr_sput
    mov word [wr_msg], mw_omsg
    jmp mw_predraw
.bigf:
    call mw_bfree
.big:
    jmp mw_pbig

; --- mw_pbig - too big for memory: nothing kept, the LCD says what to do ----
mw_pbig:
    call mw_pbigm
    jmp short mw_predraw
mw_pbigm:
    mov word [wr_msg], mw_m_big
    mov si, mw_r_big
    jmp mw_toast

; --- mw_predraw - what a player change moves (a lock hold) ------------------
mw_predraw:
    call mw_arm
    jmp mw_dall

; =============================================================================
; THE FETCH'S UI HALF (mw_onwake, [mw_req] = MQ_PLAY)
; =============================================================================

; --- mw_psize - WW_SIZE: the first byte is banked and the length is known --
mw_psize:
    mov ax, [wr_clen]
    mov dx, [wr_clen+2]
    call mw_bclaim
    jc .big
    call trk_ring_probe                 ; (SPEC.md 45.18: asked, not guessed)
    jc .bigf
    mov ax, [mw_bseg]
    mov es, ax
    mov bl, [mw_b0]
    mov [es:0], bl
    push ds
    pop es
    mov word [mw_boff], 1
    mov [mw_bwin], ax
    mov byte [wr_state], WS_BODY        ; **AND ONLY NOW MAY THE WORKER RUN**
    ret
.bigf:
    call mw_bfree
.big:
    call mw_halt                        ; the socket closed: nothing left
    mov byte [mw_dl], 0
    jmp mw_pbigm                        ; (the wake redraws)

; --- mw_pdone - WW_DONE: every byte is in the claim -------------------------
mw_pdone:
    mov byte [mw_dl], 0
    mov ax, [wr_got]
    mov [mp_bloblen_lo], ax
    mov ax, [wr_got+2]
    mov [mp_bloblen_hi], ax
    ; A wake enters unlocked. The speaker bracket needs the same lock
    ; as a library Play, a restart or a resume from an input callback.
    call OSAPI_GFX_LOCK
    call mw_pready
    call OSAPI_GFX_UNLOCK
    ret

; --- mw_pready - [mw_bseg] holds the module: parse it, price it, play it ----
mw_pready:
    call mm_is
    jne .mod
    mov word [mp_blobseg], 0            ; (no module for mw_breloc to rebase)
    call mm_load                        ; CF = 1, AX = its sentence
    jnc .titled
    jmp short .bad
.mod:
    mov ax, [mw_bseg]
    mov [mp_blobseg], ax
    call mp_load                        ; CF = 1, AX = its sentence
    jc .bad
    cmp byte [mw_plib], 0               ; the library's title is the module's
    je .titled                          ; own, when it has one
    cmp byte [mp_title], ' '
    jbe .titled
    mov si, mp_title
    mov di, mw_ptitle
    call wr_sput
.titled:
    cmp byte [mw_pm], 0                 ; ONLY NOW is it movable (Tracker's
    jne .moved                          ; order, SPEC.md 66.2); a pool block
    mov dx, [mw_bseg]                   ; moves by its descriptors
    mov ax, mw_reloc
    call OSAPI_MEM_MOVABLE
.moved:
    cmp byte [mw_pkind], 0              ; (mm_load priced a MIDI song)
    jne .priced
    mov ax, [mw_rate]                   ; the length, once (mp_timeat prices
    mov [mp_mixrate], ax                ; at the mix rate)
    mov [mw_crate], ax
    mov al, [mp_songlen]
    call mp_timeat
    mov [mw_ptot], ax
    mov [mw_ptot+2], dx
.priced:
    mov byte [mw_pst], PS_STOP
    xor al, al
    jmp mw_pgo
.bad:
    mov [wr_msg], ax
    jmp mw_pfree

; --- mw_pfail - the fetch failed or was refused (WW_FAIL) -------------------
mw_pfail:
    cmp word [wr_msg], wr_nmsg          ; /get's 415 is the module (147.2)
    jne .f
    cmp word [wr_code], 415
    jne .f
    mov word [wr_msg], mw_r_not4
.f:
    mov byte [mw_dl], 0
    jmp mw_pfree

; =============================================================================
; THE TRANSPORT
; =============================================================================

; --- mw_pgo - AL = 0 from the top, 2 resume: Tracker's trk_play without its
; face. out: CF = 1 nothing plays and [wr_msg] says why
mw_pgo:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [mw_pmode], al
    cmp byte [mw_pkind], 0
    je .mod
    call mm_go
    jmp short .out
.mod:
    call trk_stream_close
    call OSAPI_SND_CAPS
    test ax, SND_CAP_PCM_BG
    jnz .card
    call mw_spkplay
    jmp .out
.card:
    cmp byte [trk_ghave], 0
    jne .granted
    call trk_grant_walk
    jc .nogrant
    mov [trk_grant], si
    mov byte [trk_ghave], 1
.granted:
    call mw_restart
    mov cx, [trk_preroll]               ; the pre-roll, on the UI task
.pre:
    call trk_mix_stage
    loop .pre
    mov ax, SND_OPENF_RING << 8
    mov si, [trk_grant]
    mov cx, [trk_total]
    mov dx, [mp_mixrate]
    call OSAPI_SND_STREAM
    or al, al
    jnz .ofail
    mov [trk_hand], ah
    mov byte [trk_ended], 0
    mov word [mw_shsec], 0xFFFF
    mov byte [mw_pst], PS_PLAY
    mov byte [trk_sopen], 1             ; LAST: the worker feeds from here
    clc
    jmp short .out
.ofail:
    call mp_stop
    call trk_stream_close               ; (the grant back)
.nogrant:
    mov word [wr_msg], mw_r_nosnd
    mov byte [mw_pst], PS_STOP
    stc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Both outputs reset the same mixer, stamps and heard clock.
mw_restart:
    mov ax, [mw_rate]
    mov [mp_mixrate], ax
    mov al, [mw_pmode]
    call mp_start
    xor ax, ax
    mov [trk_total], ax
    mov [trk_consumed], ax
    mov [mp_stampbase], ax
    mov [trk_mixed], ax
    mov [mw_lastc], ax
    call mp_stclear
    cmp byte [mw_pmode], 2
    je .r
    mov [mw_heard], ax
    mov [mw_heard+2], ax
.r:
    ret

; --- mw_ppause - a PAUSE parks where the listener is (Tracker's
; trk_play_stop): the stream closed first, so the worker is out of mp_gen,
; then the stamp the listener had reached names the row a resume starts on
mw_ppause:
    call wr_sv
    cmp byte [mw_pkind], 0
    je .mod
    jmp mm_pause
.mod:
    call trk_stream_close
    call mp_stop
    mov ax, [trk_consumed]
    call mp_at_pos                      ; SI = the stamp being heard
    mov al, [si + MP_SP_SPOS]
    mov [mp_songpos], al
    mov al, [si + MP_SP_PAT]
    mov [mp_pattern], al
    mov al, [si + MP_SP_ROW]
    mov [mp_row], al
    mov al, [si + MP_SP_SPD]
    mov [mp_speed], al
    mov al, [si + MP_SP_BPM]
    mov [mp_bpm], al
    mov byte [mw_pst], PS_PAUSE
    ret

; --- mw_ptoggle - the round > : pause, resume, again, or the selection ------
mw_ptoggle:
    call wr_sv
    cmp byte [mw_dl], 2                 ; a song on its way: > stops the load
    je .stop
    mov al, [mw_pst]
    cmp al, PS_PLAY
    je .pause
    cmp al, PS_PAUSE
    je .resume
    jmp mw_play
.pause:
    call mw_ppause
    jmp mw_predraw
.resume:
    mov al, 2
    call mw_pgo
    jmp mw_predraw
.stop:
    call mw_pdrop
    jmp mw_predraw

; --- mw_preap - THE SONG ENDED: the worker latched [trk_ended] once the card
; had played the tail, and woke us; the stream closes HERE (verb 2 is the UI
; task's, SPEC.md 45.2). CF = 1 when it did (the caller redraws)
mw_preap:
    cmp byte [mw_pkind], 0
    je .mod
    cmp byte [mw_pst], PS_PLAY
    jne .no
    cmp byte [mr_ended], 0
    je .no
    call mm_close
    jmp short .stopped
.mod:
    cmp byte [trk_sopen], 0
    je .no
    cmp byte [trk_ended], 0
    je .no
    call trk_stream_close
    call mp_stop
.stopped:
    mov byte [mw_pst], PS_STOP
    stc
    ret
.no:
    clc
    ret

; =============================================================================
; the stream's bss, as Tracker declares it (trkring.inc names the set)
; =============================================================================
    TRKW trk_ring
    TRKW trk_rmask
    TRKW trk_preroll
    TRKW trk_grant
    TRKB trk_ghave
    TRKB trk_hand
    TRKB trk_sopen
    TRKB trk_mixing
    TRKW trk_total
    TRKW trk_consumed
    TRKW trk_mixed
    TRKB trk_ended
    TRKB trk_halves
    TRKB trk_whole
    TRKW trk_wtick
