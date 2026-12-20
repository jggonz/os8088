; =============================================================================
; os8088 - SAVER.DRV: the animated screen saver (SPEC.md 79)
;
; Eight modes - a spinning cube that bounces, a starfield, geometric shapes
; that draw and erase themselves, sea life, flying coffee machines, rain,
; wind and rain, and digital rain - plus the settings window behind the
; Control Panel's Screen Saver button.
;
; THIS IS AN OVERLAY, NOT A DRIVER (SPEC.md 79.2, 41.12, 52.11). It has a
; driver's header, a driver's org 0, a driver's three-byte dispatcher and a
; driver's one-claim load - and class DRVC_OVL, which the kernel deliberately
; does not know: no row in drv_tab, no publication slot, no Drivers-page tick,
; no SYSTEM.CFG bit and no Control Panel page of its own. XMEM.DRV is the
; precedent and, like it, OUR OWNER IS THE KERNEL: blank.inc reads this file
; when the idle period runs out and frees it when the session ends.
;
; WHY AN OVERLAY AND NOT AN ON-DEMAND MODULE (SPEC.md 2.8). A module is the
; kernel's own code cut out of the kernel binary, and its DATA has to stay in
; `.text` - which is the kernel's 64KB segment and, at the time this was
; written, a rung with 20 bytes left in it (docs/KERNEL-MEMORY.md). A screen
; saver is almost entirely data: a 256-byte sine table, four mode state
; blocks, eleven strings and two vertex lists. An overlay owns a segment, so
; every byte of that is on the floppy and none of it is in the kernel. What
; the kernel keeps is 113 bytes of `.text`, and 26 of those are the row and
; the file name.
;
; WHAT A MODE OWES (SPEC.md 79.5), and all four of these are the difference
; between a screen saver and a demo:
;
;   1. **It must not favour a part of the screen.** That is the whole feature:
;      a phosphor is burned by a bright thing that does not move. So the cube
;      bounces, the starfield's origin drifts, a shape is placed at a fresh
;      random centre every time, and a fish that swims off one edge comes back
;      at a new height on the other.
;   2. **It is priced in CALLS, not pixels** (PERFORMANCE.md): ~756us of fixed
;      cost per `gfx_*` call on the 4.77MHz 8088 this targets, so a frame is
;      budgeted at 20-50 calls and each mode says what its own frame costs.
;   3. **It erases what it drew and nothing else.** The ground is black, and
;      the only thing that ever repaints the desktop is the kernel on the way
;      out (ss_stop_x), so a mode that leaves litter leaves it for minutes.
;   4. **It reads on ONE BIT PER PIXEL** (SPEC.md 39.4). Everything below
;      picks its pens out of sv_inks, which has a colour column and a mono
;      column, because indices 1..6 all round to BLACK on a Hercules and a
;      blue starfield there is a blank screen with a bug report behind it.
;
; REGISTERS: sv_entry preserves everything but AX and the flags (SPEC.md
; 79.3), so the kernel's own glue does not have to.
; =============================================================================

%define OS88_DRV_HIGHOK          ; kern_mega may run this image above 1MB
                                ; (KERN-MEGA-PLAN item 82: no paragraph
                                ; arithmetic on its own segment, no BIOS or
                                ; DMA buffer in it)
%include "os88drv.inc"

SV_ABI_VER  equ 1               ; the private interface blank.inc was built
                                ; against; the kernel does not check it today,
                                ; the header carries it, and the day the verbs
                                ; change is the day it starts being read

    OS88_OVERLAY 'SAVER', SV_ABI_VER, sv_entry

; --- the verbs, MIRRORED IN kernel/blank.inc ---------------------------------
; AL on the far call into sv_entry, drv_call's own contract. There is no
; linker here, so the two spellings are two constants: tests/unit/t_mirror.py
; scans both files and is the only thing that can notice them drifting.
SSV_START   equ 0
SSV_FRAME   equ 1
SSV_STOP    equ 2
SSV_CFG     equ 3
SSV_BUSY    equ 4

; ...and the settings block the kernel hands us in SI, read through ES
; (SPEC.md 79.7). MIRRORED the same way and for the same reason.
SS_P_MODES  equ 0               ; db: bit per mode, and 0 means "just blank it"
SS_P_SECS   equ 1               ; db: seconds one mode runs
SS_P_MINS   equ 2               ; db: minutes of idle before any of it starts
SS_P_POST   equ 3               ; db: we changed the three above; the UI task
                                ; owes them a re-derive and a SYSTEM.CFG mark
SS_P_IDLE   equ 4               ; dw: the DERIVED idle period, in ticks. The
                                ; Test button writes 1 here (SPEC.md 79.7) and
                                ; the post at the end of the test is what puts
                                ; the real one back

SS_M_CUBE   equ 1
SS_M_STARS  equ 2
SS_M_SHAPES equ 4
SS_M_FISH   equ 8
SS_M_COFFEE equ 16
SS_M_RAIN   equ 32
SS_M_WIND   equ 64
SS_M_MATRIX equ 128
SS_M_ALL    equ 255
SS_NMODE    equ 8

; --- the modes, as an index rather than a bit --------------------------------
SV_CUBE     equ 0
SV_STARS    equ 1
SV_SHAPES   equ 2
SV_FISH     equ 3
SV_COFFEE   equ 4
SV_RAIN     equ 5
SV_WIND     equ 6
SV_MATRIX   equ 7
SV_NONE     equ 0FFh

; --- logical inks (rule 4 in the header) -------------------------------------
SV_GROUND   equ 0               ; what an erase writes, and it is black on
                                ; every adapter: a screen saver whose ground
                                ; is not the darkest thing available is a
                                ; screen saver that burns the phosphor evenly
SV_MAIN     equ 1
SV_DIM      equ 2
SV_HOT      equ 3

SV_FTICK    equ 1               ; ticks between frames, per mode (sv_ival)
SV_MINSEC   equ 2               ; seconds a mode runs, clamped: a zero from a
SV_MAXSEC   equ 250             ; corrupt settings file would re-pick a mode
                                ; on every frame and never draw one

SV_MINW     equ 320             ; the screen a mode assumes it has at least.
SV_MINH     equ 128             ; Every margin below is subtracted from the
                                ; live width and height, and an UNSIGNED bound
                                ; that went negative would put a shape a
                                ; thousand pixels off the glass

; =============================================================================
; sv_entry - the one door (SPEC.md 79.3)
; in:  AL = SSV_*, DS = CS, ES = KERNEL_SEG, SS = LOW_SEG
; out: CF as the verb documents; every register but AX preserved
;
; The pops are what make the ABI's promise true, and `pop` touches no flag, so
; the CF a verb answers in survives all seven of them. That is the same
; property SPEC.md 20.3's API cell is built on.
; =============================================================================
sv_entry:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    call sv_disp
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; THE VERBS ARE ORDERED BY THEIR NUMBERS, so one compare against SSV_FRAME
; answers three of them (driver size pass 1): equal is the frame, BELOW is
; SSV_START (0), and the compare against SSV_CFG then splits SSV_STOP (2, below
; it) from SSV_CFG itself. The frame is not a jump at all - sv_do_frame is the
; FALL-THROUGH, which is the one verb that arrives on every UI pass.
sv_disp:
    cmp al, SSV_FRAME           ; FIRST: it is the one that arrives on every
    jne sv_disp_x               ; pass, and the other four twice a session

; -----------------------------------------------------------------------------
; sv_do_frame - one frame, IF one is due (SPEC.md 79.5)
;
; THE CLOCK IS OURS, which is why this verb exists rather than the kernel
; carrying a deadline: blk_pass calls it on every UI pass - hundreds of times
; a second - and all but one in every dozen return from the compare below.
; A mode that wants to run at half rate says so in [sv_ival] and nothing in
; the kernel has to know.
;
; The deadline is ADVANCED BY THE INTERVAL and not re-anchored to now, so a
; mode keeps its rate rather than drifting slower every frame - and it is
; re-anchored when the machine falls more than SV_LAG behind, which is
; arkanoid's rule (SPEC.md 44) and stops a long stall being repaid as a burst
; of frames nobody saw.
;
; **AND IT ANSWERS CF = 1 WHEN THE NEXT ONE IS ALREADY DUE** (SPEC.md 79.5.7),
; which is the whole of what this verb owes a kernel whose UI task BLOCKS
; (SPEC.md 8.1.2). `task_sleep(1)` parks until [ticks] reaches the value it
; holds AT THE CALL, so a frame that has already run into the next tick is
; followed by a sleep through the whole of the one after it - and a mode
; polled once a pass therefore gets 18.2/(floor(work/54.9ms) + 1) frames a
; second, 18.2 while it fits a tick and 9.1 the moment it does not, with
; nothing in between.
;
; Sea life is the one mode that sits on the boundary: a pass with one of its
; frames in it costs 50-106ms against a 54.9ms tick, depending on how many
; swimmers were born at scale 2 and how many are at a screen edge - so it
; lands either side and the mode measured 12.0 fps SWINGING between 9.2 and
; 17.8, with 37.2% of the machine halted, asleep with a frame already overdue.
; The other three sat on 18.2 throughout, which is why one mode was reported
; and not four.
;
; Nothing is done about the COST here: an expensive sea still draws at what it
; costs. What goes away is the step down to the divisor below it.
;
; The answer reaches the kernel because nothing on the way writes a flag: the
; seven pops in sv_entry (SPEC.md 79.3) and ssf_frame's retf both leave CF
; alone, which is the property SPEC.md 20.3's API cell is built on.
;
; THE DEADLINE'S TWO ARMS SHARE ONE ADD (driver size pass 1): CX starts as
; now, which is the re-anchor, and is replaced by the old deadline when the
; machine is keeping up - so the only jump is the one the rare arm takes.
; -----------------------------------------------------------------------------
SV_LAG      equ 4

sv_do_frame:
    call OSAPI_GET_TICKS        ; AX = [ticks]
    mov bx, ax
    sub ax, [sv_due]            ; modular: negative until the deadline passes
    js .idle
    mov cx, bx                  ; the re-anchor: from NOW...
    cmp ax, SV_LAG
    ja .anchor
    mov cx, [sv_due]            ; ...or, keeping up, from the deadline missed
.anchor:
    add cl, [sv_ival]
    adc ch, 0
    mov [sv_due], cx
    mov ax, bx                  ; ...and has this mode had its turn?
    sub ax, [sv_mt]
    cmp ax, [sv_mdue]
    jb .draw
    mov bx, [sv_pub]            ; ONE mode ticked: leave it alone (79.5.3).
    mov al, [es:bx + SS_P_MODES]    ; `Change every` is how often to change to
%if SS_M_ALL != 0FFh            ; (every bit a mode: no mask, the test below
    and al, SS_M_ALL            ; sets the flags) a DIFFERENT mode, and with
%endif                          ; one ticked there
    mov ah, al                  ; is none: the pick would land on the same
    dec ah                      ; is none: the pick would land on the same
    test al, ah                 ; mode and re-init it, which clears the screen
    jz .draw                    ; and starts the picture again - a visible
                                ; reset every thirty seconds for nothing.
                                ; `x & (x - 1)` is zero for zero bits and for
                                ; one, which is the whole test, and zero ticked
                                ; cannot start a session at all (ss_start_x
                                ; refuses it), so the two answers it folds
                                ; together never both arise. It was sv_lone, a
                                ; routine with this one caller
    call OSAPI_GFX_LOCK
    call sv_pick
    call OSAPI_GFX_UNLOCK
.idle:
    clc
    ret
.draw:
    call OSAPI_GFX_LOCK
    push ds                     ; ES = OURS for the whole frame (see sv_pick:
    pop es                      ; a step owes ES nothing, sv_entry restores it)
    mov bl, [sv_mode]           ; the running mode's frame. sv_step was a
    mov bh, 0                   ; routine of its own with this one caller; the
    shl bx, 1                   ; label stays, alone on its line, because
                                ; tests/fishfit.py and tests/fishedge.py find
                                ; it in a listing and break on it once a frame
sv_step:
    call [bx + sv_stepp]
    call OSAPI_GFX_UNLOCK
    call OSAPI_GET_TICKS        ; ...and RE-READ the clock: the frame above is
    sub ax, [sv_due]            ; the thing that may have spent a whole tick,
    js sv_do_frame.idle         ; so the answer is worthless taken before it
    stc                         ; the next frame is already late: SAY SO, and
    ret                         ; the UI task goes round instead of sleeping

; --- ...and the other four ----------------------------------------------------
sv_disp_x:
    jb sv_do_start              ; below SSV_FRAME is SSV_START
    cmp al, SSV_CFG
    jb sv_do_stop               ; between them is SSV_STOP
    je sv_do_cfg
    cmp al, SSV_BUSY
    je sv_do_busy
    stc                         ; a verb from a kernel we were not built with
    ret

; -----------------------------------------------------------------------------
; sv_do_busy - may our image be freed? (SPEC.md 79.8)
; out: CF = 1 = no
;
; The settings window's W_PAINT is a near pointer INTO THIS SEGMENT, so an
; image freed under it is a paint into whatever claims that memory next. The
; kernel asks; we never volunteer, because the call in which we said "I have
; finished" would be answered by freeing the code it has to return into
; (SPEC.md 52.11.7's rule, one overlay over).
;
; `neg` sets CF exactly when its operand is not zero, which IS the answer;
; AX is the one register sv_entry does not preserve.
; -----------------------------------------------------------------------------
sv_do_busy:
    mov ax, [sv_win]
    neg ax
    ret

; -----------------------------------------------------------------------------
; sv_do_stop - the session is over (SPEC.md 79.6)
;
; NOTHING IS ERASED AND NOTHING IS PUT BACK. ss_stop_x repaints the whole
; desktop the moment this returns, so an erase here would be pixels written
; twice - PERFORMANCE.md rule 2, in the one place where the second writer is
; in another module and cannot be seen from this one.
;
; What it DOES do is forget the frame on the glass, so a session that starts
; again does not try to erase a cube the desktop is now standing on.
;
; (It sits ABOVE sv_do_start so sv_disp_x's `jb` reaches it short.)
; -----------------------------------------------------------------------------
sv_do_stop:
    mov byte [sv_mode], SV_NONE
    call sv_cf_vfree
    mov al, 0                   ; A TEST ENDED, so the kernel is owed the post
    xchg al, [sc_testing]       ; the Test button deliberately did not raise
    or al, al                   ; (SPEC.md 79.7): it re-derives [ss_idle] from
    jz .out                     ; [ss_mins] - putting the real period back,
    mov bx, [sv_pub]            ; including the 0 that means off - and marks
    or bx, bx                   ; SYSTEM.CFG owed for the settings Test applied.
    jz .out                     ; The xchg reads the flag and clears it in one
    mov byte [es:bx + SS_P_POST], 1
.out:
    clc
    ret

; -----------------------------------------------------------------------------
; sv_do_start - a session begins (SPEC.md 79.1)
; in:  SI = the settings block's offset in KERNEL_SEG; THE GFX LOCK IS HELD
; out: CF = 0 we have the screen; CF = 1 the kernel should blank the signal
;
; **THE KERNEL HOLDS THE LOCK ACROSS THIS ONE**, which is SSV_CFG's rule and
; not SSV_FRAME's, and the reason is on the kernel's side: ss_start_x has just
; READ THIS IMAGE OFF A FLOPPY, and a file read arms the menu bar's progress
; widget (SPEC.md 12.8) with only gfx_unlock able to take it down again
; (SPEC.md 12.8.3, "nothing anywhere has to call fpg_finish and nothing may").
; So the read had to be made inside a hold.
;
; **AND THAT IS WHY THE FIRST THING HERE IS AN UNLOCK.** fpg_finish does not
; merely disarm: it PAINTS THE WIDGET'S 80-PIXEL SPAN BACK in the bar's own
; ground and re-letters the text band, and it does that at the END of the
; hold. Clear the screen inside the same hold and the restore lands on a black
; screen a moment later - measured on a 5150-class machine, a WHITE BLOCK 80
; pixels wide sat in the menu bar for the whole session, drawn over and around
; by every mode. So the hold the READ was made in is ended here, over the
; desktop that is still intact, and a fresh one is taken for the clear.
;
; The kernel released nothing and expects the lock back, which is why this is
; an unlock/lock PAIR and not a plain unlock. What it can cost is one
; scheduling window: SPEC.md 7.3 makes a task that unlocks and re-locks inside
; one slice yield to a waiter, which on the UI task is ordinary and free.
;
; It can still refuse - a machine whose adapter reports a screen we cannot
; draw on - and a refusal here is the blanker, silently.
; -----------------------------------------------------------------------------
sv_do_start:
    mov [sv_pub], si
    call OSAPI_VIDEO            ; AX = w, BX = h, DH = bits per pixel
    mov [sv_w], ax
    mov [sv_h], bx
    cmp dh, 2                   ; SPEC.md 39.4: one bit per pixel, so every
    sbb cl, cl                  ; ink comes out of the second column: CL = 4
    and cl, 4                   ; on 1bpp (DH = 1, the one depth below 2)
    mov [sv_monoff], cl
    xor di, di                  ; SPEC.md 79.5.10: Hercules right-edge strip
%ifndef NOHEDGE
    or cl, cl                   ; 1bpp AND 720 across (no other adapter in §39)
    jz .nohedge
    cmp ax, 720
    jne .nohedge
    mov di, 720 - SV_HEDGE
.nohedge:
%endif
    mov [sv_hlim], di
    or di, di                   ; ...and the right edge every mode's own picks
    jnz .rw                     ; stop at, in pixels and in byte columns: the
    mov di, ax                  ; strip's or the screen's (rain's lanes, the
.rw:                            ; digital rain's columns, coffee's respawns)
    mov [sv_rw], di
    mov dx, di
    shr dx, 1
    shr dx, 1
    shr dx, 1
    mov [sv_ncol], dl
    cmp ax, SV_MINW             ; a screen nothing can be drawn on. No adapter
    jb .no                      ; SPEC.md 39 knows is anywhere near it - the
    cmp bx, SV_MINH             ; smallest is CGA's 640x200 - and it is two
    jb .no                      ; compares that stop every `sub cx, margin`
                                ; below from going NEGATIVE and arriving at
                                ; sv_rndn as a bound of 65,000
    or cl, cl                   ; SPEC.md 79.5.12: optional 16-colour VGA art
    jnz .novga                  ; read under the kernel's hold before unlock
    test byte [es:si + SS_P_MODES], SS_M_COFFEE
    jz .novga
    xor ax, ax                  ; probe 4-plane OSAPI_GFX_BLITP (VGA/EGA only)
    xor bx, bx
    mov cx, 8
    mov dx, 1
    mov di, 8000h
    call OSAPI_GFX_BLITP
    jc .novga
    call sv_cf_vload
.novga:
    call OSAPI_GFX_UNLOCK       ; the READ's hold ends HERE, over a desktop
    call OSAPI_GFX_LOCK         ; that is still on the glass - see the header

    mov si, sv_sintab + 129     ; THE SINE TABLE'S OTHER THREE QUARTERS, out of
    mov di, sv_sintab + 255     ; the first (see sv_sintab): t[128-i] = t[i]
.sin:                           ; and t[128+i] = t[256-i] = -t[i], i = 1..64.
    mov al, [si - 128]          ; SI walks t[128+i] up and DI t[256-i] down,
    mov [di - 128], al          ; so each reaches its other quarter as -128,
    neg al                      ; which is a byte displacement. Every start,
    mov [si], al                ; because it is ~4,500 cycles once a session
    mov [di], al                ; and a flag saying "done" would be bytes of
    inc si                      ; its own; and before sv_pick, which is the
    dec di                      ; first thing that can read it (a shape's
    cmp si, di                  ; attitude). The settings window never does
    jbe .sin

    call OSAPI_GET_TICKS        ; the RNG is seeded from the CLOCK, so two
    call OSAPI_SRAND            ; sessions on one machine do not run the same
                                ; shapes past the same fish
    mov byte [sv_mode], SV_NONE
    call sv_pick                ; ...which clears the screen and inits a mode,
    CLC_OR_STC .no              ; under the lock the kernel is already holding
    ret

; -----------------------------------------------------------------------------
; sv_pick - choose a mode and start it (SPEC.md 79.5)
; in:  the gfx lock is HELD (or we are inside SSV_START, which takes it)
; out: nothing; CLOBBERS every register but DS and ES
;
; THE MODE PROCS DO NOT BANK REGISTERS, and neither does sv_pick: its only
; callers are sv_do_start and sv_do_frame, which return
; straight to sv_entry - and sv_entry already banks every register the
; overlay contract preserves (SPEC.md 79.3). Each mode's init and step used to
; push and pop four to seven of them again, inside that, for nobody: 108
; bytes, and six or seven pairs off every frame. NOR DO THEY OWE ES (driver
; size pass 3): this routine reads the settings block BEFORE the init and
; then hands it ES = DS, sv_do_frame does the same before every step, and
; nothing after either reads the kernel's segment through ES - sv_entry puts
; it back. A mode that points ES elsewhere (the coffee art) need not restore
; it. Seven modes each banked and reloaded it around a band of their own.
;
; **IT NEVER PICKS THE ONE ALREADY RUNNING WHEN THERE IS ANOTHER**, which is
; not a nicety: with two modes ticked a fair coin repeats about half the time,
; and a "screen saver that changes every thirty seconds" that visibly does
; nothing every other change reads as broken. With ONE mode ticked it still
; answers that mode - the walk finds it - which is what the FIRST pick of a
; session needs; every pick after that is refused by sv_do_frame, so a
; single-mode session is not restarted every n seconds (SPEC.md 79.5.3).
;
; The walk is a rotation and not a retry loop: start one past the current mode
; and take the first ticked one after n random steps. That terminates, which a
; "pick at random until it is different" cannot promise on a machine whose RNG
; has just been seeded with the same tick twice.
; -----------------------------------------------------------------------------
sv_pick:
    mov bx, [sv_pub]            ; DL = ticked modes, masked to known bits
    mov dl, [es:bx + SS_P_MODES]
%if SS_M_ALL != 0FFh
    and dl, SS_M_ALL
%else
    or dl, dl                   ; (every bit a mode: nothing to mask)
%endif
    jz .fb
    mov al, [sv_mode]           ; never repeat the running mode when another
    cmp al, SV_NONE             ; is ticked (SPEC.md 79.5)
    je .cnt0
    mov ah, dl
    dec ah
    test dl, ah
    jz .cnt0
    mov cl, al
    mov bl, 1
    shl bl, cl
    xor dl, bl
.cnt0:
    xor cx, cx                  ; CX = popcount(DL)
    mov bl, dl
.cnt:
    shr bl, 1
    adc cl, ch                  ; CH is 0: adds CF
    or bl, bl
    jnz .cnt
    push dx                     ; sv_rndn's `mul cx` clobbers DX!
    call sv_rndn                ; AX = 0..CX-1 -> pick (AX+1)-th set bit
    pop dx
    xchg ax, cx
    inc cx
    xor al, al
.walk:
    shr dl, 1
    jnc .nx
    loop .nx
    jmp short .got
.nx:
    inc al
    cmp al, SS_NMODE
    jb .walk
.fb:
    xor al, al
.got:
    mov [sv_mode], al
    cbw                         ; AL is 0..7: AX = the mode, BX its table index
    add ax, ax
    push ax
    mov byte [sv_ival], SV_FTICK

    mov bx, [sv_pub]            ; --- and its turn, in TICKS: 18 a second and
    mov al, [es:bx + SS_P_SECS] ; not 18.2065, which loses about a second per
    cmp al, SV_MINSEC           ; minute and is a screen saver - the setting is
    jae .lo                     ; "roughly this often", and the alternative is
    mov al, SV_MINSEC           ; a multiply by 1092 and a divide by 60 to be
.lo:                            ; wrong by less than nobody can measure. The
    cmp al, SV_MAXSEC           ; clamp is what stops a zero - from a settings
    jbe .hi                     ; file this kernel did not write, or a future
    mov al, SV_MAXSEC           ; one - re-picking a mode on every frame.
.hi:                            ; (sv_secs, a routine with this one caller)
    mov ah, 18
    mul ah                      ; AX = ticks, at most 4,500
    mov [sv_mdue], ax
                                ; (READ HERE, before the init, because ES is
                                ; ours from the init on: sv_do_frame below)

    xor ax, ax                  ; --- the whole screen to the ground ink. ONE
    call sv_pen                 ; gfx_fill for the lot, which on VGA is four
    xor bx, bx                  ; plane writes of a rectangle and on the 1bpp
    mov cx, [sv_w]              ; adapters one `rep stosb` a row - about 12ms
    dec cx                      ; on the field machine either way, twice a
    mov dx, [sv_h]              ; minute. It is the ONE place this file paints
    dec dx                      ; more than it changed, and PERFORMANCE.md rule
    call OSAPI_GFX_FILL         ; 1's exemption applies for the reason
                                ; ss_stop_x's repaint does: the whole screen
                                ; really did change. (sv_clear, a routine with
                                ; this one caller. sv_pen keeps AX, so the 0 it
                                ; was handed is the fill's x1 too)

    push ds                     ; ES = OURS for the init, as sv_do_frame makes
    pop es                      ; it for every step: no mode banks or restores
                                ; ES, nothing after it here reads the settings
                                ; block, and sv_entry puts the kernel's back
    pop bx
    call [bx + sv_initp]        ; the mode's init proc, which may raise
                                ; [sv_ival]

    call OSAPI_GET_TICKS        ; the mode's own clock starts HERE and not at
    mov [sv_mt], ax             ; the session's, or the first mode of every
    mov [sv_due], ax            ; session would be cut short by however long
    ret                         ; the load took

; -----------------------------------------------------------------------------
; sv_ink - logical ink AL of the current mode -> AL = the COLOUR (SPEC.md 39.4)
; sv_pen - ...and set the pen to it
; in:  AL = SV_GROUND..SV_HOT
; out: sv_ink AL = a colour index; sv_pen preserves everything
;
; ONE TABLE WITH TWO COLUMNS, and the column is chosen once at SSV_START. The
; alternative - every mode testing [sv_mono] at every colour change - is the
; shape that gets a case wrong, and the case it gets wrong is invisible on the
; adapter the author is looking at. gfx_inktab (SPEC.md 39.4) rounds 1..6 to
; BLACK, so a mode that reaches for CBLUE on a Hercules draws nothing at all.
;
; THE TWO ENTRIES EXIST BECAUSE A BLIT CARRIES ITS OWN PEN. Three of the four
; modes set a pen and draw; the sea builds a 1bpp band in RAM and hands it to
; OSAPI_GFX_BLIT1, which never reads [gfx_color] - the colours are the pen
; OSAPI_GFX_BLIT1_PEN sets for that one band (SPEC.md 5.4.2.2). So the table
; read and the SET_COLOR are separable, and a second copy of the table read is
; exactly the thing this file must not grow.
;
; The index is mode * 8 + column + ink, at most 7 * 8 + 4 + 3 = 63, so it is
; summed in a BYTE and looked up with `xlat`; AH is left as it was.
; -----------------------------------------------------------------------------
sv_ink:
    push bx
    mov bl, [sv_mode]
    shl bl, 1
    shl bl, 1
    shl bl, 1                   ; eight bytes a mode: four inks, twice
    add bl, [sv_monoff]
    add al, bl
    mov bx, sv_inks
    xlat
    pop bx
    ret

sv_pen:
    push ax
    call sv_ink
    call OSAPI_SET_COLOR
    pop ax
    ret

; -----------------------------------------------------------------------------
; sv_bnd_put - Hercules right-edge strip cut + pen + OSAPI_GFX_BLIT1
; in:  AX = bnx0, BX = by0, CX = bnw, DX = bh, BP = stride, ES:SI = band,
;      [sv_bink] = colour index (paper = CBLACK)
; out: CF = 0 drawn (or wholly inside Hercules strip), CF = 1 blit refused
; clobbers: AX, CX, flags (BX, DX, SI, DI, BP, ES preserved)
; sv_bnd_putb - the same, CX = BP * 8: a band as wide as its stride
; sv_bnd_put1 - ...and BP = 1 (rain's streaks, digital rain's cells)
; -----------------------------------------------------------------------------
sv_bnd_put1:                    ; ...a band one byte wide
    mov bp, 1
sv_bnd_putb:                    ; ...a band BP bytes wide, every one of them
    mov cx, bp
    shl cx, 1
    shl cx, 1
    shl cx, 1
sv_bnd_put:
    push di
    mov di, [sv_hlim]           ; SPEC.md 79.5.10: cut to reserved right strip
    or di, di
    jz .ok
    cmp ax, di
    jge .skip                   ; wholly inside strip: nothing drawn, CF = 0
    sub di, ax
    cmp cx, di
    jle .ok
    mov cx, di                  ; both are multiples of 8
.ok:
    push ax
    mov al, [sv_bink]
    mov ah, CBLACK
    call OSAPI_GFX_BLIT1_PEN
    pop ax
    call OSAPI_GFX_BLIT1
    pop di
    ret
.skip:
    pop di
    clc
    ret

; -----------------------------------------------------------------------------
; sv_rndn - in CX = a bound; out AX = 0..CX-1. clobbers AX, DX, flags
;
; **NEVER THE LOW BITS.** `osapi_rand` is the classic LCG - seed*25173 + 13849
; - and both constants are ODD, so bit 0 of its output does not vary at all:
; it FLIPS on every call, forever. Bit 1 has period 4, bit 2 period 8. Every
; low bit of an LCG is a counter wearing a disguise.
;
; The first draft took the REMAINDER - `AX mod CX` - so a bound of 2 WAS bit
; 0, and the swimmers' heading read bit 0 of `OSAPI_RAND` directly. What that
; produces is not a wrong ratio, which is why it survived review: it is a
; SERIAL CORRELATION, and the marginal split stays 50/50. Measured, by forcing
; 1200 births and reading the arrays back out of the overlay:
;
;   heading  57 runs of 1200 births, against ~600 for a fair coin
;   kind     57       - and the SAME 57, in lockstep with the heading
;   size     57       - and the same again
;
; So for thirty-odd births in a row every swimmer was the same kind, at the
; same size, going the same way; then all three flipped together. From a chair
; that is "the fish only ever come from one side", which is how it was
; reported, and no amount of watching one screenful would show otherwise.
;
; So the bound is applied by MULTIPLYING and keeping the high word, which is
; driven by the top bits - the ones with the full period. The same 1200 births
; then give 570, 562 and 613 runs, independently. It is also shorter and
; faster than the divide it replaces: `mul` is at worst 133 clocks against
; `div`'s 162, and the bound no longer has to be range-checked to keep the
; quotient inside AX.
;
; A caller that wants a single random BIT should not come here for a bound of
; 2 either; it should test AH, or the sign, of `OSAPI_RAND` directly. Three
; do, and each says so.
; -----------------------------------------------------------------------------
sv_rndn:
    call OSAPI_RAND
    mul cx                      ; DX:AX = the word * the bound...
    mov ax, dx                  ; ...so the HIGH word is 0..CX-1
    ret

; -----------------------------------------------------------------------------
; sv_rndxy - somewhere a figure of radius BX fits on the screen
; in:  BX = the margin, DI -> two words, x then y
; out: [DI] = BX + rndn(w - 2BX), [DI+2] = BX + rndn(h - 2BX), x drawn FIRST
; clobbers: AX, CX, DX, SI, DI, flags
;
; The cube's centre and a figure's were each this arithmetic written out twice
; (driver size pass 1). It needs sv_h to follow sv_w, which is asserted there,
; and calls its own second half the way sv_rotset does.
; -----------------------------------------------------------------------------
sv_rndxy:
    mov si, sv_w
    call .one
.one:
    lodsw                       ; [sv_w], then [sv_h]
    sub ax, bx
    sub ax, bx
    xchg ax, cx
    call sv_rndn
    add ax, bx
    mov [di], ax
    inc di
    inc di
    ret

; -----------------------------------------------------------------------------
; sv_sin / sv_cos - AL = an angle, 256 to the turn -> AL = the value, +-127
; clobbers: AL, flags (BX is banked; AH is kept)
;
; A cosine is the sine a quarter turn on, so sv_cos is one add that FALLS INTO
; sv_sin rather than jumping to it.
; -----------------------------------------------------------------------------
sv_cos:
    add al, 64
sv_sin:
    push bx
    mov bx, sv_sintab
    xlat
    pop bx
    ret

; -----------------------------------------------------------------------------
; sv_rsin  - AL = an angle, AH = a radius -> AL = (AH * sin AL) >> 7, signed
; sv_rcos  - ...and the cosine
; sv_mulsh - AL = (AL * BL) >> 7, signed (module internal)
; sv_sh7   - AL = DI >> 7, signed
; clobbers: AX, flags, and BL for the first three
;
; sv_rsin is `call sv_sin / mov bl, al / mov al, <radius> / call sv_mulsh`,
; which the geometry wrote out four times and the sea twice: it FALLS INTO
; sv_mulsh, so a caller spends the same two calls it always did.
;
; The projection's inner step, wire.asm's wr_sh7 (SPEC.md 78.2): `sar ax,7` is
; 8 + 4*7 = 36 clocks on an 8088 and one doubling plus a byte move is five,
; because the wanted bits land in AH.
;
; ONE TAIL FOR BOTH: sv_mulsh's `db 0x3D` is `cmp ax, imm16`, whose immediate
; is sv_sh7's two-byte `mov ax, di` - so the multiply steps OVER that move and
; into the shared shift, and only the flags see it. Four cycles, and the `imul`
; before it has long since filled the queue with them; every caller of
; sv_mulsh on a frame path reads sv_sin first, which `xlat` made cheaper by
; more than that (driver size pass 1).
; -----------------------------------------------------------------------------
sv_rcos:
    add al, 64
sv_rsin:
    call sv_sin
    mov bl, al
    mov al, ah
sv_mulsh:
    imul bl                     ; AX = the signed product, |AX| <= 16,129
    db 0x3D                     ; cmp ax, imm16 - the imm16 is the next line
sv_sh7:
    mov ax, di
    add ax, ax
    mov al, ah
    ret

; -----------------------------------------------------------------------------
; sv_rotset - stage the four sines a 3D mode rotates through
; sv_rot3   - one model vertex through both rotations (SPEC.md 78.2)
;
; sv_rotset: AL = the angle about y, AH = the angle about x. Clobbers AX, DI.
; sv_rot3:   SI -> three SIGNED BYTES (x, y, z) -> [sv_rx], [sv_ry].
;            Clobbers AX, BL, DI, flags.
;
; **|x|, |y|, |z| MUST BE 64 OR LESS**, and that is arithmetic rather than
; taste. `sv_sh7` shifts a sum of two products of a coordinate with a +-127
; sine, so it needs |DI| < 16384. The second rotation's inputs are y and the
; FIRST rotation's z', and a rotation preserves length: |z'| <= sqrt(x^2+z^2),
; which for a figure of radius r is r. So the worst sum is 127r + 127r = 254r,
; and 254 * 64 = 16,256. A radius of 65 overflows, silently, into a figure
; that turns inside out at one attitude in four.
;
; z is computed and then thrown away: an orthographic projection does not want
; it, and a depth sort is not what a wireframe is. It WAS an output for one
; round - the cube took a perspective divide off it, to give the eye something
; to tell near from far with - and it came back out when the composite (SPEC.md
; 79.5.6) fixed what that depth cue had actually been aimed at (79.5.5).
;
; Two modes rotate - the cube (SPEC.md 78.2) and the geometry (79.5) - so this
; is here rather than in either of them, and neither owns the four sines.
; -----------------------------------------------------------------------------
sv_rotset:
    mov di, sv_rsa              ; the four are sin a, cos a, sin b, cos b, IN
    call .pair                  ; THAT ORDER (asserted at sv_rsa), so one pair
    mov al, ah                  ; of stores serves both angles: AL's first,
.pair:                          ; then AH's - which sv_sin and sv_cos both keep
    push ax
    call sv_sin
    mov [di], al
    inc di
    pop ax
    call sv_cos
    mov [di], al
    inc di
    ret

sv_rot3:
    push cx
    mov al, [si]
    mov bl, [si+2]
    mov cx, [sv_rsa]            ; CL = sinA, CH = cosA
    call .dot                   ; z' = (x*sinA + z*cosA) >> 7
    push ax
    mov al, [si]
    mov bl, [si+2]
    call .ndot                  ; x' = (x*cosA - z*sinA) >> 7
    mov [sv_rx], al
    pop bx                      ; BL = z'
    mov al, [si+1]
    mov cx, [sv_rsb]            ; CL = sinB, CH = cosB
    call .ndot                  ; y' = (y*cosB - z'*sinB) >> 7
    mov [sv_ry], al
    pop cx
    ret
.ndot:
    neg cl
    xchg cl, ch
.dot:                           ; (AL*CL + BL*CH) >> 7 -> AL
    imul cl
    mov di, ax
    mov al, bl
    imul ch
    add di, ax
    jmp sv_sh7

sv_rsa:     db 0                ; the four sines, staged once a figure or once
sv_rca:     db 0                ; a frame by whichever mode is running
sv_rsb:     db 0
sv_rcb:     db 0
%if sv_rca - sv_rsa != 1 || sv_rsb - sv_rsa != 2 || sv_rcb - sv_rsa != 3
 %error "saver: sv_rotset stores the four sines in sv_rsa, rca, rsb, rcb order"
%endif
sv_rx:      db 0                ; sv_rot3's two outputs
sv_ry:      db 0

%include "svcube.inc"           ; the eight modes (SPEC.md 79.5)
%include "svstars.inc"
%include "svshape.inc"
%include "svfish.inc"
%include "svcoffee.inc"
%include "svrain.inc"           ; rain, and wind and rain (79.5.13)
%include "svmatrix.inc"         ; digital rain (79.5.14)
; The two shared SOURCE includes (SPEC.md 20.5.1). They come BEFORE svcfg.inc
; and not at the end of the file, which is what that file's own header asks
; for: the rule there is about a PACKAGE, whose header and OS88_ICON16 block
; sit at fixed offsets that emitted code would push apart (SPEC.md 20.2), and
; an overlay has neither. What decides it here is that svcfg.inc RESERVES
; `times OS88LINE_SZ` of state, and a `times` count has to be known when the
; line is assembled rather than in a later pass.
; --- the embeddable graphics library (SPEC.md 5.12) ---------------------------
; SPEC.md 5.6.7's resumable walk, in this driver's own image: svshape.inc grows
; a figure a few pixels an edge a frame, which is arithmetic over blocks the
; driver already owned. OSAPI_GFX_POINTS does the clip, the cursor, the adapter
; and the second display at the commit.
%define GFXE_WALK                   ; ...which implies GFXE_POINTS
%define GFXE_NOWLINE                ; nothing here calls gfxe_wline
%define GFXE_PT_BUF sv_pts
%define GFXE_PT_MAX SV_PTMAX
%include "os88gfx.inc"

%define OS88UI_ARM              ; os88ui_arm/fire/armed: the press/release...
%define OS88UI_NOGEST           ; ...and the settings window drives its own
                                ; buttons through them (sc_click, sc_drag,
                                ; sc_up) - the record-based gesture half is
                                ; ~226 bytes nothing here calls (SPEC.md
                                ; 20.5.1.3.4), hddtool's shape
%define OS88UI_NOBFIND          ; hit-tests its own rects: no os88ui_bfind (SPEC.md 20.5.1.3.4)
%define OS88UI_NOBHIT           ; hit-tests its own rects: no os88ui_bhit
%define OS88UI_NOGRADIO       ; check boxes only: no radio ring/dot (SPEC.md 13.15.3)
%define OS88UI_BPLAIN          ; captions only: never greyed, latched, inked or ringed (SPEC.md 13.8.9)
%define OS88UI_GPLAIN          ; ...and check boxes never greyed or pressed (SPEC.md 13.15.3)
%include "os88ui.inc"           ; the standard button, glyph and press latch

%include "svcfg.inc"            ; ...and the settings window (SPEC.md 79.7)

; =============================================================================
; Tables and state. Zeroed data is written as `db 0`, and the TRAILING run of
; it does not ship: os88drv.py takes whole paragraphs of it off the image and
; drv_bss zeroes them again inside the one claim (drivers/os88drv.inc). The
; mode union below is that run.
; =============================================================================

sv_initp:   dw sv_cube_init, sv_star_init, sv_shape_init, sv_fish_init, sv_coffee_init
            dw sv_rn_init, sv_rn_init, sv_matrix_init
sv_stepp:   dw sv_cube_step, sv_star_step, sv_shape_step, sv_fish_step, sv_coffee_step
            dw sv_rn_step, sv_rn_step, sv_matrix_step
%if ($ - sv_stepp) / 2 != SS_NMODE || (sv_stepp - sv_initp) / 2 != SS_NMODE
 %error "saver: sv_initp and sv_stepp need one entry a mode"
%endif

; --- the pens, four logical inks a mode, colour column then mono column ------
; The mono column may use only 0, 7..11, 13 (the dither) and 12, 14, 15
; (white): gfx_inktab reduces everything else to black (SPEC.md 39.4), so a
; row that reads well on VGA can be a blank screen on a 5151.
sv_inks:
    db CBLACK, CLCYAN,   CBLUE,     CWHITE      ; cube: a lit edge and a dim one
    db CBLACK, CWHITE,   CLGRAY,    CWHITE
    db CBLACK, CWHITE,   CLGRAY,    CWHITE      ; stars: far ones grey, the rest
                                                ; white. SV_HOT WAS CYELLOW and
                                                ; is not any more (SPEC.md
                                                ; 79.5.11) - an owner's look
                                                ; decision, taken while the
                                                ; mode was open. It also makes
                                                ; SV_HOT and SV_MAIN one ink,
                                                ; so the near band is ONE
                                                ; arrival rather than two
    db CBLACK, CWHITE,   CWHITE,    CWHITE      ; ...but NOT grey on 1bpp: see
                                                ; svstars.inc's header, a
                                                ; dithered one-pixel star is
                                                ; invisible half the time
    db CBLACK, CLMAGENTA,CLGREEN,   CYELLOW     ; shapes: three inks in rotation
    db CBLACK, CWHITE,   CWHITE,    CWHITE      ; ...but NOT grey on 1bpp, for
                                                ; the starfield's reason: a
                                                ; dithered line is a dashed
                                                ; one, and a figure with an
                                                ; interior is where that stops
                                                ; reading as depth and starts
                                                ; reading as noise
    db CBLACK, CYELLOW,  CLCYAN,    CWHITE      ; sea: fish, jellyfish, bubbles
    db CBLACK, CWHITE,   CLGRAY,    CWHITE
    db CBLACK, CWHITE,   CLCYAN,    CYELLOW     ; coffee: chrome machines, mugs
    db CBLACK, CWHITE,   CWHITE,    CWHITE      ; 1bpp: solid white (no dither on 1px steam)
    db CBLACK, CLCYAN,   CLBLUE,    CWHITE      ; rain: middle, far, near
    db CBLACK, CWHITE,   CWHITE,    CWHITE      ; ...one-pixel streaks: never
                                                ; a dither (svstars.inc)
    db CBLACK, CLGRAY,   CDGRAY,    CWHITE      ; wind and rain: storm grey
    db CBLACK, CWHITE,   CWHITE,    CWHITE
    db CBLACK, CLGREEN,  CGREEN,    CWHITE      ; digital rain: trail, fade, head
    db CBLACK, CWHITE,   CWHITE,    CWHITE      ; ...the 1bpp head is an INVERTED
                                                ; cell, in the band (svmatrix.inc)
%if $ - sv_inks != SS_NMODE * 8
 %error "saver: sv_inks needs eight bytes a mode"
%endif

; --- sin(2*pi*i/256) * 127, SHARED WITH WIREFRAME ----------------------------
; apps/wire/wiresin.inc is a generated constant table (SPEC.md 78.2) and this
; is the second reader of it. Included rather than copied: it is 256 bytes of
; numbers nobody can proof-read, and a second copy is a second thing that can
; be regenerated at a different amplitude.
;
; ONLY ITS FIRST QUARTER SHIPS (driver size pass 1). A sine is symmetric about
; a quarter turn and antisymmetric about a half, so entries 0..64 decide the
; other 191 - t[128-i] = t[i], t[128+i] = t[256-i] = -t[i] - and sv_do_start
; writes them at every session's start. The other 191 bytes are zeros in the
; image, which the packed file carries almost for nothing.
;
; IT IS STILL wiresin.inc, line for line: each of its sixteen `db` rows is
; read through SV_SINROW below, which emits the first quarter and only RECORDS
; the rest - and then checks, at assembly time, that every recorded entry is
; exactly what the mirror loop will write. So the table WIREFRAME draws with
; and the one this image runs with cannot come apart: a wiresin.inc regenerated
; without those symmetries fails this build rather than drawing a different
; cube. NASM's `db` is redefined for the length of the include and nothing
; else.
%assign sv_sinn 0
%macro SV_SINROW 1-*
 %rep %0
  %assign sv_sin_%[sv_sinn] %1
  %if sv_sinn <= 64
    DB %1
  %else
    DB 0
  %endif
  %assign sv_sinn sv_sinn + 1
  %rotate 1
 %endrep
%endmacro
sv_sintab:
%define db SV_SINROW
%include "wiresin.inc"
%undef db
%if sv_sinn != 256
 %error "saver: wiresin.inc is not 256 entries"
%endif
%assign sv_i 1
%rep 64
 %assign sv_j 128 - sv_i
 %assign sv_k 128 + sv_i
 %assign sv_l 256 - sv_i
 %if sv_sin_%[sv_j] != sv_sin_%[sv_i] || sv_sin_%[sv_k] != -sv_sin_%[sv_i] || sv_sin_%[sv_l] != -sv_sin_%[sv_i]
  %error "saver: wiresin.inc is not mirrored the way sv_do_start rebuilds it"
 %endif
 %assign sv_i sv_i + 1
%endrep
%if sv_sin_0 != 0 || sv_sin_128 != 0
 %error "saver: wiresin.inc must be 0 at 0 and at a half turn - sv_do_start writes neither"
%endif

sv_pub:     dw 0                ; the settings block, in KERNEL_SEG
sv_w:       dw 0                ; the screen this machine actually has
sv_h:       dw 0
%if sv_h - sv_w != 2
 %error "saver: sv_rndxy reads sv_w and sv_h as a pair"
%endif
sv_monoff:  db 0                ; 0 or 4: sv_inks' column (SPEC.md 39.4)
sv_bink:    db 0                ; pen ink for sv_bnd_put
sv_hlim:    dw 0                ; SPEC.md 79.5.10: one past last column, or 0
sv_rw:      dw 0                ; ...or, when 0, the screen's width: a mode's
sv_ncol:    db 0                ; right edge, and its byte columns (rw / 8)
sv_cf_vseg: dw 0                ; SPEC.md 79.5.12: SYSTEM\COFFEE.VGA claim, or 0
sv_lseed:   dw 0                ; the new modes' own generator (sv_lrn)
sv_mode:    db SV_NONE
sv_ival:    db SV_FTICK         ; ticks between frames, the mode's to raise
sv_due:     dw 0                ; ...and the next one's deadline
sv_mt:      dw 0                ; when this mode started
sv_mdue:    dw 0                ; ...and how long its turn is, in ticks

; =============================================================================
; THE MODE UNION. One mode runs at a time - sv_pick clears the screen and
; calls the new mode's init before its first frame - and every mode's init
; writes every byte of its state that a frame reads before the frame reads
; it. So the four state blocks are laid over one another rather than end to
; end: each SV_*_STATE macro (in its mode's own file) is emitted at
; sv_union, and the union is as big as the largest of them. Nothing outside
; a mode may live here, and that is why the cube/shapes rotation scratch
; (sv_rsa..sv_ry), the clock and the settings window's state are all above:
; the settings window can be up while a session runs (its Test button), so
; its bytes must survive every pick.
;
; The point list (GFXE_PT_BUF) is the one exception that is SHARED, by the
; starfield and the shapes, so it sits past the larger of those two blocks
; and is never reached by either one's own state. The cube and the sea do not
; draw through it and may lie over it.
;
; It is the image's TRAILING ZERO RUN and so its bss (see above): emitted as
; `db 0`, shipped as a header count.
; =============================================================================
sv_union:
absolute sv_union
    SV_SHAPE_STATE              ; the largest block, so it sets the size...
sv_un_shape:
    SV_PTS_STATE                ; ...with the shared point list after it
sv_un_end:
SV_UNSZ     equ sv_un_end - sv_union

; ...and every other block is laid over it and ASSERTED to fit: a negative
; reserve count is an error, so a mode that outgrows the union does
; not assemble rather than spilling into whatever follows.
absolute sv_union
    SV_STAR_STATE               ; the point list's other user: under it, too
    times sv_un_shape - $ resb 1
absolute sv_union
    SV_CUBE_STATE
    times sv_un_end - $ resb 1
absolute sv_union
    SV_FISH_STATE
    times sv_un_end - $ resb 1
absolute sv_union
    SV_COFFEE_STATE
    times sv_un_end - $ resb 1
absolute sv_union
    SV_RAIN_STATE
    times sv_un_end - $ resb 1
absolute sv_union
    SV_MATRIX_STATE
    times sv_un_end - $ resb 1

; ...and the pairs that are read or written as one (driver size pass 1)
%if sv_cb - sv_ca != 1 || sv_ccy - sv_ccx != 2 || sv_hcy - sv_hcx != 2
 %error "saver: sv_ca/sv_cb, sv_ccx/sv_ccy and sv_hcx/sv_hcy must be pairs"
%endif
%if sv_soy - sv_sox != 2 || sv_sovy - sv_sovx != 2 || sv_hlph - sv_hlrr != 1
 %error "saver: sv_sox/sv_soy, sv_sovx/sv_sovy and sv_hlrr/sv_hlph must be pairs"
%endif
%if sv_opy - sv_opx != 2 * SV_NSTAR || sv_ow - sv_opx != 4 * SV_NSTAR || sv_spy - sv_spx != 2 * SV_NSTAR || sv_sw - sv_spx != 4 * SV_NSTAR
 %error "saver: the starfield banks sv_spx/spy/sw into sv_opx/opy/ow as ONE block"
%endif

section .text
    times SV_UNSZ db 0

    OS88_DRV_END
