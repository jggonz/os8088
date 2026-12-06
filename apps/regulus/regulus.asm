; =============================================================================
; os8088 - apps/regulus/regulus.asm - REGULUS RUN, the SPINE
;
; docs/REGULUS-SPEC.md is the binding contract and apps/regulus/rrabi.inc is
; that contract as constants; docs/plans/REGULUS-PLAN.md section 4 is why it is
; shaped like this. The spine is segment 0 of REGULUS.O88 and the only code of
; the game that ever calls the kernel:
;
;   * the identity: the header, the window, every callback (SPEC.md 20.12.5)
;   * the launch claim: seven module SLOTS and five shared DATA segments, all
;     OP_ZERO parts of one carve, granted or refused before a sector is read
;   * the module manager: a lazy part read into its slot (os88pinto.inc),
;     checked, bound and INITed; rr_mcall, the far call into a slot
;   * the services modules far-call back into (rr_svc)
;   * the one fullscreen bracket and the frame loop inside it
;   * the debug block, at RR_DBG_OFF, and the taps
;
; NOTHING GAME-SPECIFIC GOES HERE. If a routine knows what a ship is, it is in
; the wrong segment. The budget is RR_SPINE_MAX (12KB of image + bss) and the
; %error at the foot of this file is the gate.
; =============================================================================
%include "os88api.inc"
    OS88_HEADER 'Regulus Run', rr_entry, OS88_F_ICON | OS88_F_PARTS, OS88_HIGH | OS88_HIGHMEM
%define OP_WANT_CSEG            ; a slot's code is far-called through its
%include "os88parts.inc"        ; CODE selector (op_cseg, SPEC.md 20.12.13)
    OS88_ICON16                 ; a ship, nose up, on a white tile
    dw 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff
    dw 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff
    dw 0x0000, 0x0180, 0x0180, 0x03c0, 0x03c0, 0x07e0, 0x0660, 0x0e70
    dw 0x1e78, 0x3e7c, 0x7ffe, 0x7ffe, 0x63c6, 0x4182, 0x0180, 0x0000
    OS88_ICON16_END
%include "rrabi.inc"
%include "sndpkg.inc"           ; SOUND.DRV's FM verbs (SPEC.md 34.12)

; --- THE DEBUG BLOCK (rrabi.inc RRDB_*; tools/rrprobe.py reads it) -----------
rr_dbg:
    db 'RRDB'
    db RR_ABI
    times RRDB_SIZE - 5 db 0
%if (rr_dbg - $$) != RR_DBG_OFF || ($ - rr_dbg) != RRDB_SIZE
 %error "the debug block is RRDB_SIZE bytes at RR_DBG_OFF"
%endif
rr_sdue:                        ; THE SOUND-DUE WORD (REGULUS-SPEC 9, 14.2):
    dw 0                        ; rate periods rr_sndpt has not taken. The
%if (rr_sdue - $$) != RR_SDUE_OFF ; hook adds, rr_sndpt takes them all, and a
 %error "the sound-due word is at RR_SDUE_OFF" ; module's RR_SNDPOLL reads it
%endif
rr_opt:                         ; THE OPTIONS RECORD (rrabi.inc RRO_*,
    db 0, 0, 1, 1, 0, 0, 0, 0   ; REGULUS-SPEC 5.3): interlace off, 16 dust,
    db 0, 0, 1, 0               ; sound and music on; no file read yet (DEFS)
%if (rr_opt - $$) != RR_OPT_OFF || ($ - rr_opt) != RRO_SIZE
 %error "the options record is RRO_SIZE bytes at RR_OPT_OFF"
%endif

; --- the part table's rows (os88parts.inc), in rrabi.inc's order -------------
RR_ROW_SLOT     equ 0                       ; RR_NSLOT slots...
RR_ROW_SEG      equ RR_NSLOT                ; ...RR_NSEG shared segments...
RR_ROW_CACHE    equ RR_NSLOT + RR_NSEG      ; ...the module cache (7.4)...
RR_ROW_MOD      equ RR_ROW_CACHE + 1        ; ...then the lazy modules
RR_NWORD        equ RR_ROW_CACHE + 1        ; data segment words we hold

%macro RR_TAP 1                 ; a tap: a not-taken branch with nobody home
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG | RRDF_REC
    jz %%no
    mov ax, %1                  ; (AH = 0: no stage)
    call rr_tap
%%no:
%endmacro

; =============================================================================
; the entry proc, and the window
; =============================================================================
rr_entry:
    clc                         ; kern_small refuses the relative mouse, and
    call OSAPI_MOUSE_REL        ; Regulus Run refuses kern_small: no FSXF_RATE
    jc .small                   ; there and a 70.5KB heap (overall plan 3)
    push es                     ; (op_load spends ES)
    call op_load                ; THE LAUNCH CLAIM, all of it, before a sector
    pop es                      ; of a module is read. A refusal has said why
    jc .out                     ; in a toast (SPEC.md 20.12.3)
    mov si, rr_tpl
    call OSAPI_WM_CREATE
    jc .out
    OS88_REGION_MOVABLE rr_ret
    mov [rr_win], bx
    mov si, rr_menus
    call OSAPI_MENU_SET
    call rr_oload               ; the options file, once (REGULUS-SPEC 5.3)
    mov byte [rr_dbg + RRDB_FSXM], RRG_NOMODE
    mov bx, [rr_win]
    clc
.out:
    ret
.small:
    push ds
    pop es
    mov si, rr_t_small
    xor cx, cx
    call OSAPI_TOAST
    stc
    ret
rr_ret:                         ; (the region's relocation proc: it holds no
    ret                         ; word naming itself outside the bracket)

; rr_paint - four opaque runs, every one RR_TXTW cells, so the About text and
; the help replace each other with no fill between them (PERFORMANCE.md rule 2)
rr_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bx, [rr_win]
    call OSAPI_WM_CONTENT       ; AX = the content's left, DX = its top
    add ax, 8
    add dx, 8
    mov si, rr_help
    cmp byte [rr_abon], 0
    je .go
    mov si, rr_about_t
.go:
    mov di, RR_TXTN
.l:
    push ax
    push dx
    mov cx, ax
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop dx
    pop ax
    add dx, 12
    add si, RR_TXTW + 1
    dec di
    jnz .l
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

rr_about:                       ; the ABOUT slot (SPEC.md 12.2)
    mov byte [rr_abon], 1
rr_repaint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bx, [rr_win]
    call OSAPI_WM_CLIP_SET
    jc .n
    call rr_paint
.n:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

rr_onkey:                       ; AL = the key
    cmp byte [rr_abon], 0
    je .key
    mov byte [rr_abon], 0
    jmp short rr_repaint
.key:
    cmp al, 13
    jne rr_ret
rr_oncmd:                       ; the Game menu's one item: Fly
; -----------------------------------------------------------------------------
; rr_fly - THE DOOR. A window callback: UI task, gfx lock held.
;
; Everything the bracket will need from the kernel that a REAL-MODE bracket on
; kern_mega cannot ask for is asked HERE (REGULUS-SPEC 6): the segments, the
; adapter's capabilities, and the first mode's modules, read off the disk.
; -----------------------------------------------------------------------------
rr_fly:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov ax, cs                  ; who we are, for the modules' context blocks
    mov [rr_scs], ax            ; (rr_main asks again: a real-mode bracket's
    mov ax, ds                  ; copy of this region is somewhere else)
    mov [rr_sds], ax
    mov bx, cs                  ; CS and DS two selectors at the door: the
    sub ax, bx                  ; kernel runs protected (kern_mega), so a
    jz .dr                      ; real-mode bracket will refuse a file write
    mov al, 1                   ; (rr_sv_fwrite defers it to the exit)
.dr:
    mov [rr_dpm], al
    mov byte [rr_dbg + RRDB_ERR], 0
    mov byte [rr_geom + RRG_MODE], RRG_NOMODE
    call rr_segs
    jc .bad
    mov bx, [rr_win]
    call OSAPI_FSX_CAPS         ; AX = the settable modes, DL = the VID_* kind
    mov [rr_caps], ax
    xor dh, dh
    mov [rr_kind], dx
    mov [rr_info + RRI_KIND], dl
    mov bl, MEMP_AVAIL          ; the heap as it stands, for the debugger: the
    call OSAPI_MEM_P            ; game claims nothing after launch
    jnc .av
    xor ax, ax
    xor bx, bx
.av:
    mov [rr_info + RRI_FREE], bx
    mov [rr_info + RRI_LARGE], ax
    mov byte [rr_vp], 0         ; a VGA or an EGA with mode 0Dh: slot V's
    mov byte [rr_r3id], RRM_R3DP ; occupant is VP, not VID, and slot W2's
    test word [rr_caps], 1 << FSXM_VGA0D ; the planar R3D (rr_mapid;
    jz .nvp                     ; REGULUS-SPEC 8.3, 11.5)
    cmp byte [rr_kind], VID_VGA ; (the CAPS' answer, kept: OSAPI_MEM_P took
    je .vp                      ; AX and DX)
    cmp byte [rr_kind], VID_EGA
    jne .nvp
.vp:
    inc byte [rr_vp]
    jmp short .r3
.nvp:                           ; else the format VID's PICK takes first:
    mov byte [rr_r3id], RRM_R3DH ; a LONE Hercules - the kernel will flip to
    test word [rr_caps], FSXC_PAGE1 ; its page 1 (SPEC.md 53.10.2) - draws
    jnz .r3                     ; the hidden page (REGULUS-SPEC 8.4); a
    mov byte [rr_r3id], RRM_R3D ; Hercules beside a colour card COMPOSE (its
    test word [rr_caps], 1 << FSXM_HERC ; vid_cand), the 1bpp R3D;
    jnz .r3                     ; else CGA's 320x200, the 2bpp one
    mov byte [rr_r3id], RRM_R3DC
.r3:
    cmp byte [rr_opt + RRO_DEFS], 0 ; no options file: the adapter's defaults
    je .od                      ; (5.3) - backdrops interlaced on Hercules,
    mov byte [rr_opt + RRO_DEFS], 0 ; whole on the colour cards
    xor al, al
    cmp byte [rr_r3id], RRM_R3DC ; (1bpp: R3D and R3DH, Hercules both)
    je .o1
    cmp byte [rr_r3id], RRM_R3DP
    je .o1
    inc ax
.o1:
    mov [rr_opt + RRO_ILACE], al
.od:
    call rr_sndprobe            ; what sound there is (RRSV_SNDINFO's answer)
    mov word [rr_swseg], 0FFFFh ; no wake word until SND's INIT names one
    call rr_cfill               ; THE MODULE CACHE: the door's only reads
    xor al, al
    call rr_setmode             ; the first mode's modules, loaded and INITed
    jc .bad
    mov si, rr_rlist
    mov di, rr_rlist_bank
    call os88real_prep          ; every segment word's real-mode twin, banked
    mov cx, FSXF_RATE | FSXF_REAL
    jnc .ask
    mov cx, FSXF_RATE           ; one has none (above 1MB): stay protected
.ask:
    mov ax, rr_main
    mov bx, [rr_win]
    mov dx, RR_RATE_DIV
    mov di, rr_hook
    xor si, si                  ; FSXR_REAL in, the kernel's answer out
    xor bp, bp                  ; no FSXL_ list: nothing is read by READ_SEQ...
    test byte [rr_sndf], RRSNI_FMUP
    jz .run                     ; ...but a claimed FM chip is written through
    mov bp, rr_fsxl             ; SOUND.DRV, which a real-mode bracket must
.run:                           ; carry low (SPEC.md 53.2.3, W4)
    call OSAPI_FSX_RUN
    mov si, rr_t_fsx
    jc .say
    cmp byte [rr_dbg + RRDB_ERR], 0
    je .out
.bad:
    call rr_unload_all
    mov si, rr_t_mod
.say:
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
.out:
    call rr_dwrite              ; a write the bracket could not make
    call rr_osave               ; the options, when they changed (5.3)
    call rr_fmoff               ; the chip back, whatever the bracket did
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; the bracket
; =============================================================================

; rr_hook - FSXF_RATE's hook (SPEC.md 53.2.2): AX = the periods since it last
; ran. It counts and does nothing else - no kernel call, no stack to speak of,
; and it touches no segment word, so it is safe from its first call; the ready
; byte is there because a protected-mode call before the real-mode entry
; writes the copy that is about to be overwritten (53.2.3).
rr_hook:
    cmp byte [rr_hookon], 0
    je .n
    add [rr_periods], ax
    add [rr_sdue], ax           ; (the sound's periods owed: rr_sndpt)
    add [rr_clk], ax            ; (the clock's periods: rr_clock)
.n:
    ret

; rr_main - the bracket's entry proc: SI = our window, ES = KERNEL_SEG
rr_main:
    mov si, rr_rlist
    mov di, rr_rlist_bank
    call os88real_swap          ; FIRST: a real-mode bracket's segments
    mov ax, cs                  ; the segment we run in NOW (53.2.3: never a
    mov [rr_scs], ax            ; word banked before the call)
    mov ax, ds
    mov [rr_sds], ax
    xor ax, ax
    mov [rr_dbg + RRDB_TICKS], ax
    mov [rr_dbg + RRDB_TICKS + 2], ax
    mov [rr_dbg + RRDB_FRAMES], ax
    mov [rr_dbg + RRDB_FRAMES + 2], ax
    mov [rr_periods], ax
    mov [rr_sdue], ax
    mov [rr_ssleep], ax
    mov [rr_sskip], ax
    mov [rr_stk], ax
    mov [rr_inp], ax
    mov [rr_kn], al
    mov [rr_quit], al
    mov [rr_nreq], al
    mov [rr_cross], al
    mov [rr_lpend], al          ; no flip pending, no retrace period known
    mov [rr_vnone], al          ; (RRSV_LATCH measures it in this bracket)
    mov [rr_vper], ax
    mov al, RRDF_BRACKET
    mov bx, cs                  ; a package's CS and DS are one paragraph in
    cmp bx, [rr_sds]            ; real mode (SPEC.md 53.1) and two selectors
    je .real                    ; in kern_mega's protected mode
    or al, RRDF_PM
.real:
    and byte [rr_dbg + RRDB_FLAGS], ~(RRDF_BRACKET | RRDF_PM | RRDF_HOST) & 0xFF
    or [rr_dbg + RRDB_FLAGS], al
    call rr_bindall             ; every loaded module's cells, as they are now
    mov byte [rr_hookon], 1
    call rr_video               ; VID picks, the kernel sets, VID draws
    jc .leave

    ; --- THE FRAME LOOP (overall plan 5) ----------------------------------
.frame:
    xor ax, ax
    xchg ax, [rr_periods]       ; (one instruction: the hook cannot split it)
    or ax, ax
    jnz .have
    mov al, FSXW_FRAME          ; nothing owed: sleep to the next rate period
    call OSAPI_FSX_WAIT
    jmp short .frame
.have:
    cmp ax, RR_TICKCAP          ; a slow machine runs slow; it never spirals
    jbe .n
    mov ax, RR_TICKCAP
.n:
    mov [rr_dbg + RRDB_NTICK], al
    mov [rr_n], al
    call rr_input               ; the keys, ONCE a frame: a burst of catch-up
                                ; ticks runs back to back, so each would have
                                ; read the same keys (and a kernel call each)
.tick:                          ; ---- one SIM TICK
    test byte [rr_dbg + RRDB_FLAGS], RRDF_HOST
    jnz .hosted                 ; the host steps the simulation (RRMB_STEP)
    call rr_tick1
.hosted:
    dec byte [rr_n]
    jnz .tick
    mov si, [rr_lframe]         ; ---- one FRAME: the mode's stages, a tap
    mov al, RRT_STAGE           ; after each, and the sound wherever a period
    call rr_run                 ; is owed (rr_run's rr_sndpt)
    add word [rr_dbg + RRDB_FRAMES], 1
    adc word [rr_dbg + RRDB_FRAMES + 2], 0
    RR_TAP RRT_FRAME_END
    xor al, al
    xchg al, [rr_cross]
    mov [rr_dbg + RRDB_CROSS], al
    call rr_mailbox             ; ---- between frames: the host's command,
    call rr_requests            ; then the queued module and mode requests
    cmp byte [rr_quit], 0
    je .frame

.leave:
    mov byte [rr_hookon], 0
    call rr_unload_all          ; every EXIT verb, while the segments stand
    and byte [rr_dbg + RRDB_FLAGS], ~(RRDF_BRACKET | RRDF_PM) & 0xFF
    mov byte [rr_dbg + RRDB_FSXM], RRG_NOMODE
    mov si, rr_rlist
    mov di, rr_rlist_bank
    call os88real_swap          ; LAST: every word back before we return
    call rr_dbgsync
    ret                         ; ...and the kernel restores the desktop

; rr_tick1 - one SIM TICK: the mode's TICK stages with rr_inp, between taps
rr_tick1:
    RR_TAP RRT_TICK_IN
    add word [rr_dbg + RRDB_TICKS], 1
    adc word [rr_dbg + RRDB_TICKS + 2], 0
    mov si, [rr_ltick]
    xor al, al
    call rr_run
    RR_TAP RRT_TICK_OUT
    ret

; rr_run - SI -> a list of (db slot, db verb) pairs ended by 0FFh, AL = the
; first tap to raise after each (0 = none). Each verb is entered with AX = the
; input word, DX = the tick counter (low), CX = the frame counter (low).
rr_run:
    mov [rr_tapn], al
.l:
    mov bx, [si]                ; BL = the slot, BH = the verb
    cmp bl, 0FFh
    je .x
    inc si
    inc si
    mov [rr_lp], si
    mov ax, [rr_inp]
    mov dx, [rr_dbg + RRDB_TICKS]
    mov cx, [rr_dbg + RRDB_FRAMES]
    call rr_mcall
    mov al, [rr_tapn]
    or al, al
    jz .nt
    inc byte [rr_tapn]
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG | RRDF_REC
    jz .nt
    mov si, [rr_lp]             ; AH = the stage just run: slot << 4 | verb
    mov ah, [si - 2]
    mov cl, 4
    shl ah, cl
    or ah, [si - 1]
    call rr_tap
.nt:
    cmp word [rr_sdue], 0       ; BETWEEN STAGES: the sound, if a period is
    je .ns                      ; owed (most gaps: none, and a compare)
    call rr_sndpt
.ns:
    mov si, [rr_lp]
    jmp short .l
.x:
    ret

; rr_sndpt - THE SOUND SERVICE POINT (overall plan 5.1; REGULUS-SPEC 14.2):
; slot S's SERVICE with EVERY rate period the hook has counted since its last
; call (AX), so the sound keeps the rate's time and not the frame's. Called
; after every stage of both lists, around the mode set, and from a module's
; long loop (RRSV_SNDPOLL): each simulation tick is followed by a service that
; reads its events, and no note waits for a frame. SERVICE answers how many
; periods it may SLEEP through; the spine lets them pass with no call while
; the WAKE WORD it registered (RRSV_SNDWAKE) is zero or was raised by no
; simulation tick since the call (a frozen fight's). Nothing is dropped
; here: SND skips what a long gap missed (14.2). Clobbers everything but DS
rr_sndpt:
    cmp word [rr_sdue], 0
    je .x
    cmp byte [rr_slnv + RRS_S * 2], 0
    jne .go
    mov word [rr_sdue], 0       ; nobody in S: the periods are nobody's (a
                                ; poll must not find them owed for ever)
    ret
.go:
    xor ax, ax
    xchg ax, [rr_sdue]          ; (one instruction: the hook cannot split it)
    add ax, [rr_sskip]          ; AX = every period since SERVICE's last call
    mov [rr_sskip], ax
    cmp ax, [rr_ssleep]
    ja .call
    les bx, [rr_wptr]           ; asleep: unless the wake word says otherwise
    cmp word [es:bx], 0         ; - raised by a simulation tick since the
    je .x                       ; last call: a frozen fight's events, or a
    mov bx, [rr_dbg + RRDB_TICKS] ; held one's, wake nothing
    cmp bx, [rr_stk]
    je .x
.call:
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jz .c1                      ; the debugger's clock: the service is timed
    call rr_clock               ; and kept out of the stage it follows
    mov [rr_ts0], ax            ; (REGULUS-SPEC 9; one is far under 55 ms,
.c1:                            ; so the low words are enough)
    xor ax, ax
    xchg ax, [rr_sskip]         ; AX = the periods since its last call
    mov dx, [rr_dbg + RRDB_TICKS]
    mov [rr_stk], dx
    mov cx, [rr_dbg + RRDB_FRAMES]
    mov bx, RRS_S | (RRV_S_SERVICE << 8)
    call rr_mcall
    jnc .s
    xor ax, ax
.s:
    mov [rr_ssleep], ax
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jz .x
    call rr_clock
    sub ax, [rr_ts0]
    add [rr_tsnd], ax
..@rr_sndpt_done:               ; (a measurement's mark: every way out)
.x:
    ret

; rr_hush - slot S's HUSH: every voice off before a gap nothing can service
; through - a disk transfer (REGULUS-SPEC 14.2). Keeps BP; clobbers the rest
; but DS
rr_hush:
    push bp
    mov bx, RRS_S | (RRV_S_HUSH << 8)
    call rr_mcall
    pop bp
    ret

; rr_tap - AL = an RRT_*, AH = the stage (or 0): X1's and X2's tap verbs,
; when they are home. X1's is TIMED (REGULUS-SPEC 9): it is handed the PIT
; counts since its previous call returned, less the sound service's (SI low,
; DI high) and the sound service's (CX), and its own time goes to RRI_TDBG
rr_tap:
    mov [rr_tapv], ax
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jz .rec
    call rr_clock
    mov [rr_tnow], ax
    mov [rr_tnow + 2], dx
    sub ax, [rr_tout]
    sbb dx, [rr_tout + 2]
    xor cx, cx
    xchg cx, [rr_tsnd]
    sub ax, cx
    sbb dx, 0
    xchg ax, si
    mov di, dx
    mov ax, [rr_tapv]
    mov dx, [rr_dbg + RRDB_TICKS]
    mov bx, RRS_X1 | (RRV_X1_TAP << 8)
    call rr_mcall
    call rr_clock
    mov [rr_tout], ax
    mov [rr_tout + 2], dx
    sub ax, [rr_tnow]
    sbb dx, [rr_tnow + 2]
    add [rr_info + RRI_TDBG], ax
    adc [rr_info + RRI_TDBG + 2], dx
.rec:
    test byte [rr_dbg + RRDB_FLAGS], RRDF_REC
    jz .x
    mov ax, [rr_tapv]
    mov dx, [rr_dbg + RRDB_TICKS]
    mov bx, RRS_X2 | (RRV_X2_TAP << 8)
    call rr_mcall
.x:
    ret

; rr_clock - DX:AX = the bracket's clock in PIT counts (838 ns): the rate
; hook's periods x RR_RATE_DIV and channel 0's count into the period, which
; FSXF_RATE runs in mode 2 from RR_RATE_DIV down (REGULUS-SPEC 9). Read as
; apps/os88pit.inc reads its pair - whose pit_now is wrong in this bracket:
; the word before and after the latch, and the PIC's IRR for a reload the
; hook has not counted yet. Clobbers AX, DX and the flags
rr_clock:
    push cx
.again:
    mov dx, [rr_clk]
    pushf
    cli
    mov al, 0
    out 0x43, al                ; latch counter 0 (a read: nothing reloads)
    jmp short $+2
    in al, 0x40
    mov cl, al
    jmp short $+2
    in al, 0x40
    mov ch, al
    mov al, 0x0A                ; OCW3: the next read of 0x20 is the IRR
    out 0x20, al
    jmp short $+2
    in al, 0x20
    popf
    cmp dx, [rr_clk]
    jne .again
    neg cx
    add cx, RR_RATE_DIV         ; CX = counts into the period, 0..DIV-1
    test al, 1
    jz .c
    cmp cx, RR_RATE_DIV / 2     ; IRQ0 pending and under half a period in:
    jae .c                      ; the reload came before the latch
    inc dx
.c:
%if RR_RATE_DIV != 32768
 %error "rr_clock: the periods are a shift of 15"
%endif
    mov ax, dx                  ; DX:AX = periods << 15 | CX
    shr dx, 1
    ror ax, 1
    and ax, 0x8000
    or ax, cx
    pop cx
    ret

; rr_input - sample the keys: the HELD keys into the input word (one
; OSAPI_KEY_MAP and a table, rr_keys: rrabi.inc RRIN_*), then the BIOS ring
; for the spine's own two keys
rr_input:
    push ds
    pop es
    mov di, rr_kmap
    call OSAPI_KEY_MAP          ; (kern_small refuses it, and never gets here)
    xor dx, dx
    mov si, rr_keys
.k:
    lodsb                       ; AL = a make scancode, 0 ends the table
    or al, al
    jz .kd
    mov cl, al
    and cl, 7
    mov ch, 1
    shl ch, cl
    mov cl, 3
    shr al, cl
    cbw
    xchg ax, bx
    lodsw                       ; AX = its bit in the input word
    test [rr_kmap + bx], ch
    jz .k
    or dx, ax
    jmp short .k
.kd:
    mov [rr_inp], dx
.ring:
    mov ah, 1
    int 16h
    jz .x
    xor ah, ah
    int 16h
    cmp ax, 4400h               ; F10: the debugger in or out, in every mode
    je .f10                     ; (REGULUS-SPEC 6.2, 16), never queued
    mov bl, [rr_dbg + RRDB_MODE]
    xor bh, bh                  ; a mode that takes the keys (RRMF_KEYS) gets
    test byte [rr_modeflg + bx], RRMF_KEYS  ; every one, Esc included, from
    jz .esc                     ; RRSV_KEY - while its module is home. The
    cmp byte [rr_slnv + RRS_M1 * 2 + 1], 0  ; ring is DRAINED into a queue
    je .esc                     ; of RR_NKEY a frame, the rest dropped: a
    mov bl, [rr_kn]             ; held key's repeats must not fill the BIOS
    cmp bl, RR_NKEY             ; ring and lose the next key pressed
    jae .ring
    inc byte [rr_kn]
    shl bx, 1
    mov [rr_kq + bx], ax
    jmp short .ring
.f10:
    mov ax, 3 << 8
    call rr_reqput
    jmp short .ring
.esc:
    cmp al, 27                  ; Esc leaves (SPEC.md 53.7, 11.2.1)
    jne .x
    mov byte [rr_quit], 1
.x:
    ret
; rr_reqput - AX = a request (AH = 1 a module: AL its id, or RRQ_UNLOAD | a
; slot; AH = 2 a mode: AL its row; AH = 3 the debugger in or out), queued for
; the frame's end. CF=1 = full
rr_reqput:
    push bx
    mov bl, [rr_nreq]
    cmp bl, RR_NREQ
    cmc
    jc .full
    xor bh, bh
    shl bx, 1
    mov [rr_req + bx], ax
    inc byte [rr_nreq]
.full:
    pop bx
    ret

; rr_requests - carry out what was queued, in the order it was asked
rr_requests:
    mov byte [rr_reqi], 0
.l:
    mov bl, [rr_reqi]
    cmp bl, [rr_nreq]
    jae .x
    inc byte [rr_reqi]
    xor bh, bh
    shl bx, 1
    mov ax, [rr_req + bx]
    call rr_doreq
    jmp short .l
.x:
    mov byte [rr_nreq], 0
    ret
rr_doreq:
    cmp ah, 2
    je rr_setmode
    cmp ah, 3
    je rr_dbgtog
    cmp ah, 4
    je rr_optgo
    test al, RRQ_UNLOAD
    jz rr_mload
    and al, 0x7F
    jmp rr_munload

; rr_optgo - THE OPTIONS CHANGED (REGULUS-SPEC 5.4): each slot class that
; has an options verb is told, here, between two frames - its module applies
; the record to its own code and tables, so no frame tests an option. An
; empty slot or a module without the verb costs rr_mcall's compare
rr_optgo:
    mov byte [rr_optq], 0
    mov si, rr_optv
.l:
    mov bx, [si]                ; BL = a slot, BH = its options verb
    inc si
    inc si
    cmp bl, 0FFh
    je .x
    push si
    call rr_mcall
    pop si
    jmp short .l
.x:
    clc
    ret
rr_optv:    db RRS_W1, RRV_W1_OPTS      ; FLT: the packet's flag, the dust
            db RRS_S, RRV_S_OPTS        ; SND: sound, music
            db RRS_V, RRV_V_OPTS        ; VID, VP: the portraits and comms
            db 0FFh, 0FFh

; rr_dbgtog - F10: DBG into slot X1, or out (rr_dbgoff). rr_dbgoff - X1
; emptied, and inside the bracket the video mode set afresh: the overlay
; drew over VID's console and SHL's screen, and a new geometry generation is
; what makes both draw whole again (REGULUS-SPEC 16)
rr_dbgtog:
    cmp byte [rr_slnv + RRS_X1 * 2 + 1], 0
    jne rr_dbgoff
    mov al, RRM_DBG
    jmp rr_mload
rr_dbgoff:
    mov al, RRS_X1
    call rr_munload
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jz .x
    call rr_video
    jnc .x
    mov byte [rr_quit], 1
.x:
    clc
    ret

; rr_mailbox - the host's command (rrabi.inc RRMB_*), at the frame's end
rr_mailbox:
    mov al, [rr_dbg + RRMB_CMD]
    or al, al
    jz .x
    mov bx, [rr_dbg + RRMB_ARG0]
    cmp al, RRMB_DBG0
    jb .mine
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jnz .x                      ; DBG's: it answers at its own tap
.none:
    jmp .opt                    ; (RRMB_OPT, or nobody's)
.mine:
    cmp al, RRMB_PING
    jne .q
    lea ax, [bx + 1]
    mov dx, [rr_dbg + RRDB_TICKS]
    mov [rr_dbg + RRMB_RES1], dx
    jmp short .done
.q:
    cmp al, RRMB_QUIT
    jne .ld
    mov byte [rr_quit], 1
    jmp short .ok
.ld:
    mov ah, al
    mov al, bl
    cmp ah, RRMB_LOAD
    jne .ul
    call rr_mload
    jmp short .err
.ul:
    cmp ah, RRMB_UNLOAD
    jne .md
    cmp al, RR_NSLOT
    jae .none
    cmp al, RRS_X1
    jne .ul1
    call rr_dbgoff
    jmp short .ok
.ul1:
    call rr_munload
    jmp short .ok
.md:
    cmp ah, RRMB_MODE
    jne .host
    call rr_setmode
    jmp short .err
.host:
    cmp ah, RRMB_HOST           ; the host takes the simulation's clock...
    jne .step
    and byte [rr_dbg + RRDB_FLAGS], ~RRDF_HOST & 0xFF
    or bx, bx
    jz .ok
    or byte [rr_dbg + RRDB_FLAGS], RRDF_HOST
    jmp short .ok
.step:
    cmp ah, RRMB_STEP           ; ...and steps it: ARG1 ticks of input ARG0
    jne .none
    mov [rr_inp], bx
    mov cx, [rr_dbg + RRMB_ARG1]
    jcxz .sx
.sl:
    push cx
    call rr_tick1
    pop cx
    loop .sl
.sx:
    mov ax, [rr_dbg + RRDB_TICKS]
    mov [rr_dbg + RRMB_RES1], ax
    jmp short .ok
.err:
    mov ah, 0                   ; AL = the RRE_* on CF=1
    jc .done
.ok:
    xor ax, ax
.done:
    mov [rr_dbg + RRMB_RES0], ax
    mov byte [rr_dbg + RRMB_CMD], 0
    inc byte [rr_dbg + RRMB_SEQ]
.x:
    ret
.opt:
    cmp byte [rr_dbg + RRMB_CMD], RRMB_OPT  ; an option, as RRSV_OPTSET sets
    jne .on                     ; one but not marked for the file: ARG0 = it,
    mov bx, [rr_dbg + RRMB_ARG0] ; ARG1 = its value
    mov al, [rr_dbg + RRMB_ARG1]
    call rr_optset
    jc .on
    jmp .ok
.on:
    mov ax, RRMB_NONE           ; nobody answers that command
    jmp .done

; rr_video - VID picks a mode, the kernel sets it, VID draws its frame and
; fills the geometry record, which then goes to every module. CF=1 = none.
rr_video:
    mov word [rr_vtry], 0
.try:
    mov ax, [rr_caps]
    mov dx, [rr_kind]
    mov cx, [rr_vtry]
    mov bx, RRS_V | (RRV_V_PICK << 8)
    call rr_mcall               ; AL = an FSXM_* to try
    jc .none
    push ax
    call rr_sndpt               ; the sound, either side of the mode set
    pop ax                      ; (REGULUS-SPEC 14.2)
    push ds
    pop es
    mov di, rr_fsi
    call OSAPI_FSX_MODE
    pushf
    call rr_sndpt
    popf
    jnc .set
    inc word [rr_vtry]
    jmp short .try
.set:
    mov dx, [rr_sds]
    mov si, rr_fsi
    mov bx, RRS_V | (RRV_V_SETUP << 8)
    call rr_mcall
    jc .none
    push ds
    pop es
    mov di, rr_geom
    mov si, [rr_slctx + RRS_V * 2]
    add si, RRC_GEOM
    mov cx, RRG_SIZE / 2
    push ds
    mov ds, [rr_segd + RRS_V * 2]
    cld
    rep movsw                   ; VID's record -> ours...
    pop ds
    inc byte [rr_gen]
    mov al, [rr_gen]
    mov [rr_geom + RRG_GEN], al
    mov al, [rr_geom + RRG_MODE]
    mov [rr_dbg + RRDB_FSXM], al
    call rr_bindall             ; ...-> everyone's
    clc
    ret
.none:
    mov byte [rr_dbg + RRDB_ERR], RRE_VIDEO
    stc
    ret

; =============================================================================
; the module manager
; =============================================================================

; rr_segs - at the door: every slot's and shared segment's word, and every
; slot's code selector, asked of the parts standard. CF=1 = one is missing.
rr_segs:
    xor bx, bx
.l:
    mov al, bl
    shr al, 1
    call op_seg
    or ax, ax
    jz .bad
    mov [rr_segd + bx], ax
    cmp bx, RR_NSLOT * 2
    jae .n
    mov al, bl
    shr al, 1
    call op_cseg
    mov [rr_segc + bx], ax
.n:
    inc bx
    inc bx
    cmp bx, RR_NWORD * 2
    jb .l
    clc
    ret
.bad:
    mov byte [rr_dbg + RRDB_ERR], RRE_SEGS
    stc
    ret

; rr_setmode - AL = a mode row: load what its slots want and are not holding,
; and take its stage lists. CF=1 = AL an RRE_* (and RRDB_ERR)
rr_setmode:
    cmp al, RR_NMODE
    jae .bad
    mov [rr_dbg + RRDB_MODE], al
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov si, [rr_modetab + bx]
    mov [rr_mrow], si
    add si, RR_NSLOT
    mov [rr_ltick], si
.sk:
    lodsb                       ; the frame list follows the tick list's 0FFh
    cmp al, 0FFh
    je .fl
    inc si
    jmp short .sk
.fl:
    mov [rr_lframe], si
    mov byte [rr_mi], 0
.l:
    mov bl, [rr_mi]
    cmp bl, RR_NSLOT
    jae .ok
    inc byte [rr_mi]
    xor bh, bh
    mov si, [rr_mrow]
    mov al, [si + bx]           ; the occupant this row wants (0 = as it is)
    or al, al
    jz .l
    call rr_mapid
    shl bx, 1
    cmp al, [rr_slnv + bx + 1]
    je .l
    call rr_mload
    jnc .l
    ret
.ok:
    mov bl, [rr_dbg + RRDB_MODE]
    xor bh, bh                  ; a mode that draws its own screen whole (VID's
    test byte [rr_modeflg + bx], RRMF_VSET  ; cockpit) after one that drew
    jz .ok2                     ; something else: the video mode set afresh,
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET  ; inside the bracket (the
    jz .ok2                     ; door's first mode is set by rr_main)
    call rr_video
    jnc .ok2
    mov byte [rr_quit], 1
    mov al, RRE_VIDEO
    ret
.ok2:
    clc
    ret
.bad:
    mov al, RRE_NOMOD
    mov [rr_dbg + RRDB_ERR], al
    stc
    ret

; rr_mload - AL = a module id: read its part into its slot, check it, bind it,
; INIT it. The slot's occupant is EXITed first. CF=1 = AL an RRE_* (and
; RRDB_ERR), and the slot is empty. Clobbers everything but DS.
rr_mload:
    call rr_mapid
    mov si, rr_mdir
.f:
    mov ah, [si]
    or ah, ah
    jz .nomod
    cmp ah, al
    je .found
    add si, 3
    jmp short .f
.nomod:
    mov al, RRE_NOMOD
    jmp .fail
.found:
    mov [rr_ld_id], al
    mov ax, [si + 1]            ; AL = its slot, AH = its row
    mov [rr_ld_slot], ax
    call rr_munload             ; (AL = the slot)
    mov bl, [rr_ld_slot]
    xor bh, bh
    mov dh, [rr_slotkb + bx]    ; the slot's capacity: KB << 10
    shl dh, 1
    shl dh, 1
    xor dl, dl
    mov [rr_ld_cap], dx
    shl bx, 1
    mov es, [rr_segd + bx]
    mov bl, [rr_ld_slot + 1]    ; THE MODULE CACHE (REGULUS-SPEC 7.4): its
    sub bl, RR_ROW_MOD          ; image copied, no disk and no kernel call -
    xor bh, bh                  ; which is what makes a load inside a
    shl bx, 1                   ; real-mode bracket on kern_mega work
    shl bx, 1
    mov si, [rr_cdir + bx]      ; SI = its paragraph in the cache
    cmp si, 0FFFFh
    je .disk                    ; not held: the disk, as before the cache
    mov ax, [rr_cdir + bx + 2]  ; AX = its length
    mov cl, 4
    shl si, cl
    mov cx, ax
    inc cx                      ; (an odd image's byte more lands in the bss,
    shr cx, 1                   ; which is zeroed below)
    xor di, di
    push ds
    mov ds, [rr_segd + RR_ROW_CACHE * 2]
    cld
    rep movsw
    pop ds
    xchg ax, cx                 ; CX = the image's bytes, at ES:0
    jmp short .got
.disk:
    inc word [rr_info + RRI_CREAD]
    mov al, [rr_ld_slot + 1]
    call op_row                 ; SI -> the part's row
    mov di, op_name
    mov al, [op_table + OP_T_FMT]
    call op_into                ; CX = the image's bytes, at ES:0
    jnc .got
    mov bx, ax                  ; an OPI_E_* -> its RRE_*
    mov al, [rr_opie + bx - 1]
    jmp .fail
.got:
    mov al, RRE_MAGIC
    cmp word [es:RRH_MAGIC], 'RR'
    jne .fail
    cmp word [es:RRH_MAGIC + 2], 'M1'
    jne .fail
    mov ah, [rr_ld_id]
    cmp [es:RRH_ID], ah
    jne .fail
    mov ah, [rr_ld_slot]
    cmp [es:RRH_SLOT], ah
    jne .fail
    cmp [es:RRH_IMAGE], cx
    jne .fail
    mov al, RRE_ABI
    cmp byte [es:RRH_ABI], RR_ABI
    jne .fail
    mov al, RRE_SIZE
    mov di, cx                  ; ES:DI = the bss...
    mov cx, [es:RRH_BSS]
    mov bx, di
    add bx, cx
    jc .fail
    cmp bx, [rr_ld_cap]
    ja .fail
    cmp word [es:RRH_CTX], RRH_VERBS
    jb .fail
    xor al, al
    cld
    rep stosb                   ; ...zeroed
    mov bl, [rr_ld_slot]
    xor bh, bh
    shl bx, 1
    mov al, [es:RRH_NVERBS]
    mov ah, [rr_ld_id]
    mov [rr_slnv + bx], ax
    mov ax, [es:RRH_CTX]
    mov [rr_slctx + bx], ax
    call rr_bindall
    mov bl, [rr_ld_slot]
    mov bh, RRV_INIT
    call rr_mcall
    jnc .ok
    mov bl, [rr_ld_slot]        ; INIT refused: the slot is emptied WITHOUT
    xor bh, bh                  ; an EXIT (it never came up)
    shl bx, 1
    mov word [rr_slnv + bx], 0
    call rr_dbgsync
    mov al, RRE_INIT
.fail:
    mov [rr_dbg + RRDB_ERR], al
    stc
.ok:
    ret

; rr_cfill - THE MODULE CACHE (REGULUS-SPEC 7.4), at the door: every module
; this machine loads (rr_mine: VID or VP, and ONE of the three R3D builds)
; read with op_into into
; its own slot - empty at the door, and the read buffer it always was - and
; its image copied to the cache's next paragraph, in part order, which is the
; file's. Filled once for the window's life, again only when the modules
; it was filled for are not this door's (rr_r3id). A part that does not
; fit or cannot be read is not held: its load reads the disk (rr_mload).
; Clobbers everything but DS.
rr_cfill:
    mov al, [rr_r3id]           ; (the R3D build names the machine: R3DP is
    cmp al, [rr_cfor]           ; VP's, the other two VID's)
    je .x                       ; held already, for this machine's modules
    mov [rr_cfor], al
    push ds
    pop es
    mov di, rr_cdir             ; every row: not held
    mov cx, RR_NMOD * 2
    mov ax, 0FFFFh
    cld
    rep stosw
    mov word [rr_info + RRI_CPARA], 0
    mov si, rr_mdir
.l:
    mov al, [si]
    or al, al
    jz .x
    push si
    call rr_mine
    jne .n                      ; another machine's alternate: not held
    mov bl, [si + 1]
    xor bh, bh
    mov dh, [rr_slotkb + bx]    ; the slot's capacity, KB << 10
    shl dh, 1
    shl dh, 1
    xor dl, dl
    shl bx, 1
    mov es, [rr_segd + bx]
    mov al, [si + 2]            ; the part's row
    push ax
    call op_row                 ; SI -> it
    mov di, op_name
    mov al, [op_table + OP_T_FMT]
    call op_into                ; CX = the image's bytes, at ES:0
    pop bx                      ; BL = the part's row
    inc word [rr_info + RRI_CREAD]
    jc .n
    mov dx, cx                  ; DX = the image's bytes
    add cx, 15
    mov ax, cx
    mov cl, 4
    shr ax, cl                  ; AX = its paragraphs
    mov di, [rr_info + RRI_CPARA]
    add ax, di
    cmp ax, RR_CACHE_KB * 64
    ja .n                       ; does not fit: not held
    mov [rr_info + RRI_CPARA], ax
    sub bl, RR_ROW_MOD
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov [rr_cdir + bx], di
    mov [rr_cdir + bx + 2], dx
    shl di, cl                  ; ES:0 -> the cache at DI, DX bytes
    mov cx, dx
    inc cx
    shr cx, 1
    mov ax, [rr_segd + RR_ROW_CACHE * 2]
    push ds
    push es
    pop ds
    mov es, ax
    xor si, si
    rep movsw
    pop ds
.n:
    pop si
    add si, 3
    jmp short .l
.x:
    ret

; rr_unload_all / rr_munload - AL = a slot: its occupant's EXIT, and the slot
; marked empty. Nothing happens to an empty slot. Clobbers everything but DS.
rr_unload_all:
    mov al, RR_NSLOT - 1
.l:
    push ax
    call rr_munload
    pop ax
    dec al
    jns .l
    ret
rr_munload:
    mov bl, al
    xor bh, bh
    push bx
    shl bx, 1
    cmp byte [rr_slnv + bx + 1], 0
    pop bx
    je .x
    push bx
    mov bh, RRV_EXIT
    call rr_mcall
    pop bx
    shl bx, 1
    mov word [rr_slnv + bx], 0
    jmp short rr_dbgsync
.x:
    ret

; rr_bindall - write every loaded module's ds_cell and context block from the
; words we hold now. Called after a load, after the mode set, and first thing
; in the bracket: "whenever a segment could have changed" (overall plan 4.4).
; Then rr_dbgsync - the debug block's copy of the same. Keeps DS.
rr_bindall:
    push ds
    pop es
    xor bx, bx
    cld
.s:
    cmp byte [rr_slnv + bx + 1], 0
    je .n
    mov es, [rr_segd + bx]
    mov ax, es
    mov [es:RRH_DS], ax
    mov di, [rr_slctx + bx]
    mov si, rr_segd + RR_NSLOT * 2
    mov cx, RR_NSEG
    rep movsw                   ; RRC_STATE.. RRC_MODELS
    mov ax, rr_svc
    stosw                       ; RRC_SVC
    mov ax, [rr_scs]
    stosw
    mov ax, [rr_sds]
    stosw                       ; RRC_SDS
    mov si, rr_geom
    mov cx, RRG_SIZE / 2
    rep movsw                   ; RRC_GEOM
.n:
    inc bx
    inc bx
    cmp bx, RR_NSLOT * 2
    jb .s
    call rr_wakeptr
rr_dbgsync:
    push ds
    pop es
    cld
    mov ax, [rr_sds]
    mov [rr_dbg + RRDB_SPINE], ax
    mov si, rr_segd + RR_NSLOT * 2
    mov di, rr_dbg + RRDB_SEGS
    mov cx, RR_NSEG
    rep movsw
    xor bx, bx
    xor si, si
.l:
    mov ax, [rr_segd + bx]
    mov dl, [rr_slnv + bx + 1]
    or dl, dl
    jnz .o
    xor ax, ax
.o:
    mov [rr_dbg + RRDB_SLOTSEG + bx], ax
    mov [rr_dbg + RRDB_SLOTID + si], dl
    inc si
    inc bx
    inc bx
    cmp si, RR_NSLOT
    jb .l
    mov al, [rr_dbg + RRDB_FLAGS]
    and al, ~(RRDF_DBG | RRDF_REC) & 0xFF
    cmp byte [rr_slnv + RRS_X1 * 2 + 1], 0
    je .nd
    or al, RRDF_DBG
.nd:
    cmp byte [rr_slnv + RRS_X2 * 2 + 1], 0
    je .nr
    or al, RRDF_REC
.nr:
    mov [rr_dbg + RRDB_FLAGS], al
    ret

; -----------------------------------------------------------------------------
; rr_mcall - BL = a slot, BH = a verb: far-call it in the slot's occupant,
; DS = the module's data for the call. AX, CX, DX, SI and DI go in as the verb
; takes them; out its AX and flags. BX, BP and ES are not passed and every
; register but DS is the verb's to clobber. CF=1, AX = RRE_NOVERB when the
; slot is empty or has no such verb - so calling into an empty slot is cheap
; and legal, which is what lets the loop run a mode whose module is absent.
;
; Built as push/push/RETF, apps/wirearena's wa_rcall: the verb's offset is
; read through the MODULE's DS and nothing at all through CS, which is what a
; code selector under kern_mega needs.
; -----------------------------------------------------------------------------
rr_mcall:
    ; STKBALANCE-OK: a far CALL built by hand - the return (CS:rr_mret) and
    ; the target are pushed and RETF enters the module, whose own RETF comes
    ; back to rr_mret, which pops the DS pushed before them
    push ds
    push cs
    push word [rr_mretv]
    mov bp, ax                  ; (the verb's AX)
    mov al, bh
    cbw
    xor bh, bh
    shl bx, 1
    cmp al, [rr_slnv + bx]      ; an empty slot has no verbs
    jae .no
    inc byte [rr_cross]
    push word [rr_segc + bx]
    mov ds, [rr_segd + bx]
    shl ax, 1
    xchg ax, bx
    push word [RRH_VERBS + bx]  ; (the module's DS: its own verb table)
    mov ax, bp
    cld                         ; a verb is entered with DF = 0
    retf
.no:
    add sp, 4
    pop ds
    mov ax, RRE_NOVERB
    stc
    ret
rr_mret:
    ; STKBALANCE-OK: the far return of rr_mcall's verb lands here, one push
    ; deep, and this pops it
    pop ds
    cld
    ret
rr_mretv:   dw rr_mret

; =============================================================================
; rr_svc - THE SERVICE ENTRY (far; a module's RR_SVC). AH = an RRSV_*, the
; word above the return address = our own data segment, which RETF 2 drops.
; Keeps every register but AX and the flags. [bp-n] below is the CALLER's:
;   [bp-2] DS  [bp-4] ES  [bp-6] DI  [bp-8] SI  [bp-10] DX  [bp-12] CX
;   [bp-14] BX
; =============================================================================
rr_svc:
    push bp
    mov bp, sp
    push ds
    mov ds, [bp + 6]
    push es
    push di
    push si
    push dx
    push cx
    push bx
    cld
    cmp ah, RRSV_COUNT
    cmc
    jc .out
    mov bl, ah
    xor bh, bh
    shl bx, 1
    call [rr_svtab + bx]
.out:
    pop bx
    pop cx
    pop dx
    pop si
    pop di
    pop es
    pop ds
    pop bp
    retf 2

rr_svtab:
    dw rr_sv_fread, rr_sv_fwrite, rr_sv_modreq, rr_sv_modereq, rr_sv_tone
    dw rr_sv_rand, rr_sv_trace, rr_sv_panic, rr_sv_quit, rr_sv_glyphs
    dw rr_sv_sndinfo, rr_sv_fmclaim, rr_fmoff, rr_sv_oplw, rr_sv_sndwake
    dw rr_sv_key, rr_sv_setinp, rr_sv_info, rr_sv_page, rr_sv_segat
    dw rr_sv_sndpoll, rr_sv_optset, rr_sv_latch
%if ($ - rr_svtab) != RRSV_COUNT * 2
 %error "rr_svtab has one entry per RRSV_*"
%endif

rr_sv_optset:                   ; BL = an option, AL = its value (5.3)
    mov bx, [bp - 14]           ; (the caller's BX)
    call rr_optset
    jc .x
    mov word [rr_opt + RRO_DIRTY], 1    ; (DIRTY, and DEFS cleared: a choice)
.x:
    ret
; rr_optset - BX = an option, AL = its value: into the record, RRO_GEN
; bumped, and ONE request queued for the frame's end (rr_optgo) however many
; options a frame sets. The request has a place of its own past the queue's
; RR_NREQ (rr_optq: at most one is ever pending), so it is never dropped.
; CF=1: no such option. Keeps every register but BX
rr_optset:
    cmp bx, RRO_NOPT
    cmc
    jc .x
    mov [rr_opt + bx], al
    inc byte [rr_opt + RRO_GEN]
    cmp byte [rr_optq], 0
    jne .x                      ; (CF = 0)
    inc byte [rr_optq]
    mov bl, [rr_nreq]
    xor bh, bh
    shl bx, 1
    mov word [rr_req + bx], 4 << 8
    inc byte [rr_nreq]
    clc
.x:
    ret

; -----------------------------------------------------------------------------
; THE OPTIONS FILE (REGULUS-SPEC 5.3): SYSTEM\APPDATA\REGULUS.CFG on the
; instance's own volume (SPEC.md 19.9, apps/os88data.inc - Clear Skies' shape,
; apps/skies/csset.inc): 'RRO', 1 and the RRO_NOPT option bytes. Read once in
; the entry proc; written after the bracket returns when RRSV_OPTSET changed
; one, never inside it (a real-mode bracket on kern_mega has no file write).
; A file of another size or magic leaves the defaults standing; a value out
; of range is clamped to 1. UI task only.
; -----------------------------------------------------------------------------
RR_OFSZ     equ 4 + RRO_NOPT
rr_oload:
    push ds
    pop es
    mov si, rr_ofile
    mov bx, rr_obuf
    mov cx, RR_OFSZ
    xor dx, dx
    call od_read
    jc .x
    or dx, dx
    jnz .x
    cmp ax, RR_OFSZ
    jne .x
    mov si, rr_obuf
    mov di, rr_omagic
    mov cx, 4
    repe cmpsb
    jne .x
    mov di, rr_opt
    mov cx, RRO_NOPT
.c:
    lodsb
    cmp al, 1
    jbe .s
    mov al, 1
.s:
    stosb
    loop .c
    mov byte [rr_opt + RRO_DEFS], 0
.x:
    ret
rr_osave:
    cmp byte [rr_opt + RRO_DIRTY], 0
    je .x
    mov byte [rr_opt + RRO_DIRTY], 0
    push ds
    pop es
    mov si, rr_omagic
    mov di, rr_obuf
    movsw
    movsw
    mov si, rr_opt
    mov cx, RRO_NOPT / 2
    rep movsw
    mov si, rr_ofile
    mov bx, rr_obuf
    mov cx, RR_OFSZ
    mov di, rr_oip
    call od_write
.x:
    ret

rr_sv_sndpoll:                  ; the service point from a module's long loop
    push bp                     ; (RR_SNDPOLL; REGULUS-SPEC 14.2). Slot S is a
    call rr_sndpt               ; leaf - SND never polls - so this nests once
    pop bp
    clc
    ret
rr_sv_page:                     ; AL = a display page (REGULUS-SPEC 8.3),
    push ax                     ; | RRP_NOW: no wait (SPEC.md 53.10.1)
    call OSAPI_FSX_PAGE
    pop ax
    jc .x
    test al, RRP_NOW
    jz .x                       ; (CF = 0: TEST's)
    cmp byte [rr_kind], VID_HERC ; a Hercules shows it at once; a CRTC at
    je .x                       ; the next retrace: RRSV_LATCH's to wait for
    call rr_clock
    mov [rr_lflip], ax
    mov [rr_lflip + 2], dx
    mov byte [rr_lpend], 1
    clc
.x:
    ret

; rr_sv_latch - the last RRP_NOW flip has LATCHED (REGULUS-SPEC 8.3): a CRTC
; takes a start address at the next vertical retrace, and until then the page
; left is still on the glass. Nothing tells us when that was, so the spine
; PREDICTS it: the retrace period (rr_vper, PIT counts, measured over
; RR_VMEAS retraces the first time it is asked) and one retrace's time
; (rr_vt) put the latch at the first retrace after the flip; if the clock is
; past it by RR_VMARGIN the page is ours, else FSXW_VSYNC - which returns as
; the retrace begins, the latch itself - and that retrace re-anchors rr_vt and
; refines the period over the whole span since the last. The prediction errs
; LATE (rr_vt is taken after the poll that saw the retrace), so it only ever
; waits when it need not, never the reverse; a span past RR_VSPAN x 64K
; counts (0.9 s) is not trusted and waits. A machine whose retrace is not a
; steady period (rr_vnone) waits every time - the flip's old cost
RR_VMEAS    equ 8               ; retraces the first measurement spans
RR_VMARGIN  equ 600             ; counts the prediction must be past (0.5 ms)
RR_VSPAN    equ 16              ; 64K counts the prediction may run from rr_vt
rr_sv_latch:
    cmp byte [rr_lpend], 0
    je .ok                      ; no flip pending
    mov byte [rr_lpend], 0
    cmp byte [rr_vnone], 0
    jne .wait
    mov cx, [rr_vper]
    or cx, cx
    jnz .pred
    jmp .meas                   ; no period yet
.pred:
    mov ax, [rr_lflip]          ; d = the flip less the anchor
    mov dx, [rr_lflip + 2]
    sub ax, [rr_vt]
    sbb dx, [rr_vt + 2]
    cmp dx, RR_VSPAN
    jae .wait                   ; too far: not trusted (and DIV's bound)
    div cx                      ; DX = d mod the period
    sub cx, dx                  ; CX = the flip to its retrace...
    add cx, RR_VMARGIN          ; ...and the margin
    call rr_clock               ; how long since the flip
    sub ax, [rr_lflip]
    sbb dx, [rr_lflip + 2]
    jnz .ok                     ; (64K counts and more: long past)
    cmp ax, cx
    jae .ok                     ; past it: latched
.wait:
    mov al, FSXW_VSYNC          ; not yet: the retrace that latches it
    call OSAPI_FSX_WAIT
    cmp byte [rr_vnone], 0
    jne .ok
    call rr_clock               ; THE ANCHOR, and the period refined over
    push ax                     ; the span since the last: k = the periods
    push dx                     ; in it, rounded, and span / k if that is
    sub ax, [rr_vt]             ; within 1/64 of the period we had
    sbb dx, [rr_vt + 2]
    cmp dx, RR_VSPAN
    jae .anc
    mov cx, [rr_vper]
    mov bx, ax                  ; (the span: DX:BX)
    mov si, dx
    mov di, cx
    shr di, 1
    add ax, di
    adc dx, 0
    div cx                      ; AX = k
    cmp ax, 2
    jb .anc
    xchg ax, cx                 ; CX = k
    mov ax, bx
    mov dx, si
    div cx                      ; AX = span / k
    mov dx, ax
    sub dx, [rr_vper]
    jns .ab
    neg dx
.ab:
    mov cl, 6
    mov bx, [rr_vper]
    shr bx, cl
    cmp dx, bx
    jae .anc
    mov [rr_vper], ax
.anc:
    pop dx
    pop ax
    mov [rr_vt], ax
    mov [rr_vt + 2], dx
.ok:
    clc
    ret
.meas:                          ; THE PERIOD: RR_VMEAS retraces, once a
    mov al, FSXW_VSYNC          ; bracket (a few tenths of a second)
    call OSAPI_FSX_WAIT
    call rr_clock
    push ax
    push dx
    mov al, FSXW_VSYNC
    mov cx, RR_VMEAS
.m:
    call OSAPI_FSX_WAIT         ; (AL = FSXW_VSYNC: every register kept)
    loop .m
    call rr_clock
    mov [rr_vt], ax
    mov [rr_vt + 2], dx
    pop cx
    pop bx
    sub ax, bx
    sbb dx, cx
    mov cx, RR_VMEAS
    cmp dx, cx
    jae .none
    div cx
    cmp ax, 8000                ; 6.7 .. 25 ms: a refresh. Anything else
    jb .none                    ; (a status port that never changes, which
    cmp ax, 30000               ; FSXW_VSYNC times out on) is no period
    ja .none
    mov [rr_vper], ax
    jmp short .ok
.none:
    mov byte [rr_vnone], 1
    jmp short .ok
rr_sv_segat:                    ; BX = a segment, CX = paragraphs -> AX: a
    mov dx, [bp - 14]           ; segment based there (REGULUS-SPEC 5.2) -
    mov ax, [bp - 12]           ; OSAPI_SEG's SEG_AT re-aiming our one window
    mov cx, [rr_pwin]           ; under kern_mega's protected mode, where a
    mov bl, SEG_AT              ; sum names another descriptor. Refused - a
    call OSAPI_SEG              ; real-mode kernel, or a real-mode bracket's
    jc .sum                     ; twin - the sum is ours (SPEC.md 50.6.11)
    or dx, dx
    stc
    jz .x                       ; no LDT entry free
    mov [rr_pwin], dx
    xchg ax, dx
    clc
.x:
    ret
.sum:
    add ax, dx
    clc
    ret

rr_sv_name:                     ; the caller's DS:SI name -> ours (the file
    push ds                     ; cells read a name in the CALLER's segment,
    pop es                      ; and to the kernel the caller is the spine)
    mov di, rr_fname
    mov si, [bp - 8]
    mov cx, 12
    push ds
    mov ds, [bp - 2]
    rep movsb
    pop ds
    mov byte [di], 0
    mov si, rr_fname
    mov es, [bp - 4]
    mov bx, [bp - 6]            ; ES:BX = the caller's ES:DI
    mov cx, [bp - 12]
    xor dx, dx
    ret
rr_sv_fread:
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    call rr_sv_name
    call OSAPI_FILE_READ        ; DX:AX = bytes read; CF=1 AX = FERR_*
    ret
rr_sv_fwrite:                   ; inside a REAL-MODE bracket on kern_mega the
    call rr_sv_name             ; kernel has no file write (REGULUS-SPEC 6.3):
    cmp byte [rr_dpm], 0        ; the request is kept - its bytes stay where
    je .now                     ; they are, in a slot or a shared segment -
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET  ; and written when the
    jz .now                     ; bracket returns (rr_dwrite). One is kept:
    test byte [rr_dbg + RRDB_FLAGS], RRDF_PM       ; a second replaces it
    jnz .now
    mov ax, es
    xor di, di
.f:
    cmp ax, [rr_segd + di]
    je .got
    inc di
    inc di
    cmp di, RR_NWORD * 2
    jb .f
    mov ax, FERR_NAME           ; not one of our segments
    stc
    ret
.got:
    mov [rr_dfidx], di
    mov [rr_dfoff], bx
    mov [rr_dfcnt], cx
    push ds
    pop es
    mov di, rr_dfname
    mov cx, 13
    rep movsb
    mov byte [rr_dfon], 1
    mov ax, RRSV_DEFER
    clc
    ret
.now:
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    call rr_sv_name
    call OSAPI_FILE_WRITE
    ret

; rr_dwrite - after the bracket: the write rr_sv_fwrite kept, through the
; segment word as it is now (the selector again), and a toast either way
rr_dwrite:
    cmp byte [rr_dfon], 0
    je .x
    mov byte [rr_dfon], 0
    mov bx, [rr_dfidx]
    mov es, [rr_segd + bx]
    mov bx, [rr_dfoff]
    mov cx, [rr_dfcnt]
    xor dx, dx
    mov si, rr_dfname
    call OSAPI_FILE_WRITE
    mov si, rr_t_dsav
    jnc .say
    mov si, rr_t_dbad
.say:
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
.x:
    ret
rr_sv_key:                      ; the oldest key rr_input queued for the
    xor ax, ax                  ; mode module, 0 none
    cmp [rr_kn], al
    je .x
    dec byte [rr_kn]
    mov ax, [rr_kq]
    push ds
    pop es
    mov si, rr_kq + 2
    mov di, rr_kq
    mov cx, RR_NKEY - 1
    rep movsw
.x:
    clc
    ret
rr_sv_info:                     ; the INFO record's offset (REGULUS-SPEC 5.2)
    mov ax, rr_info
    clc
    ret
rr_sv_setinp:                   ; BX = the input word for the rest of the tick
    mov ax, [bp - 14]
    mov [rr_inp], ax
    clc
    ret
rr_sv_modereq:
    mov ah, 2
    jmp rr_reqput
rr_sv_modreq:
    mov ah, 1
    jmp rr_reqput
rr_sv_tone:                     ; CF and AL (the owner generation) are
    mov ax, [bp - 14]           ; OSAPI_SND_TONE's, through rr_svc's pops: a
    mov cx, [bp - 12]           ; refusal (a higher priority sounding, or a
    mov dl, 0x40                ; real-mode bracket on kern_mega, whose table
    call OSAPI_SND_TONE         ; has no tone) reaches the module as CF=1
    ret

; --- SOUND (REGULUS-SPEC 14.1). What the machine has is asked at the DOOR
; (rr_sndprobe), the chip is claimed there by SND's INIT, and every write
; inside the bracket is OSAPI_DRV_CALL_AT - a door a real-mode bracket keeps
; when SOUND.DRV is carried low (rr_fsxl). The claim is released by the spine
; after the bracket whoever forgot, because FM verb 3 is not in the real-mode
; table: inside one SND's FMREL is refused and this one is not.
rr_sndprobe:
    mov byte [rr_sndf], RRSNI_TONE
    call OSAPI_SND_CAPS         ; a sound driver's FM bit...
    test ax, SND_CAP_FM
    jz .x
    mov bx, (DRVC_SOUND << 8) | SNDV_IDENT
    call OSAPI_DRV_CALL         ; ...SOUND.DRV's, verb 0 first (SPEC.md 20.11.1)
    jc .x
    cmp ax, SND_SIG
    jne .x
    mov al, SND_FM_INFO         ; ...and a chip: OPL2 or OPL3 (claims nothing)
    call OSAPI_SND_FM
    jc .x
    mov [rr_fmkind], al
    or byte [rr_sndf], RRSNI_FM
.x:
    ret
rr_sv_sndinfo:
    mov al, [rr_sndf]
    and al, ~RRSNI_SPKMUS & 0xFF
    mov bl, [rr_dbg + RRDB_MODE]
    xor bh, bh
    test byte [rr_modeflg + bx], RRMF_SPKMUS
    jz .n
    or al, RRSNI_SPKMUS
.n:
    mov ah, [rr_fmkind]
    clc
    ret
rr_sv_fmclaim:                  ; every melodic channel, OPL2 mode: 0..7
    test byte [rr_sndf], RRSNI_FMUP
    jnz .ok
    test byte [rr_sndf], RRSNI_FM
    stc
    jz .x
    mov al, SND_FM_CLAIM
    xor cl, cl
    call OSAPI_SND_FM
    jc .x
    or byte [rr_sndf], RRSNI_FMUP
.ok:
    mov al, [rr_sndf]
    clc
.x:
    ret
rr_fmoff:                       ; RRSV_FMREL, and the door's: FM verb 3 - all
    test byte [rr_sndf], RRSNI_FMUP  ; off, the chip given back
    jz .x
    mov al, 3
    call OSAPI_SND_FM
    jc .x
    and byte [rr_sndf], ~RRSNI_FMUP & 0xFF
.x:
    clc
    ret
rr_sv_sndwake:                  ; BL = an RRSEG_* (0FFh none), DI = an offset
    mov bl, [bp - 14]
    mov ax, 0FFFFh
    cmp bl, RR_NSEG
    jae .n
    xor bh, bh
    shl bx, 1
    lea ax, [bx + RR_NSLOT * 2]     ; ...as rr_segd's offset of its word
.n:
    mov [rr_swseg], ax
    mov ax, [bp - 6]
    mov [rr_swoff], ax
; rr_wakeptr - rr_wptr, the wake word's FAR POINTER, from the segment words
; as they are now (a real-mode bracket swaps them: REGULUS-SPEC 3 rule 4); no
; wake word is a zero of our own. Clobbers AX and BX
rr_wakeptr:
    mov bx, [rr_swseg]
    mov ax, [rr_sds]
    cmp bx, 0FFFFh
    je .z
    mov ax, [rr_segd + bx]
    mov bx, [rr_swoff]
    jmp short .p
.z:
    mov bx, rr_zero
.p:
    mov [rr_wptr], bx
    mov [rr_wptr + 2], ax
    clc
    ret
rr_sv_oplw:                     ; the caller's DS:SI, CX pairs: ES = its DS is
    mov ax, SNDE_NOCLAIM        ; what _AT hands the driver (SPEC.md 20.11.2)
    test byte [rr_sndf], RRSNI_FMUP
    stc
    jz .x
    mov es, [bp - 2]
    mov si, [bp - 8]
    mov cx, [bp - 12]
    mov bx, (DRVC_SOUND << 8) | SNDV_OPLW
    call OSAPI_DRV_CALL_AT
.x:
    ret
rr_sv_rand:                     ; a 16-bit LCG of the spine's own: COSMETIC,
    mov ax, 25173               ; and no kernel call, so it answers the same
    mul word [rr_seed]          ; in every kind of bracket
    add ax, 13849
    mov [rr_seed], ax
    clc
    ret
rr_sv_trace:
    mov ax, [bp - 14]
    mov [rr_dbg + RRDB_TRACE], ax
    clc
    ret
rr_sv_glyphs:                   ; the kernel's 8x8 glyphs for VID's text: a
    call OSAPI_FONT_GLYPHS      ; foreign mode may not draw (SPEC.md 53.7),
    cmp al, RR_GLYPH_FIRST      ; so they are copied before one is set.
    ja .no                      ; DX:SI = the table, AL..AH its codes
    cmp ah, RR_GLYPH_LAST
    jb .no
    mov cl, RR_GLYPH_FIRST
    sub cl, al
    xor ch, ch
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add si, cx
    mov es, [bp - 4]
    mov di, [bp - 6]            ; the caller's ES:DI
    mov cx, RR_GLYPH_BYTES / 2
    push ds
    mov ds, dx
    rep movsw
    pop ds
    clc
    ret
.no:
    stc
    ret
rr_sv_panic:
    mov [rr_dbg + RRDB_ERR], al
rr_sv_quit:
    mov byte [rr_quit], 1
    clc
    ret

%include "os88real.inc"
%include "os88pinto.inc"

; =============================================================================
; data
; =============================================================================
rr_tpl:
    dw 60, 60, 240, 72
    dw rr_title, rr_cls
    OS88_CLASS rr_cls, 0, PAINT, rr_paint, ONKEY, rr_onkey, ABOUT, rr_about
    OS88_MENUSET rr_menus, rr_title, rr_oncmd
        OS88_MENU rr_m_game, rr_m_items, 1
    OS88_MENUSET_END rr_menus
rr_m_items: dw rr_m_fly
rr_m_game:  db 'Game', 0
rr_m_fly:   db 'Fly', 0
rr_title:   db 'Regulus Run', 0

RR_TXTW     equ 26
RR_TXTN     equ 4
rr_help:
    db 'Regulus Run               ', 0
    db 'Enter, or Game - Fly      ', 0
    db 'Esc returns, F10 debugs   ', 0
    db 'F9 saves a flight (.RRC)  ', 0
rr_about_t:
    db 'Regulus Run               ', 0
    db 'A space combat game for   ', 0
    db 'os8088, in development.   ', 0
    db 'docs/REGULUS-SPEC.md      ', 0
%if ($ - rr_help) != 2 * RR_TXTN * (RR_TXTW + 1)
 %error "rr_help and rr_about_t are RR_TXTN lines of RR_TXTW cells each"
%endif

TOASTSTR rr_t_small, 'Needs kern_big or mega'
TOASTSTR rr_t_mod, 'A game module failed'
TOASTSTR rr_t_fsx, 'No full screen here'
TOASTSTR rr_t_dsav, 'Flight saved'
TOASTSTR rr_t_dbad, 'Flight not saved'

rr_ofile:   db 'REGULUS.CFG', 0 ; the options (rr_oload, rr_osave)
rr_omagic:  db 'RRO', 1
rr_oip:     db 0                ; os88data.inc's in-place stamp, REGULUS.CFG
%include "os88data.inc"
rr_fsxl:    db FSXL_DRV, DRVC_SOUND, FSXL_END   ; the bracket's list, FM held
rr_zero:    dw 0                ; the wake word when there is none
rr_opie:    db RRE_READ, RRE_FIT, RRE_READ, RRE_STREAM  ; by OPI_E_* - 1
rr_slotkb:
    db RRS_V_KB, RRS_W1_KB, RRS_W2_KB, RRS_M1_KB, RRS_S_KB, RRS_X1_KB, RRS_X2_KB

; rr_mapid - AL = a module id -> the one this machine loads for it: VID is VP
; on a VGA or an EGA that offers mode 0Dh (the door's rr_vp), VIDC where the
; CGA's R3DC draws, else itself (VIDH, Hercules); and R3D is the build for the
; adapter's format (the door's rr_r3id)
rr_mapid:
    cmp al, RRM_R3D
    je .r3
    cmp al, RRM_VID
    jne .x
    cmp byte [rr_vp], 0
    je .c
    mov al, RRM_VP
.x:
    ret
.c:
    cmp byte [rr_r3id], RRM_R3DC
    jne .x
    mov al, RRM_VIDC
    ret
.r3:
    mov al, [rr_r3id]
    ret

; rr_mine - AL = a directory id: ZF=1 when THIS machine loads it. A module
; with no alternate always; of slot V's two (VID, VP) and slot W2's four
; (R3D, R3DC, R3DP, R3DH) the one rr_mapid answers with. What the module cache
; holds (rr_cfill). A new alternate is a line in rr_mapid; a new SET of
; alternates one more first id here. Keeps AL
rr_mine:
    push ax
    mov ah, al                  ; AH = the id asked about
    cmp al, RRM_VP              ; an alternate is ours when its set's first
    je .vv                      ; id maps to it...
    cmp al, RRM_VIDC
    jne .v
.vv:
    mov al, RRM_VID
.v:
    cmp al, RRM_R3DC
    je .w
    cmp al, RRM_R3DH
    je .w
    cmp al, RRM_R3DP
    jne .m
.w:
    mov al, RRM_R3D
.m:
    call rr_mapid               ; ...and any other id maps to itself
    cmp al, ah
    pop ax
    ret

; THE MODULE DIRECTORY: db id, slot, the part's row. A new module is a line
; here, a row in the part table below, a --part in the Makefile's rule and a
; line in $(RRMODS) - REGULUS-SPEC 7 is the checklist.
rr_mdir:
    db RRM_VID, RRS_V,  RR_ROW_MOD + 0
    db RRM_R3D, RRS_W2, RR_ROW_MOD + 1
    db RRM_DBG, RRS_X1, RR_ROW_MOD + 2
    db RRM_FLT, RRS_W1, RR_ROW_MOD + 3
    db RRM_SND, RRS_S,  RR_ROW_MOD + 4
    db RRM_SHL, RRS_M1, RR_ROW_MOD + 5
    db RRM_VP,  RRS_V,  RR_ROW_MOD + 6
    db RRM_R3DC, RRS_W2, RR_ROW_MOD + 7
    db RRM_R3DP, RRS_W2, RR_ROW_MOD + 8
    db RRM_R3DH, RRS_W2, RR_ROW_MOD + 9
    db RRM_VIDC, RRS_V,  RR_ROW_MOD + 10
RR_NMOD     equ ($ - rr_mdir) / 3   ; (rr_cdir: a cache entry a row)
    db 0

; THE HELD KEYS: db a make scancode, dw its bit in the input word (RRIN_*)
rr_keys:
    db 0x50
    dw RRIN_PITCH_UP            ; Down arrow: the stick pulled back
    db 0x48
    dw RRIN_PITCH_DN            ; Up arrow
    db 0x4B
    dw RRIN_YAW_L
    db 0x4D
    dw RRIN_YAW_R
    db 0x10
    dw RRIN_ROLL_L              ; Q
    db 0x12
    dw RRIN_ROLL_R              ; E
    db 0x1E
    dw RRIN_THR_UP              ; A
    db 0x2C
    dw RRIN_THR_DN              ; Z
    db 0x39
    dw RRIN_FIRE1               ; Space
    db 0x1D
    dw RRIN_FIRE2               ; Ctrl
    db 0x2D
    dw RRIN_FIRE2               ; X
    db 0x0F
    dw RRIN_NEXT                ; Tab
    db 0x21
    dw RRIN_FLARE               ; F
    db 0

; THE MODE TABLE (REGULUS-SPEC 15): a row is RR_NSLOT occupants (0 = leave
; the slot as it is), the TICK stages and the FRAME stages, each a list of
; (slot, verb) ended by 0FFh. A stage whose slot is empty costs a compare.
; EVERY ROW NAMES EVERY MODULE A FLIGHT NEEDS, so the door's mode (the title)
; loads them all and no mode change reads the disk: a real-mode bracket on
; kern_mega refuses a load (6.3). Rows are RRMO_* (rrabi.inc).
rr_modetab: dw rr_mtitle, rr_msetup, rr_mflight, rr_mresult, rr_mdemo
%if ($ - rr_modetab) != RR_NMODE * 2
 %error "rr_modetab: one row per RRMO_*"
%endif
RRMF_SPKMUS equ 1               ; the speaker may play music (RRSNI_SPKMUS)
RRMF_KEYS   equ 2               ; the keys, Esc too, go to M1 (RRSV_KEY)
RRMF_VSET   equ 4               ; entered inside the bracket: the video mode
                                ; is set afresh and VID draws its cockpit
rr_modeflg:                     ; by mode row
    db RRMF_SPKMUS | RRMF_KEYS  ; title
    db RRMF_SPKMUS | RRMF_KEYS  ; setup
    db RRMF_KEYS | RRMF_VSET    ; flight
    db RRMF_SPKMUS | RRMF_KEYS  ; result
    db RRMF_KEYS | RRMF_VSET    ; the demo
%macro RR_ALL 0                 ; the occupants: everything, in every row
    db RRM_VID, RRM_FLT, RRM_R3D, RRM_SHL, RRM_SND, 0, 0
%endmacro
rr_mtitle:                      ; the title and the setup: SHL hands R3D a
rr_msetup:                      ; ship to turn and draws its own screen
    RR_ALL
    db 0FFh
    db RRS_M1, RRV_M_FRAME
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_PRESENT
    db 0FFh
rr_mflight:                     ; the fight: the simulation, the renderer,
    RR_ALL                      ; VID and its cockpit; SHL watches the keys,
    db RRS_W1, RRV_W1_TICK      ; the result and the black box
    db 0FFh
    db RRS_W1, RRV_W1_FRAME
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_HUD         ; (before the present: on a mode that flips
    db RRS_V, RRV_V_PRESENT     ; it draws the hidden page, shown with the
    db RRS_M1, RRV_M_FRAME      ; frame, never the page just left - 8.3)
    db 0FFh
rr_mresult:                     ; the result: the view frozen, SHL's text
    RR_ALL
    db 0FFh
    db RRS_M1, RRV_M_FRAME
    db 0FFh
rr_mdemo:                       ; the attract demo: a fight whose inputs SHL
    RR_ALL                      ; plays from a recording (RRSV_SETINP)
    db RRS_M1, RRV_M_TICK
    db RRS_W1, RRV_W1_TICK
    db 0FFh
    db RRS_W1, RRV_W1_FRAME
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_HUD         ; (before the present: on a mode that flips
    db RRS_V, RRV_V_PRESENT     ; it draws the hidden page, shown with the
    db RRS_M1, RRV_M_FRAME      ; frame, never the page just left - 8.3)
    db 0FFh

; os88real.inc's list: every word below that holds a segment, and its bank
rr_rlist:
%assign rr_i 0
%rep RR_NWORD
    dw rr_segd + rr_i * 2
 %assign rr_i rr_i + 1
%endrep
%assign rr_i 0
%rep RR_NSLOT
    dw rr_segc + rr_i * 2
 %assign rr_i rr_i + 1
%endrep
    dw 0
rr_rlist_bank:
    times RR_NWORD + RR_NSLOT dw 0

; THE PART TABLE (SPEC.md 20.12). The carve is the slots and the shared
; segments - all scratch, so launch reads no part at all and a refusal costs
; no disk - and every module is a lazy row the spine reads for itself.
    OS88_PARTS_BEGIN RR_ROW_MOD + 11
      OS88_PART OP_SEG, OP_ZERO, RRS_V_KB           ; 0  slot V
      OS88_PART OP_SEG, OP_ZERO, RRS_W1_KB          ; 1  slot W1
      OS88_PART OP_SEG, OP_ZERO, RRS_W2_KB          ; 2  slot W2
      OS88_PART OP_SEG, OP_ZERO, RRS_M1_KB          ; 3  slot M1
      OS88_PART OP_SEG, OP_ZERO, RRS_S_KB           ; 4  slot S
      OS88_PART OP_SEG, OP_ZERO, RRS_X1_KB          ; 5  slot X1
      OS88_PART OP_SEG, OP_ZERO, RRS_X2_KB          ; 6  slot X2
      OS88_PART OP_ASSET, OP_ZERO, RR_STATE_KB      ; 7  STATE
      OS88_PART OP_ASSET, OP_ZERO, RR_SCENE_KB      ; 8  SCENE
      OS88_PART OP_ASSET, OP_ZERO, RR_COMPOSE_KB    ; 9  COMPOSE
      OS88_PART OP_ASSET, OP_ZERO, RR_TABLES_KB     ; 10 TABLES
      OS88_PART OP_ASSET, OP_ZERO, RR_MODELS_KB     ; 11 MODELS
      OS88_PART OP_ASSET, OP_ZERO, RR_CACHE_KB      ; 12 the module cache
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 13 build/rrvid.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 14 build/rr3dh.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 15 build/rrdbg.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 16 build/rrflt.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 17 build/rrsnd.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 18 build/rrshl.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 19 build/rrvp.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 20 build/rr3dc.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 21 build/rr3dp.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 22 build/rr3dk.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; 23 build/rrvidc.bin
    OS88_PARTS_END

; --- bss: the parts standard's words first, ours after them ------------------
%assign RR_BSSN OP_BSS
%macro RRVAR 2
%1 equ os88_image_end + RR_BSSN
 %assign RR_BSSN RR_BSSN + (%2)
%endmacro
RR_NREQ     equ 4
RR_NKEY     equ 8               ; keys a frame may queue for the mode module
RRVAR rr_win, 2
RRVAR rr_abon, 1
RRVAR rr_hookon, 1              ; the hook counts only while this is set
RRVAR rr_quit, 1
RRVAR rr_n, 1                   ; ticks left of this frame's catch-up
RRVAR rr_periods, 2             ; rate periods the hook has counted
RRVAR rr_sskip, 2               ; the sound's periods since SERVICE's last call
RRVAR rr_stk, 2                 ; ...and the simulation's tick at that call
RRVAR rr_ssleep, 2              ; ...the ones it said it may sleep through
RRVAR rr_swseg, 2               ; its WAKE WORD: rr_segd's offset of the
RRVAR rr_swoff, 2               ;   segment (0FFFFh none), the word's offset
RRVAR rr_wptr, 4                ; ...and as a far pointer (rr_wakeptr)
RRVAR rr_info, RRI_SIZE         ; THE INFO RECORD (RRSV_INFO): the door's
rr_sndf     equ rr_info + RRI_SND   ; RRSNI_*: what sound there is, the claim
rr_fmkind   equ rr_info + RRI_FM    ; SND_OPL2 / SND_OPL3
RRVAR rr_clk, 2                 ; the rate hook's periods, for rr_clock
RRVAR rr_tout, 4                ; the clock when X1's last tap returned
RRVAR rr_tnow, 4                ; ...and when this one was called
RRVAR rr_tsnd, 2                ; the sound service's counts since that
RRVAR rr_ts0, 2                 ; ...and the clock's low word as one began
RRVAR rr_inp, 2                 ; the tick's input word
RRVAR rr_kn, 1                  ; keys queued for the mode module (RRSV_KEY)
RRVAR rr_kq, RR_NKEY * 2
RRVAR rr_dpm, 1                 ; the door ran protected (kern_mega)
RRVAR rr_dfon, 1                ; a write kept for the bracket's exit...
RRVAR rr_dfidx, 2               ; ...rr_segd's offset of its segment word
RRVAR rr_dfoff, 2
RRVAR rr_dfcnt, 2
RRVAR rr_dfname, 13
RRVAR rr_scs, 2                 ; our own code and data segments, as we run
RRVAR rr_sds, 2
RRVAR rr_segd, RR_NWORD * 2     ; data segments: the slots, then the shared
RRVAR rr_segc, RR_NSLOT * 2     ; the slots' code selectors
RRVAR rr_slnv, RR_NSLOT * 2     ; per slot: db verbs (0 = empty), db id
RRVAR rr_slctx, RR_NSLOT * 2    ; ...and its context block's offset
RRVAR rr_geom, RRG_SIZE         ; the adapter geometry record, the master
RRVAR rr_gen, 1
RRVAR rr_cross, 1               ; boundary crossings this frame
RRVAR rr_tapn, 1
RRVAR rr_mi, 1
RRVAR rr_nreq, 1
RRVAR rr_reqi, 1
RRVAR rr_ld_id, 1
RRVAR rr_ld_slot, 2             ; db the slot, db the part's row
RRVAR rr_ld_cap, 2
RRVAR rr_tapv, 2
RRVAR rr_lp, 2
RRVAR rr_mrow, 2
RRVAR rr_ltick, 2
RRVAR rr_lframe, 2
RRVAR rr_vtry, 2
RRVAR rr_caps, 2
RRVAR rr_vp, 1                  ; slot V is VP (a VGA or an EGA: rr_mapid)
RRVAR rr_r3id, 1                ; slot W2's R3D build, by format (rr_mapid)
RRVAR rr_pwin, 2                ; RRSV_SEGAT's window (kern_mega PM), 0 none
RRVAR rr_lflip, 4               ; RRSV_LATCH: the clock at the last RRP_NOW
RRVAR rr_vt, 4                  ; flip, a retrace's (the anchor), the period
RRVAR rr_vper, 2                ; (0 not measured), none to be had, and a
RRVAR rr_vnone, 1               ; flip pending
RRVAR rr_lpend, 1
RRVAR rr_cfor, 1                ; the cache was filled for this rr_r3id; 0 empty
RRVAR rr_cdir, RR_NMOD * 4      ; per rr_mdir row: dw its paragraph in the
                                ; cache (0FFFFh not held), dw its length
RRVAR rr_kind, 2
RRVAR rr_seed, 2
RRVAR rr_req, (RR_NREQ + 1) * 2   ; (and rr_optset's one, 5.4)
RRVAR rr_optq, 1                ; an options request is queued
RRVAR rr_fsi, FSI_SIZE
RRVAR rr_fname, 13
RRVAR rr_kmap, KEYMAP_BYTES     ; OSAPI_KEY_MAP's answer, a tick at a time
RRVAR rr_obuf, RR_OFSZ          ; the options file, read or about to be written
    OS88_BSS RR_BSSN
    OS88_IMAGE_END
%if (OS88_IMAGE_SIZE + OS88_BSS_SIZE) > RR_SPINE_MAX
 %error "THE SPINE IS OVER ITS 12KB BUDGET (RR_SPINE_MAX): it holds nothing game-specific - move the routine to a module (docs/REGULUS-SPEC.md 2)"
%endif
